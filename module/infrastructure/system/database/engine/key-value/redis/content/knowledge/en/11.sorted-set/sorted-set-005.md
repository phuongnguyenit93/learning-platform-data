# ZRANK, ZREVRANK và cách xác định vị trí trong Redis Sorted Set

## 1. Tại sao cần xác định vị trí của một member?

Trong Redis, **Sorted Set (ZSet)** lưu các phần tử (*member*) duy nhất, mỗi phần tử gắn với một **score** kiểu số. Redis duy trì thứ tự theo score, nên cấu trúc này rất phù hợp để xây dựng bảng xếp hạng, hàng đợi ưu tiên, danh sách theo thời gian, chỉ số phân vị theo thứ tự hoặc tập dữ liệu cần lấy top-N.

Ví dụ, một hệ thống trò chơi lưu điểm:

```text
Key: game:season:2026:leaderboard

member       score
alice        120
bob           90
carol        120
dave          75
```

Ứng dụng Java có thể biết điểm của `alice` qua `ZSCORE`. Nhưng khi giao diện hỏi “Alice đang đứng thứ mấy?”, ta cần **vị trí** của member trong thứ tự Sorted Set. Redis cung cấp trực tiếp hai lệnh:

- **`ZRANK key member`:** vị trí trong thứ tự **score tăng dần**.
- **`ZREVRANK key member`:** vị trí trong thứ tự **score giảm dần**.

Bài học thuộc chương **Sorted Set** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, kết nối kiến thức thiết kế key, TTL, cache, giao dịch, Redis Cluster và Java client. Sau bài này, bạn sẽ biết cách đổi vị trí kỹ thuật 0-based thành thứ hạng nghiệp vụ, xử lý hòa điểm, hiển thị top-N và tránh sai lệch khi dữ liệu thay đổi đồng thời.

### Mục tiêu

1. Phân biệt score, member, **rank** và **reverse rank**.
2. Dự đoán thứ tự khi score bằng nhau, bao gồm quy tắc so sánh member.
3. Hiểu lệnh trả gì khi key/member không tồn tại hoặc sai kiểu dữ liệu.
4. Dùng `ZADD`, `ZSCORE`, `ZCARD`, `ZRANGE`, `ZRANK` và `ZREVRANK` để lập leaderboard.
5. Phân biệt thứ hạng duy nhất theo vị trí với xếp hạng cùng hạng khi hòa điểm.
6. Áp dụng trong Java với Lettuce, quan tâm đến atomicity, giới hạn tải và khả năng mở rộng.

## 2. Cấu trúc Sorted Set: score không phải rank

Một Sorted Set chứa các cặp `(member, score)`. **Member là duy nhất trong một key**, nhưng các member khác nhau **có thể có cùng score**. Khi gọi `ZADD` cho một member đã tồn tại, Redis cập nhật score của member ấy thay vì thêm một bản sao.

Ví dụ:

```redis
ZADD game:season:2026:leaderboard 120 alice 90 bob 120 carol 75 dave
```

Redis sắp xếp tăng dần theo **score**, và khi nhiều member có score bằng nhau, sắp xếp theo **thứ tự từ điển của byte member** (*binary lexicographical order*). Vì `alice` đứng trước `carol` khi so sánh byte, thứ tự tăng dần là:

| Chỉ số 0-based | Member | Score |
|---:|---|---:|
| 0 | `dave` | 75 |
| 1 | `bob` | 90 |
| 2 | `alice` | 120 |
| 3 | `carol` | 120 |

Khi đảo thứ tự toàn bộ tập, Redis đảo cả phần hòa điểm. Thứ tự giảm dần là:

| Chỉ số 0-based | Member | Score |
|---:|---|---:|
| 0 | `carol` | 120 |
| 1 | `alice` | 120 |
| 2 | `bob` | 90 |
| 3 | `dave` | 75 |

**Vị trí** (*position*) ở đây là vị trí của member trong **một thứ tự toàn phần**, chứ không chỉ là điểm số. Mặc dù `alice` và `carol` có cùng score, mỗi người vẫn chiếm một vị trí khác nhau vì Redis dùng member để phá hòa.

### 2.1. Score, vị trí và thứ hạng trên giao diện

| Khái niệm | Ví dụ `alice` | Giải thích |
|---|---|---|
| Score | 120 | Dữ liệu số được lưu cùng member |
| `ZRANK` | 2 | Vị trí theo score tăng dần, bắt đầu từ 0 |
| `ZREVRANK` | 1 | Vị trí theo score giảm dần, bắt đầu từ 0 |
| Vị trí giao diện giảm dần | 2 | `ZREVRANK + 1` |
| Thứ hạng hòa điểm (*competition rank*) | 1 | Cùng hạng với mọi member có score 120; cần tính riêng |

Lỗi thường gặp là tưởng `ZREVRANK` tự trả “hạng nhất = 1”. Thực tế **hạng nhất có reverse rank bằng 0**. Nếu sản phẩm hiển thị hạng theo số tự nhiên, ứng dụng phải cộng 1 và chỉ thực hiện khi member có tồn tại.

## 3. Cú pháp và giá trị trả về

### 3.1. ZRANK: vị trí tăng dần

```text
ZRANK key member [WITHSCORE]
```

`ZRANK` trả **số nguyên** là chỉ số của member trong thứ tự từ score thấp nhất đến cao nhất. Member có score thấp nhất có rank `0`; member cuối cùng có rank `ZCARD(key) - 1` nếu key không rỗng.

```redis
ZRANK game:season:2026:leaderboard dave
ZRANK game:season:2026:leaderboard bob
ZRANK game:season:2026:leaderboard alice
ZRANK game:season:2026:leaderboard carol
```

Kết quả lần lượt: `0`, `1`, `2`, `3`. Nếu score thể hiện “thời gian hoàn thành” và **thấp hơn là tốt hơn**, `ZRANK` có thể được dùng trực tiếp để tìm người về sớm nhất theo thứ tự tăng.

### 3.2. ZREVRANK: vị trí giảm dần

```text
ZREVRANK key member [WITHSCORE]
```

`ZREVRANK` trả chỉ số của member khi duyệt Sorted Set từ **score cao nhất đến thấp nhất**. Với cùng dữ liệu:

```redis
ZREVRANK game:season:2026:leaderboard carol
ZREVRANK game:season:2026:leaderboard alice
ZREVRANK game:season:2026:leaderboard bob
ZREVRANK game:season:2026:leaderboard dave
```

Kết quả lần lượt: `0`, `1`, `2`, `3`. Đây là lựa chọn phổ biến khi **điểm cao hơn nghĩa là vị trí tốt hơn**.

**Không nhầm:** chữ `REV` hoặc `REVRANK` đảo chiều của **toàn bộ thứ tự**, bao gồm quy tắc so sánh member khi các score bằng nhau. Không phải chỉ đổi dấu score, cũng không phải giữ nguyên thứ tự tên trong nhóm hòa điểm.

### 3.3. Tùy chọn WITHSCORE

Từ **Redis 7.2**, `ZRANK` và `ZREVRANK` hỗ trợ tùy chọn `WITHSCORE` để trả **cả vị trí và score** trong một lệnh:

```redis
ZRANK game:season:2026:leaderboard alice WITHSCORE
ZREVRANK game:season:2026:leaderboard alice WITHSCORE
```

Về mặt logic, kết quả là cặp `[rank, score]`; trong ví dụ, lần lượt là `[2, 120]` và `[1, 120]`. Cách biểu diễn chi tiết (array, số, chuỗi score và kiểu Java) tùy RESP2/RESP3 và client, vì vậy nên dùng API hoặc parser có hiểu cấu trúc phản hồi thay vì cắt chuỗi terminal.

Nếu Redis server **chưa hỗ trợ `WITHSCORE`**, ứng dụng có thể gọi riêng `ZRANK`/`ZREVRANK` và `ZSCORE`. Tuy nhiên, giữa hai lệnh, score/rank có thể đã thay đổi nếu có client khác cập nhật. Với dữ liệu yêu cầu hai kết quả thuộc **cùng một trạng thái**, hãy nâng phiên bản phù hợp hoặc dùng một Lua script/Redis Function ngắn trên cùng key.

### 3.4. Độ phức tạp

Theo mô hình dữ liệu Redis, `ZRANK` và `ZREVRANK` có độ phức tạp thời gian **O(log N)**, với `N` là số member trong Sorted Set. Chúng tra cứu vị trí dựa trên cấu trúc có thứ tự; không cần `ZRANGE key 0 -1` rồi tìm phần tử ở Java.

**O(log N)** không có nghĩa độ trễ cố định bất kể môi trường. Response time còn phụ thuộc network, tải CPU, số lượng lệnh đồng thời, Redis Cluster topology, GC ở Java và kích thước dữ liệu liên quan đến workload.

## 4. Member hoặc key không tồn tại: null khác số 0

Xét bốn tình huống:

| Trạng thái Redis | `ZRANK key member` | `ZREVRANK key member` |
|---|---|---|
| Sorted Set có member được hỏi | Số nguyên không âm | Số nguyên không âm |
| Sorted Set có nhưng **thiếu member** | Null reply | Null reply |
| **Key Sorted Set không tồn tại** | Null reply | Null reply |
| Key tồn tại nhưng là String, List, Hash… | Lỗi `WRONGTYPE` | Lỗi `WRONGTYPE` |

Ví dụ:

```redis
ZRANK game:season:2026:leaderboard unknown-user
ZREVRANK game:season:2026:leaderboard unknown-user
ZRANK game:season:2026:missing alice
ZREVRANK game:season:2026:missing alice
```

Cả bốn phản hồi đều là **null**, không phải `0`. Số `0` nghĩa là member đang ở đầu thứ tự của lệnh được gọi. Redis không dùng `-1` làm mã đặc biệt cho trường hợp thiếu ở hai lệnh này; nếu Java wrapper dùng `-1` làm sentinel, đó là quy ước **riêng của ứng dụng**.

Nếu phải biết “key thiếu” hay “key có nhưng member thiếu”, có thể dùng:

```redis
TYPE game:season:2026:leaderboard
EXISTS game:season:2026:leaderboard
ZCARD game:season:2026:leaderboard
ZSCORE game:season:2026:leaderboard unknown-user
```

Nhưng cần hiểu:

- `TYPE` cho biết `zset` hoặc `none`, cũng có thể là kiểu khác.
- `EXISTS` chỉ kiểm tra **key**, không kiểm tra member.
- `ZCARD` trả `0` nếu key Sorted Set không tồn tại, không chứng minh một ZSet rỗng đang được lưu.
- `ZSCORE` trả null khi thiếu member hoặc key, giống các lệnh rank về điểm này.
- Các lệnh riêng biệt có thể nhìn thấy **những thời điểm khác nhau**; Redis không tự coi toàn bộ chuỗi đọc này là snapshot nguyên tử.

Redis thường xóa luôn key Sorted Set khi phần tử cuối bị xóa, nên đừng thiết kế “key zset rỗng nhưng vẫn tồn tại” làm trạng thái nghiệp vụ cần lưu bằng thao tác thông thường. Nếu cần marker “bảng xếp hạng đã tạo nhưng chưa có ai”, dùng key metadata riêng hoặc nguồn dữ liệu chính.

## 5. Đọc trực tiếp bằng redis-cli

Để có kết quả tái hiện được, dùng namespace `lab:rank:` dành riêng cho bài tập:

```bash
redis-cli DEL lab:rank:board
redis-cli ZADD lab:rank:board 120 alice 90 bob 120 carol 75 dave

redis-cli ZRANK lab:rank:board dave
redis-cli ZRANK lab:rank:board alice
redis-cli ZREVRANK lab:rank:board carol
redis-cli ZREVRANK lab:rank:board alice
redis-cli ZRANK lab:rank:board missing

redis-cli ZCARD lab:rank:board
redis-cli ZSCORE lab:rank:board alice
```

Kết quả dự kiến:

| Lệnh | Kết quả | Giải thích |
|---|---|---|
| `ZRANK ... dave` | `0` | Score thấp nhất |
| `ZRANK ... alice` | `2` | Sau dave và bob theo chiều tăng |
| `ZREVRANK ... carol` | `0` | Cao nhất và đứng sau alice trong thứ tự tăng ở nhóm hòa |
| `ZREVRANK ... alice` | `1` | Cao thứ hai trong thứ tự giảm theo member |
| `ZRANK ... missing` | `(nil)` | Member không tồn tại |
| `ZCARD ...` | `4` | Có bốn member |
| `ZSCORE ... alice` | score `120` | Giá trị score, **không phải vị trí** |

Lệnh `--no-raw` giúp quan sát kiểu phản hồi rõ hơn khi debug `redis-cli`:

```bash
redis-cli --no-raw ZRANK lab:rank:board alice
redis-cli --no-raw ZRANK lab:rank:board missing
```

Không dựa vào khoảng trắng hay dấu ngoặc của đầu ra CLI để suy luận kiểu dữ liệu khi tích hợp qua client: giao thức RESP có Integer, Null và các dạng Aggregate khác nhau.

## 6. Chuyển rank 0-based sang thứ hạng hiển thị 1-based

Giả sử bảng điểm **cao là tốt**. Yêu cầu UI: “Alice đứng thứ mấy?”

\[
\text{displayPosition} =
\begin{cases}
\text{ZREVRANK}(key, member) + 1,&\text{nếu member tồn tại}\\
\text{không xếp hạng},&\text{nếu nhận null}
\end{cases}
\]

Ví dụ `ZREVRANK lab:rank:board alice` trả `1`, giao diện hiển thị **vị trí 2**. `ZREVRANK lab:rank:board missing` trả null nên giao diện hiển thị “Chưa xếp hạng”, **không** hiển thị “hạng 1”.

Nếu điểm **thấp là tốt**, ví dụ thời gian chạy đua tính bằng mili-giây, dùng:

\[
\text{displayPosition} = \text{ZRANK}(key, member) + 1
\]

cho các member tồn tại. Số thứ tự hiển thị luôn phụ thuộc vào **quy tắc tốt/xấu của score trong nghiệp vụ**, không mặc định mọi ZSet đều phải dùng `ZREVRANK`.

### 6.1. Khi cần hiển thị thứ hạng bằng tiếng Việt

Một API có thể định nghĩa:

```json
{
  "userId": "alice",
  "score": 120,
  "position": 2,
  "rankBasis": "score-desc-member-desc",
  "rankKind": "ordinal"
}
```

Quy ước `rankKind: "ordinal"` nói rằng mỗi member có **một vị trí riêng**, kể cả hòa score. Đặt quy ước rõ ràng giúp frontend, database và backend Java không diễn giải hai người cùng điểm thành hai hạng nhất khi dữ liệu Redis thực sự phân biệt vị trí của họ.

## 7. Score bằng nhau: quy tắc phá hòa là gì?

Trong Redis Sorted Set, thứ tự khi score bằng nhau là **thứ tự từ điển nhị phân của member**:

- Theo chiều **tăng** (`ZRANK`): member có giá trị byte nhỏ hơn đứng trước.
- Theo chiều **giảm** (`ZREVRANK`): thứ tự từ điển nhị phân được đảo ngược.

Ví dụ:

```redis
ZADD lab:rank:tie 100 user:a 100 user:b 100 user:c
ZRANGE lab:rank:tie 0 -1 WITHSCORES
ZRANGE lab:rank:tie 0 -1 REV WITHSCORES
```

Với cùng score 100:

```text
Tăng: user:a, user:b, user:c
Giảm: user:c, user:b, user:a
```

Quy tắc so sánh này không tự tính theo ngôn ngữ con người hay chuẩn locale. Chữ hoa, chữ thường, dấu tiếng Việt và byte Unicode/UTF-8 có thể dẫn đến thứ tự khác thứ tự người dùng mong đợi. Bởi vậy:

1. Dùng **member ID ổn định** thay vì tên hiển thị để tránh đổi thứ hạng khi người dùng đổi tên.
2. Chuẩn hóa cách tạo member giữa các service/serializer; không để ứng dụng A ghi một dạng Unicode, ứng dụng B đọc dạng khác.
3. Nếu cần phá hòa theo thời gian đạt điểm hoặc quy tắc ưu tiên nghiệp vụ, **không dựa ngầm** vào thứ tự byte của user ID.

### 7.1. Redis rank không đồng nghĩa đồng hạng

Trong thể thao hoặc bảng điểm, khi hai người cùng 120 điểm, sản phẩm có thể muốn cả hai cùng **hạng 1**, người tiếp theo 90 điểm là **hạng 3**. Đây là *competition ranking* (kiểu 1, 1, 3), khác với thứ tự 1, 2, 3, 4 mà `ZREVRANK + 1` tạo ra.

Với ví dụ `alice=120`, `carol=120`, `bob=90`, `dave=75`:

| Member | Score | Vị trí ordinal theo ZREVRANK + 1 | Competition rank |
|---|---:|---:|---:|
| carol | 120 | 1 | 1 |
| alice | 120 | 2 | 1 |
| bob | 90 | 3 | 3 |
| dave | 75 | 4 | 4 |

Đừng gọi `ZREVRANK` rồi chỉ “gộp hiển thị” các hạng bằng cách đoán từ rank; nếu sản phẩm cần **hạng chia sẻ**, phải dùng một phép tính khác.

### 7.2. Tính competition rank từ số người có điểm cao hơn

Với **score càng cao càng tốt**, công thức là:

\[
\operatorname{competitionRank}(m)
= 1 + \#\{x: score(x) > score(m)\}
\]

Ở Redis, với score của `alice` là 120:

```redis
ZCOUNT lab:rank:board (120 +inf
```

Ký hiệu `(120` nghĩa là **cận dưới loại trừ 120**; `+inf` là vô cực dương. Kết quả là số member có score **lớn hơn 120**, tức `0`, nên competition rank của alice và carol đều bằng `1`.

Với bob có score 90:

```redis
ZCOUNT lab:rank:board (90 +inf
```

Kết quả `2` vì alice và carol cao điểm hơn bob; bob có competition rank `3`.

Nếu muốn áp dụng cho một member bất kỳ:

1. Gọi `ZSCORE key member` để lấy score, hoặc kiểm tra member có tồn tại.
2. Đếm số member có score cao hơn bằng `ZCOUNT key (score +inf`.
3. Cộng 1, chuyển thành số hạng nghiệp vụ.

**Lưu ý race condition:** hai lệnh `ZSCORE` và `ZCOUNT` có thể nhìn thấy hai trạng thái khác nhau khi có client cập nhật bảng. Với yêu cầu kết quả nhất quán tại cùng thời điểm, dùng script ngắn trên cùng Redis key hoặc thiết kế đọc snapshot.

### 7.3. Competition rank, dense rank và ordinal rank

Ba kiểu xếp hạng phổ biến:

| Kiểu | Score 120, 120, 90, 75 | Cách hiểu |
|---|---|---|
| **Ordinal / vị trí duy nhất** | 1, 2, 3, 4 | Có phá hòa bằng member; tương ứng `ZREVRANK + 1` |
| **Competition** | 1, 1, 3, 4 | Hòa điểm cùng hạng, hạng tiếp theo có khoảng trống |
| **Dense** | 1, 1, 2, 3 | Hòa điểm cùng hạng, hạng tiếp theo không có khoảng trống |

Redis `ZRANK`/`ZREVRANK` trả **ordinal vị trí**, không trực tiếp trả dense rank. Muốn tính dense rank cần biết số **giá trị score khác nhau** cao hơn score hiện tại; Redis ZSet không cung cấp một lệnh `ZDENSERANK` tương đương. Có thể dùng cấu trúc dữ liệu phụ hoặc tổng hợp theo workload, nhưng cần đồng bộ đúng khi score cập nhật và member bị xóa.

## 8. ZRANK, ZREVRANK, ZRANGE và ZCARD phối hợp ra sao?

| Nhu cầu | Lệnh | Điểm cần lưu ý |
|---|---|---|
| Xem vị trí tăng dần của một member | `ZRANK key member` | 0-based, thấp trước |
| Xem vị trí giảm dần của một member | `ZREVRANK key member` | 0-based, cao trước |
| Lấy score của một member | `ZSCORE key member` | Không phải rank |
| Đếm tổng số member | `ZCARD key` | Trả 0 nếu key không có |
| Lấy nhóm thấp nhất | `ZRANGE key 0 9 WITHSCORES` | Từ rank 0 đến 9 theo chiều tăng |
| Lấy top 10 điểm cao nhất | `ZRANGE key 0 9 REV WITHSCORES` | Cú pháp thống nhất từ Redis 6.2 |
| Lấy member từ vị trí 11 đến 20 theo điểm cao | `ZRANGE key 10 19 REV WITHSCORES` | Chỉ số vẫn 0-based |
| Số member có score cao hơn score s | `ZCOUNT key (s +inf` | Cận dưới loại trừ; phục vụ competition rank |
| Số member có score thấp hơn score s | `ZCOUNT key -inf (s` | Dùng khi score nhỏ tốt hơn |

### 8.1. Tính hai vị trí khi dữ liệu không thay đổi

Với `N = ZCARD(key)`, nếu member có mặt và tập **không đổi**:

\[
\operatorname{ZRANK}(m)
+ \operatorname{ZREVRANK}(m) = N - 1
\]

Hay:

\[
\operatorname{ZREVRANK}(m) = N - 1 - \operatorname{ZRANK}(m)
\]

Ví dụ `N = 4`, alice có `ZRANK = 2` nên `ZREVRANK = 4 - 1 - 2 = 1`.

Đây chỉ là **đẳng thức cho một trạng thái Sorted Set xác định**. Nếu Java gọi `ZCARD`, sau đó client khác `ZADD` hoặc `ZREM`, rồi Java gọi `ZRANK`, kết quả có thể không còn thỏa công thức vì hai lệnh quan sát các thời điểm khác nhau. Khi đã có `ZREVRANK`, thường nên gọi **trực tiếp** thay vì tự tính từ nhiều request.

### 8.2. Lấy top-N

```bash
redis-cli ZRANGE lab:rank:board 0 2 REV WITHSCORES
```

Với dữ liệu bốn người, kết quả logic:

```text
carol 120
alice 120
bob    90
```

Lệnh `ZRANGE` trả **danh sách member** (và score nếu yêu cầu), không kèm một trường rank tự động cho mỗi member. Khi hiển thị trang đầu 0–2, ứng dụng có thể gán vị trí 1, 2, 3 theo thứ tự. Với trang thứ hai bắt đầu từ offset `10`, vị trí hiển thị bắt đầu từ `11`. Nhưng đây vẫn là ordinal rank; nếu muốn đồng hạng, phải tính ranking riêng.

Các lệnh `ZREVRANGE` và `ZRANGEBYSCORE` vẫn xuất hiện trong code cũ, nhưng từ Redis 6.2, cú pháp `ZRANGE` có các tùy chọn như `REV` và `BYSCORE` giúp thống nhất nhiều trường hợp. Khi dùng server cũ, kiểm tra tính năng được hỗ trợ theo release.

### 8.3. Lấy các member lân cận một người

Ví dụ người dùng muốn xem “hai người ngay trên và ngay dưới tôi”:

1. Gọi `ZREVRANK key alice` → vị trí 1.
2. Xác định đoạn `start = max(0, rank - 2)`, `stop = rank + 2`.
3. Gọi `ZRANGE key start stop REV WITHSCORES`.
4. Chuyển chỉ số sang 1-based khi hiển thị.

Với dữ liệu nhỏ, thao tác đơn giản. Tuy nhiên, **hai lệnh riêng** có thể gặp race nếu điểm của các member cập nhật ở giữa. Nếu tính chính xác của cửa sổ lân cận quan trọng, dùng Lua script/Redis Function ngắn để lấy rank và cửa sổ trong cùng lần thực thi, hoặc định nghĩa rõ dữ liệu hiển thị chỉ mang tính gần thời gian thực.

## 9. Score thay đổi thì rank thay đổi thế nào?

`ZADD` có thể sửa score của member đã có. `ZINCRBY` cộng thêm vào score hiện tại. Mỗi khi score thay đổi, thứ tự được cập nhật trong Sorted Set và rank có thể thay đổi dù member không bị xóa hay thêm.

Giả sử bob đang có 90 điểm, thấp hơn alice/carol:

```redis
ZREVRANK lab:rank:board bob
ZADD lab:rank:board 150 bob
ZREVRANK lab:rank:board bob
ZSCORE lab:rank:board bob
```

Trước cập nhật, bob có reverse rank `2` (vị trí hiển thị 3). Sau khi đạt 150, bob đứng đầu và reverse rank là `0`; score mới là 150. Hạng của **những member khác** cũng có thể bị thay đổi dù score của họ không đổi.

Với `ZINCRBY`:

```redis
ZINCRBY lab:rank:board 10 alice
ZREVRANK lab:rank:board alice
```

Vì alice từ 120 lên 130, trong dữ liệu đã có bob 150, alice 130, carol 120, dave 75: alice có reverse rank 1.

**Kết luận:** rank là một **thuộc tính suy ra từ toàn bộ tập** tại thời điểm truy vấn, không phải một field cố định lưu riêng cho mỗi người. Nếu cache rank theo user, phải có chiến lược invalidation vì một cập nhật score của người khác cũng có thể thay đổi rank của user ấy.

### 9.1. Khi member bị thêm hoặc xóa

```redis
ZADD lab:rank:board 200 erin
ZREM lab:rank:board dave
ZCARD lab:rank:board
```

Thêm một người điểm cao có thể đẩy các thứ hạng giảm dần phía sau xuống một bậc; xóa một member có thể kéo các vị trí khác lên. `ZREM` trên member không tồn tại trả 0; `ZREVRANK` của member đó sau khi bị xóa trả null. Khi ZSet không còn member, Redis xóa key; cần xử lý trường hợp null tương ứng.

## 10. Race condition và tính nguyên tử của việc đọc rank

Mỗi lệnh `ZRANK`/`ZREVRANK` được thực thi nguyên tử với trạng thái key tại lúc server xử lý lệnh. Nhưng chuỗi nhiều lệnh không mặc nhiên tạo ra snapshot:

```text
Thời gian        Client A                         Client B
t1              ZREVRANK board alice -> 1
t2                                               ZADD board 300 zed
t3              ZCARD board -> 5
t4              Hiển thị rank=1, N=5
```

Ở thời điểm t3, alice có thể đã dịch từ reverse rank 1 sang 2, nhưng A vẫn giữ rank cũ. Không có Redis bug; hai quan sát được thực hiện ở hai thời điểm khác nhau.

### 10.1. Cách xử lý theo mức yêu cầu

| Yêu cầu | Cách xử lý hợp lý |
|---|---|
| Hiển thị leaderboard gần thời gian thực, chấp nhận vài mili-giây lệch | Gọi lệnh riêng, chấp nhận kết quả thay đổi |
| Cần **rank + score cùng lúc** | `ZREVRANK key member WITHSCORE` khi server hỗ trợ |
| Cần **rank + tập lân cận** trên cùng snapshot | Script ngắn dùng `ZREVRANK` và `ZRANGE REV` trong cùng lần thực thi |
| Cần kết quả lịch sử tại mốc thời gian cụ thể | Tạo snapshot hoặc bảng xếp hạng theo phiên bản/thời gian |
| Cần thay đổi score theo điều kiện nghiệp vụ | Dùng lệnh nguyên tử phù hợp, script hoặc optimistic transaction, kèm idempotency |

### 10.2. Ví dụ Lua đọc rank và cửa sổ lân cận

Script này trả mã trạng thái, rank 0-based và danh sách member/score quanh member. Nó chỉ hoạt động trên **một key**, phù hợp Redis Cluster khi key thuộc một primary:

```lua
-- KEYS[1] = Sorted Set key
-- ARGV[1] = member cần tìm
-- ARGV[2] = số người lân cận mỗi phía, giới hạn từ 0 đến 10
local radius = tonumber(ARGV[2])
if not radius or radius < 0 or radius > 10 or radius % 1 ~= 0 then
    return redis.error_reply('invalid radius')
end

local rank = redis.call('ZREVRANK', KEYS[1], ARGV[1])
if rank == false then
    return {0}  -- Member không có; mã kết quả của ứng dụng
end

local startIndex = math.max(0, rank - radius)
local stopIndex = rank + radius
local members = redis.call(
    'ZRANGE', KEYS[1], startIndex, stopIndex, 'REV', 'WITHSCORES'
)

return {1, rank, members}
```

Giá trị `rank = 0` trong Lua là **truthy**, vì thế chỉ kiểm tra null reply được Redis Lua biểu diễn bằng `false`, không dùng `if not rank` rồi nhầm 0 thành không tồn tại theo thói quen từ một số ngôn ngữ khác. Kết quả `{0}` là một **quy ước của script**, không phải phản hồi gốc của `ZREVRANK`.

Script không có ghi, nhưng vẫn chiếm thời gian trên luồng xử lý Redis trong lúc thực thi. Giới hạn `radius <= 10` để tránh yêu cầu trả quá nhiều phần tử và không dùng các script quét toàn bộ ZSet trên hệ thống đang chịu tải.

### 10.3. Trường hợp cần competition rank nhất quán

Nếu cần đồng hạng theo score, có thể đưa `ZSCORE` và `ZCOUNT` vào một script đọc:

```lua
local score = redis.call('ZSCORE', KEYS[1], ARGV[1])
if score == false then
    return false
end
local higher = redis.call('ZCOUNT', KEYS[1], '(' .. score, '+inf')
return higher + 1
```

Script đọc score và đếm số member cao điểm hơn trong **một trạng thái nhất quán trên Redis server**, tránh khoảng trống giữa hai request. Mẫu giả định score hữu hạn thông thường và giá trị do `ZSCORE` trả có thể dùng làm biên điểm; nếu hệ thống cho phép score vô cực hoặc những định dạng đặc biệt, cần thử và xử lý riêng. Nếu yêu cầu dense rank, cách này **không** cho kết quả dense rank.

## 11. Dùng Sorted Set cho các nghiệp vụ khác nhau

### 11.1. Leaderboard theo điểm

```text
Key: leaderboard:{season-2026}:global
Member: userId ổn định
Score: điểm tích lũy
Thứ tự: giảm dần -> ZREVRANK
```

Những quyết định cần có: điểm hòa xử lý thế nào, điểm có thể âm không, thứ hạng cập nhật tức thời hay theo chu kỳ, key có hết hạn sau mùa giải hay không, và quyền sửa score của người dùng được kiểm soát ra sao.

### 11.2. Bảng chạy đua theo thời gian

```text
Key: race:2026-11-29:finish-time
Member: runnerId
Score: thời gian hoàn thành tính bằng milli-giây
Thứ tự: tăng dần -> ZRANK
```

Thời gian thấp hơn là tốt hơn. Nếu hai vận động viên hoàn thành cùng số milli-giây, Redis phá hòa bằng member, **không tự xác định** theo thời điểm người đó vượt vạch. Nếu bài toán bắt buộc xác định thứ tự thực bằng timestamp hoặc photo-finish, cần lưu thêm dữ liệu và thiết kế tie-break theo nghiệp vụ.

### 11.3. Lịch xử lý ưu tiên hoặc job theo deadline

```text
Key: queue:due:jobs
Member: jobId
Score: deadline epoch milli-giây
Thứ tự: tăng dần -> ZRANK / ZRANGE theo score
```

`ZRANK` cho biết job hiện đang ở vị trí nào theo deadline, nhưng **không phải lệnh claim/ACK job** và không thay thế cơ chế queue bền vững. Khi nhiều worker xử lý cùng job, cần thiết kế nhận tác vụ nguyên tử, retry, timeout và idempotency. Để lấy job đến hạn, thường cần truy vấn theo **score** hơn là chỉ quan tâm rank.

## 12. Java Lettuce: đọc rank đúng kiểu và xử lý null

Với Lettuce và `RedisCommands<String, String>`, các phương thức cơ bản gồm:

```java
Long lowToHigh = redis.zrank("lab:rank:board", "alice");
Long highToLow = redis.zrevrank("lab:rank:board", "alice");
Double score = redis.zscore("lab:rank:board", "alice");
Long total = redis.zcard("lab:rank:board");
```

Thông thường, `zrank` và `zrevrank` trả `Long` hoặc `null`, nên **không unbox sang `long` trước khi kiểm tra null**. `zscore` trả `Double` hoặc null; chú ý giá trị score dạng floating-point, không thay cho thứ hạng.

### 12.1. Ví dụ Java chạy trọn vẹn

Ví dụ giả định ứng dụng đã cài Lettuce tương thích và Redis có tại `127.0.0.1:6379`:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;
import io.lettuce.core.ScoredValue;

public class SortedSetRankDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "lab:java:rank:board";

            redis.del(key);  // Chỉ xóa dữ liệu lab!
            redis.zadd(key, 120.0, "alice");
            redis.zadd(key, 90.0, "bob");
            redis.zadd(key, 120.0, "carol");
            redis.zadd(key, 75.0, "dave");

            Long rank = redis.zrevrank(key, "alice");
            if (rank == null) {
                System.out.println("Alice chưa có trong bảng xếp hạng");
            } else {
                System.out.println("Vị trí Alice: " + (rank + 1L));
            }

            Long unknownRank = redis.zrank(key, "missing");
            System.out.println(unknownRank == null); // true

            Double aliceScore = redis.zscore(key, "alice");
            System.out.println(aliceScore); // 120.0

            List<ScoredValue<String>> top =
                    redis.zrevrangeWithScores(key, 0, 2);
            for (int i = 0; i < top.size(); i++) {
                ScoredValue<String> item = top.get(i);
                System.out.printf(
                    "Top %d: %s - %.1f%n",
                    i + 1, item.getValue(), item.getScore()
                );
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Với dữ liệu được tạo, top ba theo score giảm dần lần lượt là carol, alice, bob. Client API `zrevrangeWithScores` có thể giúp đọc top-N mà không cần tự giải mã raw RESP; tên phương thức và kiểu trả về nên được kiểm tra với phiên bản Lettuce thực tế của dự án.

### 12.2. Cẩn thận khi biến null thành số

**Sai:**

```java
long rank = redis.zrevrank(key, member); // NPE nếu Redis trả nil
return rank + 1;
```

**Đúng hơn:**

```java
Long rank = redis.zrevrank(key, member);
return rank == null ? null : rank + 1L;
```

Ví dụ thứ hai dùng `null` để biểu thị “không có vị trí”; API bên ngoài có thể chọn một kiểu dữ liệu rõ ràng hơn, chẳng hạn `OptionalLong`, `RankResult(found, position, score)` hoặc HTTP 404 tùy nghiệp vụ. Không gộp **Redis timeout/WRONGTYPE/ACL error** thành “chưa xếp hạng”: đây là lỗi hạ tầng/schema khác với member thiếu.

### 12.3. Score, codec và độ chính xác

Redis Sorted Set lưu score dưới dạng số thực dấu phẩy động 64-bit. Số nguyên trong phạm vi **±2^53** có thể biểu diễn chính xác như score; khi vượt phạm vi này, các số nguyên liên tiếp không phải luôn phân biệt được.

Nếu dùng timestamp tính bằng mili-giây, phải kiểm tra phạm vi và quy tắc đồng bộ thời gian giữa các service; nếu dùng tiền hoặc dữ liệu đòi hỏi thập phân chính xác, không mặc định score dạng `double` đáp ứng yêu cầu. Với score sinh từ API Java, hãy từ chối giá trị NaN, kiểm tra miền hợp lệ và thống nhất cách chuẩn hóa dữ liệu.

Đừng lưu một đại lượng dạng double rồi so sánh kết quả bằng equality tùy tiện trong ứng dụng. Redis quyết định thứ tự theo score đã được lưu; một lỗi làm tròn trước khi gửi có thể khiến hai member đáng lẽ khác điểm lại hòa nhau hoặc thứ tự đảo.

## 13. Thiết kế leaderboard lớn: chi phí, hot key và Redis Cluster

Với nhiều triệu member, `ZRANK`/`ZREVRANK` là lựa chọn đúng để tra vị trí một người: độ phức tạp **O(log N)**, thay vì lấy toàn bộ ZSet rồi tìm tuyến tính ở Java. Nhưng một leaderboard lớn và bị truy cập liên tục vẫn có thể trở thành **big key** hoặc **hot key**.

### 13.1. Không tải cả bảng chỉ để lấy vị trí

**Không nên:**

```redis
ZRANGE leaderboard:global 0 -1 REV WITHSCORES
```

Nếu có hàng triệu member, một response rất lớn có thể làm tăng Redis CPU/network, buffer client, Java heap và latency của các lệnh khác.

**Nên:**

- Lấy vị trí một user bằng `ZREVRANK key userId`.
- Lấy top-N bằng `ZRANGE key 0 N-1 REV WITHSCORES`, với N có giới hạn.
- Lấy cửa sổ lân cận một user theo rank rồi `ZRANGE` một đoạn nhỏ.
- Dùng `ZCARD` khi thật sự cần tổng số member; không tải toàn bộ để đếm.
- Theo dõi payload trả về và tần suất request theo key; cân nhắc cache top-N ngắn hạn nếu độ trễ dữ liệu cho phép.

### 13.2. Một Sorted Set nằm trên một hash slot

Redis Cluster phân phối **key**, không tự chia phần tử của **một Sorted Set** qua nhiều primary. Mọi thao tác vào cùng key leaderboard thuộc về primary sở hữu hash slot của key đó. Tăng số node không tự chia một leaderboard toàn cục khổng lồ.

Nếu cần phân tán, có thể tạo leaderboard theo region, tenant, season hoặc game mode:

```text
leaderboard:{season2026}:region:vn
leaderboard:{season2026}:region:sg
leaderboard:{season2026}:region:us
```

**Cảnh báo thiết kế:** ví dụ trên dùng cùng hash tag `{season2026}` nên các key vẫn rơi vào **cùng slot**. Nếu mục tiêu là trải tải qua các primary, cần chọn hash tag phù hợp với đơn vị phân vùng, chẳng hạn:

```text
leaderboard:{season2026-vn}:global
leaderboard:{season2026-sg}:global
leaderboard:{season2026-us}:global
```

Khi chia leaderboard theo vùng, hạng từng vùng tính dễ hơn nhưng **hạng toàn cầu không thể lấy bằng ZREVRANK trên một shard**. Muốn hạng toàn cầu phải tổng hợp hoặc duy trì một chỉ số khác, đồng thời chấp nhận chi phí đồng bộ và nhất quán. Đừng chia key nếu bài toán bắt buộc một bảng xếp hạng toàn cục nhất quán tức thời mà chưa có thiết kế thay thế.

### 13.3. Top-N và phân trang dưới cập nhật đồng thời

Giả sử UI tải trang đầu bằng `ZRANGE key 0 9 REV`, rồi trang sau bằng `ZRANGE key 10 19 REV`. Nếu điểm của một người tăng mạnh giữa hai lượt, thứ tự có thể dịch chuyển, dẫn đến member **bị lặp hoặc bị bỏ qua** giữa các trang.

Đó là giới hạn tự nhiên của **offset pagination trên tập có thứ tự động**, không riêng Redis. Nếu cần trải nghiệm ổn định, có thể:

- Chốt snapshot leaderboard theo vòng thi/phiên bản.
- Đưa mốc thời gian cập nhật vào response và chấp nhận eventual consistency có mô tả.
- Dùng cursor theo score và member với logic tie-break phù hợp, không chỉ dựa vào score nếu có nhiều người hòa điểm.
- Giới hạn số trang truy cập sâu; theo dõi độ trễ với các truy vấn cửa sổ lớn.

Không giả định `ZSCAN` trả dữ liệu theo thứ tự score: `ZSCAN` dùng để quét theo cursor, không phải lệnh phân trang theo hạng.

## 14. TTL và vòng đời bảng xếp hạng

Redis TTL thường đặt ở **cấp key Sorted Set**, không tự áp dụng riêng cho từng member. Ví dụ:

```redis
EXPIRE lab:rank:board 3600
TTL lab:rank:board
ZREVRANK lab:rank:board alice
```

Khi TTL hết, key bị xóa và `ZREVRANK` trả null cho mọi member. Một lệnh `ZADD` thông thường cập nhật member **không tự xóa TTL hiện có** của key; nhưng nếu key đã hết hạn trước khi `ZADD` chạy, Redis tạo một key mới và nó không tự kế thừa TTL đã mất.

Đối với leaderboard theo mùa giải:

1. Đặt tên key có version/season rõ ràng, ví dụ `leaderboard:season:2026`.
2. Xác định khi nào **ngừng ghi** và bảng được chốt.
3. Nếu cần audit hay đối soát sau mùa giải, không dùng TTL quá ngắn làm mất dữ liệu nguồn.
4. Chọn persistence, backup/restore và chiến lược Redis replica theo RPO/RTO.
5. Có quy trình tái tạo từ nguồn sự kiện/điểm đáng tin cậy nếu Redis chỉ là bộ chỉ số phát sinh.

**Rank không phải bảo đảm bền vững của dữ liệu.** Redis trả thứ hạng đúng theo state hiện có, nhưng dữ liệu có thể thay đổi hoặc bị mất sau sự cố nếu persistence/replication không đáp ứng yêu cầu.

## 15. Những lỗi phổ biến khi sử dụng ZRANK và ZREVRANK

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Người điểm cao nhất hiển thị “hạng 0” | Dùng trực tiếp rank 0-based | Cộng 1 sau khi kiểm tra khác null |
| User chưa tham gia lại hiển thị “hạng 1” | Gộp null thành 0 rồi cộng 1 | Phân biệt missing và rank 0 |
| Hai user cùng điểm nhưng có vị trí khác nhau | Redis phá hòa bằng member | Xác định ordinal/competition/dense rank theo nghiệp vụ |
| Hòa điểm bị sắp theo chữ hoa/lowercase bất ngờ | So sánh lexicographic theo byte, không theo locale | Dùng member ID ổn định; tie-break tường minh |
| Score đổi nhưng rank cache không đổi | Rank của user khác cũng bị tác động khi ZADD | Invalidate hoặc TTL cache rank, kiểm tra SLO về độ mới |
| ZRANK trả null dù user có trong database | Redis key chưa được ghi, đã hết TTL hoặc user bị ZREM | Kiểm tra nguồn dữ liệu, key và TTL |
| `WRONGTYPE` | Dùng key cho String/Hash/List, không phải Sorted Set | Kiểm tra `TYPE`, namespace và serializer |
| `ZCARD - 1 - ZRANK` ra kết quả sai | Tập thay đổi giữa các lệnh | Dùng trực tiếp `ZREVRANK` hoặc snapshot |
| Lệnh WITHSCORE bị từ chối | Redis version không hỗ trợ cú pháp | Kiểm tra Redis version; dùng ZSCORE riêng hoặc script |
| Trang kết quả có user lặp/thiếu | Offset pagination khi bảng thay đổi | Dùng snapshot hoặc cursor ổn định |
| Một key leaderboard gây nóng primary | Big/hot key trong Redis Cluster | Giới hạn top-N, cache, đo tải; thiết kế phân vùng khi cần |
| Thứ hạng kỳ lạ vì điểm quá lớn | Score double mất độ chính xác nguyên lớn | Giới hạn miền score, chuẩn hóa input |

### 15.1. Lệnh chẩn đoán trong lab

```bash
redis-cli TYPE lab:rank:board
redis-cli ZCARD lab:rank:board
redis-cli ZSCORE lab:rank:board alice
redis-cli ZRANK lab:rank:board alice
redis-cli ZREVRANK lab:rank:board alice
redis-cli ZRANGE lab:rank:board 0 9 REV WITHSCORES
redis-cli MEMORY USAGE lab:rank:board
redis-cli TTL lab:rank:board
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`INFO commandstats` và `SLOWLOG` hỗ trợ nhìn chi phí theo loại lệnh và lệnh thực thi lâu, nhưng một hot key nhận rất nhiều lệnh `ZREVRANK` nhanh có thể không xuất hiện trong SLOWLOG. Cần phối hợp với metrics ở Java/API, Redis CPU, network, memory, latency p95/p99 và phân bố tải giữa các primary.

## 16. Bài thực hành có lời giải

### Bài 1 — Tính thứ hạng theo cả hai chiều

Chạy:

```redis
DEL lab:rank:exercise
ZADD lab:rank:exercise 70 anna 100 binh 100 chi 50 dung
ZRANGE lab:rank:exercise 0 -1 WITHSCORES
ZRANGE lab:rank:exercise 0 -1 REV WITHSCORES
ZRANK lab:rank:exercise binh
ZREVRANK lab:rank:exercise binh
```

**Yêu cầu:** lập bảng score, vị trí tăng, vị trí giảm và vị trí hiển thị 1-based cho bốn người.

**Đáp án:** thứ tự tăng là dung(50), anna(70), binh(100), chi(100); thứ tự giảm là chi(100), binh(100), anna(70), dung(50). Vì vậy binh có `ZRANK = 2`, `ZREVRANK = 1` và vị trí giao diện giảm dần là `2`.

### Bài 2 — Phân biệt vị trí 0 và null

```redis
ZRANK lab:rank:exercise dung
ZRANK lab:rank:exercise nobody
ZREVRANK lab:rank:exercise chi
ZREVRANK lab:rank:exercise nobody
```

**Đáp án:** dung có rank tăng bằng 0; chi có rank giảm bằng 0; nobody trả null theo cả hai chiều. Trong Java, dùng `Long` thay vì unbox sang `long` trước khi kiểm tra null.

### Bài 3 — Hòa điểm và competition rank

Với bảng bài 1, hãy tính competition rank khi **score cao là tốt**:

```redis
ZCOUNT lab:rank:exercise (100 +inf
ZCOUNT lab:rank:exercise (70 +inf
ZCOUNT lab:rank:exercise (50 +inf
```

**Đáp án:** binh và chi cùng hạng 1; anna hạng 3; dung hạng 4. Dense rank tương ứng là 1, 1, 2, 3. Giải thích tại sao `ZREVRANK` của binh khác chi dù cùng score.

### Bài 4 — Cập nhật score và vị trí

```redis
ZADD lab:rank:exercise 130 anna
ZREVRANK lab:rank:exercise anna
ZREVRANK lab:rank:exercise chi
ZCARD lab:rank:exercise
```

**Đáp án:** anna trở thành người đứng đầu (reverse rank 0), chi có reverse rank 1, tổng số member vẫn là 4 vì `ZADD` cập nhật member cũ. Tại sao rank chi đổi dù score chi giữ nguyên 100?

### Bài 5 — Hiển thị top 3 và cửa sổ quanh người dùng

Lấy top 3 sau khi anna đạt 130 bằng:

```redis
ZRANGE lab:rank:exercise 0 2 REV WITHSCORES
```

Sau đó xác định vị trí của binh bằng `ZREVRANK` rồi lấy một đoạn quanh vị trí của binh. Hãy nêu rủi ro nếu người khác được thêm hoặc đổi score giữa hai lệnh. Khi yêu cầu nhất quán, thử điều chỉnh script ở mục 10.2.

### Bài 6 — Thiết kế REST API leaderboard trong Java

Thiết kế response chứa `userId`, `score`, `position`, `rankKind` và thời điểm cập nhật. Yêu cầu:

1. Member chưa tham gia có trạng thái “không xếp hạng”, **không** là position 1.
2. Có cờ chọn score cao tốt hoặc thấp tốt.
3. Trả tối đa 20 người trong một trang; không tải toàn bộ ZSet.
4. Nêu cách xử lý khi Redis timeout và khi user ID không hợp lệ.
5. Nếu sản phẩm cần cùng hạng khi hòa score, thay đổi cách tính ra sao?

**Đáp án định hướng:** dùng `ZRANK`/`ZREVRANK` theo quy tắc điểm, cộng 1 khi khác null; `ZRANGE` có phạm vi; competition rank dùng `ZSCORE` + `ZCOUNT` hoặc script đọc nguyên tử; lỗi Redis tách khỏi member thiếu.

## 17. Tự kiểm tra kiến thức

1. `ZRANK` và `ZREVRANK` sắp thứ tự theo chiều nào?
2. Vì sao member đứng đầu theo `ZREVRANK` có kết quả 0 thay vì 1?
3. Nếu hai member cùng score, Redis quyết định ai đứng trước bằng cách nào?
4. `ZREVRANK` cho hai member cùng score có trả cùng một số không? Nếu không, tại sao?
5. Khi member hoặc key Sorted Set không tồn tại, hai lệnh rank trả gì?
6. Điều gì xảy ra nếu gọi `ZRANK` trên một key có kiểu Hash?
7. Tùy chọn `WITHSCORE` của rank có từ dòng phiên bản nào?
8. Vì sao gọi `ZRANK` rồi `ZSCORE` riêng có thể nhận trạng thái không nhất quán?
9. Công thức quan hệ giữa `ZRANK`, `ZREVRANK` và `ZCARD` là gì khi tập không đổi?
10. Khi score cao hơn là tốt hơn, bạn dùng lệnh nào để tính vị trí ordinal?
11. Khi thời gian hoàn thành thấp hơn là tốt hơn, nên chọn `ZRANK` hay `ZREVRANK`?
12. Competition rank khác ordinal rank và dense rank như thế nào?
13. Vì sao `ZCOUNT key (score +inf` hữu ích cho competition rank?
14. Tại sao một key Sorted Set cực lớn không được tự động trải qua nhiều primary của Redis Cluster?
15. Vì sao phân trang bằng offset có thể lặp hoặc bỏ sót member khi score đang cập nhật?
16. Nêu cách Java xử lý rank null mà không xảy ra NullPointerException.
17. Score được lưu dưới dạng số gì và tại sao cần chú ý giới hạn độ chính xác?
18. Khi nào nên dùng snapshot hoặc một Lua script thay vì nhiều lệnh đọc tách rời?

## 18. Tổng kết

| Nhu cầu | Lệnh/cách tính | Ghi nhớ |
|---|---|---|
| Xem vị trí score **thấp nhất trước** | `ZRANK key member` | Số nguyên 0-based |
| Xem vị trí score **cao nhất trước** | `ZREVRANK key member` | Số nguyên 0-based |
| Hiển thị hạng 1-based | `rank + 1` | Chỉ cộng khi rank khác null |
| Lấy cả rank và score (Redis 7.2+) | `ZRANK/ZREVRANK ... WITHSCORE` | Kiểm tra client/RESP và phiên bản |
| Member hoặc key thiếu | Null reply | Không đồng nhất null với rank 0 |
| Biết tổng số member | `ZCARD key` | Không tải hết ZSet |
| Top-N cao nhất | `ZRANGE key 0 N-1 REV WITHSCORES` | Nên có giới hạn N |
| Hạng **đồng điểm** kiểu competition | `1 + ZCOUNT key (score +inf` | Score cao tốt; cần snapshot nếu đọc qua nhiều lệnh |
| Vị trí lân cận | `ZREVRANK` + `ZRANGE REV` | Có thể sai lệch giữa hai lần đọc |
| Cập nhật score | `ZADD`/`ZINCRBY` | Rank các member khác cũng có thể đổi |

**Nguyên tắc cuối cùng:** `ZRANK` và `ZREVRANK` trả **vị trí của một member theo thứ tự được Redis duy trì**, không phải score hay thứ hạng đồng điểm do nghiệp vụ quy định. Hãy chọn chiều sắp xếp đúng, phân biệt null với 0, hiểu quy tắc phá hòa theo byte, và kiểm soát việc dữ liệu thay đổi giữa các lệnh. Với leaderboard lớn, ưu tiên truy vấn vị trí trực tiếp và chỉ lấy các đoạn cần thiết để giữ độ trễ và bộ nhớ trong giới hạn phù hợp.

### Tài liệu tham khảo Redis

- [ZRANK](https://redis.io/docs/latest/commands/zrank/) — thứ tự tăng dần và tùy chọn `WITHSCORE`.
- [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/) — thứ tự giảm dần và trường hợp thiếu member.
- [ZRANGE](https://redis.io/docs/latest/commands/zrange/) — lấy phạm vi theo thứ tự, `REV` và `WITHSCORES`.
- [ZADD](https://redis.io/docs/latest/commands/zadd/) và [ZINCRBY](https://redis.io/docs/latest/commands/zincrby/) — cập nhật score.
- [ZSCORE](https://redis.io/docs/latest/commands/zscore/), [ZCARD](https://redis.io/docs/latest/commands/zcard/) và [ZCOUNT](https://redis.io/docs/latest/commands/zcount/) — score, tổng số member và đếm theo khoảng score.
- [Redis Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/) — mô hình dữ liệu và các cách sử dụng Sorted Set.
