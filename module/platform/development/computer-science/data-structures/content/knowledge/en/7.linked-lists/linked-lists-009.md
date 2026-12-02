# Nút đầu giả, nút cuối giả và nút canh gác

## 1. Vấn đề: thao tác ở biên của danh sách liên kết

Trong chương **Danh sách liên kết**, một danh sách gồm những **nút dữ liệu** được nối với nhau bằng tham chiếu hoặc con trỏ. Khác mảng động, các nút không bắt buộc nằm liên tiếp trong bộ nhớ. Khi chèn hoặc xóa, ta cập nhật liên kết; không phải dịch chuyển một đoạn phần tử như ở mảng.

Tuy vậy, nếu cài đặt danh sách liên kết chỉ bằng các nút dữ liệu, thao tác ở **đầu**, **cuối** và trên **danh sách rỗng** dễ phát sinh nhiều nhánh xử lý khác nhau.

Ví dụ danh sách liên kết đơn không có nút giả:

```text
head
 │
 ▼
[A|next] ──► [B|next] ──► [C|null]

Danh sách rỗng:
head ──► null
```

Khi thêm vào đầu, biến `head` có thể phải được cập nhật. Khi xóa phần tử duy nhất, `head` trở về `null`. Với danh sách liên kết đôi, thao tác xóa nút đầu/cuối còn có thể phải kiểm tra cả `prev` hoặc `next` của láng giềng có tồn tại không.

**Nút đầu giả** (*dummy head*), **nút cuối giả** (*dummy tail*) và **nút canh gác** (*sentinel node*) là những kỹ thuật thêm **nút điều khiển không mang phần tử dữ liệu logic** vào cấu trúc. Chúng tạo ra các **điểm mốc ổn định** để quy tắc cập nhật liên kết đơn giản, dễ kiểm chứng hơn.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, kỹ thuật này minh họa mối liên hệ giữa **bất biến**, thao tác, độ phức tạp thời gian và bộ nhớ. Nó cũng xuất hiện khi cài stack, queue, cấu trúc hỗ trợ bảng băm, LRU cache và những danh sách phụ trợ cho thuật toán trên cây hoặc đồ thị.

Sau bài học, bạn cần giải thích được:

1. Nút giả khác gì **nút dữ liệu** và khác gì **con trỏ `head`/`tail`**.
2. Các bất biến của danh sách liên kết đơn có nút đầu giả, danh sách đôi có hai nút giả và danh sách vòng có một sentinel.
3. Cách chèn/xóa đúng trong từng biểu diễn, kể cả danh sách rỗng và một phần tử.
4. Lợi ích, giới hạn, chi phí bộ nhớ và các lỗi thường gặp.
5. Khi nào nên dùng nút canh gác và khi nào có thể chọn cách cài đặt đơn giản hơn.

## 2. Khái niệm và thuật ngữ

| Thuật ngữ | Vai trò | Có phải phần tử dữ liệu? |
| --- | --- | --- |
| **Nút dữ liệu** (*data node*) | Chứa giá trị của phần tử và các liên kết | Có |
| **Nút đầu giả** (*dummy head/head sentinel*) | Luôn đứng trước phần tử đầu tiên; cung cấp một nút trước đầu | Không |
| **Nút cuối giả** (*dummy tail/tail sentinel*) | Luôn đứng sau phần tử cuối cùng; đánh dấu điểm kết thúc | Không |
| **Nút canh gác** (*sentinel*) | Nút đặc biệt đại diện cho ranh giới hoặc trạng thái kết thúc, có thể ở đầu, cuối hoặc nối thành vòng | Không |
| **Con trỏ `head`** | Biến/tham chiếu trỏ đến nút đầu dữ liệu hoặc nút đầu giả, tùy thiết kế | Bản thân nó không phải nút |
| **Con trỏ `tail`** | Biến/tham chiếu trỏ đến nút cuối dữ liệu hoặc nút cuối giả, tùy thiết kế | Bản thân nó không phải nút |

**Dummy node** là cách gọi nhấn mạnh rằng nút không chứa dữ liệu logic. **Sentinel node** nhấn mạnh vai trò làm mốc ranh giới để thuật toán không phải kiểm tra nhiều trạng thái đặc biệt. Trong nhiều tài liệu, hai thuật ngữ được dùng gần như đồng nghĩa; ở bài này, ta mô tả **vai trò cụ thể** của từng nút.

Một nút đầu giả có thể **đồng thời là sentinel**. Một nút cuối giả cũng có thể là sentinel. Danh sách đôi vòng có thể dùng **một sentinel duy nhất** làm cả ranh giới đầu và cuối.

### Nút giả có phải phần tử đầu tiên hoặc cuối cùng không?

Không. Nếu danh sách chứa `A, B, C`:

```text
head sentinel         data nodes                  tail sentinel
     H        ──►        A ──► B ──► C       ──►       T

size = 3, không phải 5.
front = H.next = A, back = T.prev = C.
```

Giá trị nếu có trong nút giả chỉ phục vụ triển khai; **không trả về khi duyệt**, không được tính vào `size` và không nên dùng phép so sánh giá trị dữ liệu để phân biệt với nút thật. Sự khác biệt an toàn nhất là **danh tính của nút** hoặc loại/vai trò nút.

## 3. Danh sách liên kết đơn với nút đầu giả

### 3.1. Biểu diễn và bất biến

Với danh sách liên kết đơn, mỗi nút có trường `next`. Đặt một nút giả `H` ở đầu:

```text
Danh sách rỗng:
head ──► [H | next=null]

Danh sách có ba phần tử:
head ──► [H] ──► [A] ──► [B] ──► [C] ──► null
          giả      dữ liệu             dữ liệu
```

Các bất biến:

- `head` luôn trỏ tới cùng nút giả `H` trong suốt vòng đời của danh sách.
- Khi rỗng, `H.next == null`.
- Khi không rỗng, `H.next` trỏ tới nút dữ liệu đầu tiên.
- Đi theo `next` từ `H.next` đến `null` sẽ gặp chính xác `size` nút dữ liệu, theo đúng thứ tự.
- Nút `H` không bao giờ được trả về như một phần tử và không được xóa bằng thao tác xóa dữ liệu.

**Lợi ích lớn:** muốn thêm hoặc xóa **nút dữ liệu đầu tiên**, ta đã có sẵn **nút đứng trước** nó là `H`. Không cần thay trực tiếp biến `head` của cả cấu trúc.

### 3.2. Chèn vào đầu

Giả sử danh sách là `H → A → B → null`. Để thêm `X` vào đầu:

```text
Trước: H ──► A ──► B ──► null

Bước 1: X.next = H.next   (X.next trỏ A)
Bước 2: H.next = X

Sau:   H ──► X ──► A ──► B ──► null
```

Giả mã:

```text
PUSH_FRONT(H, value):
    X = new Node(value)
    X.next = H.next
    H.next = X
```

Hai lần gán liên kết không phụ thuộc số phần tử, nên **chèn đầu mất `O(1)` thời gian** sau khi đã tạo nút. Đối với danh sách rỗng, `H.next` ban đầu là `null` và chính hai phép gán trên vẫn hoạt động.

### 3.3. Xóa nút đầu

```text
Trước: H ──► A ──► B ──► null

first = H.next
H.next = first.next
thu hồi/giải phóng first theo cơ chế ngôn ngữ

Sau:   H ──► B ──► null
```

Giả mã:

```text
POP_FRONT(H):
    if H.next == null:
        báo lỗi danh sách rỗng
    first = H.next
    H.next = first.next
    first.next = null   // Nếu cần tách liên kết của nút đã xóa
    return first.value
```

**Vẫn phải kiểm tra danh sách rỗng** trước khi xóa; nút giả không cho phép xóa một phần tử không tồn tại. Nó chỉ giảm các nhánh sửa liên kết khi có phần tử.

### 3.4. Chèn/xóa sau một nút đã biết

Nếu đã có tham chiếu đến nút đứng trước vị trí thao tác `prev`, kể cả `prev == H`:

```text
INSERT_AFTER(prev, X):
    X.next = prev.next
    prev.next = X

REMOVE_AFTER(prev):
    if prev.next == null:
        báo lỗi không có nút dữ liệu sau prev
    removed = prev.next
    prev.next = removed.next
    return removed
```

Với các tham chiếu hợp lệ, thao tác cập nhật liên kết này mất `O(1)`. **Nhưng tìm `prev` theo chỉ số hoặc theo giá trị có thể cần `O(n)` thời gian.** Đây là phân biệt quan trọng khi so sánh với mảng động: việc có nút đầu giả không giúp truy cập ngẫu nhiên trở thành `O(1)`.

## 4. Nút cuối giả trong danh sách liên kết đơn

Ta cũng có thể thêm một nút cuối giả `T`, đặt sau nút dữ liệu cuối:

```text
Rỗng:    H ──► T ──► null

Không rỗng:
         H ──► A ──► B ──► C ──► T ──► null
```

Các bất biến cơ bản:

- `H` và `T` tồn tại cả khi danh sách rỗng.
- Khi rỗng, `H.next == T`.
- Khi không rỗng, đi theo `next` từ `H` cuối cùng phải gặp đúng nút `T`, là **mốc dừng**, không phải dữ liệu.
- Không trả `T` như phần tử và không xóa `T` bằng thao tác xóa dữ liệu.

Để duyệt:

```text
current = H.next
while current != T:
    xử lý current.value
    current = current.next
```

Phép so sánh **nút hiện tại có chính là `T` hay không** an toàn hơn so sánh nội dung của nút với một giá trị “đặc biệt”. Giá trị nghiệp vụ như `None`, `0` hoặc chuỗi rỗng vẫn có thể hợp lệ trong nút dữ liệu.

### Nút cuối giả có giúp chèn cuối `O(1)` không?

**Không tự động.** Trong danh sách liên kết **đơn**, mỗi nút chỉ có `next`. Muốn chèn `X` ngay **trước `T`**, ta phải biết **nút đứng trước `T`**:

```text
H ──► A ──► B ──► T
               ▲
          predecessor(T) = B
```

Nếu không duy trì con trỏ đến nút trước `T`, ta phải đi từ `H` để tìm nó, mất `O(n)`. Có thể giữ một biến `last_data` và cập nhật nhất quán khi chèn/xóa; khi ấy thêm cuối có thể `O(1)`, nhưng **xóa nút cuối** vẫn cần tìm nút đứng trước trong danh sách đơn nếu chưa có tham chiếu đến nó.

Phân biệt:

- **Dummy tail `T`:** một **nút** đặc biệt đánh dấu hết dữ liệu.
- **Tail pointer:** một **tham chiếu** thường trỏ đến nút dữ liệu cuối để thêm cuối nhanh.
- **Danh sách liên kết đôi:** mỗi nút có `prev`, vì vậy `T.prev` cho phép tìm trực tiếp nút dữ liệu cuối.

Nếu thuật toán chỉ cần điểm bắt đầu ổn định và dùng `null` làm điểm kết thúc, **một nút đầu giả** đã đủ; không cần thêm nút cuối giả nếu nó không giúp thỏa yêu cầu cụ thể.

## 5. Danh sách liên kết đôi với hai nút canh gác

Đây là một cách cài đặt rất phổ biến để tránh nhiều trường hợp biên. Mỗi nút dữ liệu có `prev` và `next`. Ta tạo **nút đầu giả `H`** và **nút cuối giả `T`**, rồi nối chúng với nhau:

```text
Danh sách rỗng:

            next
      H ──────────► T
        ◄──────────
            prev

H.next = T, T.prev = H
H.prev = null, T.next = null
```

Khi có các phần tử `A, B, C`:

```text
     next ──────────────────────────────────►
H  ⇄  A  ⇄  B  ⇄  C  ⇄  T
     ◄────────────────────────────────── prev

H, T: nút giả        A, B, C: nút dữ liệu
```

### 5.1. Bất biến của danh sách đôi hai sentinel

1. Hai nút `H` và `T` **luôn tồn tại**, không được tính vào `size`.
2. `H.prev is None` và `T.next is None` trong **biểu diễn không vòng** đang xét.
3. `H.next` luôn tồn tại, ít nhất là `T`; `T.prev` luôn tồn tại, ít nhất là `H`.
4. Với hai nút liền kề `left` và `right`: `left.next is right` và `right.prev is left`.
5. Khi `size == 0`: `H.next is T` và `T.prev is H`.
6. Khi `size > 0`: `H.next` là nút dữ liệu đầu; `T.prev` là nút dữ liệu cuối; đi từ `H.next` đến `T` gặp đúng `size` nút dữ liệu.

Nhờ các bất biến này, **mọi nút dữ liệu hợp lệ đều có hai láng giềng** trong cấu trúc, dù nó là phần tử đầu hoặc cuối. Các láng giềng đó đôi khi là nút canh gác.

### 5.2. Chèn một nút giữa hai nút kề nhau

Cho `left.next is right` và `right.prev is left`, muốn chèn nút `X`:

```text
Trước: left ⇄ right
Sau:   left ⇄ X ⇄ right
```

Giả mã:

```text
INSERT_BETWEEN(left, right, X):
    yêu cầu left.next == right và right.prev == left

    X.prev = left
    X.next = right
    left.next = X
    right.prev = X
```

Không cần hỏi `left` có phải nút dữ liệu cuối hay `right` có phải nút dữ liệu đầu hay không. Nếu danh sách rỗng, chèn giữa `H` và `T` dùng đúng bốn phép gán đó.

**Thêm đầu:** chèn giữa `H` và `H.next`. **Thêm cuối:** chèn giữa `T.prev` và `T`. Cả hai là `O(1)` khi không tính chi phí tạo nút.

### 5.3. Xóa một nút dữ liệu đã biết

Cho nút dữ liệu `X` còn ở trong danh sách:

```text
Trước: left ⇄ X ⇄ right
Sau:   left ⇄ right
```

```text
UNLINK(X):
    yêu cầu X là nút dữ liệu thuộc danh sách,
             không phải H hoặc T
    left = X.prev
    right = X.next
    left.next = right
    right.prev = left
    tách liên kết của X nếu cần
```

Hai phép cập nhật liên kết là `O(1)` **khi đã có tham chiếu hợp lệ tới nút dữ liệu `X`**. Để xóa theo **giá trị**, việc tìm nút thường vẫn là `O(n)`. Sau khi tách nút, cần quyết định cách hủy, giải phóng hoặc trả về nút theo ngôn ngữ và API.

### 5.4. Kiểm tra rỗng và thao tác biên

Ta có:

```text
is_empty()  ⇔  H.next is T
first_node  =  H.next    (chỉ hợp lệ là dữ liệu khi không rỗng)
last_node   =  T.prev    (chỉ hợp lệ là dữ liệu khi không rỗng)
```

Nếu gọi `pop_front()` trên danh sách rỗng, `H.next` chính là `T`. **Không được đưa `T` vào `UNLINK`**. Việc có sentinel giảm nhánh sửa liên kết, nhưng API vẫn phải kiểm tra thao tác rỗng và từ chối xóa nút canh gác.

## 6. Cài đặt minh họa bằng Python: danh sách liên kết đôi với H/T

Ví dụ sau thể hiện rõ **nút điều khiển**, **nút dữ liệu**, bất biến và các thao tác. Lớp không tự cài concurrency và không phải phiên bản tối ưu mọi khía cạnh cho sản xuất; mục đích là quan sát chính xác thao tác liên kết.

```python
class _Node:
    __slots__ = ("value", "prev", "next", "owner")

    def __init__(self, value=None):
        self.value = value
        self.prev = None
        self.next = None
        self.owner = None  # Danh sách đang sở hữu nút dữ liệu


class DoublyLinkedList:
    def __init__(self):
        self._head = _Node()         # Dummy head
        self._tail = _Node()         # Dummy tail
        self._head.next = self._tail
        self._tail.prev = self._head
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._head.next is self._tail

    def _insert_between(self, left, right, value):
        # Hàm nội bộ: left và right là hai nút kề nhau.
        node = _Node(value)
        node.owner = self
        node.prev = left
        node.next = right
        left.next = node
        right.prev = node
        self._size += 1
        return node

    def append(self, value):
        return self._insert_between(self._tail.prev, self._tail, value)

    def prepend(self, value):
        return self._insert_between(self._head, self._head.next, value)

    def remove_node(self, node):
        # Chặn cả sentinel, nút đã xóa và nút của danh sách khác.
        if not isinstance(node, _Node) or node.owner is not self:
            raise ValueError("Nút không thuộc danh sách này")

        left, right = node.prev, node.next
        left.next = right
        right.prev = left
        self._size -= 1

        # Tách hẳn nút cũ khỏi danh sách.
        node.prev = None
        node.next = None
        node.owner = None
        return node.value

    def popleft(self):
        if self.is_empty():
            raise IndexError("Lấy đầu từ danh sách rỗng")
        return self.remove_node(self._head.next)

    def pop(self):
        if self.is_empty():
            raise IndexError("Lấy cuối từ danh sách rỗng")
        return self.remove_node(self._tail.prev)

    def __iter__(self):
        current = self._head.next
        while current is not self._tail:
            yield current.value
            current = current.next


items = DoublyLinkedList()
print(items.is_empty())     # True

a = items.append("A")
items.append("B")
items.prepend("X")
print(list(items))          # ['X', 'A', 'B']
print(len(items))           # 3

print(items.remove_node(a)) # A
print(list(items))          # ['X', 'B']
print(items.popleft())      # X
print(items.pop())          # B
print(items.is_empty())     # True
```

Trong ví dụ:

- `append` và `prepend` đều chèn giữa **hai nút kề nhau**, nên không có nhánh chèn đầu/cuối riêng ở phần cập nhật liên kết.
- `remove_node` từ chối nút không có `owner` tương ứng. Hai nút sentinel có `owner = None` nên không thể bị xóa qua API này.
- `remove_node(a)` hoạt động trong `O(1)` vì `a` là **tham chiếu trực tiếp đến nút**, không phải một giá trị cần tìm.
- `None` hoàn toàn có thể là **giá trị dữ liệu hợp lệ**, vì logic phân biệt sentinel bằng **danh tính** và `owner`, không dựa vào `value`.
- Bộ duyệt `__iter__` dùng `current is not self._tail` để dừng **trước** sentinel. Cách duyệt này không thiết kế để sửa cấu trúc đồng thời trong khi đang lặp; nếu cần, phải thêm chính sách phát hiện sửa đổi hoặc tạo snapshot.

### 6.1. Minh họa bất biến qua các trạng thái

```text
Khởi tạo:
H ⇄ T                    size = 0

append(A):
H ⇄ A ⇄ T                size = 1

append(B):
H ⇄ A ⇄ B ⇄ T            size = 2

prepend(X):
H ⇄ X ⇄ A ⇄ B ⇄ T        size = 3

remove(A):
H ⇄ X ⇄ B ⇄ T            size = 2

popleft(), pop():
H ⇄ T                    size = 0
```

Qua mọi trạng thái, hai sentinel vẫn tồn tại và các liên kết `next`/`prev` đối xứng. Đây là cách tư duy **dựa trên bất biến**, giúp chứng minh tính đúng mà không phải liệt kê nhiều nhánh riêng cho mảng rỗng, một phần tử và nhiều phần tử.

### 6.2. Phân biệt danh sách *đang chứa nút* và tham chiếu *đến nút đã xóa*

Trong Python, sau khi `remove_node(a)`, biến `a` vẫn có thể trỏ đến đối tượng `_Node` cũ; chỉ có **liên kết của nút tới danh sách** đã bị xóa. Trên hệ thống quản lý bộ nhớ thủ công, nếu đã giải phóng nút thì tham chiếu/con trỏ cũ có thể trở thành **dangling pointer** và việc sử dụng lại là lỗi nghiêm trọng. API cần quy định rõ vòng đời, quyền sở hữu và hiệu lực của node/iterator sau khi xóa.

## 7. Một sentinel duy nhất trong danh sách liên kết đôi vòng

Thay vì hai nút `H`, `T`, có thể dùng **một nút canh gác `S`** nối thành vòng. Đây là biến thể đặc biệt gọn về số nút điều khiển.

**Danh sách rỗng:**

```text
       ┌───────────┐
       ▼           │
       S ──────────┘

S.next is S
S.prev is S
```

**Danh sách có ba phần tử:**

```text
S ⇄ A ⇄ B ⇄ C ⇄ S    (liên kết khép vòng tại cùng một nút S)

S.next = A     # phần tử đầu
S.prev = C     # phần tử cuối
C.next = S
A.prev = S
```

Các bất biến:

1. `S` luôn tồn tại và không được tính vào số phần tử.
2. `S.next` và `S.prev` luôn khác `None`.
3. Khi rỗng, `S.next is S` và `S.prev is S`.
4. Khi không rỗng, duyệt từ `S.next` theo `next` cuối cùng quay về **chính `S`**; liên kết `prev` phải đối xứng với `next`.

Chèn đầu, chèn cuối và xóa nút dữ liệu đã biết đều dùng cùng quy tắc nối láng giềng như danh sách đôi hai sentinel. Ví dụ **thêm đầu** là chèn giữa `S` và `S.next`; **thêm cuối** là chèn giữa `S.prev` và `S`.

So sánh hai kiểu:

| Tiêu chí | Hai sentinel không vòng | Một sentinel vòng |
| --- | --- | --- |
| Rỗng | `H.next is T`, `T.prev is H` | `S.next is S`, `S.prev is S` |
| Nút điều khiển | 2 | 1 |
| Đầu/cuối | `H.next`, `T.prev` | `S.next`, `S.prev` |
| Điểm dừng duyệt | Gặp `T` | Quay lại `S` |
| Bất biến `next/prev` của sentinel | `H.prev`, `T.next` có thể là `None` | Cả `S.next` và `S.prev` luôn trỏ tới một nút |
| Chèn/xóa nút đã biết | `O(1)` | `O(1)` |

**Đánh đổi:** một sentinel vòng giảm số nút giả và tạo bất biến rất đối xứng, nhưng người cài đặt phải luôn nhớ cấu trúc **có chu trình theo thiết kế**. Điều kiện dừng `current is not S` là bắt buộc; thuật toán duyệt “đến khi gặp `null`” sẽ không hoạt động.

## 8. Vì sao sentinel làm thuật toán dễ chứng minh hơn?

### 8.1. So sánh xóa nút trong danh sách đôi

Không có sentinel, hàm xóa thường phải phân biệt nút đầu/cuối:

```text
if X.prev == null:
    head = X.next
else:
    X.prev.next = X.next

if X.next == null:
    tail = X.prev
else:
    X.next.prev = X.prev
```

Với **hai sentinel**, khi đã biết `X` là nút dữ liệu hợp lệ:

```text
X.prev.next = X.next
X.next.prev = X.prev
```

**Lợi ích:** số trường hợp phải xét trong phần sửa liên kết ít hơn. Bản thân mỗi phép gán vẫn cần được đặt đúng thứ tự và phải có điều kiện trước đủ mạnh: `X` không được là sentinel, không bị xóa trước đó, và thực sự thuộc danh sách.

### 8.2. Các mệnh đề bất biến hỗ trợ chứng minh

Muốn chứng minh một phép chèn/xóa giữ cấu trúc đúng:

1. **Trước thao tác:** mọi cặp nút kề nhau đáp ứng `a.next is b` và `b.prev is a`; hai sentinel ở ranh giới theo đúng bất biến.
2. **Trong thao tác chèn:** tạo nút `X` và nối nó với `left`, `right` đang kề; cập nhật các liên kết để cả hai chiều cùng đi qua `X`.
3. **Trong thao tác xóa:** nối lại `left` với `right`, không còn đường duyệt của danh sách đi qua `X`.
4. **Sau thao tác:** các liên kết ngoài vị trí thay đổi giữ nguyên; biên vẫn được sentinel bảo vệ; `size` tăng hoặc giảm đúng một.

Đây là một cách **giảm số trường hợp biên cần chứng minh**. Sentinel không tự ngăn mọi lỗi con trỏ, nhưng giúp xác định một số điều kiện trước/sau thống nhất cho cả đầu, giữa và cuối.

## 9. Sentinel có thay đổi độ phức tạp thời gian không?

Nút giả chủ yếu cải thiện **đơn giản hóa mã**, **tính nhất quán của bất biến** và xử lý biên. Nó không biến một thao tác cần tìm kiếm tuyến tính thành thao tác hằng số.

Giả sử danh sách có `n` nút dữ liệu:

| Thao tác | Liên kết đơn + nút đầu giả | Liên kết đôi + H/T sentinel | Ghi chú |
| --- | --- | --- | --- |
| Đọc phần tử theo chỉ số `i` | `O(n)` trường hợp xấu nhất | `O(n)` trường hợp xấu nhất | Phải đi qua các nút; đôi có thể duyệt từ đầu/cuối gần hơn |
| Tìm một giá trị | `O(n)` | `O(n)` | Sentinel không cung cấp chỉ mục |
| Thêm vào đầu | `O(1)` | `O(1)` | Có sẵn đầu danh sách |
| Xóa đầu khi không rỗng | `O(1)` | `O(1)` | Cần kiểm tra rỗng |
| Thêm vào cuối | `O(n)` nếu không có con trỏ cuối; `O(1)` nếu có | `O(1)` với `T.prev` | Con trỏ và bất biến khác nhau |
| Xóa cuối | Thường `O(n)` nếu chỉ biết nút cuối, chưa biết tiền nhiệm | `O(1)` | Danh sách đôi có `prev` |
| Chèn sau một nút đã biết | `O(1)` | `O(1)` | Không tính tìm nút |
| Xóa một nút dữ liệu đã biết | Cần tiền nhiệm, nên có thể phải tìm `O(n)` | `O(1)` | Khác biệt chủ yếu do liên kết `prev` |
| Duyệt tất cả phần tử | `O(n)` | `O(n)` | Phải bỏ qua nút canh gác |

**Bộ nhớ:** thêm một hoặc hai sentinel làm tăng **`O(1)` nút trên mỗi danh sách**. Tổng bộ nhớ vẫn là `O(n)` cho `n` nút dữ liệu, nhưng các con trỏ `prev`/`next`, chi phí cấp phát riêng và tính cục bộ cache có thể khiến danh sách đôi tốn nhiều RAM hơn một mảng động lưu cùng các phần tử.

Với rất nhiều **danh sách nhỏ** (ví dụ hàng triệu bucket, mỗi bucket có vài phần tử), hai nút giả cho mỗi danh sách có thể tạo overhead đáng kể. Có thể cân nhắc sentinel chia sẻ trong những cấu trúc được thiết kế riêng, biểu diễn đầu/cuối bằng chỉ số, hoặc dùng mảng nếu thao tác cho phép. **Không được chia sẻ bừa bãi một nút sentinel khả biến giữa các danh sách độc lập**, vì sẽ làm hỏng liên kết.

## 10. Ví dụ ứng dụng: LRU cache với bảng băm và danh sách đôi

Một **LRU cache** (*least recently used*) cần hai khả năng:

- Tìm phần tử theo khóa nhanh.
- Khi truy cập, chuyển phần tử đó lên đầu danh sách “mới dùng gần đây”; khi đầy, loại phần tử cuối “ít được dùng gần đây nhất”.

Một thiết kế thường dùng **bảng băm** `key → node` và **danh sách liên kết đôi** với hai sentinel:

```text
Tra cứu nhanh:
hash_table[key] ──────────────► Node của key

Danh sách theo thứ tự gần đây:
H ⇄ [mới dùng nhất] ⇄ ... ⇄ [ít dùng nhất] ⇄ T
```

Quy trình cho một lần truy cập khóa đang có:

1. Dùng bảng băm để tìm node, thời gian **kỳ vọng `O(1)`** với giả định phân bố hash thích hợp.
2. **Tách node** ra khỏi vị trí cũ bằng cách nối hai láng giềng, `O(1)`.
3. **Nối node ngay sau `H`**, `O(1)`.
4. Khi vượt dung lượng, lấy `T.prev` là node cũ nhất, tách nó và xóa khóa tương ứng khỏi bảng băm.

Ở đây sentinel bảo đảm thao tác “đưa lên đầu” và “loại cuối” dùng chung công thức ngay cả khi cache chỉ có một phần tử. **Tổng thời gian tra cứu và cập nhật thường kỳ vọng `O(1)`**, nhưng vẫn chịu giả định về bảng băm và chi phí cấp phát/quản lý bộ nhớ.

Thiết kế này cũng minh họa sự phối hợp giữa hai cấu trúc: bảng băm cung cấp **truy cập theo khóa**, còn danh sách đôi cung cấp **thay đổi thứ tự dựa trên node đã biết**. Nếu chỉ dùng danh sách, phải tìm khóa `O(n)`; nếu chỉ dùng bảng băm, không có thứ tự sử dụng gần đây theo cách thuận tiện.

## 11. Những lỗi phổ biến cần tránh

### 11.1. Coi sentinel là dữ liệu thật

Vòng lặp sai có thể xử lý `H`/`T` như phần tử, làm sai `size` hoặc trả về một giá trị giả. Hãy duyệt từ `H.next` tới **trước `T`**, hoặc từ `S.next` tới **trước `S`** ở danh sách vòng.

### 11.2. Xóa sentinel khi danh sách rỗng

Trong danh sách đôi hai sentinel, khi rỗng thì `H.next is T`. Nếu `pop_front` gọi thẳng `UNLINK(H.next)`, nó sẽ xóa nhầm `T`. Luôn kiểm tra `is_empty()` trước khi lấy phần tử; hàm xóa node cũng cần bảo vệ ranh giới.

### 11.3. Nhầm nút cuối giả với con trỏ tới nút cuối dữ liệu

Nút `T` là **mốc**. Trong danh sách đơn, muốn chèn trước `T` vẫn phải biết tiền nhiệm; trong danh sách đôi có thể lấy `T.prev`. Không thể suy luận xóa cuối `O(1)` chỉ từ việc “có dummy tail”.

### 11.4. Gán sai thứ tự liên kết

Nếu sửa `left.next` trước khi giữ tham chiếu đến `right`, hoặc quên cập nhật `right.prev`, danh sách có thể bị đứt hay xuất hiện hai chiều không nhất quán. Nên lưu trước các tham chiếu cần thiết, rồi cập nhật cả hai chiều và kiểm tra bất biến.

### 11.5. Phân biệt nút bằng giá trị đặc biệt

Giả sử sentinel có `value = None`. Một phần tử dữ liệu cũng có thể chứa `None`. Kiểm tra `node.value is None` để quyết định dừng sẽ làm kết thúc sớm; hãy kiểm tra **`node is sentinel`**.

### 11.6. Dùng lại node đã xóa hoặc thuộc danh sách khác

Sau khi tháo node, con trỏ cũ có thể trở thành tham chiếu không hợp lệ hoặc trỏ tới node không còn ở cấu trúc. Nếu chèn/xóa qua API nhận node, cần quản lý **quyền sở hữu**, trạng thái nút và điều kiện trước. Điều này đặc biệt quan trọng với C/C++ và các mã tự quản lý bộ nhớ.

### 11.7. Duyệt danh sách vòng bằng điều kiện `current != null`

Trong danh sách sentinel vòng, thường **không có `null` trên đường duyệt**. Vòng lặp phải dừng khi quay lại **sentinel**, nếu không có thể lặp vô hạn.

### 11.8. Bỏ qua thao tác đa luồng

Sentinel chỉ là **kỹ thuật biểu diễn**, không phải khóa đồng bộ. Hai luồng sửa cùng lúc có thể làm mất cập nhật liên kết hoặc thấy cấu trúc ở trạng thái trung gian. Nếu cần truy cập đồng thời, phải chọn chiến lược khóa hoặc cấu trúc concurrent phù hợp.

## 12. Cách kiểm tra bất biến trong quá trình phát triển

Với danh sách đôi hai sentinel, có thể thiết kế một hàm kiểm tra (phù hợp dùng trong bài kiểm thử hoặc chế độ debug):

```text
CHECK_LIST(H, T, size):
    assert H.prev == null
    assert T.next == null
    assert H.next != null
    assert T.prev != null

    count = 0
    previous = H
    current = H.next

    while current != T:
        assert current != null
        assert current.prev == previous
        assert previous.next == current
        count = count + 1
        assert count <= size   // Bắt chu trình/lỗi size trong giới hạn
        previous = current
        current = current.next

    assert previous.next == T
    assert T.prev == previous
    assert count == size
```

Hàm kiểm tra này có chi phí **`O(n)`** khi cấu trúc hợp lệ. Không nên chạy toàn bộ sau mỗi thao tác `O(1)` trong đường thực thi cần hiệu năng cao, trừ khi chấp nhận chi phí để debug. Nếu dữ liệu đã hỏng nặng hoặc tham chiếu không hợp lệ, một số runtime thấp cấp có thể gặp lỗi truy cập trước khi đưa ra thông báo `assert`.

**Các kịch bản kiểm thử cần có:**

1. Khởi tạo rỗng, gọi `is_empty()`, duyệt danh sách rỗng và thử `pop`/`popleft`.
2. Thêm phần tử duy nhất bằng `append` và bằng `prepend`; kiểm tra cả `H.next` và `T.prev`.
3. Thêm nhiều phần tử, xóa nút đầu, giữa, cuối rồi quay lại danh sách rỗng.
4. Chèn và xóa giá trị `None`: sentinel vẫn được nhận diện bằng danh tính.
5. Xóa hai lần cùng một node, xóa node thuộc danh sách khác và cố xóa sentinel: phải bị từ chối.
6. Đối với danh sách vòng, kiểm tra `S.next is S` và `S.prev is S` khi rỗng, và duyệt đủ đúng `size` phần tử trước khi trở về `S`.

## 13. Chọn thiết kế nào cho bài toán?

| Nhu cầu | Thiết kế đáng cân nhắc | Vì sao |
| --- | --- | --- |
| Danh sách đơn, thường chèn/xóa đầu | Một nút đầu giả | Ít nhánh sửa `head`, chi phí một nút điều khiển |
| Danh sách đơn, cần mốc dừng rõ ràng | Nút đầu giả và có thể thêm nút cuối giả | Duyệt tới mốc theo danh tính, nhưng vẫn cần tiền nhiệm cho chèn/xóa |
| Danh sách đôi, thường chèn/xóa hai đầu | Hai sentinel `H/T` | Đầu/cuối luôn có láng giềng, chung công thức sửa liên kết |
| Danh sách đôi vòng, muốn một mốc chung | Một sentinel `S` tự trỏ khi rỗng | Bất biến đối xứng và giảm một nút điều khiển |
| Cần truy cập theo chỉ số nhiều | Mảng động | Thường `O(1)` cho đọc chỉ số, tốt về tính cục bộ bộ nhớ |
| Chỉ thêm cuối và lấy đầu kiểu FIFO | Queue vòng/deque | Không phải trả chi phí nút rời rạc nếu dùng biểu diễn phù hợp |
| Cần tìm theo khóa và chuyển node trong `O(1)` | Bảng băm + danh sách đôi có sentinel | Kết hợp tra khóa và thay đổi vị trí node |

Không có một biểu diễn tốt nhất cho mọi trường hợp. Nút canh gác mang lại **một hoặc hai nút phụ trợ và quy tắc phải bảo vệ**, đổi lấy các bất biến thống nhất hơn. Với hàng triệu danh sách rất nhỏ, chi phí các nút phụ trợ có thể quan trọng; với thuật toán cập nhật nhiều và nhiều trường hợp biên, lợi ích về độ đơn giản và tính đúng thường đáng giá.

## 14. Bài tập tự kiểm tra

**Bài 1 — Nhận diện vai trò.** Xét `H → A → B → T` trong danh sách đơn. Những nút nào được tính vào `size`? `T` khác gì một con trỏ `tail` lưu địa chỉ `B`?

**Bài 2 — Danh sách rỗng.** Viết các đẳng thức `next` và `prev` khi danh sách đôi hai sentinel rỗng. Giải thích vì sao `pop_front` không được gọi `UNLINK(H.next)` nếu chưa kiểm tra rỗng.

**Bài 3 — Theo dấu thao tác.** Bắt đầu với `H ⇄ T`, lần lượt `append(3)`, `prepend(2)`, `append(5)`, xóa nút chứa `3`, rồi `pop()`. Vẽ cấu trúc sau mỗi thao tác và tính `size` tương ứng.

**Bài 4 — Độ phức tạp.** Vì sao `remove_node(X)` trong danh sách đôi có `prev` là `O(1)` khi `X` đã biết, nhưng `remove_value(v)` vẫn có thể cần `O(n)`? Nếu dùng danh sách đơn chỉ có nút đầu giả, điều gì thay đổi?

**Bài 5 — Một sentinel vòng.** Với một nút `S` có `S.next = S.prev = S` khi rỗng, hãy viết giả mã chèn node `X` vào cuối. Điều kiện dừng đúng cho phép duyệt mọi phần tử là gì?

**Bài 6 — Lỗi vô tình dùng chung.** Hai danh sách độc lập dùng **cùng một đối tượng `S`** làm sentinel vòng và đều thay đổi `S.next`, `S.prev`. Vì sao thao tác trên danh sách thứ nhất có thể phá danh sách thứ hai?

**Bài 7 — Thiết kế LRU.** Một cache dùng bảng băm để tra `key → node` và danh sách đôi để theo dõi thứ tự gần đây. Nêu các bước khi truy cập một khóa đã có, các thao tác khi hết dung lượng, và vai trò của `H/T` trong từng bước.

**Bài 8 — Phân tích đánh đổi.** Một hệ thống tạo hàng triệu danh sách, mỗi danh sách thường chứa từ 0 đến 2 phần tử. So sánh việc dùng hai sentinel với dùng mảng nhỏ hoặc danh sách không sentinel theo RAM, số lần cấp phát, độ đơn giản của thao tác và độ phức tạp cần duy trì.

### Gợi ý đối chiếu một số bài

- **Bài 1:** chỉ `A` và `B` là dữ liệu, `size = 2`; `T` là nút giả cố định ở cuối, còn `tail` trỏ `B` chỉ là tham chiếu tới nút cuối dữ liệu.
- **Bài 2:** `H.next is T`, `T.prev is H`; trong biến thể không vòng `H.prev is None` và `T.next is None`. Không được xóa `T` khi rỗng.
- **Bài 4:** thao tác `UNLINK` sửa số liên kết cố định; còn tìm giá trị phải duyệt trong trường hợp xấu nhất. Danh sách đơn cần biết **tiền nhiệm** để tháo một nút mà không phá liên kết.
- **Bài 5:** chèn `X` giữa `S.prev` và `S`; duyệt từ `S.next` và dừng khi `current is S`.

## 15. Ghi nhớ

**Nút đầu giả** tạo một nút đứng trước phần tử đầu tiên; **nút cuối giả** tạo mốc kết thúc; **nút canh gác** là cách dùng một nút đặc biệt để biểu diễn ranh giới và thống nhất quy tắc cập nhật. Trong danh sách liên kết đôi với hai sentinel, mọi nút dữ liệu hợp lệ đều có `prev` và `next`, nên chèn/xóa ở đầu, giữa, cuối dùng cùng công thức nối láng giềng. Danh sách đôi vòng có thể dùng **một sentinel tự trỏ khi rỗng**. Những nút phụ trợ này giúp giữ bất biến rõ ràng nhưng không tự làm tìm kiếm theo giá trị nhanh hơn; lựa chọn cấu trúc vẫn phụ thuộc vào **mẫu thao tác, chi phí bộ nhớ, số lần cấp phát và tính đúng của chương trình**.
