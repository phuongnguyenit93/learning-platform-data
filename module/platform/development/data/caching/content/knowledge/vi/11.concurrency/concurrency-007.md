# Cập nhật có điều kiện và so sánh phiên bản

Khi nhiều request cùng đọc và ghi một khóa, **kết quả hoàn tất sau cùng không nhất thiết là dữ liệu mới nhất**. Một request có thể đọc phiên bản cũ, xử lý chậm, rồi ghi đè kết quả vừa được cập nhật bởi request khác. Redis, Caffeine hay Spring Cache có thể giảm độ trễ đọc, nhưng thao tác `put` thông thường không tự hiểu thứ tự phiên bản nghiệp vụ.

**Cập nhật có điều kiện** là cách chỉ cho phép thay đổi trạng thái khi một điều kiện còn đúng tại thời điểm cập nhật. Ví dụ, “chỉ đổi từ phiên bản 17 sang 18 nếu bản ghi hiện vẫn là 17”, hoặc “chỉ nạp cache phiên bản 18 nếu cache chưa biết phiên bản 19”. Khi so sánh và ghi được thực hiện **nguyên tử**, ta giảm nguy cơ *lost update*, *stale overwrite* và một số race khi invalidation.

Bài thuộc chương **Đồng thời** của module **DATA_CACHING**. Ta sẽ đi từ CAS (*compare-and-set*), optimistic locking ở nguồn, kiểm tra revision khi nạp cache, tới cách triển khai với **Redis, Caffeine và Spring Cache**. Bài cũng giải thích giới hạn của TTL, eviction, invalidation, cache stampede và cache phân tán; mục tiêu là **giảm độ trễ và tải nguồn trong khi giữ tính đúng đắn, độ mới và dung lượng**.

## 1. Vì sao cùng một khóa có thể bị ghi sai?

Giả sử PostgreSQL đang lưu sản phẩm:

```text
tenantId = tenant-A
productId = p-42
priceMinor = 250000
revision = 17
```

Hai người quản trị mở biểu mẫu ở cùng phiên bản 17. Người A đổi giá thành 240.000, người B đổi thành 230.000. Nếu cả hai thao tác chỉ thực hiện:

```sql
UPDATE products
SET price_minor = :new_price
WHERE tenant_id = :tenant_id AND id = :product_id;
```

Cập nhật đến sau có thể ghi đè cập nhật trước **mà không phát hiện đã có thay đổi đồng thời**. Đây là một dạng *lost update*.

Tương tự, hai request cache-aside đều miss, đọc DB ở những thời điểm khác nhau và ghi Redis:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as PostgreSQL
    participant W as Writer
    participant B as Request B
    participant C as Redis
    A->>DB: SELECT product -> rev=17
    W->>DB: UPDATE và COMMIT -> rev=18
    B->>DB: SELECT product -> rev=18
    B->>C: SET rev=18
    A->>C: SET rev=17 (đến muộn)
    Note over C: Cache quay ngược về bản cũ
```

Ở đây không nhất thiết có *lost update* trong database: DB đã có revision 18 đúng. Nhưng **cache bị ghi lùi** bởi kết quả cũ. Hai vấn đề có hình thức giống nhau nhưng yêu cầu cơ chế bảo vệ ở **hai tầng khác nhau**.

### Hai bất biến khác nhau

1. **Bất biến nguồn:** Một thay đổi nghiệp vụ chỉ commit nếu revision của bản ghi nguồn còn đúng điều kiện mong đợi.
2. **Bất biến cache:** Một candidate có revision nhỏ hơn revision mà cache đã biết không được ghi đè bản mới hơn.

Một hệ thống có thể thỏa bất biến nguồn nhưng vẫn sai ở cache nếu `SET` vô điều kiện; cũng có thể cache luôn tăng revision trong khi DB bị lost update nếu nguồn không cưỡng chế điều kiện.

## 2. Cập nhật có điều kiện là gì?

**CAS – compare-and-set** thường có dạng:

```text
compareAndSet(key, expectedVersion, newValue, newVersion):
    atomically:
        if currentVersion(key) != expectedVersion:
            return CONFLICT
        write newValue with newVersion
        return SUCCESS
```

Điểm quyết định là **so sánh và thay đổi phải nguyên tử đối với trạng thái được bảo vệ**. Nếu thực hiện `GET`, kiểm tra tại ứng dụng, rồi `SET` ở request mạng khác, dữ liệu có thể thay đổi giữa hai bước.

Cần phân biệt hai kiểu điều kiện:

| Kiểu | Điều kiện | Khi nào dùng |
| --- | --- | --- |
| **CAS theo phiên bản mong đợi** | `current == expected` | Khi một command muốn sửa chính bản mà người dùng đã đọc, nhằm phát hiện xung đột |
| **Chỉ nhận bản không cũ hơn** | `candidateRevision >= currentRevision`, hoặc `>` khi cần | Khi nạp/cache refresh từ nguồn có thể hoàn tất sai thứ tự |
| **Fencing theo mốc tối thiểu** | `candidateRevision >= knownFloor` | Khi cache key có thể đang trống vì xóa/eviction nhưng hệ thống đã biết phiên bản mới hơn tồn tại |

Cả ba đều là **cập nhật có điều kiện**, nhưng không thể thay thế nhau tùy tiện. Một `expectedVersion` được client gửi không phải bằng chứng quyền ghi; vẫn phải xác thực actor, kiểm tra tenant và ràng buộc nghiệp vụ.

### Ba kiểu kết quả nên biểu diễn rõ ràng

```text
APPLIED   -> đã thay đổi trạng thái theo điều kiện
CONFLICT  -> revision hiện tại khác điều kiện mong đợi
ERROR     -> không biết chắc thao tác đã hoàn tất do lỗi hạ tầng/timeout
```

**Đừng biến timeout thành CONFLICT hoặc SUCCESS.** Một lệnh mạng có thể đã được xử lý ở server nhưng response bị mất. Khi cần retry, phải có cách đọc lại trạng thái, idempotency key hoặc hợp đồng phục hồi đúng.

## 3. Lựa chọn phiên bản để so sánh

Phiên bản hữu ích phải được tạo và duy trì bởi **nguồn có thẩm quyền** với phạm vi rõ ràng.

| Ứng viên | Có phù hợp để so mới/cũ không? | Lưu ý |
| --- | --- | --- |
| `revision BIGINT` tăng trong transaction ghi một entity | **Có**, khi mọi đường ghi đều tuân thủ | Optimistic locking hoặc cập nhật có điều kiện |
| Revision của aggregate gồm nhiều bảng | **Có**, nếu tăng khi mọi phụ thuộc thay đổi | Phù hợp cache DTO ghép nhiều bảng |
| Generation/epoch của một tập truy vấn | **Có**, để đổi namespace cho list/search | Có thể gây cold cache hàng loạt |
| `updated_at` timestamp | **Có điều kiện** | Độ phân giải, lệch đồng hồ và thứ tự commit có thể gây trùng/sai |
| Kafka offset | **Chỉ có ý nghĩa trong cùng partition** | Không là thứ tự toàn cục giữa topic/partition |
| Hash nội dung | **Không thể xác định thứ tự** | Cùng hash giúp nhận diện nội dung, không nói bản nào mới hơn |
| `schemaVersion` của JSON/DTO | **Không** | Version cấu trúc, không phải version dữ liệu |
| TTL còn lại | **Không** | Nói về thời hạn lưu, không về thứ tự commit |

**Phạm vi so sánh:** revision của sản phẩm `tenant-A/p-42` không được đem so với revision của `tenant-B/p-42`. Key đa tenant phải chứa tenant và tài nguyên, đồng thời kiểm tra phân quyền trên cả cache hit và miss.

Nếu giá sản phẩm được tạo từ `products`, `prices` và `tenant_discounts`, revision của riêng hàng `products` chưa chắc bao phủ toàn bộ kết quả. Có thể cần **aggregate revision**, version vector có quy tắc rõ, hoặc generation của tập phụ thuộc.

### Trường hợp ABA: nội dung quay lại như cũ không có nghĩa version cũ

```text
revision=10: status=ACTIVE
revision=11: status=PAUSED
revision=12: status=ACTIVE
```

Một request cũ mang `status=ACTIVE` từ revision 10 trông giống revision 12 về mặt nội dung, nhưng **không được xem là bản mới** chỉ vì các field bằng nhau. Vì trạng thái đã trải qua thay đổi trung gian, phải so revision, không chỉ so value hoặc hash.

Khi ID có thể được xóa và tái sử dụng, cũng cần **incarnation/generation** để phân biệt “đối tượng cũ” với “đối tượng mới cùng ID”. Không để một event đến muộn của incarnation trước ghi đè incarnation sau.

## 4. Optimistic locking trong database: nơi bảo vệ cập nhật nghiệp vụ

Ví dụ command đổi giá với expectedRevision được đọc trước đó. Trong PostgreSQL:

```sql
UPDATE products
SET price_minor = :new_price_minor,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND id = :product_id
  AND revision = :expected_revision
RETURNING revision;
```

- Nếu trả về **một hàng** và giao dịch commit thành công, ứng dụng biết revision mới.
- Nếu không trả hàng, bản ghi có thể không tồn tại, không thuộc phạm vi tenant hoặc revision đã đổi; cần phân biệt theo chính sách bảo mật/ứng dụng.
- Nếu transaction rollback, không được báo ghi thành công hay phát invalidation cho thay đổi chưa commit.
- Nếu command phải sửa nhiều hàng, các invariant khác vẫn cần được kiểm tra trong **cùng giao dịch** theo cơ chế isolation/lock phù hợp.

Hai request cùng `expectedRevision=17` cùng muốn đổi giá: khi DB cưỡng chế điều kiện, **không thể cả hai cùng sửa từ 17 thành 18 thành công**. Request còn lại phải xử lý xung đột, thường bằng tải lại trạng thái và yêu cầu quyết định mới.

### Spring Data JPA và `@Version`

Trong Spring Data JPA, một entity có thể dùng trường `@Version` để hỗ trợ optimistic locking:

```java
@Entity
public class Product {
    @EmbeddedId
    private ProductId id;

    @Version
    private Long revision;

    private long priceMinor;

    public void changePrice(long priceMinor) {
        this.priceMinor = priceMinor;
    }
}
```

Khi entity bị cập nhật qua luồng ORM phù hợp, provider kiểm tra version trong thao tác ghi và có thể ném `OptimisticLockException` hoặc ngoại lệ Spring tương ứng khi xung đột. Phải xác minh quy tắc mapping, khóa, transaction và handling của phiên bản ứng dụng thực tế.

**Cảnh báo:** một lệnh SQL trực tiếp, bulk update hoặc hệ thống import **không tự tuân thủ `@Version`** chỉ vì entity có annotation đó. Tất cả writer cần cùng hợp đồng revision hoặc cơ chế chống lost update ở DB.

Đây là **bảo vệ nguồn**. Sau khi commit, cache vẫn phải được invalidated hoặc cập nhật theo version; `@Version` trên entity không tự khiến Redis biết cách so revision.

## 5. Vì sao kiểm tra bằng hai lệnh GET rồi SET không đủ?

Một đoạn logic dễ thấy:

```text
current = redis.GET(key)
if candidate.version >= current.version:
    redis.SET(key, candidate)
```

Giả sử hai worker:

```mermaid
sequenceDiagram
    participant A as Worker A rev=17
    participant B as Worker B rev=18
    participant C as Redis
    A->>C: GET -> rev=16
    B->>C: GET -> rev=16
    B->>C: SET -> rev=18
    A->>C: SET -> rev=17
    Note over C: Điều kiện từng worker từng đúng, nhưng kết quả cuối sai
```

Đó là khoảng đua **TOCTOU – time of check to time of use**. Tính nguyên tử phải thuộc **cùng nơi lưu trạng thái cần bảo vệ**.

Trong một JVM, có thể dùng thao tác nguyên tử theo key trong cấu trúc concurrent map. Với Redis chia sẻ giữa nhiều instance, có thể dùng **Lua script** hoặc cơ chế `WATCH`/`MULTI`/`EXEC` với retry. Với database, dùng một câu `UPDATE ... WHERE revision = expected` hoặc transaction có khóa/phân lập phù hợp.

**Không dựa vào một khóa Java `synchronized` để bảo vệ Redis trước nhiều instance.** Mỗi instance có bộ khóa riêng, nên không tránh được write regression toàn cụm.

## 6. Redis: ghi cache nếu candidate không cũ hơn

Với cache-aside, một candidate có revision từ nguồn có thể đến trễ. Có thể lưu Redis hash:

```text
cache key: product:v3:t:tenant-A:id:p-42
hash fields:
  revision = 18
  payload  = {"id":"p-42","priceMinor":240000}
TTL: 60 giây
```

Ví dụ Lua script nguyên tử nhận candidate nếu key trống hoặc revision incoming **lớn hơn** bản đang có; với revision bằng nhau, coi như đã có bản tương đương và **không reset TTL**.

```lua
-- put_if_newer.lua
-- KEYS[1] = Redis hash key
-- ARGV[1] = candidateRevision, số nguyên trong dải so sánh chính xác
-- ARGV[2] = serializedPayload
-- ARGV[3] = ttlMilliseconds, nguyên dương

local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])
if incoming == nil or ttlMs == nil or ttlMs <= 0 then
    return redis.error_reply('Invalid revision or TTL')
end

local currentText = redis.call('HGET', KEYS[1], 'revision')
if currentText then
    local current = tonumber(currentText)
    if current == nil then
        return redis.error_reply('Invalid cached revision')
    end

    if incoming < current then
        return 0 -- REJECT_OLDER
    end
    if incoming == current then
        return 2 -- SAME_REVISION; không ghi đè hoặc gia hạn TTL
    end
end

redis.call('HSET', KEYS[1],
    'revision', ARGV[1],
    'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], ttlMs)
return 1 -- APPLIED
```

**Ý nghĩa và giới hạn:**

- Redis chạy một Lua script như một thao tác nguyên tử đối với các key được dùng trong script tại shard liên quan; request đồng thời không chen vào giữa `HGET` và `HSET` của script.
- Giá trị `revision` lấy từ **nguồn có thẩm quyền**, không phải một biến đếm tự tăng tùy tiện tại mỗi API instance.
- Script chỉ so với **giá trị vẫn tồn tại**. Nếu key bị `DEL`, expire hoặc eviction, nó **không biết** cache trước đó đã thấy revision cao hơn.
- Revision bằng nhau được bỏ qua để tránh một candidate khác nội dung nhưng cùng revision ghi đè; nếu hệ thống có thể sinh **payload khác nhau cùng revision**, hợp đồng version **chưa đủ**.
- Lua `tonumber` dùng số có giới hạn độ chính xác: cần giữ revision trong dải nguyên có thể so chính xác (chẳng hạn **0 đến nhỏ hơn `2^53`**) hoặc thiết kế phép so chuỗi/số nguyên chính xác phù hợp.
- Phải đồng bộ schema version và serializer: script dùng **Redis hash** `revision`/`payload`; không được dùng cùng key với adapter Spring Cache đang ghi một chuỗi JSON khác định dạng.
- Kiểm tra độ lớn payload, TTL, namespace và quyền truy cập ở tầng ứng dụng; script không thay thế các điều kiện đó.

### Tại sao không tự gọi `SET NX` hoặc `SET XX`?

`SET NX` chỉ ghi nếu key chưa tồn tại, còn `SET XX` chỉ ghi nếu key đã tồn tại. Hai điều kiện này **không so phiên bản nghiệp vụ**. `NX` có thể từ chối một bản mới cần thay thế bản cũ; `XX` có thể chấp nhận bản cũ đến muộn khi key tồn tại.

Nếu muốn CAS theo revision, cần cơ chế kiểm tra revision thực sự. Không coi các tùy chọn kiểm tra sự tồn tại là phép thay thế cho so thứ tự.

## 7. Redis WATCH/MULTI/EXEC: CAS lạc quan với retry

Một cách khác để bảo vệ thay đổi trên Redis là **optimistic transaction** với `WATCH`:

```text
WATCH key
current = HGET key revision
if condition fails:
    UNWATCH
    return CONFLICT

MULTI
HSET key revision candidateRevision payload candidatePayload
PEXPIRE key ttlMs
EXEC
```

Nếu `key` thay đổi sau `WATCH` trước `EXEC`, lệnh `EXEC` sẽ không thực thi nhóm lệnh; ứng dụng **phải kiểm tra kết quả và retry hoặc trả conflict có giới hạn**. Cần đảm bảo cùng một kết nối Redis giữ trạng thái `WATCH` đến `EXEC` và xử lý việc key hết hạn/thay đổi theo semantics của phiên bản Redis đang dùng.

Đây là **mã giả**, không phải lệnh nguyên xi có thể paste để dùng trong production. Triển khai cần xử lý:

- Retry có **giới hạn** với backoff/jitter, tránh một key nóng gây vòng lặp vô hạn.
- Lỗi mạng sau `EXEC` có thể khiến kết quả **không rõ**: không được mặc định transaction chưa chạy.
- Khi điều kiện không còn đúng, không retry bằng cách ép một candidate cũ trở thành “mới”; phải **nạp lại nguồn** hoặc báo conflict.
- Khi dùng Redis Cluster, các key trong transaction/script nhiều key phải cùng slot theo quy tắc Cluster.

**Chọn Lua hay WATCH?** Lua thích hợp khi muốn một phép kiểm tra và ghi đơn giản, nguyên tử trên Redis. `WATCH` hữu ích khi luồng so sánh có cấu trúc lạc quan và chịu được retry. Cả hai đều **không tạo giao dịch nguyên tử chung giữa Redis và PostgreSQL**.

## 8. Redis Cluster và CAS liên quan nhiều key

Nếu dùng thêm một **mốc phiên bản tối thiểu** `floor` và một key payload, cần bảo đảm script đọc/ghi cả hai key trên cùng Redis shard.

Ví dụ:

```text
product:{t-A:p-42}:floor
product:{t-A:p-42}:value
```

Phần trong dấu ngoặc nhọn là **hash tag** giúp Redis Cluster đặt hai key vào cùng slot. Key nên có cả tenant và ID đã chuẩn hóa. Không đặt một hash tag duy nhất cho **mọi sản phẩm của tenant A**, vì sẽ dồn tải về một slot dễ trở thành hot spot.

Với chỉ một key hash chứa revision và payload, script ở mục 6 xử lý một key nên không gặp vấn đề multi-key cross-slot. Khi thêm floor, cache generation hoặc nhiều key dẫn xuất, phải xác định nơi thực thi nguyên tử và ranh giới thật của bất biến.

Không tự coi việc gọi hai Lua script riêng biệt trên hai key khác slot là một giao dịch nguyên tử xuyên Redis Cluster. Nếu bảo đảm cần vượt một shard hoặc vượt Redis và DB, phải chuyển lên **một coordinator/nguồn có thẩm quyền** hoặc điều chỉnh thiết kế.

## 9. Chặn stale fill khi key đã bị invalidate

CAS chỉ so với **revision hiện có trong payload** vẫn có điểm yếu: một key trống không cung cấp thông tin về bản mới đã được biết trước đó.

```text
T0  Reader A load rev 17 từ DB, xử lý chậm
T1  Writer commit rev 18
T2  Invalidation xóa Redis value
T3  Reader A nhìn key trống, put_if_newer nhận rev 17
T4  Request sau nhận lại rev 17
```

Giải pháp là tách một **version floor**:

```text
product:{t-A:p-42}:floor = 18
product:{t-A:p-42}:value = absent
```

Khi sự kiện commit revision 18 tới, nâng `floor = max(floor, 18)`. Khi reader muốn nạp candidate rev 17, kiểm tra `candidate >= floor` trước khi ghi. **Kiểm tra floor và ghi candidate phải nguyên tử với nhau**, nếu không race vẫn tồn tại.

### Luồng nguyên tử mong muốn

```mermaid
flowchart TD
    A[Reader có candidate rev=17] --> B[Thao tác CAS tại Redis]
    B --> C{candidate >= floor?}
    C -->|Không| D[Từ chối; không ghi cache]
    C -->|Có| E{candidate >= currentRevision?}
    E -->|Không| D
    E -->|Có| F[Ghi giá trị có TTL]
    D --> G[Đọc lại nguồn nếu response cần độ mới]
    F --> H[Được phép phục vụ theo freshness policy]
```

Consumer invalidation và reader put phải chia sẻ cùng quy tắc:

```text
onSourceCommitted(revision):
    atomic:
        floor = max(floor, revision)
        if cachedValue.revision < floor:
            delete cachedValue

onCacheFill(candidate):
    atomic:
        if candidate.revision < floor:
            REJECT
        else if cachedValue exists and candidate.revision < cachedValue.revision:
            REJECT
        else:
            ACCEPT_IF_POLICY_ALLOWS
```

Điều cần lưu ý:

- Floor chỉ bảo vệ những revision **đã được biết**. Nếu CDC/event trễ, floor vẫn thấp hơn nguồn hiện tại.
- Nếu floor bị TTL/eviction hoặc mất sau failover, một candidate cũ có thể lại được nhận; phải định nghĩa retention và nơi lưu floor phù hợp với mức bảo đảm.
- Nếu DELETE làm đối tượng không tồn tại, nên giữ **tombstone revision** để ngăn sự kiện UPDATE cũ hồi sinh bản ghi.
- Nếu nhiều loại cache phụ thuộc bảng khác nhau, floor theo entity đơn có thể không đủ; cần generation/aggregate revision.
- Nếu CAS từ chối put, **request hiện tại vẫn có thể đang giữ candidate cũ trong bộ nhớ**. Muốn response không cũ hơn `minRevision` thì phải kiểm tra trước khi trả, có thể đọc lại từ primary hoặc trả lỗi.

Không nên triển khai floor cho mọi key mà không đo dung lượng: floor/tombstone không tự hết hạn có thể làm số key tăng mãi.

## 10. So sánh phiên bản trong Caffeine với `asMap().compute`

Caffeine là cache cục bộ theo JVM. Một cách chặn candidate cũ trong **cùng instance** là dùng thao tác nguyên tử theo key:

```java
import com.github.benmanes.caffeine.cache.Cache;
import java.util.concurrent.atomic.AtomicBoolean;

record VersionedProduct(long revision, ProductView value) {}

boolean putIfNewer(Cache<String, VersionedProduct> cache,
                   String key, VersionedProduct candidate) {
    AtomicBoolean accepted = new AtomicBoolean(false);

    cache.asMap().compute(key, (ignored, current) -> {
        if (current != null && candidate.revision() <= current.revision()) {
            return current;
        }
        accepted.set(true);
        return candidate;
    });

    return accepted.get();
}
```

Với một key, các lần `compute` liên quan được phối hợp nguyên tử theo cấu trúc map; một candidate `rev=17` không thể ghi đè `rev=18` **đang tồn tại trong instance đó**. Mẫu dùng biến đánh dấu để minh họa, cần xem lựa chọn API và cấu hình cache thực tế.

**Giới hạn cần nhớ:**

1. `asMap().compute` không biến cache ở instance A, B, C thành một vùng nguyên tử chung.
2. Khi mục đã expire hoặc eviction, `current` có thể là `null` và revision cũ được nhận.
3. Hàm `compute` nên **ngắn, không gọi DB/HTTP** bên trong vì việc tính lâu có thể gây contention; nạp dữ liệu trước rồi chỉ so và ghi trong thao tác nguyên tử.
4. Dùng **value bất biến** chứa revision và payload; đừng sửa object sau khi đã cache vì việc so trước đó không còn phản ánh trạng thái.
5. Redis L2 có floor không tự khiến Caffeine L1 trả bản đủ mới; phải thêm invalidation/fan-out, TTL hoặc kiểm tra revision khi đọc nếu yêu cầu.

**Phân biệt single-flight và CAS:** `cache.get(key, loader)` có thể giúp gộp các lần nạp cùng key trong một instance; nó không so revision nguồn theo mặc định. CAS chặn một số ghi lùi; nó không tự giảm số lần load khi nhiều cache miss xảy ra. Có thể cần **cả hai**.

## 11. Spring Cache: `@CachePut` không có CAS nghiệp vụ mặc định

Ví dụ:

```java
@CachePut(
    cacheNames = "productViewV3",
    key = "#result.tenantId() + ':' + #result.productId()"
)
public ProductView refreshProduct(UUID tenantId, UUID productId) {
    return repository.loadView(tenantId, productId);
}
```

`@CachePut` thực thi phương thức rồi ghi result vào cache theo cơ chế provider. Nếu request A tải revision 17 chậm hơn request B tải revision 18, một lần put vô điều kiện có thể **ghi rev 17 sau rev 18**.

Tương tự:

- `@Cacheable` phục vụ cache-aside, không đảm bảo dữ liệu mới nhất giữa nhiều instance.
- `@Cacheable(sync=true)` có thể hỗ trợ đồng bộ tính cùng key **theo khả năng của provider/phạm vi cache**, nhưng không phải CAS dựa trên sourceRevision toàn cụm.
- `@CacheEvict` xóa entry nhưng không giữ floor nếu không thiết kế thêm.
- TTL trong `CacheManager` chỉ giới hạn thời gian sử dụng, không chặn thao tác cũ đến muộn.
- `@Transactional` với DB không tự biến cập nhật Redis thành một commit nguyên tử chung.

Khi thật sự cần CAS/version guard, nên tạo **adapter cache có hợp đồng riêng**, dùng provider có thao tác nguyên tử thích hợp:

```java
public record Versioned<T>(long revision, T value) {}

public interface VersionedCache<K, V> {
    java.util.Optional<Versioned<V>> get(K key);

    // Chỉ nạp nếu không đi lùi so với revision/floor đã biết.
    PutOutcome putIfFresh(K key, Versioned<V> candidate);

    // Dùng sau khi nguồn commit và sự kiện đã xác thực.
    void advanceFloorAndInvalidate(K key, long committedRevision);
}

public enum PutOutcome {
    APPLIED, ALREADY_CURRENT, REJECTED_OLDER
}
```

Đường đọc dùng adapter này thay vì trộn `@CachePut` vô điều kiện trên **cùng key Redis hash** mà Lua CAS quản lý. Nếu Spring Data Redis serializer và Lua dùng hai kiểu lưu khác nhau, payload sẽ không đọc được hoặc không còn bảo đảm version.

## 12. Cập nhật có điều kiện tại nguồn và cache phải phối hợp đúng thứ tự

Một luồng command thay đổi giá:

```mermaid
flowchart TD
    A[Client gửi expectedRevision=17] --> B[Kiểm tra quyền và dữ liệu đầu vào]
    B --> C[DB transaction: UPDATE WHERE revision=17]
    C --> D{Commit thành công?}
    D -->|Không, conflict/rollback| E[Trả conflict hoặc lỗi phù hợp]
    D -->|Có, rev=18| F[Phát invalidation sau commit hoặc ghi outbox]
    F --> G[Consumer nâng floor và evict cache cũ]
    G --> H[Reader mới miss, đọc nguồn rev>=18]
    H --> I[putIfFresh nguyên tử]
```

Điều quan trọng:

1. **Nguồn dữ liệu** quyết định command có thành công không, thường bằng optimistic locking, ràng buộc DB hoặc transaction phù hợp.
2. **Chỉ sau khi commit** mới coi revision mới là bản chính thức.
3. Invalidation mang **revision đã commit**, tránh dùng revision giả định khi transaction có thể rollback.
4. **Cache guard** không được cho một reader cũ ghi lùi khi quá trình làm mới hoàn tất sai thứ tự.
5. **Đường đọc** vẫn cần hợp đồng freshness: một cache hit rev 17 trước khi event rev 18 đến có thể vẫn stale.

### Vì sao chỉ gọi `cache.put` trong transaction là nguy hiểm?

Nếu writer ghi value rev 18 vào Redis **trước khi DB commit**, rồi transaction rollback, cache có thể phục vụ bản chưa từng có hiệu lực ở nguồn. Ngược lại, xóa cache trước commit cho phép reader nạp bản cũ trở lại. Cần đặt rõ ranh giới **sau commit** và chấp nhận rằng hai hệ thống DB–cache không mặc nhiên cùng một giao dịch nguyên tử.

Khi cần giao sự kiện đáng tin cậy, **transactional outbox** có thể ghi thông điệp cùng transaction DB; một worker phát lại và consumer invalidation xử lý retry/idempotency. Điều này không làm thời điểm commit và thời điểm mọi cache sạch trở thành một thời điểm duy nhất; vẫn phải theo dõi lag.

## 13. Chọn `>` hay `>=` khi so phiên bản?

Một chi tiết nhỏ quyết định hành vi:

| Điều kiện | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| `incoming > current` | Chỉ thay khi revision tăng | Giữ giá trị/TTL cũ nếu cùng revision |
| `incoming >= current` | Cho phép viết lại cùng revision | Có thể reset TTL hoặc thay payload khác dù revision không đổi |
| `incoming == expected` | CAS kiểu optimistic mutation | Không nhất thiết đồng nghĩa incoming là revision mới hơn |
| `incoming >= floor` | Đáp ứng mốc tối thiểu đã biết | Chưa đảm bảo lớn hơn payload hiện có nếu không kiểm tra thêm |

**Khuyến nghị:** nếu một revision đại diện duy nhất cho một snapshot payload bất biến, với incoming bằng revision hiện có nên trả **ALREADY_CURRENT** và không ghi lại. Nếu cần refresh TTL sau khi xác minh lại tại nguồn dù revision không đổi, hãy thiết kế một thao tác **revalidation** riêng, ghi nhận thời điểm xác minh và giới hạn tuổi theo hợp đồng.

Ví dụ một loader đọc rev 17 từ replica đang trễ không nên vô tình gia hạn TTL của bản rev 17 chỉ vì đó là revision “bằng nhau”. Một lần xác minh từ primary đủ mới có ý nghĩa khác với việc copy value qua một tầng cache.

Với **negative cache**, `NOT_FOUND` cần được biểu diễn có trạng thái/version hoặc generation phù hợp; nếu nguồn đã tạo bản ghi rev 18, dấu âm cũ không được “nâng hạn” chỉ vì reader trước đó trả lại `NOT_FOUND`.

## 14. Khi CAS thất bại: retry hay trả conflict?

Không phải lần từ chối nào cũng cần retry.

### Command ghi nghiệp vụ

Nếu người dùng gửi `expectedRevision=17` nhưng DB đã có 18:

- **Không tự ghi đè lên 18** bằng cách đổi expectedRevision thành 18 rồi retry cùng giá trị cũ; như vậy lại tạo *lost update* về ngữ nghĩa.
- Đọc lại bản 18 và yêu cầu người dùng/luồng nghiệp vụ quyết định merge, hủy hoặc xác nhận thay đổi mới.
- Với API, có thể dùng HTTP `409 Conflict` hoặc `412 Precondition Failed` theo hợp đồng endpoint; nếu dùng `ETag/If-Match`, cần đảm bảo ETag thực sự gắn phiên bản cần bảo vệ.
- Với lệnh idempotent, dùng idempotency key để phân biệt retry của cùng yêu cầu với một command mới.

### Cache fill/refresh

Nếu candidate rev 17 bị từ chối vì đã có rev 18 hoặc floor 18:

- Đây thường là **kết quả mong đợi của concurrency**, không phải lỗi nghiêm trọng.
- Không được ghi đè chỉ để tăng hit rate.
- Nếu response không yêu cầu mới tuyệt đối, có thể hoàn tất theo mức stale đã công bố; ghi metric về rejected fill.
- Nếu response yêu cầu `minRevision=18`, **không được trả candidate 17**. Đọc lại từ nguồn phù hợp, hoặc trả lỗi/timeout có giới hạn.
- Tránh vô hạn retry khi replica chưa bắt kịp. Có thể chuyển sang primary, dùng backoff ngắn hoặc lỗi rõ ràng.

### Lỗi hạ tầng

Khi Redis timeout, không chắc script đã chạy hay chưa. Cần:

- Định nghĩa thao tác có tính idempotent khi retry.
- Đọc lại trạng thái hoặc dựa vào revision để xác minh nếu cần.
- Giới hạn retry và số request chờ.
- Không biến lỗi cache thành `NOT_FOUND` hay quyết định nghiệp vụ sai.
- Giữ metric tách **CONFLICT do phiên bản** và **ERROR do hạ tầng**.

## 15. TTL, eviction và ABA làm yếu bảo đảm thế nào?

TTL và eviction có thể **xóa thông tin mà CAS dựa vào**.

Ví dụ:

```text
T0 Redis value=rev18
T1 Redis value hết TTL hoặc bị eviction
T2 Reader cũ mang rev17 muốn nạp lại
T3 put_if_newer thấy key trống -> cho phép rev17
```

CAS chỉ so với payload đang tồn tại **không ngăn được T3**. Nếu cần bảo đảm “không đi lùi kể cả sau khi xóa”, phải có floor/tombstone/generation còn hiệu lực. Nhưng floor cũng có chi phí:

- Mỗi key floor tăng số key và memory.
- Nếu floor có TTL ngắn hơn thời gian tồn tại tối đa của request cũ, race vẫn có thể trở lại.
- Nếu Redis dùng chính sách eviction có thể loại floor, giới hạn cam kết phải được ghi rõ.
- Nếu Redis failover/mất write hoặc hệ thống phục hồi từ bản backup cũ, floor có thể lùi.
- Với ID được tái sử dụng, cần generation/incarnation để không so nhầm hai thực thể.

**Không đưa floor vào cache cùng chính sách evict thoải mái rồi hứa monotonic tuyệt đối.** Nếu mức bảo đảm mạnh là điều kiện bắt buộc, lưu version ở nơi đủ bền hoặc xác minh tại nguồn trước khi chấp nhận bản cũ.

Một trường hợp riêng là **TTL gia hạn theo truy cập**. Key nóng có thể sống lâu mà không xác minh lại nguồn; CAS bảo vệ thứ tự version đã nhận, **không bảo đảm có event phiên bản mới**. Cần thiết kế freshness/TTL và invalidation độc lập với CAS.

## 16. Kết hợp với cache stampede và nhiều instance

CAS **không tự giảm số lượng request cùng miss**. Khi một key Redis hết hạn, 50 instance có thể đồng thời đọc nguồn. CAS chỉ ngăn kết quả cũ ghi sau kết quả mới; 50 lượt truy vấn nguồn vẫn có thể đã xảy ra.

Các công cụ bổ sung:

1. **Single-flight per key trong từng instance**: Caffeine `get(key, loader)` hoặc một map promise/future có kiểm soát.
2. **Giới hạn nạp nguồn đồng thời**: semaphore, queue hữu hạn, timeout và backoff.
3. **Distributed coordination khi thật sự cần**: lock có TTL và fencing nếu worker cũ có thể tiếp tục sau khi lock hết hạn.
4. **TTL jitter và refresh sớm**: phân tán thời điểm cache miss, tránh nhiều key hết hạn cùng lúc.
5. **Version guard khi ghi**: dù có lock, vẫn chặn tác vụ mang revision thấp. Một lock hết hạn không bảo đảm worker cũ đã dừng.

### Lock và fencing token khác nhau thế nào?

Một distributed lock có thể hết hạn khi worker A đang gọi DB chậm. Worker B nhận lock mới rồi nạp dữ liệu mới. A sau đó tỉnh dậy và ghi kết quả cũ. **Chỉ kiểm tra “A từng có lock” không đủ.**

Một **fencing token** tăng đơn điệu được downstream kiểm tra trước khi ghi giúp từ chối worker có token cũ. Tuy nhiên, fencing token của lock **không tự đồng nghĩa với sourceRevision của dữ liệu**; phải định nghĩa rõ hai hệ thống version, chúng bảo vệ bất biến nào và nơi thực thi phép kiểm tra nguyên tử.

## 17. Ma trận test đồng thời nên triển khai

Các bài test tuần tự thường không phát hiện race. Hãy cố ý điều khiển thứ tự bằng latch/barrier hoặc một nguồn dữ liệu giả lập có thể tạm dừng.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai command cùng expectedRevision 17 | Chỉ một command DB commit chuyển từ 17; command còn lại nhận conflict |
| Reader A load rev 17 chậm, B load rev 18 nhanh | A không ghi đè rev 18 đang ở cache |
| CAS dùng GET rồi SET tách rời | Test tái hiện lỗi TOCTOU; triển khai thật dùng atomic mechanism |
| Key bị xóa sau commit rev 18, reader A rev 17 fill muộn | Floor 18 chặn rev 17 nếu hợp đồng yêu cầu |
| Event rev 19 đến trước rev 18 | Floor không giảm; event cũ không hạ cache |
| Cache value rev 18 bị eviction, request rev 17 tới | Hành vi đúng với retention của floor/hard contract |
| Caffeine A giữ rev 17, Redis đã có rev 18 | A không phục vụ ngoài mức stale được phép hoặc phải kiểm tra version |
| Loader thấy rev 17 từ replica khi `minRevision=18` | Không trả rev 17 như bản đáp ứng điều kiện |
| DELETE rev 19 đến sau UPDATE rev 18 | Rev 18 không được hồi sinh đối tượng |
| Xóa rồi tạo lại cùng ID | Generation/incarnation phân biệt bản mới với bản cũ |
| Hai candidate cùng revision nhưng payload khác | Phát hiện lỗi hợp đồng revision, không âm thầm thay payload |
| Redis script lỗi giữa đường/timeout | Không coi timeout là APPLIED; retry/đối soát có giới hạn |
| Redis Cluster có floor và value khác slot | Test phát hiện cấu hình cross-slot, không tuyên bố atomic |
| TTL của key bị reset khi ghi cùng revision | Không vô tình kéo dài stale age |
| Spring `@CachePut` vẫn ghi vô điều kiện | Không dùng chung key CAS nếu không có adapter phối hợp |
| 100 request cùng miss | Đo số lượt DB load, latency, reject và hiệu quả single-flight |
| Actor của tenant B truy cập key tenant A | Không được đọc/sửa key A; phân quyền thực thi trước cache |

Ví dụ bài test xen kẽ cụ thể:

```text
R1: SELECT từ nguồn -> rev 17; tạm dừng trước put
W:  UPDATE có điều kiện rev 17 -> rev 18; COMMIT
E:  consumer nâng floor lên 18 và evict value cũ
R2: đọc rev 18 từ nguồn; putIfFresh -> APPLIED
R1: tiếp tục put rev 17 -> REJECTED_OLDER
ASSERT: cache revision >= 18
```

Chạy thêm thứ tự:

```text
R1 put rev 17 trước
E nâng floor 18 sau
ASSERT: payload rev 17 bị xóa
R2 đọc rev 18 và put -> APPLIED
```

Với hệ thống phân tán, test dùng **Redis thật hoặc môi trường gần giống**, có nhiều kết nối/instance, restart và lỗi mạng; một mock đơn luồng không chứng minh tính nguyên tử khi deploy.

## 18. Quan sát CAS và đánh giá chi phí

Một thiết kế CAS đúng vẫn có thể làm hệ thống chậm nếu xảy ra conflict liên tục hoặc mọi miss đều chạy script nhiều lần.

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| `cache_conditional_put_total{outcome="applied"}` | Bao nhiêu candidate được chấp nhận? |
| `cache_conditional_put_total{outcome="rejected_older"}` | Có nhiều stale loaders hoặc event tới muộn không? |
| `cache_conditional_put_total{outcome="same_revision"}` | Có nhiều retry/nạp trùng không? |
| `db_optimistic_lock_conflict_total` | Người dùng/service thường xuyên ghi cùng bản cũ? |
| `cache_floor_advance_total` | Thay đổi phiên bản tới guard đủ đều đặn không? |
| `cache_revision_gap` qua sampling | Cache có thấp hơn nguồn nhiều không? |
| `cache_stale_response_total` | Response không đạt `minRevision` hoặc freshness contract? |
| `redis_script_latency` / retry/error rate | Guard nguyên tử có trở thành bottleneck không? |
| `db_query_qps`, p95/p99 source latency | CAS hoặc miss storm có làm quá tải nguồn không? |
| Caffeine/Redis eviction, TTL expiry, memory | Value/floor key có bị mất hoặc tốn dung lượng quá mức không? |
| CDC/event lag, invalidation failure | Vì sao floor không được nâng kịp commit? |

Không gắn hàng triệu `tenantId`, `productId` hoặc revision thành label metric. Dùng label hữu hạn theo cache region, operation và outcome; khi cần điều tra một key, dùng tracing/log có quyền truy cập và tránh log payload nhạy cảm.

### Ba câu hỏi khi thấy nhiều `REJECTED_OLDER`

1. **Đó có phải concurrency bình thường?** Một key nóng có thể có vài request cũ bị từ chối khi refresh chạy song song.
2. **Nguồn đọc có stale không?** Read replica lag có thể liên tục trả revision thấp khiến ứng dụng load vô ích.
3. **Có bug thứ tự/TTL không?** Một writer có thể ghi từ dữ liệu snapshot dài, một consumer dùng sai version, hoặc key không chứa đủ tenant/variant.

Một tỷ lệ từ chối cao chưa chắc là lỗi của CAS; nó thường là **tín hiệu hệ thống có cạnh tranh hoặc nguồn không đồng bộ**.

## 19. Bài tập: cập nhật tồn kho hiển thị dưới tải đồng thời

Một dịch vụ dùng PostgreSQL làm nguồn tồn kho có thẩm quyền, Redis L2 và Caffeine L1 ở ba instance. Các lượt xem tồn kho chỉ phục vụ hiển thị; thao tác giữ hàng phải thực hiện tại DB.

```text
DB: stock=10, revision=41
Redis: product:t-A:p-42 -> rev=41
Caffeine A/B/C: có thể giữ rev=41

T1  Admin A gửi expectedRevision=41, đổi stock=8
T2  Admin B gửi expectedRevision=41, đổi stock=7
T3  Một transaction thành công và tăng revision lên 42
T4  Consumer invalidation nâng floor=42, xóa payload rev=41
T5  Reader chậm từ trước T3 cố put rev=41
T6  Reader từ primary load rev=42, put cache
```

Hãy trả lời:

1. Vì sao hai lệnh `UPDATE stock = ...` không có điều kiện version có thể gây lost update?
2. Viết một câu SQL `UPDATE ... WHERE revision = 41` bảo đảm chỉ một yêu cầu thắng. Trả kết quả conflict thế nào?
3. Vì sao `Redis GET revision` rồi `SET` không đủ? So với Lua/WATCH.
4. Nếu consumer đã `DEL` payload nhưng chưa giữ floor, T5 có thể gây lỗi gì?
5. Với floor=42, put rev 41 và put rev 42 lần lượt phải trả outcome nào?
6. Nếu Caffeine B vẫn giữ rev 41, Redis CAS có tự làm B phục vụ rev 42 không?
7. Nếu nguồn replica chậm ở rev 41 khi API cần `minRevision=42`, response cần xử lý thế nào?
8. Có nên để một reader dùng `putIfFresh` rồi tự động trả bản rev 41 ngay cả khi thao tác put bị từ chối? Vì sao?
9. Những test xen kẽ và metrics nào chứng minh tính đúng đắn mà không làm tải DB tăng quá mức?
10. Khi báo cáo hàng đợi CDC bị trễ, cách nào xác định liệu cache có thể đảm bảo “mọi GET sau commit đều nhận rev 42” hay không?

**Gợi ý:** DB phải cưỡng chế điều kiện sửa từ revision 41; cache dùng CAS để không đi lùi sau khi biết rev 42. Một floor/tombstone cần thiết nếu phải chặn stale fill lúc key trống. L1 phải có cơ chế kiểm tra/invalidated riêng; nếu consistency token yêu cầu rev 42 thì không trả rev 41. Việc **giữ hàng** vẫn dùng thao tác có thẩm quyền tại DB, không dựa vào snapshot cache hiển thị.

### Checklist triển khai

- [ ] Xác định bất biến cần bảo vệ ở **DB** và ở **cache** riêng biệt.
- [ ] Revision thực sự tăng tại nguồn trong mọi đường ghi và đúng phạm vi entity/aggregate.
- [ ] CAS theo expectedVersion thực hiện nguyên tử, conflict được xử lý đúng.
- [ ] Cache put so candidate với current revision bằng Lua/WATCH hoặc atomic per-key API, không GET+SET tách rời.
- [ ] Có cơ chế floor/tombstone hoặc consistency policy cho trường hợp key bị xóa/eviction.
- [ ] Đã xử lý revision bằng nhau, ABA, DELETE/recreate, schema version và cache dẫn xuất.
- [ ] TTL/invalidation không vô tình cho phép hoặc gia hạn một kết quả cũ.
- [ ] Đã kiểm tra Caffeine L1, Redis L2 và read replica dưới tải nhiều instance.
- [ ] Xung đột do source/version và lỗi mạng/cache được phân biệt.
- [ ] Có test race cố ý, giới hạn retry, single-flight và metrics về source QPS, latency, stale reads.

## Kết luận

**Cập nhật có điều kiện và so sánh phiên bản là công cụ chống ghi đè do cạnh tranh, không phải một cách tăng TTL hoặc thay thế nguồn dữ liệu có thẩm quyền.** Ở nguồn, optimistic locking bảo vệ thay đổi nghiệp vụ; tại cache, atomic compare-and-set bảo vệ thứ tự nhận các kết quả nạp; khi key bị xóa, version floor/tombstone giúp chặn bản cũ hồi sinh nếu hệ thống cần mức bảo đảm đó. Redis có thể so–ghi nguyên tử bằng Lua hoặc WATCH đúng cách, còn Caffeine có thể bảo vệ từng instance bằng `compute`; Spring Cache annotation thông thường không tự thực hiện CAS. Luôn đặt các cơ chế này trong bối cảnh **CDC/invalidation sau commit, cache nhiều tầng, replica lag, TTL, eviction, stampede và yêu cầu độ mới của response**. Chỉ khi các bất biến và ranh giới được xác định rõ, cache mới giảm tải hiệu quả mà không đưa dữ liệu về phiên bản cũ.
