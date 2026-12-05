# Dùng phiên bản dữ liệu để chặn ghi đè bằng kết quả cũ

Cache thường làm giảm thời gian phản hồi và số lượt đọc kho chính. Nhưng trong môi trường nhiều request đồng thời, **thứ tự hoàn tất các thao tác cache không nhất thiết trùng với thứ tự thay đổi dữ liệu tại nguồn**. Một request bắt đầu sớm có thể đọc dữ liệu cũ, chạy chậm rồi ghi vào cache **sau** một request đã lấy được phiên bản mới. Nếu cache đơn giản chấp nhận “lần `SET` cuối cùng thắng”, nó có thể **quay ngược từ dữ liệu mới về dữ liệu cũ**.

Bài thuộc chương **Nhất quán dữ liệu** của module **DATA_CACHING**. Trọng tâm là dùng **phiên bản dữ liệu tăng đơn điệu** (*monotonic version/revision*), kiểm tra ghi có điều kiện (*compare-and-set*, CAS) và **mốc phiên bản tối thiểu** (*version floor/fencing*) để ngăn một kết quả cũ ghi đè bản mới. Nội dung liên hệ với cache key, TTL, eviction, invalidation, chống cache stampede, Redis phân tán, Caffeine và Spring Cache. Mục tiêu vẫn là giảm độ trễ, giảm tải nguồn nhưng giữ **tính đúng đắn, độ mới và dung lượng** trong giới hạn nghiệp vụ cho phép.

## 1. Lỗi “kết quả cũ đến sau”: vấn đề cần giải quyết

Xét một sản phẩm có phiên bản tăng khi dữ liệu thay đổi:

```text
PostgreSQL:
  tenant-A / product-42 / price=250000 / revision=11

Redis:
  product:v3:t:tenant-A:id:product-42 -> chưa có
```

Hai lượt đọc `R1` và `R2` xảy ra gần nhau. Một giao dịch cập nhật `W` chen giữa:

```mermaid
sequenceDiagram
    participant R1 as Reader R1 (chậm)
    participant W as Writer W
    participant DB as PostgreSQL
    participant R2 as Reader R2 (nhanh)
    participant C as Redis
    R1->>DB: SELECT product-42
    DB-->>R1: price=250000, rev=11
    W->>DB: UPDATE price=240000, rev=12; COMMIT
    W->>C: Invalidate key
    R2->>DB: SELECT product-42
    DB-->>R2: price=240000, rev=12
    R2->>C: SET rev=12
    R1->>C: SET rev=11 (đến muộn)
    Note over C: Cache bị quay ngược từ rev=12 về rev=11
```

Nếu hai request đều `SET` vô điều kiện, người dùng sau đó có thể nhận giá 250.000đ dù nguồn đã commit 240.000đ. Đây là **stale fill/stale overwrite**. Một lần `DEL` sau commit vẫn chưa đủ vì `R1` có thể ghi bản cũ **sau lệnh xóa**.

Vấn đề tương tự xuất hiện trong:

- Nhiều consumer CDC/event xử lý sự kiện cập nhật sai thứ tự.
- Làm mới cache chạy nền hoàn tất muộn hơn lần làm mới khác.
- Redis hoặc Caffeine nhận ghi từ nhiều instance với độ trễ mạng khác nhau.
- Một API đọc từ read replica đang trễ rồi cache lại dữ liệu cũ.
- Retry của một request cũ tới sau request mới.
- Giao dịch xóa/khôi phục khiến dấu `NOT_FOUND` hoặc bản ghi cũ bị viết lại.

**Bất biến mong muốn cho một đối tượng:** nếu cache đã biết một phiên bản mới hơn, một tác vụ mang phiên bản cũ hơn **không được thay thế giá trị mới**.

## 2. Phân biệt ba mục tiêu nhất quán

Không phải mọi hệ thống đều cần cùng một mức bảo đảm:

| Mục tiêu | Ý nghĩa | Phiên bản cache giúp được gì? |
| --- | --- | --- |
| **Không đi lùi trong cache** | Cache đang giữ revision 12 thì không nhận lại revision 11 | So phiên bản trước khi ghi, thực hiện **nguyên tử** |
| **Không hồi sinh dữ liệu sau invalidation** | Sau khi biết revision 12 đã commit, reader rev 11 không được nạp lại dù key đang trống | Cần **version floor/tombstone/generation** còn hiệu lực |
| **Luôn đọc phiên bản mới nhất của nguồn** | Mọi GET sau commit đều thấy ít nhất bản mới | CAS cache **không đủ**: còn event lag, replica lag, cache hit cũ, request đang chạy và quyền truy cập |

Ví dụ, một consumer CDC có thể chưa kịp biết DB đã lên rev 12; nếu cache còn rev 11, so phiên bản **chỉ với giá trị đang cache** không phát hiện được nguồn đã đổi. Version guard bảo vệ **thứ tự cập nhật đã được cache biết**, không tự đồng bộ lập tức với mọi commit.

Với hành động chốt giá, tồn kho, chuyển tiền hoặc thu hồi quyền, quyết định cuối cùng cần cơ chế có thẩm quyền phù hợp, không chỉ một key cache có revision.

## 3. Lấy phiên bản từ đâu để có thể so sánh?

Phiên bản phải phản ánh **thứ tự thay đổi có ý nghĩa của chính dữ liệu**. Một số cách:

| Cách đánh phiên bản | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Cột `revision BIGINT` tăng trong transaction cập nhật cùng bản ghi | Có thể so sánh các lần cập nhật **cùng thực thể**, hỗ trợ optimistic locking | Phải cưỡng chế tăng và quản lý xóa/khôi phục |
| Phiên bản của cả aggregate (đơn hàng, cấu hình tenant) | Một mốc bao phủ nhiều bảng/thuộc tính tạo thành giá trị cache | Phải tăng khi **bất kỳ phụ thuộc** nào đổi |
| Generation/epoch của tập kết quả | Làm mất hiệu lực các cache list/search khó liệt kê từng key | Thường thô, có thể làm lạnh nhiều key và tăng memory |
| Vị trí log/LSN của nguồn | Có thể hỗ trợ đồng bộ/catch-up khi cơ chế CDC định nghĩa rõ | Không tự là version đơn điệu của một DTO từ nhiều bảng, không tiện so giữa nguồn khác nhau |
| Kafka offset | Có thứ tự trong **một partition** | Không có thứ tự toàn cục giữa partition/topic |
| Timestamp `updated_at` | Dễ quan sát | Dễ trùng, độ phân giải hữu hạn, lệch đồng hồ và không bảo đảm thứ tự commit |
| Hash nội dung | Phát hiện payload khác nhau | Không nói bản nào **mới hơn** |

**Ưu tiên dùng một revision số nguyên tăng đơn điệu tại nguồn có thẩm quyền**, trong đúng phạm vi thực thể/aggregate được cache. Với nhiều writer, không chỉ tăng một counter trong bộ nhớ ứng dụng: nguồn phải cưỡng chế thay đổi phiên bản theo transaction.

### Ví dụ optimistic locking ở PostgreSQL

Giả sử `(tenant_id, id)` định danh một sản phẩm, `revision` là số nguyên dương. Một cập nhật có điều kiện:

```sql
UPDATE products
SET price_minor = :new_price,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND id = :product_id
  AND revision = :expected_revision
RETURNING revision;
```

Nếu câu lệnh trả **0 hàng**, phiên bản mong đợi không còn đúng hoặc đối tượng không tồn tại: ứng dụng phải xử lý xung đột hoặc đọc lại, **không báo cập nhật thành công giả**. Nếu trả revision mới (ví dụ 12), sự kiện invalidation sau commit có thể mang revision đó.

Việc tăng revision phải thực hiện cho **mọi đường ghi có liên quan**. Nếu một batch job sửa giá nhưng bỏ qua tăng revision, cache không có tín hiệu đáng tin để phân biệt giá trị cũ/mới.

### Số thứ tự không nhất thiết là thứ tự commit

Một sequence toàn cục cấp số lúc transaction **bắt đầu** không nhất thiết tương ứng với thứ tự **commit** nếu transaction chạy song song. Hai giao dịch có thể nhận số theo thứ tự A, B nhưng commit theo thứ tự B, A. Vì vậy, đừng lấy “giá trị sequence lớn hơn” làm bằng chứng dữ liệu mới hơn nếu chưa xác định hợp đồng transaction/ordering của miền nghiệp vụ.

Với version tăng trên **chính hàng được cập nhật có khóa/optimistic locking**, DB sẽ cưỡng chế tuần tự thay đổi của hàng đó theo điều kiện đã thiết kế.

## 4. Gói giá trị cache kèm metadata rõ nghĩa

Thay vì chỉ lưu DTO, dùng một envelope:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 12,
  "validatedAt": "2026-12-05T02:00:00Z",
  "payload": {
    "tenantId": "tenant-A",
    "productId": "product-42",
    "priceMinor": 240000,
    "currency": "VND"
  }
}
```

Phân biệt:

- **`schemaVersion`:** cách giải mã và ngữ nghĩa cấu trúc giá trị, **không** nói bản ghi mới hay cũ.
- **`sourceRevision`:** phiên bản nguồn được ghi nhận khi tạo payload, dùng để so bản mới/cũ của **cùng đối tượng và cùng hợp đồng nguồn**.
- **`validatedAt`:** thời điểm payload được lấy/xác minh từ nguồn đủ tin cậy; hữu ích để giới hạn tuổi nhưng không tự chứng minh chưa có thay đổi kể từ đó.
- **`payload`:** dữ liệu trả về; vẫn phải validate schema, tenant scope và quyền truy cập.

Trong cache đa tenant, key phải gắn phạm vi:

```text
catalog:prod:productView:v3:t:tenant-A:id:product-42
catalog:prod:productView:v3:t:tenant-B:id:product-42
```

Hai tenant có cùng `productId` không dùng chung key hoặc cùng một revision floor. Nếu kết quả còn phụ thuộc locale, actor, bộ lọc hoặc phiên bản policy, phải đưa các chiều ảnh hưởng vào hợp đồng cache.

**Không so hai revision khác miền.** Revision 12 của `tenant-A/product-42` không có ý nghĩa “mới hơn” revision 11 của sản phẩm khác. Tương tự, việc tăng `schemaVersion` không làm `sourceRevision` tự tăng.

## 5. Vì sao “GET phiên bản rồi SET” là chưa an toàn?

Một cách triển khai dễ mắc lỗi:

```text
1. current = Redis.GET(key)
2. Nếu incoming.revision >= current.revision thì Redis.SET(key, incoming)
```

Hai thao tác là **hai round-trip** nên có thể bị xen ngang:

```mermaid
sequenceDiagram
    participant A as Worker A (rev 11)
    participant B as Worker B (rev 12)
    participant C as Redis
    A->>C: GET -> rev 10
    B->>C: GET -> rev 10
    B->>C: SET rev 12
    A->>C: SET rev 11
    Note over C: Cả hai đều thấy rev 10; bản cũ ghi sau cùng
```

Đây là lỗi **time-of-check to time-of-use (TOCTOU)**. Kiểm tra phiên bản và quyết định ghi phải thành **một thao tác nguyên tử đối với key/vùng dữ liệu liên quan**, ví dụ:

- Redis Lua script hoặc giao dịch `WATCH`/`MULTI`/`EXEC` có retry đúng.
- `ConcurrentHashMap.compute`/`Caffeine.asMap().compute` cho một key **trong một JVM**.
- Cơ chế atomic compare-and-set của storage/Cache provider nếu được cung cấp và có hợp đồng rõ.
- Database row version để tạo ra revision nguồn có thẩm quyền.

**Một mutex trong instance A không bảo vệ instance B.** Nếu Redis được chia sẻ giữa nhiều instance, phải kiểm tra nguyên tử tại Redis hoặc một điểm phối hợp chung, không chỉ trong bộ nhớ từng JVM.

## 6. So revision của payload đang cache: cần nhưng chưa đủ

Giả sử một key hiện chứa rev 12. Một tác vụ đến muộn mang rev 11, và bộ ghi có điều kiện từ chối rev 11:

```text
cache rev=12
candidate rev=11
=> reject; giữ rev=12
```

Điều này giải quyết **ghi đè trực tiếp**.

Nhưng xét tình huống invalidation:

```text
T0  Reader R bắt đầu đọc rev=11 từ DB
T1  Writer commit rev=12
T2  Consumer xóa cache key (DEL)
T3  Reader R kết thúc và thấy key không tồn tại
T4  Reader R SET rev=11  => cache cũ được hồi sinh
```

Nếu chỉ so với **giá trị đang tồn tại**, ở T3 không có giá trị nào để đối chiếu; rev 11 lại được chấp nhận. Muốn chặn loại race này, ứng dụng phải giữ lại thông tin: **“đã biết đối tượng này tối thiểu ở revision 12”** ngay cả khi payload bị xóa.

Đó là vai trò của **version floor** hoặc **tombstone/generation marker**.

### Version floor là gì?

```text
floorKey: t:tenant-A:p:product-42:floor -> 12
valueKey: t:tenant-A:p:product-42:data  -> có hoặc không
```

Quy tắc:

1. Khi biết revision 12 đã commit, tăng `floor` lên **max(currentFloor, 12)`.
2. Xóa payload nếu payload mang revision **nhỏ hơn** floor.
3. Khi một reader định ghi payload revision 11, **từ chối** vì `11 < floor=12`.
4. Khi reader nạp được bản revision 12 từ nguồn đủ tin cậy, cho phép ghi.
5. Mọi thay đổi `floor` và kiểm tra/ghi value cần có **tính nguyên tử ở nơi lưu**.

**Không đặt lại floor thành 11** chỉ vì sự kiện revision 11 đến muộn. Floor phải tăng đơn điệu trong phạm vi đối tượng.

## 7. Redis: thực hiện kiểm tra nguyên tử với hai Lua script

Mẫu sau dùng hai key cùng thuộc một đối tượng:

```text
product:{t-tenantA-p-product42}:floor
product:{t-tenantA-p-product42}:value
```

Phần trong `{...}` là **Redis Cluster hash tag**, khiến hai key nằm trong cùng hash slot để script nhiều key có thể chạy theo ràng buộc của Redis Cluster. Trong thực tế phải dùng **ID đã chuẩn hóa và không có ký tự làm thay đổi hash tag**, và gắn **tenant lẫn product** vào tag. Đừng gom *mọi* sản phẩm của cả một tenant vào cùng slot vì có thể tạo hot spot.

### Script A — nhận sự kiện phiên bản mới và invalidation

Đầu vào: `KEYS[1]=floorKey`, `KEYS[2]=valueKey`, `ARGV[1]=committedRevision`.

```lua
-- advance_floor_and_invalidate.lua
local floorKey = KEYS[1]
local valueKey = KEYS[2]
local incoming = tonumber(ARGV[1])

local existingFloor = tonumber(redis.call('GET', floorKey) or '-1')
local floor = existingFloor

if incoming > existingFloor then
    redis.call('SET', floorKey, ARGV[1])
    floor = incoming
end

local currentValueRevision = redis.call('HGET', valueKey, 'revision')
if currentValueRevision and tonumber(currentValueRevision) < floor then
    redis.call('DEL', valueKey)
end

return floor
```

Sau khi nhận event `rev=12`:

- Floor tăng từ 11 lên 12.
- Nếu cache đang chứa rev 11, value bị xóa.
- Nếu cache đang chứa rev 12 hoặc mới hơn, giữ nguyên.
- Một event rev 11 đến sau không thể kéo floor xuống và không xóa payload rev 12.

### Script B — chỉ ghi payload nếu revision không cũ

Đầu vào: `KEYS[1]=floorKey`, `KEYS[2]=valueKey`, `ARGV[1]=candidateRevision`, `ARGV[2]=serializedPayload`, `ARGV[3]=ttlMilliseconds`.

```lua
-- put_if_fresh.lua
local floorKey = KEYS[1]
local valueKey = KEYS[2]
local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])

if ttlMs == nil or ttlMs <= 0 then
    return redis.error_reply('Invalid TTL')
end

local floor = tonumber(redis.call('GET', floorKey) or '-1')
if incoming < floor then
    return 0 -- từ chối vì đã biết bản mới hơn
end

local existing = redis.call('HGET', valueKey, 'revision')
if existing and incoming < tonumber(existing) then
    return 0 -- không cho rev cũ ghi đè payload rev mới
end

redis.call('HSET', valueKey,
           'revision', ARGV[1],
           'payload', ARGV[2])
redis.call('PEXPIRE', valueKey, ttlMs)
return 1 -- chấp nhận
```

Hai script giải quyết **race giữa invalidation và cache put** theo nghĩa những thao tác này được thực hiện nguyên tử trên cùng Redis shard. Khi sự kiện rev 12 đã nâng floor, một lần put rev 11 tới sau sẽ bị từ chối. Nếu put rev 11 tới trước event rev 12, sự kiện sẽ xóa rev 11 khi xử lý.

**Giới hạn rất quan trọng của mẫu minh họa:**

- Lua trong Redis dùng biểu diễn số có giới hạn độ chính xác. **Không dùng `tonumber` để so nguyên trạng một `BIGINT` có thể vượt dải số nguyên chính xác**; thiết kế revision nằm trong dải an toàn (ví dụ số nguyên không âm nhỏ hơn `2^53`) hoặc dùng encoding/so sánh chuỗi có quy tắc chính xác.
- `floorKey` trong mẫu **không có TTL**. Điều này giúp giữ bằng chứng tối thiểu về phiên bản nhưng làm **tăng số key lâu dài**; cần chiến lược lưu giữ, dọn dẹp và bảo vệ floor khỏi eviction/mất dữ liệu phù hợp với mức bảo đảm yêu cầu.
- Nếu floor bị xóa hoặc bị eviction trước khi một reader cũ kết thúc, stale fill có thể tái diễn. Một marker chỉ có TTL ngắn **không tạo bảo đảm tuyệt đối**, trừ khi có giới hạn tuổi request, retention và cơ chế kiểm chứng khác đủ mạnh.
- Nếu Redis mất dữ liệu sau restart/failover, hoặc CDC chưa chuyển tới event mới, script không thể tự biết revision nguồn gần nhất.
- Nếu cùng revision có thể có **hai payload có ý nghĩa khác nhau**, so revision không đủ. Cần revision bao phủ toàn bộ dữ liệu tạo payload, hoặc thêm version theo phụ thuộc.
- Cần giới hạn kích thước payload, kiểm soát schema/serializer, xử lý lỗi và bảo vệ quyền truy cập. Không dùng script như cách bỏ qua TTL, cache memory policy hoặc kiểm tra quyền.

Với yêu cầu nghiêm ngặt, có thể giữ floor trong một **version registry có độ bền và ràng buộc nhất quán cao hơn cache**, hoặc dùng generation/token được xác minh tại nguồn thay vì dựa hoàn toàn vào key cache có thể bị eviction.

### Không nên lạm dụng việc tạo floor cho mọi key

Một floor key cho từng sản phẩm, từng ngôn ngữ và từng biến thể có thể tăng cardinality đáng kể. Có thể **dùng chung floor theo thực thể** cho các biến thể cùng phụ thuộc một revision sản phẩm, nhưng khi giá trị còn phụ thuộc bảng giá, tồn kho hay quyền, revision sản phẩm đơn lẻ **không bảo vệ đầy đủ**. Cần phân định dependency graph trước khi gộp.

## 8. Java/Spring Cache: vì sao annotation mặc định không tự làm CAS?

Với Spring:

```java
@Cacheable(cacheNames = "productViewV3", key = "#p0 + ':' + #p1")
public ProductView read(UUID tenantId, UUID productId) {
    return repository.findByTenantIdAndId(tenantId, productId)
        .map(ProductView::from)
        .orElse(null);
}
```

`@Cacheable` giải quyết phần lớn luồng **đọc và nạp khi miss**, nhưng không có bảo đảm phổ quát rằng nhiều request đồng thời sẽ so `sourceRevision` và không ghi đè bản mới bằng bản cũ. `sync=true` nếu được provider hỗ trợ có thể giảm việc tính cùng key đồng thời trong một số phạm vi, **không phải fencing theo revision** qua nhiều instance và nguồn ghi.

Tương tự:

- `@CachePut` cập nhật cache từ giá trị phương thức, nhưng **không tự từ chối một result cũ**.
- `@CacheEvict` xóa mục, nhưng **không giữ lại floor** nếu không thiết kế thêm.
- `RedisCacheManager` có serializer/TTL riêng; muốn dùng Lua CAS với hash `revision`/`payload` phải thiết kế đường đọc/ghi tương thích, không pha trộn vô điều kiện với cùng cache region đang dùng `@Cacheable` theo value serializer khác.

### Tách service nghiệp vụ và adapter cache

Một thiết kế rõ ràng là:

```java
public record VersionedValue<T>(long revision, T value) {}

public interface VersionedCache<K, V> {
    java.util.Optional<VersionedValue<V>> get(K key);
    boolean putIfFresh(K key, VersionedValue<V> candidate);
    void advanceFloorAndInvalidate(K key, long revision);
}
```

Service có thể dùng cache-aside nhưng **quyết định ghi** chuyển cho adapter:

```java
// Khung thuật toán, lược bỏ constructor, timeout và kiểu nghiệp vụ.
public ProductView getProduct(Actor actor, UUID tenantId, UUID productId) {
    authorization.requireCanRead(actor, tenantId, productId);
    ProductKey key = new ProductKey(tenantId, productId);

    var cached = cache.get(key);
    if (cached.isPresent() && freshnessPolicy.accept(cached.get())) {
        return cached.get().value();
    }

    VersionedValue<ProductView> loaded =
        source.readProductWithRevision(tenantId, productId);

    cache.putIfFresh(key, loaded); // có thể trả false nếu bản này đã cũ

    // Nếu put bị từ chối, không nên giả định rằng loaded là bản mới nhất:
    // với yêu cầu bảo đảm không trả bản cũ, phải đọc lại hoặc xử lý lỗi
    // theo freshness/consistency contract.
    return loaded.value();
}
```

**Chú ý:** đoạn trên chỉ minh họa **bảo vệ trạng thái cache**, không bảo đảm **phản hồi của request** luôn mới. Ngay cả khi `putIfFresh` trả false, request đã nạp rev 11 vẫn có thể trả rev 11, trong khi floor=12. Với yêu cầu không được trả rev cũ, xử lý nhánh false bằng đọc lại từ nguồn đủ mới hoặc trả lỗi/retry có giới hạn; không cứ thế trả dữ liệu cũ.

Một giải pháp tách biệt khác là **versioned key** như `product:id:p-42:rev:12`, chỉ tạo các giá trị bất biến. Nhưng reader phải biết **revision hiện hành** qua pointer/version registry có kiểm tra CAS hoặc từ nguồn, và không được để pointer bị cập nhật ngược. Versioned key chuyển sự phức tạp sang quản lý pointer, dọn version cũ và invalidation của bản dẫn xuất, chứ không xóa bỏ bài toán nhất quán.

## 9. Caffeine: CAS trong một JVM khác gì toàn hệ thống?

Caffeine chạy trong mỗi tiến trình, có thể dùng thao tác nguyên tử theo key thông qua `asMap().compute`:

```java
record VersionedProduct(long revision, ProductView payload) {}

void putIfNewer(Cache<String, VersionedProduct> cache,
                String key, VersionedProduct candidate) {
    cache.asMap().compute(key, (k, current) -> {
        if (current != null
                && current.revision() > candidate.revision()) {
            return current;
        }
        return candidate;
    });
}
```

Mã này ngăn **ghi đè một value mới hơn đang tồn tại trong chính instance đó**. Nhưng:

1. Nếu key bị evict hoặc expire, `current == null`, rev cũ có thể được nhận lại.
2. `compute` trên instance A không đồng bộ với Caffeine ở B, C, D.
3. Một event invalidation ở một node không tự xuất hiện trên các node còn lại.
4. Việc trả `candidate` trên đường đọc vẫn có thể trả dữ liệu cũ dù cache đã từ chối ghi.
5. Nếu value được tạo từ dữ liệu có nhiều revision phụ thuộc, so một trường revision có thể thiếu.

Để chặn stale fill **sau eviction**, cần thêm một mốc floor/generation không bị mất trong cửa sổ race; với toàn cụm phải có một cơ chế chia sẻ hoặc kiểm tra revision nguồn khi cần. Trong nhiều hệ thống, **Caffeine L1 có TTL ngắn + invalidation phân tán + Redis L2 có version guard** là một đánh đổi hợp lý, nhưng cần tính độ trễ L1 và không gọi đó là nhất quán mạnh.

**Đừng đặt revision vào một `static long` chung** cho mọi tenant/sản phẩm. Revision phải gắn đúng phạm vi thực thể, và so sánh phải đúng miền; không dùng một counter của sản phẩm A để chặn sản phẩm B.

## 10. CDC, outbox và sự kiện đến sai thứ tự

Giả sử nguồn commit theo thứ tự:

```text
Product rev 11 -> rev 12 -> rev 13
```

Nhưng consumer vì retry, partition hoặc thời gian xử lý nhận thông báo theo thứ tự:

```text
Event rev 13
Event rev 12
```

Nếu consumer **ghi payload trực tiếp** theo thứ tự nhận:

```text
SET rev=13
SET rev=12  -> dữ liệu lùi một phiên bản
```

Cách xử lý:

- Với **invalidate-only**, giữ `floor=max(floor,eventRevision)`; event cũ không làm giảm floor. Nếu cache đang chứa revision >= floor, không xóa chỉ vì event cũ.
- Với **event-driven cache update**, dùng `putIfFresh` nguyên tử, từ chối payload revision thấp hơn floor hoặc version cache hiện có.
- Với **CDC row event**, cần bảo đảm event có revision nguồn mang ý nghĩa đã định, không tự dùng Kafka offset của hai partition để so mới/cũ.
- Với **delete**, phải giữ tombstone hoặc một revision sự kiện xóa để ngăn sự kiện UPDATE cũ tái tạo đối tượng đã xóa.
- Khi **mất sự kiện**, floor có thể thấp hơn nguồn. TTL/đối soát/snapshot và một phương án phục hồi bắt buộc nếu cần giới hạn stale.

### Delete và recreate: không dùng lại version cũ

```text
T0  product-42 rev=12 tồn tại
T1  DELETE product-42, deleteRevision=13
T2  Event UPDATE rev=12 đến muộn
T3  Nếu không giữ tombstone rev=13, rev=12 có thể được đưa lại vào cache
```

Cần một phiên bản **đại diện cả trạng thái vắng mặt** (soft delete với revision, tombstone trong nguồn hoặc version registry), rồi áp `floor=13`. Nếu xóa hard-delete không còn hàng, một request `NOT_FOUND` thông thường **không có revision của hàng**, nên không thể chỉ lấy `null` rồi tự gán version 0 và kỳ vọng kiểm soát đúng.

Nếu ID được **tái sử dụng** sau DELETE, phải có **entity incarnation/generation** tăng theo lần tạo mới hoặc ID mới thực sự duy nhất, để bản ghi mới không bị nhầm là một revision thấp hơn của đối tượng đã xóa.

## 11. Dữ liệu dẫn xuất: một version đơn không luôn bao phủ đủ

Một `ProductView` có thể được dựng từ nhiều nguồn:

```text
ProductView = products + prices + inventories + tenant_policies
```

Nếu `products.revision=12` nhưng bảng `prices` đã đổi từ version 8 lên 9, cache mang duy nhất `productRevision=12` **không thể xác định** bản giá nào mới hơn.

Các phương án:

1. **Aggregate revision:** một revision của miền nghiệp vụ tăng trong transaction khi bất kỳ phụ thuộc liên quan nào thay đổi.
2. **Version vector có giới hạn:** ví dụ `{product:12,price:9,policy:4}`; chỉ so được khi các chiều xác định rõ và có thứ tự từng chiều. Không tự áp thứ tự toàn phần giả.
3. **Generation theo nhóm truy vấn:** với danh sách/search khó enumerate, dùng `catalogGeneration` tăng khi dữ liệu ảnh hưởng kết quả thay đổi.
4. **Versioned key và pointer:** key kết quả gắn generation; reader lấy generation hiện hành rồi mới tra cứu key. Pointer phải có nhất quán phù hợp.
5. **Bypass/short TTL** nếu chi phí theo dõi phụ thuộc vượt lợi ích và nghiệp vụ cho phép stale.

Ví dụ:

```text
categoryPage:v4:t:tenant-A:category:bags:gen:57:page:1
categoryPage:v4:t:tenant-A:category:bags:gen:58:page:1
```

Khi một sản phẩm chuyển danh mục, tăng generation cho **cả danh mục cũ và mới** nếu kết quả phụ thuộc các thay đổi đó. Reader dùng generation hiện hành để tránh đọc trang đã cũ. Key đời trước tự hết hạn theo TTL; phải dự báo dung lượng khi nhiều thế hệ cùng tồn tại.

**Một versioned cache key không xác minh được kết quả nếu reader lấy generation cũ từ một L1 stale**. Phạm vi lưu generation và cách đọc nó là phần của hợp đồng nhất quán, không chỉ là chi tiết đặt tên key.

## 12. TTL, eviction và mất floor: ranh giới bảo đảm

TTL và version guard giải quyết hai vấn đề khác nhau:

| Công cụ | Hữu ích cho | Không tự giải quyết |
| --- | --- | --- |
| **TTL** | Giới hạn tuổi tái sử dụng payload, giảm tác động invalidation thất lạc | Chặn một writer cũ đến muộn ngay sau TTL/invalidation |
| **CAS dựa vào revision của value hiện có** | Chặn put rev thấp khi value mới vẫn ở cache | Chặn stale fill khi key đã bị xóa/evict |
| **Floor/tombstone** | Chặn put thấp hơn một version đã biết kể cả khi payload vắng mặt | Biết commit chưa được báo tới, hoặc sống sót nếu marker mất |
| **Revision nguồn/đọc mạnh** | Xác minh version có thẩm quyền theo mục tiêu | Tự giảm tải nguồn như cache |
| **Generation namespace** | Đổi nhanh tập key dùng chung mà không phải quét từng key | Không đảm bảo reader luôn lấy generation hiện hành |
| **Invalidation sau commit** | Làm lạnh cache ngay khi biết thay đổi nguồn | Stale fill của request bắt đầu trước commit, hoặc replica lag |

**Không đặt TTL cho floor tùy tiện bằng TTL của payload.** Nếu payload TTL là 30 giây nhưng một request nạp nguồn có thể bị treo lâu hơn 30 giây và ghi muộn, floor hết hạn quá sớm sẽ mở lại cửa cho dữ liệu cũ.

Trong Redis, nếu floor cũng là một key chịu eviction/mất dữ liệu, bảo đảm “đã biết revision 12 thì không bao giờ nhận rev 11” chỉ đúng **khi marker vẫn được giữ và đọc chính xác**. Với hệ thống cần cam kết mạnh, nên đặt version registry tại tầng bền vững/nhất quán hơn hoặc xác minh revision tại nguồn trên đường quan trọng. Đừng giữ floor vĩnh viễn cho vô số key mà không có kế hoạch dung lượng và dọn dẹp.

## 13. Cache nhiều tầng và read replica

Một hệ thống thường có:

```text
Client -> API -> Caffeine L1 -> Redis L2 -> PostgreSQL replica/primary
```

Redis L2 có CAS nhưng L1 chỉ lưu value bình thường có thể tạo các tình huống:

- Redis đã nâng floor lên rev 12, nhưng **Caffeine L1 vẫn chứa rev 11** và tiếp tục trả tới TTL.
- L1 hết hạn, đọc Redis miss, rồi tải lại rev 11 từ **replica đang trễ**; Redis CAS từ chối, nhưng API có thể vẫn trả rev 11 nếu bỏ qua kết quả từ chối.
- Một instance mới nối lại fan-out bị mất event, nên không biết phải làm mất hiệu lực L1 rev 11.
- Nếu floor được lưu ở Redis nhưng Redis failover làm mất write chưa bền vững, barrier rev 12 có thể bị thất lạc.

Để đáp ứng freshness contract:

1. Xác định **mức mới tối thiểu** mà mỗi request cần. Với yêu cầu đọc ngay sau ghi, có thể truyền `minRevision=12` hoặc consistency token từ kết quả commit.
2. L1/L2 chỉ được trả mục có revision **đạt điều kiện tối thiểu** và chưa vượt thời hạn độ mới.
3. Nếu cache chưa đạt, đọc nguồn phù hợp: primary hoặc replica đã bắt kịp revision cần thiết.
4. Nếu không thể xác minh trong thời hạn, xử lý timeout/fail-closed hoặc fallback theo nghiệp vụ; **không giả định một số revision thấp là đủ**.
5. Trong trường hợp không có token, vẫn cần CDC/invalidation/TTL và quan sát để đạt SLO độ mới, nhưng không khẳng định mức nhất quán mạnh hơn thiết kế cung cấp.

### Không đánh đồng “không đi lùi” với “không có stale response”

Cache có thể luôn tăng revision từ 10 lên 11, không bao giờ ghi lùi, nhưng nguồn đã ở revision 12 mà sự kiện chưa tới. Cache lúc này vẫn chứa 11 hợp lệ theo **thông tin nó biết**, nhưng **đã stale so với nguồn**.

Ngay cả khi floor=12, một request đã lấy rev 11 vào bộ nhớ và chuẩn bị trả trước khi floor tăng có thể hoàn tất response sau đó. CAS chặn **ghi vào cache** nhưng không thể tự sửa những response đang bay trên mạng. Muốn bảo đảm phiên bản tối thiểu trong response, phải kiểm tra revision ở ranh giới phục vụ/đường có thẩm quyền theo hợp đồng.

## 14. Đo lường đúng thay vì chỉ theo dõi hit rate

Một hệ thống có version guard cần quan sát cả hiệu quả cache và tình huống xung đột:

| Metric/đo lường | Ý nghĩa |
| --- | --- |
| `cache_put_rejected_total{reason="older_than_floor"}` | Số lượt nạp bị từ chối do nguồn/loader cũ hơn version đã biết |
| `cache_put_rejected_total{reason="older_than_cached"}` | Số lượt bị từ chối vì cache đã có version mới hơn |
| `cache_floor_advance_total` | Tần suất nâng floor theo sự kiện/ghi nguồn |
| `cache_revision_gap` (sampling) | Khoảng cách giữa version cache và version nguồn ở mẫu được đối chiếu |
| `cache_stale_response_total` (có đối chiếu) | Response thấp hơn minRevision yêu cầu hoặc nguồn tại thời điểm đo |
| `cache_invalidation_lag` | Thời gian từ commit tới lúc floor được nâng/các tầng bị invalidation |
| `source_replica_lag` | Tìm nguyên nhân load về bản cũ dù cache đã bị xóa |
| Cache hit/miss, load time, p95/p99 latency | Chi phí hiệu năng của việc từ chối kết quả cũ và tải lại |
| Redis/Caffeine memory, eviction, key count | Chi phí giữ payload, tombstone/floor và các generation |
| CDC consumer lag/retry/DLQ | Phát hiện sự kiện tới muộn hoặc bị bỏ sót |
| `min_revision_read_failure_total` | Số lượt không thể đáp ứng consistency token cần thiết |

Đừng tạo metric label theo mọi `tenantId`, `productId` hoặc revision riêng lẻ vì cardinality rất cao. Có thể nhóm theo cache region, loại xung đột và endpoint; khi điều tra một đối tượng, dùng log/tracing có giới hạn truy cập và tránh ghi payload nhạy cảm.

**Hit rate cao không chứng minh version hợp lệ.** Nếu cache chứa rev 11 và luôn hit trong khi nguồn rev 12, hit rate có thể 99,9% nhưng độ mới không đạt yêu cầu.

## 15. Ma trận kiểm thử race và sự cố

Trước khi bật version guard, phải **ép các tình huống đồng thời xảy ra**, không chỉ thử các thao tác tuần tự.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| R1 load rev 11 chậm, R2 load rev 12 nhanh và ghi trước | R1 không ghi đè cache rev 12 |
| Writer commit rev 12, invalidation xóa key, R1 rev 11 ghi sau | Floor/tombstone khiến R1 bị từ chối |
| Event rev 13 tới trước rev 12 | Floor vẫn =13; event cũ không làm giảm floor |
| Cache chứa rev 13, nhận event rev 12 | Không xóa vô ích value rev 13 nếu logic cho phép giữ |
| Cache key đã hết hạn/evicted sau khi biết rev 12 | Vẫn chặn rev 11 trong cửa sổ bảo đảm đã định |
| Redis floor marker bị xóa/mất sau failover | Phát hiện giảm bảo đảm, có đường phục hồi/chặn phục vụ stale theo policy |
| Chuyển từ UPDATE sang DELETE rev 13 | Reader rev 12 không được hồi sinh đối tượng đã xóa |
| Tái tạo ID sau DELETE | Incarnation/generation mới không bị nhầm với bản cũ |
| Nạp từ replica còn ở rev 11 khi yêu cầu minRevision=12 | Không trả/cached rev 11 như thể đáp ứng yêu cầu |
| Caffeine instance B bỏ lỡ invalidate | TTL/version validation/fan-out bảo đảm không vượt độ mới đã chấp nhận |
| Dữ liệu phụ thuộc hai bảng | Version/generation bao phủ cả hai, không chỉ bảng chính |
| Hai request Redis cùng GET v10 rồi PUT v11/v12 | Atomic script bảo đảm cuối cùng không xuống v11 |
| Script Lua nhận revision vượt dải số chính xác | Bị từ chối/đổi encoding, không so sánh sai |
| Cache lỗi trong lúc PUT | Không giả định PUT thành công; fallback hoặc retry đúng theo consistency contract |
| Hàng loạt key đổi generation | Memory/eviction/stampede vẫn trong ngưỡng vận hành |
| Spring `@Cacheable` cache hit khi actor mất quyền | Quyền vẫn được kiểm tra tại ranh giới chạy cho cả hit và miss |

Có thể mô phỏng bằng latch/barrier trong test:

```text
R1: đọc nguồn rev=11 -> pause trước cache put
W:  commit rev=12, consumer advance floor -> hoàn tất
R2: đọc rev=12, putIfFresh -> PASS
R1: resume, putIfFresh rev=11 -> REJECT
Assert: cache đọc lại chỉ có rev >= 12
```

**Kiểm thử lại với thứ tự khác:** R1 put trước khi consumer nâng floor phải khiến consumer xóa rev 11; không được chỉ test một interleaving. Với multi-instance, cần chạy qua Redis thật hoặc môi trường gần giống để kiểm chứng atomicity trên cùng shard và ranh giới key trong Redis Cluster.

## 16. Quy trình áp dụng phiên bản cho một cache hiện có

1. **Xác định giá trị cần bảo vệ:** một entity, một aggregate, kết quả tìm kiếm hay cache quyết định nghiệp vụ? Xác định các trường/bảng phụ thuộc.
2. **Chọn nguồn phiên bản đáng tin:** một revision tăng đơn điệu trong transaction hoặc generation bao phủ đúng toàn bộ phụ thuộc.
3. **Thiết kế envelope và key:** có `schemaVersion`, `sourceRevision`/generation và `tenantId`/biến thể cần thiết; định nghĩa chính xác so sánh.
4. **Xác định mức cam kết:** chỉ không đi lùi khi cache còn value, hay chặn stale fill sau invalidation, hay cần read-after-write ở response?
5. **Chọn cơ chế nguyên tử:** Redis CAS/script; Caffeine per-key compute; hoặc versioned keys với pointer an toàn.
6. **Nếu có invalidation:** đảm bảo event sau commit mang revision, advance floor **trước hoặc cùng thao tác evict** theo cơ chế nguyên tử.
7. **Xử lý key trống và DELETE:** lưu floor/tombstone đủ bền, xác định retention, incarnation và quy tắc cleanup.
8. **Bao phủ nhiều tầng:** Redis, Caffeine và replica đọc không được âm thầm phục vụ/đặt lại revision cũ.
9. **Thử race bằng interleaving cố ý**, failover, replay event, out-of-order, key eviction, timeout và rolling deployment.
10. **Đo hiệu quả và độ mới:** tỷ lệ reject, load lại, revision gap, p95/p99 latency, QPS nguồn, memory floor keys và freshness SLO.

### Bài tập: chặn kết quả cũ của tồn kho hiển thị

Một API xem tồn kho tham khảo dùng Redis + Caffeine trên 4 instance:

```text
T0: DB stock=10, rev=20. Cache đang trống.
T1: Reader A đọc từ replica được stock=10, rev=20; xử lý chậm.
T2: Writer commit DB stock=7, rev=21.
T3: CDC báo rev=21, consumer xóa Redis key.
T4: Reader B đọc primary thấy stock=7, rev=21, ghi cache.
T5: Reader A gửi kết quả stock=10, rev=20 để ghi cache.
```

Hãy trả lời:

1. Nếu `A` và `B` dùng `SET` vô điều kiện, trạng thái cuối có thể sai thế nào?
2. Một CAS chỉ so với value hiện có có chặn được `A` khi key đã bị xóa ở T3 không? Điều gì xảy ra nếu B chưa kịp ghi?
3. Thiết kế `floorKey` và `valueKey`, chỉ ra event rev 21 cần làm gì và vì sao.
4. Nếu event rev 20 đến sau rev 21, floor và cache thay đổi ra sao?
5. Nếu replica vẫn ở rev 20 khi API yêu cầu `minRevision=21`, đường đọc nào được phép trả lời?
6. Nếu Redis mất floorKey do eviction, bảo đảm nào không còn?
7. Việc cache có rev 21 có cho phép **bán** 7 đơn vị hàng mà không kiểm tra kho chính không? Vì sao?
8. Đặt metric/test nào để xác nhận không có write regression trong rollout?

**Gợi ý:** (1) A có thể ghi stock=10 sau B khiến cache lùi rev 20. (2) Nếu B chưa ghi, cache trống không có version để so; phải giữ floor 21 hoặc một cơ chế tương đương. (3) Event tăng floor lên 21 và xóa payload thấp hơn 21; A phải bị từ chối. (4) Floor không giảm. (5) Với `minRevision=21`, không được trả rev 20 như bản hợp lệ; đọc primary hoặc đợi replica bắt kịp, nếu không được thì xử lý theo hợp đồng lỗi. (7) Quyết định giữ/bán hàng cần thực thi tại kho có thẩm quyền, không chỉ từ cache xem tồn kho.

## Kết luận

**Phiên bản dữ liệu giúp cache nhận ra kết quả đến muộn và ngăn phiên bản cũ ghi đè phiên bản mới** — nhưng chỉ khi revision thực sự phản ánh thứ tự cập nhật của đúng phạm vi dữ liệu, và kiểm tra/ghi được thực hiện **nguyên tử**. Nếu key đã bị xóa hoặc eviction, so với payload hiện có không đủ: cần **version floor, tombstone hoặc generation** để chặn stale fill sau invalidation. Redis có thể thực hiện CAS/floor atomically bằng script phù hợp; Caffeine chỉ kiểm soát trong từng instance; Spring Cache mặc định không tự tạo fencing. Cuối cùng, CDC lag, read replica, nhiều tầng cache, TTL và response đang xử lý vẫn quyết định độ mới mà người dùng thấy. Thiết kế đúng phải kết hợp **phiên bản, invalidation, kiểm tra nguồn khi cần và đo freshness thực tế**, chứ không chỉ dựa vào hit rate.
