# Chèn vào B-tree bằng tách nút đầy

> **Chương:** Cây nhiều nhánh  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

B-tree là cây tìm kiếm nhiều nhánh, được thiết kế để lưu nhiều khóa trong mỗi nút. Cấu trúc này thường được dùng trong chỉ mục cơ sở dữ liệu, hệ thống tệp và lưu trữ ngoài bộ nhớ: một nút có thể vừa trong một page hoặc block, nên mỗi lần đọc nút mang về nhiều khóa và nhiều nhánh tiếp theo.

Thách thức khi chèn là mỗi nút chỉ chứa được một số khóa tối đa. Khi cần đi xuống một **nút con đã đầy**, thuật toán phải tách nút đó thành hai nút và **đưa khóa giữa lên cha**. Nếu cha cũng đầy, việc tách phải được xử lý trước khi tiếp tục đi xuống. Bài học này dùng chiến lược **top-down insertion**: tách gốc đầy trước, sau đó tách mỗi con đầy trước khi đi vào nó. Vì thế, nút lá cuối cùng luôn còn chỗ để nhận khóa mới.

Bài học dùng quy ước minimum degree `t`, làm rõ bất biến số khóa, số con, khoảng khóa và độ sâu lá; trình bày thao tác split, xử lý gốc đầy, ví dụ Python/C++, chính sách khóa trùng, chứng minh tính đúng và phân tích chi phí CPU, bộ nhớ, I/O. Đây là một ứng dụng cụ thể của việc lựa chọn cấu trúc dữ liệu theo bất biến và độ phức tạp trong phạm vi `COMPUTER_SCIENCE_DATA_STRUCTURES`.

## 1. B-tree lưu nhiều khóa trong một nút

B-tree là cây tìm kiếm có thứ tự. Mỗi nút chứa một dãy khóa đã sắp xếp:

```text
                 [ 20 | 40 ]
                /     |     \
               /      |      \
       [5 | 10]  [25 | 30]  [45 | 50 | 60]

Các khóa trong một nút được sắp xếp.
Mỗi khoảng khóa tương ứng với một cây con.
```

Nếu một nút chứa `r` khóa:

\[
k_0 < k_1 < \cdots < k_{r-1},
\]

thì nút trong có `r+1` cây con. Các khóa trong từng cây con phải nằm trong khoảng được xác định bởi khóa phân cách:

- Con 0 chứa các khóa nhỏ hơn `k_0`.
- Con `i` với `0<i<r` chứa các khóa nằm giữa `k_{i-1}` và `k_i`.
- Con r chứa các khóa lớn hơn `k_{r-1}`.

Khi tìm khóa `x`, thuật toán tìm vị trí của nó trong dãy khóa trong nút. Nếu không thấy, khoảng mà `x` thuộc về xác định cây con tiếp theo.

B-tree thường được dùng cho chỉ mục cơ sở dữ liệu, hệ thống tệp và lưu trữ ngoài bộ nhớ. Một nút có thể được thiết kế vừa một page/block; đọc một page mang về nhiều khóa và nhiều liên kết con, giảm số lần truy cập page trên đường từ gốc tới lá.

## 2. Quy ước minimum degree t

Tài liệu về B-tree có thể dùng từ “order” theo các quy ước khác nhau. Để tránh nhầm lẫn, bài học dùng **minimum degree `t`**, với `t≥2`. Các công thức sau luôn dựa trên quy ước này.

| Thuộc tính | Số lượng |
|---|---:|
| Khóa tối đa trong một nút | `2t-1` |
| Khóa tối thiểu trong nút không phải gốc | `t-1` |
| Con tối đa của nút trong | `2t` |
| Con tối thiểu của nút trong không phải gốc | `t` |
| Khóa tối thiểu của gốc khi cây không rỗng | 1 |
| Khóa tối đa của gốc | `2t-1` |

Gốc là ngoại lệ đối với mức tối thiểu. Nếu gốc là nút trong, nó có ít nhất hai con. Nếu cây rỗng, gốc có thể là nút lá không chứa khóa.

### 2.1. Ví dụ với t = 2

Khi `t=2`:

- Mỗi nút chứa tối đa 3 khóa.
- Mỗi nút không phải gốc chứa ít nhất 1 khóa.
- Nút trong không phải gốc có từ 2 đến 4 con.
- Tách một nút đầy có 3 khóa sẽ đưa khóa giữa lên cha, để lại 1 khóa ở mỗi nút mới.

```text
Nút đầy trước khi tách:

       [ 10 | 20 | 30 ]

Sau khi tách:

             20
            /  \
         [10]  [30]
```

### 2.2. Các bất biến của B-tree

Một B-tree hợp lệ theo minimum degree `t` thỏa mãn:

1. Khóa trong từng nút được sắp xếp tăng nghiêm ngặt.
2. Một nút có `r` khóa thì nếu là nút trong, nó có đúng `r+1` con.
3. Mọi khóa trong mỗi cây con nằm trong khoảng được xác định bởi các khóa phân cách của cha.
4. Mỗi nút không phải gốc có từ `t-1` đến `2t-1` khóa.
5. Gốc không rỗng có từ 1 đến `2t-1` khóa; gốc rỗng chỉ xuất hiện khi cây rỗng.
6. Mọi lá nằm ở **cùng một độ sâu**.
7. Mỗi nút chỉ thuộc một vị trí trong cây; không có chu trình hoặc một nút con được chia sẻ bởi hai cha.

Các bất biến này giải thích vì sao B-tree vừa giữ thứ tự tìm kiếm vừa giữ chiều cao nhỏ. Thao tác chèn phải bảo toàn tất cả, không chỉ thứ tự các khóa trong một nút.

## 3. Tại sao phải tách nút đầy?

Một nút chỉ chứa tối đa `2t-1` khóa. Nếu đi xuống một nút con đã đầy rồi chèn thêm một khóa vào đó, nút sẽ có `2t` khóa và vượt giới hạn.

Chiến lược top-down **tách nút con trước khi đi vào**. Nút cha lúc đó còn chỗ để nhận khóa median:

```text
Cha trước khi tách:

             [ 40 ]
             /    \
       [10|20|30] [50|60]

Tách con trái đầy, đẩy 20 lên cha:

           [20 | 40]
          /    |    \
       [10]  [30] [50|60]

Giờ có thể chọn một trong ba con để tiếp tục.
```

Điểm then chốt: trước khi tách, cha phải **chưa đầy**. Thuật toán bảo đảm điều này bằng cách tách gốc trước nếu gốc đầy, rồi chỉ tách con của một nút cha chưa đầy.

Nếu không tách gốc trước, gốc có thể không còn chỗ nhận median. Nếu không tách con trước khi đi xuống, thuật toán phải xử lý overflow khi quay lui và có thể phải tiếp tục tách cả một chuỗi tổ tiên.

## 4. Tách một nút con đầy

Giả sử `x` là nút cha chưa đầy và `y=x.child[i]` là nút con đầy với `2t-1` khóa:

\[
y.keys=[a_0,a_1,\ldots,a_{2t-2}].
\]

Khóa ở chỉ số `t-1` được đưa lên cha:

\[
median=a_{t-1}.
\]

Sau khi tách:

- Nút trái `y` giữ các khóa `a_0,\ldots,a_{t-2}` — đúng `t-1` khóa.
- Nút phải mới `z` giữ các khóa `a_t,\ldots,a_{2t-2}` — đúng `t-1` khóa.
- Cha `x` chèn `median` vào vị trí `i` và chèn `z` làm con `i+1`.

```text
Nút đầy trước khi tách:

       [ 10 | 20 | 30 | 40 | 50 ]

Tách, đưa 30 lên cha:

               [ 30 ]
               /    \
        [10 | 20]  [40 | 50]
```

### 4.1. Nếu nút đầy là nút trong

Một nút trong có `2t-1` khóa sẽ có đúng `2t` con. Khi tách:

- Nút trái giữ `t` con đầu.
- Nút phải giữ `t` con cuối.
- Các con vẫn nằm trong đúng khoảng khóa sau khi median được đưa lên cha.

```text
Nút y trước khi tách (t=2):

          [10 | 20 | 30]
         /    |    |    \
        C0   C1   C2    C3

Sau khi tách, 20 được đẩy lên:

              [20]
             /    \
         [10]     [30]
         /  \     /  \
        C0  C1   C2  C3
```

Không chỉ chia khóa mà còn phải chia **con trỏ cây con**. Nếu quên chuyển các con, khóa có thể vẫn có vẻ đúng thứ tự nhưng một phần dữ liệu sẽ bị mất hoặc gắn sai khoảng.

### 4.2. Cập nhật mảng trong nút cha

Nếu nút cha đang có `r` khóa và chèn median tại chỉ số `i`:

1. Dịch các khóa từ vị trí `i` trở đi sang phải một ô.
2. Đặt median tại vị trí `i`.
3. Dịch các con từ vị trí `i+1` trở đi sang phải một ô.
4. Đặt nút phải mới vào vị trí con `i+1`.
5. Tăng số khóa của cha lên một.

Việc dịch phải thực hiện từ **cuối về đầu** để không ghi đè dữ liệu chưa được chuyển. Với mảng/vector trong một nút, chi phí dịch là `O(t)`.

## 5. Thuật toán top-down insertion

Thuật toán có hai thao tác:

- `split_child(x,i)`: tách con đầy `x.children[i]`, với điều kiện `x` chưa đầy.
- `insert_non_full(x,k)`: chèn `k` vào cây có gốc `x` mà `x` chưa đầy; trước khi đi vào con nào đầy, tách con đó.

### 5.1. Chèn vào nút lá chưa đầy

Tìm vị trí của khóa mới trong dãy khóa, dịch các khóa lớn hơn sang phải rồi đặt khóa mới:

```text
Trước: [ 10 | 20 | 40 ]
Chèn 30:

Dịch 40 sang phải
[ 10 | 20 | 30 | 40 ]
```

Ví dụ trên chỉ minh họa vị trí chèn. Nếu nút có `2t-1` khóa thì không được chèn trực tiếp. Top-down bảo đảm nút lá tới được đã chưa đầy.

### 5.2. Chèn vào nút trong

Với nút `x` có các khóa đã sắp xếp, xác định chỉ số con `i` mà khóa mới thuộc về. Nếu con đó đầy:

1. Gọi `split_child(x,i)`.
2. Median vừa đưa lên cha tạo thêm một ranh giới.
3. So sánh khóa mới với median để chọn con trái hoặc con phải của median.
4. Tiếp tục chèn vào nút con đã chọn.

Nếu khóa mới nhỏ hơn median, đi vào nút trái; nếu lớn hơn median, đi vào nút phải. Với chính sách khóa phân biệt, trường hợp bằng median đã được loại trừ.

### 5.3. Tách gốc khi gốc đầy

Gốc là trường hợp đặc biệt: không có cha để nhận median. Nếu gốc đang đầy:

1. Tạo một gốc mới `s`.
2. Đặt gốc cũ làm con duy nhất `s.children[0]`.
3. Tách con 0 của `s`.
4. Median được đưa vào `s`; hai nửa trở thành hai con.
5. Tiếp tục chèn từ gốc mới chưa đầy.

```text
Trước:

             [10 | 20 | 30]
             (gốc đầy)

Tạo gốc mới rồi tách:

                  [20]
                 /    \
              [10]    [30]

Sau đó chèn vào một trong hai nhánh.
```

Đây là lúc chiều cao cây tăng thêm đúng một mức. Vì mọi lá cũ đều ở cùng độ sâu, việc tạo gốc mới phía trên tất cả giữ nguyên tính chất mọi lá cùng độ sâu.

## 6. Pseudocode đầy đủ

Bài học dùng chính sách **khóa phân biệt**. Kiểm tra khóa tồn tại trước khi sửa cây để nếu gặp khóa trùng, thao tác trả về mà không thực hiện những lần tách không cần thiết.

```text
B_TREE_INSERT(T, k):
    if SEARCH(T.root, k) == FOUND:
        return DUPLICATE

    r = T.root

    if r has 2t - 1 keys:
        s = new empty internal node
        s.children[0] = r
        T.root = s
        SPLIT_CHILD(s, 0)

    INSERT_NON_FULL(T.root, k)
    return INSERTED


SPLIT_CHILD(x, i):
    require x is not full
    y = x.children[i]
    require y has exactly 2t - 1 keys

    z = new node with same leaf status as y
    median = y.keys[t - 1]

    z.keys = y.keys[t .. 2t - 2]
    y.keys = y.keys[0 .. t - 2]

    if y is internal:
        z.children = y.children[t .. 2t - 1]
        y.children = y.children[0 .. t - 1]

    insert median into x.keys at index i
    insert z into x.children at index i + 1


INSERT_NON_FULL(x, k):
    i = first index where x.keys[i] >= k

    if x is a leaf:
        insert k into x.keys at index i
        return

    if x.children[i] is full:
        SPLIT_CHILD(x, i)

        if k > x.keys[i]:
            i = i + 1

    INSERT_NON_FULL(x.children[i], k)
```

Ở đây thao tác tìm kiếm được chạy trước để giữ chính sách **không nhận khóa trùng**. Nếu B-tree lưu map, thay vì trả trạng thái trùng, có thể cập nhật value tương ứng; nếu lưu multiset, tăng bộ đếm của khóa. Không nên để chính sách trùng ngầm quyết định bằng vị trí chèn.

## 7. Ví dụ Python hoàn chỉnh

Cài đặt dưới đây dùng `t` là minimum degree, khóa nguyên phân biệt, danh sách Python làm vùng chứa khóa và con. Trong một B-tree thực tế, các list này tương ứng với vùng lưu trong một node/page có dung lượng cố định.

```python
from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field


@dataclass(eq=False)
class BTreeNode:
    keys: list[int] = field(default_factory=list)
    children: list[BTreeNode] = field(default_factory=list)

    @property
    def is_leaf(self) -> bool:
        return len(self.children) == 0


class BTree:
    def __init__(self, min_degree: int = 2):
        if min_degree < 2:
            raise ValueError("minimum degree must be at least 2")

        self.t = min_degree
        self.max_keys = 2 * min_degree - 1
        self.root = BTreeNode()

    def search(self, key: int) -> bool:
        node = self.root

        while True:
            i = bisect_left(node.keys, key)

            if i < len(node.keys) and node.keys[i] == key:
                return True

            if node.is_leaf:
                return False

            node = node.children[i]

    def _split_child(self, parent: BTreeNode, index: int) -> None:
        t = self.t
        child = parent.children[index]

        if len(parent.keys) >= self.max_keys:
            raise AssertionError("parent must be non-full")
        if len(child.keys) != self.max_keys:
            raise AssertionError("child must be full")

        median = child.keys[t - 1]

        right = BTreeNode(
            keys=child.keys[t:],
            children=child.children[t:],
        )

        child.keys = child.keys[:t - 1]
        if child.children:
            child.children = child.children[:t]

        parent.keys.insert(index, median)
        parent.children.insert(index + 1, right)

    def _insert_non_full(self, node: BTreeNode, key: int) -> None:
        i = bisect_left(node.keys, key)

        if node.is_leaf:
            node.keys.insert(i, key)
            return

        if len(node.children[i].keys) == self.max_keys:
            self._split_child(node, i)

            promoted = node.keys[i]
            if key == promoted:
                raise AssertionError("duplicate check should catch this")
            if key > promoted:
                i += 1

        self._insert_non_full(node.children[i], key)

    def insert(self, key: int) -> bool:
        if self.search(key):
            return False

        if len(self.root.keys) == self.max_keys:
            old_root = self.root
            self.root = BTreeNode(children=[old_root])
            self._split_child(self.root, 0)

        self._insert_non_full(self.root, key)
        return True

    def inorder(self) -> list[int]:
        result: list[int] = []

        def walk(node: BTreeNode) -> None:
            if node.is_leaf:
                result.extend(node.keys)
                return

            for i, key in enumerate(node.keys):
                walk(node.children[i])
                result.append(key)

            walk(node.children[-1])

        walk(self.root)
        return result

    def validate(self) -> bool:
        leaf_depths: set[int] = set()
        seen: set[int] = set()

        def walk(
            node: BTreeNode,
            lower: int | None,
            upper: int | None,
            depth: int,
            is_root: bool,
        ) -> None:
            if id(node) in seen:
                raise AssertionError("cycle or shared child")
            seen.add(id(node))

            count = len(node.keys)

            if count > self.max_keys:
                raise AssertionError("node has too many keys")

            if is_root:
                if count == 0:
                    if not node.is_leaf:
                        raise AssertionError("empty root must be a leaf")
                    leaf_depths.add(depth)
                    return
            elif count < self.t - 1:
                raise AssertionError("non-root node has too few keys")

            if any(node.keys[i - 1] >= node.keys[i]
                   for i in range(1, count)):
                raise AssertionError("keys are not strictly increasing")

            for key in node.keys:
                if lower is not None and key <= lower:
                    raise AssertionError("key violates lower bound")
                if upper is not None and key >= upper:
                    raise AssertionError("key violates upper bound")

            if node.is_leaf:
                leaf_depths.add(depth)
                return

            if len(node.children) != count + 1:
                raise AssertionError("internal node needs key_count + 1 children")

            for i, child in enumerate(node.children):
                child_lower = lower if i == 0 else node.keys[i - 1]
                child_upper = upper if i == count else node.keys[i]
                walk(child, child_lower, child_upper, depth + 1, False)

        walk(self.root, None, None, 0, True)

        if len(leaf_depths) != 1:
            raise AssertionError("all leaves must have the same depth")

        return True


tree = BTree(min_degree=2)

for value in [10, 20, 5, 6, 12, 30, 7, 17]:
    assert tree.insert(value)

assert tree.inorder() == [5, 6, 7, 10, 12, 17, 20, 30]
assert tree.search(17)
assert not tree.search(99)
assert not tree.insert(10)
assert tree.validate()
```

### 7.1. Đọc các phần quan trọng trong code

- `search` tìm vị trí bằng binary search trong nút, rồi trả kết quả hoặc đi xuống con tương ứng.
- `_split_child` chỉ được gọi khi cha chưa đầy và con có đúng `2t-1` khóa.
- Nút phải nhận các khóa từ chỉ số `t` trở đi; khóa ở `t-1` được đưa lên cha; nút trái giữ phần trước median.
- Với nút trong, nút phải nhận nửa sau các con từ chỉ số `t`, còn nút trái giữ `t` con đầu.
- `_insert_non_full` tách con đầy trước khi đi xuống; sau khi tách, so sánh với median mới để chọn đúng nửa.
- `insert` tách gốc trước nếu cần; gốc mới có chỗ nhận median.
- `validate` xác nhận số khóa, số con, giới hạn khóa, không có nút lặp và độ sâu đồng nhất của các lá.

Code dùng slicing và `list.insert` để minh họa thao tác. Các thao tác này có chi phí dịch/copy trong phạm vi một nút, tối đa `O(t)` phần tử; không phải một phép chèn toàn cục miễn phí.

## 8. Minh họa từng bước chèn và tách gốc

Dùng `t=2`, mỗi nút tối đa ba khóa. Chèn lần lượt:

```text
10, 20, 5, 6, 12, 30, 7, 17
```

### Bước 1–3: lấp đầy gốc

```text
Chèn 10:       [10]

Chèn 20:       [10 | 20]

Chèn 5:        [5 | 10 | 20]   (gốc đã đầy)
```

Gốc hiện có `2t-1=3` khóa. Trước khi chèn khóa thứ tư, phải tách gốc.

### Bước 4: tách gốc rồi chèn 6

Khóa giữa 10 được đưa lên gốc mới:

```text
              [10]
             /    \
           [5]    [20]

6 < 10 nên đi vào con trái:

              [10]
             /    \
         [5 | 6]  [20]
```

Gốc mới không đầy; con trái cũng chưa đầy sau tách.

### Bước 5–6: chèn 12 và 30

```text
Sau chèn 12:

              [10]
             /    \
         [5 | 6] [12 | 20]

Sau chèn 30:

              [10]
             /    \
         [5 | 6] [12 | 20 | 30]
```

Nút phải hiện đầy. Khi chèn 7, thuật toán chọn nhánh trái nên không cần tách nút phải.

### Bước 7: chèn 7

```text
              [10]
             /    \
      [5 | 6 | 7] [12 | 20 | 30]
```

### Bước 8: chèn 17, tách con phải trước khi đi xuống

Con phải đầy nên tách và đẩy 20 lên gốc:

```text
                 [10 | 20]
                /    |    \
       [5 | 6 | 7] [12]   [30]

17 nằm giữa 10 và 20 nên được chèn vào con giữa:

                 [10 | 20]
                /    |    \
       [5 | 6 | 7] [12 | 17] [30]
```

Tất cả lá vẫn ở cùng độ sâu. Mỗi nút không phải gốc có ít nhất một khóa và không nút nào vượt ba khóa.

## 9. Ví dụ C++: tách nút với mảng dung lượng cố định

Với C++, một node có thể dùng mảng cố định để phù hợp kích thước page. Ví dụ dưới đây chọn `T=3`, nghĩa là tối đa năm khóa và sáu con. Đoạn code tập trung vào thao tác tách một con đầy; hàm gọi phải bảo đảm cha chưa đầy.

```cpp
#include <array>
#include <cassert>
#include <cstddef>
#include <memory>
#include <utility>

constexpr std::size_t T = 3;
constexpr std::size_t MAX_KEYS = 2 * T - 1;

struct Node {
    bool leaf;
    std::size_t count = 0;
    std::array<int, MAX_KEYS> keys{};
    std::array<std::unique_ptr<Node>, 2 * T> children{};

    explicit Node(bool is_leaf) : leaf(is_leaf) {}
};

void split_child(Node& parent, std::size_t index) {
    assert(parent.count < MAX_KEYS);
    assert(index <= parent.count);
    assert(parent.children[index] != nullptr);

    Node& left = *parent.children[index];
    assert(left.count == MAX_KEYS);

    auto right = std::make_unique<Node>(left.leaf);
    right->count = T - 1;

    const int median = left.keys[T - 1];

    for (std::size_t j = 0; j < T - 1; ++j) {
        right->keys[j] = left.keys[j + T];
    }

    if (!left.leaf) {
        for (std::size_t j = 0; j < T; ++j) {
            right->children[j] = std::move(left.children[j + T]);
        }
    }

    left.count = T - 1;

    for (std::size_t j = parent.count + 1; j > index + 1; --j) {
        parent.children[j] = std::move(parent.children[j - 1]);
    }
    parent.children[index + 1] = std::move(right);

    for (std::size_t j = parent.count; j > index; --j) {
        parent.keys[j] = parent.keys[j - 1];
    }
    parent.keys[index] = median;
    ++parent.count;
}
```

Các điểm cần kiểm tra khi chuyển đoạn này thành thư viện:

- Mọi chỉ số `index` phải nằm trong khoảng con hiện có.
- `parent.count < MAX_KEYS` là tiền điều kiện; nếu cha đầy, phải xử lý cha trước theo chiến lược top-down.
- Nếu nút trong, các con được chuyển quyền sở hữu bằng `std::move`; không copy `unique_ptr`.
- Sau khi giảm `left.count`, những ô mảng cũ phía cuối không còn thuộc phạm vi logic. Các handle đã được chuyển là rỗng.
- Ví dụ không lưu `parent` thô trong node. Nếu thêm liên kết ngược, cần cập nhật parent của mọi con được chuyển sang nút phải.

## 10. Chứng minh split và insertion giữ bất biến

### 10.1. Thứ tự khóa sau split

Trước split, các khóa của `y` tăng dần. Median là khóa ở vị trí `t-1`:

- Mọi khóa giữ lại bên trái nhỏ hơn median.
- Mọi khóa chuyển sang phải lớn hơn median.
- Median được chèn vào cha giữa các khóa phân cách cũ.

Vì vậy thứ tự khóa của cha và hai nút con được giữ.

### 10.2. Số lượng khóa sau split

Nút đầy có `2t-1` khóa. Sau split:

- Trái giữ `t-1`.
- Một khóa được đưa lên cha.
- Phải giữ `t-1`.

Tổng số khóa không mất và không nhân đôi:

\[
(t-1)+1+(t-1)=2t-1.
\]

Hai nút mới đều đạt mức tối thiểu của nút không phải gốc và không vượt giới hạn tối đa.

### 10.3. Số lượng con sau split

Nếu nút đầy là nút trong, nó có `2t` con. Sau split:

- Nút trái giữ `t` con.
- Nút phải giữ `t` con.

Mỗi nút trong có số con bằng số khóa cộng một:

\[
t=(t-1)+1.
\]

Các khoảng khóa của con cũng được giữ vì median chia miền khóa thành hai phía.

### 10.4. Tính cân bằng theo độ sâu lá

Split một nút không tạo thêm hoặc bỏ một tầng lá. Nó thay một nút bằng hai nút **ở cùng độ sâu** và đưa median lên cha. Nếu tách gốc, gốc mới được tạo phía trên toàn bộ cây cũ, làm mọi lá tăng độ sâu cùng một đơn vị.

Do đó tính chất mọi lá cùng độ sâu được bảo toàn.

### 10.5. Vì sao insert_non_full không làm nút vượt dung lượng?

Thuật toán chỉ gọi `insert_non_full` trên một nút chưa đầy:

- Nếu là lá, thêm một khóa làm số khóa tăng tối đa từ `2t-2` lên `2t-1`.
- Nếu là nút trong, trước khi đi xuống một con đầy, tách con đó. Nút hiện tại còn chỗ để nhận median; con được chọn sau split có `t-1` khóa, chưa đầy.
- Gốc đầy được tách trước, nên lời gọi đầu tiên cũng nhận gốc chưa đầy.

Vì vậy không nút nào vượt `2t-1` khóa.

## 11. Độ phức tạp: CPU, bộ nhớ và I/O

Gọi `n` là số khóa, `t` là minimum degree. Mỗi nút có tối đa `2t-1` khóa, nên một nút chứa nhiều khóa hơn khi `t` lớn.

### 11.1. Chiều cao cây

Vì mỗi nút trong không phải gốc có ít nhất `t` con, chiều cao B-tree bị chặn bởi logarithm cơ số `t` theo số khóa:

\[
h=O(\log_t n).
\]

Tăng `t` làm giảm số tầng phải đi qua. Đây là lý do B-tree hiệu quả khi mỗi nút/page chứa được nhiều khóa.

### 11.2. Số lần truy cập nút

Một thao tác tìm kiếm hoặc chèn đi qua tối đa một đường từ gốc tới lá. Trên đường đó, mỗi nút được đọc/xử lý một số lần hằng số:

- Số nút được thăm: `O(log_t n)`.
- Nếu một nút tương ứng một page trên đĩa, số lần đọc/ghi page là `O(log_t n)`.
- Một lần chèn top-down có thể split tối đa một nút ở mỗi mức, nên số lần split là `O(log_t n)`.

### 11.3. Chi phí trong một nút

Nếu tìm vị trí khóa bằng quét tuyến tính trong node:

- So sánh trong node: `O(t)`.
- Dịch khóa/con để chèn median hoặc khóa mới: `O(t)`.

Vì có `O(log_t n)` mức, cận CPU đơn giản là:

\[
O(t\log_t n)
\]

cho một thao tác chèn với mảng khóa trong node. Nếu dùng binary search trong node, số phép so sánh có thể giảm, nhưng việc dịch mảng vẫn có thể tốn `O(t)`.

Trong hệ thống ngoài bộ nhớ, mục tiêu thường là giảm số lần I/O page; một node được chọn sao cho đọc một page chứa nhiều khóa, nhờ vậy `O(log_t n)` page access có thể quan trọng hơn số phép so sánh CPU nhỏ bên trong page.

### 11.4. Bộ nhớ

- Cây lưu `n` khóa: `O(n)`.
- Mỗi nút có tối đa `2t` liên kết con.
- Thuật toán top-down đệ quy dùng call stack `O(log_t n)`.
- Phiên bản lặp có thể giữ đường đi và chỉ số con, cũng cần `O(log_t n)` frame nếu phải quay lui.
- Một split tạo tối đa một node mới tại mức đang xử lý.

Bộ nhớ thực tế phụ thuộc dung lượng node, cách cấp phát page, metadata, con trỏ và phần trống còn lại trong mỗi node.

## 12. Top-down và bottom-up insertion

Có hai chiến lược phổ biến:

| Tiêu chí | Top-down | Bottom-up |
|---|---|---|
| Thời điểm tách | Tách con đầy trước khi đi xuống | Chèn trước, xử lý tràn khi quay lui |
| Tiền điều kiện | Cha hiện tại chưa đầy khi tách con | Có thể phải truyền trạng thái tràn lên cha |
| Tách gốc | Tách gốc trước khi bắt đầu | Có thể tạo gốc mới sau khi tràn lan lên gốc |
| Cách suy luận | Mỗi nút sắp vào đều chưa đầy | Phải xử lý chuỗi tràn khi quay lui |
| Phù hợp | Dễ cài đặt bằng một lượt đi xuống | Có thể phù hợp với thiết kế cập nhật/ghi nhận tràn khác |

Bài học chọn **top-down** vì tiền điều kiện của split rõ ràng: cha chưa đầy. Khi chèn, thuật toán không phải quay lui để sửa một chuỗi nút đã vượt dung lượng.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Dùng nhầm quy ước order và minimum degree | Tính sai số khóa tối đa/tối thiểu | Ghi rõ `t` và công thức `2t-1` |
| Đưa sai khóa median lên cha | Hai khoảng khóa bị sai | Với chỉ số 0-based, đưa khóa `t-1` lên |
| Chia mỗi nửa thành `t` khóa | Vượt tổng số khóa hoặc mất median | Mỗi nửa giữ đúng `t-1` khóa |
| Quên chia con khi tách nút trong | Mất nhánh hoặc sai khoảng | Chuyển `t` con đầu và `t` con cuối |
| Tách con khi cha đã đầy | Cha cũng vượt dung lượng | Tách gốc trước và chỉ split con của cha chưa đầy |
| Chọn nhầm nhánh sau khi split | Khóa đi vào sai khoảng | So sánh khóa mới với median vừa được đẩy lên |
| Dịch mảng từ đầu sang cuối | Ghi đè khóa/con chưa chuyển | Dịch từ cuối về vị trí chèn |
| Tách nút lá nhưng tạo con giả | Sai trạng thái leaf/internal | Nút phải giữ cùng trạng thái lá với nút trái |
| Không xử lý khóa trùng | Có thể chèn trùng hoặc sai invariant | Chọn map/multiset/unique-key policy |
| Chỉ kiểm tra số khóa, không kiểm tra độ sâu lá | Có thể chấp nhận cây mất cân bằng | Xác minh tất cả lá cùng độ sâu |
| Nghĩ một split luôn tăng chiều cao | Mọi split bị hiểu sai | Chỉ split gốc mới thêm một tầng cho toàn cây |
| Dùng binary-tree intuition cho B-tree | Bỏ sót nhiều con và khoảng khóa | Một node r khóa có r+1 con |

## 14. Trường hợp biên cần kiểm tra

- **Cây rỗng:** gốc là lá không khóa; chèn khóa đầu tiên tạo gốc một khóa.
- **Gốc đầy:** phải tạo gốc mới và split con 0 trước khi insert.
- **Con đầy ở vị trí đầu/cuối:** dịch mảng con và khóa phải xử lý đúng biên.
- **Split nút lá:** hai node sau split đều là lá và không có danh sách con.
- **Split nút trong:** cả hai nửa có đúng `t` con.
- **Khóa mới nhỏ hơn median:** đi trái; lớn hơn median: đi phải.
- **Khóa trùng median:** với unique-key policy, phát hiện trước khi sửa cây hoặc cập nhật giá trị theo hợp đồng.
- **Gốc có một khóa và hai con:** đây là gốc nội bộ hợp lệ.
- **Nút không phải gốc chỉ có `t-1` khóa:** hợp lệ, không được coi là thiếu khóa.
- **Nút có `2t-1` khóa:** đầy nhưng vẫn hợp lệ; chỉ split khi chuẩn bị đi vào hoặc theo chiến lược bảo trì được chọn.

## 15. Khi nào B-tree phù hợp?

B-tree phù hợp khi:

- Dữ liệu lớn hơn bộ nhớ chính hoặc nằm trên SSD/HDD.
- Đọc/ghi theo page/block; giảm số tầng và số I/O quan trọng.
- Cần duy trì thứ tự khóa và hỗ trợ tìm kiếm theo khoảng.
- Mỗi node có thể chứa nhiều khóa, giảm số con trỏ và độ sâu cây.
- Chèn/xóa động cần được xử lý mà vẫn giữ các giới hạn occupancy.

Một BST nhị phân có thể có chiều cao logarithm nếu cân bằng, nhưng thường mỗi nút chỉ chứa một khóa; đường đi qua nhiều nút có thể dẫn tới nhiều lần truy cập bộ nhớ/page. B-tree gom nhiều khóa vào một nút nên giảm số lần truy cập tầng.

Nếu dữ liệu hoàn toàn nằm trong RAM và workload chủ yếu là tra cứu khóa đơn không cần thứ tự, hash table có thể là lựa chọn khác. Nếu cần thứ tự và dữ liệu nhỏ hơn, AVL/Red–Black Tree có thể phù hợp. B-tree là lựa chọn có chủ đích cho **nhiều khóa mỗi nút và chi phí I/O**.

## 16. Bài tập tự luyện và gợi ý

**Bài 1 — Công thức dung lượng.** Với minimum degree `t=4`, một nút có tối đa bao nhiêu khóa và bao nhiêu con? Nút không phải gốc có tối thiểu bao nhiêu khóa?

*Gợi ý:* Tối đa 7 khóa, 8 con; tối thiểu 3 khóa.

**Bài 2 — Tìm median.** Nút đầy với `t=3` có khóa `[2, 5, 8, 11, 14]`. Khóa nào được đưa lên cha? Hai nửa giữ những khóa nào?

*Gợi ý:* Chỉ số `t-1=2`, median 8; trái `[2,5]`, phải `[11,14]`.

**Bài 3 — Chia con.** Nút trong đầy với `t=2` có ba khóa và bốn con `[C0,C1,C2,C3]`. Sau split, mỗi nửa giữ những con nào?

*Gợi ý:* Trái giữ C0,C1; phải giữ C2,C3.

**Bài 4 — Vì sao cha chưa đầy?** Nếu cha đã có `2t-1` khóa và nhận thêm median từ split, điều gì xảy ra?

*Gợi ý:* Cha vượt dung lượng. Top-down tránh tình huống này bằng cách split gốc trước và chỉ split con dưới một cha chưa đầy.

**Bài 5 — Tách gốc.** Gốc đầy `[10,20,30]` với `t=2`. Hãy vẽ cây ngay sau khi tạo gốc mới và split, trước khi chèn khóa tiếp theo.

*Gợi ý:* Gốc mới `[20]`, con trái `[10]`, con phải `[30]`.

**Bài 6 — Chọn nhánh.** Cha có khóa `[20,40]` sau một split. Khóa mới 35 thuộc con nào?

*Gợi ý:* Nằm giữa 20 và 40, đi vào con chỉ số 1.

**Bài 7 — Thứ tự dịch mảng.** Khi chèn median vào giữa mảng khóa của cha, vì sao phải dịch từ cuối về đầu?

*Gợi ý:* Dịch từ đầu sẽ ghi đè phần tử chưa được chuyển; đi ngược giữ dữ liệu cũ.

**Bài 8 — Bất biến số con.** Một nút trong có 4 khóa. Nó phải có bao nhiêu con? Nếu có 4 con thì sai ở đâu?

*Gợi ý:* 5 con; luôn có số con bằng số khóa cộng một.

**Bài 9 — Độ sâu lá.** Vì sao tách một nút con không làm các lá của nhánh đó sâu thêm một mức, nhưng tách gốc làm mọi lá sâu thêm một mức?

*Gợi ý:* Split con thay một node bằng hai node cùng độ sâu; split gốc tạo một tầng cha mới phía trên toàn cây.

**Bài 10 — Khóa trùng.** Nếu B-tree là map và khóa 17 đã tồn tại, thao tác insert nên làm gì?

*Gợi ý:* Trả trạng thái duplicate hoặc cập nhật value theo API; không tạo thêm một khóa 17 nếu invariant yêu cầu khóa phân biệt.

**Bài 11 — Độ phức tạp.** Vì sao số node được thăm trong một lần tìm/chèn là `O(log_t n)`?

*Gợi ý:* Mỗi nút trong không phải gốc có ít nhất t con, nên số mức tăng logarithm cơ số t theo số khóa.

**Bài 12 — CPU trong node.** Nếu tìm vị trí bằng quét tuyến tính, chi phí trong một node là bao nhiêu? Vì sao tổng có thể ghi là `O(t log_t n)`?

*Gợi ý:* O(t) so sánh/dịch trong node, nhân O(log_t n) mức.

**Bài 13 — Page I/O.** Vì sao node có nhiều khóa giúp B-tree giảm I/O trên đĩa?

*Gợi ý:* Một lần đọc page mang nhiều khóa và nhiều nhánh; cây thấp hơn nên cần ít page access hơn.

**Bài 14 — Top-down và bottom-up.** Nêu khác biệt cốt lõi về thời điểm split.

*Gợi ý:* Top-down split con đầy trước khi đi vào; bottom-up xử lý overflow sau khi chèn và quay lui.

**Bài 15 — Mô phỏng.** Với `t=2`, chèn `[10,20,5,6,12,30,7,17]`. Vẽ cây sau từng lần chèn và xác định thời điểm split gốc, split con.

*Gợi ý:* Gốc đầy sau khi chèn 5, 10, 20; split gốc trước khi chèn 6; split con phải trước khi chèn 17. Kết quả inorder `[5,6,7,10,12,17,20,30]`.

**Bài 16 — Thiết kế.** Một hệ thống lưu hàng triệu bản ghi theo khóa, đọc theo khoảng và truy cập page theo block. Vì sao B-tree thường hợp lý hơn BST nhị phân?

*Gợi ý:* Nhiều khóa trên một node/page làm giảm chiều cao và số I/O; vẫn duy trì thứ tự để tìm theo khoảng.

---

**Điểm cần nắm:** B-tree theo minimum degree `t` cho phép tối đa `2t-1` khóa mỗi nút. Khi một con đầy, **đẩy khóa median ở chỉ số `t-1` lên cha**, giữ `t-1` khóa ở mỗi nửa và chia đều các con nếu nút trong. Top-down insertion luôn tách gốc đầy trước, rồi tách từng con đầy **trước khi đi xuống**, vì vậy cha nhận median luôn còn chỗ và nút lá cuối cùng chưa đầy. Bất biến thứ tự, occupancy và độ sâu lá được giữ; chiều cao là `O(log_t n)`, số page access tìm/chèn cùng bậc, còn công việc dịch khóa trong một node tối đa `O(t)`. Xác định chính sách khóa trùng và quy ước minimum degree ngay từ đầu để tránh nhầm với định nghĩa order khác.
