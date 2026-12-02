# Treap theo vị trí và tách–ghép một dãy

Trong chương **Cây tăng cường** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta dùng metadata bổ sung trong nút cây để hỗ trợ những truy vấn mà cây tìm kiếm thông thường không trả lời trực tiếp. Một ví dụ quan trọng là **implicit treap** (treap ngầm định): cây không lưu khóa vị trí cố định; thay vào đó, vị trí của mỗi phần tử được xác định bởi thứ tự duyệt inorder và kích thước các cây con.

Implicit treap biểu diễn một dãy động. Nó kết hợp:

- **Treap:** mỗi nút có priority ngẫu nhiên; cây tuân theo thứ tự heap theo priority.
- **Thứ tự inorder:** duyệt trái – nút – phải cho ra các phần tử theo thứ tự của dãy.
- **Augmentation:** trường `size` lưu số nút trong cây con, giúp tính vị trí theo thứ hạng.
- **Split/merge:** tách cây tại một vị trí và nối hai dãy lại với nhau mà không dịch chuyển từng phần tử.

Khi cần đảo một đoạn hoặc tính tổng đoạn, ta có thể tăng cường thêm lazy tag và aggregate. Với priority ngẫu nhiên độc lập, các thao tác split, merge, chèn, xóa và truy vấn đoạn có chi phí kỳ vọng O(log n); worst-case vẫn là O(n).

Phân tích kỳ vọng thường giả định priority độc lập từ một phân phối liên tục. Code minh họa lấy số giả ngẫu nhiên 64 bit; xác suất trùng rất nhỏ và ID duy nhất cung cấp tie-break ổn định khi va chạm xảy ra.

Bài này xây dựng implicit treap từ nguyên lý, giải thích bất biến, trình bày cách tách–ghép theo số phần tử, rồi cài đặt một dãy hỗ trợ truy cập theo vị trí, chèn, xóa, tổng đoạn và đảo đoạn.

Trong phạm vi học phần, mảng và danh sách liên kết là cách lưu phần tử nền tảng; stack và queue quy định thứ tự lấy phần tử; bảng băm tra cứu theo khóa; cây và heap tổ chức dữ liệu theo quan hệ hoặc độ ưu tiên; đồ thị biểu diễn quan hệ giữa các đỉnh. Implicit treap là một cây tăng cường chuyên biểu diễn dãy có thứ tự thay đổi, nên bổ sung cho các cấu trúc đó khi cần thao tác theo vị trí và theo đoạn.

## 1. Vì sao cần treap theo vị trí?

Mảng hỗ trợ truy cập phần tử ở chỉ số bất kỳ trong O(1), nhưng chèn hoặc xóa ở giữa thường phải dịch chuyển O(n) phần tử.

Danh sách liên kết có thể chèn hoặc xóa O(1) khi đã có con trỏ tới nút cần thao tác, nhưng tìm phần tử ở vị trí thứ k phải đi qua các nút trước đó, tốn O(n).

Một cấu trúc biểu diễn dãy có thể kết hợp ưu điểm của cây:

- Tìm phần tử theo vị trí bằng cách đi theo kích thước cây con.
- Chèn hoặc xóa bằng cách tách cây tại vị trí rồi ghép lại.
- Tách một đoạn con thành cây riêng và nối lại sau khi xử lý.
- Duy trì aggregate như tổng, minimum hoặc maximum trên cây con.

Implicit treap làm điều đó bằng cách để thứ tự inorder đại diện cho thứ tự dãy.

### 1.1. Ví dụ dãy được lưu trong cây

Xét dãy:

~~~text
[A, B, C, D, E]
~~~

Một cây có thể có dạng:

~~~text
              C
            /   \
           A     E
            \   /
             B D
~~~

Duyệt inorder:

1. Đi cây con trái của C: A, B.
2. Thăm C.
3. Đi cây con phải: D, E.

Kết quả là `[A, B, C, D, E]`.

Nút gốc không nhất thiết là phần tử ở giữa dãy. Vị trí của nút được xác định bởi số nút trong cây con trái:

\[
index(node)=size(left(node))
\]

Trong ví dụ, C có hai nút bên trái nên đứng ở chỉ số 2 (0-based).

### 1.2. Vị trí là thứ hạng, không phải khóa được lưu

Với BST thông thường, ta so sánh khóa để quyết định đi trái hay phải. Với implicit treap, ta so sánh vị trí truy vấn với số phần tử ở cây con trái:

- Nếu vị trí nhỏ hơn `size(left)`, đi trái.
- Nếu vị trí bằng `size(left)`, nút hiện tại chính là phần tử cần tìm.
- Nếu lớn hơn, đi phải với vị trí mới bằng `index - size(left) - 1`.

Vì vậy, không cần lưu `index` trong từng nút. Nếu chèn một phần tử ở đầu dãy, vị trí của mọi phần tử sau nó tăng lên một cách tự nhiên theo thứ tự inorder; không phải cập nhật hàng loạt trường chỉ số.

## 2. Hai bất biến của implicit treap

Mỗi nút có các trường cơ bản:

- `value`: giá trị phần tử.
- `priority`: độ ưu tiên ngẫu nhiên.
- `left`, `right`: con trái và con phải.
- `size`: số phần tử trong cây con gốc tại nút.
- `total`: tổng giá trị trong cây con, nếu cần truy vấn tổng.
- `rev`: lazy flag cho biết đoạn con cần đảo thứ tự hay không.

Implicit treap không có invariant BST dựa trên `value`. Giá trị có thể trùng và không quyết định nhánh trái/phải.

### 2.1. Invariant heap theo priority

Ta dùng min-heap: priority của cha nhỏ hơn priority của con.

\[
priority(parent)\le priority(child)
\]

Để thứ tự priority là toàn phần khi hai số ngẫu nhiên trùng nhau, code dùng cặp `(random_priority, unique_id)`. Mỗi nút có một ID riêng; cặp này không trùng.

### 2.2. Invariant inorder

Thứ tự dãy chính là kết quả duyệt inorder:

\[
sequence(T)=sequence(T.left)+[T.value]+sequence(T.right)
\]

Dấu cộng ở đây biểu diễn phép nối dãy.

Nếu một nút có cây con trái chứa 3 phần tử, thì nút đó đứng sau 3 phần tử ấy trong dãy con tương ứng. Đây là thông tin cho phép tính vị trí mà không cần khóa.

### 2.3. Invariant size

\[
size(T)=1+size(T.left)+size(T.right)
\]

Quy ước cây rỗng có size bằng 0.

Mỗi khi thay đổi con trái hoặc con phải, phải tính lại size. Hàm thường được gọi là `pull`:

~~~python
def pull(node):
    if node is not None:
        node.size = 1 + size(node.left) + size(node.right)
~~~

Nếu quên cập nhật size sau split, merge, insert hoặc delete, mọi thao tác theo vị trí có thể đi nhầm nhánh.

### 2.4. Invariant tổng đoạn

Nếu mỗi giá trị là số và cần truy vấn tổng:

\[
total(T)=total(T.left)+value(T)+total(T.right)
\]

Cây rỗng có tổng bằng 0.

Sau mỗi thay đổi cấu trúc, `pull` phải cập nhật cả `size` và `total`. Tổng là phép kết hợp giao hoán nên việc đảo thứ tự không làm thay đổi aggregate này.

## 3. Tìm phần tử theo vị trí

Giả sử muốn lấy phần tử ở chỉ số `k`, bắt đầu từ 0.

Tại mỗi nút:

1. Tính `left_size = size(node.left)`.
2. Nếu `k < left_size`, đi sang trái.
3. Nếu `k == left_size`, trả về giá trị tại nút.
4. Nếu `k > left_size`, đi sang phải với `k -= left_size + 1`.

Ví dụ cây con trái có 4 phần tử:

- Chỉ số 0–3 nằm bên trái.
- Chỉ số 4 là nút hiện tại.
- Chỉ số 5 trở đi nằm bên phải.

Pseudocode:

~~~text
AT(root, k):
    node = root

    while node != null:
        left_size = size(node.left)

        if k < left_size:
            node = node.left
        else if k == left_size:
            return node.value
        else:
            k = k - left_size - 1
            node = node.right

    báo chỉ số không hợp lệ
~~~

Số bước tỷ lệ với chiều cao cây. Với treap ngẫu nhiên, truy cập theo vị trí có thời gian kỳ vọng O(log n), worst-case O(n).

## 4. Split: tách cây theo số phần tử đầu tiên

Phép `split(root, k)` chia dãy biểu diễn bởi root thành hai cây:

- Cây trái chứa đúng k phần tử đầu tiên.
- Cây phải chứa phần còn lại, từ vị trí k tới cuối.

Quy ước:

\[
0\le k\le size(root)
\]

Khi `k=0`, cây trái rỗng và cây phải là toàn bộ dãy. Khi `k=size(root)`, cây trái là toàn bộ dãy và cây phải rỗng.

### 4.1. Quyết định tại nút hiện tại

Gọi:

\[
L=size(root.left)
\]

Có hai trường hợp:

**Trường hợp A: `k <= L`**

Toàn bộ k phần tử đầu nằm trong cây con trái. Tách cây con trái thành `(a,b)`:

- `a` là k phần tử đầu.
- `b` là phần còn lại của cây con trái.

Cây kết quả phải là `b + [root.value] + root.right`, nên gắn `b` làm con trái mới của root. Trả `(a, root)`.

**Trường hợp B: `k > L`**

Cây trái của root cùng root đã chứa `L+1` phần tử. Phần còn thiếu là:

\[
k'=k-L-1
\]

Tách cây con phải thành `(a,b)` theo `k'` phần tử. Cây kết quả trái là `root.left + [root.value] + a`; gắn `a` làm con phải mới của root. Trả `(root,b)`.

### 4.2. Minh họa split

Tách dãy:

~~~text
[A, B, C, D, E, F, G]
~~~

với `k=3`:

~~~text
left  = [A, B, C]
right = [D, E, F, G]
~~~

Không cần duyệt hoặc sao chép từng phần tử. Thuật toán chỉ đi theo một đường từ root xuống cây con, thay một số liên kết và cập nhật metadata trên đường quay lui.

### 4.3. Pseudocode

~~~text
SPLIT(root, k):
    if root == null:
        return (null, null)

    push(root)
    L = size(root.left)

    if k <= L:
        (a, b) = SPLIT(root.left, k)
        root.left = b
        pull(root)
        return (a, root)
    else:
        (a, b) = SPLIT(root.right, k - L - 1)
        root.right = a
        pull(root)
        return (root, b)
~~~

Hàm `push` sẽ được giải thích ở phần lazy reversal. Nếu không dùng lazy tag, hàm này có thể là thao tác rỗng.

## 5. Merge: nối hai dãy thành một

Phép `merge(left, right)` tạo một treap biểu diễn phép nối:

\[
sequence(result)=sequence(left)+sequence(right)
\]

Không có điều kiện so sánh khóa như merge của treap tìm kiếm thông thường. Điều kiện ở đây là hai cây đại diện cho hai đoạn dãy theo đúng thứ tự muốn nối; mọi phần tử trong `left` đứng trước mọi phần tử trong `right`.

### 5.1. Chọn root theo priority

- Nếu một cây rỗng, trả cây còn lại.
- Nếu priority root của `left` nhỏ hơn, root trái tiếp tục làm root kết quả; chỉ cần nối `left.right` với toàn bộ `right`.
- Nếu priority root của `right` nhỏ hơn, root phải làm root kết quả; nối toàn bộ `left` với `right.left`.

Sau khi nối, gọi `pull` để cập nhật `size` và aggregate.

~~~text
MERGE(left, right):
    if left == null:
        return right
    if right == null:
        return left

    if priority(left) < priority(right):
        push(left)
        left.right = MERGE(left.right, right)
        pull(left)
        return left
    else:
        push(right)
        right.left = MERGE(left, right.left)
        pull(right)
        return right
~~~

### 5.2. Vì sao merge giữ đúng thứ tự dãy?

Giả sử inorder của `left` là `[A,B]` và inorder của `right` là `[C,D]`.

Nếu root trái được chọn, mọi phần tử của `left.left` vẫn đứng trước root trái; phần nối mới nằm trong cây con phải của root trái, nên đứng sau root trái. Phần nối này gồm `left.right` rồi `right`, đúng thứ tự `[A,B,C,D]`.

Trường hợp chọn root phải tương tự. Merge không đổi thứ tự tương đối bên trong từng cây và đặt toàn bộ dãy trái trước toàn bộ dãy phải.

## 6. Chèn và xóa theo vị trí

### 6.1. Chèn tại vị trí k

Để chèn giá trị `x` tại vị trí `k`:

1. `split(root, k)` thành `left` và `right`.
2. Tạo một nút mới chứa `x` và priority ngẫu nhiên.
3. `root = merge(merge(left, new_node), right)`.

Chỉ số hợp lệ từ 0 tới n, trong đó n nghĩa là nối vào cuối dãy.

Ví dụ:

~~~text
Dãy ban đầu: [A, B, D, E]
insert(index=2, value=C)

split tại 2:
left  = [A, B]
right = [D, E]

merge(left, [C], right):
[A, B, C, D, E]
~~~

### 6.2. Xóa tại vị trí k

Để xóa phần tử tại vị trí `k`:

1. Tách `root` tại `k`: nhận `left` và `rest`.
2. Tách `rest` tại 1: nhận `middle` và `right`.
3. `middle` chứa đúng một phần tử cần xóa.
4. Lấy giá trị ở `middle`, rồi `root = merge(left, right)`.

Ví dụ:

~~~text
Dãy: [A, B, C, D, E]
delete(index=2)

left   = [A, B]
middle = [C]
right  = [D, E]

merge(left, right):
[A, B, D, E]
~~~

Chèn và xóa cần một số lần split/merge, mỗi lần đi theo chiều cao cây. Chi phí kỳ vọng O(log n), worst-case O(n).

## 7. Đảo một đoạn bằng lazy reversal

Một ứng dụng điển hình của implicit treap là đảo đoạn liên tiếp mà không cần hoán đổi từng cặp phần tử.

Ta thêm cờ lazy `rev` cho mỗi nút.

### 7.1. Ý nghĩa của rev

Nếu `node.rev == True`, cây con gốc tại node đã được đánh dấu cần đảo thứ tự. Để áp dụng đảo cho toàn cây con:

1. Hoán đổi con trái và con phải ngay tại node.
2. Đảo cờ `rev`.

~~~python
def apply_reverse(node):
    if node is not None:
        node.left, node.right = node.right, node.left
        node.rev = not node.rev
~~~

Việc hoán đổi hai con ở node làm thứ tự inorder của cây con bị đảo ở mức nút gốc. Cờ lazy ghi nhận rằng hai cây con cũng cần được đảo khi ta đi sâu vào chúng.

### 7.2. Push lazy xuống con

Trước khi split hoặc merge đi vào một nút, ta phải đẩy cờ reversal xuống hai con:

~~~python
def push(node):
    if node is not None and node.rev:
        apply_reverse(node.left)
        apply_reverse(node.right)
        node.rev = False
~~~

Vì `apply_reverse` cũng hoán đổi con và bật/tắt cờ ở con, toàn bộ cây con sẽ được đảo đúng khi các tầng tiếp theo được thăm.

### 7.3. Đảo đoạn [l, r)

Dùng đoạn nửa mở `[l,r)`:

1. `split(root, l)` → `left`, `tail`.
2. `split(tail, r-l)` → `middle`, `right`.
3. Đánh dấu `apply_reverse(middle)`.
4. Ghép lại `merge(merge(left,middle),right)`.

Ví dụ:

~~~text
Dãy:          [A, B, C, D, E, F, G]
Đảo [2, 6):   [A, B, F, E, D, C, G]
~~~

Ta chỉ cần đặt một lazy flag ở root của đoạn giữa. Không phải duyệt mọi phần tử trong đoạn.

### 7.4. Aggregate nào giữ nguyên khi đảo?

Với tổng, phép đảo không thay đổi kết quả:

\[
sum(reverse(S))=sum(S)
\]

Do đó `total` của cây con không cần tính lại khi áp dụng reversal. `size` cũng không đổi.

Nếu aggregate phụ thuộc thứ tự và phép kết hợp không giao hoán, chẳng hạn hash chuỗi hoặc phép nối ma trận, cần lưu cả aggregate xuôi và aggregate ngược. Khi đảo đoạn, ta hoán đổi hai giá trị aggregate này. Không thể mặc định mọi metadata đều bất biến dưới phép đảo.

## 8. Cài đặt Python: implicit treap cho một dãy động

Implementation dưới đây hỗ trợ:

- Xây treap từ một iterable trong O(n) bằng monotonic stack/Cartesian tree.
- `at(index)`: truy cập phần tử theo vị trí.
- `insert(index, value)`: chèn tại vị trí.
- `delete(index)`: xóa và trả về giá trị.
- `range_sum(left, right)`: tổng trên đoạn nửa mở `[left,right)`.
- `reverse(left, right)`: đảo đoạn nửa mở `[left,right)`.
- `to_list()`: chuyển lại thành list theo inorder.
- `validate()`: kiểm tra heap priority, size, tổng và không có node bị dùng lặp.

Giá trị trong ví dụ là số để hỗ trợ tổng. Chỉ số dùng 0-based và mọi đoạn truy vấn dùng nửa mở `[left,right)`.

Priority là cặp `(random_64_bit, unique_id)`: phần ngẫu nhiên tạo hình dạng, ID chỉ phá hòa khi phần ngẫu nhiên trùng. Ta dùng min-heap priority.

Mã dùng kiểu hợp nhất `A | B` và `dataclass(slots=True)`, nên cần Python 3.10 trở lên. Bộ sinh `random.Random` phù hợp cho ví dụ và workload thông thường; nếu priority là một phần của bề mặt bảo mật trước đối thủ, cần đánh giá riêng nguồn ngẫu nhiên.

~~~python
from __future__ import annotations

from dataclasses import dataclass
import random


@dataclass(slots=True)
class Node:
    value: int | float
    priority: tuple[int, int]
    left: Node | None = None
    right: Node | None = None
    size: int = 1
    total: int | float = 0
    rev: bool = False

    def __post_init__(self):
        self.total = self.value


class ImplicitTreap:
    def __init__(self, values=(), seed=None):
        self.rng = random.Random(seed)
        self.next_id = 0
        nodes = [self._new_node(value) for value in values]
        self.root = self._build(nodes)

    def _new_node(self, value):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise TypeError("Giá trị phải là số")

        node = Node(
            value=value,
            priority=(self.rng.getrandbits(64), self.next_id),
        )
        self.next_id += 1
        return node

    @staticmethod
    def _size(node):
        return 0 if node is None else node.size

    @staticmethod
    def _total(node):
        return 0 if node is None else node.total

    @classmethod
    def _pull(cls, node):
        if node is not None:
            node.size = (
                1
                + cls._size(node.left)
                + cls._size(node.right)
            )
            node.total = (
                cls._total(node.left)
                + node.value
                + cls._total(node.right)
            )

    @staticmethod
    def _apply_reverse(node):
        if node is not None:
            node.left, node.right = node.right, node.left
            node.rev = not node.rev

    @classmethod
    def _push(cls, node):
        if node is not None and node.rev:
            cls._apply_reverse(node.left)
            cls._apply_reverse(node.right)
            node.rev = False

    @classmethod
    def _build(cls, nodes):
        """Dựng Cartesian tree theo thứ tự inorder trong O(n)."""
        stack = []

        for node in nodes:
            last = None

            while stack and node.priority < stack[-1].priority:
                last = stack.pop()

            node.left = last

            if stack:
                stack[-1].right = node

            stack.append(node)

        root = stack[0] if stack else None

        # Tính size và total theo thứ tự hậu tự (postorder), không dùng đệ quy.
        if root is not None:
            work = [(root, False)]

            while work:
                node, visited = work.pop()

                if visited:
                    cls._pull(node)
                else:
                    work.append((node, True))
                    if node.right is not None:
                        work.append((node.right, False))
                    if node.left is not None:
                        work.append((node.left, False))

        return root

    @classmethod
    def _split(cls, root, k):
        """Tách thành (left, right), left chứa đúng k phần tử đầu."""
        if root is None:
            return None, None

        cls._push(root)
        left_size = cls._size(root.left)

        if k <= left_size:
            left, middle = cls._split(root.left, k)
            root.left = middle
            cls._pull(root)
            return left, root

        middle, right = cls._split(
            root.right,
            k - left_size - 1,
        )
        root.right = middle
        cls._pull(root)
        return root, right

    @classmethod
    def _merge(cls, left, right):
        """Nối sequence(left) trước sequence(right)."""
        if left is None:
            return right
        if right is None:
            return left

        if left.priority < right.priority:
            cls._push(left)
            left.right = cls._merge(left.right, right)
            cls._pull(left)
            return left

        cls._push(right)
        right.left = cls._merge(left, right.left)
        cls._pull(right)
        return right

    def _check_position(self, index, allow_end=False):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("Vị trí phải là số nguyên")

        upper = self._size(self.root) if allow_end else self._size(self.root) - 1
        if index < 0 or index > upper:
            raise IndexError("Vị trí nằm ngoài dãy")

    def _check_range(self, left, right):
        if (
            not isinstance(left, int)
            or isinstance(left, bool)
            or not isinstance(right, int)
            or isinstance(right, bool)
        ):
            raise TypeError("Biên đoạn phải là số nguyên")

        n = self._size(self.root)
        if left < 0 or right < left or right > n:
            raise IndexError("Đoạn phải thỏa 0 <= left <= right <= n")

    def __len__(self):
        return self._size(self.root)

    def at(self, index):
        self._check_position(index)
        node = self.root
        k = index

        while node is not None:
            self._push(node)
            left_size = self._size(node.left)

            if k < left_size:
                node = node.left
            elif k == left_size:
                return node.value
            else:
                k -= left_size + 1
                node = node.right

        raise RuntimeError("Invariant size bị phá vỡ")

    def insert(self, index, value):
        self._check_position(index, allow_end=True)
        left, right = self._split(self.root, index)
        new_node = self._new_node(value)
        self.root = self._merge(
            self._merge(left, new_node),
            right,
        )

    def delete(self, index):
        self._check_position(index)

        left, rest = self._split(self.root, index)
        middle, right = self._split(rest, 1)

        if middle is None:
            raise RuntimeError("Không tìm thấy phần tử cần xóa")

        self._push(middle)
        removed_value = middle.value
        self.root = self._merge(left, right)
        return removed_value

    def range_sum(self, left, right):
        self._check_range(left, right)

        first, rest = self._split(self.root, left)
        middle, last = self._split(rest, right - left)

        answer = self._total(middle)
        self.root = self._merge(
            self._merge(first, middle),
            last,
        )
        return answer

    def reverse(self, left, right):
        self._check_range(left, right)

        first, rest = self._split(self.root, left)
        middle, last = self._split(rest, right - left)

        self._apply_reverse(middle)
        self.root = self._merge(
            self._merge(first, middle),
            last,
        )

    def to_list(self):
        result = []
        stack = []
        node = self.root

        while stack or node is not None:
            while node is not None:
                self._push(node)
                stack.append(node)
                node = node.left

            node = stack.pop()
            result.append(node.value)
            node = node.right

        return result

    def validate(self):
        """Kiểm tra heap, size, tổng và cấu trúc không có chu trình/chia sẻ node."""
        if self.root is None:
            return True

        seen = set()
        computed = {}
        work = [(self.root, False)]

        while work:
            node, visited = work.pop()
            identity = id(node)

            if not visited:
                if identity in seen:
                    return False
                seen.add(identity)

                if node.left is not None:
                    if node.priority > node.left.priority:
                        return False
                if node.right is not None:
                    if node.priority > node.right.priority:
                        return False

                work.append((node, True))
                if node.right is not None:
                    work.append((node.right, False))
                if node.left is not None:
                    work.append((node.left, False))
            else:
                left_size, left_total = (
                    computed.get(id(node.left), (0, 0))
                )
                right_size, right_total = (
                    computed.get(id(node.right), (0, 0))
                )

                expected_size = 1 + left_size + right_size
                expected_total = left_total + node.value + right_total

                if node.size != expected_size:
                    return False
                if node.total != expected_total:
                    return False

                computed[identity] = (
                    expected_size,
                    expected_total,
                )

        return True
~~~

## 9. Ví dụ sử dụng

~~~python
sequence = ImplicitTreap(
    [10, 20, 30, 40, 50, 60],
    seed=2026,
)

assert len(sequence) == 6
assert sequence.at(0) == 10
assert sequence.at(3) == 40
assert sequence.range_sum(1, 4) == 90
assert sequence.validate()

# Đảo đoạn [1, 5): 20, 30, 40, 50 thành 50, 40, 30, 20.
sequence.reverse(1, 5)
assert sequence.to_list() == [10, 50, 40, 30, 20, 60]
assert sequence.range_sum(1, 5) == 140
assert sequence.validate()

# Chèn 35 tại vị trí 2.
sequence.insert(2, 35)
assert sequence.to_list() == [10, 50, 35, 40, 30, 20, 60]
assert sequence.validate()

# Xóa phần tử tại vị trí 4 (giá trị 30).
removed = sequence.delete(4)
assert removed == 30
assert sequence.to_list() == [10, 50, 35, 40, 20, 60]
assert sequence.range_sum(1, 5) == 145
assert sequence.validate()

# Đoạn rỗng hợp lệ: tổng bằng 0 và đảo không làm đổi dãy.
assert sequence.range_sum(3, 3) == 0
sequence.reverse(3, 3)
assert sequence.validate()
~~~

Đoạn `[1,5)` bao gồm các vị trí 1, 2, 3, 4 và không bao gồm vị trí 5. Dùng đoạn nửa mở giúp độ dài đoạn luôn bằng `right-left`, đồng thời cho phép biểu diễn đoạn rỗng bằng `left == right`.

## 10. Vì sao build Cartesian tree trong O(n)?

Nếu tạo treap bằng cách gọi `insert` n lần, thời gian kỳ vọng là O(n log n). Khi đã có toàn bộ dãy theo thứ tự inorder, ta có thể dựng Cartesian tree bằng một stack đơn điệu:

1. Xử lý các nút theo đúng thứ tự dãy.
2. Với nút mới, pop các nút cuối stack có priority lớn hơn priority mới.
3. Nút cuối cùng vừa pop trở thành cây con trái của nút mới.
4. Nếu stack còn phần tử, đặt nút mới làm con phải của đỉnh stack.
5. Đẩy nút mới vào stack.

Mỗi nút được đẩy vào stack một lần và pop tối đa một lần, nên tổng thời gian là O(n). Sau đó duyệt hậu tố để tính `size` và `total`, cũng O(n).

Đây là một ví dụ điển hình về cách kết hợp thứ tự inorder đã biết với thứ tự heap để tạo Cartesian tree.

## 11. Phân tích độ phức tạp

Gọi `n` là số phần tử hiện có và `h` là chiều cao treap.

| Thao tác | Số đường đi / bước | Expected | Worst-case |
|---|---:|---:|---:|
| Xây từ dãy có sẵn bằng Cartesian stack | Mỗi nút push/pop tối đa một lần | O(n) | O(n) |
| `at(k)` | Một đường root tới lá | O(log n) | O(n) |
| `split(root,k)` | Một đường xuống cây | O(log n) | O(n) |
| `merge(left,right)` | Một đường biên giữa hai cây | O(log n) | O(n) |
| `insert(k,x)` | Hai split/merge | O(log n) | O(n) |
| `delete(k)` | Hai split và một merge | O(log n) | O(n) |
| `range_sum(l,r)` | Hai split và hai merge | O(log n) | O(n) |
| `reverse(l,r)` | Hai split và hai merge | O(log n) | O(n) |
| `to_list()` | Duyệt mọi nút | O(n) | O(n) |
| `validate()` | Duyệt mọi nút | O(n) | O(n) |

Bộ nhớ lưu cây là O(n). Stack tạm khi duyệt hoặc dựng cây có thể tốn O(n). Các thao tác split/merge đệ quy dùng stack lời gọi O(h), kỳ vọng O(log n) nhưng worst-case O(n).

Ngẫu nhiên hóa chỉ cho cận kỳ vọng. Nếu cần bảo đảm worst-case O(log n), cần một cây cân bằng xác định có hỗ trợ thứ tự thống kê và lazy propagation tương ứng.

## 12. Mở rộng aggregate và lazy tag

Implicit treap là một mẫu thiết kế tổng quát: mỗi nút lưu aggregate của cây con, và mọi thay đổi con phải gọi `pull`.

Các aggregate thường gặp:

| Nhu cầu | Metadata tại nút | Lưu ý |
|---|---|---|
| Đếm phần tử | `size` | Cần cho mọi truy vấn theo vị trí |
| Tổng đoạn | `total` | Phép cộng kết hợp và giao hoán |
| Min/max đoạn | `minimum`, `maximum` | Cần tính lại từ hai con và giá trị nút |
| Hash đoạn | Hash xuôi và ngược | Phải điều chỉnh khi đảo thứ tự |
| Đảo đoạn | `rev` | Lazy tag hoán đổi hai con và truyền xuống |

Khi thêm lazy tag khác, ví dụ cộng một hằng số vào mọi giá trị trong đoạn, cần xác định tag ảnh hưởng ra sao tới aggregate. Với tổng, cộng `delta` vào mỗi phần tử của cây con có `size` phần tử sẽ làm tổng tăng `delta * size`.

Khi có nhiều lazy tag, thứ tự áp dụng có thể quan trọng. Ví dụ gán tất cả phần tử thành một giá trị rồi cộng thêm một lượng khác không tương đương với mọi thứ tự ghép tag. Phải định nghĩa quy tắc compose tag rõ ràng.

### 12.1. Aggregate không giao hoán khi đảo

Với tổng, thứ tự các phần tử không ảnh hưởng kết quả. Nhưng với hash chuỗi, phép nối hoặc một phép biến đổi ma trận, đảo dãy có thể đổi aggregate.

Một cách xử lý là lưu:

- `forward`: aggregate theo thứ tự inorder hiện tại.
- `backward`: aggregate khi đọc theo thứ tự ngược.

Khi áp dụng reversal, hoán đổi `forward` và `backward`, đồng thời hoán đổi hai con và bật lazy flag. Cách này cho phép duy trì nhiều aggregate nhạy với thứ tự.

## 13. So sánh với cấu trúc khác

| Cấu trúc | Truy cập vị trí | Chèn/xóa giữa dãy | Đảo đoạn | Ghi chú |
|---|---:|---:|---:|---|
| Mảng động | O(1) | O(n) | O(r-l) | Cache locality tốt |
| Danh sách liên kết đôi | O(n) để tìm vị trí | O(1) khi có node | O(r-l) hoặc đổi liên kết | Không có rank nhanh |
| Fenwick tree | Không lưu dãy động theo cách này | Không trực tiếp | Không trực tiếp | Tốt cho prefix/range aggregate trên chỉ số cố định |
| Segment tree | Truy vấn đoạn O(log n) | Thường không hỗ trợ chèn vị trí tùy ý | Có thể thêm lazy tag nhưng không tự thay đổi độ dài | Chỉ số thường cố định |
| Implicit treap | O(log n) kỳ vọng | O(log n) kỳ vọng | O(log n) kỳ vọng với lazy reverse | Hỗ trợ dãy thay đổi độ dài |

Implicit treap đặc biệt phù hợp khi thứ tự phần tử thay đổi thường xuyên: trình soạn thảo văn bản, danh sách thao tác undo/redo, bộ đệm dãy, hoặc bài toán xử lý đoạn trong đó phải cắt, chuyển và đảo các đoạn con.

## 14. Những lỗi thường gặp

1. **Lưu chỉ số cố định trong từng nút.** Chèn ở đầu dãy sẽ buộc cập nhật nhiều chỉ số; implicit treap suy ra vị trí từ `size`.
2. **Nhầm implicit treap với BST theo giá trị phần tử.** Nhánh trái/phải được xác định bằng thứ hạng inorder, không bằng `value`.
3. **Dùng sai quy ước split.** `split(root,k)` phải trả đúng k phần tử đầu ở cây trái.
4. **Merge hai dãy theo thứ tự ngược.** `merge(left,right)` luôn nối toàn bộ left trước right.
5. **Quên cập nhật size sau thay đổi con.** `at`, split và mọi thao tác theo vị trí sẽ sai.
6. **Quên cập nhật aggregate trong pull.** Truy vấn tổng hoặc min/max sẽ dùng dữ liệu cũ.
7. **Không push lazy reversal trước khi đi xuống.** Split/merge có thể nhìn thấy thứ tự con chưa được truyền đúng.
8. **Đảo hai con nhưng không bật cờ rev.** Các cây con sẽ không được đảo đệ quy.
9. **Push rev nhưng không xóa cờ tại nút cha.** Tag có thể bị áp dụng lặp lại.
10. **Cho rằng tổng thay đổi khi đảo đoạn.** Tổng giữ nguyên, nhưng aggregate phụ thuộc thứ tự có thể phải đổi.
11. **Nhầm đoạn đóng `[l,r]` với đoạn nửa mở `[l,r)`.** Code trong bài dùng nửa mở, độ dài bằng `r-l`.
12. **Không xử lý đoạn rỗng.** Với `[l,l)`, split/merge phải trả lại dãy nguyên vẹn và tổng bằng 0.
13. **Không xử lý chèn cuối dãy.** `insert(n,x)` là vị trí hợp lệ.
14. **Không xử lý priority trùng.** Cần thứ tự tổng hoặc quy tắc tie-break để heap nhất quán.
15. **Coi expected O(log n) là worst-case O(log n).** Treap có thể suy biến và thao tác tốn O(n).
16. **Dùng đệ quy mà không xét chiều cao xấu nhất.** Với dữ liệu lớn hoặc yêu cầu độ tin cậy nghiêm ngặt, cần cân nhắc stack tường minh hay cấu trúc cân bằng có bảo đảm.

## 15. Tự kiểm tra

**Câu 1.** Implicit treap biểu diễn thứ tự dãy bằng cách nào?

**Đáp án:** Thứ tự duyệt inorder của cây chính là thứ tự phần tử trong dãy.

**Câu 2.** Vì sao không cần lưu index cố định trong mỗi nút?

**Đáp án:** Vị trí được suy ra từ số nút ở cây con trái và các kích thước cây con trên đường đi.

**Câu 3.** Trường `size` được tính như thế nào?

**Đáp án:** `1 + size(left) + size(right)`, với cây rỗng có size 0.

**Câu 4.** `at(k)` quyết định đi trái hay phải dựa trên điều gì?

**Đáp án:** So sánh k với `size(left)`; nếu đi phải thì trừ `size(left)+1`.

**Câu 5.** `split(root,k)` trả về dãy nào ở cây trái?

**Đáp án:** Đúng k phần tử đầu tiên của dãy ban đầu.

**Câu 6.** `merge(left,right)` có ý nghĩa gì?

**Đáp án:** Nối toàn bộ dãy biểu diễn bởi left trước toàn bộ dãy biểu diễn bởi right.

**Câu 7.** Vì sao merge không cần so sánh giá trị phần tử?

**Đáp án:** Thứ tự dãy đã được quyết định bởi vị trí của hai đoạn; merge chỉ chọn root theo priority để giữ invariant heap.

**Câu 8.** Chèn phần tử tại vị trí k được thực hiện bằng những bước nào?

**Đáp án:** Split tại k, tạo nút mới, merge cây trái với nút mới rồi merge kết quả với cây phải.

**Câu 9.** Xóa phần tử tại vị trí k được thực hiện ra sao?

**Đáp án:** Split tại k, split phần còn lại tại 1 để cô lập nút cần xóa, rồi merge hai phần còn lại.

**Câu 10.** Lazy reversal lưu thông tin gì?

**Đáp án:** Cờ cho biết cây con cần đảo thứ tự; khi áp dụng, hoán đổi hai con và đánh dấu để truyền việc đảo xuống dưới.

**Câu 11.** Vì sao cần push trước split hoặc merge?

**Đáp án:** Để thứ tự của hai cây con phản ánh đúng phép đảo đang treo trước khi thuật toán đi sâu và thay liên kết.

**Câu 12.** Vì sao aggregate tổng không đổi khi đảo?

**Đáp án:** Phép cộng giao hoán nên thứ tự các phần tử không ảnh hưởng tổng.

**Câu 13.** Với đoạn nửa mở `[l,r)`, độ dài đoạn là bao nhiêu?

**Đáp án:** `r-l`; đoạn rỗng khi `l == r`.

**Câu 14.** Chi phí kỳ vọng và worst-case của split/merge là gì?

**Đáp án:** O(log n) kỳ vọng theo priority ngẫu nhiên, O(n) worst-case theo chiều cao cây.

**Câu 15.** Vì sao có thể dựng Cartesian tree từ một dãy và priority trong O(n)?

**Đáp án:** Mỗi nút được push và pop tối đa một lần trong stack đơn điệu; tính metadata hậu tố cũng duyệt mỗi nút một lần.

## Ghi nhớ

- Implicit treap dùng inorder để biểu diễn thứ tự dãy; vị trí được suy ra từ `size(left)`.
- `size = 1 + size(left) + size(right)` là metadata cốt lõi cho truy vấn theo vị trí.
- `split(root,k)` tách đúng k phần tử đầu; `merge(left,right)` nối hai dãy theo thứ tự.
- Chèn và xóa được xây dựng từ split/merge, không phải dịch chuyển cả đoạn phần tử.
- Lazy reversal đảo một đoạn bằng hai lần split, một lần bật cờ và các lần merge.
- Aggregate như tổng được duy trì trong `pull`; phép đảo không đổi tổng nhưng có thể đổi aggregate nhạy với thứ tự.
- Cartesian stack dựng treap từ dãy có sẵn trong O(n).
- Với priority ngẫu nhiên, thao tác theo vị trí và đoạn có O(log n) kỳ vọng, nhưng O(n) worst-case.
