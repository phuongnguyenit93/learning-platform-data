# Xóa trong AVL và lan truyền thay đổi chiều cao

Trong cây tìm kiếm nhị phân thông thường, xóa một khóa có thể làm một nhánh thấp đi. Nếu cây vốn đang cân bằng, việc giảm chiều cao ở một phía có thể khiến tổ tiên mất cân bằng. Cây AVL phải xử lý thay đổi đó **từ vị trí xóa đi ngược lên gốc**, cập nhật chiều cao và xoay tại những nút cần thiết.

Điểm khó của xóa trong AVL là một phép xoay có thể **chưa kết thúc quá trình sửa cây**. Sau khi xoay, chiều cao của cây con đang xét đôi khi vẫn giảm so với trước khi xóa; tổ tiên tiếp theo có thể tiếp tục mất cân bằng. Vì thế, xóa AVL có thể cần nhiều lần tái cân bằng trên một đường từ lá lên gốc.

Bài học thuộc chương **Cây tìm kiếm cân bằng** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **xóa khóa trong AVL, cập nhật chiều cao, chọn phép xoay và lan truyền thay đổi chiều cao**.

Sau bài học, bạn có thể:

- Mô tả hai bất biến của AVL: thứ tự BST và chênh lệch chiều cao hai cây con không quá 1.
- Xóa nút lá, nút có một con và nút có hai con mà vẫn giữ thứ tự BST.
- Cập nhật chiều cao và hệ số cân bằng từ nút bị ảnh hưởng lên gốc.
- Chọn đúng xoay đơn LL/RR hoặc xoay kép LR/RL sau khi xóa.
- Giải thích trường hợp đặc biệt khi **con nặng có hệ số cân bằng bằng 0**.
- Phân tích vì sao xóa có thể gây tái cân bằng ở nhiều tổ tiên, trong khi chèn AVL thường chỉ cần sửa tại điểm mất cân bằng đầu tiên.
- Cài đặt thao tác xóa AVL và kiểm tra bất biến sau mỗi phép xóa.

## 1. Nhắc lại bất biến của cây AVL

**AVL** là cây tìm kiếm nhị phân tự cân bằng. Mỗi nút có khóa và tối đa hai cây con trái/phải.

### 1.1. Bất biến thứ tự BST

Với mỗi nút `x`:

- Mọi khóa trong cây con trái nhỏ hơn khóa của `x`.
- Mọi khóa trong cây con phải lớn hơn khóa của `x`.

Bài này giả sử **khóa là duy nhất**. Nếu ứng dụng cho phép nhiều bản ghi cùng khóa, phải quy định cách xử lý như gộp số lượng, lưu danh sách giá trị hoặc dùng khóa phụ; không để các bản ghi trùng làm quy tắc thứ tự mơ hồ.

### 1.2. Bất biến cân bằng AVL

Định nghĩa chiều cao theo số **nút**:

- Cây rỗng có chiều cao `0`.
- Nút lá có chiều cao `1`.
- Nút có chiều cao `1 + max(height(left), height(right))`.

Hệ số cân bằng của nút `x`:

`BF(x) = height(x.left) - height(x.right)`.

Nút hợp lệ AVL phải thỏa:

`BF(x) ∈ {-1, 0, +1}`.

Nếu `BF(x)=+1`, cây con trái cao hơn một mức; nếu `BF(x)=-1`, cây con phải cao hơn một mức. Nếu hệ số là `+2` hoặc `-2`, nút đã mất cân bằng và cần tái cấu trúc.

Quy ước này được dùng nhất quán trong bài và trong mã Python. Một số tài liệu dùng chiều cao cây rỗng `-1`, lá `0`; khi đó giá trị chiều cao lệch một đơn vị nhưng **hệ số cân bằng và quyết định xoay không đổi**.

### 1.3. Vì sao chiều cao AVL là logarithm?

Gọi `N(h)` là số nút ít nhất của một cây AVL cao `h` theo quy ước chiều cao ở trên. Để có chiều cao `h`, một cây con phải cao ít nhất `h-1`, cây con còn lại cao ít nhất `h-2`:

`N(h) = 1 + N(h-1) + N(h-2)`.

Với `N(0)=0`, `N(1)=1`, dãy này tăng theo Fibonacci, nên chiều cao cây AVL là `O(log n)`. Vì vậy đường từ vị trí xóa lên gốc có tối đa `O(log n)` tổ tiên.

## 2. Xóa trong BST: cấu trúc nào bị thay đổi?

Trước khi nghĩ tới xoay AVL, cần xóa đúng theo quy tắc BST. Có ba trường hợp.

### 2.1. Trường hợp 1 — nút lá

Nút không có con có thể được loại bỏ trực tiếp:

```text
Trước:             Sau khi xóa 3:

      5                  5
     / \                / \
    3   8              ∅   8
```

Liên kết từ cha đến nút lá được đặt thành rỗng. Chiều cao của nhánh chứa nút đó có thể giảm một.

### 2.2. Trường hợp 2 — nút có đúng một con

Thay nút cần xóa bằng chính cây con không rỗng của nó:

```text
Trước:             Sau khi xóa 5:

      8                  8
     /                  /
    5                  3
   /
  3
```

Nút `3` được nối trực tiếp vào vị trí cũ của `5`. Không cần xoay chỉ vì thao tác thay liên kết này; nhưng chiều cao tại các tổ tiên vẫn phải được tính lại.

### 2.3. Trường hợp 3 — nút có hai con

Không thể xóa nút giữa cây rồi để hai nhánh rời nhau. Ta thay khóa của nút bằng:

- **Kế nhiệm trung thứ tự** (*inorder successor*): nút nhỏ nhất của cây con phải; hoặc
- **Tiền nhiệm trung thứ tự** (*inorder predecessor*): nút lớn nhất của cây con trái.

Sau đó xóa nút kế nhiệm/tiền nhiệm khỏi vị trí cũ. Nút thay thế ở vị trí cũ thường là nút lá hoặc chỉ có một con, nên việc xóa cuối cùng quay về trường hợp 1 hoặc 2.

Ví dụ dùng kế nhiệm:

```text
Trước:
             20
            /  \
          10    30
               /  \
              25   40

Xóa khóa 20:
  - successor là 25, nhỏ nhất trong cây con phải
  - thay khóa 20 bằng 25
  - xóa nút 25 ở vị trí cũ

Sau:
             25
            /  \
          10    30
                  \
                   40
```

**Điểm quan trọng với AVL:** đường cần cập nhật chiều cao bắt đầu tại **cha của nút kế nhiệm ở vị trí cũ**, rồi đi lên. Nếu kế nhiệm chính là con phải trực tiếp của nút bị xóa, điểm bắt đầu là nút kế nhiệm mới. Không được chỉ cập nhật nút gốc đã đổi khóa mà bỏ qua đường xóa ở cây con phải.

## 3. Sau khi xóa, chiều cao lan truyền như thế nào?

Khi một nút bị xóa hoặc được thay bằng cây con, chiều cao tại vị trí đó có thể giảm. Ta lần lượt xét cha, ông, rồi các tổ tiên.

### 3.1. Quy tắc cập nhật chiều cao

Với nút `x`:

`height(x) = 1 + max(height(x.left), height(x.right))`.

Sau khi cây con trái/phải thay đổi, tính lại chiều cao `x`, rồi tính:

`BF(x) = height(x.left) - height(x.right)`.

Có ba khả năng:

1. `BF(x)` vẫn thuộc `{-1,0,+1}`: nút vẫn cân bằng.
2. `BF(x)=+2`: cây con trái quá cao, cần xử lý xoay theo phía trái.
3. `BF(x)=-2`: cây con phải quá cao, cần xử lý xoay theo phía phải.

Nếu chiều cao của cây con tại `x` **không đổi** so với trước khi xóa, tổ tiên phía trên không bị ảnh hưởng bởi chiều cao của nhánh này; có thể dừng lan truyền. Nếu chiều cao giảm, phải tiếp tục kiểm tra cha.

### 3.2. Bảng thay đổi hệ số cân bằng khi một cây con thấp đi

Giả sử cây con trái giảm chiều cao đúng một:

| `BF` trước đó | `BF` sau đó | Hệ quả |
| ---: | ---: | --- |
| `+1` | `0` | Chiều cao nút giảm một; tiếp tục lên cha |
| `0` | `-1` | Chiều cao nút không đổi; có thể dừng |
| `-1` | `-2` | Mất cân bằng; cần xoay |

Nếu cây con phải giảm chiều cao đúng một, kết quả đối xứng:

| `BF` trước đó | `BF` sau đó | Hệ quả |
| ---: | ---: | --- |
| `-1` | `0` | Chiều cao nút giảm một; tiếp tục lên cha |
| `0` | `+1` | Chiều cao nút không đổi; có thể dừng |
| `+1` | `+2` | Mất cân bằng; cần xoay |

Các bảng này là cách nhìn hữu ích để hiểu tại sao **xóa một lá ở rất sâu vẫn có thể làm thay đổi trạng thái cân bằng ở gần gốc**.

### 3.3. Khi nào có thể dừng?

Không phải cứ đã đi lên cha là phải đi đến tận gốc. Nếu sau cập nhật:

- Chiều cao cây con của nút cha không giảm so với trước khi xóa, hoặc
- Một phép xoay khôi phục chiều cao của nhánh về đúng mức cũ,

thì các tổ tiên phía trên nhìn thấy cùng chiều cao như trước và không cần tái cân bằng vì thao tác này.

Tuy vậy, một cài đặt đệ quy đơn giản có thể cứ quay về gốc, cập nhật và kiểm tra từng nút trên đường. Vì chiều cao AVL là `O(log n)`, cách này vẫn đạt `O(log n)` và thường dễ viết đúng hơn tối ưu dừng sớm.

## 4. Bốn trường hợp tái cân bằng sau xóa

Sau khi cập nhật chiều cao, một nút `x` chỉ có thể mất cân bằng với `BF=+2` hoặc `BF=-2` nếu trước đó cây con của nó chỉ giảm một mức. Hướng cân bằng của **con nặng** quyết định phép xoay.

### 4.1. `BF(x)=+2`, con trái có `BF >= 0` — xoay phải (LL)

Trường hợp này cây con trái cao hơn. Nếu con trái cân bằng hoặc nghiêng trái, xoay phải một lần:

```text
Trước:                 Xoay phải tại x:

          x                       y
         / \                     / \
        y   D                   A   x
       / \                         / \
      A   B                       B   D
```

Sau xoay:

- `y` trở thành gốc cây con.
- `x` trở thành con phải của `y`.
- Cây con `B` được chuyển thành con trái của `x`.

Điều kiện `BF(y)=0` cũng thuộc nhánh xoay đơn này. Đây là trường hợp đặc biệt quan trọng của xóa AVL.

### 4.2. `BF(x)=+2`, con trái có `BF < 0` — xoay kép trái–phải (LR)

Nếu con trái nghiêng phải, xoay trái tại `y` trước, rồi xoay phải tại `x`:

```text
Trước:                  Sau xoay trái-phải:

          x                       z
         / \                     / \
        y   D                   y   x
       / \                     / \ / \
      A   z                   A  B C  D
         / \
        B   C
```

`z` trở thành gốc cây con; `y` và `x` trở thành hai con của `z`.

### 4.3. `BF(x)=-2`, con phải có `BF <= 0` — xoay trái (RR)

Đây là ảnh gương của trường hợp LL. Xoay trái một lần:

```text
Trước:                  Xoay trái tại x:

      x                         y
     / \                       / \
    A   y                     x   D
       / \                   / \
      B   D                 A   B
```

Nếu `BF(y)=0`, vẫn xoay trái đơn.

### 4.4. `BF(x)=-2`, con phải có `BF > 0` — xoay kép phải–trái (RL)

Nếu con phải nghiêng trái, xoay phải tại `y`, sau đó xoay trái tại `x`:

```text
Trước:                  Sau xoay phải-trái:

      x                         z
     / \                       / \
    A   y                     x   y
       / \                   / \ / \
      z   D                 A  B C  D
     / \
    B   C
```

### 4.5. Bảng quyết định nhanh

| Nút mất cân bằng | Hệ số cân bằng của con nặng | Phép xoay |
| --- | ---: | --- |
| `BF(x)=+2` | `BF(x.left) >= 0` | Xoay phải (LL) |
| `BF(x)=+2` | `BF(x.left) < 0` | Xoay trái tại con trái, rồi xoay phải (LR) |
| `BF(x)=-2` | `BF(x.right) <= 0` | Xoay trái (RR) |
| `BF(x)=-2` | `BF(x.right) > 0` | Xoay phải tại con phải, rồi xoay trái (RL) |

Các điều kiện có dấu bằng là điểm khác biệt đáng nhớ: **khi con nặng có `BF=0`, dùng xoay đơn**, không dùng xoay kép.

## 5. Trường hợp đặc biệt: con nặng có hệ số cân bằng 0

Khi chèn AVL, nút mất cân bằng đầu tiên thường có con nặng nghiêng cùng phía hoặc ngược phía; trường hợp con nặng có `BF=0` không xuất hiện theo cách tương tự trong bước tái cân bằng đầu tiên của chèn. Khi xóa, tình huống này có thể xảy ra.

Ví dụ:

```text
Trước khi xóa:

          4
         / \
        2   6
           / \
          5   7

Xóa nút 2:

          4
           \
            6
           / \
          5   7

Tại 4: BF = 0 - 2 = -2
Tại 6: BF = 1 - 1 = 0
```

Ta phải **xoay trái tại 4**:

```text
          6
         / \
        4   7
         \
          5
```

Chiều cao trước khi xóa của cây con gốc `4` là 3. Sau xóa và xoay, chiều cao vẫn là 3. Do đó, nếu cây con này có cha ở phía trên, cha không thấy chiều cao giảm và có thể dừng lan truyền.

Nếu nhầm `BF(6)=0` thành trường hợp RL hoặc chọn xoay kép, ta tạo cấu trúc không cần thiết và có thể làm sai cập nhật chiều cao.

## 6. Vì sao xóa có thể cần nhiều lần xoay?

Xét một nút `x` có cây con phải cao hơn cây con trái một mức trước khi xóa:

```text
Trước:
             x
            / \
         A(5)  y(6)
              /   \
           B(4)   C(5)

BF(x) = 5 - 6 = -1
BF(y) = 4 - 5 = -1
```

Giả sử thao tác xóa làm cây con `A` giảm từ chiều cao 5 xuống 4. Khi đó `BF(x)=-2`. Con phải `y` có `BF=-1`, nên xoay trái tại `x`.

Sau xoay:

```text
               y
              / \
             x   C(5)
            / \
          A(4) B(4)

x có chiều cao 5; y có chiều cao 6
```

Trước khi xóa, cây con gốc `x` cao 7; sau xóa và xoay, nó cao 6. **Chiều cao vẫn giảm một mức**, nên cha của `x` có thể phải cập nhật và thậm chí xoay tiếp.

Nếu tình huống tương tự xảy ra ở nhiều tổ tiên, một lần xóa có thể tạo thành chuỗi tái cân bằng:

```text
Xóa ở lá
   |
   v
Cập nhật cha, có thể xoay
   |
   v
Chiều cao cây con giảm?
   |
   +---- Có ---> cập nhật ông, có thể xoay
   |                    |
   |                    v
   |              tiếp tục lên gốc
   |
   +---- Không -> dừng
```

Đây là lý do xóa AVL có thể cần `O(log n)` phép xoay trong trường hợp xấu. Mỗi mức chỉ cần một phép xoay đơn hoặc một phép xoay kép, nhưng quá trình có thể đi qua `O(log n)` mức.

## 7. Thuật toán xóa AVL

Một cách cài đặt dễ kiểm soát là cho hàm đệ quy trả về:

- Gốc mới của cây con sau khi xóa.
- Cờ `removed` cho biết khóa có thực sự tồn tại hay không.

### 7.1. Pseudocode

```text
DELETE(node, key):
    if node == null:
        return (null, false)

    if key < node.key:
        node.left, removed = DELETE(node.left, key)
    else if key > node.key:
        node.right, removed = DELETE(node.right, key)
    else:
        removed = true

        if node.left == null:
            return (node.right, true)
        if node.right == null:
            return (node.left, true)

        successor = MINIMUM(node.right)
        node.key = successor.key
        node.value = successor.value
        node.right, _ = DELETE(node.right, successor.key)

    if not removed:
        return (node, false)

    UPDATE_HEIGHT(node)
    node = REBALANCE(node)
    return (node, true)
```

Điểm cần chú ý:

1. Nếu không tìm thấy khóa, không thay đổi cây và không cần cập nhật chiều cao.
2. Nếu nút có một hoặc không có con, trả về cây con thay thế ngay.
3. Nếu có hai con, thay nội dung bằng successor rồi xóa successor ở cây con phải.
4. Sau khi một cây con thay đổi, cập nhật chiều cao và tái cân bằng nút hiện tại.
5. Giá trị gốc mới của cây con phải được gán ngược vào liên kết của cha.

### 7.2. Cập nhật chiều cao và xoay đơn

Xoay phải tại `y`:

```text
        y                 x
       / \               / \
      x   C     ->      A   y
     / \                   / \
    A   B                 B   C
```

Sau khi đổi liên kết, phải cập nhật chiều cao của **nút cũ ở dưới trước**, rồi mới cập nhật nút mới ở trên:

1. `y.height = 1 + max(height(y.left), height(y.right))`
2. `x.height = 1 + max(height(x.left), height(x.right))`

Nếu cập nhật `x` trước khi `y` có chiều cao mới, `x` có thể sử dụng một giá trị chiều cao cũ của `y`.

Xoay trái làm tương tự theo hướng đối xứng.

### 7.3. Hàm tái cân bằng

```text
REBALANCE(x):
    UPDATE_HEIGHT(x)
    bf = BALANCE_FACTOR(x)

    if bf > 1:
        if BALANCE_FACTOR(x.left) < 0:
            x.left = ROTATE_LEFT(x.left)
        return ROTATE_RIGHT(x)

    if bf < -1:
        if BALANCE_FACTOR(x.right) > 0:
            x.right = ROTATE_RIGHT(x.right)
        return ROTATE_LEFT(x)

    return x
```

Điều kiện `<0` và `>0` ở con nặng tự động đưa `BF=0` vào nhánh xoay đơn. Đây là cách viết gọn và tránh nhầm trường hợp đặc biệt của xóa.

## 8. Cài đặt Python đầy đủ

Ví dụ sau xây dựng AVL Map với khóa nguyên duy nhất và giá trị tùy ý. `delete` trả về `(root_mới, removed)` để người gọi biết khóa có được xóa hay không.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Node:
    key: int
    value: Any = None
    left: Node | None = None
    right: Node | None = None
    height: int = 1


def height(node: Node | None) -> int:
    return 0 if node is None else node.height


def balance_factor(node: Node | None) -> int:
    if node is None:
        return 0
    return height(node.left) - height(node.right)


def update_height(node: Node) -> None:
    node.height = 1 + max(height(node.left), height(node.right))


def rotate_right(y: Node) -> Node:
    x = y.left
    assert x is not None
    middle = x.right

    x.right = y
    y.left = middle

    update_height(y)  # Nút cũ ở dưới trước.
    update_height(x)  # Gốc mới ở trên sau.
    return x


def rotate_left(x: Node) -> Node:
    y = x.right
    assert y is not None
    middle = y.left

    y.left = x
    x.right = middle

    update_height(x)
    update_height(y)
    return y


def rebalance(node: Node) -> Node:
    update_height(node)
    bf = balance_factor(node)

    if bf > 1:
        if balance_factor(node.left) < 0:
            assert node.left is not None
            node.left = rotate_left(node.left)
        return rotate_right(node)

    if bf < -1:
        if balance_factor(node.right) > 0:
            assert node.right is not None
            node.right = rotate_right(node.right)
        return rotate_left(node)

    return node


def insert(
    root: Node | None,
    key: int,
    value: Any = None,
) -> Node:
    if root is None:
        return Node(key, value)

    if key < root.key:
        root.left = insert(root.left, key, value)
    elif key > root.key:
        root.right = insert(root.right, key, value)
    else:
        root.value = value
        return root

    return rebalance(root)


def minimum(node: Node) -> Node:
    while node.left is not None:
        node = node.left
    return node


def delete(
    root: Node | None,
    key: int,
) -> tuple[Node | None, bool]:
    if root is None:
        return None, False

    if key < root.key:
        root.left, removed = delete(root.left, key)
    elif key > root.key:
        root.right, removed = delete(root.right, key)
    else:
        removed = True

        # Không có con trái: thay nút bằng cây con phải.
        if root.left is None:
            return root.right, True

        # Không có con phải: thay nút bằng cây con trái.
        if root.right is None:
            return root.left, True

        # Có hai con: chép successor rồi xóa successor ở nhánh phải.
        successor = minimum(root.right)
        root.key = successor.key
        root.value = successor.value
        root.right, _ = delete(root.right, successor.key)

    if not removed:
        return root, False

    # Một cây con đã thay đổi: cập nhật chiều cao và sửa cân bằng.
    return rebalance(root), True


def inorder(root: Node | None) -> list[int]:
    if root is None:
        return []
    return inorder(root.left) + [root.key] + inorder(root.right)


# Tạo cây:
#           4
#          / \
#         2   6
#            / \
#           5   7
root: Node | None = None
for key in [4, 2, 6, 5, 7]:
    root = insert(root, key, f"value-{key}")

assert inorder(root) == [2, 4, 5, 6, 7]
assert height(root) == 3

# Xóa lá 2: nút 4 thành BF=-2, nút 6 có BF=0.
root, removed = delete(root, 2)
assert removed
assert inorder(root) == [4, 5, 6, 7]
assert root is not None and root.key == 6
assert height(root) == 3

# Xóa nút có hai con ở trạng thái mới.
root, removed = delete(root, 6)
assert removed
assert inorder(root) == [4, 5, 7]

# Xóa khóa không tồn tại không đổi nội dung.
before = inorder(root)
root, removed = delete(root, 999)
assert not removed
assert inorder(root) == before
```

### 8.1. Vì sao `delete` phải trả về gốc mới?

Sau xoay, gốc của cây con có thể thay đổi. Ví dụ xoay trái biến con phải thành gốc mới của cây con. Vì vậy hàm đệ quy không thể chỉ sửa một vài trường của nút cũ rồi bỏ qua giá trị trả về; cha phải nhận lại gốc mới:

```python
root.left, removed = delete(root.left, key)
```

và cuối cùng hàm ngoài cùng cũng phải gán:

```python
root, removed = delete(root, key)
```

Nếu quên gán `root` mới ở cấp ngoài cùng, gốc cây có thể vẫn trỏ tới nút cũ và làm mất phần cây vừa xoay lên.

### 8.2. Vì sao cập nhật chiều cao sau khi xóa?

Chiều cao lưu trong từng nút là **metadata được duy trì**, không tự thay đổi khi liên kết bị sửa. Nếu dùng giá trị cũ để tính `BF`, thuật toán có thể chọn nhầm xoay hoặc bỏ sót nút mất cân bằng.

Mỗi phép xoay cũng phải cập nhật lại metadata của các nút liên quan. Cập nhật nút dưới trước, nút trên sau là thứ tự an toàn.

## 9. Theo dõi lan truyền bằng ví dụ

Xét thao tác xóa một lá ở cây con trái của `x`. Ta ghi chiều cao cây con trái/phải trước và sau:

```text
Trước:
             x
            / \
         L(h) R(h+1)

BF(x) = -1

Sau khi xóa làm L giảm một:
             x
            / \
       L(h-1) R(h+1)

BF(x) = -2
```

Nút `x` mất cân bằng phải nặng. Nếu cây con phải có `BF=-1`, xoay trái tại `x`; chiều cao cây con gốc mới giảm một so với trước thao tác xóa. Cha của `x` phải nhận thấy mức giảm ấy.

Nếu cha `p` ban đầu có cây con trái cao hơn cây con phải một mức, và nhánh vừa giảm là cây con trái, `BF(p)` có thể chuyển từ `+1` sang `+2`; khi đó `p` cũng cần xoay. Tình huống có thể lặp lên nhiều mức.

### 9.1. So sánh ba kết quả sau khi cập nhật một tổ tiên

| Tình huống tại nút đang xét | Chiều cao cây con sau xử lý | Tiếp tục lên cha? |
| --- | --- | --- |
| Không mất cân bằng, chiều cao giữ nguyên | Không đổi | Không cần vì chiều cao |
| Không mất cân bằng, chiều cao giảm một | Giảm một | Có |
| Có mất cân bằng, xoay với con nặng `BF=0` | Thường giữ nguyên chiều cao trước khi xóa | Có thể dừng |
| Có mất cân bằng, xoay với con nặng `BF=±1` hoặc xoay kép | Giảm một | Có |

Trong dòng cuối, dấu `±1` phải cùng hướng nặng của cây con: `+1` khi `BF(x)=+2`, `-1` khi `BF(x)=-2`. Nếu con nặng nghiêng ngược hướng, dùng xoay kép.

### 9.2. Tối ưu dừng sớm

Một thuật toán lặp có thể lưu chiều cao trước khi xóa của từng cây con hoặc dùng cờ `height_decreased`. Sau khi cập nhật/xoay:

1. Tính chiều cao mới của cây con hiện tại.
2. So với chiều cao trước thao tác xóa.
3. Nếu bằng nhau, dừng.
4. Nếu thấp hơn một, tiếp tục lên cha.

Phiên bản đệ quy ở mục 8 không dừng sớm; nó kiểm tra mọi tổ tiên trên đường tìm/xóa. Cả hai cách đều đúng nếu cập nhật metadata chính xác. Dừng sớm chỉ giảm công việc hằng số ở những mức không cần thiết, không thay đổi cận `O(log n)`.

## 10. Xóa successor và đường lan truyền chiều cao

Khi xóa nút có hai con, điểm bắt đầu cập nhật có thể gây nhầm:

```text
              40
             /  \
           20    60
           /  \   /  \
          10  30 50  70
                /
               45
```

Xóa `40`:

- Successor là `45`, nút nhỏ nhất ở cây con phải.
- Chép khóa `45` vào nút gốc đang giữ `40`.
- Xóa nút `45` tại vị trí cũ, tức con trái của `50`.
- Bắt đầu cập nhật chiều cao từ `50`, sau đó đi qua `60`, rồi tới gốc mới mang khóa `45`.

Trong ví dụ này, cây ban đầu vẫn thỏa AVL: cây con gốc `20` cao 2, cây con gốc `60` cao 3. Sau khi xóa `45`, nút `50` giảm từ chiều cao 2 xuống 1; nút `60` giảm từ 3 xuống 2; gốc mới `45` có hai cây con cao 2 nên cân bằng. Đường cập nhật đi qua ba mức dù không cần xoay.

Nếu `45` là con phải trực tiếp của nút bị xóa, đường cập nhật bắt đầu ngay ở nút kế nhiệm. Nếu dùng predecessor thì đường cập nhật nằm trong cây con trái.

**Không phải giá trị khóa mới làm cây mất cân bằng.** Sự thay đổi chiều cao xuất phát từ việc loại bỏ successor ở vị trí cũ. Việc chép khóa chỉ giữ bất biến thứ tự BST sau khi thay thế.

## 11. Xóa và chèn AVL khác nhau ở đâu?

| Thuộc tính | Chèn AVL | Xóa AVL |
| --- | --- | --- |
| Điểm thay đổi ban đầu | Vị trí lá mới | Nút bị loại bỏ hoặc vị trí successor/predecessor |
| Hướng cập nhật | Từ lá mới lên gốc | Từ vị trí nút bị xóa lên gốc |
| Có thể cần xoay | Có | Có |
| Số vị trí mất cân bằng phải xử lý | Sau phép xoay đầu tiên, chiều cao cây con thường trở về mức trước khi chèn; không cần tiếp tục vì chiều cao | Có thể tiếp tục sau xoay nếu chiều cao cây con vẫn giảm |
| Số lần tái cân bằng | Tối đa một vị trí mất cân bằng (một xoay đơn hoặc kép) trong thuật toán AVL chuẩn | Có thể `O(log n)` vị trí trên đường lên gốc |
| Thời gian | `O(log n)` | `O(log n)` |

Điểm khác biệt không nằm ở công thức xoay, vì hai thao tác dùng cùng các phép xoay. Khác biệt là **chiều cao sau khi xoay có tiếp tục thay đổi hay không**.

## 12. Phân tích độ phức tạp

Với AVL có `n` nút:

- Tìm khóa cần xóa đi theo một đường từ gốc xuống, tốn `O(log n)`.
- Tìm successor/predecessor đi theo một đường trong cây con, tốn `O(log n)` trong trường hợp xấu.
- Cập nhật chiều cao và balance factor tại mỗi tổ tiên tốn `O(1)`.
- Số tổ tiên trên đường đi là `O(log n)`.
- Mỗi tổ tiên thực hiện tối đa một xoay đơn hoặc một xoay kép; tổng số phép xoay là `O(log n)` trong trường hợp xấu.

Vì vậy:

| Thao tác | Thời gian |
| --- | --- |
| Tìm khóa | `O(log n)` |
| Tìm successor | `O(log n)` |
| Xóa và tái cân bằng | `O(log n)` |
| Một xoay đơn | `O(1)` |
| Một xoay kép | `O(1)` (hai xoay đơn) |
| Bộ nhớ stack đệ quy | `O(log n)` |

Một xoay đơn hoặc kép chỉ đổi một số liên kết cố định, nên chi phí riêng của nó là hằng số. Cận `O(log n)` của xóa đến từ **số mức có thể phải đi qua và tái cân bằng**, không phải từ một phép xoay riêng lẻ.

## 13. Kiểm tra bất biến sau xóa

Sau mỗi thao tác, cần kiểm tra đồng thời hai nhóm điều kiện:

### 13.1. Thứ tự BST

Một phép duyệt inorder phải trả khóa theo thứ tự tăng nghiêm ngặt nếu khóa duy nhất:

```python
def is_strictly_sorted(values: list[int]) -> bool:
    return all(
        values[i] < values[i + 1]
        for i in range(len(values) - 1)
    )
```

Nếu thứ tự sai, có thể thao tác thay successor/predecessor hoặc nối lại con sau xoay đã sai.

### 13.2. Chiều cao và cân bằng

Có thể viết hàm kiểm tra đệ quy trả về chiều cao thật, đồng thời xác nhận metadata lưu trong nút:

```python
def validate_avl(
    node: Node | None,
    low: int | None = None,
    high: int | None = None,
) -> tuple[bool, int]:
    if node is None:
        return True, 0

    if low is not None and node.key <= low:
        return False, 0
    if high is not None and node.key >= high:
        return False, 0

    left_ok, left_height = validate_avl(node.left, low, node.key)
    right_ok, right_height = validate_avl(node.right, node.key, high)

    actual_height = 1 + max(left_height, right_height)
    balanced = abs(left_height - right_height) <= 1
    metadata_ok = node.height == actual_height

    return (
        left_ok and right_ok and balanced and metadata_ok,
        actual_height,
    )


assert validate_avl(root)[0]
```

Hàm kiểm tra này dùng để **xác minh toàn cây** nên tốn `O(n)` thời gian; không gọi nó bên trong mỗi bước xóa ở bản triển khai hiệu năng, nếu không chi phí xóa sẽ tăng lên `O(n)`.

### 13.3. Bộ ca kiểm thử nên có

- Xóa cây rỗng.
- Xóa khóa không tồn tại.
- Xóa gốc là lá.
- Xóa nút có một con trái hoặc một con phải.
- Xóa nút có hai con, successor trực tiếp và successor nằm sâu hơn.
- Mất cân bằng LL, LR, RR, RL.
- Con nặng có `BF=0`.
- Xóa liên tiếp nhiều khóa để tạo nhiều lần tái cân bằng.
- Kiểm tra inorder, chiều cao metadata và hệ số cân bằng sau từng lần xóa.

## 14. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ xóa theo BST, không cập nhật chiều cao | Metadata cũ khiến BF sai | Cập nhật từ vị trí xóa lên gốc |
| Chỉ xoay tại nút đầu tiên mất cân bằng | Tổ tiên có thể tiếp tục mất cân bằng sau xóa | Tiếp tục nếu chiều cao cây con giảm |
| Chọn xoay kép khi con nặng có `BF=0` | Xoay sai trường hợp đặc biệt | `BF=+2`: xoay phải nếu con trái `>=0`; `BF=-2`: xoay trái nếu con phải `<=0` |
| Cập nhật chiều cao gốc mới trước nút cũ | Dùng chiều cao cũ của nút con | Cập nhật nút dưới trước, nút trên sau |
| Thay khóa bằng successor nhưng không xóa successor cũ | Có hai nút cùng khóa | Chép successor rồi xóa tại vị trí cũ |
| Chỉ cập nhật nút bị xóa, bỏ qua cha successor | Nhánh phải thay đổi nhưng metadata không đổi | Bắt đầu lan truyền từ cha của successor ở vị trí cũ |
| Quên trả về gốc mới sau xoay | Cha giữ liên kết đến gốc cây con cũ | Gán lại kết quả đệ quy và gốc ngoài cùng |
| Tăng/giảm height sai quy ước | BF và chiều cao lệch một mức | Chọn một quy ước và dùng nhất quán |
| Cho phép khóa trùng nhưng không có quy tắc | BST và thao tác xóa không xác định rõ nút nào bị xóa | Định nghĩa semantics cho khóa trùng |
| Kiểm tra chỉ thứ tự inorder | Cây có thể đúng BST nhưng mất cân bằng | Kiểm tra cả height và BF |
| Chạy validator toàn cây trong mỗi lần xóa | Biến thao tác `O(log n)` thành `O(n)` | Dùng validator cho kiểm thử, không dùng trong đường chạy thường |

## 15. Bài tập vận dụng

**Bài 1 — Cập nhật BF.** Một nút có `BF=+1`. Nếu chiều cao cây con trái giảm một, BF mới là bao nhiêu? Chiều cao nút thay đổi thế nào? Nếu nút có `BF=0` trước đó thì sao?

**Bài 2 — Chọn xoay.** Nút `x` có `BF=+2`, con trái có `BF=-1`. Cần dùng phép xoay nào và thực hiện theo thứ tự nào?

**Bài 3 — Trường hợp đặc biệt.** Nút `x` có `BF=-2`, con phải có `BF=0`. Chọn phép xoay nào? Sau xoay, chiều cao cây con có thể giữ nguyên so với trước khi xóa không?

**Bài 4 — Xóa hai con.** Trong BST, vì sao có thể thay nút hai con bằng successor? Successor được tìm ở đâu? Đường cập nhật chiều cao bắt đầu từ đâu?

**Bài 5 — Lan truyền.** Giải thích vì sao sau một phép xoay tại tổ tiên, chiều cao cây con vẫn có thể giảm một và làm nút phía trên mất cân bằng.

**Bài 6 — Chèn so với xóa.** Vì sao AVL deletion có thể cần nhiều lần tái cân bằng trong khi AVL insertion chuẩn chỉ cần xử lý điểm mất cân bằng đầu tiên?

**Bài 7 — Mã giả.** Viết pseudocode cho `delete(node,key)` trả về gốc mới và cờ cho biết khóa có được tìm thấy. Nêu vị trí cập nhật chiều cao và gọi `rebalance`.

**Bài 8 — Phân tích chi phí.** AVL có `n` nút. Nêu chi phí tìm khóa, tìm successor, cập nhật các tổ tiên, số lần xoay và bộ nhớ stack đệ quy trong trường hợp xấu.

**Bài 9 — Tìm lỗi.** Một hàm xóa successor ở cây con phải nhưng chỉ cập nhật chiều cao của gốc đang giữ khóa thay thế. Tại sao cách này sai?

**Bài 10 — Kiểm thử.** Đề xuất bộ kiểm thử bao gồm xóa lá, xóa nút một con, xóa nút hai con, bốn trường hợp xoay và trường hợp con nặng có BF bằng 0. Sau mỗi ca cần xác nhận những bất biến nào?

<details>
<summary>Gợi ý đáp án</summary>

1. `BF` mới bằng `0`; chiều cao nút giảm một. Nếu BF cũ bằng `0`, BF mới là `-1` và chiều cao nút không đổi.
2. Xoay kép LR: xoay trái tại con trái, rồi xoay phải tại `x`.
3. Xoay trái đơn. Với con nặng BF bằng 0, chiều cao cây con sau xoay thường bằng chiều cao trước khi xóa, nên có thể dừng lan truyền.
4. Successor là nút nhỏ nhất của cây con phải, nên mọi khóa còn lại vẫn giữ thứ tự BST khi thay khóa. Cập nhật bắt đầu tại cha successor ở vị trí cũ (hoặc successor nếu nó là con phải trực tiếp), rồi đi lên gốc.
5. Xóa có thể làm nhánh thấp đi; xoay khôi phục cân bằng nhưng không nhất thiết khôi phục chiều cao cũ. Cha nhìn thấy cây con giảm nên phải cập nhật tiếp và có thể xoay.
6. Sau chèn, phép xoay tại điểm mất cân bằng đầu tiên thường đưa chiều cao cây con về mức trước khi chèn. Sau xóa, chiều cao sau xoay có thể tiếp tục thấp hơn một, nên tổ tiên vẫn bị ảnh hưởng.
7. Tìm theo BST; trường hợp 0/1 con trả cây con thay thế; trường hợp 2 con chép successor rồi xóa successor trong cây con phải; nếu đã xóa thì cập nhật height và rebalance khi quay lui.
8. Tìm `O(log n)`, tìm successor `O(log n)`, đi lên tối đa `O(log n)` tổ tiên, tổng số xoay `O(log n)`, stack đệ quy `O(log n)`.
9. Việc xóa successor làm thay đổi chiều cao dọc đường từ vị trí successor lên gốc cây con phải. Nếu không cập nhật cha của successor và các tổ tiên trung gian, BF có thể dùng metadata cũ và bỏ sót mất cân bằng.
10. Kiểm tra inorder tăng nghiêm ngặt; mỗi nút có height đúng bằng `1+max`; mọi BF thuộc `{-1,0,+1}`; gốc trả về đúng; khóa đã xóa không còn; khóa còn lại tra được. Với case BF con nặng 0, xác nhận xoay đơn và chiều cao cây con không đổi so với trước xóa.

</details>

## 16. Ghi nhớ

**Xóa trong AVL là xóa BST cộng với việc lan truyền thay đổi chiều cao lên gốc.** Sau khi xóa nút lá, nút một con hoặc successor/predecessor của nút hai con, phải cập nhật chiều cao tại từng tổ tiên và kiểm tra `BF`. Khi `BF=+2`, chọn xoay phải nếu con trái có BF không âm, nếu không thì xoay kép LR. Khi `BF=-2`, chọn xoay trái nếu con phải có BF không dương, nếu không thì xoay kép RL.

Trường hợp con nặng có `BF=0` là điểm đặc biệt của xóa: dùng **xoay đơn**, và chiều cao cây con sau xoay có thể trở về đúng mức trước khi xóa, cho phép dừng lan truyền. Ở các trường hợp khác, chiều cao có thể tiếp tục giảm sau xoay; vì vậy nhiều tổ tiên có thể cần tái cân bằng. Nhờ chiều cao AVL luôn `O(log n)`, tìm kiếm, xóa và tổng công việc cập nhật/xoay vẫn có cận `O(log n)`.
