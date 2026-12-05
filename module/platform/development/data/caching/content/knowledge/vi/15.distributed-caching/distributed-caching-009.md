# Giới hạn thao tác nguyên tử theo nút hoặc phân mảnh

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích chính xác **tính nguyên tử (atomicity)** trong một lệnh Redis, một Lua script hoặc một `MULTI/EXEC`, đồng thời phân biệt tính nguyên tử với **isolation, durability, replication** và tính đúng nghiệp vụ.
- Phân biệt thao tác trên **một Redis instance**, thao tác trên **một hash slot của Redis Cluster** và thao tác **xuyên nhiều shard/nút**.
- Dự đoán khi nào `MGET`, `MSET`, `MULTI/EXEC`, `WATCH` hoặc Lua script bị giới hạn vì các key không cùng slot.
- Thiết kế cache key/hash tag có chủ đích mà không dồn toàn bộ lưu lượng vào một shard nóng.
- Biết cách giữ bất biến **liên quan nhiều thực thể hoặc nguồn dữ liệu** trong database transaction, không giả định Redis cache là nguồn chuẩn giao dịch.
- Áp dụng kiểm tra version/CAS, idempotency, outbox, generation và giới hạn retry khi cần phối hợp cache phân tán.
- Phân tích failover, replica lag, resharding, timeout không rõ kết quả, Caffeine nhiều instance và Spring Cache abstraction.
- Xây dựng bài kiểm thử và metric để phát hiện kết quả thực hiện một phần, ghi lùi phiên bản, cache stampede và quá tải shard.

## 1. Một thao tác có thể nguyên tử tại A nhưng không nguyên tử đối với toàn hệ thống

Trong module **DATA_CACHING**, mục tiêu cache là giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Khi ứng dụng tăng từ một Redis instance lên Redis Cluster có nhiều shard, rất dễ chuyển từ giả định “lệnh Redis chạy một lần là nguyên tử” sang kết luận sai “mọi thao tác cache qua các shard đều là một transaction”.

Hãy xét yêu cầu giảm số lượng hàng có thể bán đồng thời ở hai kho:

```text
Kho A: stock:{warehouse-A}:sku-42 = 10
Kho B: stock:{warehouse-B}:sku-42 = 20

Nghiệp vụ:
  - Giảm kho A đi 3.
  - Giảm kho B đi 2.
  - Chỉ coi là hoàn thành nếu CẢ HAI thao tác cùng thành công.
```

Nếu hai key nằm ở hai hash slot khác nhau, ứng dụng gửi `DECRBY` tới shard A rồi `DECRBY` tới shard B. Lệnh trên từng shard có thể **được thực hiện nguyên tử tại chính shard ấy**, nhưng:

1. Shard A giảm thành công.
2. Shard B mất kết nối hoặc từ chối thao tác.
3. Hệ thống có một phần thay đổi đã áp dụng, một phần chưa.

**Không có nguyên tử xuyên shard** chỉ vì hai lệnh đều là lệnh Redis đơn lẻ. Nếu đây là một bất biến cần giữ tuyệt đối (ví dụ không được oversell), nó phải được kiểm soát ở **nguồn Inventory có thẩm quyền**, không ở hai bản sao cache rời rạc.

```mermaid
flowchart LR
    A[Ứng dụng] --> S1[Shard 1: stock A]
    A --> S2[Shard 2: stock B]
    S1 --> R1[DECRBY thành công]
    S2 --> R2[Timeout / lỗi]
    R1 --> X{Nghiệp vụ có hoàn tất nguyên tử?}
    R2 --> X
    X --> N[Không: trạng thái đã thay đổi một phần]
```

Điểm mấu chốt của bài: **tính nguyên tử chỉ có ý nghĩa khi nêu rõ ranh giới tài nguyên được bảo vệ**. “Nguyên tử trên key”, “nguyên tử trong một Redis server”, “nguyên tử trên một hash slot” và “nguyên tử của một giao dịch nghiệp vụ” là các phát biểu khác nhau.

## 2. Trước tiên, thống nhất bốn tính chất khác nhau

| Khái niệm | Câu hỏi | Ví dụ / giới hạn |
| --- | --- | --- |
| **Atomicity** | Tác dụng phụ được coi là một thao tác không bị xen giữa/áp dụng một phần trong phạm vi nào? | `INCR` một key trên Redis primary thực hiện như một thao tác đơn lẻ |
| **Isolation / ordering** | Những client khác có thể quan sát các thao tác xen kẽ như thế nào? | Lua script chạy không bị các lệnh khác xen vào trên Redis server đang thực thi |
| **Durability** | Thay đổi đã được xác nhận có sống sót qua crash/failover không? | Phụ thuộc persistence/replication và cấu hình hệ thống |
| **Consistency nghiệp vụ** | Bất biến ứng dụng như “không âm kho” hoặc “giá chốt đúng” có được giữ không? | Cần quy tắc tại nguồn chuẩn; cache atomic không tự đủ |

Một lệnh `INCR cache:views:42` có thể nguyên tử trong Redis instance đang giữ key, nhưng **không chứng minh** số lượt xem đã bền qua mọi sự cố, hay người dùng không đọc số cũ từ replica.

Một script Redis có thể chạy nguyên tử theo nghĩa **không cho lệnh Redis khác xen vào khi đang chạy**, nhưng Redis **không tự rollback mọi thay đổi trước đó của script nếu sau này script phát sinh lỗi thực thi**. Đừng suy ra mọi Lua script có semantics rollback như transaction SQL.

### Bảng tóm tắt ranh giới

| Thao tác | Ranh giới hiệu lực thường gặp | Không bảo đảm |
| --- | --- | --- |
| Một lệnh key đơn trên Redis primary | Key trên node đang sở hữu key | Đồng bộ transaction với database SQL |
| Nhiều lệnh trong Lua script một Redis node | Các key có thể truy cập hợp lệ từ node/script, không bị xen lệnh trong lúc chạy | Rollback kiểu SQL hoặc atomicity xuyên shard |
| `MULTI/EXEC` trên một Redis instance | Chuỗi lệnh trong transaction Redis đó | Rollback dữ liệu trước đó khi một lệnh runtime lỗi |
| Nhiều key cùng slot trong Redis Cluster | Một hash slot và node đang sở hữu slot tại thời điểm xử lý | Atomicity đồng thời qua các slot khác |
| Hai lệnh Redis qua hai shard | Hai điểm thực thi độc lập | “Hoặc cả hai hoặc không cái nào” |
| Database `@Transactional` qua một datasource phù hợp | Các tài nguyên DB được transaction manager điều phối | Redis/Caffeine tự commit/rollback cùng |
| Caffeine `compute` một JVM | Entry/map trong process đó | Bảo vệ bản sao của JVM khác |

## 3. Trên một Redis instance: lệnh nguyên tử, script và transaction

Redis thường xử lý command một cách tuần tự trên luồng thực thi lệnh chính. Các command đơn trên cùng instance, ví dụ:

```redis
INCR rate-limit:tenant-9:count
SET cache:product:42 "<serialized-value>" EX 120
SET lock:product:42 "<owner-token>" NX PX 5000
```

Mỗi command có semantics nguyên tử riêng tại Redis server. `SET ... NX PX` có thể **đặt giá trị và thời hạn** như một command, tránh kiểu `SETNX` rồi `EXPIRE` rời nhau làm khóa có thể không có TTL nếu process chết giữa hai bước.

### 3.1. Vì sao hai lệnh liên tiếp chưa đủ?

Giả sử một ứng dụng muốn thực hiện “chỉ tăng counter nếu còn dưới 100”:

```text
current = GET counter
if current < 100:
    INCR counter
```

Hai request có thể cùng thấy 99, rồi cả hai cùng tăng lên 101. `INCR` riêng lẻ vẫn nguyên tử; **tổ hợp GET–kiểm tra–INCR không nguyên tử**.

Có thể giải quyết bằng Lua script hoặc một transaction có `WATCH`/retry thích hợp **trong cùng Redis instance/hash slot**:

```lua
-- KEYS[1] = counter
-- ARGV[1] = giới hạn, ví dụ 100
local current = tonumber(redis.call("GET", KEYS[1]) or "0")
local limit = tonumber(ARGV[1])
if not limit or limit < 0 then
    return redis.error_reply("INVALID_LIMIT")
end
if current >= limit then
    return 0
end
return redis.call("INCR", KEYS[1])
```

Trong phạm vi một Redis server được phép xử lý key, script **đọc, kiểm tra và tăng** mà client khác không thể chen một lệnh vào giữa. Tuy vậy giá trị trả về và tính bền cần được hiểu theo cấu hình Redis và kịch bản failover. Nếu counter là bất biến nghiệp vụ quan trọng, phải cân nhắc nguồn chuẩn thích hợp.

### 3.2. `MULTI/EXEC` không giống transaction SQL

```redis
MULTI
SET product:42:summary "<new-summary>"
SET product:42:version "18"
EXEC
```

Trong một Redis instance, nhóm lệnh `MULTI/EXEC` được thực thi tuần tự mà các lệnh từ client khác không xen giữa quá trình thực thi. Nhưng nếu **một lệnh có lỗi ở thời điểm chạy**, Redis không cung cấp rollback SQL tự động cho những lệnh đã thực hiện thành công trong cùng transaction. Cần kiểm tra kết quả từng lệnh và thiết kế để không nửa chừng phá dữ liệu nghiệp vụ.

`WATCH` có thể cung cấp cơ chế **optimistic concurrency**: nếu key đã bị sửa trước `EXEC`, transaction theo dõi có thể bị hủy; client phải xử lý conflict và retry có giới hạn. `WATCH` **không giúp chuyển thao tác thành transaction xuyên nhiều Redis shard**.

### 3.3. Lua script và Redis Function cũng có phạm vi

Lua/Redis Function giúp gộp logic kiểm tra–ghi tại server, nhưng:

- Không được trông đợi script trên node A đọc/sửa một key thuộc node B trong Redis Cluster.
- Script dài chặn xử lý lệnh khác trên node trong thời gian thực thi; phải giới hạn CPU và số key.
- Lỗi runtime không được hiểu là tự rollback mọi ghi trước đó.
- Client timeout khi gọi script **không chứng minh script chưa chạy**; nếu retry, thao tác phải idempotent hoặc có operation ID/version.

## 4. Redis Cluster phân mảnh bằng hash slot

Redis Cluster phân các key vào **16.384 hash slot**. Mỗi slot có node chủ sở hữu tại một thời điểm; các slot được phân bố giữa các primary. Client thường điều hướng lệnh theo slot của key. Khi cluster có nhiều shard, hai key có tên gần giống nhau **không nhất thiết cùng slot**.

Ví dụ:

```redis
CLUSTER KEYSLOT price:t9:42
CLUSTER KEYSLOT product:t9:42
```

Hai lệnh trên giúp xem slot được gán. **Không giả định** chỉ vì cùng tenant/product thì chúng đã nằm cùng slot.

### Hash tag giúp nhóm các key có liên quan

Redis Cluster dùng phần nằm giữa cặp dấu ngoặc nhọn hợp lệ `{...}` làm đầu vào hash slot khi key có hash tag:

```text
price:{t9:product42}:value
price:{t9:product42}:version
price:{t9:product42}:lock
```

Các key trên chia sẻ tag `t9:product42` nên được phân vào **cùng hash slot**.

```redis
CLUSTER KEYSLOT price:{t9:product42}:value
CLUSTER KEYSLOT price:{t9:product42}:version
CLUSTER KEYSLOT price:{t9:product42}:lock
```

Đây là kỹ thuật quan trọng khi muốn thực hiện một thao tác **nhiều key** như Lua script hoặc `MULTI/EXEC` trong Redis Cluster. Không nhầm “cùng tên prefix” với “cùng slot”.

### Cùng node và cùng slot không phải một khái niệm

Hai slot khác nhau có thể tạm nằm trên **cùng một Redis primary**. Tuy vậy, trong Redis Cluster, các lệnh nhiều key có quy tắc định tuyến và kiểm tra **cùng slot**, không phải “chỉ cần hôm nay hai slot cùng node”. Thiết kế dựa trên vị trí node hiện tại sẽ dễ hỏng khi cluster rebalance.

Vì thế **hash slot là đơn vị quan trọng đối với nhiều thao tác atomic multi-key trong cluster mode**, không phải địa chỉ IP của node.

## 5. Giới hạn lệnh nhiều key trong Redis Cluster

| Nhóm lệnh/cơ chế | Ví dụ | Điều kiện trong Redis Cluster |
| --- | --- | --- |
| Key đơn | `GET k`, `SET k v`, `INCR k` | Route tới node sở hữu slot của `k` |
| Multi-key command | `MGET k1 k2`, `MSET k1 v1 k2 v2` | Các key thuộc **cùng slot** cho thao tác multi-key nguyên tử được hỗ trợ |
| Transaction Redis | `MULTI ... EXEC` trên nhiều key | Các key tham gia phải phù hợp quy tắc **cùng slot** |
| Lua script / Function | Đọc version và ghi value | Chỉ truy cập key hợp lệ trong phạm vi slot/node; **không script xuyên shard** |
| `WATCH` nhiều key | Kiểm tra thay đổi rồi `EXEC` | Giới hạn theo các key/slot tương thích, không thay thế cross-shard commit |
| Nhiều lệnh do ứng dụng tự gửi | `SET kA` rồi `SET kB` trên các shard khác nhau | Có thể thành công từng phần; ứng dụng phải xử lý |

Thông báo **`CROSSSLOT Keys in request don't hash to the same slot`** là một dấu hiệu client đã đưa các key không tương thích vào một multi-key operation. Không giải quyết lỗi bằng cách tách thành **hai lệnh** rồi vẫn tuyên bố kết quả nguyên tử.

Một số client có tính năng chia `MGET` thành nhiều lệnh theo shard rồi tổng hợp kết quả. Điều đó có thể cải thiện tính tiện dụng, nhưng **không tạo một snapshot nguyên tử của tất cả key**. Nếu có update giữa hai lần GET, response tổng hợp có thể chứa các phiên bản từ những thời điểm khác nhau.

## 6. Một script nguyên tử cho value + version khi hai key cùng slot

Giả sử một product projection có:

```text
catalog:{t9:product42}:version    -> "18"
catalog:{t9:product42}:payload    -> "<serialized value v18>"
```

Ta muốn chỉ ghi payload nếu `incomingVersion` không thấp hơn **version floor** đang được Redis giữ. Cả hai key dùng cùng hash tag và script chạy tại shard sở hữu slot ấy.

```lua
-- KEYS[1] = catalog:{t9:product42}:version
-- KEYS[2] = catalog:{t9:product42}:payload
-- ARGV[1] = incoming sourceVersion (integer string)
-- ARGV[2] = serialized payload, cùng version
-- ARGV[3] = payload TTL milliseconds

local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])
if not incoming or not ttlMs or ttlMs <= 0 then
    return redis.error_reply("INVALID_ARGUMENT")
end

local stored = redis.call("GET", KEYS[1])
if not stored then
    -- Không tự coi version floor bị mất là version 0:
    -- cần phục hồi mốc tin cậy từ nguồn / outbox.
    return -2
end

local minimum = tonumber(stored)
if not minimum then
    return redis.error_reply("INVALID_VERSION_FLOOR")
end
if incoming < minimum then
    return 0  -- stale candidate
end

-- Giả định một version xác định duy nhất một payload hợp lệ
-- và các lệnh đã được kiểm tra kiểu dữ liệu/TTL trước khi ghi.
redis.call("SET", KEYS[2], ARGV[2], "PX", ttlMs)
redis.call("SET", KEYS[1], ARGV[1])
return 1
```

**Ý nghĩa thực tế:**

- Khi có version floor 19, một loader chậm mang v18 sẽ **bị từ chối**.
- Một retry với cùng version và payload tương đương có thể được chấp nhận theo giả định idempotency.
- `GET floor → so sánh → ghi payload và floor` diễn ra trong phạm vi thực thi script, không bị lệnh Redis khác xen giữa trên shard đó.
- Script không hỏi database xem version 19 có thực sự đã commit. **Mốc version được công bố từ nguồn chuẩn** phải có cơ chế riêng.
- Nếu marker bị eviction, failover hoặc restore mất trong khi payload cũ còn, việc coi marker không tồn tại như version 0 là nguy hiểm; ví dụ **từ chối khi thiếu floor**.

Đoạn Lua là **mẫu minh họa nguyên tử theo phạm vi Redis**, không phải giải pháp production hoàn chỉnh. Marker `version` không có TTL trong ví dụ; cần chính sách lưu, dọn và phục hồi có thể bảo vệ chống delayed writer. Nếu để marker sống vô hạn, cardinality có thể tăng không giới hạn. Nếu cho marker hết hạn sớm hơn thời gian worker cũ còn có thể ghi, stale value có thể quay lại. Việc quản lý vòng đời marker phải là một phần của thiết kế, không phải chi tiết phụ.

**Giới hạn quan trọng:** thậm chí một script đúng trên một Redis primary cũng **không tạo transaction nguyên tử với database nguồn**, và Redis replication/failover có thể làm mất trạng thái vừa ghi tùy cấu hình. Cần đối soát với nguồn có thẩm quyền theo yêu cầu nhất quán.

### Vì sao không so version ở Java rồi `SET`?

```text
GET version -> trả 18
Nếu incoming >= 18:
    SET payload
    SET version
```

Một worker khác có thể thay version thành 19 **giữa các lệnh** của worker đầu tiên. Kết quả cuối có thể là payload v18 với marker 18 hoặc trạng thái hỗn hợp. Muốn có kiểm tra–ghi theo phiên bản, điều kiện phải được áp dụng **nguyên tử tại nơi nhận ghi**, không chỉ bằng `if` trên client.

## 7. Khi các key ở hai slot: bẫy của “tách ra cho chạy được”

Giả sử một shopping cart projection giữ:

```text
cart:{tenant9:cart77}:items
inventory:{tenant9:sku42}:available
```

Hai hash tag khác nhau. Nhu cầu nghiệp vụ: chỉ cho thêm sản phẩm vào giỏ khi vẫn còn tồn kho và giảm lượng giữ chỗ.

Nếu ứng dụng:

1. Gửi `DECR inventory...` tới shard Inventory.
2. Gửi `HSET cart...` tới shard Cart.
3. Phản hồi thành công.

thì bước 1 có thể thành công còn bước 2 timeout. Bỏ cả hai key vào một Lua script **không được** nếu khác slot; chia thành hai Lua script cũng vẫn tạo hai tác dụng phụ độc lập.

**Đây không chỉ là vấn đề hiệu năng Redis:** nó là một bất biến nghiệp vụ. Cart cache thường chỉ là bản sao; hoạt động giữ chỗ tồn kho phải được điều phối bởi **Inventory có thẩm quyền** hoặc mô hình nghiệp vụ chấp nhận saga/reservation rõ ràng.

```mermaid
sequenceDiagram
    participant A as Checkout service
    participant S1 as Redis shard Inventory
    participant S2 as Redis shard Cart
    participant DB as Inventory source
    A->>S1: DECRBY stock key
    S1-->>A: OK
    A->>S2: Update cart key
    Note over S2: Timeout
    A-->>A: Hai shard không tự rollback cùng
    A->>DB: Xác minh / thực hiện nghiệp vụ tại nguồn
```

### Cẩn thận với “bù trừ”

Một cách xử lý là gửi `INCR` trả kho nếu cập nhật giỏ lỗi. Nhưng phép bù trừ **cũng có thể lỗi hoặc bị retry lặp**, và một worker khác có thể xen vào. Vì vậy “đã viết mã rollback thủ công” không đồng nghĩa transaction nguyên tử.

Nếu dùng **saga**, cần operation ID, trạng thái từng bước, timeout, retry idempotent, xử lý hoạt động bù trừ và khả năng đối soát. Với tồn kho thực, thường tốt hơn là sử dụng reservation/transaction ở nguồn thay vì lấy Redis cache làm sổ tồn kho chính.

## 8. Hash tag giải quyết một phạm vi, nhưng tạo đánh đổi phân vùng

Một cách làm nhiều key chạy trong cùng script là buộc chúng vào cùng tag:

```text
product:{t9:42}:detail
product:{t9:42}:price
product:{t9:42}:version
```

Điều này hợp lý nếu **tập key liên quan nhỏ, số thao tác mỗi nhóm được giới hạn và có lý do cần atomic multi-key**.

**Không nên** đưa toàn bộ tenant vào một tag chung như:

```text
product:{tenant-9}:42
product:{tenant-9}:43
product:{tenant-9}:44
... hàng triệu sản phẩm cùng tenant
```

Khi đó tất cả key dùng tag `tenant-9` sẽ vào **một slot**, có thể gây:

- Một shard nóng về CPU/network/memory.
- Giảm khả năng dùng nhiều shard để phục vụ tenant lớn.
- Di chuyển một slot lớn khi rebalance trở nên khó khăn.
- Không có lợi thế phân tán khi key/query hot tập trung cùng một slot.

**Nguyên tắc:** chỉ co-locate những key thực sự cần thao tác chung; dùng tag theo **đối tượng hoặc một đơn vị partition nhỏ** thay vì gom cả ứng dụng vào một slot. Đặt thêm tag không giúp Redis Cluster hỗ trợ transaction xuyên những tag khác nhau.

### Khi không thể co-locate

Nếu bất biến liên quan hàng nghìn key trên nhiều product/tenant, buộc tất cả vào một hash tag thường không phải thiết kế tốt. Thay vào đó:

1. Đưa bất biến về **một aggregate/transaction nguồn** có phạm vi thích hợp.
2. Chấp nhận cache là **projection** được cập nhật bất đồng bộ có version, không dùng cache làm nơi commit.
3. Nếu cần đọc nhiều key nhất quán, dùng **snapshot/version token** từ nguồn hoặc materialized view nhất quán.
4. Nếu nghiệp vụ thực sự phân tán nhiều nguồn chuẩn, thiết kế giao thức/saga ở tầng nghiệp vụ, không thay bằng nhiều lệnh cache.

## 9. Thay đổi chủ sở hữu slot, MOVED/ASK và retry

Redis Cluster có thể **reshard/rebalance**: một slot chuyển từ primary này sang primary khác. Client cluster-aware thường xử lý chỉ dẫn định tuyến như `MOVED` và `ASK` theo giao thức tương ứng.

Điều cần quan tâm:

- Một lệnh có thể phải gửi lại/định tuyến lại vì topology thay đổi.
- Một thao tác multi-key có thể tạm gặp lỗi trong khi key/slot đang migration; không thể coi bất kỳ retry nào cũng chắc chắn chưa có tác dụng trước đó.
- **Timeout không rõ kết quả:** Redis có thể đã thực hiện lệnh nhưng client mất ACK. Một lệnh `INCR` lặp lại có thể tăng hai lần.
- Nếu thao tác ở mức command nghiệp vụ có tác dụng không idempotent, cần **idempotency key hoặc version** tại nơi ghi.
- Circuit breaker, retry budget, backoff và giới hạn concurrency cần bảo vệ shard khi topology thay đổi.

**Không làm mất ngữ nghĩa bằng cách retry mù.** Với `GET` thuần, retry thường đơn giản hơn; với `DECRBY`, `INCR`, cập nhật giá trị hoặc đánh dấu đã xử lý công việc, cần xác định operation đã chạy chưa.

## 10. Redis replication và failover: nguyên tử không đồng nghĩa bền

Ngay cả với **một key cùng slot**, Redis Cluster primary có thể xác nhận một write trước khi một hoặc nhiều replica bắt kịp. Redis replication phổ biến là **bất đồng bộ**; failover có thể chuyển sang replica chưa chứa một số write đã ACK.

Ví dụ:

```text
T1: primary P ghi version floor 19, trả OK
T2: replica R còn floor 18
T3: P gặp sự cố trước khi R nhận write 19
T4: R trở thành primary
T5: worker cũ v18 có thể được chấp nhận nếu floor 19 đã mất
```

Vì thế một Lua script kiểm tra đúng `incomingVersion >= floor` trên P **không chứng minh floor bền qua mọi failover**. Những bảo đảm cần xem xét gồm:

- Persistence (RDB/AOF và cấu hình fsync), replication và cách bầu/đổi primary.
- Khả năng mất một số write đã được client nhận ACK theo failure model.
- Vị trí **nguồn chuẩn** và cách phục hồi floor/generation khi Redis mất dữ liệu.
- Cách **fail closed hoặc bypass cache** khi không còn chứng cứ version đủ mới.

Redis có `WAIT` để chờ số replica xác nhận đã nhận write theo ngữ nghĩa lệnh, nhưng **không tự biến hệ thống thành một kho tuyến tính, bền tuyệt đối hoặc transaction với SQL**. Trước khi dựa vào bất kỳ biện pháp replication acknowledgment nào cho tính đúng nghiệp vụ, phải xác minh guarantee thực tế của cấu hình và yêu cầu durability.

### Đọc từ replica cũng có giới hạn

Nếu ứng dụng đọc Redis replica để giảm tải, replica có thể chưa bắt kịp write trên primary. Một request có thể thấy v19 ở primary, rồi v18 ở replica. Để bảo đảm **monotonic reads/read-your-writes**, cần minimum version/snapshot token, chọn nguồn đủ mới hoặc fallback có kiểm soát; **một write nguyên tử tại primary không bảo đảm mọi replica lập tức mới**.

## 11. Distributed lock không biến multi-shard thành transaction

Một distributed lock như:

```redis
SET lock:{t9:sku42} "<random-owner>" NX PX 5000
```

có thể hạn chế worker cạnh tranh trên một resource. Tuy nhiên:

- **TTL hết hạn không hủy worker cũ** đang bị GC pause; nó có thể tiếp tục viết.
- Lock nằm trên một shard **không buộc lệnh ở shard khác phải tham gia cùng transaction**.
- Failover/replication của lock store có thể ảnh hưởng bảo đảm ownership.
- Check `GET lock` ở Java rồi ghi DB/Redis sau đó vẫn có race giữa check và use.
- Khóa có thể làm giảm công việc trùng khi cache miss nhưng không tự bảo vệ version dữ liệu.

Nếu cần ngăn **stale writer**, dùng source version/CAS hoặc **fencing token** được cấp có thứ tự và được **kiểm tra nguyên tử tại nơi nhận tác dụng phụ**. Một owner token ngẫu nhiên chỉ phù hợp để release đúng lock, không đủ để so thứ tự holder.

Distributed lock hỗ trợ phối hợp, không phải bằng chứng “mọi shard đã commit hoặc rollback cùng nhau”.

## 12. Caffeine local và Spring Cache: nguyên tử ở tầng ứng dụng cũng có phạm vi

### 12.1. Caffeine trong mỗi JVM

Caffeine hỗ trợ các thao tác thread-safe trong process. Một cập nhật qua `cache.asMap().compute(key, ...)` có thể điều phối cạnh tranh trên **entry tại JVM đó**. Nhưng nếu API có ba instance A, B, C:

```text
A: Caffeine product42 = v19
B: Caffeine product42 = v18
C: Caffeine product42 = v19
Redis L2: product42 = v19
```

Một phép `compute` nguyên tử ở B **không đọc hoặc khóa** cache tại A/C/Redis. Xóa Redis L2 không tự xóa Caffeine L1 của B. Tính nhất quán nhiều instance cần **invalidation, version/generation, TTL và đối soát** theo hợp đồng.

### 12.2. Spring Cache annotation

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductView findProduct(String tenantId, long productId) {
    return repository.findProduct(tenantId, productId);
}
```

Trong Spring, `sync = true` yêu cầu provider đồng bộ việc tính value cho các lời gọi đồng thời **trên cùng key theo khả năng của cache provider**. Nó **không bảo đảm single-flight toàn Redis Cluster hoặc giữa nhiều JVM**, và không tạo transaction nguyên tử giữa nhiều key, nhiều cache name hay database.

Tương tự, `@CachePut`, `@CacheEvict` và `@Transactional` không tự biến **SQL commit + Redis + Caffeine** thành một transaction xuyên các hệ thống. Thứ tự advice, transaction synchronization và cơ chế phát hậu commit phải được kiểm tra theo cách ứng dụng cấu hình.

Nếu ứng dụng dùng Redis Cluster và Spring Data Redis, các vấn đề hash slot, kết nối, serializer, replica lag và retry vẫn tồn tại; abstraction giúp gọi API dễ hơn **không mở rộng atomicity của provider**.

## 13. Ranh giới database transaction và cache update sau commit

Trong phần lớn dịch vụ nghiệp vụ, **database hoặc một service chuyên trách** là nguồn chuẩn cho sản phẩm, giá, tồn kho hoặc quyền. Cache là bản sao có thể tái tạo.

Mẫu thực dụng:

```mermaid
sequenceDiagram
    participant W as Write API
    participant DB as Database nguồn + outbox
    participant P as Publisher
    participant C as Consumer
    participant R as Redis Cluster
    participant L as Caffeine instances
    W->>DB: BEGIN; UPDATE + INSERT outbox
    DB-->>W: COMMIT thành công
    P->>DB: Lấy outbox đã commit
    P->>C: Publish ProductChanged(version=19)
    C->>R: Evict / cập nhật cache theo key-slot
    C->>L: Thông báo / đối soát L1
```

**Vì sao nên dùng outbox?**

Nếu database commit nhưng ứng dụng chết trước khi gửi invalidation, một callback trong RAM có thể bị mất. Outbox ghi ý định phát sự kiện **trong cùng transaction nguồn** giúp publisher tiếp tục sau restart.

Tuy nhiên:

1. Outbox giữ bền **ý định thông báo**, không làm tất cả shard Redis thay đổi đúng thời điểm commit.
2. Event có thể gửi lặp/đảo thứ tự; consumer cần idempotency hoặc version guard.
3. Một event ảnh hưởng nhiều key ở **nhiều slot** vẫn có thể được áp dụng **từng phần**.
4. Caffeine L1 có thể mất thông báo; cần TTL, reconnect reconciliation hoặc nguồn version/generation.
5. Reader đang nạp value cũ có thể put sau khi evict; cần chống **stale refill race**.

Nếu một bản sao chỉ được phép stale tối đa N giây, phải đo độ trễ **commit → invalidation trong đường đọc**, không chỉ số outbox đã publish. Với những quyết định cấm stale, hãy **đọc/ghi nguồn chuẩn có bảo đảm**.

## 14. Bất biến nghiệp vụ xuyên shard: ba hướng thiết kế

| Hướng | Khi phù hợp | Giới hạn cần biết |
| --- | --- | --- |
| **Đưa thao tác về một aggregate/transaction nguồn** | Tồn kho, số dư, giá chốt, quota phải đúng | Tải/khóa nguồn có thể cao; cần thiết kế transaction và scale thích hợp |
| **Co-locate nhóm key nhỏ vào cùng slot Redis** | Trạng thái cache phụ trợ có logic multi-key được phép chạy trên một slot | Có thể tạo hotspot; vẫn không cùng transaction nguồn |
| **Saga/reservation + compensation + reconciliation** | Workflow thật sự qua nhiều service, không có một DB transaction chung | Có trạng thái trung gian; bù trừ và retry không tự bảo đảm tức thời |

### 14.1. Database transaction/conditional update

Ví dụ thay đổi tồn kho phải kiểm tra số lượng còn lại:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku_id = :skuId
  AND available >= :quantity;
```

Thao tác điều kiện này thuộc transaction của **Inventory database** theo semantics isolation/locking thực tế; cần kiểm tra số dòng ảnh hưởng để xác nhận giữ chỗ thành công. Nếu nghiệp vụ phải giữ chỗ trên **nhiều kho trong cùng một transaction**, đưa các cập nhật cần thiết vào transaction nguồn phù hợp hoặc xây reservation workflow rõ ràng. Không lấy hai counter Redis ở hai shard làm nguồn chứng cứ cho một giao dịch tồn kho đã commit.

### 14.2. Đưa nhiều key về cùng slot

Nếu chỉ cần giữ nhất quán **hai trường của một projection cache**, hash tag theo product có thể phù hợp:

```text
product:{t9:42}:summary
product:{t9:42}:metadata
product:{t9:42}:version
```

Sau đó Lua/script thao tác cùng slot có thể kiểm soát cập nhật logic trong Redis. Nhưng một thay đổi pricing trong database vẫn có **cửa sổ giữa commit nguồn và update Redis**, và key L1 local vẫn có thể cũ.

### 14.3. Saga cho workflow nhiều hệ thống

Saga có thể dùng bước **reserve → confirm → release on failure**, với operation ID và trạng thái bền. Nhưng phải chấp nhận rằng các bước có thể có **intermediate state**, recovery kéo dài và tác vụ bù trừ phải được thực thi chính xác; bản thân saga **không phải atomic commit tức thì** qua các shard.

## 15. Xử lý cache key, version và generation trong hệ phân tán

Để tránh race khi nguồn thay đổi:

```text
cacheKey:
  product:v3:tenant9:locale-vi:id-42:g19

cacheEnvelope:
  value
  sourceVersion = 18
  sourceLoadedAt
  hardExpiresAt
  schemaVersion
  namespaceGeneration
```

Ba loại version có ý nghĩa khác nhau:

- **SourceVersion:** version của dữ liệu đã commit, thường tăng theo aggregate.
- **NamespaceGeneration:** generation key được các reader sử dụng, có thể đổi khi cần bỏ một nhóm bản sao.
- **SchemaVersion:** định dạng key/value, phục vụ tương thích khi deploy.

Một sourceVersion là 18 không tự đồng nghĩa generation 19; không dùng số của hai miền khác nhau để suy ra mốc độ mới. Khi Redis Cluster xử lý multi-key, version floor và payload nếu cần cập nhật trong cùng script phải **co-locate** đúng slot, nhưng version của nguồn vẫn cần một **chủ sở hữu có thẩm quyền**.

### Stale refill vẫn tồn tại sau một DEL đúng

```text
Reader R: đọc source v18 --------> chậm trước SET
Writer W:                 COMMIT v19 -> DEL cache key
Reader R:                                     SET v18
```

Giải pháp theo mức bảo đảm gồm version floor/tombstone, generation key, CAS có điều kiện hoặc kiểm tra nguồn phù hợp. **Chỉ so với value hiện có** chưa đủ nếu key vừa bị xóa và không còn phiên bản nào để so.

## 16. Khả năng phục hồi khi chỉ một shard lỗi

Redis Cluster giúp phân bố dữ liệu và tải nhưng có thể gặp sự cố cục bộ:

| Tình huống | Điều có thể xảy ra | Chính sách ứng dụng |
| --- | --- | --- |
| Shard chứa key A timeout | A không đọc/ghi được, key B trên shard khác vẫn hoạt động | Fallback có giới hạn, không giả toàn hệ thống đã commit |
| Hai lệnh gửi hai shard, lệnh 2 lỗi | Lệnh 1 có thể đã áp dụng | Theo dõi trạng thái từng bước, retry idempotent/đối soát |
| Redis failover mất version floor mới nhất | Một stale writer có thể bị chấp nhận | Phục hồi floor từ nguồn chuẩn, fail closed nếu không xác định được |
| Replica lag | Reader nhận phiên bản thấp hơn lần trước | Version watermark, read primary/nguồn đủ mới nếu cần |
| Resharding, MOVED/ASK | Client phải định tuyến lại; request có thể retry | Cluster-aware client, backoff và xử lý kết quả không rõ |
| Một slot nóng | p99 tăng dù các slot khác rảnh | Phân tích hash tag, L1 near cache, phân phối tải và key design |
| Redis đầy memory | Key bị eviction, lệnh write có thể lỗi theo policy | TTL, eviction, admission, backpressure; không coi Redis là sổ giao dịch |
| Caffeine một JVM cũ | L1 hit dù Redis mới | Invalidation fan-out, TTL, version/generation và đối soát |

Nếu Redis không sẵn sàng, ứng dụng có thể bypass cache để đọc nguồn **chỉ khi hợp đồng cho phép** và có giới hạn concurrency. Với quyền truy cập, tồn kho và giao dịch, không được dùng một bản sao không đủ mới để che lỗi nguồn.

## 17. Ví dụ Spring/Java gọi script cùng slot

Đoạn minh họa sau cho thấy cách ứng dụng gửi **hai key cùng hash tag** vào một Redis script. Các class domain/repository, serializer và cơ chế khởi tạo version floor từ nguồn không được trình bày đầy đủ; ví dụ tập trung vào **cách ràng buộc phạm vi slot**.

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class VersionedCacheWriter {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> script;

    public VersionedCacheWriter(StringRedisTemplate redis) {
        this.redis = redis;
        this.script = new DefaultRedisScript<>();
        this.script.setResultType(Long.class);
        this.script.setScriptText("""
            local incoming = tonumber(ARGV[1])
            local ttl = tonumber(ARGV[3])
            if not incoming or not ttl or ttl <= 0 then
                return redis.error_reply('INVALID_ARGUMENT')
            end
            local stored = redis.call('GET', KEYS[1])
            if not stored then return -2 end
            local floor = tonumber(stored)
            if not floor then
                return redis.error_reply('INVALID_FLOOR')
            end
            if incoming < floor then return 0 end
            redis.call('SET', KEYS[2], ARGV[2], 'PX', ttl)
            redis.call('SET', KEYS[1], ARGV[1])
            return 1
            """);
    }

    // serializedPayload đã được serializer của ứng dụng tạo nhất quán.
    public long putIfNotOlder(
            String tenantId, long productId,
            long sourceVersion, String serializedPayload,
            long ttlMillis) {
        if (sourceVersion < 0 || ttlMillis <= 0) {
            throw new IllegalArgumentException("Bad version or TTL");
        }
        String tag = "{" + tenantId + ":product" + productId + "}";
        String prefix = "catalog:" + tag + ":";

        Long result = redis.execute(
            script,
            List.of(prefix + "version", prefix + "payload"),
            Long.toString(sourceVersion),
            serializedPayload,
            Long.toString(ttlMillis));

        if (result == null) {
            throw new IllegalStateException("Unknown Redis result");
        }
        return result; // 1: ghi; 0: stale; -2: thiếu version floor
    }
}
```

**Giới hạn của đoạn code:**

1. `StringRedisTemplate` giả định payload là **chuỗi đã serialize**; production cần bảo đảm encoding/escaping và version schema phù hợp. Không đưa dữ liệu nhạy cảm vào key.
2. `tenantId` phải được xác thực/canonicalize, không cho client tùy ý tạo tên key/hashtag gây trộn tenant hoặc dồn slot bất thường.
3. Script chỉ xử lý **hai key cùng slot Redis**, không cập nhật database hoặc Caffeine L1 trong cùng transaction.
4. Marker `version` **phải được khởi tạo/khôi phục từ nguồn có thẩm quyền**; thiếu marker thì code trả `-2` thay vì ghi mù. Cách tạo marker ban đầu cũng cần kiểm soát race.
5. Ghi cùng version chỉ phù hợp nếu version đó luôn xác định **cùng một nội dung hợp lệ**. Nếu cùng version mà payload khác nhau, cần quy tắc mạnh hơn.
6. Client timeout không có nghĩa script chưa chạy; retry theo version/idempotency và đối soát khi cần.
7. Với Redis Cluster, không được mở rộng `List.of(...)` sang key hash tag khác rồi kỳ vọng script chạy được.
8. Nếu nguồn đã commit v19 nhưng outbox chưa cập nhật floor Redis, script vẫn có thể nhận v18 trong cửa sổ trễ; cần freshness contract hoặc đọc nguồn khi quyết định quan trọng.

Đây là bài học về **phạm vi nguyên tử**, không phải khuyến nghị mặc định dùng Redis script làm nguồn giữ bất biến giá/tồn kho.

## 18. Kiểm thử đúng ranh giới nguyên tử

Đừng chỉ thử khi mọi key nằm trên một node và không có lỗi. Một bộ test có giá trị cần bao gồm:

| Test | Thiết lập | Điều cần xác nhận |
| --- | --- | --- |
| **Single-key atomic** | Nhiều client đồng thời `INCR` cùng key | Không có lost update trong phạm vi Redis instance bình thường |
| **GET + INCR race** | Hai worker cùng thấy counter 99 | Hai lệnh client rời có thể vượt quota |
| **Lua same slot** | Version và payload cùng `{t9:42}` | Script so version và ghi không bị chen lệnh tại shard |
| **CROSSSLOT** | `MGET` hoặc script dùng hai hash tag khác | Không âm thầm có transaction xuyên shard |
| **MULTI runtime error** | Lệnh trong `EXEC` có lỗi thực thi | Không giả có rollback các lệnh đã chạy |
| **Split two shards** | Lệnh A thành công, lệnh B timeout | Có trạng thái một phần, policy repair rõ |
| **Resharding** | Chuyển slot khi client đang tải | Client xử lý redirect/retry, không nhân đôi side effect |
| **Replica lag** | Primary có v19, replica vẫn v18 | Đường đọc cần version cao không chấp nhận v18 |
| **Failover** | Primary ACK floor 19 nhưng failover sang replica cũ | Phát hiện/khôi phục floor, không nhận writer cũ |
| **Stale refill** | R load v18, W commit v19/evict, R put v18 | Version/generation guard theo hợp đồng |
| **Multi-instance Caffeine** | A v19, B v18, Redis v19 | Không trộn tính nguyên tử local với consistency cụm |
| **Business invariant** | Hai kho ở hai shard, lỗi sau bước 1 | Quyết định nguồn vẫn giữ bất biến, không dựa vào cache |
| **Retry timeout** | Script đã chạy nhưng client mất response | Operation không bị áp dụng không kiểm soát khi retry |
| **Hot hash tag** | Nhiều key tenant cùng một tag | Phát hiện shard CPU/QPS/latency lệch |
| **Cache pressure** | Evict marker/version hoặc payload | Không ghi stale vì version floor biến mất |
| **Cache stampede** | 2.000 request cùng miss khi shard failover | Giới hạn source load/worker và p99 trong ngân sách |

### Test timeline cho ghi lùi

```text
Given:
    Redis version floor = 18
    payload = data v18
    Reader R bắt đầu tải v18 và bị chặn trước put
When:
    Writer W commit source v19
    Invalidation consumer công bố version floor = 19
    Reader R tiếp tục gọi versioned PUT v18
Then:
    Redis script phải trả 0 (stale)
    payload v18 không được tái tạo như bản mới
    consumer/read path có chính sách phục hồi nếu floor bị mất
```

Một test khác phải cố tình chia hai key ra **hai slot khác nhau**: xác nhận implementation không lặng lẽ chuyển từ script atomic sang hai `SET` rời rồi vẫn báo “transaction thành công”.

## 19. Metric và cảnh báo theo shard

| Metric | Mục tiêu quan sát |
| --- | --- |
| `redis_commands_by_node` / `qps_by_shard` | Shard nào đang chịu phần lớn tải? |
| `redis_command_latency_p95/p99` theo node | Lua script/slot hot có làm tăng tail latency? |
| `cluster_slot_migration_events` | Resharding có tương quan với lỗi/retry? |
| `moved_ask_redirect_rate` | Client có đang dùng topology cũ hoặc gặp migration? |
| `crossslot_rejections` | Ứng dụng có dùng lệnh nhiều key sai slot không? |
| `script_failures_by_reason` | Sai key/TTL/schema/redis errors? |
| `redis_timeout_unknown_result` | Lệnh có kết quả không rõ cần đối soát? |
| `version_floor_missing/recovered` | Marker mất/evicted hoặc cần khôi phục? |
| `stale_write_rejected_total` | Guard đang chặn bao nhiêu candidate cũ? |
| `stale_write_committed_total` qua audit/sample | Có thực sự ghi lùi bị lọt không? |
| `replica_offset_lag` / `replica_read_staleness` | Đọc replica có gây lùi version? |
| `redis_evicted_keys`, `memory_used_by_node` | Dung lượng từng shard và ảnh hưởng eviction |
| `outbox_backlog_age` / `invalidation_lag` | Commit nguồn tới lúc bản sao hội tụ mất bao lâu? |
| `l1_l2_version_mismatch` | Caffeine local và Redis dùng chung có lệch không? |
| `origin_qps` / `api_latency_p95/p99` | Redis lỗi/retry có dồn tải sang nguồn và làm chậm client? |

**Đừng đánh giá qua một chỉ số duy nhất.** Một script phản hồi rất nhanh không có nghĩa nó bảo đảm giao dịch xuyên node. Một cache hit ratio cao không chứng minh bản được trả đúng version. Một bộ đếm `evicted_keys` thấp không chứng minh version marker được giữ bền qua failover.

Các metric theo node/shard nên dùng nhãn có cardinality kiểm soát được, không đặt **từng cache key, productId, tenantId không giới hạn** làm label. Khi cần phân tích một key, dùng trace/log lấy mẫu và tránh dữ liệu nhạy cảm.

## 20. Bài tập thực hành: chuyển hệ thống sang Redis Cluster

Một Product API trước đây có một Redis instance, đang chuyển sang Redis Cluster **3 primary** và các replica. API chạy **6 instance Spring**, mỗi instance có Caffeine L1. Redis L2 lưu product summary, giá hiển thị, token làm mới cache và metadata version. Database Catalog/Pricing là nguồn chuẩn.

Sau khi chuyển:

- Team A dùng `MGET` để lấy `product:t9:42` và `price:t9:42`.
- Team B dùng Lua để đọc `version` và ghi `payload` của cùng sản phẩm.
- Team C dùng `@Transactional` để cập nhật database rồi gọi `@CacheEvict`.
- Một job định kỳ tính tổng giá trị giỏ hàng dựa trên nhiều sản phẩm thuộc nhiều shard.
- Redis Cluster đôi lúc reshard và một replica chậm bắt kịp primary.

**Yêu cầu:**

1. Giải thích vì sao `MGET product:t9:42 price:t9:42` có thể bị `CROSSSLOT`. Đặt lại key cho hai value thuộc **cùng product** để chúng có cùng hash tag, rồi nêu nguy cơ nếu dùng một tag cho **toàn tenant**.
2. Viết ví dụ `CLUSTER KEYSLOT` xác minh hai key cùng slot. So sánh **cùng hash slot** với **cùng Redis node tại một thời điểm**.
3. Với Lua của Team B, chỉ ra điều kiện để script so version và cập nhật payload nguyên tử **tại shard**. Vì sao chỉ `GET` ở Java rồi `SET` chưa đủ?
4. Nếu version floor mất sau failover nhưng payload cũ vẫn tồn tại, có nên mặc định floor=0 không? Đề xuất cách phục hồi từ nguồn có thẩm quyền.
5. Khi `@Transactional` trên database và `@CacheEvict` ở Redis, commit/rollback nào được bảo vệ? Vì sao cần outbox/CDC trong hệ thống yêu cầu không mất invalidation?
6. Nếu Team C cập nhật 4 key trên **3 shard**, sự kiện outbox được xử lý thành công trên shard 1 nhưng shard 2 lỗi, cần ghi nhận/truy lại trạng thái nào? Có một transaction Redis Cluster mặc định bao trùm cả ba shard không?
7. Với job tính tổng giỏ hàng, tại sao đọc nhiều key từ các shard **không tạo một snapshot nhất quán của giá**? Đề xuất pricing quote/snapshot token hoặc tính toán tại nguồn có thẩm quyền.
8. Nếu client timeout sau `INCR` Redis nhưng Redis đã thực hiện lệnh, retry có nguy cơ gì? Đề xuất operation idempotency khi cần.
9. Khi read replica trả v18 sau khi client đã thấy v19, bảo đảm nào bị vi phạm? Cần minimumVersion hoặc route đọc ra sao?
10. Lập bộ test và metric cho `CROSSSLOT`, redirect/retry, shard hotspot, script lỗi, floor missing, stale-refill, outbox lag và p99.
11. Với 6 Caffeine instance, Redis đã invalidation v18 có đủ khiến mọi L1 ngừng phục vụ v18 không? Mô tả fan-out hoặc version/generation reconciliation.

**Gợi ý:** Không nên giải quyết một nghiệp vụ cần atomicity trên nhiều shard bằng hai lệnh Redis độc lập rồi gọi đó là “transaction”. Co-locate key nhỏ cần thao tác chung có thể hữu ích, nhưng giá chốt, tồn kho và việc tính nhất quán nhiều product phải dựa trên nguồn hoặc snapshot đúng hợp đồng.

## 21. Checklist trước khi triển khai

- [ ] Đã nêu **đơn vị nguyên tử**: key đơn, một Redis instance, hash slot, database transaction hay workflow nghiệp vụ.
- [ ] Không nhầm atomicity với durability, replication, freshness hoặc linearizability.
- [ ] Các key dùng trong Lua/MULTI/MGET phù hợp quy tắc **cùng slot** của Redis Cluster.
- [ ] Đã cân nhắc hash tag theo nhóm nhỏ, không dồn toàn tenant/ứng dụng vào một slot.
- [ ] Không chuyển hai lệnh cross-shard thành “transaction” chỉ vì chúng thành công trong test.
- [ ] Các script xử lý kết quả/error rõ ràng; không giả mọi runtime error đều rollback như SQL.
- [ ] Có client cluster-aware, xử lý redirect, retry budget và timeout không rõ kết quả.
- [ ] Đã xác định dữ liệu nguồn có thẩm quyền cho bất biến nghiệp vụ nhiều key.
- [ ] Bản sao cache không được dùng làm nguồn commit giá chốt, tồn kho, số dư hoặc quyền quan trọng.
- [ ] Version marker/generation có nguồn phục hồi đáng tin; không reset về mốc cũ khi Redis failover/eviction.
- [ ] Ghi cache từ event/loader có version/CAS phù hợp; race read-fill sau invalidation được kiểm thử.
- [ ] Outbox/CDC và consumer retry/idempotency được thiết kế nếu yêu cầu không mất ý định hậu commit.
- [ ] Caffeine L1 nhiều instance và Redis L2 có chiến lược invalidation/version riêng.
- [ ] Có hạn mức memory theo node, TTL/eviction/admission và kế hoạch chống cache stampede.
- [ ] Có thử lỗi CROSSSLOT, resharding, replica lag, failover, partial update, script runtime error và client timeout.
- [ ] Theo dõi per-node QPS/p99, redirect, script rejection, version mismatch, origin QPS và invalidation lag.

## Kết luận

**Tính nguyên tử trong cache phân tán luôn có phạm vi.** Một lệnh, script hoặc Redis transaction có thể thực hiện an toàn trên Redis instance hay **hash slot** phù hợp, nhưng không tự hình thành giao dịch nguyên tử trên nhiều shard, nhiều JVM Caffeine hoặc giữa Redis và database. Redis Cluster phân phối key theo slot; hash tag cho phép co-locate những key cần thao tác chung nhưng có đánh đổi về hotspot và khả năng scale. Replication, failover và timeout tiếp tục đặt ra bài toán độ bền, phiên bản và retry. Muốn dùng cache để giảm độ trễ, tải nguồn mà không phá bất biến nghiệp vụ, hãy giữ transaction quan trọng ở **nguồn có thẩm quyền**, dùng version/CAS/outbox và đối soát cho bản sao, rồi kiểm thử lỗi theo từng shard và đo tính đúng cùng hiệu năng.
