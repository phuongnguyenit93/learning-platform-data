# Xử lý thay đổi định dạng cache, khóa cache và thời hạn dữ liệu

> **Chương:** Tương thích phiên bản  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt version của ứng dụng, version định dạng value trong cache và version của cache key.
2. Nhận diện lỗi khi Pod phiên bản cũ và mới cùng đọc/ghi một cache namespace.
3. Thiết kế cache key có namespace, tenant, scope và dimension đủ để tránh collision hoặc rò rỉ dữ liệu.
4. Chọn chiến lược chuyển đổi định dạng: đọc tương thích, dual-read, dual-write có kiểm soát, namespace mới hoặc cold-cache migration.
5. Xác định TTL, max staleness, eviction và thời điểm an toàn để xóa định dạng/key cũ.
6. Lập kế hoạch invalidation, rollback và xử lý cache stampede trong lúc rollout.
7. Kiểm thử tính tương thích của cache qua Rolling Update, Blue-Green và Canary.

## 1. Vì sao thay đổi cache có thể làm hỏng rollout?

Cache thường được xem là dữ liệu tạm, nhưng nhiều hệ thống phụ thuộc vào nó để giảm tải database, giữ session, lưu kết quả tính toán, chống duplicate hoặc đồng bộ trạng thái giữa các service. Khi ứng dụng thay đổi cách serialize value, cấu trúc object, cache key hoặc TTL, các phiên bản cũ và mới có thể không còn hiểu cùng một dữ liệu.

Ví dụ một API catalog đang lưu value:

`catalog:product:42` → JSON gồm `id`, `name`, `price_cents`.

Phiên bản mới thay đổi thành:

`catalog:product:42` → JSON gồm `product_id`, `title`, `price`, `currency`.

Trong Rolling Update, Pod cũ và mới có thể cùng đọc/ghi key đó. Pod mới ghi cấu trúc mới; Pod cũ vẫn cố đọc trường name và price_cents. Hậu quả có thể là:

- Deserialize lỗi hoặc trả giá trị null.
- Giá tiền bị hiểu sai đơn vị.
- Cache entry bị ghi đè qua lại giữa hai format.
- Một phiên bản liên tục miss cache vì key đã đổi.
- Invalidation không xóa hết key cũ.
- Dữ liệu cũ tồn tại lâu hơn thời gian rollback.
- Cache miss đồng loạt làm database quá tải.

**Cache là một hợp đồng giữa các phiên bản đang chạy.** Cần kiểm tra đồng thời ba phần: key, value format và expiration policy. Chỉ đổi serializer mà không đổi key namespace có thể khiến hai phiên bản ghi đè dữ liệu của nhau; chỉ đổi key mà không tính TTL có thể khiến dữ liệu cũ vẫn tồn tại ngoài dự kiến.

## 2. Phân biệt ba loại version

### 2.1. Application version

Version của ứng dụng định danh binary/image hoặc release đang chạy, ví dụ `catalog-api:v2.8.0`. Nó thay đổi khi phát hành code hoặc dependency.

Application version không tự cho biết cache value đang dùng format nào. Hai application version khác nhau có thể cùng đọc một cache schema; một application version cũng có thể hỗ trợ nhiều schema.

### 2.2. Cache key version

Key version là namespace hoặc prefix dùng để phân biệt nhóm key có semantics khác nhau.

Ví dụ:

`catalog:v1:product:42`  
`catalog:v2:product:42`

Key version giúp tách biệt entry cũ và mới khi cấu trúc, ý nghĩa hoặc dimension của key thay đổi. Nó tránh việc code mới đọc nhầm value cũ nếu value format không tương thích.

### 2.3. Cache value schema version

Value schema version mô tả cấu trúc dữ liệu được serialize bên trong entry.

Ví dụ:

```json
{
  "schema_version": 2,
  "product_id": "42",
  "title": "Keyboard",
  "price": {
    "amount_minor": 1250000,
    "currency": "VND"
  }
}
```

Schema version có thể nằm trong payload, envelope hoặc metadata riêng. Nó giúp reader xác định cách decode. Tuy nhiên, schema marker không tự tạo ra compatibility; code vẫn phải có decoder tương ứng.

### 2.4. Vì sao phải quản lý riêng?

| Loại version | Thay đổi khi nào? | Câu hỏi cần trả lời |
|---|---|---|
| Application version | Code/image được phát hành | Instance nào đang chạy code nào? |
| Cache key version | Namespace hoặc ý nghĩa key thay đổi | Hai phiên bản có ghi vào cùng một key không? |
| Cache value schema version | Cấu trúc/kiểu dữ liệu value thay đổi | Reader có decode được payload hiện tại không? |

Một release có thể giữ nguyên key version nhưng nâng value schema nếu reader tương thích ngược và việc ghi đè an toàn. Ngược lại, có thể cần đổi key version dù JSON schema gần như không đổi, chẳng hạn khi semantics của key bổ sung currency hoặc tenant scope.

## 3. Thiết kế cache key ổn định và an toàn

### 3.1. Key phải chứa đủ dimension ảnh hưởng kết quả

Cache key cần đại diện cho mọi input có thể làm thay đổi kết quả. Với dữ liệu catalog, các dimension có thể gồm:

- Tenant hoặc organization.
- Product ID.
- Locale/ngôn ngữ.
- Currency.
- Region hoặc market.
- User permission/visibility scope nếu kết quả phụ thuộc quyền.
- API/query version nếu semantics thay đổi.
- Feature variant nếu output phụ thuộc feature flag.

Ví dụ key thiếu tenant:

`product:42`

Nếu product ID chỉ unique trong từng tenant, key này có thể trả dữ liệu tenant A cho tenant B. Key đầy đủ hơn:

`catalog:v2:tenant:acme:product:42:locale:vi-VN:currency:VND`

Không đưa toàn bộ query string tùy ý vào key mà không canonicalize. Thứ tự query parameter khác nhau có thể tạo nhiều key cho cùng một kết quả; ngược lại, bỏ một dimension quan trọng có thể tạo collision logic.

### 3.2. Canonicalization

Trước khi hash hoặc ghép dimension, chuẩn hóa input:

- Chuẩn hóa chữ hoa/thường theo semantics.
- Sắp xếp query parameters nếu thứ tự không có ý nghĩa.
- Chuẩn hóa số, đơn vị, timezone và locale.
- Phân biệt giá trị thiếu với giá trị mặc định.
- Chuẩn hóa null/empty nếu chúng có ý nghĩa khác nhau.
- Chỉ đưa vào key những trường thực sự ảnh hưởng output.

Ví dụ hai request:

`?sort=price&region=vn`  
`?region=vn&sort=price`

Nếu thứ tự không có ý nghĩa, chúng nên tạo cùng cache key sau canonicalization.

### 3.3. Không để lộ dữ liệu nhạy cảm trong key

Không đưa email, số điện thoại, access token hoặc thông tin cá nhân trực tiếp vào cache key nếu không cần thiết. Log key có thể vô tình làm lộ dữ liệu.

Nếu cần phân biệt theo identity, dùng ID nội bộ hoặc hash có kiểm soát. Hash không phải biện pháp mã hóa và vẫn có thể bị dò nếu input có miền giá trị nhỏ; không dùng nó để thay thế quyền truy cập.

### 3.4. Namespace theo môi trường và service

Các môi trường dev, staging và production không nên vô tình dùng chung namespace cache. Có thể dùng prefix:

`prod:catalog:v2:tenant:...`  
`staging:catalog:v2:tenant:...`

Với cache dùng chung nhiều service, thêm service/domain prefix để tránh collision:

`prod:catalog-api:v2:product:42`  
`prod:pricing:v1:product:42`

Không dùng tên môi trường làm cơ chế bảo mật duy nhất. Phân tách network, credential và ACL vẫn cần thiết.

### 3.5. Key version nên thay đổi khi semantics thay đổi

Đổi key version khi:

- Value format không tương thích với reader cũ.
- Key bổ sung dimension mới như tenant, currency hoặc permission scope.
- Cùng một key trước đây đại diện cho dữ liệu khác về semantics.
- Cách tính kết quả thay đổi khiến entry cũ không còn đúng.
- Cần tách cohort Canary khỏi stable để tránh cache contamination.
- Muốn chuyển dần sang namespace mới mà không ghi đè namespace cũ.

Không nhất thiết tăng key version chỉ vì mọi lần deploy. Version key phản ánh hợp đồng cache, không phải số lần build.

## 4. Thiết kế value format có khả năng tiến hóa

### 4.1. Ưu tiên thay đổi tương thích

Một format có khả năng tiến hóa nên ưu tiên:

- Thêm field optional với default rõ ràng.
- Reader bỏ qua field không biết nếu serialization format cho phép.
- Giữ nguyên ý nghĩa và đơn vị của field hiện hữu.
- Không tái sử dụng tên field cũ cho ý nghĩa mới.
- Không đổi kiểu dữ liệu đột ngột.
- Có schema/version marker nếu nhiều format cùng tồn tại.
- Có decoder cho các version còn nằm trong cửa sổ hỗ trợ.

Ví dụ, thêm `currency` là thay đổi có thể tương thích nếu reader cũ bỏ qua field này và `price_cents` vẫn giữ nguyên ý nghĩa. Đổi `price_cents` thành `price` nhưng đổi đơn vị từ minor unit sang decimal currency là thay đổi semantics; cần migration hoặc namespace mới.

### 4.2. Dùng envelope cho cache value

Có thể bọc payload bằng metadata:

```json
{
  "schema_version": 2,
  "created_at": "2026-11-30T10:15:00Z",
  "source_version": "catalog-api-2.8.0",
  "payload": {
    "product_id": "42",
    "title": "Keyboard",
    "price": {
      "amount_minor": 1250000,
      "currency": "VND"
    }
  }
}
```

Envelope giúp quan sát version, thời điểm tạo và nguồn dữ liệu. Không cần đưa mọi metadata vào từng entry nếu chi phí lớn; chọn thông tin cần thiết để debug và migration.

Timestamp trong payload không thay thế TTL của cache engine. TTL quyết định entry bị expire/evict theo cơ chế lưu trữ; created_at chỉ là metadata để ứng dụng đánh giá tuổi dữ liệu hoặc freshness.

### 4.3. Deserialize phải kiểm tra version

Reader nên:

1. Parse envelope.
2. Kiểm tra schema version.
3. Chọn decoder tương ứng.
4. Validate field bắt buộc, range và đơn vị.
5. Từ chối payload không hợp lệ.
6. Ghi metric/log theo lý do decode fail.
7. Xử lý cache miss/rebuild theo policy.

Không nên catch mọi exception rồi trả object rỗng như thể cache hợp lệ. Cách đó che giấu incompatibility và có thể đưa dữ liệu sai vào nghiệp vụ.

### 4.4. Compression và serializer cũng là format

Thay đổi cache format không chỉ là đổi JSON field. Cần tính cả:

- JSON, MessagePack, Protobuf, Avro hoặc serializer riêng.
- Compression algorithm và header.
- Character encoding.
- Endianness/number representation nếu dùng binary format.
- Encryption envelope và key rotation.
- Null handling, enum encoding và timestamp precision.

Nếu code mới không thể decode payload cũ, cần giữ decoder cũ trong thời gian cần thiết hoặc tách namespace.

## 5. Chiến lược chuyển đổi cache format

Không có một chiến lược phù hợp cho mọi trường hợp. Chọn theo khả năng tương thích, dung lượng cache, chi phí rebuild và mức độ quan trọng của cache hit.

### 5.1. Reader mới đọc được cả format cũ và mới

Đây thường là cách chuyển đổi ít gián đoạn khi có thể duy trì tương thích.

Trình tự:

1. Phát hành reader có thể decode v1 và v2.
2. Giữ writer ở format v1 trong lúc reader mới lan rộng.
3. Xác nhận toàn bộ instance cần thiết đã hỗ trợ cả hai.
4. Chuyển writer sang v2.
5. Theo dõi decode error và cache hit.
6. Chỉ bỏ decoder v1 sau khi không còn entry v1 và hết cửa sổ rollback.

Ưu điểm là không cần xóa cache ngay. Hạn chế là code phải duy trì nhiều decoder trong một khoảng thời gian.

### 5.2. Dual-read: đọc mới trước, fallback sang cũ

Khi key namespace thay đổi, reader có thể ưu tiên key mới rồi fallback key cũ:

```text
value = cache.get(new_key)

if value is missing:
    legacy_value = cache.get(old_key)
    if legacy_value is valid:
        value = convert_legacy_to_new(legacy_value)
        cache.set(new_key, value, ttl = new_ttl)

if value is missing:
    value = load_from_source_of_truth()
    cache.set(new_key, encode_v2(value), ttl = new_ttl)
```

Cần chú ý:

- Chỉ fallback sang old key nếu old format vẫn được hiểu và semantics còn đúng.
- Không ghi new key từ legacy value nếu conversion không đầy đủ hoặc thiếu dimension.
- Đặt TTL cho new key theo freshness của source, không tự gia hạn vô hạn dữ liệu cũ.
- Theo dõi tỷ lệ hit new key, fallback old key và rebuild.
- Có kế hoạch dừng đọc old key sau khi migration hoàn tất.

### 5.3. Dual-write: ghi cả key cũ và mới

Dual-write có thể cần thiết khi old và new application instances cùng chạy trong Rolling Update:

- New writer ghi format mới cho reader mới.
- Đồng thời duy trì old key/format để reader cũ vẫn hoạt động.

Tuy nhiên, dual-write có rủi ro:

- Hai lần ghi không nguyên tử; một lần thành công, một lần thất bại.
- Hai format có thể chứa giá trị khác nhau.
- Invalidation chỉ xóa một namespace.
- Tăng write amplification và chi phí cache.
- Old writer có thể ghi đè dữ liệu cũ sau new writer.
- Retry có thể đảo thứ tự cập nhật.

Chỉ dual-write khi có quy tắc xác định nguồn chân lý, thứ tự ghi, xử lý partial failure và idempotency. Nếu cache chỉ là bản sao có thể rebuild, thường có thể tránh dual-write bằng reader tương thích và namespace mới.

### 5.4. Namespace mới và cold cache

Nếu format mới không tương thích và việc convert không đáng tin cậy, tạo key namespace mới:

`catalog:v1:product:42`  
`catalog:v2:product:42`

Code mới chỉ đọc/ghi v2; code cũ tiếp tục dùng v1 trong thời gian coexistence. Cache v2 sẽ cold lúc đầu, nên cần:

- Ước lượng database capacity cho cache miss.
- Warm-up theo batch có rate limit.
- Jitter TTL để tránh expiration đồng loạt.
- Theo dõi hit ratio, source latency và queue backlog.
- Không xóa v1 cho đến khi không còn reader cũ và rollback window kết thúc.

Namespace mới giảm nguy cơ đọc nhầm format nhưng không tự giải quyết quá tải do cold cache.

### 5.5. Chọn chiến lược

| Điều kiện | Chiến lược phù hợp | Rủi ro chính |
|---|---|---|
| Format mới tương thích ngược | Reader mới hỗ trợ v1/v2, chuyển writer sau | Duy trì nhiều decoder |
| Key thay đổi, conversion rõ ràng | Dual-read và backfill on-read | Tăng latency ở lần fallback |
| Old reader vẫn cần dữ liệu trong rollout | Dual-write có kiểm soát hoặc giữ old namespace | Partial write và stale overwrite |
| Format không thể chuyển đổi an toàn | Namespace mới, cold cache | Cache miss và tải source |
| Cache có thể rebuild nhanh | Xóa/đổi namespace có kế hoạch | Stampede và tăng tải database |
| Cache chứa session hoặc workflow state | Migration tương thích, không flush tùy tiện | Mất session hoặc trạng thái nghiệp vụ |

## 6. TTL, freshness và thời hạn hỗ trợ format

### 6.1. TTL không chỉ là con số để giảm dung lượng

TTL (time to live) là thời gian một cache entry được phép tồn tại trước khi hết hạn theo cache engine. TTL ảnh hưởng:

- Độ mới của dữ liệu.
- Tỷ lệ cache hit.
- Tải lên database hoặc upstream.
- Thời gian entry format cũ còn tồn tại.
- Thời gian cần duy trì decoder cũ.
- Khả năng rollback.

TTL không nhất thiết đảm bảo dữ liệu chính xác đến từng giây. Một entry có thể bị xóa sớm do eviction; cũng có thể tồn tại lâu hơn mong muốn nếu ứng dụng refresh TTL mỗi lần đọc.

### 6.2. Phân biệt TTL, freshness và max staleness

- **TTL:** thời hạn cache engine giữ entry.
- **Freshness window:** thời gian ứng dụng coi dữ liệu là đủ mới để dùng.
- **Max staleness:** tuổi dữ liệu cũ tối đa có thể chấp nhận trước khi phải refresh hoặc từ chối.
- **Refresh interval:** tần suất ứng dụng chủ động làm mới.
- **Retention window:** thời gian cần giữ một version/schema/namespace để reader hoặc rollback còn hỗ trợ.

Các khái niệm có liên quan nhưng không thay thế nhau. Ví dụ cache TTL 1 giờ không có nghĩa nghiệp vụ chấp nhận dữ liệu cũ 1 giờ; ứng dụng có thể cần refresh sớm hơn.

### 6.3. TTL tuyệt đối và sliding expiration

| Loại | Cách hoạt động | Khi phù hợp | Rủi ro |
|---|---|---|---|
| Absolute TTL | Hết hạn sau khoảng thời gian kể từ lúc ghi | Dữ liệu cần freshness giới hạn | Key nóng vẫn hết hạn và cần rebuild |
| Sliding TTL | Mỗi lần truy cập có thể gia hạn thời hạn | Session hoặc dữ liệu cần tồn tại khi còn hoạt động | Key nóng có thể tồn tại rất lâu |
| TTL theo loại dữ liệu | Mỗi nhóm entry có thời hạn riêng | Catalog, pricing, profile, session khác nhau | Cần quản trị policy |
| Không TTL | Entry tồn tại đến khi xóa/evict | Chỉ khi có invalidation/retention rõ | Dễ giữ format cũ hoặc dữ liệu lỗi vô hạn |

Không dùng sliding TTL cho dữ liệu cần tự hết hạn sau một mốc nghiệp vụ cố định nếu mỗi lần đọc có thể kéo dài hiệu lực ngoài ý muốn.

### 6.4. TTL và cửa sổ rollback

Giả sử:

- Cache format v1 có TTL tối đa 24 giờ.
- Rollout v2 mất 2 giờ.
- Rollback cần thêm 30 phút để hoàn tất.
- Có thể còn request/worker đang chạy và cache refresh trễ.

Không nên xóa decoder v1 ngay sau khi 100% traffic chuyển sang v2. Cần đợi ít nhất thời gian entry v1 có thể còn sống, cộng thêm propagation/processing margin và cửa sổ rollback đã định nghĩa. Nếu old namespace có sliding TTL, entry có thể không tự hết hạn như dự tính.

Quy tắc thực hành: chỉ bỏ hỗ trợ format cũ khi đã chứng minh không còn writer/reader cũ, không còn entry cần đọc và rollback về code cũ không còn nằm trong kế hoạch.

### 6.5. TTL jitter và expiration storm

Nếu hàng triệu key cùng được tạo trong một đợt với TTL đúng 1 giờ, chúng có thể hết hạn gần như đồng thời. Điều này tạo cache miss spike và làm database quá tải.

Có thể thêm jitter:

```text
effective_ttl = base_ttl + random(0, jitter_window)
cache.set(key, value, ttl = effective_ttl)
```

Jitter chỉ áp dụng khi semantics cho phép thời hạn biến thiên. Không dùng để kéo dài dữ liệu vượt quá max staleness hoặc thời hạn bảo mật.

## 7. Invalidation khi thay đổi key hoặc format

### 7.1. Invalidation phải biết tất cả namespace

Nếu một product đổi giá, hệ thống có thể cần invalidation cho:

- `catalog:v1:product:42`
- `catalog:v2:product:42`
- Key theo locale/currency/tenant.
- Aggregate/list/search cache có chứa product đó.
- Cache ở CDN, application memory hoặc service khác.

Nếu chỉ xóa key mới, old Pod có thể tiếp tục đọc dữ liệu cũ. Nếu chỉ xóa key cũ, new Pod có thể giữ stale entry trong namespace mới.

### 7.2. Invalidation theo event

Một mô hình phổ biến:

1. Transaction cập nhật source of truth.
2. Ghi event invalidation vào outbox cùng transaction.
3. Consumer nhận event và xóa/đánh dấu stale các key liên quan.
4. Consumer xử lý idempotent để event duplicate không gây hại.
5. Retry/DLQ xử lý lỗi và có reconciliation định kỳ.

Không phát event invalidation trước khi transaction source of truth commit nếu event có thể làm cache xóa rồi được refill từ dữ liệu cũ.

### 7.3. Versioned namespace thay cho xóa hàng loạt

Khi thay đổi semantics lớn, tăng namespace key version có thể đơn giản hơn việc tìm và xóa từng key:

- Old app đọc `catalog:v1:*`.
- New app đọc `catalog:v2:*`.
- Khi cutover xong và hết retention window, dọn `v1`.

Tuy nhiên, namespace mới không tự invalidation các cache phụ thuộc khác. Cần lập bản đồ cache graph và xử lý downstream/CDN/application cache tương ứng.

### 7.4. Xóa key an toàn trong Redis

Với Redis lớn, tránh dùng lệnh quét toàn bộ key đồng bộ như `KEYS pattern` trên production vì có thể chặn server. Dùng `SCAN` theo batch và `UNLINK` khi phù hợp để giải phóng bất đồng bộ; vẫn cần giới hạn tốc độ và theo dõi tải.

Ví dụ minh họa:

```bash
redis-cli --scan --pattern 'prod:catalog:v1:*' | head -n 100
redis-cli UNLINK 'prod:catalog:v1:product:42'
```

Lệnh trên chỉ minh họa thao tác với một số key; không pipe toàn bộ namespace vào một lần xóa thiếu kiểm soát. Trong production, dùng script/job có batch size, rate limit, checkpoint và xác nhận pattern chính xác.

## 8. Rollout khi Pod cũ và mới cùng chạy

### 8.1. Compatibility matrix

Trước khi deploy, lập ma trận:

| Writer | Reader cũ | Reader mới | An toàn? |
|---|---|---|---|
| Writer v1 | Format v1 | Format v1 | Baseline |
| Writer v1 | Đọc v1 | Đọc v1 | Có nếu decoder mới hỗ trợ |
| Writer v2 | Không hiểu v2 | Đọc v2 | Không an toàn khi Pod cũ còn đọc cùng key |
| Writer v2 dual-write | Đọc v1 | Đọc v2 | Chỉ an toàn nếu dual-write nhất quán |
| Namespace v2 riêng | Old Pod đọc v1 | New Pod đọc v2 | Giảm collision, cần kiểm soát cold cache |

Điền ma trận theo implementation thật. Không coi hai writer là tương thích chỉ vì payload đều là JSON.

### 8.2. Rolling Update

Trong Rolling Update, Pod cũ và mới thường coexist. Quy trình an toàn:

1. Phát hành reader mới hiểu cả cache format cũ và mới.
2. Chờ toàn bộ Pod cần thiết chạy reader tương thích.
3. Chuyển writer sang format mới hoặc namespace mới.
4. Theo dõi decode error, hit ratio, source load và stale reads.
5. Đợi entry cũ hết TTL/retention và hết cửa sổ rollback.
6. Phát hành bản dọn decoder/key cũ sau đó.

Nếu format mới không thể đọc bởi code cũ, không để old và new writer dùng chung key namespace trong giai đoạn coexistence.

### 8.3. Blue-Green

Blue và Green có thể chạy đồng thời sau cùng một cache cluster. Vì vậy Blue-Green không tự cô lập cache.

Các lựa chọn:

- Dùng namespace v1/v2 riêng để tránh collision.
- Cho Green đọc v1 và ghi v2 trong giai đoạn kiểm chứng.
- Chuyển traffic sau khi smoke test và cache warm-up đạt.
- Giữ Blue có khả năng rollback trong thời gian dữ liệu vẫn tương thích.
- Không xóa v1 cho đến khi Blue không còn cần và rollback window kết thúc.

Nếu Blue và Green chia sẻ session cache, phải bảo đảm session schema tương thích hoặc có migration riêng.

### 8.4. Canary

Canary có thể nhận một phần traffic trong khi stable vẫn dùng phần lớn traffic. Cần quyết định:

- Canary dùng cùng key namespace hay namespace riêng?
- Stable có thể đọc value do Canary ghi không?
- Canary có ghi cache ảnh hưởng stable không?
- Cache hit/miss có được gắn nhãn theo version/cohort?
- Rollback có cần xóa key do Canary tạo không?

Nếu Canary ghi format mới vào key dùng chung mà stable không hiểu, chỉ 1% traffic vẫn có thể làm hỏng request của stable. Phần trăm Canary nhỏ không giới hạn blast radius khi shared cache bị ghi dữ liệu không tương thích.

## 9. Cache stampede, cold cache và tải lên source of truth

### 9.1. Cache stampede

Khi nhiều request cùng miss một key nóng, chúng có thể đồng thời truy vấn database/upstream để rebuild. Trong migration namespace mới, điều này dễ xảy ra vì cache v2 ban đầu trống.

Biện pháp:

- Single-flight/request coalescing theo key.
- Distributed lock có timeout và fencing/token nếu cần.
- Stale-while-revalidate cho dữ liệu có thể dùng stale trong giới hạn.
- Warm-up theo batch có rate limit.
- TTL jitter.
- Giới hạn concurrency và queue rebuild.
- Circuit breaker và fallback có kiểm soát.

Distributed lock không tự đảm bảo đúng nếu lock hết hạn trong khi owner cũ vẫn chạy. Cần thiết kế lease, fencing token hoặc chấp nhận duplicate rebuild nếu thao tác chỉ là tính toán idempotent.

### 9.2. Stale-while-revalidate

Với dữ liệu có thể chấp nhận stale trong một khoảng thời gian:

1. Trả entry cũ nếu chưa vượt max staleness.
2. Kích hoạt một refresh nền duy nhất.
3. Ghi entry mới sau khi đọc source of truth.
4. Nếu refresh lỗi, tiếp tục dùng stale trong giới hạn.
5. Khi vượt max staleness, áp dụng degraded behavior hoặc từ chối.

Không dùng stale-while-revalidate cho dữ liệu quyền truy cập, số dư, tồn kho hoặc giá thanh toán nếu nghiệp vụ yêu cầu freshness mạnh mà không có cơ chế xác nhận khác.

### 9.3. Warm-up có kiểm soát

Trước khi chuyển lượng traffic lớn sang namespace mới:

- Chọn tập key nóng dựa trên metrics, không quét toàn bộ dữ liệu tùy tiện.
- Warm-up theo batch và rate limit.
- Không để nhiều Pod cùng warm-up trùng lặp.
- Theo dõi database CPU, query latency, connection pool và cache eviction.
- Dừng warm-up nếu source of truth bị quá tải.
- So sánh hit ratio và latency trước/sau promotion.

## 10. Ví dụ triển khai migration cache v1 sang v2

### 10.1. Bối cảnh

Catalog API đang chạy v1 với:

- Key: `catalog:v1:product:{id}`
- Value: JSON có `id`, `name`, `price_cents`
- TTL: 30 phút

Bản v2 thay đổi:

- Key: `catalog:v2:tenant:{tenant}:product:{id}:currency:{currency}`
- Value: JSON có `product_id`, `title`, `price.amount_minor`, `price.currency`
- TTL: 20 phút

Key mới bổ sung tenant và currency vì kết quả có thể khác theo phạm vi khách hàng và tiền tệ. Đây là thay đổi semantics của key, không chỉ thay đổi cách đặt tên.

### 10.2. Giai đoạn 0 — Chuẩn bị

- Kiểm tra nguồn dữ liệu có đủ tenant/currency để rebuild.
- Xác định các reader/writer v1 còn hoạt động.
- Kiểm thử v2 decoder và format.
- Xác định policy invalidation cho cả v1 và v2.
- Đo tải database nếu namespace v2 cold.
- Ghi rõ max staleness và cửa sổ rollback.

### 10.3. Giai đoạn 1 — Reader tương thích

Phát hành phiên bản trung gian có thể:

- Đọc v2 nếu tồn tại.
- Nếu v2 miss, đọc v1 chỉ khi dữ liệu v1 có đủ dimension để chuyển đổi chính xác.
- Nếu conversion không thể xác định tenant/currency, bỏ qua v1 và rebuild từ source of truth.
- Ghi v2 sau khi validate.
- Chưa xóa v1.

Không suy diễn currency hoặc tenant mặc định khi không có bằng chứng; dữ liệu cache sai có thể tạo sai giá.

### 10.4. Giai đoạn 2 — Chuyển writer

Sau khi reader tương thích đã phủ đủ instance:

- New writer chỉ ghi namespace v2.
- Nếu old writer còn tồn tại, giữ v1 behavior cho đến khi không còn old instance hoặc có dual-write đã kiểm thử.
- Đo hit ratio v2, fallback v1, rebuild rate và database latency.
- So sánh kết quả v1/v2 ở những trường hợp có thể đối chiếu.

### 10.5. Giai đoạn 3 — Dọn namespace cũ

Chỉ dọn v1 khi:

- Không còn writer v1.
- Không còn reader cần v1.
- Không còn rollback về code chỉ hiểu v1.
- TTL/retention của v1 đã hết hoặc có migration/invalidation hoàn chỉnh.
- Không có session/workflow state quan trọng còn nằm trong v1.
- Metrics xác nhận không còn fallback đọc v1 trong cửa sổ quan sát.

Dọn theo batch và theo dõi eviction, memory, latency. Không flush toàn bộ cache chỉ để kết thúc migration nếu cache còn phục vụ dữ liệu khác.

### 10.6. Rollback

Nếu v2 có lỗi trước khi v1 bị dọn:

1. Đưa traffic về stable/reader tương thích.
2. Khôi phục writer v1 nếu version cũ vẫn có thể đọc source/cache.
3. Giữ namespace v2 để điều tra hoặc xóa có kiểm soát.
4. Đối chiếu dữ liệu v2 đã tạo.
5. Kiểm tra v1 có đủ dimension/semantics để phục vụ request hiện tại không.

Nếu v2 đã ghi dữ liệu nghiệp vụ không thể đọc bởi v1, rollback ứng dụng có thể không an toàn. Cần forward fix hoặc adapter; cache không phải nơi duy nhất cần xem xét.

## 11. Kiểm thử tương thích cache

### 11.1. Test matrix

| Kiểm thử | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Reader mới đọc value cũ | Seed payload v1, chạy decoder mới | Decode đúng hoặc fallback có chủ đích |
| Reader cũ gặp value mới | Chạy code cũ trên payload v2 | Không xảy ra nếu không tương thích; phải được cô lập |
| Key dimension | Thay tenant/locale/currency | Không trả nhầm entry |
| TTL | Đọc PTTL/expiry theo policy | Entry hết hạn trong giới hạn |
| Invalidation | Cập nhật source rồi phát event | Tất cả namespace liên quan được invalidated |
| Partial dual-write | Mô phỏng một lần ghi thất bại | Không coi hai namespace đã đồng bộ |
| Cold cache | Xóa namespace test và tăng tải | Source không bị stampede |
| Stale cache | Làm refresh thất bại | Chỉ dùng stale trong max staleness |
| Rollback | Chuyển lại code cũ | Old code chỉ thấy format nó hỗ trợ |
| Multi-version coexistence | Chạy Pod cũ và mới cùng lúc | Không có writer phá reader |
| Cache outage | Ngắt cache | Fallback/source behavior đúng |
| Serialization edge cases | Null, field thiếu, enum mới, số lớn | Decode/validation đúng hoặc reject rõ |

### 11.2. Contract tests cho cache

Có thể lưu fixture theo schema:

- `product-v1-valid.json`
- `product-v1-missing-optional.json`
- `product-v2-valid.json`
- `product-v2-unknown-field.json`
- `product-v2-invalid-currency.json`

Reader mới cần có test cho mọi format trong compatibility window. Writer mới cần có golden fixture để tránh vô tình thay đổi semantics mà không tăng schema/key version.

### 11.3. Kiểm thử trong môi trường có nhiều phiên bản

Mô phỏng:

- Một Pod stable chạy reader/writer v1.
- Một Pod candidate chạy reader/writer v2.
- Cùng cache backend hoặc namespace riêng theo kế hoạch.
- Traffic chia theo cohort.
- Invalidation event tới trong lúc cả hai version hoạt động.
- Một Pod bị restart và cache local mất.
- Rollback sau khi candidate đã ghi một số entry.

Kiểm tra log, metrics và payload thực tế để xác nhận ma trận compatibility, không chỉ dựa vào unit test serializer.

## 12. Quan sát và cảnh báo

Theo dõi ít nhất:

| Metric | Ý nghĩa |
|---|---|
| Cache hit/miss theo key version | Biết namespace mới đã được sử dụng đến đâu |
| Decode/deserialize error theo schema version | Phát hiện reader không hiểu payload |
| Fallback read từ old namespace | Đo mức phụ thuộc format cũ |
| Rebuild rate và source latency | Phát hiện cold-cache load |
| Entry age / stale serve count | Đo freshness |
| TTL distribution / eviction rate | Phát hiện expiry spike hoặc memory pressure |
| Invalidation lag | Thời gian từ source update đến cache invalidation |
| Dual-write partial failure | Phát hiện hai namespace lệch nhau |
| Stampede/lock contention | Phát hiện nhiều request rebuild cùng key |
| Key cardinality và memory | Phát hiện key dimension bùng nổ |

Gắn app_version, cache_key_version và value_schema_version vào log/trace hoặc metric label có cardinality kiểm soát. Không gắn raw key, user ID hay tenant ID vào metric label nếu cardinality cao hoặc có dữ liệu nhạy cảm.

Cảnh báo nên có ngưỡng theo baseline:

- Decode error tăng sau rollout.
- Hit ratio namespace mới thấp hơn dự kiến.
- Database latency tăng do rebuild.
- Old namespace vẫn có write sau thời hạn migration.
- Invalidation lag vượt freshness SLO.
- Stale serve vượt max staleness.
- Cache memory/eviction tăng đột biến.

## 13. Runbook khi migration cache gây lỗi

### Bước 1 — Xác định phạm vi

- Version ứng dụng nào đang chạy?
- Key version và value schema version nào đang được ghi?
- Pod stable/canary có dùng chung namespace không?
- Lỗi xảy ra ở decode, key lookup, TTL hay invalidation?
- Cache miss có làm database/upstream quá tải không?

### Bước 2 — Giữ trạng thái an toàn

- Dừng tăng traffic candidate.
- Không xóa cache hàng loạt khi chưa biết dữ liệu và dependency.
- Nếu format mới không tương thích với old reader, dừng writer mới hoặc cô lập namespace.
- Giữ đủ capacity cho source of truth.
- Hạn chế các tác vụ có thể tạo thêm dữ liệu không tương thích.

### Bước 3 — Khôi phục đường đọc

- Dùng reader hỗ trợ cả hai format nếu đã được kiểm thử.
- Nếu rollback, xác nhận old reader chỉ truy cập namespace/value tương thích.
- Nếu cần, chuyển route về version stable nhưng giữ candidate cache để phân tích.
- Không đổi TTL để che lỗi decode hoặc invalidation.

### Bước 4 — Đối soát và phục hồi

- Rebuild key từ source of truth nếu cache chỉ là derived data.
- Với session/workflow state, kiểm tra mất trạng thái và phục hồi từ durable store.
- Xử lý dual-write partial failure và invalidation backlog.
- So sánh output v1/v2 với cùng input.
- Xác nhận hit ratio, latency và data correctness trở lại bình thường.

### Bước 5 — Tiếp tục migration

- Sửa compatibility hoặc tạo namespace version mới.
- Chạy lại contract test và mixed-version test.
- Xác định lại TTL/retention và rollback window.
- Chỉ tiếp tục promotion khi metrics và nghiệp vụ đạt guardrail.

## 14. Lỗi thiết kế thường gặp

1. **Dùng cùng key cho value format không tương thích.** Pod mới ghi payload khiến Pod cũ decode sai; version hóa key hoặc triển khai reader tương thích trước.
2. **Coi application version là cache schema version.** Hai version code không cho biết payload format; ghi schema version riêng.
3. **Thiếu tenant/locale/currency trong key.** Dữ liệu của một phạm vi có thể bị trả cho phạm vi khác; liệt kê mọi dimension ảnh hưởng output.
4. **Đổi key nhưng quên invalidation cũ.** Old Pod tiếp tục đọc stale entry; xử lý mọi namespace và downstream cache.
5. **Dual-write không có consistency rule.** Hai lần ghi có thể lệch hoặc bị ghi đè sai thứ tự; xác định owner, ordering, retry và partial failure.
6. **Xóa namespace cũ ngay sau promotion.** Rollback hoặc Pod cũ còn hoạt động có thể mất dữ liệu; đợi hết compatibility/retention window.
7. **Dùng sliding TTL không phù hợp.** Key nóng tồn tại vô hạn, giữ format cũ quá lâu; dùng absolute TTL khi cần giới hạn tuổi.
8. **Flush cache toàn bộ để migration.** Tạo stampede và tăng tải source; dùng namespace mới, warm-up và cleanup theo batch.
9. **Dùng KEYS trên Redis production.** Quét đồng bộ có thể ảnh hưởng server; dùng SCAN theo batch và UNLINK có kiểm soát.
10. **Không có TTL jitter.** Nhiều key hết hạn cùng lúc; phân tán thời điểm expire trong giới hạn freshness.
11. **Dùng stale cache cho dữ liệu nhạy cảm.** Giá, tồn kho hoặc quyền truy cập có thể sai; định nghĩa max staleness theo nghiệp vụ.
12. **Không test mixed-version.** Unit test từng serializer không phát hiện old writer/new reader va chạm; chạy old/new đồng thời trên cùng topology.
13. **Không đo cache miss/rebuild.** Migration có thể làm database quá tải dù API không có decode error; theo dõi source load và hit ratio.
14. **Xem cache là source of truth.** Rebuild có thể làm mất session hoặc workflow state; phân loại cache-derived data và state cần durable storage.

## 15. Checklist trước khi đổi cache format, key hoặc TTL

| Hạng mục | Câu hỏi | Bằng chứng cần có |
|---|---|---|
| Data semantics | Value đại diện cho dữ liệu nào và phụ thuộc input nào? | Data contract |
| Key dimensions | Tenant, locale, currency, scope đã đầy đủ? | Key specification |
| Key namespace | Có tách version/môi trường/service khi cần? | Prefix/version convention |
| Value schema | Có schema marker và decoder tương thích? | Schema/fixture tests |
| Mixed versions | Old/new reader-writer có thể coexist? | Compatibility matrix |
| Migration | Dual-read/write, namespace mới hay rebuild? | Migration plan |
| TTL | Absolute/sliding, freshness và max staleness? | TTL policy |
| Retention | Khi nào có thể xóa key/schema cũ? | Removal criteria |
| Invalidation | Mọi namespace và cache layer được xử lý? | Invalidation tests |
| Capacity | Cold cache có làm source quá tải? | Load/warm-up test |
| Rollback | Code cũ có đọc được dữ liệu hiện tại? | Rollback rehearsal |
| Observability | Có metric theo key/schema/app version? | Dashboard và alert |
| Ownership | Ai quyết định promotion/cleanup? | Owner và release record |

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao không nên đổi cấu trúc JSON trong cùng một cache key khi Pod cũ và mới cùng chạy?

*Gợi ý trả lời:* Writer mới có thể ghi payload mà reader cũ không hiểu; các Pod có thể ghi đè qua lại. Cần reader tương thích hoặc namespace version riêng.

**Câu 2.** Cache key cần chứa tenant ID trong trường hợp nào?

*Gợi ý trả lời:* Khi ID hoặc kết quả chỉ unique trong tenant, hoặc output/permission/data scope phụ thuộc tenant. Thiếu tenant dimension có thể gây trả nhầm dữ liệu giữa khách hàng.

**Câu 3.** Cache key version và value schema version khác nhau thế nào?

*Gợi ý trả lời:* Key version phân tách namespace/semantics của entry; value schema version mô tả cấu trúc payload. Có thể cần đổi một hoặc cả hai.

**Câu 4.** Dual-read giúp gì khi đổi namespace?

*Gợi ý trả lời:* Reader ưu tiên key mới, fallback key cũ nếu dữ liệu cũ còn hợp lệ, rồi chuyển đổi/rebuild sang key mới. Cần đo fallback và có kế hoạch bỏ đường đọc cũ.

**Câu 5.** Vì sao dual-write có thể nguy hiểm?

*Gợi ý trả lời:* Hai lần ghi không nguyên tử, có thể partial failure, sai thứ tự hoặc stale overwrite. Cần consistency rule, retry/idempotency và xử lý partial write.

**Câu 6.** TTL 30 phút có nghĩa mọi cache entry biến mất chính xác sau 30 phút không?

*Gợi ý trả lời:* Không. Cache engine có semantics expire/evict riêng; TTL có thể bị gia hạn nếu sliding expiration, và entry cũng có thể bị eviction sớm. Cần đo và hiểu policy.

**Câu 7.** Khi nào có thể xóa namespace v1?

*Gợi ý trả lời:* Khi không còn writer/reader cần v1, entry cũ đã hết retention hoặc được migrate, rollback window kết thúc và metrics xác nhận không còn fallback đọc v1.

**Câu 8.** Vì sao 1% Canary vẫn có thể gây lỗi diện rộng qua shared cache?

*Gợi ý trả lời:* Candidate có thể ghi format không tương thích vào key dùng chung; stable Pod có thể đọc nhầm entry dù phần lớn request không đi vào Canary.

## Kết luận

Thay đổi cache an toàn cần quản lý đồng thời **key namespace, value schema và thời hạn dữ liệu**. Key phải chứa đủ dimension ảnh hưởng kết quả; value cần có contract/decoder rõ; TTL và retention phải phù hợp freshness, thời gian coexistence và cửa sổ rollback.

Khi Pod cũ và mới cùng chạy, hãy triển khai reader tương thích trước writer mới, hoặc tách namespace nếu format không thể cùng tồn tại. Dùng dual-read/dual-write chỉ khi đã xử lý partial failure và invalidation; theo dõi cache hit, decode error, stale age, rebuild load và TTL. Chỉ dọn key/format cũ sau khi hết reader, writer, entry retention và rollback window. Cache miss có thể khôi phục được với derived data, nhưng session hoặc workflow state cần lưu trữ bền vững và quy trình migration riêng.

