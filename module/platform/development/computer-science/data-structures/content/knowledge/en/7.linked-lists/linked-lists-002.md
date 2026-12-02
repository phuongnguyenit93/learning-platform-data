# Con trỏ đầu, con trỏ cuối và bất biến của danh sách rỗng

Một danh sách liên kết thường được mô tả bằng các nút nối nhau qua trường `next`. Tuy nhiên, nhiều lỗi xảy ra ở **hai con trỏ quản lý toàn bộ danh sách**: `head` (đầu danh sách) và `tail` (cuối danh sách), đặc biệt khi danh sách đang rỗng hoặc vừa còn đúng một nút. Ví dụ, sau khi lấy phần tử cuối cùng khỏi hàng đợi, nếu chỉ đặt `head = null` mà quên đặt `tail = null`, lần thêm tiếp theo có thể truy cập con trỏ cuối không hợp lệ hoặc khiến nút mới không thể tìm thấy từ đầu danh sách.

Bài học thuộc chương **Danh sách liên kết** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trong phạm vi xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, ta sẽ mô tả **bất biến**, thực hiện đúng các thao tác trên danh sách đơn và đôi, đồng thời phân tích chi phí **thời gian và bộ nhớ**. Trọng tâm là câu hỏi: ở mỗi trạng thái, `head` và `tail` phải trỏ đến đâu, và cập nhật chúng theo thứ tự nào để không làm mất nút?

## 1. Nút, đầu danh sách và cuối danh sách

Trong **danh sách liên kết đơn** (*singly linked list*), mỗi nút chứa dữ liệu và tham chiếu đến nút tiếp theo:

```text
             ┌────────────┐     ┌────────────┐     ┌────────────┐
head ──────► │ A | next ──┼────►│ B | next ──┼────►│ C | null   │
             └────────────┘     └────────────┘     └────────────┘
                                                  ▲
tail ──────────────────────────────────────────────┘
```

- **`head`:** tham chiếu tới **nút đầu tiên**, nơi bắt đầu duyệt danh sách.
- **`tail`:** tham chiếu tới **nút cuối cùng**, thuận tiện cho thao tác thêm vào cuối.
- **`next`:** liên kết từ một nút sang nút đứng ngay sau. Với danh sách đơn **không vòng**, `tail.next = null`.
- **`size` hoặc `length` (nếu lưu):** số nút thực sự thuộc danh sách.

Một đối tượng danh sách chỉ cần lưu `head` để duyệt được mọi nút. Lưu thêm `tail` là một **chỉ mục phụ đến cuối danh sách**: đổi thêm một tham chiếu bộ nhớ lấy khả năng nối nút ở cuối trong `O(1)`, miễn `tail` luôn đúng.

Các nút không cần nằm liên tiếp trong bộ nhớ như các phần tử của mảng. Việc truy cập `node.next` đi theo **tham chiếu**, không cho phép tính trực tiếp địa chỉ nút thứ `i` từ `head`.

### 1.1. Tập các nút nào thực sự thuộc danh sách?

Trong mô hình danh sách đơn **không nút lính canh**, ta quy ước: các nút thuộc danh sách là những nút truy cập được bằng cách bắt đầu từ `head` rồi đi theo `next` cho đến `null`. Một nút do chương trình cấp phát nhưng chưa được nối từ `head` **chưa thuộc danh sách**, dù nó có thể đang nằm trong một biến tạm.

Điều này dẫn đến hai yêu cầu cùng lúc:

1. Mọi nút dự kiến thuộc danh sách đều nằm trên đúng một chuỗi liên kết bắt đầu từ `head`.
2. `tail` phải chính là nút cuối **của chuỗi đó**. Không đủ để `tail` trỏ đến “một nút có `next = null`” nhưng nút ấy không truy cập được từ `head`.

## 2. Bất biến của danh sách rỗng

Với danh sách đơn **không sử dụng nút giả (*sentinel*)**, biểu diễn chuẩn cho danh sách rỗng là:

```text
head ──► null
tail ──► null
size = 0
```

**Bất biến rỗng:**

\[
size = 0
\iff head = null
\iff tail = null.
\]

Nói theo chiều kiểm tra thực tế:

- Nếu `size == 0` thì **cả `head` và `tail` đều phải là `null`**.
- Nếu `head == null` thì **`tail == null` và `size == 0`**.
- Nếu `tail == null` thì **`head == null` và `size == 0`**.

Ở trạng thái rỗng, không được dereference `head.next`, `tail.next`, `head.value` hoặc `tail.value`: các tham chiếu này không trỏ đến nút nào.

### 2.1. Danh sách có đúng một nút

```text
head ──┐
       ▼
     ┌────────────┐
     │ A | null   │
     └────────────┘
       ▲
tail ──┘

size = 1
```

Khi chỉ có một nút, **`head is tail`** (hai con trỏ trỏ tới cùng một đối tượng nút), và `head.next == null`. Đây là ranh giới quan trọng: thao tác xóa đầu cũng chính là xóa cuối, và thao tác thêm đầu cũng chính là thêm cuối.

### 2.2. Danh sách có từ hai nút trở lên

```text
head → [A] → [B] → [C] → null
                       ▲
                      tail

size = 3
```

Với danh sách đơn tuyến tính bình thường, `head` và `tail` là hai nút khác nhau nếu `size >= 2`. Từ `head` phải đi đến được `tail` theo liên kết `next`.

### 2.3. Bộ bất biến hoàn chỉnh

| Bất biến | Ý nghĩa | Ví dụ vi phạm |
| --- | --- | --- |
| `size >= 0` | Số lượng nút logic không âm | Xóa rỗng nhưng vẫn giảm `size` |
| `size == 0 ⇔ (head == null và tail == null)` | Không giữ con trỏ đầu/cuối “ma” ở trạng thái rỗng | `head = null`, `tail` vẫn trỏ nút cũ |
| `size > 0 ⇒ head != null, tail != null` | Danh sách không rỗng phải có đầu và cuối | Có `size = 1` nhưng `tail = null` |
| `size == 1 ⇒ head is tail` | Hai đầu trỏ cùng một nút | `tail` trỏ nút không thuộc danh sách |
| `tail.next == null` khi không rỗng | Kết thúc đúng chuỗi, không tạo vòng | Quên đặt `next` của nút mới thành `null` |
| Duyệt `next` từ `head` gặp đúng `size` nút và cuối cùng là `tail` | Không mất nút, không gắn nút ngoài danh sách, không có chu trình | Nối thiếu liên kết hoặc `size` lệch |

**Lưu ý phạm vi:** các bất biến trên là cho **danh sách đơn không vòng, không sentinel**. Danh sách vòng hoặc danh sách có nút lính canh có biểu diễn rỗng khác, sẽ xét ở phần 8. Không đem máy móc điều kiện `head == null` áp cho mọi biến thể.

## 3. Chuyển trạng thái rỗng, một nút, nhiều nút

Để tránh bỏ sót trường hợp biên, chia thao tác thành các trường hợp theo **số nút trước khi sửa**.

| Thao tác | Trước thao tác | Sau thao tác | Điều phải cập nhật |
| --- | --- | --- | --- |
| `append(A)` | Rỗng | 1 nút | `head = tail = A` |
| `append(B)` | 1 nút `A` | `A → B` | `A.next = B`, sau đó `tail = B` |
| `prepend(C)` | `A → B` | `C → A → B` | `C.next = head`, `head = C` |
| `pop_front()` | `C → A → B` | `A → B` | `head = C.next`; `tail` giữ nguyên |
| `pop_front()` | 1 nút `B` | Rỗng | `head = tail = null` |
| `clear()` | Bất kỳ | Rỗng | Vô hiệu hóa/giải phóng nút theo mô hình sở hữu; đặt `head = tail = null`, `size = 0` |

Một mô tả trực quan:

```text
[rỗng] ──append(A)──► [A] ──append(B)──► [A] → [B]
   ▲                  │                    │
   └──pop_front()─────┘                    │ pop_front() lấy A
                                         ▼
                                        [B]
                                         │ pop_front() lấy B
                                         ▼
                                       [rỗng]
```

Thêm vào cuối khi rỗng là một nhánh riêng: **không thể gọi `tail.next = newNode` nếu `tail == null`**. Tương tự, khi xóa nút cuối, phải đưa **cả hai con trỏ** về trạng thái rỗng.

## 4. Thuật toán thao tác với `head` và `tail`

Đặt `newNode.next = null` trước khi nối khi thêm cuối. Các giả mã dưới đây sử dụng `null` theo nghĩa “không có nút” và chỉ xét danh sách đơn tuyến tính.

### 4.1. Thêm cuối: `append(value)`

```text
newNode = Node(value, next=null)

if head == null:          # Danh sách đang rỗng
    head = newNode
    tail = newNode
else:
    tail.next = newNode   # Nối sau cuối cũ
    tail = newNode        # Cập nhật cuối mới

size = size + 1
```

**Thứ tự nối rất quan trọng.** Trong nhánh không rỗng, cần lưu đường từ `tail` cũ sang nút mới **trước khi đổi `tail`**. Nếu gán `tail = newNode` rồi mới thực hiện `tail.next = newNode`, sẽ tạo tự vòng `newNode.next = newNode` và làm mất đường nối từ danh sách cũ.

Thời gian: **`O(1)`** cho mỗi lần nối nếu đã có `tail` hợp lệ; một nút mới cần `O(1)` bộ nhớ. Chi phí cấp phát có thể phụ thuộc bộ cấp phát thực tế, nhưng trong mô hình cấu trúc dữ liệu cơ bản thường tính như một thao tác hằng số.

### 4.2. Thêm đầu: `prepend(value)`

```text
newNode = Node(value, next=head)

if head == null:
    tail = newNode      # Trường hợp rỗng: nút mới cũng là cuối

head = newNode
size = size + 1
```

Thao tác chỉ sửa một số tham chiếu nên **`O(1)`**. Khi danh sách đã có nút, `tail` **không đổi**; khi danh sách rỗng, phải cập nhật `tail` vì từ đây nó có một nút.

### 4.3. Xóa đầu: `pop_front()`

```text
if head == null:
    báo lỗi danh sách rỗng

oldHead = head
head = oldHead.next
size = size - 1

if head == null:
    tail = null         # Vừa xóa nút duy nhất

tách oldHead khỏi phần còn lại và xử lý vòng đời nếu cần
trả oldHead.value
```

Xóa đầu là **`O(1)`**. Nếu quên nhánh `if head == null: tail = null`, sau khi xóa nút cuối, `tail` có thể vẫn trỏ một nút không còn thuộc danh sách. Trong ngôn ngữ quản lý bộ nhớ thủ công, con trỏ đó còn có thể **treo** nếu nút đã bị giải phóng.

### 4.4. Xóa cuối: `pop_back()` trên danh sách đơn

```text
if head == null:
    báo lỗi danh sách rỗng

if head == tail:         # Chỉ một nút
    oldTail = tail
    head = null
    tail = null
else:
    previous = head
    while previous.next != tail:
        previous = previous.next

    oldTail = tail
    previous.next = null
    tail = previous

size = size - 1
xử lý vòng đời oldTail
trả oldTail.value
```

Trong danh sách đơn, dù có `tail`, ta **không biết ngay nút đứng trước `tail`**. Do đó xóa cuối ở danh sách nhiều nút phải duyệt từ `head` để tìm `previous`: **`O(n)`** trong trường hợp tổng quát. Có `tail` giúp **thêm cuối** nhanh, nhưng **không tự giúp xóa cuối** nhanh.

### 4.5. Đừng quên xóa nút theo giá trị

Khi xóa một nút ở giữa, cần nối `previous.next = current.next`. Nếu `current` là **nút cuối**, phải cập nhật thêm `tail = previous`. Nếu `current` cũng là `head`, đó là nhánh xóa đầu; nếu chỉ một nút, cả hai đầu thành `null`.

Không được chỉ sửa liên kết trước–sau rồi bỏ `tail` cũ ở ngoài danh sách. Sau mỗi phép xóa, hãy xác nhận **`tail` còn truy cập được từ `head`**.

## 5. Cài đặt minh họa bằng Python

Ví dụ sau cài đặt một danh sách liên kết đơn với cả `head` và `tail`. Trong Python, `None` là giá trị tương ứng `null`. Các hàm công khai giữ các bất biến sau khi kết thúc; hàm `validate()` có thể được gọi trong lúc phát triển để kiểm tra toàn bộ chuỗi.

```python
class Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class SinglyLinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def append(self, value):
        node = Node(value)
        if self.head is None:
            self.head = node
            self.tail = node
        else:
            self.tail.next = node
            self.tail = node
        self.size += 1

    def prepend(self, value):
        node = Node(value, self.head)
        if self.head is None:
            self.tail = node
        self.head = node
        self.size += 1

    def pop_front(self):
        if self.head is None:
            raise IndexError("danh sách rỗng")

        old_head = self.head
        self.head = old_head.next
        self.size -= 1

        if self.head is None:
            self.tail = None

        old_head.next = None  # Tách nút cũ khỏi chuỗi còn lại
        return old_head.value

    def pop_back(self):
        if self.head is None:
            raise IndexError("danh sách rỗng")

        if self.head is self.tail:
            value = self.head.value
            self.head = None
            self.tail = None
            self.size = 0
            return value

        previous = self.head
        while previous.next is not self.tail:
            previous = previous.next

        value = self.tail.value
        previous.next = None
        self.tail = previous
        self.size -= 1
        return value

    def to_list(self):
        values = []
        current = self.head
        while current is not None:
            values.append(current.value)
            current = current.next
        return values

    def validate(self):
        """Kiểm tra bất biến, O(n); không gọi trong đường chạy nóng."""
        if self.size == 0:
            assert self.head is None and self.tail is None
            return True

        assert self.size > 0
        assert self.head is not None and self.tail is not None
        assert self.tail.next is None

        count = 0
        last = None
        current = self.head
        while current is not None:
            count += 1
            assert count <= self.size, "sai size hoặc có chu trình"
            last = current
            current = current.next

        assert count == self.size
        assert last is self.tail
        assert (self.head is self.tail) == (self.size == 1)
        return True


items = SinglyLinkedList()
assert items.validate()                # Rỗng

items.append("A")
assert items.head is items.tail        # Một nút
assert items.validate()

items.append("B")
items.prepend("C")
assert items.to_list() == ["C", "A", "B"]
assert items.validate()

assert items.pop_front() == "C"
assert items.pop_back() == "B"
assert items.pop_front() == "A"
assert items.head is None and items.tail is None
assert items.size == 0
assert items.validate()                # Trở lại trạng thái rỗng
```

Trong code trên, `append`/`prepend`/`pop_front` cập nhật số lượng con trỏ cố định, nên phần thao tác liên kết là `O(1)`. `pop_back` cần quét đến nút áp cuối nên là `O(n)` khi có nhiều nút; `to_list` và `validate` đều `O(n)`. Hàm `validate` là công cụ kiểm tra khi phát triển; nếu gọi sau **mọi** lần `append`, tổng thời gian một chuỗi thêm có thể thành `O(n^2)` vì mỗi lần đều phải duyệt để xác minh.

**Về đóng gói:** đoạn minh họa để `head`, `tail`, `next` có thể truy cập trực tiếp để quan sát. Với API thực tế, nên hạn chế việc bên ngoài tự sửa liên kết; mọi sửa đổi phải đi qua các phương thức duy trì bất biến.

## 6. Chứng minh tính đúng đắn bằng bất biến

Có thể chứng minh cấu trúc luôn hợp lệ bằng **quy nạp theo số thao tác**.

**Cơ sở:** khi khởi tạo, `head = tail = None` và `size = 0`; mọi bất biến của danh sách rỗng đều đúng.

**Bước quy nạp:** giả sử danh sách hợp lệ trước thao tác.

1. **`append` khi rỗng:** nút mới có `next = null`; gán cả `head` và `tail` tới nút ấy và tăng `size` lên một. Trạng thái một nút hợp lệ.
2. **`append` khi không rỗng:** `tail` cũ là nút cuối và `tail.next = null`. Gắn `tail.next = newNode`, cập nhật `tail` tới nút mới có `next = null`, tăng số nút một. Chuỗi từ `head` giờ có đúng một nút thêm ở cuối.
3. **`prepend`:** nút mới trỏ tới `head` cũ; sau khi thay `head`, mọi nút cũ vẫn truy cập được. Nếu trước đó rỗng, đặt `tail` tới nút mới; nếu không rỗng, `tail` cũ vẫn là cuối.
4. **`pop_front`:** dịch `head` tới nút kế tiếp; số nút giảm một. Nếu hết nút, đặt `tail = null`; nếu còn nút, `tail` cũ vẫn nằm trên chuỗi.
5. **`pop_back`:** với một nút, đặt cả hai con trỏ rỗng; với nhiều nút, tìm nút áp cuối, đặt `previous.next = null` và `tail = previous`.

Mỗi trường hợp giữ nguyên bộ bất biến, vì vậy theo quy nạp, sau **mọi chuỗi thao tác hợp lệ**, danh sách không rơi vào trạng thái nửa rỗng hoặc mất nút.

Giải thích này giả định các phương thức thao tác đơn luồng hoặc được đồng bộ, và mỗi bước cấp phát thành công hoặc báo lỗi trước khi làm thay đổi cấu trúc. Nếu đa luồng hoặc có ngoại lệ ở giữa nhiều bước cập nhật, cần thêm quy tắc đồng bộ và bảo đảm khôi phục trạng thái.

## 7. So sánh lưu một đầu và lưu cả hai đầu

| Thao tác | Chỉ lưu `head` | Lưu `head` + `tail` | Ghi chú |
| --- | --- | --- | --- |
| Kiểm tra rỗng | `O(1)` | `O(1)` | `head == null` |
| Xem nút đầu | `O(1)` | `O(1)` | Chỉ hợp lệ khi không rỗng |
| Xem nút cuối | `O(n)` nếu phải tìm | `O(1)` | `tail` là chỉ mục tới cuối |
| Thêm đầu | `O(1)` | `O(1)` | Cập nhật `tail` nếu trước đó rỗng |
| Thêm cuối | `O(n)` khi phải duyệt | `O(1)` | Điều kiện: `tail` chính xác |
| Xóa đầu | `O(1)` | `O(1)` | Cập nhật `tail = null` khi xóa nút cuối |
| Xóa cuối | `O(n)` | `O(n)` | Danh sách đơn thiếu liên kết ngược tới nút áp cuối |
| Tìm theo giá trị | `O(n)` | `O(n)` | `tail` không thay thế bảng băm/chỉ mục tìm kiếm |
| Bộ nhớ metadata | `O(1)` | `O(1)` | Thêm một tham chiếu `tail`; `n` nút vẫn tốn `O(n)` |

Lưu `tail` đặc biệt hữu ích khi cấu trúc được dùng làm **queue**: thêm cuối (*enqueue*) và lấy đầu (*dequeue*) đều `O(1)` trong mô hình liên kết đơn có cấp phát nút hằng số. Ngược lại, **stack** chỉ thêm và lấy ở đầu (LIFO) thường không cần `tail`; chỉ `head` đã đủ để `push/pop` trong `O(1)`.

## 8. Danh sách liên kết đôi, danh sách vòng và sentinel

Không có một biểu diễn “rỗng” duy nhất áp dụng cho mọi biến thể. Khi đổi mô hình, cần **định nghĩa lại bất biến** tương ứng.

### 8.1. Danh sách liên kết đôi (*doubly linked list*)

Mỗi nút có cả `prev` và `next`:

```text
null ← [A] ⇄ [B] ⇄ [C] → null
         ▲             ▲
        head          tail
```

Bất biến của danh sách đôi tuyến tính không sentinel:

- Rỗng: `head = tail = null`, `size = 0`.
- Một nút: `head is tail`, đồng thời `head.prev = null` và `tail.next = null`.
- Không rỗng: `head.prev = null`, `tail.next = null`.
- Với mọi cặp nút kề `u, v`, nếu `u.next is v` thì `v.prev is u`, và ngược lại.

Nhờ `tail.prev`, có thể xóa cuối trong **`O(1)`**:

```text
if tail == null:
    báo lỗi danh sách rỗng

oldTail = tail
tail = oldTail.prev

if tail == null:
    head = null               # Vừa xóa nút duy nhất
else:
    tail.next = null

oldTail.prev = null
oldTail.next = null
size = size - 1
```

Đổi lại, mỗi nút cần thêm tham chiếu `prev`, và các thao tác chèn/xóa giữa danh sách phải cập nhật **cả hai hướng**. Trong cách đếm độ phức tạp, đây vẫn là `O(n)` bộ nhớ cho `n` nút, nhưng hằng số bộ nhớ lớn hơn danh sách đơn.

### 8.2. Danh sách vòng (*circular linked list*)

Trong một **danh sách vòng đơn không sentinel**, nút cuối trỏ ngược về đầu:

```text
head → [A] → [B] → [C]
        ▲             │
        └─────────────┘
                     tail
```

Nếu không có nút, ta vẫn có thể quy ước `head = tail = null`. Nhưng **khi không rỗng**, bất biến phải là `tail.next is head`, **không phải** `tail.next == null`. Với một nút, `head is tail` và `head.next is head`.

Vì duyệt theo `next` không bao giờ gặp `null`, vòng lặp duyệt phải dừng khi trở lại `head` hoặc khi đã đếm đủ `size` nút. Dùng vòng `while current != null` của danh sách tuyến tính ở đây sẽ lặp vô hạn nếu danh sách hợp lệ nhưng có vòng.

### 8.3. Nút lính canh (*sentinel/dummy node*)

Một số cài đặt giữ **một nút giả ở đầu** dù danh sách rỗng. Với mô hình danh sách đơn dùng sentinel đầu và con trỏ cuối:

```text
Rỗng:
head ──► [SENTINEL | next=null]
tail ───────────────────┘  (tail is head)
size = 0
```

Ở đây `head` không bao giờ là `null`. Bất biến rỗng **trở thành** `head.next == null`, `tail is head` và `size == 0`. Khi có phần tử, `head` vẫn trỏ sentinel, `head.next` trỏ **nút dữ liệu đầu tiên**, còn `tail` trỏ nút dữ liệu cuối cùng.

Một mô hình danh sách đôi khác dùng **hai sentinel đầu và cuối**, sao cho khi rỗng, `head.next is tail` và `tail.prev is head`. Các sentinel giúp giảm nhánh xử lý biên trong một số phép chèn/xóa, nhưng không thể áp trực tiếp quy tắc `head == null` hay `head is tail` của mô hình không sentinel.

**Trước khi viết code, hãy chọn một mô hình và giữ nhất quán.** Pha trộn bất biến danh sách có sentinel với thuật toán viết cho danh sách không sentinel sẽ tạo lỗi ngay ở trường hợp rỗng.

## 9. Lỗi phổ biến và cách nhận diện

### 9.1. Quên cập nhật `tail` sau khi xóa nút duy nhất

```text
Trước: head ─► [A | null] ◄─ tail, size=1
Sai:   head = null; size=0; tail vẫn trỏ A
Đúng:  head = null; tail = null; size=0
```

Nếu lần thêm sau chỉ kiểm tra `tail != null` rồi nối `tail.next = B`, `B` sẽ không thể đi tới được từ `head`. Trong hệ quản lý bộ nhớ thủ công, nếu `A` đã được giải phóng thì `tail` có thể trở thành con trỏ treo (*dangling pointer*).

### 9.2. Đổi `tail` quá sớm khi thêm cuối

```text
Sai:
    tail = newNode
    tail.next = newNode  # Tự vòng, không nối từ cuối cũ

Đúng:
    oldTail.next = newNode
    tail = newNode
```

Trong nhánh danh sách rỗng, phải gán đồng thời ý nghĩa đầu và cuối cho nút mới. Trong nhánh không rỗng, không được làm mất tham chiếu tới cuối cũ trước khi nối.

### 9.3. Xóa cuối nhưng giữ `tail` trỏ nút đã bị tách

Nếu xóa phần tử cuối bằng cách gán `previous.next = null` nhưng không cập nhật `tail = previous`, từ `head` không còn đi tới được `tail`. Kiểm tra `tail.next == null` **không đủ** để phát hiện lỗi này; phải duyệt từ `head` và xác nhận nút cuối gặp được chính là `tail`.

### 9.4. Nhầm hai phép so sánh

- `head is tail` hoặc so sánh **danh tính nút/con trỏ**: có thể dùng để biết danh sách đang có đúng một nút trong mô hình không sentinel, không vòng.
- `head.value == tail.value`: chỉ so sánh **giá trị dữ liệu**, không nói lên số nút. Hai nút khác nhau có thể cùng chứa một giá trị.

Chẳng hạn danh sách `[5] → [5]` có `head.value == tail.value` nhưng `head` và `tail` là hai nút khác nhau.

### 9.5. Dùng liên kết của nút đã được xóa

Sau khi tách nút khỏi danh sách, các tham chiếu ngoài cấu trúc có thể vẫn giữ nút đó. Với ngôn ngữ có garbage collector, nút chưa nhất thiết được thu hồi nếu còn tham chiếu khác; với C/C++, truy cập con trỏ tới vùng nhớ đã `free/delete` có thể gây *use-after-free*. Quy tắc giải phóng phải phù hợp quyền sở hữu và vòng đời, không chỉ dựa vào việc `size` đã giảm.

### 9.6. Cập nhật ở giữa thao tác trong môi trường đa luồng

Ví dụ, `append` trên danh sách không rỗng cần hai bước `oldTail.next = newNode` và `tail = newNode`. Nếu luồng khác quan sát danh sách ở giữa hai bước mà không có đồng bộ, nó có thể thấy trạng thái tạm thời không thỏa bất biến. Danh sách đơn giản ở bài này **không an toàn đa luồng** nếu nhiều luồng đọc/ghi đồng thời; cần khóa hoặc thuật toán đồng thời được chứng minh riêng.

## 10. Kiểm tra và đánh giá bộ nhớ

Một hàm xác minh bất biến có thể dùng trong giai đoạn phát triển:

1. Nếu `size == 0`, xác minh cả `head` và `tail` bằng `null`.
2. Nếu `size > 0`, xác minh hai con trỏ khác `null` và `tail.next == null`.
3. Duyệt từ `head`, đếm số nút, bảo đảm số nút duyệt không vượt `size` (để phát hiện vòng hoặc lệch đếm sớm).
4. Đảm bảo cuối quá trình đã gặp **đúng `size` nút** và nút cuối đúng là `tail`.
5. Nếu `size == 1`, xác minh `head is tail`; nếu `size >= 2`, xác minh chúng khác nhau.

Chi phí kiểm tra đầy đủ là **`O(n)` thời gian, `O(1)` bộ nhớ phụ** nếu chỉ dùng biến đếm và con trỏ duyệt. Không đưa nó vào đường chạy nóng nếu muốn giữ `append` có chi phí `O(1)`.

### 10.1. Chi phí bộ nhớ của `head` và `tail`

Giả sử mỗi nút chứa giá trị và một tham chiếu `next`; danh sách thêm hai tham chiếu `head` và `tail`, một số đếm `size`. Với `n` nút:

- Metadata của đối tượng danh sách: **`O(1)`**.
- Tổng vùng lưu các nút và tham chiếu: **`O(n)`**.
- Thêm `tail` chỉ làm tăng hằng số của metadata, không đổi độ phức tạp tổng.

Trong ngôn ngữ có GC như Python, khi `head` được đặt thành `None` và không còn tham chiếu mạnh nào đến các nút, chúng có thể trở thành đối tượng đủ điều kiện thu hồi. Trong C/C++ cấp phát thủ công, đặt `head = tail = nullptr` **không tự `delete` các nút**: nếu làm mất đường đến chúng trước khi giải phóng, có thể gây rò rỉ. Khi `clear` trên danh sách sở hữu các nút native, phải duyệt và giải phóng từng nút hoặc dùng cơ chế sở hữu/RAII phù hợp; công việc giải phóng có thể cần **`O(n)`**.

Ngay cả ở runtime có GC, gán hai con trỏ `None` là `O(1)` về số lần cập nhật tham chiếu của cấu trúc, nhưng **không nên suy ra tổng chi phí thu hồi tài nguyên luôn `O(1)`**; công việc giải phóng đối tượng có thể xảy ra ngay hoặc về sau tùy runtime.

## 11. Ứng dụng: queue, stack và hàng chờ tác vụ

Giả sử một nền tảng học tập dùng queue liên kết đơn để xử lý yêu cầu chấm bài theo thứ tự đến:

```text
Ban đầu:
head = tail = null

enqueue(job-A):
head ──┐
       ▼
     [job-A | null]
       ▲
tail ──┘

enqueue(job-B):
head → [job-A] → [job-B | null] ← tail

dequeue():
head → [job-B | null] ← tail

dequeue():
head = tail = null
```

Ở đây `enqueue` nối sau `tail` và `dequeue` lấy `head`. Hai thao tác đều **`O(1)`** với danh sách đơn lưu đủ `head` và `tail`. Trường hợp hàng chờ chuyển từ một công việc về rỗng là điều kiện biên quan trọng nhất của `dequeue`.

Trong stack, quy tắc là vào sau ra trước: `push` thêm ở **đầu** và `pop` lấy ở **đầu**. Không cần `tail` cho hai thao tác chính; nếu vẫn duy trì `tail`, phải cập nhật nó ở trạng thái rỗng/một nút theo cùng bất biến.

Khi hệ thống cần tra công việc nhanh theo ID, danh sách liên kết chỉ tìm tuyến tính `O(n)`. Có thể kết hợp thêm **bảng băm** `id → node`, nhưng lúc đó thao tác xóa phải cập nhật cả bảng băm lẫn danh sách. Đây là một bất biến phụ khác, không giải quyết được chỉ bằng việc có `head` và `tail`.

## 12. Bài tập tự luyện có gợi ý

**Bài 1.** Danh sách ban đầu rỗng. Lần lượt `append(10)`, `append(20)`, `prepend(5)`, `pop_front()`, `pop_front()`, `pop_front()`. Sau mỗi bước hãy ghi `head`, `tail` và `size`.

*Gợi ý:* `[] → [10] → [10,20] → [5,10,20] → [10,20] → [20] → []`. Khi chỉ còn `[20]`, `head is tail`; sau lần xóa cuối, cả hai bằng `null`.

**Bài 2.** Vì sao đoạn mã `tail = node; tail.next = node` không phải là cách nối nút mới vào cuối một danh sách đang có phần tử?

*Gợi ý:* Nó không cập nhật `next` của **nút cuối cũ** và còn tạo tự vòng trên nút mới. Phải nối từ cuối cũ trước, sau đó cập nhật `tail`.

**Bài 3.** Có `head` và `tail` trên danh sách liên kết đơn thì `pop_back` có chắc chắn `O(1)` không?

*Gợi ý:* Không. Muốn thay `tail`, phải biết nút áp cuối. Danh sách đơn không lưu `prev`, nên thường cần đi từ `head`, mất `O(n)`.

**Bài 4.** Một queue vừa lấy phần tử duy nhất ra: `head = null`, `size = 0` nhưng `tail` vẫn trỏ nút cũ. Chỉ ra các bất biến bị phá và một lỗi có thể xảy ra ở lần `enqueue` tiếp theo.

*Gợi ý:* Bất biến rỗng và tính truy cập được của `tail` đều sai. Nếu code nối theo `tail.next`, nút mới có thể không truy cập từ `head`, hoặc truy cập con trỏ treo nếu nút cũ đã bị giải phóng.

**Bài 5.** So sánh điều kiện rỗng của (a) danh sách đơn không sentinel, (b) danh sách đơn có sentinel đầu và `tail=head` khi rỗng, (c) danh sách vòng đơn không sentinel.

*Gợi ý:* (a) `head=tail=null`; (b) `head` trỏ sentinel, `head.next=null`, `tail=head`; (c) có thể `head=tail=null` khi rỗng, nhưng khi có nút thì `tail.next=head`.

**Bài 6.** Viết một hàm `validate()` cho danh sách đơn dùng `head, tail, size`. Vì sao hàm cần xác nhận **nút cuối duyệt được chính là `tail`**, thay vì chỉ kiểm tra `tail.next == null`?

*Gợi ý:* Một `tail` sai vẫn có thể là nút độc lập với `next == null`. Duyệt từ `head` giúp phát hiện `tail` không thuộc chuỗi, phát hiện mất nút và chênh lệch `size`.

## 13. Ghi nhớ trọng tâm

- Với **danh sách đơn không vòng, không sentinel**, trạng thái rỗng có `head = tail = null` và `size = 0`; trạng thái một nút có `head is tail` và `tail.next = null`.
- `head` là **đầu đường duyệt**; `tail` là **chỉ mục đến nút cuối**. Khi không rỗng, nút cuối truy cập được từ `head` phải chính là `tail`.
- **`append`** nối từ `tail` cũ rồi mới cập nhật `tail`; khi rỗng, gán cả `head` và `tail` tới nút mới.
- **`pop_front`** phải đưa `tail` về `null` nếu nút đầu bị xóa là nút cuối.
- Lưu `tail` giúp thêm cuối trong **`O(1)`**, nhưng **không giúp xóa cuối trong `O(1)`** ở danh sách đơn; danh sách đôi có `prev` mới làm được điều đó.
- **Sentinel và danh sách vòng có bất biến rỗng và kết thúc khác**; luôn xác định biến thể trước khi áp dụng điều kiện `null`.

Khi viết bất kỳ thao tác nào trên danh sách liên kết, hãy thử ba trường hợp **rỗng**, **một nút** và **nhiều nút**, rồi kiểm tra `head`, `tail`, đường liên kết từ đầu đến cuối và `size` cùng lúc. Đây là cách thiết kế bất biến đơn giản nhưng hiệu quả để giữ danh sách đúng, tránh mất nút và làm rõ chi phí của từng thao tác.
