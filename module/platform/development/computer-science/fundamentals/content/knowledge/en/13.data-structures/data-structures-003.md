# Danh sách liên kết và đánh đổi giữa truy cập với cập nhật

> **Chương:** Cấu trúc dữ liệu  
> **Trọng tâm:** Cách danh sách liên kết tổ chức các nút bằng tham chiếu, vì sao việc truy cập theo vị trí có thể chậm nhưng thao tác thay đổi liên kết tại vị trí **đã biết** có thể nhanh, và khi nào nên chọn hoặc tránh danh sách liên kết trong phần mềm thực tế.

Hãy hình dung một danh sách các công việc đang chờ xử lý. Với một **mảng động**, bạn có thể đọc ngay phần tử ở vị trí thứ 500 bằng chỉ số. Nhưng nếu muốn chèn một công việc vào đầu, nhiều phần tử hiện có có thể phải dịch chỗ để dành vị trí. Với một **danh sách liên kết**, mỗi công việc nằm trong một nút và giữ thông tin về nút kế tiếp: chèn vào đầu có thể chỉ cần tạo nút mới và sửa một vài tham chiếu. Đổi lại, muốn tới công việc thứ 500, ta thường phải **đi qua 499 nút trước đó**.

Đây là một đánh đổi điển hình của thiết kế cấu trúc dữ liệu:

\[
\boxed{\text{Truy cập trực tiếp thuận tiện}\quad\longleftrightarrow\quad
\text{thay đổi liên kết cục bộ thuận tiện}.}
\]

Tuy nhiên, không nên kết luận “danh sách liên kết chèn/xóa luôn \(O(1)\)” hoặc “mảng luôn chậm khi cập nhật”. **Chi phí tìm vị trí, kiểu cập nhật, mô hình bộ nhớ và môi trường thực thi** quyết định hiệu năng thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **nút** (*node*), **tham chiếu/liên kết** (*link*), **đầu danh sách** (*head*), **đuôi danh sách** (*tail*) và **danh sách rỗng**.
2. Phân biệt danh sách liên kết **đơn**, **đôi** và **vòng**; hiểu lợi ích và chi phí của mỗi dạng.
3. Phân tích độ phức tạp của truy cập theo chỉ số, tìm kiếm, duyệt, chèn và xóa, trong đó nêu rõ điều kiện “**đã có tham chiếu tới nút/vị trí cần thao tác**”.
4. Cài đặt và kiểm chứng các thao tác cơ bản của danh sách liên kết đơn bằng Python.
5. So sánh danh sách liên kết với mảng động theo thời gian, bộ nhớ, tính cục bộ bộ nhớ và cập nhật ở đầu, giữa, cuối.
6. Dùng **bất biến cấu trúc** để tránh mất nút, tạo vòng lặp ngoài ý muốn hoặc làm hỏng con trỏ đuôi.
7. Nhận biết trường hợp danh sách đôi kết hợp bảng băm, chẳng hạn **LRU cache**, có thể giúp di chuyển/xóa nút nhanh.
8. Chọn cấu trúc phù hợp với các hệ thống xử lý hàng đợi, lịch tác vụ, dữ liệu có liên kết và những tải truy vấn thực tế.

## 2. Từ mảng liên tiếp đến chuỗi các nút

Một **danh sách** ở mức khái niệm là dãy phần tử có thứ tự: phần tử đầu, phần tử tiếp theo, v.v. Nhưng có nhiều **cách biểu diễn** dãy này.

### 2.1. Mảng động: vị trí được suy ra từ chỉ số

Trong mô hình mảng thông thường, các ô lưu phần tử hoặc tham chiếu phần tử được bố trí liên tiếp theo chỉ số:

```text
Chỉ số:      0      1      2      3
          +------+------+------+------+
Mảng:     |  A   |  B   |  C   |  D   |
          +------+------+------+------+
```

Với một mảng hỗ trợ truy cập ngẫu nhiên, phần tử chỉ số \(i\) có thể được định vị bằng phép tính địa chỉ trong mô hình chi phí đơn vị, nên truy cập `a[i]` thường được xem là \(O(1)\).

Trong Python, kiểu `list` là **mảng động lưu tham chiếu tới đối tượng**, không phải danh sách liên kết. Chi tiết này rất quan trọng: viết tên biến `linked_list` không biến một đối tượng Python `list` thành cấu trúc liên kết.

### 2.2. Danh sách liên kết: thứ tự được ghi bằng tham chiếu

Trong **danh sách liên kết đơn** (*singly linked list*), mỗi nút chứa:

- **Dữ liệu** (*value*): giá trị của phần tử.
- **`next`**: tham chiếu tới nút kế tiếp hoặc giá trị đặc biệt chỉ rằng không có nút kế tiếp.

Ta chỉ cần giữ tham chiếu tới nút đầu:

```text
head
 |
 v
+-----------+     +-----------+     +-----------+     +-----------+
| A | next  | --> | B | next  | --> | C | next  | --> | D | None  |
+-----------+     +-----------+     +-----------+     +-----------+
```

Các nút **không bắt buộc** nằm ở những địa chỉ bộ nhớ liền nhau. Liên kết chỉ cho biết nút nào đứng tiếp theo trong **thứ tự logic**, không cam kết chúng nằm gần nhau trong bộ nhớ vật lý.

Để đọc nút thứ \(i\) tính từ đầu, chương trình phải lần theo chuỗi `next`:

\[
\text{head}\to\text{next}\to\cdots\to\text{nút cần tìm}.
\]

Vì vậy truy cập theo chỉ số thường mất \(O(i+1)\) bước trong danh sách liên kết đơn; ở cuối danh sách là \(O(n)\).

### 2.3. Nút, danh sách và giá trị là ba khái niệm khác nhau

Giả sử các nút chứa `[5, 8, 5]`:

- Có **ba nút**.
- Chỉ có **hai giá trị phân biệt**.
- Hai nút cùng chứa giá trị 5 vẫn có **danh tính nút** khác nhau.

Nếu một thao tác yêu cầu xóa **nút thứ hai chứa 5**, không thể chỉ dùng giá trị 5 để xác định chính xác nút nếu không có quy ước vị trí hoặc tham chiếu tương ứng.

Danh sách liên kết là **cấu trúc liên kết giữa những nút**; nó không phải tập hợp tự động loại bỏ giá trị trùng.

## 3. Các dạng danh sách liên kết

### 3.1. Danh sách liên kết đơn

Mỗi nút chỉ có một tham chiếu `next`:

```mermaid
flowchart LR
    H["head"] --> A["A"]
    A --> B["B"]
    B --> C["C"]
    C --> N["None"]
```

Ưu điểm:

- Dễ cài đặt các thao tác cơ bản.
- Khi **đã biết nút trước vị trí chèn/xóa**, chỉ cần sửa vài liên kết.
- Nút lưu ít liên kết hơn danh sách đôi.

Giới hạn:

- Chỉ đi **thuận** một cách tự nhiên.
- Muốn biết nút **đứng trước** một nút bất kỳ, thường phải duyệt từ đầu nếu chưa giữ tham chiếu đó.
- Muốn xóa nút cuối, dù có `tail`, vẫn cần biết nút áp chót để sửa `next`.

### 3.2. Danh sách liên kết đôi

Mỗi nút có cả `prev` (trước) và `next` (sau):

```text
None <- [A] <-> [B] <-> [C] -> None
         ^                     ^
        head                  tail
```

Ưu điểm:

- Có thể duyệt từ đầu hoặc từ cuối.
- Nếu đã có tham chiếu tới **một nút thuộc đúng danh sách**, có thể xóa nút đó bằng cách nối hai hàng xóm với nhau trong \(O(1)\).
- Thuận tiện khi cần di chuyển một nút đã biết từ vị trí hiện tại ra đầu hoặc cuối.

Đánh đổi:

- Mỗi nút giữ thêm một liên kết `prev`, tăng chi phí bộ nhớ.
- Mỗi thao tác phải duy trì **hai chiều liên kết**, dễ phát sinh lỗi hơn.
- Nếu không có cấu trúc phụ, **tìm nút theo giá trị** vẫn thường \(O(n)\).

### 3.3. Danh sách liên kết vòng

Trong **danh sách liên kết vòng** (*circular linked list*), nút cuối trỏ về nút đầu thay vì `None`:

```text
head -> [A] -> [B] -> [C]
         ^             |
         +-------------+
```

Danh sách vòng có thể là liên kết đơn hoặc liên kết đôi. Nó phù hợp với một số bài toán cần lặp qua các phần tử theo vòng, như một vòng phân công công việc có cấu trúc.

**Chú ý:** vì không có `None` để đánh dấu cuối, vòng duyệt phải xác định rõ **điều kiện kết thúc**, chẳng hạn dừng khi quay lại `head` sau khi xử lý đúng một vòng. Nếu dùng vòng lặp “đến khi `next is None`” trên danh sách vòng, chương trình có thể chạy mãi.

### 3.4. Nút lính canh (*sentinel node*)

Một số cài đặt dùng **nút giả** ở đầu, cuối hoặc cả hai. Nút lính canh không đại diện cho phần tử dữ liệu thông thường; nó giúp thao tác chèn/xóa tránh nhiều trường hợp đặc biệt ở danh sách rỗng hoặc ở biên.

Ví dụ, với danh sách đôi:

```text
[HEAD_SENTINEL] <-> [A] <-> [B] <-> [TAIL_SENTINEL]
```

Khi xóa A hoặc B, ta luôn có hai nút láng giềng hợp lệ để cập nhật. Nhưng phải **không tính sentinel là dữ liệu người dùng** và luôn bảo vệ bất biến liên kết hai chiều.

## 4. Bảng độ phức tạp: truy cập không giống cập nhật

Đặt \(n\) là số phần tử. Xét **mảng động** và danh sách liên kết cài đặt theo mô hình thông thường; chi phí chỉ xét thao tác liên kết/di chuyển tham chiếu, không tính chi phí sao chép hoặc hủy đối tượng dữ liệu rất lớn.

| Thao tác | Mảng động | Liên kết đơn (head; có tail nếu nêu) | Liên kết đôi (head + tail) |
| --- | --- | --- | --- |
| Truy cập phần tử chỉ số \(i\) | \(O(1)\) | \(O(n)\) trường hợp xấu nhất | \(O(n)\) trường hợp xấu nhất |
| Tìm phần tử theo giá trị | \(O(n)\) nếu chưa có chỉ mục | \(O(n)\) | \(O(n)\) |
| Duyệt hết \(n\) phần tử | \(O(n)\) | \(O(n)\) | \(O(n)\) |
| Thêm vào **đầu** | \(O(n)\) nếu phải dịch các phần tử | \(O(1)\) | \(O(1)\) |
| Thêm vào **cuối** | \(O(1)\) **bình quân phân bổ** | \(O(n)\) nếu không giữ tail; \(O(1)\) nếu có tail | \(O(1)\) nếu có tail |
| Chèn **sau một nút đã biết** | Không có nút tương ứng; chèn giữa mảng \(O(n)\) | \(O(1)\) | \(O(1)\) |
| Xóa **nút đã biết** | Xóa phần tử giữa mảng thường \(O(n)\) | Cần biết **nút trước**; nếu có thì \(O(1)\) | \(O(1)\), nếu có nút và danh sách được quản lý đúng |
| Xóa ở **đầu** | \(O(n)\) do dịch phần tử | \(O(1)\) | \(O(1)\) |
| Xóa ở **cuối** | \(O(1)\) | \(O(n)\) để tìm nút áp chót | \(O(1)\) nhờ `prev` và tail |
| Bộ nhớ cho liên kết / phần tử | Ít overhead điều khiển hơn trong mảng tham chiếu | Một liên kết `next` mỗi nút | Hai liên kết `prev`, `next` mỗi nút |

**Điểm then chốt:** hàng “chèn sau một nút đã biết” khác với “chèn ở vị trí thứ \(i\)”. Nếu đề bài chỉ cho chỉ số \(i\), danh sách liên kết phải **tìm nút trước**: tổng thời gian thường là \(O(n)\). Không thể chỉ lấy bước **sửa liên kết \(O(1)\)** rồi bỏ qua chi phí tìm vị trí.

Các bậc thời gian trong bảng là tính chất của những **cách cài đặt đã nêu**, không phải của mọi ngôn ngữ hoặc mọi cấu trúc gọi là “list”. Ví dụ, `collections.deque` trong Python được tối ưu cho thêm/xóa hai đầu bằng một cấu trúc các khối; nó không đồng nghĩa với danh sách liên kết đơn mỗi nút một phần tử.

### 4.1. Chi phí “tìm vị trí + sửa liên kết”

Với danh sách liên kết, có thể tách:

\[
\boxed{T_{\text{thao tác}}=
T_{\text{tìm vị trí}}+T_{\text{sửa liên kết}}.}
\]

Nếu đã có nút đứng trước vị trí chèn, \(T_{\text{tìm vị trí}}=O(1)\) vì không cần tìm thêm và \(T_{\text{sửa liên kết}}=O(1)\).

Nếu chỉ có một chỉ số hoặc giá trị cần tìm, \(T_{\text{tìm vị trí}}\) có thể là \(O(n)\); tổng thời gian vẫn \(O(n)\), dù việc sửa liên kết chỉ mất hằng số bước.

### 4.2. Vì sao mảng động thêm cuối thường nhanh?

Mảng động thường **dành dư dung lượng** so với số phần tử hiện có. Khi còn chỗ, thêm một phần tử cuối mảng chỉ cần đặt vào ô trống và tăng độ dài. Khi hết chỗ, mảng có thể phải cấp phát vùng lớn hơn và sao chép các tham chiếu hiện có, khiến **một lần thêm cụ thể** mất \(O(n)\).

Nếu chính sách tăng dung lượng phù hợp, tổng chi phí của nhiều lần thêm có thể được phân bổ để đạt **\(O(1)\) bình quân phân bổ** (*amortized*). Điều đó khác với khẳng định mọi lần thêm đều \(O(1)\) trong trường hợp xấu nhất.

## 5. Cách hoạt động của các thao tác trên danh sách đơn

Cho danh sách:

```text
head -> [A] -> [B] -> [D] -> None
```

### 5.1. Chèn vào đầu: \(O(1)\)

Ta muốn thêm X vào đầu:

```text
Trước: head -> [A] -> [B] -> [D] -> None

Bước 1: new.next = head
Bước 2: head = new

Sau:   head -> [X] -> [A] -> [B] -> [D] -> None
```

Ta chỉ thay đổi tham chiếu của nút mới và `head`; số nút cũ không ảnh hưởng tới số bước sửa liên kết.

**Danh sách rỗng:** nếu trước đó `head=None`, nút mới vừa là `head` vừa là `tail`. Quên cập nhật `tail` trong trường hợp này có thể làm hỏng thao tác thêm cuối sau đó.

### 5.2. Chèn sau nút đã biết: \(O(1)\)

Ta đã có tham chiếu tới nút B và muốn thêm X sau B:

```text
Trước: [A] -> [B] -> [D]

new.next = B.next
B.next = new

Sau:   [A] -> [B] -> [X] -> [D]
```

**Thứ tự gán quan trọng.** Nếu làm `B.next = new` trước rồi quên lưu liên kết cũ, có thể mất đường tới phần còn lại của danh sách. Cần gắn `new.next` tới nút sau B trước, sau đó mới đổi `B.next`.

Nếu B là nút cuối, phải cập nhật `tail = new`.

### 5.3. Xóa sau nút đã biết: \(O(1)\)

Muốn bỏ C trong:

```text
head -> [A] -> [B] -> [C] -> [D] -> None
```

Khi **đã có tham chiếu tới B**, ta có thể:

```text
removed = B.next       # C
B.next = removed.next  # B nối thẳng tới D
```

Không cần dịch D về một ô bộ nhớ khác. Nhưng nếu C là nút cuối, phải cập nhật `tail=B`. Trong ngôn ngữ quản lý bộ nhớ thủ công còn phải xử lý giải phóng C an toàn; trong ngôn ngữ thu gom rác cần tránh giữ tham chiếu không còn cần thiết.

### 5.4. Xóa nút đã biết trên danh sách đơn

**Không nên phát biểu chung** “có con trỏ tới C thì xóa C luôn \(O(1)\)” cho danh sách đơn. Để nối từ B sang D, ta cần biết **B**, nhưng C **không chứa liên kết tới B**.

Có một mẹo đặc biệt sao chép dữ liệu của nút sau sang C rồi bỏ nút sau, nhưng mẹo này:

- Không dùng được khi C là **nút cuối**.
- Thay đổi **danh tính nút** và có thể gây sai nếu bên ngoài giữ tham chiếu tới các nút.
- Không phù hợp khi việc sao chép giá trị hoặc thao tác trên đối tượng có ý nghĩa nghiệp vụ riêng.

Trong bài học cơ bản, cách đúng và dễ kiểm chứng là **giữ nút trước** hoặc dùng danh sách đôi nếu yêu cầu xóa nút bất kỳ theo tham chiếu.

### 5.5. Tìm theo chỉ số: \(O(n)\)

```text
head -> node[0] -> node[1] -> node[2] -> ... -> node[i]
```

Để tới `node[i]`, chương trình duyệt đúng \(i\) liên kết kể từ đầu nếu chỉ có `head`. Không thể tự tính vị trí bộ nhớ của nút thứ \(i\) theo công thức địa chỉ giống mảng, vì các nút có thể nằm rải rác.

Danh sách đôi có `tail` có thể chọn duyệt từ đầu hoặc cuối, nên số bước tối đa có thể giảm về khoảng \(\min(i,n-1-i)\), nhưng trường hợp xấu nhất vẫn \(O(n)\).

## 6. Cài đặt danh sách liên kết đơn bằng Python

Ví dụ sau cố ý cài đặt **nút và liên kết** thay vì dùng `list` làm nơi lưu toàn bộ dữ liệu. `list` chỉ xuất hiện trong hàm `to_list` để **xuất kết quả phục vụ kiểm tra**, không phải cấu trúc bên trong danh sách liên kết.

### 6.1. Định nghĩa nút và danh sách

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(eq=False)
class Node(Generic[T]):
    value: T
    next: Node[T] | None = None


class SinglyLinkedList(Generic[T]):
    def __init__(self) -> None:
        self.head: Node[T] | None = None
        self.tail: Node[T] | None = None
        self.size = 0

    def push_front(self, value: T) -> Node[T]:
        node = Node(value, self.head)
        self.head = node
        if self.tail is None:
            self.tail = node
        self.size += 1
        return node

    def append(self, value: T) -> Node[T]:
        node = Node(value)
        if self.tail is None:
            self.head = node
        else:
            self.tail.next = node
        self.tail = node
        self.size += 1
        return node

    def pop_front(self) -> T:
        if self.head is None:
            raise IndexError("Không thể lấy từ danh sách rỗng")

        removed = self.head
        self.head = removed.next
        if self.head is None:
            self.tail = None
        removed.next = None
        self.size -= 1
        return removed.value

    def find_first(self, value: T) -> Node[T] | None:
        cur = self.head
        while cur is not None:
            if cur.value == value:
                return cur
            cur = cur.next
        return None

    def to_list(self) -> list[T]:
        values: list[T] = []
        cur = self.head
        while cur is not None:
            values.append(cur.value)
            cur = cur.next
        return values


ds = SinglyLinkedList[int]()
ds.append(20)
ds.push_front(10)
ds.append(30)
assert ds.to_list() == [10, 20, 30]
assert ds.size == 3
assert ds.pop_front() == 10
assert ds.to_list() == [20, 30]
```

**Điểm thiết kế:** `Node` dùng `eq=False` để mỗi nút có **danh tính đối tượng** độc lập với giá trị của nó. Việc so sánh giá trị trong `find_first` vẫn hoạt động thông qua `cur.value == value`. Đối với dữ liệu biến đổi hoặc có quy tắc so sánh đặc biệt, phải định nghĩa rõ thế nào là bằng nhau.

Đoạn mã là ví dụ **cho một luồng thao tác tuần tự**. Nó chưa khóa để bảo vệ cập nhật đồng thời, chưa có cơ chế kiểm tra nút thuộc danh sách và chưa triển khai mọi phương thức của một container sản xuất.

### 6.2. Chèn sau nút và xóa nút đầu tiên theo giá trị

Có thể bổ sung hai phương thức vào `SinglyLinkedList`:

```python
def insert_after(self: SinglyLinkedList[T],
                 prev: Node[T], value: T) -> Node[T]:
    """Giả định prev là nút hiện thuộc danh sách này."""
    node = Node(value, prev.next)
    prev.next = node
    if self.tail is prev:
        self.tail = node
    self.size += 1
    return node


def remove_first(self: SinglyLinkedList[T], value: T) -> bool:
    """Xóa nút đầu tiên có giá trị bằng value."""
    prev: Node[T] | None = None
    cur = self.head

    while cur is not None:
        if cur.value == value:
            if prev is None:
                self.head = cur.next
            else:
                prev.next = cur.next

            if self.tail is cur:
                self.tail = prev

            cur.next = None
            self.size -= 1
            return True

        prev = cur
        cur = cur.next

    return False


# Gắn hai phương thức vào lớp để tiện chạy ví dụ độc lập trong cùng file.
SinglyLinkedList.insert_after = insert_after
SinglyLinkedList.remove_first = remove_first

ds = SinglyLinkedList[int]()
ds.append(10)
giua = ds.append(20)
ds.append(30)

ds.insert_after(giua, 25)
assert ds.to_list() == [10, 20, 25, 30]
assert ds.remove_first(20) is True
assert ds.to_list() == [10, 25, 30]
assert ds.remove_first(99) is False
assert ds.size == 3
```

Trong mã hoàn chỉnh, nên đặt `insert_after` và `remove_first` **bên trong định nghĩa lớp** thay vì gắn động như minh họa. Đoạn trên tách riêng phần thân thao tác để người học tập trung vào các bước sửa liên kết; cú pháp gắn phương thức động không phải khuyến nghị thiết kế API cho dự án thật.

**Tiền điều kiện đặc biệt của `insert_after`:** `prev` phải **thuộc đúng danh sách này**. Nếu truyền một nút của danh sách khác, phương thức có thể cập nhật liên kết ngoài danh sách và làm `size` sai. Một container sản xuất có thể dùng handle mang thông tin chủ sở hữu, kiểm tra tư cách thành viên hoặc không công khai API nhận nút tùy ý.

### 6.3. Truy cập theo chỉ số

```python
def get_at(self: SinglyLinkedList[T], index: int) -> T:
    if not (0 <= index < self.size):
        raise IndexError("Chỉ số ngoài phạm vi")

    cur = self.head
    for _ in range(index):
        assert cur is not None
        cur = cur.next

    assert cur is not None
    return cur.value


SinglyLinkedList.get_at = get_at

ds = SinglyLinkedList[int]()
for x in (4, 7, 9, 12):
    ds.append(x)
assert ds.get_at(0) == 4
assert ds.get_at(3) == 12
```

Vòng `for` di chuyển từ nút đầu qua `index` liên kết. Với `index=0` không phải di chuyển; với `index=n-1`, cần đi qua gần toàn bộ danh sách. Bởi vậy không nên dùng nhiều lần `get_at(i)` như cách duyệt mảng.

**Một lỗi độ phức tạp dễ mắc:** duyệt danh sách liên kết bằng `for i in range(n): get_at(i)` sẽ cần:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}2
\]

bước đi theo liên kết, tức \(O(n^2)\). Trong khi đó duyệt trực tiếp với `cur = cur.next` chỉ mất \(O(n)\).

### 6.4. Vì sao `head`, `tail`, `size` phải cùng đúng?

Ta có thể nêu các **bất biến**:

1. Nếu `size == 0` thì `head is None` và `tail is None`.
2. Nếu `size > 0` thì `head` và `tail` đều là nút hợp lệ trong danh sách.
3. Nếu `size > 0` thì `tail.next is None` đối với danh sách đơn **không vòng**.
4. Đi theo `next` từ `head` tới `None` thăm đúng `size` nút và cuối cùng gặp `tail`.
5. Không có chu trình ngoài ý muốn trong danh sách đơn tuyến tính.

Thêm/xóa một nút phải bảo toàn tất cả bất biến đó. Ví dụ, xóa phần tử cuối còn lại nhưng không đặt `tail=None` làm danh sách nhìn rỗng từ `head` trong khi `tail` vẫn trỏ tới nút cũ.

## 7. Các trường hợp biên cần xử lý

| Tình huống | Hành vi đúng và cập nhật cần chú ý |
| --- | --- |
| Thêm vào danh sách rỗng | Nút mới vừa là `head` vừa là `tail`, `size=1`. |
| Thêm vào đầu danh sách không rỗng | Nút mới trỏ tới `head` cũ, cập nhật `head`. |
| Thêm vào cuối khi có tail | `tail.next` trỏ nút mới; `tail` đổi sang nút mới. |
| Xóa phần tử đầu | `head` đổi thành `head.next`. |
| Xóa phần tử duy nhất | Cả `head` và `tail` trở thành `None`. |
| Xóa nút cuối | Cập nhật `tail` thành nút trước đó và `tail.next=None`. |
| Xóa giá trị không tồn tại | Không đổi liên kết hoặc kích thước; báo không tìm thấy. |
| Có giá trị trùng | Định nghĩa xóa **đầu tiên**, **cuối cùng** hay **tất cả**. |
| Truy cập chỉ số âm hoặc bằng kích thước | Từ chối hoặc nêu quy ước riêng nếu hỗ trợ chỉ số âm. |
| Truyền một nút không thuộc danh sách | Phải từ chối hoặc có cơ chế tiền điều kiện rõ. |
| Nút bị chia sẻ giữa hai danh sách | Có thể phá cả hai cấu trúc khi một phía sửa liên kết. |

### 7.1. Kiểm thử các thao tác cơ bản

Với mã `SinglyLinkedList` và hai phương thức bổ sung ở mục 6, ta có thể xây các ca kiểm tra:

```python
ds = SinglyLinkedList[int]()
assert ds.to_list() == []
assert ds.size == 0
assert ds.head is None
assert ds.tail is None

ds.push_front(5)
assert ds.to_list() == [5]
assert ds.head is ds.tail

assert ds.remove_first(5) is True
assert ds.to_list() == []
assert ds.head is None and ds.tail is None

ds.append(1)
ds.append(2)
ds.append(1)
assert ds.remove_first(1) is True
assert ds.to_list() == [2, 1]
assert ds.tail is not None and ds.tail.value == 1

assert ds.remove_first(1) is True
assert ds.to_list() == [2]
assert ds.tail is ds.head
```

Đây là **mã kiểm thử minh họa**, không phải tuyên bố đã chạy test trong dự án. Trong thực tế nên kiểm tra cả bất biến sau nhiều chuỗi thao tác và khi phát hiện đầu vào không hợp lệ.

### 7.2. Kiểm tra bất biến bằng một hàm xác minh

```python
def kiem_tra_bat_bien(ds: SinglyLinkedList[T]) -> None:
    if ds.size == 0:
        assert ds.head is None and ds.tail is None
        return

    assert ds.head is not None and ds.tail is not None
    assert ds.tail.next is None

    da_tham: set[int] = set()
    dem = 0
    cur = ds.head
    last: Node[T] | None = None

    while cur is not None:
        identity = id(cur)
        assert identity not in da_tham, "Xuất hiện chu trình"
        da_tham.add(identity)
        dem += 1
        last = cur
        cur = cur.next

    assert dem == ds.size
    assert last is ds.tail
```

Trong Python, `id(cur)` giúp phân biệt **danh tính đối tượng** ở những lần kiểm tra khi các nút vẫn còn được giữ tham chiếu. Hàm trên có chi phí \(O(n)\) thời gian và \(O(n)\) bộ nhớ cho tập đã thăm, phù hợp với kiểm thử/debug, **không** nhất thiết phải chạy sau mọi thao tác trong môi trường sản xuất.

## 8. Đảo ngược danh sách: ví dụ thao tác con trỏ

Với danh sách:

```text
A -> B -> C -> None
```

ta muốn:

```text
C -> B -> A -> None
```

Ta dùng ba tham chiếu:

- `prev`: phần đã đảo.
- `cur`: nút đang xử lý.
- `next_node`: lưu nút kế tiếp **trước khi sửa `cur.next`**.

```python
def reverse(self: SinglyLinkedList[T]) -> None:
    prev: Node[T] | None = None
    cur = self.head
    self.tail = self.head

    while cur is not None:
        next_node = cur.next
        cur.next = prev
        prev = cur
        cur = next_node

    self.head = prev


SinglyLinkedList.reverse = reverse

ds = SinglyLinkedList[int]()
for value in (10, 20, 30):
    ds.append(value)
ds.reverse()
assert ds.to_list() == [30, 20, 10]
assert ds.head is not None and ds.head.value == 30
assert ds.tail is not None and ds.tail.value == 10
kiem_tra_bat_bien(ds)
```

### 8.1. Chứng minh ý tưởng đúng bằng bất biến

Tại đầu mỗi vòng:

1. Chuỗi bắt đầu từ `prev` gồm những nút đã xử lý, **được nối theo thứ tự ngược** so với thứ tự gốc.
2. Chuỗi bắt đầu từ `cur` gồm những nút **chưa xử lý**, giữ nguyên thứ tự gốc.
3. Hai chuỗi không có nút chung và hợp lại thành toàn bộ các nút ban đầu.

Mỗi vòng lấy một nút từ đầu phần chưa xử lý, đổi liên kết của nó để đứng đầu phần đã đảo. Khi `cur is None`, không còn nút chưa xử lý; `prev` là đầu chuỗi đảo hoàn chỉnh.

Mỗi nút được xử lý đúng một lần, nên thời gian \(O(n)\). Phương thức giữ số lượng **tham chiếu điều khiển** cố định, nên bộ nhớ phụ trợ \(O(1)\) trong mô hình thao tác liên kết. Nó không tạo một bản sao các nút.

### 8.2. Một thứ tự gán sai có thể làm mất danh sách

Nếu viết:

```python
# SAI nếu chưa lưu nút tiếp theo:
# cur.next = prev
# cur = cur.next
```

sau khi đặt `cur.next = prev`, liên kết tới phần chưa duyệt có thể đã bị ghi đè. `cur = cur.next` lúc đó đi **ngược về phần đã xử lý**, không phải tới nút tiếp theo cũ. Vì vậy `next_node = cur.next` phải được lưu **trước khi đổi liên kết**.

Đây là ví dụ điển hình cho việc cấu trúc dữ liệu có thể đạt thời gian tốt nhưng **đòi hỏi kiểm soát bất biến cẩn thận**.

## 9. Danh sách liên kết đôi: xóa nút đã biết trong \(O(1)\)

Với mỗi nút có hai liên kết:

```text
prev <-> [node] <-> next
```

Muốn loại bỏ `node`, ta nối hai hàng xóm lại:

```text
node.prev.next = node.next
node.next.prev = node.prev
```

Đoạn trên là **ý tưởng lõi** và cần xử lý riêng trường hợp không có hàng xóm nếu không dùng sentinel.

### 9.1. Pseudocode với hai nút sentinel

Giả sử danh sách đôi có `head_sentinel`, `tail_sentinel` và mọi nút dữ liệu luôn nằm giữa hai sentinel. Để loại bỏ một nút dữ liệu đã biết:

```text
REMOVE(node):
    yêu cầu node là một nút dữ liệu thuộc danh sách
    left  = node.prev
    right = node.next
    left.next  = right
    right.prev = left
    node.prev = None
    node.next = None
    size -= 1
```

Vì luôn có hai sentinel ở biên, `left` và `right` hợp lệ khi `node` là nút dữ liệu đang nằm trong danh sách. Số lần đọc/ghi liên kết là hằng số, nên thao tác xóa **sau khi đã có đúng nút** là \(O(1)\).

Nhưng **tìm node theo giá trị** vẫn có thể mất \(O(n)\). Việc có `prev` không tự tạo một bảng tra cứu theo giá trị.

### 9.2. Giữ hai chiều liên kết nhất quán

Với hai nút liên tiếp A và B:

\[
A.next=B\quad\Longleftrightarrow\quad B.prev=A
\]

trong danh sách đôi bình thường, ngoài các quy tắc đặc biệt ở sentinel hoặc vòng.

Nếu khi xóa B ta chỉ cập nhật `A.next` mà quên `C.prev`, duyệt thuận có thể đúng nhưng duyệt ngược sai. Vì vậy bất biến hai chiều phải được kiểm tra, không chỉ kết quả `to_list` khi đi từ đầu.

### 9.3. Chèn trước nút đã biết

Với sentinel, chèn X trước B:

```text
left = B.prev
X.prev = left
X.next = B
left.next = X
B.prev = X
```

Thao tác tốn \(O(1)\) vì đã có B. **Nếu chỉ biết vị trí thứ 1000**, việc tìm B vẫn thường \(O(n)\).

## 10. Phát hiện chu trình bằng hai con trỏ

Trong danh sách đơn **không vòng**, nút cuối phải có `next=None`. Nhưng do lỗi cập nhật hoặc thao tác trộn các nút, danh sách có thể xuất hiện chu trình:

```text
head -> [A] -> [B] -> [C] -> [D]
                ^             |
                +-------------+
```

Nếu duyệt bằng:

```python
# Không an toàn khi danh sách có chu trình:
# while cur is not None:
#     cur = cur.next
```

vòng lặp sẽ không dừng nếu đường đi từ `head` đi vào chu trình.

### 10.1. Thuật toán “rùa và thỏ” của Floyd

Giữ hai tham chiếu:

- `slow` di chuyển **một liên kết** mỗi vòng.
- `fast` di chuyển **hai liên kết** mỗi vòng.

Nếu có chu trình, hai con trỏ cuối cùng gặp nhau. Nếu không có chu trình, `fast` sẽ tới cuối.

```python
def co_chu_trinh(head: Node[T] | None) -> bool:
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        assert slow is not None
        slow = slow.next
        fast = fast.next.next

        if slow is fast:
            return True

    return False


a = Node(1)
b = Node(2)
c = Node(3)
a.next = b
b.next = c

assert co_chu_trinh(a) is False
c.next = b
assert co_chu_trinh(a) is True
c.next = None  # Khôi phục chuỗi tuyến tính.
```

### 10.2. Vì sao hai con trỏ sẽ gặp nhau?

Nếu cả hai đã vào cùng một chu trình có độ dài \(k\), sau mỗi vòng, `fast` tiến thêm **một vị trí tương đối** so với `slow` theo modulo \(k\). Chênh lệch vị trí sẽ lần lượt trải qua các giá trị modulo \(k\), nên sau hữu hạn vòng chúng trùng nhau.

Nếu không có chu trình, `fast` không thể đi mãi qua hữu hạn nút mà không gặp `None`.

**Chi phí:** \(O(n)\) thời gian theo số nút có thể đi tới trước/ trong chu trình và \(O(1)\) bộ nhớ phụ trợ. Phương pháp không cần lưu tập `visited`, nên tiết kiệm bộ nhớ so với dùng bảng băm danh tính nút.

**Chú ý:** danh sách liên kết **vòng có chủ đích** sẽ được báo có chu trình — đó không phải lỗi. Kết quả đúng/sai phụ thuộc **đặc tả cấu trúc cần kiểm tra**.

## 11. LRU cache: vì sao cần danh sách đôi kết hợp bảng băm?

**LRU** (*Least Recently Used*) là chính sách loại bỏ mục **ít được sử dụng gần đây nhất** khi bộ nhớ đệm đạt dung lượng giới hạn.

Một cache phải làm được:

1. `get(key)`: tìm giá trị theo khóa; nếu tìm thấy, đánh dấu mục vừa được dùng.
2. `put(key,value)`: thêm hoặc cập nhật mục; đánh dấu là mới được dùng.
3. Khi đầy, loại bỏ mục **lâu nhất chưa được dùng**.

Nếu chỉ dùng danh sách liên kết, **tìm theo khóa** mất \(O(n)\). Nếu chỉ dùng bảng băm, **xác định mục ít được dùng gần đây nhất** không tự có \(O(1)\) nếu không quản lý thêm thứ tự. Kết hợp hai cấu trúc giải quyết hai phần khác nhau của bài toán.

### 11.1. Mô hình hai cấu trúc bổ trợ

```text
Bảng băm:
  "A" -> node(A)
  "B" -> node(B)
  "C" -> node(C)

Danh sách đôi từ ít dùng đến mới dùng:
  HEAD <-> [B] <-> [A] <-> [C] <-> TAIL
            ^                    ^
         ít dùng nhất         mới dùng nhất
```

- Bảng băm ánh xạ `key → node` cho tra cứu nút \(O(1)\) kỳ vọng.
- Danh sách đôi cho phép **gỡ một nút đã biết** và **gắn vào cuối** trong \(O(1)\).
- Nút ngay sau sentinel đầu là mục **ít được dùng gần đây nhất**.

Khi truy cập A, chương trình gỡ A khỏi vị trí cũ và gắn nó gần sentinel cuối. Khi thêm D lúc đầy, gỡ B khỏi đầu và xóa khóa B khỏi bảng băm.

### 11.2. Một cài đặt minh họa

Ví dụ dùng khóa chuỗi và giá trị chuỗi; `None` chỉ biểu diễn **không có khóa**, nên ta không dùng `None` làm giá trị dữ liệu hợp lệ.

```python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False)
class Entry:
    key: str | None
    value: str | None
    prev: Entry | None = None
    next: Entry | None = None


class LRUCache:
    def __init__(self, capacity: int) -> None:
        if capacity < 0:
            raise ValueError("capacity phải không âm")

        self.capacity = capacity
        self.nodes: dict[str, Entry] = {}
        self.left = Entry(None, None)   # Sentinel ít dùng.
        self.right = Entry(None, None)  # Sentinel mới dùng.
        self.left.next = self.right
        self.right.prev = self.left

    def _unlink(self, node: Entry) -> None:
        a, b = node.prev, node.next
        assert a is not None and b is not None
        a.next = b
        b.prev = a
        node.prev = None
        node.next = None

    def _append_recent(self, node: Entry) -> None:
        last = self.right.prev
        assert last is not None
        node.prev = last
        node.next = self.right
        last.next = node
        self.right.prev = node

    def get(self, key: str) -> str | None:
        node = self.nodes.get(key)
        if node is None:
            return None
        self._unlink(node)
        self._append_recent(node)
        return node.value

    def put(self, key: str, value: str) -> None:
        if self.capacity == 0:
            return

        old = self.nodes.get(key)
        if old is not None:
            old.value = value
            self._unlink(old)
            self._append_recent(old)
            return

        node = Entry(key, value)
        self.nodes[key] = node
        self._append_recent(node)

        if len(self.nodes) > self.capacity:
            victim = self.left.next
            assert victim is not None and victim is not self.right
            assert victim.key is not None
            self._unlink(victim)
            del self.nodes[victim.key]


cache = LRUCache(2)
cache.put("A", "alpha")
cache.put("B", "beta")
assert cache.get("A") == "alpha"  # A là mục mới dùng gần nhất.
cache.put("C", "gamma")           # Loại B.
assert cache.get("B") is None
assert cache.get("A") == "alpha"
assert cache.get("C") == "gamma"

empty_cache = LRUCache(0)
empty_cache.put("A", "alpha")
assert empty_cache.get("A") is None
```

### 11.3. Phân tích thời gian và bộ nhớ

Với các giả định thông thường về bảng băm:

| Thao tác LRU | Tìm nút | Di chuyển/xóa liên kết | Tổng chi phí |
| --- | --- | --- | --- |
| `get` khóa tồn tại | \(O(1)\) kỳ vọng | \(O(1)\) | \(O(1)\) kỳ vọng |
| `get` khóa không tồn tại | \(O(1)\) kỳ vọng | Không cần | \(O(1)\) kỳ vọng |
| `put` khóa đã có | \(O(1)\) kỳ vọng | \(O(1)\) | \(O(1)\) kỳ vọng |
| `put` khóa mới khi đầy | \(O(1)\) kỳ vọng | \(O(1)\) | \(O(1)\) kỳ vọng |

Với tối đa \(c\) mục, bảng băm và danh sách đôi cùng cần \(O(c)\) bộ nhớ cho metadata và tham chiếu, chưa tính kích thước thực của giá trị.

Đây là ví dụ cho thấy lợi ích của danh sách liên kết thường xuất hiện khi cấu trúc **được kết hợp** với một cách tìm nút nhanh. Nếu không có bảng băm, tìm khóa của LRU vẫn tốn \(O(n)\).

### 11.4. Giới hạn của ví dụ cache

Mã trên minh họa logic LRU **tuần tự** và dùng giá trị kiểu chuỗi. Trong hệ thống thật có thể cần:

- Bảo vệ thao tác đồng thời bằng cơ chế đồng bộ.
- Chính sách hết hạn theo thời gian (*TTL*).
- Giới hạn theo **dung lượng byte**, không chỉ số mục.
- Xử lý lỗi khi tải dữ liệu và cập nhật cache.
- Tránh lưu dữ liệu nhạy cảm lâu hơn chính sách cho phép.
- Phân biệt cache miss với một giá trị hợp lệ bằng `None` nếu cho phép lưu `None`.

Trong Python, `collections.OrderedDict` hoặc thư viện cache phù hợp thường thực tế hơn tự cài đặt danh sách đôi. Mục tiêu ở đây là giải thích **vì sao sự kết hợp các cấu trúc giúp đạt thao tác hiệu quả**, không phải đề xuất tự xây cache sản xuất từ ví dụ ngắn.

## 12. Ngăn xếp, hàng đợi và danh sách liên kết

Danh sách liên kết có thể làm **cơ sở hiện thực** cho nhiều kiểu dữ liệu trừu tượng (*abstract data type — ADT*).

### 12.1. Ngăn xếp (*stack*) — LIFO

ADT ngăn xếp thường có:

- `push(x)`: đưa phần tử lên đỉnh.
- `pop()`: lấy phần tử ở đỉnh.

Nếu dùng nút đầu làm đỉnh của danh sách đơn, cả `push_front` và `pop_front` đều \(O(1)\).

```text
top/head -> [C] -> [B] -> [A] -> None
push(D)
top/head -> [D] -> [C] -> [B] -> [A] -> None
```

Tuy nhiên, **mảng động** cũng là một cách cài đặt stack hiệu quả: thêm/xóa ở cuối thường \(O(1)\) bình quân phân bổ và có tính cục bộ bộ nhớ tốt. Không có lý do bắt buộc phải dùng danh sách liên kết cho mọi stack.

### 12.2. Hàng đợi (*queue*) — FIFO

ADT hàng đợi thường có:

- `enqueue(x)`: thêm vào cuối.
- `dequeue()`: lấy phần tử ở đầu.

Với danh sách đơn giữ **cả `head` và `tail`**, hai thao tác đều \(O(1)\) trong mô hình thông thường.

```text
head -> [A] -> [B] -> [C] -> None
                            ^
                           tail

enqueue(D):
head -> [A] -> [B] -> [C] -> [D] -> None

dequeue():
head -> [B] -> [C] -> [D] -> None
```

Nếu **không giữ tail**, `enqueue` có thể phải duyệt \(O(n)\) để tìm cuối. Nếu dùng Python `list.pop(0)`, chương trình thường phải dời các phần tử còn lại, nên không đạt cùng độ phức tạp của một hàng đợi cài đặt tốt.

Trong mã Python thực tế, `collections.deque` thường là lựa chọn thích hợp cho FIFO vì hỗ trợ thêm/xóa hai đầu hiệu quả mà không cần tự quản lý các tham chiếu của nút.

### 12.3. ADT khác với cách cài đặt

**Stack** và **queue** nói về **các phép toán và quy tắc thứ tự** được cung cấp, không bắt buộc một kiểu cấu trúc bộ nhớ cụ thể. Một queue có thể được cài đặt bằng danh sách liên kết, bộ đệm vòng trên mảng hoặc một cấu trúc tối ưu khác.

Đây là bài học thiết kế quan trọng: trước hết xác định **giao diện thao tác**, sau đó chọn biểu diễn có chi phí phù hợp.

## 13. Đánh đổi bộ nhớ và hiệu năng thực tế

Lập luận Big O nói nhiều về tốc độ tăng khi \(n\) lớn, nhưng không đủ để quyết định mọi trường hợp.

### 13.1. Overhead của mỗi nút

Trong mô hình lý tưởng, mỗi nút đơn giữ một giá trị và một liên kết; nút đôi có thêm liên kết `prev`. Trong môi trường thực, mỗi đối tượng nút có thể còn mang:

- Metadata của đối tượng do runtime quản lý.
- Yêu cầu căn chỉnh địa chỉ (*alignment*).
- Chi phí cấp phát và thu hồi.
- Bộ nhớ cho tham chiếu và cấu trúc băm nếu phối hợp.

Vì vậy với nhiều phần tử nhỏ, danh sách liên kết có thể dùng **nhiều bộ nhớ hơn** một mảng liên tiếp. Cũng không nên nói mỗi nút luôn tốn đúng “8 byte con trỏ” trong mọi môi trường: kích thước tham chiếu phụ thuộc kiến trúc và cách biểu diễn.

### 13.2. Tính cục bộ bộ nhớ (*cache locality*)

Khi duyệt một mảng, các ô liên tiếp thường nằm gần nhau trong bộ nhớ. CPU có thể tận dụng cơ chế nạp dữ liệu theo khối và dự đoán việc truy cập.

Với danh sách liên kết, nút kế tiếp có thể nằm ở vị trí bộ nhớ xa và **địa chỉ của nó chỉ được biết sau khi đọc nút hiện tại**. Hiện tượng này gọi là **pointer chasing** và có thể dẫn đến nhiều lần chờ truy cập bộ nhớ.

Do đó, dù cả hai cách duyệt mảng và duyệt danh sách liên kết đều có bậc \(O(n)\), **thời gian thực tế có thể khác đáng kể**.

```text
Mảng:
  ô 0 | ô 1 | ô 2 | ô 3 | ô 4   (các vị trí gần nhau)

Liên kết:
  nút A (vùng 1) --> nút B (vùng 9) --> nút C (vùng 3)
```

Mô hình trên chỉ minh họa; các bộ cấp phát có thể cấp các nút gần nhau, và những cấu trúc có tính liên kết không phải lúc nào cũng rải rác hoàn toàn.

### 13.3. Cấp phát và giải phóng

Thêm một nút có thể cần một lần cấp phát đối tượng mới. Trong ngôn ngữ quản lý bộ nhớ thủ công, phải bảo đảm:

- Không rò rỉ nút đã gỡ khỏi danh sách.
- Không dùng con trỏ tới vùng nhớ đã giải phóng.
- Không giải phóng cùng một nút hai lần.
- Không làm hỏng liên kết khi thao tác bị lỗi giữa chừng.

Trong ngôn ngữ thu gom rác như Python, nhiều lỗi an toàn bộ nhớ được runtime xử lý, nhưng **chu trình tham chiếu, giữ tham chiếu quá lâu và overhead bộ nhớ** vẫn có thể ảnh hưởng hệ thống.

### 13.4. Mảng cũng có những cách cập nhật hiệu quả

Nếu cần chèn nhiều phần tử vào cuối, mảng động rất phù hợp. Nếu cần xóa một phần tử trong danh sách **mà không cần giữ thứ tự**, có thể dùng kỹ thuật **đổi phần tử cần xóa với phần tử cuối rồi pop** để tránh dịch \(O(n)\) phần tử, miễn là đã biết vị trí cần xóa và có quyền thay đổi thứ tự.

Nhưng cách ấy **không hợp lệ** khi thứ tự của các phần tử là một phần của đặc tả. Một lần nữa, **độ phức tạp phải gắn với hành vi nghiệp vụ bắt buộc bảo toàn**.

## 14. Liên hệ với hệ điều hành, mạng và cơ sở dữ liệu

### 14.1. Hệ điều hành: danh sách các tác vụ và liên kết cục bộ

Trong hệ điều hành, có nhiều tập đối tượng cần thêm/xóa và duyệt: tác vụ, bộ đệm, tài nguyên đang chờ xử lý hoặc các phần tử trong chính sách bộ nhớ.

Các cấu trúc dựa trên liên kết có thể phù hợp khi:

- Nút đã có danh tính riêng và được tham chiếu trực tiếp.
- Cần gỡ hoặc chuyển một nút giữa các danh sách thường xuyên.
- Chi phí cập nhật cục bộ quan trọng hơn truy cập theo chỉ số.

Một số thiết kế dùng **danh sách xâm nhập** (*intrusive linked list*): các trường liên kết nằm ngay trong đối tượng đang được quản lý thay vì cấp phát một vỏ nút riêng cho mỗi phần tử. Điều này có thể giảm một phần chi phí cấp phát và cải thiện bố trí dữ liệu, nhưng đòi hỏi quản lý vòng đời, tính thuộc về danh sách và con trỏ cẩn thận.

Không nên khẳng định mọi hệ điều hành đều dùng một danh sách liên kết duy nhất cho bộ lập lịch: cấu trúc thực tế thay đổi theo chính sách lập lịch và phiên bản hệ thống, có thể dùng cây cân bằng, heap, queue hoặc tổ hợp nhiều cấu trúc.

### 14.2. Mạng: chuỗi bộ đệm và dữ liệu gói

Trong xử lý mạng, dữ liệu một thông điệp có thể nằm ở **nhiều vùng đệm**. Một chuỗi tham chiếu tới các vùng đó giúp thao tác trên từng khối mà không luôn phải sao chép tất cả byte vào một mảng lớn.

Nhưng có sự khác biệt giữa:

- **Chia nhỏ thành nhiều buffer có liên kết**.
- **Danh sách liên kết từng byte**.

Việc tạo một nút riêng cho **mỗi byte** thường có overhead rất lớn. Nhiều hệ thống chọn cấu trúc **khối dữ liệu** để giảm số nút và tận dụng tính cục bộ bộ nhớ.

Khi truyền qua mạng, cách biểu diễn trong bộ nhớ cũng không tự quyết định thứ tự byte trên đường truyền. Giao thức phải quy định **định dạng tuần tự hóa** và giới hạn kích thước riêng.

### 14.3. Cơ sở dữ liệu: lá B+ tree có thể liên kết với nhau

Nhiều hệ quản trị dùng cấu trúc chỉ mục dạng **B-tree/B+ tree**. Một số hiện thực B+ tree cho phép các nút lá liên kết với lá tiếp theo để hỗ trợ quét theo khoảng sau khi đã tìm được điểm bắt đầu.

Ở đây:

- Tầng chỉ mục giúp **tìm khóa hoặc vị trí bắt đầu**.
- Liên kết giữa các lá giúp **đi tiếp theo thứ tự**.

Đây là một ví dụ kết hợp ý tưởng **truy cập có cấu trúc** và **duyệt theo liên kết**, không đồng nghĩa toàn bộ cơ sở dữ liệu lưu các hàng như một danh sách liên kết đơn.

Truy vấn theo khoảng có thể hiệu quả vì các trang lá thường chứa **nhiều bản ghi**, không phải mỗi nút chỉ chứa một giá trị như ví dụ giáo khoa.

### 14.4. Cache và bộ nhớ đệm

LRU cache ở mục 11 cho thấy bảng băm chịu trách nhiệm **tra cứu nhanh**, còn danh sách đôi chịu trách nhiệm **duy trì thứ tự sử dụng**.

Để cache đúng, ngoài các phép sửa liên kết còn cần chính sách nhất quán dữ liệu gốc, giới hạn dung lượng và cách xử lý khi nhiều luồng yêu cầu cùng khóa. Cấu trúc nhanh không tự bảo đảm kết quả được cache còn đúng với nguồn có thẩm quyền.

## 15. Tính đúng đắn khi có nhiều luồng và thay đổi đồng thời

Ví dụ liên kết đơn ở mục 6 giả định thao tác diễn ra tuần tự. Khi **hai luồng** cùng cập nhật danh sách, thứ tự thay đổi tham chiếu có thể khiến một nút bị mất hoặc dữ liệu rơi vào trạng thái trung gian.

Giả sử hai luồng cùng `push_front(X)` và `push_front(Y)`, đều đọc `head=A` trước khi cập nhật:

```text
Luồng X: X.next = A
Luồng Y: Y.next = A
Luồng X: head = X
Luồng Y: head = Y
```

Sau đó `head=Y`, nhưng X không còn đi tới được từ `head`. Một lần thêm đã bị **mất cập nhật**.

Để an toàn, có thể cần:

- **Khóa** bảo vệ toàn bộ cập nhật cấu trúc.
- Cấu trúc dữ liệu đồng thời được thiết kế chuyên biệt.
- Kiểm soát thứ tự bộ nhớ và thao tác nguyên tử nếu dùng kỹ thuật không khóa.
- Quy tắc vòng đời, tránh nút bị giải phóng khi một luồng khác vẫn đang dùng.

Trong các thuật toán lock-free, những vấn đề như **ABA** và **thu hồi bộ nhớ an toàn** làm triển khai khó hơn rất nhiều so với mã lặp đơn thuần. Không nên chuyển ví dụ `push_front` giáo khoa thành cấu trúc đa luồng rồi cho rằng nó tự an toàn.

### 15.1. Tham chiếu hoặc iterator sau khi xóa

Nếu mã bên ngoài đang giữ tham chiếu tới một nút, xóa nút đó khỏi danh sách **không nhất thiết khiến tham chiếu biến mất ngay**. Trong Python, đối tượng có thể vẫn tồn tại vì còn được giữ tham chiếu; nhưng nút ấy **không còn là thành viên của danh sách**.

Một API như `insert_after(node, value)` phải nêu rõ hành vi khi nhận **nút đã bị gỡ**. Nếu không kiểm tra, nó có thể sửa liên kết trên một chuỗi tách rời trong khi tăng `size` của danh sách chính.

Các thư viện container trong những ngôn ngữ khác nhau có quy tắc riêng về **hiệu lực iterator**, không thể suy từ ví dụ Python sang mọi ngôn ngữ.

## 16. Một tình huống thiết kế: danh sách việc làm cần cập nhật liên tục

Giả sử một ứng dụng quản lý danh sách công việc:

- Hiển thị 100.000 công việc theo thứ tự.
- Cho phép chọn công việc thứ \(i\) trên màn hình.
- Hỗ trợ thêm công việc vào đầu hoặc cuối.
- Cho phép kéo thả một công việc đang chọn sang vị trí khác.

Một người có thể đề xuất danh sách liên kết vì “kéo thả là thay đổi liên kết \(O(1)\)”. Hãy xem rõ các câu hỏi:

### 16.1. Nếu giao diện dựa trên chỉ số

Người dùng chọn “hàng số 54.321”. Nếu cấu trúc chỉ có `head`, chương trình phải đi từ đầu tới hàng đó. Việc tìm vị trí cần kéo/đặt có thể là \(O(n)\).

Nếu giao diện cần **cuộn và truy cập ngẫu nhiên liên tục**, mảng động hoặc cấu trúc hỗ trợ chỉ số có thể thuận tiện hơn.

### 16.2. Nếu giao diện giữ handle nút

Giả sử mỗi công việc có ID duy nhất và ứng dụng giữ bảng băm `task_id → node` của một danh sách đôi. Khi người dùng kéo một công việc **đã xác định** sau một công việc khác **đã xác định**, việc gỡ và gắn nút có thể tốn \(O(1)\) kỳ vọng cho toàn bộ thao tác tra handle và sửa liên kết.

Nhưng cần:

- Duy trì bảng băm khi thêm/xóa.
- Không cho phép dùng handle đã hết hiệu lực.
- Quy định thứ tự khi hai yêu cầu kéo thả diễn ra đồng thời.
- Có cách hỗ trợ phân trang, tìm vị trí và hiển thị đủ nhanh.

Danh sách đôi **không tự cung cấp** truy cập “hàng thứ \(i\)” nhanh nếu không có cấu trúc phụ để quản lý thứ tự.

### 16.3. Kết luận cho tình huống

Nếu tải chủ yếu là đọc theo chỉ số, danh sách liên kết thuần túy thường **không phải** lựa chọn đầu tiên. Nếu tải chủ yếu là di chuyển những nút đã có handle và cập nhật thứ tự với tần suất cao, danh sách đôi phối hợp bảng tra cứu có thể hấp dẫn.

Quyết định cuối cùng phải dựa trên **mẫu truy cập và cập nhật thực tế**, giới hạn bộ nhớ và phép đo hiệu năng, không chỉ một dòng \(O(1)\) trên bảng lý thuyết.

## 17. Sai lầm thường gặp

| Nhận định hoặc lỗi | Vì sao sai | Hướng khắc phục |
| --- | --- | --- |
| “Chèn giữa danh sách liên kết luôn \(O(1)\).” | Tìm nút ở giữa theo chỉ số/giá trị có thể \(O(n)\). | Tách chi phí **tìm** và **sửa liên kết**. |
| “Danh sách đôi đọc phần tử thứ \(i\) trong \(O(1)\).” | Có `prev` chưa tạo truy cập ngẫu nhiên. | Duyệt từ đầu/cuối hoặc chọn cấu trúc có chỉ mục. |
| “Có tail nên xóa cuối danh sách đơn \(O(1)\).” | Cần tìm nút **đứng trước tail**. | Dùng danh sách đôi hoặc giữ thêm thông tin thích hợp. |
| “Chỉ cần đổi `prev.next` là xóa xong.” | Có thể quên `tail`, `size` hoặc liên kết ngược. | Viết bất biến và kiểm tra ca biên. |
| “Python `list` là danh sách liên kết.” | Python list phổ biến là mảng động. | Chọn `list`, `deque` hay cấu trúc tự cài theo nhu cầu. |
| “Mọi thao tác `append` vào mảng đều \(O(1)\) trường hợp xấu nhất.” | Một lần tăng dung lượng có thể phải sao chép. | Phân biệt trung bình phân bổ với trường hợp xấu nhất. |
| “Hai cấu trúc cùng \(O(n)\) khi duyệt nên chạy ngang nhau.” | Khác tính cục bộ bộ nhớ và overhead cấp phát. | Đo với kích thước/tải thực tế. |
| “Có tham chiếu nút là xóa an toàn trong mọi trường hợp.” | Nút có thể thuộc danh sách khác hoặc đã bị gỡ. | Kiểm tra quyền sở hữu và hiệu lực handle. |
| “Chỉ cần dùng `next is None` để dừng.” | Danh sách vòng hoặc chu trình lỗi không có điểm `None`. | Đặc tả loại danh sách và điều kiện dừng. |
| “Tự cài danh sách trong ứng dụng luôn nhanh hơn thư viện.” | Thư viện có thể tối ưu bộ nhớ, cấp phát và nhiều trường hợp biên. | Ưu tiên cấu trúc có sẵn và đo khi cần. |
| “Cập nhật vài con trỏ là tự an toàn đa luồng.” | Thao tác có thể xen kẽ và mất nút. | Dùng khóa/cấu trúc đồng thời chuyên dụng. |
| “Xóa khỏi danh sách đồng nghĩa mọi tham chiếu tới nút biến mất.” | Có thể còn handle ngoài danh sách. | Quản lý vòng đời, hiệu lực iterator và đối tượng. |

## 18. Bài tập thực hành và gợi ý đáp án

### Bài 1 — Đếm số bước truy cập

Một danh sách đơn có 1.000 nút, chỉ giữ `head`. Hỏi để truy cập nút chỉ số 999 (đánh số từ 0), phải đi qua bao nhiêu liên kết `next`?

**Đáp án:** 999 liên kết. Chi phí \(O(n)\) trong trường hợp xấu nhất. Nếu cần đọc tất cả phần tử, nên duyệt liên tục từ `head` một lần thay vì gọi truy cập theo chỉ số cho từng phần tử.

### Bài 2 — Chèn vào đầu và cuối

Danh sách ban đầu rỗng. Thực hiện:

```text
append(10)
push_front(5)
append(20)
pop_front()
```

Hãy viết trạng thái `head`, `tail`, `size` sau mỗi thao tác.

**Gợi ý đáp án:**

| Thao tác | Dãy giá trị | head | tail | size |
| --- | --- | --- | --- | ---: |
| Khởi tạo | `[]` | `None` | `None` | 0 |
| `append(10)` | `[10]` | 10 | 10 | 1 |
| `push_front(5)` | `[5,10]` | 5 | 10 | 2 |
| `append(20)` | `[5,10,20]` | 5 | 20 | 3 |
| `pop_front()` | `[10,20]` | 10 | 20 | 2 |

Giá trị head/tail trong bảng là **giá trị của nút** để dễ quan sát, không phải thay thế cho tham chiếu nút.

### Bài 3 — Tìm lỗi trong thao tác chèn

Xét:

```python
def chen_sai(prev, node):
    prev.next = node
    node.next = prev.next
```

Mục tiêu là chèn `node` sau `prev` nhưng vẫn giữ mọi nút cũ. Sai ở đâu?

**Đáp án:** sau `prev.next = node`, biểu thức `prev.next` đã là `node`. Lệnh kế tiếp đặt `node.next = node`, tạo chu trình tự trỏ và làm mất đường liên kết tới phần còn lại. Cách đúng:

```python
node.next = prev.next
prev.next = node
```

Giả định `node` là nút mới chưa thuộc danh sách. Nếu nút đang tồn tại trong một danh sách khác hoặc cùng danh sách, cần thao tác gỡ và kiểm tra thêm.

### Bài 4 — Xóa cuối danh sách đơn

Danh sách: `A → B → C → None`, có `head=A` và `tail=C`.

Hỏi vì sao không thể chỉ dùng `tail=C` để xóa C bằng một lần sửa `tail` mà vẫn giữ danh sách đúng?

**Đáp án:** phải biết nút đứng trước C là B để đặt `B.next=None` và `tail=B`. Danh sách đơn không chứa liên kết `prev` trong C. Nếu không có tham chiếu tới B, cần đi từ đầu để tìm, tốn \(O(n)\).

### Bài 5 — Chọn cấu trúc cho queue

Hệ thống nhận và xử lý công việc theo FIFO, chỉ cần `enqueue` ở cuối và `dequeue` ở đầu. So sánh:

1. Mảng động với `pop(0)`.
2. Danh sách đơn có head + tail.
3. `collections.deque` trong Python.

**Gợi ý:** (1) có thể dời \(O(n)\) phần tử mỗi lần lấy đầu. (2) có hai thao tác \(O(1)\) nếu cập nhật head/tail đúng. (3) thường là lựa chọn thực tế cho Python, tối ưu thêm/xóa ở hai đầu. Việc tự cài danh sách chỉ nên làm khi cần học, kiểm soát cấu trúc đặc biệt hoặc có yêu cầu hiệu năng được kiểm chứng.

### Bài 6 — Đảo danh sách

Cho `1 → 2 → 3 → 4 → None`. Hãy mô tả giá trị `prev`, `cur` sau hai vòng đầu của thuật toán đảo liên kết.

**Đáp án:**

- Trước vòng 1: `prev=None`, `cur=1`.
- Sau vòng 1: `prev` bắt đầu chuỗi `1→None`, `cur=2`.
- Sau vòng 2: `prev` bắt đầu chuỗi `2→1→None`, `cur=3`.

Nút kế tiếp cần được lưu trước khi sửa `cur.next`.

### Bài 7 — Danh sách đôi và xóa nút đã biết

Với `A ↔ B ↔ C`, đang giữ tham chiếu tới B. Hãy liệt kê các liên kết cần sửa để bỏ B.

**Đáp án:** đặt `A.next=C` và `C.prev=A`; nếu dùng sentinel hoặc giao diện quản lý nút, cũng cập nhật trạng thái của B và `size`. Thao tác \(O(1)\) vì đã có B và các liên kết của nó.

### Bài 8 — LRU cache dung lượng 2

Cache bắt đầu rỗng và thực hiện:

```text
put(A,1)
put(B,2)
get(A)
put(C,3)
```

Hỏi mục nào bị loại và vì sao?

**Đáp án:** B bị loại. Sau khi `get(A)`, A là mục mới được dùng gần nhất; B lâu nhất. Khi thêm C và vượt dung lượng, chính sách LRU loại B. Cần bảng băm để tìm mục và danh sách đôi để quản lý thứ tự sử dụng nhanh.

### Bài 9 — Chi phí tìm vị trí cộng chi phí chèn

Cần chèn một phần tử sau vị trí thứ 500 trong danh sách đơn 10.000 nút. Chương trình chỉ có `head` và chỉ số vị trí, không giữ handle nút. Thời gian là \(O(1)\) hay \(O(n)\)?

**Đáp án:** tìm nút theo chỉ số cần đi qua nhiều liên kết, nên trường hợp tổng quát \(O(n)\) theo kích thước/vị trí được yêu cầu. **Riêng ở vị trí cố định 500** và nếu xem 500 là hằng số không phụ thuộc \(n\), số bước là hằng cho mọi danh sách đủ dài; nhưng khi phân tích thao tác chèn ở chỉ số **đầu vào có thể tăng theo \(n\)**, độ phức tạp trường hợp xấu nhất là \(O(n)\). Sửa hai liên kết sau khi đã có nút vẫn là \(O(1)\).

### Bài 10 — Nhận diện vòng liên kết

Một nút ở cuối danh sách vô tình trỏ về nút giữa. Hãy giải thích:

1. Vì sao duyệt tới `None` có thể không kết thúc?
2. Thuật toán rùa–thỏ giải quyết việc phát hiện ra sao?
3. Phải làm gì nếu danh sách vòng là **thiết kế cố ý**?

**Gợi ý:** (1) Chuỗi không bao giờ gặp `None`. (2) Hai con trỏ đi một và hai bước sẽ gặp nhau trong chu trình. (3) Cần dùng quy tắc duyệt theo một vòng hoặc số nút, thay vì coi mọi chu trình là lỗi.

### Bài 11 — Lựa chọn cho bảng dữ liệu hiển thị

Ứng dụng cần hiển thị 100.000 dòng, cuộn tới chỉ số bất kỳ, hiếm khi chèn ở giữa nhưng thường thêm cuối. Có nên chọn danh sách liên kết chỉ vì thêm/xóa nút \(O(1)\) không?

**Gợi ý:** không nhất thiết. Truy cập theo chỉ số và thêm cuối là các thao tác mà mảng động thường làm tốt: truy cập \(O(1)\), thêm cuối \(O(1)\) bình quân phân bổ, tính cục bộ bộ nhớ tốt. Chọn theo mẫu tải thực tế thay vì một thao tác thuận tiện của danh sách liên kết.

### Bài 12 — Bất biến khi xóa phần tử duy nhất

Danh sách có đúng một nút X: `head=tail=X`, `size=1`. Khi xóa đầu, những giá trị nào phải đổi?

**Đáp án:** `head=None`, `tail=None`, `size=0`. Nếu chỉ đổi `head` mà giữ `tail=X`, cấu trúc không còn thỏa bất biến về danh sách rỗng.

## 19. Quy trình chọn danh sách liên kết hay mảng động

Khi chọn cấu trúc cho một bài toán, hãy trả lời:

1. **Thao tác chính là gì?** Truy cập theo chỉ số, duyệt, thêm/xóa hai đầu, tìm theo khóa, hay chèn sau nút đã biết?
2. **Có tham chiếu tới đúng nút cần thao tác không?** Nếu không, chi phí tìm nút có thể là yếu tố lớn nhất.
3. **Có cần giữ thứ tự tuyệt đối không?** Nếu không, một số cách xóa trên mảng có thể rất nhanh.
4. **Có thể giữ thêm `tail` hoặc bảng băm không?** Cấu trúc phụ có thể cải thiện thao tác nhưng tăng chi phí duy trì.
5. **Kích thước và kiểu dữ liệu ra sao?** Với dữ liệu nhỏ, overhead đối tượng và tính cục bộ bộ nhớ có thể quan trọng hơn bậc Big O.
6. **Có thao tác đồng thời không?** Ví dụ nút cơ bản chưa tự an toàn khi nhiều luồng cập nhật.
7. **Ngôn ngữ có cấu trúc chuẩn phù hợp không?** Ưu tiên thư viện đáng tin cậy khi không có lý do đặc biệt.
8. **Đã kiểm chứng các bất biến và ca biên chưa?** Đặc biệt là danh sách rỗng, một nút, đầu/cuối, chu trình và nút không thuộc danh sách.
9. **Đã đo trong điều kiện thực tế chưa?** So sánh thời gian, cấp phát, bộ nhớ và độ trễ thao tác chính.

### 19.1. Bảng lựa chọn nhanh

| Nhu cầu nổi bật | Cấu trúc thường nên cân nhắc |
| --- | --- |
| Truy cập ngẫu nhiên `a[i]` liên tục | Mảng hoặc mảng động. |
| Duyệt tuần tự rất nhiều phần tử | Mảng thường có lợi thế tính cục bộ bộ nhớ. |
| Thêm/xóa ở đầu và cuối theo FIFO | Deque hoặc danh sách đơn có head/tail. |
| Chèn/xóa quanh một nút đã biết, giữ thứ tự | Danh sách đôi hoặc đơn tùy có cần nút trước hay không. |
| Truy cập theo khóa và giữ thứ tự sử dụng | Bảng băm + danh sách đôi, ví dụ LRU. |
| Nhiều truy vấn theo thứ tự khóa, theo khoảng | Cấu trúc có thứ tự, chẳng hạn cây cân bằng hoặc chỉ mục phù hợp. |
| Lưu dữ liệu chủ yếu để phân tích theo cột | Cấu trúc/định dạng tối ưu cho quét và tính theo khối, không nhất thiết danh sách liên kết. |

**Lưu ý:** bảng là định hướng thiết kế, không thay thế việc phân tích giao diện, điều kiện đúng và tài nguyên cụ thể của ứng dụng.

## 20. Tổng kết

Danh sách liên kết biểu diễn một dãy có thứ tự bằng **những nút chứa giá trị và tham chiếu**, thay vì dựa trên vị trí các ô trong mảng:

- **Danh sách đơn** giữ liên kết `next`, thuận tiện cho chèn/xóa ở đầu và chèn/xóa **sau nút đã biết**; tìm theo chỉ số hoặc tìm nút trước thường phải duyệt.
- **Danh sách đôi** giữ thêm `prev`, cho phép di chuyển hoặc xóa **một nút đã biết** trong \(O(1)\), đổi lại tăng bộ nhớ và trách nhiệm cập nhật cả hai chiều.
- **Danh sách vòng** hữu ích cho một số vòng xử lý nhưng cần điều kiện dừng riêng; một chu trình không mong muốn trong danh sách tuyến tính có thể được phát hiện bằng hai con trỏ Floyd.
- **Mảng động** thường tốt cho truy cập theo chỉ số \(O(1)\), duyệt liên tiếp và thêm cuối \(O(1)\) bình quân phân bổ. Danh sách liên kết không mặc nhiên nhanh hơn vì chi phí cấp phát, metadata và truy cập bộ nhớ rải rác.
- **Hiệu năng phụ thuộc thao tác và tiền điều kiện:** sửa liên kết \(O(1)\) **không có nghĩa** chèn ở một chỉ số tùy ý \(O(1)\) nếu việc tìm vị trí mất \(O(n)\).
- **Phối hợp cấu trúc** thường quan trọng hơn chọn một cấu trúc đơn lẻ: bảng băm + danh sách đôi là ví dụ giúp LRU cache vừa tra cứu nhanh, vừa quản lý thứ tự sử dụng.

Khi gặp bài toán cần thay đổi thứ tự phần tử, hãy đặt ba câu hỏi: **“Tôi có cần đọc ngay phần tử thứ \(i\) không?”, “Tôi đã biết chính xác nút cần thao tác hay còn phải tìm?”, và “Chi phí duy trì liên kết, bộ nhớ và tính nhất quán có đáng so với mảng động không?”**. Trả lời đúng ba câu này giúp chọn cấu trúc dữ liệu theo bản chất bài toán, thay vì dựa vào khẩu quyết “danh sách liên kết cập nhật nhanh”.
