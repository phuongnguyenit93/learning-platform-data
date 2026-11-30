# Sao chép đường đi trong cây khi cập nhật một khóa

Một cây tìm kiếm có thể được cập nhật theo cách thông thường: đi từ gốc tới khóa cần thay đổi rồi sửa các con trỏ trên đường đi. Cách đó nhanh và tiết kiệm cấp phát, nhưng mọi biến đang giữ cùng root sẽ nhìn thấy trạng thái mới. Nếu cần giữ snapshot cũ để undo, truy vấn lịch sử hoặc cho nhiều tác vụ đọc những phiên bản khác nhau, ta cần một cách cập nhật khác.

**Path copying (sao chép đường đi)** là kỹ thuật tạo phiên bản cây mới bằng cách chỉ tạo lại các node trên đường từ root tới vị trí cập nhật. Những subtree không nằm trên đường đi được chia sẻ nguyên vẹn với phiên bản cũ. Vì node được chia sẻ phải bất biến, việc một phiên bản mới tham chiếu lại subtree cũ không làm thay đổi lịch sử.

Với cây có chiều cao h, một thao tác cập nhật thường tạo O(h) node mới. Nếu cây được cân bằng, h=O(log n), nên một cập nhật chỉ cần tạo O(log n) node thay vì sao chép toàn bộ O(n) node. Với BST không cân bằng, h có thể là O(n); path copying vẫn đúng nhưng không tự làm cây cân bằng.

Bài thuộc chương **Bất biến và phiên bản** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **sao chép đường đi trong cây khi cập nhật một khóa**, bao gồm insert, delete, successor, structural sharing, quản lý root của các phiên bản và đánh đổi về chi phí.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao cập nhật cây tại chỗ làm mất trạng thái của phiên bản cũ.
2. Mô tả path copying và xác định node nào cần tạo lại.
3. Phân biệt node mới trên đường cập nhật với subtree được chia sẻ.
4. Duy trì BST invariant khi tạo root mới.
5. Cài đặt insert bất biến, kể cả trường hợp khóa đã tồn tại.
6. Cài đặt delete bất biến cho node không có con, một con hoặc hai con.
7. Dùng successor và delete-min để xóa node có hai con.
8. Theo dõi metadata như subtree size trong các node mới.
9. Phân tích số node cấp phát theo chiều cao h.
10. Giải thích vì sao cây cân bằng giúp path copying có chi phí O(log n).
11. Nhận diện path copying trong AVL/red-black tree và vai trò của rotation.
12. Quản lý nhiều root, snapshot, nhánh lịch sử và vòng đời phiên bản.

## 2. Bài toán: cập nhật nhưng vẫn giữ phiên bản cũ

Giả sử cây tìm kiếm ban đầu chứa các khóa 1, 3, 6, 8, 10, 12, 14:

```text
             8
           /   \
          3     12
         / \   /  \
        1   6 10  14
```

Nếu chương trình sửa trực tiếp cây để thêm khóa 4, root cũ cũng dẫn tới trạng thái đã có 4. Một snapshot trước cập nhật không còn tồn tại.

Path copying tạo root mới. Các node trên đường đi tới vị trí của khóa 4 được tạo lại; subtree không bị ảnh hưởng được dùng chung:

```text
Phiên bản V0:                 Phiên bản V1:
             8                            8'
           /   \                        /    \
          3     12                     3'     12
         / \   /  \                   / \    /  \
        1   6 10  14                 1   6' 10  14
                                          /
                                         4

Node 8 và 3 được tạo mới.
Node 6 được tạo mới để trỏ tới node 4.
Node 1 và toàn bộ cây con gốc 12 được chia sẻ.
V0 vẫn là cây ban đầu.
```

Dấu nháy đơn trong hình biểu thị node mới, không phải khóa khác. Các node không có dấu nháy là những node cũ được dùng chung giữa hai phiên bản.

## 3. Root là định danh của một phiên bản

Với cấu trúc persistent, trạng thái cây được xác định bởi root. Một biến giữ root của phiên bản V0; sau cập nhật, hàm trả về root V1:

```python
v0 = root
v1 = insert(v0, 4)

# v0 vẫn trỏ tới cây trước cập nhật.
# v1 trỏ tới cây mới.
```

Không cần sao chép root cũ hoặc sửa nó. Root mới là một node khác, còn các con của nó có thể là node mới hoặc node cũ được chia sẻ. Nếu cập nhật không làm thay đổi tập khóa, hàm có thể trả lại chính root ban đầu.

## 4. Path copying hoạt động như thế nào?

Với thao tác tìm kiếm đi qua đường:

\[
root\rightarrow v_1\rightarrow v_2\rightarrow\cdots\rightarrow v_h,
\]

ta thực hiện:

1. Đọc các node cũ theo quy tắc tìm kiếm.
2. Tại vị trí thay đổi, tạo node mới biểu diễn kết quả.
3. Khi quay lui, tạo node cha mới với một con trỏ tới nhánh mới.
4. Gắn con còn lại bằng subtree cũ vì nhánh đó không thay đổi.
5. Trả root mới; không sửa bất kỳ node cũ nào.

```text
              root cũ
                 |
              node A
                 |
              node B
                 |
          vị trí cập nhật

Quay lui:
node mới B' -> node mới A' -> root mới

Nhánh không đổi ở mỗi mức vẫn trỏ tới subtree cũ.
```

Kỹ thuật này còn được gọi là **copy-on-path**. Nó là một cách thực hiện persistent update bằng structural sharing.

## 5. Điều kiện tiên quyết: node phải bất biến

Giả sử hai phiên bản cùng tham chiếu một subtree T. Nếu node trong T có thể bị sửa, cập nhật phiên bản V1 có thể làm thay đổi cả V0. Khi đó việc chia sẻ không còn an toàn.

Một node bất biến thường có:

- Khóa hoặc giá trị được cố định.
- Con trái và con phải được cố định sau khi tạo.
- Metadata như height hoặc subtree size được tính lúc tạo.
- Không có API công khai cho phép sửa các field sau đó.

Node mới được tạo với đầy đủ field ngay từ đầu. Nếu cần thay đổi một child hoặc metadata, ta tạo node cha mới thay vì gán lại field của node cũ.

## 6. BST invariant cần được giữ nguyên

Với các khóa phân biệt và thứ tự tăng thông thường:

- Mọi khóa trong cây con trái của node x nhỏ hơn x.
- Mọi khóa trong cây con phải của node x lớn hơn x.
- Cả hai cây con cũng phải thỏa BST invariant.

Path copying không thay đổi quy tắc thứ tự. Nó chỉ thay đổi cách xây trạng thái mới. Sau mỗi insert hoặc delete, root mới phải đại diện cho một BST hợp lệ; root cũ vẫn đại diện cho BST trước đó.

Nếu ứng dụng cho phép khóa trùng, phải xác định quy ước trước: bỏ qua khóa trùng, đếm multiplicity tại node hoặc đặt khóa trùng về một phía. Ví dụ trong bài dùng **set semantics**: mỗi khóa chỉ xuất hiện một lần.

## 7. Insert bất biến: tạo node khi quay lui

Để chèn khóa x:

1. Nếu gặp cây rỗng, tạo node lá mới.
2. Nếu x bằng khóa node hiện tại, không có thay đổi; trả lại node cũ.
3. Nếu x nhỏ hơn, đệ quy chèn vào cây con trái.
4. Nếu cây con trái không đổi, trả node cũ.
5. Nếu cây con trái đổi, tạo node mới với con trái mới và con phải cũ.
6. Trường hợp x lớn hơn làm tương tự ở cây con phải.

Mã giả:

```text
INSERT(node, x):
    if node is NIL:
        return NEW_NODE(x)

    if x == node.key:
        return node

    if x < node.key:
        new_left = INSERT(node.left, x)
        if new_left is node.left:
            return node
        return NEW_NODE(node.key, new_left, node.right)

    new_right = INSERT(node.right, x)
    if new_right is node.right:
        return node
    return NEW_NODE(node.key, node.left, new_right)
```

Mỗi lần quay lui qua một node trên đường tìm kiếm, ta tạo node thay thế. Nhánh không được đi tới vẫn dùng tham chiếu cũ.

## 8. Ví dụ insert theo từng phiên bản

Bắt đầu với V0:

```text
V0:
       8
      / \
     3  12
```

Chèn 5 tạo V1:

```text
V1:
       8'
      /  \
     3'  12
       \
        5

V0 vẫn:
       8
      / \
     3  12
```

Node 12 được chia sẻ. Root 8 và node 3 phải được tạo lại vì liên kết con trái của chúng trong phiên bản mới dẫn tới đường mới.

Nếu chèn lại khóa 5 vào V1, tập khóa không đổi. Một implementation set có thể trả lại cùng root V1, không tạo thêm node.

## 9. Delete bất biến: ba trường hợp

Xóa khóa x vẫn tìm node theo BST. Khi tới node cần xóa, có ba trường hợp:

**Không có con:** thay node bằng cây rỗng.

**Có đúng một con:** thay node bằng chính subtree con đó. Không cần sao chép subtree con vì nó không thay đổi.

**Có hai con:** chọn successor (khóa nhỏ nhất trong cây con phải) hoặc predecessor (khóa lớn nhất trong cây con trái). Ví dụ dùng successor:

1. Lấy khóa successor.
2. Xóa successor khỏi cây con phải.
3. Tạo node mới chứa khóa successor, con trái cũ và cây con phải mới.

Các node trên đường từ root tới node bị xóa được tạo lại khi quay lui. Đường từ node cần xóa tới successor cũng có thể cần tạo lại.

## 10. Vì sao successor phù hợp?

Successor là khóa nhỏ nhất lớn hơn khóa hiện tại. Với node x có hai con:

- Mọi khóa ở cây con trái nhỏ hơn x.
- Mọi khóa ở cây con phải lớn hơn x.
- Successor là khóa nhỏ nhất trong cây con phải.

Thay x bằng successor không vi phạm thứ tự BST: mọi khóa bên trái vẫn nhỏ hơn successor, còn mọi khóa còn lại trong cây con phải lớn hơn successor.

Successor không có con trái. Nó có thể không có con phải hoặc có một con phải; vì vậy xóa successor đơn giản thành thay nó bằng cây con phải của chính nó.

## 11. Xóa successor bằng delete-min

Hàm delete-min tìm node trái nhất trong cây:

- Nếu node hiện tại không có con trái, trả về cây con phải của nó.
- Nếu còn con trái, đệ quy xóa min ở cây con trái rồi tạo node mới cho đường quay lui.

Mã giả:

```text
DELETE_MIN(node):
    if node.left is NIL:
        return node.right

    new_left = DELETE_MIN(node.left)
    return NEW_NODE(node.key, new_left, node.right)
```

Đây cũng là path copying. Các node trên đường tới min được tạo lại; các cây con phải dọc đường được chia sẻ.

## 12. Cập nhật giá trị tại một khóa

Với map lưu cặp khóa-giá trị, thay giá trị của khóa x có cùng mẫu:

1. Tìm x theo BST.
2. Tạo node mới tại vị trí x với value mới và giữ hai subtree cũ.
3. Tạo lại từng node cha trên đường quay lui.
4. Chia sẻ mọi subtree ngoài đường đi.

Nếu khóa không tồn tại, API có thể trả lỗi, trả root cũ hoặc thực hiện insert tùy hợp đồng. Không nên âm thầm trộn semantics update và insert nếu ứng dụng cần phân biệt.

Với set chỉ lưu khóa, cập nhật một khóa thường được biểu diễn bằng delete cũ rồi insert khóa mới. Cách này tạo tối đa hai đường cập nhật và có thể tạo nhiều node hơn một thao tác chuyên biệt.

## 13. Metadata phải được tạo lại cùng node

Node cây thường lưu thêm metadata:

- size: số node trong subtree.
- height: chiều cao subtree.
- sum: tổng giá trị subtree.
- min hoặc max: cực trị trong subtree.
- hash: hash nội dung subtree.

Khi tạo node mới, phải tính metadata từ giá trị node và metadata của hai con mới:

\[
size(v)=1+size(v.left)+size(v.right).
\]

Nếu dùng node cũ cho subtree không đổi, metadata của subtree đó vẫn hợp lệ và được chia sẻ cùng node. Không được sửa metadata trên node cũ sau khi tạo phiên bản mới.

Ví dụ, nếu một node cha mới trỏ tới con trái mới và con phải cũ, size phải tính từ cả hai child này, không sao chép mù metadata của node cha cũ.

## 14. Cài đặt Python: persistent BST

Ví dụ sau cài một persistent BST theo set semantics. Node dùng dataclass frozen; field size được tính lúc tạo. Các thao tác insert và delete trả root mới và chia sẻ subtree không đổi.

```python
from dataclasses import dataclass
from typing import Iterator, Optional


@dataclass(frozen=True)
class Node:
    key: int
    left: Optional["Node"] = None
    right: Optional["Node"] = None
    size: int = 1


def size(node: Optional[Node]) -> int:
    return 0 if node is None else node.size


def make_node(
    key: int,
    left: Optional[Node] = None,
    right: Optional[Node] = None,
) -> Node:
    return Node(
        key=key,
        left=left,
        right=right,
        size=1 + size(left) + size(right),
    )


def contains(root: Optional[Node], key: int) -> bool:
    node = root
    while node is not None:
        if key == node.key:
            return True
        node = node.left if key < node.key else node.right
    return False


def insert(root: Optional[Node], key: int) -> Node:
    if root is None:
        return make_node(key)

    if key == root.key:
        return root

    if key < root.key:
        new_left = insert(root.left, key)
        if new_left is root.left:
            return root
        return make_node(root.key, new_left, root.right)

    new_right = insert(root.right, key)
    if new_right is root.right:
        return root
    return make_node(root.key, root.left, new_right)


def minimum(root: Node) -> Node:
    node = root
    while node.left is not None:
        node = node.left
    return node


def delete_min(root: Node) -> Optional[Node]:
    if root.left is None:
        return root.right

    new_left = delete_min(root.left)
    return make_node(root.key, new_left, root.right)


def delete(root: Optional[Node], key: int) -> Optional[Node]:
    if root is None:
        return None

    if key < root.key:
        new_left = delete(root.left, key)
        if new_left is root.left:
            return root
        return make_node(root.key, new_left, root.right)

    if key > root.key:
        new_right = delete(root.right, key)
        if new_right is root.right:
            return root
        return make_node(root.key, root.left, new_right)

    # Found the node to remove.
    if root.left is None:
        return root.right
    if root.right is None:
        return root.left

    successor = minimum(root.right)
    new_right = delete_min(root.right)
    return make_node(successor.key, root.left, new_right)


def inorder(root: Optional[Node]) -> Iterator[int]:
    if root is None:
        return
    yield from inorder(root.left)
    yield root.key
    yield from inorder(root.right)


def rank(root: Optional[Node], key: int) -> int:
    """Count keys strictly smaller than key."""
    result = 0
    node = root
    while node is not None:
        if key <= node.key:
            node = node.left
        else:
            result += 1 + size(node.left)
            node = node.right
    return result


def select(root: Optional[Node], index: int) -> int:
    """Return the zero-based index-th smallest key."""
    if index < 0 or index >= size(root):
        raise IndexError("index out of range")

    node = root
    while node is not None:
        left_size = size(node.left)
        if index < left_size:
            node = node.left
        elif index == left_size:
            return node.key
        else:
            index -= left_size + 1
            node = node.right
    raise AssertionError("invalid subtree sizes")


def validate(root: Optional[Node], low=None, high=None) -> int:
    """Check BST ordering and stored subtree sizes; return actual size."""
    if root is None:
        return 0
    if low is not None and root.key <= low:
        raise AssertionError("BST lower-bound invariant violated")
    if high is not None and root.key >= high:
        raise AssertionError("BST upper-bound invariant violated")

    left_size = validate(root.left, low, root.key)
    right_size = validate(root.right, root.key, high)
    actual = 1 + left_size + right_size
    if root.size != actual:
        raise AssertionError("subtree size metadata is incorrect")
    return actual
```

Hàm validate kiểm tra thứ tự BST và metadata size. Nó là tiện ích minh họa để kiểm tra bất biến khi phát triển; bài này không chạy vòng kiểm thử hoặc Content QA chuyên môn theo phạm vi STEP 4.

## 15. Tạo và giữ nhiều phiên bản

Mỗi root là một snapshot độc lập:

```python
v0 = None
for key in [8, 3, 12, 1, 6, 10, 14]:
    v0 = insert(v0, key)

v1 = insert(v0, 4)
v2 = delete(v0, 3)
v3 = insert(v1, 5)

print(list(inorder(v0)))
# [1, 3, 6, 8, 10, 12, 14]

print(list(inorder(v1)))
# [1, 3, 4, 6, 8, 10, 12, 14]

print(list(inorder(v2)))
# [1, 6, 8, 10, 12, 14]

print(list(inorder(v3)))
# [1, 3, 4, 5, 6, 8, 10, 12, 14]
```

V1 và V2 cùng được tạo từ V0, nên chúng là hai nhánh lịch sử độc lập. V3 tiếp tục phát triển từ V1. Không có thao tác nào sửa root hoặc node thuộc các phiên bản trước.

## 16. Nhìn thấy structural sharing bằng identity

Với ví dụ insert khóa 4 vào cây ban đầu, cây con phải gốc 12 không đổi. Ta có thể kiểm tra hai root cùng trỏ tới node đó:

```python
assert v1.right is v0.right
assert v1.left is not v0.left
```

Identity là bằng chứng trực quan trong ví dụ này, không phải API mà chương trình nghiệp vụ nên phụ thuộc. Hợp đồng quan trọng là các node được chia sẻ không bị sửa và cả hai root vẫn biểu diễn đúng nội dung.

## 17. Xóa node có hai con: theo dõi đường sao chép

Xét xóa khóa 3 khỏi cây ban đầu:

```text
Trước:
             8
           /   \
          3     12
         / \   /  \
        1   6 10  14

Successor của 3 là 6.

Sau:
             8'
           /    \
          6'    12
         /      / \
        1      10 14

Node 8 và node thay thế 3 bằng 6 được tạo mới.
Node 1 và subtree gốc 12 được chia sẻ.
Node 6 cũ bị loại khỏi đường mới.
```

Trong trường hợp tổng quát, nếu successor nằm sâu hơn một mức trong cây con phải, delete_min tạo lại các node trên đường đi tới successor. Các nhánh không liên quan trên đường đó tiếp tục được chia sẻ.

## 18. Chi phí số node mới

Gọi h là số node trên đường tìm kiếm từ root tới vị trí thao tác.

| Trường hợp | Node mới xấp xỉ | Ghi chú |
|---|---:|---|
| Insert vào cây rỗng | 1 | Tạo root mới |
| Insert khóa mới | O(h) | Node lá mới và node cha trên đường quay lui |
| Insert khóa đã tồn tại | 0 | Trả lại root cũ |
| Delete khóa không tồn tại | 0 | Có thể trả lại root cũ nếu phát hiện không đổi |
| Delete node lá | O(h) | Bỏ lá, tạo lại các node tổ tiên |
| Delete node có một con | O(h) | Thay bằng child, tạo lại tổ tiên |
| Delete node có hai con | O(h) | Tạo lại đường tìm node và đường tới successor |

Các cận trên tính số node được cấp phát cho một cập nhật; không tính các object phụ trợ như stack đệ quy hoặc iterator. Nếu cấu trúc có metadata và balancing, số node mới vẫn thường tỷ lệ với số node trên đường cập nhật, cộng một số node cố định cho mỗi phép xoay.

## 19. Chi phí theo chiều cao cây

Với BST bất kỳ:

\[
T_{search}=O(h),\qquad
T_{update}=O(h),\qquad
N_{new}=O(h).
\]

Trong trường hợp xấu nhất, BST chèn khóa tăng dần có thể thành danh sách:

\[
h=O(n).
\]

Khi đó path copying vẫn phải tạo O(n) node mới cho một cập nhật ở cuối cây. Path copying không phải thuật toán cân bằng.

Với AVL hoặc red-black tree, chiều cao được giữ O(log n), nên search và update thường O(log n), đồng thời số node mới do path copying cũng O(log n).

## 20. Cây cân bằng: path copying đi cùng rotation

Trong AVL tree, sau insert hoặc delete, một node có thể mất cân bằng. Rotation thay đổi một số liên kết cục bộ. Với node bất biến, rotation cũng phải tạo node mới:

```text
Trước rotate-right:
          y                 x
         / \               / \
        x   C     --->     A   y
       / \                   / \
      A   B                 B   C

Sau rotation:
  node y' mới dùng B và C
  node x' mới dùng A và y'
  subtree A, B, C được chia sẻ nếu không đổi.
```

Mã giả tạo node mới:

```python
def rotate_right(y):
    x = y.left
    if x is None:
        raise ValueError("right rotation requires a left child")

    new_y = make_node(y.key, x.right, y.right)
    return make_node(x.key, x.left, new_y)


def rotate_left(x):
    y = x.right
    if y is None:
        raise ValueError("left rotation requires a right child")

    new_x = make_node(x.key, x.left, y.left)
    return make_node(y.key, new_x, y.right)
```

Đoạn mã giả định make_node tính metadata phù hợp. Với AVL thực tế, node còn lưu height và make_node phải tính lại height; sau đó thuật toán cân bằng kiểm tra balance factor và có thể thực hiện double rotation. Không được xoay bằng cách gán child trên node cũ vì thao tác đó sửa node cũ và phá phiên bản trước.

## 21. Path copying trong red-black tree

Red-black tree duy trì cân bằng bằng màu node, recoloring và rotation. Phiên bản persistent cần tạo node mới khi:

- Đổi màu node trên đường cập nhật.
- Thay đổi liên kết do rotation.
- Thay root sau khi tái cân bằng.

Các subtree không đổi vẫn có thể chia sẻ. Một số thuật toán persistent red-black tree tổ chức thao tác theo cách khác BST thông thường để giảm số node phải tạo; chi tiết phụ thuộc biến thể.

Điểm cốt lõi không đổi: mọi node có thể quan sát từ root cũ phải giữ nguyên; mọi thay đổi phải được biểu diễn trong các node mới của root mới.

## 22. Path copying và copy toàn cây

| Tiêu chí | Sao chép toàn cây | Path copying |
|---|---|---|
| Số node mới cho một update | O(n) | O(h) |
| Node không đổi | Bị sao chép lại | Được chia sẻ |
| Phiên bản cũ | Giữ nguyên | Giữ nguyên |
| Độ phức tạp triển khai | Đơn giản hơn | Cần cẩn thận khi dựng node quay lui |
| Bộ nhớ nhiều phiên bản | Tăng nhanh theo số snapshot | Tận dụng phần cấu trúc chung |

Copy toàn cây có thể phù hợp với cây nhỏ, snapshot ít hoặc khi cần cô lập toàn bộ object graph. Path copying phù hợp khi cập nhật cục bộ và nhiều phiên bản cùng tồn tại.

## 23. Path copying và cập nhật tại chỗ

| Tiêu chí | Mutable BST | Persistent BST |
|---|---|---|
| Cập nhật | Sửa node và liên kết hiện tại | Trả root mới |
| Snapshot cũ | Không còn nếu không copy trước | Vẫn truy cập được |
| Cấp phát | Thường ít node mới | O(h) node cho update thay đổi |
| Chia sẻ đọc | Cần đồng bộ nếu có ghi đồng thời | Node bất biến thuận lợi cho đọc chung |
| Undo/branching | Cần log hoặc bản sao riêng | Giữ root cũ làm phiên bản |

Mutable tree thường phù hợp khi chỉ cần trạng thái hiện tại và tối ưu cấp phát. Persistent tree hữu ích khi lịch sử và snapshot là yêu cầu chính.

## 24. Quản lý vòng đời phiên bản

Structural sharing tiết kiệm bộ nhớ nhưng không có nghĩa phiên bản cũ miễn phí. Nếu chương trình giữ mọi root, mọi node còn truy cập được từ bất kỳ root nào vẫn phải tồn tại.

Một số chiến lược:

- Chỉ giữ root hiện tại và một số snapshot gần nhất.
- Giữ checkpoint định kỳ, bỏ các root trung gian không còn cần.
- Gắn thời hạn hoặc chính sách retention cho lịch sử.
- Dùng garbage collector hoặc reference counting để thu hồi node không còn được root nào tham chiếu.

Khi root của một phiên bản bị bỏ, các node chỉ được phiên bản đó sử dụng có thể được thu hồi. Node được nhiều phiên bản chia sẻ chỉ được thu hồi khi không còn root hay node sống nào tham chiếu tới chúng.

## 25. Nhiều phiên bản tạo thành DAG

Một phiên bản riêng lẻ có hình dạng cây. Nhưng khi gom các node của nhiều phiên bản persistent vào một đồ thị, các node dùng chung có nhiều đường đi tham chiếu từ các root khác nhau. Hợp của chúng là một **DAG** (directed acyclic graph), không còn là một cây độc lập duy nhất.

```text
       root V0          root V1
          |                |
        node A'          node A''
          |                |
          +------ shared subtree T
                         / \
                        B   C
```

Đồ thị vẫn không có chu trình nếu mỗi node chỉ trỏ tới các subtree được tạo trước đó và không có liên kết ngược. Việc chia sẻ tạo nhiều cha tham chiếu tới cùng một node, nhưng không làm thay đổi quan hệ thứ tự trong từng phiên bản.

## 26. Snapshot và truy vấn đồng thời

Một lợi ích lớn của path copying là reader có thể giữ root cũ trong khi writer xây root mới. Reader không cần thấy trạng thái nửa cập nhật vì node cũ không bị sửa.

Một mô hình công bố phiên bản:

1. Writer đọc root hiện tại.
2. Writer tạo root mới hoàn toàn từ node bất biến.
3. Sau khi xây xong, writer công bố root mới qua cơ chế đồng bộ phù hợp.
4. Reader đang giữ root cũ tiếp tục đọc snapshot cũ.
5. Reader mới nhận root mới sẽ đọc snapshot mới.

Bất biến loại bỏ nhu cầu khóa chỉ để ngăn sửa node được chia sẻ, nhưng không tự giải quyết mọi vấn đề đồng thời. Việc công bố root, cập nhật biến tham chiếu và thu hồi bộ nhớ phải tuân theo memory model của ngôn ngữ/runtime.

## 27. Những giới hạn của path copying

- Nếu cây không cân bằng, đường cập nhật dài O(n).
- Một update có thể cấp phát O(h) node và tạo áp lực cho allocator/garbage collector.
- Giữ nhiều root làm sống lâu các subtree được chia sẻ.
- Metadata phải được tính lại chính xác trên mọi node mới.
- Các thao tác thay đổi nhiều vùng xa nhau có thể tạo nhiều đường mới và tăng chi phí.
- Cấu trúc có node mutable bên trong (ví dụ value là list) vẫn có thể làm phiên bản cũ thay đổi ngoài ý muốn.
- Cây có parent pointer hoặc liên kết ngược cần thiết kế lại vì node cha mới không thể sửa parent của subtree cũ đang được chia sẻ.

Path copying hoạt động tự nhiên nhất với cấu trúc hướng từ root xuống các node con và không có liên kết ngược mutable.

## 28. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Sửa child của node cũ | Phiên bản trước thay đổi | Tạo node cha mới |
| Sao chép toàn bộ cây mỗi lần | Tốn O(n) node dù chỉ đổi một khóa | Chỉ copy đường root-to-update |
| Copy đường đi nhưng dùng node con mutable | Phiên bản mới có thể làm hỏng phiên bản cũ | Node được chia sẻ phải bất biến |
| Quên tạo lại một tổ tiên | Root mới không trỏ tới thay đổi sâu bên dưới | Quay lui và dựng lại toàn bộ đường đi |
| Không cập nhật subtree size/height | Rank, select hoặc balancing cho kết quả sai | Tính metadata từ các con mới |
| Xóa node hai con bằng cách nối tùy ý | Vi phạm BST ordering | Dùng successor/predecessor và xóa node thay thế |
| Copy cả subtree không đổi | Mất lợi ích structural sharing | Tái sử dụng root subtree cũ |
| Duplicate insert vẫn tạo node | Tốn bộ nhớ và tạo version không cần thiết | Trả node cũ nếu set semantics không đổi |
| Coi BST thường là cây cân bằng | Đánh giá thấp O(n) worst-case | Dùng AVL/red-black hoặc nêu rõ giả định |
| Rotation sửa liên kết cũ | Hỏng snapshot | Rotation tạo node mới |
| Giữ mọi root mãi mãi | Bộ nhớ tăng theo lịch sử | Quản lý retention và vòng đời snapshot |
| Cho rằng persistent tự an toàn thread | Root publication hoặc reclamation vẫn có race | Dùng đồng bộ đúng theo runtime |

## 29. Bài tập vận dụng

**Bài 1 — Nhận diện đường copy.** Khi insert khóa 4 vào cây có root 8, con trái 3 và con phải của 3 là 6, node nào phải được tạo lại?

**Gợi ý:** Node lá mới 4 và các node 6, 3, 8 trên đường tìm kiếm; subtree ngoài đường được chia sẻ.

**Bài 2 — Structural sharing.** Vì sao cây con phải gốc 12 có thể dùng chung giữa V0 và V1 sau khi insert 4?

**Gợi ý:** Thao tác chỉ đi qua nhánh trái và không thay đổi nội dung cây con phải.

**Bài 3 — Duplicate.** Nếu insert khóa đã tồn tại trong set persistent BST, kết quả nên thế nào?

**Gợi ý:** Trả lại root cũ, không cấp phát node mới.

**Bài 4 — Delete leaf.** Khi xóa một lá, node nào bị bỏ và node nào cần tạo lại?

**Gợi ý:** Lá bị loại khỏi root mới; mọi tổ tiên trên đường tìm kiếm được tạo lại.

**Bài 5 — Delete one child.** Vì sao có thể thay node bị xóa bằng trực tiếp subtree con?

**Gợi ý:** Subtree con đã là BST hợp lệ và không cần sửa nội dung.

**Bài 6 — Delete two children.** Successor của node x được xác định như thế nào?

**Gợi ý:** Khóa nhỏ nhất trong cây con phải của x.

**Bài 7 — Metadata.** Công thức cập nhật subtree size của node mới là gì?

**Gợi ý:** 1 + size(left) + size(right).

**Bài 8 — Complexity.** Một BST có chiều cao h cần tạo bao nhiêu node mới cho insert thay đổi tập khóa?

**Gợi ý:** O(h), gồm lá mới và các node trên đường quay lui.

**Bài 9 — Balance.** Vì sao path copying không tự bảo đảm O(log n)?

**Gợi ý:** Nó không thay đổi hình dạng cây nếu không có thuật toán cân bằng.

**Bài 10 — Rotation.** Vì sao AVL rotation trong cây persistent phải tạo node mới?

**Gợi ý:** Không được sửa các liên kết của node đang thuộc phiên bản cũ.

**Bài 11 — Version lifetime.** Khi bỏ một root, node được chia sẻ với root khác có thể bị thu hồi ngay không?

**Gợi ý:** Không; node còn reachable từ root khác vẫn phải sống.

**Bài 12 — Parent pointer.** Vì sao parent pointer mutable gây khó khăn cho structural sharing?

**Gợi ý:** Một subtree dùng chung không thể có một parent duy nhất cho nhiều phiên bản; cập nhật parent sẽ sửa node cũ.

## 30. Checklist triển khai path copying

Trước khi đưa persistent tree vào sử dụng, hãy kiểm tra:

1. **Node immutability:** field key, child và metadata có được cố định sau tạo?
2. **Tree invariant:** thứ tự BST có đúng trong mọi root?
3. **Update path:** mọi tổ tiên bị ảnh hưởng có được tạo lại?
4. **Untouched subtree:** nhánh không đổi có được chia sẻ?
5. **Duplicate policy:** khóa trùng được bỏ qua hay lưu multiplicity?
6. **Delete cases:** leaf, one-child và two-child đã xử lý?
7. **Successor:** delete-min có tạo lại đường tới successor?
8. **Metadata:** size, height, sum hoặc hash có được tính lại?
9. **No-op:** thao tác không đổi có trả lại root cũ?
10. **Balancing:** cây có bảo đảm h=O(log n) hay không?
11. **Rotations:** rotation có tạo node mới thay vì sửa node cũ?
12. **Sharing:** subtree được dùng chung có chứa object mutable?
13. **Version roots:** root nào còn được giữ làm snapshot?
14. **Memory lifecycle:** node không còn reachable được thu hồi khi nào?
15. **Concurrency:** công bố root mới có an toàn?
16. **Testing invariant:** có cách kiểm tra ordering và metadata của từng root?

## 31. Tổng kết

**Path copying tạo phiên bản cây mới bằng cách sao chép đúng đường từ root tới vị trí cập nhật và chia sẻ các subtree không đổi.** Với insert, node mới được tạo tại vị trí trống rồi các node tổ tiên được dựng lại khi quay lui. Với delete, node lá bị loại, node một con được thay bằng child, còn node hai con có thể dùng successor và delete-min để giữ BST ordering.

Nếu cây có chiều cao h, một cập nhật thay đổi trạng thái thường tạo O(h) node mới. Với BST cân bằng, h=O(log n); với BST lệch, h có thể là O(n). Path copying không thay thế thuật toán cân bằng. AVL và red-black tree cũng có thể dùng path copying, nhưng rotation và recoloring phải được biểu diễn bằng node mới.

Các phiên bản được định danh bằng root. Root cũ và root mới cùng tồn tại, chia sẻ các node bất biến; hợp của nhiều phiên bản tạo thành DAG. Cách làm này hỗ trợ snapshot, undo/redo, nhánh lịch sử và đọc đồng thời, đổi lại cần quản lý cấp phát, metadata, vòng đời root và bộ nhớ được chia sẻ. **Muốn path copying an toàn, mọi node được chia sẻ phải giữ nguyên trong suốt vòng đời của tất cả phiên bản tham chiếu tới nó.**
