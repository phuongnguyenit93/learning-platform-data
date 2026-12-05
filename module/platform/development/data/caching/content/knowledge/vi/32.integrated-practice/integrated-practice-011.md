# Thử triển khai hai phiên bản với lược đồ cache khác nhau

## 1. Bài thực hành: nâng cache schema trong khi hai phiên bản ứng dụng cùng chạy

Một dịch vụ catalog đang chạy trên production với **Spring Boot, Spring Cache, Caffeine L1 và Redis L2**. Phiên bản ứng dụng V1 lưu `ProductPrice` theo một key đơn giản và serializer JSON cũ. Nhóm phát triển chuẩn bị V2 để hỗ trợ nhiều currency, source revision, epoch và freshness deadline. Trong rolling deployment, V1 và V2 sẽ cùng phục vụ request trong một khoảng thời gian.

Nếu V2 ghi payload mới vào key mà V1 vẫn đọc, V1 có thể parse lỗi hoặc bỏ qua field mới rồi trả giá theo semantics cũ. Nếu V2 đổi key namespace, cache V2 ban đầu lạnh; nếu cả hai phiên bản ghi độc lập mà không phối hợp invalidation, một reader có thể trả revision cũ. Nếu chỉ xóa Redis L2, Caffeine trên các pod vẫn giữ dữ liệu cũ.

Bài thực hành này mô phỏng một lần migration schema có kiểm soát, từ **V1 → V1.1 compatibility bridge → V2**. Bạn sẽ thiết kế key/value, triển khai cache adapter, chạy hai phiên bản cùng lúc, quan sát invalidation, kiểm thử mixed readers/writers, mở canary và diễn tập rollback.

Module **DATA_CACHING** hướng tới giảm độ trễ và tải nguồn dữ liệu trong khi kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, cache stampede, cache phân tán, Caffeine, Redis và Spring Cache. Vì vậy, mục tiêu của lab không chỉ là deserialize được payload V2: hệ thống phải giữ đúng tenant/currency/revision, có freshness contract rõ và không làm DB quá tải khi namespace mới lạnh.

### 1.1. Kết quả cần đạt

Sau lab, bạn có thể:

1. Định nghĩa schema V1/V2 và xác định field nào thay đổi semantics.
2. Chọn versioned namespace hoặc backward-compatible schema theo khả năng old reader.
3. Lập ma trận V1/V1.1/V2 producer-reader và kiểm tra mọi đường coexistence cần thiết.
4. Triển khai cache L1/L2, serializer, TTL và invalidation theo revision.
5. Dùng outbox/floor để hỗ trợ propagation nhưng không nhầm nó với authoritative freshness.
6. Tổ chức rolling deployment, canary, warm-up, rollback và kết thúc compatibility window.
7. Đo hit/miss, schema mismatch, stale rejection, source QPS, p95/p99, memory và event lag.
8. Biết khi nào phải bypass cache để đọc authoritative source hoặc xác minh tại commit boundary.

### 1.2. Quy ước cho bài thực hành

Các class, version, TTL, traffic và threshold dưới đây là **mô hình lab**. Hãy thay bằng dependency versions, topology, SLO và domain rules đã được xác nhận ở môi trường thật. Không dùng ví dụ này làm chỉ dẫn nâng cấp Redis/Spring cho mọi phiên bản.

Ta dùng một catalog giả lập với:

| Thuộc tính | Giá trị lab |
| --- | --- |
| Tenant | `tenant-A`, `tenant-B` |
| SKU | `SKU-42` |
| Currency V1 | Chỉ `VND` |
| Currency V2 | `VND`, `USD` |
| Source revision | Tăng theo từng logical price record |
| Source epoch | Tăng khi source generation được thay thế/reset |
| L1 | Caffeine, local per JVM |
| L2 | Redis, shared |
| Event | `ProductPriceChanged` từ transactional outbox |
| V1 TTL | 60 giây |
| V2 soft freshness | 15 giây |
| V2 hard stale bound | 60 giây, chỉ cho preview nếu policy cho phép |

Các TTL không tự tạo bảo đảm strict latest. Checkout/commit trong lab phải kiểm tra authoritative quote/revision tại transaction boundary.

## 2. Bối cảnh dữ liệu: V1 và V2 khác nhau ở đâu?

### 2.1. Lược đồ V1

V1 chỉ hỗ trợ một currency mặc định cho tenant. Payload JSON cũ:

```json
{
  "productId": "SKU-42",
  "tenantId": "tenant-A",
  "name": "Wireless Keyboard",
  "priceMinor": 120000,
  "currency": "VND",
  "revision": 41
}
```

Redis key V1:

```text
catalog:product:v1:tenant-A:SKU-42
V1 biết tenant, SKU, currency mặc định và revision, nhưng không có source epoch, source commit timestamp, soft/hard freshness deadline hoặc quy tắc multi-currency.

```

### 2.2. Lược đồ V2

V2 thêm schema version, source epoch, currency trong key, thời điểm source commit và freshness metadata:

```json
{
  "schemaVersion": 2,
  "tenantId": "tenant-A",
  "productId": "SKU-42",
  "name": "Wireless Keyboard",
  "currency": "VND",
  "priceMinor": 100000,
  "sourceEpoch": 3,
  "sourceRevision": 42,
  "sourceCommittedAt": "2026-12-05T04:00:00Z",
  "loadedAt": "2026-12-05T04:00:00.120Z",
  "freshUntil": "2026-12-05T04:00:15Z",
  "staleUntil": "2026-12-05T04:01:00Z"
}
```

Redis key V2:

```text
catalog:product:v2:tenant-A:SKU-42:VND
catalog:product:v2:tenant-A:SKU-42:USD
```

### 2.3. Field nào không thể tự suy ra?

| Field V2 | Có thể lấy từ V1? | Điều kiện |
| --- | --- | --- |
| `tenantId` | Có | Phải đối chiếu với key và authenticated scope |
| `productId` | Có | Phải khớp logical key |
| `name` | Có | Semantics field giữ nguyên |
| `priceMinor` | Có | Phải biết currency/scale chính xác |
| `currency` | Có thể | Chỉ nếu V1 payload/key chứng minh currency là VND |
| `sourceRevision` | Có | V1 có `revision`; cần cùng revision domain |
| `sourceEpoch` | Không | Phải lấy từ source hoặc migration mapping có thẩm quyền |
| `sourceCommittedAt` | Không | Không thể thay bằng `loadedAt` |
| `freshUntil` | Không | Tính theo policy và timestamp nguồn đáng tin |
| `staleUntil` | Không | Tính theo domain policy, không kéo dài hard age |

**Quy tắc:** Nếu không thể xác minh một field bắt buộc, V2 không được tự gán giá trị mặc định rồi xem payload cũ là tương thích. Với V2 strict read, V1 payload thiếu epoch/metadata cần authoritative reload hoặc một migration mapping được kiểm chứng. Có thể dùng V1 như preview trong bounded-stale policy riêng, nhưng không promote mù sang V2.

## 3. Freshness contract và phạm vi lab

Trước khi code, thống nhất các contract:

| Operation | Contract | Hành vi |
| --- | --- | --- |
| Catalog preview | Bounded staleness | Có thể dùng V2 snapshot trong soft/hard budget |
| Admin read sau update | Read-your-writes | Không trả revision thấp hơn token admin vừa nhận |
| Checkout commit | Authoritative quote/revision | Validate tại source transaction/conditional commit |
| Permission check | Authorization hiện hành | Kiểm tra ở request boundary |
| Migration fallback | Không tự suy epoch | Reload authoritative khi V1 thiếu evidence |

### 3.1. Phân biệt “đọc được” và “được phép dùng”

V1 JSON có thể parse thành một object V2 nhờ default field. Điều đó chỉ chứng minh parser tạo được object. Nó không chứng minh source epoch đúng, currency đúng hoặc revision còn hợp lệ.

### 3.2. Hai chiến lược schema

| Chiến lược | Cách làm | Khi phù hợp |
| --- | --- | --- |
| Backward-compatible same namespace | Thêm field optional, old reader bỏ qua field mới, new reader hiểu payload cũ | Field mới thực sự additive và semantics cũ không đổi |
| Versioned namespace | V1/V2 dùng keyspace riêng, migration có read/write policy | Serializer hoặc semantics thay đổi, cần rollback isolation |

Lab chọn **versioned namespace** vì V2 thêm currency/epoch/freshness semantics. Cách này cô lập bytes và key format, nhưng tạo cold cache và cần phối hợp invalidation.

## 4. Kiến trúc triển khai ba giai đoạn

```mermaid
flowchart TD
    A["Production V1"] --> B["Deploy V1.1 compatibility bridge"]
    B --> C["All pods understand revision/event guard"]
    C --> D["Deploy V2 canary with V2 namespace"]
    D --> E["V1.1 and V2 coexist"]
    E --> F["Observe correctness + source capacity"]
    F --> G{"Canary gates pass?"}
    G -->|No| H["Pause / rollback app using tested path"]
    G -->|Yes| I["Expand V2 traffic gradually"]
    I --> J["Retire V1 readers after rollback window"]
```

### 4.1. Vì sao có compatibility bridge?

Nếu V1 cũ không có revision guard hoặc không hiểu invalidation mới, V2 không thể bảo đảm strict semantics khi hai phiên bản cùng chạy và ghi cùng domain. Bridge V1.1 được triển khai trước để:

- Hiểu revision/epoch policy cần thiết;
- Phân biệt cache candidate với authoritative result;
- Nhận event và cập nhật local floor;
- Không coi V1 payload thiếu evidence là strict-fresh;
- Có thể tiếp tục đọc V1 namespace trong thời gian V2 canary.

Nếu V1.1 chưa thể bảo vệ strict path, phải drain/disable những reader cũ hoặc giữ write/cutover gate cho tới khi chúng được thay thế. Không mở V2 writes trong khi một old reader không guard vẫn có thể commit dữ liệu cũ.

### 4.2. Phân biệt app rollout và cache schema rollout

Một pod V2 không có nghĩa toàn hệ thống đã dùng V2 schema. Trong mixed window, phải biết số pod theo version, keyspace đang được ghi, event consumers và rollback path. Traffic routing, feature flags và data schema là ba trạng thái liên quan nhưng không đồng nhất.

## 5. Bước 0 — kiểm kê và chuẩn bị môi trường

Trước khi chạy lab, ghi lại:

```text
Application versions currently serving
Redis topology and server version
Spring Boot / Spring Data Redis / Lettuce or Jedis versions
Caffeine version and L1 policy
Current key prefix and serializer
TTL per cache region
Outbox event schema and consumer lag
Source revision/epoch semantics
DB safe load and connection pool budget
Current p95/p99 and cache hit/miss baseline
Rollback image/config and old key retention window
```

### 5.1. Môi trường tối thiểu

- Java/Spring Boot project có test profile.
- Redis riêng cho lab (local container hoặc Testcontainers).
- Database test có bảng giá và revision.
- Hai app configurations `v1` và `v2`, hoặc hai process cùng codebase với profile khác nhau.
- Metrics registry/endpoint để quan sát cache và source.

Không trỏ lab tới Redis production. Không chạy `FLUSHALL` trên môi trường dùng chung. Dùng prefix riêng `lab:integrated:...` và dữ liệu synthetic.

### 5.2. Ví dụ Redis container cho local lab

```yaml
services:
  redis-lab:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    ports:
      - "6389:6379"
    volumes:
      - redis-lab-data:/data
volumes:
  redis-lab-data:
```

Image tag là ví dụ lab; môi trường thật cần pin digest/version được duyệt. Dùng port riêng `6389` để tránh nhầm Redis local mặc định.

Khởi động và kiểm tra:

```bash
docker compose -f compose.redis-lab.yml up -d
redis-cli -p 6389 PING
```

Kết quả mong đợi là `PONG` từ Redis lab. PING chỉ xác nhận kết nối cơ bản, chưa chứng minh serializer, TTL, key schema hay correctness.

## 6. Bước 1 — khai báo schema và key factory

### 6.1. Java records cho hai schema

```java
import java.time.Instant;

record ProductPriceV1(
    String tenantId,
    String productId,
    String name,
    long priceMinor,
    String currency,
    long revision
) {}

record ProductPriceV2(
    int schemaVersion,
    String tenantId,
    String productId,
    String name,
    String currency,
    long priceMinor,
    long sourceEpoch,
    long sourceRevision,
    Instant sourceCommittedAt,
    Instant loadedAt,
    Instant freshUntil,
    Instant staleUntil
) {}
```

V1 có revision nhưng không có epoch và freshness timestamps. V2 giữ nguyên đơn vị tiền nhỏ nhất theo currency rõ ràng; không chuyển đổi số tiền chỉ bằng cách đổi field name.

### 6.2. Tạo key theo tenant, product và variant

```java
record PriceKey(String tenantId, String productId, String currency) {}

final class PriceKeys {
    static String v1(PriceKey key) {
        if (!"VND".equals(key.currency())) {
            throw new IllegalArgumentException("V1 only supports VND");
        }
        return "catalog:product:v1:"
            + key.tenantId() + ":" + key.productId();
    }

    static String v2(PriceKey key) {
        return "catalog:product:v2:"
            + key.tenantId() + ":" + key.productId()
            + ":" + key.currency();
    }

    static String floor(PriceKey key) {
        return "catalog:product:floor:"
            + key.tenantId() + ":" + key.productId()
            + ":" + key.currency();
    }
}
```

### 6.3. Những thuộc tính của key cần test

- Tenant khác nhau không được dùng chung key.
- Currency khác nhau không được dùng chung V2 key.
- V1 không được nhận currency mà nó không hỗ trợ.
- Product ID có ký tự phân cách phải được canonicalize/encode, không ghép chuỗi tùy tiện.
- Prefix có environment/service/region nếu Redis được chia sẻ giữa nhiều ứng dụng.
- Key schema version tách biệt với DTO Java class name; đổi package/class không nên vô tình làm mất kiểm soát.

Với Redis Cluster, nếu cần Lua/transaction thao tác đồng thời cache key và floor key, chúng phải cùng hash slot. Có thể dùng hash tag như `catalog:{tenant-A|SKU-42|VND}:v2` và `catalog:{tenant-A|SKU-42|VND}:floor`. Kiểm tra phân bố slot để tránh gom quá nhiều key vào một hot slot.

## 7. Bước 2 — serializer và cache adapter

### 7.1. Đừng để serializer tự đoán schema

V1 và V2 dùng DTO/reader rõ ràng. Nếu payload có schemaVersion, V2 kiểm tra đúng version trước khi dùng:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

final class PriceJsonCodec {
    private final ObjectMapper mapper;

    PriceJsonCodec(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    ProductPriceV1 decodeV1(String json) throws Exception {
        ProductPriceV1 value =
            mapper.readValue(json, ProductPriceV1.class);
        if (value.tenantId() == null || value.productId() == null) {
            throw new IllegalArgumentException("Invalid V1 scope");
        }
        return value;
    }

    ProductPriceV2 decodeV2(String json) throws Exception {
        ProductPriceV2 value =
            mapper.readValue(json, ProductPriceV2.class);
        if (value.schemaVersion() != 2) {
            throw new IllegalArgumentException("Unsupported cache schema");
        }
        if (value.sourceEpoch() <= 0 || value.sourceRevision() < 0) {
            throw new IllegalArgumentException("Missing source version");
        }
        return value;
    }
}
```

Đây là skeleton; production codec cần xử lý unknown fields, required fields, date/time, numeric precision, nulls, exception classification và payload limits theo schema contract.

### 7.2. Dùng StringRedisTemplate để kiểm soát bytes

Với lab, serialize DTO thành JSON string trước khi ghi Redis:

```java
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisPriceStore {
    private final StringRedisTemplate redis;
    private final PriceJsonCodec codec;
    private final ObjectMapper mapper;

    RedisPriceStore(
            StringRedisTemplate redis,
            PriceJsonCodec codec,
            ObjectMapper mapper) {
        this.redis = redis;
        this.codec = codec;
        this.mapper = mapper;
    }

    ProductPriceV1 getV1(PriceKey key) {
        String json = redis.opsForValue().get(PriceKeys.v1(key));
        if (json == null) return null;
        try {
            return codec.decodeV1(json);
        } catch (Exception ex) {
            throw new CacheSchemaException("Cannot decode V1", ex);
        }
    }

    ProductPriceV2 getV2(PriceKey key) {
        String json = redis.opsForValue().get(PriceKeys.v2(key));
        if (json == null) return null;
        try {
            return codec.decodeV2(json);
        } catch (Exception ex) {
            throw new CacheSchemaException("Cannot decode V2", ex);
        }
    }

    void putV1(PriceKey key, ProductPriceV1 value) {
        try {
            String json = mapper.writeValueAsString(value);
            redis.opsForValue().set(
                PriceKeys.v1(key), json, Duration.ofSeconds(60));
        } catch (Exception ex) {
            throw new IllegalStateException("Cannot encode V1", ex);
        }
    }

    void putV2UnconditionallyForPreviewOnly(
            PriceKey key, ProductPriceV2 value) {
        try {
            String json = mapper.writeValueAsString(value);
            redis.opsForValue().set(
                PriceKeys.v2(key), json, Duration.ofSeconds(60));
        } catch (Exception ex) {
            throw new IllegalStateException("Cannot encode V2", ex);
        }
    }
}
```

CacheSchemaException là exception domain minh họa. Method putV2UnconditionallyForPreviewOnly chỉ dùng trong phần preview/test để tạo candidate; strict production writer phải dùng conditional publish có fencing như phần sau.

### 7.3. Không map mọi decode error thành cache miss một cách im lặng

Nếu codec lỗi:

1. Phân loại SCHEMA_MISMATCH, CORRUPT_PAYLOAD hoặc UNSUPPORTED_VERSION.
2. Không cache lỗi như NOT_FOUND.
3. Tăng metric decode error theo schema/tier.
4. Invalidate đúng key nếu policy cho phép.
5. Fallback source với bounded concurrency.
6. Chỉ ghi payload mới sau khi source/version được xác minh.

## 8. Bước 3 — thêm Caffeine L1 và Redis L2

### 8.1. L1 là local state, L2 là shared state

```mermaid
flowchart LR
    P1["Pod V1.1"] --> L11["Caffeine L1"]
    P2["Pod V2"] --> L12["Caffeine L1"]
    L11 --> R["Redis L2"]
    L12 --> R
    R --> DB["Authoritative DB"]
    W["Writer + outbox"] --> DB
    W --> E["Invalidation/floor events"]
    E --> P1
    E --> P2
```

Mỗi pod có L1 riêng. Redis DEL không tự xóa Caffeine entries trên các pod. Event invalidation cho L1 có thể bị trễ hoặc bỏ lỡ; strict reads vẫn cần version/reference guard.

### 8.2. Ví dụ Caffeine local cache

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

final class LocalPriceCache {
    private final Cache<PriceKey, ProductPriceV2> entries =
        Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(5))
            .recordStats()
            .build();

    ProductPriceV2 get(PriceKey key) {
        return entries.getIfPresent(key);
    }

    void put(PriceKey key, ProductPriceV2 value) {
        entries.put(key, value);
    }

    void invalidate(PriceKey key) {
        entries.invalidate(key);
    }

    void invalidateAll() {
        entries.invalidateAll();
    }
}
```

Đây là ví dụ local cache cho V2. TTL 5 giây giảm retention L1 nhưng không chứng minh dữ liệu mới nhất; một L1 miss có thể đọc Redis L2 cũ.

### 8.3. Luồng đọc L1 → L2 → source

```text
1. Check L1 candidate.
2. Validate tenant/key/currency/schema/epoch/revision/hard deadline.
3. If valid under requested contract, return.
4. Otherwise check L2 and validate with the same policy.
5. If no candidate is provable, load authoritative source.
6. Publish only if the candidate cannot regress the current floor.
7. Fill L1 from the validated result.
```

Không chỉ kiểm tra L1 rồi trả; không chỉ kiểm tra L2 rồi trả. Guard phải nằm ở read boundary và áp dụng cho mọi tier.

## 9. Bước 4 — xây compatibility bridge V1.1

V1.1 là bản chuẩn bị trước V2. Nó vẫn đọc/ghi V1 schema nhưng bổ sung:

- Revision-aware response và minRevision cho read-your-writes;
- Event consumer cho ProductPriceChanged;
- Local floor/epoch state và catch-up/reconciliation;
- Strict path không dùng V1 payload nếu thiếu bằng chứng;
- Invalidation V1 và V2 namespace khi source thay đổi;
- Metrics theo app version và cache schema.

### 9.1. Vì sao không để V1 cũ cùng chạy?

V1 cũ có thể trả cache hit mà không kiểm tra revision. Trong lúc V2 writer thay đổi source, một V1 pod chưa nhận event có thể trả bản cũ. Vì vậy, trước khi cho phép V2 writes:

1. Deploy V1.1 bridge lên toàn bộ pods.
2. Xác nhận không còn V1 pod unguarded trong routing/background workers.
3. Xác nhận old readers có thể đọc V1 key và tuân thủ strict/minRevision policy.
4. Xác nhận bridge xử lý event và có cách reconcile khi pod offline.
5. Chỉ mở V2 writes sau khi compatibility gate đạt.

Nếu không thể deploy bridge, phải drain old readers hoặc tạm dừng writes trong cutover window. Một invalidation bất đồng bộ đơn thuần không bảo vệ được reader không có guard.

### 9.2. V1.1 không cần parse payload V2

V1.1 và V2 dùng key namespace riêng. V1.1 có thể tiếp tục đọc V1 DTO, nhưng mọi strict decision phải dựa trên revision/source reference theo contract. Nó không được đọc nhầm V2 bytes từ V1 key hoặc tự ép V2 DTO thành V1.

### 9.3. Bridge có thể dùng V1 cho preview, không cho strict command

Nếu V1 payload có tenant/currency/revision phù hợp và còn trong bounded age, bridge có thể dùng cho preview theo policy. Với strict read cần epoch/authoritative freshness mà V1 không mang, bridge phải validate source hoặc load lại. Không tự điền sourceEpoch=1 nếu chưa có migration evidence.

## 10. Bước 5 — triển khai revision floor và invalidation event

### 10.1. Event phải mang đủ scope và version

```json
{
  "eventType": "ProductPriceChanged",
  "eventSchemaVersion": 1,
  "tenantId": "tenant-A",
  "productId": "SKU-42",
  "currency": "VND",
  "sourceEpoch": 3,
  "sourceRevision": 42,
  "committedAt": "2026-12-05T04:00:00Z"
}
```

Outbox row được ghi cùng transaction cập nhật giá. Dispatcher có thể publish lặp lại; consumer phải idempotent và không được hạ revision floor khi event cũ đến sau.

### 10.2. Invalidate cả namespace V1 và V2

```text
On ProductPriceChanged(tenant, product, currency, epoch, revision):
  invalidate matching Caffeine L1 entries on each pod
  delete V1 key if this event affects V1's supported VND variant
  delete V2 key for the exact currency
  advance the scoped revision floor monotonically
```

V1 key không có currency trong key, nên chỉ invalidate nó nếu event thuộc currency mà V1 đại diện (VND trong lab). Không xóa key V1 cho event USD rồi tưởng đã giải quyết mọi biến thể.

### 10.3. Event floor chỉ là lower bound đã biết

Nếu DB đã commit revision 43 nhưng event 43 còn pending, floor có thể vẫn là 42. Candidate revision 42 đạt floor 42 nhưng chưa chắc là latest primary. Vì vậy:

- Preview bounded-stale có thể dùng floor cùng hard age nếu policy cho phép.
- Read-your-writes dùng minRevision token do writer trả.
- Checkout strict đọc/validate authority tại transaction boundary.

Không đặt tên metric floor check là authoritative latest.

### 10.4. Outbox không thay read guard

Outbox giúp event không bị mất giữa DB commit và publish, nhưng delivery vẫn bất đồng bộ. Strict path không được phụ thuộc duy nhất vào việc consumer đã kịp DEL Redis hay chưa.

## 11. Bước 6 — conditional publish để chặn stale loader

Một race cần kiểm thử: loader đọc revision 41, writer commit revision 42 và nâng floor, sau đó loader cũ cố ghi revision 41. Nếu lệnh ghi không có fencing, dữ liệu cũ có thể sống lại dù invalidation đã chạy.

```mermaid
sequenceDiagram
    participant L as Old loader
    participant DB as Primary
    participant W as Writer
    participant R as Redis
    L->>DB: Read revision 41
    DB-->>L: Snapshot 41
    W->>DB: Commit revision 42
    W->>R: Advance floor to 42
    L->>R: Try publish revision 41
    R-->>L: Reject older candidate
```

### 11.1. Lua script minh họa

Script dưới đây yêu cầu floor đã tồn tại và cùng epoch; nếu không có floor thì trả trạng thái unknown để caller reconcile từ authority:

```lua
-- KEYS[1] = revision floor hash
-- KEYS[2] = V2 cache key
-- ARGV[1] = candidate epoch
-- ARGV[2] = candidate revision
-- ARGV[3] = serialized V2 payload
-- ARGV[4] = TTL milliseconds

local floorEpoch = redis.call("HGET", KEYS[1], "epoch")
local floorRevision = redis.call("HGET", KEYS[1], "revision")

if not floorEpoch or not floorRevision then
  return -1 -- unknown floor; do not publish
end

if tonumber(ARGV[1]) ~= tonumber(floorEpoch) then
  return -2 -- epoch mismatch; reconcile
end

if tonumber(ARGV[2]) < tonumber(floorRevision) then
  return 0 -- stale candidate
end

redis.call("SET", KEYS[2], ARGV[3], "PX", ARGV[4])
return 1 -- published
```

| Return | Ý nghĩa | Caller |
| --- | --- | --- |
| `1` | Candidate được publish | Tiếp tục theo response contract |
| `0` | Candidate thấp hơn floor | Đọc lại current candidate hoặc source |
| `-1` | Floor không tồn tại/không đủ evidence | Reconcile/authoritative load |
| `-2` | Epoch không khớp | Xác minh generation transition |

### 11.2. Điều kiện vận hành

- Cache key và floor key phải cùng hash slot nếu Redis Cluster chạy script nhiều key.
- Floor phải được cập nhật theo cùng logical key/tenant/currency/epoch.
- Không tự khởi tạo floor từ một cached payload không đáng tin.
- Redis floor mất sau eviction/failover là unknown; strict path phải reconcile.
- Script chặn candidate thấp hơn floor **đã biết**; nếu event floor đang trễ, strict latest vẫn cần authoritative check.

### 11.3. Gọi script từ Spring Data Redis

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class V2ConditionalPublisher {
    private static final String LUA = """
        local e = redis.call('HGET', KEYS[1], 'epoch')
        local r = redis.call('HGET', KEYS[1], 'revision')
        if not e or not r then return -1 end
        if tonumber(ARGV[1]) ~= tonumber(e) then return -2 end
        if tonumber(ARGV[2]) < tonumber(r) then return 0 end
        redis.call('SET', KEYS[2], ARGV[3], 'PX', ARGV[4])
        return 1
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> script;

    V2ConditionalPublisher(StringRedisTemplate redis) {
        this.redis = redis;
        this.script = new DefaultRedisScript<>(LUA, Long.class);
    }

    Long publish(
            String floorKey,
            String cacheKey,
            long epoch,
            long revision,
            String json,
            long ttlMillis) {
        return redis.execute(
            script,
            List.of(floorKey, cacheKey),
            Long.toString(epoch),
            Long.toString(revision),
            json,
            Long.toString(ttlMillis)
        );
    }
}
```

Đây là ví dụ Spring Data Redis với Java text block; kiểm tra API/client version của dự án trước khi dùng. Redis Cluster yêu cầu hai keys trong List có cùng hash slot. Kiểm thử script trên Redis thật, không chỉ mock StringRedisTemplate.

## 12. Bước 7 — V2 reader kiểm tra candidate trước khi trả

### 12.1. Interface authority và cache

```java
record SourceVersion(long epoch, long revision) {}

record PriceSourceSnapshot(
    SourceVersion version,
    String name,
    String currency,
    long priceMinor,
    java.time.Instant committedAt
) {}

interface PriceAuthority {
    SourceVersion currentVersion(PriceKey key);
    PriceSourceSnapshot loadSnapshot(PriceKey key);
}

interface V2PriceCache {
    ProductPriceV2 getL1(PriceKey key);
    ProductPriceV2 getL2(PriceKey key);
    void putL1(PriceKey key, ProductPriceV2 value);
    boolean publishL2IfNotOlder(PriceKey key, ProductPriceV2 value);
    void invalidate(PriceKey key);
}
```

### 12.2. Strict reader skeleton

```java
import java.time.Clock;

final class V2PriceReader {
    private final V2PriceCache cache;
    private final PriceAuthority authority;
    private final Clock clock;

    V2PriceReader(
            V2PriceCache cache,
            PriceAuthority authority,
            Clock clock) {
        this.cache = cache;
        this.authority = authority;
        this.clock = clock;
    }

    ProductPriceV2 readStrict(PriceKey key) {
        SourceVersion current = authority.currentVersion(key);

        ProductPriceV2 candidate = cache.getL1(key);
        if (usableAtCheck(key, candidate, current)) return candidate;

        candidate = cache.getL2(key);
        if (usableAtCheck(key, candidate, current)) {
            cache.putL1(key, candidate);
            return candidate;
        }

        PriceSourceSnapshot source = authority.loadSnapshot(key);
        ProductPriceV2 fresh = toV2(key, source);
        boolean published = cache.publishL2IfNotOlder(key, fresh);
        if (published) cache.putL1(key, fresh);
        return fresh;
    }

    private boolean usableAtCheck(
            PriceKey key,
            ProductPriceV2 value,
            SourceVersion current) {
        if (value == null || value.schemaVersion() != 2) return false;
        if (!value.tenantId().equals(key.tenantId())
                || !value.productId().equals(key.productId())
                || !value.currency().equals(key.currency())) {
            return false;
        }
        if (value.sourceEpoch() != current.epoch()
                || value.sourceRevision() != current.revision()) {
            return false;
        }
        return clock.instant().isBefore(value.freshUntil());
    }

    private ProductPriceV2 toV2(
            PriceKey key, PriceSourceSnapshot source) {
        if (!source.currency().equals(key.currency())) {
            throw new IllegalStateException("Source variant mismatch");
        }
        var now = clock.instant();
        return new ProductPriceV2(
            2,
            key.tenantId(),
            key.productId(),
            source.name(),
            source.currency(),
            source.priceMinor(),
            source.version().epoch(),
            source.version().revision(),
            source.committedAt(),
            now,
            source.committedAt().plusSeconds(15),
            source.committedAt().plusSeconds(60)
        );
    }
}
```

### 12.3. Những giả định phải làm rõ

1. `currentVersion` cần đọc từ authority có consistency guarantee phù hợp; nếu chỉ đọc replica lag, kết quả không phải authoritative latest.
2. `loadSnapshot` phải trả payload và version từ cùng snapshot/transaction boundary.
3. Code skeleton rút gọn; production phải kiểm tra nulls, epoch transition và business expiry.
4. `publishL2IfNotOlder` phải thực hiện compare-and-publish nguyên tử như script trước.
5. Chỉ fill L1 sau khi publish L2 được chấp nhận; nếu publish bị từ chối vì floor mới hơn, không giữ candidate cũ trong local cache.
6. `freshUntil`/`staleUntil` được tính từ source commit time, không phải reset toàn bộ tuổi dữ liệu từ lúc migration.
7. `currentVersion` trên mỗi cache hit có thể làm mất phần lớn lợi ích latency. Cân nhắc minRevision token/lease/floor cho bounded contracts; không bỏ kiểm tra mà vẫn tuyên bố strict latest.

### 12.4. Read-your-writes khác authoritative latest

Nếu admin vừa nhận token revision 42, reader có thể chỉ cần chứng minh candidate đạt ít nhất 42. Điều này bảo đảm read-your-writes nhưng không chứng minh không có revision 43 chưa được biết. Ghi rõ contract trong API và metric.

## 13. Bước 8 — quy tắc đọc V1/V1.1/V2 trong giai đoạn coexistence

### 13.1. Quy tắc cho V1.1

| Request | Candidate V1 | Hành vi |
| --- | --- | --- |
| VND preview | Đúng tenant/SKU, revision hợp lệ, còn bounded age | Có thể trả preview |
| VND read-your-writes | Revision thấp hơn minRevision | Reject và load/validate source |
| VND strict latest | V1 thiếu epoch/freshness evidence | Authoritative reload hoặc reject |
| USD request | Không có representation V1 | Không đọc V1 key |
| Decode error | Bytes sai schema | Ghi metric, invalidate đúng key, source fallback |

V1.1 không được giả lập epoch từ một hằng số chỉ để so revision. Nếu epoch của V1 không thể xác định, strict path coi đó là unknown.

### 13.2. Quy tắc cho V2

| Request | Candidate V2 | Hành vi |
| --- | --- | --- |
| Preview | Đúng scope, chưa qua staleUntil | Dùng theo soft/hard stale policy |
| Strict latest | Đúng epoch/revision với authority tại check | Có thể trả tại điểm check |
| Read-your-writes | Revision >= token và epoch đúng | Có thể trả theo token contract |
| Currency mismatch | Candidate VND, request USD | Reject |
| Epoch mismatch | Candidate thuộc generation cũ | Reject và reconcile |
| Unknown floor | Không có reference đủ tin | Reconcile/authoritative load |

### 13.3. Có nên để V2 fallback đọc V1?

Chỉ khi V2 có thể chứng minh V1 payload tương thích về scope, units, semantics, epoch và freshness. Trong lab này V1 thiếu source epoch và freshness timestamps, nên V2 strict path **không promote V1 payload thành V2**. Nó tải snapshot từ source và ghi V2 namespace.

Nếu muốn dùng V1 cho preview, cần một policy riêng:

- Currency/tenant được chứng minh từ payload/key/config đã kiểm soát;
- Age nằm trong preview bound;
- UI/API hiển thị data-as-of nếu cần;
- Không dùng preview làm dữ liệu commit;
- Không reset source timestamp khi copy.

### 13.4. Bảng tương thích writer-reader

| Writer | Reader V1.1 | Reader V2 | Kết quả |
| --- | --- | --- | --- |
| V1 schema → V1 key | Đọc được | Không dùng strict nếu thiếu epoch | Legacy/preview path |
| V2 schema → V2 key | Không đọc keyspace V2 | Đọc được | V2 path |
| V2 schema → V1 key | Không cho phép | Không áp dụng | Tránh ghi sai schema vào old key |
| V1 schema → V2 key | Không cho phép | Không dùng | Tránh key/value schema mismatch |
| Source update + event | Invalidate V1, update guard | Invalidate V2, update guard | Phải xử lý idempotent |

## 14. Bước 9 — chạy hai phiên bản trong lab

### 14.1. Chuẩn bị các process

Chạy các instance bằng profile/port riêng:

```text
V1.1 bridge:
  APP_VERSION=v1.1
  SERVER_PORT=8081
  CACHE_READ_SCHEMA=v1
  CACHE_WRITE_SCHEMA=v1

V2 canary:
  APP_VERSION=v2
  SERVER_PORT=8082
  CACHE_READ_SCHEMA=v2
  CACHE_WRITE_SCHEMA=v2

Both:
  Redis host/port = localhost:6389
  Same authoritative test database
  Same outbox/event stream
  Distinct Caffeine L1 instances
```

Trong lab có thể dùng hai terminal/process hoặc hai Spring profiles. Trong production, deployment controller/traffic router quản lý rollout; không giả lập mixed pods bằng một cache L1 dùng chung.

### 14.2. Seed dữ liệu V1

```bash
redis-cli -p 6389 SET \
  "catalog:product:v1:tenant-A:SKU-42" \
  '{"tenantId":"tenant-A","productId":"SKU-42","name":"Wireless Keyboard","priceMinor":120000,"currency":"VND","revision":41}' \
  EX 60
```

Đọc lại:

```bash
redis-cli -p 6389 GET "catalog:product:v1:tenant-A:SKU-42"
redis-cli -p 6389 TTL "catalog:product:v1:tenant-A:SKU-42"
```

### 14.3. Seed V2 bằng source snapshot

V2 phải được tạo từ authoritative source hoặc một migration process có đủ evidence. Không lấy raw V1 JSON rồi tự thêm epoch/revision mặc định.

```json
{
  "schemaVersion": 2,
  "tenantId": "tenant-A",
  "productId": "SKU-42",
  "name": "Wireless Keyboard",
  "currency": "VND",
  "priceMinor": 100000,
  "sourceEpoch": 3,
  "sourceRevision": 42,
  "sourceCommittedAt": "2026-12-05T04:00:00Z",
  "loadedAt": "2026-12-05T04:00:00.120Z",
  "freshUntil": "2026-12-05T04:00:15Z",
  "staleUntil": "2026-12-05T04:01:00Z"
}
```

Trong lab, dùng V2 writer hoặc fixture có nguồn gốc được ghi nhận để seed. Production phải lấy metadata từ transaction/snapshot thật.

### 14.4. Xác nhận keyspaces không đè nhau

```bash
redis-cli -p 6389 SCAN 0 MATCH "catalog:product:v1:*" COUNT 100
redis-cli -p 6389 SCAN 0 MATCH "catalog:product:v2:*" COUNT 100
```

Không dùng KEYS trên Redis production lớn. SCAN là thao tác duyệt incremental; vẫn cần giới hạn và không dùng nó như request path thường xuyên.

## 15. Bước 10 — rollout theo nấc và traffic gate

### 15.1. Thứ tự triển khai

| Giai đoạn | App versions | Read/write schema | Gate |
| --- | --- | --- | --- |
| A. Baseline | V1 | V1/V1 | Metrics và rollback đã ghi nhận |
| B. Bridge | V1 + V1.1 | V1/V1 | Tất cả reader strict đã có guard |
| C. Bridge complete | V1.1 | V1/V1 | Không còn V1 unguarded |
| D. V2 canary | V1.1 + V2 | V1.1 ghi V1; V2 ghi V2 | V2 correctness/capacity pass |
| E. Expand | V1.1 + V2 | Mixed keyspaces, shared invalidation | Canary gates pass từng nấc |
| F. Cutover | V2 | V2/V2 | Rollback window đã được quyết định |
| G. Retire | V2 | V2 only | Old keys được cleanup theo budget |

Không nhảy thẳng từ A sang D nếu V1 chưa có guard. Nếu domain không cho phép stale trong giai đoạn coexistence, phải hoàn tất bridge/drain old readers trước khi cho V2 writer thay đổi source.

### 15.2. Feature flags

Các flags có thể tách riêng:

```text
cache.v2.read.enabled
cache.v2.write.enabled
cache.v1.preview.fallback.enabled
cache.dual.invalidate.enabled
cache.strict.revision.check.enabled
cache.v2.canary.percentage
```

Không cho phép kill switch tắt authorization hoặc strict revision invariant chỉ để khôi phục latency. Flag chỉ thay đổi routing/schema behavior đã được duyệt.

### 15.3. Canary theo domain và tenant cohort

Không chỉ chọn ngẫu nhiên 1% request nếu phần lớn traffic đến từ một tenant/hot SKU. Chọn cohort có đại diện:

- Nhiều tenant có traffic khác nhau;
- Currency VND và USD;
- Hot keys và long-tail keys;
- Read-heavy và write-heavy periods;
- Các endpoint preview và strict command.

Giữ canary stable đủ lâu để thấy TTL, refresh, invalidation và peak load quan trọng. Tỷ lệ/hold duration phụ thuộc SLO và capacity thật.

### 15.4. Gate trước khi mở rộng

| Nhóm | Gate ví dụ |
| --- | --- |
| Correctness | Cross-tenant/currency mismatch = 0; known-bad commit = 0 |
| Schema | Decode error và unsupported schema trong ngưỡng đã duyệt |
| Freshness | Strict responses đạt revision/quote contract |
| Invalidation | Event lag, floor propagation và pod coverage đạt budget |
| Performance | API p95/p99 không vượt SLO |
| Capacity | Source QPS, DB pool wait và Redis memory còn headroom |
| Resilience | Retry/reconnect không tạo amplification |
| Observability | Metrics xuất hiện và được scrape trên cả hai versions |

Nếu một strict checkout commit theo known-bad revision hoặc có cross-tenant response, dừng rollout ngay và xử lý incident; không chờ đủ mẫu thống kê.

## 16. Bước 11 — warm-up có giới hạn và chống cache stampede

Namespace V2 mới tạo cold cache. Khi traffic chuyển sang V2, mọi request miss L1/L2 có thể rơi xuống DB.

### 16.1. Ước lượng source load

Giả sử:

```text
Total API RPS                 = 10,000
L1 hit ratio                  = 40%
L2 hit ratio on L1 misses     = 90%
Normal source QPS             = 10,000 x 0.60 x 0.10
                              = 600 loads/s

V2 namespace cold:
L2 hit ratio                  = 0%
Source QPS                    = 10,000 x 0.60
                              = 6,000 loads/s

Amplification                 = 10x
```

Đây là mô hình đơn giản; workload thật có hot-key skew, single-flight, retries, tenant mix và background jobs. Đo DB aggregate, không chỉ QPS do V2 pod tạo ra.

### 16.2. Warm-up theo quota

- Lấy hot-key sample từ metrics/logs đã được bảo vệ dữ liệu.
- Warm từng batch nhỏ với concurrency và rate cap.
- Ưu tiên key có traffic thực, không preload toàn bộ catalog.
- Jitter lịch warm-up và TTL để tránh synchronized expiration.
- Tạm dừng khi DB p99, pool wait hoặc Redis latency vượt gate.
- Chỉ warm từ authoritative snapshot; không copy mù V1 values.

### 16.3. Single-flight và global bulkhead

Single-flight gộp nhiều requests cùng key thành một source load. Nó không giới hạn tổng tải nếu hàng nghìn key khác nhau cùng miss. Cần cả:

```text
per-key single-flight
global source concurrency limit
per-dependency rate limit
bounded queue and queue timeout
request deadline propagation
load shedding for non-critical preview
```

Strict request không được trả stale chỉ vì bulkhead đang đầy; nó phải theo fail/degraded policy của domain.

### 16.4. TTL jitter không được kéo dài hard validity

Có thể jitter physical Redis TTL quanh một khoảng để giảm expiration spike. Nhưng payload hard deadline vẫn được kiểm tra độc lập; jitter không được gia hạn freshUntil/staleUntil quá business contract.

## 17. Bước 12 — kiểm tra rollback sau khi V2 đã ghi dữ liệu

Rollback chỉ an toàn nếu old reader hiểu state mà new writer để lại hoặc namespace đã tách biệt và old reader không bị buộc đọc nó.

### 17.1. Rollback matrix

| Tình trạng | Hành vi rollback |
| --- | --- |
| V2 chỉ ghi V2 keyspace, V1.1 vẫn ghi/đọc V1 | Có thể route về V1.1 nếu invalidation/freshness state còn đúng |
| V2 ghi payload mới vào V1 key | Không route về V1 nếu V1 parser/semantics không tương thích |
| V2 đổi key prefix nhưng floor/event không cập nhật V1 | Old namespace có thể stale; reconcile trước khi route |
| Redis floor bị mất/lùi | Strict reader phải revalidate, không giả định floor 0 |
| V2 source schema đã đổi semantics | Rollback app không tự đảo schema DB; cần compatibility/forward fix |
| L1 V2 còn dữ liệu | Drain/stop V2 pods hoặc invalidate đúng local cache; không trông chờ Redis DEL |

### 17.2. Quy trình rollback lab

1. Dừng mở rộng traffic V2 và tắt V2 writes nếu flag/path được kiểm chứng.
2. Xác nhận V1.1 bridge vẫn còn guard và có thể đọc V1 namespace.
3. Reconcile outbox/floor từ nguồn bền vững.
4. Route traffic về V1.1, không route về V1 unguarded.
5. Giữ V2 namespace trong thời gian điều tra; không xóa rộng.
6. Theo dõi source QPS khi L1/L2 của V1.1 lạnh hoặc invalidated.
7. Kiểm tra response revision, tenant/currency và commit outcomes.
8. Chỉ retire V2 keys khi rollback window kết thúc và ownership của keyspace được xác nhận.

### 17.3. Không rollback bằng FLUSHALL

Redis có thể chia sẻ session, idempotency, lock hoặc state ngoài cache. FLUSHALL có thể xóa dữ liệu không được phép mất và tạo DB stampede. Cleanup phải theo namespace/key ownership, có quota và kiểm chứng.

### 17.4. Rollback app khác rollback source schema

Nếu V2 thay đổi DB schema hoặc business semantics, việc đổi container image về V1 không tự đảo DB migration. Dùng expand-contract cho DB, giữ compatibility window và phân biệt app rollback với schema rollback.

## 18. Bước 13 — kiểm thử mixed versions và schema compatibility

### 18.1. Ma trận test bắt buộc

| Writer | Reader | Test | Expected |
| --- | --- | --- | --- |
| V1 | V1.1 | V1 JSON, key V1 | Decode và scope đúng |
| V1 | V2 strict | V1 payload thiếu epoch | Reject/authoritative reload |
| V1.1 | V1.1 | V1 write/read | Revision guard hoạt động |
| V2 | V2 | V2 JSON, key V2 | Decode schemaVersion=2 |
| V2 | V1.1 | V2 keyspace | V1.1 không đọc nhầm |
| V2 | V1 cũ | Mixed deployment | Không cho phép khi old reader unguarded |
| V1.1 writer | V2 reader | Source revision/event | V2 validation không dùng stale V2 cache |
| V2 writer | V1.1 reader | Event/floor + V1 namespace | V1.1 reject candidate thấp hơn contract |
| Corrupt bytes | V1.1/V2 | Decode error | Không coi là NOT_FOUND |
| Wrong tenant/currency | V1.1/V2 | Key/value mismatch | Reject |
| Old epoch | V2 | Epoch transition | Reconcile, không so revision đơn thuần |
| Late loader | V2 | Write old candidate after floor | Atomic publish reject |

### 18.2. Unit tests cho key và codec

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PriceKeysTest {
    @Test
    void v1RejectsUnsupportedCurrency() {
        PriceKey usd = new PriceKey("tenant-A", "SKU-42", "USD");
        assertThrows(
            IllegalArgumentException.class,
            () -> PriceKeys.v1(usd)
        );
    }

    @Test
    void v2SeparatesCurrencyVariants() {
        PriceKey vnd = new PriceKey("tenant-A", "SKU-42", "VND");
        PriceKey usd = new PriceKey("tenant-A", "SKU-42", "USD");
        assertNotEquals(PriceKeys.v2(vnd), PriceKeys.v2(usd));
    }

    @Test
    void v2SeparatesTenants() {
        PriceKey a = new PriceKey("tenant-A", "SKU-42", "VND");
        PriceKey b = new PriceKey("tenant-B", "SKU-42", "VND");
        assertNotEquals(PriceKeys.v2(a), PriceKeys.v2(b));
    }
}
```

Các test này kiểm tra key isolation. Bổ sung test codec với old JSON, V2 JSON, unknown schema version, missing required field, malformed JSON, numeric precision và timestamp parsing.

### 18.3. TestContainers Redis integration skeleton

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class CacheSchemaMigrationIT {
    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired StringRedisTemplate redis;

    @Test
    void keepsV1AndV2NamespacesSeparate() {
        PriceKey key = new PriceKey(
            "tenant-A", "SKU-42", "VND");
        String suffix = UUID.randomUUID().toString();
        String v1Key = PriceKeys.v1(key) + ":" + suffix;
        String v2Key = PriceKeys.v2(key) + ":" + suffix;

        try {
            redis.opsForValue().set(
                v1Key, "{\"revision\":41}", Duration.ofSeconds(30));
            redis.opsForValue().set(
                v2Key, "{\"schemaVersion\":2,\"sourceRevision\":42}",
                Duration.ofSeconds(30));

            assertEquals("{\"revision\":41}",
                redis.opsForValue().get(v1Key));
            assertEquals(
                "{\"schemaVersion\":2,\"sourceRevision\":42}",
                redis.opsForValue().get(v2Key));
            assertNotEquals(v1Key, v2Key);
        } finally {
            redis.delete(v1Key);
            redis.delete(v2Key);
        }
    }
}
```

Đây là skeleton tích hợp Redis standalone; nó chứng minh keyspace và Redis connection cơ bản. Nó **không** chứng minh mixed app-version behavior, Redis Cluster hash slots, Sentinel failover hay production security. Test cần Docker/container runtime và Spring test configuration thực tế. Image nên được pin/duyệt trong CI.

### 18.4. Test compatibility bằng hai app instances

Một integration harness có thể khởi chạy V1.1 và V2 trên hai port riêng, dùng chung Redis/database test nhưng có Caffeine L1 độc lập. Test:

1. V1.1 ghi V1 value revision 41.
2. V2 đọc V2 namespace: miss và load source, không tự nâng V1 payload thiếu epoch.
3. Writer commit revision 42, ghi outbox.
4. Dispatcher phát event 42.
5. V1.1 invalidates V1/local L1; V2 invalidates V2/local L1 và advance floor.
6. V1.1 strict read và V2 strict read đều đạt contract.
7. V2 canary được dừng, V1.1 tiếp tục phục vụ mà không dùng V2 bytes.

### 18.5. Test event bị trễ và pod bỏ lỡ event

Giữ outbox consumer, commit revision 42, rồi đọc khi cache vẫn revision 41. Strict path phải reject/validate source; preview chỉ stale nếu policy cho phép. Tiếp theo dừng một pod khi event được phát, khởi động lại và xác nhận nó catch up/reconcile trước khi dùng cache local.

### 18.6. Test TOCTOU tại commit

```text
Checkout reads quote revision=41.
Writer commits revision=42.
Checkout attempts order commit with expected revision=41.
Expected: conditional write rejects, or transaction detects conflict.
Order must be requoted/retried or fail safely.
```

Không dừng test ở việc GET cache trả revision đúng; điều quan trọng là order commit có từ chối quote đã cũ hay không.

## 19. Bước 14 — đo lường migration thay vì chỉ nhìn deployment xanh

### 19.1. Metrics tối thiểu

```text
cache_requests_total{app_version,region,tier,outcome}
cache_schema_decode_failures_total{app_version,schema}
cache_schema_mismatch_total{reader_version,writer_schema}
cache_version_mismatch_detected_total{app_version,region}
cache_version_mismatch_rejected_total{app_version,region}
cache_version_mismatch_served_total{domain}
cache_verification_unknown_total{domain,reason}
cache_snapshot_age_seconds{app_version,region}
cache_invalidation_lag_seconds{event_type}
cache_oldest_pending_event_age_seconds
cache_l1_size{app_version}
cache_l1_evictions_total{app_version}
redis_command_duration_seconds{app_version,command}
source_load_total{app_version,dependency}
source_load_duration_seconds{app_version,dependency}
```

Đây là custom metric names minh họa. Định nghĩa rõ counter tăng theo candidate hay request; tránh dùng SKU, tenant ID hoặc full key làm labels vì cardinality và privacy.

### 19.2. So sánh V1.1 và V2 theo cùng traffic cohort

| Chỉ số | V1.1 | V2 | Cách đọc |
| --- | --- | --- | --- |
| L1 hit ratio | Đo riêng | Đo riêng | L1 state khác nhau giữa pods |
| Redis hit ratio | Đo riêng | Đo riêng | Namespace V2 có thể cold |
| Decode error | Theo schema V1 | Theo schema V2 | Tách mismatch và corruption |
| Source QPS | Theo app version | Theo app version | Tổng DB vẫn là gate |
| p95/p99 | Theo endpoint/cohort | Theo endpoint/cohort | Không so traffic mix khác nhau |
| Version reject | Candidate bị từ chối | Candidate bị từ chối | Không phải stale response served |
| Verification unknown | Reference thiếu | Reference thiếu | Coverage giảm phải alert |
| Event lag | Cùng event stream | Cùng event stream | Theo dõi oldest pending age |

### 19.3. PromQL minh họa

Decode error rate trên response attempts:

```promql
sum(rate(cache_schema_decode_failures_total{
  app_version="v2"
}[5m]))
/
clamp_min(
  sum(rate(cache_requests_total{
    app_version="v2"
  }[5m])),
  1e-9
)
```

Source load theo app version:

```promql
sum by (app_version) (
  rate(source_load_total{dependency="pricing-db"}[5m])
)
```

Oldest outbox event age:

```promql
max(cache_oldest_pending_event_age_seconds)
```

Các query cần khớp tên/labels thực tế của exporter. Decode failures per request có thể lớn hơn xác suất request lỗi nếu một request thử nhiều tiers; muốn response impact phải có request-level outcome metric.

### 19.4. Không kết luận “V2 tốt hơn” chỉ vì hit ratio cao

V2 có thể hit 99% nhưng đang phục vụ revision sai; V1.1 có hit thấp hơn nhưng validate authoritative. Đánh giá cùng lúc correctness, freshness coverage, latency, source load và error budget.

### 19.5. Xác nhận metrics không biến mất khi đổi app version

Kiểm tra scrape target, metric names, labels và alert selectors có bắt cả V1.1 lẫn V2. Metric không xuất hiện không có nghĩa lỗi bằng 0. Nếu exporter/label schema đổi, dashboard phải có bridge hoặc panel mới được xác minh trước khi mở canary.

## 20. Bước 15 — fault injection và expected behavior

| Fault | Tiêm lỗi | Expected |
| --- | --- | --- |
| V1 payload sai JSON | Ghi bytes hỏng vào V1 key | Decode error riêng, source fallback bounded |
| V2 schema version lạ | Ghi schemaVersion=3 | V2 từ chối, không parse như V2 |
| V1 key thiếu tenant | Seed payload không có scope | Reject, không dùng default tenant |
| Currency mismatch | V2 key USD chứa payload VND | Reject |
| V2 floor missing | Xóa floor key trong Redis lab | Unknown/reconcile, không publish strict blindly |
| Event duplicate | Phát revision 42 hai lần | Idempotent |
| Event out of order | Phát 43 rồi 42 | Floor không giảm |
| Event delayed | Giữ consumer sau DB commit | Strict path không trả known-bad |
| Pod offline | Dừng một bridge pod khi event phát | Catch-up/reconcile trước strict use |
| Late loader | Pause loader revision 41, commit 42, resume | Conditional publish reject |
| Redis timeout | Drop connection hoặc proxy timeout | Unknown/error, không negative-cache |
| DB slow | Delay authoritative read | Deadline/bulkhead; strict path không fake fresh |
| Redis failover | Thử trên topology tương ứng | Reconnect bounded, floor reconcile |
| L1 cold start | Restart nhiều pod test | Source load vẫn trong budget |
| Rollback | Stop V2 sau khi đã ghi V2 values | V1.1 đọc V1 namespace, không parse V2 bytes |

### 20.1. Fault không nên làm mất dữ liệu ngoài phạm vi

Chỉ dùng Redis lab/test namespace. Không chạy `FLUSHALL` trên shared Redis. Khi test eviction, giới hạn keyspace và cấu hình riêng cho container. Với Testcontainers, cleanup key do test tạo; không giả định context shutdown xóa Redis data.

### 20.2. Redis standalone không thay test Cluster/Sentinel

Lab standalone đủ kiểm tra serializer, TTL, key namespace và script đơn giản. Nếu production dùng Cluster, cần test hash slots, MOVED/ASK, topology refresh và Lua keys cùng slot. Nếu dùng Sentinel, test primary failover/discovery. Không suy topology test từ PING.

## 21. Bước 16 — xử lý các lỗi thực tế trong migration

### 21.1. Decode failures tăng nhưng HTTP 200 vẫn xanh

Có thể V2 bắt lỗi decode rồi fallback DB. Điều đó tránh trả payload sai nhưng tăng source QPS. Tách decode failure, fallback, source load và final response; pause canary nếu capacity không đủ.

### 21.2. V2 hit ratio thấp kéo dài

Kiểm tra key cardinality, prefix mismatch, TTL, key builder, tenant/currency variant, invalidation quá rộng và warm-up quota. Không giảm TTL freshness hoặc bỏ key scope chỉ để tăng hit ratio.

### 21.3. V1.1 vẫn trả revision cũ sau event

Kiểm tra pod nào chưa nhận event, local floor, event consumer offset, V1 payload revision, minRevision token và source authority. Strict path phải reject/reload. Không chỉ DEL Redis rồi đóng incident.

### 21.4. V2 cache value mới nhưng floor cũ

Nếu V2 candidate đến từ authoritative snapshot và floor event lag, value có thể mới hơn known floor. Tuy nhiên, floor thấp không chứng minh value mới nhất. Reader strict phải kiểm tra authority; bounded preview có thể dùng policy đã duyệt.

### 21.5. Rollback làm V1.1 trả dữ liệu cũ

Old namespace có thể đã bỏ lỡ invalidation trong lúc V2 traffic. Reconcile từ outbox/source, kiểm tra revision trước khi trả. Không xem “V1.1 decode thành công” là đủ.

### 21.6. DB overload sau namespace switch

Pause traffic increase, bật admission control, giới hạn distinct-key loads, ưu tiên strict commands theo business policy và giảm/hoãn warm-up preview. Không bật stale-if-error cho strict endpoints như biện pháp chữa cháy.

## 22. Kịch bản lab hoàn chỉnh: thực hiện theo từng checkpoint

### Checkpoint A — baseline V1

1. Khởi động Redis lab và database test.
2. Chạy V1 instance, nạp một giá VND cho tenant-A/SKU-42, revision 41.
3. Gọi API preview nhiều lần để tạo L1/L2 hit.
4. Ghi baseline p95/p99, L1 hit, Redis hit, source QPS và Redis memory.
5. Xác minh key V1 có TTL và payload đúng tenant/currency.

**Pass khi:** V1 đọc đúng dữ liệu, key isolation đúng, metrics xuất hiện. Chưa tuyên bố strict freshness nếu V1 không có guard.

### Checkpoint B — deploy V1.1 bridge

1. Deploy V1.1 trên một phần traffic.
2. Xác nhận V1.1 vẫn đọc được V1 payload.
3. Bật revision guard/read-your-writes token.
4. Phát event revision 42 và xác nhận V1.1 invalidates L1/L2 phù hợp.
5. Dừng một V1.1 pod trong lúc event phát, khởi động lại và kiểm tra catch-up.
6. Drain V1 cũ không có guard.

**Pass khi:** Không còn reader strict unguarded; bridge phân biệt V1 preview với strict read và không tự tạo epoch.

### Checkpoint C — deploy V2 canary

1. Khởi động V2 với keyspace V2 riêng.
2. V2 miss không được promote V1 payload thiếu epoch; phải load authoritative snapshot.
3. Seed/test V2 schemaVersion=2 và kiểm tra currency/revision/epoch.
4. Kiểm thử Lua conditional publish với floor đã tồn tại.
5. Tiêm stale loader và xác nhận candidate thấp hơn floor bị reject.
6. Bật canary cohort nhỏ và quan sát metrics.

**Pass khi:** V2 không đọc nhầm bytes V1, source QPS trong budget, không có wrong scope/version và rollback về V1.1 vẫn khả thi.

### Checkpoint D — mixed-version writes

1. V1.1 writer cập nhật source revision 43 và ghi V1 key.
2. Outbox phát event 43; V2 invalidates V2 key/updates floor.
3. V2 writer cập nhật revision 44 và ghi V2 key.
4. Outbox phát event 44; V1.1 invalidates V1 key/updates local guard.
5. Gửi duplicate/out-of-order events.
6. Kiểm tra mỗi reader chỉ dùng schema nó hiểu và strict path đạt contract.

**Pass khi:** Floor không giảm, namespace không lẫn schema và old/new readers không trả known-bad.

### Checkpoint E — rollback rehearsal

1. Tạo traffic V2 và ghi một số V2 entries.
2. Dừng mở rộng canary, tắt V2 writes.
3. Route về V1.1 bridge.
4. Kiểm tra V1.1 không đọc V2 keyspace và vẫn validate V1 candidate.
5. Reconcile event/floor, theo dõi DB source load.
6. Giữ V2 namespace để điều tra; chỉ cleanup sau khi rollback window kết thúc.

**Pass khi:** App rollback không tạo schema decode error, không phục vụ stale theo contract và DB vẫn trong capacity.

## 23. Bài tập mở rộng và tiêu chí nộp

### Bài tập 1 — additive schema

Tạo V2.1 chỉ thêm field optional `displayLabel`, không đổi semantics V1. Thử same namespace với old reader và new reader.

Yêu cầu:

- Chứng minh V1 bỏ qua field mới an toàn;
- V2.1 đọc payload V1 khi field optional thiếu;
- Field default không được thay đổi business meaning;
- Có byte fixtures từ serializer V1.

### Bài tập 2 — breaking schema

Đổi currency/amount semantics và source epoch. Dùng versioned namespace. Chứng minh V2 không promote V1 value nếu thiếu evidence.

### Bài tập 3 — event lag

Giữ outbox consumer 10 giây trong test. Gửi strict read với minRevision mới hơn cache. Đo reject, source fallback và response outcome.

### Bài tập 4 — late loader

Dùng latch giữ loader revision cũ trước publish. Commit revision mới, advance floor rồi resume loader. Chứng minh Lua/CAS chặn regression.

### Bài tập 5 — cold cache capacity

Tạo một tập hot keys và một tập long-tail. Đo source QPS khi V2 namespace rỗng, sau đó áp single-flight + global bulkhead + warm-up quota. So sánh p99 và DB pool wait.

### Bài tập 6 — rollback sau write

Cho V2 ghi payload V2, rồi route traffic về V1. Chứng minh V1.1 bridge chỉ đọc V1 namespace, strict path vẫn có evidence và V2 data được giữ cho forward-fix.

### Deliverables

| Artifact | Nội dung |
| --- | --- |
| Schema contract | V1/V2 fields, semantics, required/optional |
| Key map | V1/V2/floor keys, tenant/currency scope |
| Compatibility matrix | Producer-reader combinations |
| Rollout plan | Bridge, canary, expansion, retirement |
| Test report | Unit, Redis integration, mixed-version, race/fault |
| Metrics snapshot | Hit/miss, decode, mismatch, source QPS, p95/p99 |
| Rollback record | Kết quả rehearsal và điều kiện không thể rollback |

Không ghi payload production/PII vào deliverables của lab; dùng synthetic fixtures.

## 24. Runbook ngắn cho migration V1 → V2

### 24.1. Khi V2 decode error tăng

```text
Check:
  schemaVersion and actual bytes
  writer app version and cache key namespace
  serializer configuration and DTO field changes
  unknown/missing fields and timestamp/number formats
  whether errors are silently mapped to misses

Action:
  pause canary expansion
  keep V2 strict path from using invalid candidate
  bound source fallback
  retain old namespace for rollback/analysis
```

### 24.2. Khi stale mismatch tăng

```text
Check:
  source epoch/revision
  outbox oldest pending age and consumer lag
  floor state and persistence after failover
  Caffeine local state per pod
  late loader / conditional publish results
  replica lag and authoritative reference

Action:
  reject known-bad candidates
  reconcile floor/events from durable source
  do not reset loadedAt/freshUntil
  verify final response and commit outcome
```

### 24.3. Khi DB source QPS tăng đột biến

```text
Check:
  L1/L2 hit ratios by app version
  namespace coldness and key cardinality
  retry amplification and distinct-key misses
  pool wait, active queries and DB p99
  warm-up concurrency and single-flight effectiveness

Action:
  stop rollout/warm-up increase
  enforce global bulkhead and rate limits
  shed non-critical preview work if approved
  keep strict contract; do not silently serve known-bad
```

### 24.4. Khi rollback

```text
1. Pause V2 traffic increase and stop V2 writes.
2. Route to V1.1 bridge, never to unguarded V1.
3. Reconcile outbox/floor and verify V1 revision.
4. Keep V2 keyspace; do not FLUSHALL.
5. Watch source load while L1/L2 refill.
6. Confirm tenant/currency/version correctness before closing.
```

## 25. Checklist nghiệm thu

### 25.1. Schema và key

- [ ] V1/V2 DTO và schemaVersion được định nghĩa.
- [ ] Field required/optional và semantics migration được review.
- [ ] Tenant, product, currency, environment và region scope không collision.
- [ ] V1 payload thiếu epoch không được tự nâng thành V2 strict.
- [ ] V1/V2 keyspaces tách biệt nếu schema/semantics breaking.
- [ ] Serializer errors được phân loại riêng, không biến thành NOT_FOUND.

### 25.2. Compatibility và rollout

- [ ] V1.1 bridge đã deploy trước khi mở V2 writes.
- [ ] Không còn old reader unguarded trong strict traffic.
- [ ] Producer-reader matrix đã test cho các combinations cần coexist/rollback.
- [ ] Feature flags có owner, default và rollback semantics.
- [ ] Canary đại diện tenant/currency/hot-key cohorts.
- [ ] Gate có correctness, freshness, capacity, performance và telemetry.
- [ ] Compatibility window chưa kết thúc trước rollback decision.

### 25.3. Cache correctness

- [ ] Caffeine L1 và Redis L2 được validate trên mọi read path.
- [ ] Outbox event invalidate đúng V1/V2 variant.
- [ ] Floor tăng đơn điệu trong cùng epoch; duplicate/out-of-order được xử lý.
- [ ] Floor missing/lost được coi là unknown.
- [ ] Conditional publish ngăn stale loader ghi lùi.
- [ ] TTL/loadedAt không reset hard freshness.
- [ ] Strict checkout xác minh tại authoritative commit boundary.

### 25.4. Performance và vận hành

- [ ] Cold namespace source QPS đã được ước lượng/load-test.
- [ ] Single-flight, global bulkhead, rate limit và warm-up quota có giới hạn.
- [ ] Redis memory/eviction, DB pool wait và p95/p99 được theo dõi.
- [ ] Metrics phân biệt decode, mismatch detected/rejected/served/unknown.
- [ ] Test Redis thật; Cluster/Sentinel test riêng khi topology yêu cầu.
- [ ] Rollback đã diễn tập sau khi V2 ghi dữ liệu.
- [ ] Cleanup namespace có scope và source-load budget.

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao không nên ghi payload V2 vào key V1 khi old reader vẫn hoạt động?

**Câu 2.** Khi nào có thể dùng cùng namespace với additive schema?

**Câu 3.** Vì sao V2 không được tự điền sourceEpoch khi đọc V1 payload?

**Câu 4.** V1.1 compatibility bridge giải quyết vấn đề gì?

**Câu 5.** Tại sao phải drain V1 unguarded trước khi cho V2 writes?

**Câu 6.** Redis DEL có xóa Caffeine trên mọi pod không?

**Câu 7.** Vì sao outbox event không thay strict read guard?

**Câu 8.** Revision floor là latest hay lower bound đã biết?

**Câu 9.** Vì sao Lua conditional publish cần floor và cache key cùng hash slot trên Redis Cluster?

**Câu 10.** Return -1 trong script minh họa có nghĩa gì?

**Câu 11.** Vì sao script từ chối candidate khi floor không tồn tại?

**Câu 12.** Khi nào V2 có thể fallback đọc V1?

**Câu 13.** Vì sao V1 payload có revision nhưng vẫn thiếu evidence để strict V2 dùng?

**Câu 14.** Vì sao V2 cache key cần currency?

**Câu 15.** loadedAt có thay thế sourceCommittedAt không?

**Câu 16.** V2 freshUntil nên tính từ lúc nào trong lab?

**Câu 17.** Vì sao cache hit ratio cao không chứng minh migration thành công?

**Câu 18.** Nếu V2 namespace cold, source QPS thay đổi ra sao?

**Câu 19.** Single-flight có đủ để giới hạn hàng nghìn distinct-key misses không?

**Câu 20.** Vì sao warm-up phải có quota?

**Câu 21.** Vì sao rollback V2 về V1 không thể chỉ đổi container image?

**Câu 22.** V2 keyspace có nên bị xóa ngay khi rollback không?

**Câu 23.** Tại sao test Redis standalone không chứng minh Redis Cluster script behavior?

**Câu 24.** Làm sao test old reader/new writer compatibility?

**Câu 25.** Nếu V1.1 miss event khi offline, phải làm gì trước khi dùng local cache?

**Câu 26.** Một event revision 43 đến trước 42. Floor cần giữ gì?

**Câu 27.** Vì sao checkout phải validate quote revision tại commit?

**Câu 28.** Decode failure tăng nhưng HTTP 200 không đổi. Có thể mở rộng canary ngay không?

**Câu 29.** Vì sao cần theo dõi oldest pending event age bên cạnh event lag histogram?

**Câu 30.** Điều kiện nào cho phép kết thúc rollback window và cleanup V1 namespace?

### Đáp án gợi ý

1. V1 parser/semantics có thể không hiểu V2 bytes hoặc field mới; có thể decode lỗi hay silently ignore field quan trọng.
2. Khi field mới thực sự optional/additive, old reader bỏ qua an toàn và semantics cũ không đổi; vẫn cần byte-level compatibility tests.
3. Epoch xác định source generation; tự gán mặc định có thể làm so sánh revision sai giữa các generation.
4. Bổ sung revision/event guard và catch-up trước khi V2 writes cùng chạy với old readers.
5. V1 cũ có thể trả cache hit mà không kiểm chứng, nên event bất đồng bộ không bảo vệ strict path.
6. Không; Caffeine là local state riêng của mỗi JVM.
7. Outbox delivery bất đồng bộ; request có thể đến trước khi consumer áp invalidation.
8. Lower bound đã biết, không phải authoritative latest.
9. Redis Cluster chỉ chạy multi-key script khi các keys cùng slot.
10. Floor không tồn tại/không đủ evidence; caller phải reconcile, không publish candidate strict.
11. Vì không biết candidate có thấp hơn một revision đã commit nhưng floor bị mất hay không.
12. Khi scope, units, semantics, epoch và freshness đều được xác minh; nếu thiếu evidence, strict path reload source.
13. Revision không cho biết epoch và freshness timestamps; nó có thể thuộc generation khác hoặc quá hạn.
14. Cùng SKU có thể có giá khác nhau theo currency; thiếu currency có thể trộn variants.
15. Không; loadedAt là thời điểm nạp, sourceCommittedAt là thời điểm nguồn commit snapshot.
16. Tính từ sourceCommittedAt theo policy, không reset từ lúc migration.
17. Hit ratio không đo tenant/currency correctness, revision, freshness hay authorization.
18. L2 hit về 0, nên L1 misses rơi xuống source; QPS có thể tăng nhiều lần.
19. Không; single-flight gom cùng key, cần global bulkhead/rate limit cho distinct keys.
20. Để warm-up không chiếm hết DB headroom và gây overload.
21. V1 có thể không đọc V2 schema/key; old namespace có thể stale và L1 state riêng.
22. Không; giữ trong rollback window/điều tra, cleanup sau khi ownership và source budget được xác nhận.
23. Standalone không có hash-slot routing/redirects/topology behavior của Cluster.
24. Chạy V1.1/V2 instances thật hoặc contract fixtures old writer/new reader, new writer/old reader theo coexistence cần hỗ trợ.
25. Replay/reconcile event/floor và xác minh strict path trước khi dùng local candidate.
26. Giữ floor 43; không hạ về 42.
27. Writer khác có thể thay đổi sau cache read; commit phải reject quote/revision cũ.
28. Không. Fallback DB có thể che lỗi decode nhưng làm source overload; pause và kiểm tra capacity/compatibility.
29. Histogram chỉ có event đã apply; pending backlog có thể tăng mà histogram không có mẫu mới.
30. V2 ổn định qua rollback window, không còn old readers, metrics/correctness đạt, rollback không còn cần và cleanup được giới hạn.

## 27. Kết quả mong đợi và nguyên tắc kết thúc migration

Một migration hoàn tất khi:

1. V2 schema và key namespace được dùng nhất quán trên toàn bộ traffic đã cutover.
2. Không còn V1 reader unguarded hoặc writer có thể ghi schema cũ vào V2 keyspace.
3. V1.1 compatibility window đã kết thúc theo quyết định có owner; rollback path không còn phụ thuộc V1 namespace.
4. Outbox/floor/invalidation đã được reconcile; không còn event backlog vượt budget.
5. V2 reader kiểm tra scope, schema, epoch, revision và hard freshness trên đúng read paths.
6. Checkout/critical command xác minh quote/revision tại transaction boundary.
7. Source QPS, Redis memory, L1/L2 hit, p95/p99 và error rates ổn định qua workload/TTL cycles quan trọng.
8. Old keys được cleanup có quota sau khi xác nhận không còn reader cần chúng.

```mermaid
flowchart TD
    A["V1 baseline"] --> B["V1.1 bridge everywhere"]
    B --> C["Drain unguarded V1"]
    C --> D["V2 canary: separate schema/keyspace"]
    D --> E{"Correctness + freshness + capacity pass?"}
    E -->|No| F["Pause and rollback to V1.1"]
    E -->|Yes| G["Progressive V2 rollout"]
    G --> H["Observe through rollback window"]
    H --> I{"All readers/writers V2 and gates stable?"}
    I -->|No| F
    I -->|Yes| J["Retire V1.1 compatibility"]
    J --> K["Selective old-key cleanup"]
```

Không kết thúc migration chỉ vì tất cả pods V2 đã Ready. Cần xác nhận keyspace, event delivery, source capacity và response semantics sau khi cache đã trải qua các chu kỳ thực tế.

**Nguyên tắc cốt lõi:** Khi hai phiên bản cùng chạy với hai lược đồ cache khác nhau, hãy tách schema/keyspace nếu semantics breaking, đưa compatibility bridge vào trước để bảo vệ old readers, phối hợp invalidation cho mọi namespace, và kiểm chứng revision ở nơi nghiệp vụ cần. Rolling deployment chỉ an toàn khi từng producer-reader combination được hỗ trợ hoặc bị chặn có chủ đích; rollback chỉ khả thi khi old reader không bị buộc parse bytes mới và dữ liệu cũ vẫn được xác minh trước khi phục vụ.
