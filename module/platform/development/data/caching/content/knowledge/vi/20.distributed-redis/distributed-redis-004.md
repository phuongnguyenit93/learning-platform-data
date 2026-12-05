# Hash tag và các thao tác cần khóa cùng slot

> **Chương:** Redis phân tán  
> **Module:** `DATA_CACHING`

## 1. Hai key ở cùng Redis Cluster nhưng không chắc thao tác chung được

Một dịch vụ thương mại điện tử lưu các giá trị cache cho giỏ hàng:

```text
cart:tenantA:cart42:items
cart:tenantA:cart42:total
```

Ứng dụng muốn đọc cả hai key bằng một lệnh `MGET`, hoặc cập nhật chúng cùng nhau bằng Lua script. Khi chạy trên Redis đơn lẻ, thao tác có thể hoạt động. Nhưng sau khi chuyển sang **Redis Cluster**, một số request nhận lỗi:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

Nguyên nhân không phải Redis Cluster “không có lệnh `MGET`”. Redis Cluster phân phối key trên **16.384 hash slots**; các lệnh cần phối hợp nhiều key trên cùng server thường yêu cầu các key tham gia **cùng một hash slot**. Hai key có cùng tiền tố `cart:tenantA:cart42` chưa chắc được băm vào cùng slot.

Giải pháp phổ biến là dùng **hash tag**: một phần định danh nằm trong dấu ngoặc nhọn `{...}`, được Redis Cluster dùng thay cho toàn bộ tên key khi tính hash slot:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total
```

Hai key có **hash tag giống hệt nhau** nên luôn được ánh xạ tới **cùng slot** theo quy tắc hash tag của Redis Cluster. Nhờ vậy, ứng dụng có thể dùng những lệnh đa key yêu cầu cùng slot, theo đúng các điều kiện khác của lệnh.

**Nhưng cùng slot chưa phải là nguyên tử.** Gửi hai lệnh `SET` riêng rẽ — kể cả qua pipeline — vẫn không tự biến chúng thành một giao dịch. Hash tag giải quyết **định vị key (placement)**; `MULTI/EXEC`, Lua hoặc một lệnh đa key có ngữ nghĩa phù hợp giải quyết **tính nguyên tử trong phạm vi server**.

Trong module **DATA_CACHING**, bài học kết nối thiết kế cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và cách triển khai với **Caffeine, Redis, Spring Cache**. Mục tiêu là giảm latency và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích hash slot, hash tag, cách Redis Cluster định tuyến key và nhận biết lỗi `CROSSSLOT`.
2. Thiết kế các cache keys của **cùng một aggregate** nằm cùng slot mà không dồn cả tenant vào một hot slot.
3. Phân biệt lệnh đa key như `MGET/MSET/DEL` với các nhóm `MULTI/EXEC`, `WATCH`, Lua/Redis Functions và pipeline.
4. Giải thích vì sao **cùng slot là điều kiện đặt key**, không phải điều kiện đủ để có atomicity, durability hoặc strong consistency xuyên DB–cache.
5. Đo trade-off giữa co-location, cân bằng tải, dung lượng, cross-slot routing và tail latency.
6. Viết ví dụ Java/Spring Data Redis và kiểm thử Redis Cluster thực tế.
7. Xử lý tình huống reshard, `MOVED/ASK`, replication lag, timeout và retry không idempotent.
8. Lập checklist chọn ranh giới aggregate/slot cho cache trong production.

## 2. Redis Cluster đặt key vào đâu?

Redis Cluster chia không gian key thành **16.384 hash slots**, đánh số `0` đến `16383`. Mỗi slot được một **primary** sở hữu ở một thời điểm bình thường; các replicas theo dõi primary của shard tương ứng để hỗ trợ khôi phục/failover theo cấu hình.

```text
Cache key
   ↓
Trích hash tag hợp lệ (nếu có)
   ↓
Tính hash slot trong khoảng 0..16383
   ↓
Tìm primary hiện sở hữu slot
   ↓
Đọc/ghi trên primary hoặc route đọc khác theo policy
```

Ví dụ sơ đồ:

```mermaid
flowchart TD
    APP[Ứng dụng / cluster-aware client] --> HASH[Trích hash tag, tính hash slot]
    HASH --> A[Primary A: một số slots]
    HASH --> B[Primary B: một số slots]
    HASH --> C[Primary C: một số slots]
    A --> RA[Replica A]
    B --> RB[Replica B]
    C --> RC[Replica C]
```

**Hash slot không phải Redis node.** Số slots là cố định theo Redis Cluster; thêm primary thường **chuyển một số slots** sang primary mới, chứ không đổi `16.384` thành một số khác. Hai key cùng slot cũng không có nghĩa chúng thuộc cùng “ứng dụng” hay “tenant”; chúng chỉ cùng nơi đặt dữ liệu theo slot ownership.

### 2.1. Công thức chọn slot

Với key không có hash tag hợp lệ, cách ánh xạ Redis Cluster thường được diễn giải:

```text
slot = CRC16(fullKeyBytes) mod 16384
```

Với key có hash tag hợp lệ, dùng bytes **bên trong cặp ngoặc nhọn được Redis chọn**:

```text
cart:{tenantA:cart42}:items
      └────────────┘
        hash input = "tenantA:cart42"

slot = CRC16("tenantA:cart42") mod 16384
```

Redis Cluster sử dụng biến thể CRC16 tương thích với đặc tả slot của nó; client nên dùng **hàm định tuyến của thư viện cluster-aware**, không tự viết lại rồi phỏng đoán điểm đến khi Redis reshard.

### 2.2. Xác minh bằng Redis CLI

Trong Redis Cluster test hoặc một môi trường được phép quan sát:

```redis
CLUSTER KEYSLOT cart:{tenantA:cart42}:items
CLUSTER KEYSLOT cart:{tenantA:cart42}:total
CLUSTER KEYSLOT cart:{tenantA:cart99}:items
```

Hai lệnh đầu trả **cùng số slot**. Key thuộc `cart99` có hash tag khác nên không có bảo đảm cùng slot với `cart42` (vẫn có khả năng va chạm slot do chỉ có 16.384 giá trị).

Không cần suy số slot cụ thể từ tên key. Hãy chạy `CLUSTER KEYSLOT` trên môi trường test để xác minh cả cách tạo key lẫn serializer đang dùng.

### 2.3. Tại sao chỉ nhìn tiền tố là chưa đủ?

```text
cart:tenantA:cart42:items
cart:tenantA:cart42:total
```

Nếu không có hash tag, Redis băm **toàn bộ key**. Hai hậu tố khác nhau làm hash input khác nhau; hai key có thể thuộc hai slots khác nhau. Một prefix “giống nhau nhiều ký tự” **không phải cơ chế co-location**.

## 3. Quy tắc hash tag: những dấu ngoặc nhọn dễ gây nhầm

Redis Cluster chỉ dùng một **phần key nằm trong một cặp `{` và `}` hợp lệ**, với nội dung giữa hai dấu không rỗng, để chọn bytes tính slot. Không phải mọi chuỗi có ngoặc nhọn đều tạo hash tag như người viết mong đợi.

### 3.1. Ví dụ hợp lệ

| Key | Phần được dùng để hash | Ghi chú |
| --- | --- | --- |
| `cart:{tenantA:cart42}:items` | `tenantA:cart42` | Tag theo một giỏ hàng |
| `cart:{tenantA:cart42}:total` | `tenantA:cart42` | Cùng slot với items |
| `payment:{tenantA:cart42}:summary` | `tenantA:cart42` | Prefix khác nhưng vẫn cùng slot |
| `product:P42` | Toàn bộ `product:P42` | Không có hash tag |
| `orders:{tenantB:order7}:status` | `tenantB:order7` | Tag theo đơn hàng |

**Chỉ cần tag giống nhau, toàn bộ key có thể khác nhau.** Điều này hữu ích cho những tập key thuộc một aggregate, nhưng cũng là lý do không nên tạo tag quá rộng.

### 3.2. Các trường hợp cần tránh

```text
cart:{}:items
cart:{}:total
```

Tag rỗng **không có tác dụng co-location theo một phần rỗng**; cách hash sẽ dùng toàn bộ key theo quy tắc xử lý hash tag của Redis. Không dùng `{}` như một “hash tag mặc định”.

```text
cart:{tenantA}:cart42:items
cart:{tenantA}:cart99:items
```

Hai key này **cùng slot**, vì tag đều là `tenantA`. Nhưng chúng thuộc **hai giỏ hàng khác nhau**. Nếu tenant có hàng triệu giỏ, việc ép toàn tenant vào một slot có thể làm mất khả năng phân tán tải.

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42:v2}:total
```

Hai tag **không giống nhau**; phiên bản v2 vô tình thêm vào tag khiến hai key không còn bảo đảm cùng slot. Chỉ nên đưa dữ liệu cần tham gia **cùng ranh giới thao tác đa key** vào tag; schema version của payload có thể được giữ ở phần key ngoài tag hoặc trong value nếu policy phù hợp.

### 3.3. Nhiều dấu ngoặc nhọn

Không nên tạo các key kiểu:

```text
x:{tenantA}:y:{cart42}
x:{}:{tenantA:cart42}
x:{tenantA:{cart42}}:total
```

rồi đoán Redis sẽ chọn cặp ngoặc “đúng ý”. Quy tắc parser dùng cặp ngoặc cụ thể và có hành vi riêng khi phần đầu rỗng. **Quy ước an toàn nhất** là **một cặp `{...}` duy nhất** với tag không rỗng, các thành phần đã được chuẩn hóa/escape. Viết unit test kiểm tra key string và integration test `CLUSTER KEYSLOT`.

### 3.4. Hash tag không phải cơ chế bảo mật

Không đặt raw token phiên đăng nhập, thông tin cá nhân, khóa bí mật hoặc user email vào hash tag nếu key có thể xuất hiện trong logs, metrics hoặc debugging. Tag cũng **không phải ACL**; việc có tag `tenantA` không đảm bảo người gọi chỉ truy cập dữ liệu của tenantA. Quyền truy cập vẫn phải được kiểm tra tại ứng dụng, key phải được chuẩn hóa và encode tránh dấu ngoặc/ dấu phân cách từ input phá cấu trúc.

## 4. Các lệnh nào thực sự cần keys cùng slot?

Khác biệt cơ bản:

- **Một lệnh trên một key:** client route tới shard sở hữu slot của key đó, thường không cần phối hợp nhiều slot.
- **Một lệnh trên nhiều key:** một số lệnh Redis yêu cầu những key tham gia ở **cùng hash slot** trên Redis Cluster.
- **Nhiều lệnh trong transaction/script:** muốn thao tác có ranh giới nguyên tử trên Redis Cluster, các key truy cập phải ở phạm vi có thể thực thi trên một shard và đúng quy tắc key của lệnh.

### 4.1. Bảng tham khảo

| Thao tác | Ví dụ | Nhu cầu cùng slot trên Redis Cluster |
| --- | --- | --- |
| `GET` / `SET ... EX` | `GET cart:{tag}:total` | Một key, route theo slot của key |
| `HGETALL` / `HSET` trên **một Redis Hash** | `HGETALL cart:{tag}:state` | Một key hash, không có vấn đề cross-key |
| `MGET` nhiều key | `MGET cart:{tag}:items cart:{tag}:total` | Các keys của lệnh phải cùng slot |
| `MSET` nhiều key | `MSET cart:{tag}:items v1 cart:{tag}:total v2` | Các keys của lệnh phải cùng slot |
| `DEL` / `UNLINK` nhiều key | `DEL cart:{tag}:items cart:{tag}:total` | Các keys trong cùng command cần hợp lệ theo slot |
| `RENAME` | Đổi tên key nguồn sang key đích | Source và destination phải cùng slot trong Cluster |
| `MULTI/EXEC` thao tác nhiều key | `SET items` + `SET total` | Những key liên quan phải cùng slot |
| `WATCH` + `MULTI/EXEC` | Theo dõi và cập nhật nhiều key | Phạm vi transaction/watch phải phù hợp một slot |
| Lua `EVAL` / Redis Functions | Đọc hai key, cập nhật hai key | Các keys mà script truy cập phải khai báo và cùng slot |
| Pipeline hai `SET` độc lập | `SET k1`, `SET k2` | Client cluster-aware có thể route từng lệnh, **không có atomicity chung** |

Các API **client-level bulk** đôi khi chia nhiều `GET` thành các lệnh gửi từng shard và tự ghép kết quả. Đó là **một tính năng của thư viện client**, không có nghĩa server đã thực hiện một `MGET` nguyên tử xuyên slots. Cần xác minh cụ thể trên phiên bản Lettuce/Redisson/Spring Data Redis đang dùng.

### 4.2. Ví dụ `MGET` và `CROSSSLOT`

Các key cùng tag:

```redis
SET cart:{tenantA:cart42}:items "[P42,P99]" EX 120
SET cart:{tenantA:cart42}:total "250000" EX 120
MGET cart:{tenantA:cart42}:items cart:{tenantA:cart42}:total
```

Trong Cluster, lệnh `MGET` dùng hai key cùng tag sẽ **đáp ứng yêu cầu cùng slot**. Hai `SET` trước đó vẫn là **hai lệnh riêng**, không là giao dịch; có khoảng thời gian giữa hai lần SET mà một client khác có thể thấy dữ liệu khác thế hệ.

Nếu đổi key thứ hai thành:

```redis
MGET cart:{tenantA:cart42}:items cart:{tenantA:cart99}:total
```

hai hash tags khác nhau **không bảo đảm cùng slot**, thường nhận `CROSSSLOT` khi chúng map tới slots khác nhau. Một va chạm hash tình cờ không phải thiết kế đáng tin; hãy dùng `CLUSTER KEYSLOT` kiểm tra trước khi chạy các bài thực hành.

## 5. Cùng slot ≠ cùng giá trị phiên bản ≠ nguyên tử

Đây là điểm quan trọng nhất khi thiết kế thao tác đa key.

### 5.1. Cùng slot chỉ nói nơi thực thi

Hai key:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total
```

cùng slot, nhưng nếu application gửi:

```redis
SET cart:{tenantA:cart42}:items "[P42,P99]" EX 120
SET cart:{tenantA:cart42}:total "250000" EX 120
```

chúng là **hai commands**. Một client khác có thể đọc giữa hai lệnh, nhất là khi có concurrency, pipelining, timeout hoặc failover.

### 5.2. Pipelining không biến nhiều lệnh thành transaction

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis primary của slot
    participant B as Client B
    A->>R: SET items phiên bản v8
    B->>R: MGET items,total
    R-->>B: items v8, total v7
    A->>R: SET total phiên bản v8
    Note over R: Hai key cùng slot nhưng B vẫn có thể thấy trạng thái trung gian
```

Pipelining giúp A gửi nhanh hai lệnh, **không ngăn B xen vào**. Nếu nghiệp vụ yêu cầu một snapshot không lệch giữa hai key, cần chọn **một command đa key** có semantics phù hợp, **transaction** hoặc **script** trên cùng shard.

### 5.3. `MSET` là một command, nhưng TTL cần xem riêng

```redis
MSET cart:{tenantA:cart42}:items "[P42,P99]" cart:{tenantA:cart42}:total "250000"
```

Vì cả hai key cùng slot, `MSET` có thể cập nhật chúng theo **semantics của một lệnh trên Redis server**, loại bỏ khoảng xen giữa hai `SET` riêng. Nhưng `MSET` không có option `EX 120` riêng cho từng key như `SET`; nếu sau đó chạy `EXPIRE` riêng, **TTL không còn được cập nhật nguyên tử cùng giá trị**.

Nếu dữ liệu cache cần vừa **đồng bộ hai value vừa đặt TTL** trong một ranh giới quan sát, cân nhắc script/transaction phù hợp hoặc **một Redis Hash** cho aggregate, và kiểm thử semantics hết hạn.

## 6. `MULTI/EXEC`: nhiều lệnh chạy liên tục trong một slot

Để cập nhật hai key cùng slot với TTL:

```redis
MULTI
SET cart:{tenantA:cart42}:items "[P42,P99]" EX 120
SET cart:{tenantA:cart42}:total "250000" EX 120
EXEC
```

Khi `EXEC` chạy thành công trên shard sở hữu slot, Redis thực thi các lệnh của transaction **liên tục**, không cho lệnh khác xen vào giữa các lệnh trong nhóm EXEC trên server đó.

### 6.1. Điều transaction bảo đảm, và không bảo đảm

| Điều | Có được bảo đảm chỉ bởi `MULTI/EXEC`? |
| --- | --- |
| Các lệnh trong EXEC không bị command khác xen vào giữa trên server đó | Có theo semantics Redis transaction |
| Các key trong Cluster có thể nằm nhiều slots | **Không** |
| Tất cả lệnh được rollback nếu một lệnh runtime lỗi | **Không** |
| Redis transaction tự tham gia PostgreSQL transaction | **Không** |
| Một bản ghi ACK trên primary đã được replica bền vững lưu | **Không tự bảo đảm** |
| Có thể kiểm tra lỗi theo từng reply trong EXEC | **Cần làm** |

Redis transaction **không có rollback tổng quát như SQL** cho mọi lỗi khi lệnh thực thi. Nếu một command báo lỗi kiểu dữ liệu (`WRONGTYPE`), các command khác có thể vẫn chạy. Ứng dụng phải kiểm tra kết quả của `EXEC`, không chỉ kiểm tra kết nối không throw exception.

### 6.2. Trong Redis Cluster, tại sao cùng slot quan trọng?

Các lệnh trong một transaction cần chạy theo ngữ nghĩa trên **một shard**. Redis Cluster không tự tổ chức distributed two-phase commit trên nhiều primary khi bạn viết `MULTI ... EXEC`. Nếu hai key thuộc hai slots khác nhau, cần **đổi key design**, dùng ranh giới aggregate nhỏ hơn hoặc tách workflow thành nhiều thao tác có cơ chế nhất quán ở cấp ứng dụng.

Không thêm cùng một tag chung cho toàn hệ thống chỉ để “giải quyết tất cả CROSSSLOT”: lựa chọn đó có thể làm toàn bộ workload dồn vào một hot slot.

### 6.3. `WATCH`: optimistic concurrency trên các key cùng slot

Nếu cần đọc trước rồi update khi giá trị chưa bị thay đổi, có thể dùng `WATCH` với `MULTI/EXEC`.

```text
WATCH cart:{tenantA:cart42}:total
oldTotal = GET cart:{tenantA:cart42}:total
newTotal = compute(oldTotal)
MULTI
SET cart:{tenantA:cart42}:total newTotal EX 120
EXEC
```

Đây là **giả mã client flow**; biểu thức `compute(oldTotal)` chạy ở client, không phải một lệnh gõ thẳng vào Redis CLI. `WATCH` và `EXEC` phải dùng **cùng connection/session**. Nếu key watch bị thay đổi trước EXEC, transaction có thể bị từ chối; client xử lý retry có giới hạn hoặc trả conflict.

Những key mà transaction thao tác trên Redis Cluster phải đáp ứng điều kiện cùng slot; `WATCH` không tạo khóa toàn cục xuyên shard. Nếu logic cần đọc/ghi nhiều key ở các slots khác nhau, phải thiết kế lại scope hoặc coordination.

## 7. Lua/Redis Functions: kiểm tra và sửa nhiều key cùng slot

Một số tình huống cần **đọc giá trị cũ, kiểm tra điều kiện, rồi ghi nhiều key**. Dùng pipeline `GET → SET` rất dễ lost update; dùng `WATCH` có thể phù hợp nhưng cần round trips và retry khi xung đột. Lua script đưa logic nhỏ vào Redis server để thực thi nguyên tử theo ngữ nghĩa script.

### 7.1. Ví dụ giáo dục: giữ invariant trên hai key cùng slot

Giả sử có hai key cache minh họa số lượng còn lại và số lượng đã giữ chỗ:

```text
inventory:{tenantA:P42}:available
inventory:{tenantA:P42}:reserved
```

Cả hai đều có tag `tenantA:P42`. Một request muốn chuyển `quantity` đơn vị từ `available` sang `reserved` nếu còn đủ.

Nếu hai lệnh gửi riêng:

```redis
DECRBY inventory:{tenantA:P42}:available 2
INCRBY inventory:{tenantA:P42}:reserved 2
```

mỗi lệnh riêng lẻ là atomic trên Redis, nhưng **cặp lệnh không tự atomic**; một client khác có thể quan sát tổng khác trong lúc cập nhật, hoặc lỗi sau lệnh đầu.

Script:

```lua
-- KEYS[1] = inventory:{tenantA:P42}:available
-- KEYS[2] = inventory:{tenantA:P42}:reserved
-- ARGV[1] = quantity (positive integer)
-- ARGV[2] = TTL seconds (positive integer)

local qty = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

if not qty or qty < 1 or qty % 1 ~= 0 then
    return redis.error_reply('invalid quantity')
end
if not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply('invalid ttl')
end

local availableRaw = redis.call('GET', KEYS[1])
local reservedRaw = redis.call('GET', KEYS[2]) or '0'
local available = tonumber(availableRaw)
local reserved = tonumber(reservedRaw)

if not available or not reserved then
    return redis.error_reply('inventory not initialized')
end
if available < qty then
    return 0 -- không đủ tồn khả dụng trong bản cache minh họa
end

redis.call('DECRBY', KEYS[1], qty)
redis.call('INCRBY', KEYS[2], qty)
redis.call('EXPIRE', KEYS[1], ttl)
redis.call('EXPIRE', KEYS[2], ttl)
return 1
```

Script này cho thấy **hai keys phải được truyền trong `KEYS[]` và đặt cùng slot** để Redis Cluster có thể định tuyến/thực thi. Nó giữ vùng **đọc–kiểm tra–ghi không bị lệnh Redis khác xen vào**, nhưng chỉ trong một Redis primary và theo giả định schema hợp lệ.

**Cảnh báo quan trọng:** ví dụ chỉ nhằm học thao tác atomic ở **cache Redis**, **không phải thiết kế duyệt đơn hàng hay trừ tồn kho thực**. Source of truth của tồn kho có thể nằm trong DB với transaction, chống bán quá số lượng, idempotency và quy trình phục hồi riêng. Không lấy Redis cache làm nguồn quyết định cuối chỉ vì script là atomic. Nếu script ghi xong bước đầu rồi gặp lỗi runtime sau đó, Redis không thực hiện rollback tổng quát. Trong production phải kiểm tra kiểu dữ liệu, giới hạn số nguyên, kết quả lỗi và mô hình recovery; dùng một aggregate key hoặc DB transaction nếu phù hợp hơn.

### 7.2. Cách gọi `EVAL` và ranh giới keys

Trong client/CLI, cú pháp tổng quát:

```text
EVAL "<lua-script>" 2
  inventory:{tenantA:P42}:available
  inventory:{tenantA:P42}:reserved
  2 120
```

Đây là **minh họa cú pháp chia dòng cho dễ đọc**, không phải command nguyên văn để dán có xuống dòng vào CLI. Tham số `2` sau script là số Redis keys. Hai key đi vào `KEYS[1]`, `KEYS[2]`; `2` và `120` cuối là `ARGV[1]`, `ARGV[2]`.

Redis script/Functions phải tuân thủ quy tắc khai báo keys mà script sử dụng. Không ẩn việc sinh một Redis key mới trong Lua dựa vào dữ liệu ngẫu nhiên rồi hy vọng Cluster vẫn định tuyến đúng.

### 7.3. Atomicity không phải durability hoặc rollback

- Lua trên Redis server thông thường thực thi một script mà không cho lệnh khác xen vào giữa.
- **Không có rollback tự động** cho các Redis writes đã xảy ra nếu script gặp runtime error về sau.
- Script dài làm nghẽn event loop Redis và tăng p99 của **các key khác trên cùng node**, không chỉ cùng hash slot.
- Một script thành công trên primary không tự bảo đảm replica bất đồng bộ đã nhận hoặc ghi bền vững trước failover.
- Nếu source-of-truth DB đã cập nhật trước đó, cache script không làm DB+Redis trở thành một distributed transaction.

Vì vậy chỉ đưa **logic nhỏ, dự đoán được thời gian chạy** vào Lua. Kiểm chứng lỗi, timeouts, integer overflow, schema migration và retry idempotent.

## 8. Lựa chọn ranh giới hash tag: không quá hẹp, không quá rộng

Hash tag cần đại diện cho **tập key phải tham gia một thao tác đa key cùng nhau**, thường là một aggregate nghiệp vụ. Đó là một quyết định **data modeling**, không chỉ là cú pháp chuỗi.

### 8.1. So sánh các mức tag

| Thiết kế tag | Ví dụ | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Mỗi giỏ hàng | `{tenantA:cart42}` | Các key của một cart cùng slot | Cần xác định rõ cart ID không trùng scope |
| Mỗi đơn hàng | `{tenantA:order7}` | Script theo order aggregate | Truy vấn nhiều orders cần fan-out |
| Mỗi sản phẩm trong tenant | `{tenantA:P42}` | Price/metadata/inventory cache theo product | Hot product có thể nóng một slot |
| Toàn tenant | `{tenantA}` | Mọi key tenant cùng slot | **Hot slot** khi tenant lớn, mất phân tán tải |
| Toàn service | `{all-products}` | Mọi key cùng slot, dễ tránh CROSSSLOT | **Phá mục tiêu sharding**, tạo bottleneck |
| Không tag | Toàn key được hash | Phân phối thường đều hơn theo key | Multi-key atomic trên aggregate không được bảo đảm |

**Quy tắc:** đặt cùng slot **những gì bắt buộc phải thao tác chung**, không phải tất cả những gì có thể liên quan trong một câu query.

### 8.2. Hash tag như một “mini partition key”

```mermaid
flowchart TD
    REQ[Thao tác nghiệp vụ] --> Q{Có cần atomic nhiều Redis keys?}
    Q -- Không --> A[Ưu tiên key phân tán độc lập]
    Q -- Có --> B[Xác định aggregate nhỏ nhất]
    B --> C[Tag chung theo aggregate và scope tenant]
    C --> D[Kiểm tra CLUSTER KEYSLOT]
    D --> E[Chọn một lệnh / MULTI / Lua]
    E --> F[Đo slot skew, memory, p99 và lỗi]
```

Nếu có 100.000 giỏ hàng, mỗi giỏ có 3 key thì dùng tag theo **cart ID** vẫn cho phép các giỏ phân tán trên nhiều slots. Dùng tag theo tenant sẽ buộc cả 100.000 giỏ của một tenant vào một slot, bất kể có bao nhiêu Redis primaries.

### 8.3. Không quên scope và chuẩn hóa input

Nếu ứng dụng có hai tenants đều có `cart42`, một tag `{cart42}` khiến hai nhóm key cùng slot. Việc cùng slot không tự gây lẫn dữ liệu nếu full key khác nhau, nhưng **phá cân bằng tải không cần thiết** và dễ dẫn tới sai lầm thiết kế key thiếu tenant.

Nên cân nhắc:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total

cart:{tenantB:cart42}:items
cart:{tenantB:cart42}:total
```

Tenant ID và cart ID phải được xác thực/encode trước khi chèn vào key. Nếu giá trị bên ngoài chứa `{`, `}` hoặc dấu phân cách tùy tiện, hash parser hoặc cấu trúc key có thể không còn đúng dự kiến. Với user IDs nhạy cảm, có thể dùng mã định danh không tiết lộ PII hoặc hash ổn định theo chính sách.

### 8.4. Version đặt ở đâu?

Nếu các key của cùng aggregate vẫn cần chung slot qua một lần nâng schema:

```text
cart:v2:{tenantA:cart42}:items
cart:v2:{tenantA:cart42}:total
```

Version `v2` **ngoài** tag giữ chúng cùng slot. Đưa version vào **một tag nhưng quên key khác** có thể gây `CROSSSLOT`. Tuy nhiên versioned key cũng cần cleanup/retention và giải quyết race giữa con trỏ phiên bản cũ/mới; hash tag không tự xóa bản cũ.

## 9. Lấy dữ liệu đa key: cùng slot không phải luôn là tối ưu

Giả sử màn hình trang chủ cần giá của 50 sản phẩm khác nhau. Có hai chiến lược:

1. Gắn chung `{homepage}` cho 50 sản phẩm để `MGET` một lệnh.
2. Để mỗi product ở slot tự nhiên và dùng cluster-aware client gửi nhiều `GET`/batch theo slot.

Chiến lược 1 giảm sự phức tạp của một `MGET`, nhưng có thể **dồn traffic của trang chủ vào một slot**. Nếu trang chủ rất nóng và Redis được phân thành nhiều primary, lựa chọn này có thể biến một node thành nút thắt.

Chiến lược 2 có fan-out/round trips phức tạp hơn, nhưng phân tải và dung lượng tốt hơn. Với một số client, bulk reads xuyên slots được triển khai bằng **nhiều lệnh trên nhiều node**, không có snapshot nguyên tử toàn cụm.

### 9.1. Khi nào nên co-locate?

Co-location phù hợp khi:

- Các key thực sự thuộc **một aggregate nhỏ**.
- Một thao tác cần read/update **nhiều key với ràng buộc nhất quán**.
- Bộ key có kích thước và traffic đủ nhỏ cho một slot.
- Chi phí thêm khi phân tán nhiều node không đáng so với lợi ích.

Không co-locate chỉ vì một batch UI tiện đọc cùng lúc. Một query có thể lấy dữ liệu từ nhiều aggregates mà **không cần chúng phải cùng slot**.

### 9.2. Một Redis Hash thay cho nhiều keys?

Thay vì:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total
cart:{tenantA:cart42}:currency
```

có thể dùng một Redis Hash:

```redis
HSET cart:{tenantA:cart42}:state items "[P42,P99]" total "250000" currency "VND"
HGETALL cart:{tenantA:cart42}:state
EXPIRE cart:{tenantA:cart42}:state 120
```

Ưu điểm: nhiều fields nằm trong một Redis key, không phải phân phối qua slots, một `HSET` nhiều field có thể cập nhật đồng thời chúng theo semantics lệnh đơn. Nhưng:

- TTL ở mức **key** có thể khác nhu cầu hết hạn độc lập từng field; các tính năng field-level expiration phụ thuộc phiên bản Redis/API, cần kiểm tra trước khi dựa vào.
- Một Hash quá lớn có thể gây hot key/chi phí serialize hoặc mutation.
- `HGETALL` trên Hash lớn gửi nhiều dữ liệu không cần thiết; chọn fields cần bằng `HMGET` nếu phù hợp.
- Gọi `HSET` rồi `EXPIRE` riêng không tự atomic với TTL; dùng script/transaction hoặc thiết kế phù hợp.

**Một aggregate key** đôi khi đơn giản hơn nhiều keys cùng tag, nhưng đánh đổi schema, cập nhật từng field, TTL và memory. Không có một thiết kế duy nhất tốt cho mọi working set.

## 10. Redis Cluster thay đổi topology: cùng slot nhưng node sở hữu có thể đổi

Hash tag giúp các key thuộc **cùng slot**, không cố định slot ở một Redis host mãi mãi. Khi Redis Cluster thêm/bớt primary hoặc reshard, **slot có thể được chuyển sang primary khác**.

```mermaid
sequenceDiagram
    participant C as Cluster-aware client
    participant A as Old primary
    participant B as New primary
    C->>A: MGET keys cùng tag
    A-->>C: MOVED/ASK khi slot đổi chủ hoặc di chuyển
    C->>B: Retry/reroute theo giao thức
    B-->>C: Kết quả hoặc lỗi cần xử lý
```

### 10.1. `MOVED` và `ASK`

- `MOVED` thường yêu cầu client cập nhật route cho slot theo owner mới.
- `ASK` có thể xuất hiện khi slot đang migrate và cần một thao tác chuyển hướng phù hợp.
- Client cluster-aware như Lettuce/Jedis/Redisson (tùy phiên bản/cấu hình) có thể xử lý các tình huống này theo khả năng.
- **Không tự mặc định** một client chỉ biết single-node Redis endpoint sẽ hoạt động đúng khi cluster thay topology.

Lưu ý: trong quá trình reshard, một lệnh có thể gặp lỗi transient hoặc redirect; không được suy “hash tag giống nhau nên migration không ảnh hưởng”.

### 10.2. Transaction/script giữa lúc migrate

Nếu một operation cần giữ tính nguyên tử:

1. Định tuyến tất cả keys tới cùng slot và cùng shard hiện sở hữu.
2. Dùng client hỗ trợ cluster routing, redirect và transaction/script phù hợp.
3. Nếu transaction/script không chạy do chuyển topology, xác định outcome trước khi retry; không mù quáng lặp operation có side effect.
4. Với operation non-idempotent, gắn operation ID hoặc cơ chế reconcile ở đúng phạm vi nhất quán.
5. Sau thay đổi topology, chạy integration test lại những thao tác đa key quan trọng.

Đừng coi retry `INCRBY`, chuyển số lượng hoặc ghi event là an toàn chỉ vì keys cùng slot. **Atomic không đồng nghĩa idempotent**.

## 11. Replication lag và nguồn dữ liệu có thẩm quyền

Redis Cluster thường có replicas cho mỗi primary. Replication thông thường **bất đồng bộ**: primary có thể ACK một write trong khi replica chưa áp dụng xong. Nếu primary lỗi vào đúng thời điểm, promoted replica có thể thiếu một cập nhật gần nhất.

**Hash tag không thay đổi replication semantics.** Hai keys cùng slot:

- Có thể cập nhật nguyên tử trong một script trên primary.
- Không có nghĩa mọi replica lập tức đã có bản mới.
- Không có nghĩa dữ liệu đã được commit chung với PostgreSQL.
- Không có nghĩa Caffeine L1 ở các JVM đã invalidation cùng thời điểm.

### 11.1. Ví dụ race của cache value

```text
T1  Loader đọc P42 v7 từ nguồn/replica chậm
T2  Writer commit P42 v8 vào database chính
T3  Cache invalidation chạy
T4  Loader cũ hoàn thành và ghi v7 vào Redis
T5  Request cache hit v7
```

Các Redis keys được tag cùng slot **không chặn loader cũ**. Nếu giá trị nghiệp vụ cần mới, dùng sourceVersion, generation, compare-and-set/tombstone hoặc đọc nguồn có thẩm quyền theo hợp đồng.

Với tài chính, quyền truy cập, xác nhận đơn hàng hoặc trừ tồn kho, quyết định cuối có thể phải dùng transaction tại nguồn. Cache là **lớp tăng tốc**, không nên biến thành hệ thống record chỉ nhờ atomic Lua trong Redis.

### 11.2. Invalidation nhiều key

Khi DB commit thay đổi ảnh hưởng nhiều cache keys:

```text
product:{tenantA:P42}:view
product:{tenantA:P42}:price
product:{tenantA:P42}:summary
```

Nếu các key cùng slot, ta có thể dùng một lệnh `DEL` nhiều key hoặc một script/transaction với ranh giới atomic phù hợp. Nhưng:

- DB commit và Redis DEL vẫn là **hai hệ thống khác nhau**.
- Event invalidation có thể bị mất nếu publish không gắn với DB transaction (cân nhắc transactional outbox).
- Caffeine L1 không tự xóa theo Redis DEL.
- Replica đang lag có thể phục vụ bản cũ nếu read policy cho phép.
- Loader cũ có thể tái ghi value nếu không có version guard.

Phải đánh giá tính đúng đắn trên **toàn đường dữ liệu**, không chỉ lệnh Redis.

## 12. Thiết kế Java: xây cache key cùng tag nhưng không nhận input tùy tiện

Một key builder minh họa theo **một giỏ hàng trong một tenant**:

```java
import java.util.Objects;

record CartRef(String tenantId, String cartId) {}

final class CartRedisKeys {
    private CartRedisKeys() {}

    private static String safePart(String part) {
        Objects.requireNonNull(part, "key component");
        if (!part.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid key component");
        }
        return part;
    }

    static String tag(CartRef ref) {
        return "{" + safePart(ref.tenantId()) + ":"
                   + safePart(ref.cartId()) + "}";
    }

    static String items(CartRef ref) {
        return "cart:" + tag(ref) + ":items";
    }

    static String total(CartRef ref) {
        return "cart:" + tag(ref) + ":total";
    }
}
```

Đây là thiết kế minh họa với **ID chỉ gồm ASCII an toàn**, không phải bộ quy tắc phù hợp mọi mã định danh Unicode. Nếu dùng UUID, dấu phân cách hoặc ID có ký tự khác, cần một **canonical encoder** nhất quán giữa tất cả service, không tự ý loại bỏ ký tự rồi gây collision.

### 12.1. Kiểm tra string và slot

```java
CartRef ref = new CartRef("tenantA", "cart42");

assertEquals("cart:{tenantA:cart42}:items",
             CartRedisKeys.items(ref));
assertEquals("cart:{tenantA:cart42}:total",
             CartRedisKeys.total(ref));
```

**Unit test string** chỉ kiểm tra key builder. **Integration test với Redis Cluster** cần gọi `CLUSTER KEYSLOT` cho cả hai key và assert bằng nhau, vì code key builder hoặc serializer có thể thay đổi.

### 12.2. Cache key phải chứa scope nghiệp vụ

Nếu một giá trị khác theo tenant, currency, locale, user permission hoặc schema, không được bỏ các yếu tố đó khỏi **toàn bộ cache key** chỉ để tạo cùng hash tag. Có thể đặt phần phân vùng cần co-location trong tag và phần phân biệt value khác ngoài tag:

```text
price:v3:{tenantA:P42}:VND
price:v3:{tenantA:P42}:USD
```

Hai key cùng slot; cache values vẫn riêng theo currency. Tuy nhiên nếu tất cả currency của một hot product tạo quá nhiều traffic, đó vẫn có thể là hot slot. **Tính đúng đắn và khả năng phân tán phải cùng được cân nhắc**.

## 13. Spring Data Redis: đọc nhiều key cùng slot

Một ví dụ dùng `StringRedisTemplate`, khi dữ liệu là chuỗi JSON/định dạng ứng dụng:

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class CartCacheReader {
    private final StringRedisTemplate redis;

    public CartCacheReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<String> readCartParts(CartRef ref) {
        String items = CartRedisKeys.items(ref);
        String total = CartRedisKeys.total(ref);

        // Phải bảo đảm cả hai key cùng hash slot.
        return redis.opsForValue().multiGet(List.of(items, total));
    }
}
```

Ở đây `multiGet` có thể tương ứng một lệnh Redis `MGET` nếu client/backend hỗ trợ và keys cùng slot. Danh sách kết quả được đối chiếu với thứ tự key theo API; các entry chưa có thường trả `null` trong vị trí tương ứng, nhưng phải xác minh serialization và provider/version đang dùng.

**Đừng dùng kết quả `null` để tự suy đối tượng không tồn tại trong database**: có thể là cache miss, TTL, eviction, invalidation, Redis error hoặc lỗi parse payload. Chính sách negative caching phải được xác định riêng.

### 13.1. Tại sao không tạo một API `multiGet` bất kỳ cho mọi IDs?

Nếu `multiGet` nhận các key sản phẩm thuộc **nhiều tags khác nhau**, hành vi trên Redis Cluster phụ thuộc client:

- Redis server sẽ từ chối một lệnh multi-key cross-slot theo ngữ nghĩa lệnh.
- Một số cluster-aware clients có thể tách thao tác thành nhiều GET/MGET theo slot rồi tập hợp kết quả.
- Kết quả tổng hợp từ nhiều nodes **không phải một snapshot atomically consistent**.

Hãy định nghĩa rõ trong tên/hợp đồng API: `readSameCartParts(ref)` cần cùng slot; `readProducts(ids)` có thể fan-out và chịu eventual consistency. Không đổi hợp đồng bằng một optimization ẩn.

### 13.2. `Spring Cache` và prefix

Với `@Cacheable` và `RedisCacheManager`, tên key thực trong Redis có thể gồm **prefix của cacheName**, ví dụ:

```text
cartItems::cart:{tenantA:cart42}:items
cartTotals::cart:{tenantA:cart42}:total
```

Nếu cả hai full keys thật sự chứa **cùng hash tag hợp lệ**, prefix khác nhau ngoài dấu ngoặc nhọn không làm đổi hash input. Nhưng chỉ giả định điều đó sau khi **kiểm tra key serializer và prefix trên Redis thật**.

Spring Cache annotation không tự làm transaction đa key; hai method calls `@Cacheable` độc lập không trở thành một `MGET`/`MULTI`. Nếu cần một operation nhiều key, dùng RedisTemplate/script/adapter phù hợp thay vì mong interceptor tạo atomicity.

### 13.3. Gọi Lua qua Spring Data Redis

Ví dụ rút gọn cách kết nối với script đã trình bày:

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

DefaultRedisScript<Long> script = new DefaultRedisScript<>();
script.setScriptText(luaTextFromTrustedApplicationSource);
script.setResultType(Long.class);

Long result = redisTemplate.execute(
    script,
    List.of(
        "inventory:{tenantA:P42}:available",
        "inventory:{tenantA:P42}:reserved"
    ),
    "2", "120"
);
```

Đây là **phác thảo bên trong service**, chưa phải class Java hoàn chỉnh: `redisTemplate` là `StringRedisTemplate` được inject, `luaTextFromTrustedApplicationSource` là script cố định từ ứng dụng, không được nhận Lua tùy tiện từ người dùng. `result` theo script là `1` nếu áp dụng, `0` nếu không đủ, và exception/timeout là trạng thái phải xử lý riêng.

Thao tác này **không được** triển khai bằng việc gọi một `@Cacheable` đọc available rồi một `@CachePut` ghi reserved và giả định chúng chạy atomically.

### 13.4. Tích hợp Lettuce/cluster client

Lettuce có connection/API dành cho Redis Cluster và các client libraries có khả năng tính slot, route và xử lý redirect. Khi thao tác multi-key:

1. Tạo **full Redis key** qua cùng serializer/key builder.
2. Xác nhận same-slot bằng `CLUSTER KEYSLOT` trong integration test.
3. Xác minh thư viện gửi lệnh/script/transaction tới đúng owner theo phiên bản đang dùng.
4. Thử reshard/redirect và thất bại đường mạng; kiểm tra outcome/retry.
5. Không chia một transaction thành nhiều calls ở hai connections vì connection pool.

Không tự viết hash modulo số node như một “Redis Cluster router”: Cluster phân phối slots và có thể di chuyển owner; node count không phải hash input.

## 14. Caffeine L1 và Redis L2: hash tag không giải quyết invalidation local

Trong một hệ thống hai tầng:

```text
Client
   ↓
Caffeine L1 (mỗi JVM)
   ↓ miss
Redis Cluster L2 (route theo hash slot/tag)
   ↓ miss
Database / nguồn có thẩm quyền
```

Hash tag chỉ có tác dụng khi **Redis Cluster chọn vị trí key**. Một request hit Caffeine L1 không chạy lệnh Redis, nên co-location ở L2 không làm request đó nhanh hơn theo đường trực tiếp.

### 14.1. Hai key cùng slot nhưng các JVM vẫn có thể khác version

Giả sử P42 thay đổi:

```text
JVM A L1: P42 v7
Redis L2: P42 v8
JVM B L1: P42 v8
DB:       P42 v8
```

Lệnh invalidation atomic trên Redis L2 không tự buộc JVM A loại v7. Cần TTL L1, event invalidation, read version check hoặc bypass cho nghiệp vụ đòi strong freshness.

### 14.2. Nếu co-location gây hot slot thì L1 có thể giúp không?

Có thể giảm Redis QPS cho key nóng nếu Caffeine L1 hit rate cao. Nhưng:

- Mỗi JVM dùng thêm heap cho bản sao local.
- Cần invalidation/freshness để không phục vụ giá trị cũ.
- Cold start đồng loạt có thể làm Redis/DB quá tải.
- Mỗi JVM chỉ gộp load trong phạm vi local theo API/provider.

Vì vậy L1 là một **trade-off**, không phải lý do để gắn mọi key vào cùng Redis hash tag.

## 15. Hot slot: chi phí lớn nhất khi dùng hash tag quá rộng

Giả sử Redis Cluster có bốn primaries và traffic 8.000 RPS. Một tenant lớn chiếm 5.000 RPS. Nếu mọi key của tenant được đặt trong tag `{tenantA}`, **toàn bộ 5.000 RPS đó map tới một slot** và cuối cùng một primary sở hữu slot đó.

```text
Traffic tổng = 8.000 RPS
Tenant A = 5.000 RPS
Các tenant còn lại = 3.000 RPS

Tag theo tenant:
  Redis slot của {tenantA} chịu ít nhất 5.000 RPS
  (chưa kể các key khác cùng slot vì hash collision)
```

Đây là ví dụ giả định, không phải benchmark Redis thực. Nhưng nó thể hiện rằng **thêm shards không chia nhỏ một slot nóng**. Khi slot chuyển từ primary A sang B, chỉ di chuyển hotspot sang node khác thay vì phân tán nó.

### 15.1. Đo slot skew bằng gì?

| Chỉ số | Phân tích |
| --- | --- |
| Redis commands/s theo primary | Node nào đang chịu nhiều load? |
| CPU, network, event-loop latency | Có một primary thành bottleneck? |
| Memory/eviction theo node | Có node đầy dù cluster còn RAM? |
| Hot keys / sampled access patterns | Một key hay nhóm key nào gây traffic? |
| Slot ownership | Slot/nhóm keys đó đang nằm trên primary nào? |
| Hash tag distribution | Tag có quá rộng hoặc phần lớn load dồn vào một aggregate? |
| API p95/p99 và origin QPS | Hot slot có làm downstream chậm/timeout? |

Redis có các lệnh/công cụ giám sát và thông tin slot, nhưng không nên quét `KEYS *` trên production để phân tích nóng/lạnh. Dùng telemetry/cache adapter có giới hạn cardinality, sampling và khả năng quan sát của cluster provider.

### 15.2. Tag theo aggregate thay vì tenant

Thay:

```text
cart:{tenantA}:cart42:items
cart:{tenantA}:cart99:items
```

bằng:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart99}:items
```

Các giỏ không còn buộc phải cùng slot; operations trong **từng cart** vẫn đáp ứng co-location. Chú ý **hai tags khác nhau vẫn có thể va chạm slot**; Redis chỉ có 16.384 slots. Mục tiêu là giảm tình trạng **buộc mọi key cùng một slot**, không bảo đảm mỗi cart có slot riêng.

### 15.3. Một hot aggregate thì sao?

Nếu cart42 tự nó quá nóng và các key phải cùng slot để cập nhật nguyên tử, có thể không đủ cách chia tải bằng reshard. Các phương án cần cân nhắc:

- Gộp dữ liệu cart thành một Redis Hash/aggregate nhỏ hơn để giảm round trips.
- Giảm traffic đọc bằng local cache khi freshness cho phép.
- Tách read model có thể stale khỏi write state, không ép mọi truy vấn phân tích vào slot giao dịch.
- Đưa invariant nghiệp vụ sang DB transaction/single writer phù hợp, thay vì ràng buộc mọi thứ trong Redis.
- Dùng rate limit/bulkhead, tối ưu script để không block node.

**Không tách một invariant nguyên tử qua nhiều slots chỉ để tăng throughput** mà không có giao thức nhất quán thay thế.

## 16. Chọn nhiều key hay một aggregate key?

### 16.1. Nhiều key cùng tag

Phù hợp khi:

- Từng phần dữ liệu có TTL hoặc access pattern riêng.
- Có thao tác multi-key thật sự cần same-slot.
- Aggregate đủ nhỏ, load không vượt khả năng shard.
- Bộ nhớ và invalidation per key có ích.

Nhược điểm: nhiều keys/metadata, phải giữ tương thích hash tags qua tất cả code paths, có thể cần transaction/script để đồng bộ.

### 16.2. Một key chứa aggregate

Phù hợp khi:

- Thường đọc/ghi toàn bộ tập trong một request.
- Có thể dùng một lệnh `SET ... EX` hoặc một `HSET` multi-field.
- Cần giảm phức tạp cross-slot và round trip.

Nhược điểm: value lớn, update nhỏ phải deserialize/rewrite (nếu String/JSON), TTL theo key, contention trên một hot key và nguy cơ hot shard.

### 16.3. Versioned pointer model

Một thiết kế khác để tránh khách hàng đọc bản nửa mới/nửa cũ:

```text
aggregate:{tenantA:cart42}:v8:items
aggregate:{tenantA:cart42}:v8:total
aggregate:{tenantA:cart42}:currentVersion
```

Writer tạo các key v8, xác minh chúng sẵn sàng, rồi thay `currentVersion` **sau cùng** bằng thao tác phù hợp. Reader đọc version trước, rồi dữ liệu theo version, có thể kiểm tra lại version nếu cần.

Điều này có thể cải thiện tính nhất quán đọc trong một mô hình cụ thể, nhưng:

- Reader vẫn cần xử lý timeout/thiếu key và version đổi giữa các lần đọc.
- Các key cũ cần TTL/GC; pointer không được trỏ đến dữ liệu đã hết hạn.
- Cần quy tắc atomic publish và version monotonic để tránh writer cũ đổi pointer lùi.
- Cùng tag chỉ giữ keys cùng slot; versioned pointer **không tự tạo atomic DB–Redis transaction**.

Không tự coi mẫu này là công thức mạnh tuyệt đối; cần kiểm thử read path và failure handling.

## 17. Hỏng kết nối, kết quả không rõ và retry

Giả sử client chạy Lua script chuyển số lượng trong Redis, sau đó connection đứt **trước khi client nhận kết quả**. Có ít nhất hai khả năng:

1. Script chưa chạy.
2. Script đã chạy nhưng reply bị mất.

Nếu client retry vô điều kiện, thao tác **chuyển số lượng có thể bị áp dụng hai lần**. Việc cả hai key cùng slot và script nguyên tử không làm operation **idempotent**.

### 17.1. Cách xử lý

- Nếu thao tác là `SET` cùng value/version, retry có thể an toàn về nội dung, nhưng vẫn phải xét TTL và ghi đè bản mới.
- Nếu thao tác là `INCR/DECR` hoặc chuyển tiền/số lượng, cần **operation ID**, deduplication hoặc reconcile với nguồn có thẩm quyền.
- Nếu cần dedup atomic, dấu vết `processed:operationId` và keys bị mutate phải nằm trong **phạm vi một shard/script** hoặc dùng cơ chế ở cấp DB/app.
- Giới hạn thời gian sống của dedup records phù hợp với cửa sổ retry/replay; không xóa dấu vết quá sớm.
- Xử lý lỗi `MOVED/ASK`, command timeout và replica failover theo kết quả **known-success, known-failure, unknown**.

### 17.2. Không đặt một operation ID tùy ý làm hash tag chung

Nếu các key cần mutate theo cart42 nhưng `processed:{operation-123}` lại tag theo operation ID, nó có thể nằm slot khác cart. Thay vào đó có thể thiết kế dấu vết dedup **trong cùng aggregate tag**, ví dụ:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total
cart:{tenantA:cart42}:processed:op123
```

Tuy vậy số lượng dedup keys tăng theo operations; cần TTL, giới hạn memory hoặc mô hình lưu dấu vết bền vững ở DB. Nếu một operation liên quan **hai aggregates khác tags**, không thể ép cả hai vào transaction Redis một shard chỉ bằng việc đặt operation ID; cần workflow phân tán/compensation và nguồn quyết định thích hợp.

## 18. Quan sát hoạt động và kiểm thử Redis Cluster

### 18.1. Ma trận kiểm thử

| Trường hợp | Cách thử trong môi trường test | Kỳ vọng |
| --- | --- | --- |
| Hai key cùng tag | `CLUSTER KEYSLOT` hai key | Cùng slot |
| Hai key cùng prefix, không tag | `CLUSTER KEYSLOT` từng key | Không có bảo đảm cùng slot |
| Tag khác nhau | Tạo nhiều pairs ở slots khác nhau | Lệnh multi-key cross-slot bị từ chối hoặc client tách theo contract |
| Tag rỗng | So `CLUSTER KEYSLOT` của hai full keys chứa `{}` | Không suy tag rỗng tạo co-location |
| `MGET` hai key cùng slot | Đọc items+total | Lệnh hợp lệ; kiểm tra thứ tự/value |
| `MSET` cùng slot | Cập nhật hai keys | Một command có semantics cập nhật đa key |
| Pipeline hai `SET` | Inject client B đọc giữa hai commands | Có thể thấy trạng thái trung gian |
| `MULTI/EXEC` cùng slot | Cập nhật value/TTL | Không bị interleave trong EXEC; kiểm tra reply |
| Runtime error trong transaction | `WRONGTYPE` trên một lệnh | Không giả định rollback mọi write khác |
| Lua script cùng slot | Reserve demo | Không có interleave; kết quả 0/1/lỗi rõ |
| Lua script keys khác slot | Đổi tag của key thứ hai | Bị từ chối theo hạn chế cross-slot |
| Spring RedisTemplate | `multiGet` trên key builder | Full keys được serialize và route đúng |
| Spring RedisCacheManager prefix | Quan sát full Redis key | Tag còn nguyên, không bị serializer làm biến dạng |
| Hot tenant tag | Load test nhiều carts cùng `{tenantA}` | Một slot nóng, p99/node load tăng |
| Hot aggregate tag | Tập trung traffic vào cart42 | Đo giới hạn shard và fallback |
| Reshard | Chuyển slot có key test | Client xử lý `MOVED/ASK`, không mất định tuyến |
| Primary failover | Ngắt primary trong test | Kế hoạch retry/recovery và stale version đúng hợp đồng |
| Redis L2 + Caffeine L1 | DB đổi v7→v8 | L1 không tự được invalidation bởi Redis script |
| TTL và expired key | Key hết hạn giữa các requests | Không coi kết quả thiếu là dữ liệu không tồn tại ở nguồn |
| Unknown outcome | Drop connection sau gửi script | Không retry non-idempotent vô điều kiện |

Không thực hiện `FLUSHALL`, chuyển slot, shutdown primary hoặc fault injection tùy tiện trên production. Dùng namespace/test cluster được phép, có rollback và lưu lượng đại diện.

### 18.2. Một bài tập `CROSSSLOT` dễ tái hiện

Trong Redis Cluster test:

```redis
SET order:{tenantA:order1}:state "OPEN"
SET order:{tenantA:order1}:total "500000"
CLUSTER KEYSLOT order:{tenantA:order1}:state
CLUSTER KEYSLOT order:{tenantA:order1}:total
MGET order:{tenantA:order1}:state order:{tenantA:order1}:total
```

Sau đó đổi một key:

```redis
CLUSTER KEYSLOT order:{tenantA:order2}:total
MGET order:{tenantA:order1}:state order:{tenantA:order2}:total
```

**Đáp án:** cặp `order1` có cùng tag nên cùng slot; cặp `order1` và `order2` không có bảo đảm cùng slot. Chọn hai key thực sự khác slots trên cluster test để chắc chắn tái hiện `CROSSSLOT` thay vì gặp va chạm ngẫu nhiên.

### 18.3. Đo cân bằng trước và sau thay tag

Một thử nghiệm so sánh:

| Phiên bản key | Phân phối tag | Kỳ vọng về phân tải |
| --- | --- | --- |
| A | `cart:{tenantA}:cartId:items` | Toàn tenantA cùng một slot, có nguy cơ nóng |
| B | `cart:{tenantA:cartId}:items` | Các carts có thể phân ra nhiều slots |
| C | Không dùng tag | Phân tán theo toàn key; một cart có nhiều key có thể khác slots |

Chạy workload cùng dữ liệu/traffic, đo throughput, Redis CPU và p95/p99 theo primary, network, memory và lỗi. Không kết luận B tốt hơn mọi mặt: nếu nghiệp vụ cần thao tác atomic toàn tenant, B không đáp ứng; cần thay ranh giới nghiệp vụ hoặc thiết kế coordination thay thế.

## 19. Runbook khi nhận `CROSSSLOT` trên production

**Bước 1 — Ghi rõ lệnh và danh sách key thật.** Không chỉ nhìn logical key trước prefix/serializer; quan sát full keys sau serialization, lưu thông tin an toàn không chứa PII.

**Bước 2 — Xác định thao tác bắt buộc multi-key không.** Nếu chỉ cần nhiều `GET` độc lập, có thể chia theo slots và tổng hợp kết quả; nếu cần transaction, không thể làm tương tự mà giữ atomicity.

**Bước 3 — Kiểm tra hash tags.** Dùng `CLUSTER KEYSLOT` trên các key test tương ứng, tìm tag rỗng, nhầm version, thiếu tenant, khác chữ hoa/thường hoặc dấu phân cách.

**Bước 4 — Quyết định sửa key design hay đổi API.** Chỉ gắn tag chung cho một aggregate có nhu cầu cùng slot; hoặc chuyển dữ liệu thành một Redis Hash/aggregate key khi phù hợp.

**Bước 5 — Kiểm thử consistency.** Thử concurrent clients, transaction runtime errors, loader cũ sau invalidation, retry sau timeout và replica lag; đừng chỉ chạy lại `MGET` thấy không lỗi rồi coi hoàn tất.

**Bước 6 — Kiểm tra tác động phân tải.** Sau khi đổi tag, đo hot slot, per-primary CPU/RPS, memory/eviction và latency p99; không chữa CROSSSLOT bằng một tag toàn service.

**Bước 7 — Rollout theo phiên bản key.** Thay quy tắc key là một dạng schema migration; có thể gây cache miss diện rộng, stale old keys hoặc tăng DB QPS. Dùng canary, dual-read/dual-write chỉ khi có giao thức version rõ và cleanup, hoặc rollout có kiểm soát.

## 20. Sai lầm thường gặp

**Sai lầm 1: “Các key chung prefix sẽ cùng hash slot.”** Không có hash tag, Redis hash toàn bộ key; hậu tố khác có thể map slots khác nhau.

**Sai lầm 2: “Hai keys cùng slot nghĩa cập nhật hai lệnh tự nguyên tử.”** Cùng slot chỉ là placement; hai `SET` riêng vẫn có thể bị interleave.

**Sai lầm 3: “Pipelining nhiều lệnh giống `MULTI/EXEC`.”** Pipeline giảm RTT, không tạo transaction/rollback.

**Sai lầm 4: “`MGET` cross-slot luôn hoạt động vì client biết cluster.”** Server có giới hạn multi-key same-slot; client có thể tự chia lệnh, nhưng không tạo atomic snapshot.

**Sai lầm 5: “Một hash tag toàn tenant là cách dễ nhất và không có giá.”** Nó có thể dồn toàn tenant vào một slot và gây hot primary.

**Sai lầm 6: “Thêm Redis primary sẽ chia một hash slot nóng ra nhiều node.”** Một slot chỉ có một primary owner tại một thời điểm; thêm primary không chia nhỏ load của một slot.

**Sai lầm 7: “Tag khác nhau chắc chắn khác slots.”** Chỉ có 16.384 slots; khác tag có thể hash collision. Không thiết kế dựa trên ngẫu nhiên có/không collision.

**Sai lầm 8: “`{}` là tag hợp lệ chung cho mọi key.”** Empty tag không có tác dụng co-location như tag không rỗng.

**Sai lầm 9: “`MULTI/EXEC` rollback mọi thay đổi khi một command lỗi.”** Redis transaction không rollback tổng quát các writes thành công trước lỗi runtime.

**Sai lầm 10: “Lua script nguyên tử nên retry sau timeout luôn an toàn.”** Atomic không đồng nghĩa idempotent; script có thể đã chạy nhưng reply bị mất.

**Sai lầm 11: “Hash tag giải quyết đọc mới nhất sau failover.”** Replication lag, Redis primary ACK và DB commit vẫn có thể tạo stale.

**Sai lầm 12: “Redis DEL nhiều key cùng slot tự xóa mọi Caffeine L1.”** Caffeine ở các JVM là cache local độc lập, cần version/invalidation riêng.

**Sai lầm 13: “Thêm hash tag cho key đang sống không ảnh hưởng traffic.”** Đổi full key thường tạo miss, nạp lại nguồn và tồn tại bản cũ cần dọn.

**Sai lầm 14: “Tag chỉ là chuỗi, không cần validate input.”** Dấu ngoặc nhọn/định danh không chuẩn hóa có thể đổi hash input và gây va chạm logic/bảo mật.

**Sai lầm 15: “Cùng slot có nghĩa cùng tenant nên quyền tự an toàn.”** Redis slot không phải access-control boundary; authorization do ứng dụng quản lý.

**Sai lầm 16: “Một Redis Hash giải quyết mọi trường hợp tốt hơn multi-key.”** Hash quá lớn, TTL granularity và hot key vẫn có trade-off.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Redis Cluster có bao nhiêu hash slots và vì sao số slots không bằng số nodes?

*Gợi ý:* Có 16.384 slots; nodes sở hữu các nhóm slots và ownership có thể thay đổi khi reshard.

**Câu 2.** Hai key `cart:{tenantA:cart42}:items` và `cart:{tenantA:cart42}:total` có chắc cùng slot không?

*Gợi ý:* Có, vì hash input trong tag giống hệt nhau.

**Câu 3.** Hai key `cart:tenantA:cart42:items` và `cart:tenantA:cart42:total` có chắc cùng slot không?

*Gợi ý:* Không. Không có tag thì hash toàn bộ key.

**Câu 4.** Hai keys cùng slot được cập nhật bằng hai `SET` pipelined. Một client khác có thể đọc giá trị trung gian không?

*Gợi ý:* Có. Same-slot và pipeline không tự làm atomic group.

**Câu 5.** Lệnh `MSET` trên hai key cùng slot có lợi gì, và rủi ro TTL là gì?

*Gợi ý:* Một command đa key có thể cập nhật cùng nhau; không có option EX riêng cho từng key như SET, nên TTL cần thiết kế thêm.

**Câu 6.** Khi nào chọn `MULTI/EXEC` hoặc Lua thay vì pipeline?

*Gợi ý:* Khi cần các lệnh chạy liên tục không interleave, hoặc logic đọc–kiểm tra–ghi nguyên tử theo Redis server.

**Câu 7.** Vì sao tag `{tenantA}` trên mọi cart của tenantA có thể phá khả năng mở rộng ngang?

*Gợi ý:* Mọi key tenant map một slot; một primary phải xử lý traffic của slot đó.

**Câu 8.** Hai tag khác nhau có thể vẫn cùng slot không?

*Gợi ý:* Có, vì hash modulo 16.384 có collision. Chỉ cùng tag mới có bảo đảm co-location theo cú pháp.

**Câu 9.** Redis script chuyển hai counter cùng slot thành công trên primary có nghĩa PostgreSQL cũng commit và replica nhận bản mới chưa?

*Gợi ý:* Không. Atomicity Redis không là distributed DB transaction hoặc synchronous replication.

**Câu 10.** Một client timeout khi gọi Lua script non-idempotent. Có nên retry vô điều kiện?

*Gợi ý:* Không; có thể script đã chạy nhưng reply bị mất, cần dedup/reconcile.

**Câu 11.** Khi thêm version `v2` vào key, đặt bên ngoài hay bên trong tag để hai keys của một aggregate tiếp tục cùng slot?

*Gợi ý:* Giữ cùng tag, ví dụ `cart:v2:{tenantA:cart42}:items` và `...:total`.

**Câu 12.** Cần đọc 50 sản phẩm không thuộc cùng aggregate. Có nên ép mọi key cùng `{homepage}` để chạy một MGET?

*Gợi ý:* Không mặc định. Cân nhắc scatter/gather theo slots và cân bằng tải; chỉ ép cùng tag nếu atomicity thật sự cần.

**Câu 13.** Vì sao Spring `@Cacheable` trên hai methods không đảm bảo chúng được đọc atomically trong Redis Cluster?

*Gợi ý:* Hai method lookups độc lập; cần adapter multi-key/transaction/script cụ thể.

**Câu 14.** Khi Redis Cluster reshard, cùng hash tag còn bảo đảm điều gì? Không bảo đảm điều gì?

*Gợi ý:* Các key vẫn cùng slot; owner node có thể đổi, phát sinh MOVED/ASK/timeout.

**Câu 15.** Vì sao `DEL` các keys cùng slot sau DB commit vẫn không ngăn Caffeine L1 trả v7?

*Gợi ý:* L1 là cache local không tự nhận invalidation từ Redis; cần TTL/event/version policy.

## Ghi nhớ

**Hash tag `{...}` cho phép các Redis keys cùng một aggregate được hash theo cùng một phần tên và vì vậy đặt cùng một hash slot.** Đây là công cụ **co-location** cho những thao tác đa key cần chung slot như `MGET/MSET`, `MULTI/EXEC`, `WATCH` và Lua/Redis Functions theo các giới hạn của Redis Cluster. **Cùng slot không có nghĩa nhiều commands tự nguyên tử**: pipeline vẫn có interleaving; muốn atomicity phải chọn **một lệnh đa key, transaction hoặc script** có semantics phù hợp.

Trong **DATA_CACHING**, hãy thiết kế tag theo **aggregate nhỏ nhất thật sự cần thao tác chung**, thường có tenant/entity ID đã chuẩn hóa; tránh tag toàn tenant/toàn service gây **hot slot** và lãng phí khả năng sharding. Kiểm tra full Redis key sau serializer, `CLUSTER KEYSLOT`, cross-slot errors, `MOVED/ASK`, p95/p99, memory/eviction, loader QPS và retry. Hash tag không tự tạo strong consistency với database, không giải quyết replication lag và không invalidation các Caffeine L1. Thành công là **đúng ngữ nghĩa, đúng key, tải được phân phối hợp lý và phản hồi đúng phiên bản**, không chỉ là không còn lỗi `CROSSSLOT`.
