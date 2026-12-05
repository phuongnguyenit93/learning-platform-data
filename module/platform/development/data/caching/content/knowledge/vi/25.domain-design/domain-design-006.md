# Cache kết quả gọi dịch vụ bên ngoài

## 1. Vì sao cache lời gọi dịch vụ bên ngoài là một quyết định nghiệp vụ?

Trong chương **Thiết kế nghiệp vụ** của **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Nguồn dữ liệu đôi khi không phải database của mình: một ứng dụng thương mại điện tử còn gọi API danh mục của nhà cung cấp, API tính phí vận chuyển, dịch vụ tỷ giá, tra cứu địa chỉ hay phân loại sản phẩm.

Giả sử trang chi tiết sản phẩm cần dữ liệu từ đối tác:

~~~text
GET /products/42
    -> service nội bộ
        -> GET https://partner.example.test/v2/catalog/items/sku-42?market=VN
            -> JSON name, category, availability, revision
~~~

Nếu 500 request/giây cùng hỏi một SKU mà mỗi request đều gọi mạng, hệ sẽ chịu **network RTT, quota, rate limit, giá thành mỗi lượt gọi và rủi ro nhà cung cấp bị gián đoạn**. Một cache được thiết kế đúng có thể biến nhiều lời gọi trùng thành một kết quả dùng lại, giảm cả p95/p99 và số request gửi đến đối tác.

Nhưng nếu đối tác đã thay tồn kho từ `AVAILABLE` sang `OUT_OF_STOCK` mà cache vẫn báo còn hàng, hệ có thể xác nhận đơn không hợp lệ. **Cache HIT không đồng nghĩa thông tin còn đúng**; khả năng cache và mức độ stale phải được quyết định **theo trường dữ liệu và thao tác nghiệp vụ**.

### 1.1. Luồng cache-aside ở biên dịch vụ

~~~mermaid
sequenceDiagram
    participant U as API caller
    participant S as Product Integration Service
    participant C as Cache (Caffeine/Redis)
    participant P as External Partner API
    U->>S: GET product SKU42 (tenant t17, market VN)
    S->>C: GET canonical cache key
    C-->>S: MISS
    S->>P: GET /catalog/items/SKU42?market=VN
    P-->>S: 200 snapshot rev10
    S->>C: PUT normalized snapshot + TTL
    S-->>U: snapshot rev10
    U->>S: GET same context
    S->>C: GET same key
    C-->>S: HIT snapshot rev10
    S-->>U: snapshot rev10, skip partner API
~~~

Đây là sơ đồ **read-through logic theo cache-aside**, không phải bảo đảm mọi phần tử trong response đều được cache. Luồng thực tế còn cần xác thực caller, phân loại lỗi upstream, chính sách freshness và giới hạn đồng thời.

### 1.2. Kết quả học tập

1. Chỉ ra đâu là kết quả gọi dịch vụ ngoài **có thể cache**, không thể cache hoặc chỉ cache trong một cửa sổ có điều kiện.
2. Thiết kế key theo **đối tác, endpoint/API version, tenant, quyền, locale, market, currency, parameters** khi chúng làm kết quả khác nhau.
3. Chọn TTL, freshness, invalidation, ETag/Last-Modified và stale fallback phù hợp contract.
4. Triển khai Spring Boot với **Spring Cache, Caffeine, Redis** mà không nhầm HTTP client cache với ORM cache.
5. Phân biệt upstream `200`, `304`, `404`, `401/403`, `429`, `5xx`, timeout và lỗi cache.
6. Giảm **cache stampede**, phân bổ request quota, tránh stale-fill và chặn loader cũ.
7. Thiết kế metrics, test và runbook khi nhà cung cấp chậm, thay schema, áp giới hạn gọi hoặc tạm ngừng.
8. Đánh giá tiết kiệm chi phí bằng **upstream calls, quota, latency, error rate, memory và độ mới** thay vì chỉ hit rate.

## 2. Phân loại dữ liệu trước khi quyết định cache

**Không có TTL mặc định tốt cho mọi endpoint bên ngoài.** Hai field trong cùng response có thể cần chính sách khác nhau.

| Loại dữ liệu | Có thể cache? | Độ mới cần cân nhắc | Quyết định thường hợp lý |
| --- | --- | --- | --- |
| Mã quốc gia, danh mục tham chiếu | Thường có | Đổi hiếm, có version | TTL dài có invalidation/refresh |
| Tên/mô tả sản phẩm công khai | Thường có | Chấp nhận độ trễ cập nhật hữu hạn | TTL vài chục giây/phút theo contract |
| Gợi ý địa chỉ chuẩn hóa | Có điều kiện | Phụ thuộc input và giấy phép provider | Key canonical, TTL và bảo vệ PII |
| Tỷ giá chỉ để hiển thị | Có điều kiện | Thời điểm snapshot phải rõ | Cache giá trị kèm `asOf`, không dùng mặc định cho quyết toán |
| Báo giá giao hàng theo tuyến | Có điều kiện | Phụ thuộc thời gian, cân nặng, account/contract | Key đủ chiều, TTL ngắn hoặc quote ID riêng |
| Inventory để hiển thị | Có điều kiện | Stale có thể chấp nhận khi chỉ hiển thị | Không dùng cache như xác nhận tồn cuối cùng |
| Tồn kho giữ chỗ/đặt hàng | Thường không cho bước quyết định | Yêu cầu reservation/atomic validation | Gọi API authoritative |
| Quyền truy cập đã cấp/thu hồi | Rất hạn chế | Có thể cần hiệu lực ngay | Fail closed hoặc kiểm lại nguồn |
| Payment authorization/status | Rất hạn chế | Không chấp nhận suy từ snapshot cũ | Theo giao thức thanh toán/nguồn chính thức |
| PII/hồ sơ cá nhân | Chỉ khi được phép | Consent, retention, user isolation | Encryption, access controls, TTL/ngừng lưu |

Các thời hạn ở đây là **định hướng**, không phải khuyến nghị cố định. Hãy lấy giới hạn từ nghiệp vụ, quy định bảo mật, hợp đồng nhà cung cấp và hành vi thực của dữ liệu.

### 2.1. Freshness contract thay cho suy đoán TTL

Ví dụ với mô tả sản phẩm:

~~~text
Nguồn chính thức: Partner Catalog API.
Dữ liệu cache: public product card, revision, fetchedAt.
Staleness tối đa có thể chấp nhận: 60 giây sau khi upstream đổi.
Cách phát hiện update: webhook + polling/TTL dự phòng.
Nếu upstream lỗi: trả stale tối đa 5 phút chỉ cho trang tham khảo.
Nếu trang checkout: không dùng stale inventory để chốt hàng.
~~~

Đây chỉ là **một hợp đồng ví dụ**. Các mốc `60 giây` và `5 phút` phải được hệ thực xác nhận, đặc biệt khi webhook có thể mất và upstream không công bố revision. Khi không biết thời điểm upstream thay đổi, không thể bảo đảm cứng `staleness từ lúc upstream commit` chỉ bằng TTL bắt đầu từ lần fetch.

### 2.2. Kết quả thành công không luôn đáng cache

`HTTP 200` có thể chứa:

- Header `Cache-Control: no-store` hoặc điều khoản cấm lưu trữ.
- Dữ liệu theo account đã xác thực, chỉ được dùng trong scope đó.
- Thông tin thay đổi theo giây, hạn chót hoặc giá khuyến mại.
- Một body lỗi nghiệp vụ được gói trong `200` (ví dụ `success=false`).
- Pagination cursor/one-time token chỉ có ý nghĩa trong một thời điểm.

Vì vậy **cacheability** cần xét **payload semantics, auth scope và upstream contract**, không chỉ status code. Một giá trị đã parse thành DTO cũng không mặc định được quyền đưa vào Redis.

### 2.3. Tôn trọng hợp đồng, quyền lưu dữ liệu và thời gian lưu

Một số API bên ngoài giới hạn cách bạn lưu, giữ bao lâu, dùng cho mục đích nào, hoặc có thể yêu cầu xóa theo khách hàng. HTTP headers có thể biểu thị freshness của **HTTP representation**, nhưng **không thay thế điều khoản pháp lý, cấp phép hoặc quyền riêng tư** của nhà cung cấp.

Cần làm rõ:

- Dữ liệu được lưu tối đa trong bao lâu và ở khu vực địa lý nào?
- Có được dùng trong shared/distributed cache hay phải gắn theo tài khoản?
- Có cần xóa khi khách hàng yêu cầu hoặc revoke access?
- Provider có cấm cache một số endpoint/fields?
- Có dữ liệu PII, secret, token, signed URL cần loại khỏi payload không?
- Backup, persistence, log và Redis snapshots có vô tình kéo dài retention không?

**Không dùng `Cache-Control: public` hoặc mã `200` làm căn cứ duy nhất để chia sẻ dữ liệu đối tác cho mọi tenant.**

## 3. Thiết kế cache key theo ngữ nghĩa của lời gọi upstream

### 3.1. Một key tốt phải biểu diễn “cùng request có thể dùng chung output”

Hình dung lời gọi:

~~~text
Partner: vendor-catalog
API revision: v2
Tenant/partner account: t17/partner-account-08
Product: SKU-42
Market: VN
Currency: VND
Locale: vi-VN
Projection: catalog-card
~~~

Một key logic rõ ràng:

~~~text
external:vendor-catalog:v2:
  tenant=t17:
  account=partner-account-08:
  item=SKU-42:
  market=VN:
  currency=VND:
  lang=vi-VN:
  view=catalog-card
~~~

Trong Redis nên dùng **một chuỗi key có namespace/schema version rõ**, không có newline như cách trình bày ở trên. Có thể mã hóa bằng hash ổn định nếu key quá dài hoặc chứa ID cần hạn chế xuất hiện trực tiếp trong log; vẫn phải quản lý version và collision.

### 3.2. Chiều nào bắt buộc trong key?

| Input/context | Đưa vào key khi nào | Nguy cơ nếu bỏ |
| --- | --- | --- |
| Provider/vendor ID | Khi các nguồn khác nhau có cùng item ID | Lẫn dữ liệu hai nhà cung cấp |
| API/schema version | Khi payload/logic thay đổi | Deserialize sai hoặc kết quả cũ không tương thích |
| Trusted tenant/account | Khi upstream output hoặc quyền phụ thuộc account | Rò thông tin/hợp đồng giữa tenants |
| Product/resource ID | Khi tra cứu tài nguyên khác nhau | Trả nhầm object |
| Country/market/region | Khi catalog/quy định/giá khác vùng | Giá hoặc điều kiện sai |
| Currency | Khi quote/price khác đơn vị tiền | Sai số tiền hoặc đơn vị |
| Locale | Khi name/description thay đổi theo ngôn ngữ | Trả sai nội dung |
| Customer tier/contract | Khi đối tác trả mức giá riêng | Rò giá của account khác |
| Filter/sort/page/cursor | Với kết quả tìm kiếm/danh sách | Trả sai tập và thứ tự |
| Time bucket | Chỉ khi business semantics thực sự chia phiên | Cache fragmentation hoặc dữ liệu lệch kỳ |
| OAuth access token | **Không dùng token thô làm key** | Lộ secret, cardinality, rotation invalidates |
| Request/trace ID | Không, trừ khi thực sự làm output khác | Gần như mỗi request một MISS |

**Tenant ID phải là thông tin đã xác thực**, không lấy trực tiếp từ query header do client tự đặt khi chưa kiểm chứng. Nếu cùng đối tác dùng token xoay vòng theo giờ nhưng quyền và catalog không đổi, đưa token thô vào key vừa rò secret vừa làm cache lạnh liên tục. Thay vào đó dùng **ổn định auth scope/partner account identity**.

### 3.3. Canonicalize trước khi tạo key

Nếu upstream coi `sku-42` và `SKU-42` giống nhau theo hợp đồng, có thể chuẩn hóa. Nếu SKU case-sensitive, **không lowercase tùy tiện**.

Ví dụ các query strings:

~~~text
?market=VN&lang=vi-VN&currency=VND
?currency=VND&lang=vi-VN&market=VN
~~~

có thể là cùng một semantic request nếu provider định nghĩa các tham số độc lập với thứ tự. Lúc đó key cần dùng thứ tự thuộc tính ổn định. Nhưng **không tùy ý reorder repeated query parameters** nếu provider diễn giải thứ tự có ý nghĩa.

Các quy tắc an toàn cần xác nhận riêng:

- Normalize Unicode/case chỉ với field cho phép.
- Chọn default market, locale, currency một cách nhất quán trước key generation.
- Phân biệt `null`, chuỗi rỗng và giá trị mặc định nếu upstream phân biệt.
- Đưa endpoint/method/projection vào namespace để tránh collision.
- Không nối chuỗi thiếu escape khi component có thể chứa dấu phân cách.
- Không để query parameter không tham gia key vẫn làm upstream đổi output.
- Đặt giới hạn key length, payload size và số lượng variants.

### 3.4. Key là một API contract cần test

Giả sử hai tenant khác nhau dùng cùng `SKU-42` nhưng nhận giá riêng:

~~~text
t17 / SKU-42 -> 129.000 VND
t18 / SKU-42 -> 115.000 VND
~~~

Nếu key chỉ là `SKU-42`, kết quả cache có thể **lộ mức giá giữa tenants**. Ngược lại, nếu mỗi request sinh key từ `traceId`, hit rate gần 0. Thước đo key tốt là **đúng phạm vi chia sẻ, ổn định giữa các lần gọi tương đương và số biến thể có giới hạn**.

### 3.5. Không lưu nguyên thông tin nhạy cảm trong key hoặc logs

Cache key và metadata thường xuất hiện trong log, traces, Redis monitoring và memory dump. Tránh đặt access token, API secret, email, địa chỉ nhà, điện thoại, thẻ thanh toán hoặc raw identity document trong key. Nếu cần phân biệt dữ liệu nhạy cảm, dùng **identifier nội bộ không tiết lộ**, hoặc HMAC keyed hash có rotation/version strategy khi thích hợp. Hash không thay thế kiểm soát truy cập, encryption và retention.

## 4. Các mẫu cache tích hợp dịch vụ ngoài

### 4.1. Cache-aside: kiểm soát rõ HIT/MISS/ERROR

~~~mermaid
flowchart TD
    A["Request đã xác thực"] --> K["Tạo canonical semantic key"]
    K --> C{"GET cache"}
    C -- HIT hợp lệ --> H["Trả snapshot phù hợp scope/freshness"]
    C -- MISS --> U["Call external service trong budget"]
    U --> S{"HTTP/upstream outcome"}
    S -- "200 + value cacheable" --> P["Guarded cache PUT + TTL"]
    P --> R["Trả value"]
    S -- "404 expected" --> N["Not found / optional negative marker"]
    S -- "401/403, 429, 5xx, timeout" --> F["Phân loại lỗi/fallback theo policy"]
    C -- Cache ERROR --> E["Circuit breaker/bounded fallback hoặc fail"]
~~~

Cache-aside thuận tiện vì service kiểm soát key/TTL và lỗi. Nhưng cần bảo vệ khi nhiều requests đồng thời MISS, khi cache write thất bại và khi upstream đổi revision.

### 4.2. Local Caffeine, shared Redis và hai tầng

| Topology | Lợi ích | Rủi ro và cách dùng |
| --- | --- | --- |
| Caffeine local mỗi JVM | GET nhanh, không có network RTT | Mỗi JVM nạp lại từ vendor riêng; invalidation nhiều node khó |
| Redis shared giữa JVM | Giảm duplicate upstream calls qua process, capacity chung | Redis RTT/availability, serialization và consistency |
| Caffeine L1 + Redis L2 | Giảm Redis GET RTT cho hot keys | L1 có thể stale khi JVM bỏ lỡ invalidation |
| Dedicated external-response cache | Key/TTL/quota riêng cho vendor, dễ cô lập | Thêm component và operational cost |
| Cache qua HTTP CDN/proxy | Giảm GET tới origin nếu response công khai | Phụ thuộc Cache-Control/Vary/Authorization và vendor policy |

Nếu ứng dụng có **20 JVM**, local Caffeine không có nghĩa một cache MISS chỉ tạo một vendor request trên toàn cụm. Dùng Redis shared giảm cold loads trùng khi cache đã ấm, nhưng **không mặc định tạo distributed single-flight** cho request cùng key.

### 4.3. Không trộn state quan trọng vào Redis eviction policy cho cache

External API cache có thể được xem là **reconstructable**: mất entry thì nạp lại. Redis chứa lock, idempotency token hoặc job state lại có contract khác. Đừng để policy `allkeys-lru` có thể evict cả marker quan trọng chỉ vì bạn muốn external response cache không bị OOM. Tách role/instance/quota phù hợp.

### 4.4. Read-through, refresh-ahead và stale-while-revalidate

- **Read-through:** cache adapter tự gọi loader khi MISS, cùng rủi ro stampede và failure path.
- **Cache-aside:** service quyết định cache lookup và upstream call rõ ràng.
- **Refresh-ahead:** chủ động làm mới hot key trước TTL, phải giới hạn upstream quota và in-flight requests.
- **Stale-while-revalidate:** phục vụ snapshot cũ trong cửa sổ stale đã chấp nhận, đồng thời refresh có giới hạn; không dành cho quyết định nhạy cảm.
- **Stale-if-error:** có thể trả snapshot cũ nếu upstream lỗi, chỉ khi contract/giấy phép cho phép và có maximum staleness.

Chọn mẫu theo business correctness, không chỉ theo việc code framework ngắn nhất.

## 5. Ví dụ Spring Boot: cache kết quả GET của API danh mục đối tác

Ví dụ sau minh họa một ứng dụng Spring Boot với **RestClient + Spring Cache**. Chúng ta chỉ cache một DTO danh mục công khai **trong phạm vi tài khoản đối tác có quyền dùng lại**. Đối tác giả định có endpoint:

~~~http
GET /v2/catalog/items/SKU-42?market=VN&locale=vi-VN&currency=VND
Authorization: Bearer <token-for-partner-account>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "item-SKU-42-r10"

{
  "sku": "SKU-42",
  "name": "Bàn phím",
  "currency": "VND",
  "priceMinorUnits": 129000,
  "revision": 10
}
~~~

**Giả định học tập:** provider cho phép lưu kết quả này trong tối đa 30 giây; mọi tenant/account được tách key; giá chỉ dùng **hiển thị**, không dùng làm giá thanh toán authoritative. Các class/headers ở đây là ví dụ, cần thay bằng contract thực của nhà cung cấp.

### 5.1. DTO và đối tượng mô tả scope của yêu cầu

~~~java
public record PartnerCard(
    String sku,
    String name,
    String currency,
    long priceMinorUnits,
    long revision
) {}
~~~

~~~java
public record CatalogLookup(
    String tenantId,
    String partnerAccountId,
    String sku,
    String market,
    String locale,
    String currency
) {
    public String cacheKey() {
        // Dạng dễ đọc cho bài học. Production cần validate
        // và encode từng component để không va chạm dấu phân cách.
        return "acct=" + partnerAccountId
            + ":tenant=" + tenantId
            + ":sku=" + sku
            + ":market=" + market
            + ":lang=" + locale
            + ":ccy=" + currency;
    }
}
~~~

**Không cho client tự đặt `tenantId` và `partnerAccountId`** để nhận dữ liệu của account khác. Một lớp đã xác thực (controller/facade) phải tạo `CatalogLookup` từ security context/contract và chuẩn hóa dữ liệu trước khi gọi service cacheable. `cacheKey()` ở đây chỉ biểu diễn cấu trúc; khi chuỗi input chứa `:` hoặc `=` cần mã hóa từng segment, dùng typed immutable key hay keyed hash phù hợp. Không cho token/PII thô vào key.

### 5.2. HTTP client chỉ làm nhiệm vụ gọi đối tác

~~~java
@Component
public class PartnerCatalogClient {
    private final RestClient restClient;
    private final PartnerCredentialProvider credentials;

    public PartnerCatalogClient(
            RestClient.Builder builder,
            PartnerCredentialProvider credentials) {
        this.restClient = builder
            .baseUrl("https://partner.example.test")
            .build();
        this.credentials = credentials;
    }

    public PartnerCard fetch(CatalogLookup lookup) {
        PartnerCard card = restClient.get()
            .uri(uri -> uri
                .path("/v2/catalog/items/{sku}")
                .queryParam("market", lookup.market())
                .queryParam("locale", lookup.locale())
                .queryParam("currency", lookup.currency())
                .build(lookup.sku()))
            .headers(h -> h.setBearerAuth(
                credentials.tokenFor(lookup.partnerAccountId())))
            .retrieve()
            .body(PartnerCard.class);

        if (card == null) {
            throw new InvalidPartnerResponseException(
                "Missing partner payload");
        }

        return card;
    }
}
~~~

`PartnerCredentialProvider` và `InvalidPartnerResponseException` là thành phần **do ứng dụng định nghĩa**. Đoạn code lược imports, mapping errors, configured timeouts, connection/TLS policy và logging redaction. `RestClient` phụ thuộc Spring Framework version; không giả định tất cả Spring Boot releases đều có cùng API.

Client có trách nhiệm phân biệt `404`, `401/403`, `429`, `5xx` và I/O error thành lỗi domain phù hợp, **không chuyển mọi exception thành `null`**. Kết nối phải có deadline/timeout; không để HTTP call treo vô hạn. URL là tên miền minh họa, không được tự cho phép client nhập host tùy ý (SSRF).

### 5.3. Service cacheable chỉ cache kết quả thành công

~~~java
@Service
public class PartnerCatalogService {
    private final PartnerCatalogClient client;

    public PartnerCatalogService(PartnerCatalogClient client) {
        this.client = client;
    }

    @Cacheable(
        cacheManager = "externalCacheManager",
        cacheNames = "partnerCatalog",
        key = "#p0.cacheKey()",
        unless = "#result == null"
    )
    public PartnerCard getCard(CatalogLookup lookup) {
        return client.fetch(lookup);
    }
}
~~~

Khi gọi qua **Spring bean proxy**:

~~~text
getCard(t17/account08/SKU42/VN/vi-VN/VND)
  -> key normalized
  -> Redis/Caffeine GET
  -> HIT: trả PartnerCard, không gọi partner
  -> MISS: gọi PartnerCatalogClient.fetch()
  -> 200 với body hợp lệ: put PartnerCard TTL rồi trả
  -> exception: thông thường không có value thành công để put
~~~

Lưu ý:

- `@Cacheable` mặc định không có TTL theo từng result trong annotation. TTL phải cấu hình theo cache manager/provider.
- `unless="#result == null"` bỏ qua result null, **không tự thực hiện negative caching**.
- `@Cacheable` HIT không chạy `getCard` body. Kiểm tra authorization và scope ở lớp trước lời gọi cache.
- `this.getCard(...)` trong cùng bean có thể **bypass proxy** theo Spring proxy mode.
- Không đặt một cache name chung cho DTO không tương thích từ các đối tác khác nhau.
- Service trả giá chỉ để hiển thị vẫn cần một đường **checkout/price confirmation** authoritative riêng.

### 5.4. RedisCacheManager với TTL và serializer rõ ràng

~~~java
@Configuration
@EnableCaching
public class ExternalCacheConfig {

    @Bean("externalCacheManager")
    RedisCacheManager externalCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(30))
                .disableCachingNullValues()
                .computePrefixWith(
                    name -> "external:vendor-catalog:v2:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                PartnerCard.class)));

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("partnerCatalog", config))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

Ví dụ cần imports, Redis connection config, TLS/auth/secret management và kiểm tra serializer theo Spring Data Redis version. `Jackson2JsonRedisSerializer<PartnerCard>` chỉ thích hợp với region chứa `PartnerCard`, không áp dụng máy móc cho mọi DTO. Namespace `v2` giúp tách schema nhưng làm cold cache khi rollout.

**Redis TTL 30 giây không chứng minh vendor cam kết response còn đúng 30 giây.** TTL chỉ giới hạn tuổi entry từ lúc ghi; đối tác có thể đổi ở giây thứ nhất. Nếu chính sách độ mới yêu cầu mạnh hơn, cần invalidation/revision/conditional read.

### 5.5. Nếu dùng Caffeine local thay Redis

~~~java
CaffeineCacheManager manager =
    new CaffeineCacheManager("partnerCatalog");

manager.setCaffeine(Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats());
~~~

Đây là phương án nhanh cho một JVM hoặc dữ liệu công khai không cần chia sẻ. Trong hệ nhiều JVM, mỗi instance có cache riêng, có thể cùng MISS và gọi vendor nhiều lần. `maximumSize` giới hạn **số entry**, không phải byte heap; payload lớn cần cân nhắc `maximumWeight`/weigher và JVM GC.

### 5.6. Vì sao RestClient không phải Spring Cache?

`RestClient` gửi/nhận HTTP, còn `@Cacheable` là abstraction cache **kết quả phương thức**. HTTP headers `Cache-Control`/`ETag` có thể có từ vendor, nhưng **annotation không tự parse chúng để đặt TTL hoặc conditional GET**.

Muốn dùng `Cache-Control: max-age` khác nhau cho từng response, hoặc `ETag` để revalidate, phải xây adapter cache-aware ở mức response metadata hoặc dùng HTTP client cache implementation được hỗ trợ; `RedisCacheManager.entryTtl` ở ví dụ chỉ đặt TTL cố định.

## 6. HTTP status và domain outcome: cache cái gì, bỏ qua cái gì?

### 6.1. Ma trận quyết định

| Upstream outcome | Có cache không? | Hành vi khuyến nghị |
| --- | --- | --- |
| `200 OK` + body hợp lệ | Có nếu contract cho phép | Put normalized immutable snapshot, TTL phù hợp |
| `204 No Content` | Tùy semantic | Không mặc định coi là NOT_FOUND |
| `304 Not Modified` | Cập nhật metadata của **bản đã có** | Không tạo entry mới rỗng |
| `404 Not Found` | **Có điều kiện** negative caching | Marker ngắn, scoped key, invalidate khi record xuất hiện |
| `400 Bad Request` | Thường không | Sửa input/validation, không coi là cacheable data |
| `401 Unauthorized` | Không | Refresh/rotate credential theo policy, kiểm scope |
| `403 Forbidden` | Không | Fail theo quyền, tránh cache denial thành global not-found |
| `408/timeout` | Không cache lỗi như value | Retry có giới hạn hoặc stale-if-error được cho phép |
| `429 Too Many Requests` | Không cache như product | Tôn trọng rate budget và Retry-After |
| `5xx` / gateway error | Không | Breaker/backoff/fallback có điều kiện |
| Body không hợp schema | Không | Báo lỗi contract/decoder, không lưu corrupt object |
| Business error trong `200` | Tùy mã nghiệp vụ | Validate nội dung, không coi mọi `200` là success |

Đừng **gộp lỗi client, lỗi vendor và cache MISS** vào cùng một kiểu `null`. Không được đổi một `403` thành “không tìm thấy sản phẩm” rồi cache trong một vùng chung cho mọi account.

### 6.2. Negative caching của 404

Ví dụ sản phẩm bị yêu cầu 3.000 lần/giây nhưng chưa tồn tại. Nếu không giữ negative marker, mỗi request có thể gọi vendor. Có thể cache **NOT_FOUND** trong vài giây nếu:

- `404` thực sự nghĩa resource không tồn tại, không phải “không được phép xem”.
- Giá trị tách theo tenant/account/market/locale nếu upstream `404` phụ thuộc các chiều này.
- Invalidation khi đối tác thêm sản phẩm hoặc đồng bộ catalog mới.
- TTL ngắn theo tốc độ tạo mới resource và contract.
- Không nhầm `404` tạm thời do hệ upstream eventually consistent với permanent absence.

Mô hình value domain:

~~~java
public sealed interface PartnerLookupOutcome
    permits Found, NotFound {}

public record Found(PartnerCard card, Instant fetchedAt)
    implements PartnerLookupOutcome {}

public record NotFound(Instant checkedAt)
    implements PartnerLookupOutcome {}
~~~

Một `NotFound` marker nên có **cache name/TTL riêng** với `Found` nếu policy khác. Để giữ code dễ kiểm chứng, có thể tạo hai cache/adapter paths. `@Cacheable` mặc định không cache method exception; muốn negative caching phải chuyển **chỉ 404 đủ điều kiện** thành domain marker và thực thi policy riêng, không bắt mọi exception thành `NotFound`.

### 6.3. 429 và Retry-After là tín hiệu điều tiết, không phải dữ liệu sản phẩm

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
~~~

`Retry-After` có thể là số giây hoặc HTTP date. Đây là **gợi ý từ upstream về thời điểm nên thử lại**, không phải TTL của catalog value. Khi nhận 429:

- Giảm outbound concurrency/rate và tôn trọng Retry-After theo policy.
- Đừng retry ngay bằng hàng trăm threads; tránh thundering herd.
- Gắn quota theo credential/partner account nếu nhà cung cấp phân bổ như vậy.
- Nếu có cached snapshot được phép stale, cân nhắc fallback thay vì đánh vendor tiếp.
- Nếu không có snapshot hợp lệ, fail hoặc trả lỗi domain rõ, không trả 200 fabricated.
- Phân biệt `429` do vendor và `429` do chính API của bạn giới hạn người dùng.

### 6.4. Lỗi 401/403 cũng có thể làm dữ liệu cũ trở nên không được phép

Nếu partner account vừa bị thu hồi quyền, **snapshot trước đó có thể vẫn nằm trong Redis**. Cache scope theo account ID là cần nhưng không đủ: read path phải kiểm tra hiệu lực quyền và revocation policy. Với dữ liệu cần thu hồi tức thời, dùng fail-closed/bypass/authorization version và invalidate kịp thời; không phục vụ value cũ chỉ vì TTL còn.

## 7. TTL, upstream Cache-Control và freshness nhiều tầng

### 7.1. TTL nội bộ không phải độ mới tuyệt đối

Giả sử:

~~~text
T0: Partner thay name từ rev10 sang rev11
T1: Ứng dụng vẫn đang giữ cache rev10 với TTL còn 25 giây
T2: API GET trả HIT rev10
~~~

Ngay cả khi TTL 30 giây, response có thể stale sau cập nhật upstream. Nếu partner chỉ cung cấp polling mỗi 5 phút, không thể cam kết phát hiện update trong 10 giây mà không có signal/version khác.

Đặt **hai giới hạn riêng**:

1. **Freshness budget:** dữ liệu được phép cũ tới mức nào đối với nghiệp vụ.
2. **Cache residency/retention:** entry được lưu trong RAM/Redis bao lâu theo quyền/chi phí/giấy phép.

Một entry có thể **được phép lưu** lâu hơn thời gian **được phép phục vụ như fresh** nếu ứng dụng hỗ trợ validation/stale policy an toàn, nhưng điều đó phải được thiết kế tường minh.

### 7.2. Có nên dùng TTL nhỏ nhất của các giới hạn?

Một quy tắc bảo thủ khi vendor metadata đáng tin và được phép cache:

~~~text
effective_fresh_ttl =
    min(
       business_freshness_budget,
       vendor_cacheable_freshness_remaining,
       internal_operational_cap
    )
~~~

Chỉ áp dụng nếu những giới hạn đó có cùng semantics và không bị policy khác ghi đè. Ví dụ `Cache-Control: no-store` hoặc quy định không lưu không phải `TTL=0` tùy chọn: **không được lưu**. Với response authenticated, phải tuân thủ cacheability/contract cho account.

`Age` của upstream HTTP cache, `Date` và network delay có thể ảnh hưởng **remaining freshness**; đừng vô tình reset `max-age=60` mỗi lần proxy nhận lại value đã có tuổi 55 giây rồi giữ đủ 60 giây mới.

### 7.3. TTL theo từng loại dữ liệu và per-result metadata

| Cache | Nội dung | TTL minh họa | Lý do |
| --- | --- | --- | --- |
| `partner-catalog-card` | Tên, category, mô tả | 30–120 giây | Read-heavy, thay không liên tục |
| `partner-quote` | Quote tính cho account/tuyến cụ thể | 5–15 giây | Giá nhanh hết hiệu lực |
| `partner-not-found` | 404 được xác minh | 2–10 giây | Không chặn resource mới xuất hiện lâu |
| `partner-reference` | Mã vùng/thông số ít đổi | Vài phút/giờ | Có version/refresh contract |
| `partner-inventory` | Snapshot chỉ để hiển thị | Rất ngắn hoặc không cache | Checkout vẫn xác minh nguồn |

**Các con số chỉ minh họa**, không phải mặc định sản xuất. Khi ứng dụng cần TTL theo trường `quoteExpiresAt` hoặc `validUntil` của từng response, cache manager TTL cố định có thể không đủ; cần API/provider hỗ trợ per-entry expiry hoặc adapter tự quyết định trước khi trả.

### 7.4. Không nhân TTL vô hạn bằng mỗi lần HIT

Một `expireAfterAccess` local có thể giữ một hot entry mãi nếu liên tục được đọc. Nếu business yêu cầu giới hạn độ mới từ lúc fetch, `expireAfterAccess` **không được làm freshness bound duy nhất**. Dùng absolute expiry/version check, kết hợp access eviction nếu cần dọn key lạnh.

### 7.5. Jitter và TTL đồng loạt

Nếu preload 100.000 sản phẩm cùng TTL 60 giây, cả tập có thể hết hạn gần nhau, tạo một đợt vendor calls lớn. Thêm **TTL jitter có giới hạn theo freshness contract**, trải đều refresh jobs và chỉ prewarm hot keys; không tăng TTL vượt hạn cho phép để né burst.

TTL jitter của mỗi key là **cơ chế vận hành**, khác chọn TTL nghiệp vụ cho cả loại dữ liệu. Đừng để jitter vô tình kéo `validUntil` của quote qua hạn.

### 7.6. Freshness còn phụ thuộc các tầng phía trên

~~~text
Vendor -> Redis L2 -> Caffeine L1 -> HTTP CDN -> Browser
~~~

Redis TTL 30 giây nhưng CDN `s-maxage=120` có thể giữ response cũ lâu hơn; Caffeine L1 cũng có thể không được invalidated khi Redis L2 bị xóa. Phải vẽ dependency/invalidation cho **mọi tầng**, không áp công thức đơn giản rằng độ cũ tối đa bằng TTL ngắn nhất.

## 8. HTTP ETag, Last-Modified và conditional GET của upstream

### 8.1. Lợi ích conditional GET

Nhiều API hỗ trợ validator:

~~~http
GET /v2/catalog/items/SKU-42 HTTP/1.1
If-None-Match: "item-SKU-42-r10"
~~~

Nếu representation đã chọn chưa thay đổi:

~~~http
HTTP/1.1 304 Not Modified
ETag: "item-SKU-42-r10"
Cache-Control: max-age=60
~~~

Ứng dụng có thể giữ **body đã cache** và cập nhật metadata/freshness theo HTTP semantics, giảm payload và JSON decode. Nhưng **304 vẫn là một lượt gọi vendor**, có thể tính vào request quota, pricing và network latency; nó chỉ tiết kiệm bytes/source processing tùy vendor.

### 8.2. Cache entry phải giữ payload và validator cùng scope

~~~text
cache entry:
    identity: partner + account + sku + market + locale + currency
    payload: PartnerCard rev10
    etag: "item-SKU-42-r10"
    fetchedAt: ...
    freshUntil: ...
    staleUntil: ...
    sourceSchemaVersion: v2
~~~

Chỉ gửi `If-None-Match` nếu validator thuộc **đúng resource/representation variant**; không dùng ETag tiếng Việt cho kết quả tiếng Anh hoặc token của account khác. `Vary` và negotiation theo `Accept`/`Accept-Language` ở tầng HTTP có thể ảnh hưởng validator.

### 8.3. 304 không phải NOT_FOUND hay response rỗng

Khi nhận `304`, client phải có stored entry phù hợp để tiếp tục dùng body. Nếu cache đã bị evict, invalidated hoặc mất payload, 304 **không thể biến thành một `PartnerCard` rỗng**. Thực hiện một unconditional fetch có giới hạn hoặc fail rõ theo policy.

Không cache một object `null`/empty và reset TTL cho 304 không có body. Metadata cache mới phải được áp vào **đúng entry** và tránh race với update mới hơn.

### 8.4. ETag có thể thay đổi do định dạng hoặc encoding

Nếu vendor trả payload khác theo locale, market, scope, API version hoặc `Content-Encoding`, strong ETag cần nhất quán với representation bytes theo semantics HTTP. Không giả định `revision=10` duy nhất là strong ETag đúng cho mọi bản JSON/compressed variant.

`Last-Modified`/`If-Modified-Since` hữu ích khi upstream cung cấp, nhưng có hạn chế về độ phân giải và phải dùng đúng resource/representation. Trong nhiều trường hợp, ETag phù hợp hơn khi có một identifier version đáng tin.

### 8.5. Khi nào conditional refresh có ích?

Nếu body sản phẩm lớn và ít thay, `304` giảm băng thông. Nếu API quota tính **mỗi request**, việc revalidate quá thường xuyên vẫn làm hết quota. Đo `200/304 ratio`, egress bytes, response latency, quota consumed và source change rate trước khi quyết định refresh cadence.

## 9. Chống cache stampede và tôn trọng hạn mức của đối tác

### 9.1. Shared cache không tự gộp loader trên toàn hệ

Giả sử Redis vừa evict key hot `partner:SKU-42`:

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant C as Shared Redis
    participant P as Partner API
    A->>C: GET SKU42
    B->>C: GET SKU42
    C-->>A: MISS
    C-->>B: MISS
    A->>P: GET SKU42
    B->>P: GET SKU42
    P-->>A: 200 rev10
    P-->>B: 200 rev10
    A->>C: PUT rev10
    B->>C: PUT rev10
~~~

Ngay cả khi hai JVM dùng **cùng Redis**, cả hai vẫn có thể gọi đối tác. Khi 1.000 requests cùng key MISS, đây là **cache stampede**. Với dịch vụ có quota, một đợt MISS có thể làm xuất hiện `429`, sau đó retry đè thêm traffic lên vendor.

### 9.2. Single-flight theo key trong JVM

Gộp các loader đang xử lý cùng một cache key trong một process:

~~~text
inFlightLoads: Map<CanonicalKey, Future<Result>>

onMiss(key):
    if existing future for key:
        await existing future within caller deadline
    else:
        create one future that calls partner
        all concurrent callers wait on same future
        remove entry on completion/failure
~~~

Đây là pseudo-code. Cần xử lý cancellation, timeout, failed futures, memory bounds cho map và semantics của lỗi trả tới từng caller. Caffeine `Cache.get(key, mappingFunction)` có thể giúp atomic compute theo key trong **một JVM**. Spring `@Cacheable(sync=true)` dựa vào khả năng provider; **không mặc định tạo distributed lock xuyên nhiều JVM**.

### 9.3. Phối hợp distributed loader có điều kiện

Khi rất nhiều JVM dùng cùng một tài khoản vendor và key hot, có thể thiết kế một cơ chế load coordination:

~~~text
1. Cache MISS ở JVM A.
2. A giành quyền load có lease/owner token.
3. JVM B thấy một loader đang hoạt động:
   chờ có deadline, hoặc dùng stale hợp lệ, hoặc trả lỗi có kiểm soát.
4. A gọi vendor và nhận revision/fetchedAt.
5. A chỉ PUT nếu generation và quyền load còn hợp lệ.
6. A công bố kết quả/giải phóng lease đúng owner.
~~~

Với Redis, lock acquisition có thể dùng `SET key token NX PX ...` theo thiết kế, nhưng **không được chỉ dùng `SETNX` rồi xóa lock vô điều kiện**. Release cần kiểm owner token; lease hết trong khi A vẫn gọi vendor có thể cho B bắt đầu loader mới. **Fencing hoặc revision-aware guarded put** cần thiết nếu loader cũ có thể ghi đè bản mới. Không suy lock Redis là transaction ACID giữa vendor, Redis và DB.

### 9.4. Single-flight không giới hạn số key khác nhau

Nếu cùng lúc có **10.000 SKU khác nhau** MISS, mỗi key chỉ một loader vẫn có thể tạo 10.000 outbound calls. Do đó cần **global/tenant/vendor quotas**:

| Cơ chế | Giới hạn thứ gì? | Điều cần tránh |
| --- | --- | --- |
| Semaphore/bulkhead | In-flight outbound requests | Queue dài vô hạn làm tăng p99 |
| Token bucket/rate limiter | Request rate theo API key/tenant | Per-JVM limit bỏ qua tổng rate của 20 JVM |
| Bounded queue | Số requests đang đợi | Giữ hàng trăm nghìn futures trong heap |
| Deadline/timeout | Tổng thời gian mỗi request được phép chờ | Timeout riêng từng retry vượt API deadline |
| Retry budget | Tổng số lượt gọi bổ sung | Retry storm khi vendor lỗi |
| Circuit breaker | Giảm calls khi vendor mất khả dụng | Breaker vĩnh viễn không cho phục hồi |
| Early refresh budget | Nạp lại hot keys trước expiry | Nạp lạnh không có nhu cầu, tốn quota |

Khi vendor cấp quota theo **partner account**, phải điều phối theo cùng account trên các JVM. Một limit 100 RPS/JVM với 20 JVM **không bằng** quota 100 RPS toàn account.

### 9.5. Retry và 429 phải đi cùng nhau

Giả sử vendor trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

Không retry đồng loạt ngay. Đưa tín hiệu này vào bộ điều tiết outbound theo account, áp backoff có jitter, giới hạn retry và tôn trọng request deadline. Với `GET` an toàn/idempotent, một số lỗi tạm thời có thể retry **nếu ngân sách cho phép**. Với `POST` tạo reservation/charge, không retry tự động nếu chưa có idempotency contract và trạng thái giao dịch rõ.

### 9.6. Cần giới hạn cache prewarm lẫn background refresh

Prewarm nhiều key lạnh có thể tiêu quota trước khi request người dùng đến. Early refresh nên ưu tiên:

- Key có số request cao và source latency đắt.
- Entry gần hết freshness và còn nhu cầu.
- Các key không chứa dữ liệu phải purge vì revoke/retention.
- Có rate budget riêng cho refresh jobs và request người dùng.
- Có cơ chế dedupe với on-demand loader.
- Có cancellation khi namespace/schema/generation đổi.

Không tăng TTL vô hạn chỉ để giảm quota; phải giữ freshness/giấy phép.

## 10. Timeout, circuit breaker và graceful degradation

### 10.1. Phân biệt ba nguồn lỗi

~~~text
Ứng dụng gọi GET:
  (A) Redis cache ERROR          -> chưa biết key có entry hay không
  (B) Redis cache MISS           -> không có entry phù hợp
  (C) Partner API ERROR          -> upstream bị timeout, 429, 5xx...
~~~

Ba loại không được gộp làm một `null`. Nếu Redis bị lỗi và mọi request lập tức chuyển thành outbound call, outage Redis có thể thành **vendor rate-limit storm**.

### 10.2. Định nghĩa chính sách theo mức độ quan trọng

| Dữ liệu/công việc | Vendor lỗi, còn stale snapshot | Vendor lỗi, không có snapshot |
| --- | --- | --- |
| Mô tả sản phẩm tham khảo | Có thể dùng stale trong bound công bố | Trả lỗi/placeholder rõ, không bịa data |
| Gợi ý địa chỉ không quyết định | Có thể trả gợi ý gần nhất nếu được phép | Cho user nhập tay nếu UX cho phép |
| Phí ship để tham khảo | Có thể hiển thị estimate kèm thời điểm | Báo chưa thể tính, không cam kết giá |
| Giá chốt tại checkout | Không dùng snapshot quá điều kiện hợp đồng | Fail hoặc yêu cầu lấy quote authoritative |
| Inventory để giữ chỗ | Không dùng stale cho quyết định đặt | Trả lỗi hoặc retry kiểm tra có giới hạn |
| Phân quyền đã thu hồi | Không phục vụ stale nếu chưa xác thực | Fail closed |
| Dữ liệu hợp đồng cấm lưu | Không dùng stale | Theo lỗi provider/contract |

Nếu fallback sang **nhà cung cấp khác**, không mặc định hai nguồn có cùng coverage, đơn vị tiền, tọa độ, cách làm tròn hay legal semantics. Ánh xạ domain/quality và báo provenance khi cần.

### 10.3. Stale-if-error phải có tuổi tuyệt đối

Một cache entry có thể mang:

~~~java
public record CachedPartnerValue<T>(
    T value,
    String sourceRevision,
    Instant fetchedAt,
    Instant freshUntil,
    Instant staleUntil,
    String partnerAccountScope
) {}
~~~

Read policy:

~~~text
Nếu now <= freshUntil:
    dùng value nếu scope/authorization hợp lệ.
Nếu freshUntil < now <= staleUntil:
    chỉ dùng theo stale-while-revalidate hoặc stale-if-error
    nếu endpoint cho phép, với refresh budget.
Nếu now > staleUntil:
    không dùng nữa, dù Redis key còn tồn tại.
Nếu upstream trả 401/403/revocation:
    không áp stale fallback trừ khi security contract rõ ràng cho phép.
~~~

Đây là pseudo-code; production cần một **clock đáng tin**, tránh lệch thời gian giữa nhiều JVM/region, và có quy tắc rõ cho `now==boundary`. Nếu cache backend xóa value ngay khi hết fresh TTL, không còn payload để phục vụ stale-if-error; phải thiết kế lưu **stale window** riêng, đồng thời bảo đảm retention/giấy phép cho phép.

### 10.4. Circuit breaker không quyết định tính đúng đắn

Circuit breaker có thể ngưng gọi vendor khi lỗi vượt ngưỡng, giúp bảo vệ thread pool và quota. Nhưng breaker **không tự cho phép trả stale**, không biết token đã bị revoke hoặc value nào hết hạn nghiệp vụ. Nhánh breaker-open vẫn phải thực hiện domain fallback policy.

### 10.5. Deadline end-to-end thay vì timeout chắp vá

Ví dụ một API caller có deadline 250 ms:

~~~text
request budget = 250 ms
  cache GET max       = 15 ms
  partner HTTP call   = 120 ms
  retry budget        = 0 hoặc một lần rất ngắn nếu còn thời gian
  decode + response   = phần còn lại
~~~

Các số chỉ minh họa. Không đặt Redis timeout 500 ms, vendor timeout 1 giây và 3 retries rồi kỳ vọng p99 API dưới 250 ms. Deadline cần truyền xuyên qua hàng đợi, locks, retries, circuit breaker và HTTP client; khi không còn đủ budget, không khởi động lượt gọi mới.

### 10.6. Lỗi cache PUT khác lỗi vendor GET

~~~text
Cache MISS
  -> Vendor GET 200, nhận snapshot hợp lệ
  -> Redis PUT bị OOM/timeout
~~~

Nếu Redis chỉ là performance cache, có thể **trả snapshot vendor hợp lệ** và ghi nhận cache write failure, nhưng những request sau vẫn MISS và cần bounded outbound calls. Nếu Redis còn giữ data khác như idempotency/lock, không được bỏ qua lỗi ghi của chức năng nghiệp vụ bắt buộc.

**Đừng che lỗi cache EVICT sau revocation/update:** cache có thể tiếp tục phục vụ snapshot cũ ở nhiều JVM. Cần replay/retry/invalidation event bền vững hoặc buộc read path revalidate.

## 11. Invalidation, webhook, polling và stale-fill từ đối tác

### 11.1. Ai thông báo khi vendor thay dữ liệu?

Không như local DB nằm dưới transaction của mình, nguồn bên ngoài có thể thay đổi mà ứng dụng **không trực tiếp biết**. Các tín hiệu thường có:

- Webhook `ProductChanged(revision)` từ provider.
- Polling theo `updatedSince`/`revision`/`cursor`.
- Conditional GET dựa trên ETag/Last-Modified.
- TTL tự hết và fetch lại khi nhu cầu phát sinh.
- Explicit user action buộc refresh một key.
- Scheduled reconciliation khi webhook delivery không đủ tin cậy.

Mỗi tín hiệu có **chi phí, độ trễ và failure mode** khác nhau. Webhook được gửi nhanh nhưng có thể trễ, lặp, sai thứ tự hoặc bị bỏ lỡ; polling có latency theo interval, điều kiện lọc và độ ổn định của pagination.

### 11.2. Webhook phải được xác minh trước khi invalidate

Một webhook không được xác thực có thể khiến kẻ tấn công gửi hàng ngàn yêu cầu xóa cache, tạo stampede hoặc spoof giá. Cần:

- Xác thực chữ ký/HMAC hoặc cơ chế xác thực được vendor hỗ trợ.
- Kiểm timestamp/replay window/event ID nếu contract có.
- Ràng buộc vendor account/tenant với resource có thẩm quyền.
- Validate payload/schema và chỉ chấp nhận event type đã biết.
- Dedupe event, idempotent processing và retry.
- Rate limit cho webhook receiver và queue worker.
- Không ghi payload PII/secret vào logs.

Không tin `productId` trong một webhook chưa xác thực để xóa vô hạn nhóm cache của các tenant khác.

### 11.3. Webhook đến muộn không được ghi đè phiên bản mới

~~~text
T0: Cache đang có PartnerCard revision 10
T1: Webhook rev12 tới trước, ứng dụng invalidate/load rev12
T2: Webhook rev11 tới muộn
T3: Nếu xử lý “set rev11” mù -> cache quay về dữ liệu cũ
~~~

Thiết kế idempotent:

~~~text
if incomingRevision <= currentKnownRevision:
    ignore stale event
else:
    advance minimumRequiredRevision
    invalidate or schedule refresh for affected keys
~~~

Chỉ so sánh revision nếu **provider định nghĩa thứ tự revision đáng tin trên đúng resource/account**. Nếu vendor dùng UUID ngẫu nhiên hoặc revision reset sau migration, không tự so lexicographic để xác định mới/cũ. Khi không có revision đáng tin, invalidation-only + conditional refetch/TTL/reconcile có thể an toàn hơn push dữ liệu từ webhook vào cache.

### 11.4. Stale-fill: loader cũ ghi sau một invalidation hợp lệ

~~~mermaid
sequenceDiagram
    participant R as Reader JVM A
    participant V as Vendor API
    participant W as Webhook worker
    participant C as Redis Cache
    R->>C: GET SKU42 -> MISS
    R->>V: GET SKU42
    V-->>R: Snapshot rev10
    Note over R: Pause trước cache PUT
    W->>C: Invalidate SKU42, require rev11
    R->>C: PUT rev10
    Note over C: Bản rev10 hồi sinh nếu PUT mù
~~~

Không chỉ gọi `cache.evict(key)` sau webhook rồi cho rằng mọi đọc sau đều đúng. Loader đã fetch trước sự kiện có thể put muộn.

Cách bảo vệ:

1. Ghi **generation/epoch** hoặc minimum required revision cho key.
2. Loader chụp generation trước khi gọi vendor.
3. Khi webhook cập nhật resource, tăng generation/required revision.
4. Cache PUT chỉ thành công nếu generation **vẫn khớp** và loaded revision không cũ hơn watermark.
5. Nếu từ chối PUT, read path quyết định **retry fetch** hoặc trả lỗi/stale theo contract, không tự cho phép trả rev10.
6. Redis guarded put phải thực hiện **check + set nguyên tử**; đọc generation rồi SET tách biệt vẫn có race.

Nếu dùng Redis Lua trên Cluster với nhiều key, các key liên quan thường cần **cùng hash slot**; hash tag cần cân đối để không tạo hotspot. Trong Caffeine local, lock/generation mỗi JVM không bao phủ các JVM khác.

### 11.5. Polling và reconciliation khi event bị mất

Có thể chạy task:

~~~text
Every bounded interval:
    fetch vendor changes since checkpoint
    dedupe by vendor/account/resource/revision
    advance checkpoint after durable processing
    invalidate affected cache keys
    record lag, failures, retries
~~~

Đừng nâng checkpoint trước khi xử lý event bền vững nếu không muốn mất update khi worker crash. Nếu cursor mất hiệu lực hoặc retention đã trôi, thực hiện full reconciliation/clear có kiểm soát, **không giả vờ đã bắt kịp**.

### 11.6. Cập nhật nguồn do chính ứng dụng tạo

Nếu ứng dụng gọi API đối tác để **ghi** dữ liệu (ví dụ đổi địa chỉ liên hệ), kết quả ghi có thể chỉ là `202 Accepted`, chưa áp dụng ngay. Không invalidate rồi lập tức GET snapshot cũ và cho cache là mới. Phải hiểu asynchronous consistency của vendor, dùng status polling/event/expected revision hoặc idempotency workflow cho write.

`POST` tạo reservation/payment có **side effect** không phải ứng viên “cache kết quả gọi API” chỉ bằng request body key. Idempotency key dùng để chống **thực hiện giao dịch lặp**, khác cache TTL cho GET read model. Không thay thế đảm bảo giao dịch bằng một result cache best-effort.

## 12. Bảo mật, quyền lưu dữ liệu và vòng đời của bản cache

### 12.1. Cache key có account ID vẫn chưa đủ khi quyền thay đổi

Giả sử account `partner-account-08` có quyền đọc bảng giá theo hợp đồng A ở `T0` và kết quả được cache 10 phút. Đến `T1`, nhà cung cấp thu hồi quyền; tại `T2` ứng dụng vẫn có thể HIT Redis và trả dữ liệu **không còn được phép sử dụng**.

Cần thiết kế:

- Kiểm tra quyền của caller **trước cache HIT** và phạm vi dữ liệu upstream account.
- Khi có revoke signal, invalidate mọi key thuộc scope; cân nhắc authorization-version/generation.
- Nếu không có kênh thông báo đủ tin cậy, dùng TTL ngắn hoặc bỏ cache dữ liệu nhạy cảm.
- Không cache `403` của một account rồi trả như NOT_FOUND cho account khác.
- Với quyền phải thu hồi ngay, fail closed khi không thể xác minh tính hợp lệ.

### 12.2. Phân loại scope chia sẻ

| Scope | Ví dụ | Quyết định cache |
| --- | --- | --- |
| Public toàn cầu | Mã quốc gia công khai | Shared cache nếu giấy phép cho phép |
| Theo vendor account | Giá hợp đồng của đối tác | Tách account trong key và quyền truy cập |
| Theo tenant | Danh mục riêng từng tổ chức | Tách tenant và business rules |
| Theo user | Gợi ý cá nhân, PII | Tránh shared cache hoặc kiểm soát chặt |
| Theo phiên/request | One-time quote, signed URL | Thường không tái sử dụng |
| Theo transaction | Payment authorization | Không xem result cache là transaction/idempotency log |

Không đánh đồng phương thức HTTP `GET` với tính công khai. GET mang OAuth token có thể trả khác nhau theo scope, quota hoặc đặc quyền.

### 12.3. Giữ DTO tối thiểu, không cache nguyên response tùy tiện

~~~json
{
  "sku": "SKU-42",
  "name": "Bàn phím",
  "signedDownloadUrl": "https://files.example.test/?signature=secret",
  "customerEmail": "customer@example.test",
  "internalPartnerToken": "sensitive-value"
}
~~~

Chỉ giữ các trường cần thiết và **được phép lưu**. Signed URL và token có tuổi ngắn, PII có retention/quyền xóa; đừng nhét cả body `200` vào Redis cho tiện. Nếu phải lưu PII: áp TLS, ACL, encryption-at-rest, hạn giữ, kiểm toán và cơ chế xóa xuyên cache/backups theo chính sách.

Không log raw partner response, `Authorization`, key chứa PII hoặc secrets trong tracing/metrics.

### 12.4. Không cho input của user quyết định URL outbound tùy ý

Một parameter kiểu `?partnerUrl=http://127.0.0.1/...` không được đưa thẳng vào HTTP client. Đó là nguy cơ **SSRF**. Giới hạn vendor endpoints bằng allowlist cấu hình, xác thực DNS/network egress/redirect và không cho custom headers từ client thay `Host` hoặc `Authorization` rồi cache kết quả dưới key thiếu chiều.

### 12.5. Cache poisoning khi thiếu dimension

~~~text
Application cache key: product:SKU42
Vendor body phụ thuộc header: X-Market=VN hoặc X-Market=US
Ứng dụng không đưa market vào key.

Lần đầu US -> ghi giá US.
Lần sau VN -> HIT nhầm giá US.
~~~

Cách sửa là xác định mọi input ảnh hưởng representation, validate giá trị được phép và xây **canonical semantic key**. Không thêm vô tội vạ mọi header vào key: token/trace/cookie có thể làm fragmentation hoặc rò dữ liệu.

### 12.6. Purge cần tính cả các bản sao

Một yêu cầu xóa dữ liệu có thể liên quan:

- Redis L2 và Caffeine L1 tại nhiều JVM.
- HTTP/CDN caches nếu ứng dụng phát public representations.
- Redis snapshots, persistence, backups và disaster-recovery copies.
- Event logs/dead-letter queues chứa bản payload.
- Prewarm jobs có thể tải lại record vừa bị xóa.
- Result cache/list cache tham chiếu resource đó.

Thiết kế delete propagation, tombstone/version watermark, thời hạn backup retention và kiểm tra quyền access. Xóa một Redis key **không tự bảo đảm dữ liệu đã biến mất khỏi toàn hệ**.

## 13. Capacity, quan sát và tính chi phí gọi dịch vụ ngoài

### 13.1. Đo end-to-end, không chỉ cache HIT

| Nhóm | Metric | Mục tiêu |
| --- | --- | --- |
| API của mình | request p50/p95/p99, errors, timeouts | Người dùng có được lợi không? |
| Cache | hit/miss/error theo cache name và scope class | Phân biệt cache lỗi với không có key |
| Vendor HTTP client | requests/s, response code, retry attempts | Giảm outbound calls thực sự |
| Vendor RTT | connect/TTFB/total latency | Thấy network và source bottleneck |
| Quota | remaining calls, 429, retry-after, account usage | Không vượt rate limit |
| Cache stampede | in-flight loader, duplicate source calls | Tránh gọi trùng khi MISS |
| Payload/region | bytes/entry, entry count, eviction/expiration | Giữ trong RAM budget |
| Redis | GET/SET latency, used_memory, evicted_keys | Backend cache có khỏe không? |
| Caffeine | estimatedSize, hit rate, heap/GC | Local RAM/GC có hợp lý? |
| Freshness | age-at-serve, revision mismatch | Không trả data quá cũ |
| Invalidation | webhook/CDC lag, polling checkpoint | Có nhận update kịp không? |
| Fallback | stale-served, stale-age, fail-closed | Outage có bị che bằng stale sai? |
| Chi phí | chargeable calls, network bytes, cache infra | Có tiết kiệm ròng? |

Không dùng `sku`, `userId`, raw cache key, request ID hoặc token làm labels có cardinality vô hạn. Dùng partner, endpoint template, outcome, response class, region và các nhóm scope có số lượng hữu hạn.

### 13.2. Ví dụ tính số lượt gọi tiết kiệm

Giả sử **500 request/giây** ổn định và trước cache mỗi request gọi vendor một lần; sau cache HIT 90%, tạm bỏ qua retries, revalidation và refresh để thấy phần cơ bản:

~~~text
Baseline outbound calls/day:
    500 × 86.400 = 43.200.000

Cache MISS calls/sec:
    500 × (1 - 0,90) = 50

Cache MISS calls/day:
    50 × 86.400 = 4.320.000

Potential calls avoided/day:
    43.200.000 - 4.320.000 = 38.880.000
~~~

Đây là **số giả định để học phép tính**, không phải benchmark của hệ nào. `304` cũng có thể tính vào quota; prewarm, retries, multi-JVM duplicate loads và refresh tăng lượt gọi thực.

Với phí mỗi lượt gọi là `c`, và chi phí Redis/cache/ops thêm là `M` mỗi ngày:

~~~text
net_savings/day =
    (baseline_chargeable_calls - actual_chargeable_calls) × c
    - M
~~~

Hãy lấy **actual partner HTTP calls** từ client metrics/billing, không suy nó bằng chính xác số cache MISS. Giá cước có thể theo tier, status code, payload hoặc minimum commitment nên công thức thực tế cần điều chỉnh.

### 13.3. Ước lượng RAM phải cộng metadata/overhead

~~~text
100.000 snapshots × 2 KiB average serialized payload
    = 200.000 KiB
    ≈ 195,3 MiB payload
~~~

Chưa gồm Redis keys, metadata, allocator/fragmentation, replica buffers hay Java object overhead. Entry p99 có thể lớn hơn trung bình nhiều lần. Dùng `MEMORY USAGE` trên key mẫu ở Redis, đo JVM live heap/GC nếu dùng Caffeine; không đặt Redis `maxmemory` bằng đúng payload sum.

### 13.4. 98% HIT nhưng stale vẫn là thất bại

~~~text
Cache HIT: 98%
Tuổi snapshot trung bình: 30 phút
Độ mới được phép: tối đa 60 giây sau upstream update
~~~

Không thể tuyên bố cache thành công chỉ vì hit rate cao nếu freshness contract bị vi phạm. Ngược lại, giảm TTL quá mạnh có thể làm vendor `429` rồi tăng API p99. Cần đo latency, rate limit, data age và correctness cùng một bộ thử nghiệm.

### 13.5. Đo staleness khi provider không có revision

Nếu provider cho revision đáng tin, có thể kiểm:

~~~text
servedRevision < minimumRequiredRevision
    -> stale violation khi không được phép
~~~

Nếu provider **không** công bố revision/timestamp update, `fetchedAt` chỉ cho biết **lần mình fetch**, không chứng minh data từ nguồn chưa thay. Có thể lấy samples để revalidate/poll theo budget và báo giới hạn đo lường; đừng cam kết SLO “phát hiện thay đổi sau 5 giây” khi không có kênh phát hiện.

### 13.6. Những cảnh báo vận hành đáng ưu tiên

- `429` tăng, quota remaining thấp hoặc vendor calls vượt ngân sách.
- Outbound retry attempts, circuit breaker open và upstream timeout tăng.
- Redis errors làm direct vendor fallback tăng đột biến.
- Duplicate loads/cold start hoặc purge gây cache stampede.
- Webhook lag, polling checkpoint lag, event reordering nhiều.
- Cross-tenant cache scope mismatch: đây là sự cố bảo mật.
- Caffeine heap/GC hoặc Redis eviction tạo hot-key churn.
- Stale responses vượt policy dù hit rate rất cao.

Tối ưu cache external API là **giảm calls và latency trong ngân sách correctness và quota**, không chỉ tăng một dashboard hit rate.

## 14. Kiểm thử cache external API: từ HIT cơ bản tới sự cố nhiều JVM

### 14.1. Chia thành nhiều cấp độ kiểm thử

| Cấp | Mục đích | Giới hạn |
| --- | --- | --- |
| Unit test canonical key | Mọi tham số ảnh hưởng body được key hóa đúng | Không chứng minh Spring proxy hay Redis |
| Spring integration test | `@Cacheable` HIT/MISS theo bean, serializer, TTL | Không chứng minh multi-JVM và vendor HTTP |
| HTTP mock-server test | Status/headers/ETag, timeout, Retry-After, decoding | Không phản ánh latency/quota thật của vendor |
| Redis/Testcontainers integration | Key prefix, expiry, OOM/error handling, serialization | Không chứng minh vendor production |
| Multi-process load/fault test | Stampede, shared cache, event loss, partition | Cần kiểm soát nguồn tải và contract |
| Staging/contract test | API thật hoặc sandbox, schema, quotas, webhook | Có thể chịu quota/cost, phải được cho phép |

Đừng chỉ mock `PartnerCatalogClient.fetch` rồi khẳng định client đã xử lý `429 Retry-After` đúng; đó là behavior của HTTP layer, cần test riêng bằng mock HTTP server hoặc sandbox có kiểm soát.

### 14.2. Test @Cacheable qua Spring proxy

Một mẫu integration test (điều chỉnh theo Spring Framework version; `@MockitoBean` có ở các phiên bản hỗ trợ bean override):

~~~java
@SpringBootTest
class PartnerCatalogServiceCacheTest {

    @Autowired PartnerCatalogService service;
    @Autowired @Qualifier("externalCacheManager")
    CacheManager cacheManager;

    @MockitoBean
    PartnerCatalogClient client;

    @BeforeEach
    void reset() {
        Cache cache = cacheManager.getCache("partnerCatalog");
        if (cache == null) throw new AssertionError("Missing cache");
        cache.clear(); // Chỉ cache test cô lập.
    }

    @Test
    void repeatedLookupSkipsSecondUpstreamCall() {
        CatalogLookup request = new CatalogLookup(
            "t17", "account08", "SKU-42", "VN", "vi-VN", "VND");

        PartnerCard card = new PartnerCard(
            "SKU-42", "Bàn phím", "VND", 129000L, 10L);

        Mockito.when(client.fetch(request)).thenReturn(card);

        assertEquals(card, service.getCard(request));
        assertEquals(card, service.getCard(request));

        Mockito.verify(client, Mockito.times(1))
            .fetch(request);
    }
}
~~~

Ví dụ lược imports, Spring test configuration và Redis test endpoint. Một test chạy trên `new PartnerCatalogService(client)` **không đi qua caching proxy**, nên hai lời gọi có thể chạy client hai lần dù annotation đúng. Khi dùng Caffeine/Redis trong test, đặt region/namespace riêng; **không xóa cache production** bằng `cache.clear()`.

### 14.3. Ma trận key isolation phải có

| Hai lần gọi | Kỳ vọng reuse | Lý do |
| --- | --- | --- |
| Cùng account, SKU, market, locale, currency | Có khi snapshot còn fresh | Hai request semantic tương đương |
| Khác tenant, cùng SKU | Không nếu access/value phụ thuộc tenant | Bảo vệ scope |
| Khác partner account | Không | Giá/quota/contract riêng |
| Khác market | Không nếu catalog/giá khác | Business rules khác |
| Khác currency | Không khi giá thay đổi | Không trả tiền sai đơn vị |
| Khác locale | Không nếu mô tả localized | Không trả sai ngôn ngữ |
| Thay OAuth token nhưng cùng quyền/account | Có thể | Token rotation không làm output khác |
| Đổi permission revision | Phải re-evaluate/invalidate | Account scope có thể đổi |
| Raw inputs khác nhưng canonical cùng nghĩa | Có nếu vendor contract xác nhận | Giảm fragmentation an toàn |
| Một field ảnh hưởng output nhưng không có trong key | **Test phải FAIL để phát hiện bug** | Nguy cơ cache poisoning |

Không chỉ assert hai values khác nhau: phải chứng minh **các upstream calls/keys** phù hợp, và kiểm tra authorization không được bypass khi result cache HIT.

### 14.4. Test HTTP outcomes bằng mock vendor

| Kịch bản HTTP | Kỳ vọng |
| --- | --- |
| `200` + body hợp lệ | Parse DTO, put một lần, hit request sau |
| `200` nhưng body `success=false` | Không cache như success nếu contract nói lỗi |
| `200` null/invalid schema | Không cache payload rỗng/corrupt |
| `404` đủ điều kiện | Negative marker TTL ngắn đúng scope |
| `404` tạm do upstream delay | Không biến thành permanent not-found |
| `401/403` | Không lưu auth denial như product |
| `429 Retry-After` | Giới hạn retry, điều tiết theo account, không put |
| `503`/timeout | Breaker/fallback chính sách, không vô hạn retry |
| `304` với đúng ETag | Dùng stored body, refresh metadata đúng |
| `304` khi body đã bị evict | Fetch unconditional trong budget hoặc fail rõ |
| ETag sai locale/account | Không dùng cached body của variant khác |
| Response `no-store`/license cấm | Không lưu dù body là `200` |

Nếu HTTP client test chỉ assert response status mà không xem cache contents và **outbound call count**, có thể bỏ sót lỗi “cache luôn lưu `404`” hoặc lỗi retry lặp vô hạn.

### 14.5. Test timeout và nguồn quota theo virtual/simulated time

Cần kiểm:

1. Deadline tổng của request vẫn áp sau Redis timeout và cả retry vendor.
2. `429 Retry-After` chặn lượt gọi mới theo account đúng mức.
3. Breaker OPEN không được làm cache HIT hợp lệ thành lỗi nếu policy có thể trả HIT.
4. Queue bounded: khi đầy, fail fast hoặc fallback hợp lệ, không giữ mọi request trong heap.
5. Retry có jitter, không retry vô hạn với `401`/`403`.
6. Bảo đảm business source khác có semantics tương đương nếu dùng secondary provider.

Với limiter/breaker, test bằng clock/virtual time nếu framework hỗ trợ; đừng dùng `Thread.sleep` ngẫu nhiên rồi assert tới từng mili giây.

### 14.6. Race test stale-fill có điều khiển thứ tự

~~~java
CountDownLatch oldLoaded = new CountDownLatch(1);
CountDownLatch allowPut = new CountDownLatch(1);

// Bên trong test adapter, không phải API Spring Cache mặc định:
long observedGeneration =
    cacheCoordinator.currentGeneration("account08", "SKU-42");

PartnerCard old =
    fakeVendor.loadSnapshot("SKU-42", 10L);

oldLoaded.countDown();

if (!allowPut.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out waiting for new revision");
}

boolean accepted = cacheCoordinator.putIfGenerationMatches(
    "account08", "SKU-42", observedGeneration, old);
~~~

Thread điều phối đợi `oldLoaded`, phát webhook `rev11` để tăng generation/required revision và invalidate, rồi `allowPut.countDown()`. Kỳ vọng `accepted == false`, snapshot `rev10` không hồi sinh trong shared Redis và response sau tuân theo freshness SLO.

**`cacheCoordinator` là adapter do ứng dụng định nghĩa, không phải method có sẵn của `RedisCacheManager`.** Trong Redis, check generation + put cần atomic; test phải có ít nhất hai processes nếu muốn chứng minh distributed race safety.

### 14.7. Test missed webhook và event out-of-order

~~~text
1. Cache rev10.
2. Tạm ngừng webhook consumer JVM B.
3. Vendor đổi rev11, event tới A nhưng B bỏ lỡ.
4. Khôi phục B.
5. B không được mù quáng phục vụ L1 rev10 ngoài freshness bound.
6. Replay/clear/revision check theo thiết kế.

Sau đó:
7. Gửi event rev12 trước rev11.
8. Xác nhận rev11 đến trễ không ghi đè snapshot rev12.
9. Gửi lại rev12 nhiều lần, kiểm idempotency.
~~~

Nếu dùng Redis Pub/Sub, offline subscriber không nhận replay. Một durable stream/broker có checkpoint hoặc cơ chế clear/revalidate khi reconnect là một phần của acceptance criteria, không phải chi tiết “để sau”.

### 14.8. Kiểm thử nhiều JVM thật

Hai threads trong một Spring context không chứng minh shared cache/distributed coordination. Chạy ít nhất **hai process/JVM**, chung Redis test và chung vendor mock:

~~~text
JVM A GET same SKU -> MISS -> partner request #1
JVM B GET same SKU -> Redis HIT -> partner count vẫn #1

Khi Redis key bị evict:
  A và B cùng GET.
  Đo partner duplicate load count trong budget.

Webhook rev11:
  B không được dùng L1 rev10 sau freshness bound,
  dù A đã invalidate Redis L2.
~~~

Các kịch bản cần có Redis restart, cache PUT OOM, vendor timeout, quota 429, schema mismatch, temporary DNS/TLS failure và account revoke. Chỉ fault-inject vào sandbox/staging được phép; **không chạy `FLUSHALL` hoặc `CONFIG SET maxmemory` trên Redis production/shared**.

### 14.9. So sánh ba cấu hình trên cùng workload

~~~text
A. Không cache result (gọi vendor trực tiếp).
B. Caffeine local trong mỗi JVM.
C. Redis shared giữa JVMs; có source limiter.
D. (Nâng cao) L1 Caffeine + L2 Redis với coherence gate.
~~~

Đo API p50/p95/p99, số vendor calls được tính phí, 429/timeout, Redis requests/RTT, Caffeine heap/GC, memory/evictions, stale served, correctness và chi phí. Không thay đổi đồng thời traffic mix, số JVM, quota và source latency rồi gán mọi khác biệt cho cache.

## 15. Runbook: chẩn đoán cache external API khi latency, quota hoặc freshness xấu đi

### 15.1. Xác nhận triệu chứng trước khi thay TTL

Một hệ đang có `API p99 = 2 giây` và vendor `429` tăng chưa chắc cần tăng TTL. Có thể Redis outage làm tăng MISS, refresh job gửi quá nhiều calls, hoặc một key thay đổi do requestId làm mỗi request thành cold.

Thu thập trong **cùng cửa sổ thời gian**:

~~~text
API request rate, p95/p99, errors/timeouts
Cache HIT/MISS/ERROR theo cache name và tier
Vendor outbound QPS theo account, 200/304/404/429/5xx
Retry attempts, Retry-After, rate-limit remaining
In-flight outbound loaders, queue depth, breaker state
Redis used_memory, evicted_keys, GET/SET errors
Webhook/polling lag, served snapshot age, revision mismatches
Cache key cardinality theo normalized request dimensions
~~~

Không tự kết luận “vendor chậm” khi client chờ connection pool hoặc retry nhiều vòng trong JVM.

### 15.2. Cây quyết định ưu tiên điều tra

~~~mermaid
flowchart TD
    A["API chậm, nhiều 429 hoặc stale"] --> B{"Cache lookup HIT/MISS/ERROR?"}
    B -- ERROR --> C["Redis connectivity, timeout, pool, fallback budget"]
    B -- MISS nhiều --> D{"Key/TTL/eviction hay invalidation?"}
    D --> E["Key canonicalization, hot set, memory, preload"]
    B -- HIT nhưng stale --> F["Freshness/authorization/version/revoke"]
    F --> G["Webhook lag, stale-fill, provider contract, L1/CDN"]
    C --> H{"Vendor outbound calls có tăng?"}
    E --> H
    H -- Có --> I["Limiter theo account, single-flight, breaker, jitter"]
    H -- Không --> J["Trace HTTP client, codec, queues, source latency"]
    G --> K["Bypass/fail closed hoặc invalidation và version guard"]
~~~

Sơ đồ chỉ là cách **ưu tiên giả thuyết**; cache miss, vendor timeout và dữ liệu stale có thể cùng tồn tại.

### 15.3. Khi vendor trả 429 hàng loạt

Ưu tiên:

1. Hạ outbound concurrency/rate theo quota và credential, tạm ngừng prewarm không cấp thiết.
2. Tôn trọng `Retry-After` và đặt retry budget; không retry bão.
3. Dùng shared cache hit đã được xác nhận hợp lệ để giảm số call.
4. Single-flight các hot keys, nhưng vẫn giới hạn tổng số **key khác nhau** đang load.
5. Nếu không có fresh snapshot, trả fallback hoặc lỗi theo business contract; không tự kéo dài giá/authorization stale.
6. Đo actual chargeable requests, 429, p99 và vendor quota sau thay đổi.

**Không tự tăng TTL của giá chốt thanh toán hay permission state** chỉ để giảm 429.

### 15.4. Khi HIT cao nhưng người dùng thấy giá/dữ liệu sai

Kiểm lần lượt:

- Cache key có thiếu tenant/account/market/currency/locale hoặc permission scope không?
- Vendor contract có đổi schema/cách tính/giấy phép mà namespace chưa đổi không?
- Ứng dụng có đang phục vụ quote quá `validUntil` không?
- Webhook có bị bỏ lỡ, đến sai thứ tự hoặc đang backlog không?
- Loader cũ có put sau invalidation không?
- Caffeine L1 hoặc HTTP CDN có giữ stale sau Redis DEL không?
- Một account bị revoke nhưng authorization vẫn chỉ được kiểm trong method `@Cacheable` HIT hay không?
- Source có thực sự cho revision/updatedAt đáng tin không?

Khi nghi có rò dữ liệu giữa tenants hoặc quyền bị thu hồi, ưu tiên **ngăn phục vụ sai** và điều tra bảo mật, không chỉ giảm latency.

### 15.5. Khi Redis hết dung lượng hoặc cache PUT lỗi

- `evicted_keys` tăng: có thể working set lớn hơn Redis memory budget hoặc preload quá rộng.
- `expired_keys` tăng: key hết TTL, không giống eviction vì RAM.
- Redis `SET -OOM`: cache populate thất bại nhưng GET key cũ có thể vẫn HIT.
- Redis process OOMKilled/restart: khác lỗi Redis `-OOM` từ command.
- Key prefix/schema rollout có thể tạo hai bộ cached values cùng tồn tại, tăng dung lượng tạm thời.

Đo memory của value, số key, TTL distribution, Redis RSS/allocator overhead, JVM GC và DB/vendor fallback load. Không dùng `FLUSHALL` để “fix nhanh” trên shared production Redis; dễ xóa data quan trọng và tạo dồn MISS.

### 15.6. Khi webhook bị trễ hoặc reconciliation không bắt kịp

Xác định event timestamp, checkpoint, processing time, retry/dead-letter, last successful poll và cursor retention. Nếu đã mất event ngoài retention, **không thể replay giả**; cần full reconciliation/clear/bypass có source budget.

Đặt freshness SLO theo **thời điểm nguồn thay đổi có thể quan sát** và report rõ giới hạn của signal. Với nguồn không có event/revision, polling interval tạo một mức bất định phải được chấp nhận hoặc có chiến lược read-through authoritative hơn.

### 15.7. Khôi phục sau sự cố và xác minh

Một thay đổi chỉ được coi là hiệu quả khi:

- p95/p99 và timeout rate giảm trên workload tương đương.
- 429/outbound requests trở lại budget của vendor.
- Không tăng stale-read violations hoặc trả dữ liệu sai scope.
- Redis/Caffeine memory và eviction ổn định.
- Webhook/polling lag trở lại phạm vi chấp nhận.
- Có canary/rollback và quan sát một chu kỳ TTL/refresh đầy đủ.

Không tuyên bố thành công chỉ vì cache HIT tăng ngay sau khi đổi TTL.

## 16. Bài thực hành tổng hợp: cache danh mục và phí vận chuyển từ hai đối tác

### 16.1. Bối cảnh

Một ứng dụng thương mại điện tử chạy ba Spring Boot JVM, dùng Redis shared cache và có tùy chọn Caffeine L1. Hai đối tác:

~~~text
Vendor Catalog API
  GET /v2/items/{sku}?market={market}&locale={locale}
  -> title, category, displayPrice, revision, ETag
  quota: theo partner account

Shipping Quote API
  POST /v1/quotes
  -> quoteId, fee, currency, validUntil
  quota: theo merchant account
  quote có thể hết hiệu lực nhanh
~~~

**Lưu ý:** `POST /v1/quotes` có thể tạo quote/resource/side effect. Không mặc định cache và bỏ qua request sau khi body giống nhau. Chỉ thiết kế reuse nếu **hợp đồng đối tác bảo đảm tính chất an toàn và tính hợp lệ của quote**; nếu không, cần gọi nguồn authoritative hoặc sử dụng quote ID/idempotency workflow riêng.

### 16.2. Ràng buộc nghiệp vụ

- Product description có thể được cache một khoảng hữu hạn theo vendor license.
- Display price chỉ tham khảo; giá chốt phải được xác minh theo quy trình checkout.
- Account A và B có thể nhận bảng giá khác nhau; **không được cache chéo**.
- Vendor có thể trả 429, timeout, 5xx hoặc webhook sai thứ tự.
- Không lưu access token, signed URL hoặc customer PII không cần thiết.
- Khi vendor revoke quyền, dữ liệu cũ không được phục vụ trái chính sách.
- Cache capacity/TTL/refresh phải bảo vệ cả RAM, Redis và outbound quota.
- Freshness/availability phải được định nghĩa riêng cho catalog và quote.

### 16.3. Nhiệm vụ thực hành

1. **Viết hợp đồng dữ liệu:** chỉ rõ từng field lấy từ partner nào, trường nào được cache, độ mới tối đa và trường nào cần authoritative read.
2. **Thiết kế key:** gồm vendor, API/schema version, trusted tenant/account, SKU, market, locale, currency nếu giá khác; encode/canonicalize và test collision.
3. **Cấu hình Spring Cache:** tạo `partnerCatalog` qua RedisCacheManager (hoặc Caffeine local cho vòng đầu), TTL/capacity/serializer rõ.
4. **HTTP client:** `RestClient` có timeouts/deadline, TLS, allowlisted host, credential scope và error mapping.
5. **Success caching:** cache chỉ `200`/payload hợp lệ được phép lưu; validate schema/revision; không cache exception.
6. **Negative 404:** thiết kế separate marker/region TTL ngắn nếu vendor `404` thực sự có nghĩa “không tồn tại”.
7. **Quota:** limiter theo partner account, max in-flight, retry budget, breaker và `429 Retry-After`.
8. **Stampede:** test 100 request cùng SKU và 100 SKU khác nhau; so local single-flight với distributed coordination.
9. **ETag:** giữ validator theo đúng variant, xử lý `304` khi có stored payload, không dùng 304 như empty response.
10. **Webhook:** xác minh chữ ký, dedupe, xử lý event rev11 đến sau rev12 và retry/reconciliation khi mất event.
11. **Stale-fill:** reader load rev10, webhook rev11 tới, reader put muộn; dùng atomic generation/requiredRevision guard.
12. **Account revoke:** invalidation scope và read authorization; không áp stale-if-error khi contract cấm.
13. **Shipping quote:** phân biệt cached estimate chỉ dùng hiển thị với quote có hiệu lực để chốt; không dùng result cache thay idempotency.
14. **Triển khai ba JVM:** chứng minh shared Redis giảm duplicated vendor calls, thử local Caffeine L1 bị mất invalidation event.
15. **Fault injection:** Redis timeout/OOM, vendor 429/503, expired ETag, malformed JSON, webhook offline, quota exhaustion; chỉ test trên staging/sandbox.
16. **Báo cáo:** API p99, vendor chargeable calls, Redis memory, cache HIT/MISS/ERROR, stale violations, retry load và chi phí ròng.

### 16.4. Bảng báo cáo đo lường

| Metric | Không cache | Caffeine từng JVM | Redis shared | L1 + L2 có coherence (nâng cao) |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Đo | Đo | Đo | Đo |
| Vendor chargeable calls/s | Đo | Đo | Đo | Đo |
| 429, retries, timeouts | Đo | Đo | Đo | Đo |
| Source calls duplicate/key | Đo | Đo | Đo | Đo |
| Cache HIT/MISS/ERROR | Không áp dụng | Đo | Đo | Đo theo tier |
| Redis GET/SET RTT | Không áp dụng | Không áp dụng | Đo | Đo |
| JVM heap/GC, Redis memory | Đo JVM | Đo | Đo | Đo |
| Stale served và age | Đo | Đo | Đo | Đo |
| Invalid event lag/replay | Không áp dụng | Đo nếu có | Đo | Đo |
| Data-scope/security failures | Đo | Đo | Đo | Đo |
| Cước vendor + cache cost | Đo | Đo | Đo | Đo |

Các ô “Đo” không phải số benchmark đã chạy. Dùng cùng traffic mix, quota và thời gian test; tách cold-start, warm-cache, TTL boundary, webhook update burst và provider outage. Không che lỗi/timeout khi tính p99 bằng cách chỉ chọn những request hoàn tất thành công.

### 16.5. Câu hỏi tự kiểm tra

- Tại sao cache kết quả gọi vendor không chỉ là một tối ưu SQL?
- Một upstream `200` có luôn được phép cache không?
- Vì sao key cần partner account và tenant khi có dữ liệu theo hợp đồng?
- OAuth token rotation có bắt buộc tạo key mới không?
- Một request header ảnh hưởng output nhưng không có trong key có thể gây lỗi gì?
- `404` khi nào được negative-cache và khi nào phải coi là lỗi?
- Vì sao `401/403` không được cache như “không tồn tại” chung?
- `429 Retry-After` có phải TTL sản phẩm không?
- `304 Not Modified` giảm bytes nhưng có giảm mọi vendor quota không?
- 304 khi không còn payload cache thì phải làm gì?
- `Cache-Control: no-store` từ upstream được xử lý thế nào?
- Spring `@Cacheable` có tự tính TTL từ upstream `max-age` không?
- Vì sao `sync=true` không được coi là distributed lock toàn cụm?
- Một key hot hết hạn trên 20 JVM có thể tạo bao nhiêu loader nếu không phối hợp?
- Single-flight theo key có chặn 10.000 key khác nhau cùng MISS không?
- Khi vendor timeout, điều kiện nào cho phép stale-if-error?
- Vì sao breaker open không tự cho phép trả cached authorization cũ?
- Webhook tới sai thứ tự có thể làm bản mới bị thay bằng bản cũ như thế nào?
- Evict đúng key vẫn có thể bị loader cũ ghi lại bằng race gì?
- Nếu vendor không cấp revision hay change event, có thể bảo đảm staleness tuyệt đối bằng TTL không?
- L1 Caffeine mỗi JVM có tự nhận Redis invalidation trên JVM khác không?
- Kết quả `POST` tạo payment/quote có thể thay bằng cache read theo body mà không cần idempotency contract không?
- Những metric nào chứng minh giảm chi phí partner mà không tăng lỗi, sai scope hoặc stale?
- Khi có yêu cầu xóa PII, xóa Redis key đã đủ cho toàn bộ bản sao chưa?

**Kết luận:** Trong **Thiết kế nghiệp vụ**, cache kết quả gọi dịch vụ bên ngoài phải xuất phát từ **hợp đồng nguồn và mức độ được phép stale**, không chỉ từ việc HTTP trả `200` hoặc vendor API chậm. Chọn **key canonical theo tenant/account và mọi chiều ảnh hưởng output**, phân biệt success/negative/error, cấu hình TTL và retention theo giấy phép, giới hạn outbound quota và chống **cache stampede**, đồng thời xử lý ETag/304, webhook, event sai thứ tự và stale-fill bằng version/generation khi cần. Spring Cache, Caffeine và Redis là công cụ triển khai; chúng **không tự bảo đảm phân quyền, nhất quán xuyên nhiều JVM hay hạn mức bên ngoài**. Đo **API p95/p99, vendor calls/429, cache HIT/MISS, memory, freshness và chi phí** cùng nhau để DATA_CACHING thực sự giảm độ trễ và tải nguồn mà vẫn giữ **tính đúng đắn, độ mới và dung lượng**.
