# Thiết kế script an toàn trong Cluster và kiểm thử đồng thời với Redis

## 1. Bối cảnh và mục tiêu

Redis cho phép chạy logic phía máy chủ bằng **Lua script** hoặc **Redis Functions**. Thay vì gửi nhiều lệnh nối tiếp từ Java, ứng dụng có thể đưa phần kiểm tra điều kiện và thay đổi một số key vào **một lần thực thi trên Redis**. Cách làm này giúp giảm round-trip và loại bỏ khoảng trống cạnh tranh giữa những lệnh riêng lẻ.

Nhưng “chạy trong một script” **không có nghĩa được phép truy cập tùy ý mọi key trên Redis Cluster**, cũng không có nghĩa Redis tự rollback các lệnh đã ghi nếu script gặp lỗi. Một script tốt trên Redis standalone có thể trả `CROSSSLOT` trên Cluster, hoặc gây sai số khi ứng dụng retry sau timeout.

Bài thuộc chương **Lua và Functions** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Mục tiêu là thiết kế các tác vụ nguyên tử nhỏ, đúng ranh giới slot và kiểm thử được dưới tải đồng thời trong ứng dụng Java.

Sau bài học, bạn có thể:

1. Phân biệt tính **nguyên tử khi thực thi script** với giao dịch có rollback và tính bền vững sau failover.
2. Tổ chức `KEYS`, `ARGV` và hash tag để chạy `EVAL`, `EVALSHA`, `FCALL` đúng quy tắc Redis Cluster.
3. Viết script kiểm tra đầu vào, kiểu dữ liệu và điều kiện nghiệp vụ **trước khi ghi**.
4. Xử lý retry, idempotency, timeout, `NOSCRIPT`, `MOVED`, `ASK` và `TRYAGAIN` theo từng bản chất.
5. Lựa chọn Lua script hay Redis Functions, hiểu cách triển khai thư viện function trong Cluster.
6. Thiết kế kiểm thử **nhiều client thật**, đo các invariant thay vì chỉ xem kết quả một lần gọi.
7. Giới hạn chi phí CPU, số vòng lặp, kích thước response và quyền truy cập để vận hành an toàn.

> Phạm vi: các quy tắc chính được trình bày theo **Redis Open Source Cluster chuẩn**. Một số bản phân phối hoặc dịch vụ Redis được quản lý có khả năng/giới hạn riêng; luôn xác minh phiên bản, cấu hình và API client trước khi triển khai.

## 2. Vì sao cần script thay cho nhiều lệnh rời?

Xét một kho hàng còn 1 sản phẩm. Hai tiến trình đồng thời muốn giữ chỗ 1 sản phẩm.

```text
                 Client A                 Client B
                    |                        |
                    | GET stock -> 1         |
                    |                        | GET stock -> 1
                    |                        |
                    | SET stock 0            |
                    |                        | SET stock 0
                    v                        v
             Cả hai nghĩ đã đặt hàng thành công
             nhưng hệ thống chỉ còn 1 đơn vị.
```

Vấn đề không phải `GET` hay `SET` thiếu nguyên tử khi chạy riêng lẻ. **Chuỗi “đọc → kiểm tra → ghi”** có khoảng trống cho lệnh của client khác xen vào.

Một Lua script có thể đưa toàn bộ chuỗi logic vào một lần thực thi:

```lua
local remaining = tonumber(redis.call('GET', KEYS[1]) or '0')
local quantity = tonumber(ARGV[1])
if remaining < quantity then
    return 0
end
redis.call('DECRBY', KEYS[1], quantity)
return 1
```

Khi Redis thực thi script, lệnh của client khác **không xen vào giữa các câu lệnh Redis bên trong script**. Vì vậy, trong ví dụ đã kiểm tra đầy đủ kiểu dữ liệu và đầu vào, chỉ client đầu tiên có thể giữ đơn vị cuối cùng.

Tuy nhiên ví dụ ngắn này còn thiếu validation, chống retry trùng và xử lý key sai kiểu. Chúng ta sẽ hoàn thiện thành một script an toàn hơn ở phần sau.

### 2.1. Ba khái niệm không nên đánh đồng

| Khái niệm | Redis script bảo đảm gì? | Điều không tự được bảo đảm |
| --- | --- | --- |
| **Atomic execution** | Các lệnh của script chạy liên tiếp, không có lệnh client khác xen vào | Không phải mọi thao tác bên ngoài Redis cũng nguyên tử |
| **Rollback** | **Không** có rollback tự động toàn bộ khi một lệnh trong script lỗi runtime sau khi đã ghi | Không tự phục hồi tất cả ghi trước lỗi |
| **Durability** | Thay đổi có thể được Redis ghi vào persistence/replication theo cấu hình | Không mặc nhiên bền vững tuyệt đối sau crash hoặc failover |

Một script có thể nguyên tử về khả năng xen lệnh nhưng vẫn **thay đổi một phần dữ liệu nếu chạy được vài lệnh ghi rồi gặp lỗi**. Cần phân biệt điều này với transaction có rollback của nhiều hệ quản trị cơ sở dữ liệu.

### 2.2. Khi nào nên dùng Lua/Functions?

Phù hợp khi thao tác:

- Có ít key, tất cả thuộc cùng slot nếu chạy trên Redis Cluster.
- Có nhiều bước kiểm tra/ghi cần được thực hiện như **một lần quyết định nguyên tử**.
- Có thể hoàn thành nhanh, với số thao tác và vòng lặp được giới hạn.
- Không phụ thuộc vào HTTP, database ngoài, filesystem hay một hệ thống khác.
- Có cơ chế xử lý idempotency nếu lệnh có thể bị gửi lại.

Không phù hợp nếu:

- Phải cập nhật các key tùy ý thuộc **nhiều hash slot**.
- Cần chạy xử lý tính toán nặng hoặc quét hàng triệu key trong một lần.
- Muốn một transaction phân tán với PostgreSQL, Kafka, dịch vụ thanh toán hay nhiều Redis node.
- Muốn script tự tạo side effect ngoài Redis rồi rollback toàn bộ khi có lỗi.

## 3. Redis Cluster: 16.384 hash slot và ranh giới key

Redis Cluster chia keyspace thành **16.384 slot**, từ `0` đến `16383`. Với key thông thường, slot được xác định bởi:

\[
\operatorname{slot}(key)
=
\operatorname{CRC16}_{\mathrm{XMODEM}}(key)\bmod 16384
\]

Cluster gán từng slot cho một primary. Một primary có thể sở hữu nhiều slot, nhưng **hai key cùng primary mà khác slot không đủ** để một script nhiều key được coi là hợp lệ.

```text
            Redis Cluster
      +----------+----------+----------+
      | Slot A   | Slot B   | Slot C   |
      +----------+----------+----------+
           |          |          |
           v          v          v
       Primary 1   Primary 1   Primary 2
        key-a        key-b      key-c

      key-a và key-b hiện cùng node
      nhưng khác hash slot.

      Script cần key-a + key-b:
          KHÔNG dựa vào việc cùng node.
```

Trong Redis Cluster chuẩn, tất cả Redis key mà script/function sử dụng phải được khai báo thích hợp và nằm trong **cùng hash slot**. Điều này áp dụng cho cả các lệnh con được gọi thông qua `redis.call`.

### 3.1. Hash tag giải quyết bài toán đặt key gần nhau

Hash tag là phần nằm giữa một cặp `{` và `}` hợp lệ trong tên key. Nếu tồn tại phần không rỗng theo quy tắc chọn cặp đầu tiên của Redis, chỉ phần đó được dùng để tính slot.

```text
prod:shop:inventory:{sku42}:available
prod:shop:inventory:{sku42}:reserved
prod:shop:inventory:{sku42}:idem:req-001
                      ^^^^^
                   cùng tag sku42

=> Cùng hash slot, đủ điều kiện phân phối
   để một script truy cập cả ba key.
```

Kiểm tra trực tiếp:

```redis
CLUSTER KEYSLOT demo:lua:{sku42}:available
CLUSTER KEYSLOT demo:lua:{sku42}:reserved
CLUSTER KEYSLOT demo:lua:{sku42}:idem:req-001
```

**Kỳ vọng:** cả ba lệnh trả cùng một số slot. Key khác tag như `demo:lua:{sku43}:available` không được bảo đảm cùng slot.

### 3.2. Cùng prefix không có nghĩa cùng slot

```text
demo:lua:sku42:available
demo:lua:sku42:reserved
```

Khi không có hash tag, Redis hash **toàn bộ tên key**, nên hai key này có thể khác slot.

Ngược lại:

```text
demo:lua:{sku42}:available
demo:lua:{sku42}:reserved
```

cùng tag `sku42` và do đó cùng slot.

### 3.3. Chọn tag theo ranh giới nguyên tử nhỏ nhất

Không nên ép **mọi key của một tenant** vào cùng tag `{tenantA}` chỉ vì thỉnh thoảng cần giao dịch. Điều đó gom lượng lớn key và traffic vào **một slot**, có thể tạo hot slot/hot shard.

Tốt hơn là nhóm theo đơn vị nghiệp vụ thực sự cần nguyên tử:

| Nghiệp vụ | Hash tag gợi ý | Vì sao |
| --- | --- | --- |
| Giữ chỗ một SKU | `{sku42}` | Tồn khả dụng, tồn giữ chỗ, marker request cùng slot |
| Cập nhật một đơn hàng | `{order42}` | Trạng thái, phiên bản và outbox cục bộ |
| Chuyển việc giữa hai List của queue | `{queue42}` | Waiting/processing dùng `LMOVE` cùng slot |
| Tài khoản bất kỳ chuyển tiền cho nhau | Không có tag chung tự nhiên | Cần thiết kế khác nếu không thể co-locate cả hai tài khoản |

Một script không thể biến bài toán chuyển tiền **giữa hai tài khoản ở hai slot** thành một transaction phân tán chỉ nhờ chạy Lua.

## 4. EVAL, EVALSHA và cách truyền KEYS/ARGV

### 4.1. EVAL: gửi source script để chạy

```redis
EVAL "return redis.call('GET', KEYS[1])" 1 demo:lua:{sku42}:available
```

Cú pháp:

```text
EVAL script numkeys [key ...] [arg ...]
```

- `script`: mã nguồn Lua.
- `numkeys`: số tên Redis key được khai báo ở đầu danh sách đối số.
- `KEYS[1]`, `KEYS[2]`,...: những key đã khai báo.
- `ARGV[1]`, `ARGV[2]`,...: giá trị tham số thông thường, ví dụ số lượng hoặc mã trạng thái.

Trong Lua, chỉ số mảng bắt đầu ở **1**, không phải 0 như nhiều ngôn ngữ lập trình.

Ví dụ:

```redis
EVAL "return {KEYS[1], KEYS[2], ARGV[1]}" 2 demo:lua:{sku42}:available demo:lua:{sku42}:reserved 5
```

Kết quả mô tả hai tên key và đối số `5`. **Dù script chỉ trả tên**, nếu bạn khai báo nhiều key trên Cluster thì bộ key vẫn phải hợp lệ theo quy tắc slot.

### 4.2. Truyền mọi tên key trong KEYS

Mẫu không an toàn:

```lua
-- Sai: tên key được lấy từ ARGV.
local dynamicKey = ARGV[1]
return redis.call('GET', dynamicKey)
```

Mẫu đúng:

```lua
-- Đúng: tên key được khai báo qua KEYS[1].
return redis.call('GET', KEYS[1])
```

Redis yêu cầu key mà script truy cập được xác định rõ từ tham số key của lời gọi. Không tự ghép tên key từ dữ liệu hoặc tạo key name bằng vòng lặp trong script rồi truy cập tùy tiện. Quy tắc này quan trọng cho **routing, kiểm soát slot và phân tích truy cập key** trong Cluster.

Phần `ARGV` chỉ dùng cho tham số **không phải tên key**, ví dụ `qty=2`, `expirySeconds=86400` hay `status=reserved`.

### 4.3. EVALSHA và script cache

`SCRIPT LOAD` đưa mã Lua vào script cache và trả về **SHA1** của script:

```redis
SCRIPT LOAD "return redis.call('GET', KEYS[1])"
```

Sau khi lấy SHA1 thực tế, client gọi:

```text
EVALSHA <sha1-returned-by-script-load> 1 demo:lua:{sku42}:available
```

Cách này tránh gửi toàn bộ source nhiều lần. Nhưng script cache **không được coi là bộ lưu trữ triển khai vĩnh viễn**:

- Cache có thể mất sau restart, failover, `SCRIPT FLUSH` hoặc thay đổi node.
- Trên Cluster, script có thể chưa được nạp lên node đang sở hữu slot.
- Redis 7.4+ có cơ chế loại bỏ một số script được nạp qua `EVAL`/`EVAL_RO` khỏi cache trong điều kiện phù hợp.
- `EVALSHA` có thể trả `NOSCRIPT`; client nên hỗ trợ fallback nạp/gửi script lại.

Không chỉ lưu SHA1 ở Java rồi giả định mọi primary luôn có script đó.

### 4.4. EVAL_RO dành cho script chỉ đọc

Redis 7.0+ có `EVAL_RO`/`EVALSHA_RO` dành cho script **không thực hiện ghi**.

```redis
EVAL_RO "return redis.call('GET', KEYS[1])" 1 demo:lua:{sku42}:available
```

Một script có khả năng ghi không trở thành hợp lệ chỉ vì gọi bằng hậu tố `_RO`; server kiểm soát ngữ nghĩa chỉ đọc. Lệnh chỉ đọc vẫn phải tuân thủ quy tắc truy cập key/slot của Cluster.

## 5. Nguyên tắc thiết kế script an toàn

Trước khi viết logic nghiệp vụ, áp dụng một hợp đồng tối thiểu:

1. **Đầu vào tường minh:** số lượng `KEYS`/`ARGV` cố định hoặc có giới hạn, không đoán tên key ở phía Redis.
2. **Cùng slot:** những key cần đọc/ghi trong một lệnh dùng cùng tag.
3. **Đọc và validate trước khi ghi:** kiểm tra định dạng số, giới hạn, loại key và điều kiện nghiệp vụ.
4. **Không dựa vào rollback:** mọi lệnh sau lần ghi đầu tiên phải được lựa chọn để ít có khả năng lỗi runtime.
5. **Idempotency theo request:** request trùng không được tự cộng/trừ thêm lần nữa.
6. **Giới hạn thời gian/khối lượng:** không scan hàng triệu key, không vòng lặp theo input không giới hạn.
7. **Đầu ra có contract:** phân biệt thành công, đã xử lý, không đủ điều kiện và lỗi dữ liệu.
8. **Dễ kiểm thử:** mô hình hóa invariant và có cách tái lập dữ liệu thử.
9. **Phân quyền tối thiểu:** user Redis chỉ có quyền gọi những lệnh và key cần thiết.
10. **Quan sát được:** đo lỗi, latency, retry và trạng thái phía ứng dụng.

### 5.1. Lua là ngôn ngữ chạy trên Redis, không phải môi trường xử lý tự do

Không viết script phụ thuộc HTTP bên ngoài, JDBC, hệ thống file hoặc biến môi trường của ứng dụng Java. Redis scripting tập trung vào xử lý dữ liệu Redis trong phạm vi rất nhỏ, nhanh và dự đoán được.

### 5.2. Phân biệt redis.call và redis.pcall

Trong script:

```lua
local value = redis.call('GET', KEYS[1])
```

`redis.call` ném lỗi Lua nếu lệnh Redis lỗi, trong khi:

```lua
local reply = redis.pcall('GET', KEYS[1])
```

`redis.pcall` trả một giá trị lỗi để script có thể kiểm tra. **Không dùng `pcall` để che giấu lỗi và tiếp tục ghi trạng thái sai**. Trong ví dụ an toàn, nên ưu tiên kiểm tra trước lệnh ghi và trả thông báo lỗi rõ nghĩa.

## 6. Bài toán mẫu: giữ chỗ tồn kho theo requestId

Thiết kế ba key cùng tag `sku42`:

| Key | Redis type | Nội dung |
| --- | --- | --- |
| `demo:lua:{sku42}:available` | String số nguyên không âm | Số lượng khả dụng |
| `demo:lua:{sku42}:reserved` | String số nguyên không âm | Số lượng đã giữ chỗ |
| `demo:lua:{sku42}:idem:req-001` | String có TTL | Marker idempotency cho một yêu cầu |

Một lần giữ chỗ thành công phải thỏa:

\[
available_{\text{after}}=available_{\text{before}}-q
\]

\[
reserved_{\text{after}}=reserved_{\text{before}}+q
\]

với `q > 0` và `available_before >= q`.

Quan trọng: **available + reserved được giữ nguyên** đối với các yêu cầu thành công khi không có tác nhân khác sửa hai key; yêu cầu không đủ hàng **không thay đổi hai số**.

Một request ID đã xử lý thành công không được cập nhật lại hai bộ đếm khi gọi lại.

### 6.1. Khởi tạo môi trường thử nghiệm

```redis
DEL demo:lua:{sku42}:available demo:lua:{sku42}:reserved demo:lua:{sku42}:idem:req-001
SET demo:lua:{sku42}:available 5
SET demo:lua:{sku42}:reserved 0

CLUSTER KEYSLOT demo:lua:{sku42}:available
CLUSTER KEYSLOT demo:lua:{sku42}:reserved
CLUSTER KEYSLOT demo:lua:{sku42}:idem:req-001
```

Ba `CLUSTER KEYSLOT` phải trả cùng số. Không chạy lệnh `DEL` này trên key production; namespace chỉ dành cho bài lab.

## 7. Lua script đầy đủ: validate trước, ghi sau

Script nhận:

- `KEYS[1]`: số tồn khả dụng.
- `KEYS[2]`: số tồn đã giữ chỗ.
- `KEYS[3]`: marker cho **đúng requestId**.
- `ARGV[1]`: số lượng nguyên dương cần giữ.

Để tránh vấn đề độ chính xác `tonumber` của Lua 5.1 khi xử lý số nguyên lớn, ví dụ **chủ động giới hạn mỗi giá trị tối đa 1.000.000.000**. Đây là giới hạn nghiệp vụ của ví dụ, không phải giới hạn tối đa của lệnh Redis.

```lua
-- reserve-stock.lua
-- KEYS[1] available, KEYS[2] reserved, KEYS[3] idempotency marker
-- ARGV[1] quantity: positive decimal integer, at most 1_000_000
-- Return 1 = applied; 2 = identical request already applied;
--        0 = insufficient inventory; Redis error = invalid state/input.

if #KEYS ~= 3 or #ARGV ~= 1 then
    return redis.error_reply('expected 3 keys and 1 argument')
end

local rawQty = ARGV[1]
if not rawQty:match('^[0-9]+$') then
    return redis.error_reply('quantity must be a decimal integer')
end

local qty = tonumber(rawQty)
if not qty or qty < 1 or qty > 1000000 then
    return redis.error_reply('quantity out of allowed range')
end

-- Read all involved keys BEFORE any writes.
local already = redis.call('GET', KEYS[3])
local availableRaw = redis.call('GET', KEYS[1])
local reservedRaw = redis.call('GET', KEYS[2])

-- A reused request marker may only represent the same quantity.
if already then
    if already == rawQty then
        return 2
    end
    return redis.error_reply('request ID reused with different quantity')
end

if not availableRaw or not availableRaw:match('^[0-9]+$') then
    return redis.error_reply('available stock missing or malformed')
end

if reservedRaw and not reservedRaw:match('^[0-9]+$') then
    return redis.error_reply('reserved stock malformed')
end

local available = tonumber(availableRaw)
local reserved = tonumber(reservedRaw or '0')
local maxValue = 1000000000

if not available or not reserved or available > maxValue
        or reserved > maxValue then
    return redis.error_reply('stock value out of supported range')
end

if available < qty then
    return 0
end

if reserved > maxValue - qty then
    return redis.error_reply('reserved stock would overflow policy limit')
end

-- Only after validation are writes allowed.
redis.call('DECRBY', KEYS[1], qty)
redis.call('INCRBY', KEYS[2], qty)
redis.call('SET', KEYS[3], rawQty, 'EX', 86400)

return 1
```

### 7.1. Đọc kết quả ở Java

| Return | Ý nghĩa | Hành động ở service |
| --- | --- | --- |
| `1` | Yêu cầu được áp dụng | Trả thành công; lưu trạng thái nghiệp vụ phù hợp |
| `2` | RequestId đã thực hiện với cùng quantity | Trả kết quả idempotent, không cập nhật lại kho |
| `0` | Không đủ tồn | Từ chối giữ chỗ; không retry dồn dập |
| Redis error | Đầu vào, kiểu dữ liệu hoặc trạng thái bất thường | Phân loại lỗi, giám sát, điều tra; không coi là thành công |

### 7.2. Vì sao đọc hết trước khi ghi?

Giả sử script làm:

```lua
redis.call('DECRBY', KEYS[1], 1)
redis.call('INCRBY', KEYS[2], 1)
```

Nếu `KEYS[2]` đang chứa `"not-a-number"`, lệnh thứ hai lỗi **sau khi lệnh đầu đã trừ số lượng**. Redis **không tự rollback** lệnh đầu chỉ vì script lỗi runtime.

Trong script mẫu đầy đủ, lệnh `GET` đối với cả ba key và kiểm tra định dạng diễn ra **trước lần ghi đầu tiên**. Điều này giảm đáng kể lỗi một phần do dữ liệu sai kiểu, dù không loại bỏ mọi rủi ro vận hành như lỗi bộ nhớ hoặc những loại lỗi môi trường hiếm gặp.

### 7.3. Vì sao dùng DECRBY và INCRBY thay cho SET của số mới?

Hai lệnh số nguyên có semantics rõ và thông thường **giữ TTL đang có** trên key, không thay value bằng `SET` khiến TTL có thể bị xóa. Đầu vào đã bị giới hạn tránh overflow miền nghiệp vụ.

Marker dùng `SET ... EX 86400` cố ý có TTL 24 giờ. Cần chọn TTL **dài hơn cửa sổ retry** và bảo đảm marker chưa hết hạn nếu cùng request có thể được gửi lại. Nếu marker hết hạn trước lần retry, script có thể **áp dụng lại**.

### 7.4. Hạn chế của idempotency marker đơn giản

Script mẫu chỉ lưu quantity dưới marker, chưa lưu fingerprint toàn bộ request: userId, orderId, SKU, loại thao tác và schemaVersion phải được ràng buộc bởi **cách tạo marker key** và contract của service. Nếu một request ID bị tái sử dụng sai cho nghiệp vụ khác, chỉ so quantity là chưa đủ.

Trong production, nên lưu dấu vân tay request chuẩn hóa, trạng thái và thời hạn tương thích với retry, đồng thời xem xét bảo đảm bền vững của nguồn dữ liệu chính.

## 8. Gọi EVAL với KEYS cùng hash slot

Đoạn script đầy đủ có thể được lưu trong resource của ứng dụng Java rồi gửi qua `EVAL`. Để dễ học, thử phiên bản ngắn trong Redis CLI:

```redis
EVAL "local q=tonumber(ARGV[1]); local a=tonumber(redis.call('GET',KEYS[1])); local r=tonumber(redis.call('GET',KEYS[2])); if not q or q<1 or q%1~=0 then return redis.error_reply('bad quantity') end; if not a or not r then return redis.error_reply('bad state') end; if a<q then return 0 end; redis.call('DECRBY',KEYS[1],q); redis.call('INCRBY',KEYS[2],q); return 1" 2 demo:lua:{sku42}:available demo:lua:{sku42}:reserved 2
```

Trên dữ liệu lab `available=5`, `reserved=0`, kết quả kỳ vọng:

```text
EVAL -> 1
GET demo:lua:{sku42}:available -> "3"
GET demo:lua:{sku42}:reserved  -> "2"
```

**Lưu ý:** lệnh rút gọn chỉ để minh họa tính nguyên tử; nó **chưa có idempotency** và chưa kiểm tra toàn bộ trường hợp dữ liệu sai kiểu trước ghi như script đầy đủ ở mục 7. Không dùng bản rút gọn cho luồng đặt hàng production.

### 8.1. Test request lặp

Với script **đầy đủ**, sử dụng marker cố định cho cùng một request:

```text
Lần 1:
  EVAL <script> 3 availableKey reservedKey idemKey 2
  -> 1

Lần 2, cùng idemKey và quantity 2:
  EVAL <script> 3 availableKey reservedKey idemKey 2
  -> 2

Lần 3, cùng idemKey nhưng quantity 3:
  -> Redis error: reused request ID
```

Các chuỗi `<script>`, `availableKey`,... là **ký hiệu thay thế**, không phải dòng CLI chạy nguyên xi. Việc chạy thực tế có thể thực hiện qua Java hoặc nạp source đầy đủ cho `EVAL`.

## 9. Giới hạn Redis Cluster cho Lua

### 9.1. Không dùng script xuyên hai slot

Mẫu key:

```text
demo:lua:{sku42}:available  -> slot của sku42
demo:lua:{sku43}:available  -> slot của sku43
```

Cố gọi script tham chiếu hai key khác slot:

```redis
EVAL "return redis.call('MGET', KEYS[1], KEYS[2])" 2 demo:lua:{sku42}:available demo:lua:{sku43}:available
```

trong Redis Cluster chuẩn sẽ không thực hiện thành một thao tác đa slot hợp lệ. Khi hai tag khác nhau, thông thường server/client báo `CROSSSLOT`.

**Không cố bắt lỗi này bằng cách gửi cùng script sang một node khác.** Phân phối key dựa vào slot, không phải địa chỉ của node đang được kết nối.

### 9.2. Lua không phải cơ chế cross-slot transaction

Một số thiết kế sai thường gặp:

- Dùng `ARGV` đưa vào các tên key khác slot rồi gọi `redis.call`.
- Dùng `KEYS` để quét key trong script rồi đọc các tên tìm được.
- Gọi `EVAL` lần lượt trên nhiều node và coi kết quả là một transaction.
- Dùng `FCALL` thay `EVAL` rồi mặc nhiên nghĩ Functions được quyền vượt qua giới hạn slot.
- Thêm hash tag giống nhau cho **mọi** tài khoản toàn hệ thống chỉ để một script xử lý được tất cả, gây hot slot.

Nếu dữ liệu phải được chia trên nhiều slot, dùng orchestration, Saga, outbox hoặc chọn một kho giao dịch phù hợp khi cần tính nguyên tử mạnh xuyên thực thể.

### 9.3. Không dùng KEYS/SCAN để đi tìm key trong script

Một script quét keyspace để tìm key cần cập nhật có nhiều vấn đề:

1. Khó bảo đảm danh sách key được khai báo trước và cùng slot.
2. Có thể làm thời gian chạy tăng không kiểm soát.
3. Redis bị chặn phục vụ client khác trong quá trình script chạy.
4. Khó kiểm thử tính đúng đắn khi topologies và tập key thay đổi.

Hãy để **ứng dụng Java tính trước danh sách key**, xác nhận cấu trúc và truyền đúng qua `KEYS[]`. Nếu danh sách quá lớn, cân nhắc phân rã tác vụ hoặc đổi mô hình dữ liệu.

## 10. Redis Functions: thư viện có tên và vòng đời rõ hơn

Redis Functions (Redis 7.0+) là cách triển khai logic Lua thành **thư viện function được quản lý bởi Redis**, thay vì gửi source script hoặc chỉ dựa vào script cache.

Một thư viện Lua có thể khai báo:

```lua
#!lua name=inventorylib
redis.register_function('get_available', function(keys, args)
    local value = redis.call('GET', keys[1])
    return value or false
end)
```

Lưu nội dung trên trong một file UTF-8, ví dụ `inventorylib.lua`, và nạp vào Redis bằng chức năng `FUNCTION LOAD`. Ví dụ cách nạp với redis-cli qua stdin trên môi trường lab:

```bash
redis-cli -h 127.0.0.1 -p 7000 -x FUNCTION LOAD < inventorylib.lua
```

Tên `inventorylib.lua` là file **minh họa trong quy trình triển khai của người học**; bài này không yêu cầu tạo thêm file trong repository. Với Redis Cluster, phải có quy trình triển khai thư viện tới **các primary node cần sử dụng**, không giả định nạp ở một primary sẽ tự phân phối tới mọi primary khác.

Gọi function bằng:

```redis
FCALL get_available 1 demo:lua:{sku42}:available
```

Cú pháp chung:

```text
FCALL functionName numkeys [key ...] [arg ...]
```

Tương tự `EVAL`, các key phải được khai báo tường minh và tuân thủ slot. `FCALL` không tự giải quyết giao dịch xuyên slot.

### 10.1. Đọc-only function với FCALL_RO

Nếu function chỉ đọc, có thể đăng ký với flag `no-writes`:

```lua
#!lua name=inventory_readlib

redis.register_function{
    function_name = 'available_ro',
    callback = function(keys, args)
        return redis.call('GET', keys[1]) or false
    end,
    flags = {'no-writes'}
}
```

Sau khi nạp thư viện, gọi:

```redis
FCALL_RO available_ro 1 demo:lua:{sku42}:available
```

`FCALL_RO` là API chỉ đọc; server cần function được đánh dấu và thực hiện theo các ràng buộc tương ứng. **Không đánh dấu một function có lệnh ghi là `no-writes`** để đi vòng ACL/replica.

### 10.2. Script và Function giống/khác nhau gì?

| Tiêu chí | Lua qua EVAL/EVALSHA | Redis Functions |
| --- | --- | --- |
| Cách chạy | `EVAL` hoặc `EVALSHA` | `FCALL` hoặc `FCALL_RO` |
| Định danh | Source hoặc SHA1 của script | Tên function trong thư viện |
| Triển khai | Client gửi source/nạp vào cache | Deploy thư viện bằng `FUNCTION LOAD` |
| Vòng đời | Script cache có thể mất/evict | Function được quản lý và persistence cùng dữ liệu Redis phù hợp |
| Key trên Cluster | Các key liên quan phải khai báo, cùng slot | Cùng quy tắc key và slot |
| Nguyên tử khi thực thi | Có, không lệnh khác xen vào | Có, theo ngữ nghĩa thực thi function |
| Rollback runtime error | Không tự rollback | Không tự rollback |
| Quản trị | Cache/script source và `NOSCRIPT` | Danh mục library, version/deploy, `FUNCTION LIST`/`FUNCTION DELETE` |

Với tác vụ đơn giản ít thay đổi, EVAL/EVALSHA đủ dùng. Với nhiều chức năng tái sử dụng và cần quản lý triển khai độc lập, Functions có lợi thế về tên thư viện và lifecycle.

### 10.3. Versioning thư viện Function

Không tự ý `FUNCTION LOAD REPLACE` một thư viện đang được nhiều service sử dụng mà không kiểm tra tương thích. Nên:

- Tài liệu hóa contract `KEYS`, `ARGV`, giá trị trả về và lỗi.
- Gắn version vào tên thư viện/function hoặc có chiến lược backward compatibility.
- Kiểm thử trên một Cluster thử nghiệm tương đương production.
- Roll out tới các primary theo kế hoạch, xác minh `FUNCTION LIST`.
- Chỉ chuyển client dùng function mới khi các node cần thiết đã có library phù hợp.
- Có kế hoạch rollback hoặc triển khai song song khi API thay đổi.

Function được lưu với persistence/replication theo cơ chế Redis, nhưng việc triển khai trên nhiều primary độc lập vẫn là trách nhiệm vận hành cần kiểm soát.

## 11. Script lâu: CPU, blocking và giới hạn thời gian

Trong thời gian Lua script đang thực thi, Redis không cho lệnh của client khác xen vào việc thực thi script đó. Đây là ưu điểm về tính nguyên tử **và cũng là một rủi ro vận hành**.

Một script với vòng lặp lớn:

```lua
-- Không chạy trong production: ví dụ phản diện.
local total = 0
for i = 1, 100000000 do
    total = total + i
end
return total
```

có thể làm Redis ngừng phản hồi bình thường trong thời gian đáng kể. Redis có cấu hình `lua-time-limit` để nhận biết script chạy lâu; khi script vượt ngưỡng, server có thể xử lý lệnh điều khiển nhất định nhưng **không tự coi timeout là rollback an toàn**.

### 11.1. SCRIPT KILL và ranh giới an toàn

`SCRIPT KILL` có thể kết thúc một script đang chạy **nếu script chưa thực hiện lệnh ghi**. Nếu script đã làm thay đổi dữ liệu, việc giết script theo cơ chế thông thường bị hạn chế để tránh tạo một kết thúc tùy tiện sau khi đã ghi một phần.

Không dựa vào việc “quá thời gian thì Redis chắc chắn tự giết script và khôi phục dữ liệu”. Điều này sai cả về khả dụng lẫn tính toàn vẹn.

### 11.2. Hạn chế số thao tác Redis trong script

Một script tốt nên có:

- Số key cố định hoặc giới hạn nhỏ.
- Số thao tác `redis.call` được dự đoán được.
- Không chạy vòng lặp theo một mảng đầu vào không được giới hạn.
- Không gửi hàng trăm nghìn ID trong một lần `EVAL`.
- Không trả một mảng khổng lồ làm đầy bộ nhớ client.
- Theo dõi latency P95/P99 và số lỗi runtime theo tên script/function.

Nếu phải xử lý nhiều triệu event, hãy phân batch ở tầng ingest và dùng cấu trúc Redis thích hợp; không dồn toàn bộ xử lý vào một Lua script dài.

## 12. Lua error, redis.pcall và rủi ro ghi một phần

### 12.1. Lỗi trước khi ghi

```lua
local raw = redis.call('GET', KEYS[1])
if not raw or not tonumber(raw) then
    return redis.error_reply('invalid stock')
end
redis.call('DECRBY', KEYS[1], 1)
return 1
```

Khi dữ liệu thiếu/sai số, script trả lỗi trước khi sửa Redis. Đây là trạng thái dễ xử lý hơn.

### 12.2. Lỗi sau khi ghi

```lua
redis.call('DECRBY', KEYS[1], 1)
redis.call('INCRBY', KEYS[2], 1)
```

Nếu `KEYS[2]` chứa dữ liệu không phải số nguyên, lệnh thứ hai lỗi nhưng `KEYS[1]` **đã bị trừ**. “Atomic execution” không có nghĩa “all-or-nothing rollback”.

### 12.3. Gói lỗi nghiệp vụ thành mã rõ ràng

Phân biệt:

- `0`: nghiệp vụ hợp lệ nhưng không đủ điều kiện (ví dụ không đủ hàng).
- `1`: đã cập nhật thành công.
- `2`: request trùng đã được xử lý thành công trước đó.
- Redis error: dữ liệu sai schema, sai tham số, sai kiểu hoặc lỗi môi trường.

Không được bắt mọi exception từ Redis và biến thành `0`. Làm vậy biến sự cố hạ tầng thành một quyết định nghiệp vụ giả.

### 12.4. Lỗi cú pháp khi load và runtime

Script chưa load được do lỗi cú pháp **khác** script đã load được nhưng gặp `WRONGTYPE`, overflow hoặc data invariant sai lúc chạy. Bộ test nên kiểm tra riêng hai loại, không chỉ test path “trả thành công”.

## 13. Idempotency và retry dưới timeout

Giả sử service Java gửi lệnh giữ chỗ:

```text
Java -> EVAL -> Redis áp dụng qty=2
Redis -> trả 1, nhưng response bị mất do mạng
Java -> timeout, không biết kết quả đã thực thi chưa
Java -> retry EVAL
```

Nếu không có idempotency marker, số kho có thể bị trừ **lần thứ hai**.

Với script đầy đủ ở mục 7, khi retry bằng **cùng marker**, Redis trả `2` và không thay đổi số lượng.

### 13.1. Chọn một requestId duy nhất

Request ID nên được tạo tại ranh giới nghiệp vụ và giữ nguyên qua các lần thử lại của **cùng một yêu cầu**. Không tạo UUID mới cho mỗi lần retry của một yêu cầu đã có ID, vì làm như vậy sẽ đánh mất khả năng nhận diện trùng lặp.

### 13.2. Marker phải cùng hash slot

```text
demo:lua:{sku42}:available
demo:lua:{sku42}:reserved
demo:lua:{sku42}:idem:req-001
```

Nếu marker bị đặt thành `idem:req-001` (không có hash tag giống hai key kia), script ba key có thể gây `CROSSSLOT`. Một lỗi key-builder nhỏ có thể phá hỏng cả thiết kế nguyên tử.

### 13.3. TTL của marker phải phù hợp retry

Nếu marker hết hạn sau 5 phút nhưng các request có thể được retry sau 2 giờ, cùng request sẽ được xem là mới và có thể được áp dụng lần nữa. Chọn TTL theo cửa sổ retry, SLA và retention của luồng sự kiện; nếu cần chống trùng lâu dài, có thể cần nguồn lưu trạng thái bền vững hơn.

### 13.4. Khi nào retry an toàn?

| Tình huống | Phản ứng |
| --- | --- |
| `CROSSSLOT` | Sửa data model/key builder; retry nguyên lệnh không giải quyết được |
| `MOVED` | Cluster-aware client cập nhật slot map/routing |
| `ASK` | Chuyển hướng tạm qua cơ chế `ASKING` của client |
| `TRYAGAIN` | Retry có backoff và giới hạn, xem xét resharding |
| `NOSCRIPT` | Nạp hoặc gửi lại script qua cách client hỗ trợ |
| Timeout sau lệnh ghi | **Không chắc đã thực thi**; retry chỉ khi idempotent hoặc có reconciliation |
| `WRONGTYPE` | Điều tra dữ liệu/sai schema, không retry vô hạn |
| `EXEC`/script nghiệp vụ trả 0 | Không đủ điều kiện, thường không phải lỗi mạng |

## 14. MOVED, ASK và TRYAGAIN trong Cluster

Redis Cluster có thể trả redirect khi client gửi lệnh tới node không chịu trách nhiệm cho slot:

- **`MOVED`:** slot thuộc node khác; cập nhật tuyến dài hạn.
- **`ASK`:** slot đang di chuyển; chuyển hướng tạm và gửi `ASKING` theo giao thức phù hợp.
- **`TRYAGAIN`:** trạng thái tạm thời, có thể xảy ra trong giai đoạn resharding khi thao tác không thể hoàn tất ngay.
- **`CROSSSLOT`:** các key khai báo khác slot; thường là lỗi thiết kế, không phải redirect.

Ví dụ hai key cùng tag đang ở giữa resharding: key A đã chuyển tới node đích trong khi key B vẫn ở nguồn. Một script dùng cả hai key **có thể tạm thời không thực thi được**, dù hai key có cùng slot. Vì vậy “cùng slot” là điều kiện về mô hình dữ liệu, không phải bảo đảm 100% khả dụng ở mọi thời điểm.

### 14.1. Client không tự cứu mọi lỗi

Client có hỗ trợ Cluster giảm nhiều lỗi routing, nhưng không sửa được:

- Script truy cập key ngoài danh sách khai báo.
- Script có key khác slot.
- Logic retry không idempotent.
- Script chạy quá lâu.
- Script ghi một phần rồi lỗi runtime.
- Library Function chưa được deploy trên node phù hợp.

Đừng chuyển toàn bộ lỗi thành một vòng lặp retry vô hạn.

## 15. Redis Functions và quyền truy cập

Scripts và Functions là cách chạy logic có khả năng ghi phía Redis. Một API chỉ đọc nên dùng:

- `EVAL_RO`/`EVALSHA_RO` khi phù hợp và phiên bản hỗ trợ.
- `FCALL_RO` với function được đăng ký `no-writes`.

Giới hạn quyền bằng **Redis ACL**, namespace và user của service. Không cấp quyền `FUNCTION LOAD`/`FUNCTION DELETE` cho mọi ứng dụng runtime nếu chỉ cần gọi function đã deploy.

Nhớ rằng Redis Functions có quyền thực thi các lệnh theo danh sách cho phép và quyền của user. Không sử dụng function như cách bỏ qua kiểm soát phân quyền của nghiệp vụ.

### 15.1. Cảnh giác với dữ liệu nhạy cảm trong log

Script nhận `KEYS` và `ARGV`, có thể chứa tên tài khoản, mã yêu cầu hoặc tham số. Đừng ghi toàn bộ arguments ra log/trace nếu chúng chứa token, thông tin cá nhân hoặc dữ liệu nhạy cảm.

Các mã lỗi mà script trả nên ngắn gọn, có ý nghĩa nhưng **không làm lộ** tài liệu hoặc nội dung của key ngoài quyền.

## 16. Kiểm thử đồng thời: phải dùng nhiều client thật

Một lần gọi script thành công không chứng minh logic đúng dưới concurrency. Cần tạo nhiều kết nối/tác vụ đồng thời với **cùng key** và xác minh invariant sau khi tất cả kết thúc.

### 16.1. Thiết kế bộ test cho tồn kho

Khởi tạo:

```text
available = 100
reserved  = 0

200 yêu cầu độc lập
mỗi yêu cầu qty = 1
mỗi yêu cầu có requestId/marker riêng
```

Trong môi trường ổn định, không có lỗi mạng/hạ tầng và mọi request được gửi đúng một lần:

- Số yêu cầu trả `1` không thể vượt quá **100**.
- Những yêu cầu còn lại trả `0` vì không đủ hàng.
- `available >= 0` ở mọi thời điểm được quan sát sau lệnh.
- `available + reserved = 100`.
- `reserved = số request thực sự được chấp nhận`.
- Gửi lại một request đã thành công bằng **cùng marker** trả `2`, không thay tổng.
- Dùng marker đã thành công với quantity khác phải bị từ chối.

Đây là **bất biến cần kiểm thử**, không phải chỉ một ảnh chụp log cho thấy “không có exception”.

### 16.2. Lập kế hoạch test

| Test case | Cách tạo tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Một request hợp lệ | qty=2, available đủ | Trả 1, hai số thay đổi đúng |
| Không đủ hàng | qty > available | Trả 0, không thay số |
| Request trùng | Cùng marker và qty | Trả 2, không ghi thêm |
| Trùng ID nhưng dữ liệu khác | Cùng marker, qty khác | Redis error |
| Concurrent last-unit | 20 client tranh 1 đơn vị | Đúng một lần thành công |
| 200 request / 100 đơn vị | 200 marker riêng | Không oversell, tổng không đổi |
| Sai kiểu reserved | `SET reserved invalid` trước call | Lỗi trước ghi, available giữ nguyên |
| Thiếu available | Xóa key available | Lỗi trước ghi |
| Key ở slot khác | Đổi tag marker | `CROSSSLOT` hoặc lỗi tương ứng |
| Timeout rồi retry | Cố ý gây mất response tại client/proxy thử nghiệm | Dùng cùng marker không nhân đôi |
| Reshard đang chạy | Di chuyển slot trong Cluster lab | Client xử lý redirect/retry đúng, không làm sai dữ liệu |
| Function chưa nạp ở node đích | Chạy `FCALL` trên node thiếu library | Xử lý deploy/missing function rõ ràng |

### 16.3. Chạy thử last-unit với hai terminal

Trên Redis Cluster lab:

```redis
SET demo:lua:{sku99}:available 1
SET demo:lua:{sku99}:reserved 0
```

Tại hai terminal, chuẩn bị hai lời gọi `EVAL` cùng key tồn kho, **marker khác nhau**; gửi gần như đồng thời.

Nếu script thực hiện kiểm tra tồn kho và cập nhật **trong cùng một lần chạy**, chỉ một request thành công; request còn lại nhìn thấy số tồn đã giảm và trả `0`.

Dùng script đầy đủ hoặc adapter Java, không dùng chuỗi `GET` rồi `DECRBY` từ hai terminal làm giải pháp cuối: đó chính là race condition muốn loại bỏ.

### 16.4. Không gán mọi thất bại cho race condition

Nếu test bất ngờ báo lỗi, hãy phân loại:

- Dữ liệu lab chưa được reset, marker của run trước còn TTL.
- Keys không cùng hash slot.
- Lua trả lỗi validation/WRONGTYPE.
- Lỗi connection/timeout, client chưa chắc request đã được áp dụng.
- `NOSCRIPT` hoặc function chưa nạp.
- Resharding/redirect.
- Bug thật trong logic cân bằng tồn kho.

Chỉ sau khi xác nhận nguyên nhân mới sửa code; không tăng số lần retry bừa bãi để “test xanh”.

## 17. Harness Java: tạo tranh chấp bằng ExecutorService

Để đo concurrency lặp lại, có thể dùng `ExecutorService` trong Java với một adapter thực hiện lời gọi Redis Cluster. Adapter tách riêng API Jedis/Lettuce khỏi phần kiểm tra invariant.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ConcurrentReservationTest {
    public interface ReservationGateway {
        // 0 insufficient, 1 applied, 2 duplicate
        long reserve(String requestId, long quantity) throws Exception;
        long available() throws Exception;
        long reserved() throws Exception;
    }

    public static void run(ReservationGateway gateway) throws Exception {
        int numberOfRequests = 200;

        ExecutorService pool = Executors.newFixedThreadPool(24);
        try {
            List<Callable<Long>> jobs = new ArrayList<>();
            for (int i = 0; i < numberOfRequests; i++) {
                final int id = i;
                jobs.add(() -> gateway.reserve("req-" + id, 1));
            }

            // invokeAll starts work on several worker threads.
            List<Future<Long>> results = pool.invokeAll(jobs);

            int applied = 0;
            int insufficient = 0;
            for (Future<Long> future : results) {
                long result = future.get();
                if (result == 1) {
                    applied++;
                } else if (result == 0) {
                    insufficient++;
                } else {
                    throw new AssertionError("Unexpected result " + result);
                }
            }

            if (applied != 100 || insufficient != 100) {
                throw new AssertionError(
                    "expected 100 applied + 100 insufficient");
            }

            long available = gateway.available();
            long reserved = gateway.reserved();

            if (available != 0 || reserved != 100) {
                throw new AssertionError(
                    "inventory invariant broken: " + available
                    + " / " + reserved);
            }

            long repeated = gateway.reserve("req-0", 1);
            // req-0 might have failed if it lost the race.
            // This assertion is only valid if req-0 was accepted;
            // a real test must record each request's original result.
            System.out.println("Retry req-0 result = " + repeated);
        } finally {
            pool.shutdownNow();
        }
    }
}
```

**Điều kiện để test trên có giá trị:** mỗi lần chạy phải dùng key **mới hoặc đã reset sạch**, bao gồm mọi marker, và phải có `available=100`, `reserved=0`. Không chạy các tác vụ khác cùng dữ liệu lab trong lúc đo.

Đoạn code trên tách gateway thành interface để có thể kiểm thử với Jedis Cluster, Lettuce Cluster hoặc một client khác. Phần assert tổng chỉ áp dụng khi toàn bộ 200 request được thực thi bình thường, không có lỗi môi trường hoặc cancel. Nếu test bị timeout, nên phân loại outcome thành **unknown** và reconciliation, không mặc nhiên coi đó là `0`.

### 17.1. Kiểm thử retry chính xác hơn

Muốn khẳng định một request trùng không ghi lại:

1. Ghi nhớ `requestId` đã trả **1**.
2. Gọi lại **cùng `requestId` và quantity**.
3. Xác nhận trả `2`.
4. So sánh `available` và `reserved` trước/sau retry, phải **không đổi**.
5. Gửi cùng `requestId` với quantity khác; kỳ vọng lỗi.
6. Lặp lại trên nhiều request thành công, không chỉ một ID chọn tùy ý.

Trong một test tự động, nên lưu `Map<requestId, originalResult>` để tránh dùng marker của request đã trả 0 làm oracle cho case duplicate.

## 18. Tích hợp Jedis Cluster với EVAL: nguyên tắc

Một ứng dụng Java dùng Jedis cần **cluster-aware client** và phải truyền danh sách key đúng quy định. Ví dụ ý tưởng:

```java
// Pseudocode API call; adapt to Jedis version in the project.
String available = "demo:lua:{sku42}:available";
String reserved = "demo:lua:{sku42}:reserved";
String marker = "demo:lua:{sku42}:idem:req-001";

// 'luaSource' is the full content of the validated reserve-stock.lua.
Object reply = cluster.eval(
    luaSource,
    3,
    available,
    reserved,
    marker,
    "2"
);
```

Chữ ký `eval` của `JedisCluster`/`RedisClusterClient` có thể khác giữa các phiên bản Jedis. Mẫu trên minh họa **contract của Redis**: source, `numkeys=3`, ba key, rồi một `ARGV`; hãy dùng overload chính thức theo dependency thực tế.

Trước khi gọi:

- Dùng key builder thống nhất để ba key **chứa cùng tag**.
- Không truyền tên key ở phần `ARGV`.
- Không dùng một đối tượng kết nối Redis đơn lẻ gửi tới node tùy ý rồi tự coi Cluster redirect sẽ giải quyết mọi lỗi.
- Có timeout, giới hạn retry và đo latency.
- Chỉ tự động retry thao tác ghi khi có **marker idempotency phù hợp**.
- Xác minh phản hồi số nguyên và lỗi Redis ở adapter; không ép mọi kết quả thành boolean.

### 18.1. Key builder cho một SKU

```java
public final class InventoryKeys {
    private InventoryKeys() {}

    private static String tag(String skuId) {
        if (skuId == null || !skuId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        return "{sku:" + skuId + "}";
    }

    public static String available(String skuId) {
        return "prod:shop:inventory:" + tag(skuId) + ":available";
    }

    public static String reserved(String skuId) {
        return "prod:shop:inventory:" + tag(skuId) + ":reserved";
    }

    public static String marker(String skuId, String requestId) {
        if (requestId == null
                || !requestId.matches("[A-Za-z0-9_-]{1,100}")) {
            throw new IllegalArgumentException("Invalid request ID");
        }
        return "prod:shop:inventory:" + tag(skuId)
            + ":idem:" + requestId;
    }
}
```

Những tên key cùng SKU được hash trên tag `sku:ID`, còn marker khác requestId vẫn cùng slot. Không để mã người dùng chứa `{`/`}` tùy ý làm sai hash tag.

## 19. Kiểm thử Cluster khi có resharding

Một bộ test chỉ chạy trên Cluster **đã ổn định** chưa đủ để chứng minh adapter xử lý topology change.

### 19.1. Chuẩn bị

- Redis Cluster thử nghiệm có ít nhất vài primary.
- Dữ liệu lab có prefix riêng; tuyệt đối không di chuyển slot production để thử một bài học.
- Xác định slot của key bằng `CLUSTER KEYSLOT`.
- Có cluster-aware client, logging chuyển hướng/độ trễ và khả năng quan sát cluster.
- Có snapshot dữ liệu hoặc cách reset lab khi test bị ngắt.

### 19.2. Kịch bản

Trong lúc nhiều thread Java gửi script trên **cùng tag**, tiến hành reshard slot đó theo quy trình vận hành của Cluster lab. Quan sát:

1. Những lần gọi đã nhận reply thành công.
2. Những lần nhận `ASK`/`MOVED`/`TRYAGAIN`.
3. Những lần timeout khiến trạng thái outcome chưa rõ.
4. Việc client làm mới slot map và retry theo giới hạn.
5. Marker idempotency sau khi topology ổn định.
6. Tổng available + reserved và số request thực sự được chấp nhận.

Không đòi hỏi **zero exception** trong lúc reshard; yêu cầu quan trọng hơn là **không làm sai invariant**, xử lý lỗi xác định và phục hồi được.

### 19.3. Function deployment phải đi cùng topology

Nếu dùng `FCALL` và library chưa tồn tại ở primary mới, ứng dụng có thể gặp lỗi function không được định nghĩa. Vì vậy, quy trình quản lý Functions cần xét tất cả primary trong Cluster và khi thay đổi node/triển khai.

## 20. Khả năng quan sát và xử lý sự cố

| Tín hiệu | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| `CROSSSLOT` | Key builder sai tag; key động không khai báo | In danh sách key đã làm sạch dữ liệu nhạy cảm, chạy `CLUSTER KEYSLOT` |
| `NOSCRIPT` | Script cache không có SHA1 | Nạp lại source/script với client phù hợp |
| Function not found | Library chưa deploy ở node phục vụ | Kiểm tra `FUNCTION LIST` và quy trình rollout |
| `MOVED` | Slot map client cũ, topology thay đổi | Cluster-aware routing/refresh |
| `ASK` / `TRYAGAIN` | Slot đang migrate hoặc điều kiện tạm thời | Retry bounded; kiểm tra reshard |
| `WRONGTYPE` | Key bị ghi sai loại | Điều tra nguồn ghi, không overwrite dữ liệu chưa rõ |
| Script timeout/BUSY | Logic chạy quá lâu | Giới hạn loops, xem `lua-time-limit`, profiling |
| Tồn kho âm | Sai validation hoặc non-atomic path khác can thiệp | Kiểm tra mọi writer và invariant |
| Total stock thay đổi bất thường | Event bị retry trùng, script lỗi giữa ghi | Idempotency, đối soát và log kết quả |
| Latency tăng | Hot slot, script dài, nhiều client tranh một key | Phân chia data/giảm CPU trong script |

### 20.1. Đo thời gian thực thi

Redis có các công cụ quan sát chung như `SLOWLOG GET`, `INFO commandstats` và metrics client. Kết hợp chúng với:

- Timer ở Java theo **tên script/function**, không theo hàng nghìn SHA khác nhau tùy ý.
- Số lượng outcome `applied`, `duplicate`, `insufficient`, `error`, `unknown`.
- Tỷ lệ retry và thời gian retry.
- Lỗi routing theo node/slot.
- Số vòng thử lại tối đa và số lần hết thời gian.
- Kiểm tra invariant định kỳ từ nguồn dữ liệu phù hợp.

Không ghi toàn bộ nội dung `ARGV` chứa thông tin cá nhân vào telemetry.

### 20.2. Không bỏ qua writer khác

Script chỉ bảo đảm logic **của chính script trong một lần thực thi**. Nếu một service khác tùy ý gọi `SET available -100`, invariant có thể bị phá dù script hoàn hảo. Redis ACL và kiến trúc cần hạn chế đường ghi: mọi mutation liên quan phải tuân thủ cùng contract nghiệp vụ.

## 21. Những hiểu lầm thường gặp

| Nhầm lẫn | Hệ quả | Nguyên tắc đúng |
| --- | --- | --- |
| Lua script = ACID rollback | Ghi một phần sau runtime error | Atomic execution không tự rollback |
| Có `EVAL` thì đọc/ghi được mọi key trong Cluster | `CROSSSLOT` / lỗi key access | Khai báo key và cùng slot |
| Cùng node đủ cho một script nhiều key | Multi-key vẫn bị chặn | Điều kiện là **cùng hash slot** |
| Dùng `ARGV` để truyền tên key | Sai contract Cluster/key routing | Tên key nằm trong `KEYS` |
| Function có thể xuyên slot còn Lua không thể | Lỗi tương tự | `FCALL` cũng chịu quy tắc key/slot |
| Script chạy lâu thì tự rollback | Có thể block server; không rollback | Giới hạn số thao tác và thời gian |
| `redis.pcall` làm mọi lỗi biến mất | Che giấu lỗi, trạng thái hỏng | Chỉ bắt và xử lý lỗi có chủ đích |
| Chỉ test một client đủ chứng minh chống race | Bỏ sót cạnh tranh thực tế | Dùng đa client và invariant |
| Timeout = thất bại chưa ghi | Retry gây trừ kho lần hai | Outcome unknown, dùng idempotency |
| `NOSCRIPT` là dữ liệu mất | Nhầm cache script với dữ liệu Redis | Nạp lại script theo chính sách |
| Hash tag theo cả tenant luôn tốt | Hot slot | Tag theo đơn vị cần atomic nhỏ nhất |
| `EVALSHA` luôn có trên mọi node | Lỗi khi failover/node mới | Xử lý thiếu cache |
| `FCALL` chỉ cần deploy tại một primary | Các primary khác có thể thiếu library | Roll out/thẩm tra per primary |
| Số request applied là đủ kiểm thử | Không bắt được reserved/available sai | So sánh invariant, retry, duplicate |
| Pipeline là transaction thay Lua | Các lệnh có thể bị xen/trượt | Pipeline không tạo nguyên tử |
| Script có thể gửi email như bước nguyên tử | Side effect ngoài Redis không rollback | Dùng outbox/Saga nếu cần |
| Key có tag giống nhau thì mọi lúc không lỗi | Reshard vẫn có thể tạm `TRYAGAIN` | Retry bounded và quan sát migration |

## 22. Bài thực hành Redis CLI

Các bài dùng **Redis Cluster lab** và key prefix `demo:lua:`. Tuyệt đối không chạy lệnh xóa dữ liệu hoặc thao tác reshard trên môi trường đang phục vụ người dùng.

### Bài 1. Xác nhận hash slot

```redis
CLUSTER KEYSLOT demo:lua:{sku42}:available
CLUSTER KEYSLOT demo:lua:{sku42}:reserved
CLUSTER KEYSLOT demo:lua:{sku42}:idem:req-001
CLUSTER KEYSLOT demo:lua:{sku43}:available
```

**Kỳ vọng:** ba key đầu cùng slot; key có tag `sku43` không được bảo đảm trùng.

### Bài 2. Chạy Lua đọc một key

```redis
SET demo:lua:{sku42}:available 5
EVAL "return redis.call('GET', KEYS[1])" 1 demo:lua:{sku42}:available
```

**Kỳ vọng:** trả `"5"`. Giải thích vai trò của số `1` sau source script.

### Bài 3. Kiểm tra EVALSHA

```redis
SCRIPT LOAD "return redis.call('GET', KEYS[1])"
```

Lưu SHA1 trả về, sau đó chạy:

```text
EVALSHA <sha1-thuc-te> 1 demo:lua:{sku42}:available
```

**Kỳ vọng:** tương đương script vừa load trên node có cache tương ứng. Thử trên node chưa nạp (trong lab có kiểm soát) để hiểu `NOSCRIPT`.

### Bài 4. Cạnh tranh một đơn vị

```redis
SET demo:lua:{sku99}:available 1
SET demo:lua:{sku99}:reserved 0
```

Dùng **hai client** gửi cùng lúc script reserve, marker khác nhau. **Kỳ vọng:** một request trả thành công và một request không đủ hàng; `available=0`, `reserved=1`, không âm.

### Bài 5. Test idempotency

Chạy script đầy đủ với marker `demo:lua:{sku42}:idem:req-001` và quantity 2 hai lần. Kiểm tra:

- Lần đầu thành công trả `1`.
- Lần hai trả `2` mà không cập nhật thêm.
- Lần ba dùng marker cũ với quantity khác bị từ chối.

Không được tạo marker khác cho lần retry của cùng request.

### Bài 6. Sai kiểu trước ghi

```redis
SET demo:lua:{sku42}:available 5
SET demo:lua:{sku42}:reserved "invalid"
```

Chạy script đầy đủ với một marker mới. **Kỳ vọng:** lỗi trước khi ghi; `available` vẫn `5`. Khôi phục đúng dữ liệu lab trước bài sau.

### Bài 7. Key khác slot

```redis
EVAL "return redis.call('MGET', KEYS[1], KEYS[2])" 2 demo:lua:{sku42}:available demo:lua:{sku43}:available
```

**Kỳ vọng:** không thể thực thi như một thao tác cross-slot hợp lệ trên Redis Cluster chuẩn. Phân biệt lỗi thiết kế này với `MOVED`.

### Bài 8. Function chỉ đọc

Tạo library `inventory_readlib` theo mục 10, nạp trên các node cần thiết của Cluster lab, rồi:

```redis
FCALL_RO available_ro 1 demo:lua:{sku42}:available
```

**Kỳ vọng:** giá trị hiện tại của tồn kho; function không có quyền thực hiện các lệnh ghi khi được cấu hình `no-writes`.

### Bài 9. Đối chiếu invariant sau nhiều request

Reset `available=100`, `reserved=0`, xóa marker lab cũ; dùng harness Java ở mục 17 với 200 request ID riêng.

**Kỳ vọng khi mọi request thực thi bình thường:** đúng 100 `applied`, 100 `insufficient`, `available=0`, `reserved=100`. Nếu xuất hiện lỗi mạng, cần phân loại unknown và reconciliation trước khi so sánh tổng.

### Bài 10. Đánh giá một phương án sai

Một nhóm đề xuất:

```text
GET available
if available >= 1:
    DECRBY available 1
    INCRBY reserved 1
```

Hãy chỉ ra **ít nhất ba lỗi**: có khoảng trống cạnh tranh, không có chống retry trùng và không bảo đảm hai lần ghi là một lần quyết định nguyên tử. Sau đó giải thích cách script an toàn giải quyết và **giới hạn nào vẫn còn**.

## 23. Tình huống thiết kế: cập nhật trạng thái đơn hàng và outbox

Một service thanh toán cần đánh dấu đơn hàng `order42` thành `PAID` và tạo một thông báo công việc cho cùng đơn hàng.

Thiết kế key:

```text
prod:shop:order:{order42}:state
prod:shop:order:{order42}:version
prod:shop:order:{order42}:outbox
prod:shop:order:{order42}:idem:<request-id>
```

Tất cả key cùng tag `order42`. Một script có thể:

1. Nhận `requestId`, version kỳ vọng và trạng thái mục tiêu.
2. Đọc marker idempotency, trạng thái, version và kiểm tra kiểu dữ liệu.
3. Từ chối chuyển trạng thái không hợp lệ hoặc version không khớp.
4. Ghi trạng thái/version và thêm entry vào Redis Stream outbox trong cùng một lần thực thi, sau khi validate trước.
5. Ghi marker idempotency và trả mã kết quả.

**Nhưng** việc có entry trong Redis Stream outbox không đồng nghĩa email đã gửi hoặc bản ghi trong PostgreSQL đã commit. Nếu dữ liệu nguồn ở database khác, hãy áp dụng **transactional outbox ở database có transaction phù hợp**, hoặc orchestration/Saga theo yêu cầu đồng bộ.

### 23.1. Khi nào không nên dùng script này?

Nếu outbox ở một slot còn đơn hàng ở slot khác, hoặc một đơn hàng cần chuyển tiền giữa hai ví user ở hai slot, **không** gom mọi key toàn hệ thống vào cùng một hash tag để ép chạy script. Cần đánh giá lại ranh giới dữ liệu và chọn cơ chế đảm bảo phù hợp.

### 23.2. Câu hỏi kiến trúc

- Nếu script ghi trạng thái thành công rồi lỗi khi thêm outbox thì sao?
- Marker idempotency nên được tạo trước hay sau các thao tác ghi, và mỗi lựa chọn có rủi ro gì?
- Nếu Redis failover sau khi trả `1` nhưng trước khi ghi bền/replicate đủ, nguồn sự thật là gì?
- Nếu event outbox bị tiêu thụ lặp lại, consumer cần idempotency thế nào?
- Nếu hệ thống có hai version script cùng chạy, làm cách nào giữ schema tương thích?

## 24. Checklist trước khi triển khai production

1. **Đúng ranh giới:** script chỉ truy cập key đã khai báo và cùng slot trên Redis Cluster chuẩn.
2. **Key builder ổn định:** dùng hash tag theo SKU/order/queue; kiểm tra `CLUSTER KEYSLOT`.
3. **Không giấu key trong ARGV:** tên key thật đặt trong `KEYS`.
4. **Validation trước ghi:** kiểm tra số nguyên, loại key, overflow và điều kiện nghiệp vụ.
5. **Không nhầm atomic với rollback:** kiểm soát lỗi sau ghi đầu tiên.
6. **Có idempotency:** requestId cố định qua retry, marker cùng slot và TTL đủ dài.
7. **Đầu ra rõ nghĩa:** applied/duplicate/rejected/error/unknown tách biệt.
8. **Giới hạn script:** không scan keyspace, không loop theo input không giới hạn, không làm CPU nặng.
9. **Phân quyền:** user runtime chỉ có quyền lệnh/key/function cần thiết; deploy function bằng quyền quản trị riêng.
10. **Cluster-aware client:** xử lý `MOVED`, `ASK`, `TRYAGAIN`, `NOSCRIPT` và function missing.
11. **Retry có giới hạn:** timeout của thao tác ghi là trạng thái không chắc chắn, không retry mù quáng.
12. **Test nhiều client:** chạy 20–200 tác vụ cùng key, không chỉ unit test một luồng.
13. **Test invariant:** không oversell, tổng bảo toàn, duplicate không ghi lại, lỗi không làm sai số.
14. **Test lỗi dữ liệu:** wrong type, thiếu key, quantity âm/không nguyên/vượt giới hạn.
15. **Test topology:** reshard và failover trong Cluster lab, kiểm tra marker và reconciliation.
16. **Test versions:** API Jedis/Lettuce và Redis Functions phù hợp bản deploy thực tế.
17. **Quan sát được:** P95/P99 latency, error, retry, unknown outcomes và hot slot.
18. **Sẵn sàng khôi phục:** sao lưu/persistence, schema version, nguồn sự thật và quy trình đối soát.
19. **Không trộn giao dịch ngoài Redis:** dùng outbox/Saga hoặc database transaction khi cần.
20. **Không tự phá giới hạn bằng hash tag rộng:** ưu tiên phân phối dữ liệu theo ranh giới nguyên tử nhỏ nhất.

## 25. Tài liệu tham khảo chính thức

- Redis — [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/): `EVAL`, `EVALSHA`, `KEYS` và `ARGV`.
- Redis — [Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/): tổ chức thư viện, `FUNCTION LOAD`, `FCALL`.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slot, hash tag, `MOVED`, `ASK` và resharding.
- Redis — [EVAL](https://redis.io/docs/latest/commands/eval/), [EVALSHA](https://redis.io/docs/latest/commands/evalsha/), [FCALL](https://redis.io/docs/latest/commands/fcall/), [FCALL_RO](https://redis.io/docs/latest/commands/fcall_ro/): cú pháp các lệnh.
- Redis — [SCRIPT KILL](https://redis.io/docs/latest/commands/script-kill/): giới hạn kết thúc script chạy lâu.
- Redis — [Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/): khác biệt giữa nguyên tử khi thực thi và rollback.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): cách kết nối và dùng client Redis từ Java.

**Kết luận:** Lua và Redis Functions giúp gom những thao tác nhỏ thành **một lần quyết định nguyên tử phía Redis**, nhưng không biến Redis Cluster thành database giao dịch phân tán hoặc tạo rollback tự động khi script lỗi. Muốn triển khai an toàn, hãy chọn **đúng các key cùng hash slot**, khai báo qua `KEYS`, validate mọi điều kiện trước khi ghi, xử lý retry bằng idempotency và kiểm thử bằng **nhiều client đồng thời với invariant rõ ràng**. Khi kết hợp thêm giới hạn thời gian chạy, quản lý function/script cache, giám sát và phương án khôi phục, ứng dụng Java có thể dùng scripting hiệu quả mà không đánh đổi tính đúng đắn của dữ liệu.
