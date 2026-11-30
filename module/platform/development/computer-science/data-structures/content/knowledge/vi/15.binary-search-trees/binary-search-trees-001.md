# Bất biến BST trên toàn bộ cây con trái và phải

Một cây nhị phân có thể có nút gốc 40, con trái 20 và con phải 60. Nhưng chỉ nhìn hai con trực tiếp nhỏ hơn/lớn hơn gốc **chưa đủ** để kết luận đó là cây tìm kiếm nhị phân (*binary search tree – BST*). Một nút mang khóa 50 vẫn có thể bị đặt sâu trong cây con trái của 40, dù nó lớn hơn 40. BST yêu cầu **mọi khóa trong toàn bộ cây con trái nhỏ hơn khóa nút**, và **mọi khóa trong toàn bộ cây con phải lớn hơn khóa nút** theo cùng một quy tắc so sánh.

Bài thuộc chương **Cây tìm kiếm nhị phân** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, chú trọng **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Trọng tâm ở đây là hiểu và bảo vệ bất biến BST ở **mọi mức của cây**, không chỉ ở các cạnh trực tiếp; biết vì sao bất biến đó cho phép tìm kiếm theo một nhánh, cách xác minh bằng cận min/max, và cách chèn/xóa mà không phá thứ tự.

## 1. BST là cây nhị phân có bất biến thứ tự toàn cục

Một BST là cây nhị phân trong đó mỗi nút có khóa và thỏa một quy tắc thứ tự. Với quy ước **khóa duy nhất**, comparator thông thường và nút có khóa k:

- Mọi khóa trong **toàn bộ cây con trái** đều nhỏ hơn k.
- Mọi khóa trong **toàn bộ cây con phải** đều lớn hơn k.
- Cây con trái và cây con phải, nếu không rỗng, cũng phải tự thỏa bất biến BST.

Viết theo ký hiệu:

\[
\forall x\in leftSubtree(v): key(x)<key(v),
\]
\[
\forall y\in rightSubtree(v): key(y)>key(v).
\]

Đây là ràng buộc trên **tất cả hậu duệ** trong từng cây con, không chỉ hai nút con trực tiếp.

Ví dụ BST hợp lệ:

~~~text
                  40
                /    \
              20      60
             /  \    /  \
           10   30  50   70
~~~

Với nút 40, toàn bộ tập khóa bên trái là {10, 20, 30}, tất cả đều nhỏ hơn 40; bên phải là {50, 60, 70}, tất cả đều lớn hơn 40. Tương tự, với nút 20, cây con trái {10} nhỏ hơn 20 và cây con phải {30} lớn hơn 20.

### 1.1. Phản ví dụ: hai con trực tiếp đúng nhưng cây vẫn sai

Xét cấu trúc:

~~~text
              40
             /  \
           20    60
             \
              50
~~~

Tại gốc 40:

- Con trái trực tiếp 20 nhỏ hơn 40.
- Con phải trực tiếp 60 lớn hơn 40.

Nếu chỉ kiểm tra hai quan hệ này, ta có thể kết luận nhầm là hợp lệ. Nhưng 50 nằm trong **toàn bộ cây con trái của 40**, trong khi 50 lớn hơn 40. Bất biến toàn cục bị vi phạm.

Một phản ví dụ khác:

~~~text
              40
             /  \
           20    60
          /
        10
          \
           35
~~~

Nút 35 là con phải của 10 nên lớn hơn 10; nó cũng nhỏ hơn 40 nên vẫn có thể thuộc cây con trái của 40. Ví dụ này **hợp lệ**. Nó cho thấy kiểm tra toàn cục không có nghĩa mọi nút trong cây con trái phải nhỏ hơn nút cha trực tiếp gần nhất theo mọi chiều; điều kiện cần xét theo **tất cả tổ tiên có ràng buộc**.

Ngược lại, nếu đặt 45 làm hậu duệ của 10 ở cây con trái của 40 thì sai, dù 45 có thể lớn hơn cha trực tiếp 10. Mỗi nút chịu đồng thời nhiều cận từ các tổ tiên.

### 1.2. Ràng buộc truyền từ tổ tiên xuống hậu duệ

Khi đi từ gốc xuống:

- Đi sang trái tại nút k làm **cận trên** của nhánh mới nhỏ hơn k.
- Đi sang phải tại nút k làm **cận dưới** của nhánh mới lớn hơn k.
- Cận từ các tổ tiên vẫn còn hiệu lực khi đi sâu hơn.

Ví dụ ở gốc 40, ta đi trái nên mọi nút trong nhánh đó phải nhỏ hơn 40. Sau đó tại 20 đi phải, nút mới phải lớn hơn 20 **đồng thời** nhỏ hơn 40. Vì thế vị trí đó có khoảng hợp lệ:

\[
20 < key < 40.
\]

Nút 30 hợp lệ; nút 50 không hợp lệ.

## 2. Cận min/max: cách mô tả bất biến một cách chính xác

Cách kiểm tra dễ hiểu là truyền xuống mỗi cây con một **cận dưới** và **cận trên**:

- Cận dưới cho biết khóa phải lớn hơn (hoặc lớn hơn hay bằng, tùy chính sách trùng).
- Cận trên cho biết khóa phải nhỏ hơn (hoặc nhỏ hơn hay bằng).
- Mỗi lần rẽ trái/phải, cập nhật một cận, đồng thời giữ nguyên cận còn lại.

Với khóa duy nhất và so sánh nghiêm ngặt:

~~~text
validate(node, lower, upper):
    nếu node rỗng:
        return true

    nếu lower tồn tại và node.key <= lower:
        return false

    nếu upper tồn tại và node.key >= upper:
        return false

    return validate(node.left, lower, node.key)
       và validate(node.right, node.key, upper)
~~~

Gốc ban đầu không bị giới hạn:

\[
validate(root,-\infty,+\infty).
\]

Ví dụ:

~~~text
Gốc 40:      (-∞, +∞)
Đi trái 20:  (-∞, 40)
Đi phải 30: (20, 40)
Đi phải 35: (30, 40)
~~~

Mỗi bước làm khoảng hợp lệ hẹp lại. Một nút vi phạm bất kỳ cận nào từ tổ tiên đều bị phát hiện.

### 2.1. Vì sao chỉ so sánh với cha trực tiếp là sai?

Một kiểm tra sai thường có dạng:

~~~python
def bad_validate(node):
    if node is None:
        return True

    if node.left is not None and node.left.key >= node.key:
        return False
    if node.right is not None and node.right.key <= node.key:
        return False

    return bad_validate(node.left) and bad_validate(node.right)
~~~

Hàm này chỉ kiểm tra từng cạnh cha–con. Nó sẽ chấp nhận một nút 50 ở sâu trong cây con trái của 40 nếu cha trực tiếp của 50 là 20. Trong khi BST yêu cầu 50 phải nhỏ hơn **cả 20 theo nhánh đó lẫn 40 theo tổ tiên**; thực tế 50 vi phạm cận trên 40.

Bài học: **tính đúng cục bộ không đảm bảo tính đúng toàn cục**. Bất biến BST là một điều kiện đệ quy có mang theo giới hạn từ tổ tiên.

### 2.2. Cách kiểm tra bằng inorder

Một cách khác là duyệt inorder (trái → nút → phải) và kiểm tra dãy khóa có **tăng nghiêm ngặt** hay không, nếu dùng chính sách khóa duy nhất.

~~~python
def is_bst_inorder(root):
    previous = None
    has_previous = False

    def visit(node):
        nonlocal previous, has_previous

        if node is None:
            return True

        if not visit(node.left):
            return False

        if has_previous and not (previous < node.key):
            return False

        previous = node.key
        has_previous = True

        return visit(node.right)

    return visit(root)
~~~

Một BST hợp lệ có inorder tăng nghiêm ngặt. Ngược lại, nếu inorder tăng nghiêm ngặt, cấu trúc thỏa thứ tự BST với khóa phân biệt và comparator nhất quán.

Cách này cần duyệt tối đa n nút, thời gian **O(n)** và call stack **O(h)**. Cách truyền cận min/max cũng **O(n)** nhưng có thể dừng ngay khi gặp nút sai. Hai cách đều hữu ích cho validator; truyền cận thường biểu đạt trực tiếp điều kiện tổ tiên.

## 3. Comparator và quy tắc khóa trùng

Bất biến BST không chỉ phụ thuộc toán tử nhỏ hơn. Nó phụ thuộc **quy tắc so sánh được dùng nhất quán** trong mọi thao tác.

### 3.1. Thứ tự phải nhất quán

Với khóa số nguyên, ta có thể dùng thứ tự số học. Với chuỗi, ta cần biết đang dùng thứ tự từ điển, thứ tự không phân biệt hoa/thường, hay một collation riêng. Với đối tượng, comparator phải xác định cách so sánh các trường.

Một comparator phù hợp cho BST cần có thứ tự nhất quán (thường là **strict weak ordering** trong C++ hoặc một thứ tự toàn phần phù hợp với API). Nếu comparator thay đổi kết quả theo thời gian hoặc không nhất quán, đường tìm kiếm có thể bỏ qua khóa đã lưu.

Ví dụ, nếu lúc chèn so sánh chuỗi có phân biệt hoa/thường nhưng lúc tìm lại không phân biệt, hai thao tác có thể đi các nhánh khác nhau.

### 3.2. Khóa trùng không có một chính sách mặc định chung

Các lựa chọn phổ biến:

1. **Không cho phép khóa trùng:** nếu khóa đã tồn tại, cập nhật value hoặc từ chối thêm.
2. **Gom nhiều value tại một nút:** khóa chỉ xuất hiện một lần, value là danh sách các bản ghi trùng.
3. **Dùng khóa tổng hợp:** ví dụ (score, submissionId), để các điểm bằng nhau vẫn có thứ tự phân biệt.
4. **Cho khóa bằng nhau đi cố định một phía:** cần định nghĩa rõ và bảo đảm mọi thao tác tìm/chèn/xóa hiểu cùng quy tắc; cân bằng cây và xử lý bản sao cần cẩn thận.

Trong phần cài đặt Python của bài này, ta chọn chính sách **mỗi khóa chỉ có một nút**. Chèn khóa đã có sẽ cập nhật value; validator yêu cầu thứ tự tăng nghiêm ngặt.

### 3.3. Cận bao gồm và cận loại trừ

Nếu dùng khóa trùng và cho phép bằng nhau ở một phía, validator cần phân biệt:

- Cận dưới nghiêm ngặt: key > lower.
- Cận dưới bao gồm: key >= lower.
- Cận trên nghiêm ngặt: key < upper.
- Cận trên bao gồm: key <= upper.

Không thể chỉ đổi một dấu so sánh tùy tiện. Ví dụ, nếu quy ước khóa bằng nhau luôn nằm trong cây con phải, thì cây con phải có cận dưới **bao gồm** nút cha, nhưng toàn bộ cây con đó vẫn phải tuân thủ cận từ tổ tiên. Với nhiều khóa trùng, thường dễ hiểu và dễ kiểm thử hơn nếu lưu chúng trong một bucket/list tại một nút khóa duy nhất hoặc tạo khóa tổng hợp có tie-breaker.

## 4. BST hỗ trợ tìm kiếm vì sao?

Giả sử cây hợp lệ và ta cần tìm khóa q tại nút có khóa k:

- Nếu q = k: tìm thấy.
- Nếu q < k: theo bất biến, mọi khóa trong cây con phải đều lớn hơn k, nên không thể chứa q; chỉ cần tìm cây con trái.
- Nếu q > k: mọi khóa trong cây con trái đều nhỏ hơn k, nên chỉ cần tìm cây con phải.

~~~text
search(node, q):
    while node != null:
        if q == node.key:
            return node
        if q < node.key:
            node = node.left
        else:
            node = node.right
    return NOT_FOUND
~~~

Mỗi phép so sánh loại bỏ một cây con hoàn chỉnh. Đây là **lý do cốt lõi** BST có thể tìm nhanh khi cây đủ thấp.

### 4.1. Ví dụ tìm khóa 50

~~~text
                  40
                /    \
              20      60
             /  \    /  \
           10   30  50   70

Tìm 50:
50 > 40  → đi phải
50 < 60  → đi trái
50 = 50  → tìm thấy
~~~

Ta chỉ thăm 3 nút thay vì duyệt cả 7 nút.

### 4.2. Tìm khóa không tồn tại

Tìm 55:

~~~text
55 > 40 → phải tới 60
55 < 60 → trái tới 50
55 > 50 → phải, nhưng nhánh phải rỗng
→ NOT_FOUND
~~~

Nếu cây hợp lệ, khi đi tới một liên kết rỗng, ta biết khóa không tồn tại. Không cần kiểm tra các nhánh đã bị loại bỏ.

## 5. Chèn khóa mới mà không phá bất biến

Chèn một khóa mới bắt đầu như tìm kiếm. Ta đi theo cùng quy tắc so sánh cho tới khi gặp liên kết rỗng. Nút mới được gắn đúng vào vị trí đó.

~~~text
insert(node, key, value):
    nếu node rỗng:
        return Node(key, value)

    nếu key < node.key:
        node.left = insert(node.left, key, value)
    ngược lại nếu key > node.key:
        node.right = insert(node.right, key, value)
    ngược lại:
        node.value = value       # chính sách cập nhật khóa trùng

    return node
~~~

Vì vị trí chèn được chọn từ các cận mà đường đi đã áp đặt, nút mới nằm trong khoảng hợp lệ của tất cả tổ tiên. Các cây con khác không thay đổi, nên bất biến được giữ.

### 5.1. Ví dụ chèn 25

Bắt đầu với BST:

~~~text
                  40
                /    \
              20      60
             /  \    /  \
           10   30  50   70
~~~

Đường tìm vị trí:

1. 25 < 40: sang trái.
2. 25 > 20: sang phải.
3. 25 < 30: sang trái, vị trí rỗng.

Sau khi chèn:

~~~text
                  40
                /    \
              20      60
             /  \    /  \
           10   30  50   70
               /
              25
~~~

Nút 25 thỏa 20 < 25 < 30 và đồng thời 25 < 40. Những cận từ tổ tiên vẫn được bảo toàn.

### 5.2. Vì sao không thể gắn nút vào một vị trí bất kỳ?

Nếu gắn 55 vào cây con trái của 40 chỉ vì tìm thấy một liên kết rỗng ở đó, ta có thể tạo một cấu trúc không còn BST. Mỗi vị trí rỗng đều có **một khoảng khóa hợp lệ** được xác định bởi toàn bộ đường từ gốc. Chèn đúng phải đi theo so sánh, hoặc phải kiểm tra khoảng hợp lệ tương đương.

## 6. Xóa nút và bảo toàn thứ tự toàn cục

Xóa khó hơn tìm và chèn vì phải nối lại cây con mà vẫn giữ mọi cận tổ tiên.

### 6.1. Nút lá: không có con

Nếu nút cần xóa là lá, chỉ cần bỏ liên kết từ cha tới nó. Không có cây con nào cần chuyển, nên các bất biến còn lại vẫn đúng.

~~~text
Trước:              Sau khi xóa 10:

      20                    20
     /  \                    \
   10   30                   30
~~~

### 6.2. Nút có một con

Nếu nút có đúng một con, nối cha của nút trực tiếp tới cây con duy nhất. Mọi khóa trong cây con đó đã nằm trong khoảng hợp lệ của nút bị xóa, nên khi thay nút bằng cây con, cận từ tổ tiên vẫn được giữ.

~~~text
Trước:                 Sau khi xóa 20:

       40                     40
      /                      /
    20                     30
      \
       30
~~~

Trong ví dụ, 30 là cây con phải của 20 và cũng nhỏ hơn 40; thay 20 bằng 30 vẫn đúng.

### 6.3. Nút có hai con

Nếu nút có hai con, không thể chỉ nối một con tùy ý lên thay. Một cách chuẩn là tìm **inorder successor**: nút nhỏ nhất trong cây con phải. Sau đó:

1. Lưu khóa/value của successor.
2. Thay dữ liệu nút cần xóa bằng dữ liệu successor (hoặc di chuyển chính nút successor tùy cách quản lý node).
3. Xóa successor ở vị trí cũ. Successor không có con trái; nó có thể không có con hoặc có một con phải.
4. Nối lại cây con phải của successor nếu có.

Tại sao hợp lệ? Successor là **nhỏ nhất trong toàn bộ cây con phải**, nên nó lớn hơn khóa trong cây con trái của nút bị xóa, và không lớn hơn các khóa còn lại trong cây con phải. Sau khi thay thế, ranh giới thứ tự vẫn đúng.

Có thể dùng **inorder predecessor** (lớn nhất trong cây con trái) theo lập luận đối xứng.

## 7. Cài đặt Python: BST khóa duy nhất

Ví dụ dưới đây cài các thao tác cơ bản với khóa số nguyên. Chính sách khóa trùng là **cập nhật value**. Cây không tự cân bằng, nên độ phức tạp phụ thuộc chiều cao h.

~~~python
class Node:
    def __init__(self, key, value=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None


class BST:
    def __init__(self):
        self.root = None
        self.size = 0

    def find(self, key):
        node = self.root
        while node is not None:
            if key == node.key:
                return (True, node.value)
            if key < node.key:
                node = node.left
            else:
                node = node.right
        return (False, None)

    def put(self, key, value):
        if self.root is None:
            self.root = Node(key, value)
            self.size = 1
            return True

        node = self.root
        while True:
            if key == node.key:
                node.value = value
                return False
            if key < node.key:
                if node.left is None:
                    node.left = Node(key, value)
                    self.size += 1
                    return True
                node = node.left
            else:
                if node.right is None:
                    node.right = Node(key, value)
                    self.size += 1
                    return True
                node = node.right

    def min_node(self, node=None):
        node = self.root if node is None else node
        if node is None:
            return None
        while node.left is not None:
            node = node.left
        return node

    def _delete(self, node, key):
        if node is None:
            return (None, False, None)

        if key < node.key:
            node.left, deleted, old_value = self._delete(node.left, key)
            return (node, deleted, old_value)

        if key > node.key:
            node.right, deleted, old_value = self._delete(node.right, key)
            return (node, deleted, old_value)

        # Tìm thấy nút cần xóa.
        old_value = node.value

        if node.left is None:
            return (node.right, True, old_value)

        if node.right is None:
            return (node.left, True, old_value)

        # Hai con: lấy inorder successor ở cây con phải.
        successor = self.min_node(node.right)
        node.key = successor.key
        node.value = successor.value
        node.right, _, _ = self._delete(node.right, successor.key)
        return (node, True, old_value)

    def delete(self, key):
        self.root, deleted, old_value = self._delete(self.root, key)
        if deleted:
            self.size -= 1
        return (deleted, old_value)

    def inorder(self):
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
~~~

### 7.1. Validator truyền cận toàn cục

Validator dưới đây kiểm tra mỗi nút có nằm trong khoảng hợp lệ do tổ tiên truyền xuống hay không. Nó dùng khóa duy nhất và so sánh số học nghiêm ngặt.

~~~python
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

Ở đây dùng None làm dấu “không có cận” vì ví dụ giới hạn khóa là số nguyên; nếu khóa có thể là None, nên dùng sentinel riêng hoặc kiểu cận tường minh. Với comparator tùy chỉnh, validator cũng phải dùng đúng comparator như thao tác tìm/chèn/xóa.

### 7.2. Kiểm thử thao tác

~~~python
tree = BST()

for key in [40, 20, 60, 10, 30, 50, 70, 25]:
    assert tree.put(key, str(key)) is True
    assert validate_bst(tree.root)

assert tree.inorder() == [
    (10, "10"), (20, "20"), (25, "25"), (30, "30"),
    (40, "40"), (50, "50"), (60, "60"), (70, "70")
]

assert tree.find(25) == (True, "25")
assert tree.find(99) == (False, None)

# Khóa trùng chỉ cập nhật value, không tăng size.
old_size = tree.size
assert tree.put(25, "updated") is False
assert tree.size == old_size
assert tree.find(25) == (True, "updated")

# Xóa nút lá.
assert tree.delete(10) == (True, "10")
assert validate_bst(tree.root)

# Xóa nút có một con.
assert tree.delete(30) == (True, "30")
assert validate_bst(tree.root)

# Xóa nút có hai con.
assert tree.delete(40) == (True, "40")
assert validate_bst(tree.root)

# Xóa khóa không tồn tại không đổi size.
old_size = tree.size
assert tree.delete(999) == (False, None)
assert tree.size == old_size
assert validate_bst(tree.root)
~~~

Đoạn kiểm thử dùng validator sau từng thay đổi để bắt lỗi phá vỡ **cận từ tổ tiên**. Việc kiểm tra inorder cũng xác nhận dãy khóa tăng nghiêm ngặt.

## 8. Chứng minh bất biến được bảo toàn

Ta có thể lập luận theo quy nạp trên chuỗi thao tác.

### 8.1. Cơ sở

Cây rỗng là BST hợp lệ vì không có nút nào vi phạm. Khi tạo một nút gốc duy nhất, cây có một khóa và không có cây con trái/phải; bất biến đúng một cách hiển nhiên.

### 8.2. Tìm kiếm không thay đổi cây

Find chỉ đọc liên kết và khóa, không sửa node. Vì thế nếu cây hợp lệ trước khi tìm, nó vẫn hợp lệ sau khi tìm.

### 8.3. Chèn giữ các cận của đường đi

Giả sử trước chèn, mọi nút thỏa cận từ tổ tiên. Thuật toán bắt đầu ở gốc, mỗi lần so sánh quyết định đi trái hay phải. Vị trí rỗng cuối cùng nằm trong giao của mọi cận trên đường đi. Khóa mới chỉ được gắn vào khi nó thỏa tất cả các so sánh đã đi qua; các nút khác không thay đổi. Do đó BST vẫn hợp lệ.

Nếu khóa đã có, cập nhật value mà không đổi key hoặc liên kết nên bất biến thứ tự không đổi.

### 8.4. Xóa giữ thứ tự

- Xóa lá không để lại cây con cần đặt lại.
- Xóa nút một con thay nút bằng cây con duy nhất; mọi khóa trong cây con vốn nằm trong khoảng của nút cũ nên vẫn thỏa cận tổ tiên.
- Xóa nút hai con bằng successor: successor là khóa nhỏ nhất của cây con phải, nên lớn hơn mọi khóa ở cây con trái và nhỏ hơn mọi khóa còn lại trong cây con phải. Xóa successor tại vị trí cũ là trường hợp nút không có con trái, do đó việc nối lại không phá thứ tự.

Như vậy, các thao tác trên giữ bất biến BST nếu comparator ổn định và chính sách khóa trùng được thực hiện nhất quán.

## 9. Độ phức tạp phụ thuộc chiều cao, không chỉ số nút

Gọi n là số nút và h là chiều cao tính theo số cạnh. Find, put và delete đi theo một đường từ gốc xuống tối đa h mức, nên:

\[
T(n)=O(h+1).
\]

Với cây cân bằng, h = O(log n), nên các thao tác chính có O(log n). Với cây lệch thành một chuỗi, h = n-1, nên chúng có O(n).

| Thao tác | BST thường | BST cân bằng |
| --- | --- | --- |
| Find | O(h), worst-case O(n) | O(log n) |
| Insert | O(h), worst-case O(n) | O(log n) |
| Delete | O(h), worst-case O(n) | O(log n) |
| Min/max | O(h), worst-case O(n) | O(log n), hoặc O(1) nếu lưu pointer biên |
| Inorder traversal | O(n) | O(n) |
| Validate bằng cận | O(n) | O(n) |
| Bộ nhớ nút | O(n) | O(n) |
| Stack đệ quy validator | O(h) | O(log n) |

Một BST cơ bản **không tự cân bằng**. Nếu dữ liệu đến theo thứ tự tăng dần, nó có thể lệch phải; theo thứ tự giảm dần, có thể lệch trái. AVL và red-black tree bổ sung quy tắc cân bằng để bảo đảm chiều cao logarit.

### 9.1. Tại sao chiều cao ảnh hưởng tìm kiếm?

BST chỉ loại được một cây con mỗi lần so sánh. Số lần loại nhánh chính là số mức đã đi qua. Nếu cây có chiều cao 3, một đường tìm kiếm thăm tối đa khoảng 4 nút. Nếu cây có chiều cao 999, đường tìm kiếm xấu nhất có thể thăm 1000 nút.

Không nên nói “BST luôn tìm kiếm O(log n)” nếu không nêu **giả thiết cây cân bằng**.

## 10. Truy vấn thứ tự từ bất biến BST

Do inorder của BST cho khóa tăng dần, ta có thể làm các truy vấn theo thứ tự:

- Min: đi liên tục sang trái.
- Max: đi liên tục sang phải.
- Lower bound: khóa nhỏ nhất lớn hơn hoặc bằng q.
- Predecessor: khóa lớn nhất nhỏ hơn q.
- Successor: khóa nhỏ nhất lớn hơn q.
- Range: bắt đầu tại lower bound rồi duyệt successor/inorder tới khi vượt cận trên.

### 10.1. Lower bound bằng đường đi

Giữ một ứng viên best:

~~~text
lower_bound(node, q):
    best = NOT_FOUND

    while node != null:
        if node.key >= q:
            best = node
            node = node.left
        else:
            node = node.right

    return best
~~~

Khi node.key >= q, nút hiện tại có thể là đáp án, nhưng còn có thể có khóa nhỏ hơn mà vẫn >= q ở cây con trái. Ta lưu node làm ứng viên rồi đi trái. Khi node.key < q, toàn bộ cây con trái nhỏ hơn node.key nên không thể đạt q; ta đi phải.

Thời gian O(h).

### 10.2. Range query

Với khoảng [low, high], có thể dùng lower bound để tới khóa đầu tiên >= low, sau đó duyệt inorder tiếp theo cho tới khi key > high. Nếu có k kết quả, thời gian:

\[
O(h+k).
\]

Với BST cân bằng, đó là O(log n + k). Nếu cây lệch, h có thể O(n).

### 10.3. Inorder không phải cách duy nhất nhưng là cách dễ chứng minh

Duyệt inorder bằng stack tường minh:

~~~python
def inorder_keys(root):
    result = []
    stack = []
    node = root

    while stack or node is not None:
        while node is not None:
            stack.append(node)
            node = node.left

        node = stack.pop()
        result.append(node.key)
        node = node.right

    return result
~~~

Mỗi nút được đẩy và lấy khỏi stack một lần, nên O(n) thời gian và O(h) bộ nhớ phụ (stack tối đa theo chiều cao trong cách duyệt này).

## 11. Các lỗi thường gặp khi kiểm tra BST

1. **Chỉ kiểm tra con trái < cha và con phải > cha.** Sai vì bỏ qua cận từ các tổ tiên.
2. **Kiểm tra min/max cục bộ nhưng không truyền cận xuống.** Một hậu duệ sâu vẫn có thể vi phạm nút gốc.
3. **Dùng comparator khác nhau giữa insert và find.** Có thể đặt và tìm cùng khóa ở hai nhánh khác nhau.
4. **Không định nghĩa chính sách khóa trùng.** Validator tăng nghiêm ngặt có thể từ chối cây mà insert lại cho phép trùng.
5. **Cho rằng BST cân bằng chỉ vì có bất biến thứ tự.** BST có thể lệch hoàn toàn.
6. **Dùng None vừa làm khóa hợp lệ vừa làm dấu cận không tồn tại.** Cần sentinel riêng hoặc kiểu biểu diễn cận.
7. **Xóa nút hai con bằng cách thay bằng con trái tùy ý.** Có thể phá cận giữa cây con trái/phải.
8. **Sau khi xóa successor, quên nối lại con phải của successor.** Có thể làm mất một cây con.
9. **Chỉ kiểm tra một số tìm kiếm mẫu.** Một BST sai vẫn có thể trả đúng vài truy vấn; validator toàn cục cần kiểm tra mọi nút.
10. **Dùng đệ quy sâu trên cây lệch.** Có thể vượt giới hạn call stack; cân nhắc phiên bản lặp hoặc cây tự cân bằng.
11. **Sửa trực tiếp khóa của một nút đang nằm trong cây.** Có thể làm sai thứ tự mà không thay liên kết.
12. **Nhầm cây nhị phân với BST.** Tối đa hai con không tự sinh ra thứ tự khóa.

## 12. Kiểm thử theo phản ví dụ và các ca biên

Một bộ kiểm thử cần có cây hợp lệ, cây sai chỉ ở một hậu duệ sâu, cây rỗng, một nút, khóa trùng và các hình dạng lệch.

~~~python
# BST hợp lệ
valid = Node(40)
valid.left = Node(20)
valid.right = Node(60)
valid.left.left = Node(10)
valid.left.right = Node(30)
assert validate_bst(valid)

# Con trực tiếp đúng nhưng hậu duệ vi phạm cận trên của gốc.
invalid = Node(40)
invalid.left = Node(20)
invalid.right = Node(60)
invalid.left.right = Node(50)
assert not validate_bst(invalid)

# Cây con trái có nút nằm trong khoảng hợp lệ của nhiều tổ tiên.
valid_deep = Node(40)
valid_deep.left = Node(20)
valid_deep.left.right = Node(35)
valid_deep.left.right.right = Node(37)
assert validate_bst(valid_deep)

# Cây rỗng và cây một nút.
assert validate_bst(None)
assert validate_bst(Node(5))

# Khóa trùng bị từ chối bởi chính sách nghiêm ngặt.
duplicate = Node(10)
duplicate.left = Node(10)
assert not validate_bst(duplicate)
~~~

Các trường hợp đáng kiểm tra thêm:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Mọi khóa tăng dần khi chèn | BST thường lệch phải nhưng validator vẫn true |
| Mọi khóa giảm dần khi chèn | BST thường lệch trái nhưng validator vẫn true |
| Khóa trùng | Kết quả theo chính sách đã công bố |
| Nút vi phạm cận từ gốc | Validator false |
| Nút vi phạm cận từ tổ tiên sâu | Validator false |
| Cập nhật value của khóa cũ | Cấu trúc và size không đổi |
| Xóa khóa không tồn tại | Cấu trúc không đổi |
| Xóa nút có 0, 1, 2 con | Inorder vẫn tăng nghiêm ngặt |
| Khóa đặc biệt hoặc comparator tùy chỉnh | Mọi API và validator dùng cùng quy tắc |

## 13. Bài tập tự luyện và gợi ý

**Bài 1.** Xét gốc 50, cây con trái có gốc 30, con phải của 30 là 45, và con trái của 45 là 42. Cây có hợp lệ không?

*Gợi ý:* Có. Các khóa trong cây con trái của 50 đều nhỏ hơn 50; 45 > 30 và 42 nằm trong khoảng 30 < 42 < 45.

**Bài 2.** Gốc 50, cây con trái có gốc 30, con phải của 30 là 60. Vì sao kiểm tra cha–con trực tiếp có thể không phát hiện lỗi ở một validator quá đơn giản?

*Gợi ý:* 60 > 30 đúng ở cạnh cha–con, nhưng 60 nằm trong cây con trái của 50 và phải nhỏ hơn 50. Validator cần truyền cận trên 50.

**Bài 3.** Viết các cận hợp lệ khi đi từ gốc 50, sang phải 80, rồi sang trái 65, rồi sang phải 70.

*Gợi ý:* Gốc không cận; ở 80 có (50, +∞); ở 65 có (50,80); ở 70 có (65,80).

**Bài 4.** Vì sao inorder tăng nghiêm ngặt là điều kiện tương đương BST khi khóa duy nhất và comparator nhất quán?

*Gợi ý:* Inorder của BST luôn liệt kê toàn bộ cây con trái trước nút rồi cây con phải. Ngược lại, nếu dãy inorder tăng nghiêm ngặt, mọi nút ở đoạn cây con trái đứng trước và nhỏ hơn nút; mọi nút ở đoạn cây con phải đứng sau và lớn hơn nút.

**Bài 5.** Chèn 25 vào BST gốc 40, có trái 20 và phải 60; 20 có phải 10 và phải 30. Nút mới nằm ở đâu? Các cận từ tổ tiên là gì?

*Gợi ý:* 25 < 40, 25 > 20, 25 < 30; gắn làm con trái của 30, trong khoảng (20,40) và đồng thời <30.

**Bài 6.** Xóa nút 40 có hai con trong cây ví dụ. Nếu dùng inorder successor, nút nào thay thế? Vì sao bất biến giữ được?

*Gợi ý:* Successor là 50, nhỏ nhất cây con phải. Nó lớn hơn mọi khóa bên trái và nhỏ hơn các khóa còn lại ở cây con phải.

**Bài 7.** Một BST có 1000 nút và chiều cao 999. Tìm kiếm xấu nhất có thể cần bao nhiêu nút được thăm? Điều này nói gì về lời hứa O(log n)?

*Gợi ý:* Có thể thăm 1000 nút. BST không tự cân bằng không bảo đảm O(log n); cần AVL, red-black hoặc cấu trúc cân bằng khác.

**Bài 8.** Comparator coi "An" và "an" là bằng nhau. Nếu insert dùng comparator không phân biệt hoa/thường nhưng find dùng so sánh chuỗi phân biệt hoa/thường, vấn đề gì xảy ra?

*Gợi ý:* Cùng một khóa logic có thể được đặt hoặc tìm theo đường khác nhau. Tất cả thao tác phải dùng cùng equality/order semantics.

**Bài 9.** Nếu muốn cho phép nhiều bài nộp có cùng điểm, nên lưu trực tiếp các điểm trùng thành nhiều nút bằng nhau hay dùng khóa tổng hợp (score, submissionId)? Nêu một ưu điểm của mỗi cách.

*Gợi ý:* Một node với danh sách value gọn nếu thường truy vấn theo score; khóa tổng hợp cho thứ tự phân biệt và dễ định vị từng submission, nhưng comparator phức tạp hơn.

**Bài 10.** Hãy mở rộng validator để hỗ trợ chính sách khóa trùng “bằng nhau luôn đi sang phải”. Những cận nào phải bao gồm và cận nào phải loại trừ?

*Gợi ý:* Cây con trái vẫn có cận trên nghiêm ngặt; cây con phải có cận dưới bao gồm. Cần mang theo cận inclusive/exclusive riêng biệt, không chỉ dùng hai giá trị min/max.

## 14. Ghi nhớ trọng tâm

- **BST là bất biến thứ tự toàn cục:** mọi khóa trong toàn bộ cây con trái nhỏ hơn nút; mọi khóa trong toàn bộ cây con phải lớn hơn nút theo cùng comparator và chính sách khóa trùng.
- Kiểm tra hai con trực tiếp là **không đủ**; mọi hậu duệ phải thỏa cận của tất cả tổ tiên trên đường từ gốc.
- **Truyền cận min/max** xuống cây con hoặc kiểm tra inorder tăng nghiêm ngặt là hai cách xác minh BST.
- Tìm kiếm loại bỏ một cây con ở mỗi bước vì bất biến thứ tự; chèn đi tới vị trí rỗng theo cùng quy tắc.
- Xóa nút hai con thường dùng **inorder successor/predecessor** để giữ ranh giới thứ tự.
- Find/insert/delete có chi phí **O(h)**; chỉ khi cây cân bằng mới bảo đảm **O(log n)**. BST thường có thể lệch và mất ưu thế.
- Comparator và chính sách khóa trùng phải được dùng nhất quán ở mọi thao tác và validator.
- Inorder của BST khóa duy nhất tạo dãy tăng nghiêm ngặt; tính chất này không áp dụng cho mọi cây nhị phân.
- Khi cài đặt, hãy kiểm thử phản ví dụ có hậu duệ vi phạm cận gốc, không chỉ các lỗi ở con trực tiếp.

Một BST đúng không phải chỉ là cây có các con trông có vẻ nằm đúng phía. **Mỗi nút phải nằm trong khoảng khóa được xác định bởi toàn bộ đường đi từ gốc tới nó.** Khi duy trì và kiểm tra được khoảng đó, các thao tác tìm, chèn, xóa và duyệt theo thứ tự mới có cơ sở để hoạt động chính xác.
