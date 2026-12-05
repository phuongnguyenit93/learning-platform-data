# Kiểm thử tuần tự hóa và tương thích giữa các phiên bản

> **Chương:** Kiểm thử  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Kiểm tra dữ liệu cache khi chuyển đổi object ↔ bytes và khi nhiều phiên bản ứng dụng cùng đọc/ghi dữ liệu trong Caffeine, Redis, Spring Cache hoặc các tầng cache phân tán. Bảo đảm giảm độ trễ/tải nguồn mà không hy sinh tính đúng đắn, độ mới, quyền truy cập và khả năng triển khai/rollback.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định ranh giới tuần tự hóa trong cache L1/Caffeine, Redis L2, Spring Cache và HTTP/CDN, phân biệt wire format với object trong JVM.
2. Giải thích **backward compatibility**, **forward compatibility** và ma trận old/new reader–writer trong rolling deployment.
3. Thiết kế cache envelope rõ phiên bản schema, projection, tenant scope, source revision, generation, thời gian sống và payload.
4. Kiểm thử thêm/xóa/đổi tên field, thay đổi kiểu dữ liệu, enum, nullability, default values, timestamp, số lớn, định dạng nhị phân và schema version.
5. Dùng **golden fixtures** để bảo đảm mọi reader của bản ứng dụng còn hoạt động đọc được các payload hợp lệ do writers tạo ra.
6. Thực hành unit/contract tests với Jackson/Java, Redis bytes và Spring Boot integration tests, không chỉ serialize rồi deserialize bằng cùng phiên bản.
7. Thiết kế migration/rollback: schema-in-value, key namespace versioning, dual-read, shadow-read, dual-write có giới hạn và kế hoạch loại bỏ legacy values.
8. Kiểm tra invalidation, TTL/eviction, concurrent loaders, source revisions và old writers không ghi lùi cache sau release mới.
9. Đánh giá failure modes: payload hỏng, enum mới, unknown subtype, serializer mismatch, class rename, security deserialization và cache poisoning.
10. Đo tỷ lệ lỗi decode, fallback source, cache hit/miss theo schema, Redis memory/p99, startup warm-up và DB QPS trong mixed-version traffic.
11. Xây dựng release gates, runbook và checklist cho một thay đổi cache schema được triển khai an toàn.

## 1. Vì sao serialization là một phần của tính đúng đắn cache?

Ở một ứng dụng Java, object có thể tồn tại trong heap dưới dạng `ProductSummary`. Redis không lưu object Java đó theo cách Caffeine thường làm: nó lưu bytes (hoặc các kiểu dữ liệu Redis có biểu diễn bytes bên trong). Ứng dụng phải **mã hóa** object thành wire representation và **giải mã** representation đó về kiểu mà business code chờ đợi.

```mermaid
flowchart LR
    A["Spring service V1/V2"] --> B["Caffeine L1 object"]
    A --> E["Codec / serializer"]
    E --> R[("Redis L2 bytes")]
    R --> D["Codec / deserializer"]
    D --> C["DTO + validate + source revision"]
    C --> A
```

Một cache hit chỉ có ích nếu bytes được chuyển thành **đúng kiểu và đúng ý nghĩa**.

Ví dụ: writer V1 lưu `priceCents=129900` (số nguyên tính theo cents), writer V2 đổi sang `price=1299.00` (decimal tính theo đơn vị tiền). Nếu V2 đọc bytes V1 rồi diễn giải `129900` là số tiền nguyên, codec có thể không báo lỗi nhưng giá hiển thị sai gấp 100 lần.

**Serialize thành công không chứng minh dữ liệu đúng.** Kiểm thử cần kiểm cả hình dạng bytes, semantics và business invariants sau decode.

## 2. Đường đi cache và ranh giới nào cần test?

| Tầng | Dạng value phổ biến | Ranh giới tương thích |
| --- | --- | --- |
| Caffeine L1 | Java object trong heap | Class/immutability/thread safety, loader và schema khi pod chạy |
| Redis L2 | Bytes JSON/CBOR/Protobuf/Java serialization | Giữa writers/readers của nhiều pods hoặc ngôn ngữ |
| Spring Cache abstraction | Tùy CacheManager và provider | Caching proxy, key/value serializer, null handling, store semantics |
| Local disk/persistent cache | Bytes trong file/snapshot | Giữa process restarts và versions |
| CDN/HTTP cache | Status, headers, body/representation | Content-Type, ETag, Vary, schema/API version |
| Async invalidation/event | Message bytes | Event schema compatibility, ordering/generation |
| DB/source | Schema và revision có thẩm quyền | Business migration, read replica lag |

### Caffeine có “không cần test serialization” không?

Caffeine mặc định lưu reference tới key/value object ngay trong một JVM, không bắt buộc JSON/byte codec. Tuy nhiên:

- L1 có thể được populate từ Redis decode.
- Object mutable bị thread khác sửa làm dữ liệu cache sai.
- Value type có thể thay trong rolling deployment; mỗi pod có class phiên bản khác nhau.
- Caffeine loader/async refresh có thể đọc DB version mới/khác.
- L1 phải được clear/version-switched sau schema change nếu không còn phù hợp.
- Nếu tự cấu hình value transform/serialization/persistence, L1 có thêm byte boundary.

**Không suy một unit test Caffeine map HIT chứng minh Redis wire compatibility.**

## 3. Một ví dụ thay đổi schema thực tế

Ban đầu public catalog DTO V1:

```java
public record ProductV1(
    String productId,
    String title,
    long priceCents
) {}
```

Writer V1 lưu Redis JSON:

```json
{
  "productId": "p17",
  "title": "Bàn phím",
  "priceCents": 129900
}
```

Ở V2, đội phát triển thêm currency và trạng thái bán:

```java
public record ProductV2(
    String productId,
    String title,
    long priceCents,
    String currency,
    boolean purchasable
) {}
```

Nếu V2 reader chấp nhận thiếu `currency`/`purchasable` và default phù hợp, nó **có thể** đọc V1. Nhưng liệu default `purchasable=false` có đúng? Nếu sản phẩm thực sự được bán, một default primitive false có thể khiến user không thể mua hàng. Nếu chọn mặc định true có thể làm hàng bị ngừng bán lại được mua.

Bởi vậy test cần hỏi:

1. Có giải mã được không?
2. Field thiếu có default hợp lệ về nghiệp vụ không?
3. Có biết schema version để migrate hay reject không?
4. Nguồn DB revision đã đổi nhưng Redis value cũ còn TTL không?
5. Old pods có đọc được V2 bytes nếu rollback không?

## 4. Backward compatibility và forward compatibility

Định nghĩa theo **reader–writer**:

- **Backward-compatible reader:** Reader mới đọc được payload do writer cũ ghi.
- **Forward-compatible reader:** Reader cũ đọc được payload do writer mới ghi, trong phạm vi hợp đồng.
- **Full compatibility:** Hai chiều hoạt động cho những thay đổi được cho phép.

Bảng kiểm:

| Writer bytes | Reader cũ V1 | Reader mới V2 |
| --- | --- | --- |
| Writer V1 | **V1→V1:** phải hoạt động | **V1→V2:** backward |
| Writer V2 | **V2→V1:** forward | **V2→V2:** phải hoạt động |

Một round-trip:

```text
V2 encode -> V2 decode -> same object
```

chỉ test ô cuối, **không** test backward/forward compatibility. Rolling deployment thường cần cả V1→V2 và V2→V1 vì cũ/mới chạy đồng thời.

### Tương thích về cú pháp và ý nghĩa

Một JSON reader có thể bỏ qua trường không biết, nên V1 đọc được V2 syntax. Nhưng nếu V2 thay `visibility` từ PUBLIC/PRIVATE thành PUBLIC/TEAM/PRIVATE, V1 có thể hiểu thiếu TEAM như PUBLIC hoặc throw exception. **Tương thích syntax không đồng nghĩa tương thích policy/security.**

## 5. Rolling deployment thực sự tạo ra những luồng nào?

Giả sử 10 Spring Boot pods đang chạy V1. Deployment V2 bắt đầu:

```text
t0: 10 pods V1; Redis chứa V1 values.
t1: 7 pods V1 + 3 pods V2.
t2: V2 writer populate Redis V2 payload.
t3: Một V1 reader nhận Redis V2 HIT.
t4: Deployment rollback về 10 pods V1.
t5: Redis vẫn còn V2 bytes tới TTL hoặc purge.
```

Ngay cả khi tại t1 V2 đọc được V1 values, rollback ở t4 có thể thất bại nếu V1 không đọc được V2.

### Ba đường tương thích

1. **Mixed traffic:** Old reader phải hiểu new value nếu dùng chung key.
2. **Rollback:** Old binary được redeploy phải xử lý cache bytes do new version để lại.
3. **Delayed work:** Old async workers/consumer/loader có thể ghi format cũ sau khi API pods đã nâng cấp.

**Deploy “100% V2” không đồng nghĩa mọi V1 writer đã biến mất**: batch jobs, retry queues, scheduled tasks và long-lived workers có thể còn chạy.

## 6. Chiến lược schema version trong value envelope

Một cache envelope minh họa:

```json
{
  "envelopeVersion": 1,
  "payloadSchemaVersion": 2,
  "projectionType": "PRODUCT_SUMMARY",
  "tenantScope": "t42",
  "entityId": "p17",
  "sourceRevision": 248,
  "cacheGeneration": 6,
  "producedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:05:00Z",
  "payload": {
    "productId": "p17",
    "title": "Bàn phím",
    "priceCents": 129900,
    "currency": "VND",
    "purchasable": true
  }
}
```

Các field phục vụ mục đích khác nhau:

| Field | Bảo vệ vấn đề gì? |
| --- | --- |
| `envelopeVersion` | Hình dạng metadata envelope |
| `payloadSchemaVersion` | Dạng/semantics của payload |
| `projectionType` | Không deserialize product thành user/private DTO |
| `tenantScope` | Không tái dùng value ở tenant khác |
| `entityId` | Guard value/key identity |
| `sourceRevision` | Không phục vụ/ghi lùi nguồn |
| `cacheGeneration` | Namespace/invalidation epoch |
| `producedAt` | Debug/age nếu clock đáng tin |
| `validUntil` | Hard expiry theo policy đã định |
| `payload` | DTO allowlisted, không phải JPA entity |

**Envelope không tự xác thực quyền truy cập**; reader vẫn phải kiểm authorization, consistency/version floor và key scope từ nguồn tin cậy. Metadata từ Redis bytes có thể bị sai/hỏng, phải validate chứ không tin mù.

## 7. Version trong key và version trong value không thay thế nhau

Ví dụ key có namespace:

```text
cache:prod:t42:productSummary:schemaV2:p17
```

Lợi ích:

- V1 và V2 không va chạm bytes khi format không tương thích.
- Có thể canary V2 mà không phá V1.
- Dễ rollback V1 nếu V1 namespace còn hợp lệ.
- Xóa legacy keys tự nhiên bằng TTL.

Nhược điểm:

- Key cardinality/memory tăng trong giai đoạn dual versions.
- Cache cold theo namespace mới → DB QPS tăng.
- V1 data có thể stale dù key riêng; không tự giải quyết invalidation.
- Nhiều versions/tenants/regions dễ làm keys dài và số entries lớn.

Value schema version vẫn có ích để validate payload. Ngược lại **chỉ version trong value** nhưng dùng chung Redis key có thể khiến old reader crash trước khi biết/diễn giải version.

### Khuyến nghị quyết định

- **Thay đổi tương thích hai chiều**: có thể giữ key chung khi test chứng minh.
- **Thay đổi không tương thích**: dùng namespace/key version tách biệt hoặc áp một giao thức migration nghiêm ngặt.
- **Thay đổi permission/visibility**: cần authorization/source revision policy riêng, không dùng schema version làm security revision.

## 8. Phân loại thay đổi schema để viết test

| Thay đổi | Rủi ro | Loại kiểm thử |
| --- | --- | --- |
| Thêm optional field | Reader cũ không hiểu; reader mới thấy thiếu | Forward/backward + defaults |
| Thêm required field | Reader mới không thể dùng payload cũ | Migration/compatibility |
| Xóa field | Reader cũ phụ thuộc field đã mất | Forward compatibility |
| Đổi tên field | Tương đương xóa + thêm nếu không alias | Migration/golden fixture |
| Đổi `long` thành `String` | Type mismatch | Negative + semantic tests |
| Đổi đơn vị `cents` → `money` | Có thể decode vẫn sai | Domain invariants |
| Thêm enum value | Reader cũ có thể throw/default sai | Unknown enum tests |
| Thêm union/subtype | Old polymorphic reader không biết | Reject/compatibility tests |
| Null trở thành hợp lệ | NPE/unexpected logic | Nullability matrix |
| Thiếu field có default primitive | Default 0/false có thể sai nghĩa | Explicit default tests |
| Đổi timestamp millis ↔ seconds | Số hợp lệ nhưng lệch 1.000 lần | Unit/boundary tests |
| Chuyển JSON→Protobuf | Reader cũ không decode bytes | Versioned namespace rollout |
| Đổi serializer config | Cache còn bytes cũ | Binary fixtures/rolling deploy |
| Đổi key codec | Old/new pods miss hoặc collision | Key contract tests |
| Thêm field riêng tư | Vô tình lộ qua dynamic serializers | Projection/security tests |

**Mỗi thay đổi cần được phân loại theo tính đọc được và tính đúng nghĩa**, không chỉ “JSON vẫn parse được”.

## 9. Quy tắc thiết kế DTO để tương thích bền

- Dùng **allowlisted immutable DTOs**, không cache JPA entity động.
- Giữ field names và units ổn định trong một schema version.
- Dùng logical IDs rõ, tránh phụ thuộc class/package Java.
- Khai báo nullability/default strategy; phân biệt missing và explicit null.
- Lưu timezone/epoch unit rõ, ưu tiên ISO-8601 hoặc epoch millis có schema.
- Với số tiền: integer minor units kèm currency/scale, không dùng binary floating point mơ hồ.
- Không reuse protobuf field number với nghĩa khác.
- Tách enum wire values khỏi Java ordinal.
- Không đổi list thành object hoặc object thành scalar trong cùng version mà không migrate.
- Không đẩy full entity với password/PII chỉ vì serializer tự động có thể serialize.

Một JSON document hợp lệ về cú pháp có thể **sai business contract**. Vì vậy validator sau deserialize phải kiểm tenant, entity, revision, projection, required fields, ranges và schemaVersion.

## 10. Lưu dấu vết version producer nhưng không tin để cấp quyền

Một số teams thêm:

```json
{
  "producerAppVersion": "catalog-api-2.7.0",
  "schemaVersion": 2,
  "sourceRevision": 248
}
```

Producer app version hữu ích cho phân tích rolling deployment, nhưng:

- Không nên để reader parse theo semver ứng dụng thay vì schema contract.
- Một binary hotfix có thể giữ schema y nguyên.
- Hai services có thể cùng viết schema version nhưng khác build.
- Không dùng raw build hash làm Prometheus label cho mọi requests.
- Header đến từ cached bytes không phải security proof.
- Khi source revision không đủ mới, schema đúng vẫn không được trả.

**Schema version giải thích format; source revision giải thích độ mới; policy generation giải thích quyền/scope.** Không dùng một con số chung cho ba mục đích.


## 11. Java/Jackson: tại sao round-trip test chưa đủ?

Một unit test thường thấy:

```java
ProductV2 original = new ProductV2(
    "p17", "Bàn phím", 129900L, "VND", true);

byte[] bytes = mapper.writeValueAsBytes(original);
ProductV2 restored = mapper.readValue(bytes, ProductV2.class);

assertEquals(original, restored);
```

Test này hữu ích để bắt lỗi codec V2 cơ bản, nhưng chỉ kiểm **writer V2 → reader V2**. Nó không phát hiện:

- V2 reader có đọc được bytes V1 từ Redis cũ?
- V1 reader còn chạy trong rolling deploy có đọc V2 bytes không?
- Field mới có default an toàn?
- Mã hóa V2 có lộ field nhạy cảm mới thêm vào object?
- Cached bytes bị cắt/truncated hoặc value không thuộc region?
- Format mà Redis serializer thực dùng có giống Jackson trong unit test?
- Một caller khác ngôn ngữ có hiểu số/timestamp?
- Value hợp schema nhưng source revision hoặc tenant sai?

Phải kết hợp **round-trip, golden fixture, cross-version matrix và domain correctness assertions**.

## 12. Golden fixtures: mẫu bytes cố định, không tự sinh cùng encoder

**Golden fixture** là payload đã được writer phiên bản cụ thể tạo hoặc được phê duyệt để đại diện đúng format thực tế và giữ cố định trong tests.

Ví dụ fixture V1:

```json
{
  "schemaVersion": 1,
  "payload": {
    "productId": "p17",
    "title": "Bàn phím",
    "priceCents": 129900
  }
}
```

V2:

```json
{
  "schemaVersion": 2,
  "payload": {
    "productId": "p17",
    "title": "Bàn phím",
    "priceCents": 129900,
    "currency": "VND",
    "purchasable": true
  }
}
```

Các tests đọc **fixture V1 bằng decoder V2**, rồi assert domain value. Không chạy `encodeV1` trong cùng test để sinh fixture tức thời, vì một lỗi sửa chung encoder và decoder có thể khiến round-trip vẫn xanh.

### Version fixture cần quản lý như một hợp đồng

- Có nguồn gốc: generated by producer V1.8, serializer/config và schema.
- Có checksum và review khi cố ý cập nhật.
- Có fixtures cho optional/missing/null/unknown fields và edge cases.
- Không chứa PII, tokens, secrets hay production cache dumps không được phê duyệt.
- Không tự sửa golden fixture cho vừa code mới khi lẽ ra code mới phải hỗ trợ old data.
- Có expiry/deprecation policy tương ứng thời gian V1 values còn được đọc.
- Với binary serializer, lưu bytes thực, không chỉ JSON pretty-print.

**Golden test thất bại là tín hiệu phải xem compatibility contract**, không phải chỉ là snapshot cần “approve all”.

## 13. Thiết kế decoder có kiểm tra schema version tường minh

Một decoder nên:

1. Xác định container/wire format và envelope schema.
2. Validate metadata trước khi dùng payload.
3. Chỉ chấp nhận những version có migration/decoder đã hỗ trợ.
4. Chuyển về canonical DTO mà business layer hiểu.
5. Validate business invariants.
6. Trả typed cache decode result thay vì dùng `null` cho mọi lỗi.
7. Không cho unknown class/type được nạp động từ payload.
8. Không coi decode được thành công là authorization thành công.

```text
Redis GET bytes
  -> parse wire representation
  -> read supported schemaVersion
  -> validate region + tenant + entity + projection
  -> decode schema-specific payload
  -> normalize into current DTO
  -> validate domain invariants
  -> check sourceRevision / policyGeneration
  -> allow caller to use value
```

Nếu decoder V2 hỗ trợ V1, nó có thể dịch V1→canonical V2 theo một rule đã được review. Nhưng không nên tự tạo default cho currency/permission nếu historical contract không cho phép.

## 14. Ví dụ Java: codec đọc V1/V2 mà không đoán dữ liệu

Code minh họa Java 17, Jackson tree API. Ở **V1**, hệ thống chỉ có VND (đây là giả định được ghi trong historical contract). V2 bổ sung field currency.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.Objects;

record CanonicalPrice(
    String productId, long minorUnits, String currency
) {
    public CanonicalPrice {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("missing product ID");
        }
        if (minorUnits < 0 || minorUnits > 100_000_000_000L) {
            throw new IllegalArgumentException("out-of-range price");
        }
        if (!"VND".equals(currency) && !"USD".equals(currency)) {
            throw new IllegalArgumentException("unsupported currency");
        }
    }
}

public final class PriceCacheCodec {
    private final ObjectMapper json = new ObjectMapper();

    public CanonicalPrice decode(byte[] bytes) throws IOException {
        Objects.requireNonNull(bytes, "bytes");
        JsonNode root = json.readTree(bytes);
        if (root == null || !root.isObject()) {
            throw new IOException("expected JSON object");
        }

        JsonNode version = root.get("schemaVersion");
        JsonNode payload = root.get("payload");
        if (version == null || !version.isInt()
                || payload == null || !payload.isObject()) {
            throw new IOException("invalid envelope");
        }

        JsonNode idNode = payload.get("productId");
        JsonNode amount = payload.get("priceCents");
        if (idNode == null || !idNode.isTextual()
                || amount == null || !amount.isIntegralNumber()
                || !amount.canConvertToLong()) {
            throw new IOException("required fields invalid");
        }

        String currency;
        if (version.intValue() == 1) {
            // Chỉ an toàn vì V1 contract CHẮC CHẮN dùng VND.
            currency = "VND";
        } else if (version.intValue() == 2) {
            JsonNode c = payload.get("currency");
            if (c == null || !c.isTextual()) {
                throw new IOException("currency required in V2");
            }
            currency = c.textValue();
        } else {
            throw new IOException("unsupported schema version");
        }

        return new CanonicalPrice(
            idNode.textValue(), amount.longValue(), currency);
    }
}
```

Đây là ví dụ tối thiểu của phần **payload conversion**, chưa kiểm `tenantScope`, source revision, schema envelope đầy đủ, size limit, authentication hay Redis command timeout. Một codec production nên có **typed error result/code** và reject khi bytes vượt giới hạn. Thử nghiệm V1 contract phải chứng minh default VND thực sự đúng; nếu có nhiều currencies, V1→V2 phải reload source thay vì đoán.

### Một lựa chọn thay thế cho kiểu rõ

Sử dụng `@JsonCreator`/typed DTO theo từng version, sau đó map sang canonical type. Ưu điểm là JSON contract explicit; cần bảo đảm ObjectMapper settings, nullability và unknown fields được test, không nhờ global lenient config che lỗi.

## 15. Unit test đọc fixture V1 bằng decoder V2

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

final class PriceCacheCodecTest {
    private final PriceCacheCodec codec = new PriceCacheCodec();

    @Test
    void readsHistoricalV1FixtureWithDocumentedCurrency() throws Exception {
        String oldJson = """
            {
              "schemaVersion": 1,
              "payload": {
                "productId": "p17",
                "priceCents": 129900
              }
            }
            """;

        CanonicalPrice actual = codec.decode(
            oldJson.getBytes(StandardCharsets.UTF_8));

        assertEquals("p17", actual.productId());
        assertEquals(129900L, actual.minorUnits());
        assertEquals("VND", actual.currency());
    }

    @Test
    void rejectsUnknownFutureVersion() {
        byte[] bytes = """
            {"schemaVersion": 999,
             "payload": {"productId": "p17", "priceCents": 5}}
            """.getBytes(StandardCharsets.UTF_8);

        assertThrows(java.io.IOException.class,
                     () -> codec.decode(bytes));
    }

    @Test
    void rejectsMissingPriceInsteadOfSilentlyUsingZero() {
        byte[] bytes = """
            {"schemaVersion": 1,
             "payload": {"productId": "p17"}}
            """.getBytes(StandardCharsets.UTF_8);

        assertThrows(java.io.IOException.class,
                     () -> codec.decode(bytes));
    }
}
```

Code này giả định chạy với JUnit 5, Java 17 và Jackson dependencies phù hợp. Trong dự án thực, golden fixtures nên nằm dưới resources và được lưu từ writer release cũ, thay vì chỉ có inline string như ví dụ.

### Vì sao phải test thiếu giá tiền?

Một code như `payload.path("priceCents").asLong()` có thể trả 0 khi field không có hoặc không chuyển đổi được. Khi ấy cache hit “thành công” nhưng response trả miễn phí. Đọc field theo kiểu và validate chính xác giúp tránh silent corruption.

## 16. Writer V2 có giữ được forward compatibility không?

Nếu writer V2 tạo:

```json
{
  "productId": "p17",
  "priceCents": 129900,
  "currency": "VND"
}
```

Old reader V1 có hai khả năng:

- **Strict unknown field:** ném exception khi thấy `currency` lạ.
- **Ignore unknown fields:** có thể đọc thành công nếu field cũ vẫn đúng nghĩa.

Ví dụ với Jackson DTO:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public record ProductWireV1(
    String productId,
    long priceCents
) {}
```

Annotation giúp bỏ qua field JSON không biết **trên type đó**, nhưng không làm V1 tự biết currency khác VND. Nếu V2 bắt đầu ghi sản phẩm USD và V1 vẫn mặc định hiển thị VND, forward compatibility **bị vi phạm về business semantics**, dù deserialize xanh.

### Cách an toàn hơn khi đổi semantics

- Dùng namespace schemaV2 không chia sẻ với reader V1.
- Hoặc viết V2 producer theo “compatibility mode” không ghi semantics V1 không hiểu khi V1 pods còn chạy.
- Hoặc deploy V1-compat reader trước, rồi mới bật V2 writer qua feature flag.
- Bắt buộc có rollback plan đối với bytes V2 đã được tạo.

**Không coi `ignoreUnknown=true` là bảo đảm forward compatibility toàn diện.**

## 17. Unknown enum, aliases và sự khác biệt giữa string và ordinal

Ví dụ V1:

```java
enum AvailabilityV1 { ACTIVE, INACTIVE }
```

V2:

```java
enum AvailabilityV2 { ACTIVE, PAUSED, INACTIVE }
```

Nếu V1 reader nhận `"PAUSED"`, mặc định có thể throw. Có các cách:

- Reject cached value + source reload trong budget, không trả business default sai.
- Dùng `UNKNOWN` sentinel chỉ khi các consumers biết cách fail-safe (ví dụ không cho checkout).
- Tách key schema version khi old readers không hỗ trợ.
- Thêm compatibility reader trước khi writer bắt đầu ghi enum mới.

**Không serialize enum bằng ordinal**, vì thêm/reorder enum constants có thể làm số 1 đổi nghĩa mà decoder không báo lỗi.

### Kiểm thử

1. V1 reader gặp enum mới từ writer V2.
2. V2 reader gặp enum cũ và values đã deprecated.
3. Missing/null enum có bị chuyển thành default dangerous?
4. Unknown casing, whitespace và locale.
5. Enum dùng cho quyền/visibility thì fail-closed, không mặc định PUBLIC/ALLOW.
6. Một fallback source có làm source QPS bùng nổ khi tất cả keys chứa enum mới?

## 18. Null vs missing vs empty: ba trạng thái khác nhau

Với JSON:

```json
{}
```

khác:

```json
{"phoneNumber": null}
```

và:

```json
{"phoneNumber": ""}
```

Tùy domain:

- **Missing:** producer version cũ chưa biết field.
- **Null:** producer biết field, nhưng không có giá trị.
- **Empty string:** business có thể coi là dữ liệu sai, hoặc value hợp lệ theo contract.

Nếu cache DTO chứa nhiều field private/public, việc thêm `null` có thể làm projection logic trả fields vượt scope khi code gọi fallback từ entity khác. Cần test per-data-class, không chỉ null parsing.

### Java records và default primitives

Một record constructor nhận `boolean isVisible` có thể nhận false khi field không có trong JSON, tùy Jackson binding/config. Nếu false hay true đều có hậu quả bảo mật/khả dụng, hãy dùng field presence-aware decoder hoặc wrapper type và validate explicit.

**Unknown không được tự biến thành ALLOW, PUBLIC hay FREE**.

## 19. Kiểm tra số lớn, tiền tệ và đơn vị thời gian

JSON number có thể vượt phạm vi an toàn của JavaScript `Number` (số nguyên lớn hơn \(2^{53}-1\)). Nhiều ngôn ngữ/clients diễn giải integer/decimal khác nhau. Các failure cases:

| Dữ liệu | Lỗi chuyển đổi | Test |
| --- | --- | --- |
| 64-bit entity ID | JS mất precision | Cross-language golden fixture |
| Giá tiền decimal | Floating-point rounding | Minor units/BigDecimal validation |
| `priceCents` → `priceDollars` | Nhầm đơn vị x100 | Domain invariant/semantic migration |
| Epoch seconds ↔ millis | Lệch thời gian x1000 | Unit/clock-boundary test |
| UTC timestamp ↔ local time | DST/timezone mismatch | Time-zone matrix |
| TTL âm/zero | Entry expire ngay hoặc lưu sai | Boundary handling |
| `validUntil` | Đồng hồ producer lệch | Clock-skew/max-staleness test |
| `NaN`/`Infinity` | Không phải JSON number chuẩn | Reject malformed values |
| Negative price/overflow | Business corruption | Range/overflow tests |

### Ví dụ timestamp

```text
createdAtEpochSeconds = 1796439600
createdAtEpochMillis  = 1796439600000
```

Hai giá trị đều số nguyên hợp lệ. Nếu decoder không đọc unit từ schema, timestamp có thể lệch hàng chục năm. Những số này là ví dụ minh họa, không cần dùng làm mốc thời gian thực của ứng dụng.

## 20. Binary format: Protobuf, Avro, CBOR và Java native serialization

| Format | Ưu điểm | Rủi ro/điểm test |
| --- | --- | --- |
| JSON | Dễ inspect, nhiều ngôn ngữ | Field names/defaults/number precision, payload size |
| CBOR | Binary compact, JSON-like data model | Codec/config/version; không thể inspect bằng text |
| Protobuf | Field tags, schema tooling, compact | Tag reuse, unknown fields/enums, presence semantics |
| Avro | Writer/reader schema resolution mạnh | Schema registry/writer schema availability, defaults |
| MessagePack | Compact, ecosystem rộng | Schema governance phụ thuộc app, type/cross-language |
| Java native Object Serialization | Dễ với Java object graph cũ | Rủi ro gadget/deserialization, serialVersionUID, class evolution |
| Kryo/FST hoặc bespoke binary | Có thể nhanh và gọn | Class registration/order/schema migration khó |
| Redis hashes | Field-level updates/reads | Kiểu field, atomicity/TTL và schema consistency |

### Không chọn format chỉ vì payload nhỏ

Một JSON payload 1,2 KiB có thể đủ, trong khi custom binary 0,8 KiB gây sự cố rollback nếu thay field registration. Quyết định nên xét bandwidth/CPU, memory, schema governance, compatibility và security.

### Protobuf

- Không reuse field number cho nghĩa mới.
- Không đổi wire type không tương thích.
- Test unknown fields, presence, enum unknown, repeated/singular changes.
- Với Java/Go/JS, test cross-language numeric and presence semantics.
- Reserved tags/names dùng để ngăn vô tình tái sử dụng.

### Avro

- Test bằng **writer schema thực V1 và reader schema V2**, rồi chiều ngược nếu rolling requires.
- Default values và field renames/aliases cần tương ứng schema resolution semantics.
- Nếu muốn đọc payload cần schema ID trong envelope, schema registry outage hoặc mất schema cũ có thể làm cache hit không decode được.
- Đừng tạo dependency registry network blocking trên hot cache read nếu không có local schema cache/timeouts/failure policy.

### Java serialization

Không dùng `ObjectInputStream` cho payload không tin cậy hoặc Redis shared data tùy ý. Native Java serialization có rủi ro thực thi gadget qua object graph và phụ thuộc tên class/`serialVersionUID`; một UID trùng **không đảm bảo** tương thích về business semantics hoặc an toàn. Ưu tiên allowlisted DTO và codecs có schema rõ.


## 21. Spring Cache: serializer thật phụ thuộc CacheManager

Khai báo:

```java
@Cacheable(cacheNames = "productSummary", key = "#tenantId + ':' + #id")
public ProductSummary load(String tenantId, String id) {
    return repository.read(tenantId, id);
}
```

không nói rõ bytes trong Redis được mã hóa ra sao. Spring Cache là abstraction; provider cụ thể quyết định storage, key serialization, value serialization, null caching và TTL.

Trong ứng dụng Spring:

- `CaffeineCacheManager` thường giữ object trong JVM.
- `RedisCacheManager` chuyển key/value thành bytes qua configured serializers.
- Một `RedisTemplate` khác có thể dùng serializer khác `RedisCacheManager`.
- Nếu cùng Redis key namespace nhưng hai clients có value serializer khác nhau, một bên đọc sẽ lỗi hoặc đọc thành kiểu sai.
- Spring Cache proxy advice có thể trả value **mà không gọi body** khi HIT.
- Một Java method đổi return type trong V2 có thể nhận instance của type cũ qua provider ở rolling state.

### Những điều phải chụp thành contract

1. CacheManager/provider đang dùng trên từng môi trường.
2. Key prefix policy và effective key serializer.
3. Value serializer (JSON typed/binary/class metadata).
4. Null-value support và negative-cache semantics.
5. TTL, expiry-at, compression/encryption.
6. Cache region names và entity key strategy.
7. Unknown types/version behavior.
8. Exception handling của `CacheErrorHandler` và source fallback.

**Không kết luận chỉ từ tên annotation.** Integration test phải sử dụng bean thực mà production cấu hình, không tự `new ObjectMapper()` rồi nghĩ giống RedisCacheManager.

## 22. Key serialization cũng phải tương thích

Giả sử V1 key logic:

```text
cache:prod:productSummary::t42:p17
```

V2 thay key encoding:

```text
cache:prod:productSummary::ProductKey[tenant=t42,id=p17]
```

Cùng business entity nhưng hai keys khác nhau, có thể tạo nhiều copies và cache cold. Tệ hơn, một `toString()` đổi thứ tự fields hoặc có delimiter collision khiến hai entities dùng chung key.

### Kiểm thử key codec

- Với cùng canonical tenant/entity, encode deterministic trên V1/V2 khi contract là shared.
- Không phụ thuộc object identity/hashCode/toString() ngẫu nhiên.
- Delimiter escaping/canonicalization không gây collision.
- Case sensitivity và Unicode normalization (NFC/NFD) được định nghĩa.
- Tenant/locale/currency/projection/version dimensions có đủ.
- Không nhét token/email hoặc PII không cần thiết vào raw Redis key.
- Spring Cache prefix không bị thay đổi bất ngờ giữa providers/versions.
- Kiểm key length và Redis command overhead khi schema version dài hơn.

Một snapshot test cho key bytes là bổ sung hữu ích cùng golden **value bytes**. Khi cache key đổi có chủ đích, xem đó là migration/cold-start event và dự toán DB QPS.

## 23. Redis raw bytes integration test: không qua cùng codec hai lần

Một integrated test cần chứng minh:

1. Writer tạo bytes.
2. Redis thật lưu đúng bytes dưới key mong đợi.
3. Reader version khác lấy **chính bytes Redis trả**.
4. Dữ liệu được validate về schema, business semantics và source revision.
5. TTL/eviction behavior không làm vi phạm contract.

Ví dụ skeleton Java + Spring Data Redis để kiểm raw bytes:

```java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.connection.RedisConnection;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class CacheWireCompatibilityIT {
    @Autowired StringRedisTemplate redis;

    @Test
    void oldFixtureCanBeReadFromRedisByNewCodec() {
        String key = "test:catalog:v1:p17";
        byte[] payload = """
            {"schemaVersion":1,
             "payload":{"productId":"p17","priceCents":129900}}
            """.getBytes(StandardCharsets.UTF_8);
        byte[] keyBytes = key.getBytes(StandardCharsets.UTF_8);

        redis.execute((RedisCallback<Void>) connection -> {
            connection.stringCommands().set(keyBytes, payload);
            return null;
        });

        byte[] fetched = redis.execute((RedisCallback<byte[]>)
            connection -> connection.stringCommands().get(keyBytes));

        assertArrayEquals(payload, fetched);
        // Deserialize fetched bằng decoder V2 đã test riêng;
        // assert expected canonical DTO và các business invariants.
    }
}
```

**Đây là skeleton integration test**: Spring context phải được cấu hình tới Redis test cô lập (ví dụ Testcontainers). Code kiểm storage bytes, không chứng minh provider CacheManager cũng dùng cùng serializer/prefix. Không chạy key `test:*` trên Redis production.

### Tại sao Redis raw bytes?

Nếu chỉ dùng `redis.opsForValue().set(key, object)` và `get(key)` với cùng template/serializer, writer/reader test có thể xanh dù format không đúng như CacheManager hoặc writer version cũ thực tế.

## 24. Testcontainers: Redis thật nhưng giới hạn điều được chứng minh

Một test setup minh họa:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class RedisCompatibilityIT {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                     () -> redis.getMappedPort(6379));
    }

    @Test
    void readsGoldenFixturesAndPreservesTtl() {
        // Inject actual CacheManager/codec.
        // Preload V1 fixture as raw bytes in isolated Redis.
        // Exercise V2 service through Spring proxy.
        // Assert canonical DTO, region/key bytes, TTL and source load count.
    }
}
```

Chỉ là **test skeleton**, chưa có assertions, fixture loader, Spring version-specific properties hoặc Redis TLS/ACL. Cần:

- Pin image/version policy phù hợp môi trường CI.
- Không share Redis instance có dữ liệu production.
- Test actual `RedisCacheManager` configuration khi dùng Spring Cache.
- Nếu production dùng Redis Cluster, Sentinel, replica routing hoặc keyspace compression, standalone container **không** mô phỏng được tất cả failure modes.
- Kiểm giá trị raw bytes và TTL qua Redis connection khi cần.
- Không cho golden fixture do V2 encoder tự sinh trong cùng test.
- Có cả cache HIT và cache MISS, expiry và deserialization failure.

## 25. Kiểm tra CacheManager và Spring AOP thực

Một `@Cacheable` test gọi trực tiếp:

```java
ProductService service = new ProductService(repository);
service.load("t42", "p17");
```

không đảm bảo caching advice chạy. Trong Spring proxy mode thông thường, self-invocation `this.load(...)` cũng có thể bỏ qua advice.

### Integration test cần làm

1. Lấy `ProductService` bean từ Spring context.
2. Gọi method qua bean/proxy, cùng cấu hình CacheManager thật.
3. Đọc Redis key raw bytes để xác minh actual serializer/prefix.
4. Gọi từ lần hai để thấy HIT (không chỉ assert method trả value).
5. Nạp V1 fixture trực tiếp; V2 service phải đọc/validate đúng.
6. Nạp incompatible fixture; error handler không làm “silent good HIT”.
7. Kiểm `@CacheEvict` sau update và source revision.
8. Kiểm return type thay đổi từ V1→V2 và lỗi cast/provider.
9. Kiểm rolling context tách các serializers/config.
10. Verify metrics source-load count không nhân vô hạn khi decode failed.

**Không lấy unit test code trực tiếp làm bằng chứng Spring caching proxy hoạt động trong production.**

## 26. Hai Spring cache providers không phải cascading cache tự động

Một ứng dụng có Caffeine và Redis CacheManager không đồng nghĩa mọi `@Cacheable` được tra theo L1→L2 tự động. `CompositeCacheManager` chọn manager có region phù hợp theo semantics, không tự implement multi-tier read-through/put-through với version checks.

Nếu dùng explicit L1/L2 coordinator:

```text
authorizedRead()
  -> L1 getIfPresent(key)
  -> validate schema/revision/tenant
  -> L2 Redis GET raw bytes
  -> decode/validate
  -> populate L1 if valid
  -> source load on MISS or unusable value with budgets
  -> encode V2 / conditional Redis put
```

Cần test:

- Caffeine L1 object V1 không còn dùng sau deploy đổi schema.
- L2 decode V1→V2 thành canonical type.
- L1 không lưu untrusted Redis bytes/value khi chưa validate.
- Nếu Redis V2 payload invalid, không chuyển thành source-confirmed NOT_FOUND.
- Old worker không ghi raw V1 bytes vào V2 namespace.
- Invalidation ở L2 không bị L1 stale refill ngược.

**Multi-tier caching cần test behavioral contract**, không chỉ object mapper ở tầng L2.

## 27. Negative cache và null serialization

Một cache có thể chứa:

- Không có key: `MISS`.
- Key có serialized null marker: `NEGATIVE_HIT` hoặc `NULL_VALUE` theo provider.
- Key có business `NOT_FOUND` có expiry.
- Key có empty object: dữ liệu tồn tại nhưng không có fields.
- Key chứa payload lỗi: `INVALID_PAYLOAD`.

Nếu V1 dùng `null` để biểu thị “không tồn tại”, V2 dùng `Optional.empty()` hoặc custom `NotFoundEnvelope`, tương thích không tự động.

### Những tests cần có

1. Redis key absent là MISS, không gán `NOT_FOUND`.
2. Source-confirmed NOT_FOUND được cache theo đúng tenant/visibility scope.
3. Null marker của Spring Cache provider cũ có được V2 reader nhận biết?
4. Null/value serializer config có thay đổi khi nâng version Spring Data Redis?
5. Source timeout/Redis timeout không bị ghi vào negative cache.
6. Khi entity CREATE/RESTORE, negative entries được invalidate.
7. 404 do thiếu authorization không được dùng chung như global existence cache.
8. TTL negative ngắn có chính sách riêng, không reset vô hạn khi đọc.

**Trộn null/negative marker với lỗi decode có thể tạo false 404 và hỏng dữ liệu nghiệp vụ**.

## 28. Kiểm tra TTL và expiry khi codec thay đổi

Giả sử Redis V1 key có TTL còn 20 phút. Deployment V2 thay payload schema nhưng vẫn dùng key chung:

- Nếu V2 chỉ đọc V1 và chuyển về canonical object trong memory, Redis key TTL vẫn còn theo Redis semantics.
- Nếu V2 read-repair bằng `SET` không có expiry option đúng, TTL có thể mất hoặc reset tùy command/config.
- Nếu migrate sang V2 key khác, TTL của key mới cần được xác định theo policy, không đơn giản sao chép 20 phút mà chưa kiểm source revision.
- Nếu payload có `validUntil` mà Redis PTTL khác, read path phải chọn semantics hard expiry an toàn.
- Nếu clock giữa producers khác nhau, `producedAt` có thể không đồng nhất.
- Với TTL thấp và deploy chậm, old keys có thể hết hạn tự nhiên trước khi tất cả readers nâng cấp, nhưng không được giả định nếu TTL có sliding reset.

### Test bảng

| Scenario | Expected |
| --- | --- |
| V1 key PTTL=900s, V2 read-only decode | Không kéo dài TTL chỉ vì đọc |
| V2 migration write | TTL còn lại/hard deadline được preserve theo contract |
| Key expired giữa GET và PTTL | Race được xử lý không null pointer |
| TTL missing (PTTL=-1) | Detect và xử lý theo policy, không giữ PII mãi |
| Key absent (PTTL=-2) | MISS phù hợp |
| V2 read-repair TTL=0 | Không tạo local eternal object |
| Different clock offset | Hard expire không bị bypass |
| Rolling mixed readers | V1/V2 không reset TTL vô hạn cho nhau |

**TTL bảo vệ dung lượng và giới hạn stale window nhưng không bảo đảm authorization revocation hay source revision tự cập nhật.**

## 29. Migration options: decode-compatible, key-version, dual-read

Ba chiến lược chính:

| Chiến lược | Điều kiện phù hợp | Rủi ro |
| --- | --- | --- |
| Reader mới hiểu V1, writer vẫn V1 | Preparatory phase | Chưa dùng tính năng V2 |
| Shared key + full read/write compatibility | Contract hai chiều đã được test | Old reader hiểu sai semantics |
| V2 key namespace, read V2 only | Breaking format | Cold cache/refill DB, old namespace còn |
| V2 key, fallback read V1 | V1 contract an toàn và source revision check | Stale V1 repopulate V2 hoặc duplicate reads |
| Dual-write V1/V2 | Cần old/new regions warm khi rolling/rollback | Write amplification, consistency races |
| Shadow-read V2 | So decoder/semantics không phục vụ user | Extra network/CPU/source, privacy constraints |
| Read-repair V1→V2 | Migration từ bytes cũ khi đọc | TTL reset, write races, bottleneck |
| Prewarm/batch migrate | Known hotset, bounded capacity | Source/QPS/redis writes burst |

**Không chọn migration chỉ dựa trên việc decode được.** Kết hợp memory headroom, cold-start DB budget, rollback, privacy source revision và thời gian tồn tại của old writers.

## 30. Chiến lược mở rộng–chuyển đổi–thu gọn (expand–migrate–contract)

Một lịch triển khai an toàn cho breaking schema có thể gồm:

**Phase A — Expand readers**

1. Đưa V1-compatible reader xử lý được new optional fields/unknown values theo policy.
2. Thêm metrics theo schemaVersion, decode failures và fallback.
3. Ghi golden fixtures và kiểm mixed-read.
4. Chưa bật V2 writer/feature semantics.

**Phase B — Migrate writers**

1. Bật V2 writer theo canary/feature gate nếu V1 readers đã được bảo vệ.
2. Với breaking format, dùng V2 namespace tách V1.
3. Theo dõi source load, Redis memory, p99 và cache hit.
4. Dùng shadow-read/dual-read có giới hạn để so canonical values.
5. Có rollback plan đã test.

**Phase C — Contract**

1. Bảo đảm không còn V1 active writers, cả scheduled jobs/consumers.
2. Đợi TTL/retention hết hoặc dùng bounded cleanup.
3. Đo legacy-key reads tiến tới 0 theo window.
4. Xóa compatibility code trong release riêng với alert coverage.
5. Không xóa legacy format sớm hơn rollback horizon.

**Deploy new code trước không luôn đồng nghĩa bật new schema ngay.** Có thể cần feature flag để tách rollout code khỏi thay đổi wire format.


## 31. Ma trận kiểm thử tương thích cho một release

Một kế hoạch kiểm thử cần có tối thiểu:

| Reader | Value writer | Cache key | Kỳ vọng |
| --- | --- | --- | --- |
| V1 | V1 | Shared/V1 | Baseline success |
| V2 | V1 | Shared/V1 | Backward decode + valid semantics |
| V1 | V2 | Shared | Forward decode hoặc explicitly forbidden |
| V2 | V2 | V2/shared | New schema success |
| V1 sau rollback | V2 còn Redis | Shared | Không crash/không trả sai |
| V2 | Malformed V1 | V1 | Reject + bounded source fallback |
| V1 | V2 key namespace | V2 | V1 không đọc nhầm region |
| V2 | Legacy null/negative marker | Old region | Đúng nghĩa NOT_FOUND/MISS |
| V2 | Bytes từ service/tenant khác | Key sai scope | Reject/alert; không trả payload |
| V2 | New enum unsupported | V2 | Reject hoặc safe handling theo contract |

**Một ô trong ma trận có thể có expected failure** nếu hai versions dùng namespace tách hẳn. Quan trọng là failure đó **không ảnh hưởng người dùng**, không gây nhầm kiểu hay nguồn DB quá tải.

### Chấm kết quả theo ba lớp

1. **Wire:** Bytes parse và schema version recognized?
2. **Semantic:** DTO đúng domain rules, fields/units/permissions?
3. **Operational:** Khi decode fail, code có trả lỗi/fallback trong SLO/source budget, không gây retry storm?

Chỉ một lớp xanh không đủ để nghiệm thu deployment.

## 32. Test hai tiến trình V1/V2 với Redis dùng chung

Để phát hiện lỗi rolling thực, nên có một integration suite khởi chạy:

- Writer service V1 và reader service V2.
- Writer service V2 và reader service V1.
- Redis instance/container shared test namespace.
- API endpoints có authenticated test principal/tenant nếu payload nhạy cảm.
- Source fake/DB test có revision hiện hành.
- Traffic xen kẽ giữa hai readers/writers.
- Một bước rollback của reader/writer service V1.

Kịch bản:

```text
1. Start Redis isolated.
2. V1 writer populates key p17.
3. V2 reader hits key p17; assert semantic DTO.
4. V2 writer updates value p17 (if shared-key compatible).
5. V1 reader hits p17; assert semantics or safe rejection.
6. Force V2 rollout aborted; V1 remains.
7. Assert old reader handles all live keys until TTL/cleanup.
8. Verify source QPS and no PII leakage.
```

**Không chỉ chạy hai decoder libraries trong một JVM** nếu production có khác Spring Boot configurations, Java packages, serializers, auth context hoặc network settings. Một JVM unit suite là nhanh, nhưng cross-process test sẽ bắt nhiều tương tác thực hơn.

## 33. CI compatibility gate trước khi deploy

Một pipeline có thể tách:

**Contract gate**

- Validate schema changes against compatibility policy.
- Verify field tags/names/defaults và reserved identifiers.
- Decode goldens từ các supported producer versions.
- Round-trip current codec và negative fixtures.
- Check payload/region classification.

**Integration gate**

- Redis raw bytes/TTL/key prefix.
- Actual Spring CacheManager + proxy.
- Mixed V1/V2 readers and writers.
- Cross-language codecs nếu có.
- Source revision/invalidation races.
- Error handling/fallback budgets.

**Performance gate**

- Size of serialized bytes.
- Encode/decode CPU and allocation profile.
- Cache hit p95/p99 under load.
- Redis memory impact và network bytes/s.
- Source QPS khi namespace đổi/cold cache.

**Release gate**

- Feature flag default state.
- Staged rollout/rollback runbook.
- Monitoring schemaVersion/decode failures.
- Explicit decision cho old writer retirement.
- TTL/cleanup horizon và rollback duration.

**Không dùng “tests xanh trên HEAD” để đại diện cho bytes từ release đã phát hành**. Goldens phải gắn với những versions đang chạy/còn cache values.

## 34. Compatibility test cho forward-unknown fields

Nhiều JSON payload V2 có fields mới nhưng V1 reader không cần dùng. Test nên có:

```json
{
  "schemaVersion": 1,
  "payload": {
    "productId": "p17",
    "priceCents": 129900,
    "newDescription": "Mechanical keyboard",
    "newNonSensitiveMetadata": {
      "site": "shop",
      "features": ["usb-c", "rgb"]
    }
  }
}
```

V1 reader có thể bỏ qua unknown fields khi contract cho phép. Tuy nhiên kiểm:

- ObjectMapper `FAIL_ON_UNKNOWN_PROPERTIES` cho DTO cụ thể.
- Tên field nested không vô tình đụng domain.
- Payload size/memory limit khi unknown fields quá lớn.
- Unknown property không được deserialize thành arbitrary polymorphic subtype.
- Unknown field không làm thay đổi required field semantics.
- Unknown attributes nhạy cảm có vô tình được pass-through/echo vào HTTP response?
- V1 writer có đọc rồi ghi lại payload làm **mất** V2-only fields không?

### Read–modify–write mất dữ liệu

Một V1 service đọc V2 JSON, bỏ qua `discountRules`, sau đó serialize lại V1 DTO và ghi cùng key. New field bị mất. Với cache-aside cache value có thể refill từ DB, nhưng vẫn gây stale/sai behavior.

**Reader hiểu new fields theo kiểu ignore không bảo đảm writer có thể round-trip giữ nguyên chúng.** Cần kiểm mixed read-modify-write, hoặc tránh old writer ghi shared key sau V2 enable.

## 35. Rollback game day: V2 đã ghi, V1 phải sống

Kịch bản kiểm thử:

```text
T0: All pods V1, Redis has 10k V1 values.
T1: Canary V2 writes V2 values (schema v2).
T2: 50% pods V1, 50% V2.
T3: V2 bug found, rollback all V1.
T4: Redis retains V2 bytes for up to 3 hours TTL.
T5: User requests mostly hit Redis, not DB.
```

Cần chứng minh một trong các điều:

- V1 đã được nâng compatibility reader trước khi V2 writes bắt đầu.
- V2 namespace tách biệt, V1 không có cách lookup V2 key.
- Có read-time fallback an toàn khi gặp unsupported V2 value, với source budget đầy đủ.
- Có cơ chế chuyển/cleanup cache payload hợp lệ không tạo burst DB.

### Rollback không đồng nghĩa purge-all

Nếu chỉ cần ngừng dùng V2 keys, rollback pointer/feature có thể hợp lệ với catalog public nhưng không hợp lệ cho policy revision đã revoke. Purge toàn Redis shared instance để giải lỗi schema có thể làm các services khác chịu DB avalanche.

**Phải tính rollback horizon ít nhất bằng thời gian tồn tại của bytes không tương thích**, bao gồm TTL/sliding expiry, queues và backups nếu values có thể được restore.

## 36. Cache key versioning và anti-stale race

Giả sử writer V1 đang load source revision 41:

```text
t0 V1 loader starts for p17 rev41.
t1 DB commits p17 rev42.
t2 Invalidation switches active namespace to g5.
t3 V2 loader populates g5 rev42.
t4 V1 loader completes and puts rev41 into old g4.
```

Nếu V2 reader chỉ đọc g5, old g4 put không gây stale trực tiếp. Nhưng nếu V2 reader có fallback read g4 khi g5 miss, nó có thể thấy rev41 tại t5 và đưa lại rev41 vào g5.

### Bất biến khi dual-read

1. Khi đọc legacy format, validate source revision/generation floor.
2. Không cho V1 value write back vào V2 key nếu revision thấp.
3. Conditional publication hoặc versioned immutable key cần phù hợp.
4. Nếu floor/tombstone bị evict, không còn bảo vệ old loaders; giữ floor ở nơi tin cậy.
5. Không dùng source timestamp đơn lẻ làm fencing khi clock skew.
6. Hủy legacy read fallback sau migration horizon có đo lường.
7. Trong quá trình rollback, không hồi phục revoked permission/policy cũ.

**Key version ngăn một số va chạm bytes; source revision fencing ngăn nội dung cũ hồi sinh.** Đây là hai trục độc lập.

## 37. Test concurrent writer race bằng CountDownLatch

Một deterministic test có thể điều phối:

```text
Thread A: read source rev41; pause before cache put.
Thread B: DB COMMIT rev42 + generation switch.
Thread B: write V2 rev42 and invalidate old generation.
Thread A: resume and attempt write rev41.
Thread C: read current generation, must not see rev41.
```

Pseudo-harness Java:

```java
CountDownLatch oldSnapshotLoaded = new CountDownLatch(1);
CountDownLatch releaseOldWriter = new CountDownLatch(1);

// A:
//   old = source.loadAtRevision(41);
//   oldSnapshotLoaded.countDown();
//   releaseOldWriter.await();
//   cache.publishIfCurrent(old);

// Test:
//   start writer A;
//   assertTrue(oldSnapshotLoaded.await(testDeadline));
//   source.commitRevision(42);
//   generationStore.advance(5);
//   publishV2Revision(42);
//   releaseOldWriter.countDown();
//   awaitACompletion();
//   assertCurrentReaderReturnsRevision(42);
```

Đây là pseudocode; cần import/harness và timeout để không treo CI.

### Test không nên dùng sleep ngẫu nhiên

Một `Thread.sleep(100)` không đảm bảo thứ tự race. Trên CI chậm hoặc nhanh, test có thể không tái tạo lỗi. Latches, barriers và controlled fake loader giúp kiểm precisely “old writer hoàn tất sau invalidate”.

## 38. Kiểm payload nén và format header

Để giảm Redis memory/network, một service có thể nén JSON thành GZIP/Zstd bytes. Nếu V1 lưu JSON plain mà V2 lưu compressed cùng key, old reader parse bytes V2 sẽ lỗi.

Một wire header được quản trị có thể gồm:

```text
magic bytes:   CCH1
codec id:      JSON
compression:   GZIP
schemaVersion: 2
length:        1432
checksum:      <digest>
payload bytes: <compressed JSON>
```

Đây là khái niệm format tùy ứng dụng; không phải header Redis cung cấp. Tests cần:

- Detect plain V1 vs compressed V2.
- Reject unknown compression/codec.
- Check compressed/uncompressed length limits.
- Truncate/corruption checks.
- CRC/checksum mismatch; không coi checksum là auth/MAC.
- Zip bomb/decompression bomb prevention.
- Latency/CPU allocation under load.
- Compatibility khi compression disabled trong rollback.
- Encryption/decryption order và key rotation nếu có.

### Cẩn thận với checksum

Checksum giúp phát hiện hỏng bytes ngẫu nhiên, không xác thực người ghi. Nếu threat model có tampering, cần integrity/authentication phù hợp như AEAD/MAC và key management. Không đưa cryptographic keys hoặc raw payload vào logs.

## 39. Fuzzing và property-based tests cho decoder

Golden fixtures kiểm các payload dự kiến; fuzz/property-based tests tìm giá trị lạ:

- Random Unicode, combining characters, invalid UTF-8.
- JSON depth > limit, arrays rất dài, nested objects.
- Missing/null fields, duplicate keys và conflicting fields.
- Số âm, overflow, decimal magnitude cực lớn.
- Date invalid, timezone weird, clock drift.
- Unknown enum, unexpected subtype/class name.
- Byte arrays truncated ở mọi offset.
- Random binary prefix, compression header sai.
- Duplicate fields có parser semantics khác nhau giữa languages.
- Max/min TTL và expiry metadata.
- Tenant/projection mismatches.

### Các bất biến nên assert

1. Decoder không crash JVM hoặc treo vô hạn với bytes ngẫu nhiên.
2. Runtime/memory parse được giới hạn bởi payload size/depth.
3. Invalid payload được **reject typed**, không xuất default value nguy hiểm.
4. Decoder không truy cập mạng hoặc gọi arbitrary class loader theo payload.
5. Input không được ghi thẳng vào logs.
6. Nếu decode thành công thì domain invariants luôn đúng.
7. Round-trip canonical values giữ semantics trong supported versions.
8. Invalid bytes không được negative-cache thành business NOT_FOUND.
9. Retry/reload được giới hạn khi nhiều keys invalid.

**Fuzz failure case phải được lưu lại thành regression fixture đã được xử lý dữ liệu nhạy cảm**, không bỏ vì “chỉ xảy ra với dữ liệu xấu”.

## 40. Cache deserialization là một security boundary

Redis là dependency nội bộ nhưng bytes vẫn cần được xem như dữ liệu **không mặc định đáng tin**:

- Credentials có thể bị cấp quá rộng giữa services.
- Key collisions/cross-tenant bugs có thể đưa payload khác region.
- Redis replication/backup restore có thể đưa stale schema.
- Insider hoặc account compromise có thể poison cache.
- Một client library có thể parse polymorphic type metadata.
- Payload có thể chứa field riêng tư không dành cho caller.

### Kiểm soát

- Typed allowlisted DTO/schema, không nạp arbitrary classes theo chuỗi trong payload.
- Tránh Java native deserialization và unsafe Jackson polymorphic default typing cho untrusted data.
- Hạn chế size/depth, decode CPU/time và decompressed size.
- Region/tenant/entity/projection/version validation.
- Redis ACL/TLS/credentials riêng, key prefixes có scope.
- Không dùng deserialize error như authorization denial hay source-confirmed 404.
- Người đọc kiểm current authorization cho viewer/subject trước khi trả cache HIT nhạy cảm.
- Schema migration không cho V1 status/visibility default thành PUBLIC/ALLOW.
- Logs redact raw keys/values/tokens và kiểm incident audit.

**Một payload “decode thành ProductV2” chưa được phép đi thẳng tới response** nếu tenant, data classification, policy revision hoặc source version chưa đạt yêu cầu.


## 41. Deserialize failure không phải cache MISS hợp lệ

Giả sử Redis GET trả bytes nhưng V2 không đọc được:

```text
Redis GET key p17 -> bytes tồn tại
Decoder -> UnsupportedSchemaVersion(3)
Application catch(Exception) -> return null
Cache-aside sees null -> DB load
Application logs "cache miss"
```

Nếu hàng trăm nghìn keys cùng mang schemaVersion 3 chưa được deploy vào reader, cách này làm **tràn DB** và che nguyên nhân.

Cần outcome rõ:

```text
HIT_VALID
MISS
EXPIRED
STALE_REJECTED
UNSUPPORTED_SCHEMA
MALFORMED_PAYLOAD
INTEGRITY_FAILURE
AUTHZ_REJECTED
REDIS_TIMEOUT
CIRCUIT_OPEN
SOURCE_FALLBACK_DENIED
```

**Không gộp mọi exception thành MISS**, nhất là khi schema format mới được ghi vào cùng key.

### Khi nào được fallback source?

Nếu cache chỉ là optimization và DB/source có thẩm quyền, một invalid value có thể được bỏ qua để đọc source, nhưng cần:

- Budget/QPS/concurrency limit.
- Per-key coalescing khi nhiều requests đồng key.
- Deadline và retry budget.
- Schema-aware negative/repair policy.
- Cảnh báo decode failure và version distribution.
- Không fallback thành dữ liệu riêng tư khi caller chưa được authorize.
- Conditional write để không ghi lùi source revision.
- Thời hạn quarantine/eviction cho invalid value; không xóa toàn Redis.

Nếu source không còn headroom, có thể trả 503/degraded mode phù hợp thay vì unlimited DB calls.

## 42. Poison-pill value và vòng lặp read-repair

Một “poison pill” là cache entry luôn làm decoder lỗi:

```text
t0 Reader V2 GET key K, receives unsupported V99.
t1 Reader treats failure as MISS, loads DB.
t2 Writer still V99 puts unsupported value back.
t3 Reader V2 GET K, fails again.
t4 Thousands requests repeat DB load.
```

Một handler tự động `DEL K` mỗi khi lỗi cũng có thể tạo invalidation storm và race với writer đang ghi.

### Các biện pháp

1. Increment `cache_decode_failed_total{schema,errorCategory,region}` (schema là enum/version có giới hạn).
2. Với invalid byte value, bounded quarantine hoặc targeted eviction khi policy cho phép.
3. Coalesce repairs theo key.
4. Cấm retry vô hạn; có cooldown/backoff.
5. Nếu schema mới unsupported vì **old app còn chạy**, sửa rollout/namespace thay vì chỉ xóa.
6. Thực hiện source fallback trong global budget.
7. Nếu value là security marker, không xóa mù gây permission bypass.
8. Audit incident và lưu hash/metadata của bad value để debug trong secure store nếu cần, không log raw PII.

**Giải lỗi serializer thường cần sửa producer/reader contract**, không thể chỉ tăng Redis memory hoặc xóa cache liên tục.

## 43. Fallback được bảo vệ bằng circuit breaker và source budget

Circuit breaker cho Redis nên đo **Redis transport availability**; một decoder malformed value không nhất thiết chứng minh Redis server unhealthy.

Kiến trúc:

```mermaid
flowchart TD
    R["Redis GET bytes"] --> C{"Redis transport result"}
    C -->|Timeout/connection| E["Redis breaker records infra error"]
    C -->|Bytes| D["Schema decoder + validation"]
    D -->|Valid| H["Value HIT"]
    D -->|Invalid| Q["Decode anomaly / optional quarantine"]
    C -->|Nil| M["MISS"]
    E --> B["Source fallback policy"]
    Q --> B
    M --> B
    B --> P{"Source permit + authz + deadline"}
    P -->|Allowed| S["Authoritative source load"]
    P -->|Denied| F["Bounded failure / permitted safe stale"]
```

Cả MISS và invalid payload đều có thể cần source, nhưng **reason và alert** khác nhau. Redis breaker OPEN không có nghĩa decoder lỗi; source breaker nếu có lại theo DB dependency riêng.

### Test bắt buộc

- 100% Redis MISS: không trip Redis transport breaker.
- Nhiều malformed bytes: decode alert tăng, source budget vẫn chặn DB overload.
- Redis timeout: infra metric tăng, no negative caching.
- Invalid payload + source unavailable: không trả zero/default price hoặc stale permission.
- Khi writer fix, read repair không mở hot loop.

## 44. Mã hóa cache và key rotation cũng là tương thích phiên bản

Một số dữ liệu nhạy cảm được mã hóa ở application layer trước khi lưu Redis. Wire envelope có thể cần:

```json
{
  "envelopeVersion": 2,
  "encryption": {
    "algorithm": "AES-256-GCM",
    "keyId": "cache-key-2026-q4",
    "nonceEncoding": "base64"
  },
  "schemaVersion": 3,
  "ciphertext": "<base64-bytes>"
}
```

Đây là **mô hình metadata**; nonce và authentication tag/payload encoding phải được xây theo crypto library được duyệt, không dùng mẫu minh họa để tự viết mã hóa production.

### Các phiên bản cần hỗ trợ

- V1 writer mã hóa với key A, V2 reader vẫn giải mã A khi TTL chưa hết.
- V2 writer dùng key B, V1 reader có biết key B không? Nếu không, cần namespace tách/rollout reader trước.
- KMS/key provider outage: cache bytes còn nhưng không giải được.
- Key A bị thu hồi khẩn cấp: không tự cho rollback V1 tiếp tục dùng A nếu đó là rủi ro bảo mật.
- Expiry/retention của old ciphertext và cache keys không đồng nghĩa KMS key rotation đã hoàn tất.
- Integrity/authentication failure phải được reject; không trả decoded garbage.
- Không re-encrypt bằng cách thay ciphertext mà reset source revision/TTL sai.

**Encryption key version, schema version và source revision là ba thứ khác nhau.** Khóa cũ bị hủy có thể làm cached bytes vĩnh viễn không decode được; đó cần là một bước trong rollout và incident plan.

## 45. HTTP/CDN serialization và representation version

Mặc dù trọng tâm là Redis/Caffeine, một ứng dụng cũng có thể cache HTTP response:

```http
GET /api/catalog/p17
Accept: application/json
```

Sau V2, response có field mới, Content-Type hoặc representation semantics thay đổi.

Cần test:

- Client cũ parse JSON có unknown field không?
- Public vs private response cache controls khác nhau.
- `Vary`/cache key dimensions gồm content negotiation/locale/currency nếu ảnh hưởng body.
- ETag có thay khi representation body/schema thay không?
- CDN purge/URL versioning đã được thực hiện đúng.
- CDN có thể refill từ origin V1 trong mixed deploy rồi giữ representation cũ sau khi toàn hệ thống lên V2.
- Một response private không được shared cache chỉ vì JSON body parse được.
- 304 Not Modified có dựa trên ETag đúng variant/version không?
- Browser/mobile clients offline có giữ old payload lâu hơn Redis TTL không?

**Redis schema migration không tự làm CDN/browser response mới**. Kiểm thử end-to-end phải nắm ranh giới wire format ở cả server-to-cache và server-to-client khi dùng HTTP caching.

## 46. Cross-language compatibility: Java, Node.js, Go

Một Redis value có thể được ghi bởi Java service và đọc bởi Node.js/Go background worker.

Các khác biệt hay gặp:

| Vấn đề | Java | JS/Go | Test |
| --- | --- | --- | --- |
| Long 64-bit | `long` chính xác | JS Number có precision limit | ID/quantity lớn qua JSON |
| Decimal | BigDecimal | JS Number; Go decimal libs | Cents, rounding |
| Timestamp | Instant/OffsetDateTime | Date/UTC/time package | ISO string vs epoch unit |
| Empty vs null | Optional/null/reference | undefined/null; Go pointers | Missing/null tests |
| Map iteration order | Không nên dựa order | Tùy map/json encoder | Canonicalization/hash |
| Enum | Java enum | String union/enum | Unknown values |
| Unicode | UTF-16 Java Strings | UTF-8 strings/JS UTF-16 semantics | NFC/NFD/emoji |
| Binary bytes | byte[] | Buffer/[]byte | Compression/header/length |
| Boolean | true/false | true/false | Không chấp nhận "true" string |
| Field casing | camelCase/snake_case | Framework config | Aliases/schema |

### Phép thử hai chiều

- Java V1 writer → Node/Go reader.
- Node/Go writer → Java V2 reader.
- Numeric boundaries \(2^{53}-1\), \(2^{53}\), Long.MAX_VALUE.
- ISO timestamp có timezone offset khác 0.
- JSON duplicate fields; codec behavior nếu writer/reader khác.
- Invalid UTF-8, text normalization.
- Binary format unknown fields/union variants.
- Size limits/truncated bytes.
- Permission/projection tenant-scope guards, không chỉ parse.

**Một cross-language contract test cần dùng cùng bytes thực**, không “rewrite” fixture bằng JSON parser ở mỗi phía rồi vô tình mất chi tiết.

## 47. Source-of-truth schema khác cache DTO schema

Khi DB entity thêm trường, không nhất thiết cache DTO phải thay đổi:

```text
DB ProductEntity rev42:
  id, title, priceMinor, currency, internalCost, supplierContract

Public cache ProductSummary V2:
  id, title, priceMinor, currency
```

Nếu code serialize trực tiếp JPA entity, DB schema change có thể vô tình tăng Redis payload và chứa private fields. Nên:

- Dùng explicit DTO projection/allowlist.
- Test serialization output field set.
- Check trong fixture không có internalCost/supplierContract.
- Test new source entity fields không tự xuất hiện trong JSON cache.
- ObjectMapper custom modules/mixins không vô tình serialize hidden properties.
- Đo value size/bytes trước/sau release.
- Database migration và cache schema migration có kế hoạch riêng.

### Field-level privacy compatibility

Một V1 cached projection chứa field đã bị V2 policy cấm. V2 decoder **không được** coi payload V1 là hợp lệ chỉ vì parse được. Có thể require projection/policy generation hoặc reload source để cắt đúng field.

**Backward decode không được kéo theo backward authorization.**

## 48. Delete/recreate cùng ID: incarnation và tombstone

Một entity `p17` bị xóa rồi tạo lại cùng logical ID. Nếu cache chỉ có:

```text
key = product:p17
revision = 7
```

một loader cũ của “incarnation” trước có thể populate payload đã xóa. Source revision có thể reset ở incarnation mới; chỉ so revision số 7 với số 1 sẽ dẫn đến kết luận sai.

### Cần kiểm:

- Stable entity incarnation/generation hoặc monotonic source version toàn identity lifecycle.
- Tombstone/deletion revision khi xóa.
- Old loader không revive record sau delete.
- Negative NOT_FOUND cache được invalidate sau recreate.
- V1/V2 serializer giữ đúng incarnation marker.
- Rollback không dùng old pre-delete payload.
- TTL của tombstone đủ để fence delayed workers theo contract.
- Key namespace gắn incarnation khi phù hợp.

**Schema tương thích không có nghĩa identity lifecycle tương thích**. Trong distributed caching, một value có kiểu đúng vẫn có thể là entity đã bị thay thế.

## 49. Đo số lỗi decode và versions đang tồn tại

Metrics gợi ý:

| Metric | Điều cần theo dõi |
| --- | --- |
| `cache_deserialize_total{region,schema,outcome}` | Success/unsupported/malformed/integrity |
| `cache_serialize_total{region,schema,outcome}` | Writer errors và version distribution |
| `cache_legacy_read_total{region,schema}` | Khi nào có thể retire V1 reader |
| `cache_schema_version_mismatch_total{region}` | V1/V2 read collisions |
| `cache_repair_attempt_total{reason,outcome}` | Poison-pill loops và bounded fallback |
| `cache_fallback_source_total{reason,outcome}` | DB QPS từ decode failures |
| `cache_value_size_bytes{region,schema}` | Memory/network footprint |
| `cache_decode_duration_seconds{region,schema}` | CPU/p99 |
| `cache_valid_revision_rejected_total{region}` | Stale data guard |
| `cache_invalid_projection_rejected_total{region}` | Tenant/security schema mismatch |
| `cache_migration_inflight{region}` | Dual-read/repair rollout |
| `cache_redis_hit_ratio_conditional` | Cache effectiveness theo đúng mẫu số |
| `source_budget_denied_total{reason}` | Source overload prevention |

Tên là logical metrics, không phải tên mặc định của Spring/Micrometer. Version labels cần bounded enum values, ví dụ V1/V2/V3/OTHER, không dùng user-provided arbitrary strings. Không thêm raw cache keys, user IDs, tenant IDs hoặc producer build SHA vào labels cardinality cao.

### Alert severity

- Security/projection violation: ưu tiên incident policy.
- Decode errors tăng và user SLO/source load bị ảnh hưởng: page.
- Legacy reads giảm chậm: ticket.
- Unknown schema trên số ít keys, source fallback trong budget: warning và targeted investigation.
- Decode latency/bytes tăng sau release nhưng SLO ổn: performance review.

## 50. Benchmark encode/decode, dung lượng và tác động lên DB

Giả sử:

- 500.000 hot cache entries.
- Serialized V1 payload trung bình 1,2 KiB.
- Serialized V2 payload trung bình 1,8 KiB.
- Rolling migration giữ cả hai namespaces.
- Một Redis copy/replica model nhân memory riêng; chưa tính overhead.
- 20.000 eligible requests/s.
- Overall cache hit ratio giảm từ 98% xuống 70% khi đổi namespace.
- Mỗi request source miss tương ứng một DB load trong mô hình đơn giản.

Dung lượng payload V1:

\[
M_{V1}=500.000\times1{,}2\ \mathrm{KiB}
\approx585{,}94\ \mathrm{MiB}
\]

Dung lượng payload V2:

\[
M_{V2}=500.000\times1{,}8\ \mathrm{KiB}
\approx878{,}91\ \mathrm{MiB}
\]

Giữ đồng thời V1+V2:

\[
M_{\text{dual,payload}}\approx1.464{,}85\ \mathrm{MiB}
\approx1{,}43\ \mathrm{GiB}
\]

Đây chỉ là **serialized payload**, chưa gồm Redis key metadata, allocator fragmentation, replication, persistence buffers, connection buffers hoặc headroom. Không nhân replica khi nói memory của **một** instance; tổng fleet memory sẽ khác theo topology.

DB loads bình thường:

\[
Q_{\mathrm{DB,normal}}=20.000(1-0{,}98)=400/s
\]

Trong cold migration:

\[
Q_{\mathrm{DB,cold}}=20.000(1-0{,}70)=6.000/s
\]

Delta = **5.600 DB reads/s** so với bình thường, trước khi tính single-flight và nguồn giới hạn. Một migration “đúng format” vẫn có thể làm DB outage nếu không dự trù cold misses/dual-write overhead.

### Kiểm thử load cần có

1. Payload size distribution (p50/p95/p99 bytes), không chỉ average.
2. Encode/decode throughput và CPU allocation.
3. Redis GET/SET round-trip latency, network bytes/s.
4. Caffeine L1 heap/GC pressure từ DTO V2.
5. Redis maxmemory/eviction/cold-start dynamics.
6. DB source QPS và permit denials.
7. API request latency p95/p99 và error rate.
8. Violation rate của source revision/permissions.
9. Behavior trong mixed V1/V2 rollout và rollback.
10. Hot-key vs long-tail distribution, không chỉ uniform random.


## 51. Case study A: đổi serializer Spring Cache khi rolling deployment

Bối cảnh giả định:

- 12 Spring Boot pods dùng RedisCacheManager.
- V1 đã serialize `ProductSummary` theo một serializer có Java class metadata.
- V2 thay bằng JSON DTO schema ổn định không chứa class metadata.
- Redis region `productSummary` ban đầu dùng chung key prefix.
- V2 canary chạy 20% traffic, các pods V1 vẫn hoạt động.
- TTL còn lại của cached values lên tới 2 giờ.
- Rollback cần thực hiện được trong vài phút.

### Sự cố

```text
V1 Redis SET: {"@class":"com.shop.ProductSummary","id":"p17",...}
V2 Redis SET: {"schemaVersion":2,"payload":{"id":"p17",...}}

V1 reader thấy V2 bytes -> missing type metadata/serializer mismatch.
V2 reader thấy V1 bytes -> missing schemaVersion.
Hai bên coi decode error là MISS -> DB QPS tăng.
Cache REFILL xen kẽ làm value bytes thay qua lại.
```

### Thiết kế và kiểm thử

1. Không để V1/V2 writers cạnh tranh cùng Redis key khi formats không tương thích.
2. Giới thiệu `productSummary:v2` namespace cho writer mới.
3. V2 reader có thể bounded read legacy V1 **chỉ khi** migration decoder được review và source revision phù hợp.
4. V1 reader chỉ lookup V1 namespace, không deserialize V2 bytes.
5. Feature flag tách enable V2 codec và enable V2 reader.
6. Test actual RedisCacheManager key prefix/serializer của hai versions; không chỉ `ObjectMapper` isolated.
7. Test canary 20% và rollback V1 100% khi Redis còn cả V1/V2 values.
8. Test source QPS/cold key refill, Redis memory và TTL overlap.
9. Test source update rev260 trong lúc old loader rev259 còn chạy, conditional publication không cho stale.
10. Khi legacy readers/writers không còn, cleanup V1 keys sau TTL/horizon thay vì FLUSHALL.

**Kết luận:** một serializer change có thể là **breaking wire contract** ngay cả khi tên method và DTO business không đổi.

## 52. Case study B: thêm enum trạng thái khiến cache hit sai nghiệp vụ

Bối cảnh:

- Catalog V1 dùng `ACTIVE` và `DISCONTINUED`.
- V2 thêm `PAUSED`: hàng chưa được đặt mua nhưng vẫn hiển thị.
- Old reader V1 fallback enum unknown thành `ACTIVE`.
- V2 bắt đầu ghi `PAUSED` vào shared Redis namespace.

V1 reader không throw, trả `ACTIVE` rồi endpoint checkout cho phép đặt hàng. Hệ thống có **silent semantic corruption**.

### Test bắt buộc

- Golden V2 fixture chứa `PAUSED`.
- V1 reader phải reject hoặc map sang **safe non-purchasable** semantics theo contract, không ACTIVE.
- V2 reader phải nhận V1 ACTIVE/DISCONTINUED đúng.
- Mixed V1/V2 writer/reader test không cho checkout PAUSED.
- Rollback V1 khi Redis còn PAUSED: fail-closed hoặc tách schema namespace.
- Source fallback khi reject phải có budget.
- Nếu V1 response cached ở CDN, cần test ETag/representation cho semantics mới.
- Metrics phân biệt UNKNOWN_ENUM và Redis transport timeout.

**Bài học:** test chỉ khẳng định deserialize không ném exception có thể còn nguy hiểm hơn test bị fail. **Expected business outcome** phải được assert.

## 53. Case study C: cached user profile và thay đổi policy

Một profile cache V1 chứa:

```json
{
  "schemaVersion": 1,
  "payload": {
    "userId": "u17",
    "displayName": "An",
    "workEmail": "an@example.test",
    "personalPhone": "<redacted>"
  }
}
```

V2 policy không còn cho viewer thuộc nhóm DIRECTORY thấy `personalPhone`, đồng thời V2 DTO đã bỏ field đó.

### Nguy cơ

- Jackson V2 reader ignore unknown field phone và parse thành công; nhưng một generic map serializer vẫn có thể pass-through field private sang HTTP response.
- V1 pod còn chạy có thể tái cache full profile.
- Redis V1 key vẫn HIT; V2 không kiểm viewer/current policy revision.
- V2 rollback có thể tái tạo response chứa field bị cấm.

### Kiểm thử bảo mật

1. Cache fixture full profile V1 nhưng viewer chỉ có DIRECTORY scope.
2. Endpoint V2 trả **chỉ fields được phép**, không echo unknown/private data.
3. Nếu privacy policy thay đổi sau revoke, current authorization check vẫn chặn V1 cached private projection.
4. L1 Caffeine trên pod V1 không được quyền refresh full data cho viewer không được phép.
5. Cross-tenant user không thể dùng V1 payload của tenant khác dù entityId giống nhau.
6. Nếu policy service unavailable, không dùng stale ALLOW vì decoder parse thành công.
7. Đo `policy_generation_mismatch` và security canary.
8. Không log raw fixture personalPhone vào CI artifacts hoặc production logs.

**Backward decode không có nghĩa chấp nhận quyền cũ.** Các migrations dữ liệu liên quan privacy phải được phê duyệt ở lớp policy/projection, không chỉ serializer.

## 54. Case study D: cache hỏng 1% nhưng gây 100% DB load

Bối cảnh:

- Một lô V2 records serialize nhầm `priceCents` thành JSON string.
- V2 decoder strict reject 1% keys.
- 100.000 API requests/s, với 90% requests lặp lại vào top 1% hot keys.
- Redis GET vẫn thành công (network latency 2ms).
- Cache error handler xem deserialize failure là cache MISS và load DB mỗi request.

**Tỷ lệ keys hỏng chỉ 1% không phản ánh request impact.** Vì hot keys chứa phần lớn traffic, source QPS có thể tăng gần 90.000/s nếu không có single-flight/DB budget.

### Đường xử lý đúng

1. Metric count theo **requests/retries/keys cohorts**, tránh chỉ tỷ lệ affected keys.
2. Decode error có `SCHEMA_TYPE_MISMATCH`, không là Redis transport failure.
3. Coalesce per-key repairs và nguồn fallback có permits.
4. Targeted invalidate/quarantine bad entries theo key scope.
5. Fix V2 writer serialization format; không chỉ xóa Redis.
6. Giữ current source revision trong read repair.
7. Test poison-pill requests lặp lại và bảo đảm DB QPS không vượt cap.
8. Theo dõi API p99, fallback denied và khả năng phục hồi cache.
9. Thử rollback V1 có đọc được affected keys không trước khi chọn.
10. Không chạy FLUSHALL trong Redis shared instance để xử lý 1% keys.

**Một số ít keys có thể gây load amplification cực lớn** nếu không xét traffic skew.

## 55. Case study E: producer Protobuf V2 và consumer Go V1

Một Java producer dùng Protobuf schema V2:

```proto
message Product {
  string product_id = 1;
  int64 price_minor = 2;
  string currency = 3;
  bool purchasable = 4;
}
```

Một Go consumer dùng schema V1 chỉ có fields 1–2.

### Trường hợp an toàn có điều kiện

Nếu V2 tiếp tục giữ fields 1–2 đúng wire type/semantics, Go V1 có thể đọc được các trường biết và bỏ qua unknown fields, **nhưng chỉ khi business behavior của Go V1 không phụ thuộc vào currency/purchasable**.

Nếu V2 bắt đầu ghi nhiều currencies và Go V1 mặc định currency theo VND, parse “thành công” vẫn có thể sai giá. Nếu Go V1 read-modify-write binary, việc giữ unknown fields tùy runtime/serialization path; chuyển sang DTO domain có thể làm mất chúng.

### Test cần làm

- V1 descriptor/reader thực được build từ schema release trước, không tạo lại từ V2.
- Binary V2 fixture được tạo bởi Java producer.
- Go V1 decode + domain assertions.
- Go V1 encode lại sau modify; V2 reader có còn dữ liệu cần thiết?
- Test int64 boundary, unknown enum, proto presence và optional fields.
- Test reserved field numbers nếu V1 đã bỏ field.
- Nếu business semantics không giữ được, dùng V2 key namespace/topic hoặc nâng reader trước.
- Đo Redis payload size và CPU so với JSON.

**Protobuf là công cụ hỗ trợ schema evolution, không thay business compatibility tests.**


## 56. Bài thực hành: lập kế hoạch kiểm thử schema V1 → V2

Một hệ thống DATA_CACHING có:

- Spring Boot/Java 17, Caffeine L1 và Redis L2.
- 30 pods API, trong đó tối đa 10 pods V1 vẫn hoạt động khi V2 canary.
- Redis TTL V1 là 4 giờ, V1 writer có thể refresh và reset TTL.
- Redis region shared key: `cache:prod:t42:productSummary:p17`.
- V1 JSON chứa `productId`, `priceCents`, `status` = ACTIVE/INACTIVE.
- V2 thêm `currency` và status PAUSED; có thể có USD.
- V1 code mặc định currency là VND và unknown status là ACTIVE.
- Redis cache payload V1 trung bình 1 KiB, V2 1,6 KiB.
- Có 300.000 hot entries.
- Request rate 25.000/s; before rollout effective valid hit = 98%.
- Khi bật V2 key namespace mới, expected valid hit ban đầu = 75%.
- Source DB safe additional capacity là 1.000 reads/s.
- User profile region khác cùng Redis chứa dữ liệu private, không được chạm vào.
- Một V2 writer có thể hoàn tất sau khi DB revision thay đổi.
- Rollback phải hoạt động dù Redis còn V2 bytes.

### Câu hỏi

1. Shared Redis key có an toàn nếu V1 reader không hiểu PAUSED/USD không?
2. Vì sao V2 round-trip test không đủ?
3. Cần những ô nào của V1/V2 reader–writer matrix khi canary chạy đồng thời?
4. Nếu V1 ignore unknown field `currency` nhưng mặc định VND, có forward compatible về nghiệp vụ không?
5. Một V2 reader thấy V1 payload không có currency nên làm gì nếu historical V1 chỉ hỗ trợ VND? Còn nếu V1 từng hỗ trợ cả USD?
6. Dùng key namespace schemaV2 có lợi và hại gì?
7. Khi rollback V1, Redis còn V2 keys; có cần FLUSHALL không?
8. TTL V1 4 giờ nhưng old writers tiếp tục refresh: bao giờ có thể bỏ V1 decoder?
9. Nếu source revision tăng trong khi old V1 loader chạy, cần biện pháp nào chống ghi lùi?
10. Redis GET nil có giống lỗi JSON decode không?
11. Khi decode V2 fail với lỗi UNKNOWN_ENUM, có được negative cache NOT_FOUND không?
12. Cần test binary raw bytes qua Redis như thế nào để không mắc lỗi writer/reader dùng cùng codec?
13. Vì sao unit test trên `new ProductService(...)` không chứng minh `@Cacheable` hoạt động?
14. Tính payload memory của 300.000 V1 values và 300.000 V2 values riêng; bỏ overhead.
15. Tính tổng payload nếu giữ đồng thời V1 và V2 full hotset.
16. Tính source DB reads/s trước rollout theo effective hit = 98%.
17. Tính source DB demand sau namespace switch hit = 75%.
18. Source DB safe additional capacity 1.000/s có đủ để switch lập tức không?
19. Một cached user profile V1 có phone field bị V2 policy cấm; parse JSON thành công có đủ để trả response không?
20. Một giá trị compressed corrupted có checksum đúng nhưng không có authentication; liệu checksum có chứng minh payload không bị kẻ khác sửa không?
21. Nếu V2 producer dùng encryption key B mà rollback V1 không có quyền truy cập B, cần điều kiện nào cho rollback?
22. Liệt kê các metric và 5 tests quan trọng nhất trước khi bật V2 writer.

## 57. Đáp án và cách suy luận

**1. Không an toàn nếu dùng shared key.** V1 có thể đọc bytes V2 và diễn giải PAUSED thành ACTIVE, USD thành VND, làm sai trạng thái bán hoặc giá. Dùng format/namespace tách hoặc chuẩn bị V1 reader an toàn trước khi bật V2 writer.

**2. Round-trip V2 chỉ kiểm V2→V2.** Rolling còn V1→V2, V2→V1, rollback V1 sau V2 writer, malformed bytes, semantics và provider serializer.

**3. Ma trận:** V1 writer/V1 reader baseline; V1 writer/V2 reader backward; V2 writer/V1 reader forward hoặc intentionally isolated; V2 writer/V2 reader; thêm rollback V1 khi Redis có V2 value.

**4. Không.** Syntax parse nhưng currency semantics sai; có thể gây hiển thị/chốt giá sai.

**5.** Nếu historical V1 contract chắc chắn VND, V2 có thể map currency=VND rồi validate. Nếu V1 từng hỗ trợ USD nhưng thiếu metadata, không được đoán: cần source reload/version check hoặc migration bổ sung.

**6.** Tách schemaV2 ngăn readers cũ đọc format mới, rollback dễ hơn, nhưng nhân memory và làm cache lạnh; cần source budget/warm-up.

**7. Không mặc định.** V1 quay về V1 namespace đã biết, V2 bytes tách riêng hết TTL/cleanup. FLUSHALL Redis shared sẽ xóa private/profile cache không liên quan và gây source avalanche.

**8. Không chỉ đợi 4 giờ từ lúc deploy.** Old writers còn reset TTL; cần chứng minh writer cuối cùng dừng, sau đó chờ max TTL/retention hoặc dọn legacy an toàn và kiểm zero legacy reads.

**9.** Source revision/epoch fencing, conditional writes/versioned keys, revision floor/tombstone; đừng chỉ DEL key.

**10. Không.** Nil là cache MISS hợp lệ; decode error có value tồn tại nhưng không hợp format/semantics, phải instrument riêng.

**11. Không.** UNKNOWN_ENUM không chứng minh product không tồn tại. Có thể reject và source fallback có budget; không ghi false NOT_FOUND.

**12.** Giữ fixture bytes do writer V1 release tạo; preload raw bytes vào Redis test; V2 reader thật đọc và validate; chiều ngược nếu shared key; so bytes/TTL/key prefix/provider config.

**13.** Spring caching advice thường đi qua proxy. Gọi object trực tiếp không kích hoạt CacheInterceptor. Integration test phải gọi Spring bean qua context/proxy thực.

**14. Payload memory V1:**

\[
300.000\times1\ \mathrm{KiB}=300.000\ \mathrm{KiB}
\approx292{,}97\ \mathrm{MiB}
\]

V2:

\[
300.000\times1{,}6\ \mathrm{KiB}=480.000\ \mathrm{KiB}
\approx468{,}75\ \mathrm{MiB}
\]

**15. Total payload dual-format:**

\[
M_{\mathrm{dual}}\approx292{,}97+468{,}75
=761{,}72\ \mathrm{MiB}
\]

Không gồm Redis metadata/key/fragmentation/replication/persistence; actual memory cao hơn.

**16. Before rollout DB demand:**

\[
Q_{\mathrm{DB,normal}}=25.000(1-0{,}98)=500/s
\]

**17. After namespace switch:**

\[
Q_{\mathrm{DB,cold}}=25.000(1-0{,}75)=6.250/s
\]

**18. Không đủ.** Delta source demand 6.250−500 = 5.750/s lớn hơn additional safe capacity 1.000/s. Cần canary, per-key single-flight, source QPS/bulkhead, controlled prewarm, TTL/capacity planning và load shedding khi không có safe fallback.

**19. Không.** Authorization/field-level policy phải kiểm trên cả cache HIT. DTO V2 phải allowlist fields, current policy revision và tenant scope được xác thực. Bỏ qua unknown field không đồng nghĩa projection hợp lệ.

**20. Không.** Checksum phát hiện sai lệch ngẫu nhiên; nếu attacker sửa data và tính checksum mới, không chứng minh authenticity. Cần cryptographic integrity/authentication nếu threat model yêu cầu.

**21.** V1 reader phải được cung cấp khả năng giải mã B theo chính sách hoặc tránh đọc V2 ciphertext bằng separate namespace. Không tái bật key A đã revoke chỉ để rollback mà bỏ bảo mật.

**22. Metrics:** decode errors theo schema/error, legacy reads, source fallback/denied, Redis L2 conditional hit, value bytes, decode p99, source revision mismatch, security policy mismatch, DB QPS/latency/API SLO. **Tests:** V1 fixture→V2 reader; V2 fixture→V1 reader hoặc isolation; raw Redis/Spring proxy; unknown enum + currency correctness; Redis bad payload + bounded fallback. Bổ sung old-loader race, TTL, encryption rotation và rollback game day.

## 58. Runbook khi release mới làm cache deserialization lỗi

### Giai đoạn A — Xác định phạm vi

1. Xác minh lỗi trên những routes/regions nào, ở pods V1 hay V2.
2. Xem schemaVersion distribution, decode error type và source fallback.
3. Kiểm redis GET có trả bytes hay network timeout — đây là hai lỗi khác nhau.
4. Xem deployment timeline và thời điểm bật V2 writer/feature flag.
5. Kiểm DB pool/QPS và API p95/p99 để tránh fallback avalanche.
6. Kiểm có privacy/authorization violation không.
7. Xác định key codec/prefix/serializer của mỗi active writer và reader.
8. Xem Redis TTL còn lại/legacy writer jobs có đang reset TTL.

### Giai đoạn B — Containment

1. Tạm ngừng V2 writer hoặc feature làm phát sinh format không tương thích.
2. Giữ source fallback budget; không bỏ rate limiter để “giảm 503”.
3. Không chạy FLUSHALL khi chỉ một cache region lỗi.
4. Nếu shared key đã bị mixed formats, cân nhắc versioned namespace switch theo plan có capacity.
5. Targeted evict/quarantine corrupted keys khi data classification cho phép.
6. Đối với permission/private region, fail-closed và không phục vụ old ALLOW/private projection.
7. Nếu old consumer còn chạy, fence writes hoặc dừng nó theo release plan.
8. Audit actions, affected versions và decision.

### Giai đoạn C — Chẩn đoán/khắc phục

1. Lấy **đúng raw bytes** trong môi trường test từ một failed key đã được xử lý an toàn dữ liệu.
2. Kiểm header/magic/schemaVersion/encryption/compression/config.
3. Chạy golden fixtures V1/V2 qua readers V1/V2.
4. Xem new required field/null/enum/class type/units.
5. So business canonical value với source DB revision.
6. Kiểm `CacheErrorHandler` có nuốt exception thành MISS không.
7. Kiểm source fallback có repair loop/hot-key storm không.
8. Sửa codec/namespace/producer gate, thêm regression fixture.
9. Chạy mixed-version integration test và rollback test.
10. Khi code đúng, canary với keyspace cô lập và metrics.

### Giai đoạn D — Phục hồi và xác minh

1. Theo dõi invalid/unsupported decode errors giảm.
2. DB QPS/pool wait trở lại headroom.
3. Cache conditional HIT tăng phù hợp mà không lạm dụng stale data.
4. Source revision/tenant/policy guards vẫn đúng trên HIT.
5. Không còn old incompatible writers sau cutoff.
6. Redis memory và key count nằm trong capacity khi dual namespaces tồn tại.
7. Rollback đã được kiểm thực sự, không chỉ ghi trong tài liệu.
8. Ghi post-incident root cause, tests/contract bổ sung và cleanup schedule.

**Không kết luận “incident hết” chỉ vì lỗi deserialize bằng 0 nếu ứng dụng đã chuyển mọi cache read sang DB fallback và DB đang ở giới hạn.**

## 59. Anti-pattern về kiểm thử tương thích cache

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Chỉ test `encodeV2→decodeV2` | Bỏ sót old/new compatibility | Golden fixtures V1/V2 |
| Fixture được sinh lại từ current encoder mỗi test | Encoder+decoder cùng sai vẫn xanh | Freeze bytes từ released writers |
| JSON parse thành công là pass | Semantic corruption | Assert domain invariants |
| `ignoreUnknown=true` trên mọi DTO và coi là đủ | Unknown sensitive/critical fields bị bỏ qua | Field-level compatibility review |
| Thiếu field long giá→0 | Giá sai nhưng không exception | Required field/validation |
| Enum unknown→ACTIVE/PUBLIC/ALLOW | Sai nghiệp vụ/quyền | Safe reject/explicit sentinel |
| Old reader ghi lại V2 value sau khi ignore unknown | Mất fields V2 | Cross-version read-modify-write test |
| Dùng Java enum ordinal trong cache | Reorder làm sai values | Stable wire names/IDs |
| Dùng Java native ObjectInputStream cho Redis bytes | Gadget/class coupling | Typed allowlisted serialization |
| Đổi serializer config, giữ shared key | Mixed bytes lỗi liên tục | Versioned namespace/migration plan |
| Tin `@Cacheable` là JSON mà không xem CacheManager | Production format khác test | Real provider integration |
| Test POJO trực tiếp rồi kết luận caching advice hoạt động | Spring proxy không được exercise | Spring context/proxy test |
| Chỉ test Caffeine không test Redis raw bytes | Bỏ qua network codec boundary | Testcontainers/Redis byte fixtures |
| Bỏ qua null/negative marker migration | False 404 và empty values | Typed outcomes/negative scope tests |
| Coi Redis decode error là MISS | DB avalanche và che lỗi | Typed decode error + bounded fallback |
| Catch exception trả default Product/price | Silent corruption | Reject + source authoritative |
| Redis GET nil tính là serialization failure | False alerts/circuit trips | MISS riêng |
| Decode fail DEL rồi retry vô hạn | Poison-pill/repair storm | Per-key cooldown/budget |
| Không test 2 pods V1/V2 cạnh nhau | Rolling deploy bất ngờ hỏng | Mixed-process integration |
| Không test rollback trên V2 bytes | Old reader crash sau rollback | Rollback game day |
| Dùng schemaVersion = sourceRevision | Trộn format với freshness | Tách ba version domains |
| TTL reset mỗi lần migrate | Stale có thể sống mãi | Preserve absolute deadlines |
| Old loader write sau invalidate | Rev cũ hồi sinh | Conditional version fencing |
| Quên DELETE/RESTORE incarnation | Entity cũ trở lại | Tombstone/incarnation tests |
| Cache full JPA entity và serialize tự động | PII/lazy proxies/schema drift | Immutable allowlisted DTO |
| Không test compressed/encrypted variant | Reader không decode được sau rollout | Header/rotation fixtures |
| Checksum coi là auth | Cache tampering không bị phát hiện | AEAD/MAC theo threat model |
| Không giới hạn payload/decompression size | DoS/memory spike | Size/depth/CPU bounds |
| Không đo value size/Redis memory | Dual-schema gây eviction | Capacity/load test |
| Purge toàn Redis để chữa schema | Gây DB avalanche toàn service | Targeted versioned cleanup |
| Chỉ đo decode failure, không đo source denials | User failures bị che | SLO + source budget metrics |
| Xóa legacy reader trước khi old writers dừng | Old bytes còn sinh | Active writer inventory + TTL horizon |
| Coi CDN HIT=Redis value current | Edge có thể giữ old representation | End-to-end version/ETag tests |
| Log raw failed payload và tokens | Lộ dữ liệu nhạy cảm | Redacted metadata/correlation |
| Test trong Redis production | Tác động dữ liệu/thông lượng thật | Isolated Testcontainers/staging |

## 60. Checklist nghiệm thu serialization và version compatibility

### Wire contract và schema

- [ ] Đã xác định exact Redis provider, key serializer, value serializer và prefix.
- [ ] Có schemaVersion hoặc versioned namespace cho breaking changes.
- [ ] Schema version khác source revision/authorization policy generation.
- [ ] Có immutable DTO schema, không serialize JPA entity trực tiếp.
- [ ] Có explicit semantics cho enum/nullable/missing/default fields.
- [ ] Thay đổi field type, units, currency và timestamp có tests.
- [ ] Đã xét cross-language integer precision/decimal/UTF-8/time zone.
- [ ] Unknown fields không được pass-through nhạy cảm vào response.
- [ ] Đã kiểm integrity/size/depth và khả năng decode malicious bytes.
- [ ] Có format compression/encryption header và key rotation policy nếu cần.
- [ ] Không dùng unsafe dynamic polymorphism/native deserialization.
- [ ] Projection/tenant/entity/schema guard được kiểm trước khi dùng cache value.

### Tương thích và migration

- [ ] Golden fixtures từ writer releases cũ được lưu cố định.
- [ ] Có ma trận V1/V2 readers/writers theo actual deployment overlap.
- [ ] Reader mới decode old writer bytes hoặc có migration path rõ.
- [ ] Old reader xử lý new writer bytes hoặc namespaces tách hẳn.
- [ ] Business semantics được assert, không chỉ parse success.
- [ ] Có read-modify-write test cho unknown fields quan trọng.
- [ ] Có mixed-process integration test với Redis shared test namespace.
- [ ] Có rollback test khi V2 bytes còn trong Redis.
- [ ] Old background workers/consumers được inventory và retire đúng lúc.
- [ ] Legacy reader được giữ tới sau old writer cutoff + TTL/retention horizon.
- [ ] Namespace change có cold-warmup/source QPS budget.
- [ ] Dual-write, dual-read và shadow-read có rate/size/freshness constraints.
- [ ] Cache key codec determinism và collision tests đã PASS.
- [ ] Không dùng FLUSHALL để làm migration thường lệ.

### Spring/Caffeine/Redis runtime

- [ ] Có test actual Spring CacheManager/Redis serializer từ application context.
- [ ] Có test gọi qua proxy, không chỉ self-invocation/POJO.
- [ ] Caffeine L1 HIT/MISS và L2 Redis raw byte paths được kiểm riêng.
- [ ] Test TTL/PTTL qua read-repair/migration/expiry boundary.
- [ ] Negative cache marker/null format, CREATE/RESTORE invalidation được test.
- [ ] Decode failure được phân loại riêng với MISS/Redis timeout.
- [ ] Không convert unsupported schema thành false NOT_FOUND.
- [ ] Cache invalidation không bị old loader refill sai revision.
- [ ] Tombstone/incarnation được giữ khi entity delete/recreate.
- [ ] Cross-tenant and permission revocation tests dùng authenticated identities.
- [ ] Redis Cluster/Sentinel/replica routing được test nếu production có.
- [ ] Redis test container/namespace tách biệt production credentials.

### Security và correctness

- [ ] Cache HIT vẫn đi qua current authorization khi nghiệp vụ cần.
- [ ] DTO không tự xuất private fields mới từ source schema.
- [ ] Old schema không được phục hồi revoked permission/cached ALLOW.
- [ ] Invalid payload không được decode thành default zero/free/public/allow.
- [ ] Source revision và policy generation được xác minh theo freshness contract.
- [ ] Decompression bombs, invalid UTF-8, oversized and nested payloads được reject.
- [ ] Không log raw cached values, Redis keys chứa PII, tokens hoặc secrets.
- [ ] Retry/fallback có global source budget và single-flight.
- [ ] Có audit cho security-sensitive schema/invalidation incidents.

### Metrics, rollout và runbook

- [ ] Có decode error counters theo schema/region/error category.
- [ ] Có legacy-read/writer distributions và migration completion criteria.
- [ ] Có Redis value size, encode/decode p99, memory/eviction trends.
- [ ] Có source fallback attempts/denied, DB QPS/pool wait và API SLO.
- [ ] Có source revision mismatch/invalid projection counters.
- [ ] Canary/feature gates tách codec reader khỏi writer semantics.
- [ ] Có rollout/rollback game day với mixed versions.
- [ ] Cảnh báo poison-pill repair loops/hot-key source amplification.
- [ ] Có targeted cleanup/legacy TTL plan và capacity headroom.
- [ ] Test deterministic concurrent update/invalidation, không dựa vào sleep.
- [ ] Có pipeline contract/integration/load/security tests trước production.
- [ ] Mỗi incident decode có runbook: identify bytes, contain, fix, verify.
- [ ] Kết quả STEP 4 chưa được coi là Content QA của STEP 6.

## 61. Kết luận

**Kiểm thử tuần tự hóa và tương thích giữa các phiên bản là bài kiểm tra tính đúng đắn của cache khi object, bytes và ứng dụng cùng thay đổi.** Unit test serialize–deserialize bằng một phiên bản chỉ xác nhận codec hiện tại có thể đọc lại chính dữ liệu nó tạo, không chứng minh rolling deployment hoặc rollback an toàn.

Trong DATA_CACHING, hãy quản lý **wire schema/key version, source revision và policy generation như các khái niệm độc lập**; dùng **golden fixtures V1/V2, ma trận reader–writer, Redis raw-byte integration, Spring Cache proxy, mixed-process/rollback tests, domain invariants và security checks**. Khi gặp payload không tương thích, **không chuyển mù thành cache MISS/404**, không để retry/source fallback gây stampede và không phục vụ dữ liệu stale hoặc sai quyền.

Một bản phát hành đáng tin phải chứng minh đồng thời ba điều: **bytes đọc được**, **giá trị đúng nghĩa và đúng phạm vi**, **hệ thống vẫn giữ SLO/nguồn tải trong giới hạn khi rolling, rollback và cleanup**. Chỉ khi đó caching mới thực sự giảm độ trễ và chi phí mà vẫn giữ tính đúng đắn, độ mới và dung lượng như mục tiêu của module.
