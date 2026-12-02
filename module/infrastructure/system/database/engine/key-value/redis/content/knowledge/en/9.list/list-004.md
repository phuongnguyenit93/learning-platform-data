# LINSERT, LREM và LTRIM

## 1. Vì sao cần chèn, xóa theo giá trị và cắt một Redis List?

Redis hỗ trợ **List** như một dãy phần tử có thứ tự. Một phần tử có thể xuất hiện nhiều lần; đây là điểm khác với Set, nơi các phần tử là duy nhất. Redis List phù hợp cho lịch sử hoạt động gần đây, danh sách công việc đơn giản, các bước của một quy trình, hoặc dữ liệu được thêm và lấy từ hai đầu.

Trong chương *List* của module Redis, ba thao tác sau giải quyết ba nhu cầu khác nhau:

| Lệnh | Mục tiêu | Cách xác định vị trí |
|---|---|---|
| `LINSERT` | Chèn một phần tử vào giữa List | Trước hoặc sau **giá trị mốc** (*pivot*) |
| `LREM` | Loại bỏ một số phần tử khớp giá trị | Theo **giá trị** và hướng quét |
| `LTRIM` | Giữ lại một đoạn của List; loại bỏ các phần tử ngoài đoạn | Theo **chỉ số đầu và cuối** |

Ví dụ một dịch vụ bán hàng giữ các trạng thái hiển thị:

~~~text
order:42:steps = [created, paid, packed, shipped]
~~~

- Muốn thêm `verified` sau `paid`, có thể dùng `LINSERT`.
- Muốn bỏ các phần tử `packed` khỏi danh sách, dùng `LREM`.
- Muốn danh sách chỉ giữ 100 hoạt động mới nhất, dùng `LTRIM` kết hợp với lệnh thêm phần tử.

Cần hiểu rõ **thứ tự từ đầu (*head*) đến cuối (*tail*)**, trường hợp giá trị trùng lặp, tác động lên TTL và các lệnh có thể chạy đồng thời. Redis xử lý từng lệnh như một thao tác nguyên tử trên một server, nhưng một chuỗi nhiều lệnh của Java client không mặc nhiên nguyên tử.

### Mục tiêu bài học

Sau bài này, người học có thể:

1. Dùng `LINSERT BEFORE/AFTER` và giải thích đúng mã kết quả `0` và `-1`.
2. Dùng `LREM` với `count > 0`, `count < 0` và `count = 0`; biết phần tử trùng nào sẽ bị xóa.
3. Dùng `LTRIM` với chỉ số dương/âm và hiểu rằng `stop` là chỉ số **bao gồm**.
4. Thiết kế List có giới hạn chiều dài, tránh List phát triển không kiểm soát.
5. Chọn giải pháp phù hợp khi cần queue an toàn, xử lý đa client hoặc Redis Cluster.

## 2. Mô hình List và các lệnh nền tảng

Một List được hình dung như sau:

~~~text
Head                                                Tail
  |                                                   |
  v                                                   v
 +---------+---------+---------+---------+---------+
 |    A    |    B    |    C    |    D    |    E    |
 +---------+---------+---------+---------+---------+
     0         1         2         3         4       (index dương)
    -5        -4        -3        -2        -1       (index âm)
~~~

Các lệnh cơ sở:

~~~redis
RPUSH lab:list:base A B C
LRANGE lab:list:base 0 -1
# 1) "A"
# 2) "B"
# 3) "C"

LPUSH lab:list:base Z
LRANGE lab:list:base 0 -1
# 1) "Z"
# 2) "A"
# 3) "B"
# 4) "C"

LLEN lab:list:base
# (integer) 4
~~~

- `LPUSH` thêm vào **đầu** List; nếu thêm nhiều giá trị trong một lệnh, thứ tự cuối cùng cần được kiểm tra vì từng phần tử được đẩy vào đầu.
- `RPUSH` thêm vào **cuối** List.
- `LRANGE key start stop` trả các phần tử trong một đoạn theo thứ tự từ head đến tail, trong đó `stop` được tính **bao gồm**.
- `LLEN` trả số phần tử hiện có.
- List có thể chứa các giá trị trùng lặp; `LREM` và `LINSERT` xử lý trường hợp này theo quy tắc cụ thể.

Redis List lưu các giá trị dạng chuỗi byte (*binary-safe*). Nếu cùng một List chứa JSON serialized, lệnh so sánh giá trị không tự hiểu field JSON; nó so sánh nội dung phần tử theo giá trị Redis nhận được.

## 3. LINSERT: chèn trước hoặc sau một giá trị mốc

### Cú pháp

~~~text
LINSERT key BEFORE pivot element
LINSERT key AFTER pivot element
~~~

`pivot` là **giá trị** của một phần tử đã tồn tại trong List, không phải chỉ số. Redis đi qua List để tìm vị trí khớp với pivot rồi chèn `element` ngay trước hoặc ngay sau vị trí đó.

Ví dụ:

~~~redis
RPUSH lab:insert:steps created paid packed shipped
LINSERT lab:insert:steps AFTER paid verified
# (integer) 5

LRANGE lab:insert:steps 0 -1
# 1) "created"
# 2) "paid"
# 3) "verified"
# 4) "packed"
# 5) "shipped"
~~~

Chèn một phần tử trước giá trị mốc:

~~~redis
LINSERT lab:insert:steps BEFORE shipped labeled
# (integer) 6

LRANGE lab:insert:steps 0 -1
# 1) "created"
# 2) "paid"
# 3) "verified"
# 4) "packed"
# 5) "labeled"
# 6) "shipped"
~~~

Không cần thao tác ở Java theo kiểu lấy toàn bộ List bằng `LRANGE`, sửa danh sách rồi ghi lại. Redis tự xử lý việc chèn trong một lệnh; tuy nhiên, tìm vị trí pivot ở giữa List vẫn có chi phí.

### Giá trị trả về của LINSERT

| Tình huống | Kết quả | Ý nghĩa |
|---|---:|---|
| Chèn thành công | Chiều dài mới của List | Ví dụ List 4 phần tử thành 5 thì trả `5` |
| Khóa **không tồn tại** | `0` | Redis xem như List rỗng và không tạo khóa |
| Khóa tồn tại dạng List nhưng **không tìm thấy pivot** | `-1` | List giữ nguyên |
| Khóa tồn tại nhưng **không phải List** | `WRONGTYPE` | Lệnh lỗi; không thực hiện chèn |

Hai trường hợp `0` và `-1` rất dễ bị đảo lẫn. Hãy kiểm tra chúng độc lập:

~~~redis
LINSERT lab:insert:missing BEFORE a x
# (integer) 0

LINSERT lab:insert:steps BEFORE unknown x
# (integer) -1
~~~

Khi viết Java, không nên chỉ kiểm tra `result >= 0` để kết luận chèn thành công, vì `0` chỉ có nghĩa khóa không tồn tại. Với List đã có ít nhất một phần tử, kết quả chèn thành công là một chiều dài **dương**.

## 4. LINSERT khi pivot trùng lặp

List cho phép nhiều phần tử có cùng giá trị. `LINSERT` tìm **lần xuất hiện đầu tiên của pivot khi quét từ head** và chèn tương đối với lần xuất hiện đó.

~~~redis
RPUSH lab:insert:duplicate a b a c
LRANGE lab:insert:duplicate 0 -1
# a, b, a, c

LINSERT lab:insert:duplicate AFTER a X
# (integer) 5

LRANGE lab:insert:duplicate 0 -1
# a, X, b, a, c
~~~

Nếu mục tiêu là chèn sau **lần xuất hiện cuối cùng** của `a`, `LINSERT` không có tham số để chọn lần cuối; nó không thể trực tiếp phân biệt hai phần tử có cùng giá trị.

### Thiết kế khi cần chèn vào một vị trí nghiệp vụ xác định

Giả sử List các bước quy trình có nhiều phần tử cùng tên `review`. Muốn chèn sau bước với ID riêng, hãy lưu mỗi phần tử dưới dạng **mã định danh duy nhất**:

~~~text
workflow:42 = [step:001, step:002, step:003, step:004]
~~~

Sau đó ứng dụng có thể:

~~~redis
LINSERT workflow:42 AFTER step:002 step:002a
~~~

Chi tiết từng bước có thể nằm trong Hash hoặc database có thẩm quyền. Cách này giúp pivot không mơ hồ; vẫn phải xác định hành vi khi một ID đã bị xóa hoặc client khác sửa List trước thời điểm chèn.

### LINSERT khác LSET và LPUSH/RPUSH

- `LINSERT`: chèn **thêm** một phần tử dựa trên pivot; các phần tử khác dịch vị trí.
- `LSET key index value`: **thay thế** phần tử tại một chỉ số; không làm tăng chiều dài List.
- `LPUSH`/`RPUSH`: thêm vào **hai đầu**, thường hiệu quả hơn so với tìm pivot trong List dài.

Nếu nghiệp vụ chỉ thêm vào đầu hoặc cuối, ưu tiên `LPUSH` hoặc `RPUSH` thay vì cố dùng `LINSERT`.

## 5. LREM: xóa phần tử theo giá trị và số lần xuất hiện

### Cú pháp

~~~text
LREM key count element
~~~

`LREM` tìm các phần tử có giá trị bằng `element` và xóa theo hướng do `count` quy định:

| `count` | Hướng xét | Ý nghĩa |
|---:|---|---|
| `> 0` | Từ **head tới tail** | Xóa tối đa `count` phần tử khớp đầu tiên |
| `< 0` | Từ **tail tới head** | Xóa tối đa `abs(count)` phần tử khớp đầu tiên khi quét từ cuối |
| `= 0` | Tất cả | Xóa **mọi** phần tử bằng `element` |

Ví dụ khởi tạo:

~~~redis
RPUSH lab:rem:demo a b a c a b
LRANGE lab:rem:demo 0 -1
# a, b, a, c, a, b
~~~

Xóa **hai** phần tử `a` đầu tiên từ head:

~~~redis
LREM lab:rem:demo 2 a
# (integer) 2

LRANGE lab:rem:demo 0 -1
# b, c, a, b
~~~

Xóa **một** phần tử `b` gần tail nhất:

~~~redis
LREM lab:rem:demo -1 b
# (integer) 1

LRANGE lab:rem:demo 0 -1
# b, c, a
~~~

Xóa tất cả `a` còn lại:

~~~redis
LREM lab:rem:demo 0 a
# (integer) 1

LRANGE lab:rem:demo 0 -1
# b, c
~~~

`LREM` **giữ nguyên thứ tự tương đối của các phần tử không bị xóa**. Nó không trả phần tử đã xóa mà trả **số phần tử thực sự xóa được**.

### Khi không có phần tử khớp hoặc khóa không tồn tại

~~~redis
LREM lab:rem:demo 10 unknown
# (integer) 0

LREM lab:rem:missing 1 a
# (integer) 0
~~~

Kết quả `0` có thể là khóa thiếu hoặc không có phần tử khớp. Muốn chẩn đoán, có thể kiểm tra `TYPE`, `EXISTS` hoặc `LRANGE` với phạm vi nhỏ, nhưng không coi các lần kiểm tra độc lập là một giao dịch.

## 6. LREM không xóa theo index và không hiểu cấu trúc JSON

Giả sử List chứa:

~~~redis
RPUSH lab:rem:json '{"id":42,"status":"waiting"}' '{"id":42,"status":"done"}'
~~~

Lệnh:

~~~redis
LREM lab:rem:json 1 '{"id":42,"status":"waiting"}'
# (integer) 1
~~~

chỉ khớp khi **toàn bộ chuỗi phần tử bằng nhau**. Nếu Java serializer đổi thứ tự field hoặc thay đổi khoảng trắng trong JSON, chuỗi có thể khác dù đối tượng nghiệp vụ mang cùng ID.

Không thể yêu cầu `LREM` “xóa tất cả phần tử có `id=42`” bằng cú pháp List chuẩn. Muốn xóa theo định danh, có thể chọn:

1. List lưu **ID duy nhất**, còn dữ liệu chi tiết đặt trong Hash hoặc database khác.
2. Cấu trúc khác như Set nếu chỉ cần tập ID không trùng lặp.
3. Sorted Set nếu cần xác định vị trí hoặc thứ tự bằng score.
4. Stream nếu dữ liệu là sự kiện cần ID, retention và cơ chế consumer group.

Việc quét toàn List, parse JSON rồi `LREM` theo giá trị là chiến lược dễ sai với phần tử trùng lặp hoặc dữ liệu được thay đổi giữa lúc đọc và xóa.

## 7. LTRIM: chỉ giữ phần nằm trong khoảng chỉ số

### Cú pháp

~~~text
LTRIM key start stop
~~~

`LTRIM` **giữ lại** các phần tử từ `start` đến `stop`, loại bỏ các phần tử nằm **ngoài** đoạn này. Chỉ số bắt đầu từ `0` ở head; `stop` được tính **bao gồm**.

~~~redis
RPUSH lab:trim:demo one two three four five six
LTRIM lab:trim:demo 1 4
# OK

LRANGE lab:trim:demo 0 -1
# 1) "two"
# 2) "three"
# 3) "four"
# 4) "five"
~~~

`LTRIM key 1 4` giữ **bốn phần tử** tại các chỉ số 1, 2, 3, 4. Đây là lỗi off-by-one thường gặp khi quen với các API dùng khoảng nửa mở `[start, end)`.

### Chỉ số âm tính từ cuối List

~~~text
Ví dụ List:   [A, B, C, D, E]
Index dương:   0  1  2  3  4
Index âm:     -5 -4 -3 -2 -1
~~~

Ví dụ giữ 2 phần tử cuối:

~~~redis
RPUSH lab:trim:last A B C D E
LTRIM lab:trim:last -2 -1
# OK

LRANGE lab:trim:last 0 -1
# D, E
~~~

Ví dụ giữ 3 phần tử đầu:

~~~redis
RPUSH lab:trim:first A B C D E
LTRIM lab:trim:first 0 2
# OK

LRANGE lab:trim:first 0 -1
# A, B, C
~~~

`LTRIM key 0 -1` giữ lại toàn bộ List. `LTRIM key 0 99` giữ nhiều nhất 100 phần tử đầu nếu List có đủ phần tử.

## 8. LTRIM khi chỉ số vượt phạm vi và khi List trở nên rỗng

Redis chấp nhận nhiều chỉ số vượt ngoài List và điều chỉnh theo phạm vi hợp lệ. Ví dụ List chỉ có 3 phần tử:

~~~redis
RPUSH lab:trim:bounds a b c
LTRIM lab:trim:bounds 0 100
# OK

LRANGE lab:trim:bounds 0 -1
# a, b, c
~~~

Khi đoạn giữ lại **không có phần tử** (ví dụ `start` lớn hơn cuối List, hoặc khoảng `start > stop`), kết quả là List rỗng và **khóa bị xóa khỏi Redis**:

~~~redis
RPUSH lab:trim:empty a b c
LTRIM lab:trim:empty 10 20
# OK

EXISTS lab:trim:empty
# (integer) 0

TYPE lab:trim:empty
# none
~~~

Không được coi `LTRIM ...` là lệnh chỉ đọc: nó có thể loại bỏ gần như toàn bộ dữ liệu, thậm chí xóa hẳn khóa. Giá trị trả về là `OK`, **không cho biết số phần tử đã bị loại bỏ**.

Tương tự, khi `LREM` xóa phần tử cuối cùng, Redis sẽ loại bỏ khóa List rỗng thay vì giữ một List trống có thể truy cập độc lập.

### Lệnh với khóa không tồn tại

- `LTRIM missing 0 5` trả `OK` và không tạo List mới.
- `LREM missing 0 x` trả `0`.
- `LINSERT missing BEFORE x y` trả `0`.

Ba kết quả có ý nghĩa khác nhau; code gọi lệnh cần đọc đúng kiểu kết quả.

## 9. LINSERT, LREM và LTRIM trong một bảng đối chiếu

| Đặc điểm | LINSERT | LREM | LTRIM |
|---|---|---|---|
| Thao tác | Chèn mới theo pivot | Xóa theo giá trị | Giữ đoạn theo chỉ số |
| Có thể tăng số phần tử? | Có | Không | Không |
| Có thể xóa toàn bộ khóa? | Không | Có, nếu xóa hết phần tử | Có, nếu đoạn giữ rỗng |
| Xử lý phần tử trùng | Pivot khớp đầu tiên từ head | Xóa theo count và hướng | Không so sánh giá trị |
| Giá trị trả về | Chiều dài mới, `0` hoặc `-1` | Số phần tử đã xóa | `OK` |
| Khóa không tồn tại | `0` | `0` | `OK` |
| Wrong type | `WRONGTYPE` | `WRONGTYPE` | `WRONGTYPE` |
| Tính đúng đắn | Một lệnh nguyên tử | Một lệnh nguyên tử | Một lệnh nguyên tử |

Chọn theo câu hỏi nghiệp vụ: “chèn sát bước X” dùng `LINSERT`; “xóa giá trị X” dùng `LREM`; “chỉ giữ N hoạt động gần nhất” dùng `LTRIM`.

## 10. Chi phí thời gian: chèn ở giữa và tìm/xóa theo giá trị có thể tốn kém

Redis List tối ưu cho thao tác ở **hai đầu**. Các thao tác cần tìm phần tử giữa List thường phải duyệt:

| Lệnh | Độ phức tạp tham khảo | Nguyên nhân |
|---|---|---|
| `LPUSH` / `RPUSH` | O(1) cho mỗi phần tử thêm | Thêm tại đầu hoặc cuối |
| `LINSERT` | O(N) với N là số phần tử cần duyệt đến pivot | Phải tìm giá trị pivot |
| `LREM` | O(N + M), N là chiều dài List và M là số phần tử bị xóa | Quét và loại bỏ phần tử khớp |
| `LTRIM` | O(N) với N là **số phần tử bị loại bỏ** | Cắt bỏ các phần ngoài đoạn giữ |
| `LLEN` | O(1) | Lấy độ dài |
| `LRANGE` | O(S + N), S là khoảng cách đến điểm đầu và N là số phần tử trả về | Tìm điểm đầu, sao chép các phần tử trả về |

Điều này dẫn đến một vài hệ quả thực tế:

- `LINSERT` với pivot gần cuối List rất lớn có thể phải quét nhiều phần tử, gây tăng độ trễ.
- `LREM key 0 value` trên List lớn có thể phải kiểm tra toàn bộ List và xóa rất nhiều phần tử.
- `LTRIM key 0 99` thường rẻ khi luôn giữ List xấp xỉ 100 phần tử, vì mỗi lần thêm mới chỉ phải bỏ một phần tử cũ. Nhưng gọi cùng lệnh trên List hàng triệu phần tử lần đầu có thể là thao tác nặng.
- `LRANGE key 0 -1` trả toàn bộ nội dung; khi List lớn, còn tốn băng thông và RAM của client Java.

**Độ phức tạp đo thao tác trên server không bao gồm toàn bộ thời gian truyền dữ liệu về client.** Nên đo cả độ trễ Redis, kích thước trả về, tải shard, CPU và GC ở phía Java.

### Big List là một dạng big key

Một List chứa một triệu phần tử dù chỉ nằm dưới một key vẫn có thể gây chi phí lớn cho việc quét, ghi snapshot, sao chép sang replica và phục hồi. Việc một số lệnh ở hai đầu có chi phí thấp không có nghĩa mọi thao tác trên List lớn đều rẻ.

Chính sách TTL chỉ kiểm soát thời gian sống **toàn khóa**, không tự giới hạn số phần tử đang tồn tại. Khi List là lịch sử có cửa sổ, hãy thiết kế thêm giới hạn chiều dài hoặc quy trình retention.

## 11. Bài toán phổ biến: giữ 100 hoạt động gần nhất

Giả sử dịch vụ ghi hoạt động mới vào đầu List:

~~~redis
LPUSH recent:events:user:42 "view-product:42"
LTRIM recent:events:user:42 0 99
~~~

Kết quả mong muốn: List giữ **nhiều nhất 100 phần tử mới nhất**, trong đó head là hoạt động mới nhất. Để đọc 20 hoạt động gần nhất:

~~~redis
LRANGE recent:events:user:42 0 19
~~~

### Vì sao hai lệnh riêng không tạo ranh giới nguyên tử?

Nếu ứng dụng gửi `LPUSH` thành công rồi mất kết nối trước `LTRIM`, List có thể vượt 100 phần tử tạm thời hoặc kéo dài đến khi lần ghi khác đến. Nếu có nhiều producer, các lệnh của họ cũng có thể xen nhau:

~~~text
Producer A: LPUSH event-A
Producer B: LPUSH event-B
Producer A: LTRIM 0 99
Producer B: LTRIM 0 99
~~~

Để đảm bảo **thao tác thêm và cắt đoạn diễn ra như một nhóm không bị lệnh khác xen ngang khi thực thi**, có thể dùng transaction Redis:

~~~redis
MULTI
LPUSH recent:events:user:42 "view-product:42"
LTRIM recent:events:user:42 0 99
EXEC
~~~

Trong transaction, Redis xếp hàng các lệnh sau `MULTI`, rồi thực thi khi `EXEC`; client khác không chen vào giữa những lệnh trong nhóm đó. Nếu disconnect trước `EXEC`, nhóm đang xếp hàng trên kết nối chưa được commit. **Redis transaction không có rollback tự động cho lỗi runtime của từng lệnh**; vẫn phải kiểm tra phản hồi của `EXEC`.

Có thể dùng Lua script để diễn đạt cả thao tác:

~~~redis
EVAL "
local size = redis.call('LPUSH', KEYS[1], ARGV[1])
redis.call('LTRIM', KEYS[1], 0, tonumber(ARGV[2]) - 1)
return redis.call('LLEN', KEYS[1])
" 1 recent:events:user:42 "open-cart" 100
~~~

Script minh họa **một Redis server**, với tham số giới hạn đã được xác thực là số nguyên dương. Script Redis cũng không tự rollback các thay đổi đã xảy ra trước một lỗi runtime; cần kiểm tra đầu vào và kiểu khóa trước những thao tác có thể thất bại.

### Thêm cuối và giữ 100 phần tử mới nhất

Nếu ứng dụng thêm phần tử mới bằng `RPUSH` ở tail, 100 phần tử mới nhất nằm ở **cuối**:

~~~redis
RPUSH recent:events:user:42 "event-new"
LTRIM recent:events:user:42 -100 -1
~~~

Không được dùng `LTRIM 0 99` trong trường hợp này nếu mục tiêu là giữ 100 sự kiện mới nhất, vì nó sẽ giữ phần **cũ nhất** khi phần tử mới nằm ở tail.

## 12. LINSERT với dữ liệu phiên bản hóa và đồng thời

Một lệnh `LINSERT` tự nó là nguyên tử: Redis tìm pivot và chèn trước/sau ngay trong cùng lệnh. Nhưng nếu nghiệp vụ có bước kiểm tra bên ngoài:

~~~text
Client A: LRANGE workflow:42 0 -1
Client B: LREM workflow:42 1 "step:002"
Client A: LINSERT workflow:42 AFTER "step:002" "step:002a"
~~~

Lúc A gửi `LINSERT`, pivot đã bị B xóa; Redis trả `-1`. Đây là phản hồi đúng của Redis, không phải lỗi tính nguyên tử của `LINSERT`.

Vì vậy, với dữ liệu quy trình quan trọng:

- Kiểm tra kết quả của `LINSERT`, phân biệt `0` (không có List) với `-1` (không có pivot).
- Nếu pivot bị xóa, quyết định dựa trên nghiệp vụ: dừng, thử lại sau khi đọc mới, hoặc chuyển sang một phiên bản workflow khác.
- Nếu yêu cầu “chỉ chèn khi phiên bản workflow bằng V”, cần kiểm tra phiên bản và thao tác chèn trong cùng một đơn vị nguyên tử, chẳng hạn Lua/Redis Function hoặc `WATCH` + `MULTI/EXEC` phù hợp.
- Không tự thêm pivot thiếu vào List bằng `RPUSH` chỉ để ép thao tác thành công; điều đó có thể thay đổi ý nghĩa và thứ tự workflow.

### Khi cần sửa theo chỉ số

Nếu ứng dụng thực sự biết chỉ số và chỉ muốn **thay thế** phần tử ở chỉ số đó, `LSET` có thể phù hợp hơn. Nếu muốn **chèn** tại chỉ số cụ thể thay vì pivot, cần suy nghĩ lại mô hình dữ liệu; việc đọc chỉ số rồi chèn theo giá trị không an toàn nếu có các phần tử trùng hoặc List đang thay đổi đồng thời.

## 13. LREM và cạm bẫy với worker queue

Một cách đơn giản để biểu diễn queue là:

~~~redis
LPUSH queue:email task-1001 task-1002
BRPOP queue:email 5
~~~

`BRPOP` lấy và loại bỏ phần tử khỏi List. Nếu worker lấy task xong rồi crash trước khi hoàn thành, task có thể bị mất ở cấp ứng dụng.

Một số thiết kế queue tự triển khai dùng hai List:

~~~text
queue:pending     -> các task đang chờ
queue:processing  -> các task đã nhận nhưng chưa ack
~~~

Worker có thể dùng `LMOVE` hoặc `BLMOVE` (tùy cách chờ) để **chuyển phần tử từ pending sang processing trong một lệnh nguyên tử**. Khi hoàn thành, gọi `LREM queue:processing 1 task-id` như một thao tác xác nhận.

Tuy nhiên:

1. `LREM` chỉ biết **giá trị phần tử**, không biết task đã thực hiện thành công hay chưa.
2. Nếu hai task có **giá trị giống hệt**, `LREM 1 value` có thể xóa một phần tử có cùng giá trị nhưng không đúng bản task dự kiến. Mỗi task nên có **ID duy nhất**.
3. Nếu worker crash sau khi xử lý tác vụ nhưng trước `LREM`, task còn trong processing và có thể được nhận lại. Cần idempotency để tránh tác động hai lần.
4. Cần cơ chế phát hiện task treo, retry, thời gian chờ, số lần thử và xử lý lỗi không phục hồi.
5. **Không dùng `LTRIM` trên queue:pending để giảm độ dài một cách tùy tiện**: nó có thể loại bỏ các công việc chưa được xử lý.

Nếu bài toán cần consumer group, pending entries, ack và retention rõ ràng, cân nhắc **Redis Streams** với `XADD`, `XREADGROUP`, `XACK` và cơ chế claim/retry. Lists hữu ích cho queue đơn giản nhưng các bảo đảm giao nhận vẫn cần được thiết kế.

## 14. LREM có thể là thao tác nghiệp vụ không đảo ngược

Ví dụ ứng dụng quản lý các tag được người dùng sắp xếp:

~~~redis
RPUSH ui:tags:user:42 java redis java kotlin
LREM ui:tags:user:42 0 java
~~~

Toàn bộ phần tử `java` sẽ bị xóa. Nếu dự kiến chỉ bỏ **một tag** trong một vị trí, lựa chọn `count=0` là quá rộng.

Trước khi dùng `LREM` trên List có dữ liệu quan trọng, xác định:

- Có cho phép các phần tử trùng nhau không?
- Muốn xóa **đầu tiên**, **cuối cùng**, hay **tất cả** phần tử khớp?
- Giá trị phần tử là ID duy nhất hay một văn bản có thể lặp?
- Có cần lưu lịch sử thay đổi để khôi phục hay audit?
- Nếu client khác thêm cùng giá trị cùng lúc, thao tác sẽ tác động lên bản nào?

`LREM` xóa theo **giá trị chính xác** và Redis xử lý thứ tự của lệnh trên server; nó không có kiến thức về user, quyền sửa một dòng, mã phiên bản hay lịch sử đối tượng ngoài dữ liệu phần tử được truyền vào.

## 15. Tác động lên TTL và vòng đời khóa

Với List đang tồn tại và đã có TTL, các thao tác sửa **tại chỗ** như `LINSERT`, `LREM` hoặc `LTRIM` (khi List vẫn còn phần tử) thường **giữ nguyên TTL đã có**, không tự gia hạn.

Ví dụ:

~~~redis
RPUSH lab:list:ttl A B C
EXPIRE lab:list:ttl 120

LINSERT lab:list:ttl AFTER B X
LREM lab:list:ttl 1 A
LTRIM lab:list:ttl 0 1

TTL lab:list:ttl
# Một số giây còn lại nếu khóa chưa hết hạn
~~~

Ngược lại, nếu `LREM` xóa hết phần tử hoặc `LTRIM` cắt thành đoạn rỗng, khóa bị xóa và expiry cũng không còn:

~~~redis
RPUSH lab:list:ttl:empty only
EXPIRE lab:list:ttl:empty 120
LREM lab:list:ttl:empty 1 only
EXISTS lab:list:ttl:empty
# (integer) 0

TTL lab:list:ttl:empty
# (integer) -2
~~~

Khi ứng dụng thêm phần tử vào cùng tên khóa **sau khi khóa cũ đã biến mất**, Redis có thể tạo một List mới **không có TTL**:

~~~redis
RPUSH lab:list:ttl:empty new-value
TTL lab:list:ttl:empty
# (integer) -1
~~~

Vì vậy, nếu nghiệp vụ yêu cầu “mọi List phiên đều phải hết hạn”, cần đặt TTL khi tạo mới hoặc trong một thao tác tạo/cập nhật nguyên tử phù hợp. Không được suy rằng tên khóa đã từng có TTL thì lần tái tạo sau cũng tự nhận lại TTL đó.

### TTL khác giới hạn số phần tử

`EXPIRE key 3600` xóa **cả List** khi hết hạn, không giảm List về 100 phần tử. `LTRIM 0 99` giữ chiều dài không quá 100, nhưng không tự xóa khóa sau một giờ. Với cache lịch sử, hai chính sách này thường phải được thiết kế độc lập.

## 16. Redis Cluster, replication và persistence

Ba lệnh `LINSERT`, `LREM` và `LTRIM` chỉ thao tác **một khóa List**, do đó client Redis Cluster có thể định tuyến chúng tới node sở hữu hash slot của khóa đó. Nếu script/transaction có thêm khóa khác, phải xét giới hạn multi-key và cùng slot.

Các vấn đề cần nhớ:

- Một lệnh đã thực hiện trên primary không đồng nghĩa replica đã nhận thay đổi ngay lập tức. Replication thông thường của Redis là bất đồng bộ.
- `LREM` hoặc `LTRIM` xóa phần tử trên primary là thay đổi dữ liệu nghiệp vụ; backup/AOF/RDB cần được đánh giá theo yêu cầu khôi phục.
- Khi failover, ghi mới chưa được sao chép có thể bị mất. `OK` của `LTRIM` không phải bằng chứng mọi replica đã lưu trạng thái mới.
- Nếu List chứa nhiều phần tử hoặc payload lớn, lưu bền, đồng bộ, khôi phục và truyền dữ liệu có thể tốn tài nguyên đáng kể.

Prefix đặt tên khóa (như `queue:pending`, `recent:events:user:42`) giúp quản lý mục đích; prefix không tự giới hạn RAM, tạo bảo mật hay phân phối một List lớn ra nhiều shard. Một List là một key thuộc một hash slot cụ thể.

## 17. Thực hành Java với Lettuce

Ứng dụng Java nên dùng thao tác List trực tiếp trên Redis thay vì tải toàn bộ List để chỉnh sửa ở JVM. Với Lettuce, các lệnh `LINSERT`, `LREM` và `LTRIM` có thể được gọi thông qua `RedisCommands`.

Ví dụ cho Redis standalone cục bộ:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisListEditDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "lab:java:list:steps";

            redis.del(key); // Chỉ dọn khóa lab do ví dụ sở hữu.
            redis.rpush(key, "created", "paid", "packed", "shipped");

            // Tham số true nghĩa là chèn BEFORE pivot.
            Long insertedLength = redis.linsert(key, true, "packed", "verified");
            System.out.println("Length after LINSERT: " + insertedLength);

            // Xóa tối đa 1 phần tử khớp, quét từ head.
            Long removedCount = redis.lrem(key, 1, "packed");
            System.out.println("Removed: " + removedCount);

            // Giữ tối đa 3 phần tử đầu.
            String result = redis.ltrim(key, 0, 2);
            System.out.println("LTRIM: " + result);
            System.out.println("Final list: " + redis.lrange(key, 0, -1));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Trong ví dụ, `linsert(key, true, pivot, value)` là cách ký hiệu của Lettuce cho chèn **BEFORE**; đối số `false` tương ứng **AFTER**. Cần dùng phiên bản Lettuce có các phương thức tương ứng và cấu hình connection đúng Redis server đang chạy.

Với môi trường thật:

- Lấy endpoint, username/password và TLS từ cấu hình hoặc secret manager.
- Tránh `redis.del(key)` cho dữ liệu nghiệp vụ; lệnh dọn trong ví dụ chỉ phù hợp với khóa lab đã biết trước.
- Không giữ các phản hồi `LRANGE 0 -1` lớn trong heap khi List rất dài.
- Gắn metric độ trễ và số phần tử để nhận diện List tăng bất thường.
- Khi cần cập nhật nhiều bước trong một giao dịch, sử dụng API transaction/script của thư viện, xử lý cả trường hợp lỗi và reconnect.

### Phân biệt kiểu trả về của ba thao tác

Trong Java:

~~~text
LINSERT -> Long: chiều dài mới hoặc 0/-1
LREM    -> Long: số phần tử xóa được
LTRIM   -> String: "OK" nếu lệnh hoàn tất bình thường
~~~

Không xử lý `LTRIM` như lệnh trả số phần tử đã cắt, và không nhầm `LINSERT 0` với thao tác chèn thành công.

## 18. Kiểm tra và chẩn đoán List trên môi trường thực tế

Các lệnh quan sát nên bắt đầu từ phạm vi nhỏ:

~~~redis
TYPE recent:events:user:42
LLEN recent:events:user:42
LRANGE recent:events:user:42 0 19
TTL recent:events:user:42
MEMORY USAGE recent:events:user:42
~~~

Ý nghĩa:

- `TYPE` kiểm tra kiểu `list` hay `none`; nếu không phải List, `LINSERT`/`LREM`/`LTRIM` sẽ có lỗi `WRONGTYPE`.
- `LLEN` quan sát tốc độ tăng số phần tử.
- `LRANGE 0 19` trả tối đa 20 phần tử đầu để kiểm tra thứ tự mà không tải toàn bộ key.
- `TTL` phát hiện List có/không có expiry; kết quả `-1` nghĩa là khóa còn tồn tại nhưng không có TTL, `-2` là khóa thiếu.
- `MEMORY USAGE` cho góc nhìn RAM ước tính theo cấu trúc và overhead, khác với chỉ đếm phần tử.

Nếu có độ trễ cao, kết hợp `SLOWLOG GET`, metrics ở Java client, kích thước List, kích thước phần tử và thông số của Redis node. Một `LREM` quét qua List lớn hoặc `LINSERT` với pivot cuối List có thể khiến CPU và độ trễ tăng.

### Các triệu chứng phổ biến

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| `LINSERT` trả `0` | Key không tồn tại | `EXISTS`/`TYPE`, tên khóa, logical DB, TTL |
| `LINSERT` trả `-1` | Pivot không được tìm thấy | Giá trị chính xác, duplicate, thay đổi concurrent |
| `LREM` trả `0` | Không có phần tử khớp hoặc key thiếu | Giá trị byte, serialization, `LLEN` |
| `LTRIM` trả `OK` nhưng List mất | Đoạn giữ rỗng nên key bị xóa | `start/stop`, `LLEN`, quy tắc index âm |
| List bị cắt sai đầu | Nhầm LPUSH với RPUSH và vùng mới/cũ | `LRANGE 0 ...`, chiều thêm |
| List quá dài | Chỉ push, không có trim hoặc trim bị bỏ qua | `LLEN`, lịch sử lỗi và transaction |
| Có lỗi `WRONGTYPE` | Cùng tên key bị lưu kiểu khác | `TYPE`, quy tắc namespace và migration |
| TTL “biến mất” | Key đã bị xóa rồi tái tạo | `EXISTS`/`TTL`, luồng tạo mới và policy expiry |
| Queue mất job | `LTRIM` hoặc pop đã xóa phần tử chưa xử lý | Xem thiết kế ack/retry, chuyển sang queue phù hợp |

Không dùng `KEYS *` hoặc `LRANGE key 0 -1` trên keyspace/List lớn để chẩn đoán thường xuyên. Với nhu cầu khám phá keyspace, dùng `SCAN` có giới hạn; lưu ý kết quả quét không tạo snapshot nhất quán khi dữ liệu thay đổi.

## 19. Bài tập thực hành tự kiểm tra

Các bài sau dành cho `redis-cli` trên Redis thử nghiệm. Mỗi bài dùng khóa `lab:` riêng để không ảnh hưởng dữ liệu khác.

### Bài A — LINSERT và phân biệt mã kết quả

~~~redis
RPUSH lab:quiz:insert one three
LINSERT lab:quiz:insert BEFORE three two
LRANGE lab:quiz:insert 0 -1
LINSERT lab:quiz:insert AFTER absent four
LINSERT lab:quiz:missing BEFORE one zero
~~~

**Kỳ vọng:** lần chèn đầu trả `3` và List thành `one, two, three`; lần chèn với pivot không có trả `-1`; lần chèn vào khóa chưa tồn tại trả `0`.

### Bài B — Pivot xuất hiện hai lần

~~~redis
RPUSH lab:quiz:pivot A B A C
LINSERT lab:quiz:pivot BEFORE A X
LRANGE lab:quiz:pivot 0 -1
~~~

**Kỳ vọng:** `X, A, B, A, C`, vì Redis chọn pivot `A` đầu tiên tính từ head.

### Bài C — LREM theo ba hướng

~~~redis
RPUSH lab:quiz:rem x y x z x
LREM lab:quiz:rem -1 x
LRANGE lab:quiz:rem 0 -1
LREM lab:quiz:rem 1 x
LRANGE lab:quiz:rem 0 -1
LREM lab:quiz:rem 0 x
LRANGE lab:quiz:rem 0 -1
~~~

**Kỳ vọng theo từng bước:**

1. `LREM -1 x` xóa `x` cuối cùng, còn `x, y, x, z`.
2. `LREM 1 x` xóa `x` đầu tiên, còn `y, x, z`.
3. `LREM 0 x` xóa mọi `x` còn lại, còn `y, z`.

### Bài D — LTRIM với chỉ số âm

~~~redis
RPUSH lab:quiz:trim a b c d e
LTRIM lab:quiz:trim -3 -1
LRANGE lab:quiz:trim 0 -1
~~~

**Kỳ vọng:** `c, d, e`. Nếu đổi thành `LTRIM lab:quiz:trim 0 0`, List chỉ giữ `c` ở head.

### Bài E — Khi nào khóa biến mất?

~~~redis
RPUSH lab:quiz:empty only
LREM lab:quiz:empty 1 only
EXISTS lab:quiz:empty
TTL lab:quiz:empty
~~~

**Kỳ vọng:** `EXISTS` trả `0`, `TTL` trả `-2`. Làm tương tự bằng `LTRIM` với khoảng không hợp lệ để thấy Redis cũng xóa List rỗng.

### Bài F — Duy trì 3 phần tử gần nhất

~~~redis
LPUSH lab:quiz:recent event-1
LTRIM lab:quiz:recent 0 2
LPUSH lab:quiz:recent event-2
LTRIM lab:quiz:recent 0 2
LPUSH lab:quiz:recent event-3
LTRIM lab:quiz:recent 0 2
LPUSH lab:quiz:recent event-4
LTRIM lab:quiz:recent 0 2
LRANGE lab:quiz:recent 0 -1
~~~

**Kỳ vọng:** `event-4, event-3, event-2`. Hãy giải thích vì sao khi dùng `RPUSH` thay `LPUSH`, khoảng trim đúng phải là `-3 -1` để giữ các phần tử mới nhất.

### Bài G — Thiết kế queue có retry

Giả sử worker nhận task từ List và phải gọi dịch vụ thanh toán có thể lỗi. Hỏi:

1. Vì sao `BRPOP` rồi thực thi công việc có nguy cơ mất task?
2. Vì sao `LREM processing 1 taskId` chỉ phù hợp nếu taskId là định danh đáng tin cậy?
3. Nếu worker hoàn thành rồi chết trước khi ack, điều gì có thể xảy ra khi retry?
4. Khi nào nên thay giao thức List tùy biến bằng Redis Streams?

**Gợi ý:** cần nghĩ đến thao tác chuyển pending → processing, xác nhận xử lý, khôi phục task treo, khả năng xử lý lặp và idempotency. Redis Streams hỗ trợ consumer group/pending/ack nhưng vẫn cần chính sách retry và xử lý nghiệp vụ trùng lặp.

## 20. Những nhầm lẫn cần tránh

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “LINSERT nhận index.” | LINSERT dùng **giá trị pivot**, không dùng chỉ số. |
| “LINSERT -1 là khóa thiếu.” | `-1` là **không tìm thấy pivot**; khóa thiếu trả `0`. |
| “LINSERT chọn pivot cuối cùng nếu dùng AFTER.” | BEFORE/AFTER chỉ chọn phía chèn; pivot được tìm từ head. |
| “LREM count=0 không xóa gì.” | `count=0` xóa **tất cả** phần tử có giá trị khớp. |
| “LREM -2 nghĩa là xóa hai phần tử ở index -2.” | Số âm biểu diễn **số lần khớp cần xóa từ tail**. |
| “LREM so sánh theo ID trong JSON.” | LREM so sánh **toàn bộ giá trị phần tử**, không parse JSON. |
| “LTRIM giữ phần ngoài đoạn start..stop.” | LTRIM giữ **phần trong đoạn**, xóa phần ngoài. |
| “LTRIM 0 99 giữ 99 phần tử.” | Vì `stop` bao gồm, nó giữ tối đa **100 phần tử**. |
| “LTRIM 0 -1 xóa List.” | Nó giữ **toàn bộ List** nếu key đang tồn tại. |
| “LTRIM OK chắc chắn vẫn còn khóa.” | Đoạn giữ rỗng có thể xóa khóa và vẫn trả `OK`. |
| “LTRIM tự đặt TTL cho List.” | TTL và giới hạn chiều dài là hai chính sách khác nhau. |
| “List luôn nhanh vì Redis ở RAM.” | Quét pivot, xóa theo giá trị và phản hồi lớn vẫn có thể tốn chi phí O(N). |
| “List queue với LREM ack bảo đảm exactly-once.” | Cần retry, idempotency và xử lý crash; có thể cân nhắc Streams. |

## 21. Checklist chọn lệnh và kiểm soát dữ liệu

- [ ] Mục tiêu là chèn theo **pivot**, xóa theo **giá trị**, hay cắt theo **chỉ số**?
- [ ] Các phần tử có thể trùng nhau không? Nếu có, `LINSERT` phải gắn với pivot nào?
- [ ] Với `LREM`, `count` cần dương, âm hay bằng 0? Điều gì xảy ra nếu số phần tử khớp ít hơn dự kiến?
- [ ] Với `LTRIM`, đã tính đúng `stop` bao gồm và chỉ số âm chưa?
- [ ] Đã xử lý kết quả `LINSERT 0/-1`, `LREM 0`, `LTRIM OK` đúng nghĩa chưa?
- [ ] Nếu List rỗng sau thao tác, ứng dụng có chấp nhận khóa bị xóa không?
- [ ] Khi khóa được tái tạo, TTL có được thiết lập lại theo nghiệp vụ không?
- [ ] List có giới hạn phần tử hoặc retention rõ ràng chưa?
- [ ] Có nguy cơ `LINSERT`/`LREM` quét List quá dài hoặc `LRANGE` trả payload lớn không?
- [ ] Nếu nhiều instance Java cùng thao tác, bước nào cần giao dịch/script?
- [ ] Nếu List đại diện queue, đã thiết kế ack, retry, task ID và idempotency chưa?
- [ ] Redis Cluster, replication và persistence có ảnh hưởng đến yêu cầu nhất quán/khôi phục không?

## 22. Tổng kết

`LINSERT`, `LREM` và `LTRIM` là ba lệnh chỉnh sửa Redis List theo ba tiêu chí khác nhau: **giá trị mốc**, **giá trị cần xóa** và **khoảng chỉ số cần giữ**. Chúng cho phép tránh việc tải toàn bộ List sang ứng dụng Java để chỉnh sửa rồi ghi lại, nhưng người thiết kế phải hiểu thứ tự, phần tử trùng lặp, giá trị trả về, giới hạn hiệu năng và tác động lên vòng đời khóa.

Đối với lịch sử gần đây, `LPUSH + LTRIM 0 N-1` hoặc `RPUSH + LTRIM -N -1` là mẫu thiết kế hữu ích, nhất là khi gộp thao tác thành transaction/script phù hợp. Với queue quan trọng cần xác nhận xử lý và retry, hãy cân nhắc Redis Streams hoặc cơ chế queue hoàn chỉnh. Khi List tăng lớn, phải đo `LLEN`, memory, latency, và thiết kế giới hạn tăng trưởng phù hợp với mục tiêu cache, lưu trữ trạng thái và vận hành Redis.

## Tài liệu tra cứu

- [Redis LINSERT](https://redis.io/docs/latest/commands/linsert/) — cú pháp, mã trả về và độ phức tạp.
- [Redis LREM](https://redis.io/docs/latest/commands/lrem/) — ý nghĩa `count` và số phần tử bị xóa.
- [Redis LTRIM](https://redis.io/docs/latest/commands/ltrim/) — chỉ số, khoảng giữ và mẫu List giới hạn chiều dài.
- [Redis Lists](https://redis.io/docs/latest/develop/data-types/lists/) — giới thiệu cấu trúc dữ liệu và các thao tác ở hai đầu.
