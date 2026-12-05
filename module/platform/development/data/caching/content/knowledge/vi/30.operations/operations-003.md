# Triển khai từng phần khi lược đồ giá trị thay đổi

## 1. Vì sao thay đổi giá trị cache khó hơn đổi một DTO?

Trong chương **Vận hành** của module **DATA_CACHING**, một bản cache không chỉ là dữ liệu được tải nhanh: nó là **hợp đồng giữa người tạo, người đọc, khóa định danh, serializer, quy tắc độ mới và sự kiện vô hiệu hóa**. Khi một ứng dụng Spring Boot có nhiều pods cùng dùng Redis, triển khai lần lượt các pods khiến phiên bản mới và cũ **cùng tồn tại trong một khoảng thời gian**. Caffeine L1 của mỗi JVM thay đổi theo tiến trình, nhưng Redis L2 có thể giữ bytes từ nhiều bản deploy trước.

Nếu một nhóm chỉ sửa Java class `ProductCard` rồi deploy canary 10%, những sự cố sau có thể xảy ra:

- Pod mới ghi JSON schema v2 vào **Redis key v1**; pod cũ vẫn đọc key đó và deserialize lỗi hoặc bỏ qua field quan trọng.
- Pod mới đọc cache cũ, gán default cho một field nghiệp vụ mới và trả **giá/visibility sai** thay vì xem value là không tương thích.
- Pod cũ ghi đè entry v2 bằng representation v1 khi rolling restart, khiến các pods luân phiên báo lỗi.
- Đổi namespace để tránh lỗi kiểu dữ liệu nhưng **toàn bộ hot set lạnh**, làm các pods đồng loạt query PostgreSQL.
- Một sự kiện `ProductChanged` chỉ xóa khóa của schema cũ, bỏ lại query pages hoặc key mới có dữ liệu stale.
- Rollback sang pod cũ nhưng đã xóa namespace cũ, hoặc contract nguồn không còn chuyển đổi được về giá trị v1.

**Triển khai từng phần (rolling/canary/blue-green) với cache value schema evolution** là thiết kế một chuỗi chuyển trạng thái sao cho **mỗi phiên bản chỉ đọc bytes mình hiểu**, không làm lộ dữ liệu sai scope, không vượt freshness budget, có đường quay lui hữu hiệu và không dồn tải nguồn dữ liệu.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **schema dữ liệu nguồn**, **schema serialized cache value**, **schema cache key** và **revision của bản ghi**.
2. Lập ma trận tương thích **writer → reader** trong thời gian hai hoặc ba phiên bản ứng dụng chạy song song.
3. Chọn giữa in-place compatible change, versioned namespace, dual-read, dual-write và bypass cache.
4. Thiết kế migration theo **expand → migrate → contract**, kèm canary, quan sát và rollback.
5. Triển khai ví dụ Java/Spring, Caffeine L1 và Redis L2 có typed codec, absolute freshness và guard theo version.
6. Kiểm tra invalidation, negative/query caches, mixed-version races, cold-start và cache stampede.
7. Đặt điều kiện chuyển giai đoạn, biện pháp containment và dashboard kiểm chứng không vượt SLO/correctness.

### 1.2. Hệ thống minh họa

Giả sử:

- 8 Spring Boot pods đọc danh mục sản phẩm.
- Caffeine L1 ở từng pod, Redis L2 dùng chung, PostgreSQL là nguồn chân lý.
- `ProductCard` được dùng để hiển thị tên và giá; một số query cache lưu danh sách ID đã sắp xếp.
- Mỗi request có trusted tenant, locale, currency, price tier; các thành phần ấy ảnh hưởng output nên thuộc **identity/scope contract**.
- Sau DB commit, transactional outbox phát `ProductChanged` để invalidate cache.
- Hệ dùng một bản deploy mới có cache schema v2 nhưng vẫn phải giữ các pods schema v1 trong quá trình rolling deploy.

Đây là môi trường giả định phục vụ bài học, không phải thông số bắt buộc của mọi dịch vụ. Con số TTL, RPS, bộ nhớ và tỷ lệ canary sẽ được nêu rõ là ví dụ để người học tự điều chỉnh.

## 2. Bốn loại phiên bản rất dễ bị lẫn

Một thiết kế migration phải gọi đúng tên từng phiên bản.

| Phiên bản/metadata | Ví dụ | Ý nghĩa | Không nên dùng thay cho |
| --- | --- | --- | --- |
| **Application release** | `catalog-api 2.7.0` | Bộ binary/config đang chạy | Cache payload schema |
| **Cache value schema** | `cardSchema=2` | Hình dạng, kiểu và nghĩa của bytes/DTO serialized | Revision của hàng DB |
| **Cache key namespace/schema** | `productCard:v2:...` | Cách xác định một entry, cô lập hai families keys | Business source revision |
| **Source revision/epoch** | `productRevision=43` | Lần sửa committed của dữ liệu nghiệp vụ | Serializer version |
| **Policy generation** | `pricePolicyGeneration=18` | Thế hệ toàn vùng của chính sách giá/quyền, nếu có | TTL và source revision riêng từng entity |

Một product có thể ở source revision 43 nhưng được biểu diễn thành JSON schema v1 và v2 cùng lúc; mỗi bản vẫn mang **cùng nguồn revision** nếu đọc từ một snapshot. Ngược lại, ghi lại một entry schema v2 không tạo ra source revision mới.

### 2.1. Đừng lấy thời điểm SET Redis làm “dữ liệu đã mới”

Ví dụ:

~~~text
10:00:00 Source SELECT product P123 revision=43, freshUntil=10:00:30.
10:00:20 v2 service convert payload v1 -> v2.
10:00:21 Redis SET v2 with TTL=30 seconds (sai).
10:00:40 v2 còn trong Redis nhưng nguồn đã quá freshUntil.
~~~

**Migration không được gia hạn sự thật của nguồn.** Với bản chuyển đổi từ cache cũ, TTL mới phải dựa trên **remaining source freshness**, không lấy lại nguyên 30 giây kể từ migration. Nếu yêu cầu stale grace, cần biết còn giữ snapshot tới `staleGraceUntil` và kiểm điều kiện serve riêng, không ngầm coi mọi value retained là fresh.

### 2.2. Schema compatibility khác business compatibility

Thêm một field optional với default có thể khiến JSON parser v1 đọc được v2, nhưng nếu giá/tiền tệ hoặc visibility đổi ngữ nghĩa, kết quả vẫn có thể sai. Ví dụ field `priceMinor` từng là **giá hiển thị**, nay trong v2 là **giá chưa thuế**: bytes có cùng kiểu `long` nhưng semantic incompatible.

Một migration được chấp nhận chỉ khi thỏa đồng thời:

1. **Wire/type compatibility:** đọc được bytes và xác nhận đúng schema.
2. **Semantic compatibility:** giá trị có nghĩa đúng cho use case.
3. **Scope compatibility:** không trộn tenant, currency, locale, tier hoặc role.
4. **Freshness compatibility:** thời hạn nguồn và event invalidation được giữ.
5. **Operational compatibility:** có cách deploy/rollback mà không gây overload.

## 3. Tình huống cụ thể: ProductCard v1 → ProductCard v2

Ban đầu, source read model cho sản phẩm trả:

~~~json
{
  "schemaVersion": 1,
  "productId": "P123",
  "name": "Ổ SSD 1 TB",
  "priceMinor": 1250000,
  "currency": "VND",
  "sourceRevision": 43,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:00:30Z"
}
~~~

Bản mới chuyển sang một object có cấu trúc và bổ sung thông tin hiển thị:

~~~json
{
  "schemaVersion": 2,
  "productId": "P123",
  "displayName": "Ổ SSD 1 TB",
  "displayPrice": {
    "amountMinor": 1250000,
    "currency": "VND",
    "taxIncluded": true
  },
  "displayBadge": null,
  "sourceRevision": 43,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:00:30Z"
}
~~~

Ở ví dụ này, **các số và đồng tiền là dữ liệu giả định**; `taxIncluded=true` chỉ đúng nếu source/policy có xác nhận. Không được tự suy giá thuế từ việc field cũ tên là `priceMinor`. Một converter `v1 → v2` chỉ hợp lệ khi đã có business contract xác định giá v1 **thật sự là giá bao gồm thuế** cho đúng currency/tier.

### 3.1. Những lỗi đọc giá trị cũ một cách âm thầm

~~~text
Deserializer v2 đọc v1:
  displayPrice missing -> default 0 (nguy hiểm).

Deserializer v1 đọc v2:
  priceMinor missing -> default 0 (nguy hiểm).

Deserializer permissive:
  bỏ qua field mới; vẫn parse được nhưng sai ngữ nghĩa.

Spring Cache:
  một method có @Cacheable hit -> method body kiểm business
  không chạy; cached object sai được trả lặp lại.
~~~

Đối với giá hiển thị, `0` là **một giá trị nghiệp vụ hợp lệ trong vài trường hợp**, nên không được dùng làm default khi đọc schema không tương thích. Đối với checkout, cần source/transaction verification thay vì dùng cached display price làm giá chốt giao dịch.

### 3.2. Metadata tối thiểu của một cache envelope

~~~text
key = productCard:v2:<scope+identity>
value = {
    schemaVersion,
    projectionType,
    sourceRevision,
    sourceReadAt,
    freshUntil,
    scopeFingerprint,
    payload
}
~~~

Những fields này giúp phát hiện nhầm schema/scope, lùi source revision và quá tuổi nguồn. Chúng không tự ngăn race nếu ứng dụng không **kiểm trước khi trả và publish có guard**. Nếu cache envelope chứa personal data, vẫn phải có access controls và hạn chế serialization/logging.

### 3.3. Hai namespaces cùng tồn tại

~~~text
productCard:v1:<tenant,locale,currency,tier,productId>
productCard:v2:<tenant,locale,currency,tier,productId>
~~~

Đặt version trong **namespace/key** giúp các pod v1 không vô tình đọc bytes v2. Version field trong body vẫn hữu ích để xác minh serializer, nhưng **chỉ version body không đủ** nếu v1 parser đã lỗi trước khi đọc được field hoặc nếu old reader mù với schema mới.

## 4. Ma trận tương thích reader/writer khi nhiều pods chạy song song

Lập ma trận **trước khi deploy**. Đừng chỉ test `new writer → new reader`, vì trong canary còn old writer, old reader, cache data từ trước deploy và fallback logic.

| Producer/bytes | v1 reader | v2 reader | Đường xử lý an toàn |
| --- | --- | --- | --- |
| v1 payload trong v1 namespace | Được hỗ trợ | Chỉ đọc nếu có bộ chuyển đổi v1 đã kiểm định | v2 có thể fallback read v1 nếu policy cho phép |
| v2 payload trong v2 namespace | Không đọc | Được hỗ trợ | v1 tuyệt đối không truy cập namespace v2 |
| v2 payload trong v1 namespace | **Không tương thích** | Tùy | Không bao giờ dual-write bytes v2 vào v1 key |
| v1 payload trong v2 namespace | Không nên | **Không tương thích với v2 contract** | Reject, không “cố parse” bằng default 0 |
| v1/v2 payload quá `freshUntil` | Reject như fresh | Reject như fresh | Source reload hoặc approved stale grace riêng |
| v1/v2 payload sai tenant/tier/visibility | Reject | Reject | Không phục vụ dù JSON parse thành công |

### 4.1. Tư duy expand → migrate → contract

~~~mermaid
flowchart LR
    A["Old-only v1"] --> B["Expand: v2 reader understands v1 if safe"]
    B --> C["Canary: v2 writes v2, old pods use v1"]
    C --> D["Migrate: warm v2 hot set, monitor"]
    D --> E["Cutover: all live readers v2"]
    E --> F["Contract: retire v1 after rollback window"]
    C -.-> R["Rollback v2 canary, old readers remain v1"]
    D -.-> R
~~~

Sơ đồ mô tả **một chiến lược**, không phải bắt buộc lúc nào v2 phải đọc v1: nếu conversion không đủ semantic information, **v2 phải bypass legacy cache và tải source**. Không cho phép fallback đọc v1 chỉ vì v1 key tồn tại.

### 4.2. Câu hỏi bắt buộc khi duyệt compatibility matrix

- New reader có thể đọc old bytes **mà không tự chế thông tin thiếu**?
- Old reader có thể thấy new bytes qua bất kỳ shared key/path nào không?
- Old app còn ghi cache v1 trong rollout/rollback không?
- Invalidation handler v1/v2 có xóa đúng cả hai namespaces không?
- Có một read model schema v2 mới chỉ hiểu source mới, khiến rollback nguồn/app không khả thi không?
- Keys ở HTTP/CDN, Redis L2, Caffeine L1 và query cache có lifecycle riêng không?
- Nếu dual-write thất bại một bên, source outcome vẫn đúng và cache có thể tự hồi phục không?

**Quy tắc cốt lõi:** một rollout an toàn không đồng nghĩa mọi pod hiểu mọi schema; nó đảm bảo **không pod nào bị buộc phải hiểu schema mà nó không hỗ trợ**.

## 5. Phân loại thay đổi schema để chọn cách triển khai

Không phải mọi thay đổi DTO đều đòi dual-write hoặc namespace mới. Hãy phân loại theo **reader compatibility thực tế** và **ý nghĩa của value**, không chỉ diff JSON.

| Thay đổi | Rủi ro với reader cũ | Lựa chọn thường hợp lý | Điều phải kiểm |
| --- | --- | --- | --- |
| Thêm optional field, old reader bỏ qua unknown field an toàn | Thấp nếu serializer cho phép | Có thể giữ namespace trong một rollout compatible | DTO/codec v1 và v2 đều parse đúng, default không sai business |
| Thêm required field không thể suy từ v1 | Cao | Namespace mới, new reader tải source | Không fallback legacy thành value “hợp lệ” |
| Đổi tên field | Cao nếu không có aliases/adapter | Versioned payload/key, hoặc transitional dual fields | Alias/canonical mapping và thời gian loại field cũ |
| Đổi primitive sang object | Cao, ví dụ `long priceMinor` → `Money` | Namespace v2 và typed decoder riêng | Tiền tệ, độ chính xác, tax semantics |
| Đổi units, enum meaning hoặc validation | Rất cao dù bytes có thể parse | Namespace/semantic policy generation mới | Không diễn giải v1 như v2 |
| Thêm phân vùng theo tenant/currency/tier | Security-critical | Key contract v2 + scope validation | Cross-tenant/price-tier isolation |
| Đổi serializer JSON ↔ binary | Rất cao | Separate namespace/wire format marker | Mixed pods, rollback, decode error handling |
| Xóa một field không còn cần trong v2 | Phụ thuộc reader cũ | Transitional release hoặc namespace v2 | Old consumer còn phụ thuộc field? |
| Đổi TTL/freshness policy nhưng value giữ dạng | Không nhất thiết đổi schema | Policy version/metadata migration nếu cần | Tuyệt đối không kéo dài source freshness |
| Thêm projection có quyền truy cập khác | Security-critical | Tách cache region/key và authorization path | Dữ liệu private không rơi vào public cache |
| Đổi cách sort/filter query page | Cao về semantic cache identity | Query cache key schema mới | Membership/order/count, cursor compatibility |

### 5.1. “Backward-compatible JSON” chỉ là một phần nhỏ

Jackson/serializer v1 có thể bỏ qua unknown properties, nhưng:

- Một field nullable ở JSON không đảm bảo business code v1 xử lý `null` đúng.
- Một field mới tính từ nguồn khác có thể làm old decoder bỏ sót security metadata.
- Thay enum có thể làm reader cũ throw exception.
- Java record constructor/required fields có thể không áp defaults như class mutable.
- Thay package/class name có thể phá Java native serialization hoặc type metadata, ngay cả JSON fields giống nhau.
- Một codec “linh hoạt” chấp nhận polymorphic type tùy ý từ Redis có thể tăng rủi ro security; đừng bật unsafe default typing để tránh migration errors.

**Phải chạy contract tests với đúng versions serializer/reader được deploy**, không kết luận từ những câu như “JSON dễ tương thích”.

### 5.2. Thay key dimension cũng là thay schema

Nếu trước đây `productId` globally unique nhưng hệ chuyển sang multi-tenant IDs, key v1 `product:P123` có thể đụng dữ liệu giữa tenants. Dù bytes v1/v2 giống nhau, đây vẫn là **key schema breaking change**. Cần tách version, buộc trusted tenant/scope vào key và vô hiệu hóa khả năng reuse entry cũ thiếu scope.

### 5.3. Không dùng thời gian hết hạn để hợp thức hóa dữ liệu sai

Một TTL còn 3 giây không làm cho cached invoice của tenant A được phép hiển thị ở tenant B. Nếu thay đổi liên quan quyền/visibility, migration phải **fail closed** đối với value không xác minh được, không dùng `stale-if-error` hoặc legacy conversion để bỏ qua authorization.

## 6. Năm chiến lược triển khai và khi nào chọn mỗi loại

### 6.1. Chiến lược A — thay đổi tương thích tại cùng key

Giữ Redis key/payload format khi:

- V2 writer chỉ **bổ sung optional fields** mà v1 parser bỏ qua được.
- V1 writer vẫn tạo value mà v2 reader hiểu đúng ngữ nghĩa.
- Không đổi identity/scope/freshness.
- Contract tests old/new writers/readers đều PASS trên cùng sample bytes.

Ưu điểm: ít cold misses và migration cost. Nhược điểm: khó kiểm soát implicit defaults, khó tách rollout lỗi và dễ xảy ra write-backward semantics. Đây **không phải lựa chọn mặc định** nếu có bất kỳ thay đổi breaking nào.

### 6.2. Chiến lược B — namespace phiên bản riêng (thường dễ kiểm soát)

~~~text
v1 pods:
  GET/SET productCard:v1:<key>

v2 pods:
  GET/SET productCard:v2:<key>

source:
  PostgreSQL cùng business revision/constraints
~~~

Ưu điểm: isolates serializers, có đường rollback sang old cache, tránh old reader nhận v2 bytes; purge/debug per-version rõ. Nhược điểm: **double cache footprint** trong giai đoạn overlap và v2 keyspace lạnh gây source load. Cần TTL, rate-limited warming và cuối cùng retire v1.

### 6.3. Chiến lược C — dual-read, chỉ khi conversion thật sự an toàn

New reader:

~~~text
GET v2:
  HIT fresh, scope/schema OK -> return v2.
  MISS -> optionally GET v1.

GET v1:
  HIT fresh + compatible semantics -> convert to v2 in memory.
  Then maybe publish v2 with remaining freshness and version guard.
  MISS / decode failure / incompatible semantic -> load source.

On Redis UNAVAILABLE:
  do not classify as MISS; apply bounded fallback policy.
~~~

Lợi ích: tận dụng v1 hot set, giảm số source loads khi v2 rollout. Rủi ro: converter không biết required field, nạp nhầm tenant, stale TTL reset, hidden schema bug. **Không dual-read v1 chỉ để tăng hit rate** khi v1 thiếu dữ liệu mà v2 bắt buộc cần.

### 6.4. Chiến lược D — dual-write có giới hạn, không phải hai schemas “đồng bộ”

Trong một cửa sổ migration được owner duyệt, v2 app có thể tạo **hai projections riêng** từ **một source snapshot hợp lệ** rồi ghi lần lượt v1/v2 keys:

~~~text
source snapshot revision43
  -> projectV1(snapshot) -> SET v1 key
  -> projectV2(snapshot) -> SET v2 key
~~~

Điều kiện:

- V1 projection vẫn **đúng ngữ nghĩa và an toàn** cho old reader; không bao giờ convert v2 ngược về v1 bằng mất field bắt buộc.
- Mỗi value giữ source revision và deadline gốc; TTL không vượt remaining freshness.
- Một write thành công, một write lỗi là **partial cache state**, không phải DB rollback.
- Invalidation/revision guards bao phủ cả hai namespaces.
- Việc duy trì v1 chỉ có ý nghĩa trong một **rollback support window có giới hạn**.

Dual-write có thể làm tăng Redis writes/network và tạo complexity lớn hơn lợi ích; nếu v1 vẫn được old pods tự nạp từ nguồn, thường **không cần** v2 duy trì toàn bộ v1 footprint.

### 6.5. Chiến lược E — bypass cache / rebuild từ nguồn

Nếu v1 thiếu field bắt buộc hoặc giá trị cũ có semantic không thể tin, v2 **không đọc v1**. Đổi namespace và tải source với concurrency/timeout budget; có thể prewarm có chọn lọc một tập hot keys. Với dữ liệu checkout/authorization/permission nhạy cảm, việc bỏ cache shared đôi khi là quyết định đúng, không phải thất bại.

### 6.6. Bảng quyết định nhanh

| Điều kiện | Lựa chọn khuyến nghị | Tránh |
| --- | --- | --- |
| Chỉ thêm optional field, old/new read tương thích | A, nếu tests đầy đủ | Đổi key gây cold miss vô ích |
| Breaking wire format, source vẫn đủ dữ liệu | B + E hoặc C nếu conversion hợp lệ | Ghi v2 vào v1 key |
| Breaking key scope/tenant authorization | B, source validation | Dual-read unsafe v1 key |
| V2 required field không có ở legacy value | B + E, targeted warm-up | Default field tùy tiện |
| Phải hỗ trợ rollback v1 trong vài giờ | B; có thể D nếu thật sự cần | Xóa v1 sớm |
| Redis/source capacity không chịu v2 cold miss | C nếu safe; prewarm hot set; rollout chậm | Purge-all rồi rollout đồng thời |
| Nhiều consumers không kiểm soát cùng đọc Redis | Versioned wire contract + owner coordination | Giả định mọi consumer cùng deploy |

**Không có một chiến lược “zero downtime” miễn phí**. Mục tiêu là chọn tập rủi ro hiểu được và đưa chúng vào điều kiện canary, không chỉ chọn cách dễ code nhất.

## 7. Chuỗi rollout chuẩn: expand → migrate → contract

Một triển khai có thể chia thành **tám gates**. Tỷ lệ traffic chỉ là ví dụ, không phải lời khuyên cứng nhắc về production.

| Gate | Thay đổi | Old pods | New pods | Tiêu chí vượt gate |
| --- | --- | --- | --- | --- |
| G0 — Inventory | Liệt kê readers/writers/keys/TTL và rollback requirement | Toàn bộ v1 | Chưa | Compatibility & blast-radius review |
| G1 — Expand source | Source/read model có đủ fields mới, backward-compatible API | Toàn bộ v1 | Chưa | Old code vẫn hoạt động |
| G2 — Prepare | Code v2 reader/writer + metrics/flags, v2 keys riêng | Toàn bộ v1 | Chưa hoặc dark | Contract tests + source capacity plan |
| G3 — Canary | 1%/5% v2 pods dùng v2 namespace | Phần lớn | Ít | No decode/scope/freshness errors, source within budget |
| G4 — Ramp | Tăng 10/25/50/100% sau thời gian quan sát | Giảm dần | Tăng dần | SLO, cache warm/DB QPS, invalidation fanout PASS |
| G5 — Stabilize | 100% live requests qua v2, giữ v1 cho rollback | Chỉ standby/rollback | Toàn bộ | Old rollback image vẫn deploy được |
| G6 — Contract | Hết rollback window: retire v1 writers/fallback | Không còn | Toàn bộ | Consumer inventory + metrics chứng minh không có v1 readers |
| G7 — Cleanup | Cho v1 keys expire, xóa có chọn lọc và hoàn tất change record | Không còn | Toàn bộ | Source load/memory ổn, no unsafe legacy read |

### 7.1. G0: inventory là bắt buộc

Ghi:

~~~text
cacheName / region:
key namespace and key builder version:
value schema / serializer:
reader services + their release versions:
writer services + their release versions:
tenant/locale/currency/visibility dimensions:
TTL / source freshUntil / stale grace:
source of truth and source revision semantics:
invalidation event and dependencies:
memory / Redis QPS / DB source budgets:
rollback duration and owner:
~~~

Nếu một batch job hoặc một microservice không thuộc canary vẫn **ghi trực tiếp Redis key v1**, phải ghi nó vào inventory. Đổi DTO ở catalog-api không thể bảo đảm an toàn cho writer ẩn ngoài repo.

### 7.2. G1: source mở rộng trước, không xóa field v1

Khi cache v2 cần `taxIncluded`, thay schema DB/read model trước sao cho old code vẫn hoạt động; có backfill/default **được business xác minh** và có fallback cho bản ghi legacy. Không deploy source breaking change cùng lúc với xóa cache v1 nếu rollback old code chưa được giải quyết.

Nếu thay source bắt buộc migration dữ liệu lớn, đó là **một migration độc lập** cần plan/backfill/dual compatibility riêng; không trông chờ Redis làm nguồn dữ liệu chuyển đổi.

### 7.3. G2: có các feature flags tách nhau

~~~text
cache.v2.readEnabled = false
cache.v2.writeEnabled = false
cache.v2.legacyReadFallback = false
cache.v2.dualWriteV1 = false
cache.v2.serveStaleGrace = per-policy
~~~

Flags minh họa phải có **chủ sở hữu và thao tác rollback rõ**, không cho phép một tổ hợp flags vô nghĩa như `writeEnabled=false` nhưng lại kỳ vọng v2 warm. Khi tắt v2 read, cần bảo đảm route rơi về **nguồn hoặc legacy path an toàn**, không tự chuyển về v1 unsafe.

### 7.4. G3–G4: ramp theo sức chịu tải nguồn, không chỉ theo lỗi HTTP

Ở mỗi mức canary:

1. Giữ tỷ lệ traffic theo **cohort** đủ ổn định để không so hai nhóm request mix khác nhau.
2. Theo dõi v2 decode fail, source age, scope mismatch, event invalidation, p95/p99, Redis bytes/evictions, DB QPS và pool pending.
3. Chờ hot working set có cơ hội warm; không vội kết luận 1 phút đầu phản ánh steady state.
4. Đảm bảo old readers vẫn dùng v1 đúng trong mixed mode.
5. Nếu gặp correctness violation, **ngừng ramp và containment trước khi tiếp tục**.

### 7.5. G5–G7: contract theo thời gian rollback thực

Chỉ ngừng ghi/đọc legacy khi xác minh **không còn active v1 readers**, kể cả delayed jobs, consumers, blue-green fallback và DR environment theo inventory. Giữ namespace v1 tới hết rollback window (tùy privacy/data-retention policy), rồi để TTL hết tự nhiên hoặc xóa targeted an toàn.

**Không dùng `SCAN + DEL` đại trà trên Redis shared instance mà không lập rate/batch budget**. Old cache keys còn tốn memory tới TTL/eviction; cần đủ headroom trong giai đoạn coexistence.

## 8. Thiết kế key và namespace v1/v2 đủ an toàn cho canary

Một namespace tốt phải thể hiện đồng thời **wire schema** và **business identity**, nhưng không đưa bí mật người dùng vào tên key/log.

### 8.1. Key contract nên có những chiều nào?

Với ProductCard hiển thị giá:

~~~text
logical descriptor:
  tenantId (server-verified)
  productId
  locale
  currency
  priceTier
  projection = publicCard
  policy generation if needed

physical:
  catalog:productCard:v2:<canonicalEncodedDescriptor>
~~~

Chỉ cùng key khi hai requests **được phép sử dụng cùng representation**. Nếu v1 key thiếu tenant hoặc price tier nhưng v2 value cần các chiều đó, **tuyệt đối không dual-read** legacy key như thể an toàn. Trường hợp này phải tải từ nguồn đáng tin và loại bỏ quyền reuse entry cũ.

### 8.2. Java typed key example

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Locale;

record ProductCardKey(
    String trustedTenantId,
    String productId,
    String locale,
    String currency,
    String priceTier
) {}

final class ProductCardKeys {
    static String redisKey(int schema, ProductCardKey k) {
        if (schema != 1 && schema != 2) {
            throw new IllegalArgumentException("Unsupported cache schema");
        }
        return "catalog:productCard:v" + schema + ":"
            + part(k.trustedTenantId())
            + part(k.productId())
            + part(k.locale().toLowerCase(Locale.ROOT))
            + part(k.currency().toUpperCase(Locale.ROOT))
            + part(k.priceTier());
    }

    private static String part(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Empty cache key segment");
        }
        String encoded = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(value.getBytes(StandardCharsets.UTF_8));
        return encoded.length() + ":" + encoded + ":";
    }
}
~~~

Đây là key builder **minh họa**, không phải cơ chế cấp quyền. Tenant phải được suy từ trusted authentication/session, không lấy thẳng header `X-Tenant` tùy ý. Base64 URL-safe/length-prefix giảm key ambiguity nhưng không che PII theo nghĩa mật mã; cần hạn chế key logging và nếu identifier nhạy cảm có thể dùng HMAC/tokenization theo threat model.

### 8.3. Đừng “version bằng cache name” nhưng giữ Redis key trùng

Spring Cache `cacheNames = "productCardV2"` thường tham gia vào prefix Redis theo provider configuration, nhưng nếu team tự viết `KeyGenerator` hoặc `RedisTemplate` dùng prefix khác, **hai cache names khác nhau chưa chắc tạo physical keys khác nhau**. Kiểm Redis key layout thực tế ở staging, bao gồm namespacing khi dùng Redis Cluster/Sentinel.

### 8.4. Redis Cluster hash tags và operation nguyên tử

Redis Cluster định tuyến theo hash slots. Nếu một script/transaction cần thao tác nhiều keys, chúng thường phải cùng slot; dùng `{...}` hash tag chỉ khi có **lý do cụ thể, kiểm tài nguyên trong cùng slot và tránh hotspot**. Không tự nhét mọi key vào một hash tag chung chỉ để dễ thao tác v1/v2; cách đó có thể tạo một shard nóng và làm mất lợi thế phân tán.

Nếu cần conditional publish để chống stale-fill, thiết kế **đúng keys của một atomic operation** trước, gồm data key và revision/generation metadata. Một `GET` rồi `SET` trên hai client calls không tạo nguyên tử, dù cả hai đang làm việc với Redis.

### 8.5. Không tái sử dụng key để chỉ projection khác

Một `queryPage:v1` lưu ordered product IDs và một `queryPage:v2` lưu full ProductCard objects có không chỉ wire shape khác, mà còn khác **invalidation dependencies, memory footprint và security scope**. Phải version/name projection rõ, không để new query cache vô tình trùng with entity cache hoặc một region khác.

### 8.6. Namespace old keys sẽ tồn tại tới khi nào?

Đối với cache TTL hữu hạn, sau khi tất cả readers/writers v1 đã ngừng và rollback window kết thúc, keys cũ có thể tự expire. Trước đó chúng tiêu tốn Redis memory, có thể tăng `evicted_keys` và làm v2 warm-up chậm; dashboard phải theo dõi **coexistence footprint**. Nếu old keys không có TTL (`TTL=-1` trong Redis), cần một kế hoạch cleanup có bounds và không chạy mass delete trên giờ cao điểm.

## 9. Envelope và freshness: bảo vệ value khi được chuyển đổi

Không nên để serializer tự “giải quyết” business correctness. Một envelope cho phép typed decoder biết schema, origin revision, scope và thời hạn nguồn **trước khi** trả value:

~~~java
import java.time.Instant;

record CacheEnvelope<T>(
    int schemaVersion,
    String projection,
    String scopeFingerprint,
    long sourceRevision,
    Instant sourceReadAt,
    Instant freshUntil,
    T payload
) {
    boolean freshAt(Instant now) {
        return now.isBefore(freshUntil);
    }
}
~~~

`CacheEnvelope` là kiểu ứng dụng tự xây dựng. Trong hệ phân tán, source timestamps phải có semantics đáng tin và clock skew phù hợp; đối với yêu cầu read-after-write nghiêm ngặt, cần source revision floor/consistency token chứ không chỉ so local wall-clock.

### 9.1. Một migration giữ nguyên source timestamp

~~~text
v1 cache envelope:
  sourceRevision = 43
  sourceReadAt   = 10:00:00
  freshUntil     = 10:00:30

v2 projection generated at 10:00:20
  sourceRevision = 43
  sourceReadAt   = 10:00:00   (NOT 10:00:20)
  freshUntil     = 10:00:30   (NOT 10:00:50)
  Redis v2 TTL   <= 10 seconds, with safety margin
~~~

Nếu v2 projection cần đọc thêm source dữ liệu ở 10:00:20, phải xác định một **consistent snapshot/revision contract** để kết hợp fields, không lấy timestamp mới gán cho toàn bộ v1 data. Có thể cần đọc lại source thay vì ghép hai revision khác nhau.

### 9.2. TTL của hai tầng không giống source lifetime

Giả sử Caffeine L1 `expireAfterWrite=20s`; v2 nạp từ Redis L2 ở thời điểm nguồn còn 2s. Nếu chỉ dùng TTL local, nó có thể phục vụ stale tới 18s quá hạn. Đường đọc phải so `now < freshUntil` hoặc dùng per-entry expiry giới hạn theo **remaining source freshness**.

~~~java
import java.time.Clock;
import java.time.Duration;

static Duration remainingFreshness(CacheEnvelope<?> item, Clock clock) {
    Duration d = Duration.between(clock.instant(), item.freshUntil());
    return d.isNegative() ? Duration.ZERO : d;
}
~~~

Nếu còn `Duration.ZERO`, **không publish/serve như fresh**. Nếu dùng Redis TTL theo mili-giây, làm tròn hợp lý để không ghi một TTL 0 sai semantics hoặc vô tình biến entry thành persistent; guard tại serve path vẫn cần.

### 9.3. Conversion phải giữ scope và revision

~~~text
Convert(v1 envelope -> v2 envelope) must preserve:
  trusted tenant/visibility scope
  sourceRevision and known revision floor
  sourceReadAt/freshUntil
  semantics of price/currency/tier
  immutable/safe projection type

If cannot prove any required invariant:
  refuse legacy conversion -> source reload or safe error.
~~~

### 9.4. Stale grace không mặc định áp cho migration

Nếu application giữ một bản cũ quá `freshUntil` trong vùng retained stale, v2 chỉ được dùng nó khi **use case cho phép stale grace**, source lỗi thuộc loại được phép fallback, và `now < staleGraceUntil`. Không dùng grace để đi qua sự thiếu tương thích schema, quyền hoặc business semantics. Phải phân biệt *retention* của bytes với *permission to serve*.

## 10. Typed decoder: từ chối sai schema thay vì ghi giá trị mặc định

Một migration khó kiểm soát nếu mọi lỗi decode bị catch thành `null`, rồi `@Cacheable` ghi negative value hoặc API trả 404. Nên có **kết quả đọc có phân loại**:

~~~java
sealed interface CacheRead<T> {
    record Hit<T>(CacheEnvelope<T> value) implements CacheRead<T> {}
    record Miss<T>() implements CacheRead<T> {}
    record Unavailable<T>(Throwable cause) implements CacheRead<T> {}
    record Incompatible<T>(String reason) implements CacheRead<T> {}
    record Stale<T>() implements CacheRead<T> {}
}
~~~

`Hit` là value đã parse đúng, nhưng **caller vẫn phải kiểm expected scope/source revision** trước khi serve. `Incompatible` khác `Miss`: có bytes hiện diện nhưng không dùng được; metrics/alert phải nhìn thấy vì đó thường là một dấu hiệu rollout lỗi.

### 10.1. Java JSON codec example dùng schema marker rõ ràng

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;

record DisplayMoney(long amountMinor, String currency, boolean taxIncluded) {}
record ProductCardV2(String productId, String displayName,
                     DisplayMoney displayPrice, String displayBadge) {}

final class V2CardCodec {
    private final ObjectMapper mapper;

    V2CardCodec(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    CacheEnvelope<ProductCardV2> decode(String json) throws Exception {
        JsonNode root = mapper.readTree(json);
        if (root == null || root.path("schemaVersion").asInt(-1) != 2) {
            throw new IllegalArgumentException("Not product-card schema v2");
        }
        if (!"publicCard".equals(root.path("projection").asText())) {
            throw new IllegalArgumentException("Wrong cache projection");
        }
        String scope = root.path("scopeFingerprint").asText("");
        long revision = root.path("sourceRevision").asLong(-1);
        if (scope.isBlank() || revision < 0 || !root.hasNonNull("payload")) {
            throw new IllegalArgumentException("Missing required metadata");
        }

        ProductCardV2 payload =
            mapper.treeToValue(root.get("payload"), ProductCardV2.class);
        if (payload == null || payload.displayPrice() == null
                || payload.displayPrice().currency() == null
                || payload.displayPrice().currency().isBlank()) {
            throw new IllegalArgumentException("Invalid v2 product price");
        }

        return new CacheEnvelope<>(
            2, "publicCard", scope, revision,
            Instant.parse(root.path("sourceReadAt").asText()),
            Instant.parse(root.path("freshUntil").asText()),
            payload
        );
    }
}
~~~

Đây là ví dụ **kiểm tra các trường cốt lõi**, không phải một JSON schema validator đầy đủ: cần kiểm amount range, allowed currency, price-tier semantics, sourceReadAt ≤ freshUntil, business source revision và tenant scope. Cần cấu hình Jackson/DTO/validation phù hợp version; không bật polymorphic deserialization nguy hiểm đối với Redis bytes không đáng tin. Không deserialize cache bằng Java native serialization từ shared Redis khi không kiểm soát lớp/nguồn bytes.

### 10.2. Nguyên tắc xử lý lỗi codec

| Trường hợp | Điều nên làm | Điều không nên làm |
| --- | --- | --- |
| Không có Redis key | `Miss` → bounded source load | Trả 404 ngay |
| Redis timeout | `Unavailable` → fallback policy có hạn | Biến thành clean miss |
| JSON schema v1 xuất hiện ở v2 key | `Incompatible`, reject & instrument | Dùng default giá 0 |
| v2 thiếu required field | Reject, kiểm schema/producer | Trả object chưa hợp lệ |
| Scope mismatch | Security/correctness incident, không serve | Dùng stale grace |
| Có bytes v2 nhưng đã quá hạn | `Stale`; revalidate/fallback có điều kiện | Gia hạn TTL thêm lần nữa |
| Source authoritative NOT_FOUND | Result riêng, negative TTL nếu policy cho phép | Gộp với exception |

Một decode failure trong quá trình canary là **tín hiệu cần điều tra**, không phải lý do tự động xóa toàn bộ Redis keyspaces.

## 11. Ví dụ Spring Boot: cache regions theo schema, không trộn bytes

Spring `@Cacheable` chỉ mô tả việc cache method result theo một `CacheManager`. Nó **không tự thực hiện** migration, convert schema, two-tier coordination hay distributed invalidation. Cần phân biệt cấu hình **region/TTL** với code **typed codec/reader**.

### 11.1. RedisCacheManager có hai cache names rõ ràng

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
@EnableCaching
class CacheSchemaRolloutConfiguration {
    @Bean("cardRedisCacheManager")
    RedisCacheManager cardRedisCacheManager(
        RedisConnectionFactory connectionFactory
    ) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .entryTtl(Duration.ofSeconds(10));

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(Map.of(
                "productCardV1",
                defaults.entryTtl(Duration.ofSeconds(30)),
                "productCardV2",
                defaults.entryTtl(Duration.ofSeconds(20))
            ))
            .build();
    }
}
~~~

Đây là ví dụ **cache regions/TTL**. Cần cấu hình **type-safe value serializer** và key prefix/namespace rõ ràng cho phiên bản Spring Data Redis đang dùng; `defaultCacheConfig()` không có nghĩa đã thiết lập codec JSON v1/v2 an toàn. RedisCacheManager fixed `entryTtl` **không bảo đảm dynamic absolute freshness** của một converted value; nếu v2 cần per-entry remaining TTL và guarded publish, nên dùng một custom cache adapter hoặc per-entry expiry API được provider/version hỗ trợ.

### 11.2. Spring Cache annotation với cache name v2 riêng

~~~java
@Cacheable(
    cacheManager = "cardRedisCacheManager",
    cacheNames = "productCardV2",
    key = "@productCardKeys.keyV2(#scope, #productId)"
)
public PublicProductCardV2 publicCardV2(
    TrustedScope scope, String productId
) {
    return sourceReader.readPublicCardV2(scope, productId);
}
~~~

`TrustedScope`, `PublicProductCardV2`, `productCardKeys` và `sourceReader` là components giả định của ứng dụng. Đường này tránh v1/v2 chung **cache name** nhưng vẫn cần verify Redis physical prefix và bean/serialization config thực. Nó **không tự fallback v1**, không tự triển khai `CacheEnvelope` hoặc max source age. Nếu method được gọi bằng `this.publicCardV2(...)` trong cùng bean ở proxy mode, interceptor có thể bị bypass; verify through actual call path.

### 11.3. Bảo vệ authorization ngoài cached method

~~~text
Authenticated entry point:
    derive tenant/role from trusted identity
    perform required authorization
    then call scope-specific cache reader

Cache reader:
    build canonical key from verified scope
    validate value envelope schema/scope/freshUntil
    return immutable public projection only
~~~

Nếu một `@Cacheable` hit khiến method body có authorization check không chạy, schema migration có thể biến lỗi cũ thành leak khó phát hiện. Đây là **security gate**, không chỉ một test hiệu năng.

### 11.4. Caffeine L1 mới khi pod restart: ưu điểm và bẫy

Với Caffeine L1, một pod restart thường có cache empty nên không giữ **object Java cũ của chính process trước đó**. Nhưng pod v1 chưa restart vẫn chạy trong rollout; các pods có các bản local state khác nhau. Nếu bean Caffeine tên `productCard` giữ object v1 trong runtime rồi thay serializer/logic của cùng process bằng hot reload, vẫn phải xử lý tương thích runtime.

Với Spring managed cache:

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean("localV2CacheManager")
CaffeineCacheManager localV2CacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("productCardV2");
    manager.setCaffeine(
        Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(5))
            .recordStats()
    );
    return manager;
}
~~~

Ví dụ là **local TTL upper bound**, không phải proof source freshness. Trường hợp L1 nạp v2 từ Redis khi source còn 1 giây, serve path phải kiểm `freshUntil` ngay cả khi Caffeine `expireAfterWrite=5s` chưa hết.

### 11.5. Vì sao hai managers không tạo multi-level cache?

~~~text
@Cacheable(cacheManager="localV2CacheManager")
    -> Caffeine L1 only, unless loader explicitly asks Redis.

@Cacheable(cacheManager="cardRedisCacheManager")
    -> Redis L2 only, unless custom Cache adapter coordinates.
~~~

Chỉ có hai `CacheManager` beans không có nghĩa Spring Cache tự thực hiện `L1 → L2 → source`. Nếu dự án cần two-tier, xây **explicit orchestration hoặc composite Cache** với typed failure/freshness/serialization contract rồi test dưới cả hai versions. Không annotate cùng method theo nhiều manager rồi suy có atomic multi-tier invalidation.

## 12. Read-through v2 có phân loại lỗi: không biến decode error thành MISS

Đường đọc v2 canary nên tách các trạng thái: **v2 HIT hợp lệ**, **v2 MISS**, **v2 bytes không tương thích**, **Redis UNAVAILABLE**, **value quá hạn nguồn**, và (nếu cho phép) **v1 fallback convertible**.

### 12.1. Redis adapter minh họa bằng StringRedisTemplate

~~~java
import java.time.Clock;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisV2CardReader {
    private final StringRedisTemplate redis;
    private final V2CardCodec codec;
    private final Clock clock;

    RedisV2CardReader(
        StringRedisTemplate redis, V2CardCodec codec, Clock clock
    ) {
        this.redis = redis;
        this.codec = codec;
        this.clock = clock;
    }

    CacheRead<ProductCardV2> get(
        String key, String expectedScope
    ) {
        final String raw;
        try {
            raw = redis.opsForValue().get(key);
        } catch (DataAccessException ex) {
            return new CacheRead.Unavailable<>(ex);
        }
        if (raw == null) {
            return new CacheRead.Miss<>();
        }

        final CacheEnvelope<ProductCardV2> value;
        try {
            value = codec.decode(raw);
        } catch (Exception ex) {
            return new CacheRead.Incompatible<>("Invalid v2 value");
        }

        if (!expectedScope.equals(value.scopeFingerprint())) {
            return new CacheRead.Incompatible<>("Wrong scope");
        }
        if (!value.freshAt(clock.instant())) {
            return new CacheRead.Stale<>();
        }
        return new CacheRead.Hit<>(value);
    }
}
~~~

`CacheRead`/`V2CardCodec` là types ở các ví dụ trước. Caller phải xác định **revision floor**, tenant authorization, source read consistency và deadline. `Incompatible` do sai scope phải được instrument như **security/correctness signal** ưu tiên, không được im lặng convert thành `Miss`. Error classification của Redis driver cần được kiểm với thư viện/exception types thực; nếu Redis client có checked/unchecked exceptions khác, adapter phải phân loại đầy đủ. Không log raw payload nếu có dữ liệu nhạy cảm.

### 12.2. Luồng read-v2 có optional legacy fallback

~~~text
read(request):
    scope = trustedScopeFromAuthenticatedRequest
    assert caller authorization for source use case
    keyV2 = keyBuilder.v2(scope, productId)

    outcome = v2Cache.get(keyV2, scope)
    if outcome == HIT and revision >= requiredFloor:
        return immutable V2 projection

    if outcome == INCOMPATIBLE or scope mismatch:
        signal rollout/security mismatch; do not serve
        choose bounded source reload or safe error by policy

    if outcome == UNAVAILABLE:
        apply cache-provider failure policy, NOT clean miss

    if outcome == MISS or STALE:
        if legacyFallbackAllowed:
            read v1 ONLY if key scope is safe and known convertible
            convert preserving sourceRevision/sourceReadAt/freshUntil
            conditional publish v2 if still fresh
            return only if required revision/scope valid

        use single-flight + bounded source loader
        validate source revision and business rules
        conditional publish v2 with remaining source TTL
        return snapshot or source/domain error
~~~

Việc chuyển đổi legacy có thể **không hợp lệ** cho PriceCard v1→v2 nếu thiếu thông tin về `taxIncluded`. Khi đó flag `legacyFallbackAllowed=false` và source reload là đúng. Tránh đưa policy compatibility vào một `catch(Exception) { readV1(); }` mù quáng, vì lỗi Redis authentication/timeout/serialization có bản chất khác nhau.

### 12.3. Read repair phải có bảo vệ chống stale-fill

“Read repair” nghĩa là khi v2 miss và v1 value hợp lệ, service convert và ghi v2 để các lần sau hit. Nhưng nếu một `ProductPriceChanged` commit trong lúc convert, giá trị v2 vừa ghi có thể **lùi dữ liệu**. Cần conditional publish theo revision/generation biết từ source/event, hoặc re-read/revalidate trước khi publish; riêng việc `SET NX` cũng không đủ vì key mới có thể chưa tồn tại sau invalidation.

### 12.4. Không tái tạo thành công từ nguồn thất bại

Khi v2 source query timeout, không ghi:

~~~text
productCard:v2:... -> null / price=0 / NotFound
~~~

`NOT_FOUND` chỉ là kết quả từ nguồn xác nhận thật sự không tồn tại/không visible theo scope; nó cần negative TTL/invalidation riêng. App không được “tạo” bản v2 bằng default để che nguồn lỗi rồi làm tăng cache hit rate.

## 13. Mixed-version concurrency: read–invalidate–put và “last writer wins”

Versioned namespaces ngăn **nhầm bytes v1/v2** nhưng không tự giải quyết chuyện **ai ghi nguồn revision mới nhất**. Hai pods v2 (hoặc một v1 converter và một v2 source loader) vẫn có thể race trên cùng key.

### 13.1. Race điển hình

~~~text
T0  Pod A đọc DB revision=43, bắt đầu convert/publish v2.
T1  Pod B cập nhật DB revision=44, COMMIT + outbox event.
T2  Invalidation xử lý event rev44, xóa v1 và v2 keys.
T3  Pod A hoàn thành và SET v2 key bằng revision43.
T4  Các pods mới GET v2 rev43, dù rev44 đã commit.
~~~

Nếu không có guard, **last cache writer wins** bất kể source revision. TTL ngắn chỉ giới hạn thời gian sai, không đáp ứng read-after-write hoặc giá/quyền nhạy cảm.

### 13.2. Mô hình guard bằng generation và revision floor

~~~text
On beginLoad(K):
    capture generation G for canonical business identity K.

On committed domain event(K, sourceRevision=44):
    record monotonic revision floor >=44
    bump generation for both v1/v2 dependent regions
    invalidate current entries

On publish(snapshot rev43):
    atomically compare generation == G
      AND snapshot.sourceRevision >= current revision floor
      AND snapshot scope/schema valid
      AND now < snapshot.freshUntil
    if all true -> SET with bounded TTL
    else -> REJECT stale fill, bounded retry/revalidate
~~~

Atomic comparison/publish phải được thực hiện **ở đúng authority** cho cache tier. In-process `synchronized`/Caffeine compute có thể bảo vệ trong **một JVM**, không tự bảo vệ Redis L2 trên 8 pods. Redis Lua/server transaction có thể guard keys cùng hash slot, nhưng event floor cũng phải được cập nhật theo cơ chế atomic phù hợp. Một `GET floor` rồi `SET data` rời nhau không đủ.

### 13.3. Giới hạn của Redis revision floor

Redis replication/failover có thể mất một số writes chưa replicate; nếu **cả data key và version floor** đều nằm trong Redis không có consistency guarantee, hai thứ có thể cùng lùi. Strict read-after-write cần phiên bản **authoritative** từ DB/source, event stream với barrier đã duyệt hoặc một strong consistency protocol riêng. Không tuyên bố một Lua script đã tạo transaction chung giữa PostgreSQL commit và Redis failover.

### 13.4. Version floor không phải retention vô hạn

Nếu floor/generation metadata hết hạn sớm hơn những loaders đang chạy hoặc stale entries có thể publish lại, sẽ có rủi ro **ABA**: reader thấy generation giống giá trị cũ và chấp nhận put trễ. Thiết kế thời hạn floor ≥ max in-flight loader duration + retained cache lifetime/reconciliation window, hoặc dùng source-authoritative barrier thay cho ephemeral floor. Dọn floor keys có capacity budget, không leak metadata vô hạn.

### 13.5. Khi v1 và v2 cùng xuất hiện

Một `ProductChanged` event không chỉ cần invalidate v2: old pods vẫn có thể đọc v1 và trả giá cũ, đồng thời old workers tiếp tục fill v1. Trong overlap, event mapping cần **both active regions**, plus query dependencies và local Caffeine fanout. Khi contract v1 kết thúc, consumer/event schema mới mới có thể bỏ branch v1 sau khi xác nhận không còn readers.

### 13.6. Test race phải deterministic

Sử dụng `CountDownLatch`/barrier trong integration tests để dừng loader sau source read, commit update ở thread khác, áp invalidation, rồi resume loader. Assert:

- Pod A không publish stale v2.
- Pod B/old v1 reader không giữ value vượt policy.
- Retry bounded và tránh retry storm khi writers liên tục update.
- Logs/metrics ghi `rejected_stale_publish`, không coi đó là Redis failure.

## 14. Dual-write và rollback window: hiểu đúng hai bản sao

Dual-write thường được nhắc tới như phương pháp “đảm bảo rollback”, nhưng nó chỉ hỗ trợ rollback nếu **v1 projection còn có nghĩa, writer vẫn đọc source đáng tin và old code tương thích với source hiện tại**.

### 14.1. Một source snapshot, hai serializers

~~~text
SourceReadResult(P123, revision43)
  |-> serialize publicCard v1 (legacy semantics allowed)
  |     -> SET productCard:v1:... with remaining TTL
  |
  |-> serialize publicCard v2 (new semantics valid)
        -> SET productCard:v2:... with remaining TTL
~~~

Hai SET riêng không atomic với nhau. Nếu v1 ghi thành công và v2 thất bại, trạng thái cần được đánh dấu là **partial cache write**; nghiệp vụ vẫn dựa vào source, không rollback transaction dữ liệu chỉ vì một cache SET lỗi.

### 14.2. Bảng trạng thái dual-write

| Write v1 | Write v2 | Trạng thái | Xử lý |
| --- | --- | --- | --- |
| OK | OK | Hai cache copies sẵn có | Đo version/age và trả theo reader contract |
| OK | FAIL | Old reader có copy, new reader có thể MISS | Không serve sai v2; new reader bounded source reload |
| FAIL | OK | New reader có copy, old reader có thể MISS | Old reader bounded legacy source load |
| FAIL | FAIL | Cả hai có thể MISS | Không coi transaction committed là thất bại chỉ vì cache write, xử lý service degradation |
| REJECT stale | OK | Old side không nên publish revision cũ | Revision/generation guard; xem source/event state |
| OK | REJECT stale | New side không nên publish revision cũ | Không ép overwrite v2 sau một newer event |

Với một refresh/invalidator nhiều tiers, **dual-write không thay thế dual-invalidation**. Khi business change tác động một projection khác, cần cập nhật dependencies tương ứng.

### 14.3. Dual-write chỉ làm tăng tải nếu không cần

Giả sử mỗi value v1 serialized 700 bytes, v2 1.200 bytes. Với 200.000 keys mỗi schema:

\[
M_{\mathrm{payload}} \approx
200.000(700 + 1.200)
=380.000.000\text{ bytes}\approx362,4\text{ MiB}
\]

Đây mới là **payload size**, chưa gồm Redis key/object metadata, allocator/fragmentation, replication buffers, overhead, extra query/negative caches. Dual-write cũng tăng number of SETs và network bytes, có thể tăng replication lag. Quan sát Redis memory/evictions và source load cùng lúc.

### 14.4. Đừng suy rollback chỉ là đổi image

Nếu v2 đã thay source schema/business semantics khiến v1 source reader lỗi, rollback binary vẫn không đủ. Cần một **expand/contract source strategy** giữ old columns/API trong rollback window, hoặc xác nhận rollback yêu cầu một recovery procedure khác. Nếu v2 user-facing behavior mới chỉ có trong cache, phải bảo đảm nguồn có trạng thái nhất quán khi quay lại.

### 14.5. Các cấp rollback

1. **Tắt v2 reads**, giữ v2 writes nếu dark-mode hợp lý.
2. **Tắt v2 writes**, chuyển v2 pod về safe source path.
3. **Rollback canary binary** về v1, tiếp tục dùng v1 namespace.
4. **Tạm bypass cache** cho route lỗi để ưu tiên correctness; có source capacity protection.
5. **Sửa/khôi phục source** khi thay đổi source không tương thích, theo migration plan riêng.

Không phải tất cả flags được dùng cùng lúc. Đặt rõ **thứ tự ưu tiên theo loại lỗi**, quyền ai được thao tác và cách verify recovery. Một rollback có thể phải **cấm legacy read** nếu old cache thiếu tenant/scope hoặc chứa value unsafe — lúc ấy quay về v1 không còn là hành động an toàn.

## 15. Invalidation across v1/v2: xóa đúng keys và derived queries

Thời điểm deploy không tạo ra một nguồn chân lý mới: source DB vẫn là authority; event invalidation cần phản ánh **business change** độc lập với versioned cache storage.

### 15.1. Transaction và outbox

~~~text
DB transaction:
    UPDATE product revision=44
    INSERT outbox(ProductChanged, revision=44, changedFields=...)
    COMMIT

Relay after commit:
    publish domain event, handle retries/duplicates

Invalidation handler during overlap:
    invalidate productCard:v1:<affected scopes>
    invalidate productCard:v2:<affected scopes>
    invalidate queryPage:v1/v2 affected predicates/sorts
    fanout/revalidate local Caffeine L1 per pod
    record generation/revision floor
~~~

Không ghi cache value v2 trước DB commit rồi giả định source đã đổi: nếu DB rollback, cache có thể chứa data **chưa từng committed**. Outbox giúp tránh mất sự kiện giữa DB commit và publish ở lớp source nhưng **không tự làm Redis/Caffeine update trong một transaction**.

### 15.2. Sự kiện phải đủ thông tin để biết tất cả affected variants

Một `ProductPriceChanged` có thể ảnh hưởng:

- Display price theo currency/price tier.
- Search query pages sorted/filtered by price.
- Product cards ở category hay recommendation views.
- CDN/HTTP public cached response nếu route có shared caching.
- Negative/empty results nếu product mới trở nên visible.

Chỉ xóa `productCard:v1/v2:P123` có thể làm query top-20 page giữ thứ tự cũ khi P999 mới lọt vào top-20. **Query membership** phụ thuộc cả objects chưa xuất hiện trong cached page trước đó.

### 15.3. Thiết kế event dependency table

| Domain event | v1 active targets | v2 active targets | Những phạm vi cần chú ý |
| --- | --- | --- | --- |
| `ProductNameChanged` | v1 card, name-sorted queries | v2 card, name-sorted queries | Tenant/locale, filters |
| `PriceChanged` | v1 display-price, price queries | v2 Money, price queries | Currency/tier, promotions |
| `ProductHidden` | v1 cards, search/category pages | v2 cards, search/category pages | Authorization/visibility, no stale serve |
| `ProductCreated` | legacy negative lookup, query empty | v2 negative lookup, query empty | New item may enter previous result |
| `PricePolicyChanged` | generation/region | generation/region | Broad invalidation, source overload risk |
| `RoleRevoked` | old access/projection scope | new access/projection scope | Strong auth validation, no cached allow |

### 15.4. Event delivery tới pods cũ và mới

Redis Pub/Sub thông thường không lưu notifications cho pod offline. Redis Streams với **một consumer group chung** phân công messages giữa consumers thay vì đảm bảo mỗi pod đều nhận event. Nếu mọi Caffeine L1 đều phải invalidate, thiết kế topology broadcast/replay per pod hoặc trusted version check; sau reconnect, clear/mark untrusted nếu không bảo đảm đã xử lý mọi event.

Đo **sự sẵn sàng của consumer v1/v2**, event lag và missed events. Trong canary một v2 pod chỉ vừa restart có thể chỉ thấy v2 cache empty; nhưng một v1 pod cũ vẫn giữ local entries lâu và có thể phục vụ stale.

### 15.5. Semantic event version có thể cần expand riêng

Nếu v2 invalidator cần thêm `changedFields` hoặc `before/after category` mà old event producers chưa gửi, cần một **event-schema compatibility plan** song song với cache value migration. Không cho phép handler mặc định “không có changedFields nghĩa là không đổi gì”. Nếu thiếu metadata để invalidation targeted, có thể dùng conservative invalidation có bounded fanout hoặc dựa vào source versioning theo risk budget.

### 15.6. HTTP/CDN caching ở ngoài Redis cũng phải được phiên bản hóa

Nếu một public API đổi JSON schema v1→v2 nhưng CDN vẫn cache response theo **same URL** và không có content-negotiation/version/compatibility contract, old/new clients có thể nhận body không tương thích. Tách API response schema contract khỏi internal Redis cache schema. Dùng versioned API/media type hoặc backward-compatible response theo client contract khi cần; `Vary`/cache-control chỉ hỗ trợ chọn representation nếu cấu hình đúng. Purge CDN không tự purge browser copies đang fresh.

## 16. Negative caches, query pages và search index trong quá trình migration

Những regions không phải entity card thường bị bỏ sót vì không chứa `ProductCardV1` trực tiếp.

### 16.1. Negative cache là một value schema riêng

~~~text
v1 result:
    null (could mean no entity, error, or hidden value)

v2 result:
    Found(ProductCardV2)
    NotFound(authoritative, scope, sourceRevision, expiry)
    Unavailable(provider/source error; MUST NOT cache as NotFound)
~~~

Không migrate một legacy `null` không rõ nghĩa sang `NotFound` v2 rồi tăng negative TTL. Nếu source chưa xác nhận, v2 phải **source revalidate**. Một `ProductCreated`/visibility event có thể invalidate cached negative kết luận; key cũng phải đúng tenant/permission scope.

### 16.2. Query page key schema và payload schema thường thay cùng lúc

~~~text
queryPage:v1
    -> filtered product IDs in source ordering

queryPage:v2
    -> ordered IDs + cursor + totalCount + sourceIndexGeneration
~~~

Nếu v2 thêm cursor dựa trên một index generation mới, không thể convert một list v1 thành page v2 chỉ bằng cách thêm `totalCount=IDs.size()`: tổng kết quả có thể lớn hơn page size, sort criteria/index snapshot có thể khác. V2 cần source query hoặc một converter được **chứng minh đủ dữ kiện**.

### 16.3. Search index lag và source revision

Một v2 cache entry vừa load từ search index có thể vẫn phản ánh source revision cũ vì index lag; `freshUntil = now + TTL` không chứng minh source result đã hợp lệ. Đo `sourceIndexGeneration`, index lag hoặc revision floor theo contract. Trên checkout/permission paths, đừng tin query index/cache như source transaction authority.

### 16.4. Empty page vẫn có dependencies

Cached `[]` của query có thể sai sau khi product mới được tạo hoặc đổi price/visibility để vào filter. Nếu v2 đổi predicate normalization, v1 empty page không thể mang sang v2 mà không xác minh query identity. Trong mixed deployment, event invalidation phải bao phủ **cả những products chưa từng nằm trong cached result**.

### 16.5. Thêm field mới vào DTO có thể tăng value size và eviction

V2 card có thêm media, badges và offers → serialized bytes tăng, có thể làm Redis memory tăng và Caffeine heap/GC xấu đi. Không gộp “schema migration” với “payload enlargement” mà quên capacity model; đo `cache_value_bytes` histogram/sample và `evicted_keys` cùng API p99.

## 17. Versioned cache cold-start: tính tải nguồn trước khi chuyển traffic

Namespace v2 riêng tránh deserialize nhầm nhưng có một cái giá: **v2 hot set chưa tồn tại**, trong khi v1 hot set không thể tự làm ấm v2 nếu conversion bị cấm. Canary giúp giới hạn tác động, nhưng chỉ khi đội tính toán được **source load amplification**.

### 17.1. Mô hình đơn giản

Giả sử:

- `R = 1.000` eligible product-card reads/s; một key/request, không background refresh/retry/batching.
- Old v1 pods: `H1_old=80%`, `H2_old=90%` trên L1 misses.
- New v2 pods vừa bật: cả L1/L2 v2 đều cold, `H1_new=H2_new=0%`.
- `p` là phần traffic được gán cho v2 canary.

Đơn giản hóa:

\[
Q_{\text{source}}
\approx
R(1-p)(1-H1_{\text{old}})(1-H2_{\text{old}})
+ Rp(1-H1_{\text{new}})(1-H2_{\text{new}})
\]

Với `p=5%`:

\[
Q_{\text{source}}\approx
1.000\times0,95\times0,2\times0,1
+1.000\times0,05
=19+50=69\text{ loads/s}
\]

Baseline trước canary chỉ khoảng `20 loads/s`. Đổi v2 sang **25% traffic khi còn hoàn toàn cold**:

\[
Q_{\text{source}}\approx
1.000\times0,75\times0,02
+1.000\times0,25
=15+250=265\text{ loads/s}
\]

Nếu PostgreSQL chỉ có budget thêm cho tổng 120 source loads/s, việc tăng 25% ở thời điểm đó **không an toàn**. Con số là bài tính định hướng, chưa xét hot key skew, coalescing, query fanout hoặc source QPS từ workloads khác; quyết định phải dựa vào **actual source attempts/DB query count**.

### 17.2. Nếu dual-read v1 thật sự an toàn?

Giả sử new v2 reader dùng v1 cache legacy khi v2 miss và v1 L2 hit 90% trên relevant lookups; source load trong pha v2 cold **có thể thấp hơn đáng kể**. Nhưng phải đo thực:

- Bao nhiêu v1 hits có thể convert?
- Bao nhiêu legacy values thiếu required field?
- Conversion CPU/serialization cost có đẩy p99 lên cao?
- Conversion có giữ source freshness?
- Kết quả có được publish v2 với revision guard hay không?

Không tăng use of unsafe legacy cache chỉ để hạ `Q_source`: correctness luôn là gate trước load reduction.

### 17.3. Cache stampede trên hot keys

8 pods cùng miss ProductCard P123 sau namespace bump:

~~~text
Pod A...H -> v2 MISS
each pod 100 concurrent requests for P123
without coalescing:
  many source attempts (or retries) may pile up
~~~

Các cách bảo vệ:

- Per-key single-flight trong từng JVM với bounded wait.
- Khi cần, cross-pod coordination/coalescing được thiết kế có lease/fencing/deadline, **không coi local `@Cacheable(sync=true)` là distributed lock**.
- Source concurrency bulkhead, queue bound, timeout, retry budget, load shedding.
- Jitter expiration trong giới hạn **absolute source freshness**.
- Hot-key prewarming với rate limit và source query batch.
- Hạn chế rollout concurrency/traffic share cho tới khi hot set ấm.

### 17.4. Không prewarm toàn bộ keyspace vô điều kiện

Giả sử source có 500.000 products nhưng 5.000 keys chiếm 80% reads. Prewarm toàn bộ có thể khiến Redis/Caffeine giữ long-tail keys, làm hot keys bị evict và tăng DB QPS. Nếu business cho phép, ưu tiên hot working set có **candidate list hợp lệ** từ traffic aggregate, không lấy raw PII hoặc scan production keys tùy tiện.

### 17.5. Kế hoạch capacity cho cả v1 và v2

| Thành phần | Cần ước lượng |
| --- | --- |
| Redis v1 footprint | Old entries sống tới TTL, rollback retention |
| Redis v2 footprint | Projected payload bytes × hot/eligible entries + metadata |
| Redis replication | Extra writes/bytes khi dual-write, buffer/lag |
| Caffeine v1 per pod | Old binaries vẫn giữ local values |
| Caffeine v2 per pod | New immutable DTO size, `maximumWeight` nếu cần |
| DB/source | Cache cold misses, retries, batch sizes, connection pool limits |
| Query caches | Page size/cursor/count, v1/v2 snapshots, memory bloat |
| Event pipeline | Invalidation fanout cả regions/versions, retry/replay |

Chọn Redis `maxmemory-policy` theo workload; memory pressure có thể evict keys trước TTL, còn `noeviction` có thể làm cache writes lỗi. **Đừng coi 200.000 keys × payload bytes là toàn bộ memory**: tính overhead, fragmentation, Redis cluster/replication, heap headroom và peak coexistence.

## 18. Canary sequencing: nhận diện mixed-version state bằng timeline

Một rollout minh họa với 8 pods:

~~~text
09:00 8/8 pods v1, Redis v1 hot.
09:10 Deploy source expansion, all v1 still work.
09:20 1 pod v2 canary, v2 namespace empty.
09:25 V2 L1/L2 warm; DB QPS within budget.
09:40 2 pods v2; test v1 and v2 readers simultaneously.
10:00 4 pods v2; event fanout applies to both versions.
10:30 8 pods v2; no active v1 requests, but keep v1 keys.
Next day: review rollback window and dependent consumers.
Later: retire v1, allow TTL expiration, cleanup safely.
~~~

Đây chỉ là timeline **tham khảo**: canary 1/8 pod thường không có traffic share đúng bằng 12,5% nếu traffic routing/skew không đều; dùng actual `cohort traffic` theo logs/metrics. Không gán “một pod canary” với “đúng 5% requests” nếu ingress/HPA/affinity có thể làm lệch.

### 18.1. Coexistence invariant tại từng thời điểm

| Giai đoạn | v1 reader | v1 writer | v2 reader | v2 writer | Mục tiêu |
| --- | --- | --- | --- | --- | --- |
| Old-only | ON | ON | OFF | OFF | Baseline v1 |
| Canary | ON | ON | ON | ON | Key separation, no mixed bytes |
| Ramp | ON giảm dần | ON khi còn old pods | ON tăng dần | ON | Source budget/freshness/invalidation |
| All v2 + rollback window | Có thể standby | Có thể OFF hoặc transitional | ON | ON | Rollback vẫn hợp đồng |
| Post-contract | OFF | OFF | ON | ON | Không còn legacy dependencies |

Nếu dual-read/dual-write flags tồn tại, ghi thêm bảng **cấu hình flags theo cohort** và rule validation. Không lén bật legacy fallback trên một số v2 pods mà dashboard không thể phân biệt.

### 18.2. Cohort comparison phải công bằng

Canary traffic có thể khác baseline nếu:

- Một số tenants/regions được router gửi cố định vào v2.
- Hot keys tập trung vào một subset clients.
- v2 có feature flag làm response lớn hơn hoặc query nhiều hơn.
- v2 requests chủ yếu là search pages thay vì product-by-ID.

Vì vậy dashboard phải group theo **route/region/traffic class**, so p95/p99 và DB loads **trên cùng mixture**, hoặc làm canary có controlled assignment. Chỉ so tổng v1 vs v2 hit ratio không đủ để kết luận v2 tốt hay xấu.

### 18.3. Double-read tăng latency và Redis QPS

V2 MISS → GET v1 fallback có thể giảm DB loads nhưng làm tăng **Redis operations**. Nếu v1 GET timeout, không nên thực hiện nhiều retries cộng v2 retry rồi mới fallback DB: mọi thao tác cùng chia sẻ **end-to-end deadline**. Instrument số lần GET mỗi logical request và conditional legacy hit.

### 18.4. Không xoay traffic ngược lại và mong keys tự giống nhau

Trong blue/green, chuyển 100% traffic từ green v2 trở lại blue v1 chỉ an toàn nếu:

- Old application vẫn đọc được source và keys v1 hợp lệ.
- Data privacy/business contract vẫn như lúc blue chạy.
- Redis memory không làm v1 keys bị evict hàng loạt; nếu đã mất, source chịu cold load.
- Có metric/trace so v1 và v2 outputs theo cùng source revision/tenant scope.

Không “copy v2 bytes vào v1 key” để warm rollback: đó là chính kiểu sai tương thích đang được phòng tránh.

## 19. Dashboard migration: đừng chỉ so hit ratio

Một rollout có thể có v2 hit ratio thấp nhưng vẫn là trạng thái **cold-warmup dự kiến**. Ngược lại, v2 hit 99% trên các entry sai schema/tenant là lỗi nghiêm trọng. Dashboard cần tách **schema correctness**, **availability** và **capacity**.

### 19.1. Metric contract cho migration

Các tên dưới đây là **custom application metrics** gợi ý, không tự xuất hiện khi bật Spring Boot Actuator hoặc Redis `INFO`:

~~~text
cache_schema_read_total{region,reader_schema,value_schema,outcome}
cache_schema_write_total{region,writer_schema,outcome}
cache_migration_legacy_fallback_total{region,result}
cache_migration_conversion_total{region,outcome}
cache_migration_source_reload_total{region,cause}
cache_migration_rejected_publish_total{region,cause}
cache_migration_value_bytes_bucket{region,schema,le}
cache_migration_freshness_violation_total{region,schema}
cache_migration_scope_mismatch_total{region,schema}
cache_migration_revision_regression_total{region,schema}
cache_invalidation_lag_seconds_bucket{region,schema,le}
cache_access_total{region,tier,schema,result}
cache_loader_total{region,source,result}
~~~

**Hạn chế label cardinality:** `reader_schema`/`writer_schema` và `schema` lấy enum nhỏ như v1/v2; không dùng raw key, productId, userId, tenantId, JSON payload hoặc access token làm metric labels. Các build IDs/Pod IDs chỉ dùng trong drill-down có giới hạn, không chia mọi counter theo mỗi user.

### 19.2. Mười panel của trang canary

| Panel | Dấu hiệu cần đọc |
| --- | --- |
| 1. API p95/p99/error by cohort v1/v2 | User impact và traffic mix |
| 2. v1 vs v2 L1 hit, L2 conditional hit | Mức warm theo schema/tier |
| 3. Legacy fallback conversion success/reject | Có conversion thật sự an toàn không? |
| 4. Source reload/DB QPS/in-flight | Cold-start load budget |
| 5. Decode errors/incompatible value by writer/reader | Mixed bytes/config rollout lỗi |
| 6. Source age/freshUntil rejects/scope mismatches | Business correctness |
| 7. Redis used memory/evictions/commands by version where measured | Double footprint và dual-write |
| 8. Caffeine size/GC/evictions by cohort | L1 DTO enlargement |
| 9. Invalidation lag/revision rejected publish | Stale-fill và propagation |
| 10. Flag/namespace/deploy annotations | Biết mode nào đang chạy |

Nếu có CDN/API response schema thay đổi, thêm public response cache key/Vary/ETag và các client cohorts tương ứng.

### 19.3. Hit ratio theo schema là conditional statistic

V1 cache hit của old pods và v2 hit của new pods có **cohorts khác traffic volume**. Khi v2 cold, nên nhìn:

~~~text
v2 lookups/s
v2 L1 valid HIT/MISS
v2 L2 valid HIT/MISS/ERROR
v2 -> v1 fallback attempts/hit/reject
v2 -> source load attempts/s
API successful responses and p99
~~~

Đừng cộng v1 hit ratio với v2 hit ratio như hai fractions độc lập, hoặc dùng Redis server `keyspace_hits` làm hit rate v2 nếu Redis dùng chung namespace/services.

### 19.4. Đo converter semantics, không chỉ parse success

`conversion_total{outcome="success"}` chỉ có nghĩa decoder/transformer thực thi thành công. Cần source-probe trên dữ liệu giả hoặc sampled approved traffic để so **business equivalence**:

- Product price/currency/tier/tax semantics.
- Visibility/tenant scope/locale.
- Source revision và stale deadline.
- Query membership/sort order.

Một converter có thể luôn “success” nhờ default `taxIncluded=false` nhưng hoàn toàn sai yêu cầu giá hiển thị.

### 19.5. Alert theo nguyên nhân có thể hành động

Gợi ý:

- **Page/stop rollout** khi schema bytes sai chỗ, scope mismatch hoặc hard freshness violation trên đường nhạy cảm.
- **Hold traffic ramp** khi DB source concurrency/QPS vượt budget, API SLO burn, Redis memory/eviction pressure vượt plan.
- **Investigate** khi v2 conversion reject tăng hoặc legacy reads vẫn còn sau gate hợp đồng.
- **Warn** khi v1 footprint không giảm sau cutoff window, nhưng không tự xóa trước khi inventory xác minh.

Metric no-data hoặc exporter mất scrape cũng phải được theo dõi; không coi không có `decode_failure_total` là “không có lỗi” nếu meter chưa được instrument.

## 20. Điều kiện go/no-go và stop-the-line cho từng giai đoạn

Mỗi gate cần một **người chịu trách nhiệm** và acceptance evidence. Không nâng traffic chỉ theo cảm giác “lần GET đầu chạy tốt”.

### 20.1. Acceptance matrix

| Giai đoạn | Điều phải PASS | Khi nào HOLD/ABORT |
| --- | --- | --- |
| Before canary | Cross-version contract test v1/v2, source read compat, cache key split | v1 reader có thể thấy v2 bytes |
| First v2 reads | v2 decoder rejects malformed data, no wrong scope | Decode có silent defaults/cross-tenant reuse |
| First v2 writes | v2 namespace, TTL capped, observed source revision | Missing TTL, source age reset, stale-fill guard absent |
| Canary 1–5% | API p99/SLO, Redis QPS, DB inflight within budget | Source QPS forecast vượt budget, retries tăng |
| Ramp 25–50% | Stable v2 warmup, event invalidation cả versions | Query membership/freshness violation |
| 100% v2 | No active v1 reader in serving path, rollback still possible | Hidden v1 consumer/unknown writer |
| Before retire v1 | Confirm rollback window expired, old jobs gone | v1 still requested by standby/DR/batch |
| After cleanup | v1 namespace no longer used, memory recovers | Unexpected v1 writes or global purge incident |

### 20.2. Stop-the-line theo severity

**Nhóm A — correctness/security:** sai tenant, giá chốt, authorization, source revision floor, stale beyond hard contract. Ngừng ramp ngay, containment theo policy, rollback/bypass nếu an toàn; không chờ thêm “có đủ số lượng lỗi” trước khi xử lý.

**Nhóm B — availability/source risk:** Redis timeouts, DB pool saturation, p99 và error-budget burn tăng, retry amplification. Hold ramp, giảm canary hoặc bật bounded source protection, không purge-all.

**Nhóm C — cost/regression:** v2 footprint lớn hơn dự kiến, Redis evictions tăng, conversion CPU nóng, v1 keys còn tồn đọng sau cutoff. Có thể hold/tune trong working hours nếu SLO/correctness vẫn đạt, nhưng phải có kế hoạch owner.

### 20.3. Một cửa sổ quan sát có traffic tối thiểu

Giả sử canary nhận 3 requests trong 5 phút và 2 misses: hit ratio 33% không có độ tin cậy đủ để page; cần traffic floor và source probes. Ngược lại, **một lần confirmed cross-tenant response** là blocker dù sample nhỏ. Kết hợp cohort traffic volume, baseline theo route, deployment annotations và correctness probes.

### 20.4. Flag rollback phải có safe combination

Ví dụ:

~~~text
readV2=true, writeV2=true, legacyFallback=false
    -> New reader/repository only; safe when source healthy.

readV2=true, writeV2=true, legacyFallback=true
    -> Only when v1 conversion certified safe and guarded.

readV2=false, writeV2=false, legacyFallback=false
    -> Safe fallback mode to source (or old app path if allowed).
~~~

Trong code thật, mapping flags → handler phải có invariants và integration tests; không dựa vào default flags của một config server đang unavailable. Flag state changes phải được ghi vào deployment/incident annotations để biết **value được tạo bởi mode nào**.

## 21. Rollback và cleanup: làm sao quay lui mà không tái nhiễm cache?

Rollback một schema migration khác rollback code thông thường ở điểm **storage không quay ngược cùng binary**. Redis còn dữ liệu, TTL, versioned namespaces, event messages và L1 state của các pods chưa restart.

### 21.1. Ma trận rollback theo loại sự cố

| Lý do rollback | Phương án ưu tiên | Rủi ro cần kiểm |
| --- | --- | --- |
| v2 decode errors ở canary | Tắt v2 read/ramp, giữ hoặc bypass v2 keys | Nếu đọc v1 unsafe thì không chuyển ngược |
| v2 JSON semantic sai nhưng v1 hợp lệ | Revert v2 app, dùng v1 namespace đã được kiểm chứng | V1 source contract còn hoạt động? |
| v2 cold làm DB quá tải | Giảm canary share, source bulkhead, hot-key warm-up có hạn | Đừng purge v1/v2 toàn cụm |
| Redis memory vì v1+v2 coexist | Giảm/disable unnecessary dual-write, tune capacity | Không retire v1 khi còn old readers |
| Invalidation bỏ sót v2 | Targeted bypass/revalidate v2, sửa event mapping | Cả v1 và derived query caches có thể stale |
| v2 thay source schema khiến v1 app không đọc được | Dùng source-compatible rollback plan riêng | Binary revert đơn lẻ không đủ |
| Redis failover khiến v2 revision regress | Guard against trusted revision floor, source revalidation | Redis-only generation cũng có thể regress |
| Security/scope leak | Disable affected shared cache route, check authorization | Không dùng stale legacy fallback |

### 21.2. Quy tắc không dùng v2 bytes cho old readers

Khi rollback code:

~~~text
rollback target = old application image v1
Redis namespace v1 = old format only
Redis namespace v2 = remain isolated, expire later
L1 v2 pods = terminate/drain progressively
L1 v1 pods = fresh local cache or validated existing values
~~~

Không cần xóa v2 namespace chỉ để rollback v1 nếu nó cô lập hoàn toàn, TTL giới hạn và không có credentials/retention problem. Xóa v2 sớm có thể làm mất khả năng điều tra và gây nguồn lạnh khi lại rollout; nhưng nếu value v2 chứa dữ liệu không an toàn, containment/purge có thể là ưu tiên cao hơn.

### 21.3. Rollback traffic không được phá source budget

Nếu v1 keys đã expired hoặc bị evict do memory pressure khi v2 dual-write, quay 100% traffic về v1 có thể làm **cold miss storm**. Trước khi rollback rộng:

1. Ước lượng v1 hit/remaining footprint và source budget.
2. Áp source bulkhead/connection limits và bounded retry.
3. Dùng canary/rolling revert nếu incident không đòi immediate fail closed.
4. Theo dõi source QPS, p99/error rate và old readers’ schema decode.
5. Với security correctness issue, vẫn phải ưu tiên containment, kể cả khi tạm trả safe errors.

### 21.4. Cleanup có thể là một rollout mới

Sau khi G6 xác nhận không còn v1 consumers:

- Dừng v1 dual-write trước, đo `v1 writes/s=0`.
- Dừng v2 fallback read v1, đo `legacy_fallback_total` không còn tăng.
- Chờ `max legacy TTL + safety window` trong điều kiện không có source resets khiến v1 key tồn lâu hơn.
- Nếu cần delete v1 keys, dùng targeted/batched cleanup với rate limit và kiểm Redis Cluster/replication.
- Theo dõi memory recovered, Redis CPU, evictions và source load sau cleanup.
- Chỉ xóa old source fields/codecs sau khi rollback support được kết thúc chính thức.

Không áp công thức một TTL duy nhất nếu có perpetual hot `expireAfterAccess`, zero TTL/missing expiry, stale retained copies hoặc một writer còn sống. Khi đó phải có inventory/metrics để kết luận có thể cleanup.

### 21.5. Phân biệt “disable legacy read” và “delete legacy storage”

Hai hành động độc lập:

~~~text
readLegacy=false:
    v2 không được phép đọc v1 nữa.
    v1 keys có thể còn tồn tại để rollback.

deleteLegacyKeys=true:
    xóa storage, có thể làm rollback lạnh hoặc không khả thi.
~~~

Không gộp cả hai vào một feature flag duy nhất: một lỗi trong `legacyFallback` không nên tự động gây mass cache purge.

## 22. Bộ kiểm thử xuyên phiên bản: từ codec tới fault injection

Thử nghiệm phải chạy với **bản v1 và v2 thực**, chứ không chỉ build mới dùng cùng một copy của class v2 cho mọi test. Ở integration test, có thể chạy hai image/service fixtures trong môi trường cách ly, Redis test namespace/instance riêng và PostgreSQL test data; không dùng dữ liệu người dùng thật.

### 22.1. Test A — Old reader không thấy bytes v2

~~~text
Given old pod image v1, new pod image v2, shared test Redis.
When v2 writes productCard:v2:P123.
Then v1 reader only fetches productCard:v1:P123;
     no v1 value is overwritten by v2 bytes.
~~~

Kiểm **physical Redis key** mà cả hai app thực sự sử dụng; Spring `cacheNames` không là bằng chứng đủ nếu custom prefix đã override.

### 22.2. Test B — Old/new parser matrix

~~~text
v1 bytes -> v1 decoder: ACCEPT
v1 bytes -> v2 decoder: ACCEPT only via certified migration adapter;
                         otherwise REJECT
v2 bytes -> v2 decoder: ACCEPT
v2 bytes -> v1 decoder: NOT routed; reject if accidentally supplied
v2 bytes lacking required price/currency: REJECT
unknown schema marker: REJECT
~~~

Test bằng **captured schema fixtures giả** có field missing, null, unexpected enum, invalid currency, timezone/timestamp và numeric overflow; không ép parser permissive để pass.

### 22.3. Test C — Không reset `freshUntil` khi convert

~~~text
T0 Source snapshot v1: revision43, freshUntil=T0+30s.
T+25s New v2 reader reads v1 and converts.
Expected:
  v2.sourceReadAt == v1.sourceReadAt
  v2.sourceRevision == v1.sourceRevision
  v2.freshUntil == T0+30s
  v2 Redis TTL <= 5 seconds

T+31s v2 read:
  must not serve converted v2 as fresh
~~~

Test bằng fixed/fake clock thay vì sleep; nếu writer giữ value trong stale store, kiểm semantic grace riêng.

### 22.4. Test D — Identity/scope không trộn tenant và tier

~~~text
P123 for tenant42, VND, retail != P123 for tenant99, VND, retail
P123 for tenant42, VND, retail != P123 for tenant42, USD, retail
P123 for tenant42, VND, retail != P123 for tenant42, VND, partner

Warm v1 and v2 caches with two authorized test tenants.
Assert no wrong price/visibility or cross-tenant body is served.
~~~

Đây là **release blocker** nếu fail. V1 namespace thiếu tenant dimension phải bị cấm dual-read, không thể chữa bằng thêm `scopeFingerprint` sau khi dùng sai key.

### 22.5. Test E — Partial dual-write failures

~~~text
Inject:
    v1 SET succeeds, v2 SET fails
    v1 SET fails, v2 SET succeeds
    both SET fail
    one SET rejected because revision is stale

Expect:
    no source DB transaction rollback from mere cache write error,
    readers use valid own namespace or bounded source reload,
    errors/migration metrics show partial write outcome.
~~~

### 22.6. Test F — Source timeout không biến thành negative entry

~~~text
Source GET P999 returns UNAVAILABLE.
Reader must not record NotFound/price=0/empty ProductCard.
Source recovers; next request sees FOUND(P999) by policy.
~~~

Kiểm cả Redis timeout path, decode error path và DB timeout path để không có một `catch(Exception) -> Optional.empty()` ẩn.

### 22.7. Test G — read–invalidate–put race

~~~text
Loader reads rev43, pause before write v2.
Writer commits rev44; v1+v2 invalidation applied.
Loader resumes old rev43 put.
Assert guarded publish rejects old revision/generation.
New reader only serves a snapshot valid for required floor.
~~~

Dùng barrier/latch, không dựa vào timing may rủi. Kiểm Redis guard và Caffeine L1 riêng.

### 22.8. Test H — Một pod bỏ lỡ invalidation

~~~text
Pod A/B run v1; Pod C runs v2.
All hold P123 rev43.
Pod B temporarily disconnects event listener.
Writer commits rev44; event invalidates both namespaces.
Pod B reconnects.
Assert B clears/revalidates old L1 before serving rev43
       beyond its approved freshness/consistency deadline.
~~~

Đo event replay/liveness, không chỉ Redis `DEL`; Redis Pub/Sub không tự cung cấp missed-message replay.

### 22.9. Test I — Query page membership sau schema bump

~~~text
Old top-20 query page contains P101..P120.
Writer lowers price of P999 so P999 enters top-20.
Expected:
  v1/v2 active query pages invalidated/recomputed.
  Correct order/count/cursor for v2 source index policy.
~~~

Không chỉ evict ProductCard P999: cached list có thể không chứa ID đó từ trước.

### 22.10. Test J — Canary cold-start không vượt budget

~~~text
Baseline:
    1.000 reads/s, old cache warm, 20 source loads/s.

Canary:
    5% new v2 traffic, cache v2 empty.

Assert:
    source loads under approved capacity envelope;
    circuit breaker, single-flight and source bulkhead work;
    no unbounded DB queries/retries;
    API p99 and error budget within agreed rollout allowance.
~~~

Khi tăng 25%, test lại với real source pressure, không dựa vào 5% thành công để suy 25% luôn an toàn.

### 22.11. Test K — Hot key stampede xuyên 8 pods

~~~text
At same time, 8 pods miss productCard:v2:P123.
Send 100 concurrent requests to each pod in test.

Assert:
    per-pod duplicate loads coalesced when enabled;
    global source concurrency within allowed budget;
    bounded waiting and retry, no infinite spin;
    correctness not compromised by shared fallback.
~~~

Nếu dùng distributed lock, test lease expiry/fencing token và crash recovery. Không khẳng định một Redis mutex giúp PostgreSQL source result tự có version consistency.

### 22.12. Test L — Redis v1+v2 memory pressure

~~~text
Isolated Redis with bounded maxmemory and chosen policy.
Populate 200.000 synthetic v1 entries and v2 hot subset.

Measure:
    used_memory, evicted_keys, SET failures, replication impact,
    v1/v2 hit by region, source load and p99.
~~~

Test `noeviction` riêng: Redis có thể từ chối new SETs thay vì tăng eviction counter. Không dùng `FLUSHALL` ở shared Redis.

### 22.13. Test M — Redis failover/version floor regression

~~~text
DB source is revision44.
Redis primary received a v2 rev44 write.
Failover to a replica that may have older rev43 state.

Assert:
    v2 reader does not serve rev43 where strict source floor=44;
    metrics indicate revision regression/revalidation;
    Redis reconnect does not silently classify as Miss/NotFound.
~~~

Nếu strict consistency không có source revision floor, hãy ghi rõ **giới hạn thiết kế**; TTL ngắn chỉ cung cấp bounded staleness, không bảo đảm monotonic read.

### 22.14. Test N — Rollback khi v1 hot set đã bị evict

~~~text
Rollout v2 to 50%, v1 remains rollback-eligible.
Force capacity pressure in isolated Redis; some v1 keys evicted.
Rollback v2 pods to v1.

Assert:
    old readers still parse only v1 format;
    source load under budget / load shedding safe;
    no v2 bytes copied into v1 keys to force warmup.
~~~

### 22.15. Test O — Rollback source compatibility

~~~text
Source schema/read model already expanded for v2.
Launch old binary v1 against the expanded source.
Assert old required fields/API still available and correct.
If fields were contracted early, rollback must fail
the preflight and invoke separate recovery plan.
~~~

Đây là test **source expand–contract**, không chỉ cache serializer test.

### 22.16. Test P — Unobserved legacy consumers

~~~text
After all serving pods migrated, run legacy consumer fixture.
Detect any GET/SET under productCard:v1 namespace.

Assert:
    cleanup gate is blocked while unknown reader/writer exists.
    Inventory includes batch/DR/sidecar users of cache namespace.
~~~

Để instrument Redis accesses trong lab, dùng application counters/command tracing có kiểm soát; không bật `MONITOR` nặng và chứa dữ liệu nhạy cảm ở production như biện pháp mặc định.

### 22.17. Test Q — Feature flag combinations

~~~text
For each supported readV2/writeV2/legacyFallback mode:
    verify which cache namespace is read/written;
    verify source fallback and decoder/guard behavior;
    verify unsupported combinations fail validation at startup;
    verify flags changes appear in rollout annotations.
~~~

### 22.18. Test R — TTL expiry và no-data observability

~~~text
Let v1 keys expire after rollback window, or use
a test-only targeted cleanup of bounded key count.

Assert:
    Redis memory/eviction charts reflect cleanup safely;
    no v1 read/write counters increment afterward;
    source QPS stays in budget;
    missing metrics/scrape gaps are not treated as zero errors.
~~~

### 22.19. JUnit 5 mẫu: từ chối v1 và kiểm hạn độ mới

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class CacheSchemaContractTest {
    private final V2CardCodec codec = new V2CardCodec(
        new ObjectMapper()
    );

    @Test
    void v2DecoderRejectsLegacyBody() {
        String legacy = """
            {"schemaVersion":1,
             "productId":"P123",
             "priceMinor":1250000}
            """;
        assertThrows(IllegalArgumentException.class,
            () -> codec.decode(legacy));
    }

    @Test
    void migratedEntryMustNotExtendSourceFreshness() {
        Instant readAt = Instant.parse("2026-12-05T02:00:00Z");
        Instant deadline = readAt.plusSeconds(30);
        Clock clock = Clock.fixed(readAt.plusSeconds(25), ZoneOffset.UTC);
        CacheEnvelope<ProductCardV2> converted = new CacheEnvelope<>(
            2, "publicCard", "public:t42:vi:VND:retail", 43,
            readAt, deadline,
            new ProductCardV2("P123", "Ổ SSD 1 TB",
                new DisplayMoney(1250000, "VND", true), null)
        );

        assertEquals(Duration.ofSeconds(5),
            Duration.between(clock.instant(), converted.freshUntil()));
        assertTrue(converted.freshAt(clock.instant()));
        Clock afterDeadline =
            Clock.fixed(deadline.plusSeconds(1), ZoneOffset.UTC);
        assertFalse(converted.freshAt(afterDeadline.instant()));
    }
}
~~~

Các tests dùng types minh họa trong các mục trước và **không phải test Redis TTL thật**. Muốn xác minh physical TTL, cần integration test với Redis test instance, clock strategy và timeouts có bounds; muốn kiểm race phải có real Redis/scripts và source version barrier, không chỉ unit test DTO.

### 22.20. Lỗi mà test suite dễ bỏ quên

- Chỉ test JSON v2 bằng v2 parser, không dùng old binary.
- Chỉ test v2 fresh keys, không đọc legacy keys gần hết TTL.
- Chỉ test old/new với same tenant, bỏ currency/price tier.
- Chỉ test SET thành công, bỏ partial dual writes.
- Chỉ test event sau load, không tạo read–invalidate–put race.
- Chỉ test một pod, bỏ fanout/reconnect.
- Chỉ test entity key, bỏ query order/count và negative cache.
- Chỉ test API response lần đầu, bỏ warm cache HIT và rollback cold-start.
- Chỉ test `200`, không kiểm business value/scope/revision.
- Chỉ test Redis up, không test failover/replica lag/no-data.

## 23. Bài thực hành tổng hợp: rollout ProductCard v2 trên tám pods

### 23.1. Đề bài và constraints

Một team có:

- 8 Spring Boot pods cũ, dùng Caffeine L1 và Redis L2.
- PostgreSQL source of truth, outbox `ProductChanged` sau commit.
- 200.000 products; một tập hot keys thường xuyên được đọc.
- `ProductCardV1` lưu `priceMinor`/`currency`; `ProductCardV2` lưu `displayPrice{amountMinor,currency,taxIncluded}`.
- Redis v1 TTL 30 giây, v2 dự kiến TTL tối đa 20 giây, luôn giới hạn bởi source `freshUntil`.
- Traffic 1.000 eligible reads/s; source budget giả định **120 logical source loads/s**.
- Team yêu cầu rollback old release trong 24 giờ **nếu source reader v1 còn tương thích**.
- Tenants/price tiers phải cách ly; checkout/auth không dùng cached display price hay cached allow để ra quyết định.

Tất cả con số và dữ liệu là **giả định lab**, không phải profile production thực tế. Mục tiêu là bảo vệ đúng dữ liệu trong mixed-version deployment, không chỉ làm mới cache nhanh.

### Nhiệm vụ A — Inventory và compatibility matrix

Tạo bảng:

| Region | Key v1 | Key v2 | Value schema | Owner | Scope | Event dependency |
| --- | --- | --- | --- | --- | --- | --- |
| ProductCard | `productCard:v1:...` | `productCard:v2:...` | v1/v2 DTO | Catalog | Tenant/locale/currency/tier | ProductChanged |
| QueryPage | `queryPage:v1:...` | `queryPage:v2:...` | IDs → IDs/cursor/count | Search | Filters/sort/visibility | ProductCreated/PriceChanged |
| Negative lookup | Legacy nullable | Typed NotFound | Result type | Catalog | Tenant/visibility | ProductCreated/Hidden |
| Checkout/Authorization | BYPASS | BYPASS | Source decision | Security | Current user/transaction | Not cached approval |

Điền reader/writer services, Redis serializer, local Caffeine regions, TTL/`freshUntil` và source of truth. Lập ma trận `v1 writer/v1 reader`, `v1 writer/v2 reader`, `v2 writer/v1 reader`, `v2 writer/v2 reader` với kết quả **PASS/REJECT/CONVERTIBLE** và **lý do nghiệp vụ**.

### Nhiệm vụ B — Chọn chiến lược migration

Trả lời:

1. V2 có thể tự suy `taxIncluded` từ legacy `priceMinor` không? Nếu không, cấm legacy fallback và tải lại nguồn.
2. V2 nên dùng in-place overwrite hay versioned namespace? Vì sao?
3. V1 pods còn chạy có thể bị bắt đọc v2 bytes qua code path nào?
4. Có cần dual-write hay old pods vẫn tự duy trì v1 cache từ nguồn?
5. Khi bỏ v1 fallback, có cần xóa Redis v1 keys ngay không?
6. Nếu rollback v1 mất source field cũ, đổi image có đủ không?

Viết một **ADR một trang** với lựa chọn, trade-offs, failure budget, conversion contract và rollback decision.

### Nhiệm vụ C — Implement typed cache contracts

Dùng các types:

~~~text
ProductCardKey:
    trustedTenant, productId, locale, currency, priceTier

CacheEnvelope<T>:
    schemaVersion, projection, scopeFingerprint,
    sourceRevision, sourceReadAt, freshUntil, payload

CacheRead<T>:
    Hit, Miss, Unavailable, Incompatible, Stale
~~~

Yêu cầu:

- Version trong Redis key và v2 envelope.
- Typed v1/v2 DTOs và codecs, reject thiếu required data.
- Không bật untrusted polymorphic deserialization.
- Không ghi raw key/user/token vào metrics.
- Conversion nếu được phép giữ source revision/deadline và scope.
- Source error khác authoritative NotFound; không cache timeout thành empty.

### Nhiệm vụ D — Dựng Spring Boot configs có điều kiện

Tạo ít nhất hai cache regions rõ:

~~~text
productCardV1 -> legacy serializer, TTL/namespace v1
productCardV2 -> typed serializer, TTL/namespace v2
Caffeine L1 v2 -> immutable DTO, bounded maximumSize/weight
~~~

Kiểm runtime:

1. `@Cacheable(cacheNames=..., cacheManager=...)` chọn đúng bean và key.
2. Redis physical key prefixes thực sự khác nhau.
3. L1→L2 coordination là explicit, không suy từ hai CacheManagers.
4. Dynamic per-entry expiration tôn trọng `freshUntil`.
5. Old pods không có đường đọc v2 region.
6. Security check diễn ra trước cache hit trên authorized path.

### Nhiệm vụ E — Mô phỏng rolling deployment

Chạy trong **test environment**:

~~~text
G0: old-only v1 with warm hot set.
G1: deploy source expansion, run old contract tests.
G2: build v2 reader/writer + metrics + flags.
G3: 1/8 pod canary v2; keep v1 pods alive.
G4: 2/8, 4/8, then 8/8 v2 after acceptance gates.
G5: keep v1 keyspace until rollback window expires.
G6: disable legacy readers/writers and observe.
G7: cleanup with TTL/targeted bounded deletion.
~~~

Ghi tỷ lệ request **thực** tới v2 cohort; không cho rằng mỗi pod nhận bằng nhau nếu sticky sessions/HPA/routing weights khác.

### Nhiệm vụ F — Tính cold-source load và đặt guard

Với số giả định:

~~~text
R = 1.000 eligible reads/s
H1_old = 80%
H2_old = 90% (conditional on L1 miss)
H1_new = 0%, H2_new = 0% at cold start
DB source budget = 120 logical loads/s
~~~

Tính expected source load ở **5% và 25% canary**, giải thích vì sao 5% có thể vừa budget, còn 25% không. Sau khi v2 warm, đo hit/source loads thực trước khi tăng traffic. Thêm test **8 pods cùng miss hot P123**, đo single-flight, source active concurrency, retry budget, DB p99 và safe errors khi quá tải.

### Nhiệm vụ G — Kiểm invalidation và race

Domain writer cập nhật revision 43→44:

~~~text
BEGIN TRANSACTION
  UPDATE product to revision44
  INSERT outbox ProductPriceChanged(revision44)
COMMIT
~~~

Kiểm:

- Event consumer xóa/version-revalidate **v1 và v2 entity keys**.
- Search query page được invalidate khi price làm đổi membership/order.
- Caffeine L1 các pods cũ/mới không trông chờ chỉ một Redis DEL.
- Pod offline reconnect có recovery/reconciliation.
- Loader rev43 bắt đầu trước event nhưng put sau event phải bị guard từ chối.
- Redis failover không làm reader bỏ qua required source revision floor.

### Nhiệm vụ H — Những lỗi buộc canary dừng

Inject lần lượt:

~~~text
H1. V2 JSON thiếu required displayPrice.
H2. V1 JSON bị ghi vào v2 namespace.
H3. V1 cache key thiếu tenant scope.
H4. Redis timeout while canary cold.
H5. v1 write succeeds, v2 write fails.
H6. Redis maxmemory evicts hot v1 keys.
H7. v1 rollback image fails against expanded source.
H8. Some v1 consumer still reads legacy keys after cutoff.
H9. Invalidator clears v1 but misses v2 query pages.
H10. Prometheus metric missing; dashboard shows no data.
~~~

Phân loại **STOP NOW / HOLD RAMP / FOLLOW-UP** theo severity, chứng minh biện pháp với source/consumer load limits. Không coi v2 deploy thành công là PASS nếu có scope/freshness violation.

### Nhiệm vụ I — Thực hiện rollback trong lab

Sau khi 50% cohort chuyển v2:

1. Giả lập v2 decode bug: tắt new read/ramp; xác minh v1 namespace không chứa v2 bytes.
2. Thực hiện staged rollback khi source v1 vẫn compatible.
3. Giới hạn DB source load nếu v1 hot set đã bị eviction.
4. Chạy v1/v2 contract probes so correctness sau rollback.
5. Dừng v2 writes hoặc giữ dark-mode theo quyết định owner; không tự purge v2.
6. Ghi điều kiện khiến **rollback v1 bị cấm**: source incompatible, v1 key thiếu scope, security incident.

### Nhiệm vụ J — Checklist đầu ra

Một submission hoàn chỉnh gồm:

~~~text
1. Reader/writer compatibility matrix + payload fixtures.
2. Key + value contracts with trusted scope.
3. Migration strategy ADR and limitations.
4. G0–G7 rollout plan + flag/cohort configuration.
5. Source capacity calculation and warm-up controls.
6. Typed codec/cache adapter/Spring configuration.
7. Outbox dependencies and revision guards.
8. Dashboard: p99, DB QPS, schema rejects, stale/scope.
9. Cross-version tests A–R and fault timelines.
10. Rollback, cleanup and incident runbooks with owners.
~~~

**Tiêu chí đạt:** cùng một source revision, các pod v1/v2 chỉ phục vụ representation hợp schema/scope và business use case; canary không dồn tải quá budget; rollback và cleanup có bằng chứng để làm an toàn.

## 24. Runbook vận hành: chẩn đoán và xử lý migration khi đang có traffic

Một rollout schema có thể làm hỏng dữ liệu dù service health check vẫn xanh. Runbook cần **so sánh expected và actual theo cohort**, nêu cấp độ ảnh hưởng, containment và recovery gate, không chỉ yêu cầu operator “restart Redis”.

### 24.1. Bảng quyết định nhanh

| Triệu chứng | Giả thuyết ưu tiên | Bằng chứng | Hành động an toàn |
| --- | --- | --- | --- |
| Canary v2 decode error | v1 bytes rơi vào v2 key, serializer config sai | Key/codec schema markers, writer release | Hold canary, reject value, sửa prefix/serializer |
| V2 trả giá 0 hoặc sai currency | Missing field/default semantic hoặc wrong scope | V1/v2 payload fixtures, source price policy | Stop rollout, bypass unsafe cache, sửa projection |
| V2 hit thấp, L2 MISS và DB QPS cao | Namespace v2 cold | Per-schema hit/miss, source load, deploy markers | Giảm ramp, hot-key prewarm có hạn, source bulkhead |
| V2 hit thấp, L2 ERROR cao | Redis unavailable/client issue | Client timeout/error, Redis health | Không prewarm mù; dùng safe fallback và bảo vệ nguồn |
| V1/v2 values khác revision | Event lag, source replica lag, stale-fill | Source revision, event apply lag, guard rejection | Revalidate floor, fix event race/fanout |
| Redis `evicted_keys` tăng sau dual-write | Double footprint/memory pressure | Memory/bytes/SET rate, v1/v2 key counts | Giảm unnecessary dual writes, tune capacity |
| Một pod cũ trả data không giống pods mới | Mixed cohort, cache key/policy divergence | Pod release, L1 stats, source revision | Kiểm contract, scope/freshness, targeted invalidate |
| Rollback v1 đột nhiên lỗi DB | Source contract v1 bị contract sớm | Old image integration tests, schema deployment | Dừng rollback binary đơn lẻ, phục hồi source compat |
| V1 keys vẫn được ghi sau cutoff | Hidden batch/worker/DR consumer | Legacy write counters, inventory | Block cleanup, tìm owner và migrate consumer |
| Purge làm tăng 503 | Cold source overload/stampede | Source in-flight, DB pool, retry graph | Load shedding, bounded warm-up, tránh mass purge |

### 24.2. Từng bước kiểm tra trong vài phút đầu

**Bước 1 — Nhìn user/correctness trước.** Kiểm API p95/p99, success SLI, stale deadline violation, tenant/scope mismatch và source revision regression. Nếu có cross-tenant leak hoặc checkout price sai, ưu tiên disable affected cache path/fail closed theo policy, không chờ thêm canary samples.

**Bước 2 — Xác định những versions đang sống.** Ghi `pod image/build`, cache flags, namespace, source schema, rollout traffic fraction, batch/consumer versions. Nếu một old writer còn hoạt động, đừng cho rằng v1 đã retired chỉ vì ingress ngừng gửi traffic tới old web pods.

**Bước 3 — Tách clean MISS, UNAVAILABLE và INCOMPATIBLE.** Redis GET timeout không giống v2 key absent; v1 JSON ở v2 key không giống not-found. Mỗi outcome cần counters và fallback riêng.

**Bước 4 — So source, v1 và v2 snapshot.** Dùng một test fixture không nhạy cảm với same trusted scope:

~~~text
source: revision=44, price=... currency=VND
v1:     revision=44, wireSchema=1, freshUntil=...
v2:     revision=44, wireSchema=2, freshUntil=...
~~~

Nếu v2 khác semantic field, kiểm converter/source policy trước khi purge. Nếu source đã sai, cache chỉ khuếch đại value sai và sẽ tái nhiễm sau load.

**Bước 5 — Khoanh vùng tầng.** Redis v2 key đúng nhưng một pod v2 trả sai → kiểm Caffeine L1/local encoder. Redis L2 v2 key sai → kiểm writers/serializer/invalidation. CDN cached API schema khác → kiểm HTTP cache key/`Vary`/client contract.

**Bước 6 — Chọn containment, đo tác dụng phụ.** Tắt risky reads, dùng bounded source loader, targeted invalidate hoặc rollback nếu source v1 compatible. Đặt DB QPS/pool, Redis errors và p99 cạnh nhau; containment làm DB sập cũng là failure.

### 24.3. Schema mismatch ngay sau deploy

Nếu `cache_schema_read_total{outcome="incompatible"}` tăng:

1. Xác định **physical key** tương ứng trong **test/secure diagnostic path**, không log payload/tenant ID đại trà.
2. Kiểm producer version từ metadata và writer path.
3. Kiểm cache names, Redis key prefix, custom `RedisTemplate` và codec.
4. Phân biệt bytes v1 ở v2 namespace với v2 payload incomplete.
5. Hold rollout, reject incompatible entry, reload source theo budget.
6. Sửa code/flags/serialization, test old/new against Redis shared namespace.

Không bật permissive deserialization chỉ để biến dashboard đỏ thành xanh. Đặc biệt không bật Java native serialization hoặc polymorphic default typing trên dữ liệu không đáng tin để “cứ parse được”.

### 24.4. Canary lạnh làm source QPS vượt ngưỡng

1. Dừng ramp nhưng không tự purge old namespace.
2. So L1/L2 MISS với L2 ERROR.
3. Ước lượng source loads từ current cohort traffic **và đo actual attempts**.
4. Bật/bổ sung source bulkheads, bounded retry/backoff và coalescing.
5. Warm tập hot keys có limits, nếu business cho phép.
6. Tăng traffic từng giai đoạn chỉ khi source QPS/p99 và API SLO hồi phục ổn định.

Không biến một migration cache thành thao tác load-testing database production ngoài ngân sách đã duyệt.

### 24.5. Invalidation chậm hoặc stale-fill sau khi đã xử lý event

Nếu v2 rev43 xuất hiện lại sau event rev44:

- Check event time: commit, relay publish, L2 invalidated, per-pod L1 applied.
- Check loader start/end và source revision floor.
- Check conditional publish có atomic ở Redis hay chỉ `GET floor`/`SET value` rời rạc.
- Check Redis failover/revision regression.
- Check read-model/replica lag và derived query caches.
- Chọn source revalidation, temporary bypass và targeted invalidation; ghi test deterministic tạo lại race.

Đừng “fix” bằng tăng TTL để giảm số lần load. Điều đó có thể khiến stale value tồn tại lâu hơn.

### 24.6. Redis tăng memory khi giữ hai namespaces

- Đo value size sampling v1/v2, key count, memory fragmentation/overhead và evictions.
- Kiểm có dual-write không cần thiết hoặc legacy entries không expire.
- Kiểm Redis Cluster shard hotspots/replication impact.
- Nếu còn rollback window, không xóa v1 vô điều kiện; cân nhắc giảm v2 canary, tune capacity hoặc thiết kế store độc lập.
- Cleanup khi G6/G7 được phê duyệt, bounded SCAN/delete nếu thực sự cần, đo DB load sau tác động.

### 24.7. Rollback v1 không hoạt động

Nếu old binary parse source không còn được:

1. Dừng nỗ lực revert binary gây thêm lỗi.
2. Kiểm source expansion/contract stage và compatibility plan.
3. Xác định đường an toàn: v2 source reader + bypass v2 cache lỗi, hoặc khôi phục source contract theo migration recovery.
4. Bảo vệ dữ liệu: không chuyển v2 JSON vào v1 key chỉ để “làm cho old app hit”.
5. Ghi root cause: rollout đã contract source trước khi rollback window kết thúc.

### 24.8. Cách chứng minh phục hồi

Một incident về cache schema chỉ được coi đã phục hồi khi:

- API/correctness SLO đạt trong observation window đủ lớn.
- Không còn wrong schema, wrong scope hoặc unapproved stale serve trên probes và traffic có guard.
- Các old/new readers còn active đều chỉ nhận value hợp contract.
- Redis memory, evictions, source QPS/inflight và API p99 nằm trong budget.
- Domain invalidation/revision guard hoạt động với cả versions còn sống.
- Rollback hoặc tiếp tục rollout có owner và gate rõ; không có hidden consumer chưa đánh giá.
- Postmortem có regression tests, thay đổi flags/key schema và evidence timeline.

Một Redis `PING` thành công hoặc một screenshot GET sau purge **không đủ** để chứng minh migration đã an toàn.

## 25. Checklist release, nhầm lẫn thường gặp và câu hỏi tự kiểm tra

### 25.1. Checklist trước canary

| Phạm vi | Điều kiện PASS |
| --- | --- |
| **Source** | Expanded source schema/API vẫn phục vụ old binary đúng business semantics |
| **Inventory** | Liệt kê đủ readers/writers kể cả batch, jobs, DR/standby |
| **Version contract** | Phân biệt app release, value schema, key version, source revision, policy generation |
| **Reader matrix** | Old/new readers/writers có PASS/REJECT rõ cho mọi payload/version |
| **Keys** | v1/v2 namespaces tách biệt; tenant/currency/locale/tier là trusted scope |
| **Wire codec** | Typed JSON/binary schemas; từ chối missing/invalid fields thay vì defaults giả |
| **Security** | Authorization tại đúng boundary; private projection không rơi vào shared cache |
| **Freshness** | Absolute source `freshUntil` tồn tại và không reset khi conversion/L2→L1 |
| **Legacy conversion** | Có semantic proof hoặc flag tắt hoàn toàn; không suy currency/tax/default |
| **Failure result** | HIT/MISS/UNAVAILABLE/INCOMPATIBLE/STALE/NOT_FOUND phân biệt |
| **Cache writes** | TTL bounded; conditional revision/generation publish nếu có race |
| **Invalidation** | Outbox/events áp tới v1/v2, local pods và derived query/negative caches |
| **Capacity** | Peak double footprint Redis/Caffeine/replication, source QPS đã tính |
| **Stampede protection** | Local coalescing, optional cross-pod guard, bulkhead, deadline/retry budget |
| **Dashboard** | Decode rejects, scope/source revision, canary p99, per-version L1/L2 hit, DB QPS |
| **Gates** | Start/hold/abort conditions rõ, có traffic floor và correctness zero-tolerance |
| **Rollback** | Old image chạy với expanded source; v1 namespace được giữ tới hết rollback window |
| **Cleanup** | Không còn v1 consumers, legacy writes/reads = 0 trước khi retire; bounded deletion |
| **Tests** | 18 contract/failure tests A–R trong môi trường cách ly |
| **Ownership** | Migration owner, DB owner, Redis/SRE owner, on-call/runbook và approval |

### 25.2. Những nhầm lẫn thường gặp

1. **“Đổi DTO không ảnh hưởng Redis cache.”** Redis giữ bytes serialized từ những versions cũ.
2. **“Có field `schemaVersion` trong body là đủ.”** Old parser có thể lỗi trước khi nhận ra version; tách namespace cho breaking changes.
3. **“JSON thêm field luôn backward-compatible.”** Không nếu old reader/semantic/authorization không chịu được.
4. **“Cache value schema giống source revision.”** Một source revision có thể được biểu diễn bằng v1 và v2.
5. **“V2 nạp v1 rồi SET TTL đầy đủ là làm mới dữ liệu.”** Không; migration không gia hạn source freshness.
6. **“V2 key khác v1 thì canary chắc chắn an toàn.”** Không nếu DB quá tải, invalidation thiếu hoặc key scope sai.
7. **“Mọi legacy value đều chuyển đổi được.”** Không nếu v2 yêu cầu field mà v1 không biết.
8. **“Dual-write thành công một bên là transaction bị lỗi.”** Cache copies không phải source transaction; quản lý partial cache state.
9. **“Dual-write đảm bảo rollback.”** Chỉ khi v1 source reader, semantics và budget vẫn hỗ trợ rollback.
10. **“Redis DEL v1 sẽ xóa v2 và Caffeine mọi pod.”** Không; mỗi version/tier có lifecycle riêng.
11. **“Outbox làm Redis và DB trở thành một transaction.”** Không; vẫn có event lag, retry và stale-fill races.
12. **“`@Cacheable` có hai managers thì Spring tự có multi-tier cache.”** Không có implicit coordinator/version guard.
13. **“`@Cacheable(sync=true)` là distributed single-flight.”** Không; khả năng đồng bộ phụ thuộc provider và thường chỉ trong một process.
14. **“Redis GET timeout là cache MISS.”** Sai; timeout là UNAVAILABLE và phải có fallback budget.
15. **“Một `null` sau source error có thể cache thành NotFound.”** Không; negative caching cần authoritative result.
16. **“V2 cache hit 99% là migration thành công.”** Không nếu trả sai tiền tệ, quyền hoặc revision.
17. **“Canary 1 pod luôn có 12,5% traffic.”** Không nếu load balancing/cohorts/sticky sessions lệch.
18. **“Rollback chỉ là redeploy image cũ.”** Không nếu source đã contract hoặc keyspace cũ bị mất.
19. **“Có thể retire v1 khi web pods đều v2.”** Có thể còn batch/DR/other consumers.
20. **“Xóa old keys càng sớm càng tốt.”** Không nếu còn rollback window/old readers; cần evidence/capacity plan.
21. **“Tăng TTL sẽ giải quyết source overload do canary.”** Có thể vi phạm freshness; ưu tiên load controls/warm-up hợp đồng.
22. **“Một Redis failover không đổi logical data.”** Replication async có thể khiến cached state lùi revision; strict consistency cần source/version checks.

### 25.3. Câu hỏi tự kiểm tra

1. Phân biệt application release, cache payload schema, key namespace và source revision bằng một ví dụ ProductCard.
2. Trong rolling deployment, vì sao old reader không nên thấy v2 bytes ở v1 key?
3. Thêm optional field trong JSON khi nào có thể giữ nguyên key namespace?
4. Vì sao đổi `priceMinor` thành `displayPrice` có thể vừa phá wire format vừa phá business semantics?
5. Một key v1 thiếu tenant/price tier có thể được dual-read trong v2 bằng cách nào an toàn, nếu có?
6. Tại sao v2 converter không được tự điền `taxIncluded=false` khi không biết nguồn?
7. Với v1 `freshUntil=10:00:30`, convert lúc 10:00:25 thì Redis v2 TTL tối đa bao nhiêu?
8. `expireAfterWrite` trên Caffeine có bảo đảm absolute source freshness không?
9. Khi nào chọn namespace v2 + source reload thay vì dual-read v1?
10. Nếu v1 SET thành công nhưng v2 SET lỗi, ứng dụng nên xử lý source transaction ra sao?
11. Dual-write có thể làm Redis memory/replication và DB source load biến động như thế nào?
12. Outbox event sau commit phải invalidate những regions nào khi price đổi ảnh hưởng query order?
13. Vì sao chỉ invalidate các entity IDs có sẵn trong cached top-20 chưa đủ?
14. Race read–invalidate–put là gì, và guard phải nguyên tử ở điểm nào?
15. Redis floor/generation có thể lùi trong failover không; khi nào cần authoritative source barrier?
16. Các loại cache read outcomes nào phải tách khi dựng alert cho canary?
17. Với 1.000 reads/s, old H1=80%, H2=90%, new schema cold, 5% canary tạo khoảng bao nhiêu source loads/s?
18. Tại sao tăng 25% canary ngay khi v2 hot set còn lạnh có thể vượt source budget?
19. Một pod v2 có thể nhận phần trăm traffic khác với số pods chia trung bình không? Vì sao?
20. Những metrics nào chứng minh một v2 canary đang parse đúng nhưng **semantic data sai**?
21. Có thể dùng `CacheManager` bean thứ hai làm L1→L2 coordinator tự động không?
22. Vì sao một Redis DEL không tự xóa Caffeine L1 của các pods khác?
23. Negative cache nào không được chuyển từ v1 sang v2 khi v1 dùng ambiguous `null`?
24. Khi nào một rollback v1 phải bị chặn dù app image cũ vẫn deploy được?
25. Trước khi xóa namespace v1, cần bằng chứng nào về hidden consumers và rollback window?
26. Cần những fault tests nào để phát hiện v1/v2 byte mixing, stale-fill, pod offline và Redis failover?
27. Nếu v2 cache có hit ratio cao nhưng DB QPS vẫn tăng, những nguyên nhân nào cần kiểm?
28. Vì sao một cleanup mass purge có thể trở thành incident độc lập với schema migration?
29. Những hành động nào nên làm trước khi tiếp tục ramp sau một hard freshness violation?
30. Tóm tắt một rollout thành công qua các gates G0–G7 bằng evidence thay vì cảm tính.

### 25.4. Kết luận

**Triển khai từng phần khi lược đồ giá trị cache thay đổi** là một bài toán tương thích phân tán, không chỉ là chỉnh sửa class Java. Khi pods v1 và v2 cùng tồn tại, mỗi reader phải chỉ nhận **schema/representation đúng scope**, mỗi converter phải bảo toàn **source revision và absolute freshness**, mỗi writer phải tránh **stale-fill sau invalidation**, và mỗi stage phải có ngân sách để không gây **cache stampede** hoặc Redis memory pressure.

Chiến lược thực tế thường bắt đầu bằng **inventory + compatibility matrix**, sau đó **expand nguồn**, dùng **versioned namespaces** cho breaking changes, canary bằng các gates SLO/correctness, **dual-read/dual-write chỉ khi hợp đồng cho phép**, giữ v1 trong rollback window rồi **contract/cleanup** có bằng chứng. Spring Cache, Caffeine và Redis cung cấp những cơ chế lưu trữ, TTL, eviction và instrumentation; chúng không tự đảm bảo semantic migration hoặc distributed consistency.

Đối với **DATA_CACHING**, một rollout hoàn thành khi hệ thống **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng** ở cả ba giai đoạn **trước, trong và sau khi nhiều phiên bản cùng hoạt động**. Hãy đo user impact, source pressure, schema rejects, scope/freshness, invalidation và khả năng rollback thực tế; chỉ retire bản cũ khi mọi consumers đã được xác nhận chuyển đổi.
