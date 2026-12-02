# Ngẫu nhiên hóa hình dạng cấu trúc thay vì chỉ ngẫu nhiên hóa dữ liệu vào

Trong chương **Cấu trúc ngẫu nhiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta tìm hiểu cách dùng ngẫu nhiên để điều khiển hình dạng bên trong của cấu trúc dữ liệu. Mục tiêu là tránh trường hợp thứ tự dữ liệu đầu vào khiến một cấu trúc vốn được kỳ vọng nhanh lại trở nên suy biến.

Một ví dụ quen thuộc là cây tìm kiếm nhị phân (BST). Nếu lần lượt chèn các khóa đã sắp tăng dần, cây có thể biến thành một danh sách liên kết: tìm kiếm và cập nhật đều có thể tốn O(n). Xáo trộn thứ tự đầu vào trước khi xây cây giúp cây có hình dạng ngẫu nhiên trong một lần xây dựng, nhưng không giải quyết trọn vẹn các cập nhật phát sinh sau đó.

**Treap** ngẫu nhiên hóa trực tiếp cấu trúc: mỗi khóa có một priority ngẫu nhiên độc lập. Cây đồng thời tuân theo:

- Thứ tự BST theo khóa: khóa ở cây con trái nhỏ hơn nút, khóa ở cây con phải lớn hơn nút.
- Thứ tự heap theo priority: priority của cha được ưu tiên hơn priority của con.

Với các priority phân biệt, tập cặp (khóa, priority) xác định duy nhất một treap, bất kể ta dựng cây bằng thứ tự chèn nào. Nếu priority là các giá trị ngẫu nhiên độc lập, hình dạng cây có tính chất của một BST ngẫu nhiên: chiều cao và các thao tác có chi phí kỳ vọng O(log n). Tuy nhiên, worst-case vẫn là O(n); ngẫu nhiên hóa đem lại bảo đảm theo xác suất, không biến cây thành cấu trúc cân bằng tuyệt đối.

Bài học phân biệt ngẫu nhiên hóa đầu vào với ngẫu nhiên hóa hình dạng, xây dựng invariant của treap, cài đặt split/merge/insert/delete và truy vấn phần tử theo thứ hạng, rồi xem skip list như một cấu trúc khác cũng ngẫu nhiên hóa hình dạng.

Trong bức tranh cấu trúc dữ liệu rộng hơn, mảng và danh sách liên kết lưu phần tử; stack và queue quy định thứ tự truy cập; bảng băm tra cứu theo khóa; cây và heap tổ chức dữ liệu phân cấp hoặc theo độ ưu tiên; đồ thị biểu diễn quan hệ giữa các đỉnh. Treap và skip list là những cách duy trì thứ tự khóa bằng hình dạng được chọn ngẫu nhiên.

## 1. Vấn đề: đầu vào có thể làm cây suy biến

BST lưu khóa theo thứ tự:

- Mọi khóa trong cây con trái nhỏ hơn khóa tại nút.
- Mọi khóa trong cây con phải lớn hơn khóa tại nút.

Khi các khóa được chèn theo thứ tự thuận lợi, cây có thể thấp:

~~~text
Chèn: 4, 2, 6, 1, 3, 5, 7

          4
        /   \
       2     6
      / \   / \
     1   3 5   7
~~~

Nhưng nếu chèn khóa theo thứ tự tăng dần:

~~~text
Chèn: 1, 2, 3, 4, 5, 6, 7

1
 \
  2
   \
    3
     \
      4
       \
        5
         \
          6
           \
            7
~~~

Cây trở thành một đường thẳng. Tìm kiếm khóa lớn nhất phải đi qua gần như mọi nút.

Với `n` nút:

| Trạng thái cây | Chiều cao | Tìm kiếm |
|---|---:|---:|
| Cây cân bằng | O(log n) | O(log n) |
| Cây suy biến thành đường thẳng | O(n) | O(n) |

Một BST thông thường không tự bảo đảm chiều cao. Hiệu năng của nó phụ thuộc vào hình dạng được tạo ra bởi thứ tự chèn.

## 2. Xáo trộn đầu vào và ngẫu nhiên hóa cấu trúc là hai cách khác nhau

Một cách giảm nguy cơ BST suy biến là xáo trộn danh sách khóa trước khi chèn.

### 2.1. Randomize input: xáo trộn thứ tự chèn

Giả sử tập khóa cố định là `{1,2,3,4,5,6,7}`. Ta xáo trộn thành một hoán vị ngẫu nhiên rồi chèn lần lượt vào BST thường.

Nếu hoán vị là ngẫu nhiên đều, mỗi khóa có cơ hội xuất hiện ở các vị trí khác nhau. Cây tạo ra có phân phối giống BST được xây từ thứ tự ngẫu nhiên, nên chiều cao kỳ vọng là O(log n).

Nhưng cách này có giới hạn:

- Nó chủ yếu giúp giai đoạn xây dựng ban đầu.
- Các khóa được thêm sau đó không tự động được xáo trộn với những khóa cũ.
- Nếu thứ tự cập nhật tương lai có tính đối kháng, cây có thể tiếp tục lệch.
- Muốn xây lại bằng cách xáo trộn, ta phải thu thập và dựng lại toàn bộ cây.

Xáo trộn đầu vào là kỹ thuật ngẫu nhiên hóa **thứ tự dữ liệu đi vào thuật toán**.

### 2.2. Randomize structure: gắn ngẫu nhiên vào mỗi nút

Một cấu trúc ngẫu nhiên có thể tự đưa ra quyết định ngẫu nhiên khi tạo hoặc cập nhật nút:

- Treap gán priority ngẫu nhiên cho mỗi khóa và dùng nó để quyết định nút nào nằm cao hơn.
- Skip list chọn chiều cao ngẫu nhiên cho mỗi nút, từ đó quyết định nút xuất hiện ở những tầng nào.
- Một số heap hợp nhất ngẫu nhiên chọn nhánh hoặc thứ tự hợp nhất bằng phép tung đồng xu.

Ngẫu nhiên trở thành một phần của trạng thái cấu trúc. Khi chèn hoặc xóa, các invariant được duy trì bằng những quyết định đó.

### 2.3. So sánh trực tiếp

| Tiêu chí | BST sau khi xáo trộn đầu vào | Treap ngẫu nhiên hóa hình dạng |
|---|---|---|
| Quyết định ngẫu nhiên | Hoán vị khóa trước khi dựng | Priority gắn với từng nút |
| Hình dạng sau khi xây | Ngẫu nhiên nếu thứ tự chèn ngẫu nhiên | Được quyết định bởi tập cặp khóa-priority |
| Thêm khóa về sau | Chèn vào BST theo quy tắc thường | Gán priority mới và khôi phục invariant |
| Phụ thuộc thứ tự chèn | Có | Phân phối hình dạng không phụ thuộc thứ tự chèn nếu priority được lấy độc lập; với cùng cặp khóa-priority, hình dạng cuối cùng là duy nhất |
| Chi phí | Dựng O(n log n) kỳ vọng sau khi xáo trộn | Thao tác O(log n) kỳ vọng |
| Worst-case | O(n) | O(n) |

Cả hai cách đều có thể tạo cây cao trong một trường hợp cụ thể. Khác biệt là treap giữ cơ chế ngẫu nhiên trong suốt vòng đời cập nhật của cấu trúc.

## 3. Treap: kết hợp BST và heap

Tên **treap** ghép từ *tree* và *heap*. Mỗi nút lưu ít nhất:

- `key`: khóa dùng để sắp thứ tự BST.
- `priority`: giá trị ngẫu nhiên dùng để sắp thứ tự heap.
- `left`, `right`: hai con.
- `size`: số nút trong cây con gốc tại nút hiện tại, nếu cần truy vấn thứ hạng.

Ta dùng **min-heap priority**: priority nhỏ hơn được đặt cao hơn.

### 3.1. Hai invariant

**Invariant BST**

Với mỗi nút `x`:

\[
key(y)<key(x)\quad \forall y\in left(x)
\]

\[
key(z)>key(x)\quad \forall z\in right(x)
\]

**Invariant heap**

Với mỗi nút cha `x` và con `c`:

\[
priority(x)\le priority(c)
\]

Để so sánh luôn xác định ngay cả khi hai số priority ngẫu nhiên trùng nhau, implementation dùng cặp `(priority, key)` làm thứ tự ưu tiên tổng. Khóa là duy nhất nên cặp này không trùng.

### 3.2. Ví dụ một treap hợp lệ

Giả sử các nút có cặp khóa-priority:

| Key | Priority |
|---:|---:|
| 10 | 3 |
| 20 | 8 |
| 25 | 5 |
| 30 | 12 |
| 40 | 15 |

Một treap thỏa cả hai invariant có dạng:

~~~text
             (10, p=3)
                   \
                 (25, p=5)
                /        \
          (20, p=8)    (30, p=12)
                            \
                           (40, p=15)
~~~

Duyệt inorder cho kết quả khóa tăng dần: 10, 20, 25, 30, 40. Đồng thời priority tăng dần từ cha xuống con. Nút 25 nằm trên 20 vì priority 5 được ưu tiên hơn priority 8, dù 20 nhỏ hơn 25 theo thứ tự khóa.

### 3.3. Vì sao priority ngẫu nhiên tạo cây có kỳ vọng cân bằng?

Giả sử mỗi khóa có một priority độc lập, lấy từ cùng một phân phối liên tục. Khi đó thứ tự tương đối của các priority là một hoán vị ngẫu nhiên đều.

Đây là mô hình phân tích lý thuyết. Code minh họa dùng số nguyên ngẫu nhiên 64 bit; miền hữu hạn có thể tạo va chạm, nên cặp `(priority, key)` được dùng để thiết lập thứ tự tổng ổn định.

Trong treap:

- Nút có priority nhỏ nhất trong một đoạn khóa trở thành root của đoạn đó.
- Những khóa nhỏ hơn root nằm trong cây con trái.
- Những khóa lớn hơn root nằm trong cây con phải.
- Quy tắc tiếp tục đệ quy trên hai đoạn con.

Đây chính là cách một BST được tạo bởi hoán vị chèn ngẫu nhiên chọn root và chia các đoạn khóa. Vì vậy treap với priority độc lập có phân phối hình dạng như random BST.

Kết quả:

- Chiều cao kỳ vọng O(log n).
- Tìm kiếm, chèn và xóa có thời gian kỳ vọng O(log n).
- Trường hợp xấu nhất vẫn có chiều cao n-1 và thao tác O(n).

Đây là kỳ vọng theo phép chọn priority. Nó không phải cận worst-case cho mọi seed.

## 4. Hình dạng được xác định bởi các cặp khóa-priority

Một tính chất quan trọng của treap: nếu mọi khóa phân biệt và mọi priority được cố định, treap hợp lệ là duy nhất.

Có thể hiểu treap là **Cartesian tree** của các cặp:

- Thứ tự inorder là thứ tự tăng dần của `key`.
- Thứ tự heap là thứ tự tăng dần của `priority`.

Do hai thứ tự này cùng xác định một cây Cartesian duy nhất, mọi cách chèn cùng một tập cặp khóa-priority sẽ tạo cùng hình dạng cuối cùng, nếu thuật toán duy trì đúng hai invariant.

Lưu ý sự khác nhau giữa hai phát biểu:

1. **Cố định cặp (key, priority):** kết quả cuối cùng không phụ thuộc thứ tự chèn.
2. **Chỉ cố định seed của bộ sinh số ngẫu nhiên rồi chèn theo các thứ tự khác nhau:** nếu mỗi lần chèn lấy priority kế tiếp từ RNG, khóa nào nhận priority nào có thể thay đổi theo thứ tự chèn. Phân phối hình dạng vẫn là phân phối ngẫu nhiên mong muốn, nhưng cây cụ thể không nhất thiết giống nhau.

Nếu ứng dụng cần cùng một khóa luôn nhận cùng priority trong nhiều lần dựng, cần một hàm priority giả ngẫu nhiên ổn định theo khóa và seed, hoặc lưu mapping priority riêng. Không nên nhầm khả năng tái lập của RNG tuần tự với tính độc lập thứ tự chèn của treap.

## 5. Các thao tác của treap

Ta có thể duy trì treap bằng hai phép toán nền tảng:

- `split(root, key)`: tách cây thành các khóa nhỏ hơn `key` và các khóa lớn hơn hoặc bằng `key`.
- `merge(left, right)`: hợp nhất hai cây khi mọi khóa trong `left` nhỏ hơn mọi khóa trong `right`.

Cả hai thao tác đều chọn lại root dựa trên invariant BST và heap.

### 5.1. Split

`split(root, key)` trả về `(left, right)`:

- `left` chứa mọi khóa `< key`.
- `right` chứa mọi khóa `>= key`.

Nếu khóa tại root nhỏ hơn `key`, root thuộc cây trái; ta tách tiếp cây con phải. Nếu không, root thuộc cây phải; ta tách tiếp cây con trái.

~~~text
split(T, key=25)

Cây ban đầu T
       |
       +----> left: mọi key < 25
       |
       +----> right: mọi key >= 25
~~~

Sau khi thay đổi con, phải cập nhật `size` của nút để invariant kích thước cây con luôn đúng.

### 5.2. Merge

`merge(left, right)` yêu cầu mọi khóa trong `left` nhỏ hơn mọi khóa trong `right`.

- Nếu một cây rỗng, trả cây còn lại.
- Nếu root trái có priority được ưu tiên hơn, root trái là root kết quả; hợp nhất cây con phải của nó với `right`.
- Nếu root phải được ưu tiên hơn, root phải là root kết quả; hợp nhất `left` với cây con trái của nó.

Vì ta luôn chọn root có priority tốt hơn, invariant heap được bảo toàn. Vì mọi khóa trái nhỏ hơn mọi khóa phải, invariant BST cũng được bảo toàn.

### 5.3. Insert

Để chèn khóa mới:

1. Tìm khóa trước; nếu đã tồn tại, cập nhật value theo chính sách của API.
2. Tạo nút mới với priority ngẫu nhiên.
3. `split(root, key)` thành cây khóa nhỏ hơn và lớn hơn.
4. `merge(left, new_node)`.
5. `merge(result, right)`.

Với khóa duy nhất, nút mới nằm đúng giữa hai phần theo thứ tự BST; merge đặt nó vào vị trí phù hợp theo priority.

### 5.4. Delete

Để xóa khóa:

1. Tìm nút có khóa cần xóa.
2. Tại vị trí nút đó, hợp nhất cây con trái và phải bằng `merge`.
3. Nối cây kết quả vào vị trí cũ của nút.

Vì mọi khóa trái nhỏ hơn khóa bị xóa và mọi khóa phải lớn hơn nó, tiền điều kiện của `merge(left,right)` được thỏa.

### 5.5. Search

Tìm kiếm giống BST thông thường, chỉ so sánh khóa:

- Nhỏ hơn: đi trái.
- Lớn hơn: đi phải.
- Bằng: tìm thấy.

Priority không tham gia vào truy vấn tìm kiếm. Nó chỉ điều khiển hình dạng cây qua insert/delete.

## 6. Cài đặt Treap bằng Python

Implementation sau dùng:

- Khóa số nguyên duy nhất.
- `random.Random(seed)` để có thể tái lập chuỗi priority khi kiểm thử.
- Min-heap priority.
- Cặp `(priority, key)` để xử lý trường hợp priority trùng.
- `size` tại mỗi nút để hỗ trợ `kth(k)` theo thứ tự tăng dần, với `k` bắt đầu từ 0.

Mã dùng kiểu hợp nhất `A | B` và `dataclass(slots=True)`, cần Python 3.10 trở lên.

~~~python
from __future__ import annotations

from dataclasses import dataclass
import random


@dataclass(slots=True)
class TreapNode:
    key: int
    value: object
    priority: int
    left: TreapNode | None = None
    right: TreapNode | None = None
    size: int = 1


class Treap:
    def __init__(self, seed=None):
        self.root: TreapNode | None = None
        self.rng = random.Random(seed)

    @staticmethod
    def _check_key(key):
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("key phải là số nguyên")

    @staticmethod
    def _size(node):
        return 0 if node is None else node.size

    @classmethod
    def _pull(cls, node):
        if node is not None:
            node.size = (
                1
                + cls._size(node.left)
                + cls._size(node.right)
            )

    @staticmethod
    def _priority_order(node):
        # Min-heap: priority nhỏ hơn nằm cao hơn.
        # key duy nhất là tie-breaker nếu priority bị trùng.
        return (node.priority, node.key)

    @classmethod
    def _above(cls, first, second):
        return (
            cls._priority_order(first)
            < cls._priority_order(second)
        )

    @classmethod
    def _split(cls, root, key):
        """Trả (left, right): left.key < key <= right.key."""
        if root is None:
            return None, None

        if root.key < key:
            root.right, right = cls._split(root.right, key)
            cls._pull(root)
            return root, right

        left, root.left = cls._split(root.left, key)
        cls._pull(root)
        return left, root

    @classmethod
    def _merge(cls, left, right):
        """Hợp nhất khi mọi key bên trái nhỏ hơn mọi key bên phải."""
        if left is None:
            return right
        if right is None:
            return left

        if cls._above(left, right):
            left.right = cls._merge(left.right, right)
            cls._pull(left)
            return left

        right.left = cls._merge(left, right.left)
        cls._pull(right)
        return right

    def _find_node(self, key):
        node = self.root

        while node is not None:
            if key < node.key:
                node = node.left
            elif key > node.key:
                node = node.right
            else:
                return node

        return None

    def contains(self, key):
        self._check_key(key)
        return self._find_node(key) is not None

    def get(self, key):
        self._check_key(key)
        node = self._find_node(key)
        if node is None:
            raise KeyError(key)
        return node.value

    def insert(self, key, value):
        """Thêm key mới; nếu đã có thì cập nhật value.

        Trả True nếu thêm nút mới, False nếu cập nhật nút cũ.
        """
        self._check_key(key)
        existing = self._find_node(key)

        if existing is not None:
            existing.value = value
            return False

        new_node = TreapNode(
            key=key,
            value=value,
            priority=self.rng.getrandbits(64),
        )

        left, right = self._split(self.root, key)
        self.root = self._merge(
            self._merge(left, new_node),
            right,
        )
        return True

    @classmethod
    def _delete(cls, root, key):
        if root is None:
            return None, False

        if key < root.key:
            root.left, removed = cls._delete(root.left, key)
            cls._pull(root)
            return root, removed

        if key > root.key:
            root.right, removed = cls._delete(root.right, key)
            cls._pull(root)
            return root, removed

        # Đã tìm đúng nút: nối hai cây con lại với nhau.
        return cls._merge(root.left, root.right), True

    def delete(self, key):
        self._check_key(key)
        self.root, removed = self._delete(self.root, key)
        return removed

    def kth(self, k):
        """Lấy phần tử có thứ hạng k (0-based) theo key tăng dần."""
        if not isinstance(k, int) or isinstance(k, bool):
            raise TypeError("k phải là số nguyên")
        if k < 0 or k >= self._size(self.root):
            raise IndexError("Thứ hạng nằm ngoài phạm vi")

        node = self.root

        while node is not None:
            left_size = self._size(node.left)

            if k < left_size:
                node = node.left
            elif k == left_size:
                return node.key, node.value
            else:
                k -= left_size + 1
                node = node.right

        raise RuntimeError("Invariant size của treap bị phá vỡ")

    def items(self):
        """Duyệt inorder, trả các cặp theo key tăng dần."""
        result = []
        stack = []
        node = self.root

        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left

            node = stack.pop()
            result.append((node.key, node.value))
            node = node.right

        return result

    def __len__(self):
        return self._size(self.root)

    def validate(self):
        """Kiểm tra BST, heap priority, size và node không bị dùng lặp."""
        seen = set()

        def walk(node, lower, upper, parent_order):
            if node is None:
                return True, 0

            identity = id(node)
            if identity in seen:
                return False, 0
            seen.add(identity)

            if lower is not None and node.key <= lower:
                return False, 0
            if upper is not None and node.key >= upper:
                return False, 0

            order = self._priority_order(node)
            if parent_order is not None and parent_order > order:
                return False, 0

            left_ok, left_size = walk(
                node.left, lower, node.key, order
            )
            if not left_ok:
                return False, 0

            right_ok, right_size = walk(
                node.right, node.key, upper, order
            )
            if not right_ok:
                return False, 0

            expected_size = 1 + left_size + right_size
            if node.size != expected_size:
                return False, 0

            return True, expected_size

        valid, counted = walk(self.root, None, None, None)
        return valid and counted == len(self)
~~~

## 7. Ví dụ thao tác và kiểm tra invariant

~~~python
tree = Treap(seed=2026)

for key, value in [
    (40, "forty"),
    (10, "ten"),
    (70, "seventy"),
    (20, "twenty"),
    (60, "sixty"),
    (30, "thirty"),
    (50, "fifty"),
]:
    assert tree.insert(key, value)

assert tree.validate()
assert len(tree) == 7

# Search theo key.
assert tree.contains(30)
assert tree.get(30) == "thirty"
assert not tree.contains(99)

# Inorder luôn trả key tăng dần dù hình dạng cây ngẫu nhiên.
assert [key for key, _ in tree.items()] == [
    10, 20, 30, 40, 50, 60, 70
]

# kth dùng size của cây con.
assert tree.kth(0) == (10, "ten")
assert tree.kth(3) == (40, "forty")
assert tree.kth(6) == (70, "seventy")

# Chèn khóa trùng chỉ cập nhật value, không tạo node thứ hai.
assert not tree.insert(30, "THIRTY")
assert tree.get(30) == "THIRTY"
assert len(tree) == 7
assert tree.validate()

# Xóa khóa có thật và khóa không tồn tại.
assert tree.delete(40)
assert not tree.delete(99)
assert tree.validate()
assert len(tree) == 6

assert [key for key, _ in tree.items()] == [
    10, 20, 30, 50, 60, 70
]
~~~

`validate()` kiểm tra ba invariant quan trọng:

- Thứ tự BST nghiêm ngặt.
- Thứ tự min-heap của cặp `(priority, key)`.
- `size = 1 + size(left) + size(right)` tại mọi nút.

Hàm cũng phát hiện một node object bị nối vào nhiều vị trí. Validator duyệt toàn cây, tốn O(n); chỉ dùng trong kiểm thử hoặc debug.

## 8. Ngẫu nhiên hóa priority và tính độc lập thứ tự chèn

### 8.1. Priority phải độc lập với khóa

Nếu gán priority theo chính khóa, ví dụ `priority = key`, thì các priority không còn ngẫu nhiên độc lập. Khóa tăng dần có thể tạo cấu trúc lệch có hệ thống.

Ta cần một nguồn ngẫu nhiên tách biệt với thứ tự khóa. Trong ví dụ Python, `random.Random(seed).getrandbits(64)` tạo priority giả ngẫu nhiên 64 bit.

### 8.2. Priority trùng nhau

Priority được lấy trong miền hữu hạn nên về lý thuyết có thể trùng. Nếu chỉ so sánh priority, thứ tự heap có thể không xác định khi hai priority bằng nhau.

Implementation dùng `(priority, key)` làm thứ tự tổng. Vì key duy nhất, hai cặp không trùng. Việc hòa priority được xử lý nhất quán; với miền 64 bit, xác suất va chạm nhỏ nhưng không cần dựa vào giả định xác suất bằng 0 để giữ invariant.

### 8.3. Tái lập kết quả bằng seed

Dùng seed cố định giúp tái tạo cùng chuỗi priority khi chạy lại với cùng thứ tự chèn. Điều này hữu ích cho:

- Kiểm thử có thể lặp lại.
- Tái tạo lỗi.
- So sánh hai cách triển khai.
- Minh họa một hình dạng treap cụ thể.

Seed cố định không làm priority trở thành ngẫu nhiên mới ở mỗi lần chạy; nó chỉ làm chuỗi giả ngẫu nhiên có thể tái lập.

### 8.4. Randomness không phải bảo mật

`random.Random` phù hợp cho cấu trúc dữ liệu trong bài học và nhiều workload thông thường, nhưng không phải bộ sinh số ngẫu nhiên mật mã. Nếu cấu trúc được công khai cho người dùng đối kháng và priority có thể bị suy đoán, họ có thể tìm cách tạo workload bất lợi.

Khi cần chống dự đoán, dùng nguồn ngẫu nhiên mật mã như `secrets.randbits()` hoặc hàm giả ngẫu nhiên mật mã có khóa bí mật; `random.Random` với seed bí mật vẫn không phải bộ sinh mật mã. Dù vậy, treap vẫn có worst-case O(n); nếu hệ thống cần bảo đảm worst-case, cây cân bằng xác định như AVL hoặc red-black tree phù hợp hơn.

## 9. Skip list: một cách ngẫu nhiên hóa hình dạng khác

Treap không phải cấu trúc duy nhất đưa ngẫu nhiên vào hình dạng. **Skip list** tổ chức các nút theo nhiều tầng:

- Tầng 0 chứa mọi khóa theo thứ tự tăng dần.
- Một nút có thể xuất hiện ở tầng cao hơn.
- Chiều cao của nút được chọn ngẫu nhiên, thường theo phân phối hình học.
- Khi tìm kiếm, ta đi ngang ở tầng hiện tại cho tới khi bước tiếp theo vượt khóa cần tìm, rồi đi xuống tầng thấp hơn.

Ví dụ minh họa:

~~~text
Level 2:  HEAD --------------------> 30 --------> NIL
Level 1:  HEAD ------> 10 ---------> 30 --------> 50 --> NIL
Level 0:  HEAD --> 5 -> 10 -> 20 -> 30 -> 40 -> 50 --> NIL
~~~

Các nút xuất hiện ở tầng cao đóng vai trò đường tắt. Chiều cao ngẫu nhiên giúp số bước tìm kiếm kỳ vọng là O(log n). Với xác suất nâng tầng cố định như 1/2, số tầng kỳ vọng tăng theo O(log n), và bộ nhớ kỳ vọng là O(n).

| Tiêu chí | Treap | Skip list |
|---|---|---|
| Cách ngẫu nhiên hóa | Priority ngẫu nhiên quyết định cha-con | Chiều cao ngẫu nhiên quyết định tầng |
| Thứ tự dữ liệu | BST theo key | Danh sách có thứ tự ở mỗi tầng |
| Tìm kiếm kỳ vọng | O(log n) | O(log n) |
| Chèn/xóa kỳ vọng | O(log n) | O(log n) |
| Worst-case | O(n) | O(n) |
| Metadata chính | Priority và con trái/phải | Chiều cao và các con trỏ tầng |
| Truy vấn thứ hạng | Thuận tiện khi lưu subtree size | Cần lưu thêm span/độ dài liên kết |

Skip list ngẫu nhiên hóa số tầng của mỗi nút, còn treap ngẫu nhiên hóa thứ tự ưu tiên để quyết định cấu trúc cây.

## 10. Kỳ vọng, worst-case và mô hình đối thủ

Khi nói một thao tác có thời gian kỳ vọng O(log n), ta đang lấy kỳ vọng theo các quyết định ngẫu nhiên của cấu trúc.

Điều đó khác với ba khái niệm:

- **Worst-case:** chi phí lớn nhất trên mọi hình dạng có thể xảy ra.
- **Expected:** trung bình theo phân phối ngẫu nhiên được giả định.
- **Amortized:** trung bình chi phí trên một chuỗi thao tác, không nhất thiết dùng xác suất.

Với treap dùng priority ngẫu nhiên độc lập:

| Thao tác | Expected | Worst-case |
|---|---:|---:|
| Search | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| `kth` khi lưu subtree size | O(log n) | O(n) |
| Bộ nhớ | O(n) | O(n) |

Một dãy priority có thể tình cờ tăng hoặc giảm theo thứ tự khóa, khiến treap gần như một đường thẳng. Xác suất hình dạng xấu rất thấp với priority ngẫu nhiên đủ tốt, nhưng không bằng 0.

Nếu một đối thủ có thể quan sát priority và chọn khóa hoặc thao tác thích nghi theo trạng thái cây, giả định độc lập giữa đầu vào và ngẫu nhiên có thể không còn phù hợp. Không nên quảng bá cận kỳ vọng như bảo đảm chống mọi đối thủ.

## 11. Chọn cấu trúc nào?

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Cần bảo đảm worst-case O(log n) | AVL tree hoặc red-black tree |
| Muốn BST đơn giản với chiều cao kỳ vọng thấp | Treap |
| Muốn cấu trúc dạng danh sách nhiều tầng | Skip list |
| Dữ liệu tĩnh, có thể xáo trộn trước khi xây BST | BST từ thứ tự chèn ngẫu nhiên |
| Cần tìm kiếm theo khóa chính xác với trung bình tốt | Hash table |
| Cần truy vấn min/max hoặc lấy phần tử ưu tiên | Heap |
| Cần truy vấn đoạn trên mảng | Fenwick tree, segment tree hoặc phân rã khối tùy workload |

Treap là lựa chọn hữu ích khi cần thứ tự có thể duyệt, truy vấn predecessor/successor hoặc thống kê thứ hạng, đồng thời muốn cách triển khai ngắn hơn cây cân bằng xác định.

Nếu hệ thống cần giới hạn độ trễ nghiêm ngặt và không chấp nhận một lần thao tác O(n), treap thuần không đủ bảo đảm. Khi đó nên chọn cấu trúc có invariant cân bằng xác định.

## 12. Những lỗi thường gặp

1. **Chỉ xáo trộn đầu vào một lần rồi cho rằng mọi cập nhật tương lai cũng ngẫu nhiên.** BST thường vẫn có thể lệch sau các lần chèn tiếp theo.
2. **Gán priority có quan hệ trực tiếp với key.** Priority phải độc lập với thứ tự khóa để tạo phân phối hình dạng mong muốn.
3. **Chỉ duy trì invariant BST mà quên invariant heap.** Treap cần đồng thời thỏa cả hai.
4. **Dùng max-heap ở một thao tác và min-heap ở thao tác khác.** Phải nhất quán quy ước priority.
5. **Merge hai cây không thỏa điều kiện mọi khóa trái nhỏ hơn mọi khóa phải.** Điều này phá invariant BST.
6. **Không cập nhật subtree size sau split/merge/insert/delete.** Kết quả `kth` sẽ sai.
7. **Tạo node mới khi khóa đã tồn tại mà không định nghĩa chính sách duplicate.** Cần cập nhật value, lưu count hoặc dùng khóa ghép.
8. **Cho rằng priority ngẫu nhiên không thể trùng.** Miền priority hữu hạn luôn có khả năng va chạm; cần tie-breaker.
9. **Nhầm expected O(log n) với worst-case O(log n).** Treap vẫn có worst-case O(n).
10. **Cho rằng cùng seed luôn cho cùng cây bất kể thứ tự chèn.** RNG tuần tự gán priority theo thứ tự gọi; muốn cùng cặp key-priority phải cố định mapping priority theo key.
11. **Dùng RNG không phù hợp với mô hình đối thủ.** RNG giả ngẫu nhiên thông thường không phải nguồn mật mã.
12. **Quên điều kiện của split.** Kết quả trái phải chứa đúng các khóa `< key` và `>= key`.
13. **Quên điều kiện của merge.** Mọi khóa ở cây trái phải nhỏ hơn mọi khóa ở cây phải.
14. **Dùng đệ quy mà bỏ qua trường hợp cây suy biến.** Dù kỳ vọng chiều cao log n, độ sâu đệ quy worst-case vẫn O(n).
15. **Chọn treap khi cần bảo đảm worst-case nghiêm ngặt.** AVL hoặc red-black tree phù hợp hơn cho yêu cầu đó.

## 13. Tự kiểm tra

**Câu 1.** Vì sao BST thường có thể suy biến?

**Đáp án:** Vì hình dạng phụ thuộc thứ tự chèn; chèn khóa đã sắp thứ tự có thể tạo cây thành một đường thẳng.

**Câu 2.** Xáo trộn đầu vào làm ngẫu nhiên hóa điều gì?

**Đáp án:** Thứ tự các khóa được chèn trong giai đoạn dựng cây.

**Câu 3.** Treap ngẫu nhiên hóa điều gì?

**Đáp án:** Priority của từng khóa; thứ tự heap theo priority quyết định hình dạng cha-con.

**Câu 4.** Hai invariant của treap là gì?

**Đáp án:** Thứ tự BST theo key và thứ tự heap theo priority.

**Câu 5.** Vì sao priority độc lập tạo hình dạng có phân phối như BST ngẫu nhiên?

**Đáp án:** Thứ tự tương đối của priority là hoán vị ngẫu nhiên; nút priority nhỏ nhất trong một đoạn khóa trở thành root của đoạn đó, giống root được chọn từ thứ tự chèn ngẫu nhiên.

**Câu 6.** Với tập cặp key-priority cố định, hình dạng treap có phụ thuộc thứ tự chèn không?

**Đáp án:** Không. Hai thứ tự inorder theo key và heap theo priority xác định duy nhất Cartesian tree.

**Câu 7.** Nếu mỗi lần insert lấy priority kế tiếp từ RNG, cùng seed có bảo đảm cùng cây cho hai thứ tự chèn khác nhau không?

**Đáp án:** Không. Khóa nào nhận priority nào có thể đổi theo thứ tự gọi RNG; phân phối vẫn là ngẫu nhiên nếu các lần lấy độc lập.

**Câu 8.** `split(root, key)` trả về hai cây có điều kiện gì?

**Đáp án:** Cây trái chứa mọi khóa nhỏ hơn `key`; cây phải chứa mọi khóa lớn hơn hoặc bằng `key`.

**Câu 9.** `merge(left,right)` yêu cầu điều kiện gì?

**Đáp án:** Mọi khóa trong cây trái phải nhỏ hơn mọi khóa trong cây phải.

**Câu 10.** Vì sao delete có thể thay nút bị xóa bằng `merge(left,right)`?

**Đáp án:** Hai cây con thỏa thứ tự khóa trái nhỏ hơn phải; merge chọn root theo priority và giữ cả hai invariant.

**Câu 11.** Vì sao cần subtree size?

**Đáp án:** Để tính số khóa ở cây con trái và đi tới phần tử có thứ hạng k trong O(log n) kỳ vọng.

**Câu 12.** Treap có worst-case O(log n) không?

**Đáp án:** Không. Chiều cao có thể là O(n), dù xác suất hình dạng xấu nhỏ dưới mô hình priority ngẫu nhiên phù hợp.

**Câu 13.** Skip list ngẫu nhiên hóa phần nào của cấu trúc?

**Đáp án:** Chiều cao hoặc số tầng mà mỗi nút xuất hiện.

**Câu 14.** Khi nào nên dùng AVL hoặc red-black tree thay treap?

**Đáp án:** Khi cần bảo đảm worst-case O(log n) và không thể chấp nhận độ trễ tuyến tính trong một trường hợp hiếm.

## Ghi nhớ

- Ngẫu nhiên hóa đầu vào thay đổi thứ tự dữ liệu được đưa vào; ngẫu nhiên hóa cấu trúc gắn quyết định ngẫu nhiên vào từng nút hoặc liên kết.
- Treap duy trì invariant BST theo key và min-heap theo priority.
- Priority ngẫu nhiên độc lập làm hình dạng có phân phối như BST từ hoán vị ngẫu nhiên.
- Với cùng tập cặp key-priority phân biệt, treap là duy nhất và không phụ thuộc thứ tự chèn.
- Split chia theo khóa; merge hợp nhất hai cây có miền khóa tách biệt; insert và delete được xây từ hai phép toán này.
- Subtree size hỗ trợ truy vấn phần tử theo thứ hạng.
- Treap có thao tác O(log n) kỳ vọng nhưng O(n) worst-case; không nhầm kỳ vọng với bảo đảm tuyệt đối.
- Skip list cũng ngẫu nhiên hóa hình dạng, bằng cách chọn chiều cao ngẫu nhiên cho mỗi nút.
- Nếu cần worst-case O(log n), chọn cây cân bằng xác định như AVL hoặc red-black tree.
