# Phần tử duy nhất, điểm số và thứ tự sắp xếp trong Redis Sorted Set

## 1. Sorted Set giải quyết bài toán gì?

Redis là hệ thống dữ liệu khóa–giá trị có các kiểu String, Hash, Set, List, Sorted Set và Streams, được sử dụng cho cache, bộ đếm, xếp hạng, xử lý sự kiện và dữ liệu có TTL. Trong những bài toán cần vừa **không trùng phần tử**, vừa **truy vấn theo một thứ tự**, kiểu **Sorted Set** (còn gọi là `ZSET`) thường phù hợp.

Ví dụ một bảng xếp hạng trò chơi có thể có nhiều người cùng đạt 100 điểm, nhưng mỗi người chỉ nên có **một bản ghi điểm hiện tại**. Một hệ thống đặt lịch có thể có nhiều công việc cùng thời điểm chạy, nhưng mỗi mã công việc không nên xuất hiện nhiều lần trong cùng danh sách đang chờ. Nếu dùng List, ứng dụng phải quản lý trùng lặp và tìm vị trí bằng cách duyệt; nếu dùng Set thuần, Redis không duy trì thứ tự theo điểm số.

Sorted Set kết hợp hai thuộc tính:

1. **Member duy nhất:** mỗi giá trị member xuất hiện tối đa một lần trong một Sorted Set.
2. **Mỗi member gắn một score:** Redis dùng score để sắp xếp, ưu tiên score nhỏ hơn trước; khi score bằng nhau, Redis có quy tắc so sánh member để quyết định thứ tự.

Sau bài này, người học có thể giải thích cách Redis quyết định thứ tự, cập nhật score cho một member đã có, đọc theo thứ hạng hoặc khoảng điểm, phân biệt score với rank, và áp dụng Sorted Set cho bảng xếp hạng, chỉ mục thời gian hoặc ứng dụng Java.

## 2. Mô hình dữ liệu: một khóa, nhiều member có score

Hãy hình dung một Sorted Set tên `ranking:week:01`:

```text
Redis key: ranking:week:01     Kiểu dữ liệu: zset

Member       Score
---------------------
an            120
binh          300
chi           180
dung          180
```

Khi đọc theo thứ tự mặc định tăng dần:

```text
Vị trí (rank)    Member       Score
     0           an           120
     1           chi          180
     2           dung         180
     3           binh         300
```

`chi` và `dung` cùng 180 điểm. Redis vẫn trả chúng theo một thứ tự xác định nhờ so sánh member, thay vì lưu theo thứ tự thêm vào.

Phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Key** | Tên của toàn bộ Sorted Set trong Redis. | `ranking:week:01` |
| **Member** | Giá trị định danh duy nhất bên trong một key Sorted Set. | `chi` |
| **Score** | Số dấu phẩy động gắn với member, dùng để sắp xếp. | `180` |
| **Rank** | Vị trí khi các member đã được sắp thứ tự; bắt đầu từ `0`. | `chi` có rank 1 trong thứ tự tăng. |

Một Redis có thể chứa nhiều key Sorted Set. Tính duy nhất của member được xét **bên trong mỗi key**, không phải toàn bộ máy chủ. Do đó cùng member `an` có thể có score khác nhau ở `ranking:week:01` và `ranking:week:02`.

Giá trị member về bản chất là chuỗi byte, có thể là ID, tên hoặc nội dung nhị phân. Trong ứng dụng thực tế, nên dùng ID ổn định như `user:42` thay vì tên hiển thị dễ đổi.

## 3. Thực hành tạo và đọc một Sorted Set

Trên Redis thử nghiệm, dùng một key có prefix `lab:`:

```redis
ZADD lab:rank:basic 120 an 300 binh 180 chi 180 dung
TYPE lab:rank:basic
ZCARD lab:rank:basic
ZRANGE lab:rank:basic 0 -1 WITHSCORES
```

`ZADD` nhận một hay nhiều cặp `score member`. Lệnh đầu tiên trả `4` nếu cả bốn member trước đó chưa có; `TYPE` trả `zset`, `ZCARD` trả `4`. `ZRANGE 0 -1 WITHSCORES` trả toàn bộ thành viên theo score **tăng dần**, kèm các score. Một cách trình bày kết quả:

```text
an     120
chi    180
dung   180
binh   300
```

`ZRANGE` dùng chỉ số rank: `0` là phần tử đầu; `-1` là phần tử cuối. Khoảng chỉ số của `ZRANGE` có **cả hai đầu**. `WITHSCORES` chỉ bổ sung score vào phản hồi, không làm thay đổi thứ tự.

Đọc một member hoặc một số lượng nhỏ:

```redis
ZSCORE lab:rank:basic chi
ZMSCORE lab:rank:basic chi an unknown
ZRANGE lab:rank:basic 0 1 WITHSCORES
ZRANGE lab:rank:basic 0 1 REV WITHSCORES
```

- `ZSCORE key member` trả score của member, hoặc `nil` nếu member không tồn tại.
- `ZMSCORE` trả score theo thứ tự các member được hỏi; vị trí không tìm thấy trả `nil` (lệnh này có từ Redis 6.2).
- `ZRANGE ... REV` đảo thứ tự sắp xếp: phần tử có score lớn nhất đứng trước; khi score bằng nhau, thứ tự member cũng đảo ngược.

Nếu muốn lấy hai thành viên có điểm cao nhất trong ví dụ, `ZRANGE lab:rank:basic 0 1 REV WITHSCORES` sẽ trả `binh 300` rồi `dung 180`. `chi` cũng có 180 điểm nhưng đứng sau `dung` trong thứ tự đảo.

## 4. Tính duy nhất: trùng member là cập nhật, không thêm bản sao

Điểm cốt lõi là **member quyết định danh tính**; score là thuộc tính có thể thay đổi của member đó.

Giả sử:

```redis
ZADD lab:zset:unique 10 alice 20 bob
ZCARD lab:zset:unique
ZADD lab:zset:unique 40 alice
ZCARD lab:zset:unique
ZRANGE lab:zset:unique 0 -1 WITHSCORES
```

Khi key ban đầu rỗng:

```text
ZADD lần 1 -> 2   (thêm alice và bob)
ZCARD      -> 2
ZADD lần 2 -> 0   (alice đã tồn tại, chỉ cập nhật score)
ZCARD      -> 2   (không tạo bản sao alice)
ZRANGE     -> bob 20, alice 40
```

Việc cập nhật điểm của `alice` từ 10 lên 40 tự làm thay đổi thứ tự sắp xếp mà không cần gọi một lệnh “sort” riêng. `ZADD` mặc định báo **số member mới được thêm**, không phải số bản ghi có score đã thay đổi.

Một vài tình huống cần phân biệt:

- **Cùng member, score khác:** cập nhật score của member hiện có; số member không tăng.
- **Cùng score, member khác:** hai member khác nhau cùng tồn tại; Redis dùng so sánh member để phá hòa.
- **Cùng tên member ở hai key:** hoàn toàn độc lập; cập nhật ở key này không làm thay đổi key khác.
- **Xóa và thêm lại member:** `ZREM` loại bỏ member; `ZADD` sau đó thêm member mới với score được chỉ định. Thứ tự sau cùng vẫn phụ thuộc score và member, không phụ thuộc thời điểm thêm.

Thử:

```redis
ZREM lab:zset:unique alice
ZCARD lab:zset:unique
ZSCORE lab:zset:unique alice
ZADD lab:zset:unique 10 alice
```

`ZREM` trả số member thực sự bị loại bỏ; `ZSCORE` trả `nil` sau khi member bị xóa. Với Sorted Set, `ZADD` lên member đã có không phải thao tác “append”.

## 5. Quy tắc thứ tự: score tăng trước, member phá hòa

Redis giữ Sorted Set theo hai tiêu chí:

1. **So sánh score theo giá trị số**, tăng dần trong thứ tự thông thường.
2. Nếu score bằng nhau, so sánh **member theo thứ tự từ điển ở mức byte (binary lexicographical order)**.

Ví dụ:

```redis
ZADD lab:zset:tie 100 amy 100 zoe 100 bob
ZRANGE lab:zset:tie 0 -1 WITHSCORES
ZRANGE lab:zset:tie 0 -1 REV WITHSCORES
```

Thứ tự tăng là `amy`, `bob`, `zoe`; thứ tự đảo là `zoe`, `bob`, `amy`. Dù `ZADD` ghi `zoe` trước `bob`, thứ tự trả về không phản ánh lịch sử ghi.

### So sánh ở mức byte có ý nghĩa gì?

Redis không tự dùng quy tắc ngôn ngữ tự nhiên để sắp xếp member. Chẳng hạn member `Alice` và `alice` là **hai chuỗi byte khác nhau**, nên có thể cùng tồn tại; chữ hoa và chữ thường có vị trí khác nhau trong thứ tự binary lexicographical. Với Unicode tiếng Việt, byte UTF-8 cũng có thể cho thứ tự khác cách sắp xếp từ điển theo tiếng Việt.

Vì vậy:

- Khi cần tránh trùng user, ưu tiên **ID duy nhất đã chuẩn hóa**; không lấy tên hiển thị làm member.
- Khi cần xếp hạng theo một tiêu chí thứ cấp khác (ví dụ thời điểm đạt điểm trước), **không** dựa vào thứ tự ghi. Phải thiết kế tiêu chí phụ một cách tường minh.
- Nếu nhiều member có cùng score, `ZRANK` vẫn có thể khác nhau giữa chúng vì Redis có tie-breaker xác định.

### Rank không phải score

Hai member có thể cùng score nhưng rank khác nhau. Ngược lại, khi một member đổi score, rank của nó và của các member khác có thể đổi mà không làm thay đổi số lượng phần tử.

```redis
ZRANK lab:zset:tie amy
ZRANK lab:zset:tie bob
ZREVRANK lab:zset:tie bob
ZSCORE lab:zset:tie bob
```

`ZRANK` trả vị trí **0-based** theo thứ tự tăng; `ZREVRANK` theo thứ tự giảm. Đây là thứ hạng kỹ thuật theo vị trí. Trong leaderboard, nếu yêu cầu **đồng hạng** cho người cùng điểm, cần áp dụng quy tắc đồng hạng của nghiệp vụ; không thể lấy `ZREVRANK + 1` rồi mặc định mọi người cùng điểm có cùng hạng.

## 6. Score là số dấu phẩy động, không phải chuỗi

Score của Sorted Set được Redis lưu bằng **số dấu phẩy động độ chính xác kép (IEEE 754 double, 64-bit)**. Điều này giúp xếp hạng theo số, cả số âm và số thập phân, nhưng có giới hạn về độ chính xác.

```redis
ZADD lab:zset:scores -2 debt 0 neutral 2.5 bonus 10 ten
ZRANGE lab:zset:scores 0 -1 WITHSCORES
```

Thứ tự theo score tăng là `debt (-2)`, `neutral (0)`, `bonus (2.5)`, `ten (10)`. Nếu coi score là chuỗi và sắp xếp từ điển, `"10"` có thể đứng trước `"2.5"`; Redis **không** làm như vậy đối với score.

### Số nguyên chính xác và số thập phân

Với dạng double, các số nguyên trong khoảng **-2^53 đến +2^53** có thể biểu diễn chính xác. Nhưng không phải mọi số nguyên lớn hơn phạm vi đó đều có biểu diễn riêng, và các phân số thập phân như `0.1` thường không được biểu diễn chính xác tuyệt đối bằng nhị phân.

Hệ quả trong thiết kế:

- Score lưu **timestamp milliseconds** hiện nay thường nằm trong khoảng số nguyên chính xác; nhưng không nên ghép một số ID quá lớn vào phần lẻ hoặc nhân liên tục score để tự tạo tiêu chí phụ nếu chưa kiểm tra độ chính xác.
- Nếu xếp hạng điểm thưởng hoặc tiền có yêu cầu chính xác, cân nhắc biểu diễn bằng **đơn vị nguyên** (ví dụ số xu, số điểm nhỏ nhất) trong phạm vi double nguyên chính xác, thay vì trông chờ so sánh tuyệt đối trên số thập phân.
- Hai giá trị thập phân tưởng như bằng nhau có thể bị biểu diễn khác tùy phép tính trước đó. Khi làm việc với Java, cần xác định cách làm tròn và chuẩn hóa score ở tầng nghiệp vụ.

`ZADD` không chấp nhận score `NaN` (not-a-number). Các ký hiệu `-inf` và `+inf` thường được dùng làm **biên của truy vấn khoảng score**; không nhầm chúng với các member.

### Tăng giảm score nguyên tử bằng `ZINCRBY`

```redis
ZADD lab:zset:counter 5 player:42
ZINCRBY lab:zset:counter 3 player:42
ZSCORE lab:zset:counter player:42
ZINCRBY lab:zset:counter -2 player:42
```

Sau lần tăng, score là 8; sau lần giảm, score là 6. Một lệnh `ZINCRBY` điều chỉnh score trên server như một thao tác đơn lẻ, tránh race condition kiểu client `ZSCORE` rồi tính toán và gọi `ZADD` ghi đè. Lệnh không làm tăng số lượng member khi chỉ sửa score của member đã tồn tại.

Nếu member chưa tồn tại, `ZINCRBY` có thể tạo member với score bằng mức tăng. Khi yêu cầu “chỉ cộng điểm nếu người chơi đã đăng ký”, cần kiểm tra điều kiện cập nhật thích hợp thay vì dùng `ZINCRBY` vô điều kiện.

## 7. Các tùy chọn `ZADD` quyết định khi nào ghi

Cú pháp cơ bản:

```redis
ZADD key [NX | XX] [GT | LT] [CH] [INCR] score member [score member ...]
```

Không phải mọi kết hợp tùy chọn đều hợp lệ; ví dụ `NX` không kết hợp `GT` hoặc `LT`, và `INCR` chỉ nhận **một** cặp score/member.

| Tùy chọn | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| Không có tùy chọn | Thêm nếu chưa có; nếu có thì cập nhật score. | Tải lại bảng điểm authoritative. |
| `NX` | Chỉ thêm member chưa tồn tại; không sửa member đã có. | Ghi danh tính mới, không ghi đè người cũ. |
| `XX` | Chỉ cập nhật member đã tồn tại; không thêm member mới. | Chỉ sửa dữ liệu đã được đăng ký. |
| `GT` | Chỉ cập nhật score của member đã có nếu score mới **lớn hơn** score hiện tại; member chưa có vẫn có thể được thêm. | Giữ điểm cao nhất của người chơi. |
| `LT` | Chỉ cập nhật nếu score mới **nhỏ hơn** score hiện tại; member chưa có vẫn có thể được thêm. | Giữ thời gian hoàn thành thấp nhất. |
| `CH` | Đổi kết quả từ “số member thêm mới” thành “số member thêm mới **hoặc có score thay đổi**”. | Quan sát có bao nhiêu member thực sự thay đổi. |
| `INCR` | Tăng score hiện tại bằng score được truyền; chỉ một member mỗi lệnh. | Cộng điểm, tương tự `ZINCRBY`. |

Minh họa cập nhật có điều kiện:

```redis
ZADD lab:zset:best 100 player:42
ZADD lab:zset:best GT 90 player:42
ZSCORE lab:zset:best player:42
ZADD lab:zset:best GT 130 player:42
ZSCORE lab:zset:best player:42
ZADD lab:zset:best NX 999 player:42
ZADD lab:zset:best XX 80 player:99
```

Điểm của `player:42` cuối cùng là 130: `GT 90` không hạ điểm; `GT 130` nâng điểm; `NX 999` không sửa người đã có. `player:99` không được tạo bởi `XX`. Nếu muốn bảo đảm một thao tác **chỉ** cập nhật member đã có và chỉ nâng điểm, có thể dùng `XX GT` cùng nhau.

`CH` hữu ích khi muốn biết lệnh đã thay đổi score của một member hiện hữu hay chưa. Dù có `CH`, không nên diễn giải số trả về như số phần tử được gửi trong câu lệnh; một số cặp có thể bị bỏ qua bởi điều kiện hoặc có score không thay đổi.

## 8. Đọc theo thứ hạng và theo khoảng score

### Theo thứ tự rank

```redis
ZRANGE lab:rank:basic 0 2 WITHSCORES
ZRANGE lab:rank:basic 0 2 REV WITHSCORES
ZRANK lab:rank:basic chi
ZREVRANK lab:rank:basic chi
```

Trong các bản Redis hỗ trợ cú pháp mở rộng, `ZRANGE ... REV` đọc theo chiều giảm. Với server cũ, `ZREVRANGE` từng được dùng để đọc theo chiều giảm, nhưng nên kiểm tra phiên bản và API của client thực tế. `ZRANGE` với khả năng `BYSCORE`, `BYLEX`, `REV`, `LIMIT` được mở rộng từ Redis 6.2.

### Theo khoảng điểm

Muốn tìm các member có score từ 100 đến 200:

```redis
ZRANGE lab:rank:basic 100 200 BYSCORE WITHSCORES
```

Với dữ liệu ví dụ, kết quả tăng dần là `an 120`, `chi 180`, `dung 180`. Khoảng score mặc định **bao gồm biên**. Đặt dấu `(` trước một biên để loại biên đó:

```redis
ZRANGE lab:rank:basic (120 200 BYSCORE WITHSCORES
ZRANGE lab:rank:basic -inf +inf BYSCORE LIMIT 0 2 WITHSCORES
```

Lệnh đầu chỉ lấy score lớn hơn 120 tới 200; lệnh thứ hai lấy tối đa hai phần tử đầu trong phạm vi tất cả score. `LIMIT offset count` chỉ áp dụng cùng truy vấn `BYSCORE`/`BYLEX`; offset lớn vẫn có thể gây chi phí tuyến tính trước khi trả dữ liệu. Đối với thứ tự giảm, kết hợp `REV` và đảo thứ tự hai biên (biên cao trước):

```redis
ZRANGE lab:rank:basic +inf -inf BYSCORE REV LIMIT 0 3 WITHSCORES
```

Lệnh này phù hợp để lấy ba thành viên có điểm cao nhất trong một phạm vi score rộng. Các khoảng điểm cũng có thể dùng với `ZCOUNT key min max` để đếm mà không tải toàn bộ member về Java.

### Theo thứ tự từ điển

Redis còn hỗ trợ truy vấn phạm vi member theo chữ (lexicographical range), ví dụ:

```redis
ZADD lab:zset:lex 0 amy 0 bob 0 zoe
ZRANGE lab:zset:lex [a [z BYLEX
```

Với tất cả score bằng nhau, truy vấn `BYLEX` sử dụng thứ tự từ điển của member. Cú pháp `[a` là biên **bao gồm**; `(a` là biên **loại trừ**. Truy vấn lex trên một Sorted Set có nhiều score khác nhau **không phải** phép tìm kiếm prefix/từ điển độc lập khỏi score theo cách người dùng thường kỳ vọng. Nếu cần tra cứu theo chữ thuần túy, thiết kế Sorted Set với score đồng nhất và kiểm thử quy tắc so sánh byte.

## 9. Bảng độ phức tạp và mã hóa nội bộ

Sorted Set cho phép sắp xếp mà không phải sort toàn bộ mỗi khi cập nhật, nhờ cấu trúc dữ liệu hỗ trợ tìm kiếm theo score/member.

| Lệnh | Độ phức tạp điển hình | Nhận xét |
| --- | --- | --- |
| `ZADD` một member | `O(log N)` | Cập nhật thứ tự khi thêm hoặc thay score. |
| `ZSCORE` | `O(1)` | Tra cứu score theo member. |
| `ZCARD` | `O(1)` | Số member được theo dõi sẵn. |
| `ZRANK`, `ZREVRANK` | `O(log N)` | Định vị rank theo member. |
| `ZRANGE` theo rank | `O(log N + M)` | M là số member trả về. |
| `ZCOUNT` | `O(log N)` | Đếm member trong khoảng score. |
| `ZREM` một member | `O(log N)` | Xóa member và duy trì thứ tự. |
| `ZREMRANGEBYSCORE` | `O(log N + M)` | M là số member bị loại bỏ. |
| `ZINCRBY` | `O(log N)` | Đổi score và thứ tự. |

`N` là số member trong Sorted Set. Các lệnh xử lý nhiều member hoặc trả phản hồi lớn còn chịu chi phí cấp phát, kích thước chuỗi byte, mạng và giải mã của client.

### Vì sao Sorted Set có thể vừa tìm member, vừa giữ thứ tự?

Trong các bản Redis hiện đại, Sorted Set nhỏ đủ điều kiện thường được lưu bằng định dạng nén gọn như `listpack`. Khi lớn hơn ngưỡng, cách mã hóa thường là `skiplist`, phối hợp **bảng băm** để tra cứu trực tiếp member và **skip list** để duy trì thứ tự theo score. Điều này giải thích tại sao `ZSCORE` thường rất nhanh và tại sao truy cập theo thứ hạng không đòi sắp xếp lại cả cấu trúc mỗi lần.

```text
Sorted Set lớn (mô hình logic)

      Hash table                     Skip list (theo score, member)
    member -> score                  120/an -> 180/chi -> 180/dung -> 300/binh
    an     -> 120                          |
    chi    -> 180                    đi tới rank/khoảng score
    dung   -> 180
    binh   -> 300
```

Để quan sát:

```redis
OBJECT ENCODING lab:rank:basic
MEMORY USAGE lab:rank:basic
CONFIG GET zset-max-listpack-entries
CONFIG GET zset-max-listpack-value
```

Các giới hạn cấu hình thường gặp trên Redis 7.x là `zset-max-listpack-entries` và `zset-max-listpack-value`; những bản cũ dùng ngưỡng `zset-max-ziplist-*` cùng cơ chế mã hóa trước đó. Giới hạn này liên quan **số member** và **kích thước byte của member** cho phép dùng mã hóa gọn. Giá trị mặc định, mã hóa trả về và quyền gọi `CONFIG` phụ thuộc phiên bản cũng như dịch vụ Redis được quản lý.

Không kết luận rằng mọi Sorted Set 4 member chắc chắn là `listpack` hoặc rằng xóa member sẽ tự đưa cấu trúc trở về mã hóa gọn. Khi cần tối ưu bộ nhớ, hãy đo `MEMORY USAGE`, số member, kích thước byte và workload thực tế.

## 10. Tình huống thực tế: bảng xếp hạng

Một bảng xếp hạng trò chơi theo tuần:

```redis
ZADD leaderboard:2026:w48 50 user:42 100 user:77 75 user:91
ZRANGE leaderboard:2026:w48 0 2 REV WITHSCORES
ZREVRANK leaderboard:2026:w48 user:91
ZSCORE leaderboard:2026:w48 user:91
```

Nếu mỗi người chỉ được tính **điểm cao nhất** trong tuần, dùng:

```redis
ZADD leaderboard:2026:w48 GT 90 user:42
ZADD leaderboard:2026:w48 GT 60 user:77
```

Điểm `user:42` tăng từ 50 lên 90, `user:77` vẫn 100 vì 60 thấp hơn. Nếu cách tính là **tổng điểm tích lũy**, dùng `ZINCRBY` thay cho `GT`.

**Chính sách đồng hạng:** `ZREVRANK` luôn trả một vị trí duy nhất, ngay cả khi hai người cùng score. Nếu bảng điểm cần hiển thị “đồng hạng 2”, ứng dụng phải định nghĩa hạng theo số người có score cao hơn. Chẳng hạn, với người có 100 điểm, hạng cạnh tranh (bắt đầu từ 1) bằng kết quả `ZCOUNT leaderboard:2026:w48 (100 +inf` cộng 1: biểu thức này đếm số member có score **lớn hơn 100**. Không nhầm vị trí theo member tie-breaker với điểm bằng nhau.

**Quản lý danh tính:** nếu người chơi đổi tên hiển thị, member `user:42` vẫn giữ nguyên; thông tin tên nên lưu trong Hash hoặc nguồn dữ liệu khác. Điều này tránh hai member `An` và `Nguyễn An` đại diện cùng một người sau khi đổi tên.

## 11. Tình huống thực tế: chỉ mục theo thời gian

Score có thể là Unix timestamp, ví dụ thời điểm tạo một tác vụ hoặc deadline của một công việc.

```redis
ZADD queue:due 1893456000 job:100 1893456060 job:101
ZRANGE queue:due -inf 1893456000 BYSCORE
```

Lệnh `ZRANGE ... BYSCORE` có thể tìm những công việc đến hạn tại thời điểm chỉ định. **Nó chỉ đọc member**, không tự xóa hoặc đánh dấu công việc đã được lấy. Hai worker cùng đọc có thể thấy cùng job. Nếu cần claim nguyên tử, cần bổ sung cơ chế như Lua script, giao dịch, hệ thống trạng thái hoặc lựa chọn queue/Streams phù hợp; không coi truy vấn Sorted Set là một queue có acknowledgement tự động.

Với dữ liệu theo thời gian:

- Chọn rõ đơn vị **giây** hay **mili giây**, dùng thống nhất giữa Java và Redis.
- Không dùng timestamp làm member nếu có thể trùng và cần định danh công việc; dùng ID làm member, timestamp làm score.
- Nếu hai công việc có cùng timestamp, thứ tự trả về theo byte của ID, **không** nhất thiết là thứ tự được tạo.
- `ZREMRANGEBYSCORE` có thể dùng để dọn những member quá cũ theo score, nhưng chính ứng dụng/worker phải chủ động chạy; Redis **không** tự hết hạn từng member chỉ vì score là thời gian đã qua.

## 12. TTL, giới hạn bộ nhớ và Redis Cluster

### TTL của key không phải TTL của từng member

```redis
ZADD lab:zset:ttl 10 a 20 b
EXPIRE lab:zset:ttl 60
TTL lab:zset:ttl
```

`EXPIRE` đặt thời hạn cho **toàn bộ key Sorted Set**. Khi key hết hạn, tất cả member biến mất cùng lúc. Một score bằng mốc thời gian trong quá khứ **không** làm Redis tự xóa member. Nếu ứng dụng quản lý hàng triệu member với score là thời gian, cần tự làm sạch theo chính sách thích hợp hoặc chia các key theo kỳ để đặt TTL cho cả nhóm.

### Một Sorted Set có thể là big key hoặc hot key

Một Sorted Set với rất nhiều member hoặc member rất dài có thể chiếm đáng kể bộ nhớ. Các lệnh `ZRANGE key 0 -1 WITHSCORES` trên key lớn còn tạo phản hồi lớn, gây áp lực băng thông và heap Java. Giới hạn số bản ghi trả về, quan sát `ZCARD`, `MEMORY USAGE`, `INFO memory` và thời gian xử lý thực.

### Cluster phân phối theo key, không theo member

Trong Redis Cluster, một key Sorted Set thuộc **một hash slot** trên một primary. Redis không tự chia các member của cùng leaderboard qua nhiều primary. Nếu mọi request đọc/ghi một bảng xếp hạng rất nóng, hãy cân nhắc phân vùng theo mùa giải, khu vực hoặc nhóm nghiệp vụ, kèm yêu cầu tổng hợp dữ liệu.

Các thao tác liên quan **nhiều key** (ví dụ phép hợp nhất/giao Sorted Set) có thể chịu giới hạn các key phải cùng hash slot trong Cluster. Có thể dùng hash tag có chủ đích cho những key thực sự cần dùng chung trong một lệnh:

```text
rank:{season-48}:region-a
rank:{season-48}:region-b
```

Hai key có cùng hash tag `{season-48}` sẽ cùng slot. Không đặt mọi key vào cùng tag nếu không cần, vì có thể dồn toàn bộ tải về một slot.

## 13. Sử dụng Sorted Set trong Java với Lettuce

Lettuce cung cấp API thao tác Sorted Set, phù hợp với ứng dụng Java truy cập Redis. Ví dụ dưới đây dành cho Redis thử nghiệm và phiên bản Lettuce có các phương thức tương ứng:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;

public class SortedSetRankingExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();
            String key = "lab:ranking:java";

            redis.zadd(key, 120.0, "user:42");
            redis.zadd(key, 180.0, "user:77");
            redis.zadd(key, 180.0, "user:91");

            Double score = redis.zscore(key, "user:42");
            Long rank = redis.zrank(key, "user:77");
            List<ScoredValue<String>> top = redis.zrevrangeWithScores(key, 0, 2);

            System.out.println("score=" + score + ", rank=" + rank);
            for (ScoredValue<String> item : top) {
                System.out.println(item.getValue() + " : " + item.getScore());
            }
        } finally {
            client.shutdown();
        }
    }
}
```

`zscore` và `zrank` có thể trả `null` khi member không tồn tại; mã production phải xử lý rõ trường hợp đó. Ở ví dụ, `user:77` và `user:91` cùng 180 điểm; `zrevrangeWithScores` trả `user:91` trước `user:77` vì thứ tự member bị đảo trong bảng xếp hạng giảm dần.

Trong môi trường thực cần cấu hình xác thực/TLS, timeout, connection pool, giới hạn kích thước kết quả và Redis Cluster client nếu dùng cluster. Chỉ lấy `top-N` khi giao diện cần top-N, thay vì tải toàn bộ Sorted Set về Java để sắp xếp lần nữa.

## 14. Tính đồng thời, phân trang và các giới hạn cần nhớ

### Cập nhật score từ nhiều request

Nếu hai request cùng thực hiện `ZSCORE`, tính score mới rồi `ZADD`, request ghi sau có thể ghi đè kết quả của request trước. Khi cộng điểm, `ZINCRBY` thường phù hợp hơn. Khi chỉ lưu điểm cao nhất, `ZADD GT` diễn đạt trực tiếp điều kiện cần giữ.

**Nguyên tử của một lệnh Redis** không có nghĩa các bước sau đó như cập nhật SQL, gửi thông báo hoặc ghi log nằm trong cùng giao dịch. Với thao tác nhiều nguồn dữ liệu, cần cơ chế idempotency và xác nhận trạng thái riêng.

### Trang đầu và trang sâu

```redis
ZRANGE lab:rank:basic 0 9 REV WITHSCORES
ZRANGE lab:rank:basic 10000 10009 REV WITHSCORES
```

Redis hỗ trợ truy cập theo rank hiệu quả hơn List cho nhiều loại truy vấn, nhưng offset rất sâu và nội dung phản hồi lớn vẫn tiêu tốn tài nguyên. Đặc biệt khi điểm thay đổi giữa các request phân trang, một thành viên có thể nhảy vị trí, khiến người dùng thấy phần tử lặp hoặc bỏ sót. Với danh sách thay đổi liên tục, cân nhắc snapshot, phiên bản bảng xếp hạng hoặc phương án phân trang theo score và member với quy tắc tiếp nối rõ ràng.

### Khi nào Sorted Set không đủ?

| Nhu cầu | Giới hạn hoặc lựa chọn khác |
| --- | --- |
| Lưu nhiều trường nội dung của một user | Sorted Set chỉ có member và score; lưu payload chi tiết trong Hash/JSON hoặc nguồn riêng. |
| Đảm bảo xử lý job có xác nhận/retry | Sorted Set không có consumer group/ack; Redis Streams thường phù hợp hơn. |
| Một member có nhiều score độc lập theo các chiều khác nhau | Mỗi member trong một Sorted Set chỉ có **một score**; dùng nhiều index hoặc mô hình dữ liệu khác. |
| Xếp hạng có nhiều tiêu chí phụ, đồng hạng theo quy tắc phức tạp | Cần thiết kế chuẩn hóa score/tie-breaker hoặc logic kết hợp có kiểm thử. |
| TTL riêng cho mỗi member | TTL thông thường của Redis gắn với key, không gắn với member. |

## 15. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `ZADD` trả `0` dù score của member thay đổi. | Giá trị trả mặc định chỉ đếm member **thêm mới**. | Dùng `CH` nếu cần đếm member có score thay đổi; kiểm tra `ZSCORE`. |
| Hai người cùng score nhưng rank khác. | Redis phá hòa bằng thứ tự member; rank là vị trí riêng biệt. | Thiết kế quy tắc đồng hạng ở tầng nghiệp vụ. |
| Thành viên không đứng theo thứ tự thêm vào. | Sorted Set sắp theo score rồi member, không theo insertion time. | Đặt score từ timestamp nếu mục đích là thứ tự thời gian. |
| Tên có dấu/chữ hoa sắp khác dự kiến. | So sánh member theo byte, không theo collation tiếng Việt. | Dùng ID chuẩn hóa hoặc chỉ mục từ điển riêng theo nhu cầu. |
| Score 0.1 cộng nhiều lần có sai số. | Double không biểu diễn chính xác mọi số thập phân. | Dùng đơn vị nguyên khi cần, chuẩn hóa và kiểm tra độ chính xác. |
| `ZADD GT` không sửa một thành viên. | Score mới không lớn hơn score hiện tại. | Kiểm tra chính sách GT/LT, đọc `ZSCORE`. |
| `ZADD XX` không tạo thành viên mới. | `XX` chỉ cập nhật member đã tồn tại. | Dùng `NX` hoặc `ZADD` thông thường khi cần thêm mới. |
| Score là thời gian đã qua nhưng member vẫn còn. | Score không phải TTL; Redis không tự xóa member quá thời gian. | Dọn theo `ZREMRANGEBYSCORE`, hoặc TTL cả key theo nghiệp vụ. |
| Gọi `ZRANGE 0 -1` gây chậm/đầy heap. | Lấy toàn bộ Sorted Set lớn về client. | Giới hạn số lượng kết quả, phân trang và theo dõi độ trễ. |
| Cluster không phân tán leaderboard nóng. | Toàn bộ member của một Sorted Set nằm trên một hash slot. | Xem xét partition theo ngữ cảnh, có kế hoạch tổng hợp. |

## 16. Bài thực hành

### Bài A — Phân biệt trùng member và đồng điểm

```redis
ZADD lab:exercise:rank 10 bob 20 alice 20 clara
ZCARD lab:exercise:rank
ZRANGE lab:exercise:rank 0 -1 WITHSCORES
ZADD lab:exercise:rank 30 bob
ZCARD lab:exercise:rank
ZRANGE lab:exercise:rank 0 -1 WITHSCORES
```

Giải thích vì sao `ZCARD` không đổi sau lần ghi thứ hai và vì sao thứ tự member thay đổi. Nếu `alice` và `clara` cùng điểm 20, ai đứng trước khi đọc tăng dần và ai đứng trước khi đọc giảm dần?

### Bài B — Đọc theo score và rank

```redis
ZADD lab:exercise:time 100 task:a 110 task:b 110 task:c 130 task:d
ZRANGE lab:exercise:time 0 -1 WITHSCORES
ZRANGE lab:exercise:time 110 130 BYSCORE WITHSCORES
ZRANGE lab:exercise:time (110 130 BYSCORE WITHSCORES
ZCOUNT lab:exercise:time 110 130
ZREVRANK lab:exercise:time task:c
```

Hãy dự đoán từng kết quả, phân biệt ranh giới bao gồm/loại trừ và giải thích vì sao `ZREVRANK` không bằng score.

### Bài C — So sánh cập nhật có điều kiện

```redis
ZADD lab:exercise:best 50 player:1
ZADD lab:exercise:best GT 40 player:1
ZADD lab:exercise:best GT 80 player:1
ZADD lab:exercise:best NX 100 player:1
ZSCORE lab:exercise:best player:1
ZADD lab:exercise:best XX 20 player:2
ZSCORE lab:exercise:best player:2
```

Nêu score cuối cùng của hai member và giải thích khi nào dùng `GT`, `NX` hoặc `XX`.

### Bài D — Thiết kế hệ thống

Một dịch vụ Java lưu leaderboard có 2 triệu người chơi. Mỗi request cần lấy top 20, lấy điểm và rank của một user; đôi khi cần thống kê số người có điểm trên 500. Hãy đề xuất lệnh Redis phù hợp cho từng truy vấn, cách lưu payload người chơi, chính sách làm mới theo mùa giải, cách tránh full scan và cách xử lý khi bảng xếp hạng trở thành hot key trong Cluster.

### Câu hỏi tự đánh giá

1. Trong một Sorted Set, hai member khác nhau có thể cùng score không? Một member có thể có hai score cùng lúc không?
2. Vì sao gọi `ZADD` với một member đã tồn tại có thể trả `0` mà thứ tự vẫn thay đổi?
3. Quy tắc phá hòa của Redis khi hai score bằng nhau là gì? Thứ tự đó có phù hợp với collation tiếng Việt không?
4. `ZRANK`, `ZREVRANK` và `ZSCORE` trả về ba loại thông tin gì?
5. Khi cần bảng điểm chỉ tăng, vì sao `ZADD GT` thích hợp hơn ghép `ZSCORE` và `ZADD` ở client?
6. Vì sao nên cân nhắc số nguyên trong phạm vi 2^53 khi score biểu thị tiền hoặc số lớn?
7. Có thể dùng một timestamp làm score để Redis tự xóa từng member đã quá hạn không?
8. Vì sao một Sorted Set rất lớn vẫn có thể gây bottleneck trong Redis Cluster?
9. `ZRANGE ... BYSCORE` khác đọc theo rank ở điểm nào?
10. Khi sản phẩm cần đồng hạng cho người cùng điểm, vì sao `ZREVRANK + 1` chưa đủ?

## 17. Ghi nhớ

**Sorted Set giữ mỗi member duy nhất và gắn với một score kiểu double.** Redis sắp xếp theo score tăng dần, sau đó theo member ở mức byte khi hòa điểm; `REV` đảo thứ tự đó. Thêm lại member đã có bằng `ZADD` cập nhật score và vị trí, không tạo bản sao. Rank là vị trí bắt đầu từ 0, khác score và khác khái niệm đồng hạng của nghiệp vụ.

Để triển khai bảng xếp hạng hoặc chỉ mục thời gian trong Java, dùng `ZADD`, `ZINCRBY`, `ZRANGE`, `ZCOUNT`, `ZSCORE` và `ZRANK` đúng ý nghĩa; quản lý số lượng dữ liệu, độ chính xác double, chính sách TTL và sự thay đổi thứ hạng khi phân trang. Với Redis Cluster, nhớ rằng toàn bộ member của một Sorted Set vẫn thuộc một key và một hash slot, nên việc phân vùng/giám sát tải phải được cân nhắc từ lúc thiết kế.
