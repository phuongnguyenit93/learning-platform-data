# Khai báo KEYS, ARGV và truy cập khóa đúng quy tắc trong Redis Lua và Functions

Lua scripting cho phép gộp một chuỗi thao tác Redis thành **một lần thực thi phía server**: kiểm tra giá trị, quyết định điều kiện và thay đổi dữ liệu mà không phải gửi nhiều request từ ứng dụng Java. Redis Functions đưa ý tưởng đó vào các hàm được đăng ký sẵn trên server. Điểm quan trọng để viết đúng, nhất là trên **Redis Cluster**, là phân biệt **khóa mà chương trình sẽ truy cập** với **giá trị đầu vào dùng để xử lý**.

Trong chương **Lua và Functions** thuộc module `DATABASE_ENGINE_KEY_VALUE_REDIS`, bài này tập trung vào hai khái niệm:

- **`KEYS`**: danh sách **tên Redis key** được client khai báo tường minh để script truy cập.
- **`ARGV`**: danh sách **đối số thông thường** như số lượng, giá trị cần ghi, thời hạn TTL, mã nghiệp vụ.

Tách hai nhóm này không chỉ giúp code rõ ràng. Đây còn là **quy tắc hợp đồng của Redis**: những key mà script hoặc function truy cập phải được truyền qua danh sách key đầu vào, thay vì tự đặt tên key bằng cách nối chuỗi, suy từ giá trị lưu trong Redis hoặc lấy tên key từ `ARGV`. Điều này cần thiết để kiểm soát định tuyến, quyền và tính đúng đắn trong môi trường cluster.

**Sau bài học, bạn cần làm được:**

1. Gọi `EVAL`/`EVALSHA` với `numkeys` chính xác và truy cập `KEYS[1]`, `ARGV[1]` trong Lua.
2. Phân biệt tên key, giá trị field, dữ liệu payload và khóa phát sinh; khai báo **mọi key được đụng tới**.
3. Hiểu ảnh hưởng của hash slot trong Redis Cluster và đặt tên key có hash tag đúng phạm vi giao dịch.
4. Dùng `redis.call`/`redis.pcall`, chuyển kiểu, kiểm tra input và xử lý lỗi một cách có chủ đích.
5. Viết ví dụ đọc/ghi nguyên tử, idempotency và Function với cặp `keys, args`.
6. Truyền key/argument từ Java Spring Data Redis, kiểm tra tính nguyên tử, giới hạn hiệu năng và lỗi thường gặp.

## 1. Redis Lua script khác nhiều lệnh Redis riêng rẽ ở điểm nào?

Xét yêu cầu “chỉ giảm tồn kho nếu số lượng còn đủ”:

```text
GET stock:sku42
if stock >= requested:
    DECRBY stock:sku42 requested
```

Nếu ứng dụng Java gửi `GET` rồi `DECRBY` như **hai request độc lập**, hai worker có thể đều nhìn thấy tồn kho đủ và cùng trừ. Đặc biệt, một thao tác `GET` ở client không tự khóa key.

Lua script đưa quyết định về phía Redis:

```lua
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local quantity = tonumber(ARGV[1])

if not quantity or quantity <= 0 or quantity ~= math.floor(quantity) then
    return redis.error_reply('ERR invalid quantity')
end
if current < quantity then
    return 0
end
redis.call('DECRBY', KEYS[1], quantity)
return 1
```

Redis thực thi script như một đơn vị đối với các lệnh khác trên primary: một client khác **không chen vào giữa** lệnh `GET` và `DECRBY` của script. Tuy nhiên script **không tự có rollback nếu xảy ra lỗi sau khi đã ghi**, và điều kiện `current` phải được thiết kế phù hợp với dữ liệu thật.

Lưu ý đây là ví dụ để hiểu `KEYS/ARGV`, chưa bao gồm giới hạn số nguyên, ACL, trạng thái thiếu key, retry khi mất phản hồi và idempotency. Các phần sau sẽ xây phiên bản chặt chẽ hơn.

## 2. EVAL: client chỉ định phần nào là key, phần nào là đối số

Cú pháp:

```text
EVAL script numkeys [key [key ...]] [arg [arg ...]]
```

Các thành phần:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `script` | `"return redis.call('GET', KEYS[1])"` | Mã nguồn Lua |
| `numkeys` | `1` hoặc `2` | Số lượng tên **key** được đưa ngay sau đó |
| `key ...` | `stock:{sku42}` | Redis key mà script sẽ đọc/ghi |
| `arg ...` | `"3"`, `"3600"` | Tham số dữ liệu, **không** phải tên key |

Ví dụ với một key:

```bash
redis-cli SET lab:lua:003:greeting hello
redis-cli EVAL "return redis.call('GET', KEYS[1])" 1 lab:lua:003:greeting
```

Kết quả trả `"hello"`. Phần `1` là **`numkeys`**, không phải chỉ số của key trong Redis hay số lượng kết quả.

### 2.1. numkeys quyết định cách Redis chia phần đầu vào

```bash
redis-cli EVAL "return {#KEYS, #ARGV, KEYS[1], ARGV[1]}" 1 lab:lua:003:counter 10
```

Trong Lua:

```text
KEYS[1] = "lab:lua:003:counter"
ARGV[1] = "10"
#KEYS   = 1
#ARGV   = 1
```

Nếu **cùng danh sách từ sau script** nhưng `numkeys=0`, chuỗi `"lab:lua:003:counter"` lại trở thành `ARGV[1]`, không phải `KEYS[1]`. Vì vậy thứ tự arguments rất quan trọng: Redis không tự đoán chuỗi nào “trông giống key”.

### 2.2. Gọi với hai key, ba đối số

```bash
redis-cli EVAL "return {#KEYS, #ARGV, KEYS[1], KEYS[2], ARGV[1], ARGV[2], ARGV[3]}" 2 lab:lua:003:source lab:lua:003:dest 42 true 600
```

Redis truyền:

| Biểu thức Lua | Giá trị |
| --- | --- |
| `KEYS[1]` | `lab:lua:003:source` |
| `KEYS[2]` | `lab:lua:003:dest` |
| `ARGV[1]` | `"42"` |
| `ARGV[2]` | `"true"` |
| `ARGV[3]` | `"600"` |

`ARGV[2]` là **chuỗi `"true"`**, không phải boolean Lua `true`. Tương tự, `ARGV[1]` là chuỗi `"42"`, không phải kiểu số nguyên. Trách nhiệm chuyển kiểu và xác thực thuộc script.

## 3. KEYS và ARGV là mảng Lua đánh số từ 1

Redis đưa hai bảng Lua:

```lua
local firstKey = KEYS[1]
local secondKey = KEYS[2]
local amount = ARGV[1]
```

**Lua dùng chỉ số bắt đầu từ `1`**, không phải `0` như array/list Java. Khi truyền hai key, `KEYS[0]` không biểu diễn key đầu tiên.

Nếu script mong hai key nhưng client chỉ khai báo một, `KEYS[2]` sẽ không có giá trị phù hợp. Đưa nó thẳng vào `redis.call` thường dẫn tới lỗi tham số thay vì tự động lấy một key mặc định.

### 3.1. Kiểm tra số lượng đầu vào trước khi thao tác

```lua
if #KEYS ~= 2 then
    return redis.error_reply('ERR expected exactly 2 keys')
end
if #ARGV ~= 3 then
    return redis.error_reply('ERR expected exactly 3 arguments')
end

local stockKey = KEYS[1]
local reservationKey = KEYS[2]
local quantityText = ARGV[1]
local requestId = ARGV[2]
local ttlText = ARGV[3]
```

Các phép kiểm tra này giúp báo lỗi dễ hiểu trước khi ghi. Dù vậy, việc `#KEYS == 2` không tự kiểm chứng hai key cùng hash slot hoặc người dùng có quyền thao tác trên chúng.

### 3.2. Redis key có phải Lua variable đặc biệt?

Không. Redis key đơn giản là **chuỗi byte định danh dữ liệu**:

```text
KEYS[1] = "lab:lua:003:stock:{tenant42:sku42}"
```

`KEYS[1]` chỉ là tên key. Redis không tự biến những thành phần `stock`, `tenant42`, `sku42` thành metadata ứng dụng. Quy ước tên, tenant isolation, phiên bản và ACL phải được thiết kế ở tầng triển khai.

## 4. Quy tắc quan trọng nhất: mọi key truy cập phải được khai báo qua KEYS

**Quy tắc Redis scripting:** tất cả tên key mà script truy cập phải được truyền **tường minh** dưới dạng tham số key. Không tạo key mới bằng cách lập trình tên trong script hoặc tìm key thông qua nội dung lưu trữ rồi tiếp tục truy cập key vừa tìm.

### 4.1. Ví dụ đúng: hai key đều xuất hiện trong numkeys

```lua
-- Client truyền:
-- KEYS[1] = user:{42}:profile
-- KEYS[2] = user:{42}:last-login
-- ARGV[1] = "2026-11-29T01:00:00Z"
redis.call('HSET', KEYS[1], 'lastLogin', ARGV[1])
redis.call('SET', KEYS[2], ARGV[1])
return 1
```

Lời gọi minh họa:

```text
EVAL <lua-source> 2 user:{42}:profile user:{42}:last-login 2026-11-29T01:00:00Z
```

Ở đây **hai key được client khai báo trước**, còn timestamp nằm trong `ARGV`. Chúng ta không lấy tên key thứ hai bằng cách nối chuỗi từ tên key thứ nhất trong Lua.

### 4.2. Ví dụ sai: tự ghép tên key trong script

```lua
-- KHÔNG NÊN:
local userId = ARGV[1]
local profileKey = 'user:' .. userId .. ':profile'
return redis.call('HGETALL', profileKey)
```

Kể cả nếu trên standalone script này tình cờ hoạt động, nó **vi phạm quy tắc công bố key đầu vào**, gây khó khăn cho routing Redis Cluster, ACL/key access policy và tính dễ kiểm tra. Tên key phải được tính ở phía client rồi đưa vào danh sách key:

```lua
-- ĐÚNG:
return redis.call('HGETALL', KEYS[1])
```

### 4.3. Ví dụ sai: đặt tên key ở ARGV

```lua
-- KHÔNG NÊN:
local target = ARGV[1]
return redis.call('GET', target)
```

`ARGV` không phải vị trí khai báo Redis key. Nếu giá trị `ARGV[1]` được dùng như key, Redis Cluster/client có thể không biết key nào phải tham gia định tuyến và kiểm tra same-slot. Chuyển target thành `KEYS[1]`.

### 4.4. Ví dụ sai: truy cập tên key lấy từ dữ liệu Redis

```lua
-- KHÔNG NÊN:
local nextKey = redis.call('GET', KEYS[1])
return redis.call('GET', nextKey)
```

Dù `KEYS[1]` đã được khai báo, `nextKey` đọc được từ nội dung Redis **không tự trở thành một key đã khai báo**. Cần thay thiết kế: client xác định những key sẽ đọc hoặc dùng một cấu trúc dữ liệu khác để lưu các field dưới cùng key đã khai báo.

### 4.5. Trường hợp key chỉ được truy cập có điều kiện

Nếu script có hai nhánh:

```lua
if ARGV[1] == 'profile' then
    return redis.call('GET', KEYS[1])
else
    return redis.call('GET', KEYS[2])
end
```

Client nên truyền **cả những key có thể được truy cập trong logic** và đếm đúng `numkeys` theo hợp đồng script. Không xây key động trong nhánh else bằng cách lấy từ `ARGV` để tránh việc phải khai báo trước.

## 5. Tên key, field và giá trị là ba khái niệm khác nhau

Ví dụ Hash:

```text
HSET user:{42}:profile displayName "An" locale "vi"
```

Ở lệnh này:

- `user:{42}:profile` là **Redis key**.
- `displayName` và `locale` là **tên field trong Hash**, không phải key Redis độc lập.
- `"An"` và `"vi"` là **giá trị field**.

Vì vậy trong Lua:

```lua
-- KEYS[1] = "user:{42}:profile"
-- ARGV[1] = "displayName"
-- ARGV[2] = "An"
redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
return redis.call('HGET', KEYS[1], ARGV[1])
```

Ở đây việc truyền **tên Hash field qua `ARGV` là hợp lệ** vì field không phải Redis key. Cùng quy tắc áp dụng cho member của Set, member và score của Sorted Set, stream field/value, TTL và tham số số lượng: chúng thường là **đối số dữ liệu**, không phải danh sách key.

### 5.1. Bảng phân loại cho các lệnh phổ biến

| Lệnh trong script | Redis key cần đưa vào KEYS | Dữ liệu thường đưa vào ARGV |
| --- | --- | --- |
| `GET k` | `k` | Không cần |
| `SET k value EX ttl` | `k` | `value`, `ttl` |
| `HSET k field value` | `k` | `field`, `value` |
| `SADD k member` | `k` | `member` |
| `ZADD k score member` | `k` | `score`, `member` |
| `XADD k * field value` | `k` | `field`, `value` |
| `MGET k1 k2` | `k1`, `k2` | Không cần |
| `RENAME old new` | `old`, `new` | Không cần |
| `EXPIRE k seconds` | `k` | `seconds` |

Đừng xếp một string vào `KEYS` chỉ vì nó “trông giống ID” (như `orderId=42`). Chỉ những tham số **được Redis command xem là tên key** mới thuộc KEYS.

## 6. Truy cập key bằng redis.call và redis.pcall

Trong Lua của Redis, hai API phổ biến là:

```lua
redis.call('GET', KEYS[1])
redis.pcall('GET', KEYS[1])
```

Khác biệt:

- `redis.call`: nếu Redis command lỗi, lỗi được phát sinh từ script và thường khiến script dừng ở điểm đó.
- `redis.pcall`: trả một đối tượng phản hồi lỗi để Lua có thể kiểm tra và xử lý mà **không bắt buộc dừng ngay**.

Ví dụ xử lý lỗi có chủ đích:

```lua
local result = redis.pcall('GET', KEYS[1])
if type(result) == 'table' and result.err then
    return redis.error_reply('ERR input key cannot be read as a string')
end
return result
```

Khi key chứa Hash thay vì String, `GET` báo `WRONGTYPE`. Dùng `pcall` không tự sửa được kiểu dữ liệu; nó chỉ cho script **quyết định phản hồi và nhánh xử lý**.

### 6.1. Lệnh có lỗi sau thao tác ghi vẫn có thể để lại thay đổi

```lua
redis.call('SET', KEYS[1], 'done')
redis.call('LPUSH', KEYS[1], 'unexpected-list-item')
return 1
```

Lệnh đầu đã ghi String, lệnh sau lỗi `WRONGTYPE`. **Không được mặc định** Redis rollback `SET` khi script báo lỗi. Nguyên tử theo nghĩa lệnh client khác không chen giữa thực thi script **không đồng nghĩa transaction rollback kiểu SQL**. Cần kiểm tra các điều kiện có thể kiểm tra **trước lệnh ghi đầu tiên** và giữ logic đơn giản.

### 6.2. Tránh nuốt lỗi tùy tiện

`redis.pcall` không nên được dùng để bỏ qua mọi lỗi rồi trả `OK`. Ví dụ lỗi `NOPERM`, thiếu bộ nhớ, `WRONGTYPE` hoặc lỗi định tuyến cần được ghi nhận, xử lý và cảnh báo phù hợp. Nếu script tiếp tục sau lỗi, hãy chắc chắn trạng thái dữ liệu vẫn thỏa các bất biến nghiệp vụ.

## 7. ARGV là chuỗi/byte: validate trước khi ghi

Dù client Java truyền số, Redis đưa các tham số vào script qua chuỗi byte. Cần chuyển kiểu khi làm toán:

```lua
local quantity = tonumber(ARGV[1])
if not quantity or quantity ~= math.floor(quantity) or quantity <= 0 then
    return redis.error_reply('ERR quantity must be a positive integer')
end

local ttl = tonumber(ARGV[2])
if not ttl or ttl ~= math.floor(ttl) or ttl < 1 or ttl > 86400 then
    return redis.error_reply('ERR ttl must be within 1..86400 seconds')
end
```

Ngoài ra:

- Các giá trị `"false"` hoặc `"true"` vẫn là **chuỗi Lua có truthiness = true**; muốn boolean, so sánh tường minh `ARGV[1] == 'true'`.
- `tonumber` có thể trả `nil` nếu chuỗi không phải số; cần kiểm tra trước `INCRBY`/`DECRBY`.
- Lua 5.1 trong Redis dùng số Lua với giới hạn độ chính xác; **tránh tự làm toán với số nguyên quá lớn** rồi giả định không bị làm tròn. Redis command có những giới hạn số nguyên riêng.
- Chuỗi từ client có thể chứa byte đặc biệt; đừng ghi log raw token/PII và đừng tự giải mã embedding nhị phân thành văn bản UTF-8.
- Không để các biểu thức `redis.call` nhận tham số `nil` ngoài dự kiến.

### 7.1. Ví dụ SET với TTL từ ARGV

```bash
redis-cli EVAL "return redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2])" 1 lab:lua:003:notice active 60
redis-cli GET lab:lua:003:notice
redis-cli TTL lab:lua:003:notice
```

`KEYS[1]` là tên key; `ARGV[1]` là `"active"` và `ARGV[2]` là `"60"`. Đây là cách đúng để truyền TTL mà không cần định nghĩa một key phụ.

## 8. Redis Cluster: mọi key phải cùng hash slot theo ràng buộc script

Redis Cluster phân chia dữ liệu theo **hash slot** của Redis key. Lời gọi `EVAL`/`EVALSHA`/`FCALL` trên nhiều key phải thỏa ràng buộc key của cluster, thường là **cùng một hash slot**. Nếu nhiều key thuộc slot khác nhau, Redis có thể trả `CROSSSLOT` hoặc lỗi truy cập key không hợp lệ trong ngữ cảnh cluster.

Hai tên key bất kỳ:

```text
stock:tenant42:sku42
reservation:tenant42:req123
```

không được bảo đảm có cùng hash slot. Có thể đặt **hash tag** là đoạn trong ngoặc nhọn:

```text
stock:{tenant42:sku42}
reservation:{tenant42:sku42}:req123
```

Hai key này dùng cùng chuỗi `{tenant42:sku42}` để xác định hash slot. Nhờ đó một script có thể kiểm tra tồn kho và ghi reservation trên một primary phụ trách slot tương ứng.

### 8.1. Kiểm tra slot trong Redis Cluster

```bash
redis-cli CLUSTER KEYSLOT 'stock:{tenant42:sku42}'
redis-cli CLUSTER KEYSLOT 'reservation:{tenant42:sku42}:req123'
```

Khi đang nối tới một Redis Cluster có hỗ trợ lệnh, hai kết quả phải giống nhau. Trên standalone hoặc managed proxy, `CLUSTER KEYSLOT` có thể bị từ chối hoặc không có ý nghĩa theo cấu hình. Không coi lỗi này là bằng chứng script thiếu `KEYS`.

### 8.2. Đánh đổi của hash tag

Không nên gom toàn bộ tenant thành một tag `{tenant42}` nếu chỉ cần transaction trên từng SKU: mọi key cùng slot có thể tập trung tải vào một primary. Cân nhắc tag theo **đơn vị cần tính nguyên tử**, như `{tenant42:sku42}`.

| Nhu cầu | Key cùng slot? | Thiết kế |
| --- | --- | --- |
| Một script đọc/ghi duy nhất key tồn kho | Tự nhiên có một key | `stock:{tenant42:sku42}` |
| Script cập nhật tồn kho và reservation cùng SKU | Cần cùng slot | Tag `{tenant42:sku42}` ở cả hai |
| Script chuyển giữa hai SKU ở slot khác nhau | Không đáp ứng một script đa-slot thông thường | Thiết kế quy trình phối hợp khác |
| Truy vấn độc lập hai key không cần nguyên tử | Không cần cố gộp vào một script | Hai request phù hợp hoặc cấu trúc khác |

**Quan trọng:** client Java có khả năng cluster-aware **không làm hợp lệ một transaction/script cross-slot**. Việc định tuyến sẽ được thực hiện theo key đầu vào; đây chính là một lý do Redis yêu cầu khai báo đầy đủ các tên key.

## 9. Ví dụ sai và ví dụ đúng khi cần tạo nhiều key

Giả sử ứng dụng tạo reservation cho đơn hàng. Thay vì để Lua tự tính key từ mã đặt hàng:

```lua
-- SAI THEO QUY TẮC CÔNG BỐ KEY:
local reservationKey = 'reservation:' .. ARGV[1]
redis.call('SET', reservationKey, 'pending')
return 1
```

Hãy tạo key ở Java hoặc tầng client:

```text
requestId = "req123"
reservationKey = "reservation:{tenant42:sku42}:req123"
EVAL <script> 2 stock:{tenant42:sku42} reservation:{tenant42:sku42}:req123 2 req123
```

Script chỉ thao tác trên `KEYS[1]` và `KEYS[2]`:

```lua
local stockKey = KEYS[1]
local reservationKey = KEYS[2]
local quantity = tonumber(ARGV[1])
local requestId = ARGV[2]

-- ... validate và xử lý theo nghiệp vụ ...
```

Việc **tạo tên key ở client** không tự động bảo vệ chống key injection/tenant escape. Client vẫn phải kiểm tra tenant, requestId, format và quyền; chỉ cho phép lấy tenant từ context đã xác thực, không lấy trực tiếp từ input không đáng tin.

## 10. Ví dụ hoàn chỉnh: giữ hàng tồn kho và chống xử lý trùng

Bài toán: một worker cần **trừ tồn kho** và **ghi nhận reservation** đúng một lần trong một khoảng thời gian:

- `KEYS[1]`: key lưu số tồn kho.
- `KEYS[2]`: key đánh dấu request đã giữ hàng.
- `ARGV[1]`: số lượng muốn giữ.
- `ARGV[2]`: mã request để lưu vào reservation.
- `ARGV[3]`: TTL của dấu reservation tính bằng giây.

### 10.1. Script minh họa (Lua Redis)

```lua
-- KEYS[1] = stock:{tenant42:sku42}
-- KEYS[2] = reservation:{tenant42:sku42}:req123
-- ARGV[1] = quantity, ARGV[2] = requestId, ARGV[3] = ttlSeconds
if #KEYS ~= 2 or #ARGV ~= 3 then
    return redis.error_reply('ERR expected 2 keys and 3 arguments')
end

local quantity = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])

if not quantity or quantity <= 0 or quantity ~= math.floor(quantity)
    or quantity > 1000000 then
    return redis.error_reply('ERR invalid quantity')
end
if not ttl or ttl < 1 or ttl > 86400 or ttl ~= math.floor(ttl) then
    return redis.error_reply('ERR invalid ttl')
end
if not ARGV[2] or ARGV[2] == '' then
    return redis.error_reply('ERR requestId required')
end
if KEYS[1] == KEYS[2] then
    return redis.error_reply('ERR stock and reservation keys must differ')
end

-- Mã yêu cầu đã được ghi: không giảm tồn kho lần nữa.
if redis.call('EXISTS', KEYS[2]) == 1 then
    return 2
end

local rawStock = redis.call('GET', KEYS[1])
if not rawStock then
    return -1 -- thiếu key stock, không tự tạo tồn kho bằng 0
end
local stock = tonumber(rawStock)
if not stock or stock ~= math.floor(stock) or stock < 0 then
    return redis.error_reply('ERR invalid stock')
end
if stock < quantity then
    return 0
end

redis.call('DECRBY', KEYS[1], quantity)
redis.call('SET', KEYS[2], ARGV[2], 'EX', ttl)
return 1
```

Quy ước phản hồi:

| Kết quả | Ý nghĩa |
| ---: | --- |
| `1` | Đã giảm tồn kho và tạo reservation |
| `2` | Reservation key đã tồn tại; không giảm lại |
| `0` | Không đủ tồn kho |
| `-1` | Key tồn kho chưa có |
| Redis error | Đầu vào hoặc dữ liệu nguồn không hợp lệ, hoặc lỗi Redis |

Vì Redis thực thi script không để client khác chen giữa, hai worker sử dụng **cùng reservation key** không thể cùng vượt qua kiểm tra `EXISTS=0` mà không có thao tác xóa hoặc expiry xen giữa.

**Giới hạn quan trọng:** script là minh họa cho hợp đồng `KEYS/ARGV`, **không phải hệ thống đặt hàng production hoàn chỉnh**:

- TTL của reservation làm giới hạn **cửa sổ chống trùng**. Sau khi key hết hạn, gửi lại cùng request ID có thể trừ kho lần nữa.
- Khi reservation đã tồn tại, script trả `2` mà **không xác minh quantity/subject của request cũ**; production cần lưu và đối chiếu dữ liệu idempotency chi tiết.
- Nếu `SET` reservation gặp lỗi sau khi `DECRBY` đã chạy (ví dụ lỗi tài nguyên/giới hạn hệ thống), Redis không tự rollback `DECRBY`.
- `DECRBY` nhận số nguyên Redis với giới hạn riêng; cần xác minh phạm vi số nguyên của stock/quantity và không dùng Lua number để tính số vượt mức chính xác.
- Sự bền vững qua RDB/AOF, replication, failover và việc phục hồi đơn hàng phải được thiết kế cùng database/nguồn sự thật nghiệp vụ.

### 10.2. Chuẩn bị và kiểm chứng trong lab

**Thiết lập stock** trong môi trường Redis thử nghiệm:

```bash
redis-cli DEL 'stock:{tenant42:sku42}' 'reservation:{tenant42:sku42}:req123'
redis-cli SET 'stock:{tenant42:sku42}' 10
```

Do script dài, cách dễ chạy là lưu mã Lua thành file **ở môi trường lab riêng** rồi dùng:

```bash
# Ví dụ cú pháp redis-cli; reserve.lua là tệp lab do người học tự tạo.
redis-cli --eval reserve.lua 'stock:{tenant42:sku42}' 'reservation:{tenant42:sku42}:req123' , 3 req123 3600
```

**Ý nghĩa cú pháp `redis-cli --eval`:** các đối số **trước dấu phẩy `,`** là key, các đối số **sau dấu phẩy** là `ARGV`. Không truyền dấu phẩy như một phần giá trị key.

Kỳ vọng với stock=10:

1. Lần đầu trả `1`, stock còn `7`, reservation được tạo với TTL.
2. Lần hai cùng request/key trả `2`, stock vẫn `7`.
3. Nếu xóa key reservation trong lab và yêu cầu quantity=8 khi stock=7, trả `0`, stock không đổi.

Nếu không muốn tạo file script, có thể gửi mã Lua qua API client hoặc dùng `EVAL` với nội dung đầy đủ theo cú pháp `EVAL script numkeys ...`. Bài hướng dẫn không đòi tạo thêm file trong workspace module.

## 11. Tại sao không dùng Redis KEYS/SCAN để tự tìm key trong script?

Một kiểu thiết kế dễ mắc lỗi:

```lua
-- KHÔNG NÊN:
local allKeys = redis.call('KEYS', 'user:*')
for _, k in ipairs(allKeys) do
    redis.call('GET', k)
end
```

Vấn đề:

1. Script truy cập **những key chưa được khai báo** qua `KEYS` đầu vào.
2. Trên Redis Cluster, các key có thể nằm ở nhiều slot/nhiều primary khác nhau; script không thể tùy ý đi xuyên node.
3. `KEYS` có thể quét lượng key rất lớn; gọi bên trong script làm Redis bị chặn lâu.
4. Ngay cả `SCAN` cũng không làm quy tắc khai báo key biến mất, và loop nhiều lần trong script vẫn tăng thời gian chiếm event loop.
5. Khi keyspace thay đổi hoặc TTL hết hạn, script không bảo đảm có “snapshot toàn hệ thống” theo ý nghĩa ứng dụng mong muốn.

**Phương án tốt hơn:** tạo danh sách key ở client (nếu số lượng nhỏ và biết trước), dùng các cấu trúc tập hợp/Hash để tổ chức dữ liệu trong một key, hoặc thiết kế bài toán thành nhiều thao tác độc lập có cơ chế phối hợp ngoài script.

## 12. Redis.call nhận những giá trị kiểu nào?

Redis dùng Lua 5.1 cho script/function Lua. `KEYS`/`ARGV` do Redis cung cấp, còn kết quả từ các lệnh Redis có thể được ánh xạ sang kiểu Lua.

Ví dụ:

```lua
local result = redis.call('GET', KEYS[1])
if result == false then
    return 'NOT_FOUND'
end
return result
```

Với chế độ reply thông dụng, `GET` trên key không có có thể được biểu diễn thành `false` trong Lua; **không** nên giả định mọi client/library hoặc chế độ RESP sẽ trả một kiểu Java giống hệt như vậy. Ở phía Java, hãy xác minh cách thư viện giải mã kết quả của `EVAL`/`FCALL`.

### 12.1. Lua numbers và chuyển kiểu khi gửi lệnh

```lua
local n = tonumber(ARGV[1])
if not n or n ~= math.floor(n) then
    return redis.error_reply('ERR integer required')
end
return redis.call('INCRBY', KEYS[1], n)
```

Không nên dùng Lua để cộng hai số nguyên cực lớn (vượt phạm vi biểu diễn chính xác của kiểu number) rồi gửi lại Redis. Nhiều lệnh Redis core hỗ trợ số nguyên signed 64-bit, nhưng cách chuyển số qua Lua có thể mất chính xác nếu không thiết kế cẩn thận.

### 12.2. Cờ và chuỗi nên có quy ước rõ

```lua
local enabled = (ARGV[1] == 'true')
if enabled then
    return redis.call('SET', KEYS[1], 'enabled')
end
return redis.call('SET', KEYS[1], 'disabled')
```

Không dùng `if ARGV[1] then ...` để hiểu chuỗi `"false"` là sai, vì chuỗi không rỗng trong Lua vẫn là truthy. Nếu input có enum, whitelist các giá trị được chấp nhận.

### 12.3. Không tin vào thứ tự biến mất của key và TTL

Các key có thể chưa tồn tại hoặc hết hạn. Hãy quy định rõ:

- `GET` trên key chưa có nghĩa là mặc định 0, lỗi nghiệp vụ hay cần tạo key?
- TTL của key có được thay đổi khi script `SET` không dùng `KEEPTTL`?
- Khi `SET` ghi đè một key đang có TTL, deadline có thể bị thay đổi/xóa theo tùy chọn lệnh.
- Khi script trừ số lượng và tạo reservation mới, các key có cùng hash slot nhưng **khác TTL**; việc key reservation hết hạn không tự “hoàn kho”.

Những quy tắc này quyết định tính đúng đắn của cache/đặt hàng, không phải chỉ việc truyền đúng KEYS/ARGV.

## 13. Redis Functions: cùng nguyên tắc, hình thức đầu vào khác

Redis Functions (từ Redis 7.0) cho phép đăng ký các hàm Lua dưới một thư viện trên server, rồi gọi chúng bằng `FCALL`/`FCALL_RO`. Thay vì truyền **toàn bộ script text** như `EVAL`, client gọi **tên function**.

Cú pháp:

```text
FCALL function numkeys [key ...] [arg ...]
FCALL_RO function numkeys [key ...] [arg ...]
```

Trên Lua function được đăng ký bằng `redis.register_function`, handler thường nhận **hai tham số `keys` và `args`**, thay vì dựa vào hai biến global `KEYS`/`ARGV` của EVAL:

```lua
#!lua name=stocklib

redis.register_function('stock_take_if_enough', function(keys, args)
    if #keys ~= 1 or #args ~= 1 then
        return redis.error_reply('ERR expected 1 key and 1 argument')
    end

    local quantity = tonumber(args[1])
    if not quantity or quantity <= 0
        or quantity ~= math.floor(quantity) then
        return redis.error_reply('ERR invalid quantity')
    end

    local raw = redis.call('GET', keys[1])
    if not raw then
        return 0
    end
    local stock = tonumber(raw)
    if not stock or stock < quantity then
        return 0
    end

    redis.call('DECRBY', keys[1], quantity)
    return 1
end)
```

Trong đoạn này:

- `keys[1]` giữ vai trò của `KEYS[1]` trong EVAL.
- `args[1]` giữ vai trò của `ARGV[1]` trong EVAL.
- Lệnh `FCALL` vẫn phải khai báo `numkeys` và đưa key trước các arg.
- Không được tự ghép tên key từ `args`, cũng không được truy cập những key được khám phá từ dữ liệu Redis.

Nếu thư viện `stocklib` đã được nạp thành công trên server, gọi:

```bash
redis-cli SET 'stock:{tenant42:sku42}' 8
redis-cli FCALL stock_take_if_enough 1 'stock:{tenant42:sku42}' 3
redis-cli GET 'stock:{tenant42:sku42}'
```

Kỳ vọng trả `1` và stock giảm từ 8 xuống 5. Trong thực tế, phải dùng `FUNCTION LOAD` qua quy trình triển khai để nạp library (với quyền phù hợp); **chỉ gọi FCALL không tự tạo function**.

### 13.1. So sánh EVAL và Functions

| Tiêu chí | Lua script qua EVAL/EVALSHA | Redis Functions |
| --- | --- | --- |
| Cách cung cấp logic | Mã Lua hoặc SHA của script | Function/library đã đăng ký |
| Lời gọi client | `EVAL` / `EVALSHA` | `FCALL` / `FCALL_RO` |
| Đầu vào key/value | `KEYS` và `ARGV` | `keys` và `args` của handler |
| Số key truyền vào | `numkeys` | `numkeys` |
| Quy tắc key declaration | Mọi key được truy cập phải khai báo | **Cùng quy tắc** |
| Vòng đời triển khai | Script cache có thể bị evict/flush | Library/function được quản lý bằng cơ chế Functions |
| Phụ thuộc phiên bản | EVAL/EVALSHA có từ Redis cũ | Redis 7.0+ |

Không dùng lệnh `FCALL_RO` với hàm có thao tác ghi chỉ để “tăng tốc”. Hàm chỉ đọc cần được khai báo/đánh dấu phù hợp với quy tắc của Redis Functions và không thực thi lệnh ghi.

## 14. EVALSHA, SCRIPT LOAD, NOSCRIPT và vòng đời script

Khi gọi `EVAL` với một mã Lua, Redis có thể cache nội dung script và sử dụng SHA1 làm định danh. Client có thể dùng:

```text
SCRIPT LOAD script
EVALSHA sha1 numkeys [key ...] [arg ...]
```

Ví dụ ngắn:

```bash
redis-cli SCRIPT LOAD "return redis.call('GET', KEYS[1])"
```

Kết quả là một SHA1. Client có thể dùng SHA này trong `EVALSHA` với **key và arg đúng thứ tự**, ví dụ khái niệm:

```text
EVALSHA <sha1-returned-by-SCRIPT-LOAD> 1 lab:lua:003:greeting
```

Nếu server không có script SHA đó trong cache (do restart, failover, flush hoặc cơ chế quản lý/eviction), `EVALSHA` có thể trả `NOSCRIPT`. Ứng dụng cần **nạp lại hoặc chuyển về EVAL** có kiểm soát.

**Điều không đổi:** thay `EVAL` bằng `EVALSHA` **không thay đổi** quy tắc `numkeys`, phân chia `KEYS/ARGV`, hash slot, ACL, tính nguyên tử hay xử lý lỗi. SHA là phương thức nhận diện **mã nguồn**, không phải ID giao dịch hoặc ID của key.

Trên Redis mới, cache có thể có chính sách loại bỏ những script được tạo bằng `EVAL`; không nên xem script cache là kho lưu mã vĩnh viễn hoặc bảo đảm sẽ sống qua failover. Redis Functions có vòng đời triển khai riêng phù hợp với code được quản lý trên server.

## 15. Quyền truy cập, ACL và script không phải nơi vượt quyền

Không vì đưa logic vào Lua mà được phép tùy ý truy cập key hoặc lệnh bị cấm. Redis ACL, key patterns, chức năng script và cấu hình endpoint có thể giới hạn những thao tác mà tài khoản ứng dụng được thực hiện.

Ví dụ ứng dụng chỉ được đọc/ghi các key:

```text
stock:{tenant42:sku42}
reservation:{tenant42:sku42}:*
```

Không được nhận trực tiếp `KEYS[1]`/`KEYS[2]` từ request HTTP không xác thực rồi chuyển cho `EVAL`. Trên backend phải xác thực tenant, kiểm tra SKU và định danh request, rồi tạo key theo một namespace có chủ đích.

### 15.1. Phân biệt lỗi thường gặp

| Triệu chứng | Khả năng nguyên nhân | Xử lý |
| --- | --- | --- |
| `ERR wrong number of arguments` | `numkeys` hoặc cú pháp Redis sai | Xem lại số key và args |
| Script báo `expected 2 keys` | Client truyền thiếu/thừa key | Đồng bộ API contract |
| `CROSSSLOT` | Key ở nhiều hash slot | Thiết kế lại hash tag/phạm vi transaction |
| `NOPERM` | ACL không cho gọi lệnh hoặc truy cập key | Cấp quyền tối thiểu đúng phạm vi; không bypass |
| `NOSCRIPT` | EVALSHA với SHA chưa có ở server đang kết nối | SCRIPT LOAD/EVAL fallback theo chính sách |
| `WRONGTYPE` | Kiểu Redis key không tương thích | Kiểm tra `TYPE`, schema/namespace |
| `ERR invalid quantity` | Input `ARGV` không hợp lệ theo script | Validate phía client và server |
| Timeout sau gửi EVAL/FCALL | Không chắc script đã thực thi chưa | Reconcile/idempotency, tránh retry mù |
| Script chạy lâu | Loop lớn/quét key/logic nặng | Giảm lượng xử lý, phân lô bên ngoài |

**Lưu ý về ACL:** kết quả cụ thể còn phụ thuộc Redis version và cách client gọi script/function, nhưng bảo mật phải được kiểm thử **với đúng service account** đang chạy ứng dụng, không chỉ tài khoản admin trong lab.

## 16. Nguyên tử, Redis event loop và giới hạn hiệu năng

Redis thực thi các script/Functions theo cơ chế không cho lệnh của client khác chen vào giữa quá trình thực thi script trên một Redis primary. Điều này tạo lợi ích rất lớn cho các thao tác “kiểm tra rồi ghi”, nhưng cũng là lý do **script dài có thể làm chậm Redis**.

Những nguyên tắc quan trọng:

1. Không gọi `KEYS *`, lặp vô hạn hoặc duyệt hàng triệu phần tử trong một script.
2. Không đưa I/O mạng, lời gọi HTTP hoặc thao tác file từ Lua Redis vào thiết kế; runtime scripting bị giới hạn và không phải môi trường thực thi ứng dụng tổng quát.
3. Tính trước payload/điều kiện có thể tính ở Java, rồi chỉ dùng Lua cho phần **cần nguyên tử**.
4. Validate số lượng keys/args và kiểu dữ liệu **trước khi có ghi**.
5. Cấu hình timeout/giới hạn script và quan sát độ trễ p95/p99; tránh “chữa” một script chậm bằng cách nâng timeout client vô hạn.
6. Nếu script chứa nhiều lệnh ghi có thể lỗi ở giữa, không coi `redis.call`/`pcall` là cơ chế rollback.
7. Tách các workflow dài thành nhiều bước có trạng thái, idempotency và nguồn dữ liệu bền vững.

### 16.1. Script có tự đảm bảo durability không?

**Không.** Một reply thành công của `EVAL`/`FCALL` không tự chứng minh dữ liệu đã được fsync vào AOF hoặc đồng bộ đến mọi replica. RDB/AOF, replication, failover, thời điểm mất kết nối và sự nhất quán với DB bên ngoài vẫn cần được thiết kế.

Với ví dụ reservation: nếu Redis primary đã giảm tồn kho nhưng Java bị timeout trước khi nhận reply, Java **không thể suy** rằng thao tác không xảy ra. Dùng `requestId` và cơ chế lưu trạng thái idempotent để reconcile.

### 16.2. Không trộn nhiều external transaction

Lua Redis không thể rollback một SQL transaction đã commit, cũng không giữ đồng bộ hai chiều với Kafka/HTTP API. Nếu nghiệp vụ cần đồng bộ Redis với hệ thống khác, cân nhắc transactional outbox/inbox, idempotency và cơ chế bù phù hợp.

## 17. Java Spring Data Redis: truyền KEYS và ARGV đúng vị trí

Spring Data Redis hỗ trợ chạy script qua `RedisTemplate`/`StringRedisTemplate` và `RedisScript`. Mẫu dưới đây sử dụng `DefaultRedisScript<Long>` để lấy kết quả số nguyên của một script đơn giản.

```java
import java.util.List;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class StockService {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> takeIfEnough;

    public StockService(StringRedisTemplate redis) {
        this.redis = redis;
        this.takeIfEnough = new DefaultRedisScript<>();
        this.takeIfEnough.setScriptText(
            "local qty = tonumber(ARGV[1]); " +
            "if not qty or qty <= 0 or qty ~= math.floor(qty) " +
            "or qty > 1000000 then " +
            "return redis.error_reply('ERR invalid quantity'); end; " +
            "local stock = tonumber(redis.call('GET', KEYS[1]) or '0'); " +
            "if not stock or stock < qty then return 0; end; " +
            "redis.call('DECRBY', KEYS[1], qty); " +
            "return 1"
        );
        this.takeIfEnough.setResultType(Long.class);
    }

    public boolean take(String tenant, String sku, long quantity) {
        if (quantity < 1 || quantity > 1_000_000L) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        // tenant, sku phải đến từ ngữ cảnh đã xác thực/được validate.
        String key = "stock:{" + tenant + ":" + sku + "}";
        Long result = redis.execute(
            takeIfEnough,
            List.of(key),               // KEYS[1]
            Long.toString(quantity)     // ARGV[1]
        );
        if (result == null) {
            throw new IllegalStateException("No script result");
        }
        return result == 1L;
    }
}
```

**Giải thích:**

- `List.of(key)` là danh sách **key**; Spring Data Redis truyền qua phần `numkeys/key arguments` tương ứng.
- `Long.toString(quantity)` là **giá trị ARGV**, không phải Redis key.
- `setResultType(Long.class)` yêu cầu thư viện giải mã phản hồi kiểu số.
- `redis.execute(...)` có thể chọn EVALSHA rồi fallback EVAL theo cách triển khai của client/script executor; không nên tự hardcode giả định “SHA luôn đã có”.
- Ví dụ Java này giảm một key và trả `true/false`, chưa xây hệ thống đặt hàng có reservation/idempotency; cần thiết kế riêng cho lỗi sau script và retry.

**Kiểm tra phiên bản:** overload và generic của Spring Data Redis có thể thay đổi. Mẫu cần được kiểm chứng với serializer, client Lettuce/Jedis, môi trường Redis Cluster và phiên bản thư viện của dự án. Trong pipeline/transaction, kết quả trả tức thời có thể khác so với lời gọi đồng bộ.

### 17.1. Truyền nhiều key trong Java

Với script hai key phần 10:

```java
String tag = tenant + ":" + sku; // giá trị được validate
String stockKey = "stock:{" + tag + "}";
String reservationKey = "reservation:{" + tag + "}:" + requestId;

List<String> keys = List.of(stockKey, reservationKey);

Long result = stringRedisTemplate.execute(
    reservationScript,
    keys,                            // KEYS[1], KEYS[2]
    Long.toString(quantity),         // ARGV[1]
    requestId,                       // ARGV[2]
    Long.toString(ttlSeconds)        // ARGV[3]
);
```

`reservationScript` và `stringRedisTemplate` là các biến được tạo/cấu hình trong ứng dụng. Trình tự của `keys` **phải đúng hợp đồng** script: đảo hai key có thể làm Redis trừ một reservation hoặc báo lỗi, không có hệ thống kiểu tĩnh nào tự hiểu ý nghĩa `KEYS[1]`.

### 17.2. Không đưa dữ liệu nhạy cảm vào tên key tùy tiện

Tên key có thể xuất hiện trong metric, log, monitoring, ACL pattern hoặc công cụ quản trị. Nếu chứa email/điện thoại, PII có thể bị lộ ngoài ý muốn. Dùng định danh kỹ thuật đã chuẩn hóa và không log payload bí mật của `ARGV` khi ghi lỗi.

## 18. Thiết kế API có hợp đồng KEYS/ARGV rõ ràng

Một script production nên được mô tả giống một function API:

| Thành phần | Tên | Kiểu | Quy tắc |
| --- | --- | --- | --- |
| `KEYS[1]` | `stockKey` | Redis String key | Có sẵn, chứa integer tồn kho |
| `KEYS[2]` | `reservationKey` | Redis String key | Cùng slot với stock, unique theo request |
| `ARGV[1]` | `quantity` | Số nguyên dương | 1..1.000.000 theo ví dụ |
| `ARGV[2]` | `requestId` | Chuỗi non-empty | Idempotency key do backend quản lý |
| `ARGV[3]` | `ttlSeconds` | Số nguyên dương | 1..86.400 theo ví dụ |
| `return` | `status` | Số nguyên | 1 success, 2 already, 0 insufficient, -1 missing |

### 18.1. Version hóa script và contract

Khi thay đổi thứ tự key hoặc thêm tham số, hãy thay đổi version contract cùng với code client:

```text
reserveStockV1:
  KEYS[1] = stock
  KEYS[2] = reservation
  ARGV[1] = quantity
  ARGV[2] = requestId
  ARGV[3] = ttl

reserveStockV2:
  ...
```

Không thay script server trước rồi mới đổi Java client tùy tiện, vì trong rolling deployment các pod phiên bản cũ và mới có thể cùng chạy. Redis Functions cũng cần quy trình quản lý library/function names và khả năng tương thích khi nâng cấp.

### 18.2. Khi nào nên dùng Lua?

| Nhu cầu | Lựa chọn |
| --- | --- |
| Chỉ tăng bộ đếm | `INCR`/`INCRBY` trực tiếp |
| Chỉ ghi key nếu chưa tồn tại | `SET key value NX` trực tiếp |
| Đặt value kèm TTL nguyên tử | `SET key value EX seconds` trực tiếp |
| Kiểm tra điều kiện trong một key rồi sửa key đó | Lua/Function hoặc lệnh core đặc thù |
| Kiểm tra và sửa nhiều key cùng slot | Lua/Function, có kiểm soát lỗi và giới hạn |
| Giao dịch nhiều key khác slot hoặc nhiều hệ thống | Không dùng một Lua script đơn lẻ; kiến trúc phối hợp |
| Workflow dài nhiều phút | State machine/queue/saga; không giữ script chạy |

**Nguyên tắc:** nếu Redis đã có một lệnh nguyên tử thỏa yêu cầu, thường nên dùng lệnh đó thay vì viết script dài, khó kiểm thử và tốn thời gian Redis event loop.

## 19. Lab thực hành KEYS/ARGV (chỉ Redis test)

Lab sử dụng tiền tố `lab:lua:003:`; chỉ chạy trên Redis thử nghiệm được phép. Các lệnh `DEL` chỉ làm sạch những key lab do bài thực hành tạo.

### Bài A — Khảo sát KEYS và ARGV

```bash
redis-cli EVAL "return {#KEYS, #ARGV, KEYS[1], ARGV[1]}" 1 lab:lua:003:k1 hello
redis-cli EVAL "return {#KEYS, #ARGV, ARGV[1], ARGV[2]}" 0 lab:lua:003:k1 hello
```

Giải thích vì sao cùng `lab:lua:003:k1` ở lệnh đầu là `KEYS[1]` nhưng ở lệnh thứ hai là `ARGV[1]`.

### Bài B — GET theo KEYS

```bash
redis-cli SET lab:lua:003:message "hello redis"
redis-cli EVAL "return redis.call('GET', KEYS[1])" 1 lab:lua:003:message
```

Đổi `numkeys=0` mà vẫn dùng `KEYS[1]` trong Lua; quan sát lỗi và giải thích cách sửa đúng, không đưa key vào `ARGV` rồi dùng làm key.

### Bài C — HSET với field/value là ARGV

```bash
redis-cli DEL lab:lua:003:profile
redis-cli EVAL "redis.call('HSET', KEYS[1], ARGV[1], ARGV[2]); return redis.call('HGET', KEYS[1], ARGV[1])" 1 lab:lua:003:profile displayName Lan
redis-cli HGETALL lab:lua:003:profile
```

Chỉ có **một Redis key** là `profile`. `displayName` là tên Hash field, không cần khai báo như một key.

### Bài D — SET với EX qua ARGV

```bash
redis-cli EVAL "return redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2])" 1 lab:lua:003:ttl-key active 30
redis-cli GET lab:lua:003:ttl-key
redis-cli TTL lab:lua:003:ttl-key
```

Giải thích vì sao `30` là `ARGV[2]`, không phải một Redis key thứ hai.

### Bài E — Kiểm tra hai key có cùng slot

Trên Redis Cluster:

```bash
redis-cli CLUSTER KEYSLOT 'stock:{tenant42:sku42}'
redis-cli CLUSTER KEYSLOT 'reservation:{tenant42:sku42}:req123'
```

So sánh với hai key không có hash tag. Giải thích vì sao mỗi key nằm trong đúng danh sách `KEYS` vẫn **chưa đủ** nếu chúng thuộc hai slot khác nhau.

### Bài F — Script kiểm tra tồn kho

```bash
redis-cli SET lab:lua:003:stock 5
redis-cli EVAL "local n=tonumber(ARGV[1]); if not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid n') end; local v=tonumber(redis.call('GET',KEYS[1]) or '0'); if v<n then return 0 end; redis.call('DECRBY',KEYS[1],n); return 1" 1 lab:lua:003:stock 2
redis-cli GET lab:lua:003:stock
```

Kỳ vọng: script trả `1`, tồn kho còn `3`. Gọi lại với `n=4`: script trả `0`, tồn kho vẫn `3`. Nêu lý do tính nguyên tử khác hai request `GET`/`DECRBY` từ client.

### Bài G — Xử lý lỗi trước và sau ghi

Trên key lab:

```bash
redis-cli DEL lab:lua:003:error
redis-cli EVAL "redis.call('SET', KEYS[1], 'written'); return redis.call('LPUSH', KEYS[1], 'x')" 1 lab:lua:003:error
redis-cli GET lab:lua:003:error
```

Lệnh `LPUSH` lỗi `WRONGTYPE` nhưng `GET` vẫn thấy `written`. Hãy giải thích vì sao **script nguyên tử không tự rollback khi lỗi runtime**.

### Bài H — EVALSHA và NOSCRIPT

```bash
redis-cli SCRIPT LOAD "return redis.call('GET', KEYS[1])"
```

Ghi SHA trả về. Sau đó dùng `EVALSHA sha 1 lab:lua:003:message`. Hãy giải thích vì sao SHA có thể không còn trong cache sau thay đổi phiên bản, restart hoặc failover, và tại sao client cần fallback.

### Bài I — Đọc hợp đồng keys/args của Function

Giả sử thư viện `stocklib` ở mục 13 đã được nạp:

```bash
redis-cli SET 'stock:{tenant42:sku42}' 8
redis-cli FCALL stock_take_if_enough 1 'stock:{tenant42:sku42}' 3
redis-cli GET 'stock:{tenant42:sku42}'
```

Giải thích vì sao handler dùng `keys[1]`/`args[1]`, không phải `ARGV[1]` global từ `EVAL`. Nếu function chưa được đăng ký, việc gọi có thể báo lỗi “function not found”; cần nạp library bằng quy trình được cấp quyền.

### Bài J — Dọn các key lab

Chỉ dọn key lab đã tạo và xác minh đang dùng trên môi trường test:

```bash
redis-cli DEL lab:lua:003:greeting lab:lua:003:message lab:lua:003:profile lab:lua:003:notice lab:lua:003:ttl-key lab:lua:003:stock lab:lua:003:error
```

Không dùng `SCRIPT FLUSH`, `FUNCTION FLUSH`, `FLUSHDB` hoặc `FLUSHALL` chỉ để dọn vài key trong một Redis dùng chung: chúng có thể tác động tới ứng dụng khác.

## 20. Hiểu nhầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “KEYS là câu lệnh liệt kê mọi Redis key.” | `KEYS` ở đây là **mảng input Lua**; khác lệnh `KEYS pattern` |
| “KEYS[0] là key đầu tiên vì Java dùng chỉ số 0.” | Lua dùng chỉ số **1** |
| “numkeys là số lượng tất cả đối số.” | Chỉ đếm các **Redis key names** |
| “ARGV[1] có thể dùng trực tiếp làm tên key.” | Redis yêu cầu key truy cập được khai báo trong KEYS |
| “Script được phép nối userId để tạo mọi key tùy ý.” | Không được dựa vào tên key lập trình/khám phá thay vì khai báo |
| “Tên Hash field phải đưa vào KEYS.” | Hash field là dữ liệu; thường nằm ở ARGV |
| “ARGV[1]='false' tự thành Lua false.” | Chuỗi `'false'` vẫn truthy |
| “ARGV[1]='12' tự động là số 12.” | Cần chuyển kiểu có kiểm tra |
| “Một script có KEYS[1], KEYS[2] sẽ chạy cross-slot.” | Trên Redis Cluster phải xét **same hash slot** |
| “Dùng hash tag cho toàn tenant lúc nào cũng tốt.” | Có thể gây **hot slot** |
| “redis.pcall tự rollback lỗi.” | Chỉ cho phép bắt/đọc reply lỗi |
| “Script báo lỗi nghĩa là mọi lệnh ghi trước đó bị undo.” | Không có rollback SQL tổng quát |
| “EVALSHA không cần numkeys.” | Vẫn cần numkeys, key list và args |
| “EVALSHA SHA được lưu bền vô thời hạn.” | Script cache có thể mất/evict |
| “FCALL nhận global KEYS/ARGV giống EVAL.” | Handler Lua Function nhận `keys, args` |
| “FCALL_RO dùng cho bất kỳ hàm nào.” | Chỉ cho chức năng read-only phù hợp |
| “Script dài không ảnh hưởng request khác.” | Script chiếm thời gian xử lý Redis, tăng latency |
| “Lua script bảo đảm fsync lên mọi replica.” | Durability/replication phải thiết kế riêng |
| “Client timeout nghĩa là script chưa chạy.” | Kết quả commit có thể không chắc chắn |
| “RedisScript trong Java tự xác thực tenant.” | Backend vẫn phải validate key/ACL và quyền |

## 21. Câu hỏi ôn tập và bài tập thiết kế

1. Phân biệt `KEYS` và `ARGV` trong Redis Lua. Vì sao Redis yêu cầu tách hai nhóm?
2. `EVAL "return {#KEYS,#ARGV}" 2 k1 k2 5 6 7` sẽ trả các số nào?
3. Vì sao `KEYS[0]` không phải Redis key đầu tiên trong Lua?
4. Tên Hash field `status` truyền qua `KEYS` hay `ARGV` khi script dùng `HSET key status value`?
5. Viết cú pháp `EVAL` nhận hai key `counterA`, `counterB` và một số `delta`; chúng ánh xạ vào `KEYS/ARGV` như thế nào?
6. Nếu một script lấy `userId` từ `ARGV` rồi tạo key `"user:" .. userId`, vấn đề gì có thể xảy ra ở Cluster?
7. Một script đọc key `KEYS[1]`, lấy giá trị là tên của một key khác, sau đó `GET` key đó. Nó vi phạm quy tắc nào?
8. Vì sao cần validate `#KEYS`/`#ARGV` ở đầu script?
9. `tonumber(ARGV[1])` trả `nil` trong trường hợp nào? Nếu quên kiểm tra sẽ gặp lỗi gì?
10. Một client gửi `ARGV[1]="false"`. Vì sao `if ARGV[1] then ...` có thể chạy nhánh ngoài dự kiến?
11. Viết một script `SET key value EX ttl`: key nào đưa vào KEYS, những giá trị nào thuộc ARGV?
12. Hai key `stock:{sku42}` và `reservation:{sku42}:r1` có điểm gì giúp chúng cùng slot? Khi nào vẫn nên kiểm tra `CLUSTER KEYSLOT`?
13. Khi nào nên dùng `redis.call` và khi nào dùng `redis.pcall`? Tại sao pcall không có rollback?
14. Một Lua script đã `DECRBY stock` rồi gặp lỗi khi `SET reservation`. Có thể khẳng định stock được phục hồi không?
15. `EVAL` và `EVALSHA` có khác nhau về cách truyền KEYS/ARGV hay không? `NOSCRIPT` nghĩa là gì?
16. Redis Functions nhận `keys, args` như thế nào? Phân biệt `FCALL` với `FCALL_RO`.
17. Trong Java Spring Data Redis, tham số `List<String> keys` đứng ở đâu và truyền quantity như thế nào để tạo `ARGV[1]`?
18. Nếu script chạy 30 giây và block Redis, hệ quả đến p99 latency là gì và nên sửa thiết kế như thế nào?
19. Client timeout sau gửi `EVAL` giảm tồn kho. Vì sao không được retry mù? Request ID hỗ trợ ra sao?
20. Thiết kế contract cho script gồm hai key và ba args để đặt giữ chỗ: nêu tên, kiểu, validation, TTL, response code, idempotency và giới hạn cluster.
21. Nếu vừa cần cập nhật Redis vừa cần commit SQL, vì sao không thể chỉ dùng EVAL để bảo đảm exactly-once xuyên hai hệ thống?

**Ghi nhớ:** Trong Redis Lua, `EVAL script numkeys key... arg...` phân chia danh sách đầu vào thành **`KEYS`** và **`ARGV`**; Lua đánh chỉ số từ **1**. **Mọi Redis key mà script/function truy cập phải được khai báo tường minh như một key argument**, không được suy tên key từ `ARGV`, nối chuỗi hoặc đọc tên key động từ dữ liệu. Field, member, score, TTL và giá trị nghiệp vụ là **args** khi chúng không phải Redis key. Trên Redis Cluster, các key của một lời gọi nguyên tử phải thỏa điều kiện **cùng hash slot** theo ràng buộc của cluster. `redis.call`/`redis.pcall` không tạo rollback sau lỗi; cần validate trước khi ghi, giữ script ngắn, quản lý idempotency và xác minh durability. Redis Functions tuân theo cùng nguyên tắc qua `keys, args`, còn Java client phải truyền danh sách key và tham số đúng hợp đồng.
