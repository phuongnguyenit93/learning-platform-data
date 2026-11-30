# Cây tìm kiếm có tổng, cực trị hoặc dữ liệu tổng hợp của cây con

Một cây tìm kiếm nhị phân thường lưu khóa tại từng nút và dùng thứ tự BST để tìm, chèn hoặc xóa. Ta có thể làm cho cây trả lời thêm nhiều câu hỏi bằng cách lưu **thông tin tổng hợp của toàn bộ cây con** tại mỗi nút. Ví dụ, mỗi nút có thể lưu số phần tử, tổng giá trị, giá trị nhỏ nhất/lớn nhất, hoặc độ dài của miền khóa mà cây con bao phủ.

Cách mở rộng này gọi là **cây tìm kiếm tăng cường** (*augmented search tree*). Ý tưởng cốt lõi là metadata của một nút được tính từ metadata của hai cây con và dữ liệu tại chính nút đó. Mỗi khi cấu trúc thay đổi, ta tính lại metadata ở những nút bị ảnh hưởng. Với cây cân bằng như AVL hoặc Red-Black Tree, việc duy trì metadata thường chỉ tốn O(1) tại mỗi nút trên đường cập nhật, nên các thao tác vẫn giữ O(log n).

Bài thuộc chương **Cây tăng cường** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này trình bày nguyên tắc augmentation, cách duy trì sum/min/max/size, ảnh hưởng của phép quay AVL, truy vấn rank/kth và aggregate trên đoạn khóa, cùng một cài đặt Python có validator.

## 1. Cây tìm kiếm tăng cường là gì?

Một cây tìm kiếm tăng cường giữ bất biến tìm kiếm của cây nền và bổ sung metadata tại mỗi nút.

Với một nút x:

- **key**: khóa dùng để định vị nút trong thứ tự BST.
- **value**: dữ liệu gắn với khóa.
- **left**, **right**: cây con trái và phải.
- **metadata**: thông tin được tính từ nút x và hai cây con.

Ví dụ, nếu mỗi nút lưu tổng value trong cây con:

~~~text
                 key=8, value=80
                 sum=380
                 /          \
        key=3, value=30    key=12, value=120
             sum=90             sum=290
            /    \              /     \
       key=1    key=5       key=10   key=14
       sum=10   sum=50      sum=100  sum=140
~~~

Tổng tại nút 8 bằng tổng của value tại nút đó cộng tổng hai cây con. Nhờ vậy, khi một truy vấn cần toàn bộ cây con, ta đọc metadata trong O(1) thay vì duyệt từng nút.

### 1.1. Metadata khác với khóa tìm kiếm

Key quyết định vị trí của nút trong BST. Metadata mô tả tập phần tử nằm trong cây con.

Ví dụ:
- key có thể là mã sản phẩm.
- value có thể là doanh thu của sản phẩm.
- size là số sản phẩm trong cây con.
- total là tổng doanh thu.
- min_value/max_value là doanh thu nhỏ nhất/lớn nhất trong cây con.

Không được dùng total để quyết định đi trái hay phải trong thao tác tìm kiếm theo key. Metadata hỗ trợ truy vấn bổ sung, còn BST ordering vẫn dựa trên key.

## 2. Công thức tổng quát để duy trì metadata

Gọi A(x) là metadata của cây con gốc tại x. Ta muốn có công thức:

\[
A(x)=F(A(x.left), contribution(x), A(x.right)).
\]

Trong nhiều trường hợp, F được tạo bằng phép combine kết hợp (associative). Ví dụ với tổng:

\[
sum(x)=sum(x.left)+value(x)+sum(x.right).
\]

Với kích thước:

\[
size(x)=size(x.left)+1+size(x.right).
\]

Với min/max:

\[
min(x)=min(min(x.left),value(x),min(x.right)).
\]

\[
max(x)=max(max(x.left),value(x),max(x.right)).
\]

Ta dùng các giá trị đồng nhất cho cây rỗng:
- size(empty) = 0.
- sum(empty) = 0.
- min(empty) = +∞.
- max(empty) = -∞.

Trong code thực tế, có thể biểu diễn min/max rỗng bằng None thay vì số vô cực để hỗ trợ nhiều kiểu value.

### 2.1. Vì sao phép combine kết hợp hữu ích?

Phép combine kết hợp nghĩa là:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Tổng, min, max, gcd, xor và phép nối chuỗi đều có tính kết hợp (với kiểu dữ liệu và phép toán tương ứng). Khi cây thay đổi hình dạng do quay hoặc tái cấu trúc, thứ tự inorder vẫn giữ nguyên; ta có thể tính lại summary từ trái sang phải mà không phụ thuộc cách nhóm các phần tử.

Nếu aggregate là một tuple, combine được áp dụng cho từng trường:
- count: cộng.
- sum: cộng.
- min_value: lấy min.
- max_value: lấy max.

Mỗi trường cần có quy tắc identity và combine rõ ràng.

### 2.2. Nguyên tắc augmentation

Một metadata hữu ích thường thỏa ba điều:

1. Có thể tính từ metadata của hai cây con và dữ liệu tại nút.
2. Có thể cập nhật trong O(1) sau khi biết metadata của hai con.
3. Trả lời được truy vấn mong muốn hoặc giúp bỏ qua một phần cây.

Nếu tính metadata cần duyệt toàn bộ cây con sau mỗi thay đổi, augmentation có thể làm thao tác cập nhật tăng lên O(n), mất lợi ích của cây cân bằng.

## 3. Các loại metadata thường gặp

| Metadata | Ý nghĩa tại nút | Công thức |
| --- | --- | --- |
| size | Số nút trong cây con | size(L) + 1 + size(R) |
| sum | Tổng value | sum(L) + value + sum(R) |
| min_value | Value nhỏ nhất | min(min(L), value, min(R)) |
| max_value | Value lớn nhất | max(max(L), value, max(R)) |
| min_key | Khóa nhỏ nhất trong cây con | min_key(L), nếu L tồn tại; ngược lại key |
| max_key | Khóa lớn nhất trong cây con | max_key(R), nếu R tồn tại; ngược lại key |
| height | Chiều cao cây con | 1 + max(height(L), height(R)) |
| max_endpoint | Đầu mút phải lớn nhất | max(endpoint, max_endpoint(L), max_endpoint(R)) |

Một cây có thể lưu nhiều metadata cùng lúc. Chi phí pull vẫn O(1) nếu số trường cố định và mỗi phép combine O(1).

### 3.1. Vì sao lưu min_key và max_key?

BST đã có thứ tự khóa nên min_key của cây con là nút trái nhất, max_key là nút phải nhất. Ta có thể tìm hai giá trị này bằng cách đi theo nhánh trái/phải, nhưng nếu truy vấn đoạn thường xuyên, lưu sẵn giúp kiểm tra nhanh miền khóa mà subtree bao phủ.

Với truy vấn khóa nửa mở [low, high):
- Nếu max_key < low hoặc min_key >= high, subtree nằm hoàn toàn ngoài truy vấn.
- Nếu low <= min_key và max_key < high, toàn bộ subtree nằm trong truy vấn; dùng summary của node ngay.
- Nếu chỉ giao một phần, tiếp tục xét hai cây con và nút hiện tại.

Nhờ AVL có chiều cao O(log n), chỉ những subtree đi qua hai biên truy vấn cần mở rộng; các subtree nằm trọn trong đoạn được lấy summary trực tiếp.

## 4. Hàm pull: cập nhật metadata từ hai cây con

Ta thường đóng gói việc tính lại metadata trong hàm pull hoặc update.

Pseudocode:

~~~text
pull(x):
    nếu x rỗng:
        return

    x.size = size(x.left) + 1 + size(x.right)
    x.sum = sum(x.left) + x.value + sum(x.right)
    x.min_value = min(min_value(x.left), x.value, min_value(x.right))
    x.max_value = max(max_value(x.left), x.value, max_value(x.right))
    x.min_key = min_key(x.left) nếu có, nếu không là x.key
    x.max_key = max_key(x.right) nếu có, nếu không là x.key
    x.height = 1 + max(height(x.left), height(x.right))
~~~

Pull chỉ cần đọc metadata của hai con và value/key của nút hiện tại. Vì thế chi phí O(1).

### 4.1. Khi nào phải gọi pull?

Gọi pull sau khi:
- Chèn một nút mới và đệ quy quay lên.
- Xóa một nút và nối lại cây con.
- Thay đổi value tại một key.
- Thực hiện phép quay trái/phải.
- Ghép hoặc tách cây trong cấu trúc hỗ trợ các thao tác đó.

Không cần tính lại metadata của mọi nút. Chỉ các nút trên đường cập nhật và các nút tham gia phép quay bị ảnh hưởng.

### 4.2. Thứ tự pull sau phép quay

Với phép quay phải tại y:

~~~text
        y                 x
       / \               / \
      x   C     ->      A   y
     / \                   / \
    A   B                 B   C
~~~

Sau quay:
- Cây con của y đã thay đổi, nên pull(y) trước.
- Sau đó x trở thành gốc mới và có y làm con, nên pull(x).

Nếu pull(x) trước pull(y), size hoặc sum của x sẽ đọc metadata cũ từ y và bị sai.

## 5. Cây nền cần cân bằng

Augmentation không tự làm cây cân bằng. Nếu dùng BST không cân bằng, metadata có thể vẫn chính xác nhưng search/insert/delete vẫn có worst-case O(n).

Các lựa chọn thường gặp:
- **AVL Tree:** duy trì chênh lệch chiều cao hai cây con không quá 1; có worst-case O(log n).
- **Red-Black Tree:** duy trì các quy tắc màu để chiều cao O(log n).
- **Treap:** dùng priority ngẫu nhiên; thao tác có O(log n) kỳ vọng, worst-case O(n).
- **B-tree/B+ tree:** phù hợp lưu trữ ngoài bộ nhớ và hệ thống cơ sở dữ liệu; có thể augment theo nhu cầu.

Bài dùng AVL để minh họa vì chiều cao có bảo đảm worst-case O(log n). Các nguyên tắc pull và metadata cũng áp dụng cho Red-Black Tree hoặc treap nếu gọi cập nhật đúng sau tái cấu trúc.

## 6. Phép quay AVL phải bảo toàn cả hai loại bất biến

AVL có hai nhóm bất biến:
1. BST ordering theo key.
2. Balance factor của mỗi nút nằm trong {-1,0,1}.

Khi thêm metadata, ta còn phải bảo toàn:
3. Metadata ở mỗi nút đúng với cây con hiện tại.

Phép quay giữ nguyên thứ tự inorder nên BST ordering được bảo toàn. Tuy nhiên, hình dạng và cây con của các nút thay đổi; metadata phải được tính lại theo thứ tự từ dưới lên.

### 6.1. Quay trái

~~~text
    x                    y
   / \                  / \
  A   y       ->       x   C
     / \              / \
    B   C            A   B
~~~

Các bước:
1. y = x.right.
2. Lấy B = y.left.
3. Gắn y.left = x.
4. Gắn x.right = B.
5. Pull(x).
6. Pull(y).
7. Trả y làm root mới của subtree.

### 6.2. Quay phải

~~~text
        y                x
       / \              / \
      x   C    ->      A   y
     / \                  / \
    A   B                B   C
~~~

Thực hiện đối xứng và vẫn pull nút bị đẩy xuống trước, root mới sau.

### 6.3. Các trường hợp cân bằng

AVL có bốn dạng mất cân bằng sau insert/delete:
- LL: quay phải.
- RR: quay trái.
- LR: quay trái ở con trái, sau đó quay phải.
- RL: quay phải ở con phải, sau đó quay trái.

Vì mỗi phép quay đơn đều pull hai nút liên quan, phép quay kép chỉ cần gọi các phép quay đơn theo đúng thứ tự. Các metadata sẽ được cập nhật tại mỗi bước.

## 7. Cài đặt Python: AVL tăng cường

Ví dụ dưới đây lưu:
- size: số nút.
- total: tổng value.
- min_value và max_value: cực trị của value.
- min_key và max_key: biên khóa của subtree.
- height: chiều cao để cân bằng AVL.

Mỗi key là duy nhất; insert key đã có sẽ cập nhật value. Key và value trong ví dụ là số để phép so sánh và phép cộng có nghĩa.

~~~python
class Node:
    __slots__ = (
        "key", "value", "left", "right", "height",
        "size", "total", "min_value", "max_value",
        "min_key", "max_key",
    )

    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1
        self.size = 1
        self.total = value
        self.min_value = value
        self.max_value = value
        self.min_key = key
        self.max_key = key


class AugmentedAVL:
    def __init__(self):
        self.root = None

    @staticmethod
    def _height(node):
        return 0 if node is None else node.height

    @staticmethod
    def _size(node):
        return 0 if node is None else node.size

    @staticmethod
    def _total(node):
        return 0 if node is None else node.total

    @staticmethod
    def _balance(node):
        if node is None:
            return 0
        return (
            AugmentedAVL._height(node.left)
            - AugmentedAVL._height(node.right)
        )

    @classmethod
    def _pull(cls, node):
        if node is None:
            return

        left = node.left
        right = node.right

        node.height = 1 + max(
            cls._height(left),
            cls._height(right),
        )
        node.size = 1 + cls._size(left) + cls._size(right)
        node.total = (
            node.value + cls._total(left) + cls._total(right)
        )

        node.min_value = node.value
        node.max_value = node.value

        if left is not None:
            node.min_value = min(node.min_value, left.min_value)
            node.max_value = max(node.max_value, left.max_value)

        if right is not None:
            node.min_value = min(node.min_value, right.min_value)
            node.max_value = max(node.max_value, right.max_value)

        node.min_key = (
            left.min_key if left is not None else node.key
        )
        node.max_key = (
            right.max_key if right is not None else node.key
        )

    @classmethod
    def _rotate_right(cls, y):
        x = y.left
        middle = x.right

        x.right = y
        y.left = middle

        # Nút bị đẩy xuống được cập nhật trước.
        cls._pull(y)
        cls._pull(x)
        return x

    @classmethod
    def _rotate_left(cls, x):
        y = x.right
        middle = y.left

        y.left = x
        x.right = middle

        cls._pull(x)
        cls._pull(y)
        return y

    @classmethod
    def _rebalance(cls, node):
        if node is None:
            return None

        cls._pull(node)
        balance = cls._balance(node)

        # Left-heavy.
        if balance > 1:
            if cls._balance(node.left) < 0:
                node.left = cls._rotate_left(node.left)
            return cls._rotate_right(node)

        # Right-heavy.
        if balance < -1:
            if cls._balance(node.right) > 0:
                node.right = cls._rotate_right(node.right)
            return cls._rotate_left(node)

        return node

    def _insert(self, node, key, value):
        if node is None:
            return Node(key, value)

        if key < node.key:
            node.left = self._insert(node.left, key, value)
        elif key > node.key:
            node.right = self._insert(node.right, key, value)
        else:
            # Chính sách: key trùng thì cập nhật value.
            node.value = value

        return self._rebalance(node)

    def insert(self, key, value):
        self.root = self._insert(self.root, key, value)

    @staticmethod
    def _minimum_node(node):
        while node.left is not None:
            node = node.left
        return node

    def _delete(self, node, key):
        if node is None:
            return None, False

        if key < node.key:
            node.left, removed = self._delete(node.left, key)
        elif key > node.key:
            node.right, removed = self._delete(node.right, key)
        else:
            removed = True

            if node.left is None:
                return node.right, True
            if node.right is None:
                return node.left, True

            # Thay bằng inorder successor rồi xóa successor ở bên phải.
            successor = self._minimum_node(node.right)
            node.key = successor.key
            node.value = successor.value
            node.right, _ = self._delete(
                node.right, successor.key
            )

        if not removed:
            return node, False

        return self._rebalance(node), True

    def delete(self, key):
        self.root, removed = self._delete(self.root, key)
        return removed

    def get(self, key):
        node = self.root

        while node is not None:
            if key == node.key:
                return node.value
            if key < node.key:
                node = node.left
            else:
                node = node.right

        raise KeyError(key)

    def rank(self, key):
        # Số key nhỏ hơn key.
        result = 0
        node = self.root

        while node is not None:
            if key <= node.key:
                node = node.left
            else:
                result += 1 + self._size(node.left)
                node = node.right

        return result

    def kth(self, index):
        # Phần tử có thứ hạng index, đánh số từ 0.
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("index phải là số nguyên")

        if not 0 <= index < self._size(self.root):
            raise IndexError("thứ hạng nằm ngoài cây")

        node = self.root
        k = index

        while node is not None:
            left_size = self._size(node.left)

            if k < left_size:
                node = node.left
            elif k == left_size:
                return node.key, node.value
            else:
                k -= left_size + 1
                node = node.right

        raise AssertionError("metadata size không nhất quán")

    @staticmethod
    def _empty_summary():
        return (0, 0, None, None)

    @staticmethod
    def _combine_summary(a, b):
        if a[0] == 0:
            return b
        if b[0] == 0:
            return a

        return (
            a[0] + b[0],
            a[1] + b[1],
            min(a[2], b[2]),
            max(a[3], b[3]),
        )

    @classmethod
    def _node_summary(cls, node):
        return (
            node.size,
            node.total,
            node.min_value,
            node.max_value,
        )

    @classmethod
    def _range_summary(cls, node, low, high):
        if node is None:
            return cls._empty_summary()

        # Subtree nằm hoàn toàn ngoài [low, high).
        if node.max_key < low or node.min_key >= high:
            return cls._empty_summary()

        # Subtree nằm hoàn toàn trong [low, high).
        if low <= node.min_key and node.max_key < high:
            return cls._node_summary(node)

        result = cls._range_summary(node.left, low, high)

        if low <= node.key < high:
            current = (
                1, node.value, node.value, node.value
            )
            result = cls._combine_summary(result, current)

        right_result = cls._range_summary(node.right, low, high)
        return cls._combine_summary(result, right_result)

    def range_summary(self, low, high):
        # Khoảng nửa mở: low <= key < high.
        if high <= low:
            return self._empty_summary()
        return self._range_summary(self.root, low, high)

    def range_sum(self, low, high):
        return self.range_summary(low, high)[1]

    def items(self):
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

    def validate(self):
        seen = set()

        def visit(node, lower, upper):
            if node is None:
                return {
                    "height": 0,
                    "size": 0,
                    "total": 0,
                    "min_value": None,
                    "max_value": None,
                    "min_key": None,
                    "max_key": None,
                }

            identity = id(node)
            if identity in seen:
                return None
            seen.add(identity)

            if lower is not None and not lower < node.key:
                return None
            if upper is not None and not node.key < upper:
                return None

            left = visit(node.left, lower, node.key)
            if left is None:
                return None

            right = visit(node.right, node.key, upper)
            if right is None:
                return None

            expected_height = 1 + max(
                left["height"], right["height"]
            )
            expected_size = 1 + left["size"] + right["size"]
            expected_total = (
                node.value + left["total"] + right["total"]
            )

            values = [node.value]
            if left["size"]:
                values.extend([
                    left["min_value"], left["max_value"]
                ])
            if right["size"]:
                values.extend([
                    right["min_value"], right["max_value"]
                ])

            expected_min_value = min(values)
            expected_max_value = max(values)
            expected_min_key = (
                left["min_key"] if left["size"] else node.key
            )
            expected_max_key = (
                right["max_key"] if right["size"] else node.key
            )

            if abs(left["height"] - right["height"]) > 1:
                return None
            if node.height != expected_height:
                return None
            if node.size != expected_size:
                return None
            if node.total != expected_total:
                return None
            if node.min_value != expected_min_value:
                return None
            if node.max_value != expected_max_value:
                return None
            if node.min_key != expected_min_key:
                return None
            if node.max_key != expected_max_key:
                return None

            return {
                "height": expected_height,
                "size": expected_size,
                "total": expected_total,
                "min_value": expected_min_value,
                "max_value": expected_max_value,
                "min_key": expected_min_key,
                "max_key": expected_max_key,
            }

        return visit(self.root, None, None) is not None
~~~

### 7.1. Ý nghĩa các trường trong cài đặt

**size**, **total**, **min_value**, **max_value**, **min_key**, **max_key** đều mô tả subtree của node hiện tại. Chúng không phải dữ liệu riêng của node.

Khi insert hoặc delete thay đổi một cây con, **_rebalance** gọi **_pull** trước khi kiểm tra balance factor. Nếu cần quay, hàm quay lại gọi **_pull** theo thứ tự từ node bị đẩy xuống tới root mới.

### 7.2. Chính sách khóa trùng

Ví dụ dùng unique key:
- Insert key mới: tạo node.
- Insert key đã tồn tại: cập nhật value, không tăng size.
- Delete key không tồn tại: trả False.

Nếu bài toán cần nhiều bản ghi cùng key, có thể lưu một danh sách/count tại node hoặc dùng composite key (key, unique_id). Khi đó metadata phải tính cả số bản ghi thực tế nếu size có nghĩa là số record thay vì số node.

## 8. Truy vấn rank và kth bằng size

Metadata size cho phép tìm thứ hạng mà không duyệt inorder toàn cây.

**rank(k)** là số khóa nhỏ hơn k:
- Nếu k <= node.key, đáp án nằm trong cây trái.
- Nếu k > node.key, mọi node bên trái và node hiện tại đều nhỏ hơn k; cộng size(left)+1 rồi đi phải.

**kth(i)** trả phần tử có thứ hạng i, đánh số từ 0:
- Nếu i < size(left), đi trái.
- Nếu i = size(left), node hiện tại là kết quả.
- Nếu i > size(left), trừ size(left)+1 rồi đi phải.

Với AVL, cả hai thao tác O(log n) worst-case.

### 8.1. Ví dụ

Cây có khóa 1, 3, 5, 8, 10, 12:

| Truy vấn | Kết quả |
| --- | --- |
| rank(8) | 3 |
| rank(9) | 4 |
| kth(0) | 1 |
| kth(3) | 8 |
| kth(5) | 12 |

Nếu không lưu size, muốn tìm kth có thể phải duyệt inorder O(n). Với size, mỗi bước loại bỏ cả một cây con.

## 9. Truy vấn tổng và cực trị trên đoạn khóa

Giả sử mỗi key có một value số. Ta muốn lấy summary của mọi key trong khoảng nửa mở [low, high):

- count: số khóa trong khoảng.
- sum: tổng value.
- min_value: value nhỏ nhất.
- max_value: value lớn nhất.

Nếu duyệt mọi node trong khoảng, chi phí là O(k), với k số node được trả về. Nhưng metadata subtree cho phép lấy summary cả subtree trong O(1) khi miền khóa của subtree nằm trọn trong truy vấn.

### 9.1. Ba trường hợp khi xét một subtree

Với node x:
1. Nếu max_key(x) < low hoặc min_key(x) >= high, subtree không giao khoảng; trả summary rỗng.
2. Nếu low <= min_key(x) và max_key(x) < high, subtree nằm trọn khoảng; trả metadata của x.
3. Nếu không thuộc hai trường hợp trên, xét cây trái, node x và cây phải.

Vì AVL có chiều cao O(log n), chỉ các subtree đi qua hai biên low và high cần mở rộng; những subtree nằm hoàn toàn trong khoảng được tóm tắt ngay. Do đó truy vấn summary có O(log n) worst-case trong cấu trúc này.

### 9.2. Ví dụ tính tổng và cực trị

Giả sử dữ liệu:

~~~text
key:   1   3   5   8   10  12  14
value: 10  30  50  80  100 120 140
~~~

Truy vấn [3,13) gồm các khóa 3, 5, 8, 10, 12:

- count = 5.
- sum = 30+50+80+100+120 = 380.
- min_value = 30.
- max_value = 120.

Nếu một subtree chứa các khóa 8, 10, 12 nằm trọn trong đoạn, ta dùng summary của subtree đó mà không cần duyệt ba nút riêng.

## 10. Các kiểu aggregate khác và ví dụ ứng dụng

### 10.1. Tổng, số lượng và trung bình

Lưu cặp (sum, count). Trung bình được tính khi truy vấn:

\[
average=\frac{sum}{count}.
\]

Không lưu riêng average rồi lấy trung bình hai average của cây con, vì hai cây con có thể có số phần tử khác nhau.

### 10.2. Cực đại đầu mút trong interval tree

Một interval tree có thể lưu các đoạn [start,end] theo start. Tại mỗi node, lưu:

\[
maxEnd(x)=\max(end(x),maxEnd(left),maxEnd(right)).
\]

Khi tìm đoạn có khả năng giao với [a,b], maxEnd của cây con cho biết có đoạn nào vươn đủ xa để giao hay không. Đây là ví dụ augmentation biến metadata thành điều kiện prune nhánh.

### 10.3. Tổng tiền tố và số lượng theo thứ tự

Nếu lưu size và sum, có thể tính:
- Số phần tử nhỏ hơn key.
- Tổng value của các key nhỏ hơn key.
- Tổng value của một khoảng bằng prefixSum(high) - prefixSum(low), nếu định nghĩa cận nhất quán.

### 10.4. Hash hoặc chữ ký của subtree

Có thể lưu hash kết hợp từ hash trái, key/value và hash phải để so sánh nhanh nội dung cây con hoặc hỗ trợ phát hiện thay đổi. Tuy nhiên, hash có xác suất va chạm; không thay thế phép so sánh chính xác nếu tính đúng tuyệt đối là bắt buộc.

## 11. Khi nào metadata bị lỗi?

Các lỗi phổ biến xuất hiện khi một thao tác cập nhật liên kết nhưng quên tính lại summary:

- Sau quay, root mới có size cũ.
- Sau xóa nút hai con, value successor được chép nhưng total không đổi.
- Sau cập nhật value, min/max vẫn chứa giá trị cũ.
- Sau thay đổi một cây con, min_key/max_key không còn đúng.
- Sau insert key trùng, size bị tăng dù số node không đổi.

Một cây có thể vẫn tìm kiếm đúng theo BST nhưng trả range_sum hoặc kth sai. Vì thế validator phải kiểm tra cả cấu trúc lẫn metadata, không chỉ inorder.

## 12. Độ phức tạp

Với AVL có n node và số trường metadata cố định:

| Thao tác | Độ phức tạp worst-case |
| --- | --- |
| Search | O(log n) |
| Insert/update value | O(log n) |
| Delete | O(log n) |
| Pull tại một node | O(1) |
| Một phép quay | O(1) |
| Rank | O(log n) |
| Kth | O(log n) |
| Range summary dùng min_key/max_key | O(log n) |
| Inorder traversal | O(n) |
| Bộ nhớ | O(n) |

Nếu combine metadata tốn C, chi phí cập nhật có thể là O(C log n). Nếu metadata là vector k chiều với k cố định, C=O(k), nên vẫn là O(log n) theo n.

Nếu dùng treap thay AVL, các thao tác thường O(log n) kỳ vọng nhưng worst-case O(n). Augmentation không thay đổi bảo đảm cân bằng của cấu trúc nền.

## 13. Kiểm thử với mô hình tham chiếu

Dùng dictionary Python làm mô hình chuẩn:
- Insert cập nhật dictionary[key] = value.
- Delete xóa key nếu tồn tại.
- rank đếm số key nhỏ hơn key.
- kth lấy key theo thứ tự sắp xếp.
- range_summary lọc các key trong [low, high) rồi tính count/sum/min/max.

Sau mỗi thao tác, so sánh kết quả cây với mô hình và gọi validate().

~~~python
tree = AugmentedAVL()

entries = [
    (8, 80),
    (3, 30),
    (12, 120),
    (1, 10),
    (5, 50),
    (10, 100),
    (14, 140),
]

reference = {}
for key, value in entries:
    tree.insert(key, value)
    reference[key] = value
    assert tree.validate()

assert tree.items() == sorted(reference.items())
assert tree.rank(10) == 4
assert tree.kth(3) == (8, 80)

assert tree.range_summary(3, 13) == (5, 380, 30, 120)
assert tree.range_sum(3, 13) == 380
assert tree.range_summary(8, 8) == (0, 0, None, None)

# Cập nhật value tại key đã tồn tại.
tree.insert(5, 55)
reference[5] = 55
assert tree.validate()
assert tree.range_sum(3, 13) == 385

# Xóa nút có hai con, sau đó xác minh lại metadata.
assert tree.delete(8)
del reference[8]
assert tree.validate()
assert tree.items() == sorted(reference.items())

# Xóa key không tồn tại không làm thay đổi cây.
before = tree.items()
assert tree.delete(999) is False
assert tree.items() == before
assert tree.validate()
~~~

### 13.1. Các trường hợp biên cần có

- Cây rỗng.
- Một node.
- Chèn theo thứ tự tăng dần và giảm dần để kích hoạt quay AVL.
- Cả bốn trường hợp LL, RR, LR, RL.
- Xóa lá, xóa node một con, xóa node hai con.
- Cập nhật value làm min hoặc max thay đổi.
- Key nhỏ hơn mọi key hoặc lớn hơn mọi key.
- Khoảng truy vấn rỗng.
- Khoảng không chứa key nào.
- Khoảng chứa toàn bộ cây.
- Value âm, bằng 0 và dương.
- Insert key trùng và cập nhật value.

## 14. Những lỗi thường gặp

1. **Nhầm metadata của node với dữ liệu riêng node.** total/min/max thường mô tả toàn bộ subtree.
2. **Quên pull sau thay đổi con trái/phải.** Summary của tổ tiên trở nên cũ.
3. **Pull sai thứ tự sau rotation.** Phải cập nhật node bị đẩy xuống trước root mới.
4. **Cho rằng augmentation tự cân bằng cây.** Metadata không sửa chiều cao; cần AVL, Red-Black hoặc treap.
5. **Cập nhật value nhưng quên min/max/total.** Search vẫn đúng nhưng aggregate sai.
6. **Tính range summary bằng cách duyệt mọi phần tử trong khoảng.** Có thể bỏ qua subtree trọn vẹn bằng metadata.
7. **Không lưu đủ metadata để prune.** Với truy vấn theo key, min_key/max_key giúp nhận biết subtree ngoài/trong đoạn.
8. **Dùng average làm summary duy nhất.** Phải lưu sum và count.
9. **Dùng một giá trị identity không phù hợp.** Min/max của cây rỗng cần +∞/-∞ hoặc biểu diễn None.
10. **Nhầm rank và kth.** rank đếm số khóa nhỏ hơn; kth lấy phần tử theo thứ hạng.
11. **Cập nhật size khi insert key trùng.** Nếu chỉ cập nhật value, số node không đổi.
12. **Xóa node hai con nhưng không cập nhật metadata sau khi thay successor.** Cần pull trên toàn đường quay lui.
13. **Cho rằng range query luôn O(log n) với mọi metadata.** Phải có cách nhận biết subtree được bao phủ và summary kết hợp O(1).
14. **Lưu metadata phụ thuộc hình dạng nhưng không cập nhật sau quay.** Height và balance cũng phải được pull.
15. **Không kiểm tra duplicate/cycle trong validator.** Một node bị gắn hai nơi có thể làm traversal và summary sai.

## 15. Khi nào nên dùng cây tìm kiếm tăng cường?

Cây tăng cường phù hợp khi cần vừa duy trì thứ tự động, vừa trả lời truy vấn tổng hợp:

- Ordered map có rank/kth.
- Đếm phần tử trong khoảng khóa.
- Tính tổng doanh thu, min/max giá trị trong khoảng.
- Quản lý lịch hoặc interval tree với max endpoint.
- Theo dõi thống kê động của các bản ghi.
- Duy trì số lượng và tổng theo thứ tự khóa.

Nếu dữ liệu chỉ được xây một lần rồi truy vấn tĩnh, prefix sums hoặc sparse table có thể đơn giản hơn. Nếu chỉ cần tổng đoạn trên mảng theo chỉ số, Fenwick Tree hoặc Segment Tree thường phù hợp hơn. Cây tìm kiếm tăng cường hữu ích khi khóa được thêm/xóa động và thứ tự khóa là một phần của truy vấn.

## 16. Bài tập tự luyện và gợi ý

**Bài 1.** Một node có value=7, tổng cây trái=12 và tổng cây phải=20. total của node là bao nhiêu?

*Gợi ý:* 12+7+20 = 39.

**Bài 2.** Vì sao size tại node phải được cập nhật sau rotation?

*Gợi ý:* Các node đổi cây con; size mới phải bằng 1 + size(left) + size(right).

**Bài 3.** Trong phép quay phải, nên pull node nào trước?

*Gợi ý:* Pull node bị đẩy xuống trước, sau đó pull root mới.

**Bài 4.** Một cây lưu sum và count. Tại sao không thể kết hợp average bằng cách lấy trung bình hai average con?

*Gợi ý:* Hai cây con có thể có số phần tử khác nhau; kết hợp sum/count rồi chia mới chính xác.

**Bài 5.** Muốn tìm phần tử có thứ hạng 10, cần metadata nào?

*Gợi ý:* size của cây con trái để quyết định đi trái, trả node hiện tại hay đi phải.

**Bài 6.** Với truy vấn [low,high), điều kiện nào cho biết một subtree nằm hoàn toàn ngoài đoạn?

*Gợi ý:* max_key < low hoặc min_key >= high.

**Bài 7.** Điều kiện nào cho phép trả aggregate của cả subtree ngay?

*Gợi ý:* low <= min_key và max_key < high.

**Bài 8.** Một node lưu min_value nhưng không lưu max_value. Range multiply với hệ số âm có thể gặp vấn đề gì?

*Gợi ý:* Hệ số âm đảo thứ tự; min mới phụ thuộc max cũ.

**Bài 9.** AVL có metadata đúng nhưng bị mất cân bằng. Độ phức tạp search worst-case có còn O(log n) không?

*Gợi ý:* Không. Augmentation không bảo đảm cân bằng; cây có thể cao O(n).

**Bài 10.** Khi insert một key đã tồn tại và chỉ cập nhật value, metadata nào phải thay đổi?

*Gợi ý:* total/min_value/max_value có thể thay đổi trên đường từ node đó lên root; size và cấu trúc không đổi.

## 17. Ghi nhớ trọng tâm

- Cây tìm kiếm tăng cường giữ BST ordering và lưu summary của toàn bộ subtree tại mỗi node.
- Metadata thường có dạng F(summary trái, dữ liệu node, summary phải).
- Các aggregate như size, sum, min, max có thể được tính trong O(1) từ hai con.
- Hàm pull phải chạy sau insert, delete, thay đổi value và mọi phép quay làm thay đổi liên kết.
- Sau rotation, pull node bị đẩy xuống trước rồi pull root mới.
- Augmentation không tự cân bằng cây; AVL/Red-Black cho O(log n) worst-case, treap cho O(log n) kỳ vọng.
- size hỗ trợ rank/kth; sum/min/max hỗ trợ truy vấn thống kê.
- min_key/max_key cho phép bỏ qua subtree nằm ngoài hoặc nằm trọn trong khoảng khóa.
- Aggregate phải đủ thông tin: average cần sum/count; affine âm với min/max cần cả hai cực trị.
- Validator cần kiểm tra BST, AVL balance, height, size, total, min/max value và min/max key.
- Với AVL và metadata có combine O(1), search/insert/delete/rank/kth/range summary đều O(log n) worst-case.

Hãy coi metadata là một phần của bất biến cây. Mỗi lần một liên kết thay đổi, hãy tính lại summary từ hai cây con trước khi đi tiếp lên tổ tiên. Khi phép pull được đặt đúng sau insert, delete và rotation, cây không chỉ giữ thứ tự tìm kiếm mà còn trả lời nhanh các truy vấn tổng hợp trên những miền khóa lớn.
