# ZINCRBY và cập nhật điểm đồng thời

Trong Redis, **Sorted Set** (*tập hợp có thứ tự*, thường gọi là ZSet) lưu các **member duy nhất**, mỗi member gắn với một **score** dạng số thực. Redis sắp xếp member theo score, nhờ đó ứng dụng có thể xây bảng xếp hạng, hệ thống tích điểm, danh sách ưu tiên hoặc tập dữ liệu cần truy vấn theo khoảng điểm. Khi điểm thay đổi liên tục, đặc biệt khi nhiều tiến trình cùng cập nhật, lệnh **`ZINCRBY`** là công cụ quan trọng để tăng hoặc giảm điểm ngay trên máy chủ Redis.

Lệnh này giúp tránh một loại lỗi phổ biến: hai client cùng đọc điểm cũ rồi ghi đè kết quả của nhau. Tuy nhiên, **nguyên tử của một lệnh Redis không đồng nghĩa bảo đảm một sự kiện nghiệp vụ chỉ được tính một lần**. Bài học thuộc chương *Sorted Set* của mô-đun Redis, tập trung cả vào cách dùng lệnh lẫn các quyết định về đồng thời, retry, độ chính xác số, TTL và thiết kế hệ thống Java.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích mô hình member–score và cơ chế sắp thứ tự của Redis Sorted Set.
- Dùng `ZINCRBY key increment member` để tăng hoặc giảm điểm và đọc lại score.
- Hiểu kết quả khi member/khóa chưa tồn tại, increment âm, increment bằng không và dữ liệu sai kiểu.
- Chứng minh vì sao `ZINCRBY` ngăn **lost update** do hai client cùng tăng điểm, còn `ZSCORE` + `ZADD` tách rời có thể làm mất cập nhật.
- Phân biệt tính nguyên tử của lệnh với **idempotency** khi ứng dụng retry sau timeout hoặc xử lý thông điệp lặp.
- Áp dụng `WATCH`/`MULTI`/`EXEC`, Lua/Redis Function hoặc request ID khi cần cập nhật có điều kiện.
- Nhận biết vấn đề số thực, thứ hạng, TTL, tải trên một khóa và giới hạn Redis Cluster.

## 2. Ôn lại mô hình Sorted Set

Một ZSet gồm **một Redis key** và nhiều cặp *(member, score)*. Member là duy nhất trong ZSet đó; score quyết định thứ tự sắp xếp.

```redis
ZADD demo:leaderboard 10 "alice" 7 "bob" 10 "carol"
ZRANGE demo:leaderboard 0 -1 WITHSCORES
```

Nếu khóa chưa tồn tại, `ZADD` thêm ba thành viên. Theo thứ tự **score tăng dần**, tập là:

```text
Redis key: demo:leaderboard       Type: zset

SCORE tăng dần
  7 ─── bob
 10 ─── alice
 10 ─── carol
```

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Redis key | `demo:leaderboard`: định danh toàn bộ bảng điểm |
| Member | `alice`, `bob`, `carol`: định danh duy nhất trong ZSet |
| Score | `10`, `7`, `10`: giá trị dùng để sắp xếp |
| Thứ tự | Score tăng dần là mặc định; có thể truy vấn ngược để lấy điểm cao trước |

Hai member có thể **cùng score**. Với score bằng nhau, Redis sắp theo thứ tự từ điển của biểu diễn nhị phân member; thứ tự đảo ngược khi truy vấn ngược. Không coi đây là quy tắc “ai được cộng trước thì đứng trước”.

Redis Sorted Set khác Redis Set ở chỗ Set chỉ lưu member, còn ZSet lưu **score đi kèm** để hỗ trợ xếp hạng và truy vấn theo điểm. Khác với List, ZSet không giữ thứ tự chèn và không cho phép nhiều bản sao của cùng một member.

## 3. ZINCRBY: cú pháp và kết quả

### 3.1. Cú pháp

```redis
ZINCRBY key increment member
```

Redis lấy score hiện tại của `member` trong `key`, cộng với `increment` rồi lưu lại:

\[
\mathrm{newScore(member)} = \mathrm{oldScore(member)} + \mathrm{increment}
\]

Nếu member chưa tồn tại, score ban đầu được xem là **0**. Nếu bản thân key chưa tồn tại, Redis có thể tạo ZSet mới chứa member đó.

Ví dụ:

```redis
DEL demo:points
ZADD demo:points 10 alice 7 bob 10 carol
ZINCRBY demo:points 3 alice
ZSCORE demo:points alice
```

Kết quả sau `ZINCRBY` là score mới **13**; `ZSCORE` cũng trả score hiện tại là 13. `ZINCRBY` không trả “số member bị cập nhật” hay score cũ: **nó trả score sau khi tăng/giảm**.

Phản hồi score thường được biểu diễn dạng chuỗi số trong RESP/`redis-cli` và có thể được thư viện Java chuyển thành `Double`. Không nên giả định rằng score luôn là số nguyên chỉ vì ví dụ sử dụng số nguyên.

### 3.2. Increment dương, âm và bằng không

```redis
ZINCRBY demo:points 5 bob
ZINCRBY demo:points -2 alice
ZINCRBY demo:points 0 carol
```

Giả sử bắt đầu từ `alice=13`, `bob=7`, `carol=10` như trên:

| Lệnh | Score trước | Score sau | Ý nghĩa |
| --- | ---: | ---: | --- |
| `ZINCRBY ... 5 bob` | 7 | 12 | Cộng thêm 5 |
| `ZINCRBY ... -2 alice` | 13 | 11 | Trừ đi 2 |
| `ZINCRBY ... 0 carol` | 10 | 10 | Giữ nguyên score, trả score hiện tại |

Score có thể **âm**; Redis không mặc định chặn điểm dưới 0. Nếu hệ thống tích điểm không cho phép số âm, phải tự thực thi điều kiện đó ở một thao tác máy chủ phù hợp, thay vì tin rằng `ZINCRBY` có sẵn giới hạn dưới.

### 3.3. Member và key chưa tồn tại

```redis
ZINCRBY demo:points 4 dave
ZSCORE demo:points dave

ZINCRBY demo:another-points 6 eve
TYPE demo:another-points
```

Member `dave` chưa có sẽ được thêm vào `demo:points` với score 4. Nếu `demo:another-points` chưa tồn tại, Redis tạo key kiểu `zset` và thành viên `eve` với score 6.

**Increment bằng 0 trên member chưa tồn tại cũng có thể tạo member có score 0.** Vì vậy không được coi `ZINCRBY key 0 member` là phép đọc thuần; muốn chỉ đọc dùng `ZSCORE`.

Nếu `key` đã tồn tại nhưng mang kiểu dữ liệu khác, chẳng hạn String hoặc Hash, Redis trả lỗi `WRONGTYPE`. `ZINCRBY` không tự chuyển kiểu của một khóa hiện có.

### 3.4. Truy vấn kết quả và thứ hạng

```redis
ZSCORE demo:points alice
ZCARD demo:points
ZRANGE demo:points 0 -1 WITHSCORES
ZRANGE demo:points 0 2 REV WITHSCORES
ZREVRANK demo:points alice
```

- `ZSCORE` trả score của một member; trả nil nếu member hoặc key không tồn tại.
- `ZCARD` trả số member, **không** phải tổng điểm.
- `ZRANGE ... WITHSCORES` trả cả member và score theo score tăng dần.
- `ZRANGE ... REV WITHSCORES` trả theo chiều score giảm dần, hữu ích cho bảng xếp hạng.
- `ZREVRANK` trả thứ hạng tính từ 0 theo chiều điểm cao trước; thứ hạng có thể đổi khi client khác cập nhật.

`ZRANGE ... REV` được hỗ trợ trên các phiên bản Redis hiện đại (từ Redis 6.2); phiên bản cũ thường dùng `ZREVRANGE`. Việc hai lệnh `ZSCORE` và `ZREVRANK` gửi riêng rẽ có thể cho ảnh chụp tại **hai thời điểm khác nhau**.

## 4. Vì sao cập nhật điểm đồng thời dễ sai?

Giả sử người chơi `alice` có 10 điểm và **hai worker** cùng nhận hai sự kiện hợp lệ:

- Worker A cộng 5 điểm.
- Worker B cộng 7 điểm.

Kết quả đúng phải là **22 điểm**.

### 4.1. Cách sai: đọc điểm rồi ghi giá trị tuyệt đối

Một ứng dụng có thể viết logic như sau:

```text
score = ZSCORE leaderboard alice
newScore = score + reward
ZADD leaderboard newScore alice
```

Khi chạy đồng thời:

```mermaid
sequenceDiagram
    participant A as Worker A (+5)
    participant R as Redis
    participant B as Worker B (+7)
    A->>R: ZSCORE alice
    R-->>A: 10
    B->>R: ZSCORE alice
    R-->>B: 10
    A->>R: ZADD alice 15
    R-->>A: OK
    B->>R: ZADD alice 17
    R-->>B: OK
    Note over R: Score cuối = 17, mất 5 điểm
```

Mỗi lệnh `ZSCORE` và `ZADD` có thể được Redis thực hiện riêng lẻ đúng cách. Lỗi nằm ở chỗ **quá trình đọc–tính–ghi gồm nhiều lệnh**, cho phép tiến trình khác thay đổi dữ liệu giữa các bước. Đây là hiện tượng *lost update* (mất cập nhật).

**Không thể sửa lỗi chỉ bằng cách tăng tốc độ mạng, giảm timeout hoặc thêm thread lock cục bộ** nếu nhiều instance ứng dụng vẫn cùng ghi Redis.

### 4.2. Cách đúng cho phép cộng độc lập: ZINCRBY

```redis
ZADD demo:race 10 alice
ZINCRBY demo:race 5 alice
ZINCRBY demo:race 7 alice
ZSCORE demo:race alice
```

Kết quả cuối là `22`, dù hai lệnh tăng có thể đến Redis theo thứ tự ngược lại. Một lệnh `ZINCRBY` **vừa lấy score cũ vừa cộng rồi lưu score mới như một thao tác nguyên tử** đối với các lệnh khác trên Redis. Worker A và B không thể cùng nhìn thấy score cũ 10 rồi cùng ghi đè từ phép tính riêng của chúng.

```mermaid
sequenceDiagram
    participant A as Worker A (+5)
    participant R as Redis
    participant B as Worker B (+7)
    A->>R: ZINCRBY leaderboard 5 alice
    R-->>A: 15
    B->>R: ZINCRBY leaderboard 7 alice
    R-->>B: 22
    Note over R: Score cuối = 22
```

Nếu B đến trước, phản hồi có thể là 17 rồi 22, nhưng **score cuối vẫn 22** khi cả hai phép tăng được thực thi đúng một lần và không có thao tác khác chen vào làm thay đổi score.

### 4.3. Nguyên tử ở phạm vi nào?

Redis thực thi các lệnh cập nhật dữ liệu như `ZINCRBY` theo thứ tự trên máy chủ. Điều đó bảo vệ **một thao tác tăng điểm cho một member**. Nó không tự bảo đảm:

- Nhiều lệnh ở nhiều key được thực thi như một giao dịch nghiệp vụ.
- Điểm không vượt trần hoặc không xuống âm.
- Member chưa bị xóa hoặc cập nhật lại bởi một lệnh khác giữa các bước nghiệp vụ.
- Một sự kiện gửi lại do timeout không làm tăng thêm lần nữa.
- Dữ liệu chắc chắn sống sót sau mọi sự cố của Redis, replication hoặc failover.

Do đó, mỗi vấn đề cần một cơ chế thiết kế riêng.

## 5. ZINCRBY, ZADD và cập nhật có điều kiện

### 5.1. Khi nào dùng ZADD, khi nào dùng ZINCRBY?

| Nhu cầu | Lệnh phù hợp | Ví dụ |
| --- | --- | --- |
| Đặt score bằng giá trị tuyệt đối | `ZADD` | Đồng bộ điểm chuẩn từ nguồn dữ liệu chính |
| Cộng/trừ một lượng độc lập | `ZINCRBY` | Mỗi trận thắng cộng 5 điểm |
| Đọc score hiện tại | `ZSCORE` | Hiển thị điểm |
| Chỉ tăng điểm khi thỏa quy tắc | Kết hợp điều kiện máy chủ hoặc cơ chế giao dịch | Không cho giảm dưới 0 |
| Cập nhật score và trạng thái nghiệp vụ cùng nhau | Lua/Function, transaction phù hợp | Cộng điểm và lưu dấu vết sự kiện |

Lưu ý: `ZADD key 100 alice` **ghi score bằng 100**, không cộng thêm 100. Trái lại, `ZINCRBY key 100 alice` **cộng thêm 100** vào score hiện có. Nhầm hai lệnh là nguyên nhân gây sai bảng điểm khi xử lý lại yêu cầu.

### 5.2. ZADD với tùy chọn INCR

Redis có cú pháp:

```redis
ZADD key INCR increment member
```

Với một cặp score–member, lệnh này hoạt động tương tự phép tăng score. `ZADD` còn cung cấp một số tùy chọn điều kiện:

- `NX`: chỉ áp dụng nếu member **chưa tồn tại**.
- `XX`: chỉ áp dụng nếu member **đã tồn tại**.
- `GT`: chỉ cập nhật member hiện có nếu score mới **lớn hơn** score cũ.
- `LT`: chỉ cập nhật member hiện có nếu score mới **nhỏ hơn** score cũ.

Ví dụ:

```redis
ZADD demo:conditional 10 alice
ZADD demo:conditional XX INCR 3 alice
ZADD demo:conditional XX INCR 3 missing-user
ZSCORE demo:conditional missing-user
```

`alice` được cộng thêm 3; `missing-user` vẫn chưa tồn tại do `XX`. Khi điều kiện không thỏa, câu lệnh ở chế độ `INCR` có thể trả nil.

Các tùy chọn `GT`/`LT` chỉ có ở phiên bản Redis hỗ trợ (từ Redis 6.2). Trong các phiên bản tương ứng, `NX`, `GT` và `LT` là những lựa chọn loại trừ nhau; `XX` có thể kết hợp điều kiện cập nhật tương ứng. **Điều kiện score trong một lệnh không thay thế logic nghiệp vụ phức tạp**, chẳng hạn “chỉ cộng điểm khi trận đấu đã xác nhận và chưa từng cộng cho trận đó”.

### 5.3. Thêm thành viên và cập nhật score có khác nhau?

`ZINCRBY` luôn cho phép thêm member mới nếu chưa có. Nếu nghiệp vụ yêu cầu **chỉ cộng cho thành viên đã đăng ký**, cần một điều kiện kiểm tra tồn tại trên máy chủ. Dùng `ZADD key XX INCR increment member` là một lựa chọn khi điều kiện chỉ phụ thuộc vào việc member có sẵn trong cùng ZSet.

Nếu cần kiểm tra nhiều điều kiện, ví dụ tài khoản còn hiệu lực ở Hash riêng và sự kiện có ID chưa dùng, hãy thiết kế một thao tác nguyên tử với Lua/Function hoặc giao dịch, đồng thời chú ý quy tắc cùng hash slot khi dùng Redis Cluster.

## 6. Vấn đề retry: lệnh nguyên tử vẫn có thể cộng nhiều lần

Một lệnh `ZINCRBY` **không idempotent** khi increment khác 0. Phát lại cùng một lệnh thường làm score thay đổi thêm một lần nữa.

Giả sử API nhận sự kiện `match-901:win:alice`, mỗi lần thắng cộng 5 điểm:

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant R as Redis
    App->>R: ZINCRBY leaderboard 5 alice
    Note over R: Score 10 → 15
    R--xApp: Phản hồi 15 bị mất
    Note over App: Timeout, chưa biết lệnh đã chạy
    App->>R: ZINCRBY leaderboard 5 alice (retry)
    Note over R: Score 15 → 20
    R-->>App: 20
```

Ứng dụng muốn một lần thắng cộng 5 điểm, nhưng Redis đã cộng 10. Cả hai lệnh riêng lẻ đều nguyên tử; lỗi phát sinh vì **một sự kiện nghiệp vụ bị gửi hai lần**.

Vì vậy, cần phân biệt:

| Tình huống | `ZINCRBY` bảo vệ được không? | Cách xử lý |
| --- | --- | --- |
| Hai sự kiện **khác nhau** cùng cộng score | Có, tránh mất phép cộng do đọc–ghi cạnh tranh | Gửi phép tăng trực tiếp |
| Một sự kiện **bị retry** sau mất phản hồi | Không, có thể cộng lại | Request/event ID + chống trùng |
| Hai service cùng ghi score tuyệt đối bằng `ZADD` từ dữ liệu cũ | Không | Dùng phép tăng hoặc cập nhật có điều kiện |
| Điểm phải không âm, giới hạn tối đa hoặc theo trạng thái | Không tự kiểm tra rule | Lua/Function, transaction/logic nhất quán |
| Redis failover làm mất ghi gần nhất | Không bảo đảm bền vững tuyệt đối | Thiết kế nguồn dữ liệu và đối soát |

Đọc `ZSCORE` sau timeout không giúp kết luận lệnh của **chính sự kiện đó** đã chạy: có thể nhiều sự kiện khác cộng/trừ điểm cùng member.

### 6.1. Request ID ổn định

Mỗi sự kiện nghiệp vụ nên có một định danh duy nhất và **giữ nguyên qua mọi lần retry**, ví dụ:

```text
eventId = match:901:alice:win
member  = alice
delta   = 5
```

Không tạo UUID mới cho từng lần gửi Redis của cùng một sự kiện. Nếu mỗi retry có event ID mới, hệ thống chống trùng sẽ coi chúng là các sự kiện khác nhau.

## 7. Ví dụ chống cộng trùng bằng Lua script

Giả sử leaderboard của mùa giải nằm ở khóa `lb:{season26}:scores`. Mỗi sự kiện có một khóa dấu vết riêng, ví dụ `lb:{season26}:event:match901-alice-win`. Hai khóa cùng hash tag `{season26}` để cùng slot trong Redis Cluster.

Mục tiêu của script:

1. Nếu đã thấy event ID, trả lại score đã ghi nhận trước đó mà không cộng nữa.
2. Nếu chưa thấy event ID, cộng score đúng một lần rồi ghi dấu vết trong một lần thực thi Lua.
3. Có TTL cho dấu vết để tránh giữ mọi event ID mãi mãi trong Redis.

### 7.1. Script minh họa

```lua
-- KEYS[1]: lb:{season26}:scores
-- KEYS[2]: lb:{season26}:event:match901-alice-win
-- ARGV[1]: member, vd "alice"
-- ARGV[2]: increment, vd "5"
-- ARGV[3]: ttlSeconds cua dau vet, vd "86400"

local ttl = tonumber(ARGV[3])
local delta = tonumber(ARGV[2])

if not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply('TTL must be a positive integer')
end

if not delta or delta ~= delta
   or delta == math.huge or delta == -math.huge then
    return redis.error_reply('increment must be finite')
end

if not ARGV[1] or ARGV[1] == '' then
    return redis.error_reply('member is required')
end

local previous = redis.call('GET', KEYS[2])
if previous then
    -- 0 = event da duoc ghi nhan
    return {0, previous}
end

local updatedScore = redis.call(
    'ZINCRBY', KEYS[1], ARGV[2], ARGV[1])

redis.call('SET', KEYS[2], updatedScore, 'EX', ttl)

-- 1 = event duoc ap dung lan dau
return {1, updatedScore}
```

Ví dụ, nếu `alice` có 10 điểm, lần đầu script nhận `eventId=match901-alice-win` và `delta=5`, score trở thành 15, dấu vết lưu kết quả `15`. Nếu client không nhận phản hồi và gửi lại **cùng event ID**, script nhận ra dấu vết và trả score của lần xử lý đầu mà không cộng tiếp.

Lua script được Redis thực thi theo cách không cho các lệnh khác chen ngang quá trình thực thi; vì thế hai request đồng thời mang cùng event ID không cùng vượt qua bước `GET` để cộng điểm. Đây là khác biệt quan trọng so với cách client tự gọi `GET marker` rồi `ZINCRBY` bằng hai request rời rạc.

**Đây là mẫu giáo dục, chưa phải cơ chế giao dịch bền vững hoàn chỉnh.** Các giới hạn cần xem kỹ:

- Redis script có tính nguyên tử **về cô lập thực thi**, nhưng **không có rollback cho mọi lỗi xảy ra sau một lệnh đã ghi**. Nếu `ZINCRBY` thành công nhưng lệnh `SET` sau đó lỗi, có thể có score đã tăng mà dấu vết chưa được lưu. Trong production phải kiểm tra kiểu dữ liệu, input, giới hạn score và điều kiện tài nguyên trước khi ghi; thiết kế đối soát cho lỗi khó tránh.
- Dấu vết bị xóa, hết `TTL` hoặc bị eviction sẽ cho phép cùng event được xử lý lại. Chọn TTL theo cửa sổ retry/replay; nghiệp vụ yêu cầu chống trùng lâu dài thường cần lưu event ID ở hệ thống bền vững.
- Dấu vết chỉ lưu score, **chưa so sánh payload**. Nếu vô tình tái sử dụng event ID cho member/delta khác, script sẽ bỏ qua sự kiện sau. Triển khai thật nên lưu fingerprint hoặc đầy đủ thông tin định danh và từ chối ID trùng nhưng nội dung không khớp.
- Hai khóa trong Redis Cluster phải thuộc cùng hash slot. Không dùng script đọc/ghi thêm key ngoài danh sách `KEYS` mà client đã truyền.
- Replication thường bất đồng bộ; failover có thể làm mất cả hoặc một phần trạng thái cần đối soát. Cơ chế script không biến Redis thành nguồn sự thật bền vững tuyệt đối cho điểm thưởng có giá trị tài chính.

### 7.2. Vì sao SET NX rồi ZINCRBY riêng không đủ?

Một cách triển khai dễ mắc lỗi:

```text
SET event:match901-alice-win 1 NX EX 86400
if OK:
    ZINCRBY leaderboard 5 alice
```

Nếu ứng dụng chết **sau khi tạo marker nhưng trước khi cộng điểm**, retry sẽ thấy marker tồn tại và không cộng nữa: điểm bị **thiếu**. Đảo thứ tự thành `ZINCRBY` trước rồi `SET NX` sau lại có cửa sổ **cộng trùng**.

Cần đưa kiểm tra, cập nhật và đánh dấu trong cùng một phạm vi xử lý nguyên tử, hoặc dùng mô hình nguồn sự thật/giao dịch bền vững với cơ chế phát lại và đối soát tương ứng.

## 8. Cập nhật có điều kiện: trần điểm, giới hạn dưới và phiên bản

### 8.1. Không cho score giảm dưới 0

Giả sử member có 2 điểm và một lệnh trừ 5 điểm đến. `ZINCRBY key -5 member` sẽ trả **-3**, vì Redis không có quy tắc “điểm phải không âm”.

Một giải pháp đơn giản trên máy chủ có thể dùng Lua để đọc score, tính score mới, kiểm tra điều kiện rồi ghi:

```lua
-- KEYS[1] = leaderboard
-- ARGV[1] = member
-- ARGV[2] = delta
local delta = tonumber(ARGV[2])
if not delta or delta ~= delta
   or delta == math.huge or delta == -math.huge then
    return redis.error_reply('invalid delta')
end

local current = tonumber(redis.call('ZSCORE', KEYS[1], ARGV[1]) or '0')
local updated = current + delta

if updated < 0 then
    return redis.error_reply('score cannot be negative')
end

return redis.call('ZADD', KEYS[1], tostring(updated), ARGV[1])
```

Script trên chỉ minh họa **vị trí cần kiểm tra điều kiện trong cùng thao tác máy chủ**. Cần bổ sung kiểm tra score đầu vào, giới hạn tràn/NaN, quyền cập nhật, hành vi khi member chưa có và cách trả score theo nhu cầu thực tế. Lưu ý kết quả `ZADD` là **số member mới được thêm**, không phải score mới; nếu API muốn trả score, phải trả `updated` sau khi ghi thành công.

Nếu có nhiều điều kiện như số lượt nhận thưởng còn lại, trạng thái tài khoản, hạn sử dụng sự kiện, quy tắc phải được xét cùng nhau; không ghép nhiều lời gọi client rồi giả định chúng nguyên tử.

### 8.2. WATCH / MULTI / EXEC

Một lựa chọn khác cho cập nhật dựa trên giá trị cũ là optimistic locking:

```text
WATCH leaderboard
current = ZSCORE leaderboard alice
newScore = validateAndCompute(current)
MULTI
ZADD leaderboard newScore alice
EXEC
```

Nếu khóa theo dõi bị thay đổi trước `EXEC`, transaction có thể bị hủy và ứng dụng phải đọc lại dữ liệu, tính lại, thử lại **có giới hạn**. `WATCH` theo dõi ở cấp Redis key, nên nhiều member dùng cùng một leaderboard cũng có thể gây xung đột. Nếu một key rất nóng, Lua script hoặc cơ chế khác có thể phù hợp hơn.

`WATCH` gắn với connection; khi connection mất, trạng thái theo dõi không thể tiếp tục từ connection khác như không có chuyện gì xảy ra. Đồng thời, nếu phản hồi `EXEC` mất sau khi transaction có thể đã chạy, ứng dụng vẫn cần xử lý kết quả **không xác định** và nguy cơ gửi lại thao tác không idempotent.

### 8.3. Đọc–ghi qua nhiều key

Ví dụ khi cộng điểm phải đồng thời cập nhật:

- ZSet bảng xếp hạng;
- Hash thống kê thắng/thua;
- Set event ID đã xử lý.

Ba phần dữ liệu đó không tự đồng bộ chỉ vì một trong các lệnh là `ZINCRBY`. Redis transaction/Lua có thể gom thao tác trong phạm vi hỗ trợ; Redis Cluster yêu cầu các key liên quan thuộc cùng hash slot. Nếu dữ liệu đi qua database ngoài Redis, cần thêm thiết kế transaction/outbox/idempotent consumer hoặc đối soát ở hệ thống nguồn.

## 9. Kiểu số thực và độ chính xác của score

Redis dùng **số thực dấu phẩy động độ chính xác kép** cho score ZSet. Điều này ảnh hưởng đến phép tính:

1. **Số nguyên nhỏ** thường biểu diễn chính xác.
2. **Phân số thập phân** như 0,1 không phải lúc nào cũng biểu diễn chính xác trong nhị phân.
3. **Số nguyên rất lớn** có thể mất độ chính xác đơn vị.
4. Các phép cộng rất nhỏ vào score rất lớn có thể không làm score thay đổi như mong đợi.

### 9.1. Cộng điểm phân số

```redis
ZADD demo:fraction 0 alice
ZINCRBY demo:fraction 0.1 alice
ZINCRBY demo:fraction 0.1 alice
ZINCRBY demo:fraction 0.1 alice
ZSCORE demo:fraction alice
```

Trong một số trường hợp, biểu diễn nội bộ hoặc kết quả hiển thị có thể cho một giá trị **gần 0,3**, không phải phép toán thập phân chính xác tuyệt đối. Không dùng so sánh số thực `score == 0.3` làm điều kiện tài chính quan trọng nếu không có thiết kế độ chính xác rõ ràng.

### 9.2. Giới hạn số nguyên chính xác

Với IEEE 754 double, các số nguyên nằm trong phạm vi khoảng **±2^53** được biểu diễn chính xác; vượt phạm vi này, không phải mọi số nguyên liên tiếp đều có thể biểu diễn khác nhau.

Ví dụ `2^53 = 9.007.199.254.740.992`. Nếu score đã rất lớn, cộng `1` có thể không còn tạo khác biệt như trên số nguyên tùy ý. Do đó, đừng dùng ZSet score làm bộ đếm chính xác cho các ID hoặc tổng tiền vượt phạm vi biểu diễn.

### 9.3. Tiền, điểm thưởng và thứ hạng

Nếu mỗi phần thưởng là 0,01 đơn vị tiền, có thể lưu **đơn vị nhỏ nhất** dưới dạng số nguyên (ví dụ 1 = một xu), đồng thời bảo đảm tổng tích lũy không vượt phạm vi số nguyên chính xác của double. Với giao dịch tài chính, nên dùng nguồn dữ liệu có kiểu decimal/chứng từ và ràng buộc nghiệp vụ phù hợp; Redis ZSet có thể là bảng xếp hạng/cache kết quả.

Score ảnh hưởng tới vị trí xếp hạng; hai số được làm tròn thành cùng score có thể thay đổi kết quả phân hạng so với tính toán thập phân chính xác. Với yêu cầu quan trọng, xác định quy tắc làm tròn/đơn vị ngay từ thiết kế.

## 10. Độ phức tạp và tác động hiệu năng

`ZINCRBY` có độ phức tạp **O(log N)**, với `N` là số member trong Sorted Set. Redis phải duy trì cấu trúc hỗ trợ sắp xếp khi score của member thay đổi. `ZSCORE` thường có chi phí trung bình gần **O(1)**; lấy thứ hạng hoặc khoảng member có chi phí phụ thuộc số lượng và phạm vi kết quả.

| Thao tác | Chi phí khái quát | Điều cần chú ý |
| --- | --- | --- |
| `ZINCRBY` | `O(log N)` | Cập nhật score và vị trí sắp xếp |
| `ZADD` | `O(log N)` cho mỗi member | Ghi score tuyệt đối |
| `ZSCORE` | Thường `O(1)` | Đọc một score |
| `ZCARD` | `O(1)` | Đếm số member |
| `ZRANGE ... WITHSCORES` | Tùy phần tử cần tìm và số trả về | Tránh lấy toàn bộ ZSet lớn |

Một Redis key thuộc **một hash slot** trong Cluster; một leaderboard đơn lẻ vì thế có thể trở thành **hot key** nếu hàng nghìn worker liên tục cộng điểm cùng lúc. `ZINCRBY` giúp tránh mất cập nhật nhưng không loại bỏ điểm nghẽn hiệu năng trên một node.

Các cách giảm tải tùy nhu cầu:

- Chỉ truy vấn top-K bằng phạm vi giới hạn thay vì đọc toàn bộ bảng xếp hạng.
- Phân vùng bảng điểm theo mùa giải, tenant, trò chơi hoặc loại sự kiện khi nghiệp vụ cho phép.
- Batch hoặc gộp các sự kiện ở tầng ứng dụng khi có thể chấp nhận độ trễ và có cơ chế chống trùng.
- Theo dõi latency, QPS, memory, throughput và sự phân bố tải Redis Cluster.
- Không đánh đổi tính đúng đắn lấy batching thiếu kiểm soát; tổng điểm phải có cơ chế đối soát nếu có sự kiện bị mất hoặc phát lại.

Lưu ý: **Pipelining chỉ giảm round trip**, không tự gộp nhiều lệnh thành một giao dịch nguyên tử. Pipeline gồm nhiều `ZINCRBY` vẫn có thể bị gửi trùng một phần nếu mất phản hồi; cần phân biệt hiệu năng với tính đúng đắn.

## 11. TTL, xóa member và tái tạo bảng điểm

TTL thông thường áp dụng cho **toàn Redis key** chứa ZSet:

```redis
ZADD leaderboard:daily 10 alice
EXPIRE leaderboard:daily 86400
ZINCRBY leaderboard:daily 5 alice
TTL leaderboard:daily
```

`ZINCRBY` cập nhật member trong một ZSet có sẵn thường **giữ TTL của key**. Không có TTL riêng cho mỗi member chỉ nhờ gọi `ZINCRBY`. Nếu khóa hết hạn, toàn bộ member và score đều biến mất; lần `ZINCRBY` sau có thể tạo ZSet mới với score bắt đầu từ 0.

Điều này quan trọng với bảng xếp hạng theo ngày:

- Đặt một key theo ngày, ví dụ `lb:daily:2026-11-29`; cần xác định múi giờ nghiệp vụ và thời hạn giữ dữ liệu.
- Nếu score cần được lưu lâu dài, không để việc hết TTL gây mất nguồn sự thật.
- Nếu member bị `ZREM` trong khi worker khác còn gửi sự kiện điểm, lần `ZINCRBY` sau có thể tạo lại member; cần quy tắc khóa/xóa theo trạng thái tài khoản.
- Nếu TTL đã hết mà sự kiện cũ bị retry, bảng điểm cũ có thể bị tạo lại ngoài dự kiến nếu không có kiểm tra thời gian/sự kiện.

Tương tự, `DEL leaderboard` sẽ xóa toàn ZSet. Khi `ZREM` xóa member cuối, khóa ZSet có thể không còn tồn tại. Thiết kế thời gian và tái tạo dữ liệu phải dựa trên **ngữ nghĩa nghiệp vụ**, không chỉ vào việc lệnh Redis có khả năng tạo khóa tự động.

## 12. Ví dụ Java với Lettuce

Ví dụ dùng Lettuce trên một Redis thử nghiệm tại `localhost:6379`. Chương trình thể hiện thao tác tạo bảng điểm, tăng score và đọc thứ hạng:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

public final class LeaderboardDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "demo:java:leaderboard";

            redis.del(key); // Chi xoa key demo trong moi truong thu nghiem
            redis.zadd(key, 10.0, "alice");
            redis.zadd(key, 7.0, "bob");

            Double newScore = redis.zincrby(key, 5.0, "alice");
            Double currentScore = redis.zscore(key, "alice");
            List<ScoredValue<String>> top =
                    redis.zrevrangeWithScores(key, 0, 9);

            System.out.println("New score: " + newScore);     // 15.0
            System.out.println("Current: " + currentScore);   // 15.0
            for (ScoredValue<String> entry : top) {
                System.out.println(entry.getValue()
                        + ": " + entry.getScore());
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Những điểm cần chú ý:

1. `zincrby` gửi một lệnh tăng điểm ở Redis; không cần `zscore` rồi `zadd` để thực hiện phép cộng.
2. `zscore` chỉ dành để đọc. Nếu member không tồn tại, client có thể trả giá trị null theo hợp đồng API cụ thể.
3. `zrevrangeWithScores` đọc bảng xếp hạng điểm cao trước; ví dụ chọn tối đa 10 member để không tải toàn bộ ZSet.
4. `Double` phản ánh bản chất score dấu phẩy động; các giá trị tiền/điểm chính xác cần quy tắc số học rõ ràng.
5. Đoạn mã này **chưa có idempotency**: gọi `zincrby` lần nữa cùng sự kiện sẽ tăng score lần nữa.

Trong ứng dụng Spring, có thể sử dụng `StringRedisTemplate.opsForZSet().incrementScore(key, member, delta)` cho thao tác tương ứng. Tên method, kiểu giá trị và cách xử lý null/exception phụ thuộc phiên bản thư viện; với logic production cần kiểm tra API đang dùng.

### 12.1. Nhiều thread cùng cộng điểm

Giả sử có 100 sự kiện hợp lệ, mỗi sự kiện cộng `1` cho cùng member. Nếu mỗi sự kiện **thực sự gửi đúng một lệnh `ZINCRBY` thành công** và không có lệnh khác thay score, kết quả cuối phải tăng 100. Không cần khóa `synchronized` dùng chung giữa các instance Java để bảo vệ riêng phép cộng này: Redis xử lý phép tăng trên máy chủ.

Tuy nhiên, nếu một event bị consumer nhận hai lần hoặc client tự retry sau timeout, điểm có thể tăng hơn 100. Nếu một event bị mất, điểm có thể thấp hơn 100. Muốn kiểm thử “đúng một lần theo event” phải kiểm tra **ID sự kiện và vòng đời xử lý**, không chỉ chạy nhiều thread.

## 13. Thiết kế kiểm thử tính đúng đắn

### 13.1. Kiểm thử cơ bản

Trong một môi trường Redis cô lập:

```redis
DEL test:zincrby
ZINCRBY test:zincrby 5 alice
ZINCRBY test:zincrby 7 alice
ZINCRBY test:zincrby -3 alice
ZSCORE test:zincrby alice
ZCARD test:zincrby
```

Kết quả cuối phải có `alice = 9` và một member trong tập. Đây là kiểm thử cho phép cộng có thứ tự, chưa phải kiểm thử đồng thời.

### 13.2. Kiểm thử nhiều worker

1. Tạo ZSet với `alice=0`.
2. Tạo 100 tác vụ **khác nhau**, mỗi tác vụ gửi một lệnh `ZINCRBY ... 1 alice`.
3. Bảo đảm 100 tác vụ đều được xác nhận gửi thành công đúng một lần.
4. Đọc `ZSCORE`; kỳ vọng 100.
5. Lặp với các delta âm/dương khác nhau, tính tổng mong đợi ở ứng dụng.

Trong kiểm thử, nếu một tác vụ timeout và không biết lệnh đã thực thi, **không tự coi lần đó là chưa chạy**. Muốn kiểm thử thuộc tính nguyên tử thuần túy, cần kiểm soát số lần gửi; muốn kiểm thử hệ thống thực, cần mô phỏng timeout/retry và xác thực cơ chế chống trùng.

### 13.3. Kiểm thử mất phản hồi

Kịch bản quan trọng hơn việc chỉ tắt Redis trước khi gửi lệnh:

1. Một event có ID `event-1001` được gửi tới Redis.
2. Redis thực thi tăng điểm thành công nhưng client không nhận được response.
3. Client hoặc message broker gửi lại **cùng event ID**.
4. Hệ thống cần xác nhận không cộng lần thứ hai nếu đã thiết kế idempotency.

Kiểm thử này có thể dùng môi trường cô lập với proxy mạng hoặc cơ chế fault injection phù hợp; không cần gây lỗi Redis production. Phải kiểm tra cả score và dấu vết event sau quá trình retry/khôi phục.

### 13.4. Kiểm thử điểm thập phân

Với score không nguyên, dùng kiểm tra sai số thích hợp trong test thay vì so sánh bằng nhau tuyệt đối cho mọi phép cộng dấu phẩy động. Nếu yêu cầu nghiệp vụ là số học chính xác, thay đổi cách biểu diễn dữ liệu và kiểm thử theo đơn vị nguyên phù hợp.

## 14. Giám sát và chẩn đoán lỗi cập nhật điểm

Khi phát hiện score sai, cần xác định vấn đề thuộc nhóm **mất cập nhật**, **sự kiện bị xử lý trùng**, **sự kiện bị mất**, **giới hạn số thực** hay **khôi phục/failover**.

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Kết quả thấp hơn tổng delta hợp lệ | Đọc–ghi `ZSCORE`/`ZADD` làm lost update; thiếu sự kiện; reset key | Kiểm tra trace các lệnh và vòng đời event |
| Kết quả cao hơn mong đợi | Retry `ZINCRBY`, consumer nhận lại event, event ID không ổn định | Đếm event ID duy nhất, dedupe hit, retry |
| Member “biến mất” hoặc score reset | `ZREM`, `DEL`, TTL, eviction, tái tạo key | Kiểm tra TTL/loại lệnh ghi, memory policy |
| Điểm có phần thập phân lạ | Sai số dấu phẩy động | Kiểm tra quy tắc serialize, delta, độ chính xác |
| Thứ hạng đổi dù score gần như giữ nguyên | Member khác thay score hoặc có tie | Đọc rank/top-K với score, xem thời điểm |
| Một bảng điểm có latency cao | Hot key, lượng cập nhật/đọc lớn | Latency, QPS, Redis Cluster slot, payload |
| Score thay đổi sau failover | Ghi chưa được sao chép/lưu bền theo yêu cầu | Replication, persistence, sự kiện failover, đối soát nguồn |

Nên gắn **event ID**, **member**, **delta**, **kết quả xử lý** và thời điểm vào log/trace với chính sách bảo vệ dữ liệu phù hợp. Không đưa từng event ID thành nhãn metric vì có thể làm cardinality tăng rất lớn. Các metric hữu ích gồm số lần retry, số event trùng, số lần cập nhật bị từ chối theo quy tắc, latency và chênh lệch khi đối soát với nguồn sự thật.

Không dùng `MONITOR` thường trực trong Redis production chỉ để theo dõi mọi lệnh: nó có thể gây chi phí đáng kể và làm lộ dữ liệu trong nội dung lệnh. Ưu tiên tracing/metric có kiểm soát.

## 15. Tình huống thực hành

### Tình huống A — Hai trận thắng đồng thời

Score của `alice` đang là 20. Một worker cộng 10 điểm, worker khác cộng 15 điểm. Cả hai thực thi đồng thời.

**Câu hỏi:** Vì sao `ZINCRBY` đủ để không mất phép cộng? Kết quả cuối là bao nhiêu khi cả hai lệnh thành công đúng một lần?

**Đáp án:** Vì mỗi lệnh cập nhật điểm ngay trong Redis, không có cặp đọc–ghi cạnh tranh. Score cuối là `45`, bất kể thứ tự hai phép cộng.

### Tình huống B — Một sự kiện được gửi hai lần

Một event thắng trận cộng 5 điểm đã chạy, nhưng response mất. Client retry cùng `ZINCRBY leaderboard 5 alice`.

**Câu hỏi:** Có thể tăng thêm lần nữa không? Cần bổ sung gì?

**Đáp án:** Có. `ZINCRBY` nguyên tử nhưng không idempotent. Cần event ID ổn định, dấu vết chống trùng và cơ chế cập nhật nguyên tử/đối soát.

### Tình huống C — Score không được âm

`bob` có 3 điểm. Một yêu cầu trừ 5 điểm đến đồng thời với yêu cầu cộng 2 điểm.

**Câu hỏi:** Gọi `ZSCORE` rồi kiểm tra, sau đó `ZINCRBY` có bảo đảm không âm không?

**Đáp án:** Không. Giá trị có thể thay đổi giữa lúc kiểm tra và cập nhật. Kiểm tra điều kiện và ghi phải nằm trong cùng phạm vi thực thi nguyên tử, với thứ tự xử lý và quy tắc khi không đủ điểm rõ ràng.

### Tình huống D — Tích điểm tiền tệ

Một hệ thống muốn lưu số tiền thưởng theo đơn vị 0,01, có thể tích lũy đến rất lớn.

**Câu hỏi:** Có nên dùng trực tiếp score double với các phép tăng 0,01 và coi là số dư chính xác?

**Đáp án:** Không. Số thực nhị phân có sai số; nên dùng đơn vị nhỏ nhất dưới dạng số nguyên trong giới hạn biểu diễn phù hợp, và quản lý giao dịch tại nguồn dữ liệu bền vững có kiểu dữ liệu/đảm bảo cần thiết.

### Tình huống E — Cập nhật score và trạng thái thành viên

Service chỉ muốn cộng điểm khi tài khoản đang `active` trong Hash, và đồng thời ghi dấu vết event ID.

**Câu hỏi:** Vì sao một `ZINCRBY` đơn lẻ chưa đủ?

**Đáp án:** Lệnh chỉ tăng score trong ZSet; nó không kiểm tra Hash và không lưu event ID. Cần logic kiểm tra/cập nhật cùng thao tác nguyên tử phù hợp và quy tắc Redis Cluster cho các key liên quan.

### Tình huống F — Reset bảng điểm theo ngày

Mỗi ngày dùng một leaderboard mới. Một sự kiện của ngày hôm qua đến muộn sau khi key cũ đã hết TTL.

**Câu hỏi:** Điều gì xảy ra nếu worker vẫn gọi `ZINCRBY oldKey delta member`?

**Đáp án:** Redis có thể tạo lại ZSet cũ chỉ với member đó, làm sai dữ liệu lịch sử. Cần kiểm tra kỳ/mốc thời gian sự kiện, TTL và chính sách xử lý event đến muộn trước khi cập nhật.

## 16. Checklist trước khi dùng ZINCRBY trong production

- [ ] Đã phân biệt `ZADD` ghi **giá trị tuyệt đối** và `ZINCRBY` **cộng delta**.
- [ ] Đã xác nhận member là duy nhất trong mỗi ZSet và score có thể âm hoặc phân số.
- [ ] Đã dùng `ZINCRBY` để tránh mất cập nhật cho các phép tăng độc lập trên cùng member.
- [ ] Không dùng `ZSCORE` + `ZADD` tách rời cho bài toán cộng điểm đồng thời.
- [ ] Đã quyết định hành vi khi member chưa tồn tại; cân nhắc `ZADD XX INCR` nếu chỉ muốn sửa member có sẵn.
- [ ] Đã xác định ngưỡng điểm, điều kiện chuyển trạng thái và cơ chế kiểm tra nguyên tử khi cần.
- [ ] Đã có event/request ID ổn định để chống cộng trùng khi timeout, retry hoặc message redelivery.
- [ ] Đã tính TTL, eviction, failover và thời gian lưu dấu vết idempotency.
- [ ] Đã đánh giá sai số score double, đơn vị tiền/điểm và giới hạn số nguyên chính xác.
- [ ] Đã quản lý cạnh tranh giữa tăng điểm, xóa member, reset leaderboard và truy vấn thứ hạng.
- [ ] Đã kiểm soát tải hot key, latency `O(log N)` và yêu cầu cùng hash slot khi dùng nhiều key trong Redis Cluster.
- [ ] Đã kiểm thử đồng thời, response bị mất, event trùng và đối soát theo nguồn sự thật.

**Ghi nhớ:** **`ZINCRBY` cập nhật score của một member theo delta trong một lệnh Redis nguyên tử**, vì vậy nhiều phép tăng hợp lệ cùng diễn ra không làm mất cập nhật theo cách đọc–ghi thủ công. Nhưng phép cộng này có thể xảy ra **nhiều lần** khi cùng sự kiện bị retry. Để có bảng điểm đáng tin cậy, hãy kết hợp `ZINCRBY` với định danh sự kiện, kiểm tra điều kiện nghiệp vụ, lựa chọn độ chính xác số, thiết kế lưu bền và cơ chế đối soát phù hợp.
