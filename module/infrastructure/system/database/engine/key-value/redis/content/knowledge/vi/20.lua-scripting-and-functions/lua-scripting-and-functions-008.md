# FUNCTION LOAD, FCALL và vòng đời thư viện

Redis không chỉ cung cấp các lệnh thao tác String, Hash, Set, Sorted Set và Streams. Với những nghiệp vụ cần kiểm tra điều kiện rồi cập nhật dữ liệu ngay tại máy chủ, Redis còn hỗ trợ **Lua scripting** và, từ **Redis 7.0**, **Redis Functions**. Một Function là đoạn logic được đăng ký trong một **thư viện** (*library*) do Redis quản lý; ứng dụng Java gọi hàm đã có bằng tên thay vì gửi lại toàn bộ mã nguồn mỗi lần.

Ba câu hỏi thiết kế quan trọng là: **thư viện được nạp và cập nhật như thế nào**, **client gọi hàm và truyền tên khóa ra sao**, và **chuyện gì xảy ra khi restart, failover hoặc deploy một phiên bản thư viện mới**? Bài học tập trung vào `FUNCTION LOAD`, `FCALL`, `FCALL_RO` cùng vòng đời thư viện: khám phá, kiểm thử, thay thế, sao lưu, phục hồi, xóa và vận hành.

Phạm vi nằm trong chương **Lua và Functions** của mô-đun Redis. Bài cũng liên hệ tới transaction, thiết kế khóa trên Redis Cluster, Java client và chẩn đoán hiệu năng: Function giúp giảm round-trip và thực thi logic được cô lập trên server, nhưng **không tự tạo rollback, idempotency hoặc bảo đảm bền vững tuyệt đối** cho một quy trình nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **`EVAL`/`SCRIPT LOAD`/`EVALSHA`** với **`FUNCTION LOAD`/`FCALL`**.
- Viết một library Lua hợp lệ với shebang `#!lua name=...` và `redis.register_function`.
- Gọi `FCALL function numkeys key... arg...`; hiểu hai bảng tham số `keys` và `args` trong callback.
- Khai hàm chỉ đọc bằng cờ `no-writes` rồi gọi bằng `FCALL_RO`.
- Dùng `FUNCTION LIST`, `FUNCTION STATS` và biết cách xử lý Function không tồn tại.
- Hiểu ý nghĩa và rủi ro của `FUNCTION LOAD REPLACE`, `FUNCTION DELETE`, `FUNCTION FLUSH`.
- Sử dụng `FUNCTION DUMP`/`FUNCTION RESTORE` đúng mục đích và phân biệt với `DUMP`/`RESTORE` của Redis key.
- Lên kế hoạch phát hành, rollback bằng **triển khai lại mã thư viện đã kiểm thử**, backup, startup và Redis Cluster.
- Nhận biết giới hạn khi function lỗi sau ghi, timeout, retry, khóa nhiều slot và code chạy lâu.

## 2. Vì sao Redis có Functions nếu đã có EVAL?

Trước Redis 7.0, ứng dụng có thể gửi Lua qua `EVAL` hoặc nạp vào **script cache** bằng `SCRIPT LOAD` rồi gọi `EVALSHA`. Cơ chế này hữu ích nhưng có chi phí quản lý: các ứng dụng phải biết nội dung script hoặc SHA1, xử lý script cache mất khi restart, failover hay `SCRIPT FLUSH`, và đảm bảo các phiên bản ứng dụng không gọi nhầm logic.

Redis Functions giải quyết bài toán **vòng đời mã logic phía máy chủ**: thư viện là đối tượng được Redis quản lý và được đưa vào các cơ chế persistence/replication của Redis, thay vì chỉ là script tạm trong cache.

| Tiêu chí | `EVAL` / `EVALSHA` | Redis Functions |
| --- | --- | --- |
| Phát hành mã | Client gửi script hoặc nạp script cache | Quản trị triển khai bằng `FUNCTION LOAD` |
| Định danh khi gọi | Mã nguồn hoặc SHA1 | **Tên hàm** đã đăng ký |
| Đơn vị tổ chức | Script đơn lẻ | **Library** chứa một hoặc nhiều hàm |
| Vòng đời qua restart | Script cache có thể mất, client phải nạp lại | Functions được lưu/nhân bản theo cơ chế của Redis |
| Cập nhật logic | Thay mã/SHA1 ở client và cache | `FUNCTION LOAD REPLACE` cho cả thư viện |
| Quản lý | `SCRIPT EXISTS`, `SCRIPT FLUSH`… | `FUNCTION LIST`, `FUNCTION STATS`, `FUNCTION DELETE`… |
| Cô lập khi chạy | Chạy trên server, không bị lệnh khác chen ngang | Tương tự |
| Tự rollback khi lỗi sau ghi | **Không** | **Không** |

**Không nhầm “persisted function” với “giao dịch đã fsync và không bao giờ mất”.** Redis vẫn phụ thuộc cấu hình RDB/AOF, replication và failover. Điều Functions cải thiện rõ nhất là khả năng **quản lý và triển khai mã server-side**.

### 2.1. Sơ đồ trách nhiệm

```mermaid
flowchart LR
    A["Repository ứng dụng / mã Lua"] -->|"Deployment: FUNCTION LOAD"| B["Redis function library"]
    B --> C["Hàm quota_consume_v1"]
    B --> D["Hàm quota_read_v1"]
    E["Java API"] -->|"FCALL"| C
    E -->|"FCALL_RO"| D
    C -->|"GET / DECRBY"| F["Redis String quota"]
    D -->|"GET"| F
    B -.->|"Persistence / replication"| G["AOF / RDB / replica"]
```

Ứng dụng phải quản lý **source code** của library như một artifact triển khai: version trong Git, kiểm thử, review, theo dõi ai đã nạp bản nào. Redis lưu library đang chạy; Redis không tự giải quyết chiến lược phê duyệt hoặc rollout của tổ chức.

## 3. Khái niệm library, function và phạm vi tên

Một **library** có một tên, một engine và mã nguồn chứa ít nhất một lần đăng ký hàm. Với Redis Functions thông dụng, engine hiện được hỗ trợ là **`lua`**.

Ví dụ cấu trúc logic:

```text
Redis server
  └─ Library: quota_lib_v1
       ├─ Function: quota_consume_v1  (được phép ghi)
       └─ Function: quota_read_v1     (chỉ đọc)

Application
  ├─ FCALL quota_consume_v1 ...
  └─ FCALL_RO quota_read_v1 ...
```

**Tên library không phải tên function.** `FUNCTION LOAD` trả về tên thư viện; `FCALL` nhận **tên function đã được đăng ký**, không truyền tên thư viện rồi mới chọn hàm. Tên các function phải duy nhất ở phạm vi Redis Function registry liên quan; không thể đặt một function cùng tên trong hai thư viện khác nhau rồi mong `FCALL` tự phân giải.

Các lựa chọn đặt tên:

- Library `quota_lib_v1`: artifact chứa logic một nhóm nghiệp vụ.
- Function `quota_consume_v1` và `quota_read_v1`: API ổn định để client gọi.
- Đặt version trong tên nếu cần chạy song song các API không tương thích.
- Không đưa tên hàm bí mật hoặc phụ thuộc vào thứ tự load để phân biệt các hàm trùng tên.

Khi một library được thay thế, tất cả các hàm thuộc library đó được cập nhật theo mã của thư viện mới; đây **không** phải cơ chế cập nhật riêng từng hàm mà giữ nguyên phần còn lại tự động.

## 4. FUNCTION LOAD: cú pháp và điều kiện hợp lệ

### 4.1. Cú pháp

```redis
FUNCTION LOAD [REPLACE] function-code
```

Đây là lệnh Redis **7.0 trở lên**. `function-code` là toàn bộ mã thư viện, bắt đầu bằng một dòng khai báo (*shebang*):

```lua
#!lua name=my_library
redis.register_function("hello_v1", function(keys, args)
    return "hello"
end)
```

Đặc điểm:

1. **Dòng đầu** phải khai báo engine và tên library bằng `#!lua name=...`.
2. Thư viện cần **ít nhất một** hàm được đăng ký bằng `redis.register_function`.
3. Redis biên dịch/nạp mã nguồn khi `FUNCTION LOAD` chạy.
4. Khi thành công, `FUNCTION LOAD` trả **tên library**, ví dụ `my_library`.
5. Nếu library cùng tên đã tồn tại mà không có `REPLACE`, lệnh báo lỗi.
6. Nếu một function trùng tên với function thuộc thư viện khác, nạp có thể thất bại **ngay cả khi dùng `REPLACE`**.
7. Nếu mã lỗi cú pháp, engine không hỗ trợ hoặc không đăng ký function nào, Redis từ chối nạp library.

Ví dụ thư viện rỗng:

```redis
FUNCTION LOAD "#!lua name=empty_lib"
```

Sẽ thất bại vì không có function được đăng ký. Điều này không giống tạo một thư viện rỗng để thêm function sau: Redis Functions được triển khai **theo cả thư viện**.

### 4.2. Hai cách gọi redis.register_function

Dạng ngắn:

```lua
redis.register_function("ping_v1", function(keys, args)
    return "pong"
end)
```

Dạng khai báo có tên, mô tả và cờ:

```lua
redis.register_function{
    function_name = "ping_read_v1",
    callback = function(keys, args)
        return "pong"
    end,
    flags = { "no-writes" },
    description = "Tra ve pong, khong ghi du lieu"
}
```

Dạng thứ hai cần thiết khi muốn đăng ký hàm **chỉ đọc** để gọi qua `FCALL_RO`. `description` giúp quản lý/truy vết library trong `FUNCTION LIST`.

## 5. Thư viện ví dụ đầy đủ: giới hạn lượt sử dụng

Giả sử một tenant có số lượt gọi API còn lại trong Redis String. Hai chức năng cần có:

- `quota_consume_v1`: trừ một lượng lượt nếu còn đủ, không cho số âm.
- `quota_read_v1`: đọc số lượt còn lại mà không ghi.

Thiết kế một thư viện `quota_lib_v1` như sau. Trong dự án thật, lưu nội dung **đầy đủ và nguyên vẹn** trong file nguồn `quota_lib_v1.lua` được quản lý qua version control.

```lua
#!lua name=quota_lib_v1

local MAX_QUOTA = 1000000000
local MAX_CONSUME = 1000000

local function positive_integer(raw)
    local n = tonumber(raw)
    if not n or n ~= math.floor(n)
       or n <= 0 or n > MAX_CONSUME then
        return nil
    end
    return n
end

local function quota_consume(keys, args)
    if #keys ~= 1 or #args ~= 1 then
        return redis.error_reply("expected 1 key and 1 amount")
    end

    local amount = positive_integer(args[1])
    if not amount then
        return redis.error_reply("amount must be a positive integer")
    end

    -- Chi GET, chua co bat ky ghi nao.
    local raw = redis.call("GET", keys[1])
    if not raw then
        return redis.error_reply("quota key missing")
    end

    local current = tonumber(raw)
    if not current or current ~= math.floor(current)
       or current < 0 or current > MAX_QUOTA then
        return redis.error_reply("quota is not a valid integer")
    end

    if current < amount then
        -- 0 = tu choi tru, giu nguyen quota.
        return {0, current}
    end

    -- Bat dau ghi chi sau khi duoc kiem tra.
    local updated = redis.call(
        "DECRBY", keys[1], tostring(amount))
    -- 1 = tru thanh cong.
    return {1, updated}
end

local function quota_read(keys, args)
    if #keys ~= 1 or #args ~= 0 then
        return redis.error_reply("expected 1 key, no arguments")
    end
    return redis.call("GET", keys[1])
end

redis.register_function{
    function_name = "quota_consume_v1",
    callback = quota_consume,
    description = "Tru luot su dung neu con du quota"
}

redis.register_function{
    function_name = "quota_read_v1",
    callback = quota_read,
    flags = { "no-writes" },
    description = "Doc quota hien tai"
}
```

### 5.1. Vì sao ví dụ kiểm tra trước khi ghi?

Một function Redis chạy không bị lệnh từ client khác chen ngang, nhưng **không có rollback tự động khi lỗi runtime sau khi đã ghi**. Ví dụ này chỉ ghi **một lệnh `DECRBY`** sau khi kiểm tra số key, số đối số, miền số nguyên, trạng thái khóa và số dư.

Giới hạn điểm từ 0 đến 1 tỷ là **giả định nghiệp vụ của ví dụ**, tránh việc tính toán bằng Lua number trên các số nguyên rất lớn ngoài miền chính xác. Không tái sử dụng giới hạn này cho tiền, bộ đếm 64-bit lớn hoặc số điểm tích lũy không giới hạn mà thiếu thiết kế số học riêng.

### 5.2. Nạp mã qua redis-cli

Với một shell hỗ trợ `<` và một file mã UTF-8 `quota_lib_v1.lua` chứa toàn bộ ví dụ:

```bash
redis-cli -x FUNCTION LOAD < quota_lib_v1.lua
```

`-x` khiến `redis-cli` đọc nội dung từ **standard input** và gửi như đối số cuối của lệnh. Kết quả khi thành công là:

```text
"quota_lib_v1"
```

Trên Windows PowerShell, cú pháp redirection và cách xử lý byte/encoding khác shell POSIX; có thể dùng API `FUNCTION LOAD` của Redis client hoặc một quy trình triển khai hỗ trợ gửi **toàn bộ nội dung file**. Đừng copy riêng vài dòng `redis.register_function` mà bỏ dòng shebang.

**Lưu ý vận hành:** `FUNCTION LOAD` là hành động triển khai, thường thực hiện bởi pipeline quản trị với ACL phù hợp, **không** phải một bước nên thực thi lặp lại trong từng request API Java.

### 5.3. Kiểm tra thư viện đã được nạp

```redis
FUNCTION LIST LIBRARYNAME quota_lib_v1
```

Lệnh trả metadata của thư viện và danh sách các function đã đăng ký. Khi cần kiểm tra mã đã nạp:

```redis
FUNCTION LIST LIBRARYNAME quota_lib_v1 WITHCODE
```

`WITHCODE` đưa mã nguồn vào phản hồi, nên chỉ sử dụng với người vận hành có quyền và kênh ghi log phù hợp. Nếu file mã chứa thông tin bí mật (điều nên tránh), việc trả source qua `WITHCODE` có thể làm lộ thông tin đó.

## 6. FCALL: gọi tên function, không gửi mã Lua

Cú pháp:

```redis
FCALL function numkeys [key [key ...]] [arg [arg ...]]
```

Ví dụ sau giả sử thư viện đã được nạp:

```redis
SET demo:fn:{tenant42}:quota 10
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 3
GET demo:fn:{tenant42}:quota
```

Kết quả mong đợi:

```text
SET   -> OK
FCALL -> [1, 7]
GET   -> "7"
```

Trong ví dụ:

- `quota_consume_v1`: tên **function**, không phải tên library.
- `1`: số lượng **Redis key** truyền cho function.
- `demo:fn:{tenant42}:quota`: tên key trong bảng `keys`.
- `3`: đối số thông thường trong bảng `args`, là số lượt cần trừ.
- `{tenant42}`: Redis Cluster **hash tag** trong tên key, không phải một tham số Lua.

Sau lần gọi đầu, thử:

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 20
```

Hàm trả `[0, 7]` và không trừ vì quota chỉ còn 7. Nếu gửi amount `0` hoặc chuỗi không phải số nguyên, hàm trả Redis error theo validation.

### 6.1. numkeys không phải “số đối số”

So sánh:

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 3
FCALL quota_consume_v1 0 demo:fn:{tenant42}:quota 3
```

Lệnh đầu có `numkeys=1`, nên:

```text
keys[1] = "demo:fn:{tenant42}:quota"
args[1] = "3"
```

Lệnh thứ hai khai `numkeys=0`, nên tất cả giá trị còn lại trở thành **đối số thường**:

```text
keys    = {}
args[1] = "demo:fn:{tenant42}:quota"
args[2] = "3"
```

Hàm ví dụ sẽ từ chối vì cần đúng một key và một arg. Đừng cố xây tên key bên trong callback từ một string nằm trong `args`: Redis yêu cầu **mọi key mà function truy cập phải được khai báo tường minh như key argument**, đặc biệt quan trọng trong Redis Cluster.

### 6.2. Hàm có nhiều key

Ví dụ một function chuyển số dư hai key có dạng gọi:

```redis
FCALL transfer_v1 2 account:{tenant42}:A account:{tenant42}:B 30
```

Trong callback tương ứng:

```text
keys[1] = "account:{tenant42}:A"
keys[2] = "account:{tenant42}:B"
args[1] = "30"
```

Đây chỉ là **ví dụ cú pháp gọi** `transfer_v1`, chưa phải một function đã được đăng ký ở thư viện phía trên. Không thực thi lệnh này nếu chưa có function tương ứng. Khi chạy trên Redis Cluster, các key liên quan phải tuân thủ yêu cầu **cùng hash slot**; ở đây hash tag giống nhau để minh họa.

### 6.3. Function nhận Lua tables, không phải globals KEYS/ARGV của EVAL

Với `EVAL`, mã Lua thường dùng biến toàn cục `KEYS` và `ARGV`. Trong Redis Functions, **callback được gọi với hai tham số**:

```lua
local function example(keys, args)
    return redis.call("GET", keys[1])
end
```

Nếu copy code `EVAL` vào library rồi vẫn tham chiếu `KEYS[1]` hoặc `ARGV[1]` bên trong callback, phải kiểm tra và chuyển sang `keys[1]`/`args[1]`. Không mặc định những globals của EVAL sẽ được tự ánh xạ đúng trong callback.

## 7. FCALL_RO: gọi function chỉ đọc

Để một function chạy qua `FCALL_RO`, function cần khai cờ **`no-writes`** khi đăng ký và chỉ thực hiện những lệnh được phép đọc:

```lua
redis.register_function{
    function_name = "quota_read_v1",
    callback = quota_read,
    flags = { "no-writes" }
}
```

Gọi:

```redis
FCALL_RO quota_read_v1 1 demo:fn:{tenant42}:quota
```

Nếu quota còn 7, phản hồi là chuỗi `"7"` do `GET` trả. Hàm chỉ đọc này còn có thể được gọi bằng `FCALL`, nhưng `FCALL_RO` thể hiện rõ ý định của ứng dụng và cho phép truy vấn trên replica chỉ đọc ở cấu hình phù hợp.

### 7.1. Cơ chế bảo vệ “no-writes”

- Function **không có** `no-writes` mặc định được coi là có khả năng ghi, nên không được gọi bằng `FCALL_RO`.
- Function **có** `no-writes` không được phép thực hiện các lệnh thay đổi dữ liệu trong quá trình thực thi.
- `FCALL_RO` không tự biến một function có ghi thành read-only; phải thay thiết kế và cờ đăng ký.
- Khi đọc từ replica, có thể quan sát dữ liệu **chậm hơn primary** do replication lag; “read-only” không đồng nghĩa “strongly consistent”.

Thử gọi sai:

```redis
FCALL_RO quota_consume_v1 1 demo:fn:{tenant42}:quota 1
```

Redis từ chối vì `quota_consume_v1` không khai `no-writes`. Không nên lách cơ chế này bằng cách khai `no-writes` cho một hàm thực ra có tác dụng ghi.

### 7.2. Những flag khác

Redis hỗ trợ một số **script/function flags** như `no-writes`, `allow-stale`, `allow-oom`, `no-cluster` và các tùy chọn liên quan tới cluster theo phiên bản. Không bật flag chỉ dựa trên tên: mỗi flag ảnh hưởng đến các kiểm tra an toàn của server và có thể không phù hợp với workload.

Đối với bài học này, `no-writes` là flag cần nắm chắc. Với script cần chạy trên replica mất kết nối primary hoặc khi Redis đang thiếu bộ nhớ, hãy đọc tài liệu flags và đánh giá hệ quả nhất quán/khả năng ghi riêng; không mặc định mọi function phải dùng cùng một bộ flag.

## 8. Kiểu phản hồi và cách xử lý lỗi khi FCALL

Kết quả `FCALL` phụ thuộc vào **giá trị Lua callback trả về** và cách Redis chuyển về RESP. Các ví dụ thường gặp:

| Lua trả về | Kết quả Redis điển hình | Lưu ý |
| --- | --- | --- |
| `return "hello"` | String | Đọc theo encoding client |
| `return 7` | Integer | Phù hợp bộ đếm trong miền số được hỗ trợ |
| `return {1, 7}` | Array hai phần tử | Client cần giữ thứ tự |
| `return redis.call("GET", key)` | String hoặc null khi key thiếu | Không ép null thành 0 một cách tùy tiện |
| `return redis.error_reply("message")` | Redis error | Phân biệt validation error và lỗi hạ tầng |

Một function được nạp và có tên đúng vẫn có thể **thất bại khi gọi**:

- Đối số thiếu hoặc sai kiểu, ví dụ amount không phải số nguyên.
- Key có Redis type không như mong đợi.
- ACL người gọi không cho phép lệnh/key mà function cần truy cập.
- Function chứa bug hoặc gọi Redis command sai tham số.
- Server có lỗi I/O, hết bộ nhớ, timeout hoặc failover.
- Client gọi function chưa được load ở node đang xử lý.

Một callback trả `{0, current}` trong ví dụ quota là **kết quả nghiệp vụ bị từ chối**, không phải lỗi Redis. Caller phải phân biệt ba trạng thái: **áp dụng thành công**, **không thỏa điều kiện nghiệp vụ**, **không thể xác định do lỗi hạ tầng**.

### 8.1. Mất response không có nghĩa lệnh chưa chạy

Nếu `FCALL quota_consume_v1 ... 3` đã giảm quota từ 10 xuống 7 nhưng response bị mất, client retry có thể giảm tiếp từ 7 xuống 4. Cả hai lần đều nguyên tử và đúng theo nội dung function, nhưng request nghiệp vụ bị tính **hai lần**.

`FCALL` không tự cung cấp “exactly once”. Với tính phí, tích điểm, phát hành voucher hoặc giới hạn nghiêm ngặt, cần một **request ID cố định** và cơ chế chống xử lý trùng/ledger phù hợp. Việc nạp library bền vững không giải quyết replay của một lời gọi.

## 9. Ý nghĩa tính nguyên tử và giới hạn rollback

Redis chạy một function trên server sao cho những lệnh của client khác **không chen ngang** trong lúc callback đang thực thi. Ví dụ, function đọc quota và trừ khi đủ có thể giữ bất biến “không trừ xuống âm vì hai client cùng đọc 7” mà không phải làm `GET` và `DECRBY` thành hai round-trip rời rạc.

Nhưng nếu một function ghi thành công rồi gặp lỗi runtime ở lệnh sau, Redis **không tự hoàn tác ghi trước**. Đây là tính chất tương tự Lua `EVAL` và giao dịch `MULTI`/`EXEC`.

### 9.1. Minh họa lỗi sau ghi

Một function **cố tình lỗi** để học trong Redis thử nghiệm:

```lua
#!lua name=partial_demo_lib
redis.register_function("partial_demo_v1", function(keys, args)
    redis.call("SET", keys[1], "hello")
    -- LPUSH tren String se WRONGTYPE.
    return redis.call("LPUSH", keys[1], "item")
end)
```

Sau khi nạp library ví dụ trên:

```redis
DEL demo:fn:partial
FCALL partial_demo_v1 1 demo:fn:partial
GET demo:fn:partial
```

`FCALL` báo `WRONGTYPE` nhưng `GET` sau đó trả `"hello"`: `SET` đã thực thi và không tự rollback. **Đừng triển khai function nghiệp vụ mà mặc định mọi exception sẽ đưa dữ liệu về trước khi gọi.**

### 9.2. Cách giảm rủi ro partial write

1. Xác thực số lượng keys/args và kiểu/miền giá trị đầu vào.
2. Đọc tất cả key cần thiết, kiểm tra Redis type và điều kiện trước khi ghi.
3. Kiểm tra quy tắc min/max, overflow, khóa thiếu và TTL trước những lệnh ghi.
4. Khi cần nhiều ghi, giảm xác suất lỗi runtime còn lại bằng một thiết kế rõ ràng và kiểm thử lỗi giả lập.
5. Chuẩn bị idempotency/đối soát nếu Redis hỏng hoặc client không biết kết quả.

Việc kiểm tra trước ghi **giảm rủi ro**, không hứa sẽ biến Lua thành transaction có undo log hoặc thành cơ chế transaction phân tán với database khác.

## 10. FUNCTION LOAD REPLACE và vòng đời cập nhật thư viện

Một thư viện đã được triển khai có thể cần sửa bug hoặc bổ sung function mới. Redis không hỗ trợ sửa một function riêng lẻ bằng cách gửi thêm vài dòng vào library đang tồn tại. Đơn vị quản lý là **toàn bộ library**.

```redis
FUNCTION LOAD REPLACE function-code
```

`REPLACE` yêu cầu Redis thay thế thư viện **có cùng tên** bằng nội dung mới. Nếu mã mới thiếu function đã có ở mã cũ, client gọi function bị loại khỏi registry có thể gặp lỗi **function không tồn tại**. Nếu mã mới thay đổi cách diễn giải các tham số dưới cùng tên function, client phiên bản cũ có thể nhận kết quả sai nghiệp vụ.

### 10.1. Ví dụ thay đổi quota

Giả sử `quota_lib_v1` ban đầu có:

```text
quota_consume_v1(keys, args)
quota_read_v1(keys, args)
```

Team muốn bổ sung hàm `quota_reset_v1`. File được dùng với `FUNCTION LOAD REPLACE` cần đăng ký **cả ba hàm**:

```lua
#!lua name=quota_lib_v1

-- Phần định nghĩa quota_consume_v1, quota_read_v1
-- phải được giữ với đầy đủ nội dung và hợp đồng tương thích.

-- Minh họa chữ ký hàm mới, không phải toàn bộ file triển khai:
local function quota_reset(keys, args)
    -- Validation và cập nhật thực tế do phiên bản sản xuất định nghĩa.
    return redis.error_reply("not implemented")
end

redis.register_function("quota_reset_v1", quota_reset)
```

**Đoạn code này chỉ minh họa yêu cầu quản lý phiên bản**, không được dùng nguyên văn để `REPLACE` thư viện đang chạy: nó **không khai lại** hai hàm cũ và hàm mới chưa được triển khai. Với deploy thực, build artifact phải chứa toàn bộ mã đã review và test.

### 10.2. REPLACE không phải migration dữ liệu

`FUNCTION LOAD REPLACE` thay mã trong registry; nó không tự:

- Chuyển kiểu các Redis key từ String sang Hash.
- Di chuyển field cũ sang field mới.
- Xử lý các request Java đang sử dụng hợp đồng tham số cũ.
- Chạy bù các giao dịch thất bại.
- Xác thực toàn bộ dữ liệu hiện có vẫn phù hợp schema mới.

Nếu thay đổi format dữ liệu, phải thiết kế migration riêng, tương thích đọc/ghi trong thời gian chuyển đổi và cơ chế rollback có thể kiểm chứng.

### 10.3. Cùng tên thư viện hay version song song?

| Chiến lược | Ưu điểm | Rủi ro |
| --- | --- | --- |
| `FUNCTION LOAD REPLACE` cùng library | Ít đổi tên; phù hợp sửa tương thích | Toàn bộ client thấy phiên bản mới; lỗi tương thích ảnh hưởng rộng |
| Tạo `quota_lib_v2` với function `quota_consume_v2` | Cho phép chạy v1/v2 song song để chuyển traffic | Tốn công quản lý hai API và dữ liệu tương thích |
| Xóa v1 rồi nạp v2 | Đơn giản về số thư viện | Có thời gian function không tồn tại, rủi ro dữ liệu/gián đoạn |

**Không đăng ký cùng tên function trong hai thư viện khác nhau** để cố chạy song song: Redis yêu cầu tên function không trùng trong registry. Nếu version song song, hãy đặt tên function mới không trùng, như `quota_consume_v2`.

## 11. FUNCTION LIST và FUNCTION STATS: biết đang chạy mã nào

### 11.1. FUNCTION LIST

```redis
FUNCTION LIST
FUNCTION LIST LIBRARYNAME quota_lib_v1
FUNCTION LIST LIBRARYNAME "quota_*"
FUNCTION LIST LIBRARYNAME quota_lib_v1 WITHCODE
```

Ý nghĩa:

- `FUNCTION LIST`: liệt kê thư viện/function đã load.
- `LIBRARYNAME pattern`: lọc library theo mẫu tên.
- `WITHCODE`: trả cả mã nguồn thư viện.

Metadata thường có:

| Trường | Nội dung |
| --- | --- |
| `library_name` | Tên thư viện |
| `engine` | Engine, thông thường là `LUA` |
| `functions` | Danh sách tên, mô tả và flags |
| `library_code` | Mã nguồn khi dùng `WITHCODE` |

`FUNCTION LIST` hữu ích trước và sau triển khai để kiểm chứng **đúng library, đúng function, đúng flags**. Không coi “server có Lua” là đủ: Function cần được load và đăng ký trước khi Java gọi `FCALL`.

### 11.2. FUNCTION STATS

```redis
FUNCTION STATS
```

Lệnh trả thống kê về các engine và function đang chạy:

- `running_script`: thông tin function đang thực thi tại thời điểm truy vấn, hoặc null khi không có.
- `engines`: thống kê theo engine như số library và function.
- Khi có function đang chạy, thông tin có thể gồm tên, lệnh gọi và thời gian chạy `duration_ms`.

`FUNCTION STATS` **không phải lịch sử tất cả lời gọi FCALL** và không thay thế metric latency hoặc log ứng dụng. Với các function quá ngắn, nhiều lần kiểm tra `FUNCTION STATS` có thể chỉ thấy trạng thái không có function đang chạy; đó không phải lỗi.

### 11.3. Khi function không được tìm thấy

Nếu:

```redis
FCALL quota_consume_v2 1 demo:fn:{tenant42}:quota 1
```

trong khi chỉ có `quota_consume_v1`, Redis báo không tìm thấy function tương ứng. Quy trình xử lý:

1. Xem `FUNCTION LIST` trên Redis **node mà client đang kết nối**.
2. Xác minh tên function/version đã được phát hành.
3. Kiểm tra startup, failover, nhầm môi trường hoặc deployment Cluster chưa đủ node.
4. Nếu cần, **triển khai thư viện đúng quy trình** trước khi mở traffic.

Không giải quyết lỗi missing function bằng cách để mỗi request API tự `FUNCTION LOAD REPLACE`: hành vi đó tạo race về version, tốn chi phí và đòi quyền quản trị không cần thiết.

## 12. FUNCTION DELETE và FUNCTION FLUSH: hai mức độ nguy hiểm khác nhau

### 12.1. FUNCTION DELETE

```redis
FUNCTION DELETE quota_lib_v1
```

Lệnh xóa **một thư viện cùng mọi function thuộc nó**. Nó **không có mục đích xóa các Redis key dữ liệu** mà những function đó từng truy cập.

Sau khi xóa `quota_lib_v1`:

- `FCALL quota_consume_v1 ...` sẽ thất bại vì function đã bị gỡ.
- `GET demo:fn:{tenant42}:quota` vẫn có thể đọc key dữ liệu như trước.
- Các Java client còn gọi function cũ sẽ bị ảnh hưởng ngay khi chúng gửi lời gọi sau.

Trước khi DELETE, xác nhận không còn phiên bản ứng dụng nào phụ thuộc library đó, và có artifact cần thiết nếu phải phục hồi.

### 12.2. FUNCTION FLUSH

```redis
FUNCTION FLUSH
FUNCTION FLUSH SYNC
FUNCTION FLUSH ASYNC
```

`FUNCTION FLUSH` xóa **tất cả thư viện và tất cả function** trên Redis instance áp dụng lệnh. `SYNC`/`ASYNC` kiểm soát cách dọn dữ liệu thư viện theo cơ chế hỗ trợ; chúng không giới hạn phạm vi chỉ còn một library.

| Lệnh | Phạm vi | Khi nào cân nhắc |
| --- | --- | --- |
| `FUNCTION DELETE quota_lib_v1` | Một library | Gỡ bản hết dùng đã được xác minh |
| `FUNCTION FLUSH` | **Toàn bộ libraries** | Môi trường cô lập hoặc thủ tục vận hành đặc biệt |
| `SCRIPT FLUSH` | Script cache của EVAL/EVALSHA | Không thay thế `FUNCTION FLUSH` |

**Không dùng `FUNCTION FLUSH` để sửa lỗi một library không tồn tại**, nhất là Redis dùng chung nhiều service. Hệ quả là các ứng dụng khác cũng mất function và hàng loạt `FCALL` có thể thất bại.

### 12.3. FUNCTION KILL là gì?

```redis
FUNCTION KILL
```

Lệnh này dùng để cố dừng một function đang chạy, nhưng Redis chỉ cho dừng an toàn khi function **chưa thay đổi dataset** trong lần thực thi hiện tại. Nếu function đã có write, Redis không thể dùng `FUNCTION KILL` để rollback các ghi đó.

Khi function chạy lâu, cần:

1. Kiểm tra tình trạng qua `FUNCTION STATS` hoặc tín hiệu vận hành tương ứng.
2. Xác định function có thể đã ghi dữ liệu hay chưa.
3. Chỉ dùng `FUNCTION KILL` khi bảo đảm điều kiện được Redis cho phép.
4. Tránh các phương án cực đoan có thể phá mất dữ liệu (như tắt máy chủ không lưu) nếu không thuộc kế hoạch xử lý sự cố đã được phê duyệt.

**Khả năng KILL không phải lý do để viết function chạy hàng phút.** Function phải ngắn, không làm Redis server bị block lâu.

## 13. FUNCTION DUMP và FUNCTION RESTORE: sao lưu thư viện

Để quản lý hoặc di chuyển các function đã nạp, Redis có:

```redis
FUNCTION DUMP
FUNCTION RESTORE serialized-value [FLUSH | APPEND | REPLACE]
```

### 13.1. FUNCTION DUMP trả về gì?

`FUNCTION DUMP` trả **payload nhị phân đã serialize** của **các thư viện Functions**, không phải danh sách Redis key, không phải JSON và không phải một mảng tên function.

Hãy sử dụng Redis client hoặc công cụ backup có thể nhận dữ liệu **binary-safe**. Không copy output qua terminal text/clipboard rồi tin rằng mọi byte đã được giữ chính xác.

`FUNCTION DUMP` không thay thế backup dữ liệu Redis String/Hash/Stream. Ngược lại, bản sao dữ liệu Redis được restore ở môi trường mới cũng cần chắc chắn đúng function library để ứng dụng hoạt động.

### 13.2. Ba chính sách RESTORE

| Policy | Hành vi | Rủi ro |
| --- | --- | --- |
| `APPEND` (mặc định) | Thêm các thư viện vào registry đang có; lỗi nếu đụng tên | Cần bảo đảm không va chạm |
| `FLUSH` | Xóa toàn bộ libraries hiện có trước khi restore | Rất nguy hiểm trên Redis dùng chung |
| `REPLACE` | Thêm thư viện từ payload, thay những library trùng tên | Vẫn có giới hạn trùng tên function giữa thư viện |

Không nhầm `FUNCTION RESTORE` với:

```redis
RESTORE key ttl serialized-value
```

Lệnh `RESTORE` thông thường phục hồi **một Redis key** từ dữ liệu `DUMP`; `FUNCTION RESTORE` phục hồi **function libraries** từ dữ liệu `FUNCTION DUMP`. Hai định dạng/đích khác nhau.

### 13.3. Backup nào là nguồn đáng tin cậy?

Nên giữ ít nhất:

- Mã nguồn Lua có version, kiểm thử và release artifact.
- Danh sách library/function mong đợi theo môi trường.
- Cơ chế sao lưu RDB/AOF phù hợp yêu cầu khôi phục Redis.
- Nếu dùng `FUNCTION DUMP`, lưu payload binary an toàn và kiểm tra khả năng restore trên môi trường thử nghiệm.
- Quy trình triển khai lại toàn bộ library sau khi một Redis instance mới được dựng.

Không để khả năng khôi phục chỉ phụ thuộc vào việc “server cũ còn chạy để gọi `FUNCTION LIST WITHCODE`”: server có thể mất hoàn toàn trong tình huống cần backup nhất.

## 14. Persistence, restart và replication

### 14.1. Function được Redis quản lý cùng dữ liệu

Khác với script cache của `EVALSHA`, function libraries được Redis đưa vào persistence/replication và có thể sống qua restart/failover khi cơ chế lưu bền được cấu hình và vận hành đúng.

Tuy nhiên, cần tách các bảo đảm:

| Tình huống | Điều cần nhớ |
| --- | --- |
| Redis restart từ RDB/AOF phù hợp | Library có thể được phục hồi cùng trạng thái Redis |
| Primary nạp thư viện | Replicas nhận cập nhật library qua replication theo cơ chế Redis |
| Failover | Phụ thuộc replica đã nhận đủ dữ liệu và library hay chưa |
| Redis cache-only, không persistence | Thư viện có thể mất khi instance được dựng lại |
| Tạo instance mới từ đầu | Cần deploy library trước khi API gọi |

`FUNCTION LOAD` trả thành công **không chứng minh thư viện đã xuất hiện trên mọi node hoặc mọi bản sao backup tại cùng thời điểm**. Phải kiểm chứng deployment theo topology và mức bền vững mong muốn.

### 14.2. Startup readiness

Một ứng dụng Java có thể phụ thuộc `quota_consume_v1`. Khi startup:

- Đảm bảo Redis reachable và phiên bản hỗ trợ Functions.
- Xác minh function cần thiết đã được deploy bằng bước kiểm tra phù hợp, ví dụ `FUNCTION LIST` qua hệ thống quản trị hoặc một health-check có quyền hạn đúng.
- Phân biệt **không có library** với **Redis không kết nối được**.
- Không mở traffic cho các endpoint bắt buộc dùng Functions nếu library tương ứng chưa sẵn sàng.

Nếu Redis chỉ dùng như cache và Function có thể được triển khai lại, một bootstrap/deployment process nên nạp mã trước khi ứng dụng bắt đầu phục vụ thay vì cho mỗi API request tranh nhau tạo library.

## 15. Redis Cluster: cùng slot và triển khai tới các node

### 15.1. Key access phải rõ ràng

Với Redis Functions, **mọi key mà function truy cập phải được truyền qua danh sách key arguments của `FCALL`**, không được dựng ra tùy tiện từ `args` hoặc dữ liệu đọc từ Redis rồi âm thầm truy cập thêm key mới.

Ví dụ sai về thiết kế:

```lua
-- Khong nen: keys[1] chi la tenant ID, ten key duoc tu tao.
local generated = "quota:" .. args[1]
return redis.call("GET", generated)
```

Ví dụ phù hợp hơn:

```lua
-- Client da truyen ten key trong numkeys/key arguments.
return redis.call("GET", keys[1])
```

Redis cần biết key liên quan để routing, kiểm tra hash slot và áp các quy tắc truy cập. Đặc biệt trên Cluster, không nên “giấu” tên key trong một tham số thường.

### 15.2. Nhiều key phải thỏa yêu cầu slot

Một function truy cập hai key:

```redis
FCALL transfer_v1 2 balance:{tenant42}:A balance:{tenant42}:B 30
```

Hai key cùng hash tag `{tenant42}` nên thuộc cùng slot. Trong khi đó:

```redis
FCALL transfer_v1 2 balance:{tenant42}:A balance:{tenant99}:B 30
```

truy cập các tag khác nhau, có thể vi phạm yêu cầu cùng slot khi chạy giao dịch/function đa key trong Redis Cluster.

Không gộp **mọi tenant** vào cùng một tag chỉ để dễ viết function: điều đó có thể dồn tải vào một slot/node và làm giảm lợi ích của sharding.

### 15.3. Load library lên tất cả primary cần dùng

Trong một Redis Cluster, việc nạp function library vào một node **không tự bảo đảm mọi primary node khác đã có cùng library**. Cần triển khai trên tất cả master/primary phù hợp bằng công cụ quản trị cluster hoặc cơ chế rollout, rồi xác minh từng node.

Ví dụ Redis docs mô tả cách gọi lệnh tới tất cả primary qua hỗ trợ cluster của `redis-cli`, nhưng khi triển khai production, cần đảm bảo nội dung source được truyền đúng đến mỗi node và quyền ACL thích hợp.

```text
Primary 1: quota_lib_v1 loaded
Primary 2: quota_lib_v1 loaded
Primary 3: quota_lib_v1 loaded
Replicas: nhận bản sao theo replication phù hợp
```

Nếu chỉ Primary 1 có thư viện, một `FCALL` được route tới Primary 2 có thể thất bại “function not found” dù health-check trên Primary 1 vẫn thành công.

## 16. Chiến lược phát hành an toàn: v1 → v2

Một quy trình khả thi cho library mới hoặc thay đổi lớn:

### Bước 1 — Xác định hợp đồng

Ghi tài liệu về:

- Tên function và ý nghĩa từng vị trí `keys`/`args`.
- Kiểu Redis của từng key, schema dữ liệu và TTL.
- Kiểu trả về và các mã từ chối nghiệp vụ.
- Tác động ghi, điều kiện min/max, trạng thái thiếu key.
- Yêu cầu read-only, cluster slot, idempotency, ACL.

Không đợi đến lúc code Java lỗi mới xác định “giá trị 0 trong array có nghĩa từ chối hay thành công”.

### Bước 2 — Kiểm thử ở môi trường cô lập

Chạy thử `FUNCTION LOAD` trên Redis test, tạo key mẫu và thử `FCALL` thành công/thất bại. Kiểm tra:

- `FCALL_RO` cho function chỉ đọc.
- Input không hợp lệ và key sai kiểu.
- Concurrent requests trên một key.
- Mất response và retry với cùng request ID (nếu có).
- Code không phát sinh write trước bước validate.

### Bước 3 — Phát hành song song nếu có breaking change

Nếu v2 thay đổi contract, tạo:

```text
quota_lib_v1     → quota_consume_v1
quota_lib_v2     → quota_consume_v2
```

Không đăng ký cùng một tên function trong hai library. Trong giai đoạn chuyển:

- Ứng dụng cũ vẫn gọi v1.
- Một nhóm traffic thử nghiệm gọi v2.
- Dữ liệu phải có lộ trình đọc/ghi tương thích trong giai đoạn hai version cùng tồn tại.

### Bước 4 — Load và kiểm chứng từng node

Trên môi trường Cluster, load đồng nhất ở các primary cần thiết. Sau đó kiểm tra `FUNCTION LIST` và gọi các probe không gây tác động hoặc một hàm read-only phù hợp.

### Bước 5 — Chuyển traffic theo từng phần

Theo dõi lỗi, latency, số lời gọi, các mã từ chối và khác biệt hành vi. Với v2 gây lỗi, có thể chuyển client trở lại v1 **nếu v1 vẫn được giữ và schema dữ liệu còn tương thích**.

### Bước 6 — Thu hồi bản cũ

Chỉ sau khi đã kiểm tra không còn client cần v1 mới cân nhắc:

```redis
FUNCTION DELETE quota_lib_v1
```

Nếu muốn giữ cùng tên library và dùng `FUNCTION LOAD REPLACE`, cần bảo đảm mọi function vẫn tương thích theo contract, cùng chiến lược backup và kế hoạch triển khai rollback đã thử nghiệm.

### 16.1. Rollback code không luôn là rollback dữ liệu

Nếu v2 đã ghi dữ liệu theo schema mới hoặc gây một tác động nghiệp vụ không thể đảo ngược, việc load lại v1 **không tự trả dữ liệu về trạng thái cũ**. Phải có migration ngược, event log, bản sao lưu hoặc quy trình bù nghiệp vụ phù hợp. Đừng nhầm “triển khai lại function cũ” với “undo mọi `FCALL` đã chạy bằng function mới”.

## 17. Java client: gọi Functions bằng Jedis

Jedis hỗ trợ gọi Functions qua các API `fcall` và `fcallReadonly` ở những version tương ứng. Ví dụ dưới dùng chữ ký `fcall(String, List<String>, List<String>)` của Jedis hiện đại; application phải đã triển khai `quota_lib_v1` trước đó.

```java
import java.util.List;
import redis.clients.jedis.JedisPooled;

public final class QuotaFunctionClient {

    public static void main(String[] args) {
        String key = "demo:fn:{tenant42}:quota";

        try (JedisPooled jedis = new JedisPooled("localhost", 6379)) {
            // Chi dung key demo. Function da duoc deploy truoc.
            jedis.set(key, "10");

            // FCALL quota_consume_v1 1 <key> 3
            Object raw = jedis.fcall(
                "quota_consume_v1",
                List.of(key),
                List.of("3")
            );

            if (!(raw instanceof List<?> values) || values.size() != 2) {
                throw new IllegalStateException("Unexpected function result");
            }

            long applied = ((Number) values.get(0)).longValue();
            long remaining = ((Number) values.get(1)).longValue();

            if (applied == 1L) {
                System.out.println("Applied; remaining = " + remaining);
            } else if (applied == 0L) {
                System.out.println("Rejected; remaining = " + remaining);
            } else {
                throw new IllegalStateException("Unknown status: " + applied);
            }

            // FCALL_RO quota_read_v1 1 <key>
            Object readValue = jedis.fcallReadonly(
                "quota_read_v1",
                List.of(key),
                List.of()
            );

            System.out.println("Current quota = " + readValue);
        }
    }
}
```

Phần `JedisPooled` trong ví dụ sử dụng kết nối local không xác thực chỉ để minh họa. Trong production cần URI, ACL/password, TLS, timeouts và pooling theo môi trường.

Lưu ý:

1. `List.of(key)` là danh sách Redis keys. Số lượng list tương ứng `numkeys`; client giúp đóng gói đúng giao thức.
2. `List.of("3")` là danh sách đối số thường, tách riêng khỏi key list.
3. `fcallReadonly` tương ứng `FCALL_RO` và chỉ dùng cho function khai `no-writes`.
4. Kết quả callback `{1, remaining}` được giải mã thành array/list; tùy bản Jedis/RESP, kiểu cụ thể của phần tử cần kiểm tra theo API version.
5. `fcall` có thể ném exception do validation hoặc lỗi Redis; không được coi mọi exception là “quota chưa bị trừ”.

### 17.1. Hàm khởi tạo schema nên nằm trong migration

Thư viện Function là dependency của ứng dụng. Không nên để `QuotaFunctionClient.main` tự gọi `functionLoadReplace` ngay trước `fcall` trong mọi lần khởi động nếu nhiều instance có thể triển khai các bản khác nhau.

Một pipeline deployment nên:

1. Đọc artifact Lua đã được review, giữ nguyên UTF-8 và shebang.
2. Thực hiện `FUNCTION LOAD` cho phiên bản mới hoặc `REPLACE` theo kế hoạch.
3. Xác minh `FUNCTION LIST` trên các node cần thiết.
4. Chỉ sau đó khởi động/mở traffic cho application sử dụng hàm.

Trong Jedis, các API quản lý như `functionLoad(code)`, `functionLoadReplace(code)` và `functionList(...)` có thể giúp xây deployment tool, nhưng **không nên trao quyền quản trị này cho mọi request path**.

## 18. Idempotency: FUNCTION không tự chống gọi lại

Giả sử một request API có ID `request-901` và muốn trừ quota 3 lần sử dụng. Nếu application gửi:

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 3
```

Redis thực thi thành công nhưng response mất, request được retry và **trừ thêm 3**. Chức năng kiểm tra quota không âm vẫn đúng, nhưng nghiệp vụ “mỗi request chỉ bị tính một lần” bị vi phạm.

### 18.1. Cần một event/request ID ổn định

Một phiên bản mới có thể bổ sung kiểm tra marker:

```text
KEYS:
  quota key
  request marker key (phải khai tường minh)

ARGV:
  request ID
  amount
  fingerprint của payload

Nếu request đã hoàn tất với cùng fingerprint:
    trả lại kết quả trước đó, không trừ lại.
Nếu request ID trùng nhưng payload khác:
    trả lỗi.
Nếu request mới:
    validate quota và các key;
    ghi tác động và marker trong cùng phạm vi Function;
    trả kết quả.
```

Đây là **thiết kế phác thảo**, không phải function đã triển khai. Khi viết thật cần xét:

- Kiểm tra mọi kiểu key, dữ liệu, TTL, OOM và error path **trước khi ghi**.
- Function không rollback nếu một lệnh ghi sau lỗi.
- Marker TTL hết có thể cho phép replay cùng request ID.
- Nếu key quota và marker thuộc hai slot khác nhau, Redis Cluster không đảm bảo thực thi đa key như mong muốn.
- Failover/persistence có thể làm trạng thái marker và quota cần được đối soát.

Nếu điểm/quota liên quan tiền hoặc nghiệp vụ quan trọng, dùng nguồn dữ liệu bền vững và **ledger/idempotency record** với bảo đảm phù hợp.

## 19. Giám sát latency, thời gian chạy và lỗi

Redis Functions giúp gom logic gần dữ liệu, nhưng mỗi lời gọi chạy trên server và có thể chặn các lệnh Redis khác trong thời gian function thực thi. Một function chạy quá lâu sẽ gây ảnh hưởng lớn đến throughput và latency.

### 19.1. Những metric cần quan sát

| Metric | Mục tiêu |
| --- | --- |
| QPS `FCALL` theo tên function | Xác định hot function, tải theo business flow |
| Latency P50/P95/P99 | Phát hiện function chậm và ảnh hưởng đến request |
| Số lỗi validation/runtime | Phân biệt dữ liệu sai và bug server-side |
| `FUNCTION STATS` | Chẩn đoán function đang chạy lâu |
| Số retry/timeouts | Tìm nguy cơ xử lý trùng |
| Số lần “function not found” | Phát hiện deploy chưa đủ node hoặc không đồng bộ version |
| Số library/function từ `FUNCTION LIST` | Kiểm tra drift giữa các primary |
| Lỗi không đủ quota và tác động nghiệp vụ | Quan sát điều kiện từ chối hợp lệ |

Không nên dùng tên request ID, user ID hoặc raw payload làm nhãn metric có độ đa dạng rất cao. Đối với dữ liệu nhạy cảm, log phải giới hạn quyền truy cập và không đưa bí mật vào mã Lua/đầu ra `WITHCODE`.

### 19.2. Đừng dùng function cho tác vụ dài

Tránh viết:

```lua
local function process_everything(keys, args)
    -- Anti-pattern: vong lap hang trieu lan, xu ly hang gio.
    for i = 1, 10000000 do
        -- ...
    end
end
```

Khi một function chiếm server trong thời gian dài, client khác chờ. Một timeout từ application **không nhất thiết làm function đang chạy bị hủy**. Nếu cần xử lý hàng triệu sự kiện, chia thành batch, dùng Streams/consumer và cơ chế checkpoint, không nhồi toàn bộ vào một `FCALL`.

### 19.3. Phân biệt lỗi Lua và lỗi vận hành

| Triệu chứng | Khả năng | Cách điều tra |
| --- | --- | --- |
| `unknown command FUNCTION LOAD` | Redis quá cũ hoặc môi trường không hỗ trợ | `INFO server` và cấu hình |
| `Library already exists` | Đã load cùng tên, thiếu `REPLACE` | `FUNCTION LIST`, kiểm tra version |
| Trùng tên function với thư viện khác | Namespace function không duy nhất | Đổi tên/version |
| `Function not found` | Chưa load, bị DELETE/FLUSH hoặc sai node | `FUNCTION LIST` từng node |
| `FCALL_RO` bị từ chối | Function không có `no-writes` | Kiểm tra flags, source |
| `CROSSSLOT` | Các key đa slot trong Redis Cluster | Xác minh key arguments/hash tags |
| `WRONGTYPE` trong callback | Dữ liệu nguồn khác schema dự kiến | Kiểm tra type/validate trước write |
| Redis timeout khi chạy FCALL | Function chậm, mạng lỗi hoặc server tải cao | Latency, stats, metrics |
| Thay library xong client cũ lỗi | Breaking change hoặc function bị loại | Rollback deploy/migration kế hoạch |
| Failover xong function mất | Replication/persistence/deploy chưa đồng bộ | Kiểm tra topology và backup |

## 20. Kiểm thử tích hợp có thể lặp lại

Các kịch bản sau giả sử library `quota_lib_v1` đã được load ở **Redis thử nghiệm**. Chỉ dùng `demo:fn:...`; các lệnh `FUNCTION DELETE` hoặc `FLUSH` cần chạy riêng trong instance cô lập, không dùng trên Redis dùng chung.

### 20.1. Trường hợp A — Nạp đúng library

```redis
FUNCTION LIST LIBRARYNAME quota_lib_v1
```

Kỳ vọng: có `quota_lib_v1`, cùng hai function `quota_consume_v1` và `quota_read_v1`; function thứ hai có flag `no-writes`.

### 20.2. Trường hợp B — Trừ quota thành công

```redis
SET demo:fn:{tenant42}:quota 10
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 3
GET demo:fn:{tenant42}:quota
```

Kỳ vọng: `FCALL` trả `[1,7]` và `GET` trả `"7"`.

### 20.3. Trường hợp C — Không đủ quota

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 20
GET demo:fn:{tenant42}:quota
```

Kỳ vọng sau kịch bản B: `[0,7]`; khóa vẫn bằng `"7"`.

### 20.4. Trường hợp D — Đối số sai

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota xyz
FCALL quota_consume_v1 0 demo:fn:{tenant42}:quota 3
```

Kỳ vọng: function trả error vì amount không hợp lệ hoặc số keys/args sai; quota không thay đổi trong các nhánh validation đó.

### 20.5. Trường hợp E — no-writes

```redis
FCALL_RO quota_read_v1 1 demo:fn:{tenant42}:quota
FCALL_RO quota_consume_v1 1 demo:fn:{tenant42}:quota 1
```

Kỳ vọng: lời gọi đầu trả `"7"`; lời gọi thứ hai bị server từ chối vì function có khả năng ghi.

### 20.6. Trường hợp F — Key sai Redis type

```redis
DEL demo:fn:{tenant42}:wrong
HSET demo:fn:{tenant42}:wrong value 10
FCALL quota_consume_v1 1 demo:fn:{tenant42}:wrong 2
```

Kỳ vọng: `GET` trong callback nhận lỗi `WRONGTYPE` trước mọi `DECRBY`, không có partial write từ function ví dụ.

### 20.7. Trường hợp G — Function không tồn tại

```redis
FCALL quota_missing_v1 0
```

Kỳ vọng: Redis báo function không tồn tại. Không dùng `FUNCTION LOAD` trong request path để “chữa” lỗi đó tự động.

### 20.8. Trường hợp H — Concurrent requests

Đặt quota `10`, cho hai worker đồng thời gửi:

```redis
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 7
FCALL quota_consume_v1 1 demo:fn:{tenant42}:quota 7
```

Kỳ vọng khi **mỗi lệnh thực thi đúng một lần**, một lời gọi trả `[1,3]`, lời gọi kia trả `[0,3]`. Thứ tự worker nào thành công có thể thay đổi; quota cuối **3**, không âm.

### 20.9. Trường hợp I — Mất response và retry

Sau khi quota bị trừ, mô phỏng mạng làm client không nhận response rồi gửi lại cùng `FCALL`. Kỳ vọng nếu cả hai lần được thực thi và quota còn đủ, **có thể bị trừ hai lần**. Bài kiểm thử này xác nhận nhu cầu idempotency riêng, không phải lỗi atomicity của Redis.

### 20.10. Trường hợp J — Phục hồi và phát hành

Trên Redis test:

1. Lưu mã Lua và kiểm tra nó có đúng tên/flags.
2. `FUNCTION DUMP` ra payload binary-safe hoặc giữ artifact Git đã xác minh.
3. Dựng Redis test mới và `FUNCTION LOAD`/`FUNCTION RESTORE` theo quy trình.
4. `FUNCTION LIST` để kiểm tra cả hai function.
5. Thử `FCALL_RO` và `FCALL` trên key demo.

Không chạy `FUNCTION FLUSH`/`RESTORE FLUSH` trên Redis có chức năng của ứng dụng khác chỉ để kiểm thử vòng đời.

## 21. Bài tập tự kiểm tra

### Bài 1 — Phân biệt library và function

Một library có tên `billing_lib_v1`, đăng ký function `billing_check_v1`. Client dùng:

```redis
FCALL billing_check_v1 0
```

Hay `FCALL billing_lib_v1 0`?

**Đáp án:** Gọi bằng **tên function**, tức `billing_check_v1`. `billing_lib_v1` là tên artifact library dùng cho quản trị.

### Bài 2 — Shebang

Mã thư viện bắt đầu bằng `redis.register_function(...)` nhưng không có `#!lua name=...`. Có hợp lệ cho `FUNCTION LOAD` không?

**Đáp án:** Không. Redis yêu cầu shebang khai engine và tên library ngay ở đầu nguồn.

### Bài 3 — Không có hàm

`FUNCTION LOAD` được gửi chỉ với `#!lua name=empty_lib` và một số biến cục bộ, không đăng ký function nào. Điều gì xảy ra?

**Đáp án:** Redis từ chối vì library cần ít nhất một function được đăng ký.

### Bài 4 — numkeys

```redis
FCALL reserve_v1 2 quota:{x}:a quota:{x}:b 5
```

Callback nhận gì?

**Đáp án:** `keys[1]` và `keys[2]` là hai tên key; `args[1]` là chuỗi `"5"`. Số `2` không phải số đối số thường.

### Bài 5 — FCALL_RO

Một function dùng `GET`, không ghi, nhưng chỉ đăng ký bằng `redis.register_function("read_v1", callback)`. Gọi bằng `FCALL_RO` được không?

**Đáp án:** Mặc định bị coi có khả năng ghi; cần khai `flags={"no-writes"}` để được gọi qua `FCALL_RO`.

### Bài 6 — Atomicity

Function chạy `SET x a` rồi `LPUSH x b` và gặp `WRONGTYPE`. Redis có rollback `SET` không?

**Đáp án:** Không. Function chạy cô lập nhưng không hoàn tác những ghi đã thành công trước lỗi.

### Bài 7 — REPLACE

`quota_lib_v1` từng đăng ký `quota_consume_v1` và `quota_read_v1`. File mới chỉ đăng ký `quota_read_v1`, rồi dùng `FUNCTION LOAD REPLACE`. Điều gì cần cảnh báo?

**Đáp án:** `quota_consume_v1` có thể bị loại khỏi library; các client đang gọi hàm đó sẽ lỗi. Phải deploy lại **toàn bộ** hợp đồng function cần giữ.

### Bài 8 — DELETE và FLUSH

Muốn gỡ chỉ `quota_lib_v1`. Nên dùng `FUNCTION DELETE quota_lib_v1` hay `FUNCTION FLUSH`?

**Đáp án:** `FUNCTION DELETE quota_lib_v1`. `FUNCTION FLUSH` xóa tất cả library/function và gây ảnh hưởng tới ứng dụng khác.

### Bài 9 — DUMP và RESTORE

`FUNCTION DUMP` trả payload gì? Có thể truyền nó nguyên như giá trị của `RESTORE key ttl value` không?

**Đáp án:** Là payload **binary serialization của function libraries**; phải dùng `FUNCTION RESTORE`, không phải `RESTORE` dành cho Redis key.

### Bài 10 — APPEND, FLUSH, REPLACE

Khi `FUNCTION RESTORE` không có policy, mặc định là gì? Tùy chọn nào có rủi ro xóa mọi library hiện có?

**Đáp án:** Mặc định `APPEND`. `FLUSH` xóa toàn bộ library trước khi restore.

### Bài 11 — Cluster

Library được nạp lên một primary nhưng các primary khác chưa có. `FCALL` được route tới primary không có library sẽ ra sao?

**Đáp án:** Có thể lỗi function không tồn tại. Phải deploy/kiểm tra trên tất cả primary có thể nhận lời gọi.

### Bài 12 — Retry

Một `FCALL` đã trừ quota nhưng client timeout rồi retry. Function đảm bảo nguyên tử, vậy có tự bảo đảm chỉ trừ một lần không?

**Đáp án:** Không. Nguyên tử không phải idempotency. Cần request ID và xử lý trùng theo hợp đồng nghiệp vụ.

### Bài 13 — FUNCTION KILL

Function đã ghi dữ liệu rồi bị treo trong logic tiếp theo. Có thể dùng `FUNCTION KILL` để rollback các ghi không?

**Đáp án:** Không. Redis không cho KILL function đã sửa dataset trong lần chạy và không có rollback tự động.

### Bài 14 — Java

Jedis nhận `fcall("quota_consume_v1", List.of(key), List.of("3"))`. Tại sao không truyền key vào `List.of("3", key)` thay cho key list?

**Đáp án:** Redis cần phân biệt key name với đối số thường để routing, kiểm tra slot và phục vụ callback. Key phải nằm trong danh sách keys được truyền tường minh.

## 22. Checklist trước khi triển khai Redis Functions trong production

- [ ] Redis server hỗ trợ Functions (từ 7.0 trở lên) và đã kiểm tra topology thực tế.
- [ ] Library có shebang `#!lua name=...` là dòng đầu và đăng ký ít nhất một function.
- [ ] Tên function duy nhất, có quy ước namespace và version rõ ràng.
- [ ] `FUNCTION LOAD` do deployment/migration thực hiện, không phải từ mỗi API request.
- [ ] Đã phân biệt library name và function name khi dùng `FUNCTION LIST`/`FCALL`.
- [ ] Tất cả Redis keys được truyền tường minh qua `numkeys`/key arguments; không tạo tên key ẩn trong Lua.
- [ ] Các key cần dùng chung function trong Redis Cluster thỏa yêu cầu hash slot.
- [ ] Hàm chỉ đọc có `no-writes` và được kiểm thử bằng `FCALL_RO`.
- [ ] Lua validate input, loại key, giới hạn số và điều kiện **trước khi ghi**.
- [ ] Không kỳ vọng Function rollback khi một lệnh sau ghi gặp lỗi.
- [ ] Đã định nghĩa rõ định dạng phản hồi thành công, từ chối nghiệp vụ và lỗi hạ tầng.
- [ ] Đã xử lý timeout/retry theo request ID; không nhầm atomic execution với exactly-once.
- [ ] Có test concurrent requests, sai args, missing key, WRONGTYPE và partial writes.
- [ ] Có test Redis restart/failover/restore và cơ chế nạp lại library vào instance mới.
- [ ] Với Redis Cluster, đã xác minh library/version trên mọi primary liên quan.
- [ ] Có kế hoạch rollout, tương thích API, canary, rollback code và migration dữ liệu.
- [ ] `FUNCTION LOAD REPLACE` chỉ dùng với artifact hoàn chỉnh, không bỏ sót function đang được gọi.
- [ ] Không dùng `FUNCTION FLUSH` trên Redis dùng chung khi chỉ cần gỡ một library.
- [ ] Biết `FUNCTION DUMP`/`RESTORE` sử dụng payload binary, không phải văn bản thuần.
- [ ] Đã cấu hình ACL tách quyền quản trị library khỏi quyền gọi function.
- [ ] Function có thời gian chạy ngắn, có metric latency và giám sát lỗi.
- [ ] Đã lưu mã Lua được version hóa, test, review và lưu trữ an toàn.
- [ ] Đã đánh giá durability, replication, persistence và nhu cầu đối soát nếu dữ liệu quan trọng.

**Ghi nhớ:** `FUNCTION LOAD` triển khai **một thư viện Lua gồm những function được đăng ký**; `FCALL` gọi function theo **tên** và truyền rõ danh sách keys/args; `FCALL_RO` dành cho function khai **`no-writes`**. Redis Functions giúp mã logic được quản lý, lưu và nhân bản như thành phần của Redis, nhưng việc phát hành và vòng đời cần được thiết kế cẩn thận: **REPLACE thay cả library, DELETE gỡ một library, FLUSH xóa mọi library, DUMP/RESTORE dùng để sao lưu/khôi phục**. Và trên hết, cô lập thực thi **không thay thế rollback, idempotency hay đối soát nghiệp vụ**.

## Tài liệu tham khảo

- [Redis — Redis Functions: mô hình thư viện, load, keys/args và cluster](https://redis.io/docs/latest/develop/programmability/functions-intro/)
- [Redis — FUNCTION LOAD](https://redis.io/docs/latest/commands/function-load/)
- [Redis — FCALL](https://redis.io/docs/latest/commands/fcall/)
- [Redis — FCALL_RO](https://redis.io/docs/latest/commands/fcall_ro/)
- [Redis — FUNCTION LIST](https://redis.io/docs/latest/commands/function-list/)
- [Redis — FUNCTION STATS](https://redis.io/docs/latest/commands/function-stats/)
- [Redis — FUNCTION DELETE](https://redis.io/docs/latest/commands/function-delete/)
- [Redis — FUNCTION FLUSH](https://redis.io/docs/latest/commands/function-flush/)
- [Redis — FUNCTION KILL](https://redis.io/docs/latest/commands/function-kill/)
- [Redis — FUNCTION DUMP](https://redis.io/docs/latest/commands/function-dump/)
- [Redis — FUNCTION RESTORE và các chính sách](https://redis.io/docs/latest/commands/function-restore/)
- [Redis — Lua API và redis.register_function](https://redis.io/docs/latest/develop/programmability/lua-api/)
- [Jedis — FunctionCommands Java API](https://javadoc.io/static/redis.clients/jedis/5.0.1/redis/clients/jedis/commands/FunctionCommands.html)
