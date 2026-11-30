# Heap nhị thức và phép hợp nhất các cây theo bậc

Trong chương **Heap và hàng đợi ưu tiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, heap nhị thức (Binomial Heap) là cấu trúc dữ liệu được thiết kế để hỗ trợ hiệu quả thao tác **hợp nhất hai hàng đợi ưu tiên**. Thay vì lưu toàn bộ phần tử trong một cây duy nhất, heap nhị thức lưu một rừng gồm nhiều cây có hình dạng và bậc được xác định chặt chẽ.

Ý tưởng trung tâm rất giống phép cộng nhị phân:

- Một cây nhị thức bậc `k` có đúng `2^k` nút.
- Hai cây nhị thức cùng bậc có thể liên kết thành một cây có bậc cao hơn một đơn vị.
- Một heap nhị thức hợp lệ có nhiều nhất một cây ở mỗi bậc.
- Danh sách các cây gốc được sắp theo bậc tăng dần.

Khi hợp nhất hai heap, ta trộn hai danh sách cây gốc rồi liên kết các cây trùng bậc. Mỗi lần liên kết giống như tạo một bit nhớ trong phép cộng nhị phân. Nhờ số cây gốc chỉ có O(log n), phép hợp nhất hoàn tất trong O(log n).

Bài học trình bày cách xây dựng cây `B_k`, chứng minh số nút và cấu trúc các cây con, giải thích bất biến min-heap và rừng cây, mô tả thuật toán hợp nhất kể cả trường hợp có ba cây cùng bậc, rồi cài đặt một binomial min-heap bằng Python. Ta cũng phân tích các thao tác hàng đợi ưu tiên, quyền sở hữu node sau khi meld và những lỗi thường gặp.

## 1. Vì sao cần heap nhị thức?

Một **hàng đợi ưu tiên (priority queue)** lưu các phần tử kèm độ ưu tiên. Với min-priority queue, phần tử có khóa nhỏ nhất được lấy ra trước. Các thao tác thường gặp:

- `insert`: thêm một phần tử.
- `find_min` hoặc `peek_min`: xem phần tử nhỏ nhất.
- `extract_min`: lấy và xóa phần tử nhỏ nhất.
- `meld` hoặc `union`: hợp nhất hai hàng đợi ưu tiên.
- `decrease_key`: giảm khóa của một phần tử đã có handle.
- `delete`: xóa một phần tử.

Binary heap thường được lưu trong mảng. Nó hỗ trợ insert và extract-min trong O(log n), nhưng hợp nhất hai binary heap tổng quát không thuận tiện: cách đơn giản là nối dữ liệu rồi heapify lại, tốn O(n+m).

Heap nhị thức phù hợp khi ứng dụng thường xuyên cần **meld hai priority queue**. Ví dụ:

- Hợp nhất hai tập sự kiện đang chờ xử lý.
- Gộp các hàng đợi công việc từ hai bộ xử lý.
- Một số biến thể thuật toán đồ thị cần meld các cấu trúc ưu tiên.
- Các thuật toán chia để trị tạo ra nhiều hàng đợi ưu tiên con rồi hợp nhất.

Đổi lại, heap nhị thức dùng nhiều liên kết con trỏ hơn binary heap mảng. Nó cần quản lý danh sách cây gốc, danh sách con, cha và bậc của mỗi nút.

Trong bức tranh cấu trúc dữ liệu rộng hơn, mảng và danh sách liên kết lưu phần tử theo vị trí hoặc liên kết; stack và queue áp dụng quy tắc LIFO/FIFO; bảng băm hỗ trợ tra cứu theo khóa; cây biểu diễn dữ liệu phân cấp; heap ưu tiên lấy phần tử cực trị; đồ thị mô hình hóa quan hệ tổng quát. Heap nhị thức kết hợp tính chất thứ tự của heap với khả năng hợp nhất các rừng cây.

## 2. Cây nhị thức là gì?

Cây nhị thức bậc `k`, ký hiệu `B_k`, được định nghĩa đệ quy:

- `B_0` gồm đúng một nút.
- Với `k > 0`, `B_k` được tạo bằng cách liên kết hai cây `B_{k-1}`: root của một cây trở thành con của root cây còn lại.

Có thể hình dung cấu trúc theo định nghĩa:

~~~text
B0: một root duy nhất

B1: root có một cây con B0

B2: root có hai cây con B1 và B0

B3: root có ba cây con B2, B1 và B0

B4: root có bốn cây con B3, B2, B1 và B0
~~~

Sơ đồ này nhấn mạnh cấu trúc đệ quy của các cây con; nó không có nghĩa mọi nút ở cùng một độ sâu.

### 2.1. Số nút của cây nhị thức

Gọi `N(k)` là số nút của `B_k`.

Theo định nghĩa:

\[
N(0)=1
\]

Với `k > 0`, `B_k` gồm hai cây `B_{k-1}`:

\[
N(k)=2N(k-1)
\]

Suy ra:

\[
N(k)=2^k
\]

Ví dụ:

| Cây | Số nút |
|---|---:|
| `B_0` | 1 |
| `B_1` | 2 |
| `B_2` | 4 |
| `B_3` | 8 |
| `B_4` | 16 |
| `B_5` | 32 |

Đây là thuộc tính quan trọng nhất của heap nhị thức: biết bậc cây là biết chính xác số nút trong cây.

### 2.2. Bậc của root và số cây con

Root của `B_k` có đúng `k` cây con trực tiếp. Các cây con đó lần lượt là:

\[
B_{k-1}, B_{k-2}, \ldots, B_1, B_0
\]

Ví dụ `B_3` có root với ba cây con mang bậc 2, 1 và 0:

~~~text
                 root (B3)
                /    |    \
              B2     B1    B0
~~~

Tổng số nút cũng được tính từ cấu trúc cây con:

\[
N(k)=1+\sum_{i=0}^{k-1}2^i
=1+(2^k-1)=2^k
\]

Root có bậc `k`, nhưng **bậc của một nút** ở đây là số con trực tiếp, không phải chiều cao và cũng không phải số nút trong cây con.

### 2.3. Chiều cao của cây nhị thức

Cây `B_k` có chiều cao `k` nếu chiều cao tính theo số cạnh trên đường dài nhất từ root đến lá.

Vì vậy:

- Số nút là `2^k`.
- Chiều cao là `k`.
- Số con trực tiếp của root là `k`.

Từ `n=2^k` suy ra `k=log_2 n`. Đường đi trong một cây nhị thức có chiều dài O(log n).

### 2.4. Liên kết hai cây cùng bậc

Giả sử có hai cây min-binomial cùng bậc `k`, với root là `x` và `y`.

- So sánh hai khóa root.
- Root có khóa nhỏ hơn tiếp tục làm root.
- Root còn lại được thêm làm một con của root thắng.
- Bậc root thắng tăng từ `k` lên `k+1`.

~~~text
Trước khi link:                Sau khi link:

       x                              x
      / \                           / | \
   B(k-1) ...                    B(k-1) ... y
                                      / \
                                  các cây con
                                  cũ của y
~~~

Toàn bộ cây có root `y` trở thành một cây con mới của `x`; các cây con cũ của `x` và `y` được giữ nguyên.

Vì mỗi cây ban đầu có `2^k` nút, cây mới có:

\[
2^k+2^k=2^{k+1}
\]

Do đó cây mới đúng là một `B_{k+1}`.

Nếu hai root có khóa bằng nhau, có thể chọn một trong hai làm cha, miễn là quy tắc so sánh được áp dụng nhất quán. Mã bên dưới dùng điều kiện `<=`, nên khi bằng nhau root thứ nhất thắng.

## 3. Heap nhị thức: một rừng cây có thứ tự

Heap nhị thức là một **rừng (forest)** gồm các cây nhị thức thỏa hai nhóm bất biến.

### 3.1. Bất biến hình dạng

1. Mỗi cây trong rừng là một cây nhị thức `B_k`.
2. Mỗi bậc chỉ xuất hiện tối đa một lần.
3. Danh sách root được sắp theo bậc tăng dần.

Nếu các root có bậc 0, 2, 4, rừng có dạng:

~~~text
Root list theo degree tăng dần:

  B0          B2                    B4
   o           o                     o
              / \                 các cây con
             B1  B0                B3, B2, B1, B0
~~~

Một heap có thể không có cây ở một số bậc. Ví dụ rừng có `B_0` và `B_3` là hợp lệ; không bắt buộc phải có đủ mọi bậc từ 0 tới bậc lớn nhất.

### 3.2. Bất biến thứ tự min-heap

Trong mỗi cây:

\[
key(parent)\le key(child)
\]

Vì vậy root của mỗi cây là phần tử nhỏ nhất trong cây đó. Nhưng root nhỏ nhất của **toàn heap** phải được tìm bằng cách so sánh các root trong rừng.

Ví dụ:

~~~text
Root list theo bậc tăng:

   B0           B2                B3
    8            3                 5
                / \              /|\
               9  11            ...
~~~

Phần tử nhỏ nhất toàn heap là khóa 3, không nhất thiết là root đầu tiên trong danh sách bậc.

Nếu danh sách root có `r` cây thì `find_min` bằng cách quét root list tốn O(r). Vì mỗi bậc xuất hiện tối đa một lần, `r=O(log n)`.

### 3.3. Liên hệ với biểu diễn nhị phân của số nút

Mỗi cây `B_k` có `2^k` nút. Nếu heap có một cây ở các bậc thuộc tập `S`, tổng số nút là:

\[
n=\sum_{k\in S}2^k
\]

Đây chính là biểu diễn nhị phân của `n`. Bậc `k` có cây tương ứng với bit `k` bằng 1.

Ví dụ:

\[
13=8+4+1=2^3+2^2+2^0
\]

Vì thế một heap có 13 nút có rừng:

~~~text
B0 + B2 + B3
1  + 4  + 8  = 13
~~~

Tương tự:

\[
22=16+4+2=2^4+2^2+2^1
\]

Rừng tương ứng là `B_1`, `B_2` và `B_4`.

Số cây gốc không vượt quá số bit của `n`:

\[
r\le \lfloor\log_2 n\rfloor+1
\]

Đây là lý do hợp nhất heap nhị thức có thể hoàn tất trong O(log n).

## 4. Hợp nhất hai heap nhị thức

Hợp nhất hai heap `H_1` và `H_2` có hai giai đoạn:

1. **Trộn danh sách root:** kết hợp hai danh sách đã sắp theo bậc thành một danh sách cũng sắp theo bậc.
2. **Consolidate:** duyệt danh sách đã trộn và liên kết các cây trùng bậc để khôi phục điều kiện mỗi bậc có tối đa một cây.

Cần phân biệt **trộn danh sách** với **liên kết cây**. Trộn chỉ đổi cách nối các root; link mới làm một root trở thành con của root khác và tăng bậc cây cha.

### 4.1. Giai đoạn 1: trộn root list

Giả sử:

~~~text
H1:  B0 → B2 → B4
H2:  B1 → B2 → B3
~~~

Sau khi trộn theo bậc tăng dần:

~~~text
B0 → B1 → B2 → B2 → B3 → B4
~~~

Chưa có cây nào bị link. Danh sách có thể chứa hai cây cùng bậc; đây là trạng thái trung gian được phép.

Có thể dùng kỹ thuật merge hai danh sách liên kết đã sắp xếp:

- So sánh bậc root hiện tại của hai danh sách.
- Lấy root có bậc nhỏ hơn đưa vào danh sách kết quả.
- Tiến con trỏ ở danh sách vừa lấy.
- Tiếp tục cho tới khi một danh sách hết; nối phần còn lại vào cuối.

Nếu mỗi heap có O(log n) root, bước trộn tốn O(log n).

### 4.2. Giai đoạn 2: liên kết các cây trùng bậc

Sau khi trộn, duyệt root list. Khi gặp hai cây liên tiếp có cùng bậc `k`:

1. So sánh khóa hai root.
2. Chọn root có khóa nhỏ hơn làm cha.
3. Gắn root còn lại làm con của nó.
4. Tăng bậc cây cha lên `k+1`.
5. Tiếp tục duyệt để xử lý bậc mới có thể trùng với cây kế tiếp.

Hàm link cho min-heap:

~~~text
LINK(y, z):   # giả sử degree(y) = degree(z)
    nếu key(y) < key(z):
        parent(z) = y
        sibling(z) = child(y)
        child(y) = z
        degree(y) = degree(y) + 1
    ngược lại:
        parent(y) = z
        sibling(y) = child(z)
        child(z) = y
        degree(z) = degree(z) + 1
~~~

Trong một biểu diễn dùng danh sách con liên kết đơn, root mới được thêm vào đầu danh sách con của root thắng. Thứ tự này khiến các con trực tiếp của root bậc `k` có bậc giảm dần `k-1, k-2, ..., 0`.

### 4.3. Vì sao phải xử lý trường hợp ba cây cùng bậc?

Đây là chi tiết dễ gây lỗi khi consolidate.

Giả sử root list có ba cây liên tiếp cùng bậc:

~~~text
B_k → B_k → B_k
~~~

Nếu link hai cây đầu tiên ngay, chúng tạo ra `B_{k+1}`. Danh sách có thể thành:

~~~text
B_(k+1) → B_k
~~~

Thứ tự bậc tăng dần bị phá vỡ.

Cách đúng là **tạm bỏ qua cây đầu tiên**, link cây thứ hai với cây thứ ba:

~~~text
Trước:
B_k(a) → B_k(b) → B_k(c)

Sau khi link b và c:
B_k(a) → B_(k+1)(winner)
~~~

Danh sách vẫn theo bậc tăng dần. Nếu phía sau còn một cây bậc `k+1`, ta tiếp tục xử lý carry ở vòng sau.

Điều kiện này được thể hiện trong thuật toán chuẩn:

- Nếu bậc `current` khác `next`, đi tiếp.
- Nếu `current`, `next` và `next.sibling` đều có cùng bậc, đi tiếp một vị trí để trì hoãn link.
- Nếu chỉ có đúng hai cây liên tiếp cùng bậc, link chúng.

### 4.4. Pseudocode consolidate

~~~text
CONSOLIDATE(head):
    previous = None
    current = head

    while current.sibling != None:
        next = current.sibling

        if degree(current) != degree(next):
            previous = current
            current = next

        else if next.sibling != None
             and degree(next.sibling) == degree(current):
            # Có ba cây cùng bậc; trì hoãn link cây đầu.
            previous = current
            current = next

        else if key(current) <= key(next):
            # current thắng, next trở thành con của current.
            current.sibling = next.sibling
            LINK(next, current)

        else:
            # next thắng, current trở thành con của next.
            if previous == None:
                head = next
            else:
                previous.sibling = next

            LINK(current, next)
            current = next

    return head
~~~

Khi `next` thắng, `previous` vẫn là root đứng trước `current`; sau khi nối `previous` với `next`, ta tiếp tục xét root `next`. Không được quên cập nhật `head` khi cây đầu tiên trong root list bị link vào root kế tiếp.

## 5. Ví dụ hợp nhất như phép cộng nhị phân

Xét heap thứ nhất có 5 phần tử và heap thứ hai có 3 phần tử.

Biểu diễn nhị phân:

\[
5=4+1=2^2+2^0
\]

\[
3=2+1=2^1+2^0
\]

Do đó:

~~~text
H1: B0 → B2
H2: B0 → B1
~~~

Sau khi trộn root list:

~~~text
B0 → B0 → B1 → B2
~~~

Bắt đầu consolidate:

**Bước 1 — Link hai cây B0**

~~~text
B0 + B0 → B1
~~~

Root list trở thành:

~~~text
B1 → B1 → B2
~~~

**Bước 2 — Link hai cây B1**

~~~text
B1 + B1 → B2
~~~

Root list:

~~~text
B2 → B2
~~~

**Bước 3 — Link hai cây B2**

~~~text
B2 + B2 → B3
~~~

Kết quả:

~~~text
B3
~~~

Tổng số nút:

\[
5+3=8=2^3
\]

Heap kết quả chỉ có một cây `B_3`. Chuỗi link giống các lần nhớ khi tính:

~~~text
  0101   (5)
+ 0011   (3)
------
  1000   (8)
~~~

Mỗi cặp cây cùng bậc tạo ra một cây ở bậc tiếp theo, giống hai bit 1 tạo thành bit nhớ.

### 5.1. Khi có ba cây cùng bậc

Giả sử sau khi trộn ta có:

~~~text
B0 → B1(a) → B1(b) → B1(c) → B3
~~~

Không link `a` với `b` ngay. Thuật toán giữ `a`, link `b` với `c` thành `B_2`, rồi danh sách thành:

~~~text
B0 → B1(a) → B2(winner) → B3
~~~

Nếu root mới ở bậc 2 có cùng bậc với cây tiếp theo trong một tình huống khác, vòng lặp tiếp tục link theo đúng quy tắc. Việc trì hoãn tránh tạo danh sách bậc không tăng.

## 6. Biểu diễn node trong Python

Một node của binomial heap thường có các trường:

| Trường | Ý nghĩa |
|---|---|
| `key` | Khóa ưu tiên. |
| `value` | Dữ liệu đi kèm khóa. |
| `degree` | Số cây con trực tiếp của node. |
| `parent` | Nút cha, hoặc `None` nếu node là root. |
| `child` | Con đầu tiên trong danh sách con. |
| `sibling` | Nút kế tiếp trong danh sách cùng cấp hoặc danh sách root. |

Mỗi cây dùng danh sách con liên kết đơn. Danh sách con của một node bậc `k` được giữ theo bậc giảm dần:

~~~text
parent (degree = 3)
  |
  child list:
  B2 → B1 → B0
~~~

Root list của toàn heap lại được giữ theo bậc tăng dần. Hai danh sách có thứ tự ngược nhau vì mục đích khác nhau:

- Root list tăng dần để merge hai heap.
- Child list giảm dần để khi tách cây con của root ra, ta có thể đảo danh sách thành root list tăng dần.

### 6.1. Cài đặt node và lớp heap

Mã dưới đây cài đặt **min-binomial heap**. `meld(other)` thay đổi cả hai đối tượng: heap nhận giữ toàn bộ node, còn heap nguồn trở thành rỗng. Đây là phép hợp nhất destructive, tức chuyển quyền sở hữu cấu trúc node sang heap nhận.

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class BinomialNode:
    key: int
    value: object
    degree: int = 0
    parent: BinomialNode | None = None
    child: BinomialNode | None = None
    sibling: BinomialNode | None = None


class BinomialMinHeap:
    def __init__(self):
        self.head: BinomialNode | None = None
        self.size = 0

    @staticmethod
    def _merge_root_lists(
        first: BinomialNode | None,
        second: BinomialNode | None,
    ) -> BinomialNode | None:
        """Trộn hai root list đã sắp theo degree tăng dần."""
        dummy = BinomialNode(0, None)
        tail = dummy
        a, b = first, second

        while a is not None and b is not None:
            if a.degree <= b.degree:
                chosen = a
                a = a.sibling
            else:
                chosen = b
                b = b.sibling

            tail.sibling = chosen
            tail = chosen

        tail.sibling = a if a is not None else b
        return dummy.sibling

    @staticmethod
    def _link(
        child_root: BinomialNode,
        parent_root: BinomialNode,
    ) -> None:
        """Đưa child_root làm con của parent_root."""
        child_root.parent = parent_root
        child_root.sibling = parent_root.child
        parent_root.child = child_root
        parent_root.degree += 1

    def _consolidate(self) -> None:
        """Khôi phục điều kiện mỗi bậc có tối đa một root."""
        if self.head is None:
            return

        previous = None
        current = self.head

        while current.sibling is not None:
            next_root = current.sibling

            # Hai root khác bậc: đi tiếp.
            if current.degree != next_root.degree:
                previous = current
                current = next_root
                continue

            # Có ba root liên tiếp cùng bậc: trì hoãn root đầu.
            if (
                next_root.sibling is not None
                and next_root.sibling.degree == current.degree
            ):
                previous = current
                current = next_root
                continue

            if current.key <= next_root.key:
                # current thắng; tách next_root khỏi root list.
                current.sibling = next_root.sibling
                self._link(next_root, current)

            else:
                # next_root thắng; thay current ở root list.
                if previous is None:
                    self.head = next_root
                else:
                    previous.sibling = next_root

                self._link(current, next_root)
                current = next_root

    def meld(self, other: BinomialMinHeap) -> None:
        """Hợp nhất destructive: self nhận node, other trở thành rỗng."""
        if other is self:
            raise ValueError("Không thể meld một heap với chính nó")

        if other.head is None:
            return

        self.head = self._merge_root_lists(self.head, other.head)
        self._consolidate()

        self.size += other.size
        other.head = None
        other.size = 0

    def insert(self, key: int, value: object) -> BinomialNode:
        """Thêm một phần tử và trả về node handle."""
        node = BinomialNode(key, value)

        singleton = BinomialMinHeap()
        singleton.head = node
        singleton.size = 1

        self.meld(singleton)
        return node

    def _minimum_root(self):
        if self.head is None:
            return None, None

        min_node = self.head
        min_previous = None
        previous = self.head
        current = self.head.sibling

        while current is not None:
            if current.key < min_node.key:
                min_node = current
                min_previous = previous

            previous = current
            current = current.sibling

        return min_node, min_previous

    def peek_min(self) -> tuple[int, object]:
        """Trả về (key, value) nhỏ nhất mà không xóa."""
        min_node, _ = self._minimum_root()
        if min_node is None:
            raise IndexError("peek_min trên heap rỗng")
        return min_node.key, min_node.value

    def extract_min(self) -> tuple[int, object]:
        """Lấy và xóa root có khóa nhỏ nhất."""
        min_node, min_previous = self._minimum_root()

        if min_node is None:
            raise IndexError("extract_min trên heap rỗng")

        # Gỡ min_node khỏi root list.
        if min_previous is None:
            self.head = min_node.sibling
        else:
            min_previous.sibling = min_node.sibling

        # Child list có degree giảm dần; đảo thành root list tăng dần.
        child = min_node.child
        reversed_children = None

        while child is not None:
            next_child = child.sibling
            child.parent = None
            child.sibling = reversed_children
            reversed_children = child
            child = next_child

        # Ghép các cây con vào root list rồi consolidate.
        self.head = self._merge_root_lists(
            self.head,
            reversed_children,
        )
        self._consolidate()

        result = (min_node.key, min_node.value)

        # Đánh dấu node đã lấy ra là detached.
        min_node.parent = None
        min_node.child = None
        min_node.sibling = None
        self.size -= 1

        return result

    def __len__(self) -> int:
        return self.size

    def is_empty(self) -> bool:
        return self.head is None
~~~

### 6.2. Vì sao cần đảo danh sách con khi extract-min?

Giả sử root nhỏ nhất có bậc 3. Danh sách con của nó có thứ tự bậc giảm dần:

~~~text
B2 → B1 → B0
~~~

Khi loại bỏ root, mỗi cây con trở thành một cây gốc độc lập. Nhưng root list của heap phải theo bậc tăng dần, nên cần đảo:

~~~text
B0 → B1 → B2
~~~

Sau đó mới merge danh sách này với root list còn lại. Nếu không đảo, root list có thể không còn sắp theo bậc và các bước consolidate sẽ không hoạt động đúng.

### 6.3. Vì sao node handle được trả về từ insert?

`insert` trả về object node đã được thêm. Người dùng có thể giữ handle đó để triển khai thao tác như `decrease_key` hoặc `delete` trong một phiên bản mở rộng.

Mã hiện tại không cung cấp `decrease_key`/`delete` theo handle. Nếu bổ sung, cần kiểm tra node còn thuộc heap và xử lý việc đưa node lên cha. Một cách cài đặt thường gặp là đổi payload `(key, value)` giữa node hiện tại và cha khi khóa giảm. Khi đó handle vẫn trỏ tới cùng object node nhưng **không còn gắn với cùng entry logic**. Nếu API yêu cầu handle ổn định theo entry, phải dùng cách di chuyển node hoặc một lớp handle độc lập.

## 7. Kiểm tra bất biến của heap

Sau mỗi thao tác meld hoặc extract-min, cần xác minh:

1. Root list có bậc tăng nghiêm ngặt.
2. Mọi root có `parent is None`.
3. Mỗi node có đúng `degree` cây con.
4. Danh sách con có bậc giảm dần từ `degree - 1` về 0.
5. Mỗi child trỏ ngược về đúng parent.
6. Khóa cha không lớn hơn khóa con.
7. Cây bậc `k` có đúng `2^k` node.
8. Tổng số node bằng `size`.

### 7.1. Hàm validate

~~~python
def validate_heap(heap: BinomialMinHeap) -> bool:
    seen: set[BinomialNode] = set()

    def validate_tree(
        node: BinomialNode,
        expected_parent: BinomialNode | None,
    ) -> tuple[bool, int]:
        if node in seen:
            return False, 0
        seen.add(node)

        if node.parent is not expected_parent:
            return False, 0

        count = 1
        expected_degree = node.degree - 1
        child = node.child

        while child is not None:
            if child.degree != expected_degree:
                return False, 0
            if child.key < node.key:
                return False, 0

            ok, child_count = validate_tree(child, node)
            if not ok:
                return False, 0

            count += child_count
            expected_degree -= 1
            child = child.sibling

        if expected_degree != -1:
            return False, 0

        if count != (1 << node.degree):
            return False, 0

        return True, count

    total = 0
    previous_degree = -1
    root = heap.head

    while root is not None:
        if root.parent is not None:
            return False
        if root.degree <= previous_degree:
            return False

        ok, count = validate_tree(root, None)
        if not ok:
            return False

        total += count
        previous_degree = root.degree
        root = root.sibling

    return total == heap.size
~~~

Hàm dùng `seen` để phát hiện một node bị nối vào nhiều vị trí hoặc xuất hiện chu trình. Vì `BinomialNode` khai báo `eq=False`, tập hợp lưu node theo identity của object.

## 8. Kiểm thử hợp nhất và lấy phần tử nhỏ nhất

Ta tạo heap có 5 phần tử và heap có 3 phần tử. Sau meld, heap nhận phải có 8 phần tử và chỉ còn một cây bậc 3.

~~~python
left = BinomialMinHeap()
for key in [10, 40, 60, 70, 80]:
    left.insert(key, f"value-{key}")

right = BinomialMinHeap()
for key in [20, 30, 50]:
    right.insert(key, f"value-{key}")

assert len(left) == 5
assert len(right) == 3
assert validate_heap(left)
assert validate_heap(right)

left.meld(right)

assert len(left) == 8
assert len(right) == 0
assert right.is_empty()
assert validate_heap(left)
assert left.peek_min() == (10, "value-10")

extracted = [left.extract_min()[0] for _ in range(len(left))]

assert extracted == [10, 20, 30, 40, 50, 60, 70, 80]
assert left.is_empty()
assert validate_heap(left)
~~~

### 8.1. Kiểm thử heap rỗng và meld với chính nó

~~~python
empty = BinomialMinHeap()
nonempty = BinomialMinHeap()
nonempty.insert(7, "seven")

empty.meld(nonempty)
assert empty.peek_min() == (7, "seven")
assert nonempty.is_empty()
assert validate_heap(empty)
assert empty.extract_min() == (7, "seven")
assert empty.is_empty()
assert validate_heap(empty)

try:
    empty.peek_min()
except IndexError:
    pass
else:
    raise AssertionError("peek_min phải báo lỗi khi heap rỗng")

try:
    empty.meld(empty)
except ValueError:
    pass
else:
    raise AssertionError("Không cho meld heap với chính nó")
~~~

### 8.2. Kiểm thử ba cây cùng bậc

Để kiểm tra nhánh trì hoãn khi có ba root cùng bậc, có thể tạo hai heap với kích thước sao cho khi trộn có một bậc xuất hiện ba lần. Trường hợp này xuất hiện khi một carry từ bậc `k-1` gặp hai root bậc `k` đã có sẵn.

Nhánh `next_root.sibling.degree == current.degree` trong `_consolidate` xử lý tình huống đó bằng cách trì hoãn root đầu. Có thể kiểm tra bất biến sau nhiều lần meld liên tiếp:

~~~python
heaps = []
for start, count in [(0, 5), (100, 7), (200, 9), (300, 11)]:
    heap = BinomialMinHeap()
    for key in range(start, start + count):
        heap.insert(key, key)
    assert validate_heap(heap)
    heaps.append(heap)

combined = BinomialMinHeap()
for heap in heaps:
    combined.meld(heap)
    assert heap.is_empty()
    assert validate_heap(combined)

assert len(combined) == 32
assert combined.peek_min() == (0, 0)
~~~

Mục tiêu của kiểm thử là xác nhận root list vẫn tăng nghiêm ngặt theo bậc, các cây con có bậc đúng và kích thước mỗi cây bằng lũy thừa hai sau nhiều lần hợp nhất.

## 9. Phân tích độ phức tạp

Gọi `n` là tổng số node trong heap. Vì mỗi bậc có tối đa một cây, số root là O(log n).

| Thao tác | Độ phức tạp trong implementation này | Giải thích |
|---|---:|---|
| `insert` | O(log n) | Meld heap một node với heap hiện tại. |
| `meld` / `union` | O(log n) | Trộn và consolidate tối đa O(log n) root. |
| `peek_min` | O(log n) | Quét danh sách root để tìm khóa nhỏ nhất. |
| `extract_min` | O(log n) | Tìm min root, đảo tối đa O(log n) cây con, rồi consolidate. |
| `decrease_key` | O(log n) | Nếu bổ sung bằng cách đi từ node lên root. |
| `delete` | O(log n) | Nếu hỗ trợ giảm khóa xuống âm vô cùng rồi extract-min. |
| Tìm khóa bất kỳ | O(n) | Không có chỉ mục bổ sung; có thể phải duyệt toàn bộ rừng. |
| Bộ nhớ | O(n) | Mỗi phần tử là một node với các liên kết. |

Một số implementation duy trì thêm con trỏ `min_root` để `peek_min` O(1). Khi đó insert và meld phải cập nhật con trỏ min; extract-min phải tìm min mới sau khi thay đổi root list. Mã ở bài này không lưu `min_root`, vì vậy `peek_min` là O(log n).

### 9.1. Vì sao meld là O(log n)?

Mỗi heap có tối đa:

\[
\lfloor\log_2 n\rfloor+1
\]

root. Nếu hai heap có `n_1` và `n_2` node, số root đầu vào là O(log n_1 + log n_2), tương đương O(log(n_1+n_2)).

Trộn hai danh sách cần thời gian tuyến tính theo số root. Consolidate cũng chỉ duyệt một số lượng root tuyến tính theo độ dài danh sách và thực hiện tối đa O(log(n_1+n_2)) lần link, vì kết quả có tối đa một root ở mỗi bậc.

Do đó:

\[
T_{meld}=O(\log(n_1+n_2))
\]

### 9.2. Vì sao extract-min là O(log n)?

Root nhỏ nhất nằm trong danh sách có O(log n) root, nên tìm nó tốn O(log n). Root bậc `k` có đúng `k` con, và `k≤log_2 n`. Đảo danh sách con tốn O(log n), sau đó trộn và consolidate các root còn lại cũng O(log n).

Vì vậy toàn bộ extract-min là O(log n).

### 9.3. Đánh đổi với binary heap

| Tiêu chí | Binary heap | Binomial heap |
|---|---|---|
| Lưu trữ | Mảng liên tiếp | Rừng cây liên kết |
| `peek_min` | O(1) | O(log n) nếu quét root; O(1) nếu giữ min pointer |
| `insert` | O(log n) | O(log n) worst-case trong mã này |
| `extract_min` | O(log n) | O(log n) |
| `meld` hai heap | Thường O(n+m) nếu heapify lại | O(log(n+m)) |
| Bộ nhớ phụ cho liên kết | Thấp | Nhiều pointer hơn |
| Tính cục bộ bộ nhớ | Tốt | Thường kém hơn do cấp phát node |

Nếu workload chủ yếu push/pop và cần locality, binary heap mảng thường là lựa chọn đơn giản. Nếu meld là thao tác thường xuyên và quan trọng, binomial heap đáng cân nhắc.

## 10. Meld destructive và quyền sở hữu node

Hợp nhất hai heap có thể được thiết kế theo hai hợp đồng.

### 10.1. Destructive meld

Heap nhận lấy toàn bộ node từ heap nguồn. Sau thao tác:

- Heap nhận chứa tổng số phần tử.
- Heap nguồn trở thành rỗng.
- Không sao chép từng node.
- Các node giữ nguyên identity; chỉ liên kết thay đổi.

Đây là hợp đồng của phương thức `meld` trong mã Python.

Nếu hai heap tiếp tục cùng trỏ tới root list sau meld, chúng sẽ cùng sở hữu một cấu trúc. Một thao tác insert hoặc extract-min qua một heap có thể làm heap kia hỏng. Vì vậy phải **xóa root pointer và đặt size của heap nguồn về 0** sau khi chuyển quyền sở hữu.

### 10.2. Non-destructive meld

Một API khác có thể tạo heap mới mà hai heap nguồn vẫn dùng được. Cách đơn giản là sao chép toàn bộ cây/node rồi hợp nhất bản sao, tốn O(n+m) thời gian và bộ nhớ.

Các cấu trúc persistent có thể chia sẻ node bất biến, nhưng cần thiết kế riêng; không thể chia sẻ tùy tiện các node mutable có parent/child/sibling pointer.

### 10.3. Node handle sau meld

Nếu caller giữ tham chiếu trực tiếp tới một node trước khi meld:

- Node object vẫn tồn tại.
- Identity của node không đổi.
- Node thuộc heap nhận sau meld.
- API cần quy định handle được phép dùng với heap nào.

Trong mã minh họa, `BinomialNode` không chứa owner pointer nên không thể tự xác minh node thuộc heap nào. Một thư viện production có thể bổ sung owner/generation handle hoặc kiểm tra membership qua cơ chế quản lý node.

## 11. Những lỗi thường gặp

1. **Nghĩ cây bậc `k` có `k` node.** Thực tế có đúng `2^k` node.
2. **Nhầm degree với height.** Root cây `B_k` có degree `k` và chiều cao cây cũng là `k`, nhưng degree của mọi node khác có thể nhỏ hơn.
3. **Cho phép hai root cùng bậc sau consolidate.** Heap phải có tối đa một cây ở mỗi bậc.
4. **Không sắp root list theo bậc.** Merge hai danh sách và consolidate dựa vào thứ tự này.
5. **Link hai cây khác bậc.** Chỉ được link hai cây cùng bậc để kết quả là cây nhị thức bậc tiếp theo.
6. **Chọn root có khóa lớn hơn làm cha trong min-heap.** Điều đó phá heap-order.
7. **Quên tăng degree của root thắng.** Bậc không khớp với số cây con trực tiếp.
8. **Không cập nhật parent của root thua.** Duyệt lên cha và các thao tác theo handle sẽ sai.
9. **Ghi đè sibling trước khi tách root khỏi root list.** Có thể làm mất phần còn lại của danh sách.
10. **Link ngay hai cây đầu khi có ba cây cùng bậc.** Có thể tạo root list giảm bậc; phải trì hoãn theo điều kiện ba cây.
11. **Quên cập nhật head khi root đầu bị link vào root kế tiếp.** Heap có thể mất root mới.
12. **Không đảo danh sách con khi extract-min.** Root list sau khi ghép có thể không còn tăng dần theo bậc.
13. **Không đặt parent của các cây con thành None khi tách khỏi min root.** Các node vẫn tưởng có cha đã bị xóa khỏi heap.
14. **Quên giảm size khi extract-min.** Bộ đếm không khớp số node.
15. **Meld xong vẫn giữ root pointer ở heap nguồn.** Hai heap cùng sửa một cấu trúc mutable.
16. **Cho rằng tìm khóa bất kỳ là O(log n).** Không có chỉ mục theo key thì tìm kiếm tổng quát có thể O(n).
17. **Cho rằng peek-min luôn O(1).** Chỉ đúng nếu implementation lưu và duy trì con trỏ min root.
18. **Dùng handle node như handle entry sau khi swap payload.** Object node có thể giữ identity nhưng key/value logic đã chuyển sang node khác.

## 12. Tự kiểm tra

**Câu 1.** Cây nhị thức `B_0` có bao nhiêu node?

**Đáp án:** Một node.

**Câu 2.** Cây `B_k` có bao nhiêu node?

**Đáp án:** `2^k` node, vì `B_k` được tạo từ hai cây `B_{k-1}`.

**Câu 3.** Root của `B_k` có bao nhiêu cây con trực tiếp?

**Đáp án:** `k` cây con, lần lượt là `B_{k-1}, B_{k-2}, ..., B_0`.

**Câu 4.** Heap nhị thức có thể chứa hai cây cùng bậc sau consolidate không?

**Đáp án:** Không. Mỗi bậc chỉ có tối đa một cây gốc.

**Câu 5.** Vì sao số root của heap có `n` node là O(log n)?

**Đáp án:** Mỗi root đại diện cho một lũy thừa hai khác nhau trong biểu diễn nhị phân của `n`.

**Câu 6.** Link hai cây `B_k` tạo ra cây nào?

**Đáp án:** Cây `B_{k+1}`, có `2^{k+1}` node.

**Câu 7.** Trong min-binomial heap, root nào được chọn làm cha khi link?

**Đáp án:** Root có khóa nhỏ hơn hoặc bằng root còn lại.

**Câu 8.** Vì sao root list phải được sắp theo degree tăng dần?

**Đáp án:** Để trộn hai root list trong O(log n) và consolidate bằng cách xử lý các cây cùng bậc liên tiếp.

**Câu 9.** Vì sao consolidate phải trì hoãn khi có ba root liên tiếp cùng bậc?

**Đáp án:** Link hai root đầu có thể đưa cây bậc lớn hơn lên trước cây bậc nhỏ hơn, phá thứ tự root list. Link hai root sau giữ thứ tự tăng dần.

**Câu 10.** Vì sao phải đảo child list khi extract-min?

**Đáp án:** Danh sách con có degree giảm dần; đảo nó để đưa các cây con vào root list theo degree tăng dần.

**Câu 11.** Meld destructive làm heap nguồn thay đổi ra sao?

**Đáp án:** Heap nguồn trở thành rỗng và size bằng 0 vì quyền sở hữu các node đã chuyển sang heap nhận.

**Câu 12.** `peek_min` trong implementation không lưu min pointer có độ phức tạp bao nhiêu?

**Đáp án:** O(log n), vì phải quét tối đa O(log n) root.

**Câu 13.** Tìm một khóa bất kỳ trong binomial heap có chắc là O(log n) không?

**Đáp án:** Không. Nếu không có chỉ mục bổ sung, có thể phải duyệt O(n) node.

**Câu 14.** Khi meld hai heap có lần lượt 5 và 3 node, rừng kết quả có dạng nào?

**Đáp án:** Một cây `B_3` với 8 node, vì `5+3=8=2^3`.

## Ghi nhớ

- Cây nhị thức `B_k` có đúng `2^k` node, root có degree `k` và các cây con `B_{k-1}, ..., B_0`.
- Heap nhị thức là rừng cây nhị thức; root list tăng dần theo degree và mỗi bậc xuất hiện tối đa một lần.
- Link hai cây cùng bậc: root có khóa nhỏ hơn làm cha, root còn lại thành con, degree của cây cha tăng một.
- Meld gồm hai bước: trộn root list đã sắp theo degree rồi consolidate các cây trùng bậc.
- Khi có ba cây cùng bậc liên tiếp, phải trì hoãn link cây đầu để giữ root list tăng dần.
- Extract-min gỡ root nhỏ nhất, đảo danh sách cây con từ bậc giảm dần sang tăng dần, rồi merge và consolidate.
- Với `n` node, số root là O(log n); meld và extract-min là O(log n). Trong implementation này, peek-min cũng O(log n) vì quét root list.
- Destructive meld chuyển quyền sở hữu node sang heap nhận và làm heap nguồn rỗng; cần công bố rõ semantics handle và ownership.
