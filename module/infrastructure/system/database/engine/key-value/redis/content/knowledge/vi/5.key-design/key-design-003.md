# TYPE, EXISTS và kiểm tra vòng đời dữ liệu

## 1. Vì sao thiết kế khóa phải quan tâm đến cả kiểu và vòng đời?

Redis là hệ thống dữ liệu khóa–giá trị. Một khóa có thể trỏ đến **String, Hash, List, Set, Sorted Set hoặc Stream**. Redis cũng quản lý thông tin hết hạn (TTL) và có thể xóa khóa khi ứng dụng yêu cầu, khi khóa hết hạn hoặc khi chính sách bộ nhớ buộc phải loại bỏ dữ liệu.

Khi phát triển ứng dụng Java dùng Redis để làm cache, bộ đếm, giỏ hàng, phiên đăng nhập, hàng đợi hoặc lưu trạng thái nghiệp vụ, câu hỏi không dừng ở “khóa tên gì?”:

- Khóa hiện có **tồn tại** hay đã biến mất?
- Khóa đang chứa **kiểu dữ liệu** nào, và lệnh sắp gọi có phù hợp với kiểu đó không?
- Khóa có **thời gian sống** hay có thể tồn tại vô hạn?
- Khi một khóa biến mất, đó là do **chưa từng được tạo, bị xóa, hết hạn hay bị eviction**?
- Một bước kiểm tra `TYPE`/`EXISTS` có đủ để bảo đảm điều kiện vẫn đúng khi ứng dụng ghi tiếp không?

Trong phần *Thiết kế khóa*, hai lệnh trọng tâm là:

| Lệnh | Trả lời câu hỏi | Giá trị thường thấy |
|---|---|---|
| `TYPE key` | Khóa này đang chứa kiểu dữ liệu Redis nào? | `string`, `hash`, `list`, `set`, `zset`, `stream` hoặc `none` |
| `EXISTS key [key ...]` | Có bao nhiêu khóa được chỉ định đang tồn tại? | Số nguyên không âm |

Để kiểm tra **vòng đời**, cần kết hợp thêm `TTL`, `PTTL`, `EXPIRE`, `PERSIST`, `DEL`, `UNLINK` và các công cụ quan sát phù hợp. `TYPE` và `EXISTS` không cho biết toàn bộ lịch sử của một khóa.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Chạy `TYPE` và `EXISTS`, đọc đúng kết quả với khóa có/không có dữ liệu.
2. Phân biệt khóa chưa tồn tại, khóa không có TTL và khóa sắp hết hạn.
3. Kiểm tra vòng đời một khóa từ lúc tạo, cập nhật, gán TTL, hết hạn tới khi bị xóa.
4. Xử lý lỗi `WRONGTYPE` và nhận biết kiểm tra rồi ghi là hai thao tác khác nhau.
5. Chẩn đoán khóa “biến mất” trong cache, session hoặc hàng đợi mà không dùng các lệnh quét nguy hiểm trên production.

## 2. Khóa, giá trị và metadata: ba khái niệm cần tách

Một khóa Redis có thể được hình dung như sau:

~~~text
Tên khóa            Kiểu Redis       Giá trị              Hết hạn
---------------     -------------    -----------------    --------------------
user:42:profile      hash             {name, email, ...}   Không có TTL
cache:product:42     string           JSON sản phẩm        Sau 300 giây
cart:42:items        hash             {sku -> quantity}    Sau 1800 giây
ranking:weekly       zset             member + score       Theo lịch dọn dữ liệu
events:orders        stream           các entry theo ID    Theo retention/trim
~~~

**Tên khóa** là chuỗi byte dùng để xác định một đối tượng trong logical database đang chọn. **Kiểu** mô tả cấu trúc dữ liệu mà Redis dùng cho giá trị; **TTL** là trạng thái hết hạn được quản lý gắn với khóa, không phải một field mặc định bên trong Hash hay một thuộc tính của JSON.

Vì vậy:

- `TYPE cache:product:42` trả `string`, dù String đó chứa JSON.
- `TYPE user:42:profile` trả `hash`, dù Hash có trường `name`, `email`.
- Một khóa tồn tại mà **không có TTL** vẫn có thể bị `DEL`, `UNLINK`, `FLUSHDB` hoặc eviction tùy chính sách.
- Hai khóa có cùng tên trong **hai logical database** khác nhau trên Redis standalone là hai đối tượng khác nhau. Redis Cluster chỉ hỗ trợ DB `0`.

Trong ứng dụng, tên khóa nên phản ánh **miền dữ liệu, định danh và mục đích sử dụng**. Ví dụ `cache:product:42` diễn đạt khác với `orders:42`, dù cả hai đều có thể là String.

## 3. TYPE: xác định kiểu dữ liệu của một khóa

Cú pháp:

~~~redis
TYPE key
~~~

Ví dụ lab:

~~~redis
SET lab:key:message "hello"
HSET lab:key:profile name "An" level "3"
SADD lab:key:tags redis java
ZADD lab:key:ranking 10 player:1
RPUSH lab:key:queue task-1
XADD lab:key:events * event "created"
~~~

Kiểm tra:

~~~redis
TYPE lab:key:message
# string

TYPE lab:key:profile
# hash

TYPE lab:key:tags
# set

TYPE lab:key:ranking
# zset

TYPE lab:key:queue
# list

TYPE lab:key:events
# stream

TYPE lab:key:missing
# none
~~~

Kết quả `none` nghĩa là **Redis không thấy khóa đang tồn tại** tại thời điểm lệnh được xử lý. Redis không phân biệt trong kết quả này giữa khóa chưa từng được tạo, vừa bị xóa, đã hết hạn hay đã bị loại bỏ do thiếu bộ nhớ.

`TYPE` là lệnh tra cứu kiểu của một khóa, có độ phức tạp thông thường **O(1)**. Tuy nhiên, gọi `TYPE` trước mỗi lần đọc/ghi có thể tăng số lượt trao đổi mạng không cần thiết. Với các khóa do một dịch vụ quản lý và có schema đã xác định, ứng dụng nên biết trước kiểu dự kiến; chỉ dùng `TYPE` khi cần chẩn đoán, khám phá dữ liệu hoặc kiểm tra đầu vào có thể không đáng tin cậy.

### TYPE không cho biết schema nghiệp vụ

`TYPE user:42:profile` trả `hash` nhưng không khẳng định Hash có đủ các field `name`, `email` hay đúng kiểu dữ liệu nghiệp vụ. Tương tự, `TYPE cache:product:42` trả `string` nhưng không xác minh được chuỗi có phải JSON hợp lệ.

Redis cũng có thể được mở rộng bằng module tạo các kiểu dữ liệu riêng; tên kiểu trả về cho dữ liệu module không nhất thiết thuộc sáu kiểu chuẩn trên. Khi thiết kế và chẩn đoán, hãy đối chiếu với các module thực sự được cài trên instance.

## 4. EXISTS: kiểm tra một hoặc nhiều khóa

Cú pháp:

~~~redis
EXISTS key [key ...]
~~~

Với **một khóa**, kết quả là:

- `1` nếu khóa tồn tại tại thời điểm kiểm tra.
- `0` nếu khóa không tồn tại hoặc đã hết hạn và không còn được nhìn thấy như khóa hợp lệ.

Ví dụ:

~~~redis
SET lab:exists:one "present"
EXISTS lab:exists:one
# (integer) 1

EXISTS lab:exists:missing
# (integer) 0
~~~

Với **nhiều đối số**, `EXISTS` trả **số khóa được đếm là tồn tại**, không phải một boolean chung:

~~~redis
EXISTS lab:exists:one lab:exists:missing
# (integer) 1
~~~

Một điểm dễ bỏ qua: **tên khóa lặp lại được đếm nhiều lần**.

~~~redis
EXISTS lab:exists:one lab:exists:one
# (integer) 2
~~~

Do đó không nên mặc định “kết quả của EXISTS nhiều khóa bằng số khóa phân biệt đang tồn tại” nếu danh sách đầu vào có thể trùng lặp. Khi cần số khóa phân biệt, hãy chuẩn hóa danh sách trước hoặc tổ chức phép đếm theo mục tiêu ứng dụng.

Về độ phức tạp, `EXISTS` trên N đối số là **O(N)**. Nó phù hợp để kiểm tra một số khóa cụ thể nhưng không phải công cụ để liệt kê mọi khóa trong database.

### EXISTS khác GET như thế nào?

~~~redis
SET lab:exists:empty ""
EXISTS lab:exists:empty
# (integer) 1

GET lab:exists:empty
# Chuỗi rỗng, không phải khóa thiếu

GET lab:exists:missing
# (nil)
~~~

Khóa có giá trị chuỗi rỗng vẫn **tồn tại**. Ở tầng Java, cần phân biệt “không tìm thấy khóa” với “tìm thấy String rỗng”; không được viết logic coi mọi giá trị falsy/rỗng là không tồn tại.

Lệnh `GET` chỉ dùng được với kiểu String; nếu khóa đang là Hash hoặc List, `GET` có thể trả lỗi `WRONGTYPE`. `EXISTS` và `TYPE` không cần biết cấu trúc bên trong giá trị.

## 5. TTL và PTTL: khóa còn sống bao lâu?

`TYPE`/`EXISTS` trả trạng thái **hiện tại**. Muốn biết khóa có tự hết hạn không, dùng:

~~~redis
TTL key
PTTL key
~~~

`TTL` trả thời gian còn lại tính bằng **giây**; `PTTL` trả thời gian còn lại tính bằng **mili giây**. Giá trị giảm theo thời gian, nên không kỳ vọng một phép đọc lặp lại luôn trả đúng cùng con số.

| Giá trị trả về | Diễn giải |
|---|---|
| Số không âm | Khóa tồn tại và đang có thời gian hết hạn; đơn vị là giây với `TTL`, mili giây với `PTTL` |
| `-1` | Khóa tồn tại nhưng **không có thời gian hết hạn** |
| `-2` | Khóa **không tồn tại** |

Ví dụ:

~~~redis
SET lab:ttl:temp "cached" EX 120
TYPE lab:ttl:temp
# string
EXISTS lab:ttl:temp
# (integer) 1
TTL lab:ttl:temp
# Một số giây còn lại, thường gần 120 lúc vừa tạo
PTTL lab:ttl:temp
# Một số mili giây còn lại

SET lab:ttl:forever "persistent-until-deleted"
TTL lab:ttl:forever
# (integer) -1

TTL lab:ttl:missing
# (integer) -2
~~~

Không dùng giá trị `-1` để kết luận Redis bị lỗi TTL. `-1` chỉ cho biết khóa đang không có expiry. Nhưng nếu khóa đó **theo thiết kế phải có TTL** (ví dụ session, token đăng nhập, cache tạm), đây là tín hiệu đáng kiểm tra vì khóa có thể tồn tại lâu hơn dự kiến.

### TTL không phải đồng hồ chính xác cho mọi tác vụ

Một khóa hết hạn về mặt thời gian sẽ không được xem là khóa hợp lệ khi truy cập. Redis có thể xóa các khóa hết hạn thông qua cơ chế **thụ động** (khi truy cập) và **chủ động** (quét theo lịch). Sự kiện xóa/notification có thể đến muộn so với mốc TTL đã hết; không nên dùng thời điểm nhận sự kiện expired làm lịch hẹn chính xác đến mili giây.

Nếu cần độ chính xác cao cho logic nghiệp vụ, hãy lưu/kiểm tra deadline thích hợp và dùng một cơ chế scheduling được thiết kế cho yêu cầu đó, thay vì giả định Redis phát sự kiện đúng vào khoảnh khắc TTL chạm `0`.

## 6. Vòng đời một khóa: từ tạo đến biến mất

Một vòng đời cơ bản:

~~~mermaid
flowchart LR
    A["Chưa tồn tại"] -->|"SET / HSET / SADD ..."| B["Đang tồn tại"]
    B -->|"EXPIRE / SET EX / PEXPIRE"| C["Có thời hạn"]
    C -->|"PERSIST"| B
    C -->|"Gia hạn TTL"| C
    C -->|"Hết hạn"| D["Không tồn tại"]
    B -->|"DEL / UNLINK"| D
    C -->|"DEL / UNLINK"| D
    B -->|"Eviction nếu chính sách cho phép"| D
    C -->|"Eviction nếu chính sách cho phép"| D
    D -->|"Ghi khóa mới"| B
~~~

Sơ đồ mô tả các trạng thái người dùng Redis quan sát được; không thể dựa vào `TYPE none` hay `EXISTS 0` để biết **nhánh nào** đã làm khóa biến mất.

### Mô phỏng từng giai đoạn

~~~redis
EXISTS lab:lifecycle
# (integer) 0

SET lab:lifecycle "draft"
TYPE lab:lifecycle
# string
TTL lab:lifecycle
# (integer) -1

EXPIRE lab:lifecycle 60
# (integer) 1 nếu đặt thời hạn thành công

TTL lab:lifecycle
# Một số giây còn lại

PERSIST lab:lifecycle
# (integer) 1 nếu đã xóa thời hạn hiện có

TTL lab:lifecycle
# (integer) -1

DEL lab:lifecycle
# (integer) 1 nếu khóa tồn tại và được xóa

TYPE lab:lifecycle
# none

TTL lab:lifecycle
# (integer) -2
~~~

Vòng đời thực tế còn chịu ảnh hưởng của các hoạt động cập nhật, overwrite, rename, restore, restart/failover và chính sách eviction; cần hiểu rõ những yếu tố này trước khi thiết kế TTL.

## 7. Gán, gia hạn và xóa TTL đúng cách

Các lệnh quản lý thời hạn phổ biến:

| Lệnh | Ý nghĩa | Ví dụ |
|---|---|---|
| `EXPIRE key seconds` | Đặt thời gian sống tương đối theo giây | `EXPIRE cache:item 60` |
| `PEXPIRE key milliseconds` | Đặt thời gian sống tương đối theo mili giây | `PEXPIRE cache:item 1500` |
| `EXPIREAT key unix-time-seconds` | Đặt thời điểm hết hạn tuyệt đối theo Unix time (giây) | `EXPIREAT cache:item 1893456000` |
| `PEXPIREAT key unix-time-milliseconds` | Đặt thời điểm hết hạn tuyệt đối theo Unix time (mili giây) | `PEXPIREAT cache:item 1893456000000` |
| `PERSIST key` | Xóa thông tin hết hạn, giữ giá trị | `PERSIST cache:item` |
| `TTL key` / `PTTL key` | Đọc thời gian còn lại | `TTL cache:item` |

`EXPIRE` thường trả `1` nếu thao tác đặt TTL được áp dụng, `0` nếu không áp dụng (chẳng hạn khóa không tồn tại hoặc không thỏa điều kiện tùy chọn). Đặt thời hạn không dương, hoặc deadline tuyệt đối đã qua, có thể khiến Redis xóa khóa ngay. Hãy xác minh công thức deadline nếu nhận từ ứng dụng.

### Đặt giá trị và thời hạn trong một lệnh

Khi khởi tạo một cache/session mới, tránh viết:

~~~redis
SET cache:product:42 "..."
EXPIRE cache:product:42 300
~~~

Nếu ứng dụng chết giữa hai lệnh, khóa có thể tồn tại mà **không có TTL**. Ưu tiên:

~~~redis
SET cache:product:42 "{\"price\":15000}" EX 300
~~~

Redis thực hiện cập nhật giá trị và gán TTL trong **cùng một lệnh nguyên tử**. Với trường hợp chỉ được phép tạo khóa mới:

~~~redis
SET lock:batch:42 "owner-token" NX PX 30000
~~~

`NX` bảo đảm chỉ ghi nếu khóa chưa có tại thời điểm Redis xử lý lệnh; `PX` gán thời hạn theo mili giây. Việc dùng khóa này như distributed lock còn cần token sở hữu, cơ chế giải phóng có điều kiện và xử lý hết hạn; không nên coi `SET NX` là toàn bộ thuật toán khóa phân tán.

### Điều kiện EXPIRE trong Redis hiện đại

Redis hỗ trợ các tùy chọn điều kiện `NX`, `XX`, `GT`, `LT` cho `EXPIRE` trên các phiên bản hỗ trợ (ví dụ Redis 7 trở lên):

~~~redis
EXPIRE lab:ttl:temp 120 NX
EXPIRE lab:ttl:temp 180 XX
EXPIRE lab:ttl:temp 240 GT
EXPIRE lab:ttl:temp 30 LT
~~~

- `NX`: chỉ đặt thời hạn nếu khóa **chưa có expiry**.
- `XX`: chỉ đặt thời hạn nếu khóa **đã có expiry**.
- `GT`: chỉ thay đổi khi hạn mới **lớn hơn** hạn hiện tại.
- `LT`: chỉ thay đổi khi hạn mới **nhỏ hơn** hạn hiện tại.

Một khóa không có TTL được xem như có thời gian hết hạn vô hạn khi so sánh `GT`/`LT`; vì vậy `GT` không dùng để đặt TTL lần đầu cho khóa đang tồn tại vô hạn. Dùng `NX` hoặc `EXPIRE` thông thường nếu muốn gán TTL khi chưa có.

**Lưu ý:** các ví dụ liên tiếp có thể trả `0` hoặc `1` khác nhau tùy TTL hiện có và thời gian trôi qua. Khi thử, nên tạo lại khóa cụ thể để kiểm tra độc lập từng điều kiện.

## 8. Cập nhật giá trị có thể giữ TTL hoặc làm mất TTL

Không phải lệnh ghi nào cũng xử lý expiry giống nhau.

### SET thường xóa TTL cũ

~~~redis
SET lab:update:string "version-1" EX 120
TTL lab:update:string
# > 0 nếu chưa hết hạn

SET lab:update:string "version-2"
TTL lab:update:string
# (integer) -1
~~~

`SET` ghi đè giá trị và **mặc định làm mất TTL cũ**. Nếu không chú ý, đoạn code cập nhật cache/session có thể vô tình tạo một khóa không bao giờ hết hạn.

Khi phiên bản Redis hỗ trợ:

~~~redis
SET lab:update:string "version-3" KEEPTTL
TTL lab:update:string
# Giữ expiry hiện có, nếu trước lệnh khóa có TTL
~~~

`KEEPTTL` giữ thời hạn hiện có khi cập nhật String, nhưng **không tự tạo TTL mới** cho khóa vốn không có expiry. Khi cần đặt lại thời gian sống, dùng `SET ... EX/PX` phù hợp.

### HSET, INCR và các thao tác sửa tại chỗ thường giữ TTL

~~~redis
HSET lab:update:hash item:42 1
EXPIRE lab:update:hash 180
HINCRBY lab:update:hash item:42 1
TTL lab:update:hash
# Vẫn có TTL nếu khóa chưa hết hạn
~~~

Các thao tác sửa cấu trúc dữ liệu tại chỗ thường **không xóa expiry đang có**. Tương tự, `INCR` trên một String số có TTL thường giữ hạn cũ. Điều này phù hợp với cache/session muốn thời hạn cố định theo thời điểm tạo, nhưng không phù hợp nếu nghiệp vụ cần gia hạn theo lần truy cập cuối; khi đó phải thiết kế thao tác gia hạn riêng.

Các lệnh ghi đè, đổi tên hoặc thay thế toàn bộ khóa có quy tắc khác nhau. Ví dụ `RENAME` chuyển giá trị **kèm expiry của khóa nguồn** sang tên đích. Hãy kiểm tra ngữ nghĩa từng lệnh khi viết logic ảnh hưởng đến TTL.

## 9. TYPE và EXISTS không phải khóa giao dịch

Giả sử hệ thống giỏ hàng muốn chỉ tạo Hash nếu chưa tồn tại:

~~~text
Client A: EXISTS cart:42:items -> 0
Client B: SET cart:42:items "bad-format"
Client A: HSET cart:42:items sku-1 2
          -> WRONGTYPE
~~~

Từng lệnh `EXISTS` và `HSET` là thao tác nguyên tử riêng, nhưng **kết quả kiểm tra của A có thể lỗi thời** khi A gửi lệnh tiếp theo.

Một biến thể tương tự:

~~~text
Client A: TYPE cart:42:items -> hash
Client B: DEL cart:42:items
Client C: SET cart:42:items "recreated"
Client A: HGETALL cart:42:items
          -> WRONGTYPE
~~~

Do đó:

- Dùng `TYPE` và `EXISTS` để **quan sát/chẩn đoán** hoặc hỗ trợ luồng không cần ràng buộc thời điểm.
- Khi một điều kiện và hành động phải đúng cùng thời điểm, ưu tiên **lệnh nguyên tử tích hợp** như `SET ... NX`, `HSETNX` hoặc một Lua script/Redis Function.
- Nếu nghiệp vụ cần đọc nhiều giá trị để quyết định, xem xét `WATCH` + `MULTI/EXEC` với xử lý retry, hoặc logic chạy phía server.
- Ứng dụng vẫn cần xử lý lỗi `WRONGTYPE`, khóa vừa hết hạn hoặc lỗi quyền; kiểm tra trước không thay thế kiểm tra lỗi sau.

### Ví dụ: Chỉ tạo nếu chưa tồn tại

**Dễ gặp race condition:**

~~~text
IF EXISTS job:42 == 0:
    SET job:42 "pending"
~~~

**Đúng hơn:**

~~~redis
SET job:42 "pending" NX EX 600
~~~

Lệnh trên quyết định sự tồn tại và tạo khóa có TTL ngay trong **một lần thực thi**. `EXISTS` không cần đi trước lệnh này.

## 10. WRONGTYPE: khi lệnh không phù hợp kiểu dữ liệu

Redis không tự chuyển một Hash thành String khi ứng dụng đọc:

~~~redis
HSET lab:wrongtype name "Redis"
TYPE lab:wrongtype
# hash

GET lab:wrongtype
# (error) WRONGTYPE Operation against a key holding the wrong kind of value

HGET lab:wrongtype name
# "Redis"
~~~

Các nguyên nhân phổ biến:

1. Hai dịch vụ dùng **trùng tên khóa** nhưng mỗi bên giả định kiểu khác nhau.
2. Một phiên bản ứng dụng đổi schema từ String JSON sang Hash nhưng không đổi prefix/version khóa.
3. Lệnh ghi đè như `SET` thay toàn bộ giá trị Hash/List trước đây bằng String.
4. Lỗi cấu hình trỏ tới logical database hoặc Redis instance không đúng.
5. Một job dọn/migrate dữ liệu tái tạo khóa theo kiểu mới trong lúc phiên bản cũ vẫn chạy.

Hướng khắc phục phải dựa trên **quyền sở hữu và vòng đời khóa**:

~~~text
1. Xác nhận đúng Redis instance và DB.
2. TYPE khóa lỗi để xem kiểu thực tế.
3. Kiểm tra tên khóa/prefix/schema mà dịch vụ đang dùng.
4. Kiểm tra ứng dụng nào tạo hoặc sửa khóa.
5. Thiết kế chuyển đổi dữ liệu và tương thích phiên bản.
6. Chỉ xóa/tái tạo khóa sau khi biết dữ liệu có thể khôi phục.
~~~

Không dùng `DEL` hay `FLUSHDB` tùy tiện để “sửa” `WRONGTYPE`. Nếu khóa là dữ liệu chính, thao tác xóa có thể làm mất dữ liệu nghiệp vụ. Cũng không nên dựa vào `TYPE` trước `GET` để chữa triệt để race condition, vì kiểu có thể thay đổi giữa hai lệnh.

## 11. Khóa biến mất: nguyên nhân không chỉ là TTL

Khi `TYPE key` trả `none` hoặc `EXISTS key` trả `0`, ít nhất các nhóm nguyên nhân sau cần được xem xét:

| Khả năng | Dấu hiệu | Cách xác minh |
|---|---|---|
| Khóa chưa từng được tạo | Không có log tạo khóa; ứng dụng chưa chạy luồng ghi | Theo dõi luồng ghi, key naming và kết quả lệnh tạo |
| Khóa hết hạn | Trước đó có `EXPIRE`/`SET EX` hoặc TTL ngắn | Kiểm tra chính sách TTL, log ứng dụng, sự kiện hết hạn nếu đã bật |
| Khóa bị xóa tường minh | Luồng cleanup/logout/invalidation gọi `DEL`/`UNLINK` | Kiểm tra log thao tác, audit ở tầng ứng dụng |
| Bị eviction khi thiếu bộ nhớ | Redis đạt giới hạn và có chính sách eviction | `INFO stats` với `evicted_keys`, `CONFIG GET maxmemory-policy` |
| Khóa đã được đổi tên hoặc thay thế | `RENAME`/migration đổi không gian khóa | Kiểm tra mã chuyển đổi và quy ước đặt tên |
| Đọc sai DB/instance/shard | Kết nối mới chọn DB khác, môi trường khác hoặc sai routing | Đối chiếu host, port, `SELECT`, topology, client config |
| Restart/failover làm mất ghi gần đây | Persistence/replication không giữ được ghi mới | `INFO persistence`, log restart/failover, chính sách AOF/RDB |
| Khóa có kiểu khác nên ứng dụng “không thấy” | Lỗi `WRONGTYPE` hoặc deserialize thất bại được xử lý như cache miss | Đọc lỗi thực tế và chạy `TYPE` để phân biệt |

**TTL và eviction là hai cơ chế khác nhau.** TTL quy định hết hạn theo thời gian; eviction quy định Redis có thể loại bỏ khóa vì áp lực bộ nhớ, phụ thuộc `maxmemory` và `maxmemory-policy`. Với các chính sách `allkeys-*`, khóa **không có TTL** vẫn có thể bị eviction.

`EXISTS 0` không chứa thông tin nguyên nhân mất khóa. Muốn biết lý do, cần dữ liệu giám sát, log nghiệp vụ hoặc cơ chế sự kiện đã được cấu hình từ trước.

## 12. Quan sát vòng đời dữ liệu mà không quét toàn bộ production

Với một khóa cụ thể, bộ lệnh kiểm tra ban đầu là:

~~~redis
TYPE cache:product:42
EXISTS cache:product:42
TTL cache:product:42
PTTL cache:product:42
~~~

Với ứng dụng lớn, nên bổ sung quan sát ở mức tổng hợp và quét theo lô:

### INFO keyspace

~~~redis
INFO keyspace
~~~

Ví dụ minh họa kết quả:

~~~text
# Keyspace
db0:keys=12000,expires=9800,avg_ttl=245000
~~~

Thông tin `keys`, `expires` và `avg_ttl` giúp hình dung số lượng khóa, số khóa có expiry và TTL trung bình (đơn vị thường là mili giây). Đây là **thống kê toàn database**, không nói chính xác khóa `cache:product:42` có tồn tại hay không.

### Dùng SCAN thay cho KEYS khi khám phá khóa

`KEYS pattern` có thể quét cả không gian khóa một cách chặn xử lý trong thời gian đáng kể khi dataset lớn; không nên dùng `KEYS *` tùy tiện trên production.

Sử dụng `SCAN` theo cursor:

~~~redis
SCAN 0 MATCH cache:product:* COUNT 100
~~~

Lệnh trả một cursor mới và danh sách khóa ở lượt hiện tại. Lặp với cursor mới đến khi Redis trả cursor `0` để kết thúc **một vòng quét**.

Redis hỗ trợ lọc theo kiểu trong `SCAN` ở các phiên bản tương thích:

~~~redis
SCAN 0 MATCH app:cart:* TYPE hash COUNT 100
~~~

Lưu ý:

- `COUNT` là gợi ý số lượng công việc, **không bảo đảm** mỗi lượt trả đúng 100 khóa.
- `SCAN` có thể trả một lượt **rỗng** dù cursor chưa về `0`; vẫn phải tiếp tục.
- Một khóa có thể xuất hiện **nhiều lần** trong một vòng quét.
- Khi dữ liệu đang thay đổi, kết quả **không phải snapshot nhất quán**; khóa thêm/xóa trong quá trình quét có thể được nhìn thấy hoặc bỏ qua tùy thời điểm.
- Trong Redis Cluster, việc quan sát toàn bộ keyspace cần xét nhiều node/shard; `SCAN` trên một node không tự động là toàn bộ cluster.
- Việc lấy được danh sách tên khóa không đồng nghĩa mọi khóa vẫn còn khi gọi `TYPE`/`TTL` sau đó.

CLI cũng có cách lặp SCAN thuận tiện:

~~~bash
redis-cli --scan --pattern 'cache:product:*'
~~~

Chỉ dùng khi có quyền và trong phạm vi được phép; tránh xuất ra danh sách khóa có nội dung nhạy cảm hoặc tạo tải quét không kiểm soát.

## 13. Có nên bật thông báo keyspace để theo dõi khóa hết hạn?

Redis hỗ trợ **keyspace notifications** để phát sự kiện liên quan đến thao tác với khóa. Chẳng hạn các sự kiện expired có thể được đăng ký qua kênh Pub/Sub. Trong môi trường lab, người quản trị có thể cấu hình notification cho sự kiện hết hạn:

~~~redis
CONFIG SET notify-keyspace-events Ex
SUBSCRIBE __keyevent@0__:expired
~~~

`E` bật nhóm kênh keyevent; `x` bật sự kiện expired. Ví dụ trên giả định đang theo dõi logical database `0`. Đây là thay đổi cấu hình runtime có thể ảnh hưởng hoạt động của instance, chỉ nên thực hiện trong môi trường đã được cấp phép. Một số dịch vụ managed Redis có thể không hỗ trợ `CONFIG SET`.

Trong terminal khác:

~~~redis
SET lab:notify:temp "x" EX 2
~~~

Khi Redis thực sự xử lý việc xóa khóa đã hết hạn, subscriber có thể nhận tên khóa. Tuy nhiên:

1. Notification sử dụng cơ chế **Pub/Sub**, không lưu lại sự kiện cho subscriber đã ngắt kết nối.
2. Thông báo expired được phát khi Redis **xóa** khóa hết hạn, không có bảo đảm phát chính xác vào thời điểm TTL chạm 0.
3. Sự kiện hết hạn không được dùng làm nguồn duy nhất cho tác vụ quan trọng như thu tiền, hoàn kho hoặc xử lý thanh toán.
4. Trong mô hình cluster/replication, phải hiểu phạm vi nguồn sự kiện và node mình đang subscribe; không nên mặc định một subscriber nhận đủ sự kiện từ mọi node.

Với workflow cần giao nhận tin cậy, nên thiết kế trạng thái/queue/Streams hoặc scheduler riêng và xử lý retry, idempotency thay vì dựa hoàn toàn vào notification.

## 14. Thiết kế key naming, kiểu dữ liệu và TTL cùng nhau

Một quy ước đặt tên khóa hữu ích có thể là:

~~~text
<app>:<domain>:<entity-id>:<purpose>[:<version>]
~~~

Ví dụ:

| Tên khóa | Kiểu dự kiến | Vòng đời đề xuất theo nhu cầu minh họa |
|---|---|---|
| `shop:product:42:cache:v1` | String JSON | TTL 5 phút; bản gốc ở database |
| `shop:user:42:session` | String hoặc Hash | TTL theo thời hạn phiên |
| `shop:cart:42:items` | Hash | TTL khi giỏ hàng được xem là tạm thời |
| `shop:ranking:week:2026-W48` | Sorted Set | TTL hoặc quy trình dọn sau kỳ xếp hạng |
| `shop:orders:events` | Stream | Retention/trim theo quy tắc xử lý sự kiện |

Các thời hạn trên là **ví dụ thiết kế**, không phải giá trị chuẩn áp dụng cho mọi ứng dụng. Quyết định TTL cần dựa vào độ mới dữ liệu, bảo mật, tần suất truy cập, chi phí tái tạo và nghiệp vụ khi khóa biến mất.

### Checklist thiết kế trước khi tạo khóa

- **Ai sở hữu khóa?** Dịch vụ nào được tạo/sửa/xóa?
- **Kiểu Redis là gì?** String, Hash, Set, List, Sorted Set hay Stream?
- **Schema nghiệp vụ ở đâu?** Với String JSON/Hash, làm sao quản lý phiên bản và tương thích?
- **TTL nào phù hợp?** Không TTL, TTL từ lúc tạo hay gia hạn khi có hoạt động?
- **Khi mất khóa thì sao?** Tải lại được từ nguồn khác, bắt đăng nhập lại, hay mất trạng thái quan trọng?
- **Ai dọn dữ liệu?** TTL, job cleanup, retention/trim hay thao tác người dùng?
- **Có nhiều instance ứng dụng cùng sửa không?** Nếu có, ràng buộc nào cần được thực thi nguyên tử?
- **Có dùng Redis Cluster không?** Đặt hash tag hợp lý nếu cần thao tác nhiều khóa cùng slot.

Prefix và version trong tên khóa giúp giảm va chạm kiểu khi triển khai nhiều phiên bản ứng dụng. Tuy nhiên, prefix **không tự tạo cách ly bảo mật**; ACL và ranh giới hạ tầng vẫn cần thiết.

## 15. Ví dụ thực tế: kiểm tra giỏ hàng có TTL

Giả sử ứng dụng Java lưu số lượng sản phẩm trong Hash `shop:cart:42:items`. Giỏ hàng chỉ có hiệu lực trong 30 phút tính từ lần cập nhật.

Khởi tạo:

~~~redis
HSET shop:cart:42:items sku-101 2 sku-202 1
EXPIRE shop:cart:42:items 1800
~~~

Kiểm tra:

~~~redis
TYPE shop:cart:42:items
# hash

EXISTS shop:cart:42:items
# (integer) 1

HGETALL shop:cart:42:items
# Các cặp sku -> quantity

TTL shop:cart:42:items
# Số giây còn lại
~~~

Khi người dùng thêm sản phẩm:

~~~redis
HINCRBY shop:cart:42:items sku-101 1
EXPIRE shop:cart:42:items 1800
~~~

**Vấn đề:** hai lệnh cuối không tạo thành đơn vị nguyên tử. Nếu ứng dụng dừng sau `HINCRBY` nhưng trước `EXPIRE`, TTL có thể không được gia hạn như mong muốn. Nếu giữa hai lệnh có client khác xóa và tạo lại khóa, `EXPIRE` có thể áp dụng lên phiên bản dữ liệu mới. Khi nghiệp vụ cần gộp cả điều kiện tăng số lượng và gia hạn TTL vào cùng lần xử lý, cân nhắc Lua/Redis Function hoặc giao dịch phù hợp.

Ví dụ script thực hiện hai thao tác cùng một lần trên một Redis server:

~~~redis
EVAL "
local quantity = redis.call('HINCRBY', KEYS[1], ARGV[1], tonumber(ARGV[2]))
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[3]))
return quantity
" 1 shop:cart:42:items sku-101 1 1800
~~~

Script trên giả định khóa chưa bị đổi sang kiểu khác và các tham số hợp lệ. Redis **không rollback tự động** những thay đổi đã thực hiện trước khi script gặp lỗi runtime; vì thế trong ứng dụng thật cần xác thực dữ liệu và kiểu phù hợp trước các thao tác ghi có thể thất bại.

Các lệnh kiểm tra:

~~~redis
TYPE shop:cart:42:items
EXISTS shop:cart:42:items
TTL shop:cart:42:items
~~~

giúp chẩn đoán trạng thái sau thao tác, nhưng không tự chứng minh mọi quy tắc nghiệp vụ đã đúng trong quá trình cập nhật.

## 16. Ví dụ Java Lettuce: kiểm tra kiểu, tồn tại và TTL

Trong Java, ứng dụng có thể sử dụng Lettuce để truy vấn metadata của khóa mà không phải biết kiểu nội dung trước:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisKeyLifecycleDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "lab:java:cache:42";

            // Vừa tạo khóa, vừa gán thời hạn trong một lệnh.
            redis.setex(key, 60, "cached-product");

            String type = redis.type(key);
            Long existsCount = redis.exists(key);
            Long ttlSeconds = redis.ttl(key);
            Long ttlMillis = redis.pttl(key);

            System.out.println("TYPE = " + type);
            System.out.println("EXISTS = " + existsCount);
            System.out.println("TTL = " + ttlSeconds);
            System.out.println("PTTL = " + ttlMillis);

            redis.del(key);
            System.out.println("TYPE after DEL = " + redis.type(key));
            System.out.println("TTL after DEL = " + redis.ttl(key));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ giả định Redis lab cục bộ không yêu cầu xác thực. Khi triển khai thật, truyền user/password, TLS và topology thông qua cấu hình client. Với Redis Cluster, dùng Lettuce cluster client và chú ý định tuyến khóa.

Không nên gọi `TYPE` + `EXISTS` + `TTL` trước **mọi lần đọc cache** chỉ để đảm bảo an toàn. Mỗi lệnh tiêu tốn một thao tác Redis và thông tin có thể thay đổi giữa các lệnh. Với cache thông thường, ứng dụng thường thử `GET` trực tiếp, xử lý cache miss, và chỉ kiểm tra metadata khi cần chẩn đoán. Nếu cần một ảnh chụp trạng thái nhiều thuộc tính tại cùng thời điểm, phải thiết kế thao tác nguyên tử trên server phù hợp.

## 17. Thực hành kiểm chứng theo từng trạng thái

Các bài sau được thiết kế cho `redis-cli` trên một Redis **môi trường thử nghiệm**, sử dụng prefix `lab:`. Không chạy lệnh xóa toàn DB hoặc thay chính sách eviction của production.

### Bài A — Nhận diện kiểu của sáu cấu trúc dữ liệu

Tạo từng kiểu:

~~~redis
SET lab:exercise:string "v"
HSET lab:exercise:hash field value
LPUSH lab:exercise:list a
SADD lab:exercise:set a
ZADD lab:exercise:zset 1 a
XADD lab:exercise:stream * event created
~~~

Chạy `TYPE` cho từng tên khóa. Vì sao `TYPE lab:exercise:string` trả `string` ngay cả khi giá trị bên trong là JSON?

**Đáp án gợi ý:** Redis chỉ biết cấu trúc lưu trữ ở cấp key. JSON trong String là nội dung do ứng dụng serialize; không phải kiểu Redis core riêng.

### Bài B — Kiểm tra EXISTS với đối số lặp

~~~redis
SET lab:exercise:exists "yes"
EXISTS lab:exercise:exists lab:exercise:exists lab:exercise:missing
~~~

**Kỳ vọng:** trả `2`. Vì sao giá trị không phải `1` dù chỉ có một tên khóa phân biệt tồn tại?

**Đáp án:** Redis đếm mỗi đối số `EXISTS` được tìm thấy, kể cả đối số trùng lặp.

### Bài C — Đọc ba trạng thái TTL

~~~redis
SET lab:exercise:ttl "temporary" EX 30
SET lab:exercise:no-ttl "forever"

TTL lab:exercise:ttl
TTL lab:exercise:no-ttl
TTL lab:exercise:missing
~~~

**Kỳ vọng:** lần lượt là một số giây không âm, `-1` và `-2` (nếu khóa thứ nhất chưa hết hạn). Thử `PERSIST lab:exercise:ttl` rồi đọc lại `TTL` để quan sát sự thay đổi.

### Bài D — Kiểm tra SET làm mất TTL

~~~redis
SET lab:exercise:update "one" EX 60
TTL lab:exercise:update
SET lab:exercise:update "two"
TTL lab:exercise:update
~~~

**Kỳ vọng:** TTL chuyển từ số giây còn lại sang `-1`. Thử khởi tạo lại bằng `SET ... EX` rồi cập nhật bằng `SET ... KEEPTTL` trên phiên bản Redis hỗ trợ để so sánh.

### Bài E — Phân biệt TYPE none và nguyên nhân mất khóa

~~~redis
SET lab:exercise:gone "value"
DEL lab:exercise:gone
TYPE lab:exercise:gone
EXISTS lab:exercise:gone
TTL lab:exercise:gone
~~~

**Kỳ vọng:** `none`, `0`, `-2`. Nếu chỉ có ba kết quả cuối mà không thấy `DEL` trước đó, có thể kết luận khóa bị xóa chủ động hay hết hạn không?

**Đáp án:** Không. Các lệnh hiện trạng không chứa lịch sử nguyên nhân. Cần xem log nghiệp vụ, persistence/eviction metrics hoặc notification đã được cấu hình trước sự kiện.

### Bài F — Tìm khóa theo prefix bằng SCAN

~~~redis
SCAN 0 MATCH lab:exercise:* COUNT 20
~~~

Thử lặp lại với cursor được trả về cho đến khi cursor về `0`. Ghi nhận có thể nhận lượt rỗng hoặc số khóa khác `COUNT`. Bài này giúp hiểu `SCAN` là cơ chế duyệt tăng dần, **không phải snapshot tuyệt đối**.

## 18. Checklist chẩn đoán và các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “`TYPE none` nghĩa là khóa chưa từng được tạo.” | Chỉ nghĩa là hiện không tồn tại; nguyên nhân có thể là chưa tạo, xóa, hết hạn, eviction hoặc mất dữ liệu. |
| “`EXISTS a b` luôn trả 0 hoặc 1.” | Trả số đối số tương ứng với khóa tồn tại; có thể lớn hơn 1. |
| “`EXISTS key key` trả 1.” | Nếu khóa tồn tại, Redis có thể trả 2 vì tính cả đối số lặp. |
| “`TTL -1` nghĩa là khóa đã hết hạn.” | `-1` là khóa còn tồn tại **không có TTL**; `-2` là khóa không tồn tại. |
| “Mọi lệnh cập nhật đều giữ TTL.” | `SET` mặc định xóa TTL cũ; các lệnh sửa tại chỗ như `HSET`/`INCR` thường giữ TTL. |
| “Đã kiểm tra `EXISTS` thì `SET` kế tiếp không thể bị cạnh tranh.” | Hai lệnh riêng biệt; dùng lệnh điều kiện nguyên tử khi cần. |
| “Khóa không có TTL thì không thể bị mất.” | Vẫn có thể bị xóa, eviction, mất dữ liệu khi sự cố/failover. |
| “`SCAN` trả đủ và chỉ một lần mọi khóa.” | Có thể lặp hoặc bỏ qua khóa biến động trong vòng quét; không phải snapshot. |
| “Expired event đúng lúc TTL về 0 và luôn được lưu lại.” | Redis phát khi khóa được xóa; keyspace notification dùng Pub/Sub và có thể bị bỏ lỡ. |
| “`TYPE hash` chứng minh đủ field và đúng schema.” | TYPE chỉ biết kiểu Redis, không xác minh cấu trúc nghiệp vụ. |

Một quy trình chẩn đoán thực tế nên đi theo thứ tự: **xác nhận instance/DB → kiểm tra TYPE → kiểm tra EXISTS/TTL → đối chiếu tên khóa và kỳ vọng schema → xem log/metrics nguồn ghi/xóa → kiểm tra race condition và persistence**. Chỉ khi hiểu rõ quyền sở hữu dữ liệu mới sửa hoặc xóa khóa.

## 19. Tổng kết

Trong Redis, **`TYPE` trả kiểu của khóa**, **`EXISTS` trả số khóa đang tồn tại**, còn **`TTL`/`PTTL` cho biết khóa có expiry và thời gian sống còn lại**. Ba nhóm lệnh bổ sung cho nhau để quan sát hiện trạng nhưng không đủ để khẳng định **lịch sử**, **nguyên nhân biến mất** hoặc **tính đúng đắn giữa nhiều lệnh đồng thời**.

Thiết kế khóa tốt luôn xác định rõ **namespace, kiểu dữ liệu, schema, người sở hữu, chính sách TTL, cách xóa/khôi phục và yêu cầu nguyên tử**. Những quyết định này giúp quản lý dữ liệu String, Hash, Set, Sorted Set và Streams một cách nhất quán, giảm lỗi `WRONGTYPE`, tránh khóa cache tồn tại vô hạn ngoài ý muốn và hỗ trợ chẩn đoán hiệu năng, replication hoặc Redis Cluster khi hệ thống mở rộng.
