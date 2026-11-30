# Tìm khóa nhỏ nhất, lớn nhất, tiền nhiệm và kế nhiệm

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Cây tìm kiếm nhị phân

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao thứ tự inorder của cây tìm kiếm nhị phân (BST) trả khóa theo thứ tự tăng dần khi cây tuân đúng bất biến.
2. Tìm khóa **nhỏ nhất** và **lớn nhất** bằng cách đi theo nhánh trái hoặc nhánh phải.
3. Xác định **kế nhiệm (successor)** và **tiền nhiệm (predecessor)** của một khóa trong thứ tự sắp xếp.
4. Cài đặt các thao tác khi nút có **liên kết parent** và khi chỉ có root/left/right.
5. Xử lý đúng cây rỗng, khóa không tồn tại, nút cực trị và nút có/không có cây con phù hợp.
6. Phân tích chi phí theo chiều cao cây h, phân biệt cây cân bằng với cây lệch.

## 1. Bài toán: đứng trước hay đứng sau một khóa?

Một cây tìm kiếm nhị phân lưu các mã số:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
              / \   \
             35 45   65
~~~

Nếu cần tìm mã nhỏ nhất, ta không phải duyệt toàn bộ cây. Nếu cần tìm mã đứng ngay sau **40** theo thứ tự tăng dần, kết quả là **45**. Nếu cần tìm mã đứng ngay trước **35**, kết quả là **30**.

Các khái niệm:

- **Minimum (nhỏ nhất):** khóa đầu tiên theo thứ tự tăng dần.
- **Maximum (lớn nhất):** khóa cuối cùng theo thứ tự tăng dần.
- **Successor (kế nhiệm):** khóa nhỏ nhất **lớn hơn** khóa đang xét.
- **Predecessor (tiền nhiệm):** khóa lớn nhất **nhỏ hơn** khóa đang xét.

Với các khóa phân biệt trong cây ví dụ, thứ tự inorder là:

~~~text
20 -> 30 -> 35 -> 40 -> 45 -> 50 -> 60 -> 65 -> 70 -> 80
~~~

Do đó:

| Khóa đang xét | Tiền nhiệm | Kế nhiệm |
| ---: | ---: | ---: |
| 20 | Không có | 30 |
| 30 | 20 | 35 |
| 35 | 30 | 40 |
| 40 | 35 | 45 |
| 45 | 40 | 50 |
| 50 | 45 | 60 |
| 60 | 50 | 65 |
| 65 | 60 | 70 |
| 70 | 65 | 80 |
| 80 | 70 | Không có |

**Điểm cốt lõi:** successor/predecessor là hàng xóm của khóa trong **thứ tự sắp xếp**, không nhất thiết là con trực tiếp của nút.

## 2. Bất biến BST và thứ tự inorder

Với BST chứa các khóa phân biệt, bất biến là:

- Mọi khóa trong cây con trái của nút x **nhỏ hơn x**.
- Mọi khóa trong cây con phải của nút x **lớn hơn x**.
- Hai cây con cũng phải thỏa bất biến BST.

~~~text
                x
              /   \
       mọi khóa   mọi khóa
         < x        > x
~~~

Khi duyệt **inorder (Left - Node - Right)**:

1. Duyệt toàn bộ cây con trái.
2. Xử lý nút hiện tại.
3. Duyệt toàn bộ cây con phải.

Vì mọi khóa trái nhỏ hơn nút và mọi khóa phải lớn hơn nút, kết quả inorder của BST có khóa phân biệt là **dãy tăng dần**.

~~~python
def inorder_values(root):
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        yield current.key
        current = current.right
~~~

Với cây ở phần 1, generator trả lần lượt:

~~~text
20, 30, 35, 40, 45, 50, 60, 65, 70, 80
~~~

Ta sẽ dùng tính chất này để suy ra min, max, successor và predecessor mà **không cần tạo toàn bộ danh sách inorder**.

## 3. Tìm khóa nhỏ nhất và lớn nhất

### 3.1. Khóa nhỏ nhất nằm ở đâu?

Trong BST, nếu một nút có con trái, tất cả khóa ở cây con trái đều nhỏ hơn khóa của nó. Muốn tìm khóa nhỏ nhất, tiếp tục đi trái cho đến khi **không còn con trái**:

~~~text
                 50
               /
             30
            /
          20   <- nhỏ nhất
~~~

Mã giả:

~~~text
minimum(node):
    nếu node == null:
        trả null

    while node.left != null:
        node = node.left

    trả node
~~~

### 3.2. Khóa lớn nhất

Đối xứng, đi theo nhánh phải đến nút không còn con phải:

~~~text
                 50
                   \
                    70
                      \
                       80   <- lớn nhất
~~~

Mã giả:

~~~text
maximum(node):
    nếu node == null:
        trả null

    while node.right != null:
        node = node.right

    trả node
~~~

### 3.3. Cài đặt Python

~~~python
def minimum_node(node):
    if node is None:
        return None

    while node.left is not None:
        node = node.left
    return node


def maximum_node(node):
    if node is None:
        return None

    while node.right is not None:
        node = node.right
    return node
~~~

Hàm trả **nút**, không chỉ trả khóa. Nhờ vậy, mã gọi có thể tiếp tục hỏi successor/predecessor hoặc đọc payload gắn với nút.

### 3.4. Ví dụ

~~~python
smallest = minimum_node(root)
largest = maximum_node(root)

assert smallest.key == 20
assert largest.key == 80
~~~

Nếu root là None, cả hai hàm trả None, vì cây không có khóa nhỏ nhất hoặc lớn nhất.

**Lưu ý:** Gọi minimum_node(subtree_root) tìm nhỏ nhất trong **cây con bắt đầu tại nút đó**, không nhất thiết là nhỏ nhất của toàn cây. Muốn tìm cực trị toàn cây, truyền root.

## 4. Kế nhiệm: nút đứng ngay sau trong thứ tự tăng dần

Cho nút x. **Successor(x)** là khóa nhỏ nhất lớn hơn x, nếu tồn tại.

Có đúng hai tình huống:

1. x có cây con phải: successor là **nút nhỏ nhất trong cây con phải**.
2. x không có cây con phải: successor là **tổ tiên gần nhất mà x nằm trong cây con trái của tổ tiên ấy**.

### 4.1. Trường hợp có cây con phải

Xét nút 40:

~~~text
        40
       /  \
      35  45
~~~

Mọi khóa trong cây con phải lớn hơn 40. Khóa nhỏ nhất trong cây con phải chính là khóa đứng ngay sau 40:

~~~text
successor(40) = minimum(40.right) = 45
~~~

Nếu cây con phải phức tạp:

~~~text
          40
            \
             60
            /
           50
          /
         45  <- successor
~~~

Không phải 60 (con phải trực tiếp), mà là **45**, nút trái nhất của cây con phải.

### 4.2. Trường hợp không có cây con phải

Xét nút 45 trong cây ví dụ. Nút này không có con phải:

~~~text
                 50
                /
              30
                \
                 40
                /  \
               35  45
~~~

Để tìm khóa lớn hơn 45 gần nhất, ta đi ngược lên các tổ tiên:

- 45 là con phải của 40: 40 nhỏ hơn 45, bỏ qua.
- 40 là con phải của 30: 30 nhỏ hơn 45, tiếp tục.
- 30 là con trái của 50: 50 lớn hơn 45; đây là successor.

~~~text
successor(45) = 50
~~~

**Quy tắc trèo lên:** Khi đang ở con phải, tổ tiên đó nhỏ hơn nút hiện tại và không thể là successor. Dừng tại tổ tiên đầu tiên mà nút hiện tại nằm trong nhánh trái của nó.

### 4.3. Nếu nút là cực đại

Nút 80 không có cây con phải và mọi lần trèo lên đều đi từ nhánh phải. Không tồn tại tổ tiên lớn hơn nó:

~~~text
successor(80) = None
~~~

Đây không phải lỗi. Nút lớn nhất **không có successor**.

## 5. Tiền nhiệm: nút đứng ngay trước trong thứ tự tăng dần

**Predecessor(x)** là khóa lớn nhất nhỏ hơn x, nếu tồn tại. Quy tắc đối xứng với successor:

1. Nếu x có cây con trái: predecessor là **nút lớn nhất trong cây con trái**.
2. Nếu x không có cây con trái: predecessor là **tổ tiên gần nhất mà x nằm trong cây con phải của tổ tiên ấy**.

### 5.1. Trường hợp có cây con trái

Xét nút 40:

~~~text
        40
       /
      35
~~~

Khóa lớn nhất trong cây con trái là 35:

~~~text
predecessor(40) = maximum(40.left) = 35
~~~

Nếu cây con trái có nhiều nút:

~~~text
             50
            /
           30
             \
              40
             /
            35
~~~

Để tìm predecessor của 50, đi vào cây con trái rồi đi phải đến hết. Kết quả là **40**, vì 40 là khóa lớn nhất trong cây con trái của 50.

### 5.2. Trường hợp không có cây con trái

Xét nút 35. Nó không có con trái:

~~~text
                 50
                /
              30
                \
                 40
                /
               35
~~~

Trèo lên:

- 35 là con trái của 40: 40 lớn hơn 35, bỏ qua.
- 40 là con phải của 30: 30 nhỏ hơn 35; đây là predecessor.

~~~text
predecessor(35) = 30
~~~

**Quy tắc trèo lên:** Khi đang ở con trái, tổ tiên đó lớn hơn nút hiện tại và không thể là predecessor. Dừng tại tổ tiên đầu tiên mà nút hiện tại nằm trong nhánh phải của nó.

### 5.3. Nếu nút là cực tiểu

Nút 20 là nhỏ nhất. Nó không có con trái và khi trèo lên luôn nằm trong nhánh trái của các tổ tiên. Do đó:

~~~text
predecessor(20) = None
~~~

## 6. Cài đặt với liên kết parent

Một BST có thể lưu liên kết từ nút con về **parent**. Khi đó, sau khi xử lý cây con phải/trái, ta có thể trèo ngược lên tổ tiên mà không cần quay lại root.

Mô hình nút:

~~~python
class Node:
    __slots__ = ("key", "value", "left", "right", "parent")

    def __init__(self, key, value=None, parent=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.parent = parent
~~~

### 6.1. Tìm successor với parent

~~~python
def successor(node):
    if node is None:
        return None

    # Có cây con phải: lấy nút nhỏ nhất của cây con đó.
    if node.right is not None:
        return minimum_node(node.right)

    # Không có cây con phải: trèo lên đến khi rời nhánh phải.
    current = node
    ancestor = current.parent

    while ancestor is not None and current is ancestor.right:
        current = ancestor
        ancestor = ancestor.parent

    return ancestor
~~~

Khi vòng lặp kết thúc:

- Nếu ancestor khác None, nó là tổ tiên đầu tiên mà current nằm ở nhánh trái.
- Nếu ancestor là None, ta đã trèo qua root mà không tìm được tổ tiên phù hợp; node ban đầu là cực đại.

### 6.2. Tìm predecessor với parent

~~~python
def predecessor(node):
    if node is None:
        return None

    # Có cây con trái: lấy nút lớn nhất trong cây con đó.
    if node.left is not None:
        return maximum_node(node.left)

    # Không có cây con trái: trèo lên đến khi rời nhánh trái.
    current = node
    ancestor = current.parent

    while ancestor is not None and current is ancestor.left:
        current = ancestor
        ancestor = ancestor.parent

    return ancestor
~~~

### 6.3. Trực quan hai vòng trèo lên

~~~text
SUCCESSOR:
    while current == ancestor.right:
        trèo lên
    trả ancestor đầu tiên còn lại

PREDECESSOR:
    while current == ancestor.left:
        trèo lên
    trả ancestor đầu tiên còn lại
~~~

Hai thuật toán đối xứng:

| Thao tác | Nếu có cây con | Nếu không có cây con | Điều kiện trèo lên |
| --- | --- | --- | --- |
| **Successor** | minimum(node.right) | Tìm tổ tiên | Khi current là con phải |
| **Predecessor** | maximum(node.left) | Tìm tổ tiên | Khi current là con trái |

## 7. Cài đặt khi không có parent pointer

Không phải BST nào cũng lưu liên kết parent. Ta vẫn có thể tìm predecessor/successor bằng cách **đi từ root**, giữ lại ứng viên phù hợp.

### 7.1. Successor theo khóa

Giả sử các khóa phân biệt và key phải tồn tại trong cây:

~~~python
def find_successor(root, key):
    current = root
    candidate = None

    while current is not None:
        if key < current.key:
            # current lớn hơn key; có thể là successor.
            candidate = current
            current = current.left
        elif key > current.key:
            current = current.right
        else:
            # Đã tìm thấy nút có key.
            if current.right is not None:
                return minimum_node(current.right)
            return candidate

    return None  # Không tìm thấy key.
~~~

Nếu key nhỏ hơn current.key, successor có thể là current, nhưng còn có thể có khóa gần hơn trong cây con trái; vì vậy ta **ghi nhận current rồi tiếp tục sang trái**. Nếu key lớn hơn current.key, current và toàn bộ cây con trái đều nhỏ hơn key, nên đi phải.

Khi tìm thấy key:

- Có cây con phải: trả min của cây con phải.
- Không có cây con phải: ứng viên đã ghi nhận là tổ tiên gần nhất lớn hơn key.

### 7.2. Predecessor theo khóa

~~~python
def find_predecessor(root, key):
    current = root
    candidate = None

    while current is not None:
        if key > current.key:
            # current nhỏ hơn key; có thể là predecessor.
            candidate = current
            current = current.right
        elif key < current.key:
            current = current.left
        else:
            if current.left is not None:
                return maximum_node(current.left)
            return candidate

    return None
~~~

Nếu key lớn hơn current.key, current có thể là predecessor, nhưng một khóa lớn hơn nữa mà vẫn nhỏ hơn key có thể nằm trong cây con phải; vì vậy tiếp tục sang phải và giữ current làm ứng viên. Nếu key nhỏ hơn current.key, ta đi trái.

### 7.3. Vì sao ứng viên không bị mất?

Với successor, mỗi lần đi trái do key < current.key, current là một khóa lớn hơn key. Nếu về sau tìm được một khóa lớn hơn key nhưng nhỏ hơn current, nó sẽ nằm trong vùng tìm kiếm bên trái; candidate được thay bằng khóa gần hơn. Nếu không còn khóa phù hợp, candidate gần nhất được giữ lại.

Predecessor đối xứng: mỗi lần đi phải do key > current.key, current là ứng viên nhỏ hơn key; tiếp tục tìm ở vùng phải để có thể tìm khóa lớn hơn nhưng vẫn nhỏ hơn key.

**Điều kiện:** Hai hàm này trả None nếu key không tồn tại. Chúng không tự trả successor/predecessor cho một giá trị tùy ý không có trong cây; đó là bài toán lower_bound/upper_bound và cần hợp đồng riêng.

## 8. Tìm successor/predecessor cho một giá trị chưa có trong cây

Có hai câu hỏi khác nhau:

- **Successor của một nút tồn tại:** tìm khóa nhỏ nhất lớn hơn khóa của nút đó.
- **Lower bound của một giá trị x:** tìm khóa nhỏ nhất **lớn hơn hoặc bằng x**, dù x có trong cây hay không.

Tương tự:

- **Predecessor của một nút tồn tại:** tìm khóa lớn nhất nhỏ hơn khóa của nút.
- **Strict predecessor của một giá trị x:** tìm khóa lớn nhất **nhỏ hơn x**.

Nếu đề bài cho một giá trị không tồn tại, cần biết muốn so sánh theo quy tắc nào. Ta có thể tìm ứng viên trong một lượt đi từ root:

~~~python
def lower_bound(root, key):
    """Nút có khóa nhỏ nhất >= key; None nếu không có."""
    current = root
    candidate = None

    while current is not None:
        if current.key >= key:
            candidate = current
            current = current.left
        else:
            current = current.right

    return candidate


def strict_predecessor_of_value(root, key):
    """Nút có khóa lớn nhất < key; None nếu không có."""
    current = root
    candidate = None

    while current is not None:
        if current.key < key:
            candidate = current
            current = current.right
        else:
            current = current.left

    return candidate
~~~

Ví dụ:

~~~text
Các khóa: 20, 30, 35, 40, 45, 50, 60, 65, 70, 80

lower_bound(42)                 -> 45
strict_predecessor_of_value(42) -> 40
lower_bound(45)                 -> 45
strict_predecessor_of_value(45) -> 40
~~~

**Lower bound** dùng điều kiện lớn hơn hoặc bằng; successor của khóa đang tồn tại dùng điều kiện **lớn hơn nghiêm ngặt**. Đừng thay hai hợp đồng cho nhau.

## 9. Cài đặt BST có parent pointer đầy đủ cho ví dụ

Để các hàm ở phần 6 có thể chạy trên cùng một mô hình, ta thêm phép tìm và chèn khóa. Bài này quy ước **mỗi khóa chỉ có một nút**; nếu chèn khóa đã có, cập nhật value tại nút cũ.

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


def bst_insert(root, key, value=None):
    if root is None:
        return Node(key, value)

    current = root
    while True:
        if key == current.key:
            current.value = value
            return root

        if key < current.key:
            if current.left is not None:
                current = current.left
            else:
                current.left = Node(key, value, parent=current)
                return root
        else:
            if current.right is not None:
                current = current.right
            else:
                current.right = Node(key, value, parent=current)
                return root


root = None
for key in (50, 30, 70, 20, 40, 60, 80, 35, 45, 65):
    root = bst_insert(root, key, str(key))
~~~

Vì mỗi nút mới nhận parent ngay khi gắn vào cây, liên kết cha-con hai chiều được giữ nhất quán. Nút root được tạo đầu tiên có parent bằng None.

### 9.1. Kiểm tra các kết quả quan trọng

~~~python
assert minimum_node(root).key == 20
assert maximum_node(root).key == 80

n40 = find_node(root, 40)
n45 = find_node(root, 45)
n35 = find_node(root, 35)
n80 = find_node(root, 80)

assert successor(n40).key == 45
assert predecessor(n40).key == 35
assert successor(n45).key == 50
assert predecessor(n35).key == 30
assert successor(n80) is None

assert find_successor(root, 40).key == 45
assert find_predecessor(root, 40).key == 35
assert find_successor(root, 999) is None
assert find_predecessor(root, 999) is None
~~~

### 9.2. Kiểm tra bất biến parent

Với cây có parent pointer, ngoài bất biến thứ tự BST còn phải giữ:

1. Root có parent bằng None.
2. Nếu node.left tồn tại, node.left.parent phải chính là node.
3. Nếu node.right tồn tại, node.right.parent phải chính là node.
4. Khi thay đổi liên kết con, phải cập nhật cả liên kết parent tương ứng.

Một hàm kiểm tra minh họa:

~~~python
def assert_parent_links(node, expected_parent=None, lower=None, upper=None):
    if node is None:
        return

    assert node.parent is expected_parent
    if lower is not None:
        assert lower < node.key
    if upper is not None:
        assert node.key < upper

    if node.left is not None:
        assert_parent_links(node.left, node, lower, node.key)
    if node.right is not None:
        assert_parent_links(node.right, node, node.key, upper)


assert_parent_links(root)
~~~

Hàm trên giả định cây có khóa phân biệt và các khóa được so sánh theo thứ tự thông thường. Hai giới hạn lower/upper được truyền xuống đệ quy nên kiểm tra được thứ tự của **toàn bộ cây con**, không chỉ các con trực tiếp; đồng thời nó xác minh mỗi liên kết parent trỏ về đúng nút cha.

**Lưu ý khi xóa hoặc xoay cây:** Phần bài này chưa cài delete/rotation. Nếu một thao tác thay cấu trúc cây, mọi parent pointer liên quan phải được cập nhật cùng lúc; nếu không, successor/predecessor dựa trên parent có thể trèo nhầm nhánh hoặc trả sai nút.

## 10. Theo dõi từng bước trên cây ví dụ

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
              / \   \
             35 45   65
~~~

### 10.1. Minimum và maximum

- Từ root 50, đi trái: 30 → 20. Không còn trái, nên min = **20**.
- Từ root 50, đi phải: 70 → 80. Không còn phải, nên max = **80**.

### 10.2. Successor của 40

40 có cây con phải là 45. Đi trái nhất trong cây con phải:

~~~text
40.right = 45
minimum(45) = 45
~~~

Vậy successor(40) = **45**.

### 10.3. Successor của 45

45 không có cây con phải. Trèo:

~~~text
45 -> parent 40   (45 là con phải, tiếp tục)
40 -> parent 30   (40 là con phải, tiếp tục)
30 -> parent 50   (30 là con trái, dừng)
~~~

Vậy successor(45) = **50**.

### 10.4. Predecessor của 60

60 không có cây con trái. Trèo:

~~~text
60 -> parent 70   (60 là con trái, tiếp tục)
70 -> parent 50   (70 là con phải, dừng)
~~~

Vậy predecessor(60) = **50**.

### 10.5. Predecessor của 50

50 có cây con trái. Đi vào cây con trái rồi đi phải đến cuối:

~~~text
50.left = 30
30.right = 40
40.right = 45
~~~

Vậy predecessor(50) = **45**.

## 11. Độ phức tạp theo chiều cao h

Gọi **h** là chiều cao BST, tính theo số nút trên đường dài nhất từ root đến lá.

| Thao tác | Với parent pointer | Không có parent pointer |
| --- | --- | --- |
| Tìm min/max từ một nút | O(h) | O(h) |
| Tìm successor/predecessor của nút | O(h) | O(h) nếu có thể truy cập đường đi hoặc bắt đầu từ root |
| Tìm nút theo khóa từ root | O(h) | O(h) |
| Tìm successor/predecessor của khóa từ root | O(h) | O(h) |
| Bộ nhớ phụ của thao tác lặp | O(1) | O(1) |

### 11.1. Cây cân bằng

Nếu cây được cân bằng hợp lý, chiều cao thường là **O(log n)**:

~~~text
               8
             /   \
            4     12
           / \    / \
          2   6  10  14
~~~

Tìm min, max, successor hoặc predecessor cần đi qua một đường có độ dài tối đa O(log n).

### 11.2. Cây lệch

Nếu chèn dữ liệu đã tăng dần vào BST không tự cân bằng:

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

Chiều cao có thể **h = O(n)**. Tìm min/max hoặc successor/predecessor trong trường hợp xấu nhất cũng O(n).

Do đó, **BST không tự bảo đảm O(log n)**. Muốn bảo đảm chiều cao logarithmic, cần dùng biến thể tự cân bằng như AVL tree hoặc red-black tree, hoặc một cấu trúc có bảo đảm cân bằng tương đương.

### 11.3. Parent pointer đổi điều gì?

Parent pointer cho phép một thao tác successor/predecessor bắt đầu từ **nút đã biết** rồi trèo lên trực tiếp. Nó không làm chiều cao cây nhỏ đi, nên thời gian xấu nhất vẫn O(h). Đổi lại, mỗi nút cần thêm một tham chiếu parent và mọi phép xoay/xóa/chuyển con phải duy trì liên kết này.

## 12. Đi liên tiếp bằng successor: một cách tạo iterator inorder

Nếu cây có parent pointer, ta có thể bắt đầu tại nút nhỏ nhất rồi lặp qua successor:

~~~python
def inorder_by_successor(root):
    current = minimum_node(root)
    while current is not None:
        yield current.key
        current = successor(current)
~~~

Sử dụng:

~~~python
assert list(inorder_by_successor(root)) == [
    20, 30, 35, 40, 45, 50, 60, 65, 70, 80
]
~~~

Một lời gọi successor riêng lẻ có thể mất **O(h)**. Tuy nhiên, nếu đi qua toàn bộ cây theo successor, tổng số lần đi xuống cây con phải và trèo lên qua các cạnh là **O(n)**: mỗi cạnh chỉ được đi qua một số lần hằng số trong toàn bộ chuỗi.

Vì vậy, duyệt toàn cây theo cách này có **O(n) thời gian tổng**, tương đương inorder traversal thông thường. Nó hữu ích khi cần:

- Bắt đầu từ một nút bất kỳ và đi tới các khóa kế tiếp.
- Duyệt một khoảng khóa mà không cần dựng toàn bộ danh sách.
- Cài iterator tăng dần trên BST có parent pointer.

### 12.1. Tìm nút đầu tiên trong một khoảng

Giả sử cần liệt kê các khóa trong đoạn **[low, high]**:

~~~python
def range_values(root, low, high):
    node = lower_bound(root, low)

    while node is not None and node.key <= high:
        yield node.key
        node = successor(node)
~~~

Chi phí gồm tìm lower bound O(h) và đi qua k nút kết quả; với parent pointer, phần duyệt tuần tự O(k) tổng cộng. Tổng thời gian là **O(h + k)**, chưa tính chi phí xử lý/so sánh khóa nếu khóa phức tạp.

Nếu cây không có parent pointer, có thể dùng inorder iterator với stack và dừng khi khóa vượt high; cũng đạt O(h + k) cho cách cài đặt thích hợp.

## 13. Khóa trùng và quy tắc so sánh

Các thuật toán ở trên giả định **khóa phân biệt** và quy tắc BST nghiêm ngặt:

~~~text
mọi khóa trái < key(node) < mọi khóa phải
~~~

Nếu cho phép khóa trùng, phải chọn chính sách trước khi định nghĩa predecessor/successor:

### 13.1. Lưu số lần xuất hiện tại một nút

Một cách phổ biến là mỗi khóa chỉ có một nút, nhưng nút giữ **count**:

~~~text
Node:
    key
    count
    left
    right
~~~

Thứ tự giữa **các khóa phân biệt** vẫn là strict. Successor của khóa x là khóa phân biệt nhỏ nhất lớn hơn x, không phải một bản sao khác của chính x. Nếu ứng dụng cần duyệt từng lần xuất hiện, iterator có thể trả key lặp count lần.

### 13.2. Dùng khóa ghép để phân biệt bản ghi

Nếu mỗi bản ghi cần vị trí riêng, có thể dùng khóa tổng hợp:

~~~text
(business_key, unique_id)
~~~

Comparator sắp theo business_key trước, rồi unique_id. Khi đó hai bản ghi có cùng business_key vẫn khác nhau trong BST. Nhưng successor/predecessor sẽ theo **khóa ghép**; muốn tìm hàng xóm theo business_key thuần phải định nghĩa lại thao tác.

### 13.3. Comparator phải nhất quán

BST không bắt buộc chỉ lưu số nguyên. Nó có thể lưu chuỗi hoặc đối tượng miễn là có một quy tắc so sánh nhất quán. Các thao tác tìm kiếm, chèn, min/max, successor và predecessor phải dùng **cùng comparator**.

Không trộn:

- Chèn theo thứ tự chữ thường hóa.
- Tìm kiếm theo thứ tự phân biệt hoa/thường.
- Successor theo một comparator khác.

Nếu comparator thay đổi giữa các thao tác, cây có thể không còn thỏa bất biến và các kết quả không đáng tin cậy.

## 14. Các trường hợp biên và hợp đồng trả về

| Trường hợp | Minimum | Maximum | Successor | Predecessor |
| --- | --- | --- | --- | --- |
| Cây rỗng | None | None | None nếu không có nút | None nếu không có nút |
| Một nút x | x | x | None | None |
| Nút nhỏ nhất | — | — | Có thể có | None |
| Nút lớn nhất | — | — | None | Có thể có |
| Nút có cây con phải | — | — | Min của cây con phải | — |
| Nút không có cây con phải | — | — | Trèo tổ tiên | — |
| Nút có cây con trái | — | — | — | Max của cây con trái |
| Nút không có cây con trái | — | — | — | Trèo tổ tiên |
| Khóa không tồn tại | Không áp dụng | Không áp dụng | Hàm theo khóa trong bài trả None | Hàm theo khóa trong bài trả None |

API có thể chọn phát sinh exception thay vì trả None. Điều quan trọng là phân biệt rõ:

- **Không có nút kết quả** vì khóa là cực trị.
- **Không tìm thấy khóa đầu vào**.
- **Cây rỗng**.

Nếu các trường hợp này cần xử lý khác nhau, trả kiểu kết quả có trạng thái riêng thay vì gom tất cả thành None.

## 15. Lỗi phổ biến khi tìm predecessor/successor

1. **Successor luôn là con phải:** Sai. Nếu có cây con phải, successor là nút nhỏ nhất trong cây con đó; nếu không, phải trèo tổ tiên.
2. **Predecessor luôn là con trái:** Sai. Nếu có cây con trái, predecessor là nút lớn nhất trong cây con đó.
3. **Lấy con trực tiếp thay vì cực trị của cây con:** Có thể bỏ qua nhiều khóa gần hơn nằm sâu bên dưới.
4. **Tìm tổ tiên đầu tiên bất kỳ:** Phải xét đúng hướng. Successor dừng khi rời nhánh trái; predecessor dừng khi rời nhánh phải.
5. **Dùng sai điều kiện trèo:** Successor trèo khi current là con phải; predecessor trèo khi current là con trái.
6. **Không xử lý nút cực trị:** Min không có predecessor; max không có successor.
7. **Nhầm successor của nút với lower_bound của giá trị không tồn tại:** Hai hợp đồng khác nhau, nhất là ở dấu bằng.
8. **Giả định BST luôn cân bằng:** Cây lệch có thể làm thao tác O(n).
9. **Parent pointer không được cập nhật:** Khi xoay hoặc xóa, liên kết cha sai khiến thuật toán trèo nhầm.
10. **So sánh value thay vì key:** Cấu trúc BST được sắp theo key; payload không nhất thiết có thứ tự.
11. **Cho phép khóa trùng mà không định nghĩa chính sách:** Kết quả predecessor/successor trở nên mơ hồ.
12. **Dùng comparator khác nhau giữa insert và search:** Phá bất biến thứ tự của cây.
13. **Duyệt inorder rồi lưu list chỉ để lấy successor một lần:** Có thể tốn O(n) bộ nhớ và thời gian, trong khi BST cho phép tìm trực tiếp O(h).
14. **Gọi successor nhiều lần từ root mà không giữ nút hiện tại:** Có thể lặp lại tìm kiếm O(h) cho mỗi phần tử; dùng parent pointer hoặc inorder iterator để duyệt toàn bộ hiệu quả hơn.

## 16. Kiểm thử các thao tác

Với cây ví dụ, có thể kiểm tra:

~~~python
assert minimum_node(root).key == 20
assert maximum_node(root).key == 80

expected = {
    20: (None, 30),
    30: (20, 35),
    35: (30, 40),
    40: (35, 45),
    45: (40, 50),
    50: (45, 60),
    60: (50, 65),
    65: (60, 70),
    70: (65, 80),
    80: (70, None),
}

for key, (pred_key, succ_key) in expected.items():
    node = find_node(root, key)
    pred = predecessor(node)
    succ = successor(node)

    assert (None if pred is None else pred.key) == pred_key
    assert (None if succ is None else succ.key) == succ_key
~~~

### 16.1. Cây rỗng và cây một nút

~~~python
assert minimum_node(None) is None
assert maximum_node(None) is None
assert successor(None) is None
assert predecessor(None) is None

one = Node(7)
assert minimum_node(one) is one
assert maximum_node(one) is one
assert successor(one) is None
assert predecessor(one) is None
~~~

### 16.2. Khóa không tồn tại

~~~python
assert find_node(root, 999) is None
assert find_successor(root, 999) is None
assert find_predecessor(root, 999) is None

assert lower_bound(root, 42).key == 45
assert strict_predecessor_of_value(root, 42).key == 40
~~~

### 16.3. Kiểm tra parent sau chèn

~~~python
assert root.parent is None
assert root.left.parent is root
assert root.right.parent is root
assert_parent_links(root)
~~~

Các đoạn trên là **mã kiểm thử minh họa** cho lớp Node và các hàm đã định nghĩa trong bài. Khi triển khai BST có xóa hoặc xoay, cần bổ sung kiểm thử parent pointer sau từng kiểu thay đổi cấu trúc.

## 17. Bài tập tự luyện

Cho cây:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
              / \   \
             35 45   65
~~~

**Bài 1.** Tìm minimum và maximum của cây. Nêu đường đi từ root.

**Bài 2.** Tìm successor của 30, 40, 50 và 70. Phân loại trường hợp có cây con phải và trường hợp phải trèo tổ tiên.

**Bài 3.** Tìm predecessor của 30, 40, 60 và 80. Giải thích từng bước.

**Bài 4.** Một nút x có cây con phải nhưng cây con phải không có con trái. Successor của x là nút nào?

**Bài 5.** Một nút x không có cây con phải, cha của x là p và x là con phải của p. p có thể là successor của x không? Vì sao?

**Bài 6.** Một nút x không có cây con trái, khi trèo lên gặp tổ tiên p mà nhánh đi xuống x là nhánh phải của p. p có thể là predecessor của x không?

**Bài 7.** Tìm lower_bound(42) và strict_predecessor_of_value(42) trong cây ví dụ.

**Bài 8.** Nếu root là None, kết quả minimum/maximum/successor/predecessor nên là gì theo API của bài?

**Bài 9.** Nếu chèn lần lượt 10, 20, 30, 40 vào BST không cân bằng, chiều cao là bao nhiêu theo số nút? Tìm maximum mất bao nhiêu bước?

**Bài 10.** Vì sao parent pointer giúp successor bắt đầu từ nút hiện tại nhưng không làm thời gian xấu nhất giảm từ O(h) xuống O(1)?

**Bài 11.** Nếu hai nút có cùng key được phép tồn tại, cần quy định điều gì trước khi định nghĩa predecessor/successor?

**Bài 12.** Nếu chỉ cần duyệt tất cả khóa tăng dần, so sánh inorder dùng stack với lặp từ minimum rồi gọi successor.

<details>
<summary>Gợi ý đáp án</summary>

1. Min = **20**, đi 50 → 30 → 20. Max = **80**, đi 50 → 70 → 80.
2. successor(30)=35 (có cây con phải, lấy min của cây con phải); successor(40)=45; successor(50)=60; successor(70)=80.
3. predecessor(30)=20; predecessor(40)=35; predecessor(60)=50 (không có trái, trèo lên qua nhánh trái rồi gặp 50 khi 70 là con phải); predecessor(80)=70.
4. Chính **con phải trực tiếp** của x, vì nó cũng là nút nhỏ nhất trong cây con phải khi không có nhánh trái.
5. **Không.** p nhỏ hơn x vì x nằm trong cây con phải của p; phải tiếp tục trèo lên.
6. **Có.** p nhỏ hơn x vì x nằm trong cây con phải của p; đây là điều kiện dừng để p là predecessor.
7. lower_bound(42)=**45**; strict predecessor=**40**.
8. Theo API minh họa, đều trả **None**.
9. Cây lệch phải có h=**4**; maximum đi qua 10 → 20 → 30 → 40, tức O(h) và 4 nút được xét.
10. Parent pointer loại bỏ nhu cầu tìm đường từ root, nhưng có thể phải trèo qua nhiều tổ tiên; đường dài nhất vẫn O(h).
11. Quy tắc xử lý khóa trùng: đếm tại một nút, đặt bản sao về một phía với bất biến rõ ràng, hoặc dùng khóa ghép có unique ID; đồng thời định nghĩa successor theo khóa hay theo bản ghi.
12. Cả hai có thể O(n) tổng. Inorder dùng stack O(h); đi bằng successor cần parent pointer và có O(n) tổng khi quét toàn cây, nhưng mỗi lần successor riêng lẻ vẫn có thể O(h).

</details>

## Ghi nhớ

Trong BST có khóa phân biệt, inorder tạo dãy tăng dần. **Minimum** là nút trái nhất; **maximum** là nút phải nhất. **Successor** của một nút là minimum trong cây con phải nếu cây con đó tồn tại, nếu không thì trèo lên đến tổ tiên đầu tiên mà nút đang ở nhánh trái. **Predecessor** đối xứng: maximum trong cây con trái, hoặc trèo lên đến tổ tiên đầu tiên mà nút đang ở nhánh phải.

Các thao tác này tốn **O(h)** thời gian. Cây cân bằng có h = O(log n), nhưng BST lệch có thể h = O(n). Parent pointer giúp đi ngược lên từ nút đã biết nhưng cần duy trì liên kết cha-con đúng. Hãy xác định rõ khóa có tồn tại hay không, quy tắc xử lý khóa trùng và khác biệt giữa successor của một nút với lower bound của một giá trị tùy ý.
