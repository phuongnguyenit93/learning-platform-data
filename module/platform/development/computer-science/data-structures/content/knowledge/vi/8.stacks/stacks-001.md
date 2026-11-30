# Kiểu dữ liệu trừu tượng LIFO và các phép push, pop, peek

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Ngăn xếp

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **stack (ngăn xếp)** là một **kiểu dữ liệu trừu tượng (ADT)** hoạt động theo quy tắc **LIFO — Last In, First Out**.
2. Viết đặc tả đầu vào, kết quả, thay đổi trạng thái và lỗi của **push**, **pop**, **peek**, **is_empty** và **size**.
3. Theo dõi chính xác trạng thái stack sau một chuỗi thao tác; phân biệt **pop lấy và xóa** với **peek chỉ xem**.
4. Cài đặt stack bằng **mảng động** hoặc **danh sách liên kết**, phát biểu được bất biến biểu diễn và độ phức tạp thời gian, bộ nhớ.
5. Nhận diện những bài toán thích hợp cho LIFO như **kiểm tra ngoặc**, **hoàn tác**, **duyệt sâu (DFS)** và quản lý ngữ cảnh lời gọi.

## 1. Stack là gì? Vì sao gọi là LIFO?

Hãy hình dung một chồng đĩa. Ta đặt một chiếc đĩa mới lên trên cùng; khi lấy đĩa ra, ta cũng lấy chiếc **trên cùng** trước. Chiếc đặt sau cùng là chiếc được lấy trước tiên.

Đó là quy tắc **LIFO (Last In, First Out — vào sau, ra trước)**. Trong khoa học máy tính, **stack** mô tả một dãy phần tử mà các thao tác thêm và lấy bỏ thông thường đều thực hiện ở **cùng một đầu**, gọi là **đỉnh (top)**.

~~~text
             ĐỈNH (top)
                 |
                 v
             +-------+
             |   C   |  <- được thêm sau cùng
             +-------+
             |   B   |
             +-------+
             |   A   |  <- được thêm đầu tiên
             +-------+
                ĐÁY

pop() sẽ trả C, không phải A.
~~~

Giả sử ban đầu stack rỗng. Ta lần lượt thêm A, B rồi C, sau đó lấy bỏ hai lần:

| Bước | Thao tác | Trạng thái từ đáy đến đỉnh | Giá trị trả về |
| ---: | --- | --- | --- |
| 0 | Khởi tạo | [] | — |
| 1 | push(A) | [A] | Không cần trả dữ liệu |
| 2 | push(B) | [A, B] | Không cần trả dữ liệu |
| 3 | push(C) | [A, B, C] | Không cần trả dữ liệu |
| 4 | pop() | [A, B] | C |
| 5 | pop() | [A] | B |
| 6 | peek() | [A] | A |

Ở bước 6, **peek không xóa A**, vì nó chỉ quan sát phần tử ở đỉnh.

**Nhận xét quan trọng:** LIFO là quy tắc về **thứ tự thao tác**, không phải quy tắc sắp xếp theo giá trị. Stack không tự đưa số lớn nhất, nhỏ nhất hay phần tử có độ ưu tiên cao nhất lên đỉnh.

## 2. Vì sao stack là kiểu dữ liệu trừu tượng (ADT)?

**Kiểu dữ liệu trừu tượng (Abstract Data Type — ADT)** xác định **trạng thái logic** và **ý nghĩa của các phép toán** mà mã sử dụng được phép dựa vào. ADT không bắt buộc một biểu diễn bộ nhớ duy nhất.

Với stack, trạng thái logic có thể viết là một dãy:

~~~text
S = [s0, s1, ..., s(n-1)]

s0         là phần tử đáy.
s(n-1)     là phần tử đỉnh, khi n > 0.
n          là số phần tử logic.
~~~

Đây là **mô hình để đặc tả hành vi**, không có nghĩa mỗi stack bắt buộc phải lưu dữ liệu trong mảng. Hai cách cài đặt vẫn có thể đáp ứng cùng ADT:

~~~text
                MÃ SỬ DỤNG
             push / pop / peek
                     |
                     v
            HỢP ĐỒNG STACK (LIFO)
                 /       \
                v         v
         Mảng động      Nút liên kết
         [A, B, C]      C -> B -> A -> None
~~~

Mã sử dụng không cần biết dữ liệu được cất ở các ô nhớ liên tiếp hay mỗi nút giữ một liên kết. Nó chỉ cần chắc chắn rằng **push**, **pop** và **peek** tuân thủ hợp đồng.

### Stack không đồng nghĩa với một lớp hay một vùng nhớ cụ thể

Ta cần phân biệt:

- **ADT stack:** Các quy tắc LIFO và thao tác công khai.
- **Cài đặt stack:** Dùng mảng động, danh sách liên kết hoặc một vùng nhớ có sức chứa cố định.
- **Call stack của chương trình:** Cơ chế runtime dùng để quản lý lời gọi hàm, địa chỉ trở về và các thông tin ngữ cảnh. Nó có tính chất vào sau ra trước, nhưng không đồng nhất với một đối tượng stack do người học tự cài đặt.

Lợi ích của tính trừu tượng là có thể **thay cách lưu trữ mà không đổi ý nghĩa** các lệnh ở phía mã sử dụng, miễn hợp đồng hành vi vẫn được giữ.

## 3. Đặc tả các phép toán cơ bản

Trong bài này, ta chọn hợp đồng sau. Các API thực tế có thể dùng tên hoặc cách xử lý lỗi khác nhau, nên cần đọc đặc tả của thư viện cụ thể.

| Thao tác | Tiền điều kiện | Kết quả | Thay đổi trạng thái |
| --- | --- | --- | --- |
| **push(x)** | Stack còn khả năng nhận phần tử theo chính sách cấp phát | Thêm x tại đỉnh | Tăng size đúng 1 |
| **pop()** | Stack không rỗng | Trả phần tử ở đỉnh cũ | Xóa phần tử ấy, giảm size 1 |
| **peek()** | Stack không rỗng | Trả phần tử ở đỉnh | **Không** thay đổi stack |
| **is_empty()** | Không có | True khi size = 0, ngược lại False | Không đổi |
| **size / len(stack)** | Không có | Trả số phần tử hiện có | Không đổi |

Với một stack **không giới hạn cố định**, push có thể thất bại nếu hệ thống không cấp phát đủ bộ nhớ. Với stack **có sức chứa giới hạn K**, push còn có thể bị từ chối nếu đã có K phần tử. Đây là vấn đề của hợp đồng sức chứa, không thay đổi quy tắc LIFO.

### 3.1. push(x): đặt phần tử mới lên đỉnh

Giả sử **S = [A, B]**, theo thứ tự đáy đến đỉnh:

~~~text
Trước: S = [A, B]
push(C)
Sau:   S = [A, B, C]
                 ^ đỉnh mới
~~~

Ký hiệu nối dãy:

~~~text
push(x): S' = S nối thêm [x] ở cuối
          size' = size + 1
~~~

Các phần tử cũ không bị đảo thứ tự. Nếu có hai phần tử mang **cùng giá trị**, push vẫn thêm một **lần xuất hiện mới**, chứ không tự loại trùng như cấu trúc set.

### 3.2. pop(): lấy rồi xóa phần tử ở đỉnh

Với **S = [A, B, C]**:

~~~text
Trước: S = [A, B, C]
pop()  -> trả C
Sau:   S = [A, B]
~~~

**pop không nhận chỉ số** theo giao diện stack thuần túy. Nếu cần xóa phần tử ở vị trí bất kỳ, bài toán có thể cần một giao diện cấu trúc dữ liệu khác.

### 3.3. peek(): xem đỉnh mà không xóa

~~~text
Trước: S = [A, B, C]
peek() -> trả C
Sau:   S = [A, B, C]  (không đổi)
~~~

Một chuỗi **peek, peek, peek** trên stack không bị sửa sẽ luôn trả cùng phần tử ở đỉnh. Điều này khác **pop**, vì pop làm đỉnh mới thay đổi.

### 3.4. is_empty() và size()

Hai phép này giúp mã sử dụng quyết định có thể gọi pop/peek hay không:

~~~text
is_empty() == (size() == 0)
~~~

Nếu stack rỗng, **không có phần tử đỉnh** để trả về. Bài này quy định **pop()** và **peek()** sẽ phát sinh **IndexError** khi rỗng trong cài đặt Python. Đây là lựa chọn của API ví dụ; API khác có thể trả một kiểu kết quả tùy chọn hoặc một mã lỗi.

**Không nên mặc định trả None khi rỗng** nếu None cũng có thể được push như một giá trị hợp lệ, vì người gọi sẽ không phân biệt được “đỉnh chứa None” với “stack không có phần tử”.

## 4. Đọc và dự đoán chuỗi thao tác

Để hiểu LIFO, hãy luôn ghi trạng thái **từ đáy đến đỉnh** sau từng lệnh:

~~~text
push(4)    -> [4]
push(8)    -> [4, 8]
peek()     -> trả 8; còn [4, 8]
push(2)    -> [4, 8, 2]
pop()      -> trả 2; còn [4, 8]
pop()      -> trả 8; còn [4]
push(6)    -> [4, 6]
peek()     -> trả 6; còn [4, 6]
~~~

Với cùng trạng thái ban đầu, **hai lần pop liên tiếp** không nhất thiết trả cùng giá trị vì lần đầu đã xóa đỉnh. Ngược lại, **hai lần peek liên tiếp** sẽ trả cùng giá trị nếu không có thao tác thay đổi stack giữa chúng.

### Khi nhiều giá trị bằng nhau

~~~text
push(5) -> [5]
push(5) -> [5, 5]
pop()   -> 5, còn [5]
pop()   -> 5, còn []
~~~

Chỉ nhìn giá trị trả về không đủ để suy ra stack vẫn còn bao nhiêu phần tử. Để kiểm tra đặc tả, phải theo dõi cả **size** và **thứ tự các lần xuất hiện**.

## 5. Cài đặt stack bằng mảng động trong Python

Python **list** hỗ trợ thêm và lấy bỏ phần tử ở cuối, phù hợp cho stack. Ta dùng **phần tử cuối của list làm đỉnh**.

~~~python
class ArrayStack:
    def __init__(self):
        self._items = []

    def push(self, value):
        self._items.append(value)

    def pop(self):
        if self.is_empty():
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def peek(self):
        if self.is_empty():
            raise IndexError("peek from empty stack")
        return self._items[-1]

    def is_empty(self):
        return len(self._items) == 0

    def __len__(self):
        return len(self._items)
~~~

### Cách sử dụng

~~~python
stack = ArrayStack()

assert stack.is_empty()
assert len(stack) == 0

stack.push("A")
stack.push("B")
stack.push("C")

assert len(stack) == 3
assert stack.peek() == "C"
assert len(stack) == 3       # peek không làm giảm size

assert stack.pop() == "C"
assert stack.pop() == "B"
assert stack.peek() == "A"
assert len(stack) == 1

assert stack.pop() == "A"
assert stack.is_empty()
~~~

### Bất biến biểu diễn của ArrayStack

Ở cách cài này:

1. **_items** luôn là một list, lưu chính xác các phần tử đang thuộc stack.
2. Nếu stack không rỗng, **_items[-1]** chính là đỉnh.
3. **len(_items)** bằng số phần tử logic.
4. **push** chỉ thêm vào cuối; **pop** chỉ bỏ cuối; **peek** không sửa list.

Các bất biến được duy trì bởi từng phương thức. Dấu gạch dưới trong **_items** là **quy ước thành phần nội bộ** ở Python, không phải cơ chế chặn truy cập tuyệt đối. Mã bên ngoài nên gọi các phương thức công khai thay vì tự sắp xếp hoặc sửa list này.

### Xử lý stack rỗng

~~~python
empty = ArrayStack()

try:
    empty.pop()
except IndexError as exc:
    print("Lỗi được xử lý:", exc)
~~~

Tương tự, **empty.peek()** cũng phải báo lỗi theo hợp đồng đã định nghĩa. Thao tác thất bại vì stack rỗng **không được làm thay đổi trạng thái**.

## 6. Một biểu diễn khác: stack bằng danh sách liên kết

Ta cũng có thể để **đỉnh stack** là **nút đầu** của một danh sách liên kết đơn.

~~~text
                  top
                   |
                   v
                 [ C ] -> [ B ] -> [ A ] -> None
                 mới nhất                  cũ nhất
~~~

Khi **push(C)**, tạo nút C có **next** trỏ tới đỉnh cũ rồi gán top = C. Khi **pop()**, đọc giá trị ở top rồi chuyển top sang **top.next**.

~~~python
class _Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedStack:
    def __init__(self):
        self._top = None
        self._size = 0

    def push(self, value):
        self._top = _Node(value, self._top)
        self._size += 1

    def pop(self):
        if self.is_empty():
            raise IndexError("pop from empty stack")
        value = self._top.value
        self._top = self._top.next
        self._size -= 1
        return value

    def peek(self):
        if self.is_empty():
            raise IndexError("peek from empty stack")
        return self._top.value

    def is_empty(self):
        return self._top is None

    def __len__(self):
        return self._size
~~~

**Bất biến nội bộ** của LinkedStack:

- Khi **_size = 0**, **_top is None**, và ngược lại.
- Từ **_top**, đi theo **next** gặp đúng **_size** nút trước khi tới None; không có chu trình.
- Nút ở _top là phần tử được push gần nhất nhưng chưa bị pop.
- Sau push, size tăng một; sau pop, size giảm một; peek không thay đổi liên kết hay size.

Trong Python, mỗi nút là một đối tượng có chi phí quản lý riêng; thực tế **LinkedStack** có thể tốn nhiều bộ nhớ và kém locality hơn list, dù phép gán liên kết chỉ có số bước hằng số.

### Kiểm tra hai cài đặt tuân cùng ADT

~~~python
def demo(stack):
    stack.push("đầu tiên")
    stack.push("thứ hai")
    stack.push("thứ ba")
    return (
        stack.peek(),
        stack.pop(),
        stack.pop(),
        stack.pop(),
        stack.is_empty(),
    )


expected = ("thứ ba", "thứ ba", "thứ hai", "đầu tiên", True)
assert demo(ArrayStack()) == expected
assert demo(LinkedStack()) == expected
~~~

Hàm **demo** không cần biết về **_items**, **_top** hoặc **_Node**. Đây là lợi ích của việc định nghĩa **hợp đồng ADT trước, biểu diễn sau**.

## 7. Độ phức tạp thời gian và bộ nhớ

Gọi n là số phần tử đang thuộc stack:

| Thao tác | Stack bằng mảng động | Stack bằng nút liên kết |
| --- | --- | --- |
| **push(x)** | **O(1) trung bình phân bổ**; có lần O(n) do mở rộng vùng lưu trữ | **O(1)** thao tác liên kết, theo mô hình cấp phát nút O(1) |
| **pop()** | **O(1) trung bình phân bổ** với chính sách thay đổi dung lượng thông thường; một lần co có thể tốn O(n) | **O(1)** thao tác trên nút đỉnh |
| **peek()** | **O(1)** | **O(1)** |
| **is_empty()** | **O(1)** | **O(1)** |
| **size / len()** | **O(1)** | **O(1)** khi đã duy trì _size |
| **Bộ nhớ tổng** | **O(n)** với chính sách capacity tăng hình học thông thường | **O(n)**, mỗi nút còn chứa liên kết và metadata |
| **Đặc tính thực tế** | Thường có locality tốt, có thể có slot dự trữ | Cần cấp phát/quản lý từng nút, có chi phí con trỏ |

### Vì sao push của mảng động không phải luôn O(1)?

Khi vùng chứa còn chỗ, thêm một phần tử vào cuối chỉ tốn số thao tác hằng số. Khi **đầy**, mảng động có thể phải cấp phát vùng lớn hơn và sao chép/chuyển n phần tử: lần push đó có thể mất **O(n)**.

Nếu capacity tăng theo tỷ lệ hình học thích hợp, tổng chi phí các lần mở rộng được phân bổ trên nhiều lần push; vì vậy **push có O(1) trung bình phân bổ**, không đồng nghĩa **mọi lần push có O(1) trong trường hợp xấu nhất**.

**pop ở cuối** không phải **pop(0)** của Python list. **list.pop(0)** phải dịch chuyển các phần tử còn lại, thường O(n), và làm stack lấy phần tử **đầu vào đầu tiên** thay vì phần tử mới nhất — phá quy tắc LIFO nếu đỉnh được quy ước ở cuối.

### Có nên luôn dùng linked list để bảo đảm O(1)?

Không nhất thiết. Linked list có chi phí mỗi nút, cấp phát động, pointer chasing và locality thường kém hơn vùng dữ liệu liên tiếp. Hơn nữa, thao tác cấp phát bộ nhớ không luôn có độ trễ hằng số trong thực tế.

Với Python thông thường, **list.append** và **list.pop** ở cuối là cách đơn giản, phù hợp để cài stack. Linked list giúp minh họa cách thay thế biểu diễn và có thể hữu ích khi thiết kế cấu trúc liên kết riêng.

## 8. Dùng stack để kiểm tra dấu ngoặc lồng nhau

Khi phân tích một biểu thức như **([{}])**, mỗi dấu ngoặc đóng phải khớp với **dấu ngoặc mở gần nhất chưa được đóng**. Quy tắc này chính là LIFO.

Ví dụ:

~~~text
Ký tự   Thao tác             Stack dấu mở
(       push('(')             [(]
[       push('[')             [(, []
{       push('{')             [(, [, {]
}       pop() nhận '{'        [(, []
]       pop() nhận '['        [(]
)       pop() nhận '('        []

Kết thúc: stack rỗng -> cân bằng.
~~~

### Thuật toán

1. Duyệt từng ký tự trong chuỗi.
2. Nếu là dấu mở **(**, **[**, **{**, push nó.
3. Nếu là dấu đóng **)**, **]**, **}**, cần có một dấu mở trên đỉnh; pop và kiểm tra hai dấu có khớp nhau không.
4. Nếu không khớp hoặc gặp dấu đóng khi stack rỗng, kết luận không hợp lệ.
5. Cuối chuỗi, chỉ hợp lệ khi **không còn dấu mở** chưa được đóng.

~~~python
def brackets_balanced(text):
    opening = "([{"
    matching_open = {")": "(", "]": "[", "}": "{"}
    stack = ArrayStack()

    for ch in text:
        if ch in opening:
            stack.push(ch)
        elif ch in matching_open:
            if stack.is_empty():
                return False
            if stack.pop() != matching_open[ch]:
                return False

    return stack.is_empty()


assert brackets_balanced("([{}])")
assert brackets_balanced("a * (b + c)")
assert brackets_balanced("")
assert not brackets_balanced("([)]")
assert not brackets_balanced("(()")
assert not brackets_balanced(")(")
~~~

**Giới hạn đặc tả:** Ví dụ này bỏ qua mọi ký tự không phải một trong sáu dấu ngoặc trên. Với mã nguồn thực tế, trình phân tích cú pháp còn phải xử lý chuỗi ký tự, chú thích và những ký hiệu có thể chứa dấu ngoặc nhưng **không được tính là cấu trúc lồng nhau**.

**Độ phức tạp:** Với chuỗi m ký tự, duyệt một lần mất **O(m)** thời gian. Stack chứa nhiều nhất d dấu mở chưa khớp tại một thời điểm, nên dùng **O(d)** bộ nhớ phụ, với **d ≤ m**; trường hợp xấu nhất là O(m).

### Vì sao không chỉ dùng một biến đếm?

Nếu chỉ đếm tổng số dấu mở và dấu đóng, chuỗi **([)]** có thể cho số lượng từng loại bằng nhau nhưng thứ tự lồng nhau lại sai. Stack nhớ **đúng loại dấu mở gần nhất**, nhờ đó phát hiện lỗi thứ tự.

## 9. Ứng dụng: hoàn tác và làm lại

Khi người dùng chỉnh sửa tài liệu, thao tác mới nhất thường là thao tác cần **hoàn tác trước**. Vì vậy, **Undo** có tính chất LIFO.

Nếu muốn hỗ trợ cả **Undo** và **Redo**, một thiết kế đơn giản dùng **hai stack**:

- **undo_stack** lưu thông tin đảo ngược những thay đổi đã áp dụng.
- **redo_stack** lưu các thay đổi vừa được hoàn tác để có thể làm lại.

Khi người dùng thực hiện **một chỉnh sửa mới**, các mục redo cũ thường phải bị xóa theo hợp đồng của lịch sử chỉnh sửa tuyến tính.

### Ví dụ bộ đếm có Undo/Redo

Mỗi bản ghi **(before, after)** mô tả giá trị trước và sau chỉnh sửa:

~~~python
class CounterHistory:
    def __init__(self, initial=0):
        self.value = initial
        self._undo = ArrayStack()
        self._redo = ArrayStack()

    def set_value(self, new_value):
        record = (self.value, new_value)
        self._undo.push(record)
        self.value = new_value
        self._redo = ArrayStack()  # Sửa mới làm mất nhánh redo trước đó.

    def undo(self):
        if self._undo.is_empty():
            return False
        before, after = self._undo.pop()
        self.value = before
        self._redo.push((before, after))
        return True

    def redo(self):
        if self._redo.is_empty():
            return False
        before, after = self._redo.pop()
        self.value = after
        self._undo.push((before, after))
        return True


history = CounterHistory()
history.set_value(10)
history.set_value(20)
history.set_value(30)

assert history.undo() and history.value == 20
assert history.undo() and history.value == 10
assert history.redo() and history.value == 20

history.set_value(99)
assert not history.redo()  # Nhánh redo cũ không còn.
assert history.value == 99
~~~

Ví dụ đơn giản này lưu bản ghi giá trị của bộ đếm. Với trình soạn thảo thực tế, mỗi bản ghi có thể chứa **lệnh đảo ngược**, phần dữ liệu thay đổi hoặc snapshot. Việc **push/pop lịch sử** có thể là O(1) trung bình phân bổ, nhưng **thực hiện đảo ngược một chỉnh sửa** có thể tốn thời gian và bộ nhớ riêng, tùy tác vụ.

## 10. Những bài toán khác dùng LIFO

### 10.1. Duyệt sâu đồ thị (DFS) lặp

Trong **Depth-First Search**, ta có thể dùng stack để lưu các đỉnh sẽ khám phá. Đỉnh vừa được đưa vào sau cùng được lấy ra trước, từ đó quá trình tìm kiếm có xu hướng đi sâu theo nhánh đang xét.

~~~python
def dfs_reachable(graph, start):
    visited = set()
    pending = ArrayStack()
    pending.push(start)

    while not pending.is_empty():
        vertex = pending.pop()
        if vertex in visited:
            continue
        visited.add(vertex)
        for neighbor in graph.get(vertex, []):
            if neighbor not in visited:
                pending.push(neighbor)
    return visited


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": [],
    "D": [],
}
assert dfs_reachable(graph, "A") == {"A", "B", "C", "D"}
~~~

**Lưu ý:** Thứ tự thăm cụ thể phụ thuộc thứ tự thêm các đỉnh kề vào stack. Với ví dụ này, một đỉnh có thể được push nhiều lần trước khi bị đánh dấu visited; điều đó không làm thay đổi tập đỉnh cuối cùng. Duyệt qua danh sách kề vẫn mất **O(V + E)** thời gian với V đỉnh và E cạnh, nhưng số mục tạm trong pending có thể lên tới **O(E)** vì các đỉnh được thêm trùng. Nếu đánh dấu đỉnh ngay khi đưa vào pending để không thêm trùng, có thể khống chế bộ nhớ phụ cho visited và pending ở **O(V)**.

### 10.2. Backtracking và ngữ cảnh lồng nhau

Khi thử một lựa chọn mới, chương trình có thể **push** thông tin trạng thái; nếu thử nghiệm thất bại, **pop** để quay lại lựa chọn gần nhất. Đây là trực giác LIFO trong giải mê cung, duyệt cây, kiểm tra cấu trúc cú pháp và nhiều thuật toán quay lui.

### 10.3. Call stack của lời gọi hàm

Khi một hàm gọi một hàm khác, thông tin lời gọi hiện tại cần được giữ để chương trình quay lại đúng nơi sau khi hàm con kết thúc. Các lời gọi lồng nhau có đặc điểm **gọi sau trở về trước**. Đệ quy sâu có thể làm đầy call stack của runtime, cho dù chương trình không tự tạo một đối tượng ArrayStack nào.

## 11. Stack, queue và priority queue khác nhau ra sao?

Cho cùng ba phần tử được thêm theo thứ tự A, B, C:

| Cấu trúc | Quy tắc lấy phần tử | Phần tử được lấy trước |
| --- | --- | --- |
| **Stack** | **LIFO:** thêm sau lấy trước | C |
| **Queue** | **FIFO:** thêm trước lấy trước | A |
| **Priority queue** | Lấy theo mức ưu tiên theo đặc tả | Tùy độ ưu tiên, không nhất thiết A hoặc C |

~~~text
Stack:    push(A), push(B), push(C) -> pop() trả C
Queue:    enqueue(A), enqueue(B), enqueue(C) -> dequeue() trả A
Priority: insert(A, p=1), insert(B, p=5), insert(C, p=2)
          -> có thể lấy B trước nếu ưu tiên lớn hơn được xử lý trước
~~~

Chọn cấu trúc dựa trên **bất biến thứ tự** mà bài toán cần, không dựa vào tên phương thức quen thuộc hay vì một cấu trúc “thường nhanh”.

## 12. Những lỗi thường gặp khi cài đặt và sử dụng stack

### Lỗi 1 — Dùng sai đầu của mảng

~~~python
# Nếu push dùng append cuối, pop phải lấy ở cuối:
items.append("C")
last = items.pop()       # Đúng: LIFO, pop cuối.

# items.pop(0)           # Sai hợp đồng nếu đỉnh ở cuối.
~~~

**list.pop(0)** không chỉ lấy sai thứ tự LIFO mà còn thường tốn O(n) do dịch chuyển phần tử còn lại.

### Lỗi 2 — Nhầm peek thành pop

~~~text
Trạng thái ban đầu: [A, B, C]
peek() phải trả C, còn [A, B, C]
pop()  phải trả C, còn [A, B]
~~~

Nếu peek làm giảm size, các lần gọi sau sẽ cho hành vi sai. Khi viết kiểm thử, cần kiểm tra **cả giá trị trả về và size sau khi peek**.

### Lỗi 3 — Đọc đỉnh khi stack rỗng

~~~python
stack = ArrayStack()

# stack.peek()     # IndexError theo hợp đồng ví dụ.
if not stack.is_empty():
    print(stack.peek())
~~~

Nếu API có thể lưu **None**, đừng tự quy định “trả None nghĩa là rỗng” mà không ghi rõ hợp đồng và cách phân biệt.

### Lỗi 4 — Tin rằng top là phần tử có giá trị lớn nhất

~~~text
push(100), push(1), push(50)
top = 50, không phải 100.
~~~

Stack không tự sắp xếp. Cần tìm max thì phải dùng thuật toán thích hợp, hoặc một thiết kế **min/max stack** có thêm thông tin phụ và hợp đồng riêng.

### Lỗi 5 — Lộ và cho sửa dữ liệu nội bộ

Nếu mã ngoài có thể tự xóa phần tử giữa list bên trong, quy tắc “chỉ sửa ở đỉnh” bị vượt qua. Hãy đóng gói dữ liệu nội bộ và công bố đúng những thao tác mà ADT hỗ trợ.

### Lỗi 6 — Quên cập nhật con trỏ hay biến đếm trong LinkedStack

Một lần pop phải thay **_top** bằng nút kế tiếp **và** giảm **_size**. Nếu chỉ thay một trong hai, các bất biến nội bộ có thể không còn đúng.

### Lỗi 7 — Lầm tưởng O(1) trung bình phân bổ là O(1) tuyệt đối

Mảng động có thể phải sao chép nhiều phần tử khi đổi capacity. Nếu bài toán có ngân sách độ trễ chặt, cần đánh giá **lần thao tác đắt nhất** và chính sách cấp phát thay vì chỉ xem Big-O trung bình phân bổ.

## 13. Kiểm thử và chứng minh ngắn tính đúng

### 13.1. Bộ kiểm thử biên

~~~python
def verify_stack(factory):
    s = factory()
    assert s.is_empty()
    assert len(s) == 0

    for action in (s.pop, s.peek):
        try:
            action()
        except IndexError:
            pass
        else:
            raise AssertionError("Expected IndexError on empty stack")
    assert s.is_empty()

    s.push(None)
    assert not s.is_empty()      # None là giá trị hợp lệ.
    assert s.peek() is None
    assert len(s) == 1
    assert s.pop() is None
    assert s.is_empty()

    s.push("X")
    s.push("X")
    assert s.pop() == "X"
    assert len(s) == 1
    assert s.pop() == "X"
    assert s.is_empty()


verify_stack(ArrayStack)
verify_stack(LinkedStack)
~~~

Những ca này kiểm tra **rỗng**, **một phần tử**, **giá trị None**, **giá trị lặp**, **peek không xóa** và **pop theo LIFO**. Trong dự án thực tế nên bổ sung chuỗi thao tác dài, trường hợp dung lượng tăng/giảm và yêu cầu phi chức năng của ứng dụng.

### 13.2. Lập luận bảo toàn LIFO

Giả sử trước thao tác, trạng thái trừu tượng của stack là dãy **S** từ đáy đến đỉnh:

- **Khởi tạo:** S = [] là một stack hợp lệ.
- **push(x):** Thêm x vào cuối dãy; x trở thành phần tử được thêm gần nhất chưa bị lấy, nên phải là đỉnh.
- **pop():** Khi S không rỗng, lấy và xóa phần tử cuối. Phần tử ngay trước nó, nếu có, trở thành đỉnh mới.
- **peek():** Khi S không rỗng, trả phần tử cuối mà không sửa S.

Vì mỗi thao tác thành công duy trì quy tắc trên, một chuỗi bất kỳ các thao tác hợp lệ sẽ luôn lấy phần tử **được push gần nhất còn lại** trước. Cách cài đặt chỉ cần giữ tương ứng giữa trạng thái nội bộ và dãy trừu tượng ấy.

## 14. Khi nào nên chọn stack?

Hãy tự hỏi:

1. **Phần tử cần xử lý tiếp có phải phần tử vừa được thêm gần nhất không?** Nếu có, stack là ứng viên phù hợp.
2. **Chỉ cần thao tác tại một đầu hay còn cần tìm/xóa ở giữa?** Stack chỉ công bố thao tác ở đỉnh; nếu cần truy cập ngẫu nhiên theo chỉ số, mảng động có thể phù hợp hơn.
3. **Có cần thao tác đảo ngược thứ tự sự kiện không?** Undo, quay lui, xử lý dấu ngoặc lồng nhau thường là các ví dụ LIFO.
4. **Giới hạn độ sâu/sức chứa là bao nhiêu?** Với stack cố định cần quy định xử lý tràn; với stack động cần xét chi phí cấp phát và khả năng hết bộ nhớ.
5. **Tần suất push/pop và đặc tính bộ nhớ?** Mảng động thường gọn và thuận locality; nút liên kết có overhead con trỏ và cấp phát riêng.

**Đề xuất thực hành:** Khi bài toán chỉ cần push/pop/peek thông thường trong Python, bắt đầu bằng **list** hoặc một lớp bao nó. Chỉ lựa chọn cách biểu diễn đặc biệt khi có nhu cầu về hợp đồng, giới hạn bộ nhớ, độ trễ, tính tương tranh hoặc cách quản lý đối tượng cụ thể.

## 15. Tự kiểm tra

**Câu 1.** LIFO là gì? Khi lần lượt push(A), push(B), push(C), ba lần pop thành công sẽ trả giá trị theo thứ tự nào?

**Câu 2.** Stack S = [4, 7] từ đáy đến đỉnh. Sau **peek()**, **push(9)**, **pop()**, **pop()**, trạng thái cuối và giá trị các lệnh trả về là gì?

**Câu 3.** Phân biệt **pop** với **peek** về kết quả và thay đổi trạng thái.

**Câu 4.** Tại sao pop/peek khi stack rỗng cần một hợp đồng lỗi rõ ràng? Trả None trong mọi trường hợp rỗng có thể gây mơ hồ nào?

**Câu 5.** Với cài đặt bằng Python list lấy cuối làm đỉnh, lệnh nào phù hợp cho push, pop và peek?

**Câu 6.** Vì sao một lần push trên mảng động có thể O(n), dù chuỗi push vẫn có chi phí O(1) trung bình phân bổ?

**Câu 7.** LinkedStack có _top và _size. Khi pop thành công, cần cập nhật những gì để giữ bất biến?

**Câu 8.** Tại sao chỉ đếm số dấu ngoặc mở và đóng không đủ để xác minh biểu thức **([)]**?

**Câu 9.** Undo và Redo có thể dùng mấy stack? Vì sao sau khi thực hiện chỉnh sửa mới thường cần xóa nhánh Redo cũ?

**Câu 10.** Queue khác stack thế nào khi cả hai lần lượt nhận A, B, C?

**Câu 11.** Nếu đang có stack [2, 2] thì hai lần pop sẽ trả gì, và làm sao biết đã lấy hết?

**Câu 12.** Một chương trình cần tìm phần tử lớn nhất bất kỳ nhưng không muốn duyệt toàn bộ stack. LIFO có tự cung cấp đáp án này không?

<details>
<summary>Gợi ý đáp án</summary>

1. **Vào sau ra trước**; pop trả **C, B, A**.
2. peek trả **7**, stack vẫn [4, 7]; push(9) thành [4, 7, 9]; pop trả **9** rồi pop trả **7**; cuối còn **[4]**.
3. Cả hai trả phần tử ở đỉnh khi không rỗng, nhưng **pop xóa đỉnh**, còn **peek giữ nguyên** stack.
4. Khi rỗng không có đỉnh hợp lệ; nếu None cũng là dữ liệu có thể được push thì trả None không phân biệt được rỗng và giá trị thật.
5. **append(x)** cho push, **pop()** ở cuối cho pop, **items[-1]** cho peek sau khi kiểm tra không rỗng.
6. Có lần phải cấp phát lại và di chuyển n phần tử, nhưng khi tăng capacity hình học, các lần tốn O(n) đủ thưa để phân bổ tổng chi phí.
7. Đọc giá trị đỉnh cũ, đặt **_top = _top.next**, giảm **_size** đúng một; trạng thái rỗng phải khớp với _top is None.
8. Số lượng có thể cân bằng nhưng **thứ tự lồng nhau sai**; stack kiểm tra dấu đóng phải khớp với dấu mở gần nhất.
9. Thường dùng **hai stack**. Chỉnh sửa mới tạo nhánh lịch sử mới nên redo các thao tác thuộc nhánh cũ không còn hợp lệ theo mô hình tuyến tính.
10. Stack trả **C** trước (LIFO); queue trả **A** trước (FIFO).
11. Cả hai lần đều trả **2**, nhưng **size giảm từ 2 về 0** và is_empty() trở thành True.
12. Không. Stack chỉ cam kết lấy phần tử **mới nhất**, không cam kết phần tử có giá trị lớn nhất; muốn có max nhanh cần thiết kế bổ sung.

</details>

## Ghi nhớ

**Stack là ADT tuân theo LIFO:** phần tử được push gần nhất và chưa bị lấy sẽ nằm trên đỉnh. **push(x)** thêm vào đỉnh, **pop()** lấy rồi xóa đỉnh, **peek()** chỉ quan sát; **is_empty** và **size** giúp kiểm tra trạng thái. Mọi thao tác cần có quy tắc rõ ràng khi stack rỗng.

Stack có thể được cài bằng **mảng động** hoặc **danh sách liên kết** mà vẫn giữ cùng hành vi. Mảng động thường có push/pop ở cuối **O(1) trung bình phân bổ**, còn liên kết tại đỉnh có số bước **O(1)** theo mô hình thuật toán; chi phí bộ nhớ và locality có thể khác. Hãy chọn stack khi bài toán thật sự cần **vào sau, ra trước**, và luôn giữ bất biến đỉnh, số phần tử cùng các trường hợp biên.
