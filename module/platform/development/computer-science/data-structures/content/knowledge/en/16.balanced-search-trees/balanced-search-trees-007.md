# Khôi phục bất biến đỏ–đen sau khi chèn

**Cây đỏ–đen** (*red–black tree*) là một cây tìm kiếm nhị phân tự cân bằng. Mỗi nút mang một màu **đỏ** hoặc **đen**; các quy tắc màu giới hạn chiều cao của cây, nhờ đó tìm kiếm, chèn và xóa có chi phí **O(log n)** trong trường hợp xấu nhất. Khi chèn một khóa mới, ta vẫn đặt nó theo quy tắc BST, sau đó khôi phục các bất biến màu bằng **đổi màu (recoloring)** và **phép quay (rotation)**.

Bài thuộc chương **Cây tìm kiếm cân bằng** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trọng tâm là hiểu các bất biến đỏ–đen, lý do nút mới được tô đỏ, nhận diện **cha – ông – chú**, phân biệt ba trường hợp sửa lỗi và các trường hợp đối xứng, rồi cài đặt thuật toán bằng stack của con trỏ cha thay vì đệ quy. Ta cũng chứng minh chiều cao O(log n), phân tích số phép quay và kiểm thử các chuỗi chèn thường gây lỗi.

## 1. Vì sao cần cây đỏ–đen?

BST thông thường lưu khóa theo quy tắc:

- Khóa trong cây con trái nhỏ hơn khóa nút.
- Khóa trong cây con phải lớn hơn khóa nút.
- Hai cây con cũng phải là BST.

Nếu chèn khóa theo thứ tự tăng dần vào BST thường, cây có thể lệch thành một dây:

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

Khi đó chiều cao **h = n**. Tìm kiếm một khóa ở cuối dây có thể cần O(n) bước, giống tìm trong danh sách liên kết.

Cây đỏ–đen bổ sung các quy tắc màu để bảo đảm đường từ gốc tới lá không thể quá dài so với các đường khác. Nó không nhất thiết cân bằng hoàn hảo như cây AVL, nhưng giữ chiều cao trong **O(log n)** mà chỉ cần số phép quay nhỏ khi chèn.

## 2. Năm bất biến đỏ–đen

Một cây đỏ–đen là BST đồng thời thỏa năm tính chất:

1. Mỗi nút là **đỏ** hoặc **đen**.
2. **Gốc luôn đen.**
3. Mọi lá NIL (nút lá giả/thiếu con) đều **đen**.
4. Nếu một nút đỏ thì **các con của nó phải đen**. Nói cách khác, không có hai nút đỏ liên tiếp trên một đường đi.
5. Với mỗi nút, mọi đường đi từ nút đó tới một lá NIL hậu duệ đều có **cùng số nút đen**.

Tính chất 5 thường được gọi là **black-height** (*chiều cao đen*). Trong bài này, khi đếm trên đường từ một nút tới NIL, ta xét số nút đen thật nằm sau nút đó; NIL cũng đen và được tính nhất quán ở mọi đường.

Ví dụ:

~~~text
                  8(B)
                /      \
              4(R)     12(R)
             /   \     /   \
           2(B) 6(B) 10(B) 14(B)

Các nút NIL bên dưới những nút lá đều màu đen.
Không có cạnh nối hai nút đỏ.
Mỗi đường từ gốc đến NIL có cùng số nút đen.
~~~

Ký hiệu **B** là black/đen, **R** là red/đỏ. Nút NIL không phải khóa dữ liệu; nó biểu diễn vị trí con rỗng để các quy tắc màu được phát biểu thống nhất.

**Lưu ý:** ngoài năm tính chất màu, cây vẫn phải giữ **bất biến thứ tự BST**. Recoloring và rotation không được làm mất thứ tự khóa.

## 3. Vì sao chèn nút mới màu đỏ?

Khi chèn khóa k, ta tìm vị trí như BST bình thường và gắn một nút mới vào vị trí NIL. Hai con của nút mới là NIL đen.

Tại sao mặc định tô **đỏ**?

- Nếu chèn nút mới màu **đen**, đường từ tổ tiên tới NIL đi qua vị trí vừa chèn sẽ tăng thêm một nút đen.
- Các đường khác không đi qua vị trí đó vẫn giữ số nút đen cũ.
- Điều này có thể phá bất biến **black-height** ngay lập tức.

Nếu chèn nút mới màu **đỏ**, số nút đen trên các đường không đổi. Ta chỉ có thể tạo ra một lỗi: **nút mới đỏ có cha đỏ**, vi phạm tính chất 4.

Vì vậy thuật toán có chiến lược:

> **Chèn đỏ để giữ black-height, rồi sửa xung đột đỏ–đỏ bằng đổi màu và quay.**

Trường hợp ngoại lệ dễ hiểu là cây rỗng: nút mới trở thành gốc. Sau sửa lỗi, gốc được tô đen để khôi phục tính chất 2.

## 4. Xác định cha, ông và chú

Giả sử nút vừa chèn hoặc nút đang được sửa là **z**:

- **p = z.parent**: cha của z.
- **g = p.parent**: ông của z.
- **u**: chú của z, tức nút con còn lại của g, không phải p.

~~~text
                 g
                / \
               p   u
              /
             z

g = ông
p = cha
u = chú
z = nút đang xét
~~~

Nếu p là con trái của g thì u là con phải của g; nếu p là con phải thì u là con trái. Khi p đỏ, g chắc chắn tồn tại và phải đen trong một cây trước khi chèn hợp lệ: gốc ban đầu đen, và không có hai nút đỏ liên tiếp.

Mọi phép sửa đều xét màu của **u** và vị trí tương đối của **z** so với p, g. Ta có ba trường hợp chính ở phía p là con trái; phía còn lại là hình đối xứng.

## 5. Ba trường hợp sửa lỗi: nhìn tổng thể

Giả sử **p là con trái của g**:

| Trường hợp | Màu chú u | Vị trí z | Hành động |
| --- | --- | --- | --- |
| **1. Chú đỏ** | Đỏ | Bất kỳ | Đổi p và u thành đen, g thành đỏ; chuyển z lên g và tiếp tục |
| **2. Chú đen, nút trong** | Đen (NIL cũng đen) | z là con phải của p | Quay trái tại p để biến thành trường hợp 3 |
| **3. Chú đen, nút ngoài** | Đen | z là con trái của p | Đổi màu p/g rồi quay phải tại g |

Nếu p là con phải của g, đổi trái ↔ phải và quay trái ↔ phải.

**NIL được xem là chú đen.** Vì vậy thuật toán không cần nhánh riêng cho trường hợp chú không tồn tại.

## 6. Trường hợp 1: cha đỏ và chú đỏ

Khi **p đỏ và u đỏ**, g phải đen. Ta đổi màu:

- p → đen.
- u → đen.
- g → đỏ.

~~~text
Trước:
                  g(B)
                 /    \
               p(R)   u(R)
               /
             z(R)

Sau:
                  g(R)
                 /    \
               p(B)   u(B)
               /
             z(R)
~~~

Tại sao cách này đúng?

- Hai nhánh đi qua p và u đều nhận thêm một nút đen (p/u đổi từ đỏ sang đen).
- g đổi từ đen sang đỏ, nên mỗi đường từ g xuống NIL giữ nguyên tổng số nút đen.
- Quan hệ BST không đổi vì không có liên kết con nào bị xoay.

Tuy nhiên, g có thể đang có cha đỏ. Vì vậy lỗi đỏ–đỏ có thể **đẩy lên một tầng**. Ta đặt **z = g** và lặp lại kiểm tra với cha mới.

Nếu g là gốc, vòng lặp kết thúc khi không còn cha đỏ; bước cuối cùng tô gốc đen.

## 7. Trường hợp 2: chú đen, nút trong

Giả sử p là con trái của g, u đen và z là **con phải của p**:

~~~text
Trước:
                  g(B)
                 /    \
               p(R)   u(B)
                  \
                  z(R)
~~~

Đây là cấu hình **trái–phải (LR)**. Ta quay trái tại p:

~~~text
Sau khi quay trái tại p:
                  g(B)
                 /    \
               z(R)   u(B)
              /
            p(R)
~~~

Lúc này z nằm ở vị trí **con trái của g**, tức đã chuyển thành cấu hình nút ngoài của trường hợp 3.

**Chưa sửa xong chỉ bằng phép quay này.** Trường hợp 2 là bước chuẩn hóa hình dạng; ngay sau đó phải thực hiện đổi màu và quay tại g theo trường hợp 3.

## 8. Trường hợp 3: chú đen, nút ngoài

Vẫn giả sử p là con trái của g và u đen. Khi z là **con trái của p**, cấu hình là **trái–trái (LL)**:

~~~text
Trước:
                  g(B)
                 /    \
               p(R)   u(B)
               /
             z(R)
~~~

Thực hiện:

1. Tô p thành **đen**.
2. Tô g thành **đỏ**.
3. **Quay phải tại g**.

~~~text
Sau:
                  p(B)
                 /    \
               z(R)   g(R)
                      /
                    ...
~~~

Nút p trở thành gốc của vùng cây vừa sửa. Đường đi qua p trước đây có một nút đỏ; sau đổi màu p thành đen, các đường đi qua g có g đổi từ đen sang đỏ. Phép quay giữ nguyên tập khóa và thứ tự inorder, còn số nút đen trên mỗi đường vẫn bằng nhau.

Sau trường hợp 3, không còn lỗi đỏ–đỏ tại vùng đó và thuật toán kết thúc; cuối cùng vẫn ép root thành đen.

## 9. Ba trường hợp đối xứng ở phía phải

Nếu p là **con phải của g**, ta dùng hình ảnh phản chiếu:

| Phía p | Phía u | Vị trí z | Chuẩn hóa | Kết thúc |
| --- | --- | --- | --- | --- |
| p là con phải | u là con trái | z là con trái của p (RL) | Quay phải tại p | Đổi p đen, g đỏ; quay trái tại g |
| p là con phải | u là con trái | z là con phải của p (RR) | Không cần quay chuẩn hóa | Đổi p đen, g đỏ; quay trái tại g |

Với chú đỏ, quy tắc recolor vẫn giống hệt:

~~~text
                 g(B)
                /    \
              u(R)   p(R)
                       \
                       z(R)

Recolor:
                 g(R)
                /    \
              u(B)   p(B)
                       \
                       z(R)
~~~

Chuyển z = g và tiếp tục. **Không đổi quy tắc màu của trường hợp 1** chỉ vì p nằm bên phải; chỉ các hướng quay ở trường hợp 2 và 3 bị đảo.

## 10. Bốn hình dạng LL, LR, RL, RR

Các tên này mô tả đường đi từ g xuống z:

~~~text
LL (trái, trái)        LR (trái, phải)
       g                     g
      /                     /
     p                     p
    /                       \
   z                         z

RL (phải, trái)       RR (phải, phải)
   g                         g
    \                         \
     p                         p
    /                           \
   z                             z
~~~

Khi chú đen:

- **LL:** đổi màu p/g, quay phải tại g.
- **LR:** quay trái tại p, rồi đổi màu p/g theo nút mới và quay phải tại g.
- **RR:** đổi màu p/g, quay trái tại g.
- **RL:** quay phải tại p, rồi đổi màu và quay trái tại g.

Đây là cách nhìn quen thuộc từ AVL, nhưng **quy tắc đỏ–đen còn xét màu chú**. Không được chọn phép quay chỉ dựa vào hình dạng LL/LR/RL/RR mà bỏ qua màu của u.

## 11. Phép quay trái và quay phải bảo toàn thứ tự BST

### Quay trái tại x

Giả sử y = x.right:

~~~text
Trước:                     Sau:

       x                         y
      / \                       / \
     α   y                     x   γ
        / \                   / \
       β   γ                 α   β
~~~

Thứ tự inorder trước và sau đều là:

\[
\alpha,\ x,\ \beta,\ y,\ \gamma.
\]

Vì mọi khóa trong β lớn hơn x và nhỏ hơn y, việc đưa β thành cây con phải của x vẫn giữ đúng bất biến BST.

### Quay phải tại y

Đây là phép đối xứng:

~~~text
Trước:                     Sau:

         y                       x
        / \                     / \
       x   γ                   α   y
      / \                         / \
     α   β                       β   γ
~~~

Inorder vẫn là:

\[
\alpha,\ x,\ \beta,\ y,\ \gamma.
\]

**Rotation thay đổi liên kết cha–con, không thay đổi thứ tự khóa.** Đây là lý do có thể dùng rotation để khôi phục màu mà vẫn giữ cấu trúc tìm kiếm.

## 12. Cập nhật con trỏ khi quay

Một phép quay đúng phải cập nhật đầy đủ:

1. Tham chiếu con của nút x.
2. Tham chiếu cha của cây con β nếu β không phải NIL.
3. Cha của nút được nâng lên.
4. Con trái/phải của cha cũ hoặc gốc cây.
5. Quan hệ cha–con giữa x và y sau quay.

Nếu quên cập nhật một trong các liên kết này, cây có thể mất nhánh, có con trỏ cha sai hoặc tạo chu trình.

Ví dụ quay trái tại x:

~~~text
y = x.right
x.right = y.left
if y.left != NIL:
    y.left.parent = x

y.parent = x.parent
if x.parent == NIL:
    root = y
else if x == x.parent.left:
    x.parent.left = y
else:
    x.parent.right = y

y.left = x
x.parent = y
~~~

NIL là một sentinel đen dùng chung. Không cần cập nhật parent của NIL khi chuyển β nếu β là NIL, miễn là những thuật toán hiện tại không dựa vào parent của NIL trong tình huống đó. Trong cài đặt xóa đỏ–đen, quy tắc sentinel có thể cần được thiết kế rộng hơn.

## 13. Mã giả fix-up chuẩn

Thuật toán sau dùng quy ước:

- NIL có màu đen.
- Mỗi nút có parent, left, right, key và color.
- left_rotate(x) và right_rotate(x) đã cập nhật gốc cùng mọi con trỏ.

~~~text
insert_fixup(z):
    while z.parent.color == RED:
        if z.parent == z.parent.parent.left:
            u = z.parent.parent.right

            if u.color == RED:                 # Case 1
                z.parent.color = BLACK
                u.color = BLACK
                z.parent.parent.color = RED
                z = z.parent.parent
            else:
                if z == z.parent.right:        # Case 2
                    z = z.parent
                    left_rotate(z)

                z.parent.color = BLACK         # Case 3
                z.parent.parent.color = RED
                right_rotate(z.parent.parent)

        else:                                  # Mirror
            u = z.parent.parent.left

            if u.color == RED:                 # Case 1 mirror
                z.parent.color = BLACK
                u.color = BLACK
                z.parent.parent.color = RED
                z = z.parent.parent
            else:
                if z == z.parent.left:         # Case 2 mirror
                    z = z.parent
                    right_rotate(z)

                z.parent.color = BLACK         # Case 3 mirror
                z.parent.parent.color = RED
                left_rotate(z.parent.parent)

    root.color = BLACK
~~~

**Điểm cần chú ý:** trong trường hợp 2, biến z được cập nhật thành cha cũ trước khi quay. Sau phép quay, các tham chiếu z.parent và z.parent.parent đã thay đổi; dùng lại các biến cũ mà không hiểu trạng thái mới là lỗi phổ biến.

## 14. Cài đặt Python: sentinel NIL và nút

Ta dùng một sentinel NIL duy nhất cho mọi vị trí con rỗng. Nó luôn đen và có left/right trỏ lại chính nó để việc kiểm tra màu của chú không cần nhánh None.

~~~python
RED = "RED"
BLACK = "BLACK"


class RBNode:
    def __init__(self, key=None, color=BLACK):
        self.key = key
        self.color = color
        self.count = 1
        self.left = None
        self.right = None
        self.parent = None
~~~

~~~python
class RedBlackTree:
    def __init__(self):
        self.nil = RBNode(color=BLACK)
        self.nil.left = self.nil
        self.nil.right = self.nil
        self.nil.parent = self.nil
        self.root = self.nil
        self._size = 0

    def __len__(self):
        return self._size
~~~

**Không trộn None và NIL** trong cùng một cây. Nếu thuật toán so màu của con/chú mà một số nhánh là None, truy cập thuộc tính color sẽ lỗi. Sentinel giúp mọi con thiếu đều có màu BLACK thống nhất.

## 15. Cài đặt hai phép quay

Đặt hai phương thức sau bên trong lớp RedBlackTree:

~~~python
def _left_rotate(self, x):
    y = x.right
    if y is self.nil:
        raise ValueError("Không thể quay trái khi không có con phải")

    x.right = y.left
    if y.left is not self.nil:
        y.left.parent = x

    y.parent = x.parent
    if x.parent is self.nil:
        self.root = y
    elif x is x.parent.left:
        x.parent.left = y
    else:
        x.parent.right = y

    y.left = x
    x.parent = y


def _right_rotate(self, y):
    x = y.left
    if x is self.nil:
        raise ValueError("Không thể quay phải khi không có con trái")

    y.left = x.right
    if x.right is not self.nil:
        x.right.parent = y

    x.parent = y.parent
    if y.parent is self.nil:
        self.root = x
    elif y is y.parent.right:
        y.parent.right = x
    else:
        y.parent.left = x

    x.right = y
    y.parent = x
~~~

Đây là **thân phương thức**, được thụt lề bên trong class RedBlackTree. Mỗi phép quay chỉ cập nhật một số liên kết cố định, nên thời gian **O(1)**.

Sau quay:

- Gốc cây con có thể thay đổi.
- Nếu quay tại root, thuộc tính self.root phải cập nhật.
- Mọi con trỏ parent của nút thật phải trỏ ngược về đúng cha.
- Các con trỏ NIL được dùng làm sentinel chung và không bị xem như nút dữ liệu.

## 16. Cài đặt chèn và sửa lỗi

Thêm các phương thức sau vào RedBlackTree:

~~~python
def insert(self, key):
    parent = self.nil
    current = self.root

    # Tìm vị trí như BST và xử lý khóa trùng.
    while current is not self.nil:
        parent = current
        if key < current.key:
            current = current.left
        elif current.key < key:
            current = current.right
        else:
            current.count += 1
            return current

    node = RBNode(key=key, color=RED)
    node.left = self.nil
    node.right = self.nil
    node.parent = parent

    if parent is self.nil:
        self.root = node
    elif key < parent.key:
        parent.left = node
    else:
        parent.right = node

    self._size += 1
    self._insert_fixup(node)
    return node


def _insert_fixup(self, z):
    while z.parent.color == RED:
        if z.parent is z.parent.parent.left:
            uncle = z.parent.parent.right

            if uncle.color == RED:
                # Case 1: cha và chú cùng đỏ.
                z.parent.color = BLACK
                uncle.color = BLACK
                z.parent.parent.color = RED
                z = z.parent.parent
            else:
                if z is z.parent.right:
                    # Case 2: nút trong LR -> chuẩn hóa thành LL.
                    z = z.parent
                    self._left_rotate(z)

                # Case 3: nút ngoài LL.
                z.parent.color = BLACK
                z.parent.parent.color = RED
                self._right_rotate(z.parent.parent)

        else:
            uncle = z.parent.parent.left

            if uncle.color == RED:
                # Case 1 đối xứng.
                z.parent.color = BLACK
                uncle.color = BLACK
                z.parent.parent.color = RED
                z = z.parent.parent
            else:
                if z is z.parent.left:
                    # Case 2 đối xứng: RL -> RR.
                    z = z.parent
                    self._right_rotate(z)

                # Case 3 đối xứng RR.
                z.parent.color = BLACK
                z.parent.parent.color = RED
                self._left_rotate(z.parent.parent)

    self.root.color = BLACK
    self.root.parent = self.nil
~~~

Để ghép thành một lớp hoàn chỉnh, các phương thức này dùng chung self.nil, self.root, _left_rotate, _right_rotate đã định nghĩa ở trên. **Không tạo sentinel mới cho từng nút**: tất cả vị trí con rỗng phải cùng dùng một sentinel đen.

### Quy ước khóa trùng trong ví dụ

Nếu tìm thấy khóa tương đương, mã tăng count rồi trả về nút hiện có. Không tạo nút đỏ mới, không tăng _size, không chạy fix-up vì **cấu trúc cây không đổi**. _size ở đây đếm số khóa phân biệt; tổng số lần xuất hiện là tổng các count.

## 17. Một cài đặt hoàn chỉnh để tham khảo

Các đoạn trước giới thiệu từng phần để làm rõ ý tưởng. Dưới đây là phiên bản ghép thành một lớp có thể dùng như một ví dụ độc lập. Nó hỗ trợ **chèn**, **cập nhật count khi khóa trùng**, **duyệt inorder** và **kiểm tra các bất biến**. Phần xóa không nằm trong phạm vi bài này.

~~~python
RED = "RED"
BLACK = "BLACK"
UNBOUNDED = object()


class RBNode:
    def __init__(self, key=None, color=BLACK):
        self.key = key
        self.color = color
        self.count = 1
        self.left = None
        self.right = None
        self.parent = None


class RedBlackTree:
    def __init__(self):
        self.nil = RBNode(color=BLACK)
        self.nil.left = self.nil
        self.nil.right = self.nil
        self.nil.parent = self.nil
        self.root = self.nil
        self._size = 0

    def __len__(self):
        return self._size

    def _left_rotate(self, x):
        y = x.right
        if y is self.nil:
            raise ValueError("Không thể quay trái khi không có con phải")

        x.right = y.left
        if y.left is not self.nil:
            y.left.parent = x

        y.parent = x.parent
        if x.parent is self.nil:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        y.left = x
        x.parent = y

    def _right_rotate(self, y):
        x = y.left
        if x is self.nil:
            raise ValueError("Không thể quay phải khi không có con trái")

        y.left = x.right
        if x.right is not self.nil:
            x.right.parent = y

        x.parent = y.parent
        if y.parent is self.nil:
            self.root = x
        elif y is y.parent.right:
            y.parent.right = x
        else:
            y.parent.left = x

        x.right = y
        y.parent = x

    def _insert_fixup(self, z):
        while z.parent.color == RED:
            if z.parent is z.parent.parent.left:
                uncle = z.parent.parent.right

                if uncle.color == RED:
                    z.parent.color = BLACK
                    uncle.color = BLACK
                    z.parent.parent.color = RED
                    z = z.parent.parent
                else:
                    if z is z.parent.right:
                        z = z.parent
                        self._left_rotate(z)

                    z.parent.color = BLACK
                    z.parent.parent.color = RED
                    self._right_rotate(z.parent.parent)
            else:
                uncle = z.parent.parent.left

                if uncle.color == RED:
                    z.parent.color = BLACK
                    uncle.color = BLACK
                    z.parent.parent.color = RED
                    z = z.parent.parent
                else:
                    if z is z.parent.left:
                        z = z.parent
                        self._right_rotate(z)

                    z.parent.color = BLACK
                    z.parent.parent.color = RED
                    self._left_rotate(z.parent.parent)

        self.root.color = BLACK
        self.root.parent = self.nil

    def insert(self, key):
        parent = self.nil
        current = self.root

        while current is not self.nil:
            parent = current
            if key < current.key:
                current = current.left
            elif current.key < key:
                current = current.right
            else:
                current.count += 1
                return current

        node = RBNode(key=key, color=RED)
        node.left = self.nil
        node.right = self.nil
        node.parent = parent

        if parent is self.nil:
            self.root = node
        elif key < parent.key:
            parent.left = node
        else:
            parent.right = node

        self._size += 1
        self._insert_fixup(node)
        return node

    def iter_inorder(self):
        stack = []
        current = self.root

        while current is not self.nil or stack:
            while current is not self.nil:
                stack.append(current)
                current = current.left

            current = stack.pop()
            for _ in range(current.count):
                yield current.key
            current = current.right

    def validate(self):
        if self.nil.color != BLACK:
            raise AssertionError("NIL phải màu đen")
        if self.nil.left is not self.nil or self.nil.right is not self.nil:
            raise AssertionError("NIL phải trỏ về chính nó ở hai phía")
        if self.root is self.nil:
            if self._size != 0:
                raise AssertionError("Size sai với cây rỗng")
            return True
        if self.root.parent is not self.nil:
            raise AssertionError("Gốc phải có parent là NIL")
        if self.root.color != BLACK:
            raise AssertionError("Gốc phải màu đen")

        seen = set()
        black_height = {id(self.nil): 1}
        stack = [(self.root, UNBOUNDED, UNBOUNDED, False)]

        while stack:
            node, lower, upper, expanded = stack.pop()
            if node is self.nil:
                continue

            if not expanded:
                node_id = id(node)
                if node_id in seen:
                    raise AssertionError("Có chu trình hoặc nút được chia sẻ")
                seen.add(node_id)

                if node.color not in (RED, BLACK):
                    raise AssertionError("Màu nút không hợp lệ")
                if lower is not UNBOUNDED and not lower < node.key:
                    raise AssertionError("Vi phạm cận dưới BST")
                if upper is not UNBOUNDED and not node.key < upper:
                    raise AssertionError("Vi phạm cận trên BST")
                if node.count <= 0:
                    raise AssertionError("Count phải dương")

                if node.left is not self.nil and node.left.parent is not node:
                    raise AssertionError("Parent của con trái sai")
                if node.right is not self.nil and node.right.parent is not node:
                    raise AssertionError("Parent của con phải sai")

                if node.color == RED:
                    if (node.left.color == RED
                            or node.right.color == RED):
                        raise AssertionError("Có hai nút đỏ liên tiếp")

                stack.append((node, lower, upper, True))
                stack.append((node.right, node.key, upper, False))
                stack.append((node.left, lower, node.key, False))
            else:
                left_bh = black_height[id(node.left)]
                right_bh = black_height[id(node.right)]
                if left_bh != right_bh:
                    raise AssertionError("Black-height hai nhánh khác nhau")
                black_height[id(node)] = (
                    left_bh + (1 if node.color == BLACK else 0)
                )

        if len(seen) != self._size:
            raise AssertionError("Size không khớp số nút phân biệt")
        return True


tree = RedBlackTree()
for key in [10, 5, 1, 7, 40, 50, 30, 20]:
    tree.insert(key)
    assert tree.validate()

assert list(tree.iter_inorder()) == [1, 5, 7, 10, 20, 30, 40, 50]

tree.insert(7)
assert list(tree.iter_inorder()) == [1, 5, 7, 7, 10, 20, 30, 40, 50]
assert len(tree) == 8  # Số khóa phân biệt.
assert tree.validate()
~~~

Validator dùng stack tường minh để không phụ thuộc đệ quy. Nó đồng thời kiểm tra thứ tự BST, màu gốc, màu NIL, không có đỏ–đỏ, black-height, parent pointer và việc không chia sẻ nút. Bộ kiểm tra này hữu ích cho cây được tạo bởi lớp; nếu đầu vào là một đồ thị tùy ý, cần xác định thêm cách thu thập gốc và các thành phần rời.

## 18. Theo dõi từng chuỗi chèn

Các chuỗi ngắn giúp phân biệt rõ ba trường hợp.

### LL: chèn 10, 5, 1

~~~text
Sau 10:
    10(B)

Sau 5:
      10(B)
      /
    5(R)

Sau 1, trước fix-up:
      10(B)
      /
    5(R)
    /
  1(R)

Chú NIL đen, cấu hình LL.
Đổi 5 thành đen, 10 thành đỏ; quay phải tại 10:

       5(B)
      /    \
    1(R)  10(R)
~~~

### LR: chèn 10, 5, 7

~~~text
Trước fix-up:
      10(B)
      /
    5(R)
      \
      7(R)

Chú NIL đen, cấu hình LR.
Quay trái tại 5:
      10(B)
      /
    7(R)
    /
  5(R)

Đổi 7 đen, 10 đỏ; quay phải tại 10:
       7(B)
      /    \
    5(R)  10(R)
~~~

### Chú đỏ: chèn 10, 5, 15, 1

~~~text
Trước fix-up:
        10(B)
       /     \
     5(R)   15(R)
     /
   1(R)

Cha và chú cùng đỏ:
        10(R)
       /     \
     5(B)   15(B)
     /
   1(R)

Đẩy z lên 10. Cuối cùng gốc được tô đen:
        10(B)
       /     \
     5(B)   15(B)
     /
   1(R)
~~~

Trường hợp cuối không cần quay. Đây là ví dụ cho thấy **không phải mỗi lần chèn đều có rotation**; có thể chỉ recolor và truyền xung đột lên trên.

## 19. Chứng minh khôi phục bất biến và giới hạn chiều cao

### Vì sao thuật toán kết thúc?

Trong vòng lặp fix-up:

- Trường hợp 1 đổi màu và đưa z lên ông, tức z tiến lên ít nhất hai tầng.
- Trường hợp 2 thực hiện một phép quay chuẩn hóa rồi ngay sau đó rơi vào trường hợp 3.
- Trường hợp 3 đổi màu và quay một lần, sau đó vòng lặp kết thúc.

Vì z chỉ có thể đi lên một số tầng hữu hạn, vòng lặp kết thúc. **Một lần chèn cần tối đa hai rotation**; có thể có nhiều lần recolor nếu trường hợp 1 lặp qua các tầng.

### Vì sao black-height được giữ?

- Nút mới đỏ không làm tăng số nút đen trên đường tới NIL.
- Case 1 đổi p/u từ đỏ sang đen và g từ đen sang đỏ, nên mỗi đường qua vùng đó giữ nguyên số nút đen.
- Case 2 chỉ quay để đổi cấu hình trong/ngoài; nó không thay đổi thứ tự inorder và được nối ngay với case 3.
- Case 3 đổi màu p/g rồi quay; các đường qua vùng quay vẫn có cùng số nút đen như trước khi chèn.

Sau khi sửa hết đỏ–đỏ, tô root đen. Nếu root đang đỏ do case 1 đẩy xung đột lên tới gốc, việc tô root đen có thể tăng black-height của mọi đường từ root cùng một đơn vị, nên tính chất 5 vẫn được giữ.

### Vì sao chiều cao là O(log n)?

Gọi **b** là số nút đen thật trên mọi đường từ root tới một NIL; tính chất black-height bảo đảm b giống nhau. Vì không có hai nút đỏ liên tiếp, một đường dài nhất có nhiều nhất một nút đỏ xen giữa hai nút đen, nên chiều cao h (tính số nút thật trên đường) thỏa:

\[
h \le 2b.
\]

Một cây đỏ–đen có black-height b phải có ít nhất \(2^b-1\) nút thật. Có thể thấy bằng quy nạp: mỗi nhánh con phải chứa đủ số tầng đen còn lại, và hai nhánh cùng tồn tại. Do đó:

\[
n \ge 2^b-1
\quad\Rightarrow\quad
b \le \log_2(n+1).
\]

Kết hợp:

\[
h \le 2\log_2(n+1)=O(\log n).
\]

Đây là lý do chiều cao BST đỏ–đen không thể tăng tuyến tính theo n như BST thường bị lệch.

## 20. Độ phức tạp, kiểm thử và lỗi thường gặp

Đặt n là số khóa phân biệt (số nút thật). Vì h = O(log n):

| Thao tác | Thời gian | Bộ nhớ phụ |
| --- | --- | --- |
| Tìm vị trí chèn theo BST | O(h) = O(log n) | O(1) trong cài đặt lặp |
| Chèn nút và nối liên kết | O(1) sau khi đã tìm vị trí | O(1) ngoài nút mới |
| Một phép quay | O(1) | O(1) |
| Fix-up | O(log n) worst-case | O(1) |
| Toàn bộ insert | **O(log n)** worst-case | O(1) ngoài nút mới |
| Duyệt inorder | O(n) nếu khóa phân biệt; cộng số bản sao nếu phát count | O(h) stack |

**Số rotation khi chèn:** tối đa hai. Thời gian O(log n) chủ yếu đến từ đường tìm vị trí và các vòng recolor có thể đi lên theo chiều cao.

### Các ca kiểm thử nên có

1. **Cây rỗng:** chèn một khóa, nút mới phải thành gốc đen.
2. **Chèn vào trái của gốc:** kiểm tra parent và thứ tự.
3. **LL:** [10, 5, 1].
4. **LR:** [10, 5, 7].
5. **RR:** [10, 15, 20].
6. **RL:** [10, 15, 12].
7. **Chú đỏ:** [10, 5, 15, 1].
8. **Recolor lan lên nhiều tầng:** chèn nhiều khóa xen kẽ và gọi validate sau mỗi lần.
9. **Khóa trùng:** count tăng nhưng số nút và màu không đổi.
10. **Thứ tự tăng/giảm:** cây vẫn giữ chiều cao O(log n), không biến thành dây.

### Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chèn nút mới màu đen | Có thể phá black-height | Chèn nút đỏ, NIL con đen |
| Quên tô root đen | Vi phạm tính chất gốc | Luôn kết thúc fix-up bằng root BLACK |
| Coi NIL là đỏ hoặc dùng None không nhất quán | Case chú có thể xử lý sai hoặc lỗi truy cập | Sentinel NIL luôn đen |
| Chỉ xét LL/RR mà quên LR/RL | Cấu hình trong chưa được chuẩn hóa | Case 2 quay tại cha trước case 3 |
| Quên trường hợp chú đỏ | Recolor cần truyền lên nhưng thuật toán lại quay sai | Kiểm tra màu chú trước |
| Đảo nhầm hướng quay ở nhánh đối xứng | Hỏng thứ tự BST | Viết hai nhánh phản chiếu rõ ràng |
| Sau case 2 không cập nhật z | Recolor/rotation dùng nhầm quan hệ cha | Gán z = z.parent trước phép quay |
| Quên nối cây con beta | Mất một nhánh | Cập nhật child và parent của beta |
| Quay tại root nhưng không cập nhật root | Gốc cây trỏ sai | Rotation phải xử lý cha NIL |
| Quên cập nhật parent | Cây nhìn đúng từ root nhưng con trỏ ngược sai | Kiểm tra cả hai chiều liên kết |
| Tạo sentinel NIL riêng cho từng nút | So sánh sentinel và màu không thống nhất | Dùng một NIL chung cho cả cây |
| Cho rằng mọi lần chèn đều quay | Hiểu sai case recolor | Case 1 có thể chỉ đổi màu |
| Cho rằng cây đỏ–đen cân bằng hoàn hảo | Chọn sai cấu trúc theo yêu cầu | Chỉ cam kết chiều cao O(log n) |
| Dùng khóa không có thứ tự ổn định | Đặt nút sai nhánh | Dùng comparator nhất quán |

### Câu hỏi tự kiểm tra

1. Nêu năm bất biến của cây đỏ–đen và bất biến BST cần giữ thêm.
2. Vì sao nút mới được chèn màu đỏ thay vì đen?
3. Trong case 1, tại sao phải đặt z = g và tiếp tục vòng lặp?
4. Vì sao case 2 chỉ là bước chuẩn hóa để chuyển thành case 3?
5. Với p là con trái của g, z là con trái của p và chú đen, cần đổi màu và quay theo hướng nào?
6. Nếu p là con phải của g, trường hợp nút trong RL cần quay tại đâu trước?
7. Tại sao NIL được xem là đen?
8. Một phép quay trái phải cập nhật những liên kết nào để không mất cây con beta?
9. Vì sao rotation bảo toàn thứ tự inorder?
10. Chứng minh không có hai nút đỏ liên tiếp giúp giới hạn số nút trên một đường như thế nào?
11. Vì sao black-height giống nhau dẫn tới số nút tối thiểu tăng theo hàm mũ?
12. Tại sao insert có worst-case O(log n) nhưng chỉ cần tối đa hai rotation?
13. Khi khóa trùng chỉ tăng count, vì sao không cần chạy fix-up?
14. Nếu một lần chèn làm root tạm thời đỏ sau recolor, bước nào khôi phục tính chất root?

**Ghi nhớ:** chèn vào cây đỏ–đen bắt đầu như BST, nhưng nút mới được tô **đỏ** để không làm thay đổi black-height. Nếu cha đen, dừng ngay; nếu cha đỏ, xét **chú**: chú đỏ thì recolor và đẩy lỗi lên; chú đen với nút trong thì quay tại cha để chuẩn hóa; chú đen với nút ngoài thì đổi màu và quay tại ông. Nhánh phải là ảnh đối xứng của nhánh trái. Rotation giữ thứ tự BST, recoloring giữ black-height, và cuối cùng root luôn đen. Nhờ năm bất biến, chiều cao được giới hạn **O(log n)**, phép chèn có thời gian worst-case **O(log n)** và tối đa **hai phép quay**.
