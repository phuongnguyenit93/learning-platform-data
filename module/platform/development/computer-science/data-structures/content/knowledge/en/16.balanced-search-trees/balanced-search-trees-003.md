# Cây AVL: chiều cao và hệ số cân bằng

## 1. Vì sao cây tìm kiếm cần tự cân bằng?

Cây tìm kiếm nhị phân (**Binary Search Tree — BST**) lưu khóa theo quan hệ thứ tự. Khi tìm một khóa, ta so sánh với nút hiện tại rồi đi sang cây con trái hoặc phải. Nếu cây có hình dạng cân đối, mỗi bước có thể loại bỏ một phần đáng kể vùng tìm kiếm.

Nhưng BST thông thường không tự bảo đảm hình dạng đó. Chèn lần lượt các khóa tăng dần như `10, 20, 30, 40, 50` có thể tạo thành một chuỗi nghiêng về phải. Khi ấy, tìm kiếm gần như phải đi qua từng nút.

**Cây AVL** là một BST tự cân bằng. Ngoài bất biến thứ tự của BST, nó giữ thêm bất biến về chiều cao: tại mỗi nút, chiều cao hai cây con chỉ được chênh nhau tối đa một. Nếu một lần chèn hoặc xóa làm bất biến bị phá vỡ, thuật toán dùng các **phép xoay** để phục hồi.

Bài học tập trung vào hai đại lượng cốt lõi:

- **Chiều cao** (*height*): độ dài đường đi dài nhất từ một nút xuống lá.
- **Hệ số cân bằng** (*balance factor*): chênh lệch chiều cao giữa cây con trái và phải.

Trong chương **Cây tìm kiếm cân bằng** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, hai đại lượng này giải thích vì sao AVL giữ được thao tác theo khóa ở mức logarithm. Chúng cũng cho thấy cách một cấu trúc dữ liệu duy trì bất biến sau cập nhật, tương tự cách mảng, danh sách liên kết, stack, queue, bảng băm, heap và đồ thị cần bảo toàn quy tắc riêng.

**Sau bài học, bạn có thể:**

1. Tính chiều cao và hệ số cân bằng của từng nút theo một quy ước nhất quán.
2. Phát biểu điều kiện AVL tại mọi nút trong cây.
3. Giải thích vì sao điều kiện AVL giới hạn chiều cao ở `O(log n)`.
4. Nhận diện bốn trường hợp mất cân bằng LL, RR, LR và RL.
5. Theo dõi việc cập nhật chiều cao trước và sau phép xoay.
6. Phân tích chi phí tìm kiếm, chèn, xóa và bộ nhớ phụ của AVL.

## 2. Quy ước chiều cao phải được xác định trước

Trong bài này, chiều cao được tính bằng **số cạnh** trên đường dài nhất từ nút tới một lá:

- Cây rỗng có chiều cao `-1`.
- Nút lá có chiều cao `0`.
- Nút có con có chiều cao bằng `1 + max(height(left), height(right))`.

Ta định nghĩa:

\[
h(\varnothing)=-1
\]

\[
\boxed{h(v)=1+\max(h(v.left),h(v.right))}
\]

Với quy ước này, cây chỉ có một nút có chiều cao 0; cây có gốc nối tới một lá bằng một cạnh có chiều cao 1.

Ví dụ:

```text
Cây rỗng:       chiều cao = -1

    A           chiều cao = 0

    A           chiều cao = 1
   /
  B

    A           chiều cao = 2
   /
  B
 /
C
```

Một số tài liệu dùng chiều cao tính bằng **số nút**: cây rỗng bằng 0, nút lá bằng 1. Khi đó mọi chiều cao của cây không rỗng tăng thêm 1, nhưng **hiệu hai chiều cao** không đổi. Vì hệ số cân bằng là hiệu chiều cao, điều kiện AVL không phụ thuộc vào việc chọn quy ước cạnh hay nút, miễn là dùng nhất quán.

### 2.1. Tính chiều cao từ dưới lên

Để tính chiều cao của một nút, phải biết chiều cao hai cây con trước:

```text
HEIGHT(node):
    nếu node rỗng:
        trả về -1
    left_h  = HEIGHT(node.left)
    right_h = HEIGHT(node.right)
    node.height = 1 + max(left_h, right_h)
    trả về node.height
```

Đây là cách tính theo thứ tự **postorder**: xử lý các con trước, sau đó mới tính nút cha. Mỗi nút chỉ cần đọc chiều cao hai con và thực hiện một phép max.

Trong một AVL được cập nhật đúng, chiều cao thường được **lưu ngay trong nút** để không phải duyệt lại toàn bộ cây mỗi khi tính hệ số cân bằng. Sau khi thay đổi con hoặc xoay, ta cập nhật metadata trên đường đi ngược lên.

## 3. Hệ số cân bằng (balance factor)

Trong bài, ta chọn quy ước:

\[
\boxed{BF(v)=h(v.left)-h(v.right)}
\]

Nghĩa là:

- `BF = +1`: cây con trái cao hơn cây con phải một cạnh.
- `BF = 0`: hai cây con có cùng chiều cao.
- `BF = -1`: cây con phải cao hơn cây con trái một cạnh.

Một số tài liệu định nghĩa `BF = height(right) - height(left)`, tức dấu ngược lại. Cả hai quy ước đều hợp lệ; điều quan trọng là **không trộn công thức với tên trường hợp xoay của hai quy ước**.

### 3.1. Điều kiện cân bằng AVL

Một nút được cân bằng khi:

\[
|BF(v)|\le 1.
\]

Một cây là AVL khi điều kiện trên đúng **tại mọi nút**, đồng thời cây vẫn thỏa bất biến thứ tự BST.

Vì vậy:

- BF thuộc `{-1, 0, +1}`: nút cân bằng.
- `BF = +2`: cây con trái cao hơn quá nhiều.
- `BF = -2`: cây con phải cao hơn quá nhiều.

Trong một lần chèn vào AVL hợp lệ, nút mất cân bằng đầu tiên thường có `BF = +2` hoặc `BF = -2`. Khi xóa, độ cao cây con có thể giảm; thuật toán cũng phải kiểm tra và phục hồi các nút tổ tiên.

### 3.2. Ví dụ tính chiều cao và BF

Xét cây:

```text
              30
             /  \
           20    40
          /  \
        10    25
```

Tính từ lá lên:

| Nút | Chiều cao trái | Chiều cao phải | Chiều cao nút | BF = trái − phải |
| --- | ---: | ---: | ---: | ---: |
| `10` | -1 | -1 | 0 | 0 |
| `25` | -1 | -1 | 0 | 0 |
| `40` | -1 | -1 | 0 | 0 |
| `20` | 0 | 0 | 1 | 0 |
| `30` | 1 | 0 | 2 | +1 |

Mọi nút có `|BF| ≤ 1`, nên cây thỏa điều kiện cân bằng AVL.

**Lưu ý:** BF của một nút không phải là số con, cũng không phải số nút ở mỗi phía. Nó chỉ là **hiệu chiều cao** của hai cây con.

## 4. Vì sao AVL giữ chiều cao logarithm?

Điều kiện cân bằng cục bộ giới hạn mức độ một nhánh có thể dài hơn nhánh còn lại. Để tìm chiều cao lớn nhất có thể với `n` nút, ta xét trường hợp cây AVL có **ít nút nhất ở một chiều cao cho trước**.

Gọi `N(h)` là số nút tối thiểu của một cây AVL có chiều cao đúng `h` theo số cạnh.

### 4.1. Công thức truy hồi số nút tối thiểu

Với chiều cao `h`:

- Một cây rỗng có chiều cao `-1`, chứa 0 nút.
- Cây có chiều cao 0 cần ít nhất một nút.
- Để gốc có chiều cao `h`, cây con cao nhất phải có chiều cao `h-1`.
- Vì AVL, cây con còn lại phải cao ít nhất `h-2`.

Do đó:

\[
N(-1)=0,\qquad N(0)=1
\]

\[
\boxed{N(h)=1+N(h-1)+N(h-2)\quad (h\ge1)}
\]

Các giá trị đầu:

| `h` | `N(h)` tối thiểu |
| ---: | ---: |
| -1 | 0 |
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 7 |
| 4 | 12 |
| 5 | 20 |
| 6 | 33 |
| 7 | 54 |

Ví dụ một cây AVL cao 4 cạnh cần ít nhất 12 nút. Nếu chỉ có 7 nút, chiều cao tối đa là 3 cạnh.

### 4.2. Liên hệ với dãy Fibonacci

Đặt dãy Fibonacci:

\[
F_0=0,\quad F_1=1,\quad F_k=F_{k-1}+F_{k-2}.
\]

Từ công thức truy hồi của `N(h)`, ta có:

\[
\boxed{N(h)=F_{h+3}-1}.
\]

Dãy Fibonacci tăng theo hàm mũ với cơ số vàng `φ ≈ 1.618`. Vì `n` phải ít nhất bằng `N(h)`, chiều cao `h` chỉ có thể tăng theo logarithm của số nút:

\[
\boxed{h=O(\log n)}.
\]

Đây là nền tảng toán học của bảo đảm AVL. Cây không cần hoàn hảo hoặc có mọi lá ở cùng độ sâu; chỉ cần điều kiện chênh chiều cao tại từng nút được duy trì.

### 4.3. Điều kiện AVL mạnh hơn việc “gốc nhìn cân”

Một cây có gốc cân bằng nhưng một cây con sâu bên trong mất cân bằng vẫn **không phải AVL**.

```text
Ví dụ minh họa:

                 50
               /    \
             20      80
            /       /  \
          10       70   90
         /         /      \
        5         65       95
       /          /          \
      2          60           97

Hai cây con của 50 đều cao 3 cạnh, nên BF(50) = 0.
Nhưng các nút sâu trên nhánh trái và phải có thể mất cân bằng.
```

Phải kiểm tra `|BF(v)| ≤ 1` cho **từng nút**, không chỉ gốc. Một cây có chiều cao nhỏ ở gốc nhưng cây con vi phạm vẫn không thỏa định nghĩa AVL.

## 5. Lưu chiều cao trong mỗi nút

Để tính BF nhanh, một nút AVL thường lưu:

- `key`: khóa.
- `left`, `right`: liên kết tới hai cây con.
- `height`: chiều cao hiện tại của nút.

Có thể lưu thêm `parent`, `size`, hoặc metadata khác nếu ứng dụng cần, nhưng mỗi trường bổ sung làm tăng bộ nhớ và yêu cầu cập nhật sau phép xoay.

Ví dụ lớp Python:

```python
class AVLNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.height = 0  # Nút lá cao 0 theo số cạnh.


def node_height(node):
    return -1 if node is None else node.height


def update_height(node):
    node.height = 1 + max(
        node_height(node.left),
        node_height(node.right),
    )


def balance_factor(node):
    if node is None:
        return 0
    return node_height(node.left) - node_height(node.right)
```

Các hàm `node_height` và `balance_factor` đều chạy `O(1)` vì chiều cao đã được lưu. Nếu thay `node_height` bằng một hàm duyệt toàn cây con để tính lại chiều cao, việc kiểm tra cân bằng ở nhiều nút có thể tốn thời gian lớn hơn đáng kể.

### 5.1. Bất biến metadata

Ngoài bất biến BST và cân bằng, mỗi nút phải giữ đúng:

\[
node.height=1+\max(h(node.left),h(node.right)).
\]

Một cây có BF đúng nhưng trường `height` bị cũ vẫn có thể khiến lần cập nhật tiếp theo chọn sai phép xoay. Vì vậy, **chiều cao lưu trong nút là một phần của trạng thái phải được bảo toàn**.

## 6. Bốn trường hợp mất cân bằng

Khi một nút `z` có `|BF(z)| = 2`, ta xem hướng của nhánh cao hơn và hướng mà lần cập nhật làm cây con đó cao lên. Có bốn trường hợp:

| Trường hợp | Hình dạng | Cách phục hồi |
| --- | --- | --- |
| LL | Trái của trái | Xoay phải tại `z` |
| RR | Phải của phải | Xoay trái tại `z` |
| LR | Phải của trái | Xoay trái tại con trái, rồi xoay phải tại `z` |
| RL | Trái của phải | Xoay phải tại con phải, rồi xoay trái tại `z` |

Tên LL/RR/LR/RL mô tả **đường đi từ nút mất cân bằng tới vùng vừa thay đổi** trong trường hợp chèn. Với xóa, việc chọn trường hợp còn phải xét BF của con, kể cả khi BF con bằng 0.

## 7. Trường hợp LL: xoay phải

Chèn các khóa `30, 20, 10` vào BST thường:

```text
Trước khi cân bằng:

       30
      /
     20
    /
   10

BF(30) = +2
```

Nhánh trái của nút trái cao lên. Ta **xoay phải tại 30**:

```text
Sau xoay phải:

       20
      /  \
     10   30

BF(20) = 0
```

Nút `20` trở thành gốc cây con. Thứ tự inorder vẫn là `10, 20, 30`, nên bất biến BST được giữ.

### 7.1. Cấu trúc xoay phải tổng quát

```text
        z                 y
       / \               / \
      y   T4    --->    T1  z
     / \                   / \
    T1 T3                 T3 T4

Trước: y là con trái của z.
Sau:   z trở thành con phải của y.
       T3 chuyển thành con trái của z.
```

`T1, T3, T4` đại diện các cây con có thứ tự khóa phù hợp. Cây con `T3` được chuyển vị trí nhưng thứ tự toàn cục vẫn là:

\[
T1 < y < T3 < z < T4.
\]

## 8. Trường hợp RR: xoay trái

Chèn `10, 20, 30`:

```text
Trước:

   10
     \
      20
        \
         30

BF(10) = -2
```

Xoay trái tại `10`:

```text
Sau:

       20
      /  \
     10   30
```

Cấu trúc tổng quát:

```text
    z                     y
   / \                   / \
  T1  y       --->      z  T4
     / \               / \
    T3 T4             T1 T3

Thứ tự khóa vẫn là T1 < z < T3 < y < T4.
```

## 9. Trường hợp LR: xoay trái rồi xoay phải

Chèn `30, 10, 20`:

```text
Trước:

       30
      /
     10
       \
        20

BF(30) = +2
BF(10) = -1
```

Nhánh trái của `30` cao, nhưng phần cao nằm ở **bên phải của nút con trái**. Xoay phải trực tiếp sẽ không đưa cây về cân bằng. Ta thực hiện hai bước:

1. Xoay trái tại nút `10`.
2. Xoay phải tại nút `30`.

```text
Bước 1: xoay trái tại 10

       30
      /
     20
    /
   10

Bước 2: xoay phải tại 30

       20
      /  \
     10   30
```

## 10. Trường hợp RL: xoay phải rồi xoay trái

Chèn `10, 30, 20`:

```text
Trước:

   10
     \
      30
     /
    20

BF(10) = -2
BF(30) = +1
```

Nhánh phải của `10` cao, nhưng phần cao nằm ở **bên trái của nút con phải**. Thực hiện:

1. Xoay phải tại nút `30`.
2. Xoay trái tại nút `10`.

```text
Bước 1: xoay phải tại 30

   10
     \
      20
        \
         30

Bước 2: xoay trái tại 10

       20
      /  \
     10   30
```

### 10.1. Bảng nhận diện nhanh

Theo quy ước `BF = height(left) - height(right)`:

| Điều kiện tại `z` | Điều kiện ở con cao hơn | Trường hợp | Xử lý |
| --- | --- | --- | --- |
| `BF(z) = +2` | `BF(z.left) >= 0` | LL (khi chèn) | Xoay phải `z` |
| `BF(z) = +2` | `BF(z.left) < 0` | LR | Xoay trái con trái, xoay phải `z` |
| `BF(z) = -2` | `BF(z.right) <= 0` | RR (khi chèn) | Xoay trái `z` |
| `BF(z) = -2` | `BF(z.right) > 0` | RL | Xoay phải con phải, xoay trái `z` |

Trong thao tác **chèn**, khóa mới có thể được dùng để xác định đường LL/RR/LR/RL. Cách tổng quát hơn là nhìn BF của nút con như bảng trên. Trong **xóa**, điều kiện bằng 0 ở con là trường hợp có thể xảy ra và cần được xử lý đúng.

## 11. Cài đặt phép xoay và thứ tự cập nhật chiều cao

Phép xoay thay đổi một số liên kết, không tạo hay xóa khóa. Do đó:

- Thứ tự inorder phải không đổi.
- Mỗi nút vẫn xuất hiện đúng một lần.
- Các cây con được gắn vào vị trí có khoảng khóa phù hợp.
- Metadata chiều cao phải được cập nhật theo cấu trúc **mới**.

### 11.1. Xoay phải

```python
def rotate_right(z):
    y = z.left
    middle = y.right

    # Đổi liên kết.
    y.right = z
    z.left = middle

    # Cập nhật nút thấp trước, nút gốc mới sau.
    update_height(z)
    update_height(y)
    return y
```

### 11.2. Xoay trái

```python
def rotate_left(z):
    y = z.right
    middle = y.left

    y.left = z
    z.right = middle

    update_height(z)
    update_height(y)
    return y
```

**Vì sao cập nhật `z` trước `y`?** Sau xoay, `z` nằm thấp hơn và chiều cao mới của nó phụ thuộc các cây con mới. `y` trở thành gốc cây con và chiều cao của `y` phụ thuộc chiều cao vừa cập nhật của `z`. Nếu cập nhật `y` trước, nó có thể đọc metadata cũ của `z`.

## 12. Chèn AVL và phục hồi cân bằng

Chèn AVL gồm ba giai đoạn:

1. Tìm vị trí và chèn khóa như BST thông thường.
2. Khi đệ quy quay ngược lên, cập nhật chiều cao mỗi nút trên đường đi.
3. Tính BF; nếu nút mất cân bằng, áp dụng phép xoay tương ứng và trả về gốc cây con mới.

### 12.1. Mã giả

```text
AVL_INSERT(node, key):
    nếu node rỗng:
        trả về nút mới(key)

    nếu key < node.key:
        node.left = AVL_INSERT(node.left, key)
    nếu key > node.key:
        node.right = AVL_INSERT(node.right, key)
    nếu tương đương:
        xử lý trùng; trả node

    cập nhật node.height
    bf = height(node.left) - height(node.right)

    nếu bf > 1 và key < node.left.key:
        trả về ROTATE_RIGHT(node)          # LL

    nếu bf < -1 và key > node.right.key:
        trả về ROTATE_LEFT(node)            # RR

    nếu bf > 1 và key > node.left.key:
        node.left = ROTATE_LEFT(node.left)
        trả về ROTATE_RIGHT(node)           # LR

    nếu bf < -1 và key < node.right.key:
        node.right = ROTATE_RIGHT(node.right)
        trả về ROTATE_LEFT(node)            # RL

    trả node
```

### 12.2. Cài đặt Python hoàn chỉnh cho chèn và bỏ qua khóa trùng

Đoạn code dưới đây dùng chính sách **mỗi khóa chỉ có một nút**; nếu khóa đã có, thao tác trả `inserted=False` và không tạo nút mới.

```python
class AVLNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.height = 0


def node_height(node):
    return -1 if node is None else node.height


def update_height(node):
    node.height = 1 + max(
        node_height(node.left),
        node_height(node.right),
    )


def balance_factor(node):
    if node is None:
        return 0
    return node_height(node.left) - node_height(node.right)


def rotate_right(z):
    y = z.left
    middle = y.right

    y.right = z
    z.left = middle

    update_height(z)
    update_height(y)
    return y


def rotate_left(z):
    y = z.right
    middle = y.left

    y.left = z
    z.right = middle

    update_height(z)
    update_height(y)
    return y


def avl_insert(node, key):
    if node is None:
        return AVLNode(key), True

    if key < node.key:
        node.left, inserted = avl_insert(node.left, key)
    elif key > node.key:
        node.right, inserted = avl_insert(node.right, key)
    else:
        # Chính sách set: khóa trùng không tạo nút mới.
        return node, False

    update_height(node)
    bf = balance_factor(node)

    # LL: trái của trái.
    if bf > 1 and key < node.left.key:
        return rotate_right(node), inserted

    # RR: phải của phải.
    if bf < -1 and key > node.right.key:
        return rotate_left(node), inserted

    # LR: phải của trái.
    if bf > 1 and key > node.left.key:
        node.left = rotate_left(node.left)
        return rotate_right(node), inserted

    # RL: trái của phải.
    if bf < -1 and key < node.right.key:
        node.right = rotate_right(node.right)
        return rotate_left(node), inserted

    return node, inserted


def inorder_keys(node, output):
    if node is None:
        return
    inorder_keys(node.left, output)
    output.append(node.key)
    inorder_keys(node.right, output)


root = None
for key in (30, 20, 10, 25, 28, 27, 5, 4):
    root, inserted = avl_insert(root, key)

keys = []
inorder_keys(root, keys)
print(keys)  # [4, 5, 10, 20, 25, 27, 28, 30]
```

Khi một lời gọi con trả về, nó có thể trả **gốc cây con mới sau xoay**. Vì vậy câu lệnh gán vào `node.left` hoặc `node.right` là cần thiết để nối lại cây. Ở mức ngoài cùng, cũng phải gán lại `root` vì phép xoay có thể thay đổi gốc toàn cây.

### 12.3. Kiểm tra bất biến AVL

Một validator có thể đồng thời kiểm tra thứ tự BST, chiều cao đã lưu và hệ số cân bằng:

```python
def validate_avl(root):
    seen = set()

    def check(node, lower, upper):
        if node is None:
            return -1

        if id(node) in seen:
            raise AssertionError("Cấu trúc có chu trình hoặc nút được dùng bởi nhiều cha")
        seen.add(id(node))

        if lower is not None and not (lower < node.key):
            raise AssertionError("Vi phạm giới hạn khóa dưới")
        if upper is not None and not (node.key < upper):
            raise AssertionError("Vi phạm giới hạn khóa trên")

        left_h = check(node.left, lower, node.key)
        right_h = check(node.right, node.key, upper)

        expected_h = 1 + max(left_h, right_h)
        if node.height != expected_h:
            raise AssertionError("Chiều cao lưu trong nút bị sai")

        if abs(left_h - right_h) > 1:
            raise AssertionError("Nút vi phạm điều kiện AVL")

        return expected_h

    check(root, None, None)
    return True


assert validate_avl(root)
```

Ví dụ validator dùng `None` để biểu diễn giới hạn không tồn tại, nên không hỗ trợ `None` làm khóa. Một triển khai tổng quát có thể dùng sentinel riêng và comparator được truyền vào.

## 13. Vì sao chỉ cần phục hồi ở nút mất cân bằng thấp nhất khi chèn?

Khi chèn vào một AVL hợp lệ, chiều cao chỉ có thể tăng trên **đường từ gốc tới vị trí chèn**. Ta cập nhật chiều cao khi quay lui từ dưới lên.

Giả sử `z` là tổ tiên sâu nhất (gần vị trí chèn nhất) đầu tiên có `|BF(z)| = 2`. Sau phép xoay LL, RR, LR hoặc RL:

- BST giữ nguyên thứ tự inorder.
- Cây con gốc mới được cân bằng.
- Chiều cao cây con sau xoay trở về chiều cao của cây con `z` **trước lần chèn**.

Vì chiều cao nhánh đó không còn tăng so với trước khi chèn, các tổ tiên phía trên không bị tăng chênh lệch chiều cao bởi lần chèn này. Với **chèn AVL chuẩn**, chỉ cần phục hồi tại nút mất cân bằng thấp nhất đầu tiên rồi kết thúc việc cân bằng; vẫn phải nối gốc cây con mới về cha và bảo đảm metadata của các nút liên quan đúng.

Đây là khác biệt đáng nhớ với **xóa AVL**: sau xóa và xoay, chiều cao cây con có thể tiếp tục giảm so với trước thao tác. Vì vậy cần tiếp tục kiểm tra các tổ tiên phía trên; một lần xóa có thể cần nhiều phép xoay trên đường về gốc.

## 14. Độ phức tạp của AVL

Gọi `n` là số nút và `h` là chiều cao theo cạnh.

Nhờ bất biến AVL, `h = O(log n)` trong mọi trạng thái hợp lệ:

| Thao tác | Độ phức tạp trường hợp xấu | Giải thích |
| --- | --- | --- |
| Tìm kiếm | `O(log n)` | Đi theo một đường từ gốc xuống |
| Chèn | `O(log n)` | Tìm vị trí và cập nhật trên đường quay lui |
| Xóa | `O(log n)` | Tìm nút, xử lý BST và phục hồi cân bằng trên đường lên |
| Tìm min/max | `O(log n)` | Đi theo nhánh trái/phải |
| Duyệt toàn cây | `O(n)` | Mỗi nút được thăm một lần |
| Xoay một lần | `O(1)` | Chỉ đổi số liên kết hằng số và cập nhật chiều cao |

### 14.1. Chi phí bộ nhớ

- Cây có `n` nút: `O(n)` bộ nhớ lưu nút.
- Mỗi nút lưu thêm một trường chiều cao: `O(1)` metadata mỗi nút, tổng vẫn `O(n)`.
- Chèn đệ quy: call stack `O(h) = O(log n)`.
- Chèn lặp: có thể dùng `O(1)` biến phụ nếu nút có liên kết cha hoặc thuật toán cập nhật theo cách phù hợp; nếu phải lưu đường đi, stack phụ có thể `O(h)`.
- Duyệt DFS đệ quy: `O(h) = O(log n)` stack, không tính đầu ra.

Phép xoay có thời gian `O(1)` nhưng không có nghĩa toàn bộ thao tác chèn chỉ tốn `O(1)`: phải tìm vị trí và cập nhật các tổ tiên, tổng là `O(log n)`.

## 15. AVL và BST thường khác nhau thế nào?

| Tiêu chí | BST thường | AVL |
| --- | --- | --- |
| Bất biến thứ tự BST | Có | Có |
| Bất biến chiều cao | Không bắt buộc | `|BF(v)| ≤ 1` ở mọi nút |
| Chiều cao trường hợp xấu | `O(n)` | `O(log n)` |
| Tìm/chèn/xóa trường hợp xấu | `O(n)` | `O(log n)` |
| Metadata | Thường chỉ khóa và liên kết | Thường lưu thêm chiều cao hoặc BF |
| Cập nhật | Không cần xoay | Có thể cần xoay và cập nhật chiều cao |
| Phù hợp | Đơn giản, dữ liệu/hình dạng được kiểm soát | Cần bảo đảm tìm kiếm theo thứ tự trong trường hợp xấu |

AVL duy trì cân bằng chặt hơn một số cây tìm kiếm cân bằng khác. Điều đó thường giúp chiều cao thấp, nhưng cập nhật có thể cần phục hồi cân bằng và quản lý metadata. Red–Black Tree dùng bất biến màu khác, thường cho phép cây cao hơn một chút nhưng có quy tắc cân bằng và chi phí cập nhật riêng.

Không nên kết luận AVL luôn nhanh hơn trong mọi ứng dụng: cache locality, cấp phát nút, tần suất tìm/chèn/xóa, kích thước khóa và cách cài đặt đều ảnh hưởng thời gian thực tế.

## 16. Những lỗi thường gặp khi tính chiều cao và BF

### Lỗi 1 — Dùng hai quy ước chiều cao trong cùng một cây

Nếu `height(None) = -1`, nút lá có chiều cao 0. Nếu dùng `height(None) = 0`, lá có chiều cao 1. Chọn một quy ước và dùng xuyên suốt.

### Lỗi 2 — Đảo dấu hệ số cân bằng

Bài này dùng `BF = height(left) - height(right)`. Nếu dùng quy ước ngược, dấu LL/RR cũng đảo. Ghi rõ công thức trước khi áp dụng bảng xoay.

### Lỗi 3 — Chỉ kiểm tra BF ở gốc

AVL đòi hỏi mọi nút đều có `|BF| ≤ 1`. Cây con có thể mất cân bằng dù gốc đang có BF bằng 0.

### Lỗi 4 — Quên cập nhật chiều cao sau thay đổi liên kết

Sau khi gắn nút hoặc xoay, metadata cũ có thể làm BF sai và dẫn tới chọn phép xoay không phù hợp.

### Lỗi 5 — Cập nhật chiều cao theo thứ tự ngược sau xoay

Trong xoay trái/phải, cập nhật nút thấp trước rồi tới gốc cây con mới. Gốc mới cần đọc chiều cao mới của nút thấp.

### Lỗi 6 — Nghĩ xoay làm thay đổi thứ tự khóa

Xoay thay đổi hình dạng nhưng phải giữ thứ tự inorder. Nếu thứ tự khóa thay đổi, liên kết cây con đã được gắn sai.

### Lỗi 7 — Nhầm chiều cao với số nút

Với quy ước cạnh, đường có `h` cạnh có `h+1` nút. Khi phân tích số frame, số lời gọi có thể gần `h+1`, không phải `h`.

### Lỗi 8 — Cho rằng một lần chèn có thể làm mọi tổ tiên mất cân bằng

Chiều cao chỉ thay đổi trên đường tìm kiếm. Trong chèn AVL chuẩn, sau khi phục hồi tại nút mất cân bằng thấp nhất đầu tiên, chiều cao cây con trở lại mức trước chèn nên không cần tiếp tục xoay các tổ tiên phía trên.

### Lỗi 9 — Áp dụng quy tắc dừng của chèn cho xóa

Sau xóa, chiều cao cây con có thể tiếp tục giảm qua nhiều tầng. Phải kiểm tra và có thể phục hồi tại nhiều tổ tiên.

### Lỗi 10 — Dùng chiều cao lưu trong nút mà không xác minh

Một trường `height` bị lỗi làm mọi BF phía trên có thể sai. Validator nên tính chiều cao thật từ lá lên và so với metadata lưu.

## 17. Bài tập tự kiểm tra

**Bài 1 — Tính chiều cao.** Một nút có cây con trái cao 3 và cây con phải cao 1. Theo quy ước đếm cạnh, chiều cao nút là bao nhiêu? Hệ số cân bằng theo quy ước của bài là bao nhiêu?

**Bài 2 — Kiểm tra AVL.** Một nút có `height(left)=2`, `height(right)=0`. Nút có thỏa điều kiện AVL không? Cần chênh lệch tối đa bao nhiêu?

**Bài 3 — Tính từ lá lên.** Cho cây `A` có hai con `B, C`; `B` có con trái `D`; `D` có con trái `E`. Tính chiều cao và BF của từng nút.

**Bài 4 — Truy hồi.** Tính `N(0)` tới `N(5)` theo công thức số nút tối thiểu của AVL. Vì sao số nút tối thiểu tăng gần Fibonacci?

**Bài 5 — Nhận diện LL.** Chèn `30, 20, 10` vào BST. Nút nào mất cân bằng? BF của nó bằng bao nhiêu? Dùng phép xoay nào?

**Bài 6 — Nhận diện RR.** Chèn `10, 20, 30`. Nút nào mất cân bằng và cần xoay theo hướng nào?

**Bài 7 — Nhận diện LR.** Chèn `30, 10, 20`. Vì sao một lần xoay phải tại 30 chưa đủ? Hãy ghi thứ tự hai phép xoay.

**Bài 8 — Nhận diện RL.** Chèn `10, 30, 20`. Hãy ghi thứ tự hai phép xoay và cây sau cùng.

**Bài 9 — Cập nhật metadata.** Sau một phép xoay trái, vì sao phải cập nhật chiều cao nút cũ trước rồi mới cập nhật chiều cao gốc mới?

**Bài 10 — Độ phức tạp.** Một AVL có một triệu nút. Chiều cao tăng theo `O(n)` hay `O(log n)`? Tìm kiếm và chèn trường hợp xấu có độ phức tạp nào?

**Bài 11 — Chèn và xóa.** Vì sao sau chèn chỉ cần phục hồi ở nút mất cân bằng thấp nhất đầu tiên, còn sau xóa có thể phải tiếp tục kiểm tra nhiều tổ tiên?

**Bài 12 — Kiểm thử.** Nêu ít nhất bốn bất biến mà một validator AVL nên kiểm tra ngoài việc xác nhận inorder tăng dần.

### Gợi ý đáp án chọn lọc

- **Bài 1:** chiều cao `1 + max(3, 1) = 4`; `BF = 3 - 1 = +2`.
- **Bài 2:** không; chênh lệch là 2, trong khi AVL cho phép tối đa 1.
- **Bài 3:** `E=0`, `D=1`, `B=2`, `C=0`, `A=3`; BF lần lượt tại `D=+1`, `B=+2`, `C=0`, `A=+2` theo cấu trúc đã cho. Cây này không phải AVL.
- **Bài 4:** `N(0)=1`, `N(1)=2`, `N(2)=4`, `N(3)=7`, `N(4)=12`, `N(5)=20`.
- **Bài 5:** nút 30 có BF `+2`; xoay phải tại 30.
- **Bài 6:** nút 10 có BF `-2`; xoay trái tại 10.
- **Bài 7:** cây cao ở trái của 30 nhưng lệch phải tại 10; xoay trái tại 10, rồi xoay phải tại 30.
- **Bài 8:** xoay phải tại 30, rồi xoay trái tại 10; gốc cây con mới là 20.
- **Bài 9:** nút cũ nằm thấp hơn và quyết định chiều cao của gốc mới; cập nhật ngược thứ tự sẽ đọc metadata cũ.
- **Bài 10:** `O(log n)`; tìm kiếm và chèn trường hợp xấu đều `O(log n)`.
- **Bài 11:** sau chèn, phép xoay ở nút mất cân bằng thấp nhất khôi phục chiều cao cây con về mức trước chèn; sau xóa, chiều cao có thể tiếp tục giảm ở các tầng trên.
- **Bài 12:** kiểm tra thứ tự BST với giới hạn tổ tiên, chiều cao lưu đúng, `|BF|≤1` tại mọi nút, số nút/khóa duy nhất và liên kết không tạo chu trình hoặc nút nhiều cha.

## 18. Ghi nhớ

Cây AVL là BST giữ bất biến cân bằng tại **mọi nút**: chênh lệch chiều cao hai cây con không quá một. Bài này dùng chiều cao theo số cạnh (`height(null)=-1`, lá bằng 0) và `BF = height(left) - height(right)`, nên một nút hợp lệ có BF thuộc `{-1, 0, +1}`. Điều kiện cân bằng dẫn tới truy hồi số nút tối thiểu gần Fibonacci và bảo đảm chiều cao `O(log n)`. Khi chèn hoặc xóa làm BF vượt giới hạn, các phép xoay LL, RR, LR và RL phục hồi hình dạng mà vẫn giữ thứ tự BST; sau xoay phải cập nhật chiều cao nút thấp trước rồi mới cập nhật gốc cây con mới. Nhờ đó tìm kiếm, chèn và xóa AVL có thời gian `O(log n)` trong trường hợp xấu, đổi lại phải lưu metadata và duy trì bất biến sau mỗi cập nhật.
