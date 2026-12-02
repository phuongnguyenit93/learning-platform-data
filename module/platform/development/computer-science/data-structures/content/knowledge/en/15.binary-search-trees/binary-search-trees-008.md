# Giữ đúng liên kết cha, gốc và thông tin phụ khi xóa

Xóa một khóa khỏi **cây tìm kiếm nhị phân (Binary Search Tree — BST)** thường được mô tả bằng ba trường hợp: nút lá, nút có một con và nút có hai con. Nhưng nếu mỗi nút còn lưu **con trỏ cha**, cây có **con trỏ gốc**, và mỗi nút duy trì **kích thước cây con, chiều cao hoặc tổng giá trị**, thì xóa không chỉ là bỏ một nút khỏi hình vẽ. Mọi liên kết liên quan và mọi thông tin phụ bị ảnh hưởng đều phải được cập nhật nhất quán.

Ví dụ, khi xóa nút có hai con, ta thường thay nó bằng **nút kế nhiệm inorder** (nút nhỏ nhất trong cây con phải). Nếu nút kế nhiệm nằm sâu bên dưới, nó phải được tách khỏi cha cũ, có thể thay thế bằng chính con phải của nó, rồi chuyển lên vị trí của nút bị xóa. Một phép gán thiếu có thể khiến **một nút có hai cha, một nút mất liên kết, con trỏ cha không khớp con trỏ con, hoặc metadata sai dù thứ tự khóa nhìn qua vẫn đúng**.

Bài thuộc chương **Cây tìm kiếm nhị phân** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **xóa nút BST an toàn**, bảo toàn liên kết cha, gốc và metadata phụ trợ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu bất biến thứ tự của BST và bất biến của liên kết cha–con.
2. Phân tích ba trường hợp xóa: **không có con, có một con, có hai con**.
3. Dùng thao tác **transplant** để thay một nút bằng một cây con mà không bỏ sót cập nhật gốc hoặc cha.
4. Xóa nút có hai con bằng **successor** hoặc **predecessor**, kể cả khi nút thay thế nằm sâu trong cây con.
5. Duy trì đúng các trường `parent`, `root`, `subtree_size`, `height` và tổng hợp khác.
6. Phân biệt **sao chép khóa/giá trị** với **di chuyển đối tượng nút** và hiểu ảnh hưởng đến identity của node.
7. Cài đặt thao tác xóa trong Python, kiểm tra bất biến sau mỗi trường hợp.
8. Phân tích chi phí theo chiều cao cây `h`, nhận diện trường hợp cây lệch và những mở rộng như AVL/Red–Black.

## 2. Bất biến của cây tìm kiếm nhị phân

Một BST lưu khóa theo thứ tự. Với quy ước **khóa phân biệt** và comparator nhất quán:

- Mọi khóa trong cây con trái của nút `x` nhỏ hơn `x.key`.
- Mọi khóa trong cây con phải của nút `x` lớn hơn `x.key`.
- Quy tắc được áp dụng đệ quy cho mọi nút.

```text
                 8
               /   \
              3     12
             / \    / \
            1   6  10  14
               / \   \
              4   7   11

Với mọi nút x:
    mọi key(left subtree) < x.key
    mọi key(right subtree) > x.key
```

Nếu cho phép khóa trùng, cần chọn một chính sách nhất quán, chẳng hạn:

- Khóa trùng luôn đi về một phía (ví dụ bên phải), nhưng quy tắc phải được giữ sau mọi phép xóa và xoay.
- Mỗi nút lưu một bộ đếm hoặc danh sách giá trị cho cùng một khóa.
- Comparator định nghĩa các khóa tương đương và cấu trúc chỉ lưu một đại diện.

Bài này dùng quy ước **mỗi khóa xuất hiện tối đa một lần** để tập trung vào liên kết và metadata. Với comparator, “nhỏ hơn” và “bằng nhau” phải hiểu theo đúng quan hệ thứ tự của comparator đó.

### Bất biến liên kết cha–con

Nếu mỗi nút lưu `left`, `right` và `parent`, phải giữ:

1. Nếu `x.left = y` thì `y.parent = x`.
2. Nếu `x.right = y` thì `y.parent = x`.
3. Nếu `x.parent = p`, thì `x` phải là **đúng một trong hai con** của `p`.
4. Nút gốc có `parent = None`.
5. Không có chu trình và mọi nút trong cây đều đi tới được từ `root`.
6. Mỗi nút (ngoại trừ root) có đúng một cha.

Việc cập nhật một phía mà quên phía còn lại là lỗi rất phổ biến. Ví dụ, gán `parent.left = child` mà không gán `child.parent = parent` khiến duyệt xuống thấy con nhưng duyệt ngược lên lại thấy cha cũ hoặc `None`.

## 3. Cấu trúc nút và metadata phụ

Một nút BST có thể lưu:

```text
Node:
    key
    value
    left
    right
    parent
    subtree_size
    height
    aggregate (ví dụ sum)

BST:
    root
    size
```

Các trường không phải liên kết con trỏ có thể là **metadata (thông tin phụ)**:

| Trường | Ý nghĩa | Công thức/điều kiện |
|---|---|---|
| `size` của BST | Số nút toàn cây | Bằng số nút có thể đi tới từ root |
| `subtree_size(x)` | Số nút trong cây con gốc `x` | `1 + size(left) + size(right)` |
| `height(x)` | Chiều cao cây con gốc `x` | `1 + max(height(left), height(right))` nếu lá cao 1 |
| `sum(x)` | Tổng khóa/giá trị trong cây con | `value(x) + sum(left) + sum(right)` |
| `balance_factor(x)` | Độ lệch chiều cao hai nhánh | `height(left) - height(right)` |
| `min_node`, `max_node` | Con trỏ tới cực trị toàn cây | Phải trỏ tới nút còn tồn tại, đúng cực trị |

Trong bài, quy ước chiều cao của cây rỗng là `0`, lá là `1`. Một số tài liệu dùng chiều cao lá bằng `0`; cả hai đều hợp lệ nếu áp dụng nhất quán.

**Metadata là một phần của bất biến.** Cây có thể vẫn thỏa thứ tự BST nhưng `subtree_size` sai, khiến thao tác chọn phần tử thứ `k` (order statistic) trả kết quả sai. Tương tự, `height` sai có thể làm thuật toán cân bằng đưa ra quyết định sai.

## 4. Vì sao cần thao tác transplant?

**Transplant** là thao tác thay nút `u` trong vị trí hiện tại bằng cây con có gốc `v`:

- Nếu `u` là root, cập nhật `tree.root = v`.
- Nếu `u` là con trái của cha, gán `parent.left = v`.
- Nếu `u` là con phải của cha, gán `parent.right = v`.
- Nếu `v` khác rỗng, gán `v.parent = parent` mới.

Mã giả:

```text
transplant(u, v):
    if u.parent == null:
        root = v
    else if u == u.parent.left:
        u.parent.left = v
    else:
        u.parent.right = v

    if v != null:
        v.parent = u.parent
```

`transplant` chỉ xử lý **liên kết cấu trúc**. Nó chưa tự cập nhật `subtree_size`, `height`, `sum`, số nút toàn cây hay các chỉ mục khác. Tách riêng hai trách nhiệm này giúp thuật toán xóa dễ kiểm tra hơn:

1. Sắp xếp lại các liên kết để có một cây BST đúng.
2. Tính lại metadata ở những nút bị ảnh hưởng.

Một lỗi thường gặp là viết `parent.left = v` nhưng không kiểm tra trường hợp `u` chính là root. Khi đó `tree.root` vẫn trỏ vào nút sắp bị loại.

## 5. Trường hợp 1: xóa nút lá

Nút lá không có con. Ta chỉ cần thay liên kết từ cha tới nút đó bằng `None`.

Ví dụ xóa `1`:

```text
Trước:                 Sau:
        8                      8
       / \                    / \
      3  12                  3  12
     / \                    / \
    1   6                  ·   6
```

Các bước:

1. Ghi lại `parent = node.parent`.
2. Nếu `node` là con trái của parent, đặt `parent.left = None`; nếu là con phải, đặt `parent.right = None`.
3. Đặt `node.parent = None` nếu muốn tách đối tượng nút khỏi cây trước khi trả/hủy.
4. Cập nhật metadata trên đường từ `parent` lên root.
5. Giảm `tree.size` đúng một lần.

Nếu nút bị xóa là root duy nhất của cây, chỉ cần đặt `root = None` và `size = 0`.

### Trường hợp nút lá là root

```text
Trước:       Sau:
   8           ·
```

Không có cha để cập nhật. Vì vậy, thuật toán phải xử lý root như một trường hợp rõ ràng, không giả định `node.parent` luôn tồn tại.

## 6. Trường hợp 2: xóa nút có đúng một con

Nếu nút `z` chỉ có một con `c`, ta có thể **đưa `c` lên vị trí của `z`**:

```text
Trước:                 Sau:
       8                       8
      / \                     / \
     3  12                   6  12
      \
       6
      /
     4
```

Thực hiện `transplant(z, c)`. Kết quả:

- Cha cũ của `z` (hoặc `root`) trỏ tới `c`.
- `c.parent` trỏ tới cha cũ của `z`.
- Các liên kết con của `c` giữ nguyên.
- `z` được tách khỏi cây.

Nếu `z` là root và `c` là con duy nhất, `root` phải trở thành `c`, đồng thời `c.parent = None`.

### Không cần nối lại các con của c

Ta không thay `c.left` hoặc `c.right`: toàn bộ cây con gốc `c` được chuyển nguyên vẹn lên vị trí của `z`. Vì vậy, metadata nội bộ của cây con `c` không đổi; metadata ở các tổ tiên phía trên có thể cần tính lại.

## 7. Trường hợp 3: xóa nút có hai con

Đây là trường hợp cần cẩn thận nhất. Với nút `z` có cả `left` và `right`, không thể bỏ `z` rồi tùy tiện nối hai cây con vào một nút mới mà vẫn giữ thứ tự BST.

Hai lựa chọn chuẩn:

- **Successor (kế nhiệm inorder):** nút nhỏ nhất trong cây con phải của `z`.
- **Predecessor (tiền nhiệm inorder):** nút lớn nhất trong cây con trái của `z`.

Bài dùng **successor** để trình bày. Gọi `y = minimum(z.right)`. Vì `y` là nhỏ nhất trong cây con phải:

- `y.left` luôn rỗng.
- `y` có thể không có con phải, hoặc có một con phải.
- Mọi khóa trong cây con trái của `z` nhỏ hơn `y`.
- Mọi khóa trong cây con phải của `z` khác `y` đều lớn hơn `y`.

Do đó, đưa `y` lên vị trí của `z` giữ được thứ tự BST, nếu liên kết được chuyển đúng.

## 8. Successor là con phải trực tiếp của nút bị xóa

Ví dụ:

```text
Trước:
          8
         / \
        3   12  ◀── successor
       / \    \
      1   6    14

Xóa 8:

          12
         /  \
        3    14
       / \
      1   6
```

Ở đây `y = z.right` (successor chính là con phải trực tiếp). Ta:

1. Thay `z` bằng `y` qua `transplant(z, y)`.
2. Gắn cây con trái cũ của `z` vào `y.left`.
3. Cập nhật `y.left.parent = y`.
4. `y.right` giữ nguyên vì vốn là cây con phải của `y`.
5. Cập nhật metadata từ `y` đi lên root.
6. Tách `z` khỏi cây và giảm `size` một lần.

Không được chạy `transplant(y, y.right)` trong trường hợp này rồi xử lý như successor ở sâu, vì `y.parent == z` và thao tác đó không cần thiết; nếu xử lý sai thứ tự có thể làm mất liên kết phải.

## 9. Successor nằm sâu trong cây con phải

Ví dụ:

```text
Trước:
             8 (z)
            / \
           3   14
              /
             10
            /  \
           9    11 (y = successor)
                  \
                   13

Xóa 8:

             9 (y)
            / \
           3   14
              /
             10
                \
                 11
                   \
                    13
```

Ở ví dụ này, successor `y=9` nằm sâu trong cây con phải. Nó có thể có **con phải** (nếu successor có con trái thì nó không phải nút nhỏ nhất). Khi tách `y`, phải đưa con phải của `y` lên vị trí cũ của `y`; sau đó mới đưa `y` lên vị trí `z`.

Các bước đúng:

1. `y = minimum(z.right)`.
2. Lưu `old_y_parent = y.parent`.
3. Vì `y.parent != z`, gọi `transplant(y, y.right)`. Nếu `y.right` tồn tại, con đó nhận cha cũ của `y`.
4. Gán `y.right = z.right`, rồi gán `y.right.parent = y`.
5. Gọi `transplant(z, y)` để đưa `y` lên vị trí cũ của `z`.
6. Gán `y.left = z.left`, rồi `y.left.parent = y`.
7. Cập nhật metadata theo đúng đường bị ảnh hưởng.

**Thứ tự quan trọng:** phải tách `y` khỏi vị trí cũ trước khi gắn cây con phải của `z` vào `y`. Nếu gắn `y.right = z.right` trước, trong khi `y` vẫn đang nằm bên trong chính cây con đó, có thể tạo chu trình.

## 10. Hàm transplant và tìm successor

Ví dụ Python với khóa phân biệt:

```python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.parent = None
        self.subtree_size = 1
        self.height = 1


class BST:
    def __init__(self):
        self.root = None
        self.size = 0

    def minimum(self, node):
        while node.left is not None:
            node = node.left
        return node

    def transplant(self, old, new):
        parent = old.parent
        if parent is None:
            self.root = new
        elif old is parent.left:
            parent.left = new
        else:
            parent.right = new

        if new is not None:
            new.parent = parent
```

`transplant` không đặt `old.parent = None`, vì có những thuật toán cần lưu cha cũ để cập nhật metadata hoặc trả lại node. Khi xóa xong, ta chủ động **tách node bị xóa** để không giữ liên kết vào cây còn sống.

## 11. Cập nhật metadata: công thức và đường lan truyền

Với mỗi nút `x`, giả sử lưu `subtree_size` và `height`. Quy ước chiều cao cây rỗng là `0`, lá là `1`:

\[
\mathrm{subtree\_size}(x)=1+
\mathrm{subtree\_size}(x.left)+
\mathrm{subtree\_size}(x.right)
\]

\[
\mathrm{height}(x)=1+
\max(\mathrm{height}(x.left),\mathrm{height}(x.right)).
\]

Mã tính lại một nút:

```python
def node_size(node):
    return 0 if node is None else node.subtree_size


def node_height(node):
    return 0 if node is None else node.height


def recompute(node):
    node.subtree_size = (
        1 + node_size(node.left) + node_size(node.right)
    )
    node.height = (
        1 + max(node_height(node.left), node_height(node.right))
    )


def recompute_upwards(node):
    while node is not None:
        recompute(node)
        node = node.parent
```

Sau một lần thay đổi cấu trúc, metadata của một nút chỉ phụ thuộc vào chính nó và các cây con. Do đó ta cập nhật **từ dưới lên trên**. Cập nhật cha trước con sẽ dùng metadata cũ của con và có thể tạo kết quả sai.

### Metadata nào cần sửa?

| Metadata | Ảnh hưởng khi xóa |
|---|---|
| `BST.size` | Giảm đúng 1 khi một khóa được xóa thành công |
| `subtree_size` | Các nút trên đường từ vị trí thay đổi cấu trúc lên root |
| `height` | Các tổ tiên có thể đổi chiều cao; cần lan truyền cho tới khi ổn định hoặc hết đường |
| `sum`, `min`, `max` của cây con | Các tổ tiên của vị trí thay đổi có thể phải tính lại |
| `balance_factor` | Có thể đổi tại các tổ tiên; AVL cần kiểm tra và xoay |
| Con trỏ `min_node`, `max_node` | Cần tính lại nếu nút cực trị bị xóa |
| Chỉ mục `rank/select` | Dựa vào `subtree_size`; sai metadata làm truy vấn sai |

**Không phải mọi nút trong cây đều cần cập nhật.** Khi xóa một nút lá hoặc một nút một con, các cây con không bị thay đổi bên trong; khi xóa hai con bằng successor, có tối đa hai đường tổ tiên quan trọng cần tính lại.

## 12. Cập nhật metadata khi xóa nút lá hoặc một con

Với nút `z` có không quá một con:

1. Lưu `old_parent = z.parent`.
2. Chọn `replacement = z.left` nếu có, nếu không lấy `z.right`.
3. `transplant(z, replacement)`.
4. Nếu `old_parent` khác rỗng, chạy `recompute_upwards(old_parent)`.
5. Nếu `z` là root, replacement giữ nguyên metadata nội bộ; không có tổ tiên phải cập nhật.
6. Giảm `BST.size` một lần.

Nếu root được thay bằng một cây con, `replacement.parent` đã được `transplant` đặt thành `None`. Không được tự gán root rồi quên cha cũ.

## 13. Cập nhật metadata khi successor nằm sâu

Đây là phần dễ bỏ sót nhất. Khi `y` được lấy ra khỏi vị trí cũ:

- Cây con tại `old_y_parent` mất nút `y` (và nhận `y.right` nếu có).
- Sau khi `y` được chuyển lên vị trí `z`, nó nhận cây con trái và cây con phải mới.

Đường từ `old_y_parent` đi lên sẽ đi qua các tổ tiên trong cây con phải cũ và cuối cùng tới `y` (sau khi `y` trở thành cha của gốc cây con phải đó). Nếu ta cập nhật metadata **sau khi mọi liên kết đã được chuyển**, một lượt `recompute_upwards(old_y_parent)` có thể đi từ dưới lên, tính lại các nút trung gian, rồi đến `y` và các tổ tiên của nó.

Nếu successor là con phải trực tiếp của `z`, không có đường cũ bên dưới để bắt đầu; chỉ cần bắt đầu cập nhật từ `y`.

Đây là lý do cần giữ lại `old_y_parent` trước khi transplant. Nếu chỉ nhớ `y.parent` sau khi đã đưa `y` lên vị trí `z`, ta đã mất điểm bắt đầu của đường metadata cũ.

## 14. Cài đặt Python hoàn chỉnh: BST có parent, size và height

Mã sau cài khóa duy nhất, so sánh bằng thứ tự số nguyên, các liên kết `parent/left/right`, `BST.size`, `subtree_size` và `height`. Xóa hai con bằng **di chuyển node successor**, không chép đè khóa.

```python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.parent = None
        self.subtree_size = 1
        self.height = 1


class BST:
    def __init__(self):
        self.root = None
        self.size = 0

    @staticmethod
    def _size(node):
        return 0 if node is None else node.subtree_size

    @staticmethod
    def _height(node):
        return 0 if node is None else node.height

    def _recompute(self, node):
        node.subtree_size = (
            1 + self._size(node.left) + self._size(node.right)
        )
        node.height = (
            1 + max(self._height(node.left), self._height(node.right))
        )

    def _recompute_upwards(self, node):
        while node is not None:
            self._recompute(node)
            node = node.parent

    def find(self, key):
        node = self.root
        while node is not None:
            if key == node.key:
                return node
            if key < node.key:
                node = node.left
            else:
                node = node.right
        return None

    def insert(self, key):
        if self.root is None:
            self.root = Node(key)
            self.size = 1
            return self.root

        parent = None
        current = self.root
        while current is not None:
            parent = current
            if key == current.key:
                raise ValueError("Khóa đã tồn tại")
            if key < current.key:
                current = current.left
            else:
                current = current.right

        node = Node(key)
        node.parent = parent
        if key < parent.key:
            parent.left = node
        else:
            parent.right = node

        self.size += 1
        self._recompute_upwards(parent)
        return node

    def minimum(self, node):
        while node.left is not None:
            node = node.left
        return node

    def _transplant(self, old, new):
        parent = old.parent
        if parent is None:
            self.root = new
        elif old is parent.left:
            parent.left = new
        else:
            parent.right = new

        if new is not None:
            new.parent = parent

    def delete(self, key):
        z = self.find(key)
        if z is None:
            return False

        if z.left is None:
            old_parent = z.parent
            self._transplant(z, z.right)
            repair_start = old_parent

        elif z.right is None:
            old_parent = z.parent
            self._transplant(z, z.left)
            repair_start = old_parent

        else:
            y = self.minimum(z.right)

            if y.parent is not z:
                old_y_parent = y.parent
                self._transplant(y, y.right)

                y.right = z.right
                y.right.parent = y

                self._transplant(z, y)
                y.left = z.left
                y.left.parent = y

                # Sau khi nối lại, đường từ old_y_parent đi lên
                # cuối cùng sẽ tới y rồi tới các tổ tiên của z.
                repair_start = old_y_parent
            else:
                # y chính là z.right; y.right giữ nguyên.
                self._transplant(z, y)
                y.left = z.left
                y.left.parent = y
                repair_start = y

        # Tách node z đã bị loại khỏi cây.
        z.parent = None
        z.left = None
        z.right = None
        z.subtree_size = 1
        z.height = 1

        self.size -= 1
        self._recompute_upwards(repair_start)
        return True


tree = BST()
for key in [8, 3, 12, 1, 6, 10, 14, 4, 7, 11]:
    tree.insert(key)

assert tree.size == 10
assert tree.delete(8) is True
assert tree.root.key == 10
assert tree.root.parent is None
assert tree.find(7) is not None
assert tree.find(8) is None
```

### Vì sao `repair_start` khác nhau?

| Trường hợp | Điểm bắt đầu cập nhật |
|---|---|
| Xóa lá | Cha cũ của nút bị xóa |
| Xóa một con | Cha cũ của nút bị xóa |
| Hai con, successor là con phải trực tiếp | Successor `y` |
| Hai con, successor nằm sâu | Cha cũ `old_y_parent` của successor |

Trong trường hợp successor sâu, sau khi mọi liên kết được chuyển, đường `parent` từ `old_y_parent` đi lên qua phần cây phải còn lại và tới `y`. Vì vậy một lượt đi lên có thể cập nhật cả vùng bị ảnh hưởng, từ dưới lên đúng thứ tự.

**Lưu ý:** code này là BST cơ bản, **không tự cân bằng**. `height` được duy trì để minh họa metadata; nó không tự bảo đảm chênh lệch chiều cao nằm trong giới hạn AVL.

## 15. Xóa bằng cách chép khóa successor hay di chuyển node?

Có hai cách triển khai thường gặp khi `z` có hai con:

### Cách A — Chép khóa/giá trị successor vào z

1. Tìm successor `y`.
2. Chép `y.key` và `y.value` vào `z`.
3. Xóa nút `y` ở vị trí cũ (nó có tối đa một con phải).

Ưu điểm: có thể giữ đối tượng nút `z` ở vị trí cũ, code liên kết đôi khi ngắn hơn.

Nhược điểm:

- Identity của nút `z` không còn đại diện cho khóa cũ.
- Nếu bên ngoài giữ tham chiếu tới `z`, họ thấy `z.key` đổi bất ngờ.
- Nếu node chứa tài nguyên gắn với khóa (file handle, object ID, payload), việc chép có thể không đúng ngữ nghĩa.
- Metadata cần tính lại ở đường xóa successor và tại `z`.

### Cách B — Di chuyển chính node successor lên vị trí z

Đây là cách code ở mục 14 dùng. `y` vẫn là đối tượng nút chứa khóa successor; nó được nối vào vị trí mới. Nút `z` bị tách khỏi cây.

Ưu điểm:

- Các nút còn tồn tại giữ identity gắn với khóa của chúng.
- Không phải chép payload hoặc tài nguyên của successor.
- Hữu ích khi API trả handle/iterator tới node và identity là một phần hợp đồng.

Nhược điểm:

- Cần cẩn thận hơn với `parent`, `left`, `right`.
- Phải xử lý riêng successor trực tiếp và successor nằm sâu.

Không có một cách đúng cho mọi API. Nếu node là chi tiết nội bộ và không ai giữ tham chiếu, chép payload có thể đơn giản. Nếu identity nút quan trọng, **di chuyển node vật lý** thường rõ ràng hơn.

## 16. Kiểm tra bất biến sau xóa

Không nên chỉ kiểm tra `find(key)` cho vài giá trị. Một bộ kiểm tra tốt cần xác nhận:

1. `root is None` hoặc `root.parent is None`.
2. Mọi con trái có `child.parent is node`.
3. Mọi con phải có `child.parent is node`.
4. Không có node nào được thăm hai lần từ root (phát hiện chu trình hoặc chia sẻ con).
5. Khóa ở nhánh trái/phải thỏa giới hạn BST của toàn bộ tổ tiên, không chỉ so với cha trực tiếp.
6. `subtree_size` và `height` khớp giá trị tính lại từ dưới lên.
7. Số nút đếm được bằng `BST.size`.

Ví dụ kiểm tra bằng cận khóa:

```python
def validate_bst(tree):
    if tree.root is None:
        assert tree.size == 0
        return
    assert tree.root.parent is None

    seen = set()

    def walk(node, lower, upper, expected_parent):
        if node is None:
            return 0, 0

        if node in seen:
            raise AssertionError("Chu trình hoặc node được chia sẻ")
        seen.add(node)

        if node.parent is not expected_parent:
            raise AssertionError("parent pointer sai")
        if lower is not None and not (lower < node.key):
            raise AssertionError("Vi phạm cận dưới BST")
        if upper is not None and not (node.key < upper):
            raise AssertionError("Vi phạm cận trên BST")

        left_size, left_height = walk(
            node.left, lower, node.key, node
        )
        right_size, right_height = walk(
            node.right, node.key, upper, node
        )

        expected_size = 1 + left_size + right_size
        expected_height = 1 + max(left_height, right_height)

        if node.subtree_size != expected_size:
            raise AssertionError("subtree_size sai")
        if node.height != expected_height:
            raise AssertionError("height sai")

        return expected_size, expected_height

    total, _ = walk(tree.root, None, None, None)
    assert total == tree.size


validate_bst(tree)
```

Đây là bộ kiểm tra cho **khóa phân biệt và kiểu số có thứ tự thông thường**. Với comparator tùy chỉnh, cần truyền comparator hoặc cận theo đúng quy tắc của comparator; không thể mặc định dùng toán tử `<` của Python.

**Chi phí kiểm tra:** `O(n)` thời gian và `O(n)` bộ nhớ phụ trong trường hợp cây có `n` nút. Dùng cho kiểm thử/gỡ lỗi, không tính vào độ phức tạp của thao tác xóa trong triển khai bình thường.

## 17. Các trường hợp kiểm thử xóa bắt buộc

| Ca kiểm thử | Cấu trúc trước | Điều cần xác nhận |
|---|---|---|
| Xóa root duy nhất | Chỉ có một nút | `root=None`, `size=0` |
| Xóa lá trái | Nút lá là con trái | Liên kết trái của cha thành `None` |
| Xóa lá phải | Nút lá là con phải | Liên kết phải của cha thành `None` |
| Xóa root có một con trái | Root chỉ có left | Con trái lên root, `parent=None` |
| Xóa root có một con phải | Root chỉ có right | Con phải lên root, `parent=None` |
| Xóa nút giữa cây có một con | Có cha và một nhánh con | Cha nối đúng tới con, parent con đúng |
| Hai con, successor trực tiếp | `y=z.right` | Không làm mất `y.right` |
| Hai con, successor sâu, không có con phải | `y` có parent sâu | Cha cũ nối đúng tới `None` |
| Hai con, successor sâu có con phải | `y.right` tồn tại | Con phải của `y` thay vào vị trí cũ |
| Xóa nút cực tiểu/cực đại | Có metadata min/max | Con trỏ cực trị được cập nhật |
| Xóa khóa không tồn tại | Không tìm được node | Cây và `size` không đổi |
| Xóa lần lượt mọi khóa | Cây co dần về rỗng | Mọi liên kết và metadata luôn hợp lệ |

Một kiểm thử quan trọng là xóa root có hai con, trong đó successor nằm sâu và có con phải. Ca này đồng thời kiểm tra `transplant(y, y.right)`, việc chuyển `y` lên root và cập nhật metadata hai đường.

## 18. Cây không cân bằng: độ phức tạp của xóa

Gọi `h` là chiều cao BST:

- Tìm nút cần xóa: `O(h)`.
- Tìm successor bằng cách đi trái từ cây con phải: `O(h)`.
- Thay liên kết bằng transplant: `O(1)` phép cập nhật liên kết.
- Cập nhật metadata trên các đường tổ tiên: `O(h)` nếu mỗi nút tính lại metadata trong `O(1)`.

Do đó, xóa trong BST cơ bản có:

\[
\boxed{T_{\mathrm{delete}}=O(h).}
\]

Nhưng BST cơ bản **không bảo đảm cân bằng**:

| Hình dạng | Chiều cao | Xóa/tìm/chèn |
|---|---:|---:|
| Cây tương đối cân bằng | `O(log n)` | `O(log n)` |
| Cây lệch thành dây | `O(n)` | `O(n)` |

Nếu cần bảo đảm `O(log n)` trong worst case, có thể dùng AVL hoặc Red–Black tree. Khi đó xóa còn phải cập nhật **balance factor/color và thực hiện rotations**; không thể chỉ áp dụng thao tác BST cơ bản rồi bỏ qua quy tắc cân bằng.

## 19. Metadata trong cây AVL và Red–Black

### AVL tree

AVL lưu chiều cao hoặc balance factor và yêu cầu:

\[
|\mathrm{height}(left)-\mathrm{height}(right)|\le1
\]

tại mọi nút. Sau khi xóa:

1. Cập nhật height từ vùng bị ảnh hưởng đi lên.
2. Tính balance factor.
3. Nếu mất cân bằng, thực hiện một trong các phép xoay LL, LR, RR hoặc RL.
4. Sau mỗi phép xoay, cập nhật **metadata của nút bị xoay theo thứ tự từ dưới lên**.
5. Tiếp tục kiểm tra tổ tiên vì xóa có thể làm chiều cao nhánh giảm qua nhiều mức.

Xóa AVL có thể cần nhiều lần xoay trên đường tổ tiên, nhưng vẫn giữ chiều cao `O(log n)`.

### Red–Black tree

Red–Black tree lưu màu đỏ/đen và duy trì các quy tắc về đường đi tới lá. Xóa một nút có thể làm mất cân bằng màu/black-height, cần **fix-up** bằng đổi màu và xoay. Ngoài `parent`, `left`, `right`, quá trình còn phải cập nhật **root, màu và các liên kết liên quan**.

Điểm chung: thao tác xóa trong cây cân bằng là một **chuỗi biến đổi cục bộ có hậu điều kiện toàn cây**. Metadata và liên kết phải được cập nhật trong từng phép xoay, không chỉ ở bước transplant ban đầu.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Thay root nhưng quên `tree.root` | Cây vẫn bắt đầu từ nút đã bị loại | Xử lý root trong `transplant` |
| Gắn con mới nhưng quên `child.parent` | Đi xuống và đi lên cho kết quả khác nhau | Cập nhật cả hai phía |
| Xóa nút có một con bằng cách đặt liên kết cha thành `None` | Làm mất cả cây con | Dùng `transplant(z, child)` |
| Successor sâu: gắn `y` lên trước khi tách khỏi chỗ cũ | Có thể tạo chu trình | Tách `y` và nối `y.right` trước |
| Quên chuyển `y.right` khi successor sâu | Mất cây con phải của successor | `transplant(y, y.right)` |
| Quên gắn `z.left` vào successor | Mất cây con trái | Đặt `y.left=z.left`, cập nhật parent |
| Successor trực tiếp bị xử lý như successor sâu | Có thể làm hỏng liên kết phải | Phân nhánh khi `y.parent is z` |
| Quên giảm `BST.size` hoặc giảm hai lần | Kích thước toàn cây sai | Chỉ giảm một lần khi xóa thành công |
| Chỉ cập nhật metadata tại node bị xóa | Tổ tiên vẫn giữ size/height cũ | Cập nhật từ dưới lên trên đường bị ảnh hưởng |
| Cập nhật cha trước con | Dùng metadata cũ của con | Recompute theo thứ tự bottom-up |
| Chép key nhưng quên value | Khóa và payload không còn khớp | Chép cả cặp hoặc di chuyển node |
| Di chuyển node nhưng giữ tham chiếu cũ tới parent | Parent pointer sai | Cập nhật parent ở mọi liên kết đổi |
| Kiểm tra BST chỉ với cha trực tiếp | Có thể bỏ lọt vi phạm ở tổ tiên xa | Dùng cận lower/upper truyền xuống |
| Cho rằng BST luôn `O(log n)` | Cây có thể lệch `O(n)` | Chọn cấu trúc tự cân bằng khi cần worst-case |

## 21. Bài tập vận dụng

**Bài 1 — Xóa lá.** BST có root `8`, con trái `3`, con phải `12`. Xóa nút `3` nếu nó không có con. Những trường nào cần cập nhật?

**Gợi ý:** `8.left=None`, `3.parent=None` nếu tách node, `BST.size` giảm một; cập nhật metadata của `8` và các tổ tiên của nó.

**Bài 2 — Xóa nút một con.** Nút `3` có con phải `6`, không có con trái. Khi xóa `3`, cha của `6` là ai và liên kết nào được thay?

**Gợi ý:** `6` thay `3` ở vị trí cũ; `6.parent` thành cha cũ của `3`. Nếu `3` là root thì `6` trở thành root và parent bằng `None`.

**Bài 3 — Successor trực tiếp.** Xóa `8` trong cây mà `8.right=12` và `12.left=None`. Vì sao `12` có thể thay `8` mà không cần tách `12` khỏi cây con phải trước?

**Gợi ý:** `12` chính là gốc cây con phải. Chỉ cần transplant `8` bằng `12`, sau đó gắn cây con trái cũ của `8` vào `12.left`; `12.right` giữ nguyên.

**Bài 4 — Successor sâu.** `z.right` là `14`, `14.left=10`, `10.left=9`, `9.right=11`. Khi xóa `z`, successor là ai? Nút nào thay vào vị trí cũ của successor?

**Gợi ý:** Successor là `9`. Vì `9` có con phải `11`, `11` thay `9` ở vị trí cũ trước khi `9` được chuyển lên vị trí `z`.

**Bài 5 — Parent pointer.** Sau khi `transplant(z, c)`, nếu quên `c.parent = z.parent`, hãy nêu một thao tác có thể bị sai.

**Gợi ý:** Đi từ `c` lên tổ tiên bằng `parent`, tìm successor/predecessor dựa trên parent hoặc cập nhật metadata theo đường tổ tiên có thể đi sai.

**Bài 6 — subtree_size.** Một cây con gốc `y` có `subtree_size=4` được đưa lên thay `z`. Vì sao không cần đặt `y.subtree_size=1`?

**Gợi ý:** `y` tiếp tục giữ các cây con của nó và còn nhận cây con trái/phải mới; cần tính lại theo các con thực tế, không đặt mặc định bằng một.

**Bài 7 — Hai đường cập nhật.** Khi successor nằm sâu, tại sao phải lưu `old_y_parent` trước khi transplant?

**Gợi ý:** Đó là điểm bắt đầu để cập nhật metadata của nhánh đã mất successor; sau khi di chuyển `y`, `y.parent` đã đổi nên không còn cho biết đường cũ.

**Bài 8 — Identity node.** Nếu xóa hai con bằng cách chép khóa successor vào `z`, điều gì xảy ra với một biến bên ngoài đang giữ tham chiếu tới `z`?

**Gợi ý:** Tham chiếu vẫn tới cùng object `z`, nhưng `z.key` thay đổi. Nếu identity node gắn với khóa nghiệp vụ, điều này có thể phá hợp đồng API.

**Bài 9 — Metadata height.** Một nút có hai con với chiều cao lần lượt `4` và `2`. Theo quy ước lá cao `1`, height của nút là bao nhiêu? Nếu xóa nhánh cao, height có thể đổi ra sao?

**Gợi ý:** Height hiện tại là `1+max(4,2)=5`; sau khi nhánh cao giảm hoặc biến mất, cần tính lại từ các con.

**Bài 10 — Cận BST.** Vì sao kiểm tra `node.left.key < node.key` và `node.right.key > node.key` ở từng nút chưa đủ để xác minh toàn BST?

**Gợi ý:** Một nút sâu có thể thỏa với cha trực tiếp nhưng vi phạm cận của tổ tiên xa. Dùng khoảng `(lower, upper)` truyền xuống.

**Bài 11 — Độ phức tạp.** Một BST có `n=10000` nút nhưng lệch thành dây. Xóa một khóa gần cuối cây có thể tốn bậc thời gian nào?

**Gợi ý:** `h=Θ(n)`, nên tìm và cập nhật metadata có thể `Θ(n)`, không phải `O(log n)`.

**Bài 12 — Cây AVL.** Sau khi xóa một nút lá trong AVL, vì sao có thể cần tiếp tục cập nhật và xoay ở nhiều tổ tiên?

**Gợi ý:** Chiều cao một nhánh có thể giảm, làm balance factor của tổ tiên đổi; việc cân bằng cần lan truyền lên tới root trong một số trường hợp.

## 22. Checklist trước khi hoàn tất thao tác xóa

Sau khi triển khai xóa BST, hãy xác nhận:

1. **Tìm đúng nút:** comparator/equality và chính sách khóa trùng nhất quán.
2. **Phân loại đúng trường hợp:** lá, một con hay hai con.
3. **Root:** nếu nút bị xóa là root, `tree.root` đã được thay đúng chưa?
4. **Parent:** replacement có `parent` trỏ tới cha mới chưa?
5. **Child:** cha cũ có trỏ tới replacement đúng phía trái/phải chưa?
6. **Successor/predecessor:** nếu hai con, nút thay thế có được tách khỏi vị trí cũ đúng cách?
7. **Cây con của successor:** con phải của successor sâu có được nối vào vị trí cũ của nó không?
8. **Liên kết dư:** node bị xóa có còn `parent/left/right` trỏ vào cây đang sống không, và API muốn detach hay destroy?
9. **Kích thước:** `BST.size` giảm đúng một lần; `subtree_size` của các tổ tiên được tính lại?
10. **Chiều cao/tổng hợp:** `height`, `sum`, balance factor hoặc metadata khác đã được sửa?
11. **Identity:** API có yêu cầu giữ nguyên đối tượng nút hay cho phép chép payload?
12. **Bất biến toàn cây:** không có chu trình, nút chia sẻ, khóa sai thứ tự hoặc parent pointer không khớp?
13. **Kiểm thử biên:** root duy nhất, root một con, successor trực tiếp, successor sâu có con phải, khóa không tồn tại?

## 23. Tổng kết

**Xóa trong BST là một phép biến đổi cấu trúc có nhiều bất biến liên quan.** Trường hợp lá chỉ bỏ liên kết; trường hợp một con thay nút bằng cây con duy nhất; trường hợp hai con dùng successor hoặc predecessor, nhưng phải tách nút thay thế khỏi vị trí cũ trước khi gắn nó lên vị trí mới. Thao tác `transplant` giúp gom logic cập nhật **root, liên kết từ cha và parent của replacement** vào một nơi dễ kiểm tra.

Khi nút lưu `subtree_size`, `height` hoặc các tổng hợp khác, cần **tính lại từ dưới lên trên các đường bị ảnh hưởng**. Đặc biệt, successor nằm sâu tạo ra một điểm bắt đầu cập nhật metadata ở **cha cũ của successor**, còn successor trực tiếp thường bắt đầu từ chính successor. Chỉ nhìn vào thứ tự khóa không đủ để chứng minh cấu trúc còn đúng.

Với BST cơ bản, xóa và cập nhật metadata thường tốn `O(h)`, trong đó cây lệch có thể khiến `h=Θ(n)`. Nếu dùng AVL hoặc Red–Black, còn phải duy trì bất biến cân bằng/màu qua các phép xoay và fix-up. Một thao tác xóa đáng tin cậy vì thế phải xác định rõ **cấu trúc, quyền sở hữu nút, identity, metadata và các hậu điều kiện** trước khi kết luận về độ phức tạp.
