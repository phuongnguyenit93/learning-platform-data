# Treap kết hợp thứ tự khóa của BST với thứ tự ưu tiên của heap

**Treap** là cấu trúc dữ liệu kết hợp hai quy tắc trong cùng một cây nhị phân tìm kiếm:

- Theo **khóa** (*key*), mỗi nút tuân theo bất biến Binary Search Tree (BST): khóa ở cây con trái nhỏ hơn khóa nút, khóa ở cây con phải lớn hơn khóa nút.
- Theo **độ ưu tiên** (*priority*), mỗi nút tuân theo bất biến heap: với max-heap, priority của cha không nhỏ hơn priority của các con.

Mỗi nút vì thế có ít nhất hai trường quan trọng: key để tìm kiếm theo thứ tự và priority để quyết định hình dạng cây. Priority thường được sinh ngẫu nhiên độc lập với key. Nhờ đó, khi các priority phân bố ngẫu nhiên, treap có chiều cao kỳ vọng O(log n), nên tìm kiếm, chèn và xóa có thời gian kỳ vọng O(log n).

Treap vẫn có trường hợp xấu O(n): nếu các priority tình cờ tăng hoặc giảm theo thứ tự khóa, cây có thể thành một chuỗi. Đây là bảo đảm **kỳ vọng** dựa trên giả định ngẫu nhiên, không phải cận worst-case logarithmic như AVL hoặc Red-Black Tree.

Bài thuộc chương **Cấu trúc ngẫu nhiên** của học phần cấu trúc dữ liệu. Ta sẽ phát biểu hai bất biến, hiểu vai trò của priority ngẫu nhiên, xây dựng thao tác split/merge, cài đặt tìm kiếm/chèn/xóa và so sánh treap với BST thường cùng heap.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phát biểu bất biến BST theo key và bất biến heap theo priority.
- Giải thích vì sao một nút cần cả key lẫn priority.
- Mô tả cách priority ngẫu nhiên giúp treap có chiều cao kỳ vọng O(log n).
- Phân biệt độ phức tạp kỳ vọng với worst-case O(n).
- Thực hiện search, insert và delete trên treap.
- Giải thích split và merge, gồm điều kiện đầu vào của merge.
- Nhận biết cách xử lý khóa trùng và priority trùng.
- Cài đặt treap dạng map bằng Python.
- Hiểu tác động của seed, nguồn ngẫu nhiên và khả năng dự đoán priority.
- So sánh treap với BST thường, AVL/Red-Black Tree và binary heap.

## 1. Vì sao cần kết hợp BST với heap?

BST hỗ trợ tìm kiếm theo khóa. Nếu cây cân bằng, tìm kiếm có thể O(log n), nhưng BST thông thường không tự bảo đảm cân bằng. Chèn khóa đã được sắp xếp có thể tạo cây nghiêng:

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        5
~~~

Khi đó chiều cao là O(n), và search/insert/delete có thể O(n).

Heap duy trì phần tử ưu tiên cao ở gốc, nhưng heap thông thường không giữ thứ tự toàn phần theo key. Ta có thể đọc min/max nhanh, song tìm một khóa bất kỳ thường cần O(n).

Treap ghép hai quy tắc:

- BST dùng key để xác định vị trí tìm kiếm.
- Heap dùng priority để quyết định nút nào được đặt cao hơn.

Nếu priority được sinh ngẫu nhiên độc lập với key, cây có xu hướng không bị nghiêng theo thứ tự khóa. Ta nhận được cấu trúc tìm kiếm có hiệu năng kỳ vọng logarithmic mà không cần duy trì các trường chiều cao/balance factor như AVL.

## 2. Hai bất biến của treap

Mỗi nút lưu key, priority, left và right. Ta dùng quy ước **max-heap**: priority của cha lớn hơn hoặc bằng priority của con.

### Bất biến BST theo key

Với mọi nút x:

- Mọi key trong cây con trái của x nhỏ hơn key[x].
- Mọi key trong cây con phải của x lớn hơn key[x].

Trong bài này, ta giả định các key là duy nhất. Vì vậy, phép so sánh dùng nhỏ hơn và lớn hơn; trường hợp key bằng nhau được xử lý riêng.

### Bất biến max-heap theo priority

Với mọi cạnh cha-con:

\[
priority[parent]\ge priority[child].
\]

Nút có priority lớn nhất trong toàn cây nằm ở gốc. Khi priority duy nhất, cấu trúc treap được xác định bởi tập cặp (key, priority): BST cố định thứ tự khóa, heap cố định thứ tự ưu tiên.

### Hình dung hai bất biến cùng lúc

~~~text
                (key=40, priority=95)
                  /              \
      (key=20, priority=70)   (key=60, priority=80)
          /         \                  \
 (10, 30)         (30, 50)            (70, 15)
~~~

Theo key, các nút trái nhỏ hơn và các nút phải lớn hơn cha. Theo priority, 95 lớn hơn 70 và 80; mỗi nút cha cũng có priority không nhỏ hơn các con của nó.

Một cây có thể thỏa BST nhưng vi phạm heap, hoặc thỏa heap nhưng vi phạm BST. Treap hợp lệ phải thỏa **cả hai**.

## 3. Priority ngẫu nhiên có vai trò gì?

Khi chèn một key mới, ta sinh priority ngẫu nhiên độc lập với key và các priority đã có. Priority không mang ý nghĩa nghiệp vụ; nó là cơ chế quyết định hình dạng cây.

Ví dụ các key theo thứ tự tăng:

~~~text
key:       10   20   30   40   50
priority:  32   91   54   77   18
~~~

Với max-heap, key 20 có priority 91 nên trở thành gốc. Các key còn lại được sắp vào hai phía theo BST, đồng thời phải giữ thứ tự heap.

Nếu các priority được lấy độc lập, cùng một phân bố liên tục (i.i.d.), thứ tự priority tương đương một hoán vị ngẫu nhiên và không có hòa. Với tập key cố định, hình dạng treap có cùng phân bố với BST được tạo bằng thứ tự chèn ngẫu nhiên. Chiều cao kỳ vọng là O(log n), và độ dài đường tìm kiếm kỳ vọng cũng O(log n).

### Kỳ vọng không phải bảo đảm worst-case

Một dãy priority bất lợi có thể tạo cây nghiêng:

~~~text
key tăng dần, priority cũng tăng dần:

10(p=10)
        \
        20(p=20)
                \
                30(p=30)
                        \
                        40(p=40)
~~~

Cây có chiều cao O(n). Vì vậy:

- Search/insert/delete: O(log n) kỳ vọng.
- Search/insert/delete: O(n) worst-case.
- Bộ nhớ lưu n nút: O(n).
- Đệ quy split/merge có thể sâu O(n) trong trường hợp xấu.

Đây là khác biệt quan trọng với AVL/Red-Black Tree, vốn duy trì cận chiều cao logarithmic trong mọi trường hợp hợp lệ.

## 4. Quy tắc xoay để giữ hai bất biến

Có thể cài đặt treap bằng **rotation** giống BST tự cân bằng.

Với max-heap:

- Nếu một nút con có priority lớn hơn cha, xoay để nút con đi lên.
- Sau xoay, thứ tự BST vẫn được bảo toàn vì rotation không đảo thứ tự inorder.
- Thứ tự heap được khôi phục vì nút priority lớn hơn đứng trên.

### Xoay phải

Nếu nút trái có priority cao hơn nút hiện tại, xoay phải:

~~~text
Trước:                 Sau:

       x                    y
      / \                  / \
     y   C                A   x
    / \                      / \
   A   B                    B   C
~~~

Cây con B chuyển thành cây con trái của x. Thứ tự inorder vẫn là A, y, B, x, C.

### Xoay trái

Nếu nút phải có priority cao hơn cha, xoay trái:

~~~text
Trước:                 Sau:

   x                        y
  / \                      / \
 A   y                    x   C
    / \                  / \
   B   C                A   B
~~~

Cây con B chuyển thành cây con phải của x. Thứ tự inorder vẫn là A, x, B, y, C.

### Cách khác: split và merge

Treap cũng thường được cài đặt bằng hai phép:

- `split(root, key)` chia một cây thành hai cây theo ranh giới key.
- `merge(left, right)` ghép hai cây đã có thứ tự key phù hợp.

Cách này làm cho insert và delete ngắn gọn, đồng thời hữu ích cho các thao tác trên đoạn khóa.

## 5. Search: tìm theo quy tắc BST

Search không cần dùng priority. Ta so sánh key cần tìm với key tại nút:

- Bằng nhau: tìm thấy.
- Nhỏ hơn: đi sang trái.
- Lớn hơn: đi sang phải.

~~~python
def find_node(root, key):
    current = root

    while current is not None:
        if key == current.key:
            return current
        if key < current.key:
            current = current.left
        else:
            current = current.right

    return None
~~~

Priority chỉ ảnh hưởng hình dạng cây, không thay đổi quy tắc tìm kiếm theo key.

Chi phí là O(h), trong đó h là chiều cao treap: O(log n) kỳ vọng và O(n) worst-case.

## 6. Split: chia cây theo một khóa

Với quy ước của bài, `split(root, key)` trả về hai cây:

- Cây trái chứa mọi key **nhỏ hơn** key.
- Cây phải chứa mọi key **lớn hơn hoặc bằng** key.

Cả hai cây kết quả phải tiếp tục thỏa BST và max-heap.

### Ý tưởng đệ quy

Nếu root rỗng, trả về hai cây rỗng.

Nếu `root.key < key`, root chắc chắn thuộc cây trái. Ta split cây con phải của root; kết quả bên trái của lần split con được gắn lại làm cây con phải mới của root.

Nếu `root.key >= key`, root thuộc cây phải. Ta split cây con trái; kết quả bên phải của lần split con được gắn lại làm cây con trái mới của root.

~~~python
def split(root, key):
    if root is None:
        return None, None

    if root.key < key:
        middle, right = split(root.right, key)
        root.right = middle
        return root, right

    left, middle = split(root.left, key)
    root.left = middle
    return left, root
~~~

### Ví dụ

Giả sử cây chứa các key 10, 20, 30, 40, 50. Gọi `split(root, 30)`:

~~~text
Cây trái: key < 30       Cây phải: key >= 30

       20                      40
      /                       /  \
     10                      30   50
~~~

Hình chỉ minh họa các tập key; hình dạng chính xác còn phụ thuộc priority. Không được giả định root của hai cây kết quả luôn là 20 và 40.

### Điều kiện sau split

- Mọi key ở cây trái nhỏ hơn mọi key ở cây phải.
- Cả hai cây đều giữ bất biến BST.
- Cả hai cây đều giữ bất biến max-heap.
- Các nút ban đầu được phân chia, không bị mất hoặc nhân đôi.

Chi phí split là O(h): O(log n) kỳ vọng, O(n) worst-case.

## 7. Merge: ghép hai cây có thứ tự

`merge(left, right)` ghép hai treap khi thỏa điều kiện:

\[
\forall x\in left,\ \forall y\in right:\quad key(x)<key(y).
\]

Nói cách khác, **mọi key ở cây trái phải nhỏ hơn mọi key ở cây phải**. Không thể gọi merge tùy ý cho hai treap có miền key chồng lấn.

Để giữ max-heap:

- Nếu priority của root trái lớn hơn root phải, root trái là gốc mới; ghép đệ quy cây con phải của nó với cây phải.
- Nếu priority của root phải lớn hơn hoặc bằng, root phải là gốc mới; ghép đệ quy cây trái của nó với cây trái.

~~~python
def merge(left, right):
    if left is None:
        return right
    if right is None:
        return left

    if left.priority > right.priority:
        left.right = merge(left.right, right)
        return left

    right.left = merge(left, right.left)
    return right
~~~

### Vì sao merge giữ BST?

Do mọi key ở left nhỏ hơn mọi key ở right:

- Nếu root trái được chọn, mọi key trong cây trái của root vẫn nhỏ hơn nó; phần right được ghép vào cây con phải.
- Nếu root phải được chọn, mọi key trong left nhỏ hơn root phải; phần left được ghép vào cây con trái.

### Vì sao merge giữ heap?

Root có priority lớn hơn được đặt làm cha. Lời gọi đệ quy chỉ ghép các cây con còn lại; mỗi lần chọn root đều đặt priority lớn hơn ở trên. Vì vậy bất biến max-heap được duy trì.

Chi phí merge tỉ lệ với các đường đi qua hai cây: O(h_left + h_right) là cận đơn giản; với treap ngẫu nhiên, chi phí kỳ vọng O(log n) theo kích thước tổng. Worst-case có thể O(n).

## 8. Insert: chèn một khóa mới

Có hai cách phổ biến:

1. Tìm vị trí BST rồi xoay nút mới lên khi priority của nó lớn hơn cha.
2. Sinh node mới, split cây hiện tại theo key rồi merge hai phía với node mới.

Bài này dùng cách split/merge. Giả định key duy nhất:

1. Kiểm tra key đã tồn tại chưa; nếu có, báo lỗi hoặc cập nhật value theo chính sách.
2. Sinh priority ngẫu nhiên.
3. Tạo nút mới.
4. `split(root, key)` thành left và right.
5. Ghép `merge(merge(left, node), right)`.

Vì key mới nằm giữa hai miền, điều kiện merge được thỏa.

~~~python
def insert(root, node):
    if find_node(root, node.key) is not None:
        raise KeyError("duplicate key")

    left, right = split(root, node.key)
    return merge(merge(left, node), right)
~~~

Priority của node mới có thể lớn hơn root cũ. Khi merge, nó sẽ đi lên đúng vị trí cần thiết mà vẫn giữ cả hai bất biến.

Chi phí kỳ vọng O(log n), worst-case O(n). Trong cài đặt trên, tìm trùng, split và merge đều thực hiện theo đường đi có chiều cao kỳ vọng logarithmic.

## 9. Delete: xóa một khóa

Khi xóa nút có key cần tìm:

- Nếu không tìm thấy, cây không thay đổi.
- Nếu tìm thấy nút x, ghép hai cây con trái và phải bằng `merge(x.left, x.right)`.
- Nếu chưa tới nút x, tiếp tục tìm theo quy tắc BST và gắn lại cây con sau khi đệ quy.

~~~python
def erase(root, key):
    if root is None:
        return None

    if key < root.key:
        root.left = erase(root.left, key)
        return root

    if key > root.key:
        root.right = erase(root.right, key)
        return root

    return merge(root.left, root.right)
~~~

Hai cây con của một nút BST luôn thỏa mọi key bên trái nhỏ hơn mọi key bên phải, nên merge hợp lệ. Merge chọn root mới theo priority và duy trì heap order.

Chi phí delete là O(log n) kỳ vọng, O(n) worst-case.

## 10. Cài đặt TreapMap hoàn chỉnh bằng Python

Đoạn mã sau lưu cặp key-value với key duy nhất và thứ tự key tự nhiên. Treap dùng max-heap. Priority là một cặp gồm số ngẫu nhiên 64-bit và bộ đếm tăng dần; thành phần thứ hai phá hòa nếu hai số ngẫu nhiên trùng nhau.

~~~python
import random
from itertools import count


class TreapNode:
    def __init__(self, key, value, priority):
        self.key = key
        self.value = value
        self.priority = priority
        self.left = None
        self.right = None


def split(root, key):
    if root is None:
        return None, None

    if root.key < key:
        middle, right = split(root.right, key)
        root.right = middle
        return root, right

    left, middle = split(root.left, key)
    root.left = middle
    return left, root


def merge(left, right):
    if left is None:
        return right
    if right is None:
        return left

    if left.priority > right.priority:
        left.right = merge(left.right, right)
        return left

    right.left = merge(left, right.left)
    return right


def erase(root, key):
    if root is None:
        return None

    if key < root.key:
        root.left = erase(root.left, key)
        return root

    if key > root.key:
        root.right = erase(root.right, key)
        return root

    return merge(root.left, root.right)


class TreapMap:
    def __init__(self, seed=None):
        self.root = None
        self._rng = random.Random(seed)
        self._serial = count()

    def _new_priority(self):
        return (self._rng.getrandbits(64), next(self._serial))

    def get(self, key, default=None):
        node = self.root

        while node is not None:
            if key == node.key:
                return node.value
            if key < node.key:
                node = node.left
            else:
                node = node.right

        return default

    def __contains__(self, key):
        node = self.root

        while node is not None:
            if key == node.key:
                return True
            if key < node.key:
                node = node.left
            else:
                node = node.right

        return False

    def insert(self, key, value):
        if key in self:
            raise KeyError(f"duplicate key: {key!r}")

        node = TreapNode(key, value, self._new_priority())
        left, right = split(self.root, key)
        self.root = merge(merge(left, node), right)

    def delete(self, key):
        if key not in self:
            return False

        self.root = erase(self.root, key)
        return True

    def items(self):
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


treap = TreapMap(seed=42)
treap.insert(30, "thirty")
treap.insert(10, "ten")
treap.insert(20, "twenty")
treap.insert(40, "forty")
treap.insert(50, "fifty")

assert treap.get(20) == "twenty"
assert treap.get(99) is None
assert 30 in treap
assert 99 not in treap
assert [key for key, _ in treap.items()] == [10, 20, 30, 40, 50]

assert treap.delete(30) is True
assert treap.delete(30) is False
assert [key for key, _ in treap.items()] == [10, 20, 40, 50]
~~~

### Vì sao có seed?

`random.Random(seed)` giúp cùng một seed tạo cùng chuỗi priority trong cùng môi trường Python, thuận tiện cho debug và tái lập ví dụ. Khi dùng seed cố định, cấu trúc vẫn được tạo từ priority giả ngẫu nhiên, nhưng không nên xem seed cố định là nguồn ngẫu nhiên khó đoán trong ứng dụng cần chống tấn công.

### Giới hạn của ví dụ

- Key phải hỗ trợ so sánh thứ tự nhất quán.
- Mỗi key chỉ xuất hiện một lần; insert key trùng sẽ ném `KeyError`.
- Giá trị value có thể là bất kỳ object Python nào.
- `items()` trả cặp theo thứ tự key tăng dần.
- Các hàm split/merge thay đổi liên kết node tại chỗ; không dùng chung một node trong nhiều cây độc lập.
- Đệ quy có thể sâu O(n) trong trường hợp xấu.

## 11. Split/merge và các thao tác trên đoạn khóa

Một ưu điểm của treap là split và merge có thể ghép thành các thao tác phức tạp hơn.

Ví dụ muốn tách các khóa thành ba miền:

- key < L
- L ≤ key < R
- key ≥ R

Ta có thể:

~~~python
left, rest = split(root, L)
middle, right = split(rest, R)
~~~

Sau đó xử lý riêng `middle`, rồi ghép lại theo đúng thứ tự:

~~~python
root = merge(left, merge(middle, right))
~~~

Điều kiện là mọi key của left nhỏ hơn middle, và mọi key của middle nhỏ hơn right. Nếu sửa nội dung middle làm thay đổi key, phải bảo đảm thứ tự miền trước khi merge.

Split/merge hữu ích cho ordered set/map, cắt đoạn theo khóa, ghép các tập khóa rời nhau và một số bài toán sequence treap. Với implicit treap, thứ tự dựa trên vị trí phần tử thay vì key tường minh; đó là biến thể khác, không phải lớp TreapMap ở phần trước.

## 12. Duyệt inorder và truy vấn theo thứ tự

Vì treap giữ bất biến BST, duyệt inorder luôn trả key tăng dần:

1. Duyệt cây con trái.
2. Thăm nút hiện tại.
3. Duyệt cây con phải.

Priority không ảnh hưởng thứ tự inorder. Nó chỉ quyết định hình dạng cây.

Từ đây có thể mở rộng treap để hỗ trợ:

- Tìm phần tử nhỏ nhất/lớn nhất: đi hết trái/phải, O(h).
- Tìm predecessor/successor: O(h).
- Tìm rank hoặc phần tử thứ k: lưu thêm kích thước cây con ở mỗi nút.
- Truy vấn tổng/min trên một miền key: lưu aggregate cây con và kết hợp với split/merge hoặc truy vấn theo khoảng.

Khi bổ sung metadata như `size`, mỗi lần thay đổi con trỏ phải cập nhật lại metadata ở nút bị ảnh hưởng. Với split/merge, cần cập nhật sau khi gắn lại con. Nếu quên, các truy vấn rank/select sẽ sai dù BST và heap vẫn đúng.

## 13. Phân tích độ phức tạp

Gọi n là số nút và h là chiều cao treap.

| Thao tác | Chi phí theo chiều cao | Kỳ vọng với priority ngẫu nhiên | Worst-case |
|---|---:|---:|---:|
| Search | O(h) | O(log n) | O(n) |
| Insert | O(h) | O(log n) | O(n) |
| Delete | O(h) | O(log n) | O(n) |
| Split | O(h) | O(log n) | O(n) |
| Merge | O(h_left + h_right) | O(log n) | O(n) |
| Inorder traversal | O(n) | O(n) | O(n) |
| Bộ nhớ lưu n nút | O(n) | O(n) | O(n) |

Kỳ vọng logarithmic dựa trên priority độc lập, ngẫu nhiên và không bị đối thủ điều khiển. Nếu priority bị chọn theo key hoặc theo thứ tự chèn, phân bố hình dạng có thể mất tính ngẫu nhiên.

### So sánh số lần tìm kiếm

Search chỉ đi qua một đường từ root tới nút cần tìm hoặc vị trí rỗng, nên chi phí O(h). Insert bằng split/merge đi qua một số đường có chiều cao O(h); delete tìm nút rồi merge hai cây con. Khi h kỳ vọng O(log n), các thao tác này cũng có kỳ vọng logarithmic.

### Worst-case vẫn có thể tuyến tính

Treap không phải cấu trúc cân bằng xác định. Nếu các priority tạo thứ tự đơn điệu theo key, mỗi nút có thể chỉ có một con. Khi đó một thao tác cần đi qua O(n) nút, và đệ quy sâu O(n).

## 14. Treap so với BST, AVL, Red-Black Tree và heap

| Cấu trúc | Quy tắc chính | Search key | Insert/Delete | Bảo đảm chiều cao |
|---|---|---:|---:|---|
| BST thường | Thứ tự key | O(h) | O(h) | Không; worst-case O(n) |
| Treap | BST key + heap priority ngẫu nhiên | O(log n) kỳ vọng | O(log n) kỳ vọng | Kỳ vọng logarithmic |
| AVL | BST + cân bằng chiều cao nghiêm ngặt | O(log n) worst-case | O(log n) worst-case | O(log n) |
| Red-Black Tree | BST + quy tắc màu | O(log n) worst-case | O(log n) worst-case | O(log n) |
| Binary heap | Heap order | O(n) cho key bất kỳ; min/max ở gốc O(1) | Insert/extract O(log n) | O(log n), nhưng không hỗ trợ search key hiệu quả |

Treap dễ triển khai nhờ split/merge và thường có code ngắn. AVL/Red-Black Tree phù hợp khi cần cận worst-case ổn định. Binary heap phù hợp khi chỉ cần lấy phần tử ưu tiên cao nhất, không phải tìm kiếm khóa tùy ý.

## 15. Randomness, tính tái lập và an toàn

Hiệu năng kỳ vọng của treap dựa trên cách sinh priority:

- Priority nên độc lập với key.
- Không nên gán priority theo thứ tự khóa hoặc theo dữ liệu đầu vào.
- Nếu đối thủ biết seed và có thể lựa chọn key/adversarial input dựa trên priority, giả định ngẫu nhiên có thể bị phá.
- Seed cố định hữu ích cho test/debug nhưng làm kết quả lặp lại được; không dùng nó như cơ chế bảo mật.
- Nếu cần chống đầu vào đối kháng, cân nhắc nguồn priority khó dự đoán hoặc cấu trúc cân bằng worst-case như AVL/Red-Black Tree.

Với priority hữu hạn như số nguyên 64-bit, có thể xảy ra va chạm. Mã ví dụ thêm serial duy nhất để tạo thứ tự ưu tiên toàn phần. Serial chỉ phá hòa; tính ngẫu nhiên chính vẫn đến từ phần 64-bit.

## 16. Các lỗi thường gặp

1. **Chỉ giữ bất biến BST:** cây có thể đúng thứ tự key nhưng không còn heap order.
2. **Chỉ giữ bất biến heap:** không thể search theo key như BST.
3. **Dùng min-heap trong code max-heap:** điều kiện so sánh bị đảo; phải thống nhất một quy ước.
4. **Sinh priority phụ thuộc key:** có thể tạo hình dạng lệch có hệ thống.
5. **Cho rằng treap luôn O(log n):** chỉ là kỳ vọng; worst-case O(n).
6. **Quên xử lý key trùng:** cần chính sách từ chối, cập nhật value hoặc lưu nhiều giá trị.
7. **Không xác định tie-break khi priority trùng:** heap order có thể mơ hồ; dùng serial hoặc quy tắc nhất quán.
8. **Gọi merge với hai miền key chồng lấn:** phá bất biến BST.
9. **Chia split sai phía:** trong bài này left là key < x, right là key ≥ x; phải giữ đúng quy ước ở mọi nơi.
10. **Ghép merge sai thứ tự:** chỉ ghép khi mọi key ở cây trái nhỏ hơn mọi key ở cây phải.
11. **Quên gắn lại cây con sau split:** có thể làm mất nút.
12. **Không merge hai con khi delete nút:** cần ghép hai cây con để giữ heap order.
13. **Dùng chung node trong hai treap:** split/merge thay đổi con trỏ tại chỗ và có thể làm hỏng cả hai cây.
14. **Cho rằng inorder phụ thuộc priority:** inorder luôn theo key tăng dần.
15. **Quên cập nhật subtree size khi mở rộng:** rank/select sẽ trả kết quả sai.
16. **Xem seed cố định là bảo mật:** seed tái lập kết quả, không bảo đảm chống đoán.
17. **Bỏ qua độ sâu đệ quy worst-case:** cây nghiêng có thể vượt giới hạn recursion.
18. **Dùng treap thay heap khi chỉ cần extract-min:** treap làm được nhiều hơn nhưng có overhead không cần thiết.

## 17. Bài tập tự kiểm tra

**Câu 1.** Hai bất biến nào xác định một treap? Bất biến nào dùng key, bất biến nào dùng priority?

**Câu 2.** Với max-heap treap, nếu priority của nút con lớn hơn cha thì điều gì cần xảy ra?

**Câu 3.** Vì sao priority nên độc lập với key?

**Câu 4.** Treap có bảo đảm search O(log n) worst-case không? Giải thích.

**Câu 5.** `split(root, x)` trong bài trả hai cây chứa những miền key nào?

**Câu 6.** Điều kiện bắt buộc trước khi gọi `merge(left, right)` là gì?

**Câu 7.** Vì sao merge chọn root có priority lớn hơn?

**Câu 8.** Khi insert một key mới bằng split/merge, tại sao node mới có thể được đặt đúng vị trí heap mà không cần tự xoay thủ công?

**Câu 9.** Khi delete nút x, vì sao có thể merge cây con trái và cây con phải của x?

**Câu 10.** Nếu priority trùng nhau, có thể dùng cách nào để xác định thứ tự heap toàn phần?

**Câu 11.** Với priority tăng dần theo key, hình dạng treap có thể ra sao?

**Câu 12.** So sánh treap và Red-Black Tree về cận chiều cao.

**Câu 13.** Duyệt inorder của treap trả key theo thứ tự nào? Priority có thay đổi thứ tự này không?

**Câu 14.** Muốn hỗ trợ tìm phần tử thứ k, mỗi nút cần lưu thêm metadata gì?

### Gợi ý đáp án

1. BST order theo key và heap order theo priority.
2. Xoay hoặc tái cấu trúc để nút priority cao hơn nằm phía trên; với split/merge, chọn root theo priority tự thực hiện điều này.
3. Nếu priority phụ thuộc key, dữ liệu có thể tạo thứ tự priority bất lợi có hệ thống; độc lập giúp hình dạng có phân bố ngẫu nhiên.
4. Không. O(log n) là kỳ vọng dưới giả định priority ngẫu nhiên độc lập; worst-case là O(n).
5. Cây trái chứa key < x; cây phải chứa key ≥ x.
6. Mọi key của left phải nhỏ hơn mọi key của right.
7. Root có priority lớn hơn phải nằm trên để giữ max-heap order.
8. Split tạo hai miền key; merge chọn root theo priority và ghép đệ quy, nên tự duy trì cả BST lẫn heap.
9. Mọi key bên trái nhỏ hơn x và mọi key bên phải lớn hơn x; do đó mọi key trái nhỏ hơn mọi key phải, thỏa điều kiện merge.
10. Thêm serial duy nhất làm tie-break hoặc quy định một cách so sánh priority nhất quán.
11. Có thể thành một chuỗi nghiêng, chiều cao O(n).
12. Treap có chiều cao O(log n) kỳ vọng nhưng O(n) worst-case; Red-Black Tree bảo đảm O(log n) worst-case.
13. Key tăng dần; priority chỉ ảnh hưởng hình dạng, không ảnh hưởng inorder.
14. Lưu subtree_size ở mỗi nút và cập nhật sau insert/delete/split/merge.

## Ghi nhớ

Treap kết hợp **BST theo key** với **max-heap theo priority**. BST order cho phép tìm kiếm theo khóa; heap order quyết định nút nào nằm cao hơn. Priority được sinh ngẫu nhiên độc lập với key giúp treap có chiều cao O(log n) kỳ vọng, nhưng worst-case vẫn O(n).

`split(root, x)` chia cây thành key < x và key ≥ x. `merge(left, right)` chỉ hợp lệ khi mọi key bên trái nhỏ hơn mọi key bên phải; root có priority lớn hơn được chọn làm gốc để giữ heap order. Search đi theo BST; insert có thể split rồi merge; delete ghép hai cây con của nút bị xóa.

Treap phù hợp với ordered set/map cần thao tác kỳ vọng logarithmic và split/merge linh hoạt. Nếu cần cận worst-case chắc chắn, AVL hoặc Red-Black Tree phù hợp hơn; nếu chỉ cần lấy phần tử ưu tiên cao nhất, binary heap thường đơn giản hơn.

