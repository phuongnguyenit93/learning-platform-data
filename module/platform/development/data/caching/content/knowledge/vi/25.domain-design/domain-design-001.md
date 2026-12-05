# Cache danh mục tham chiếu và dữ liệu cấu hình

> **Học phần:** DATA_CACHING · **Chương:** Thiết kế nghiệp vụ

Nhiều ứng dụng có những dữ liệu được đọc hàng nghìn lần nhưng cập nhật khá ít: danh sách quốc gia, loại tiền tệ, danh mục khóa học, bộ trạng thái, bảng mã lỗi, cấu hình giới hạn số học viên, quy tắc hiển thị và feature flags. Chúng thường là ứng viên cache hấp dẫn vì kích thước vừa phải và tỷ lệ đọc/ghi cao. Tuy nhiên, **ít thay đổi không có nghĩa là không bao giờ thay đổi**, và không phải mọi loại dữ liệu cấu hình đều được phép phục vụ bản cũ.

Hãy hình dung nền tảng học trực tuyến có 12 Spring Boot instances, Caffeine trong từng JVM, Redis dùng chung và PostgreSQL làm nguồn. Trong giờ cao điểm, trang đăng ký khóa học cần đọc `categoryTree` và `enrollment.maxSeatsPerUser`. Admin đổi tên danh mục từ “Khoa học dữ liệu” sang “Kỹ thuật dữ liệu”, đồng thời giảm giới hạn đăng ký từ 10 xuống 3. Nếu cache danh mục chưa cập nhật, người dùng thấy nhãn cũ trong vài giây có thể còn chấp nhận được. Nhưng nếu server tiếp tục thực thi giới hạn đăng ký 10 khi hợp đồng yêu cầu áp dụng giới hạn 3 ngay, đó là **lỗi nghiệp vụ**, không phải “một cache hit hơi cũ”.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Bài này giúp thiết kế cache cho **danh mục tham chiếu và dữ liệu cấu hình**: nhận diện loại dữ liệu, phân loại mức độ nhất quán, chuẩn hóa key, sử dụng Caffeine/Redis/Spring Cache, publish phiên bản cấu hình, invalidation sau commit, chống stale fill, bảo vệ dữ liệu nhạy cảm và đo hiệu quả vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **reference data**, **business configuration**, **runtime feature flag**, **security policy** và **secret**.
2. Chọn cache scope phù hợp: toàn hệ thống, theo tenant, region, locale, môi trường và phiên bản lược đồ.
3. Thiết kế cache key và DTO bất biến cho danh mục, cây phân cấp và cấu hình có version.
4. Xác định freshness budget, hard deadline, TTL, eviction và chính sách stale-if-error theo mức rủi ro.
5. Sử dụng Caffeine L1, Redis L2 và Spring Cache mà không nhầm cache dữ liệu với cấu hình đã bind vào bean.
6. Xây quy trình cập nhật có **transactional outbox**, generation/snapshot version, fan-out tới các JVM và khả năng khôi phục.
7. Tránh trộn phiên bản khi nhiều thuộc tính cấu hình phải thay đổi **nguyên bộ**.
8. Phòng cache stampede và quá tải nguồn khi startup, deploy, invalidation diện rộng hoặc Redis outage.
9. Kiểm thử tính đúng đắn khi rollout, rollback, tenant isolation, read replica lag, quyền truy cập và thay đổi chính sách.
10. Đo hit ratio, configuration age, propagation lag, stale reads, source QPS và chi phí heap/network.

## 2. “Dữ liệu ít thay đổi” là một nhóm quá rộng

Hãy phân loại theo **mục đích và hậu quả khi cũ**, thay vì chỉ nhìn tần suất UPDATE.

| Loại | Ví dụ | Thay đổi | Rủi ro nếu stale | Hướng cache |
| --- | --- | --- | --- | --- |
| Tham chiếu gần như bất biến | Mã quốc gia, enum public, bảng mã đơn vị | Theo release/chuẩn | Thường thấp, nhưng phải xét phiên bản | Cache dài, versioned namespace |
| Danh mục có quản trị | Category, tags, cây chủ đề, locale labels | Admin thêm/sửa/xóa | UI sai, query membership sai | L1/L2 + event invalidation + TTL |
| Cấu hình giao diện | Banner, màu thương hiệu, sắp xếp tab | Thường xuyên theo tenant | Trải nghiệm không nhất quán | Short TTL, generation/ETag |
| Cấu hình vận hành nghiệp vụ | Giới hạn đăng ký, quota, cut-off time | Thay theo chính sách | Có thể cho phép thao tác sai | Version/authoritative validation |
| Feature flags | Bật một tính năng theo tenant/cohort | Triển khai, canary, rollback | Hành vi khác nhau giữa instance | Snapshot/version, rollout identity ổn định |
| Quyền và chính sách bảo mật | Vai trò, quyền dùng khóa học, denylist | Bất cứ lúc nào | Rò rỉ dữ liệu, vượt quyền | Không dùng stale tùy tiện; kiểm tra mạnh |
| Secret / credential | API token, private key, DB password | Rotation, revoke | Rò rỉ hoặc dùng key đã thu hồi | Secret manager; không cache như catalog |

**Mấu chốt:** Hai giá trị đều được đọc 20.000 lần/phút, nhưng một nhãn category cũ và một authorization decision cũ **không có cùng hợp đồng consistency**.

### 2.1. Reference data không đồng nghĩa “hardcoded constant”

Danh sách status được đóng gói trong code:

~~~java
enum CourseStatus {
    DRAFT, PUBLISHED, ARCHIVED
}
~~~

là **hợp đồng lược đồ ứng dụng**, không tự động là một lookup Redis. Ngược lại, bảng danh mục do admin quản trị là dữ liệu nguồn sống, cần cập nhật mà không deploy.

### 2.2. Cấu hình không phải chỉ có một nguồn

Có thể có:

- **Build/deploy configuration:** Spring `application.yml`, environment variables, container configuration.
- **Control-plane/runtime configuration:** DB/config service cho phép admin thay đổi khi app đang chạy.
- **Business rules:** hàm đánh giá entitlement, quota, fee policy dựa trên snapshot cấu hình.

Không nên để một key Redis tên `enrollment.max` âm thầm thay thế mọi nguồn trên mà không có **owner, version và quy trình publish** rõ.

## 3. Nguồn sự thật, bản sao và quyền sở hữu

Sơ đồ:

~~~mermaid
flowchart LR
    Admin["Admin / Configuration API"] --> Cmd["Validated command handler"]
    Cmd --> DB["PostgreSQL authoritative data"]
    DB --> Outbox["Transactional outbox"]
    Outbox --> Event["Change events / watchers"]
    Event --> Redis["Redis L2 shared cache"]
    Event --> L1["Caffeine L1 instances"]
    API["Spring APIs"] --> L1
    L1 --> Redis
    Redis --> DB
~~~

Chỉ **một hệ thống được chỉ định** là nguồn sự thật cho mỗi key space. Cache không nên là nơi duy nhất lưu cấu hình quan trọng nếu mất Redis khiến không thể phục hồi business state.

### 3.1. Quy ước ownership

| Thành phần | Trách nhiệm |
| --- | --- |
| Domain owner | Định nghĩa ý nghĩa cấu hình, validation, mức độ stale và quyền sửa |
| Configuration writer | Kiểm tra quyền admin, tạo version, commit thay đổi |
| Database/config service | Lưu authoritative value và lịch sử/audit khi cần |
| Event/outbox pipeline | Phát change event sau commit, retry/dedup |
| Cache adapter | Key, serialization, TTL, L1/L2, metrics |
| Reader application | Chọn version/snapshot hợp lệ trước khi quyết định nghiệp vụ |
| Operations | SLO, capacity, incident, rollback và cấu hình provider |

Nếu admin sửa một giá trị trực tiếp trong Redis bằng `SET`, có thể bỏ qua DB audit/outbox và làm các JVM không nhận thay đổi. **Chỉ sửa qua writer có thẩm quyền**, trừ khi đã có runbook khôi phục được phê duyệt.

### 3.2. Nguồn có thể là bên ngoài

Một danh mục quốc gia/ngoại tệ lấy từ dịch vụ đối tác có thể có nguồn sự thật là đối tác. Ứng dụng cần ghi rõ license, độ mới, giới hạn call, timestamp và cách chấp nhận “last known good”. Không coi thời điểm cập nhật cache là thời điểm đối tác **xác nhận dữ liệu mới**.

## 4. Thiết kế contract riêng cho từng nhóm

Trước khi viết một dòng `@Cacheable`, lập một bảng policy:

| Cache family | Key scope | Freshness tối đa | Có được stale khi lỗi? | Invalidation |
| --- | --- | --- | --- | --- |
| `countryCodesV2` | Version toàn hệ thống | Theo release policy | Có nếu không ảnh hưởng compliance | Deploy/namespace version |
| `categoryTreeV4` | Tenant + locale | Ví dụ 120 giây | Có thể 30 giây theo UI SLO | CategoryChanged + TTL |
| `publicLabelsV3` | Tenant + locale + theme | Ví dụ 300 giây | Có thể | PublishedConfigChanged |
| `enrollmentLimitV3` | Tenant + policy revision | Được yêu cầu mới ngay với writer | **Không** cho lệnh ghi nhạy cảm | Policy version/authoritative check |
| `featureSnapshotV4` | Environment + tenant/cohort + revision | Tùy rollout requirement | Thường chỉ trong giới hạn canary | FlagSnapshotPublished |
| `permissionDecision` | Subject + resource + policy epoch | Theo security SLO | Thường không | Policy revoke/epoch, kiểm tra nguồn |

Tất cả con số ở bảng là **ví dụ mô hình**, không phải ngưỡng mặc định cho mọi hệ.

### 4.1. Contract phải định nghĩa điều gì?

~~~text
cache family:
  business meaning
  authoritative source
  allowed readers/writers
  identity dimensions (tenant, locale, region, environment)
  schema/version
  hard freshness deadline / minSourceVersion
  update frequency, cardinality, value size
  invalidation events / dependency scope
  fallback when source/cache is unavailable
  impact if stale, monitoring, rollout owner
~~~

**Đừng chỉ viết “TTL = 5 phút”** rồi xem như đã có một chính sách. TTL là một phần của cơ chế hiện thực, không mô tả đầy đủ correctness.

### 4.2. Câu hỏi loại trừ sớm

Không cache hoặc phải thiết kế đặc biệt nếu:

- Một quyết định quyền/thanh toán/tồn kho yêu cầu dữ liệu mới theo giao dịch.
- Giá trị chứa secret không thể chia sẻ với mọi process theo key scope.
- Cấu hình thay đổi nhưng client không thể phát hiện bản nào đã được áp.
- Tải/chi phí invalidation lớn hơn lợi ích đọc.
- Dữ liệu đã nằm sẵn trong bộ nhớ process và không có lý do thêm Redis round trip.

## 5. Dùng danh mục tham chiếu như một snapshot

Một request thường dùng **toàn bộ cây category**, không chỉ một nhãn. Có thể cache snapshot có version thay vì 1.000 lần `GET`:

~~~json
{
  "schemaVersion": 4,
  "tenantId": 17,
  "locale": "vi",
  "sourceRevision": 1287,
  "loadedAt": "2026-12-01T08:00:00Z",
  "hardExpiresAt": "2026-12-01T08:02:00Z",
  "categories": [
    {"id": 41, "parentId": null, "label": "Công nghệ", "order": 1},
    {"id": 42, "parentId": 41, "label": "Dữ liệu", "order": 2}
  ]
}
~~~

Snapshot là **một tập dữ liệu cùng revision**. Nếu UI cần cây, cache mỗi node riêng lẻ có thể gây trạng thái lẫn lộn: parent đã được đổi nhưng child vẫn nằm trong nhánh cũ. Với vài chục/vài trăm item, snapshot nguyên bộ thường đơn giản. Với catalog hàng triệu item, phải phân đoạn, phân trang và thiết kế dependency theo nhóm.

### 5.1. Snapshot có lợi ích gì?

- **Tính nhất quán nội bộ:** parent/child/order cùng version.
- **Một lần cache lookup** thay nhiều round trips.
- **Dễ thay thế nguyên bộ** sau publish.
- **Dễ rollback** bằng cách chọn revision đã được kiểm chứng.
- **Dễ kiểm thử:** so snapshot kỳ vọng thay vì hàng nghìn key rời.

### 5.2. Snapshot không được quá lớn

Một JSON snapshot 20 MiB có thể tạo big key, GC spike và network burst. Với catalog lớn, tách theo tenant/category subtree/locale và cài `maximumWeight` hoặc admission policy ở L1. **Đơn vị cache phải phù hợp đơn vị sử dụng và giới hạn bytes**, không chỉ số entries.

### 5.3. Không sửa trực tiếp object đang được các thread đọc

~~~java
// Anti-pattern: một thread sửa list, thread khác đang đọc.
List<Category> categories = sharedCache.get("t17:vi");
categories.add(new Category(...));
~~~

Ưu tiên **immutable DTO/list** và tạo snapshot mới, sau đó hoán đổi reference atomically trong L1. Với Caffeine lưu object reference, mutable DTO bị sửa tại một nơi có thể làm **cached value đổi mà không có invalidation/version**.

### 5.4. Cây category có dependency rộng

Khi chuyển node 42 sang parent 99:

- Toàn bộ cây tenant+locale có thể đổi.
- Breadcrumbs, count, page/filter theo category có thể đổi.
- Cache search/list membership có thể đổi nếu query dựa trên subtree.
- Labels theo locale khác chỉ đổi nếu bản dịch/visibility cũng thay đổi.

Đừng cho rằng xóa `category:42` là đủ để sửa mọi cached tree/query; cần bản đồ dependency theo use case.

## 6. Cache key: scope nào ảnh hưởng kết quả?

Đặt key rõ ràng:

~~~text
ref-country:v2:standard=iso
category-tree:v4:tenant=17:locale=vi:rev=1287
business-config:v3:env=prod:tenant=17:region=ap-southeast:rev=43
feature-snapshot:v2:env=prod:tenant=17:cohort=A:rev=102
~~~

Không viết:

~~~text
config
categories
features
~~~

trong Redis dùng chung nhiều tenant/environments. Một key chung có thể phục vụ cấu hình tenant A cho tenant B.

### 6.1. Dimensions thường gặp

| Dimension | Khi nào đưa vào key? | Bẫy |
| --- | --- | --- |
| Environment | Khi cache dùng chung hạ tầng giữa môi trường | Dev nhìn thấy flag prod |
| Tenant | Khi cấu hình/danh mục tùy tenant | Cross-tenant leak hoặc policy sai |
| Region/data residency | Khi nguồn/quy định/feature khác nhau | Áp nhầm region |
| Locale | Khi labels/translations khác nhau | Trả sai ngôn ngữ |
| Audience/role | Khi representation có quyền khác nhau | Bỏ qua auth trên cache hit |
| Schema version | Khi DTO/codec thay đổi | Deserialize sai sau rolling deploy |
| Source revision/generation | Khi snapshot thay đổi theo publish | Đọc dữ liệu cũ sau commit |

### 6.2. Canonical hóa khóa

Locale `vi_VN` và `vi-VN` có thể là cùng một miền representation nếu policy quyết định chuẩn hóa. Tập feature flags có thứ tự hay không? Một config lookup theo role có thể đổi khi role policy thay đổi. Hãy dùng typed key factory và test collision thay vì nối String tự phát:

~~~java
public record CatalogKey(
    long tenantId,
    String normalizedLocale,
    long revision
) {}

public interface CatalogKeyEncoder {
    String redisKey(CatalogKey key);
}
~~~

### 6.3. Hash tags trong Redis Cluster

Hash tag có thể ép nhiều key vào một slot:

~~~text
config:{tenant17}:catalog:vi
config:{tenant17}:feature-flags
~~~

Có ích nếu cần thao tác đa key cùng slot, nhưng cũng dễ tạo hot slot khi một tenant rất lớn. Không thêm cùng tag `{all-tenants}` cho mọi key chỉ để đơn giản hóa Lua; kiểm tra tải/bytes per shard.

### 6.4. Không đưa secrets/PII vào key

Redis keys có thể xuất hiện trong diagnostics, traces, logs, command sampling. Không dùng raw access token, mật khẩu, email hoặc secret ID nhạy cảm ở key. Khi thật sự cần cache theo identity, dùng mã định danh opaque, đúng scope và giới hạn quyền xem.

## 7. TTL: vật lý, logic và hard freshness deadline

Giả sử catalog tenant 17 có business max age 120 giây tính từ lúc nguồn được xác minh:

~~~text
T0       source snapshot rev1287 được xác minh, hardExpiresAt=T0+120s
T0+90s   Caffeine local miss, đọc Redis L2 snapshot rev1287
T0+120s  hard freshness deadline
~~~

Nếu Caffeine L1 cấp TTL 60 giây mới từ T0+90s, nó có thể trả rev1287 đến T0+150s. **Điều này vượt hard age** dù L1 và L2 đều có TTL.

### 7.1. Công thức cho adapter

~~~text
remaining = hardExpiresAt - now
effectiveCacheTtl = min(configuredTtl, remaining)

Nếu remaining <= 0:
    không trả cache hit / không put lại
Nếu cache hit:
    kiểm tra envelope.hardExpiresAt trước khi serve
~~~

Với đơn vị mili giây, tránh làm tròn lên khiến thực tế vượt deadline. Clock skew giữa hosts có thể làm các instance đánh giá tuổi khác nhau; dùng trusted clock/safety margin khi hợp đồng nghiêm.

### 7.2. TTL không phải invalidation

Nếu admin publish catalog rev1288 tại T0+10s, snapshot rev1287 chưa quá 120s về tuổi, nhưng **đã sai so với revision mới**. Nếu nghiệp vụ yêu cầu nhìn thấy thay đổi trong 2 giây, chỉ dựa TTL 120 giây không đủ. Cần event/generation/watch và kiểm tra revision theo hợp đồng.

### 7.3. Không phải mọi cấu hình chấp nhận stale

| Giá trị | Ví dụ max stale giả định | Cách xử lý |
| --- | --- | --- |
| Label category | Được phép 30–120s | TTL + event + optional stale-if-error |
| UI ordering | Có thể vài chục giây | Local snapshot/Redis TTL |
| Cờ canary không nhạy cảm | Theo rollout SLO | Poll/watch + stable assignment |
| Quota cho lệnh ghi | Có thể yêu cầu latest | Authoritative validation tại write boundary |
| Permission revoke | Theo security SLO | Không tin stale cache nếu không có fence |
| Secret bị thu hồi | Không dùng như catalog | Secret manager/rotation/revoke protocol |

Các khoảng trên **chỉ để minh họa**; cần business owner phê duyệt.

### 7.4. TTL jitter

Nếu 12 JVM cùng khởi động và đều nạp catalog với TTL 60s, mọi instance có thể expire cùng lúc. Jitter nhỏ giúp phân tán load nhưng **không được kéo hard deadline vượt giới hạn**. Với snapshot published version, canary prewarm theo revision cũng giúp hạn chế cold misses.

## 8. Caffeine L1: snapshot local nhanh, nhưng mỗi JVM là một bản sao

Caffeine rất phù hợp với danh mục nhỏ đọc cực nhiều:

~~~java
Cache<CatalogKey, CatalogSnapshot> local = Caffeine.newBuilder()
    .maximumSize(5_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
~~~

Một `GET` local tránh Redis network round trip và giảm QPS đến L2. Tuy nhiên:

- Mỗi JVM giữ **bản riêng**; admin update không tự xóa tất cả L1.
- `expireAfterWrite` tính từ lần ghi vào Caffeine, không tự biết loadedAt của nguồn.
- Object mutable lưu trong L1 có thể bị thread khác sửa ngoài policy.
- Cold start, restart, deploy, instance autoscaling gây miss burst.
- `maximumSize` giới hạn số entry, không phải số bytes heap.

### 8.1. Lưu snapshot bất biến

~~~java
public record Category(long id, Long parentId, String label, int order) {}

public record CatalogSnapshot(
    long tenantId,
    String locale,
    long sourceRevision,
    Instant loadedAt,
    Instant hardExpiresAt,
    List<Category> categories
) {
    public CatalogSnapshot {
        categories = List.copyOf(categories);
    }
}
~~~

Nếu `Category` là record chỉ chứa immutable fields, `List.copyOf` giúp ngăn sửa danh sách. Nếu DTO chứa nested mutable maps/lists, cần **deep immutability** theo contract. Không trả một collection có thể sửa rồi chia sẻ reference này với toàn bộ callers.

### 8.2. Local loader chỉ single-flight trong phạm vi của nó

~~~java
CatalogSnapshot value = local.get(
    catalogKey,
    key -> sharedCatalogLoader.load(key));
~~~

`Cache.get(key, mappingFunction)` có thể gộp tính toán đồng thời theo key **trong một Caffeine instance**, không đảm bảo chỉ có một loader trên 12 JVM. Khi Redis L2 cũng miss, vẫn có thể có 12 lượt đọc PostgreSQL.

### 8.3. L1 có thể dùng versioned key

Nếu key L1 chứa `sourceRevision`, sau publish rev1288 caller dùng key mới, nên không dùng rev1287 khi mọi reader biết current revision. Nhưng nếu **current revision cũng bị cache local** lâu, một instance có thể tiếp tục dùng rev1287. Cần watch/fan-out hoặc TTL/version validation phù hợp với freshness SLO.

## 9. Redis L2: chia sẻ snapshot, không phải nguồn sự thật

Redis hữu ích khi nhiều JVM cần cùng catalog/config snapshot và không muốn mỗi instance truy vấn DB sau mỗi local miss.

~~~text
Reader:
    L1 Caffeine -> Redis L2 -> DB/config service

Writer:
    validated update -> DB commit
    -> outbox event -> revision publish/invalidate
    -> L1 fan-out / L2 generation
~~~

### 9.1. Serializer và schema version

Giữ envelope có:

~~~json
{
  "schemaVersion": 4,
  "sourceRevision": 1287,
  "loadedAt": "2026-12-01T08:00:00Z",
  "hardExpiresAt": "2026-12-01T08:02:00Z",
  "payload": {"categories": []}
}
~~~

Không dùng Java native serialization cho JSON public catalog chỉ vì tiện. Cân nhắc JSON/Jackson với type allowlist, DTO rõ ràng và schema evolution; Protobuf/CBOR/MessagePack khi benchmark chứng minh lợi ích. Không deserialize dữ liệu Redis untrusted thành arbitrary Java types.

### 9.2. Ghi value cùng TTL trong một thao tác

~~~java
redis.opsForValue().set(
    key,
    serializedEnvelope,
    effectiveTtl);
~~~

Đây là ví dụ dùng `StringRedisTemplate`/`ValueOperations` phù hợp với `String` serialized value và `Duration`. Không làm `SET key value` rồi `EXPIRE key 60` bằng hai lệnh tách rời, vì crash ở giữa có thể để key sống vô hạn.

### 9.3. Redis maxmemory và eviction

Snapshot có TTL vẫn có thể bị evict sớm nếu memory pressure. Eviction phải được xem như cache miss bình thường, không phải lỗi mất authoritative config. Hệ cần fallback/source load budget và Redis memory headroom; không giả định “đã cache config” nghĩa nó chắc chắn luôn có mặt.

### 9.4. Redis Cluster và hot configuration key

Một key `feature-snapshot:global` được mọi instance đọc liên tục có thể trở thành hot key tại một primary. L1 rất phù hợp để hấp thụ hot read, nhưng phải kết hợp **version invalidation/freshness**. Nhân bản hot key ngẫu nhiên qua Redis slots làm khó publish atomically và thu hồi, không phải tối ưu mặc định.

## 10. Spring Cache: thích hợp cho catalog đơn giản

Với danh mục public có TTL và scope đơn giản, có thể đặt annotation ở một **facade**, không đưa Redis code vào domain:

~~~java
@Service
public class CatalogLookupFacade {
    private final CatalogSource source;

    public CatalogLookupFacade(CatalogSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "categoryCatalogV4",
        key = "#tenantId + ':' + #locale",
        unless = "#result == null"
    )
    public CatalogSnapshot get(long tenantId, String locale) {
        return source.loadCatalog(tenantId, locale);
    }
}
~~~

Chú ý:

- Key phải chứa mọi dimension thực ảnh hưởng result. Nếu cùng tenant/locale nhưng **revision mới**, event/eviction phải loại entry cũ hoặc dùng versioned key.
- `unless` phủ quyết put sau khi method chạy; **không kiểm tra lại cache hit cũ**.
- Auth/permission phải được xét **trước khi đọc cached value** nếu catalog không thật sự public.
- `@Cacheable` cần Spring caching được bật và method được gọi qua bean proxy; `this.get(...)` trong cùng class thường bypass interception.
- `sync=true` của `@Cacheable` không tương thích `unless` trong Spring Cache; không gắn cả hai để tránh stampede rồi mong hoạt động.

### 10.1. CacheManager configuration

~~~java
@Configuration
@EnableCaching
public class CatalogCacheConfig {
    @Bean
    public CaffeineCacheManager catalogLocalCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("categoryCatalogV4");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(5_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats());
        return manager;
    }
}
~~~

Đây là **một CacheManager Caffeine**. Nếu ứng dụng còn có `RedisCacheManager`, hãy chỉ rõ `cacheManager`/`CacheResolver` khi wiring. Hai bean không tự tạo L1→L2.

### 10.2. RedisCacheManager

~~~java
RedisCacheConfiguration catalogConfig =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(90))
        .disableCachingNullValues();

RedisCacheManager manager = RedisCacheManager.builder(connectionFactory)
    .cacheDefaults(catalogConfig)
    .build();
~~~

Đoạn cấu hình minh họa cần nằm trong Spring `@Configuration`/factory hợp lệ và serializer, prefix, TTL per-cache name được chọn rõ. `entryTtl` là TTL vật lý do provider quản lý; nó **không tự bảo đảm hardExpiresAt của nguồn** và không tự lan truyền invalidation đến tất cả Caffeine L1.

### 10.3. CompositeCacheManager không tự là cache đa tầng

`CompositeCacheManager` thông thường chọn một `Cache` từ những manager có cache name phù hợp; nó **không tự thực hiện** Caffeine miss → Redis hit → fill Caffeine. Một pipeline đa tầng cần service/decorator/cache implementation riêng có semantics về age, version, failure và invalidation.

## 11. @ConfigurationProperties khác cache cấu hình runtime

Ví dụ Spring Boot:

~~~yaml
app:
  cache:
    catalog:
      redis-ttl: 90s
      l1-ttl: 30s
      max-local-entries: 5000
~~~

~~~java
@ConfigurationProperties(prefix = "app.cache.catalog")
public record CatalogCacheSettings(
    Duration redisTtl,
    Duration l1Ttl,
    long maxLocalEntries
) {}
~~~

Đây là **cấu hình cho hạ tầng cache**, không phải snapshot nghiệp vụ `maxSeatsPerUser` do admin sửa trong database. Properties cần được đăng ký qua `@EnableConfigurationProperties`/scanning phù hợp và validate.

### 11.1. application.yml thường được bind lúc startup

Thay file YAML trên disk không có nghĩa mọi Spring bean `@ConfigurationProperties` tự thay đổi ngay. Dynamic refresh cần cơ chế được thiết kế/kiểm thử riêng (configuration service, refresh scope, event, hot swap...). Không dùng `@CacheEvict` rồi kỳ vọng giá trị đã bind trong immutable Java record tự cập nhật.

### 11.2. Business config có lifecycle riêng

~~~text
Admin POST /admin/tenants/17/enrollment-policy
    -> Validate domain rules
    -> Commit DB policy revision=43
    -> Publish ConfigChanged event
    -> Readers obtain snapshot rev43
~~~

Redis/Caffeine là nơi cache **snapshot nghiệp vụ**, không phải cơ chế sửa properties bean một cách tự phát. Các domain components cần biết **snapshot nào** đang được dùng và tính nhất quán của nó.

### 11.3. Không để “config name string” rải rác

~~~java
// Dễ sai chính tả và thiếu type checking:
int limit = Integer.parseInt(config.get("max-seats-user"));
~~~

Ưu tiên typed DTO:

~~~java
public record EnrollmentPolicy(
    int maxActiveEnrollments,
    boolean requireVerifiedEmail,
    long sourceRevision
) {}
~~~

Validate `maxActiveEnrollments >= 0`, các quan hệ giữa fields và schema version trước khi publish. Một config snapshot không hợp lệ **không được thay bản last known good** chỉ vì event đã đến.

## 12. Những lớp cần tách khi cấu hình thay đổi

~~~mermaid
flowchart TD
    API["Request / command"] --> Auth["Authorization & domain policy"]
    Auth --> App["Application configuration reader"]
    App --> CachePort["Typed ConfigSnapshotPort"]
    CachePort --> L1["Caffeine snapshot cache"]
    L1 --> L2["Redis snapshot cache"]
    L2 --> Source["Authoritative DB / config service"]
    Writer["Admin writer"] --> Tx["DB transaction + outbox"]
    Tx --> Publisher["SnapshotPublished event"]
    Publisher --> Revision["Revision / generation tracking"]
    Revision -.-> L1
    Revision -.-> L2
~~~

Một interface mô tả mục đích:

~~~java
public interface TenantConfigPort {
    Optional<ConfigSnapshot> find(long tenantId, String region);
    void invalidate(long tenantId, String region, long minRevision);
}

public record ConfigSnapshot(
    long tenantId,
    String region,
    long sourceRevision,
    Instant loadedAt,
    Instant hardExpiresAt,
    EnrollmentPolicy enrollment,
    UiConfig ui
) {}
~~~

Đây là **skeleton API**; `UiConfig` là DTO cần khai báo. Contract thực cần phân biệt missing với source/cache errors và chỉ rõ minRevision/hard freshness. Không để domain service import `RedisTemplate` hay Caffeine để quyết định business eligibility.

### 12.1. Business policy tại command boundary

Khi API đăng ký khóa học, action cần lấy `EnrollmentPolicy` **đủ mới theo transaction contract**. Nếu quota được quyết định trong transaction DB, **đọc authoritative policy trong cùng transaction hoặc dùng policy revision được validate/fence** có thể phù hợp hơn là luôn tin L1 30s.

### 12.2. Caching config không biến nó thành feature decision

Snapshot flag `newEnrollmentFlowEnabled=true` là dữ liệu; quyết định user nào được rollout còn cần:

- Environment/tenant scope.
- Stable actor/cohort assignment.
- Dependency flags và schema compatibility.
- Kill-switch override có visibility được xác minh.
- Permission/authentication độc lập.

Đừng viết “flag true = user được phép thanh toán” nếu quyền là quy tắc bảo mật riêng.

## 13. Publish snapshot nhất quán, không cập nhật từng key rời rạc

Giả sử cấu hình tuyển sinh có hai thuộc tính phụ thuộc:

~~~text
rev42:
  maxActiveEnrollments = 10
  requireVerifiedEmail = false

rev43:
  maxActiveEnrollments = 3
  requireVerifiedEmail = true
~~~

Một quy trình cập nhật bằng hai lệnh riêng:

~~~text
SET config:maxActiveEnrollments 3
SET config:requireVerifiedEmail true
~~~

có thể khiến reader nhìn thấy tổ hợp **max=3, requireEmail=false** chưa từng được phê duyệt. Cả hai giá trị riêng lẻ đều có vẻ hợp lệ, nhưng **toàn bộ policy không nhất quán**.

### 13.1. Một bản cấu hình nguyên bộ

~~~json
{
  "tenantId": 17,
  "schemaVersion": 3,
  "sourceRevision": 43,
  "publishedAt": "2026-12-05T08:00:00Z",
  "enrollment": {
    "maxActiveEnrollments": 3,
    "requireVerifiedEmail": true
  },
  "ui": {
    "showNewEnrollmentBanner": true
  }
}
~~~

Nếu snapshot nhỏ, lưu một immutable value theo revision và publish con trỏ tới revision mới:

~~~text
config-snapshot:v3:t17:rev42 -> immutable snapshot 42
config-snapshot:v3:t17:rev43 -> immutable snapshot 43
config-current:v3:t17 -> 43
~~~

Reader đọc revision **một lần**, rồi lấy toàn bộ value thuộc revision đó. **Không ghép phần enrollment ở rev43 với UI ở rev42** nếu các thành phần có dependency nội bộ. Nếu có thể đọc pointer rev43 trước khi blob rev43 sẵn sàng, sẽ xuất hiện miss bất thường; publisher cần ghi blob **trước** khi công bố pointer và có retry/validation.

### 13.2. Thứ tự publish an toàn

~~~mermaid
sequenceDiagram
    participant Admin as Admin writer
    participant DB as DB + outbox
    participant Pub as Config publisher
    participant Redis as Redis
    participant JVM as JVM readers
    Admin->>DB: Validate, save rev43 + outbox trong 1 transaction
    DB-->>Admin: COMMIT thành công
    DB->>Pub: ConfigSnapshotPublished rev43
    Pub->>Redis: PUT immutable snapshot rev43 với TTL phù hợp
    Redis-->>Pub: Ack
    Pub->>Redis: Advance current pointer nếu rev43 mới hơn
    Redis-->>Pub: Ack
    Pub-->>JVM: Notify rev43 / invalidate local pointer
    JVM->>Redis: Read current rev43 và snapshot rev43
~~~

Sơ đồ thể hiện **logic**; nó không ngụ ý DB, Redis và tất cả JVM cập nhật atomically. Cần xác định propagation SLO, retry, polling reconciliation và cách reader xử lý khi pointer mới đã hiện nhưng blob chưa load được.

### 13.3. Atomic swap ở JVM

Trong một process, dùng một reference tới **toàn bộ immutable snapshot**:

~~~java
public final class TenantConfigHolder {
    private final AtomicReference<ConfigSnapshot> current =
        new AtomicReference<>();

    public ConfigSnapshot current() {
        return current.get();
    }

    public void apply(ConfigSnapshot candidate) {
        if (!validate(candidate)) {
            throw new IllegalArgumentException("Invalid config snapshot");
        }

        current.updateAndGet(old ->
            old == null || candidate.sourceRevision() > old.sourceRevision()
                ? candidate
                : old);
    }
}
~~~

`validate(candidate)` là hàm nghiệp vụ cần hiện thực; ví dụ chưa mô tả nhiều tenant trong một holder hay cách load khi chưa có snapshot. `AtomicReference` giúp threads trong **một JVM** thấy nguyên bộ snapshot cũ hoặc mới, không thấy nửa cũ nửa mới; nó **không đồng bộ hóa 12 JVM** với nhau.

### 13.4. Không dùng version bất kỳ để so lớn/nhỏ

Nếu revision là UUID/random hash, không thể dùng toán tử `>` để biết bản nào mới. Với rollback, có hai khái niệm khác nhau:

- **Release revision/epoch:** một số đơn điệu để nói publish nào mới hơn.
- **Payload version:** bản nội dung muốn phục hồi, có thể là snapshot cũ.

Ví dụ rollback trở lại payload rev42 nhưng publish **epoch44**:

~~~text
Current epoch: 43 -> 44
epoch44 payload = nội dung đã kiểm chứng ở rev42
~~~

Nếu trực tiếp hạ current pointer 43 → 42, một consumer đến trễ từ event 43 có thể đưa hệ về cấu hình mới lỗi lần nữa. **Rollback nội dung không nên đồng nghĩa rollback thứ tự publish**.

## 14. Cập nhật từ DB: after-commit, outbox và fan-out

Một thay đổi cấu hình cần xác thực người quản trị và ghi audit:

~~~text
BEGIN DB transaction
  Validate actor permissions và configuration schema
  Read old snapshot/revision có concurrency control
  Compute new snapshot, revision = old + 1
  UPDATE config / INSERT new immutable revision
  INSERT outbox ConfigPublished(eventId, tenant, oldRev, newRev)
COMMIT

Outbox publisher:
  publish event (có thể retry/lặp)

Cache consumer:
  publish new snapshot / advance version
  notify L1 invalidation / local swap
  record ack + lag
~~~

### 14.1. Tại sao không invalidation trước commit?

~~~mermaid
sequenceDiagram
    participant W as Admin writer
    participant DB as DB
    participant Cache as Redis/L1
    participant R as Reader
    W->>Cache: DEL config trước commit
    R->>Cache: MISS
    R->>DB: Đọc revision cũ 42
    R->>Cache: Put rev42 với TTL mới
    W->>DB: COMMIT revision 43
    Note over Cache: Bản cũ 42 có thể sống lâu hơn mong đợi
~~~

Eviction trước commit có thể làm một reader tải lại cấu hình cũ rồi cache nó. **After-commit invalidation** giảm race này nhưng không tự loại trừ một loader đã bắt đầu trước commit và hoàn tất sau commit.

### 14.2. Outbox là cơ chế bền vững, không phải magic instant consistency

Outbox giúp phục hồi khi writer crash sau commit nhưng trước khi gửi event. Nó không bảo đảm tất cả JVM thấy version mới **ngay cùng một thời điểm**, vì queue/network/retry có độ trễ. Với policy có giới hạn 2 giây, phải đo commit-to-observed lag và fail/validation phù hợp khi vượt ngưỡng.

### 14.3. Event idempotence và thứ tự

~~~text
Received: rev43, rev43 (duplicate), rev42 (late), rev44
Expected current: 44
~~~

Consumer phải không “apply rev42” sau khi đã apply rev43. Dùng target revision/epoch có trật tự từ nguồn có thẩm quyền, atomic advance nếu lớn hơn hiện tại hoặc reconciliation. Nếu publisher dùng nhiều partition, ordering **theo tenant/config family** cần được thiết kế; UUID eventId đơn lẻ giúp dedup nhưng không cho biết bản mới nhất.

### 14.4. Mất event hoặc Redis reset

Nếu Redis mất key `config-current:t17` và tự khởi tạo revision về 1, những cached snapshots revision 1 cũ còn TTL có nguy cơ được dùng lại. Cần lấy revision từ authoritative DB/config service hoặc dùng epoch/token không trùng, namespace version và quy trình restore/reseed tin cậy. **Cache không phải nơi duy nhất nắm trật tự thay đổi**.

### 14.5. Event chứa gì?

Ưu tiên event có:

~~~json
{
  "eventId": "cfg-evt-774",
  "tenantId": 17,
  "configFamily": "enrollment",
  "newRevision": 43,
  "committedAt": "2026-12-05T08:00:00Z",
  "schemaVersion": 3
}
~~~

Consumer có thể load snapshot từ authoritative store theo version. Không đẩy plaintext secret, khóa riêng hoặc payload nhạy cảm không cần thiết vào event bus/log. Nếu event mang full config, phải xét quyền đọc, retention, encryption và data minimization.

## 15. Stale fill: loader cũ không được ghi đè snapshot mới

~~~mermaid
sequenceDiagram
    participant R as Loader R
    participant DB as DB / read replica
    participant W as Writer W
    participant Redis
    R->>DB: Đọc rev42 (snapshot cũ)
    W->>DB: COMMIT rev43
    W->>Redis: Bump current revision 43
    DB-->>R: rev42
    R->>Redis: SET config rev42 sau event
    Note over Redis: Có thể revive bản cũ nếu key không versioned
~~~

Nếu cache key là `config:t17`, một `SET` muộn có thể ghi đè rev43 bằng rev42. Nếu key chứa revision và publisher chỉ advance pointer, loader rev42 có thể ghi **key rev42** mà reader dùng pointer rev43 sẽ không chọn. Tuy nhiên phải xử lý:

- JVM giữ pointer rev42 local quá lâu.
- Loader đọc **replica lag** nhưng vẫn ghi vào key rev43.
- Event invalidation đến trễ sau commit.
- Những source snapshots không có revision đáng tin.

### 15.1. Versioned immutable entry và current pointer

~~~text
Loader đọc current=42, query source snapshot 42.
Writer publish current=43.
Loader chỉ được ghi entry key revision=42.
Reader mới lấy current=43 nên không reuse entry revision=42.
~~~

**Không sửa key thành current revision 43 ngay lúc put** cho một result đã được tính trước. Cần gắn source value với revision của nó.

### 15.2. CAS trên key trống vẫn có lỗ hổng

`SET key value NX` chỉ ngăn overwrite nếu key đang tồn tại. Sau khi invalidation xóa key, loader cũ có thể SET rev42 vào key trống. Cần **generation/minVersion fence có thẩm quyền** hoặc immutable versioned keys; một null key không chứng minh source revision cũ được phép publish.

### 15.3. Replica lag có thể làm bẩn version mới

~~~text
T0 Source primary COMMIT rev43.
T1 Redis pointer current=43.
T2 Loader biết current=43, query read replica vẫn rev42.
T3 Loader SET snapshot rev42 dưới key "rev43".
~~~

Đây là lỗi nghiêm trọng: key trông đúng revision, content lại cũ. Adapter phải xác minh `snapshot.sourceRevision >= requiredMinRevision` khi publish; source reader có thể route sang primary/chờ replica đạt commit watermark, hoặc từ chối fill. Không dùng thời điểm truy vấn hay thời điểm Redis SET thay sourceRevision.

### 15.4. Atomic conditional publish

Nếu dùng Redis để quản lý pointer và snapshot cùng slot, có thể thiết kế Lua/Redis Function để kiểm tra revision và advance pointer một cách nguyên tử trong **Redis**, cùng policy key namespace. Nhưng Redis script không tạo giao dịch xuyên PostgreSQL; nếu version là authority, cần reconcile lại nguồn sau failover/restore. Trên Redis Cluster, key được dùng trong cùng atomic operation phải thỏa điều kiện slot phù hợp.

### 15.5. Đo stale fill

Tạo metric `config_stale_publish_rejected_total`, kèm bounded labels (cache family, tier, reason), không log toàn bộ payload hoặc tenant IDs hàng triệu giá trị. Có nhiều lần rejected không nhất thiết là lỗi: nó cũng có thể cho thấy invalidation race đã được chặn thành công.

## 16. Cấu hình runtime và feature flags: không trộn snapshot với quyền

Một feature flag có thể có:

~~~json
{
  "flag": "new-course-checkout",
  "environment": "prod",
  "tenantId": 17,
  "rolloutPercent": 10,
  "killSwitch": false,
  "revision": 102
}
~~~

Reader cần quyết định ai thuộc 10% **ổn định** qua nhiều request/instance:

~~~text
bucket = stableHash(flagId, tenantId, stableSubjectId) mod 10000
enabled = !killSwitch && bucket < rolloutPercent * 100
~~~

Đây là pseudocode; hash nên có algorithm/seed version ổn định, không dùng random trên mỗi request. Nếu mỗi JVM tính một kiểu hoặc context khác, người dùng có thể thấy bật/tắt luân phiên.

### 16.1. Flag không thay authorization

`checkoutEnabled=true` có nghĩa UI/flow có thể dùng tính năng, **không** có nghĩa user đã được phép thanh toán, truy cập course hay bỏ qua compliance checks. Quyền phải được kiểm tra bởi business/security policy độc lập, kể cả khi cached flag báo enabled.

### 16.2. Kill switch đòi contract khác label UI

Nếu admin tắt một tính năng lỗi và yêu cầu tác động trong 2 giây, L1 TTL 60 giây không đủ trừ khi có cơ chế immediate watch/poll, forced validation hoặc bypass khi flag đang ở trạng thái khẩn cấp. Với kill switch an toàn, cần đường propagation/ack và **stop condition** được giám sát. Không tuyên bố “global off ngay” khi hệ chỉ có event eventual.

### 16.3. Snapshot flag nguyên bộ

Các flags có dependency (A yêu cầu B, giao diện mới đòi serializer mới) cần publish cùng **revision snapshot** hoặc dependency version. Không để một instance bật A trước khi đã tải code/schema B. Cân nhắc gradual rollout, canary, schema compatibility và rollback có epoch mới.

### 16.4. Default khi không đọc được flag

Chọn theo risk:

- Một banner công khai: default off có thể ổn.
- Một phương án checkout mới: default off có thể an toàn để tránh flow chưa kiểm thử.
- Một flag nhằm **vô hiệu hóa tính năng nguy hiểm**: default cũ “on” có thể không an toàn.
- Một authorization policy: không dùng default allow chỉ vì config service timeout.

Chính sách fallback phải được domain/security owner xác nhận và viết test, không hardcode tất cả lỗi thành `false` hoặc `true`.

## 17. Dữ liệu nhạy cảm, secret và policy bảo mật

Reference catalog public thường phù hợp Redis shared. **Secret và chính sách bảo mật** không nên tự động đi chung pipeline:

- Secret phải quản lý qua secret manager/KMS, ACL, rotation và logging redaction.
- Không ghi access tokens, private keys hoặc connection passwords vào Redis shared chỉ để “tăng hit”.
- Nếu SDK/secret manager có local credential cache được hỗ trợ, phải tuân theo TTL/rotation/revocation và giới hạn quyền process.
- Không đưa secret vào cache key, ETag, event payload, metrics labels hoặc stack traces.
- Quyết định phân quyền theo user/role/resource có freshness SLO riêng; cache miss hay config timeout không đồng nghĩa được phép truy cập.

### 17.1. Cache cấu hình có thể gây rò rỉ xuyên tenant

Ví dụ sai:

~~~java
@Cacheable(cacheNames = "tenantSettings", key = "'settings'")
public TenantSettings settings(long tenantId) {
    return source.loadTenantSettings(tenantId);
}
~~~

Key cố định `settings` khiến tenant B có thể nhận settings của A. Sửa key ít nhất chứa tenant, region/projection/version cần thiết; đồng thời kiểm tra authorization **trước cached method hit**, không chỉ bên trong method có `@Cacheable`.

### 17.2. Public catalog cũng có thông tin riêng

Một danh mục category có thể khác giữa tenant A/B, locale vi/en hoặc gói license. “Danh mục” không mặc định “public cho mọi người”; phải phân loại audience và quyền trước khi quyết định key và cache tier.

### 17.3. Không cache cấu hình sai schema

Nếu deployment mới không đọc được snapshot schema v5, không im lặng fallback sang v4 không tương thích. Có thể giữ last known good chỉ khi **schema compatibility và business fallback policy** cho phép; nếu không, fail với lỗi rõ, giữ audit và cảnh báo.

## 18. Khi Redis hoặc nguồn cấu hình bị lỗi: fallback có kỷ luật

Các outcome cần phân biệt:

~~~text
CACHE_HIT_VALID
CACHE_MISS
CACHE_HIT_EXPIRED_OR_WRONG_REVISION
CACHE_UNAVAILABLE
SOURCE_NOT_FOUND_CONFIRMED
SOURCE_UNAVAILABLE
CONFIG_SCHEMA_INVALID
AUTHORIZATION_DENIED
~~~

Một `RedisConnectionFailureException` không phải `SOURCE_NOT_FOUND_CONFIRMED`. Một response DB timeout không phải cấu hình mặc định. Đừng catch tất cả exception rồi tạo một `new Config(maxSeats=10)` không có provenance.

### 18.1. Last known good (LKG)

Một LKG đã được validate có thể giúp phục vụ **labels/UI settings** khi config service lỗi, nếu business cho phép stale tối đa. Mọi LKG nên mang:

~~~text
lastKnownGood:
  sourceRevision
  verifiedAt / loadedAt
  hardExpiresAt
  schemaVersion
  signature/checksum nếu cần
  owner / tenant / region
~~~

Không cấp một TTL mới mỗi khi dùng LKG: như vậy stale có thể bị kéo dài vô hạn qua nhiều lần restart. Trạng thái LKG phải được đo và cảnh báo.

### 18.2. Stale-if-error không áp cho mọi thứ

~~~text
Catalog label cũ 20s khi DB lỗi:
    có thể chấp nhận nếu UI policy cho phép.

Quota ghi, giá thanh toán, permission revoked:
    không tự phục vụ stale chỉ vì nguồn lỗi.
~~~

Đặc biệt nếu backend cache chỉ được kiểm tra sau authorization, cần đảm bảo security control vẫn hoạt động khi configuration source không sẵn.

### 18.3. Không biến outage Redis thành outage DB

Nếu 12 JVM cùng phát hiện Redis unavailable và tất cả chuyển sang đọc PostgreSQL cho mỗi request, nguồn có thể bị overload. Cần:

- Timeout ngắn có đo, bounded retries và circuit breaker.
- Single-flight local, bulkhead cho source reload.
- Local LKG chỉ trong policy allowed window.
- Load shedding hoặc fail closed đối với operation không thể xác minh.
- Thử nghiệm **toàn cụm mất Redis**, không chỉ một instance.

### 18.4. Negative caching

Một lookup `categoryId=999` trả không tồn tại **đã xác nhận** có thể negative cache ngắn để giảm DB QPS. Nhưng sau CREATE category 999 phải invalidate; replica lag có thể trả false negative. Không cache timeout/503 thành NOT_FOUND, không dùng một TTL dài cho negative lookup cấu hình runtime.

## 19. Cache stampede, preload và warming

Danh mục được đọc ở hầu hết request có thể trở thành **hot key**. Khi startup hoặc invalidation global, các instance cùng miss:

~~~mermaid
flowchart LR
    A["JVM 1"] --> Redis["Redis L2 miss"]
    B["JVM 2"] --> Redis
    C["JVM 3"] --> Redis
    Redis --> DB["Config DB / service"]
    DB --> Cost["Tăng connection pool wait / p99"]
~~~

### 19.1. Preload có chọn lọc

Không preload tất cả tenants, mọi locale và mọi flag nếu cardinality rất lớn. Ưu tiên **top tenants/active regions** và các snapshot cần thiết trước khi nhận traffic, có giới hạn concurrency và version validity. Nếu business cần ready-only-after-config-loaded, startup health/ready gate phải ghi rõ đúng contract.

### 19.2. Warming khác reload

- **Preload:** nạp trước khi có request để giảm cold miss.
- **Refresh:** cập nhật snapshot đang dùng theo revision/policy.
- **Reload:** nạp lại từ nguồn khi có thay đổi/timeout.
- **Warm-up sau deploy:** đưa các keys hot vào L1/L2 có giới hạn.

Không nạp Redis từ replica cũ rồi đánh dấu “rev43 ready” khi snapshot thực vẫn là rev42.

### 19.3. Caffeine coalescing

~~~java
CatalogSnapshot snapshot = localCache.get(
    key,
    k -> redisOrSourceLoader.load(k));
~~~

Việc này có thể tránh nhiều loader cùng key **trong một JVM**, nhưng không phải distributed lock. Nhiều JVM vẫn có thể cùng miss Redis. Khi cần coalescing xuyên JVM, cân nhắc distributed lease/token/fencing; không dùng `SET lock NX PX` rồi `DEL` vô điều kiện vì owner trước có thể xóa lock của owner mới.

### 19.4. Jitter và refresh ahead

Với catalog có TTL 120s, jitter có thể rải thời điểm expiry và refresh-ahead giúp giảm đồng loạt misses. Nhưng refresh mới **phải được validate schema, sourceRevision và hard deadline**, không ghi đè snapshot mới bằng read replica chậm hoặc kéo dài stale LKG.

## 20. Dung lượng, hiệu năng và chi phí

Một snapshot category 24 KiB, được cache trong 12 JVM theo 3.000 tổ hợp tenant+locale:

~~~text
Số entry L1 tối đa theo ví dụ = 12 × 3.000 = 36.000
Payload raw ước tính         = 36.000 × 24 KiB
                              = 864.000 KiB ≈ 843,75 MiB
~~~

Đây mới là **payload bytes**, chưa tính object headers, strings, arrays, map overhead và cache bookkeeping ở JVM. Nếu Caffeine giữ deserialized object graph, heap có thể lớn hơn đáng kể. Không chọn `maximumSize=3000` chỉ vì “36.000 entry không nhiều”.

### 20.1. Phân biệt các kích thước

~~~text
logical object size (Java heap)
serialized bytes (JSON/CBOR/Protobuf)
Redis MEMORY USAGE key (server object overhead)
wire bytes (protocol/TLS/compression)
~~~

Caffeine L1 có thể lưu DTO nên tốn heap/GC, Redis L2 lưu bytes cùng key overhead và replication/persistence overhead. Nén JSON có thể giảm network/Redis bytes nhưng tăng CPU decode, latency p99 và allocations.

### 20.2. Weigher thay cho số entry

Nếu snapshot size biến thiên rất lớn theo tenant:

~~~java
Cache<CatalogKey, CatalogSnapshot> local = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((CatalogKey k, CatalogSnapshot v) -> {
        long bytes = Math.max(1L, estimateBytes(v));
        return (int) Math.min(bytes, (long) Integer.MAX_VALUE);
    })
    .build();
~~~

`estimateBytes(v)` là hàm ước lượng kích thước trả về `long` cần triển khai. Caffeine yêu cầu `weigher` trả về `int`, nên ví dụ giới hạn giá trị lớn theo `Integer.MAX_VALUE`. Caffeine weight là **ước lượng/admission theo weight**, không phải phép đo chính xác Java retained heap; giới hạn weight không tự bảo đảm JVM không OOM. Đừng dùng một phép serialize nặng trong weigher của hot path nếu chi phí lớn.

### 20.3. Đo với workload thực

So các kịch bản:

| Kịch bản | Lợi ích tiềm năng | Chi phí/rủi ro |
| --- | --- | --- |
| Không cache | Luôn đọc nguồn, dễ hiểu consistency | DB/config service QPS cao |
| Caffeine L1 | RTT rất thấp, giảm Redis load | JVM heap và stale per-instance |
| Redis L2 | Shared snapshot, dễ phối hợp nhiều instances | Network/serialization, Redis hot key |
| L1 + L2 | Hit local nhanh, shared fallback | Hai TTL và invalidation phức tạp |
| Static immutable snapshot kèm release | Không cần runtime DB với dữ liệu chuẩn | Thay dữ liệu có thể cần deploy |
| Versioned publish + warming | Consistency/rollout rõ | Epoch tracking, memory churn, event lag |

Đánh giá bằng p50/p95/p99, L1/L2 hit ratio, source QPS, heap/GC, Redis CPU/memory, events lag và freshness violations, không chỉ số cache entries.

## 21. Thay đổi một danh mục ảnh hưởng những cache nào?

Ví dụ category 42 thuộc tenant 17 được đổi nhãn, chuyển parent hoặc tắt hiển thị:

| Mutation | Object/detail cache | Category tree | Search/filter/page | Cấu hình nghiệp vụ |
| --- | --- | --- | --- | --- |
| Đổi nhãn tiếng Việt | `category:42:vi` | Tree `t17:vi` | Search theo label, sorting theo label | Không nhất thiết |
| Chuyển parent 41 → 99 | Category detail | Tree tất cả locale liên quan | Query subtree c41 và c99 | Có thể ảnh hưởng rule theo category |
| Set hidden=true | Category detail | Public tree | Public search/list/count | Feature/policy scope liên quan |
| Xóa category | Detail bị xóa/negative | Tree | Membership, count, facets | Quan hệ default/allowed categories |
| Thêm bản dịch tiếng Anh | `category:42:en` | Tree `t17:en` | Search theo locale en | Không nhất thiết |
| Thay logo CDN URL | Projection logo | Tree/list nếu chứa URL | Có thể ảnh hưởng UI asset keys | Không |

**Một thay đổi ở danh mục không chỉ làm sai cache detail**. Nếu category là điều kiện lọc, thay đổi membership sẽ tác động tới query result caching. Nếu category tree có nested children, chuyển parent thay đổi breadcrumbs/subtree lẫn các kết quả query dựa vào subtree.

### 21.1. Lập dependency map trước khi viết evict

~~~text
CategoryChanged(t17, id42, oldParent41, newParent99, revision1288)
  -> category-detail t17/42
  -> category-tree t17/locale*
  -> category-subtree t17/41 và t17/99
  -> search/list/count nếu membership/visibility đổi
  -> L1 listeners / L2 group generation
~~~

`locale*` trong sơ đồ là ký hiệu logic cho tập locale cần cập nhật, **không phải lệnh `KEYS category:*` dùng để quét production**. Trong hiện thực, dùng group generation/registry hoặc tập locale được quản lý có kích thước hữu hạn.

### 21.2. Before và after state

Nếu category chuyển từ parent 41 sang 99, cần invalidate **nhóm cũ lẫn nhóm mới**. Writer chỉ gửi `CategoryUpdated(id42)` mà không có old parent có thể bỏ sót subtree 41. Event nên chứa changed fields / old+new group identifiers hoặc consumer lấy một change record chính xác theo transaction.

### 21.3. Không tạo vô hạn dependency index

Reverse index `category42 → mọi query key` có thể phình to theo filter/sort/page/locale. Với nhiều query variants, group generation theo tenant/category có thể khả thi hơn. Tuy nhiên **generation quá thô** (toàn hệ thống) khiến đổi một label gây miss storm ở mọi tenant. Chọn granularity từ workloads và mutation graph.

## 22. Cấu hình có cấp kế thừa và override

Nhiều SaaS có thứ tự:

~~~text
global default
  -> region override
    -> tenant override
      -> feature/cohort override
~~~

Ví dụ:

~~~text
global.enrollment.maxActive = 10
region=eu.enrollment.maxActive = 8
tenant=17.enrollment.maxActive = 3
~~~

Kết quả tenant 17 là 3, nhưng nếu tenant 17 xóa override, kết quả trở lại 8 hay 10 tùy region. Cache key chỉ chứa `tenant=17` là chưa đủ nếu result còn phụ thuộc region/feature context; bản sao cũng phải có dependency revisions của những lớp kế thừa liên quan.

### 22.1. Cache raw layers hay effective snapshot?

| Phương án | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Cache từng layer raw | Có thể tái sử dụng defaults | Nhiều GET và nguy cơ trộn revision |
| Cache effective per-tenant snapshot | Một GET, application dùng ngay | Global change làm invalidation nhiều tenant |
| Effective snapshot theo dependency revisions | Key tự đổi khi dependency đổi | Cần đọc/biết revision của nhiều layer |

Nếu business cần **một policy nguyên tử**, hiệu quả cache per tenant nên giữ dependency vector:

~~~json
{
  "tenantId": 17,
  "effectivePolicy": {"maxActive": 3},
  "dependencies": {
    "globalRevision": 20,
    "regionRevision": 12,
    "tenantRevision": 43
  }
}
~~~

Khi global default đổi nhưng tenant 17 có override hoàn toàn, có thể không cần invalidate `maxActive` cho tenant này. Nhưng để tối ưu chính xác phải biết **trường nào override trường nào**. Nếu không chắc, invalidate rộng một cách có budget, rồi đo.

### 22.2. “Không khai báo” khác “đặt null”

Trong một hệ nhiều layer, `missing override` có thể nghĩa là “kế thừa”, còn `explicit null` có thể nghĩa là “tắt/clear giá trị”. Cache serializer/DTO phải giữ semantics này rõ, không dùng null mặc định cho cả hai.

### 22.3. Config release có thể phải validate toàn bộ effective values

Ví dụ tenant set `maxActiveEnrollments=3` nhưng global config mới đặt `minActiveEnrollments=5`. Từng layer riêng có thể hợp lệ, nhưng **effective snapshot không hợp lệ**. Publisher phải validate cross-field dependencies sau khi merge, không publish snapshot chỉ vì hai bản raw đều parse được.

## 23. Một thiết kế Spring service tường minh

Với catalog đơn giản, `@Cacheable` có thể đủ. Với policy phải dùng cùng revision, cần một service/port có kiểm soát hơn.

### 23.1. DTO của request và kết quả

~~~java
public record ConfigQuery(
    long tenantId,
    String region,
    Long requiredMinRevision,
    boolean strongConsistency
) {}

public record VersionedConfig(
    ConfigSnapshot snapshot,
    long publishedEpoch,
    long sourceRevision,
    Instant verifiedAt,
    Instant hardExpiresAt
) {}

public interface ConfigSource {
    VersionedConfig loadAtLeast(ConfigQuery query);
}

public interface ConfigCache {
    Optional<VersionedConfig> find(ConfigQuery query);
    void put(ConfigQuery query, VersionedConfig value);
    void invalidate(long tenantId, String region, long epoch);
}
~~~

Một implementation production còn cần typed error model, tracing, authoritative revision service và schema compatibility. Đây là ví dụ thiết kế **contract**, không giả định mọi DB đều có API snapshot `loadAtLeast`.

### 23.2. Application read path

~~~java
public final class ConfigReadService {
    private final ConfigCache cache;
    private final ConfigSource source;
    private final Clock clock;

    public ConfigReadService(
            ConfigCache cache, ConfigSource source, Clock clock) {
        this.cache = cache;
        this.source = source;
        this.clock = clock;
    }

    public VersionedConfig read(ConfigQuery query) {
        if (!query.strongConsistency()
                && query.requiredMinRevision() == null) {
            Optional<VersionedConfig> hit = cache.find(query);
            if (hit.isPresent()
                    && clock.instant().isBefore(hit.get().hardExpiresAt())) {
                return hit.get();
            }
        }

        VersionedConfig fresh = source.loadAtLeast(query);
        if (clock.instant().isBefore(fresh.hardExpiresAt())
                && !query.strongConsistency()) {
            cache.put(query, fresh);
        }
        return fresh;
    }
}
~~~

**Quan trọng:** đây là khung minh họa luồng policy, **chưa đủ để đảm bảo** last-published-epoch, distributed invalidation hay chống stale fill: adapter `cache.find/put` phải validate current authoritative epoch; source phải trả revision đủ mới, publish phải có fencing và concurrent loads phải có giới hạn. Một production implementation cần thêm error handling, read-version validation và kiểm thử stale gap.

### 23.3. Tại sao không lấy role từ một tham số caller tự khai?

Với config phụ thuộc quyền, query scope chỉ được xây từ **identity/security context đã xác thực**. `tenantId=17` do client truyền không tự chứng minh được phép đọc cấu hình tenant 17. Authorization cần chạy trên đường luôn thực thi trước cache hit, hoặc cache chỉ chứa dữ liệu thực sự public.

### 23.4. Source revision không phải “thời điểm load”

Nếu read replica đang ở rev42 còn DB primary đã commit rev43, `verifiedAt=now` không chứng minh rev42 đủ mới. `loadAtLeast` phải kiểm tra revision/watermark từ nguồn có thẩm quyền; nếu không đáp ứng, trả outcome consistency-not-satisfied thay vì gắn rev43 giả vào envelope.

### 23.5. Test Spring proxy

Nếu dùng `@Cacheable` façade, `this.get(...)` trong cùng bean thường bypass caching interceptor. Test phải gọi qua Spring-managed bean/proxy và kiểm tra source calls; nếu logic yêu cầu nhiều bước/generation, explicit service thường dễ kiểm soát hơn annotation.

## 24. Quản trị publish, rollout và rollback cấu hình

Một cấu hình thay đổi có thể quan trọng ngang một deploy code. Runbook nên có:

1. **Draft:** soạn config mới chưa ảnh hưởng runtime.
2. **Validate:** schema, cross-field invariants, tenant/region permissions, dependency compatibility.
3. **Approve:** người có quyền phê duyệt, audit who/what/why.
4. **Persist:** version mới bất biến, outbox trong cùng DB transaction.
5. **Canary:** một tenant/cohort hoặc một tỷ lệ traffic có stable assignment.
6. **Publish:** advance epoch/pointer, notify/invalidate L1/L2.
7. **Observe:** propagation lag, p99, errors, business KPI, rollback thresholds.
8. **Rollback:** publish **epoch mới** trỏ payload cũ đã kiểm chứng; không giảm revision một cách tùy tiện.
9. **Reconcile:** periodic compare giữa cache/reader revision và authoritative current.

### 24.1. Không coi cache invalidation là publish thành công

Nếu event đã gửi nhưng JVM B mất kết nối và vẫn giữ rev42, thao tác publish chưa đạt mục tiêu rollout nếu yêu cầu toàn hệ chuyển sang rev43 trong 2 giây. Cần theo dõi **ack/revision heartbeat** theo instance/cohort hoặc chấp nhận explicit eventual window. Không dựa vào một log “Redis DEL succeeded” để kết luận mọi reader đã cập nhật.

### 24.2. Tách rollout data và rollout code

Nếu config rev43 yêu cầu trường JSON v5 mà code bản cũ chỉ hiểu v4, publish data trước khi code tương thích có thể làm nhiều instance lỗi. Chiến lược:

~~~text
Phase 1: Deploy readers hỗ trợ cả v4 và v5.
Phase 2: Canary publish config schema v5.
Phase 3: Expand; monitor readers và source QPS.
Phase 4: Ngừng ghi schema v4 sau khi clients cũ thoát.
Phase 5: Cleanup old keys theo TTL và runbook.
~~~

Versioned key/schema không tự xử lý backward compatibility; phải có **contract test** trên cả reader cũ và mới nếu rolling deploy.

### 24.3. Không cho rollback mở lại một tính năng bị khóa vì bảo mật

Một rollback “quay về cấu hình v42” có thể vô tình bỏ qua kill switch hoặc deny policy vừa ban hành ở v43. Release manager cần phân loại **rollback payload nào được phép**, giữ security overrides/epochs độc lập và kiểm thử các constraints bất biến.

## 25. Metrics và tín hiệu vận hành

| Metric gợi ý | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| `catalog_cache_hit_total` | L1/L2 hits | Có tránh source QPS? |
| `catalog_cache_miss_total` | Miss theo family | TTL/publish tạo burst? |
| `config_snapshot_age_seconds` | Tuổi nguồn trên response | Có vượt hard age? |
| `config_current_revision` | Revision đang dùng của từng cohort | Instance nào chậm? |
| `config_published_revision` | Revision authoritative mới | Có propagation lag? |
| `config_propagation_lag_seconds` | Commit → revision observed | Đạt rollout SLO? |
| `config_stale_publish_rejected_total` | Loader cũ bị từ chối | Có race đang xảy ra? |
| `config_snapshot_validation_fail_total` | Invalid payload | Có issue schema/merge? |
| `config_source_load_total` | Lượt đọc DB/config service | Cache hiệu quả? |
| `config_source_load_duration_seconds` | p95/p99 load source | Cold path tốn bao nhiêu? |
| `cache_payload_bytes` | Value size distribution | Big snapshot? |
| `caffeine_evictions_total` | L1 pressure | maxSize/weight phù hợp? |
| `redis_used_memory_bytes` | Memory budget | Config cache tăng vô hạn? |
| `redis_cache_errors_total` | Timeout/connection failures | Có fallback storm? |
| `outbox_publish_lag_seconds` | Event backlog | Có bỏ sót invalidation? |
| `config_lkg_used_total` | Tần suất fallback bản cũ | Có che lỗi nguồn quá lâu? |
| `config_read_bypassed_total` | Strong reads bỏ cache | Cache hit ratio diễn giải đúng? |
| `api_request_duration_seconds` | p95/p99 endpoint | Người dùng có lợi? |
| `db_pool_wait_seconds` | Áp lực pool nguồn | Outage Redis có lan sang DB? |
| `security_policy_stale_violation_total` | Vi phạm security freshness | Cần incident? |

Tên metric là **minh họa**, không khẳng định Spring, Redis hoặc Caffeine tự có tất cả. Metrics về revision, propagation lag, source watermark và security freshness thường phải implement ở application/event layer.

### 25.1. Chỉ tính hit ratio trên actual lookups

~~~text
Cache hit ratio = cache hits / (cache hits + cache misses)

Source avoidance rate = requests không cần gọi source / total requests
~~~

Strong reads cố tình bypass cache **không nên bị tính là cache misses** nếu không lookup; phải báo thêm eligibility/bypass rate. Một cache hit ratio 99% trên 1% requests chưa chắc tạo lợi ích lớn.

### 25.2. Đừng gắn full tenant/key vào metrics labels

Hàng triệu tenant IDs, configuration keys hoặc subject IDs sẽ tạo cardinality lớn và có thể lộ dữ liệu nhạy cảm. Nhóm theo cache family, tier, status, region class, payload bucket, revision cohort được giới hạn; debug key nóng bằng sampling/masking và RBAC.

### 25.3. Alert theo SLO, không chỉ TTL

Ví dụ:

~~~text
Alert nếu:
  - revision drift giữa reader và authoritative vượt propagation budget
  - config snapshot hard age vi phạm
  - source QPS/DB pool wait tăng khi Redis outage
  - cache stale-fill rejects tăng bất thường cùng với p99
  - schema validation fail khi rollout
  - security kill switch propagation chưa đạt yêu cầu
~~~

Không đặt threshold cố định cho mọi ứng dụng; giá trị phải dựa trên tenant profile, traffic, hardware và risk category.

## 26. Ma trận kiểm thử: reference data và runtime config

| Ca | Dàn dựng | Kết quả bắt buộc |
| --- | --- | --- |
| Static reference release | Mã quốc gia v2 → v3 | Key/schema version đúng |
| Category rename | Chỉ label tiếng Việt thay | Cache tree/search liên quan invalidated |
| Category move | parent 41 → 99 | Cả old/new subtree đúng |
| Category hidden | visible → false | Public list không giữ entry sai |
| Locale isolation | t17:vi vs t17:en | Không trả label sai locale |
| Tenant isolation | Tenant 17/18 cùng ID | Không chia sẻ config nhầm |
| Schema evolution | Reader v4/v5 chạy song song | Không deserialize lỗi hoặc đọc nhầm |
| Nested immutable DTO | Caller cố sửa list/map | Cached snapshot không bị mutate |
| Config partial update | max=3, verifiedEmail=true | Không bao giờ thấy nửa rev42/rev43 |
| Config invalid payload | maxActive âm | Không publish, giữ valid snapshot |
| Config inheritance | Global/region/tenant override | Effective value đúng precedence |
| Override removed | Tenant remove custom max | Fallback đúng region/global |
| Feature rollout 10% | Nhiều JVM/cùng subject | Stable assignment |
| Kill switch | Flag off khẩn cấp | Áp trong propagation security budget |
| Authorization on hit | User mất quyền, cache có value | Không bỏ qua auth |
| Secret rotation | Credential mới/revoke cũ | Không dùng secret cache public |
| Redis SET + TTL | Writer crash giữa thao tác | Không có key vĩnh viễn do SET/EXPIRE tách |
| Cache eviction | Redis maxmemory xảy ra | Miss xử lý an toàn, source có budget |
| Local cache expiry | L1 30s, hard deadline còn 5s | Không phục vụ sau hard deadline |
| Caffeine multi-JVM | JVM B không nhận invalidate | TTL/watch/fencing bảo vệ SLO |
| Source replica lag | pointer rev43, replica rev42 | Không put rev42 dưới rev43 |
| Stale fill | Loader rev42 đến sau publish rev43 | Không ghi đè current |
| Event duplicate | rev43 nhận hai lần | Không rollback, không explode bumps |
| Event reordering | rev44 tới trước rev43 | Giữ 44 |
| Redis generation reset | Restore pointer cũ | Không tái dùng snapshot stale |
| DB rollback | Writer thất bại | Không công bố revision chưa commit |
| Outbox crash | Crash sau DB commit | Event replay sau restart |
| Source timeout | Config source không phản hồi | Không biến lỗi thành default/NOT_FOUND |
| Missing config | Source confirmed absent | Fallback/negative contract riêng |
| Last known good | Source mất 30s | Stale chỉ trong allowed window |
| Redis outage | 12 JVM cùng cache miss | DB bulkhead và API SLO được kiểm soát |
| Stampede | 200 concurrent reads cùng key | Local coalescing/source budget |
| Large snapshot | Value 20 MiB | Giới hạn heap/network, tránh hot big key |
| Spring self-invocation | `this.cachedMethod()` | Detect annotation bypass |
| Multiple CacheManagers | Caffeine + Redis | Chọn manager rõ, không nhầm multi-tier |
| Rollback | Payload v42 publish ở epoch44 | Không hạ pointer xuống 42 |

### 26.1. Concurrency test với barrier

~~~text
T0: Loader A đọc revision 42 từ replica rồi dừng trước cache put.
T1: Writer commit revision 43 và outbox event.
T2: Consumer publish snapshot 43, advance current pointer.
T3: Reader B dùng revision 43.
T4: Cho loader A tiếp tục put.

ASSERT:
  - A không ghi đè pointer hoặc snapshot rev43 bằng rev42.
  - Reader mới không dùng entry rev42 nếu phải thấy rev43.
  - L1 không giữ pointer cũ quá freshness window.
  - DB QPS và API p99 nằm trong SLO.
~~~

Đừng dùng `Thread.sleep(10)` ngẫu nhiên làm bằng chứng; dùng latch/barrier và test Redis/DB thực với transaction có kiểm soát. Một fake cache giúp unit test policy nhưng **không chứng minh** Redis script atomicity hay replica replication.

### 26.2. Test config snapshot nguyên bộ

~~~text
Initial snapshot:
    revision 42, maxActive=10, requireVerifiedEmail=false

New snapshot:
    revision 43, maxActive=3, requireVerifiedEmail=true

Trong lúc publisher/swap đang chạy, reader đồng thời gọi 100.000 lần.

ASSERT:
    Chỉ thấy (10,false) hoặc (3,true).
    Không bao giờ thấy (3,false) hay (10,true).
~~~

Một `AtomicReference` tới immutable snapshot giúp bảo vệ **một JVM**; khi test qua nhiều JVM, assert mỗi response nội bộ nhất quán, sau đó đo propagation lag để đảm bảo yêu cầu cross-instance.

### 26.3. Test điều kiện khó: cache hit nhưng quyền đã đổi

~~~text
1. User A có quyền xem cấu hình tenant 17.
2. A đọc, snapshot được cache ở L1/L2.
3. Admin thu hồi quyền của A.
4. A đọc lại cùng endpoint.
5. EXPECT: kiểm tra quyền chạy ngay cả khi cache HIT;
   không trả snapshot cũ trái security SLO.
~~~

Không chỉ test cache key có user ID. Key đúng không đủ nếu authorization đã bị thu hồi mà cached allow decision vẫn tồn tại.

## 27. Bài tập tình huống: danh mục và cấu hình đăng ký trong SaaS

Một hệ thống học trực tuyến có:

- 12 Spring Boot JVM, Caffeine L1 TTL 60 giây và Redis L2 TTL 180 giây.
- PostgreSQL primary/read replica, replica có thể trễ 2–4 giây khi tải cao.
- 3.000 tổ hợp tenant+locale tích cực, snapshot category trung bình 24 KiB.
- API catalog nhận 24.000 GET/s; cache hit L1 90%, hit Redis 80% trên những L1 misses.
- Admin có thể đổi category tree, ẩn category, sửa `enrollment.maxActive` và bật/tắt feature flags.
- Business chấp nhận nhãn category cũ tối đa 120 giây, nhưng yêu cầu **giới hạn đăng ký mới có hiệu lực khi writer công bố thành công**.
- Cache key hiện tại chỉ `categories` và `config`, không có tenant/locale/version.
- Admin update từng field Redis bằng các `SET` rời, không có DB outbox.
- Service dùng `@Cacheable` trên method chứa kiểm tra quyền và xử lý config.
- Khi Redis lỗi, mỗi JVM tự load DB cho mọi cache miss; một instance còn giữ last-known-good không giới hạn tuổi.

Sự cố:

1. Tenant B thấy cây danh mục của tenant A.
2. Sau publish policy rev43, một số request dùng `maxActive=3` nhưng `requireVerifiedEmail=false` của rev42.
3. Một admin phát kill switch nhưng vài JVM chỉ nhận sau 60 giây.
4. Loader từ replica rev42 ghi đè Redis key sau khi publish rev43.
5. Sau Redis outage, DB pool cạn và p99 vượt SLO.

### Câu hỏi

1. Xác định những lỗi **scope key** và **authorization boundary**.
2. Phân biệt quy tắc độ mới của catalog labels với quota và kill switch.
3. Thiết kế key có tenant, locale, environment, schema và revision.
4. Làm sao cập nhật hai thuộc tính `maxActive`, `requireVerifiedEmail` mà reader không thấy trạng thái trộn?
5. Với category snapshot đã 115 giây tuổi ở Redis và business hard age 120 giây, L1 còn được giữ bao lâu tối đa?
6. Dùng DB transaction + outbox như thế nào để publish revision 43?
7. Nếu rev44 là rollback về payload rev42, vì sao không nên hạ current pointer xuống 42?
8. Redis `SET NX` có đủ chặn loader rev42 khi key bị xóa không?
9. Nếu L1 hit 90% và Redis hit 80% trên 10% L1 misses, khoảng bao nhiêu source loads/s ở mô hình đơn giản?
10. Ước lượng payload raw trong L1 nếu 12 JVM đều giữ 3.000 snapshot 24 KiB; còn thiếu overhead gì?
11. Khi Redis outage, thiết kế fallback có những giới hạn nào để không làm PostgreSQL quá tải?
12. Đề xuất ít nhất tám metric và sáu test trước khi rollout.

### 27.1. Gợi ý lời giải

**1.** Key `categories`/`config` thiếu tenant/locale/version, gây cross-tenant collision. Khi `@Cacheable` hit, method chứa authorization có thể không chạy; phải chuyển auth ra đường luôn thực thi hoặc chỉ cache public projection đúng scope.

**2.** Catalog label có thể stale trong 120 giây nếu policy cho phép; quota trong writer path cần đọc authoritative policy revision hoặc kiểm tra version theo transaction; kill switch cần propagation SLO riêng, không dựa L1 TTL 60 giây nếu yêu cầu 2 giây.

**3.** Ví dụ `category-tree:v4:env=prod:tenant=17:locale=vi:rev=1288` và `enrollment-policy:v3:env=prod:tenant=17:region=vn:epoch=43`. Key cần canonical hóa và không lộ secret.

**4.** Validate rồi publish **immutable ConfigSnapshot rev43** chứa cả hai trường; JVM dùng AtomicReference hoán đổi nguyên bộ, Redis dùng versioned blob và con trỏ published revision. Không update fields riêng lẻ rồi coi như một snapshot.

**5.** Tối đa **5 giây** còn lại của hard deadline, có thể ít hơn do clock/provider overhead; không được cấp TTL L1 mới 60 giây. Nếu đã quá deadline thì không serve.

**6.** DB transaction lưu config rev43 và outbox event cùng commit; consumer publish snapshot mới, advance epoch có kiểm soát, notify các JVM, retry/dedup và theo dõi lag. Eventual propagation không tự đạt strong consistency; writer/business cần cơ chế enforce.

**7.** Một event rev43 đến trễ có thể re-apply payload lỗi nếu rollback chỉ đưa pointer về 42. Publish **epoch44** có payload rev42 đã kiểm chứng, giữ ordering monotonic và audit.

**8.** Không. Sau `DEL`, key trống nên loader rev42 có thể `SET NX` thành công. Cần revision fence/generation authoritative hoặc immutable versioned keys; không để source replica v42 ghi vào key rev43.

**9.** 24.000 × (1−0,90) × (1−0,80) = **480 source loads/s** theo mô hình mỗi L2 miss đi nguồn. Thực tế có request phân bố không đều, coalescing, retries và negative results; cần đo source QPS.

**10.** 12 × 3.000 × 24 KiB = 864.000 KiB ≈ **843,75 MiB payload**. Còn Java object graph/headers, hash maps, cache bookkeeping, serializers, duplicate objects, GC pressure, overhead Redis/network.

**11.** Local LKG chỉ trong allowed window, source bulkhead/rate limit, timeout, circuit breaker, bounded retry, degraded mode và fail closed với quota/security-sensitive operations. Prewarm/refresh có budget; không để 12 JVM đồng loạt bắn DB.

**12.** Metric: current/published revisions, propagation lag, snapshot age, L1/L2 hits, source loads, Redis timeouts, DB pool wait, p95/p99, validation errors, rejected stale fill, LKG usage, outbox lag, security freshness violations. Test: tenant/locale isolation, auth on hit, atomic snapshot swap, rev42 late loader, replica lag, duplicate/out-of-order events, rollback epoch44, L1 hard deadline, Redis outage stampede, schema migration/kill switch.

## 28. Checklist thiết kế và triển khai

~~~text
Đã phân biệt mã tham chiếu, danh mục thay đổi, runtime config, feature flag và secret chưa?
Mỗi family có source of truth và business owner rõ chưa?
Có xác định stale budget cho UI labels khác quota/permission không?
Reference data thật sự immutable hay phải cập nhật không deploy?
Key có tenant, locale, region, environment, audience và schema version chưa?
Catalog tree có được cache theo snapshot nhất quán hay đang trộn parent/child không?
Snapshot có sourceRevision, loadedAt, hardExpiresAt và schemaVersion chưa?
Immutable DTO có tránh sửa collection trực tiếp qua shared reference chưa?
Caffeine maximumSize/maximumWeight có dựa trên working set/heap budget không?
Redis key có TTL hữu hạn và value+expiry cùng một thao tác không?
L1 nạp từ L2 có cap TTL theo business hard deadline không?
@Cacheable facade có được gọi qua Spring proxy thật không?
Authorization có chạy ngay cả khi backend cache HIT không?
CompositeCacheManager có bị nhầm với L1→L2 read-through không?
@ConfigurationProperties có bị nhầm là runtime config tự hot-reload không?
Cấu hình nghiệp vụ có typed schema và cross-field validation chưa?
Có publish snapshot nguyên bộ thay vì SET từng field rời rạc chưa?
Writer có ghi DB revision và outbox trong cùng transaction chưa?
Consumer có retry, dedup, revision ordering và reconciliation chưa?
Rollback có publish epoch mới thay vì quay lùi pointer tùy tiện không?
Event mất/trễ có được phát hiện qua lag và revision heartbeat chưa?
Redis restore/generation reset có gây reuse snapshot cũ không?
Stale loader có thể ghi đè current revision sau invalidation không?
Read replica lag có thể ghi content rev42 dưới key rev43 không?
Source read mạnh có đáp ứng requiredMinVersion ở write boundary không?
Feature flag rollout có stable cohort assignment và schema compatibility chưa?
Kill switch có propagation SLO và fail behavior riêng chưa?
Stale-if-error/LKG có bị áp cho quota, secret hoặc permission trái policy không?
Missing config có được phân biệt với Redis/source timeout chưa?
Negative cache có TTL ngắn và invalidate khi config mới được tạo chưa?
Preload catalog có chọn lọc, tránh warm mọi tenant/locale đồng loạt không?
Cache stampede xuyên nhiều JVM có source bulkhead hoặc coordination phù hợp không?
Snapshot lớn có làm Redis hot/big key, JVM GC và bandwidth tăng không?
Config inheritance/override có dependency revisions và null semantics đúng không?
Category rename/move/delete có invalidate tree, search và query membership liên quan không?
Metrics có config age, current revision, propagation lag, L1/L2 hit, source QPS không?
Logs/metrics có tránh raw token, secret, userId và full high-cardinality keys không?
Đã test schema rolling deploy, rollback, stale fill, replica lag, Redis outage chưa?
Đã test cross-tenant, auth revoke, atomic snapshot swap và hard freshness chưa?
Rollout có canary, abort thresholds, audit, feature flag và ownership chưa?
~~~

**Ghi nhớ:** **Danh mục tham chiếu và dữ liệu cấu hình đều có thể cache, nhưng không thể dùng một TTL và một chiến lược invalidation cho tất cả**. Cần tách catalog/labels ít nhạy cảm khỏi quota, feature kill switch, authorization và secrets; xây **key đúng phạm vi**, **snapshot bất biến có sourceRevision và hard deadline**, **publish sau commit với outbox/version**, **fan-out tới Caffeine L1/Redis L2**, chống loader cũ và replica lag, đồng thời quy định **last-known-good/fallback theo rủi ro nghiệp vụ**. Chỉ khi đo được freshness, propagation lag, source QPS, heap, Redis memory và p95/p99, cache mới thực sự giảm tải mà không làm sai hành vi hệ thống.
