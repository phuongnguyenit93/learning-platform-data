# Tiền điều kiện, hậu điều kiện và bất biến biểu diễn

> **Chương: Đặc tả và chi phí**  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một cấu trúc dữ liệu đúng không chỉ trả về kết quả mong đợi trong vài lần chạy thử. Nó còn phải giữ được trạng thái hợp lệ sau **mọi thao tác được phép**. Để diễn đạt và kiểm tra điều đó, ta dùng ba khái niệm: **tiền điều kiện** (*precondition*), **hậu điều kiện** (*postcondition*) và **bất biến biểu diễn** (*representation invariant*).

Đây là nền tảng chung khi xây dựng mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Nó giúp ta trả lời hai câu hỏi khác nhau: “Thao tác này có đúng không?” và “Với cách biểu diễn đã chọn, thao tác này tốn bao nhiêu thời gian, bộ nhớ?”.

## 1. Ba lớp cam kết của một thao tác

Giả sử một queue có sức chứa cố định là `C` và thao tác `enqueue(x)` thêm phần tử `x` vào cuối hàng đợi.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ với `enqueue(x)` |
|---|---|---|
| **Tiền điều kiện** `P` | Điều gì phải đúng **trước** khi gọi để thao tác thành công theo hợp đồng? | Queue chưa đầy: `size < C`. |
| **Hậu điều kiện** `Q` | Nếu thao tác hoàn tất thành công, điều gì phải đúng **sau** khi gọi? | Dãy phần tử mới bằng dãy cũ nối thêm `[x]`; phần tử cũ giữ nguyên thứ tự. |
| **Bất biến biểu diễn** `RI` | Trạng thái nội bộ nào được xem là **hợp lệ** ở ranh giới của các thao tác? | `C > 0`, `0 ≤ head < C`, `0 ≤ size ≤ C`. |

Một thao tác còn phải tôn trọng những phần trạng thái mà nó **không được thay đổi** (*frame condition*). Chẳng hạn `enqueue` không được vô tình đổi sức chứa hoặc thứ tự các phần tử đã có.

Ba khái niệm liên hệ với nhau nhưng không thay thế nhau:

- **Người gọi** có trách nhiệm đáp ứng tiền điều kiện được công bố, hoặc xử lý kết quả lỗi nếu API cho phép gọi trong trạng thái đó.
- **Người cài đặt** có trách nhiệm bảo đảm hậu điều kiện khi thao tác thành công và bảo toàn bất biến biểu diễn.
- **Bất biến biểu diễn** là thuộc tính của cách lưu trữ nội bộ, không phải điều kiện tùy ý đặt lên người dùng. Một queue rỗng vẫn phải là trạng thái hợp lệ.

### 1.1. Đặc tả hình thức bằng bộ ba Hoare

Trong ký hiệu Hoare, `{P} operation {Q}` diễn đạt: nếu `P` đúng lúc bắt đầu và thao tác kết thúc bình thường, thì `Q` phải đúng khi kết thúc. Ký hiệu này mô tả *tính đúng bộ phận*; để chứng minh *tính đúng toàn phần* còn cần chứng minh thao tác kết thúc.

Gọi `s` là trạng thái trước, `s'` là trạng thái sau, `A(s)` là dãy phần tử queue nhìn từ giao diện công khai. Khi đó:

```text
{ RI(s) ∧ |A(s)| < C }
    enqueue(x)
{ RI(s') ∧ A(s') = A(s) ++ [x] ∧ capacity(s') = capacity(s) }

{ RI(s) ∧ |A(s)| > 0 }
    r = dequeue()
{ RI(s') ∧ r = first(A(s)) ∧ A(s') = rest(A(s)) }
```

Ở đây `++` là phép nối dãy; `first` lấy phần tử đầu và `rest` là phần còn lại sau khi bỏ phần tử đầu. Những mệnh đề này nói về **hành vi có thể quan sát**, chưa áp đặt việc cài đặt bằng mảng hay danh sách liên kết.

## 2. Tiền điều kiện: quy định miền gọi hợp lệ

Tiền điều kiện có thể liên quan đến tham số, trạng thái hiện tại, hoặc cả hai.

| Cấu trúc / thao tác | Tiền điều kiện để thành công | Nếu vi phạm |
|---|---|---|
| Mảng `get(i)` | `0 ≤ i < length` | Báo lỗi chỉ số thay vì đọc ngoài phạm vi. |
| Stack `pop()` | `size > 0` | Báo stack rỗng. |
| Queue hữu hạn `enqueue(x)` | `size < capacity` | Báo queue đầy, hoặc API có chính sách tăng dung lượng. |
| Bảng băm `remove(key)` | Nếu API chỉ cho phép xóa khóa tồn tại: `contains(key)` | Có thể báo không tìm thấy; nhiều API lại định nghĩa xóa khóa vắng mặt là hợp lệ. |
| Heap `extract_min()` | `size > 0` | Báo heap rỗng. |
| Đồ thị `add_edge(u, v)` | `u`, `v` là đỉnh hợp lệ nếu API không tự tạo đỉnh | Từ chối cạnh có đỉnh không tồn tại. |

Tiền điều kiện phải theo **hợp đồng của API cụ thể**, không suy ra máy móc từ tên thao tác. Ví dụ, bảng băm có thể chọn `remove(k)` trả về `false` khi khóa không tồn tại. Khi ấy “khóa phải tồn tại” **không** còn là tiền điều kiện; thay vào đó, hậu điều kiện mô tả cả hai trường hợp.

Tương tự, có hai cách phổ biến để thiết kế `pop` trên stack rỗng:

1. **Hợp đồng có tiền điều kiện:** chỉ định `size > 0`; người gọi phải bảo đảm điều kiện này.
2. **Hợp đồng có nhánh lỗi:** cho phép gọi ở mọi trạng thái hợp lệ; nếu rỗng, hàm ném ngoại lệ hoặc trả kết quả biểu diễn “không có phần tử”, đồng thời quy định trạng thái không đổi.

Trong cả hai cách, trạng thái stack rỗng vẫn thỏa bất biến biểu diễn. Việc xử lý lỗi thuộc về hợp đồng của thao tác, không biến một trạng thái dữ liệu bình thường thành trạng thái nội bộ hỏng.

## 3. Hậu điều kiện: mô tả thay đổi có thể quan sát

Hậu điều kiện tốt cần nêu đủ **giá trị trả về**, **nội dung mới**, **thứ tự**, **kích thước** và những phần **phải được giữ nguyên**. Ví dụ với stack trừu tượng đang chứa dãy `[a, b]`, trong đó `b` là đỉnh:

```text
Trước: stack = [a, b]
push(c) thành công  →  stack = [a, b, c]
pop() trả về c      →  stack = [a, b]
```

Chỉ viết “`push` làm `size` tăng 1” là **chưa đủ**: một cài đặt có thể tăng kích thước nhưng làm mất `a`, đảo `a` với `b`, hoặc chèn `c` sai vị trí. Hậu điều kiện phải ràng buộc dãy trừu tượng, chẳng hạn:

```text
push(x):   S_after = S_before ++ [x]
pop():     result = last(S_before)
           S_after = S_before bỏ phần tử cuối
```

Để diễn đạt rõ “trước” và “sau”, ta có thể đặt `old_size`, `old_items` trong đặc tả hoặc dùng `s`, `s'` như ở trên. Đây là giá trị trong **mô hình suy luận**, không nhất thiết là bản sao được tạo ra khi chạy chương trình.

Nếu thao tác có thể thất bại, đặc tả cần nêu **hậu điều kiện của nhánh lỗi**. Với `enqueue` hữu hạn, một lựa chọn nhất quán là “nếu đầy thì ném `OverflowError`, không thay đổi queue”. Không nên mặc định mọi cấu trúc có cùng cách báo lỗi.

## 4. Bất biến biểu diễn: giữ cho bộ nhớ nội bộ có ý nghĩa

Một kiểu dữ liệu trừu tượng (*ADT*) mô tả các giá trị và thao tác từ góc nhìn người dùng. Một **biểu diễn** chọn các trường nội bộ cụ thể để lưu giá trị đó. Bất biến biểu diễn là một vị từ `RI(s)` xác định những trạng thái nội bộ nào hợp lệ.

Chẳng hạn một queue lưu bằng mảng vòng có ba trường:

```text
data : mảng có C ô
head : chỉ số phần tử đầu
size : số phần tử hiện có
```

Ta có thể định nghĩa:

```text
RI(s):
    C = len(data) > 0
    0 ≤ head < C
    0 ≤ size ≤ C

A(s) = [ data[(head + i) mod C] với i = 0, 1, ..., size - 1 ]
```

`A` là **hàm trừu tượng hóa** (*abstraction function*): nó cho biết dãy queue mà người dùng nhìn thấy từ `data`, `head` và `size`. Ví dụ `C = 4`, `head = 3`, `size = 3` thì queue được đọc lần lượt ở các ô `3, 0, 1`.

```text
Chỉ số mảng:    0    1    2    3
data:          [B]  [C]  [ ]  [A]
head = 3 → ô chứa [A]

A(s) = [A, B, C]        size = 3
Vị trí ghi tiếp = (head + size) mod C = 2
```

Một trạng thái có `size = 5` khi `C = 4` không thỏa `RI`, dù mảng vẫn tồn tại trong bộ nhớ. Nếu bỏ phép lấy dư khi tính vị trí ghi tiếp, chương trình cũng có thể truy cập sai chỉ số. `RI` cùng với `A` biến những lỗi này thành các nghĩa vụ kiểm tra và chứng minh cụ thể.

### 4.1. Bất biến không đồng nghĩa với tiền điều kiện

Với queue, `0 ≤ size ≤ C` là bất biến: nó đúng ngay cả khi rỗng hoặc đầy. `size > 0` chỉ là tiền điều kiện thành công của `dequeue`, còn `size < C` là tiền điều kiện thành công của `enqueue`. Không nên đưa `size > 0` vào `RI`, vì như vậy constructor tạo queue rỗng sẽ bị coi là sai.

`RI` cũng khác **bất biến vòng lặp** (*loop invariant*). Bất biến vòng lặp được duy trì trước và sau mỗi lần lặp trong một thuật toán; bất biến biểu diễn mô tả trạng thái hợp lệ của đối tượng tại những thời điểm mà giao diện của nó có thể được quan sát. Một phương thức có thể tạm thay đổi vài trường theo thứ tự khiến `RI` chưa đúng giữa chừng, nhưng phải khôi phục trước khi trả quyền điều khiển hoặc để trạng thái lộ ra. Nếu có callback, ngoại lệ hoặc nhiều luồng cùng quan sát, ranh giới này cần được thiết kế cẩn thận hơn.

## 5. Ví dụ hoàn chỉnh: queue hữu hạn bằng mảng vòng

Ta chọn queue dung lượng cố định để tách bạch đúng/sai và chi phí. Giao diện công khai gồm `enqueue`, `dequeue`, `len`; khi đầy/rỗng thì phương thức ném ngoại lệ và để queue nguyên vẹn.

```python
from typing import Generic, TypeVar, cast

T = TypeVar("T")


class RingQueue(Generic[T]):
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")

        self._data: list[T | None] = [None] * capacity
        self._head = 0
        self._size = 0
        self._check_rep()

    def _check_rep(self) -> None:
        """Kiểm tra bất biến cấu trúc trong lúc phát triển."""
        capacity = len(self._data)
        assert capacity > 0
        assert 0 <= self._head < capacity
        assert 0 <= self._size <= capacity

    def __len__(self) -> int:
        return self._size

    def enqueue(self, value: T) -> None:
        capacity = len(self._data)
        if self._size == capacity:
            raise OverflowError("queue is full")

        tail = (self._head + self._size) % capacity
        self._data[tail] = value
        self._size += 1
        self._check_rep()

    def dequeue(self) -> T:
        if self._size == 0:
            raise IndexError("queue is empty")

        value = self._data[self._head]
        self._data[self._head] = None  # bỏ tham chiếu đến phần tử đã lấy
        self._head = (self._head + 1) % len(self._data)
        self._size -= 1
        self._check_rep()
        return cast(T, value)
```

`cast(T, value)` ở đây chỉ phục vụ hệ thống kiểm tra kiểu tĩnh. Việc phần tử lấy ra thực sự là phần tử đã được thêm vào được bảo đảm bằng logic thao tác và kiểm thử, không phải bởi `cast`. Queue vẫn có thể chứa chính giá trị `None`: `size`, thay vì một ô `None`, quyết định ô nào thuộc dãy phần tử hợp lệ.

### 5.1. Theo dõi một chuỗi thao tác

Với `C = 3`, ta bắt đầu từ queue rỗng:

| Thao tác | `head` | `size` | Queue trừu tượng `A(s)` |
|---|---:|---:|---|
| Khởi tạo | 0 | 0 | `[]` |
| `enqueue("A")` | 0 | 1 | `[A]` |
| `enqueue("B")` | 0 | 2 | `[A, B]` |
| `dequeue()` trả `A` | 1 | 1 | `[B]` |
| `enqueue("C")` | 1 | 2 | `[B, C]` |
| `enqueue("D")` | 1 | 3 | `[B, C, D]` |
| `dequeue()` trả `B` | 2 | 2 | `[C, D]` |

Ở bước thêm `D`, vị trí ghi là `(head + size) mod C = (1 + 2) mod 3 = 0`. Dù chỉ số quay về đầu mảng, thứ tự FIFO không đổi.

### 5.2. Lập luận bảo toàn bất biến

Để chứng minh một cấu trúc dữ liệu luôn hợp lệ, thường dùng hai bước quy nạp:

**Bước cơ sở — constructor:** `capacity > 0`, `len(data) = capacity`, `head = 0`, `size = 0`. Do đó `RI` đúng và `A(s) = []`.

**Bước duy trì — từng thao tác công khai:** giả sử `RI` đúng trước lời gọi.

- Với `enqueue`, điều kiện thành công `size < C` bảo đảm `tail = (head + size) mod C` thuộc `[0, C-1]` và nằm ngoài `size` ô đang chứa phần tử logic. Ghi `value` vào `tail` rồi tăng `size` sẽ cho `A(s') = A(s) ++ [value]`. Vì `size + 1 ≤ C` và `head` không đổi, `RI` vẫn đúng.
- Với `dequeue`, điều kiện thành công `size > 0` bảo đảm ô `head` là phần tử đầu. Sau khi đọc ô đó, dời `head` thêm một vị trí theo modulo và giảm `size`, các ô logic còn lại vẫn đúng thứ tự. Vì `0 ≤ size - 1 < C` và `head` mới vẫn trong `[0, C-1]`, `RI` được bảo toàn.
- Nếu đầy hoặc rỗng, kiểm tra lỗi xảy ra **trước khi thay đổi trường nội bộ**, nên nhánh ném ngoại lệ cũng để trạng thái hợp lệ như cũ.

Đây là lý do việc “kiểm tra biên trước, cập nhật trường sau” quan trọng. Một lỗi như tính `tail = head + size` mà quên `% capacity` có thể chỉ lộ ra khi queue đã xoay vòng; chỉ thử thêm rồi lấy trên queue chưa xoay sẽ không đủ.

### 5.3. Chi phí thời gian và bộ nhớ

| Thao tác | Thời gian | Bộ nhớ phụ của thao tác | Lý do |
|---|---|---|---|
| `RingQueue(capacity)` | `O(C)` | `O(C)` cho mảng lưu trữ | Khởi tạo `C` ô. |
| `enqueue` | `O(1)` | `O(1)` | Tính chỉ số, ghi một ô, tăng một biến. |
| `dequeue` | `O(1)` | `O(1)` | Đọc/xóa một ô, dời chỉ số, giảm một biến. |
| `len` | `O(1)` | `O(1)` | Trả về trường `_size`. |

Các cận trên giả định phép truy cập mảng theo chỉ số có chi phí hằng số và `_check_rep` chỉ kiểm tra vài trường như trong mã. Nếu biến `_check_rep` thành một lượt duyệt toàn mảng `O(C)` rồi gọi sau **mọi** thao tác, chi phí chạy thực tế của `enqueue`/`dequeue` khi bật kiểm tra sẽ trở thành `O(C)`. `assert` của Python cũng có thể bị loại bỏ khi chạy với chế độ tối ưu (`-O`), nên không dùng nó thay cho kiểm tra tham số bắt buộc của API.

## 6. Bất biến đặc trưng của các cấu trúc dữ liệu khác

Không tồn tại một bộ bất biến chung cho mọi biểu diễn. Các điều kiện phải bắt nguồn từ **ý nghĩa** của cấu trúc và những trường thực sự được cài đặt.

| Cấu trúc | Ví dụ bất biến biểu diễn | Thao tác cần bảo toàn |
|---|---|---|
| **Mảng động** | `0 ≤ size ≤ capacity`, vùng lưu có ít nhất `capacity` ô; các phần tử logic nằm ở các vị trí `0..size-1`. | `append`, `insert`, `remove`, mở rộng dung lượng. |
| **Danh sách liên kết đơn** | Nếu rỗng thì `head = null`; các nút đi từ `head` không tạo chu trình; `size` bằng số nút tới được. Nếu lưu `tail`, nó phải là nút cuối. | Thêm/xóa nút, nối hoặc cắt liên kết. |
| **Stack** | Với stack trên mảng: `0 ≤ top ≤ capacity` nếu `top` là số phần tử; đỉnh trừu tượng tương ứng với phần tử cuối trong vùng đang dùng. | `push`, `pop`. |
| **Queue** | Với mảng vòng: giới hạn `head`, `size` và cách đọc theo modulo như ví dụ trên. | `enqueue`, `dequeue`. |
| **Bảng băm** | Mỗi khóa logic được biểu diễn đúng một lần; phần tử nằm ở bucket phù hợp với hàm băm và chính sách xử lý va chạm; `size` khớp số mục còn hiệu lực. | `put`, `get`, `remove`, `rehash`. |
| **Cây tìm kiếm nhị phân (BST)** | Không có chu trình; mỗi nút có cây con hợp lệ; khóa ở cây con trái/ phải tuân quy tắc thứ tự và quy định khóa trùng đã chọn. | `insert`, `delete`, phép quay khi cân bằng. |
| **Binary heap** | Cây nhị phân có dạng gần hoàn chỉnh khi biểu diễn bằng mảng; với min-heap, khóa tại cha `≤` khóa tại các con. | `insert`, `extract_min`, `heapify`. |
| **Đồ thị** | Mỗi cạnh tham chiếu tới đỉnh hợp lệ; nếu biểu diễn đồ thị vô hướng bằng danh sách kề, quan hệ kề giữa `u` và `v` phải đối xứng theo chính sách lưu đã chọn. | Thêm/xóa đỉnh, thêm/xóa cạnh. |

**Phân biệt bất biến đúng đắn với điều kiện hiệu năng:** Hệ số tải `size / capacity` của bảng băm là một yếu tố quan trọng để duy trì hiệu suất, nhưng một ngưỡng như “không vượt 0,75” chỉ là bất biến của **chính sách cài đặt cụ thể** nếu mã cam kết tự mở rộng khi vượt ngưỡng. Một bảng băm có hệ số tải cao vẫn có thể lưu đúng mọi khóa nhưng tra cứu chậm hơn. Tương tự, BST có thứ tự đúng chưa chắc cân bằng: trên một cây lệch, tìm kiếm có thể tốn `O(n)` thay vì `O(log n)`.

**Không áp đặt thuộc tính ngoài hợp đồng:** Một đồ thị tổng quát không bắt buộc liên thông, không bắt buộc vô hướng và có thể cho phép hoặc cấm khuyên/cạnh song song. Các quy tắc này chỉ trở thành bất biến khi kiểu đồ thị đã chọn có cam kết tương ứng.

## 7. Thiết kế đặc tả và kiểm tra tính đúng theo một quy trình

Khi xây dựng một cấu trúc dữ liệu mới, có thể thực hiện theo thứ tự sau:

1. **Xác định ADT:** người dùng quan sát những giá trị nào, thao tác nào và thứ tự có quan trọng không? Ví dụ queue là một dãy với quy tắc vào cuối, ra đầu.
2. **Chọn biểu diễn:** mảng liên tục, mảng vòng, các nút liên kết, bucket bảng băm, mảng heap hay danh sách kề. Ghi rõ từng trường nội bộ và ý nghĩa của nó.
3. **Viết `RI` và hàm trừu tượng hóa `A`:** trạng thái nào hợp lệ và trạng thái đó đại diện cho giá trị ADT nào? Bảo đảm constructor tạo được trạng thái hợp lệ.
4. **Viết hợp đồng cho từng thao tác:** tiền điều kiện, hậu điều kiện thành công, giá trị trả về, điều kiện không đổi và nhánh lỗi nếu có.
5. **Chứng minh duy trì:** giả sử `RI` trước mỗi thao tác, phân tích từng nhánh để cho thấy `RI` và hậu điều kiện đúng sau thao tác. Với vòng lặp nội bộ, bổ sung bất biến vòng lặp nếu cần.
6. **Đánh giá chi phí:** đếm truy cập mảng, lần theo liên kết, số lần so sánh, cấp phát và số phần tử phải duyệt. Nếu một cận độ phức tạp đòi hỏi điều kiện bổ sung (ví dụ cây cân bằng), ghi rõ giả định ấy.
7. **Kiểm thử theo mô hình:** so sánh kết quả với một mô hình đơn giản đáng tin cậy, đặc biệt qua nhiều chuỗi thao tác xen kẽ và các trường hợp biên.

Ví dụ kiểm thử ngắn cho `RingQueue`:

```python
q = RingQueue[str](3)
q.enqueue("A")
q.enqueue("B")
assert q.dequeue() == "A"
q.enqueue("C")
q.enqueue("D")  # ghi vào ô chỉ số 0 sau khi vòng lại
assert [q.dequeue(), q.dequeue(), q.dequeue()] == ["B", "C", "D"]
assert len(q) == 0

try:
    q.dequeue()
except IndexError:
    assert len(q) == 0  # nhánh lỗi không đổi trạng thái
else:
    raise AssertionError("dequeue phải báo lỗi khi rỗng")
```

Với kiểm thử dài hơn, có thể dùng `collections.deque` làm mô hình: thực hiện cùng một chuỗi thêm/lấy được sinh ngẫu nhiên trên cả hai cấu trúc, rồi so sánh phần tử trả về và dãy phần tử quan sát được. Cần kiểm tra riêng trường hợp queue đầy vì mô hình chuẩn có thể không áp dụng giới hạn dung lượng giống cài đặt đang kiểm thử.

Kiểm thử giúp phát hiện lỗi nhưng không tự chứng minh tính đúng cho **mọi** đầu vào. Lập luận quy nạp trên constructor và các thao tác là phần bổ sung quan trọng, đặc biệt với cấu trúc có nhiều liên kết như cây hoặc danh sách kép.

## 8. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu và sửa đúng |
|---|---|
| “`size > 0` là bất biến của stack.” | Stack rỗng hợp lệ; đây là tiền điều kiện để `pop` trả về phần tử. |
| “Sau `insert`, `size` tăng 1 là đủ.” | Cần chứng minh giá trị được chèn đúng chỗ, dữ liệu cũ được giữ nguyên theo hợp đồng và `RI` còn đúng. |
| “Bất biến phải đúng sau từng dòng lệnh.” | Thông thường phải đúng tại những ranh giới quan sát được; trạng thái trung gian có thể tạm chưa hợp lệ nếu được che giấu an toàn và khôi phục trước khi thoát. |
| “Cây BST luôn tìm kiếm `O(log n)`.” | Bất biến thứ tự không hàm ý cân bằng; cần thêm điều kiện cân bằng hoặc giả thiết phân bố đầu vào. |
| “Kiểm tra `assert RI` là đủ để bảo đảm đúng.” | Một bất biến cấu trúc có thể bỏ sót lỗi về thứ tự/giá trị; cần hậu điều kiện và kiểm thử hành vi theo ADT. |
| “Thêm `RI` vào cuối hàm không làm đổi độ phức tạp.” | Nếu kiểm tra duyệt toàn bộ cấu trúc sau mỗi thao tác, chính việc kiểm tra có thể chi phối chi phí thực thi. |

## 9. Tự luyện tập

**Bài 1 — Stack mảng hữu hạn.** Một stack lưu `data` có `C` ô và `size` phần tử, phần tử đỉnh ở `data[size - 1]`. Viết `RI`, tiền điều kiện và hậu điều kiện của `push(x)` và `pop()`; chỉ rõ nhánh stack đầy/rỗng.

**Gợi ý đáp án:** `C > 0`, `0 ≤ size ≤ C`; giá trị trừu tượng `S = data[0:size]`. `push(x)` thành công nếu `size < C`, hậu điều kiện `S' = S ++ [x]`; `pop()` thành công nếu `size > 0`, trả phần tử cuối `S` và để `S'` bằng `S` bỏ phần tử cuối. Nhánh lỗi nên nêu rõ có giữ nguyên trạng thái hay không.

**Bài 2 — Danh sách liên kết.** Danh sách đơn có `head`, `tail`, `size`. Nếu xóa nút cuối nhưng quên đặt `tail = null` khi `size` về 0 thì vi phạm bất biến nào? Vì sao chỉ kiểm tra `size ≥ 0` không phát hiện được?

**Gợi ý đáp án:** trạng thái rỗng phải có `head = tail = null`; `tail` cũng phải trỏ đúng nút cuối khi danh sách không rỗng. `size ≥ 0` không ràng buộc các liên kết nên quá yếu.

**Bài 3 — Bảng băm.** Một bảng băm dùng chaining. Khi tăng số bucket từ `m` lên `2m`, vì sao không thể chỉ cấp phát mảng bucket mới và giữ nguyên chỉ số bucket cũ?

**Gợi ý đáp án:** vị trí logic của khóa thường phụ thuộc `hash(key) mod m`; đổi `m` có thể đổi bucket của khóa. `rehash` phải phân phối lại các mục sao cho bất biến “khóa nằm trong bucket đúng với kích thước mới” tiếp tục đúng. Chi phí một lần `rehash` thường là `O(n)` với `n` mục.

**Bài 4 — Bất biến và độ phức tạp.** Một min-heap thỏa quy tắc cha không lớn hơn con nhưng được lưu trong một cây nhị phân có hình dạng tùy ý. Có đủ cơ sở để kết luận `extract_min` tốn `O(log n)` không?

**Gợi ý đáp án:** chưa đủ. Cần tính chất hình dạng gần hoàn chỉnh (hoặc một giới hạn chiều cao tương đương) để đường điều chỉnh từ gốc xuống lá có độ dài `O(log n)`.

---

**Điểm cần nắm:** Tiền điều kiện xác định khi nào thao tác được gọi thành công, hậu điều kiện xác định kết quả phải đạt, còn bất biến biểu diễn xác định trạng thái nội bộ hợp lệ. Viết đủ cả ba, cùng hàm trừu tượng hóa và các giả định về biểu diễn, giúp kiểm chứng thao tác và phân tích chi phí một cách có căn cứ.
