# Danh sách giới hạn kích thước và lịch sử gần nhất trong Redis List

Trong nhiều hệ thống, giao diện chỉ cần hiển thị **một số bản ghi mới nhất**: 20 hoạt động gần đây của người dùng, 50 thông báo mới nhất, 100 thao tác debug gần đây hoặc 200 đơn hàng vừa xử lý. Nếu liên tục nối thêm dữ liệu mà không giới hạn, danh sách sẽ tăng mãi, làm tốn RAM và khiến các lệnh đọc trả về quá nhiều phần tử.

**Redis List** có thể giải quyết bài toán này bằng mô hình **danh sách giới hạn kích thước** (*bounded/capped list*): mỗi lần thêm phần tử mới, ứng dụng giữ lại tối đa `N` phần tử gần nhất và loại các phần tử cũ ở đầu bên kia. Cặp lệnh thường dùng là `LPUSH` + `LTRIM`, kết hợp `LRANGE` để đọc lịch sử.

Bài thuộc chương **List** của mô-đun Redis. Kiến thức này liên hệ trực tiếp tới thiết kế khóa, String/Hash/Set/Sorted Set/Streams, TTL, cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Mục đích chính là xây **lịch sử hiển thị ngắn, bị giới hạn bộ nhớ theo số lượng phần tử**; không mặc định coi đây là hệ thống lưu trữ sự kiện bền vững hay nhật ký kiểm toán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả thứ tự phần tử của Redis List, phân biệt **đầu trái** và **đầu phải**.
2. Dùng `LPUSH`, `LTRIM`, `LRANGE` và `LLEN` để duy trì tối đa `N` sự kiện mới nhất.
3. Phân biệt giới hạn **theo số lượng**, giới hạn **theo thời gian** và giới hạn **dung lượng byte**.
4. Làm cho thao tác **thêm phần tử + cắt danh sách** có tính nguyên tử khi nhiều client ghi đồng thời.
5. Xử lý TTL của **cả key List**, dữ liệu trùng, tính đúng thứ tự và truy cập phân trang.
6. Viết ví dụ Redis CLI, Lua và Java Lettuce; biết cách kiểm tra hiệu năng, bộ nhớ và lỗi.
7. Quyết định khi nào nên dùng List, và khi nào cần chuyển sang Stream, Sorted Set hoặc hệ thống lưu lịch sử khác.

## 2. Redis List phù hợp thế nào với lịch sử gần nhất?

Redis List lưu **chuỗi phần tử có thứ tự**, cho phép thêm, lấy hoặc bỏ phần tử ở hai đầu. Một phần tử List là một chuỗi byte; ứng dụng có thể lưu ID, chuỗi văn bản hoặc JSON đã được tuần tự hóa.

Xét key `recent:orders:shop:42`, với cách dùng:

- Phần tử **bên trái** là đơn hàng vừa được thêm gần đây nhất.
- Phần tử **bên phải** là đơn hàng cũ nhất còn giữ lại.
- Giới hạn danh sách là `N = 3`.

```text
Key: recent:orders:shop:42

Trước khi có đơn mới:
  [o-1003, o-1002, o-1001]
    mới                 cũ

Có o-1004:
  LPUSH -> [o-1004, o-1003, o-1002, o-1001]
  LTRIM -> [o-1004, o-1003, o-1002]
             giữ tối đa 3 phần tử
```

Mỗi đơn mới được thêm vào **đầu trái** bằng `LPUSH`; `LTRIM key 0 2` chỉ giữ vị trí 0 đến 2 (bao gồm hai đầu), do đó loại bản ghi cũ nhất ở bên phải.

Đây là danh sách **theo thứ tự các lần Redis nhận ghi thành công**. Nếu một sự kiện xảy ra lúc 10:00 nhưng tới Redis sau sự kiện 10:01, nó sẽ ở phía mới hơn mặc dù timestamp nghiệp vụ cũ hơn. Muốn sắp theo thời gian sự kiện thay vì thời điểm đến, cần thiết kế khác, ví dụ Sorted Set có score là timestamp.

### 2.1. Đầu trái, đầu phải và chỉ số

| Thuật ngữ | Hình dung trong List `[A, B, C]` | Hành động liên quan |
| --- | --- | --- |
| **Đầu trái (head)** | `A`, chỉ số `0` | `LPUSH` thêm ở trái; `LPOP` lấy và xóa ở trái |
| **Đầu phải (tail)** | `C`, chỉ số `-1` | `RPUSH` thêm ở phải; `RPOP` lấy và xóa ở phải |
| **Chỉ số dương** | `0`, `1`, `2` | Đếm từ trái sang phải |
| **Chỉ số âm** | `-1` là C, `-2` là B | Đếm từ phải sang trái |
| **Đọc không xóa** | `LRANGE` | Dùng để hiển thị lịch sử |
| **Giữ lại một đoạn** | `LTRIM` | Loại phần tử nằm ngoài đoạn giữ lại |

List khác Set: **có thứ tự và cho phép phần tử trùng**. Hai lần `LPUSH ... "o-1004"` có thể khiến ID `o-1004` xuất hiện hai lần. Redis không tự áp dụng tính duy nhất chỉ vì phần tử có cùng giá trị.

## 3. Bốn lệnh nền tảng của danh sách giới hạn

| Lệnh | Cú pháp | Vai trò với lịch sử gần nhất |
| --- | --- | --- |
| `LPUSH` | `LPUSH key element [element ...]` | Thêm phần tử mới vào đầu trái |
| `LTRIM` | `LTRIM key start stop` | Chỉ giữ đoạn chỉ số `start..stop`; xóa phần tử bên ngoài |
| `LRANGE` | `LRANGE key start stop` | Đọc một đoạn mà **không xóa** phần tử |
| `LLEN` | `LLEN key` | Đếm số phần tử hiện có |

Các chỉ số `start` và `stop` trong `LRANGE`/`LTRIM` đều **bao gồm điểm kết thúc**. Vì vậy muốn giữ tối đa 100 phần tử mới nhất với mẫu `LPUSH`, phải dùng `LTRIM key 0 99`, không phải `0 100`.

Một số giá trị đặc biệt:

- `LRANGE key 0 -1` đọc toàn bộ List theo thứ tự từ trái sang phải.
- `LRANGE key 0 19` đọc tối đa 20 phần tử đầu trái.
- `LLEN key` trả `0` nếu key chưa tồn tại.
- `LTRIM key 0 0` giữ lại tối đa một phần tử bên trái.
- `LTRIM key 0 -1` **giữ nguyên toàn bộ List**; không phải cách xóa hết phần tử.

**Điểm an toàn:** phải xác nhận `N >= 1` trước khi tính `stop = N - 1`. Nếu lấy `N = 0` một cách thiếu kiểm tra, `LTRIM key 0 -1` vô tình **không giới hạn gì cả**.

## 4. Thực hành: giữ tối đa ba bản ghi mới nhất

Các ví dụ giả định có Redis standalone trên máy thực hành, truy cập bằng `redis-cli`. Chỉ làm với key mang tiền tố `demo:`, không xóa dữ liệu ứng dụng dùng chung.

### 4.1. Khởi tạo và quan sát thứ tự

Nếu muốn chạy lại toàn bộ ví dụ từ đầu, có thể xóa **duy nhất key lab**:

```bash
redis-cli UNLINK demo:list:recent:orders
```

Tạo ba đơn hàng theo thứ tự:

```bash
redis-cli LPUSH demo:list:recent:orders "o-1001"
redis-cli LPUSH demo:list:recent:orders "o-1002"
redis-cli LPUSH demo:list:recent:orders "o-1003"

redis-cli LRANGE demo:list:recent:orders 0 -1
redis-cli LLEN demo:list:recent:orders
```

Kết quả kỳ vọng của `LRANGE`:

```text
1) "o-1003"
2) "o-1002"
3) "o-1001"
```

`LLEN` trả `3`. Mỗi lần `LPUSH` thành công trả về **độ dài List sau khi thêm**, không phải số phần tử mới theo kiểu `HSET`.

### 4.2. Thêm phần tử thứ tư rồi cắt về ba

```bash
redis-cli LPUSH demo:list:recent:orders "o-1004"
redis-cli LLEN demo:list:recent:orders
redis-cli LTRIM demo:list:recent:orders 0 2
redis-cli LRANGE demo:list:recent:orders 0 -1
redis-cli LLEN demo:list:recent:orders
```

Trước `LTRIM`, `LLEN` là `4`. Sau đó `LRANGE` trả:

```text
1) "o-1004"
2) "o-1003"
3) "o-1002"
```

`LLEN` là `3`. Lệnh `LTRIM` trả `OK` khi thao tác thành công; nó không trả danh sách các phần tử đã bị loại bỏ.

### 4.3. Đọc 2 hoạt động mới nhất

```bash
redis-cli LRANGE demo:list:recent:orders 0 1
```

Kết quả:

```text
1) "o-1004"
2) "o-1003"
```

`LRANGE` chỉ đọc, không làm thay đổi List. Đây là khác biệt quan trọng với `LPOP` hoặc `RPOP`: lệnh pop dùng cho trường hợp **tiêu thụ/phân phối công việc**, không phải hiển thị lại lịch sử.

## 5. Cặp lệnh `LPUSH` + `LTRIM` và bài toán đồng thời

Nếu một client thực hiện:

```text
LPUSH recent:key new-event
LTRIM recent:key 0 99
```

thì **sau khi cả hai lệnh thành công** danh sách có tối đa 100 phần tử. Nhưng đó vẫn là **hai lệnh độc lập**. Client khác có thể đọc hoặc ghi List ở giữa hai lần gọi.

```mermaid
sequenceDiagram
    participant A as Writer A
    participant R as Redis
    participant B as Reader B
    A->>R: LPUSH recent:key event-101
    R-->>A: LLEN = 101
    B->>R: LRANGE recent:key 0 -1
    R-->>B: Có thể thấy 101 phần tử
    A->>R: LTRIM recent:key 0 99
    R-->>A: OK
```

Nếu tiến trình Writer A bị lỗi sau `LPUSH` mà trước `LTRIM`, danh sách cũng có thể tạm thời vượt giới hạn hoặc giữ nguyên trạng thái đó cho đến lượt cắt tiếp theo. Vì vậy, với yêu cầu **giới hạn được duy trì sau từng thao tác ghi logic**, cần gộp hai lệnh thành một đơn vị nguyên tử.

### 5.1. `MULTI` / `EXEC`

Trong terminal chạy `redis-cli` tương tác:

```redis
MULTI
LPUSH demo:list:recent:orders "o-1005"
LTRIM demo:list:recent:orders 0 2
EXEC
LRANGE demo:list:recent:orders 0 -1
```

`MULTI` bắt đầu transaction, các lệnh tiếp theo được đưa vào hàng chờ; `EXEC` thực thi chúng liên tiếp **không cho lệnh từ client khác xen vào giữa**. `LRANGE` sau `EXEC` dự kiến đọc ba phần tử:

```text
"o-1005", "o-1004", "o-1003"
```

Các lệnh ở trên được đặt trong **một phiên `redis-cli` tương tác**. Chạy `redis-cli MULTI`, `redis-cli LPUSH` và `redis-cli EXEC` ở ba tiến trình CLI độc lập không tạo cùng một transaction, vì trạng thái `MULTI` gắn với **kết nối client**.

Lưu ý: Redis transaction không có rollback giống nhiều database quan hệ khi một lệnh đã chạy trong `EXEC` gây lỗi runtime. Với đúng loại key List và `N >= 1`, cặp `LPUSH`/`LTRIM` đơn giản thường là lựa chọn rõ ràng. Nên kiểm tra kiểu key, giới hạn và dữ liệu trước khi gọi.

### 5.2. Kịch bản nhiều writer

Giả sử A thêm `event-A` và B thêm `event-B` vào cùng List.

- Nếu hai writer gửi lệnh riêng lẻ, `LPUSH` và `LTRIM` có thể xen kẽ, tạo trạng thái tạm vượt giới hạn.
- Nếu mỗi writer đóng gói hai lệnh trong `MULTI`/`EXEC`, từng cập nhật gồm thêm và cắt sẽ được Redis thực hiện liên tiếp.
- **Thứ tự cuối cùng** phản ánh thứ tự Redis xử lý các transaction, không tự phản ánh timestamp sự kiện tạo ở bên ngoài Redis.

Một transaction không loại bỏ dữ liệu trùng khi client gửi lại cùng sự kiện sau timeout; muốn **idempotency**, ứng dụng cần nhận diện sự kiện và thiết kế cơ chế chống ghi trùng phù hợp.

## 6. Lua: gói cập nhật vào một thao tác nguyên tử

Một cách khác là dùng Lua script của Redis. Script chạy trên Redis trong một thao tác nguyên tử: client khác không thấy List giữa `LPUSH` và `LTRIM`.

Script sau nhận:

- `KEYS[1]`: tên key List.
- `ARGV[1]`: dữ liệu sự kiện đã mã hóa thành chuỗi.
- `ARGV[2]`: giới hạn số phần tử `N`, phải >= 1.
- `ARGV[3]`: số giây TTL của **key List**, chọn `0` nếu không muốn đặt/gia hạn TTL trong script.

```lua
local key = KEYS[1]
local payload = ARGV[1]
local limit = tonumber(ARGV[2])
local idleTtl = tonumber(ARGV[3])

if limit == nil or limit < 1 or limit ~= math.floor(limit) then
    return redis.error_reply("limit must be a positive integer")
end

if idleTtl == nil or idleTtl < 0 or idleTtl ~= math.floor(idleTtl) then
    return redis.error_reply("idleTtl must be a non-negative integer")
end

redis.call("LPUSH", key, payload)
redis.call("LTRIM", key, 0, limit - 1)

if idleTtl > 0 then
    redis.call("EXPIRE", key, idleTtl)
end

return redis.call("LLEN", key)
```

Script **kiểm tra các tham số trước khi thay đổi dữ liệu**, để không gặp tình huống `LPUSH` đã thành công nhưng phép tính cắt bị lỗi do `N` không hợp lệ. Nếu key có kiểu không phải List, Redis vẫn có thể trả `WRONGTYPE`; hệ thống cần thống nhất quy ước tên và kiểu key.

### 6.1. Thử script bằng `EVAL`

Với key lab và sự kiện đơn giản, có thể dùng một phiên bản viết gọn trên một dòng:

```bash
redis-cli EVAL 'local n=tonumber(ARGV[2]); if not n or n<1 or n~=math.floor(n) then return redis.error_reply("invalid limit") end; redis.call("LPUSH",KEYS[1],ARGV[1]); redis.call("LTRIM",KEYS[1],0,n-1); return redis.call("LLEN",KEYS[1])' 1 demo:list:lua:recent "e-101" 3
redis-cli EVAL 'local n=tonumber(ARGV[2]); if not n or n<1 or n~=math.floor(n) then return redis.error_reply("invalid limit") end; redis.call("LPUSH",KEYS[1],ARGV[1]); redis.call("LTRIM",KEYS[1],0,n-1); return redis.call("LLEN",KEYS[1])' 1 demo:list:lua:recent "e-102" 3
redis-cli LRANGE demo:list:lua:recent 0 -1
```

Đối số `1` ngay sau chuỗi script là **số lượng key**; `demo:list:lua:recent` là `KEYS[1]`, sau đó `"e-101"` và `3` được đưa vào `ARGV`. Đoạn EVAL một dòng chỉ minh họa **LPUSH + LTRIM**, còn bản script dài phía trên thêm tùy chọn TTL.

Trên PowerShell hoặc shell khác, cách trích dẫn có thể khác; khi tích hợp vào Java hãy truyền script qua API client thay vì ghép một chuỗi shell dài.

### 6.2. Vì sao không đưa mọi xử lý vào Lua?

Redis thực thi script trong đường xử lý lệnh. Script có thể bảo đảm nguyên tử nhưng **script chạy quá lâu sẽ chặn các client khác**, giống một lệnh Redis nặng. Ở bài toán capped list, chỉ nên thực hiện công việc ngắn: kiểm tra input, thêm, cắt và trả kết quả nhỏ.

Không đặt các vòng lặp xử lý hàng trăm nghìn phần tử hoặc gọi mạng/DB bên ngoài vào Lua. Hãy giữ phần tính toán và gọi upstream ở Java, dùng script cho những cập nhật cần nguyên tử trên Redis.

## 7. Ví dụ Java Lettuce: ghi lịch sử gần nhất theo một script

Ví dụ dành cho Java 17 trở lên, dùng Lettuce (thư viện `lettuce-core`) kết nối tới Redis standalone ở `127.0.0.1:6379`. Trong môi trường khác, hãy cấu hình URL, xác thực hoặc TLS tương ứng.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;

public class BoundedHistoryExample {
    private static final String APPEND_AND_TRIM = """
        local limit = tonumber(ARGV[2])
        if not limit or limit < 1 or limit ~= math.floor(limit) then
            return redis.error_reply("invalid limit")
        end

        redis.call("LPUSH", KEYS[1], ARGV[1])
        redis.call("LTRIM", KEYS[1], 0, limit - 1)
        return redis.call("LLEN", KEYS[1])
        """;

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:list:java:recent:42";
            int maxItems = 100;
            String eventJson =
                    "{\"eventId\":\"e-1004\",\"type\":\"ORDER_UPDATED\"}";

            Long length = redis.eval(
                    APPEND_AND_TRIM,
                    ScriptOutputType.INTEGER,
                    new String[] { key },
                    eventJson,
                    Integer.toString(maxItems)
            );

            // 20 bản ghi mới nhất, không xóa dữ liệu.
            List<String> latest20 = redis.lrange(key, 0, 19);

            System.out.println("List length = " + length);
            System.out.println("Latest = " + latest20);
        } finally {
            client.shutdown();
        }
    }
}
```

**Giải thích:**

- `RedisCommands.eval` gửi script với **một key rõ ràng** và hai đối số: payload, giới hạn.
- `LPUSH` thêm chuỗi JSON như một **phần tử List**; Redis không tự hiểu nội dung JSON hay validate schema.
- `LTRIM 0 99` giữ tối đa 100 phần tử mới nhất.
- `LLEN` trong script trả kích thước sau cập nhật, kiểu integer được Lettuce ánh xạ thành `Long`.
- `LRANGE 0 19` đọc tối đa 20 phần tử mới nhất.

Ví dụ dùng `EVAL` cho dễ hiểu; trong ứng dụng lưu lượng cao có thể dùng cách cache script (`SCRIPT LOAD`/`EVALSHA`), Redis Functions hoặc API thư viện thích hợp sau khi đánh giá phiên bản và quyền ACL. Client cần xử lý reconnect và timeout; một phản hồi bị mất **không chứng minh** lệnh chưa chạy. Việc gửi lại event có thể tạo phần tử trùng.

Để tránh biến động TTL ngoài ý muốn, ví dụ Java không đặt TTL cho key; nếu muốn hết hạn sau một thời gian không có hoạt động, hãy dùng script ở mục 6 và làm rõ chính sách ở mục tiếp theo.

## 8. TTL của List: hết hạn toàn bộ key, không phải từng phần tử

`EXPIRE` đặt thời hạn cho **key List**:

```bash
redis-cli LPUSH demo:list:alerts:42 "alert-1"
redis-cli EXPIRE demo:list:alerts:42 86400
redis-cli TTL demo:list:alerts:42
```

Sau khoảng 86.400 giây (24 giờ), nếu không có thay đổi deadline, **toàn bộ key List** hết hạn. Mỗi phần tử trong List không được nhận một TTL riêng chỉ vì nó được thêm bằng `LPUSH`.

### 8.1. Cập nhật List có tự làm mới TTL không?

`LPUSH`, `RPUSH` và `LTRIM` thông thường **giữ nguyên TTL của key hiện có**. Ví dụ:

```bash
redis-cli LPUSH demo:list:alerts:42 "alert-2"
redis-cli TTL demo:list:alerts:42
```

TTL sẽ tiếp tục giảm theo deadline đang có. Nếu muốn “danh sách biến mất sau 24 giờ **không nhận sự kiện mới**”, cần **đặt lại `EXPIRE 86400` sau mỗi lần thêm**, và gộp việc đặt TTL vào transaction/script để tránh trạng thái cập nhật chưa đầy đủ.

Trong script ở mục 6, khi `idleTtl > 0`, mỗi lần ghi sẽ gọi `EXPIRE`; đây là chính sách **sliding idle expiration**. Chỉ nên dùng khi muốn xóa toàn bộ lịch sử sau một khoảng thời gian không hoạt động.

### 8.2. Giới hạn theo số lượng khác giới hạn theo tuổi

Giả sử List chứa 100 sự kiện cuối cùng. Nếu một người dùng không hoạt động trong nhiều tháng, 100 sự kiện đó vẫn có thể tồn tại **vô hạn** nếu key không có TTL. Nếu đặt TTL 30 ngày cho key, Redis sẽ xóa **toàn bộ List** khi deadline đến, chứ không tự xóa riêng những phần tử quá 30 ngày.

| Yêu cầu | Redis List giới hạn N có đáp ứng trực tiếp không? |
| --- | --- |
| Giữ **100 sự kiện được ghi gần nhất** | **Có**, dùng `LPUSH + LTRIM 0 99` |
| Lịch sử tự mất sau **7 ngày không hoạt động** | **Có thể**, đặt `EXPIRE` lại ở mỗi lần thêm |
| Giữ **mọi sự kiện trong 7 ngày gần nhất**, không phụ thuộc số sự kiện | **Không trực tiếp**; List không có TTL riêng cho mỗi phần tử |
| Giữ tối đa **100 phần tử và tổng cộng không vượt 1 MiB** | **Không trực tiếp**; phải giới hạn kích thước từng phần tử/giám sát thêm |
| Truy vấn theo timestamp của sự kiện | Không thuận tiện; cân nhắc Sorted Set hoặc Stream |

Nếu cần xóa theo **tuổi từng phần tử**, có thể lưu timestamp trong dữ liệu rồi xử lý dọn theo logic ứng dụng, nhưng Redis List không hỗ trợ cắt trực tiếp bằng giá trị timestamp. Với yêu cầu truy vấn/dọn theo thời gian thường xuyên, Sorted Set với score thời gian hoặc Stream với chính sách retention phù hợp thường là lựa chọn tự nhiên hơn.

## 9. Hai cách giữ phần tử mới nhất: thêm trái hoặc thêm phải

Không bắt buộc phải chọn đầu trái. Điều quan trọng là **thống nhất chiều danh sách** giữa writer và reader.

### 9.1. Mới nhất bên trái (phù hợp UI hiển thị ngược thời gian)

```text
LPUSH key new-event
LTRIM key 0 N-1
LRANGE key 0 N-1
```

- Phần tử vừa ghi nằm ở index `0`.
- UI đọc `LRANGE key 0 19` để lấy 20 bản ghi mới nhất.
- Việc trim loại các phần tử cũ ở bên phải.

### 9.2. Mới nhất bên phải (phù hợp khi chỉ append cuối)

```text
RPUSH key new-event
LTRIM key -N -1
LRANGE key -N -1
```

Với `N = 3`, giả sử `RPUSH` lần lượt `e1`, `e2`, `e3`, `e4`:

```text
Trước trim: [e1, e2, e3, e4]
LTRIM -3 -1
Sau trim:   [e2, e3, e4]
                    mới nhất ở phải
```

`LRANGE key -3 -1` trả theo thứ tự **cũ → mới**, không tự đảo thứ tự thành mới → cũ. Nếu UI muốn mới nhất trước, ứng dụng cần đảo thứ tự hoặc dùng mô hình thêm trái.

**Không trộn hai chiều** trên cùng một key trừ khi có thiết kế rất rõ. Một worker `LPUSH`, một worker khác `RPUSH` sẽ khiến thứ tự lịch sử không còn nhất quán theo cùng một quy ước.

## 10. Giới hạn bộ nhớ và độ phức tạp

Redis List giới hạn số lượng giúp RAM không tăng theo **số sự kiện lịch sử không giới hạn**, nhưng không bảo đảm RAM tuyệt đối cố định. Dữ liệu của mỗi phần tử có thể lớn, số key List có thể tăng và Redis còn dùng overhead bộ nhớ cho cấu trúc, kết nối, replication và persistence.

| Lệnh | Độ phức tạp thời gian điển hình | Hệ quả thiết kế |
| --- | --- | --- |
| `LPUSH key element` | O(1) cho một phần tử; O(M) nếu thêm M phần tử | Phù hợp thêm một sự kiện mới |
| `LTRIM key start stop` | O(K), K là số phần tử bị loại bỏ | Nếu trim mỗi lần ghi và chỉ bỏ 1 phần tử, thường rẻ; trim lượng lớn có thể nặng |
| `LRANGE key start stop` | O(S+M), S là khoảng tới đầu gần nhất, M là số phần tử trả về | Ưu tiên đoạn đầu gần nhất; tránh trả một List rất lớn |
| `LLEN key` | O(1) | Kiểm tra kích thước hiện tại |
| `LPOP` / `RPOP` | O(1) cho một phần tử | Thao tác tiêu thụ, **không phù hợp** nếu cần giữ lịch sử để đọc lại |

### 10.1. Ví dụ ước tính bộ nhớ

Giả sử bạn có:

- `20.000` người dùng, mỗi người một key List.
- Giới hạn `100` sự kiện/user.
- Mỗi payload trung bình khoảng `300 byte`.

Chỉ riêng payload có thể đạt:

\[
20{,}000 \times 100 \times 300
= 600{,}000{,}000\ \text{byte}
\approx 600\ \text{MB}
\]

Đây là **ước tính phần nội dung**, chưa gồm bộ nhớ cấu trúc Redis, key name, allocator fragmentation, buffer, replication và các khoản khác. Nếu mỗi phần tử là JSON 3 KiB thay vì 300 byte, dung lượng payload sẽ tăng khoảng mười lần.

Vì thế, nên đặt giới hạn **độ dài payload**, giới hạn **N**, kiểm soát số lượng **key**, và cân nhắc chỉ lưu ID để đọc chi tiết từ nguồn khác khi UI mở bản ghi.

### 10.2. Quan sát List và instance

```bash
redis-cli LLEN demo:list:recent:orders
redis-cli TYPE demo:list:recent:orders
redis-cli MEMORY USAGE demo:list:recent:orders
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

- `LLEN` cho biết **số phần tử**, không phải số byte.
- `MEMORY USAGE` ước lượng bộ nhớ mà Redis gán cho key; kết quả phụ thuộc phiên bản và cách lưu nội bộ.
- `INFO memory` giúp nhìn tải RAM của instance.
- `INFO commandstats` và `SLOWLOG` hỗ trợ phân tích loại lệnh và thời gian thực thi. `SLOWLOG` không bao gồm toàn bộ thời gian truyền mạng.
- Nếu đang có TTL, `TTL key` giúp xác minh deadline của key có bị reset ngoài ý muốn.

## 11. Phân trang lịch sử và vấn đề khi danh sách thay đổi

Ví dụ muốn hiển thị 20 bản ghi mỗi trang:

```bash
redis-cli LRANGE demo:list:recent:orders 0 19
redis-cli LRANGE demo:list:recent:orders 20 39
redis-cli LRANGE demo:list:recent:orders 40 59
```

Đây là cách đơn giản khi danh sách **ít thay đổi** và N nhỏ. Nhưng nếu có sự kiện mới được `LPUSH` vào đầu giữa hai lần tải trang, index của những phần tử cũ sẽ **dịch sang phải**.

Ví dụ:

```text
Ban đầu: [E5, E4, E3, E2, E1]
Trang 1, size=2: LRANGE 0 1 -> [E5, E4]

Có sự kiện E6 mới:
[E6, E5, E4, E3, E2, E1]

Trang 2, size=2: LRANGE 2 3 -> [E4, E3]
                                ^^ E4 bị lặp
```

Nếu danh sách đang bị cắt giới hạn ở cùng thời điểm, có thể xảy ra hiện tượng bản ghi bị bỏ qua giữa các trang. Vì vậy:

- Có thể dùng `LRANGE 0 19` cho **màn hình chỉ hiển thị recent activity**, làm mới toàn bộ khi cần.
- Không xem offset `LRANGE` là cursor snapshot ổn định cho lịch sử đang ghi liên tục.
- Nếu UI phải duyệt lịch sử dài theo con trỏ ổn định, hãy xem xét **Redis Streams** (ID có thứ tự) hoặc **Sorted Set** với score và phần tử định danh, hoặc database phù hợp.

Trong List không có “ID do Redis sinh cho mỗi phần tử” giống Stream; nếu cần đồng bộ/khử trùng lặp, nên lưu ID sự kiện trong payload theo quy ước ứng dụng.

## 12. Nên chọn List, Stream hay Sorted Set?

| Bài toán | List giới hạn N | Redis Stream | Sorted Set |
| --- | --- | --- | --- |
| Hiển thị vài sự kiện **mới ghi** gần nhất | **Rất phù hợp** với `LPUSH + LTRIM` | Có thể dùng | Có thể dùng |
| Cần **consumer group**, ACK và đọc luồng sự kiện | Không phải lựa chọn mặc định | **Phù hợp hơn** | Phải tự xây cơ chế |
| Cần đọc theo **ID bản ghi có thứ tự** | Không có ID tự sinh | **Có ID Stream** | Ứng dụng tự đặt member/score |
| Cần giữ **N sự kiện mới nhất** | `LTRIM` | `XADD MAXLEN`/`XTRIM` theo chính sách | `ZREMRANGEBYRANK` với score phù hợp |
| Cần truy vấn/xóa theo **timestamp** | Không thuận tiện | Có chiến lược dùng ID/thời gian và trim thích hợp | **Phù hợp** khi score là timestamp |
| Cần phần tử **duy nhất theo event ID** | Cho phép trùng phần tử | ID Stream duy nhất; nghiệp vụ vẫn cần chống retry trùng ý nghĩa | Member duy nhất trong một Sorted Set |
| Cần lịch sử dài hạn/kiểm toán chính thức | Không nên dùng đơn lẻ | Phải thiết kế persistence/retention và backup | Phải thiết kế persistence/retention và backup |

**Redis List giới hạn N phù hợp với “recent view” hoặc cache của lịch sử**, không tự cung cấp cơ chế retry, ACK, consumer group, snapshot ổn định hay lưu bền tuyệt đối.

### 12.1. Khi dùng Stream để giữ lượng sự kiện xấp xỉ N

Ở Redis Streams, có thể thêm sự kiện và cắt độ dài ngay trên lệnh thêm:

```text
XADD recent:events MAXLEN ~ 1000 * type order_updated order_id 1004
```

Dấu `~` cho phép cắt **xấp xỉ** để tối ưu hiệu năng; không nên hiểu rằng độ dài luôn bằng đúng 1.000. Muốn giới hạn chính xác, cần chọn chế độ/chiến lược trim phù hợp và xem ảnh hưởng hiệu năng. Stream còn có ID, lệnh đọc theo ID và consumer groups, nhưng mô hình dữ liệu cũng phức tạp hơn List.

### 12.2. Khi dùng Sorted Set cho thứ tự theo timestamp

Ví dụ mỗi sự kiện có một member ID duy nhất:

```text
ZADD recent:activity 1730000000000 "event-1001"
ZADD recent:activity 1730000001000 "event-1002"
```

Bạn có thể lấy các phần tử theo thứ tự score, cắt các phần tử cũ theo rank hoặc theo timestamp. Cần xử lý trường hợp nhiều sự kiện có cùng timestamp và sự kiện tới muộn; Sorted Set sắp theo **score**, không theo thời điểm Redis nhận `ZADD` nếu score là timestamp do ứng dụng cung cấp.

## 13. Thiết kế khóa, dữ liệu và phân tách tải

Một số ví dụ tên key:

```text
recent:activities:user:42
recent:orders:shop:42
recent:alerts:tenant:acme
recent:errors:service:checkout
```

Quy ước cần thống nhất:

- **Phạm vi lịch sử**: theo người dùng, cửa hàng, tenant, service hoặc một đối tượng nghiệp vụ.
- **Giới hạn N theo nhóm**: ví dụ 20 thông báo gần nhất, 100 hoạt động gần nhất; không bắt buộc mọi key dùng cùng N.
- **Chiều sắp xếp**: `LPUSH` để mới nhất bên trái hoặc `RPUSH` để mới nhất bên phải.
- **Định dạng phần tử**: event ID hay JSON; xác định schema/version để client có thể đọc sau khi thay đổi.
- **Chính sách TTL**: giữ mãi đến khi có cập nhật, xóa sau thời gian không hoạt động, hay dọn theo vòng đời người dùng.
- **Khi dữ liệu vượt giới hạn**: các bản ghi cũ đã bị trim **không thể truy vấn lại từ List**; nguồn lịch sử chính phải nằm nơi khác nếu cần.

### 13.1. Redis Cluster và một key nóng

Mỗi key List thuộc một hash slot và được phục vụ bởi một primary tại một thời điểm. Một List chung cho toàn hệ thống có thể trở thành **hot key** nếu mọi service ghi vào nó.

Tách lịch sử theo thực thể như `recent:activities:user:42` phân phối tải tốt hơn khi key được băm ra nhiều slot. Nếu một thao tác cần đồng thời cập nhật List và một key chỉ mục khác trong Lua/transaction ở Redis Cluster, các key phải tương thích với quy tắc **cùng hash slot** đối với thao tác nhiều key.

Ví dụ hash tag khi cần gom các key liên quan cho một người dùng:

```text
recent:activities:{user42}
recent:activities:metadata:{user42}
```

Không lạm dụng cùng một hash tag cho **mọi người dùng**, vì tất cả các key đó có thể tập trung vào một slot và gây lệch tải.

### 13.2. Tính nhất quán và độ bền

Redis xử lý các lệnh cập nhật List trên primary, nhưng việc sao chép sang replica thường **bất đồng bộ**. Đọc ngay từ replica có thể chưa thấy sự kiện vừa ghi.

Nếu Redis khởi động lại sau sự cố, số sự kiện có thể khôi phục phụ thuộc **RDB, AOF, cấu hình fsync và trạng thái tệp lưu bền**. `LPUSH` trả thành công không tự có nghĩa tất cả replica đã nhận dữ liệu hoặc bản ghi đã được đồng bộ bền vững xuống đĩa.

Với lịch sử giao dịch, audit hoặc compliance, phải có nguồn dữ liệu bền vững/backup thích hợp. List giới hạn N nên được xem như **lớp hiển thị/cache gần đây**, không thay thế cơ sở dữ liệu gốc.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ `LPUSH` mà không `LTRIM` | List tăng vô hạn | Thêm cắt danh sách sau mỗi lần ghi |
| `LTRIM key 0 N` với mục tiêu N phần tử | Giữ tối đa N+1 vì stop là chỉ số bao gồm | Dùng `LTRIM key 0 N-1` |
| Đặt N=0 rồi tính `0, N-1` | `LTRIM key 0 -1` **giữ toàn bộ** | Validate `N >= 1` trước cập nhật |
| Gửi hai lệnh rời rạc cho một cập nhật cần tính nguyên tử | Reader có thể thấy dài quá N; crash để lại trạng thái tạm | Dùng `MULTI/EXEC` hoặc Lua script |
| Trộn `LPUSH` và `RPUSH` vào cùng key | Thứ tự mới/cũ bị phá vỡ | Chọn một chiều cố định |
| Dùng `LPOP` để hiện lịch sử | Đọc là xóa bản ghi | Dùng `LRANGE` cho UI |
| `LRANGE 0 -1` trên List rất lớn | Phản hồi lớn và tăng độ trễ | Đặt giới hạn N và giới hạn số phần tử đọc |
| Coi List là tập hợp phần tử duy nhất | Retry tạo sự kiện trùng | Thiết kế event ID và idempotency |
| Coi thứ tự List là thứ tự thời gian nghiệp vụ | Sự kiện tới muộn có thể đứng trước sự kiện sớm được nhận | Dùng score thời gian/ID thích hợp nếu cần |
| Dùng TTL key để xóa từng sự kiện quá tuổi | Toàn bộ List hết hạn cùng lúc | Dùng cơ chế lưu theo timestamp hoặc cấu trúc phù hợp |
| Gọi `EXPIRE` sau mỗi ghi nhưng tưởng là tuổi tối đa của phần tử | TTL bị kéo dài sau mỗi activity | Ghi rõ đây là **idle TTL**, không phải per-event TTL |
| Dùng offset `LRANGE` như cursor ổn định | Có thể lặp/bỏ qua phần tử khi List thay đổi | Thiết kế cursor/ID với Stream/Sorted Set |
| Lưu payload khổng lồ và chỉ dựa vào N | RAM tăng mạnh dù N cố định | Giới hạn byte/phần tử; chỉ lưu ID nếu hợp lý |
| Dùng List làm hệ thống audit duy nhất | Trim, eviction, restart có thể làm mất lịch sử | Ghi vào hệ thống lịch sử chính bền vững |
| Key hiện có kiểu String hoặc Hash | `LPUSH` / `LRANGE` có thể trả `WRONGTYPE` | Chuẩn hóa prefix và kiểm tra `TYPE` |

## 15. Bài tập thực hành kèm đáp án

### Bài 1. Xác định thứ tự sau khi trim

Trên một List rỗng:

```text
LPUSH demo:list:exercise:1 A
LPUSH demo:list:exercise:1 B
LPUSH demo:list:exercise:1 C
LPUSH demo:list:exercise:1 D
LTRIM demo:list:exercise:1 0 2
LRANGE demo:list:exercise:1 0 -1
```

**Đáp án:** `[D, C, B]`. `A` là phần tử cũ nhất bị trim. `LLEN` trả `3`.

### Bài 2. Giữ 100 hoạt động gần nhất

**Câu hỏi:** Viết hai lệnh Redis để thêm `event-42` và chỉ giữ 100 hoạt động gần nhất, với mới nhất ở đầu trái.

**Đáp án:**

```text
LPUSH recent:activities:user:42 event-42
LTRIM recent:activities:user:42 0 99
```

Nếu nhiều client đồng thời ghi và cần duy trì tính nguyên tử cho cặp lệnh, đặt chúng trong `MULTI/EXEC` hoặc script Lua.

### Bài 3. Đọc lịch sử nhưng không tiêu thụ

**Câu hỏi:** Cần trả 10 bản ghi mới nhất để hiển thị thông báo, không xóa dữ liệu. Dùng gì?

**Đáp án:** `LRANGE recent:alerts:user:42 0 9`. Không dùng `LPOP`/`RPOP` vì chúng loại phần tử khỏi List.

### Bài 4. TTL sau một lần ghi mới

**Câu hỏi:** List có TTL còn 15 phút. Sau `LPUSH` và `LTRIM`, TTL có tự trở về 24 giờ không?

**Đáp án:** Không. Các lệnh này thông thường giữ deadline của key. Muốn “hết hạn sau 24 giờ không có hoạt động”, phải đặt lại `EXPIRE 86400` trong chính sách ghi, tốt nhất là gộp nguyên tử.

### Bài 5. Vì sao offset pagination bị trùng?

**Câu hỏi:** Trang 1 đọc `LRANGE 0 9`. Sau đó có 3 sự kiện mới được thêm bên trái. Trang 2 đọc `LRANGE 10 19`. Vì sao có thể thấy bản ghi từ trang 1?

**Đáp án:** Khi thêm phần tử ở bên trái, chỉ số của các phần tử cũ dịch sang phải. Trang 2 dùng offset cố định trên **danh sách đã thay đổi**, nên có thể lấy lại phần tử cũ. List không cung cấp snapshot/cursor ổn định.

### Bài 6. Chọn cấu trúc cho yêu cầu khác nhau

**Câu hỏi:** Sản phẩm muốn hiển thị 20 thao tác mới nhất; hệ thống xử lý sự kiện cần consumer groups và ACK; hệ thống báo cáo cần truy vấn theo khoảng timestamp. Bạn chọn gì?

**Đáp án:** List giới hạn N cho recent view; Stream cho pipeline cần consumer group/ACK; Sorted Set có score thời gian (hoặc kho dữ liệu khác) cho truy vấn thời gian nếu phù hợp. Lựa chọn thực tế còn phụ thuộc durability, chi phí và tính nhất quán.

### Bài 7. Đọc thêm phần tử mới nhất trong transaction

**Câu hỏi:** Nếu một writer chạy `LPUSH` và `LTRIM` trong `MULTI/EXEC`, client khác có thể đọc List ở giữa hai lệnh không?

**Đáp án:** Không. Trong khi `EXEC` thực thi, Redis chạy các lệnh transaction liên tiếp, không chen lệnh khác ở giữa. Tuy nhiên, một script hay transaction không tự làm các lần retry ghi sự kiện trở nên idempotent.

### Bài 8. List đã giới hạn 100 phần tử, vì sao RAM vẫn tăng?

**Đáp án:** Có thể số key List tăng, payload từng phần tử lớn dần, buffer và overhead tăng hoặc allocator chưa trả RAM về OS. Cần theo dõi `LLEN`, `MEMORY USAGE`, `INFO memory`, số key và kích thước payload; giới hạn N chỉ kiểm soát **số phần tử trên một List**.

## 16. Checklist triển khai

Trước khi dùng capped List trong ứng dụng Java hoặc service có nhiều writer, xác minh:

1. **Mục đích** là hiển thị/lưu tạm các bản ghi gần nhất, không phải audit log hay hàng đợi có bảo đảm giao nhận.
2. **Key name** xác định rõ phạm vi lịch sử, ví dụ theo user hoặc shop, và không xung đột kiểu dữ liệu.
3. **Chiều List** được chuẩn hóa: mới nhất ở trái nếu dùng `LPUSH`.
4. **Giới hạn N** là số nguyên dương, phù hợp RAM và nhu cầu hiển thị; có kiểm tra đầu vào.
5. **Ghi + trim** được gộp nguyên tử nếu reader không được thấy trạng thái tạm hoặc nhiều writer hoạt động.
6. **Payload** có schema/version/ID và kích thước hợp lý; retry không làm sai ý nghĩa của lịch sử.
7. **TTL** được thiết kế cho key List; không nhầm với retention theo tuổi từng phần tử.
8. **Đọc lịch sử** bằng `LRANGE` trong đoạn nhỏ; không xây pagination offset như snapshot trên List biến động.
9. **Replication/persistence** được đánh giá theo mức mất dữ liệu chấp nhận được; dữ liệu gốc cần thiết được lưu ở hệ thống khác nếu phải bảo toàn.
10. **Theo dõi vận hành** có `LLEN`, memory, latency và số lượng key List; kiểm tra hành vi dưới tải concurrent.

## 17. Ghi nhớ

- **Danh sách giới hạn kích thước** với phần tử mới nhất ở trái dùng mẫu `LPUSH key value` rồi `LTRIM key 0 N-1`.
- **`LRANGE` đọc lịch sử mà không xóa**, `LLEN` kiểm tra độ dài; chỉ số kết thúc được tính **bao gồm**, nên giữ 100 phần tử phải dừng ở 99.
- Khi cần **một cập nhật logic nguyên tử**, dùng `MULTI/EXEC` hoặc Lua để không lộ trạng thái giữa thêm và cắt.
- List **có thể chứa phần tử trùng**; retry sau timeout có thể thêm cùng sự kiện lần nữa.
- **Giới hạn N không phải retention theo tuổi hay giới hạn byte cứng**. `EXPIRE` áp dụng cho cả key, không phải từng phần tử.
- List phù hợp cho **recent view** nhỏ. Stream thích hợp hơn cho luồng sự kiện có ID/consumer group; Sorted Set hữu ích khi cần sắp và xóa theo score/timestamp.
- Với dữ liệu quan trọng, List giới hạn N nên là **lớp đọc gần nhất**, không phải nguồn lịch sử duy nhất; hãy tính đến persistence, replication, backup và nguồn dữ liệu gốc.

Khi nắm vững `LPUSH`, `LTRIM`, `LRANGE`, giới hạn theo số lượng và tính nguyên tử, bạn có thể xây lịch sử hoạt động mới nhất có chi phí được kiểm soát, phục vụ tốt giao diện và cache, đồng thời tránh dùng sai List cho những nhu cầu cần truy vấn theo thời gian hoặc bảo đảm giao nhận.

