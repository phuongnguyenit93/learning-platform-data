# Xây bảng xếp hạng theo mùa bằng Sorted Set

Trong bài thực hành này, bạn xây bảng xếp hạng điểm tích lũy cho một trò chơi theo mùa. Người chơi nhận điểm qua các sự kiện, giao diện đọc top N hoặc vị trí của một người chơi, còn hệ thống phải ngừng nhận sự kiện mới khi mùa kết thúc.

Sorted Set phù hợp vì mỗi member có một score và Redis duy trì thứ tự. Nhưng một sản phẩm hoàn chỉnh còn cần quy định hòa điểm, retry, thời điểm đóng mùa và lưu giữ dữ liệu. Chỉ có ZINCRBY và ZRANGE chưa giải quyết các quy tắc đó.

Bài gồm một bước làm quen với lệnh, sau đó là mô hình mùa có Lua script để kiểm tra điều kiện và cập nhật mà không bị lệnh khác chen giữa. Ví dụ chạy trên Redis 7.0 trở lên; dùng một Redis lab riêng và redis-cli. Các đoạn Java là phần tích hợp với Lettuce, không yêu cầu framework.

## 1. Hợp đồng cần thực hiện

Chọn các quy tắc sau cho lab:

| Quy tắc | Giá trị của bài |
| --- | --- |
| Điểm | Số nguyên dương được cộng dồn theo sự kiện |
| Người chơi | ID ASCII gồm chữ, số, dấu gạch dưới hoặc gạch ngang |
| Event ID | Duy nhất trong một mùa; retry phải giữ nguyên ID và nội dung |
| Xếp hạng | Điểm cao đứng trước |
| Hòa điểm | Theo thứ tự member đảo chiều mà Redis dùng khi đọc REV |
| Chỉ số Redis | Bắt đầu từ 0 |
| Hạng hiển thị | Chỉ số Redis + 1 |
| Đóng mùa | Không nhận event mới khi CLOSED hoặc đã tới closeAtMs |
| Retry event đã áp dụng | Trả kết quả cũ trong thời hạn receipt còn tồn tại, kể cả mùa vừa đóng |
| Lưu giữ | Đến expiresAtMs cố định; không kéo dài mỗi lần có điểm mới |

Điểm tổng của một người chơi được giới hạn không quá 1.000.000.000.000; mỗi event cộng từ 1 đến 1.000.000 điểm. Đây là giới hạn do bài chọn để dễ kiểm soát, không phải giới hạn nghiệp vụ bắt buộc của Redis.

Không nhận điểm do client trò chơi tự khai rồi coi là đáng tin. Trong sản phẩm, một service được tin cậy cần xác minh event và xác định mùa. Lab giả định bước đó đã được thực hiện.

### Kết quả cuối bài

Bạn cần chứng minh:

- Top N, điểm và hạng đúng, gồm trường hợp hòa điểm.
- Event trùng không cộng điểm lần hai; tái dùng ID với nội dung khác bị từ chối.
- Mùa cũ và mùa mới không dùng chung score.
- Đóng mùa và cập nhật điểm được phân xử trên Redis theo thứ tự thực thi.
- TTL có mốc cuối cố định, không biến thành thời gian sống tính lại từ event cuối.
- Hiểu giới hạn khi mất dữ liệu, eviction hoặc có lỗi sau một phần thao tác.

## 2. Chuẩn bị môi trường và cách chạy lệnh

Dùng Redis lab tại 127.0.0.1:6379 trong các ví dụ. Nếu địa chỉ khác, thay tham số kết nối nhất quán. Với TLS/ACL, thêm tùy chọn đúng môi trường và nhập secret theo cơ chế được cấp; không đưa password vào file bài tập.

Trên PowerShell:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 PING
~~~

Kết quả mong đợi là PONG. Nếu môi trường dùng Cluster, dùng client/CLI có chế độ Cluster và giữ các key liên quan cùng slot. Bài không yêu cầu tạo hoặc thay đổi topology Cluster.

Chuẩn bị một thư mục lab để lưu ba đoạn Lua bên dưới với các tên:

~~~text
init-season.lua
add-score.lua
close-season.lua
~~~

Các file là mã ứng dụng của lab; Redis sẽ nhận nội dung qua SCRIPT LOAD. Không cần chép file vào máy Redis. Các lệnh dữ liệu chỉ dùng namespace của bài; không cần FLUSHDB hoặc FLUSHALL.

Dùng season ID mới khi chạy lại, ví dụ season-lab-001 rồi season-lab-002. Không tái sử dụng ID của một mùa đã kết thúc để tránh trộn lịch sử.

## 3. Bước làm quen: Sorted Set biểu diễn bảng xếp hạng

Chỉ trong phần làm quen, dùng key độc lập:

~~~text
lab:leaderboard:basics
~~~

Chạy trong redis-cli:

~~~text
ZADD lab:leaderboard:basics 120 p01 180 p02 180 p03 90 p04
ZINCRBY lab:leaderboard:basics 80 p01
ZRANGE lab:leaderboard:basics 0 2 REV WITHSCORES
ZREVRANK lab:leaderboard:basics p03
ZSCORE lab:leaderboard:basics p01
ZCARD lab:leaderboard:basics
EXPIRE lab:leaderboard:basics 900
~~~

Kết quả logic:

| Hạng hiển thị | Member | Điểm |
| --- | --- | --- |
| 1 | p01 | 200 |
| 2 | p03 | 180 |
| 3 | p02 | 180 |
| 4 | p04 | 90 |

ZADD tạo/cập nhật score của member; một member không xuất hiện thành hai dòng trong cùng Sorted Set. ZINCRBY cộng vào score và có thể tạo member chưa tồn tại. Xem [ZADD](https://redis.io/docs/latest/commands/zadd/) và [ZINCRBY](https://redis.io/docs/latest/commands/zincrby/).

ZRANGE với REV đọc giảm dần; stop là chỉ số bao gồm trong kết quả, nên 0 đến 2 trả tối đa ba member. Khi score bằng nhau, thứ tự member cũng đảo chiều; với các ID trong ví dụ, p03 đứng trước p02. Xem [ZRANGE](https://redis.io/docs/latest/commands/zrange/).

ZREVRANK p03 trả 1, không phải 2. Nó trả vị trí từ 0 theo thứ tự giảm dần; member không có thì trả nil. Xem [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/).

Phần còn lại không ghi trực tiếp bằng các lệnh trên vào bảng mùa. Mọi cập nhật mùa phải đi qua cổng kiểm tra chung.

## 4. Thiết kế key và vòng đời mùa

Dùng các key sau:

~~~text
leaderboard:{season-lab-001}:meta
leaderboard:{season-lab-001}:scores
leaderboard:{season-lab-001}:event:e001
leaderboard:{season-lab-001}:event:e002
~~~

| Key | Kiểu | Nội dung |
| --- | --- | --- |
| meta | Hash | state, closeAtMs, expiresAtMs |
| scores | Sorted Set | member = playerId, score = tổng điểm |
| event:eventId | String | receipt chứa playerId, delta và score sau khi áp dụng event |

Phần trong ngoặc nhọn là hash tag. Các key của một mùa cùng slot, phục vụ script nhiều key khi dùng Cluster. Không đặt một tag chung cho mọi mùa vì có thể dồn toàn bộ tải vào một slot.

Receipt là bằng chứng event đã được áp dụng trong thời hạn lab. Nó cũng cho phép phát hiện cùng event ID nhưng nội dung khác. Mỗi event một key dễ đọc và có TTL độc lập, nhưng tốn bộ nhớ theo số event chứ không chỉ số người chơi.

### Hai mốc thời gian khác nhau

~~~mermaid
flowchart LR
    A[Khởi tạo mùa] --> B[OPEN nhận event mới]
    B --> C[closeAtMs hoặc đóng thủ công]
    C --> D[Chỉ đọc và nhận diện retry cũ]
    D --> E[expiresAtMs hết lưu giữ]
~~~

Trong lab:

~~~text
closeAtMs   = thời gian Redis khi khởi tạo + 15 phút
expiresAtMs = closeAtMs + 1 giờ
~~~

TTL phục vụ dọn dữ liệu, không phải cơ chế duy nhất để chặn ghi. Nếu scores tự hết hạn nhưng một service còn ZINCRBY trực tiếp, key có thể được tạo lại. Script phải kiểm tra meta và hạn nhận điểm trước.

TIME trả thời gian server gồm giây và phần microsecond. Script chuyển thành mili giây để dùng cùng các mốc. Xem [TIME](https://redis.io/docs/latest/commands/time/).

## 5. Khởi tạo mùa với thời hạn cố định

Lưu nội dung sau thành init-season.lua:

~~~lua
-- KEYS[1] = meta
-- KEYS[2] = scores
-- ARGV[1] = durationMs
-- ARGV[2] = retentionMs

if #KEYS ~= 2 or #ARGV ~= 2 then
    return redis.error_reply('BAD_ARGUMENT_COUNT')
end

local duration = tonumber(ARGV[1])
local retention = tonumber(ARGV[2])

if not duration or duration ~= math.floor(duration)
   or duration < 1000 or duration > 31536000000 then
    return redis.error_reply('BAD_DURATION')
end

if not retention or retention ~= math.floor(retention)
   or retention < 1000 or retention > 31536000000 then
    return redis.error_reply('BAD_RETENTION')
end

if redis.call('EXISTS', KEYS[1]) ~= 0 then
    return redis.error_reply('SEASON_EXISTS')
end

if redis.call('EXISTS', KEYS[2]) ~= 0 then
    return redis.error_reply('SCORES_ALREADY_EXIST')
end

local t = redis.call('TIME')
local now = tonumber(t[1]) * 1000
          + math.floor(tonumber(t[2]) / 1000)
local closeAt = now + duration
local expiresAt = closeAt + retention

redis.call('HSET', KEYS[1],
    'state', 'OPEN',
    'closeAtMs', string.format('%.0f', closeAt),
    'expiresAtMs', string.format('%.0f', expiresAt))
redis.call('PEXPIREAT', KEYS[1], expiresAt)

return {
    'CREATED',
    string.format('%.0f', closeAt),
    string.format('%.0f', expiresAt)
}
~~~

Mùa rỗng chưa có key scores là bình thường. Không tạo một người chơi giả chỉ để key tồn tại. Script cập nhật đầu tiên sẽ tạo Sorted Set và đặt cùng expiresAtMs.

PEXPIREAT đặt thời điểm hết hạn tuyệt đối theo Unix timestamp mili giây. Dùng cùng mốc cho meta, scores và receipt giúp event mới không kéo dài thời gian lưu mùa. Xem [PEXPIREAT](https://redis.io/docs/latest/commands/pexpireat/).

Mã không cho phép khởi tạo lại khi meta hoặc scores đã tồn tại. Trong lab, season ID phải mới; trong sản phẩm cần danh mục mùa bền để không tái sử dụng ID sau khi mọi key Redis của mùa cũ đã hết hạn.

## 6. Cập nhật điểm và receipt trong một script

### Vì sao không tách thành ba lời gọi ở Java?

Luồng sau có thể cộng trùng:

~~~text
GET receipt       -> chưa có
ZINCRBY scores    -> đã cộng điểm
SET receipt       -> chưa chạy vì client mất kết nối
retry event       -> lại thấy chưa có receipt
~~~

Ngoài ra, kiểm tra state rồi cộng bằng hai lời gọi riêng có thể bị thao tác đóng mùa chen giữa. Cần đặt kiểm tra và cập nhật vào một đơn vị thực thi không bị lệnh khác chen.

Redis thực thi Lua script nguyên tử đối với các lệnh khác, nhưng script phải ngắn và có công việc giới hạn. Đây không phải transaction có rollback cho mọi lỗi. Xem [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

### Script add-score.lua

~~~lua
-- KEYS[1] = meta
-- KEYS[2] = scores
-- KEYS[3] = receipt của eventId
-- ARGV[1] = playerId
-- ARGV[2] = delta, chuỗi số nguyên dương

if #KEYS ~= 3 or #ARGV ~= 2 then
    return redis.error_reply('BAD_ARGUMENT_COUNT')
end

local player = ARGV[1]
local deltaText = ARGV[2]

if #player < 1 or #player > 64
   or not string.match(player, '^[A-Za-z0-9_-]+$') then
    return redis.error_reply('BAD_PLAYER')
end

if not string.match(deltaText, '^%d+$') then
    return redis.error_reply('BAD_DELTA')
end

local delta = tonumber(deltaText)
if not delta or delta < 1 or delta > 1000000
   or delta ~= math.floor(delta) then
    return redis.error_reply('BAD_DELTA')
end

local metaType = redis.call('TYPE', KEYS[1]).ok
local scoreType = redis.call('TYPE', KEYS[2]).ok
local receiptType = redis.call('TYPE', KEYS[3]).ok

if metaType == 'none' then
    return redis.error_reply('UNKNOWN_OR_EXPIRED_SEASON')
end
if metaType ~= 'hash' then
    return redis.error_reply('BAD_META_TYPE')
end
if scoreType ~= 'none' and scoreType ~= 'zset' then
    return redis.error_reply('BAD_SCORES_TYPE')
end
if receiptType ~= 'none' and receiptType ~= 'string' then
    return redis.error_reply('BAD_RECEIPT_TYPE')
end

local meta = redis.call('HMGET', KEYS[1],
    'state', 'closeAtMs', 'expiresAtMs')
local state = meta[1]
local closeAt = tonumber(meta[2])
local expiresAt = tonumber(meta[3])

if not closeAt or not expiresAt
   or closeAt ~= math.floor(closeAt)
   or expiresAt ~= math.floor(expiresAt)
   or expiresAt <= closeAt then
    return redis.error_reply('BAD_META')
end

local deltaCanonical = string.format('%.0f', delta)
local prefix = player .. '|' .. deltaCanonical .. '|'
local receipt = redis.call('GET', KEYS[3])

-- Kiểm tra retry trước khi từ chối mùa đã đóng.
if receipt then
    if string.sub(receipt, 1, #prefix) ~= prefix then
        return redis.error_reply('EVENT_CONFLICT')
    end
    local originalScore = string.sub(receipt, #prefix + 1)
    return {'DUPLICATE', originalScore}
end

local t = redis.call('TIME')
local now = tonumber(t[1]) * 1000
          + math.floor(tonumber(t[2]) / 1000)

if state ~= 'OPEN' or now >= closeAt then
    return redis.error_reply('SEASON_CLOSED')
end

local currentText = redis.call('ZSCORE', KEYS[2], player)
local current = 0
if currentText then
    current = tonumber(currentText)
    if not current or current < 0
       or current ~= math.floor(current)
       or current > 1000000000000 then
        return redis.error_reply('BAD_EXISTING_SCORE')
    end
end

local nextScore = current + delta
if nextScore > 1000000000000 then
    return redis.error_reply('SCORE_LIMIT')
end

-- Các kiểm tra dữ liệu dự kiến hoàn tất trước lệnh ghi đầu tiên.
redis.call('ZINCRBY', KEYS[2], delta, player)
local scoreCanonical = string.format('%.0f', nextScore)

redis.call('SET', KEYS[3],
    prefix .. scoreCanonical, 'PXAT', expiresAt)
redis.call('PEXPIREAT', KEYS[2], expiresAt)

return {'APPLIED', scoreCanonical}
~~~

Receipt chứa điểm sau event đó, không phải điểm hiện tại của người chơi. Nếu e001 đưa p01 lên 120 rồi e005 đưa lên 200, retry e001 trả DUPLICATE và 120, trong khi ZSCORE hiện tại vẫn là 200.

Các key và player/event ID phải do service tạo theo hợp đồng. Event ID cũng nên được kiểm tra độ dài và bộ ký tự tại service, ví dụ cùng quy tắc ASCII như player ID. Không nhận một đường dẫn receipt tùy ý từ người dùng.

### Giới hạn cần ghi vào thiết kế

Script chống hai lần áp dụng cùng receipt trong điều kiện thực thi bình thường, khi receipt còn nguyên và mọi đường ghi tuân thủ script. Nó không chứng minh exactly-once qua mọi lỗi hạ tầng.

Lỗi runtime sau một lệnh ghi không tự rollback phần đã chạy. Vì vậy mã kiểm tra kiểu và dữ liệu trước khi ghi; vẫn cần giám sát lỗi tài nguyên và lưu event ở nguồn bền nếu phải đối soát sau crash/failover. Redis cũng không cung cấp rollback như cơ sở dữ liệu quan hệ cho nhóm lệnh lỗi. Xem [Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

Nếu receipt bị eviction hoặc bị xóa trong khi scores còn, retry có thể cộng lại. Production cần chính sách lưu giữ phù hợp cho dữ liệu chống trùng, persistence/replication đáp ứng yêu cầu và nguồn event có thể đối soát. Không quảng bá lab này thành hệ thống thưởng tiền đã có bảo đảm tuyệt đối.

## 7. Đóng mùa mà không làm mất TTL

Lưu close-season.lua:

~~~lua
-- KEYS[1] = meta

if #KEYS ~= 1 or #ARGV ~= 0 then
    return redis.error_reply('BAD_ARGUMENT_COUNT')
end

if redis.call('TYPE', KEYS[1]).ok ~= 'hash' then
    return redis.error_reply('UNKNOWN_OR_INVALID_SEASON')
end

local state = redis.call('HGET', KEYS[1], 'state')
if state == 'CLOSED' then
    return {'ALREADY_CLOSED'}
end
if state ~= 'OPEN' then
    return redis.error_reply('BAD_STATE')
end

redis.call('HSET', KEYS[1], 'state', 'CLOSED')
return {'CLOSED'}
~~~

HSET đổi field state của Hash hiện có, giữ thời hạn key. Không dùng SET để thay toàn bộ meta bằng một String; làm vậy vừa sai kiểu vừa có thể thay đổi TTL theo cách không mong muốn.

Nếu add-score chạy trước thao tác đóng và đủ điều kiện thời gian, event được nhận. Nếu thao tác đóng chạy trước, event mới bị từ chối. Mốc quyết định ở đây là thứ tự thực thi và thời gian Redis kiểm tra, không phải thời điểm client bắt đầu HTTP request.

Deadline và state là hai lớp kiểm tra. Dù tác vụ quản trị chưa đổi state sang CLOSED, event mới vẫn bị từ chối khi now đạt closeAtMs.

## 8. Nạp script và tạo mùa lab

Trong PowerShell, ở thư mục có ba file Lua:

~~~powershell
$initSha = (Get-Content -LiteralPath .\init-season.lua -Raw | redis-cli -h 127.0.0.1 -p 6379 --raw -x SCRIPT LOAD).Trim()
$addSha = (Get-Content -LiteralPath .\add-score.lua -Raw | redis-cli -h 127.0.0.1 -p 6379 --raw -x SCRIPT LOAD).Trim()
$closeSha = (Get-Content -LiteralPath .\close-season.lua -Raw | redis-cli -h 127.0.0.1 -p 6379 --raw -x SCRIPT LOAD).Trim()

if ($initSha -notmatch '^[0-9a-f]{40}$' -or $addSha -notmatch '^[0-9a-f]{40}$' -or $closeSha -notmatch '^[0-9a-f]{40}$') {
    throw 'Không nhận được SHA script hợp lệ; kiểm tra kết nối và quyền.'
}

$seasonId = 'season-lab-001'
$metaKey = 'leaderboard:{' + $seasonId + '}:meta'
$scoreKey = 'leaderboard:{' + $seasonId + '}:scores'
$eventPrefix = 'leaderboard:{' + $seasonId + '}:event:'

redis-cli -h 127.0.0.1 -p 6379 EVALSHA $initSha 2 $metaKey $scoreKey 900000 3600000
~~~

Kết quả gồm CREATED, closeAtMs và expiresAtMs. Đọc lại metadata:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 HGETALL $metaKey
redis-cli -h 127.0.0.1 -p 6379 PTTL $metaKey
redis-cli -h 127.0.0.1 -p 6379 EXISTS $scoreKey
~~~

EXISTS scores đang là 0 vì chưa có người chơi. Đây không phải lỗi khởi tạo.

SCRIPT LOAD/EVALSHA liên quan script cache của server. Cache có thể không còn sau thay đổi tài nguyên hoặc failover; ứng dụng cần xử lý NOSCRIPT bằng cách nạp/chạy lại nội dung theo cơ chế client. SHA tồn tại trên một node không tự chứng minh mọi node khác đã có script.

## 9. Áp dụng bộ event chuẩn

Chạy trước khi hết 15 phút; nếu đã quá hạn, tạo season ID mới thay vì sửa deadline của mùa cũ.

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e001') p01 120
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e002') p02 180
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e003') p03 180
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e004') p04 90
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e005') p01 80
~~~

Mỗi lần đầu trả APPLIED cùng điểm sau event. Điểm cuối:

~~~text
p01 = 200
p02 = 180
p03 = 180
p04 = 90
~~~

Kiểm tra:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 ZRANGE $scoreKey 0 -1 REV WITHSCORES
redis-cli -h 127.0.0.1 -p 6379 ZCARD $scoreKey
redis-cli -h 127.0.0.1 -p 6379 ZREVRANK $scoreKey p03
redis-cli -h 127.0.0.1 -p 6379 ZSCORE $scoreKey p01
~~~

Kỳ vọng bốn người chơi, p03 có index 1 và p01 có 200 điểm.

### Thử retry và xung đột ID

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e001') p01 120
redis-cli -h 127.0.0.1 -p 6379 ZSCORE $scoreKey p01
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e001') p01 121
redis-cli -h 127.0.0.1 -p 6379 ZSCORE $scoreKey p01
~~~

Lần retry trả DUPLICATE, 120; score hiện tại vẫn 200. Lần đổi delta trả EVENT_CONFLICT; score vẫn 200. Event ID không phải một khóa tùy chọn có thể phát sinh lại cho mỗi lần retry.

## 10. Top N, phân trang và vùng quanh người chơi

### 10.1. Top N

~~~text
ZRANGE leaderboard:{season-lab-001}:scores 0 2 REV WITHSCORES
~~~

Với K phần tử, stop là K - 1. API cần kiểm tra K dương và đặt giới hạn tối đa, ví dụ lab chỉ cho 1 đến 100. Không cho người dùng yêu cầu top hàng triệu member trong một response.

### 10.2. Phân trang theo rank

~~~text
Trang 1, size 2: ZRANGE scores 0 1 REV WITHSCORES
Trang 2, size 2: ZRANGE scores 2 3 REV WITHSCORES
~~~

Các dòng trên là ký hiệu; thay scores bằng key đầy đủ. Offset được tính bằng pageIndex nhân pageSize, với pageIndex từ 0. Kiểm tra tràn số và giới hạn kích thước ở tầng API.

Khi điểm thay đổi giữa hai request, người chơi có thể di chuyển vị trí làm kết quả lặp hoặc bỏ qua. Phân trang theo index ở bảng đang biến động không cung cấp snapshot xuyên request. Với bảng mùa đã đóng và không còn đường ghi khác, kết quả ổn định hơn.

### 10.3. Vị trí và vùng lân cận

Đầu tiên lấy ZREVRANK của người chơi. Với index r và bán kính d:

~~~text
start = max(0, r - d)
stop  = r + d
ZRANGE scores start stop REV WITHSCORES
~~~

Đây là tối đa 2d + 1 người, ít hơn gần đầu/cuối. Nếu ZREVRANK trả nil, trả trạng thái “chưa có điểm trong mùa”, không biến nil thành rank 1.

Nếu rank và range được lấy qua hai lời gọi riêng, dữ liệu có thể đổi ở giữa. Khi response cần nhất quán trong một lần đọc, đặt hai thao tác vào một script đọc ngắn hoặc chấp nhận rõ snapshot yếu của giao diện live.

### 10.4. Hạng đồng điểm theo kiểu thi đấu là yêu cầu khác

Lab dùng vị trí thứ tự duy nhất. Nếu sản phẩm muốn hai người 180 điểm cùng hạng 2, có thể tính:

~~~text
competitionRank = 1 + số người có score lớn hơn score hiện tại
~~~

Ví dụ với score 180, dùng khoảng mở ở cận dưới:

~~~text
ZCOUNT leaderboard:{season-lab-001}:scores (180 +inf
~~~

Kết quả là 1, nên hạng thi đấu là 2. Nhưng thứ tự danh sách vẫn cần quy tắc hòa điểm. Không dùng cùng một trường rank để lúc thì biểu thị vị trí duy nhất, lúc thì biểu thị hạng thi đấu.

Nếu muốn “người đạt điểm trước đứng trước”, dữ liệu hiện tại chưa đủ. Cần thời điểm tie-break và một thiết kế thứ tự riêng; không tự cộng một phần thập phân tùy ý vào score rồi bỏ qua độ chính xác.

## 11. Đóng mùa, đọc kết quả và tạo mùa tiếp theo

Đóng sớm mùa hiện tại:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $closeSha 1 $metaKey
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e006') p04 1000
redis-cli -h 127.0.0.1 -p 6379 ZSCORE $scoreKey p04
~~~

Event mới e006 bị SEASON_CLOSED; p04 vẫn 90. Thử lại e001 với đúng nội dung vẫn có thể trả DUPLICATE trong thời hạn receipt còn.

Gọi close script lần hai trả ALREADY_CLOSED. Đóng mùa không xóa bảng xếp hạng và không đẩy expiresAtMs ra xa hơn.

Tạo mùa mới bằng ID khác:

~~~powershell
$nextSeasonId = 'season-lab-002'
$nextMetaKey = 'leaderboard:{' + $nextSeasonId + '}:meta'
$nextScoreKey = 'leaderboard:{' + $nextSeasonId + '}:scores'

redis-cli -h 127.0.0.1 -p 6379 EVALSHA $initSha 2 $nextMetaKey $nextScoreKey 900000 3600000
redis-cli -h 127.0.0.1 -p 6379 ZCARD $nextScoreKey
redis-cli -h 127.0.0.1 -p 6379 ZCARD $scoreKey
~~~

Mùa mới có 0 người, mùa cũ vẫn có 4 người. Không đổi tên key cũ thành key mùa mới để “reset” vì sẽ mang theo dữ liệu và làm mờ lịch sử.

Danh mục mùa hiện hành, kết quả trao thưởng và lịch sử cần lưu dài có thể thuộc một hệ thống bền khác. TTL của bảng live không phải kho lưu trữ kết quả vĩnh viễn.

## 12. Xác minh TTL và deadline riêng biệt

Đọc mốc tuyệt đối và TTL:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 HGET $metaKey expiresAtMs
redis-cli -h 127.0.0.1 -p 6379 PTTL $metaKey
redis-cli -h 127.0.0.1 -p 6379 PTTL $scoreKey
redis-cli -h 127.0.0.1 -p 6379 PTTL ($eventPrefix + 'e001')
~~~

Các TTL không cần bằng nhau từng mili giây vì các lệnh chạy ở các thời điểm khác nhau. Chúng cần cùng trỏ tới một deadline lưu giữ, trong sai số thời gian quan sát. Một retry không được làm TTL tăng trở lại thành “một giờ từ bây giờ”.

Để thử deadline nhanh, tạo season ID mới với duration 3000 ms và retention 60000 ms. Áp dụng một event trước hạn, đợi vượt closeAtMs rồi thử event mới. Không sửa đồng hồ hoặc cập nhật closeAtMs của mùa đang dùng để giả lập.

Kết quả cần có:

- Sau closeAtMs, event mới bị từ chối dù field state có thể vẫn là OPEN.
- Trong retention, vẫn đọc được kết quả đã có.
- Sau expiresAtMs, mùa không còn được coi là mùa rỗng đang mở; thao tác cập nhật trả UNKNOWN_OR_EXPIRED_SEASON.
- Việc đọc scores không tồn tại không đủ phân biệt mùa rỗng với mùa không hợp lệ; API cần tham chiếu meta hoặc danh mục mùa.

## 13. Tích hợp Java bằng Lettuce

Phần quan trọng là service tạo key, giữ event ID ổn định và truyền mọi key vào KEYS. Không ghép key tùy ý trong Lua từ dữ liệu người dùng.

Ví dụ phần gọi script, giả sử RedisCommands đã được tạo theo vòng đời ứng dụng:

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;

public final class SeasonalLeaderboard {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final RedisCommands<String, String> commands;
    private final String addScoreLua;

    public SeasonalLeaderboard(
            RedisCommands<String, String> commands,
            String addScoreLua) {
        this.commands = Objects.requireNonNull(commands);
        this.addScoreLua = Objects.requireNonNull(addScoreLua);
    }

    public record ApplyResult(String status, long scoreAfterEvent) {}

    public ApplyResult add(String seasonId, String eventId,
                           String playerId, long delta) {
        requireId(seasonId);
        requireId(eventId);
        requireId(playerId);

        if (delta < 1 || delta > 1_000_000) {
            throw new IllegalArgumentException("Invalid delta");
        }

        String prefix = "leaderboard:{" + seasonId + "}:";

        List<Object> result = commands.eval(
                addScoreLua,
                ScriptOutputType.MULTI,
                new String[] {
                        prefix + "meta",
                        prefix + "scores",
                        prefix + "event:" + eventId
                },
                playerId,
                Long.toString(delta));

        String status = result.get(0).toString();
        long score = Long.parseLong(result.get(1).toString());
        return new ApplyResult(status, score);
    }

    private static void requireId(String value) {
        if (value == null || !ID.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid ID");
        }
    }
}
~~~

Ví dụ dùng EVAL với nội dung để đơn giản hóa lab. Trong dịch vụ thật, có thể dùng cơ chế cache script của client hoặc EVALSHA cùng xử lý NOSCRIPT; không bỏ qua lỗi tải script.

Dùng RedisClient với endpoint standalone hoặc RedisClusterClient khi môi trường là Cluster. Với Cluster, loại API connection/commands cần tương ứng; logic key và script vẫn phải giữ cùng slot. Không chỉ đổi hostname rồi tiếp tục dùng kiểu client sai.

### Retry ở ranh giới ứng dụng

Nếu timeout sau khi gửi script, kết quả có thể đã áp dụng. Lần thử lại phải dùng cùng seasonId, eventId, playerId và delta. Không tạo eventId mới trong catch block.

EVENT_CONFLICT và SEASON_CLOSED là kết quả nghiệp vụ/cấu hình cần xử lý rõ, không retry vô hạn. Lỗi kết nối có thể retry theo deadline và số lần giới hạn, với những giới hạn bảo toàn receipt đã nêu.

Không tạo client mới trong mỗi add. Đóng connection/client theo vòng đời ứng dụng; secret/TLS và timeout cần cấu hình theo môi trường. Không cung cấp credential Redis cho client trò chơi để nó gọi ZINCRBY vượt qua cổng kiểm tra mùa.

## 14. Kiểm chứng đồng thời và các trường hợp âm

Thực hiện trên một season mới đang OPEN, chưa gần deadline. Với mỗi phép thử, dùng ID event riêng và ghi cả status lẫn score cuối.

| Phép thử | Kết quả mong đợi trong điều kiện lab |
| --- | --- |
| 100 event khác ID, mỗi event +1 cho p05 | Score p05 bằng 100 |
| 100 lời gọi cùng một event +1 cho p06 | Một APPLIED, các lần còn lại DUPLICATE; score bằng 1 |
| Cùng event ID, đổi player hoặc delta | EVENT_CONFLICT, không đổi score |
| delta 0, âm, thập phân hoặc quá giới hạn | Bị từ chối trước ghi |
| Player ID có dấu ngoặc hoặc ký tự ngoài hợp đồng | Bị từ chối |
| Meta không có | UNKNOWN_OR_EXPIRED_SEASON, không tạo scores |
| Key scores sai kiểu trong season fixture riêng | BAD_SCORES_TYPE, không tạo receipt |
| Đóng mùa đồng thời với event mới | Event được nhận trước điểm đóng hoặc bị từ chối; không nhận event mới sau cổng đóng |
| Retry event đã nhận sau khi đóng | DUPLICATE với score sau event cũ |
| Mùa thứ hai | Không kế thừa score mùa thứ nhất |

Khi thử đồng thời, dùng executor có số worker giới hạn và chờ mọi Future hoàn tất. Đừng khởi tạo hàng nghìn connection để mô phỏng hàng nghìn event. Phân biệt số request đồng thời với số client/connection.

Đối với thử sai kiểu, chỉ tạo key trong một season fixture mới. Không làm hỏng scores của mùa chính rồi quên khôi phục. Thử lỗi nhằm chứng minh các kiểm tra trước ghi, không nhằm khẳng định script rollback được mọi lỗi bất ngờ.

Một bài kiểm chứng tốt cần kiểm tra dữ liệu cuối, không chỉ đếm response APPLIED. Nếu client timeout, response có thể thiếu trong khi score đã đổi; đọc receipt và đối chiếu nguồn event trước khi kết luận.

## 15. Độ chính xác, hiệu năng và quy mô

### Số nguyên trong score double

Sorted Set dùng score dạng double. Các số nguyên trong khoảng chính xác của IEEE 754 cần được tôn trọng; không ghép timestamp lớn với điểm bằng phép nhân tùy ý rồi giả định mọi số vẫn phân biệt được. Bài đặt giới hạn tổng 10^12 để ở xa giới hạn số nguyên chính xác 2^53. Tài liệu [ZADD về score](https://redis.io/docs/latest/commands/zadd/) mô tả phạm vi chính xác liên quan.

Nếu cần điểm thập phân, chọn đơn vị nguyên như phần trăm điểm và quy định scale ở API. Chuyển đổi phải nhất quán; không parse chuỗi theo locale rồi tạo score khác nhau giữa các service.

### Công việc đọc và ghi

ZINCRBY và tra rank có chi phí theo log số member; đọc range còn phụ thuộc số phần tử trả về. Giới hạn top/page giúp giới hạn output. Đừng đọc toàn bộ bảng cho mỗi request rồi sắp xếp lại trong Java.

Receipt có thể là phần tốn bộ nhớ lớn nhất nếu số event cao hơn nhiều số người chơi. Ước tính theo số event trong cửa sổ lưu giữ, kích thước key/value và overhead, không chỉ theo số member trong scores.

Một mùa nằm trong một hash slot để cập nhật nguyên tử nhiều key. Vì vậy một mùa cực nóng có thể trở thành giới hạn dù Cluster có nhiều shard. Phân chia bảng theo khu vực/hạng đấu là thay đổi sản phẩm cần định nghĩa cách tổng hợp, không phải tối ưu trong suốt cho một bảng toàn cầu.

### Trao thưởng và snapshot cuối

Đóng cổng ghi giúp bảng ổn định nếu không có đường ghi khác. Việc đọc top rồi gọi hệ thống trao thưởng vẫn là hai hệ thống, không trở thành một transaction chỉ vì leaderboard nằm trong Redis.

Lưu kết quả cuối và ID đợt trao thưởng ở nguồn bền; thực hiện trao thưởng với khả năng chống trùng và đối soát phù hợp. Không xóa bảng hoặc receipt ngay khi vừa bắt đầu phát thưởng.

## 16. Dọn lab và đầu ra cần nộp

Để các key tự hết hạn theo TTL nếu không cần dọn sớm. Nếu dọn thủ công, chỉ dùng danh sách key chính xác của season fixture do bạn tạo; không quét/xóa toàn bộ Redis dùng chung và không dùng FLUSHDB.

Phần basics có TTL 900 giây riêng. Những file Lua và báo cáo lab là tài liệu học tập, giữ lại để tái hiện kết quả.

Đầu ra của bài:

1. Sơ đồ key và giải thích hash tag theo mùa.
2. Ba script cùng hợp đồng đầu vào/đầu ra.
3. Bảng top cuối của bộ event chuẩn.
4. Bằng chứng retry, conflict, đóng mùa và tách mùa mới.
5. Kết quả kiểm tra TTL cùng deadline tuyệt đối.
6. Kết quả thử đồng thời và các trường hợp âm.
7. Một đoạn mô tả rõ giới hạn dữ liệu khi receipt bị mất hoặc failover mất ghi.
8. Thiết kế nếu muốn đổi tie-break sang “đạt điểm trước thắng”.

Các câu hỏi tự kiểm tra:

- Vì sao dùng ZADD với tổng điểm khác dùng ZINCRBY với delta?
- p02 và p03 cùng 180 điểm nhưng hạng hiển thị trong lab khác nhau vì đâu?
- Vì sao cần kiểm tra receipt trước khi từ chối mùa đã đóng?
- Một receipt trả score 120 trong khi ZSCORE đang là 200 có phải lỗi không?
- Vì sao đặt EXPIRE một giờ sau mỗi event không đáp ứng thời hạn lưu mùa cố định?
- Khi key scores chưa tồn tại, làm sao phân biệt mùa rỗng với mùa đã hết hạn?
- Lua nguyên tử khác rollback và exactly-once qua lỗi hạ tầng ở điểm nào?
- Tại sao thêm nhiều shard không tự chia tải của một mùa đang cùng hash tag?

Bảng xếp hạng hoàn chỉnh là sự kết hợp giữa Sorted Set và một hợp đồng cập nhật rõ ràng. Khi điểm, thứ tự, retry, deadline và lưu giữ được kiểm chứng cùng nhau, kết quả mới có thể được dùng nhất quán qua nhiều mùa.
