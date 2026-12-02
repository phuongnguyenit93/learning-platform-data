# Hàng đợi, hàng đợi hai đầu và bộ đệm vòng

Khi một nền tảng học tập nhận yêu cầu chấm bài, xử lý các sự kiện tiến độ hoặc gửi thông báo, thứ tự xử lý và mức sử dụng bộ nhớ đều quan trọng. Hệ thống cần biết **yêu cầu nào vào trước**, có được thêm/xóa ở cả hai đầu hay không, và điều gì xảy ra khi yêu cầu đến nhanh hơn tốc độ xử lý. Ba khái niệm liên quan trực tiếp là **hàng đợi** (*queue*), **hàng đợi hai đầu** (*deque*) và **bộ đệm vòng** (*circular buffer / ring buffer*).

Hàng đợi là một **kiểu dữ liệu trừu tượng** mô tả quy tắc vào–ra. Deque mở rộng khả năng thao tác sang cả hai đầu. Bộ đệm vòng là một **cách tổ chức lưu trữ có dung lượng cố định**, thường dùng để hiện thực hàng đợi hoặc deque mà không phải dời các phần tử sau mỗi lần lấy ra. Chúng liên quan chặt chẽ nhưng **không đồng nghĩa**.

Bài thuộc chương **Cấu trúc dữ liệu** của **COMPUTER_SCIENCE_FUNDAMENTALS**, chương trình xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời kết nối kiến thức với hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu chính xác quy tắc **FIFO**, các thao tác `enqueue`, `dequeue`, `peek` và điều kiện đầy/rỗng.
2. Phân biệt **queue** với **stack** (LIFO), **deque** và **priority queue**.
3. Giải thích vì sao `list.pop(0)` trong Python có thể tốn `O(n)`, còn `collections.deque.popleft()` có chi phí `O(1)` ở hai đầu.
4. Mô phỏng **bộ đệm vòng** bằng các chỉ số `head`, `tail`, `size`, `capacity` và công thức modulo.
5. Cài đặt một hàng đợi vòng **không ghi đè khi đầy**, xử lý cả giá trị `None` như dữ liệu hợp lệ và bảo toàn thứ tự FIFO.
6. So sánh các chính sách khi đầy: **từ chối**, **chờ**, **bỏ phần tử mới**, **bỏ phần tử cũ nhất** và **mở rộng dung lượng**.
7. Vận dụng queue trong **BFS**, luồng **producer–consumer**, xử lý sự kiện, mạng và ghi log.
8. Thiết kế kiểm thử dựa trên bất biến, phân tích thời gian, bộ nhớ và giới hạn của từng cách hiện thực.

## 2. Hàng đợi: quy tắc FIFO

Một **queue** là cấu trúc dữ liệu trừu tượng hỗ trợ thêm phần tử vào **cuối hàng** (*rear/tail*) và lấy phần tử ra ở **đầu hàng** (*front/head*). Phần tử vào trước được lấy ra trước: **FIFO — First In, First Out**.

Ví dụ có ba yêu cầu:

```text
Thứ tự đến:    A, rồi B, rồi C

Đầu (front)                    Cuối (rear)
    ↓                              ↓
  [ A ]  [ B ]  [ C ]
    ↑
  dequeue lấy A trước

Sau dequeue:   [ B ] [ C ]
```

Nếu không có thao tác ưu tiên, hủy bỏ hoặc thay đổi thứ tự, queue trả `A` rồi `B` rồi `C`. “FIFO” mô tả **thứ tự tương đối của phần tử còn ở trong hàng**, không mặc nhiên hứa thời gian hoàn thành công việc: một tác vụ đến trước có thể chạy lâu hơn tác vụ đến sau nếu hệ thống thực thi song song.

### 2.1. Các thao tác chuẩn

| Thao tác | Ý nghĩa | Trạng thái thay đổi? |
| --- | --- | --- |
| `enqueue(x)` | Thêm x vào cuối hàng | Có |
| `dequeue()` | Lấy **và loại bỏ** phần tử đầu | Có |
| `peek()/front()` | Xem phần tử đầu nhưng không loại bỏ | Không |
| `is_empty()` | Hàng có rỗng không? | Không |
| `size()/len()` | Số phần tử đang chứa | Không |
| `is_full()` | Hàng có đầy không? | Không, chỉ có ý nghĩa khi có giới hạn |

**Hợp đồng lỗi** phải được xác định: gọi `dequeue` hoặc `peek` khi rỗng thì ném ngoại lệ, trả một giá trị đặc biệt hay chờ? `enqueue` khi đầy thì từ chối, chờ hay ghi đè? Không có một cách xử lý duy nhất cho mọi ứng dụng.

### 2.2. FIFO khác LIFO

**Stack** dùng **LIFO — Last In, First Out**. Nếu thêm A, B, C:

| Cấu trúc | Thứ tự lấy ra | Nguyên tắc |
| --- | --- | --- |
| Queue | A, B, C | Vào trước, ra trước |
| Stack | C, B, A | Vào sau, ra trước |

Một stack thường được hiện thực bằng `append` và `pop` cùng một đầu. Queue cần lấy ở đầu đối diện với chỗ thêm, hoặc có cơ chế lưu trữ để không phải dời phần tử.

## 3. Từ mô tả nghiệp vụ đến hợp đồng dữ liệu

Giả sử dịch vụ nhận các yêu cầu:

```text
request-101: chấm bài học viên A
request-102: chấm bài học viên B
request-103: chấm bài học viên C
```

Với một **worker duy nhất** xử lý tuần tự, queue FIFO cho trình tự lấy công việc 101 → 102 → 103. Nhưng cần phân biệt:

- **Thời điểm nhận**: khi yêu cầu được chấp nhận và thêm vào hàng.
- **Thời điểm lấy**: khi worker thực hiện `dequeue`.
- **Thời điểm hoàn thành**: sau khi công việc xử lý xong.

Ở hệ thống **nhiều worker**, thứ tự lấy công việc không nhất thiết trùng thứ tự hoàn thành. Một queue trong bộ nhớ cũng không tự có cơ chế **lưu bền vững**, **thử lại sau lỗi**, **acknowledgement** hay **giao nhận đúng một lần**. Những khả năng đó thuộc thiết kế hệ thống xử lý công việc, không phải định nghĩa toán học của queue.

### 3.1. Tiền điều kiện, hậu điều kiện

Xem nội dung queue là dãy `Q = [q₀,q₁,...,qₖ₋₁]` theo thứ tự từ đầu đến cuối.

```text
enqueue(x):
    Trước: Q; còn khả năng nhận nếu queue có giới hạn.
    Sau:  Q' = Q nối thêm [x].

dequeue():
    Trước: Q không rỗng.
    Kết quả: trả q₀.
    Sau:  Q' = [q₁, ..., qₖ₋₁].

peek():
    Trước: Q không rỗng.
    Kết quả: trả q₀.
    Sau:  Q không đổi.
```

Diễn giải này giúp **chứng minh tính đúng** độc lập với việc dùng mảng, danh sách liên kết, deque hay bộ đệm vòng để lưu thực tế.

## 4. Deque: hàng đợi hai đầu

**Deque** (đọc gần như “deck”, từ *double-ended queue*) hỗ trợ **thêm và lấy ở cả hai đầu**.

```text
appendleft(x) ← [ A ] [ B ] [ C ] → append(x)
 popleft()   ← [ A ] [ B ] [ C ] → pop()
                Đầu trái      Đầu phải
```

Các thao tác thường gặp:

| Thao tác deque | Kết quả |
| --- | --- |
| `append(x)` | Thêm x bên phải |
| `appendleft(x)` | Thêm x bên trái |
| `pop()` | Lấy và xóa phần tử bên phải |
| `popleft()` | Lấy và xóa phần tử bên trái |
| `d[0]` | Xem phần tử ngoài cùng bên trái |
| `d[-1]` | Xem phần tử ngoài cùng bên phải |

Deque có thể hoạt động như:

- **Queue FIFO**: `append` bên phải, `popleft` bên trái.
- **Stack LIFO**: `append` và `pop` cùng bên phải.
- **Cấu trúc hai đầu thực sự**: một thuật toán có thể chọn thêm/lấy từ cả hai phía.

Deques thường được dùng cho **cửa sổ trượt**, một số thuật toán tìm kiếm đồ thị và bài toán cần thao tác ở cả hai biên. Chúng **không** là priority queue: deque không tự chọn phần tử có mức ưu tiên cao nhất.

### 4.1. Minh họa

```text
Ban đầu:                 []
append("A"):             [A]
append("B"):             [A, B]
appendleft("X"):         [X, A, B]
pop() trả "B":           [X, A]
popleft() trả "X":       [A]
```

Thứ tự phản ánh **những đầu mà thao tác tác động**, không còn là FIFO thuần túy nếu có `appendleft` hoặc `pop`.

## 5. Python: chọn `list` hay `collections.deque`?

### 5.1. Vì sao `list.pop(0)` không phù hợp cho queue lớn?

Một `list` Python lưu các tham chiếu phần tử theo mảng động. Lấy ở cuối bằng `pop()` thường là `O(1)`, nhưng lấy phần tử ở chỉ số 0:

```python
queue = ["A", "B", "C"]
first = queue.pop(0)

assert first == "A"
assert queue == ["B", "C"]
```

Các phần tử phía sau phải được dời vị trí trong cách hiện thực mảng liên tiếp, khiến `pop(0)` có chi phí `O(n)` theo số phần tử còn lại.

Nếu lấy n phần tử bằng `pop(0)` liên tục từ một danh sách ban đầu dài n, tổng công việc dịch chuyển có thể là:

```text
(n - 1) + (n - 2) + ... + 1 = Θ(n²).
```

Điều đó không có nghĩa `list` luôn chậm: `list` phù hợp với **truy cập chỉ số**, duyệt tuyến tính, `append` và `pop` ở cuối.

### 5.2. `collections.deque` cho hàng đợi FIFO

```python
from collections import deque

waiting = deque(["request-101", "request-102"])
waiting.append("request-103")

assert waiting[0] == "request-101"   # Peek đầu trái.
assert waiting.popleft() == "request-101"
assert waiting.popleft() == "request-102"
assert list(waiting) == ["request-103"]

waiting.appendleft("urgent")        # Deque cho phép dùng đầu trái.
assert list(waiting) == ["urgent", "request-103"]
assert waiting.pop() == "request-103"
assert list(waiting) == ["urgent"]
```

Trong Python, `collections.deque` được thiết kế để **thêm/xóa ở cả hai đầu với chi phí `O(1)`** theo mô hình thao tác thông thường. Truy cập chỉ số **gần giữa deque** không được bảo đảm `O(1)` như list; tài liệu Python ghi nhận truy cập ở hai đầu nhanh, còn gần giữa có thể `O(n)`.

**Không dùng `deque` chỉ vì tên gọi.** Nếu yêu cầu thao tác chính là truy cập ngẫu nhiên theo chỉ số ở giữa, một danh sách hoặc cấu trúc khác có thể phù hợp hơn.

### 5.3. Bảng độ phức tạp

| Thao tác | `list` | `collections.deque` |
| --- | --- | --- |
| Thêm cuối (`append`) | `O(1)` khấu hao | `O(1)` |
| Xóa cuối (`pop`) | `O(1)` | `O(1)` |
| Thêm đầu | `O(n)` với `insert(0,x)` | `O(1)` với `appendleft` |
| Xóa đầu | `O(n)` với `pop(0)` | `O(1)` với `popleft` |
| Truy cập phần tử giữa bằng chỉ số | `O(1)` | Có thể `O(n)` |
| Lấy số phần tử (`len`) | `O(1)` | `O(1)` |

Các chi phí trên xét thao tác cấu trúc dữ liệu trong bộ nhớ, không tính xử lý nặng của từng đối tượng hoặc các khóa đồng bộ bổ sung do ứng dụng tự cài đặt.

## 6. Deque có giới hạn: `maxlen` và chính sách ghi đè

Python cho phép tạo deque có **độ dài tối đa**:

```python
from collections import deque

recent = deque(maxlen=3)
recent.append("event-A")
recent.append("event-B")
recent.append("event-C")
recent.append("event-D")

assert list(recent) == ["event-B", "event-C", "event-D"]
```

Khi deque giới hạn **đã đầy**, `append` tự **bỏ phần tử ở phía đối diện** (bỏ phần tử trái cũ nhất) để nhường chỗ cho phần tử mới. Tương tự, `appendleft` vào deque đầy sẽ bỏ phần tử bên phải.

Đây là một **chính sách giữ các phần tử gần đây nhất**, thường hữu ích cho lịch sử ngắn hoặc cửa sổ giám sát. Nhưng nếu deque chứa **yêu cầu thanh toán chưa xử lý**, tự bỏ phần tử cũ nhất có thể gây mất dữ liệu nghiêm trọng.

### 6.1. `maxlen` không phải hàng chờ có backpressure

- `deque(maxlen=3).append(x)` **không chờ** chỗ trống; nó có thể loại phần tử cũ.
- Một hàng đợi công việc kiểu `queue.Queue(maxsize=3)` có thể **chặn người sản xuất** khi đầy, hoặc báo lỗi nếu dùng thao tác không chờ.
- Các lớp có tên “queue” khác nhau **không** mặc nhiên dùng cùng chính sách khi đầy.

Vì vậy, **dung lượng tối đa** và **điều gì xảy ra lúc đầy** là hai phần riêng của hợp đồng dữ liệu.

## 7. Bộ đệm vòng: lưu trữ cố định, chỉ số quay về đầu

**Circular buffer** (*bộ đệm vòng*, còn gọi *ring buffer*) sử dụng một vùng chứa có **C vị trí cố định**. Khi chỉ số đạt cuối vùng, nó **quay lại vị trí 0** thay vì cần dời dữ liệu sang đầu.

Một mô hình queue vòng phổ biến duy trì:

- `capacity = C`: số ô tối đa, `C ≥ 1`.
- `head`: **vị trí của phần tử tiếp theo sẽ được lấy ra**.
- `tail`: **vị trí trống kế tiếp để ghi phần tử mới**.
- `size`: số phần tử hiện có, trong khoảng `0..C`.
- `buffer`: mảng có C ô lưu dữ liệu hoặc dấu ô trống.

Chúng ta sẽ dùng **quy ước head đọc, tail ghi, size phân biệt đầy/rỗng** xuyên suốt bài. Tài liệu khác có thể quy ước `tail` chỉ **phần tử cuối đã ghi**; không có gì sai nếu nhất quán, nhưng **không được trộn hai quy ước** trong một thuật toán.

### 7.1. Modulo giúp chỉ số quay vòng

Với chỉ số trong `0..C-1`:

```text
next(i) = (i + 1) % C

Ví dụ C = 5:
next(0)=1, next(1)=2, next(2)=3,
next(3)=4, next(4)=0.
```

Dấu `%` ở đây là **phần dư của phép chia**. Chỉ số không bao giờ tăng mãi; nó tái sử dụng các ô sau khi phần tử cũ được lấy ra.

### 7.2. Hai thao tác trên vòng

Khi **thêm x**, nếu `size < C`:

```text
buffer[tail] = x
tail = (tail + 1) % C
size = size + 1
```

Khi **lấy phần tử**, nếu `size > 0`:

```text
x = buffer[head]
buffer[head] = EMPTY       (giải phóng tham chiếu nếu cần)
head = (head + 1) % C
size = size - 1
trả x
```

Nếu đầy, ví dụ này **không ghi đè**: thao tác thêm phải thất bại hoặc chờ theo chính sách đã chọn. Nếu rỗng, thao tác lấy cũng không được đọc dữ liệu cũ.

## 8. Mô phỏng chi tiết bộ đệm vòng có dung lượng 5

Cho `C=5`, các ô vật lý có chỉ số `0,1,2,3,4`. Dấu `·` là ô trống; danh sách logic được đọc từ `head` theo thứ tự FIFO.

| Thao tác | Nội dung vật lý [0,1,2,3,4] | head | tail | size | Thứ tự FIFO logic |
| --- | --- | ---: | ---: | ---: | --- |
| Ban đầu | `[·,·,·,·,·]` | 0 | 0 | 0 | `[]` |
| Thêm A | `[A,·,·,·,·]` | 0 | 1 | 1 | `[A]` |
| Thêm B | `[A,B,·,·,·]` | 0 | 2 | 2 | `[A,B]` |
| Thêm C | `[A,B,C,·,·]` | 0 | 3 | 3 | `[A,B,C]` |
| Lấy A | `[·,B,C,·,·]` | 1 | 3 | 2 | `[B,C]` |
| Thêm D | `[·,B,C,D,·]` | 1 | 4 | 3 | `[B,C,D]` |
| Thêm E | `[·,B,C,D,E]` | 1 | 0 | 4 | `[B,C,D,E]` |
| Thêm F | `[F,B,C,D,E]` | 1 | 1 | 5 | `[B,C,D,E,F]` |
| Lấy B | `[F,·,C,D,E]` | 2 | 1 | 4 | `[C,D,E,F]` |
| Thêm G | `[F,G,C,D,E]` | 2 | 2 | 5 | `[C,D,E,F,G]` |

Ở trạng thái đầy, `head == tail`; ở trạng thái rỗng, `head == tail` **cũng đúng**. Vì vậy **chỉ nhìn hai chỉ số không đủ phân biệt đầy và rỗng** theo quy ước dùng cả C ô.

**Chốt ý:** Hàng FIFO đọc theo thứ tự **logic** từ head, **không** nhất thiết theo thứ tự chỉ số tăng từ 0. Ở dòng cuối, nội dung vật lý là `[F,G,C,D,E]` nhưng thứ tự logic đúng là `[C,D,E,F,G]`.

### 8.1. Sơ đồ vòng trực quan

```text
C = 5, trạng thái sau khi thêm F:

        ô 0: F
    ô 4: E   ô 1: B  ← head = 1 (đọc B tiếp)
    ô 3: D   ô 2: C

tail = 1 (vị trí sẽ ghi tiếp nếu có chỗ)
size = 5 (đầy)

Thứ tự đọc: B → C → D → E → F.
```

Ta có thể nhận thấy cùng một chỉ số vật lý sẽ được tái sử dụng nhiều lần, nhưng phần tử chưa lấy **không bị ghi đè** khi chế độ đã chọn là “từ chối khi đầy”.

## 9. Bất biến của queue vòng và chứng minh ngắn

Với bộ đệm vòng có C ô và biến `size`:

1. `C ≥ 1`.
2. `0 ≤ head < C` và `0 ≤ tail < C`.
3. `0 ≤ size ≤ C`.
4. `tail ≡ (head + size) mod C`.
5. Các phần tử logic của queue nằm lần lượt tại `buffer[(head+i) % C]` với `i=0..size-1`.
6. Nếu dùng dấu `EMPTY`, các ô đã lấy có thể được dọn để **không giữ tham chiếu đến đối tượng cũ**.

### 9.1. Vì sao `tail ≡ head + size`?

Ban đầu `head=tail=0` và `size=0`, nên quan hệ đúng. Giả sử quan hệ đúng ở một trạng thái hợp lệ.

**Enqueue khi chưa đầy:** `head` không đổi, `tail` tăng một vị trí theo modulo và `size` tăng 1:

```text
tail' ≡ tail + 1
      ≡ head + size + 1
      ≡ head' + size'      (mod C).
```

**Dequeue khi chưa rỗng:** `tail` không đổi, `head` tăng 1 và `size` giảm 1:

```text
head' + size'
≡ (head + 1) + (size - 1)
≡ head + size
≡ tail'                  (mod C).
```

Quan hệ được bảo toàn sau cả hai thao tác. Đây là một ví dụ **bất biến chương trình** hỗ trợ kiểm thử và chứng minh tính đúng của cấu trúc dữ liệu.

### 9.2. Vì sao FIFO được giữ?

Enqueue ghi tại đúng vị trí **sau `size` phần tử đang có**, nên không thay đổi thứ tự các phần tử cũ. Dequeue lấy tại `head`, tức phần tử **đầu tiên của dãy logic**, rồi chuyển head sang phần tử kế tiếp. Theo quy nạp theo số thao tác hợp lệ, thứ tự được bảo toàn.

### 9.3. Hai chiến lược phân biệt đầy/rỗng

| Chiến lược | Cách phân biệt | Dung lượng sử dụng được |
| --- | --- | --- |
| **Có biến `size`** | Rỗng khi `size=0`; đầy khi `size=C` | C ô |
| **Chừa một ô trống** | Rỗng khi `head=tail`; đầy khi `next(tail)=head` | C−1 ô |

Nếu dùng phương án **chừa một ô**, vùng lưu trữ dài C chỉ chứa tối đa `C-1` phần tử. Không được lập trình kiểm tra “đầy” theo phương án chừa ô nhưng lại quảng cáo sức chứa C.

Một số hệ thống sử dụng **bộ đếm chỉ số tăng không giới hạn về mặt logic** và lấy modulo chỉ khi truy cập mảng; các cách đó có những yêu cầu riêng về tràn bộ đếm, đồng thời và tính nhất quán của lần đọc.

## 10. Cài đặt Python: queue vòng có dung lượng cố định

Ví dụ dưới đây có hợp đồng:

- `capacity` là số nguyên dương.
- `enqueue` vào queue đầy → ném `OverflowError`, **không mất phần tử cũ**.
- `dequeue` hoặc `peek` khi rỗng → ném `IndexError`.
- `None` là **dữ liệu hợp lệ**, vì ô trống dùng một sentinel riêng.
- Thao tác thêm/lấy/xem đầu có thời gian `O(1)` trong mô hình thao tác bộ nhớ thông thường.
- Lớp này **không tự đồng bộ giữa các luồng**; không dùng trực tiếp làm hàng đợi liên luồng nếu thiếu cơ chế phù hợp.

```python
from __future__ import annotations

from typing import Generic, TypeVar, cast

T = TypeVar("T")
_EMPTY = object()  # Sentinel riêng, không nhầm với None.


class CircularQueue(Generic[T]):
    def __init__(self, capacity: int) -> None:
        if (
            isinstance(capacity, bool)
            or not isinstance(capacity, int)
            or capacity <= 0
        ):
            raise ValueError("capacity phải là số nguyên dương")

        self._capacity = capacity
        self._buffer: list[object] = [_EMPTY] * capacity
        self._head = 0       # Vị trí sẽ đọc tiếp.
        self._tail = 0       # Vị trí sẽ ghi tiếp.
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self._size == 0

    def is_full(self) -> bool:
        return self._size == self._capacity

    def enqueue(self, item: T) -> None:
        if self.is_full():
            raise OverflowError("Queue đã đầy")

        self._buffer[self._tail] = item
        self._tail = (self._tail + 1) % self._capacity
        self._size += 1

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("Không thể peek queue rỗng")
        return cast(T, self._buffer[self._head])

    def dequeue(self) -> T:
        if self.is_empty():
            raise IndexError("Không thể dequeue queue rỗng")

        item = cast(T, self._buffer[self._head])
        self._buffer[self._head] = _EMPTY
        self._head = (self._head + 1) % self._capacity
        self._size -= 1
        return item

    def snapshot(self) -> list[T]:
        """Danh sách phần tử theo thứ tự logic; chi phí O(size)."""
        return [
            cast(T, self._buffer[(self._head + i) % self._capacity])
            for i in range(self._size)
        ]


q: CircularQueue[str | None] = CircularQueue(3)
assert q.is_empty()

q.enqueue("A")
q.enqueue(None)
q.enqueue("C")
assert q.is_full()
assert len(q) == 3
assert q.snapshot() == ["A", None, "C"]

assert q.peek() == "A"
assert q.dequeue() == "A"
q.enqueue("D")  # Ghi vòng lại ô đầu.
assert q.snapshot() == [None, "C", "D"]

assert q.dequeue() is None
assert q.dequeue() == "C"
assert q.dequeue() == "D"
assert q.is_empty()
```

**Lưu ý cách dùng `cast`:** `cast` chỉ giúp bộ kiểm tra kiểu tĩnh hiểu rằng một ô đang có phần tử mang kiểu T. Nó **không** thực hiện kiểm tra kiểu lúc chạy. Tính an toàn dựa trên bất biến: `peek` và `dequeue` chỉ đọc những ô logic đang chứa dữ liệu.

### 10.1. Tại sao cần dọn ô sau khi lấy?

Trong Python, giữ một tham chiếu trong `_buffer` có thể khiến đối tượng lớn **chưa được giải phóng**, ngay cả khi đã giảm `size`. Dòng `self._buffer[self._head] = _EMPTY` bỏ tham chiếu còn lưu trong ô. Đây là quản lý vòng đời đối tượng, không thay đổi thứ tự FIFO.

Nếu một hệ thống cần **xóa an toàn dữ liệu nhạy cảm khỏi bộ nhớ**, chỉ thay tham chiếu bằng sentinel **không bảo đảm xóa sạch nội dung cũ** ở mọi tầng cấp phát bộ nhớ; cần cơ chế xử lý bí mật chuyên dụng.

### 10.2. Các phép thử biên nên thực hiện

```python
def raises_error(action, expected_type: type[Exception]) -> bool:
    try:
        action()
    except expected_type:
        return True
    return False


one: CircularQueue[int] = CircularQueue(1)
assert raises_error(one.dequeue, IndexError)
assert raises_error(one.peek, IndexError)

one.enqueue(7)
assert one.is_full()
assert raises_error(lambda: one.enqueue(8), OverflowError)
assert one.snapshot() == [7]    # Enqueue thất bại không ghi đè.
assert one.dequeue() == 7

one.enqueue(9)
assert one.peek() == 9
assert one.dequeue() == 9
assert one.is_empty()

assert raises_error(lambda: CircularQueue(0), ValueError)
assert raises_error(lambda: CircularQueue(True), ValueError)
```

Kiểm thử này xác nhận sức chứa 1, rỗng, đầy và khả năng **tái sử dụng ô**. Trường hợp sức chứa 1 đặc biệt hữu ích: chỉ sau một thao tác thêm hoặc lấy, cả head và tail có thể cùng chỉ về 0 nhưng `size` mới quyết định trạng thái.

## 11. Deque vòng: mở rộng thao tác sang hai đầu

Một bộ đệm vòng cũng có thể hiện thực **deque giới hạn dung lượng**. Chọn quy ước lưu `head` và `size`, còn vị trí ghi cuối suy ra bằng `(head+size) mod C`.

Các phép biến đổi:

| Thao tác | Vị trí đọc/ghi | Cách cập nhật |
| --- | --- | --- |
| `push_back(x)` | `(head+size) % C` | Ghi x; tăng size |
| `push_front(x)` | `(head-1) % C` | Giảm head; ghi x; tăng size |
| `pop_front()` | `head` | Đọc/xóa; tăng head; giảm size |
| `pop_back()` | `(head+size-1) % C` | Đọc/xóa; giảm size |

Tất cả thao tác này có thể đạt **`O(1)`** với vùng chứa cố định và kiểm tra đầy/rỗng phù hợp. Nếu `size=C`, phải áp dụng chính sách đầy trước khi thêm; nếu `size=0`, phải từ chối lấy.

### 11.1. Ví dụ bằng `collections.deque`

```python
from collections import deque

d = deque(["B", "C"])
d.appendleft("A")
d.append("D")

assert list(d) == ["A", "B", "C", "D"]
assert d.pop() == "D"
assert d.popleft() == "A"
assert list(d) == ["B", "C"]
```

Đoạn mã dùng deque thư viện cho dễ quan sát API. Nó **không** chứng minh `collections.deque` được hiện thực bằng một mảng vòng đơn nhất; đây chỉ là một cấu trúc **có giao diện thao tác hai đầu**. Cách bố trí bộ nhớ bên trong thuộc chi tiết hiện thực của runtime.

### 11.2. Khi nào dùng deque thay vì queue?

Nếu bài toán chỉ cần FIFO, giao diện queue hẹp hơn thường giúp giảm khả năng gọi sai thao tác. Nếu cần chủ động thêm/lấy ở hai phía, chọn deque:

- Xử lý **cửa sổ trượt**.
- Thuật toán duy trì dãy ứng viên theo thứ tự có lợi.
- Bài toán **0–1 BFS**, đẩy trạng thái cạnh trọng số 0 sang đầu và trọng số 1 sang cuối theo quy tắc thuật toán.
- Lưu lịch sử hoạt động ngắn với `maxlen` và chấp nhận tự bỏ phần tử cũ.

Không dùng deque như một priority queue tổng quát: khi có nhiều mức ưu tiên và phải chọn phần tử ưu tiên lớn/nhỏ nhất, có thể cần **heap** hoặc một cấu trúc chuyên biệt.

## 12. Chính sách khi hàng đợi đầy: một quyết định nghiệp vụ

Với dung lượng cố định C, **đầy** là tình huống bình thường khi tốc độ thêm cao hơn tốc độ lấy. Cách xử lý có thể quan trọng hơn bản thân công thức modulo.

| Chính sách | Khi đầy | Ưu điểm | Rủi ro / tình huống phù hợp |
| --- | --- | --- | --- |
| **Reject / fail fast** | Từ chối phần tử mới, báo lỗi | Không mất phần tử đã nhận; dễ quan sát lỗi | Người gọi phải xử lý retry hoặc thất bại |
| **Block / wait** | Chờ có chỗ trống | Tạo **backpressure**, tránh tăng bộ nhớ vô hạn | Có thể tăng độ trễ hoặc tạo bế tắc nếu thiết kế kém |
| **Drop newest** | Bỏ phần tử mới | Giữ dữ liệu cũ chưa xử lý | Mất sự kiện mới, cần đo lường số sự kiện bị bỏ |
| **Drop oldest / overwrite** | Bỏ phần tử cũ nhất để giữ mới | Hợp với telemetry, “N sự kiện gần nhất” | Mất dữ liệu cũ, không phù hợp tác vụ phải xử lý đủ |
| **Grow capacity** | Tăng vùng chứa | Ít từ chối ở đỉnh tải ngắn | Bộ nhớ có thể tăng không giới hạn nếu không đặt ngưỡng |

### 12.1. Ví dụ khác nhau về yêu cầu

- **Nhật ký 100 cảnh báo gần nhất trên giao diện**: ghi đè cái cũ nhất có thể là đúng mong muốn.
- **Đơn hàng hoặc giao dịch thanh toán**: không được âm thầm xóa giao dịch chưa xử lý; cần cơ chế giao nhận, lưu bền vững và xử lý tải.
- **Khung hình video thời gian thực**: đôi khi bỏ khung cũ giúp giảm độ trễ hơn là xử lý một hàng tồn rất dài.
- **Yêu cầu chấm bài**: có thể từ chối nhận thêm kèm thông báo hoặc đưa vào hàng chờ bền vững; việc chọn chính sách phụ thuộc SLA và nghiệp vụ.

**Không có “bộ đệm vòng tự động ghi đè” như một định nghĩa bắt buộc.** Bộ đệm vòng mô tả **cách bố trí ô**, còn việc ghi đè hay từ chối là **chính sách của thao tác**.

### 12.2. Backpressure là gì?

**Backpressure** là cơ chế để bên tiêu thụ chậm làm bên sản xuất **giảm hoặc tạm dừng tốc độ đẩy** thay vì để số lượng công việc chờ tăng vô hạn.

Một hàng có giới hạn C và `put` có thể chờ khi đầy tạo điều kiện cho backpressure cục bộ. Tuy nhiên, nếu người gọi cứ tạo hàng nghìn tác vụ bất đồng bộ đang chờ `put` mà không có giới hạn, bộ nhớ vẫn có thể tăng ở **những tác vụ chờ bên ngoài hàng đợi**. Thiết kế giới hạn phải xét **toàn chuỗi** sản xuất–xếp hàng–xử lý.

## 13. Queue và thuật toán BFS trên đồ thị

**Breadth-First Search (BFS)** sử dụng queue để duyệt các đỉnh theo số cạnh tăng dần từ điểm xuất phát, khi mỗi cạnh có chi phí như nhau.

Xét đồ thị vô hướng với các cạnh `A–B`, `A–C`, `B–D`, `C–E`:

```mermaid
graph TD
    A((A)) --- B((B))
    A --- C((C))
    B --- D((D))
    C --- E((E))
```

Nếu duyệt hàng xóm theo thứ tự ghi ở ví dụ:

| Bước | Lấy khỏi queue | Thêm hàng xóm chưa thăm | Queue sau bước |
| --- | --- | --- | --- |
| Khởi tạo | — | A | `[A]` |
| 1 | A | B, C | `[B,C]` |
| 2 | B | D | `[C,D]` |
| 3 | C | E | `[D,E]` |
| 4 | D | Không | `[E]` |
| 5 | E | Không | `[]` |

Thứ tự duyệt là `A,B,C,D,E`. Các đỉnh được phát hiện theo **lớp khoảng cách**: A ở lớp 0; B,C ở lớp 1; D,E ở lớp 2.

### 13.1. Cài đặt Python

```python
from collections import deque

graph: dict[str, tuple[str, ...]] = {
    "A": ("B", "C"),
    "B": ("A", "D"),
    "C": ("A", "E"),
    "D": ("B",),
    "E": ("C",),
}


def bfs_order(
    adjacency: dict[str, tuple[str, ...]],
    source: str,
) -> list[str]:
    if source not in adjacency:
        raise ValueError("source không có trong đồ thị")

    visited = {source}
    waiting = deque([source])
    order: list[str] = []

    while waiting:
        node = waiting.popleft()
        order.append(node)
        for neighbor in adjacency[node]:
            if neighbor not in visited:
                visited.add(neighbor)  # Đánh dấu lúc enqueue.
                waiting.append(neighbor)
    return order


assert bfs_order(graph, "A") == ["A", "B", "C", "D", "E"]
```

**Vì sao cần queue FIFO?** Những đỉnh được phát hiện ở lớp k được đưa vào hàng trước các đỉnh lớp k+1, nên BFS xử lý theo lớp. Nếu thay `popleft` bằng `pop` ở cùng đầu với `append`, thứ tự sẽ giống cơ chế stack và có thể trở thành DFS, không còn bảo đảm đường ngắn nhất theo số cạnh.

### 13.2. Độ phức tạp BFS

Với **danh sách kề** và đánh dấu mỗi đỉnh khi enqueue, một đỉnh được đưa vào queue nhiều nhất một lần; mỗi cạnh được xét số lần tỉ lệ hằng số. Thời gian là **`O(|V|+|E|)`**, bộ nhớ cho `visited`, `waiting` và kết quả có chặn `O(|V|)`.

Nếu dùng `list.pop(0)`, riêng thao tác dịch chuyển queue có thể phát sinh chi phí đáng kể. Với `deque.popleft()`, thao tác lấy đầu không yêu cầu dịch chuyển một mảng dài.

## 14. Producer–consumer: hàng đợi giữa người tạo và người xử lý

Mô hình **producer–consumer** có một hoặc nhiều thành phần tạo công việc (*producer*) và một hoặc nhiều thành phần xử lý (*consumer*).

```mermaid
flowchart LR
    P1["Producer A"] --> Q["Queue giới hạn C"]
    P2["Producer B"] --> Q
    Q --> W1["Consumer 1"]
    Q --> W2["Consumer 2"]
```

Queue giảm sự phụ thuộc trực tiếp về thời điểm: producer có thể thêm một tác vụ khi consumer chưa xử lý ngay. Nhưng với **dung lượng hữu hạn**, producer phải đối mặt với chính sách đầy.

### 14.1. Dùng `queue.Queue` trong Python

`queue.Queue` là lớp hàng đợi hướng đến **giao tiếp giữa các luồng** (*threads*) trong một tiến trình; nó có cơ chế khóa/điều kiện nội bộ để phối hợp `put` và `get`.

```python
from queue import Queue
from threading import Thread

STOP = object()
work: Queue[object] = Queue(maxsize=3)


def worker() -> None:
    while True:
        job = work.get()       # Chờ có phần tử.
        try:
            if job is STOP:
                return
            print("Đang xử lý:", job)
        finally:
            work.task_done()   # Xác nhận một lần get đã hoàn tất.


thread = Thread(target=worker)
thread.start()

for job in ["request-101", "request-102", "request-103"]:
    work.put(job)              # Có thể chờ nếu queue đầy.

work.put(STOP)                 # Báo consumer dừng.
work.join()                   # Chờ mọi item đã get được task_done().
thread.join()
```

Trong ví dụ một consumer này, các yêu cầu được lấy theo FIFO. `STOP` là một **sentinel object riêng**, tránh nhầm với một công việc hợp lệ. `task_done()` phải tương ứng với từng phần tử đã lấy bằng `get()`; gọi thiếu có thể khiến `join()` chờ mãi, gọi thừa gây lỗi.

Ví dụ giả định xử lý `print` không phát sinh lỗi khó phục hồi. Trong sản phẩm thật, nếu consumer gặp ngoại lệ và chết khi còn việc chưa xử lý, producer có thể bị chặn hoặc toàn hệ thống không hoàn tất. Cần thiết kế **bắt lỗi, thử lại, giám sát và dừng có kiểm soát**.

### 14.2. API cần phân biệt

| Cấu trúc Python | Mục tiêu chính | Khi rỗng/đầy |
| --- | --- | --- |
| `collections.deque` | Thao tác hiệu quả ở hai đầu | `popleft/pop` rỗng gây `IndexError`; `maxlen` có thể tự bỏ phần tử đối diện |
| `queue.Queue` | Phối hợp producer–consumer giữa các luồng | `put/get` mặc định có thể chờ; `put_nowait/get_nowait` có ngoại lệ `Full/Empty` |
| `asyncio.Queue` | Phối hợp các **coroutine trong một event loop** | `await put/get` chờ khi cần; không mặc nhiên thread-safe |
| `CircularQueue` tự viết | Học bất biến bộ đệm vòng, độ phức tạp | Chúng ta chọn ném lỗi khi đầy/rỗng; **không thread-safe** |

Không dựa vào `qsize()`, `empty()` hoặc `full()` của queue đồng thời như một **cam kết nguyên tử** rằng lệnh tiếp theo sẽ thành công: trạng thái có thể đổi ngay sau phép kiểm tra. Hãy dùng chính API `put`/`get` với timeout hoặc bắt ngoại lệ khi cần.

## 15. Bộ đệm vòng trong mạng, thiết bị và dữ liệu luồng

Ring buffer có ích khi luồng dữ liệu đến thành các phần nhỏ và không muốn liên tục cấp phát/di chuyển một mảng lớn.

### 15.1. Bộ đệm nhận/gửi dữ liệu

Một chương trình đọc dữ liệu từ socket có thể sử dụng một vùng bộ nhớ cố định: dữ liệu mới ghi ở tail, bộ giải mã đọc từ head. Khi head/tail quay vòng, một bản tin có thể nằm **vắt qua ranh giới cuối–đầu** của mảng vật lý.

Ví dụ bộ đệm 8 byte:

```text
Chỉ số vật lý:  0 1 2 3 4 5 6 7
Dữ liệu:       D E · · · A B C
                    ↑   ...   ↑

Thứ tự logic: A B C D E
```

Một thuật toán đọc bản tin **không được giả định** toàn bộ dữ liệu logic nằm trong một lát cắt liên tiếp trong bộ nhớ. Có thể phải xử lý thành **hai vùng liên tục**: từ head đến cuối mảng, rồi từ đầu mảng tới tail.

### 15.2. Đơn vị dung lượng phải rõ ràng

`capacity=1024` có thể là:

- 1.024 **phần tử** (mỗi phần tử là một đối tượng).
- 1.024 **byte**.
- 1.024 **bản tin** có kích thước không cố định.

Ba cách hiểu có chi phí bộ nhớ khác nhau. Một queue chứa 1.024 đối tượng Python lớn **không** dùng đúng 1.024 byte. Khi mô hình hóa giới hạn tài nguyên, phải nói rõ **đơn vị** và **kích thước dữ liệu được trỏ tới**.

### 15.3. Overrun và underrun

- **Overrun/overflow**: producer muốn ghi khi buffer đã đầy; nếu không có chính sách phù hợp sẽ mất dữ liệu hoặc ghi đè chưa được cho phép.
- **Underrun/underflow**: consumer muốn đọc khi buffer rỗng; phải chờ, báo hết dữ liệu hoặc xử lý trạng thái trống.

Ví dụ âm thanh thời gian thực có thể gặp underrun khi chưa có đủ mẫu cho thiết bị phát. Một hệ thống ghi sự kiện quá tải có thể gặp overrun và cần đếm chính xác số sự kiện đã bị bỏ.

## 16. Đồng thời: bộ đệm vòng đúng trong tuần tự chưa chắc đúng đa luồng

Lớp `CircularQueue` ở mục 10 được chứng minh theo các thao tác **tuần tự**. Trong môi trường nhiều luồng, hai producer cùng đọc `tail` và `size` cũ rồi ghi có thể làm mất phần tử hoặc phá bất biến.

```text
Producer A đọc tail = 2.
Producer B cũng đọc tail = 2.
A ghi A vào buffer[2].
B ghi B vào buffer[2].

Một phần tử bị ghi đè ngoài ý muốn.
```

Điều kiện `size < capacity` và thao tác “ghi–tăng tail–tăng size” **không tự trở thành nguyên tử** chỉ vì mỗi câu lệnh trông đơn giản.

### 16.1. Các chiến lược an toàn

| Mô hình | Cách tiếp cận |
| --- | --- |
| Một producer, một consumer (*SPSC*) | Có thể thiết kế ring buffer chuyên dụng dùng chỉ số và cơ chế đồng bộ bộ nhớ phù hợp |
| Nhiều producer, nhiều consumer (*MPMC*) | Cần thuật toán đồng thời mạnh hơn: khóa, điều kiện, hoặc nguyên tử/sequence phù hợp |
| Nhiều luồng Python cần hàng chờ công việc | Thường ưu tiên `queue.Queue` hoặc cấu trúc đồng bộ có sẵn |
| Nhiều coroutine trong `asyncio` | Ưu tiên `asyncio.Queue` cùng event loop |
| Nhiều tiến trình/dịch vụ | Cần IPC, message broker hoặc cơ chế giao nhận bền vững theo yêu cầu |

**Không nên tự tuyên bố một ring buffer là “lock-free”** chỉ vì không viết khóa trong mã. Thiết kế lock-free cần xác định đúng mô hình người đọc/người ghi, thao tác nguyên tử, thứ tự bộ nhớ, vấn đề tràn chỉ số và các bảo đảm tiến triển.

### 16.2. Các thao tác riêng lẻ khác giao dịch nhiều bước

Ngay cả khi một runtime bảo đảm các thao tác `append`/`popleft` riêng lẻ trên deque được bảo vệ ở mức nhất định, chuỗi:

```python
if queue:
    item = queue.popleft()
```

**không tự là một giao dịch nguyên tử**: luồng khác có thể lấy phần tử giữa phép kiểm tra và lệnh `popleft`. Khi cần chờ an toàn hoặc kết hợp điều kiện với thao tác lấy, dùng API phối hợp đồng thời thích hợp, thay vì suy ra an toàn từ hai câu lệnh đứng cạnh nhau.

## 17. Queue trong hệ thống phân tán: FIFO có giới hạn gì?

Trong một tiến trình, queue FIFO có thứ tự xác định theo **thứ tự thao tác enqueue thực sự được chấp nhận**. Trong hệ thống phân tán, các yêu cầu đi qua mạng có thể đến **khác thứ tự gửi**, và việc xử lý song song có thể hoàn tất khác thứ tự lấy.

Các vấn đề cần đặc tả riêng:

- **Phạm vi thứ tự:** FIFO toàn hệ thống, theo từng tài khoản, hay chỉ theo từng phân vùng?
- **Thời điểm được coi là đã nhận:** khi producer gọi API, khi broker lưu bền, hay khi consumer xác nhận?
- **Truyền lại sau lỗi:** nếu cùng sự kiện xuất hiện lần nữa, consumer có cần **idempotency** không?
- **Lưu bền vững:** dữ liệu có còn sau khi tiến trình bị dừng hoặc máy chủ khởi động lại?
- **Thứ tự hoàn thành:** cần tuần tự bắt buộc hay cho phép nhiều worker chạy đồng thời?

**Một cấu trúc queue không bảo đảm “exactly-once processing” cho dịch vụ bên ngoài.** Cơ chế ACK, transaction, retry và khử trùng giao dịch phải được thiết kế và kiểm chứng độc lập.

### 17.1. Ví dụ tiến độ học tập

Nếu hai sự kiện:

```text
E1: ghi nhận bắt đầu bài cs-01
E2: ghi nhận hoàn thành bài cs-01
```

được xử lý lệch thứ tự, trạng thái “đang học” có thể ghi đè trạng thái “hoàn thành”. Có thể cần **sequence number**, xử lý theo từng học viên, kiểm tra phiên bản hoặc thiết kế cập nhật chỉ tiến tới một trạng thái hợp lệ cao hơn.

Đây là bài toán **ngữ nghĩa sự kiện** bên trên queue. Không nên chỉ đổi từ `list` sang `deque` rồi tin rằng tính nhất quán nghiệp vụ đã được giải quyết.

## 18. Kiểm thử queue vòng bằng mô hình tham chiếu

Một cách mạnh để kiểm tra cài đặt tự viết là so sánh nó với một **mô hình đơn giản đáng tin cậy**. Với queue vòng có dung lượng C và chính sách từ chối khi đầy, mô hình có thể là một `collections.deque` không giới hạn nhưng **chỉ thêm nếu số phần tử nhỏ hơn C**.

### 18.1. Kiểm thử chuỗi thao tác cố định

```python
from collections import deque

def verify_circular_queue() -> None:
    capacity = 4
    subject: CircularQueue[int | None] = CircularQueue(capacity)
    model: deque[int | None] = deque()

    actions = [
        ("put", 10), ("put", None), ("put", 20),
        ("get", None), ("put", 30), ("put", 40),
        ("get", None), ("get", None), ("put", 50),
        ("get", None), ("get", None), ("get", None),
    ]

    for action, value in actions:
        if action == "put":
            if len(model) < capacity:
                subject.enqueue(value)
                model.append(value)
            else:
                assert raises_error(
                    lambda: subject.enqueue(value), OverflowError
                )
        elif model:
            assert subject.dequeue() == model.popleft()
        else:
            assert raises_error(subject.dequeue, IndexError)

        assert len(subject) == len(model)
        assert subject.snapshot() == list(model)
        assert subject.is_empty() == (len(model) == 0)
        assert subject.is_full() == (len(model) == capacity)

verify_circular_queue()
```

Đoạn mã giả định lớp `CircularQueue` và hàm `raises_error` đã được định nghĩa ở mục 10. Mỗi thao tác phải duy trì quan hệ giữa **queue hiện thực** và **danh sách logic của mô hình**.

### 18.2. Các bất biến nên kiểm tra

- `0 ≤ size ≤ capacity`.
- `0 ≤ head, tail < capacity`.
- `tail == (head + size) % capacity`.
- `snapshot()` trả đúng phần tử theo thứ tự FIFO.
- `enqueue` thất bại khi đầy **không làm đổi** trạng thái.
- `dequeue` thất bại khi rỗng **không làm đổi** trạng thái.
- Giá trị `None` trong dữ liệu **không bị nhầm** với ô trống.
- Sau hàng trăm lần thêm/lấy vòng, không mất hoặc đảo thứ tự phần tử.
- Với `capacity=1`, phân biệt đầy/rỗng vẫn chính xác.

### 18.3. Kiểm thử ngẫu nhiên có seed

Ngoài các ca cố định, có thể dùng `random.Random(seed)` để tạo nhiều chuỗi thao tác và so sánh với mô hình. **Lưu seed** khi gặp lỗi giúp tái hiện; một hoặc vài seed không phải chứng minh đầy đủ cho mọi chuỗi. Với dữ liệu rất lớn hoặc cấu trúc đồng thời, nên bổ sung kiểm thử tải, kiểm thử đa luồng và công cụ kiểm chứng chuyên dụng nếu cần.

## 19. Độ phức tạp và lựa chọn cấu trúc dữ liệu

Gọi `n` là số phần tử hiện có, `C` là dung lượng mảng vòng.

| Cấu trúc | Thêm cuối | Lấy đầu | Lấy cuối | Thêm đầu | Bộ nhớ lưu queue |
| --- | --- | --- | --- | --- | --- |
| `list` Python | `O(1)` khấu hao | `O(n)` | `O(1)` | `O(n)` | `O(n)` |
| `collections.deque` | `O(1)` | `O(1)` | `O(1)` | `O(1)` | `O(n)` |
| Queue vòng với mảng C ô | `O(1)` | `O(1)` | Chưa hỗ trợ trong lớp queue của mục 10 | Chưa hỗ trợ | `O(C)` |
| Deque vòng với mảng C ô | `O(1)` | `O(1)` | `O(1)` | `O(1)` | `O(C)` |
| Danh sách liên kết đơn có head/tail | `O(1)` | `O(1)` | Thường `O(n)` | `O(1)` | `O(n)` |

**Bộ nhớ `O(C)` của ring buffer** có thể đã được cấp phát khi queue đang rỗng. Do đó, nếu ứng dụng hiếm khi chứa nhiều phần tử nhưng C rất lớn, vùng dành sẵn vẫn có chi phí. Mặt khác, việc cấp phát trước có thể giúp kiểm soát mức tối đa và tránh nhiều lần phân bổ khi xử lý luồng.

### 19.1. Không nhầm chi phí tổng và chi phí một thao tác

Nếu `enqueue` và `dequeue` trên ring buffer đều `O(1)` thì một chuỗi `m` thao tác hợp lệ có tổng thời gian **`O(m)`**, không tính xử lý dữ liệu bên ngoài. Trong khi đó, nếu mỗi lần dequeue từ list cần dịch chuyển `Θ(n)` phần tử còn lại, m thao tác có thể tốn nhiều hơn.

### 19.2. Giới hạn bộ đệm và tốc độ

Giả sử producer tạo trung bình `λ` phần tử/giây, consumer xử lý trung bình `μ` phần tử/giây:

- Nếu trong thời gian dài `λ > μ`, hàng đợi hữu hạn sẽ có xu hướng **đầy** nếu không giảm tải hoặc bỏ phần tử.
- Nếu `λ < μ` ở mức trung bình, vẫn có thể có **đỉnh tải** làm đầy buffer trong thời gian ngắn.
- Thời gian chờ còn phụ thuộc **phân bố thời gian đến, thời gian xử lý, số worker, chính sách ưu tiên**; không thể suy ra một SLA chỉ từ `λ` và `μ`.

**Dung lượng lớn không sửa được tình trạng quá tải kéo dài**; nó chỉ trì hoãn thời điểm hệ thống phải từ chối/chờ/bỏ dữ liệu.

## 20. Những lỗi thường gặp

| Sai lầm | Vì sao sai hoặc nguy hiểm? | Cách khắc phục |
| --- | --- | --- |
| Dùng `list.pop(0)` cho hàng đợi lớn | Phải dời phần tử, `O(n)` mỗi lượt xóa đầu | Dùng `deque.popleft()` hoặc cấu trúc phù hợp |
| Coi queue và deque là một | Deque cho phép thao tác cả hai đầu | Định nghĩa API theo yêu cầu |
| Coi mọi ring buffer đều tự ghi đè | Ghi đè là một **chính sách**, không phải tính chất bắt buộc | Chọn chính sách đầy minh bạch |
| Chỉ dựa `head == tail` | Trong thiết kế dùng đủ C ô, cả rỗng và đầy đều có thể đúng | Dùng `size` hoặc chiến lược chừa ô |
| Quên modulo khi tăng chỉ số | Truy cập vượt kích thước mảng | `(index + 1) % capacity` |
| Không kiểm tra queue rỗng | Có thể trả dữ liệu đã lấy hoặc ô chưa khởi tạo | Kiểm tra `size == 0` |
| Dùng `None` làm dấu trống khi dữ liệu cũng có thể là `None` | Không phân biệt dữ liệu và ô trống | Dùng sentinel riêng và biến size |
| Không giải phóng tham chiếu ô đã lấy | Đối tượng cũ có thể còn bị giữ trong bộ nhớ | Dọn ô khi dequeue nếu phù hợp |
| Đọc nội dung mảng vật lý theo chỉ số 0..C-1 | Thứ tự logic bắt đầu ở `head`, có thể đi vòng | Đọc theo `(head+i)%C` |
| Dùng `deque(maxlen)` cho tác vụ không được phép mất | Thêm mới có thể tự bỏ tác vụ cũ | Dùng queue có backpressure hoặc lưu bền |
| Cho rằng queue FIFO bảo đảm thứ tự hoàn thành | Nhiều consumer có thể xử lý lâu/ngắn khác nhau | Xác định phạm vi đảm bảo thứ tự |
| Dùng ring buffer tuần tự trong nhiều luồng không khóa | Các bước cập nhật chỉ số/size không nguyên tử | Dùng cấu trúc đồng bộ hoặc thuật toán concurrent được chứng minh |
| Coi `qsize() > 0` bảo đảm `get_nowait` thành công | Trạng thái đổi giữa kiểm tra và thao tác | Dùng `get` đúng hợp đồng, bắt `Empty` |
| Cho rằng hàng đợi trong RAM là message broker bền vững | Không có cam kết retry, lưu bền, ACK | Thiết kế giao nhận và lưu trữ riêng |

## 21. Bài tập vận dụng có đáp án

### Bài 1 — Nhận diện FIFO và LIFO

**Đề:** Thêm A, B, C vào một queue rỗng rồi lấy hai lần. Hai kết quả là gì? Nếu dùng stack thì sao?

**Đáp án:** Queue FIFO trả **A, B**, còn lại C. Stack LIFO trả **C, B**, còn lại A.

### Bài 2 — Mô phỏng deque

**Đề:** Bắt đầu với deque rỗng, lần lượt `append(2)`, `appendleft(1)`, `append(3)`, `pop()`, `appendleft(0)`. Nội dung cuối từ trái sang phải?

**Đáp án:** `[0,1,2]`. Lệnh `pop()` lấy 3 từ đầu phải.

### Bài 3 — Bộ đệm vòng và modulo

**Đề:** Buffer có `C=5`, `head=3`, `tail=1`, `size=3`. Các vị trí vật lý đang chứa phần tử theo thứ tự logic là gì?

**Đáp án:** `3,4,0` vì `(head+i)%5` với `i=0,1,2`. Quan hệ kiểm tra: `(3+3)%5=1=tail`.

### Bài 4 — Chỗ trống sau khi dequeue

**Đề:** Buffer `C=4` đang đầy với `head=2,tail=2,size=4`. Sau một `dequeue` rồi một `enqueue(X)` thì head, tail, size là bao nhiêu?

**Đáp án:** Dequeue: `head=3,tail=2,size=3`. Enqueue: ghi tại ô 2, `tail=3,size=4`; cuối cùng `head=3,tail=3,size=4` (đầy). Thứ tự logic còn lại là ba phần tử cũ chưa lấy, rồi X.

### Bài 5 — Đầy hay rỗng?

**Đề:** Trong thiết kế dùng đủ `C` ô, `head == tail` có đủ để kết luận queue rỗng không?

**Đáp án:** **Không.** Có thể là `size=0` (rỗng) hoặc `size=C` (đầy). Phải dùng `size`, bit/trạng thái bổ sung hoặc đổi quy ước (chừa một ô).

### Bài 6 — Chừa một ô

**Đề:** Một ring buffer có mảng vật lý 8 ô, không lưu `size` và quy ước đầy khi `(tail+1)%8 == head`. Chứa tối đa bao nhiêu phần tử?

**Đáp án:** Tối đa **7** phần tử; một ô phải luôn không chứa dữ liệu để phân biệt đầy và rỗng.

### Bài 7 — Độ phức tạp

**Đề:** Vì sao lấy lần lượt n phần tử bằng `list.pop(0)` có thể tốn `Θ(n²)`, trong khi `deque.popleft()` tốn `Θ(n)` tổng?

**Đáp án:** Mỗi lần `pop(0)` phải dời xấp xỉ số phần tử còn lại, tổng là `(n-1)+...+1=Θ(n²)`. `deque.popleft()` mất `O(1)` mỗi lượt, nên n lượt có tổng `O(n)` và ít nhất `Ω(n)` vì có n lượt, do đó `Θ(n)`.

### Bài 8 — `maxlen` có làm mất dữ liệu?

**Đề:** `d=deque(["A","B","C"],maxlen=3)`. Sau `d.append("D")`, kết quả là gì? Có nên dùng cấu trúc này để giữ giao dịch chờ thanh toán?

**Đáp án:** `["B","C","D"]`; A bị bỏ. Không nên âm thầm dùng cơ chế này cho các giao dịch cần được xử lý đầy đủ.

### Bài 9 — Chọn kiểu queue cho nhiều luồng

**Đề:** Một luồng thu nhận sự kiện, một luồng xử lý; bên thu nhận phải chờ khi hàng chứa đủ 20 yêu cầu. Trong Python, nên dùng gì?

**Đáp án:** Thường dùng `queue.Queue(maxsize=20)` với `put`/`get`, cơ chế báo hoàn tất và xử lý lỗi phù hợp. Một `collections.deque(maxlen=20)` không đáp ứng hợp đồng vì nó có thể tự bỏ sự kiện cũ.

### Bài 10 — BFS và thay đổi cấu trúc

**Đề:** Trong BFS, nếu đổi `waiting.popleft()` thành `waiting.pop()` và vẫn `append` cuối, điều gì có thể thay đổi?

**Đáp án:** Trình tự lấy trở thành LIFO của stack. Thuật toán có thể đi sâu theo một nhánh trước, không còn cơ chế duyệt theo lớp của BFS và không bảo đảm đường ít cạnh nhất trong trường hợp tổng quát.

### Bài 11 — Chính sách khi đầy

**Đề:** Một bảng điều khiển chỉ cần giữ 100 sự kiện gần nhất, còn một dịch vụ gửi hóa đơn yêu cầu không bỏ bất kỳ hóa đơn đã chấp nhận nào. Nên chọn chính sách nào?

**Đáp án:** Bảng điều khiển có thể dùng **drop-oldest/overwrite** với giới hạn 100. Dịch vụ hóa đơn cần **lưu bền vững**, từ chối hoặc áp dụng **backpressure** trước khi chấp nhận vượt khả năng; không được âm thầm ghi đè tác vụ.

### Bài 12 — Đọc dữ liệu vắt qua ranh giới

**Đề:** Buffer có `C=8,head=6,size=5`. Các vị trí logic đang có dữ liệu nằm ở những ô nào, và vì sao không thể luôn đọc bằng một lát cắt liên tiếp?

**Đáp án:** Các ô là `6,7,0,1,2`. Chúng vắt qua cuối mảng về đầu, nên có thể cần hai lát cắt vật lý `[6,8)` và `[0,3)` để đọc đủ theo thứ tự.

### Bài 13 — Kiểm tra bất biến

**Đề:** Một queue vòng có `C=6,head=4,tail=1,size=4`. Trạng thái có hợp lệ theo bất biến `tail=(head+size)%C` không?

**Đáp án:** Không, vì `(4+4)%6=2`, khác `tail=1`. Ít nhất một chỉ số hoặc `size` đã không nhất quán với quy ước lưu trữ được chọn.

## 22. Quy trình chọn cấu trúc cho một hệ thống

Trước khi chọn queue, deque hay ring buffer, hãy lần lượt làm rõ:

1. **Quy tắc truy cập:** FIFO, LIFO, hai đầu, hay theo ưu tiên?
2. **Dung lượng:** động hay giới hạn C? C đếm phần tử, byte hay bản tin?
3. **Khi đầy:** chờ, báo lỗi, bỏ mới, bỏ cũ hay mở rộng?
4. **Khi rỗng:** báo lỗi, trả trạng thái trống hay chờ dữ liệu?
5. **Tác nhân truy cập:** một luồng, nhiều luồng, coroutine, nhiều tiến trình hay nhiều dịch vụ?
6. **Thứ tự cần bảo đảm:** thứ tự enqueue, dequeue, xử lý hay hoàn thành? Có phân vùng không?
7. **Độ bền:** mất tiến trình có được phép mất queue không? Cần lưu/khôi phục tác vụ?
8. **Chi phí:** thao tác nào thường xuyên nhất, có cần truy cập chỉ số giữa không, mức cấp phát là bao nhiêu?
9. **Bất biến và kiểm thử:** head/tail/size có nhất quán, khi đầy có làm mất dữ liệu trái hợp đồng không?
10. **Giám sát vận hành:** độ dài hàng, thời gian chờ, số bị từ chối/bỏ, tốc độ sản xuất và xử lý có được ghi nhận không?

### Bảng ghi nhớ cuối

| Khái niệm | Ý chính |
| --- | --- |
| **Queue** | FIFO: thêm cuối, lấy đầu |
| **Stack** | LIFO: thêm và lấy cùng một đầu |
| **Deque** | Thêm/lấy được ở cả hai đầu |
| **Circular buffer** | Mảng cố định, chỉ số quay lại đầu nhờ modulo |
| **head** | Vị trí đọc phần tử logic tiếp theo trong quy ước của bài |
| **tail** | Vị trí ghi mới tiếp theo trong quy ước của bài |
| **size** | Số phần tử; giúp phân biệt đầy và rỗng |
| **FIFO invariant** | Thứ tự phần tử được lấy bằng thứ tự đã chấp nhận vào hàng |
| **Overflow / underflow** | Thêm khi đầy / lấy khi rỗng |
| **Backpressure** | Hạn chế producer khi consumer chưa theo kịp |
| **`collections.deque`** | API hai đầu hiệu quả trong Python |
| **`queue.Queue`** | Phối hợp hàng đợi giữa các luồng |
| **BFS** | Dùng FIFO để duyệt theo lớp khoảng cách |
| **SPSC / MPMC** | Một producer–consumer / nhiều producer–consumer |

## 23. Kết luận

**Hàng đợi** xác định **quy tắc FIFO**: phần tử được chấp nhận trước sẽ được lấy ra trước. **Deque** mở rộng giao diện để có thể thao tác ở **hai đầu**. **Bộ đệm vòng** là một cách hiện thực lưu trữ hữu hạn, dùng các chỉ số `head` và `tail` đi vòng để tránh dịch chuyển dữ liệu khi thêm/lấy; nó có thể phục vụ queue hoặc deque tùy API.

Độ đúng của queue vòng dựa trên các bất biến như `0 ≤ size ≤ capacity`, `tail ≡ head+size (mod capacity)` và thứ tự logic được đọc từ head. Bên cạnh tính đúng của mã, một hệ thống thực tế phải xác định **chính sách khi đầy**, mức an toàn đồng thời, khả năng lưu bền và phạm vi bảo đảm thứ tự. Bộ đệm vòng nhanh không có nghĩa mọi dữ liệu đều được xử lý, cũng không có nghĩa nó tự là một hệ thống message queue phân tán.

Khi phân biệt rõ **giao diện trừu tượng, cấu trúc lưu trữ, hợp đồng lỗi và ngữ nghĩa hệ thống**, người học có thể chọn đúng công cụ cho BFS, xử lý tác vụ, bộ đệm mạng, dữ liệu luồng và nhiều tình huống cần quản lý thứ tự cùng giới hạn tài nguyên.
