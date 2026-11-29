# Bảng xếp hạng, lịch tác vụ và cửa sổ thời gian với Redis Sorted Set

Redis **Sorted Set** (còn gọi là ZSET) lưu các **member không trùng nhau**, mỗi member gắn với một **score kiểu số thực**. Redis duy trì thứ tự theo score, vì vậy Sorted Set thích hợp cho ba bài toán rất thường gặp:

1. **Bảng xếp hạng (leaderboard):** score là điểm của người chơi hoặc chỉ số thành tích.
2. **Lịch tác vụ (scheduler):** score là thời điểm sớm nhất được phép thực thi tác vụ.
3. **Cửa sổ thời gian (sliding time window):** score là timestamp của sự kiện để đếm hoặc loại sự kiện ngoài khoảng thời gian quan tâm.

Cùng một cấu trúc dữ liệu có thể phục vụ những truy vấn rất khác nhau. Điều quyết định thiết kế đúng là **ý nghĩa của score**, **tính duy nhất của member**, **thứ tự khi score bằng nhau**, giới hạn bộ nhớ và cách nhiều worker cập nhật dữ liệu.

Bài thuộc chương **Sorted Set** trong mô-đun Redis, kết nối kiến thức về String/Hash/Set/List/Streams, TTL, thiết kế khóa, cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Các ví dụ dùng Redis OSS standalone để minh họa; khi chuyển sang Redis Cluster phải chú ý đến phạm vi hash slot của từng key và các thao tác nhiều key.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích member, score, rank, score range và thứ tự sắp xếp trong Redis Sorted Set.
- Xây bảng xếp hạng bằng `ZADD`, `ZINCRBY`, `ZRANGE`, `ZREVRANK` và `ZSCORE`.
- Thiết kế lịch tác vụ bằng timestamp và phân biệt **đến hạn** với **có điểm số nhỏ nhất**.
- Giải thích rủi ro khi nhiều worker cùng lấy tác vụ và cách gộp kiểm tra–claim vào một thao tác nguyên tử.
- Duy trì dữ liệu trong cửa sổ thời gian trượt bằng `ZADD`, `ZREMRANGEBYSCORE`, `ZCOUNT` hoặc `ZCARD`.
- Phân biệt giới hạn theo số phần tử, TTL cả key và retention theo từng member.
- Ước lượng chi phí O(log N), lượng dữ liệu trả về, áp lực RAM và ràng buộc Redis Cluster.
- Chọn Sorted Set, Set, List, Streams hay cơ sở dữ liệu khác theo yêu cầu nghiệp vụ.

## 2. Mô hình cốt lõi: member duy nhất và score có thứ tự

Một Sorted Set có dạng:

```text
Key: leaderboard:weekly:shop42

Member       Score
------------------
alice         100
bob           160
linh          160
mai            90
an            120
```

**Member** là định danh duy nhất trong một Sorted Set. Nếu gọi `ZADD` lần nữa với cùng member, Redis thường **cập nhật score hiện có**, không tạo thêm bản ghi trùng member. Score là số có thể so sánh được, được lưu dưới dạng số thực double-precision.

Về thứ tự:

- Mặc định Redis sắp **score từ thấp đến cao**.
- Khi score bằng nhau, Redis dùng **thứ tự từ điển theo chuỗi byte của member** để xác định thứ tự, không dựa vào thời điểm thêm vào.
- Thứ tự đảo ngược dùng cho bảng xếp hạng điểm cao nhất trước.
- **Rank bắt đầu từ 0**; rank 0 theo thứ tự giảm dần nghĩa là đứng đầu bảng.

```mermaid
flowchart LR
    Input["ZADD member + score"] --> Zset["Sorted Set<br/>member duy nhất / score có thứ tự"]
    Zset --> Rank["Leaderboard<br/>rank theo điểm"]
    Zset --> Schedule["Scheduler<br/>due time theo score"]
    Zset --> Window["Time window<br/>lọc theo timestamp"]
```

Một cách diễn giải quan trọng là Sorted Set **không có schema cho score**. Redis không biết một số là điểm, Unix timestamp hay ưu tiên công việc; chính ứng dụng xác định ý nghĩa và đơn vị.

### 2.1. Lệnh nền tảng và ý nghĩa

| Lệnh | Tác dụng | Phạm vi kết quả |
| --- | --- | --- |
| `ZADD key score member` | Thêm member hoặc cập nhật score | Số member mới được thêm |
| `ZINCRBY key increment member` | Cộng vào score; tạo member nếu chưa có | Score mới |
| `ZSCORE key member` | Lấy score của một member | Score hoặc nil |
| `ZRANGE key 0 9 REV WITHSCORES` | Lấy 10 member có điểm cao nhất | Member cùng score |
| `ZRANK key member` | Rank theo điểm tăng dần | Rank 0-based hoặc nil |
| `ZREVRANK key member` | Rank theo điểm giảm dần | Rank 0-based hoặc nil |
| `ZCARD key` | Đếm số member | Một số nguyên |
| `ZCOUNT key min max` | Đếm member có score trong khoảng | Một số nguyên |
| `ZREM key member` | Xóa member | Số member bị xóa |
| `ZREMRANGEBYSCORE key min max` | Xóa các member trong khoảng score | Số member bị xóa |
| `ZPOPMIN key [count]` | Lấy và xóa member có score nhỏ nhất | Member và score |
| `ZSCAN key cursor` | Duyệt tăng dần member và score | Cursor và các cặp member-score |

Cú pháp `ZRANGE ... REV`, `ZRANGE ... BYSCORE` sử dụng ở bài này có trên Redis 6.2 trở lên. Các phiên bản cũ có lệnh như `ZREVRANGE` hoặc `ZRANGEBYSCORE`, nhưng nên kiểm tra phiên bản thực tế trước khi sao chép lệnh.

## 3. Ứng dụng thứ nhất: bảng xếp hạng (leaderboard)

### 3.1. Tạo bảng điểm và lấy top N

Trên Redis dành riêng cho thực hành:

```bash
redis-cli ZADD demo:zset:leaderboard 100 alice 160 bob 160 linh 90 mai 120 an
redis-cli ZCARD demo:zset:leaderboard
redis-cli ZRANGE demo:zset:leaderboard 0 4 REV WITHSCORES
```

Giả sử key mới, `ZADD` trả `5`, `ZCARD` là `5`. Thứ tự từ điểm cao xuống thấp là:

```text
1. linh    160
2. bob     160
3. an      120
4. alice   100
5. mai      90
```

Lưu ý `linh` và `bob` có cùng điểm. Trong thứ tự **tăng dần** của Redis, `bob` đứng trước `linh` theo thứ tự từ điển; khi dùng `REV`, thứ tự cặp bằng điểm đảo lại thành `linh` trước `bob`. Nếu sản phẩm muốn đồng hạng thực sự, Redis rank thuần túy không tự tạo cùng một vị trí cho hai member có score bằng nhau.

### 3.2. Cập nhật điểm

```bash
redis-cli ZINCRBY demo:zset:leaderboard 70 alice
redis-cli ZSCORE demo:zset:leaderboard alice
redis-cli ZREVRANK demo:zset:leaderboard alice
redis-cli ZRANGE demo:zset:leaderboard 0 2 REV WITHSCORES
```

Nếu trước đó `alice` được 100, sau `ZINCRBY ... 70` điểm là `170` và Alice đứng đầu (rank `0`). `ZINCRBY` cập nhật điểm trong **một lệnh nguyên tử**, an toàn hơn cách `ZSCORE` rồi tự cộng và `ZADD` từ nhiều client.

Lệnh `ZADD` cũng dùng để cập nhật trực tiếp một score được tính lại bởi hệ thống:

```bash
redis-cli ZADD demo:zset:leaderboard 175 alice
redis-cli ZSCORE demo:zset:leaderboard alice
```

Nếu member đã tồn tại, `ZADD` mặc định cập nhật score và **trả 0** vì không có member mới. Có thể dùng tùy chọn `CH` khi muốn số lượng member được thêm **hoặc thay đổi score**; các tùy chọn `NX`, `XX`, `GT`, `LT` giúp kiểm soát điều kiện cập nhật theo phiên bản Redis hỗ trợ.

### 3.3. Tìm vị trí người chơi và lấy một đoạn rank

```bash
redis-cli ZREVRANK demo:zset:leaderboard bob
redis-cli ZRANK demo:zset:leaderboard bob
redis-cli ZSCORE demo:zset:leaderboard bob
redis-cli ZRANGE demo:zset:leaderboard 1 3 REV WITHSCORES
```

- `ZREVRANK`: đứng thứ mấy nếu tính điểm **giảm dần**, bắt đầu từ 0.
- `ZRANK`: thứ tự **tăng dần**.
- `ZSCORE`: điểm số, hoặc nil nếu member không tồn tại.
- `ZRANGE ... REV WITHSCORES`: lấy một đoạn theo rank, có cả điểm.

Với UI hiển thị hạng từ 1, chuyển `displayRank = redisRank + 1`. Với đồng hạng theo điểm, phải chọn và thực hiện **quy tắc xếp hạng nghiệp vụ** riêng (ví dụ rank cạnh tranh, dense rank hoặc tie-break được định nghĩa rõ ràng), không mặc định rank của Redis thỏa mọi quy tắc giải thưởng.

### 3.4. Thiết kế tên key theo kỳ

Một bảng xếp hạng theo tuần có thể dùng key:

```text
leaderboard:weekly:2026-W48:shop42
leaderboard:weekly:2026-W49:shop42
leaderboard:monthly:2026-11:shop42
```

Mỗi key đại diện **một kỳ**, giúp chốt kỳ cũ mà không phải xóa điểm của kỳ đang chạy. Nếu chỉ cần xem top tuần hiện tại, ứng dụng truy vấn trực tiếp đúng key kỳ đó.

Có thể đặt TTL **cả key** để tự dọn bảng xếp hạng đã hết thời gian lưu:

```bash
redis-cli EXPIRE demo:zset:leaderboard 604800
redis-cli TTL demo:zset:leaderboard
```

Lệnh `EXPIRE` không xóa riêng các member có điểm thấp; nó đặt thời hạn cho toàn bộ key. Đừng đặt TTL trùng thời điểm kết thúc kỳ nếu người dùng còn cần xem kết quả sau khi kỳ đóng.

## 4. Sai lầm thường gặp trong thiết kế leaderboard

| Sai lầm | Hệ quả | Giải pháp |
| --- | --- | --- |
| Lưu điểm trong Set thường | Không xếp được theo score | Dùng Sorted Set |
| Dùng `ZADD` thay cho `ZINCRBY` khi nhiều request cộng điểm | Ghi đè hoặc mất cập nhật nếu tự đọc–tính–ghi | Dùng `ZINCRBY` hoặc giao dịch nguyên tử |
| Coi `ZADD` trả 0 là thất bại | Hiểu sai kết quả cập nhật điểm | Giá trị trả mặc định đếm member **mới** |
| Coi member cùng điểm có cùng rank của Redis | UI trao thưởng sai | Định nghĩa tie-break/đồng hạng ở ứng dụng |
| Một key cho mọi mùa giải | Bảng cũ và mới trộn nhau | Key theo kỳ, có quy trình rollover |
| `ZRANGE 0 -1` trên bảng hàng triệu user | Phản hồi lớn, tốn RAM/mạng | Chỉ đọc top N hoặc đoạn rank cần thiết |
| Member là tên hiển thị có thể đổi | Mất nhận diện ổn định | Dùng user ID bất biến làm member |
| Score được cộng bằng số thực nhiều lần | Sai số floating point khi yêu cầu số chính xác tuyệt đối | Dùng đơn vị nguyên (điểm nhỏ nhất) khi thích hợp |
| Chỉ dựa Redis làm nguồn kết quả có giá trị pháp lý | Có nguy cơ mất dữ liệu do sự cố/persistence | Lưu sự kiện/nguồn điểm bền vững và có thể tái dựng |

### 4.1. Xếp hạng gần người chơi

Nếu biết rank của người chơi là `r`, có thể lấy vùng quanh người đó bằng:

```text
ZRANGE leaderboard max(0, r-2) r+2 REV WITHSCORES
```

Công thức là **mẫu tính toán ở tầng ứng dụng**, không phải cú pháp Redis nguyên văn. Ứng dụng phải chuyển `r` thành hai chỉ số số nguyên hợp lệ. Rank có thể đổi giữa `ZREVRANK` và `ZRANGE` nếu có người khác cập nhật điểm, nên danh sách “xung quanh tôi” không phải snapshot nhất quán qua hai lệnh độc lập.

## 5. Ứng dụng thứ hai: lịch tác vụ bằng Sorted Set

Với scheduler, **score không còn là điểm thưởng**. Mỗi member là một task ID, score là **thời điểm sớm nhất được xử lý** (*due time*), thường dùng Unix timestamp tính bằng **mili giây**.

```text
Key: sched:email:pending

member       score (Unix ms)      ý nghĩa
--------------------------------------------------------
task-101     1893456000000        tới hạn trước
task-102     1893456060000        tới hạn sau 60 giây
task-103     1893456120000        tới hạn sau 120 giây
```

Các timestamp chỉ để minh họa một lịch trong tương lai; tác vụ thật phải dùng clock và thời gian do nghiệp vụ chỉ định. Quy ước **milliseconds** phải nhất quán giữa Java, Redis và mọi worker; nhầm seconds với milliseconds sẽ khiến task chạy quá sớm hoặc quá muộn rất nhiều.

### 5.1. Thêm và kiểm tra lịch tác vụ

```bash
redis-cli ZADD demo:sched:pending 1893456000000 task-101
redis-cli ZADD demo:sched:pending 1893456060000 task-102
redis-cli ZADD demo:sched:pending 1893456120000 task-103

redis-cli ZRANGE demo:sched:pending 0 2 WITHSCORES
redis-cli ZSCORE demo:sched:pending task-102
redis-cli ZCARD demo:sched:pending
```

`ZRANGE 0 2 WITHSCORES` trả tác vụ theo score **tăng dần**, tức task có hạn sớm đứng trước. `ZADD` cùng member lần nữa có thể **đổi lịch của tác vụ** thay vì tạo một task trùng, nên cần chủ động quyết định việc reschedule có được phép hay không.

Có thể dùng `ZADD NX` để không ghi đè một task đã được lập lịch, hoặc `ZADD XX` chỉ cập nhật task đã có; nhưng điều kiện ghi thực tế phải xét các trạng thái pending/in-flight của job.

### 5.2. Chỉ lấy những task đã đến hạn

Giả sử thời điểm hiện tại được truyền vào worker là `1893456060000` mili giây. Đọc tối đa 10 task có due time không vượt quá thời điểm này:

```bash
redis-cli ZRANGE demo:sched:pending -inf 1893456060000 BYSCORE LIMIT 0 10 WITHSCORES
```

Kết quả theo tập dự kiến gồm `task-101` và `task-102`, **không** gồm `task-103` vì task-103 còn ở tương lai. Ở chế độ `BYSCORE`, hai đối số sau key là **cận score** thay vì chỉ số rank. `-inf` nghĩa là không có cận dưới; `LIMIT 0 10` giới hạn số member trả về.

Trong worker thực tế, cutoff phải là **thời điểm hiện tại** được tính ở tầng ứng dụng hoặc bằng cơ chế clock tin cậy, không phải timestamp cố định trong ví dụ.

### 5.3. Vì sao không gọi `ZPOPMIN` rồi xử lý ngay?

`ZPOPMIN` lấy và xóa member có score nhỏ nhất **không kiểm tra score có ≤ now hay không**:

```bash
# Chỉ minh họa hành vi trên key lab; thao tác này xóa member được lấy.
redis-cli ZPOPMIN demo:sched:pending 1
```

Nếu task sớm nhất có hạn **ngày mai**, `ZPOPMIN` vẫn lấy nó. Tương tự, `BZPOPMIN` chờ khi Sorted Set có dữ liệu rồi lấy phần tử nhỏ nhất; nó **không phải** một scheduler tự đợi tới thời điểm được lưu trong score.

Vì vậy, câu hỏi “có task nào trong Set?” khác câu hỏi “có task **đến hạn** để chạy?”. Scheduler phải kiểm tra due time trước khi claim.

## 6. Nhiều worker: đọc rồi xóa riêng lẻ có thể bị xử lý trùng

Mẫu sai:

```text
Worker A: ZRANGE pending -inf now BYSCORE LIMIT 0 1 -> task-101
Worker B: ZRANGE pending -inf now BYSCORE LIMIT 0 1 -> task-101
Worker A: ZREM pending task-101
Worker B: ZREM pending task-101
Worker A: gọi API gửi email
Worker B: gọi API gửi email
```

Mỗi lệnh Redis đơn lẻ là nguyên tử ở cấp lệnh, nhưng **cặp đọc–xóa** không nguyên tử khi thực hiện bằng hai request. Worker B có thể đã đọc task trước khi A xóa, rồi xử lý dựa trên dữ liệu cũ.

Một thao tác **claim nguyên tử** cần vừa tìm task đã đến hạn, vừa đánh dấu rằng worker đã nhận task **trong cùng một Redis transaction/script**.

```mermaid
flowchart TD
    Pending["Sorted Set pending<br/>score = due timestamp"] --> Check["Lấy task nhỏ nhất có due ≤ now"]
    Check --> Found{"Có task đến hạn?"}
    Found -->|"Không"| Sleep["Chờ khoảng ngắn / kích hoạt lại khi có việc"]
    Found -->|"Có"| Claim["Claim nguyên tử trên Redis"]
    Claim --> Run["Worker xử lý nghiệp vụ"]
    Run --> Result{"Thành công?"}
    Result -->|"Có"| Ack["ACK / kết thúc job"]
    Result -->|"Lỗi"| Retry["Đưa vào lịch retry theo chính sách"]
```

### 6.1. Lua minh họa claim đúng giờ

Đoạn script sau dùng **hai Sorted Set**:

- `KEYS[1]`: pending, score = due timestamp.
- `KEYS[2]`: processing, score = thời điểm hết lease.
- `ARGV[1]`: current time tính bằng milliseconds.
- `ARGV[2]`: lease duration tính bằng milliseconds.

```lua
local now = tonumber(ARGV[1])
local leaseMs = tonumber(ARGV[2])

if not now or not leaseMs or leaseMs < 1 then
    return redis.error_reply("invalid now or lease")
end

local due = redis.call(
    "ZRANGE", KEYS[1], "-inf", now, "BYSCORE", "LIMIT", 0, 1
)

if #due == 0 then
    return nil
end

local taskId = due[1]
redis.call("ZREM", KEYS[1], taskId)
redis.call("ZADD", KEYS[2], now + leaseMs, taskId)
return taskId
```

Redis chạy script như một đơn vị nguyên tử, nên hai worker không thể cùng lấy `task-101` từ pending **trong cùng lần claim**. `processing` giữ dấu vết rằng task đã được lấy và có deadline để kiểm tra retry.

**Đây là mô hình học tập, chưa phải job system production hoàn chỉnh.** Vẫn cần:

- **ACK khi thành công**: xóa/đánh dấu task đã hoàn tất, chỉ khi đúng worker/lượt claim có quyền thực hiện.
- **Reclaim khi lease hết hạn**: đưa task bị bỏ dở trở lại pending hoặc chuyển sang dead-letter theo số lần retry.
- **Ownership token / attempt ID / fencing**: ngăn worker cũ xóa nhầm claim mới khi lease của nó đã hết.
- **Idempotency nghiệp vụ**: nếu worker đã gửi email nhưng crash trước ACK, retry có thể gửi lại; Redis không tự bảo đảm exactly-once đối với hệ thống bên ngoài.
- **Payload bền vững**: lưu thông tin job ở Hash/String/DB tương ứng; member Set chỉ là task ID.
- **Giám sát**: độ dài pending/processing, tuổi task quá hạn, số retry, số job thất bại và các tình huống clock lệch.

Nếu nhiệm vụ cần cơ chế queue có ACK, consumer group, xử lý lại và theo dõi delivery, **Redis Streams** hoặc message broker chuyên dụng thường phù hợp hơn việc tự xây scheduler toàn bộ từ ZSET.

### 6.2. Đặt tên key cùng slot trong Redis Cluster

Một script dùng cả pending và processing sẽ phải truy cập các key **cùng hash slot** trên Redis Cluster:

```text
sched:{email}:pending
sched:{email}:processing
sched:{email}:payload:task-101
```

Hash tag `{email}` đưa các key cần thao tác chung vào một slot. Nhưng không gom **mọi job của toàn hệ thống** vào cùng một hash tag nếu sẽ làm một primary quá tải. Nếu cần phân chia tải, chọn tag theo tenant, shard logic hoặc loại công việc, rồi điều phối các scheduler tương ứng.

### 6.3. Không để một script chiếm Redis quá lâu

Script ở mục 6 chỉ lấy **một task** và thực hiện vài lệnh Redis, vì thế tương đối ngắn. Không thực thi các công việc dài, vòng lặp nặng hoặc gọi API mạng ngoài Redis trong Lua; script dài sẽ trì hoãn lệnh của các client khác trên cùng node.

Để tăng throughput, ứng dụng có thể claim theo batch nhỏ, nhưng vẫn cần giới hạn thời gian script, lease, bộ nhớ và số worker đồng thời.

## 7. Score timestamp: đơn vị, độ chính xác và clock

Sorted Set score được Redis lưu dưới dạng **IEEE 754 double**. Các số nguyên nằm trong phạm vi có thể biểu diễn chính xác của double (về trị tuyệt đối không quá khoảng `2^53`) có thể giữ chính xác. Unix timestamp tính bằng milliseconds trong các thời điểm thông thường nhỏ hơn nhiều so với giới hạn này.

Hãy thống nhất **một đơn vị duy nhất**, thường là milliseconds:

```text
Java System.currentTimeMillis()  -> milliseconds
Redis Sorted Set score           -> milliseconds
Window duration                  -> milliseconds
Lease duration                   -> milliseconds
```

Không trộn score giây với cutoff mili giây. Tránh dùng floating point cộng dồn cho thứ tự sự kiện nếu timestamp nguyên là đủ. Trong những tác vụ cần thứ tự **chính xác khi nhiều sự kiện cùng millisecond**, dùng member ID duy nhất và quy tắc tie-break rõ ràng.

**Clock skew** là một rủi ro khác: nếu mỗi worker có thời gian hệ thống khác nhau, một worker có thể cho rằng task đã đến hạn trong khi worker khác chưa. Với nghiệp vụ quan trọng, cần đồng bộ clock hoặc sử dụng nguồn thời gian được quy ước nhất quán; không suy ra Redis đảm bảo real-time scheduling chính xác tuyệt đối.

Tác vụ bị trễ còn do polling interval, network, worker quá tải, failover, dữ liệu khôi phục và thời gian xử lý nguồn. Score chỉ lưu **deadline**, không làm hệ điều hành tự chạy task đúng mili giây đó.

## 8. Ứng dụng thứ ba: cửa sổ thời gian trượt

Một **cửa sổ thời gian trượt** giữ những sự kiện thuộc khoảng gần nhất, ví dụ các request của user trong 60 giây gần đây. Dùng Sorted Set với:

- **Member:** request ID hoặc event ID **duy nhất**.
- **Score:** timestamp sự kiện theo milliseconds.

Ví dụ:

```text
Key: requests:user:42

member            score
-------------------------------
req-101           1893456001000
req-102           1893456010000
req-103           1893456020000
req-104           1893456060000
```

Giả sử thời điểm đọc là `1893456060000`, cửa sổ dài `60000ms`, nên cận dưới là `1893456000000`. Những sự kiện có score **nhỏ hơn cận** cần bị xóa; sự kiện ngay tại cận có thể được giữ nếu chính sách định nghĩa khoảng **[now-window, now]**.

### 8.1. Thêm sự kiện và dọn dữ liệu cũ

Trong Redis lab:

```bash
redis-cli ZADD demo:window:requests:user42 1893456001000 req-101
redis-cli ZADD demo:window:requests:user42 1893456010000 req-102
redis-cli ZADD demo:window:requests:user42 1893456020000 req-103

redis-cli ZADD demo:window:requests:user42 1893456060000 req-104
redis-cli ZREMRANGEBYSCORE demo:window:requests:user42 -inf '(1893456000000'
redis-cli ZCOUNT demo:window:requests:user42 1893456000000 1893456060000
```

Trong Redis range syntax, `(1893456000000` nghĩa là **loại trừ cận trên**: lệnh xóa các phần tử có score **nhỏ hơn 1893456000000**. Ở ví dụ, tất cả bốn sự kiện đều nằm trong khoảng được giữ, nên `ZCOUNT` là `4`.

Muốn nhìn thấy sự kiện bị dọn, thêm một phần tử cũ rồi quét tiếp:

```bash
redis-cli ZADD demo:window:requests:user42 1893455990000 req-old
redis-cli ZREMRANGEBYSCORE demo:window:requests:user42 -inf '(1893456000000'
redis-cli ZSCORE demo:window:requests:user42 req-old
redis-cli ZCARD demo:window:requests:user42
```

Lệnh `ZREMRANGEBYSCORE` loại `req-old`; `ZSCORE` sau đó trả nil; `ZCARD` còn `4` nếu không có thao tác khác.

### 8.2. Đếm trong khoảng khác với lấy toàn bộ sự kiện

```bash
redis-cli ZCOUNT demo:window:requests:user42 1893456000000 1893456060000
redis-cli ZRANGE demo:window:requests:user42 1893456000000 1893456060000 BYSCORE WITHSCORES
```

- `ZCOUNT` trả **số lượng**, không gửi toàn bộ member.
- `ZRANGE ... BYSCORE` trả các member trong khoảng, thích hợp khi thực sự cần dữ liệu chi tiết.
- `ZCARD` trả tổng member trong key, chỉ tương đương số sự kiện trong cửa sổ nếu tác vụ dọn cũ và timestamp nguồn luôn được quản lý đúng.

**Không lấy toàn bộ event ID ở mỗi request chỉ để đếm**; với workload cao, giảm network và đối tượng tạm trên Java sẽ quan trọng.

### 8.3. TTL key không thay thế loại member cũ

```bash
redis-cli PEXPIRE demo:window:requests:user42 60000
```

`PEXPIRE` đặt TTL cho **toàn bộ key**. Nếu key hết hạn thì tất cả member bị xóa cùng lúc. Nó không tự loại member cũ hơn 60 giây trong khi key vẫn đang được cập nhật.

Để duy trì sliding window, cần hai cơ chế khác nhau:

1. **Dọn theo score:** `ZREMRANGEBYSCORE` loại sự kiện đã ra khỏi cửa sổ.
2. **TTL của key:** cho phép Redis dọn sạch cả key khi user không còn hoạt động, giảm số key bỏ không.

Thông thường muốn key không biến mất sớm khi còn nhiều sự kiện mới, bạn đặt/gia hạn key TTL sau khi thêm sự kiện. Cần xác định chính sách đối với client có timestamp đến muộn, đồng hồ lệch hoặc request đến ngoài thứ tự.

## 9. Sliding-window rate limiter: kiểm tra và thêm phải nguyên tử

Một ứng dụng muốn giới hạn **3 request trong 60 giây** cho mỗi user. Mẫu sai nếu hai worker chạy song song:

```text
Worker A: ZREMRANGEBYSCORE -> ZCARD = 2
Worker B: ZREMRANGEBYSCORE -> ZCARD = 2
Worker A: ZADD request mới
Worker B: ZADD request mới
Kết quả: 4 request được nhận, vượt giới hạn 3
```

Lý do: **kiểm tra số lượng rồi ghi** bằng nhiều lệnh độc lập có thể xảy ra race condition. Với Redis, dùng Lua hoặc Redis Functions để gói tất cả bước trong **một thao tác nguyên tử**.

### 9.1. Lua minh họa cửa sổ giới hạn chính xác theo count

Script sau dùng:

- `KEYS[1]`: key Sorted Set cho một user.
- `ARGV[1]`: timestamp hiện tại (milliseconds), được lấy từ nguồn đồng hồ đã thống nhất.
- `ARGV[2]`: window length (milliseconds).
- `ARGV[3]`: giới hạn số request trong cửa sổ.
- `ARGV[4]`: request ID duy nhất trong khoảng đang theo dõi.

```lua
local key = KEYS[1]
local now = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])
local maxCount = tonumber(ARGV[3])
local requestId = ARGV[4]

if not now or not windowMs or windowMs < 1
   or not maxCount or maxCount < 1 or requestId == "" then
    return redis.error_reply("invalid limiter arguments")
end

local cutoff = now - windowMs

-- Chỉ xóa sự kiện có score < cutoff.
redis.call("ZREMRANGEBYSCORE", key, "-inf", "(" .. cutoff)

local current = redis.call("ZCARD", key)

-- Nếu requestId đã có trong cửa sổ, đừng tính thêm lần nữa.
if redis.call("ZSCORE", key, requestId) then
    return {1, current}
end

if current >= maxCount then
    return {0, current}
end

local added = redis.call("ZADD", key, "NX", now, requestId)
redis.call("PEXPIRE", key, windowMs)

return {1, current + added}
```

Kết quả gồm `{allowed, count}`:

- `allowed = 1`: request được chấp nhận.
- `allowed = 0`: request vượt giới hạn, không thêm vào Set.
- `count`: số member hiện được giữ sau khi kiểm tra hoặc thêm request.

Với `maxCount = 3`, ba request có ID khác nhau được nhận; request thứ tư trong cửa sổ bị từ chối khi chưa có phần tử nào hết hạn.

**Phạm vi bảo đảm:** script tránh race trong **một Redis primary** và một key. Nó không tự đưa ra bảo đảm chính xác toàn cầu khi rate limit trải trên nhiều key/nhiều vùng địa lý, khi clock lệch hoặc khi trạng thái bị mất do sự cố. Trong ứng dụng production, thường cần thêm chính sách reject/retry, xử lý request ID lặp, clock monotonic/trusted time, replication/failover, quotas phân cấp và yêu cầu an toàn khi Redis không sẵn sàng.

### 9.2. Độ duy nhất member rất quan trọng

Nếu bạn dùng timestamp làm **member**:

```text
ZADD requests:user:42 1893456060000 1893456060000
```

Hai request cùng millisecond sẽ dùng chung member và lần ghi thứ hai **không làm cardinality tăng**. Đó là lỗi nguy hiểm cho rate limiter.

Cần member có định danh duy nhất, chẳng hạn `requestId` dạng UUID hoặc một mã có thành phần duy nhất. Timestamp để ở **score**, không phải member duy nhất. Mặt khác, nếu client dùng lại request ID cũ cho các request nghiệp vụ khác nhau thì bộ đếm có thể thiếu; đây là yêu cầu dữ liệu đầu vào phải được bảo đảm.

## 10. Giao diện leaderboards và time windows với Java Lettuce

Ví dụ tối giản Java 17, Lettuce `lettuce-core` và Redis local:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;

public class SortedSetLeaderboardExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "demo:zset:java:leaderboard";

            redis.zadd(key, 100, "alice");
            redis.zadd(key, 160, "bob");
            redis.zadd(key, 120, "linh");

            // Tăng điểm nguyên tử.
            Double newScore = redis.zincrby(key, 20, "alice");

            // Đọc top 3 theo score giảm dần.
            List<ScoredValue<String>> top =
                    redis.zrevrangeWithScores(key, 0, 2);

            System.out.println("Alice score = " + newScore);
            for (ScoredValue<String> item : top) {
                System.out.println(item.getValue() + ": " + item.getScore());
            }

            // Rank của bob theo điểm giảm dần, bắt đầu từ 0.
            Long bobRank = redis.zrevrank(key, "bob");
            System.out.println("Bob rank = " + bobRank);
        } finally {
            client.shutdown();
        }
    }
}
```

Ở một số client/version, API lấy rank và range có tên hoặc kiểu phản hồi khác; kiểm tra thư viện được dùng trong dự án. Về mặt Redis, điều quan trọng không đổi: **member duy nhất, score có thứ tự, rank 0-based và thao tác cập nhật điểm có tính nguyên tử ở cấp lệnh**.

Khi Java xử lý scheduler hoặc rate limit, truyền timestamp theo **một đơn vị rõ ràng**, truyền key qua `KEYS` trong Lua và đưa các tham số không phải key qua `ARGV`. Đừng tự ghép ID người dùng vào script string không kiểm soát. Với Redis Cluster, các key một script truy cập phải cùng hash slot, kể cả key processing/retry nếu dùng nhiều key.

## 11. Chi phí thuật toán và bộ nhớ

Ký hiệu `N` là số member trong Sorted Set, `M` là số member được trả về hoặc xóa tùy lệnh.

| Lệnh | Độ phức tạp điển hình | Ứng dụng |
| --- | --- | --- |
| `ZADD` | O(log N) cho một member | Cập nhật điểm hoặc lịch |
| `ZINCRBY` | O(log N) | Cộng điểm bảng xếp hạng |
| `ZSCORE` | O(1) | Tra điểm/due time của member |
| `ZCARD` | O(1) | Đếm member |
| `ZRANK` / `ZREVRANK` | O(log N) | Tìm vị trí |
| `ZRANGE` theo rank/score | O(log N + M) trong trường hợp điển hình | Lấy top N, task đến hạn, event trong cửa sổ |
| `ZCOUNT` | O(log N) | Đếm trong khoảng score |
| `ZREM` | O(M log N) cho M member yêu cầu | Xóa task/event |
| `ZREMRANGEBYSCORE` | O(log N + M) | Dọn event cũ hoặc task theo khoảng |
| `ZPOPMIN` | O(log N × M) với M member được pop | Lấy và xóa phần tử có score thấp nhất |

Chi phí thực tế còn phụ thuộc **độ dài member**, kiểu mã hóa nội bộ, áp lực RAM, tốc độ mạng, mức cạnh tranh giữa client và cơ chế persistence/replication. Truy vấn trả 1 triệu member có thể gây áp lực mạng/Java heap dù phần tìm range hiệu quả.

### 11.1. Giới hạn số phần tử không đồng nghĩa giới hạn RAM tuyệt đối

Trong leaderboard, member có thể là ID dài; trong sliding window, số lượng sự kiện có thể tăng nhanh khi user gửi request liên tục. Ví dụ 10.000 user × 1.000 sự kiện giữ trong mỗi cửa sổ đã tương đương **10 triệu member**, chưa tính overhead.

Vì vậy:

- Chỉ lưu **ID ngắn, ổn định** và metadata cần thiết; payload lớn nên lưu ở nơi khác theo thiết kế.
- Với cửa sổ thời gian, dọn member quá hạn thường xuyên và đặt TTL cho key ít được dùng.
- Với bảng xếp hạng, chỉ duy trì kỳ đang hoạt động và kỳ cần tra cứu.
- Với scheduler, theo dõi số task pending/in-flight và số lần retry, tránh tồn đọng vô hạn.
- Đừng lạm dụng `ZRANGE 0 -1` hoặc query trả toàn bộ member trên hot path.

### 11.2. Lệnh quan sát

```bash
redis-cli TYPE demo:zset:leaderboard
redis-cli ZCARD demo:zset:leaderboard
redis-cli MEMORY USAGE demo:zset:leaderboard
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

`SLOWLOG` ghi thời gian thực thi lệnh ở Redis, không bao gồm toàn bộ round-trip mạng hay thời gian xử lý nghiệp vụ. Khi đánh giá lịch tác vụ, còn cần đo **độ trễ từ due time đến lúc worker bắt đầu**, và khi đánh giá rate limiter cần đo tỷ lệ request cho phép/từ chối.

## 12. Sorted Set trong Redis Cluster và replication

Một key Sorted Set thuộc **một hash slot** và được phục vụ trên primary sở hữu slot đó. Điều này tạo ba hệ quả:

1. Các thao tác trên **một key** như `ZADD leaderboard`, `ZRANGE leaderboard` hoặc `ZCOUNT requests:user:42` có thể được định tuyến tới node đúng bằng cluster-aware client.
2. Script hoặc transaction truy cập **nhiều key** (ví dụ `sched:{email}:pending` và `sched:{email}:processing`) phải tuân thủ ràng buộc **cùng hash slot**.
3. Một leaderboard chung cực lớn có thể trở thành **hot key**. Thêm replica không biến một lệnh cập nhật trên key đó thành phép ghi song song trên nhiều primary.

Với nhiều tenant hoặc nhiều nhóm sản phẩm, phân chia key theo phạm vi:

```text
leaderboard:weekly:{shop42}
leaderboard:weekly:{shop99}

sched:{tenant42}:pending
sched:{tenant42}:processing

requests:{user42}:window
requests:{user99}:window
```

Hash tag chỉ nên được dùng cho **những key cần thao tác chung**. Dùng cùng tag `{global}` cho mọi user khiến tất cả key bị ép vào một slot và làm giảm khả năng mở rộng.

Replication Redis thông dụng là bất đồng bộ; một replica có thể đọc kết quả cũ ngay sau `ZADD` trên primary. Với leaderboard có thể chấp nhận độ trễ nhỏ tùy sản phẩm; với scheduler hoặc rate limiter, phải đánh giá chặt chẽ việc đọc/ghi lên đúng primary và các rủi ro khi failover.

## 13. Chọn cấu trúc dữ liệu cho từng yêu cầu

| Bài toán | Sorted Set | Cấu trúc khác đáng cân nhắc |
| --- | --- | --- |
| Top N điểm cao nhất, rank người chơi | **Rất phù hợp** | SQL/materialized ranking cho truy vấn phức tạp |
| Lịch tác vụ theo due timestamp | **Phù hợp làm chỉ mục thứ tự thời gian** | Streams/broker cho delivery, ACK và retry |
| Sliding-window exact event count trong một key | **Phù hợp**, kết hợp Lua nguyên tử | Fixed-window counter khi chấp nhận độ chính xác khác |
| Kiểm tra một user có trong nhóm không | Có thể dùng nhưng dư tính năng | Set + `SISMEMBER` đơn giản hơn |
| Giữ 20 bản ghi mới nhất theo thứ tự đến | Dùng được với score có thứ tự | List + `LPUSH/LTRIM` thường đơn giản hơn |
| Cần consumer group, ACK, replay theo ID | Không có trực tiếp | **Redis Streams** |
| Giữ dữ liệu lâu dài để audit | Chỉ là một thành phần, không đủ | Hệ thống nguồn bền vững, backup và audit log |
| Xóa dữ liệu theo timestamp | **Phù hợp** với `ZREMRANGEBYSCORE` | Stream retention hoặc database thời gian |

**Một Sorted Set chỉ có một score cho mỗi member.** Nếu score là **điểm**, không thể đồng thời sử dụng chính score đó như timestamp để xóa bản ghi theo tuổi. Nếu cần leaderboard trong cửa sổ trượt, thường phải lưu **sự kiện điểm có timestamp** ở một cấu trúc riêng và duy trì một bảng tổng điểm dẫn xuất, cùng quy trình cộng/trừ sự kiện khi rời cửa sổ.

## 14. Các lỗi triển khai thường gặp

| Lỗi | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `ZADD` trả `0` nên tưởng thất bại | Member đã có, score được cập nhật | Hiểu giá trị trả về mặc định; kiểm tra `ZSCORE` hoặc dùng `CH` |
| Hai người cùng điểm nhưng rank khác nhau | Tie-break theo member, không phải đồng hạng nghiệp vụ | Định nghĩa cách hiển thị giải thưởng/rank riêng |
| Scheduler chạy task ngày mai ngay | Gọi `ZPOPMIN` mà không xét `due <= now` | Lọc theo score cutoff rồi claim nguyên tử |
| Hai worker xử lý cùng task | Đọc và xóa trong hai lệnh rời rạc | Lua/transaction claim và cơ chế lease/ownership |
| Task biến mất nếu worker crash sau claim | Đã xóa pending nhưng chưa có recovery đủ | In-flight state, retry, ACK, idempotency; cân nhắc Streams |
| Deadline bị sai 1000 lần | Nhầm Unix seconds và milliseconds | Chuẩn hóa đơn vị và kiểm thử giá trị |
| Dùng timestamp làm member rate limit | Request cùng millisecond ghi đè nhau | Member phải là request ID duy nhất |
| Đặt `EXPIRE` rồi cho rằng từng sự kiện hết hạn | TTL áp dụng cho cả key | Dọn theo score + TTL để dọn key nhàn rỗi |
| Sliding-window check và `ZADD` tách lệnh | Nhiều worker vượt giới hạn | Script nguyên tử trên Redis |
| Dùng `ZCARD` đếm ngay mà chưa dọn cũ | Đếm cả sự kiện ngoài cửa sổ | Dọn theo score hoặc `ZCOUNT` theo khoảng |
| Coi offset `ZRANGE` là pagination snapshot | Rank có thể đổi giữa hai lần đọc | Dùng chiến lược dữ liệu/phiên bản phù hợp |
| Ghi lại score người chơi bằng đọc–tính–ghi | Cập nhật đồng thời có thể mất lượt cộng | Dùng `ZINCRBY` |
| Một bảng xếp hạng cho mọi tenant | Hot key/hot slot | Phân vùng theo tenant/kỳ nếu nghiệp vụ cho phép |
| Coi ZSET scheduler là queue exactly-once | Không có ACK/ownership/khôi phục sẵn | Thiết kế retry/idempotency hoặc dùng công cụ chuyên dụng |
| Phản hồi `ZRANGE` quá lớn | Trả tất cả member | Giới hạn top N/batch và theo dõi RAM/mạng |

## 15. Bài thực hành tổng hợp

### Bài A — Leaderboard

Tạo key lab mới và thực hiện:

```bash
redis-cli ZADD demo:exercise:rank 50 u1 100 u2 75 u3
redis-cli ZINCRBY demo:exercise:rank 30 u1
redis-cli ZRANGE demo:exercise:rank 0 2 REV WITHSCORES
redis-cli ZREVRANK demo:exercise:rank u1
```

**Đáp án:** Sau khi cộng, `u1 = 80`; thứ tự điểm giảm dần là `u2:100`, `u1:80`, `u3:75`. `ZREVRANK ... u1` trả `1` (vị trí hiển thị thứ 2).

### Bài B — Scheduler

Cho:

```text
job-A due = 1000
job-B due = 2000
job-C due = 3000
current  = 2200
```

**Hỏi:** Các job nào đã đến hạn? Có thể dùng `ZPOPMIN 3` để lấy tất cả job đến hạn không?

**Đáp án:** Job A và B đến hạn vì score ≤ 2200; C chưa đến hạn. `ZPOPMIN 3` sẽ lấy cả C nếu Set có ba member, nên không thể coi đó là cách chỉ lấy task đến hạn. Cần lọc theo score và claim nguyên tử.

### Bài C — Cửa sổ thời gian

Cho cửa sổ 60.000ms, now = 200.000ms, các sự kiện có score lần lượt 139.999, 140.000, 160.000, 200.000.

**Đáp án:** Nếu giữ khoảng **[140.000, 200.000]**, sự kiện 139.999 bị xóa; ba sự kiện còn lại ở trong cửa sổ. Lệnh dọn dùng cận trên **loại trừ** `(140000` để chỉ xóa score nhỏ hơn 140.000.

### Bài D — Rate limit đồng thời

Hai request đến đúng lúc số event trong cửa sổ bằng limit − 1. Nếu cả hai cùng gọi `ZCARD` rồi `ZADD` riêng, điều gì xảy ra?

**Đáp án:** Cả hai có thể cùng thấy còn chỗ rồi đều thêm, vượt giới hạn. Cần gộp **dọn cũ → đếm → xét limit → ghi** vào Lua/script/Redis Function nguyên tử.

### Bài E — Cấu trúc nào phù hợp?

Ứng dụng muốn hiển thị top 10 người có điểm cao nhất, xử lý công việc có ACK và truy vấn lịch sử sự kiện trong 1 phút gần nhất.

**Đáp án:** Sorted Set cho leaderboard; Streams hoặc queue/broker phù hợp cho xử lý có ACK/retry; Sorted Set theo timestamp có thể dùng cho cửa sổ sự kiện. Nếu kết hợp nhiều cấu trúc, cần xác định nguồn dữ liệu chính và chính sách đồng bộ để tránh lệch trạng thái.

## 16. Checklist triển khai và quan sát

Trước khi đưa một trong ba mô hình vào ứng dụng Java:

1. **Định nghĩa score:** điểm, Unix ms hay giá trị khác? Có quy ước đơn vị và độ chính xác không?
2. **Định nghĩa member:** user ID, task ID hoặc request ID; có ổn định và duy nhất không?
3. **Chọn thứ tự:** tăng/giảm; rank 0-based; xử lý đồng điểm ra sao?
4. **Giới hạn truy vấn:** chỉ top N, batch task đến hạn hoặc time range cần dùng; tránh tải trọn ZSET lớn.
5. **Tính nguyên tử:** các thao tác đọc–xét–ghi đồng thời đã được gộp nếu cần chưa?
6. **Vòng đời dữ liệu:** dọn member theo score, đặt TTL cả key, giữ lịch sử theo kỳ hoặc retry job.
7. **Khả năng phục hồi:** có source of truth, AOF/RDB, backup, idempotency và policy khi Redis không sẵn sàng không?
8. **Redis Cluster:** thao tác một key hay nhiều key? Nếu script nhiều key, chúng có cùng hash slot không?
9. **Hiệu năng:** đo cardinality, `MEMORY USAGE`, commandstats, CPU, p95/p99 latency, độ trễ scheduler và cache/rate-limit counters.
10. **Lỗi nghiệp vụ:** clock skew, đồng điểm, event đến muộn, failover, duplicate request và retry sau timeout đã có cách xử lý chưa?

## 17. Ghi nhớ

- **Sorted Set = member duy nhất + score có thứ tự.** Thứ tự score và quy tắc tie-break phải được hiểu rõ trước khi dùng.
- **Leaderboard** dùng score là điểm; `ZINCRBY` cập nhật nguyên tử, `ZRANGE ... REV` lấy top, `ZREVRANK` trả vị trí bắt đầu từ 0.
- **Scheduler** dùng score là due timestamp; `ZPOPMIN` không tự đợi đến hạn. Cần lọc `score <= now`, claim nguyên tử, retry/lease/ACK và xử lý idempotency.
- **Cửa sổ thời gian** dùng score là timestamp, member là ID duy nhất; `ZREMRANGEBYSCORE` dọn sự kiện cũ, `ZCOUNT` đếm trong khoảng. TTL chỉ xóa **cả key**, không xóa riêng member.
- **Nhiều lệnh Redis riêng lẻ không tự nguyên tử.** Với rate limit, thao tác dọn–đếm–xét–thêm cần gộp trong script hoặc cơ chế tương đương.
- **Sorted Set không giải quyết mọi yêu cầu.** Streams phù hợp hơn khi cần delivery/ACK, còn kho dữ liệu bền vững cần thiết cho audit và khả năng tái dựng.
- **Chi phí vận hành** phụ thuộc số member, kích thước phản hồi, phân phối tải và hash slot. Không để một key lớn hoặc script dài trở thành điểm nghẽn của Redis.

Khi chọn đúng ý nghĩa score và vòng đời member, Sorted Set cung cấp nền tảng hiệu quả cho bảng xếp hạng, lập lịch theo thời điểm và cửa sổ dữ liệu gần đây. Đối với ứng dụng có nhiều client hoặc nhiều shard, hãy bổ sung quy tắc đồng thời, phục hồi, TTL và theo dõi hiệu năng ngay từ lúc thiết kế.

