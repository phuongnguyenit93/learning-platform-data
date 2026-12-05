# Đặt TTL giống nhau cho mọi loại dữ liệu

## Mục tiêu học tập

Trong chương **Lỗi thiết kế** của module **DATA_CACHING**, đặt cùng một TTL (*time to live*, thời gian sống) cho mọi cache là một trong những cách tạo ra hệ thống **trông đơn giản nhưng sai về độ mới hoặc lãng phí tài nguyên**. Một nhãn danh mục ít thay đổi, giá khuyến mại cập nhật thường xuyên, tồn kho cần phản ánh nhanh, quyền truy cập phải thu hồi đúng hạn, và marker `NOT_FOUND` không nên được xử lý bằng cùng một “TTL 30 phút” chỉ vì cùng dùng Redis hoặc Caffeine.

Mục tiêu của DATA_CACHING là giảm độ trễ, giảm tải nguồn nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**, từ thiết kế key, TTL, eviction, invalidation và chống stampede đến cache phân tán với Caffeine, Redis, Spring Cache và đo hiệu quả thực tế. Bài này hướng dẫn phát hiện và sửa **anti-pattern một TTL cho mọi loại dữ liệu**, đồng thời phân biệt những trường hợp TTL không đủ để đáp ứng yêu cầu bảo mật hay consistency.

Sau bài học, bạn sẽ có thể:

- Giải thích vì sao một TTL toàn cục gây **stale data** cho dữ liệu biến động nhanh và gây **MISS không cần thiết** cho dữ liệu ổn định.
- Phân loại cache theo **mức độ nhạy cảm, độ biến động, SLA độ mới, tần suất reuse, chi phí tải nguồn, độ lớn value và cơ chế invalidation**.
- Phân biệt `expireAfterWrite`, `expireAfterAccess`, TTL tuyệt đối, **soft TTL**, **hard deadline**, refresh, invalidation và eviction.
- Đề xuất **TTL theo nhóm dữ liệu** thay vì mỗi key tùy tiện hay một con số duy nhất.
- Dùng **remaining TTL** khi chuyển Redis L2 → Caffeine L1, không vô tình gia hạn tuổi dữ liệu nguồn.
- Thiết kế TTL an toàn cho **product price, inventory, catalog metadata, search result, negative cache, permissions, personalized content, session và versioned immutable assets**.
- Biết lúc nào phải **không cache**, yêu cầu authoritative read, hoặc sử dụng invalidation/versioning thay vì trông chờ TTL.
- Cấu hình per-cache expiry ở Caffeine, Redis và Spring Cache, hiểu giới hạn của annotation `@Cacheable` và Redis key TTL.
- Dùng jitter, single-flight và origin load budget để hạn chế cache stampede khi nhiều keys cùng expire.
- Xây ma trận kiểm thử với fake clock, Redis TTL/PTTL, invalidation, race, sourceVersion và per-key/per-tier policies.
- Đo hiệu quả qua **valid HIT, stale served, origin QPS, latency p95/p99, memory, expiration/eviction và error rate**, không chỉ global hit rate.

## 1. Bối cảnh: một TTL duy nhất đang điều khiển nhiều loại dữ liệu

Giả sử hệ thống thương mại điện tử đặt:

```yaml
spring:
  cache:
    caffeine:
      spec: maximumSize=10000,expireAfterWrite=1800s
```

Và Redis cache mặc định:

```text
DEFAULT_TTL = 30 minutes
```

Các cache names:

```text
categoryTree
productDetails
productPrice
inventoryAvailable
catalogSearchPage
userEntitlements
productNotFound
promotionBanner
```

Nhìn qua, mọi entry đều tự hết hạn trong 30 phút, ít cấu hình và dễ hiểu. Nhưng về nghiệp vụ, một số dữ liệu có thể đổi nhiều lần trong 30 phút, một số khác ổn định nhiều ngày, còn một số **không được phép phục vụ quyền đã bị thu hồi ngay cả một lần**.

### 1.1. Hai loại tác hại đối nghịch

**TTL quá dài** so với freshness budget:

- Giá cũ sau khi khuyến mại kết thúc.
- Tồn kho còn hàng trong cache khi nguồn đã hết.
- Kết quả tìm kiếm chứa sản phẩm không còn hợp lệ.
- Quyền ALLOW tiếp tục tồn tại sau khi revoke.
- Negative cache `NOT_FOUND` che tài nguyên mới tạo.
- Value lớn sống lâu, chiếm memory và có thể đẩy hot entries khác.

**TTL quá ngắn** so với đặc tính dữ liệu:

- Metadata danh mục ít đổi vẫn tải database mỗi 30 giây.
- CDN liên tục revalidate một biểu tượng versioned bất biến.
- Cache liên tục expire đúng lúc traffic peak.
- Origin load/Redis writes tăng, làm tăng chi phí và p99.
- Nhiều keys expire gần nhau tạo thác MISS/cache stampede.

**Kết luận:** TTL phải xuất phát từ **hợp đồng dữ liệu** và mức chịu đựng stale, không chỉ từ một cấu hình có sẵn.

## 2. TTL là gì và không phải là gì?

TTL thường là **thời gian cache backend cho phép key còn hiệu lực** tính từ một mốc, ví dụ khi ghi.

```mermaid
flowchart LR
    A["T0: ghi value v41"] --> B["T0 + TTL: hết hạn policy"]
    B --> C["T1: lookup -> MISS/refresh"]
    C --> D["T2: load source v42"]
    D --> E["Publish value mới"]
```

Nhưng TTL không đồng nghĩa:

- Nguồn dữ liệu chắc chắn sẽ thay đổi đúng khi TTL hết.
- Cache tự phát hiện nguồn đổi trước deadline.
- Quyền đã bị revoke sẽ bị vô hiệu ngay.
- Value hết TTL sẽ biến mất vật lý đúng từng millisecond.
- Redis sẽ xóa mọi bản sao ở Caffeine, CDN, browser hay backup.
- Eviction không thể xảy ra trước TTL.
- Số lần cache MISS bằng số lần entry hết hạn.
- TTL lớn hơn luôn nâng hit rate và giảm tổng latency.

### 2.1. TTL thường bắt đầu từ đâu?

Với Redis `SET key value EX 60`, TTL của Redis key tính từ lệnh SET đó. Với Caffeine `expireAfterWrite(Duration.ofSeconds(60))`, thời hạn thường gắn với lần ghi/thay thế entry theo policy. Không suy **60 giây từ lần ghi vào L1** là bằng **60 giây từ lúc snapshot nguồn được tạo**.

### 2.2. TTL như giới hạn tuổi tối đa hay chỉ một công cụ?

**Backend TTL** điều khiển thời hạn local key. **Business hard deadline** xác định mốc cuối cùng value được phép phục vụ. Khi data đã đi qua source→Redis→Caffeine, hard deadline phải đi cùng value hoặc có revalidation/version gate thích hợp.

### 2.3. TTL chỉ là một chiều trong chiến lược freshness

Có thể kết hợp:

- TTL ngắn + authoritative read.
- TTL vừa phải + event invalidation.
- TTL dài + content-addressed immutable key.
- Soft TTL + background refresh + hard deadline.
- TTL tối đa + sourceVersion/generation watermark.
- Không cache đối với một số security-critical reads.

Không có chiến lược nào phù hợp với mọi domain.

## 3. Định nghĩa yêu cầu độ mới bằng ví dụ nghiệp vụ

Trước khi chọn thời gian, nhóm phát triển phải hỏi:

> “Nếu nguồn thay đổi ngay sau khi value được cache, ứng dụng được phép trả giá trị cũ tối đa bao lâu, dưới những điều kiện nào và cho ai?”

Các câu trả lời có thể rất khác:

| Dữ liệu | Câu hỏi freshness chính | Ghi chú |
| --- | --- | --- |
| Category tree | Cho phép tên danh mục cũ bao lâu? | Thường ít thay đổi, có invalidation |
| Product description | Mô tả cũ có gây thiệt hại không? | Có thể dài hơn giá/tồn kho |
| Product price | Giá hiển thị cũ có gây sai giao dịch? | Checkout nên xác nhận giá nguồn |
| Inventory | “Còn hàng” có cần chính xác khi đặt? | Cần authoritative reservation/check |
| Search page | Membership/order/count được stale bao lâu? | Invalidation rộng hơn entity |
| User permission | Sau revoke, còn cho đọc không? | Có thể cần hiệu lực tức thì, TTL đơn thuần không đủ |
| Negative NOT_FOUND | Sau CREATE, còn được báo không tồn tại bao lâu? | TTL ngắn, invalidation khi tạo |
| User recommendations | Kết quả cũ chấp nhận ở mức nào? | Có thể stale nhưng phải đúng principal/scope |
| Immutable asset | Bytes có đổi dưới cùng URL không? | Nếu URL chứa content hash, cache dài được |
| Session state | Session đã hết hạn/revoke có còn hợp lệ? | Không được vượt auth/session deadline |

**Các thời lượng trong bảng sau chỉ là giả định minh họa để luyện tư duy, không phải khuyến nghị áp dụng trực tiếp:**

| Nhóm dữ liệu (giả định) | TTL khởi điểm để thử nghiệm | Điều kiện bổ sung |
| --- | --- | --- |
| Category labels ít đổi | 30 phút–6 giờ | Invalidate khi admin sửa |
| Product descriptions | 5–30 phút | Content version hoặc event |
| Displayed price | 5–30 giây | Đúng SLA; xác nhận lại ở checkout |
| Inventory hint | 1–5 giây hoặc bypass | Reservation dùng nguồn thật |
| Search result page | 15–60 giây | Query generation và membership invalidation |
| Negative NOT_FOUND | 3–15 giây | Invalidate sau CREATE/RESTORE |
| Permission/ALLOW | **Không chọn TTL làm bảo đảm revoke** | Authoritative check/epoch/read barrier |
| Per-user recommendation | 1–10 phút | Principal/visibility scope, personalization epoch |
| Asset có content hash | Ngày–tháng theo HTTP policy | URL bất biến, có versioning |
| Session token validity | Không vượt session/auth expiry | Revoke/rotation phải được enforce |

Không chọn TTL theo bảng trước khi có **SLA, write rate, read reuse, capacity, security và lỗi thực tế**.

## 4. Bốn câu hỏi gốc để chia nhóm TTL

Với mỗi cache name, xác định:

1. **S:** Value cũ được chấp nhận bao lâu? (*staleness budget*).
2. **V:** Nguồn thay đổi thường xuyên, đột biến, hay theo lịch?
3. **R:** Bao lâu key có khả năng được đọc lại? (*reuse distribution*).
4. **C:** Mỗi MISS và mỗi cached value tốn bao nhiêu latency, CPU, I/O, memory và network?

Thêm hai ràng buộc không thể bỏ qua:

5. **A:** Ai được phép xem? Có revoke/tenant/per-user scope không?
6. **I:** Có invalidation/versioning tin cậy sau nguồn thay đổi không?

### 4.1. Chỉ đo update frequency chưa đủ

Dữ liệu có trung bình một lần cập nhật/ngày nhưng update mang ý nghĩa thu hồi quyền **không thể chịu stale 24 giờ**. Ngược lại một bảng telemetry thay đổi mỗi giây nhưng dashboard chỉ cần thống kê mỗi 5 phút có thể cache kết quả tổng hợp dài hơn.

### 4.2. Chỉ đo read QPS chưa đủ

Cache một key đọc 100.000 lần/phút và một key đọc 1 lần/tháng có thể cùng chứa dữ liệu giá, nhưng hiệu quả memory/reuse khác nhau. Đặt TTL dài cho cold key ít reuse không đem lại nhiều HIT, thậm chí gây eviction hot key.

### 4.3. Phân loại theo cache name, không theo Redis instance

Một Redis cluster phục vụ product, cart, search và session không có nghĩa tất cả keys cùng freshness contract. Default TTL có thể là **safety net**, còn policy cụ thể cần được định nghĩa theo cache family.

## 5. Lỗi chọn TTL theo một con số toàn cục

Anti-pattern trong code:

```java
public static final Duration CACHE_TTL =
        Duration.ofMinutes(30);
```

Sau đó mọi cache:

```text
productPrice   -> CACHE_TTL
categoryTree   -> CACHE_TTL
inventoryHint  -> CACHE_TTL
negativeById   -> CACHE_TTL
userPermission -> CACHE_TTL
```

Có bốn hệ quả:

- **Không thể thể hiện khác biệt SLA** nếu không thêm exception logic ngầm.
- **Difficult tuning:** giảm TTL để sửa price stale khiến category load tăng.
- **Khó quan sát:** hit rate tổng che mất price stale và category misses.
- **Khó migrate:** các nhóm cache có rủi ro khác nhau nhưng được deploy/thay đổi cùng lúc.

### 5.1. Một default TTL có hoàn toàn sai không?

Không. **Default TTL có thể làm giới hạn phòng thủ cho những cache chưa khai báo policy**, nhưng không được coi là hợp đồng freshness cho mọi loại dữ liệu. Một thiết kế tốt có thể:

- Từ chối cache name chưa đăng ký policy.
- Cho default TTL ngắn trong môi trường thử nghiệm.
- Khai báo policy per cache family.
- Bắt buộc policy review khi thêm cache mới.
- Cấm cache dữ liệu nhạy nếu thiếu policy.

### 5.2. Đừng biến thành anti-pattern đối nghịch: TTL riêng cho từng user không kiểm soát

Nếu mọi request có một số TTL ngẫu hứng, hệ thống sẽ khó đo, khó kiểm thử và gây cardinality/capacity issues. Thường nên **group theo data class**, chỉ sử dụng per-entry TTL khi có deadline xác thực từ nguồn hoặc business contract rõ.

## 6. Cách tư duy: TTL theo “độ mới chấp nhận được”

Giả sử nghiệp vụ định nghĩa:

```text
Price on product page:
  allowed stale <= 20 seconds

Stock display hint:
  allowed stale <= 3 seconds

Category tree:
  allowed stale <= 2 hours

Authorization:
  revoked permission must not grant access
  after revoke is effective
```

**Điều đầu tiên:** chọn hard deadline hoặc cơ chế invalidation có thể thực thi các giới hạn này. Đặt Redis TTL=20s chưa đủ nếu Caffeine L1 có 5 phút, CDN public có `s-maxage=60`, hoặc race stale loader hồi sinh entry.

### 6.1. Hard TTL và soft TTL

- **Soft TTL:** mốc value cần refresh; có thể phục vụ stale trong một khoảng cho phép.
- **Hard TTL:** sau mốc này không được phục vụ value.
- **Stale-while-revalidate:** có thể phục vụ value quá soft TTL nhưng **chưa vượt hard TTL** nếu domain cho phép; refresh nền bounded.
- **Idle TTL:** hết hạn sau một khoảng không truy cập, thường tối ưu capacity chứ **không giới hạn tuổi từ nguồn**.

### 6.2. Ví dụ timeline

```text
Snapshot v41 created: T0
Soft TTL: 20 seconds
Hard TTL: 60 seconds

T0..T+20:  fresh, HIT
T+21:      may serve stale while refresh starts
T+50:      still permitted stale if policy allows
T+60:      hard deadline, reject even if refresh failed
T+70:      must load fresh/return controlled error
```

**Quan trọng:** với giá, tồn kho hoặc permission, domain có thể yêu cầu **không stale-while-revalidate**. Không áp công thức soft/hard cho mọi data class.

## 7. expireAfterWrite, expireAfterAccess và refreshAfterWrite

### 7.1. expireAfterWrite

Thời gian tính từ lần ghi/replacement thích hợp. Phù hợp khi cần một tuổi tương đối sau khi cache được tạo, **nhưng phải giới hạn thêm hard source deadline khi value đến từ L2 đã cũ**.

```java
Cache<String, ProductView> cache = Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofMinutes(5))
        .maximumSize(10_000)
        .build();
```

### 7.2. expireAfterAccess

Mốc expiration được dời theo những truy cập mà provider tính. Tốt khi mục tiêu chính là loại **cold entries** nhưng không tự là hard freshness.

```java
Cache<String, CategoryView> cache = Caffeine.newBuilder()
        .expireAfterAccess(Duration.ofMinutes(30))
        .maximumSize(10_000)
        .build();
```

Nếu hot category luôn được đọc thì có thể sống rất lâu. Nếu category update cần hiển thị trong 5 phút, phải có explicit invalidation/version check hoặc giới hạn tuổi nguồn.

### 7.3. refreshAfterWrite

Trên LoadingCache, entry có thể đủ điều kiện refresh sau thời gian cấu hình; refresh thường được kích hoạt khi entry được truy cập, không tự có nghĩa scheduler refresh mọi key đúng mốc. Có thể vẫn phục vụ value cũ trong lúc refresh.

```java
LoadingCache<String, ProductView> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .refreshAfterWrite(Duration.ofSeconds(20))
                .expireAfterWrite(Duration.ofSeconds(60))
                .build(key -> source.loadProduct(key));
```

`source` là dependency ứng dụng. Phải test source loader error, concurrent refresh và **stale served vs hard source deadline**. Caffeine expireAfterWrite ở đây giới hạn thời gian kể từ lần ghi vào cache, chưa tự đảm bảo authoritative `validUntil` nếu source snapshot cũ.

### 7.4. Expiration không phải immediate cleanup

Caffeine có thể cleanup expired entries theo read/write/maintenance; Redis có lazy/active expiration. `RemovalCause.EXPIRED`/Redis `expired_keys` phản ánh lúc provider nhận/xóa entry, không chứng minh deadline bị bỏ qua khi không có callback đúng giây.

## 8. TTL cố định, TTL trên từng entry và TTL tuyệt đối

Một entry sản phẩm có source deadline, một promotion có endAt, một session có expiresAt. Chúng không cần chung TTL số giây:

```text
Source.validUntil = 12:05:00
Now                = 12:04:45
configured max TTL = 60 seconds

remaining TTL = 15 seconds
effective TTL = min(60, 15) = 15 seconds
```

Công thức:

\[
T_{\mathrm{effective}}
=\max\bigl(0,\min(T_{\mathrm{policy}},D_{\mathrm{source}}-t_{\mathrm{now}})\bigr)
\]

Khi entry hard-expired, **không cache** hoặc reject nó; không dùng `Math.max(1,...)` để kéo dài một value không còn được phép phục vụ.

### 8.1. Ví dụ value envelope

```json
{
  "schemaVersion": 3,
  "tenantId": "t1",
  "sourceVersion": 42,
  "generatedAtEpochMillis": 1796439600000,
  "validUntilEpochMillis": 1796439660000,
  "payload": {
    "sku": "SKU123",
    "displayPriceMinor": 1250000,
    "currency": "VND"
  }
}
```

`generatedAt`/`validUntil` ví dụ phải do nguồn hoặc policy có thể tin cậy xác định; client-supplied timestamps không tự là authority.

### 8.2. Vấn đề clock skew

Nếu các pods lệch đồng hồ và tự tính remaining deadline, một pod có thể gia hạn quá mức. Cần monitor NTP/clock skew, chọn authoritative timestamps, có safety margin và cân nhắc timestamp precision/Redis server expiration semantics. Không dùng clock local như thay thế sourceVersion.

## 9. Tách TTL theo “dữ liệu gốc” và “dữ liệu dẫn xuất”

Một product detail và một danh sách tìm kiếm có vòng đời khác:

```text
productById:
  key=(tenant,SKU)
  value=ProductCard snapshot

catalogSearchPage:
  key=(tenant,visibility,filters,sort,page,currency,queryRevision)
  value=(IDs,totalCount,facets,order)
```

Nếu giá SKU123 tăng từ 900.000 lên 1.200.000, danh sách filter `price<=1000000` phải **loại SKU123** theo SLA. Chỉ cập nhật ProductCard không làm page IDs/count thay đổi.

### 9.1. TTL phù hợp và invalidation graph

- Identity snapshot có TTL theo freshness của fields nó chứa.
- Search page có TTL theo membership/ranking/count SLA, thường khác detail.
- Update event có thể invalidate nhiều page keys; nếu không thể xác định tất cả, có thể dùng query generation, versioned namespace hoặc TTL ngắn theo SLA.
- Tách một cache chứa **giá, mô tả và tồn kho** thành read models khác nhau nếu tuổi dữ liệu khác lớn và truy cập cho phép.

### 9.2. Không dùng TTL để che lỗi key

Nếu key bỏ tenant, currency hoặc visibility, TTL=1 giây vẫn có thể rò thông tin trong một giây. **Tính đúng của cache key và authorization là điều kiện tiên quyết**; TTL không sửa key collision.

## 10. Positive cache, negative cache và lỗi nguồn

Khi source trả:

```text
FOUND
NOT_FOUND
FORBIDDEN
TIMEOUT
OVERLOADED
```

không nên đồng nhất mọi kết quả thành một TTL.

| Outcome | Cache behavior |
| --- | --- |
| FOUND | Theo data class/validUntil |
| NOT_FOUND chắc chắn từ nguồn | Có thể cache marker âm với TTL ngắn và scope đúng |
| EMPTY_QUERY_RESULT | Cache theo query class nếu authoritative |
| FORBIDDEN | Authorization mỗi request; không thành shared NOT_FOUND tùy tiện |
| TIMEOUT | Error; không cache thành null/empty |
| OVERLOADED | Error/backpressure; không cache thành NOT_FOUND |
| Redis ERROR | Cache backend lỗi, không phải Redis MISS |

### 10.1. Tại sao negative TTL thường cần ngắn?

Một ID không tồn tại tại T0 có thể được CREATE ở T+3s. Nếu marker `NOT_FOUND` tồn tại 30 phút, resource mới bị che. Có thể dùng TTL rất ngắn + invalidate on CREATE/RESTORE; lựa chọn cụ thể phụ thuộc SLA và nguồn.

### 10.2. Security scope

A không có quyền xem product 123 không chứng minh product không tồn tại. Shared negative cache thiếu tenant/principal/visibility có thể che dữ liệu B hoặc lộ thông tin qua timing. Không ghi raw identifiers/PII trong metric labels.

### 10.3. Đừng cache lỗi bằng @Cacheable

Nếu catch source timeout rồi trả `List.of()`, `@Cacheable` có thể lưu một kết quả “empty” giả. Test failure path phải assert không có cache write, error metrics đúng, và source fallback có concurrency budget.

## 11. Quyền truy cập và session: TTL không được làm cơ chế ủy quyền duy nhất

Một permission ALLOW được cache 30 phút:

```text
T0 user A có quyền READ document D
T1 cache ALLOW
T2 admin revoke A
T3 A đọc tiếp, cached ALLOW vẫn còn
```

Nếu security contract yêu cầu revoke ngay khi có hiệu lực, **không có TTL dương cố định nào tự bảo đảm điều đó**.

Cần:

- Authorization ở ranh giới luôn chạy, kể cả khi data cache HIT.
- Authoritative revocation check hoặc protocol policyEpoch/generation/read barrier theo SLA.
- Không để control state quan trọng bị eviction làm epoch “lùi” về cũ.
- Không dùng `@Cacheable` bao quanh body chứa authorization bắt buộc.
- Không phục vụ stale ALLOW vô hạn khi permission authority lỗi.

### 11.1. Session validity không phải cache TTL

Key Redis session sống 1 giờ không có nghĩa access token đã revoke vẫn hợp lệ 1 giờ. Effective validity thường bị giới hạn bởi session/token expiration, logout, revoke và server-side policy. Test cả trường hợp token expired trước Redis key TTL.

### 11.2. Kể cả TTL cực ngắn vẫn có risk

Trong một mili giây sau revoke, dữ liệu cũ có thể bị trả nếu không có authority gate. Khi contract là **strict revocation**, lựa chọn phù hợp thường là không cache quyết định ALLOW đơn giản hoặc dùng protocol bảo đảm consistency, không chỉ rút TTL từ 30 phút xuống 1 giây.

## 12. Mutable dữ liệu giá và tồn kho: phân tách hiển thị và giao dịch

### 12.1. Product price

Website có thể hiển thị giá cache theo TTL ngắn và invalidation event. Nhưng khi checkout, đơn hàng cần xác nhận giá/quyền khuyến mại từ nguồn có authority (hoặc transactional pricing service) trước khi cam kết số tiền.

```text
Catalog page:
  cache displayed price with bounded staleness

Checkout:
  revalidate price and promotion eligibility
  under transactional/business consistency rules
```

Một stale displayed price có thể gây UX tệ; stale committed charge có thể gây thiệt hại. Hai endpoints không nhất thiết dùng cùng cache strategy.

### 12.2. Inventory hint

Nhãn “còn hàng” có thể được cache rất ngắn, nhưng **reservation/stock deduction** phải kiểm tra nguồn và áp dụng concurrency control để chống oversell. TTL=1s vẫn có thể sai trong các flash sales.

### 12.3. Promotion end time

Với chương trình khuyến mại kết thúc T_end, hard deadline của giá khuyến mại không được vượt T_end. Khi copy từ Redis sang Caffeine, remaining TTL phải dựa vào T_end, không cấp TTL mới 30 phút.

### 12.4. Category metadata

Tên/biểu tượng category có thể có TTL dài hơn vì thay đổi ít, nhưng có event admin update và default invalidation path. Tuy nhiên một category bị xóa vì lý do pháp lý/compliance có thể cần purge sớm hơn TTL; **đừng suy mọi metadata đều không nhạy**.

## 13. Mô hình chọn TTL theo SLA, reuse, source cost và invalidation

Một worksheet ngắn:

| Câu hỏi | Thu thập gì? |
| --- | --- |
| Điều gì làm value cũ trở nên sai? | Source update, revoke, expiry của promotion |
| Maximum permitted stale? | Hard SLA, hoặc “không stale” |
| Read pattern? | QPS theo key, hot/cold, re-read interval |
| Update pattern? | Change frequency, burstiness, event lag |
| Load cost? | DB queries/CPU/I/O/API fees/p95 |
| Cache value cost? | Bytes, heap, Redis memory/network |
| Invalidation reliability? | Durable outbox, pub/sub, partial failures |
| Fan-out? | Một update invalidate bao nhiêu keys/pages |
| Failure policy? | Redis/source outage; stale fallback được phép không? |
| Security? | Tenant/ACL/per-user scope, revoke/retention |
| Operational maturity? | Metrics, canary, rollback, runbooks |

### 13.1. Quyết định theo thứ tự

1. **Đặt correctness và authorization trước**: nếu không cache an toàn, bypass/đọc nguồn.
2. Xác định **hard freshness** và source deadlines.
3. Phân nhóm data class, key identity và invalidation protocol.
4. Ước lượng reuse/cost/capacity để chọn TTL khởi điểm **không vượt budget**.
5. Test fake time/real Redis/Caffeine và concurrency.
6. Đo p95/p99, actual source loads, stale, memory/GC và điều chỉnh từ dữ liệu.
7. Ghi rõ owner/policy để thay đổi TTL không ảnh hưởng nhầm cache khác.

Một TTL tốt **không phải số lớn nhất vẫn tạo HIT**, mà là thời hạn dài vừa đủ đem lợi ích và ngắn/được kiểm soát để không vi phạm hợp đồng dữ liệu.

## 14. TTL policy registry: thay một hằng số toàn cục bằng hợp đồng rõ ràng

Thay vì `CACHE_TTL=30m` cho mọi cache, tạo cấu hình theo nhóm:

```text
CachePolicy:
  cacheName
  sourceOfTruth
  maxAge
  hardDeadlineSource
  allowStaleWhileRefresh
  invalidationEvent
  originLoadBudget
  securityScope
  policyOwner
```

Ví dụ thời hạn **minh họa**:

```yaml
cachePolicies:
  categoryTree:
    maxAge: PT1H
    invalidation: CategoryChanged
  displayedPrices:
    maxAge: PT15S
    invalidation: PriceChanged
  inventoryHints:
    maxAge: PT3S
    invalidation: InventoryChanged
  productNotFound:
    maxAge: PT5S
    invalidation: ProductCreated
  catalogSearchPage:
    maxAge: PT30S
    invalidation: SearchGenerationChanged
```

Các con số này chỉ để thử nghiệm, không phải khuyến nghị production. Dù Redis TTL lớn, hard source deadline/permission policy vẫn là ràng buộc cuối.

### 14.1. Immutable policy model

```java
import java.time.Duration;

public enum CacheKind {
    CATEGORY, PRODUCT_PRICE, INVENTORY_HINT,
    SEARCH_PAGE, PRODUCT_NOT_FOUND
}

public record CachePolicy(
        CacheKind kind,
        Duration maxAge,
        boolean allowStale,
        String invalidationEvent) {

    public CachePolicy {
        if (maxAge == null
                || maxAge.isZero()
                || maxAge.isNegative()) {
            throw new IllegalArgumentException("invalid TTL");
        }
    }
}
```

```java
import java.time.Duration;
import java.util.Map;

public final class CachePolicies {
    private final Map<CacheKind, CachePolicy> policies =
            Map.of(
                CacheKind.CATEGORY,
                new CachePolicy(CacheKind.CATEGORY,
                        Duration.ofHours(1),
                        true, "CategoryChanged"),

                CacheKind.PRODUCT_PRICE,
                new CachePolicy(CacheKind.PRODUCT_PRICE,
                        Duration.ofSeconds(15),
                        false, "PriceChanged"),

                CacheKind.INVENTORY_HINT,
                new CachePolicy(CacheKind.INVENTORY_HINT,
                        Duration.ofSeconds(3),
                        false, "InventoryChanged"),

                CacheKind.PRODUCT_NOT_FOUND,
                new CachePolicy(CacheKind.PRODUCT_NOT_FOUND,
                        Duration.ofSeconds(5),
                        false, "ProductCreated"),

                CacheKind.SEARCH_PAGE,
                new CachePolicy(CacheKind.SEARCH_PAGE,
                        Duration.ofSeconds(30),
                        false, "SearchGenerationChanged")
            );

    public CachePolicy require(CacheKind kind) {
        CachePolicy result = policies.get(kind);
        if (result == null) {
            throw new IllegalArgumentException(
                    "Missing cache TTL policy: " + kind);
        }
        return result;
    }
}
```

Điểm quan trọng là **cache chưa đăng ký policy bị từ chối**, thay vì lặng lẽ hưởng TTL 30 phút. Đừng dùng policy registry để che thiếu verified tenant, visibility hoặc query parameters trong key.

### 14.2. Thay TTL runtime không tự sửa entries đang tồn tại

Đổi cấu hình `maxAge` từ 1 giờ xuống 30 giây chỉ áp dụng cho các entries được ghi theo chính sách mới, trừ khi ứng dụng chủ động rewrite/evict hoặc dùng hard deadline/version check. Khi thay đổi về bảo mật/độ mới, migration cần có bước xử lý cache legacy và các pods chưa cập nhật.

## 15. Caffeine: TTL riêng theo cache name

Một `CaffeineCacheManager` với một builder chung có thể vô tình áp cùng expiry cho mọi cache name. Ví dụ anti-pattern:

```java
CaffeineCacheManager manager =
        new CaffeineCacheManager(
                "categoryTree", "displayedPrices");
manager.setCaffeine(Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofMinutes(30)));
```

Ở đây category và giá nhận cùng policy mặc dù requirements khác nhau.

### 15.1. Đăng ký các Caffeine caches riêng

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LocalCachesConfig {
    @Bean
    CacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager();

        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(2_000)
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats());

        manager.registerCustomCache("categoryTree",
                Caffeine.newBuilder()
                        .maximumSize(2_000)
                        .expireAfterWrite(Duration.ofHours(1))
                        .recordStats()
                        .build());

        manager.registerCustomCache("displayedPrices",
                Caffeine.newBuilder()
                        .maximumSize(20_000)
                        .expireAfterWrite(Duration.ofSeconds(15))
                        .recordStats()
                        .build());

        manager.registerCustomCache("inventoryHints",
                Caffeine.newBuilder()
                        .maximumSize(20_000)
                        .expireAfterWrite(Duration.ofSeconds(3))
                        .recordStats()
                        .build());

        return manager;
    }
}
```

Đây là cấu hình Spring Cache + Caffeine minh họa. Cần bật `@EnableCaching` theo ứng dụng, có dependency Caffeine, và kiểm tra chỉ CacheManager mong muốn được chọn khi có nhiều managers. `registerCustomCache` cho phép chính sách riêng; default builder chỉ dùng cho cache khác nếu manager tạo chúng. Kích thước tính riêng từng cache nhưng tổng heap/GC trên pod vẫn phải được đo.

### 15.2. Chú ý data class và DTO

Nếu một `ProductEverythingDTO` chứa giá, tồn kho và mô tả, cache nó 1 giờ theo policy mô tả sẽ làm giá/tồn kho stale. Có thể tách **ProductDescriptionView**, **DisplayedPrice** và **InventoryHint** thành các read models với key/TTL/invalidation phù hợp. Không tự tách nếu nghiệp vụ đòi snapshot nhất quán giữa các fields; khi ấy hãy dùng source snapshot có version và deadline nghiêm ngặt nhất.

## 16. Caffeine Expiry: per-entry hard deadline

Khi một promotion kết thúc vào một thời điểm tuyệt đối, TTL cố định sau mỗi PUT có thể sai. Caffeine hỗ trợ `Expiry<K,V>`:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Clock;
import java.util.concurrent.TimeUnit;

public record TimedValue<T>(
        T payload,
        long sourceVersion,
        long validUntilEpochMillis) {}

public final class DeadlineCache {
    public static <K, V> Cache<K, TimedValue<V>> create(
            Clock clock, long maxEntries) {

        Expiry<K, TimedValue<V>> expiry = new Expiry<>() {
            @Override
            public long expireAfterCreate(
                    K key, TimedValue<V> value, long currentTime) {
                return remainingNanos(
                        clock, value.validUntilEpochMillis());
            }

            @Override
            public long expireAfterUpdate(
                    K key, TimedValue<V> value,
                    long currentTime, long currentDuration) {
                return remainingNanos(
                        clock, value.validUntilEpochMillis());
            }

            @Override
            public long expireAfterRead(
                    K key, TimedValue<V> value,
                    long currentTime, long currentDuration) {
                // Không gia hạn TTL khi đọc.
                return currentDuration;
            }
        };

        return Caffeine.newBuilder()
                .maximumSize(maxEntries)
                .expireAfter(expiry)
                .recordStats()
                .build();
    }

    private static long remainingNanos(
            Clock clock, long deadlineMillis) {
        long diff = deadlineMillis - clock.millis();
        return diff <= 0
                ? 0
                : TimeUnit.MILLISECONDS.toNanos(diff);
    }
}
```

Điều kiện cho ví dụ: deadlines có range hợp lý, không tràn số; `Clock` phải đủ tin cậy. Trong Caffeine, `currentTime` của callback liên quan **ticker nanosecond** của provider, không phải epoch millis. Mẫu trên dùng `Clock` riêng để so deadline epoch nên test phải điều khiển cả clocks/ticker tương ứng. Callback không nên thực hiện network I/O.

### 16.1. Test không được gia hạn hard deadline

```text
T0: value validUntil = T+60s
T+50: GET HIT
T+55: GET HIT
T+61: GET không được trả value cũ
```

Test bằng controllable `Clock`/`Ticker` và có assertion cả result lẫn source load count. Đừng ngủ 61 giây trong CI. Cũng đừng quên revoke permission có thể làm value không còn hợp lệ **trước** hard deadline.

## 17. Redis: TTL trên từng key, không phải chỉ một global default

```redis
SET category:t1:keyboard "{\"label\":\"Bàn phím\"}" EX 3600
SET price:t1:SKU123 "{\"priceMinor\":1250000}" EX 15
SET negative:t1:SKU404 "NOT_FOUND" EX 5
TTL category:t1:keyboard
PTTL price:t1:SKU123
```

Theo Redis semantics phổ biến:

```text
TTL = -2  : key không tồn tại
TTL = -1  : key tồn tại nhưng KHÔNG có expiration
TTL >= 0  : remaining seconds
PTTL      : remaining milliseconds, cùng giá trị sentinel
```

### 17.1. SET không có expiry có thể xóa TTL cũ

```redis
SET price:t1:SKU123 "v41" EX 15
SET price:t1:SKU123 "v42"
TTL price:t1:SKU123
```

Lệnh `SET` thứ hai không kèm expiration có thể làm key **không còn TTL**. Redis cung cấp tùy chọn `KEEPTTL` cho use case thích hợp, nhưng cần test có chủ đích; giữ TTL cũ không luôn đúng nếu new source snapshot có deadline mới.

### 17.2. Không tăng TTL để cứu expired value

Khi `effectiveTtl <= 0`: **không SET và không phục vụ value hard-expired**. Các lệnh/phiên bản Redis có semantics khác nhau với TTL 0 hoặc âm; adapter nên validate rõ, không dựa vào điều kiện lỗi ngầm.

### 17.3. Expired count không bằng số MISS

Redis có lazy/active expiration; `expired_keys` tăng khi key bị Redis thực sự xóa, có thể trễ hơn deadline. Một key bị expire một lần nhưng 1.000 subsequent GET có thể tạo 1.000 MISS. Đếm application-level valid HIT và source LOAD riêng.

## 18. Spring Data Redis: cấu hình theo cache name

`@Cacheable` là abstraction, không có thuộc tính portable chuẩn kiểu `@Cacheable(ttl="15s")`. TTL thuộc cache backend/manager hoặc adapter riêng.

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class RedisCachesConfig {
    @Bean
    RedisCacheManager redisCacheManager(
            RedisConnectionFactory factory) {

        RedisCacheConfiguration fallback =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofMinutes(5))
                        .disableCachingNullValues();

        Map<String, RedisCacheConfiguration> policies = Map.of(
                "categoryTree",
                fallback.entryTtl(Duration.ofHours(1)),
                "displayedPrices",
                fallback.entryTtl(Duration.ofSeconds(15)),
                "productNotFound",
                fallback.entryTtl(Duration.ofSeconds(5))
        );

        return RedisCacheManager.builder(factory)
                .cacheDefaults(fallback)
                .withInitialCacheConfigurations(policies)
                .build();
    }
}
```

Đây là API/config minh họa phổ biến; xác minh version Spring Data Redis của dự án. `disableCachingNullValues()` chỉ ngăn caching null, **không tự triển khai negative cache marker**.

### 18.1. Kiểm chứng thực tế

- Cấu hình per-cache TTL có được manager đã chọn áp dụng không?
- Cache names/prefix và serializer có tách đúng?
- Khi Spring context có nhiều CacheManagers, `@Cacheable` chọn cái nào?
- Key mới có TTL còn key cũ có thể vẫn giữ TTL cũ?
- Có per-entry TTL/absolute deadline ngoài manager config không?
- Trên cache không được phép (permission decisions), unknown cache name có nên bị reject thay vì fallback không?

Đặc biệt, đổi `entryTtl` xuống 5 giây **không tự rút TTL của entries đã lưu theo TTL cũ**. Cần invalidation/versioned namespace hoặc migration theo freshness contract.

## 19. Redis adapter: giới hạn TTL bằng source deadline

```java
import java.time.Clock;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public record PriceSnapshot(
        String tenantId,
        String sku,
        long priceMinor,
        long sourceVersion,
        long validUntilEpochMillis) {}

public interface PriceCodec {
    String serialize(PriceSnapshot value);
    PriceSnapshot deserialize(String raw);
}

public final class PriceRedisCache {
    private final StringRedisTemplate redis;
    private final PriceCodec codec;
    private final Clock clock;

    public PriceRedisCache(
            StringRedisTemplate redis,
            PriceCodec codec,
            Clock clock) {
        this.redis = redis;
        this.codec = codec;
        this.clock = clock;
    }

    public void put(
            String verifiedTenant, String sku,
            PriceSnapshot value, Duration maxAge) {

        if (!verifiedTenant.equals(value.tenantId())
                || !sku.equals(value.sku())) {
            throw new IllegalArgumentException("scope");
        }

        long remainingMillis =
                value.validUntilEpochMillis() - clock.millis();
        long ttlMillis =
                Math.min(maxAge.toMillis(), remainingMillis);

        if (ttlMillis <= 0) {
            return; // Hard-expired snapshot, không PUT.
        }

        String key =
                "shop:price:v3:" + verifiedTenant + ":" + sku;

        redis.opsForValue().set(
                key, codec.serialize(value),
                Duration.ofMillis(ttlMillis));
    }
}
```

Lưu ý: đây là **chỉ một bước PUT**. Cần validate tenant/SKU alphabet để tránh delimiter collision; verified tenant do authority trả về. Code còn cần atomic compare-and-publish/sourceVersion gate nếu có concurrent loaders và có typed MISS/ERROR handling. Redis SET unconditional **không chống stale writer ghi lùi**. Không dùng raw user input làm verifiedTenant.

### 19.1. GET phải kiểm tra lại envelope

Một GET trả bytes không tự là valid HIT. Phải validate schemaVersion, tenant/visibility, sourceVersion watermark, hard validUntil và authorization ngoài cache reader. Decoder error khác MISS, timeout Redis khác NOT_FOUND.

## 20. Caffeine L1 và Redis L2: hai TTL không được cộng dồn

```text
Source v41 generated: 12:00:00
Business validUntil:  12:01:00
L2 GET:               12:00:55
L1 fixed TTL:         60 seconds
```

Nếu put vào L1 lúc 12:00:55 rồi sống 60s, entry có thể được phục vụ đến 12:01:55, vượt **hard source deadline 55 giây**.

Tính:

```text
remainingSource = validUntil - now
l1EffectiveTtl  = min(l1Policy, remainingSource)
if l1EffectiveTtl <= 0:
  reject and reload/return controlled error
```

Có trường hợp Redis TTL ngắn vì capacity control, không phải freshness, nên không có công thức bắt buộc L1 luôn phải ngắn hơn Redis PTTL. Nhưng L1 phải **không bao giờ vượt hard business deadline** và vẫn tuân thủ invalidation/revoke protocol.

### 20.1. CompositeCacheManager không tự tạo L1→L2

Spring `CompositeCacheManager` chọn CacheManager có cache name phù hợp, không tự triển khai per-key L1 MISS→Redis L2 HIT→DB. Muốn multi-tier cần adapter cụ thể, kiểm thử thứ tự lookup, cache writes, source LOAD và remaining TTL.

### 20.2. Redis DEL không tự invalidated L1

Writer DEL ở Redis không làm Caffeine Pod B tự MISS. Cần event propagation, version/generation check, hoặc TTL có stale bound được phép. Quyền bị revoke tức thì cần cơ chế mạnh hơn TTL.

## 21. TTL jitter: giảm hết hạn đồng loạt

Khi 50.000 entries được warm cùng lúc và đều TTL=60s, có thể expire quanh cùng một mốc, tạo hàng loạt MISS. **Jitter** phân tán deadlines để giảm sync expiry.

Ví dụ chọn TTL ngẫu nhiên từ 80% đến 100% của base:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class TtlJitter {
    public static Duration shorten(Duration base) {
        if (base == null || base.isZero() || base.isNegative()) {
            throw new IllegalArgumentException("TTL");
        }

        long percent =
                ThreadLocalRandom.current().nextLong(80, 101);
        long millis = base.toMillis();
        long adjusted = millis * percent / 100;
        return Duration.ofMillis(Math.max(1, adjusted));
    }
}
```

Ví dụ chỉ an toàn với TTL millisecond trong numeric range hợp lý; production phải tránh overflow và xét TTL sub-millisecond. **Jitter chỉ nên rút ngắn effective TTL**, không nới hard deadline hoặc thay authorization.

### 21.1. Jitter không tự chống mọi stampede

Một hot key bị 5.000 callers MISS vẫn có thể gây nguồn tải lớn. 100.000 distinct keys tạo cold-start không được giải quyết bởi per-key coalescing. Kết hợp:

- Single-flight khi cùng logical key.
- Origin bulkhead/rate limiter.
- Bounded queue, timeout và retry budget.
- Selective prewarm các hot keys đã kiểm tra quyền.
- Admission policy không cache mọi one-off search.
- Metrics origin LOAD và waiters, không chỉ cache MISS.

## 22. TTL ngắn không đồng nghĩa an toàn khi loader lỗi

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache
    participant DB as Source
    A->>C: GET key
    C-->>A: MISS
    B->>C: GET key
    C-->>B: MISS
    A->>DB: load
    B->>DB: load
    DB-->>A: source result
    DB-->>B: source result
```

Khi TTL ngắn, hot key có thể bị nhiều callers đồng thời load sau expiry. Caffeine `Cache.get(key, loader)` hoặc Spring `@Cacheable(sync=true)` (khi provider hỗ trợ) có thể coalesce trong phạm vi **một JVM/cache instance**; không tự tạo distributed lock giữa pods.

### 22.1. Graceful degradation phải theo domain

- Category labels có thể cho phép stale trong soft→hard window với background refresh bounded.
- Price checkout/inventory reservation phải xác minh nguồn trước khi commit.
- Permission ALLOW không nên được serve stale khi authority không cho phép.
- Loader TIMEOUT không được cache như `NOT_FOUND` hay empty.

### 22.2. Tại sao tăng TTL lên 1 giờ chưa chắc đúng?

Nó có thể giảm miss burst nhưng làm vi phạm freshness, kéo dài stale price, tăng resident memory và cache churn. Cải thiện concurrency/coalescing và origin budget trước; điều chỉnh TTL chỉ trong freshness SLA.

## 23. Eviction vì dung lượng không phải expiration do TTL

Một entry có TTL 1 giờ vẫn có thể bị đẩy khỏi Caffeine hay Redis sau 10 giây nếu vượt capacity. Hai cơ chế khác nhau:

| Sự kiện | Nguyên nhân | Dấu hiệu |
| --- | --- | --- |
| Expiration | Hết deadline/policy | Caffeine `EXPIRED`, Redis `expired_keys` |
| Size eviction | Cache đầy/weight pressure | Caffeine `SIZE`, Redis `evicted_keys` |
| Explicit invalidation | Domain update/revoke | App invalidation metrics |
| Replacement | Value mới ghi cùng key | `REPLACED`/sourceVersion events |
| Cache error | Backend/network/decode fault | ERROR, không phải MISS |

```java
Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(1_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();

long hits = cache.stats().hitCount();
long misses = cache.stats().missCount();
long evictions = cache.stats().evictionCount();
```

`CacheStats.evictionCount()` có thể bao gồm những removals Caffeine phân loại là eviction, không chỉ SIZE. Dùng `RemovalCause`/listener hoặc metrics phân loại khi cần. Callback không nhất thiết đồng bộ đúng thời điểm expiry.

### 23.1. Redis noeviction cũng có thể lỗi

`INFO stats` và `INFO memory` cho biết `expired_keys`, `evicted_keys`, `used_memory`, `maxmemory`. Với `maxmemory-policy=noeviction`, cache PUT có thể bị từ chối do memory mà `evicted_keys` không tăng. Đo **write error** cạnh eviction.

### 23.2. Tăng TTL để “sửa” eviction thường phản tác dụng

Một cache đã gần maxmemory, tăng mọi TTL từ 5 phút lên 1 giờ có thể làm số resident keys tăng, đẩy hot keys khác và cuối cùng làm origin LOAD tăng. Kiểm tra value bytes, high-cardinality query keys, size limits, admission và capacity trước.

## 24. TTL là lưới an toàn; invalidation là tín hiệu thay đổi

Nếu ProductPriceChanged được commit trước khi TTL hết, cần cơ chế đưa cache tới version mới trong SLA:

```mermaid
flowchart LR
    DB[(Source DB)] --> O[Outbox / Change event]
    O --> L2[Redis L2 eviction/version gate]
    O --> L1[Invalidate Caffeine L1 pods]
    L2 --> R[Next read / reload]
    L1 --> R
    DB --> V[Monotonic sourceVersion]
    V --> R
```

TTL giúp giới hạn stale khi event bị mất **trong các trường hợp cho phép stale**; nó không thay business invalidation hoặc authorization.

### 24.1. Các failure windows

- DB commit, process crash trước cache eviction.
- Pub/Sub consumer disconnect và lỡ event.
- Event duplicate/out-of-order.
- Redis DEL thành công nhưng Caffeine Pod B vẫn có entry.
- Invalidate identity cache mà quên query page membership/count.
- Source reader nạp v41 trước commit, publish v41 sau khi v42 đã có.

Cần event protocol idempotent, after-commit delivery, outbox/reconciliation/version gate theo SLA. `@TransactionalEventListener(AFTER_COMMIT)` không tự bền vững qua process crash. Redis Pub/Sub không phải durable event log.

### 24.2. Không gom hai trách nhiệm

`expireAfterWrite(60s)` trả lời “khi nào cache tự coi entry hết tuổi”. `ProductChanged` trả lời “nguồn đã đổi”. Hai tín hiệu liên quan nhưng không đồng nhất; cần test source update ngay sau cache PUT để đánh giá stale window thực tế.

## 25. Stale refill: TTL ngắn cũng không chặn viết đè version mới

```mermaid
sequenceDiagram
    participant A as Old loader A
    participant DB as Source
    participant W as Writer
    participant C as Cache
    A->>DB: Read Product v41
    DB-->>A: v41
    Note over A: A xử lý chậm
    W->>DB: Commit Product v42
    W->>C: Publish/evict v42
    A->>C: Unconditional SET v41 TTL=15s
    Note over C: Cache bị lùi về v41
```

**TTL=15 giây không làm SET v41 đúng.** Với consistency contract cấm version regression, cần:

- Authoritative monotonic `sourceVersion`.
- Compare-and-publish (Redis atomic operation hoặc equivalent).
- Generation key/fencing token cho loader in-flight.
- Durable watermark/tombstone nếu entry v42 có thể bị DEL/evict.
- Đảm bảo source-version check trên READ khi cần.
- Test race bằng latches, không trông may mắn của thread scheduler.

### 25.1. Tombstone không dùng TTL chung với product price

Một tombstone cần chặn loader cũ ghi lại key sau DELETE/REVOKE. Nếu nó hết hạn sớm hơn thời gian tối đa loader cũ còn hoạt động, value cũ có thể hồi sinh. Control-state TTL phải theo **retry/in-flight bound và consistency policy**, hoặc được lưu tại authoritative storage không evict tự do.

### 25.2. Query result generation khác sourceVersion entity

Nếu trang tìm kiếm đã cache IDs và totalCount ở generation r18, Product v42 mới hơn không chứng minh danh sách còn đúng. Cần invalidation/generation cho query membership/order/facets, không chỉ TTL của Product detail.

## 26. HTTP/CDN TTL khác Redis/Caffeine TTL

HTTP có `Cache-Control`, `max-age`, `s-maxage`, `stale-while-revalidate`, `Vary` và CDN key configuration. Copy TTL Redis vào HTTP response là lỗi thiết kế nếu audience hoặc representation khác.

### 26.1. Versioned static asset

```http
GET /assets/app.9f3b.js HTTP/1.1

HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
```

Chỉ phù hợp khi asset URL gắn với content hash và bytes dưới URL ấy thực sự bất biến. Không áp policy đó cho HTML entrypoint hoặc account data.

### 26.2. Category public API

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=120
Vary: Accept-Language
```

Ở đây shared CDN có thể giữ lâu hơn browser; cache key phải còn các query params quan trọng như locale, currency, filters. `Vary` cần phản ánh những request headers làm đổi representation. Tất cả durations chỉ minh họa.

### 26.3. Private response

```http
GET /me/billing HTTP/1.1
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Cache-Control: no-store
```

`no-cache` cho phép lưu nhưng yêu cầu revalidation; `private` cho phép private browser cache; `no-store` yêu cầu không lưu trong HTTP cache. Nếu policy là không được lưu thì dùng `no-store`, không gắn `public` cho private data dù TTL chỉ 1 giây.

### 26.4. Đổi header không purge cache cũ

Nếu CDN đã lưu bản `public,max-age=3600`, deploy origin trả `no-store` không bảo đảm object cũ mất ngay. Cần targeted purge/invalidate theo risk, kiểm thử user A warm cache rồi user B không nhận dữ liệu A.

## 27. Công thức: tối ưu TTL theo reuse và rủi ro stale

Có thể dùng mô hình xác suất đơn giản để **tư duy**, không coi là tính toán production hoàn chỉnh.

Giả sử read arrivals cho một key theo quá trình Poisson với tốc độ \(\lambda\) requests/giây. Xác suất có ít nhất một request trong khoảng \(T\) là:

\[
P(N(T)\ge1)=1-e^{-\lambda T}
\]

Ví dụ \(\lambda=0.1/s\), \(T=10s\):

\[
P(N(10)\ge1)=1-e^{-1}\approx0.632
\]

Đây là xác suất có **ít nhất một lượt tái sử dụng trong 10 giây** theo giả định Poisson, **không phải hit rate chính xác của một cache có expire/reload, eviction và nhiều tầng**.

### 27.1. Nguồn thay đổi cũng có xác suất

Giả sử source changes độc lập theo Poisson với tốc độ \(\mu\). Xác suất ít nhất một lần nguồn đổi trong khoảng \(T\):

\[
P(\text{source change in }T)=1-e^{-\mu T}
\]

Nếu \(\mu=1/60s\), \(T=60s\), xác suất có ít nhất một lần đổi khoảng 63,2%. Nhưng đây **không phải tỷ lệ các request nhận stale**, vì còn phụ thuộc read timing, invalidation, cache refill, query mix và domain semantics.

### 27.2. Không đánh đổi rủi ro security chỉ bằng xác suất trung bình

Ngay cả khi thay đổi quyền hiếm, hậu quả một lần leak có thể rất lớn. Chọn TTL theo **maximum tolerated staleness và severity**, không đơn thuần tối đa hóa expected HIT.

### 27.3. Đo workload thật

Phân tích:

- Distribution of inter-read times per logical key.
- Distinct key/cardinality, hot vs long-tail reuse.
- Source change frequency/lag, update bursts.
- Payload bytes, cache write/network/heap.
- Source load latency/CPU/IO và marginal cost.
- Stale served/rejected, freshness SLO breaches.

Không lấy global hit rate làm đại diện cho tất cả cache families.

## 28. Quan sát: một dashboard không chỉ có HIT rate

Một dashboard vận hành theo **cache class** cần:

| Nhóm | Metrics và ý nghĩa |
| --- | --- |
| Correctness | Valid HIT, STALE_REJECTED, stale served, sourceVersion |
| Read efficiency | HIT/MISS/BYPASS/ERROR theo cache name/tier |
| Source work | Actual source LOAD QPS, success/failure, p95/p99 |
| Expiration | Caffeine EXPIRED, Redis expired_keys, TTL distribution |
| Capacity | Caffeine SIZE, Redis evicted_keys/maxmemory, value bytes |
| Consistency | Invalidation lag, publish rejected older version |
| Security | Permission denied on HIT, tenant/scope rejects |
| Experience | API p50/p95/p99, checkout outcome |
| Migration | Cache policies by version, pod age, old keys |
| Cost | Redis CPU/network/memory, DB CPU/I/O, object count |

### 28.1. Per-tier hit-rate không thể cộng tùy tiện

Nếu L1 HIT=80% trên 10.000 requests, Redis L2 HIT=75% **trên 2.000 L1 MISS**:

\[
H_{\mathrm{overall}}=0.8+(1-0.8)\times0.75=0.95
\]

Kết quả 95% chỉ đúng theo đường đọc tuần tự không có bypass/error/stale rejects; **không** lấy 80+75=155%. TTL ở L1/L2 có thể khác nhưng ràng buộc hard freshness vẫn phải giữ.

### 28.2. MISS không đồng nghĩa source LOAD

Single-flight, batch load, refresh-ahead và retries khiến số actual loads khác lookup misses. Phải ghi `origin_load_started_total` ở loader boundary, không suy số SQL từ Redis `keyspace_misses`.

### 28.3. Ví dụ metrics low cardinality

```text
app_cache_lookup_total{cache="displayedPrices",tier="l1",result="hit"}
app_cache_lookup_total{cache="displayedPrices",tier="l2",result="miss"}
app_cache_validation_total{cache="displayedPrices",reason="hard_expired"}
app_cache_origin_load_total{source="priceService",result="success"}
app_cache_invalidation_total{cache="searchPages",reason="PriceChanged"}
```

Đây là tên metric minh họa. Không đưa SKU, user ID, raw query, email hoặc bearer token vào labels.

## 29. Tuning TTL bằng thực nghiệm có kiểm soát

Một chu trình thay TTL an toàn:

1. Chọn **một cache family** và xác định owner/source/freshness contract.
2. Đo baseline ít nhất đủ chu kỳ traffic/reuse/update.
3. Đặt SLO/guardrails: stale served, API p99, source QPS, memory.
4. Chọn candidate TTL chỉ trong hard budget.
5. Canary theo traffic/tenant cohort đã được phép, không làm key collision.
6. Theo dõi actual source loads, HIT, stale, eviction, p95/p99.
7. So trước/sau ở cùng workload khi có thể; chú ý warm-up và rollout.
8. Rollback nếu freshness/security hoặc origin load vượt guardrail.
9. Cập nhật policy registry/tests/runbook sau khi chấp nhận.

### 29.1. Ví dụ so sánh giả định

| TTL displayed price | Valid HIT | Origin QPS | Stale > SLA | Nhận định |
| --- | ---: | ---: | ---: | --- |
| 5s | 70% | 1.500/s | 0 | Đúng freshness nhưng nguồn nặng |
| 15s | 86% | 700/s | 0 | Có thể cân bằng tốt |
| 60s | 95% | 200/s | 120 requests | Không đạt freshness SLO |

Các số liệu là **hư cấu để minh họa tradeoff**, không phải benchmark. Không chọn TTL=60s chỉ vì HIT cao nếu có stale breaches.

### 29.2. Ảnh hưởng của query cardinality

Nếu một search query được đọc chỉ một lần, tăng TTL từ 30 giây lên 30 phút có thể không tăng HIT nhưng kéo dài retention và chiếm memory. Admission policy/selective caching quan trọng không kém TTL.

### 29.3. Cold deploy có thể làm kết luận sai

Khi vừa tạo namespace v2 hoặc restart nhiều pods, L1 lạnh và L2 có thể lạnh; hit rate giảm không nhất thiết do TTL kém. So theo pod age, namespace version và origin QPS; không tăng TTL vội để chữa cold start.

## 30. Kiểm thử Caffeine với fake time

Không test expiry bằng `Thread.sleep(15_000)` trong nhiều suites. Caffeine hỗ trợ `Ticker`, có thể điều khiển thời gian:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineTtlTest {
    @Test
    void categoryAndPriceHaveDistinctExpirations() {
        AtomicLong nanos = new AtomicLong();

        Cache<String, String> prices =
                Caffeine.newBuilder()
                        .ticker(nanos::get)
                        .expireAfterWrite(Duration.ofSeconds(15))
                        .recordStats()
                        .build();

        Cache<String, String> categories =
                Caffeine.newBuilder()
                        .ticker(nanos::get)
                        .expireAfterWrite(Duration.ofMinutes(60))
                        .recordStats()
                        .build();

        prices.put("SKU123", "price-v41");
        categories.put("keyboard", "category-v1");

        nanos.set(Duration.ofSeconds(16).toNanos());

        assertNull(prices.getIfPresent("SKU123"));
        assertEquals(
                "category-v1", categories.getIfPresent("keyboard"));
    }

    @Test
    void readDoesNotExtendExpireAfterWrite() {
        AtomicLong nanos = new AtomicLong();

        Cache<String, String> prices =
                Caffeine.newBuilder()
                        .ticker(nanos::get)
                        .expireAfterWrite(Duration.ofSeconds(15))
                        .build();

        prices.put("SKU123", "v41");

        nanos.set(Duration.ofSeconds(10).toNanos());
        assertEquals("v41", prices.getIfPresent("SKU123"));

        nanos.set(Duration.ofSeconds(16).toNanos());
        assertNull(prices.getIfPresent("SKU123"));
    }
}
```

### 30.1. Đừng test size eviction như FIFO

Caffeine dùng admission/eviction policy không đơn giản FIFO. Test size limit, removal cause, source load behavior; không assert một key cụ thể luôn bị đẩy chỉ vì insert order. Tách kiểm thử `SIZE` và `EXPIRED`, không gọi mọi removal là “hết TTL”.

### 30.2. Per-entry absolute deadline tests

Ngoài `Ticker`, inject `Clock` cho envelope `validUntil`. Test:

```text
validUntil = T+60s
T+55s: L2 HIT -> L1 only receives remaining <=5s
T+61s: L1 must not return value

T+20s: permission revoke
T+21s: auth must DENY even though L1 entry has not expired
```

Đừng chỉ assert cache key biến mất mà bỏ qua response và sourceVersion/authorization behavior.

## 31. Kiểm thử Redis TTL và Spring integration

### 31.1. Redis test thực với key riêng

Dùng Redis instance cô lập (Testcontainers hoặc CI service) thay vì Map mock:

```text
SET category:key value EX 3600
SET price:key value EX 15
SET negative:key NOT_FOUND EX 5

PTTL category:key >> PTTL price:key
PTTL price:key >> PTTL negative:key
TTL key=-1 khi SET không kèm expiry, nếu theo test protocol
DEL category:key không xóa price:key
Redis timeout -> ERROR, not MISS
```

Không assert TTL luôn chính xác bằng số giây ban đầu vì thời gian lệnh/test đã trôi. Dùng khoảng hợp lý.

### 31.2. Testcontainers fixture

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class RedisTtlFixtureTest {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);

    @Test
    void redisFixtureIsReachable() {
        assertTrue(redis.getMappedPort(6379) > 0);
        // Connect actual Redis client to getHost()/getMappedPort().
        // SET with TTL and assert PTTL for each data class.
    }
}
```

Đây là skeleton; **chưa thực hiện GET/SET**. Suite production phải kết nối actual client, thao tác keys và assert values/TTL/errors; dùng non-production data và image version được pin theo policy.

### 31.3. Spring Cache proxy test

Có thể chạy `@SpringJUnitConfig` / `@SpringBootTest` để xác nhận:

- Bean được Spring quản lý, `@EnableCaching` hoạt động.
- Hai request cùng key tạo source LOAD một lần (HIT).
- Category và price dùng TTL policy khác nhau.
- CacheManager đúng được selected khi có Caffeine và Redis.
- `condition=false` bỏ qua cache.
- `unless=true` ngăn put kết quả phù hợp.
- `@CacheEvict` sau source update chạm đúng key/cache name.
- Auth luôn chạy cả trên `@Cacheable` HIT; không đặt auth trong body cached method.
- Self-invocation trong proxy mode thông thường có thể bypass interceptor, phải test ranh giới bean.

### 31.4. Test TTL migration

Khi giảm TTL từ 30 phút còn 15 giây, test entries v1 đã tồn tại **không âm thầm được coi đúng** nếu chúng chưa được evict/namespace đổi. Với Spring configuration mới, thời hạn của các Redis keys được ghi cũ không tự co lại.

## 32. Ma trận fault injection

| Sự cố | Tín hiệu | Kỳ vọng |
| --- | --- | --- |
| Price TTL quá dài | Stale served tăng | Guardrail STOP |
| Category TTL quá ngắn | Origin LOAD tăng | Reuse tuning/invalidation |
| Redis SET quên expiry | TTL=-1 | Policy test fail |
| L2→L1 reset TTL | Hard deadline vượt | Reject stale |
| Cache toàn bộ DTO giá+tồn kho+mô tả | Mixed freshness | Split views hoặc dùng strictest policy |
| 50.000 keys expire cùng lúc | Origin QPS burst | Jitter/coalescing/bulkhead |
| 1 hot key stampede | Many same-key loads | Single-flight bounded |
| 100.000 unique queries | Low reuse, memory churn | Admission/limit |
| Redis maxmemory pressure | evicted_keys tăng | Capacity/value sizing |
| Redis noeviction full | Cache SET fail | ERROR và bounded fallback |
| DB commit, event mất | Invalidation lag | Outbox/reconcile/hard bound |
| Old loader publish v41 sau v42 | sourceVersion regression | Conditional publish |
| Redis DEL, L1 còn stale | Pod B HIT cũ | Event/epoch/read gate |
| Permission revoked | Cached ALLOW còn | DENY trên HIT |
| Product CREATED sau negative | Old NOT_FOUND | Invalidate/short negative TTL |
| CDN object private đã lưu | Cross-user response | Purge/no-store/security incident |
| Redis GET timeout | ERROR | Không giả MISS |
| Source timeout | LOAD failure | Không cache EMPTY |
| Changing TTL in config | Existing keys untouched | Migration/rewrite/invalidate |

### 32.1. Tái hiện lỗi bằng giả thời gian và race có kiểm soát

- Dùng fake clock/ticker cho local expiry.
- Dùng Redis sandbox cho TTL/SET/DEl semantics.
- Dùng CountDownLatch ép stale loader hoàn tất sau writer.
- Dùng hai Spring contexts/pods giả lập để chứng minh Redis invalidation không tự xóa L1.
- Inject Redis timeout và assert origin concurrency budget.
- Thử HTTP cache qua gateway/CDN hoặc test environment mô phỏng edge.

## 33. Runbook khi TTL policy gây sự cố

### 33.1. Giá hiển thị cũ quá SLA

1. Xác định request class: product page, checkout, mobile/CDN, L1/L2.
2. Kiểm tra sourceVersion, generatedAt, hard validUntil trong value.
3. So TTL thực tế Caffeine/Redis/HTTP, không chỉ config.
4. Kiểm tra source update/invalidation lag và old pods còn stale.
5. Nếu có risk tài chính/security: **bypass/purge affected paths** theo incident policy.
6. Sửa TTL/hard deadline; đảm bảo checkout authoritative.
7. Không tăng nguồn tải quá budget khi purge nhiều keys.
8. Test lại update ngay sau cache PUT và L2→L1 promotion.
9. Theo dõi stale served và API p99 sau fix.

### 33.2. DB quá tải sau khi giảm TTL

1. Xác định cache family gây MISS và traffic concentration.
2. So actual origin LOAD với lookup MISS (single-flight/batch).
3. Xem keys hot, cold, high-cardinality, negative cache, invalidation QPS.
4. Kiểm tra Redis errors/eviction trước khi kết luận do TTL.
5. Giới hạn origin concurrency và retries.
6. Có thể tăng capacity, jitter, prewarm selected hot keys.
7. Chỉ tăng TTL trong allowed stale SLA; không hợp thức hóa stale permission/price.
8. Theo dõi DB pool wait, CPU/IO và p95/p99.

### 33.3. Redis memory tăng sau khi tăng TTL

1. Đọc `INFO memory`, `INFO stats` theo node/shard.
2. Xác định number of keys, payload bytes và tenants/query cardinality.
3. Kiểm tra TTL=-1, unbounded key generation và value size.
4. Xem evicted_keys, expired_keys, write failures.
5. Giảm retention cho cold/low-reuse entries, admission policy.
6. Sizing maxmemory/cluster capacity phù hợp.
7. Tránh `FLUSHDB`/`FLUSHALL` trên shared Redis.
8. Test origin burst khi cleanup/restart.

## 34. Những ngộ nhận và anti-pattern cần nhớ

| Ngộ nhận | Hiểu đúng |
| --- | --- |
| “Một TTL giúp hệ thống dễ quản lý” | Dễ config nhưng che khác biệt SLA |
| “TTL dài chắc chắn HIT cao và nhanh hơn” | Có thể stale, memory churn, eviction |
| “TTL ngắn thì không thể sai” | Vẫn có stale window và key/permission collision |
| “Mọi dữ liệu cập nhật mỗi ngày nên TTL 24h” | Cần severity và freshness budget |
| “Price và description cùng entity nên cùng TTL” | Có thể tách projection/read models |
| “Inventory hint đủ chính xác để reserve” | Reservation cần authoritative consistency |
| “Redis TTL đảm bảo Caffeine không stale” | Local L1 không tự kế thừa deadline |
| “ExpireAfterAccess là hard max age” | Hot reads có thể dời expiry |
| “RefreshAfterWrite tự refresh mọi entry đúng lúc” | Refresh eligibility/trigger khác scheduler |
| “TTL thay quyền revoke” | Không, cần authority/epoch protocol |
| “Negative NOT_FOUND và TIMEOUT đều empty” | Timeout ERROR; NOT_FOUND là kết quả nguồn |
| “Cache ERROR là MISS” | ERROR khác key không tồn tại |
| “SET không EX giữ TTL cũ” | Redis SET thông thường có thể gỡ TTL |
| “TTL=-1 là expired” | Là key tồn tại không có expiry |
| “expired_keys bằng request MISS” | Đếm keys xóa do expiry, không đếm GET |
| “evicted_keys là expired_keys” | Memory eviction khác time expiry |
| “Tăng TTL để chống size eviction” | Có thể làm memory pressure tệ hơn |
| “Jitter giải quyết tất cả stampede” | Cần coalescing/source limiter |
| “SourceVersion trong key đã xóa đủ chống stale” | Watermark có thể mất cùng key |
| “Redis DEL xóa mọi L1” | Caffeine mỗi pod độc lập |
| “@Cacheable có ttl param portable” | TTL thuộc provider/adapter |
| “Thay config TTL sửa hết keys cũ” | Existing expirations có thể giữ nguyên |
| “Cache HIT chứng minh dữ liệu còn hợp lệ” | Storage HIT khác valid HIT |
| “CDN cache có cùng TTL với Redis” | Các layers có policies độc lập |
| “no-cache nghĩa không lưu” | no-cache cho phép lưu/revalidate |
| “Một global hit rate đủ tối ưu” | Cần per-cache freshness, origin, p99 |

## 35. Checklist review TTL policy trước production

1. Có nguồn dữ liệu authoritative và owner cho mỗi cache?
2. Đã định nghĩa maximum permitted stale hay strict consistency?
3. Nhóm data class rõ: metadata/price/stock/query/negative/permission?
4. Có verified tenant/visibility và canonical key không?
5. Dữ liệu security-critical có được bảo vệ ngoài TTL?
6. Có hard `validUntil`/sourceVersion nếu value copy qua nhiều tầng?
7. TTL L1/L2/HTTP có phối hợp, không cộng dồn tuổi nguồn?
8. Có xét `expireAfterAccess` làm hot entry sống quá lâu?
9. Có phân biệt soft refresh và hard expiry?
10. Redis SET luôn đặt expiry khi policy yêu cầu?
11. Có test TTL=-1/-2 và unit giây/millisecond?
12. Spring Caffeine/Redis per-cache settings đã được test?
13. Cấu hình fallback có fail-safe với unknown cache không?
14. Có event invalidation đúng cache names và query membership?
15. Event loss/duplicate/out-of-order có recovery?
16. Stale loader có bị ngăn publish version cũ?
17. Negative NOT_FOUND có TTL/invalidation riêng?
18. FORBIDDEN/TIMEOUT không bị cache như EMPTY?
19. Jitter có giữ trong hard budget?
20. Single-flight/origin limiter đã test khi expiry burst?
21. Caffeine/Redis capacity, eviction và value size được theo dõi?
22. Có per-family valid HIT/stale/origin LOAD/p99?
23. Có canary/rollback guardrails khi đổi TTL?
24. Entries cũ có migration/invalidate khi giảm TTL?
25. Không lộ raw PII/keys/tokens trong metrics/logs?
26. Có test CDN/private no-store và versioned static assets?
27. Có runbook bypass/purge an toàn khi phát hiện stale?

## 36. Bài tập tình huống tổng hợp

Một hệ thống bán hàng có **10 pod Spring Boot**, Caffeine L1, Redis L2, PostgreSQL và CDN. Cả hệ thống dùng **một TTL chung 30 phút**.

```text
Requests tới Spring:            6.000/s
Caffeine L1 hit:                  92%
Redis L2 hit trên L1 MISS:        85%
DB safe origin load budget:      900 loads/s
Redis used_memory/maxmemory:      87%
Redis evicted_keys:               đang tăng
```

Những cache names:

| Cache | Đặc tính nghiệp vụ |
| --- | --- |
| `categoryTree` | Admin đổi vài lần/tuần |
| `productDescription` | Có thể sửa vài lần/ngày |
| `displayedPrices` | Giá và promotion đổi nhiều lần/giờ |
| `inventoryHints` | Tồn kho đổi nhiều lần/giây |
| `catalogSearchPage` | IDs, ranking, count phụ thuộc giá/quyền |
| `productNotFound` | Resource có thể được CREATE ngay sau MISS |
| `userEntitlements` | Revoke cần hiệu lực tức thì |
| `recommendations` | Cá nhân hóa theo principal |
| `/me/orders` | User-specific, nhưng CDN đang cache `public` |
| `app.<hash>.js` | Static asset theo content hash, bytes bất biến |

Các sự cố:

1. Promotion kết thúc lúc 12:00 nhưng giá cũ hiển thị tới 12:27.
2. Inventory đã hết mà label “còn hàng” vẫn xuất hiện; checkout đôi lúc từ chối.
3. Product SKU404 được CREATE nhưng negative NOT_FOUND còn HIT.
4. Admin revoke user A, Caffeine Pod B vẫn còn ALLOW.
5. L2 trả snapshot `validUntil=12:01:00` lúc 12:00:55; L1 cấp thêm 30 phút.
6. Writer gọi `SET key value` không kèm expiration; một số Redis keys có TTL=-1.
7. Một đợt prewarm 50.000 keys khiến nhiều keys expire cùng lúc.
8. Loader đọc v41 rồi đến muộn sau khi source commit v42; nó PUT v41.
9. Redis eviction tăng sau khi tăng TTL để “cứu hit rate”.
10. Nhóm muốn hạ TTL **mọi cache còn 3 giây** để sửa tất cả lỗi.

### 36.1. Câu hỏi

1. Vì sao một TTL 30 phút cho tất cả caches là anti-pattern?
2. Phân biệt hậu quả TTL quá dài và quá ngắn.
3. Category metadata ít đổi nên chọn TTL từ những tín hiệu nào?
4. Vì sao product price và product description có freshness khác?
5. Vì sao inventory hint có thể cache nhưng reservation vẫn cần authority?
6. TTL 3 giây có đủ bảo đảm permission revoke tức thì không?
7. Negative NOT_FOUND cần làm gì khi Product mới được CREATE?
8. Vì sao cập nhật `productById` không tự sửa `catalogSearchPage`?
9. Soft TTL khác hard TTL; khi nào được stale-while-revalidate?
10. `expireAfterAccess` có giới hạn cứng tuổi snapshot nguồn không?
11. `refreshAfterWrite` có refresh mọi key đúng giây dù không ai truy cập?
12. Business `validUntil` khác Redis key TTL ra sao?
13. L2 snapshot còn hard deadline 5 giây, L1 được giữ tối đa bao lâu?
14. Redis storage HIT nhưng sourceVersion đã cũ có là valid HIT không?
15. `TTL=-1` và `TTL=-2` là gì?
16. Redis `SET` không kèm expiry có thể làm gì với TTL cũ?
17. Vì sao `expired_keys` khác số requests MISS?
18. `evicted_keys` tăng có nên tăng TTL không?
19. Caffeine `evictionCount` có chỉ phản ánh SIZE removals?
20. Spring `@Cacheable` có thuộc tính TTL portable không?
21. Dùng API nào để tách TTL category/price ở Caffeine?
22. Dùng API nào để khai báo TTL theo cacheName trong RedisCacheManager?
23. Jitter 80–100% cho base 60 giây tạo dải TTL nào?
24. Jitter có đủ chống stampede 1.000 callers cùng key?
25. Single-flight một JVM có tự bảo vệ toàn bộ 10 pods?
26. Source TIMEOUT có được cache như empty/NOT_FOUND không?
27. Tính overall cache-served ratio theo 92% L1 và 85% L2 conditional HIT.
28. Với 6.000 req/s, có bao nhiêu logical source misses/s trong mô hình lý tưởng?
29. Vì sao logical misses/s có thể khác actual DB loads/s?
30. Cold namespace khi chuyển version có thể vượt DB budget 900/s thế nào?
31. TTL=3 giây có ngăn old loader SET v41 sau v42 không?
32. Nếu version watermark chỉ ở entry bị DEL, cần thêm gì?
33. Vì sao CDN `public` cho `/me/orders` nguy hiểm dù Redis TTL ngắn?
34. Asset chứa content hash có thể cache lâu khi nào?
35. Kể ít nhất tám metrics cần đo sau thay TTL.
36. Thiết kế năm kiểm thử fake-clock/Redis/Spring/HTTP.
37. Nêu ba stop/go gates trong canary TTL migration.
38. Vì sao đổi TTL config không sửa ngay tất cả old Redis keys?
39. Đề xuất năm TTL policy khởi điểm, kèm ràng buộc đúng đắn.
40. Nếu source LOAD vượt budget sau giảm TTL, nên xử lý thế nào?

### 36.2. Gợi ý đối chiếu và đáp án

1. Các loại dữ liệu khác nhau về **staleness budget, biến động, reuse, bảo mật và chi phí nguồn**; TTL chung có thể gây stale lẫn MISS lãng phí.
2. Quá dài: stale/retention/memory/eviction và security risk. Quá ngắn: hit thấp, source QPS, stampede, Redis writes, p99 xấu.
3. Freshness SLA, update event reliability, reuse distribution, source load cost, payload size và cache memory.
4. Giá có thể đổi nhanh hoặc có endAt, ảnh hưởng giao dịch; description thường ổn định hơn. Checkout xác nhận authoritative price.
5. UI hint có SLA stale riêng; reservation/stock deduction đòi transaction/concurrency control để tránh oversell.
6. Không: TTL dương vẫn tạo khoảng stale. Dùng authoritative authorization/epoch/read barrier và kiểm tra quyền trên HIT.
7. Negative TTL ngắn theo SLA, invalidate khi CREATE/RESTORE, key đúng tenant/scope; TIMEOUT không phải NOT_FOUND.
8. Query cache chứa **membership, order, page, count, facets và visibility**, độc lập Product detail cache.
9. Soft là refresh threshold; hard là deadline cuối. Chỉ serve stale trong window cho phép, không vượt hard TTL; không áp cho security-critical.
10. Không; hot accesses có thể kéo dài thời hạn idle.
11. Không; refresh eligibility và trigger có thể phụ thuộc reads, không phải cron refresh mọi key.
12. `validUntil` là deadline từ source/business, Redis TTL là expiry của key tại backend và có thể bị reset khi SET/promotion.
13. Tối đa 5 giây hoặc ngắn hơn theo L1 policy/safety margin.
14. Không; đếm physical HIT nhưng logical STALE_REJECTED và không serve.
15. -1: key tồn tại không có TTL. -2: key không tồn tại.
16. Một SET thông thường có thể xóa expiration metadata, làm key tồn tại vô thời hạn theo expiry policy.
17. `expired_keys` đếm số keys Redis thực sự xóa do expiry; một key đã hết hạn có thể tạo nhiều MISS sau đó.
18. Không mặc định: eviction do memory pressure; tăng TTL có thể làm pressure tệ hơn. Đo value size, cardinality, capacity, admission.
19. Không nhất thiết; Caffeine stats/removal causes cần được phân loại, dùng `RemovalCause`.
20. Không có portable `@Cacheable(ttl=...)`; TTL do provider/manager/custom adapter.
21. `CaffeineCacheManager.registerCustomCache` với builders/expiry riêng, hoặc custom caches/managers; test actual wiring.
22. `RedisCacheConfiguration.entryTtl(...)` riêng theo cacheName và `RedisCacheManager.withInitialCacheConfigurations`.
23. Từ **48 đến 60 giây**; jitter giảm burst nhưng không nới hard deadline.
24. Không; cần single-flight, bounded source concurrency, deadlines, retries và backpressure.
25. Không mặc định. Per-JVM coalescing không bảo đảm distributed coalescing; theo dõi actual source budget toàn hệ.
26. Không; TIMEOUT là ERROR, không phải kết quả nguồn xác nhận NOT_FOUND.
27. \(0.92 + (1-0.92)\times0.85 = 0.988\) tức **98,8%** với giả định lookup sạch, không bypass/error/stale.
28. \(6000\times(1-0.988)=72\) logical misses/giây theo mô hình giả định.
29. Single-flight, batching, refresh-ahead, retries, cancellations và fallback khi error làm khác actual loads.
30. Nếu mọi request cold gọi nguồn, 6.000 loads/s có thể lớn hơn budget 900/s khoảng **6,67 lần**, cần gradual canary/prewarm/bulkhead.
31. Không; stale SET v41 sau commit v42 đã vi phạm contract dù TTL nhỏ.
32. Durable watermark/tombstone/generation hoặc authoritative barrier không bị eviction đơn giản.
33. CDN HIT trước Spring auth có thể trả dữ liệu user A cho B. Cần `no-store`/private policy đúng và targeted purge.
34. Khi URL chứa content hash và bytes không thay dưới URL đó; không áp cho HTML entrypoint hoặc private data.
35. Valid HIT/MISS/STALE/ERROR theo tier; actual source LOAD; origin p99; API p99; Redis expired/evicted; memory; invalidation lag; sourceVersion rejects; stale-served; value bytes.
36. Test category/price expiry khác nhau bằng Ticker; Redis TTL=-1; L2→L1 remaining deadline; auth on HIT sau revoke; negative invalidate on CREATE; CDN A/B isolation.
37. GO khi không có security/freshness breach, API error/p99 trong SLO và origin QPS/memory dưới safe budget; STOP khi vi phạm.
38. Existing Redis keys có TTL metadata từ lệnh SET trước; phải invalidate/rewrite, đổi namespace hoặc dùng hard deadline check.
39. Chỉ **gợi ý để đo thử**: category 1h+event; displayed price 15s+checkout authority; inventory hint 3s+reservation authority; search page 30s+query generation; negative 5s+CREATE invalidation. Số thực theo SLA.
40. Origin limiter/single-flight, jitter, gradual canary, selective prewarm, admission/size tuning và controlled degradation; không nới TTL quá freshness SLA.

## Ghi nhớ

**Đặt TTL giống nhau cho mọi loại dữ liệu** là lỗi thiết kế vì một con số không thể đại diện cho các **hợp đồng độ mới, tần suất thay đổi, khả năng tái sử dụng, chi phí tải nguồn và yêu cầu bảo mật** khác nhau. TTL 30 phút có thể vừa quá dài cho giá, tồn kho, negative cache, vừa quá ngắn cho metadata hoặc versioned immutable assets. Hãy xây **TTL policy theo nhóm dữ liệu**, dùng source hard deadline, phân biệt expire-after-write/access, refresh, eviction, và giữ remaining TTL khi nạp Redis L2→Caffeine L1. Kết hợp **invalidation, sourceVersion và authorization trên mọi request**; TTL không sửa key collision, không bảo đảm revoke và không chặn stale loader ghi đè. Jitter/single-flight/origin limiter giảm stampede nhưng không làm dữ liệu quá hạn trở nên hợp lệ. Đánh giá bằng **valid HIT, stale served/rejected, origin LOAD, p95/p99, memory, eviction/expiration và fault tests**, chọn TTL có kiểm chứng thay vì tối ưu tỷ lệ HIT đơn thuần.



