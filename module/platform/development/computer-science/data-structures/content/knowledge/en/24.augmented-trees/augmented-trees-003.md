# Cây thống kê thứ tự với kích thước cây con

## 1. Vì sao cây tìm kiếm cần thêm thông tin?

Cây tìm kiếm nhị phân (BST) lưu khóa theo thứ tự:

- Mọi khóa trong cây con trái nhỏ hơn khóa tại nút.
- Mọi khóa trong cây con phải lớn hơn khóa tại nút.

Với BST cân bằng, tìm kiếm một khóa có chi phí O(log n). Nhưng nếu ứng dụng cần hỏi **phần tử nhỏ thứ k**, **một khóa đứng ở vị trí nào**, hoặc **có bao nhiêu khóa nhỏ hơn x**, việc chỉ lưu khóa và con trỏ trái/phải chưa đủ để trả lời hiệu quả.

Ta có thể duyệt inorder để lấy toàn bộ khóa rồi đếm, nhưng cách đó tốn O(n) thời gian. Một cách tốt hơn là tăng cường mỗi nút bằng số lượng nút trong cây con của nó.

**Cây thống kê thứ tự (order-statistic tree)** lưu thêm trường subtree_size tại mỗi nút:

\[
size(x)=1+size(x.left)+size(x.right).
\]

Quy ước cây rỗng có kích thước 0. Nhờ biết số nút bên trái, ta có thể quyết định phần tử cần tìm nằm ở cây con trái, chính nút hiện tại hay cây con phải.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Cây tăng cường** này tập trung vào việc bổ sung kích thước cây con để hỗ trợ truy vấn thứ hạng và chọn phần tử theo thứ tự.

Sau bài học, bạn có thể:

1. Giải thích augmentation và bất biến subtree_size.
2. Tính kích thước cây con sau khi thay đổi một nhánh.
3. Cài đặt select(k) theo chỉ số bắt đầu từ 0.
4. Cài đặt rank(key) để đếm số khóa nhỏ hơn một khóa.
5. Duy trì metadata khi chèn, xóa và quay AVL.
6. Phân tích vì sao rank/select chạy O(log n) trên cây cân bằng.
7. Phân biệt chi phí của cây cân bằng với BST có thể suy biến.

## 2. Augmentation là gì?

Augmentation là kỹ thuật lưu thêm metadata tại mỗi nút để hỗ trợ truy vấn mới, trong khi vẫn giữ cấu trúc cơ sở và các bất biến của nó.

Một nút BST cơ bản thường có:

~~~text
Node
  key
  left
  right
~~~

Nút trong order-statistic tree có thêm:

~~~text
Node
  key
  value
  left
  right
  height
  subtree_size
~~~

Trong bài này, height được dùng để giữ cân bằng AVL; subtree_size phục vụ truy vấn thống kê thứ tự.

### 2.1. Metadata phải tính được từ nút và các con

Một thuộc tính augmentation dễ duy trì thường có dạng:

\[
metadata(x)=F(metadata(x.left),metadata(x.right),data(x)).
\]

Với subtree size:

\[
size(x)=size(x.left)+1+size(x.right).
\]

Ta chỉ cần biết kích thước hai cây con và tính lại một số phép cộng hằng số. Không cần quét toàn bộ cây con mỗi khi cập nhật.

### 2.2. Bất biến là điều kiện bắt buộc

Mỗi nút phải luôn thỏa:

~~~text
subtree_size(x)
    = 1
    + subtree_size(x.left)
    + subtree_size(x.right)
~~~

Nếu một phép quay thay đổi con trái/phải nhưng quên cập nhật subtree_size, cây vẫn có thể trông đúng khi duyệt inorder, nhưng rank và select sẽ trả kết quả sai.

## 3. Ví dụ cây và kích thước cây con

Xét cây có các khóa 5, 10, 15, 20, 25, 30, 35:

~~~text
                  20 (size=7)
                 /          \
          10 (size=3)      30 (size=3)
           /     \          /     \
       5 (1)   15 (1)   25 (1)   35 (1)
~~~

Tại nút 10:

\[
size(10)=1+1+1=3.
\]

Tại nút 30:

\[
size(30)=1+1+1=3.
\]

Tại gốc 20:

\[
size(20)=1+3+3=7.
\]

### 3.1. Kích thước cây con trái cho biết vị trí của nút

Ở gốc 20, cây con trái có 3 nút. Theo thứ tự inorder:

1. Ba phần tử đầu nằm trong cây con trái: 5, 10, 15.
2. Phần tử tiếp theo là chính nút 20.
3. Các phần tử còn lại nằm trong cây con phải: 25, 30, 35.

Do đó:

- Chỉ số 0, 1, 2 thuộc cây con trái.
- Chỉ số 3 là nút 20.
- Chỉ số 4, 5, 6 thuộc cây con phải.

Đây là nền tảng của select(k).

## 4. Quy ước thứ hạng và chỉ số

Trong bài này, select(k) dùng chỉ số bắt đầu từ 0:

- select(0) trả khóa nhỏ nhất.
- select(1) trả khóa nhỏ thứ hai.
- select(n - 1) trả khóa lớn nhất.

rank(key) trả số lượng khóa **nhỏ hơn nghiêm ngặt** key. Nếu key tồn tại, đây chính là vị trí zero-based của key trong thứ tự tăng dần. Nếu key không tồn tại, kết quả là vị trí chèn của key trong dãy đã sắp xếp.

Ví dụ với các khóa:

~~~text
5, 10, 15, 20, 25, 30, 35
~~~

| Truy vấn | Kết quả | Ý nghĩa |
| --- | --- | --- |
| select(0) | 5 | Phần tử nhỏ nhất |
| select(3) | 20 | Phần tử nhỏ thứ tư |
| select(6) | 35 | Phần tử lớn nhất |
| rank(5) | 0 | Không có khóa nào nhỏ hơn 5 |
| rank(20) | 3 | Có 3 khóa nhỏ hơn 20 |
| rank(22) | 4 | Có 4 khóa nhỏ hơn 22 |
| rank(40) | 7 | Cả 7 khóa đều nhỏ hơn 40 |

### 4.1. Phân biệt rank zero-based và thứ hạng one-based

Một số tài liệu gọi phần tử nhỏ nhất là phần tử hạng 1. Khi đó:

\[
rank_{1-based}(key)=rank(key)+1
\]

nếu key tồn tại.

Ta dùng quy ước zero-based xuyên suốt để khớp với chỉ số mảng và Python. Nếu API cần thứ hạng one-based, hãy đổi ở lớp giao diện và ghi rõ hợp đồng.

## 5. Truy vấn select(k): chọn phần tử theo thứ tự

Tại nút x, đặt:

\[
L=size(x.left).
\]

Trong thứ tự inorder:

- L phần tử đầu tiên nằm trong cây con trái.
- Nút x đứng tại chỉ số L tính trong cây con hiện tại.
- Các phần tử có chỉ số lớn hơn L nằm trong cây con phải.

Vì vậy:

1. Nếu k < L, đi sang trái; k không đổi.
2. Nếu k = L, trả về x.
3. Nếu k > L, đi sang phải với chỉ số mới k - L - 1.

### 5.1. Mã giả

~~~text
select(x, k):
    L = size(x.left)

    nếu k < L:
        return select(x.left, k)

    nếu k == L:
        return x

    return select(x.right, k - L - 1)
~~~

Ví dụ select(5) tại gốc 20:

- size cây con trái = 3.
- 5 > 3, nên chuyển sang cây con phải với k mới = 5 − 3 − 1 = 1.
- Tại nút 30, cây con trái có size 1.
- k mới bằng 1, nên chọn nút 30.

Kết quả là 30, phần tử có chỉ số 5 trong dãy đã sắp xếp.

### 5.2. Kiểm tra chỉ số

Nếu cây có n nút, chỉ số hợp lệ là:

\[
0\le k<n.
\]

Nếu k âm hoặc k ≥ n, API nên báo lỗi chỉ số thay vì trả về một nút tùy ý.

## 6. Truy vấn rank(key): đếm số khóa nhỏ hơn

Ta đi từ gốc xuống như tìm kiếm BST, đồng thời cộng kích thước những vùng chắc chắn nhỏ hơn key.

Tại nút x:

- Nếu key < x.key, mọi nút ở cây con phải và chính x đều lớn hơn key; đi trái.
- Nếu x.key < key, toàn bộ cây con trái và chính x đều nhỏ hơn key; cộng size(x.left) + 1, rồi đi phải.
- Nếu hai khóa tương đương theo comparator, cộng size(x.left) và kết thúc.

Nếu đi tới cây rỗng mà chưa gặp khóa, tổng đã cộng là số khóa nhỏ hơn key, tức vị trí chèn của key.

### 6.1. Mã giả

~~~text
rank(root, key):
    result = 0
    current = root

    while current tồn tại:
        nếu key < current.key:
            current = current.left
        ngược lại nếu current.key < key:
            result += size(current.left) + 1
            current = current.right
        ngược lại:
            return result + size(current.left)

    return result
~~~

Ví dụ rank(22):

- Tại 20: 20 < 22, cộng size(left) + 1 = 3 + 1 = 4, đi phải.
- Tại 30: 22 < 30, đi trái.
- Tại 25: 22 < 25, đi trái.
- Tới NIL, trả 4.

Có bốn khóa nhỏ hơn 22: 5, 10, 15, 20.

### 6.2. Rank của khóa không tồn tại

Nếu key không có trong cây, thuật toán vẫn trả số khóa nhỏ hơn key. Đây là vị trí mà key sẽ được chèn để giữ thứ tự.

Ví dụ rank(22) = 4 dù 22 chưa được lưu.

## 7. Từ BST sang cây cân bằng có augmentation

Nếu chỉ tăng cường một BST không cân bằng, rank và select vẫn đúng, nhưng đường đi có thể dài O(n). Muốn có O(log n), cần kết hợp augmentation với cây tự cân bằng.

Có thể tăng cường nhiều loại cây:

- AVL tree.
- Red-black tree.
- Treap.

Trong bài này, ta chọn **AVL tree** để minh họa. AVL giữ chênh lệch chiều cao hai cây con của mỗi nút không quá 1. Mỗi nút lưu cả height và subtree_size.

### 7.1. Metadata tại một nút AVL

Quy ước:

- Cây rỗng có height = 0 và size = 0.
- Nút lá có height = 1 và size = 1.

Với nút x:

\[
height(x)=1+\max(height(x.left),height(x.right))
\]

\[
size(x)=1+size(x.left)+size(x.right).
\]

Hai metadata được tính lại trong cùng một hàm refresh.

### 7.2. Balance factor

Định nghĩa:

\[
BF(x)=height(x.left)-height(x.right).
\]

AVL yêu cầu:

\[
-1\le BF(x)\le 1.
\]

Khi insert/delete làm mất cân bằng, cây quay để khôi phục điều kiện này. Sau mỗi thay đổi liên kết, phải cập nhật height và subtree_size theo đúng thứ tự.

## 8. Cập nhật subtree_size khi chèn

Khi chèn một khóa mới, trước hết đi theo quy tắc BST để tìm vị trí lá. Khi quay lui:

1. Cập nhật height từ hai con.
2. Cập nhật subtree_size từ hai con.
3. Kiểm tra balance factor.
4. Nếu cần, quay AVL và cập nhật metadata ở các nút bị thay đổi.

Ví dụ thêm 17 vào cây ở mục 3:

- 17 đi vào cây con phải của 15.
- size(15) tăng từ 1 lên 2.
- size(10) tăng từ 3 lên 4.
- size(20) tăng từ 7 lên 8.

Nếu không có quay, chỉ các nút trên đường từ vị trí chèn về gốc cần cập nhật.

### 8.1. Chèn khóa đã tồn tại

Cài đặt bên dưới dùng chính sách map:

- Nếu key chưa có, tạo nút và tăng subtree_size trên đường đi.
- Nếu key đã có, chỉ cập nhật value; số nút không đổi.

Vì vậy, duplicate update không làm tăng subtree_size.

## 9. Cập nhật subtree_size khi xóa

Khi xóa một nút:

- Nếu nút là lá, bỏ liên kết từ cha.
- Nếu nút có một con, thay nút bằng cây con đó.
- Nếu nút có hai con, tìm successor (nút nhỏ nhất ở cây con phải), chuyển successor lên vị trí nút bị xóa, rồi tái cân bằng.

Trên đường quay lui, cập nhật lại height, subtree_size và cân bằng AVL.

### 9.1. Vì sao xóa nút hai con cần cẩn thận?

Giả sử xóa nút 20. Successor là nút nhỏ nhất trong cây con phải, ví dụ 25. Sau khi chuyển 25 lên vị trí 20:

- Cây con trái của nút thay thế là cây con trái cũ của 20.
- Cây con phải là cây con phải cũ sau khi đã lấy 25 ra.
- subtree_size của nút thay thế phải được tính lại từ hai cây con mới.

Không được giữ nguyên size cũ của successor vì kích thước cây con tại vị trí mới đã khác.

### 9.2. Xóa khóa không tồn tại

Nếu không tìm thấy key, cây không thay đổi:

- Không thay đổi subtree_size.
- Không thay đổi height hoặc shape.
- Không giảm số phần tử.

## 10. Phép quay AVL phải cập nhật metadata

Xét quay phải tại nút y:

~~~text
       y                 x
      / \               / \
     x   C     -->     A   y
    / \                   / \
   A   B                 B   C
~~~

Các liên kết thay đổi:

- y.left nhận B.
- x.right trỏ tới y.

Sau khi nối lại, thứ tự cập nhật metadata:

1. Refresh y trước vì y trở thành nút con.
2. Refresh x sau vì x trở thành gốc cây con mới.

### 10.1. Công thức

~~~python
y.left = x.right
x.right = y
refresh(y)
refresh(x)
~~~

Quay trái đối xứng: cập nhật nút cũ ở dưới trước, nút mới ở trên sau.

Nếu refresh theo thứ tự ngược, x có thể đọc size cũ của y và lưu kết quả sai.

## 11. Cài đặt OrderStatisticTree bằng AVL

Ta xây dựng một ordered map đơn giản:

- key quyết định thứ tự.
- value là dữ liệu đi kèm.
- Mỗi key chỉ xuất hiện một lần.
- Insert key trùng cập nhật value và không đổi số nút.
- Select dùng chỉ số zero-based.
- Rank đếm số key nhỏ hơn nghiêm ngặt.

Mỗi nút lưu:

~~~text
Node
  key
  value
  left
  right
  height
  subtree_size
~~~

Các hàm refresh và rebalance được gọi trên đường quay lui sau insert/delete và sau mỗi phép quay.

### 11.1. Node và các hàm metadata

~~~python
class Node:
    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1
        self.subtree_size = 1


class OrderStatisticTree:
    def __init__(self):
        self.root = None

    @staticmethod
    def _height(node):
        return node.height if node is not None else 0

    @staticmethod
    def _size(node):
        return node.subtree_size if node is not None else 0

    def _refresh(self, node):
        node.height = 1 + max(
            self._height(node.left),
            self._height(node.right),
        )
        node.subtree_size = (
            1 + self._size(node.left) + self._size(node.right)
        )

    def _balance_factor(self, node):
        return self._height(node.left) - self._height(node.right)
~~~

Refresh chạy O(1): chỉ đọc metadata của hai con và tính lại hai giá trị tại nút hiện tại.

### 11.2. Phép quay

~~~python
    def _rotate_right(self, y):
        x = y.left
        middle = x.right

        x.right = y
        y.left = middle

        self._refresh(y)
        self._refresh(x)
        return x

    def _rotate_left(self, x):
        y = x.right
        middle = y.left

        y.left = x
        x.right = middle

        self._refresh(x)
        self._refresh(y)
        return y
~~~

Nút cũ ở dưới được refresh trước, sau đó mới refresh nút gốc mới của cây con.

### 11.3. Khôi phục cân bằng

~~~python
    def _rebalance(self, node):
        self._refresh(node)
        balance = self._balance_factor(node)

        if balance > 1:
            if self._balance_factor(node.left) < 0:
                node.left = self._rotate_left(node.left)
            return self._rotate_right(node)

        if balance < -1:
            if self._balance_factor(node.right) > 0:
                node.right = self._rotate_right(node.right)
            return self._rotate_left(node)

        return node
~~~

Hai trường hợp quay kép:

- Left-Right: cây con trái nghiêng phải; quay trái tại con trái rồi quay phải tại nút hiện tại.
- Right-Left: cây con phải nghiêng trái; quay phải tại con phải rồi quay trái tại nút hiện tại.

Mọi phép quay đều dùng các hàm đã refresh metadata.

## 12. Chèn khóa và cập nhật kích thước

Hàm insert đệ quy trả về gốc cây con mới sau khi chèn và một cờ cho biết có tạo nút mới hay không.

~~~python
    def _insert(self, node, key, value):
        if node is None:
            return Node(key, value), True

        if key < node.key:
            node.left, inserted = self._insert(node.left, key, value)
        elif node.key < key:
            node.right, inserted = self._insert(node.right, key, value)
        else:
            node.value = value
            return node, False

        if not inserted:
            return node, False
        return self._rebalance(node), True

    def insert(self, key, value):
        if key is None:
            raise ValueError("None không được dùng làm key")
        self.root, inserted = self._insert(self.root, key, value)
        return inserted
~~~

Khi key trùng, hàm trả ngay mà không đổi subtree_size. Khi tạo nút mới, mỗi tổ tiên trên đường đi được refresh và có thể quay để khôi phục AVL.

### 12.1. Tìm kiếm thông thường

~~~python
    def search(self, key):
        if key is None:
            raise ValueError("None không được dùng làm key")

        current = self.root
        while current is not None:
            if key < current.key:
                current = current.left
            elif current.key < key:
                current = current.right
            else:
                return True, current.value
        return False, None
~~~

Search trả cặp (found, value), nên value bằng None vẫn không nhầm với trường hợp không tìm thấy.

## 13. Chọn phần tử theo chỉ số

~~~python
    def select(self, k):
        if type(k) is not int or not 0 <= k < self._size(self.root):
            raise IndexError("k nằm ngoài phạm vi")

        current = self.root
        while current is not None:
            left_size = self._size(current.left)

            if k < left_size:
                current = current.left
            elif k == left_size:
                return current.key, current.value
            else:
                k -= left_size + 1
                current = current.right

        raise AssertionError("subtree_size không nhất quán")
~~~

Kiểm tra phạm vi ban đầu dùng size ở gốc. Mỗi vòng lặp chỉ đi xuống một nhánh; không cần tạo mảng inorder hoặc duyệt các nút đã đứng trước.

## 14. Tính rank và đếm phần tử trong khoảng

### 14.1. Rank nghiêm ngặt

~~~python
    def rank(self, key):
        if key is None:
            raise ValueError("None không được dùng làm key")

        result = 0
        current = self.root

        while current is not None:
            left_size = self._size(current.left)
            if key < current.key:
                current = current.left
            elif current.key < key:
                result += left_size + 1
                current = current.right
            else:
                return result + left_size

        return result
~~~

Khi đi sang phải, cây con trái và nút hiện tại đều nhỏ hơn key nên được cộng vào kết quả. Khi gặp key tương đương, chỉ cộng thêm cây con trái.

### 14.2. Rank không vượt quá key

Đôi khi ứng dụng cần đếm số khóa nhỏ hơn hoặc bằng key. Ta định nghĩa rank_le:

~~~python
    def rank_le(self, key):
        if key is None:
            raise ValueError("None không được dùng làm key")

        result = 0
        current = self.root
        while current is not None:
            if key < current.key:
                current = current.left
            else:
                result += self._size(current.left) + 1
                current = current.right
        return result
~~~

### 14.3. Đếm khóa trong đoạn đóng [low, high]

Với khóa duy nhất:

\[
count([low,high])=rank\_le(high)-rank(low).
\]

~~~python
    def count_range(self, low, high):
        if low is None or high is None:
            raise ValueError("None không được dùng làm key")
        if high < low:
            return 0
        return self.rank_le(high) - self.rank(low)
~~~

Ví dụ các khóa 5, 10, 15, 20, 25, 30, 35:

- rank(15) = 2.
- rank_le(30) = 6.
- count_range(15, 30) = 6 − 2 = 4.

Các khóa trong đoạn là 15, 20, 25, 30.

## 15. Xóa nút và lấy successor

Để xóa nút có hai con, ta lấy nút nhỏ nhất ở cây con phải. Hàm pop_min trả về cây con sau khi bỏ nút nhỏ nhất và chính nút nhỏ nhất đó.

~~~python
    def _pop_min(self, node):
        if node.left is None:
            return node.right, node

        node.left, minimum = self._pop_min(node.left)
        return self._rebalance(node), minimum
~~~

Các tổ tiên của nút nhỏ nhất được refresh và cân bằng lại khi đệ quy quay lui.

### 15.1. Xóa theo khóa

~~~python
    def _delete(self, node, key):
        if node is None:
            return None, False

        if key < node.key:
            node.left, deleted = self._delete(node.left, key)
        elif node.key < key:
            node.right, deleted = self._delete(node.right, key)
        else:
            if node.left is None:
                return node.right, True
            if node.right is None:
                return node.left, True

            new_right, successor = self._pop_min(node.right)
            successor.left = node.left
            successor.right = new_right
            node = successor
            deleted = True

        if not deleted:
            return node, False
        return self._rebalance(node), True

    def delete(self, key):
        if key is None:
            raise ValueError("None không được dùng làm key")
        self.root, deleted = self._delete(self.root, key)
        return deleted
~~~

Khi nút có hai con, successor được tháo khỏi cây con phải trước. Sau đó nó nhận cây con trái cũ và cây con phải đã cập nhật. Hàm rebalance tính lại cả height lẫn subtree_size tại vị trí mới.

Nếu khóa không tồn tại, deleted là False và các nút trên đường tìm kiếm được trả về nguyên trạng.

## 16. Duyệt inorder và kích thước cây

~~~python
    def items(self):
        stack = []
        current = self.root

        while stack or current is not None:
            while current is not None:
                stack.append(current)
                current = current.left

            current = stack.pop()
            yield current.key, current.value
            current = current.right

    def __len__(self):
        return self._size(self.root)
~~~

Duyệt inorder trả về các cặp key/value theo thứ tự tăng dần. Nó tốn O(n) thời gian; len dùng metadata tại gốc nên tốn O(1).

## 17. Ví dụ sử dụng đầy đủ

Các đoạn phương thức ở mục 11–16 nằm trong cùng class OrderStatisticTree. Sau khi ghép thành một lớp, có thể sử dụng:

~~~python
tree = OrderStatisticTree()
for key in [20, 10, 30, 5, 15, 25, 35]:
    tree.insert(key, str(key))

assert len(tree) == 7
assert tree.select(0) == (5, "5")
assert tree.select(3) == (20, "20")
assert tree.select(6) == (35, "35")

assert tree.rank(5) == 0
assert tree.rank(20) == 3
assert tree.rank(22) == 4
assert tree.rank(40) == 7
assert tree.rank_le(30) == 6
assert tree.count_range(15, 30) == 4

# Khóa trùng chỉ cập nhật value, không tăng size.
assert tree.insert(20, "twenty") is False
assert len(tree) == 7
assert tree.select(3) == (20, "twenty")

assert tree.delete(20) is True
assert len(tree) == 6
assert tree.delete(999) is False
assert [key for key, _value in tree.items()] == [5, 10, 15, 25, 30, 35]
~~~

Sau khi xóa 20, thứ tự các khóa còn lại không đổi và rank/select phải phản ánh kích thước mới.

## 18. Kiểm tra bất biến của cây

Một cây có thể duyệt inorder đúng nhưng metadata vẫn sai. Vì vậy, test cần kiểm tra riêng:

1. Thứ tự BST: mọi khóa trái nhỏ hơn nút, mọi khóa phải lớn hơn nút.
2. AVL: chênh lệch chiều cao hai cây con không vượt 1.
3. Height: bằng 1 + max(height trái, height phải).
4. Subtree size: bằng 1 + size trái + size phải.
5. Kích thước tại gốc bằng số nút thật sự.

Thêm phương thức validate sau vào class OrderStatisticTree:

~~~python
    def validate(self):
        def inspect(node):
            if node is None:
                return 0, 0, None, None

            left_height, left_size, left_min, left_max = inspect(node.left)
            right_height, right_size, right_min, right_max = inspect(node.right)

            if left_max is not None and not left_max < node.key:
                raise AssertionError("vi phạm thứ tự BST ở cây con trái")
            if right_min is not None and not node.key < right_min:
                raise AssertionError("vi phạm thứ tự BST ở cây con phải")

            expected_height = 1 + max(left_height, right_height)
            expected_size = 1 + left_size + right_size

            if node.height != expected_height:
                raise AssertionError("height metadata không đúng")
            if node.subtree_size != expected_size:
                raise AssertionError("subtree_size metadata không đúng")
            if abs(left_height - right_height) > 1:
                raise AssertionError("AVL balance factor vượt giới hạn")

            minimum = left_min if left_min is not None else node.key
            maximum = right_max if right_max is not None else node.key
            return expected_height, expected_size, minimum, maximum

        _height, actual_size, _minimum, _maximum = inspect(self.root)
        if actual_size != len(self):
            raise AssertionError("size tại gốc không khớp")
        return True
~~~

Hàm inspect duyệt mỗi nút một lần, nên validate tốn O(n) thời gian và O(log n) ngăn xếp đệ quy khi cây là AVL. Chỉ dùng nó trong test/debug, không gọi sau mọi truy vấn thông thường.

### 18.1. Kiểm thử sau từng cập nhật

~~~python
tree = OrderStatisticTree()
for key in [30, 20, 10, 40, 50, 25, 35, 5]:
    tree.insert(key, key)
    assert tree.validate()

for key in [30, 5, 40, 999, 20]:
    tree.delete(key)
    assert tree.validate()
~~~

Việc kiểm tra sau từng thao tác giúp khoanh vùng chính xác lần cập nhật đầu tiên làm sai height, subtree_size hoặc liên kết AVL.

## 19. Phân tích độ phức tạp

Gọi n là số khóa phân biệt đang lưu và h là chiều cao cây.

Với BST bất kỳ:

- Search: O(h).
- Insert: O(h).
- Delete: O(h).
- Rank: O(h).
- Select: O(h).

Nếu cây cân bằng AVL thì h = O(log n). Do đó:

| Thao tác | AVL order-statistic tree | BST không cân bằng |
| --- | --- | --- |
| Search | O(log n) worst-case | O(h), có thể O(n) |
| Insert | O(log n) worst-case | O(h), có thể O(n) |
| Delete | O(log n) worst-case | O(h), có thể O(n) |
| Select(k) | O(log n) worst-case | O(h), có thể O(n) |
| Rank(key) | O(log n) worst-case | O(h), có thể O(n) |
| Rank_le(key) | O(log n) worst-case | O(h), có thể O(n) |
| Count range | O(log n) worst-case | O(h), có thể O(n) |
| Min/Max | O(log n) | O(h), có thể O(n) |
| Duyệt inorder | O(n) | O(n) |
| Lấy size toàn cây | O(1) | O(1) nếu có metadata ở gốc |

Mỗi lần refresh hoặc quay AVL tốn O(1). Một thao tác insert/delete chỉ đi qua O(log n) nút và thực hiện số phép quay hằng số tại mỗi mức, nên tổng thời gian vẫn O(log n).

### 19.1. Bộ nhớ

- Mỗi nút lưu thêm một số nguyên subtree_size.
- Cây AVL lưu thêm height.
- Tổng số nút là n, nên bộ nhớ cấu trúc là O(n).
- Ngăn xếp đệ quy của insert/delete/validate có chiều sâu O(log n) khi AVL invariant được giữ.

Metadata subtree_size chỉ thêm O(1) trường cho mỗi nút; nó không làm tăng bậc bộ nhớ tiệm cận.

### 19.2. So sánh với duyệt inorder

Nếu không lưu subtree_size:

- Select(k) thường cần O(n) trong trường hợp xấu nhất nếu duyệt inorder.
- Rank(key) cần tìm vị trí bằng cách duyệt hoặc đếm nhiều nút, cũng có thể O(n).

Với subtree_size, mỗi quyết định chỉ cần đọc kích thước cây con trái và đi một nhánh. Cây cân bằng làm số quyết định là O(log n).

## 20. Vì sao augmentation vẫn đúng sau rotation?

Phép quay AVL giữ nguyên thứ tự inorder. Ví dụ quay phải:

~~~text
Trước:                 Sau:
       y                   x
      / \                 / \
     x   C               A   y
    / \                     / \
   A   B                   B   C
~~~

Tập khóa và thứ tự inorder không đổi. Tuy nhiên, tập nút thuộc cây con gốc x và y thay đổi:

- Trước quay, y bao phủ A, x, B và C.
- Sau quay, x bao phủ cùng toàn bộ tập nút đó.
- Nút y sau quay chỉ bao phủ B và C.

Do đó, size của y phải được tính lại trước; sau đó size của x được tính từ size mới của y và A.

Một phép quay đúng về con trỏ nhưng sai về metadata sẽ làm rank/select hỏng. Đây là lý do hàm rotate luôn gọi refresh theo thứ tự từ dưới lên.

## 21. Mở rộng: lưu số lần xuất hiện thay vì chỉ khóa phân biệt

Cài đặt chính dùng ordered map: mỗi key có tối đa một nút. Nếu bài toán cần multiset, một nút có thể lưu thêm count là số lần key xuất hiện.

Khi đó metadata cần đếm **tổng số phần tử**, không chỉ số nút:

\[
weight(x)=weight(x.left)+count(x)+weight(x.right).
\]

select(k) so sánh k với weight của cây con trái:

- Nếu k nhỏ hơn left_weight, đi trái.
- Nếu k nằm trong đoạn từ left_weight đến left_weight + count(x) − 1, trả key hiện tại.
- Nếu lớn hơn, đi phải với k mới trừ left_weight và count(x).

rank(key) cộng left_weight khi đi sang phải. Chèn key trùng tăng count; xóa một lần xuất hiện giảm count, chỉ xóa nút khi count về 0.

Không được dùng subtree_size = số nút khi select cần tính theo số lần xuất hiện. Hãy đặt tên metadata rõ ràng như subtree_count hoặc subtree_weight để tránh nhầm.

## 22. Ứng dụng thực tế

### 22.1. Bảng xếp hạng

Lưu điểm làm key hoặc lưu khóa kết hợp (score, user_id). Rank cho biết vị trí của một người trong thứ tự điểm; select(k) lấy người ở vị trí k.

Nếu điểm có thể trùng, khóa kết hợp tạo thứ tự xác định. Nếu muốn nhiều người cùng hạng, cần quy tắc rank theo nhóm điểm thay vì chỉ rank theo khóa duy nhất.

### 22.2. Thống kê phần tử trung vị

Với n phần tử và chỉ số zero-based:

- Nếu n lẻ, trung vị là select(n // 2).
- Nếu n chẵn, hai phần tử giữa là select(n // 2 − 1) và select(n // 2).

Nếu dữ liệu thay đổi liên tục, cây cân bằng có subtree_size hỗ trợ tìm trung vị trong O(log n) sau mỗi lần cập nhật.

### 22.3. Đếm phần tử trong khoảng

Để đếm số khóa trong [low, high], dùng:

\[
rank\_le(high)-rank(low).
\]

Điều này hữu ích cho thống kê số giao dịch trong khoảng giá, số sự kiện trong khoảng timestamp hoặc số phiên bản trong một dải ID.

### 22.4. Cấp phát theo thứ tự

Một hệ thống có thể cần chọn phần tử trống thứ k hoặc chọn tác vụ ở vị trí k trong một hàng đợi ưu tiên có thứ tự. Khi mỗi nút lưu số lượng phần tử trong cây con, truy vấn theo thứ tự không cần quét tất cả phần tử trước đó.

## 23. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Không cập nhật subtree_size sau insert | Rank/select tính sai | Refresh mọi tổ tiên trên đường đi |
| Không cập nhật sau delete | Kích thước cây con bị dư | Refresh khi quay lui sau xóa |
| Quay cây nhưng giữ metadata cũ | Nút có size sai dù thứ tự BST đúng | Refresh nút dưới trước, nút trên sau |
| Dùng size cây trái sau rotation trước khi refresh | Select đi nhầm nhánh | Cập nhật metadata theo thứ tự phụ thuộc |
| Select dùng chỉ số one-based nhưng API zero-based | Trả sai phần tử | Ghi rõ hợp đồng chỉ số |
| Rank đếm cả key bằng key truy vấn | Sai định nghĩa rank nghiêm ngặt | Chỉ cộng left_size khi gặp key tương đương |
| Rank khóa thiếu trả lỗi | Không lấy được insertion position | Trả số khóa nhỏ hơn dù key không tồn tại |
| BST không cân bằng nhưng quảng bá O(log n) | Hiểu sai bảo đảm hiệu năng | Phân biệt O(h) và AVL O(log n) |
| Duplicate làm tăng size dù chỉ update value | Metadata không khớp số khóa | Chọn rõ set/map/multiset |
| Multiset chỉ đếm số nút | Select sai khi có khóa lặp | Dùng count và subtree weight |
| Xóa nút hai con không cập nhật successor | Sai kích thước cây con | Lấy successor, gắn hai nhánh mới rồi refresh |
| Dùng value để quyết định thứ tự | Thứ tự không ổn định | So sánh key theo comparator |

## 24. Mini project: bảng xếp hạng động

**Bối cảnh:** Một nền tảng học tập lưu điểm của học viên. Hệ thống cần cập nhật điểm, tìm học viên đứng ở vị trí k, xác định thứ hạng của một học viên và đếm số học viên có điểm trong một khoảng.

### 24.1. Yêu cầu

- Mỗi học viên có ID duy nhất.
- Khóa sắp xếp là (score, student_id), tạo thứ tự xác định khi điểm bằng nhau.
- Value lưu tên học viên và thông tin phụ.
- Insert/update điểm của một học viên.
- Delete học viên khi rời hệ thống.
- Select lấy học viên ở vị trí zero-based.
- Rank trả số khóa đứng trước một khóa.
- Count range đếm học viên trong một khoảng khóa.

### 24.2. Bất biến

- Mỗi khóa kết hợp (score, student_id) chỉ có một nút.
- Mỗi nút có subtree_size đúng bằng 1 + size trái + size phải.
- Mọi nút giữ AVL balance factor trong [-1, 1].
- Update điểm phải xóa khóa cũ và chèn khóa mới.
- Select/rank luôn dùng cùng comparator của khóa kết hợp.

### 24.3. Dữ liệu thử

~~~python
ranking = OrderStatisticTree()
ranking.insert((920, "s-02"), {"name": "Binh"})
ranking.insert((870, "s-01"), {"name": "An"})
ranking.insert((920, "s-03"), {"name": "Chi"})
ranking.insert((990, "s-04"), {"name": "Dung"})

assert len(ranking) == 4
assert ranking.select(0)[0] == (870, "s-01")
assert ranking.select(3)[0] == (990, "s-04")
assert ranking.rank((920, "s-03")) == 2
assert ranking.count_range((900, ""), (950, "zz")) == 2
assert ranking.validate()
~~~

Khi điểm của học viên thay đổi, cần xóa khóa cũ trước khi chèn khóa mới để không để lại một bản ghi xếp hạng lỗi thời.

### 24.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi rank/select đúng cả lúc điểm trùng, update không tạo bản ghi trùng, delete cập nhật size, validator luôn pass và các thao tác có chi phí O(log n) worst-case nhờ AVL.

## 25. Bài tập tự luyện và gợi ý

### Bài 1 — Công thức subtree_size

Một nút có cây con trái 4 nút và cây con phải 6 nút. subtree_size của nút là bao nhiêu?

**Gợi ý:** 1 + 4 + 6 = 11.

### Bài 2 — Kích thước cây rỗng

Theo quy ước của bài, size của cây rỗng là bao nhiêu?

**Gợi ý:** 0.

### Bài 3 — Select chỉ số 0

Trong cây có các khóa 5, 10, 15, select(0) trả khóa nào?

**Gợi ý:** 5, khóa nhỏ nhất.

### Bài 4 — Select tại gốc

Nếu cây con trái của gốc có 3 nút, gốc nằm ở chỉ số zero-based nào trong inorder của cây con đó?

**Gợi ý:** Chỉ số 3.

### Bài 5 — Đi sang phải

Tại nút x, left_size = 4 và k = 6. Nếu không chọn x, chỉ số mới khi đi sang phải là bao nhiêu?

**Gợi ý:** 6 − 4 − 1 = 1.

### Bài 6 — Rank nghiêm ngặt

Có 4 khóa nhỏ hơn key. rank(key) bằng bao nhiêu?

**Gợi ý:** 4.

### Bài 7 — Rank khóa thiếu

Các khóa là 5, 10, 20. rank(15) trả gì?

**Gợi ý:** 2, vì có hai khóa nhỏ hơn 15; đó cũng là vị trí chèn.

### Bài 8 — Rank bằng khóa

Vì sao khi tìm thấy key tại nút x, rank cộng size(x.left) thay vì size(x.left) + 1?

**Gợi ý:** Rank đếm khóa nhỏ hơn nghiêm ngặt, không tính chính key.

### Bài 9 — Rank_le

Khác biệt giữa rank(key) và rank_le(key) là gì?

**Gợi ý:** rank đếm khóa nhỏ hơn; rank_le đếm khóa nhỏ hơn hoặc bằng.

### Bài 10 — Count range

Nếu rank(15) = 2 và rank_le(30) = 6, có bao nhiêu khóa trong đoạn [15,30]?

**Gợi ý:** 6 − 2 = 4.

### Bài 11 — Duplicate update

Trong ordered map của bài, insert một key đã có làm subtree_size thay đổi không?

**Gợi ý:** Không; chỉ value được cập nhật.

### Bài 12 — Cập nhật khi chèn

Sau khi thêm một lá mới, những nút nào cần refresh?

**Gợi ý:** Các tổ tiên trên đường từ vị trí chèn về gốc, cùng các nút tham gia rotation.

### Bài 13 — Cập nhật khi quay phải

Sau quay phải tại y, nên refresh nút nào trước?

**Gợi ý:** Refresh y (nút ở dưới) trước, rồi refresh x (gốc mới).

### Bài 14 — Xóa hai con

Successor của một nút là gì?

**Gợi ý:** Nút có khóa nhỏ nhất trong cây con phải.

### Bài 15 — BST không cân bằng

Nếu BST có chiều cao h, rank/select tốn bao nhiêu?

**Gợi ý:** O(h), có thể O(n).

### Bài 16 — AVL

Vì sao AVL giúp rank/select có O(log n) worst-case?

**Gợi ý:** AVL giữ chiều cao cây O(log n), mỗi truy vấn chỉ đi một đường từ gốc xuống.

### Bài 17 — Metadata

Một phép quay không cập nhật subtree_size có thể làm sai thao tác nào?

**Gợi ý:** Rank, select và count_range.

### Bài 18 — Multiset

Nếu key xuất hiện 5 lần trong multiset, metadata cần đếm gì?

**Gợi ý:** Tổng số lần xuất hiện trong cây con, không chỉ số nút phân biệt.

### Bài 19 — Trung vị

Một tập có 9 phần tử, chỉ số zero-based của trung vị là bao nhiêu?

**Gợi ý:** 9 // 2 = 4; lấy select(4).

### Bài 20 — Kiểm thử

Sau insert/delete, cần xác minh những bất biến nào ngoài thứ tự BST?

**Gợi ý:** AVL balance, height metadata, subtree_size metadata và size tại gốc.

## 26. Checklist và tổng kết

Trước khi hoàn thiện order-statistic tree, hãy kiểm:

1. **Cấu trúc:** cây nền có giữ đúng thứ tự BST?
2. **Cân bằng:** AVL có giữ balance factor trong [-1, 1]?
3. **Kích thước:** mỗi nút có size = 1 + size trái + size phải?
4. **Cây rỗng:** size và height có quy ước nhất quán?
5. **Refresh:** height và subtree_size được cập nhật cùng nhau?
6. **Rotation:** nút dưới được refresh trước nút trên?
7. **Insert:** duplicate update có giữ nguyên size?
8. **Delete:** successor có được lấy khỏi cây con phải và gắn đúng hai nhánh?
9. **Select:** chỉ số có zero-based và được kiểm tra phạm vi?
10. **Rank:** đếm khóa nhỏ hơn nghiêm ngặt?
11. **Rank_le:** đếm khóa nhỏ hơn hoặc bằng?
12. **Range:** count dùng rank_le(high) − rank(low)?
13. **Duplicate:** set/map/multiset có hợp đồng rõ?
14. **Complexity:** phân biệt BST O(h) với AVL O(log n)?
15. **Test:** có kiểm tra metadata sau từng insert/delete/rotation?

### Những điểm cần nhớ

- Order-statistic tree là cây tìm kiếm được tăng cường bằng kích thước cây con.
- subtree_size(x) = 1 + subtree_size(left) + subtree_size(right).
- Select so sánh k với size của cây con trái để chọn đúng nhánh.
- Rank cộng size(left) + 1 khi đi sang phải; khi gặp key, cộng size(left).
- Rank của khóa không tồn tại vẫn cho biết vị trí chèn.
- Insert, delete và rotation đều phải duy trì subtree_size.
- Với AVL, rank/select/insert/delete đều O(log n) worst-case.
- Với BST không cân bằng, các thao tác chỉ có O(h) và có thể suy biến thành O(n).
- Multiset cần subtree weight tính theo số lần xuất hiện, không chỉ số nút.

**Kết luận:** Kích thước cây con là một augmentation nhỏ nhưng mạnh. Mỗi nút lưu số lượng phần tử trong cây con, cho phép cây trả lời rank và select bằng cách đi theo một đường từ gốc xuống. Khi kết hợp với AVL, các truy vấn thống kê thứ tự và thao tác cập nhật có O(log n) worst-case. Điều quan trọng nhất là duy trì subtree_size sau mọi thay đổi liên kết, đặc biệt trong các phép quay và khi xóa nút có hai con.

