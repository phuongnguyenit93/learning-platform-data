# Ngăn xếp, hàng đợi và deque trên các cách cài đặt

Ngăn xếp (*stack*), hàng đợi (*queue*) và hàng đợi hai đầu (*deque*, viết tắt của *double-ended queue*) là các kiểu dữ liệu trừu tượng mô tả thứ tự thêm và lấy phần tử. Cùng một kiểu dữ liệu có thể được cài đặt bằng mảng, mảng động, bộ đệm vòng hoặc danh sách liên kết. Các cách cài đặt đều có thể đáp ứng cùng giao diện, nhưng chi phí thao tác, giới hạn dung lượng và mức sử dụng bộ nhớ khác nhau.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta đánh giá thuật toán bằng số thao tác theo kích thước đầu vào, đồng thời xét bộ nhớ và chi phí thực thi. Bài học này so sánh các cách cài đặt stack, queue và deque; phân biệt cận xấu nhất với chi phí khấu hao; và chỉ ra cách chọn cấu trúc phù hợp với thao tác mà thuật toán cần.

## 1. Ba kiểu dữ liệu trừu tượng

Một kiểu dữ liệu trừu tượng (*abstract data type*, ADT) quy định hành vi quan sát được của cấu trúc, không bắt buộc một cách lưu trữ cụ thể.

### 1.1. Ngăn xếp: vào sau, ra trước

Stack tuân theo nguyên tắc LIFO (*Last In, First Out*): phần tử được thêm gần nhất sẽ được lấy ra trước.

Các thao tác thường gặp:

- `push(x)`: thêm `x` lên đỉnh.
- `pop()`: lấy và loại bỏ phần tử ở đỉnh.
- `top()` hoặc `peek()`: đọc phần tử ở đỉnh mà không loại bỏ.
- `isEmpty()`: kiểm tra stack có rỗng không.
- `size()`: trả về số phần tử hiện có.

Ví dụ, sau `push(A)`, `push(B)`, `push(C)`, ba lần `pop()` lần lượt trả về `C`, `B`, `A`.

### 1.2. Hàng đợi: vào trước, ra trước

Queue tuân theo nguyên tắc FIFO (*First In, First Out*): phần tử được thêm sớm nhất sẽ được lấy ra trước.

Các thao tác:

- `enqueue(x)`: thêm `x` vào cuối hàng đợi.
- `dequeue()`: lấy và loại bỏ phần tử ở đầu.
- `front()` hoặc `peek()`: đọc phần tử đầu mà không loại bỏ.
- `isEmpty()` và `size()`: kiểm tra trạng thái và kích thước.

Ví dụ, sau `enqueue(A)`, `enqueue(B)`, `enqueue(C)`, ba lần `dequeue()` trả về `A`, `B`, `C`.

### 1.3. Deque: thêm và lấy ở cả hai đầu

Deque cho phép thêm và loại bỏ phần tử ở cả đầu trước và đầu sau:

- `push_front(x)`: thêm `x` vào đầu.
- `push_back(x)`: thêm `x` vào cuối.
- `pop_front()`: lấy và loại bỏ phần tử ở đầu.
- `pop_back()`: lấy và loại bỏ phần tử ở cuối.
- `front()` và `back()`: đọc hai đầu.

Deque có thể được dùng như stack bằng cách chỉ thao tác ở một đầu, như queue bằng cách thêm ở một đầu và lấy ở đầu kia, hoặc như một cấu trúc độc lập khi cần thao tác hai đầu.

## 2. Chi phí thao tác cần đo

Khi so sánh cách cài đặt, cần xác định rõ chi phí của từng thao tác:

- **Thời gian:** số bước truy cập, cập nhật, dịch chuyển hoặc cấp phát.
- **Bộ nhớ:** số ô mảng, số nút và con trỏ, dung lượng dự phòng.
- **Cận xấu nhất:** chi phí lớn nhất của một thao tác riêng lẻ.
- **Chi phí khấu hao (*amortized cost*):** chi phí trung bình trên một chuỗi thao tác, kể cả những lần hiếm khi phải làm nhiều việc.

Ví dụ, `push` trên mảng động thường có chi phí khấu hao `O(1)`, nhưng một lần push làm mảng tăng dung lượng có thể phải sao chép `Θ(n)` phần tử. Hai phát biểu này không mâu thuẫn: một phát biểu nói về một thao tác cụ thể, phát biểu kia nói về tổng chi phí trên cả chuỗi thao tác.

Trong các bảng dưới đây, `n` là số phần tử hiện có và `C` là dung lượng đã cấp phát. Các thao tác được xét trong mô hình RAM, nơi truy cập một ô mảng hoặc cập nhật một số lượng cố định con trỏ có chi phí `Θ(1)`.

## 3. Cài đặt stack bằng mảng

Stack có thể dùng một mảng `A` và biến `size` cho biết số phần tử đang lưu. Các phần tử hợp lệ nằm trong đoạn chỉ số từ `0` đến `size-1`; đỉnh stack là `A[size-1]` khi stack không rỗng.

```text
push(x):
    if size == capacity:
        báo đầy hoặc mở rộng mảng
    A[size] = x
    size = size + 1

pop():
    if size == 0:
        báo stack rỗng
    size = size - 1
    return A[size]

top():
    if size == 0:
        báo stack rỗng
    return A[size - 1]
```

### 3.1. Mảng có dung lượng cố định

Nếu mảng đã được cấp phát đủ chỗ và không cần mở rộng:

- `push`: `Θ(1)` worst-case khi còn chỗ.
- `pop`: `Θ(1)` worst-case.
- `top`: `Θ(1)` worst-case.
- `isEmpty`, `size`: `Θ(1)`.

Khi đầy, cài đặt phải từ chối `push`, báo lỗi hoặc dùng chính sách khác đã được đặc tả. Stack cố định có bộ nhớ `Θ(C)` và phù hợp khi giới hạn số phần tử được biết trước.

### 3.2. Mảng động

Mảng động tự tăng dung lượng khi đầy. Một chiến lược phổ biến là nhân đôi dung lượng:

```text
push(x):
    if size == capacity:
        new_capacity = max(1, 2 * capacity)
        B = new array[new_capacity]
        copy A[0 .. size - 1] into B
        A = B
        capacity = new_capacity

    A[size] = x
    size = size + 1
```

Nếu không phải mở rộng, `push` chỉ ghi một ô. Khi mở rộng, thao tác phải cấp phát mảng mới và sao chép `n` phần tử, nên có chi phí `Θ(n)` worst-case. Tuy nhiên, trên `m` lần push liên tiếp, tổng số phần tử được sao chép là:

\[
1+2+4+\cdots+2^k < 2m,
\]

vì dung lượng tăng theo cấp số nhân và lần mở rộng cuối cùng không vượt quá bậc `m`. Cộng thêm `m` lần ghi phần tử, tổng công việc là `O(m)`. Do đó, chi phí khấu hao của một lần `push` là `O(1)`.

`pop` và `top` vẫn là `Θ(1)` nếu không tự động thu nhỏ mảng. Nếu có thu nhỏ, cần chọn ngưỡng hợp lý để tránh liên tục mở rộng rồi thu nhỏ khi kích thước dao động quanh một ngưỡng.

## 4. Cài đặt queue bằng mảng

Một cách đơn giản là lưu các phần tử trong mảng và sau mỗi `dequeue`, dịch toàn bộ phần tử còn lại sang trái. Cách này đúng về mặt thứ tự nhưng thao tác lấy đầu có thể phải dịch `n-1` phần tử:

\[
C_{dequeue}(n)=\Theta(n).
\]

Nếu thực hiện `n` lần dequeue trên queue có `n` phần tử, tổng số lần dịch chuyển có thể là:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

Ta có thể loại bỏ chi phí dịch chuyển bằng cách dùng **bộ đệm vòng** (*circular buffer*).

### 4.1. Bộ đệm vòng

Bộ đệm vòng dùng mảng `A` dung lượng `C`, chỉ số `head` trỏ đến phần tử đầu và biến `size` đếm số phần tử. Phần tử thứ `i` theo thứ tự queue nằm tại:

\[
A[(head+i)\bmod C].
\]

Vị trí thêm mới ở cuối là:

\[
tail=(head+size)\bmod C.
\]

Mã giả cho queue có dung lượng cố định:

```text
enqueue(x):
    if size == capacity:
        báo queue đầy
    tail = (head + size) mod capacity
    A[tail] = x
    size = size + 1

dequeue():
    if size == 0:
        báo queue rỗng
    x = A[head]
    head = (head + 1) mod capacity
    size = size - 1
    return x
```

Mỗi thao tác chỉ cập nhật một số biến và một ô mảng, nên `enqueue`, `dequeue`, `front` đều là `Θ(1)` worst-case khi queue chưa đầy hoặc rỗng. Không cần dịch chuyển phần tử.

### 4.2. Phân biệt rỗng và đầy

Nếu chỉ dùng hai chỉ số `head` và `tail` mà không có biến đếm, trạng thái `head == tail` có thể biểu diễn cả queue rỗng lẫn queue đầy tùy quy ước. Có thể giải quyết bằng một trong các cách:

- Lưu thêm `size` để phân biệt `size=0` và `size=C`.
- Dành riêng một ô trống, khi đó dung lượng sử dụng tối đa là `C-1`.
- Dùng một cờ `full` riêng.

Dùng `size` giúp biểu diễn đầy đủ `C` phần tử trong mảng và làm điều kiện dễ đọc. Cần bảo đảm `capacity>0` trước khi thực hiện phép modulo.

### 4.3. Queue vòng có mở rộng

Khi bộ đệm vòng đầy, có thể tăng dung lượng theo cấp số nhân. Để sao chép đúng thứ tự logic, không thể luôn sao chép nguyên mảng từ chỉ số `0` đến `C-1`, vì dữ liệu có thể đã quấn qua cuối mảng. Thay vào đó, sao chép lần lượt `size` phần tử theo thứ tự queue:

```text
grow():
    new_capacity = max(1, 2 * capacity)
    B = new array[new_capacity]

    for i = 0 .. size - 1:
        B[i] = A[(head + i) mod capacity]

    A = B
    capacity = new_capacity
    head = 0
```

Sau khi mở rộng, phần tử đầu nằm tại `B[0]`, các phần tử tiếp theo nằm liên tiếp. `enqueue` có chi phí `Θ(n)` ở lần phải mở rộng, nhưng `O(1)` khấu hao trên một chuỗi thao tác với chiến lược nhân đôi dung lượng. `dequeue` và `front` vẫn `Θ(1)`.

## 5. Cài đặt deque bằng bộ đệm vòng

Deque cần thêm và lấy ở cả hai đầu. Bộ đệm vòng hỗ trợ các thao tác này mà không phải dịch chuyển phần tử.

Với `head` trỏ đến phần tử đầu, `size` là số phần tử và dung lượng `C`:

- Vị trí đầu: `head`.
- Vị trí cuối: `(head + size - 1) mod C` khi `size>0`.
- Vị trí thêm cuối: `(head + size) mod C`.
- Vị trí thêm đầu: `(head - 1 + C) mod C`.

Khi `push_front` hoặc `push_back` gặp deque đầy, có thể gọi `grow()` như bộ đệm vòng ở mục trước: cấp phát mảng lớn hơn, sao chép `size` phần tử theo thứ tự logic bắt đầu từ `head`, rồi đặt `head=0`. Sau bước này, phép tính chỉ số của cả hai thao tác thêm dùng dung lượng mới.

Mã giả khi còn dung lượng:

```text
push_front(x):
    if size == capacity:
        grow()
    head = (head - 1 + capacity) mod capacity
    A[head] = x
    size = size + 1

push_back(x):
    if size == capacity:
        grow()
    index = (head + size) mod capacity
    A[index] = x
    size = size + 1

pop_front():
    if size == 0:
        báo deque rỗng
    x = A[head]
    head = (head + 1) mod capacity
    size = size - 1
    return x

pop_back():
    if size == 0:
        báo deque rỗng
    index = (head + size - 1) mod capacity
    x = A[index]
    size = size - 1
    return x
```

Với bộ đệm cố định, bốn thao tác thêm/lấy đều là `Θ(1)` worst-case khi điều kiện đầy/rỗng được xử lý. Với bộ đệm động tăng theo cấp số nhân, các thao tác thêm có thể tốn `Θ(n)` ở một lần mở rộng nhưng có chi phí `O(1)` khấu hao; các thao tác lấy vẫn `Θ(1)` nếu không thu nhỏ.

Nếu deque động cũng thu nhỏ khi ít phần tử, có thể thu nhỏ dung lượng khi `size≤C/4` và đặt dung lượng mới khoảng `max(C_min,C/2)`, với `C_min≥1` là dung lượng tối thiểu. Khoảng cách giữa ngưỡng tăng và ngưỡng giảm tránh việc một vài thao tác xen kẽ làm cấu trúc liên tục sao chép mảng. Phân tích khấu hao cần tính cả tăng và giảm dung lượng.

## 6. Cài đặt bằng danh sách liên kết

Danh sách liên kết lưu mỗi phần tử trong một nút riêng. Nút thường chứa giá trị và một hoặc nhiều con trỏ đến nút khác. Không cần một vùng mảng liên tục; cấu trúc có thể tăng hoặc giảm từng nút.

### 6.1. Stack bằng danh sách liên kết đơn

Với danh sách liên kết đơn, mỗi nút có `value` và `next`. Con trỏ `head` trỏ đến nút đầu tiên. Ta dùng đầu danh sách làm đỉnh stack:

```text
push(x):
    node = new Node(x)
    node.next = head
    head = node

pop():
    if head == null:
        báo stack rỗng
    x = head.value
    old = head
    head = head.next
    release old
    return x

top():
    if head == null:
        báo stack rỗng
    return head.value
```

Mỗi thao tác chỉ thay đổi một số con trỏ ở đầu danh sách:

- `push`: `Θ(1)` worst-case, không cần mở rộng mảng.
- `pop`: `Θ(1)` worst-case.
- `top`: `Θ(1)` worst-case.
- Bộ nhớ: `Θ(n)` nút.

Các cận thao tác giả định cấp phát hoặc giải phóng một nút có chi phí hằng số trong mô hình đang dùng. Mỗi nút còn cần con trỏ `next` và chi phí cấp phát/quản lý. Vì vậy, dù bậc bộ nhớ vẫn là `Θ(n)`, hệ số thực tế thường lớn hơn mảng lưu liên tục.

### 6.2. Queue bằng danh sách liên kết đơn

Queue có thể dùng hai con trỏ `head` và `tail`:

- `head` trỏ đến phần tử đầu sẽ được lấy tiếp theo.
- `tail` trỏ đến phần tử cuối cùng vừa được thêm.

```text
enqueue(x):
    node = new Node(x)
    node.next = null
    if tail == null:
        head = node
        tail = node
    else:
        tail.next = node
        tail = node

dequeue():
    if head == null:
        báo queue rỗng
    x = head.value
    old = head
    head = head.next
    if head == null:
        tail = null
    release old
    return x
```

Với cả `head` và `tail`, `enqueue` và `dequeue` đều là `Θ(1)` worst-case. Nếu chỉ giữ `head` mà không giữ `tail`, thao tác thêm cuối phải duyệt danh sách và tốn `Θ(n)`. Các cận này giả định cấp phát/giải phóng một nút có chi phí hằng số; bộ cấp phát trong một môi trường cụ thể có thể ảnh hưởng thời gian thực nghiệm.

Điều kiện cập nhật `tail=null` khi lấy phần tử cuối cùng rất quan trọng. Nếu bỏ qua, `tail` có thể trỏ đến một nút đã bị loại bỏ và thao tác enqueue sau đó sẽ làm hỏng cấu trúc.

### 6.3. Deque bằng danh sách liên kết kép

Mỗi nút của danh sách liên kết kép có hai con trỏ `prev` và `next`. Cấu trúc giữ `head` và `tail`, do đó có thể thêm hoặc loại bỏ nút ở cả hai đầu mà không cần tìm nút đứng trước.

| Thao tác | Cách thực hiện | Chi phí |
|---|---|---|
| `push_front` | Nối nút mới trước `head` | `Θ(1)` |
| `pop_front` | Bỏ `head`, cập nhật `head.prev` | `Θ(1)` |
| `push_back` | Nối nút mới sau `tail` | `Θ(1)` |
| `pop_back` | Bỏ `tail`, cập nhật `tail.prev` | `Θ(1)` |
| `front`, `back` | Đọc giá trị ở hai đầu | `Θ(1)` |

Khi danh sách chỉ có một nút, xóa nút đó phải đưa cả `head` và `tail` về trạng thái rỗng. Có thể dùng nút lính canh (*sentinel*) ở hai đầu để giảm số nhánh xử lý trường hợp biên.

### 6.4. Vì sao danh sách đơn không thuận tiện cho deque?

Danh sách liên kết đơn cho phép thêm hoặc bỏ ở đầu trong `Θ(1)`. Nếu có `tail`, thêm cuối cũng `Θ(1)`, nhưng bỏ phần tử cuối cần tìm nút đứng ngay trước `tail`. Không có con trỏ `prev`, ta phải duyệt từ `head`, nên `pop_back` là `Θ(n)`.

Danh sách liên kết kép bổ sung con trỏ `prev` để bỏ nút cuối trong `Θ(1)`, đổi lại mỗi nút cần thêm một con trỏ và các thao tác nối phải cập nhật cả hai chiều.

## 7. Queue cài đặt bằng hai stack

Một queue FIFO cũng có thể được mô phỏng bằng hai stack LIFO:

- `inStack` nhận mọi phần tử mới bằng `push`.
- `outStack` cung cấp phần tử đầu queue bằng `pop`.
- Khi `outStack` rỗng, chuyển toàn bộ phần tử từ `inStack` sang `outStack`.

```text
enqueue(x):
    inStack.push(x)

dequeue():
    if outStack.isEmpty():
        while not inStack.isEmpty():
            outStack.push(inStack.pop())

    if outStack.isEmpty():
        báo queue rỗng

    return outStack.pop()

front():
    if outStack.isEmpty():
        while not inStack.isEmpty():
            outStack.push(inStack.pop())
    if outStack.isEmpty():
        báo queue rỗng
    return outStack.top()
```

Ví dụ, enqueue `A`, `B`, `C` khiến `inStack` chứa thứ tự đỉnh là `C`, `B`, `A`. Khi chuyển sang `outStack`, thứ tự trở thành đỉnh `A`, rồi `B`, `C`, đúng với FIFO.

Một lần `dequeue` hoặc `front` có thể phải chuyển `n` phần tử nếu `outStack` đang rỗng, nên chi phí worst-case của một thao tác riêng lẻ là `Θ(n)`. Nhưng mỗi phần tử:

1. Được push vào `inStack` đúng một lần.
2. Được chuyển từ `inStack` sang `outStack` tối đa một lần.
3. Được pop khỏi `outStack` đúng một lần khi bị lấy khỏi queue.

Trên một chuỗi `m` thao tác, tổng số lần push/pop do các phần tử tạo ra là `O(m)`. Vì vậy, tổng thời gian là `O(m)` và chi phí khấu hao mỗi thao tác queue là `O(1)`. Cần giữ quy tắc chỉ chuyển khi `outStack` rỗng; nếu chuyển mỗi lần dequeue, thứ tự và chi phí sẽ không còn như phân tích trên.

## 8. Bảng so sánh thời gian thao tác

Bảng sau giả sử mảng có đủ chỗ hoặc đã cấp phát; với mảng động, cột ghi rõ chi phí khấu hao. Các thao tác lỗi do rỗng hoặc đầy được xử lý riêng theo giao diện.

| Cấu trúc và cách cài đặt | Thao tác thêm | Thao tác lấy | Đọc đầu/đỉnh |
|---|---|---|---|
| Stack, mảng cố định | `push`: `Θ(1)` worst-case | `pop`: `Θ(1)` worst-case | `top`: `Θ(1)` |
| Stack, mảng động | `push`: `O(1)` khấu hao, `O(n)` worst-case | `pop`: `Θ(1)` nếu không thu nhỏ | `top`: `Θ(1)` |
| Stack, danh sách đơn tại head | `push`: `Θ(1)` | `pop`: `Θ(1)` | `top`: `Θ(1)` |
| Queue, mảng dịch phần tử | `enqueue`: `Θ(1)` nếu có chỗ (khấu hao `O(1)` với mảng động) | `dequeue`: `Θ(n)` | `front`: `Θ(1)` |
| Queue, bộ đệm vòng cố định | `enqueue`: `Θ(1)` | `dequeue`: `Θ(1)` | `front`: `Θ(1)` |
| Queue, bộ đệm vòng động | `enqueue`: `O(1)` khấu hao, `O(n)` worst-case | `dequeue`: `Θ(1)` nếu không thu nhỏ | `front`: `Θ(1)` |
| Queue, danh sách đơn có head/tail | `enqueue`: `Θ(1)` | `dequeue`: `Θ(1)` | `front`: `Θ(1)` |
| Queue, hai stack | `enqueue`: `Θ(1)` | `O(1)` khấu hao, `O(n)` worst-case | `O(1)` khấu hao, `O(n)` worst-case nếu cần chuyển stack |
| Deque, bộ đệm vòng cố định | Hai đầu: `Θ(1)` | Hai đầu: `Θ(1)` | `front/back`: `Θ(1)` |
| Deque, bộ đệm vòng động | Hai đầu: `O(1)` khấu hao | Hai đầu: `Θ(1)` nếu không thu nhỏ | `front/back`: `Θ(1)` |
| Deque, danh sách kép | Hai đầu: `Θ(1)` | Hai đầu: `Θ(1)` | `front/back`: `Θ(1)` |

Không có một cách cài đặt tốt nhất cho mọi tình huống. Mảng vòng thường cho locality tốt và ít chi phí quản lý nút; danh sách liên kết không cần vùng liên tục và tăng giảm dung lượng theo từng phần tử; hai stack là một cách xây dựng queue hữu ích khi đã có sẵn stack.

## 9. So sánh bộ nhớ và chi phí thực thi

### 9.1. Mảng và mảng vòng

Mảng lưu các phần tử trong vùng nhớ liên tục. Với `C` ô đã cấp phát, bộ nhớ là `Θ(C)`. Ưu điểm:

- Truy cập theo chỉ số nhanh.
- Dữ liệu liên tục thường tận dụng cache CPU tốt hơn.
- Ít metadata cho mỗi phần tử.
- Có thể giảm số lần cấp phát nếu cấp trước dung lượng phù hợp.

Nhược điểm là cần một vùng nhớ liên tục đủ lớn và có thể lãng phí phần dung lượng chưa dùng. Mảng động còn cần vùng mới tạm thời trong lúc mở rộng, vì mảng cũ và mảng mới có thể cùng tồn tại trong lúc sao chép.

### 9.2. Danh sách liên kết

Danh sách có `n` nút cần `Θ(n)` bộ nhớ, nhưng mỗi nút còn chứa con trỏ và metadata. Ưu điểm:

- Thêm/bỏ nút ở vị trí đã biết có chi phí hằng số.
- Không cần cấp phát một vùng liên tục lớn.
- Dung lượng tăng giảm theo số phần tử đang lưu.

Nhược điểm:

- Mỗi nút cần thêm một hoặc hai con trỏ.
- Cấp phát và giải phóng từng nút có thể tốn chi phí đáng kể.
- Duyệt phải đi theo con trỏ, khó tận dụng locality như mảng.
- Phân mảnh bộ nhớ có thể làm hiệu năng thực tế giảm.

### 9.3. Dung lượng dự phòng

Mảng động thường có `C≥n`, nên bộ nhớ theo dung lượng là `Θ(C)`. Ngay sau một lần mở rộng theo cấp số nhân, `C` bị chặn bởi một hằng số nhân với số phần tử. Tuy nhiên, nếu chỉ tăng mà không thu nhỏ, sau nhiều thao tác pop, `C` có thể lớn hơn nhiều so với số phần tử hiện tại; lúc đó nó vẫn phản ánh kích thước cực đại trước đây. Nếu có chính sách thu nhỏ với ngưỡng tách biệt, dung lượng có thể được giữ cùng bậc với số phần tử hiện tại. Mảng vòng động cũng có thể giữ phần dung lượng dự phòng để giảm số lần mở rộng.

| Cách cài đặt | Bộ nhớ lưu trữ | Phần phụ trội chính |
|---|---|---|
| Mảng cố định dung lượng `C` | `Θ(C)` | Có thể còn nhiều ô chưa dùng |
| Mảng động tăng theo cấp số nhân | `Θ(C)` | Dự phòng dung lượng; trong lúc mở rộng có thể tạm giữ cả mảng cũ và mới |
| Danh sách liên kết đơn `n` nút | `Θ(n)` | Một con trỏ liên kết và metadata mỗi nút |
| Danh sách liên kết kép `n` nút | `Θ(n)` | Hai con trỏ liên kết và metadata mỗi nút |
| Queue bằng hai stack | `Θ(n)` | Hai vùng stack; tổng số phần tử vẫn là `n` |

Với danh sách liên kết, số nút thường bằng đúng số phần tử đang lưu, nhưng mỗi nút có overhead con trỏ. Vì thế, so sánh bộ nhớ thực tế cần tính cả số byte mỗi phần tử, metadata và cơ chế cấp phát của môi trường.

## 10. Các bất biến giúp cài đặt đúng

Một cài đặt tốt cần duy trì bất biến (*invariant*) sau mỗi thao tác công khai.

### 10.1. Bất biến của stack bằng mảng

- `0≤size≤capacity`.
- Các phần tử stack đang lưu nằm đúng trong `A[0..size-1]`.
- Nếu `size>0`, đỉnh là `A[size-1]`.
- `pop` không được giảm `size` khi `size=0`.
- `push` không được ghi ngoài dung lượng.

### 10.2. Bất biến của queue vòng

- `0≤size≤capacity` và `capacity>0` khi thực hiện phép modulo.
- Nếu `size>0`, phần tử đầu nằm tại `A[head]`.
- Phần tử thứ `i` theo thứ tự queue nằm tại `A[(head+i) mod capacity]`.
- Vị trí thêm cuối là `(head+size) mod capacity`.
- Khi `size=0`, queue rỗng; khi `size=capacity`, queue đầy.

### 10.3. Bất biến của danh sách liên kết

- Queue rỗng khi `head=null` và `tail=null`.
- Nếu queue không rỗng, `head` và `tail` đều khác `null`.
- Với queue đơn, `tail.next=null`.
- Khi bỏ nút cuối, phải cập nhật cả `head` và `tail`.
- Với danh sách kép, nếu `x.next=y` thì `y.prev=x` và ngược lại.

Những bất biến này giúp kiểm tra các trường hợp biên như thêm phần tử đầu tiên, xóa phần tử cuối cùng, quấn chỉ số qua cuối mảng và mở rộng bộ đệm.

## 11. Lựa chọn theo bài toán

### 11.1. Dùng stack

Stack phù hợp khi cần xử lý theo thứ tự ngược với thứ tự phát sinh:

- Ngăn xếp lời gọi và đệ quy.
- Duyệt DFS.
- Kiểm tra dấu ngoặc và phân tích biểu thức.
- Thuật toán quay lui cần lưu trạng thái đường đi.

Nếu số phần tử tối đa biết trước hoặc cần locality tốt, mảng là lựa chọn tự nhiên. Nếu kích thước thay đổi khó dự đoán và muốn thao tác ở đầu mà không mở rộng mảng, danh sách liên kết có thể phù hợp.

### 11.2. Dùng queue

Queue phù hợp khi xử lý theo thứ tự đến:

- Duyệt BFS.
- Lập lịch công việc theo FIFO.
- Bộ đệm sự kiện hoặc thông điệp.
- Mô phỏng hàng chờ.

Queue vòng là lựa chọn hiệu quả khi cần một bộ đệm có dung lượng cố định hoặc giới hạn rõ ràng. Queue vòng động phù hợp khi kích thước thay đổi. Danh sách đơn có `head` và `tail` phù hợp khi cần thêm/bỏ liên tục và không cần truy cập ngẫu nhiên.

### 11.3. Dùng deque

Deque phù hợp khi thuật toán cần thao tác ở cả hai đầu:

- Cửa sổ trượt (*sliding window*) và hàng đợi đơn điệu.
- BFS 0-1, nơi cạnh trọng số `0` thêm trạng thái vào đầu còn cạnh trọng số `1` thêm vào cuối.
- Kiểm tra palindrome bằng cách so sánh hai đầu.
- Bộ đệm cần loại bỏ phần tử cũ ở đầu và thêm phần tử mới ở cuối.

Bộ đệm vòng hoặc danh sách kép đều hỗ trợ thao tác hai đầu trong thời gian hằng số (khấu hao với mở rộng mảng). Cần chọn dựa trên dung lượng, locality, chi phí cấp phát và nhu cầu giữ con trỏ đến nút.

## 12. Những lỗi thường gặp khi phân tích

- **Dùng mảng queue và dịch phần tử mỗi lần dequeue:** Một thao tác có thể tốn `Θ(n)`, làm tổng thời gian tăng lên `Θ(n²)` trên chuỗi lấy hết phần tử.
- **Nhầm worst-case với amortized:** Một lần mở rộng mảng động có thể tốn `Θ(n)` dù push có chi phí khấu hao `O(1)`.
- **Quên con trỏ tail của queue liên kết:** Nếu chỉ có head, enqueue ở cuối phải duyệt `Θ(n)`.
- **Dùng danh sách đơn cho pop_back:** Không có con trỏ ngược nên phải tìm nút trước tail.
- **Không phân biệt queue đầy và rỗng trong bộ đệm vòng:** Cần `size`, cờ `full` hoặc dành một ô trống.
- **Sao chép sai thứ tự khi mở rộng buffer vòng:** Phải sao chép theo thứ tự logic bắt đầu từ `head`.
- **Không cập nhật tail khi xóa nút cuối:** Cấu trúc liên kết có thể bị hỏng.
- **Không kiểm tra underflow/overflow:** `pop` trên cấu trúc rỗng hoặc `push` vào mảng đầy có thể gây lỗi.
- **Cho rằng mọi deque cần danh sách kép:** Bộ đệm vòng cũng hỗ trợ hai đầu với locality tốt.
- **Chỉ so sánh số phép toán:** Cấp phát nút, con trỏ, locality và dung lượng dự phòng ảnh hưởng hiệu năng thực tế.
- **Chuyển hai stack ở mọi dequeue:** Chỉ chuyển khi stack đầu ra rỗng để bảo đảm FIFO và phân tích khấu hao `O(1)`.

## 13. Quy trình phân tích một cài đặt

Khi đánh giá stack, queue hoặc deque trong một thuật toán, hãy thực hiện:

1. Xác định chính xác tập thao tác mà thuật toán gọi.
2. Đếm số lần gọi mỗi thao tác theo kích thước đầu vào.
3. Chọn cách cài đặt và ghi rõ giới hạn dung lượng.
4. Phân tích chi phí worst-case của từng thao tác riêng lẻ.
5. Nếu có mở rộng hoặc chuyển dữ liệu, tính tổng chi phí trên một chuỗi thao tác để suy ra chi phí khấu hao.
6. Cộng chi phí từng loại thao tác theo số lần xuất hiện.
7. Tính bộ nhớ theo số phần tử, dung lượng mảng, nút và metadata.
8. Kiểm tra bất biến và các trường hợp rỗng, một phần tử, đầy, quấn vòng và mở rộng.
9. Nêu các giả định của mô hình RAM và những yếu tố triển khai có thể ảnh hưởng hằng số.

Ví dụ, BFS trên đồ thị có `V` đỉnh và `E` cạnh có thể đưa mỗi đỉnh vào queue tối đa một lần nếu đánh dấu khi phát hiện. Nếu mỗi enqueue/dequeue là `O(1)` khấu hao hoặc worst-case, phần thao tác queue là `O(V)`, còn duyệt danh sách kề là `O(V+E)`. Dùng queue mảng dịch phần tử có thể khiến dequeue tốn `O(V)` và thêm tối đa `O(V²)` chi phí dịch chuyển, làm cận tổng thành `O(E+V²)`; với đồ thị thưa, đây có thể là bước lùi so với `O(V+E)`. Dùng queue vòng hoặc danh sách liên kết với head/tail giữ được cận `O(V+E)`.

## 14. Kết luận

Stack, queue và deque quy định thứ tự thêm/lấy phần tử; mảng, bộ đệm vòng và danh sách liên kết là những cách cài đặt có đặc tính chi phí khác nhau. Stack thường cài đặt hiệu quả bằng mảng hoặc danh sách đơn. Queue nên dùng bộ đệm vòng hoặc danh sách đơn có cả `head` và `tail` để thêm cuối và lấy đầu trong `Θ(1)`. Deque cần thao tác hai đầu có thể dùng bộ đệm vòng hoặc danh sách kép.

Khi mảng động tăng dung lượng theo cấp số nhân, một thao tác thêm có thể tốn `Θ(n)` worst-case nhưng có chi phí `O(1)` khấu hao. Queue dùng hai stack cũng có chi phí dequeue `O(n)` worst-case nhưng `O(1)` khấu hao trên chuỗi thao tác. Phân tích đúng cần ghi rõ loại cận đang dùng, đếm số lần gọi từng thao tác và tính cả bộ nhớ, cấp phát, dịch chuyển, con trỏ cùng các bất biến bảo đảm thứ tự phần tử.
