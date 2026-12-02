# Bài toán bộ đếm có thời hạn và cấp số thứ tự trong Redis

Một bộ đếm Redis có thể giải quyết hai bài toán rất khác nhau: **đếm hoạt động trong một khoảng thời gian** (ví dụ 100 yêu cầu/phút) và **cấp số thứ tự không trùng trong các yêu cầu đồng thời** (ví dụ số thứ tự xử lý đơn hàng). Cả hai thường dùng lệnh **INCR**, nhưng yêu cầu về thời hạn tồn tại, tính nguyên tử, retry và độ bền dữ liệu khác nhau đáng kể.

Bài học thuộc chương **Chuỗi và bộ đếm** của module Redis. Nội dung kết nối việc thiết kế khóa, String, TTL, cache, giao dịch, Redis Cluster và Java client với những yêu cầu vận hành cụ thể: tránh bộ đếm sống mãi vì quên TTL, tránh làm mới cửa sổ ngoài ý muốn, tránh tăng hai lần khi retry và tránh cấp lại số sau khi khóa bị xóa hoặc dữ liệu chưa được lưu bền.

## 1. Hai mục đích, hai chính sách vòng đời

| Tiêu chí | Bộ đếm có thời hạn | Bộ cấp số thứ tự |
| --- | --- | --- |
| Ví dụ | Số request theo phút, số lần thử OTP trong 15 phút, số lượt đọc cache theo giờ | ID tác vụ, số ticket, dải số phân bổ cho worker |
| Khóa thường dùng | Theo thực thể và cửa sổ thời gian | Theo namespace cần cấp số |
| Thời hạn tồn tại | **Có TTL**, theo quy tắc nghiệp vụ | Thường **không TTL**, phải được bảo vệ khỏi xóa/eviction |
| Khi hết hạn | Có thể tạo lại đếm từ 0 trong cửa sổ mới | **Không được vô tình đặt lại** vì có thể cấp số trùng |
| Tính nguyên tử tối thiểu | Tăng số và thiết lập TTL không có khoảng hở | Mỗi lần cấp số phải là một lần tăng nguyên tử |
| Retry sau timeout | Có thể làm tăng lượt đếm hai lần | Có thể tiêu thụ nhiều số hoặc trả số mới cho cùng yêu cầu |
| Yêu cầu độ bền | Tùy việc có thể tái tạo số đếm hay không | Cao nếu số được dùng làm định danh bắt buộc duy nhất |

Một key Redis dạng String có thể chứa chuỗi số nguyên và được cập nhật trực tiếp bằng các lệnh tăng/giảm. Khi sử dụng như bộ đếm, **không nên triển khai bằng GET → cộng trong Java → SET** vì hai client có thể đọc cùng một số rồi ghi đè kết quả của nhau.

~~~mermaid
flowchart TD
    A["Cần dùng Redis để đếm?"] --> B{"Mục tiêu là gì?"}
    B -->|Đếm theo thời gian| C["Thiết kế key theo cửa sổ, TTL, xử lý cache miss"]
    B -->|Cấp số thứ tự| D["Dùng INCR/INCRBY, bảo toàn key và trạng thái đã cấp"]
    C --> E["Tăng số và gắn TTL nguyên tử"]
    D --> F["Đánh giá retry, persistence, failover và khả năng cấp trùng"]
~~~

## 2. Các lệnh String dùng cho bộ đếm

### 2.1. INCR, DECR, INCRBY và DECRBY

~~~bash
redis-cli DEL lab:counter:views

redis-cli INCR lab:counter:views
# (integer) 1

redis-cli INCR lab:counter:views
# (integer) 2

redis-cli INCRBY lab:counter:views 5
# (integer) 7

redis-cli DECR lab:counter:views
# (integer) 6

redis-cli DECRBY lab:counter:views 2
# (integer) 4

redis-cli GET lab:counter:views
# "4"
~~~

Các lệnh trên thao tác trên **giá trị String biểu diễn số nguyên có dấu 64 bit**:

- **INCR** tăng 1, **DECR** giảm 1.
- **INCRBY key n** tăng thêm số nguyên n; **DECRBY key n** giảm n.
- Khóa chưa tồn tại được xử lý như giá trị ban đầu bằng **0**.
- Redis báo lỗi nếu giá trị String không phải số nguyên hợp lệ hoặc phép tính vượt giới hạn số nguyên có dấu 64 bit.
- Kết quả trả về là giá trị mới sau phép toán. Mỗi lệnh được thực hiện nguyên tử trên Redis server.

Có thể có số âm; ứng dụng cần tự xác định có chấp nhận giá trị âm hay không. Ví dụ bộ đếm tồn kho không thể chỉ dựa vào DECR để bảo đảm số lượng không âm: cần kiểm tra điều kiện và giảm trong cùng một thao tác nguyên tử (thường bằng Lua).

### 2.2. SET, SETNX, EXISTS và TTL

~~~bash
redis-cli SET lab:counter:attempts 0 EX 900
redis-cli INCR lab:counter:attempts
redis-cli TTL lab:counter:attempts
~~~

**SET ... EX 900** khởi tạo khóa với TTL 15 phút, sau đó **INCR** thường **giữ nguyên TTL hiện có**. Cần cẩn thận:

~~~bash
redis-cli SET lab:counter:attempts 0
redis-cli TTL lab:counter:attempts
# (integer) -1: khóa có tồn tại nhưng không còn TTL
~~~

Một lệnh **SET key value** thông thường thay giá trị và **xóa TTL cũ** nếu không dùng tùy chọn phù hợp như **KEEPTTL**. Vì vậy không khởi tạo lại một bộ đếm đang hoạt động bằng SET một cách tùy tiện.

Các giá trị từ **TTL key** và **PTTL key**:

| Kết quả | Ý nghĩa |
| --- | --- |
| Số không âm | Thời gian còn lại: giây hoặc mili giây |
| **-1** | Khóa đang tồn tại nhưng **không có TTL** |
| **-2** | Khóa **không tồn tại** |

Đây là trạng thái **tại thời điểm quan sát**, không chứng minh khóa đã bị xóa do TTL, eviction hay lệnh xóa chủ động.

### 2.3. INCR không đặt TTL tự động

~~~bash
redis-cli DEL lab:counter:orphan
redis-cli INCR lab:counter:orphan
redis-cli TTL lab:counter:orphan
# (integer) -1
~~~

Khóa đã được tạo nhưng không có hạn hết hạn. Nếu ứng dụng tạo hàng triệu key theo request ID mà bỏ quên bước gắn TTL, chúng có thể tích tụ theo thời gian. Khi Redis có giới hạn **maxmemory**, tập dữ liệu tích tụ có thể dẫn tới eviction hoặc lỗi OOM tùy **maxmemory-policy**.

## 3. Vì sao INCR rồi EXPIRE có thể để lại bộ đếm vĩnh viễn?

Mẫu triển khai phổ biến:

~~~text
INCR attempts:user:42
Nếu kết quả bằng 1 thì EXPIRE attempts:user:42 900
~~~

Ý định là bắt đầu cửa sổ 15 phút từ lần thử đầu. Nhưng **INCR** và **EXPIRE** là hai lệnh riêng biệt: nếu client gặp sự cố hoặc mất kết nối sau INCR nhưng trước EXPIRE, khóa có thể sống vĩnh viễn.

~~~mermaid
sequenceDiagram
    participant App as Java client
    participant Redis as Redis
    App->>Redis: INCR attempts:{42}
    Redis-->>App: 1
    Note over App: Tiến trình lỗi / kết nối bị mất
    Note over Redis: Key đã được tạo nhưng TTL = -1
    Note over Redis: Bộ đếm có thể tồn tại vô thời hạn
~~~

Đoạn sau cũng có vấn đề nếu nhiều client đồng thời và chỉ có một lần tăng trả 1:

~~~text
Client A: INCR -> 1
Client B: INCR -> 2
Client A: ngừng hoạt động trước EXPIRE
Client B: không đặt TTL vì kết quả khác 1
~~~

Khi đó cả hai request đều có thể đã được đếm, nhưng không ai gắn TTL. Đọc **EXISTS** trước rồi chạy INCR/EXPIRE không giải quyết race condition, vì có client khác có thể thay đổi khóa giữa các lệnh.

**Nguyên tắc:** Khi bộ đếm phải có TTL, hãy thiết kế **tăng và thiết lập TTL như một thao tác nguyên tử**, hoặc dùng cách tạo khóa/chính sách triển khai bảo đảm không còn khoảng hở.

## 4. Gắn TTL nguyên tử bằng Lua

Redis hỗ trợ thực thi script Lua ở phía server. Script có thể tăng bộ đếm và thiết lập TTL trong cùng một lần thực thi, để client khác không chen lệnh vào giữa.

Ví dụ: tạo TTL khi khóa chưa có thời hạn; giữ nguyên TTL nếu khóa đã có TTL.

~~~lua
-- KEYS[1] = tên khóa bộ đếm
-- ARGV[1] = TTL tính bằng mili giây, phải > 0

local ttl = tonumber(ARGV[1])
if not ttl or ttl <= 0 then
    return redis.error_reply("TTL must be positive")
end

local value = redis.call("INCR", KEYS[1])

-- PTTL = -1 nghĩa là khóa có tồn tại nhưng không có hạn hết hạn.
-- INCR đã tạo khóa nếu nó chưa tồn tại.
if redis.call("PTTL", KEYS[1]) == -1 then
    redis.call("PEXPIRE", KEYS[1], ttl)
end

return value
~~~

Script xử lý được cả trường hợp khóa mới lẫn khóa đang tồn tại nhưng trước đó bị thiếu TTL. Nó **không làm mới TTL** mỗi lần gọi khi khóa đã có thời hạn. Điều này phù hợp với chính sách **bắt đầu cửa sổ từ lần gọi đầu tiên**, nếu khóa không có bước reset ngoài ý muốn.

Ví dụ chạy script minh họa trên Redis local (giá trị Lua được truyền qua công cụ/client tương ứng):

~~~bash
redis-cli EVAL "local t=tonumber(ARGV[1]); if not t or t<=0 then return redis.error_reply('bad TTL') end; local v=redis.call('INCR',KEYS[1]); if redis.call('PTTL',KEYS[1])==-1 then redis.call('PEXPIRE',KEYS[1],t) end; return v" 1 lab:counter:lua 900000
# (integer) 1

redis-cli PTTL lab:counter:lua
# gần 900000 ms, giảm theo thời gian
~~~

Chạy lại EVAL với cùng key sẽ trả 2, 3... mà TTL tiếp tục giảm.

**Các điều kiện cần hiểu:**

1. Tính nguyên tử của script bảo vệ khỏi sự chen ngang từ client khác **trong quá trình script chạy**.
2. Redis **không tự rollback mọi thay đổi đã thực hiện nếu Lua script gặp lỗi runtime sau một số lệnh ghi**. Vì vậy phải kiểm tra tham số trước khi ghi và thiết kế script để tránh lỗi khi đã có tác dụng phụ.
3. Script không ngăn sự cố độ bền dữ liệu do failover hoặc cấu hình persistence, và timeout ở Java không chứng minh script chưa chạy.
4. Với Redis Cluster, phải khai báo các khóa sử dụng trong **KEYS** và tuân thủ ràng buộc hash slot nếu script thao tác nhiều khóa.
5. TTL cho counter và thời gian dự phòng phải phù hợp ý nghĩa nghiệp vụ, không sao chép ngẫu nhiên một giá trị cho mọi loại cửa sổ.

### 4.1. Phương án EXPIRE NX trên Redis mới

Trong **Redis 7.0 trở lên**, lệnh **EXPIRE key seconds NX** chỉ đặt TTL khi khóa **chưa có hạn hết hạn**. Đây là điều kiện hữu ích để tránh reset TTL.

~~~redis
INCR attempts:{42}
EXPIRE attempts:{42} 900 NX
~~~

Tuy nhiên, **hai lệnh gửi riêng** vẫn có khoảng hở nếu client lỗi sau INCR. Nếu muốn thực thi liền nhau mà không bị client khác chen vào, có thể dùng **MULTI/EXEC** với các lệnh phù hợp, hoặc script Lua như trên. Không giả định việc pipeline hai lệnh tự động tạo tính nguyên tử.

### 4.2. Kiểm tra tính nhất quán sau khi áp dụng

Có thể kiểm tra các tình huống sau trên staging:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Khóa chưa tồn tại | INCR tạo giá trị 1 và gắn TTL dương |
| Khóa đã có TTL 100 giây | INCR tăng giá trị nhưng không reset thành 900 giây |
| Khóa tồn tại nhưng TTL = -1 | Script sửa lại bằng cách gắn TTL |
| TTL đầu vào bằng 0 hoặc âm | Script từ chối trước khi ghi |
| Giá trị nguồn không phải số nguyên | INCR báo lỗi, script không cộng dữ liệu |
| Hai client cùng gọi script | Tăng tuần tự; không mất lượt đếm do ghi đè |

## 5. Bộ đếm theo cửa sổ cố định (fixed window)

Giả sử API giới hạn **100 yêu cầu cho mỗi người dùng trong một phút theo lịch**. Có thể đặt tên key theo phút:

~~~text
rate:{user42}:20261129T0814
rate:{user42}:20261129T0815
rate:{user42}:20261129T0816
~~~

Mỗi key đại diện một cửa sổ độc lập. Java client tính phút hiện tại theo một nguồn thời gian nhất quán, rồi tăng key của phút đó. TTL dùng để **dọn các key sau khi cửa sổ kết thúc**, còn **ranh giới cửa sổ do tên key quyết định**.

Ví dụ với phút dài 60 giây:

~~~text
08:14:00 đến 08:14:59 -> rate:{user42}:20261129T0814
08:15:00 đến 08:15:59 -> rate:{user42}:20261129T0815
~~~

Nếu chọn TTL 120 giây để giữ key một khoảng dự phòng sau cửa sổ, script ở phần 4 có thể được gọi với TTL 120000 ms. Do mỗi phút dùng một key khác, không cần chờ key cũ tự hết hạn để bắt đầu đếm lại từ 0.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: Tăng key phút 08:14
    R-->>A: 99
    B->>R: Tăng key phút 08:14
    R-->>B: 100
    A->>R: Tăng key phút 08:14
    R-->>A: 101
    Note over A: Từ chối khi count > 100
    Note over R: Sang phút 08:15 dùng key khác
~~~

### 5.1. Diễn giải giới hạn request

Với phương án **INCR trước, kiểm tra count sau**, mọi request — kể cả request vượt ngưỡng — đều làm tăng counter. Đây có thể là mong muốn nếu muốn đếm số lần **đã thử gửi yêu cầu**.

Nếu nghiệp vụ chỉ đếm số request **được chấp nhận**, cần kiểm tra ngưỡng rồi mới tăng **trong cùng một thao tác nguyên tử**. Lua là một lựa chọn:

~~~lua
-- KEYS[1]: key của cửa sổ
-- ARGV[1]: ngưỡng số request được cho phép
-- ARGV[2]: TTL dọn key, tính bằng mili giây

local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not limit or limit < 1 or not ttl or ttl <= 0 then
    return redis.error_reply("bad limit or TTL")
end

local current = tonumber(redis.call("GET", KEYS[1]) or "0")
if not current then
    return redis.error_reply("counter is not numeric")
end

if current >= limit then
    -- Nếu khóa có sẵn nhưng thiếu TTL, sửa trước khi từ chối.
    -- Nếu không, một counter cũ ở ngưỡng giới hạn có thể chặn mãi.
    if redis.call("PTTL", KEYS[1]) == -1 then
        redis.call("PEXPIRE", KEYS[1], ttl)
    end
    return {0, current}  -- từ chối, không tăng
end

local count = redis.call("INCR", KEYS[1])
if redis.call("PTTL", KEYS[1]) == -1 then
    redis.call("PEXPIRE", KEYS[1], ttl)
end

return {1, count}       -- chấp nhận, trả count mới
~~~

Do Redis xử lý script nguyên tử, hai request cùng thấy gần ngưỡng sẽ không đồng thời được chấp nhận quá giới hạn. Tuy nhiên cần xác định **request bị lỗi sau bước kiểm tra và tăng counter** có được tính là đã sử dụng suất hay không; đó là chính sách nghiệp vụ, không phải đặc tính tự động của Redis.

### 5.2. Nhược điểm của fixed window

Một người dùng có thể gửi 100 request ngay cuối phút 08:14 và thêm 100 request ngay đầu phút 08:15. Trong khoảng vài giây quanh ranh giới, tổng số có thể lên tới 200, dù mỗi phút lịch không vượt 100.

Vì vậy fixed window **không bảo đảm tối đa 100 request trong mọi khoảng 60 giây liên tiếp**. Nếu cần giới hạn trượt thực sự, xem xét sliding window log, sliding window counter hoặc token bucket. Những thuật toán đó có chi phí bộ nhớ, CPU và độ phức tạp khác nhau.

### 5.3. Đồng hồ và phân phối tải

Nếu từng pod Java tự tính key bằng đồng hồ máy, chênh lệch thời gian giữa các pod có thể làm request cùng một thời điểm rơi vào hai cửa sổ khác nhau. Cần đồng bộ thời gian và xác định múi giờ/đơn vị thống nhất (thường dùng phút dựa trên UTC), hoặc sử dụng thời gian do Redis cung cấp bằng lệnh **TIME** trong quy trình phù hợp.

Với Redis Cluster, key có dạng **rate:{user42}:20261129T0814** sử dụng hash tag theo user. Điều này hữu ích nếu các key cùng người dùng cần được thao tác trong một script; tuy nhiên **không gom toàn bộ người dùng vào một hash tag chung** gây tập trung tải trên một shard.

## 6. Bộ đếm 15 phút tính từ sự kiện đầu tiên

Bài toán khác fixed window: khóa **attempts:{user42}** cần tăng số lần thử đăng nhập trong **15 phút kể từ lần thử đầu**, và tự hết hạn sau đó.

### 6.1. Cửa sổ neo vào lần đầu

- Lần đầu lúc 08:10:05: giá trị 1, hạn hết vào khoảng 08:25:05.
- Lần hai lúc 08:12:00: giá trị 2, hạn vẫn khoảng 08:25:05.
- Lần ba lúc 08:24:00: giá trị 3, hạn vẫn khoảng 08:25:05.
- Sau 08:25:05: key có thể đã hết hạn về mặt logic; lần thử tiếp theo tạo cửa sổ mới từ 1.

Script **INCR + PEXPIRE khi chưa có TTL** ở phần 4 thực hiện chính sách này. Điểm quan trọng là **không gọi EXPIRE 900 ở mỗi request**, vì khi đó thời hạn liên tục bị kéo dài và biến thành cửa sổ hết hạn theo thời gian nhàn rỗi.

### 6.2. Hết hạn khi không hoạt động (sliding idle expiration)

Đôi khi yêu cầu đúng là “giữ bộ đếm cho đến khi người dùng **ngừng hoạt động đủ 15 phút**”. Khi đó có thể đặt lại TTL sau mỗi lần tăng.

~~~redis
INCR activity:{user42}
EXPIRE activity:{user42} 900
~~~

Đây là **sliding idle expiration**, không phải bộ giới hạn “đúng N request trong mọi 15 phút gần nhất”. Counter vẫn cộng dồn toàn bộ hoạt động kể từ lần cuối key được tạo lại, nếu liên tục có request thì giá trị có thể tăng mãi. Nếu cần thực hiện cặp lệnh nguyên tử, gom vào script hoặc transaction phù hợp.

| Chính sách | TTL được cấp lại lúc nào? | Ví dụ |
| --- | --- | --- |
| **Cửa sổ neo lần đầu** | Chỉ khi tạo key/chưa có TTL | N lần thử trong 15 phút từ lần thử đầu |
| **Sliding idle expiration** | Sau mỗi lần có hoạt động | Dọn key khi người dùng bất hoạt 15 phút |
| **Fixed calendar window** | Mỗi cửa sổ có key riêng | 100 lượt/phút theo lịch UTC |
| **Sliding window thực sự** | Theo các sự kiện trong khoảng thời gian gần nhất | Tối đa 100 lượt trong bất kỳ 60 giây liên tiếp |

Không dùng thuật ngữ “sliding window” cho mọi cơ chế reset TTL. Để thiết kế rate limit đúng, trước hết cần hỏi **cửa sổ được tính từ đâu**.

## 7. Timeout, retry và vấn đề đếm trùng

**INCR là nguyên tử**, nhưng không tự bảo đảm **mỗi request nghiệp vụ được tính đúng một lần**.

~~~text
Client gửi INCR -> Redis đã tăng từ 41 lên 42
                  -> phản hồi bị mất hoặc tới trễ
Client thấy timeout -> thử gửi lại INCR
                  -> Redis tăng từ 42 lên 43
~~~

Một **command timeout** ở client chỉ cho biết client không nhận kết quả đúng hạn. Nó không chứng minh lệnh cũ chưa được thực thi. Nếu request HTTP được thử lại bởi gateway, Java client hoặc người dùng bấm lại, bộ đếm có thể tăng nhiều lần cho cùng một hành động.

### 7.1. Khi nào số lần tăng thêm có thể chấp nhận?

- **Page view/telemetry**: trong một số hệ thống chấp nhận số liệu xấp xỉ và có thể đếm trùng khi retry.
- **Rate limit**: cần quyết định retry cùng một request có dùng thêm suất không; với anti-abuse, đếm mọi lần thử có thể là chính sách mong muốn.
- **Số lượng đơn được thanh toán**: đếm trùng là sai nghiệp vụ; nên dựa vào bản ghi giao dịch/nguồn sự thật hoặc cơ chế idempotency.
- **Cấp số thứ tự**: hai lần INCR có thể cấp hai số khác nhau cho cùng request; cần lưu ánh xạ request ID → số đã cấp nếu yêu cầu idempotent.

### 7.2. Mẫu deduplicate bằng request ID

Có thể kết hợp **counter key** và **marker của request** trong một script Lua, sao cho khi cùng request ID được gửi lại, Redis trả về kết quả trước đó:

~~~lua
-- KEYS[1]: counter, ví dụ metrics:{merchant42}:orders
-- KEYS[2]: marker, ví dụ dedup:{merchant42}:req-abc
-- ARGV[1]: thời gian giữ marker, mili giây

local dedupTTL = tonumber(ARGV[1])
if not dedupTTL or dedupTTL <= 0 then
    return redis.error_reply("bad dedup TTL")
end

local previous = redis.call("GET", KEYS[2])
if previous then
    return tonumber(previous)
end

local count = redis.call("INCR", KEYS[1])
redis.call("SET", KEYS[2], tostring(count), "PX", dedupTTL)
return count
~~~

Cả hai khóa có hash tag **{merchant42}** nên thuộc cùng hash slot trên Redis Cluster. Marker giữ nguyên kết quả trong khoảng thời gian đã chọn; gửi lại cùng request ID khi marker còn tồn tại sẽ không tăng bộ đếm nữa.

**Giới hạn cần cân nhắc:**

1. Cần một request ID **duy nhất theo hành động nghiệp vụ**; không tái sử dụng ID cho hai hành động khác nhau.
2. Marker có TTL; sau khi hết hạn, retry cũ có thể tăng lại. Thời hạn giữ marker phải đủ cho cửa sổ retry.
3. Nếu marker bị eviction, dữ liệu không được replication/persist đầy đủ hoặc xảy ra failover mất cập nhật, bảo đảm deduplicate có thể không còn.
4. Lua không có rollback tự động cho mọi lỗi runtime sau thao tác ghi. Script cần kiểm tra input và loại dữ liệu trước khi ghi; phải giám sát lỗi OOM và cấu hình Redis.
5. Cách này **không biến Redis thành hệ thống exactly-once toàn cục** khi còn database, queue hoặc dịch vụ bên ngoài tham gia giao dịch.

Với nghiệp vụ tiền tệ/đơn hàng, nên đặt idempotency ở tầng hệ thống nguồn sự thật, kèm ràng buộc duy nhất trong cơ sở dữ liệu thích hợp. Redis có thể tăng hiệu năng hoặc hỗ trợ cửa sổ deduplicate ngắn, không thay mọi cơ chế nhất quán khác.

## 8. Cấp số thứ tự bằng INCR

### 8.1. Bộ cấp số đơn giản

Một key cố định:

~~~bash
redis-cli DEL lab:sequence:ticket

redis-cli INCR lab:sequence:ticket
# (integer) 1

redis-cli INCR lab:sequence:ticket
# (integer) 2

redis-cli INCR lab:sequence:ticket
# (integer) 3
~~~

Vì lệnh INCR nguyên tử, các client cùng truy cập **cùng một Redis primary** sẽ nhận các giá trị khác nhau trong những lệnh INCR được xử lý thành công khi trạng thái key không bị đặt lại.

Điều này hỗ trợ tạo **số thứ tự tăng** trong một namespace. Không đồng nghĩa số được cấp phản ánh chính xác **thứ tự hoàn thành giao dịch**: request nhận số nhỏ hơn có thể xử lý nghiệp vụ xong muộn hơn request nhận số lớn hơn.

### 8.2. Khởi tạo từ mốc khác 0

Nếu muốn số đầu tiên là 1001, có thể **khởi tạo một lần** giá trị nền bằng 1000, sau đó dùng INCR:

~~~bash
redis-cli SET lab:sequence:legacy 1000 NX
# "OK" nếu key chưa tồn tại; nil nếu key đã có

redis-cli INCR lab:sequence:legacy
# 1001 nếu khởi tạo vừa thành công và không có client khác cùng tăng
~~~

**SET ... NX** giúp tránh vô tình ghi đè một sequence đã tồn tại. Không nên dùng SET không điều kiện để “sửa” key sequence đang hoạt động vì có thể làm cấp lại số. Trong hệ thống có nhiều writer, kết quả cụ thể của mỗi lần INCR phụ thuộc lệnh nào Redis xử lý trước.

### 8.3. Sequence không nên có TTL

~~~bash
redis-cli INCR orders:sequence
redis-cli TTL orders:sequence
# -1 khi key tồn tại không có TTL
~~~

Nếu đặt **EXPIRE orders:sequence 3600**, sau một giờ Redis có thể xóa key. Lệnh INCR tiếp theo bắt đầu lại từ 1, dẫn tới **trùng ID** với dữ liệu cũ.

Các cơ chế khác cũng có thể làm key bị mất:

- **Eviction** khi dùng chính sách allkeys-lru/allkeys-lfu hoặc các chính sách có thể chọn key sequence.
- **DEL, UNLINK, FLUSHDB**, migration hoặc script ghi đè không đúng.
- **Restart/failover với trạng thái chưa bền vững**, khiến bộ đếm quay về giá trị cũ.
- Đọc/ghi nhầm database, namespace hoặc Redis Cluster node.

Do đó, sequence quan trọng cần **không TTL**, có chính sách bộ nhớ phù hợp và kế hoạch khôi phục dữ liệu. Nếu yêu cầu duy nhất toàn cục là điều kiện bắt buộc ngay cả qua failover, cần đánh giá một nguồn cấp ID có bảo đảm bền vững mạnh hơn, chẳng hạn database sequence hoặc dịch vụ cấp ID được thiết kế riêng.

### 8.4. Sequence tăng, không nhất thiết liên tục

Ví dụ:

~~~text
Worker A: INCR -> 1001, sau đó giao dịch thất bại
Worker B: INCR -> 1002, giao dịch thành công
Worker C: INCR -> 1003, nhưng client mất phản hồi
~~~

Kết quả có thể có khoảng trống 1001 hoặc 1003 trong tập dữ liệu nghiệp vụ. Redis không tự rollback số đã cấp khi công việc phía ứng dụng thất bại.

Nếu hệ thống yêu cầu **không có số bị bỏ trống** (ví dụ quy tắc đặc thù về đánh số chứng từ), chỉ một sequence đơn giản bằng INCR **không giải quyết trọn vẹn yêu cầu**. Cần quy trình ghi nhận/đóng sổ theo giao dịch, quản lý số bỏ, chính sách sửa và cơ chế kiểm toán tương ứng.

### 8.5. Giới hạn số nguyên

INCR làm việc với số nguyên có dấu 64 bit. Khi giá trị vượt **9.223.372.036.854.775.807**, phép tăng sẽ báo lỗi overflow. Không nên tự động xử lý bằng cách đặt lại bộ đếm về 0 nếu số cũ còn có thể tồn tại trong hệ thống.

Dữ liệu trả về từ Redis là số nguyên; trong Java nên dùng **Long** thay vì ép sang **int** khi số thứ tự có thể tăng dài hạn. Nếu biểu diễn qua JavaScript, cần cân nhắc giới hạn số nguyên an toàn của kiểu Number ở frontend.

## 9. Cấp phát theo khối với INCRBY (hi/lo)

Nếu rất nhiều worker đều yêu cầu một số mới cho từng sự kiện, có thể giảm số lần gọi Redis bằng cách **cấp trước một dải số**. Redis dùng INCRBY để đặt trước N số liên tiếp trong một lệnh nguyên tử.

Ví dụ block size = 100:

~~~bash
redis-cli DEL lab:sequence:blocks

redis-cli INCRBY lab:sequence:blocks 100
# (integer) 100: worker A sở hữu dải 1..100

redis-cli INCRBY lab:sequence:blocks 100
# (integer) 200: worker B sở hữu dải 101..200

redis-cli INCRBY lab:sequence:blocks 100
# (integer) 300: worker C sở hữu dải 201..300
~~~

Nếu INCRBY N trả về **hi**, worker có quyền dùng dải:

\[
[hi - N + 1,\;hi]
\]

Worker giữ biến đếm cục bộ và cấp lần lượt trong dải đã nhận. Chỉ khi sử dụng hết dải mới yêu cầu khối tiếp theo.

~~~mermaid
flowchart LR
    R["Redis: INCRBY sequence 100"] --> A["Worker A: 1–100"]
    R --> B["Worker B: 101–200"]
    R --> C["Worker C: 201–300"]
~~~

**Ưu điểm:** giảm round trip tới Redis và giảm áp lực lên một key nóng.

**Đổi lại:**

- Worker bị dừng khi chưa dùng hết dải thì các số còn lại **bị bỏ trống**.
- Thứ tự số của các sự kiện giữa các worker không nhất thiết phản ánh thứ tự thời gian hoàn thành.
- Retry cấp dải sau timeout có thể “đốt” thêm một block.
- Nếu key sequence bị reset do mất dữ liệu, toàn bộ chính sách tránh trùng số vẫn có rủi ro.
- Worker cần tự đồng bộ biến cục bộ nếu nhiều thread cùng cấp số trong một block.

Ví dụ hi/lo **phù hợp khi cần phân bổ số không trùng và chấp nhận lỗ hổng**, không phù hợp nếu cần chứng từ tuần tự tuyệt đối không thiếu số.

## 10. Redis Cluster, replication và tính duy nhất của số

### 10.1. Redis Cluster phân phối key như thế nào?

Một key sequence được Redis Cluster ánh xạ tới một **hash slot** và được xử lý bởi primary đang sở hữu slot đó. Lệnh INCR là một lệnh một khóa nên không gặp vấn đề CROSSSLOT, nhưng toàn bộ lưu lượng tăng cùng một key sẽ dồn về primary của slot đó.

Để giảm hot key, có thể chia sequence theo miền:

~~~text
sequence:{tenant42}:ticket
sequence:{tenant43}:ticket
sequence:{tenant44}:ticket
~~~

Mỗi tenant có sequence riêng. **Không thể coi các dãy riêng này là một chuỗi ID tăng liên tục toàn cục** nếu không gắn thêm tenant ID hoặc quy tắc định danh độc lập.

Đối với script deduplicate thao tác nhiều key, các key phải cùng hash slot. Ví dụ:

~~~text
sequence:{tenant42}:ticket
dedup:{tenant42}:request-abc
~~~

Cả hai dùng hash tag **{tenant42}**. Tuy nhiên, dồn một tenant có tải cực lớn vào một slot vẫn có thể tạo điểm nghẽn; cần tính toán phân vùng theo thực tế.

### 10.2. Replication không tự bảo đảm ID không trùng qua failover

Redis replication thường **bất đồng bộ**. Một primary có thể trả kết quả INCR cho client trước khi cập nhật đó được ghi nhận bền vững ở tất cả replica. Nếu primary lỗi và một replica chưa có thay đổi được thăng lên, sequence có thể quay lại giá trị nhỏ hơn đã từng cấp.

Ví dụ minh họa:

~~~text
Primary: sequence = 500
Client A: INCR -> 501; A đã ghi số 501 sang hệ thống khác
Replica: vẫn đang có sequence = 500
Primary hỏng trước khi replica nhận cập nhật
Replica trở thành primary
Client B: INCR -> 501 lần nữa
~~~

Vì vậy **INCR nguyên tử trên primary hiện tại không phải bằng chứng về unique ID xuyên mọi tình huống failover**.

Redis có cơ chế **WAIT** để client yêu cầu một số replica xác nhận đã nhận cập nhật, và **WAITAOF** ở các phiên bản hỗ trợ để yêu cầu điều kiện liên quan AOF. Những cơ chế này có thể cải thiện bảo đảm cụ thể, nhưng **không tự biến Redis thành một kho lưu trữ giao dịch nhất quán mạnh và không loại bỏ mọi trường hợp mất dữ liệu khi failover**. Phải kiểm chứng theo cấu hình, phiên bản và yêu cầu hệ thống.

### 10.3. Persistence và chính sách eviction

Nếu Redis dùng **noeviction**, khi đạt maxmemory các lệnh cần thêm bộ nhớ có thể trả lỗi OOM, nhưng key sequence không bị chọn để eviction. Ngược lại, khi dùng **allkeys-lru** trong cùng instance với cache, sequence cũng có thể bị loại bỏ.

RDB và AOF cải thiện khả năng khôi phục sau restart, nhưng mức độ mất dữ liệu cho phép phụ thuộc chu kỳ snapshot, fsync, replication và diễn biến failover. Đừng đặt một số cấp phát có yêu cầu bền vững nghiêm ngặt trong instance cache mà không đánh giá toàn bộ kiến trúc phục hồi.

## 11. Ví dụ Java với Spring Data Redis

Phần này dùng **Spring Boot + Spring Data Redis** theo mô hình Redis là thành phần cache hoặc bộ đếm. Tên thuộc tính timeout và pool phụ thuộc phiên bản framework; các ví dụ Java tập trung vào thao tác với StringRedisTemplate.

### 11.1. Bộ đếm và TTL nguyên tử qua RedisScript

~~~java
import java.util.Collections;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class TimedCounterService {

    private static final String LUA = """
        local ttl = tonumber(ARGV[1])
        if not ttl or ttl <= 0 then
            return redis.error_reply('bad TTL')
        end
        local value = redis.call('INCR', KEYS[1])
        if redis.call('PTTL', KEYS[1]) == -1 then
            redis.call('PEXPIRE', KEYS[1], ttl)
        end
        return value
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> script;

    public TimedCounterService(StringRedisTemplate redis) {
        this.redis = redis;
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(LUA);
        this.script.setResultType(Long.class);
    }

    public long incrementWithTtl(String key, long ttlMillis) {
        if (ttlMillis <= 0) {
            throw new IllegalArgumentException("ttlMillis must be positive");
        }

        Long result = redis.execute(
            script,
            Collections.singletonList(key),
            Long.toString(ttlMillis)
        );

        if (result == null) {
            throw new IllegalStateException("Redis script returned no result");
        }
        return result;
    }
}
~~~

Đây là ví dụ dùng **Java 17+** vì sử dụng text block. Spring Data Redis thực thi script qua cơ chế RedisScript và truyền tham số đã serialize. Trong ứng dụng production, cần cấu hình kết nối, xác thực, timeout, quan sát lỗi và retry hợp lý. Khi Redis trả lỗi hoặc Java timeout, không tự động kết luận lệnh chưa tăng.

Để đếm yêu cầu theo phút:

~~~java
String key = "rate:{" + userId + "}:" + minuteUtc;
long count = timedCounterService.incrementWithTtl(key, 120_000L);
boolean allowed = count <= 100L;
~~~

**minuteUtc** nên được tạo từ một thời điểm chuẩn hóa (ví dụ định dạng UTC theo phút). Đây là bộ đếm **số lần thử**, bởi ngay cả request số 101 cũng đã tăng giá trị. Nếu muốn chỉ đếm request được chấp nhận, dùng biến thể script kiểm tra ngưỡng trước khi INCR như phần 5.1.

### 11.2. Cấp số thứ tự và cấp dải

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

public final class SequenceService {
    private final StringRedisTemplate redis;

    public SequenceService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long nextTicketNumber(String tenantId) {
        String key = "sequence:{" + tenantId + "}:ticket";
        Long value = redis.opsForValue().increment(key);
        if (value == null) {
            throw new IllegalStateException("No sequence value returned");
        }
        return value;
    }

    public Range reserveRange(String tenantId, long size) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be > 0");
        }

        String key = "sequence:{" + tenantId + "}:ticket";
        Long high = redis.opsForValue().increment(key, size);
        if (high == null) {
            throw new IllegalStateException("No range returned");
        }

        return new Range(high - size + 1, high);
    }

    public record Range(long firstInclusive, long lastInclusive) {}
}
~~~

Mỗi lời gọi **increment(key)** hoặc **increment(key, size)** là một thao tác Redis riêng; các client đồng thời nhận các kết quả khác nhau trong điều kiện key không bị reset và lệnh thành công.

Mã này minh họa logic cấp số, **không bảo đảm số duy nhất tuyệt đối sau mọi failover** và không bảo đảm exactly-once nếu caller retry sau timeout. Khi dùng dải lớn, cần quản lý số đã dùng ở phía worker và xử lý restart mất số chưa sử dụng.

## 12. Chẩn đoán bộ đếm sai, mất TTL hoặc cấp trùng

Một số lệnh phù hợp để kiểm tra trên môi trường được phép:

~~~bash
# Xem trạng thái và thời hạn khóa.
redis-cli GET rate:{user42}:20261129T0814
redis-cli TTL rate:{user42}:20261129T0814
redis-cli PTTL rate:{user42}:20261129T0814
redis-cli TYPE sequence:{tenant42}:ticket

# Kiểm tra áp lực bộ nhớ và thống kê eviction/expiration.
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO keyspace

# Phân tích hiệu năng khi cần.
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
~~~

Để đọc các lệnh quản trị, Redis ACL cần có quyền phù hợp. Trong môi trường có TLS hoặc authentication, cấu hình redis-cli tương ứng và không để mật khẩu xuất hiện trong lịch sử shell.

| Hiện tượng | Nguyên nhân có thể | Cách xác minh và xử lý |
| --- | --- | --- |
| Counter theo user tăng không dừng, TTL = -1 | INCR tạo khóa nhưng bước EXPIRE bị bỏ qua | Kiểm tra logic INCR/EXPIRE, dùng script/transaction nguyên tử |
| TTL về lại 900 giây sau mọi request | EXPIRE được gọi trên mỗi lượt | Xác định cửa sổ neo lần đầu hay sliding idle expiration |
| Vượt giới hạn rate limit ở biên phút | Fixed window cho phép hai cửa sổ sát nhau | Chuyển sang sliding window/token bucket nếu nghiệp vụ cần |
| Counter bị tăng hai lần | Client retry sau timeout, gateway gửi lại | Gắn request ID và chính sách deduplicate hoặc chấp nhận đếm lượt thử |
| Một số thứ tự xuất hiện hai lần | Key bị reset, eviction, hoặc failover mất INCR | Kiểm tra TTL, eviction, persistence, replication và nguồn cấp ID |
| Có khoảng trống trong số thứ tự | Worker lỗi sau khi nhận số, block hi/lo chưa dùng hết | Quyết định có chấp nhận gaps; bổ sung quản lý nghiệp vụ nếu cần |
| Redis báo **ERR value is not an integer** | Key String chứa dữ liệu khác số nguyên hợp lệ | Kiểm tra namespace, kiểu và dữ liệu ghi vào key |
| Redis báo **increment or decrement would overflow** | Vượt phạm vi số nguyên 64 bit | Thiết kế lại không gian định danh, không reset key mù |
| Key không TTL biến mất khi có tải | Eviction hoặc xóa chủ động | Xem maxmemory-policy, evicted_keys, log và các thao tác DEL/UNLINK |
| Client thấy timeout nhưng counter vẫn tăng | Redis thực thi lệnh nhưng phản hồi chậm/mất | Phân biệt kết quả chưa rõ với thất bại; xử lý retry |
| Latency tăng ở sequence key nóng | Nhiều client dồn vào một key/shard | Xem khả năng INCRBY theo khối hoặc chia namespace |
| Trùng số khi nhiều hệ thống dùng một tên key | Khởi tạo/đặt lại hoặc chia Redis instance không phối hợp | Quy định chủ sở hữu sequence và phạm vi bảo đảm uniqueness |

### 12.1. Metric cần theo dõi

Ở phía ứng dụng, quan sát tỷ lệ thành công/thất bại của lệnh INCR, command timeout, số lần retry, tỷ lệ request vượt limit, số lần sửa TTL = -1 và độ trễ p95/p99. Với sequence, ghi nhận số cuối đã cấp theo namespace, số block đã đặt trước và sự kiện đổi primary.

Ở Redis, theo dõi **evicted_keys**, **expired_keys**, **used_memory**, **maxmemory**, áp lực CPU, SLOWLOG và latency. Các bộ đếm INFO là **tích lũy**, nên đo mức tăng theo thời gian để hiểu giai đoạn xảy ra lỗi.

Nếu cần theo dõi việc cấp ID có thể đối soát với database, ứng dụng cần ghi **request ID và mã nghiệp vụ** ở hệ thống đáng tin cậy. Tránh log token phiên, dữ liệu nhạy cảm hoặc toàn bộ payload của người dùng.

## 13. Bài thực hành trên Redis local hoặc staging

Các bài dưới đây chỉ dùng môi trường test và prefix **lab:**. Không chỉnh maxmemory, xóa key production hoặc gây áp lực RAM của hệ thống đang dùng chung.

### Bước 1 — Kiểm tra INCR giữ TTL

~~~bash
redis-cli SET lab:counter:ttl 0 EX 60
redis-cli INCR lab:counter:ttl
redis-cli INCRBY lab:counter:ttl 5
redis-cli GET lab:counter:ttl
redis-cli PTTL lab:counter:ttl
~~~

Dự đoán: giá trị cuối là **6**, PTTL vẫn dương và nhỏ hơn 60000 ms. Giải thích tại sao INCR không làm mới TTL.

### Bước 2 — Tìm lỗi thiếu TTL

~~~bash
redis-cli DEL lab:counter:missing-ttl
redis-cli INCR lab:counter:missing-ttl
redis-cli TTL lab:counter:missing-ttl
~~~

Kết quả thường là **-1**. Chạy script ở phần 4 với TTL 30000 ms để gắn TTL cho khóa vẫn đang tồn tại; kiểm tra PTTL sau hai lần gọi script, quan sát TTL không bị reset về 30000.

### Bước 3 — Đo cửa sổ theo phút

Tạo hai key khác nhau:

~~~bash
redis-cli INCR lab:rate:{42}:20261129T0814
redis-cli INCR lab:rate:{42}:20261129T0814
redis-cli INCR lab:rate:{42}:20261129T0815
~~~

Giải thích tại sao counter của hai phút không cần reset trực tiếp. Thực hành đặt TTL bằng script và xác minh giá trị của key phút trước vẫn tách biệt. Phân tích trường hợp 100 request cuối phút và 100 request đầu phút.

### Bước 4 — Cấp số thứ tự và dải

~~~bash
redis-cli DEL lab:sequence:exercise
redis-cli INCR lab:sequence:exercise
redis-cli INCRBY lab:sequence:exercise 10
redis-cli INCRBY lab:sequence:exercise 10
redis-cli TTL lab:sequence:exercise
~~~

Kết quả theo thứ tự: **1**, **11**, **21**. Hai dải dành cho các lời gọi INCRBY lần lượt là **2..11** và **12..21**. Nếu một worker chỉ dùng một phần dải, vì sao vẫn không được cấp dải đó cho worker khác?

### Bước 5 — Thiết kế bộ cấp số cho 20 pod Java

Giả sử 20 pod cùng cấp số ticket, mỗi pod có thể dừng hoặc restart bất ngờ. Phân tích:

1. Key sequence có nên đặt TTL không?
2. Có nên dùng Redis instance cache với allkeys-lru để lưu sequence này không?
3. INCRBY theo block size = 100 giảm số lần truy cập Redis như thế nào?
4. Những số chưa dùng khi pod chết được xử lý ra sao?
5. Nếu một pod timeout sau INCRBY, điều gì còn chưa chắc chắn?
6. Nếu số phải duy nhất cả qua failover và được ghi vào database, cần ràng buộc hoặc nguồn cấp số đáng tin cậy nào?

### Câu hỏi tự đánh giá

1. Vì sao **GET → tăng trong Java → SET** không an toàn khi nhiều client cùng cập nhật?
2. Vì sao **INCR** là nguyên tử nhưng **INCR rồi EXPIRE** chưa nguyên tử khi gửi riêng?
3. Lua script ở phần 4 xử lý trường hợp TTL = -1 như thế nào?
4. Phân biệt fixed window, cửa sổ neo từ lần thử đầu và sliding idle expiration.
5. Vì sao key theo phút có TTL 120 giây vẫn có thể phù hợp với giới hạn 60 giây theo phút lịch?
6. Vì sao fixed window không bảo đảm 100 request trong mọi khoảng 60 giây liên tiếp?
7. Lỗi command timeout sau INCR có chứng minh giá trị chưa tăng không?
8. Tại sao số thứ tự cần tránh TTL, eviction và đặt lại bằng SET không điều kiện?
9. Vì sao INCRBY cấp dải có thể tạo khoảng trống số?
10. Khi nào Redis INCR không đủ để bảo đảm ID duy nhất xuyên failover?
11. Một script dùng hai key khác hash slot trong Redis Cluster sẽ gặp hạn chế gì?
12. Tại sao chính sách noeviction vẫn có thể dẫn tới lỗi ghi khi Redis đầy bộ nhớ?

**Điểm cần nhớ:** bộ đếm có thời hạn cần định nghĩa chính xác **cửa sổ thời gian**, **cách đặt TTL nguyên tử** và **ngữ nghĩa retry**. Bộ cấp số thứ tự cần giữ **trạng thái lâu dài**, xử lý **concurrency và phạm vi duy nhất**, đồng thời thừa nhận rằng nguyên tử của INCR trên một Redis primary không tự giải quyết mọi rủi ro độ bền hay trùng số sau failover. Đó là cơ sở để xây dựng rate limiter, bộ đếm nghiệp vụ và hệ thống cấp ID đáng tin cậy trong các ứng dụng Redis và Java.
