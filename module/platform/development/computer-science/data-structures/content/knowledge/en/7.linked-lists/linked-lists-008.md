# Danh sách vòng đơn, vòng đôi và điều kiện kết thúc duyệt

> **Chương:** Danh sách liên kết  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Trong danh sách liên kết tuyến tính, nút cuối thường trỏ tới `null`, giúp vòng lặp nhận biết lúc cần dừng. **Danh sách liên kết vòng** (*circular linked list*) lại nối nút cuối về đầu danh sách, hoặc nối về một nút gác (*sentinel*). Nhờ đó có thể đi quanh một chuỗi nút theo vòng, thuận tiện cho một số bài toán như luân phiên xử lý, nhưng cũng dễ tạo vòng lặp vô hạn nếu dùng sai điều kiện kết thúc.

Bài học trình bày hai cách biểu diễn phổ biến: **danh sách liên kết vòng đơn** (*circular singly linked list*) và **danh sách liên kết vòng đôi** (*circular doubly linked list*). Trọng tâm là cách đặt `head`, `tail` hoặc `sentinel`, xác định bất biến biểu diễn, chứng minh một lượt duyệt kết thúc, và phân tích độ phức tạp thời gian lẫn bộ nhớ. Những kỹ thuật này là một phần nền tảng cấu trúc dữ liệu của `COMPUTER_SCIENCE_DATA_STRUCTURES`, bên cạnh mảng, stack, queue, bảng băm, cây, heap và đồ thị.

## 1. Từ danh sách tuyến tính sang danh sách vòng

Trong danh sách liên kết **đơn tuyến tính**, mỗi nút lưu giá trị và tham chiếu `next` đến nút sau. Nút cuối có `next = null`:

```text
head
 ↓
[A] ──▶ [B] ──▶ [C] ──▶ null
```

Ở **danh sách vòng đơn không dùng sentinel**, nút cuối trỏ trở lại nút đầu:

```text
        head
         ↓
        [A] ──▶ [B] ──▶ [C]
         ▲               │
         └───────────────┘
                          ↑
                         tail

tail.next == head
```

Ở **danh sách vòng đôi không dùng sentinel**, mỗi nút có cả `next` lẫn `prev`; hai đầu nối thành vòng theo cả hai chiều:

```text
          next đi sang phải →
       ┌─────────────────────────┐
       ▼                         │
      [A] ⇄ [B] ⇄ [C]            │
       │             ▲           │
       └─────────────┘           │
       ↑                         │
      head                      tail

head.prev == tail
tail.next == head
```

Sơ đồ minh họa hai mối nối biên; ở danh sách vòng đôi, **mọi** cặp nút kề nhau đều cần thỏa `u.next = v` và `v.prev = u`. Vòng không có “điểm kết thúc vật lý” là `null` khi đang đi theo các liên kết hợp lệ.

Điểm cần phân biệt: **vòng** ở đây là *chủ đích thiết kế*, không phải lỗi. Một danh sách tuyến tính vô tình có chu trình thường vi phạm bất biến của chính nó, còn danh sách vòng hợp lệ cần có đúng chu trình theo quy ước đã chọn.

### 1.1. Bốn lựa chọn biểu diễn thường gặp

| Kiểu danh sách | Nơi giữ điểm bắt đầu | Cách nhận biết một vòng hoàn chỉnh |
|---|---|---|
| Vòng đơn, không sentinel | `head` hoặc `tail` với `tail.next = head` | Quay về đúng đối tượng nút `head` |
| Vòng đôi, không sentinel | `head` và có thể `tail` | Đi tới đúng nút `head` khi duyệt tiến; hoặc quay về `tail` khi duyệt ngược |
| Vòng đơn, có sentinel | Một nút gác được nối trong vòng `next` | Gặp lại `sentinel` |
| Vòng đôi, có sentinel | Một nút gác với cả `next` và `prev` | Gặp lại `sentinel` theo chiều duyệt |

Không nên coi danh sách vòng đơn và vòng đôi là các **ADT** hoàn toàn khác nhau: cả hai đều có thể biểu diễn cùng một dãy giá trị và hỗ trợ thêm, xóa, tìm kiếm. Chúng khác chủ yếu ở **cách liên kết nút** và chi phí thao tác tương ứng.

## 2. Bất biến biểu diễn của danh sách vòng đơn

Một cài đặt gọn có thể chỉ lưu con trỏ `tail` và biến đếm `size`. Khi danh sách không rỗng, `head` được suy từ `tail.next`. Ta chọn hợp đồng:

```text
Nếu size == 0:
    tail == null

Nếu size > 0:
    tail != null
    head = tail.next != null

    Bắt đầu từ head, đi đúng size lần qua next:
      - gặp đúng size nút khác nhau;
      - nút thứ size - 1 chính là tail;
      - nút sau tail chính là head;
      - không gặp null trên đường đi.

Bất biến tổng quát: size >= 0
```

Điều kiện “gặp đúng `size` nút khác nhau” bảo đảm không tồn tại một vòng ngắn hơn bị đếm nhầm, hoặc một đoạn nút không tới được từ `head` nhưng vẫn bị tính vào `size`. Nếu có một nút bị đứt liên kết, chẳng hạn `tail.next = null` trong danh sách không rỗng, biểu diễn đã hỏng.

### 2.1. Ba trạng thái biên

**Danh sách rỗng:**

```text
size = 0
tail = null
head không tồn tại
```

**Chỉ một nút:**

```text
size = 1
tail ──▶ [A] ──┐
          ▲     │
          └─────┘

head is tail
tail.next is tail
```

**Từ hai nút trở lên:**

```text
size = 3
tail ──▶ [C] ──▶ [A] ──▶ [B] ──┐
           ▲                  │
           └──────────────────┘
head = tail.next = A
```

Trạng thái một nút là trường hợp đặc biệt quan trọng. Khi xóa phần tử duy nhất, phải chuyển `tail` về `null`. Nếu chỉ chỉnh `tail.next` mà để `tail` trỏ đến nút đã tách, danh sách có thể báo rỗng nhưng còn giữ một liên kết không hợp lệ.

### 2.2. Lưu `head` hay `tail`?

Nếu chỉ lưu `head`, thêm đầu có thể làm `O(1)` nhưng thêm cuối thường phải tìm nút cuối, tốn `O(n)`. Nếu lưu `tail` và dùng `head = tail.next`, cả thêm đầu lẫn thêm cuối đều có thể thực hiện `O(1)`, bởi ta biết ngay nút cuối và đầu. Tuy nhiên xóa **nút cuối** của danh sách vòng đơn thường vẫn `O(n)`: cần tìm nút đứng trước `tail` để đặt lại đuôi.

Đối với danh sách vòng đơn, **biết nút cần xóa không phải lúc nào cũng đủ** để xóa trong `O(1)` nếu phải giữ nguyên danh tính và các tham chiếu tới nút; thường cần tham chiếu tới **nút đứng trước**. Đây là điểm khác với danh sách vòng đôi.

## 3. Bất biến biểu diễn của danh sách vòng đôi

Với danh sách vòng đôi **không sentinel**, khi không rỗng ta có:

```text
tail.next is head
head.prev is tail

Với mọi nút x trong danh sách:
    x.next.prev is x
    x.prev.next is x

Đi theo next từ head qua size nút khác nhau
thì trở lại head; đi theo prev cũng trở lại head.
```

Ở danh sách chỉ có một nút `A`, hai liên kết đều trỏ vào chính nó: `A.next is A` và `A.prev is A`.

### 3.1. Nút gác (*sentinel*) là gì?

Một cách cài rất phổ biến dùng **một nút gác cố định** `S`, không chứa giá trị logic của người dùng. Nó được nối vào vòng và làm ranh giới duyệt. Khi danh sách rỗng:

```text
             ┌─────────┐
             ▼         │
sentinel S: [ next, prev ]
             ▲         │
             └─────────┘

S.next is S
S.prev is S
size = 0
```

Khi có ba phần tử:

```text
S ⇄ [A] ⇄ [B] ⇄ [C] ⇄ S
↑                       ↑
└──────── cùng S ───────┘

S.next = A        (nút đầu)
S.prev = C        (nút cuối)
A.prev = S
C.next = S
```

Đây là một **vòng đôi có sentinel**: ngay cả danh sách rỗng, `S.next` và `S.prev` vẫn có giá trị hợp lệ. Không phải kiểm tra `head == null` để duyệt, chèn hoặc xóa tại các vị trí biên; thay vào đó kiểm tra **danh tính nút gác**.

Bất biến đầy đủ gồm:

1. `S.next` và `S.prev` không bằng `null`.
2. Nếu `size == 0`, cả hai đều trỏ về `S`.
3. Nếu `size > 0`, đi từ `S.next` theo `next` phải gặp đúng `size` nút dữ liệu trước khi trở lại `S`; đi ngược theo `prev` cũng vậy.
4. Với mọi nút trong vòng, kể cả `S`, `x.next.prev is x` và `x.prev.next is x`.
5. Không đưa `S` vào số phần tử logic; `size` chỉ đếm các nút chứa dữ liệu người dùng.

**Lưu ý:** “sentinel” là một lựa chọn cài đặt, không phải điều kiện bắt buộc của mọi danh sách vòng. Các vòng không sentinel vẫn hoàn toàn hợp lệ nếu tuân thủ bất biến tương ứng.

## 4. Điều kiện kết thúc duyệt: khác biệt quyết định

Trong danh sách tuyến tính, mã quen thuộc là:

```python
current = head
while current is not None:
    process(current)
    current = current.next
```

Đoạn này **không dùng trực tiếp** cho danh sách vòng hợp lệ: nếu `current.next` luôn trỏ tới một nút trong vòng thì `current` không bao giờ bằng `None`. Phải chọn điều kiện dừng phù hợp **cách biểu diễn cụ thể**.

### 4.1. Vòng đơn/đôi không sentinel: dừng khi quay lại nút bắt đầu

Đối với danh sách không rỗng có `head`, muốn xử lý đúng một lượt từ đầu đến cuối:

```python
if head is not None:
    current = head
    while True:
        process(current)
        current = current.next
        if current is head:
            break
```

Lý do dùng vòng `while True` là phải **xử lý nút đầu ít nhất một lần** trước khi kiểm tra “đã quay lại đầu chưa?”. Với danh sách có đúng một nút, sau lần xử lý đầu tiên `current.next is head` nên dừng, không bỏ sót cũng không lặp vô hạn.

Một biến thể điều kiện đặt ở đầu thân vòng:

```python
if head is not None:
    current = head
    first = True
    while first or current is not head:
        first = False
        process(current)
        current = current.next
```

Biến thể này mô phỏng mẫu `do-while` trong các ngôn ngữ hỗ trợ cú pháp đó. Điều kiện `current is not head` **một mình** ngay đầu vòng sẽ sai nếu khởi đầu `current = head`: vòng lặp sẽ không chạy lần nào.

### 4.2. Danh sách vòng đôi có sentinel: dừng khi gặp nút gác

Với nút gác `S`:

```python
current = sentinel.next
while current is not sentinel:
    process(current)
    current = current.next
```

- **Rỗng:** `sentinel.next is sentinel`; vòng lặp chạy 0 lần.
- **Một phần tử:** xử lý một nút rồi `current` trở lại `sentinel`.
- **Nhiều phần tử:** xử lý các nút dữ liệu theo thứ tự từ `S.next` tới `S.prev` rồi dừng trước `S`.

Duyệt ngược cũng tương tự, chỉ đổi hai trường:

```python
current = sentinel.prev
while current is not sentinel:
    process(current)
    current = current.prev
```

**Không được** xử lý `sentinel` như một phần tử dữ liệu. Nó là ranh giới cấu trúc, ngay cả khi bản thân nút gác có trường `value` hoặc dùng `None` làm giá trị giả.

### 4.3. Duyệt đúng `size` bước

Nếu có biến `size` được duy trì chính xác:

```python
current = head  # giả sử size > 0 và head hợp lệ
for _ in range(size):
    process(current)
    current = current.next

assert current is head  # kiểm tra bất biến sau một vòng
```

Ưu điểm: số lần lặp được chặn bởi `size`, thuận tiện khi cần duyệt đúng `n` nút. Nhưng **size sai không chữa được cấu trúc hỏng**: nếu đếm thiếu sẽ bỏ sót; nếu đếm thừa có thể xử lý nút nhiều lần. Khi dùng biến đếm để duyệt, cần bảo đảm bất biến `size` khớp với số nút thực sự trong vòng.

Nếu danh sách rỗng và `head = None`, vòng `range(0)` không truy cập `current` nên an toàn. Nhưng nếu `size > 0` mà `head = None`, đó là dấu hiệu cấu trúc đã sai.

### 4.4. Bảng chọn điều kiện dừng

| Biểu diễn | Điểm bắt đầu | Điều kiện dừng đúng | Điều kiện sai dễ gặp |
|---|---|---|---|
| Vòng không sentinel, rỗng | `head is None` | Bỏ qua việc duyệt | Ép xử lý `head.value` |
| Vòng không sentinel, không rỗng | `head` | Dừng **sau khi** nút hiện tại chuyển về `head` | `while node is not head` ngay lúc bắt đầu |
| Vòng có sentinel | `sentinel.next` | `node is sentinel` | `node is None` |
| Vòng đôi có sentinel, đi ngược | `sentinel.prev` | `node is sentinel` | `node.prev is None` |
| Duyệt theo số lượng | `head` hoặc `sentinel.next` | Sau đúng `size` nút, kiểm tra điểm kết thúc phù hợp | Dùng `capacity` hoặc số bước không liên quan |

Điều kiện `node.next is head` kiểm tra **trước khi xử lý node** cũng dễ gây lỗi: nếu thoát tại nút cuối, ta có thể **không xử lý nút cuối**. Khi đã chọn cách kiểm tra “nút kế tiếp là đầu”, phải thiết kế thứ tự xử lý sao cho mọi nút được xử lý đúng một lần.

## 5. Ví dụ Python: danh sách vòng đơn chỉ lưu `tail`

Mã dưới đây minh họa một lớp có `append`, `popleft`, `len` và duyệt đúng một vòng. Kiểu tham chiếu `next` của mỗi nút dùng liên kết tới **chính đối tượng nút**, nên trong điều kiện kết thúc ta dùng `is`, không so sánh bằng giá trị.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Iterator, TypeVar

T = TypeVar("T")


@dataclass(eq=False, slots=True)
class SNode(Generic[T]):
    value: T
    next: SNode[T] | None = None


class CircularSinglyList(Generic[T]):
    def __init__(self) -> None:
        self._tail: SNode[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def append(self, value: T) -> None:
        new_node = SNode(value)

        if self._tail is None:         # từ rỗng sang 1 phần tử
            new_node.next = new_node
        else:
            new_node.next = self._tail.next
            self._tail.next = new_node

        self._tail = new_node
        self._size += 1

    def popleft(self) -> T:
        tail = self._tail
        if tail is None:
            raise IndexError("list is empty")

        head = tail.next
        assert head is not None

        if head is tail:              # chỉ một nút
            self._tail = None
        else:
            tail.next = head.next    # bỏ head khỏi vòng

        head.next = None             # tách nút đã xóa
        self._size -= 1
        return head.value

    def __iter__(self) -> Iterator[T]:
        tail = self._tail
        if tail is None:
            return

        head = tail.next
        assert head is not None
        current = head

        while True:
            yield current.value
            current = current.next
            assert current is not None
            if current is head:       # sau đúng một vòng
                break


items = CircularSinglyList[str]()
assert list(items) == []

items.append("A")
assert list(items) == ["A"]         # một nút tự trỏ
items.append("B")
items.append("C")
assert list(items) == ["A", "B", "C"]

assert items.popleft() == "A"
assert list(items) == ["B", "C"]
assert items.popleft() == "B"
assert items.popleft() == "C"
assert list(items) == []
assert len(items) == 0
```

**Giải thích thứ tự cập nhật khi thêm cuối:**

1. Nếu đã có `tail`, đặt `new_node.next = tail.next` để nút mới trỏ tới **đầu cũ**.
2. Đặt `tail.next = new_node` để nối đuôi cũ tới nút mới.
3. Cập nhật `tail = new_node` để chỉ định đuôi mới.
4. Tăng `size` sau khi cấu trúc đã được nối đúng.

Nếu bỏ bước 1, vòng có thể bị đứt. Nếu nhầm `new_node.next = None`, không còn thỏa `tail.next is head`. Khi xóa đầu, nếu danh sách còn hơn một nút thì cho `tail.next` trỏ qua nút đầu cũ; với một nút phải đưa `tail` về `None`.

**Chi phí:** `append` và `popleft` là `O(1)` theo số phần tử, giả định cấp phát nút `O(1)`. `len` là `O(1)` vì có `_size`. Một lượt duyệt toàn bộ tốn `O(n)` và chỉ dùng `O(1)` bộ nhớ phụ, không tính bộ nhớ để lưu kết quả nếu người gọi chuyển thành `list(items)`.

Mã dùng cho học tập và giả định **không chỉnh sửa cấu trúc trong lúc iterator đang duyệt**. Nếu thêm/xóa các nút giữa lúc trình sinh đang chạy, điểm đầu và vòng liên kết có thể đổi; cần chính sách iterator riêng (chặn thay đổi, kiểm tra phiên bản hoặc quy ước vòng chụp tại thời điểm bắt đầu).

## 6. Ví dụ Python: danh sách vòng đôi có sentinel

Đối với danh sách vòng đôi có sentinel, thêm ở cuối và xóa ở đầu đều có thể dùng **một quy tắc nối đôi** áp dụng cả khi rỗng. Khác biệt nằm ở việc nút gác luôn tồn tại, kể cả lúc không có phần tử logic.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Iterator, TypeVar, cast

T = TypeVar("T")


@dataclass(eq=False, slots=True)
class DNode(Generic[T]):
    value: T | None
    prev: DNode[T] | None = None
    next: DNode[T] | None = None


class CircularDoublyList(Generic[T]):
    def __init__(self) -> None:
        self._sentinel: DNode[T] = DNode(None)
        self._sentinel.prev = self._sentinel
        self._sentinel.next = self._sentinel
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def append(self, value: T) -> None:
        s = self._sentinel
        old_tail = s.prev
        assert old_tail is not None

        new_node = DNode(value, prev=old_tail, next=s)
        old_tail.next = new_node
        s.prev = new_node
        self._size += 1

    def popleft(self) -> T:
        s = self._sentinel
        first = s.next
        assert first is not None

        if first is s:
            raise IndexError("list is empty")

        second = first.next
        assert second is not None
        s.next = second
        second.prev = s        # nếu 1 nút, second chính là s
        self._size -= 1

        first.prev = None      # tách nút khỏi vòng
        first.next = None
        return cast(T, first.value)

    def __iter__(self) -> Iterator[T]:
        s = self._sentinel
        current = s.next
        while current is not s:
            assert current is not None
            yield cast(T, current.value)
            current = current.next

    def reversed_values(self) -> Iterator[T]:
        s = self._sentinel
        current = s.prev
        while current is not s:
            assert current is not None
            yield cast(T, current.value)
            current = current.prev


ring = CircularDoublyList[str]()
assert list(ring) == []

ring.append("A")
ring.append("B")
ring.append("C")
assert list(ring) == ["A", "B", "C"]
assert list(ring.reversed_values()) == ["C", "B", "A"]

assert ring.popleft() == "A"
assert list(ring) == ["B", "C"]
assert ring.popleft() == "B"
assert ring.popleft() == "C"
assert list(ring) == []
assert len(ring) == 0
```

Lớp này cho phép một danh sách hai chiều giữ `S.next = S.prev = S` khi rỗng; `append` và `popleft` vẫn bảo toàn liên kết xuôi và ngược. Giá trị `None` của sentinel chỉ là trường bỏ qua ở nút gác. Nếu kiểu dữ liệu `T` thực sự cho phép `None`, mã vẫn phân biệt sentinel bằng **danh tính nút**, không dựa vào `value is None`. `cast(T, ...)` chỉ phục vụ kiểm tra kiểu tĩnh.

Các vòng `__iter__` và `reversed_values` dừng ngay khi gặp lại **đối tượng sentinel**. Nếu danh sách rỗng, nút đầu chính là sentinel nên không xử lý gì.

### 6.1. Xóa một nút đã biết trong vòng đôi

Nếu đã có một nút `x` **đang thuộc đúng danh sách** (khác sentinel), việc gỡ nó có thể diễn đạt bằng:

```text
left  = x.prev
right = x.next

left.next = right
right.prev = left

x.prev = null
x.next = null
size -= 1
```

Hai nút `left` và `right` có thể chính là sentinel. Do đó công thức này vẫn xử lý được xóa đầu, xóa cuối và xóa phần tử duy nhất, nếu đầu vào hợp lệ và mã cập nhật đúng. Khi xóa phần tử cuối cùng, hai liên kết của sentinel cùng trỏ về nó.

**Tiền điều kiện quan trọng:** `x` phải là nút dữ liệu đang thuộc danh sách, không phải sentinel, không phải nút đã bị xóa, cũng không phải nút của một danh sách khác. Nếu không có cách xác thực quyền sở hữu nút, thao tác xóa theo handle có thể làm hỏng cấu trúc. Việc tìm `x` theo chỉ số hoặc giá trị vẫn tốn thêm `O(n)` trong trường hợp xấu nhất.

## 7. Chứng minh rằng một lượt duyệt kết thúc

Chỉ viết ra vòng lặp chạy được với ba nút chưa đủ để bảo đảm nó luôn dừng. Ta cần dựa vào **bất biến biểu diễn** và một đại lượng tiến triển hữu hạn.

### 7.1. Không sentinel: đúng `n` nút rồi trở lại đầu

Giả sử danh sách có `n > 0` nút và thỏa bất biến: đi theo `next` từ `head` lần lượt qua đúng `n` nút khác nhau, rồi mới trở lại `head`.

Ở lượt thứ `k` (đếm từ 0), biến `current` trỏ tới nút thứ `k` trong vòng. Sau khi xử lý nó, `current = current.next`:

- Với `k < n-1`, con trỏ chưa quay về `head`; vòng tiếp tục.
- Với `k = n-1`, con trỏ trở lại `head`; điều kiện `current is head` đúng và vòng dừng.

Vậy vòng chạy **đúng `n` lần** và xử lý mỗi nút một lần. Với `n = 1`, nó xử lý nút đơn rồi dừng. Với `n = 0`, nhánh kiểm tra rỗng bỏ qua việc duyệt.

Điều kiện này chỉ bảo đảm kết thúc nếu **cấu trúc thực sự đúng**. Nếu vì lỗi lập trình mà đường `next` rơi vào một chu trình khác không chứa `head`, vòng “chờ quay về head” có thể chạy mãi. Do đó chứng minh phải có bất biến “trở về `head` sau đúng `n` bước”, chứ không chỉ dựa vào “danh sách có một chu trình”.

### 7.2. Có sentinel: gặp lại nút gác

Với danh sách vòng đôi có nút gác `S` và `n` nút dữ liệu, bất biến bảo đảm:

```text
S.next → nút thứ 1 → ... → nút thứ n → S
```

Vòng duyệt bắt đầu ở `S.next`, xử lý lần lượt `n` nút dữ liệu và dừng trước khi xử lý `S`. Nếu `n = 0` thì `S.next is S` ngay từ đầu và vòng không chạy. Duyệt qua `prev` cũng dựa trên bất biến tương tự.

### 7.3. Bất biến vòng lặp và trường hợp cấu trúc lỗi

Một bất biến vòng lặp hữu ích là: “Trước mỗi lần xử lý, `current` là nút dữ liệu kế tiếp chưa được xử lý trong lượt duyệt hiện tại; các nút đã xử lý tạo thành tiền tố liên tiếp từ điểm bắt đầu”. Cùng với bất biến biểu diễn, ta chứng minh không bỏ sót/không xử lý lặp.

Trong lúc phát triển có thể **kiểm tra giới hạn bước** để phát hiện dữ liệu hỏng:

```python
current = head
for _ in range(size):
    assert current is not None
    process(current)
    current = current.next
assert current is head
```

Cách này có giới hạn số bước khi `size` hữu hạn, nhưng kết luận “đúng một lượt” chỉ hợp lệ nếu `size` được duy trì chính xác. Nếu cấu trúc hỏng, lệnh `assert` giúp phát hiện một số sai lệch; nó không thay thế việc thiết kế đúng thứ tự cập nhật liên kết. Trong Python, `assert` còn có thể bị vô hiệu khi chạy chế độ tối ưu, nên không dùng làm kiểm tra tham số công khai bắt buộc.

## 8. Cập nhật liên kết an toàn trong danh sách vòng

### 8.1. Chèn giữa hai nút của vòng đôi

Giả sử đã có hai nút kề nhau `left` và `right`, thỏa `left.next is right` và `right.prev is left`. Để chèn nút mới `x` vào giữa:

```text
Trước:
left ⇄ right

Bước 1:
x.prev = left
x.next = right

Bước 2:
left.next = x
right.prev = x

Sau:
left ⇄ x ⇄ right
```

Các mối nối `x.prev` và `x.next` được chuẩn bị trước khi nối nút mới vào vòng. Nếu đảo nhầm thứ tự hoặc quên liên kết ngược, có thể tạo trạng thái mà duyệt xuôi và duyệt ngược cho kết quả khác nhau. Trong mã tuần tự, trạng thái trung gian của vài phép gán cần được che giấu cho tới khi hoàn tất thao tác; với ngoại lệ, callback hoặc nhiều luồng, phải có cơ chế đảm bảo trạng thái hợp lệ không bị quan sát giữa chừng.

### 8.2. Lỗi thường gặp với vòng đơn

Giả sử cần thêm `X` sau nút `B`, trong vòng `A → B → C → A`. Trình tự đúng:

```text
X.next = B.next
B.next = X
```

Nếu làm ngược:

```text
B.next = X
X.next = B.next
```

thì `X.next` có thể trỏ vào chính `X`; xuất hiện một **chu trình con** và mất đường tới phần vòng ban đầu. Khi đó vòng duyệt chờ quay lại `head = A` có thể không bao giờ trở lại điểm bắt đầu.

### 8.3. Xóa và điểm bắt đầu duyệt

Nếu xóa chính nút `head` trong danh sách không sentinel, cần cập nhật `head` hoặc `tail.next` trước khi sử dụng điểm bắt đầu mới. Nếu iterator đã lưu `head` cũ mà nút đó bị xóa, việc kiểm tra “quay về đúng `head` ban đầu” có thể không còn hợp lệ.

Trong một lượt duyệt **vừa xử lý vừa xóa**, phải chọn quy tắc rõ ràng: lưu `next` trước khi gỡ nút, xử lý cập nhật nếu xóa đầu/đuôi, và xác định ranh giới dừng không dựa trên nút đã không còn thuộc danh sách. Với bài học cơ bản, cách an toàn là **không thay đổi cấu trúc khi đang duyệt**, trừ khi API iterator cung cấp thao tác xóa đặc biệt và mô tả chính xác tính hợp lệ của iterator.

## 9. Độ phức tạp thời gian và bộ nhớ

Bảng giả định một nút có thể được cấp phát trong `O(1)`; `n` là số nút; danh sách vòng đơn lưu `tail`, danh sách vòng đôi dùng sentinel và có thể truy cập ngay nút đầu/cuối. Việc tìm nút theo **giá trị hoặc chỉ số** được tính riêng so với chỉnh sửa liên kết.

| Thao tác | Vòng đơn có `tail` | Vòng đôi có sentinel | Lý do |
|---|---|---|---|
| Xem phần tử đầu | `O(1)` | `O(1)` | `tail.next` hoặc `sentinel.next` |
| Xem phần tử cuối | `O(1)` | `O(1)` | `tail` hoặc `sentinel.prev` |
| Thêm đầu | `O(1)` | `O(1)` | Thay số liên kết cố định |
| Thêm cuối | `O(1)` | `O(1)` | Biết sẵn nút cuối |
| Xóa đầu | `O(1)` | `O(1)` | Cập nhật đầu vòng |
| Xóa cuối | `O(n)` xấu nhất | `O(1)` | Vòng đơn phải tìm nút trước đuôi |
| Chèn sau nút đã biết | `O(1)` | `O(1)` | Có thể nối tại chỗ |
| Xóa nút đã biết | Thường cần **nút trước** | `O(1)` với nút hợp lệ | Danh sách đôi có `prev` |
| Tìm phần tử bằng giá trị | `O(n)` | `O(n)` | Duyệt các nút để so sánh |
| Truy cập phần tử thứ `i` | `O(n)` xấu nhất | `O(n)` xấu nhất | Không tính vị trí trực tiếp như mảng |
| Duyệt đủ `n` nút | `O(n)` | `O(n)` | Xử lý mỗi nút đúng một lần |
| Độ dài khi duy trì `size` | `O(1)` | `O(1)` | Trả trường đếm đã cập nhật |
| Tổng bộ nhớ | `O(n)` | `O(n)` | Nút + liên kết; vòng đôi thêm `prev` và nút gác |

Nếu xóa cuối của vòng đơn **chỉ có một nút**, thao tác là `O(1)`; cận `O(n)` trong bảng là trường hợp xấu nhất khi có nhiều nút. Nếu vòng đơn được cấp kèm con trỏ tới **nút đứng trước đuôi**, một lần xóa có thể nhanh, nhưng duy trì con trỏ này hợp lệ sau mọi thao tác là một yêu cầu thiết kế bổ sung.

**Bộ nhớ:** mỗi nút của danh sách vòng đơn thường có một tham chiếu `next`; danh sách vòng đôi có thêm `prev`. Sentinel chỉ thêm `O(1)` bộ nhớ, còn danh sách vòng đôi nói chung tốn thêm một liên kết trên mỗi nút so với vòng đơn. Cả hai có thể kém tính cục bộ cache hơn mảng vì các nút thường được cấp phát riêng.

**Không phải cứ “vòng” là nhanh hơn:** thuộc tính vòng giúp mô hình hóa việc quay lại đầu và đơn giản hóa một số trường hợp biên. Nó **không biến** truy cập theo chỉ số từ `O(n)` thành `O(1)` và cũng không tự làm việc tìm kiếm giá trị nhanh hơn.

## 10. Khi nào nên dùng danh sách vòng?

### 10.1. Phân phối luân phiên (*round-robin*)

Ví dụ có các tác vụ `A, B, C` cần được xem lần lượt, sau `C` quay lại `A`. Một vòng liên kết hỗ trợ ý tưởng:

```text
A → B → C
↑       │
└───────┘

lượt xem: A, B, C, A, B, C, ...
```

Ở **bài toán xử lý vô hạn theo chu kỳ**, việc **không dừng** khi quay lại đầu có thể là chủ đích. Nhưng nếu yêu cầu “xử lý **một vòng** tác vụ hiện có”, phải dừng khi quay lại nút bắt đầu hoặc sau đúng `size` tác vụ. Phân biệt hai ý định này ngay trong hợp đồng sẽ tránh vòng lặp vô hạn ngoài mong muốn.

Nếu số lượng tác vụ thay đổi trong khi xử lý, cần quyết định liệu các tác vụ mới có được tham gia **ngay trong lượt hiện tại** hay chỉ ở lượt sau, và xử lý thế nào nếu tác vụ bắt đầu bị xóa. Đây là vấn đề hợp đồng của bộ lập lịch, không chỉ là việc chọn `while`.

### 10.2. Queue vòng và cấu trúc thay thế

Một queue FIFO không bắt buộc cài bằng danh sách liên kết vòng. **Mảng vòng** có chỉ số `head` và `tail` (hoặc `head` và `size`) cũng hỗ trợ thêm/lấy trong `O(1)` với dung lượng cố định, thường tận dụng bộ nhớ liên tiếp tốt hơn.

Danh sách vòng có thể hữu ích khi cần nhiều thao tác trực tiếp trên các nút đang lưu. Nếu chủ yếu cần `enqueue/dequeue`, nên so sánh với mảng vòng và bộ đệm deque trước khi chọn cấu trúc.

### 10.3. Danh sách quản lý đối tượng và bộ nhớ đệm

Danh sách vòng đôi có sentinel có thể thuận tiện khi một bộ quản lý giữ các handle tới nút và cần đưa nút sang vị trí khác, xóa nút hoặc chèn ở hai đầu. Cơ chế này cũng liên quan đến danh sách liên kết kép trong bộ nhớ đệm LRU.

Nếu đầu vào là **khóa** chứ không phải handle, vẫn cần tìm nút trước. Kết hợp bảng băm ánh xạ khóa → nút có thể cho phép tìm khóa với thời gian kỳ vọng `O(1)`, rồi đổi liên kết trong `O(1)`. Không được tính riêng phần đổi liên kết rồi tuyên bố toàn thao tác theo khóa đều `O(1)` mà bỏ qua khâu tra cứu.

### 10.4. Danh sách vòng so với đồ thị có chu trình

Một danh sách vòng hợp lệ có đường liên kết xác định tạo thành **một vòng đơn** qua tất cả nút dữ liệu theo thứ tự. Đồ thị có chu trình thì tổng quát hơn: một đỉnh có thể có nhiều cạnh ra/vào và có nhiều chu trình khác nhau. Vì vậy, điều kiện dừng duyệt danh sách vòng (“quay lại `head`”) không thể áp dụng nguyên xi cho BFS/DFS trên một đồ thị bất kỳ; đồ thị thường cần tập `visited` hoặc cơ chế đánh dấu để tránh đi lặp.

## 11. Các lỗi duyệt và cách phát hiện

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `while current is not None` trong danh sách vòng hợp lệ | Không gặp `None`; có nguy cơ lặp vô hạn | Dừng khi quay về nút bắt đầu hoặc gặp sentinel |
| Đặt `current = head` rồi `while current is not head` | Không xử lý nút nào | Xử lý ít nhất một lượt trước khi kiểm tra quay về đầu |
| Thoát khi `current.next is head` **trước** khi xử lý nút cuối | Bỏ sót nút cuối | Thay thứ tự xử lý/kiểm tra hoặc dừng sau khi gán `current = current.next` |
| So sánh `current.value == head.value` để dừng | Giá trị trùng nhau có thể khiến dừng sớm | So sánh danh tính nút: `current is head` |
| Dùng `value is None` để nhận sentinel | Nút dữ liệu có thể chứa `None`; nhầm dữ liệu với nút gác | So sánh nút: `current is sentinel` |
| Quên kiểm tra vòng rỗng không sentinel | Truy cập `head.next` trên `None` | Xử lý `head is None` trước |
| Quên cập nhật `tail` sau khi xóa nút cuối cùng | `head/tail/size` mất nhất quán | Phân nhánh riêng cho 0, 1 và nhiều nút |
| Quên cập nhật `prev` hoặc `next` ở vòng đôi | Duyệt xuôi/ngược khác nhau, chu trình bị đứt | Bảo toàn `x.next.prev is x` và `x.prev.next is x` |
| Duyệt theo `size` nhưng `size` không đúng | Bỏ sót hoặc xử lý lặp nút | Kiểm tra `size` khớp số nút và quay lại điểm đầu |
| Xóa hoặc đổi `head` trong lúc dùng `head` cũ làm điểm dừng | Có thể không bao giờ gặp lại nút bắt đầu | Dùng API iterator phù hợp hoặc tránh thay đổi cấu trúc khi duyệt |
| Nghĩ cứ phát hiện chu trình là đã biết đường duyệt hợp lệ | Một chu trình có thể bỏ qua nút hoặc không chứa head | Kiểm tra đầy đủ bất biến biểu diễn, không chỉ có/không có chu trình |

**Cần phân biệt với thuật toán Floyd (rùa–thỏ):** Floyd thường dùng để **phát hiện có chu trình** trong một danh sách mà chưa biết cấu trúc có vòng hay không. Còn khi cài một danh sách vòng theo hợp đồng, ta **đã biết** dạng chu trình phải có; nhiệm vụ là **duyệt đúng một vòng và bảo toàn bất biến**. Floyd không thay thế điều kiện kết thúc dựa trên `head`/`sentinel`, cũng không chứng minh mọi nút của danh sách đều nằm trong vòng hợp lệ.

## 12. Câu hỏi tự luyện và gợi ý

**Bài 1 — Vòng một nút.** Một danh sách vòng đơn chỉ có nút `A`. Giá trị của `tail.next` là gì? Nếu dùng vòng duyệt dừng sau khi đi lại về `head`, nút `A` được xử lý bao nhiêu lần?

*Gợi ý:* `tail.next is tail`; `head is tail`. Phải xử lý `A` **đúng một lần**, sau đó mới kiểm tra quay lại đầu.

**Bài 2 — Điều kiện dừng sai.** Cho `A → B → C → A`, và đoạn mã:

```python
current = head
while current is not head:
    print(current.value)
    current = current.next
```

Vì sao không có kết quả? Hãy sửa bằng mẫu `while True`.

*Gợi ý:* Ngay lần kiểm tra đầu tiên, `current is head` nên điều kiện sai. Chuyển `print` và bước `next` lên trước việc so sánh “quay về head”.

**Bài 3 — Sentinel rỗng.** Với danh sách vòng đôi có sentinel `S` và không có dữ liệu, `S.next` và `S.prev` phải trỏ tới đâu? Vòng `while current is not S` chạy bao nhiêu lần khi `current = S.next`?

*Gợi ý:* Cả hai liên kết trỏ về `S`; vòng chạy **0 lần**.

**Bài 4 — Thêm cuối vòng đơn.** Danh sách `A → B → C → A` có `tail = C`. Mô tả các bước để thêm nút `D` vào cuối và nêu giá trị của `tail`, `tail.next` sau khi thêm.

*Gợi ý:* `D.next = A`, `C.next = D`, `tail = D`; khi đó `tail.next = A`.

**Bài 5 — Xóa nút duy nhất.** Danh sách vòng đơn lưu `tail` và `size`, hiện chỉ có một nút `A`. Xóa đầu cần cập nhật những trường nào? Điều gì sai nếu để `tail` trỏ tới nút vừa xóa?

*Gợi ý:* Đặt `tail = None` và `size = 0`. Nếu giữ `tail`, biểu diễn rỗng sai bất biến và có thể làm lần thêm kế tiếp nối vào nút đã loại.

**Bài 6 — Duyệt hai chiều.** Với `S ⇄ A ⇄ B ⇄ C ⇄ S`, hãy viết dãy nút được xử lý khi duyệt từ `S.next` theo `next` và từ `S.prev` theo `prev`. Nút nào là điều kiện dừng?

*Gợi ý:* Thuận: `A,B,C`; ngược: `C,B,A`. Cả hai dừng **trước khi xử lý `S`**.

**Bài 7 — Xóa giữa.** Trong vòng đôi, đã có tham chiếu tới nút `B` thuộc danh sách `S ⇄ A ⇄ B ⇄ C ⇄ S`. Vì sao xóa `B` có thể `O(1)`? Nếu chỉ biết “xóa phần tử ở chỉ số 1”, toàn thao tác có còn luôn `O(1)` không?

*Gợi ý:* Khi biết nút `B`, có thể nối `A.next = C` và `C.prev = A`. Nếu cần tìm nút theo chỉ số, bước duyệt có thể tốn `O(n)` trong trường hợp xấu nhất.

**Bài 8 — Chu trình sai.** Một vòng lẽ ra là `A → B → C → A`, nhưng do gán sai, `B.next = B`. Điều gì xảy ra khi duyệt từ `head = A` với điều kiện “dừng khi quay về `A`”? Bất biến nào bị vi phạm?

*Gợi ý:* Sau `A` sẽ lặp mãi tại `B`, không trở về `A`. Bất biến “đi qua đúng `size` nút khác nhau rồi về `head`” bị phá.

**Bài 9 — Chọn cấu trúc.** Một chương trình chỉ cần thêm/lấy theo FIFO trên tối đa 1.024 phần tử, rất ít chèn hoặc xóa ở giữa. Vì sao **mảng vòng** có thể tốt hơn danh sách vòng liên kết?

*Gợi ý:* Hai cách đều đạt `O(1)` cho thêm/lấy, nhưng mảng vòng cấp bộ đệm trước và thường có tính cục bộ bộ nhớ tốt hơn, không cấp phát từng nút.

**Bài 10 — Luân phiên vô hạn hay duyệt một lượt.** Trong hệ thống round-robin, khi nào là đúng khi liên tục đi theo `next` mà **không dừng** lúc quay về nút bắt đầu? Khi nào phải dừng?

*Gợi ý:* Chạy liên tục khi hợp đồng là bộ điều phối hoạt động cho đến khi nhận tín hiệu dừng. Nếu chỉ cần “xử lý mỗi tác vụ hiện tại một lần”, phải kết thúc sau đúng một vòng (hoặc một số bước đã định).

---

**Điểm cần nắm:** Danh sách vòng đơn nối `tail.next` về `head`; danh sách vòng đôi còn duy trì liên kết `prev` đối xứng, thường dùng sentinel để đơn giản hóa trường hợp rỗng và thao tác hai đầu. Điều kiện kết thúc duyệt phải dựa trên **quay lại đúng nút bắt đầu**, **gặp đúng sentinel**, hoặc **đủ `size` bước kèm bất biến chính xác**. Không dùng `null` để kết thúc một vòng hợp lệ. Chọn biểu diễn dựa trên thao tác thêm/xóa, nhu cầu đi ngược, chi phí truy cập theo chỉ số, bộ nhớ và khả năng duy trì liên kết nhất quán.
