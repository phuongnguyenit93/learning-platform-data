# Duy trì thông tin cây con sau chèn, xóa và quay

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Cây tăng cường

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cây tăng cường (augmented tree) và bất biến metadata của cây con.
2. Thiết kế phép tính lại metadata từ nút, cây con trái và cây con phải.
3. Duy trì kích thước, tổng, min/max hoặc metadata tùy chỉnh sau chèn và xóa.
4. Cập nhật đúng metadata khi thực hiện phép quay trái/phải trong cây cân bằng.
5. Giải thích vì sao phải tính lại nút cũ trước, nút mới sau khi quay.
6. Dùng subtree size để hỗ trợ rank và select trong order-statistic tree.
7. Mô tả cách subtree max-endpoint hỗ trợ interval tree.
8. Phân tích chi phí thời gian và bộ nhớ của cây tăng cường.
9. Kiểm tra metadata bằng cách dựng lại giá trị kỳ vọng từ cấu trúc cây.

## 1. Vì sao cần tăng cường cây?

Một cây tìm kiếm nhị phân (BST) sắp xếp khóa theo thứ tự:

- Mọi khóa ở cây con trái nhỏ hơn khóa tại nút.
- Mọi khóa ở cây con phải lớn hơn khóa tại nút (với chính sách khóa trùng được quy định riêng).

BST hỗ trợ tìm kiếm, chèn và xóa theo chiều cao h của cây. Nếu cây được cân bằng, h = O(log n). Tuy nhiên, một số truy vấn cần thông tin tổng hợp của cả cây con:

- Có bao nhiêu phần tử nhỏ hơn hoặc bằng khóa x?
- Phần tử đứng thứ k trong thứ tự tăng dần là gì?
- Tổng các giá trị trong cây con là bao nhiêu?
- Khoảng thời gian lớn nhất kết thúc ở đâu trong một cây con?
- Có khoảng nào giao với truy vấn [a, b] không?

Nếu mỗi truy vấn phải duyệt cả cây con, chi phí có thể lên tới O(n). Ta có thể lưu thêm metadata ở mỗi nút để trả lời nhanh hơn.

**Cây tăng cường (augmented tree)** là cây lưu thêm thông tin được suy ra từ nút và các cây con của nó. Metadata được duy trì như một phần của bất biến cấu trúc.

Ví dụ, mỗi nút lưu số nút trong cây con:

~~~text
          8 [size=7]
         /          \
     3 [3]          12 [3]
    /   \           /   \
  1 [1] 6 [1]     10 [1] 14 [1]
~~~

Số trong ngoặc vuông là kích thước cây con tính cả nút hiện tại. Từ metadata này, ta có thể tìm phần tử thứ k mà không duyệt mọi nút.

## 2. Bất biến metadata của cây con

Gọi x là một nút. Cây con gốc x gồm:

- Cây con trái của x.
- Chính nút x.
- Cây con phải của x.

Một metadata thường được định nghĩa bằng hàm:

~~~text
M(x) = combine(M(left(x)), value(x), M(right(x)))
~~~

Trong đó:

- M(x) là metadata tại nút x.
- left(x), right(x) là hai nút con; cây rỗng có giá trị metadata cơ sở.
- value(x) là dữ liệu tại nút.
- combine là phép gộp thông tin từ hai cây con và nút hiện tại.

Ta gọi thao tác tính lại này là **pull**, **recompute** hoặc **update**.

### 2.1. Metadata phải được suy ra cục bộ

Một thiết kế tốt cho cây tăng cường cho phép tính M(x) chỉ từ:

1. Metadata của con trái.
2. Dữ liệu của x.
3. Metadata của con phải.

Như vậy, sau khi một liên kết con thay đổi, ta chỉ cần tính lại các nút trên đường đi ngược về gốc.

Nếu để tính M(x) phải duyệt toàn bộ cây con x, mỗi lần chèn/xóa có thể trở nên rất tốn kém và làm mất lợi ích của cây cân bằng.

### 2.2. Ví dụ: subtree size

Kích thước cây con:

~~~text
size(null) = 0
size(x) = size(x.left) + 1 + size(x.right)
~~~

Đây là phép gộp có chi phí O(1): chỉ cần đọc hai số nguyên và cộng.

### 2.3. Ví dụ: subtree sum

Nếu mỗi nút lưu một số value:

~~~text
sum(null) = 0
sum(x) = sum(x.left) + x.value + sum(x.right)
~~~

Khi thay đổi value của một nút, phải tính lại sum ở nút đó rồi truyền cập nhật lên các tổ tiên.

### 2.4. Ví dụ: subtree minimum và maximum

Với giá trị số:

~~~text
min(null) = +infinity
min(x) = min(min(x.left), x.value, min(x.right))

max(null) = -infinity
max(x) = max(max(x.left), x.value, max(x.right))
~~~

Các giá trị cơ sở +infinity và -infinity giúp công thức không cần nhiều nhánh đặc biệt. Trong code, có thể dùng None và kiểm tra tường minh nếu miền dữ liệu không có vô cực.

## 3. Thiết kế phép pull

Một hàm pull thường cập nhật tất cả metadata của một nút từ các con hiện tại:

~~~python
def pull(node):
    left_size = node.left.size if node.left else 0
    right_size = node.right.size if node.right else 0
    node.size = left_size + 1 + right_size

    left_sum = node.left.total if node.left else 0
    right_sum = node.right.total if node.right else 0
    node.total = left_sum + node.value + right_sum
~~~

Sau khi gọi pull(node), các trường size và total của node phải đúng với cấu trúc con đang gắn tại thời điểm đó.

### 3.1. Pull phải được gọi theo thứ tự nào?

Nếu một thao tác làm thay đổi cây con của x, hãy tính lại x sau khi các con của x đã đúng.

Khi cập nhật cả đường từ một nút lên gốc, thứ tự là **từ dưới lên trên**:

~~~text
changed node
     |
     v
parent
     |
     v
grandparent
     |
     v
root
~~~

Nếu cập nhật cha trước con, cha sẽ đọc metadata cũ của con và lưu kết quả sai.

### 3.2. Nhiều metadata có thể dùng chung một lần pull

Một nút có thể lưu:

- size: số nút trong cây con.
- total: tổng value.
- minimum: giá trị nhỏ nhất.
- maximum: giá trị lớn nhất.

Một lần pull có thể tính lại tất cả. Chi phí vẫn O(1) nếu mỗi trường chỉ cần một số phép toán cố định.

### 3.3. Metadata phụ thuộc vào thứ tự

Một số thông tin không chỉ là phép cộng hoặc min/max. Ví dụ, ta có thể lưu chuỗi hash của thứ tự inorder, số lần xuất hiện một màu, hoặc số đoạn giao với một vùng.

Phép gộp cần giữ đúng thứ tự:

~~~text
M(x) = combine(M(left), value(x), M(right))
~~~

Không được đổi chỗ trái và phải nếu combine không giao hoán. Cấu trúc cây có thể thay đổi hình dạng sau quay, nhưng thứ tự inorder của khóa vẫn phải được bảo toàn.

## 4. Khi nào metadata có thể cập nhật cục bộ?

Một metadata phù hợp để tăng cường cây tìm kiếm thường có các tính chất:

1. Có thể tính từ metadata của con trái, dữ liệu nút và metadata của con phải.
2. Phép tính có chi phí nhỏ, thường O(1).
3. Khi thay đổi cấu trúc cục bộ, chỉ một số nút bị ảnh hưởng trực tiếp.
4. Có thể tính lại các nút đó theo thứ tự phụ thuộc từ dưới lên.

Ví dụ phù hợp:

| Metadata | Công thức tại x | Ứng dụng |
| --- | --- | --- |
| size | size(L) + 1 + size(R) | rank, select |
| sum | sum(L) + value(x) + sum(R) | Tổng theo thứ tự khóa |
| min | min(min(L), value(x), min(R)) | Giá trị nhỏ nhất trong cây con |
| max | max(max(L), value(x), max(R)) | Giá trị lớn nhất trong cây con |
| height | 1 + max(height(L), height(R)) | Cân bằng AVL |
| max_high | max(high(x), max_high(L), max_high(R)) | Interval tree |

Không phải mọi metadata đều cập nhật O(1). Nếu metadata lưu danh sách tất cả phần tử trong cây con, việc gộp có thể tốn O(size(subtree)). Khi đó cần một thiết kế khác hoặc chấp nhận chi phí cao hơn.

## 5. Duy trì metadata khi chèn

Khi chèn khóa mới vào BST:

1. Tìm vị trí lá theo quy tắc BST.
2. Tạo nút mới với metadata cơ sở.
3. Gắn nút vào cha.
4. Tính lại metadata của cha.
5. Tiếp tục tính lại metadata của các tổ tiên tới gốc.
6. Nếu cây cân bằng cần quay, cập nhật metadata tại các nút bị quay.

Ví dụ chèn khóa 4:

~~~text
Trước:              Sau:
      5                  5
     /                  /
    2                  2
                      / \
                     1   4
~~~

Sau khi gắn 4, size của nút 2 tăng từ 1 lên 3; size của nút 5 tăng tương ứng. Metadata ở các tổ tiên khác trên đường tìm kiếm cũng cần được tính lại.

### 5.1. Metadata khởi tạo ở nút mới

Với một nút lá:

~~~text
size = 1
sum = value
min = value
max = value
height = 1
~~~

Nếu có trường metadata khác, phải xác định giá trị cơ sở tương ứng. Không được để trường chưa khởi tạo nhưng lại được pull ở cha.

### 5.2. Chèn trong cây cân bằng

Trong AVL hoặc red-black tree, chèn có thể làm thay đổi cấu trúc qua một hoặc nhiều phép quay. Mỗi lần quay thay đổi quan hệ cha-con của một vùng nhỏ.

Ta phải:

- Tính lại metadata của các nút trong vùng quay.
- Tiếp tục cập nhật các tổ tiên phía trên vùng quay nếu metadata của cây con tổng thể đã thay đổi.

Các chi tiết thứ tự pull được trình bày ở phần 7.

## 6. Duy trì metadata khi xóa

Xóa nút trong BST có ba trường hợp:

1. Nút lá: bỏ liên kết từ cha.
2. Nút có một con: nối cha trực tiếp với con.
3. Nút có hai con: thay nút bằng successor (hoặc predecessor), rồi xóa successor ở vị trí cũ.

Trong cả ba trường hợp, metadata của những nút có cây con thay đổi phải được tính lại từ dưới lên.

### 6.1. Xóa nút lá

~~~text
Trước:              Sau khi xóa 4:
      5                    5
     /                    /
    2                    2
   / \                  /
  1   4                1
~~~

Nút 2 và các tổ tiên của nó có metadata thay đổi. Nếu nút 2 là gốc, chỉ cần pull gốc.

### 6.2. Xóa nút có một con

Nếu xóa x và x chỉ có con trái L:

~~~text
parent -> x -> L
~~~

Ta nối parent trực tiếp với L. Metadata cần cập nhật bắt đầu ở parent và đi lên gốc. Nếu x là gốc, L trở thành gốc mới và metadata của L vốn đã đúng cho cây con của nó.

### 6.3. Xóa nút có hai con

Giả sử x có hai con. Chọn successor s là nút nhỏ nhất trong cây con phải:

1. Tìm s và cha cũ của s.
2. Thay dữ liệu/khóa tại x bằng dữ liệu của s hoặc thay nút theo cách triển khai.
3. Xóa s khỏi vị trí cũ; s có thể có con phải nhưng không có con trái.
4. Tính lại metadata từ vị trí xóa s đi lên, bao gồm x.

Điểm dễ sai: nếu chỉ sao chép khóa successor vào x mà quên cập nhật metadata trên đường từ cha cũ của successor lên x, các size/sum/min/max sẽ sai.

Nếu successor là con phải trực tiếp của x, đường cập nhật bắt đầu ở x. Nếu successor nằm sâu hơn, phải cập nhật toàn bộ đường đi từ cha cũ của successor.

### 6.4. Xóa trong cây cân bằng

Xóa có thể làm cây mất cân bằng ở nhiều tổ tiên trên đường lên gốc. Mỗi lần cân bằng lại có thể thực hiện quay. Sau mỗi phép quay, metadata cục bộ phải được tính lại trước khi tiếp tục đi lên.

Vì vậy, một thao tác xóa trong AVL có thể cần cập nhật metadata và kiểm tra cân bằng tại O(log n) nút trên đường về gốc.

## 7. Duy trì metadata khi quay cây

Phép quay thay đổi quan hệ cha-con trong một vùng nhỏ nhưng giữ nguyên thứ tự inorder của các khóa. Đây là điểm quan trọng: metadata dựa trên **tập phần tử của cây con** có thể được tính lại cục bộ sau quay.

### 7.1. Quay phải

Trước khi quay phải tại x:

~~~text
        x
       / \
      y   C
     / \
    A   B
~~~

Sau khi quay phải:

~~~text
        y
       / \
      A   x
         / \
        B   C
~~~

Các bước:

1. y = x.left.
2. B = y.right.
3. Gắn y.right = x.
4. Gắn x.left = B.
5. Tính lại metadata của x.
6. Tính lại metadata của y.

**Phải pull x trước y** vì sau quay, x là con phải mới của y. Khi pull y, metadata của x phải đã đúng.

~~~python
def rotate_right(x):
    y = x.left
    if y is None:
        raise ValueError("right rotation requires a left child")

    middle = y.right
    y.right = x
    x.left = middle

    pull(x)  # x đã nhận cây con trái mới
    pull(y)  # y gộp metadata của A và cây con x mới
    return y
~~~

Hàm trả về gốc mới của vùng vừa quay. Caller phải gắn kết quả này vào liên kết của cha hoặc cập nhật root của toàn cây.

### 7.2. Quay trái

Trước khi quay trái tại x:

~~~text
      x
     / \
    A   y
       / \
      B   C
~~~

Sau khi quay trái:

~~~text
        y
       / \
      x   C
     / \
    A   B
~~~

Ta thực hiện đối xứng:

1. y = x.right.
2. B = y.left.
3. Gắn y.left = x.
4. Gắn x.right = B.
5. Pull x trước.
6. Pull y sau.

~~~python
def rotate_left(x):
    y = x.right
    if y is None:
        raise ValueError("left rotation requires a right child")

    middle = y.left
    y.left = x
    x.right = middle

    pull(x)
    pull(y)
    return y
~~~

### 7.3. Vì sao thứ tự pull quan trọng?

Sau quay trái, y là gốc mới còn x trở thành con trái của y. Công thức metadata của y đọc metadata của x:

~~~text
M(y) = combine(M(x), value(y), M(C))
~~~

Nếu pull y trước x, nó sẽ đọc metadata cũ của x, vốn được tính trên cây con phải cũ trước khi quay. Kết quả tại y có thể sai dù các con trỏ đã đúng.

Quy tắc chung: tính lại các nút theo thứ tự **từ nút nằm thấp hơn trong cấu trúc mới lên nút nằm cao hơn**.

### 7.4. Metadata nào giữ nguyên ở gốc vùng quay?

Với metadata là phép tổng hợp không phụ thuộc hình dạng, chẳng hạn:

- subtree size;
- subtree sum;
- subtree min/max;
- tập hợp hoặc phép gộp có tính kết hợp theo thứ tự inorder;

toàn bộ các phần tử trong vùng quay không đổi. Vì vậy metadata của gốc vùng quay sau khi pull thường bằng metadata của gốc cũ trước quay. Nếu cha của vùng quay chỉ phụ thuộc vào metadata tổng hợp này, cha không nhất thiết phải tính lại chỉ vì phép quay.

Tuy nhiên, metadata phụ thuộc hình dạng như **height** có thể thay đổi. Cân bằng AVL cũng phụ thuộc height của cây con, vì vậy cần tiếp tục cập nhật các tổ tiên theo quy tắc của AVL.

Không nên kết luận rằng mọi metadata ở các tổ tiên đều giữ nguyên. Hãy xác định rõ metadata là hàm của nội dung cây con hay của hình dạng cây.

## 8. Tăng cường cây AVL: size và sum

Ta có thể kết hợp metadata nghiệp vụ với metadata phục vụ cân bằng:

- height để duy trì AVL.
- size để đếm số nút trong cây con.
- total để tính tổng value trong cây con.

~~~python
class Node:
    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1
        self.size = 1
        self.total = value


def height(node):
    return node.height if node else 0


def size(node):
    return node.size if node else 0


def total(node):
    return node.total if node else 0


def pull(node):
    if node is None:
        return

    node.height = 1 + max(
        height(node.left),
        height(node.right),
    )
    node.size = 1 + size(node.left) + size(node.right)
    node.total = (
        total(node.left)
        + node.value
        + total(node.right)
    )


def balance_factor(node):
    return height(node.left) - height(node.right)
~~~

Trong ví dụ này, khóa là duy nhất. Nếu hai bản ghi có cùng khóa, cần quy định cập nhật value, lưu danh sách value hoặc dùng khóa ghép.

### 8.1. Rebalance với metadata

Mọi nhánh rebalance phải gọi pull sau khi các liên kết con đã được cập nhật:

~~~python
def rebalance(node):
    if node is None:
        return None

    pull(node)
    balance = balance_factor(node)

    if balance > 1:
        if balance_factor(node.left) < 0:
            node.left = rotate_left(node.left)
        return rotate_right(node)

    if balance < -1:
        if balance_factor(node.right) > 0:
            node.right = rotate_right(node.right)
        return rotate_left(node)

    return node
~~~

Đoạn code này dùng các hàm rotate ở phần 7. Vì rotate cũng gọi pull, cả height, size và total đều được cập nhật sau mỗi phép quay.

### 8.2. Chèn đệ quy và truyền gốc cây con trở lại

~~~python
def insert(node, key, value):
    if node is None:
        return Node(key, value)

    if key < node.key:
        node.left = insert(node.left, key, value)
    elif key > node.key:
        node.right = insert(node.right, key, value)
    else:
        # Chính sách khóa trùng: cập nhật value.
        node.value = value

    return rebalance(node)
~~~

Mỗi lời gọi trả về gốc mới của cây con. Khi một phép quay xảy ra, caller nhận gốc mới và gắn lại vào liên kết tương ứng.

### 8.3. Xóa đệ quy và cập nhật từ successor

~~~python
def delete(node, key):
    if node is None:
        return None

    if key < node.key:
        node.left = delete(node.left, key)
    elif key > node.key:
        node.right = delete(node.right, key)
    else:
        if node.left is None:
            return node.right
        if node.right is None:
            return node.left

        successor = node.right
        while successor.left is not None:
            successor = successor.left

        node.key = successor.key
        node.value = successor.value
        node.right = delete(node.right, successor.key)

    return rebalance(node)
~~~

Với nút hai con, code sao chép key/value của successor rồi xóa successor khỏi cây con phải. Lời gọi đệ quy trả về cây con phải mới và rebalance từng nút trên đường trở lại, vì vậy metadata ở cha cũ của successor và nút đang xóa đều được cập nhật.

Với nút có 0 hoặc 1 con, trả trực tiếp cây con còn lại. Metadata của cây con đó vốn đã đúng; các tổ tiên sẽ được pull khi đệ quy quay về.

## 9. Metadata và phép gộp kết hợp

Nhiều phép tăng cường dựa trên một phép gộp có tính kết hợp. Ví dụ tổng:

~~~text
(a + b) + c = a + (b + c)
~~~

Do tính kết hợp, cách phân nhóm các phần tử thay đổi sau phép quay nhưng tổng toàn cây con vẫn như cũ.

Với dữ liệu theo thứ tự inorder, ta thường cần một phép gộp **kết hợp nhưng không nhất thiết giao hoán**. Ví dụ phép nối chuỗi:

~~~text
("ab" + "c") = "a" + ("bc")
~~~

Nhưng "ab" + "c" khác "c" + "ab". Vì vậy phải giữ thứ tự:

~~~text
aggregate(x) =
    aggregate(x.left)
    ⊗ value(x)
    ⊗ aggregate(x.right)
~~~

Nếu ⊗ kết hợp, có thể phân nhóm lại khi hình dạng cây thay đổi mà vẫn giữ thứ tự inorder. Nếu phép gộp không kết hợp, một phép quay có thể làm thay đổi kết quả tổng hợp dù tập khóa không đổi.

### 9.1. Giá trị cơ sở của cây rỗng

Phép gộp thường cần một giá trị đơn vị e sao cho:

~~~text
e ⊗ x = x
x ⊗ e = x
~~~

Ví dụ:

| Phép gộp | Giá trị cây rỗng |
| --- | --- |
| Tổng | 0 |
| Tích | 1 |
| Min | +infinity |
| Max | -infinity |
| Nối chuỗi | Chuỗi rỗng |
| Phép OR | False |
| Phép AND | True |

Chọn đúng giá trị cơ sở giúp công thức pull thống nhất cho nút có 0, 1 hoặc 2 con.

## 10. Order-statistic tree: rank và select

Một **order-statistic tree** là cây tìm kiếm có thứ tự được tăng cường bằng subtree size.

Với mỗi nút x:

~~~text
size(x) = size(x.left) + 1 + size(x.right)
~~~

Metadata này cho phép trả lời:

- **select(k):** tìm phần tử đứng thứ k trong thứ tự tăng dần.
- **rank(key):** đếm có bao nhiêu khóa nhỏ hơn key.

Trong phần này, k của select được đánh số từ 1; rank trả số lượng khóa nhỏ hơn key và vì thế có miền từ 0 đến n.

### 10.1. Tìm phần tử thứ k

Tại nút x, gọi L = size(x.left):

- Nếu k <= L, phần tử cần tìm nằm ở cây con trái.
- Nếu k = L+1, chính x là phần tử thứ k.
- Nếu k > L+1, đi sang cây con phải với chỉ số mới k-L-1.

~~~python
def select(node, k):
    if node is None or not 1 <= k <= node.size:
        return None

    while node is not None:
        left_size = size(node.left)

        if k <= left_size:
            node = node.left
        elif k == left_size + 1:
            return node
        else:
            k -= left_size + 1
            node = node.right

    return None
~~~

Mỗi bước đi xuống một tầng. Nếu cây cân bằng, thời gian O(log n).

### 10.2. Tính rank của một khóa

Ta duyệt theo quy tắc BST và cộng số nút chắc chắn nhỏ hơn key:

- Nếu key <= node.key, đi trái; các nút bên phải và node hiện tại không nhỏ hơn key.
- Nếu key > node.key, mọi nút trong cây con trái và node hiện tại đều nhỏ hơn key; cộng size(left)+1 rồi đi phải.

~~~python
def rank(node, key):
    """Đếm số khóa nhỏ hơn key; key có thể không tồn tại."""
    result = 0

    while node is not None:
        if key <= node.key:
            node = node.left
        else:
            result += size(node.left) + 1
            node = node.right

    return result
~~~

Nếu key có tồn tại, rank(key) là vị trí 0-based của nó. Nếu không tồn tại, rank là vị trí mà key sẽ được chèn vào để giữ thứ tự.

### 10.3. Tổng các khóa nhỏ hơn một ngưỡng

Nếu mỗi nút lưu total, ta có thể tính tổng value của các khóa nhỏ hơn key:

~~~python
def prefix_total_less_than(node, key):
    result = 0

    while node is not None:
        if key <= node.key:
            node = node.left
        else:
            result += total(node.left) + node.value
            node = node.right

    return result
~~~

Với khóa duy nhất và thứ tự so sánh nhất quán, tổng trên đoạn khóa nửa mở [low, high) là:

~~~python
def range_total(root, low, high):
    if high < low:
        raise ValueError("high must be >= low")
    return (
        prefix_total_less_than(root, high)
        - prefix_total_less_than(root, low)
    )
~~~

Hai lần đi từ gốc xuống, mỗi lần O(h). Với cây cân bằng, truy vấn O(log n). Công thức vẫn đúng nếu value âm vì nó dùng phép trừ tổng tiền tố, không dựa vào tính đơn điệu.

### 10.4. Ví dụ

~~~text
          8 [size=7]
         /          \
     3 [3]          12 [3]
    /   \           /   \
  1 [1] 6 [1]     10 [1] 14 [1]
~~~

- select(1) trả 1.
- select(4) trả 8.
- select(6) trả 12.
- rank(10) trả 4 vì có bốn khóa nhỏ hơn 10: 1, 3, 6, 8.
- rank(11) cũng trả 5 vì có năm khóa nhỏ hơn 11.

### 10.5. Khóa trùng trong order-statistic tree

Công thức size ở trên giả định mỗi khóa xuất hiện một lần. Nếu cho phép nhiều bản ghi có cùng khóa, cần chọn một mô hình:

- Mỗi khóa lưu một count; size đếm tổng số bản ghi, không chỉ số node.
- Mỗi node lưu một bucket các value cùng khóa.
- Dùng khóa ghép (key, unique_id) để tạo thứ tự toàn phần.

Nếu dùng count:

~~~text
size(x) = size(left) + count(x) + size(right)
~~~

select phải so sánh k với size(left) và size(left)+count(x). Không được giữ công thức size = left + 1 + right khi một node đại diện cho nhiều bản ghi.

## 11. Interval tree: tăng cường bằng max endpoint

Một **interval tree** lưu các khoảng [low, high] trong cây tìm kiếm, thường sắp xếp theo low. Mỗi nút lưu thêm:

~~~text
max_high(x) =
    max(x.high, max_high(x.left), max_high(x.right))
~~~

Với cây con rỗng, max_high là âm vô cực.

Code minh họa dùng endpoint số để có thể dùng float("-inf") làm giá trị cơ sở. Nếu endpoint là ngày giờ hoặc một kiểu không so sánh được với float, hãy dùng sentinel phù hợp với miền dữ liệu hoặc biểu diễn trường rỗng bằng None và xử lý tường minh.

Metadata max_high cho biết điểm cuối lớn nhất của mọi khoảng trong cây con. Nó giúp loại bỏ một nhánh nếu tất cả khoảng trong nhánh kết thúc trước truy vấn.

### 11.1. Điều kiện hai khoảng giao nhau

Với khoảng đóng [a, b] và [c, d], hai khoảng giao nhau khi:

~~~text
a <= d and c <= b
~~~

Tương đương:

~~~text
low <= q_high and q_low <= high
~~~

Với khoảng lưu trong node là [low, high] và truy vấn [q_low, q_high], điều kiện là:

~~~text
low <= q_high and q_low <= high
~~~

Nếu ứng dụng dùng khoảng nửa mở [low, high), điều kiện biên phải thay đổi; không trộn hai quy ước.

### 11.2. Tìm một khoảng giao với truy vấn

Giả sử BST được sắp theo low. Ta có thể tìm một khoảng giao với [q_low, q_high]:

1. Nếu khoảng tại node giao truy vấn, trả node.
2. Nếu cây con trái tồn tại và left.max_high >= q_low, đi trái.
3. Nếu không, đi phải.
4. Nếu đi hết đường mà không gặp khoảng giao, trả None.

~~~python
def overlaps(node, q_low, q_high):
    return (
        node.low <= q_high
        and q_low <= node.high
    )


def find_any_overlap(root, q_low, q_high):
    if q_high < q_low:
        raise ValueError("invalid query interval")

    node = root
    while node is not None:
        if overlaps(node, q_low, q_high):
            return node

        if (
            node.left is not None
            and node.left.max_high >= q_low
        ):
            node = node.left
        else:
            node = node.right

    return None
~~~

Với cây cân bằng, tìm một khoảng giao có thời gian O(log n) theo đường đi. max_high cho phép bỏ qua cây con trái khi mọi khoảng ở đó kết thúc trước q_low.

Ví dụ:

~~~python
root = IntervalNode(20, 24, "interval-root")
root.left = IntervalNode(10, 18, "interval-left")
pull_interval(root)

match = find_any_overlap(root, 15, 19)
assert match.interval_id == "interval-left"
~~~

Khoảng tại root bắt đầu ở 20 nên không giao [15, 19]. Cây con trái có max_high = 18 >= 15, vì vậy ta đi trái và tìm thấy [10, 18].

### 11.3. Cập nhật max_high sau thay đổi

Phép pull:

~~~python
def pull_interval(node):
    left_max = (
        node.left.max_high
        if node.left is not None
        else float("-inf")
    )
    right_max = (
        node.right.max_high
        if node.right is not None
        else float("-inf")
    )

    node.max_high = max(
        node.high,
        left_max,
        right_max,
    )
~~~

Một node interval có thể được khai báo:

~~~python
class IntervalNode:
    def __init__(self, low, high, interval_id):
        if high < low:
            raise ValueError("invalid interval")

        self.low = low
        self.high = high
        self.interval_id = interval_id
        self.left = None
        self.right = None
        self.max_high = high
~~~

Khóa BST nên là cặp (low, interval_id), vì nhiều khoảng có thể có cùng low. interval_id là thành phần phân biệt ổn định để tạo thứ tự toàn phần.

Sau insert/delete, cập nhật max_high từ nút thay đổi lên các tổ tiên. Sau quay, pull nút cũ trước, rồi nút gốc mới, giống quy tắc ở phần 7.

Nếu một khoảng được sửa low, high hoặc chuyển sang node khác, phải cập nhật cả khóa BST lẫn max_high. Đổi high chỉ cần cập nhật metadata trên đường lên; đổi low có thể làm vi phạm thứ tự BST nên cần xóa và chèn lại theo khóa mới.

## 12. Cây tăng cường trong AVL và Red-black tree

Metadata là một lớp thông tin bổ sung; nó không thay thế cơ chế cân bằng.

### 12.1. AVL

AVL duy trì chênh lệch chiều cao hai cây con của mỗi nút trong một giới hạn nhỏ. Một node AVL tăng cường có thể lưu đồng thời:

- height để kiểm tra cân bằng.
- size để rank/select.
- total để truy vấn tổng.
- max_high nếu lưu interval.

Sau insert/delete:

1. Cập nhật liên kết cây con.
2. Pull node hiện tại.
3. Tính balance factor.
4. Nếu cần, thực hiện quay đơn hoặc quay kép.
5. Mỗi phép quay pull các nút theo thứ tự cấu trúc mới.
6. Tiếp tục lên các tổ tiên.

Chiều cao AVL là O(log n), nên cập nhật một metadata O(1) dọc đường đi có tổng chi phí O(log n).

### 12.2. Red-black tree

Red-black tree dùng màu đỏ/đen và các quy tắc màu để bảo đảm chiều cao O(log n). Cây tăng cường có thể lưu cùng loại metadata như AVL.

Trong thao tác chèn/xóa:

- Tô lại màu (recolor) không làm thay đổi size/sum/min/max/max_high nếu metadata chỉ phụ thuộc các phần tử trong cây con.
- Phép quay thay đổi quan hệ cha-con, nên phải pull các nút bị quay.
- Nếu metadata phụ thuộc màu, ví dụ số nút đen trên đường đi, recolor cũng phải cập nhật metadata liên quan.

### 12.3. Không nhầm metadata với thông tin cân bằng

height hoặc balance factor là thông tin phục vụ cấu trúc AVL. subtree size, sum, min/max và max_high là metadata phục vụ truy vấn.

Chúng có thể cùng nằm trong một node, nhưng mỗi trường có công thức và điều kiện cập nhật riêng. Một lần pull có thể cập nhật tất cả nếu chi phí từng phép tính là O(1).

## 13. Phân tích độ phức tạp

Gọi:

- n là số nút.
- h là chiều cao cây.
- C_pull là chi phí tính lại metadata của một nút.

Nếu C_pull = O(1), việc cập nhật metadata dọc một đường từ nút thay đổi lên gốc tốn O(h).

| Thao tác | BST không cân bằng | Cây cân bằng (AVL/Red-black) |
| --- | --- | --- |
| Search theo khóa | O(h), worst-case O(n) | O(log n) |
| Insert + cập nhật metadata | O(h) | O(log n) |
| Delete + cập nhật metadata | O(h) | O(log n) |
| Pull một nút | O(1) nếu công thức cục bộ | O(1) nếu công thức cục bộ |
| Một phép quay và pull các nút bị ảnh hưởng | O(1) | O(1) |
| Rank/select với subtree size | O(h) | O(log n) |
| Prefix aggregate theo khóa | O(h) | O(log n) |

### 13.1. Chi phí phụ thuộc vào phép gộp

Các cận trên giả định metadata có thể tính lại trong O(1). Nếu một lần pull phải nối hai danh sách dài hoặc quét toàn bộ cây con, C_pull có thể lớn hơn O(1), và tổng chi phí cập nhật tăng theo:

~~~text
O(h * C_pull)
~~~

Với metadata kích thước cố định như size, sum, min, max hoặc max_high, C_pull thường là O(1).

### 13.2. Số lần pull sau quay

Một phép quay đơn thay đổi cấu trúc của hai nút chính. Ta pull nút cũ trước (nay nằm thấp hơn), rồi pull gốc mới. Do đó chi phí metadata của một phép quay là O(1) nếu mỗi pull O(1).

Quay kép gồm hai phép quay đơn, vì vậy vẫn là O(1) lần pull. Cập nhật toàn bộ đường đi chèn/xóa trong cây cân bằng vẫn O(log n).

### 13.3. Bộ nhớ

Mỗi trường metadata có kích thước cố định làm tăng O(1) bộ nhớ trên mỗi nút, tổng O(n). Nếu lưu một cấu trúc dữ liệu lớn như danh sách mọi phần tử của cây con, bộ nhớ có thể tăng tới O(n log n) hoặc O(n²), tùy cách sao chép và chia sẻ.

## 14. Kiểm tra bất biến metadata

Đừng chỉ kiểm tra rằng các khóa vẫn được sắp xếp. Cây có thể đúng thứ tự nhưng size, sum hoặc height đã sai sau một phép quay.

Một validator nên dựng lại metadata từ lá lên gốc và so sánh với giá trị đang lưu.

### 14.1. Validator cho AVL có size, total và height

~~~python
def validate_augmented_avl(root):
    def visit(node):
        if node is None:
            return 0, 0, 0, None, None

        left_height, left_size, left_total, left_min, left_max = (
            visit(node.left)
        )
        right_height, right_size, right_total, right_min, right_max = (
            visit(node.right)
        )

        if left_max is not None:
            assert left_max < node.key
        if right_min is not None:
            assert node.key < right_min

        expected_height = 1 + max(left_height, right_height)
        expected_size = 1 + left_size + right_size
        expected_total = left_total + node.value + right_total

        assert node.height == expected_height
        assert node.size == expected_size
        assert node.total == expected_total
        assert abs(left_height - right_height) <= 1

        subtree_min = (
            left_min if left_min is not None else node.key
        )
        subtree_max = (
            right_max if right_max is not None else node.key
        )

        return (
            expected_height,
            expected_size,
            expected_total,
            subtree_min,
            subtree_max,
        )

    visit(root)
    return True
~~~

Validator giả định khóa duy nhất, value là số cộng được và cây cần thỏa bất biến AVL. Nó duyệt mỗi nút đúng một lần nên tốn O(n) thời gian và O(h) stack đệ quy.

### 14.2. Kiểm tra sau phép quay

~~~python
root = Node(3, 30)
root.left = Node(2, 20)
root.left.left = Node(1, 10)

pull(root.left.left)
pull(root.left)
pull(root)

root = rotate_right(root)

assert root.key == 2
assert root.size == 3
assert root.total == 60
assert root.left.key == 1
assert root.right.key == 3
~~~

Sau quay phải, gốc mới là 2. Tổng và số nút của toàn vùng quay giữ nguyên, còn metadata của hai nút được pull theo thứ tự đúng.

### 14.3. Kiểm tra rank và select

Giả sử hàm insert ở phần 8 được dùng để tạo AVL:

~~~python
root = None
for key in (8, 3, 12, 1, 6, 10, 14):
    root = insert(root, key, key)

assert validate_augmented_avl(root)
assert select(root, 1).key == 1
assert select(root, 4).key == 8
assert select(root, 7).key == 14
assert select(root, 8) is None
assert rank(root, 10) == 4
assert rank(root, 11) == 5

root = delete(root, 3)
assert validate_augmented_avl(root)
assert select(root, 1).key == 1
assert select(root, 3).key == 8
assert rank(root, 10) == 3
~~~

Trong ví dụ, value bằng key nên tổng trên [10, 15) là 10 + 12 + 14 = 36:

~~~python
assert range_total(root, 10, 15) == 36
~~~

## 15. Quy trình thiết kế một cây tăng cường

Khi muốn thêm metadata vào BST/AVL/Red-black tree, có thể làm theo quy trình:

1. Xác định truy vấn mới cần trả lời.
2. Xác định metadata tối thiểu đủ để trả lời truy vấn.
3. Viết công thức metadata từ hai cây con và dữ liệu nút.
4. Xác định giá trị cơ sở cho cây rỗng.
5. Kiểm tra phép tính có O(1) hay không.
6. Xác định các thao tác làm metadata thay đổi: insert, delete, update value, rotate, split/join.
7. Viết pull duy nhất để tính lại mọi trường metadata.
8. Gọi pull từ dưới lên sau khi thay đổi liên kết.
9. Trong rotation, pull nút thấp trước rồi nút gốc mới.
10. Viết validator dựng lại metadata độc lập từ cấu trúc.

Một thiết kế metadata tốt làm cho quy tắc cập nhật rõ ràng. Nếu mỗi thao tác phải có nhiều đoạn code sửa metadata theo cách riêng, nguy cơ quên một trường hoặc cập nhật sai thứ tự sẽ tăng.

## 16. Những lỗi thường gặp

1. **Quên cập nhật metadata trên đường lên gốc:** cây vẫn đúng thứ tự nhưng truy vấn rank/sum trả sai.
2. **Pull cha trước con:** cha đọc metadata cũ của con.
3. **Pull gốc mới trước nút cũ sau quay:** gốc mới đọc metadata sai của nút con mới.
4. **Chỉ cập nhật tầng 0 của cây:** mọi nút tổ tiên có thể giữ size/total cũ.
5. **Xóa nút hai con nhưng quên đường successor:** metadata ở vị trí successor cũ không được sửa.
6. **Cho rằng mọi metadata giữ nguyên sau quay:** height hoặc metadata phụ thuộc hình dạng có thể đổi.
7. **Cho rằng metadata luôn O(1):** phép gộp phải được phân tích riêng.
8. **Dùng phép gộp không kết hợp nhưng kỳ vọng kết quả không đổi khi quay:** đổi cách nhóm có thể đổi kết quả.
9. **Nhầm thứ tự inorder với phép gộp giao hoán:** phép nối chuỗi hoặc ma trận có thể không giao hoán.
10. **Không định nghĩa giá trị cây rỗng:** min/max và phép gộp có thể sai ở nút thiếu con.
11. **Quên chính sách khóa trùng:** subtree size có thể đếm node trong khi truy vấn muốn đếm bản ghi.
12. **Dùng select với chỉ số 0-based nhưng code dùng 1-based:** lệch một vị trí.
13. **Dùng max endpoint không đúng kiểu khoảng:** khoảng đóng và nửa mở có điều kiện giao nhau khác nhau.
14. **Cập nhật interval low tại chỗ:** có thể phá thứ tự BST; nên xóa và chèn lại.
15. **Chỉ kiểm tra BST order:** không phát hiện metadata sai hoặc AVL mất cân bằng.
16. **Không cập nhật metadata phụ thuộc màu khi recolor:** nếu metadata có đếm màu/black height, tô lại màu cũng làm nó thay đổi.

## 17. Bài tập tự luyện

**Câu 1.** Cây tăng cường là gì?

**Câu 2.** Phát biểu công thức subtree size.

**Câu 3.** Vì sao pull thường được gọi từ dưới lên trên?

**Câu 4.** Với subtree sum, giá trị cơ sở của cây rỗng là gì?

**Câu 5.** Sau quay phải tại x, vì sao phải pull x trước rồi pull y?

**Câu 6.** Metadata nào thường không đổi ở gốc vùng quay nếu nó chỉ phụ thuộc tập phần tử của cây con?

**Câu 7.** Vì sao height có thể phải cập nhật ở các tổ tiên sau quay?

**Câu 8.** Trong order-statistic tree, select(k) so sánh k với đại lượng nào ở mỗi nút?

**Câu 9.** rank(key) trả về gì trong bài này?

**Câu 10.** Nếu cho phép nhiều bản ghi cùng khóa, cần thay đổi công thức size thế nào khi mỗi node lưu count?

**Câu 11.** Interval tree lưu max_high để làm gì?

**Câu 12.** Với khoảng đóng [low, high] và truy vấn [q_low, q_high], điều kiện giao nhau là gì?

**Câu 13.** Nếu đổi low của một interval, vì sao có thể phải xóa rồi chèn lại node?

**Câu 14.** Recolor trong red-black tree có làm thay đổi subtree sum không?

**Câu 15.** Điều kiện nào giúp cập nhật một metadata trong O(1) tại một nút?

**Câu 16.** Nếu pull tốn O(s) với s là kích thước cây con, chi phí cập nhật đường cao h có thể lên tới cận nào?

**Câu 17.** Vì sao validator phải dựng lại metadata thay vì chỉ đọc các trường hiện có?

<details>
<summary>Gợi ý đáp án</summary>

1. Là cây lưu thêm metadata tại nút, được suy ra từ nút và các cây con để hỗ trợ truy vấn hiệu quả.
2. size(x) = size(left) + 1 + size(right), với size(null)=0.
3. Vì metadata của cha phụ thuộc metadata của con; con phải đúng trước khi pull cha.
4. 0.
5. Sau quay phải, x là con phải mới của y; pull y cần đọc metadata đã cập nhật của x.
6. size, sum, min/max hoặc phép gộp theo inorder nếu thứ tự phần tử trong vùng quay được giữ nguyên.
7. Height phụ thuộc hình dạng cây con; quay thay đổi chiều cao của cây con.
8. size của cây con trái.
9. Số khóa nhỏ hơn key; key không cần tồn tại.
10. size(x) = size(left) + count(x) + size(right).
11. Để biết một cây con có thể chứa khoảng kết thúc đủ muộn để giao truy vấn hay không, từ đó prune nhánh.
12. low <= q_high và q_low <= high.
13. low là thành phần khóa BST; đổi nó tại chỗ có thể vi phạm thứ tự cây.
14. Không, nếu subtree sum chỉ phụ thuộc value và cấu trúc chứa phần tử; recolor không đổi các value.
15. Metadata phải tính được từ metadata hai con và dữ liệu nút bằng số phép toán cố định.
16. O(h * C_pull); nếu pull tốn O(s), tổng có thể lớn hơn nhiều và có thể lên tới O(n) hoặc cao hơn tùy các cây con bị tính lại.
17. Để phát hiện giá trị stale hoặc sai; đọc lại trường hiện tại không chứng minh nó khớp với cấu trúc.

</details>

## Ghi nhớ

Cây tăng cường lưu metadata tại mỗi nút theo một bất biến cục bộ: metadata của nút được tính từ metadata hai cây con và dữ liệu nút. Phép pull nên có chi phí O(1), được gọi từ dưới lên sau chèn/xóa hoặc thay đổi value.

Khi quay, hãy cập nhật nút cũ nằm thấp trước rồi mới cập nhật gốc mới. Metadata dựa trên nội dung cây con như size, sum, min/max thường giữ tổng hợp toàn vùng quay; metadata phụ thuộc hình dạng như height có thể thay đổi và cần truyền cập nhật lên tổ tiên. Subtree size hỗ trợ rank/select, max endpoint hỗ trợ interval tree. Với cây cân bằng và pull O(1), các thao tác cập nhật vẫn O(log n); validator độc lập giúp phát hiện metadata sai mà kiểm tra thứ tự BST đơn thuần không thể thấy.
