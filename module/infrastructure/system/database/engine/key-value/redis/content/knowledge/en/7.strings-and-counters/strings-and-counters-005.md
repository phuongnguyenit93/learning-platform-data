# INCR, DECR, INCRBY và DECRBY trong Redis

## 1. Vì sao bộ đếm Redis cần được hiểu đúng?

Redis lưu dữ liệu theo khóa–giá trị và cung cấp các cấu trúc như String, Hash, Set, Sorted Set và Streams. Một String có thể lưu văn bản, dữ liệu nhị phân hoặc **biểu diễn thập phân của một số nguyên**. Bốn lệnh `INCR`, `DECR`, `INCRBY` và `DECRBY` cho phép thay đổi trực tiếp số nguyên tại một key mà không phải tự thực hiện hai bước `GET` rồi `SET`.

Chúng thường xuất hiện trong ứng dụng Java với những nhu cầu:

- Đếm lượt xem, số lần thực hiện thao tác hoặc số request theo cửa sổ thời gian.
- Tăng/giảm số lượng trong một hệ thống có nhiều instance cùng ghi.
- Ghi nhận lượt thử đăng nhập để phục vụ cơ chế hạn chế yêu cầu.
- Tạo số thứ tự tăng dần ở phạm vi một Redis primary, khi có thể chấp nhận các giới hạn về tính bền vững và xử lý lại.
- Làm thành phần của rate limiter, thống kê gần thời gian thực hoặc bộ đếm có TTL.

Một lệnh tăng/giảm là **nguyên tử trên Redis server sở hữu key**, nhưng cả quy trình như “tăng rồi đặt thời hạn”, “trừ nếu không âm”, “kiểm tra giới hạn và cho phép request” không mặc nhiên nguyên tử nếu triển khai thành nhiều lệnh độc lập. Đây là ranh giới quan trọng giữa việc nắm cú pháp và thiết kế hệ thống đúng.

Sau bài học, người học có thể sử dụng bốn lệnh, dự đoán trạng thái khi key thiếu hoặc dữ liệu không hợp lệ, xử lý kết quả qua Lettuce/Jedis, thiết kế bộ đếm có TTL và nhận diện những trường hợp phải bổ sung transaction hoặc script.

## 2. Bốn lệnh làm gì?

| Lệnh | Cú pháp | Phép biến đổi trên giá trị hiện tại `x` | Ví dụ nếu `x = 10` |
|---|---|---|---|
| `INCR` | `INCR key` | `x + 1` | `11` |
| `DECR` | `DECR key` | `x - 1` | `9` |
| `INCRBY` | `INCRBY key increment` | `x + increment` | `INCRBY key 5` → `15` |
| `DECRBY` | `DECRBY key decrement` | `x - decrement` | `DECRBY key 5` → `5` |

Cả bốn lệnh thuộc nhóm **String commands** và có độ phức tạp thời gian được tài liệu Redis mô tả là **O(1)** đối với một lệnh. Giá trị trả về của mỗi lệnh là **số nguyên sau khi thay đổi**, không phải giá trị trước đó, và không chỉ là phản hồi `OK`.

Ví dụ thực hành độc lập trên `redis-cli`:

```redis
SET lesson:counter:demo 10
INCR lesson:counter:demo
INCRBY lesson:counter:demo 5
DECR lesson:counter:demo
DECRBY lesson:counter:demo 3
GET lesson:counter:demo
```

Diễn tiến chính xác:

| Lần | Lệnh | Giá trị sau lệnh | Giá trị phản hồi |
|---|---|---|---|
| 1 | `SET ... 10` | 10 | `OK` |
| 2 | `INCR` | 11 | số nguyên `11` |
| 3 | `INCRBY ... 5` | 16 | số nguyên `16` |
| 4 | `DECR` | 15 | số nguyên `15` |
| 5 | `DECRBY ... 3` | 12 | số nguyên `12` |
| 6 | `GET` | 12 | **String** `"12"` |

Lưu ý cách biểu diễn phản hồi: `INCR` trả kiểu số nguyên qua giao thức RESP, còn `GET` đọc một Redis String và trả nội dung chuỗi số. Nhiều Java client chuyển kết quả `INCR` thành `Long` và kết quả `GET` thành `String` khi sử dụng String codec.

### 2.1. INCR và DECR là hai trường hợp đặc biệt của phép cộng/trừ

Nếu chỉ thay đổi một đơn vị, `INCR key` dễ đọc hơn `INCRBY key 1`; tương tự `DECR key` tương đương `DECRBY key 1` theo kết quả số học.

Redis cũng chấp nhận đối số âm trong `INCRBY` và `DECRBY` nếu đối số là số nguyên hợp lệ. Ví dụ `INCRBY k -3` giảm ba đơn vị, còn `DECRBY k -3` tăng ba đơn vị. Tuy nhiên, trong mã nghiệp vụ nên ưu tiên dấu và tên lệnh dễ hiểu. Đặc biệt, tham số âm làm cách đọc `DECRBY` trở nên dễ nhầm khi review code.

```redis
SET lesson:counter:negative 10
INCRBY lesson:counter:negative -3
DECRBY lesson:counter:negative -2
GET lesson:counter:negative
```

Sau hai phép biến đổi, giá trị cuối là `9`: từ `10` xuống `7` rồi lên `9`. Đối số âm **không** tự báo lỗi; vì vậy ứng dụng cần kiểm tra input trước khi chọn lệnh nếu nghiệp vụ chỉ cho phép tăng hoặc giảm bằng một lượng dương.

## 3. Điều gì xảy ra nếu key chưa tồn tại?

Đối với cả bốn lệnh, Redis coi giá trị của key String **đang vắng mặt** là `0` trước khi thực hiện phép toán. Lệnh sẽ tạo key mới nếu phép toán thành công.

```redis
DEL lesson:counter:missing-a lesson:counter:missing-b
INCR lesson:counter:missing-a
DECR lesson:counter:missing-b
GET lesson:counter:missing-a
GET lesson:counter:missing-b
```

Kết quả:

- `INCR ...:missing-a` tạo String chứa `"1"`, trả số nguyên `1`.
- `DECR ...:missing-b` tạo String chứa `"-1"`, trả số nguyên `-1`.
- Với `INCRBY missing-key 7`, giá trị mới sẽ là `7`; với `DECRBY missing-key 7`, giá trị mới sẽ là `-7`.
- Key vừa tạo **không có TTL mặc định**. Nếu cần tự hết hạn, phải có bước cấu hình thời hạn thích hợp.

Khi ứng dụng có thể xóa key hoặc TTL hết hạn, bộ đếm sẽ **khởi động lại từ 0 ở lần cập nhật tiếp theo**. Điều này hợp lý với một số cache hoặc thống kê theo cửa sổ nhưng có thể gây mất ngữ nghĩa với số thứ tự, giới hạn tổng hoặc dữ liệu tài chính nếu Redis là nguồn lưu trữ duy nhất.

**Phân biệt:** chuỗi rỗng `""` **không được** coi như `0` trong lệnh tăng/giảm. Chỉ key không tồn tại mới được xử lý như giá trị 0 ban đầu. Ví dụ `SET k ""` rồi `INCR k` sẽ bị từ chối vì nội dung hiện có không phải số nguyên hợp lệ.

## 4. Điều kiện về kiểu dữ liệu, số nguyên và lỗi

Redis lưu bộ đếm dưới dạng String có nội dung là **số nguyên thập phân biểu diễn được bằng số nguyên có dấu 64-bit**. Khoảng giá trị hợp lệ là:

\[
-2^{63} = -9\,223\,372\,036\,854\,775\,808
\qquad\text{đến}\qquad
2^{63}-1 = 9\,223\,372\,036\,854\,775\,807
\]

Kết quả phép tính không được vượt khoảng này. Dữ liệu không phải số nguyên hợp lệ, khóa chứa kiểu Redis khác String hoặc phép tính tràn đều khiến lệnh thất bại; ứng dụng phải xem đây là lỗi và xử lý riêng.

### 4.1. Các tình huống hợp lệ và không hợp lệ

| Trạng thái ban đầu của key | Lệnh | Kết quả | Vì sao |
|---|---|---|---|
| Key không tồn tại | `INCR key` | `1` | Redis lấy mốc 0 rồi tăng |
| String `"41"` | `INCR key` | `42` | Chuỗi là biểu diễn số nguyên |
| String `"-2"` | `DECRBY key 3` | `-5` | Redis hỗ trợ số âm |
| String `"0"` | `DECR key` | `-1` | Không có giới hạn dưới bằng 0 theo mặc định |
| String `"hello"` | `INCR key` | Lỗi giá trị không phải số nguyên | Không tự chuyển text tùy ý |
| String `""` | `INCR key` | Lỗi giá trị không phải số nguyên | Empty String khác key vắng mặt |
| String `"1.5"` | `INCR key` | Lỗi giá trị không phải số nguyên | Đây không phải số nguyên |
| List hoặc Hash | `INCR key` | `WRONGTYPE` | Bộ đếm thuộc kiểu Redis String |
| String `"9223372036854775807"` | `INCR key` | Lỗi tràn số nguyên | Vượt giá trị lớn nhất |

Để thực hành lỗi số nguyên, dùng key chuyên biệt trong lab:

```bash
redis-cli SET lesson:counter:invalid abc
redis-cli INCR lesson:counter:invalid
redis-cli GET lesson:counter:invalid

redis-cli SET lesson:counter:overflow 9223372036854775807
redis-cli INCR lesson:counter:overflow
redis-cli GET lesson:counter:overflow
```

Khi `INCR` thất bại, giá trị cũ vẫn được giữ: `abc` ở ví dụ thứ nhất và `9223372036854775807` ở ví dụ thứ hai. Bốn lệnh không tự làm tròn, không bão hòa ở giá trị lớn nhất và không tự chuyển sang kiểu số có độ chính xác tùy ý.

### 4.2. Không dùng INCRBY cho số thập phân

`INCRBY key 1.5` không có nghĩa “cộng 1,5”; đối số phải là số nguyên hợp lệ. Redis có lệnh khác là `INCRBYFLOAT` để cộng một số dạng thập phân, nhưng xử lý giá trị thực có giới hạn của biểu diễn số và không nên dùng làm cơ sở số học tiền tệ nếu đòi hỏi độ chính xác thập phân tuyệt đối.

Một cách thiết kế đơn giản cho tiền khi phạm vi phù hợp là lưu **đơn vị nhỏ nhất dạng số nguyên**, ví dụ số xu/cents, rồi dùng `INCRBY`/`DECRBY`. Dù vậy, tính đúng về kế toán còn đòi hỏi xác thực nghiệp vụ, idempotency, nguồn dữ liệu đáng tin cậy, lịch sử giao dịch và khả năng xử lý sự cố. Chỉ một lệnh nguyên tử không biến Redis thành hệ thống sổ cái hoàn chỉnh.

### 4.3. Đừng phụ thuộc vào chuyển đổi số của ngôn ngữ client

Nếu JSON API nhận trường `amount` dưới dạng `"5"` hoặc `5`, Java phải chuẩn hóa và kiểm tra dấu/giới hạn **trước** khi gọi Redis. Các thư viện có thể serialize dữ liệu thành text khác nhau; ví dụ chuỗi chứa khoảng trắng hoặc ký pháp số thực không được mặc định là biểu diễn số nguyên mà Redis chấp nhận.

Đối với bộ đếm cần độ lớn đến 64-bit, tránh tính toán qua `double` hoặc JavaScript Number để không mất chính xác ở giá trị lớn. Trong Java, dùng `long`/`Long` và kiểm tra tràn khi tự thực hiện phép tính ở phía ứng dụng, hoặc để Redis áp dụng kiểm tra tràn cho một lệnh nguyên tử.

## 5. Vì sao INCR là nguyên tử?

Nhiều thread hoặc nhiều instance Java có thể đồng thời gửi `INCR` đến một Redis primary. Trong mô hình thực thi Redis thông thường, các lệnh trên keyspace được thực thi lần lượt: Redis lấy giá trị hiện tại, cộng một và lưu lại **bên trong cùng một lệnh** trước khi lệnh khác can thiệp.

Giả sử bộ đếm bắt đầu từ 100 và có hai client:

```text
Client A                  Redis primary                  Client B
   |                           |                            |
   |----- INCR visits -------->|                            |
   |                           |<-------- INCR visits ------|
   |                           |                            |
   |                 Thứ tự khả dĩ: A trước B                |
   |<--------- 101 -----------|                            |
   |                           |------------ 102 ---------->|
   |                           |                            |
   |                 visits cuối cùng = 102                  |
```

Nếu B được xử lý trước A thì giá trị mà B nhận là 101 và A nhận 102. **Thứ tự giữa các kết nối không được định trước**, nhưng mỗi lần tăng hoàn tất là một thay đổi nguyên tử khi server không gặp lỗi.

### 5.1. GET rồi SET có thể làm mất cập nhật

Giả sử hai Java service thực hiện:

```java
String raw = redis.get("visits");
long next = Long.parseLong(raw) + 1;
redis.set("visits", Long.toString(next));
```

Lịch thực thi sau hoàn toàn hợp lệ:

| Thời điểm | Service A | Service B | Giá trị Redis |
|---|---|---|---|
| 1 | `GET` → `100` | | 100 |
| 2 | | `GET` → `100` | 100 |
| 3 | `SET 101` | | 101 |
| 4 | | `SET 101` | 101 |

Hai lượt tăng chỉ tạo ra giá trị 101: xảy ra **lost update**. Cách đúng khi chỉ cần tăng là gọi `INCR visits` đúng một lần cho mỗi sự kiện cần tính.

### 5.2. Một lệnh nguyên tử không đồng nghĩa toàn quy trình nguyên tử

Các trường hợp sau vẫn cần thiết kế thêm:

- **Tăng rồi đặt TTL:** `INCR` và `EXPIRE` là hai lệnh riêng, client có thể lỗi giữa chừng.
- **Trừ khi không âm:** `DECRBY` tự cho phép giá trị âm, nên `GET` → kiểm tra → `DECRBY` có race condition.
- **Chống đếm trùng:** client timeout sau khi Redis thực thi thành công rồi retry có thể làm tăng hai lần.
- **Phối hợp nhiều key:** hai lệnh `INCR` trên hai key là hai thay đổi riêng, không tự là một transaction.
- **Tính bền vững:** lệnh đã trả về thành công không đương nhiên đã được fsync xuống đĩa hoặc đến replica.

Với nhóm lệnh trên cùng Redis instance, có thể cân nhắc `MULTI/EXEC` hoặc Lua script/Redis Function, tùy cần logic điều kiện gì. Trên Redis Cluster, các thao tác nhiều key còn bị giới hạn bởi **hash slot**; không có transaction nguyên tử tùy ý trên nhiều primary.

## 6. TTL và vòng đời bộ đếm

**INCR, DECR, INCRBY và DECRBY không tự xóa TTL hiện có của key.** Nếu key String đang có thời hạn hết hạn, cập nhật giá trị bằng các lệnh tăng/giảm giữ nguyên thời hạn đó. Ngược lại, key mới được các lệnh này tạo ra **không tự có TTL**.

```redis
SET lesson:counter:ttl 10
EXPIRE lesson:counter:ttl 120
TTL lesson:counter:ttl
INCR lesson:counter:ttl
TTL lesson:counter:ttl
```

Tùy thời điểm chạy, TTL sau `INCR` giảm theo thời gian nhưng **không bị đặt lại về 120 giây** và không đổi thành `-1`. Ví dụ, nếu đọc ngay sau `EXPIRE`, TTL thường gần 120 giây; sau lệnh `INCR` nó vẫn còn hạn tương tự.

So sánh với `SET`:

```redis
SET lesson:counter:ttl 50
TTL lesson:counter:ttl
```

Theo mặc định, `SET` thay thế nội dung String và **xóa thời hạn hết hạn hiện có**; lúc này `TTL` trả `-1`. Nếu phiên bản Redis hỗ trợ, có thể dùng tùy chọn `KEEPTTL` của `SET` khi muốn giữ thời hạn, nhưng với thao tác cộng/trừ số nguyên vẫn nên dùng trực tiếp lệnh bộ đếm.

| Trạng thái `TTL key` | Diễn giải |
|---|---|
| `-2` | Key không tồn tại tại thời điểm kiểm tra |
| `-1` | Key tồn tại nhưng không có thời hạn hết hạn |
| Số nguyên không âm | Key đang có TTL, đơn vị giây; `0` có thể chỉ còn dưới một giây |

**Hết TTL không phải lỗi của INCR:** khi key bị hết hạn trước lệnh tiếp theo, Redis có thể coi nó là key vắng mặt và khởi tạo lại bộ đếm. Nếu dữ liệu cần giữ lâu dài, không đặt TTL tùy tiện.

### 6.1. Vì sao INCR rồi EXPIRE có khoảng trống lỗi?

Ví dụ một rate limiter sơ khai:

```text
n = INCR rate:user:42
if n == 1:
    EXPIRE rate:user:42 60
```

Giả sử client gửi `INCR` thành công nhưng bị ngắt kết nối **trước `EXPIRE`**, key có thể tồn tại mãi mà không có TTL. Cửa sổ giới hạn truy cập sẽ không tự được dọn dẹp. Ngay cả khi Redis thực thi từng lệnh nguyên tử, **chuỗi hai lệnh không có bảo đảm tất cả cùng thực hiện**.

Giải pháp là gom logic tăng và kiểm tra/đặt TTL vào một Lua script ngắn hoặc Redis Function trên cùng instance. Phần ứng dụng ở mục 9 minh họa một thiết kế cụ thể.

## 7. Bộ đếm có giá trị âm và bất biến nghiệp vụ

Redis không áp đặt quy tắc “counter luôn ≥ 0”. `DECR 0` trả `-1`, `DECRBY 3 5` trả `-2` nếu giá trị trước đó là 3. Điều này hữu ích trong vài phép cân đối, nhưng không phù hợp nếu dùng trực tiếp làm số lượng tồn kho phải không âm.

**Cách dễ sai:**

```java
long stock = Long.parseLong(redis.get("stock:sku-42"));
if (stock >= 2) {
    redis.decrby("stock:sku-42", 2);
}
```

Hai request cùng đọc stock = 2 sẽ đều vượt điều kiện; kết quả có thể là -2. Để giữ bất biến “chỉ trừ nếu đủ hàng”, phải đưa **kiểm tra và cập nhật** thành một thao tác nguyên tử ở Redis hoặc dùng một cơ chế giao dịch/đồng bộ nghiệp vụ phù hợp.

Ví dụ Lua cho **số lượng tồn kho nhỏ, nằm trong phạm vi số nguyên chính xác của Lua number**, chỉ minh họa kiểm tra–trừ:

```lua
local amount = tonumber(ARGV[1])
if not amount or amount <= 0 or amount % 1 ~= 0 then
    return redis.error_reply('amount must be a positive integer')
end

local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
if not stock or stock < amount then
    return -1
end

return redis.call('DECRBY', KEYS[1], amount)
```

Gọi minh họa:

```bash
redis-cli SET stock:demo:42 3
redis-cli EVAL "local a=tonumber(ARGV[1]); if not a or a<=0 or a%1~=0 then return redis.error_reply('invalid amount') end; local s=tonumber(redis.call('GET',KEYS[1]) or '0'); if not s or s<a then return -1 end; return redis.call('DECRBY',KEYS[1],a)" 1 stock:demo:42 2
redis-cli GET stock:demo:42
```

Sau lần trừ hợp lệ, kết quả EVAL là `1` và GET trả `"1"`. Một lần trừ tiếp 2 đơn vị sẽ trả `-1` theo **mã báo không đủ hàng** của ví dụ và không làm thay đổi stock.

**Giới hạn thiết kế:** ví dụ dùng `tonumber`, trong khi số Lua có thể không biểu diễn chính xác mọi số nguyên 64-bit. Không dùng script này cho số nguyên rất lớn ngoài phạm vi được kiểm chứng; áp dụng schema/kiểm tra giới hạn số lượng phù hợp, hoặc chọn thiết kế khác. Giá trị `-1` cũng chỉ là **mã lỗi nghiệp vụ của ví dụ**, không phải mã lỗi chuẩn của `DECRBY`. Khi triển khai thực tế, cần bổ sung xác thực input, cơ chế idempotency, kiểm soát thời gian script và phương án giao dịch nguồn dữ liệu.

## 8. Java: dùng Lettuce để gọi lệnh bộ đếm

Trong ứng dụng Java sử dụng Lettuce với Redis String codec mặc định, giao diện đồng bộ `RedisCommands<String, String>` cung cấp bốn thao tác:

```java
Long a = commands.incr("counter");
Long b = commands.decr("counter");
Long c = commands.incrby("counter", 10);
Long d = commands.decrby("counter", 3);
```

Mỗi thao tác trả số sau khi cập nhật. Redis Integer reply được ánh xạ thành `Long`; đừng dùng `Integer` khi counter có thể vượt giới hạn 32-bit.

### 8.1. Ví dụ chạy trọn vẹn trên Redis local

Ví dụ giả định đã có dependency Lettuce tương thích với môi trường Java và Redis chạy trên `127.0.0.1:6379`:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisCounterDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            RedisCommands<String, String> redis = conn.sync();
            String key = "lesson:java:counter";

            redis.del(key);                       // Chỉ dọn dữ liệu lab
            System.out.println(redis.incr(key));  // 1 (key thiếu -> 0 + 1)
            System.out.println(redis.incrby(key, 5)); // 6
            System.out.println(redis.decr(key));  // 5
            System.out.println(redis.decrby(key, 2)); // 3

            redis.expire(key, 90);
            redis.incr(key);                       // 4, TTL vẫn tồn tại
            System.out.println(redis.get(key));   // "4" (String)
            System.out.println(redis.ttl(key));   // Số giây còn lại
        } finally {
            client.shutdown();
        }
    }
}
```

Với môi trường production, URI cần được cấu hình theo endpoint, ACL, TLS và secret management của hệ thống; không nhúng thông tin xác thực vào source. Đồng thời, timeout, reconnect và xử lý lỗi phải được thiết kế cho từng nghiệp vụ.

### 8.2. Khi gọi bất đồng bộ

Lettuce cũng có các API async, nhưng thao tác gọi API async **không làm thay đổi atomicity của lệnh trên Redis**. Điều cần quản lý là thứ tự xử lý kết quả, số request đồng thời và lỗi:

```java
// Giả định conn là StatefulRedisConnection<String, String>.
var async = conn.async();
var incrementFuture = async.incr("lesson:async:counter");

incrementFuture.thenAccept(value ->
    System.out.println("New counter: " + value)
);
```

Không bỏ qua future lỗi và cũng không suy diễn thứ tự hoàn thành khi gửi từ nhiều connection khác nhau. Nếu endpoint HTTP chỉ được trả kết quả sau khi Redis xác nhận tăng, phải chờ kết quả lệnh tương ứng theo mô hình async của framework.

### 8.3. Hành vi retry có thể làm đếm trùng

Xét chuỗi sự kiện:

```text
App -> INCR order:count
Redis thực thi thành công, giá trị từ 100 -> 101
Mạng đứt trước khi App nhận được phản hồi 101
App timeout, không biết lệnh đã chạy hay chưa
App gửi lại INCR order:count
Redis tăng tiếp 101 -> 102
```

Không có lost update, nhưng một sự kiện nghiệp vụ bị tính **hai lần**. `INCR` không phải thao tác idempotent. Vì thế:

- Nếu chỉ là metric gần đúng, có thể chấp nhận một phần đếm trùng theo SLA.
- Nếu bắt buộc đúng một lần theo sự kiện, dùng event ID và cơ chế deduplication phù hợp, giữ dữ liệu nguồn để đối chiếu.
- Nếu cần tăng nhiều counter theo một giao dịch, thiết kế ranh giới transaction, Redis script/Functions hoặc đưa cập nhật vào hệ thống chính có hỗ trợ tính nhất quán theo yêu cầu.
- Xem chính sách **replay lệnh** của client/framework khi kết nối bị gián đoạn; “retry tự động mọi lệnh” không an toàn cho mọi write command.

Redis replication thường bất đồng bộ. Kết quả đã trả thành công không tự bảo đảm không mất thay đổi khi primary chết trước khi replica/persistence nhận được dữ liệu. Việc chọn AOF/RDB, replication, failover và backup là quyết định vận hành riêng với atomicity của một lệnh.

## 9. Ví dụ ứng dụng: bộ đếm rate limit theo cửa sổ cố định

Một trường hợp thực tế là giới hạn mỗi user tối đa 60 request trong một khoảng 60 giây. Với **fixed window** tính theo phút UTC, ứng dụng có thể đặt key theo mã người dùng và định danh cửa sổ, ví dụ:

```text
ratelimit:api:user:42:20261129T0810
ratelimit:api:user:42:20261129T0811
```

Mỗi cửa sổ có một counter riêng, cùng user sang phút tiếp theo sẽ dùng key mới. Nên dùng thời gian được chuẩn hóa (ví dụ UTC từ một nguồn đồng hồ đáng tin cậy), cùng một thuật toán ở mọi instance Java; lệch đồng hồ giữa các node có thể gây quyết định không thống nhất gần biên phút.

### 9.1. INCR + EXPIRE trong một Lua script

Để tránh key mất TTL vì client chết giữa hai lệnh, có thể dùng script:

```lua
-- KEYS[1]: key bộ đếm của user trong cửa sổ hiện tại
-- ARGV[1]: số giây giữ key sau khi tạo, ví dụ 120
local retentionSeconds = tonumber(ARGV[1])
if not retentionSeconds or retentionSeconds < 1
   or retentionSeconds % 1 ~= 0 then
    return redis.error_reply('retention must be a positive integer')
end

local count = redis.call('INCR', KEYS[1])
if redis.call('TTL', KEYS[1]) == -1 then
    redis.call('EXPIRE', KEYS[1], retentionSeconds)
end
return count
```

Giải thích:

1. Script xác thực TTL **trước khi** thay đổi counter.
2. `INCR` vừa tạo key nếu chưa có, vừa tăng số lượng request.
3. Nếu key chưa có TTL (`TTL == -1`), script đặt thời hạn; nếu đã có TTL, script **không làm mới thời hạn** mỗi lượt gọi.
4. Các thao tác trong script đồng bộ chạy liên tiếp mà không bị lệnh client khác chen vào giữa. Nhờ đó, quy trình tăng + đặt TTL cho counter của script là nguyên tử theo lịch xử lý Redis.
5. Giá trị `count` được trả về để ứng dụng quyết định: nếu `count <= 60` thì cho phép, lớn hơn 60 thì từ chối.

Redis script không hỗ trợ rollback tự động tất cả thay đổi khi phát sinh lỗi sau một lệnh ghi. Mẫu này giới hạn thao tác, kiểm tra argument trước, và dùng key String chuyên biệt; production cần quy ước namespace và giới hạn đầu vào để tránh lỗi kiểu dữ liệu.

Ví dụ gọi trong `redis-cli`:

```bash
redis-cli EVAL "local s=tonumber(ARGV[1]); if not s or s<1 or s%1~=0 then return redis.error_reply('invalid retention') end; local c=redis.call('INCR',KEYS[1]); if redis.call('TTL',KEYS[1])==-1 then redis.call('EXPIRE',KEYS[1],s) end; return c" 1 ratelimit:lab:user:42:window:01 120
redis-cli TTL ratelimit:lab:user:42:window:01
```

Script có **một key** nên phù hợp với yêu cầu thực thi trên một shard trong Redis Cluster. Nếu chuyển sang script nhiều key, cần kiểm tra ràng buộc hash slot và key declaration theo Redis Cluster.

### 9.2. Áp dụng từ Java Lettuce

Lettuce hỗ trợ `EVAL` và các chế độ kết quả. Ví dụ đoạn gọi dùng kết quả số nguyên:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

static boolean allowRequest(
        RedisCommands<String, String> redis,
        String windowKey,
        String script) {
    long count = redis.eval(
        script,
        ScriptOutputType.INTEGER,
        new String[]{windowKey},
        "120"
    );
    return count <= 60L;
}
```

Trong đoạn trên, `script` là nội dung Lua ở mục 9.1 và `windowKey` do ứng dụng tạo theo user + cửa sổ thời gian. Ứng dụng chỉ nên phân biệt lỗi Redis với “bị giới hạn”: timeout hoặc lỗi thực thi không tự có nghĩa `count > 60`. Chính sách **fail-open** hay **fail-closed** khi Redis mất kết nối phải được quyết định theo mức độ nhạy cảm của endpoint và SLO.

**Giới hạn của fixed window:** một user có thể gửi 60 request ở cuối phút trước và 60 request ngay đầu phút sau, tức 120 request trong thời gian ngắn quanh biên. Nếu cần giới hạn mượt hơn, cân nhắc sliding window hoặc token bucket; khi ấy thiết kế sẽ có thêm dữ liệu, tính toán và chi phí khác.

### 9.3. Dùng Redis Cluster và TTL có giới hạn

Ở quy mô lớn, key phải được phân bố theo user hoặc tenant hợp lý. Tránh đặt cùng một hash tag `{ratelimit}` cho mọi key, vì điều đó tập trung tất cả counter vào cùng một hash slot. Nếu key có dạng `ratelimit:{user:42}:20261129T0810`, các cửa sổ của cùng một user cùng slot, trong khi người dùng khác có thể thuộc slot khác; cách chọn hash tag cần dựa trên nhóm key nào thật sự phải thao tác nguyên tử với nhau.

TTL lưu counter theo cửa sổ cần **đủ dài để không xóa key khi cửa sổ vẫn đang được sử dụng**. Ví dụ retention 120 giây cho cửa sổ 60 giây trong hệ có đồng hồ đồng bộ là một lựa chọn minh họa; hệ thống có độ trễ lớn, clock skew hoặc xử lý offline cần đánh giá lại. Nếu key bị xóa sớm và còn request trong cùng cửa sổ, counter có thể bị khởi tạo lại và nới giới hạn ngoài ý muốn.

## 10. INCRBY trong thống kê và xử lý sự kiện

`INCRBY` thích hợp khi một sự kiện đại diện cho nhiều đơn vị, chẳng hạn batch có 25 thông báo đã gửi:

```redis
INCRBY metric:notification:sent:2026-11-29 25
DECRBY queue:pending:2026-11-29 25
```

Hai lệnh này là **hai thay đổi độc lập**. Không được suy ra bộ đếm pending và sent luôn cộng lại thành một tổng bất biến, vì client khác có thể đọc giữa hai lệnh, hoặc một trong hai lệnh thất bại.

Nếu logic nghiệp vụ cần cộng nhiều key như một đơn vị, `MULTI/EXEC` có thể bảo đảm các lệnh trong nhóm được thực thi liền nhau trên một Redis instance, nhưng **không rollback các lệnh thành công khi một lệnh bên trong EXEC phát sinh lỗi runtime**. Hơn nữa, với Redis Cluster, multi-key transaction thường yêu cầu các key cùng hash slot. Những bảo đảm này cần được thiết kế cụ thể.

### 10.1. Chọn String counter hay Hash counter?

| Phương án | Ví dụ | Điểm mạnh | Cân nhắc |
|---|---|---|---|
| **Một key String cho mỗi bộ đếm** | `metric:views:home` | `INCR` đơn giản, đặt TTL theo key, dễ định tuyến Cluster | Nhiều key nhỏ có overhead; hot counter vẫn tập trung trên primary |
| **Một Hash chứa nhiều field counter** | `HINCRBY metrics:views home 1` | Gom các counter liên quan, truy vấn theo Hash | TTL thông thường áp dụng theo key; một Hash lớn/hot gây tải tập trung |
| **Sharded counters** | `metric:views:home:00` … `:15` | Có thể phân phối ghi cho nhiều slot/primary | Cần đọc/tổng hợp nhiều key, không có snapshot tổng nguyên tử xuyên primary |

`HINCRBY` là lệnh tăng giá trị số nguyên trong một field của Hash; nó **không** tương đương với gọi `INCR` trực tiếp trên một key Hash. Chọn mô hình theo số lượng counter, pattern truy cập, TTL, tính nguyên tử cần giữ và nguy cơ big key/hot key.

### 10.2. Vấn đề hot key

`INCR` rất nhanh nhưng một key được cập nhật liên tục vẫn phải do **một primary** sở hữu và thực thi lệnh. Nếu QPS cập nhật cao đến mức một shard là nút nghẽn, có thể:

- Gom nhiều sự kiện thành batch và `INCRBY` nếu độ trễ thống kê, độ chính xác khi retry và khả năng mất batch phù hợp.
- Phân chia counter theo bucket rồi tổng hợp ở tầng đọc; mỗi bucket cần TTL và chiến lược idempotency.
- Chuyển tính toán thống kê dài hạn sang hệ xử lý sự kiện chuyên dụng, để Redis giữ kết quả nóng/được dẫn xuất.

Không nên phân tán counter nếu yêu cầu là **một giá trị tức thời duy nhất** phục vụ bất biến mạnh, trừ khi chấp nhận và xử lý được nhất quán của quá trình tổng hợp.

## 11. Khi nào không nên dùng bộ đếm Redis làm nguồn dữ liệu duy nhất?

Một số yêu cầu có bề ngoài là “tăng giảm một con số” nhưng cần nhiều bảo đảm hơn:

| Yêu cầu | Điều INCR/DECR cung cấp | Điều phải thiết kế thêm |
|---|---|---|
| Lượt xem tương đối chính xác | Cộng/trừ nguyên tử trên một key | Retry có thể đếm trùng; TTL, phân vùng, bảo trì |
| Rate limit đơn giản | Counter theo key | Cửa sổ, thời hạn, atomic increment+expiry, xử lý mất Redis |
| Stock không được âm | Lệnh trừ nguyên tử | Kiểm tra đủ hàng nguyên tử, nguồn dữ liệu, idempotency |
| Số dư tiền | Một phép cộng/trừ số nguyên | Sổ cái, đối soát, transaction, audit, lưu bền và xử lý khôi phục |
| ID tăng liên tục | Có thể tăng tuần tự ở một primary | Failover/retry, tính duy nhất lâu dài, không cam kết “không có gap” |
| Counter trên nhiều shard | Mỗi counter đơn lẻ được xử lý trên primary của nó | Đồng bộ hoặc tổng hợp không nguyên tử, topology, phân phối tải |

**ID được cấp bằng INCR:** kết quả tăng tuần tự trong quá trình xử lý bình thường trên một primary, nhưng sequence có thể có lỗ hổng khi ứng dụng bỏ ID, timeout hoặc retry. Khi mất dữ liệu sau sự cố failover/persistence, trạng thái counter khôi phục có thể không chứa cập nhật đã được client nhận trước đó. Vì vậy, nếu hệ thống yêu cầu ID duy nhất vĩnh viễn/không thể tái sử dụng, cần kiến trúc có bảo đảm phù hợp thay vì dựa thuần túy vào một counter Redis không có chính sách durability.

## 12. Chẩn đoán bộ đếm khi vận hành

### 12.1. Lệnh kiểm tra

```bash
redis-cli TYPE lesson:counter:demo
redis-cli GET lesson:counter:demo
redis-cli EXISTS lesson:counter:demo
redis-cli TTL lesson:counter:demo
redis-cli INFO commandstats
redis-cli INFO stats
redis-cli SLOWLOG GET 10
```

Với bộ đếm String hợp lệ, `TYPE` trả `string`; `GET` trả chuỗi số; `EXISTS` giúp phân biệt key không có; `TTL` trả thông tin hết hạn. Nếu dữ liệu vô tình bị chuyển sang List/Hash, lệnh tăng/giảm sẽ báo `WRONGTYPE`.

`INFO commandstats` phản ánh số lượng/tổng thời gian xử lý theo loại lệnh; `SLOWLOG` chỉ ghi những lệnh vượt ngưỡng thời gian thực thi cấu hình và **không bao gồm latency mạng**. Nếu hot counter dùng nhiều lệnh rất nhanh, SLOWLOG có thể không hiển thị key đó. Cần phối hợp metrics CPU, QPS, độ trễ p95/p99, kết nối và thống kê phía Java để tìm nguyên nhân.

### 12.2. Bảng xử lý lỗi thường gặp

| Hiện tượng | Khả năng thường gặp | Cách xử lý |
|---|---|---|
| `INCR` trả lỗi “not an integer or out of range” | String không phải số nguyên, đối số không hợp lệ hoặc tràn | Kiểm tra `GET`, schema dữ liệu và biên 64-bit; không ép về 0 âm thầm |
| `WRONGTYPE` | Cùng key bị dùng cho Hash/List/Set | Kiểm tra `TYPE` và quy ước namespace |
| `DECR` trả số âm | Redis không áp đặt bất biến ≥ 0 | Thiết kế kiểm tra–trừ nguyên tử ở nghiệp vụ |
| Bộ đếm tự về 1 | Key đã hết TTL, bị xóa hoặc bị eviction | Xác nhận retention, eviction policy và các thao tác ghi |
| `TTL = -1` sau khi chạy rate limiter | Key được tạo mà không đặt expiry, hoặc bị `SET` ghi đè | Sửa luồng tạo key bằng script và thống nhất write contract |
| Giá trị tăng hai lần sau timeout | Retry lệnh không idempotent | Theo dõi request ID, thiết kế deduplication/at-least-once semantics |
| Lượt xem không đúng khi failover | Replica hoặc persistence chưa nhận mọi write | Đánh giá RPO/RTO, chính sách AOF/RDB và replication |
| Redis primary CPU cao dù giá trị counter nhỏ | Hot key/hot shard, QPS quá lớn | Giảm traffic, batch nếu được, sharded counters có kiểm soát |

## 13. Bài tập thực hành

### Bài 1 — Dự đoán trạng thái và phản hồi

Trong Redis dành cho lab, thực hiện:

```redis
DEL lesson:practice:counter
DECR lesson:practice:counter
INCRBY lesson:practice:counter 8
DECRBY lesson:practice:counter 3
INCR lesson:practice:counter
GET lesson:practice:counter
```

**Đáp án:** `DECR` tạo key với `-1`; `INCRBY 8` cho `7`; `DECRBY 3` cho `4`; `INCR` cho `5`; `GET` trả String `"5"`.

### Bài 2 — TTL và dữ liệu không hợp lệ

1. Tạo key chứa `10`, đặt TTL 30 giây.
2. Gọi `INCR` hai lần; xác minh `TTL` không trở thành `-1`.
3. Gọi `SET key 99`; giải thích vì sao TTL bị xóa theo mặc định.
4. Ghi String `"1.2"` vào key, gọi `INCR` và kiểm tra key có bị sửa hay không.
5. Thử tăng một counter ở giá trị cực đại 64-bit; giải thích kết quả lỗi.

### Bài 3 — Hai worker Java đồng thời

Khởi tạo counter bằng 0; chạy hai nhóm task Java, mỗi nhóm gọi `INCR` 1.000 lần, chờ tất cả kết quả hoàn tất. Nếu cả 2.000 lệnh được server xác nhận thành công, không có thao tác ghi/xóa khác và không xảy ra sự cố mất dữ liệu, giá trị cuối phải là 2.000.

Thử thay mỗi lần `INCR` bằng `GET` → tính → `SET`. So sánh sự mất cập nhật khi nhiều luồng cùng đọc giá trị cũ. Nếu muốn tái hiện nhất quán, thêm cơ chế đồng bộ thời điểm hai luồng đọc trong lab; không dựa vào xác suất trùng thời điểm tự nhiên.

### Bài 4 — Thiết kế rate limiter

Thiết kế bộ giới hạn **20 request mỗi phút trên từng user**. Yêu cầu:

- Key gồm user ID và định danh phút UTC; các instance cùng tạo key giống nhau.
- Mỗi request tăng counter, lưu TTL có kiểm soát ngay trong một script nguyên tử.
- Khi counter vượt 20, API trả kết quả bị giới hạn; timeout Redis phải được xử lý như lỗi riêng.
- Diễn giải vì sao hai phút kề nhau có thể cho phép 40 request trong thời gian ngắn.
- Mô tả cách kiểm tra khi user đang sát mức 20 và nhiều request đến đồng thời.

### Bài 5 — Xử lý retry và idempotency

Một service xử lý event `order-created` và cập nhật `INCR metric:orders`. Redis thực thi thành công nhưng phản hồi mất do mạng. Khi nhận lại event với cùng `eventId`, hệ thống tăng lần nữa. Hãy thiết kế cơ chế nhận diện event đã xử lý, xác định thời hạn giữ dấu nhận diện, chi phí bộ nhớ và tác động nếu event đến trễ hơn thời gian lưu dấu. Phân biệt việc tăng chính xác tại Redis với việc **xử lý sự kiện đúng một lần** trên toàn luồng.

## 14. Câu hỏi tự kiểm tra

1. Giá trị trả về của `INCR` là số trước hay sau phép tăng? Vì sao `GET` có kiểu phản hồi khác?
2. `DECR` trên key chưa từng tồn tại trả gì, và Redis lưu gì?
3. Chuỗi rỗng `""` có được `INCR` xử lý như key không tồn tại không?
4. Giá trị cực đại và cực tiểu của counter Redis là gì? Điều gì xảy ra khi tràn?
5. Có thể gọi `INCRBY key -5` không? Nên kiểm soát đối số như thế nào ở phía Java?
6. Vì sao hai client gọi `INCR` đồng thời không xảy ra lost update, nhưng `GET + SET` có thể?
7. `INCR` có làm mất TTL đang có không? `SET` thì sao?
8. Vì sao `INCR` và `EXPIRE` riêng lẻ dễ để lại counter không có TTL?
9. Một counter bị retry sau timeout có thể tăng hai lần không? Cần bổ sung gì nếu nghiệp vụ không chấp nhận?
10. Vì sao `DECRBY` không đủ để thực thi quy tắc stock không âm?
11. Redis Cluster có phân phối một hot counter String duy nhất lên nhiều primary không?
12. Khi dùng `HINCRBY` thay `INCR`, thiết kế key và TTL thay đổi như thế nào?

## 15. Những nguyên tắc cần nhớ

| Khi cần | Chọn | Ghi nhớ |
|---|---|---|
| Cộng 1 | `INCR key` | Tạo key từ 0 nếu chưa có, trả số sau khi tăng |
| Trừ 1 | `DECR key` | Có thể tạo giá trị âm |
| Cộng một lượng nguyên | `INCRBY key n` | Đối số phải là số nguyên hợp lệ, kết quả trong miền signed 64-bit |
| Trừ một lượng nguyên | `DECRBY key n` | Không tự kiểm tra giới hạn dưới nghiệp vụ |
| Counter có TTL | Lệnh bộ đếm + expiry đặt nguyên tử khi cần | Lệnh tăng/giảm giữ TTL đã có nhưng không tự gắn TTL cho key mới |
| Tăng theo điều kiện | Script/Function hoặc primitive/giao dịch phù hợp | Một lệnh atomic khác với toàn bộ quy trình atomic |
| Xử lý event có retry | Idempotency/deduplication | `INCR` không idempotent |
| Counter có lưu lượng cực lớn | Xem xét chia bucket, batch hoặc thay hệ xử lý | Đo hot key và chấp nhận chi phí tổng hợp/nhất quán |

Bốn lệnh `INCR`, `DECR`, `INCRBY` và `DECRBY` là cách trực tiếp, hiệu quả để cập nhật **Redis String chứa số nguyên**. Chúng mang lại tính nguyên tử cho từng phép cộng/trừ trên một server, nhưng mọi bảo đảm thêm về TTL, giới hạn nghiệp vụ, dữ liệu bền vững và tính đúng khi retry phải được thiết kế một cách tường minh trong ứng dụng.

### Tài liệu tham khảo chính thức

- [Redis INCR](https://redis.io/docs/latest/commands/incr/) — ngữ nghĩa lệnh, khi key chưa tồn tại và độ phức tạp.
- [Redis DECR](https://redis.io/docs/latest/commands/decr/) — trừ một đơn vị.
- [Redis INCRBY](https://redis.io/docs/latest/commands/incrby/) — cộng một số nguyên tùy chọn.
- [Redis DECRBY](https://redis.io/docs/latest/commands/decrby/) — trừ một số nguyên tùy chọn.
- [Redis EXPIRE](https://redis.io/docs/latest/commands/expire/) — thời hạn tồn tại và tương tác với các lệnh thay đổi giá trị.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — nhóm lệnh và giới hạn transaction.
