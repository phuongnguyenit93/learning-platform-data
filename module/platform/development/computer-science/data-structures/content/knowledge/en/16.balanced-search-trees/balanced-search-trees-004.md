# Bốn trường hợp mất cân bằng khi chèn vào AVL

## 1. Vì sao cây AVL cần xoay sau khi chèn?

Một **cây tìm kiếm nhị phân (Binary Search Tree — BST)** lưu khóa theo thứ tự: khóa nhỏ hơn đi về nhánh trái, khóa lớn hơn đi về nhánh phải theo quy tắc so sánh đã chọn. Nếu chèn lần lượt các khóa 10, 20, 30 vào BST thông thường, cây có thể trở thành một đường nghiêng phải:

~~~text
10
  \
   20
     \
      30
~~~

Tìm kiếm khi đó phải đi qua nhiều nút; với n khóa, chiều cao có thể tăng tới n−1 cạnh và thao tác tìm/chèn/xóa có thể tốn O(n). **AVL tree** giữ cây BST cân bằng theo chiều cao để chiều cao luôn O(log n). Sau khi chèn, nếu một nút mất cân bằng, AVL sửa hình dạng bằng các phép **xoay (rotation)**.

Bốn trường hợp mất cân bằng kinh điển khi chèn là:

- **LL (Left-Left):** chèn vào nhánh trái của con trái.
- **RR (Right-Right):** chèn vào nhánh phải của con phải.
- **LR (Left-Right):** chèn vào nhánh phải của con trái.
- **RL (Right-Left):** chèn vào nhánh trái của con phải.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, chúng ta học cấu trúc dữ liệu như mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; tập trung vào **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ** để chọn cấu trúc phù hợp. Bài thuộc chương **Cây tìm kiếm cân bằng** này tập trung vào cách nhận diện bốn mẫu và chọn phép xoay đúng để khôi phục bất biến AVL sau thao tác chèn.

Sau bài học, bạn có thể:

1. Phát biểu bất biến BST và điều kiện cân bằng AVL.
2. Tính chiều cao và **balance factor (BF)** theo một quy ước nhất quán.
3. Nhận diện LL, RR, LR, RL từ đường đi chèn.
4. Thực hiện đúng xoay phải, xoay trái, xoay kép và cập nhật liên kết cha/con.
5. Theo dõi cập nhật chiều cao từ nút vừa chèn lên gốc.
6. Giải thích vì sao chèn AVL có O(log n) thời gian.
7. Viết và kiểm thử các hàm xoay cùng thao tác insert cơ bản.

## 2. Hai bất biến phải được giữ đồng thời

AVL là một **BST tự cân bằng**. Mỗi nút phải tuân theo hai nhóm điều kiện.

### 2.1. Bất biến thứ tự BST

Với một nút có khóa k:

- Mọi khóa ở cây con trái phải nhỏ hơn k.
- Mọi khóa ở cây con phải phải lớn hơn k.
- Quy tắc xử lý khóa trùng phải được xác định rõ; ví dụ bài này **không cho phép khóa trùng**.

Điều kiện trên áp dụng cho **toàn bộ cây con**, không chỉ hai con trực tiếp. Nếu một nút 25 nằm trong cây con trái của 30 thì 25 vẫn phải nhỏ hơn 30, dù nó có thể nằm sâu nhiều cấp.

### 2.2. Bất biến cân bằng AVL

Với mỗi nút v, chiều cao cây con trái và phải chênh nhau không quá 1:

\[
\boxed{|height(v.left)-height(v.right)|\le1.}
\]

Nếu điều kiện này đúng ở **mọi nút**, cây là AVL.

### 2.3. Quy ước chiều cao trong bài

Ta đo chiều cao bằng **số cạnh**:

- Cây rỗng có chiều cao −1.
- Nút lá có chiều cao 0.
- Nút có con có chiều cao \(1+\max(h_L,h_R)\).

\[
height(v)=1+\max(height(v.left),height(v.right)).
\]

Với quy ước này, nút lá có hai cây con rỗng, nên:

\[
height(leaf)=1+\max(-1,-1)=0.
\]

Quy ước này giúp các công thức xoay và code bên dưới nhất quán. Một số tài liệu cho cây rỗng height=0 và lá height=1; số đo lệch 1 nhưng **quy tắc cân bằng và hình dạng không đổi**.

## 3. Balance factor: công cụ phát hiện mất cân bằng

Trong bài này, **balance factor** của nút v được định nghĩa:

\[
\boxed{BF(v)=height(v.left)-height(v.right).}
\]

Do đó:

| BF | Ý nghĩa |
| ---: | --- |
| +1 | Cây con trái cao hơn 1 |
| 0 | Hai cây con cao bằng nhau |
| −1 | Cây con phải cao hơn 1 |
| +2 | Lệch trái quá mức, cần xử lý |
| −2 | Lệch phải quá mức, cần xử lý |

Một nút thỏa AVL khi:

\[
BF(v)\in\{-1,0,+1\}.
\]

**Chú ý dấu:** Một số tài liệu dùng \(BF=height(right)-height(left)\), khiến dấu đổi ngược. Không được lấy bảng dấu của quy ước này áp dụng cho code dùng quy ước kia.

### 3.1. Ví dụ đọc BF

~~~text
       30
      /
     20
    /
   10
~~~

Ở nút 30, cây con trái có chiều cao 1 và cây con phải rỗng có chiều cao −1:

\[
BF(30)=1-(-1)=+2.
\]

Nút 30 mất cân bằng trái. Nhưng để chọn xoay đơn hay xoay kép, cần nhìn **hướng của nhánh con cao hơn**, tức nút 20 và đường đi tiếp theo.

## 4. Nhận diện mẫu từ đường đi chèn

Giả sử trước khi chèn, cây là AVL. Khi chèn một khóa mới bằng quy tắc BST, chỉ những nút trên đường từ vị trí chèn trở về gốc mới có thể thay đổi chiều cao.

Gọi z là **tổ tiên thấp nhất bị mất cân bằng đầu tiên** khi đi từ nút vừa chèn ngược lên gốc. Đặt:

- y là con của z nằm trên đường đi tới khóa mới.
- x là con của y nằm tiếp trên đường đi tới khóa mới.

Hướng của hai cạnh z→y và y→x xác định trường hợp:

| z→y | y→x | Trường hợp | Phép sửa |
| --- | --- | --- | --- |
| Trái | Trái | **LL** | Xoay phải tại z |
| Phải | Phải | **RR** | Xoay trái tại z |
| Trái | Phải | **LR** | Xoay trái tại y, rồi xoay phải tại z |
| Phải | Trái | **RL** | Xoay phải tại y, rồi xoay trái tại z |

~~~text
Đường từ z tới vị trí chèn:

LL: z -> left  -> left
RR: z -> right -> right
LR: z -> left  -> right
RL: z -> right -> left
~~~

Tên gọi phản ánh **hai lần rẽ liên tiếp**, không phải giá trị khóa lớn/nhỏ theo một cách đo độc lập.

## 5. Trường hợp LL — Left-Left

### 5.1. Cách tạo ra LL

Chèn các khóa theo thứ tự **30, 20, 10**:

~~~text
Sau khi chèn 30:
    30

Sau khi chèn 20:
    30
   /
  20

Sau khi chèn 10:
      30  <- BF = +2
     /
    20
   /
  10
~~~

Khóa mới 10 đi từ 30 sang trái (20), rồi tiếp tục sang trái (10). Đây là mẫu **LL**.

### 5.2. Xoay phải tại z

Gọi z = 30 và y = 20. Ta xoay phải quanh z:

~~~text
Trước:
        z(30)
        /
      y(20)
      /
    x(10)

Xoay phải tại z:

       y(20)
       /   \
    x(10)  z(30)
~~~

Nút y lên làm gốc của vùng cây; z trở thành con phải của y. Nếu y có một cây con phải T2, T2 sẽ chuyển thành **cây con trái của z**:

~~~text
Trước:
          z
         /
        y
       / \
      T1 T2

Sau:
          y
         / \
        T1  z
           /
          T2
~~~

Thứ tự BST vẫn được giữ vì:

\[
T1<y<T2<z
\]

theo ranh giới khóa thích hợp; các khóa trong T2 vốn nằm giữa y và z nên sau xoay vẫn nằm ở cây con trái của z.

### 5.3. Kết quả

~~~text
       20
      /  \
    10    30
~~~

- Thứ tự BST: 10 < 20 < 30.
- BF của 20 = 0.
- BF của 10 và 30 = 0.
- Chiều cao toàn cây giảm từ 2 cạnh xuống 1 cạnh.

**Quy tắc LL: một lần xoay phải tại z.**

## 6. Trường hợp RR — Right-Right

### 6.1. Cách tạo ra RR

Chèn các khóa **10, 20, 30**:

~~~text
Sau khi chèn 10:
    10

Sau khi chèn 20:
    10
      \
       20

Sau khi chèn 30:
    10  <- BF = -2
      \
       20
         \
          30
~~~

Đường đi từ z=10 là phải rồi phải, nên đây là **RR**.

### 6.2. Xoay trái tại z

~~~text
Trước:
    z(10)
       \
       y(20)
          \
          x(30)

Xoay trái tại z:

       y(20)
       /   \
    z(10)  x(30)
~~~

Nếu y có cây con trái T2, T2 chuyển thành cây con **phải của z**:

~~~text
Trước:
    z
     \
      y
     / \
    T2 T3

Sau:
       y
      / \
     z  T3
      \
      T2
~~~

T2 vốn lớn hơn z nhưng nhỏ hơn y; sau xoay nó nằm bên phải z và bên trái y, giữ đúng thứ tự BST.

### 6.3. Kết quả

~~~text
       20
      /  \
    10    30
~~~

**Quy tắc RR: một lần xoay trái tại z.** Đây là trường hợp đối xứng với LL.

## 7. Trường hợp LR — Left-Right

### 7.1. Cách tạo ra LR

Chèn các khóa **30, 10, 20**:

~~~text
Sau khi chèn 30:
    30

Sau khi chèn 10:
    30
   /
  10

Sau khi chèn 20:
      30  <- BF = +2
     /
    10
      \
       20
~~~

Đường từ z=30 đi trái tới y=10, rồi rẽ phải tới x=20. Đây là **LR**. Xoay phải ngay tại 30 sẽ không giải quyết đúng hình dạng; cần đưa x lên giữa trước.

### 7.2. Bước 1: xoay trái tại y

~~~text
Trước:
      z(30)
     /
   y(10)
      \
       x(20)

Xoay trái tại y:

      z(30)
     /
   x(20)
   /
 y(10)
~~~

Sau bước này, vùng cây trở thành mẫu LL tại z.

### 7.3. Bước 2: xoay phải tại z

~~~text
       x(20)
       /   \
    y(10)  z(30)
~~~

Nút x trở thành gốc vùng cây, y là con trái và z là con phải. Thứ tự BST 10 < 20 < 30 được bảo toàn.

### 7.4. Trường hợp LR tổng quát có cây con T1, T2, T3, T4

~~~text
Trước:
             z
            /
           y
          / \
         T1  x
            / \
           T2 T3

Sau hai phép xoay:
             x
           /   \
          y     z
         / \   / \
        T1 T2 T3 T4
~~~

Các cây con giữ đúng khoảng khóa:

\[
T1<y<T2<x<T3<z<T4.
\]

Trong đó các ký hiệu biểu diễn ranh giới thứ tự, không đòi mọi khóa trong mỗi cây con phải là một giá trị đơn.

**Quy tắc LR: xoay trái tại y, sau đó xoay phải tại z.**

## 8. Trường hợp RL — Right-Left

### 8.1. Cách tạo ra RL

Chèn các khóa **10, 30, 20**:

~~~text
Sau khi chèn 10:
    10

Sau khi chèn 30:
    10
      \
       30

Sau khi chèn 20:
    10  <- BF = -2
      \
       30
      /
     20
~~~

Từ z=10 đi phải tới y=30, sau đó rẽ trái tới x=20. Đây là **RL**.

### 8.2. Bước 1: xoay phải tại y

~~~text
Trước:
    z(10)
       \
       y(30)
       /
      x(20)

Xoay phải tại y:

    z(10)
       \
       x(20)
          \
          y(30)
~~~

Sau đó ta có mẫu RR tại z.

### 8.3. Bước 2: xoay trái tại z

~~~text
       x(20)
       /   \
    z(10)  y(30)
~~~

Nút x lên giữa, z trở thành con trái, y thành con phải. Thứ tự BST được bảo toàn.

### 8.4. Trường hợp RL tổng quát

~~~text
Trước:
       z
        \
         y
        / \
       x   T4
      / \
     T2 T3

Sau:
         x
       /   \
      z     y
     / \   / \
    T1 T2 T3 T4
~~~

Ở đây z có cây con trái T1, y có cây con phải T4; sau xoay, các cây con T2, T3 được chuyển về các vị trí giữ đúng thứ tự:

\[
T1<z<T2<x<T3<y<T4.
\]

**Quy tắc RL: xoay phải tại y, sau đó xoay trái tại z.**

## 9. Bảng ghi nhớ bốn trường hợp

Với quy ước \(BF=height(left)-height(right)\):

| Trường hợp | Dấu hiệu tại z | Đường đi chèn | Thao tác |
| --- | --- | --- | --- |
| **LL** | BF(z) = +2, nhánh trái nặng | Trái → trái | Xoay phải(z) |
| **RR** | BF(z) = −2, nhánh phải nặng | Phải → phải | Xoay trái(z) |
| **LR** | BF(z) = +2, nhánh trái nặng nhưng con trái lệch phải | Trái → phải | Xoay trái(y), xoay phải(z) |
| **RL** | BF(z) = −2, nhánh phải nặng nhưng con phải lệch trái | Phải → trái | Xoay phải(y), xoay trái(z) |

Một cách nhớ ngắn:

~~~text
Hai hướng giống nhau (LL, RR) -> xoay đơn.
Hai hướng đổi nhau (LR, RL)   -> xoay kép.

LL: phải tại z
RR: trái tại z
LR: trái tại y, rồi phải tại z
RL: phải tại y, rồi trái tại z
~~~

## 10. Quy trình chèn và tìm nút mất cân bằng đầu tiên

Giả sử cây ban đầu là AVL và khóa mới không trùng khóa đã có. Quy trình chèn:

1. **Đi xuống theo BST:** so sánh khóa mới với khóa hiện tại, đi trái nếu nhỏ hơn, phải nếu lớn hơn.
2. **Chèn tại vị trí rỗng:** tạo nút lá mới.
3. **Đi ngược lên gốc:** cập nhật chiều cao từng nút trên đường đi.
4. **Kiểm tra BF:** nếu BF nằm ngoài −1..+1, nút đó mất cân bằng.
5. **Nhìn đường đi chèn:** xác định LL, RR, LR hay RL và xoay tại đúng nút.
6. **Nối lại cây:** gốc mới của cây con sau xoay phải được gắn lại với cha cũ; nếu xoay ở gốc toàn cây thì cập nhật root.

### 10.1. Vì sao chỉ đường từ nút mới lên gốc có thể thay đổi?

Chèn một nút lá không làm thay đổi các cây con nằm ngoài đường tổ tiên của vị trí chèn. Chiều cao chỉ có thể tăng tại:

~~~text
          root
           |
           A
           |
           B
           |
        parent
           |
        new leaf
~~~

Do đó, không cần quét toàn bộ cây sau mỗi lần chèn. Ta cập nhật từ nút cha của lá mới trở lên, dừng khi tới gốc hoặc khi biết chiều cao cây con không còn tăng.

### 10.2. Nút mất cân bằng đầu tiên

Khi đi từ nút vừa chèn lên trên, **z là tổ tiên thấp nhất có |BF(z)| = 2**. Đây là nút mất cân bằng đầu tiên gặp trên đường đi ngược lên. Ta xác định y là con của z trên đường chèn và x là con của y trên đường chèn.

Với thao tác **chèn** vào AVL hợp lệ, xử lý trường hợp tại z làm chiều cao cây con gốc z trở lại bằng chiều cao của nó **trước lần chèn mới nhất**. Vì vậy, các tổ tiên phía trên không bị tăng chiều cao thêm do nhánh này; chỉ cần một lần cân bằng tại nút z đầu tiên.

Điều này là một khác biệt quan trọng so với **xóa** trong AVL: sau khi xóa và xoay, chiều cao cây con có thể tiếp tục giảm, nên có thể cần tiếp tục cân bằng ở nhiều tổ tiên phía trên. Bài này tập trung vào **chèn**.

### 10.3. Dấu BF của con giúp chọn xoay

Với quy ước BF = height(left) − height(right):

- Nếu BF(z) = +2, y = z.left. Nếu y nghiêng trái hoặc cân bằng theo cách xử lý tổng quát, xoay phải; nếu y nghiêng phải, xoay kép LR.
- Nếu BF(z) = −2, y = z.right. Nếu y nghiêng phải hoặc cân bằng theo cách xử lý tổng quát, xoay trái; nếu y nghiêng trái, xoay kép RL.

Trong **chèn AVL**, tại nút mất cân bằng đầu tiên, BF(y) không bằng 0: chiều cao của cây con y đã tăng do nhánh chứa khóa mới. Vì vậy có thể phân biệt LL/LR bằng dấu dương/âm, và RR/RL tương tự. Khi viết hàm dùng chung cho **xóa**, cần xét riêng trường hợp BF(y)=0.

## 11. Cập nhật chiều cao khi xoay

Phép xoay thay đổi vị trí nút nhưng không thay đổi thứ tự inorder. Sau khi nối lại con trỏ, cần cập nhật trường height.

### 11.1. Xoay phải

Trước:

~~~text
          z
         /
        y
       / \
      T1 T2
~~~

Sau:

~~~text
          y
         / \
        T1  z
           /
          T2
~~~

Các bước:

1. Lưu y = z.left.
2. Lưu T2 = y.right.
3. Gắn y.right = z.
4. Gắn z.left = T2.
5. Cập nhật height(z) trước.
6. Cập nhật height(y) sau.
7. Trả về y làm gốc mới của cây con.

**Vì sao cập nhật z trước?** Sau xoay, z là nút thấp hơn. Chiều cao mới của y phụ thuộc vào chiều cao các con mới của y, trong đó có z. Nếu cập nhật y trước, giá trị có thể dựa trên height(z) cũ.

### 11.2. Xoay trái

Đối xứng với xoay phải:

~~~text
Trước:
    z
     \
      y
     / \
    T2 T3

Sau:
       y
      / \
     z  T3
      \
      T2
~~~

Các bước:

1. Lưu y = z.right.
2. Lưu T2 = y.left.
3. Gắn y.left = z.
4. Gắn z.right = T2.
5. Cập nhật height(z) trước.
6. Cập nhật height(y) sau.
7. Trả về y.

### 11.3. Xoay kép không phải phép đổi giá trị

LR và RL là **hai phép xoay con trỏ liên tiếp**. Ta không hoán đổi key giữa các nút; mỗi nút vẫn giữ nguyên khóa của nó. Điều này rất quan trọng nếu nút còn mang payload, ID hoặc tham chiếu từ nơi khác.

## 12. Python: hiện thực AVL với bốn trường hợp chèn

Mã dưới đây dùng chiều cao cây rỗng = −1, lá = 0 và **không cho phép khóa trùng**. Mỗi phép xoay trả về **gốc mới của cây con**; lời gọi đệ quy phải nhận lại giá trị này để nối cây đúng.

~~~python
class AVLNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.height = 0  # Nút mới là lá.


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
    if y is None:
        raise ValueError("xoay phải cần có con trái")
    t2 = y.right

    y.right = z
    z.left = t2

    update_height(z)  # Nút thấp hơn cập nhật trước.
    update_height(y)
    return y


def rotate_left(z):
    y = z.right
    if y is None:
        raise ValueError("xoay trái cần có con phải")
    t2 = y.left

    y.left = z
    z.right = t2

    update_height(z)
    update_height(y)
    return y


def avl_insert(root, key):
    if root is None:
        return AVLNode(key)

    if key < root.key:
        root.left = avl_insert(root.left, key)
    elif key > root.key:
        root.right = avl_insert(root.right, key)
    else:
        raise ValueError("không cho phép khóa trùng")

    update_height(root)
    bf = balance_factor(root)

    # LL: lệch trái và khóa mới nằm bên trái con trái.
    if bf > 1 and key < root.left.key:
        return rotate_right(root)

    # RR: lệch phải và khóa mới nằm bên phải con phải.
    if bf < -1 and key > root.right.key:
        return rotate_left(root)

    # LR: lệch trái, khóa mới nằm bên phải con trái.
    if bf > 1 and key > root.left.key:
        root.left = rotate_left(root.left)
        return rotate_right(root)

    # RL: lệch phải, khóa mới nằm bên trái con phải.
    if bf < -1 and key < root.right.key:
        root.right = rotate_right(root.right)
        return rotate_left(root)

    return root
~~~

### 12.1. Vì sao phải gán lại root?

Ví dụ:

~~~python
root = avl_insert(root, 30)
root = avl_insert(root, 20)
root = avl_insert(root, 10)
~~~

Sau khi chèn 10, xoay phải biến 20 thành gốc mới. Nếu viết **avl_insert(root, 10)** mà bỏ kết quả trả về, biến root bên ngoài vẫn trỏ tới nút 30 cũ. Cây có thể mất phần gốc mới trong cách quản lý tham chiếu của ứng dụng.

Tương tự, trong đệ quy, câu lệnh **root.left = ...** hoặc **root.right = ...** là cách gắn lại gốc cây con sau khi phép xoay trả về.

### 12.2. Vì sao không lưu parent trong ví dụ?

Để tập trung vào bốn mẫu xoay, lớp AVLNode không có liên kết parent. Hàm đệ quy trả gốc cây con mới cho cha gọi nó. Trong cài đặt có parent pointer, sau mỗi xoay phải cập nhật cả:

- Liên kết từ cha cũ tới gốc cây con mới.
- parent của gốc mới.
- parent của nút bị hạ xuống.
- parent của cây con trung gian T2 nếu nó tồn tại.

Nếu quên một trong các liên kết, phép xoay có thể giữ được hình vẽ cục bộ nhưng làm hỏng đường đi lên hoặc tạo liên kết cha không nhất quán.

## 13. Kiểm thử bốn trường hợp chèn

Mỗi chuỗi dưới đây bắt đầu từ cây rỗng. Ta chèn đúng ba khóa để tạo hình dạng mất cân bằng đơn giản nhất:

~~~python
def inorder(root):
    if root is None:
        return []
    return inorder(root.left) + [root.key] + inorder(root.right)


def build_avl(values):
    root = None
    for value in values:
        root = avl_insert(root, value)
    return root


ll_root = build_avl([30, 20, 10])
rr_root = build_avl([10, 20, 30])
lr_root = build_avl([30, 10, 20])
rl_root = build_avl([10, 30, 20])

for tree in (ll_root, rr_root, lr_root, rl_root):
    assert tree.key == 20
    assert tree.left.key == 10
    assert tree.right.key == 30
    assert tree.height == 1
    assert inorder(tree) == [10, 20, 30]
~~~

Cả bốn chuỗi đều cho kết quả cuối giống nhau:

~~~text
       20
      /  \
    10    30
~~~

Nhưng **đường đi tạo ra mất cân bằng khác nhau**, vì thế thứ tự và loại phép xoay phải đúng với mẫu. Một kết quả cuối đúng trên ví dụ ba nút chưa đủ chứng minh hàm xoay đúng cho cây có nhiều cây con T1..T4; cần kiểm thử thêm ở mục 15.

## 14. Xác thực bất biến BST và AVL

Ta cần kiểm tra đồng thời:

1. Khóa trong cây thỏa thứ tự BST.
2. Trường height lưu trong mỗi nút đúng với cấu trúc thật.
3. BF của mọi nút thuộc −1, 0, +1.

~~~python
def validate_avl(root):
    def visit(node, lower, upper):
        if node is None:
            return -1

        if lower is not None and not lower < node.key:
            raise AssertionError("vi phạm cận dưới BST")
        if upper is not None and not node.key < upper:
            raise AssertionError("vi phạm cận trên BST")

        left_h = visit(node.left, lower, node.key)
        right_h = visit(node.right, node.key, upper)
        actual_h = 1 + max(left_h, right_h)

        if node.height != actual_h:
            raise AssertionError("height lưu bị sai")
        if abs(left_h - right_h) > 1:
            raise AssertionError("vi phạm cân bằng AVL")
        return actual_h

    return visit(root, None, None)


for tree in (ll_root, rr_root, lr_root, rl_root):
    assert validate_avl(tree) == 1
~~~

Hàm dùng **cận dưới/cận trên** để kiểm thứ tự toàn cây. Chỉ so sánh cha với hai con trực tiếp là chưa đủ: một nút có thể nằm sâu trong cây con trái nhưng lại lớn hơn tổ tiên ở phía trên, khiến BST sai dù mọi cặp cha–con trực tiếp có vẻ đúng.

Với n nút, validate duyệt mỗi nút một lần, mất **O(n) thời gian** và O(h) bộ nhớ đệ quy. Nó phù hợp với kiểm thử và debug; không cần chạy lại toàn bộ sau từng phép chèn trong hệ thống tối ưu nếu các thao tác đã bảo đảm bất biến.

## 15. Kiểm thử xoay với các cây con trung gian

Các ví dụ ba khóa chưa bao phủ việc **T1, T2, T3, T4** có thể là cây con không rỗng. Để chắc chắn phép xoay không làm mất chúng, hãy kiểm thử thứ tự inorder trước và sau khi xoay.

### 15.1. Kiểm tra xoay phải bảo toàn thứ tự

~~~python
#        40
#       /
#     20
#    /  \
#  10   30
#
# Cây con T1=10, T2=30 và cây phải T4=None
# được bảo toàn khi xoay phải tại 40 (mẫu LL).
z = AVLNode(40)
y = AVLNode(20)
y.left = AVLNode(10)
y.right = AVLNode(30)
z.left = y

before = inorder(z)
rotated = rotate_right(z)
after = inorder(rotated)

assert before == [10, 20, 30, 40]
assert after == before
assert validate_avl(rotated) >= 0
~~~

Ví dụ trên tạo một nút z có BF=+2 theo mẫu LL, đồng thời có cây con T2 không rỗng. Nó kiểm tra phép xoay **bảo toàn thứ tự** và chiều cao được cập nhật.

### 15.2. Kiểm tra xoay trái

~~~python
#        20
#       /  \
#     10    40
#          /  \
#        30    50
#                \
#                 60
z = AVLNode(20)
z.left = AVLNode(10)
y = AVLNode(40)
y.left = AVLNode(30)
y.right = AVLNode(50)
y.right.right = AVLNode(60)
z.right = y

before = inorder(z)
rotated = rotate_left(z)
after = inorder(rotated)

assert before == [10, 20, 30, 40, 50, 60]
assert after == before
assert validate_avl(rotated) >= 0
~~~

### 15.3. Kiểm thử chuỗi chèn dài

~~~python
def check_sequence(values):
    root = None
    for value in values:
        root = avl_insert(root, value)
        validate_avl(root)
    return root


ascending = check_sequence(list(range(100)))
descending = check_sequence(list(range(99, -1, -1)))
mixed = check_sequence([
    50, 20, 80, 10, 30, 70, 90, 25, 27, 26,
    60, 65, 64, 63, 62, 61, 5, 4, 3, 2, 1
])

assert len(inorder(ascending)) == 100
assert len(inorder(descending)) == 100
assert len(inorder(mixed)) == 21
~~~

Chèn tăng dần hoặc giảm dần là các đầu vào dễ làm BST thường lệch thành chuỗi. AVL phải duy trì chiều cao logarithmic và thứ tự inorder đúng sau **mỗi lần chèn**, không chỉ sau khi chèn xong toàn bộ.

## 16. Vì sao chiều cao AVL là O(log n)?

Điều kiện cân bằng AVL giới hạn chênh lệch chiều cao hai cây con tại mọi nút. Để có chiều cao h lớn nhất với số nút ít nhất, một nút có thể có:

- Một cây con cao h−1.
- Cây con còn lại cao tối thiểu h−2.

Nếu \(N(h)\) là số nút tối thiểu của AVL có chiều cao h (đếm cạnh), ta có:

\[
N(-1)=0,\qquad N(0)=1,
\]

\[
\boxed{N(h)=1+N(h-1)+N(h-2).}
\]

Đây là truy hồi kiểu Fibonacci. Dãy tăng theo hàm mũ theo h, vì vậy số nút n phải tăng ít nhất theo cấp số nhân khi h tăng:

\[
n\ge N(h)\quad\Longrightarrow\quad h=O(\log n).
\]

Kết quả này giải thích lý do các thao tác tìm kiếm và chèn đi theo một đường từ gốc xuống hoặc từ lá lên có số bước logarithmic.

### 16.1. Minh họa dãy số nút tối thiểu

| Chiều cao h (cạnh) | N(h) tối thiểu |
| ---: | ---: |
| −1 | 0 |
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 7 |
| 4 | 12 |
| 5 | 20 |
| 6 | 33 |

Một AVL cao 6 cạnh cần ít nhất 33 nút. Nếu có 33 nút mà cây cao hơn mức này, ít nhất một nút đã vi phạm điều kiện cân bằng.

## 17. Độ phức tạp của thao tác chèn AVL

Gọi n là số nút và h là chiều cao AVL. Ta có h = O(log n).

| Công việc | Chi phí | Lý do |
| --- | --- | --- |
| Tìm vị trí chèn | O(h) = O(log n) | Đi theo một đường BST |
| Tạo nút lá | O(1) | Cấp phát và khởi tạo một nút |
| Cập nhật height trên đường về | O(h) | Mỗi tổ tiên được xử lý một lần |
| Kiểm tra BF tại mỗi tổ tiên | O(1) mỗi nút | Đọc hai trường height |
| Xoay đơn | O(1) | Thay đổi số liên kết cố định |
| Xoay kép | O(1) | Hai phép xoay đơn |
| Tổng chèn | **O(log n)** | Tìm kiếm và cập nhật theo đường cao O(log n) |
| Bộ nhớ đệ quy | O(log n) | Độ sâu lời gọi theo chiều cao cây |

Trong một lần **chèn AVL**, chỉ cần cân bằng tại **nút mất cân bằng đầu tiên** từ dưới lên; phép xoay đơn hoặc kép dùng tối đa hai thao tác xoay nguyên thủy. Việc cập nhật height có thể tiếp tục trên đường về, nhưng chiều cao cây con đã cân bằng không tăng thêm so với trước lần chèn, nên không phát sinh mất cân bằng mới ở tổ tiên phía trên.

### 17.1. So sánh với BST thường

| Cấu trúc | Tìm | Chèn | Chiều cao xấu nhất |
| --- | --- | --- | --- |
| BST không cân bằng | O(h), xấu nhất O(n) | O(h), xấu nhất O(n) | n−1 |
| AVL | O(log n) | O(log n) | O(log n) |

Đổi lại, AVL cần lưu **height hoặc balance factor**, thực hiện xoay và cập nhật metadata. Nếu ứng dụng cần rất nhiều lần tìm kiếm và muốn chiều cao chặt, AVL là lựa chọn phù hợp. Nếu cập nhật thường xuyên và chấp nhận một mức cân bằng khác, có thể cân nhắc các cây tự cân bằng khác theo yêu cầu.

## 18. Những lỗi thường gặp khi xoay AVL

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nhầm dấu BF | Chọn sai trường hợp xoay | Viết rõ BF = left − right ở đầu code |
| LL lại xoay trái | Cây vẫn lệch hoặc sai thứ tự | LL dùng xoay phải tại z |
| RR lại xoay phải | Cây vẫn lệch hoặc sai thứ tự | RR dùng xoay trái tại z |
| LR chỉ xoay phải một lần | Nút giữa không lên đúng vị trí | Xoay trái tại y rồi phải tại z |
| RL chỉ xoay trái một lần | Nút giữa không lên đúng vị trí | Xoay phải tại y rồi trái tại z |
| Bỏ qua cây con T2 | Làm mất nút hoặc phá BST | Lưu T2 trước khi thay liên kết |
| Cập nhật height nút mới trước nút cũ | Height dùng dữ liệu stale | Cập nhật nút bị hạ xuống trước |
| Không gán lại gốc cây con | Mất gốc mới sau xoay | Hàm xoay trả root mới, caller gán lại |
| Không nối root mới vào cha cũ | Cây bị tách thành nhiều phần | Cập nhật liên kết cha hoặc nhận root từ đệ quy |
| So sánh chỉ cha với con trực tiếp | Có thể bỏ lọt lỗi BST ở sâu hơn | Kiểm bằng cận dưới/cận trên toàn cây |
| Quên khóa trùng | Hành vi chèn không rõ ràng | Đặc tả reject, count hoặc bucket riêng |
| Dùng logic chèn cho xóa | Có thể bỏ sót các tổ tiên cần cân bằng | Xóa AVL có quy trình cập nhật/rotation riêng |

### 18.1. Cây con T2 là phần dễ làm mất nhất

Trong xoay phải, T2 nằm giữa y và z. Sau khi y lên làm gốc, T2 phải chuyển thành **con trái của z**. Trong xoay trái, T2 chuyển thành **con phải của z**. Không được gán đè trước khi lưu tham chiếu T2.

~~~text
Right rotation:
    y.right = z
    z.left  = T2

Left rotation:
    y.left  = z
    z.right = T2
~~~

Nếu T2 bị bỏ, các khóa trong cây con đó sẽ biến mất khỏi cây; nếu gắn nhầm phía, thứ tự BST bị vi phạm.

## 19. Chọn loại xoay từ BF của z và y

Ngoài việc nhìn đường đi của khóa mới, ta có thể nhận diện dựa trên BF:

Với quy ước \(BF=height(left)-height(right)\):

- **BF(z)=+2:** cây trái nặng.
  - Nếu **BF(y)≥0** trong logic xoay tổng quát, xoay phải tại z.
  - Nếu **BF(y)<0**, xoay trái tại y rồi xoay phải tại z.
- **BF(z)=−2:** cây phải nặng.
  - Nếu **BF(y)≤0** trong logic xoay tổng quát, xoay trái tại z.
  - Nếu **BF(y)>0**, xoay phải tại y rồi xoay trái tại z.

Trong **chèn**, nút y trên đường chèn thường có BF khác 0 ở thời điểm z đạt ±2, nên quy tắc dấu này xác định đúng LL/RR/LR/RL. Điều kiện bằng 0 được ghi ở đây để tránh nhầm khi đọc thuật toán **xóa** AVL, nơi nó có thể xuất hiện.

~~~text
Nếu z lệch trái (BF=+2):
    y = z.left
    BF(y) >= 0 -> Right rotation(z)
    BF(y) <  0 -> Left(y), Right(z)

Nếu z lệch phải (BF=-2):
    y = z.right
    BF(y) <= 0 -> Left rotation(z)
    BF(y) >  0 -> Right(y), Left(z)
~~~

## 20. Mini project: xây chỉ mục tra cứu bằng AVL

**Bối cảnh:** Một ứng dụng quản lý mã hồ sơ cần tra cứu theo ID nguyên. Dữ liệu đến theo bất kỳ thứ tự nào; có thể tăng dần, giảm dần hoặc theo đợt ngẫu nhiên. BST thường có nguy cơ biến thành chuỗi khi đầu vào đã sắp thứ tự. Ta dùng AVL để duy trì chiều cao thấp.

### 20.1. Yêu cầu chức năng

Xây một chỉ mục hỗ trợ:

1. **insert(id):** thêm ID duy nhất; báo rõ nếu ID đã tồn tại.
2. **contains(id):** tìm ID theo quy tắc BST.
3. **inorder():** xuất ID tăng dần.
4. **height():** trả chiều cao theo cạnh, cây rỗng = −1.
5. **validate():** kiểm thứ tự BST, height lưu và BF của mọi nút.
6. **report():** trả số nút, chiều cao, số phép xoay và loại xoay đã dùng.

### 20.2. Các bất biến

- Mỗi ID chỉ xuất hiện một lần.
- Mọi ID trong cây con trái nhỏ hơn khóa nút; mọi ID trong cây con phải lớn hơn.
- Height của mỗi nút bằng \(1+\max(h_L,h_R)\).
- Với mọi nút, \(|BF|\le1\).
- Sau mỗi insert thành công, gốc mới được trả về và giữ lại.
- Các phép xoay không làm mất cây con T2 hoặc thay đổi thứ tự inorder.

### 20.3. Kịch bản kiểm thử

| Kịch bản | Dãy chèn | Kết quả mong đợi |
| --- | --- | --- |
| LL | 30, 20, 10 | Gốc 20, một xoay phải |
| RR | 10, 20, 30 | Gốc 20, một xoay trái |
| LR | 30, 10, 20 | Gốc 20, xoay trái rồi phải |
| RL | 10, 30, 20 | Gốc 20, xoay phải rồi trái |
| Tăng dần | 1..1000 | AVL hợp lệ sau từng lần chèn |
| Giảm dần | 1000..1 | AVL hợp lệ sau từng lần chèn |
| Trộn lẫn | Một dãy không theo thứ tự | Inorder tăng dần, mọi BF hợp lệ |
| Trùng khóa | Chèn một ID hai lần | Báo lỗi hoặc trả trạng thái duplicate theo API |

### 20.4. Đo và giải thích

Với mỗi dãy đầu vào, ghi:

- Số lượng khóa n.
- Chiều cao cuối cùng h.
- Số lần xoay đơn và xoay kép.
- Số phép so sánh khóa khi chèn.
- Số nút được kiểm tra khi validate.

So sánh với BST thường trên dãy tăng dần. BST thường có thể có h=n−1; AVL giữ h=O(log n). **Validate O(n)** là công việc kiểm tra toàn cây, không tính vào chi phí insert chuẩn O(log n).

### 20.5. Tiêu chí hoàn thành

Project đạt yêu cầu khi cả bốn trường hợp được tạo đúng, mọi phép chèn giữ bất biến, inorder luôn tăng, khóa trùng được xử lý nhất quán và kết quả đo thể hiện được khác biệt giữa BST thường với AVL trên đầu vào có thứ tự.

## 21. Bài tập tự luyện và gợi ý

### Bài 1 — Nhận diện LL

Chèn lần lượt 40, 25, 10 vào AVL rỗng. Nút nào mất cân bằng đầu tiên? Cần xoay gì?

**Gợi ý:** 40 lệch trái; đường đi trái–trái. Xoay phải tại 40; gốc mới là 25.

### Bài 2 — Nhận diện RR

Chèn 5, 15, 27. Xác định trường hợp và gốc sau khi cân bằng.

**Gợi ý:** Phải–phải, RR; xoay trái tại 5; gốc mới là 15.

### Bài 3 — Nhận diện LR

Chèn 50, 20, 35. Vì sao chỉ xoay phải tại 50 chưa đủ? Nêu thứ tự hai phép xoay.

**Gợi ý:** Đường trái–phải. Xoay trái tại 20 để 35 lên, rồi xoay phải tại 50.

### Bài 4 — Nhận diện RL

Chèn 20, 60, 40. Hãy vẽ cây trước/sau và nêu hai phép xoay.

**Gợi ý:** Đường phải–trái; xoay phải tại 60, rồi xoay trái tại 20. Gốc vùng cây là 40.

### Bài 5 — Tính balance factor

Một nút z có cây con trái cao 3 và phải cao 1. Tính BF theo quy ước bài này. z có vi phạm AVL không?

**Gợi ý:** BF=3−1=+2; có, lệch trái quá mức.

### Bài 6 — Nhầm quy ước BF

Một tài liệu định nghĩa BF = right height − left height. Nếu BF của nút theo tài liệu đó là −2, cây nặng bên nào?

**Gợi ý:** Nặng bên trái. Dấu ngược với quy ước của bài.

### Bài 7 — Xoay phải và cây con T2

Trước khi xoay phải tại z, y=z.left và T2=y.right. Sau xoay, T2 nằm ở đâu?

**Gợi ý:** T2 trở thành z.left. Phải lưu T2 trước khi gán y.right=z.

### Bài 8 — Xoay trái và cây con T2

Trước khi xoay trái tại z, y=z.right và T2=y.left. Sau xoay, T2 nằm ở đâu?

**Gợi ý:** T2 trở thành z.right.

### Bài 9 — Cập nhật chiều cao

Sau xoay phải, nút z bị hạ xuống thành con phải của y. Nên cập nhật height(z) hay height(y) trước?

**Gợi ý:** Cập nhật z trước vì height(y) phụ thuộc height(z) mới.

### Bài 10 — Gốc mới

Một phép xoay tại root trả về một nút mới. Nếu caller không gán lại root, rủi ro là gì?

**Gợi ý:** Caller vẫn giữ tham chiếu tới nút cũ, có thể không còn trỏ vào gốc cây; phần cây có thể bị mất khỏi đường truy cập chính.

### Bài 11 — Chỉ đường tổ tiên thay đổi

Sau khi chèn một lá, những nút nào có thể thay đổi height? Vì sao không phải mọi nút trong cây?

**Gợi ý:** Chỉ các tổ tiên trên đường từ cha của lá mới lên gốc; cây con ngoài đường không thay đổi.

### Bài 12 — Nút mất cân bằng đầu tiên

Khi đi ngược từ lá vừa chèn lên, ta gặp hai nút có BF=2. Nút nào được gọi là z cho lần sửa đầu tiên?

**Gợi ý:** Nút thấp hơn, tức tổ tiên đầu tiên gặp khi đi ngược lên từ vị trí chèn.

### Bài 13 — Full BST không có nghĩa AVL

Một BST có mỗi nút trong đúng hai con nhưng các lá ở độ sâu 2 và 10. Có chắc AVL không?

**Gợi ý:** Không. Full chỉ nói về số con, AVL giới hạn chênh lệch chiều cao ở từng nút.

### Bài 14 — Phân tích chiều cao

Một AVL có 100.000 khóa. Chiều cao có tăng tuyến tính theo 100.000 không? Nêu cận tiệm cận.

**Gợi ý:** Không; chiều cao O(log n), do số nút tối thiểu theo chiều cao tăng theo dãy Fibonacci.

### Bài 15 — Khóa trùng

Hàm avl_insert ở mục 12 ném ValueError nếu chèn khóa trùng. Vì sao phải quy định rõ chính sách này?

**Gợi ý:** Nếu không rõ, cùng khóa có thể bị bỏ, đếm nhiều lần hoặc đặt tùy tiện vào một phía; điều đó ảnh hưởng bất biến BST và tìm/xóa.

### Bài 16 — Kiểm tra toàn cây

Vì sao chỉ kiểm BF ở gốc chưa đủ để kết luận một cây là AVL?

**Gợi ý:** Một cây con sâu bên dưới có thể đã mất cân bằng dù BF của gốc nằm trong −1..1. Phải kiểm mọi nút.

### Bài 17 — Xoay kép

Vẽ các cây con T1, T2, T3, T4 trước và sau LR. Cây con nào chuyển sang làm cây phải của y sau xoay?

**Gợi ý:** T2; sau xoay LR, y trở thành con trái của x và có T1/T2.

### Bài 18 — Chèn dãy tăng

Chèn dãy 1,2,3,4,5,6 vào BST thường và AVL. Cấu trúc nào có thể cao tuyến tính, cấu trúc nào giữ chiều cao logarithmic?

**Gợi ý:** BST thường có thể thành chuỗi; AVL xoay để giữ cân bằng sau từng lần chèn.

### Bài 19 — Kiểm thử bất biến

Viết test sau mỗi lần chèn để kiểm thứ tự inorder, height lưu, BF của mọi nút và số lượng khóa.

**Gợi ý:** Dùng validate_avl, so inorder với dãy đã sắp xếp và kiểm len(inorder(root)) bằng số khóa duy nhất đã chèn.

### Bài 20 — Phân biệt chèn và xóa

Vì sao sau một lần chèn chỉ cần sửa tại nút mất cân bằng đầu tiên, còn sau xóa có thể phải cân bằng tiếp ở tổ tiên phía trên?

**Gợi ý:** Sau xoay do chèn, chiều cao cây con được khôi phục về trước lần chèn; sau xóa, chiều cao cây con có thể tiếp tục giảm qua nhiều mức.

## 22. Checklist và tổng kết

Trước khi thực hiện xoay trong AVL, hãy kiểm:

1. **Quy ước height:** cây rỗng là −1 hay 0?
2. **Quy ước BF:** left−right hay right−left?
3. **Nút z:** đã tìm đúng tổ tiên thấp nhất mất cân bằng chưa?
4. **Nút y và x:** đường từ z tới khóa mới là LL, RR, LR hay RL?
5. **Xoay đơn/kép:** hai hướng giống nhau hay đổi hướng?
6. **T2:** đã lưu cây con trung gian trước khi thay liên kết?
7. **Thứ tự BST:** inorder trước và sau xoay có giữ nguyên không?
8. **Height:** đã cập nhật nút bị hạ xuống trước nút được nâng lên?
9. **Root mới:** caller đã gán lại gốc cây con hoặc gốc toàn cây?
10. **Parent pointer:** nếu có, đã cập nhật tất cả liên kết hai chiều?
11. **Khóa trùng:** API có chính sách rõ?
12. **Kiểm thử:** đã thử cả bốn chuỗi chèn, cây con T1..T4, dãy tăng/giảm và xác thực mọi nút?

### Những điểm cần nhớ

- AVL đồng thời giữ **thứ tự BST** và **điều kiện cân bằng** tại mọi nút.
- Với \(BF=height(left)-height(right)\), BF=+2 là lệch trái, BF=−2 là lệch phải.
- **LL:** xoay phải tại z; **RR:** xoay trái tại z.
- **LR:** xoay trái tại y rồi xoay phải tại z.
- **RL:** xoay phải tại y rồi xoay trái tại z.
- Xoay phải chuyển T2 thành con trái của z; xoay trái chuyển T2 thành con phải của z.
- Luôn cập nhật height của nút bị hạ xuống trước nút được nâng lên.
- Chèn AVL mất O(log n), với tối đa một lần cân bằng tại nút mất cân bằng đầu tiên (một xoay đơn hoặc hai xoay đơn thành xoay kép).

**Kết luận:** Bốn trường hợp LL, RR, LR và RL mô tả chính xác hướng đường đi làm cây AVL mất cân bằng sau khi chèn. Nhận diện đúng hai lần rẽ giúp chọn xoay đơn hoặc xoay kép; thực hiện đúng phép xoay đòi hỏi bảo toàn cây con trung gian, thứ tự BST, cập nhật chiều cao và gắn lại gốc cây con. Khi các bất biến này được giữ, AVL duy trì chiều cao O(log n), giúp tìm kiếm và chèn hiệu quả ngay cả với dãy khóa đầu vào đã có thứ tự.


