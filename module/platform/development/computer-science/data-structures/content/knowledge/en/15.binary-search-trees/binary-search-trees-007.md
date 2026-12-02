# Xóa nút hai con bằng tiền nhiệm hoặc kế nhiệm

Trong chương **Cây tìm kiếm nhị phân** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, thao tác xóa trong **binary search tree (BST)** có một trường hợp cần xử lý cẩn thận: nút cần xóa có **cả con trái và con phải**. Nếu chỉ bỏ nút đó khỏi cây, hai cây con có thể mất liên kết với phần còn lại và làm hỏng thứ tự tìm kiếm.

Cách giải phổ biến là thay nút cần xóa bằng một khóa có vị trí phù hợp trong thứ tự inorder:

- **Tiền nhiệm inorder (inorder predecessor):** khóa lớn nhất trong cây con trái.
- **Kế nhiệm inorder (inorder successor):** khóa nhỏ nhất trong cây con phải.

Cả hai đều là khóa đứng ngay trước hoặc ngay sau khóa cần xóa trong thứ tự tăng dần. Thay bằng một trong hai khóa đó giữ được tính chất BST; sau đó ta xóa nút thay thế ở vị trí cũ. Điểm thuận lợi là predecessor hoặc successor **không thể có hai con**, nên bước xóa cuối cùng chỉ còn trường hợp nút lá hoặc nút có một con.

Bài học giải thích bất biến BST, chứng minh vì sao hai lựa chọn đều đúng, phân tích trường hợp nút thay thế là con trực tiếp hoặc nằm sâu hơn, và cài đặt bằng Python với liên kết cha. Ta cũng so sánh cách **chép khóa/giá trị** với cách **di chuyển nút**, kiểm tra các trường hợp biên và phân tích thời gian/bộ nhớ theo chiều cao cây.

Trong bức tranh cấu trúc dữ liệu rộng hơn, BST giữ dữ liệu theo thứ tự khóa; mảng và danh sách liên kết lưu phần tử theo vị trí hoặc liên kết; stack và queue áp dụng quy tắc LIFO/FIFO; bảng băm ưu tiên tra cứu khóa; heap ưu tiên lấy phần tử cực trị; đồ thị mô hình hóa quan hệ tổng quát. Thao tác xóa BST cho thấy vì sao phải duy trì **bất biến cấu trúc** sau mỗi thay đổi, một nguyên tắc dùng xuyên suốt các cấu trúc đó.

## 1. Ôn lại bất biến của cây tìm kiếm nhị phân

Một BST lưu khóa trong các nút. Với quy ước **khóa phân biệt** của bài này, tại mỗi nút `x`:

- Mọi khóa trong cây con trái của `x` nhỏ hơn `x.key`.
- Mọi khóa trong cây con phải của `x` lớn hơn `x.key`.
- Cả hai cây con cũng phải thỏa cùng quy tắc.

Có thể viết theo khoảng:

```text
                 x.key
                /     \
       keys < x.key   keys > x.key
```

Tính chất này phải đúng **ở mọi nút**, không chỉ tại root. Nó cho phép tìm kiếm bằng cách so sánh khóa và chỉ đi vào một cây con.

### 1.1. Ví dụ BST

```text
                     50
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80
                         /
                        55
```

Duyệt inorder (Trái → Nút → Phải) tạo dãy:

```text
20, 30, 40, 50, 55, 60, 70, 80
```

Đây là thứ tự tăng dần nhờ invariant BST. Nếu xóa 50, ta cần giữ được thứ tự này cho các nút còn lại.

### 1.2. Quy ước khóa trùng

Bài dùng **một nút cho mỗi khóa**. Khi chèn khóa đã tồn tại, ví dụ map sẽ cập nhật value tại nút đó thay vì tạo nút thứ hai.

Nếu ứng dụng cần lưu nhiều bản ghi cùng khóa, nên chọn chính sách rõ ràng:

- Lưu số lần xuất hiện trong trường count của cùng nút.
- Lưu một danh sách giá trị tại nút.
- Dùng khóa phụ duy nhất, chẳng hạn cặp (key, sequence_id).
- Quy định khóa bằng nhau luôn đi về một phía, nhưng phải duy trì chính sách đó nhất quán khi xóa và cân bằng cây.

Không thể dùng lập luận “mọi khóa trái nhỏ hơn, mọi khóa phải lớn hơn” cho một cây cho phép khóa trùng nếu chưa định nghĩa quy tắc riêng.

## 2. Ba trường hợp xóa trong BST

Trước khi xét nút có hai con, phân loại thao tác xóa theo số con của nút `z`:

| Trường hợp | Cấu trúc của `z` | Cách xử lý |
|---|---|---|
| **0 con** | `z.left is None` và `z.right is None` | Gỡ liên kết từ cha tới `z`; nếu `z` là root thì cây trở thành rỗng. |
| **1 con** | Chỉ có một trong hai con | Nối cha của `z` trực tiếp với đứa con duy nhất. |
| **2 con** | Cả `left` và `right` đều tồn tại | Thay `z` bằng predecessor hoặc successor, rồi xóa nút thay thế ở vị trí cũ. |

Hai trường hợp đầu không cần chọn khóa thay thế. Trường hợp thứ ba mới cần giữ thứ tự của hai cây con.

### 2.1. Xóa nút lá

Ví dụ xóa 20:

```text
Trước:                 Sau:

      50                   50
     /  \                 /  \
   30    70              30    70
  / \                   / \
20  40                 -  40
```

Chỉ cần đặt `30.left = None`. Các nút còn lại không đổi vị trí và vẫn thỏa BST.

### 2.2. Xóa nút có một con

Ví dụ xóa 60 khi 60 chỉ có con trái 55:

```text
Trước:                 Sau:

      70                   70
     /                    /
    60                   55
   /
  55
```

Nối cha 70 trực tiếp với 55. Vì 55 vốn nằm trong cây con trái của 70, quan hệ thứ tự vẫn đúng.

### 2.3. Xóa nút có hai con

Với `z=50`, hai con là 30 và 70. Nếu gỡ 50 ngay, ta phải tìm cách gắn cả hai cây con vào một vị trí sao cho mọi khóa trái vẫn nhỏ hơn mọi khóa phải. Predecessor và successor cung cấp hai lựa chọn tự nhiên đã nằm đúng sát khóa 50 trong thứ tự inorder.

## 3. Tiền nhiệm và kế nhiệm inorder là gì?

Dãy inorder của BST là dãy khóa tăng dần. Với nút có khóa `k`:

- **Predecessor** là khóa lớn nhất nhỏ hơn `k`.
- **Successor** là khóa nhỏ nhất lớn hơn `k`.

Nếu `z` có cả hai cây con:

\[
predecessor(z)=\max(z.left)
\]

\[
successor(z)=\min(z.right)
\]

### 3.1. Tìm predecessor

Đi vào cây con trái một lần, sau đó đi liên tục sang phải cho tới khi không còn con phải:

```text
predecessor(z):
    node = z.left
    while node.right != None:
        node = node.right
    return node
```

Vì mọi khóa trong cây con trái đều nhỏ hơn `z.key`, đi sang phải liên tục sẽ chọn khóa lớn nhất trong cây con ấy.

### 3.2. Tìm successor

Đi vào cây con phải một lần, sau đó đi liên tục sang trái cho tới khi không còn con trái:

```text
successor(z):
    node = z.right
    while node.left != None:
        node = node.left
    return node
```

Vì mọi khóa trong cây con phải đều lớn hơn `z.key`, đi sang trái liên tục sẽ chọn khóa nhỏ nhất trong cây con ấy.

### 3.3. Vì sao predecessor/successor không có hai con?

Xét predecessor `y = max(z.left)`:

- `y` không thể có con phải. Nếu có, nút đó có khóa lớn hơn `y.key` và vẫn nằm trong cây con trái của `z`, mâu thuẫn với việc `y` là khóa lớn nhất.
- `y` có thể có con trái.

Vì thế predecessor có **nhiều nhất một con**, và nếu có thì chỉ là con trái.

Tương tự, successor `y = min(z.right)`:

- `y` không thể có con trái, vì khi đó tồn tại khóa nhỏ hơn `y.key` trong cây con phải của `z`.
- `y` có thể có con phải.

Vì thế successor có **nhiều nhất một con**, và nếu có thì chỉ là con phải.

Đây là lý do bước xóa nút thay thế luôn quy về trường hợp **0 hoặc 1 con**.

## 4. Xóa bằng successor

Ta có BST:

```text
                     50
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80
                         /
                        55
```

Cần xóa 50. Successor của 50 là 55, vì 55 là khóa nhỏ nhất trong cây con phải.

Có hai cách cài đặt tương đương về mặt thứ tự:

1. **Chép dữ liệu:** chép khóa và giá trị của nút 55 vào nút 50, rồi xóa nút 55 ở vị trí cũ.
2. **Di chuyển nút:** gỡ nút 55 khỏi vị trí cũ và nối chính nút 55 vào vị trí của nút 50.

### 4.1. Successor nằm sâu hơn trong cây con phải

Trong ví dụ, successor 55 là con trái của 60:

```text
Trước khi xóa 50:

                     50
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80
                         /
                        55
```

Bước 1: gỡ 55 khỏi vị trí cũ. Vì 55 không có con trái nhưng có thể có con phải, ta nối cha cũ của nó (60) với con phải của nó. Trong hình này 55 không có con nên `60.left = None`.

Bước 2: thay 50 bằng 55, gắn cây con trái 30 và cây con phải 70 vào nút 55.

Kết quả:

```text
                     55
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80
```

Inorder vẫn là:

```text
20, 30, 40, 55, 60, 70, 80
```

Ta đã loại đúng khóa 50, không làm mất khóa nào khác và giữ thứ tự tăng dần.

### 4.2. Successor là con phải trực tiếp

Xét trường hợp:

```text
       50
      /  \
    30    70
            \
             80
```

Successor là 70, tức **con phải trực tiếp của nút cần xóa**. Ta không được gỡ 70 khỏi vị trí cũ trước khi thay nút gốc, vì 70 đang chính là cây con phải của nút cần xóa. Thuật toán phải phân biệt:

- Nếu successor có cha là `z`, giữ nguyên cây con phải hiện tại của successor.
- Nếu successor nằm sâu hơn, trước tiên nối cha cũ của successor với con phải của successor, rồi mới gắn successor với cây con phải cũ của `z`.

Đây là nhánh điều kiện quan trọng trong thuật toán transplant.

## 5. Xóa bằng predecessor

Ta cũng có thể chọn predecessor thay vì successor. Với cây mẫu, predecessor của 50 là 40.

```text
Trước:

                     50
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80

Sau khi thay 50 bằng 40:

                     40
                   /    \
                 30      70
                /       /  \
              20       60   80
```

Nếu 40 là lá, chỉ cần gỡ nó khỏi cha cũ (30), sau đó nối nút 40 vào vị trí của 50. Inorder mới là `20, 30, 40, 60, 70, 80`.

### 5.1. Predecessor có con trái

Predecessor là nút lớn nhất của cây con trái, nên không có con phải nhưng **có thể có con trái**. Khi gỡ predecessor khỏi vị trí cũ, phải nối cha cũ của nó với cây con trái ấy.

```text
                   50
                  /
                30
               /  \
             20    40
                  /
                 35

predecessor(50) = 40
```

Khi gỡ 40 khỏi cây con trái, `30.right` phải nối tới 35. Sau đó 40 được đưa lên thay 50, giữ `40.left = 30` và `40.right = cây con phải cũ của 50`.

### 5.2. Predecessor là con trái trực tiếp

```text
       50
      /  \
    30    70
   /  \
  20  40
```

Predecessor là 40, con phải trực tiếp của 30. Ta thay 50 bằng 40, giữ nguyên cây con trái của 40 (nếu có) và gắn cây con phải cũ của 50 vào `40.right`.

Cũng giống successor, phải phân biệt predecessor là **con trái trực tiếp** hay nằm sâu hơn.

## 6. Thuật toán dùng thao tác transplant

Một cách triển khai rõ ràng là lưu `parent` trong mỗi nút. Hàm `transplant(u, v)` thay nút `u` trong vị trí của cha bằng nút `v`:

- Nếu `u` là root, `v` trở thành root.
- Nếu `u` là con trái của cha, thay `parent.left = v`.
- Nếu `u` là con phải, thay `parent.right = v`.
- Nếu `v` khác `None`, cập nhật `v.parent` thành cha cũ của `u`.

Hàm này chỉ thay **một liên kết tại cha** và liên kết ngược `parent` của nút thay thế. Nó không tự gắn các cây con khác; thuật toán xóa phải thực hiện các bước đó theo đúng thứ tự.

### 6.1. Cài đặt BST đầy đủ bằng Python

Mã dùng khóa số nguyên duy nhất để tập trung vào logic xóa. Khi chèn khóa đã tồn tại, map cập nhật value tại nút hiện tại. Các nút có liên kết cha để transplant sửa cây bằng số thao tác con trỏ hằng số.

```python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    key: int
    value: object
    left: Node | None = None
    right: Node | None = None
    parent: Node | None = None


class BSTMap:
    def __init__(self):
        self.root: Node | None = None
        self.size = 0

    def find_node(self, key: int) -> Node | None:
        current = self.root
        while current is not None:
            if key == current.key:
                return current
            if key < current.key:
                current = current.left
            else:
                current = current.right
        return None

    def put(self, key: int, value: object) -> None:
        if self.root is None:
            self.root = Node(key, value)
            self.size = 1
            return

        current = self.root
        parent = None

        while current is not None:
            parent = current
            if key == current.key:
                current.value = value
                return
            if key < current.key:
                current = current.left
            else:
                current = current.right

        new_node = Node(key, value, parent=parent)
        if key < parent.key:
            parent.left = new_node
        else:
            parent.right = new_node
        self.size += 1

    @staticmethod
    def minimum(node: Node) -> Node:
        while node.left is not None:
            node = node.left
        return node

    @staticmethod
    def maximum(node: Node) -> Node:
        while node.right is not None:
            node = node.right
        return node

    def _transplant(self, old: Node, new: Node | None) -> None:
        parent = old.parent

        if parent is None:
            self.root = new
        elif old is parent.left:
            parent.left = new
        else:
            parent.right = new

        if new is not None:
            new.parent = parent

    def _detach(self, node: Node) -> None:
        node.left = None
        node.right = None
        node.parent = None

    def delete(self, key: int, replacement: str = "successor") -> bool:
        if replacement not in ("successor", "predecessor"):
            raise ValueError("replacement phải là successor hoặc predecessor")

        z = self.find_node(key)
        if z is None:
            return False

        if z.left is None:
            self._transplant(z, z.right)

        elif z.right is None:
            self._transplant(z, z.left)

        elif replacement == "successor":
            y = self.minimum(z.right)

            if y.parent is not z:
                self._transplant(y, y.right)
                y.right = z.right
                y.right.parent = y

            self._transplant(z, y)
            y.left = z.left
            y.left.parent = y

        else:
            y = self.maximum(z.left)

            if y.parent is not z:
                self._transplant(y, y.left)
                y.left = z.left
                y.left.parent = y

            self._transplant(z, y)
            y.right = z.right
            y.right.parent = y

        self._detach(z)
        self.size -= 1
        return True

    def inorder_items(self):
        pending: list[Node] = []
        current = self.root

        while current is not None or pending:
            while current is not None:
                pending.append(current)
                current = current.left

            current = pending.pop()
            yield current.key, current.value
            current = current.right

    def __len__(self) -> int:
        return self.size
```

### 6.2. Đọc nhánh successor

Với nút cần xóa `z` có hai con:

1. `y = minimum(z.right)`. Nút `y` không có con trái.
2. Nếu `y.parent is not z`, `y` nằm sâu hơn. Gỡ `y` bằng cách thay nó bằng `y.right`; đây là cây con duy nhất có thể có ở vị trí cũ.
3. Gắn cây con phải cũ của `z` vào `y.right`.
4. Thay `z` bằng `y`.
5. Gắn cây con trái cũ của `z` vào `y.left`.

Nếu `y.parent is z`, successor chính là con phải trực tiếp. Ta không gỡ `y` khỏi cây con phải trước; chỉ thay `z` bằng `y` rồi gắn cây con trái cũ của `z`.

### 6.3. Đọc nhánh predecessor

Đối xứng với successor:

1. `y = maximum(z.left)`. Nút `y` không có con phải.
2. Nếu `y.parent is not z`, `y` nằm sâu hơn. Gỡ `y` bằng cách thay nó bằng `y.left`.
3. Gắn cây con trái cũ của `z` vào `y.left`.
4. Thay `z` bằng `y`.
5. Gắn cây con phải cũ của `z` vào `y.right`.

Nếu `y.parent is z`, predecessor là con trái trực tiếp. Ta giữ nguyên cây con trái của `y` và chỉ gắn cây con phải cũ của `z`.

### 6.4. Vì sao phải phân biệt nút thay thế trực tiếp?

Nếu successor chính là `z.right`, ta không được gỡ successor khỏi vị trí đó như trường hợp nằm sâu hơn trước khi thay `z`. Nếu làm vậy, có thể mất liên kết tới cây con phải hoặc gán lại sai quan hệ cha–con. Điều kiện `y.parent is not z` phân biệt hai tình huống:

- **Nằm sâu hơn:** phải gỡ `y` khỏi cha cũ trước, rồi nối cây con phải của `z`.
- **Con trực tiếp:** không cần gỡ khỏi cây con phải của `z`; chỉ thay `z` bằng `y`.

Predecessor có quy tắc đối xứng.

## 7. Chép khóa/giá trị thay vì di chuyển nút

Một cách phổ biến khác không cần di chuyển đối tượng successor/predecessor lên vị trí của `z`:

1. Tìm successor `y`.
2. Chép `y.key` và `y.value` vào `z`.
3. Xóa nút `y` tại vị trí cũ bằng thao tác xóa nút có tối đa một con.

Với successor:

```python
def delete_by_copying_successor(self, key: int) -> bool:
    z = self.find_node(key)
    if z is None:
        return False

    if z.left is None:
        self._transplant(z, z.right)
    elif z.right is None:
        self._transplant(z, z.left)
    else:
        successor = self.minimum(z.right)
        z.key = successor.key
        z.value = successor.value
        self._transplant(successor, successor.right)
        self._detach(successor)

    self.size -= 1
    return True
```

Nếu dùng predecessor, thay `minimum(z.right)` bằng `maximum(z.left)` và khi xóa predecessor, thay nó bằng `predecessor.left`.

### 7.1. So sánh chép payload và transplant

| Tiêu chí | Chép khóa/giá trị | Di chuyển nút bằng transplant |
|---|---|---|
| Đối tượng `z` ban đầu | Vẫn ở vị trí cũ, nhưng mang khóa/giá trị mới. | Bị gỡ khỏi cây. |
| Đối tượng successor/predecessor | Bị gỡ khỏi vị trí cũ. | Được di chuyển lên vị trí của `z`. |
| Liên kết con | Thường đơn giản hơn nếu chỉ có left/right; vẫn phải sửa cha nếu có parent. | Phải nối lại cả cây con trái/phải theo đúng thứ tự. |
| Tham chiếu ngoài tới nút | Tham chiếu tới `z` vẫn sống nhưng nội dung khóa thay đổi. | Tham chiếu tới `z` thấy nút đã bị tháo; tham chiếu tới `y` vẫn là nút `y` nhưng vị trí thay đổi. |
| Khóa/value phức tạp | Cần định nghĩa việc sao chép payload và quyền sở hữu. | Chuyển đối tượng nút, không cần sao chép sâu payload. |
| Tính đúng BST | Đúng nếu chép cả khóa/value nhất quán và xóa đúng nút thay thế. | Đúng nếu transplant và cập nhật mọi parent/child đúng. |

Với một map lưu cặp khóa–giá trị, **không được chỉ chép khóa mà quên giá trị tương ứng**. Khi đó `get(key)` có thể trả dữ liệu của khóa khác.

Cả hai cách đều có thể đúng. Chọn theo hợp đồng API và việc ứng dụng có giữ tham chiếu tới **đối tượng nút** hay không. Nếu nút là chi tiết nội bộ và không ai giữ tham chiếu, chép payload có thể đơn giản hơn. Nếu cần giữ identity của nút kế nhiệm/tiền nhiệm, transplant có thể phù hợp hơn.

## 8. Kiểm tra bất biến BST và liên kết cha

Sau khi xóa, cần kiểm tra hai nhóm điều kiện:

1. **Thứ tự khóa:** mọi khóa trong cây con trái nhỏ hơn nút hiện tại, mọi khóa trong cây con phải lớn hơn.
2. **Liên kết cha:** root có `parent is None`; nếu `node.left` khác `None`, thì `node.left.parent is node`, tương tự cho con phải.

Một phép kiểm tra BST chỉ so sánh với cha trực tiếp là chưa đủ. Ví dụ:

```text
       50
      /
     30
       \
        60   ← lớn hơn 50, sai dù 60 > 30
```

Cần kiểm tra theo **khoảng giới hạn tổ tiên**.

### 8.1. Hàm kiểm tra

```python
def validate_bst(node, low=None, high=None, parent=None) -> bool:
    if node is None:
        return True

    if node.parent is not parent:
        return False
    if low is not None and not (low < node.key):
        return False
    if high is not None and not (node.key < high):
        return False

    return (
        validate_bst(node.left, low, node.key, node)
        and validate_bst(node.right, node.key, high, node)
    )


def keys_inorder(tree: BSTMap) -> list[int]:
    return [key for key, _ in tree.inorder_items()]
```

Hàm trên giả định khóa là số nguyên và `None` chỉ được dùng làm cận không tồn tại. Nếu `None` là một khóa hợp lệ, hãy dùng sentinel riêng cho cận vô hạn.

### 8.2. Kiểm thử xóa bằng successor

```python
def build_sample() -> BSTMap:
    tree = BSTMap()
    for key in [50, 30, 70, 20, 40, 60, 80, 55, 57]:
        tree.put(key, f"value-{key}")
    return tree


tree = build_sample()
assert keys_inorder(tree) == [20, 30, 40, 50, 55, 57, 60, 70, 80]
assert tree.delete(50, replacement="successor")
assert keys_inorder(tree) == [20, 30, 40, 55, 57, 60, 70, 80]
assert tree.size == 8
assert validate_bst(tree.root)
assert tree.find_node(55).value == "value-55"
assert tree.find_node(50) is None
```

### 8.3. Kiểm thử xóa bằng predecessor

```python
tree = build_sample()
assert tree.delete(50, replacement="predecessor")
assert keys_inorder(tree) == [20, 30, 40, 55, 57, 60, 70, 80]
assert tree.size == 8
assert validate_bst(tree.root)
assert tree.find_node(40).value == "value-40"
assert tree.find_node(50) is None
```

### 8.4. Trường hợp nút thay thế trực tiếp

```python
successor_direct = BSTMap()
for key in [50, 30, 70, 80]:
    successor_direct.put(key, key)

assert successor_direct.delete(50, replacement="successor")
assert list(successor_direct.inorder_items()) == [
    (30, 30), (70, 70), (80, 80)
]
assert validate_bst(successor_direct.root)

predecessor_direct = BSTMap()
for key in [50, 30, 70, 20]:
    predecessor_direct.put(key, key)

assert predecessor_direct.delete(50, replacement="predecessor")
assert list(predecessor_direct.inorder_items()) == [
    (20, 20), (30, 30), (70, 70)
]
assert validate_bst(predecessor_direct.root)
```

### 8.5. Trường hợp nút thay thế có một con

```python
# Successor 55 có con phải 57.
with_successor_child = BSTMap()
for key in [50, 30, 70, 60, 80, 55, 57]:
    with_successor_child.put(key, key)

assert with_successor_child.delete(50, replacement="successor")
assert list(with_successor_child.inorder_items()) == [
    (30, 30), (55, 55), (57, 57), (60, 60), (70, 70), (80, 80)
]
assert validate_bst(with_successor_child.root)

# Predecessor 45 có con trái 43.
with_predecessor_child = BSTMap()
for key in [50, 30, 70, 20, 40, 45, 43]:
    with_predecessor_child.put(key, key)

assert with_predecessor_child.delete(50, replacement="predecessor")
assert list(with_predecessor_child.inorder_items()) == [
    (20, 20), (30, 30), (40, 40), (43, 43), (45, 45), (70, 70)
]
assert validate_bst(with_predecessor_child.root)
```

Các ví dụ này kiểm tra phần dễ bị bỏ sót: khi gỡ successor, phải nối **con phải** của nó vào vị trí cũ; khi gỡ predecessor, phải nối **con trái** của nó vào vị trí cũ.

## 9. Chọn predecessor hay successor?

Cả hai phương pháp đều đúng. Một số tiêu chí lựa chọn:

### 9.1. Dựa trên độ sâu hai cây con

- Predecessor nằm sâu nhất về bên phải trong cây con trái.
- Successor nằm sâu nhất về bên trái trong cây con phải.

Nếu một bên có đường tìm ngắn hơn, lấy nút thay thế ở bên đó có thể đi qua ít liên kết hơn. Tuy nhiên, với BST không cân bằng, việc biết trước bên nào nông hơn có thể đòi hỏi metadata chiều cao cây con. Không nên giả định luôn có sẵn thông tin này.

### 9.2. Dựa trên kích thước cây con

Một số triển khai chọn predecessor từ cây con lớn hơn hoặc successor từ cây con còn lại để tránh làm mất cân bằng quá nhiều trong thực tế. Đây là **heuristic**, không phải bảo đảm cây vẫn cân bằng.

Nếu cần bảo đảm chiều cao logarithmic, phải dùng cấu trúc tự cân bằng như AVL hoặc Red–Black Tree và cập nhật metadata/rotation theo thuật toán của cây đó. Chọn predecessor hoặc successor đơn thuần không tự cân bằng BST.

### 9.3. Chọn luân phiên

Có thể chọn predecessor và successor luân phiên giữa các lần xóa để tránh thiên lệch trong một số workload. Nhưng điều này không thay thế invariant cân bằng và không bảo đảm chống lại mọi chuỗi đầu vào xấu.

### 9.4. Bảng so sánh

| Tiêu chí | Predecessor | Successor |
|---|---|---|
| Vị trí lấy | Lớn nhất cây con trái | Nhỏ nhất cây con phải |
| Đường tìm | Đi trái một lần, sau đó đi phải hết mức | Đi phải một lần, sau đó đi trái hết mức |
| Nút thay thế có thể có con nào? | Chỉ có thể có con trái | Chỉ có thể có con phải |
| Khi gỡ khỏi vị trí cũ | Thay bằng con trái nếu có | Thay bằng con phải nếu có |
| Khi đưa lên vị trí `z` | Gắn cây con phải cũ của `z`; giữ/gắn cây con trái | Gắn cây con trái cũ của `z`; giữ/gắn cây con phải |
| Tính đúng BST | Đúng | Đúng |

## 10. Chứng minh vì sao thay thế vẫn giữ BST

Gọi `z` là nút có hai con, `L` là cây con trái và `R` là cây con phải.

Theo invariant BST ban đầu:

\[
\forall x\in L:\ x.key<z.key
\]

\[
\forall y\in R:\ y.key>z.key.
\]

### 10.1. Chọn successor `s = min(R)`

Theo định nghĩa minimum:

- Không có khóa trong `R` nhỏ hơn `s.key`.
- Vì `s` thuộc `R`, `s.key > z.key`.
- Mọi khóa trong `L` nhỏ hơn `z.key`, nên cũng nhỏ hơn `s.key`.
- Mọi khóa còn lại trong `R` lớn hơn `s.key` (vì khóa phân biệt).

Do đó, khi đặt `s` vào vị trí của `z` và gắn `L` làm cây trái, phần còn lại của `R` làm cây phải, cả hai quan hệ thứ tự đều đúng.

Việc gỡ `s` ở vị trí cũ không phá BST vì `s` không có con trái; thay nó bằng cây con phải (nếu có) vẫn nằm trong khoảng hợp lệ của cha cũ.

### 10.2. Chọn predecessor `p = max(L)`

Đối xứng:

- Không có khóa trong `L` lớn hơn `p.key`.
- `p.key < z.key`.
- Mọi khóa trong `R` lớn hơn `z.key`, nên lớn hơn `p.key`.
- Mọi khóa còn lại trong `L` nhỏ hơn `p.key`.

Vì vậy, đặt `p` vào vị trí `z`, gắn phần `L` còn lại bên trái và `R` bên phải vẫn giữ đúng thứ tự.

`p` không có con phải; thay nó ở vị trí cũ bằng con trái (nếu có) giữ đúng khoảng khóa của cha cũ.

### 10.3. Số lượng nút

Thao tác xóa hai con:

- Di chuyển hoặc chép dữ liệu của một khóa thay thế.
- Loại bỏ đúng một nút ở vị trí cũ của khóa thay thế (hoặc nút `z`, tùy cách cài).
- Không tạo thêm nút logic và không làm mất các khóa khác.

Vì vậy, kích thước BST giảm đúng một nếu `z` tồn tại. Nếu khóa không tồn tại, `size` không đổi.

## 11. Độ phức tạp thời gian và bộ nhớ

Gọi `n` là số nút trong BST và `h` là chiều cao cây.

| Công việc | Thời gian |
|---|---:|
| Tìm nút cần xóa `z` | O(h) |
| Tìm successor bằng minimum cây con phải | O(h) |
| Tìm predecessor bằng maximum cây con trái | O(h) |
| Transplant và gắn lại một số liên kết | O(1) |
| Toàn bộ xóa bằng predecessor hoặc successor | O(h) |

Tìm nút và tìm nút thay thế đi qua các đường trong cây; tổng chiều dài các đường này không vượt một hằng số lần chiều cao. Các thao tác nối liên kết chỉ sửa một số con trỏ.

### 11.1. Cây cân bằng và cây lệch

| Hình dạng BST | Chiều cao | Xóa một khóa |
|---|---:|---:|
| Cân bằng | O(log n) | O(log n) |
| Lệch thành chuỗi | O(n) | O(n) |

BST thông thường **không tự bảo đảm cân bằng**. Nếu chèn khóa tăng dần `10,20,30,40,...`, cây có thể thành một đường dài. Khi đó cả tìm, tìm successor/predecessor và xóa đều có thể tuyến tính.

Với AVL hoặc Red–Black Tree, chiều cao được giữ O(log n). Sau khi xóa, cây có thể phải **rebalance**; tổng thao tác vẫn O(log n) theo bảo đảm của cấu trúc cân bằng tương ứng. Không được lấy riêng bước transplant của BST thường rồi kết luận mọi cây tự cân bằng đều chỉ cần đúng các bước ấy.

### 11.2. Bộ nhớ

Với cài đặt iterative dùng `parent`:

- Tìm `z`, predecessor/successor và transplant dùng O(1) bộ nhớ phụ.
- Không cần stack đệ quy.
- Mỗi nút lưu thêm một tham chiếu `parent`, tức O(n) tham chiếu cho toàn cấu trúc.

Nếu cài đệ quy không dùng parent pointer, stack lời gọi có thể O(h). Việc sao chép/di chuyển một cặp tham chiếu khóa–giá trị cũng O(1) trong mô hình dữ liệu kích thước cố định; sao chép sâu một object lớn có chi phí riêng.

## 12. Trường hợp biên cần kiểm tra

1. **Xóa khóa không tồn tại:** trả thất bại hoặc `False`; không đổi `size`.
2. **Xóa root có hai con:** predecessor/successor phải trở thành root mới; `root.parent` phải là `None`.
3. **Successor là con phải trực tiếp:** không gỡ nó theo nhánh “nằm sâu hơn”.
4. **Predecessor là con trái trực tiếp:** giữ cây con trái của predecessor, chỉ gắn cây con phải cũ của `z`.
5. **Nút thay thế có một con:** nối đứa con đó với cha cũ ở vị trí cũ.
6. **Nút thay thế là lá:** vị trí cũ trở thành `None`.
7. **Cây chỉ có một nút:** xóa root khiến cây rỗng và `size=0`.
8. **Nút cần xóa chỉ có một con:** không cần predecessor/successor; transplant trực tiếp.
9. **Khóa trùng:** phải theo chính sách đã chọn; mã bài dùng một nút mỗi khóa và cập nhật value khi chèn trùng.
10. **Parent pointer:** mọi lần nối `left/right` phải cập nhật `child.parent`; root không có cha.
11. **Tham chiếu ngoài tới nút:** chép payload và transplant có tác động khác nhau tới identity của nút.
12. **Cây cân bằng:** nếu có metadata height/color/size, phải cập nhật và rebalance sau khi thay đổi liên kết.

## 13. Những lỗi thường gặp

1. **Chọn successor là nút lớn nhất cây con phải.** Đó là sai; successor là nút **nhỏ nhất** ở cây con phải.
2. **Chọn predecessor là nút nhỏ nhất cây con trái.** Đó là sai; predecessor là nút **lớn nhất** ở cây con trái.
3. **Quên xóa successor/predecessor ở vị trí cũ.** Nếu chỉ chép khóa mà không xóa nút thay thế, cây có khóa trùng và `size` sai.
4. **Chỉ chép khóa mà quên chép value.** Map có thể trả giá trị không tương ứng với khóa.
5. **Giả định successor luôn là con trái trực tiếp của `z`.** Nó có thể nằm sâu hơn, đi theo nhiều liên kết trái.
6. **Quên nối con phải của successor vào vị trí cũ.** Successor không có con trái nhưng có thể có con phải.
7. **Quên nối con trái của predecessor vào vị trí cũ.** Predecessor không có con phải nhưng có thể có con trái.
8. **Xử lý successor trực tiếp như successor nằm sâu hơn.** Có thể làm mất cây con phải của nút thay thế.
9. **Xử lý predecessor trực tiếp như predecessor nằm sâu hơn.** Có thể làm mất cây con trái của nút thay thế.
10. **Quên cập nhật parent pointer.** Cây nhìn theo `left/right` có thể đúng nhưng lần ngược `parent` sai.
11. **Quên cập nhật root khi xóa root.** Root mới phải là nút thay thế hoặc con duy nhất; parent của root mới phải `None`.
12. **Giảm `size` khi khóa không tồn tại.** Kích thước logic không còn bằng số nút thực tế.
13. **Coi BST thường luôn có chiều cao logarithmic.** Cây có thể lệch; xóa khi đó O(n).
14. **Cho rằng chọn predecessor hay successor tự cân bằng cây.** Hai lựa chọn chỉ giữ thứ tự BST, không đảm bảo height.
15. **Không nghĩ tới identity của nút.** Chép payload làm đối tượng `z` đổi khóa; transplant làm đối tượng thay thế đổi vị trí.
16. **Dùng so sánh trực tiếp trên khóa không có thứ tự.** BST cần comparator nhất quán; kiểu khóa không hỗ trợ thứ tự phù hợp thì thuật toán không hợp lệ.

## 14. Tự kiểm tra

**Câu 1.** Trong BST, predecessor của khóa `50` là gì nếu cây con trái chứa `20,30,40`?

**Đáp án:** `40`, khóa lớn nhất trong cây con trái.

**Câu 2.** Successor của `50` là gì nếu cây con phải chứa `55,60,70,80`?

**Đáp án:** `55`, khóa nhỏ nhất trong cây con phải.

**Câu 3.** Tại sao successor không có con trái?

**Đáp án:** Nếu có con trái, sẽ tồn tại một khóa nhỏ hơn successor nhưng vẫn nằm trong cây con phải, mâu thuẫn với việc successor là khóa nhỏ nhất ở cây con phải.

**Câu 4.** Predecessor có thể có con nào?

**Đáp án:** Có thể có con trái, nhưng không có con phải. Vì vậy khi gỡ predecessor ở vị trí cũ, phải thay nó bằng cây con trái nếu có.

**Câu 5.** Khi successor là con phải trực tiếp của nút cần xóa, bước gắn lại có gì khác?

**Đáp án:** Không gỡ successor khỏi vị trí con phải cũ trước. Nó đã là cây con phải của `z`; chỉ thay `z` bằng successor và gắn cây con trái cũ của `z`.

**Câu 6.** Nếu successor nằm sâu hơn trong cây con phải và có con phải, phải làm gì?

**Đáp án:** Thay successor ở vị trí cũ bằng chính con phải của nó, rồi gắn cây con phải cũ của `z` vào successor trước khi đưa successor lên vị trí `z`.

**Câu 7.** Hai cách predecessor và successor có giữ thứ tự inorder không?

**Đáp án:** Có. Predecessor là phần tử ngay trước `z`, successor là phần tử ngay sau `z`; đặt một trong hai vào vị trí `z` rồi xóa vị trí cũ giữ thứ tự của mọi khóa còn lại.

**Câu 8.** Vì sao bước xóa nút thay thế đơn giản hơn xóa nút ban đầu?

**Đáp án:** Predecessor không có con phải; successor không có con trái. Mỗi nút thay thế có nhiều nhất một con, nên chỉ cần nối cha với cây con duy nhất nếu có.

**Câu 9.** Khi dùng transplant, vì sao cần cập nhật `new.parent`?

**Đáp án:** Để liên kết ngược phản ánh đúng cha mới. Nếu không, duyệt lên bằng parent pointer và các thao tác tiếp theo có thể sai.

**Câu 10.** Xóa một nút hai con trong BST lệch có thể tốn bao lâu?

**Đáp án:** O(h), và h có thể O(n) trong cây lệch. Cây cân bằng có h=O(log n).

**Câu 11.** Chép khóa/value và di chuyển nút khác nhau thế nào đối với tham chiếu ngoài?

**Đáp án:** Chép payload giữ đối tượng nút `z` nhưng đổi nội dung khóa/value; transplant gỡ `z` và di chuyển chính nút predecessor/successor lên vị trí đó. API có giữ tham chiếu nút phải cân nhắc identity.

**Câu 12.** Chọn successor thay vì predecessor có đảm bảo cây sau xóa cân bằng hơn không?

**Đáp án:** Không. Cả hai chỉ bảo toàn invariant BST. Cân bằng cần thuật toán riêng như AVL hoặc Red–Black Tree.

## Ghi nhớ

- Nút BST có **hai con** không thể bị gỡ trực tiếp mà bỏ mặc hai cây con; cần chọn một khóa thay thế giữ được thứ tự inorder.
- **Predecessor = max(cây con trái)**; nó không có con phải và có thể có con trái.
- **Successor = min(cây con phải)**; nó không có con trái và có thể có con phải.
- Sau khi chọn, gỡ nút thay thế ở vị trí cũ bằng cách nối cha với cây con duy nhất (nếu có), rồi đặt khóa thay thế vào vị trí nút cần xóa.
- Phải phân biệt trường hợp nút thay thế là **con trực tiếp** với trường hợp nằm sâu hơn; cập nhật đầy đủ `left`, `right`, `parent`, `root` và `size`.
- Hai phương pháp đều có thời gian **O(h)**; cây cân bằng cho O(log n), BST lệch có thể O(n). Chọn cách chép payload hay transplant theo hợp đồng identity của nút và cách quản lý dữ liệu.
