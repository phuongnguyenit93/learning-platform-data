# Serialization key, value và prefix theo môi trường

## 1. Vì sao một cache test xanh vẫn có thể sai ở Redis thật?

Giả sử ứng dụng Order dùng Redis để cache thông tin sản phẩm trước khi tạo đơn. Một unit test mock `CacheManager` cho kết quả xanh: lần truy cập đầu gọi database, lần thứ hai lấy dữ liệu từ cache. Nhưng khi dùng Redis thật, một trong các lỗi sau có thể xảy ra:

- Ứng dụng A ghi key bằng `JdkSerializationRedisSerializer`, ứng dụng B tìm cùng key bằng `StringRedisSerializer`: cả hai gọi cùng một chuỗi logic nhưng **byte key khác nhau**, dẫn tới cache miss.
- Ứng dụng đổi Java class/field nhưng Redis vẫn lưu payload JDK hoặc JSON của phiên bản trước: đọc cache ném lỗi deserialize sau khi triển khai.
- Profile `integration` và `development` trỏ cùng Redis server nhưng không có prefix riêng: test ghi đè cache của developer.
- Hai JUnit classes chạy song song cùng `cache.clear()` hoặc `FLUSHDB`: một test xóa dữ liệu mà test kia đang dùng.
- Redis trả kết quả từ cache cũ nên test pass dù truy vấn PostgreSQL, transaction hoặc logic invalidation thực tế bị lỗi.
- `@Cacheable` dùng prefix do `RedisCacheManager` tự quản, trong khi code `RedisTemplate` tự ghi key không có prefix, làm hai đường cache không tương tác như dự kiến.

Đó là lý do **serialization và phân vùng namespace không chỉ là chuyện cấu hình**. Chúng là hợp đồng dữ liệu giữa mã ứng dụng, Redis và những phiên bản hoặc worker cùng sử dụng cache.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, người học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo suite ổn định trên CI. Bài thuộc chương **Cache và Redis**, tập trung vào **serialization key, value và prefix theo môi trường**.

Sau bài học, bạn có thể:

- Phân biệt key logic của Spring Cache với **byte key vật lý** và value bytes được lưu trong Redis.
- Chọn key/value serializers thích hợp cho `RedisTemplate`, `StringRedisTemplate` và `RedisCacheManager`.
- Thiết kế prefix theo `application/environment/tenant/cache/schema version/test run` mà không tạo xung đột ngoài ý muốn.
- Kiểm chứng serialization, deserialization, TTL, cache hit/miss và isolation trên **Redis Testcontainer thật**.
- Nhận biết những rủi ro khi đổi kiểu JSON/JDK serializer, class type hints, key generator hoặc quy tắc prefix.
- Thiết kế migration/rollback cache và cleanup không phá dữ liệu của test hay ứng dụng khác.

**Nguyên tắc trung tâm:** tên key bạn thấy trong code không phải toàn bộ key được gửi tới Redis; cần kiểm tra **bytes thực, codec thực, namespace thực và trạng thái thực sau mỗi thao tác**.

## 2. Ví dụ xuyên suốt: Product lookup trước khi tạo Order

Ứng dụng Order có một `ProductCatalogService` đọc sản phẩm từ PostgreSQL hoặc Inventory HTTP API, sau đó cache thông tin cần dùng để tạo đơn:

```mermaid
flowchart LR
    HTTP["POST /orders"] --> OS["OrderService"]
    OS --> PC["ProductCatalogService"]
    PC --> CM["Spring Cache / RedisTemplate"]
    CM --> REDIS[("Redis")]
    PC --> DB[("PostgreSQL")]
    PC --> INV["Inventory HTTP"]
    OS --> ORD[("Order transaction")]
```

Một cache entry có thể có dạng:

```json
{
  "sku": "BOOK-001",
  "displayName": "Sách kỹ thuật",
  "currency": "VND",
  "unitPriceMinor": 150000,
  "schemaVersion": 2
}
```

Với cùng SKU `BOOK-001`, một hệ thống có thể cần những namespace độc lập:

```text
learning:dev:order:productBySku:v2:BOOK-001
learning:integration:order:productBySku:v2:BOOK-001
learning:staging:order:productBySku:v2:BOOK-001
learning:prod:order:productBySku:v2:BOOK-001
```

Các chuỗi trên là **quy ước thiết kế minh họa**, không phải key Redis bắt buộc do Spring Boot sinh ra. Khi dùng `@Cacheable`, key thường còn được `CacheManager` ghép prefix với cache name và kết quả `KeyGenerator`. Vì vậy cần kiểm tra chính xác key cuối cùng thay vì chỉ nhìn template string.

**Câu hỏi kiểm thử:** liệu `dev` có đọc được cache của `prod`? Một phiên bản v1 có parse được JSON v2 không? Một lỗi parse cache có làm order sai giá không? Một transaction rollback có vô tình đẩy stale cache value sang Redis không?

## 3. Redis lưu bytes: serialization là một phần của giao thức

Redis làm việc với những keys và values được biểu diễn bằng bytes. Tại lớp lệnh `GET`/`SET`, không có khái niệm Java `ProductCacheEntry`, Kotlin data class hay DTO JSON. Chương trình phải mã hóa object thành bytes khi ghi và giải mã bytes thành object khi đọc.

```mermaid
flowchart LR
    LK["Java key: BOOK-001"] --> KS["Key serializer"]
    KS --> BK["Redis key bytes"]
    OB["Java ProductCacheEntry"] --> VS["Value serializer"]
    VS --> BV["Redis value bytes"]
    BK --> R[("Redis")]
    BV --> R
    R --> RK["Raw GET key"]
    RK --> DV["Value deserializer"]
    DV --> OUT["Java object"]
```

Hai thao tác phải tương thích **từng chiều**:

| Chiều | Điều phải khớp | Khi không khớp |
| --- | --- | --- |
| Ghi/đọc key | Cách encode key, prefix, cache name, field values | Redis lookup miss dù người viết nghĩ hai key giống nhau |
| Ghi/đọc value | Codec, charset, JSON schema, type metadata | Deserialization exception hoặc silent conversion sai |
| Hash key/field | Hash key serializer và hash value serializer riêng | `HGET` không thấy field hoặc đọc sai field |
| TTL | Đơn vị, thời điểm set, refresh policy | Dữ liệu hết hạn quá sớm hoặc tồn tại vô hạn |
| Namespace | Environment, tenant, app, schema version | Trùng key, rò dữ liệu hoặc xóa nhầm |

Ví dụ với `StringRedisSerializer`, chuỗi `BOOK-001` thường được mã hóa UTF-8. Với `JdkSerializationRedisSerializer`, cùng một String có thể được mã hóa theo Java Object Serialization và bắt đầu với **Java serialization stream header**, không phải UTF-8 text thuần. Do vậy lệnh Redis CLI dùng key chữ thường không nhất thiết tìm thấy key do một template dùng Java serializer ghi.

### 3.1. Key logic và key vật lý là hai đối tượng khác nhau

Giả sử method:

```java
@Cacheable(cacheNames = "productBySku", key = "#sku")
public ProductCacheEntry findBySku(String sku) { ... }
```

`#sku` là một **key expression**, nhưng `RedisCacheManager` có thể tạo key thực dạng:

```text
productBySku::BOOK-001
```

Nếu custom cache prefix là `learning:integration:order:productBySku:v2:`, key sẽ đổi tương ứng. Nếu cấu hình value/key serializer khác nhau giữa CacheManager và một `RedisTemplate`, hai client không tự tương thích chỉ vì đều trỏ đến cùng Redis.

### 3.2. Điều không nên suy ra từ Redis CLI

`redis-cli KEYS "*"` hoặc `SCAN` hiển thị một cách biểu diễn text của bytes, không phải bằng chứng rằng mọi key đều là UTF-8 hợp lệ. Với key binary, kết quả có thể chứa ký tự escape hoặc khó đọc. Redis CLI cũng không decode JSON/JDK serialization thay ứng dụng.

Trong test nên quan sát key/value bytes qua Redis connection API hoặc Redis `SCAN` với decoder rõ, không dựa hoàn toàn vào log `toString()` của key/value Java.

## 4. RedisTemplate, StringRedisTemplate và RedisCacheManager có quyền cấu hình riêng

Spring Data Redis có nhiều lớp API cùng truy cập Redis nhưng **không nhất thiết dùng cùng serializer**:

| API | Mục tiêu | Điểm cấu hình |
| --- | --- | --- |
| `RedisTemplate<K,V>` | Redis operations dạng key/value/hash/list/set... | `keySerializer`, `valueSerializer`, `hashKeySerializer`, `hashValueSerializer` |
| `StringRedisTemplate` | Redis keys/values theo text | Dùng string serializers theo thiết kế, phù hợp text/debug |
| `RedisCacheManager` | Cache abstraction cho `@Cacheable`, `@CachePut`, `@CacheEvict` | `RedisCacheConfiguration`: prefix, key/value serialization, TTL |
| Repository mapping Redis | Spring Data Redis entities/indexes | Keyspace/id mapping riêng; không tự đồng nhất với Spring Cache |
| Reactive RedisTemplate | Non-blocking Redis operations | Reactive serialization context, transaction/lifecycle riêng |

`RedisTemplate` theo cấu hình mặc định của Spring Data Redis có thể dùng **JDK serialization** ở một số đường operation nếu bạn không set serializers. `StringRedisTemplate` được thiết kế cho chuỗi. Spring Boot có thể tạo các beans mặc định và auto-configure RedisCacheManager theo version/properties hiện hành; một custom `RedisTemplate`/manager sẽ làm behavior thay đổi. **Không giả định mọi project mặc định dùng JSON.**

### 4.1. Bean RedisTemplate được cấu hình tường minh

```java
@Configuration(proxyBeanMethods = false)
class RedisProductConfiguration {

    @Bean
    RedisTemplate<String, ProductCacheEntry> productRedisTemplate(
            RedisConnectionFactory connectionFactory) {
        RedisTemplate<String, ProductCacheEntry> template =
            new RedisTemplate<>();
        template.setConnectionFactory(connectionFactory);

        StringRedisSerializer keyCodec = new StringRedisSerializer();
        Jackson2JsonRedisSerializer<ProductCacheEntry> valueCodec =
            new Jackson2JsonRedisSerializer<>(
                ProductCacheEntry.class
            );

        template.setKeySerializer(keyCodec);
        template.setValueSerializer(valueCodec);
        template.setHashKeySerializer(keyCodec);
        template.setHashValueSerializer(valueCodec);
        template.afterPropertiesSet();
        return template;
    }
}
```

Đây là mẫu minh họa cho Spring Data Redis versions có constructor `Jackson2JsonRedisSerializer<>(Class<T>)`; dùng imports và version cụ thể của dự án. Nếu `ProductCacheEntry` chứa `Instant`, `LocalDate` hoặc custom polymorphic types, cần cấu hình Jackson mapper/modules và serializer tương thích. Ở nhiều phiên bản Spring Data Redis có constructor nhận `ObjectMapper` hoặc builder tương ứng; lựa chọn API thực tế theo bộ thư viện, không trộn overload giữa các phiên bản.

**Lưu ý:** cấu hình `productRedisTemplate` **không tự cấu hình RedisCacheManager**. Nếu một service dùng `@Cacheable`, phải kiểm tra riêng `CacheManager` có key/value serializer và prefix tương ứng.

### 4.2. Vì sao phải set hash serializers?

`opsForHash().put("product:BOOK-001", "stock", 12)` có **hai tầng key**: Redis key ngoài và hash field name `stock`. `keySerializer` không kiểm soát cách mã hóa `stock` nếu hash key serializer khác. Với mã đọc từ ứng dụng khác, bytes của hash field và value phải dùng cùng quy tắc; test chỉ `GET` string-key không phát hiện mismatch ở `HGET`.

### 4.3. Tránh dùng cùng một template cho nhiều dạng dữ liệu bất đồng

Một `RedisTemplate<String,Object>` với generic JSON serializer có thể thuận tiện, nhưng khi chứa nhiều DTO versions sẽ cần giải quyết type metadata, schema evolution và unknown fields. Với một cache có value type cố định, serializer kiểu cụ thể thường dễ kiểm tra hơn. Với nhiều type, phải có policy discriminator/version và security rõ, không deserialize object types tùy ý từ Redis dữ liệu không tin cậy.

## 5. Chọn value serializer: JSON, JDK hay một codec khác?

| Codec | Ưu điểm | Rủi ro | Dùng khi |
| --- | --- | --- | --- |
| `StringRedisSerializer` | Dễ debug, liên thông với đa ngôn ngữ | Chỉ biểu diễn text; DTO phải tự encode | Key hoặc value text |
| JSON serializer với DTO cố định | Dễ quan sát; schema tương đối rõ | Đổi field/type/time format gây incompatibility | Cache DTO được version hóa |
| Generic JSON với type hints | Hỗ trợ nhiều object types | Java class metadata, cross-version/cross-language khó, cần kiểm soát trust | Hệ thống Java kiểm soát codec chặt |
| JDK serialization | Giữ object graph Java (trong giới hạn serialization) | Gắn chặt class/serialVersionUID; khó debug; rủi ro bảo mật | Chỉ khi có lý do và trust boundary phù hợp |
| MessagePack/CBOR/Protobuf/Avro tùy dự án | Compact/typed contract theo schema | Tooling, registry, migration phức tạp | Cần hiệu suất/đa ngôn ngữ/schema rõ |

### 5.1. JDK serialization và tính tương thích

Nếu key/value dùng JDK serialization, dữ liệu gắn với Java class name, object graph và quy tắc `Serializable`. Thay package, class hierarchy, `serialVersionUID` hoặc kiểu field có thể gây `InvalidClassException`, `ClassNotFoundException` hoặc lỗi đọc dữ liệu cũ. Nó cũng không phải format phù hợp để Go/Python/Rust consumer tự đọc.

Quan trọng hơn, **deserialization của Java object từ dữ liệu không tin cậy là một ranh giới an ninh**. Không chấp nhận bytes Redis do actor không tin cậy ghi rồi đưa vào Java deserializer một cách tùy tiện. Việc dùng Redis sau firewall không biến mọi key thành trusted input; thiết kế quyền ghi và codec an toàn từ đầu.

### 5.2. JSON dễ đọc không đồng nghĩa schema tự an toàn

JSON có thể gây lỗi do:

- Đổi `unitPriceMinor` thành `unitPrice` nhưng consumer cũ vẫn đọc field cũ.
- Đổi số nguyên thành chuỗi hoặc đổi currency/đơn vị mà type checker không thấy.
- Format `Instant` trước đây là ISO-8601, phiên bản mới ghi epoch milliseconds.
- Jackson mapper thay chính sách unknown properties, enum hoặc null handling.
- DTO được rename/repackage nhưng serializer generic ghi `@class`/type hint phụ thuộc Java class.

**Nên tách cache DTO khỏi entity JPA trực tiếp.** Hibernate proxies/lazy collections và object graph lớn không phù hợp để serialize bừa vào cache. Dùng một `ProductCacheEntry` rõ schema version và chỉ những fields cần thiết.

### 5.3. Tính ổn định của type metadata

Một serializer JSON generic có thể ghi type hint để deserialize object. Nếu payload chứa full Java class name, việc đổi package có thể làm cache cũ không đọc được dù JSON data fields không đổi. Nếu dùng polymorphic deserialization, chỉ cho phép types cần thiết bằng cơ chế allowlist/polymorphic type validation theo Jackson version; đừng bật default typing chấp nhận mọi class từ payload ngoài ranh giới tin cậy.

Không thay type hints bằng thao tác bắt mọi exception rồi `return null` một cách im lặng: một cache miss và một payload không tương thích là hai trạng thái vận hành khác nhau, cần có logs/metrics và fallback policy.

## 6. Thiết kế key: ổn định, có ý nghĩa và không lộ dữ liệu nhạy cảm

Một khóa Redis tốt có thể theo mẫu:

```text
<application>:<environment>:<service>:<cache>:<schemaVersion>:<tenant>:<businessId>
```

Ví dụ:

```text
learning:integration:order:productBySku:v2:tenant-07:BOOK-001
```

Mẫu này minh họa các chiều sở hữu. Tùy topology, `service` và `application` có thể trùng nên không nhất thiết cần cả hai. Quan trọng là **prefix không va chạm** với người dùng/môi trường khác và **value schema version** có chính sách nâng cấp rõ.

### 6.1. Thành phần nên/không nên nằm trong key

| Thành phần | Lý do đưa vào | Lưu ý |
| --- | --- | --- |
| Application/service | Tránh đụng cache namespace khác | Dùng identifier ổn định theo đội |
| Environment | Tách dev/integration/staging/prod | Không coi prefix thay thế Redis ACL/security |
| Test run ID | Tách nhiều CI workers chạy song song | Có cơ chế TTL/cleanup tránh tích lũy |
| Cache name | Ngăn `productBySku` đụng `priceBySku` | Spring Cache có thể đã tự prefix cache name |
| Schema version | Đổi codec/key format mà không đọc dữ liệu cũ | Cần purge/TTL và migration |
| Tenant | Chặn cache leakage giữa tenants | Key generator phải đưa tenant vào mọi đường truy cập |
| Business ID | Tìm đúng đối tượng | Canonicalize/escape để không có ambiguous keys |
| Email/token/PII thô | **Không khuyến khích** | Redis keys có thể xuất hiện trong logs/monitoring/CLI |

Nếu SKU hoặc tenant ID có dấu `:`, newline hay ký tự không chuẩn, cần **quy tắc canonicalization/escaping hoặc length-prefix encoding**. Ví dụ ghép `tenant + ":" + sku` mà không escape có thể biến hai tuple khác nhau thành cùng chuỗi. Với khóa chứa dữ liệu nhạy cảm, cân nhắc keyed HMAC/hash thích hợp thay vì lộ PII trong raw Redis key; prefix bản thân **không mã hóa hay bảo mật dữ liệu**.

### 6.2. Tenant isolation phải là invariant

```text
tenant-A:BOOK-001  -> giá / quyền xem của tenant A
tenant-B:BOOK-001  -> giá / quyền xem của tenant B
```

Một cache `@Cacheable(key="#sku")` trong service multi-tenant có thể trả dữ liệu tenant A cho tenant B nếu cache name/prefix không chứa tenant. Test bắt buộc tạo **cùng SKU ở hai tenants**, với values khác nhau, rồi kiểm tra cache keys/GET results tách biệt. Không dùng một tenant duy nhất để “chứng minh” multi-tenant isolation.

### 6.3. Redis Cluster và cặp dấu ngoặc nhọn `{...}`

Trong Redis Cluster, đoạn giữa `{...\}` có thể là **hash tag** được dùng khi tính hash slot. Ví dụ hai keys `order:{123}:view` và `order:{123}:events` có thể được ép vào cùng slot. Điều này hữu ích khi một multi-key command cần cùng slot, nhưng **không nên tự động bọc mọi tenant/env trong ngoặc nhọn**: có thể tạo hot spot hoặc xung đột slot không mong muốn.

Nếu có multi-key operation trong Cluster, thiết kế hash tag theo nhóm dữ liệu thật sự cần cùng slot và test trên topology Cluster phù hợp; Redis Testcontainer standalone không chứng minh quy tắc cross-slot trong Cluster.

## 7. Spring Cache key generation khác việc ghép prefix thủ công

`@Cacheable` sử dụng **cache name + key generator/SpEL key** theo Spring Cache abstraction; `RedisCacheManager` quyết định cách biến chúng thành key bytes.

```java
@Cacheable(
    cacheNames = "productBySku",
    key = "#tenantId + ':' + #sku"
)
public ProductCacheEntry findBySku(String tenantId, String sku) {
    return loadFromPostgresOrInventory(tenantId, sku);
}
```

Nếu không khai báo `key`, Spring có `SimpleKeyGenerator` với quy tắc cho 0/1/n arguments; đừng suy rằng kết quả mặc định luôn là `tenant:sku`. Trên Redis Cache, object key cuối cùng còn cần được convert thành string thông qua conversion service rồi encode theo key serializer. Thay method signature, key generator hoặc conversion có thể tạo **namespace mới** không tương thích key cũ.

### 7.1. Cách kiểm tra không bị va chạm

- Cùng SKU, **hai tenant khác nhau** → hai keys/values khác nhau.
- Cùng tenant+SKU, hai cache names khác nhau → hai entries khác nhau.
- Cùng method input, gọi hai lần → lần sau cache hit không gọi DB/HTTP thêm.
- Thay một tham số thuộc identity của kết quả → không reuse key.
- Nếu cache query phụ thuộc currency, locale, permissions hay feature flags, key phải bao gồm dimensions thực sự làm giá trị khác.

**Bẫy:** thay một cách generate key giữa hai phiên bản khi chúng đang chạy song song có thể làm phiên bản cũ và mới không thấy cache của nhau. Đây thường là cache miss chấp nhận được nếu đã dự tính; nguy hiểm hơn là dùng **cùng key nhưng data semantics khác**, khiến app đọc dữ liệu sai mà không crash.

## 8. Prefix theo môi trường: scope của Spring Cache và scope của RedisTemplate

Spring Boot có properties cho Redis connection (ví dụ `spring.data.redis.host`, `spring.data.redis.port` ở các phiên bản mới) và Redis Cache (ví dụ `spring.cache.redis.time-to-live`, `spring.cache.redis.key-prefix`, `spring.cache.redis.use-key-prefix` khi được hỗ trợ). Tên property và chính sách mặc định có thể thay đổi theo phiên bản Boot hoặc custom configuration; hãy kiểm tra **effective configuration** của dự án.

Ví dụ cấu hình **minh họa**:

```yaml
spring:
  cache:
    type: redis
    redis:
      time-to-live: 10m
      use-key-prefix: true
      key-prefix: "learning:integration:order:"
```

Đừng giả định property `key-prefix` tự chèn `cacheName` nếu bạn chưa xác minh key cuối cùng theo version/config: khi cung cấp custom prefix, cách Spring Cache ghép thêm cache name phụ thuộc configuration được dùng. Trong thiết kế này, phải kiểm tra kết quả vật lý và cân nhắc đưa cache name vào prefix một cách tường minh.

**Rất quan trọng:** các Redis operations thực hiện bằng `StringRedisTemplate.opsForValue().set("BOOK-001", ...)` **không tự nhận prefix** từ `spring.cache.redis.key-prefix`. Property đó điều chỉnh Redis **CacheManager**, không phải mọi Redis client trong application. Với RedisTemplate trực tiếp, application phải tự dùng một key builder/namespace service hoặc một serializer custom được thiết kế rõ.

### 8.1. Không lấy SPRING_PROFILES_ACTIVE làm tên môi trường duy nhất một cách mù quáng

Một ứng dụng có thể bật nhiều profiles cùng lúc, ví dụ `integration,postgres,feature-x`. Nếu tính Redis key prefix bằng cách ghép raw profile list, thứ tự bật profile khác nhau sẽ tạo keys khác nhau, gây cache miss và khó cleanup.

Nên có một property **môi trường sở hữu cache** ổn định, ví dụ `app.cache.namespace=learning:integration:order`; triển khai code kiểm tra giá trị không rỗng và nằm trong allowlist/format mong đợi. Test và CI có thể bổ sung `run-id` khi thực sự chia sẻ Redis.

### 8.2. Prefix giúp giảm va chạm nhưng không thay bảo mật

Hai tenants/môi trường có prefixes khác nhau trên cùng Redis vẫn có thể đọc/xóa keys của nhau nếu Redis ACL và credentials cho phép. Prefix là cơ chế **định danh và cô lập logic**, không phải một hàng rào security cứng. Những hệ thống có dữ liệu nhạy cảm hoặc yêu cầu tách production nên dùng Redis instances/credentials/network policies riêng theo risk assessment.

## 9. Cấu hình RedisCacheManager: xác định prefix và codecs tại một nơi

Với `@Cacheable`, hãy cấu hình cache prefix và serialization ở `RedisCacheConfiguration`, tránh rải thao tác nối chuỗi cho mỗi method. Ví dụ:

```java
@Configuration(proxyBeanMethods = false)
class ProductRedisCacheConfiguration {

    @Bean
    CacheManager cacheManager(
            RedisConnectionFactory redisConnectionFactory,
            Environment environment) {

        String namespace =
            environment.getRequiredProperty("app.cache.namespace");
        if (namespace.isBlank()) {
            throw new IllegalArgumentException(
                "app.cache.namespace must not be blank"
            );
        }

        String normalized = namespace.endsWith(":")
            ? namespace
            : namespace + ":";

        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .computePrefixWith(
                    cacheName -> normalized + cacheName + ":"
                )
                .serializeKeysWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(new StringRedisSerializer())
                )
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new GenericJackson2JsonRedisSerializer()
                        )
                )
                .entryTtl(Duration.ofMinutes(10))
                .disableCachingNullValues();

        return RedisCacheManager
            .builder(redisConnectionFactory)
            .cacheDefaults(defaults)
            .build();
    }
}
```

Ví dụ này mô tả một cấu hình Spring Data Redis phổ biến: Redis keys được encode bằng UTF-8, values dùng generic JSON, cache names được ghép vào prefix và có TTL 10 phút. API constructors, generic JSON behavior và security của type metadata cần được kiểm tra theo **phiên bản Spring Data Redis/Jackson cụ thể**. Với hệ thống cache chỉ một kiểu DTO, có thể chọn typed JSON serializer hoặc cache-specific configuration thay cho generic JSON.

**Điểm chính:** `computePrefixWith(...)` đã tạo prefix bao gồm `cacheName`. Nếu `namespace = "learning:integration:order"`, một entry trong `productBySku` với key được convert thành `BOOK-001` có key vật lý theo ví dụ:

```text
learning:integration:order:productBySku:BOOK-001
```

Đây là kết quả theo **cấu hình được viết ở trên**, không phải giá trị mặc định của mọi project. Một `KeyGenerator` hoặc `key = "#tenantId + ':' + #sku"` sẽ thay phần key cuối.

### 9.1. Kiểm tra prefix sau khi bật custom manager

Nếu ứng dụng có bean `CacheManager` riêng, properties `spring.cache.redis.key-prefix` có thể **không được áp dụng** lên bean đó nếu code không đọc properties. Đừng chỉ assert `Environment.getProperty("spring.cache.redis.key-prefix")`; hãy gọi `cache.get/put` và quan sát **raw Redis key**.

### 9.2. Một CacheManager hay nhiều CacheManager?

Ứng dụng có thể có `ConcurrentMapCacheManager` cho local test, `RedisCacheManager` cho integration và một cache manager riêng cho hệ thống khác. Nếu có nhiều managers, method có thể cần `cacheManager = "redisCacheManager"` hoặc cấu hình resolver phù hợp. Không viết test `@Cacheable` rồi kết luận “đã kiểm tra Redis” khi bean thực thi là in-memory manager.

Một test tối thiểu phải xác minh:

- Effective `CacheManager` là Redis-backed theo cấu hình test.
- Redis server thật có key đúng namespace và TTL.
- Lần gọi thứ hai không chạy expensive dependency thêm, nếu cache hit là mục tiêu.
- Dùng Redis client khác đọc cùng key chỉ khi codecs/contract được thiết kế tương thích.

## 10. RedisTemplate trực tiếp: dựng key bằng một hàm chung

Với `RedisTemplate` hoặc `StringRedisTemplate`, hãy dùng một key builder thay vì tự ghép chuỗi ở nhiều service.

```java
final class RedisKeyFactory {

    private final String namespace;

    RedisKeyFactory(String namespace) {
        if (namespace == null || !namespace.matches(
                "[a-zA-Z0-9._:-]+")) {
            throw new IllegalArgumentException(
                "Invalid Redis namespace"
            );
        }
        this.namespace = namespace.endsWith(":")
            ? namespace.substring(0, namespace.length() - 1)
            : namespace;
    }

    String productKey(
            String tenantId,
            String sku,
            int schemaVersion) {
        return namespace
            + ":productBySku"
            + ":v" + schemaVersion
            + ":" + encodeComponent(tenantId)
            + ":" + encodeComponent(sku);
    }

    private static String encodeComponent(String part) {
        if (part == null || part.isBlank()) {
            throw new IllegalArgumentException("Empty key component");
        }
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(part.getBytes(StandardCharsets.UTF_8));
    }
}
```

Ví dụ này dùng URL-safe Base64 để các thành phần chứa dấu `:`, dấu cách hoặc Unicode không tạo hai tuple cùng một chuỗi. Đây chỉ là **một lựa chọn canonical encoding**, không bắt buộc mọi ứng dụng dùng Base64. Hệ thống thực phải quy định Unicode normalization, case sensitivity, độ dài key và chính sách key có hash tag Redis Cluster.

### 10.1. Kiểm tra tính đơn ánh của key builder

Một key builder đúng cần bảo đảm hai identity tuples khác nhau không tạo cùng key:

```java
@Test
void differentTenantAndSkuTuplesDoNotCollide() {
    RedisKeyFactory keys =
        new RedisKeyFactory("learning:integration:order");

    String first = keys.productKey("tenant:A", "BOOK-1", 2);
    String second = keys.productKey("tenant", "A:BOOK-1", 2);
    String third = keys.productKey("tenant:A", "BOOK-1", 3);

    assertThat(first).isNotEqualTo(second);
    assertThat(first).isNotEqualTo(third);
}
```

Test này chứng minh **logic key builder**, chưa chứng minh Redis Template sử dụng đúng serializer hoặc hệ thống không thêm prefix lần hai. Cần một integration test kiểm tra raw Redis key sau khi lưu.

### 10.2. Tránh ghép prefix ở cả wrapper và CacheManager

Nếu `@Cacheable(key="#keyFactory.productKey(...)")` đã tạo key có namespace, và `RedisCacheManager` lại có `computePrefixWith`, key vật lý có thể chứa prefix **hai lần**. Trường hợp đó không nhất thiết gây lỗi tức thì nhưng làm cleanup, migration và việc dùng nhiều clients khó đồng bộ.

Chọn **một cấp sở hữu namespace** cho mỗi API:

- Với `@Cacheable`: CacheManager quản lý application/env/cache namespace; SpEL key/KeyGenerator quản lý business identity.
- Với RedisTemplate trực tiếp: key factory tạo toàn bộ physical key; template chỉ serialize nó.
- Với cùng một dữ liệu được truy cập bằng hai APIs: viết compatibility test đọc/ghi chéo nếu chủ động muốn dùng chung, hoặc tách hai namespaces.

## 11. Schema version trong key và schema version trong value

Hai loại version giải quyết hai rủi ro khác nhau:

| Vị trí | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Key namespace `v2` | Không đọc nhầm entry theo cache contract cũ | `...:productBySku:v2:...` |
| Value field `schemaVersion: 2` | Parser có thể tự kiểm tra/migrate payload | JSON có version ở body |
| Application artifact version | Build/commit đang deploy | `order-service 2.7.1` |
| Database schema version | Migration trạng thái database | Flyway migration number |

**Không đặt app build version vào mọi cache key mà không có lý do.** Nếu mỗi deploy tạo namespace mới, cache sẽ cold toàn bộ và tích lũy keys cũ đến TTL; cache stampede có thể tăng khi nhiều phiên bản chạy. Thay namespace chỉ khi **cache representation hoặc semantics thay đổi không tương thích**; những thay đổi code không ảnh hưởng cache không cần rotate key.

### 11.1. Kịch bản migration JSON v1 → v2

Version v1:

```json
{"sku":"BOOK-001","price":150000}
```

Version v2:

```json
{
  "sku":"BOOK-001",
  "currency":"VND",
  "unitPriceMinor":150000,
  "schemaVersion":2
}
```

Nếu vẫn giữ cùng key, code v2 phải **biết đọc và chuyển** v1, hoặc chủ động coi v1 là cache miss và tải lại nguồn chuẩn. Nếu đổi key prefix `v2`, ứng dụng v2 không nhìn thấy v1; ứng dụng v1 và v2 có thể chạy song song an toàn hơn ở tầng cache khi business semantics khác. Cần xử lý cache memory cost và cleanup các entries v1 khi TTL hết.

### 11.2. Ba chiến lược nâng cấp

1. **Read-compatible:** giữ key, mở rộng DTO tương thích (ví dụ thêm optional field với default). Test đọc payload v1 và v2 bằng code mới.
2. **Versioned namespace:** chuyển sang key `v2`; không dùng cache cũ, lazy-fill từ database/Inventory. Test xác minh v1 còn nguyên và v2 có key khác.
3. **Dual-read/one-write có giới hạn:** đọc v2 trước, nếu miss đọc v1 rồi convert và ghi v2. Test cả fallback, metrics và ngày kết thúc migration.

Không dùng `FLUSHALL` làm kế hoạch nâng cấp chung khi Redis instance có nhiều apps/environments. Dùng TTL, targeted scan/delete hoặc instance disposable cho test. Nếu cache chứa price/authorization quan trọng, phải ưu tiên safety trên convenience: payload không tương thích không được diễn giải thành giá `0` hay dữ liệu của tenant khác.

## 12. TTL là một phần của cache contract

TTL quyết định dữ liệu sống được bao lâu và ảnh hưởng cách test đọc stale values. Redis có thể hết hạn key một cách chủ động hoặc lazy, vì vậy khi kiểm tra thời hạn hãy đọc từ Redis với **deadline và sai số phù hợp**, không giả định key sẽ bị xóa đúng từng millisecond.

| Redis TTL result | Ý nghĩa thông thường |
| --- | --- |
| `TTL > 0` | Key có thời gian sống còn lại theo giây |
| `TTL = -1` | Key tồn tại **không có expiration** |
| `TTL = -2` | Key không tồn tại |
| `PTTL > 0` | Thời gian sống còn lại theo millisecond |

### 12.1. Kiểm tra TTL mà không phụ thuộc timing tuyệt đối

```java
@Test
void givenCachedProduct_whenInspectingRedis_thenTtlIsBounded() {
    String key = keys.productKey(
        "tenant-A", "BOOK-001", 2
    );
    template.opsForValue().set(
        key,
        new ProductCacheEntry("BOOK-001", "VND", 150000L, 2),
        Duration.ofMinutes(5)
    );

    Long ttlSeconds = template.getExpire(key, TimeUnit.SECONDS);

    assertThat(ttlSeconds).isNotNull();
    assertThat(ttlSeconds).isGreaterThan(0L);
    assertThat(ttlSeconds).isLessThanOrEqualTo(300L);
}
```

`keys`, `template` là collaborators test đã được khởi tạo trong setup; `ProductCacheEntry` là DTO minh họa. Với một test chạy cực chậm, TTL 5 phút khó hết trước assertion, nhưng không hoàn toàn bất khả thi; các trường hợp deadline gần nên dùng TTL đủ dài hoặc tách test expiration. Không assert chính xác `300` giây vì thời gian đã trôi.

### 12.2. Khi kiểm tra expiration thật

Sử dụng TTL ngắn cho entry test riêng rồi chờ condition có giới hạn:

```java
template.opsForValue().set(
    key, entry, Duration.ofSeconds(2)
);

await()
    .atMost(Duration.ofSeconds(8))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(Boolean.TRUE.equals(template.hasKey(key)))
            .isFalse()
    );
```

`Awaitility` ở đây đợi Redis expiration trên Redis thật. Dùng key test riêng để worker khác không sửa TTL trong lúc assert. Kiểm thử **logic cache invalidation** không nên thay bằng “đợi TTL ngắn hết hạn”: invalidation theo transaction có contract khác với expiration tự nhiên.

### 12.3. TTL của @Cacheable và RedisTemplate có thể khác nhau

`RedisCacheManager` thường có TTL được cấu hình qua cache defaults/per-cache settings. `RedisTemplate.opsForValue().set(key, value)` **không có expiration** nếu bạn không truyền thời hạn hoặc set expire riêng. Đừng cho rằng `spring.cache.redis.time-to-live` tự áp vào mọi `RedisTemplate.set`.

Với dữ liệu giá, policy TTL phải phản ánh yêu cầu nghiệp vụ; cache hit nhanh nhưng trả giá cũ có thể sai. Test cần xác minh expiration/invalidation phù hợp thay vì chỉ đo tốc độ.

## 13. Redis Cluster, keyspace và logical database: tách đúng tầng

Redis hỗ trợ logical databases trong một số topology standalone, thường chọn bằng `SELECT <db>`. Nhưng:

- Redis Cluster thường chỉ hỗ trợ logical database `0`; không dựa vào `SELECT 1` để tách tenant.
- Các logical DB trên cùng instance **không tạo** hàng rào quyền riêng biệt tương đương Redis instance/ACL/network isolation.
- `FLUSHDB` xóa toàn logical DB được chọn; nếu test dùng chung DB với application khác, vẫn gây phá dữ liệu.
- Redis managed offerings/cluster modes có thể có hạn chế và chính sách khác; cần xác minh topology.

Ưu tiên **instance hoặc container riêng cho test**, kết hợp prefix theo run/tenant khi nhiều tests dùng chung instance. Tách bằng database index chỉ có ý nghĩa nếu topology hỗ trợ và đã được thống nhất, không phải chiến lược chung cho mọi Redis deployment.

### 13.1. Cần multi-key atomicity thì sao?

Redis transaction (`MULTI/EXEC`) và Lua scripts có thể thao tác nhiều keys, nhưng trong Cluster các keys liên quan phải tuân quy tắc hash slot. Key prefix môi trường cần giữ đúng hash tag nếu application có multi-key operations đã thiết kế. Test trên standalone Redis không đủ phát hiện `CROSSSLOT` trong Cluster. Hãy có focused integration test với Cluster topology nếu requirement này quan trọng.

### 13.2. Prefix không tạo transaction xuyên PostgreSQL và Redis

Redis và PostgreSQL là hai hệ thống riêng. Một service `@Transactional` trên PostgreSQL **không tự roll back** lệnh `redisTemplate.opsForValue().set(...)` đã thực thi nếu transaction SQL rollback. Mặc dù Redis có transaction riêng, đó không phải một distributed atomic transaction với PostgreSQL. Test cần xử lý cache consistency ở các mốc commit/rollback riêng.

## 14. Testcontainers Redis: dependency thật, port động và context đúng vòng đời

Một integration test về serialization/prefix nên kết nối tới **Redis server thật** để quan sát byte representation, TTL và actual commands. Testcontainers có thể chạy Redis standalone trong Docker:

```java
@Testcontainers
@SpringBootTest
@ActiveProfiles("integration")
class RedisSerializationIT {

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine")
        )
            .withExposedPorts(6379)
            .waitingFor(Wait.forListeningPort());

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.data.redis.host",
            REDIS::getHost
        );
        registry.add(
            "spring.data.redis.port",
            () -> REDIS.getMappedPort(6379)
        );
        registry.add(
            "app.cache.namespace",
            () -> "learning:integration:order:" + RUN_ID
        );
    }

    static final String RUN_ID =
        UUID.randomUUID().toString().replace("-", "");

    @Autowired RedisConnectionFactory connectionFactory;
    @Autowired StringRedisTemplate strings;
}
```

Đây là **khung test hạ tầng**. Nếu `@SpringBootTest` khởi động cả Order app có PostgreSQL/Kafka/Inventory clients, test sẽ cần cấu hình các dependency khác hoặc xây một context test hẹp chỉ chứa Redis-related beans. Đừng kéo tất cả dependencies vào một bài chỉ kiểm tra Redis byte format.

**Phiên bản property:** Spring Boot đời mới thường dùng `spring.data.redis.host/port`; một số đời cũ dùng `spring.redis.*`. Chọn đúng key của dự án và xác minh client kết nối Redis Testcontainer, không phải Redis local/production.

### 14.1. TestContext cache và vòng đời container

Một `static @Container` thường sống theo test class. Spring TestContext có thể cache `ApplicationContext` giữa classes tương tự. Nếu container của class A dừng nhưng context chứa Redis connection factory của A được tái sử dụng, class B có thể gặp connection refused hoặc trỏ vào Redis cũ.

Hai thiết kế phù hợp:

1. **Container singleton đủ lâu** cho những cached contexts thực sự chia sẻ nó, kèm namespace/fixture riêng.
2. **Container và context theo class**, với cache key/config tách bạch hoặc `@DirtiesContext` có chủ đích khi vòng đời không thể chia sẻ.

Không dùng `@DirtiesContext` trên mọi method để chữa mọi test; nó làm tăng thời gian startup và không tự xóa Redis keys.

### 14.2. RUN_ID cố định theo class có ý nghĩa gì?

`RUN_ID` trong ví dụ tạo namespace riêng cho class ở thời điểm class được load. Nếu nhiều test methods dùng cùng context/container, chúng vẫn chia sẻ namespace đó và phải dùng **business keys/tenants riêng theo method** khi có nguy cơ va chạm. Nếu nhiều test classes share context, dynamic property suppliers và static containers có thể gây mismatch; test khác cần cùng prefix hoặc context riêng theo quyết định thiết kế.

### 14.3. Đừng dùng Redis Testcontainer làm chứng cứ cho Cluster

Redis standalone cho bằng chứng về serializers, TTL, Redis commands và key isolation trong một node. Nó **không** chứng minh Redis Cluster slotting, failover, replica lag, ACL policy theo managed service hoặc TLS của production. Nếu những ranh giới đó thuộc mục tiêu, cần suite topology tương ứng.

## 15. Kiểm tra bytes thực qua RedisConnection, không chỉ round-trip một template

Một round-trip `template.set(key, entry)` rồi `template.get(key)` có thể xanh ngay cả khi producer và consumer ở các ứng dụng khác nhau không tương thích: cả hai thao tác cùng dùng một codec sai giống nhau. Muốn kiểm tra **wire representation**, lấy raw key/value bytes:

```java
@Test
void givenProductWritten_whenReadingRawRedis_thenKeyIsUtf8AndValueIsJson() {
    String physicalKey = "learning:integration:order:"
        + "productBySku:v2:tenant-A:BOOK-001";
    ProductCacheEntry product =
        new ProductCacheEntry("BOOK-001", "VND", 150000L, 2);

    productTemplate.opsForValue().set(
        physicalKey, product, Duration.ofMinutes(5)
    );

    byte[] keyBytes = physicalKey.getBytes(StandardCharsets.UTF_8);
    byte[] valueBytes;

    try (RedisConnection connection =
             connectionFactory.getConnection()) {
        valueBytes = connection.stringCommands().get(keyBytes);
    }

    assertThat(valueBytes).isNotNull();
    String rawJson =
        new String(valueBytes, StandardCharsets.UTF_8);

    assertThat(rawJson).contains("\"sku\":\"BOOK-001\"");
    assertThat(rawJson).contains("\"schemaVersion\":2");
}
```

`productTemplate` là bean `RedisTemplate<String, ProductCacheEntry>` đã cấu hình key `StringRedisSerializer` và value `Jackson2JsonRedisSerializer<ProductCacheEntry>`. Đây là khung test; test thực cần inject đúng bean với `@Qualifier` khi nhiều templates cùng type, và xác minh JSON mapper thực ghi fields đúng tên.

**Vì sao dùng `RedisConnection`?** `connection.stringCommands().get(byte[])` đọc raw bytes theo key bytes đã biết, **không deserialize value bằng `RedisTemplate`**. Nếu key trong Redis thực tế bị Java serialization, lệnh raw GET với UTF-8 key sẽ trả `null`, giúp phát hiện mismatch mà template round-trip tự kiểm tra không nhận ra.

### 15.1. Một kiểu key, hai codecs tạo hai physical keys

```java
@Test
void sameJavaKeyHasDifferentBytesUnderDifferentSerializers() {
    String key = "product:BOOK-001";

    byte[] textBytes = new StringRedisSerializer().serialize(key);
    byte[] javaBytes =
        new JdkSerializationRedisSerializer().serialize(key);

    assertThat(textBytes).isNotNull();
    assertThat(javaBytes).isNotNull();
    assertThat(textBytes).isNotEqualTo(javaBytes);
}
```

Đây là **codec comparison**: không cần connect Redis để chứng minh byte encodings khác nhau. Nó giúp giải thích tại sao một `StringRedisTemplate` không tìm thấy entry do template dùng Java serializer ghi. Để chứng minh Redis đang lưu đúng bytes, dùng integration test như mục 15.

### 15.2. Hash fields và binary values

Nếu dùng `opsForHash`, viết một test raw `HGET` với `hashKeySerializer` và `hashValueSerializer` đã được chọn; không chỉ kiểm tra Redis outer key. Với JSON, hãy assert parse data theo schema và semantics quan trọng, không phụ thuộc whitespace/thứ tự fields trừ khi chính chúng thuộc contract.

## 16. Kiểm thử hai môi trường cùng Redis không đọc nhầm nhau

Trong CI, hai test workers có thể cùng truy cập một Redis Testcontainer hoặc một Redis service của test environment. Một test namespace đúng phải chứng minh:

1. Hai môi trường có **cùng business ID** nhưng physical keys khác nhau.
2. Giá trị ghi ở môi trường A không bị GET từ namespace B.
3. Xóa key ở A không làm mất entry B.
4. Cùng một môi trường và cùng business identity cho **cùng key ổn định**.

### 16.1. Ví dụ với StringRedisTemplate và key factory

```java
@Test
void givenSharedRedis_whenWritingTwoNamespaces_thenTheyStayIsolated() {
    String runId = UUID.randomUUID().toString();

    RedisKeyFactory devKeys = new RedisKeyFactory(
        "learning:dev:order:" + runId
    );
    RedisKeyFactory integrationKeys = new RedisKeyFactory(
        "learning:integration:order:" + runId
    );

    String devKey = devKeys.productKey("tenant-A", "BOOK-001", 2);
    String itKey = integrationKeys.productKey(
        "tenant-A", "BOOK-001", 2
    );

    strings.opsForValue().set(
        devKey, "price=100", Duration.ofMinutes(1)
    );
    strings.opsForValue().set(
        itKey, "price=200", Duration.ofMinutes(1)
    );

    assertThat(devKey).isNotEqualTo(itKey);
    assertThat(strings.opsForValue().get(devKey))
        .isEqualTo("price=100");
    assertThat(strings.opsForValue().get(itKey))
        .isEqualTo("price=200");

    strings.delete(devKey);

    assertThat(strings.opsForValue().get(devKey)).isNull();
    assertThat(strings.opsForValue().get(itKey))
        .isEqualTo("price=200");
}
```

`strings` là `StringRedisTemplate` kết nối Redis Testcontainer thật. `runId` giúp test không dùng key cố định, nhưng không thay thế việc test dọn đúng key mình sở hữu. Đoạn code xác minh **isolation logic bằng prefix trên cùng Redis instance**; nó không chứng minh ACL đã chặn app khác đọc mọi key.

### 16.2. Giữ namespace ổn định ở phạm vi cần thiết

Test per-method namespace riêng có thể thích hợp với RedisTemplate key builder. Nhưng đối với `RedisCacheManager`, prefix thường được cấu hình khi Spring context khởi tạo. Không đổi global property namespace giữa các test methods rồi mặc định singleton manager sẽ cập nhật theo. Nếu cần hai cache environments trong cùng test, tạo **hai CacheManager instances với prefixes rõ**, hoặc chạy hai contexts độc lập; đừng dựa vào `System.setProperty` global khi tests chạy song song.

### 16.3. Positive và negative assertions đều cần

Một test chỉ assert `devKey != itKey` có thể xanh dù cả hai đều lưu nhầm dưới key `product::BOOK-001` vì app không thực sự dùng key factory. Phải viết qua **component thật**, đọc raw Redis keys và kiểm tra:

- Key mong đợi có tồn tại.
- Key không mong đợi **không** tồn tại.
- Value đúng namespace có đúng payload.
- Thao tác evict/cleanup chỉ tác động đến prefix thuộc test.

## 17. Test Spring Cache thực tế: hit/miss và physical key

Với một service có `@Cacheable`, behavior phụ thuộc Spring AOP proxy, cache resolver, KeyGenerator và CacheManager:

```java
@Service
class ProductCatalogService {

    private final ProductRepository products;

    ProductCatalogService(ProductRepository products) {
        this.products = products;
    }

    @Cacheable(
        cacheNames = "productBySku",
        key = "#tenantId + ':' + #sku"
    )
    public ProductCacheEntry lookup(
            String tenantId,
            String sku) {
        Product product = products.findForTenant(
            tenantId, sku
        ).orElseThrow();

        return new ProductCacheEntry(
            product.getSku(),
            product.getCurrency(),
            product.getUnitPriceMinor(),
            2
        );
    }
}
```

Lớp DTO/repository là ví dụ domain. Nếu phương thức cache còn phụ thuộc locale, authorization hoặc feature flags, key phải bao gồm các dimensions đó.

### 17.1. Cần kiểm chứng cả nguồn dữ liệu và Redis

```java
@Test
void givenProduct_whenLookingUpTwice_thenSecondCallHitsRedis() {
    String tenant = "tenant-" + UUID.randomUUID();
    String sku = "BOOK-001";
    arrangeCommittedProduct(tenant, sku, 150000L);

    ProductCacheEntry first = catalog.lookup(tenant, sku);
    ProductCacheEntry second = catalog.lookup(tenant, sku);

    assertThat(first).isEqualTo(second);
    assertThat(first.unitPriceMinor()).isEqualTo(150000L);
    assertThat(redisHasExpectedProductKey(tenant, sku)).isTrue();

    // Dùng một test-only probe/counter hoặc repository spy có phạm vi
    // được kiểm soát để chứng minh lookup expensive chỉ chạy một lần.
    assertThat(sourceLookupCountFor(tenant, sku)).isEqualTo(1);
}
```

Các helpers `arrangeCommittedProduct`, `redisHasExpectedProductKey`, `sourceLookupCountFor` là thành phần test fixture minh họa. Test thực phải có Redis thật và, nếu muốn kiểm tra tích hợp DB, có PostgreSQL thật. Một `sourceLookupCountFor` dùng mock repository có thể chứng minh cache interception nhưng **không** chứng minh PostgreSQL query; hãy mô tả đúng scope.

### 17.2. Self-invocation và @Cacheable

`@Cacheable` được thực thi qua Spring caching interception/proxy trong cấu hình thông dụng. Nếu một method trong cùng object tự gọi `this.lookup(...)`, lệnh gọi có thể **không đi qua proxy** nên không cache. Tương tự, gọi trực tiếp `new ProductCatalogService(...)` trong JUnit sẽ không có Spring proxy.

Test tích hợp nên inject `ProductCatalogService` từ Spring context và gọi từ bên ngoài bean. Nếu test chỉ kiểm tra logic thuần, không cần cache proxy; nhưng không đặt tên nó là Redis cache integration test.

### 17.3. Cache manager nào thật sự được dùng?

Một project có thể tự cấu hình `ConcurrentMapCacheManager` trong profile test. Nếu `@Cacheable` hit nhưng Redis không có key, khả năng cao test đang dùng cache in-memory hoặc custom resolver. Hãy assert context bean/config và raw Redis state, không chỉ assert “lần thứ hai nhanh hơn”.

## 18. Cache consistency với PostgreSQL transaction: prefix không chữa được stale data

Redis cache được cập nhật vào thời điểm nào so với database commit? Đây là câu hỏi quan trọng trong integration tests có Redis và PostgreSQL:

```mermaid
sequenceDiagram
    participant API as Order/Product Service
    participant DB as PostgreSQL
    participant R as Redis
    participant READER as Another request
    API->>DB: BEGIN
    API->>DB: UPDATE product price
    API->>R: Evict/update cache ngay lúc TX chưa commit
    READER->>DB: Query giá cũ theo READ COMMITTED
    READER->>R: Put giá cũ vào cache
    API->>DB: COMMIT
    Note over R,DB: Cache có thể stale dù DB đã commit
```

Nếu service ghi DB và xóa Redis trong cùng Java method `@Transactional`, không có nghĩa **hai hệ thống commit atomic**. Một cache put/evict có thể xảy ra trước khi DB transaction commit hoặc sau commit, tùy `CacheManager` có transaction-awareness và nơi annotation được áp dụng.

### 18.1. @CacheEvict sau method chưa chắc sau DB commit

```java
@Transactional
@CacheEvict(
    cacheNames = "productBySku",
    key = "#tenantId + ':' + #sku"
)
public void updatePrice(
        String tenantId,
        String sku,
        long newPriceMinor) {
    products.updatePrice(tenantId, sku, newPriceMinor);
}
```

Với `beforeInvocation=false` (mặc định), cache eviction được lên lịch theo logic cache interceptor **sau khi method chạy thành công**. Nhưng thứ tự interceptors/transaction boundaries và việc Redis cache manager có transaction-awareness hay không quyết định eviction xảy ra trước hay sau **database commit**. Đừng chỉ nhìn annotation để kết luận về thứ tự.

### 18.2. Transaction-aware cache operations

Spring có cơ chế hỗ trợ cache transaction awareness, ví dụ `TransactionAwareCacheManagerProxy` hoặc builder option của `RedisCacheManager` theo phiên bản hỗ trợ, nhằm trì hoãn một số thao tác put/evict/clear tới sau commit khi transaction synchronization đang active. Cấu hình minh họa:

```java
RedisCacheManager manager = RedisCacheManager
    .builder(connectionFactory)
    .cacheDefaults(cacheConfiguration)
    .transactionAware()
    .build();
```

**Không coi đây là distributed transaction.** Nếu PostgreSQL commit thành công rồi Redis network fail lúc eviction, DB vẫn đã commit và cache có thể stale. Một số operation như put-if-absent/reads có semantics khác với deferred puts; kiểm tra chính xác behavior ở phiên bản đang dùng.

### 18.3. Test rollback không làm cache rò dữ liệu mới

Một bài phù hợp:

1. Seed PostgreSQL với price=100 đã commit; populate Redis cache key `v2` với 100.
2. Trong service transaction, update PostgreSQL sang 200 nhưng **cố ý gây rollback trước commit**.
3. Sau khi transaction kết thúc, query PostgreSQL từ reader độc lập: vẫn 100.
4. Đọc Redis thật: không xuất hiện một entry biểu diễn “price=200 đã commit”.
5. Gọi lại service: trả 100, không lộ giá mới chưa commit.

Nếu test dùng một fake cache nhưng không kết nối Redis thật, nó chưa chứng minh cache manager transaction behavior. Nếu test dùng `@CachePut` trước commit và rollback, Redis có thể đã giữ value mới — cần phát hiện và sửa theo contract.

### 18.4. Test commit và invalidation sau commit

Đường thành công cũng cần được kiểm chứng:

- Seed cache price=100, DB price=100.
- Update DB thành 200, commit thành công.
- Chờ eviction/update theo contract và kiểm tra physical key hoặc lần lookup mới.
- Assert Redis không trả 100 mãi sau commit.
- Nếu việc đồng bộ cache là eventually consistent, dùng bounded polling/readiness và ghi rõ stale window cho phép.

Đừng dừng ở việc `@CacheEvict` method đã được gọi; quan sát **Redis key bị xóa/đổi và dữ liệu lấy lại từ PostgreSQL**.

### 18.5. Mất Redis sau DB commit

Transaction-aware eviction diễn ra sau commit có thể vẫn thất bại do Redis outage. Nếu dữ liệu đòi hỏi mạnh hơn TTL eventual expiry, cân nhắc một **durable invalidation intent** qua outbox/event hoặc cơ chế versioned reads, cùng retry/reconciliation. Test cần gây Redis outage **sau** DB commit, kiểm tra DB đúng và cache consistency policy được thực thi sau recovery; không kỳ vọng PostgreSQL tự rollback commit đã hoàn tất.

## 19. Xác minh serialized value giữa hai versions/clients

Hai ứng dụng có thể đọc/ghi cùng cache key khi cùng quy ước, nhưng cần một compatibility test có **producer codec thực của version A** và **consumer codec thực của version B**.

Ví dụ test dữ liệu JSON cũ:

```java
@Test
void givenV1Json_whenReadingWithV2Adapter_thenMigratesOrMissesSafely()
        throws Exception {
    String key = keyFactory.productKey("tenant-A", "BOOK-001", 1);
    String oldPayload = """
        {"sku":"BOOK-001","price":150000}
        """;

    // Ghi raw payload v1 vào Redis test riêng.
    strings.opsForValue().set(
        key, oldPayload, Duration.ofMinutes(2)
    );

    Optional<ProductCacheEntry> result =
        productCacheReader.readLegacyV1(key);

    assertThat(result).isPresent();
    assertThat(result.orElseThrow().unitPriceMinor())
        .isEqualTo(150000L);
    assertThat(result.orElseThrow().currency())
        .isEqualTo("VND");
}
```

`productCacheReader.readLegacyV1` là migration adapter minh họa: phải explicit map trường `price` cũ sang `unitPriceMinor` mới và xác định currency default theo contract thật. Nếu không thể biết currency hoặc units cũ, **đừng tự đoán**; thay cách này bằng cache miss và load từ nguồn authoritative.

### 19.1. Golden fixtures có giá trị khi chúng là bytes thật

Một JSON sample được copy từ DTO mới rồi gọi là `legacy-v1.json` có thể không phản ánh producer cũ. Golden fixture đáng tin nên được lấy từ serializer/protocol **của phiên bản cũ** hoặc được kiểm chứng với hợp đồng đã công bố. Ghi nguồn/version codec, charset, type hints, fields và expected semantics.

### 19.2. Cần kiểm chứng cả hướng write mới

Compatibility test không nên chỉ đọc v1. Hãy:

- Ghi entry bằng v2 codec và kiểm tra raw bytes/schema version.
- Thử đọc bằng consumer phiên bản cũ nếu hai versions cùng chạy và được kỳ vọng tương thích.
- Nếu không tương thích, bảo đảm **key namespace tách biệt**.
- Kiểm tra TTL cũ/nới rộng không làm cache chứa dữ liệu sai quá lâu trong giai đoạn rollback.

Không xem `GenericJackson2JsonRedisSerializer` là một hợp đồng đa ngôn ngữ ổn định nếu payload chứa tên Java class. Nếu phải chia sẻ với Node/Go, định nghĩa DTO JSON schema hoặc protobuf cụ thể và test cross-language ở đúng boundary.

## 20. Redis outage, dữ liệu corrupt và fallback: những case dễ bị bỏ sót

Một cache được xem là **optimization** thì ứng dụng phải quyết định rõ khi Redis lỗi: fallback sang nguồn authoritative, trả HTTP lỗi, hoặc hạn chế tính năng. Không có một policy áp dụng cho mọi cache; cache authorization, session, distributed lock hoặc rate limiting có thể là **thành phần correctness/security**, không được âm thầm bỏ qua Redis error.

| Lỗi | Nguyên nhân | Assertion cần có |
| --- | --- | --- |
| Redis connection refused | Container/server dừng hoặc URL sai | Client phân loại lỗi, HTTP business fallback theo policy |
| Redis read timeout | Server chậm/network fault | Deadline có giới hạn, không treo thread CI |
| Key không tồn tại | TTL hết/namespace khác/cache miss | Tải nguồn chuẩn rồi populate lại nếu policy cho phép |
| Value không deserialize được | Schema/version/type hint sai | Evict/quarantine đúng key hoặc fail theo policy; không dùng payload sai |
| Key encode sai | Mismatch String/JDK key serializer | Debug raw bytes, không coi là “DB không có dữ liệu” |
| Redis `OOM command not allowed` | Memory/maxmemory policy | App không ghi giá sai; error/metric theo policy |
| `WRONGTYPE` | Cùng key được dùng cho string/hash/list | Báo lỗi format/collision, không tự ép kiểu |
| Redis ACL `NOPERM` | User không có quyền thực hiện lệnh | Không tắt auth để sửa CI; kiểm tra quyền đúng scope |
| Cache value stale | Invalidation/TTL/retry race | Quan sát authoritative state và key sau commit |

### 20.1. Một fallback sai nguy hiểm hơn lỗi rõ

Ví dụ phản mẫu:

```java
try {
    return productRedisTemplate.opsForValue().get(key);
} catch (RuntimeException error) {
    return ProductCacheEntry.freeProduct(sku);
}
```

Nếu Redis lỗi, tự trả giá `0` có thể tạo đơn hàng sai mà bài test HTTP vẫn trả 202. Với cache sản phẩm, fallback an toàn hơn thường là tải từ PostgreSQL/Inventory authoritative theo policy hoặc trả lỗi có thể retry khi nguồn chuẩn cũng không có. Những dữ liệu dùng kiểm tra quyền, idempotency hoặc hạn mức cần fail-closed/fail-safe đúng threat model; không “cache miss mọi lỗi” một cách mặc định.

### 20.2. Deserialization failure khác cache miss

Một `GET` trả `null` khi key không tồn tại khác với `GET` trả bytes nhưng codec ném `SerializationException`. Test phải tái hiện cả hai:

1. Key thiếu: application có thể load từ DB và cache lại.
2. Key có JSON v1 không tương thích: fallback/migrate theo policy, metric `cache_deserialize_error` tăng.
3. Key có bytes không hợp lệ: không được parse thành object default chứa dữ liệu rỗng/sai.
4. Nếu policy xóa corrupt key, chỉ xóa đúng key đó; Redis prefix khác không bị ảnh hưởng.

Với dữ liệu dễ tái tạo, xóa corrupt entry rồi load nguồn chuẩn có thể phù hợp. Với Redis chứa dữ liệu không thể tái tạo hoặc stateful tokens, chiến lược phải khác; đừng đem policy của product cache áp cho distributed locks.

### 20.3. Fault injection ở đúng tầng

Để test Redis outage thật, có thể dừng Redis Testcontainer test-specific hoặc dùng fault proxy như Toxiproxy giữa app và Redis. Khi đang dùng shared container cho nhiều tests, **không dừng Redis chung** làm các bài khác fail ngẫu nhiên. Một stub client ném `RedisConnectionFailureException` là unit/adapter test, không chứng minh reconnect/timeout của Redis driver trên socket thật.

## 21. Key collisions gây lỗi xuyên environment và type

Redis là key-value store; nếu nhiều thành phần viết cùng physical key nhưng dùng **Redis data types khác nhau**, rủi ro không chỉ là trả value sai mà còn `WRONGTYPE`.

Ví dụ:

```text
productBySku:BOOK-001       -> String JSON
productBySku:BOOK-001       -> Hash fields (hget sku, price)
```

Code cũ dùng `GET`, code mới dùng `HGETALL` mà không đổi key prefix/schema version; Redis phản hồi type error. Tương tự, service A có key `session:123`, service B vô tình reuse key cho rate limiter counter.

### 21.1. Kiểm chứng Redis type bằng lệnh thật

```java
@Test
void givenProductJson_whenInspectingType_thenKeyIsString() {
    String key = keys.productKey(
        "tenant-A", "BOOK-001", 2
    );
    strings.opsForValue().set(
        key, "{\"sku\":\"BOOK-001\"}", Duration.ofMinutes(2)
    );

    DataType type = strings.type(key);
    assertThat(type).isEqualTo(DataType.STRING);
}
```

`keys` và `strings` là các test collaborators nối Redis thật. Kết quả `DataType.STRING` chứng minh Redis value đang dùng kiểu string, nhưng không chứng minh JSON schema đúng; phải kiểm tra parse/content riêng.

### 21.2. Counter, lock và session cần namespace khác

Các keys có semantics khác nhau nên có phân loại rõ:

```text
learning:integration:order:productCache:v2:...
learning:integration:order:rateLimit:v1:...
learning:integration:order:session:v1:...
learning:integration:order:lock:v1:...
learning:integration:order:idempotency:v1:...
```

Không copy `CacheManager` TTL 10 phút áp cho distributed lock hoặc idempotency records một cách máy móc. Distributed lock cần atomic acquisition/renewal/release và fencing/lease safety tùy mô hình; cache prefix test chỉ kiểm chứng tên key không chứng minh lock algorithm đúng.

### 21.3. Đổi serializer và kiểu Redis phải có kế hoạch

Khi chuyển từ Java serialization string sang JSON hoặc từ Redis String sang Hash, đổi namespace/schema version (hoặc cơ chế migration kiểm soát) để không đọc nhầm bytes cũ. Trong rolling deployment, hai phiên bản app có thể cùng chạy; nếu chúng cùng sửa key theo hai formats, lỗi sẽ xuất hiện chỉ dưới tải thật. Viết compatibility/concurrency test với hai codecs và two-client writes để phát hiện “last writer wins” sai kiểu.

## 22. Dọn dữ liệu test: ưu tiên ownership, không FLUSHALL

Redis Testcontainer disposable cho từng test suite có thể bị hủy sau khi chạy; nhưng khi nhiều tests dùng chung container hoặc môi trường CI dùng Redis service chung, thao tác `FLUSHALL` và `FLUSHDB` là **nguy hiểm** vì xóa ngoài phạm vi bài test.

Thứ tự ưu tiên:

1. Tạo Redis instance/container riêng cho suite cần destructive tests.
2. Dùng prefix unique theo run/class và **ghi nhận danh sách exact keys** mà test tạo.
3. Xóa đúng exact keys trong teardown khi cần, sau khi background publishers/workers đã quiescent.
4. Chỉ dùng `SCAN` với namespace unique khi không thể track exact keys; kiểm tra pattern không đụng namespace khác.
5. Dùng TTL có giới hạn như cơ chế an toàn phụ trợ, không thay cleanup khi state có thể ảnh hưởng test kế tiếp.

### 22.1. Xóa theo exact keys

```java
@AfterEach
void deleteOwnedRedisKeys() {
    if (!ownedKeys.isEmpty()) {
        strings.delete(new ArrayList<>(ownedKeys));
        ownedKeys.clear();
    }
}
```

`ownedKeys` là một `Set<String>` theo test instance, được bổ sung mỗi khi fixture tạo key. Nếu test tạo keys qua `@Cacheable`, việc track **physical Redis key** có thể cần helper hoặc thông qua namespace test riêng; không giả định input key = physical cache key.

### 22.2. SCAN tốt hơn KEYS khi cần liệt kê, nhưng không tự an toàn

Redis `KEYS prefix*` có thể block server khi keyspace lớn; `SCAN` duyệt incremental và thường phù hợp hơn cho việc liệt kê/cleanup có kiểm soát:

```java
ScanOptions options = ScanOptions.scanOptions()
    .match("learning:integration:order:" + runId + ":*")
    .count(500)
    .build();

try (Cursor<String> cursor = strings.scan(options)) {
    while (cursor.hasNext()) {
        String key = cursor.next();
        if (key.startsWith(
                "learning:integration:order:" + runId + ":")) {
            strings.delete(key);
        }
    }
}
```

Đây là **khung minh họa** cho phiên bản Spring Data Redis có `RedisTemplate.scan(ScanOptions)`; kiểm tra overload/driver thực tế của dự án. `SCAN` không bảo đảm snapshot cố định khi keys được thêm/xóa đồng thời; có thể trả lặp key hoặc bỏ qua keys đang biến động. Trong Redis Cluster, scanning thường có phạm vi từng node và Redis client có thể cần chiến lược cluster-aware. Không dùng `SCAN` cleanup để cố đạt exactly-once trong khi worker vẫn đang ghi namespace đó.

### 22.3. Đảm bảo test không xóa nhầm dev/prod

Trước bất kỳ cleanup theo pattern, kiểm tra prefix không rỗng, không bằng `*`, có run ID hợp lệ và nằm trong namespace `integration`. Lý tưởng nhất, CI dùng Redis credentials/instance riêng không thể truy cập production. Một assert trong test về namespace **không thay thế** security/network boundary.

## 23. Các tình huống đặc biệt khi chạy CI song song

Một test chạy độc lập trên laptop có thể xanh; cả suite chạy cùng lúc lại đỏ vì global state:

| Shared state | Triệu chứng | Giải pháp |
| --- | --- | --- |
| Redis key cùng tên | Giá v1/v2/tenant trả lẫn | Prefix env/run/tenant và schema version |
| Spring CacheManager singleton | Test B vẫn dùng prefix A | Context config ổn định hoặc context riêng |
| Redis container lifecycle | Connection refused ở class thứ hai | Đồng bộ context cache và container lifetime |
| Redis cleanup `FLUSHDB` | Test A xóa cache của B | Xóa exact keys, disposable instance |
| External worker ghi cache sau teardown | Key xuất hiện trở lại | Chờ quiescent hoặc cô lập scheduler |
| Cache stampede sau cold start | Nhiều request cùng gọi PostgreSQL/Inventory | Load/coalescing policy, test concurrency riêng |
| TTL quá ngắn dưới CI load | Cache hit test thỉnh thoảng miss | TTL đủ dài cho hit test, expiration test riêng |
| Environment property global bị đổi | Prefix thay đổi theo thứ tự test | Không `System.setProperty` giữa parallel tests |
| Codec version của hai services | Deserialization lỗi chỉ khi rolling deploy | Cross-version compatibility suite, versioned keys |
| Read replica/DB transaction | Cache ghi value chưa commit | After-commit consistency test và reader độc lập |

### 23.1. Context cache và dynamic prefix

Spring TestContext cache keys có thể dựa trên configuration, profiles, properties và context customizers. Nếu hai classes chia sẻ cached context nhưng mong namespace khác nhau nhờ static run IDs, có nguy cơ bean `RedisCacheManager` vẫn giữ namespace của class đầu. Test nên assert **effective physical prefix**, không chỉ class-local `RUN_ID`.

Khi cần per-class unique prefix, có thể chọn test config khác nhau một cách rõ hoặc sử dụng context lifecycle tách biệt. Không tăng số context không cần thiết khi một namespace dùng chung theo suite cùng các business IDs riêng đã đủ cô lập.

### 23.2. Cache stampede không phải lỗi serialization nhưng ảnh hưởng kiểm thử

Nếu 100 requests miss cùng một key, chúng có thể đồng thời gọi Inventory/DB dù key builder đúng. `@Cacheable(sync = true)` có semantics phụ thuộc CacheManager/provider và phạm vi concurrent callers; không tự chứng minh distributed single-flight giữa nhiều instances. Nếu đây là rủi ro quan trọng, test nhiều app instances hoặc concurrency qua Redis thật, quan sát số source calls và latency, thay vì chỉ chạy hai lời gọi tuần tự.

### 23.3. Không đo correctness bằng cache hit rate duy nhất

Một cache hit rate rất cao vẫn có thể là **stale data** hoặc cross-tenant leakage. Metrics nên tách `hit`, `miss`, `deserialize_error`, `fallback`, `eviction`, `redis_timeout` và namespace/schema version khi có ích. Tránh đưa tenant ID raw vào metric labels nếu làm tăng cardinality hoặc lộ dữ liệu.

## 24. Quan sát và chẩn đoán lỗi Redis cache integration

Một chuỗi chẩn đoán hữu ích:

```mermaid
flowchart TD
    A["Cache test fail hoặc trả sai value"] --> B{"Kết nối Redis server thật thành công?"}
    B -->|Không| C["Host/port, Testcontainers, ACL, TLS, context lifecycle"]
    B -->|Có| D{"Raw physical key có tồn tại?"}
    D -->|Không| E["Prefix, key serializer, cache name, SpEL, TTL"]
    D -->|Có| F{"Redis type và raw bytes đúng?"}
    F -->|Không| G["String/JDK/Hash serializer mismatch hoặc key collision"]
    F -->|Có| H{"Deserialize + business semantics đúng?"}
    H -->|Không| I["JSON schema/version, type hints, currency, tenant"]
    H -->|Có| J{"Cache state nhất quán sau DB commit?"}
    J -->|Không| K["Transaction timing, invalidation, worker race"]
    J -->|Có| L["PASS theo hợp đồng đang kiểm chứng"]
```

### Lỗi A: Redis CLI GET trả nil nhưng RedisTemplate GET có value

Khả năng key serializer của template dùng JDK/binary format hoặc có prefix/cache name mà CLI chưa nhập đúng. So sánh bytes raw của `keySerializer.serialize(key)` với raw Redis key; không mặc định CLI `GET product:BOOK-001` là cùng key.

### Lỗi B: CacheManager trả data nhưng Redis không có physical key mong đợi

Kiểm tra app đang dùng `ConcurrentMapCacheManager` thay vì Redis, bean `CacheManager` nào được inject, `@Cacheable` có bị self-invocation không, key generator/prefix custom và Redis logical DB đang chọn. Không thay toàn bộ Spring app config chỉ để tìm một key chưa rõ.

### Lỗi C: Java deserialize fail sau deploy

Xem codec versions, old bytes, Java class rename/`serialVersionUID`, generic type hints, Jackson modules/date format và unknown properties. Tạo regression fixture bằng bytes của phiên bản cũ; chọn migrate/evict/version namespace theo policy. Không âm thầm `catch(Exception) { return empty product; }`.

### Lỗi D: Test của hai tenant trả cùng giá

Kiểm tra key identity có tenant hay không, cache name có tenant-scoped data nhưng key chỉ SKU không, request context có truyền tenant vào SpEL đúng không. Assert physical keys khác nhau, source data khác nhau và GET hai lần trả đúng từng tenant.

### Lỗi E: Update PostgreSQL rồi cache vẫn giữ giá cũ

Kiểm tra `@CacheEvict` có được proxy intercept không, key của eviction có **giống chính xác** key đã cache không, eviction xảy ra trước/sau commit, Redis lỗi khi delete hay update, có concurrent reader tái populate stale value hay không. Dùng committed DB reader và raw Redis key/TTL để khoanh vùng.

### Lỗi F: Key sống mãi dù cấu hình TTL 10 phút

Có thể code dùng `RedisTemplate.set(key,value)` không truyền TTL, cache manager custom không dùng Boot property, hoặc key đang bị ghi lại và reset TTL liên tục. Dùng Redis `TTL/PTTL` thật để xem `-1`/remaining life và kiểm tra write path đang sử dụng.

### Lỗi G: Test thứ hai báo Redis connection refused

Spring context có thể giữ connection factory tới Testcontainer đã dừng, hoặc mapped port bị hardcode. Đồng bộ context/container lifecycle và sử dụng dynamic host/port; không chỉ tăng timeout.

### Lỗi H: Redis Cache clear xóa keys của môi trường khác

Kiểm tra cách `CacheManager.clear` xác định prefix và deletion strategy. Nếu disable key prefix hoặc nhiều caches dùng chung physical namespace, clear có thể có phạm vi rộng hơn dự kiến. Đừng dùng shared Redis để chạy destructive clear test mà chưa có namespace/ownership kiểm chứng.

## 25. Ma trận kiểm thử serialization, prefix và consistency

Để suite không bỏ sót những rủi ro quan trọng, nhóm các scenarios theo **bằng chứng cần lấy**:

| Mã | Given | When | Then cần chứng minh |
| --- | --- | --- | --- |
| `REDIS01` | Key Java string | Encode bằng `StringRedisSerializer` | Bytes là UTF-8 theo contract |
| `REDIS02` | Cùng key Java string | Encode bằng JDK serializer | Bytes khác text codec, đọc chéo không vô tình thành công |
| `REDIS03` | DTO v2 hợp lệ | `RedisTemplate` ghi Redis thật | Raw bytes là JSON đúng fields/units/schemaVersion |
| `REDIS04` | Redis raw JSON hợp lệ | Typed template đọc | DTO fields đúng, không chỉ `toString` |
| `REDIS05` | Value JSON v1 | Reader v2 đọc | Migrate/evict theo policy, không đọc sai tiền |
| `REDIS06` | Payload invalid bytes | Reader deserialize | Báo lỗi hoặc reload an toàn, không tạo fake success |
| `REDIS07` | Hai tenants cùng SKU | Cache lookup từng tenant | Hai physical keys và values khác |
| `REDIS08` | Dev và integration chung Redis | Cả hai ghi cùng business ID | Tách namespaces, không overwrite |
| `REDIS09` | Một Redis CacheManager với hai cache names | Ghi cùng input key | Cache names có namespace riêng |
| `REDIS10` | CacheManager custom prefix | `@Cacheable` ghi | Raw key khớp prefix đúng; không double prefix |
| `REDIS11` | RedisTemplate manual write | Dùng `keyFactory` | Đúng key dù `spring.cache.redis.key-prefix` không tác động |
| `REDIS12` | `@Cacheable` cùng args | Gọi method hai lần | Một lần đọc source, lần sau Redis hit |
| `REDIS13` | Method tự gọi cached method | Gọi qua self-invocation | Test phát hiện bypass proxy nếu đó là bug |
| `REDIS14` | Entry TTL 5 phút | `TTL` sau ghi | TTL dương, không vĩnh viễn |
| `REDIS15` | Entry TTL 2 giây | Chờ hết hạn | Redis key eventually missing |
| `REDIS16` | String key được dùng làm hash key | Gọi `HGET` | WRONGTYPE được phát hiện/không bị nuốt |
| `REDIS17` | DB update rollback | Cache được thao tác trong workflow | Không để value chưa commit trong cache |
| `REDIS18` | DB update commit | Cache invalidation | Lần lookup mới không trả value cũ ngoài stale window |
| `REDIS19` | Redis lỗi sau DB commit | Eviction/fallback | DB state đúng, recovery theo policy |
| `REDIS20` | Redis connection refused | Service tìm sản phẩm | Fail/fallback theo contract, không trả price=0 |
| `REDIS21` | Hai CI workers | Ghi/xóa keys riêng | Một worker không phá dữ liệu worker khác |
| `REDIS22` | Context cache + static container | Chạy nhiều test classes | Connection factory trỏ container còn sống |
| `REDIS23` | Rolling v1/v2 deployment | Hai codecs đọc/ghi Redis | Không phá compatibility hoặc namespaces tách biệt |
| `REDIS24` | Cluster multi-key operation | Chạy trên Redis Cluster test | Keys nằm đúng hash slot hoặc xử lý CROSSSLOT |
| `REDIS25` | Cần xóa dữ liệu test | Cleanup theo run ID | Không xóa key không thuộc test |

Một số ca có thể là **unit tests thuần** (ví dụ so sánh codecs), số khác phải chạy với **Redis Testcontainer thật**, và một số cần **PostgreSQL + Redis + HTTP**. Đừng khởi động toàn bộ hạ tầng cho từng assertion nếu bài test không cần.

## 26. Quy trình thực hành xây một bộ Redis integration test

### Bước 1 — Định nghĩa cache contract

Viết rõ:

```text
Cache owner       = order-service
Environment       = integration
Cache name        = productBySku
Identity          = (tenantId, sku)
Key codec         = UTF-8 String
Value codec       = JSON ProductCacheEntry v2
Value fields      = sku, currency, unitPriceMinor, schemaVersion
TTL               = 10 minutes
On malformed data = evict exactly that key, reload from source
On Redis outage   = use authoritative source or error per policy
On DB update      = evict/update cache after successful commit
Test isolation    = disposable Redis + run ID + business ID
```

Không nhất thiết chọn chính những values trên cho dự án thật. Quan trọng là team có **một bảng quy tắc hữu hình** thay vì mỗi developer tự suy ra từ annotations.

### Bước 2 — Thiết kế hai lớp khóa

- **Logical key**: tuple `(tenantId, sku)` có canonicalization rõ.
- **Physical key**: namespace application/env/cache/version cộng identity đã encode.

Nếu dùng `@Cacheable`, để CacheManager làm namespace và `KeyGenerator`/SpEL quản lý identity. Nếu dùng RedisTemplate, chọn key factory quản lý physical key đầy đủ.

### Bước 3 — Cố định codec và config theo version

Chọn serializer với strategy cho DTO evolution, Jackson modules, null values, enum/Instant formatting, TTL và error policy. Đặt config ở một nơi. Với `StringRedisTemplate`, nhớ values là text; với custom `RedisTemplate`, set cả hash serializers khi dùng hash operations.

### Bước 4 — Khởi động Redis thật bằng Testcontainers

Sử dụng Redis image version được pin, dynamic host/port, Spring TestContext context phù hợp. Không dùng Redis service local developer. Nếu test cần DB transaction/invalidation, kết nối PostgreSQL Testcontainer thực và tạo fixture đã commit.

### Bước 5 — Kiểm tra byte-level và semantic-level

Một test nên:

1. Ghi entry qua code application.
2. Assert physical key bằng UTF-8 bytes hoặc scan namespace.
3. Đọc raw Redis value bytes, parse schema và assert field semantics.
4. Đọc lại qua consumer codec/template riêng nếu có sharing.
5. Assert TTL/type và cleanup đúng key.

**Round-trip cùng một template chưa đủ** nếu hệ thống có hai clients/codecs hoặc rolling versions.

### Bước 6 — Kiểm tra cô lập và transaction

Dùng hai environments/tenants với cùng business ID để cố ý thử collision. Seed DB và cache, rollback một update rồi xác minh không có dữ liệu chưa commit trong Redis; commit update và xác minh invalidation/reload theo policy.

### Bước 7 — Kiểm tra lỗi và chạy lặp trên CI

Gây value corruption, Redis outage hoặc timeout ở test resource riêng. Chạy các test nhiều lần/đổi thứ tự, quan sát context reuse và cleanup. Khi fail, lưu prefix, cache name, codec identity, raw key bytes (đã kiểm tra không chứa secrets), Redis type/TTL và correlation ID. Không log value chứa PII hoặc bearer token.

## 27. Bài tập áp dụng

### Bài tập A — Phát hiện key serializer mismatch

Tạo `RedisTemplate<String, String>` dùng `JdkSerializationRedisSerializer` cho key, một `StringRedisTemplate` và một Redis Testcontainer:

1. Ghi value bằng Java template với key `"product:BOOK-001"`.
2. Đọc bằng StringRedisTemplate với cùng key logic, ghi nhận miss.
3. So sánh serialized key bytes của hai templates.
4. Đổi key serializer của Java template sang String và chạy lại.
5. Giải thích tại sao test `JavaTemplate.set/get` ban đầu vẫn xanh.

**Kết quả mong đợi:** thấy khác biệt giữa **logical key equality** và **physical Redis bytes equality**.

### Bài tập B — Hai tenants, hai môi trường

Thiết kế key có `(environment, tenantId, sku)` và cùng Redis container:

- Dev, tenant A, SKU X → giá 100.
- Integration, tenant A, SKU X → giá 200.
- Integration, tenant B, SKU X → giá 300.

Kiểm tra ba physical keys khác nhau, đọc đúng value, xóa namespace integration tenant A mà các keys khác còn nguyên. Nếu application thực dùng `@Cacheable`, cần gửi request qua bean proxy thật để kiểm tra KeyGenerator và CacheManager, không chỉ tự ghép string.

### Bài tập C — Versioned DTO compatibility

Cho JSON v1:

```json
{"sku":"BOOK-001","price":150000}
```

Và JSON v2:

```json
{"sku":"BOOK-001","currency":"VND","unitPriceMinor":150000,"schemaVersion":2}
```

Xây hai tests:

1. Reader v2 đọc value v1 bằng migration được kiểm soát, hoặc coi là miss theo policy.
2. Writer v2 ghi value theo schema đúng và key namespace `v2`.

Thử đổi đơn vị giá từ VND minor units sang số decimal/string mà không đổi field/schema, mô tả nguy cơ type-compatible nhưng **semantic-breaking**.

### Bài tập D — TTL và invalidation

Dùng cache sản phẩm TTL 5 phút:

1. Ghi entry qua CacheManager, đo TTL > 0.
2. Dùng một entry khác TTL 2 giây để test expiration bằng polling.
3. Update giá trong PostgreSQL rồi rollback: cache không được chứa giá mới chưa commit.
4. Update giá rồi commit: cache cũ phải bị evict hoặc refresh theo policy.
5. Gây Redis lỗi ngay khi eviction: mô tả chiến lược recovery và xem liệu TTL có bảo đảm an toàn nghiệp vụ hay không.

### Bài tập E — TestContainers, context cache và CI parallel

Chạy hai test classes trên cùng Redis container nhưng khác namespaces. Một class làm việc với `productBySku`, class kia làm với `priceBySku`. Thử tạo lỗi bằng global `FLUSHDB`, sau đó sửa về exact-key cleanup. Kiểm tra lifecycle Spring context/cache, mapped ports và resource teardown đúng scope.

### Bài tập F — Redis Cluster và key hashing

Thiết kế hai keys cần thực thi multi-key script cùng hash slot. Đề xuất hash tag theo aggregate ID; giải thích vì sao không nên cố định mọi keys của một environment vào cùng hash slot. Với test Cluster, assert lệnh hợp lệ khi keys cùng slot và phản hồi `CROSSSLOT` khi key selection sai. Nêu giới hạn khi chỉ test trên Redis standalone.

### Câu hỏi tự kiểm tra

1. Vì sao hai Java strings giống nhau có thể trỏ đến hai Redis physical keys khác nhau?
2. `StringRedisTemplate` và `RedisTemplate<String,Object>` mặc định có cùng codec không?
3. Property `spring.cache.redis.key-prefix` có tự áp vào `RedisTemplate.opsForValue().set` không?
4. Vì sao `@Cacheable` cần xét cả cache name, KeyGenerator/SpEL và CacheManager prefix?
5. Tại sao một round-trip `template.set/get` chưa chứng minh cross-client compatibility?
6. Khi đổi Java package name, JDK serialization hoặc generic JSON type hints có thể gặp lỗi gì?
7. Khi nào nên đổi schema version của key, khi nào chỉ cần TTL?
8. Prefix theo tenant có phải một hàng rào bảo mật thay Redis ACL không?
9. Vì sao Redis Cluster không thích hợp với chiến lược `SELECT dbIndex` để tách test?
10. Điều gì xảy ra nếu Redis cache evict trước PostgreSQL commit nhưng một reader khác populate lại stale value?
11. `TransactionAwareCacheManagerProxy` có tạo transaction atomic giữa Redis và PostgreSQL không?
12. Vì sao `FLUSHDB` trong `@AfterEach` khiến CI parallel flaky?
13. TTL `-1` và `-2` biểu thị hai trạng thái khác nhau thế nào?
14. Nếu Redis không deserialize được v1 JSON, nên coi đó là cache miss, báo lỗi hay làm migration?
15. Tại sao Redis Testcontainer standalone không chứng minh Redis Cluster behavior?

## 28. Checklist trước khi merge bộ cache integration tests

- [ ] Đã nêu rõ logical key, physical key, key serializer và value serializer.
- [ ] Các Redis APIs đang dùng (RedisTemplate/StringRedisTemplate/CacheManager) có cấu hình codec rõ ràng.
- [ ] Spring Cache prefix có owner rõ; không ghép namespace hai lần ngoài dự kiến.
- [ ] Key identity bao gồm tenant/currency/locale/version hay dimensions khác khi ảnh hưởng value.
- [ ] Key builder có canonicalization/escaping và không lộ PII/token trong raw key.
- [ ] Prefix theo application/environment/run ID ổn định trong phạm vi mong đợi và tách các environments.
- [ ] Prefix chỉ là isolation logic; Redis ACL/instance/network bảo vệ dữ liệu nhạy cảm.
- [ ] Cache value DTO có schema/format xác định, Jackson modules/type metadata được quản lý.
- [ ] Không deserialize JDK object hoặc polymorphic types tùy ý từ bytes không tin cậy.
- [ ] Có test đọc legacy cache payload, hoặc đã chọn version namespace/cache miss rõ.
- [ ] Test kiểm tra **raw physical key/value bytes** chứ không chỉ round-trip cùng một template.
- [ ] Hash serializers được kiểm tra nếu ứng dụng dùng Redis Hash operations.
- [ ] TTL kiểm tra qua Redis thật; không giả định RedisTemplate tự nhận CacheManager TTL.
- [ ] Test dùng Redis Testcontainers với image và host/port động, không dựa vào Redis local.
- [ ] Spring context cache và container lifecycle tương thích, connection factory không giữ port đã stop.
- [ ] Test cache hit kiểm chứng source không được gọi lại và Redis key thật tồn tại.
- [ ] Test multi-tenant/multi-env có negative assertions cho keys không mong đợi.
- [ ] Redis Cluster/multi-key commands được test trên topology đúng khi thuộc scope.
- [ ] PostgreSQL commit/rollback và cache invalidation được kiểm tra đúng transaction boundary.
- [ ] Redis outage/corrupt value fallback không trả dữ liệu giá/authorization sai.
- [ ] Test teardown xóa exact keys/prefix sở hữu, không dùng global `FLUSHALL/FLUSHDB` trên shared Redis.
- [ ] CI parallel và background workers không sửa hoặc xóa dữ liệu của test khác.
- [ ] Khi fail có logs/metrics về namespace, codec, Redis type/TTL và correlation ID đã sanitize.
- [ ] Tên test phản ánh đúng phạm vi: codec unit test, Redis integration, DB+Redis consistency hay Cluster resilience.

## 29. Tổng kết

**Serialization key, value và prefix theo môi trường** là một phần của hợp đồng tích hợp với Redis, không chỉ là chi tiết kỹ thuật của cache. Key trong Java phải được chuyển thành **physical bytes** theo serializer và quy tắc namespace nhất quán; value cần codec, schema version, cách xử lý unknown/legacy fields và TTL rõ ràng. `StringRedisTemplate`, `RedisTemplate` và `RedisCacheManager` có thể có serializers/prefix khác nhau nên không thể suy rằng chúng tương tác được chỉ vì dùng cùng Redis server.

Trong kiểm thử tích hợp của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hãy dùng **Redis Testcontainers**, raw byte assertions, Spring Cache proxy tests, cross-version fixtures và các kịch bản tenant/environment isolation để chứng minh đúng hợp đồng lưu trữ. Khi Redis tham gia luồng Order → PostgreSQL → Cache/Inventory, còn phải kiểm tra **commit, rollback, after-commit invalidation, fault recovery và idempotency**; prefix riêng không thể tự làm transaction giữa Redis và PostgreSQL trở nên atomic. Một bộ test đáng tin phải trả lời đồng thời: **đã lưu đúng bytes, đúng namespace, đọc lại đúng ý nghĩa, hết hạn và dọn dữ liệu đúng phạm vi, kể cả khi các test khác đang chạy trên CI hay không?**
