# Phép quay trái, quay phải và bảo toàn thứ tự BST

Một cây tìm kiếm nhị phân (BST) có thể đúng về thứ tự khóa nhưng vẫn bị lệch thành một đường dài. Khi đó tìm kiếm, chèn và xóa có thể tốn O(n) thay vì O(log n). Các cây tìm kiếm cân bằng khắc phục vấn đề này bằng cách **điều chỉnh hình dạng cây nhưng vẫn giữ nguyên thứ tự khóa**. Công cụ nền tảng để làm việc đó là **phép quay trái** và **phép quay phải**.

Một phép quay thay đổi một nhóm liên kết cha–con cục bộ. Nó không đổi khóa, không thêm hoặc xóa nút, và không thay đổi thứ tự inorder. Nhờ vậy, cấu trúc vẫn là BST sau khi quay. Các thuật toán như AVL và red-black tree dùng phép quay cùng các quy tắc cân bằng hoặc tô màu để khôi phục bất biến riêng của chúng.

Bài thuộc chương **Cây tìm kiếm cân bằng** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, tập trung vào **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Trọng tâm bài này là hiểu chính xác liên kết nào đổi khi quay, vì sao thứ tự BST được bảo toàn, cách cập nhật gốc/cây con/metadata và vai trò của quay đơn, quay kép trong cây cân bằng.

## 1. Vì sao cần phép quay?

BST duy trì bất biến thứ tự:

- Mọi khóa trong toàn bộ cây con trái của nút k nhỏ hơn k.
- Mọi khóa trong toàn bộ cây con phải của nút k lớn hơn k.
- Hai cây con cũng tự là BST theo cùng comparator và chính sách khóa trùng.

Bất biến này cho phép tìm kiếm đi về một phía sau mỗi phép so sánh. Tuy nhiên, nó **không tự kiểm soát chiều cao**.

Nếu lần lượt chèn các khóa tăng dần 10, 20, 30, 40, 50 vào BST không tự cân bằng, cây có thể thành:

~~~text
10
  \
   20
     \
      30
        \
         40
           \
            50
~~~

Cây vẫn là BST vì mọi nút bên phải đều lớn hơn nút phía trên. Nhưng chiều cao là n-1. Tìm 50 phải đi qua gần như mọi nút, chi phí O(n).

Một phép quay có thể chuyển cấu trúc này sang dạng thấp hơn mà không sắp xếp lại dữ liệu:

~~~text
Trước quay:             Sau một số lần cân bằng:

10                            30
  \                          /  \
   20                       20    40
     \                     /        \
      30                 10          50
        \
         40
           \
            50
~~~

Hình bên phải minh họa một hình dạng cân bằng hơn, không phải kết quả của chỉ một phép quay. Mỗi phép quay đơn chỉ thay đổi một vùng cục bộ; thuật toán cân bằng quyết định cần quay ở đâu và bao nhiêu lần.

## 2. Ký hiệu các cây con A, B, C

Để hiểu phép quay mà không bị rối bởi khóa cụ thể, ta dùng các cây con ký hiệu A, B, C. Mỗi chữ đại diện cho **một cây BST có thể rỗng hoặc có nhiều nút**.

Trước phép quay trái, cấu trúc có dạng:

~~~text
             x
            / \
           A   y
              / \
             B   C
~~~

Vì đây là BST, mọi khóa phải theo thứ tự:

\[
A < x < B < y < C
\]

Ký hiệu này có nghĩa:

- Mọi khóa trong A nhỏ hơn x.
- x nhỏ hơn mọi khóa trong B.
- Mọi khóa trong B nhỏ hơn y.
- y nhỏ hơn mọi khóa trong C.

Nếu A, B hoặc C rỗng, các điều kiện tương ứng được hiểu là không có khóa nào cần kiểm tra.

Sau phép quay trái tại x:

~~~text
               y
              / \
             x   C
            / \
           A   B
~~~

Các nút không bị thay đổi; chỉ có quan hệ cha–con cục bộ đổi:

- y trở thành gốc mới của vùng cây đang quay.
- x trở thành con trái của y.
- C vẫn là cây con phải của y.
- B chuyển thành cây con phải của x.
- A vẫn là cây con trái của x.

Đây là **phép quay trái tại x** (*left rotation at x*).

## 3. Phép quay trái: từng liên kết thay đổi

Điều kiện để quay trái tại x là **x có con phải y**. Nếu x.right rỗng, không có nút để đưa lên làm gốc mới, nên phép quay trái không thực hiện được.

Trước:

~~~text
             x
            / \
           A   y
              / \
             B   C
~~~

Sau:

~~~text
               y
              / \
             x   C
            / \
           A   B
~~~

Thao tác con trỏ có thể mô tả theo thứ tự:

1. Lưu y = x.right.
2. Lưu B = y.left.
3. Đặt y.left = x.
4. Đặt x.right = B.
5. Trả về y như gốc mới của cây con.

Pseudocode:

~~~text
rotate_left(x):
    nếu x rỗng hoặc x.right rỗng:
        báo lỗi hoặc trả trạng thái không thể quay

    y = x.right
    B = y.left

    y.left = x
    x.right = B

    return y
~~~

**Phải lưu B trước khi ghi đè y.left.** Nếu bỏ qua bước đó, ta mất liên kết tới cây con B. Nút trong B khi ấy bị tách khỏi cây dù không hề bị xóa có chủ đích.

### 3.1. Ví dụ với khóa cụ thể

Trước:

~~~text
          20
         /  \
       10    40
            /  \
           30   50
~~~

Ở đây x = 20, y = 40 và B là cây con gốc 30. Quay trái tại 20:

~~~text
           40
          /  \
        20    50
       /  \
      10   30
~~~

Cây con 30 được chuyển từ bên trái của 40 sang bên phải của 20. Nó vẫn nằm giữa 20 và 40, nên vị trí mới là hợp lệ.

### 3.2. Không làm mất cây con giữa B

B là phần dễ bị bỏ quên nhất. Trước quay, B nằm **bên trái y**, nên mọi khóa trong B nhỏ hơn y. Đồng thời B nằm **bên phải x**, nên mọi khóa trong B lớn hơn x. Do đó:

\[
x < B < y.
\]

Sau quay, B trở thành cây con phải của x, vẫn đúng vị trí vì mọi khóa trong B lớn hơn x. B cũng nằm trong cây con trái của y, nên mọi khóa trong B nhỏ hơn y. Cận toàn cục được giữ nguyên.

## 4. Phép quay phải: đối xứng với quay trái

Phép quay phải tại y yêu cầu **y có con trái x**.

Trước:

~~~text
               y
              / \
             x   C
            / \
           A   B
~~~

Theo BST:

\[
A < x < B < y < C.
\]

Sau phép quay phải:

~~~text
             x
            / \
           A   y
              / \
             B   C
~~~

Các bước:

1. Lưu x = y.left.
2. Lưu B = x.right.
3. Đặt x.right = y.
4. Đặt y.left = B.
5. Trả về x làm gốc mới của vùng cây.

Pseudocode:

~~~text
rotate_right(y):
    nếu y rỗng hoặc y.left rỗng:
        báo lỗi hoặc trả trạng thái không thể quay

    x = y.left
    B = x.right

    x.right = y
    y.left = B

    return x
~~~

### 4.1. Ví dụ với khóa cụ thể

Trước:

~~~text
          40
         /  \
       20    50
      /  \
     10   30
~~~

Quay phải tại 40:

~~~text
          20
         /  \
       10    40
            /  \
           30   50
~~~

Cây con B gốc 30 được chuyển từ bên phải của 20 sang bên trái của 40. Vì 20 < mọi khóa trong B < 40, vị trí mới vẫn thỏa BST.

### 4.2. Hai phép quay là ảnh gương

| Phép quay | Điều kiện | Gốc mới | Cây con giữa B chuyển tới |
| --- | --- | --- | --- |
| Quay trái tại x | x.right = y tồn tại | y | x.right |
| Quay phải tại y | y.left = x tồn tại | x | y.left |

Quay trái làm gốc mới đi lên từ bên phải; quay phải làm gốc mới đi lên từ bên trái. Hai thao tác đối xứng về cấu trúc.

## 5. Chứng minh phép quay bảo toàn thứ tự BST

Một phép quay không giữ nguyên cấu trúc liên kết, nhưng giữ nguyên **thứ tự inorder** của tất cả các khóa.

Trước quay trái, inorder của cây con là:

\[
inorder(A),\ x,\ inorder(B),\ y,\ inorder(C).
\]

Sau quay trái, cây có gốc y, con trái x, con phải C; inorder vẫn là:

\[
inorder(A),\ x,\ inorder(B),\ y,\ inorder(C).
\]

Vì thứ tự các đoạn không đổi nên dãy khóa inorder không đổi.

Tương tự với quay phải:

- Trước quay phải tại y: A, x, B, y, C.
- Sau quay phải tại y: A, x, B, y, C.

Do BST với khóa duy nhất có inorder tăng nghiêm ngặt, phép quay giữ tính chất BST.

### 5.1. Chứng minh bằng các khoảng khóa

Trước quay trái, ta có:

\[
A < x < B < y < C.
\]

Sau quay trái:

- A vẫn ở cây con trái x.
- B là cây con phải x, nhưng vẫn ở cây con trái y.
- C vẫn ở cây con phải y.

Mỗi cây con vẫn nằm trong khoảng hợp lệ của mọi tổ tiên bên ngoài vùng quay. Vì thế phép quay không phá bất biến BST ở bên trong hoặc bên ngoài vùng đó.

Lập luận đối xứng áp dụng cho quay phải.

### 5.2. Những gì phép quay không thay đổi

Một phép quay trái/phải chuẩn:

- Không tạo hoặc xóa nút.
- Không đổi khóa hay payload.
- Không đổi số nút của cây.
- Không đổi thứ tự inorder.
- Không làm thay đổi tập khóa.
- Chỉ đổi một số liên kết cha–con trong vùng cục bộ và vị trí gốc của vùng đó.

Nó **có thể thay đổi độ sâu, chiều cao của các nút và chiều cao cây con**. Đó chính là mục đích của phép quay trong thuật toán cân bằng.

## 6. Phải nối lại gốc cây con với cây cha

Sơ đồ quay thường chỉ vẽ một vùng cây con. Trong cây lớn, vùng đó có thể là:

- Toàn bộ cây, khi x hoặc y là gốc.
- Cây con trái của một nút cha.
- Cây con phải của một nút cha.

Nếu quay một cây con nhưng không nối **gốc mới** trở lại cha cũ, phần còn lại của cây sẽ không còn tham chiếu tới vùng vừa quay.

Ví dụ:

~~~text
          P
         /
        x
         \
          y
         / \
        B   C
~~~

Quay trái tại x tạo:

~~~text
          P
         /
        y
       / \
      x   C
       \
        B
~~~

Nếu x là con trái của P, phải gán P.left = y. Nếu x là con phải của P, phải gán P.right = y. Nếu x là gốc toàn cây, phải cập nhật root = y.

### 6.1. Hàm quay trả về gốc mới

Một thiết kế API đơn giản là mỗi phép quay nhận gốc cây con và **trả về gốc mới**:

~~~python
def rotate_left(x):
    if x is None or x.right is None:
        raise ValueError("Không thể quay trái: thiếu con phải")

    y = x.right
    beta = y.left

    y.left = x
    x.right = beta

    return y


def rotate_right(y):
    if y is None or y.left is None:
        raise ValueError("Không thể quay phải: thiếu con trái")

    x = y.left
    beta = x.right

    x.right = y
    y.left = beta

    return x
~~~

Caller chịu trách nhiệm nối kết quả về đúng vị trí:

~~~python
# Quay toàn cây
root = rotate_left(root)

# Hoặc quay cây con trái của parent
parent.left = rotate_right(parent.left)

# Hoặc quay cây con phải của parent
parent.right = rotate_left(parent.right)
~~~

Đây là cách triển khai phù hợp khi node **không lưu con trỏ parent**. Nếu node có parent pointer, phép quay còn phải cập nhật các tham chiếu parent tương ứng.

### 6.2. Khi dùng parent pointer

Nếu mỗi node lưu parent, khi quay cần cập nhật:

- Parent cũ của gốc vùng quay phải trỏ tới gốc mới.
- Gốc mới có parent là parent cũ.
- Gốc cũ có parent là gốc mới.
- Cây con giữa B, nếu tồn tại, có parent là gốc cũ sau khi chuyển.
- Con trỏ root của toàn cây phải đổi nếu vùng quay là toàn cây.

Chỉ cập nhật left/right mà quên parent sẽ làm cấu trúc không nhất quán. Những thao tác đi ngược lên cha, tính tổ tiên hoặc xóa node sau đó có thể sai.

## 7. Ví dụ Python đầy đủ: quay và kiểm tra BST

Ví dụ dùng node không có parent pointer. Các hàm quay trả về gốc mới. Validator truyền cận min/max để kiểm tra bất biến BST trên toàn cây.

~~~python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None


def rotate_left(x):
    if x is None or x.right is None:
        raise ValueError("Không thể quay trái")

    y = x.right
    beta = y.left

    y.left = x
    x.right = beta
    return y


def rotate_right(y):
    if y is None or y.left is None:
        raise ValueError("Không thể quay phải")

    x = y.left
    beta = x.right

    x.right = y
    y.left = beta
    return x


def inorder(root):
    result = []
    stack = []
    node = root

    while node is not None or stack:
        while node is not None:
            stack.append(node)
            node = node.left

        node = stack.pop()
        result.append(node.key)
        node = node.right

    return result


def validate_bst(root):
    def check(node, lower, upper):
        if node is None:
            return True

        if lower is not None and not (lower < node.key):
            return False
        if upper is not None and not (node.key < upper):
            return False

        return (
            check(node.left, lower, node.key)
            and check(node.right, node.key, upper)
        )

    return check(root, None, None)
~~~

### 7.1. Kiểm tra quay trái và bảo toàn inorder

~~~python
#        20                 40
#       /  \              /  \
#     10    40    -->    20   50
#          /  \         /  \
#         30  50       10  30

root = Node(20)
root.left = Node(10)
root.right = Node(40)
root.right.left = Node(30)
root.right.right = Node(50)

before = inorder(root)
assert before == [10, 20, 30, 40, 50]
assert validate_bst(root)

root = rotate_left(root)

assert inorder(root) == before
assert validate_bst(root)
assert root.key == 40
assert root.left.key == 20
assert root.left.right.key == 30
~~~

### 7.2. Quay phải trở lại cấu trúc ban đầu

~~~python
root = rotate_right(root)

assert inorder(root) == [10, 20, 30, 40, 50]
assert validate_bst(root)
assert root.key == 20
assert root.right.key == 40
~~~

### 7.3. Quay một cây con rồi nối lại

~~~text
             80
            /
           40
          /  \
         20   60
~~~

Nếu quay trái tại 40, kết quả là:

~~~text
             80
            /
           60
          /
         40
        /
       20
~~~

Mã gọi:

~~~python
parent.left = rotate_left(parent.left)
~~~

Nếu bỏ phép gán lại cho parent.left, cây cha vẫn trỏ tới gốc cũ 40 và không còn phản ánh đúng gốc mới 60 của vùng đã quay.

### 7.4. Giới hạn của validator minh họa

Validator dùng None để biểu diễn cận không tồn tại, nên ví dụ giới hạn khóa là số nguyên; nếu None có thể là khóa hợp lệ, cần sentinel riêng. Mã cũng giả định khóa duy nhất và comparator số học. Trong hệ thống thực, validator phải dùng đúng comparator và chính sách khóa trùng của cây.

## 8. Độ phức tạp của một phép quay

Một phép quay chỉ thực hiện một số lượng cố định thao tác tham chiếu:

- Đọc một hoặc hai nút.
- Lưu cây con giữa.
- Gán lại hai liên kết con.
- Trả về gốc mới.
- Có thể cập nhật một số metadata cục bộ như height hoặc balance factor.

Vì số phép gán không phụ thuộc số nút trong A, B, C:

\[
T_{\text{rotation}}=O(1).
\]

Bộ nhớ phụ cũng O(1) nếu chỉ dùng một số biến tham chiếu tạm.

Tuy nhiên, **một phép quay O(1) không có nghĩa toàn bộ thao tác insert/delete của cây cân bằng là O(1)**. Thuật toán vẫn phải tìm vị trí cập nhật và đi ngược đường tổ tiên để cập nhật metadata hoặc cân bằng. Với cây cân bằng chiều cao O(log n), đường đi đó thường O(log n).

### 8.1. Cập nhật chiều cao sau quay

Nếu mỗi nút lưu height, phải cập nhật các nút bị thay đổi cấu trúc. Với quy ước:

- Cây rỗng có height = -1.
- Lá có height = 0.
- Nút khác có height = 1 + max(height(left), height(right)).

Sau quay trái tại x thành y:

1. Cập nhật height của x trước, vì x đã trở thành con của y.
2. Cập nhật height của y sau, vì chiều cao y phụ thuộc chiều cao x mới.

Pseudocode:

~~~text
update_height(node):
    node.height = 1 + max(height(node.left), height(node.right))

rotate_left(x):
    y = x.right
    B = y.left

    y.left = x
    x.right = B

    update_height(x)
    update_height(y)
    return y
~~~

Nếu cập nhật theo thứ tự ngược, height của y có thể được tính dựa trên height cũ của x và trở nên sai.

## 9. Quay đơn và quay kép trong AVL

AVL là BST tự cân bằng với điều kiện tại mỗi nút:

\[
|height(left)-height(right)|\le 1.
\]

Đặt balance factor:

\[
BF(v)=height(v.left)-height(v.right).
\]

- BF = +1, 0 hoặc -1: nút đang cân bằng.
- BF > +1: cây con trái cao hơn quá mức.
- BF < -1: cây con phải cao hơn quá mức.

Sau chèn hoặc xóa, một số nút trên đường từ vị trí thay đổi lên gốc có thể vi phạm điều kiện. Thuật toán xác định trường hợp dựa trên hướng lệch và vị trí lệch sâu hơn.

### 9.1. Trường hợp LL: lệch trái–trái

Nút z mất cân bằng về trái; con trái y cũng nặng trái hoặc cân bằng. Quay phải tại z:

~~~text
Trước:                  Sau quay phải:

          z                       y
         / \                     / \
        y   C                   A   z
       / \                         / \
      A   B                       B   C
~~~

Đây là **một phép quay phải**.

### 9.2. Trường hợp RR: lệch phải–phải

Nút z mất cân bằng về phải; con phải y cũng nặng phải hoặc cân bằng. Quay trái tại z:

~~~text
Trước:                  Sau quay trái:

      z                         y
     / \                       / \
    A   y                     z   C
       / \                   / \
      B   C                 A   B
~~~

Đây là **một phép quay trái**.

### 9.3. Trường hợp LR: lệch trái–phải

Nút z nặng trái, nhưng con trái y nặng phải. Không thể chỉ quay phải tại z vì cấu trúc giữa cần đưa lên. Thực hiện:

1. Quay trái tại y.
2. Quay phải tại z.

~~~text
Trước:                    Sau hai lần quay:

          z                       x
         / \                     / \
        y   D                   y   z
       / \                     / \ / \
      A   x                   A  B C  D
         / \
        B   C
~~~

Sau bước đầu, x trở thành gốc cây con trái của z; bước thứ hai đưa x lên làm gốc vùng.

### 9.4. Trường hợp RL: lệch phải–trái

Nút z nặng phải, nhưng con phải y nặng trái. Thực hiện:

1. Quay phải tại y.
2. Quay trái tại z.

~~~text
Trước:                    Sau hai lần quay:

      z                           x
     / \                         / \
    A   y                       z   y
       / \                     / \ / \
      x   D                   A  B C  D
     / \
    B   C
~~~

### 9.5. Bảng nhận diện bốn trường hợp

| Trường hợp | Hướng từ z tới nút nặng hơn | Phép quay |
| --- | --- | --- |
| LL | Trái rồi trái | Quay phải tại z |
| RR | Phải rồi phải | Quay trái tại z |
| LR | Trái rồi phải | Quay trái tại con trái, rồi quay phải tại z |
| RL | Phải rồi trái | Quay phải tại con phải, rồi quay trái tại z |

Tên LL/RR/LR/RL mô tả đường đi từ nút mất cân bằng tới vị trí chèn làm nhánh nặng lên trong trường hợp chèn. Với xóa, việc chọn trường hợp cần xét balance factor của con; không nên chỉ suy ra từ hướng của nút vừa xóa.

## 10. Quay trong red-black tree và các cây khác

Red-black tree cũng dùng quay trái/phải để điều chỉnh hình dạng, nhưng bất biến của nó gồm:

- Mỗi nút có màu đỏ hoặc đen.
- Gốc thường được quy ước màu đen.
- Nút đỏ không có con đỏ.
- Mọi đường từ một nút tới lá NIL có cùng số nút đen (black-height), theo định nghĩa của biến thể.

**Phép quay tự nó chỉ bảo toàn thứ tự BST**. Nó không tự đảm bảo các quy tắc màu đỏ/đen sau chèn hoặc xóa. Thuật toán red-black phải kết hợp quay với **đổi màu** và các trường hợp sửa vi phạm.

Các cấu trúc khác cũng dùng phép quay:

- **Splay tree:** đưa nút vừa truy cập lên gần hoặc tới gốc bằng các chuỗi quay, nhằm đạt bảo đảm khấu hao.
- **Treap:** kết hợp thứ tự BST theo key với thứ tự heap theo priority; quay để khôi phục priority sau chèn/xóa.
- **AVL:** dùng chiều cao/balance factor và các trường hợp LL/RR/LR/RL.

Không nên áp dụng một quy tắc quay độc lập mà bỏ qua bất biến bổ sung của loại cây đang cài.

## 11. Những lỗi thường gặp khi cài đặt phép quay

1. **Không lưu B trước khi gán lại liên kết.** Mất cả cây con giữa.
2. **Không trả về gốc mới.** Caller tiếp tục giữ gốc cũ, làm mất đường tới một phần cây.
3. **Quay ở cây con nhưng không gắn lại với cha.** Phần cây vừa quay bị tách khỏi cấu trúc tổng.
4. **Quên cập nhật root của toàn cây.** Khi quay tại gốc, gốc mới phải được lưu.
5. **Đổi nhầm trái/phải.** Quay trái và quay phải là hai phép đối xứng; nhầm hướng có thể tạo chu trình hoặc sai BST.
6. **Quên cập nhật parent pointer.** Liên kết đi xuống và đi lên không còn nhất quán.
7. **Quên cập nhật height hoặc balance metadata.** Cây có thể vẫn là BST nhưng validator cân bằng báo sai hoặc thao tác sau dùng metadata lỗi.
8. **Cập nhật height sai thứ tự.** Nút cũ trở thành con phải/cần cập nhật trước gốc mới.
9. **Tưởng phép quay tự cân bằng toàn cây.** Quay chỉ là thao tác cục bộ; thuật toán phải chọn vị trí và chuỗi quay đúng.
10. **Nhầm bảo toàn BST với bảo toàn AVL/red-black.** Thứ tự khóa có thể đúng nhưng điều kiện cân bằng/màu vẫn sai.
11. **Cho rằng quay thay đổi thứ tự inorder.** Nếu cài đúng, thứ tự inorder phải giữ nguyên.
12. **Không kiểm tra trường hợp thiếu pivot.** Quay trái cần con phải; quay phải cần con trái.
13. **Chỉ kiểm tra vài khóa tìm kiếm.** Cần validator toàn cục và so sánh inorder trước/sau.
14. **Không xét khóa trùng/comparator.** Điều kiện thứ tự nghiêm ngặt trong validator phải khớp chính sách dữ liệu.

## 12. Kiểm thử phép quay theo bất biến

Với một phép quay đúng, có thể kiểm tra đồng thời:

- Tập khóa trước và sau giống nhau.
- Inorder trước và sau giống nhau.
- Validator BST trả true sau quay.
- Số nút không đổi.
- Gốc vùng quay đúng như dự kiến.
- Cây con giữa B vẫn truy cập được.
- Nếu có parent pointer hoặc metadata, chúng vẫn nhất quán.

Ví dụ các kiểm tra quan trọng:

~~~python
root = Node(20)
root.left = Node(10)
root.right = Node(40)
root.right.left = Node(30)
root.right.right = Node(50)

before = inorder(root)
before_size = len(before)

new_root = rotate_left(root)

assert inorder(new_root) == before
assert len(inorder(new_root)) == before_size
assert validate_bst(new_root)
assert new_root.key == 40
assert new_root.left.right.key == 30

restored_root = rotate_right(new_root)

assert inorder(restored_root) == before
assert validate_bst(restored_root)
assert restored_root.key == 20
~~~

Kiểm thử âm:

~~~python
try:
    rotate_left(Node(10))  # không có con phải
    assert False, "Phải từ chối quay trái"
except ValueError:
    pass

try:
    rotate_right(Node(10))  # không có con trái
    assert False, "Phải từ chối quay phải"
except ValueError:
    pass
~~~

Trong môi trường thực, nên thêm kiểm thử cho quay cây con trái/phải của một parent, cây con giữa rỗng, cây con giữa có nhiều nút, gốc toàn cây, và cập nhật metadata sau quay.

## 13. Độ phức tạp và vai trò trong thao tác cân bằng

Một phép quay đơn:

- Thời gian thay đổi liên kết: **O(1)**.
- Bộ nhớ phụ: **O(1)**.
- Số nút: không đổi.
- Thứ tự inorder: không đổi.

Một phép quay kép là hai phép quay đơn nên phần thay đổi liên kết vẫn **O(1)**.

Tuy nhiên, thao tác chèn/xóa trên AVL hoặc red-black tree còn phải:

1. Tìm vị trí nút: O(log n) khi cây đang cân bằng.
2. Thêm/xóa và nối lại liên kết.
3. Cập nhật chiều cao, balance factor hoặc màu trên đường tổ tiên.
4. Thực hiện một số phép quay phù hợp.

Do đó thao tác cập nhật tổng thể vẫn O(log n) theo bảo đảm của cấu trúc cân bằng. **Không được lấy O(1) của một phép quay để kết luận insert/delete O(1).**

## 14. Bài tập tự luyện và gợi ý

**Bài 1.** Với cây gốc x = 20, cây con trái A = {10}, con phải y = 40, cây con trái B = {30}, cây con phải C = {50}, hãy vẽ kết quả sau quay trái tại x.

*Gợi ý:* Gốc mới 40; 20 thành con trái; 30 chuyển thành con phải của 20; 50 vẫn là con phải của 40.

**Bài 2.** Vì sao phải lưu B = y.left trước khi gán y.left = x trong phép quay trái?

*Gợi ý:* B là cây con nằm giữa x và y theo thứ tự khóa. Nếu ghi đè trước khi lưu, mất tham chiếu tới B.

**Bài 3.** Hãy chứng minh inorder trước và sau quay trái đều là A, x, B, y, C.

*Gợi ý:* Trước quay: duyệt A, x, cây con y gồm B, y, C. Sau quay: cây con x gồm A, x, B, sau đó y và C.

**Bài 4.** Một cây con đang là con phải của P. Sau khi quay phải tại gốc cây con, caller cần cập nhật liên kết nào?

*Gợi ý:* Gán P.right bằng gốc mới mà hàm quay trả về.

**Bài 5.** Nếu node có parent pointer, những nút nào cần cập nhật parent sau quay trái?

*Gợi ý:* Gốc mới y nhận parent cũ của x; x.parent = y; B.parent = x nếu B tồn tại; parent cũ phải trỏ tới y hoặc root toàn cây phải đổi.

**Bài 6.** Quay trái có thể làm cây thấp hơn trong mọi trường hợp không?

*Gợi ý:* Không. Phép quay bảo toàn thứ tự nhưng thay đổi chiều cao cục bộ; thuật toán cân bằng chọn phép quay dựa trên metadata và hình dạng cụ thể.

**Bài 7.** Một AVL bị lệch trái rồi phải (LR). Cần thực hiện những phép quay nào và theo thứ tự nào?

*Gợi ý:* Quay trái tại con trái trước, sau đó quay phải tại nút mất cân bằng.

**Bài 8.** Vì sao một phép quay có thể giữ BST nhưng vẫn chưa khôi phục red-black tree?

*Gợi ý:* Quay không tự cập nhật màu và black-height. Cần các quy tắc đổi màu/sửa vi phạm riêng.

**Bài 9.** Một phép quay đơn có bao nhiêu thao tác tham chiếu cốt lõi và độ phức tạp là gì, không tính cập nhật metadata trên đường tổ tiên?

*Gợi ý:* Một số cố định phép đọc/gán liên kết; O(1) thời gian và O(1) bộ nhớ phụ.

**Bài 10.** Vì sao BST có inorder tăng trước khi quay vẫn phải được kiểm tra sau khi cài đặt rotation?

*Gợi ý:* Lỗi con trỏ có thể làm mất cây con hoặc nối sai vị trí. So sánh inorder và validator toàn cục kiểm tra cả dữ liệu lẫn cấu trúc sau thao tác.

## 15. Ghi nhớ trọng tâm

- **Quay trái** tại x cần x có con phải y; y lên làm gốc vùng, x thành con trái của y, cây con giữa B chuyển thành con phải của x.
- **Quay phải** tại y cần y có con trái x; x lên làm gốc vùng, y thành con phải của x, B chuyển thành con trái của y.
- Thứ tự khóa trước và sau quay vẫn là **A, x, B, y, C**; vì vậy inorder không đổi và bất biến BST được bảo toàn.
- Phải **lưu cây con giữa trước khi ghi đè liên kết**, trả về gốc mới và nối lại đúng cha hoặc root toàn cây.
- Nếu có parent pointer hoặc metadata như height/subtree size, phải cập nhật chúng nhất quán; trong AVL, cập nhật nút cũ trước rồi gốc mới.
- Một phép quay đơn hoặc quay kép có chi phí cục bộ **O(1)**; điều đó không làm toàn bộ insert/delete của cây cân bằng trở thành O(1).
- AVL dùng LL, RR, LR, RL để chọn quay đơn/kép; red-black tree còn cần đổi màu và kiểm tra black-height.
- **Quay bảo toàn thứ tự BST, không tự bảo toàn mọi bất biến cân bằng**. Thuật toán của từng loại cây quyết định khi nào quay và phải cập nhật metadata nào.

Phép quay là một thao tác nhỏ nhưng có vai trò lớn: nó thay đổi hình dạng cây để giảm chiều cao mà vẫn giữ nguyên thứ tự khóa. Khi hiểu được vị trí của cây con giữa B và chứng minh được inorder không đổi, bạn có thể đọc, cài đặt và kiểm tra các thuật toán AVL hoặc red-black tree với nền tảng vững chắc hơn.
