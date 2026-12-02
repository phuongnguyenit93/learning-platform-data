# Phát hiện trực tuyến, heartbeat và giới hạn độ chính xác

## 1. “Đang trực tuyến” là một nhận định có thời hạn

Trong ứng dụng chat, bảng điều khiển thiết bị hoặc hệ thống cộng tác, chấm xanh thường được hiểu là “người này đang ở đó”. Tuy nhiên, Redis không quan sát được con người, màn hình hay đường truyền đầu cuối. Redis chỉ biết lần gần nhất ứng dụng ghi nhận một tín hiệu hợp lệ.

Một định nghĩa có thể triển khai là:

> Một phiên được coi là trực tuyến nếu máy chủ đã chấp nhận heartbeat của phiên đó trong khoảng thời gian T gần nhất. Một người dùng được coi là trực tuyến nếu còn ít nhất một phiên như vậy.

Đây là bài toán **presence**: ước lượng khả năng hiện diện bằng bằng chứng gần đây. Heartbeat là thông điệp hoặc phản hồi định kỳ dùng làm bằng chứng. TTL là cơ chế cho bằng chứng tự hết hiệu lực khi không được làm mới.

Trong phạm vi Redis, mẫu này kết hợp String cho hạn sống của từng phiên, Sorted Set cho chỉ mục phiên còn hiệu lực, thao tác nguyên tử để tránh đua và chính sách đọc phù hợp với replication. Khó khăn chính nằm ở việc định nghĩa giới hạn của kết quả, không chỉ ở câu lệnh đặt TTL.

Sau bài này, người học có thể:

- Phân biệt trực tuyến theo kết nối, theo hoạt động và theo heartbeat.
- Chọn chu kỳ heartbeat, TTL và độ trễ quan sát theo yêu cầu sản phẩm.
- Thiết kế presence cho nhiều tab hoặc nhiều thiết bị mà không xóa nhầm phiên.
- Giải thích trạng thái sai khi mạng lỗi, JVM dừng lâu, Redis failover hoặc dữ liệu bị eviction.
- Xây dựng quy tắc hiển thị `ONLINE`, `OFFLINE`, `UNKNOWN` có ý nghĩa rõ ràng.

## 2. Chọn đúng bằng chứng trước khi chọn cấu trúc dữ liệu

| Định nghĩa | Bằng chứng | Điều chưa chứng minh được |
| --- | --- | --- |
| Còn kết nối tới gateway | Gateway chưa phát hiện WebSocket đóng | Đường truyền đầu cuối vẫn hoạt động ngay lúc đọc |
| Có thể phản hồi giao thức | Gateway vừa nhận Pong hoặc phản hồi challenge hợp lệ | Người dùng đang nhìn ứng dụng |
| Có hoạt động gần đây | Vừa nhận thao tác của người dùng | Thiết bị vẫn còn kết nối sau thao tác đó |
| Worker đang được quan sát | Worker vừa gửi heartbeat hợp lệ | Worker còn đủ tài nguyên hoặc còn xử lý công việc đúng |

Một socket đang tồn tại ở máy chủ có thể đã trở thành kết nối “nửa mở”: phía kia mất mạng nhưng máy chủ chưa biết. Ngược lại, người dùng vẫn có mạng nhưng tab nền bị hệ điều hành hạn chế bộ định thời nên heartbeat đến chậm.

Với WebSocket, một luồng hợp lý là gateway gửi Ping, nhận Pong rồi cập nhật Redis. Không nên để một bộ định thời trong gateway gia hạn presence mãi chỉ vì đối tượng socket vẫn còn trong bộ nhớ. Khi đó Redis đang chứng minh gateway còn chạy, chứ không chứng minh client còn phản hồi.

Với thiết bị hoặc worker tự gửi heartbeat, cần xác thực danh tính, kiểm tra phiên và giới hạn tuổi của bản tin tại cổng nhận. Heartbeat nằm lâu trong hàng đợi rồi được phát lại có thể làm một thiết bị đã chết trông như vừa hoạt động.

## 3. Mô hình tối thiểu: một khóa có TTL cho mỗi phiên

Giả sử người dùng `42` có phiên `s-a`:

```redis
SET presence:{u:42}:session:s-a alive PX 35000
GET presence:{u:42}:session:s-a
PTTL presence:{u:42}:session:s-a
```

Mỗi heartbeat được chấp nhận ghi lại khóa với TTL 35 giây. Một lần đọc `GET` còn giá trị là bằng chứng phiên đang có hạn sống hợp lệ tại Redis; giá trị thiếu cho biết Redis không còn bằng chứng đó.

`SET ... PX ...` gắn giá trị và TTL trong cùng một lệnh. Tách `SET` và `PEXPIRE` tạo khoảng trống: tiến trình có thể chết sau khi ghi giá trị nhưng trước khi đặt hạn sống. Ngoài ra, ghi đè bằng `SET` thông thường có thể loại TTL hiện tại; đường cập nhật presence phải luôn duy trì hạn sống. Xem quy tắc TTL trong [tài liệu EXPIRE của Redis](https://redis.io/docs/latest/commands/expire/).

`PTTL` dùng mili giây; `-2` biểu thị khóa không tồn tại và `-1` biểu thị khóa tồn tại nhưng không có hạn sống. Trong thiết kế presence bằng khóa có TTL, `-1` là dấu hiệu cần điều tra.

Mẫu tối thiểu có hai giới hạn:

1. Không có cách rẻ để biết một người dùng còn phiên nào nếu không lưu chỉ mục phiên.
2. Heartbeat đến muộn sau logout sẽ tạo lại khóa nếu vẫn dùng `SET` vô điều kiện.

Vì vậy, dùng mẫu này cho thử nghiệm cần đi kèm hiểu biết rằng nó chưa bảo vệ đầy đủ vòng đời phiên.

## 4. Không gộp tất cả thiết bị vào một cờ online

Giả sử người dùng đang mở laptop và điện thoại. Nếu cả hai cùng cập nhật khóa `presence:user:42`, thao tác logout trên laptop rồi `DEL` khóa chung sẽ làm điện thoại bị coi là ngoại tuyến.

Đơn vị quản lý cần là **phiên kết nối**, sau đó mới tổng hợp lên người dùng:

```text
Người dùng 42
├── Phiên s-a: laptop, deadline = 12:00:35
├── Phiên s-b: điện thoại, deadline = 12:00:43
└── ONLINE nếu tồn tại ít nhất một deadline > thời điểm đọc
```

Mỗi lần kết nối mới nhận một `sessionId` mới do máy chủ cấp, chẳng hạn UUID. Không tái sử dụng một định danh thiết bị làm định danh phiên kết nối. Thông điệp đóng từ kết nối cũ chỉ được phép tác động đến phiên cũ.

Một thiết kế cụ thể:

| Khóa | Kiểu | Nội dung | Vai trò |
| --- | --- | --- | --- |
| `presence:{u:42}:session:s-a` | String có TTL | Nonce sở hữu của phiên | Kiểm tra quyền gia hạn hoặc đóng đúng phiên |
| `presence:{u:42}:sessions` | Sorted Set | Member là `sessionId`, score là deadline theo mili giây | Tổng hợp các phiên còn hiệu lực |

Nonce là giá trị ngẫu nhiên do backend giữ, không phải access token đăng nhập. Client không được tự chọn `userId`, tên khóa hoặc nonce rồi ghi trực tiếp vào Redis.

Hai khóa dùng cùng hash tag `{u:42}`. Trong Redis Open Source Cluster, các khóa của một Lua script phải thuộc cùng hash slot. Đặt tag theo người dùng cho phép cập nhật nguyên tử trong phạm vi một người dùng và vẫn phân phối nhiều người dùng lên nhiều slot. Không đặt mọi người dùng dưới cùng tag `{presence}` vì sẽ tập trung tải vào một slot. Cơ chế này được mô tả trong [tài liệu mở rộng Redis Cluster](https://redis.io/docs/latest/management/scaling/).

Sorted Set là chỉ mục deadline do ứng dụng quản lý. Trong mẫu này, không gán ý nghĩa “member tự hết hạn” cho score; member có score cũ vẫn tồn tại cho tới khi được dọn. Việc đếm online phải lọc theo score, không dùng `ZCARD` trực tiếp.

## 5. Cập nhật vòng đời phiên bằng Lua

### 5.1. Hợp đồng của ví dụ

Backend cung cấp ba thao tác:

- `open`: tạo phiên mới sau khi xác thực kết nối.
- `beat`: gia hạn phiên đang tồn tại và có đúng nonce.
- `close`: xóa đúng phiên và member của nó.

Mọi thao tác của một kết nối phải được backend tuần tự hóa theo vòng đời. Sau `close`, backend không phát lại `open` cũ; một kết nối mới có `sessionId` mới. Script ngăn heartbeat muộn hồi sinh phiên đã mất khóa, nhưng không thay thế việc quản lý vòng đời ở gateway.

Ví dụ dùng TTL 35.000 mili giây và chỉ dành cho khóa thuộc namespace có kiểu dữ liệu xác định. Mỗi người dùng cần giới hạn số phiên để thao tác dọn chỉ mục luôn nhỏ.

### 5.2. Script xử lý một phiên

```lua
-- KEYS[1]: presence:{u:42}:session:s-a
-- KEYS[2]: presence:{u:42}:sessions
-- ARGV[1]: open | beat | close
-- ARGV[2]: sessionId, ví dụ s-a
-- ARGV[3]: nonce do backend cấp
-- ARGV[4]: TTL mili giây, ví dụ 35000

local mode = ARGV[1]
local sid = ARGV[2]
local nonce = ARGV[3]
local ttl = tonumber(ARGV[4])

if mode ~= 'open' and mode ~= 'beat' and mode ~= 'close' then
    return redis.error_reply('INVALID_MODE')
end
if not sid or sid == '' or not nonce or nonce == '' then
    return redis.error_reply('INVALID_SESSION')
end
if not ttl or ttl ~= math.floor(ttl) or ttl < 1000 or ttl > 300000 then
    return redis.error_reply('INVALID_TTL')
end

local leaseType = redis.call('TYPE', KEYS[1]).ok
local indexType = redis.call('TYPE', KEYS[2]).ok
if leaseType ~= 'none' and leaseType ~= 'string' then
    return redis.error_reply('INVALID_LEASE_TYPE')
end
if indexType ~= 'none' and indexType ~= 'zset' then
    return redis.error_reply('INVALID_INDEX_TYPE')
end

local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000
          + math.floor(tonumber(clock[2]) / 1000)

if mode == 'open' then
    local created = redis.call('SET', KEYS[1], nonce, 'PX', ttl, 'NX')
    if not created then
        return {0, now}
    end
else
    if redis.call('GET', KEYS[1]) ~= nonce then
        return {0, now}
    end

    if mode == 'close' then
        redis.call('DEL', KEYS[1])
        redis.call('ZREM', KEYS[2], sid)
        return {1, now}
    end

    redis.call('PEXPIRE', KEYS[1], ttl)
end

local deadline = now + ttl
redis.call('ZADD', KEYS[2], deadline, sid)
return {1, deadline}
```

Kết quả đầu tiên bằng `1` nghĩa là thao tác được chấp nhận; bằng `0` nghĩa là không thỏa điều kiện phiên. Phần tử thứ hai là deadline cho `open` hoặc `beat` thành công, và là thời điểm xử lý ở các nhánh còn lại. Ứng dụng cần diễn giải theo thao tác đã gọi, không coi mọi kết quả thứ hai đều là deadline.

`TIME` trả thời gian máy chủ gồm giây và phần micro giây; phép chuyển trên tạo mili giây. Nhờ lấy thời gian trong Redis, hai gateway có đồng hồ lệch nhau không tự ghi score tùy ý. Đây vẫn là thời gian thực của máy chủ, không phải đồng hồ đơn điệu hay bảo đảm đồng bộ toàn cầu. Xem [lệnh TIME](https://redis.io/docs/latest/commands/time/).

Script có các tác dụng quan trọng:

- `beat` sau `close` nhìn thấy khóa thiếu và bị từ chối, thay vì tạo lại khóa.
- Một nonce không khớp không được gia hạn hoặc đóng phiên.
- `close` của `s-a` không xóa phiên `s-b`.
- Các lệnh trong script không bị một lệnh client khác chen vào giữa.

Tính nguyên tử ở đây là tính cô lập khi script chạy. Lua không cung cấp rollback cho các lệnh đã ghi nếu một lệnh sau đó lỗi. Kiểm tra đầu vào và kiểu dữ liệu trước khi ghi giúp tránh một số lỗi một phần; vẫn phải xử lý lỗi tài nguyên và lỗi vận hành. Script cũng cần ngắn vì nó chặn các lệnh khác trong lúc thực thi. Các quy tắc truyền khóa qua `KEYS` và thực thi nguyên tử có trong [hướng dẫn Lua của Redis](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Đây là ví dụ cho thuật toán presence, chưa bao gồm quản lý kết nối, xác thực, giới hạn phiên, timeout Redis, nạp lại script sau `NOSCRIPT` và xử lý response bị mất. Khi `open` bị timeout, kết quả chưa biết: lệnh có thể đã được ghi. Backend cần đối soát nonce của phiên trước khi quyết định tiếp, và không phát lại lệnh mở cũ sau khi phiên đã đóng.

### 5.3. Đếm phiên còn hiệu lực tại một thời điểm

```lua
-- KEYS[1]: presence:{u:42}:sessions
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000
          + math.floor(tonumber(clock[2]) / 1000)

-- Deadline bằng now đã hết hiệu lực.
local live = redis.call('ZCOUNT', KEYS[1], '(' .. now, '+inf')
return {live, now}
```

`live > 0` cho biết người dùng online theo chỉ mục deadline tại thời điểm script chạy. Chỉ mục có thể còn member cũ, nhưng chúng không được đếm.

Có thể dọn member cũ bằng:

```redis
ZREMRANGEBYSCORE presence:{u:42}:sessions -inf <nowMs>
```

Ở đây `<nowMs>` là tham số cần thay bằng thời gian máy chủ phù hợp; đây không phải cú pháp có thể chạy nguyên xi. Một tác vụ nền hoặc đường đọc có thể dọn theo lô. Khi member cuối bị xóa, Sorted Set cũng không còn. Với số phiên lớn, không gom việc xóa hàng triệu member vào một Lua script dài.

Khóa String tự hết hạn không tự xóa member tương ứng khỏi Sorted Set. Do đó phải có chính sách dọn cả người dùng ít được đọc; nếu chỉ dọn lúc đọc, tài khoản không còn ai truy cập có thể để lại chỉ mục cũ. Có thể dùng quét nền có giới hạn trên từng shard hoặc thiết kế chỉ mục theo bucket. Không dùng `KEYS presence:*` trong đường phục vụ request.

Chỉ mục này giả định các cập nhật đi qua đúng script và dữ liệu không bị mất riêng lẻ. Nếu khóa phiên bị eviction nhưng member chưa hết deadline, chỉ mục vẫn có thể tạm báo online. Nếu Sorted Set bị eviction, nó có thể báo thiếu phiên. Đó là lỗi mất bằng chứng cần quan sát, không phải trường hợp mà Lua tự sửa được hoàn toàn.

## 6. Tính độ trễ phát hiện thay vì chỉ nói “gần thời gian thực”

Đặt:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `H` | Khoảng cách dự kiến giữa hai heartbeat thành công |
| `T` | Thời gian hiệu lực sau một heartbeat được chấp nhận |
| `P` | Chu kỳ đọc hoặc chu kỳ tác vụ phát hiện offline |
| `V` | Tuổi cache trạng thái tại lớp phục vụ hoặc giao diện |
| `J` | Ngân sách trễ do mạng, hàng đợi, bộ định thời và xử lý |

Cần `T > H + J` để một heartbeat chỉ hơi trễ không làm phiên hết hạn. Nếu muốn chịu được `k` lần heartbeat bị bỏ lỡ trước khi lần tiếp theo đến, một điều kiện thiết kế là:

```text
T > (k + 1) × H + J
```

Đây là mô hình với ngân sách trễ hữu hạn do hệ thống đặt ra. Nếu mạng có thể dừng vô hạn, không tồn tại TTL hữu hạn nào vừa phát hiện mọi phiên chết nhanh vừa không bao giờ báo nhầm phiên còn sống.

Ví dụ `H = 10 giây`, `T = 35 giây`: hai lần heartbeat dự kiến ở giây 10 và 20 có thể bị mất, miễn heartbeat ở giây 30 được xử lý trước giây 35. Nếu `J` vượt ngân sách hoặc heartbeat kế tiếp cũng mất, phiên sẽ hết hiệu lực dù client có thể vẫn đang chạy.

### 6.1. Khoảng trễ sau khi client chết

Gọi `t_last` là thời điểm Redis chấp nhận heartbeat cuối và `c` là thời điểm client thực sự ngừng hoạt động. Deadline là `t_last + T`.

Nếu lần đọc đầu tiên sau deadline chậm tối đa `P`, thì:

```text
độ trễ quan sát offline ≈ (t_last + T - c) + chờ_lần_đọc + tuổi_cache
```

Dưới giả định heartbeat đều, không có backlog được chấp nhận sau khi client chết, đồng hồ ổn định và hệ thống đọc vẫn hoạt động:

```text
T - H ≤ độ trễ quan sát offline ≤ T + P + V
```

Với `H = 10`, `T = 35`, `P = 2`, `V = 0`, khoảng dự kiến là khoảng 25–37 giây. Đây là giới hạn có điều kiện của mô hình, không phải SLA tự có của Redis.

Nếu một heartbeat cũ bị giữ trong hàng đợi rồi mới được chấp nhận sau `c`, nó có thể kéo deadline ra xa hơn. Phải giới hạn tuổi bản tin, xóa backlog của phiên đã đóng hoặc kiểm tra challenge/vòng đời kết nối trước khi gia hạn. Nếu Redis hoặc đường đọc bị gián đoạn, cận trên ở trên cũng không còn áp dụng.

### 6.2. Hai loại nhận định sai

| Loại sai | Ví dụ | Đánh đổi thường gặp |
| --- | --- | --- |
| Báo online khi đã mất kết nối | Client chết ngay sau một heartbeat | TTL dài làm cửa sổ này dài hơn |
| Báo offline khi client vẫn hoạt động | GC pause, tab nền hoặc mạng tạm gián đoạn | TTL ngắn làm trường hợp này dễ xảy ra hơn |

Không nên gọi TTL 35 giây là “sai số 35 giây” cho mọi điều kiện. Sai lệch còn phụ thuộc thời điểm heartbeat cuối, đường đọc, cache, replication, đồng hồ và việc bản tin cũ có bị phát lại hay không.

## 7. TTL hết hạn khác với sự kiện hết hạn

Có ba thời điểm cần tách biệt:

1. Deadline của bằng chứng: sau thời điểm này ứng dụng không coi lease là hợp lệ.
2. Redis thực sự dọn khóa: qua truy cập khóa hoặc cơ chế dọn nền.
3. Subscriber nhận được thông báo `expired`: nếu có bật và đang kết nối.

Thông báo `expired` gắn với việc Redis xóa khóa đã hết hạn; không có bảo đảm nó xuất hiện đúng khi TTL chạm 0. Vì thế không dùng thời điểm nhận notification làm đồng hồ chính xác để kết luận người dùng vừa rời mạng. Pub/Sub cũng có thể mất thông điệp khi subscriber bị ngắt kết nối. Chi tiết được nêu trong [tài liệu keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).

Cách thiết kế phù hợp:

- Dùng deadline hoặc phép đọc khóa để quyết định trạng thái tại thời điểm phục vụ.
- Dùng notification để gợi ý làm mới giao diện hoặc kích hoạt một lần kiểm tra lại.
- Sau khi subscriber kết nối lại, đồng bộ lại trạng thái hiện tại.
- Khi nhận sự kiện hết hạn của một phiên, kiểm tra người dùng còn phiên khác trước khi phát offline.

Độ phân giải TTL ở mức mili giây không biến hệ thống presence thành bộ phát hiện mất kết nối chính xác tới mili giây. Độ phân giải lưu thời gian và chất lượng bằng chứng là hai vấn đề khác nhau.

## 8. Trạng thái không xác định là một phần của giao thức

Giả sử gateway không gọi được Redis. Một phản hồi thiếu dữ liệu do timeout không tương đương với một lần đọc thành công cho thấy không còn phiên nào.

Có thể định nghĩa kết quả của API presence như sau:

```json
{
  "userId": "42",
  "state": "UNKNOWN",
  "observedAt": "2026-11-29T08:00:00Z",
  "reason": "PRESENCE_STORE_UNAVAILABLE"
}
```

| Trạng thái | Ý nghĩa |
| --- | --- |
| `ONLINE` | Có ít nhất một bằng chứng còn hạn tại nguồn được chọn |
| `OFFLINE` | Đã đọc thành công và không tìm được bằng chứng còn hạn |
| `UNKNOWN` | Không thể đưa ra nhận định đủ mới theo hợp đồng |

Nếu hệ thống biết vừa mất dữ liệu hoặc vừa failover và chưa tái xác nhận các phiên, một lần đọc khóa thiếu cũng có thể chưa đủ để tuyên bố offline theo hợp đồng mạnh hơn. Ứng dụng có thể đặt một giai đoạn `UNKNOWN`, yêu cầu gateway gửi lại bằng chứng mới rồi cập nhật dần.

Giao diện có thể giữ trạng thái gần nhất trong một khoảng ngắn nhưng cần đánh dấu “chưa cập nhật”, thay vì kéo dài chấm xanh vô hạn. `lastSeen` là thời điểm ghi nhận bằng chứng cuối, không phải thời điểm chính xác người dùng rời ứng dụng. Nếu cần hiển thị lastSeen sau khi TTL hết, lưu nó riêng với chính sách lưu giữ rõ ràng.

## 9. Replication, failover và lưu bền thay đổi cách diễn giải

Redis replication thường là bất đồng bộ. Đọc replica có thể bỏ sót heartbeat mới chưa đến replica hoặc chưa thấy lệnh đóng phiên. Một lời gọi ghi đã thành công ở primary cũng có thể mất trong cửa sổ failover. Đọc primary giảm sai lệch do độ trễ replica, nhưng không loại bỏ các giới hạn khác của presence. Xem [cơ chế replication của Redis](https://redis.io/docs/latest/manual/replication/).

Lựa chọn thực tế tùy yêu cầu:

- Danh sách bạn bè đông có thể chấp nhận trạng thái trễ để giảm tải đọc.
- Điều hướng cuộc gọi nên kiểm tra lại phiên/gateway trước khi chọn tuyến.
- Không dùng chấm xanh làm điều kiện duy nhất cho chuyển tiền, phân quyền hay cấp quyền sở hữu độc quyền công việc.

Persistence không chứng minh một kết nối còn sống. Sau restart hoặc phục hồi dữ liệu, một lease được lưu trước đó có thể vẫn còn deadline trong tương lai trong khi gateway đã mất kết nối. Ngược lại, phục hồi có thể không chứa heartbeat cuối. Quy tắc xử lý nên dựa vào bằng chứng mới sau sự cố, chẳng hạn một thế hệ gateway mới và một giai đoạn tái xác nhận.

Thời gian hết hạn được lưu dưới dạng mốc thời gian; việc Redis ngừng chạy không làm TTL đứng lại. Tuy nhiên, thay đổi đồng hồ máy chủ vẫn ảnh hưởng cách đánh giá deadline. Cần quản lý đồng hồ và quan sát lệch thời gian, nhất là khi chuyển primary giữa các máy. Cơ chế này được giải thích trong [tài liệu khóa và thời gian hết hạn](https://redis.io/docs/latest/develop/use/keyspace/).

## 10. Tích hợp Java: cập nhật theo bằng chứng, kiểm soát hàng đợi

Ở một gateway Java, phần nhận Pong nên chuyển yêu cầu gia hạn sang thành phần Redis có timeout và hàng đợi giới hạn. Không chạy lời gọi Redis đồng bộ trên luồng xử lý socket nếu việc đó chặn các kết nối khác.

Ví dụ dưới đây mô tả hợp đồng ứng dụng, không phụ thuộc API cụ thể của Jedis hoặc Lettuce:

```java
record SessionRef(String userId, String sessionId, String nonce) {}

enum RenewalResult {
    ACCEPTED, REJECTED_SESSION, UNKNOWN
}

interface PresenceStore {
    // Adapter Redis gọi script beat bằng các khóa cùng hash tag.
    RenewalResult renew(SessionRef session);
}

final class PresenceHandler {
    private final PresenceStore store;

    PresenceHandler(PresenceStore store) {
        this.store = store;
    }

    RenewalResult onValidatedPong(SessionRef session) {
        // Gateway đã kiểm tra đúng kết nối, challenge và vòng đời phiên.
        // Phần này chạy trên executor có giới hạn và timeout I/O.
        return store.renew(session);
    }
}
```

Các quyết định quan trọng nằm ngoài vài dòng gọi Redis:

1. Không xếp hàng vô hạn mọi heartbeat. Có thể gộp các yêu cầu gia hạn đang chờ của cùng một phiên, đồng thời giới hạn tuổi bằng chứng.
2. Không biến timeout thành `ACCEPTED` hoặc `REJECTED_SESSION`. Adapter trả `UNKNOWN` khi không biết Redis đã xử lý hay chưa.
3. `REJECTED_SESSION` không cho phép client tùy ý tạo lại phiên; gateway cần đánh giá kết nối và mở một phiên mới theo giao thức.
4. Retry heartbeat chỉ khi phiên còn hợp lệ ở gateway và bằng chứng vẫn đủ mới. Không retry nền sau khi socket đã đóng.
5. Khi chạy bằng SHA của Lua, adapter phải xử lý trường hợp script chưa được nạp trên node hiện tại. Chỉ retry theo vòng đời còn hợp lệ.

Một bộ định thời Java có thể gửi Ping định kỳ. Việc bộ định thời chạy không tự tạo bằng chứng Pong. GC pause hoặc executor bão hòa cần xuất hiện trong số liệu trễ heartbeat, vì chúng trực tiếp làm tăng nguy cơ báo offline nhầm.

## 11. Mở rộng quy mô và phát sự kiện chuyển trạng thái

Nếu có `N` phiên và mỗi phiên gửi heartbeat mỗi `H` giây, tải gia hạn xấp xỉ:

```text
số lần gia hạn mỗi giây = N / H
```

Với 600.000 phiên và `H = 15 giây`, hệ thống nhận khoảng 40.000 lần gia hạn mỗi giây, chưa gồm đọc, kết nối lại và dọn dữ liệu. Một lần gia hạn bằng Lua gồm nhiều thao tác nội bộ, vì vậy không đồng nhất con số này với năng lực xử lý một lệnh đơn giản.

Các biện pháp thiết kế:

- Rải pha gửi heartbeat để nhiều client không cùng gửi tại giây tròn.
- Đặt giới hạn số phiên mỗi người dùng và tuổi backlog.
- Pipeline các thao tác độc lập khi phù hợp, nhưng đo ảnh hưởng của kích thước batch đến độ trễ.
- Đo bộ nhớ thực tế cho cả tên khóa, nonce, Sorted Set và replication; không chỉ tính số byte payload.
- Quan sát eviction và lỗi ghi. Chế độ `noeviction` tránh xóa bằng chính sách eviction nhưng có thể làm ghi thất bại khi hết bộ nhớ; khi đó heartbeat cũng không được làm mới.

Tổng số người dùng online toàn hệ thống khó hơn đếm phiên của một người dùng. Một Sorted Set toàn cục chứa mọi người dùng có thể trở thành điểm nóng; số lượng các phiên còn hạn cũng không bằng số người dùng online. Khi phân shard theo người dùng, phép cộng từ nhiều shard có thể là một thống kê gần đúng theo các thời điểm đọc khác nhau. Hợp đồng của dashboard cần nói rõ độ mới và mức nhất quán chấp nhận được.

Nếu muốn phát `UserOnline` hoặc `UserOffline`, hãy kiểm tra chuyển trạng thái tổng hợp, có định danh/revision để xử lý trùng và có cơ chế đối soát. Sự kiện hết hạn của một phiên chưa đủ kết luận cả người dùng offline. Một tác vụ dọn cũng có thể chạy lại sau lỗi, nên consumer phải chịu được thông điệp lặp.

Redis Streams có thể là một lựa chọn lưu sự kiện để consumer đọc lại, nhưng đưa sự kiện vào Stream không tự đảm bảo không bỏ sót chuyển trạng thái hoặc xử lý đúng một lần. Phải xác định điểm ghi trạng thái và sự kiện, phạm vi nguyên tử theo slot, retry và cơ chế khôi phục. Không nhất thiết ghi mọi heartbeat vào lịch sử lâu dài nếu chỉ cần thay đổi trạng thái.

## 12. Kịch bản thực hành và kết quả mong đợi

Thực hành trong môi trường thử nghiệm với hai phiên `s-a`, `s-b`, cùng người dùng `42`, TTL 35 giây. Dùng script vòng đời để mở/gia hạn/đóng; dùng script đếm để đọc kết quả.

| Kịch bản | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Một phiên hoạt động | Mở `s-a`, gửi heartbeat trước deadline | Số phiên còn hiệu lực là 1 |
| Hai thiết bị | Mở thêm `s-b` | Số phiên là 2 |
| Đóng một thiết bị | Đóng `s-a` bằng đúng nonce | Người dùng vẫn online nhờ `s-b` |
| Heartbeat đến muộn | Gửi `beat` cho `s-a` sau khi đóng | Bị từ chối, không tạo lại lease |
| Không gửi heartbeat | Dừng `s-b`, đợi quá deadline | Đếm theo score cho kết quả 0, dù member cũ có thể chưa được dọn |
| Sai nonce | Gia hạn hoặc đóng bằng nonce khác | Bị từ chối |
| Mất kết nối Redis | Chặn đường gọi Redis trong adapter thử nghiệm | API trả `UNKNOWN`, không giả thành offline |
| Subscriber ngắt rồi nối lại | Bỏ lỡ thông báo hết hạn | Đọc lại trạng thái hiện tại vẫn xác định được kết quả |
| JVM tạm dừng | Tạo trễ xử lý vượt ngân sách | Có thể hết lease dù socket còn tồn tại; ghi nhận false offline |
| Failover | Thử chuyển primary trong môi trường kiểm thử | Có thể mất bằng chứng gần nhất; đi qua chính sách tái xác nhận |

Nên ghi lại các mốc: bằng chứng client được tạo, gateway nhận, Redis chấp nhận, deadline, lần đọc đầu tiên thấy offline và thời điểm giao diện đổi trạng thái. Những mốc này giúp phân biệt lỗi mạng, backlog, TTL và cache giao diện.

Các chỉ số nên theo dõi gồm phân vị khoảng cách heartbeat được chấp nhận, độ trễ Redis, số lần gia hạn bị từ chối, timeout, hàng đợi, eviction, độ trễ replication và thời gian phát hiện mất kết nối. Khi heartbeat trễ tăng, chỉ tăng TTL sẽ làm lỗi hiển thị bớt rõ nhưng kéo dài cửa sổ báo online sau khi client chết.

## 13. Câu hỏi tự kiểm tra

1. Một người dùng có hai thiết bị; vì sao `DEL presence:user:42` khi một thiết bị logout là sai?
2. Với `H = 10`, `T = 35`, tại sao có thể phải chờ gần 35 giây mới biết một client vừa chết?
3. Vì sao một message `expired` đến trễ không chứng minh `GET` phải tiếp tục thấy khóa sau deadline?
4. Tại sao `ZCARD` có thể lớn hơn số phiên online trong thiết kế deadline?
5. Heartbeat muộn sau `close` bị chặn ở đâu, và vì sao backend vẫn phải ngăn `open` cũ bị phát lại?
6. Khi Redis timeout, cơ sở nào để chọn `UNKNOWN` thay vì `OFFLINE`?
7. Một khóa presence được phục hồi từ snapshot chứng minh điều gì, và còn thiếu bằng chứng gì?
8. Vì sao presence phù hợp với chấm xanh hoặc điều hướng có xác nhận, nhưng không đủ để trao quyền sở hữu độc quyền tài nguyên?

Một triển khai presence đạt yêu cầu khi định nghĩa được bằng chứng, thời hạn và hành vi khi thiếu bằng chứng; quản lý đúng phiên nhiều thiết bị; và đo được độ trễ quan sát trong những điều kiện đã cam kết.