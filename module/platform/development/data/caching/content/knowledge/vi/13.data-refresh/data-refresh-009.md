# Ngăn kết quả làm mới cũ ghi đè phiên bản mới

## Mục tiêu học tập

Trong chương **Làm mới dữ liệu** của module **DATA_CACHING**, bài này giải quyết một lỗi tương tranh dễ bị bỏ sót: **lượt refresh bắt đầu trước hoặc đọc phiên bản cũ lại hoàn tất sau và ghi đè giá trị mới hơn trong cache**. Sau bài học, bạn có thể:

- Mô phỏng **out-of-order refresh**, **stale refill** và race giữa refresh, invalidation, ghi dữ liệu nguồn và eviction.
- Phân biệt **thời điểm bắt đầu/kết thúc request**, **thời điểm ghi cache**, **TTL**, **sourceVersion** và **generation/fencing token**.
- Thiết kế thao tác **conditional publish**: chỉ công bố kết quả refresh khi vẫn đáp ứng điều kiện về phiên bản và thế hệ.
- Nhận biết giới hạn của việc chỉ so `incomingVersion` với phiên bản đang nằm **trong cùng entry** khi entry đã bị xóa.
- Tổ chức refresh với **Caffeine, Redis, Spring Cache** và nhiều instance, không suy diễn rằng một tính năng refresh tự bảo đảm đúng thứ tự nghiệp vụ.
- Xử lý lỗi nguồn, bản đọc từ replica còn trễ, DELETE/RESTORE, refresh lặp, event đến sai thứ tự, timeout và quá tải.
- Viết kiểm thử đồng thời xác định được kết quả và đo stale write, version regression, refresh lag, origin QPS, p95/p99 và bộ nhớ.

## 1. Tình huống: refresh cũ hoàn tất sau refresh mới

Giả sử cache lưu giá sản phẩm `SKU-123`:

```json
{
  "sku": "SKU-123",
  "price": 990000,
  "sourceVersion": 41
}
```

Có hai tác vụ làm mới cùng key:

```text
T0  Cache đang giữ v41.
T1  Refresh A bắt đầu; nguồn trả v41, A xử lý chậm.
T2  Database commit cập nhật giá mới, version v42.
T3  Refresh B bắt đầu; nguồn trả v42.
T4  Refresh B hoàn tất trước và PUT cache = v42.
T5  Refresh A hoàn tất sau và PUT cache = v41.
T6  Người dùng đọc cache: thấy v41 dù nguồn đã có v42.
```

Đó là **ghi lùi phiên bản** (*version regression*) do thứ tự **hoàn thành** không khớp thứ tự **trạng thái nguồn**. Nếu code chỉ làm `cache.put(key, refreshed)` khi bất kỳ refresh nào kết thúc thành công, request chậm có thể xóa đi thành quả của request nhanh.

```mermaid
sequenceDiagram
    participant A as Refresh A
    participant B as Refresh B
    participant DB as Database
    participant C as Cache
    A->>DB: Read SKU-123
    DB-->>A: Product v41
    Note over A: Xử lý chậm
    B->>DB: Read SKU-123
    DB-->>B: Product v42
    B->>C: PUT v42
    Note over C: Cache hiện tại v42
    A->>C: PUT v41 (ghi không điều kiện)
    Note over C: Cache bị lùi về v41
```

**Mục tiêu của bài:** các tác vụ refresh cũ **không được phép làm cache đi lùi** hoặc khiến reader nhận lại dữ liệu đã bị invalidation theo chính sách nhất quán đã chọn.

### 1.1. Cache hit và TTL chưa đủ

- Entry có TTL còn 2 phút vẫn có thể chứa phiên bản **thấp hơn nguồn**.
- Refresh hoàn tất “thành công” chỉ nói rằng lời gọi nguồn trả kết quả; không nói đó là trạng thái mới nhất.
- Timestamp `cachedAt` mới hơn không có nghĩa `sourceVersion` cao hơn.
- Khóa chỉ ngăn một số luồng chạy song song trong phạm vi khóa; nó không tự ngăn dữ liệu cũ đi vào sau khi khóa hết hạn hay sau khi một sự kiện nguồn thay đổi.

## 2. Định nghĩa điều cần bảo vệ trước khi viết code

Có ít nhất ba yêu cầu khác nhau:

| Yêu cầu | Diễn giải | Kỹ thuật thường cần |
| --- | --- | --- |
| **Không ghi lùi phiên bản** | Một khi cache công bố v42, một refresh v41 đến sau không được thay thành v41 | So version và cập nhật nguyên tử |
| **Không tái tạo trạng thái bị invalidation** | Sau khi nguồn commit v42 và cache loại bản cũ, một tác vụ v41 đang chạy không được công bố như giá trị hợp lệ | Generation/fencing hoặc high-watermark độc lập |
| **Đọc đủ mới theo hợp đồng** | Reader sau một mốc nhất định phải thấy v42 hoặc biết không thể đáp ứng | Phiên bản nguồn, độ trễ event/replica, đường đọc và fallback |

Ba điều **không tương đương**. So version với entry hiện có giúp điều thứ nhất nhưng có thể thất bại ở điều thứ hai nếu entry vừa bị eviction. Và cả hai không tạo bảo đảm “luôn thấy thay đổi ngay khi DB commit” nếu consumer hoặc replica chưa đồng bộ.

### 2.1. Một invariant có thể kiểm chứng

Với **cùng aggregate** có phiên bản nguồn tăng đơn điệu:

```text
Nếu cache từng chấp nhận sourceVersion = V,
không công bố candidate có sourceVersion < V
trong phạm vi một chu kỳ quyền ghi chưa bị reset an toàn.
```

Nếu `V` chỉ được lưu trong value cache rồi value bị xóa, bằng chứng “đã thấy V” biến mất. Vì vậy một hệ thống có DELETE, TTL hoặc eviction cần làm rõ **high-watermark/version fence** được giữ ở đâu và sống bao lâu.

### 2.2. Hợp đồng độ mới là giới hạn riêng

Có thể cho phép cache tạm trả v41 trong một cửa sổ sau commit v42 (eventual consistency); điều đó khác với việc **ghi lùi từ v42 đã công bố về v41**. Cần đo:

- `invalidationLag`: từ commit tới khi reader không còn dùng thế hệ cũ.
- `refreshLag`: từ lúc cần làm mới tới khi có value mới hợp lệ.
- `staleAge`: độ cũ so với lần xác nhận đáng tin từ nguồn.
- `versionRegressionCount`: số lần phát hiện candidate thấp hơn giá trị đã được công bố.

Không dùng các chỉ số này thay thế nhau.

## 3. Phiên bản nguồn là gì và phải lấy từ đâu?

**Source version** là thông tin giúp xác định thứ tự cập nhật được **nguồn sở hữu dữ liệu** chấp nhận. Ví dụ:

```json
{
  "aggregateId": "SKU-123",
  "sourceVersion": 42,
  "sourceUpdatedAt": "2026-12-05T03:10:00Z",
  "payload": {
    "price": 1090000,
    "currency": "VND"
  }
}
```

Các lựa chọn thường gặp:

| Loại | Có thể dùng để so thứ tự? | Lưu ý |
| --- | --- | --- |
| Số phiên bản tăng đơn điệu theo entity | **Có**, nếu được nguồn bảo đảm | Phải so trong cùng phạm vi aggregate |
| Sequence/offset của nguồn có hợp đồng thứ tự | Có thể, theo phạm vi partition/stream | Không suy ra thứ tự toàn hệ thống nếu sequence chỉ cục bộ |
| ETag opaque | Thường chỉ so bằng/khác | Không tự có quan hệ `>` hay `<` |
| UUID bất kỳ | **Không** mặc định | UUID không tự mã hóa thứ tự commit |
| Timestamp trên máy refresh | Không đáng tin để xếp thứ tự nguồn | Clock skew và thời gian hoàn thành không liên quan phiên bản |
| `cachedAt`, `refreshCompletedAt` | Không | Chỉ là metadata vòng đời cache |
| TTL còn lại | Không | Không xác định giá trị mới/cũ |

### 3.1. Version phải gắn cùng snapshot với payload

Một lỗi tinh vi:

```text
T1  Đọc price=990000 từ replica còn ở v41.
T2  Database primary commit v42.
T3  Đọc sourceVersion=42 bằng một request khác.
T4  Ghi cache {price=990000, sourceVersion=42}.
```

Cache đã **dán nhãn v42 lên dữ liệu v41**. Mọi phép so phiên bản về sau đều bị đánh lừa.

Nguồn phải trả **payload và version của cùng một snapshot**, ví dụ một lần SELECT cùng bản ghi trong database hoặc một transaction có mức isolation phù hợp. Nếu dùng nhiều bảng/dịch vụ, cần hợp đồng snapshot tương ứng; không ghép version và payload từ các thời điểm tùy ý.

### 3.2. So sánh theo đúng phạm vi

Version `42` của `SKU-123` không có nghĩa “mới hơn” version `100` của `SKU-456`. Không lấy số version toàn tenant khi nguồn chỉ đảm bảo version theo product.

Nếu một view phụ thuộc catalog, pricing và inventory với version độc lập, **không có một số `max(version)` đại diện cho snapshot chung**. Có thể lưu vector phiên bản để truy vết, nhưng quyết định ghi cache phải theo invariant/snapshot được các nguồn hỗ trợ.

### 3.3. DELETE cũng cần version

Nếu nguồn xóa entity tại v43, một refresh đọc v42 trước đó không được tái tạo sản phẩm sau DELETE. **Tombstone v43**, generation hoặc watermark vẫn cần lưu đủ để nhận biết trạng thái bị xóa; chỉ xóa value cache sẽ làm mất dấu v43.

## 4. Các dạng race khi làm mới

### 4.1. Hai refresh chồng lấn

```text
R1 đọc v41 —— xử lý chậm ————————————— PUT?
R2                đọc v42 —— PUT v42
```

Nếu refresh cũ ghi sau refresh mới, phải từ chối candidate v41.

### 4.2. Refresh chồng lấn với invalidation

```text
R1 đọc v41 → giữ kết quả
DB commit v42
Consumer DEL cache key
R1 PUT v41 → hồi sinh bản cũ
```

Đây là **stale refill**. So với version hiện đang nằm trong key không đủ vì key đã không còn.

### 4.3. Eviction xảy ra giữa hai kết quả

```text
Cache PUT v42 thành công.
Cache bị eviction vì giới hạn bộ nhớ.
Refresh cũ v41 hoàn tất; cache key không có.
Luồng ghi chỉ xét "existing == null" → chấp nhận v41.
```

Nếu yêu cầu cấm ghi lùi **kể cả sau eviction**, cần dấu phiên bản nằm ngoài entry có thể bị evict hoặc dùng generation/đọc lại nguồn. Một lệnh compare-and-set đơn giản trên value cache **không có trí nhớ sau khi key mất**.

### 4.4. Nguồn phụ hoặc search index trả bản cũ

Sau commit v42, consumer tăng generation rồi loader mới đọc replica còn ở v41. Nếu chỉ kiểm tra “loader thuộc generation mới”, nó vẫn có thể ghi **v41 trong generation mới**.

Cần thêm **minimum accepted sourceVersion** (watermark) hoặc bảo đảm nguồn đọc đã bắt kịp, tùy hợp đồng. Generation xác định **chu kỳ cache hợp lệ**, không chứng minh nội dung bên trong đã đủ mới.

### 4.5. Multi-instance và reordering

JVM A refresh v41, JVM B refresh v42 rồi ghi Redis L2. Một per-key lock trong A không chặn B và không ngăn A ghi v41 về sau. Cần kiểm tra version tại **điểm ghi chung** nếu hai writer dùng chung Redis, đồng thời phối hợp với L1 Caffeine nếu mỗi JVM vẫn giữ value riêng.

## 5. Cách 1: cập nhật có điều kiện theo version trên cùng key

Với cache key có sẵn, ý tưởng tối thiểu:

```text
publish(candidate):
    existing = cache[key]
    if existing == null:
        cache[key] = candidate
    else if candidate.sourceVersion > existing.sourceVersion:
        cache[key] = candidate
    else:
        bỏ candidate
```

**Đoạn pseudocode này chưa đủ an toàn khi kiểm tra và ghi là hai thao tác độc lập.** Hai writer có thể cùng thấy existing v40; writer B ghi v42 rồi writer A ghi v41. Cần **kiểm tra và cập nhật nguyên tử trong cùng vùng bảo vệ tại nơi lưu cache**.

### 5.1. Thao tác nguyên tử ngăn read-check-write race

Một phép `compute` theo key hoặc Lua script trong Redis có thể bảo đảm không có writer khác xen vào giữa việc so version và ghi entry trong phạm vi provider.

Khi candidate có version **bằng** existing:

- Nếu payload là cùng một snapshot, việc bỏ qua có thể tránh kéo dài TTL ngoài ý định.
- Nếu cùng version nhưng payload khác, đây có thể là lỗi hợp đồng/version của nguồn; nên log/đối chiếu chứ không tùy tiện ghi đè.
- Nếu nguồn hỗ trợ một bản sửa ở cùng version nhưng dữ liệu khác, version đó **không đủ** để xác định thứ tự. Cần đổi hợp đồng nguồn.

**Không biến refresh thành “đặt lại TTL bất kể version”**: một refresh chậm trả cùng bản v41 nhiều lần có thể khiến bản cũ được coi là còn mới mãi dù không tái xác nhận điều kiện mà nghiệp vụ yêu cầu.

### 5.2. Giới hạn của compare theo entry hiện tại

Ngay cả cập nhật nguyên tử vẫn có lỗ hổng nếu:

1. Entry v42 đã bị invalidation hoặc eviction.
2. Một refresh cũ v41 tới và thấy `existing == null`.
3. Không có watermark/generation còn sống để chặn v41.

Do đó, so version ngay trong entry là **một lớp bảo vệ**, không nhất thiết là giải pháp đầy đủ cho mọi lifecycle.

## 6. Caffeine: từ local compare-and-publish tới refresh an toàn

Caffeine là cache trong JVM. Nếu ứng dụng tự điều phối refresh, có thể dùng `cache.asMap().compute(key, ...)` để kiểm tra và công bố candidate theo version **trong một cache object**.

### 6.1. Ví dụ Java: chỉ thay khi version cao hơn

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record ProductPrice(String sku, long sourceVersion, long priceVnd) {}

Cache<String, ProductPrice> prices = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();

boolean publishIfNewer(
        Cache<String, ProductPrice> cache,
        String key,
        ProductPrice candidate) {

    final boolean[] accepted = {false};

    cache.asMap().compute(key, (ignored, current) -> {
        if (current == null
                || candidate.sourceVersion() > current.sourceVersion()) {
            accepted[0] = true;
            return candidate;
        }
        return current;
    });
    return accepted[0];
}
```

Trong ví dụ:

- `compute` bảo vệ cập nhật theo **một key tại cache object này**; hai thread cùng dùng cache object không thể chen giữa so version và cập nhật của chính thao tác đó.
- Hàm kiểm tra candidate có version cao hơn; **version bằng** không đặt lại entry, tránh refresh vòng đời không cần thiết.
- Dùng `long` yêu cầu nguồn bảo đảm phiên bản phù hợp với kiểu và tăng đơn điệu. Nếu version có thể overflow hoặc không thể so số, cần hợp đồng so sánh khác.
- Biến `accepted` ở đây là biến cục bộ cho lần gọi; đoạn code dùng mảng chỉ để minh họa trạng thái được callback cập nhật, không phải shared state giữa các request.
- Candidate phải được nạp **ngoài** hàm `compute`; không gọi database hoặc chờ Future trong callback cập nhật map.

**Giới hạn cốt lõi:** nếu Caffeine đã eviction entry v42, `current == null` cho phép v41 được đưa lại. Cần dùng **watermark riêng**, generation hoặc kiểm chứng nguồn nếu điều đó không được phép.

### 6.2. Lưu ý với `refreshAfterWrite` và async loading

Caffeine có cơ chế `refreshAfterWrite` cho loading cache, giúp một entry đủ tuổi trở thành **eligible for refresh** và thường cho phép tạm phục vụ giá trị cũ trong lúc refresh. Refresh không giống expiration: cache có thể giữ và phục vụ value đang có cho đến khi làm mới hoàn tất theo semantics provider.

Tuy nhiên, khi thiết kế cần kiểm chứng:

- Refresh được kích hoạt khi nào (ví dụ khi key được truy cập), không mặc định mọi key được refresh định kỳ chính xác theo đồng hồ.
- Điều gì xảy ra khi loader trả `null`, throw exception hoặc refresh thất bại?
- Có những đường **put/invalidate** độc lập nào cạnh tranh với refresh callback?
- Phiên bản đang sử dụng có ngữ nghĩa thay thế result cũ thế nào khi entry bị cập nhật/xóa trong lúc refresh?
- Nhiều cache object/JVM có dùng chung state không? **Không**; mỗi JVM cần một chính sách nhất quán với L2.

**Không nên tự khẳng định `refreshAfterWrite` luôn chống được mọi race phiên bản nguồn.** Khi yêu cầu “không được ghi lùi” là invariant nghiệp vụ, hãy đặt kiểm tra version ở điểm publish được điều khiển, hoặc dùng cơ chế versioned key/fencing phù hợp, rồi kiểm thử riêng API refresh của phiên bản Caffeine đang dùng.

### 6.3. `Cache.get(key, loader)` giải quyết vấn đề khác

`Cache.get(key, mappingFunction)` có thể gộp phép nạp cùng key trong một cache object khi miss. Nó giúp giảm **duplicate load**, nhưng một phiên bản cũ vẫn có thể được nạp từ replica, hoặc có event nguồn commit trong lúc loader chạy. **Single-flight không thay cho sourceVersion/fencing.**

## 7. Redis: so version và ghi value nguyên tử

Trong Redis, nếu giá trị được lưu dưới dạng **Hash**, có thể lưu:

```text
HGETALL cache:prod:price:tenant-42:SKU-123

sourceVersion = 42
priceVnd      = 1090000
```

Một script Lua có thể so phiên bản rồi ghi trong cùng một thao tác nguyên tử trên **một key**:

```lua
-- KEYS[1]: Redis hash cho một cache entry
-- ARGV[1]: incoming sourceVersion dạng số nguyên tăng đơn điệu
-- ARGV[2]: payload đã serialize
-- ARGV[3]: TTL tính bằng mili giây, > 0

local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])
if not incoming or not ttlMs or ttlMs <= 0 then
    return redis.error_reply("invalid arguments")
end

local oldText = redis.call("HGET", KEYS[1], "sourceVersion")
local old = oldText and tonumber(oldText) or nil

if old and incoming <= old then
    return 0 -- bỏ stale hoặc cùng version; không gia hạn TTL
end

redis.call("HSET", KEYS[1],
    "sourceVersion", ARGV[1],
    "payload", ARGV[2])
redis.call("PEXPIRE", KEYS[1], ttlMs)
return 1
```

**Điều script bảo đảm:** trong phạm vi key trên cùng Redis server, writer có version thấp hơn **entry còn tồn tại** không ghi đè được writer có version cao hơn; so và ghi không bị xen kẽ bởi một lệnh Redis khác.

**Điều script không bảo đảm:**

- Không có `old` khi key đã bị DEL, TTL hết hoặc eviction: refresh v41 vẫn có thể ghi vào key trống sau v42.
- Không bảo đảm database đã commit hay replica đã bắt kịp v42.
- Không bảo vệ Caffeine L1 tại các JVM khác.
- Không định nghĩa tính nguyên tử khi phải cập nhật **nhiều key khác hash slot** trong Redis Cluster.
- Lua số sử dụng biểu diễn number, nên nguồn phải bảo đảm version nằm trong miền số nguyên có thể so **chính xác** (thực tế cần chú ý giới hạn số nguyên chính xác của double, ví dụ tới `2^53`); nếu không, dùng kiểu và thuật toán so sánh khác.
- Nếu giá trị version trong Redis hỏng, `tonumber(oldText)` có thể trả nil; production phải xử lý dữ liệu lỗi, không âm thầm coi nó như không có phiên bản.

### 7.1. Vì sao không dùng GET rồi SET riêng?

```text
Client A: HGET version = 40
Client B: HGET version = 40
Client B: HSET version=42, payload=v42
Client A: HSET version=41, payload=v41
```

Kiểm tra riêng không ngăn interleaving. Phải dùng **Lua / phép compare-and-set / transaction với optimistic checks** phù hợp topology để thao tác kiểm tra và công bố là một đơn vị logic.

### 7.2. Có thể dùng transaction của Redis không?

`MULTI/EXEC` thực thi chuỗi thao tác theo phạm vi Redis, nhưng việc so sánh và quyết định có ghi dựa vào giá trị hiện tại cần một cơ chế hỗ trợ như `WATCH` (optimistic transaction) hoặc Lua; chỉ xếp `HGET` và `HSET` vào `MULTI` **không tự rẽ nhánh theo kết quả HGET trong cùng transaction**.

Trong Redis Cluster, multi-key atomic operation bị giới hạn bởi hash slot; chọn đúng aggregate/scope thay vì gom cả hệ thống vào một hot slot.

## 8. Cách 2: generation và minimum source version làm hàng rào

Để ngăn cả **stale refill sau khi key đã bị xóa**, có thể tách hai thành phần:

1. **Cache value**: có TTL/eviction, chứa payload và sourceVersion.
2. **Metadata điều khiển**: chứa `generation` hiện hành và `minSourceVersion`, phải có cơ chế lưu giữ/khôi phục theo độ tin cậy yêu cầu.

Ví dụ:

```text
Control metadata:
  cache:prod:offer:{tenant-42:SKU-123}:meta
      generation        = 18
      minSourceVersion  = 42

Cache value:
  cache:prod:offer:{tenant-42:SKU-123}:data
      sourceVersion     = 42
      payload           = <serialized value>
```

Dấu `{tenant-42:SKU-123}` là **hash tag** để hai key cùng Redis Cluster hash slot khi cần script kiểm tra cả hai. Nó không tự thiết lập transaction với database.

### 8.1. Luồng refresh có hàng rào

```mermaid
sequenceDiagram
    participant R as Refresh A
    participant D as Database
    participant E as Event consumer
    participant M as Metadata / Redis
    R->>M: Đọc generation=17
    R->>D: Đọc Product
    D-->>R: Product v41
    Note over D,E: Database commit Product v42
    E->>M: generation=18, minSourceVersion>=42
    R->>M: Thử publish(v41, expectedGeneration=17)
    M-->>R: REJECT: generation đã là 18
    Note over M: Không tái tạo v41 sau invalidation
```

Một loader mới đọc `generation=18` nhưng trúng **replica còn ở v41** cũng bị từ chối vì `incomingVersion=41 < minSourceVersion=42`.

**Tách hai kiểm tra là cần thiết trong mô hình này:**

- `expectedGeneration == currentGeneration`: tác vụ vẫn thuộc thế hệ cache hiện hành.
- `incomingSourceVersion >= minSourceVersion`: kết quả đủ mới theo mốc nguồn đã được consumer công bố.

Và vẫn nên kiểm tra **version hiện đang nằm trong data key** để chặn hai refresh hợp lệ cùng generation nhưng hoàn tất sai thứ tự.

### 8.2. Redis Lua minh họa conditional publish có fencing

Mã dưới đây dùng hai key **cùng hash slot**, trong đó meta là Redis Hash có `generation`, `minSourceVersion` và data là Hash có `sourceVersion`/`payload`.

```lua
-- KEYS[1]: metadata Hash (control)
-- KEYS[2]: data Hash (cache value)
-- ARGV[1]: expected generation
-- ARGV[2]: sourceVersion của candidate
-- ARGV[3]: serialized payload
-- ARGV[4]: TTL value theo mili giây > 0

local expected = tonumber(ARGV[1])
local incoming = tonumber(ARGV[2])
local ttlMs = tonumber(ARGV[4])
if not expected or not incoming or not ttlMs or ttlMs <= 0 then
    return redis.error_reply("invalid publish arguments")
end

local genText = redis.call("HGET", KEYS[1], "generation")
local floorText = redis.call("HGET", KEYS[1], "minSourceVersion")
if not genText or not floorText then
    return redis.error_reply("missing control metadata")
end

local currentGeneration = tonumber(genText)
local floorVersion = tonumber(floorText)
if not currentGeneration or not floorVersion then
    return redis.error_reply("invalid control metadata")
end

if expected ~= currentGeneration then
    return 0 -- STALE_GENERATION
end
if incoming < floorVersion then
    return 0 -- SOURCE_TOO_OLD
end

local cachedText = redis.call("HGET", KEYS[2], "sourceVersion")
local cachedVersion = cachedText and tonumber(cachedText) or nil
if cachedText and not cachedVersion then
    return redis.error_reply("invalid cached version")
end

if cachedVersion and incoming <= cachedVersion then
    return 0 -- STALE_OR_DUPLICATE_VALUE
end

redis.call("HSET", KEYS[2],
    "sourceVersion", ARGV[2],
    "payload", ARGV[3])
redis.call("PEXPIRE", KEYS[2], ttlMs)
return 1
```

**Giả định để ví dụ đúng:**

- Các version/generation là số nguyên so sánh chính xác trong Lua; phải xác thực range, kiểu dữ liệu và tính tăng đơn điệu ở tầng nhận.
- Metadata được khởi tạo **đúng từ trạng thái nguồn** trước khi reader/loader sử dụng. Nếu metadata thiếu hoặc không đáng tin, handler từ chối thay vì mặc định mở cửa cho candidate cũ.
- Metadata **không bị TTL/eviction/reset tùy tiện**; nếu Redis chủ yếu là cache có thể mất dữ liệu, cần cơ chế khôi phục từ nguồn hoặc kho durable phù hợp. Đừng ngầm coi một key Redis là vĩnh viễn.
- Việc tăng generation và cập nhật `minSourceVersion` sau commit phải được **điều phối nguyên tử, có thứ tự và idempotent**, không thực hiện tùy tiện hai lệnh độc lập rồi tuyên bố hoàn tất.
- Script kiểm tra hai key cùng slot. Nếu chúng khác slot, Redis Cluster có thể từ chối thao tác nhiều key; không thể lấy atomicity cross-slot bằng cách tự gọi hai script riêng.
- TTL chỉ áp cho **data key**, không đặt TTL tự động lên metadata điều khiển.
- Khi candidate bị từ chối, request có thể tải lại nguồn có thẩm quyền, chờ replica bắt kịp hoặc trả lỗi theo SLA; **không phục vụ candidate như bản mới**.
- Đường đọc phải tôn trọng generation/min version và invalidation của L1. Script kiểm tra tại điểm ghi **không tự ngăn các reader đã giữ bản cũ ở L1** tiếp tục phục vụ.

### 8.3. Không tăng generation cho mỗi lần nhận event trùng

Nếu broker giao lại event `e42` do mất ACK, làm `INCR generation` lần nữa chỉ khiến cache mới vừa làm ấm bị bỏ không cần thiết.

Cần xử lý lặp theo `eventId` và phiên bản nguồn trong phạm vi tương ứng. Ví dụ, một handler có thể thực hiện **đánh dấu đã xử lý event + cập nhật generation/floor** trong một thao tác nguyên tử với những key điều khiển ở cùng slot; nếu event ảnh hưởng nhiều group khác slot, cần lưu tiến độ `(eventId, group)` và retry phần chưa hoàn tất.

**Nguyên tử không đồng nghĩa idempotent:** một `INCR` là nguyên tử nhưng vẫn tăng mỗi lần nhận cùng sự kiện.

### 8.4. Cửa sổ giữa database commit và cập nhật metadata

Nếu database đã commit v42 nhưng event tăng `minSourceVersion` chưa được xử lý, reader vẫn có thể dùng g17/v41 trong một khoảng. Hàng rào chỉ có tác dụng sau khi metadata điều khiển được cập nhật/quan sát theo hợp đồng.

Nếu yêu cầu “ngay sau commit phải thấy v42”, asynchronous event + cache không tự đáp ứng; cần đường đọc/commit mạnh hơn tại nguồn. Hãy **định nghĩa và đo invalidation lag** thay vì ngầm hứa tính nhất quán mạnh.

## 9. Cách 3: khóa bất biến theo snapshot và con trỏ thế hệ hiện hành

Một phương án khác là không ghi đè payload cũ lên cùng data key, mà ghi theo phiên bản:

```text
cache:prod:offer:{tenant-42:SKU-123}:v41
cache:prod:offer:{tenant-42:SKU-123}:v42
cache:prod:offer:{tenant-42:SKU-123}:active -> 42
```

Quy trình:

1. Refresh lấy một snapshot giá trị + version đáng tin từ nguồn.
2. Ghi value vào key **bất biến theo version**, ví dụ `:v42`.
3. Chỉ cập nhật con trỏ `active` nếu candidate mới hơn con trỏ hiện hành.
4. Reader đọc con trỏ, rồi chỉ đọc value thuộc đúng version đó.
5. Nếu value thiếu vì TTL/eviction, xử lý **miss/retry/đọc nguồn**, không lấp bằng version tùy ý.

### 9.1. Con trỏ active phải cập nhật có điều kiện

Không làm:

```text
SET active 42
SET active 41  # writer cũ hoàn tất sau -> con trỏ đi lùi
```

Nếu version tăng đơn điệu, chỉ publish khi `candidateVersion > currentActiveVersion` bằng thao tác so-và-ghi nguyên tử trong phạm vi provider. Nếu nguồn phát UUID opaque, không dùng so sánh `>` khi chưa có sequence.

Đối với Redis Cluster, con trỏ và các key liên quan cần bố trí slot phù hợp nếu muốn một script nguyên tử. **Ghi data key trước rồi publish pointer** tránh trỏ tới payload chưa được nạp. Dù vậy, pointer có thể trỏ tới value đã bị eviction sau publish; reader cần fallback.

### 9.2. Dung lượng và thời hạn của key phiên bản cũ

Mỗi lần refresh tạo version key có thể làm cardinality tăng:

```text
1 aggregate × 20 lần cập nhật/giờ × 24 giờ = 480 version keys/ngày
```

Nếu giữ chúng vô hạn, lượng RAM/Redis keyspace sẽ tăng. Cần TTL, giới hạn số snapshot, dọn key cũ, và retention đủ cho reader đang dùng version cũ.

**Con trỏ không được reset về phiên bản cũ do eviction.** Nếu control state mất, phải khôi phục từ nguồn/hệ điều phối đáng tin thay vì chọn đại một version key còn tồn tại.

## 10. Khóa và single-flight: giảm trùng nạp nhưng chưa giải quyết thứ tự phiên bản

Per-key mutex, `Cache.get(key, loader)` và single-flight thường giúp nhiều request **cùng cache miss** chỉ phát sinh một phép nạp trong phạm vi điều phối:

```text
Request A, B, C cùng miss key K
   -> một leader gọi nguồn
   -> các waiter chia sẻ kết quả
```

Tuy nhiên:

- Một refresh độc lập và một event-driven update vẫn có thể chạy song song.
- Một JVM khác có thể đang nạp cùng key.
- Một replica có thể trả kết quả cũ dù chỉ có một loader.
- Lease phân tán có thể hết hạn trước khi leader công bố.

**Single-flight không phải phép so phiên bản.** Dù giảm duplicate loads, đường publish vẫn phải kiểm tra candidate với version/generation phù hợp.

### 10.1. Lease Redis và fencing

Ví dụ lease đơn giản:

```text
SET lock:prod:offer:tenant-42:SKU-123 <unique-owner-token> NX PX 5000
```

A lấy lease, bị dừng hơn 5 giây; B lấy lease mới và công bố v42; sau đó A tiếp tục công bố v41. Không có hàng rào version, lease không ngăn được ghi lùi.

Khi unlock phải so `owner-token` để không xóa lease của B. Token nhận diện chủ sở hữu **khác** fencing token tăng đơn điệu mà điểm nhận ghi có thể so để từ chối tác vụ quá hạn.

Chỉ xây distributed lock khi lợi ích giảm tải đủ lớn so với độ trễ điều phối và failure modes. Nhiều hệ thống có thể chấp nhận vài loader trùng ở các instance, miễn là **conditional publish** giữ tính đúng đắn.

## 11. Refresh bất đồng bộ, timeout và kết quả hoàn thành ngoài thứ tự

Một hệ thống có thể dùng:

- Scheduler làm mới hot key định kỳ.
- Refresh khi có lượt đọc sau soft TTL.
- Event handler làm mới sau khi database thay đổi.
- Operator-triggered warmup/rebuild.
- Retry refresh lỗi do timeout.

Những nguồn kích hoạt có thể chồng lấn. Ví dụ:

```text
R1: scheduled refresh bắt đầu trước, đọc v41
R2: ProductUpdated(v42) trigger refresh, đọc v42
R3: retry của R1 hoàn tất sau R2
```

Nếu completion callback luôn gọi `put`, **thứ tự công bố bị chi phối bởi thời gian hoàn tất**, không phải phiên bản nguồn.

### 11.1. Tách “tải dữ liệu” và “công bố dữ liệu”

Một luồng an toàn hơn:

```text
refresh(key):
    expectedGeneration = control.currentGeneration(key)

    candidate = origin.loadSnapshotWithSourceVersion(key)
    validate(candidate)

    result = cache.conditionalPublish(
        key,
        expectedGeneration,
        candidate.sourceVersion,
        candidate.payload,
        ttl
    )

    if result == ACCEPTED:
        record refresh success
    else if result == STALE_GENERATION:
        record stale refresh suppressed
    else if result == SOURCE_TOO_OLD:
        retry from authoritative source with budget
    else:
        record error; follow fallback policy
```

Đây là **pseudocode hợp đồng**, không phải API sẵn có của mọi cache provider. Mỗi implementation phải làm rõ độ bền metadata, tính nguyên tử và callback được gọi ở đâu.

### 11.2. Khi request bị timeout, tác vụ nền có còn chạy không?

Một caller timeout không chứng minh phép nạp nguồn đã bị hủy. Callback có thể hoàn tất và cố ghi cache sau deadline. Vì vậy, đừng dùng **“request còn sống”** làm điều kiện duy nhất để công bố:

- Hệ thống phải kiểm tra generation/phiên bản tại thời điểm ghi.
- Các tác vụ đã hết deadline có thể bị hủy nếu khả thi, nhưng cancellation không thay fencing.
- Nếu retry tạo thêm loader, các completion cũ cũng phải bị từ chối khi dữ liệu mới hơn đã được chấp nhận.
- Không giữ global mutex hoặc hàng chờ vô hạn chỉ để chặn refresh chồng lấn.

### 11.3. Giảm rủi ro tải nguồn

Khi nhiều key cần refresh:

- Dùng single-flight theo key trong phạm vi ứng dụng.
- Giới hạn rate và số lượt nạp đồng thời tới nguồn.
- Áp TTL jitter trong giới hạn độ mới đã cam kết.
- Ưu tiên tương tác người dùng trước prewarm số lượng lớn.
- Có circuit breaker, retry với backoff/jitter và deadline.
- Nếu không thể xác minh candidate đủ mới, **đừng công bố chỉ để tăng cache hit**.

## 12. Phối hợp invalidation với source commit và event

Một luồng đáng tin cậy có thể dùng **transactional outbox**:

```mermaid
flowchart TD
    A[Nhận lệnh cập nhật Product] --> B[DB transaction]
    B --> C[Ghi Product v42]
    C --> D[Ghi OutboxEvent e42]
    D --> E{Commit thành công?}
    E -->|Không| F[Rollback; không công bố v42]
    E -->|Có| G[Outbox publisher]
    G --> H[Broker durable]
    H --> I[Consumer nhận e42]
    I --> J[Dedup/kiểm tra thứ tự và cập nhật generation + minVersion]
    J --> K[Invalidate hoặc refresh có conditional publish]
    K --> L[ACK theo mức hoàn tất cam kết]
```

Transaction nguồn ghi dữ liệu và outbox cùng commit giúp giảm cửa sổ “DB đã đổi nhưng sự kiện không được lưu”. Publisher/consumer vẫn có thể gửi trùng; cần xử lý idempotent. **Không có một transaction duy nhất tự trải qua DB, broker, Redis và Caffeine.**

### 12.1. Tại sao sự kiện chỉ chứa ID có thể chưa đủ?

Đối với một key chi tiết sản phẩm, `entityId + sourceVersion` có thể đủ để xác định watermark. Nhưng nếu update làm đổi danh mục A → B, các query cache của **cả A và B** có thể bị ảnh hưởng.

Một event chỉ có `SKU-123` và version v42 không nhất thiết cho consumer biết nhóm cũ. Cần before/after ở mức cần thiết, truy vấn nguồn có hợp đồng hoặc invalidation theo group rộng hơn.

**Không bỏ qua event cũ chỉ vì entity version thấp** nếu event đó chứa một tác động đến group mà event mới không bao phủ. Với list/search, một event chuyển A → B rồi event tiếp chuyển B → C; bỏ event A → B có thể để cache group A cũ.

### 12.2. L1 Caffeine và L2 Redis phải thống nhất thế hệ

Giả sử Redis L2 đã từ chối v41 và nhận v42, nhưng JVM A vẫn có L1 v41. Nếu JVM A trả L1 hit trước khi kiểm tra generation mới, người dùng vẫn nhận bản cũ.

Cần một hợp đồng:

- L1 có TTL ngắn theo mức stale cho phép.
- Instance nhận invalidation broadcast đáng tin hoặc có khả năng replay/reconciliation.
- Reader kiểm tra generation/version mới từ nguồn điều khiển phù hợp.
- Những đường đọc quyết định quan trọng có thể bỏ qua L1 và xác minh nguồn.

Redis Pub/Sub không bền khi subscriber offline; dùng thông báo thuần Pub/Sub mà không có cơ chế dự phòng không tạo bảo đảm mọi JVM đều nhận invalidation.

## 13. Spring Cache: annotation không thay conditional publish

Với Spring Cache, `@Cacheable` và `@CachePut` là công cụ xác định cache lookup/ghi giá trị theo method. Ví dụ:

```java
@Cacheable(
    cacheNames = "product-price",
    key = "#tenantId + ':' + #sku",
    sync = true
)
public ProductPrice load(String tenantId, String sku) {
    return repository.loadPriceSnapshot(tenantId, sku);
}
```

`sync = true` có thể giúp giảm loader đồng thời cùng key **trong phạm vi provider hỗ trợ**. Nó **không bảo đảm** rằng mọi refresh tại nhiều instance sẽ được xếp thứ tự theo sourceVersion.

Nếu có một phương thức:

```java
@CachePut(
    cacheNames = "product-price",
    key = "#tenantId + ':' + #sku"
)
public ProductPrice refresh(String tenantId, String sku) {
    return repository.loadPriceSnapshot(tenantId, sku);
}
```

mỗi lần method được intercept có thể ghi value sau khi trả kết quả; annotation **không tự so `sourceVersion` với entry hiện tại**. Hai lời gọi `refresh` chồng lấn có thể công bố sai thứ tự theo chính sách/provider.

### 13.1. Khi cần chống ghi lùi nghiêm ngặt

Có thể:

1. Dùng **service refresh riêng** tải candidate, sau đó gọi một adapter cache có `conditionalPublish`.
2. Với Caffeine, dùng `asMap().compute(...)` theo key, kết hợp watermark/generation khi cần.
3. Với Redis, dùng Lua hoặc compare-and-set có kiểm soát phiên bản tại nơi ghi.
4. Với query result, dùng generation/versioned keys thay cho ghi đè cùng key.
5. Định nghĩa rõ cache manager, serializer, key generator, TTL và event pipeline trong dự án.

Cẩn thận với **self-invocation** trong Spring proxy: gọi `this.refresh(...)` từ cùng bean có thể không đi qua cache interceptor. Đoạn code dùng annotation chỉ minh họa ý tưởng; cần kiểm thử với cấu hình Spring Cache thực tế.

## 14. DELETE, RESTORE và các phiên bản đặc biệt

### 14.1. Delete rồi refresh cũ quay lại

```text
T1 Refresh A đọc Product v41 và chậm.
T2 DB DELETE Product, phát v42 là tombstone.
T3 Consumer DEL cache key.
T4 Refresh A hoàn tất, ghi Product v41.
```

Nếu chỉ so version trong value cache, T4 có thể được chấp nhận vì key trống. Để ngăn “hồi sinh”:

- Giữ **tombstone version v42** hoặc `minSourceVersion >= 42` trong control metadata đáng tin.
- Reader biết trạng thái DELETE hoặc generation mới, không tiếp tục dùng key thế hệ cũ.
- Khi RESTORE tại v43, nguồn phát phiên bản mới phù hợp và mở lại trạng thái theo một quy tắc có thể kiểm chứng.

Không dùng `NOT_FOUND` của nguồn lỗi timeout như tombstone: một timeout **không chứng minh entity đã bị xóa**.

### 14.2. Version bằng nhau nhưng value khác nhau

Nếu hai lượt đọc đều có version 42 nhưng payload khác nhau, có thể do:

- Source version không bao phủ tất cả trường được cache.
- Value đến từ hai nguồn/replica khác semantics.
- Tầng transform phụ thuộc locale/currency/config chưa đưa vào cache key/version.
- Nguồn trả metadata version và payload không cùng snapshot.

Đừng tự xem một trong hai “mới hơn” bằng timestamp hoàn thành. Cần chỉnh **hợp đồng version, phạm vi cache key hoặc nguồn snapshot**.

### 14.3. Khi source version được reset/migrate

Đôi khi migrate dữ liệu khiến sequence bắt đầu lại từ 1. Nếu watermark vẫn 500, mọi candidate sau migrate có thể bị chặn; nếu xóa watermark không kiểm soát, cache cũ `v499` có thể quay lại.

Cần có **epoch/namespace/schemaVersion** mới được cấp có chủ đích và quy trình chuyển reader. So sánh nên theo cặp `(epoch, sequence)` có hợp đồng thứ tự rõ; không chỉ đặt lại con số trong cùng không gian phiên bản.

## 15. Refresh dữ liệu liên quan nhiều key

Một response có thể gồm giá, tồn kho và trạng thái khuyến mãi từ nhiều key. Nếu mỗi key refresh riêng, dù **mỗi key không ghi lùi** thì kết quả có thể ghép từ những snapshot không tương thích:

```text
price v42      -> mới
promotion v41  -> cũ
availability v42 -> mới
```

Muốn đảm bảo một invariant xuyên các trường, cần **một aggregate snapshot**, các fragment bất biến có `snapshotId` và con trỏ publish, hoặc transaction/đọc nhất quán tại nguồn.

**SourceVersion theo entity chưa chắc là version chung cho nhiều dịch vụ.** Không nên ghép số version của catalog và inventory rồi coi đó là snapshot toàn cục. Những quyết định giao dịch quan trọng phải được kiểm tra tại hệ thống có thẩm quyền.

## 16. Khi nào từ chối refresh và xử lý thế nào?

Một **refresh bị từ chối công bố** không giống lỗi đọc nguồn, và cũng không phải cache miss thông thường. Có thể phân nhóm:

| Kết quả | Ý nghĩa | Xử lý phù hợp |
| --- | --- | --- |
| `PUBLISHED` | Candidate đủ mới, đã ghi thành công | Ghi nhận version/lag, trả kết quả theo hợp đồng |
| `STALE_VERSION` | Cache đang có version cao hơn hoặc bằng | Bỏ candidate, có thể dùng value hiện tại |
| `STALE_GENERATION` | Task thuộc namespace trước invalidation | Bỏ candidate, tra lại generation nếu cần |
| `BELOW_MIN_SOURCE_VERSION` | Nguồn phụ chưa bắt kịp watermark | Thử nguồn có thẩm quyền hoặc retry có giới hạn |
| `SOURCE_ERROR` | Timeout, 5xx, lỗi parse | Không cache như FOUND; retry/backoff/fallback |
| `CONTROL_STATE_MISSING` | Metadata điều khiển không đáng tin | Fail-safe, khôi phục metadata trước khi publish |
| `CACHE_UNAVAILABLE` | Không xác nhận được trạng thái công bố | Không giả định đã ghi; xử lý timeout và retry idempotent |
| `TOMBSTONED` | Entity đã xóa tại version cao hơn | Không hồi sinh value cũ |
| `SAME_VERSION_DIFFERENT_PAYLOAD` | Hợp đồng version/khóa có thể sai | Cảnh báo, đối chiếu nguồn, không ghi đè tùy tiện |

### 16.1. Stale-while-revalidate có điều kiện

Nếu yêu cầu độ mới cho phép, có thể tách:

- **Soft TTL**: thời điểm kích hoạt refresh.
- **Hard TTL**: mốc không được tiếp tục phục vụ dữ liệu cũ.
- **Source version floor**: bản mới nạp phải đạt phiên bản tối thiểu sau sự kiện nguồn.

Ví dụ `softTTL=4 phút`, `hardTTL=5 phút`: từ phút 4–5 có thể phục vụ bản hiện tại và chạy refresh theo key nếu nghiệp vụ cho phép; sau hard TTL phải fail-safe hoặc đọc nguồn.

Một refresh v41 bị từ chối vì thấp hơn v42 **không phải lý do kéo dài hard TTL** của entry cũ. Không cho cache sống vô hạn chỉ nhờ các lần làm mới không thực sự mang phiên bản mới.

## 17. Kiểm thử tương tranh có kiểm soát

Để chứng minh thiết kế chống ghi lùi, cần thử **thứ tự bất lợi**, không chỉ benchmark một luồng.

### 17.1. Kiểm thử hai refresh hoàn tất ngược thứ tự

```text
1. Cache bắt đầu với v40.
2. Khởi chạy refresh A, mock nguồn trả v41, chặn A trước publish.
3. Khởi chạy refresh B, mock nguồn trả v42 và publish thành công.
4. Cho A tiếp tục publish.
5. Assert: cache vẫn v42.
6. Assert: metric stale_refresh_suppressed tăng 1.
```

### 17.2. Kiểm thử invalidation giữa lúc nạp

```text
1. A đọc generation 17, nhận candidate v41, chặn trước publish.
2. Giả lập DB commit v42.
3. Consumer công bố minSourceVersion=42, generation=18.
4. A cố publish v41 với expectedGeneration=17.
5. Assert: bị từ chối; reader thế hệ 18 không dùng v41.
6. Loader B lấy v42 từ nguồn phù hợp và publish v42.
```

### 17.3. Kiểm thử eviction xóa entry nhưng không xóa fence

```text
1. Cache đã có v42.
2. Evict data key vì áp lực bộ nhớ hoặc TTL.
3. Tạo refresh candidate v41 đến sau.
4. Assert: high-watermark/generation vẫn bảo vệ việc công bố.
5. Assert: cache không lùi về v41.
```

**Nếu thiết kế chỉ dựa vào version trong data key, test này sẽ thất bại**, và đó là kết quả hữu ích để biết giới hạn giải pháp. Cần quyết định liệu hợp đồng độ mới có chấp nhận cửa sổ đó hay không.

### 17.4. Kiểm thử replica lag

```text
1. Primary đã commit v42 và control.minSourceVersion=42.
2. Replica vẫn trả v41.
3. Loader mới thuộc generation 18 lấy v41.
4. Assert: conditional publish trả BELOW_MIN_SOURCE_VERSION.
5. Hệ thống retry từ nguồn có thẩm quyền hoặc xử lý fallback trong deadline.
```

### 17.5. Các tình huống cần thêm

| Tình huống | Điều cần xác minh |
| --- | --- |
| Hai refresh cùng version nhưng khác payload | Phát hiện lỗi hợp đồng/biến đổi dữ liệu |
| Event v43 đến trước event v42 | Floor không đi lùi; dependency groups không bị bỏ sót |
| Event trùng sau mất ACK | Không tăng generation liên tiếp vô ích |
| DELETE v44 khi refresh v43 đang chạy | Không hồi sinh entity đã xóa |
| RESTORE v45 sau DELETE | Source version/tombstone được xử lý đúng |
| L1 Caffeine còn v41, L2 Redis v42 | Reader tuân thủ độ mới đã cam kết |
| Redis timeout không rõ script đã chạy chưa | Retry idempotent, không ghi lùi |
| Refresh callback đã timeout nhưng tiếp tục hoàn tất | Publish vẫn kiểm tra fence/version |
| Hết hạn data key cùng lúc nhiều hot key | Rate/concurrency limit ngăn quá tải nguồn |
| Redis Cluster meta/data khác slot | Không tuyên bố script đa key nguyên tử |
| Control metadata bị mất/eviction | Không mặc định version 0 rồi cho stale publish |
| SourceVersion vượt miền số an toàn Lua | Từ chối hoặc dùng phép so phiên bản phù hợp |
| Cache schema/key thay đổi khi deploy | Không ghép sai namespace hoặc reuse generation cũ |
| Hai key liên quan cùng refresh | Không nhận các fragment không cùng snapshot nếu invariant yêu cầu |

## 18. Đo lường hiệu quả vận hành

Chống ghi lùi không chỉ là tăng cache hit ratio. Một hệ thống có thể từ chối nhiều refresh cũ, nhưng origin QPS và p99 vẫn xấu nếu mọi request cùng retry sau khi bị từ chối.

| Metric | Giải thích |
| --- | --- |
| **Refresh attempts / key domain** | Bao nhiêu tác vụ refresh đã được bắt đầu? |
| **Refresh published / rejected** | Bao nhiêu candidate được chấp nhận hoặc loại? |
| **Stale version suppressed** | Bao nhiêu lần incomingVersion thấp hơn cache/current watermark? |
| **Stale generation suppressed** | Bao nhiêu tác vụ công bố thuộc generation cũ? |
| **Source version lag / replica lag** | Nguồn phụ trễ so với watermark bao lâu? |
| **Version regression observed** | Có lúc reader thấy version thấp hơn trạng thái đã cam kết không? |
| **Invalidation/event lag** | Khoảng từ commit tới lúc control metadata/L1 phản ánh thay đổi |
| **Refresh latency p50/p95/p99** | Refresh mất bao lâu từ start tới publish/reject? |
| **Cache hit ratio L1/L2** | Cache có tăng tốc được read path mà không sai freshness? |
| **Origin QPS, timeout, retry, saturation** | Refresh bị từ chối có gây tải nguồn lặp vô ích? |
| **Single-flight waiter / duplicate load** | Có hàng loạt refresh chồng lấn cùng key không? |
| **Metadata missing/recovery events** | Fence có bị mất/reset hoặc cần khôi phục không? |
| **Old generation key bytes** | Bao nhiêu RAM bị giữ bởi key không còn được reader sử dụng? |
| **Hard TTL/freshness violations** | Có phục vụ dữ liệu vượt mức stale cho phép không? |

Không gắn từng `cacheKey` hoặc `eventId` làm metric label vì cardinality cao. Dùng nhóm domain, môi trường, nguồn và loại kết quả; key chi tiết chỉ nên nằm trong log/trace lấy mẫu có kiểm soát.

### 18.1. Ví dụ tính hiệu quả

Giả sử trong 10 phút:

- Có 100.000 request đọc sản phẩm.
- Cache hit ratio đạt 95%.
- Có 5.000 cache misses logic.
- Single-flight làm còn 1.000 lần nạp nguồn.
- Trong 1.000 candidate, có 30 kết quả bị từ chối vì phiên bản thấp hơn.

Không nên tự báo **“refresh success 97%”** rồi kết luận hệ thống an toàn. Cần đo thêm:

- Có **zero hoặc mức chấp nhận được** của version regression ở read path không?
- 30 lần từ chối có kích hoạt 30 lượt retry hợp lý hay thành 3.000 lượt?
- Có bản nào từ replica trễ được ghi vào generation mới không?
- L1 có trả bản cũ quá hard TTL không?
- p95/p99 và origin QPS sau thay đổi có trong ngân sách không?

**Correctness và performance phải được đánh giá song song.**

## 19. Quy trình thiết kế từ yêu cầu đến triển khai

1. **Xác định phạm vi entity và invariant:** một key, một aggregate, một nhóm query hay dữ liệu đa dịch vụ.
2. **Chọn nguồn version đáng tin:** tăng đơn điệu đúng phạm vi và đi cùng payload của một snapshot.
3. **Liệt kê mọi writer cache:** refresh định kỳ, async callbacks, event handler, API update, warmup, L1/L2 và retry.
4. **Vẽ timeline race:** hai refresh chồng lấn; refresh + commit/invalidation; eviction; DELETE; replica lag; failover.
5. **Chọn điểm công bố nguyên tử:** `compute` của Caffeine cho một JVM, Lua/CAS của Redis cho shared value, hoặc con trỏ versioned snapshot.
6. **Chọn nơi giữ fence:** nếu key có thể mất, dùng control generation/watermark được giữ hoặc khôi phục đáng tin; không chỉ dựa vào version trong entry.
7. **Phối hợp commit và event:** transactional outbox nếu cần, consumer idempotent, version monotonic, theo dõi lag và khôi phục.
8. **Định nghĩa retry/fallback:** khi candidate bị reject hoặc nguồn lỗi, không tự tái dùng dữ liệu vượt hard freshness.
9. **Giữ dung lượng hữu hạn:** TTL của data key, dọn version/generation cũ, giám sát high-watermark metadata.
10. **Kiểm thử có barrier/fault injection:** bắt buộc tạo interleaving xấu trước khi triển khai.
11. **Đo read path thật:** version regression, stale served, p95/p99, origin QPS, số lần refresh bị loại và memory.

## 20. Bài tập tình huống

Một dịch vụ giá bán chạy **4 pod**, mỗi pod dùng Caffeine L1 và cùng dùng Redis L2. Database primary tăng `sourceVersion` mỗi khi thay đổi giá.

Ban đầu:

```text
Redis L2: Product SKU-123, v41, price 990000
Caffeine L1 (pod A): v41
Caffeine L1 (pod B): v41
```

Sau đó:

```text
T1  Pod A bắt đầu refresh R1, đọc replica v41, chậm trước publish.
T2  Primary commit giá mới v42, price 1090000.
T3  Outbox event v42 tới consumer, xóa Redis data key.
T4  Pod B refresh R2 từ primary, ghi Redis v42.
T5  Redis eviction xóa data key vì thiếu RAM.
T6  Pod A hoàn tất R1 và cố ghi Redis v41.
```

**Câu hỏi:**

1. Vì sao `cache.put` không điều kiện ở T6 là nguy hiểm?
2. Nếu chỉ so `incomingVersion` với Redis `sourceVersion` **trong data key**, cơ chế có chặn được T6 không? Vì sao?
3. `sourceVersion` khác gì `cachedAt`, TTL và thời điểm refresh hoàn tất?
4. Vì sao per-key lock trong pod A không đủ bảo vệ khi pod B cũng có refresh?
5. Thiết kế `generation` và `minSourceVersion` có thể chặn R1 như thế nào? Cần giữ metadata ở đâu?
6. Nếu loader mới đọc generation sau T3 nhưng tiếp tục lấy v41 từ replica trễ, chỉ so generation đã đủ chưa?
7. Redis Lua script phải kiểm tra và ghi những giá trị nào **trong cùng thao tác nguyên tử**?
8. Nếu event v42 được broker giao lại, vì sao `INCR generation` ở mỗi lần xử lý có thể gây lãng phí?
9. Nếu Caffeine L1 tại pod A chưa xóa v41, Redis L2 đã đúng v42, người dùng vẫn có thể thấy v41 không? Cần biện pháp gì?
10. Nếu sản phẩm bị DELETE ở v43, refresh v42 đang chạy phải được xử lý thế nào?
11. Nếu nguồn trả UUID opaque thay vì số version tăng, có thể dùng phép `>` để quyết định ghi không?
12. Bạn sẽ viết test race nào để chứng minh yêu cầu “không ghi lùi sau invalidation + eviction”?
13. Chọn ít nhất sáu metric để xác nhận cải tiến vừa đúng dữ liệu vừa không đẩy tải nguồn quá cao.

**Gợi ý đối chiếu:**

- R1 đọc v41 trước update; nếu ghi sau R2, nó tạo version regression.
- Sau eviction ở T5, data key không còn v42 để so, nên phép kiểm tra chỉ trên current entry có thể chấp nhận v41.
- Source version được nguồn bảo đảm theo phạm vi entity; cachedAt, TTL và completion timestamp chỉ là thời gian vòng đời cache.
- Local lock ở pod A không khóa pod B; cần kiểm soát tại điểm ghi L2 chung hoặc cơ chế versioned key.
- Event v42 nâng generation và watermark tối thiểu lên 42; R1 thuộc generation cũ và version 41 nên bị từ chối. Metadata điều khiển không được mất như data key thông thường.
- Chưa đủ. Loader thuộc generation mới nhưng data v41 vẫn thấp hơn floor 42; phải so watermark hoặc đọc nguồn đã bắt kịp.
- Cần so expected generation, minimum accepted sourceVersion, version đang cache rồi mới ghi payload/TTL nguyên tử trong phạm vi hỗ trợ.
- Event trùng làm generation tăng thêm, khiến cache thế hệ mới vừa làm ấm bị bỏ. Cần dedup theo eventId/group và update idempotent.
- Có. L1 cũ phải được invalidation, kiểm tra generation/version hoặc giới hạn stale theo hợp đồng.
- Tombstone/minVersion v43 hoặc generation mới ngăn kết quả v42 hồi sinh; reader/loader cần xử lý trạng thái đã xóa.
- Không. Opaque version thường chỉ hỗ trợ bằng/khác nếu không có hợp đồng thứ tự bổ sung.
- Tạo barrier cho R1 trước publish, commit/invalidate v42, ghi rồi evict v42, thả R1, assert không thể công bố v41.
- Theo dõi stale refresh suppressed, version regression, invalidation lag, source/replica lag, origin QPS, p95/p99, stale served, metadata failures và old-generation memory.

## Ghi nhớ

**Kết quả refresh hoàn tất muộn không nhất thiết mới hơn.** Không dùng thời điểm hoàn thành, `cachedAt` hay TTL để quyết định dữ liệu nào được phép ghi đè; hãy dùng `sourceVersion` có thứ tự được nguồn bảo đảm và công bố bằng thao tác so-và-ghi nguyên tử trong phạm vi provider. Khi data key có thể bị DELETE, hết TTL hoặc eviction, phép so với phiên bản **đang nằm trong entry** có thể mất tác dụng: cần **generation, high-watermark/tombstone hoặc con trỏ snapshot** có cơ chế lưu giữ/khôi phục đáng tin, và phải kiểm tra nguồn không trả phiên bản dưới watermark. Caffeine hỗ trợ cập nhật nguyên tử theo key trong một JVM; Redis hỗ trợ Lua/CAS theo phạm vi key/slot; Spring Cache không tự biến `@CachePut` thành conditional publish có phiên bản. Single-flight, rate limiting và TTL giúp giảm tải nhưng **không thay thế fencing và invalidation đúng thứ tự**. Chỉ kết luận thiết kế an toàn khi đã chủ động thử các race bất lợi và đo đồng thời **version regression, độ mới, độ trễ, origin QPS và dung lượng cache**.
