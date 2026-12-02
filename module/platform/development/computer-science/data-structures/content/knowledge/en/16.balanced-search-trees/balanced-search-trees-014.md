# Duy trì bộ duyệt và tham chiếu khi quay hoặc tổ chức lại cây

Trong chương **Cây tìm kiếm cân bằng** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, cây AVL, Red–Black Tree và các cấu trúc tìm kiếm cân bằng khác thường phải **quay (rotation)** hoặc tổ chức lại liên kết để giữ chiều cao nhỏ. Những thay đổi này giúp tìm kiếm, chèn và xóa nhanh, nhưng đặt ra một câu hỏi quan trọng cho API: **Một iterator đang duyệt cây và một tham chiếu tới nút có còn hợp lệ sau khi cây thay đổi cấu trúc không?**

Phép quay trái/phải có thể thay đổi cha, con trái, con phải và đường đi từ root tới một nút. Tuy vậy, nếu phép quay chỉ nối lại chính các nút đang có, **danh tính của từng nút không đổi và thứ tự inorder vẫn giữ nguyên**. Hai sự thật này là cơ sở để thiết kế iterator và handle một cách nhất quán.

Bài học phân biệt iterator lưu stack đường đi với cursor giữ tham chiếu nút, giải thích cách cập nhật liên kết và metadata khi quay, đưa ra các chính sách invalidation khi cây bị sửa, và phân tích khác biệt giữa quay, xóa nút và xây lại toàn bộ cây. Ta sẽ dùng ví dụ Python có parent pointer, các phép quay có kiểm tra invariant, và những quy tắc API giúp người gọi biết khi nào tham chiếu còn dùng được.

Trong bức tranh cấu trúc dữ liệu rộng hơn, BST giữ dữ liệu theo thứ tự khóa; mảng và danh sách liên kết lưu phần tử theo vị trí hoặc liên kết; stack và queue áp dụng quy tắc LIFO/FIFO; bảng băm ưu tiên tra cứu khóa; heap ưu tiên lấy phần tử cực trị; đồ thị mô hình hóa quan hệ tổng quát. Thao tác xóa và quay cho thấy vì sao phải duy trì **bất biến cấu trúc** sau mỗi thay đổi.

## 1. Vì sao cân bằng cây ảnh hưởng đến iterator?

Một BST lưu khóa theo thứ tự. Duyệt **inorder** (Trái → Nút → Phải) tạo dãy khóa tăng dần. Cây cân bằng giữ chiều cao ở mức O(log n), nhờ đó tìm kiếm và cập nhật có thể thực hiện trong thời gian logarithmic.

Để cân bằng, thuật toán có thể thay đổi hình dạng cây. Ví dụ quay trái quanh nút `x`:

~~~text
Trước:                    Sau khi quay trái tại x:

       x                         y
      / \                       / \
     A   y                     x   C
        / \                   / \
       B   C                 A   B
~~~

Trước và sau phép quay, thứ tự inorder đều là:

~~~text
A → x → B → y → C
~~~

Cấu trúc liên kết thay đổi, nhưng **chuỗi nút theo thứ tự inorder không đổi**.

### 1.1. Ba khái niệm cần tách biệt

- **Giá trị khóa (key):** dữ liệu dùng để sắp thứ tự BST.
- **Danh tính nút (node identity):** đối tượng nút cụ thể đang giữ khóa/value đó.
- **Vị trí cấu trúc (structural position):** quan hệ cha/con và đường từ root tới nút.

Một phép quay đúng thường giữ nguyên key và identity của tất cả nút, nhưng thay đổi structural position của một số nút. Nếu cài đặt bằng cách tạo nút mới rồi chép dữ liệu, identity có thể thay đổi dù dãy khóa nhìn thấy không đổi.

### 1.2. Vì sao người dùng quan tâm?

Một iterator có thể đang giữ:

- Stack các tổ tiên cần quay lại.
- Con trỏ tới nút hiện tại.
- Con trỏ tới nút kế tiếp đã tính trước.
- Chỉ số hoặc khóa của phần tử hiện tại.
- Phiên bản cấu trúc cây tại thời điểm iterator được tạo.

Mỗi loại giữ thông tin khác nhau. Một phép quay có thể khiến **stack đường đi cũ không còn mô tả đường đi hiện tại**, trong khi tham chiếu tới chính đối tượng nút vẫn còn hợp lệ.

Một API tốt phải định nghĩa rõ iterator và node reference có hành vi nào sau một phép chèn, xóa, quay, split/join hoặc rebuild. Không nên để người gọi tự đoán.

## 2. Phép quay giữ thứ tự inorder nhưng đổi liên kết

Xét cây con có các khoảng khóa:

~~~text
             x
            / \
           A   y
              / \
             B   C

Mọi khóa trong A < x < mọi khóa trong B < y < mọi khóa trong C.
~~~

Quay trái tại `x` tạo:

~~~text
             y
            / \
           x   C
          / \
         A   B
~~~

Sau quay:

- `A` vẫn nằm trước `x`.
- `B` vẫn nằm sau `x` và trước `y`.
- `C` vẫn nằm sau `y`.
- Không có khóa nào được thêm, xóa hoặc đổi giá trị.

Vì thế dãy inorder `A, x, B, y, C` không đổi.

Quay phải là phép đối xứng:

~~~text
             y                       x
            / \                     / \
           x   C      ─────▶       A   y
          / \                         / \
         A   B                       B   C
~~~

Dãy inorder vẫn là `A, x, B, y, C`.

### 2.1. Những gì phép quay được phép thay đổi

| Thuộc tính | Sau phép quay |
|---|---|
| Tập các nút | Giữ nguyên. |
| Key/value trong từng đối tượng nút | Giữ nguyên nếu cài đặt bằng relink. |
| Thứ tự inorder | Giữ nguyên. |
| Nút root của cây con vừa quay | Thay đổi. |
| Quan hệ parent/left/right | Thay đổi ở một số nút. |
| Độ sâu của nút | Có thể tăng hoặc giảm. |
| Chiều cao và metadata subtree | Có thể thay đổi, phải cập nhật. |
| Iterator lưu đường đi qua các liên kết cũ | Có thể mất hiệu lực. |

**Bảo toàn inorder không đồng nghĩa bảo toàn cấu trúc.** Đây là phân biệt quan trọng nhất của bài.

## 3. Cập nhật liên kết khi quay trái và quay phải

Ta dùng nút có bốn trường: `key`, `value`, `left`, `right`, `parent`. Mỗi nút có nhiều nhất một cha; root có `parent is None`.

### 3.1. Quay trái

Quay trái quanh `x`, yêu cầu `x.right` tồn tại. Gọi `y = x.right`, và `B = y.left`.

~~~text
        parent              parent
           \                   \
            x                   y
           / \                 / \
          A   y      →        x   C
             / \             / \
            B   C           A   B
~~~

Các bước:

1. Ghi lại cha cũ của `x`.
2. Đưa `y` vào đúng vị trí cũ của `x` (hoặc trở thành root).
3. Gắn `x` làm con trái của `y`.
4. Đưa `B` thành con phải của `x`.
5. Cập nhật mọi parent pointer tương ứng.

Không được bỏ qua bước 4: nếu `B` khác `None`, nó phải chuyển từ `y.left` sang `x.right`, và `B.parent` phải là `x`.

### 3.2. Quay phải

Quay phải quanh `y`, yêu cầu `y.left` tồn tại. Gọi `x = y.left`, và `B = x.right`.

~~~text
          y                  x
         / \                / \
        x   C      →       A   y
       / \                    / \
      A   B                  B   C
~~~

Các bước đối xứng:

1. Ghi lại cha cũ của `y`.
2. Đưa `x` vào vị trí cũ của `y` (hoặc thành root).
3. Gắn `y` làm con phải của `x`.
4. Đưa `B` thành con trái của `y`.
5. Cập nhật parent pointer.

### 3.3. Mã Python cho cây có parent pointer

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    key: int
    value: object
    left: Node | None = None
    right: Node | None = None
    parent: Node | None = None
    height: int = 1
    subtree_size: int = 1


class BalancedBST:
    def __init__(self):
        self.root: Node | None = None
        self.size = 0
        self.mod_count = 0

    @staticmethod
    def _height(node: Node | None) -> int:
        return 0 if node is None else node.height

    @staticmethod
    def _subtree_size(node: Node | None) -> int:
        return 0 if node is None else node.subtree_size

    def _update(self, node: Node) -> None:
        node.height = 1 + max(
            self._height(node.left),
            self._height(node.right),
        )
        node.subtree_size = (
            1
            + self._subtree_size(node.left)
            + self._subtree_size(node.right)
        )

    def _replace_at_parent(self, old: Node, new: Node) -> None:
        parent = old.parent

        if parent is None:
            self.root = new
        elif old is parent.left:
            parent.left = new
        else:
            parent.right = new

        new.parent = parent

    def rotate_left(self, x: Node) -> Node:
        y = x.right
        if y is None:
            raise ValueError("Quay trái yêu cầu nút có con phải")

        beta = y.left

        self._replace_at_parent(x, y)

        y.left = x
        x.parent = y

        x.right = beta
        if beta is not None:
            beta.parent = x

        # Cập nhật nút thấp hơn trước, rồi tới nút mới ở trên.
        self._update(x)
        self._update(y)

        self.mod_count += 1
        return y

    def rotate_right(self, y: Node) -> Node:
        x = y.left
        if x is None:
            raise ValueError("Quay phải yêu cầu nút có con trái")

        beta = x.right

        self._replace_at_parent(y, x)

        x.right = y
        y.parent = x

        y.left = beta
        if beta is not None:
            beta.parent = y

        self._update(y)
        self._update(x)

        self.mod_count += 1
        return x
~~~

Đây là phần lõi minh họa cách quay và cập nhật metadata `height`/`subtree_size`. Một BST tự cân bằng hoàn chỉnh còn phải xác định **khi nào quay**, cập nhật balance factor hoặc màu, và xử lý trường hợp double rotation. Các quy tắc AVL/Red–Black cụ thể nằm ngoài phạm vi phần cài đặt này.

Quay kép (trái–phải hoặc phải–trái) là hai phép quay đơn nối tiếp; mỗi bước vẫn bảo toàn thứ tự inorder. Nếu API xem cả chuỗi đó là một thao tác, cần giữ cùng quy tắc đồng bộ cho toàn chuỗi và chỉ công bố iterator/version theo một ranh giới nhất quán. AVL phải cập nhật height/balance factor; Red–Black Tree còn phải áp dụng quy tắc recoloring của thuật toán sửa vi phạm.

### 3.4. Vì sao cập nhật metadata theo thứ tự từ dưới lên?

Sau quay trái, `x` trở thành con trái của `y`. Chiều cao và kích thước cây con của `x` phải được tính trước, vì công thức cập nhật `y` phụ thuộc kết quả mới của `x`.

Do đó:

1. `_update(x)`.
2. `_update(y)`.

Quay phải đối xứng: cập nhật nút cũ `y` (nay nằm thấp hơn) trước, rồi cập nhật nút mới ở trên `x`.

Nếu có thêm metadata như tổng khóa, min/max, hash cây con, số nút theo màu hoặc thống kê truy vấn, cũng phải cập nhật theo đúng thứ tự phụ thuộc.

Trong mã minh họa, phép quay cập nhật metadata của hai nút trực tiếp tham gia. Nếu quay một cây con không nằm ở root, lớp AVL/Red–Black hoàn chỉnh còn phải đi từ root mới của cây con đó lên các tổ tiên và cập nhật metadata phụ thuộc ở phía trên. `mod_count` cũng cần tăng trong mọi thao tác topology mà hợp đồng fail-fast theo dõi, gồm insert, delete, rotation và rebuild.

### 3.5. Thay đổi root và liên kết cha

`_replace_at_parent` xử lý ba khả năng:

- Nút cũ là root: cập nhật `self.root`.
- Nút cũ là con trái: thay `parent.left`.
- Nút cũ là con phải: thay `parent.right`.

Sau đó `new.parent` trỏ về cha cũ. Khi quay tại root, `new.parent` phải là `None`.

Nếu quên cập nhật một trong các liên kết này, cây có thể vẫn cho một dãy inorder đúng trong một phép thử nhỏ nhưng bị hỏng khi lần lên cha, quay tiếp hoặc xóa nút.

## 4. Kiểm tra phép quay bằng invariant

Một phép quay đúng cần duy trì đồng thời:

1. **Thứ tự BST:** mọi khóa trái nhỏ hơn nút, mọi khóa phải lớn hơn nút.
2. **Liên kết hai chiều:** nếu `child` là con của `parent`, thì `child.parent is parent`.
3. **Root:** `root.parent is None`.
4. **Tính duy nhất:** không có nút nào xuất hiện dưới hai cha.
5. **Metadata:** `height`, `subtree_size` và các trường tổng hợp phản ánh cây con hiện tại.
6. **Identity:** nếu chỉ relink, các đối tượng nút cũ vẫn là các đối tượng đang nằm trong cây.

### 4.1. Hàm xác minh cấu trúc

~~~python
def validate_structure(tree: BalancedBST) -> bool:
    if tree.root is None:
        return tree.size == 0

    if tree.root.parent is not None:
        return False

    seen: set[Node] = set()

    def walk(node: Node | None, low=None, high=None, parent=None):
        if node is None:
            return True, 0, 0

        if node in seen:
            return False, 0, 0
        seen.add(node)

        if node.parent is not parent:
            return False, 0, 0
        if low is not None and not low < node.key:
            return False, 0, 0
        if high is not None and not node.key < high:
            return False, 0, 0

        left_ok, left_h, left_n = walk(node.left, low, node.key, node)
        right_ok, right_h, right_n = walk(node.right, node.key, high, node)

        expected_h = 1 + max(left_h, right_h)
        expected_n = 1 + left_n + right_n
        metadata_ok = (
            node.height == expected_h
            and node.subtree_size == expected_n
        )

        return left_ok and right_ok and metadata_ok, expected_h, expected_n

    ok, _, count = walk(tree.root)
    return ok and count == tree.size
~~~

Hàm kiểm tra dùng `seen` theo identity để phát hiện chu trình hoặc nút dùng chung. Trong một cây hợp lệ, mỗi đối tượng chỉ xuất hiện đúng một lần.

Hàm này kiểm tra thứ tự BST, parent pointer, số nút và metadata chiều cao/kích thước. Nó **chưa kiểm tra điều kiện cân bằng AVL** như `abs(height(left) - height(right)) <= 1` tại mọi nút, và cũng không kiểm tra quy tắc màu của Red–Black Tree. Mỗi loại cây cân bằng cần thêm validator riêng cho invariant của nó.

### 4.2. So sánh inorder trước và sau

~~~python
def inorder_nodes(root: Node | None) -> list[Node]:
    result = []
    pending = []
    current = root

    while current is not None or pending:
        while current is not None:
            pending.append(current)
            current = current.left

        current = pending.pop()
        result.append(current)
        current = current.right

    return result


def keys_of(nodes: list[Node]) -> list[int]:
    return [node.key for node in nodes]
~~~

Nếu phép quay đúng, danh sách **các đối tượng nút** theo inorder trước và sau phải giống nhau theo identity, không chỉ cùng key:

~~~python
a = Node(5, "A")
x = Node(10, "x")
b = Node(15, "B")
y = Node(20, "y")
c = Node(30, "C")

x.left, x.right = a, y
a.parent = x
y.parent = x
y.left, y.right = b, c
b.parent = y
c.parent = y

x.height, x.subtree_size = 3, 5
y.height, y.subtree_size = 2, 3
tree = BalancedBST()
tree.root, tree.size = x, 5

before_nodes = inorder_nodes(tree.root)
before_keys = keys_of(before_nodes)
tree.rotate_left(x)
after_nodes = inorder_nodes(tree.root)

assert tree.root is y
assert len(before_nodes) == len(after_nodes)
assert all(a is b for a, b in zip(before_nodes, after_nodes))
assert before_keys == keys_of(after_nodes)
assert validate_structure(tree)

# Quay phải lại để khôi phục hình dạng ban đầu; identity vẫn giữ nguyên.
tree.rotate_right(y)
assert tree.root is x
assert all(a is b for a, b in zip(before_nodes, inorder_nodes(tree.root)))
assert validate_structure(tree)
~~~

So sánh identity mạnh hơn so sánh key. Nếu chương trình vô tình tạo nút mới rồi chép key, danh sách key có thể vẫn bằng nhau nhưng các tham chiếu tới đối tượng cũ đã không còn đại diện cho cùng node.

## 5. Iterator inorder lưu stack đường đi

Một iterator inorder phổ biến dùng stack để lưu các tổ tiên đang chờ xử lý:

1. Khi khởi tạo, đi hết nhánh trái từ root, đẩy từng nút vào stack.
2. Khi gọi `next()`, lấy nút trên đỉnh stack ra.
3. Nếu nút đó có con phải, đi hết nhánh trái của cây con phải và đẩy các nút vào stack.
4. Trả về nút vừa lấy.

~~~python
class InorderIterator:
    def __init__(self, root: Node | None):
        self.pending: list[Node] = []
        self._push_left(root)

    def _push_left(self, node: Node | None) -> None:
        while node is not None:
            self.pending.append(node)
            node = node.left

    def __iter__(self):
        return self

    def __next__(self) -> Node:
        if not self.pending:
            raise StopIteration

        node = self.pending.pop()
        self._push_left(node.right)
        return node
~~~

Với cây không thay đổi trong lúc duyệt, iterator này trả các nút theo inorder.

### 5.1. Bất biến stack

Trước mỗi lần `next()`:

- Stack chứa các nút đã được đi tới nhưng chưa trả ra.
- Nút trên đỉnh là nút chưa trả có khóa nhỏ nhất.
- Các tổ tiên ở dưới stack là những nút sẽ được xử lý sau khi các nhánh trái tương ứng hoàn tất.

Bất biến này dựa vào **đường liên kết left/right đã được quan sát khi xây stack**.

### 5.2. Vì sao rotation có thể làm stack cũ sai?

Xét cây:

~~~text
        20
          \
           30
          /  \
         25  40
~~~

Iterator khởi tạo stack theo đường trái: `[20]`. Gọi `next()` một lần để nhận `20`; stack trở thành rỗng.

Bây giờ quay trái tại `20`. Cây mới có `30` làm root, `20` là con trái và `40` là con phải; `25` trở thành con phải của `20`. Inorder trước và sau đều là `20, 25, 30, 40`. Đây là phép quay trái điển hình để sửa một nút AVL lệch phải.

Nếu tiếp tục dùng stack cũ:

1. Stack cũ đã rỗng, nên lần gọi `next()` tiếp theo dừng ngay. Các nút `25`, `30`, `40` bị bỏ qua.

Vì vậy, dù inorder của **toàn cây** không đổi, iterator dựa trên stack cũ có thể bỏ sót nút, lặp nút hoặc trả sai thứ tự:


**Kết luận:** stack iterator là một ảnh chụp một phần của đường đi cấu trúc. Nếu cây thay đổi topology giữa các lần gọi `next()`, không thể mặc định stack cũ còn hợp lệ chỉ vì inorder toàn cây được bảo toàn.

### 5.3. Khi nào stack iterator an toàn?

- Cây bất biến trong toàn bộ vòng đời iterator.
- API khóa cây trong khi iterator hoạt động.
- Iterator được thiết kế để phát hiện thay đổi cấu trúc và ném lỗi.
- Iterator có cơ chế cập nhật stack khi rotation, được chứng minh đúng cho mọi dạng thay đổi được hỗ trợ.

Phương án cuối phức tạp hơn nhiều. Với thư viện cây thông thường, **fail-fast hoặc cấm mutation khi đang duyệt** thường dễ kiểm soát hơn.

## 6. Cursor giữ nút hiện tại và tìm successor từ liên kết hiện tại

Một cách khác là cursor chỉ giữ **tham chiếu tới nút hiện tại**. Khi cần bước tiếp, nó tính inorder successor dựa trên các liên kết hiện hành.

Quy tắc successor của một nút `x`:

- Nếu `x.right` tồn tại, successor là nút nhỏ nhất của cây con phải: đi sang phải một lần rồi đi hết trái.
- Nếu `x.right` không tồn tại, đi lên `parent` cho đến khi vừa đi lên từ một cây con trái. Cha đầu tiên như vậy là successor.
- Nếu không có cha nào như vậy, `x` là nút cuối cùng theo inorder.

~~~python
def successor(node: Node) -> Node | None:
    if node.right is not None:
        current = node.right
        while current.left is not None:
            current = current.left
        return current

    current = node
    parent = current.parent

    while parent is not None and current is parent.right:
        current = parent
        parent = parent.parent

    return parent


def predecessor(node: Node) -> Node | None:
    if node.left is not None:
        current = node.left
        while current.right is not None:
            current = current.right
        return current

    current = node
    parent = current.parent

    while parent is not None and current is parent.left:
        current = parent
        parent = parent.parent

    return parent
~~~

### 6.1. Cursor theo node identity

~~~python
class NodeCursor:
    def __init__(self, current: Node | None):
        self.current = current

    def value(self):
        if self.current is None:
            raise StopIteration
        return self.current.key, self.current.value

    def next(self) -> bool:
        if self.current is None:
            return False
        self.current = successor(self.current)
        return self.current is not None

    def previous(self) -> bool:
        if self.current is None:
            return False
        self.current = predecessor(self.current)
        return self.current is not None
~~~

Nếu phép quay chỉ relink các node, tham chiếu `current` vẫn trỏ tới cùng đối tượng. Khi gọi `successor(current)`, thuật toán đọc các liên kết cha/con mới nhất nên có thể tiếp tục từ đúng vị trí inorder.

### 6.2. Vì sao cursor node có thể chịu được rotation?

Một phép quay giữ nguyên tập nút và thứ tự inorder. Nếu `current` vẫn là nút sống trong cây:

- Đối tượng `current` không bị thay thế.
- Quan hệ cha/con của nó có thể thay đổi.
- Hàm `successor` đọc topology hiện tại, không dựa vào stack tổ tiên cũ.
- Vì inorder không đổi, successor theo cấu trúc mới vẫn là phần tử kế tiếp theo thứ tự.

Do đó, **cursor dựa trên node identity + parent pointer** có thể được thiết kế để sống qua rotation. Điều này chỉ đúng nếu rotation cập nhật đầy đủ mọi liên kết và không xóa/thay thế đối tượng `current`.

Ví dụ, các biến `a`, `x`, `b`, `y`, `c` và `tree` đã được tạo ở mục 4.2. Cursor bắt đầu tại `a`; ta quay trái tại `x` trước khi yêu cầu phần tử tiếp theo:

~~~python
cursor = NodeCursor(a)
tree.rotate_left(x)

expected = [(5, "A"), (10, "x"), (15, "B"), (20, "y"), (30, "C")]
assert cursor.value() == expected[0]
for pair in expected[1:]:
    assert cursor.next()
    assert cursor.value() == pair
assert not cursor.next()

# Khôi phục hình dạng ban đầu cho các ví dụ tiếp theo.
tree.rotate_right(y)
assert validate_structure(tree)
~~~

Cursor vẫn trả đúng thứ tự vì mỗi bước gọi `successor` trên các liên kết hiện hành. Nếu dùng iterator stack cũ trên cùng thay đổi, stack có thể bỏ qua root mới như ví dụ mục 5.2.

### 6.3. Giới hạn của cách này

- Mỗi lần tính successor có thể O(h) trong trường hợp xấu nhất.
- Cần parent pointer chính xác.
- Nếu node hiện tại bị xóa, cursor trở thành tham chiếu tới node đã tháo khỏi cây.
- Nếu cây được rebuild bằng cách tạo node mới, tham chiếu cũ không còn trỏ tới node trong cây mới.
- Nếu rotation và cursor chạy đồng thời mà không đồng bộ, cursor có thể quan sát trạng thái cập nhật dở dang.

Cursor theo node có thể chịu rotation tốt hơn stack iterator, nhưng **không tự trở thành an toàn trước mọi mutation**.

## 7. Iterator lưu sẵn successor kế tiếp

Một số vòng lặp muốn xóa nút hiện tại rồi tiếp tục nút kế tiếp. Có thể tính trước successor:

~~~python
current = minimum(tree.root)

while current is not None:
    next_node = successor(current)

    # Xử lý current; có thể xóa current theo API đã định nghĩa.
    process(current)

    current = next_node
~~~

Cách này hữu ích khi phép xóa có thể tháo `current`, vì vòng lặp đã giữ tham chiếu tới nút kế tiếp trước khi xóa.

Tuy nhiên, cần phân biệt:

- **Xóa current:** `next_node` có thể vẫn sống, nếu thao tác xóa relink node khác và không xóa node kế tiếp.
- **Xóa next_node trong callback:** tham chiếu đã lưu cũng bị invalid.
- **Chép payload khi xóa hai con:** đối tượng nút current có thể vẫn sống nhưng key/value đổi; tham chiếu và identity của khóa có thể không còn phản ánh ý nghĩa mà caller mong muốn.
- **Rebuild:** mọi node có thể bị thay thế; tham chiếu cũ có thể không còn thuộc cây.

Nếu API hỗ trợ xóa trong lúc duyệt, cần quy định rõ iterator có thể xóa **chính phần tử hiện tại**, xóa phần tử bất kỳ hay cho phép mọi loại cập nhật.

## 8. Chính sách invalidation cho iterator

Không có một hành vi đúng cho mọi thư viện. Có ba chính sách phổ biến; điều quan trọng là **công bố rõ hợp đồng**.

### 8.1. Fail-fast: phát hiện mutation rồi báo lỗi

Iterator lưu `expected_mod_count` lúc khởi tạo. Mỗi lần `next()` so sánh với `tree.mod_count`. Nếu cấu trúc đã thay đổi theo chính sách theo dõi của cây, iterator ném `RuntimeError` hoặc ngoại lệ iterator-invalidated.

~~~python
class ConcurrentModificationError(RuntimeError):
    pass


class FailFastInorderIterator:
    def __init__(self, tree: BalancedBST):
        self.tree = tree
        self.expected_mod_count = tree.mod_count
        self.pending: list[Node] = []
        self._push_left(tree.root)

    def _push_left(self, node: Node | None) -> None:
        while node is not None:
            self.pending.append(node)
            node = node.left

    def __iter__(self):
        return self

    def __next__(self) -> Node:
        if self.expected_mod_count != self.tree.mod_count:
            raise ConcurrentModificationError(
                "Cây đã thay đổi trong khi iterator đang hoạt động"
            )

        if not self.pending:
            raise StopIteration

        node = self.pending.pop()
        self._push_left(node.right)
        return node
~~~

Khi cây thực hiện rotation, insert, delete hoặc rebuild, nó tăng `mod_count` theo quy ước. Iterator phát hiện thay đổi ở lần `next()` tiếp theo.

**Ưu điểm:** đơn giản, tránh âm thầm trả dãy sai.

**Nhược điểm:** iterator bị vô hiệu ngay cả khi rotation không làm thay đổi thứ tự inorder hay tập khóa. Fail-fast ưu tiên tính dễ hiểu và phát hiện lỗi hơn khả năng tiếp tục.

`mod_count` chỉ là cơ chế phát hiện trong môi trường truy cập được đồng bộ phù hợp; nó không tự bảo đảm thread safety và không thay thế lock/atomic protocol.

### 8.2. Stable cursor: giữ tham chiếu node qua rotation

Một API có thể cam kết:

- Rotation chỉ relink node hiện có.
- Identity của node được giữ nguyên.
- Cursor lưu node hiện tại và tính successor từ parent/child hiện hành.
- Chèn hoặc xóa node khác có hành vi được định nghĩa riêng.
- Xóa node đang được cursor tham chiếu làm cursor invalid hoặc chuyển tới successor theo hợp đồng.
- Rebuild thay node sẽ invalid các cursor cũ, trừ khi có cơ chế remap.

**Ưu điểm:** rotation nội bộ không làm hỏng cursor; hữu ích khi iterator/cursor cần ổn định qua các lần rebalance.

**Nhược điểm:** phải giữ parent pointer và kiểm soát chặt thao tác xóa/rebuild; không thể dùng một stack path cũ mà vẫn tuyên bố stable.

### 8.3. Snapshot iterator: duyệt một ảnh chụp

Khi tạo iterator, cây tạo một snapshot của các cặp `(key, value)` hoặc các handle ổn định. Iterator duyệt snapshot độc lập với cấu trúc cây sau đó.

~~~python
def snapshot_inorder(tree: BalancedBST):
    # Snapshot payload theo thứ tự inorder.
    return [
        (node.key, node.value)
        for node in inorder_nodes(tree.root)
    ]


snapshot = snapshot_inorder(tree)
for key, value in snapshot:
    process(key, value)
~~~

**Ưu điểm:** caller nhận dãy ổn định, mutation sau đó không thay đổi snapshot.

**Nhược điểm:** cần O(n) bộ nhớ và thời gian tạo snapshot; nếu snapshot chỉ giữ tham chiếu tới object value có thể thay đổi, payload không phải snapshot sâu. Cần nói rõ snapshot là bản sao nông hay sâu.

### 8.4. Weakly consistent iterator

Một số hệ thống chọn cho phép iterator tiếp tục quan sát cây đang thay đổi, nhưng không hứa thấy tất cả thay đổi theo một snapshot. Ví dụ, iterator có thể thấy một số phần tử mới hoặc bỏ qua phần tử bị xóa tùy thời điểm.

Chính sách này hữu ích trong một số cấu trúc đồng thời, nhưng phải mô tả chính xác bảo đảm: không lặp một node? Có thể bỏ sót insert? Có trả node đã xóa? Có đảm bảo thứ tự không? Nếu không thể phát biểu các thuộc tính đó, không nên gọi iterator là weakly consistent chỉ để tránh định nghĩa invalidation.

### 8.5. Bảng so sánh

| Chính sách | Rotation | Insert/delete | Bộ nhớ iterator | Phù hợp khi |
|---|---|---|---:|---|
| **Fail-fast stack iterator** | Invalid ngay nếu rotation tăng mod_count | Invalid khi cấu trúc đổi | O(h) | Muốn hợp đồng đơn giản, phát hiện dùng sai. |
| **Cursor theo node identity** | Có thể tiếp tục nếu relink bảo toàn node | Cần quy tắc cho node hiện tại bị xóa/thay | O(1) tham chiếu | Cần cursor sống qua rotation. |
| **Snapshot** | Không ảnh hưởng snapshot | Không ảnh hưởng dãy đã chụp | O(n) | Cần kết quả ổn định dù cây tiếp tục đổi. |
| **Weakly consistent** | Phụ thuộc thiết kế | Quan sát thay đổi theo quy tắc riêng | Tùy implementation | Cấu trúc đồng thời có hợp đồng được định nghĩa rõ. |

## 9. Phân biệt structural modification với thay đổi giá trị

Không phải mọi thay đổi đều tác động giống nhau tới iterator.

- **Thay value của một key hiện có:** không đổi topology hoặc thứ tự key. Iterator theo node có thể tiếp tục, nhưng giá trị đọc được có thể là giá trị mới.
- **Chèn key mới:** thay đổi tập phần tử và topology; iterator có thể bỏ sót hoặc nhìn thấy phần tử mới tùy thiết kế.
- **Xóa key:** một node biến mất khỏi cây; iterator giữ tham chiếu tới node đó cần invalidation hoặc chuyển vị trí.
- **Rotation:** tập key và inorder không đổi, nhưng topology thay đổi.
- **Rebuild:** có thể giữ tập key và thứ tự nhưng tạo node mới, làm mất identity cũ.
- **Đổi comparator hoặc sửa key tại chỗ:** có thể phá invariant BST; phải xóa và chèn lại hoặc xây lại cây.

Vì vậy, một `mod_count` duy nhất có thể tăng với **mọi structural modification**, bao gồm rotation, trong fail-fast design. Nếu muốn iterator tiếp tục qua rotation nhưng invalid khi tập key thay đổi, có thể theo dõi riêng `topology_version` và `content_version`; cursor/iterator phải đọc đúng phiên bản mà hợp đồng yêu cầu.

Không nên để người dùng thay trực tiếp `node.key` trong một BST công khai. Nếu key thay đổi thứ tự, node có thể nằm sai nhánh. API nên cung cấp thao tác đổi khóa tương đương remove + insert.

## 10. Tham chiếu nút và handle ổn định

Một **node reference** là tham chiếu trực tiếp tới object nút. Một **handle** là định danh do API cấp, có thể được dùng để tra lại nút mà không để lộ cấu trúc nội bộ.

Hai khái niệm có thể giống nhau trong một implementation, nhưng khác nhau về hợp đồng:

- Node reference thường gắn trực tiếp với vòng đời object.
- Handle có thể được kiểm tra bằng owner, ID và generation trước khi truy cập.
- Handle có thể bị invalid khi node bị xóa, ngay cả khi vùng nhớ object vẫn tồn tại.
- Handle có thể được giữ qua rotation nếu identity của node không đổi.

### 10.1. Rotation nên relink thay vì chép payload

Nếu caller giữ tham chiếu tới nút `x` và `y`, phép quay trái quanh `x` nên thay đổi liên kết để `y` trở thành cha của `x`. Không cần tạo object mới hoặc chép `x.key` sang object `y`.

~~~text
Trước: object x chứa key=10, object y chứa key=20
Sau:   object y vẫn chứa key=20, object x vẫn chứa key=10
       chỉ quan hệ parent/left/right đổi
~~~

Nhờ đó:

- `ref_x` vẫn trỏ tới nút key 10.
- `ref_y` vẫn trỏ tới nút key 20.
- Các handle tới node không bị đổi nghĩa chỉ vì quay.
- Cursor dựa trên identity có thể tính successor theo cấu trúc mới.

### 10.2. Xóa node và trạng thái detached

Khi một node bị xóa, implementation nên xác định rõ tham chiếu cũ:

1. **Invalid ngay:** caller không được dùng node sau khi xóa.
2. **Detached handle:** node vẫn tồn tại nhưng không thuộc cây; các thao tác qua tree API từ chối nó.
3. **Handle có generation:** ID chỉ hợp lệ khi generation khớp; khi slot được tái sử dụng, handle cũ không vô tình trỏ tới node mới.
4. **Node object vẫn sống:** tham chiếu Python có thể giữ object trong bộ nhớ, nhưng điều đó không có nghĩa node còn là thành viên cây.

Một object còn tồn tại trong RAM không đồng nghĩa **tham chiếu logic còn hợp lệ trong cấu trúc**.

### 10.3. Handle có owner và generation

Một thiết kế tổng quát có thể biểu diễn handle bằng `(tree_id, node_id, generation)`. Khi truy cập:

- Kiểm tra handle thuộc đúng cây.
- Kiểm tra node ID còn tồn tại.
- Kiểm tra generation khớp.
- Chỉ sau đó mới trả node hoặc payload.

Khi xóa node, tăng generation hoặc đánh dấu ID không còn hiệu lực. Nếu ID được tái sử dụng cho node khác, handle cũ vẫn không được nhận nhầm.

Đây là kỹ thuật hữu ích trong cây lưu node ở arena/array hoặc hệ thống quản lý handle, nhưng không bắt buộc cho BST Python đơn giản.

## 11. Rebuild và tổ chức lại toàn bộ cây

Rotation là thay đổi cục bộ. Một thuật toán khác có thể xây lại toàn bộ cây từ dãy khóa inorder đã sắp xếp:

1. Duyệt cây và lấy các node theo inorder.
2. Chọn node giữa làm root.
3. Đệ quy xây cây trái từ nửa đầu và cây phải từ nửa sau.
4. Gán lại parent pointer và metadata.

Nếu **tái sử dụng chính các node cũ**, identity có thể được bảo toàn nhưng hầu hết liên kết cha/con thay đổi. Nếu **tạo node mới**, tham chiếu cũ không còn trỏ tới node trong cây mới.

### 11.1. Rebuild bằng node cũ

Giữ danh sách node inorder rồi nối lại chúng thành cây cân bằng:

~~~python
def rebuild_balanced_from_nodes(nodes: list[Node]) -> Node | None:
    def build(lo: int, hi: int, parent: Node | None) -> Node | None:
        if lo >= hi:
            return None

        mid = (lo + hi) // 2
        root = nodes[mid]
        root.parent = parent

        root.left = build(lo, mid, root)
        root.right = build(mid + 1, hi, root)

        root.height = 1 + max(
            0 if root.left is None else root.left.height,
            0 if root.right is None else root.right.height,
        )
        root.subtree_size = (
            1
            + (0 if root.left is None else root.left.subtree_size)
            + (0 if root.right is None else root.right.subtree_size)
        )
        return root

    return build(0, len(nodes), None)
~~~

Hàm trên minh họa việc **tái sử dụng node**. Caller phải lấy `nodes` từ đúng một cây hợp lệ, theo inorder, và cập nhật `tree.root` bằng kết quả. Hàm không tự điều chỉnh `tree.size` hoặc `mod_count`; lớp quản lý cây phải thực hiện các cập nhật đó.

### 11.2. Rebuild thay node mới

Nếu tạo một object node mới cho từng khóa, snapshot hoặc iterator giữ tham chiếu tới node cũ sẽ không tự chuyển sang node mới. Dãy key/value có thể y hệt nhưng **identity thay đổi**.

Để giữ tham chiếu ổn định qua rebuild, có thể:

- Tái sử dụng node cũ và chỉ relink.
- Cấp handle ID độc lập với địa chỉ node rồi duy trì bảng ánh xạ ID → node mới.
- Cung cấp snapshot theo key/value thay vì node.
- Công bố rebuild làm invalid mọi node reference và iterator cũ.

Chọn một chính sách rõ ràng trước khi thiết kế API; không nên hứa stable reference nếu implementation thay toàn bộ object.

### 11.3. Rebuild có thể làm hỏng iterator stack dù node vẫn sống

Ngay cả khi tái sử dụng node, iterator giữ stack tổ tiên theo cấu trúc cũ vẫn có thể sai. **Giữ identity của node không đủ để giữ hiệu lực của đường đi đã lưu.** Cursor chỉ giữ node hiện tại và tính successor theo liên kết mới có cơ hội tiếp tục, miễn là các node còn tồn tại và thứ tự inorder được bảo toàn.

## 12. Iterator có thể xóa phần tử hiện tại

Một API có thể cung cấp `iterator.remove()` để xóa phần tử vừa trả về. Điều này cần được thiết kế cẩn thận:

- Iterator phải biết node hiện tại.
- Nếu dùng successor cursor, nên tính và giữ node kế tiếp trước khi xóa current.
- Thao tác xóa phải cập nhật trạng thái iterator hoặc `expected_mod_count` của chính nó.
- Các iterator khác có thể bị invalid theo chính sách fail-fast.
- Nếu xóa current bằng cách chép payload của successor vào current, node object current có thể vẫn tồn tại nhưng khóa của nó đổi; semantics “xóa phần tử vừa trả” cần được xác định theo key/entry, không chỉ node identity.

Ví dụ khung ý tưởng:

~~~text
Iterator khởi tạo:
    next_node = minimum(root)
    current = None

advance():
    current = next_node
    if current is None:
        return END
    next_node = successor(current)   # lưu trước khi có thể xóa current
    can_remove = true
    return current

remove_current():
    require can_remove
    tree.delete_node_by_transplant(current)
    current = None
    can_remove = false
~~~

Quy tắc trên giả định thao tác xóa **tháo đúng object `current`** bằng transplant, không chép payload successor vào object đó. Vì `next_node` đã được tính trước, nó vẫn là node kế tiếp nếu thao tác xóa không xóa node ấy. Nếu xóa theo cách chép payload và xóa chính successor, tham chiếu `next_node` có thể bị invalid. Một mutation khác xóa `next_node` hoặc rebuild cây cũng phải invalid cursor theo hợp đồng.

## 13. Cập nhật phiên bản và đồng bộ

Một cây có thể được truy cập từ nhiều đoạn mã hoặc nhiều luồng. Trong môi trường đồng thời, một phép quay gồm nhiều lần ghi liên kết. Reader không được quan sát trạng thái nửa chừng như:

- `parent.left` đã trỏ tới `y`,
- nhưng `y.left` chưa trỏ về `x`,
- hoặc `beta.parent` chưa được cập nhật.

Một cách triển khai tuần tự đơn giản có thể giữ **lock độc quyền** trong suốt rotation và dùng lock đọc cho iterator. Hệ thống tối ưu hơn có thể dùng versioning, read-copy-update hoặc giao thức đồng bộ khác, nhưng phải chứng minh reader chỉ thấy một trạng thái hợp lệ.

### 13.1. Version counter cho fail-fast

Mỗi lần thay đổi cấu trúc làm tăng `mod_count`. Iterator giữ phiên bản kỳ vọng. Điều kiện:

\[
expected\_version = tree.mod\_count
\]

phải đúng trước mỗi thao tác đọc tiếp.

Nếu không đúng, iterator báo invalidation. Trong một hệ thống đa luồng, bộ đếm phải được đọc/ghi với cơ chế đồng bộ phù hợp; số nguyên tăng bình thường trong code minh họa không phải một giao thức memory ordering hoàn chỉnh.

### 13.2. Topology version và content version

Có thể dùng hai bộ đếm:

- `topology_version`: tăng khi parent/left/right thay đổi, bao gồm rotation, split, join, rebuild, insert/delete.
- `content_version`: tăng khi key/value hoặc tập entry thay đổi theo hợp đồng.

Một iterator stack dựa vào topology cần kiểm tra `topology_version`. Một snapshot key/value có thể chỉ cần chụp content tại thời điểm tạo. Cursor theo node identity có thể cho phép topology đổi nhưng vẫn phải kiểm tra node chưa bị xóa và vẫn thuộc đúng cây.

Đây là cách phân loại hữu ích khi API muốn cho phép cursor tồn tại qua rotation nhưng vẫn phát hiện deletion hoặc rebuild.

## 14. Chọn iterator/cursor theo yêu cầu

| Yêu cầu | Thiết kế phù hợp | Hạn chế cần công bố |
|---|---|---|
| Cây không thay đổi trong lúc duyệt | Stack-based inorder iterator | O(h) stack; mutation làm invalid. |
| Cần cursor tiếp tục qua rotation | Node reference + parent pointer + successor hiện hành | Node phải còn sống; mutation khác cần quy tắc riêng. |
| Cần xóa phần tử đang duyệt | Cursor chuyên dụng tích hợp deletion | Phải xử lý successor đã lưu và semantics identity. |
| Cần dãy ổn định khi cây vẫn thay đổi | Snapshot iterator | O(n) thời gian/bộ nhớ; cần định nghĩa shallow/deep snapshot. |
| Cần phát hiện dùng iterator sau mutation | Fail-fast với version counter | Ném lỗi thay vì tiếp tục. |
| Cần handle bền qua storage relocation | ID + generation + owner map | Tốn metadata và bước tra handle. |
| Cần rebuild nhưng giữ node reference | Rebuild bằng cách relink node cũ | Iterator stack vẫn có thể invalid. |

Một API có thể cung cấp nhiều dạng: iterator inorder đơn giản (fail-fast), cursor theo node cho thao tác nâng cao, và snapshot khi caller cần tính ổn định. Không nên dùng cùng tên “iterator” cho các bảo đảm khác nhau mà không ghi rõ.

### 14.1. Độ phức tạp thời gian và bộ nhớ

Gọi `n` là số nút và `h` là chiều cao cây. Các cận dưới giả định thao tác đọc/ghi một liên kết, so sánh khóa và cập nhật một trường metadata có chi phí O(1).

| Thao tác | Thời gian | Bộ nhớ phụ trợ |
|---|---:|---:|
| Một phép quay trái/phải | O(1) | O(1) |
| Cập nhật metadata các nút trực tiếp trong phép quay | O(1) | O(1) |
| Cập nhật metadata dọc các tổ tiên sau quay cây con | O(h) | O(1) nếu lặp |
| Khởi tạo stack iterator inorder | O(h) | O(h) |
| Một lần `next()` của stack iterator | O(1) khấu hao | O(h) tổng stack |
| Duyệt hết n nút bằng stack iterator | O(n) | O(h) ngoài kết quả |
| Tính một successor/predecessor bằng parent pointer | O(h) xấu nhất | O(1) |
| Duyệt hết cây bằng cursor successor | O(n) tổng, O(1) khấu hao mỗi bước | O(1) tham chiếu |
| Tạo snapshot inorder | O(n) | O(n) |
| Rebuild từ danh sách node inorder | O(n) | O(n) cho danh sách; O(log n) stack đệ quy nếu cây mới cân bằng |

Một successor đơn lẻ có thể phải đi lên gần root rồi đi xuống cây con, nên cận xấu nhất là O(h). Nhưng khi duyệt tuần tự toàn cây, mỗi cạnh được đi qua số lần hằng số; tổng là O(n), vì thế chi phí trung bình khấu hao mỗi bước là O(1).

## 15. Những lỗi thường gặp

1. **Nghĩ rotation thay đổi thứ tự inorder.** Quay đúng giữ nguyên thứ tự khóa, dù thay đổi topology.
2. **Nghĩ inorder không đổi nghĩa là mọi iterator đều an toàn.** Iterator lưu stack đường đi có thể dựa vào liên kết cũ.
3. **Chỉ cập nhật left/right mà quên parent.** Cursor successor/predecessor và thao tác tiếp theo có thể sai.
4. **Quên cập nhật root khi quay tại root.** Root mới phải có `parent=None`.
5. **Gắn lại beta subtree nhưng không cập nhật beta.parent.** Liên kết hai chiều không còn nhất quán.
6. **Cập nhật height/size sai thứ tự.** Nút thấp hơn cần được cập nhật trước nút mới ở trên.
7. **Chép payload trong rotation để giả lập quay.** Cách này có thể đổi identity/ý nghĩa của tham chiếu ngoài; rotation chuẩn relink node.
8. **Giữ stack iterator qua rotation mà không invalidation hoặc sửa stack.** Có thể bỏ sót hoặc lặp nút.
9. **Cho rằng node reference luôn hợp lệ sau delete.** Object còn trong RAM không đồng nghĩa node còn là thành viên cây.
10. **Rebuild bằng node mới nhưng tuyên bố handle cũ vẫn trỏ đúng node.** Cần remap ID hoặc invalidation rõ ràng.
11. **Tính successor trước rồi xóa successor trong callback.** Tham chiếu kế tiếp đã lưu có thể bị invalid.
12. **Để caller sửa key trực tiếp.** Key đổi có thể phá invariant BST; phải remove + insert hoặc có API đổi khóa an toàn.
13. **Dùng mod_count như cơ chế thread safety.** Version counter chỉ phát hiện một số thay đổi; nó không thay thế lock hoặc atomic protocol.
14. **Coi rotation là insert/delete.** Rotation đổi topology nhưng không đổi tập entry; API có thể phân loại riêng topology/content version.
15. **Bỏ qua các tham chiếu value có thể mutable.** Snapshot nông không đóng băng object value được tham chiếu.
16. **Không định nghĩa hành vi khi cursor ở node bị xóa.** Cần invalid, chuyển sang successor hoặc một hợp đồng khác được mô tả rõ.

## 16. Tự kiểm tra

**Câu 1.** Phép quay trái quanh `x` yêu cầu điều kiện gì?

**Đáp án:** `x.right` phải tồn tại. Nút con phải sẽ lên vị trí của `x`, còn `x` trở thành con trái của nút đó.

**Câu 2.** Quay trái có thay đổi thứ tự inorder không?

**Đáp án:** Không. Dãy `A, x, B, y, C` trước và sau vẫn giữ nguyên; chỉ các liên kết cha/con đổi.

**Câu 3.** Vì sao stack-based iterator có thể invalid sau rotation?

**Đáp án:** Stack chứa các tổ tiên/nhánh chờ được ghi theo topology trước đó. Rotation có thể đổi quan hệ tổ tiên, nên stack cũ không còn mô tả đúng đường duyệt hiện tại.

**Câu 4.** Vì sao cursor chỉ giữ node hiện tại có thể tiếp tục qua rotation?

**Đáp án:** Nếu rotation relink các node cũ và giữ identity, cursor vẫn trỏ đúng object. Tính successor từ parent/child hiện tại sẽ dùng topology mới trong khi inorder vẫn được bảo toàn.

**Câu 5.** Điều gì phải cập nhật khi quay trái?

**Đáp án:** Vị trí của `y` trong cha cũ hoặc root; `y.left=x`; `x.parent=y`; `x.right=beta`; và `beta.parent=x` nếu beta tồn tại. Sau đó cập nhật metadata.

**Câu 6.** Vì sao cập nhật height của nút thấp trước nút cao sau rotation?

**Đáp án:** Metadata của nút trên phụ thuộc chiều cao/kích thước mới của cây con dưới nó. Cập nhật từ dưới lên mới dùng đúng dữ liệu.

**Câu 7.** Fail-fast iterator làm gì khi `mod_count` thay đổi?

**Đáp án:** Phát hiện phiên bản khác với phiên bản lúc tạo iterator và ném lỗi invalidation thay vì tiếp tục với stack có thể sai.

**Câu 8.** Rotation có cần làm invalid node handle không?

**Đáp án:** Không nhất thiết. Nếu chỉ relink và giữ object identity, handle theo node có thể tiếp tục hợp lệ. API phải cập nhật mọi liên kết và định nghĩa rõ điều này.

**Câu 9.** Rebuild cây bằng node mới ảnh hưởng tham chiếu cũ thế nào?

**Đáp án:** Tham chiếu cũ vẫn có thể trỏ tới object cũ nhưng object đó không còn là node của cây mới. Cần invalidation hoặc bảng remap handle.

**Câu 10.** `mod_count` có bảo đảm an toàn đa luồng không?

**Đáp án:** Không. Nó giúp phát hiện mutation theo hợp đồng fail-fast, nhưng không ngăn reader thấy liên kết cập nhật dở dang. Cần lock hoặc giao thức đồng bộ.

**Câu 11.** Khi xóa node hiện tại trong iterator, vì sao có thể cần tính successor trước?

**Đáp án:** Sau khi xóa, node hiện tại có thể bị detached nên không thể gọi successor trên nó. Giữ successor trước giúp tiếp tục nếu node kế tiếp vẫn còn sống và deletion không làm thay đổi identity theo cách phá semantics.

**Câu 12.** Snapshot iterator có đánh đổi gì?

**Đáp án:** Dãy đã chụp không đổi khi cây thay đổi, nhưng cần O(n) thời gian và bộ nhớ; phải xác định snapshot sao chép payload nông hay sâu.

## Ghi nhớ

- **Rotation giữ nguyên thứ tự inorder và có thể giữ identity của các node**, nhưng thay đổi root cục bộ, parent/left/right, độ sâu và metadata.
- **Stack-based iterator** phụ thuộc đường đi đã lưu; cần cây bất biến, fail-fast hoặc một cơ chế cập nhật stack được chứng minh đúng.
- **Cursor theo node identity** có thể sống qua rotation nếu cây relink đúng và cursor tính successor/predecessor từ liên kết hiện hành; node bị xóa hoặc thay thế cần quy tắc riêng.
- **Fail-fast, stable cursor, snapshot và weakly consistent** là các hợp đồng khác nhau. Công bố rõ hành vi khi insert, delete, rotate và rebuild.
- **Node reference không đồng nghĩa node membership:** object có thể còn tồn tại sau khi bị tháo khỏi cây. Handle owner/generation giúp phát hiện tham chiếu cũ.
- Khi quay hoặc tổ chức lại cây, phải giữ invariant BST, liên kết cha/con, root và metadata; trong hệ thống đồng thời còn phải bảo đảm reader không quan sát trạng thái cập nhật dở dang.
