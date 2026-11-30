# Tính nguyên tử của một lệnh khác với chuỗi lệnh liên tiếp

Giả sử một ứng dụng Java quản lý số lượt truy cập còn lại của khách hàng trong Redis. Hai request đồng thời đều chạy `GET quota`, thấy giá trị `4`, rồi cùng thực hiện `SET quota 5`. Mỗi lệnh `GET` hoặc `SET` riêng lẻ được Redis thực thi nguyên tử trong phạm vi node xử lý, nhưng **chuỗi hai lệnh** không tự trở thành một thao tác nguyên tử. Kết quả cuối là `5` dù đã xảy ra hai lượt tăng, trong khi yêu cầu nghiệp vụ có thể mong đợi `6`.

Đây là điểm phân biệt cốt lõi của chương **Redis lưu trữ** thuộc module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module hướng dẫn Java truy cập các mô hình NoSQL document, key–value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá cách đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Riêng ở Redis, **một command được thực thi không bị command khác chen vào trên cùng execution context** không đồng nghĩa nhiều command liên tiếp, nhiều key, nhiều shard hay nhiều kho dữ liệu cùng được bảo vệ.

Sau bài học, người học có thể:

- Phân biệt **atomic command**, **read–modify–write**, **pipelining**, **MULTI/EXEC**, **WATCH**, **Lua script/Redis Functions** và **giao dịch nghiệp vụ**.
- Nhận diện lost update, check-then-act race, tạo TTL không đầy đủ, phát sinh side effect trùng và lỗi khi client mất phản hồi.
- Dùng `INCR`, `HINCRBY`, `SET NX PX` hoặc lệnh nguyên tử chuyên dụng trước khi tự ghép `GET` với `SET`.
- Thiết kế ví dụ Java với Lettuce để kiểm soát cập nhật đồng thời và thực thi Lua script; hiểu giới hạn Redis Cluster, replication/failover và durability.
- Tổ chức retry/idempotency, kiểm thử concurrency/fault injection và phân loại đúng kết quả lệnh thành công, điều kiện không đạt hoặc chưa xác định.

## 1. “Nguyên tử” là nguyên tử theo phạm vi nào?

Trong lập trình đồng thời, một thao tác **nguyên tử (atomic)** là thao tác được quan sát như một đơn vị không thể bị chia nhỏ bởi những thao tác cạnh tranh trong phạm vi bảo đảm đã định nghĩa. Trong Redis, các lệnh thông thường như `SET`, `INCR`, `HSET`, `SADD` được xử lý như những đơn vị lệnh trên instance đang thực hiện chúng. Client khác không thể chen một lệnh vào **giữa các bước logic bên trong một command nguyên tử**.

Tuy nhiên, phải xác định phạm vi:

| Khái niệm | Câu hỏi đúng | Điều không được tự suy ra |
| --- | --- | --- |
| **Atomic command** | Một lệnh có thể bị lệnh khác xen vào giữa lúc thay đổi key không? | Hai lệnh liên tiếp của cùng client không bị chen vào |
| **Atomic multi-key operation** | Một lệnh chuyên dụng có bảo đảm đổi nhiều key trên cùng node/slot không? | Các key trên nhiều shard được commit chung |
| **Atomic execution of transaction/script** | Những lệnh khác có thể xen vào lúc nhóm đang chạy không? | Mọi lệnh thành công được rollback nếu có lỗi runtime |
| **Isolation across clients** | Một read và write từ client A có bị client B đổi dữ liệu ở giữa không? | Pipeline tự cô lập |
| **Durability** | Dữ liệu đã ACK có sống sót sau crash/failover không? | Atomicity đồng nghĩa replication/persistence chắc chắn |
| **Business idempotency** | Cùng yêu cầu retry hai lần có cùng tác dụng một lần không? | `INCR` nguyên tử nên retry không làm tăng hai lần |

### Một lịch thực thi bị xen kẽ

Giả sử `counter=4`:

```text
Client A                      Redis                    Client B
   |                            |                         |
   |-------- GET counter ------>|                         |
   |<-------- 4 ---------------|                         |
   |                            |<------- GET counter ----|
   |                            |-------- 4 ------------->|
   |------ SET counter 5 ------>|                         |
   |<-------- OK --------------|                         |
   |                            |<------- SET counter 5 --|
   |                            |-------- OK ------------>|
   |                            |                         |
   |                    counter = 5 (mong đợi 6)
```

Không có command Redis nào bị “thực hiện một nửa”; sai lệch xảy ra vì **quy trình ứng dụng gồm hai command có khoảng thời gian ở giữa**. Mỗi request có thể nhìn thấy một snapshot cũ rồi ghi đè kết quả mới.

Redis thường phục vụ command theo một luồng thực thi lệnh chính trên instance, nhưng mô hình triển khai hiện đại còn có I/O threads, background tasks, modules và replication. Vì thế cách diễn đạt chính xác là **bảo đảm nguyên tử do Redis quy định cho command**, không nên dựa vào một khẳng định triển khai tuyệt đối “Redis chỉ có đúng một thread”.

## 2. Chọn một command nguyên tử trước khi ghép nhiều command

Redis có nhiều command giúp đóng gói một thao tác read–modify–write phổ biến thành một đơn vị.

| Bài toán | Cách ghép dễ gặp lỗi | Command/cách làm phù hợp hơn |
| --- | --- | --- |
| Tăng bộ đếm | `GET` rồi `SET value+1` | `INCR`, `INCRBY` |
| Tăng field số trong hash | `HGET` rồi `HSET` | `HINCRBY` |
| Chỉ tạo key nếu chưa tồn tại | `EXISTS` rồi `SET` | `SET key value NX` |
| Tạo lock có TTL | `SETNX` rồi `EXPIRE` | `SET key token NX PX ttlMs` |
| Lấy và xóa một key cùng lúc | `GET` rồi `DEL` | `GETDEL` trên phiên bản Redis hỗ trợ |
| Chuyển một mục giữa các list | `LPOP` rồi `RPUSH` | `LMOVE`/`BLMOVE` khi phù hợp |
| Thêm phần tử không trùng | `SISMEMBER` rồi `SADD` | `SADD` tự có ngữ nghĩa set uniqueness |
| Ghi nhiều key cùng node | Nhiều `SET` với hy vọng all-or-nothing | `MSET`/`MSETNX` theo phạm vi hỗ trợ |

Ví dụ:

```text
SET page:views 4
INCR page:views
INCR page:views
GET page:views
# -> "6"
```

Hai `INCR` được server áp dụng lần lượt mà không bị lost update như chuỗi `GET` + `SET` của từng client. **Nhưng** nếu client thực thi `INCR`, server tăng thành công và phản hồi bị mất, client retry `INCR` có thể tăng thêm một lần. Atomicity một command không tự tạo exactly-once ở tầng nghiệp vụ.

### `SET NX PX` loại bỏ một khoảng hở, không giải quyết mọi bài toán khóa

```text
SET lock:order:O-17 request-token-123 NX PX 10000
```

Một command duy nhất vừa kiểm tra key chưa tồn tại (`NX`), vừa tạo token và TTL 10 giây (`PX`). Nó tránh khoảng hở của hai lệnh `SETNX` rồi `PEXPIRE`, nơi process có thể chết giữa hai bước và để lại khóa không hết hạn.

Nhưng khóa TTL chỉ là **lease có thời hạn**. Nếu worker xử lý quá 10 giây, khóa có thể hết hạn và worker khác lấy được; worker cũ vẫn có thể tiếp tục ghi vào database ngoài Redis. Với tài nguyên quan trọng, cần **fencing token**, kiểm tra phiên bản ở nguồn hoặc một cơ chế điều phối khác phù hợp. Redis replication bất đồng bộ còn khiến khóa có thể không còn sau một số tình huống failover; **không coi một SET NX PX trên primary là distributed lock có bảo đảm tuyến tính tuyệt đối trong mọi topology**.

## 3. Vì sao pipeline không phải transaction?

**Pipelining** cho phép client gửi nhiều lệnh mà không phải đợi phản hồi từng lệnh. Mục tiêu chính là **giảm round-trip và tăng throughput**, không phải biến nhóm lệnh thành một transaction.

Ví dụ client gửi:

```text
SET cart:1:status OPEN
HSET cart:1:item:SKU-A quantity 2
INCR metrics:cart-updates
EXPIRE cart:1:status 600
```

Ngay cả khi client gửi bốn lệnh liên tục, Redis vẫn có thể xử lý lệnh của client khác giữa các lệnh ở những thời điểm được lịch thực thi cho phép. Nếu một command lỗi, các command khác có thể đã thành công. Nếu kết nối đứt sau khi server nhận một phần lệnh, client có thể thiếu phản hồi về tình trạng của chúng.

| Đặc điểm | Gửi từng lệnh chờ reply | Pipeline |
| --- | --- | --- |
| Số lần chờ round-trip | Nhiều | Ít hơn |
| Mỗi command có atomicity của chính nó | Có | Có |
| Nhóm lệnh all-or-nothing | Không | **Không** |
| Client khác có thể quan sát trạng thái giữa các command | Có | Có thể |
| Một lỗi runtime tự rollback các lệnh còn lại | Không | **Không** |
| Phản hồi về mọi command luôn đầy đủ sau mất mạng | Không | **Không** |

### Lettuce async cho các lệnh độc lập

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.concurrent.TimeUnit;

public final class LettuceIndependentCommands {
    public static void updateCache(RedisClient client) throws Exception {
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisAsyncCommands<String, String> commands = connection.async();

            RedisFuture<String> a = commands.set("cache:order:O-17", "PAID");
            RedisFuture<Long> b = commands.incr("metrics:order-cache-write");

            // Chờ kết quả riêng và giữ thông tin riêng cho từng command.
            String setResult = a.get(2, TimeUnit.SECONDS);
            long counter = b.get(2, TimeUnit.SECONDS);

            System.out.println(setResult + " / " + counter);
        }
    }
}
```

Ví dụ gửi lệnh async mà không đợi reply sau mỗi lệnh, tương đương một hình thức pipelining trong kết nối Lettuce. Nó **không** là transaction, không làm `SET` và `INCR` cùng commit. Đoạn mã chỉ minh họa trên hai key thử nghiệm; không được dùng để đảm bảo một write nghiệp vụ và một counter tài chính phải cập nhật all-or-nothing.

Trong ứng dụng thật cần giới hạn số lệnh in-flight, timeout tổng và xử lý từng future. Nếu `a.get(...)` throw, lệnh `b` có thể đã được server xử lý; không thể từ lỗi của một future suy luận batch hoàn toàn thất bại. Cấu hình `autoFlushCommands` của Lettuce có thể thay đổi cách gửi command để tối ưu batching, nhưng việc flush nhiều command một lần cũng không làm chúng có tính nguyên tử theo nhóm.

## 4. MULTI/EXEC: không bị xen lệnh khi thực thi, nhưng không rollback runtime error

Redis cung cấp `MULTI` và `EXEC`:

```text
MULTI
SET order:O-17:status PAID
INCR order:paid:2026-11-29
EXEC
```

Các command được xếp hàng sau `MULTI`; khi `EXEC` thực thi, Redis chạy những command đó theo thứ tự mà **không xử lý command thông thường của client khác xen vào giữa transaction** trên cùng instance. Các client khác quan sát kết quả trước hoặc sau nhóm, không quan sát trạng thái trung gian của các command đó trong quá trình `EXEC` đang thực thi.

**Giới hạn lớn:** Redis transaction không có cơ chế rollback các command đã chạy thành công khi một command **lỗi trong lúc EXEC thực thi**.

### Phân biệt lỗi trước và trong EXEC

```text
SET example:counter not-a-number

MULTI
INCR example:counter
SET example:status DONE
EXEC
```

Trong trường hợp này `INCR` có thể trả lỗi vì key không chứa số nguyên hợp lệ, nhưng `SET example:status DONE` vẫn có thể chạy thành công. Kết quả `EXEC` bao gồm phản hồi tương ứng từng command, trong đó có error reply.

Có hai loại lỗi:

1. **Lỗi lúc xếp hàng** (ví dụ cú pháp không hợp lệ): Redis có thể đánh dấu transaction không thể chạy; `EXEC` không áp dụng nhóm lệnh theo semantics của lỗi đó.
2. **Lỗi lúc thực thi** (ví dụ `INCR` trên kiểu dữ liệu không phù hợp): những command khác vẫn có thể được thực hiện; **không có rollback của các write trước đó**.

Do vậy, “các command không bị xen vào” là một ý nghĩa của atomic execution, **không đồng nghĩa ACID transaction với rollback trên mọi lỗi**.

### DISCARD và tình trạng commit mơ hồ

`DISCARD` bỏ những command đang được xếp hàng trước `EXEC` trên kết nối đó. Nó không phải lệnh “undo” một `EXEC` đã chạy.

Nếu client gửi `EXEC` rồi kết nối bị reset trước khi nhận reply, kết quả có thể **không xác định từ phía client**: server có thể đã xử lý toàn bộ nhóm. Đừng tự retry nhóm có `INCR`, `LPUSH` hay gửi notification khi chưa có idempotency.

## 5. WATCH: optimistic concurrency cho chuỗi đọc–tính–ghi

Khi quyết định mới phụ thuộc dữ liệu vừa đọc, `WATCH` hỗ trợ optimistic locking.

Quy trình:

```text
Client A                              Redis
  |
  |---- WATCH balance:U-9 ---------->|
  |---- GET balance:U-9 ------------>|       -> "100"
  |      (ứng dụng tính balance mới)
  |---- MULTI ---------------------->|
  |---- SET balance:U-9 75 --------->|       -> QUEUED
  |---- EXEC ----------------------->|       -> COMMIT hoặc ABORT
```

Trong khoảng từ `WATCH` đến `EXEC`, nếu key đang watch bị client khác thay đổi theo semantics Redis, `EXEC` sẽ từ chối thực thi transaction và trả kết quả thể hiện **transaction đã bị hủy do xung đột**. Client phải đọc lại và tính lại trên trạng thái mới. Không nên chỉ gọi lại `EXEC` cũ.

### Ví dụ hai client tranh chấp

Giả sử `balance=100`. A và B cùng `WATCH balance` rồi `GET` thấy 100. A muốn trừ 25, B muốn trừ 40.

- A chạy `MULTI; SET balance 75; EXEC` thành công.
- Vì key thay đổi, `EXEC` của B với tính toán dựa trên 100 sẽ bị abort.
- B bắt đầu vòng mới: `WATCH`, `GET` thấy 75, tính balance 35 và thử commit.
- Không có tình huống cả A/B cùng ghi theo giá trị đọc cũ nếu logic retry tuân `WATCH` đúng.

**Điều kiện:** mọi read/`WATCH`/`MULTI`/`EXEC` của một lần thử phải dùng **cùng connection logic** trong phạm vi Redis tương ứng. Không thực hiện transaction qua một pool mà mỗi bước được chọn connection khác nhau.

### Java Lettuce dùng WATCH/MULTI/EXEC

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class LettuceWatchIncrement {
    public static boolean tryIncrement(
            RedisClient client, String key) {
        // Connection dành riêng cho vòng transaction này.
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            redis.watch(key);
            String raw = redis.get(key);
            long current = raw == null ? 0L : Long.parseLong(raw);

            redis.multi();
            redis.set(key, Long.toString(Math.addExact(current, 1)));

            TransactionResult result = redis.exec();
            return result != null && !result.wasDiscarded();
        }
    }
}
```

Ví dụ giả định key vắng hoặc là chuỗi số nguyên hợp lệ, không dùng để quản lý tiền/tồn kho ở production khi chưa có kiểm tra dữ liệu và idempotency. Nếu `result.wasDiscarded()` là true, caller phải thử lại từ **`WATCH` và `GET` mới**, với retry budget/backoff. Nếu một exception xảy ra sau khi `EXEC` đã được gửi, kết quả commit có thể chưa rõ; **không** suy diễn chỉ từ exception rằng tăng chưa xảy ra. Với một phép tăng số thuần túy, `INCR` thường đơn giản và hiệu quả hơn nhiều so với `WATCH`.

### WATCH không thay thế business invariant

Kiểm tra `balance >= amount` bằng WATCH có thể tránh lost update trên key, nhưng nếu thao tác gồm trừ số dư trong Redis **và** gọi cổng thanh toán, WATCH không tạo transaction xuyên gateway. Ngoài ra, đối với khóa TTL hoặc Redis failover, worker phải cân nhắc việc hết hạn/xóa khóa và mất dữ liệu trong replication. Những bất biến tài chính vẫn cần nguồn chuẩn, idempotency key và đối soát.

## 6. Lua script: gộp check–then–act thành một lần thực thi

Lua script qua `EVAL`/`EVALSHA` cho phép chạy nhiều Redis command như một **đơn vị không bị command client khác chen vào** trong phạm vi một Redis execution node. Đây là lựa chọn phổ biến khi cần kiểm tra điều kiện rồi cập nhật nhiều trường/key mà Redis không có command dựng sẵn phù hợp.

### Trường hợp: giới hạn tối đa N request trong một cửa sổ

Cách viết dễ có race:

```text
GET rate:tenant:T-1:minute:1200   # nhận 9
if n < 10:
    INCR rate:tenant:T-1:minute:1200
    if n == 0:
        EXPIRE rate:tenant:T-1:minute:1200 60
    -> allow
```

Nếu hai request cùng đọc 9 thì cả hai có thể được cho qua dù giới hạn là 10. Ngay cả khi dùng `INCR` rồi kiểm tra giá trị trả về, **đường đặt TTL bằng `EXPIRE` riêng** vẫn có khoảng hở: process có thể chết sau `INCR` trước `EXPIRE`, khiến counter không có TTL. Một Lua script có thể gộp cả logic dưới đây.

```lua
-- KEYS[1]: quota key, phải thuộc slot phù hợp khi dùng Redis Cluster
-- ARGV[1]: số request tối đa; ARGV[2]: TTL cửa sổ (milliseconds)
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

if not limit or not ttl or limit < 1 or ttl < 1
    or limit % 1 ~= 0 or ttl % 1 ~= 0 then
  return redis.error_reply("INVALID_RATE_LIMIT_ARGUMENT")
end

local raw = redis.call("GET", KEYS[1])
local count = 0
if raw then
  count = tonumber(raw)
  if not count or count < 0 or count % 1 ~= 0 then
    return redis.error_reply("INVALID_RATE_LIMIT_COUNTER")
  end
end

if count >= limit then
  return 0 -- reject, chưa tăng
end

local nextCount = redis.call("INCR", KEYS[1])
if nextCount == 1 then
  redis.call("PEXPIRE", KEYS[1], ttl)
end

return 1 -- allow
```

Script đảm bảo hai request không cùng “chen vào” giữa phép kiểm tra `count < limit` và `INCR` trên cùng Redis node, với điều kiện script chạy thành công và không có thao tác ngoài hệ làm sai kiểu key. Nó cũng gắn TTL khi khởi tạo counter trong cùng lượt thực thi nguyên tử nhìn từ client khác.

**Đây là fixed window từ thời điểm counter được tạo**, không phải cửa sổ đồng hồ khớp đúng ranh giới phút theo múi giờ. Nếu muốn fixed bucket theo phút thực, hãy tạo key theo bucket thời gian và chọn TTL theo chính sách retention; nếu muốn sliding window/token bucket chính xác hơn, dùng thuật toán khác. Nếu key đã bị một actor khác tạo **không có TTL**, đoạn script này không tự sửa TTL; production nên quy định ownership của namespace hoặc kiểm tra `PTTL` và chính sách sửa trạng thái bất thường.

### Gọi Lua bằng Lettuce

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisFixedWindowLimiter {
    // Lưu trọn nội dung Lua ở trên thành một hằng/chương trình
    // được quản lý như một tài nguyên ứng dụng.
    private final String lua;

    public RedisFixedWindowLimiter(String lua) {
        this.lua = lua;
    }

    public boolean allow(
            RedisClient client, String key, long limit, long ttlMs) {
        if (limit < 1 || ttlMs < 1) {
            throw new IllegalArgumentException("limit and TTL must be positive");
        }
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            var redis = connection.sync();

            Long allowed = redis.eval(
                lua,
                ScriptOutputType.INTEGER,
                new String[] { key },
                Long.toString(limit),
                Long.toString(ttlMs)
            );
            return Long.valueOf(1).equals(allowed);
        }
    }
}
```

Ví dụ sử dụng Lettuce Sync API và giả định `lua` chứa nguyên văn script trong mục này. Ứng dụng thật nên tái sử dụng kết nối được quản lý, giới hạn thời gian thực thi và có quy trình version/deploy script. Khi gọi `EVALSHA`, xử lý trường hợp script cache không còn (`NOSCRIPT`) và nạp lại đúng phiên bản. Trong Redis Cluster, với script nhiều key, cung cấp các key qua `KEYS` theo quy tắc cluster và đảm bảo chúng cùng hash slot, không dựng tên key bí mật ở trong script mà cluster không thể xác định.

### Script lỗi giữa chừng không tự rollback

**Bảo đảm không bị xen lệnh không phải là rollback toàn nhóm.** Ví dụ một script:

```lua
redis.call("SET", KEYS[1], "updated")
redis.call("INCR", KEYS[2])  -- nếu key này là string không phải số -> lỗi
return 1
```

Nếu `SET` đã chạy rồi `INCR` phát sinh runtime error, Redis **không tự undo** `SET`. Vì vậy, nên:

- Validate argument và kiểu dữ liệu cần thiết **trước** khi thực hiện ghi.
- Hạn chế script phức tạp, thao tác unbounded và truy vấn lớn trong đường request.
- Với invariant quan trọng, thiết kế script sao cho sau khi bắt đầu ghi, các lệnh tiếp theo không thể gặp lỗi dự đoán được; vẫn cần recovery khi có lỗi ngoài dự kiến.
- Không coi exception của `EVAL` là bằng chứng không thay đổi key.

Redis Functions với `FUNCTION LOAD`/`FCALL` cung cấp cách quản lý logic server-side khác với ad hoc script, nhưng có cùng nguyên tắc: chạy với semantics của Redis trên node tương ứng, không tự tạo transaction ACID xuyên shard hoặc xuyên sản phẩm và không miễn trừ việc xử lý lỗi runtime.

## 7. Redis Cluster: nhiều key phải cùng phạm vi slot

Redis Cluster chia không gian key theo hash slot và phân phối lên nhiều primary node. Tính nguyên tử một command trên một node **không cho phép suy ra** mọi nhóm key ở các shard khác nhau sẽ có một transaction toàn cluster.

Ví dụ ba key:

```text
cart:{T-1:O-17}:status
cart:{T-1:O-17}:items
cart:{T-1:O-17}:version
```

Phần giữa `{...}` là **hash tag** được Redis Cluster sử dụng để quyết định hash slot. Các key trên có cùng tag `T-1:O-17` nên được định tuyến về cùng slot theo quy tắc cluster. Điều này cho phép nhiều multi-key operation/script được hỗ trợ chạy trên cùng slot, nhưng **không** biến chúng thành dữ liệu bền tuyệt đối qua mọi failover.

Ví dụ sai:

```text
SET order:O-17 PAID
SET metrics:paid:2026-11-29 142
# Hai key có thể thuộc hai slot/shard khác nhau.
# MULTI/EXEC hay Lua multi-key không tự điều phối hai shard.
```

### Thiết kế namespace phải gắn với workload

Không nên gắn **mọi key của cả tenant** vào một hash tag `{T-1}` chỉ để dễ transaction; điều đó có thể dồn toàn bộ workload tenant lớn về một slot/node, gây hotspot và hạn chế scale-out. Chọn phạm vi tag theo aggregate/đơn vị cần nguyên tử, ví dụ `{tenant:orderId}`, và xác định rõ những thao tác nào thật sự cần multi-key.

Lưu ý:

- `CROSSSLOT` là tín hiệu thường gặp khi multi-key operation/script chạm key không cùng slot.
- Lệnh đơn key như `INCR` vẫn nguyên tử trên node sở hữu key; không cần chuyển mọi thứ sang hash tag.
- `WATCH` và transaction ở Redis Cluster cũng cần tuân quy tắc key/slot và hành vi của client cluster-aware.
- Trong quá trình resharding/failover có thể xuất hiện chuyển hướng `MOVED`/`ASK`; driver cần xử lý topology tương ứng. Không biến lỗi routing thành “điều kiện nghiệp vụ không đạt”.
- Hash tag tối ưu routing, **không** cung cấp transaction phân tán cho MongoDB, Cassandra hay Neo4j.

## 8. Atomicity khác durability và replication

Redis truyền thống dùng replication **bất đồng bộ**. Một command trên primary được thực thi nguyên tử với các command khác, nhưng nếu primary thất bại trước khi thay đổi tới replica được bầu mới, write đã ACK có thể không còn trên primary mới theo các tình huống được deployment hỗ trợ.

| Cơ chế | Giúp gì? | Không nên kết luận |
| --- | --- | --- |
| `SET`/`INCR` nguyên tử | Không lost update *bên trong cùng command* | Không thể mất ghi sau mọi crash |
| `MULTI/EXEC` | Không xen command khác trong nhóm EXEC trên node | Rollback runtime error; commit xuyên shard |
| Lua/Function | Atomic server-side check-then-act trong phạm vi hợp lệ | Không bao giờ có partial writes khi script lỗi |
| Redis replication | Có các bản sao dữ liệu để phục vụ failover/read scaling theo topology | Mọi ACK đã đồng bộ và persist đến mọi replica |
| `WAIT replicas timeout` | Chờ một số replica xác nhận replication offset trong khoảng thời gian cho phép | Không biến replication thành consensus/linearizability hay durable commit toàn cluster |
| RDB snapshot | Có ảnh chụp dữ liệu để khôi phục theo cấu hình | Mọi command vừa ACK đều nằm trong snapshot |
| AOF | Lưu chuỗi write theo chính sách fsync/persistence | Cứ bật AOF là không mất bất kỳ write nào |

### `WAIT` phải kiểm tra giá trị trả về

```text
SET order:O-17:status PAID
WAIT 1 1000
```

`WAIT 1 1000` yêu cầu Redis đợi tối đa khoảng 1.000 ms để **ít nhất một replica** xác nhận tiến độ replication của các write trước đó trên kết nối theo semantics Redis. Lệnh trả **số replica** đã phản hồi, không phải luôn trả thành công/không thành công đơn giản. Nếu kết quả là `0`, ứng dụng không được nói “đã được một replica xác nhận”. Ngay cả khi trả `1`, cần hiểu chính sách persistence và failover; không hứa bảo đảm bền như hệ đồng thuận chỉ từ `WAIT`.

Đừng đồng nhất “transaction Redis thành công” với “dữ liệu sẽ tồn tại sau mọi election”. Với dữ liệu quan trọng, kiến trúc phải xét RDB/AOF, replication, mất điện, version, topology, tính nhất quán khi đọc và đối soát với **nguồn có thẩm quyền**. Nhiều ứng dụng sử dụng Redis làm cache, session hay rate limiter, chấp nhận khả năng khôi phục từ MongoDB/nguồn khác; điều này cần được quy định tường minh trong SLO và rủi ro nghiệp vụ.

### Đọc từ replica cũng có thể cũ

Một command `INCR` đã trả kết quả chính xác trên primary không có nghĩa một read theo replica ngay sau đó thấy số mới. Replica lag có thể gây stale read. Khi cần read-your-writes, chọn đường đọc phù hợp hoặc giữ state/phiên bản tối thiểu ở application, không dựa vào từ “atomic”.

## 9. Retry sau timeout: một command nguyên tử vẫn có thể chạy hai lần

Đây là lỗi phổ biến trong dịch vụ Java:

```text
T0  Client gửi INCR paid-orders
T1  Redis thực thi, counter: 40 -> 41
T2  Response bị mất
T3  Client bị timeout, không biết lệnh đã thành công
T4  Client retry INCR
T5  Redis thực thi, counter: 41 -> 42
```

Lệnh `INCR` không bị race lost update, nhưng **ngữ nghĩa nghiệp vụ “một sự kiện tăng đúng một lần” đã bị vi phạm**. Phải phân biệt:

- **Atomic:** một lần thực thi có hiệu lực không bị chia nhỏ.
- **Idempotent:** cùng thao tác lặp lại có cùng kết quả trạng thái như một lần.
- **At-least-once delivery:** message/command có thể được thực thi nhiều lần.
- **Exactly-once effect:** kết quả nghiệp vụ chỉ áp dụng một lần, thường cần định danh và kiểm tra/trạng thái bền phù hợp.

### Gộp marker + counter trong Lua

Ví dụ đếm các sự kiện `OrderPaid` theo ngày khi có `eventId` ổn định; dùng hai key cùng hash slot:

```text
paid:{T-1:2026-11-29}:count
paid:{T-1:2026-11-29}:seen:event-9001
```

Script:

```lua
-- KEYS[1] = seen marker; KEYS[2] = counter; cùng hash slot
-- ARGV[1] = marker TTL (milliseconds)
local ttl = tonumber(ARGV[1])
if not ttl or ttl < 1 then
  return redis.error_reply("INVALID_TTL")
end

if redis.call("EXISTS", KEYS[1]) == 1 then
  return 0   -- event đã có marker trong thời gian retention
end

-- Giả định counter hoặc chưa có hoặc là số nguyên.
-- Kiểm tra trước khi ghi để tránh lỗi kiểu dữ liệu sau marker.
local raw = redis.call("GET", KEYS[2])
if raw then
  local count = tonumber(raw)
  if not count or count < 0 or count % 1 ~= 0 then
    return redis.error_reply("INVALID_COUNTER")
  end
end

redis.call("SET", KEYS[1], "1", "PX", ttl)
redis.call("INCR", KEYS[2])
return 1
```

Trong phạm vi một primary đang xử lý key đó, script không cho hai consumer đồng thời áp dụng cùng event khi marker còn tồn tại. Tuy nhiên, còn những giới hạn:

1. **Marker hết TTL trước khi message replay:** cùng event có thể lại được tăng.
2. **Failover mất marker nhưng counter không còn cùng trạng thái:** script không thể bảo đảm số đếm đúng trên mọi lịch sử hỏng replication.
3. **Counter bị key khác sửa/đổi TTL:** số liệu có thể drift dù script riêng luôn đúng.
4. **Script lỗi sau marker nhưng trước counter:** không có rollback tự động; ngoài kiểm tra kiểu, cần hạn chế lỗi số học/overflow, quyền Redis và môi trường.
5. **Cùng event ID nhưng payload khác:** phải so fingerprint/version nghiệp vụ, không chỉ kiểm tra marker tồn tại nếu event có nội dung quan trọng.

Đối với thanh toán, tồn kho hoặc báo cáo kế toán, thường nên dùng bản ghi nguồn có ID duy nhất (ví dụ MongoDB), outbox event và phép tính lại/đối soát thay vì xem Redis counter là **sự thật duy nhất**. Redis có thể là read model/cache của các aggregate đã xử lý theo `eventId`.

## 10. Chọn công cụ theo ranh giới nghiệp vụ

Không phải mọi tình huống cần Lua. Một bảng hướng dẫn:

| Nhu cầu | Công cụ ưu tiên xem xét | Vì sao | Điều phải kiểm chứng |
| --- | --- | --- | --- |
| Tăng một bộ đếm đơn giản | `INCR`/`INCRBY` | Một command đã giải quyết lost update | Retry idempotency, loại dữ liệu, giới hạn số |
| Tăng số trong hash | `HINCRBY` | Tránh `HGET` rồi `HSET` | Type error, overflow, namespace |
| Chỉ tạo key khi chưa có | `SET NX` | Atomic check-and-set | TTL/expiration và xử lý kết quả không tạo |
| Tạo lease có timeout | `SET NX PX` | Không có khoảng hở SETNX–EXPIRE | TTL, token, fencing, failover |
| Trừ số dư phụ thuộc điều kiện | Lua/Function hoặc `WATCH` + transaction | Kiểm tra rồi cập nhật dưới một giao thức cạnh tranh | Idempotency, dữ liệu nguồn, negative balance |
| Nhiều write không cần nguyên tử | Pipeline/async | Giảm round-trip | Partial failure, per-command results |
| Nhiều command phải không bị chen | `MULTI/EXEC` | Thứ tự thực thi nhóm | Runtime error không rollback |
| Đọc rồi tính trong Java | `WATCH` + `MULTI/EXEC` | Optimistic retry khi key bị đổi | Same connection, abort, retry budget |
| Check-then-act ở Redis server | Lua/Function | Một đoạn logic không bị command xen vào | Script errors, bounded runtime, same hash slot |
| Ghi dữ liệu bền và phát event ra nhiều kho | Transaction nguồn + outbox/CDC | Vượt khỏi phạm vi Redis atomicity | Replay, idempotent consumers, reconciliation |

### Khi nào không nên dùng Redis làm trọng tài duy nhất?

Nếu nghiệp vụ yêu cầu “không được đặt vé trùng” hoặc “chỉ một khoản tiền được trừ” dưới mọi kịch bản mất node, hãy phân tích kỹ điều xảy ra khi lease hết hạn, primary bị thay thế hoặc dữ liệu bị rollback. Đối với một invariant tồn tại bền trong MongoDB/Cassandra/Neo4j, ràng buộc uniqueness/conditional write/transaction tại **nguồn có thẩm quyền** thường quan trọng hơn một khóa Redis đơn lẻ. Redis có thể giảm tranh chấp hoặc tối ưu đường nóng nhưng không thay thế kiểm tra cuối ở nguồn.

## 11. Kiểm thử concurrent clients và failure injection

Chỉ test từng request đơn lẻ không thể tái tạo lost update. Cần **tạo hai hoặc nhiều client** thực hiện cùng thao tác cạnh tranh, đồng thời ghi nhận kết quả thực ở Redis và các hệ liên quan.

### Ma trận test

| Kịch bản | Tạo điều kiện | Oracle |
| --- | --- | --- |
| Lost update với `GET + SET` | Hai client đọc cùng giá trị rồi ghi | Final count có thể nhỏ hơn tổng số lượt tăng; chứng minh chuỗi không atomic |
| `INCR` concurrent | N client, mỗi client gọi K lần không lỗi | Final count = N×K trong một lần chạy ổn định, cùng key |
| `SET NX PX` | Hai client giành cùng lock key | Tối đa một lệnh nhận `OK` khi key chưa hết hạn; TTL được gắn |
| Process chết giữa `SETNX` và `EXPIRE` | Dùng mẫu hai command cũ trong test | Có khả năng để lại lock không TTL; phiên bản một command tránh khoảng hở đó |
| Pipeline partial failure | Ngắt response/kết nối giữa nhiều lệnh | Không coi tất cả là atomic; đối soát từng key |
| `MULTI/EXEC` runtime error | `INCR` trên string không phải số, sau đó `SET` | Command lỗi không khiến `SET` sau đó bị rollback |
| `WATCH` conflict | Hai connection watch cùng key; một connection sửa trước | Một transaction bị discard, caller retry trên giá trị mới |
| Lua rate limiter | Hai client cạnh tranh khi count=N−1 | Chỉ một request được allow theo limit trên primary |
| Lua script lỗi giữa chừng | `SET` thành công rồi `INCR` lỗi | Ghi trước lỗi vẫn tồn tại |
| Redis Cluster CROSSSLOT | Lua hai key khác hash slot | Server từ chối/cần thay chiến lược, không coi là business rejection |
| Redis replica lag | Ghi primary rồi đọc replica chậm | Read có thể stale; không suy ra atomic command bị sai |
| Primary failover sau ACK | Cô lập primary ở thời điểm kiểm soát | Đánh giá mất write, TTL/token và bảo đảm đã công bố |
| Drop response sau `INCR` | Proxy cho lệnh đến server nhưng chặn phản hồi | Retry mù có thể tăng đôi |
| Replay cùng event ID | Phát lại message nhiều lần | Marker/dedup còn hiệu lực giúp một effect, sau expiry phải có policy |
| Hai worker và lease hết hạn | Worker cũ tiếp tục sau khi worker mới lấy lock | Fencing/version ở nguồn ngăn stale worker ghi đè |

**Lưu ý an toàn:** fault injection, partition network và primary failover chỉ thực hiện trên cụm thử được cấp quyền. Redis standalone/Testcontainers đơn node phù hợp cho atomic command/Lua/WATCH, nhưng không chứng minh hành vi failover, replication hoặc Cluster.

### Test Java cho concurrent INCR

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ConcurrentRedisIncrements {
    public static void run(RedisClient client) throws Exception {
        String key = "test:atomic:counter:isolated-run";
        int clients = 8;
        int incrementsPerClient = 500;
        CountDownLatch gate = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(clients);

        try {
            // Test key chỉ thuộc namespace riêng, không dùng key production.
            try (var initial = client.connect()) {
                initial.sync().set(key, "0");
            }

            List<Future<?>> jobs = new ArrayList<>();
            for (int i = 0; i < clients; i++) {
                jobs.add(pool.submit(() -> {
                    try (StatefulRedisConnection<String, String> c =
                             client.connect()) {
                        gate.await();
                        for (int j = 0; j < incrementsPerClient; j++) {
                            c.sync().incr(key);
                        }
                    }
                    return null;
                }));
            }

            gate.countDown();
            for (Future<?> job : jobs) {
                job.get(); // Nếu có exception thì test không được báo pass.
            }

            try (var verify = client.connect()) {
                long actual = Long.parseLong(verify.sync().get(key));
                long expected = (long) clients * incrementsPerClient;
                if (actual != expected) {
                    throw new AssertionError(
                        "expected=" + expected + ", actual=" + actual);
                }
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Code minh họa dùng namespace test riêng và mỗi worker có connection riêng. Nếu test timeout, phải sử dụng timeout/deadline có giới hạn ở mức Future/driver; ví dụ tập trung vào tính đúng đắn khi các lệnh đều thành công. Nó **không chứng minh exactly-once trong tình huống network response loss** và không thay thế test failover.

### Ghi lịch sử có bằng chứng

Một test tốt lưu tối thiểu:

- `operationId`, client ID, key/tenant, command hoặc script version.
- Thời điểm invoke/response theo đồng hồ đo hợp lý, kết quả `OK`/`nil`/`QUEUED`/`EXEC`/error/timeout.
- Giá trị trước/sau, TTL/`PTTL`, mã kết quả script, trạng thái lock token.
- Redis topology (standalone, Sentinel, Cluster), phiên bản, AOF/RDB, replication và failover.
- Khi có idempotency, log event ID/payload hash và marker/ledger nguồn; không log secret.

Kết quả thử nên là `PASS`, `FAIL` hoặc `INCONCLUSIVE` khi không đủ bằng chứng về commit. Không chuyển một timeout thành “lệnh chưa chạy” hoặc coi metric tăng gấp đôi là Redis atomicity bị hỏng trước khi xem xét retry của application.

## 12. Những hiểu lầm phổ biến và cách sửa

| Nhận định dễ sai | Diễn giải đúng |
| --- | --- |
| “Redis single-threaded nên hai lệnh GET và SET của tôi là atomic” | **Mỗi lệnh** có bảo đảm riêng; client khác có thể chen **giữa hai lệnh** |
| “Pipeline nhanh hơn nên an toàn hơn” | Pipeline giảm round-trip, không thêm transaction atomic |
| “MULTI/EXEC là ACID rollback như SQL” | Không bị xen command khi EXEC nhưng lỗi runtime không rollback các lệnh thành công |
| “Lua error nghĩa là chưa ghi gì” | Một phần script có thể đã thực hiện write trước khi lỗi |
| “WATCH là lock giữ key” | WATCH là optimistic concurrency; xung đột làm EXEC abort, không khóa độc quyền |
| “INCR không bao giờ tính trùng” | INCR atomic mỗi lần gọi; retry có thể tăng nhiều lần cho một event |
| “SET NX PX tạo distributed mutex tuyệt đối” | Lease có TTL và replication/failover/race với stale worker; có thể cần fencing |
| “Dùng cùng hash tag thì tất cả key trong Cluster luôn bền vững” | Cùng slot chỉ là điều kiện để một số thao tác multi-key chạy hợp lệ |
| “WAIT một replica là đã strong consistency” | WAIT kiểm tra acknowledgment replication, không phải consensus commit |
| “Redis transaction cập nhật được MongoDB cùng lúc” | Không; dùng nguồn chuẩn và outbox/idempotent projection |
| “TTL gắn sau INCR không có vấn đề” | Client có thể chết giữa hai command, tạo counter không TTL |
| “Test 1.000 lần thành công chứng minh không có lỗi concurrency” | Cần lịch sử có oracle, fault injection, phiên bản/topology và giới hạn kết luận |

## 13. Bài tập: giỏ hàng, rate limiter và xử lý đơn thanh toán

Một ứng dụng Java bán hàng dùng:

- **MongoDB** làm nguồn chuẩn cho `Order` và `PaymentOperation`.
- **Redis** giữ cache giỏ hàng, bộ đếm số request, một lease tạm thời và số đơn thanh toán theo ngày để dashboard đọc nhanh.
- **Cassandra** lưu lịch sử event theo partition và **Neo4j** giữ các quan hệ đề xuất; chúng có thể được cập nhật sau sự kiện từ nguồn.
- Hệ thống có thể chạy Redis standalone khi phát triển, nhưng production sử dụng replication/Sentinel hoặc Redis Cluster.

Các yêu cầu:

1. Mỗi tenant được phép tối đa 100 yêu cầu tạo giỏ trong một cửa sổ 60 giây. Hai request cạnh tranh ở ngưỡng 99 không được đồng thời được cho qua.
2. Một job chỉ được giữ lease khóa xử lý đơn trong thời gian nhất định, nhưng không được dùng khóa hết hạn để ghi đè trạng thái đã được worker mới xác nhận.
3. Một sự kiện `OrderPaid(eventId)` có thể được phát lại nhiều lần do publisher/consumer retry; số đếm dashboard không được nhân đôi trong thời gian marker còn hiệu lực, và cần kế hoạch đối soát lâu dài.
4. Nếu client gửi `EXEC` hoặc `EVAL` rồi nhận timeout, hệ thống không được mặc định tất cả command chưa chạy.
5. Việc MongoDB đã commit đơn và outbox không có nghĩa Redis/Cassandra/Neo4j đã cập nhật cùng lúc.

**Nhiệm vụ:**

1. Giải thích tại sao `GET` rồi `INCR` hoặc `GET` rồi `SET` ở tầng Java không an toàn khi hai request cạnh tranh, dù mỗi command nguyên tử.
2. Đề xuất một Lua script rate limiter với kiểm tra giới hạn và tạo TTL trong cùng lượt thực thi; phân biệt fixed window và sliding window.
3. So sánh `SET NX PX` và `WATCH/MULTI/EXEC` theo nhu cầu lease so với optimistic update, nêu khi nào cần fencing token tại nguồn MongoDB.
4. Dùng hai key Redis có hash tag phù hợp và viết script khử trùng lặp theo `eventId`. Nêu giới hạn nếu marker hết TTL hoặc Redis failover.
5. Thiết kế API trả kết quả `ALLOWED`/`DENIED`/`UNKNOWN` khi Redis timeout, lựa chọn fail-open/fail-closed theo loại dịch vụ và bảo mật; không đồng nhất timeout với từ chối của rate limiter.
6. Lập ít nhất tám ca test gồm N−1 concurrent calls, pipeline disconnect, MULTI runtime error, WATCH abort, Lua error after write, failover, response loss và replay event sau TTL.
7. Giải thích vì sao chính sách thanh toán cần idempotency và conditional update ở MongoDB nguồn, không chỉ một Redis counter hoặc lease.

**Gợi ý đối chiếu:**

- Với rate limiter, Lua thực hiện `GET → check → INCR → PEXPIRE` trong một lần script. Cần kiểm tra đầu vào, key type, TTL/namespace và xử lý script error; không nhầm atomic execution với rollback tự động.
- `SET key token NX PX ttl` phù hợp lease ngắn, nhưng khi worker cũ tiếp tục sau TTL, hệ thống cần fencing/version tại nguồn để từ chối lệnh đã lỗi thời.
- `WATCH` hữu ích khi Java phải đọc/tính một giá trị rồi quyết định cập nhật, song transaction có thể bị abort nếu key thay đổi; retry phải đọc lại và có giới hạn.
- `MULTI/EXEC` không rollback một `INCR` lỗi runtime hay những lệnh `SET` thành công khác. Pipeline không cung cấp transaction.
- Consumer `OrderPaid` dùng `eventId` và marker phù hợp hash slot để giảm trùng, nhưng cần retention và reconciliation; Redis replication bất đồng bộ có thể tạo tình trạng mất marker/counter khi failover.
- MongoDB giữ transaction nguồn/outbox/operation ID; Redis làm cache hoặc projection, Cassandra/Neo4j cập nhật bất đồng bộ và có độ trễ, không chung transaction.

**Điểm cần nhớ:** tính nguyên tử của **một command Redis** bảo đảm thao tác đó không bị lệnh khác chen vào trong phạm vi node thực thi; nó **không tự bảo đảm** chuỗi nhiều command của Java nguyên tử, **không có rollback mọi lỗi runtime**, **không chống retry trùng**, và **không thay thế durability hay transaction xuyên kho**. Chọn command nguyên tử chuyên dụng, WATCH/MULTI, Lua hoặc một ranh giới nghiệp vụ khác tùy invariant, rồi kiểm tra hành vi khi concurrency, timeout và failover thật sự xảy ra.

