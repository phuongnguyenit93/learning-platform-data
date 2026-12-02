# Chèn, xóa và quay trong treap

Một cây tìm kiếm nhị phân (BST) có thể trở nên rất cao nếu các khóa được chèn theo thứ tự tăng dần: cây khi đó gần như một danh sách liên kết, khiến tìm kiếm và cập nhật tốn `O(n)`. **Treap** kết hợp hai quy tắc: thứ tự tìm kiếm của BST theo khóa và thứ tự heap theo độ ưu tiên ngẫu nhiên. Các phép quay (rotation) giữ nguyên thứ tự khóa nhưng thay đổi cấu trúc cây để khôi phục thứ tự heap.

Mỗi node có một khóa `key` và một độ ưu tiên `priority` được chọn ngẫu nhiên, độc lập với khóa. Treap thường giữ khóa theo BST và priority theo max-heap: node cha có priority lớn hơn node con. Khi chèn, node mới được đưa vào đúng vị trí BST rồi quay lên nếu priority của nó cao hơn cha. Khi xóa, ta đưa node cần xóa xuống thấp bằng các phép quay cho tới khi có thể tháo node khỏi cây.

Bài thuộc chương **Cấu trúc ngẫu nhiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **chèn, xóa và quay trong treap**, cách hai bất biến BST/heap phối hợp, và vì sao priority ngẫu nhiên giúp chiều cao kỳ vọng là `O(log n)`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích treap kết hợp thứ tự BST theo khóa và thứ tự heap theo priority.
2. Phân biệt khóa tìm kiếm với priority ngẫu nhiên.
3. Mô tả hai bất biến mà mọi treap hợp lệ phải duy trì.
4. Thực hiện phép quay phải và quay trái, đồng thời giải thích vì sao thứ tự inorder không đổi.
5. Chèn một khóa bằng cách chèn BST rồi quay node lên theo priority.
6. Xóa một khóa bằng cách quay node xuống rồi tháo node, hoặc ghép hai cây con.
7. Xử lý khóa trùng bằng multiplicity mà không tạo nhiều node có cùng khóa.
8. Phân tích độ phức tạp kỳ vọng `O(log n)` và trường hợp xấu `O(n)`.
9. Giải thích vai trò của tính ngẫu nhiên và các giả định trong phân tích kỳ vọng.
10. So sánh treap với BST thường, AVL tree, Red-Black tree và skip list.

## 2. Treap là gì?

Tên **treap** ghép từ *tree* và *heap*. Mỗi node mang hai giá trị:

- `key`: xác định vị trí node trong cây tìm kiếm nhị phân.
- `priority`: xác định vị trí node trong heap.

Bài này dùng **max-heap theo priority**:

\[
priority(parent)\ge priority(child).
\]

Đồng thời, treap phải giữ quy tắc BST:

\[
\text{mọi key ở cây con trái}<key(node)
<\text{mọi key ở cây con phải}.
\]

Ví dụ:

```text
                  40 (priority 90)
                 /                \
        20 (priority 70)       60 (priority 80)
          /       \              /       \
      10 (20)  30 (50)        50 (30)  70 (40)
```

Các khóa thỏa BST: `10 < 20 < 30 < 40 < 50 < 60 < 70`. Các priority cũng thỏa max-heap: `90` lớn hơn `70` và `80`; mỗi node cha tiếp tục có priority không nhỏ hơn các con.

Nếu chỉ giữ bất biến BST, cây có thể lệch. Nếu chỉ giữ bất biến heap theo priority, thứ tự khóa sẽ không được bảo đảm. Treap cần **cả hai bất biến cùng lúc**.

## 3. Hai bất biến của treap

Một treap hợp lệ duy trì:

**Bất biến 1 — BST theo key**

- Với mọi node trong cây con trái của `x`, khóa nhỏ hơn `x.key`.
- Với mọi node trong cây con phải của `x`, khóa lớn hơn `x.key`.
- Trong bài này, mỗi khóa phân biệt chỉ có một node; số lần xuất hiện được lưu ở `count`.

**Bất biến 2 — Max-heap theo priority**

- Priority của node cha lớn hơn hoặc bằng priority của node con.
- Trong phần code, ta so sánh cặp `(priority, key)` để có thứ tự toàn phần kể cả khi hai priority ngẫu nhiên trùng nhau.

Thứ tự inorder của treap luôn là các khóa tăng dần. Priority quyết định hình dạng cây, nhưng không thay đổi thứ tự sắp xếp của các khóa.

## 4. Vì sao cần priority ngẫu nhiên?

Nếu chỉ chèn theo BST, hình dạng cây phụ thuộc mạnh vào thứ tự đầu vào. Chèn các khóa:

```text
10, 20, 30, 40, 50
```

có thể tạo thành một nhánh phải dài:

```text
10
  \
  20
    \
    30
      \
      40
        \
        50
```

Chiều cao là `n-1`, và tìm kiếm có thể tốn `O(n)`.

Treap gán priority ngẫu nhiên độc lập với key. Với một tập khóa cố định và các priority độc lập, liên tục, thứ tự priority tạo ra hình dạng tương đương một random BST. Do đó chiều cao kỳ vọng là `O(log n)`.

Priority không được chọn bằng một công thức tất định đơn giản phụ thuộc vào key, chẳng hạn `priority = key`, vì khi đó dữ liệu có thể tạo ra cây lệch có chủ đích.

## 5. Quay cây (rotation) là gì?

Phép quay là thao tác cục bộ thay đổi quan hệ cha-con giữa một node và một node con của nó. Quay phải quanh `x` đưa con trái `y` lên vị trí của `x`; quay trái làm điều đối xứng với con phải.

Phép quay có ba đặc điểm:

1. Chỉ thay đổi một số liên kết giữa các node.
2. Giữ nguyên thứ tự inorder, nên giữ bất biến BST.
3. Có thể sửa thứ tự heap ở vùng vừa thay đổi, nếu dùng đúng hướng quay trong thao tác chèn.

Mỗi phép quay tốn `O(1)` thời gian vì chỉ cập nhật một số con trỏ.

## 6. Quay phải

Giả sử `y` là con trái của `x`:

```text
          x                         y
         / \                       / \
        y   D       rotate        A   x
       / \          right            / \
      A   B                        B   D
```

Trước phép quay, thứ tự khóa là:

\[
A<y<B<x<D.
\]

Sau phép quay, thứ tự inorder vẫn là:

\[
A,\ y,\ B,\ x,\ D.
\]

Vì vậy bất biến BST được giữ nguyên.

Các bước cập nhật liên kết:

```text
ROTATE-RIGHT(x):
    y = x.left
    x.left = y.right
    y.right = x
    return y
```

Node `B` chuyển từ con phải của `y` thành con trái của `x`. Node `y` trở thành root mới của subtree. Node `D` không thay đổi.

Trong thao tác chèn, ta quay phải khi node con trái có priority cao hơn node cha:

\[
priority(y)>priority(x).
\]

Khi đó `y` được nâng lên và max-heap được khôi phục tại vùng quay.

## 7. Quay trái

Quay trái là ảnh đối xứng của quay phải:

```text
        x                              y
       / \                            / \
      A   y          rotate          x   D
         / \         left           / \
        B   D                      A   B
```

Thứ tự khóa trước và sau vẫn là:

\[
A<x<B<y<D.
\]

Mã giả:

```text
ROTATE-LEFT(x):
    y = x.right
    x.right = y.left
    y.left = x
    return y
```

Trong thao tác chèn, quay trái khi node con phải có priority cao hơn node cha.

## 8. Vì sao rotation giữ bất biến BST?

Xét quay phải. Trước khi quay, các đoạn khóa thỏa:

\[
A<y<B<x<D.
\]

Sau khi quay, cây có:

- `A` vẫn nằm dưới `y` ở bên trái.
- `B` chuyển thành cây con trái của `x`.
- `D` vẫn nằm bên phải `x`.
- `y` đứng trước `B`, `x` và `D` trong inorder.

Không có khóa nào đi qua sai phía của một node. Do đó thứ tự inorder không đổi và quy tắc BST vẫn đúng.

Quay trái có chứng minh đối xứng.

Lưu ý: **rotation tự nó không phải lúc nào cũng bảo toàn heap order**. Trong chèn, ta chỉ quay khi node con có priority cao hơn cha, nên phép quay sửa vi phạm heap vừa phát sinh. Trong xóa bằng cách quay node mục tiêu xuống, cạnh nối với node đang bị xóa có thể tạm thời vi phạm heap; node mục tiêu được loại bỏ trước khi cây được trả về. Phần còn lại mới là treap hợp lệ.

## 9. Chèn khóa: BST trước, heap sau

Giả sử cần chèn khóa `k`:

1. Tạo node mới với priority ngẫu nhiên.
2. Chèn node như BST thông thường theo `key`.
3. Khi đệ quy quay trở lên, nếu node con có priority cao hơn node cha, thực hiện rotation để đưa node con lên.
4. Tiếp tục tới root; nếu node mới có priority cao hơn root hiện tại, nó sẽ trở thành root mới.

Mã giả:

```text
INSERT(node, key):
    if node is NIL:
        return new Node(key, random_priority())

    if key == node.key:
        node.count += 1
        return node

    if key < node.key:
        node.left = INSERT(node.left, key)
        if higher(node.left, node):
            node = ROTATE-RIGHT(node)
    else:
        node.right = INSERT(node.right, key)
        if higher(node.right, node):
            node = ROTATE-LEFT(node)

    return node
```

Ở đây `higher(a,b)` so sánh priority theo quy ước max-heap. Nếu cho phép khóa trùng, ta tăng `count` ở node hiện có và không tạo priority mới.

## 10. Ví dụ chèn và các phép quay

Giả sử các priority minh họa đã được gán như sau:

| Key | Priority |
|---:|---:|
| 40 | 50 |
| 20 | 80 |
| 30 | 55 |

**Bước 1:** Chèn `40`, cây chỉ có một node:

```text
40 (50)
```

**Bước 2:** Chèn `20`. Theo BST, `20` nằm bên trái `40`. Nhưng priority `80` lớn hơn `50`, nên quay phải:

Trước:

```text
       40 (50)
       /
   20 (80)
```

Sau:

```text
   20 (80)
       \
       40 (50)
```

**Bước 3:** Chèn `30`. Theo BST, `30` là con trái của `40`. Priority `55` lớn hơn `50`, nên quay phải quanh `40`:

Trước:

```text
   20 (80)
       \
       40 (50)
       /
    30 (55)
```

Sau:

```text
   20 (80)
       \
       30 (55)
           \
           40 (50)
```

Kết quả giữ BST (`20 < 30 < 40`) và max-heap (`80 > 55 > 50`).

Trong triển khai thực tế, priority được sinh lúc tạo node. Bảng trên chỉ cố định các giá trị để ta theo dõi phép quay bằng tay.

## 11. Xóa khóa bằng cách quay node xuống

Khi tìm thấy node `x` cần xóa:

- Nếu `count > 1`, chỉ giảm count và giữ node.
- Nếu node không có con trái, thay node bằng con phải.
- Nếu node không có con phải, thay node bằng con trái.
- Nếu có cả hai con, nâng con có priority cao hơn lên bằng một phép quay; sau đó tiếp tục xóa `x` ở vị trí mới.

Với max-heap, chọn con có priority cao hơn trong hai con để đưa lên. Lặp lại cho tới khi node mục tiêu có tối đa một con và có thể được tháo khỏi cây.

Mã giả:

```text
DELETE(node, key):
    if node is NIL:
        return NIL, false

    if key < node.key:
        node.left, deleted = DELETE(node.left, key)
    else if key > node.key:
        node.right, deleted = DELETE(node.right, key)
    else:
        if node.count > 1:
            node.count -= 1
            return node, true

        if node.left is NIL:
            return node.right, true
        if node.right is NIL:
            return node.left, true

        if higher(node.left, node.right):
            node = ROTATE-RIGHT(node)
            node.right, deleted = DELETE(node.right, key)
        else:
            node = ROTATE-LEFT(node)
            node.left, deleted = DELETE(node.left, key)

    return node, deleted
```

Trong trường hợp có hai con, phép quay đưa node mục tiêu xuống một mức. Cạnh giữa node mới được nâng và node mục tiêu có thể tạm thời chưa thỏa heap order vì node mục tiêu vẫn có priority cao hơn; thuật toán tiếp tục đẩy node mục tiêu xuống và loại bỏ nó trước khi trả cây. Sau khi node mục tiêu biến mất, hai bất biến của treap được khôi phục.

## 12. Ví dụ xóa một node có hai con

Xét cây:

```text
             20 (80)
            /       \
        10 (70)    30 (55)
                       \
                       40 (50)
```

Ta muốn xóa `20`, node có hai con. Con trái `10` có priority `70`, cao hơn con phải `30` có priority `55`, nên quay phải quanh `20`:

```text
       10 (70)
             \
             20 (80)
                 \
                 30 (55)
                     \
                     40 (50)
```

Node `20` hiện nằm bên phải `10` và chỉ còn một con phải `30`. Thay node `20` bằng node `30`:

```text
       10 (70)
             \
             30 (55)
                 \
                 40 (50)
```

Kết quả cuối cùng có thứ tự BST `10 < 30 < 40` và priority max-heap `70 > 55 > 50`.

## 13. Xóa bằng merge hai cây con

Một cách diễn đạt khác là **ghép (merge)** hai cây con của node bị xóa. Giả sử node `x` có cây trái `L` và cây phải `R`. Mọi khóa trong `L` đều nhỏ hơn `x.key`, còn mọi khóa trong `R` đều lớn hơn `x.key`, nên có thể ghép chúng mà không phá BST.

Với max-heap:

1. Nếu một cây rỗng, trả cây còn lại.
2. Nếu priority root của `L` cao hơn root của `R`, root `L` là root mới; ghép `L.right` với `R`.
3. Ngược lại, root `R` là root mới; ghép `L` với `R.left`.

Mã giả:

```text
MERGE(L, R):
    if L is NIL:
        return R
    if R is NIL:
        return L

    if higher(L, R):
        L.right = MERGE(L.right, R)
        return L
    else:
        R.left = MERGE(L, R.left)
        return R
```

Khi tìm thấy node cần xóa, trả về `MERGE(node.left, node.right)`. Cách merge duy trì cả thứ tự BST và max-heap trong quá trình ghép. Nó tương đương về kết quả với việc xoay node mục tiêu xuống rồi tháo nó.

## 14. Cài đặt Python: treap có khóa trùng

Code dưới đây dùng:

- Max-heap theo cặp `(priority, key)`.
- Một node cho mỗi khóa phân biệt.
- `count` lưu số lần xuất hiện của khóa.
- Chèn bằng BST insert kết hợp rotation.
- Xóa một lần xuất hiện; nếu count về `0`, xóa node bằng rotation.
- `contains` và `inorder` để minh họa truy vấn.

```python
import random


class _TreapNode:
    __slots__ = ("key", "priority", "count", "left", "right")

    def __init__(self, key, priority):
        self.key = key
        self.priority = priority
        self.count = 1
        self.left = None
        self.right = None


class Treap:
    def __init__(self, seed=None):
        self.root = None
        self._rng = random.Random(seed)

    @staticmethod
    def _higher(a, b):
        # Key breaks the extremely rare equal-priority tie.
        return (a.priority, a.key) > (b.priority, b.key)

    @staticmethod
    def _rotate_right(node):
        pivot = node.left
        node.left = pivot.right
        pivot.right = node
        return pivot

    @staticmethod
    def _rotate_left(node):
        pivot = node.right
        node.right = pivot.left
        pivot.left = node
        return pivot

    def insert(self, key):
        self.root = self._insert(self.root, key)

    def _insert(self, node, key):
        if node is None:
            priority = self._rng.getrandbits(64)
            return _TreapNode(key, priority)

        if key == node.key:
            node.count += 1
            return node

        if key < node.key:
            node.left = self._insert(node.left, key)
            if self._higher(node.left, node):
                node = self._rotate_right(node)
        else:
            node.right = self._insert(node.right, key)
            if self._higher(node.right, node):
                node = self._rotate_left(node)

        return node

    def contains(self, key):
        node = self.root
        while node is not None:
            if key == node.key:
                return True
            if key < node.key:
                node = node.left
            else:
                node = node.right
        return False

    def delete(self, key):
        self.root, deleted = self._delete(self.root, key)
        return deleted

    def _delete(self, node, key):
        if node is None:
            return None, False

        if key < node.key:
            node.left, deleted = self._delete(node.left, key)
        elif key > node.key:
            node.right, deleted = self._delete(node.right, key)
        else:
            if node.count > 1:
                node.count -= 1
                return node, True

            if node.left is None:
                return node.right, True
            if node.right is None:
                return node.left, True

            if self._higher(node.left, node.right):
                node = self._rotate_right(node)
                node.right, deleted = self._delete(node.right, key)
            else:
                node = self._rotate_left(node)
                node.left, deleted = self._delete(node.left, key)

        return node, deleted

    def inorder(self):
        result = []

        def visit(node):
            if node is None:
                return
            visit(node.left)
            result.extend([node.key] * node.count)
            visit(node.right)

        visit(self.root)
        return result
```

`random.Random(seed)` giúp tái tạo cùng chuỗi priority trong các ví dụ hoặc lần chạy kiểm thử. Priority 64 bit có thể trùng; code dùng `key` làm tiêu chí phụ để thứ tự heap luôn xác định. Phân tích lý thuyết thường giả định priority liên tục và không trùng; với priority 64 bit, va chạm có xác suất rất nhỏ.

## 15. Ví dụ sử dụng treap

```python
tree = Treap(seed=7)

for key in [40, 20, 60, 10, 30, 50, 70, 30]:
    tree.insert(key)

print(tree.inorder())
# [10, 20, 30, 30, 40, 50, 60, 70]

print(tree.contains(50))  # True
print(tree.contains(99))  # False

print(tree.delete(30))    # True: giảm count của 30 từ 2 xuống 1
print(tree.delete(40))    # True: xóa node 40 nếu count bằng 1
print(tree.delete(99))    # False: khóa không tồn tại

print(tree.inorder())
# [10, 20, 30, 50, 60, 70]
```

Kết quả inorder luôn tăng dần dù hình dạng cây thay đổi sau các phép quay. Khi xóa một khóa không tồn tại, cấu trúc không thay đổi và phương thức trả `False`.

## 16. Kiểm tra hai bất biến

Khi debug treap, không nên chỉ nhìn danh sách inorder. Một cây có thể cho inorder đúng nhưng vẫn vi phạm heap order. Có thể kiểm tra đồng thời:

```python
def validate_treap(root):
    def check(node, low, high, parent_rank):
        if node is None:
            return True

        if low is not None and not low < node.key:
            return False
        if high is not None and not node.key < high:
            return False

        rank = (node.priority, node.key)
        if parent_rank is not None and parent_rank < rank:
            return False

        return (
            check(node.left, low, node.key, rank)
            and check(node.right, node.key, high, rank)
        )

    return check(root, None, None, None)
```

Hàm kiểm tra dùng giới hạn khóa để xác minh BST và so sánh rank của cha với con để xác minh max-heap. Hàm này tốn `O(n)` và chỉ nên dùng trong debug/test, không gọi sau mỗi thao tác ở hệ thống hiệu năng cao.

## 17. Vì sao treap có chiều cao kỳ vọng O(log n)?

Xét `n` khóa phân biệt và gán cho chúng các priority ngẫu nhiên độc lập, liên tục. Priority lớn nhất có xác suất như nhau để thuộc về bất kỳ khóa nào.

Trong treap max-heap, node có priority lớn nhất trở thành root. Các khóa nhỏ hơn nó tạo thành cây con trái; các khóa lớn hơn nó tạo thành cây con phải. Trong mỗi cây con, root lại là khóa có priority lớn nhất trong phần đó.

Đây chính là cách một random BST được tạo ra nếu thứ tự chèn khóa là một hoán vị ngẫu nhiên. Vì vậy:

- Chiều cao kỳ vọng là `O(log n)`.
- Độ sâu kỳ vọng của một khóa là `O(log n)`.
- Tìm kiếm, chèn và xóa có thời gian kỳ vọng `O(log n)`.

Đây là **kỳ vọng theo phép ngẫu nhiên**, không phải bảo đảm worst-case cho mọi lần chạy.

## 18. Trường hợp xấu nhất vẫn là O(n)

Nếu priority tình cờ tăng hoặc giảm theo thứ tự khóa, treap có thể trở thành một đường dài:

```text
10 (10)
  \
  20 (20)
    \
    30 (30)
      \
      40 (40)
        \
        50 (50)
```

Khi đó:

- Height là `O(n)`.
- Search có thể tốn `O(n)`.
- Insert và delete cũng có thể tốn `O(n)` do phải đi theo đường cao.

Randomization làm trường hợp này rất khó xảy ra khi priority được sinh độc lập, nhưng không loại bỏ nó khỏi worst-case. Nếu ứng dụng cần bảo đảm worst-case `O(log n)`, AVL tree hoặc Red-Black tree phù hợp hơn.

## 19. Số phép quay và chi phí mỗi thao tác

Mỗi rotation chỉ thay đổi một số liên kết nên tốn `O(1)`. Tổng thời gian thao tác còn phụ thuộc số mức phải đi qua và số lần quay.

| Thao tác | Chi phí kỳ vọng | Trường hợp xấu |
|---|---:|---:|
| Search | `O(log n)` | `O(n)` |
| Insert | `O(log n)` | `O(n)` |
| Delete | `O(log n)` | `O(n)` |
| Một rotation | `O(1)` | `O(1)` |
| Inorder traversal | `O(n)` | `O(n)` |
| Bộ nhớ | `O(n)` | `O(n)` |

Đối với insert bằng cách quay node mới lên, đường tìm vị trí BST và các phép quay đều nằm trên đường từ lá mới tới root. Với delete, node mục tiêu được đưa xuống qua các mức của cây. Vì chiều cao kỳ vọng là `O(log n)`, thời gian kỳ vọng của cả hai thao tác cũng là `O(log n)`.

## 20. Randomization phải độc lập với key

Phân tích kỳ vọng dựa trên giả định priority được gán ngẫu nhiên, độc lập với giá trị khóa và thứ tự chèn. Nếu priority được suy ra trực tiếp từ key, một bộ dữ liệu có thể tạo hình dạng xấu có chủ đích.

Một số lưu ý triển khai:

- Sinh priority đúng một lần khi tạo node mới.
- Không đổi priority mỗi lần search hoặc update count.
- Khi chèn khóa trùng, tăng `count`; không sinh node/priority mới.
- Nếu cần chạy lại một lỗi, dùng seed cố định để tái tạo cấu trúc.
- Nếu đối thủ có thể quan sát priority và chủ động chọn đầu vào thích nghi, giả định phân tích ngẫu nhiên độc lập có thể không còn phù hợp.

Treap dùng `random` cho cấu trúc dữ liệu, không phải để bảo vệ bí mật hay làm chức năng bảo mật. Không dùng priority này như một cơ chế mật mã.

## 21. Treap so với các cây cân bằng khác

| Cấu trúc | Cơ chế cân bằng | Search/insert/delete | Bảo đảm |
|---|---|---:|---|
| BST thường | Không có | `O(h)` | Worst-case `O(n)` |
| Treap | Priority ngẫu nhiên + rotation | `O(log n)` kỳ vọng | Worst-case `O(n)` |
| AVL tree | Cân bằng chiều cao nghiêm ngặt | `O(log n)` | Worst-case `O(log n)` |
| Red-Black tree | Quy tắc màu và black-height | `O(log n)` | Worst-case `O(log n)` |
| Skip list | Nhiều tầng liên kết ngẫu nhiên | `O(log n)` kỳ vọng | Worst-case `O(n)` |

Treap thường có logic dễ giải thích: một bất biến BST, một bất biến heap, và hai phép quay. AVL/Red-Black phức tạp hơn nhưng có bảo đảm worst-case. Skip list đạt mục tiêu tương tự bằng cấu trúc nhiều tầng thay vì cây nhị phân.

## 22. Khi nào nên dùng treap?

Cân nhắc treap khi:

- Cần một cây tìm kiếm có thao tác trung bình nhanh.
- Muốn triển khai insert/delete với quy tắc quay tương đối gọn.
- Có thể chấp nhận worst-case tuyến tính rất hiếm theo mô hình ngẫu nhiên.
- Cần mở rộng bằng split/merge, order statistics hoặc các metadata trên subtree.
- Muốn cấu trúc cân bằng mà không phải duy trì các quy tắc màu/chiều cao như AVL hoặc Red-Black.

Ưu tiên cây cân bằng xác định khi:

- Hợp đồng yêu cầu worst-case `O(log n)`.
- Dữ liệu hoặc priority có thể bị đối thủ điều khiển.
- Không chấp nhận biến động hiệu năng do ngẫu nhiên.
- Đã có thư viện AVL/Red-Black được kiểm thử và phù hợp.

Không nên chỉ nhìn vào độ phức tạp kỳ vọng. Hãy xét yêu cầu worst-case, cách sinh priority, khả năng tái tạo lỗi và chi phí bộ nhớ của node.

## 23. Các mở rộng: split, merge và order statistics

Treap có thể hỗ trợ thêm thao tác nhờ cùng hai bất biến:

**Split:** chia treap thành hai treap:

- `L` chứa các khóa `< key`.
- `R` chứa các khóa `≥ key` (hoặc dùng quy ước khác đã nêu rõ).

**Merge:** ghép hai treap khi mọi khóa của cây trái nhỏ hơn mọi khóa của cây phải. Chọn root có priority cao hơn, rồi đệ quy ghép vào một nhánh tương ứng.

**Order statistics:** nếu mỗi node lưu thêm `subtree_size`, có thể tìm phần tử nhỏ thứ `k`, rank của một khóa hoặc đếm số khóa trong một khoảng. Sau insert/delete/rotation, cần cập nhật `subtree_size` ở các node bị ảnh hưởng.

Các mở rộng này vẫn dựa trên nguyên tắc: thay đổi liên kết phải giữ thứ tự BST và heap; metadata phụ phải được tính lại sau khi cấu trúc subtree thay đổi.

## 24. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Chỉ giữ BST order, quên heap order | Cây không còn là treap theo priority đã gán | Kiểm tra cả hai bất biến |
| Chỉ giữ heap order, quên BST order | Search theo key có thể bỏ sót node | Rotation phải giữ inorder |
| Quay sai hướng | Có thể làm sai cấu trúc hoặc không sửa vi phạm | Con trái cao priority thì quay phải; con phải cao hơn thì quay trái |
| Không cập nhật root sau rotation | Mất một phần cây hoặc giữ root cũ | Gán kết quả rotation về node/subtree root |
| Sinh priority lại khi chèn trùng | Làm thay đổi hình dạng không cần thiết | Dùng count cho multiplicity |
| Xóa node hai con bằng cách nối tùy ý | Có thể vi phạm BST hoặc heap | Quay node xuống hoặc merge hai subtree |
| Dùng priority phụ thuộc key | Có thể tạo cây lệch có chủ đích | Sinh priority ngẫu nhiên độc lập |
| Nhầm kỳ vọng với worst-case | Đưa ra cam kết hiệu năng quá mạnh | Ghi rõ expected `O(log n)`, worst-case `O(n)` |
| Không xử lý priority trùng | Heap order không có quy tắc tie rõ ràng | Dùng priority duy nhất hoặc tiêu chí phụ xác định |
| Cập nhật count sai | Xóa nhầm khóa còn bản sao | Chỉ tháo node khi count về 0 |
| Quên trả về node mới sau quay | Parent vẫn trỏ tới root subtree cũ | Rotation phải trả root subtree mới |
| Đánh giá chỉ qua inorder | Không phát hiện vi phạm heap | Kiểm tra BST và heap riêng biệt |

## 25. Bài tập vận dụng

**Bài 1 — Bất biến.** Treap cần duy trì hai thứ tự nào?

**Gợi ý:** BST theo key và max-heap theo priority.

**Bài 2 — Rotation.** Khi con trái có priority cao hơn cha trong thao tác insert, nên dùng phép quay nào?

**Gợi ý:** Quay phải quanh cha.

**Bài 3 — BST.** Vì sao quay phải không làm thay đổi thứ tự inorder?

**Gợi ý:** Các nhóm khóa vẫn theo thứ tự `A < y < B < x < D`; chỉ vị trí cha-con thay đổi.

**Bài 4 — Insert.** Chèn `40(p=50)`, `20(p=80)`, `30(p=55)` theo thứ tự. Treap cuối cùng có root nào?

**Gợi ý:** Root `20(p=80)`, nhánh phải là `30(p=55)`, rồi `40(p=50)`.

**Bài 5 — Delete.** Khi node có hai con, tại sao phải chọn con có priority cao hơn để đưa lên?

**Gợi ý:** Sau khi node mục tiêu bị loại bỏ, root được chọn phải có priority đủ cao để đứng trên phần còn lại của hai subtree.

**Bài 6 — Duplicate.** Nếu khóa `12` được insert ba lần, treap có bao nhiêu node đại diện cho key `12` trong cách cài đặt của bài?

**Gợi ý:** Một node với `count=3`.

**Bài 7 — Priority.** Vì sao không nên đặt `priority = key`?

**Gợi ý:** Priority khi đó phụ thuộc hoàn toàn vào key; dữ liệu tăng dần có thể tạo cây lệch.

**Bài 8 — Complexity.** Search trong treap có expected và worst-case như thế nào?

**Gợi ý:** Expected `O(log n)`, worst-case `O(n)`.

**Bài 9 — Xóa bằng merge.** Điều kiện khóa nào cần đúng trước khi ghép `L` và `R`?

**Gợi ý:** Mọi khóa của `L` phải nhỏ hơn mọi khóa của `R`.

**Bài 10 — Kiểm thử.** Vì sao kiểm tra inorder tăng dần chưa đủ để xác nhận treap hợp lệ?

**Gợi ý:** Cây vẫn có thể đúng BST nhưng vi phạm max-heap theo priority.

**Bài 11 — Randomness.** Vì sao cần priority độc lập với thứ tự chèn?

**Gợi ý:** Để hình dạng kỳ vọng không bị đầu vào có thứ tự cố định chi phối.

**Bài 12 — Chọn cấu trúc.** Hệ thống cần bảo đảm worst-case `O(log n)`. Treap có đủ hợp đồng không?

**Gợi ý:** Không; cân nhắc AVL hoặc Red-Black tree.

## 26. Checklist khi triển khai treap

Trước khi đưa treap vào sử dụng, hãy kiểm tra:

1. **Key order:** cây con trái nhỏ hơn và cây con phải lớn hơn node?
2. **Priority order:** cha có priority/rank không thấp hơn con?
3. **Randomness:** priority được sinh độc lập với key và thứ tự insert?
4. **Tie-breaking:** priority trùng được xử lý bằng quy tắc toàn phần?
5. **Insert:** chèn BST trước, rồi quay node lên khi cần?
6. **Rotate right:** con giữa có được chuyển sang đúng nhánh?
7. **Rotate left:** con giữa có được chuyển sang đúng nhánh?
8. **Root update:** caller có nhận root mới sau rotation?
9. **Delete:** node hai con được quay xuống hoặc merge đúng?
10. **Duplicates:** multiplicity được tăng/giảm và node chỉ bị xóa khi count về 0?
11. **Search:** so sánh key theo đúng thứ tự toàn phần?
12. **Complexity:** phân biệt expected `O(log n)` và worst-case `O(n)`?
13. **Testing:** có kiểm tra cả BST order, heap order và inorder?
14. **Reproducibility:** có seed để tái tạo lỗi khi debug?
15. **Requirements:** có cần worst-case guarantee để chọn AVL/Red-Black thay treap?

## 27. Tổng kết

**Treap kết hợp BST order theo khóa với max-heap order theo priority ngẫu nhiên.** Chèn một khóa bằng cách đưa node vào đúng vị trí BST, sau đó quay node lên nếu priority của nó cao hơn cha. Phép quay phải và quay trái thay đổi liên kết cục bộ nhưng giữ nguyên thứ tự inorder, nên bất biến BST được bảo toàn.

Khi xóa, nếu khóa có nhiều bản sao thì giảm `count`. Nếu node chỉ có tối đa một con, thay nó bằng con còn lại. Nếu node có hai con, có thể quay node mục tiêu xuống bằng cách nâng con có priority cao hơn, hoặc ghép hai subtree bằng `merge`. Trong cách quay xuống, heap order trên cạnh tới node đang bị xóa có thể tạm thời bị phá; node đó được loại bỏ trước khi trả cây.

Với priority ngẫu nhiên độc lập, treap có chiều cao và thời gian search/insert/delete **kỳ vọng `O(log n)`**, nhưng worst-case vẫn là `O(n)`. Rotation tốn `O(1)` mỗi lần; toàn bộ thao tác còn phụ thuộc chiều cao và số mức phải đi qua. Hãy dùng treap khi cận kỳ vọng phù hợp với yêu cầu, và chọn AVL hoặc Red-Black tree khi cần bảo đảm worst-case.
