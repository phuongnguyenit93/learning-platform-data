# Tràn, rỗng và lựa chọn chính sách xử lý lỗi

Một ngăn xếp (*stack*) tuân theo nguyên tắc **vào sau, ra trước** (*Last In, First Out – LIFO*). Nguyên tắc này rất dễ hiểu khi stack chứa vài phần tử, nhưng triển khai đúng còn đòi hỏi xác định hành vi tại hai ranh giới: **lấy dữ liệu khi stack rỗng** (*underflow*) và **thêm dữ liệu khi không còn sức chứa** (*overflow*). Nếu không quy định trước các trường hợp này, cùng một chương trình có thể lúc ném ngoại lệ, lúc trả về giá trị mơ hồ, hoặc âm thầm làm mất dữ liệu.

Bài học thuộc chương **Ngăn xếp** trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, nhấn mạnh **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ** khi lựa chọn cấu trúc phù hợp. Ở đây, ta sẽ phân tích cách mô tả lỗi tại biên của stack, lựa chọn chính sách ứng xử trong từng bài toán và kiểm tra rằng **stack vẫn hợp lệ sau thao tác thành công lẫn thao tác thất bại**.

## 1. Trước hết phải định nghĩa hợp đồng của stack

Một stack có các thao tác cơ bản:

| Thao tác | Ý nghĩa | Điều kiện thông thường |
| --- | --- | --- |
| `push(x)` | Đặt `x` lên đỉnh | Thành công nếu còn sức chứa hoặc có thể cấp phát thêm |
| `pop()` | Lấy và loại phần tử ở đỉnh | Stack không rỗng |
| `peek()` / `top()` | Đọc phần tử ở đỉnh nhưng không loại khỏi stack | Stack không rỗng |
| `is_empty()` | Kiểm tra stack có rỗng không | Luôn có thể gọi |
| `size()` | Đếm số phần tử hiện tại | Luôn có thể gọi |
| `is_full()` | Kiểm tra đã đầy chưa | Chỉ có ý nghĩa rõ ràng khi quy định sức chứa hữu hạn |

**Đặc tả hành vi (*contract*)** cần nêu rõ điều kiện trước (*precondition*), điều kiện sau (*postcondition*) và kết quả lỗi. Chẳng hạn:

- Nếu `push(x)` thành công, `size` tăng đúng `1`, `x` trở thành đỉnh mới và thứ tự các phần tử trước đó không đổi.
- Nếu `pop()` thành công, nó trả phần tử đỉnh cũ, `size` giảm đúng `1`, phần tử dưới nó trở thành đỉnh mới.
- Nếu `peek()` thành công, nó trả hoặc cho phép quan sát đỉnh mà **không làm thay đổi** stack.
- Nếu một thao tác không thể thực hiện, chính sách lỗi phải xác định **cách báo lỗi và trạng thái stack sau đó**.

Trong ứng dụng có thể lưu cả `None`, `null`, `0`, `false` hoặc chuỗi rỗng như dữ liệu hợp lệ, **không được dùng các giá trị ấy để biểu thị lỗi nếu không có cơ chế phân biệt**.

### 1.1. Nhìn stack dưới dạng dãy

Giả sử từ đáy tới đỉnh, stack chứa dãy `S = [A, B, C]`:

```text
       ĐỈNH
         ▼
       ┌───┐
       │ C │  ← phần tử được pop trước
       ├───┤
       │ B │
       ├───┤
       │ A │
       └───┘
        ĐÁY
```

Các thao tác đúng phải bảo đảm:

```text
push(D): [A, B, C]  → [A, B, C, D]
pop():  [A, B, C]  → [A, B]       trả C
peek(): [A, B, C]  → [A, B, C]    trả C
```

**Bất biến LIFO** không cho phép tùy ý loại phần tử giữa hoặc bỏ phần tử cũ khi đầy mà vẫn gọi đó là thao tác stack tiêu chuẩn.

## 2. Bất biến của stack dùng mảng cố định

Với stack có sức chứa `C` phần tử, dùng mảng `data[0..C-1]` và biến `n` biểu thị **số phần tử hiện có**. Ta chọn quy ước `n` đồng thời là **chỉ số ô trống tiếp theo**:

\[
0 \le n \le C.
\]

- Khi **rỗng**: `n = 0`; không tồn tại chỉ số đỉnh hợp lệ.
- Khi **không rỗng**: đỉnh nằm ở `data[n-1]`.
- Khi **đầy**: `n = C`; không còn vị trí hợp lệ để ghi `data[n]`.
- Các ô `data[0] ... data[n-1]` chứa các phần tử logic theo thứ tự từ đáy đến đỉnh; các ô còn lại **không thuộc stack về mặt logic**.

Với `C = 3`:

```text
Rỗng (n=0)             Một phần tử (n=1)       Đầy (n=3)
┌───┬───┬───┐           ┌───┬───┬───┐           ┌───┬───┬───┐
│ _ │ _ │ _ │           │ A │ _ │ _ │           │ A │ B │ C │
└───┴───┴───┘           └───┴───┴───┘           └───┴───┴───┘
  n=0                     n=1                     n=3
                                                     ↑
                                               đỉnh ở n-1=2
```

**Không được nhầm hai quy ước phổ biến về `top`:**

1. `top` là **chỉ số phần tử đỉnh**: khi rỗng `top = -1`; khi đầy `top = C-1`.
2. `top` là **chỉ số ô trống tiếp theo** (bằng `size`): khi rỗng `top = 0`; khi đầy `top = C`.

Cả hai quy ước đều hợp lệ, nhưng **phải dùng nhất quán** trong `push`, `pop`, `peek` và kiểm tra đầy/rỗng. Phần còn lại dùng `n=size`.

### 2.1. Đặc tả phép `push` và `pop`

```text
push(x):
    if n == C:
        xử lý OVERFLOW theo chính sách
        không ghi data[n]
    else:
        data[n] = x
        n = n + 1

pop():
    if n == 0:
        xử lý UNDERFLOW theo chính sách
        không đọc data[-1] như đỉnh
    else:
        n = n - 1
        result = data[n]
        xóa tham chiếu data[n] nếu cần
        return result
```

Trong mô hình tuần tự, nếu báo lỗi bằng ngoại lệ hoặc trạng thái thất bại, một hợp đồng dễ kiểm chứng là **không đổi dãy phần tử logic của stack**. Đây là lựa chọn tốt cho hầu hết ứng dụng, vì người gọi có thể xử lý lỗi mà không phải đoán stack đã bị sửa đến đâu.

## 3. Underflow: đọc hoặc xóa đỉnh khi stack rỗng

**Stack underflow** xảy ra khi yêu cầu `pop` hoặc `peek` nhưng stack **không có phần tử**. Ví dụ:

```text
S = []
S.pop()   → lỗi: không có phần tử để trả
S.peek()  → lỗi: không có đỉnh để đọc
```

Đây là lỗi **về trạng thái logic của cấu trúc dữ liệu**; không có nghĩa bộ nhớ đã bị thiếu. Trong C/C++ với code tự viết, nếu bỏ qua kiểm tra này, chương trình có thể đọc chỉ số `-1` hoặc vị trí không hợp lệ, gây *undefined behavior*; với Python, thao tác `list.pop()` trên list rỗng ném `IndexError`.

### 3.1. Một underflow có thể là lỗi lập trình hoặc điều kiện nghiệp vụ bình thường

- Bộ phân tích cú pháp cố lấy dấu ngoặc mở từ stack rỗng khi gặp `')'`: có thể báo đầu vào sai; đây là **lỗi dữ liệu** dự kiến.
- Chương trình xử lý undo khi người dùng chưa thao tác gì: nút Undo thường nên **bị vô hiệu hóa** hoặc `try_pop` trả trạng thái không có dữ liệu, chứ không làm ứng dụng dừng.
- Một thuật toán đệ quy mô phỏng bằng stack giả định luôn có đỉnh, nhưng lại `pop` lúc rỗng: đây có thể là **lỗi bất biến nội bộ** cần phát hiện sớm.

Chính sách lỗi phụ thuộc ai chịu trách nhiệm điều kiện tiên quyết: dữ liệu người dùng, API phục vụ nhiều bên hay thuật toán nội bộ đã chứng minh trạng thái.

### 3.2. Vì sao giá trị sentinel dễ gây mơ hồ?

Đoạn mã dưới đây **không đủ an toàn nếu `None` là dữ liệu hợp lệ**:

```python
def ambiguous_pop(stack):
    if not stack:
        return None
    return stack.pop()

print(ambiguous_pop([]))       # None: thất bại
print(ambiguous_pop([None]))   # None: thành công lấy dữ liệu None
```

Người gọi không thể biết `None` biểu thị một phần tử thật hay lỗi rỗng. Một phương án là trả về **hai thành phần** `(success, value)`; phương án khác là dùng ngoại lệ hoặc kiểu `Result/Option` có **nhánh thành công và thất bại** phân biệt rõ.

## 4. Overflow: stack đã đầy hoặc không thể tăng dung lượng

Trong **stack giới hạn cố định**, `push` khi `n == C` gây **tràn sức chứa**. Đây là trạng thái **hoàn toàn dự đoán được** nếu cấu trúc có dung lượng công khai:

```text
capacity = 3
push(A) → [A]
push(B) → [A, B]
push(C) → [A, B, C]
push(D) → overflow: không có ô thứ tư
```

Theo hợp đồng bảo toàn nội dung khi thất bại, stack vẫn là `[A, B, C]`; `D` **không được thêm**.

### 4.1. Stack động không thực sự “vô hạn”

Với stack cài bằng mảng động, khi đầy vùng nhớ hiện tại, chương trình có thể **tăng capacity và sao chép/di chuyển phần tử**. Nếu hệ thống còn tài nguyên và policy cho phép, `push` vẫn thành công. Dù vậy stack động **không có dung lượng vô hạn**:

- Cấp phát bộ nhớ có thể thất bại hoặc chạm giới hạn heap/budget/quota.
- Kích thước chỉ số, giới hạn của container hay môi trường thực thi có thể bị vượt.
- Một lần mở rộng có thể tốn thời gian đáng kể và tạm thời giữ cả vùng nhớ cũ/mới.

**Hết dung lượng theo hợp đồng** và **hết bộ nhớ thực tế** là hai loại lỗi khác nhau. Chúng có thể cần thông điệp, xử lý và mã lỗi khác nhau; không nên tự động coi mọi lỗi cấp phát là “stack full” đã được dự liệu.

### 4.2. Tràn ngăn xếp lời gọi (*call stack overflow*) là một vấn đề khác

Khi một hàm gọi hàm khác, môi trường thực thi thường giữ các khung lời gọi (*call frames*) trên **call stack** do runtime/quy trình quản lý. Đệ quy quá sâu có thể vượt giới hạn hoặc làm cạn tài nguyên dành cho call stack:

```python
def recurse_forever():
    return recurse_forever()

# Không gọi ví dụ này: minh họa đệ quy không có điều kiện dừng.
```

Python thường ném `RecursionError` khi đạt giới hạn đệ quy do runtime đặt; với môi trường C/C++ hoặc mã native khác, tràn call stack có thể gây crash hoặc hành vi không an toàn. **Đây không phải** điều kiện `size == capacity` của một stack do ta tự tạo trên heap.

Một DFS đệ quy đi theo đường sâu `d` dùng `O(d)` không gian khung lời gọi. Chuyển sang DFS lặp với stack tường minh giúp **kiểm soát cách lưu và báo lỗi dung lượng**, nhưng vẫn cần `O(d)` bộ nhớ phụ trong trường hợp sâu; không tự loại bỏ giới hạn tài nguyên.

## 5. Các chính sách xử lý lỗi thường gặp

Không có chính sách duy nhất đúng cho mọi stack. Hãy chọn và ghi thành **hợp đồng của API** trước khi triển khai.

| Chính sách | Khi tràn/rỗng | Khi nào phù hợp | Điều cần tránh |
| --- | --- | --- | --- |
| **Ném ngoại lệ** (*exception*) | `push` đầy ném lỗi; `pop/peek` rỗng ném lỗi | Điều kiện bất thường hoặc vi phạm precondition của API | Dùng ngoại lệ cho đường điều khiển xảy ra liên tục mà không chủ đích |
| **Trả kết quả có trạng thái** (*try/Result*) | `try_push` trả `False`; `try_pop` trả `(False, ...)` | Full/empty là kết quả thường xuyên, vòng lặp cần tự quyết định | Dùng một giá trị dữ liệu hợp lệ làm dấu hiệu lỗi |
| **Kiểm tra trước thao tác** | `is_full/is_empty`, rồi gọi thao tác | Mã tuần tự, UI muốn disable nút | Tưởng kiểm tra trước là đủ cho môi trường đồng thời |
| **Tự mở rộng** | Tăng capacity khi thêm và còn tài nguyên | Stack động không bị giới hạn cố định | Quên giới hạn memory budget và xử lý lỗi cấp phát |
| **Chặn/chờ có timeout** | Đợi tới khi điều kiện thay đổi | Một số cấu trúc có đồng bộ và điều kiện vận hành cụ thể | Chờ vô hạn, deadlock, đổi semantics ngoài ý muốn |
| **Từ chối thao tác / backpressure** | Giữ stack cũ, báo caller giảm tốc/đợi | Khi cần giới hạn tải hoặc bộ nhớ | Âm thầm loại dữ liệu mà caller tưởng đã lưu |
| **Dừng nhanh khi vi phạm bất biến nội bộ** | Assertion hoặc lỗi lập trình rõ ràng | Điều kiện không thể xảy ra nếu code đúng | Dùng assertion thay xử lý dữ liệu bên ngoài không tin cậy |

### 5.1. Tính chất mong muốn khi một thao tác thất bại

Với phần lớn stack cơ bản, nên đặt các yêu cầu sau:

1. **Không mất dữ liệu cũ:** `push` thất bại không thay đổi `size` và thứ tự phần tử.
2. **Không tạo giá trị giả:** `pop` thất bại không giả vờ lấy được một phần tử.
3. **Có thể quan sát nguyên nhân:** phân biệt `EMPTY`, `FULL`, `ALLOCATION_FAILURE` hoặc lỗi input nếu cần.
4. **Được phép thử lại:** sau lỗi theo hợp đồng, stack vẫn thỏa bất biến và có thể tiếp tục dùng.
5. **Không hứa quá mức:** nếu `push` có thể gọi constructor/move phức tạp hoặc allocator ném lỗi, phải nêu rõ mức bảo đảm an toàn ngoại lệ của cài đặt cụ thể.

### 5.2. Khi nào không nên “tự bỏ phần tử cũ”?

Một số bộ đệm vòng có chính sách ghi đè phần tử cũ khi đầy. **Đây không còn là hành vi `push` của stack LIFO tiêu chuẩn nếu không được đặc tả riêng.** Ví dụ stack đang là `[A, B, C]`, `push(D)` mà âm thầm bỏ `A` thành `[B, C, D]` sẽ khiến thao tác Undo không thể quay về hành động `A`.

Nếu sản phẩm **cố ý** dùng lịch sử hữu hạn (chỉ lưu `K` thao tác undo gần nhất), có thể gọi đó là **bounded history stack** với chính sách *evict oldest*. Khi đó phải nói rõ thao tác này được thiết kế khác stack giới hạn cố định và cách loại phần tử cũ có thể cần thêm cấu trúc như deque, buffer vòng hoặc cơ chế quản lý vùng lưu.

### 5.3. Chặn đợi không tự nhiên với một stack thuần túy

Một stack có thể được bọc trong một hệ đồng bộ để chờ khi rỗng hoặc đầy. Tuy nhiên, khi người dùng yêu cầu xử lý tác vụ theo thứ tự đến và muốn producer bị chặn khi hệ thống đầy, **queue có backpressure** thường phù hợp hơn stack vì stack xử lý tác vụ đến sau trước. Chọn stack chỉ khi thứ tự LIFO thật sự là yêu cầu.

Chờ chỉ có nghĩa khi **có bên khác** có thể thêm/lấy phần tử và có cơ chế báo thức đúng. Một luồng độc lập tự chờ `pop()` trên stack rỗng mà không bao giờ có producer sẽ bị kẹt. Đừng gắn `sleep/retry` vô hạn vào một lỗi mà không có mô hình tiến triển.

## 6. Cài đặt stack hữu hạn và hai kiểu API trong Python

Đoạn mã sau dùng một **mảng có sức chứa cố định**. Nó minh họa hai kiểu báo lỗi trên cùng một cấu trúc: ngoại lệ (`push/pop/peek`) và trả trạng thái (`try_push/try_pop/try_peek`).

```python
class BoundedStack:
    def __init__(self, capacity: int):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity phải là số nguyên dương")

        self._capacity = capacity
        self._data = [None] * capacity
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    def is_full(self):
        return self._size == self._capacity

    def push(self, value):
        if self.is_full():
            raise OverflowError("stack đã đầy")

        self._data[self._size] = value
        self._size += 1

    def pop(self):
        if self.is_empty():
            raise IndexError("không thể pop stack rỗng")

        self._size -= 1
        value = self._data[self._size]
        self._data[self._size] = None  # Bỏ tham chiếu cũ khi lấy ra
        return value

    def peek(self):
        if self.is_empty():
            raise IndexError("không thể peek stack rỗng")
        return self._data[self._size - 1]

    def try_push(self, value):
        if self.is_full():
            return False
        self.push(value)
        return True

    def try_pop(self):
        if self.is_empty():
            return (False, None)
        return (True, self.pop())

    def try_peek(self):
        if self.is_empty():
            return (False, None)
        return (True, self.peek())

    def snapshot(self):
        """Bản sao phần tử logic, từ đáy đến đỉnh."""
        return self._data[:self._size]


s = BoundedStack(2)
assert s.is_empty()
assert s.try_pop() == (False, None)

assert s.try_push(None) is True
assert s.try_push("B") is True
assert s.is_full()
assert s.try_push("C") is False
assert s.snapshot() == [None, "B"]

assert s.try_peek() == (True, "B")
assert s.try_pop() == (True, "B")
assert s.try_pop() == (True, None)  # None ở đây là dữ liệu THẬT
assert s.try_pop() == (False, None) # Thất bại, tách bằng cờ False
assert s.is_empty()
```

### 6.1. Phân tích các bất biến của mã

- `_size` luôn trong khoảng `[0, _capacity]`.
- `_data[0:_size]` là dãy dữ liệu logic từ đáy lên đỉnh.
- `push` kiểm tra đầy **trước khi ghi**; nếu đầy thì ném `OverflowError` và không thay đổi stack.
- `pop` kiểm tra rỗng **trước khi giảm kích thước**; nếu rỗng thì ném `IndexError` và không thay đổi stack.
- `peek` chỉ trả giá trị, **không lấy phần tử ra**.
- `try_pop` và `try_peek` trả tuple gồm cờ thành công cùng giá trị, nên không nhầm dữ liệu `None` với rỗng.
- Gán lại ô đã `pop` thành `None` giúp một stack còn sống lâu không giữ các đối tượng đã lấy ra thông qua mảng nội bộ.

Các phương thức `push/pop/peek` đều có chi phí **`O(1)`** trong mô hình đọc/ghi ô mảng cố định; `snapshot` tạo bản sao `n` phần tử nên **`O(n)`** thời gian và bộ nhớ phụ. Stack có sẵn `C` ô nên dùng **`O(C)`** bộ nhớ cấp phát ngay khi tạo, bất kể `size` hiện tại.

**Giới hạn của ví dụ:** không có đồng bộ đa luồng; có một bước cấp phát mảng `[None] * capacity` lúc khởi tạo, bản thân bước đó có thể thất bại nếu thiếu bộ nhớ. Đây là stack chặn cố định, không tự mở rộng.

### 6.2. API ngoại lệ và API `try_` có thể cùng tồn tại

Một số chương trình muốn lỗi được xử lý ở nơi gọi cao hơn:

```python
s = BoundedStack(1)
try:
    s.pop()
except IndexError as error:
    print("Không có phần tử:", error)

s.push("A")
try:
    s.push("B")
except OverflowError as error:
    print("Không thể thêm:", error)

assert s.snapshot() == ["A"]  # Thao tác thất bại không làm mất A
```

Những chương trình xem full/empty là **nhánh điều khiển bình thường** có thể chọn `try_push` và `try_pop`, hạn chế lạm dụng ngoại lệ trên đường chạy thường xuyên. Cả hai cách đều đúng khi **người gọi biết hợp đồng và kiểm tra kết quả**.

## 7. Stack động: tăng dung lượng và báo lỗi tài nguyên

Nếu không muốn giới hạn cố định, Python `list` tự hỗ trợ thao tác ở cuối:

```python
stack = []
stack.append("A")             # push
stack.append("B")

top = stack[-1]               # peek, nếu không rỗng
value = stack.pop()           # pop = "B"
assert top == value == "B"
```

Với triển khai mảng động tăng dung lượng theo cấp số nhân, `push` thường có **`O(1)` khấu hao**, nhưng một lần phải cấp phát/sao chép có thể tốn `O(n)`. `pop` ở cuối thường `O(1)` trong phân tích cấu trúc dữ liệu cơ bản (tùy chính sách thu nhỏ của container). **Không thể kết luận** rằng một lời gọi `append` luôn mất hằng số thời gian hay sẽ luôn thành công: hệ thống vẫn có giới hạn bộ nhớ.

Nếu hợp đồng yêu cầu **sức chứa tối đa**, dùng stack tự tăng dung lượng cần thêm kiểm tra `max_items` **trước khi thêm**. Ngược lại, nếu hợp đồng yêu cầu không mất dữ liệu khi đầy, ta phải xử lý lỗi theo chính sách đã chọn, thay vì tùy ý xóa phần tử cũ.

### 7.1. Chi phí khấu hao khác giới hạn độ trễ

Với mảng động có `C` ô đầy, thao tác `push` kế tiếp có thể phải cấp phát vùng `2C` rồi sao chép `C` phần tử. Mặc dù chuỗi `m` lần `push` có tổng công việc `O(m)` theo chính sách tăng gấp đôi, riêng lần mở rộng đó vẫn có thể mất `O(C)`.

Trong ứng dụng có **deadline nghiêm ngặt**, hãy cân nhắc dự trữ trước dung lượng, stack liên kết với chính sách quản lý bộ nhớ phù hợp hoặc các kỹ thuật tránh gián đoạn khi tái cấp phát. Không nên chọn mảng động chỉ vì thấy nhãn “`O(1)` khấu hao” mà bỏ qua trường hợp xấu nhất của từng lần gọi.

## 8. Cài bằng danh sách liên kết có tránh được overflow không?

Stack có thể dùng **danh sách liên kết đơn**, giữ đỉnh ở `head`:

```text
push(X): thêm nút X ở đầu
pop():  lấy và bỏ nút ở đầu

top ──► [C] ──► [B] ──► [A] ──► null
```

Các thao tác liên kết `push/pop/peek` đều `O(1)` khi có quyền cấp phát/giải phóng nút. Không cần di chuyển hàng loạt phần tử như mảng động khi tăng capacity. Nhưng **danh sách liên kết không xóa bỏ vấn đề tài nguyên**:

- Mỗi nút cần thêm bộ nhớ cho `next`, metadata cấp phát và có thể gây phân mảnh.
- Cấp phát nút có thể thất bại; trình cấp phát có thể có chi phí không cố định.
- Nếu stack có giới hạn số phần tử theo đặc tả, phải báo full khi đạt giới hạn **dù máy còn RAM**.
- Với ngôn ngữ quản lý bộ nhớ thủ công, việc `pop` phải xử lý quyền sở hữu và giải phóng nút đúng một lần; nếu quên có thể rò rỉ, còn dùng nút sau giải phóng có thể gây dangling.

**Tình trạng rỗng không phụ thuộc cách lưu trữ**: danh sách rỗng vẫn không có đỉnh để `pop` hoặc `peek`. Đổi từ mảng sang danh sách không thể tự giải quyết underflow.

## 9. Chính sách lỗi là một phần thiết kế API

Khi viết API, nên nêu:

1. **Tập giá trị được lưu:** có cho phép `None/null`, các đối tượng lớn, dữ liệu có destructor?
2. **Dung lượng:** cố định theo số phần tử, cố định theo byte, hay động? `capacity=0` có được phép không?
3. **Hành vi khi tràn:** ngoại lệ, `Result`, trả `False`, chờ, hoặc cắt giảm lịch sử theo chính sách được ghi rõ?
4. **Hành vi khi rỗng:** ngoại lệ, `Option`, tuple có cờ hay thao tác không thành công được ghi nhận?
5. **Trạng thái sau lỗi:** phần tử cũ có còn nguyên không? Có cấp phát dở hay thay đổi kích thước nửa chừng không?
6. **Yêu cầu concurrency:** thao tác có cần atomic/thread-safe không? `is_empty` rồi `pop` có bị một luồng khác chen vào không?
7. **Yêu cầu hiệu năng:** cần `O(1)` worst-case hay `O(1)` khấu hao? Có giới hạn bộ nhớ/độ trễ cụ thể không?

### 9.1. Thiết kế kiểu kết quả rõ ràng

Trong những ngôn ngữ hỗ trợ kiểu tổng (*sum type*) hoặc generic, có thể diễn đạt:

```text
push(value) -> Result<Unit, PushError>
  PushError = Full | AllocationFailure

pop() -> Result<Value, PopError>
  PopError = Empty

peek() -> Option<Value>
  None   = không có đỉnh
  Some(v)= đỉnh đang chứa v, kể cả v có thể là một giá trị đặc biệt
```

Đây là **chữ ký minh họa**, không phải cú pháp chung cho mọi ngôn ngữ. Điểm quan trọng là lỗi và dữ liệu nằm ở **các nhánh phân biệt**, không ép người gọi suy đoán từ một con số hoặc đối tượng giả.

### 9.2. Assertion không phải xử lý lỗi dữ liệu ngoài

`assert not stack.is_empty()` có thể hữu ích khi thuật toán nội bộ đã chứng minh stack phải có phần tử. Nhưng nếu người dùng nhập dấu ngoặc không khớp hoặc liên tục nhấn Undo lúc không có thao tác, đây là dữ liệu/điều kiện **có thể xảy ra** và nên xử lý theo hợp đồng, không làm chương trình dừng vì assertion.

Trong một số ngôn ngữ hoặc chế độ chạy, assertion có thể bị tắt. Vì vậy nó **không thay thế** kiểm tra giới hạn bắt buộc để tránh truy cập ngoài mảng.

## 10. Đồng thời: kiểm tra rỗng/đầy rồi thao tác vẫn có thể sai

Trong chương trình đơn luồng, gọi `is_empty()` rồi `pop()` thường thuận tiện. Nhưng với nhiều luồng cùng chia sẻ một stack:

```text
Luồng A: kiểm tra stack không rỗng → True
Luồng B: pop() lấy phần tử cuối cùng
Luồng A: pop() → underflow
```

Đây là tình huống **check-then-act race**. Tương tự, hai luồng đều kiểm tra `not is_full()`, rồi cùng `push`, có thể vượt capacity hoặc phá dữ liệu nếu cài đặt không đồng bộ.

Để dùng an toàn trong môi trường đồng thời:

- Dùng **mutex/lock** bảo vệ toàn bộ `push/pop/peek` hoặc một cấu trúc concurrent đã được thiết kế đúng.
- Nếu API cần `try_pop` có tính nguyên tử, phép **kiểm tra và lấy dữ liệu** phải diễn ra trong **cùng vùng đồng bộ**, không phải hai lời gọi tách rời.
- Nếu hỗ trợ chặn chờ, kết hợp condition variable và vòng lặp kiểm tra điều kiện dưới khóa theo đúng giao thức, đồng thời quy định timeout, cancellation và tín hiệu đánh thức.
- Tránh mặc định một ví dụ stack dùng Python list hoặc mảng thủ công là an toàn đa luồng trên mọi runtime.

**Hợp đồng tuần tự không chứng minh tính an toàn đồng thời.** Thêm khả năng chia sẻ giữa các luồng là một yêu cầu mới cần bất biến, điểm tuyến tính hóa (*linearization point*) và đồng bộ riêng.

## 11. Ứng dụng để chọn chính sách phù hợp

| Ứng dụng | Underflow thường có nghĩa gì? | Overflow / giới hạn nên xử lý thế nào? |
| --- | --- | --- |
| **Undo trong trình soạn thảo** | Không còn hành động để hoàn tác; disable Undo hoặc trả `None/False` có cờ | Lịch sử có thể giới hạn theo ngân sách; công khai chính sách loại thao tác cũ |
| **Kiểm tra dấu ngoặc / parser** | Gặp dấu đóng nhưng không có dấu mở; dữ liệu đầu vào không hợp lệ | Giới hạn độ sâu lồng nhau; báo lỗi input quá sâu thay vì crash |
| **DFS lặp** | Stack rỗng có thể là **điều kiện kết thúc bình thường** | Stack động tăng theo số đỉnh cần duyệt; kiểm soát memory budget |
| **Tính biểu thức hậu tố** | Không đủ toán hạng để thực hiện phép toán | Nếu có giới hạn, báo lỗi biểu thức quá lớn hoặc quá sâu |
| **Runtime call stack** | Không dùng `pop` ở mức API như stack tự tạo | Đệ quy sâu có thể chạm giới hạn khung gọi/stack; cần kiểm tra độ sâu |
| **Lịch sử điều hướng / breadcrumb** | Không còn trạng thái cha để quay lại | Có thể giữ tối đa `K` trạng thái nếu sản phẩm yêu cầu |
| **Cấu trúc nội bộ đã chứng minh số phần tử** | Underflow là lỗi lập trình vi phạm bất biến | Ưu tiên phát hiện rõ ràng, không âm thầm bỏ thao tác |

### 11.1. Ví dụ: kiểm tra dấu ngoặc đúng và sai

```python
def parentheses_balanced(text: str) -> bool:
    stack = []
    for ch in text:
        if ch == "(":
            stack.append(ch)
        elif ch == ")":
            if not stack:
                return False  # Underflow logic: không có '(' tương ứng
            stack.pop()
    return len(stack) == 0

assert parentheses_balanced("(())") is True
assert parentheses_balanced("(()") is False
assert parentheses_balanced("())") is False
```

Trong trường hợp này **rỗng giữa lúc gặp dấu đóng** là đầu vào không hợp lệ; còn **rỗng ở cuối chuỗi** lại là kết quả đúng. Thuật toán dùng **`O(n)` thời gian**, và bộ nhớ phụ `O(d)`, với `d` là độ sâu ngoặc mở lớn nhất chưa được đóng.

Nếu hệ thống cần giới hạn `d <= D` để tránh tiêu thụ quá nhiều bộ nhớ, nó có thể trả lỗi riêng `NESTING_TOO_DEEP` khi sắp vượt giới hạn, thay vì chờ lỗi cấp phát.

### 11.2. Ví dụ: DFS kết thúc tự nhiên khi stack rỗng

```python
def dfs(start, neighbors):
    visited = set()
    pending = [start]

    while pending:
        node = pending.pop()  # Không underflow: đã kiểm tra trong while
        if node in visited:
            continue
        visited.add(node)
        pending.extend(neighbors.get(node, []))

    return visited
```

Ở đây `pending` là stack công việc động; **rỗng** là điều kiện dừng vòng lặp, không phải lỗi. Khi có đỉnh được đưa vào stack nhiều lần trước khi đánh dấu đã thăm, số phần tử đang chờ có thể lớn; nếu muốn phân tích chặt bộ nhớ, cần nêu cách và thời điểm đánh dấu. Với đồ thị có danh sách kề và cách xử lý như trên, tổng lượt đẩy/duyệt có thể lên tới `O(V+E)` và bộ nhớ stack chờ tối đa có thể là `O(V+E)` trong trường hợp có cạnh lặp/đẩy trùng; `visited` dùng `O(V)` phần tử.

Nếu cần stack chờ tối đa `O(V)`, có thể kiểm soát việc thêm các đỉnh đã được lên lịch bằng tập `scheduled`; điều này đổi thêm thao tác tra cứu và cập nhật một bất biến mới.

## 12. Kiểm thử biên và kiểm thử bất biến

Một bộ kiểm thử tốt không chỉ kiểm tra giá trị trả về; cần xác minh **trạng thái stack sau khi báo lỗi**.

| Trạng thái ban đầu | Thao tác | Kết quả theo hợp đồng bounded stack | Trạng thái sau |
| --- | --- | --- | --- |
| `[]` | `pop()` | `IndexError` hoặc `Empty` | `[]` |
| `[]` | `peek()` | `IndexError` hoặc `None` theo kiểu `Option` | `[]` |
| `[]` | `push(A)` | Thành công | `[A]` |
| `[A]` với `C=1` | `push(B)` | `OverflowError` hoặc `Full` | `[A]` |
| `[A]` | `peek()` | Trả `A` | `[A]` |
| `[A]` | `pop()` | Trả `A` | `[]` |
| `[None]` | `try_pop()` | Trả `(True, None)` | `[]` |
| `[]` | `try_pop()` | Trả `(False, None)` | `[]` |

### 12.1. Kiểm tra bằng một mô hình tham chiếu

Với stack bounded trong Python, có thể đối chiếu chuỗi thao tác đã định trước với list tham chiếu có cùng giới hạn. Sau mỗi thao tác:

- `snapshot()` phải bằng dãy phần tử của mô hình, theo thứ tự từ đáy tới đỉnh.
- `size` không âm và không vượt `capacity`.
- `peek` (khi có dữ liệu) phải bằng phần tử cuối của mô hình và không làm thay đổi trạng thái.
- Khi `push` bị từ chối do đầy hoặc `pop` bị từ chối do rỗng, dữ liệu cũ phải **không đổi**.
- Sau khi `pop` phần tử cuối, `is_empty()` phải đúng; lần `push` kế tiếp phải hoạt động bình thường.

Kiểm thử ngẫu nhiên hoặc property-based testing có thể hỗ trợ tìm chuỗi thao tác biên khó đoán. Nhưng kết quả kiểm thử **không thay thế** chứng minh các bất biến được duy trì bởi từng thao tác.

### 12.2. Kiểm thử lỗi tài nguyên và lỗi đồng thời

Nếu mục tiêu là kiểm tra cấp phát thất bại, hãy dùng kỹ thuật **fault injection** có kiểm soát hoặc bộ cấp phát thử nghiệm thay vì chỉ thử dùng hết RAM của máy. Nếu stack dùng đa luồng, kiểm thử các lịch trình cạnh tranh quanh điều kiện `full/empty`, bảo đảm không đẩy vượt capacity, không trả một phần tử hai lần và không bỏ sót phần tử do race.

Không nên chỉ nhìn vào kết quả `size` cuối cùng: hai thao tác có thể làm sai thứ tự rồi tình cờ trả về cùng kích thước. Cần đối chiếu **dãy LIFO**, trạng thái lỗi và bất biến.

## 13. Sai lầm thường gặp

1. **Bỏ kiểm tra rỗng rồi đọc `data[n-1]` khi `n=0`.** Trên mảng C/C++ đây là truy cập không hợp lệ; trong Python chỉ số âm thậm chí có thể trỏ vào ô cuối được cấp phát, tạo lỗi logic khó phát hiện.
2. **Bỏ kiểm tra đầy rồi ghi `data[C]`.** Mảng cố định chỉ có chỉ số `0..C-1`; ghi ngoài phạm vi có thể làm hỏng bộ nhớ.
3. **Dùng `0`, `-1`, `null` hoặc `None` làm lỗi khi các giá trị đó là dữ liệu hợp lệ.** Dùng cờ thành công, `Result/Option` hoặc ngoại lệ.
4. **Thay đổi `size` trước khi biết thao tác có thành công không.** Nếu việc ghi/cấp phát thất bại ở giữa, `size` có thể không còn khớp dữ liệu.
5. **Coi stack động là không thể đầy.** Nó vẫn có giới hạn bộ nhớ và container; `push` có thể thất bại.
6. **Nhầm stack overflow của container với call stack overflow do đệ quy.** Hai vấn đề có nguồn gốc và cách xử lý khác nhau.
7. **Trộn hai quy ước `top=-1` và `top=0` khi rỗng.** Điều kiện trước/sau và chỉ số ghi/đọc sẽ sai.
8. **Âm thầm xóa phần tử đáy khi đầy mà không công bố chính sách.** Điều này thay đổi hành vi LIFO và có thể phá tác vụ undo/parser.
9. **Tin rằng `if not is_empty(): pop()` luôn an toàn đa luồng.** Cần kiểm tra và thao tác trong cùng vùng nguyên tử.
10. **Nói `push` luôn `O(1)` mà không chỉ rõ mảng cố định hay động.** Với mảng động, một lần mở rộng có thể `O(n)` dù tổng phí có `O(1)` khấu hao mỗi lần thêm.
11. **Quên bỏ tham chiếu khỏi ô sau `pop` trong mảng chứa đối tượng.** Stack đã rỗng logic nhưng mảng nội bộ có thể vẫn giữ đối tượng sống không cần thiết.

## 14. Bài tập tự luyện và gợi ý

**Bài 1.** Stack có `capacity=2`, ban đầu rỗng. Thực hiện lần lượt `push(10)`, `push(20)`, `push(30)`, `pop()`, `pop()`, `pop()`. Theo chính sách “ném ngoại lệ và giữ nguyên trạng thái nếu lỗi”, hãy ghi kết quả và stack sau mỗi bước.

*Gợi ý:* `[] → [10] → [10,20]`; `push(30)` báo **Full** và không thay đổi; hai lần `pop` trả `20`, `10`; lần cuối báo **Empty** và stack vẫn rỗng.

**Bài 2.** Với quy ước `top` là chỉ số phần tử đỉnh (rỗng `-1`), hãy viết điều kiện kiểm tra đầy cho mảng dung lượng `C` và chỉ số đọc khi `peek`.

*Gợi ý:* Đầy khi `top == C-1`; `peek` đọc `data[top]` chỉ khi `top >= 0`. Không dùng trực tiếp điều kiện `top == C` từ quy ước `top = size`.

**Bài 3.** API `pop()` trả `None` khi stack rỗng nhưng cũng cho phép `push(None)`. Hãy thiết kế chữ ký thay thế.

*Gợi ý:* `try_pop() -> (bool, value)` hoặc `Result<T, Empty>` để phân biệt `(True, None)` với `(False, None)`.

**Bài 4.** Chọn chính sách lỗi phù hợp cho (a) Undo, (b) parser dấu ngoặc, (c) hệ thống điều khiển với giới hạn RAM cứng. Giải thích lý do.

*Gợi ý:* Undo thường coi rỗng là điều kiện bình thường; parser trả lỗi dữ liệu với vị trí sai; hệ thống giới hạn RAM cần bounded stack hoặc kiểm soát quota và không được âm thầm mất phần tử.

**Bài 5.** Một luồng kiểm tra `is_full() == False`, rồi bị tạm dừng; luồng khác thêm phần tử làm đầy stack. Điều gì xảy ra khi luồng thứ nhất tiếp tục `push`?

*Gợi ý:* Nếu chỉ dựa vào kết quả kiểm tra cũ, có race. `push` phải tự kiểm tra và cập nhật một cách nguyên tử hoặc được bảo vệ bằng khóa.

**Bài 6.** Stack mảng động tăng dung lượng gấp đôi khi đầy. Một lần `push` cụ thể có thể là `O(n)` không? Điều đó có mâu thuẫn với `O(1)` khấu hao không?

*Gợi ý:* Có, vì lần mở rộng phải sao chép hoặc di chuyển nhiều phần tử; không mâu thuẫn vì tổng số lần sao chép qua chuỗi `m` lần thêm được chặn `O(m)`.

**Bài 7.** Một stack được dùng để DFS. Nếu muốn giới hạn số phần tử chờ, bạn sẽ xử lý ra sao khi đạt ngưỡng? Có nên âm thầm bỏ một đỉnh đang chờ không?

*Gợi ý:* Không âm thầm bỏ, vì có thể khiến thuật toán bỏ sót đỉnh cần thăm. Có thể báo lỗi vượt ngân sách, chuyển sang chiến lược duyệt khác hoặc giới hạn đầu vào theo hợp đồng.

## 15. Ghi nhớ trọng tâm

- **Underflow**: `pop/peek` khi stack rỗng; đây là lỗi trạng thái logic, không phải tự động là lỗi thiếu RAM.
- **Overflow**: `push` khi stack cố định đầy; stack động có thể mở rộng nhưng vẫn có giới hạn tài nguyên.
- **Call stack overflow** do đệ quy sâu khác với tràn một stack dữ liệu do ứng dụng tự xây dựng.
- Với mảng dung lượng `C` và `n=size`, bất biến phải là `0 <= n <= C`; rỗng khi `n=0`, đầy khi `n=C`, đỉnh khi không rỗng là `data[n-1]`.
- **Nên giữ nguyên nội dung stack khi thao tác bị từ chối** và chọn một API báo lỗi rõ ràng: ngoại lệ, `Result/Option`, hoặc cờ thành công có dữ liệu đi kèm.
- **Không nhầm giá trị dữ liệu với sentinel lỗi**, nhất là khi stack được phép chứa `null/None`.
- **Chính sách lỗi là một phần đặc tả**, ảnh hưởng trực tiếp đến tính đúng đắn, UX, an toàn bộ nhớ, đồng thời và giới hạn độ trễ.

Khi thiết kế stack, hãy thử ngay ba tình huống **rỗng**, **còn một phần tử** và **đầy**. Với mỗi thao tác, xác định rõ **điều kiện thành công, cách báo thất bại, trạng thái phải bảo toàn và mức chi phí được bảo đảm**. Những quyết định đó giúp một cấu trúc LIFO đơn giản trở thành thành phần đáng tin cậy trong parser, lịch sử undo, thuật toán đồ thị và hệ thống xử lý tác vụ.
