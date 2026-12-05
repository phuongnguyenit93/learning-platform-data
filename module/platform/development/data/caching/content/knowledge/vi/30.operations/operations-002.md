# Quản lý vòng đời vùng cache và quy ước đặt tên

## 1. Vì sao vùng cache cần một vòng đời riêng?

Trong **DATA_CACHING**, cache được dùng để **giảm độ trễ và tải nguồn dữ liệu**, đồng thời kiểm soát **tính đúng đắn, độ mới và dung lượng**. Một ứng dụng có thể bắt đầu bằng một `@Cacheable` nhỏ, nhưng khi phát triển sẽ xuất hiện hàng chục cache families: sản phẩm, cấu hình, danh sách, quyền, gợi ý, tìm kiếm, kết quả tổng hợp, các tầng Caffeine và Redis.

Nếu không có chính sách đặt tên và quản lý vòng đời, những sự cố khó phát hiện sẽ xuất hiện:

- Hai đội vô tình dùng chung tên `products` nhưng **khác cấu trúc key hoặc serializer**.
- Bản phát hành mới đổi kiểu value, đọc lại bytes cũ trong Redis và lỗi giải mã.
- Vùng cache chứa dữ liệu đã bị thu hồi quyền vẫn được một phiên bản ứng dụng cũ phục vụ.
- Mỗi tenant, từng user hoặc request tạo **một cache name mới**, khiến số regions và metrics labels tăng vô hạn.
- Lệnh `clear()` dọn một vùng quá rộng, kéo theo **cache stampede** và tăng tải database.
- Chương trình đã bỏ `@Cacheable` nhưng Redis keys, backup và dashboard của vùng cũ vẫn tồn tại.
- Blue/green deployments dùng cùng Redis namespace nhưng policy TTL, filter hoặc ranking khác nhau.
- Không rõ ai sở hữu vùng cache, ai được sửa TTL, ai có quyền xóa và ai chịu trách nhiệm phục hồi khi Redis down.

Quản lý vòng đời không phải chỉ là đặt tiền tố cho key. Đó là việc xác định **chủ sở hữu, danh tính, dữ liệu nguồn, chính sách làm mới, ranh giới bảo mật, dung lượng, cách migrate, quan sát và khi nào loại bỏ vùng cache**.

> **Thông điệp chính:** Cache region là một hợp đồng vận hành có phiên bản. Tên region ổn định giúp ứng dụng tìm đúng dữ liệu; **vòng đời** bảo đảm vùng đó còn hợp lệ trong các đợt cập nhật, rollback, sự cố và cuối thời hạn sử dụng.

## 2. Định nghĩa: cache region, cache name, namespace và physical key

Các từ thường bị dùng lẫn nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Cache family/region logic** | Nhóm entry có cùng ý nghĩa và policy vận hành | Chi tiết sản phẩm public |
| **Spring Cache name** | Tên logic được truyền trong `@Cacheable(cacheNames=...)` hoặc `CacheManager.getCache(name)` | `productDetailV3` |
| **Backend/cache manager** | Nhà cung cấp triển khai cache | `CaffeineCacheManager`, `RedisCacheManager` |
| **Redis prefix/namespace** | Tiền tố key vật lý để cách ly scope hoặc version | `dc:prod:catalog:productDetailV3::` |
| **Entry key** | Phần định danh dữ liệu bên trong region | `h2:<opaque-digest>` |
| **Physical Redis key** | Prefix + serialized key theo `RedisCacheConfiguration` | `dc:prod:catalog:productDetailV3::h2:...` |
| **Value schema version** | Cấu trúc payload/serializer mà reader có thể hiểu | `ProductSnapshotV3` |
| **Source version/generation** | Phiên bản dữ liệu có thẩm quyền dùng chống stale | `productVersion=8`, `indexGeneration=g28` |
| **TTL** | Thời hạn có thể sử dụng một entry theo chính sách | `45s`, `10m` |
| **Eviction/capacity policy** | Giới hạn vùng cache trong heap hoặc Redis | `maximumWeight`, Redis `maxmemory-policy` |

**Không đồng nhất region với một database/schema riêng.** Redis lưu keys trong keyspace; Spring Cache “region” thường là nhóm logic qua cache name và prefix, không phải isolation bảo mật hoặc quota vật lý độc lập.

**Không đồng nhất cache name với entry key.** Một region `productDetailV3` có thể có hàng triệu entries, mỗi entry cho một product/scope. Và `productDetailV3` ở Caffeine JVM A không phải cùng object cache với `productDetailV3` ở JVM B dù cùng tên.

## 3. Ba cấp danh tính cần thống nhất

Một hệ nhiều ứng dụng nên trả lời rõ:

1. **Identity của ứng dụng và môi trường:** development, staging, production, deployment scope, service owner.
2. **Identity của vùng:** cache family, version của contract, backend/manager và TTL/dung lượng.
3. **Identity của entry:** trusted tenant/visibility scope, business key, filter/sort/page, projection hoặc permission version khi ảnh hưởng kết quả.

Một ví dụ về cấu trúc:

~~~text
Logical region:
  productDetailV3

Spring Cache Manager:
  redisCacheManager

Physical Redis namespace:
  dc:prod:catalog:productDetailV3::

Entry key:
  h2:4be8... (HMAC of canonical trusted scope + productId)

Physical key:
  dc:prod:catalog:productDetailV3::h2:4be8...
~~~

Không phải mọi trường đều cần được ghi dưới dạng plaintext. Mỗi thành phần chỉ nên có khi ảnh hưởng **phân biệt dữ liệu, cách ly ứng dụng/môi trường hoặc kiểm soát phiên bản**; bí mật, access token và dữ liệu cá nhân không cần thiết phải được loại khỏi raw key.

**Lưu ý:** một ứng dụng không tự có tính cách ly chỉ vì dùng prefix `prod`. Redis ACL, network isolation, secrets, RBAC và kiểm soát value vẫn phải được cấu hình.

## 4. Region registry: mỗi vùng phải có người chịu trách nhiệm

Trước khi bật một region, nên có một **cache catalog/registry** do đội sở hữu duy trì. Không nhất thiết phải là hệ thống mới: bảng cấu hình code-reviewed, tài liệu kiến trúc hoặc dashboard quản lý có thể đáp ứng, miễn là thông tin được kiểm tra và cập nhật.

Ví dụ **phiếu vùng cache**, không phải Spring config chạy trực tiếp:

~~~yaml
regionId: productDetailV3
ownerTeam: catalog-platform
service: DATA_CACHING
environment: prod
purpose: accelerate-public-product-detail-reads
sourceOfTruth: catalog-database
backend: redis-shared
valueSchema: ProductSnapshotV3
keySchema: product-key-v3
scope:
  - trusted-tenant
  - visibility-policy
  - product-id
freshness:
  ttl: 5m
  invalidation: after-commit-event-and-version-check
  staleBudget: defined-by-business
capacity:
  maxEstimatedKeys: measured
  averageValueBytes: measured
security:
  personalData: minimized
  secretsInKeys: forbidden
  rawKeyLogging: forbidden
observability:
  - hit-miss-error
  - read-write-latency
  - memory-and-evictions
  - stale-read-and-invalidation-lag
lifecycle: active
decommissionPlan: versioned-namespace-then-ttl-and-verified-cleanup
~~~

Mọi value ở đây là **minh họa**, không phải mặc định production. Mức TTL và `maxEstimatedKeys` cần được đo, không điền theo cảm tính.

Một vùng nên có ít nhất: **owner, nguồn dữ liệu, consumer, key/value schema, freshness policy, security scope, TTL/capacity, failure behavior, dashboards và điều kiện ngừng sử dụng**.

Trường **source of truth** trong registry chỉ rõ database hoặc service nào có thẩm quyền quyết định giá trị cuối cùng. Cache region là bản sao/dữ liệu dẫn xuất để tăng tốc, không thay nguồn khi cần quyết định về số dư, giữ hàng, quyền truy cập hoặc trạng thái giao dịch.

## 5. Không nên tạo region theo từng tenant, user hoặc request

Hai thiết kế dễ bị nhầm:

~~~text
Thiết kế A (sinh động vô hạn):
  orders-tenant-t001
  orders-tenant-t002
  orders-tenant-t003
  ...
  orders-tenant-t100000

Thiết kế B (vùng logic cố định):
  region = ordersPageV4
  entry key = HMAC(trustedTenantRef + subjectScope + filter + page)
~~~

Ở phương án A, mỗi tenant trở thành **Spring Cache name**, làm tăng số object cache, config entries, stats series và độ khó quản trị. Nếu tạo một region theo mỗi request/keyword, số vùng có thể tăng theo traffic.

Phương án B thường dễ vận hành hơn: region là **tập hữu hạn các families**, tenant/scope nằm trong **entry identity có kiểm soát**. Một số hệ thống đặc biệt có thể cần region riêng theo tenant (chính sách compliance, isolation vật lý, quota hoặc TTL riêng), nhưng đó phải là **quyết định có owner, ngưỡng và ngân sách**, không phát sinh ngẫu nhiên từ request params.

**Không bỏ tenant khỏi entry key** để cố gộp vùng: một cache HIT sai tenant là lỗi security/correctness, không phải tối ưu.

## 6. Quy ước đặt tên vùng logic

Một chuẩn trong **Spring Cache** nên dễ đọc, ít nhầm và có thể đưa vào constant. Ví dụ chọn dạng:

~~~text
<businessNoun><RepresentationOrPurpose>V<schemaNumber>
~~~

Các cache names minh họa:

~~~text
productDetailV3
catalogSearchPageV5
categoryCountV2
publicFeatureConfigV1
tenantPriceViewV4
~~~

Quy ước được chọn nhất quán trong tổ chức quan trọng hơn tranh luận camelCase với kebab-case. Tên nên:

- Mô tả **dữ liệu/representation** chứ không mô tả Redis command, ví dụ `productDetailV3` thay cho `redisGetCache`.
- Có **version khi schema hoặc semantics thay đổi không tương thích**; không bump mỗi lần deploy nếu representation không đổi.
- Tránh từ `temp`, `test`, `new`, `vFinal`, `cache1` thiếu ý nghĩa.
- Không chứa **email, số điện thoại, token, tenant name thô hoặc user ID**.
- Giữ tập names **bounded**, kiểm soát bằng code review/registry.
- Dùng một tên ở **một CacheManager có nghĩa xác định**; nếu hai managers cùng name, chỉ định manager rõ trên annotations.
- Chọn convention tương thích các hệ thống metrics, ACL, debugging và dashboard.

Một tên `productDetailV3` không tự bảo đảm value payload là V3. Test serializer/schema compatibility và versioned namespaces vẫn cần thiết.

## 7. Quy ước đặt tên physical key và Redis prefix

Với Redis, một format dễ kiểm soát:

~~~text
dc:<env>:<service>:<region>::<opaque-entry-key>
~~~

Ví dụ:

~~~text
dc:prod:catalog:productDetailV3::h2:8f9a...64hex
dc:prod:catalog:catalogSearchPageV5::h2:0d3b...64hex
dc:stage:catalog:productDetailV3::h2:a7b2...64hex
~~~

Trong đó:

- `dc`: nhận diện một hệ cache/app family.
- `prod`/`stage`: môi trường, nếu thực sự dùng Redis infrastructure chung và policy cho phép; **tách Redis deployment** tốt hơn chỉ tách prefix khi cần security isolation.
- `catalog`: service owner, không phải tên người dùng.
- `productDetailV3`: logical region và contract version.
- `h2:...`: fingerprint từ canonical dimensions với secret version nếu key chứa dữ liệu có thể đoán.

**Không đưa cả giá trị `Bearer ...` hoặc raw email vào key rồi thêm hash ở cuối.** Prefix, key segment, Redis hash tags và mọi log key đều phải theo quy tắc dữ liệu tối thiểu.

Redis key có thể bị giới hạn bởi memory/CPU/network nếu quá dài. Đo độ dài trung bình, số keys và cardinality; nếu phải rút digest HMAC, đánh giá xác suất collision/security, không cắt bừa.

## 8. Kết hợp scope vào key, không xem prefix là authorization

Một business record có thể khác nhau theo tenant, market, locale, quyền hoặc experiment bucket. Ví dụ:

~~~text
Canonical entry identity =
  trustedTenantRef
  + authorizedVisibilityPolicyVersion
  + productId
  + locale
  + representationVersion
~~~

Nếu cache danh sách/search:

~~~text
Canonical entry identity =
  trustedTenantRef
  + market
  + allowedVisibility
  + normalizedFilter
  + orderedSort
  + page/size or cursor
  + rankingPolicyVersion
  + datasetGeneration (when required)
~~~

Tất cả chiều nào **có thể làm result thay đổi** phải được phản ánh đúng trước khi HMAC/serialize. Không biến query params chưa được validate thành quyền; `tenantRef` và visibility phải đến từ security boundary đáng tin.

Một HMAC key khó đoán **không phải** hệ thống phân quyền. `@Cacheable` HIT có thể không chạy repository method body; authorization của request phải diễn ra trước cache interception hoặc trong một ranh giới được bảo đảm rõ.

## 9. Cách đặt tên các lớp Caffeine L1 và Redis L2

Nếu có hai lớp, cần tránh nhầm khi quan sát:

| Logical family | L1 local | L2 shared | Nguồn có thẩm quyền |
| --- | --- | --- | --- |
| Chi tiết product public | Caffeine `productHotLocalV3` | Redis `productDetailV3` | Catalog DB |
| Cấu hình đọc nhiều | Caffeine `publicFeatureLocalV1` | Có thể Redis hoặc không | Config service |
| Trang tìm kiếm | Cân nhắc không dùng L1 nếu cardinality cao | Redis `catalogSearchPageV5` | Search index |
| Giá thanh toán cần đúng tức thì | Thường **bypass** cached decision | Không dùng để chốt giao dịch | Pricing/checkout source |
| Phân quyền nhạy | Không mặc định cache lâu | Chỉ khi policy cho phép | Authorization source |

Đặt tên L1 và L2 khác nhau giúp dashboard/ownership rõ, nhưng **không có nghĩa tự động cascade**. Cần adapter hoặc service logic triển khai quy tắc read-through, fill và invalidation qua các lớp.

Nếu dùng cùng logical name ở hai managers, mọi annotation và `CacheResolver` phải chọn backend chính xác. `CompositeCacheManager` trong Spring không tự biến nhiều managers thành một cache L1→L2 theo hướng read-through với coherence; kiểm thử behavior thực tế.

## 10. Vòng đời từ đề xuất đến ngừng dùng

~~~mermaid
flowchart LR
    A["Propose region"] --> B["Review schema, scope, owner"]
    B --> C["Provision/configure"]
    C --> D["Canary + measure"]
    D --> E["Active production"]
    E --> F{"Policy/schema change?"}
    F -->|"Compatible"| E
    F -->|"Incompatible"| G["Versioned migration"]
    G --> D
    E --> H{"Region still useful?"}
    H -->|"Yes"| E
    H -->|"No"| I["Stop writes and reads"]
    I --> J["Wait TTL / safe cleanup"]
    J --> K["Verify retired"]
~~~

Các trạng thái vận hành nên được ghi nhận:

| State | Điều kiện | Ai chịu trách nhiệm |
| --- | --- | --- |
| `proposed` | Chưa cấp quyền tạo mới production | Feature owner |
| `approved` | Schema/TTL/security/capacity/SLO đã review | Platform + data/security owner |
| `canary` | Ít traffic, giám sát source QPS và correctness | Release owner |
| `active` | Có consumers thực, metrics và runbook | Service owner |
| `migrating` | Phiên bản cũ/mới cùng tồn tại theo kế hoạch | Release owner |
| `deprecated` | Không thêm consumers, chuẩn bị ngừng | Service owner |
| `retiring` | Ngừng đọc/ghi, chờ TTL và dọn an toàn | Operator + owner |
| `retired` | Không còn code path, key/backup retention xử lý | Registry owner |

Trạng thái là **hợp đồng quản trị**, không phải trường mặc định của Spring `Cache` API. Thiết kế checklist/automation để không bỏ sót một cache region do đội cũ để lại.

## 11. Đưa cache names vào hằng số, không rải chuỗi trong code

Một `CacheCatalog` nhỏ có thể giúp thống nhất tên giữa các annotation, test và cấu hình:

~~~java
public final class CacheCatalog {
    private CacheCatalog() {}

    public static final String PRODUCT_DETAIL = "productDetailV3";
    public static final String CATALOG_SEARCH = "catalogSearchPageV5";
    public static final String CATEGORY_COUNT = "categoryCountV2";

    public static final String PRODUCT_HOT_LOCAL = "productHotLocalV3";
    public static final String FEATURE_LOCAL = "publicFeatureLocalV1";
}
~~~

Nguyên tắc:

- Chỉ **thêm tên khi đã review cache policy** và có owner.
- `CacheCatalog` là tập hợp tên **được phê duyệt**, không nhận string tên region từ HTTP request.
- Nếu rename region, sửa cả `@Cacheable`, `@CachePut`, `@CacheEvict`, `@Caching`, `CacheManager.getCache`, warming jobs, metrics, ACL và runbook.
- Không tạo tên mới mỗi lần đổi TTL. Nếu key/value semantics **không đổi**, có thể đổi TTL theo cấu hình có kiểm soát; cần tính tác động đến entries đang tồn tại.
- Test đảm bảo các tên không trùng không có chủ ý, đúng manager và không chứa dữ liệu cá nhân.

**Hằng số không thay registry:** một tên trong code không mô tả đầy đủ source, TTL, data classification, invalidation contract và budget.

## 12. Spring RedisCacheManager: regions cố định và TTL khác nhau

Một ví dụ Spring Data Redis với **các tên cache đã đăng ký**:

~~~java
import java.time.Duration;
import java.util.Map;

import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class RedisCacheRegionsConfig {

    @Bean("redisCacheManager")
    public CacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration base =
                RedisCacheConfiguration.defaultCacheConfig()
                        .disableCachingNullValues()
                        .computePrefixWith(
                                name -> "dc:prod:catalog:" + name + "::");

        RedisCacheConfiguration product =
                base.entryTtl(Duration.ofMinutes(5));

        RedisCacheConfiguration search =
                base.entryTtl(Duration.ofSeconds(45));

        RedisCacheConfiguration count =
                base.entryTtl(Duration.ofSeconds(30));

        return RedisCacheManager.builder(connectionFactory)
                .withInitialCacheConfigurations(Map.of(
                        CacheCatalog.PRODUCT_DETAIL, product,
                        CacheCatalog.CATALOG_SEARCH, search,
                        CacheCatalog.CATEGORY_COUNT, count))
                .disableCreateOnMissingCache()
                .build();
    }
}
~~~

Đây là **mã minh họa** cho các dòng Spring Data Redis hỗ trợ API builder tương ứng; kiểm tra class/method và Boot auto-configuration ở phiên bản thực tế. `"prod"` và `"catalog"` đang cố định để dễ thấy semantics; production nên lấy từ **configuration đã validate và kiểm soát**, không cho request quyết định prefix.

Ý nghĩa:

- `withInitialCacheConfigurations`: khai báo các vùng được phép cùng policy TTL riêng.
- `disableCreateOnMissingCache()`: không âm thầm tạo vùng mới nếu annotation hoặc runtime yêu cầu một cache name không đăng ký (theo behavior của phiên bản).
- `computePrefixWith`: định nghĩa prefix vật lý từ cache name.
- `disableCachingNullValues()`: từ chối cached null, vì negative caching phải có marker/policy rõ.

**Chú ý serializer:** ví dụ tập trung vào region policy nên **chưa cấu hình value serializer an toàn cho production**. Chọn serializer/schema tương thích, kiểm soát deserialization types, migration và bảo mật payload; không phụ thuộc vào Java native serialization mặc định một cách vô thức.

**Chú ý TTL:** cấu hình mới không tự rút ngắn TTL của mọi entry Redis đã tồn tại. Để thay đổi vòng đời entries hiện hữu, cần có kế hoạch invalidation/namespace hoặc đợi expiry theo đúng schema.

## 13. Spring CaffeineCacheManager: cache local cũng cần tập names hữu hạn

Một ví dụ dành riêng cho những vùng L1:

~~~java
import java.time.Duration;
import java.util.List;

import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean("caffeineLocalManager")
public CacheManager caffeineLocalManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.setCacheNames(List.of(
            CacheCatalog.PRODUCT_HOT_LOCAL,
            CacheCatalog.FEATURE_LOCAL));

    manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(5_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats());

    manager.setAllowNullValues(false);
    return manager;
}
~~~

Ví dụ này cấu hình **cùng builder policy** cho hai cache names. Nếu feature config cần 5 phút còn product hot chỉ 30 giây, **không** áp builder chung rồi tưởng từng region có TTL riêng. Hãy cung cấp các native Caffeine caches riêng hoặc cấu hình managers/regions tương ứng và kiểm thử startup wiring.

- `setCacheNames(...)` đăng ký cache names và theo chế độ tĩnh tương ứng hạn chế tạo vùng mới theo tên tùy ý.
- `maximumSize(5_000)` giới hạn số entries trong một cache theo Caffeine eviction policy, **không phải trần heap bytes**.
- `expireAfterWrite(30s)` là freshness/expiry policy trên **một cache instance trong một JVM**, không phải invalidation distributed.
- `recordStats()` hỗ trợ hit/miss/load/eviction metrics; không tự có p99 cho toàn HTTP.
- `setAllowNullValues(false)` bắt cached-null được xử lý tường minh.

**Không đặt Caffeine L1 cho mọi search query chỉ vì có Redis L2.** Nếu query cardinality cao, L1 sẽ tạo churn/GC và stale trên từng JVM.

## 14. Chọn CacheManager tường minh trong @Cacheable

Khi cùng ứng dụng có nhiều managers, đừng đoán Spring sẽ chọn đúng Redis hay Caffeine:

~~~java
@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = CacheCatalog.PRODUCT_DETAIL,
        cacheManager = "redisCacheManager",
        key = "@productCacheKeys.forProduct(#p0, #p1)",
        unless = "#result == null")
    public ProductSnapshot get(
            String trustedTenantRef, String productId) {
        return repository.loadAuthorized(
                trustedTenantRef, productId);
    }
}
~~~

`ProductSnapshot`, `ProductRepository` và bean `productCacheKeys` là ví dụ; cần triển khai và cấu hình trong ứng dụng. `trustedTenantRef` phải được tạo sau authentication/authorization đáng tin, **không lấy nguyên từ query param**.

**Cảnh báo bảo mật:** một cache HIT có thể khiến method body (và `repository.loadAuthorized` bên trong) **không chạy**. Vì vậy security facade **phải kiểm tra quyền trước cached method** hoặc có cơ chế bảo đảm kiểm tra quyền ở mỗi request; không dựa duy nhất vào repository method.

Đối với `@CacheEvict` hoặc `@CachePut`, dùng cùng `CacheCatalog`, `cacheManager` và **key factory**. Nếu annotation GET dùng `productDetailV3` còn EVICT dùng `products`, thao tác xóa có thể thành công về mặt API nhưng **không chạm entry người dùng đang HIT**.

### Kiểm tra vùng không tồn tại

Một test khởi động nên cố yêu cầu region `productDetailTypo` và xác minh ứng dụng **không âm thầm tạo thêm cache family**. Ứng dụng có thể chủ động fail startup hoặc fail request theo policy, nhưng lỗi phải hiển thị rõ để sửa code/config, không che bằng một region mới mặc định TTL dài.

## 15. Chọn TTL theo region, không theo cảm giác

Không có một TTL đúng cho mọi dữ liệu. Cân nhắc:

| Vùng | Yêu cầu freshness | Hướng policy |
| --- | --- | --- |
| Product detail public | Cho phép stale ngắn | TTL + after-commit invalidation/version |
| Query search/list | Index publish có lag riêng | TTL/admission + dataset generation |
| Category count/facets | Thay đổi khi add/delete/reclassify | TTL ngắn hoặc generation |
| Feature config | Có thể cần tắt khẩn cấp | Version/invalidation + TTL phù hợp |
| Tenant price view | Giá có scope tenant | Trusted key scope, invalidation sau price update |
| Permission/entitlement | Có thể cần revoke tức thì | Authoritative check hoặc policy version, không chỉ TTL |
| Checkout inventory decision | Cần đúng tại lúc giữ hàng | Bypass cache ở quyết định cuối |
| Rare long-tail query | HIT gần 0, chứa dữ liệu riêng | Có thể không cache |

TTL phải được lựa chọn dựa trên **SLO độ mới từ source commit/publish đến khi người dùng không còn thấy bản cũ**, không chỉ Redis `EXPIRE`. Caffeine L1, Redis L2, CDN, search index, outbox lag và source read cũng có thể kéo dài độ cũ.

Nếu thay TTL từ 5 phút sang 30 giây, hãy đo **HIT rate, source QPS, p95/p99, eviction, stale window và chi phí**. Nếu hàng nghìn keys cùng hết hạn, có thể dùng **TTL jitter** có kiểm soát để giảm cache stampede; test không làm lệch freshness budget.

## 16. Dung lượng của region: logical policy khác quota vật lý

Với Caffeine:

~~~text
maximumSize 10,000 = giới hạn xấp xỉ số entries theo eviction policy.
maximumWeight 50 MiB = giới hạn tổng trọng số do weigher tính.
~~~

`maximumWeight` chỉ mang ý nghĩa bytes khi **weigher đo đúng đơn vị và cập nhật qua cache write**. Caffeine thường không tự tính retained heap bytes; `estimatedSize()` không phải lượng memory trong heap. Caffeine cache ở 12 replicas cũng tiêu tốn memory **12 lần** ở trường hợp value overlap.

Với Redis:

- `maxmemory` và `maxmemory-policy` thường thuộc **Redis instance/node**, không phải tự động per Spring Cache name.
- Prefix `dc:prod:catalog:catalogSearchPageV5` không cấp quota 2 GiB riêng cho region đó.
- Một region long-tail có thể gây eviction những regions quan trọng trên cùng Redis instance.
- `KEYS`, `MEMORY USAGE` và `INFO MEMORY` có phạm vi/chi phí khác nhau; đo và lấy mẫu an toàn theo môi trường.
- TTL/eviction là công cụ giới hạn retention/capacity, **không bảo đảm dữ liệu luôn đúng khi nguồn thay đổi**.

Để quản lý dung lượng, nên ước lượng:

\[
K_{\mathrm{region}}
\approx N_{\mathrm{tenants}}\cdot N_{\mathrm{filters}}
\cdot N_{\mathrm{sorts}}\cdot N_{\mathrm{pages}}
\cdot N_{\mathrm{otherDimensions}}
\]

Đây là **cận trên tổ hợp key lý thuyết**, không phải số keys thực sự tồn tại: admission, reuse, TTL và workload sẽ làm khác đi. Phải đo unique key count, hit rate, payload size, Redis used memory và Caffeine heap/GC khi chọn policy.

## 17. Tránh cache region tự sinh ngoài registry

Nếu một hệ thống cho phép gọi:

~~~java
cacheManager.getCache(request.getParameter("cacheName"));
~~~

nó có thể tạo vô hạn logical regions khi manager chạy ở dynamic mode. Tùy backend, mỗi region mới kéo theo cache object, cache config, metrics và khả năng keyspace tăng không kiểm soát.

Chính sách an toàn:

1. Cache names chỉ đến từ **allowlist** trong code/registry.
2. Không dùng `tenantId`, `keyword`, `requestId` làm `cacheNames`.
3. Cấu hình manager ở **static/explicit-region mode** khi thích hợp.
4. Các vùng được bật có owner, SLA, TTL, capacity, security classification.
5. Kiểm tra metrics không tạo một label `cache` theo từng tenant/request.
6. Kiểm thử một cache name viết sai không tạo region mới âm thầm.
7. Nếu có cache region động thực sự cần thiết, đặt **quota, registry lifecycle và cleanup** rõ ràng.

**Một vùng mới không phải entry mới.** Số lượng dynamic regions thường nên bounded mạnh hơn số entries bên trong một vùng có kiểm soát.

## 18. Đọc nhiều tầng: cần định nghĩa đường đi thay vì dựa vào tên

Một đường L1/L2 có thể là:

~~~mermaid
flowchart TD
    A["GET product"] --> L{"Caffeine L1"}
    L -->|"HIT"| R["Return local snapshot"]
    L -->|"MISS"| S{"Redis L2"}
    S -->|"HIT"| F["Fill L1 đúng version/TTL"]
    F --> R
    S -->|"MISS"| D["Authoritative DB/source"]
    S -->|"ERROR"| E{"Fallback policy/budget"}
    E --> D
    D --> P["Fill Redis/L1 theo contract"]
    P --> R
~~~

Nếu L1 là 30 giây, L2 là 5 phút, **không có nghĩa freshness tối đa 30 giây**: L1 có thể được nạp từ L2 đã cũ gần 5 phút, rồi giữ bản ấy thêm 30 giây. Khi invalidation chạy, phải xác định cả các bản sao đã tồn tại và **thứ tự cập nhật**.

Test cần bao gồm:
- L1 HIT không đọc Redis, nên stale của L1 không được phát hiện chỉ bằng Redis stats.
- Redis L2 SET/DEL không tự thay đổi Caffeine ở JVM khác.
- Nếu L1 nhận value từ L2, phải bảo đảm source version/permission policy vẫn hợp lệ.
- Cache stampede có thể xảy ra khi nhiều JVM cùng MISS.
- L1 TTL, L2 TTL và source/index lag cần được tính trong **end-to-end freshness SLO**.

Nếu không có nhu cầu cache L1 rõ ràng, **một Redis shared cache đơn giản** có thể vận hành ít rủi ro hơn.

## 19. Invalidation policy phải thuộc vùng, không thuộc mỗi method

Một cache region dùng chung nhiều readers cần một **invalidation contract** duy nhất, ví dụ:

~~~text
productDetailV3:
  reader: CachedProductQuery
  source: Catalog DB
  update: after-commit invalidate entity scope
  delete: after-commit invalidate entity scope
  insert: invalidate positive/negative keys
  ttl: 5m
  multiJvm: Caffeine fanout if L1 used
  version: source ProductSnapshot.version
~~~

Cần xác định cả **đường phát sinh thay đổi**:

| Mutation | Có thể ảnh hưởng |
| --- | --- |
| Product đổi tên/giá | Product detail và mọi list/search/projection liên quan |
| Product đổi category/status | Old/new list membership, counts/facets |
| INSERT | Negative cache, empty pages, top lists |
| DELETE | Positive cache, lists, total count |
| Permission revoke | Cached authorized views theo policy |
| Ranking algorithm đổi | Search results dù DB rows không đổi |
| Index publish | Dataset generation, query result pages |
| External event | Region có replication và source version khác nhau |

`@CacheEvict` có `beforeInvocation=false` mặc định nhưng đó **không tự bảo đảm after DB commit**. Spring transaction-aware cache hoặc `@TransactionalEventListener(AFTER_COMMIT)` có thể giải quyết timing ở một phạm vi; muốn không mất event nếu process crash cần outbox/reconciliation. Vùng cache phải document behavior rõ khi update rollback và Redis DEL timeout.

## 20. Source commit, rollback và cache lifecycle không phải một transaction

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant O as Outbox/afterCommit
    participant R as Redis
    participant L as Local Caffeine
    W->>DB: BEGIN, UPDATE product v8
    alt Transaction commits
        DB-->>W: COMMIT success
        DB->>O: Commit outbox event if configured
        O->>R: Invalidate/publish generation
        O->>L: Fanout to relevant JVMs
        Note over R,L: Eventual convergence unless stronger protocol
    else Transaction rolls back
        DB-->>W: ROLLBACK
        Note over O,R: Không publish value v8 chưa commit
    end
~~~

Một **cache region rename** hoặc thay TTL không sửa được race:

~~~text
T0 Reader A MISS, đọc DB v7, tạm dừng trước SET.
T1 Writer B COMMIT DB v8.
T2 Writer B DEL cache key.
T3 Reader A tiếp tục SET v7 vào cache sau DEL.
~~~

Đối sách có thể là **versioned key/generation**, conditional publish/fencing, hoặc authoritative version check với consistency contract phù hợp. Những giao thức này cần được test bằng latch/barrier thay vì sleep ngẫu nhiên.

**Rollback:** cache đã evict trước commit có thể tạo MISS không cần thiết, nhưng lỗi nghiêm trọng hơn là `@CachePut` đưa v8 chưa commit vào Redis rồi transaction rollback — Redis không tự rollback theo DB. Vòng đời của region phải có test commit, delete, rollback và stale-loader race.

## 21. Quy trình mở một vùng cache mới

Trước khi thêm `@Cacheable(cacheNames="...")`, hãy đi theo một gate đơn giản:

1. **Xác định workload:** endpoints, source latency/QPS, tỷ lệ truy vấn lặp, bộ lọc, kích thước payload.
2. **Xác định value semantics:** response dạng immutable snapshot hay dữ liệu động, có quyền theo tenant/user không?
3. **Đặt tên vùng và key schema:** name thuộc registry, namespace có owner, phiên bản đầy đủ và canonical key.
4. **Chọn backend:** Caffeine local, Redis shared hay nhiều tầng; không thêm L1 chỉ vì thấy được hỗ trợ.
5. **Đặt freshness contract:** TTL/refresh/invalidation sau update/delete, negative cache, source/index publish.
6. **Đặt capacity/admission:** giới hạn key cardinality, số trang tối đa, kích thước value, heap/Redis memory.
7. **Đặt failure policy:** Redis timeout → cache ERROR khác MISS, fallback source có budget, không cache lỗi thành NOT_FOUND.
8. **Instrumentation:** hit/miss/error, p95/p99, source QPS, stale age, eviction, unique key count.
9. **Tests:** key equivalence/isolation, TTL, multi-instance concurrency, serializer migration, invalidation/rollback.
10. **Canary:** bật một phần traffic và so với nhóm đối chứng có cùng workload; quan sát correctness và chi phí.
11. **Ghi registry:** owner, ngày/điều kiện review, runbook và retirement trigger.
12. **Release:** nếu pass các cổng trên, nâng trạng thái vùng sang `active`.

Không “tạo trước rồi theo dõi sau” đối với những vùng chứa giá, quyền hoặc thông tin riêng tư. Lợi ích cache phải được cân bằng với rủi ro stale và tăng độ phức tạp vận hành.

### Khi nào quyết định không tạo cache?

Một query có cardinality gần bằng số request, dữ liệu nhạy cần revoke ngay hoặc nguồn đã nhanh/có chi phí rất thấp có thể **không phù hợp** cache. Kết quả review hợp lệ có thể là `decision=bypass-cache` với lý do và chỉ số, thay vì bắt buộc thêm region.

## 22. Thay đổi TTL/policy tương thích và không tương thích

Không phải mọi thay đổi đều yêu cầu rename region:

| Thay đổi | Có thể giữ tên? | Điều phải cân nhắc |
| --- | --- | --- |
| Điều chỉnh TTL của entries mới | Thường có, nếu semantics/value giữ nguyên | Entries cũ còn TTL cũ; freshness tradeoff |
| Tăng Caffeine maximumSize | Thường có | Heap/GC mỗi JVM và hit-rate |
| Giảm admission của deep pages | Có thể | Entry cũ có thể còn tồn tại tới TTL/evict |
| Bật recordStats/histogram | Thường có | Instrumentation overhead/cardinality |
| Thay field bắt buộc của value DTO | **Có thể không**, cần migration | Serializer backward compatibility |
| Đổi key normalization/sort semantics | **Thường cần version** | Các input cũ có thể map sai key |
| Thay tenant/permission scope | **Phải đánh giá isolation nghiêm ngặt** | Không được HIT data sai quyền |
| Thay ranking algorithm cho search | Thường cần policy/generation version | Result cùng query đã thay nghĩa |
| Đổi Redis serializer | Cần kế hoạch schema reader/writer | Bytes cũ có thể không deserialize |
| Chuyển L1-only sang Redis shared | Cần validate backend/coherence | Names giống không có nghĩa data compatibility |
| Chuyển region public thành personalized | Thường cần **namespace/contract mới** | Cross-user/tenant leak nghiêm trọng |

**Bump region/schema version khi có thay đổi không tương thích**, chứ không tăng version mỗi lần build. Ngược lại, không giữ `V1` vĩnh viễn khi key/value semantics đã đổi và readers cũ không còn hiểu.

Nếu cùng region có **TTL mới ngắn hơn** và bài toán freshness rất nhạy, việc thay config mà không xử lý entries cũ có thể để lại dữ liệu sống lâu hơn policy mới. Cần kế hoạch evict/versioned cutover hoặc period quan sát.

## 23. Phân biệt các loại version trước khi migrate

Một namespace có thể cần nhiều version, mỗi version giải quyết một vấn đề khác:

| Version | Ý nghĩa | Đổi khi |
| --- | --- | --- |
| **Cache region version** `productDetailV3` | Contract của region/value và semantics logic | Thay đổi không tương thích |
| **Key schema version** `key-v4` | Cách canonical hóa input/entry identity | Filter/scope/key encoding đổi |
| **Value schema version** `ProductSnapshotV3` | Representation/serializer | Thay đổi DTO không đọc ngược |
| **HMAC secret version** `h2` | Khóa bí mật để tạo fingerprint | Rotation/security incident |
| **Source entity version** `v8` | Thứ tự thay đổi dữ liệu có thẩm quyền | Mỗi business write |
| **Search index generation** `g28` | Bản dataset/index đang queryable | Index publish |
| **Feature/rollout version** `release-2026w49` | Nhóm triển khai/canary | Release policy |

**Không dùng một trường `version=8` cho tất cả**. Một entity v8 không chứng minh toàn bộ search query đã đúng khi index còn g27; một HMAC rotation không phải DB update; một binary deploy mới không nhất thiết làm key/value cũ không tương thích.

Một tên physical key có thể chỉ chứa **một vài version thực sự cần**:

~~~text
dc:prod:catalog:productDetailV3::h2:<digest>
dc:prod:catalog:catalogSearchPageV5::g28:h2:<digest>
~~~

Nếu generation nằm trong digest thay vì plaintext, vẫn cần bảo đảm readers/writers dùng cùng generation semantics, và có thể quan sát version qua metadata an toàn.

## 24. Migrate schema bằng namespace mới thay vì đọc bytes cũ mù quáng

Một quy trình đơn giản từ `productDetailV2` sang `productDetailV3`:

~~~mermaid
flowchart TD
    A["Region V2 đang phục vụ"] --> B["Định nghĩa schema V3, tests"]
    B --> C["Cấu hình V3 trong manager/registry"]
    C --> D["Deploy readers/writers hỗ trợ V3"]
    D --> E["Chuyển một phần traffic sang V3"]
    E --> F{"Metrics và correctness PASS?"}
    F -->|"No"| G["Rollback route, giữ V2 nếu còn hợp lệ"]
    F -->|"Yes"| H["Chuyển toàn bộ read/write sang V3"]
    H --> I["Ngừng consumers V2, chờ TTL"]
    I --> J["Cleanup V2 có kiểm soát"]
~~~

Với **incompatible value schema**, không đọc key V2 rồi deserialize bằng class V3 trừ khi có **migration logic rõ và test compatibility**. Một namespace mới khiến các GET V3 bắt đầu MISS, rồi nạp snapshot hợp lệ từ nguồn.

Đánh đổi: phiên bản mới cold-start làm source QPS tăng. Trước cutover, đo hot keys và nguồn capacity, có thể prewarm **theo thứ tự ưu tiên** và có concurrency budget.

### Khi nào dual-read V2 → V3 nguy hiểm?

- V2 thiếu tenant/permission dimension mà V3 mới thêm.
- V2 lưu dữ liệu theo ranking/filter semantics cũ.
- V2 chứa trường đã bị thu hồi hoặc không còn được phép.
- V2 được tạo với HMAC secret bị lộ.
- V2 chứa stale snapshot vượt freshness SLA.

Khi đó **không dùng V2 fallback**, dù giảm MISS. Nếu V2 tương thích, dual-read có thể được phép trong thời gian có hạn với guard chuyển đổi/validation; phải có ngày chấm dứt và metrics riêng để biết còn ai đọc V2.

## 25. Rolling deployment, blue/green và rollback ứng dụng

Trong thực tế, hai phiên bản ứng dụng có thể chạy chung Redis trong vài phút hoặc lâu hơn:

~~~text
Blue (app v12) -> region productDetailV2
Green (app v13) -> region productDetailV3

Deployment controller gradually switches requests:
  5% Green -> 25% -> 50% -> 100%
~~~

**Điều cần đảm bảo:**

1. Blue không đọc V3 nếu serializer/contract không tương thích.
2. Green không tự fallback V2 khi V2 không đáp ứng security/freshness.
3. Cả hai phiên bản đọc từ nguồn có thẩm quyền; không có viết v2 vào v3 qua key collision.
4. Nếu hai phiên bản cùng ghi một namespace, **schema phải backward/forward compatible** hoặc có writer contract rất rõ.
5. Một sự kiện invalidation phải có tác dụng với **các namespace còn đang phục vụ**, nếu nguồn thay đổi trong migration.
6. Canary kiểm tra HIT rate, source QPS, p95/p99, memory và stale reads theo **region version**, không chỉ HTTP 200.
7. Rollback ứng dụng không tự “rollback Redis state”; namespace V2 chỉ được dùng lại nếu source/data policy vẫn hợp lệ.
8. Với quyền truy cập hoặc giá chốt nhạy, cần authoritative gating khi rollback sang đường cũ.

**Rollback không phải sao chép toàn bộ Redis V3 trở về V2.** Thường là chuyển traffic về code/namespace cũ trong phạm vi an toàn, hoặc bypass cache/đọc nguồn khi không thể bảo đảm cũ tương thích.

## 26. Warm-up / prewarm mà không tạo stampede

Khi một region mới bắt đầu từ keyspace rỗng, 1.000 HTTP requests đồng thời cho cùng hot key có thể khiến DB/search bị nạp trùng, đặc biệt trên nhiều JVM.

Một chiến lược prewarm:

- Chỉ chọn **hot keys/candidate sets đã đo**, không scan toàn DB theo cảm tính.
- Tách **trusted scope**, tenant, locale và visibility; không nạp data vượt quyền vào shared public cache.
- Dùng source snapshot/version hợp lệ, TTL và schema mới đúng.
- Giới hạn **QPS/concurrency** từ warming job, tránh tranh tài nguyên với traffic người dùng.
- Phân tán start times và TTL jitter nếu cần, không cho mọi entries expire cùng phút.
- Đo `warmup_total`, `warmup_success/failure`, `source_load_qps`, cache hit per region và heap/Redis memory.
- Nếu warmup job bị restart, phải idempotent hoặc version-aware; không publish snapshot cũ sau khi source update.
- Dừng/reduce warming nếu p99, DB pool wait hoặc Redis pending queue tăng quá ngân sách.

**Prewarm không thay correctness.** Nếu index g28 chưa queryable, job không được nạp kết quả g27 vào namespace g28. Nếu product bị xóa trong lúc warm, loader đến muộn phải không ghi lại bản đã xóa.

## 27. Deprecate: ngừng tiêu thụ trước khi dọn khóa

Một region không nên bị xóa chỉ vì một nhánh code đã đổi tên. Vùng có thể còn được đọc bởi:

- Các replicas của release cũ chưa drain.
- Background workers, scheduled jobs hoặc test/canary deployment.
- Các service khác dùng chung Redis namespace theo hợp đồng.
- HTTP cache/CDN hoặc local L1 còn giữ representation tương ứng.
- Một process đang chờ callback hoặc late loader sẽ PUT lại key cũ.

Quy trình **retire**:

1. Ghi trạng thái `deprecated` và thông báo owners/consumers.
2. Liệt kê (từ registry và telemetry, không tự quét tùy tiện) những code paths còn gọi V2.
3. Dừng **new writes/prewarm** vào V2 khi không còn readers hợp lệ cần region đó.
4. Chuyển mọi readers sang V3 hoặc authoritative source; xác minh bằng metrics.
5. Chờ các app versions cũ drain, jobs complete, async callbacks kết thúc và invalidation replay policy rõ.
6. Quan sát `V2 reads=0`, `V2 writes=0` trên một cửa sổ hợp lý.
7. Chờ TTL của entries V2 hoặc thực hiện selective cleanup sau khi có quyền.
8. Xác nhận physical keys còn lại theo phương pháp bounded; không dùng ước lượng duy nhất để tuyên bố sạch.
9. Giữ/giải quyết backup, AOF, snapshots, tracing retention theo security/data policy.
10. Xóa constants/config/alerts V2 **sau khi chắc chắn không còn consumers** và cập nhật registry `retired`.

Một region có thể `retired` về mặt application nhưng keys cũ vẫn còn trong **backups** theo retention. Document hai mốc khác nhau: ngừng phục vụ và hoàn tất lifecycle dữ liệu.

## 28. Dọn Redis an toàn: không nhầm clear region với FLUSHALL

Trong Redis, các lệnh có phạm vi khác nhau:

| Hành động | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `DEL exactKey` | Xóa một entry theo key chính xác | Retry muộn có thể xóa entry vừa fill |
| `UNLINK exactKey` | Tách key khỏi keyspace, reclaim memory bất đồng bộ | Key biến mất logic nhưng memory giải phóng có thể trễ |
| `SCAN MATCH prefix*` | Duyệt keyspace **từng phần** | Không tạo snapshot nguyên tử, cần bao phủ mọi node đúng topology |
| `RedisCache.clear()` | Xóa entries theo region do Spring adapter quản lý | Cách quét/xóa phụ thuộc writer/batch strategy; có thể tốn tải |
| `FLUSHDB` | Xóa cả logical Redis DB | Có thể ảnh hưởng nhiều regions/services |
| `FLUSHALL` | Xóa tất cả DB của Redis instance | Có thể gây outage nghiêm trọng |

**Không dùng `FLUSHALL` hoặc `KEYS *` tùy tiện trên Redis production** để dọn một region. Với nhiều namespaces cùng Redis, thao tác sai prefix có thể xóa vùng người khác.

Một **quy trình dọn có phê duyệt** nên là:

~~~text
Input:
  approved full prefix of retired region
  cluster topology / service owner
  maximum delete rate and batch size
  dry-run report and expected key-count range

Preconditions:
  old consumers have stopped reads and writes
  no rollback still depends on old namespace
  backup/retention/security policy acknowledged

Execution:
  scan bounded batches on required nodes
  confirm every candidate starts with exact approved prefix
  optionally UNLINK exact matches at bounded rate
  throttle when Redis CPU, latency or error increases
  record count and stop on unexpected namespace drift

Postconditions:
  no new writes observed
  sample residual keys / repeat bounded scan as appropriate
  verify source QPS, cache p99 and Redis memory/evictions
  mark retired after all checks pass
~~~

Đây là **runbook/pseudocode**, không phải script được phép chạy tự động. `SCAN` không bảo đảm một snapshot bất biến khi keys đồng thời được thêm/xóa; dừng writers cũ là điều kiện quan trọng. Với Redis Cluster, mỗi node có phần keyspace riêng và SCAN/batching phụ thuộc topology/client. **Chạy một SCAN trên một node không chứng minh toàn cluster đã sạch.**

Trong Spring Data Redis, có thể cấu hình batch strategy dùng SCAN thay vì hành vi quét dựa trên KEYS cho một số cache writers; hỗ trợ phụ thuộc driver và topology (Lettuce/Jedis, standalone/Cluster). Kiểm tra tài liệu **đúng phiên bản** và thử trên staging trước khi gọi `Cache.clear()` cho region lớn.

## 29. TTL, backup và retention là ba thời hạn khác nhau

Một vùng `sessionViewV3` TTL 60 giây có thể khiến entry không còn được trả sau 60 giây theo cache semantics, nhưng:

- RDB snapshots trước đó có thể còn chứa key/value.
- AOF và backup copy có lịch rewrite/retention riêng.
- Redis replicas có cơ chế đồng bộ khác cache TTL.
- Application logs, tracing và hỗ trợ vận hành có thể đã lưu cache key.
- Heap dump hoặc test export có thể giữ object Caffeine cũ.

Vì vậy **TTL không phải một cam kết xóa dữ liệu vĩnh viễn trên mọi hệ thống**. Nếu vùng chứa dữ liệu cá nhân hoặc nhạy cảm, lifecycle registry phải có policy về **data retention, backups, access controls và privacy deletion**.

HMAC/opaque keys giúp giảm dữ liệu thô trong keyspace, **không loại bỏ trách nhiệm bảo vệ value**. Rotation của HMAC secret cần namespace/version và kế hoạch cold-start; nếu secret cũ bị lộ, có thể phải **không dual-read** old keys và xem xét xử lý logs/backups theo incident plan.

### Dừng hẳn một vùng có giúp tiết kiệm ngay không?

Không nhất thiết. Khi ngừng read/write, Redis keys có TTL có thể tự hết hạn dần; memory reclaim và backup retention xảy ra theo cơ chế riêng. Trên Caffeine, một local cache trong JVM vẫn chiếm heap đến khi entries bị expire/evict, cache được loại khỏi cấu hình hoặc JVM thay; việc xóa một hằng số trong code không giải phóng memory của process đang chạy.

## 30. Metrics vận hành theo region và version

Một region không nên chỉ được đánh giá bằng “HIT rate cao”. Cần một dashboard theo **cache family, backend và region version**:

| Nhóm | Metric/ý nghĩa | Rủi ro phát hiện |
| --- | --- | --- |
| Traffic | Cache reads/writes/evicts theo giây | Old consumers/writers còn chạy khi retire |
| Results | HIT/MISS/ERROR theo layer | Cold start, Redis outage, key churn |
| Latency | Cache GET/PUT/load/refresh p95/p99 | Nút nghẽn network, cache hoặc nguồn |
| Source QPS | Requests tới DB/search theo workload | Cache có giảm tải và chống stampede? |
| Memory | Redis used memory/evictions, Caffeine heap/GC | Region chiếm quá nhiều nguồn lực |
| Cardinality | Ước lượng unique keys/entry family | Long-tail queries và tenant explosion |
| Freshness | Stale age, version mismatch | Invalidation/TTL vượt SLA |
| Delivery | Outbox pending, lag, invalidation failures | Dữ liệu cũ vẫn được phục vụ sau write |
| Migration | V2 reads/writes, V3 HIT/MISS | Đã an toàn để retire V2 chưa |
| Reliability | Redis timeout, reconnect, breaker, fallback | Redis outage lan thành DB outage |
| Security | Cross-tenant test, key leak detection | Scope/authorization sai |

Dashboard minh họa:

~~~text
Region: productDetailV3
Backend: Redis L2
Traffic                GET/PUT/EVICT per second
Result                 HIT/MISS/ERROR
Latency                read/write/load p95/p99
Source                 DB QPS and saturation
Capacity               keys/memory/evictions
Freshness              version mismatch and stale age
Delivery               after-commit invalidation lag
Lifecycle              active / migrating / retiring
~~~

**Không đưa raw key, user/tenant ID, email, keyword hoặc HMAC digest per-entry thành metric label.** Dùng labels số lượng hữu hạn: region family, version, backend, operation, outcome và nhóm deployment. Per-key labels có thể làm nổ cardinality và tiết lộ dữ liệu cá nhân.

### Đừng tính sai HIT rate đa tầng

Giả sử L1 HIT 85% của mọi logical lookups; L2 HIT 70% trong 15% requests đến L2. Nếu không có error/bypass:

\[
h_{\mathrm{effective}}=0.85+(1-0.85)\times0.70=95.5\%.
\]

Không cộng 85% và 70%. Khi đo migration phải so cùng mẫu số, cùng workload và cùng cửa sổ; V3 cold-start có thể có HIT thấp do chưa warm, không đồng nghĩa thiết kế sai.

## 31. Alert và runbook khi region gặp sự cố

| Triệu chứng | Khả năng | Phải xác minh | Hành động có giới hạn |
| --- | --- | --- | --- |
| HIT giảm sau deploy | Schema/key version đổi, cold start | V2/V3 traffic, source QPS | Giảm rollout, bounded prewarm |
| Redis p99 cao | Pool wait, queue, large payload | Client/server metrics | Throttle, giảm batch, tune theo đo |
| Source QPS tăng mạnh | Cache clear, TTL expiry, outage | Timeline events | Bulkhead/single-flight, circuit |
| Eviction/memory tăng | Long-tail query, TTL, payload | Unique keys/bytes | Admission/TTL/capacity |
| Stale sau commit | Invalidation trễ hoặc L1 mất event | Source version, outbox/JVM | Version gate, repair event |
| Deserialization error | Value schema mismatch | Region/serializer version | Tạm dừng dual-read, isolate |
| Cross-tenant HIT | Key thiếu scope/authorization | Security incident scope | **Bypass region ngay** |
| V2 còn được ghi | Old replica/job chưa drain | Writer metrics, deployment list | Ngừng old writers trước cleanup |
| Cleanup làm p99 xấu | SCAN/UNLINK quá nhanh | Redis CPU/network, backlog | Pause/throttle cleanup |
| Prefix sai môi trường | Config/secret/deploy mismatch | Physical keys qua audit | Stop rollout, sửa cấu hình |

Runbook điều tra:

1. Xác định **region, owner, backend, version, environment** và mức độ nhạy dữ liệu.
2. Phân biệt sự cố correctness/security với sự cố performance; ưu tiên không trả dữ liệu sai quyền.
3. Kiểm tra nguồn authoritative, generation và transaction commit trước khi chỉ nhìn Redis.
4. Dùng tracing/metrics đã redacted; không dán raw keys hoặc token vào ticket.
5. Nếu dữ liệu cache có nguy cơ sai, cân nhắc **bypass riêng vùng bị ảnh hưởng** trước khi clear hàng loạt.
6. Đánh giá source fallback capacity và bật bulkhead/rate limit khi cần.
7. Chọn rollback namespace/feature flag **chỉ nếu bản cũ vẫn an toàn**, không mặc định V2 còn hợp lệ.
8. Phục hồi rồi đo lại p95/p99, cache HIT/MISS/ERROR, source QPS và stale age.
9. Ghi bài học vào catalog/runbook, thêm regression test.

**Một rollback tự động về region cũ có thể làm lỗi nặng hơn** nếu V2 thiếu tenant scope hoặc chứa payload đã bị thu hồi. Đôi lúc đọc nguồn có thẩm quyền với giới hạn tải là lựa chọn an toàn hơn.

## 32. Security và vòng đời vùng cache

Một region chứa tenant pricing, quyền truy cập hoặc search history là một **nguồn dữ liệu phụ cần kiểm soát**, không phải chỉ một công cụ tăng tốc.

- **Data classification:** public, internal, confidential hoặc regulated; có owner và retention.
- **Authorization:** xác thực scope trước cache HIT, không tin tenantId do client tự khai.
- **Key hygiene:** không đưa access token, refresh token, OTP, email, phone, search keyword thô vào key/prefix.
- **Redis ACL:** least privilege, TLS, network isolation và credential rotation.
- **Serialization:** chỉ đọc payload hợp lệ, kiểm soát types và backward compatibility.
- **Telemetry:** log/traces/metrics không lộ raw key hoặc user identifiers.
- **Backup:** RDB/AOF/heap dumps có access và retention policy; TTL không xóa tức thì mọi bản sao.
- **Incident handling:** khi secret hoặc key cũ lộ, đổi namespace/HMAC version và đánh giá hậu quả tới hit rate/source QPS.
- **Deletion requests:** xóa live entries và xử lý các bản lưu/backup theo policy; không coi `DEL` là xóa vĩnh viễn ở mọi nơi.

Một Redis prefix như `dc:prod:catalog:...` **không phải tường bảo mật**. Nó hỗ trợ định danh và cleanup, nhưng không thay authorization và quyền hệ thống.

## 33. Kiểm thử naming, lifecycle và multi-version rollout

| Test | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Static names | Khởi động Spring managers | Chỉ regions đã được catalog đăng ký |
| Unknown region | Gọi cache name có typo | Không tạo region ngoài allowlist |
| Key equivalence | Query params khác thứ tự nhưng cùng nghĩa | Cùng key/đúng result |
| Tenant isolation | Hai tenants cùng productId | Không cross-tenant HIT |
| Redis prefix | Redis test container | Đúng env/service/region/version |
| TTL | Product 5m, search 45s | Entries mới theo policy từng vùng |
| Caffeine capacity | Populate vượt `maximumSize` | Evictions và memory nằm trong budget |
| Serializer | Reader V3 gặp payload V2 | Không deserialize nhầm/không data leak |
| Blue/green | V2/V3 chạy song song | Không ghi bytes V2 vào namespace V3 |
| Rollback | Return to old release | Không đọc stale hoặc unauthorized data |
| Prewarm | Nhiều hot keys requests | Source QPS và concurrency bounded |
| Update/delete/rollback | Source transaction thật | Không phục vụ value chưa commit |
| Multi-JVM | Caffeine A/B + Redis shared | Invalidation/TTL/generation đúng SLA |
| Event replay | Outbox retry/duplicate | Không active generation rollback |
| Deprecation | Tắt V2 consumers | V2 reads/writes bằng 0 trước cleanup |
| Cleanup dry-run | Match prefix V2 | Không match V3 hoặc service khác |
| Redis timeout | Inject network fault | ERROR không bị coi MISS |
| Metric hygiene | Hàng nghìn keys | Labels không tăng theo key count |

**Kiểm thử Spring AOP qua bean thực** để `@Cacheable` có HIT, không dùng self-invocation rồi kết luận annotation đã chạy. Test transaction phải **commit thật**: `@Transactional` ở class test có thể che `AFTER_COMMIT` trước khi assert.

Dùng Redis Testcontainers cho physical keys/TTL/serialization; dùng fake Ticker của Caffeine cho TTL khi thích hợp; dùng barrier/latch để tái hiện race, không sleep ngẫu nhiên.

## 34. Đánh giá chi phí trước khi duy trì một region

Mô hình đơn giản nếu mỗi MISS tạo một source read và không có retry/coalescing:

\[
Q_{\mathrm{source}}\approx Q_{\mathrm{requests}}\times(1-h).
\]

Ví dụ giả định:

~~~text
HTTP request rate:           8,000 / s
Effective cache HIT:            90%
Estimated source reads:        800 / s

Nếu Redis lỗi, mọi GET fallback nguồn:
Possible source reads:       8,000 / s
Source amplification:           10x
~~~

Cần đo thêm:

1. Redis GET/SET latency, network traffic, serializer CPU và key overhead.
2. Caffeine heap mỗi JVM nhân số replicas, allocation/GC p99.
3. Redis `used_memory`, replication, backups, eviction churn.
4. Tải DB/search khi TTL expiry/cold start hoặc Redis outage.
5. Chi phí invalidation event bus/outbox, retries và reconciliation.
6. Chi phí phát triển/tái kiểm thử khi value schema/key version đổi.
7. Correctness/security cost của stale reads và cross-tenant data.
8. Lợi ích thực tế so với cache bypass/DB query optimization.

**Một region HIT thấp, key cardinality cao và payload chứa PII** có thể đáng được retired hơn là tăng Redis cluster. Ngược lại, HIT 99% nhưng stale vượt SLO cũng không được gọi là hiệu quả.

## 35. Case study: tách vùng products chung thành catalog có phiên bản

Một hệ thống catalog có 8 Spring Boot replicas, Redis shared và Caffeine local. Thiết kế cũ:

~~~text
Cache name: products
Redis key:  products::42
Serializer: legacy Product DTO
TTL: default 24h
Owner: unclear
~~~

Sau khi thêm tenant pricing, visibility `published` và search ranking mới, vùng `products` có nhiều lỗi: key `42` thiếu tenant/scope, TTL quá dài, schema value không có version, deploy mới đọc nhầm bytes cũ, replicas cũ tiếp tục ghi namespace.

**Thiết kế đích:**

| Region | Backend | Identity và chính sách |
| --- | --- | --- |
| `productDetailV3` | Redis L2 | Trusted tenant+visibility+productId, TTL 5m, after-commit invalidate |
| `productHotLocalV3` | Caffeine L1 | Cùng business scope, TTL 30s, version guard/capacity |
| `catalogSearchPageV5` | Redis L2 | Filter/sort/page/ranking/indexGeneration, TTL 45s, hot-page admission |
| `categoryCountV2` | Redis L2 | Scope+category+generation, TTL 30s |
| Giá checkout cuối | Source | Không dùng cached price làm quyết định |

Các TTL chỉ là **minh họa**, cần hiệu chỉnh theo freshness SLO và số liệu vận hành.

**Triển khai:**

1. Thêm cache catalog, chủ sở hữu, key schema/serializer, TTL, memory limit, security classification.
2. Cấu hình Redis/Caffeine managers cho static region names và prefix có version.
3. Tách security facade, bảo đảm tenant/permission scope trước cache HIT.
4. Canaries 5%→25%→100%, đo p95/p99, Redis HIT/MISS/ERROR, source QPS, memory, stale reads.
5. Prewarm hot keys trong source budget; tránh prewarm toàn bộ long-tail search.
6. Test update/delete/rollback, negative cache, category changes, index publish lag và L1 mất event.
7. Khi dual-run, invalidation phải bao gồm namespaces còn được consumers thực sự dùng.
8. Không fallback `products::42` cũ thiếu tenant scope dù HIT rate có giảm.
9. Chỉ cutover khi correctness/security/latency đạt điều kiện.
10. Ngừng old readers/writers, drain replicas, jobs và late loaders; xác nhận V2 traffic về 0.
11. Chờ TTL hoặc selective cleanup exact prefix có dry-run/rate limit, không `FLUSHALL`.
12. Xử lý backups/logs cũ theo retention; cập nhật trạng thái vùng sang `retired`.

**Tiêu chí thành công:** không cross-tenant HIT, không lỗi serializer, không stale vượt SLA, không source stampede khi migration, không V2 writes sau retire và không dọn nhầm region khác.

**Bài học:** đổi region là một thay đổi **hợp đồng dữ liệu, phạm vi truy cập và vận hành**, không chỉ thay string trong `@Cacheable`.

## 36. Những anti-pattern thường gặp trong vận hành

| Anti-pattern | Hậu quả | Cách tiếp cận đúng |
| --- | --- | --- |
| `cacheNames` lấy trực tiếp từ request | Sinh vô hạn regions, metrics và memory | Static allowlist; request dimensions trong entry key |
| Region tên `cache1`, `data`, `new` | Không rõ source/schema/owner | Business family + version |
| Một vùng dùng payload V2/V3 không tương thích | Deserialize/type confusion | Versioned namespace, migration tests |
| Prefix Redis chứa email/access token | Key lộ qua SCAN/logs/backups | Opaque/HMAC + trusted scope |
| Bỏ tenant khỏi key để tăng HIT | Cross-tenant data leakage | Authorization và scoped key |
| Một TTL mặc định cho mọi region | Một số dữ liệu stale hoặc quá nhiều MISS | TTL theo contract/SLO |
| Coi prefix là quota vật lý | Region lớn đẩy evict region khác | Admission/capacity và Redis node planning |
| Coi `CompositeCacheManager` là L1/L2 | Thiếu read-through và coherence | Explicit multi-tier adapter |
| Thay TTL rồi tin old entries đổi ngay | Stale lâu hơn policy mới | Version/cutover/expiry plan |
| Đổi `@Cacheable` nhưng quên `@CacheEvict` | Xóa nhầm hoặc không xóa key | Shared key factory/catalog |
| Coi `beforeInvocation=false` = after commit | Redis evict trước DB commit | Test transaction synchronization |
| Đổi DTO/serializer nhưng giữ key cũ | Lỗi đọc value hoặc sai representation | Versioned schema |
| Dual-read V2 thiếu permission scope | Trả data ngoài quyền | Bỏ old fallback, đọc nguồn |
| Bump search generation trước index ready | Cache bản index cũ ở namespace mới | Publish generation after queryable |
| `FLUSHALL` để retire một region | Mất cache khác, DB outage | Bounded exact-prefix cleanup |
| `KEYS *` trên production để kiểm đếm | Có thể blocking và quá tải | Metrics/bounded SCAN theo runbook |
| Cleanup khi old writers còn chạy | Keys hồi sinh | Stop readers/writers, drain jobs |
| Prewarm mọi keyword và page | Churn và source overload | Hot-set + QPS/admission budget |
| Gỡ code nhưng không retire region | Dangling keys/alerts/backups | Deprecation/cleanup process |
| Retry Redis SET/DEL mù sau timeout | Có thể ghi đè/xóa value mới | Version/idempotency/reconciliation |
| Chỉ giám sát HIT rate | Không thấy stale, security, p99, chi phí | Latency+freshness+source QPS |

Một lỗi cấu hình nhỏ trong tên có thể tạo **một vùng mới rỗng**, khiến hệ thống bỗng 100% MISS, hoặc khiến reader/evict chọn sai namespace. Kiểm thử **tên và cấu hình** có thể ngăn các đợt outage tốn kém không kém gì test logic caching.

## 37. Checklist cho lifecycle và naming

~~~yaml
# Checklist vận hành; không phải Spring Boot config chạy trực tiếp.
service: DATA_CACHING
chapter: Vận hành
topic: Quản lý vòng đời vùng cache và quy ước đặt tên
region:
  name: stable-business-name-with-schema-version
  owner: assigned-and-reviewed
  sourceOfTruth: documented
  consumers: enumerated
  lifecycle: proposed-approved-canary-active-deprecated-retired
  cacheManager: explicitly-selected
  dynamicCreation: disabled-unless-approved
key:
  prefix: validated-environment-service-region
  scope: trusted-tenant-and-permission-if-required
  canonicalization: same-semantics-as-source
  hmacVersion: explicit-when-needed
  sourceGeneration: separate-from-schema-version
  rawCredentials: forbidden
  rawPersonalData: minimized
policy:
  ttl: per-region-from-freshness-budget
  admission: bounded-by-workload
  capacity: measured-and-bounded
  invalidation: after-commit-with-version-protection
  backendFailure: error-not-not-found
release:
  incompatibleChange: versioned-namespace
  mixedVersions: tested
  rollback: compatible-and-security-reviewed
  prewarm: bounded-source-qps-and-concurrency
retirement:
  oldReaders: stopped-and-verified
  oldWriters: stopped-and-verified
  asyncJobsAndLateLoaders: drained
  backupsAndRetention: reviewed
  cleanup: dry-run-exact-prefix-throttled
  flushAll: forbidden-for-region-scope
monitoring:
  - hit-miss-error-by-region-and-layer
  - read-write-load-p95-p99
  - source-qps-and-fallback
  - key-cardinality-and-memory
  - stale-reads-and-invalidation-lag
  - active-version-read-write-rate
security:
  accessControls: least-privilege
  keyLogging: redacted
  piiMetricLabels: forbidden
testing:
  - key-schema-and-tenant-isolation
  - serializer-compatibility
  - multi-jvm-invalidation
  - update-delete-rollback
  - outbox-event-replay-and-late-loader
  - canary-rollback
  - safe-decommission
~~~

Trước mỗi release hoặc retirement, owner cần trả lời:

1. Tên region có rõ business family/schema và được đăng ký hữu hạn chưa?
2. Đội nào sở hữu, nguồn nào có thẩm quyền và những service nào đang đọc/ghi?
3. Cache manager và Redis prefix có phân biệt môi trường/service/region không?
4. Entry key có tenant/permission đúng mà không ghi raw secrets/PII không?
5. TTL/eviction/admission có dựa trên workload và freshness SLO không?
6. Thay đổi key/value serializer có cần version namespace mới không?
7. Blue/green cùng hoạt động có bảo đảm compatibility hoặc isolation không?
8. `@Cacheable` và invalidation adapter có cùng key factory không?
9. Caffeine L1 tại JVM B có bị stale khi JVM A xóa Redis L2 không?
10. Khi DB rollback hoặc Redis DEL timeout, value có thể sai không?
11. Prewarm/cold start có giới hạn source QPS không?
12. Vùng deprecated còn bao nhiêu read/write và scheduled jobs?
13. Cleanup có dry-run, exact approved prefix, stop rule và rate limit không?
14. Có cần xử lý backup/log/heap dump sau khi live keys biến mất không?
15. Sau thay đổi, có dashboard p95/p99, memory, HIT/MISS/ERROR, stale và source QPS không?
16. Có rollback plan **không quay lại vùng cũ thiếu quyền hoặc serializer** không?

## 38. Câu hỏi tự kiểm tra

1. Cache name của Spring khác Redis physical key và entry key thế nào?
2. Vì sao một logical cache region không tự tạo storage quota Redis độc lập?
3. Một vùng có 10.000 entries khác 10.000 cache names về chi phí ra sao?
4. Vì sao không tạo `cacheNames` theo tenant hoặc keyword từ HTTP request?
5. Một cache catalog tối thiểu cần những fields nào?
6. Tên `productDetailV3` mang lại lợi ích gì, và khi nào không cần tăng V3 lên V4?
7. Nếu thay TTL 5 phút xuống 30 giây, entries cũ có tự đổi thời hạn tức thì không?
8. Danh tính environment, logical region và entry khác nhau thế nào?
9. HMAC key có thay kiểm tra quyền và invalidation khi revoke không?
10. Một list/search key cần những dimensions gì để không gộp nhầm results?
11. Khi nào không nên đưa user ID vào cache entry key của trang public?
12. Caffeine cache ở JVM B có tự biết JVM A gọi Redis DEL không?
13. `CompositeCacheManager` có triển khai read-through L1→L2 không?
14. `maximumSize` khác `maximumWeight` trong Caffeine thế nào?
15. Redis `maxmemory` có áp một quota riêng cho prefix `productDetailV3` không?
16. Vì sao search pages và product details cần TTL/admission khác nhau?
17. Làm sao từ chối yêu cầu tạo cache name nằm ngoài allowlist?
18. Khi đổi serializer, trường hợp nào được dùng lại bytes V2 trong V3?
19. Phân biệt key-schema version, HMAC version, source version và search generation.
20. Vì sao không nên dual-read V2 nếu V2 thiếu tenant scope?
21. Khi rolling deploy, invalidation phải ảnh hưởng những namespaces nào?
22. Rollback code binary có tự rollback dữ liệu đã ghi Redis không?
23. Prewarm mọi search query có làm source QPS luôn giảm không?
24. Cần đo gì để chọn hot keys prewarm và giới hạn job?
25. Vì sao old writer còn hoạt động làm region cleanup không kết thúc ổn định?
26. `SCAN` có phải snapshot toàn Redis Cluster không?
27. `UNLINK` khác `DEL` trong việc giải phóng memory thế nào?
28. Tại sao không nên `FLUSHALL` để xóa một region?
29. TTL 60 giây có bảo đảm mọi logs/backup/heap dump không còn key không?
30. Dùng các metrics nào để chứng minh một region đã retired?
31. Khi Redis outage, source QPS có thể tăng bao nhiêu so với trạng thái HIT cao?
32. Vì sao HIT 99% không chứng minh cache đúng, an toàn và đủ mới?
33. Một event cũ có thể làm active generation giảm trong trường hợp nào?
34. Vì sao entity version không đại diện toàn search index generation?
35. Thiết kế test hai Caffeine instances và Redis shared khi product từ v7 sang v8.
36. Khi product đổi category, cần invalidation những regions/pages/count nào?
37. Sự cố cross-tenant HIT nên được xử lý thế nào trước khi tối ưu cache hit rate?
38. Hãy lập kế hoạch chuyển từ `productDetailV2` sang `productDetailV3` với rollback an toàn.
39. Nêu metrics cần so trước/sau migrate hoặc thay TTL một region.
40. Soạn runbook khi một ứng dụng vô tình dùng prefix `prod` trong staging mà không xóa cả keyspace.

## 39. Kết luận: vùng cache phải có tên, chủ sở hữu và lộ trình kết thúc

**Quản lý vòng đời vùng cache và quy ước đặt tên** là một phần cốt lõi của chương **Vận hành** trong **DATA_CACHING**. Mỗi vùng cần **danh tính, chủ sở hữu, nguồn có thẩm quyền, key/value schema, phiên bản, TTL/dung lượng/admission và chính sách invalidation/failure** rõ ràng. Tên logic tốt giúp con người hiểu chức năng, còn keyspace/serializer/version bảo đảm dữ liệu có thể đọc đúng qua các đợt triển khai.

Với **Spring Cache**, quản lý `cacheNames` hữu hạn và chỉ định `CacheManager` rõ; với **Redis**, dùng prefix service/môi trường/region, đo memory và dọn namespace có giới hạn thay vì `FLUSHALL`; với **Caffeine**, nhớ mỗi JVM có bản sao, capacity/GC và stale policy riêng. Cần tách **key schema, HMAC secret version, source entity version và index generation** để không nhầm lẫn trong rolling deployment hoặc rollback.

Khi tạo vùng mới, chứng minh lợi ích và SLO. Khi thay đổi không tương thích, dùng versioned namespace có canary, prewarm có budget và compatibility tests. Khi bỏ vùng cũ, dừng mọi read/write, drain jobs/late loaders, chờ TTL hoặc cleanup đúng prefix và xử lý backups/retention. Mỗi giai đoạn đều phải quan sát **HIT/MISS/ERROR, p95/p99, source QPS, memory, stale reads và invalidation lag**.

**Một vùng cache được vận hành tốt không chỉ có tên dễ hiểu: nó có hợp đồng đúng đắn, phiên bản tương thích, người chịu trách nhiệm và quy trình loại bỏ an toàn mà không làm gián đoạn nguồn dữ liệu hoặc rò rỉ thông tin.**
