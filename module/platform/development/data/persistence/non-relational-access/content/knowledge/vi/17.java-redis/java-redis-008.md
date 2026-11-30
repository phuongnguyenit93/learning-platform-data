# Redis Cluster, hash slot và ràng buộc thao tác nhiều khóa

## 1. Tại sao chạy được trên Redis đơn lẻ nhưng lỗi khi lên Cluster?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các mô hình NoSQL gồm document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j). Chương **Java và Redis** đi từ cách dùng driver đến những ràng buộc thực tế khi dịch vụ Redis được triển khai theo **Redis Cluster**. Bài này tập trung vào câu hỏi: **nhiều key của một thao tác được đặt ở đâu, và khi nào chúng có thể được xử lý cùng nhau?**

Xét một ứng dụng giỏ hàng dùng hai key:

```text
cart:c-77:items  -> Hash(p-42 = 2, p-51 = 1)
cart:c-77:meta   -> Hash(owner = u-42, revision = 8)
```

Trên Redis chạy một instance, Java có thể dùng `MULTI/EXEC` hoặc Lua script thao tác hai key đó. Nhưng khi chuyển sang Redis Cluster, hai key **có thể nằm ở hai hash slot khác nhau**, được quản lý bởi các primary khác nhau. Một multi-key operation yêu cầu cùng slot có thể trả lỗi:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

Điều này không có nghĩa Java Driver bị lỗi hoặc Redis Cluster không cho phép lưu nhiều key. Redis Cluster **cho phép lưu key ở nhiều slot**, nhưng có quy tắc cụ thể đối với những lệnh cần xử lý đồng thời **nhiều key trong một thao tác server-side**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích Redis Cluster phân chia dữ liệu theo **16.384 hash slot**, không phân shard theo tên miền nghiệp vụ hoặc field trong Hash.
2. Hiểu công thức **CRC16**, quy tắc **hash tag** và phân biệt *cùng prefix*, *cùng slot*, *cùng node* và *cùng key*.
3. Biết khi nào `MGET`/`MSET`, `MULTI/EXEC`, `WATCH`, Lua script và Redis Function chịu ràng buộc multi-key trên Cluster.
4. Sử dụng Java với **Lettuce/Spring Data Redis** để gọi các thao tác single-key và multi-key theo thiết kế đúng slot.
5. Thiết kế naming, TTL, transaction, idempotency và phân bố tải mà không dồn cả tenant vào một hot slot.
6. Xử lý các chuyển động topology như **MOVED/ASK**, lỗi kết nối, retry không chắc chắn và kiểm thử tích hợp trên Redis Cluster thật.

## 2. Redis Cluster tổ chức dữ liệu ra sao?

Trong Redis Cluster theo cơ chế hash-slot sharding thông thường, toàn bộ không gian key được chia thành **16.384 slot**, đánh số từ **0 đến 16.383**. Mỗi slot được gán cho một primary node tại thời điểm nhất định; replica của primary hỗ trợ sao chép dữ liệu và failover theo cấu hình cluster.

```mermaid
flowchart TD
    A[Java + Lettuce cluster-aware client] --> B[16.384 hash slots]
    B --> C[Primary A: một tập slot]
    B --> D[Primary B: một tập slot]
    B --> E[Primary C: một tập slot]
    C --> F[Replica A]
    D --> G[Replica B]
    E --> H[Replica C]
```

Sơ đồ chỉ minh họa ba primary và ba replica; một cluster thực có số lượng node, số slot mỗi node, topology và chính sách replica tùy cấu hình. **Slot là đơn vị phân bố key**, không phải một physical server cố định: khi thêm/bớt node hoặc cân bằng dữ liệu, ownership của slot có thể thay đổi.

### 2.1. Cách tính hash slot

Về nguyên tắc, Redis Cluster sử dụng:

```text
slot = CRC16(keyBytes) mod 16384
```

Trong đó `keyBytes` là chuỗi byte thực tế mà Redis nhận, **không nhất thiết giống chuỗi Java hiển thị trên log** nếu serializer thêm byte, thay encoding hoặc dùng Java object serialization.

Ngoại lệ có chủ đích là **hash tag**. Nếu tên key chứa một cặp ngoặc nhọn hợp lệ với phần giữa không rỗng, Redis Cluster dùng **phần nằm trong cặp ngoặc nhọn được chọn theo quy tắc hash tag** để tính slot:

```text
cart:{c-77}:items     -> tính CRC16 của "c-77"
cart:{c-77}:meta      -> tính CRC16 của "c-77"
cart:{c-77}:receipt   -> tính CRC16 của "c-77"
```

Các key trên khác nhau nhưng **đảm bảo cùng slot** trong cơ chế tính slot này.

Ngược lại:

```text
cart:c-77:items
cart:c-77:meta
```

chỉ có prefix giống nhau; **không có bảo đảm cùng slot**. Hai key không có hash tag vẫn *có thể* vô tình rơi cùng slot do phép modulo, nhưng không nên thiết kế hệ thống dựa vào va chạm ngẫu nhiên đó.

### 2.2. Hash tag không phải namespace hay transaction

Phân biệt:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Cùng prefix** | `cart:c-77:items` và `cart:c-77:meta` | Quy ước tên của ứng dụng; không bảo đảm cùng slot |
| **Cùng hash tag** | `cart:{c-77}:items` và `cart:{c-77}:meta` | Hai key được băm cùng phần `c-77` và có cùng slot |
| **Cùng slot** | Hai key băm ra slot 815 (minh họa) | Cùng slot owner tại một thời điểm; là điều kiện cho nhiều multi-key operation |
| **Cùng primary node** | Hai slot khác nhau cùng đang do node A quản lý | Không làm hai key khác slot tự hợp lệ với mọi lệnh multi-key |
| **Cùng một key** | Các field trong `cart:{c-77}:items` Hash | Chỉ một key/slot; một số lệnh Hash có thể thao tác nhiều field nguyên tử |
| **Cùng transaction** | `MULTI/EXEC` trên key đủ điều kiện | Các command được nhóm theo semantics Redis; hash tag riêng nó không mở transaction |

Điểm dễ sai: **hai slot khác nhau cùng trên một node vẫn không mặc nhiên được phép dùng một multi-key command** vốn yêu cầu cùng slot. Cũng vậy, **cùng slot không tự làm hai lệnh `HSET` gửi riêng thành một transaction**.

### 2.3. Hash tag được nhận diện thế nào?

Ví dụ:

```text
{u-42}:profile       -> tag "u-42"
user:{u-42}:roles    -> tag "u-42"
user:{u-42}:cache:v2 -> tag "u-42"
user:{}:roles        -> cặp {} rỗng, không dùng tag rỗng
user:{u-42}:roles    -> khác key "user:u-42:roles"
```

Không dựa vào một formatter chấp nhận tùy ý dấu `{` hoặc `}` từ user input. Quy tắc tìm hash tag của Redis có thứ tự cụ thể; chuỗi tên phức tạp/nhiều dấu ngoặc có thể băm khác dự định. Hãy **quy ước duy nhất một tag hợp lệ** được tạo từ ID đã chuẩn hóa.

## 3. Kiểm tra slot và trạng thái Cluster

Khi có một Redis Cluster chạy thực tế, dùng `redis-cli` ở chế độ cluster-aware:

```bash
redis-cli -c -h redis-node.example.test -p 6379
```

Trong phiên Redis CLI:

```text
CLUSTER KEYSLOT cart:{c-77}:items
CLUSTER KEYSLOT cart:{c-77}:meta
CLUSTER KEYSLOT cart:{c-78}:items
CLUSTER INFO
CLUSTER SLOTS
```

Hai key đầu **phải có cùng số slot**. Key `c-78` thường có slot khác, nhưng không khẳng định chắc chắn vì 16.384 slot ít hơn số tên key có thể có. `CLUSTER SLOTS` giúp khám phá các khoảng slot và node được công bố; API khám phá mới hơn như `CLUSTER SHARDS` có thể được dùng tùy phiên bản/client.

Đây là các lệnh **chẩn đoán**, có thể bị giới hạn bởi ACL hoặc managed service. Không đặt password/token vào dòng lệnh hoặc shell history; dùng cơ chế cấp credential an toàn của môi trường.

### 3.1. Phân biệt Redis Cluster với Sentinel

**Sentinel** thường quản lý giám sát/failover cho một nhóm primary/replica theo mô hình không phân shard key bằng hash slot Redis Cluster. **Redis Cluster** có cơ chế định tuyến theo slot và có thể gồm nhiều primary nắm các tập slot. Một Java client được cấu hình cho Sentinel không tự trở thành client Redis Cluster chỉ vì cả hai đều có replica/failover.

| Cách triển khai | Phân phối key | Điều cần dùng từ client |
|---|---|---|
| Một Redis instance | Một server | URI/client phù hợp, không có cluster slot routing |
| Redis primary/replica + Sentinel | Không tự chia key thành 16.384 slot | Sentinel-aware discovery/failover |
| Redis Cluster | Các key thuộc 16.384 hash slot | **Cluster-aware** routing và topology updates |

Một deployment managed có thể cung cấp endpoint/proxy riêng; kiểm tra hợp đồng của nhà cung cấp thay vì mặc định mọi triển khai nhiều node đều mang semantics Redis Cluster OSS.

## 4. Lệnh một khóa và lệnh nhiều khóa khác gì?

Một **single-key operation** như `GET k`, `HGET hash field`, `HINCRBY hash field delta` hoặc `ZADD zset score member` chỉ cần route đến primary sở hữu slot của key đó (trừ các chế độ đọc replica được cấu hình và hỗ trợ).

**Multi-key operations** có thể cần cùng lúc truy cập hai hay nhiều key, ví dụ:

```text
MGET cart:c-77:items cart:c-77:meta
MSET cart:c-77:items "..." cart:c-77:meta "..."
DEL cart:c-77:items cart:c-77:meta
SUNION group:1 group:2
RENAME old:key new:key
```

Trên Redis Cluster thông thường, những lệnh multi-key đòi hỏi xử lý trên server theo cùng hash slot có thể trả `CROSSSLOT` nếu key được băm ra các slot khác nhau. **Tập lệnh, các ngoại lệ và cách client xử lý có thể phụ thuộc phiên bản/driver**. Một số thư viện *tách* một thao tác cấp client thành nhiều lệnh single-key rồi gộp kết quả (ví dụ cách triển khai `MGET` trên nhiều slot), nhưng đó **không phải một multi-key command server-side nguyên tử**.

### 4.1. Ví dụ thất bại

```text
> MSET cart:c-77:items "a" cart:c-77:meta "b"
(error) CROSSSLOT Keys in request don't hash to the same slot
```

Không phụ thuộc vào việc hai key “có vẻ cùng một cart” hay cùng prefix. **Ranh giới Redis biết là slot**.

### 4.2. Sửa bằng tag — khi cần thao tác chung

```text
MSET cart:{c-77}:items "a" cart:{c-77}:meta "b"
MGET cart:{c-77}:items cart:{c-77}:meta
```

Cả hai key chứa tag `{c-77}` và cùng slot. Lưu ý ví dụ dùng String để minh họa `MSET`. Nếu `cart:{c-77}:items` được thiết kế là **Hash**, không được ghi String vào cùng key chỉ để dùng `MSET`: việc đổi type có thể gây `WRONGTYPE` và làm hỏng hợp đồng dữ liệu. Với Hash items và Hash meta, dùng command Hash hoặc script/transaction phù hợp.

### 4.3. Tránh hiểu sai scatter/gather của Java driver

Giả sử client Java trả được danh sách kết quả cho 100 key nằm trên 5 slot. Nó có thể đã gửi nhiều `GET` đến nhiều node rồi sắp xếp kết quả lại. Điều này hữu ích để giảm lập trình thủ công, nhưng:

- Một vài key có thể thay đổi giữa các lần đọc.
- Nếu một node timeout, một phần kết quả có thể lấy được còn phần khác thất bại.
- Không có **snapshot nhất quán toàn Cluster** chỉ từ việc client tổng hợp kết quả.
- Không có **rollback xuyên slot** khi một lệnh ghi đã thành công trên một node còn lệnh khác thất bại.

Vì vậy phải phân biệt **tiện ích API của client** với **bảo đảm atomicity của Redis server**.

## 5. Các thao tác nhiều khóa cần hiểu rõ ràng buộc

Không phải mọi lệnh “có nhiều đối số” đều là *multi-key*. Ví dụ:

```text
HGET  cart:{c-77}:items p-42
HMGET cart:{c-77}:items p-42 p-51
HSET  cart:{c-77}:items p-42 2 p-51 1
```

Ba lệnh trên chỉ nhắm đến **một Redis key** `cart:{c-77}:items`; `p-42` và `p-51` là **field của Hash**, không phải Redis key. Ngược lại:

```text
MGET cart:{c-77}:items cart:{c-77}:meta
```

nhắm đến **hai Redis key**. Nếu một key đang là Hash, `MGET` vẫn không đọc được nó như String; lệnh có thể gặp `WRONGTYPE` dù hai key cùng slot. Cần kiểm tra **cả ràng buộc slot lẫn kiểu dữ liệu**.

### 5.1. Bảng thao tác điển hình

| Thao tác | Số Redis key liên quan | Yêu cầu và lưu ý trên Cluster |
|---|---:|---|
| `GET key`, `SET key value` | 1 | Route theo slot key; bình thường không gặp lỗi cross-slot |
| `HGET hash field`, `HSET hash field value` | 1 | Nhiều Hash field vẫn thuộc một slot |
| `MGET key1 key2`, `MSET key1 val1 key2 val2` | Nhiều | Server-side multi-key yêu cầu slot tương thích; library có thể scatter/gather một số API, không hàm ý atomic |
| `DEL key1 key2`, `EXISTS key1 key2` | Nhiều | Cần xét hạn chế server/client cho cross-slot; có thể dùng lệnh từng key nếu không cần atomic |
| `SUNION set1 set2` | Nhiều | Nếu là một lệnh server-side, các key thường phải co-locate cùng slot |
| `RENAME source destination` | 2 | Cần điều kiện slot phù hợp; không dùng để chuyển data tùy ý giữa shard |
| `MULTI/EXEC` chứa lệnh trên nhiều key | Nhiều | Các key trong một transaction Cluster phải đáp ứng cùng slot; transaction không trải các slot độc lập |
| `WATCH key1 key2` | Nhiều | Cần đảm bảo connection và các key tương thích với ràng buộc transaction/slot |
| `EVAL`/`EVALSHA` với `KEYS` | Nhiều | Keys phải được khai báo đúng và đáp ứng slot restriction của script |
| Redis Function dùng nhiều key | Nhiều | Bị ràng buộc tương tự theo mô hình thực thi Cluster và phiên bản |

**Cảnh báo phiên bản:** danh sách là hướng dẫn cho mô hình Redis Cluster thông thường; khả năng một command được hỗ trợ, cách xử lý cross-slot của Redis phiên bản mới, proxy hoặc thư viện Java có thể khác. Với thiết kế yêu cầu atomicity, hãy kiểm tra **command chạy thực tế trên server**, không chỉ thấy API phía Java trả được dữ liệu.

### 5.2. Batch và pipelining không tương đương transaction

Giả sử cần lấy trạng thái 100 sản phẩm:

```text
GET product:p-1:summary
GET product:p-2:summary
...
GET product:p-100:summary
```

Một client Cluster-aware có thể gửi các `GET` song song tới những node giữ slot tương ứng, hoặc pipeline theo connection. Điều này **giảm round-trip và cải thiện throughput**, nhưng không tạo snapshot nguyên tử của 100 sản phẩm; mỗi key vẫn có thể bị cập nhật tại thời điểm khác nhau.

Tương tự, nhóm nhiều lệnh `SET` vào một batch không tạo rollback nếu lệnh thứ 75 thất bại sau 74 lệnh đã thành công. Khi một bất biến buộc **all-or-nothing**, cần thiết kế ranh giới transaction theo **cùng slot** hoặc thay đổi mô hình lưu dữ liệu.

### 5.3. Multi-key delete: đừng lạm dụng xóa theo prefix

Ví dụ người dùng muốn xóa toàn bộ cache của một cart:

```text
cart:{c-77}:items
cart:{c-77}:meta
cart:{c-77}:receipt:R42
```

Không nên thực thi `KEYS cart:*` trên production để liệt kê dữ liệu mỗi lần xóa. Thay vào đó:

- Biết trước danh sách key hoặc lưu một chỉ mục rõ ràng khi vòng đời yêu cầu.
- Xóa theo key cụ thể qua single-key command hoặc script đa key cùng slot.
- Với cleanup số lượng lớn, dùng `SCAN`/`UNLINK` theo lô, giới hạn tài nguyên và nhận diện kết quả chưa hoàn tất.
- Không xóa idempotency receipt khi nó còn phải bảo vệ cửa sổ retry; **TTL của receipt có thể dài hơn tuổi thọ cart**.

Không đặt toàn bộ key cùng prefix vào một tag chung rồi mặc định xóa/flush cả tenant: hậu quả về tải, quyền truy cập và mất dữ liệu có thể rất lớn.

## 6. Lua script: tính nguyên tử nằm trong ranh giới slot

Redis script có thể kiểm tra điều kiện và cập nhật các key liên quan trong một lần thực thi, không bị command client khác chen vào giữa. Nhưng trên Redis Cluster, **một script không được tùy ý đọc/ghi key nằm trên những slot khác nhau**; những key mà script truy cập phải được khai báo/đưa vào `KEYS` đúng quy tắc và thỏa ràng buộc của Cluster.

Ví dụ giỏ hàng có hai Hash key:

```text
cart:{c-77}:items  -> Hash(SKU -> quantity)
cart:{c-77}:meta   -> Hash(updatedAt -> ISO timestamp)
```

Trong Redis CLI:

```text
EVAL "redis.call('HSET', KEYS[1], ARGV[1], ARGV[2]); return redis.call('HSET', KEYS[2], 'updatedAt', ARGV[3])" 2 cart:{c-77}:items cart:{c-77}:meta p-42 2 2026-11-29T10:00:00Z
```

`2` sau phần script là số lượng **key arguments**. Hai key có cùng hash tag `{c-77}`, còn SKU, quantity và thời gian là **ARGV**, không phải key. Ví dụ chỉ minh họa cú pháp; production không nên xây script từ chuỗi request mà không validate.

### 6.1. Không giấu tên Redis key trong ARGV

**Sai về mô hình và dễ gây rắc rối Cluster:**

```lua
-- ARGV[1] được dùng làm tên Redis key tại runtime.
return redis.call('GET', ARGV[1])
```

Một script cần biết trước những **Redis key mà nó truy cập** qua `KEYS` được truyền tường minh. Redis cần thông tin này cho routing/kiểm tra slot và các cơ chế thực thi, nên không tự dựng tên key từ nội dung một Hash, từ ARGV hay từ kết quả truy vấn rồi thực hiện lệnh sang slot khác.

**Đúng hơn:**

```lua
-- KEYS[1] là tên Redis key đã được client liệt kê.
-- ARGV[1] là field trong Hash.
return redis.call('HGET', KEYS[1], ARGV[1])
```

Phân biệt tên Redis key và Hash field rất quan trọng: `HGET KEYS[1] ARGV[1]` vẫn là **single-key operation** dù field được truyền ở `ARGV`.

### 6.2. Một transaction cùng slot cũng không tự chống retry lặp

Giả sử chạy:

```text
MULTI
HINCRBY cart:{c-77}:items p-42 1
HSET cart:{c-77}:meta lastModifiedAt 2026-11-29T10:01:00Z
EXEC
```

Tùy điều kiện kết nối và server, giao dịch có thể hoàn tất nhưng phản hồi `EXEC` không tới Java do timeout. Nếu client tự gửi lại cả nhóm lệnh như một yêu cầu mới, `HINCRBY` có thể **tăng thêm lần nữa**.

`MULTI/EXEC` điều khiển tính xen kẽ của các lệnh trong phạm vi Redis, **không tự cung cấp end-to-end exactly-once** cho một ý định nghiệp vụ. Nếu yêu cầu “mỗi requestId chỉ được tăng số lượng một lần”, cần lưu dấu idempotency trong phạm vi atomic thích hợp.

### 6.3. Lua không có rollback SQL tổng quát

Không được hiểu “Lua script atomic” là “nếu dòng cuối có lỗi thì mọi thay đổi ở các dòng trước tự rollback”. Nếu script đã thực hiện một write rồi gặp runtime error ở bước sau, những thay đổi trước lỗi có thể vẫn tồn tại. Do đó:

1. Validate kiểu key, dữ liệu đầu vào, giới hạn số và cấu trúc trước khi viết.
2. Giữ script ngắn, không tạo vòng lặp lớn làm nghẽn event loop.
3. Thiết kế thứ tự write để giảm khả năng phát sinh lỗi sau write.
4. Kiểm thử `WRONGTYPE`, dữ liệu hỏng, timeout và failover.
5. Không dựa vào script Redis để làm transaction với MongoDB, Cassandra, Neo4j hay payment provider.

## 7. Ví dụ hoàn chỉnh: một Cart và receipt cùng hash slot

Một lệnh nghiệp vụ `AddItem(cartId, sku, delta, operationId)` cần đảm bảo:

- `delta` là số nguyên dương, số lượng sau cập nhật không vượt `maxQty`.
- Giỏ và metadata của giỏ được cập nhật trong một script.
- Cùng `operationId` và cùng fingerprint retry không làm tăng quantity lần hai.
- Receipt có TTL đủ dài theo hợp đồng retry.
- Toàn bộ key script truy cập đều ở **cùng slot của cart**, không dồn tất cả cart của một tenant vào một slot.

Đặt tên ba key:

```text
cart:{c-77}:items         -> Hash(SKU -> quantity)
cart:{c-77}:meta          -> Hash(updatedAt -> ISO timestamp)
cart:{c-77}:op:R42        -> Hash(fingerprint, result)
```

Hash tag `{c-77}` là ranh giới co-location. Trong hệ thống nhiều cart, `{c-78}` và `{c-79}` có thể được phân bố sang những slot khác.

### 7.1. Script kiểm tra, cập nhật và lưu kết quả

```lua
-- KEYS[1] = cart:{c-77}:items
-- KEYS[2] = cart:{c-77}:meta
-- KEYS[3] = cart:{c-77}:op:R42
--
-- ARGV[1] = SKU
-- ARGV[2] = delta (số nguyên dương)
-- ARGV[3] = maxQty (số nguyên dương)
-- ARGV[4] = fingerprint của request
-- ARGV[5] = updatedAt đã được validate từ application
-- ARGV[6] = cartTtlMs
-- ARGV[7] = receiptTtlMs
--
-- Kết quả: >= 0 là quantity cuối; -1 input lỗi;
-- -2 vượt giới hạn; -3 reuse key với fingerprint khác;
-- -4 dữ liệu lưu trữ sai kiểu.

local delta = tonumber(ARGV[2])
local maximum = tonumber(ARGV[3])
local cartTtl = tonumber(ARGV[6])
local receiptTtl = tonumber(ARGV[7])

if not delta or delta <= 0 or delta % 1 ~= 0
   or not maximum or maximum < 1 or maximum % 1 ~= 0
   or not cartTtl or cartTtl <= 0 or cartTtl % 1 ~= 0
   or not receiptTtl or receiptTtl <= 0 or receiptTtl % 1 ~= 0
   or ARGV[1] == '' or ARGV[4] == '' then
  return -1
end

-- Validate kiểu trước khi có bất kỳ write nào.
for i = 1, 3 do
  local t = redis.call('TYPE', KEYS[i]).ok
  if t ~= 'none' and t ~= 'hash' then
    return -4
  end
end

local savedFingerprint =
    redis.call('HGET', KEYS[3], 'fingerprint')
if savedFingerprint then
  if savedFingerprint ~= ARGV[4] then
    return -3
  end
  local prior = redis.call('HGET', KEYS[3], 'result')
  if not prior or not tonumber(prior) then
    return -4
  end
  return tonumber(prior)
end

local raw = redis.call('HGET', KEYS[1], ARGV[1])
local current = 0
if raw then
  current = tonumber(raw)
  if not current or current < 0 or current % 1 ~= 0 then
    return -4
  end
end

if current + delta > maximum then
  return -2 -- Policy: chưa lưu receipt cho request bị từ chối.
end

local newQty = redis.call(
    'HINCRBY', KEYS[1], ARGV[1], delta)
redis.call('HSET', KEYS[2], 'updatedAt', ARGV[5])
redis.call('PEXPIRE', KEYS[1], cartTtl)
redis.call('PEXPIRE', KEYS[2], cartTtl)
redis.call('HSET', KEYS[3],
    'fingerprint', ARGV[4],
    'result', tostring(newQty))
redis.call('PEXPIRE', KEYS[3], receiptTtl)

return newQty
```

**Phạm vi và hạn chế của ví dụ:**

- Cần validate thêm **giới hạn số** và range của `HINCRBY`, tránh giá trị Lua number quá lớn hoặc overflow Redis signed 64-bit integer; ví dụ giả định quantity nhỏ, tối đa hàng trăm.
- Nếu lỗi runtime vẫn có thể phát sinh sau write (ví dụ áp lực bộ nhớ), Redis Lua **không có rollback tự động**. Có thể cần biện pháp đảm bảo bền vững/reconciliation phù hợp với mức rủi ro.
- Kết quả âm mã hóa lỗi; quantity hợp lệ ở ví dụ không âm, nên không nhập nhằng.
- Script **chỉ lưu receipt khi thao tác tăng thành công**. Nếu vượt hạn mức, cùng key có thể được thử lại khi dữ liệu thay đổi. Đây là chính sách được chọn; một API muốn replay cả lỗi nghiệp vụ cần lưu kết quả từ chối theo hợp đồng.
- Nếu client timeout sau script thành công, đọc lại `cart:{c-77}:op:R42` hoặc gửi **đúng requestId/fingerprint** sẽ trả quantity đã lưu khi receipt còn hiệu lực.
- `cartTtlMs` và `receiptTtlMs` không nhất thiết giống nhau. Nếu receipt hết hạn trước cửa sổ retry được cam kết, request cũ có thể bị thực thi lần nữa.
- Script atomic trên một Redis primary **không tự đảm bảo durability qua mọi failover**; persistence/replication phải phù hợp với giá trị nghiệp vụ của cart/receipt.

### 7.2. Lựa chọn key trong bài toán thực tế

Nếu mỗi cart có nhiều operation IDs, sẽ có nhiều receipt key trên **cùng slot của cart**, phù hợp nhu cầu atomic của một cart nhưng có thể tạo thêm memory pressure. Cần giới hạn retention, số request và xử lý cleanup; không cho user gửi operationId dài/vô hạn.

Nếu receipt cần tồn tại bền vững xuyên nhiều tháng hoặc thanh toán đã xảy ra ở hệ khác, Redis TTL receipt không phải bằng chứng đủ. Hãy đưa command/receipt đến datastore có thẩm quyền hoặc workflow bền vững, và dùng Redis làm cache/phần phối hợp khi phù hợp.

## 8. Spring Boot, Lettuce và kết nối Redis Cluster từ Java

Trong Java, **Lettuce** là một client phổ biến, được Spring Data Redis hỗ trợ. Lettuce có API đồng bộ, bất đồng bộ và reactive; Spring Data Redis cung cấp `RedisTemplate`, `StringRedisTemplate` và các operations abstraction. Khi kết nối tới Redis Cluster, cần **client cluster-aware** biết khám phá topology và định tuyến theo slot.

### 8.1. Cấu hình Spring Boot theo cluster nodes

Ví dụ cấu hình cho một ứng dụng Spring Boot sử dụng phiên bản tương thích với `spring.data.redis.*`:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
      timeout: 2s
      connect-timeout: 2s
```

Đây là địa chỉ minh họa. Trong production, phải cấu hình **TLS, authentication/ACL, secret source, DNS và client topology discovery** theo hạ tầng thật. Không hardcode mật khẩu vào repository hoặc URI ví dụ.

Ứng dụng thường chỉ cần một vài seed nodes: Lettuce khám phá mapping slot → node từ cluster. Nhưng các hostname/port mà Redis công bố phải **truy cập được từ nơi ứng dụng chạy**. Nếu Redis trong Docker/Kubernetes quảng bá hostname nội bộ không resolve được từ Java ngoài mạng đó, driver có thể kết nối seed thành công rồi lỗi khi route sang node khác.

### 8.2. Khi nào cần tự cấu hình Lettuce?

Spring Boot auto-configuration thường đã đủ khi chỉ cần nodes, timeout, TLS/ACL. Nếu cần kiểm soát **topology refresh** hoặc client options, có thể tự cấu hình factory trên stack Spring Data Redis/Lettuce phù hợp:

```java
import java.time.Duration;
import java.util.List;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisClusterConfiguration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.data.redis.core.StringRedisTemplate;

@Configuration
class ExampleClusterRedisConfiguration {
    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        RedisClusterConfiguration cluster =
            new RedisClusterConfiguration(List.of(
                "redis-a.internal:6379",
                "redis-b.internal:6379",
                "redis-c.internal:6379"));

        ClusterTopologyRefreshOptions refresh =
            ClusterTopologyRefreshOptions.builder()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .enableAllAdaptiveRefreshTriggers()
                .build();

        ClusterClientOptions clientOptions =
            ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build();

        LettuceClientConfiguration client =
            LettuceClientConfiguration.builder()
                .clientOptions(clientOptions)
                .commandTimeout(Duration.ofSeconds(2))
                .build();

        return new LettuceConnectionFactory(cluster, client);
    }

    @Bean
    StringRedisTemplate stringRedisTemplate(
            RedisConnectionFactory factory) {
        return new StringRedisTemplate(factory);
    }
}
```

Đây là **cấu hình minh họa**. Nếu ứng dụng đã có Redis auto-configuration, không khai báo thêm factory/template trùng mà không biết bean nào sẽ được sử dụng. Phiên bản Spring Data Redis, Spring Boot và Lettuce có thể thay đổi overload/builder API và các mặc định; xác minh dependency thực tế. Mẫu trên cố tình không chứa credential/TLS: hệ thống production phải bổ sung chúng qua cấu hình bảo mật, không copy nguyên để triển khai.

**Topology refresh** giúp client cập nhật bản đồ slot/node khi cluster thay đổi, không giúp thực hiện atomic transaction xuyên slot. Nó cũng không đảm bảo retry không bị lặp tác dụng khi timeout xảy ra sau write.

### 8.3. Driver cluster-aware khác Redis standalone client

Một Redis client không biết Cluster có thể:

- Chỉ gửi lệnh tới seed node bất kể key thuộc slot nào.
- Nhận lỗi `MOVED` và không biết cập nhật slot routing.
- Kết nối đúng một node rồi đọc nhầm dữ liệu “không có” do chuyển hướng thất bại hoặc lỗi bị che giấu.

Cluster-aware client biết xử lý redirect, topology refresh và route theo key. Không tự viết vòng lặp HTTP/Redis “nếu MOVED thì parse địa chỉ rồi tạo client mới” khi Lettuce đã cung cấp cơ chế này; cách tự làm dễ sai trước resharding, TLS và mạng có nhiều endpoint.

### 8.4. Read from replica không mặc định có cùng dữ liệu mới nhất

Redis Cluster thông thường nhân bản từ primary sang replica theo mô hình có thể **bất đồng bộ**. Một số client có chế độ đọc từ replica khi được cấu hình và Redis topology hỗ trợ, nhưng read từ replica có thể thấy dữ liệu cũ. Với các lệnh thay đổi trạng thái, route phải theo semantics của primary.

Nếu ứng dụng dùng Redis làm cache, replica lag có thể chỉ gây stale cache; nếu dùng Redis làm **nguồn cấp phát quota**, stale read từ replica có thể dẫn đến quyết định sai. Không lấy cùng hash slot làm bằng chứng về *strong read-after-write* trên replica.

## 9. Java: tạo nhóm key cùng slot một cách an toàn

Ứng dụng nên có **một factory tạo tên key** được dùng nhất quán. Không để mỗi repository tự ghép chuỗi khác nhau rồi phát hiện lỗi `CROSSSLOT` khi chạy production.

### 9.1. Key factory theo tenant và cart

```java
import java.util.Objects;
import java.util.regex.Pattern;

record CartKeySet(String items, String meta, String receipt) {
    private static final Pattern SAFE =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    static CartKeySet forOperation(
            String tenantId, String cartId, String operationId) {
        check(tenantId);
        check(cartId);
        check(operationId);

        // Length-prefix giúp phân biệt các tuple khi ID có dấu '_'.
        String tagValue = "t" + tenantId.length() + ":" + tenantId
            + "|c" + cartId.length() + ":" + cartId;
        String tag = "{" + tagValue + "}";

        return new CartKeySet(
            "cart:" + tag + ":items",
            "cart:" + tag + ":meta",
            "cart:" + tag + ":op:" + operationId
        );
    }

    private static void check(String id) {
        Objects.requireNonNull(id, "id");
        if (!SAFE.matcher(id).matches()) {
            throw new IllegalArgumentException("Invalid key component");
        }
    }
}
```

Ví dụ:

```text
cart:{t8:tenant-7|c4:c-77}:items
cart:{t8:tenant-7|c4:c-77}:meta
cart:{t8:tenant-7|c4:c-77}:op:R42
```

Ba key có cùng hash tag tạo từ **tuple (tenant, cart)**. Việc length-prefix tránh trường hợp hai cách ghép ID khác nhau tạo cùng tag. Ký tự `{`/`}` do formatter kiểm soát; client không được tự chèn hash tag bất kỳ vào ID. Dùng tag theo cart thay vì theo toàn tenant giúp nhiều cart có thể phân bố giữa các slot/node.

**Không tự suy ra các cart khác chắc chắn ở slot khác.** Hàm hash hữu hạn nên có thể có va chạm slot; mục tiêu là phân bố tốt theo tập ID, không phải có một slot duy nhất cho mọi cart.

### 9.2. Kiểm tra hash slot bằng Java (phục vụ học và test)

Có thể tự hiện thực phép băm CRC16/XMODEM để chứng minh quy tắc, nhưng trong production nên dựa vào client/thư viện và xác minh với `CLUSTER KEYSLOT`, không dùng mã băm tự viết để thay thế topology routing của Lettuce.

```java
import java.nio.charset.StandardCharsets;

final class RedisHashSlots {
    static int slot(String redisKey) {
        String part = redisKey;
        int open = redisKey.indexOf('{');
        if (open >= 0) {
            int close = redisKey.indexOf('}', open + 1);
            if (close > open + 1) {
                part = redisKey.substring(open + 1, close);
            }
        }

        byte[] bytes = part.getBytes(StandardCharsets.UTF_8);
        int crc = 0; // CRC16/XMODEM, polynomial 0x1021.
        for (byte b : bytes) {
            crc ^= (b & 0xff) << 8;
            for (int i = 0; i < 8; i++) {
                if ((crc & 0x8000) != 0) {
                    crc = ((crc << 1) ^ 0x1021) & 0xffff;
                } else {
                    crc = (crc << 1) & 0xffff;
                }
            }
        }
        return crc % 16384;
    }
}
```

Lưu ý: ví dụ dùng tên key là UTF-8 string được `StringRedisTemplate` gửi tương ứng; nếu dùng custom binary serializer, phép băm phải chạy trên **đúng byte** mà Redis nhận. Với key unicode không chuẩn/byte tùy ý, hãy kiểm tra thuật toán trên bytes trực tiếp và so với server.

Test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RedisHashSlotTest {
    @Test
    void allKeysOfOneCartHaveTheSameSlot() {
        CartKeySet keys =
            CartKeySet.forOperation("tenant-7", "c-77", "R42");
        assertEquals(
            RedisHashSlots.slot(keys.items()),
            RedisHashSlots.slot(keys.meta()));
        assertEquals(
            RedisHashSlots.slot(keys.items()),
            RedisHashSlots.slot(keys.receipt()));
    }
}
```

Đây là **unit test naming rule**, không kiểm tra hoạt động Redis Cluster thật. Integration test vẫn cần `CLUSTER KEYSLOT`/luồng transaction và các lỗi topology để xác nhận client và server cùng hiểu byte representation.

## 10. Spring Data Redis: thực thi script đa key cùng slot

Ta sẽ gọi script ở mục 7 bằng `StringRedisTemplate` và `RedisScript<Long>`. Trong dự án Java thật, đặt nội dung script vào resource ví dụ `src/main/resources/redis/add-cart-item.lua`. **Bài Markdown này đã cung cấp toàn bộ nội dung Lua ở mục 7**; tên resource là bước triển khai khi người học dựng ứng dụng, không phải một file được tạo cùng bài học.

### 10.1. Đăng ký `RedisScript`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.data.redis.core.script.RedisScript;

@Configuration
class CartScriptConfiguration {
    @Bean
    RedisScript<Long> addCartItemScript() {
        return RedisScript.of(
            new ClassPathResource("redis/add-cart-item.lua"),
            Long.class);
    }
}
```

Spring Data Redis có thể dùng cached script hash và các lệnh phù hợp như `EVALSHA`/`EVAL` theo hỗ trợ của thư viện/server. Script cache có thể mất khi server restart/failover; client/script executor phải xử lý tình huống script chưa có trên node tương ứng. Không phụ thuộc việc một script đã được load trên node A thì sẽ có trên mọi primary của Cluster.

### 10.2. Gọi script bằng key factory

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;

final class ClusterCartWriter {
    private final StringRedisTemplate redis;
    private final RedisScript<Long> addScript;

    ClusterCartWriter(
            StringRedisTemplate redis, RedisScript<Long> addScript) {
        this.redis = Objects.requireNonNull(redis);
        this.addScript = Objects.requireNonNull(addScript);
    }

    long addItem(
            String tenantId, String cartId, String operationId,
            String sku, int delta, int maxQty, String fingerprint) {
        if (sku == null || sku.isBlank()
                || delta < 1 || maxQty < delta || maxQty > 1000
                || fingerprint == null || fingerprint.isBlank()) {
            throw new IllegalArgumentException("Invalid cart command");
        }

        CartKeySet keys =
            CartKeySet.forOperation(tenantId, cartId, operationId);

        Long result = redis.execute(
            addScript,
            List.of(keys.items(), keys.meta(), keys.receipt()),
            sku,
            Integer.toString(delta),
            Integer.toString(maxQty),
            fingerprint,
            Instant.now().toString(),
            Long.toString(Duration.ofMinutes(30).toMillis()),
            Long.toString(Duration.ofDays(7).toMillis()));

        if (result == null) {
            throw new IllegalStateException(
                "Redis script returned no result");
        }
        if (result < 0) {
            throw new IllegalStateException(
                "Cart update rejected with code " + result);
        }
        return result;
    }
}
```

Các điểm cần kiểm tra:

- Danh sách `List.of(keys.items(), keys.meta(), keys.receipt())` là **KEYS[1..3]**, theo đúng thứ tự script. Các đối số phía sau là **ARGV[1..7]**.
- Spring Data Redis/Lettuce route script dựa trên key hợp lệ; cả ba key có cùng tag nên đáp ứng điều kiện slot.
- `StringRedisTemplate` giữ biểu diễn String cho key/hash field/value; khi viết raw data bằng client khác, cần bảo đảm cùng schema/serializer.
- `result < 0` được đổi thành exception chỉ để minh họa. Trong production, nên map `-2` thành domain conflict, `-3` thành key-reuse mismatch, `-4` thành cảnh báo dữ liệu và chỉ retry những lỗi thực sự tạm thời.
- `operationId` và fingerprint **phải ổn định giữa các lần retry của cùng request**. Không tạo ID mới trong method mỗi lần bị timeout.
- Mỗi cart có thể có nhiều receipt keys; TTL và quota phải phản ánh cửa sổ retry đã công bố.
- Script không tự xử lý authorization: `tenantId`/`cartId` phải được đối chiếu quyền truy cập với dữ liệu ở nơi có thẩm quyền.

### 10.3. Đường lỗi cần tách khỏi kiểu trả về của script

Một kết quả âm là lỗi **nghiệp vụ/cấu trúc dữ liệu** được script chủ động trả; timeout của Lettuce là lỗi **hạ tầng hoặc outcome chưa xác định**. Không gộp chúng thành cùng một thao tác retry:

```text
Lua trả -2             -> quantity vượt mức; không retry mù.
Lua trả -3             -> operationId được dùng lại sai fingerprint.
Lettuce timeout        -> script có thể đã chạy; tra receipt/giữ cùng key.
CROSSSLOT              -> sửa mô hình key; không retry bằng backoff.
MOVED/ASK              -> cluster-aware client route/refresh theo protocol.
Redis failover         -> xác minh durability/receipt theo fault model.
```

Một số lỗi hạ tầng có thể được client tự retry ở mức lệnh. Với lệnh **không idempotent** như `INCR`/`HINCRBY`, không nên bật retry không giới hạn ở tầng ứng dụng rồi kỳ vọng không nhân tác dụng khi response đã mất. Luồng có receipt là một phần của giải pháp, nhưng vẫn phải đánh giá tình huống mất receipt qua failover.

## 11. WATCH/MULTI/EXEC: giữ đúng connection, slot và kết quả

Khi không dùng Lua script, Redis có cơ chế optimistic concurrency qua `WATCH` kết hợp `MULTI/EXEC`. Một client:

1. `WATCH` key cần theo dõi.
2. Đọc dữ liệu, tính điều kiện trong Java.
3. `MULTI` để queue các lệnh ghi.
4. `EXEC` để thực hiện; nếu key được WATCH thay đổi trong khoảng cạnh tranh, giao dịch có thể bị hủy.

Ví dụ một connection thực hiện:

```text
WATCH cart:{c-77}:items
HGET cart:{c-77}:items p-42
# Giả sử nhận 2; Java tính 2 + 1 = 3.
MULTI
HSET cart:{c-77}:items p-42 3
HSET cart:{c-77}:meta updatedAt 2026-11-29T10:01:00Z
EXEC
```

Vì `cart:{c-77}:items` và `cart:{c-77}:meta` cùng slot nên mô hình này có thể phù hợp với Redis Cluster trong phạm vi được hỗ trợ. Nếu một writer khác đổi Hash items trước `EXEC`, kết quả có thể biểu thị giao dịch đã bị hủy, không nên coi đó là thành công.

### 11.1. Vì sao code Java dễ mắc lỗi?

Một anti-pattern:

```java
// Phản mẫu: ba thao tác tách rời không đảm bảo cùng connection.
redis.watch("cart:{c-77}:items");       // pseudo-API
Integer quantity = repository.readQuantity("c-77", "p-42");
transactionService.commitNewQuantity(3);
```

Đoạn trên là **giả mã minh họa lỗi**, không phải API biên dịch của `StringRedisTemplate`. Trong thực tế, connection pool và các abstraction khác nhau có thể cấp những connection khác nhau, khiến `WATCH` không bảo vệ như mong muốn.

Với Spring Data Redis, thường tổ chức các thao tác `WATCH → read → MULTI → write → EXEC` trong **một `SessionCallback`** hoặc cơ chế connection-scoped được hỗ trợ; đọc kỹ hạn chế transaction của Redis Cluster và cách Spring Data liên kết connection. Không thực hiện lời gọi bất đồng bộ không kiểm soát trên cùng connection/transaction.

### 11.2. Khác biệt giữa WATCH và Lua

| Tiêu chí | WATCH/MULTI/EXEC | Lua script/Redis Function |
|---|---|---|
| Nơi đánh giá điều kiện | Phần lớn có thể tính ở Java trước MULTI | Điều kiện chạy trên Redis server |
| Khi có tranh chấp | EXEC có thể bị hủy; Java đọc lại và retry | Script chạy nguyên tử đối với command khác trên server |
| Round trips | Có nhiều bước đọc/queue/EXEC | Thường một request cho cả script |
| Phạm vi Cluster | Cần các key/transaction tương thích slot và connection | Các key được truyền hợp lệ, tương thích slot |
| Retry khi timeout | Vẫn có thể chưa biết EXEC đã chạy hay chưa | Vẫn có thể chưa biết script đã chạy hay chưa |
| Rollback khi runtime error | Không có rollback SQL tổng quát | Không có rollback SQL tổng quát |
| Hợp với | Logic client nhỏ, tranh chấp thấp, cần CAS | Check-and-update ngắn, nhiều thao tác có điều kiện |

Với contention cao, WATCH có thể abort liên tiếp. Cần **giới hạn retry, backoff/jitter** và theo dõi tỷ lệ xung đột. Đừng kết luận Lua luôn nhanh hơn: script dài sẽ chặn khả năng xử lý lệnh khác trên server trong lúc nó chạy.

### 11.3. Không nhầm transaction Redis với giao dịch nhiều kho

`MULTI/EXEC` hoạt động theo semantics Redis. Dù Java service cùng có `@Transactional` với MongoDB, lệnh Redis **không tự tham gia transaction MongoDB**. Nếu business mutation ở MongoDB và Redis chỉ chứa cache, dùng outbox/invalidation hoặc một workflow bền vững thay vì giữ transaction MongoDB đang mở và gọi Redis rồi kỳ vọng rollback hai phía.

## 12. MOVED, ASK và thay đổi quyền sở hữu slot

Hash slot cho biết nhóm key, nhưng **primary đang sở hữu slot** có thể đổi khi:

- Cluster được reshard để thêm/bớt primary.
- Một primary lỗi và replica được bầu thay thế.
- Người vận hành rebalance dữ liệu.
- Có lỗi kết nối hoặc topology cache của client trở nên lỗi thời.

Redis Cluster sử dụng các tín hiệu redirect và trạng thái liên quan để client tìm đúng node.

### 12.1. MOVED: client đang định tuyến theo thông tin cũ

Một kết quả ví dụ:

```text
-MOVED 815 redis-b.internal:6379
```

Ý nghĩa: đối với slot được chỉ ra, node hiện tại cho biết request nên được gửi tới node được nêu. Cluster-aware client như Lettuce thường xử lý redirect và làm mới topology theo cơ chế của nó.

**Không hardcode** rằng slot 815 “mãi mãi thuộc redis-b”. Slot ownership có thể thay đổi tiếp khi resharding/failover.

### 12.2. ASK: slot đang được di chuyển

Trong quá trình migrate slot, Redis có thể trả tín hiệu `ASK` để client chuyển một lệnh sang node đích **tạm thời**, thường kèm protocol `ASKING` ở phía client. Nó khác `MOVED` ở chỗ không đồng nghĩa toàn bộ slot đã chuyển xong và tất cả request sau nên định tuyến cố định đến node đích.

Lettuce cluster-aware cần quản lý điều này; ứng dụng Java nên cấu hình topology refresh và retry policy phù hợp, không tự gửi `ASKING` thủ công trừ khi đang viết tầng protocol rất thấp.

### 12.3. Các lỗi hay gặp

| Lỗi/tín hiệu | Gợi ý nguyên nhân | Phản ứng thích hợp |
|---|---|---|
| `CROSSSLOT` | Nhiều key của cùng operation không cùng slot | Sửa key design/command; không retry mù |
| `MOVED` | Bản đồ slot/client route đã cũ | Cluster-aware routing và refresh topology |
| `ASK` | Slot trong trạng thái chuyển tạm thời | Client xử lý redirect theo protocol |
| `TRYAGAIN` | Một số thao tác chưa thể hoàn thành trong quá trình slot migration | Retry có giới hạn, theo phân loại command/idempotency |
| `CLUSTERDOWN` | Cluster chưa thể phục vụ theo trạng thái/coverage/quorum hiện tại | Đánh giá health, failover, khả năng phục hồi |
| `READONLY` | Lệnh ghi được gửi đến replica/primary cũ hoặc connection không còn phù hợp | Refresh topology, chọn đúng primary, không đổi semantics lệnh |
| `WRONGTYPE` | Key có kiểu Redis khác dự kiến | Kiểm tra schema/serializer/migration; thường không phải lỗi tạm thời |
| `NOSCRIPT` | Script hash chưa được load trên node | Script executor có thể fallback/load theo cơ chế được hỗ trợ |
| Timeout sau write | Response mất, outcome không chắc | Dùng operation ID/receipt, không gửi thao tác không idempotent với ID mới |

Không xem mọi exception của Lettuce/Spring Data Redis là có thể retry. Chẳng hạn, `CROSSSLOT` là **lỗi thiết kế/cấu hình**, còn timeout có thể là **lỗi trạng thái không xác định**. Retry chỉ có ý nghĩa khi điều kiện xử lý lại đã được định nghĩa.

### 12.4. Tại sao kết nối được seed node vẫn có thể thất bại?

Một client có thể kết nối `redis-a.internal` nhưng fail khi xử lý key thuộc primary `redis-c.internal` do:

- Chỉ mở firewall tới seed node, không tới tất cả node cần route.
- Redis cluster công bố IP nội bộ mà Java app không truy cập được.
- TLS/hostname certificate mismatch trên node redirect.
- DNS cache/topology refresh chậm sau failover.
- Credential/ACL không đồng nhất hoặc key permission không đủ.

Tất cả có thể bị nhầm là “lệnh Redis chậm”. Kiểm tra **endpoint được quảng bá, routing thực và khả năng kết nối từ cùng môi trường chạy Java**.

## 13. Khả dụng, replication và tính bền vững khác atomicity

Một multi-key script chạy trên một slot có thể nguyên tử đối với các command khác trong quá trình thực thi tại primary. Nhưng đó **không phải cam kết dữ liệu sẽ tồn tại sau mọi sự cố**.

Redis replication trong Redis Cluster thông thường có thể **bất đồng bộ**. Nếu primary ACK một write nhưng replica chưa nhận được trước khi primary mất, một failover có thể không giữ đủ những thay đổi cuối. Redis còn có chính sách persistence như RDB/AOF và các tùy chọn vận hành khác; bảo đảm thực tế phụ thuộc cấu hình và fault model.

### 13.1. Timeline thất lạc receipt sau failover

```text
T1  Java gọi script AddItem(requestId=R42).
T2  Primary cập nhật quantity và ghi receipt R42, trả ACK.
T3  Replication chưa mang write đó đến replica.
T4  Primary hỏng, replica cũ được đưa lên primary mới.
T5  Client gửi lại R42.
T6  Receipt R42 có thể không tồn tại trên primary mới.
```

Trong một kịch bản như vậy, script không thể dựa trên receipt đã mất để chứng minh “R42 từng được áp dụng”. Có thể quantity cũng chưa được nhân bản; hoặc các side effect ngoài Redis đã xảy ra dù trạng thái Redis bị mất. Vì vậy:

- Với giỏ hàng cache có thể tái dựng, hệ thống có thể chấp nhận một số mất dữ liệu theo hợp đồng.
- Với trừ tồn kho, thanh toán, cấp phát quota quan trọng, cần một **nguồn có thẩm quyền** và cơ chế xác nhận/khôi phục phù hợp.
- Có thể xem xét chính sách replica acknowledgement như `WAIT`, nhưng nó **không biến Redis thành transaction bền vững xuyên mọi dạng failover**, và không thay backup/durability policy.

### 13.2. Đọc từ replica và stale data

Một client có thể được cấu hình đọc từ replica để giảm tải trong những mô hình hỗ trợ. Khi đó `GET`/`HGET` có thể thấy phiên bản cũ so với primary. Nếu một thuật toán làm:

```text
GET quota từ replica -> thấy 1
Gửi lệnh đặt hàng theo giá trị này
```

thì snapshot cũ có thể dẫn đến quyết định sai nếu ứng dụng không kiểm tra điều kiện **ở nguồn cập nhật có thẩm quyền**. Co-location theo hash tag không tự làm replica đồng bộ ngay lập tức.

### 13.3. Cluster không phải chỉ có một database logic vô hạn

Redis Cluster phân phối key theo slots, mỗi node có bộ nhớ/CPU/network giới hạn. Một key rất lớn vẫn nằm trên một slot; Redis Cluster không cắt các Hash field hoặc Sorted Set members của **một key** ra nhiều node. Cũng không nên dựa vào nhiều logical database số 1, 2, 3 như một giải pháp phân vùng; Redis Cluster thông thường vận hành với **database 0**, và `SELECT` sang database khác không phải cơ chế shard.

Lựa chọn partitioning phải được thể hiện trong **tên key và ranh giới dữ liệu**, không chỉ cấu hình connection pool.

## 14. Chọn hash tag theo bất biến, không theo sự tiện tay

Câu hỏi quan trọng không phải “làm sao để mọi key cùng slot”, mà là **“những key nào thực sự phải nằm cùng một thao tác server-side?”**.

### 14.1. Giỏ hàng: gom theo một cart

Giả sử mỗi cart có items, metadata và receipt:

```text
cart:{tenant-7|c-77}:items
cart:{tenant-7|c-77}:meta
cart:{tenant-7|c-77}:op:R42

cart:{tenant-7|c-78}:items
cart:{tenant-7|c-78}:meta
cart:{tenant-7|c-78}:op:R43
```

Đây là **ví dụ minh họa tên tag**, còn formatter chính thức ở mục 9 dùng length-prefix. Các key trong một cart cùng slot; hai cart khác nhau **không cần** cùng slot. Phù hợp nếu bất biến chỉ bao trùm các trường của một cart.

### 14.2. User profile và session: tách theo TTL

```text
user:{u-42}:profile      -> Hash, TTL dài
user:{u-42}:presence     -> String, TTL ngắn
user:{u-42}:session:s-1  -> String, TTL riêng
```

Ở đây co-location có thể hữu ích khi một thao tác cần chỉnh đồng thời nhiều key của cùng user. Nhưng **TTL vẫn độc lập**: hash tag chỉ chọn slot, không làm ba key tự hết hạn cùng lúc. Nếu các session rất nhiều và người dùng nóng, đặt tất cả key cùng slot còn tạo áp lực tải; có thể tách slot khi không cần multi-key atomicity.

### 14.3. Rate limiting theo user và toàn hệ thống

Ví dụ một API muốn đồng thời kiểm soát:

```text
rate:user:u-42:minute-123
rate:global:minute-123
```

Hai bộ đếm thuộc **hai ranh giới khác nhau**. Nếu muốn kiểm tra và tăng cả hai bằng một Lua script, chúng phải thỏa hạn chế slot; nhưng cố gắn mọi user vào tag `{global}` để làm điều đó có thể dồn toàn bộ lưu lượng API vào **một slot**.

Lựa chọn kiến trúc:

1. Nếu limit theo user là bất biến quan trọng nhất, dùng **một key/Hash per user** và giới hạn global theo cơ chế riêng, nêu rõ rằng hai quyết định không atomic với nhau.
2. Nếu global limit phải tuyệt đối chính xác, cân nhắc **điểm cấp phát có thẩm quyền** hoặc cơ chế quota/token allocation thích hợp; chấp nhận điểm tranh chấp hoặc thiết kế phân phối quota có giải thích độ chính xác.
3. Nếu chấp nhận mức sai lệch nhỏ hoặc eventual consistency theo yêu cầu thực tế, có thể dùng bộ đếm phân tán/aggregation nhưng phải định nghĩa sai lệch tối đa và đo nó.

**Không chuyển toàn Redis Cluster thành một hot slot chỉ để tránh `CROSSSLOT`.** Đây có thể là dấu hiệu yêu cầu nghiệp vụ cần một cơ chế điều phối khác, không phải một mẹo đổi tên key.

### 14.4. Tính giao của hai Set thuộc hai người

Giả sử:

```text
friends:{u-42} -> Set IDs của bạn bè u-42
friends:{u-99} -> Set IDs của bạn bè u-99
```

Muốn tính bạn chung bằng lệnh `SINTER key1 key2` tại Redis server, các key thường phải cùng slot. Nhưng nếu tất cả Set theo user được tag bằng một tag chung, tải và dữ liệu sẽ dồn trên cùng slot. Có những hướng khác:

- Nếu tập nhỏ và ít query, lấy từng Set qua single-key reads rồi tính giao ở Java, nhưng **không có snapshot nguyên tử xuyên hai slot**.
- Nếu query giao/quan hệ là tính năng cốt lõi, xem xét mô hình hóa ở **Neo4j** hoặc datastore/query engine phù hợp hơn.
- Nếu cần cache kết quả, tạo key dẫn xuất theo cặp người dùng với TTL và cơ chế invalidate theo event.

Trong module NoSQL đa kho, Redis không nhất thiết phải gánh mọi loại truy vấn graph hay document chỉ vì đã có dữ liệu trong cache.

### 14.5. Chọn ranh giới qua bảng quyết định

| Kịch bản | Key cùng slot cần thiết? | Lựa chọn |
|---|---|---|
| Đọc ba trường trong một Hash | Không phải multi-key | Dùng `HMGET` trên một Hash |
| Cập nhật cart items và meta trong một script | Có | Tag theo cart, dùng Lua/transaction phù hợp |
| Lấy 100 product cache độc lập | Không cần nguyên tử xuyên product | Nhiều GET, pipeline/scatter-gather client khi hỗ trợ |
| Xóa đồng bộ hai key cùng user | Có nếu thao tác xóa phải atomic | Cùng tag theo user, kiểm tra server semantics |
| Xóa toàn cache của 10.000 product | Không nên ép một transaction khổng lồ | Chia batch/invalidate theo event, chấp nhận tiến độ |
| Đồng bộ Redis và MongoDB order | Cùng slot không giúp gì | Source of truth + outbox/idempotency |
| Global + per-user quota phải cùng quyết định | Không dễ phân bố | Thiết kế mô hình quota riêng, đánh đổi tính chính xác |
| Kết nối graph nhiều người | Thường không hợp một script Redis multi-key | Chọn graph/read model phù hợp |

## 15. Hot slot, big key và cân bằng tải

Redis Cluster tăng khả năng mở rộng bằng **chia key theo slot**. Nhưng một slot thuộc một primary tại một thời điểm, nên việc nhóm quá nhiều key vào cùng slot có thể làm lệch tải, ngay cả khi dữ liệu tổng thể vẫn chia trên nhiều node.

### 15.1. Big key và hot key không phải cùng một vấn đề

- **Big key:** Hash có hàng triệu field, một Sorted Set có rất nhiều member hoặc một String JSON hàng chục MB. Rủi ro gồm thao tác đọc toàn bộ, memory pressure, giải phóng bộ nhớ, replication/failover và latency.
- **Hot key:** một key nhỏ nhưng bị truy cập cực nhiều (ví dụ global counter), tạo bottleneck CPU/command processing trên một primary.
- **Hot slot:** nhiều key khác nhau bị cố tình gắn cùng hash tag, tổng lưu lượng của cả nhóm dồn vào một slot.

Ví dụ:

```text
tenant:{t-7}:user:u-1
tenant:{t-7}:user:u-2
...
tenant:{t-7}:user:u-999999
```

Nếu tất cả key đều có hash tag `{t-7}`, chúng sẽ nằm cùng slot dù cluster có nhiều primary. Đây là một thiết kế có thể **vô hiệu hóa phần lớn lợi ích sharding** cho tenant đó.

### 15.2. Bucketing để phân phối dữ liệu

Với event counters không yêu cầu cập nhật nguyên tử toàn cục tại từng request:

```text
metrics:event:purchase:bucket:0
metrics:event:purchase:bucket:1
metrics:event:purchase:bucket:2
...
metrics:event:purchase:bucket:15
```

Ứng dụng chọn bucket theo một hàm phân bố ổn định hoặc worker ID; lúc đọc, tổng hợp 16 giá trị. Nhưng:

- Tổng từ nhiều slot không phải snapshot đồng nhất.
- Thao tác `INCR` bị retry có thể tăng lặp; cần dedup nếu nghiệp vụ không cho phép.
- Khi thay đổi số bucket, có thể phải xử lý dữ liệu ở cả sơ đồ bucket cũ/mới.
- Không đặt hash tag chung `{purchase}` cho tất cả bucket nếu mục đích là phân tải xuyên node.

Với **tồn kho** hoặc **số dư** không cho cấp phát vượt lượng thực, không được tự chuyển sang counter sharding rồi coi việc đọc tổng gần đúng là đủ.

### 15.3. Một key cực lớn không được sharding nội bộ

```text
HSET tenant:t-7:users u-1 "..."
HSET tenant:t-7:users u-2 "..."
...
```

Một Hash key có thể chứa rất nhiều field, nhưng Redis Cluster **không chia các Hash field sang các primary khác nhau**. Nếu muốn phân tán, phải tạo những key khác nhau như `user:{u-1}:profile` và `user:{u-2}:profile`, hoặc bucket có giới hạn.

Đánh đổi: đọc “tất cả user của tenant” bây giờ cần index/scan/read model, không còn một `HGETALL`. Nếu query này thường xuyên và cần lọc/sort phức tạp, có thể cần một hệ lưu trữ khác làm nguồn truy vấn.

### 15.4. Đo bằng dữ liệu thật

Những metrics hữu ích:

- Phân bố **slot ownership** và lượng dữ liệu mỗi primary.
- Commands/s, CPU, network bytes và memory từng node.
- p50/p95/p99 của `GET`, `HGETALL`, `EVAL`, `MULTI/EXEC` và các request theo domain.
- Command timeouts, redirects, số lần topology refresh, `TRYAGAIN`/`CROSSSLOT` errors.
- Tỷ lệ replication lag, failover và cache miss khi cluster đổi primary.
- Kích thước Hash/Sorted Set, số member/field, thời gian scan/rebuild.

Nếu một tenant có lượng giao dịch lớn gấp hàng trăm lần tenant khác, phân bố số lượng key đều theo tenant **không có nghĩa** phân bố throughput đều. Cần đo **tải theo slot và theo entity**, không chỉ đếm key.

## 16. Chuyển từ Redis đơn lẻ sang Cluster: migration có kiểm soát

Một dự án ban đầu chạy standalone có thể có tên:

```text
cart:c-77:items
cart:c-77:meta
cart:c-77:op:R42
```

Khi lên Cluster và cần thao tác ba key cùng script, có thể chuyển sang:

```text
cart:{t8:tenant-7|c4:c-77}:items
cart:{t8:tenant-7|c4:c-77}:meta
cart:{t8:tenant-7|c4:c-77}:op:R42
```

Thay tên key là **thay đổi schema dữ liệu**, không phải một thay đổi connection URI đơn thuần. Nếu ứng dụng vừa chạy version cũ vừa version mới, phải xác định dữ liệu nào có thẩm quyền.

### 16.1. Với Redis chỉ làm cache

Quy trình đơn giản thường là:

1. Tạo formatter key mới ở Java, có version/prefix rõ.
2. Cho version mới đọc key mới; khi miss, tải lại từ MongoDB hoặc nguồn chuẩn.
3. Chuyển writer/invalidation sang key mới.
4. Để key cũ tự hết hạn hoặc dọn bằng job có giới hạn.
5. Theo dõi cache hit, lỗi serializer và độ trễ tái dựng.

Cache rỗng có thể chấp nhận được nếu đã có **nguồn dữ liệu bền vững**, nhưng phải dự kiến cache stampede khi nhiều request cùng refill một sản phẩm. Không giả định cache warm-up tức thời.

### 16.2. Với Redis là nguồn có thẩm quyền

Phải thận trọng hơn:

1. **Inventory:** liệt kê schema key, type, TTL, owner, số key và dữ liệu phải bảo toàn.
2. **Chuẩn bị reader:** version mới biết dữ liệu v1/v2 và cách so sánh version.
3. **Định nghĩa cutover:** ai là writer có thẩm quyền, có cho dual-write không, và khi nào ngừng ghi v1?
4. **Copy/backfill có checkpoint:** các key ở slot khác nhau không thể được “chuyển nguyên tử tùy ý” chỉ bằng script.
5. **Ngăn ghi ngược:** kiểm tra revision hoặc sequence khi sự kiện migrate đến muộn.
6. **Giữ TTL semantics:** không biến một OTP/session 30 giây thành key không TTL trong quá trình copy.
7. **Kiểm thử rollback và restore:** nếu migration lỗi giữa chừng, tránh phát sinh hai bản chuẩn cạnh tranh.

Ví dụ dual-write nguy hiểm:

```text
Writer A: ghi v2 quantity = 4.
Writer B: vẫn ghi v1 quantity = 3.
Backfill: đọc v1=3 rồi ghi đè v2=4 thành 3.
```

Nếu mỗi bên không có revision/ordering phù hợp, người dùng mất cập nhật. Có thể dùng một protocol nguồn có thẩm quyền, token/version gate hoặc tạm dừng writer trong đoạn cutover, tùy yêu cầu availability.

### 16.3. RENAME không phải công cụ migrate giữa slot tùy ý

Một lệnh như:

```text
RENAME cart:c-77:items cart:{t8:tenant-7|c4:c-77}:items
```

không được coi là thao tác di chuyển an toàn giữa các shard Redis Cluster nếu source và destination khác slot. Muốn di chuyển dữ liệu lớn, dùng công cụ/phương pháp migration được hỗ trợ và biết rõ thời điểm freeze/write, TTL, key type, slot routing, rollback. Không thực hiện bulk copy bằng cách `GET` mọi key vì key có thể là Hash/Set/Sorted Set/Stream với cấu trúc khác.

### 16.4. SCAN không cung cấp snapshot của toàn Cluster

`SCAN` duyệt dần keyspace của một server/connection theo cursor; các công cụ client Cluster-aware có thể cung cấp abstraction lặp trên nhiều node, nhưng **phải kiểm tra phạm vi thực tế**. Một lượt scan có thể trả phần tử lặp, hoặc không phản ánh trạng thái nhất quán khi key được tạo/xóa trong lúc quét.

Vì vậy migration cần:

- Idempotent copy và checkpoint.
- Nguồn ghi/sequence được kiểm soát.
- Giới hạn batch và tài nguyên.
- Kiểm tra hash/đếm record ở mức nghiệp vụ, không chỉ so count giữa hai scan.
- Bản backup/khả năng phục hồi thích hợp khi Redis giữ dữ liệu không thể tái dựng.

Không dùng `KEYS *` trên hệ production lớn để làm “migration nhanh”; lệnh có thể gây tác động vận hành nghiêm trọng và còn khó bao quát toàn bộ node của Cluster.

## 17. Runbook chẩn đoán lỗi multi-key trên Cluster

Giả sử Java log ghi:

```text
Redis command failed: CROSSSLOT Keys in request don't hash to the same slot
Operation: add-cart-item
Keys: cart:{c-77}:items, cart:{c-78}:meta
```

Hai key trên có **hash tag khác nhau**. Khác biệt không nằm ở Redis latency; bản chất là service đã lấy metadata của cart khác, hoặc formatter đã ghép sai ID.

### 17.1. Trình tự kiểm tra

**Bước 1 — Xác định đúng lệnh và các Redis key.** Với `EVAL`/`EVALSHA`, phân biệt `KEYS` (tên key thật) với `ARGV` (tham số dữ liệu). Với Hash, field không tính thành Redis key riêng.

**Bước 2 — Kiểm tra slot thực tế.**

```text
CLUSTER KEYSLOT cart:{c-77}:items
CLUSTER KEYSLOT cart:{c-78}:meta
```

Đừng chỉ so sánh tiền tố key hoặc hostname của node.

**Bước 3 — Kiểm tra kiểu của key.**

```text
TYPE cart:{c-77}:items
TYPE cart:{c-77}:meta
TTL cart:{c-77}:items
```

Nếu script mong Hash nhưng key là String, lỗi `WRONGTYPE` không được giải bằng hash tag.

**Bước 4 — Kiểm tra deployment và client.** Redis là Cluster thật hay Sentinel/standalone? Spring Boot đã bật cluster nodes? Lettuce đã học topology chưa? Các endpoint redirect có truy cập được qua firewall/TLS/DNS không?

**Bước 5 — Kiểm tra cần multi-key atomicity hay không.** Nếu chỉ là đọc nhiều cache độc lập, có thể tách thành nhiều single-key requests. Nếu cần bất biến chung, thiết kế lại ranh giới tag/key hoặc chuyển thao tác đến nguồn dữ liệu phù hợp.

**Bước 6 — Kiểm tra retry/side effect.** Nếu lệnh đã thực hiện một phần dưới một API scatter/gather hoặc timeout sau mutation, không retry toàn bộ như thao tác mới mà không có operation ID.

### 17.2. Công cụ quan sát có ích

Tùy quyền và phiên bản Redis:

```text
CLUSTER INFO
CLUSTER SHARDS
CLUSTER KEYSLOT cart:{c-77}:items
TYPE cart:{c-77}:items
HLEN cart:{c-77}:items
MEMORY USAGE cart:{c-77}:items
INFO stats
INFO memory
SLOWLOG GET 20
```

Trong Cluster, các lệnh liên quan tình trạng node có thể chỉ cho biết **node hiện tại**, nên kết quả điều tra toàn cluster phải được tổng hợp từ node/cluster management phù hợp. `SLOWLOG` không đo toàn bộ latency network/client. Không gọi command quản trị nặng hoặc lấy payload nhạy cảm tùy tiện trên production.

### 17.3. Đừng làm lộ thông tin trong log

Tên key có thể chứa user ID, email, session ID hoặc token. Chỉ log phần cần thiết như:

- Operation name và error category.
- Hash slot numbers (khi có thể lấy an toàn), loại command và số key.
- Correlation ID hoặc ID đã băm/phân loại theo chính sách.
- Redis logical node/cluster alias, không phải credential.

Không log full Redis URI/password, raw session token, OTP hay toàn bộ nội dung Lua ARGV để debug lỗi `CROSSSLOT`.

## 18. Kiểm thử Java/Redis Cluster: correctness trước hiệu năng

Unit test của hàm tính slot là hữu ích nhưng **không thể thay thế integration test trên Redis Cluster có nhiều primary**. Một Redis standalone hoặc single-node test server có thể chấp nhận một số multi-key command mà Redis Cluster từ chối, khiến lỗi chỉ xuất hiện sau triển khai.

### 18.1. Ma trận kiểm thử bắt buộc

| Kịch bản | Mục tiêu kiểm chứng |
|---|---|
| Hai key khác prefix nhưng cùng hash tag | `CLUSTER KEYSLOT` cho cùng slot; script multi-key thực hiện được |
| Hai key giống prefix nhưng khác tag | Không giả định cùng slot; khi slot khác, script multi-key bị từ chối |
| Một Hash key có nhiều field | `HMGET`/`HSET` hoạt động như một key, không là multi-key |
| Một key là String nhưng script dùng `HGET` | Phát hiện `WRONGTYPE`, không gắn nhãn `CROSSSLOT` |
| Cùng operationId và cùng fingerprint gửi 100 lần | Quantity chỉ tăng **một lần** trong cửa sổ receipt còn hiệu lực |
| Cùng operationId với fingerprint khác | Kết quả mismatch, không thực hiện mutation mới |
| Hai operationId khác nhau với cùng cart | Hai ý định có thể thực thi theo điều kiện số lượng |
| Hai request cạnh tranh vượt max quantity | Không vượt giới hạn đã định |
| Redis client timeout sau script thành công | Retry giữ cùng key/fingerprint; không tăng thêm nếu receipt còn tồn tại |
| Receipt hết TTL | Hợp đồng xác định có cho phép dùng key cũ như mới hay cần dấu bền vững |
| Reshard slot trong lúc đọc/ghi | Client xử lý redirect/refresh; không ghi nhầm cart |
| Primary failover sau ACK | Kiểm tra nguy cơ mất mutation/receipt theo durability policy |
| Nhiều Redis nodes không truy cập được từ app | Phân loại lỗi DNS/TLS/server selection, không coi là key missing |
| Một tenant có lượng tải lớn | Không dồn mọi cart vào một slot; đo hot slot và p99 |
| Migrate key v1 → v2 | Reader và backfill không làm ghi ngược revision |
| Thao tác không cùng slot bị client scatter | Không cho rằng phản hồi tổng hợp là snapshot/transaction |

### 18.2. Integration test tối giản cho Lua receipt

Một integration test có thể chạy trên Redis Cluster test riêng. Giả định resource Lua ở mục 10 đã được đưa vào ứng dụng:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.io.ClassPathResource;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;

@SpringBootTest
class ClusterCartIntegrationTest {
    @Autowired
    StringRedisTemplate redis;

    @Test
    void duplicateOperationDoesNotIncrementTwice() {
        String cartId = "c-" + UUID.randomUUID();
        CartKeySet keys =
            CartKeySet.forOperation("tenant-test", cartId, "R42");

        RedisScript<Long> script = RedisScript.of(
            new ClassPathResource("redis/add-cart-item.lua"),
            Long.class);
        ClusterCartWriter writer = new ClusterCartWriter(redis, script);

        try {
            long first = writer.addItem(
                "tenant-test", cartId, "R42",
                "p-42", 1, 5, "fingerprint-1");
            long retry = writer.addItem(
                "tenant-test", cartId, "R42",
                "p-42", 1, 5, "fingerprint-1");

            assertEquals(1L, first);
            assertEquals(first, retry);
            assertEquals("1",
                redis.opsForHash().get(keys.items(), "p-42"));
        } finally {
            redis.delete(keys.items());
            redis.delete(keys.meta());
            redis.delete(keys.receipt());
        }
    }
}
```

Đây là ví dụ với Spring Boot/JUnit 5; test yêu cầu một **Redis Cluster test instance thật** được cấu hình, và resource Lua đã được đặt đúng đường dẫn ở dự án thực hành. `@SpringBootTest` tự nó **không dựng Cluster**. Không chạy test này trên production vì nó tạo/xóa key.

Trong bài toán thực, ID của operation cần được sinh **một lần** rồi gửi lại qua retries. Test trên không cố tạo lỗi mạng; các bài kiểm thử failover/timeout cần công cụ fault injection hoặc proxy mạng trong môi trường kiểm soát.

### 18.3. Kiểm thử số slot bằng server thật

Đừng chỉ dùng Java helper CRC16 ở mục 9; kiểm tra bằng chính Redis:

```text
CLUSTER KEYSLOT cart:{t11:tenant-test|c4:c-77}:items
CLUSTER KEYSLOT cart:{t11:tenant-test|c4:c-77}:meta
CLUSTER KEYSLOT cart:{t11:tenant-test|c4:c-77}:op:R42
```

Kết quả ba lệnh phải bằng nhau. Nếu không, key formatter, serialization hoặc cách truyền tham số đã khác hợp đồng. Thử thay cartId rồi quan sát slot khác khi có thể; không assert tất cả cart ID khác đều có slot khác vì **hash collisions là hợp lệ**.

### 18.4. Tạo lỗi một cách an toàn

Trong môi trường staging/test:

1. Gây timeout client **sau khi server áp dụng script** bằng fault injection; xác minh receipt đủ để replay.
2. Restart một primary/trigger failover có kiểm soát rồi kiểm tra dữ liệu nào sống sót, theo durability đã đặt.
3. Thực hiện reshard một tập slot thử nghiệm, quan sát Lettuce phản ứng với `MOVED`/`ASK`/refresh.
4. Thử key khác slot cho multi-key script, kiểm tra lỗi có thể phân loại được.
5. Chạy tải cao trên một cart và nhiều cart, đo p99/CPU/độ lệch phân bố slot.

Không thực hiện failover/reshard mang tính phá hoại trên production nếu chưa có runbook, bảo đảm dự phòng và quyền vận hành phù hợp. Test về tính nguyên tử phải kiểm tra **giá trị sau cùng và số lần tác dụng nghiệp vụ được áp dụng**, không chỉ kiểm tra Java có nhận response “OK”.

## 19. Những nhận định sai cần tránh

| Nhận định sai | Vì sao sai? | Hướng sửa |
|---|---|---|
| “Hai key có chung prefix sẽ cùng slot” | CRC16 tính trên key hoặc hash tag, không tính theo prefix logic | Dùng hash tag phù hợp, kiểm tra `CLUSTER KEYSLOT` |
| “Hai key ở cùng primary node thì lệnh multi-key chắc chạy” | Ràng buộc của lệnh dựa trên slot, không chỉ node hiện tại | Co-location cùng slot hoặc tách thao tác |
| “Cùng hash tag nghĩa là đã transaction” | Hash tag chỉ điều khiển vị trí key | Sử dụng command nguyên tử, Lua hoặc MULTI/EXEC phù hợp |
| “Lua có thể tự dựng tên key trong ARGV rồi truy cập shard khác” | Cluster cần routing/keys được khai báo và slot compatibility | Truyền key qua `KEYS`, kiểm tra slot |
| “MGET trên 10 key đã tạo snapshot nhất quán” | Client có thể scatter/gather các lệnh không đồng thời | Tách semantics read model, versioning hoặc nguồn snapshot |
| “Pipelining đồng nghĩa MULTI/EXEC” | Pipeline tối ưu RTT nhưng không tạo nhóm atomic | Dùng transaction/script nếu bất biến yêu cầu |
| “CROSSSLOT chỉ là transient error” | Nó phản ánh thiết kế key/command không hợp lệ | Sửa formatter hoặc chia thao tác |
| “MOVED là lỗi dữ liệu đã mất” | Thường là redirect đến node giữ slot mới | Cluster-aware client, topology refresh |
| “ASK có nghĩa slot đã di chuyển xong vĩnh viễn” | ASK liên quan giai đoạn migration tạm thời | Để client thực hiện ASKING/protocol đúng |
| “Tất cả key tenant nên dùng tag `{tenant}`” | Dồn dữ liệu/tải một tenant vào một slot | Chọn aggregate nhỏ nhất cần atomic |
| “Một Hash rất lớn sẽ được Redis Cluster tự chia qua nhiều primary” | Sharding theo key, không theo Hash field | Bucket hoặc chia thành nhiều key |
| “WATCH dùng connection nào cũng được” | WATCH là connection-scoped | SessionCallback/connection lifecycle phù hợp |
| “Redis script atomic đồng nghĩa rollback khi Lua lỗi” | Những thay đổi trước runtime error có thể còn tồn tại | Validate trước write, script ngắn, test lỗi |
| “Script có receipt thì không thể mất kết quả sau failover” | Replication/persistence quyết định durability | Cân nhắc nguồn bền vững, RPO và reconciliation |
| “Spring Data Redis đảm bảo Redis luôn đọc giá mới nhất” | Replica lag, cache stale, event delay vẫn xảy ra | Source of truth/version gate/consistency contract |
| “Đổi Redis URI sang Cluster là đủ cho mọi lệnh” | Key naming và multi-key semantics có thể đổi | Audit commands, migration và integration tests |

## 20. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Dự đoán slot và xác định command hợp lệ

Cho các key:

```text
order:100:items
order:100:meta
order:{100}:items
order:{100}:meta
order:{101}:items
```

1. Nhóm nào **chắc chắn** cùng hash slot, nhóm nào chỉ có thể trùng tình cờ?
2. Với Redis Cluster, giải thích vì sao `MGET order:100:items order:100:meta` không được bảo đảm chạy như một multi-key command server-side.
3. Nếu hai key `order:{100}:items` và `order:{100}:meta` nằm ở một slot, điều đó có đồng nghĩa hai lệnh `SET` liên tiếp đã atomic cùng nhau không?
4. Dùng `CLUSTER KEYSLOT` để xác minh kết quả thực nghiệm.
5. Nếu `order:{100}:items` là Hash, vì sao không thể dùng `MGET` để lấy Hash fields như `HMGET`?

### Bài tập 2 — Giỏ hàng ba key và idempotency

Thiết kế `items`, `meta` và `receipt:<operationId>` cho một cart có tenant scope. Yêu cầu:

1. Mọi key của một cart cùng slot nhưng nhiều cart có thể phân bố trên cluster.
2. Script chỉ tăng số lượng khi không vượt 5.
3. Mọi request có operation ID và fingerprint; retry cùng key không tăng hai lần.
4. Khi reuse operation ID với payload khác phải bị từ chối.
5. Receipt có TTL 7 ngày, giỏ có TTL 30 phút; thảo luận hệ quả khi receipt còn nhưng giỏ đã hết hạn.
6. Nêu kịch bản failover khiến receipt/mutation không còn như trước, và ranh giới bảo đảm của giải pháp.

### Bài tập 3 — Redis Cluster với Spring Boot

1. Cấu hình ba seed nodes trong `spring.data.redis.cluster.nodes`.
2. Giải thích vai trò của topology refresh và vì sao DNS/port được quảng bá phải truy cập được từ Java.
3. Viết test factory tạo key với tag theo tenant/cart.
4. Đặt một Lua script vào resources và gọi bằng `RedisScript<Long>`/`StringRedisTemplate`.
5. Xác định cách phân loại `CROSSSLOT`, `MOVED`, `TRYAGAIN`, timeout và `WRONGTYPE`.
6. Chạy thử trên standalone và Redis Cluster nhiều primary; chỉ ra tại sao test standalone chưa đủ.

### Bài tập 4 — Hot slot khi một tenant lớn

Một hệ có 100 tenant. Tenant lớn nhất chiếm 70% traffic. Ban đầu tất cả key của tenant được đặt:

```text
tenant:{t-7}:cart:c-1
tenant:{t-7}:cart:c-2
tenant:{t-7}:cart:c-3
...
```

1. Giải thích vì sao một slot có thể nóng dù toàn cluster còn nhiều tài nguyên.
2. Chuyển hash tag sang theo cart để các cart độc lập có khả năng phân tán.
3. Nếu phải đọc tổng cart của tenant, mô tả chi phí mới ở tầng tổng hợp.
4. So sánh p95/p99, CPU/network từng primary trước/sau khi đổi key.
5. Đề xuất migration tránh dual-write làm mất cập nhật.

### Bài tập 5 — Multi-key Redis hay nguồn dữ liệu khác?

Ứng dụng muốn một lệnh vừa giảm global stock, vừa thêm Order và cập nhật graph quan hệ khách hàng:

1. Điều gì không thể giải quyết bằng việc đặt mọi Redis key vào tag `{global}`?
2. Nếu nguồn tồn kho là MongoDB, đề xuất conditional update/transaction và outbox.
3. Redis nên đóng vai trò cache/quota trong ranh giới nào?
4. Cassandra hoặc Neo4j có thể đóng vai trò read model cho loại truy vấn nào?
5. Thiết kế idempotency khi request timeout sau khi MongoDB đã commit nhưng consumer Redis chưa cập nhật.

### Câu hỏi tự kiểm tra

1. Redis Cluster có bao nhiêu hash slot, được đánh số từ đâu đến đâu?
2. Slot của một key được tính theo bytes của tên key hay theo field của Hash?
3. Quy tắc `{...}` có tác dụng gì và tag rỗng có được dùng không?
4. Hai key cùng node nhưng khác slot có mặc nhiên hợp lệ cho `MSET` không?
5. Vì sao `HMGET` nhiều field không giống `MGET` nhiều key?
6. Client scatter/gather qua nhiều slot có đảm bảo snapshot nguyên tử không?
7. Lua script cần nhận danh sách key qua tham số nào?
8. Vì sao `WATCH` phải giữ connection phù hợp và xử lý abort?
9. `MOVED` khác `ASK` ở điểm nào khi Redis reshard slot?
10. `CROSSSLOT` có nên retry tự động bằng backoff không?
11. Vì sao gắn mọi cart của một tenant vào cùng hash tag có thể tạo hot slot?
12. Một Hash key có được Redis Cluster tự chia field qua nhiều primary không?
13. Vì sao kết quả `EVAL` timeout không chứng minh script chưa chạy?
14. Idempotency receipt trên Redis có thể bị ảnh hưởng thế nào bởi failover/TTL?
15. Tại sao dùng Redis Cluster không tạo transaction tự động xuyên MongoDB, Redis, Cassandra và Neo4j?
16. Những kiểm thử nào bắt buộc phải chạy trên Cluster nhiều primary thay vì chỉ standalone?

**Ghi nhớ:** Redis Cluster phân bố **key** vào **16.384 hash slot** theo CRC16, với hash tag `{...}` cho phép đặt những key liên quan vào **cùng slot**. Cùng prefix không đảm bảo cùng slot; cùng slot không tự tạo transaction. Các lệnh nhiều key, `MULTI/EXEC`, `WATCH` và Lua/Functions có những hạn chế slot cần thiết kế trước, nhất là khi ứng dụng Java dùng Spring Data Redis/Lettuce. Hãy co-locate theo **aggregate nhỏ nhất cần tính nguyên tử**, không gom mọi dữ liệu vào một tag toàn tenant; kiểm tra dữ liệu, TTL, idempotency và rủi ro hot slot. Client cluster-aware xử lý topology/redirect, nhưng không loại bỏ lỗi nghiệp vụ hay mất ACK qua failover. Kiểm thử với Cluster thật và chọn một **nguồn có thẩm quyền** cho những bất biến vượt quá phạm vi một slot hoặc nhiều datastore.
