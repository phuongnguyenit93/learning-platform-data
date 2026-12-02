# Các bước zig, zig-zig và zig-zag

**Splay tree** là một cây tìm kiếm nhị phân tự điều chỉnh. Sau khi truy cập một nút, cây thực hiện các phép quay để đưa nút đó lên **gốc**. Những phép quay được tổ chức thành ba trường hợp: **zig**, **zig-zig** và **zig-zag**. Chúng giúp nút vừa được dùng trở nên dễ truy cập hơn trong những thao tác tiếp theo.

Khác với AVL tree hay Red-Black tree, splay tree không cố giữ chiều cao cân bằng sau mỗi thao tác bằng một điều kiện cục bộ cố định. Thay vào đó, nó điều chỉnh hình dạng cây theo **lịch sử truy cập**. Nhờ phân tích khấu hao (*amortized analysis*), một chuỗi thao tác có chi phí trung bình khấu hao O(log n) mỗi thao tác, dù một lần riêng lẻ vẫn có thể tốn O(n).

Bài này tập trung vào ba bước splay. Ta sẽ xác định nút cần đưa lên gốc, cha và ông của nó; nhận diện bốn hướng trái/phải; thực hiện đúng thứ tự phép quay; và kiểm tra bất biến BST sau mỗi lần xoay.

Sau bài học, bạn có thể:

1. Xác định `x`, `p` (parent) và `g` (grandparent) trong một bước splay.
2. Phân biệt zig, zig-zig và zig-zag theo vị trí trái/phải.
3. Thực hiện đúng phép quay đơn hoặc kép và cập nhật liên kết cha–con.
4. Giải thích vì sao zig-zig và zig-zag có thứ tự phép quay khác nhau.
5. Viết vòng lặp splay và kiểm tra rằng nút đích trở thành gốc.
6. Phân biệt bảo đảm khấu hao O(log n) với trường hợp xấu O(n) của một thao tác.

## 1. Splay tree và mục tiêu của thao tác splay

Splay tree vẫn là **BST**: với mỗi nút v, mọi khóa ở cây con trái nhỏ hơn `v.key`, mọi khóa ở cây con phải lớn hơn `v.key` (bài này giả định khóa phân biệt). Điểm khác biệt là sau khi tìm, chèn hoặc trong một số biến thể xóa, ta gọi thao tác **splay(x)** để đưa nút x lên gốc.

Ví dụ một BST:

~~~text
             50
           /    \
         30      80
        /  \    /
      20   40  70
~~~

Nếu vừa truy cập khóa 20, splay tree sẽ thực hiện một hoặc nhiều phép quay để đưa 20 lên gốc. Các khóa vẫn phải giữ thứ tự inorder:

~~~text
20, 30, 40, 50, 70, 80
~~~

Hình dạng cây thay đổi, nhưng thứ tự BST không đổi. Vì vậy, mọi phép quay phải bảo toàn quan hệ thứ tự giữa các khóa.

### Splay không phải phép cân bằng chiều cao tức thời

- **AVL tree:** duy trì chênh lệch chiều cao hai cây con tại mỗi nút trong giới hạn quy định.
- **Red-Black tree:** duy trì các bất biến màu và đường đen để giới hạn chiều cao.
- **Splay tree:** không yêu cầu cây phải cân bằng sau từng thao tác; nó đưa nút vừa truy cập lên gốc bằng các phép quay.

Một nút được truy cập thường xuyên có xu hướng nằm gần gốc sau những lần splay. Tuy nhiên, cây có thể tạm thời rất lệch. Bảo đảm hiệu năng của splay tree là **khấu hao trên một chuỗi thao tác**, không phải cận O(log n) cho mọi lần riêng lẻ.

## 2. Ba nút cần xác định: x, p và g

Trong mỗi vòng lặp splay, ta xét:

- `x`: nút đang được đưa lên gốc.
- `p`: cha trực tiếp của x (`x.parent`).
- `g`: ông của x, tức cha của p (`p.parent`).

Ta phân loại theo tình trạng của p và g:

1. Nếu `p` không tồn tại, x đã là gốc — kết thúc.
2. Nếu p tồn tại nhưng `g` không tồn tại, dùng **zig**.
3. Nếu cả p và g tồn tại, dùng **zig-zig** hoặc **zig-zag** tùy hướng của x so với p và p so với g.

Sơ đồ:

~~~text
Nếu x là gốc:
    x
    └── kết thúc

Nếu p là gốc:
    p
   /
  x
    └── zig

Nếu có đủ ba nút:
       g
      /
     p
    /
   x
    └── zig-zig (LL)
~~~

Khi đọc hình, hãy nhìn **hai quan hệ liên tiếp**:

- x nằm bên trái hay phải của p?
- p nằm bên trái hay phải của g?

Hai quan hệ cùng hướng tạo zig-zig; hai quan hệ ngược hướng tạo zig-zag.

## 3. Ôn hai phép quay cơ bản

Zig, zig-zig và zig-zag đều được xây từ hai phép quay BST: **quay phải** và **quay trái**.

### Quay phải tại nút y

Điều kiện: y có con trái x. Sau quay, x lên vị trí của y; y trở thành con phải của x; cây con phải trước đó của x chuyển thành cây con trái của y.

~~~text
Trước:                    Sau rotate_right(y):

        y                         x
       / \                       / \
      x   C                     A   y
     / \                           / \
    A   B                         B   C
~~~

Các liên kết cần cập nhật:

1. `x = y.left`.
2. `y.left = x.right`.
3. Nếu B tồn tại, `B.parent = y`.
4. Nối x vào vị trí cũ của y (cập nhật gốc hoặc liên kết của cha cũ).
5. `x.right = y`.
6. `y.parent = x`.

### Quay trái tại nút x

Đây là phép đối xứng: x có con phải y; y lên vị trí x, x trở thành con trái của y, và cây con trái trước đó của y chuyển thành cây con phải của x.

~~~text
Trước:                    Sau rotate_left(x):

      x                           y
     / \                         / \
    A   y                       x   C
       / \                     / \
      B   C                   A   B
~~~

Các liên kết cần cập nhật tương tự theo hướng ngược lại.

### Vì sao phép quay bảo toàn thứ tự BST?

Với quay phải:

- Trước quay: mọi khóa trong A nhỏ hơn x; mọi khóa trong B nằm giữa x và y; mọi khóa trong C lớn hơn y.
- Sau quay: A vẫn nằm trái x; B nằm phải x nhưng trái y; C vẫn nằm phải y.

Do đó thứ tự inorder vẫn là:

\[
A,\ x,\ B,\ y,\ C.
\]

Quay trái là lập luận đối xứng. Vì splay chỉ gồm các phép quay BST hợp lệ, nó giữ nguyên tập khóa và thứ tự tìm kiếm.

## 4. Zig: cha của x chính là gốc

**Zig** xảy ra khi x có cha p và p không có cha (`g == null`). Chỉ cần một phép quay đơn để đưa x lên gốc.

### Zig phải: x là con trái của p

~~~text
Trước:                 Sau:

       p                  x
      / \                  \
     x   C                  p
      \                    / \
       B                  B   C
~~~

Thực hiện `rotate_right(p)`. Nút x trở thành gốc, p trở thành con phải của x. Cây con B chuyển sang con trái của p.

### Zig trái: x là con phải của p

~~~text
Trước:                 Sau:

    p                      x
   / \                    /
  A   x                  p
     / \                / \
    B   C              A   B
~~~

Thực hiện `rotate_left(p)`. Nút x trở thành gốc, p trở thành con trái của x.

**Ghi nhớ:** zig là trường hợp cuối cùng của quá trình splay khi x chỉ còn cách gốc một cạnh. Mỗi bước zig dùng **một phép quay đơn**.

## 5. Zig-zig: x và p nằm cùng phía của g

**Zig-zig** xảy ra khi x và p cùng nằm bên trái hoặc cùng nằm bên phải:

- **LL:** x là con trái của p, p là con trái của g.
- **RR:** x là con phải của p, p là con phải của g.

Trong cả hai trường hợp, ta quay **g trước**, sau đó quay **p**. Đây là hai phép quay cùng chiều.

### Trường hợp LL (left-left)

~~~text
Trước:

          g
         / \
        p   D
       / \
      x   C
     / \
    A   B

Bước 1: rotate_right(g)

          p
         / \
        x   g
       / \ / \
      A  B C  D

Bước 2: rotate_right(p)

          x
         / \
        A   p
           / \
          B   g
             / \
            C   D
~~~

Sau hai phép quay, x lên cao hai mức. Thứ tự inorder trước và sau đều là:

\[
A,\ x,\ B,\ p,\ C,\ g,\ D.
\]

### Trường hợp RR (right-right)

Đây là hình đối xứng của LL:

~~~text
Trước:

    g
   / \
  A   p
     / \
    B   x
       / \
      C   D

Bước 1: rotate_left(g)

       p
      / \
     g   x
    / \ / \
   A  B C  D

Bước 2: rotate_left(p)

          x
         / \
        p   D
       / \
      g   C
     / \
    A   B
~~~

Sau hai phép quay, x trở thành gốc của đoạn cây đang xét.

### Vì sao quay g trước p?

Nếu chỉ quay p trước, nút x sẽ lên gần gốc nhưng cấu trúc có thể biến thành trường hợp zig-zag và chưa tận dụng được việc hai cạnh cùng hướng. Zig-zig quay g trước giúp đưa p lên vị trí cao hơn, sau đó quay p để đưa x lên thêm một mức. Hai phép quay cùng chiều đưa x lên **hai mức**.

## 6. Zig-zag: x và p nằm khác phía của g

**Zig-zag** xảy ra khi x và p nằm khác phía:

- **LR:** p là con trái của g, x là con phải của p.
- **RL:** p là con phải của g, x là con trái của p.

Trong trường hợp này, ta quay **p trước**, sau đó quay **g**. Hai phép quay ngược chiều nhau.

### Trường hợp LR (left-right)

~~~text
Trước:

          g
         / \
        p   D
       / \
      A   x
         / \
        B   C

Bước 1: rotate_left(p)

          g
         / \
        x   D
       / \
      p   C
     / \
    A   B

Bước 2: rotate_right(g)

          x
         / \
        p   g
       / \ / \
      A  B C  D
~~~

### Trường hợp RL (right-left)

Đây là hình đối xứng:

~~~text
Trước:

    g
   / \
  A   p
     / \
    x   D
   / \
  B   C

Bước 1: rotate_right(p)

    g
   / \
  A   x
     / \
    B   p
       / \
      C   D

Bước 2: rotate_left(g)

          x
         / \
        g   p
       / \ / \
      A  B C  D
~~~

### Vì sao zig-zag quay p trước?

Ở LR, x nằm phải của p nên quay trái tại p đưa x lên trên p. Sau đó x nằm ở vị trí con trái của g, vì thế quay phải tại g đưa x lên gốc đoạn cây. RL làm tương tự theo hướng ngược lại.

**Ghi nhớ:** zig-zag là hai phép quay ngược chiều: **quay p trước, rồi quay g**. Sau hai phép quay, x lên hai mức và thứ tự inorder vẫn được bảo toàn.

## 7. Bảng nhận diện nhanh ba trường hợp

| Vị trí của x so với p | Vị trí của p so với g | Trường hợp | Thứ tự phép quay |
| --- | --- | --- | --- |
| p là gốc | — | **Zig** | Quay p theo hướng đưa x lên |
| Trái | Trái | **Zig-zig (LL)** | Quay phải tại g, rồi phải tại p |
| Phải | Phải | **Zig-zig (RR)** | Quay trái tại g, rồi trái tại p |
| Phải | Trái | **Zig-zag (LR)** | Quay trái tại p, rồi phải tại g |
| Trái | Phải | **Zig-zag (RL)** | Quay phải tại p, rồi trái tại g |

Mẹo nhớ:

- **Cùng phía → cùng chiều → zig-zig.**
- **Khác phía → đổi chiều → zig-zag.**
- **Chỉ còn cha là gốc → một zig.**

Đừng quyết định dựa vào nhãn khóa lớn/nhỏ của x một cách riêng lẻ. Hãy nhìn **quan hệ liên kết trái/phải thực tế** giữa x, p và g.

## 8. Vòng lặp splay tổng quát

Với một nút x đã có trong cây, ta lặp cho tới khi x trở thành root:

~~~text
splay(x):
    while x.parent != null:
        p = x.parent
        g = p.parent

        nếu g == null:
            nếu x là con trái của p:
                rotate_right(p)       // zig
            ngược lại:
                rotate_left(p)        // zig

        ngược lại nếu x và p cùng phía trái:
            rotate_right(g)           // zig-zig LL
            rotate_right(p)

        ngược lại nếu x và p cùng phía phải:
            rotate_left(g)            // zig-zig RR
            rotate_left(p)

        ngược lại nếu x là con phải của p:
            rotate_left(p)            // zig-zag LR
            rotate_right(g)

        ngược lại:
            rotate_right(p)           // zig-zag RL
            rotate_left(g)

    return x
~~~

Sau mỗi vòng, x tiến gần gốc: zig đưa x lên một mức; zig-zig và zig-zag đưa x lên hai mức. Khi `x.parent == null`, x chính là root mới.

### Một lưu ý khi cập nhật gốc

Mỗi phép quay phải thay nút gốc của **đoạn cây con** bằng nút mới. Nếu nút bị quay trước đó là root toàn cây, phải cập nhật biến root của cấu trúc. Nếu nó có cha cao hơn, phải nối nút mới vào đúng trường left/right của cha đó. Đây là lý do hàm `rotate_left` và `rotate_right` thường là phương thức của lớp cây, thay vì chỉ sửa hai con trỏ cục bộ.

## 9. Cài đặt Python với parent pointer

Đoạn mã dưới đây minh họa splay tree dùng nút có `parent`, `left` và `right`. Hai hàm quay cập nhật đồng thời:

- Liên kết con của nút bị quay.
- `parent` của cây con trung gian.
- Liên kết từ cha cũ tới nút mới.
- `root` nếu phép quay diễn ra tại gốc.

~~~python
from dataclasses import dataclass
from typing import Optional


@dataclass
class Node:
    key: int
    left: Optional["Node"] = None
    right: Optional["Node"] = None
    parent: Optional["Node"] = None


class SplayTree:
    def __init__(self):
        self.root: Optional[Node] = None

    def _rotate_left(self, x: Node) -> None:
        y = x.right
        if y is None:
            raise ValueError("rotate_left cần con phải")

        # Cây con trái của y chuyển thành cây con phải của x.
        x.right = y.left
        if y.left is not None:
            y.left.parent = x

        # Nối y vào vị trí cũ của x.
        y.parent = x.parent
        if x.parent is None:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        # Đưa x xuống làm con trái của y.
        y.left = x
        x.parent = y

    def _rotate_right(self, x: Node) -> None:
        y = x.left
        if y is None:
            raise ValueError("rotate_right cần con trái")

        # Cây con phải của y chuyển thành cây con trái của x.
        x.left = y.right
        if y.right is not None:
            y.right.parent = x

        # Nối y vào vị trí cũ của x.
        y.parent = x.parent
        if x.parent is None:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        # Đưa x xuống làm con phải của y.
        y.right = x
        x.parent = y

    def _splay(self, x: Node) -> None:
        while x.parent is not None:
            p = x.parent
            g = p.parent

            if g is None:
                # Zig: p là gốc.
                if x is p.left:
                    self._rotate_right(p)
                else:
                    self._rotate_left(p)

            elif x is p.left and p is g.left:
                # Zig-zig LL.
                self._rotate_right(g)
                self._rotate_right(p)

            elif x is p.right and p is g.right:
                # Zig-zig RR.
                self._rotate_left(g)
                self._rotate_left(p)

            elif x is p.right and p is g.left:
                # Zig-zag LR.
                self._rotate_left(p)
                self._rotate_right(g)

            else:
                # Zig-zag RL: x là con trái của p, p là con phải của g.
                self._rotate_right(p)
                self._rotate_left(g)

    def insert(self, key: int) -> Node:
        if self.root is None:
            self.root = Node(key)
            return self.root

        current = self.root
        while True:
            if key == current.key:
                self._splay(current)
                return current
            if key < current.key:
                if current.left is None:
                    current.left = Node(key, parent=current)
                    inserted = current.left
                    break
                current = current.left
            else:
                if current.right is None:
                    current.right = Node(key, parent=current)
                    inserted = current.right
                    break
                current = current.right

        self._splay(inserted)
        return inserted

    def search(self, key: int) -> Optional[Node]:
        current = self.root
        last = None

        while current is not None:
            last = current
            if key == current.key:
                self._splay(current)
                return current
            if key < current.key:
                current = current.left
            else:
                current = current.right

        # Tìm thất bại: splay nút cuối cùng đã đi qua.
        if last is not None:
            self._splay(last)
        return None

    def inorder(self):
        result = []
        stack = []
        current = self.root
        while current is not None or stack:
            while current is not None:
                stack.append(current)
                current = current.left
            current = stack.pop()
            result.append(current.key)
            current = current.right
        return result


tree = SplayTree()
for key in [100, 50, 150, 25, 75, 60, 80]:
    tree.insert(key)

print(tree.inorder())
# [25, 50, 60, 75, 80, 100, 150]

found = tree.search(60)
print(found.key if found else None)
# 60
print(tree.root.key)
# 60
print(tree.inorder())
# [25, 50, 60, 75, 80, 100, 150]
~~~

Trong ví dụ, `search(60)` đưa nút 60 lên root. Dãy inorder trước và sau vẫn giống nhau, cho thấy các phép quay thay đổi hình dạng nhưng không thay đổi thứ tự BST.

**Quy ước khi tìm thất bại:** ví dụ splay nút cuối cùng đã được thăm. Đây là lựa chọn phổ biến giúp đưa vị trí gần nơi khóa sẽ được chèn lên gốc. Một số API hoặc biến thể có thể chọn quy tắc khác; điều quan trọng là phải định nghĩa nhất quán.

## 10. Theo dõi một lần splay bằng tay

Ta dùng cây sau và splay khóa 25:

~~~text
Trước:

              100
             /
            50
           /  \
         25    75
           \
            40
~~~

Nút 25 là con trái của 50; 50 là con trái của 100. Đây là **LL**, tức zig-zig. Thực hiện quay phải tại 100, rồi quay phải tại 50:

~~~text
Bước 1 — rotate_right(100):

          50
         /  \
       25    100
         \   /
         40 75

Bước 2 — rotate_right(50):

        25
          \
           50
          /  \
         40  100
             /
            75
~~~

Nút 25 đã trở thành gốc. Ta kiểm tra thứ tự inorder trước và sau:

~~~text
Trước: 25, 40, 50, 75, 100
Sau:   25, 40, 50, 75, 100
~~~

Ví dụ này minh họa một quy tắc quan trọng: sau khi quay tại g, các liên kết của p đã thay đổi, nhưng **p vẫn là cha của x** trong trường hợp LL. Vì thế phép quay thứ hai có thể tiếp tục thực hiện tại p.

### Theo dõi zig-zag

Xét cây LR:

~~~text
          100
         /
        50
          \
           75
          /  \
         60   80
~~~

Splay 75:

1. `x=75`, `p=50`, `g=100`. x nằm phải của p, p nằm trái của g → LR.
2. Quay trái tại 50. Khi đó 75 lên trên 50 và trở thành con trái của 100.
3. Quay phải tại 100. Khi đó 75 lên gốc đoạn cây.

~~~text
Sau hai phép quay:

          75
         /  \
        50  100
          \ /
          60 80
~~~

Thứ tự inorder vẫn là `50, 60, 75, 80, 100`. Nếu sơ đồ con trung gian khó theo dõi, hãy ghi riêng bốn cây con theo thứ tự inorder là A, B, C, D; sau mọi phép quay, thứ tự các khối này và các khóa gốc phải không đổi.

## 11. Bất biến cần kiểm tra sau mỗi phép quay

Một lần quay chỉ thay đổi một vùng nhỏ của cây. Khi cài đặt bằng con trỏ, lỗi thường không nằm ở công thức zig-zig/zig-zag mà ở việc **quên nối lại một liên kết**. Sau mỗi phép quay, hãy kiểm tra:

| Bất biến | Điều kiện |
| --- | --- |
| Gốc | Nếu root tồn tại thì `root.parent == null` |
| Hai chiều cha–con | Nếu `v.left == c` thì `c.parent == v`; tương tự với right |
| Một cha | Mỗi nút khác root chỉ được một liên kết cha trỏ tới |
| Cây con trung gian | B được chuyển sang đúng phía đối diện của nút bị hạ xuống |
| BST order | Mọi khóa trái < khóa nút < mọi khóa phải, xét toàn bộ cây con |
| Tập nút | Không nút nào bị rơi khỏi cây hoặc xuất hiện hai lần sau phép quay |
| Mục tiêu splay | Sau khi kết thúc vòng lặp, `x is root` |

### Checklist cho rotate-left

Giả sử quay trái tại x với y = x.right:

1. Lưu B = y.left trước khi ghi đè.
2. Đưa B sang `x.right`.
3. Nếu B tồn tại, đặt `B.parent = x`.
4. Đưa y vào đúng vị trí cũ của x ở cha cũ, hoặc cập nhật root.
5. Đặt `y.left = x`.
6. Đặt `x.parent = y`.

Rotate-right là phép đối xứng. **Không được bỏ bước 4**: nếu quên nối y với cha cũ, phần cây phía trên có thể mất liên kết tới vùng vừa quay.

### Kiểm tra thứ tự inorder

Với BST có khóa phân biệt, inorder phải là dãy tăng nghiêm ngặt. Một phép quay hợp lệ phải giữ nguyên dãy đó. Trong mã kiểm thử, có thể lưu dãy inorder trước và sau từng phép quay rồi so sánh:

~~~python
before = tree.inorder()
tree._rotate_left(node_with_right_child)
after = tree.inorder()
assert after == before
~~~

Đây là một kiểm tra hữu ích cho phép quay đơn, nhưng vẫn nên xác minh `parent` và khả năng đi tới mọi nút từ root. Một cây có inorder đúng vẫn có thể có liên kết parent sai hoặc một nhánh bị tách khỏi root.

## 12. Độ phức tạp: một lần có thể O(n), chuỗi thao tác khấu hao O(log n)

Gọi n là số nút và h là chiều cao hiện tại của cây.

| Thành phần | Chi phí |
| --- | --- |
| Một phép quay trái/phải | O(1) |
| Một vòng zig | 1 phép quay |
| Một vòng zig-zig | 2 phép quay |
| Một vòng zig-zag | 2 phép quay |
| Splay x từ độ sâu d | O(d), tối đa O(h) |
| Tìm kiếm BST trước khi splay | O(h) |
| Một thao tác tìm rồi splay, trường hợp xấu riêng lẻ | O(h), có thể O(n) |
| Chi phí khấu hao của thao tác chuẩn trên splay tree | O(log n) mỗi thao tác trong một chuỗi |

Nếu cây đang là một đường dài, một lần splay có thể phải thực hiện tuyến tính số phép quay. Vì vậy không được phát biểu rằng **mỗi thao tác splay luôn O(log n) worst-case**.

### Trực giác về phân tích khấu hao

Splay tree dùng một đại lượng thế năng (*potential*) đo mức độ “nặng” của cây con ở từng nút. Khi một nút sâu được đưa lên gốc, thao tác hiện tại có thể tốn nhiều phép quay, nhưng hình dạng mới thường làm cho những lần truy cập tiếp theo rẻ hơn. Phân tích thế năng cho thấy tổng chi phí thực tế của một chuỗi thao tác bị chặn bởi tổng chi phí khấu hao cộng phần thế năng ban đầu.

Một dạng chứng minh chuẩn gán trọng số dương cho các nút. Gọi `s(v)` là tổng trọng số của tất cả nút trong cây con gốc v; hạng của v là logarit của tổng trọng số ấy, và thế năng toàn cây là:

\[
r(v)=\log_2(s(v)),
\qquad
\Phi(T)=\sum_{v\in T}r(v).
\]

Với trọng số bằng nhau và n nút, phân tích access lemma cho cận khấu hao O(log n) cho một lần splay. Phần chứng minh đầy đủ dùng bất đẳng thức logarit trên các cây con sau quay; điều cần nhớ ở mức này là **chi phí cao của một lần không thể được nhân đơn giản với số lần truy cập để kết luận tổng chi phí**.

Nếu thực hiện m thao tác trên một cây có tối đa n nút, kết quả chuẩn là tổng thời gian O((m+n) log n) theo cách tính có tính đến thế năng ban đầu; khi n được xem là cố định, chi phí khấu hao trung bình là O(log n) mỗi thao tác.

### So sánh với cây cân bằng nghiêm ngặt

| Cấu trúc | Một lần tìm kiếm worst-case | Chuỗi thao tác | Điều chỉnh cấu trúc |
| --- | --- | --- | --- |
| BST thường | O(n) nếu lệch | Không có bảo đảm cân bằng | Không tự điều chỉnh |
| AVL | O(log n) | O(log n) mỗi thao tác | Duy trì cân bằng chiều cao |
| Red-Black | O(log n) | O(log n) mỗi thao tác | Duy trì bất biến màu |
| Splay tree | O(n) cho một thao tác riêng lẻ | O(log n) khấu hao mỗi thao tác | Splay nút vừa truy cập lên gốc |

Splay tree hữu ích khi truy cập có tính **cục bộ theo thời gian** hoặc một nhóm khóa được dùng lặp lại. Nếu hệ thống cần cận worst-case chặt cho từng truy vấn, AVL hoặc Red-Black tree có thể phù hợp hơn.

## 13. Splay sau thao tác tìm và chèn

Ba bước zig, zig-zig và zig-zag được gọi trong một vòng splay. Chúng không tự quyết định khi nào ứng dụng cần splay; chính thao tác ở mức API chọn nút đích.

### Tìm thành công

Khi tìm thấy khóa k tại nút x:

1. Trả kết quả tìm thấy theo API.
2. Gọi `splay(x)`.
3. x trở thành root.

Những lần tìm cùng khóa hoặc các khóa gần đó có thể đi qua đường ngắn hơn sau khi cây tự điều chỉnh.

### Tìm thất bại

Nếu không có khóa k, quá trình tìm kết thúc tại một liên kết null. Một quy ước phổ biến là splay **nút cuối cùng đã thăm** lên gốc. Nút đó là điểm gần nhất mà quá trình tìm đi tới trước khi biết k không tồn tại.

Ví dụ tìm 65 trong cây:

~~~text
          50
         /  \
       30    80
             /
            70
~~~

Đường tìm: 50 → 80 → 70 → đi trái gặp null. Nút cuối đã thăm là 70; theo quy ước này, splay 70 lên gốc. Kết quả vẫn là “không tìm thấy 65”.

### Chèn

Một cách chèn đơn giản:

1. Chèn nút mới như BST thông thường.
2. Nếu khóa trùng, áp dụng chính sách khóa trùng của cấu trúc (ví dụ không tạo nút mới).
3. Splay nút mới hoặc nút đã có lên gốc.

Trong ví dụ Python ở phần 9, khóa trùng không tạo nút mới nhưng nút hiện có được splay lên root. Đây là một chính sách cụ thể, không phải quy tắc duy nhất của mọi API.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nhầm zig-zig với zig-zag | Quay sai thứ tự, tạo cấu trúc sai hoặc không đưa x lên đúng mức | Xác định hai quan hệ x–p và p–g trước |
| Zig-zig quay p trước g | Không thực hiện đúng bước cùng chiều chuẩn | Quay g trước, rồi p |
| Zig-zag quay g trước p | Không thực hiện đúng bước đổi chiều chuẩn | Quay p trước, rồi g |
| Chỉ quay một lần trong zig-zig/zig-zag | x chưa được đưa lên đủ hai mức | Thực hiện đủ hai phép quay |
| Quên cập nhật root | Cây vẫn giữ root cũ dù phép quay đã diễn ra | Rotate phải cập nhật root nếu nút bị quay là gốc |
| Quên parent của cây con trung gian B | Hai chiều liên kết mâu thuẫn | Cập nhật B.parent khi chuyển B |
| Quên nối nút mới vào cha cũ | Một phần cây bị tách khỏi root | Thay liên kết parent.left/right hoặc root |
| Dùng khóa để nhận diện con trái/phải | Comparator/khóa trùng có thể gây nhầm | Dùng quan hệ tham chiếu `x is p.left` |
| Nghĩ splay tree luôn cân bằng | Dự đoán sai worst-case của một thao tác | Phân biệt cận worst-case và amortized |
| Cho rằng phép quay làm đổi inorder | Lo lắng hoặc kiểm tra sai cấu trúc | So sánh dãy inorder trước/sau |

## 15. Bài tập tự kiểm tra

### Bài 1 — Nhận diện zig

Cho `p` là gốc, `x` là con phải của p. Cần thực hiện phép quay nào để đưa x lên gốc?

**Đáp án:** Một bước **zig trái**: quay trái tại p (`rotate_left(p)`).

### Bài 2 — Nhận diện LL

`x` là con trái của p, p là con trái của g. Đây là trường hợp nào và thứ tự quay ra sao?

**Đáp án:** **Zig-zig LL**. Quay phải tại g trước, rồi quay phải tại p.

### Bài 3 — Nhận diện RR

`x` là con phải của p, p là con phải của g. Đây là trường hợp nào?

**Đáp án:** **Zig-zig RR**. Quay trái tại g, sau đó quay trái tại p.

### Bài 4 — Nhận diện LR

`p` là con trái của g, còn x là con phải của p. Đây là trường hợp nào?

**Đáp án:** **Zig-zag LR**. Quay trái tại p trước, rồi quay phải tại g.

### Bài 5 — Nhận diện RL

`p` là con phải của g, x là con trái của p. Cần làm gì?

**Đáp án:** **Zig-zag RL**. Quay phải tại p trước, rồi quay trái tại g.

### Bài 6 — Phân biệt hai thứ tự quay

Vì sao zig-zig quay g trước p, còn zig-zag quay p trước g?

**Đáp án:** Khi hai cạnh cùng hướng, quay g trước tạo vị trí để phép quay cùng chiều thứ hai đưa x lên tiếp. Khi hai cạnh khác hướng, cần quay p để đưa x lên trên p và đổi thành quan hệ một cạnh với g; sau đó quay g đưa x lên gốc đoạn cây.

### Bài 7 — Xác định nút cuối khi tìm thất bại

BST có root 40, con phải 70, con trái của 70 là 60. Tìm khóa 65 và dùng quy ước splay nút cuối đã thăm. Nút nào được splay?

**Đáp án:** Đường tìm là 40 → 70 → 60 → đi phải gặp null. Nút cuối đã thăm là **60**, nên splay 60.

### Bài 8 — Kiểm tra thứ tự inorder

Trước splay, inorder của cây là `[10, 20, 30, 40, 50]`. Sau một chuỗi phép quay hợp lệ, inorder phải là gì?

**Đáp án:** Vẫn là `[10, 20, 30, 40, 50]`. Phép quay bảo toàn thứ tự BST; chỉ hình dạng cây thay đổi.

### Bài 9 — Đếm phép quay

Một lần splay có hai vòng zig-zig và một vòng zig cuối cùng. Tổng số phép quay là bao nhiêu?

**Đáp án:** Mỗi zig-zig dùng 2 phép quay, nên hai vòng dùng 4; zig cuối dùng 1. Tổng cộng **5 phép quay**.

### Bài 10 — Root và parent pointer

Sau một phép quay phải tại root g, nút mới lên gốc là p. Các trường parent nào cần đúng?

**Đáp án:** `root = p`, `p.parent = null`; nút g trở thành con phải của p nên `g.parent = p`; cây con trung gian B (nếu có) trở thành con trái của g và phải có `B.parent = g`.

### Bài 11 — Worst-case và amortized

Một lần tìm trong splay tree có thể mất O(n) không? Vậy tại sao tài liệu vẫn nói O(log n) mỗi thao tác?

**Đáp án:** Có. Một cây hiện tại có thể lệch và một lần truy cập phải đi qua O(n) nút. O(log n) là **chi phí khấu hao trên chuỗi thao tác**, vì các lần splay thay đổi hình dạng cây và chi phí cao hiện tại được bù bởi thế năng giảm/chi phí tương lai thấp hơn.

### Bài 12 — Chọn loại cây

Một hệ thống cần từng truy vấn có giới hạn worst-case O(log n), kể cả khi chuỗi khóa truy cập bất lợi. Splay tree có đáp ứng trực tiếp yêu cầu này không?

**Đáp án:** Không. Splay tree chỉ bảo đảm O(log n) khấu hao, một thao tác có thể O(n). Có thể cân nhắc AVL hoặc Red-Black tree nếu cần cận worst-case O(log n) cho từng thao tác.

---

**Ghi nhớ:** Splay đưa nút x lên gốc bằng cách xét cha p và ông g. Nếu p là gốc, dùng **zig** (một phép quay). Nếu x và p cùng phía của g, dùng **zig-zig**: quay **g trước rồi p**, cùng chiều. Nếu x và p khác phía, dùng **zig-zag**: quay **p trước rồi g**, ngược chiều. Mọi phép quay phải cập nhật liên kết cha–con và root, đồng thời bảo toàn thứ tự inorder của BST. Một lần splay có thể O(n), nhưng chuỗi thao tác có chi phí **O(log n) khấu hao mỗi thao tác**.
