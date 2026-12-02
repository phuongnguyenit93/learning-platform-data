# ZSCORE, ZMSCORE, ZCARD và ZCOUNT trong Redis Sorted Set

## 1. Bài toán và mục tiêu

Redis **Sorted Set** (thường gọi là *ZSet*) lưu các **member duy nhất** và gắn với mỗi member một **score dạng số thực**. Redis dùng score để sắp xếp tăng dần; nếu hai member có cùng score, thứ tự được xác định theo thứ tự từ điển của các byte member. Từ đó, cùng một cấu trúc có thể phục vụ bảng xếp hạng, danh sách ưu tiên, chỉ mục thời gian và truy vấn theo khoảng.

Ví dụ hệ thống trò chơi có bảng điểm:

| Member | Score |
|---|---:|
| `player:lan` | 120 |
| `player:an` | 90 |
| `player:binh` | 120 |
| `player:chi` | 75 |

Ứng dụng cần trả lời bốn câu hỏi:

- “Điểm của `player:lan` là bao nhiêu?” → `ZSCORE`.
- “Điểm của `player:lan`, `player:chi` và một người chơi chưa tồn tại?” → `ZMSCORE`.
- “Bảng xếp hạng có bao nhiêu người chơi?” → `ZCARD`.
- “Có bao nhiêu người đạt từ 90 đến 120 điểm?” → `ZCOUNT`.

Bốn lệnh đều **đọc** dữ liệu và không thay đổi score hay member. Chúng khác nhau về đối tượng cần đọc, ý nghĩa kết quả, độ phức tạp và cách xử lý trường hợp không tồn tại.

Sau bài này, bạn có thể:

1. Sử dụng đúng cú pháp và đọc đúng phản hồi của `ZSCORE`, `ZMSCORE`, `ZCARD`, `ZCOUNT`.
2. Phân biệt member không tồn tại, tập rỗng, score bằng `0` và số đếm bằng `0`.
3. Diễn giải **biên đóng/mở**, `-inf` và `+inf` trong truy vấn khoảng điểm.
4. Ước lượng độ phức tạp của mỗi lệnh và biết khi nào cần dùng lệnh truy vấn khác.
5. Viết Java client với Jedis, xử lý giá trị nullable, TTL, score dấu phẩy động và Redis Cluster.
6. Vận dụng cho leaderboard, lịch xử lý theo thời điểm, mức ưu tiên và bài toán đo đạc hiệu năng.

## 2. Kiến thức nền: member, score và cardinality

Một Sorted Set là **một key Redis** chứa nhiều cặp `member → score`. Member không bị trùng trong cùng key: khi dùng `ZADD` để ghi lại cùng member, Redis cập nhật score của member đó thay vì tạo bản sao thứ hai.

~~~text
Key: app:lab:leaderboard:season-1
Type: zset

  "player:chi"  ->  75
  "player:an"   ->  90
  "player:binh" -> 120
  "player:lan"  -> 120
~~~

**Điểm số** là thành phần quyết định thứ tự, nhưng member vẫn cần ID ổn định. Redis không tự hiểu `player:an` là “An” theo mô hình Java, cũng không hiểu `120` là tiền, điểm thưởng hay timestamp. Đơn vị đo, ý nghĩa nghiệp vụ và quyền cập nhật là hợp đồng dữ liệu do ứng dụng quy định.

| Thuật ngữ | Diễn giải | Ví dụ |
|---|---|---|
| Key | Tên của Sorted Set | `app:lab:leaderboard:season-1` |
| Member | Một định danh duy nhất trong ZSet | `player:lan` |
| Score | Giá trị số thực gắn với member | `120` |
| Cardinality | Số member khác nhau trong ZSet | `4` |
| Rank | Vị trí trong thứ tự sorted set, tính từ 0 | Có thể đọc bằng `ZRANK`, ngoài phạm vi chính của bài |
| Score range | Khoảng điểm dùng để lọc hoặc đếm | Từ 90 đến 120 |

Một member có thể xuất hiện ở nhiều ZSet khác nhau, ví dụ `season-1` và `season-2`. Tính duy nhất chỉ áp dụng trong phạm vi một key.

### 2.1. Khởi tạo dữ liệu thực hành

Chỉ dùng Redis dành riêng cho học tập. Chọn key có prefix `app:lab:` để tránh ảnh hưởng dữ liệu ứng dụng:

~~~redis
DEL app:lab:leaderboard:season-1
ZADD app:lab:leaderboard:season-1 120 player:lan 90 player:an 120 player:binh 75 player:chi
TYPE app:lab:leaderboard:season-1
ZCARD app:lab:leaderboard:season-1
~~~

Đầu ra kỳ vọng:

~~~text
(integer) 4                 # Kết quả ZADD nếu ban đầu key chưa có
zset                        # Kết quả TYPE
(integer) 4                 # Kết quả ZCARD
~~~

Trong thực tế `redis-cli` hiển thị mỗi kết quả ở câu lệnh riêng, định dạng có thể khác. Kết quả `DEL` là 0 hoặc 1 tùy key có tồn tại trước khi thử hay không.

Với cùng member, cập nhật score:

~~~redis
ZADD app:lab:leaderboard:season-1 125 player:lan
ZCARD app:lab:leaderboard:season-1
~~~

`ZCARD` vẫn trả `4`. Theo mặc định, `ZADD` trả **số member mới được thêm**, nên lần cập nhật score của `player:lan` có thể trả `0`, dù score đã đổi thành `125`. Đây là khác biệt giữa “số member được thêm” và “số member bị thay đổi”.

Để các ví dụ trong phần tiếp theo có kết quả thống nhất, đặt score về 120:

~~~redis
ZADD app:lab:leaderboard:season-1 120 player:lan
~~~

## 3. ZSCORE — đọc score của một member

### 3.1. Cú pháp

~~~redis
ZSCORE key member
~~~

`ZSCORE` trả **score của đúng một member** trong Sorted Set. Đây là truy vấn nhanh khi ứng dụng đã biết member ID và chỉ cần score tương ứng, không cần tải toàn bộ ZSet.

~~~redis
ZSCORE app:lab:leaderboard:season-1 player:lan
ZSCORE app:lab:leaderboard:season-1 player:chi
ZSCORE app:lab:leaderboard:season-1 player:unknown
~~~

Kết quả tương ứng:

~~~text
"120"
"75"
(nil)
~~~

Công cụ và protocol có thể hiển thị giá trị `120` ở dạng chuỗi hoặc một biểu diễn phù hợp với RESP. Cần phân biệt giá trị logic **score là số** với biểu diễn phản hồi.

Nếu member **không có** hoặc key ZSet **không tồn tại**, `ZSCORE` trả **nil/null**. Nó không trả `0` để đại diện cho member vắng mặt.

### 3.2. Điểm 0 khác member không tồn tại

~~~redis
ZADD app:lab:leaderboard:season-1 0 player:new
ZSCORE app:lab:leaderboard:season-1 player:new
ZSCORE app:lab:leaderboard:season-1 player:missing
~~~

Member `player:new` thật sự có điểm bằng 0, trong khi `player:missing` không tồn tại. Nếu code Java viết:

~~~java
double score = jedis.zscore(key, member); // Không an toàn khi trả null.
~~~

thì có thể gặp `NullPointerException` do tự động unbox `Double`. Cần nhận `Double` nullable và xử lý rõ trạng thái không có score:

~~~java
Double score = jedis.zscore(key, member);
if (score == null) {
    // Member chưa tồn tại hoặc key ZSet chưa tồn tại.
} else {
    // score có thể bằng 0.0; đây vẫn là member hiện hữu.
}
~~~

Nếu nghiệp vụ cần phân biệt “ZSet chưa được tạo” với “member chưa có trong ZSet hiện hữu”, có thể kiểm tra `EXISTS key` hoặc dữ liệu metadata độc lập. Không suy rằng `nil` luôn có nghĩa “người chơi này đã bị xóa khỏi hệ thống”.

### 3.3. ZSCORE không trả thứ hạng

Score 120 và thứ hạng trong leaderboard không phải cùng đại lượng. Hai người chơi có thể có cùng score, nhưng Redis vẫn có một quy tắc thứ tự cho member.

- `ZSCORE key member` trả **score**.
- `ZRANK key member` trả **rank theo thứ tự score tăng dần** (nếu tồn tại).
- `ZREVRANK key member` trả rank theo thứ tự score giảm dần.
- `ZRANGE` hoặc `ZREVRANGE` dùng để lấy danh sách member theo thứ tự, có thể kèm score tùy cú pháp.

Nếu câu hỏi là “đang đứng thứ mấy?”, phải dùng lệnh rank phù hợp, không dựa vào giá trị `ZSCORE` để đoán rank.

## 4. ZMSCORE — đọc score của nhiều member trong một lần gọi

### 4.1. Cú pháp và phiên bản

~~~redis
ZMSCORE key member [member ...]
~~~

`ZMSCORE` có từ **Redis 6.2.0**. Nó giúp tránh nhiều lần round trip khi một request cần điểm của nhiều member thuộc **cùng một ZSet**.

~~~redis
ZMSCORE app:lab:leaderboard:season-1 player:lan player:unknown player:an player:lan
~~~

Kết quả logic theo thứ tự đối số:

~~~text
1) "120"   # player:lan
2) (nil)   # player:unknown
3) "90"    # player:an
4) "120"   # player:lan được hỏi lại
~~~

**Giữ nguyên thứ tự và số vị trí của danh sách member đầu vào.** Nếu hỏi bốn member, phản hồi chứa bốn vị trí, kể cả khi hai tham số trùng hoặc một member không tồn tại. Giá trị tại vị trí thứ `i` ứng với member thứ `i` trong yêu cầu.

Đây là khác biệt quan trọng với `ZCARD` hoặc các lệnh trả danh sách member: `ZMSCORE` không trả member ID đi cùng score trong từng vị trí, nên ứng dụng phải giữ danh sách ID ban đầu để ánh xạ chính xác.

### 4.2. Member trùng trong yêu cầu không tạo trùng trong ZSet

Nếu input là:

~~~text
["player:an", "player:an", "player:chi"]
~~~

`ZMSCORE` trả ba điểm theo ba vị trí:

~~~text
["90", "90", "75"]
~~~

Sorted Set vẫn chỉ có **một** member `player:an`. Dữ liệu trùng nằm ở **tham số truy vấn**, không phải dữ liệu Redis. Nếu không cần duy trì vị trí trùng, ứng dụng có thể loại trùng trước khi gửi, nhưng phải giữ mapping trở lại yêu cầu gốc khi cần.

### 4.3. Khi nào dùng ZMSCORE thay cho nhiều ZSCORE?

| Tình huống | Gợi ý |
|---|---|
| Cần score của một member | `ZSCORE` là đủ |
| Cần 5–50 score của cùng ZSet trong một request | `ZMSCORE` thường thuận tiện và giảm round trip |
| Cần score của member ở các ZSet khác nhau | Mỗi `ZMSCORE` chỉ lấy trong **một** key; thiết kế nhiều lời gọi/pipeline phù hợp |
| Cần toàn bộ member kèm score theo thứ tự | `ZRANGE ... WITHSCORES` hoặc lệnh range phù hợp |
| Cần chỉ đếm member không cần score | `ZCARD` hoặc `ZCOUNT` |

`ZMSCORE` tiết kiệm round trip, nhưng không miễn phí nếu yêu cầu chứa hàng trăm nghìn member. Danh sách đối số lớn làm tăng kích thước request và phản hồi, dùng bộ nhớ phía client và có thể kéo dài thời gian xử lý một lệnh. Nên giới hạn batch theo SLA.

### 4.4. ZMSCORE trả null theo từng vị trí

Một key không tồn tại có thể khiến toàn bộ vị trí score trong phản hồi là nil. Nếu tồn tại ZSet nhưng một số member thiếu, chỉ những vị trí tương ứng là nil.

Không biến nil thành điểm 0 khi yêu cầu nghiệp vụ phân biệt “chưa tham gia” và “đang có 0 điểm”. Ví dụ bảng xếp hạng có thể hiển thị:

~~~text
player:an      -> 90 điểm
player:unknown -> chưa tham gia
player:new     -> 0 điểm
~~~

Khi cần phân biệt hai trạng thái trong UI hoặc API, nên thể hiện field `present` hoặc trả score nullable.

## 5. ZCARD — đếm toàn bộ member của Sorted Set

### 5.1. Cú pháp

~~~redis
ZCARD key
~~~

`ZCARD` trả **cardinality**: số member duy nhất đang tồn tại trong ZSet. Không cần đọc toàn bộ member hay score.

~~~redis
ZCARD app:lab:leaderboard:season-1
~~~

Sau các ví dụ trước, ZSet chứa 5 member, gồm `player:new`:

~~~text
(integer) 5
~~~

`ZCARD` **không phải** tổng score, không phải số lần `ZADD` đã được gọi và cũng không phải số người dùng từng xuất hiện trong lịch sử. Nó là số member còn tồn tại trong **key ZSet hiện tại**.

### 5.2. ZCARD trả 0 khi key không tồn tại

~~~redis
ZCARD app:lab:leaderboard:missing-season
~~~

Kết quả là `0`, vì key không tồn tại. Trên Redis, không duy trì một key ZSet rỗng như một object bền vững: khi phần tử cuối bị xóa, key ZSet không còn tồn tại. Do đó, riêng `ZCARD = 0` không phân biệt:

1. Bảng xếp hạng của mùa giải chưa được tạo.
2. Bảng xếp hạng đã tạo, hiện không còn member.
3. Bảng xếp hạng đã hết TTL hoặc bị xóa.

Khi nghiệp vụ cần phân biệt các trạng thái này, dùng một key metadata khác hoặc nguồn sự thật độc lập, ví dụ:

~~~text
app:season:2026:meta       -> Hash {status="OPEN", start_at="..."}
app:season:2026:leaderboard -> Sorted Set, có thể không tồn tại
~~~

### 5.3. ZCARD và ZCOUNT khác gì?

- `ZCARD` đếm **mọi member** của ZSet, không xét score.
- `ZCOUNT` đếm **những member có score thuộc một khoảng chỉ định**.

Hai giá trị bằng nhau khi khoảng đếm bao phủ toàn bộ score hiện hữu, ví dụ:

~~~redis
ZCARD app:lab:leaderboard:season-1
ZCOUNT app:lab:leaderboard:season-1 -inf +inf
~~~

Khi key hợp lệ và tập dữ liệu không đổi giữa hai lệnh, hai kết quả bằng nhau. Nhưng hai lệnh gọi rời rạc không tạo một snapshot chung: nếu có client khác sửa ZSet giữa hai lần gọi, số liệu có thể khác.

## 6. ZCOUNT — đếm member có score trong khoảng

### 6.1. Cú pháp và khoảng mặc định

~~~redis
ZCOUNT key min max
~~~

`ZCOUNT` trả số member có **score nằm trong khoảng từ `min` đến `max`**. Mặc định, cả hai biên đều **được tính vào** khoảng (inclusive).

Với dữ liệu trong bài, có thể dùng:

~~~redis
ZCOUNT app:lab:leaderboard:season-1 90 120
~~~

Score trong khoảng là:

| Member | Score | Có được tính vào [90, 120]? |
|---|---:|---|
| `player:new` | 0 | Không |
| `player:chi` | 75 | Không |
| `player:an` | 90 | Có |
| `player:binh` | 120 | Có |
| `player:lan` | 120 | Có |

Kết quả `ZCOUNT ... 90 120` là `3`.

**ZCOUNT đếm member, không đếm số score khác nhau.** Hai member cùng score 120 vẫn được tính là hai member. Vì vậy các member `player:binh` và `player:lan` đóng góp 2 vào tổng đếm, không phải 1.

### 6.2. Biên đóng và biên mở

Muốn **loại trừ** một biên (exclusive), đặt dấu `(` ngay trước số trong tham số `min` hoặc `max`:

| Lệnh | Khoảng toán học | Số member theo dữ liệu ví dụ |
|---|---|---:|
| `ZCOUNT key 90 120` | [90, 120] | 3 |
| `ZCOUNT key (90 120` | (90, 120] | 2 |
| `ZCOUNT key 90 (120` | [90, 120) | 1 |
| `ZCOUNT key (90 (120` | (90, 120) | 0 |

Lưu ý: Dấu `(` **là một phần của đối số** Redis, không phải một dấu ngoặc mở cần đóng. Trong chế độ tương tác `redis-cli`, có thể gửi:

~~~redis
ZCOUNT app:lab:leaderboard:season-1 (90 120
ZCOUNT app:lab:leaderboard:season-1 90 (120
ZCOUNT app:lab:leaderboard:season-1 (90 (120
~~~

Trong shell như bash hoặc PowerShell, dấu ngoặc có thể được diễn giải theo cú pháp shell. Để truyền từ terminal một lệnh có biên mở, đặt đối số trong dấu nháy, ví dụ:

~~~bash
redis-cli ZCOUNT app:lab:leaderboard:season-1 "(90" "120"
~~~

Với số âm, dấu ngoặc vẫn đặt **trước** dấu âm, ví dụ `(-5` có nghĩa “lớn hơn -5”.

### 6.3. Khoảng không giới hạn với -inf và +inf

Redis chấp nhận `-inf` và `+inf` làm biên âm/dương vô cùng để biểu thị các khoảng không giới hạn:

~~~redis
ZCOUNT app:lab:leaderboard:season-1 -inf +inf
ZCOUNT app:lab:leaderboard:season-1 -inf 90
ZCOUNT app:lab:leaderboard:season-1 120 +inf
ZCOUNT app:lab:leaderboard:season-1 (120 +inf
~~~

Với ZSet chứa score 0, 75, 90, 120, 120, kết quả lần lượt là:

| Khoảng | Kết quả | Diễn giải |
|---|---:|---|
| `-inf +inf` | 5 | Toàn bộ member |
| `-inf 90` | 3 | Điểm nhỏ hơn hoặc bằng 90 |
| `120 +inf` | 2 | Điểm lớn hơn hoặc bằng 120 |
| `(120 +inf` | 0 | Điểm lớn hơn nghiêm ngặt 120 |

Một lỗi thường gặp là viết `inf` hoặc dùng chuỗi phân cách theo locale như `1,5`; hãy theo đúng cú pháp điểm số mà Redis chấp nhận. Biên score cần được truyền theo dạng mà Redis có thể phân tích, thông thường dùng dấu chấm cho phần thập phân.

### 6.4. Đếm với khoảng không hợp lệ hoặc không có member phù hợp

Nếu khoảng không thể chứa score nào (ví dụ `min` lớn hơn `max`), `ZCOUNT` trả 0 cho khoảng rỗng:

~~~redis
ZCOUNT app:lab:leaderboard:season-1 200 100
ZCOUNT app:lab:leaderboard:season-1 121 130
~~~

Cả hai trả 0 đối với dữ liệu bài học. Nhưng ý nghĩa khác nhau: khoảng đầu bị đảo biên; khoảng sau là khoảng hợp lệ nhưng không có member. **Nên validate `min <= max` tại ứng dụng** nếu một khoảng đảo biên là lỗi nghiệp vụ, thay vì âm thầm coi như “không có kết quả”.

Với key ZSet không tồn tại, `ZCOUNT` trả 0. Với key chứa kiểu dữ liệu khác như String hoặc Hash, Redis trả lỗi `WRONGTYPE`, không trả “0”.

### 6.5. ZCOUNT không trả danh sách member

`ZCOUNT` chỉ trả **số lượng**, không trả những member nào nằm trong khoảng. Nếu cần xem các member tương ứng, sử dụng các lệnh range theo score phù hợp với phiên bản Redis, ví dụ:

~~~redis
ZRANGE app:lab:leaderboard:season-1 90 120 BYSCORE WITHSCORES
~~~

`ZRANGE ... BYSCORE` được hỗ trợ theo cú pháp thống nhất trên các bản Redis mới (Redis 6.2 trở lên); trên hệ cũ có thể dùng `ZRANGEBYSCORE`. Với tập lớn, cần thêm `LIMIT` theo cú pháp lệnh để giới hạn kích thước kết quả.

Không gọi `ZRANGE` để tải toàn bộ member rồi chỉ đếm trong Java nếu Redis đã có thể dùng `ZCOUNT` để đếm hiệu quả.

## 7. Bảng đối chiếu nhanh bốn lệnh

| Lệnh | Đầu vào chính | Trả về | Không tồn tại | Độ phức tạp thông dụng |
|---|---|---|---|---|
| `ZSCORE` | Một member | Score của member | `nil` | O(1) |
| `ZMSCORE` | Danh sách M member | M score theo đúng thứ tự yêu cầu | `nil` tại từng vị trí thiếu | O(M) |
| `ZCARD` | Key ZSet | Tổng số member | `0` | O(1) |
| `ZCOUNT` | Min và max score | Số member trong khoảng | `0` | O(log N) |

Trong bảng, `N` là số member đang lưu trong ZSet, còn `M` là số member được hỏi trong một lần `ZMSCORE`. Độ phức tạp nêu theo tài liệu lệnh Redis thông dụng; chi phí thực tế còn có mạng, encoding/decoding, độ lớn response và tải server.

`ZCOUNT` thường không cần duyệt toàn bộ N member như cách gọi `ZRANGE` rồi đếm trong ứng dụng. Nhưng gọi hàng nghìn truy vấn khoảng khác nhau mỗi giây vẫn tạo tổng tải đáng kể.

Một hình dung theo quyết định:

~~~mermaid
flowchart TD
    A["Cần thông tin gì từ Sorted Set?"] --> B{"Biết member và muốn score?"}
    B -- "Có" --> C{"Một hay nhiều member?"}
    C -- "Một" --> D["ZSCORE"]
    C -- "Nhiều" --> E["ZMSCORE"]
    B -- "Không" --> F{"Đếm tất cả member?"}
    F -- "Có" --> G["ZCARD"]
    F -- "Không, đếm trong khoảng score" --> H["ZCOUNT"]
    F -- "Cần danh sách/rank" --> I["ZRANGE / ZRANK phù hợp"]
~~~

## 8. Score là số thực: độ chính xác và so sánh biên

### 8.1. Score dùng số thực dấu phẩy động

Score của Sorted Set được Redis biểu diễn bằng số dấu phẩy động (floating point), với độ chính xác hữu hạn. Với các giá trị nguyên nằm trong phạm vi có thể biểu diễn chính xác, xử lý dễ dự đoán hơn. Những số thập phân như `0.1` không nhất thiết có biểu diễn nhị phân chính xác tuyệt đối.

Ví dụ:

~~~redis
ZADD app:lab:measurements 0.1 sensor:a 0.2 sensor:b 0.3 sensor:c
ZSCORE app:lab:measurements sensor:a
ZCOUNT app:lab:measurements 0.1 0.3
~~~

Nếu cả giá trị khi ghi và biên khi truy vấn đều được Redis phân tích theo quy tắc tương ứng, kết quả thường đúng như ý định. Nhưng đừng thiết kế nghiệp vụ bắt buộc **cộng số thập phân chính xác vô hạn** chỉ dựa trên floating point.

Redis `ZADD` với `INCR` và lệnh `ZINCRBY` có thể cập nhật score theo phép cộng; qua nhiều lần cộng số thực, cần tính sai số và quy tắc làm tròn. `ZCOUNT` sẽ so sánh với **score thực sự đã lưu**, không với “score lý tưởng” ở dạng thập phân mà ứng dụng mong đợi.

### 8.2. Cần phân biệt score = 0 và score không tồn tại

Một member có score bằng 0 vẫn được `ZCOUNT key 0 0` tính vào kết quả. `ZSCORE` của member đó trả score 0, còn `ZSCORE` của member thiếu trả nil. Đừng dùng `0` làm sentinel cho “không tìm thấy”.

### 8.3. Số nguyên theo đơn vị nhỏ nhất cho nghiệp vụ chính xác

Nếu score có ý nghĩa là “số tiền” hoặc “số điểm có ba chữ số thập phân”, có thể quy đổi thành số nguyên **theo đơn vị nhỏ nhất** trước khi đưa vào score, miễn giá trị nằm trong phạm vi số nguyên có thể biểu diễn chính xác bởi floating point (chẳng hạn giới hạn an toàn quen thuộc của binary64 là các số nguyên từ `-2^53` tới `2^53`).

Ví dụ điểm đo có scale 1.000:

~~~text
Giá trị nghiệp vụ 12.345
→ Nhân 1.000 tại tầng ứng dụng, với số học decimal chính xác
→ Score Redis = 12345
→ Khi hiển thị: 12345 / 1.000 = 12.345
~~~

Không tự động suy rằng score của ZSet thay thế hoàn toàn dữ liệu tài chính có giao dịch, kiểm toán và ràng buộc nhiều bản ghi. Redis là công cụ phù hợp cho xếp hạng hoặc chỉ mục phụ; độ chính xác và tính bền vững cần xét theo nguồn sự thật của hệ thống.

### 8.4. Dùng timestamp làm score

Sorted Set có thể làm chỉ mục thời gian:

~~~redis
ZADD app:lab:jobs:scheduled 1735689600000 job:a
ZADD app:lab:jobs:scheduled 1735689660000 job:b
ZCOUNT app:lab:jobs:scheduled -inf 1735689600000
~~~

Score ở đây là **Unix timestamp tính bằng mili giây**, được lưu như một số. Timestamp mili giây của những năm hiện nay vẫn nằm dưới giới hạn số nguyên biểu diễn chính xác của binary64. Khi ứng dụng dùng timestamp micro giây hoặc nano giây cho các khoảng thời gian rất lớn, phải đánh giá lại độ chính xác.

`ZCOUNT` chỉ **đếm** job đến hạn, không lấy job và cũng không đánh dấu job đã xử lý. Nếu cần claim job an toàn khi nhiều worker, phải dùng thao tác lấy/xóa và cơ chế xác nhận phù hợp, không chỉ dùng `ZCOUNT` rồi `ZRANGE` và tự suy rằng không có tranh chấp.

## 9. TTL và vòng đời dữ liệu

Redis đặt TTL thông thường **trên key Sorted Set**, không đặt expiration độc lập cho từng member. Ví dụ:

~~~redis
EXPIRE app:lab:leaderboard:season-1 600
TTL app:lab:leaderboard:season-1
ZSCORE app:lab:leaderboard:season-1 player:lan
ZCOUNT app:lab:leaderboard:season-1 -inf +inf
TTL app:lab:leaderboard:season-1
~~~

Bốn lệnh đang học là lệnh đọc, nên bản thân chúng **không gia hạn TTL** và không tạo key mới.

`ZADD` cập nhật một ZSet đang tồn tại thường giữ TTL của key. Nhưng nếu key đã hết hạn, một `ZADD` mới có thể tạo key ZSet mới **không có TTL**; ứng dụng cần đặt expiration theo chính sách.

| Trạng thái key | ZSCORE | ZMSCORE | ZCARD | ZCOUNT |
|---|---|---|---:|---:|
| Key đang tồn tại và member phù hợp | Trả score | Trả từng score | Tổng member | Số member trong khoảng |
| Key đang tồn tại nhưng member không có | nil | nil ở vị trí thiếu | Vẫn đếm các member khác | Tùy score các member khác |
| Key không tồn tại hoặc đã hết hạn | nil | Các vị trí nil | 0 | 0 |
| Key tồn tại nhưng là String/Hash, không phải ZSet | WRONGTYPE | WRONGTYPE | WRONGTYPE | WRONGTYPE |

Với leaderboard theo mùa, nên cân nhắc thời gian giữ dữ liệu và archive sau mùa giải. Nếu ZSet là cache và có thể tái dựng từ database, TTL có thể phù hợp; nếu là nguồn điểm duy nhất, TTL có thể dẫn tới mất dữ liệu nghiệp vụ.

## 10. Tính nguyên tử và góc nhìn nhất quán

Mỗi lệnh `ZSCORE`, `ZMSCORE`, `ZCARD` và `ZCOUNT` được Redis xử lý như một thao tác đọc riêng. Nhưng **bốn lệnh gọi tách rời không nhất thiết quan sát cùng một trạng thái** nếu client khác đang ghi.

Ví dụ:

~~~text
T1: Client A gọi ZCARD → 100
T2: Client B ZADD một người chơi mới → 101
T3: Client A gọi ZCOUNT -inf +inf → 101
~~~

Không có mâu thuẫn: `ZCARD` và `ZCOUNT` được thực thi ở **hai thời điểm khác nhau**.

Nếu API cần đồng thời lấy “tổng số người chơi và số người đạt từ 90 điểm” trên cùng một snapshot, có thể cần transaction đọc hoặc script ngắn phù hợp để gom các truy vấn tại server. Nếu cần snapshot nhất quán với database bên ngoài Redis, giải pháp còn phải phối hợp nguồn dữ liệu có thẩm quyền.

`ZMSCORE` giúp lấy nhiều score **trong một lệnh**, do đó danh sách score được đọc ở cùng một điểm quan sát của Redis trong phạm vi lệnh đó. Tuy nhiên, nếu sau đó gọi `ZRANK` riêng để lấy thứ hạng, thứ hạng có thể đã thay đổi.

## 11. Java/Jedis: đọc score, đếm tổng và đếm theo khoảng

### 11.1. Ví dụ trực tiếp với Jedis

Ví dụ sau dùng Jedis và một Redis dành riêng cho thực hành ở `127.0.0.1:6379`. Giả định ứng dụng đã khai báo dependency Jedis tương thích, Redis cho phép kết nối và sử dụng các lệnh tương ứng.

~~~java
import redis.clients.jedis.Jedis;

public class SortedSetReadDemo {
    private static final String KEY = "app:lab:zset:java-demo";

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.del(KEY);
            jedis.zadd(KEY, 75.0, "player:chi");
            jedis.zadd(KEY, 90.0, "player:an");
            jedis.zadd(KEY, 120.0, "player:lan");
            jedis.zadd(KEY, 120.0, "player:binh");

            Double score = jedis.zscore(KEY, "player:lan");
            Double missing = jedis.zscore(KEY, "player:unknown");

            Long total = jedis.zcard(KEY);
            Long inRange = jedis.zcount(KEY, 90.0, 120.0);

            System.out.println("Lan score: " + score);  // 120.0
            System.out.println("Missing: " + missing);   // null
            System.out.println("Total: " + total);       // 4
            System.out.println("90..120: " + inRange);   // 3

            jedis.del(KEY);
        }
    }
}
~~~

Một số phiên bản Jedis có khác biệt nhỏ về kiểu trả về hoặc overload. Hãy kiểm tra API của phiên bản thư viện được dự án sử dụng. `zcount(key, double, double)` thể hiện khoảng **bao gồm hai biên**; nếu cần khoảng mở với cú pháp `(90`, sử dụng overload nhận tham số chuỗi/phương thức tương đương mà phiên bản client hỗ trợ, hoặc gửi lệnh tương ứng qua API thích hợp.

### 11.2. Xử lý null chính xác

Trong Java:

~~~java
Double score = jedis.zscore(KEY, "player:unknown");
if (score == null) {
    System.out.println("Member is absent");
} else if (score == 0.0) {
    System.out.println("Member exists and has zero score");
} else {
    System.out.println("Member score: " + score);
}
~~~

Khi phân biệt member không có với score 0, dùng kiểu wrapper nullable hoặc `Optional` thay vì ép null thành primitive `double`. Không lưu score vào JSON dưới dạng 0 chỉ vì mapper tự đặt giá trị mặc định cho field `double`.

### 11.3. Đọc nhiều score trong một request

Khi Jedis phiên bản đang sử dụng hỗ trợ `zmscore`, nguyên tắc dùng là:

~~~text
inputMembers = ["player:lan", "player:unknown", "player:an"]
scores       = ZMSCORE(KEY, inputMembers)
             = [120, null, 90]

map:
  player:lan     -> 120
  player:unknown -> null
  player:an      -> 90
~~~

Đây là **giả mã về thứ tự và cách ghép kết quả**, không phải một đoạn Java có thể biên dịch. Chú ý xử lý `null` theo vị trí và giữ danh sách member gốc; không tự loại null khỏi kết quả trước khi ghép bởi việc làm đó sẽ làm lệch index.

Nếu thư viện chưa có `ZMSCORE`, nâng client khi thích hợp, hoặc gọi nhiều `ZSCORE` bằng pipeline để giảm round trip (nhưng pipeline không tự bảo đảm snapshot nguyên tử). Tránh viết lệnh RESP thủ công trừ khi thực sự xây Redis client.

## 12. Khi dùng Redis Cluster và nhiều node

Bốn lệnh `ZSCORE`, `ZMSCORE`, `ZCARD`, `ZCOUNT` đều thao tác trên **một Redis key mỗi lần gọi**. Với Redis Cluster, client hỗ trợ cluster sẽ định tuyến request tới node đang giữ hash slot của key đó. Không có yêu cầu multi-key cùng slot trong chính bốn lệnh này.

Tuy nhiên:

- Nếu một tính năng cần đọc nhiều leaderboard khác nhau, mỗi key có thể nằm trên slot/node khác nhau; một `ZMSCORE` **không** đọc được nhiều key.
- Nếu cần hợp nhất dữ liệu giữa các ZSet, có thể dùng những lệnh multi-key thích hợp nhưng phải tuân thủ ràng buộc hash slot trong Cluster.
- Một key ZSet rất nóng chỉ thuộc về một slot, nên gom hàng triệu member vào một key không đồng nghĩa tải có thể phân tán đều trên tất cả shard.
- Nếu cần nhiều bảng điểm khác nhau, thiết kế namespace rõ ràng, ví dụ `game:season:2026:region:vn:leaderboard`, và xem xét cách phân hoạch theo nghiệp vụ.

**Lưu ý hiệu năng:** `ZCARD` nhỏ và nhanh, nhưng số lần gọi cực cao vẫn có thể thành điểm nóng. `ZMSCORE` giúp giảm số round trip khi đọc nhiều member **trong cùng một ZSet**, không biến một key thành nhiều shard.

## 13. Bộ nhớ, hiệu năng và điều kiện tải lớn

### 13.1. Độ phức tạp khác thời gian phản hồi ứng dụng

Dù `ZSCORE` và `ZCARD` có độ phức tạp O(1), tổng latency nhìn từ Java còn gồm:

~~~text
Chờ lấy connection từ pool
+ gửi request qua mạng
+ chờ Redis xử lý các request trước
+ thời gian thực thi lệnh
+ nhận phản hồi
+ decode và xử lý kết quả ở ứng dụng
~~~

Một `ZSCORE` mất 200 ms ở ứng dụng chưa chắc đã được Redis thực thi trong 200 ms. Có thể pool quá tải, Redis đang xử lý lệnh đắt tiền khác, mạng bất ổn hoặc phản hồi bị chậm.

### 13.2. Các lệnh quan sát phù hợp

~~~redis
TYPE app:lab:leaderboard:season-1
ZCARD app:lab:leaderboard:season-1
MEMORY USAGE app:lab:leaderboard:season-1
INFO commandstats
INFO clients
SLOWLOG GET 10
~~~

- `TYPE` xác nhận key là `zset`.
- `ZCARD` cho số member.
- `MEMORY USAGE` ước lượng bộ nhớ Redis dùng cho key cùng dữ liệu, không chỉ kích thước tên member.
- `INFO commandstats` thống kê số lần gọi và thời gian thực thi lệnh theo nhóm.
- `SLOWLOG` ghi những lệnh vượt ngưỡng thời gian thực thi trên server, không bao gồm thời gian mạng.

Cần quyền ACL phù hợp để dùng `INFO`, `SLOWLOG` hay `MEMORY USAGE`. Không gọi `ZRANGE` toàn bộ hoặc `ZSCAN` liên tục chỉ để “xem dữ liệu” khi ZSet rất lớn; nếu cần duyệt, sử dụng `ZSCAN` theo cursor, chấp nhận tính chất có thể lặp phần tử và không có snapshot trong khi dữ liệu thay đổi.

### 13.3. Khi nào kết quả đếm gây hiểu nhầm?

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `ZSCORE` trả nil dù điểm đã từng tồn tại | Member bị xóa, sai ID/key, key hết TTL hoặc đọc sai node | `TYPE`, `TTL`, namespace, id chuẩn hóa |
| `ZMSCORE` trả ít score “thực” hơn số member hỏi | Các vị trí nil do member thiếu | Ghép theo index, không xóa phần tử null |
| `ZCARD` không tăng sau `ZADD` | `ZADD` chỉ cập nhật score của member cũ | Đối chiếu member ID, `ZSCORE` |
| `ZCOUNT 90 120` bằng 3 dù chỉ có hai mức điểm 90 và 120 | Đếm **member**, không đếm distinct score | Xem các member có score bằng nhau |
| `ZCOUNT 90 (120` thấp hơn dự kiến | Biên 120 bị loại | Kiểm tra dấu `(` trong tham số |
| `ZCOUNT -inf +inf` khác `ZCARD` ở hai lần gọi | Có writer/expiration xảy ra giữa hai lời gọi | Đo trên cùng snapshot nếu cần nhất quán |
| `ZCOUNT` trả 0 dù vừa có dữ liệu | Khoảng sai đơn vị, đảo biên, sai key, TTL | Kiểm tra đơn vị score, `ZSCORE` mẫu, `ZCARD` |
| `WRONGTYPE` | Key đang là String, Set hoặc Hash | `TYPE key`, schema version |

## 14. Các tình huống thiết kế thực tế

### 14.1. Bảng xếp hạng theo giải đấu

Một trò chơi lưu `season:2026:rank` với member là ID người chơi và score là tổng điểm. Khi người dùng mở trang cá nhân:

- `ZSCORE` lấy điểm của người chơi.
- `ZMSCORE` lấy điểm của nhóm bạn đang hiển thị trên một màn hình.
- `ZCARD` hiển thị tổng số người tham gia giải.
- `ZCOUNT 1000 +inf` hiển thị số người đạt từ 1.000 điểm trở lên.

Muốn hiển thị **top 10**, phải dùng `ZREVRANGE` hoặc `ZRANGE ... REV` với giới hạn phù hợp, không dùng `ZCOUNT` hoặc `ZSCORE`. Khi nhiều user bằng điểm, xác định quy tắc xếp hạng nghiệp vụ rõ ràng; thứ tự từ điển của member trong Redis không nhất thiết là quy tắc “đồng hạng” theo sản phẩm.

### 14.2. Chỉ mục job theo thời điểm

Một hệ thống có `jobs:scheduled`, score bằng thời điểm chạy theo epoch milliseconds. Có thể dùng:

~~~redis
ZCOUNT jobs:scheduled -inf 1735689600000
~~~

để biết có bao nhiêu job đến hạn ở mốc kiểm tra. Nếu cần chạy job, worker phải lấy/claim job có kiểm soát, vì hai worker chỉ dựa vào `ZCOUNT` có thể cùng nhìn thấy một số lượng nhưng chưa “giữ chỗ” công việc nào.

### 14.3. Phân lớp người dùng theo khoảng điểm

Một dịch vụ loyalty lưu điểm hiện có làm score:

~~~redis
ZCOUNT loyalty:members 0 99
ZCOUNT loyalty:members 100 499
ZCOUNT loyalty:members 500 +inf
~~~

Nếu các lớp là `[0,99]`, `[100,499]`, `[500,+inf]`, các khoảng không chồng nhau đối với **score số nguyên**. Nhưng nếu điểm có phần thập phân, giữa 99 và 100 tồn tại những giá trị như 99.5; chúng không thuộc lớp nào. Khi đó cần xác định biên kiểu `[0,100)`, `[100,500)`, `[500,+inf)` để bảo đảm bao phủ đúng miền score theo chính sách.

Ví dụ tương ứng:

~~~redis
ZCOUNT loyalty:members 0 (100
ZCOUNT loyalty:members 100 (500
ZCOUNT loyalty:members 500 +inf
~~~

Trong trường hợp score âm hoặc vô cực theo miền dữ liệu, cần xác định chính sách riêng; không mặc định mọi score không âm nếu ứng dụng có thể trừ điểm.

### 14.4. Quản lý “đã xem” không cần thứ tự

Nếu nghiệp vụ chỉ cần biết một ID có thuộc tập hay không, không cần score hoặc thứ tự, Redis **Set** với `SISMEMBER`/`SCARD` thường đơn giản hơn. Sorted Set phù hợp khi score thực sự mang ý nghĩa như thời điểm hoặc điểm xếp hạng; thêm score giả chỉ để dùng `ZCARD` gây độ phức tạp không cần thiết.

## 15. Bài thực hành từng bước

Các bài sau giả định dữ liệu thực hành được xóa trước khi khởi tạo; thực hiện trong Redis riêng. Đặt tên key có prefix `app:lab:`.

### Bài 1 — Một score, nhiều score, member không tồn tại

~~~redis
DEL app:lab:zset:exercise
ZADD app:lab:zset:exercise 10 alice 20 bob 20 carol 0 dave
ZSCORE app:lab:zset:exercise alice
ZSCORE app:lab:zset:exercise dave
ZSCORE app:lab:zset:exercise missing
ZMSCORE app:lab:zset:exercise bob missing alice bob
~~~

Yêu cầu: giải thích tại sao `dave` có score 0 nhưng `missing` trả nil; viết danh sách kết quả `ZMSCORE` theo vị trí và giải thích tại sao `bob` xuất hiện hai lần trong kết quả dù chỉ có một member `bob` trong ZSet.

### Bài 2 — Đếm tổng và đếm khoảng

~~~redis
ZCARD app:lab:zset:exercise
ZCOUNT app:lab:zset:exercise 10 20
ZCOUNT app:lab:zset:exercise (10 20
ZCOUNT app:lab:zset:exercise 10 (20
ZCOUNT app:lab:zset:exercise -inf +inf
~~~

Kỳ vọng với dữ liệu bài 1:

| Lệnh | Kết quả |
|---|---:|
| `ZCARD` | 4 |
| `ZCOUNT 10 20` | 3 |
| `ZCOUNT (10 20` | 2 |
| `ZCOUNT 10 (20` | 1 |
| `ZCOUNT -inf +inf` | 4 |

Giải thích ảnh hưởng của hai member `bob` và `carol` cùng score 20. Tại sao `ZCOUNT` không đếm “số mức điểm khác nhau”?

### Bài 3 — Cập nhật score không tạo thêm member

~~~redis
ZADD app:lab:zset:exercise 25 alice
ZCARD app:lab:zset:exercise
ZSCORE app:lab:zset:exercise alice
ZCOUNT app:lab:zset:exercise 20 +inf
~~~

Yêu cầu: giải thích `ZCARD` không đổi sau khi cập nhật `alice`; phân biệt số member và số lần cập nhật điểm.

### Bài 4 — Biên mở và số thực

~~~redis
DEL app:lab:zset:decimal
ZADD app:lab:zset:decimal 0.1 a 0.2 b 0.3 c
ZCOUNT app:lab:zset:decimal 0.1 0.3
ZCOUNT app:lab:zset:decimal (0.1 (0.3
ZCOUNT app:lab:zset:decimal 0.2 +inf
~~~

Yêu cầu: giải thích các kết quả theo biên. Sau đó giả sử score được tính qua nhiều phép cộng dấu phẩy động; nêu vì sao cần quan sát `ZSCORE` thực tế và kiểm soát đơn vị làm tròn trước khi đưa ra kết luận dựa trên một biên `0.3`.

### Bài 5 — Java và member null

Dùng lớp `SortedSetReadDemo` ở phần 11. Đổi `player:lan` thành `player:unknown` và quan sát cách Java `Double` trả null; thử một member có score đúng 0. Viết kiểm tra đúng hai trạng thái thay vì chuyển null thành 0.

### Bài 6 — Thiết kế API thống kê

Một API trả:

~~~json
{
  "totalPlayers": 10500,
  "playersAtLeast1000": 2300,
  "friendScores": {
    "u1": 1200,
    "u2": null,
    "u3": 850
  }
}
~~~

Hãy chọn lệnh Redis cho từng field và giải thích khi nào cần một snapshot nhất quán để tránh `totalPlayers` và `playersAtLeast1000` được tính ở hai thời điểm khác nhau. Đề xuất cách giới hạn số bạn bè được hỏi để request không quá lớn.

## 16. Câu hỏi tự kiểm tra

1. `ZSCORE` trả giá trị gì khi member không tồn tại? Vì sao khác score bằng 0?
2. `ZMSCORE` có bảo toàn thứ tự input và số vị trí trong phản hồi không?
3. Nếu yêu cầu `ZMSCORE` có cùng member hai lần, ZSet có tạo bản sao member đó không?
4. `ZCARD` đo số member hay tổng score?
5. Tại sao `ZCARD` có thể trả 0 khi key bị xóa/hết TTL?
6. `ZCOUNT key 90 120` có tính các member có score đúng 90 và 120 không?
7. Cú pháp nào diễn đạt khoảng `(90, 120]`? Cú pháp nào diễn đạt `[90, 120)`?
8. `ZCOUNT key -inf +inf` có quan hệ gì với `ZCARD key` khi dữ liệu không đổi?
9. `ZCOUNT` đếm distinct score hay số member trong khoảng?
10. Lệnh nào phù hợp để tìm top 10? Vì sao không dùng `ZCOUNT`?
11. Vì sao score floating point có thể làm điều kiện biên không trùng với một giá trị thập phân “lý tưởng”?
12. Nếu 2 lệnh `ZCARD` và `ZCOUNT` trả số khác nhau dù dùng khoảng toàn bộ, điều gì có thể đã xảy ra giữa hai lệnh?
13. Các lệnh này trong Redis Cluster có yêu cầu nhiều key cùng hash slot không? Khi nào bài toán nhiều ZSet mới làm phát sinh ràng buộc?
14. Nêu một tình huống mà Redis Set phù hợp hơn Sorted Set.

**Ghi nhớ:** `ZSCORE` đọc điểm của **một** member; `ZMSCORE` đọc điểm của **nhiều** member theo thứ tự yêu cầu; `ZCARD` đếm **tất cả** member; `ZCOUNT` đếm member **trong khoảng score** với biên đóng/mở rõ ràng. Khi thiết kế API trên Redis Sorted Set, hãy phân biệt score 0 với nil, cardinality với điểm, độ chính xác dấu phẩy động với kỳ vọng nghiệp vụ, và một lần đọc riêng lẻ với snapshot nhất quán.
