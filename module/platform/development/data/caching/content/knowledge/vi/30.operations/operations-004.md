# Phối hợp phiên bản cũ và mới trong cùng thời gian triển khai

## Mục tiêu học tập

Trong chương **Vận hành** của module **DATA_CACHING**, một thay đổi cache không chỉ là sửa code và triển khai phiên bản mới. Trong rolling deployment, canary, blue–green hoặc rollback, **phiên bản cũ và mới có thể cùng đọc/ghi một Redis keyspace**, trong khi mỗi pod lại có Caffeine L1 với vòng đời riêng. Nếu format value, thuật toán key, phạm vi quyền, TTL hay quy tắc invalidation thay đổi mà không có giao thức chuyển tiếp, HIT có thể trả dữ liệu sai, lỗi deserialize, kéo dài stale data hoặc làm database quá tải vì toàn bộ cache lạnh cùng lúc.

Module DATA_CACHING hướng đến giảm độ trễ và tải nguồn nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng bằng cache key, TTL, eviction, invalidation, chống stampede, cache phân tán, Caffeine, Redis, Spring Cache và đo hiệu quả vận hành. Bài này áp dụng các nguyên tắc đó vào **giai đoạn nhiều phiên bản phần mềm tồn tại đồng thời**.

Sau bài học, bạn có thể:

- Phân biệt **application release**, **key schema version**, **serialized value schema**, **projection semantics**, **permission policy version**, **sourceVersion** và **query generation**.
- Lập compatibility matrix cho **old reader ↔ new writer** và **new reader ↔ old writer**, kể cả khi rollback.
- Chọn giữa **dùng chung cache có kiểm chứng**, **key namespace v2**, **dual-read**, **dual-write**, **invalidate-and-rebuild**, **shadow warming** và **tách Redis/CacheManager**.
- Hiểu vì sao không được dual-read từ cache cũ khi key cũ thiếu tenant/permission hoặc value cũ chứa dữ liệu đã bị cấm chia sẻ.
- Tổ chức **expand → migrate → contract**, deploy reader trước writer khi giao thức tương thích, và xác định mốc loại bỏ compatibility code.
- Thiết kế versioned key, safe DTO, envelope có schemaVersion/sourceVersion/validUntil và key canonicalization ổn định.
- Bảo vệ **hard TTL khi chuyển Caffeine L1 ↔ Redis L2**, không reset tuổi nguồn và không để writer cũ ghi đè snapshot mới.
- Xây invalidation/event protocol idempotent, kiểm soát race trong mixed-version period, outage và cache stampede.
- Thiết lập dashboard/alerts theo **pod version, namespace, cache tier, miss, decode error, origin LOAD, stale reject và rollback readiness**.
- Chuẩn bị checklist triển khai, kiểm thử compatibility, canary/rollback runbook và bài tập tình huống.

## 1. Vấn đề: rolling deployment không có “một thời điểm tất cả pods đều mới”

Một hệ thống có sáu pod Spring Boot, Caffeine L1 ở mỗi pod, Redis L2 chung và PostgreSQL:

```mermaid
flowchart LR
    LB[Load balancer] --> O1[Pod old v1 + Caffeine]
    LB --> O2[Pod old v1 + Caffeine]
    LB --> N1[Pod new v2 + Caffeine]
    LB --> N2[Pod new v2 + Caffeine]
    O1 --> R[(Redis shared)]
    O2 --> R
    N1 --> R
    N2 --> R
    R -. miss .-> DB[(Database/source)]
    O1 -. load .-> DB
    N1 -. load .-> DB
```

Trong vài phút hoặc lâu hơn:

- Old pod tiếp tục **GET/SET** key theo code v1.
- New pod có thể đọc/ghi theo code v2.
- Một pod vừa khởi động có **Caffeine L1 lạnh**; pod cũ L1 vẫn nóng.
- Redis shared có thể chứa value được tạo bởi cả hai phiên bản.
- Event invalidation từ v2 có thể tới consumer v1 chưa hiểu loại sự kiện mới.
- Có thể xảy ra rollback, re-deploy, autoscaling, slow termination hoặc job chạy bản cũ.
- Database migration có thể độc lập với deploy ứng dụng.

**Không được giả định** “sau khi deploy v2 thì mọi bản sao v1 đã biến mất”.

### 1.1. Những nơi version có thể tồn tại lâu hơn deploy

- Redis TTL 30 phút.
- Caffeine L1 TTL 10 phút trên pod chưa bị restart.
- CDN `s-maxage`, browser cache hoặc service worker.
- Queue/event bus với messages delayed hoặc retry.
- Scheduled jobs/batch workers chạy version cũ.
- Read replica/cross-region lag.
- Redis AOF/RDB/snapshots khi persistence bật.
- Blue–green environment còn nhận một phần traffic.

Một deployment đã chuyển 100% request sang v2 **chưa chắc** toàn bộ producers/consumers và cache objects đã là v2.

## 2. Bảy loại “version” không được nhập làm một

| Version | Đại diện | Ví dụ | Có nên là cache key? |
| --- | --- | --- | --- |
| Application release | Binary/build được triển khai | `app-2026.12.05-2` | Không bắt buộc; dùng để correlate telemetry |
| **Key schema version** | Cấu trúc identity của key | `product-card:k2` | Thường có để tách namespace |
| **Value schema version** | Cấu trúc serialized payload | `schemaVersion=4` | Nằm trong value envelope; key có thể tách nếu không tương thích |
| Projection semantics | Những trường/meaning người đọc thấy | `publicPrice` vs `discountedPrice` | Phải phản ánh trong key/scope/namespace nếu khác |
| Permission/policy epoch | Quyền, visibility thay đổi | `policyEpoch=19` | Có thể là phần của scope hoặc authority gate |
| Source/content version | Phiên bản entity từ nguồn | `Product v42` | Thường nằm trong envelope để chống stale write |
| Query/index generation | Membership/order/count result | `searchRevision=83` | Có thể dùng invalidate/version query cache |

**`appVersion=2` không đồng nghĩa `sourceVersion=2`.** Không dùng release ID để giải quyết thứ tự các bản ghi nguồn.

### 2.1. Version của serialization khác version ngữ nghĩa

Hai releases cùng trả JSON hợp lệ:

```json
{"sku":"A","price":1200000}
```

nhưng v1 hiểu `price` là **giá niêm yết**, v2 hiểu là **giá sau khuyến mại**. Cùng schema field vẫn có thể **khác business semantics**. Trong trường hợp ấy, một serializer tương thích không chứng minh được hai readers nên share value.

### 2.2. Version của key và value có thể phát triển độc lập

Ví dụ:

```text
Redis key:
  shop:prod:product-card:k3:t1:SKU123

Envelope:
  schemaVersion = 5
  sourceVersion = 124
  validUntil    = T+60s
```

Một thay đổi thêm optional field có thể giữ `k3` nếu mọi readers chấp nhận và semantics không đổi. Một thay đổi tenant scope từ global sang tenant-specific **phải đổi key identity** dù JSON value không đổi.

## 3. Tác hại khi old/new dùng chung key không được kiểm soát

Giả sử v1:

```text
Key: product:SKU123
Value: {"sku":"SKU123","price":100}
```

v2 cần giá tùy tenant:

```text
Key mong muốn: product:t1:SKU123
Value: {"sku":"SKU123","tenant":"t1","price":95}
```

Nếu v2 vẫn đọc key `product:SKU123` để “tăng tỷ lệ HIT”:

- Có thể trả giá của tenant khác.
- Quá trình chuyển đổi che lỗi vì cache cũ đang nóng.
- V2 writer có thể ghi value tenant-scoped vào key v1; v1 reader không hiểu tenant.
- Revoke/permission change không được phản ánh nếu key cũ thiếu scope.
- Rollback v1 có thể đọc value v2 không tương thích và fail/deserialize sai.

**Với thay đổi security scope hoặc ý nghĩa dữ liệu, ưu tiên cache MISS đúng hơn HIT sai.**

## 4. Invariants cho giai đoạn nhiều phiên bản

Một rollout an toàn phải giữ được các bất biến:

1. **No cross-scope reuse:** không trả data của tenant/user/visibility khác dù old/new cùng chạy.
2. **Reader compatibility:** reader chỉ nhận serialized schema mà nó thực sự biết, không silently map thiếu fields quan trọng.
3. **No version regression:** sau khi nguồn v42 đã có hiệu lực theo policy, loader v41 muộn không được làm cache phục vụ v41 như value hợp lệ.
4. **Bounded freshness:** không vượt hard `validUntil` hoặc revocation deadline.
5. **Safe fallback:** Redis ERROR/deserialize lỗi khác cache MISS; không cache lỗi thành EMPTY.
6. **Old binary rollback-safe:** rollback không khiến old reader đọc v2 payload nguy hiểm hoặc old schema không còn được database hỗ trợ.
7. **Origin load budget:** cache namespace mới/lạnh không gây stampede khiến nguồn quá tải.
8. **Observable coexistence:** biết pods nào/namespace nào đang phát GET/SET/eviction/error.
9. **Retention:** không giữ bản nhạy cảm cũ qua TTL/backup/log ngoài policy.
10. **Removable compatibility:** có mốc loại bỏ dual-read/dual-write và đánh giá lại capacity.

### 4.1. “Đúng” phải được phát biểu bằng hành vi

Không đủ test:

```text
GET key returns 200
```

Phải test:

```text
v1 reader đọc v1 value theo scope được phép;
v2 reader đọc v2 value đúng schema/scope/validUntil;
v2 không lấy privileged v1 value khi identity thiếu tenant;
rollback v1 không đọc v2 private payload;
invalidation đúng old/new namespaces theo kế hoạch;
sourceVersion không lùi; origin QPS trong budget.
```

## 5. Đánh giá thay đổi: tương thích hay cần tách?

| Thay đổi | Rủi ro | Hướng thường phù hợp |
| --- | --- | --- |
| Refactor code không đổi key/value/semantics | Thấp | Dùng chung cache, vẫn test |
| Thêm optional JSON field và old readers bỏ qua field lạ an toàn | Trung bình | Dùng chung nếu đã chứng minh backward compatibility |
| Đổi field name/type bắt buộc | Cao | Reader hỗ trợ hai schemas, hoặc tách value key/version |
| Đổi giá niêm yết thành giá sau khuyến mại | Cao | Namespace/projection version mới |
| Thêm tenant vào key cũ vốn global | Rất cao | Key v2, **không dùng v1 fallback** nếu dữ liệu cũ không cô lập |
| Thêm per-user discount | Rất cao | Authorized user/visibility key riêng hoặc bỏ cache |
| Đổi serializer từ Java native sang JSON | Cao | Tách namespace hoặc có explicit codecs |
| Đổi TTL từ 5 phút xuống 30 giây | Trung bình–cao | Hard deadline/legacy entry handling, không chỉ config mới |
| Đổi query sort/filter/cursor semantics | Cao | Query key/generation mới |
| Đổi encryption key/algorithm | Cao | Envelope cryptoKeyVersion và migration kiểm soát |
| Đổi permission policy epoch | Rất cao | Authoritative auth, epoch/revoke gate |
| Đổi Redis cluster/endpoint | Trung bình–cao | Traffic shift/capacity/replication test |

Bảng này là gợi ý. Quyết định phải dựa trên **read compatibility, write compatibility, scope, freshness và rollback path**, không chỉ diff của DTO.

## 6. Ma trận tương thích giữa readers và writers

Đặt:

- `R1`: reader của old app.
- `R2`: reader của new app.
- `W1`: writer tạo old value/key.
- `W2`: writer tạo new value/key.

Một ma trận ví dụ:

| Reader \ Writer | W1 tạo schema v1 | W2 tạo schema v2 |
| --- | --- | --- |
| R1 | Hỗ trợ | Có thể fail nếu không biết field/type |
| R2 | Chỉ an toàn nếu có explicit legacy decoder + scope check | Hỗ trợ |

**Không suy “new decoder đọc được old JSON ⇒ business value đúng”.** R2 phải kiểm tra old value có đủ tenant/visibility/source age/field semantics để chuyển thành representation mới không.

### 6.1. Hai hướng tương thích

- **Backward read compatibility:** new reader đọc được old value.
- **Forward read compatibility:** old reader đọc được new value.

Cả hai phải được test. Trong rolling deployment khi dùng chung key, **cả hai hướng** thường quan trọng vì writers cùng hoạt động. Với key namespace riêng v1/v2, old reader không đọc payload v2 theo thiết kế, nên giảm yêu cầu forward read compatibility nhưng tăng chi phí double cache/misses.

### 6.2. Compatibility là một hợp đồng có phạm vi

`JSON unknown fields ignored` chỉ là một điều kiện. Còn phải kiểm tra:

- Nullable/missing fields.
- Numeric units, precision, enum values.
- List ordering và pagination.
- Security scope/tenant.
- TTL và timestamps.
- Value enrichment.
- Permission revocation.
- Version monotonicity.

## 7. Các chiến lược chuyển tiếp phổ biến

| Chiến lược | Khi phù hợp | Rủi ro/giá phải trả |
| --- | --- | --- |
| **Shared key, compatible value** | Chỉ thay đổi tương thích thật | Old reader có thể hiểu sai value nếu đánh giá hời hợt |
| **Versioned key namespace** | Key/value/semantics khác | Cache lạnh, tăng memory/loads |
| **Dual-read (new→old)** | Old value có thể chuyển đổi an toàn | Stale fallback, permission leak nếu v1 thiếu scope |
| **Dual-write (new+old)** | Old clients cần old shape trong giai đoạn chuyển | Double writes, race, partial failure |
| **Invalidate-and-rebuild** | Không thể tin legacy entries | MISS storm, origin capacity |
| **Shadow prewarm v2** | Cần giảm cold-start trước traffic switch | Tải nguồn nền, quyền/schema phải đúng |
| **Blue–green cache isolation** | Blast radius/security yêu cầu tách | Double infrastructure, migration phức tạp |
| **Bypass cache tạm thời** | Rủi ro đúng đắn quá cao, volume chịu được | Latency/origin load tăng, cần bulkhead |

Không có một chiến lược tối ưu cho mọi cache. Có thể dùng key v2 cho user profile nhạy cảm, trong khi danh mục public chỉ thêm optional field vẫn dùng shared key sau compatibility test.

### 7.1. Tiêu chí bắt buộc trước dual-read

Chỉ fallback v1 khi đồng thời thỏa:

1. Old key chứa **đủ identity** (tenant/visibility/canonical params).
2. Old value có **representation tương thích và đủ trường** để tạo v2 DTO.
3. SourceVersion/validUntil có thể kiểm chứng.
4. Authorization độc lập luôn thực thi.
5. Decoder không sử dụng deserialization không an toàn.
6. Có plan dừng fallback.
7. Metrics xác định tần suất legacy HIT.

Nếu v1 thiếu bất cứ identity security-critical nào, **không đọc legacy chỉ để tăng HIT**.

## 8. Key namespace versioned: quy ước và ví dụ

Một namespace:

```text
app:env:domain:projection:keySchema:tenant:resource
```

Ví dụ:

```text
shop:prod:product:card:k1:SKU123
shop:prod:product:card:k2:t1:SKU123
shop:prod:product-search:page:k4:t1:scope-17:<digest>
```

Các thành phần:

- `app/env`: tránh dev/staging/prod collision.
- `domain/projection`: phân biệt identity, search page và private view.
- `keySchema`: chống trộn old/new interpretations.
- `tenant/visibility`: phải đến từ verified scope.
- `resource/query digest`: canonical, không raw PII/token.

### 8.1. Có cần app release trong key?

Không phải mọi release đều nên thay key. Nếu mỗi lần deploy chỉ sửa một bug UI mà `appVersion` vào key, toàn bộ cache sẽ lạnh và mất khả năng reuse. Đổi **keySchemaVersion khi contract thay đổi**, không tự đổi theo CI build number.

### 8.2. Tránh phát sinh vô hạn namespaces

`k1, k2, k3` cùng tồn tại làm tăng memory và Redis eviction. Cần chính sách:

- TTL hữu hạn theo business.
- Ngày dừng writers/readers cũ.
- Dọn key legacy sau khi không còn consumers.
- Giới hạn memory/quota.
- Không tự `FLUSHDB` hoặc `KEYS/DEL` hàng loạt trên shared Redis.

### 8.3. Typed key ở JVM, deterministic bytes ở Redis

Caffeine L1 có thể dùng Java immutable `record`; Redis cần stable encoder. Không dùng `record.toString()` hoặc Java native serialization như contract giữa releases. Nếu canonical key có query parameters, sort/dedup SET filters nhưng giữ thứ tự sort priorities.

## 9. Value envelope: schema, scope và tuổi nguồn

Một payload dạng envelope:

```json
{
  "schemaVersion": 2,
  "projection": "ProductCard",
  "tenantId": "t1",
  "sku": "SKU123",
  "sourceVersion": 42,
  "generatedAtEpochMillis": 1796439600000,
  "validUntilEpochMillis": 1796439660000,
  "payload": {
    "name": "Keyboard",
    "priceMinor": 1250000,
    "currency": "VND"
  }
}
```

Timestamp là **dữ liệu ví dụ**, không phải thiết lập deadline mặc định. `validUntil` cần được tính từ authoritative snapshot/business SLA.

### 9.1. Reader validation

Trước khi coi Redis GET là **logical HIT**:

```text
schemaVersion supported?
tenant/resource identity matches requested?
projection semantics accepted?
caller authorized for visibility scope?
now < validUntil?
sourceVersion >= required watermark?
payload fields present and meaning valid?
```

Nếu một điều kiện sai, **reject thành STALE/INCOMPATIBLE/SCOPE_ERROR**, không silently trả value.

### 9.2. Envelope không thay authorization

Payload ghi `tenantId=t1` chỉ giúp kiểm tra consistency, không cấp quyền cho caller. Auth phải nằm ở use case/gateway **trước khi cached value được trả**, kể cả Spring `@Cacheable` HIT.

### 9.3. Không bỏ hard deadline khi migrate

Giả sử old entry còn 5 giây, v2 decoder convert nó thành DTO mới. **Không put với TTL v2 đầy đủ 60 giây** nếu như thế kéo dài tuổi nguồn. Dùng:

```text
remainingHardTtl = max(0, originalValidUntil - now)
newTtl = min(v2ConfiguredTtl, remainingHardTtl)
```

Nếu old entry **không có đáng tin `validUntil`**, cân nhắc bỏ fallback và load từ source thay vì tự suy tuổi nguồn từ Redis PTTL.

## 10. TTL cũ, TTL mới và rollback

Giả sử v1 dùng TTL 30 phút, v2 đổi thành 60 giây vì dữ liệu giá cần mới hơn.

### 10.1. Những sai lầm thường xảy ra

- Chỉ đổi cấu hình TTL của v2, tưởng v1 Redis entries lập tức được rút ngắn.
- Đọc v1 rồi copy sang v2, reset 60 giây từ thời điểm migrate dù source đã cũ 29 phút.
- Caffeine Pod old vẫn giữ snapshot v1 dù Redis v2 đã cập nhật.
- Rollback old app sau 10 phút, old app tiếp tục đọc v1 TTL 30 phút vi phạm freshness policy mới.

### 10.2. Hướng xử lý

- Nếu policy freshness đã đổi, **tách namespace hoặc chủ động invalidate entries cũ** phù hợp SLA.
- Dùng hard `validUntil`/sourceVersion gate khi đủ metadata.
- Nếu không tin old timestamp, **reload authoritative source**.
- Khi rollback, kiểm tra old version **vẫn đáp ứng policy đang có hiệu lực**; có trường hợp rollback app binary không an toàn dù code cũ chạy được.
- TTL của Redis key khác vòng đời Caffeine L1, CDN/browser và backups.

### 10.3. Expiration không phải immediate deletion

Một key có TTL có thể tồn tại vật lý trong Redis cho tới lazy/active expiration; RDB/AOF/backup cũng có retention riêng. Không dùng TTL như bằng chứng đã xóa toàn bộ dữ liệu nhạy cảm khỏi mọi bản sao.

## 11. Caffeine L1 trong mixed deployment

Caffeine nằm trong từng JVM:

```text
Pod v1 L1: value schema v1, TTL 30m
Pod v2 L1: value schema v2, TTL 60s
Redis L2: có cả k1/k2
```

Các đặc điểm:

- L1 không tự đồng bộ khi Redis PUT/DEL.
- Pod v2 mới có cache lạnh, còn pod v1 có cache nóng.
- Pod v1 termination không chắc xóa các background jobs/event consumers version cũ.
- Chuyển traffic qua lại v1/v2 có thể khiến người dùng thấy hai representation khác nhau trong cửa sổ nhất định.
- Theo dõi hit rate **theo release/pod age**, không chỉ fleet average.
- L1 value phải immutable/read DTO, không chứa managed JPA entity mutable hoặc secrets không cần thiết.

### 11.1. Khi nào cần xóa L1 cũ?

Nếu thay đổi permission/security policy hoặc source semantics, old L1 có thể không còn an toàn **ngay cả khi TTL chưa hết**. Cần phương án như:

- Stop routing/terminate old pods theo quy trình.
- Generation/epoch check ở ranh giới luôn chạy.
- Event invalidation tới từng pod.
- Bypass cache cho read nhạy cảm.
- Authoritative revalidation.

Không trông chờ `Redis DEL` tự làm Caffeine ở Pod B MISS.

## 12. Redis L2, cache names và versioned clients

Redis dùng chung giữa các phiên bản cần:

- Namespace riêng theo key contract.
- Keys có TTL và bounded memory policy.
- Mỗi service account có ACL/permissions phù hợp.
- Serializer codecs theo schema/namespace.
- Metrics theo `namespace version` và endpoint/node.
- Không dùng `SCAN`/`KEYS` trên production như cơ chế invalidation tức thời.
- Không dùng `FLUSHALL` hay `FLUSHDB` để “dọn cache v1” khi Redis có shared sessions/control state.

### 12.1. Redis eviction tạo thêm tình huống rollout

V1/v2 namespaces cùng tồn tại tăng memory, có thể làm `evicted_keys` tăng và origin load tăng. Nếu control state (permission epoch, fencing watermark) bị eviction không kiểm soát, reader có thể tái chấp nhận value cũ. **Dữ liệu quyết định correctness không nên bị coi như một key cache tùy ý mất được**.

### 12.2. Redis Cluster và thay đổi topology

Nếu Redis cluster đang rebalance, key distribution/latency thay đổi cùng lúc deployment, việc suy nguyên nhân từ hit rate rất khó. Theo dõi node/shard metrics, client timeout, origin QPS, và tránh gộp migration schema + migration topology trong cùng release nếu có thể.

## 13. Khi nào chia sẻ cùng value schema?

Nếu v2 chỉ thêm một optional field:

```json
{"sku":"A","name":"Keyboard","priceMinor":1200000}
```

sang:

```json
{
  "sku":"A",
  "name":"Keyboard",
  "priceMinor":1200000,
  "badge":null
}
```

có thể giữ chung key **chỉ nếu**:

- Old JSON reader bỏ qua field lạ hoặc đã cấu hình tương thích.
- New reader có default/validation khi missing field.
- Trường mới không thay ý nghĩa trường cũ.
- Old writer không xóa/ghi đè một trường cần thiết của new reader.
- Authorization và key identity không đổi.
- Old/new codec, null handling và test backward/forward đều PASS.

### 13.1. Những thay đổi JSON không hiển nhiên an toàn

- Enum mới `PREORDER` khiến old enum parser throw.
- Number từ integer sang string.
- Giá từ integer VND sang decimal USD mà giữ tên field.
- Field `nullable` giờ bắt buộc.
- `List` thay từ sorted IDs sang set.
- Polymorphic deserialization có whitelist quá rộng.
- Old serializer ghi missing field khiến new reader áp default sai.

**Tương thích cú pháp không bằng tương thích ngữ nghĩa.**

## 14. Tư duy expand → migrate → contract

Khi cần thay đổi lớn, rollout theo các pha:

```mermaid
flowchart TD
    A[Expand: thêm reader/codec hỗ trợ an toàn] --> B[Deploy mixed versions, giữ contract old]
    B --> C[Migrate: bật v2 keys/writers, prewarm có budget]
    C --> D[Observe: v2 hit/load/decode, stale, quyền]
    D --> E{Ổn định và rollback readiness?}
    E -->|Không| F[Stop rollout / safe bypass / rollback theo policy]
    E -->|Có| G[Contract: ngừng old writers/readers]
    G --> H[Chờ drain/TTL và dọn namespace cũ an toàn]
```

Đây là khung thực hành, không phải “đổi key trong một commit rồi xong”.

### 14.1. Expand — làm reader chịu được giai đoạn chuyển

Có thể triển khai explicit decoder hỗ trợ old/new schema trước khi writer phát new value **nếu read compatibility an toàn**. Hoặc chỉ thêm code hỗ trợ v2 key mà vẫn chưa bật lưu v2. Không được mở legacy fallback cho key thiếu tenant/permission.

### 14.2. Migrate — giới thiệu v2 theo traffic/capacity budget

- Bật v2 key cho canary pods.
- Warm v2 bằng traffic thực hoặc bounded prewarm.
- Giám sát L2 MISS, origin QPS, DB wait, payload bytes.
- Nếu dual-write, xem partial failures và order.
- Bảo đảm writes/events từ v1 vẫn được xử lý đúng trong giai đoạn co-existence.

### 14.3. Contract — chỉ xóa legacy sau khi chắc chắn hết consumer

- Xác nhận không còn old web pods, scheduled jobs, consumers/CLI tools.
- Xác nhận rollback window đã kết thúc hoặc old release không cần legacy data.
- Dừng write v1; tắt dual-read.
- Dọn v1 keys sau TTL/drain, có kiểm soát tốc độ/capacity.
- Giảm code compatibility và metrics theo old namespace.
- Giữ lịch sử migration và lesson learned trong runbook.

## 15. Lập compatibility matrix trước khi rollout

Một kế hoạch nâng từ v1 sang v2 cần trả lời **cụ thể theo đường đọc và đường ghi**:

| Tình huống | Old app v1 | New app v2 | Điều kiện PASS |
| --- | --- | --- | --- |
| V1 đọc entry do W1 ghi | Có | Không liên quan | Backward baseline đúng |
| V1 đọc entry do W2 ghi cùng key | Có thể | Không liên quan | Chỉ bật nếu forward compatible thật |
| V2 đọc entry do W1 ghi | Không liên quan | Có thể | Legacy adapter đủ schema/scope/freshness |
| V2 đọc entry do W2 ghi | Không liên quan | Có | Baseline v2 đúng |
| W1 và W2 ghi cùng key | Có | Có | Không lùi version, không trộn representation |
| W1/W2 ghi namespace riêng | Có | Có | Mỗi reader chỉ đọc namespace hợp lệ |
| Old invalidate key | Có | Có thể | V2 quan sát event/invalidation tương ứng |
| New invalidate key | Có thể | Có | Old L1/L2 không phục vụ stale quá SLA |
| Rollback về v1 | Có | Ngừng/bớt | V1 còn đọc được data/DB và đúng policy |
| V2 hotfix thay key schema lần nữa | Có thể | Có thể | Các consumers không nhầm namespace |

### 15.1. Điểm quyết định chính

Nếu cả hai releases có thể ghi vào cùng key, phải chứng minh:

- Old và new value **cùng ý nghĩa**, không chỉ parse được.
- Old/new writers không tạo invalid JSON cho nhau.
- Thứ tự ghi không làm cache lùi sourceVersion.
- Các invalidation events tới được mọi phiên bản cần chúng.
- TTL/permission changes không bị old writer kéo dài không đúng.

Nếu không thể chứng minh, **tách key namespace** và kiểm soát tải cold-start thường an toàn hơn.

### 15.2. Dịch vụ phụ cũng là producers

Không chỉ API server: scheduler, batch sync, message consumer, index builder, admin CLI và migration job có thể giữ code v1. Liệt kê mọi producer/consumer thực tế trước khi tuyên bố v1 đã rút khỏi hệ thống.

## 16. Dual-read từ v2 sang v1: chỉ khi legacy value an toàn

Dual-read theo thứ tự:

```mermaid
flowchart TD
    A[Request authorized for tenant/view] --> B[GET k2]
    B --> C{V2 value hợp lệ?}
    C -->|Có| D[Return v2]
    C -->|Không/MISS| E{Legacy fallback được security review?}
    E -->|Không| F[Load authoritative source]
    E -->|Có| G[GET k1]
    G --> H{Đủ tenant, scope, schema, validUntil?}
    H -->|Không| F
    H -->|Có| I[Convert to safe v2 projection]
    I --> J[Bounded promote k2 with remaining TTL]
    J --> D
    F --> K[Validate, publish k2, return]
```

**Thứ tự quan trọng:** authorization phải chạy trước mọi HIT. Nếu Redis timeout, không coi là key MISS rồi âm thầm đọc legacy; đó là CACHE_ERROR, cần fallback protocol riêng có origin budget.

### 16.1. Điều kiện phải dừng dual-read ngay

- Legacy key chỉ theo resource ID trong khi v2 yêu cầu tenant/visibility.
- Old value chứa field đã bị cấm trong new projection.
- Old timestamps không tin cậy, không thể chứng minh hard freshness.
- Old permission ALLOW có thể còn tồn tại sau revoke.
- Old JSON ambiguous currency/price units.
- Old sourceVersion không thể so với new watermark.
- Legacy decode có nguy cơ unsafe deserialization.

Một v1 HIT không đủ là bằng chứng value phù hợp. Với profile riêng tư, một MISS tạm thời thường **rẻ hơn** một sự cố rò rỉ.

### 16.2. Đếm các kết quả khác nhau

```text
v2_cache_lookup_total{result=hit|miss|stale|error}
legacy_fallback_total{result=safe_hit|reject|miss|error}
legacy_promotion_total{result=success|rejected|error}
origin_load_total{reason=both_miss|stale|error}
```

Những tên metric này là quy ước minh họa, không tự xuất hiện trong Spring/Micrometer.

### 16.3. Điều kiện stop

Đặt deadline cụ thể trong rollout plan:

```text
T0 + release window:
  tất cả writers cũ đã ngừng
  legacy reads gần 0 và không có scheduled consumer old
  rollback window đóng
  v1 TTL/retention được đánh giá
  tắt legacy fallback bằng flag
```

Dual-read “tạm thời” mà không có sunset date thường trở thành debt kéo dài và khó đảm bảo xóa dữ liệu.

## 17. Dual-write: vì sao ghi cả k1 và k2 không đơn giản?

Một writer v2 muốn giữ old readers hoạt động:

```text
Database source v42
   ├── convert to old ProductCardV1 -> SET k1
   └── convert to new ProductCardV2 -> SET k2
```

**Dual-write chỉ nên dùng khi:**

- Old projection có thể được tạo chính xác từ nguồn **mới**.
- Không làm lộ dữ liệu mới cho old audience.
- Old writer không ghi đè k1 bằng snapshot nguồn cũ sau đó.
- Có cách xử lý khi một SET thành công nhưng SET kia thất bại.
- TTL/validUntil đúng cho cả hai, không có nguồn stale bị kéo dài.
- Invalidation vẫn xử lý được khi 1/2 namespaces tồn tại.
- Các ứng dụng old còn đủ an toàn để rollback.

### 17.1. Dual-write không atomic mặc định

```text
SET k2(v42) -> SUCCESS
SET k1(v42 legacy projection) -> TIMEOUT
```

Hệ thống đang có state không đồng bộ. Đây thường là **cache best-effort**, không cần transaction ACID giữa hai SET nếu authoritative source vẫn có thể load lại; nhưng cần metrics/TTL/fallback rõ và không để security-critical read dùng old data sai.

Redis MULTI/Lua có thể atomic **trong điều kiện cùng transaction/node/key slot phù hợp**, nhưng không làm DB + Redis thành một transaction chung, không tự phát invalidation tới Caffeine hoặc CDN.

### 17.2. Không dùng dual-write cho permission semantics nguy hiểm

Nếu v1 key theo global product ID và v2 thêm tenant, viết vào k1 bản tenant-specific sẽ làm old reader của tenant khác thấy sai. **Đừng dual-write legacy representation nếu không thể giữ nghĩa cũ an toàn.**

### 17.3. Alternative: source-of-truth refill

Khi nguồn đọc được trong budget, để v1 tiếp tục tự load k1 và v2 tự load k2, không dual-write. Tốn nguồn hơn trong overlap nhưng giảm coupling và an toàn hơn nếu hai contract khác biệt rõ.

## 18. Shared key rollout: chỉ khi đã chứng minh backward/forward compatibility

Giữ nguyên key `product:t1:SKU123` với hai serializers có thể hợp lý khi:

- V1 JSON reader bỏ unknown optional fields.
- V2 reader xử lý missing optional fields.
- Business meaning/value type không đổi.
- TTL/freshness policy không đổi hoặc tương thích hơn theo contract.
- V1 writer có thể thay value mà v2 vẫn đọc đúng.
- Serialization không tạo enum/type mới khiến old code văng lỗi.
- Security scope không đổi.

### 18.1. Thứ tự deploy khi value format thay đổi

Một pattern nếu backward/forward đã được thiết kế:

1. Triển khai **readers hỗ trợ cả v1/v2** nhưng writers vẫn ghi v1.
2. Xác minh toàn fleet có readers tương thích.
3. Bật writer v2.
4. Quan sát decode/error/TTL/version.
5. Kết thúc rollback window.
6. Bỏ v1 codec nếu không còn producer v1 và legacy entries đã drain.

Nhưng nếu `R1` không đọc được `W2`, không được bật writer v2 khi R1 còn nhận traffic **trên cùng key**. Khi không thể sắp xếp tương thích, tách namespace.

### 18.2. “Thêm optional field” vẫn cần test

Old reader Jackson có thể được cấu hình fail on unknown properties; enum handling có thể strict. Không suy parse behavior từ tính chất JSON mà không test chính library/configuration đang chạy.

## 19. Spring Cache: tách cache names giữa các hợp đồng

Một chiến lược rõ là để reader old dùng `productCardV1`, reader new dùng `productCardV2`:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductReaderV2 {
    private final ProductRepository repository;

    public ProductReaderV2(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCardV2",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductCardV2 load(ProductKeyV2 key) {
        return repository.readV2(key.tenantId(), key.sku());
    }
}
```

`ProductRepository`, `ProductCardV2`, `ProductKeyV2` là application types minh họa. `ProductKeyV2` cần immutable key, tenant/visibility đã xác thực từ use case, canonical representation nhất quán.

### 19.1. Cache name khác nhau không luôn đủ

Nếu Redis serializer dùng common prefix không có tên cache:

```text
productCardV1 + key=SKU123 -> Redis SKU123
productCardV2 + key=SKU123 -> Redis SKU123
```

vẫn có collision. Xác minh **Redis key prefix thực tế của cache manager**, không chỉ annotation cacheName.

### 19.2. Hai cache names cùng CacheManager không tự có TTL riêng

`CaffeineCacheManager("productCardV1","productCardV2")` với cùng builder thường dùng cùng expiry/maxSize settings cho các caches đó. Nếu cần v1 TTL khác v2, cấu hình những `CaffeineCache` cụ thể, cache-specific custom manager hoặc cache adapters khác; **test configuration thực sự**, không suy từ tên cache.

### 19.3. Auth nằm ngoài cached method

```text
Controller
  -> ProductUseCase.get(actor, tenant, sku)
        -> authorization.assertCanRead(actor, tenant, sku)
        -> ProductReaderV2.load(verified ProductKeyV2)
```

Nếu auth ở trong body `@Cacheable`, HIT có thể bỏ qua nó. Versioned key không thay ranh giới bảo mật.

### 19.4. Spring proxy/self-invocation

Trong proxy mode thông thường, `this.load(...)` từ cùng bean có thể bỏ qua caching interceptor. Trong rollout, điều này khiến canary metrics “khác phiên bản” dù key giống nhau. Integration test phải gọi qua Spring-managed proxy, verify source loads.

## 20. Ví dụ Java: typed key và immutable DTO v2

```java
public record ProductKeyV2(
        String tenantId,
        String sku,
        String visibilityScopeId) {}

public record ProductCardV2(
        String sku,
        String displayName,
        long priceMinor,
        String currency,
        long sourceVersion) {}
```

Key phải có verified scope; nếu ProductCard thực sự public trong tenant thì `visibilityScopeId` có thể là một approved public-tenant scope. Không đưa client-controlled role hoặc token vào key.

### 20.1. Factory theo contract

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class ProductKeyFactory {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");

    public ProductKeyV2 create(
            VerifiedProductAccess access, String sku) {
        return new ProductKeyV2(
                safe(access.tenantId()),
                safe(sku),
                safe(access.visibilityScopeId()));
    }

    private static String safe(String value) {
        Objects.requireNonNull(value);
        if (!ID.matcher(value).matches()) {
            throw new IllegalArgumentException("invalid ID");
        }
        return value;
    }
}
```

`VerifiedProductAccess` là type minh họa do authorization layer phát hành. Đừng tự tạo nó từ header `X-Tenant-Id`. Nếu có permissionEpoch/ACL thay đổi và representation phụ thuộc quyền, cần đưa epoch vào key hoặc authoritative gate tương ứng.

### 20.2. Không dùng toString làm Redis key

`ProductKeyV2.toString()` hoặc Java native serialization có thể thay sau refactor. Tạo canonical serializer versioned, ví dụ:

```text
shop:prod:product:card:k2:t1:scope-public:SKU123
```

Chỉ dùng dấu `:` trực tiếp khi các thành phần đã được validate không chứa `:`. Nếu IDs tự do, dùng length-prefix/canonical binary encoding/digest sau chuẩn hóa.

## 21. Redis adapter: read validation trước khi coi là HIT

Một adapter dùng `StringRedisTemplate`, fixed-schema codec và envelope:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public record ProductEnvelopeV2(
        int schemaVersion,
        String tenantId,
        String sku,
        String visibilityScopeId,
        long sourceVersion,
        long validUntilEpochMillis,
        ProductCardV2 value) {}

public interface ProductV2Codec {
    ProductEnvelopeV2 decode(String serialized);
    String encode(ProductEnvelopeV2 envelope);
}

public final class ProductV2Cache {
    private final StringRedisTemplate redis;
    private final ProductV2Codec codec;
    private final ProductKeyFactory keys;

    public ProductV2Cache(
            StringRedisTemplate redis,
            ProductV2Codec codec,
            ProductKeyFactory keys) {
        this.redis = redis;
        this.codec = codec;
        this.keys = keys;
    }

    public ProductCardV2 find(
            VerifiedProductAccess access, String sku,
            long nowMillis, long minSourceVersion) {

        ProductKeyV2 identity = keys.create(access, sku);
        String key = v2Key(identity);
        String serialized = redis.opsForValue().get(key);

        if (serialized == null) {
            return null;  // True MISS; not Redis ERROR.
        }

        ProductEnvelopeV2 env = codec.decode(serialized);

        if (env.schemaVersion() != 2
                || !identity.tenantId().equals(env.tenantId())
                || !identity.sku().equals(env.sku())
                || !identity.visibilityScopeId().equals(
                        env.visibilityScopeId())
                || env.sourceVersion() < minSourceVersion
                || nowMillis >= env.validUntilEpochMillis()) {
            // Report schema/scope/stale rejection; do not serve.
            return null;
        }
        return env.value();
    }

    public void put(
            VerifiedProductAccess access, String sku,
            ProductEnvelopeV2 env,
            Duration boundedTtl, long nowMillis) {

        ProductKeyV2 identity = keys.create(access, sku);
        if (env.schemaVersion() != 2
                || !identity.tenantId().equals(env.tenantId())
                || !identity.sku().equals(env.sku())
                || !identity.visibilityScopeId().equals(
                        env.visibilityScopeId())
                || nowMillis >= env.validUntilEpochMillis()
                || boundedTtl.isNegative()
                || boundedTtl.isZero()) {
            throw new IllegalArgumentException("invalid snapshot");
        }

        long remainingMillis =
                env.validUntilEpochMillis() - nowMillis;
        long ttlMillis = Math.min(
                remainingMillis, boundedTtl.toMillis());

        if (ttlMillis <= 0) {
            return; // Do not publish expired data.
        }

        redis.opsForValue().set(
                v2Key(identity), codec.encode(env),
                Duration.ofMillis(ttlMillis));
    }

    private String v2Key(ProductKeyV2 id) {
        return "shop:prod:product:card:k2:"
                + id.tenantId() + ":"
                + id.visibilityScopeId() + ":"
                + id.sku();
    }
}
```

**Ví dụ có chủ đích giới hạn phạm vi:**

- `VerifiedProductAccess` là verified authority object. Authorization bên ngoài `find` luôn phải thực hiện trước cache usage.
- `ProductV2Codec` phải là **fixed-schema safe serializer**, không bật polymorphic deserialization rộng hoặc Java native serialization không kiểm soát.
- `find` trả `null` cho một value bị reject chỉ để minh họa luồng đọc; production cần phân biệt MISS, STALE, SCHEMA_ERROR và SCOPE_REJECT trong metrics/log/typed outcome.
- Redis GET timeout/decoder exception **không phải MISS** và không được silently swallow.
- `put` dùng hard deadline nhưng **chưa chống writer cũ ghi v41 đè v42** nếu nhiều writers cùng k2; production cần compare-and-publish khi consistency contract yêu cầu.
- Không có invalidation L1, CDC/outbox, capacity policy hoặc encryption; phải được tích hợp khi cần.
- `Math.min` với milliseconds có thể bị ảnh hưởng bởi clock skew; dùng server/authority time và budgets phù hợp.
- Một value `schemaVersion=2` không tự chứng minh representation ngữ nghĩa đúng; tests phải xác minh business contract.

### 21.1. Không put từ legacy chỉ vì decode được

V2 cache adapter ở trên **không đọc k1**. Nếu thêm legacy bridge, kiểm tra cả identity/visibility, sourceVersion, validUntil và provenance; nếu old key thiếu tenant, **không có cách ghép tenant client vào old value để tự biến nó thành an toàn**.

## 22. Blue–green và canary với hai keyspaces

Một chiến lược giảm coupling:

```text
Blue old:
  read/write product:card:k1:...

Green new:
  read/write product:card:k2:...

Database/source:
  authoritative for both
```

Điểm mạnh:

- Old reader không bị v2 serializer phá.
- Rollback chỉ chuyển traffic về old app.
- Có thể quan sát memory/hit/miss theo namespace.

Giới hạn:

- Hai namespaces tạo **double memory** trong overlap.
- Các versions có thể hiển thị dữ liệu khác nhau nếu không cùng freshness/policy.
- Backend nguồn có thể bị double loads.
- Rollback old app phải vẫn tương thích schema nguồn và security policy mới; tách key không cứu lỗi này.
- Shared Redis resource cạnh tranh memory/CPU; blue/green app không tự cô lập cache hạ tầng.

### 22.1. Canary nên bật chậm theo SLO

Ví dụ ramp **1% → 5% → 20% → 50% → 100%** chỉ là minh họa, không phải ngưỡng áp dụng mọi tổ chức. Mỗi bước cần quan sát đủ traffic/reuse và cache freshness, kiểm soát error budget và rollback readiness.

### 22.2. Shadow prewarm có ranh giới

Có thể gọi new reader trong nền để xây k2 mà không phục vụ user response, nhưng:

- Phải có **authorization/policy và data minimization** hợp lệ.
- Không dùng production requests để ghi raw credentials/PII ngoài scope.
- Bounded origin QPS/concurrency, không làm nguồn quá tải.
- Không để shadow writer cũ ghi invalid v2.
- Có cách tắt nhanh, telemetry và expiration.
- Không coi shadow output đúng chỉ vì nó deserialize.

## 23. Race giữa writers cũ và mới

Trường hợp cùng key:

```mermaid
sequenceDiagram
    participant O as Old Loader v1
    participant DB as Source
    participant N as New Writer v2
    participant C as Cache
    O->>DB: Read sourceVersion=41
    DB-->>O: v41
    Note over O: O chậm
    N->>DB: Commit v42
    N->>C: Put v42 / invalidate
    O->>C: SET v41 muộn
    Note over C: Nếu unconditional SET, cache lùi v41
```

### 23.1. Namespace riêng giúp gì?

Nếu v1 chỉ ghi `k1` và v2 chỉ ghi `k2`, old v41 không ghi đè trực tiếp v2 k2. Nhưng:

- V2 **dual-read k1** có thể lại lấy v41 nếu fallback không validate.
- V1 request vẫn có thể serve v41 trong khi old pods còn traffic.
- Event invalidation không tới L1 old pod có thể giữ dữ liệu cũ.
- Khi rollback, old app có thể serve v41.

Vì vậy tách namespace **giảm coupling**, không giải quyết mọi consistency requirement.

### 23.2. Conditional publish và watermark

Khi nhiều writers ghi chung một namespace và cần monotonic sourceVersion, chỉ publish nếu version mới không thấp hơn version có hiệu lực. Có thể dùng Redis Lua/transaction/CAS phù hợp để so với version trong entry, nhưng:

- Nếu key v42 đã bị DEL/evict, version trong entry bị mất; v41 có thể publish lại.
- Nếu nguồn có tombstone/revoke, phải có watermark/generation từ authority đáng tin và không bị eviction tùy tiện.
- Cross-region/replica lag cần chính sách riêng.
- Đồng hồ wall-clock không thay sourceVersion monotonic/fencing token.

### 23.3. Đừng dựa vào “last write wins” cho correctness

“Request nào đến Redis sau thì thắng” chỉ phản ánh timing, **không phản ánh source freshness**. Một old loader chậm không được xem là snapshot mới hơn vì timestamp PUT đến sau.

## 24. Event invalidation trong cửa sổ coexistence

Một sự kiện thay đổi product:

```json
{
  "eventType": "ProductChanged",
  "eventSchemaVersion": 2,
  "tenantId": "t1",
  "sku": "SKU123",
  "sourceVersion": 42,
  "committedAt": "2026-12-05T03:00:00Z"
}
```

Event consumers v1/v2 có thể khác:

- V1 hiểu `ProductChanged` v1 nhưng không hiểu new fields.
- V2 biết thêm query generation và role-related invalidation.
- Một số old pods nghe Redis Pub/Sub, new pods nghe message broker.
- Event đến duplicate/out-of-order.
- Consumer down khi event được phát.
- Cache còn trên Caffeine L1 ở các pods không nhận event.

### 24.1. Hợp đồng event cần versioned và backward-compatible

- Event schema có version và rõ required/optional fields.
- Old consumers được test với new event trước khi publish.
- Nếu không backward-compatible, dùng separate topics/event bridge cho giai đoạn mixed.
- Event idempotent, chứa identity đúng tenant/projection.
- Không dùng raw PII/tokens trong event nếu không cần.
- SourceVersion giúp reject events cũ.
- Có retry, dead-letter/lag monitoring nếu delivery cần durable.

### 24.2. Redis Pub/Sub không phải durable invalidation guarantee

Redis Pub/Sub có thể mất message khi subscriber disconnect; keyspace notifications cũng không phải durable log. Nếu cần không bỏ sót invalidation sau DB commit, cân nhắc transactional outbox/event log + reconciliation/TTL fallback. `@TransactionalEventListener(AFTER_COMMIT)` giúp after-commit callback trong process nhưng không tự durable qua crash.

### 24.3. Hai namespaces cùng được invalidate thế nào?

Có thể chọn:

- Event consumer v1 invalidate `k1`, v2 invalidate `k2`.
- Một compatibility consumer biết cả hai formats và xóa cả hai khi đủ scope.
- Dựa vào short TTL chỉ khi business freshness contract cho phép.
- Generation key làm old queries không được dùng lại sau source revision đổi.

Đừng dùng `DEL product:SKU123` mà tưởng đã xóa cả `product:card:k1...`, `product:card:k2...`, Caffeine các pods và cached search result pages.

## 25. Cache stampede khi khởi động namespace v2

Khi release v2 chuyển sang `k2`, tất cả `k2` có thể chưa tồn tại:

```text
Before deploy:
  L1 v1 HIT = 90%
  Redis k1 HIT = 85% of v1 L1 misses

Immediately after switch:
  L1 v2 cold
  Redis k2 cold
  many requests -> origin
```

Các rủi ro:

- DB CPU/IO, connection pool wait và p99 tăng.
- Hot keys bị gọi song song bởi nhiều pods.
- Cache SET v2 cũng làm Redis CPU/network/memory tăng.
- Retry amplification có thể biến một failure thành storm.
- Temporary dual-write tạo thêm write pressure.

### 25.1. Chống stampede và giới hạn nguồn

- L1 per-key single-flight trên một JVM.
- Khi cần, Redis/distributed coordination có fencing/TTL/owner semantics phù hợp; không mặc định một lock đơn giản bảo đảm correctness.
- Origin bulkhead/rate limiter **sau coalescing** để followers không giữ permits vô ích.
- Bounded queue, timeout/deadline, retry budget/circuit breaker.
- Bounded prewarm cho known hot keys sau security validation.
- Rollout traffic ramp để hạn chế simultaneous cold traffic.
- Capacity headroom và kiểm thử 100 hot keys/100.000 unique keys khác nhau.

### 25.2. Không prewarm mọi query

Query cache nhiều filter/sort/page có cardinality rất cao; prewarm toàn bộ làm tăng tải nhưng ít reuse. Đo hot set và chọn selective admission, chỉ warm những keys có dự báo reuse hợp lý.

## 26. Dung lượng Redis khi giữ v1 và v2 cùng lúc

Một ước tính đơn giản:

```text
Old namespace:
  1.000.000 entries × 2 KiB ≈ 1,91 GiB payload

New namespace:
  1.000.000 entries × 3 KiB ≈ 2,86 GiB payload

Combined payload ≈ 4,77 GiB
```

Đây **chỉ là payload bytes**, chưa gồm Redis key/metadata/allocator overhead, fragmentation, replicas, AOF/replication buffers và memory pressure. Số thực phải đo theo Redis deployment.

### 26.1. Eviction trong overlap

- `maxmemory` có thể đẩy cả k1 lẫn k2 ra trước TTL.
- V2 namespace lạnh và lớn có thể làm k1 hit rate giảm, gây ảnh hưởng old traffic.
- `noeviction` có thể làm cache PUT v2 fail dù `evicted_keys` không tăng.
- Một shard hot có thể hết memory trước toàn cluster.
- Caffeine L1 per-pod cũng cần headroom; rolling pods có thể tăng tổng heap footprint.

### 26.2. Biện pháp

- Giới hạn TTL, capacity và per-namespace quota/placement khi khả thi.
- Đo payload size thực và key cardinality.
- Test load peak mixed-version.
- Xem tách Redis instances nếu blast radius/security cần.
- Dọn legacy theo lịch có budget, không scan/xóa toàn keyspace bừa bãi.
- Đảm bảo control state như generation/watermark không bị eviction gây correctness failure.

## 27. Metrics và dashboard cho mixed-version deployment

Đừng chỉ có một “cache hit rate 95%” toàn hệ thống. Tối thiểu:

| Nhóm | Metric/chiều nhìn |
| --- | --- |
| Deployment | App release, pod age, old/new active instances |
| Lookup | HIT/MISS/STALE/ERROR/BYPASS theo cacheName, tier, namespace version |
| Legacy migration | Legacy fallback accepted/rejected, promotion success/failure |
| Serialization | Decode error, unsupported schema, type/field validation rejects |
| Data correctness | sourceVersion regression, hard deadline rejects, stale served |
| Security | Cross-tenant/scope rejects, auth-on-HIT test, permission epoch mismatches |
| Source | Actual origin LOAD QPS, success/failure, latency p95/p99 |
| Stampede | Coalesced waiters, loader concurrency, bulkhead rejection |
| Invalidation | Commit-to-invalidation lag, duplicates/failures, pod propagation |
| Capacity | Redis used memory/RSS/evicted_keys, namespace keys/bytes, L1 heap/GC |
| API | Request p95/p99, 5xx/503, rate/traffic split canary vs stable |
| Rollback | Old reader compatible with DB, legacy namespace retention/readiness |

### 27.1. Ví dụ low-cardinality tags

```text
cache="productCard"
tier="redis_l2"
key_schema="k2"
app_release="v2"
result="stale"
```

Không dùng raw cache keys, tenant/user IDs, email, bearer tokens hoặc arbitrary query strings làm metric labels vì rủi ro cardinality và privacy.

### 27.2. Phân biệt storage HIT và valid HIT

Redis có key v1 nhưng v2 reader reject vì old schema hoặc sourceVersion. Đừng tính là successful business HIT chỉ vì Redis GET có bytes; tách `storage_hit` và `validation_rejected{reason}` hoặc typed outcomes.

### 27.3. Tính hit rate đúng mẫu số

Nếu L1 HIT 80% và L2 HIT 75% **trên số L1 MISS**, tỷ lệ cache-served tổng là:

\[
H = 0.80 + (1-0.80)\times0.75 = 0.95
\]

Tuy nhiên mixed deployment có error, bypass, legacy fallback và stale rejects; mô hình này chỉ đúng khi các assumptions của đường đọc tuần tự được đáp ứng. Đừng cộng 80%+75%.

## 28. Một ví dụ sizing cold-start và source budget

Giả sử workload tại app:

```text
10.000 requests/s
Old valid overall hit = 95%
Old origin logical miss = 5%  -> 500/s

New k2 hoàn toàn cold lúc chuyển:
  10.000 requests/s -> có thể tạo nhiều logical misses

DB safe budget:
  1.200 actual loads/s
```

Nếu mọi request cold thành source load, yêu cầu lên tới 10.000/s, vượt budget **8,3 lần**. Single-flight giảm số loads cho cùng key, nhưng không bảo đảm đủ với high-cardinality traffic.

### 28.1. Biện pháp trước rollout

- Chọn canary traffic ban đầu trong budget.
- Prewarm những hot keys được phép cache, có concurrency/rate cap.
- Đặt origin bulkhead, timeout và retry budget.
- Theo dõi `actual_source_loads/s`, không suy chỉ từ MISS.
- Có rollback/bypass policy: rollback có thể dùng lại k1 còn nóng **nếu k1 vẫn đúng security/freshness**.
- Nếu cần cutover nhanh, tăng capacity nguồn có kế hoạch hoặc kéo dài giai đoạn warming.

## 29. Runbook rollout từng bước có điểm kiểm soát

Một kế hoạch triển khai nên thể hiện **ai quyết định**, **đo gì**, **dừng khi nào** và **rollback ra sao**.

### 29.1. Trước khi deploy: inventory và compatibility review

- [ ] Liệt kê old/new web pods, jobs, event consumers, administrative scripts.
- [ ] Phân loại những cache names/namespaces thay đổi.
- [ ] Xác nhận key identity chứa tenant/visibility/canonical params.
- [ ] Lập ma trận `R1/W1`, `R1/W2`, `R2/W1`, `R2/W2`.
- [ ] Xác định rollback binary/database schema compatibility.
- [ ] Tài liệu hóa value envelope, sourceVersion, validUntil, queryRevision.
- [ ] Chốt strategy: shared key, k2, dual-read, dual-write hoặc no-cache.
- [ ] Có stop conditions về API p99, error budget, origin QPS, stale/permission violations.
- [ ] Redis/Caffeine capacity headroom trong overlap đủ.
- [ ] Test security scope, old reader/new writer, partial writes, event ordering PASS.
- [ ] Có owner cho deploy, database, Redis và security response.

### 29.2. Expand

1. Deploy code/codec hỗ trợ migration **chưa bật writer v2** nếu dùng shared format.
2. Bật metrics namespace/schema/version, cùng tracing có redaction.
3. Xác minh không làm old readers fail.
4. Nếu DB cần expand schema, làm theo thứ tự đảm bảo cả releases tương thích.
5. Giữ feature flag có trạng thái rõ và rollback-safe.

### 29.3. Migrate

1. Bật v2 cho một phần traffic có kiểm soát.
2. Theo dõi valid HIT, decode errors, rejects, origin LOAD, capacity, p99.
3. Bật prewarm/dual-read/dual-write **chỉ nếu đã qua review**.
4. Kiểm tra events từ cả old/new writers đến mọi consumers.
5. Giữ old readers/writers khi còn traffic thực sự; không xóa k1 sớm.
6. Tăng canary theo error budget và mức warm thực tế.

### 29.4. Contract

1. Xác nhận không còn old producers hoặc đường rollback đòi chúng.
2. Ngừng dual-write và legacy fallback bằng flag.
3. Quan sát legacy lookup/publish metrics về 0 theo khoảng đủ dài.
4. Đợi TTL/drain theo retention policy.
5. Dọn legacy namespace bằng cơ chế bounded; không gián đoạn shared Redis.
6. Gỡ temporary compatibility code trong release riêng.
7. Cập nhật runbook và regression tests cho migration tiếp theo.

### 29.5. Stop/go gates minh họa

| Gate | GO khi | STOP/ROLLBACK khi |
| --- | --- | --- |
| Correctness | Không có cross-tenant/permission violations | Bất kỳ lộ scope hoặc stale vượt policy |
| Decode | Unsupported schema được xử lý an toàn | Decode errors tăng, user impact |
| API | p95/p99/error budget trong ngưỡng đã định | Latency/errors vượt budget |
| Source | Actual LOAD nằm trong safe QPS/concurrency | DB pool wait/timeouts tăng nguy hiểm |
| Memory | Redis/L1 còn headroom | Eviction churn hoặc cache SET fail |
| Event | Invalidation lag trong SLA | Duplicate/out-of-order làm hồi sinh stale |
| Rollback | Old binary còn đọc được DB và đúng auth policy | Old binary có security/freshness defect |

Ngưỡng cụ thể phải xuất phát từ SLO/benchmark, không có con số mặc định áp dụng mọi hệ thống.

## 30. Rollback: khôi phục an toàn khác với khôi phục nhanh

“Trả traffic về v1” chỉ là rollback routing. **Rollback an toàn** đòi hỏi v1 còn đáp ứng data schema và security policy hiện hành.

### 30.1. Case A: V1/V2 keyspaces tách và v1 còn hợp lệ

```text
v1 reads/writes k1
v2 reads/writes k2
DB schema backward-compatible
permissions unchanged
```

Có thể route về v1, v1 dùng k1 nếu entries còn fresh/hợp lệ. Kiểm tra k1 TTL, invalidation sau các writes v2 và L1 old pods nếu còn sống.

**Rủi ro:** k1 chứa snapshot cũ chưa nhận event do v2 đổi event schema. Nếu không chứng minh freshness, phải purge/bypass k1 và load nguồn.

### 30.2. Case B: V2 thay permission semantics

```text
V1 allowed visibility A
V2 policy revoked A
```

Rollback v1 binary có thể **không được phép** nếu nó trả dữ liệu theo policy cũ. Cần:

- Giữ security authority/permission gateway mới.
- Tắt cache/feature hỏng mà không rollback policy security-critical.
- Dùng hotfix/forward fix nếu old release không thể đảm bảo quyền.
- Purge invalid legacy entries và có incident response nếu đã leak.

**Không ưu tiên availability bằng cách phục vụ cached ALLOW đã bị revoke.**

### 30.3. Case C: V2 đã đổi DB schema không tương thích

Nếu v2 đã xóa cột/tables mà v1 cần, rollback app có thể fail ngay cả khi Redis k1 còn. Dùng **expand/contract DB migration** để không phá old schema trong rollback window; validate data semantics của backfill.

### 30.4. Các bước rollback thực tế

1. Khoanh vùng incident: cache decode, origin load, wrong value, Redis errors hay permission leak?
2. Nếu có leak, **stop serving unsafe content trước**, vô hiệu hóa affected cache path.
3. Freeze/ramp down v2 traffic/writers nếu phù hợp.
4. Xác định old release còn tương thích nguồn và security policy.
5. Nếu old keys không còn tin cậy, disable v1 cache hoặc purge targeted keys trước cutback.
6. Route traffic có kiểm soát, theo dõi origin QPS và p99 để tránh rollback stampede.
7. Kiểm tra event consumers, jobs và schema migrations không còn xung đột.
8. Giữ metrics, audit và incident chronology; không xóa bằng chứng có kiểm soát bừa bãi.
9. Không dọn v2 namespace vội nếu còn rollback-forward/hotfix cần dữ liệu hợp lệ và retention policy cho phép.
10. Sau ổn định, phân tích lỗi key/schema/protocol và cập nhật tests.

## 31. Ma trận kiểm thử tương thích trước release

| Test case | Input / Interleaving | Kỳ vọng |
| --- | --- | --- |
| R1 đọc W1 | Legacy key/JSON | Baseline đúng |
| R2 đọc W2 | V2 key/envelope | Valid HIT đúng |
| R2 đọc W1 | Legacy schema | Safe adapter hoặc reject/reload |
| R1 gặp W2 | Shared key nếu có | Không deserialize sai/trả nhầm |
| T1/T2 cùng SKU | Warm t1, request t2 | Không cross-tenant leak |
| ADMIN/MEMBER | Warm privileged, request limited | Không trả field vượt quyền |
| Revoke-on-HIT | Warm ALLOW, revoke | DENY theo SLA |
| Missing old `validUntil` | Legacy fallback | Reject nếu không chứng minh freshness |
| TTL k1→k2 | Legacy còn 5 giây | Không reset thành 60 giây |
| W1/W2 cạnh tranh | Old v41 đến sau v42 | Không phục vụ version regression |
| Key evicted | Watermark không có ở entry | Không hồi sinh v41 trái contract |
| Partial dual-write | SET k2 OK, k1 timeout | Request safe, lỗi được đo |
| Redis outage | GET timeout | ERROR riêng MISS, origin bounded |
| Caffeine pod B | B L1 còn v41, Redis v42 | Không serve stale quá SLA |
| Source rollback | DB transaction rollback | Không publish uncommitted v42 |
| Event retry | Duplicate ProductChanged | Idempotent, không sai version |
| Event lost/delayed | Consumer disconnect | Recovery/TTL trong SLA |
| Query result | Entity đổi filter/sort | Page membership/count đúng |
| Rolling schema | Old/new codec + null/enum | Fail-safe, compatible theo matrix |
| CDN old/new | Headers/ETag/Vary | Không trộn personal/public response |
| Canary cold-start | New k2 MISS burst | Source load dưới budget |
| Rollback | Old app reads source | Schema/permission compatible |
| Capacity overlap | K1+K2 gần maxmemory | Không xóa control state/DB overload |
| Security logs | Error on codec | Không log payload/PII/secret |

### 31.1. Đừng chỉ test JSON parse thành công

Một old value có thể parse được nhưng:

- Giá là đơn vị khác.
- Thiếu tenant.
- Có field nhạy cảm không nên cache.
- SourceVersion quá cũ.
- Permission đã revoke.
- `validUntil` đã quá hạn.
- Query page còn membership cũ.

Test phải xác nhận **semantics** và authorization trên HIT.

### 31.2. Test với bốn combinations old/new

Một CI/staging environment có thể dùng hai versions của reader/writer hoặc fixtures:

```text
W1 serialized sample -> R1
W1 serialized sample -> R2
W2 serialized sample -> R1 (nếu shared)
W2 serialized sample -> R2
```

Các golden fixtures phải có values khác nhau rõ để bắt silent type coercion, field defaults và missing security scope.

### 31.3. Ví dụ Testcontainers: hai namespaces không va nhau

Unit test hai chuỗi key khác nhau chưa chứng minh Redis client thật dùng đúng namespace. Có thể chạy test trên Redis cô lập trong CI với Testcontainers và Jedis (hoặc thay bằng Lettuce/Spring Data Redis đang dùng ở project):

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import redis.clients.jedis.Jedis;

@Testcontainers
class MixedVersionRedisIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);

    @Test
    void legacyAndNewKeysDoNotOverwriteEachOther() {
        String legacy = "shop:prod:product:card:k1:SKU123";
        String newer = "shop:prod:product:card:k2:t1:public:SKU123";

        try (Jedis client = new Jedis(
                redis.getHost(), redis.getMappedPort(6379))) {
            client.set(legacy, "legacy-v1");
            client.set(newer, "new-v2");

            assertEquals("legacy-v1", client.get(legacy));
            assertEquals("new-v2", client.get(newer));

            client.del(legacy);
            assertNull(client.get(legacy));
            assertEquals("new-v2", client.get(newer));
        }
    }
}
```

Test này **chỉ** xác nhận isolation ở cấp key/GET/SET/DEL. Một suite production còn phải dùng codec v1/v2 thật, TTL/PTTL, tenant/visibility validation, rollback reads, Redis timeout, stale write và multi-pod invalidation. Pin image/driver versions theo project, dùng synthetic values, không chạy trên Redis production hay nơi có dữ liệu thật.



## 32. JUnit 5: compatibility và ranh giới schema

Một ví dụ dùng DTO record từ hai schema, chủ động không cho v2 “suy” currency khi legacy không chứng minh được.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ProductCompatibilityTest {
    record LegacyProductV1(
            String sku, long priceMinor) {}

    record ProductCardV2(
            String sku, long priceMinor, String currency,
            long sourceVersion) {}

    @Test
    void legacyPayloadWithoutCurrencyCannotBeAutoPromoted() {
        LegacyProductV1 old =
                new LegacyProductV1("SKU123", 1000000);

        // New representation requires currency + sourceVersion.
        assertFalse(canSafelyPromote(old));
    }

    private boolean canSafelyPromote(LegacyProductV1 old) {
        // A real adapter needs trusted currency/source version
        // metadata, compatible key scope and hard validUntil.
        return false;
    }

    @Test
    void newValueMustKeepRequiredFields() {
        ProductCardV2 v2 = new ProductCardV2(
                "SKU123", 1000000, "VND", 42);
        assertEquals("VND", v2.currency());
        assertTrue(v2.sourceVersion() >= 42);
    }
}
```

**Giới hạn:** `canSafelyPromote` trong đây là intentionally conservative stub minh họa policy “không đủ metadata ⇒ reject”; production adapter phải nhận authority context và validation thật. Để kiểm tra JSON, dùng Jackson/codec thực tế của project với golden bytes. Test trên chỉ minh họa invariant business, không phải kiểm chứng serializer.

### 32.1. JUnit: tách key schema giữa releases

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VersionedKeyTest {
    @Test
    void newKeyNeverReusesLegacyGlobalKey() {
        String sku = "SKU123";
        String oldKey = "shop:prod:product:card:k1:" + sku;
        String newKey = "shop:prod:product:card:k2:t1:public:" + sku;

        assertNotEquals(oldKey, newKey);
        assertTrue(newKey.contains(":k2:t1:"));
    }

    @Test
    void twoTenantsMustNotShareV2Key() {
        String t1 = "shop:prod:product:card:k2:t1:public:SKU123";
        String t2 = "shop:prod:product:card:k2:t2:public:SKU123";

        assertNotEquals(t1, t2);
    }
}
```

Đây là **golden-format illustration**; test mạnh hơn nên gọi **real key factory** với hai verified scopes và kiểm tra actual Redis key bytes, không hardcode hai literals rồi tự chứng minh sự khác nhau.

### 32.2. JUnit: kiểm thử hard TTL khi promote

```java
import static org.junit.jupiter.api.Assertions.*;

class DeadlineTest {
    @org.junit.jupiter.api.Test
    void promotionNeverExtendsSourceDeadline() {
        long sourceValidUntilMillis = 60_000;
        long nowMillis = 55_000;
        long configuredV2TtlMillis = 60_000;

        long promotedTtlMillis = Math.min(
                configuredV2TtlMillis,
                Math.max(0, sourceValidUntilMillis - nowMillis));

        assertEquals(5_000, promotedTtlMillis);
    }

    @org.junit.jupiter.api.Test
    void expiredValueCannotBePromoted() {
        long remaining = Math.max(0, 60_000 - 61_000);
        assertEquals(0, remaining);
    }
}
```

Đoạn này dùng các mốc tương đối do test kiểm soát; với production cần kiểm tra clock skew, Redis PTTL và source authority deadline.

### 32.3. Test value compatibility với real codecs

Ngoài các unit tests, tạo fixtures serializations từ W1/W2 bằng **chính code/codec tương ứng phiên bản**, rồi cho R1/R2 đọc. Nếu JSON field lạ, null, enum hoặc numeric type gây lỗi, test sẽ bắt. Đừng tự mã hóa một fixture đơn giản không đại diện dữ liệu thật.

## 33. Fault injection: điều gì cần quan sát?

### 33.1. Redis GET/SET timeout

```text
GET k2 -> timeout
GET k1 -> optional? theo policy, KHÔNG coi timeout là MISS
Origin load -> chỉ trong budget
SET k2 -> timeout
Response -> kết quả nguồn hợp lệ hoặc controlled error
Metrics -> cache_error, publish_error, origin_load
```

Nếu Redis timeout 100% và 10.000 requests/s đồng loạt fallback DB, cần bulkhead/rate limiter/circuit breaker. Test không chỉ check exception mà check actual origin concurrency và API response.

### 33.2. Deserialize lỗi do mixed writers

- W2 ghi enum/type mới vào shared key.
- R1 đọc entry đó.
- Nếu R1 cannot decode, service phải fail-safe theo contract; không cache exception thành empty.
- Metrics `unsupported_schema`/`deserialize_error` tăng.
- Rollback plan phải biết shared keyspace đã “bị nhiễm” v2 payload; cân nhắc tách namespace hoặc targeted purge.

### 33.3. Invalidation event bị delayed

- W2 commit v42.
- Delay event đến Pod v1.
- Pod v1 L1 giữ v41.
- Assert behavior đúng freshness/revocation SLO.
- Khi event đến lại, consumer idempotent và không hạ epoch.

### 33.4. Pod termination lúc write

- DB commit thành công nhưng process crash trước cache PUT/DEL.
- Redis cache vẫn v41 cho đến event/reconciliation/TTL.
- Kiểm tra outbox/retry và stale gating.
- Không tuyên bố `@Transactional` + cache annotation tự là ACID.

### 33.5. Memory pressure

- K1/K2 cùng lưu hot keys.
- Redis `evicted_keys` tăng hoặc noeviction làm SET fail.
- Canary L2 HIT giảm, source LOAD tăng.
- Test origin budget và rollback readiness; không xóa toàn Redis để reset metrics.

## 34. Query cache, danh sách và phân quyền khi thay phiên bản

Cache detail `productById` có identity khác cache search page.

```text
k1 query:
  filter=category:keyboard, sort=price_asc, page=0

k2 query:
  tenant=t1, visibility=members, currency=VND,
  filter=category:keyboard, sort=price_asc, page=0,
  queryRevision=83
```

Một thay đổi query algorithm có thể:

- Đổi sorting tie-breaker.
- Thêm price conversion/currency.
- Đổi filter theo tồn kho/visibility.
- Thay count/facet semantics.
- Đổi cursor encoding hoặc stable pagination.

Nếu v2 fallback k1 mà không kiểm tra những dimensions mới, user có thể nhận **membership của audience khác**, page sai thứ tự hoặc currency sai. Không cố “sửa” bằng cách hydrate v2 ProductCards lên IDs từ v1 page: IDs/count/ranking vẫn có thể sai.

### 34.1. Test source change trong overlap

1. K1 có page kết quả ở revision r18.
2. W2 thay giá/visibility, index revision r19.
3. K2 query phải dùng r19 hoặc được invalidate trong SLA.
4. V1 readers chỉ được serve r18 nếu domain contract cũ còn cho phép.
5. Rollback test không làm stale page r18 thành source truth.

### 34.2. Key cardinality và memory

Thêm version + tenant + principal + filter/sort/page có thể nhân số entries. Đừng cắt bỏ visibility scope để tiết kiệm memory; thay vào đó cân nhắc **cache safe common projection**, selective admission, aggregate TTL hoặc không cache high-cardinality results.

## 35. HTTP/CDN và browser cũng có version migration

Một v2 release thay URL schema hoặc response headers:

```http
GET /catalog?currency=VND
Vary: Accept-Language
Cache-Control: public, max-age=30, s-maxage=120
```

Khi v1 và v2 cùng trả nội dung:

- CDN shared cache có thể HIT trước khi request vào Spring.
- `Vary` và cache key có thể thiếu currency, locale hoặc user scope.
- `ETag` không được đại diện một semantic version khác mà vẫn giữ validator cũ.
- Browser có thể giữ asset/service worker cũ lâu hơn web pods.
- Header `no-store` mới không tự purge object đã lưu trước khi deploy.

### 35.1. Versioned static assets

Đối với public JS/CSS có content hash trong URL:

```text
/app.7b2f.js
/app.8c3a.js
```

có thể cache dài khi URL mới được phát mỗi lần bytes đổi. Nhưng HTML entrypoint, API và auth-dependent data cần policy riêng. Không gắn `immutable` bừa bãi cho response cá nhân.

### 35.2. Private API rollout

Với endpoint `/me/orders`:

- Response user-specific nên có `private` hoặc `no-store` theo policy, tránh shared CDN caching trái phép.
- Test user A warm edge rồi user B cùng URL không nhận body A.
- Trong incident, disable unsafe shared caching và purge objects cũ.
- Với permission policy đổi, không dùng stale edge response để vượt auth.

## 36. Security/privacy checklist cho deployment hỗn hợp

1. V1 key có thiếu tenant/permission mà v2 cần không?
2. V2 có vô tình đọc k1 global từ request tenant-specific không?
3. Old value có raw secrets, password hash, PII không cần thiết không?
4. New payload có thêm field nhạy cảm mà old readers hiểu sai không?
5. HMAC/key secret version có được rotate và chỉ test bằng non-production key?
6. Encryption/serializer schema migration có giữ authenticated scope không?
7. Authorization luôn chạy trên HIT cả v1/v2 không?
8. Policy revoke có đi qua Caffeine L1/CDN và old pods không?
9. Legacy fallback có hard `validUntil` và sourceVersion gate không?
10. Redis ACL/network/TLS có phù hợp cả old/new service accounts?
11. Log/metrics có in raw key/payload/user IDs không?
12. Stale ALLOW hoặc old query membership có thể lộ group kín không?
13. Backup/Redis persistence có retention khác active TTL không?
14. Rollback về v1 có tái mở security vulnerability đã sửa không?
15. Dọn legacy có theo deletion/retention policy và không xóa dữ liệu khác không?

**Không tự động bật dual-read/dual-write cho dữ liệu nhạy** chỉ vì bài toán performance. Khi contract cũ thiếu bảo mật, bỏ cache cũ là lựa chọn đúng.

## 37. Các anti-pattern và kết quả thực tế

| Anti-pattern | Vì sao sai? | Hướng đúng |
| --- | --- | --- |
| Dùng `appVersion` làm key mỗi lần deploy | Cache luôn lạnh | Chỉ đổi keySchema khi contract đổi |
| V1/V2 ghi cùng key với serializers khác | Deserialization sai | Compatible codec đã test hoặc separate namespace |
| New reader tự fallback mọi k1 | Scope/TTL thiếu | Chỉ legacy fallback khi đủ policy |
| Dual-write vào global key từ tenant view | Cross-tenant leak | Không dual-write nếu semantics khác |
| Reset TTL sau convert legacy | Kéo dài source age | Preserve validUntil/remaining TTL |
| Last-write-wins cho source snapshots | Old loader muộn ghi lùi | Compare sourceVersion/fencing |
| SourceVersion chỉ trong key đã DEL | Không chặn stale resurrection | Durable watermark/generation |
| Redis DEL nghĩa đã xóa mọi L1 | Pods khác còn data | Event/epoch/read barrier |
| Pub/Sub là durable event log | Subscriber có thể lỡ event | Outbox/durable broker/reconciliation |
| Rollback app luôn an toàn | DB/policy có thể đã đổi | Test rollback security/schema |
| Dual-write “tạm thời” vô thời hạn | Double memory/cost/race | Sunset gate rõ |
| `FLUSHDB` để xóa k1 | Xóa cả unrelated/shared keys | Targeted cleanup có budget |
| Tăng TTL cứu canary HIT | Có thể vi phạm freshness | Prewarm/budget/tuning theo SLA |
| Redis ERROR coi MISS | Che outage, dồn DB | Tách ERROR và bounded fallback |
| Chỉ theo global HIT rate | Che decode errors/stale | Per-version/tier/namespace metrics |
| Chỉ test v2 đọc v2 | Bỏ sót mixed/rollback | Bốn read/write combinations |
| Chỉ test JSON parse | Bỏ sót semantics/quyền | Valid HIT/tenant/version/TTL tests |
| Thêm optional field mà không test v1 reader | Strict decoder có thể throw | Real codec fixtures |
| Blue–green app nghĩa cache cô lập | Redis shared vẫn chung | Namespace/instance isolation |
| Caffeine local hot nghĩa Redis khỏe | Redis eviction có thể bị che | L1/L2 và origin QPS panels |
| Prewarm mọi query | Nhiều unique keys ít reuse | Hotset admission với cap |
| Thay DB contract trước old binary retirement | Rollback không chạy | Expand–contract schema |
| Để old worker chạy mãi | Producer v1 tiếp tục ghi | Inventory/drain jobs/consumers |
| Bỏ auth vì k2 có tenant | Key không cấp quyền | Auth trước cached read |

## 38. Checklist hoàn tất vận hành

- [ ] Có owner chịu trách nhiệm migration và rollback.
- [ ] Có inventory đầy đủ producers/consumers cả web/jobs/events.
- [ ] Có compatibility matrix theo **readers × writers**.
- [ ] Key schema, value schema, projection, policy epoch, sourceVersion, queryRevision được phân biệt.
- [ ] Old/new schema tests có real codec và golden fixtures.
- [ ] Tenant/role/ACL/revoke security tests PASS trên cache warm.
- [ ] Shared key chỉ dùng khi forward/backward compatibility đã chứng minh.
- [ ] Key v2 tách khi scope/semantics thay đổi.
- [ ] Dual-read chỉ bật với trusted legacy identity/validUntil/sourceVersion.
- [ ] Dual-write có owner của partial failure và retry/metrics.
- [ ] Redis/Caffeine TTL không kéo dài source age.
- [ ] Stale loader/sourceVersion race được test.
- [ ] Event invalidation tới cả old/new consumers; after-commit recovery rõ.
- [ ] Query pages/count/facets được invalidated đúng.
- [ ] Redis/heap capacity đủ cho namespaces overlap.
- [ ] Cold-start prewarm có QPS/concurrency budget.
- [ ] Metrics/alerts theo release, tier, keySchema, stale, origin load.
- [ ] Canary stop/go gates định lượng theo SLO.
- [ ] Rollback test xác nhận DB schema và security policy.
- [ ] Legacy traffic/drain criteria và sunset date có ghi nhận.
- [ ] Không chạy `FLUSHALL`/`FLUSHDB` hoặc global `KEYS` để dọn legacy.
- [ ] Dữ liệu nhạy/PII không bị leak qua keys/log/metrics.
- [ ] Sau contract, old namespace và compatibility code được gỡ có kiểm soát.

## 39. Bài tập tình huống tổng hợp

Một nền tảng thương mại điện tử có:

```text
12 Spring Boot pods, rolling deployment 30 phút
Caffeine L1 trên mỗi pod
Redis L2 dùng chung nhiều services
PostgreSQL authoritative source
8.000 app requests/s, old overall valid HIT 94%
DB safe origin budget 1.000 loads/s
Caffeine L1 TTL 10m, Redis L2 TTL 30m
Redis maxmemory gần 75%
```

V1:

```text
Key: product:SKU123
Value: {"sku":"SKU123","price":100}
Không có tenant, currency, sourceVersion, validUntil.
Search page cache chỉ theo category + page.
```

V2:

```text
Key: shop:prod:product:card:k2:t1:public:SKU123
Value: schemaVersion=2, tenant=t1, currency=VND,
       priceMinor=1000000, sourceVersion=42, validUntil=T+60s
Search key có tenant, visibility, filters, sort, page,
          currency, queryRevision.
```

Có thêm các sự kiện:

- V1 và V2 cùng hoạt động trong 30 phút.
- V1 jobs vẫn phát ProductChanged format cũ sau khi web pods v1 đã hết.
- V2 canary đề xuất dual-read từ global `product:SKU123` sang k2.
- Developer muốn dual-write v2 value vào key global để v1 có HIT.
- V2 source tải Product v41 rồi chậm; writer v2 commit v42 trong lúc đó.
- V2 cần permission revoke tức thì; v1 ALLOW TTL 10 phút.
- Một Pod v1 Caffeine giữ product v41 dù Redis v2 đã update.
- V2 Redis keys tăng memory gần `maxmemory` và `evicted_keys` tăng.
- Redis GET lỗi timeout; fallback DB có thể vượt safe budget.
- Product search query v2 đổi price filter semantics.
- Kế hoạch rollback v2 về v1 sau khi migration DB đã drop cột v1 dùng.

### 39.1. Câu hỏi

1. Liệt kê ít nhất sáu loại version cần phân biệt trong tình huống.
2. Vì sao app build version không nên nằm trong key của mọi release?
3. V1 key global có an toàn để dual-read cho tenant t1 không?
4. Vì sao v2 dual-write tenant-specific value vào v1 global key nguy hiểm?
5. Khi nào có thể giữ shared key nếu v2 chỉ thêm optional field?
6. Lập ma trận reader/writer R1-W1, R1-W2, R2-W1, R2-W2.
7. Nếu R1 không decode W2, bật W2 trên shared key khi R1 còn traffic có được không?
8. Vì sao decode JSON thành công chưa chứng minh value tương thích?
9. Nếu v1 không có sourceVersion/validUntil, có thể promote v1 sang v2 TTL 60 giây không?
10. V2 có cần tenant/visibility trong key nếu JSON value đã có tenantId?
11. Authorization trong body `@Cacheable` có chạy trên HIT không?
12. Hard TTL còn 5 giây, v2 promote vào Caffeine TTL bao nhiêu?
13. Nếu v1 writer PUT v41 sau v2 PUT v42 cùng key, lỗi gì?
14. Version trong entry đủ chống stale write nếu key bị DEL/evict không?
15. Tách k1/k2 giải quyết hoàn toàn stale L1 ở Pod v1 không?
16. Vì sao đổi Redis value không tự invalidate các Pod Caffeine khác?
17. Pub/Sub notifications có bảo đảm mọi consumer nhận invalidate không?
18. Vì sao cần biết v1 jobs còn chạy dù web v1 đã drain?
19. Dual-write partial failure xảy ra dạng nào?
20. Đưa hai ví dụ dữ liệu không nên dual-write vì security semantics.
21. Nếu v2 k2 mới hoàn toàn, origin loads có thể vượt budget ra sao?
22. Single-flight per-key có giải quyết 100.000 unique search keys không?
23. Redis dùng chung gần maxmemory, k1+k2 có thể gây tác động gì?
24. Khi Redis policy `noeviction`, `evicted_keys=0` có chứng minh không gặp lỗi không?
25. Tại sao rollout 10% traffic không luôn tạo đúng 10% nguồn tải?
26. Nêu bốn metrics quan trọng khi canary mới bật k2.
27. Vì sao global cache hit 95% chưa chứng minh rollout đúng?
28. Search query v2 thêm price/currency/ACL, có được fallback search page v1 không?
29. Cập nhật Product detail cache có tự đổi search membership/count không?
30. Rollback v1 sau khi DB drop cột v1 dùng có an toàn không?
31. Nếu permission policy v2 revoke quyền v1 vẫn ALLOW, có thể rollback v1 binary không?
32. Nêu ba trường hợp nên chọn invalidate-and-rebuild thay vì legacy fallback.
33. Event invalidate duplicate/out-of-order cần consumer behavior nào?
34. Outbox giúp gì và không giúp gì khi cập nhật DB/Redis?
35. Khi nào có thể gỡ dual-read và xóa k1?
36. Vì sao không dùng `FLUSHDB` để dọn k1 trên shared Redis?
37. Nêu ba security CI gates cho mixed versions.
38. Thiết kế một stop/go gate kết hợp freshness, p99 và origin load.
39. Nếu Redis timeout, việc trả `NOT_FOUND` có hợp lệ không?
40. Viết rollback runbook tối thiểu năm bước cho lỗi deserialize ở canary.

### 39.2. Gợi ý đối chiếu

1. App release; keySchema; value schema; projection semantics; policyEpoch; sourceVersion; queryRevision.
2. Làm cache lạnh mỗi deploy dù contract không đổi.
3. Không: thiếu tenant/visibility, nguy cơ trả giá/dữ liệu cross-tenant.
4. V1 readers không biết tenant, có thể trả nhầm thông tin private.
5. Old reader chịu unknown optional fields, new reader chịu missing field và business semantics giữ nguyên; phải test hai chiều.
6. R1/W1 baseline, R2/W2 baseline, R1/W2 cần forward compatibility nếu shared, R2/W1 cần backward+scope validation nếu fallback.
7. Không; dùng versioned namespace hoặc deploy reader compatibility trước.
8. Meaning giá, đơn vị, quyền, TTL, sourceVersion có thể đổi dù parse được.
9. Không thể khẳng định an toàn khi thiếu metadata; reload source, đừng reset tuổi v1.
10. Có nếu logical identity tenant/visibility khác; value check không thay key scope.
11. HIT của Spring Cache có thể skip method body; auth ngoài cached reader.
12. Tối đa 5 giây và phải reject khi deadline đã qua.
13. Version regression/stale resurrection do unconditional SET.
14. Không, khi key bị mất cần durable watermark/tombstone/generation hoặc authority check.
15. Không; old L1/policy/rollback vẫn có thể serve v41.
16. Caffeine là local memory per JVM, không tự nhận Redis change.
17. Không; Pub/Sub không durable khi consumer disconnect.
18. Jobs vẫn là producer v1, có thể ghi key/event cũ làm hỏng migration.
19. K2 SET OK nhưng k1 SET TIMEOUT hoặc ngược lại; cần metric/retry/TTL.
20. Tenant-specific discount vào key global; permission ALLOW đã revoke vào legacy shared scope.
21. 8.000/s với cold cache có thể lớn hơn safe 1.000/s nhiều lần, tùy reuse/coalescing.
22. Không, single-flight chủ yếu coalesce cùng key.
23. Eviction tăng, L1/L2 misses và origin load tăng, write failures.
24. Không; writes có thể bị từ chối khi hết memory.
25. Traffic skew/hot set/query costs không tuyến tính với phần trăm routing.
26. Valid HIT/MISS/STALE/ERROR theo k2; decode errors; origin LOAD; DB pool wait; Redis memory/eviction; API p99.
27. HIT không đo auth/sourceVersion/schema correctness hoặc origin cost.
28. Không nếu v1 thiếu currency/visibility/query revision.
29. Không; IDs/ranking/count/facets cần invalidation/revision riêng.
30. Không, old SQL/DTO không còn tương thích DB.
31. Không khi v1 tái mở truy cập trái policy; dùng hotfix/forward fix hoặc bypass.
32. Legacy thiếu tenant; thiếu hard deadline/sourceVersion; format/meaning giá không chuyển đổi đáng tin.
33. Idempotent, version-aware, không hạ watermark, retry/reconciliation.
34. Outbox giúp không mất domain event giữa DB commit và publish; không biến DB/Redis thành transaction ACID chung.
35. Không còn old producers/readers, rollback window đóng, TTL/drain và legacy traffic về 0, cleanup safe.
36. Xóa mọi keys trong logical database, có thể cả sessions/other services.
37. Cross-tenant old/new; revoke-on-HIT; old/new serializer+projection with rollback.
38. GO khi stale/permission violations=0, p99 trong SLO, source QPS dưới safe budget; STOP nếu một ngưỡng nghiêm trọng vượt.
39. Không: timeout là ERROR, không phải nguồn xác nhận key không tồn tại.
40. Stop/ramp down v2 writer, phân loại và cô lập key bị nhiễm, xác minh v1 DB/policy compatibility, purge/bypass unsafe entries, rollback traffic có kiểm soát, theo dõi p99/origin/deserialize, ghi incident timeline.

## Ghi nhớ

**Rolling deployment là giai đoạn nhiều hợp đồng cache cùng tồn tại**, không đơn thuần là “deploy xong rồi thay key”. Hãy phân biệt **key schema, value schema, projection, permission epoch, sourceVersion và query revision**; dùng ma trận reader/writer để chứng minh compatibility cả chiều forward lẫn backward khi cùng key. Khi key, quyền hoặc semantics thay đổi, **versioned namespace v2** thường an toàn hơn cố đọc legacy; **dual-read/dual-write chỉ nên bật khi identity, representation, hard TTL và sourceVersion có thể được xác minh**. Không reset tuổi nguồn khi promote L2→L1, không cho old loader ghi lùi, và không coi Redis DEL hoặc Pub/Sub là bảo đảm đã invalidated mọi Pod Caffeine. Rollout theo **expand → migrate → contract** với canary, origin budget, capacity headroom, metrics/stop gates và kế hoạch sunset; rollback phải bảo đảm **DB schema và security policy vẫn tương thích**, không chỉ trả traffic về old binary. Đo valid HIT, stale/deserialize errors, actual origin loads, memory, invalidation lag và API p95/p99. **Chọn MISS đúng và fallback an toàn thay vì HIT sai giữa các phiên bản.**
### 28.2. Không nhầm “rollout 10%” với “load tăng 10%”

Canary 10% có thể nhận nhóm hot keys khác, có mức reuse/tenant skew khác; nếu source query cost nặng hơn hoặc prewarm được chia không đều, origin load có thể tăng phi tuyến. Đo metrics thực chứ không dựa hoàn toàn vào tỷ lệ traffic.



