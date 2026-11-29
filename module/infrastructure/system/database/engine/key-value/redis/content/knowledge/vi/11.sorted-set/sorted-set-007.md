# ZREM và các lệnh xóa theo khoảng trong Redis Sorted Set

## 1. Mục tiêu bài học

**Redis Sorted Set (ZSET)** lưu các **member duy nhất**, mỗi member gắn với một **score dạng số thực**. Redis duy trì thứ tự theo score tăng dần; khi các member có cùng score, thứ tự được phân định theo giá trị member dưới dạng byte. Nhờ đó Sorted Set phù hợp với bảng xếp hạng, thống kê điểm, danh sách ưu tiên và tập dữ liệu có mốc thời gian.

Trong chương **Sorted Set** của module Redis, ngoài việc thêm và truy vấn dữ liệu, ứng dụng cần biết cách **loại bỏ member đã hết hiệu lực**. Có bốn lệnh quan trọng:

- `ZREM`: xóa chính xác một hoặc nhiều member theo **định danh**.
- `ZREMRANGEBYRANK`: xóa các member nằm trong **khoảng thứ hạng**.
- `ZREMRANGEBYSCORE`: xóa các member có **score trong khoảng cho trước**.
- `ZREMRANGEBYLEX`: xóa các member có **giá trị member trong khoảng từ điển**, chủ yếu khi tất cả member có cùng score.

Mục tiêu của bài là hiểu đúng ý nghĩa của từng khoảng, đếm số member thực sự bị xóa, xử lý giới hạn âm/dương, nhận biết ảnh hưởng tới TTL và tính nguyên tử, đồng thời triển khai quy trình dọn dữ liệu phù hợp trong ứng dụng Java.

> Các lệnh trong bài **xóa dữ liệu**. Hãy thử trên key có prefix `demo:zset:` trước khi sử dụng trên cache hoặc bảng xếp hạng thật.

## 2. Ôn lại cách Redis sắp xếp Sorted Set

Khởi tạo tập điểm thử nghiệm:

```redis
ZADD demo:zset:players 10 alice 20 bob 30 carol 40 dave 50 emma
ZRANGE demo:zset:players 0 -1 WITHSCORES
ZCARD demo:zset:players
TYPE demo:zset:players
```

Tập đang có năm member. Quan sát theo score tăng dần:

```text
Key: demo:zset:players                   Redis type: zset

Rank:      0          1          2          3          4
Member:  alice       bob       carol       dave       emma
Score:      10         20         30         40         50

Rank âm:   -5         -4         -3         -2         -1
            |                                        |
          thấp nhất                              cao nhất
```

Các khái niệm cần phân biệt:

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Member** | `bob` | Định danh duy nhất trong ZSET |
| **Score** | `20` | Giá trị dùng để xếp thứ tự |
| **Rank** | `1` | Vị trí theo score tăng dần, bắt đầu từ 0 |
| **Lexicographical order** | `alice` đứng trước `bob` khi cùng score | Quy tắc sắp xếp member theo byte khi score bằng nhau |
| **Cardinality** | `ZCARD key = 5` | Tổng số member của ZSET |

Ví dụ `ZADD` trả về số member mới được thêm, còn `ZCARD` trả về số member hiện có. `ZRANGE key 0 -1 WITHSCORES` cho danh sách theo score tăng dần; chỉ số `-1` là phần tử cuối cùng. Nếu muốn nhìn từ cao xuống thấp, có thể dùng `ZRANGE key 0 -1 REV WITHSCORES` trên phiên bản Redis hỗ trợ cú pháp `REV`, hoặc `ZREVRANGE` trên các phiên bản tương ứng.

**Rank là vị trí biến động**, không phải ID cố định. Khi một member bị xóa, các member phía sau có thể được đánh số rank lại. Score của member còn lại không tự thay đổi chỉ vì rank thay đổi.

## 3. Bảng so sánh các lệnh xóa

| Lệnh | Cú pháp | Tiêu chí chọn member để xóa | Trả về |
| --- | --- | --- | --- |
| `ZREM` | `ZREM key member [member ...]` | Tên member cụ thể | Số member thực sự bị xóa |
| `ZREMRANGEBYRANK` | `ZREMRANGEBYRANK key start stop` | Vị trí rank tăng dần, **bao gồm hai đầu** | Số member thực sự bị xóa |
| `ZREMRANGEBYSCORE` | `ZREMRANGEBYSCORE key min max` | Score trong khoảng, mặc định **bao gồm hai đầu** | Số member thực sự bị xóa |
| `ZREMRANGEBYLEX` | `ZREMRANGEBYLEX key min max` | Giá trị member trong khoảng từ điển được mô tả bằng cú pháp đặc biệt | Số member thực sự bị xóa |

Độ phức tạp danh nghĩa:

- `ZREM`: **O(M log N)** với N là số member trong ZSET, M là số member được yêu cầu xóa.
- `ZREMRANGEBYRANK`, `ZREMRANGEBYSCORE`, `ZREMRANGEBYLEX`: thường **O(log N + M)** với M là số member thực sự bị xóa.

Đây là mô tả độ phức tạp thuật toán; việc xóa hàng trăm nghìn member trong một lệnh vẫn có thể tạo độ trễ đáng kể. Redis thực thi mỗi lệnh với tính nguyên tử ở phạm vi thao tác, nên một lệnh xóa theo khoảng rất lớn còn có thể chiếm thời gian xử lý của server.

## 4. ZREM: xóa theo chính xác member

### 4.1. Cú pháp

```redis
ZREM key member [member ...]
```

`ZREM` loại bỏ các member có tên trùng với đối số trong Sorted Set đang lưu tại `key`:

- Member tồn tại → bị xóa, được tính vào kết quả.
- Member không tồn tại → bỏ qua, không tính là đã xóa.
- Key không tồn tại → kết quả `0`.
- Key tồn tại nhưng kiểu dữ liệu khác ZSET → lỗi `WRONGTYPE`.

Ví dụ:

```redis
DEL demo:zset:zrem
ZADD demo:zset:zrem 10 alice 20 bob 30 carol 40 dave
ZREM demo:zset:zrem bob ghost
ZRANGE demo:zset:zrem 0 -1 WITHSCORES
ZCARD demo:zset:zrem
```

`ZREM` trả `1`: chỉ `bob` thực sự tồn tại và bị xóa; `ghost` không có trong tập. Sau lệnh, tập còn `alice`, `carol`, `dave` với score cũ tương ứng là 10, 30, 40. `ZCARD` là `3`.

### 4.2. Xóa nhiều member trong một lệnh

```redis
ZREM demo:zset:zrem alice dave
```

Lệnh có thể trả `2` nếu cả hai member vẫn tồn tại. Redis xử lý toàn bộ yêu cầu trong một lệnh; so với việc gửi từng `ZREM`, số lần đi mạng có thể ít hơn.

**Giá trị trả về là số member đã xóa**, không phải số tên đối số được truyền. Truyền tên không tồn tại không làm lệnh thất bại. Nếu yêu cầu xóa một member cụ thể và kết quả là `0`, đây thường là kết quả hợp lệ của một thao tác xóa lặp lại.

### 4.3. ZREM theo member, không theo score

Ví dụ cùng score:

```redis
DEL demo:zset:zrem:ties
ZADD demo:zset:zrem:ties 100 alice 100 bob 100 carol
ZREM demo:zset:zrem:ties bob
ZRANGE demo:zset:zrem:ties 0 -1 WITHSCORES
```

`ZREM ... bob` chỉ xóa `bob`. Nó **không xóa** các member khác cũng có score 100. Đây là khác biệt lớn so với `ZREMRANGEBYSCORE key 100 100`, vốn sẽ chọn toàn bộ các member đang có score 100.

### 4.4. Ứng dụng thích hợp

Sử dụng `ZREM` khi đã biết **định danh đối tượng cần xóa**:

- Một sản phẩm bị ngừng bán cần rời khỏi danh sách đề xuất theo điểm.
- Một user đã rút khỏi bảng xếp hạng và không còn đủ điều kiện tham gia.
- Một job bị hủy cần bị loại khỏi tập lên lịch bằng thời điểm thực thi.
- Một session ID không còn hiệu lực cần được xóa khỏi tập index theo thời gian.

Nếu nghiệp vụ cần biết member có phải của tenant hiện tại hoặc quyền của request có hợp lệ không, kiểm tra ở lớp ứng dụng hoặc cơ chế bảo mật phù hợp trước khi thực thi `ZREM`. Bản thân lệnh chỉ biết key và member.

## 5. ZREMRANGEBYRANK: xóa theo khoảng vị trí

### 5.1. Cú pháp và rank được đánh số thế nào?

```redis
ZREMRANGEBYRANK key start stop
```

Thứ hạng được tính theo **score tăng dần**:

- Rank `0` là member có score thấp nhất.
- Rank `1` là member thứ hai từ thấp lên.
- Rank `-1` là member cuối cùng, thường có score cao nhất.
- Rank `-2` là member áp cuối.
- **Khoảng gồm cả `start` và `stop`**.

Ví dụ:

```redis
DEL demo:zset:rank
ZADD demo:zset:rank 10 alice 20 bob 30 carol 40 dave 50 emma
ZREMRANGEBYRANK demo:zset:rank 0 1
ZRANGE demo:zset:rank 0 -1 WITHSCORES
```

`ZREMRANGEBYRANK ... 0 1` xóa hai member rank 0 và 1 là `alice` và `bob`. Lệnh trả `2`; tập còn `carol`, `dave`, `emma`, với rank mới là 0, 1, 2.

### 5.2. Chỉ số âm

Chỉ số âm hữu ích khi muốn thao tác theo vị trí tính từ cuối danh sách:

```redis
DEL demo:zset:rank:negative
ZADD demo:zset:rank:negative 10 alice 20 bob 30 carol 40 dave 50 emma
ZREMRANGEBYRANK demo:zset:rank:negative -2 -1
ZRANGE demo:zset:rank:negative 0 -1 WITHSCORES
```

Hai rank cuối là `dave` và `emma`, vì vậy kết quả xóa là `2` và tập còn `alice`, `bob`, `carol`.

Một số khoảng dễ nhớ:

| Khoảng rank | Ý nghĩa |
| --- | --- |
| `0 0` | Chỉ member có rank thấp nhất |
| `0 2` | Ba member rank 0, 1 và 2 |
| `-1 -1` | Member ở cuối (rank cao nhất) |
| `-3 -1` | Ba member ở cuối nếu đủ số lượng |
| `0 -1` | Toàn bộ Sorted Set |
| `0 -101` | Xóa phần score thấp để **giữ lại tối đa 100 member cao nhất** |

Với `0 -101`, nếu tập có không quá 100 member thì không có gì bị xóa; nếu có 130 member, xóa 30 member đầu và giữ 100 member cuối. Việc tính rank được thực hiện theo trạng thái của Sorted Set tại thời điểm lệnh chạy.

### 5.3. Ví dụ giới hạn bảng xếp hạng top 100

Nếu một ZSET chứa điểm người dùng, ứng dụng muốn giữ 100 member có score cao nhất:

```redis
ZREMRANGEBYRANK prod:shop:ranking:weekly:2026w48 0 -101
```

Đây là thao tác cắt bỏ những member có **score thấp nhất**. Khi có cùng score ở ranh giới top 100, thứ tự từ điển của member sẽ được dùng để phá thế hòa; vì thế nhóm “top 100 theo score” có thể loại một số user đang đồng điểm. Nếu nghiệp vụ yêu cầu **giữ tất cả người đồng hạng** hoặc dùng luật phụ riêng, cần thiết kế cách xác định ranh giới thay vì chỉ cắt theo rank.

Nếu ứng dụng vừa cập nhật điểm vừa cắt top 100 bằng **hai lệnh riêng**, client khác có thể xen vào giữa. Khi yêu cầu trạng thái sau mỗi cập nhật luôn đáp ứng giới hạn, có thể gộp `ZADD` và `ZREMRANGEBYRANK` vào Lua script hoặc một transaction phù hợp; xem phần về tính nguyên tử ở dưới.

### 5.4. Trường hợp rank vượt phạm vi

Redis xử lý các giới hạn vượt ngoài số lượng phần tử theo ý nghĩa khoảng hiện có. Nếu `start` lớn hơn vị trí cuối hoặc khoảng không chứa rank hợp lệ, lệnh trả `0`. Không tạo key mới và không báo lỗi chỉ vì rank nằm ngoài danh sách.

**Cẩn thận:** rank là **vị trí**. Khi xóa các member rank thấp nhất, rank của member còn lại được đánh lại. Nếu ứng dụng đọc `ZRANK` rồi chờ một thời gian mới xóa theo rank, dữ liệu giữa hai thời điểm có thể đã thay đổi.

## 6. ZREMRANGEBYSCORE: xóa theo khoảng điểm

### 6.1. Cú pháp

```redis
ZREMRANGEBYSCORE key min max
```

Lệnh chọn những member có score nằm trong khoảng từ `min` đến `max`. **Mặc định hai đầu đều được bao gồm**:

```redis
DEL demo:zset:score
ZADD demo:zset:score 10 alice 20 bob 30 carol 40 dave 50 emma
ZREMRANGEBYSCORE demo:zset:score 20 40
ZRANGE demo:zset:score 0 -1 WITHSCORES
```

Ba member `bob` (20), `carol` (30), `dave` (40) bị xóa. Lệnh trả `3`; tập còn `alice` và `emma`.

### 6.2. Cận mở với dấu ngoặc tròn

Đặt `(` trước một cận để **loại trừ** đúng giá trị score ở cận đó:

```redis
DEL demo:zset:score:exclusive
ZADD demo:zset:score:exclusive 10 alice 20 bob 30 carol 40 dave 50 emma
ZREMRANGEBYSCORE demo:zset:score:exclusive (20 40
ZRANGE demo:zset:score:exclusive 0 -1 WITHSCORES
```

Khoảng `(20 40` có nghĩa **20 < score ≤ 40**. Vì vậy `carol` và `dave` bị xóa; `bob` ở score 20 còn lại, `alice` và `emma` cũng còn lại. Lệnh trả `2`.

Các mẫu thường gặp:

| Cận điểm | Nghĩa |
| --- | --- |
| `10 20` | \(10 \le s \le 20\) |
| `(10 20` | \(10 < s \le 20\) |
| `10 (20` | \(10 \le s < 20\) |
| `(10 (20` | \(10 < s < 20\) |
| `-inf 20` | Mọi score nhỏ hơn hoặc bằng 20 |
| `-inf (20` | Mọi score **nhỏ hơn** 20 |
| `30 +inf` | Mọi score lớn hơn hoặc bằng 30 |
| `-inf +inf` | Tất cả các member |

Trong bảng, `s` là score hiện có. `-inf` và `+inf` là các cận không giới hạn mà Redis hiểu trong cú pháp khoảng điểm. Nếu `min` lớn hơn `max` thì không có member nào thuộc khoảng và lệnh thường trả `0`.

### 6.3. Xóa dữ liệu quá hạn dựa trên timestamp score

Một cách dùng Sorted Set là lưu **thời điểm hết hiệu lực** dưới dạng score (Unix timestamp). Ví dụ:

```redis
DEL demo:zset:deadlines
ZADD demo:zset:deadlines 1000 task-A 2000 task-B 3000 task-C 4000 task-D
ZREMRANGEBYSCORE demo:zset:deadlines -inf 2500
ZRANGE demo:zset:deadlines 0 -1 WITHSCORES
```

Trong ví dụ quy ước score là mốc thời gian minh họa, lệnh dọn mọi member có score **≤ 2500**, tức `task-A` và `task-B`; tập còn `task-C` và `task-D`.

Đối với dữ liệu thật, ứng dụng phải thống nhất timestamp **tính bằng giây hoặc mili giây**, và dùng thời điểm hiện tại từ nguồn phù hợp. Khi tính deadline theo múi giờ địa phương, cần chuyển sang Unix timestamp chính xác trước khi ghi score.

Ví dụ logic trong ứng dụng:

```text
score(member) = expiresAtEpochMillis
threshold     = currentEpochMillis
remove score <= threshold
```

Đây là thao tác **xóa index** các member quá hạn khỏi Sorted Set. Nó **không tự xóa các key Redis riêng lẻ** lưu nội dung tương ứng của member. Nếu một member là ID trỏ đến key cache khác, cần có quy trình dọn dữ liệu đi kèm và xử lý cạnh tranh giữa worker.

### 6.4. Khác biệt giữa xóa theo rank và score

Hai lệnh có thể cho kết quả rất khác:

- `ZREMRANGEBYRANK key 0 9` xóa tối đa 10 member đứng đầu theo **vị trí**, dù score của chúng là bao nhiêu.
- `ZREMRANGEBYSCORE key -inf 10` xóa **mọi member có score ≤ 10**, có thể là 0, 1 hoặc hàng nghìn member.

Chọn **rank** khi mục tiêu là giữ top K hoặc bỏ đúng một số vị trí. Chọn **score** khi mục tiêu là một ngưỡng điểm, mốc thời gian hoặc mức ưu tiên cố định.

## 7. ZREMRANGEBYLEX: xóa theo khoảng từ điển

### 7.1. Khi nào lexicographical range có ý nghĩa?

`ZREMRANGEBYLEX` xóa member dựa trên thứ tự **so sánh member theo byte**, thường dùng khi **tất cả member của ZSET có cùng score**. Khi điểm bằng nhau, Sorted Set xếp theo thứ tự từ điển (lexicographical order), nhờ đó một khoảng member có ý nghĩa rõ ràng.

> Nếu các member có **score khác nhau**, không nên áp dụng `ZREMRANGEBYLEX` như thể Redis sẽ bỏ qua score rồi quét theo từ điển toàn cục. Kết quả với score không đồng nhất không có ngữ nghĩa lex-range đáng tin cậy theo hợp đồng lệnh. Hãy chuẩn hóa score bằng nhau hoặc dùng cách thiết kế khác.

### 7.2. Cú pháp và quy tắc cận

```redis
ZREMRANGEBYLEX key min max
```

Khác `ZREMRANGEBYSCORE`, cận lex phải dùng các ký hiệu:

| Cú pháp cận | Ý nghĩa |
| --- | --- |
| `[value` | Bao gồm đúng member `value` ở cận |
| `(value` | Không bao gồm đúng member `value` ở cận |
| `-` | Cận dưới không giới hạn |
| `+` | Cận trên không giới hạn |

Hai cận của khoảng thông thường phải bắt đầu bằng `[` hoặc `(` (ngoại trừ `-` và `+`). Dấu `[` ở đây là **ký hiệu của Redis**, không phải ký tự thuộc member. Không được diễn giải `[beta` thành tên member có thêm dấu ngoặc vuông.

### 7.3. Ví dụ xóa khoảng tên

```redis
DEL demo:zset:lex
ZADD demo:zset:lex 0 alpha 0 beta 0 bravo 0 charlie 0 delta
ZRANGE demo:zset:lex 0 -1
ZREMRANGEBYLEX demo:zset:lex [beta [charlie
ZRANGE demo:zset:lex 0 -1
```

Tất cả member có score `0`. Lệnh xóa theo lex từ `beta` đến `charlie`, **bao gồm cả hai đầu**; các member bị xóa là `beta`, `bravo` và `charlie`. Kết quả `3`; tập còn `alpha` và `delta`.

Ví dụ cận mở:

```redis
DEL demo:zset:lex:exclusive
ZADD demo:zset:lex:exclusive 0 alpha 0 beta 0 bravo 0 charlie 0 delta
ZREMRANGEBYLEX demo:zset:lex:exclusive (beta [charlie
ZRANGE demo:zset:lex:exclusive 0 -1
```

Khoảng này **không bao gồm `beta`**, nhưng bao gồm `bravo` và `charlie`. Lệnh trả `2`, tập còn `alpha`, `beta` và `delta`.

### 7.4. Ví dụ xóa theo tiền tố

Một ví dụ dễ hiểu là các member cùng score `0` và bắt đầu bằng chữ thường `a`:

```redis
DEL demo:zset:lex:prefix
ZADD demo:zset:lex:prefix 0 apple 0 apricot 0 banana 0 blueberry
ZREMRANGEBYLEX demo:zset:lex:prefix [a (b
ZRANGE demo:zset:lex:prefix 0 -1
```

Với dữ liệu ASCII chữ thường này, khoảng `[a (b` chọn những member đứng từ `a` (bao gồm) đến trước `b`; do vậy `apple` và `apricot` bị xóa. Các member `banana` và `blueberry` còn lại.

Kỹ thuật theo tiền tố phải được thiết kế dựa trên **thứ tự byte**, tính phân biệt chữ hoa/chữ thường và encoding. Nó không tự hiểu ngôn ngữ tự nhiên, dấu tiếng Việt hay quy tắc so sánh từ điển theo locale. Nếu có identifier chứa ký tự Unicode hoặc nhị phân, cần xác định rõ cách mã hóa và giới hạn cận trước khi triển khai.

### 7.5. So sánh lex và score

`ZREMRANGEBYLEX` kiểm tra **giá trị member** ở một khoảng byte, với tiền đề score phù hợp; `ZREMRANGEBYSCORE` kiểm tra **giá trị score**. Ví dụ hai member cùng tên bắt đầu bằng `a` nhưng có score khác nhau không tạo ra một khu vực lex độc lập để xóa một cách trực quan.

Nếu muốn tra cứu/xóa bằng prefix của member và đồng thời xếp hạng bằng score khác nhau, có thể cần một **index riêng** phục vụ truy vấn lex, hoặc chọn kiểu cấu trúc phù hợp hơn. Tránh ép một Sorted Set vừa làm bảng điểm vừa làm index lex mà không xác định thứ tự của nó.

## 8. Giá trị trả về và trường hợp biên

Cả bốn lệnh xóa đều trả về **số member bị xóa thực tế**. Kết quả `0` không nhất thiết là lỗi: có thể key không tồn tại, member được yêu cầu đã bị xóa, hoặc khoảng không chứa member nào.

| Trạng thái đầu vào | `ZREM` | Xóa theo rank/score/lex |
| --- | --- | --- |
| Key không tồn tại | Trả `0` | Trả `0` |
| Key ZSET tồn tại nhưng member/khoảng không khớp | Trả `0` | Trả `0` |
| Có một số member khớp | Xóa member được gọi, trả số xóa | Xóa member trong khoảng, trả số xóa |
| Xóa hết member của ZSET | Key ZSET bị xóa | Key ZSET bị xóa |
| Key tồn tại nhưng là `string`/`hash`/`list` | Báo `WRONGTYPE` | Báo `WRONGTYPE` |

Đối với rank và score, **cận đầu/cuối** phải có cú pháp hợp lệ; cận không hợp lệ gây lỗi chứ không đơn giản trả `0`. Đối với lex, thiếu `[`/`(` ở cận cụ thể hoặc dùng cận sai cú pháp cũng gây lỗi.

### 8.1. Xóa member cuối cùng

```redis
DEL demo:zset:last
ZADD demo:zset:last 42 only
ZREM demo:zset:last only
ZCARD demo:zset:last
EXISTS demo:zset:last
TYPE demo:zset:last
```

Sau `ZREM`, key ZSET không còn member nên **biến mất**; `ZCARD` trả `0`, `EXISTS` trả `0` và `TYPE` trả `none`. Redis không giữ một Sorted Set rỗng như một key độc lập.

### 8.2. Tên member khác với rank hoặc score

Ví dụ:

```redis
DEL demo:zset:identity
ZADD demo:zset:identity 100 "100" 200 "200"
ZREM demo:zset:identity 100
ZRANGE demo:zset:identity 0 -1 WITHSCORES
```

`ZREM ... 100` xóa **member có tên chuỗi `"100"`**, chứ không xóa mọi member với score 100. Cách đặt tên số và score số có thể giống nhau về hình thức nhưng là hai trường thông tin khác nhau.

## 9. Tác động tới TTL và vòng đời Sorted Set

TTL thông thường áp dụng cho **cả key ZSET**. Các lệnh `ZREM` và `ZREMRANGE...` chỉ xóa member; chúng không tự gán TTL hay gia hạn key:

```redis
DEL demo:zset:ttl
ZADD demo:zset:ttl 10 alice 20 bob 30 carol
EXPIRE demo:zset:ttl 600
TTL demo:zset:ttl
ZREM demo:zset:ttl bob
TTL demo:zset:ttl
ZREMRANGEBYSCORE demo:zset:ttl -inf 10
TTL demo:zset:ttl
```

Khi ZSET vẫn còn `carol`, TTL vẫn tồn tại và tiếp tục giảm theo thời gian. Nếu xóa `carol` nữa:

```redis
ZREM demo:zset:ttl carol
EXISTS demo:zset:ttl
TTL demo:zset:ttl
ZADD demo:zset:ttl 40 dave
TTL demo:zset:ttl
```

`EXISTS` sau khi xóa phần tử cuối trả `0` và `TTL` trả `-2`. Sau `ZADD` tạo lại key, nếu chưa đặt expiration thì `TTL` trả `-1`; **TTL cũ không được khôi phục**.

Không nhầm hai cơ chế:

- **TTL key:** Redis tự làm key hết hạn theo thời điểm gắn với key.
- **Dọn member theo score:** ứng dụng chủ động gọi `ZREMRANGEBYSCORE` theo mốc số do mình chọn.

Một ZSET dùng làm index timestamp có thể không đặt TTL trên cả key để giữ các member còn hiệu lực lâu dài. Trái lại, nếu key đại diện cho một bảng xếp hạng theo tuần, ứng dụng có thể gắn TTL để tự xóa toàn bộ bảng khi tuần đó không còn cần thiết. Hai cách giải quyết vòng đời ở **cấp khác nhau**.

## 10. Tính nguyên tử và cập nhật đồng thời

### 10.1. Một lệnh xóa là nguyên tử

Mỗi lệnh `ZREM` hoặc `ZREMRANGE...` là một thao tác Redis đơn lẻ. Khi `ZREMRANGEBYRANK` xóa các rank từ 0 đến 9, Redis xác định và xóa trong quá trình thực thi lệnh đó, không cho phép một lệnh Redis khác xen giữa từng thao tác xóa bên trong cùng lệnh.

Tuy nhiên, chuỗi **đọc rồi quyết định xóa** không nguyên tử:

```text
Client A: ZRANGE board 0 9  -> lấy 10 member thấp nhất
Client B: ZADD board 999 user-X
Client A: ZREMRANGEBYRANK board 0 9
```

Lệnh xóa cuối đánh giá rank trên **trạng thái mới**, có thể khác danh sách Client A đã đọc. Nếu mục đích chỉ là “xóa 10 rank thấp nhất ở thời điểm thực thi”, cứ gọi `ZREMRANGEBYRANK` trực tiếp. Nếu mục đích là “xóa đúng những ID vừa đọc”, phải xác định cơ chế phù hợp với cạnh tranh giữa các client.

### 10.2. Ghi điểm và giữ top K trong một thao tác nguyên tử

Nếu một bảng xếp hạng chỉ được chứa tối đa 100 member có score cao nhất sau mỗi lần cập nhật, có thể sử dụng Lua script:

```lua
-- KEYS[1] : sorted-set key
-- ARGV[1] : score moi
-- ARGV[2] : member
-- Redis Cluster: script nay truy cap mot key, khong co cross-slot.

redis.call('ZADD', KEYS[1], ARGV[1], ARGV[2])
local removed = redis.call('ZREMRANGEBYRANK', KEYS[1], 0, -101)
return removed
```

Đoạn script thực hiện cập nhật score và cắt bỏ các member thấp nhất **như một thao tác nguyên tử**, vì Redis thực thi script trên server. Khi ZSET đã có dưới 100 member, lệnh cắt trả 0. Nếu member được thêm vào có điểm quá thấp, nó có thể bị loại ngay; do vậy `ZADD` thành công không chứng minh rằng member sẽ còn nằm trong top 100 sau script.

**Cần lưu ý:** Lua script chạy trong Redis và có thể chặn các lệnh khác trong lúc thực thi; không nên biến một lần cập nhật bảng xếp hạng thành thao tác quá lớn. Việc chạy script trên Cluster phải tuân thủ quy tắc khai báo key; với script minh họa trên chỉ có một `KEYS[1]`.

### 10.3. Không tự đồng bộ với database hoặc sự kiện

Giả sử ứng dụng gọi `ZREM` để xóa ID đơn hàng rồi mới xóa bản ghi trong database. Nếu chương trình lỗi ở bước database, trạng thái có thể lệch nhau. Redis không cung cấp transaction phân tán tự động với hệ lưu trữ bên ngoài. Cần xác định nguồn sự thật, chiến lược retry/idempotency và cơ chế đồng bộ theo yêu cầu nghiệp vụ.

Nếu member đang được một consumer xử lý, xóa nó khỏi ZSET chỉ có nghĩa là **loại khỏi index**, không tự hủy được công việc đã bắt đầu ở service khác.

## 11. Sử dụng với Java/Jedis

Jedis là một Redis client phổ biến cho Java. Đoạn ví dụ dưới đây sử dụng Redis tại `localhost:6379` dành cho môi trường thực hành; dự án cần cấu hình dependency Jedis, xác thực, TLS và kết nối phù hợp khi dùng thật.

```java
import redis.clients.jedis.Jedis;

public class RedisSortedSetRemovalDemo {
    public static void main(String[] args) {
        String byMember = "demo:zset:java:members";
        String byRank   = "demo:zset:java:ranks";
        String byScore  = "demo:zset:java:scores";
        String byLex    = "demo:zset:java:lex";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Chuan bi key minh hoa, de co the chay lai.
            jedis.del(byMember, byRank, byScore, byLex);

            jedis.zadd(byMember, 10.0, "alice");
            jedis.zadd(byMember, 20.0, "bob");
            jedis.zadd(byMember, 30.0, "carol");
            long memberRemoved = jedis.zrem(byMember, "bob", "missing");
            System.out.println("ZREM = " + memberRemoved); // 1

            jedis.zadd(byRank, 10.0, "alice");
            jedis.zadd(byRank, 20.0, "bob");
            jedis.zadd(byRank, 30.0, "carol");
            long rankRemoved = jedis.zremrangeByRank(byRank, 0, 1);
            System.out.println("ZREMRANGEBYRANK = " + rankRemoved); // 2

            jedis.zadd(byScore, 10.0, "alice");
            jedis.zadd(byScore, 20.0, "bob");
            jedis.zadd(byScore, 30.0, "carol");
            long scoreRemoved = jedis.zremrangeByScore(byScore, 10.0, 20.0);
            System.out.println("ZREMRANGEBYSCORE = " + scoreRemoved); // 2

            // Lex-range co y nghia ro rang khi tat ca score bang nhau.
            jedis.zadd(byLex, 0.0, "alpha");
            jedis.zadd(byLex, 0.0, "beta");
            jedis.zadd(byLex, 0.0, "bravo");
            jedis.zadd(byLex, 0.0, "charlie");
            long lexRemoved = jedis.zremrangeByLex(byLex, "[beta", "[charlie");
            System.out.println("ZREMRANGEBYLEX = " + lexRemoved); // 3

            System.out.println("Members left = " + jedis.zcard(byMember)); // 2
            System.out.println("Ranks left = " + jedis.zcard(byRank));     // 1
            System.out.println("Scores left = " + jedis.zcard(byScore));   // 1
            System.out.println("Lex left = " + jedis.zcard(byLex));       // 1
        }
    }
}
```

Các phương thức Jedis và overload có thể khác theo phiên bản thư viện; cần đối chiếu API của phiên bản đang sử dụng trước khi đưa code vào dự án. Ví dụ dùng cận điểm số thực Java `double` để minh họa, còn khi thao tác với `-inf`, `+inf` hoặc cận mở `(score` phải dùng overload/kiểu đối số hỗ trợ cú pháp Redis tương ứng.

### 11.1. Dùng giá trị trả về đúng mục đích

`ZREM` và các lệnh `ZREMRANGE...` đều trả số member thực sự bị loại. Nếu một API “xóa user khỏi ranking” trả về 0, có thể member đã vắng mặt hoặc tác vụ xóa lặp lại; không nên tự coi 0 là lỗi hệ thống. Ngược lại, lỗi kết nối hoặc `WRONGTYPE` là lỗi khác và phải được xử lý riêng.

### 11.2. Giữ tầng Java độc lập với cú pháp tên key

Đặt tên key theo môi trường và domain, ví dụ:

```text
prod:shop:ranking:weekly:2026w48
prod:shop:catalog:products:by-score
prod:shop:scheduler:jobs:by-deadline
```

Hàm tạo key dùng chung giúp giảm rủi ro một service xóa nhầm Sorted Set của service khác. Redis ACL và quyền ứng dụng vẫn phải kiểm soát quyền thực thi các lệnh ghi/xóa; tên namespace không tự là ranh giới bảo mật.

## 12. Redis Cluster, hiệu năng và cách dọn dữ liệu

### 12.1. Một ZSET là một key

Trong Redis Cluster, một Sorted Set nằm trên **một hash slot**. Bốn lệnh trong bài đều chỉ truy cập một key, vì vậy không gặp yêu cầu cùng slot của thao tác đa key. Tuy nhiên, một key bảng xếp hạng có hàng triệu member và tần suất cập nhật/xóa cao có thể thành **hot key** ở một shard.

Nếu chia bảng xếp hạng theo tuần, khu vực hoặc tenant thành nhiều key, ứng dụng sẽ có thêm bài toán tổng hợp kết quả. Redis không tự phân tán member của một key ZSET ra nhiều slot.

### 12.2. Xóa lượng lớn trong một lệnh

Ví dụ:

```redis
ZREMRANGEBYSCORE prod:shop:scheduler:jobs:by-deadline -inf +inf
```

Cú pháp này xóa **toàn bộ member** của một ZSET nếu key tồn tại. Dù hợp lệ, không nên chạy trên production chỉ để dọn ngẫu nhiên. Xóa khối lượng lớn cần đo độ trễ và chọn cửa sổ/batch hợp lý. Nếu thật sự muốn bỏ cả key, `DEL` hoặc `UNLINK` có thể phù hợp hơn tùy mục tiêu và chính sách vận hành; chúng có phạm vi xóa **toàn bộ key**, không chọn member theo khoảng.

Khi cần giữ top 100, `ZREMRANGEBYRANK key 0 -101` thường đơn giản hơn lấy toàn bộ thành viên về Java rồi xóa từng member. Khi cần dọn đến deadline, `ZREMRANGEBYSCORE key -inf threshold` phù hợp hơn duyệt từng member với `ZRANGE` rồi gọi `ZREM`.

### 12.3. Theo dõi trước và sau khi dọn

```redis
TYPE demo:zset:players
ZCARD demo:zset:players
ZRANGE demo:zset:players 0 9 WITHSCORES
TTL demo:zset:players
```

`TYPE` xác nhận kiểu, `ZCARD` đếm member, `ZRANGE` giới hạn 10 member ở đầu để quan sát và `TTL` kiểm tra vòng đời của key. Trên tập dữ liệu lớn, không nên gọi `ZRANGE key 0 -1` liên tục trong request chỉ để đếm phần tử; dùng `ZCARD`.

Đối với quy trình xóa theo khoảng, cần theo dõi số member đã xóa, cardinality còn lại và độ trễ thao tác. Tránh log toàn bộ nội dung nhạy cảm của member chỉ để phục vụ thống kê.

## 13. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `ZREM key 100` để xóa mọi score 100 | Chỉ xóa member tên `"100"` | Dùng `ZREMRANGEBYSCORE key 100 100` khi muốn xóa theo score |
| Nghĩ `ZREMRANGEBYRANK 0 9` xóa 9 member | Khoảng gồm cả hai đầu nên có thể xóa 10 | Tính `stop - start + 1` khi rank hợp lệ |
| Nhầm rank 0 là score cao nhất | Xóa nhầm người dẫn đầu hoặc nhóm cần giữ | Nhớ rank mặc định tăng dần theo score |
| Dùng `ZREMRANGEBYRANK key 0 -1` như “giữ top 1” | Xóa **toàn bộ** ZSET | Đọc kỹ chỉ số âm; dùng `0 -101` nếu giữ top 100 |
| Dùng khoảng score `20 40` nhưng nghĩ loại trừ cận | Xóa cả score 20 và 40 | Dùng `(20` / `(40` khi muốn cận mở |
| Truyền timestamp milliseconds vào logic đang dùng seconds | Xóa quá nhiều hoặc quá ít member | Đặt tên biến có đơn vị và thống nhất score |
| Dùng `ZREMRANGEBYLEX` trên score không đồng nhất | Kết quả không theo một thứ tự lex thuần | Giữ cùng score hoặc dùng index khác |
| Dùng cận lex `beta` thay vì `[beta` | Cú pháp cận không hợp lệ | Dùng `[`/`(` hoặc `-`/`+` |
| Tin rằng xóa hết member vẫn còn key rỗng | Key biến mất, TTL mất | Thiết kế tái tạo key và đặt expiration phù hợp |
| Gọi `ZRANGE` rồi xóa theo rank với giả định không đổi | Member có thể bị thêm/xóa giữa hai lệnh | Thực thi thao tác phù hợp bằng một lệnh/script |
| Xóa một dải lớn ngay trên server đang tải cao | Độ trễ tăng do thao tác tốn CPU | Chọn cách dọn theo batch/ngưỡng và quan sát độ trễ |
| Nghĩ xóa member index cũng xóa payload ở key khác | Dữ liệu thực có thể vẫn còn | Có quy trình đồng bộ index và nguồn sự thật |

## 14. Bài thực hành có kết quả kỳ vọng

Chỉ sử dụng Redis dành cho học tập. Các lệnh minh họa cố ý `DEL` key có prefix `demo:zset:lab:` để mỗi bài có trạng thái đầu vào rõ ràng.

### Bài 1: ZREM chỉ xóa member được chỉ định

```redis
DEL demo:zset:lab:members
ZADD demo:zset:lab:members 10 A 20 B 30 C
ZREM demo:zset:lab:members B X
ZRANGE demo:zset:lab:members 0 -1 WITHSCORES
ZCARD demo:zset:lab:members
```

**Kỳ vọng:** `ZREM` trả `1`; các member còn lại là `A(10)` và `C(30)`; `ZCARD = 2`.

### Bài 2: Xóa theo rank

```redis
DEL demo:zset:lab:rank
ZADD demo:zset:lab:rank 10 A 20 B 30 C 40 D 50 E
ZREMRANGEBYRANK demo:zset:lab:rank 0 1
ZRANGE demo:zset:lab:rank 0 -1 WITHSCORES
```

**Kỳ vọng:** xóa `A` và `B`, trả `2`; còn `C(30), D(40), E(50)`.

### Bài 3: Rank âm

```redis
DEL demo:zset:lab:rank-negative
ZADD demo:zset:lab:rank-negative 10 A 20 B 30 C 40 D 50 E
ZREMRANGEBYRANK demo:zset:lab:rank-negative -2 -1
ZRANGE demo:zset:lab:rank-negative 0 -1 WITHSCORES
```

**Kỳ vọng:** xóa `D` và `E`, còn `A`, `B` và `C`.

### Bài 4: Score bao gồm và loại trừ cận

```redis
DEL demo:zset:lab:score-in demo:zset:lab:score-ex
ZADD demo:zset:lab:score-in 10 A 20 B 30 C 40 D 50 E
ZADD demo:zset:lab:score-ex 10 A 20 B 30 C 40 D 50 E
ZREMRANGEBYSCORE demo:zset:lab:score-in 20 40
ZREMRANGEBYSCORE demo:zset:lab:score-ex (20 (40
ZRANGE demo:zset:lab:score-in 0 -1 WITHSCORES
ZRANGE demo:zset:lab:score-ex 0 -1 WITHSCORES
```

**Kỳ vọng:** khoảng đóng xóa ba member `B, C, D`, trả `3`; khoảng mở ở cả hai đầu chỉ xóa `C`, trả `1`.

### Bài 5: Xóa theo lex khi score bằng nhau

```redis
DEL demo:zset:lab:lex
ZADD demo:zset:lab:lex 0 alpha 0 beta 0 bravo 0 charlie 0 delta
ZREMRANGEBYLEX demo:zset:lab:lex [beta [charlie
ZRANGE demo:zset:lab:lex 0 -1
```

**Kỳ vọng:** xóa `beta`, `bravo`, `charlie`, trả `3`; còn `alpha` và `delta`.

### Bài 6: TTL khi xóa member cuối

```redis
DEL demo:zset:lab:ttl
ZADD demo:zset:lab:ttl 1 only
EXPIRE demo:zset:lab:ttl 300
ZREM demo:zset:lab:ttl only
EXISTS demo:zset:lab:ttl
TTL demo:zset:lab:ttl
ZADD demo:zset:lab:ttl 2 new
TTL demo:zset:lab:ttl
```

**Kỳ vọng:** `ZREM` trả `1`; sau đó `EXISTS = 0` và `TTL = -2`; sau `ZADD` tạo lại key, `TTL = -1` vì chưa đặt TTL mới.

### Bài 7: Xóa khi key chưa tồn tại và key sai kiểu

```redis
DEL demo:zset:lab:missing demo:zset:lab:wrong
ZREM demo:zset:lab:missing A
ZREMRANGEBYRANK demo:zset:lab:missing 0 1
SET demo:zset:lab:wrong "plain-string"
ZREMRANGEBYSCORE demo:zset:lab:wrong 0 100
```

**Kỳ vọng:** hai lệnh xóa đầu trả `0`; lệnh xóa theo score trên key String báo lỗi `WRONGTYPE`.

## 15. Bài tập tình huống: giữ top 100 và dọn job quá hạn

Một dịch vụ `shop` có hai Sorted Set:

1. `prod:shop:ranking:weekly:2026w48` lưu điểm người dùng để hiển thị bảng xếp hạng 100 người có điểm cao nhất.
2. `prod:shop:scheduler:jobs:by-deadline` lưu member là job ID và score là deadline dạng Unix timestamp theo mili giây.

Yêu cầu:

- Sau mỗi lần ghi điểm, ranking không được vượt 100 member.
- Một tác vụ dọn chỉ loại các job đã đến hạn, tức `deadline ≤ nowEpochMillis`.
- Không nhầm thao tác “xóa khỏi index” với “đã xử lý job thành công”.

**Gợi ý triển khai:**

```redis
ZREMRANGEBYRANK prod:shop:ranking:weekly:2026w48 0 -101
```

Lệnh giữ tối đa 100 member score cao nhất. Để bảo đảm “cập nhật điểm rồi cắt” không có khoảng trống tranh chấp, dùng Lua/transaction thích hợp như đã giải thích.

Với job quá hạn, ứng dụng tính biến `nowEpochMillis` ở tầng Java và truyền vào lệnh:

```text
ZREMRANGEBYSCORE prod:shop:scheduler:jobs:by-deadline -inf <nowEpochMillis>
```

Đây là **mẫu cú pháp giải thích**, phải thay `<nowEpochMillis>` bằng số nguyên thực tế trước khi gửi đến Redis CLI. Lệnh này xóa các ID khỏi Sorted Set, không trả danh sách ID đã xóa. Nếu cần **lấy job để xử lý rồi xác nhận**, không dùng trực tiếp lệnh xóa theo khoảng để thay thế quy trình dispatch; phải có cách ghi nhận danh sách được nhận, trạng thái đang xử lý và retry. Có thể cân nhắc Redis Streams hoặc một cơ chế queue có ack khi cần bảo đảm xử lý tin cậy.

### Các câu hỏi tự đánh giá

1. Nếu muốn xóa thành viên `u42` khỏi ranking, bạn chọn `ZREM` hay `ZREMRANGEBYSCORE`?
2. Vì sao `ZREMRANGEBYRANK key 0 9` có thể xóa 10 member?
3. Muốn giữ lại 100 score cao nhất, vì sao dùng `0 -101` thay vì `-100 -1`?
4. Khi dùng `ZREMRANGEBYSCORE key -inf (30`, member có score đúng bằng 30 có bị xóa không?
5. Vì sao `ZREMRANGEBYLEX` nên được dùng với một ZSET mà các member có cùng score?
6. Vì sao xóa các member cuối cùng làm mất TTL và khiến key không còn tồn tại?
7. Vì sao thao tác xóa index timestamp không đồng nghĩa job đã chạy thành công?

## 16. Checklist trước khi sử dụng trên production

1. **Đã chọn đúng tiêu chí xóa?** Member, rank, score và lex có ý nghĩa khác nhau; chọn theo yêu cầu nghiệp vụ thực tế.
2. **Đã hiểu cận?** Rank gồm hai đầu; score mặc định gồm hai đầu nhưng `(` tạo cận mở; lex dùng `[`/`(`.
3. **Đã kiểm tra quy tắc sắp xếp?** Rank mặc định đi từ score thấp nhất; đồng điểm có thứ tự member theo byte.
4. **Đã thống nhất đơn vị score?** Nếu score là timestamp, chọn rõ seconds hay milliseconds.
5. **Có dữ liệu đồng thời?** Không coi hai lệnh đọc rồi xóa là nguyên tử; cân nhắc một lệnh/script/transaction phù hợp.
6. **Có thể xóa nhầm nhiều member?** Đo cardinality và giám sát ảnh hưởng khi dùng khoảng `-inf +inf` hoặc rank rộng.
7. **Có yêu cầu giữ người đồng điểm?** Xác định cách xử lý tie trước khi cắt top K.
8. **TTL có còn hợp lệ?** Xóa hết member làm key biến mất; tạo lại không thừa hưởng TTL cũ.
9. **Dữ liệu nguồn ở đâu?** Xóa member khỏi index không tự xóa payload ở key khác hay bản ghi database.
10. **Vận hành và quyền truy cập:** Dùng prefix rõ ràng, kiểm soát quyền xóa, đo độ trễ và tránh thao tác nặng trên hot key.

**Ghi nhớ:** `ZREM` xóa theo **member**, `ZREMRANGEBYRANK` xóa theo **vị trí**, `ZREMRANGEBYSCORE` xóa theo **giá trị score**, còn `ZREMRANGEBYLEX` xóa theo **khoảng giá trị member** khi thứ tự lex có ý nghĩa. Nắm rõ cận, hướng sắp xếp, tính nguyên tử và vòng đời của key giúp sử dụng Redis Sorted Set đúng cho ranking, dữ liệu theo deadline và các tác vụ dọn dẹp trong ứng dụng Java.
