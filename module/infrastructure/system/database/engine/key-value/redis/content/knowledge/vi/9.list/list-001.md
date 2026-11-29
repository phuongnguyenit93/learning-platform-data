# Mô hình danh sách có thứ tự và truy cập hai đầu

Redis **List** là kiểu dữ liệu lưu một **dãy phần tử có thứ tự**, trong đó phần tử được thêm, lấy hoặc loại bỏ trực tiếp ở **đầu trái** (*left/head*) và **đầu phải** (*right/tail*). Các phần tử là giá trị chuỗi byte, có thể trùng nhau, và thứ tự phụ thuộc vào cách ứng dụng đưa chúng vào danh sách. List đặc biệt phù hợp với hàng đợi đơn giản, ngăn xếp, lịch sử hoạt động gần đây và bộ đệm công việc cần thao tác ở hai đầu.

Đây là bài mở đầu của chương **List** trong mô-đun Redis về các cấu trúc String, Hash, Set, Sorted Set và Streams, TTL, kết nối và các mẫu ứng dụng. Trọng tâm là nắm chắc mô hình **danh sách có thứ tự và truy cập hai đầu** trước khi vận dụng List cho xử lý message, cache hoặc triển khai bằng Java.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt Redis List với một tập hợp không thứ tự, một tập duy nhất và một Sorted Set.
- Giải thích rõ **left/right** và sự khác nhau giữa thứ tự thêm phần tử và thứ tự lấy phần tử.
- Sử dụng `LPUSH`, `RPUSH`, `LPOP`, `RPOP`, `LRANGE`, `LLEN` và `LINDEX` để thao tác với danh sách.
- Mô hình hóa **stack (LIFO)**, **queue (FIFO)** và **deque (hàng đợi hai đầu)** bằng List.
- Hiểu chỉ số âm, phạm vi truy cập, phần tử trùng và tác động của các lệnh thay đổi danh sách.
- Chọn cách xử lý khi danh sách trống, khi có nhiều client đồng thời và khi kết nối bị lỗi.
- Nhận ra giới hạn về hiệu năng, TTL và bảo đảm xử lý trước khi dùng Redis List trong sản xuất.

## 2. List là dãy phần tử có thứ tự

Hình dung một List như một dãy có hai đầu:

```text
Redis key: app:recent:1001
Redis type: list

        LEFT / HEAD                         RIGHT / TAIL
             ↓                                  ↓
        ┌──────────┬──────────┬──────────┬──────────┐
        │  "D"     │  "C"     │  "B"     │  "A"     │
        └──────────┴──────────┴──────────┴──────────┘
Index:        0          1          2          3
Index âm:    -4         -3         -2         -1
```

Đặc tính cơ bản:

1. **Có thứ tự:** phần tử ở vị trí 0 đứng bên trái phần tử ở vị trí 1. Thứ tự này do các lệnh chèn/xóa quyết định, không phải do Redis tự sắp xếp theo chữ cái, số hay timestamp.
2. **Cho phép trùng lặp:** danh sách `["A", "A", "B"]` hoàn toàn hợp lệ; Redis không tự loại bỏ bản sao như Set.
3. **Một Redis key chứa toàn bộ List:** `app:recent:1001` là tên khóa, còn `"D"` và `"C"` là các phần tử, không phải các Redis key riêng.
4. **Không tự cung cấp ID riêng cho từng vị trí:** nếu cần định danh ổn định một sự kiện, phải lưu ID trong nội dung phần tử hoặc hệ thống liên quan.
5. **Có thể truy cập theo vị trí:** nhưng tính hiệu quả cao nhất là thao tác tại hai đầu; truy cập sâu vào giữa List không phải thế mạnh chính.

Redis List không phải một bảng có cột và không phải một mảng bất biến. Sau mỗi lần push hoặc pop, chỉ số của nhiều phần tử có thể dịch chuyển. Vì vậy, không dùng vị trí trong List làm định danh nghiệp vụ lâu dài.

### 2.1. Redis List khác gì với các cấu trúc khác?

| Kiểu dữ liệu | Mô hình | Điểm nổi bật | Tình huống phù hợp |
| --- | --- | --- | --- |
| **List** | Dãy có thứ tự, cho phép trùng | Push/pop nhanh ở hai đầu | Queue đơn giản, stack, lịch sử gần đây |
| **Set** | Tập phần tử duy nhất, không có thứ tự nghiệp vụ | Kiểm tra thành viên, loại trùng | Nhãn, ID thành viên, quyền truy cập dạng tập |
| **Sorted Set** | Thành viên duy nhất, gắn score để sắp thứ tự | Truy xuất theo score/thứ hạng | Bảng xếp hạng, lịch tác vụ theo thời điểm |
| **Stream** | Chuỗi entry có ID và cơ chế đọc | Consumer group, pending/ack | Xử lý sự kiện và message cần theo dõi |
| **Hash** | Các cặp field–value của một key | Đọc/ghi thuộc tính theo tên field | Hồ sơ thực thể, trạng thái, cấu hình |

Một List lưu `["A","B","A"]` vẫn có ba phần tử. Nếu dùng Set cho cùng dữ liệu thì chỉ còn hai thành viên duy nhất `A` và `B`. Nếu dùng Sorted Set, vị trí sắp xếp phụ thuộc score và thành viên không trùng theo cùng định danh.

## 3. Hai đầu trái/phải quyết định thứ tự

Redis sử dụng các lệnh có tiền tố **L** (*left*) và **R** (*right*) để thao tác ở hai đầu. Điều quan trọng là giữ một quy ước nhất quán từ lúc thêm đến lúc lấy dữ liệu.

| Lệnh | Hành động | Tác động lên List |
| --- | --- | --- |
| `LPUSH key value [value ...]` | Thêm một hoặc nhiều phần tử bên trái | Mỗi giá trị mới trở thành đầu trái |
| `RPUSH key value [value ...]` | Thêm một hoặc nhiều phần tử bên phải | Nối các giá trị vào cuối bên phải |
| `LPOP key` | Lấy **và xóa** phần tử trái nhất | Giảm chiều dài List |
| `RPOP key` | Lấy **và xóa** phần tử phải nhất | Giảm chiều dài List |
| `LINDEX key index` | Đọc phần tử tại vị trí | Không thay đổi List |
| `LLEN key` | Lấy số phần tử | Không thay đổi List |
| `LRANGE key start stop` | Đọc một đoạn theo thứ tự trái sang phải | Không thay đổi List |

### 3.1. LPUSH nhiều phần tử: dễ nhầm thứ tự

Giả sử khóa chưa tồn tại:

```redis
LPUSH demo:list:order A B C
LRANGE demo:list:order 0 -1
```

Kết quả:

```text
1) "C"
2) "B"
3) "A"
```

Lý do: Redis xử lý lần lượt `A`, `B`, `C`; mỗi phần tử được đặt vào **đầu trái**, nên phần tử cuối trong câu lệnh trở thành phần tử bên trái nhất. Chúng ta có thể hình dung:

```text
Ban đầu       []
LPUSH A       [A]
LPUSH B       [B, A]
LPUSH C       [C, B, A]
```

`LPUSH` trả về **chiều dài mới của List**. Trong ví dụ trên, khi danh sách bắt đầu rỗng, kết quả của lệnh là số nguyên `3`.

### 3.2. RPUSH nhiều phần tử: giữ thứ tự tham số

```redis
DEL demo:list:order
RPUSH demo:list:order A B C
LRANGE demo:list:order 0 -1
```

Kết quả:

```text
1) "A"
2) "B"
3) "C"
```

Lúc này:

```text
Ban đầu       []
RPUSH A       [A]
RPUSH B       [A, B]
RPUSH C       [A, B, C]
```

Nếu cần giữ nguyên thứ tự các tham số khi đưa nhiều phần tử vào danh sách từ trái sang phải, `RPUSH` thường dễ hiểu hơn.

### 3.3. Push/pop là thao tác có tác động dữ liệu

Tiếp tục từ List `[A, B, C]`:

```redis
LPOP demo:list:order
RPOP demo:list:order
LRANGE demo:list:order 0 -1
```

Diễn tiến:

```text
Trước khi pop:    [A, B, C]
LPOP trả "A":     [B, C]
RPOP trả "C":     [B]
LRANGE 0 -1:     ["B"]
```

`LPOP` và `RPOP` không chỉ “xem” phần tử: chúng **xóa phần tử đã lấy** khỏi danh sách. Nếu chỉ muốn quan sát mà không xóa, dùng `LINDEX` hoặc `LRANGE`. Khi List trống hoặc key không tồn tại, `LPOP`/`RPOP` trả kết quả nil thay vì tự tạo phần tử.

## 4. Chỉ số và phạm vi của List

Redis List đánh số chỉ số từ **0** ở bên trái. Có thể dùng chỉ số âm để tính từ bên phải:

```text
List:        ["red", "green", "blue", "yellow"]
Index dương:    0       1       2        3
Index âm:      -4      -3      -2       -1
```

### 4.1. LINDEX

```redis
RPUSH demo:list:colors red green blue yellow
LINDEX demo:list:colors 0
LINDEX demo:list:colors -1
LINDEX demo:list:colors 2
LINDEX demo:list:colors 99
```

Nếu khóa bắt đầu rỗng, kết quả theo thứ tự:

```text
"red"
"yellow"
"blue"
nil
```

`LINDEX key -1` là phần tử phải nhất, `LINDEX key 0` là phần tử trái nhất. Chỉ số vượt giới hạn trả nil. Với List rất dài, việc tìm phần tử ở giữa có thể tốn thời gian vì Redis phải đi qua một phần danh sách; **List tối ưu cho hai đầu, không phải truy cập ngẫu nhiên liên tục**.

### 4.2. LRANGE có chỉ số kết thúc *bao gồm*

```redis
LRANGE demo:list:colors 0 1
LRANGE demo:list:colors 1 2
LRANGE demo:list:colors -2 -1
LRANGE demo:list:colors 0 -1
```

| Câu lệnh | Phần tử nhận được |
| --- | --- |
| `LRANGE ... 0 1` | `red`, `green` |
| `LRANGE ... 1 2` | `green`, `blue` |
| `LRANGE ... -2 -1` | `blue`, `yellow` |
| `LRANGE ... 0 -1` | Toàn bộ danh sách theo thứ tự trái → phải |

Khác với nhiều API trong Java sử dụng khoảng `[from, to)`, tham số `stop` của Redis `LRANGE` **được tính vào kết quả**. Vì vậy `LRANGE key 0 9` có thể trả tối đa 10 phần tử.

Các chỉ số ngoài biên thường được xử lý bằng cách giới hạn vào phạm vi có thể đọc; phạm vi không có phần tử trả danh sách rỗng. Với danh sách lớn, tránh `LRANGE key 0 -1` trong đường xử lý nóng vì có thể truyền quá nhiều dữ liệu.

### 4.3. LLEN và sự khác biệt giữa độ dài với vị trí

```redis
LLEN demo:list:colors
```

Trả `4` trong ví dụ trên. `LLEN` là số phần tử thực tế đang có, không phải chỉ số cuối; chỉ số cuối là `3`. Nếu key không tồn tại, `LLEN` trả `0`. Nếu key tồn tại nhưng mang kiểu dữ liệu khác, lệnh sẽ báo lỗi kiểu dữ liệu (`WRONGTYPE`).

**Đừng dùng `LLEN` rồi mặc định List không thay đổi trước thao tác tiếp theo.** Hai client có thể push/pop giữa lệnh kiểm tra và lệnh lấy phần tử. Nếu muốn lấy việc có sẵn, hãy dùng lệnh pop phù hợp và xử lý nil; nếu cần chờ, dùng lệnh blocking.

## 5. Stack (LIFO): vào sau, ra trước

Stack là cấu trúc **last in, first out**: phần tử được đưa vào sau được lấy ra trước. Trong Redis có thể chọn cặp `LPUSH` + `LPOP` (hoặc `RPUSH` + `RPOP`).

```mermaid
flowchart LR
    A["push: task-1"] --> B["push: task-2"]
    B --> C["push: task-3"]
    C --> D["List: task-3 | task-2 | task-1"]
    D --> E["LPOP → task-3 trước"]
```

Ví dụ:

```redis
DEL demo:stack
LPUSH demo:stack task-1
LPUSH demo:stack task-2
LPUSH demo:stack task-3
LRANGE demo:stack 0 -1
LPOP demo:stack
LPOP demo:stack
```

Sau ba lần `LPUSH`, List có thứ tự trái sang phải `[task-3, task-2, task-1]`. Hai lần `LPOP` tiếp theo lần lượt trả `task-3` rồi `task-2`.

Stack phù hợp với một số mô hình lịch sử thao tác, công việc có ưu tiên “mới nhất trước” hoặc bộ đệm đảo thứ tự. Nhưng nó không tự phù hợp với hàng đợi công việc nơi yêu cầu xử lý theo thời gian đến trước.

## 6. Queue (FIFO): vào trước, ra trước

Queue là cấu trúc **first in, first out**: phần tử được đưa vào trước được lấy ra trước. Một quy ước đơn giản:

- Producer thêm việc vào **bên phải** bằng `RPUSH`.
- Consumer lấy việc từ **bên trái** bằng `LPOP` hoặc `BLPOP`.

```mermaid
flowchart LR
    P["Producer"] -->|"RPUSH task-1, task-2, task-3"| Q["List: task-1 | task-2 | task-3"]
    Q -->|"LPOP"| C["Consumer nhận task-1"]
```

Ví dụ:

```redis
DEL demo:queue
RPUSH demo:queue task-1 task-2 task-3
LRANGE demo:queue 0 -1
LPOP demo:queue
LRANGE demo:queue 0 -1
```

Kết quả `LPOP` là `task-1`; List còn `[task-2, task-3]`.

Một quy ước tương đương là `LPUSH` ở bên trái và `RPOP` ở bên phải. Điều quan trọng là **producer và consumer thống nhất hai đầu**. Nếu dùng `RPUSH` và `RPOP` cùng phía, thao tác lại có tính LIFO.

### 6.1. FIFO theo thứ tự nào?

Redis xử lý các lệnh được máy chủ tiếp nhận theo một thứ tự xác định, nhưng nhiều producer chạy đồng thời có thể được xen kẽ theo lịch mạng. FIFO ở đây có nghĩa là **thứ tự phần tử đang nằm trong List**, không có nghĩa hệ thống bảo đảm thứ tự tuyệt đối theo thời điểm thiết bị người dùng bấm nút hay thời điểm tạo dữ liệu trên các máy khác nhau.

Nếu hai consumer cùng lấy việc, mỗi lần `LPOP` là nguyên tử và không trả **cùng một phần tử đang ở cùng một vị trí** cho hai lệnh pop. Tuy nhiên, thời gian **hoàn thành xử lý** có thể đảo ngược: task-2 hoàn tất trước task-1 dù được lấy sau. Nếu nghiệp vụ cần hoàn tất theo thứ tự nghiêm ngặt, phải bổ sung điều phối, một consumer tuần tự, hoặc một thiết kế xử lý thích hợp.

## 7. Deque: thao tác ở cả hai đầu

**Deque** (*double-ended queue*) là danh sách cho phép thêm và lấy phần tử ở cả trái lẫn phải. Redis List cung cấp thao tác hai đầu trực tiếp:

```redis
DEL demo:deque
LPUSH demo:deque left-A
RPUSH demo:deque right-B
LPUSH demo:deque left-C
LRANGE demo:deque 0 -1
LPOP demo:deque
RPOP demo:deque
```

Diễn tiến:

```text
LPUSH left-A   -> [left-A]
RPUSH right-B  -> [left-A, right-B]
LPUSH left-C   -> [left-C, left-A, right-B]
LPOP           -> lấy left-C
RPOP           -> lấy right-B
Còn lại        -> [left-A]
```

Deque hữu ích khi cần nhiều chế độ tiêu thụ hoặc muốn gắn ý nghĩa khác nhau cho hai đầu. Nhưng việc cho nhiều thành phần sử dụng hai đầu khác nhau phải có quy ước rõ ràng; nếu không, thứ tự có thể rất khó dự đoán.

## 8. Danh sách trống và lệnh blocking

`LPOP`/`RPOP` trả nil khi danh sách không có phần tử. Cách đơn giản nhưng kém hiệu quả để chờ công việc là vòng lặp gọi `LPOP` liên tục:

```text
while true:
    job = LPOP queue
    if job is nil:
        sleep(100 ms)
```

Vòng lặp polling tạo thêm request và buộc ứng dụng tự chọn thời gian chờ, dễ gây độ trễ hoặc tiêu tốn tài nguyên. Redis cung cấp lệnh **blocking pop** để client chờ phần tử xuất hiện:

```redis
BLPOP demo:queue 5
BRPOP demo:queue 5
```

- `BLPOP` chờ và lấy phần tử **bên trái**.
- `BRPOP` chờ và lấy phần tử **bên phải**.
- Tham số cuối là timeout tính bằng giây; `0` có nghĩa là **chờ vô hạn** ở mức lệnh.
- Khi có phần tử, phản hồi gồm **tên key** và **giá trị được lấy**.
- Khi hết thời gian chờ mà không nhận phần tử, kết quả là nil.

Ví dụ chạy ở **hai phiên redis-cli** khác nhau:

**Terminal 1 — consumer:**

```redis
BLPOP demo:queue 10
```

**Terminal 2 — producer (trước khi consumer hết thời gian chờ):**

```redis
RPUSH demo:queue "job-202"
```

Consumer nhận kết quả tương tự:

```text
1) "demo:queue"
2) "job-202"
```

Nếu producer gửi quá muộn, consumer trả nil rồi có thể gọi lại `BLPOP`. Vì lệnh chờ dùng connection trong thời gian blocking, ứng dụng cần quản lý pool và timeout cẩn thận; không dùng chung tùy tiện một connection blocking cho tất cả các thao tác khác.

### 8.1. Blocking không đồng nghĩa message bền vững

Một khi `BLPOP` trả về phần tử, phần tử đó đã bị **xóa khỏi List**. Nếu consumer chết sau khi pop nhưng trước khi lưu kết quả xử lý, job có thể mất khỏi hàng đợi. Tự reconnect không đưa phần tử trở lại. Vì thế `BLPOP` phù hợp với **hàng đợi đơn giản** nhưng không tự mang cơ chế xác nhận xử lý (*acknowledgment*).

Với công việc không được phép mất, cần cân nhắc List có danh sách đang xử lý và cơ chế khôi phục, Redis Streams consumer group, hoặc một message broker thiết kế cho yêu cầu tương ứng.

## 9. Giữ danh sách ở kích thước giới hạn

List rất tiện cho lịch sử hành động gần đây hoặc danh sách 100 sự kiện mới nhất. Giả sử ta muốn giữ tối đa **10 phần tử mới nhất** và luôn thêm ở trái:

```redis
LPUSH recent:user:1001 "view:product:42"
LTRIM recent:user:1001 0 9
LRANGE recent:user:1001 0 -1
```

`LTRIM key start stop` giữ lại phần tử trong khoảng chỉ định và **xóa những phần tử nằm ngoài**. Lệnh trên chỉ giữ tối đa 10 phần tử ở vị trí 0 đến 9, tương đương 10 sự kiện được thêm gần nhất khi dùng `LPUSH`.

Nếu hệ thống luôn `RPUSH` ở phải, có thể dùng:

```redis
RPUSH recent:user:1001 "view:product:42"
LTRIM recent:user:1001 -10 -1
```

Mục tiêu lúc này là giữ **10 phần tử cuối cùng bên phải**.

**Lưu ý về cạnh tranh:** `LPUSH` và `LTRIM` gửi thành hai lệnh riêng không phải một thao tác nguyên tử hoàn chỉnh. Một client khác có thể chèn dữ liệu giữa hai lệnh, khiến thứ tự trim có kết quả khác ý định. Nếu cần giữ giới hạn nghiêm ngặt khi nhiều producer ghi đồng thời, gộp cặp lệnh trong Lua script hoặc transaction phù hợp, kiểm tra cả kết quả khi xảy ra lỗi mạng.

### 9.1. LTRIM và TTL

`LTRIM` thay đổi **các phần tử bên trong List**, không phải thời hạn của từng phần tử. TTL thông thường vẫn được đặt ở **cấp Redis key**:

```redis
LPUSH recent:user:1001 first
EXPIRE recent:user:1001 3600
LPUSH recent:user:1001 second
TTL recent:user:1001
```

`LPUSH` vào List đang tồn tại thường **không xóa TTL hiện có**. Cả danh sách hết hạn cùng lúc khi key đạt mốc expiry, chứ không phải mỗi entry tự hết hạn 1 giờ kể từ lúc được thêm.

Nếu `LTRIM` loại bỏ toàn bộ phần tử, khóa List có thể biến mất. Nếu muốn mỗi sự kiện có hạn sử dụng riêng, cần mô hình khác hoặc kèm timestamp và cơ chế loại bỏ theo logic nghiệp vụ.

## 10. Các thao tác giữa danh sách và giới hạn hiệu năng

Redis cũng có các lệnh truy cập/chỉnh sửa theo vị trí hoặc theo giá trị:

| Lệnh | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `LINDEX key index` | Đọc phần tử ở vị trí | Đọc xa đầu có thể phải duyệt nhiều phần tử |
| `LSET key index value` | Thay giá trị tại vị trí | Vị trí có thể dịch chuyển giữa các lệnh |
| `LINSERT key BEFORE/AFTER pivot value` | Chèn trước/sau một giá trị mốc | Tìm pivot theo giá trị, không theo ID duy nhất |
| `LREM key count value` | Xóa các phần tử có giá trị khớp | Count quy định số lượng và hướng quét |
| `LPOS key value` | Tìm vị trí phần tử theo giá trị | Dễ tốn chi phí trong List dài |
| `LTRIM key start stop` | Giữ đoạn, loại bỏ phần còn lại | Thay đổi nội dung List |
| `LRANGE key start stop` | Đọc một đoạn | Đoạn lớn tạo phản hồi lớn |
| `LLEN key` | Đếm phần tử | Thường nhanh, không cần duyệt toàn bộ để trả độ dài |

Redis tối ưu thao tác tại hai đầu danh sách. Thời gian thực thi của `LPUSH`, `RPUSH`, `LPOP` và `RPOP` với một phần tử thường xấp xỉ **O(1)**; các thao tác theo vị trí sâu, tìm giá trị hoặc lấy đoạn lớn có thể tăng theo chiều dài List hoặc số phần tử trả về. Vì vậy:

- Nếu thường xuyên chèn/xóa ở giữa hay truy cập ngẫu nhiên hàng triệu vị trí, List có thể không phải lựa chọn tối ưu.
- Nếu chỉ cần 20 hoạt động gần nhất, đừng đọc cả List dài bằng `LRANGE 0 -1`.
- Nếu cần tra cứu theo ID, dùng Hash hoặc khóa riêng làm chỉ mục phụ, với cơ chế duy trì nhất quán rõ ràng.
- Nếu cần thứ tự theo điểm/ưu tiên/thời gian sự kiện, cân nhắc Sorted Set; List tự nó không sắp xếp theo timestamp.

### 10.1. Phần tử trùng gây khó cho lệnh theo giá trị

```redis
RPUSH demo:duplicates A B A C A
LREM demo:duplicates 1 A
LRANGE demo:duplicates 0 -1
```

`LREM ... 1 A` xóa **một phần tử đầu tiên bằng A khi đi từ trái sang phải**; kết quả còn `[B, A, C, A]`. Nếu dùng `LREM ... -1 A` thì quét từ phải sang trái và xóa một phần tử phù hợp ở phía phải. `count = 0` sẽ xóa mọi phần tử khớp.

Điều này cho thấy nếu List lưu hai công việc khác nhau có cùng chuỗi nội dung, việc “ack một công việc bằng cách xóa phần tử có cùng value” có thể vô tình xóa **nhầm bản sao**. Với hàng đợi đáng tin cậy cần định danh công việc duy nhất hoặc thiết kế xử lý riêng.

## 11. Thao tác nguyên tử và kết nối thất bại

Mỗi lệnh `LPUSH`, `RPUSH`, `LPOP` hoặc `RPOP` được Redis thực thi như một thao tác lệnh nguyên tử. Ví dụ, hai consumer gửi `LPOP` gần như đồng thời không cùng lấy chính **một phần tử** từ một vị trí đã bị xóa. Nhưng một chuỗi gồm nhiều lệnh không mặc nhiên nguyên tử:

```text
Client A: LLEN queue -> 1
Client B: LPOP queue -> job-1
Client A: LPOP queue -> nil
```

`LLEN = 1` chỉ đúng tại lúc Redis xử lý phép đo. Không thể kết luận sau đó chắc chắn sẽ lấy được việc.

Khi dùng List làm hàng đợi, cần tách ít nhất ba tình huống:

1. **Lệnh chưa từng được gửi đến Redis:** ứng dụng có thể gửi lại nếu có bằng chứng chắc chắn chưa gửi.
2. **Lệnh đã có thể thực thi nhưng phản hồi bị mất:** không biết chắc `LPOP` đã xóa phần tử hay `RPUSH` đã thêm phần tử hay chưa.
3. **Lệnh thành công và client nhận phản hồi:** ứng dụng biết Redis đã xử lý lệnh trên máy chủ phản hồi, nhưng bảo đảm dữ liệu tồn tại sau restart/failover còn phụ thuộc persistence và replication.

Nếu `RPUSH queue job-1` đã thêm phần tử nhưng phản hồi mất, retry `RPUSH` có thể tạo **hai bản sao** của `job-1`. Nếu `LPOP` đã xóa việc nhưng phản hồi mất, retry `LPOP` có thể lấy **việc tiếp theo**, gây mất liên hệ giữa request và kết quả.

**Không áp dụng retry vô điều kiện cho các lệnh push/pop chỉ vì client gặp timeout.** Với dữ liệu cần chính xác, sử dụng job ID, cơ chế chống xử lý trùng, trạng thái nghiệp vụ và quy tắc khôi phục khi kết quả thao tác không rõ.

## 12. Từ hàng đợi đơn giản đến xử lý có khôi phục

Đối với queue cần tránh mất job khi consumer chết, Redis hỗ trợ di chuyển phần tử **nguyên tử giữa hai List** qua `LMOVE`; biến thể blocking là `BLMOVE` (được hỗ trợ ở các phiên bản Redis hiện đại, từ Redis 6.2).

Ý tưởng:

```mermaid
flowchart LR
    P["Producer"] -->|"RPUSH"| R["jobs:ready"]
    R -->|"LMOVE RIGHT LEFT"| W["jobs:processing"]
    W --> C["Consumer xử lý"]
    C -->|"hoàn tất: xác nhận/xóa"| X["Đã hoàn tất"]
    W -->|"khôi phục job quá hạn"| R
```

Quy trình minh họa:

```redis
RPUSH jobs:ready "job-001" "job-002"
LMOVE jobs:ready jobs:processing LEFT RIGHT
LRANGE jobs:ready 0 -1
LRANGE jobs:processing 0 -1
```

Nếu producer dùng `RPUSH` (việc cũ ở trái), `LMOVE ... LEFT RIGHT` lấy việc cũ nhất ở đầu trái của hàng đợi chờ rồi đưa vào đầu phải của danh sách đang xử lý. Redis thực hiện việc lấy và đưa sang danh sách khác trong cùng một lệnh, tránh khoảng trống có thể gây mất phần tử giữa hai lệnh pop và push rời rạc.

Khi consumer hoàn thành nghiệp vụ và có bằng chứng đáng tin cậy, nó có thể xác nhận bằng thao tác quản lý danh sách đang xử lý, chẳng hạn `LREM jobs:processing 1 "job-001"` **nếu nội dung job là định danh duy nhất**, có quy tắc quản lý cạnh tranh và không có bản sao không phân biệt được. Trong hệ thống thật, khôi phục còn cần mốc lease/timeout, trạng thái xử lý, chống trùng và cơ chế đối soát.

Chú ý:

- `LMOVE` bảo vệ bước **di chuyển hai List**; nó không làm toàn bộ công việc bên ngoài Redis trở thành một transaction.
- Nếu consumer hoàn tất tác động nghiệp vụ rồi chết trước khi xác nhận, job có thể được xử lý lại; cần idempotency.
- Nếu consumer bị treo, job nằm lại ở `jobs:processing`; cần tiến trình kiểm tra và đưa về hàng đợi một cách có kiểm soát.
- Nếu timeout xảy ra trước khi client nhận kết quả `LMOVE`, client cần đối soát trạng thái; retry bừa có thể di chuyển job tiếp theo.
- Với Redis Cluster, hai khóa của `LMOVE` phải nằm **cùng hash slot**; có thể dùng quy ước khóa như `jobs:{tenant42}:ready` và `jobs:{tenant42}:processing`.

Nếu muốn đồng thời **chờ** có job rồi di chuyển, có thể sử dụng:

```redis
BLMOVE jobs:{tenant42}:ready jobs:{tenant42}:processing LEFT RIGHT 5
```

Tham số `5` là thời gian chờ tối đa tính bằng giây. Đối với workflow cần consumer group, ID message, theo dõi pending và nhận lại thông điệp, **Redis Streams** thường cung cấp cơ chế phù hợp hơn việc tự xây hàng đợi đáng tin cậy chỉ từ List.

## 13. TTL, bộ nhớ, Redis Cluster và giới hạn mô hình

### 13.1. TTL áp dụng cho **cả List**

```redis
RPUSH demo:temporary "a" "b"
EXPIRE demo:temporary 600
TTL demo:temporary
```

Thời hạn ở đây thuộc về Redis key `demo:temporary`. Khi hết hạn, **toàn bộ List** không còn hợp lệ; Redis không tự đặt TTL 10 phút riêng cho `"a"` hoặc `"b"`.

Thêm hoặc bớt phần tử trong List còn tồn tại thường **giữ TTL** của khóa. Khi pop phần tử cuối cùng, List trở nên rỗng và khóa bị loại bỏ. Nếu chương trình cần vòng đời riêng cho từng job hoặc log entry, phải lưu timestamp/expiry trong payload và có cơ chế xử lý thích hợp, hoặc chọn cấu trúc dữ liệu khác.

### 13.2. Redis Cluster phân phối theo key

Toàn bộ một Redis List nằm dưới **một Redis key**, vì vậy List thuộc một hash slot và được phục vụ bởi node đang sở hữu slot đó. Redis Cluster không tự chia phần tử của một List đơn lẻ ra nhiều shard.

Nếu một queue có lưu lượng rất lớn, một key duy nhất có thể là điểm nóng. Có thể cần phân vùng theo tenant, nhóm công việc, hash tag hoặc thiết kế hàng đợi khác. Việc phân vùng đổi lại khiến thứ tự FIFO **toàn cục** không còn đơn giản; từng phân vùng có thể giữ thứ tự riêng của nó.

### 13.3. Hiệu năng và kích thước phần tử

Redis sử dụng tổ chức nội bộ tối ưu để thao tác ở hai đầu List; các phiên bản hiện đại sử dụng những cấu trúc như quicklist với các nút chứa dữ liệu được đóng gói. Chi tiết này có thể thay đổi theo phiên bản và cấu hình, nên ứng dụng nên dựa vào **hợp đồng lệnh và phép đo thực tế**.

Một số nguyên tắc:

- Giữ payload vừa phải; các phần tử rất lớn tăng chi phí mạng, bộ nhớ và thời gian serialize.
- Tránh đọc toàn bộ queue lớn bằng `LRANGE 0 -1` chỉ để biết có việc; `LLEN` đủ để đếm, còn `LPOP`/`BLPOP` đủ để lấy việc.
- Khi cần lịch sử giới hạn, sử dụng `LTRIM` thích hợp để không tăng bộ nhớ vô hạn.
- Đặt chính sách `maxmemory` và eviction phù hợp. Redis có thể loại bỏ khóa theo chính sách bộ nhớ, vì vậy không nên tự mặc định một queue trong Redis là nguồn dữ liệu bền vững tuyệt đối.
- Đánh giá replication/persistence, restart và failover nếu công việc không được phép mất.

## 14. Ví dụ với Java và Lettuce

Ví dụ dùng Lettuce và một Redis thử nghiệm chạy tại `localhost:6379`. Thư viện và cách quản lý connection phải được cấu hình phù hợp trong dự án thật.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

public final class RedisListDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "demo:java:list";

            redis.del(key); // Chi dung cho key demo trong moi truong thu nghiem

            Long length = redis.rpush(key, "task-1", "task-2", "task-3");
            List<String> snapshot = redis.lrange(key, 0, -1);
            String first = redis.lpop(key);
            Long remaining = redis.llen(key);

            System.out.println("Length after push: " + length); // 3
            System.out.println("Before pop: " + snapshot);      // [task-1, task-2, task-3]
            System.out.println("Popped: " + first);            // task-1
            System.out.println("Remaining: " + remaining);     // 2
        } finally {
            client.shutdown();
        }
    }
}
```

Ở đây:

1. `rpush` thêm các phần tử theo thứ tự nhập vào bên phải, thích hợp cho FIFO khi consumer dùng `lpop`.
2. `lrange(key, 0, -1)` đọc toàn List, chỉ phù hợp ví dụ nhỏ; thực tế cần giới hạn đoạn.
3. `lpop` xóa phần tử đã lấy, vì vậy kết quả `lrange` trước đó chỉ là một **snapshot tại thời điểm đọc**.
4. `llen` trả số phần tử tại thời điểm Redis xử lý lệnh, không khóa danh sách để dành việc cho thread khác.
5. Cấu hình ứng dụng thật cần xử lý timeout, reconnect, xác thực và TLS; không tạo RedisClient mới cho từng job.

### 14.1. Viết consumer cần chú ý điều gì?

Nếu dùng `BLPOP` trong Java, chương trình thường phải quản lý connection chờ riêng, thời gian timeout phù hợp và vòng đời dừng worker. Không nên gọi blocking liên tục trên một connection dùng chung để phục vụ request nhạy cảm độ trễ. Trong trường hợp Redis không trả lời hoặc kết nối ngắt, xử lý ngoại lệ mà **không kết luận lệnh pop chắc chắn chưa chạy**.

Khi job có giá trị nghiệp vụ, giữ job ID ổn định, lưu trạng thái xử lý có thể đối soát và chỉ thừa nhận “xử lý hoàn tất” khi tác động thực tế được xác nhận. Đây là điểm quan trọng hơn việc chọn một API List thuận tiện.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng `LPUSH A B C` rồi kỳ vọng `[A,B,C]` | Thứ tự bị đảo | Nhớ mỗi giá trị đi vào đầu trái; dùng `RPUSH` nếu muốn giữ thứ tự đầu vào |
| Dùng `RPUSH` và `RPOP` cho FIFO | Lấy phần tử mới nhất trước | Dùng hai đầu khác nhau: `RPUSH` + `LPOP` |
| Gọi `LPOP` chỉ để “xem” | Phần tử bị xóa | Dùng `LINDEX` hoặc `LRANGE` |
| Xem `LLEN > 0` như một bảo đảm sẽ pop được | Race condition với consumer khác | Pop và xử lý nil; dùng blocking khi cần chờ |
| Cho rằng List tự loại trùng | Hai job cùng payload vẫn được thêm hai lần | Đặt request/job ID và kiểm soát trùng ở tầng nghiệp vụ |
| Gọi `LRANGE 0 -1` cho List khổng lồ | Tốn mạng, CPU, bộ nhớ và latency | Chỉ đọc đoạn cần dùng, hoặc duyệt/thiết kế lại |
| Gán TTL cho cả List nhưng tưởng mỗi phần tử có hạn riêng | Job mới cũng mất khi key hết hạn | Thiết kế expiry cấp phần tử ở lớp nghiệp vụ/cấu trúc phù hợp |
| Retry `RPUSH` hoặc `LPOP` sau timeout không rõ kết quả | Job trùng hoặc pop nhầm job tiếp theo | Phân loại trạng thái không rõ, áp dụng idempotency/đối soát |
| Dùng `BLPOP` như một hệ thống ack | Consumer chết làm mất job khỏi queue | Dùng processing list có khôi phục hoặc Streams |
| Dùng một List duy nhất cho tải rất lớn trên Cluster | Một key tạo hotspot | Phân vùng hoặc chọn giải pháp hàng đợi phù hợp |

## 16. Bài tập thực hành

### Bài 1 — Dự đoán thứ tự push

Cho danh sách ban đầu không tồn tại:

```redis
LPUSH x A B
RPUSH x C D
LPUSH x E
LRANGE x 0 -1
```

**Đáp án:** `[E, B, A, C, D]`.

Giải thích: `LPUSH x A B` tạo `[B, A]`; `RPUSH x C D` tạo `[B, A, C, D]`; `LPUSH x E` đưa `E` lên đầu trái.

### Bài 2 — Xác định mô hình FIFO hay LIFO

Một service gọi `LPUSH jobs j1` rồi `LPUSH jobs j2`, consumer gọi `LPOP jobs`. Consumer nhận việc nào trước?

**Đáp án:** `j2`. Đây là LIFO vì thêm và lấy cùng một đầu. Nếu muốn `j1` trước, có thể thay consumer bằng `RPOP` hoặc producer bằng `RPUSH`.

### Bài 3 — Chỉ số âm và khoảng bao gồm

Giả sử `LRANGE k 0 -1` trả `[a, b, c, d, e]`. Hãy xác định:

- `LINDEX k -1`.
- `LRANGE k 1 3`.
- `LRANGE k -3 -1`.
- `LLEN k`.

**Đáp án:** `e`; `[b,c,d]`; `[c,d,e]`; `5`.

### Bài 4 — Giữ 3 mục gần nhất

Ứng dụng thêm các sự kiện `m1`, `m2`, `m3`, `m4` theo thời gian. Hãy viết các lệnh giữ tối đa ba sự kiện mới nhất với `LPUSH`.

**Đáp án tham khảo:**

```redis
LPUSH recent m1
LTRIM recent 0 2
LPUSH recent m2
LTRIM recent 0 2
LPUSH recent m3
LTRIM recent 0 2
LPUSH recent m4
LTRIM recent 0 2
LRANGE recent 0 -1
```

Kết quả là `[m4,m3,m2]`. Trong hệ thống nhiều producer, nên gom `LPUSH` và `LTRIM` theo cơ chế nguyên tử phù hợp.

### Bài 5 — Mất job sau pop

Consumer nhận `job-1` bằng `BLPOP`, rồi tiến trình chết trước khi lưu kết quả vào database. Redis còn giữ `job-1` trong List chờ không?

**Đáp án:** Không. `BLPOP` lấy và xóa phần tử. Để khôi phục, cần xử lý theo mô hình processing/ack, hoặc cân nhắc Redis Streams và consumer group.

### Bài 6 — Nhiều consumer có bảo đảm hoàn tất theo FIFO?

Consumer A pop `job-1`, consumer B pop `job-2` và B xử lý xong trước A. Điều này có vi phạm thứ tự pop của Redis không?

**Đáp án:** Không. Redis duy trì thứ tự **lấy ra khỏi List**; thời điểm hoàn tất nghiệp vụ nằm bên ngoài thao tác pop và có thể khác nhau. Muốn kết quả hoàn tất theo thứ tự cần một cơ chế điều phối khác.

### Bài 7 — TTL của List

Sau khi `RPUSH q A` và `EXPIRE q 60`, ứng dụng `RPUSH q B` ở giây thứ 30. Phần tử B có thêm 60 giây TTL riêng không?

**Đáp án:** Không. TTL thuộc khóa `q`, không thuộc phần tử. Thông thường `RPUSH` không gia hạn TTL, nên cả List hết hạn tại thời điểm đã đặt ban đầu nếu không có lệnh đổi hạn khác.

## 17. Checklist trước khi dùng Redis List

- [ ] Đã xác định rõ bên trái và bên phải, quy ước producer/consumer, FIFO hay LIFO.
- [ ] Không nhầm `LPUSH` nhiều giá trị với thứ tự thêm bằng `RPUSH`.
- [ ] Đã phân biệt thao tác đọc (`LINDEX`, `LRANGE`, `LLEN`) với thao tác lấy và xóa (`LPOP`, `RPOP`).
- [ ] Đã hiểu chỉ số âm và `stop` của `LRANGE` là **bao gồm**.
- [ ] Đã xác định List cho phép phần tử trùng; có job ID khi cần nhận diện công việc.
- [ ] Đã giới hạn kích thước List hoặc có chính sách dọn phù hợp.
- [ ] Không dùng `LLEN` rồi tự giả định phần tử sẽ còn trong các lệnh tiếp theo.
- [ ] Với queue, đã xem xét khác biệt giữa polling, blocking và bảo đảm xử lý có xác nhận.
- [ ] Đã xét tác động của timeout, retry, restart và failover đối với lệnh push/pop.
- [ ] Đã hiểu TTL ở cấp **toàn List**, giới hạn một key/slot trong Redis Cluster và nguy cơ hotspot.
- [ ] Nếu cần consumer group hoặc theo dõi pending message, đã đánh giá Redis Streams trước khi tự xây thêm logic.

**Ghi nhớ:** Redis List là **một dãy có thứ tự, cho phép trùng lặp và thao tác nhanh ở hai đầu**. `LPUSH`/`RPUSH` quyết định đầu thêm phần tử; `LPOP`/`RPOP` quyết định đầu lấy ra. Từ bốn lệnh này có thể xây stack, queue và deque đơn giản. Khi mở rộng thành hệ thống xử lý công việc thực tế, cần thiết kế riêng tính bền vững, chống trùng, khôi phục lỗi và điều phối nhiều consumer.
