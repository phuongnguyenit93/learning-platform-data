# Tính nguyên tử của một lệnh và giới hạn giữa nhiều lệnh

## 1. Vì sao tính nguyên tử là nền tảng khi dùng Redis?

Redis là hệ thống dữ liệu khóa–giá trị thường được dùng làm cache, bộ đếm, kho trạng thái phiên, hàng đợi và nơi phối hợp các tác vụ đồng thời. Nhiều ứng dụng và nhiều tiến trình có thể gửi lệnh đến cùng một Redis server. Nếu hai ứng dụng cùng cập nhật một khóa, điều quan trọng không chỉ là **lệnh nào chạy nhanh hơn**, mà còn là **đơn vị thao tác nào được Redis bảo đảm thực hiện trọn vẹn**.

**Tính nguyên tử (atomicity)** của một thao tác nghĩa là các client khác không quan sát được trạng thái trung gian của thao tác đó: xét theo thứ tự thực thi trên một Redis server, thao tác hoàn tất trước khi thao tác tiếp theo can thiệp vào dữ liệu liên quan. Đối với các lệnh thông thường như `INCR`, `HSET`, `LPUSH` hoặc `ZINCRBY`, Redis thực thi một lệnh như một đơn vị nguyên tử trên server.

Điều này **không** có nghĩa rằng một chuỗi lệnh do ứng dụng gửi lên cũng tự động nguyên tử. Ví dụ, hai lệnh `GET` rồi `SET` vẫn là hai thao tác độc lập; client khác có thể cập nhật khóa ở giữa.

Mục tiêu của bài học:

- Phân biệt nguyên tử của **một lệnh** với sự phối hợp **nhiều lệnh**.
- Nhận ra các lỗi cạnh tranh dữ liệu như *lost update*, kiểm tra rồi hành động (*check-then-act*) và khoảng trống giữa ghi dữ liệu với gán TTL.
- Chọn đúng công cụ: lệnh tích hợp sẵn, `MULTI/EXEC`, `WATCH` hoặc Lua script.
- Hiểu phạm vi bảo đảm khi có replication, Redis Cluster, persistence và nhiều Redis server.

## 2. Redis thực thi lệnh như thế nào?

Trong mô hình Redis thông thường, phần xử lý lệnh và thay đổi cấu trúc dữ liệu chủ yếu được thực thi tuần tự trên luồng thực thi chính của **một Redis server**. Redis có thể sử dụng luồng phụ cho một số tác vụ I/O hoặc công việc nền; điều đó không làm cho hai lệnh sửa cùng dữ liệu được chạy đồng thời trong phần thực thi lệnh chính.

Giả sử khóa `counter:views` đang có giá trị `10`:

~~~text
Client A                  Redis server                 Client B
   |                           |                           |
   |------ INCR counter:views ->|                           |
   |                           | 10 -> 11 (trọn một lệnh)   |
   |<------------ 11 ----------|                           |
   |                           |<--- INCR counter:views ---|
   |                           | 11 -> 12 (trọn một lệnh)   |
   |                           |------------ 12 ---------->|
~~~

Kết quả cuối là `12` bất kể Redis xếp A trước B hay B trước A. Mỗi lần `INCR` vừa đọc giá trị hiện tại vừa tăng và ghi lại trong **cùng một lệnh Redis**. Client còn lại không thể chen một lệnh vào giữa phần đọc và phần ghi nội bộ của `INCR`.

Phạm vi cần nhớ:

1. Bảo đảm này áp dụng cho xử lý lệnh trên **một Redis server**, không tự động mở rộng thành một giao dịch phân tán giữa nhiều server.
2. “Nguyên tử” nói về khả năng xen ngang của thao tác khác; nó **khác** với việc dữ liệu đã được ghi bền xuống ổ đĩa hoặc đã có mặt trên replica.
3. Những lệnh có cơ chế **chờ** như `BLPOP` hoặc `XREAD BLOCK` có thể đăng ký trạng thái chờ rồi nhường server xử lý các client khác. Không nên diễn giải “một lệnh nguyên tử” thành “mọi lệnh đều chiếm server trong suốt thời gian chờ”.

## 3. Bẫy kinh điển: `GET` rồi `SET` làm mất cập nhật

Giả sử `SET counter:orders 100` đã được thực hiện. Hai ứng dụng A và B đều muốn tăng bộ đếm thêm một đơn vị nhưng tự viết logic “đọc–tính–ghi”:

~~~text
Thời điểm    Client A                      Client B
t1           GET counter:orders -> 100
t2                                         GET counter:orders -> 100
t3           SET counter:orders 101
t4                                         SET counter:orders 101

Giá trị cuối: 101. Kỳ vọng đúng: 102.
~~~

Từng `GET` và từng `SET` đều là lệnh nguyên tử, nhưng **toàn bộ chuỗi `GET → cộng 1 → SET` không nguyên tử**. B ghi đè kết quả của A. Đây là lỗi *lost update* (mất cập nhật).

Cách xử lý đúng khi chỉ cần tăng một bộ đếm:

~~~redis
SET counter:orders 100
INCR counter:orders
INCR counter:orders
GET counter:orders
# "102"
~~~

Không cần khóa ở phía ứng dụng vì `INCR` đã diễn đạt chính xác phép cập nhật mong muốn. Với các kiểu dữ liệu khác, nên ưu tiên lệnh có sẵn thực hiện trọn thao tác: `HINCRBY` cho field trong Hash, `ZINCRBY` cho điểm trong Sorted Set, `SADD` để thêm phần tử vào Set, `LPUSH` hoặc `RPUSH` để thêm vào List.

### Ví dụ trong ứng dụng Java

Với Lettuce, các luồng hoặc instance Java có thể cùng cập nhật bộ đếm thông qua một lệnh `INCR`:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class AtomicCounterDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            Long newValue = redis.incr("metrics:views:home");
            System.out.println("Lượt xem mới: " + newValue);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Thay `redis.incr(...)` bằng hai lần gọi `redis.get(...)` và `redis.set(...)` sẽ tạo lại khoảng trống cạnh tranh, dù cả hai lệnh được gọi từ cùng một hàm Java. `synchronized` trong một JVM cũng không bảo vệ được khi có nhiều instance ứng dụng.

## 4. “Kiểm tra rồi hành động” cũng có thể sai

Hãy xét kho hàng còn một sản phẩm. Hai client cùng thực hiện:

~~~text
GET stock:sku-42         # mỗi client đều thấy 1
Nếu số lượng > 0:
    DECR stock:sku-42    # cả hai có thể cùng giảm
~~~

`DECR` riêng lẻ là nguyên tử, nhưng điều kiện “chỉ giảm nếu còn hàng” nằm **ngoài** lệnh. Do đó, hai client có thể đều vượt qua kiểm tra ban đầu và cuối cùng đưa tồn kho xuống `-1`. Một phép tăng/giảm nguyên tử không tự thực thi mọi ràng buộc nghiệp vụ quanh nó.

Các biến thể của lỗi này rất phổ biến:

- Đọc số dư rồi trừ tiền bằng `SET` mà không kiểm tra lại số dư.
- `EXISTS` một khóa rồi `SET` khóa đó, giả định không ai khác tạo khóa ở giữa.
- `GET` giá trị hiện tại rồi quyết định `DEL`, trong lúc client khác có thể thay giá trị.
- Đọc nhiều khóa bằng những lệnh riêng để tạo báo cáo, rồi giả định tất cả phản ánh cùng một thời điểm.

Nguyên tắc thiết kế: **đưa điều kiện kiểm tra và thay đổi trạng thái vào cùng một đơn vị được Redis bảo đảm**, hoặc sử dụng cơ chế phát hiện xung đột rồi thử lại.

## 5. Khi nào chỉ cần một lệnh Redis?

Redis đã cung cấp nhiều lệnh đủ biểu đạt bài toán mà không cần giao dịch:

| Nhu cầu | Chuỗi dễ gặp lỗi | Lựa chọn phù hợp |
|---|---|---|
| Tăng bộ đếm | `GET` → cộng → `SET` | `INCR` / `INCRBY` |
| Tăng một trường Hash | `HGET` → cộng → `HSET` | `HINCRBY` |
| Cộng điểm xếp hạng | `ZSCORE` → cộng → `ZADD` | `ZINCRBY` |
| Chỉ tạo khóa khi chưa tồn tại | `EXISTS` → `SET` | `SET key value NX` |
| Ghi giá trị đồng thời đặt TTL | `SET` → `EXPIRE` | `SET key value EX seconds` hoặc `PX milliseconds` |
| Đổi giá trị và lấy giá trị cũ | `GET` → `SET` | `GETSET` hoặc tùy chọn `GET` của `SET` |
| Thêm phần tử duy nhất | `SISMEMBER` → `SADD` | `SADD` (trả số phần tử mới được thêm) |

Ví dụ đặt giá trị cache với TTL trong cùng một lệnh:

~~~redis
SET cache:product:42 "{ \"name\": \"Bút\", \"price\": 15000 }" EX 60
~~~

Redis đặt giá trị **và** thời gian hết hạn như một thao tác. Nếu dùng `SET` rồi `EXPIRE`, ứng dụng có thể lỗi hoặc đứt kết nối sau `SET`; khi đó khóa có thể tồn tại mà không có TTL. Client khác cũng có thể đọc dữ liệu trong khoảng giữa hai lệnh.

**Lưu ý:** Lệnh mạnh hơn không tự động bảo đảm quy tắc nghiệp vụ phức tạp. `DECR` bảo đảm phép trừ nguyên tử, nhưng vẫn cho phép số âm. Nếu cần điều kiện “chỉ trừ khi còn hàng”, phải kết hợp điều kiện với cập nhật theo các cách ở phần tiếp theo.

## 6. Pipelining giúp giảm độ trễ, không tạo giao dịch

Khi **pipeline**, client gửi nhiều lệnh liên tiếp mà không đợi phản hồi của từng lệnh; nhờ đó giảm số vòng trao đổi mạng (*round trip*). Tuy nhiên, pipeline là tối ưu hiệu năng truyền lệnh, **không tạo bảo đảm nguyên tử cho cả nhóm lệnh**.

~~~text
Client A pipeline: GET k; SET k 11
Client B:          SET k 99
~~~

Không được xây dựng tính đúng đắn dựa trên giả định rằng mọi lệnh nằm trong cùng pipeline sẽ luôn được coi là một giao dịch không thể xen ngang. Trình tự thực tế còn phụ thuộc cách server nhận và xử lý dữ liệu từ các kết nối. Trong một kết nối, các lệnh vẫn được xử lý theo thứ tự gửi, nhưng điều đó không loại bỏ can thiệp từ kết nối khác giữa những lệnh độc lập.

Một pipeline `GET` rồi `SET` vì thế **không sửa** được lỗi mất cập nhật. Nếu yêu cầu là “tăng 1”, hãy gửi một lệnh `INCR`; nếu cần nhóm điều kiện và cập nhật, cân nhắc `WATCH` hoặc Lua.

## 7. `MULTI/EXEC`: thực thi cả nhóm lệnh liên tiếp

Redis hỗ trợ giao dịch bằng:

- `MULTI`: bắt đầu chế độ xếp hàng lệnh.
- Các lệnh sau `MULTI`: được trả về `QUEUED`, chưa thực thi ngay.
- `EXEC`: thực thi các lệnh đã xếp hàng theo thứ tự, **không cho lệnh của client khác xen vào giữa nhóm này** trên cùng Redis server.
- `DISCARD`: hủy nhóm lệnh đang xếp hàng trước khi `EXEC`.

~~~redis
MULTI
INCR metrics:orders
INCR metrics:orders:today
EXPIRE metrics:orders:today 86400
EXEC
~~~

Trong lúc `EXEC` thực thi, client khác không quan sát được trạng thái sau lệnh `INCR` thứ nhất nhưng trước lệnh `INCR` thứ hai. Đây là thuộc tính hữu ích khi phải cập nhật nhiều khóa trên cùng server.

Tuy nhiên, **`MULTI/EXEC` không tự bảo vệ được quyết định dựa trên giá trị đọc trước `MULTI`**. Nếu client gửi `GET stock:sku-42` rồi mới `MULTI`/`DECR`/`EXEC`, client khác vẫn có thể thay đổi tồn kho sau `GET` và trước `EXEC`. Đưa `GET` vào giữa `MULTI` và `EXEC` cũng không giúp xử lý điều kiện ở ứng dụng: phản hồi của `GET` lúc đó chỉ là `QUEUED`; giá trị thật chỉ đến sau khi `EXEC` hoàn tất.

### Không có rollback kiểu cơ sở dữ liệu quan hệ

Một đặc điểm rất dễ nhầm: Redis **không tự khôi phục các lệnh đã thực thi thành công** nếu một lệnh phía sau gặp lỗi lúc thực thi.

~~~redis
SET demo:kind "hello"
MULTI
SET demo:a 1
LPUSH demo:kind x
SET demo:b 2
EXEC
~~~

`LPUSH demo:kind x` sẽ lỗi `WRONGTYPE` vì `demo:kind` là String, không phải List; nhưng `SET demo:a 1` và `SET demo:b 2` vẫn có thể được thực hiện thành công. Giao dịch Redis bảo đảm **nhóm lệnh không bị xen ngang khi `EXEC`**, chứ không cung cấp rollback toàn bộ như nhiều hệ quản trị SQL.

Cần phân biệt hai thời điểm lỗi:

| Thời điểm | Ví dụ | Hệ quả |
|---|---|---|
| Lỗi khi xếp hàng | Sai cú pháp hoặc sai số tham số trước `EXEC` | Giao dịch được đánh dấu lỗi, `EXEC` từ chối thực thi nhóm lệnh (Redis hiện đại) |
| Lỗi khi thực thi | `WRONGTYPE`, phép toán trên giá trị không hợp lệ | Lệnh lỗi trả lỗi; các lệnh khác trong nhóm vẫn được thực thi |

Chỉ sử dụng `MULTI/EXEC` khi các thao tác độc lập với giá trị trả về của lệnh đứng trước, hoặc khi điều kiện xung đột được xử lý bằng `WATCH`.

## 8. `WATCH`: kiểm tra xung đột và thử lại

`WATCH` hỗ trợ **optimistic locking**: theo dõi một hoặc nhiều khóa trước khi bắt đầu `MULTI`. Nếu khóa được theo dõi bị thay đổi bởi thao tác khác trước khi `EXEC`, giao dịch sẽ bị hủy; client nhận kết quả `EXEC` rỗng (*nil/null*) và có thể thử lại từ đầu.

Quy trình giảm tồn kho có điều kiện:

~~~text
Lặp cho đến khi thành công hoặc hết số lần thử:
    WATCH stock:sku-42
    current = GET stock:sku-42
    nếu current không hợp lệ hoặc current <= 0:
        UNWATCH
        trả về "hết hàng"

    MULTI
    DECR stock:sku-42
    result = EXEC

    nếu result là nil:
        # có xung đột giữa WATCH và EXEC
        # đọc lại dữ liệu và thử lại
        tiếp tục vòng lặp
    ngược lại:
        trả về "đặt hàng thành công"
~~~

Giả sử hai client cùng đọc tồn kho bằng `1`:

1. A và B đều `WATCH` khóa rồi đọc giá trị `1`.
2. A chạy `MULTI`, `DECR`, `EXEC` thành công; tồn kho trở thành `0`.
3. B gọi `EXEC`: Redis nhận thấy khóa đã thay đổi, **không thực thi `DECR` của B**.
4. B đọc lại thấy `0` và kết thúc với kết quả hết hàng.

Lưu ý khi triển khai:

- `WATCH`, `GET`, `MULTI` và `EXEC` phải đi trên **cùng một kết nối Redis**. Khi dùng Java connection pool, không để các bước bị phân tán sang những connection khác nhau.
- `WATCH` chỉ kiểm tra xung đột, không tự chạy lại logic ứng dụng. Hãy đặt giới hạn số lần thử, cân nhắc backoff khi cạnh tranh cao và kiểm tra lại điều kiện nghiệp vụ sau mỗi lần xung đột.
- `EXEC` thành công đồng nghĩa nhóm lệnh đã được thực thi trên server, không đồng nghĩa mọi lệnh trong nhóm đều không lỗi hoặc dữ liệu đã bền vững trên replica/đĩa.
- Khóa có thể bị cập nhật, xóa, hết hạn hoặc bị eviction trong cửa sổ theo dõi. Các thay đổi do hết hạn cũng có thể khiến `EXEC` bị hủy (từ Redis 6.0.9).
- Sau `EXEC`, `DISCARD` hoặc `UNWATCH`, trạng thái theo dõi được giải phóng tương ứng; cần thiết lập lại `WATCH` cho lần thử tiếp theo.

`WATCH` phù hợp khi nghiệp vụ cần đọc giá trị để quyết định và mức xung đột vừa phải. Khi cần xử lý nhanh một điều kiện ngắn, Lua thường gọn hơn vì không cần vòng lặp qua nhiều lượt mạng.

## 9. Lua script: kiểm tra và cập nhật trong một lượt server

Redis cho phép thực thi Lua script với `EVAL`; các thao tác Redis bên trong một script được thực thi như một đơn vị nguyên tử xét từ các client khác trên cùng server. Vì vậy, ứng dụng có thể đọc tồn kho, so sánh và giảm tồn kho mà không xuất hiện khoảng trống giữa thao tác kiểm tra và ghi.

~~~redis
SET stock:sku-42 1

EVAL "
local available = tonumber(redis.call('GET', KEYS[1]) or '0')
if available <= 0 then
    return 0
end
return redis.call('DECR', KEYS[1])
" 1 stock:sku-42
~~~

Với ví dụ này, script trả `0` khi hết hàng và trả số tồn kho mới khi giảm thành công. Trường hợp đang có `1` và giảm xuống `0` cũng trả `0`, nên **không thể dùng riêng giá trị trả về để phân biệt hai tình huống**. Nên thiết kế hợp đồng trả kết quả rõ ràng, ví dụ:

~~~redis
SET stock:sku-42 1

EVAL "
local available = tonumber(redis.call('GET', KEYS[1]) or '0')
if available <= 0 then
    return {0, available}
end
local remaining = redis.call('DECR', KEYS[1])
return {1, remaining}
" 1 stock:sku-42
# {1, 0}: thành công, còn 0
# {0, 0}: từ chối, không còn hàng
~~~

Các đoạn `EVAL` được xuống dòng để dễ đọc. Khi chạy với `redis-cli`, có thể viết script thành một dòng hoặc lưu script thành file `.lua` và dùng `redis-cli --eval`.

`KEYS[1]` là tên khóa được truyền vào script, `ARGV[...]` dùng cho tham số thông thường. Trong Redis Cluster, script truy cập nhiều khóa phải tuân theo ràng buộc phân vùng/slot của cluster.

**Giới hạn của Lua:**

- Script chạy dài hoặc duyệt tập dữ liệu quá lớn có thể làm chậm xử lý các lệnh khác trên server. Giữ logic ngắn, có giới hạn số phép thao tác và tránh quét dữ liệu lớn.
- Tính nguyên tử **không đồng nghĩa với rollback**. Nếu script đã thực hiện một thay đổi rồi gặp lỗi runtime, thay đổi trước đó không tự động được hoàn tác. Cần kiểm tra kiểu dữ liệu/điều kiện trước các thao tác ghi có thể lỗi.
- Script không tự biến thao tác trên nhiều Redis server thành giao dịch phân tán.
- Logic có tác động ngoài Redis (gửi email, gọi HTTP, cập nhật SQL) không trở thành nguyên tử cùng với script Redis; cần thiết kế phối hợp ở tầng ứng dụng.

Redis Functions (nếu dùng) cũng có thể đóng gói logic thực thi phía server; các nguyên tắc về thời gian chạy, phạm vi server và các ràng buộc phân vùng vẫn cần được tính đến.

## 10. TTL: một ví dụ nhiều lệnh tưởng nhỏ nhưng nguy hiểm

Giả sử một bộ giới hạn yêu cầu tăng bộ đếm và chỉ đặt TTL khi khóa vừa được tạo. Cách đơn giản sau có cửa sổ lỗi:

~~~redis
INCR rate:user:42
EXPIRE rate:user:42 60
~~~

Nếu ứng dụng chết sau `INCR` và trước `EXPIRE`, bộ đếm có thể tồn tại mà không hết hạn. Nếu gọi `EXPIRE` sau **mọi** lần tăng, thời gian hết hạn lại bị kéo dài mỗi khi có yêu cầu, thay đổi ý nghĩa của “cửa sổ cố định”.

Một script có thể gộp toàn bộ thao tác:

~~~redis
EVAL "
local isNew = redis.call('EXISTS', KEYS[1]) == 0
local count = redis.call('INCR', KEYS[1])
if isNew then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return count
" 1 rate:user:42 60
~~~

Script kiểm tra khóa chưa có, tăng bộ đếm và gán TTL trong cùng lần thực thi. Cách kiểm tra `EXISTS` trước `INCR` cũng tránh nhầm lẫn giữa “giá trị sau tăng bằng 1” và “khóa vừa được tạo” (ví dụ khóa đã tồn tại với giá trị `0`).

Ví dụ này minh họa **nguyên tử của cập nhật cùng TTL**; một bộ rate limiter hoàn chỉnh vẫn cần định nghĩa cửa sổ thời gian, giới hạn cho phép, hành vi khi khóa bị xóa/eviction và phản hồi khi vượt hạn mức.

## 11. Cập nhật khóa có điều kiện và bài toán distributed lock

Một lệnh `SET` có thể kiểm tra điều kiện tồn tại và đặt TTL nguyên tử:

~~~redis
SET lock:job:daily "request-7f3" NX PX 30000
~~~

- `NX`: chỉ ghi nếu khóa chưa tồn tại.
- `PX 30000`: đặt TTL 30.000 mili giây cùng lúc với thao tác ghi.
- Trả `OK` nếu chiếm được khóa, hoặc nil nếu khóa đã tồn tại.

Không nên giải phóng khóa bằng `DEL lock:job:daily` một cách mù quáng. Client A có thể giữ khóa quá hạn; sau đó B nhận khóa mới; cuối cùng A xóa nhầm khóa của B. Cần so sánh token sở hữu trước khi xóa, trong **một thao tác nguyên tử**:

~~~redis
EVAL "
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
" 1 lock:job:daily "request-7f3"
~~~

Token nên đủ khó trùng và được tạo riêng cho từng lần chiếm khóa. Cơ chế trên phù hợp để giới thiệu thao tác khóa trên **một Redis instance**; tính đúng đắn của hệ thống phân tán còn phụ thuộc TTL, độ dài công việc, pause của tiến trình, failover và cơ chế bảo vệ tài nguyên đích. Không được xem một khóa Redis đơn lẻ là bảo đảm tuyệt đối rằng công việc chỉ được thực thi đúng một lần.

## 12. Những giới hạn khác phải tách riêng với atomicity

### 12.1. Một lệnh không đồng nghĩa dữ liệu đã bền vững

Redis thường xác nhận lệnh sau khi đã thực thi trên server hiện tại. Việc ghi xuống RDB/AOF và truyền sang replica là các cơ chế khác, phụ thuộc cấu hình và trạng thái hệ thống.

| Thuộc tính | Câu hỏi cần đặt | Ví dụ |
|---|---|---|
| **Atomicity** | Client khác có thể thấy trạng thái dở dang không? | `INCR` tăng bộ đếm trọn một lần |
| **Isolation của nhóm lệnh** | Có lệnh khác xen vào giữa các lệnh trong nhóm không? | `MULTI/EXEC` ngăn xen ngang khi `EXEC` chạy |
| **Durability** | Ghi đã tồn tại an toàn sau crash/khởi động lại chưa? | Phụ thuộc AOF/RDB, chính sách fsync |
| **Replication/failover** | Replica đã nhận ghi và lần chuyển primary có giữ ghi đó không? | Sao chép Redis thường bất đồng bộ |
| **Ràng buộc nghiệp vụ** | Dữ liệu có luôn tuân theo quy tắc ứng dụng không? | `DECR` vẫn cho phép tồn kho âm nếu thiếu kiểm tra |

`WAIT` có thể giúp chờ replica xác nhận đã nhận các bản ghi trước đó, nhưng bản thân nó không biến Redis thành hệ thống đồng thuận nhất quán mạnh, cũng không tự bảo đảm dữ liệu đã được ghi bền hoặc không thể mất khi failover.

### 12.2. Redis Cluster không có giao dịch xuyên mọi shard

Trên Redis Cluster, các khóa được phân phối theo **hash slot**. Các lệnh nhiều khóa, `MULTI/EXEC` và Lua script phải tuân theo ràng buộc slot/định tuyến; thường các khóa có liên quan cần cùng một slot nếu muốn thao tác nguyên tử trên chúng.

Ví dụ, hai khóa có cùng hash tag:

~~~text
stock:{sku-42}
reserved:{sku-42}
~~~

Phần `{sku-42}` giúp chúng được tính vào cùng một slot. Điều này cho phép thiết kế nhóm thao tác có liên quan trên cùng shard khi đáp ứng các quy tắc của Redis Cluster. Nó **không** tạo ra giao dịch nguyên tử giữa các shard khác nhau, cũng không bảo đảm commit đồng thời với một database bên ngoài.

### 12.3. Đọc nhiều lần không nhất thiết là một snapshot

Giả sử báo cáo đọc `GET total:orders` lúc 10:00:00 rồi `GET total:revenue` lúc 10:00:01. Mỗi `GET` là nguyên tử, nhưng hai giá trị có thể phản ánh các thời điểm khác nhau. Tương tự, một chuỗi lần gọi `SCAN` không tạo snapshot bất biến khi khóa đang được thêm/xóa trong quá trình duyệt.

Nếu cần đọc nhất quán nhiều khóa trên cùng Redis server, có thể xem xét một lệnh nhiều khóa phù hợp, `MULTI/EXEC` hoặc Lua tùy ngữ nghĩa; cần xác định chính xác “nhất quán” theo yêu cầu nghiệp vụ.

### 12.4. TTL và eviction có thể thay đổi dữ liệu giữa các lệnh

Giữa lần `GET` và lần `SET`, khóa có thể hết hạn hoặc bị loại bỏ vì chính sách giới hạn bộ nhớ (*eviction*). Không nên xây dựng quyết định quan trọng dựa trên dữ liệu đọc trước đó mà không xác thực lại tại thời điểm ghi. Đây là thêm một lý do để ưu tiên thao tác điều kiện nguyên tử hoặc `WATCH`.

## 13. Chọn công cụ theo bài toán

| Bài toán | Giải pháp ưu tiên | Điều kiện và giới hạn |
|---|---|---|
| Tăng bộ đếm, sửa một field, thêm phần tử | Lệnh tích hợp sẵn (`INCR`, `HINCRBY`, `SADD`, …) | Ngắn, rõ ngữ nghĩa, không có vòng đọc–ghi phía client |
| Ghi cache và TTL cùng lúc | `SET ... EX/PX` | Một khóa, một lệnh |
| Chạy nhiều ghi liên tiếp, không cần quyết định theo kết quả trung gian | `MULTI/EXEC` | Không bị xen ngang lúc `EXEC`, không rollback khi lỗi runtime |
| Đọc, kiểm tra rồi ghi với mức cạnh tranh vừa | `WATCH` + `MULTI/EXEC` + retry | Cùng connection; phải xử lý hủy giao dịch và giới hạn retry |
| Điều kiện và cập nhật ngắn, cần một lượt thực thi | Lua `EVAL` hoặc Redis Function | Logic chạy trên server; tránh script dài; không rollback |
| Gửi nhiều lệnh nhanh, không yêu cầu nhóm nguyên tử | Pipelining | Giảm RTT, không thay thế transaction |
| Phối hợp nhiều Redis shard hoặc Redis với SQL/API | Thiết kế giao dịch/phối hợp ở tầng hệ thống | Cần xử lý xung đột, retry, idempotency, bù trừ tùy nghiệp vụ |

Quy tắc ra quyết định đơn giản: **nếu Redis đã có một lệnh biểu diễn trọn thay đổi, dùng lệnh đó trước**. Chỉ khi nghiệp vụ yêu cầu điều kiện hoặc nhiều thao tác mới cần cơ chế bổ sung.

## 14. Thực hành kiểm chứng

Các ví dụ dưới đây có thể chạy trên Redis cục bộ với `redis-cli`. Dùng khóa thử riêng để tránh ảnh hưởng dữ liệu khác.

### Bài tập A: Kiểm tra bộ đếm nguyên tử

Khởi tạo:

~~~redis
SET lab:counter 0
~~~

Mở hai terminal, mỗi terminal chạy nhiều lần `INCR lab:counter` (có thể dùng một script client gửi 100 lệnh). Nếu A gửi 100 lệnh và B gửi 100 lệnh, sau khi tất cả hoàn tất:

~~~redis
GET lab:counter
# "200"
~~~

Giải thích vì sao cùng một giá trị khởi đầu nhưng các lệnh `INCR` không làm mất cập nhật.

### Bài tập B: Tạo tình huống tranh chấp với `WATCH`

Terminal A:

~~~redis
SET lab:stock 1
WATCH lab:stock
GET lab:stock
# "1"
~~~

Terminal B:

~~~redis
DECR lab:stock
# (integer) 0
~~~

Quay về terminal A:

~~~redis
MULTI
DECR lab:stock
EXEC
# (nil): giao dịch bị hủy do khóa đã thay đổi
GET lab:stock
# "0"
~~~

Điểm cần quan sát: `EXEC` bị hủy vì thay đổi xảy ra sau `WATCH`; vì vậy `lab:stock` không xuống `-1`. Trong sản phẩm thực tế, ứng dụng cần xử lý trường hợp nil và thử lại hoặc kết thúc theo kết quả kiểm tra mới.

### Bài tập C: So sánh TTL hai cách ghi

~~~redis
SET lab:cache "value" EX 30
TTL lab:cache
# Số giây còn lại, trong khoảng 0..30 nếu chưa hết hạn
~~~

Thảo luận: nếu tách thành `SET` rồi `EXPIRE` và ứng dụng mất kết nối giữa hai lệnh, điều gì có thể xảy ra? Tại sao một lệnh `SET ... EX` loại bỏ được khoảng trống này?

### Bài tập D: Kiểm tra lỗi runtime trong transaction

Chạy ví dụ `MULTI/EXEC` tại phần 7, rồi kiểm tra:

~~~redis
GET demo:a
GET demo:b
TYPE demo:kind
~~~

Hai khóa `demo:a`, `demo:b` vẫn được tạo dù `LPUSH` bị lỗi. Từ đó giải thích vì sao không được giả định `EXEC` có rollback.

## 15. Ghi nhớ khi thiết kế hệ thống

Lệnh nguyên tử chỉ giải quyết sự xen ngang **bên trong một thao tác Redis trên một server**. Các vấn đề thường xuất hiện tại ranh giới: giữa `GET` và `SET`, giữa ghi giá trị và gán TTL, giữa kiểm tra tồn kho và giảm tồn kho, giữa primary và replica, hoặc giữa Redis và hệ thống khác.

Khi đánh giá một thiết kế, hãy tự hỏi:

1. **Ranh giới nguyên tử thực sự nằm ở đâu?** Một lệnh, một lần `EXEC`, một Lua script hay chỉ là nhiều lời gọi trong Java?
2. **Có client khác thay đổi dữ liệu giữa lúc đọc và lúc ghi không?** Nếu có, cần lệnh điều kiện, `WATCH` hoặc Lua.
3. **Nếu lệnh giữa nhóm thất bại thì trạng thái còn hợp lệ không?** `MULTI/EXEC` và Lua không cấp rollback tự động.
4. **Nếu server crash hoặc failover thì bảo đảm cần giữ là gì?** Atomicity của lệnh khác với durability và replication.
5. **Nếu dữ liệu nằm trên nhiều shard hoặc hệ thống thì cơ chế phối hợp ở đâu?** Redis không tự bảo đảm một transaction xuyên các hệ thống.

Hiểu đúng những ranh giới này giúp tránh lỗi lost update, tồn kho âm, khóa không có TTL và các giả định nhất quán sai khi xây dựng ứng dụng Java với Redis.
