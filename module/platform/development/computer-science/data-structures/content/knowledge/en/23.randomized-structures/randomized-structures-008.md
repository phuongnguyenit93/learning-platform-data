# Tách và hợp treap theo miền khóa

Treap kết hợp hai quy tắc: khóa tuân theo **cây tìm kiếm nhị phân (BST)**, còn độ ưu tiên ngẫu nhiên tuân theo **heap**. Nhờ hai bất biến này, ta có thể tách một treap thành hai treap theo ranh giới khóa, hoặc hợp hai treap đã có miền khóa tách biệt thành một treap duy nhất.

Phép **split(T, k)** chia các khóa thành hai miền: bên trái chứa mọi khóa nhỏ hơn k, bên phải chứa mọi khóa lớn hơn hoặc bằng k. Phép **merge(L, R)** hợp hai treap khi mọi khóa trong L nhỏ hơn mọi khóa trong R. Cả hai thao tác chỉ đi theo một đường trong cây rồi nối lại các nhánh; với priority ngẫu nhiên độc lập, chi phí kỳ vọng là O(log n).

Split và merge là nền tảng để cài đặt insert, delete, truy vấn đoạn khóa và nhiều cấu trúc dữ liệu dựa trên treap. Điều kiện miền khóa của merge rất quan trọng: merge không phải phép hợp tùy ý hai tập khóa.

Bài thuộc chương **Cấu trúc ngẫu nhiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này trình bày hai bất biến BST/heap, định nghĩa split theo khóa, điều kiện và thuật toán merge, cách duy trì metadata, cài đặt Python và ứng dụng vào insert/delete/range query.

## 1. Treap giữ hai bất biến cùng lúc

Treap (*tree + heap*) là cây nhị phân trong đó mỗi nút có:

- **key**: khóa dùng để sắp xếp theo BST.
- **priority**: độ ưu tiên thường được sinh ngẫu nhiên.
- **left**, **right**: hai cây con.

Bài dùng quy ước **max-heap priority**:

1. **BST invariant:** mọi khóa trong cây con trái nhỏ hơn key của nút; mọi khóa trong cây con phải lớn hơn key của nút.
2. **Heap invariant:** priority của cha lớn hơn priority của từng con.

Ví dụ:

~~~text
                 (key=8, priority=95)
                  /                \
       (key=3, priority=70)    (key=12, priority=80)
             /       \                 /
   (key=1,p=20)  (key=5,p=40)   (key=10,p=55)
~~~

Duyệt inorder thu được khóa tăng dần: 1, 3, 5, 8, 10, 12. Đồng thời priority ở mỗi nút lớn hơn priority của các con trực tiếp.

### 1.1. Vì sao priority ngẫu nhiên giúp cây cân bằng?

Nếu các priority độc lập và ngẫu nhiên, thứ tự priority không phụ thuộc vào thứ tự khóa. Treap tương đương cây Cartesian tree được xác định bởi các cặp (key, priority). Với các priority không trùng nhau, hình dạng cây có phân bố giống một BST được tạo từ thứ tự chèn ngẫu nhiên.

Do đó chiều cao kỳ vọng là O(log n), và các thao tác đi theo một đường từ gốc xuống có chi phí kỳ vọng O(log n).

Đây là bảo đảm **kỳ vọng theo phép ngẫu nhiên**, không phải worst-case. Một bộ priority bất lợi vẫn có thể tạo cây lệch có chiều cao O(n).

### 1.2. Khóa và priority có vai trò khác nhau

- key quyết định phần tử nằm bên trái hay bên phải.
- priority quyết định nút nào làm gốc khi hai cây con được hợp.

Không được dùng priority để so sánh miền khóa, và cũng không được chọn root merge theo key. Split dùng key; merge dùng priority sau khi điều kiện thứ tự key đã được thỏa mãn.

## 2. Metadata tại mỗi nút

Ngoài key và priority, treap có thể lưu metadata được tính từ hai cây con. Ví dụ:

- **size**: số nút trong cây con gốc tại nút này.
- **total**: tổng value của các nút trong cây con.

Với node x:

\[
size(x)=1+size(x.left)+size(x.right).
\]

\[
total(x)=value(x)+total(x.left)+total(x.right).
\]

Quy ước cây rỗng có size = 0 và total = 0.

Sau mỗi lần thay đổi con trái hoặc con phải, phải gọi **pull/update** để tính lại metadata từ hai con. Split và merge thay đổi liên kết cây, nên quên pull là lỗi phổ biến: BST và heap có thể vẫn đúng nhưng rank, kth hoặc range sum trả kết quả sai.

## 3. Split theo miền khóa

Định nghĩa thống nhất trong bài:

\[
split(T,k)=(L,R)
\]

với:

- mọi key trong L đều **nhỏ hơn k**.
- mọi key trong R đều **lớn hơn hoặc bằng k**.
- L và R không chia sẻ nút.
- Mọi nút ban đầu xuất hiện đúng một lần trong một trong hai kết quả.
- Cả L và R đều là treap hợp lệ với priority gốc được giữ nguyên.

Ví dụ:

~~~text
Treap T có các khóa: 1, 3, 5, 7, 8, 10, 12

split(T, 7)

L (< 7):              R (>= 7):
  1, 3, 5               7, 8, 10, 12
~~~

Khóa đúng bằng k thuộc R. Quy ước này giúp tạo đoạn nửa mở [lo, hi): split tại lo, rồi split phần còn lại tại hi.

### 3.1. Trường hợp root.key < k

Nếu root.key < k:

- Root chắc chắn thuộc L.
- Toàn bộ cây con trái cũng có khóa nhỏ hơn root.key, nên thuộc L.
- Chỉ cây con phải có thể chứa cả khóa nhỏ hơn k lẫn khóa từ k trở lên.

Ta split cây con phải:

~~~text
                 root (< k)
                 /        \
             left       right_subtree
                           |
                       split(k)
                        /    \
                     partL   partR

Kết quả:
L = root với right = partL
R = partR
~~~

Sau khi gắn partL làm cây con phải mới của root, phải pull metadata của root.

### 3.2. Trường hợp root.key >= k

Nếu root.key >= k:

- Root thuộc R.
- Toàn bộ cây con phải có khóa lớn hơn root.key, nên cũng thuộc R.
- Chỉ cây con trái có thể chứa khóa ở cả hai miền.

Ta split cây con trái:

~~~text
                 root (>= k)
                 /         \
          left_subtree     right
                |
             split(k)
              /    \
           partL   partR

Kết quả:
L = partL
R = root với left = partR
~~~

Sau khi gắn partR làm cây con trái mới của root, pull metadata.

### 3.3. Pseudocode split

~~~text
split(root, k):
    nếu root rỗng:
        return (None, None)

    nếu root.key < k:
        (a, b) = split(root.right, k)
        root.right = a
        pull(root)
        return (root, b)

    ngược lại:
        (a, b) = split(root.left, k)
        root.left = b
        pull(root)
        return (a, root)
~~~

Thuật toán chỉ đệ quy vào một cây con ở mỗi bước. Các cây con còn lại được giữ nguyên.

## 4. Merge: hợp hai miền khóa đã có thứ tự

Định nghĩa:

\[
merge(L,R)=T
\]

với **điều kiện bắt buộc**:

\[
\max key(L)<\min key(R).
\]

Nói cách khác, mọi khóa trong L phải nhỏ hơn mọi khóa trong R. Nếu một cây rỗng, kết quả là cây còn lại.

Nếu cả hai cây không rỗng:

1. So sánh priority của hai root.
2. Root có priority lớn hơn làm root của kết quả.
3. Nếu root của L thắng, toàn bộ L.left vẫn nằm bên trái; chỉ cần merge L.right với R rồi gắn kết quả vào L.right.
4. Nếu root của R thắng, toàn bộ R.right vẫn nằm bên phải; chỉ cần merge L với R.left rồi gắn kết quả vào R.left.
5. Pull metadata của root vừa chọn.

Pseudocode:

~~~text
merge(L, R):
    nếu L rỗng: return R
    nếu R rỗng: return L

    nếu L.priority > R.priority:
        L.right = merge(L.right, R)
        pull(L)
        return L

    ngược lại:
        R.left = merge(L, R.left)
        pull(R)
        return R
~~~

### 4.1. Vì sao merge chọn root theo priority?

Giả sử priority(L) lớn hơn priority(R). Khi đó L phải là root theo heap invariant. Vì mọi key trong L nhỏ hơn mọi key trong R:

- L.left vẫn chứa khóa nhỏ hơn L.key.
- L.right chứa khóa lớn hơn L.key.
- Các khóa của R đều lớn hơn mọi khóa trong L, nên có thể ghép R vào vùng bên phải của L.

Ta chỉ cần merge L.right với R. Lời gọi đệ quy tiếp tục chọn root theo priority, nhờ vậy cả BST invariant lẫn heap invariant được giữ.

Nếu root R có priority lớn hơn, lập luận đối xứng: R làm root và merge L vào R.left.

### 4.2. Merge không phải phép hợp tùy ý

Ví dụ:

~~~text
L có khóa: 1, 5, 9
R có khóa: 4, 7, 12
~~~

Không được gọi merge(L,R) theo định nghĩa trên vì khóa 9 trong L lớn hơn khóa 4 trong R. Kết quả có thể vi phạm BST invariant.

Muốn hợp hai tập khóa bất kỳ, cần một thuật toán union treap chuyên biệt hoặc chèn các phần tử của cây này vào cây kia. Split/merge cơ bản chỉ nhận hai miền khóa đã được sắp thứ tự.

### 4.3. Split rồi merge có khôi phục cây ban đầu không?

Nếu split(T,k) không làm mất nút hoặc đổi priority, rồi merge(L,R) với đúng hai kết quả đó, ta thu lại cùng tập khóa và priority. Khi priority duy nhất, Cartesian tree ứng với thứ tự key/priority là duy nhất, nên hình dạng logic cũng được khôi phục.

Trong code, split/merge là thao tác **destructive trên liên kết node**: root cũ được phân chia và các con trỏ bị thay đổi. Không giữ nhiều wrapper cùng coi mình sở hữu các cây con sau split.

## 5. Chứng minh split và merge bảo toàn bất biến

### 5.1. Split bảo toàn BST

Xét trường hợp root.key < k:

- Root và cây con trái có khóa < k.
- Split cây con phải trả về a có khóa < k và b có khóa >= k.
- Gắn a làm root.right vẫn đúng BST vì mọi khóa trong a lớn hơn root.key và nhỏ hơn k.
- b là một treap hợp lệ riêng.

Trường hợp root.key >= k đối xứng:

- Root và cây con phải thuộc R.
- Split cây con trái trả về a (<k) và b (>=k).
- Gắn b làm root.left vẫn đúng BST vì mọi khóa trong b nhỏ hơn root.key.

### 5.2. Split bảo toàn heap priority

Split không tạo priority mới và không thay thứ tự cha/con bên trong các cây con giữ nguyên. Root vẫn lớn hơn priority của các con cũ; cây con mới được gắn vào vị trí mà nó đã nằm dưới root trước đó. Vì vậy heap invariant được giữ.

### 5.3. Merge bảo toàn BST và heap

Giả sử mọi key trong L < mọi key trong R.

- Nếu root L có priority lớn hơn, root L phải đứng trên root R theo max-heap. Merge L.right với R chỉ thay cây con phải bằng một treap chứa các khóa lớn hơn root L.
- Nếu root R thắng, merge L với R.left chỉ thay cây con trái bằng một treap chứa các khóa nhỏ hơn root R.
- Lời gọi đệ quy giữ cùng điều kiện thứ tự khóa.
- Priority root được chọn lớn hơn priority của cây còn lại; các nhánh cũ vẫn giữ heap invariant.

Do đó kết quả vẫn là treap hợp lệ.

## 6. Cài đặt Python: split và merge với max-heap priority

Ví dụ dùng khóa số nguyên duy nhất và value số để có thể duy trì size và total. Priority được sinh bằng random.Random; bộ đếm serial chỉ dùng để phân xử nếu hai số ngẫu nhiên 64-bit trùng nhau, bảo đảm priority tuple duy nhất.

~~~python
import random


class TreapNode:
    __slots__ = (
        "key", "value", "priority",
        "left", "right", "size", "total",
    )

    def __init__(self, key, value, priority):
        self.key = key
        self.value = value
        self.priority = priority
        self.left = None
        self.right = None
        self.size = 1
        self.total = value


class TreapMap:
    def __init__(self, seed=None):
        self.root = None
        self._rng = random.Random(seed)
        self._serial = 0

    @staticmethod
    def _size(node):
        return 0 if node is None else node.size

    @staticmethod
    def _total(node):
        return 0 if node is None else node.total

    @classmethod
    def _pull(cls, node):
        if node is None:
            return

        node.size = (
            1 + cls._size(node.left) + cls._size(node.right)
        )
        node.total = (
            node.value
            + cls._total(node.left)
            + cls._total(node.right)
        )

    def _new_priority(self):
        self._serial += 1
        return (self._rng.getrandbits(64), self._serial)

    def _contains(self, key):
        node = self.root

        while node is not None:
            if key == node.key:
                return True
            if key < node.key:
                node = node.left
            else:
                node = node.right

        return False

    def _split(self, root, key):
        # Trả về (left, right):
        # mọi key trong left < key; mọi key trong right >= key.
        if root is None:
            return None, None

        if root.key < key:
            left_part, right_part = self._split(root.right, key)
            root.right = left_part
            self._pull(root)
            return root, right_part

        left_part, right_part = self._split(root.left, key)
        root.left = right_part
        self._pull(root)
        return left_part, root

    def _merge(self, left, right):
        # Tiền điều kiện: mọi key trong left < mọi key trong right.
        if left is None:
            return right
        if right is None:
            return left

        if left.priority > right.priority:
            left.right = self._merge(left.right, right)
            self._pull(left)
            return left

        right.left = self._merge(left, right.left)
        self._pull(right)
        return right

    def insert(self, key, value):
        # Chính sách của ví dụ: key duy nhất; không ghi đè key trùng.
        if self._contains(key):
            return False

        left, right = self._split(self.root, key)
        node = TreapNode(key, value, self._new_priority())

        self.root = self._merge(
            self._merge(left, node),
            right,
        )
        return True

    def _erase(self, root, key):
        if root is None:
            return None, False

        if key == root.key:
            # Hai cây con có miền khóa đúng thứ tự để merge.
            return self._merge(root.left, root.right), True

        if key < root.key:
            root.left, removed = self._erase(root.left, key)
        else:
            root.right, removed = self._erase(root.right, key)

        if removed:
            self._pull(root)

        return root, removed

    def delete(self, key):
        self.root, removed = self._erase(self.root, key)
        return removed

    def rank(self, key):
        # Số khóa nhỏ hơn key.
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
            raise IndexError("thứ hạng nằm ngoài treap")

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

    def range_sum(self, low, high):
        # Tổng value của các khóa trong đoạn nửa mở [low, high).
        if not low < high:
            return 0

        left, rest = self._split(self.root, low)
        middle, right = self._split(rest, high)

        answer = self._total(middle)

        # Ghép lại để treap tiếp tục sở hữu toàn bộ node.
        self.root = self._merge(
            left,
            self._merge(middle, right),
        )
        return answer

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
                return 0, 0

            identity = id(node)
            if identity in seen:
                return None
            seen.add(identity)

            if lower is not None and not lower < node.key:
                return None
            if upper is not None and not node.key < upper:
                return None

            if node.left is not None:
                if not node.priority > node.left.priority:
                    return None

            if node.right is not None:
                if not node.priority > node.right.priority:
                    return None

            left_result = visit(node.left, lower, node.key)
            if left_result is None:
                return None

            right_result = visit(node.right, node.key, upper)
            if right_result is None:
                return None

            left_size, left_total = left_result
            right_size, right_total = right_result

            expected_size = 1 + left_size + right_size
            expected_total = (
                node.value + left_total + right_total
            )

            if node.size != expected_size:
                return None
            if node.total != expected_total:
                return None

            return expected_size, expected_total

        return visit(self.root, None, None) is not None
~~~

### 6.1. Vì sao ví dụ dùng khóa duy nhất?

Khi hai nút có cùng key, BST cần một quy ước cụ thể: đặt khóa trùng về một phía, gom value vào một node, hoặc mở rộng key thành cặp (key, unique_id). Ví dụ trên chọn **mỗi key chỉ xuất hiện một lần** và insert trả False nếu key đã tồn tại.

Nếu cần multiset, có thể:
- Lưu count và tổng value cho mỗi key trong một node.
- Hoặc dùng khóa tổng hợp (user_key, unique_id) để mọi node có thứ tự toàn phần.

Khi dùng khóa tổng hợp, split phải theo đúng thứ tự của khóa tổng hợp, không chỉ theo user_key nếu muốn tách các bản ghi trùng khóa theo từng ID.

## 7. Dùng split và merge để chèn phần tử

Để chèn (key,value) vào treap:

1. Kiểm tra key đã tồn tại chưa nếu dùng unique-key policy.
2. Split treap tại key thành L với khóa < key và R với khóa >= key.
3. Tạo node mới N có key và priority mới.
4. Merge L với N: điều kiện max(L) < key đúng.
5. Merge kết quả với R: key < min(R) đúng.

~~~text
T trước:
        ... các khóa < k ... | ... các khóa > k ...

split(T, k):
        L                       R

Tạo N(k)

merge(L, N) rồi merge(kết quả, R)
                 |
                 v
                T mới
~~~

Vì key mới chưa tồn tại, mọi khóa trong L nhỏ hơn key và mọi khóa trong R lớn hơn key. Cả hai lần merge đều thỏa tiền điều kiện.

Một cách khác là chèn theo priority trực tiếp, nhưng split/merge cho thấy rõ cách dùng hai phép nguyên thủy để xây thao tác cấp cao.

## 8. Dùng merge để xóa một khóa

Khi tìm thấy node có key cần xóa:

- Bỏ node đó khỏi cây.
- Merge cây con trái và cây con phải của nó.

Điều kiện merge luôn đúng vì BST invariant bảo đảm:

\[
\forall x\in left,\ \forall y\in right:\ x.key<y.key.
\]

Sau merge, cây con thay thế node cũ vẫn chứa chính xác mọi khóa còn lại và giữ hai bất biến. Các nút trên đường tìm kiếm được pull khi đệ quy quay lui.

Nếu key không tồn tại, cây không đổi.

## 9. Truy vấn đoạn khóa bằng hai lần split

Muốn tính tổng value của các node có key trong đoạn nửa mở [lo,hi):

1. split(T, lo) thành A (<lo) và BC (>=lo).
2. split(BC, hi) thành B ([lo,hi)) và C (>=hi).
3. Aggregate của B chính là kết quả.
4. Merge A, B, C lại để khôi phục treap.

~~~text
T
|
split(lo)
+-------------------+
A (< lo)          BC (>= lo)
                     |
                  split(hi)
                 +---------+
              B [lo,hi)   C (>= hi)

answer = total(B)
T = merge(A, merge(B, C))
~~~

Do mỗi nút lưu total của cây con, truy vấn aggregate của B là O(1) sau hai split. Tổng thời gian kỳ vọng O(log n).

Kỹ thuật này còn áp dụng cho:
- Đếm số khóa trong đoạn bằng size(B).
- Tìm min/max trong đoạn nếu lưu metadata tương ứng.
- Xóa cả một miền khóa bằng cách bỏ B rồi merge A với C.
- Trích xuất một miền khóa thành treap riêng.

Nếu muốn giữ nguyên treap gốc, phải merge lại như ví dụ. Nếu muốn tách hẳn một đoạn ra, không merge B trở lại; ownership của ba treap phải được chuyển rõ ràng.

## 10. Split theo khóa và split theo thứ hạng

Split theo key dùng điều kiện node.key < k. Một biến thể hữu ích là split theo số lượng phần tử:

\[
split\_by\_rank(T,k)=(L,R)
\]

trong đó L chứa k khóa nhỏ nhất (theo inorder), R chứa phần còn lại.

Với size lưu tại mỗi nút:

- Nếu size(left) >= k, split trong cây trái.
- Nếu size(left) < k, root và cây trái thuộc L; split cây phải với k - size(left) - 1.

Pseudocode:

~~~text
split_by_rank(root, k):
    nếu root rỗng:
        return (None, None)

    left_size = size(root.left)

    nếu k <= left_size:
        (a, b) = split_by_rank(root.left, k)
        root.left = b
        pull(root)
        return (a, root)

    ngược lại:
        (a, b) = split_by_rank(
            root.right,
            k - left_size - 1
        )
        root.right = a
        pull(root)
        return (root, b)
~~~

Tiền điều kiện là 0 <= k <= size(T). Split theo rank hữu ích khi treap biểu diễn sequence hoặc khi muốn chia theo vị trí thay vì theo giá trị khóa.

## 11. Độ phức tạp thời gian và bộ nhớ

Với n node và priority độc lập, ngẫu nhiên:

| Thao tác | Kỳ vọng | Worst-case |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Split theo key | O(log n) | O(n) |
| Merge hai miền khóa | O(log n) | O(n) |
| Insert bằng split + merge | O(log n) | O(n) |
| Delete bằng merge hai con | O(log n) | O(n) |
| Range aggregate bằng hai split/merge | O(log n) | O(n) |
| Rank / kth khi có size | O(log n) | O(n) |
| Inorder traversal | O(n) | O(n) |

Mỗi split/merge chỉ đi dọc một đường trong cây, nên thời gian là O(height). Với random priorities độc lập, height kỳ vọng O(log n). Nhưng nếu priority tạo thành thứ tự tăng/giảm theo key, treap có thể suy biến thành danh sách và các thao tác thành O(n).

Bộ nhớ của treap là O(n) cho node và metadata. Split/merge đệ quy dùng call stack O(height), kỳ vọng O(log n), worst-case O(n). Với dữ liệu lớn hoặc môi trường giới hạn recursion, có thể cần triển khai iterative hoặc dùng cấu trúc cân bằng có bảo đảm worst-case.

## 12. Những lỗi thường gặp

1. **Gọi merge cho hai miền khóa giao nhau.** Kết quả có thể phá BST invariant.
2. **Nhầm điều kiện split.** Bài này quy định left là key < k và right là key >= k; key bằng k thuộc right.
3. **Chọn root merge theo key.** Merge phải chọn root theo priority để giữ heap invariant.
4. **Quên pull sau khi thay con.** BST/heap có thể đúng nhưng size và total bị cũ.
5. **Không kiểm tra khóa trùng trước insert.** Chính sách unique-key có thể bị vi phạm.
6. **Dùng split rồi bỏ một nhánh ngoài ý muốn.** Split phân chia ownership; nếu muốn giữ toàn bộ dữ liệu, phải merge lại.
7. **Giữ hai wrapper cùng sở hữu một node.** Split/merge trong implementation này thay đổi liên kết tại chỗ; không dùng các root cũ như hai bản sao độc lập.
8. **Quên điều kiện thứ tự khi xóa.** Merge(left,right) hợp lệ vì mọi khóa trái nhỏ hơn mọi khóa phải theo BST.
9. **Cho rằng O(log n) là worst-case.** Đây là kỳ vọng dựa trên priority ngẫu nhiên; worst-case là O(n).
10. **Sinh priority phụ thuộc thứ tự key.** Priority phải độc lập với key để có mô hình cân bằng ngẫu nhiên.
11. **Không xử lý priority trùng.** Nên có quy tắc tie-break nhất quán để heap order toàn phần và hình dạng xác định.
12. **Dùng key trùng mà không định nghĩa semantics.** Chọn unique key, count trong node hoặc composite key.
13. **Nhầm split theo key với split theo rank.** Một bên dùng ngưỡng giá trị; bên kia dùng số lượng phần tử.
14. **Không khôi phục treap sau range query destructive.** Nếu chỉ truy vấn, phải merge các phần lại.
15. **Không tính chi phí metadata.** Nếu combine tốn C, split/merge tốn O(height × C), không còn O(height) đơn giản.

## 13. Kiểm tra bất biến và kiểm thử

Validator cho treap nên kiểm tra:

- BST: khóa trái < node.key < khóa phải theo các cận truyền xuống.
- Max-heap priority: priority cha lớn hơn priority từng con.
- Mỗi node chỉ xuất hiện một lần, không có chu trình hoặc chia sẻ node.
- size bằng 1 + size(left) + size(right).
- total bằng value + total(left) + total(right).

Cài đặt validate() ở mục 6 kiểm tra cả năm điều kiện. Sau mỗi split/merge hoặc thao tác cấp cao, nên xác minh validator và so sánh inorder với mô hình tham chiếu đã sắp xếp.

### 13.1. Ví dụ kiểm thử

~~~python
treap = TreapMap(seed=42)

for key, value in [(5, 50), (2, 20), (8, 80), (1, 10), (7, 70)]:
    assert treap.insert(key, value)

assert treap.validate()
assert treap.items() == [
    (1, 10), (2, 20), (5, 50), (7, 70), (8, 80)
]

assert treap.rank(7) == 3
assert treap.kth(2) == (5, 50)
assert treap.range_sum(2, 8) == 140

assert treap.delete(5)
assert not treap.delete(5)
assert treap.validate()
assert treap.items() == [
    (1, 10), (2, 20), (7, 70), (8, 80)
]
assert treap.range_sum(2, 8) == 90
~~~

### 13.2. Kiểm thử split và merge trực tiếp

Với treap chứa các khóa 1, 2, 5, 7, 8:

- Split tại 5 phải tạo L có [1,2] và R có [5,7,8].
- Mỗi phần phải tự vượt qua validator nếu được bọc trong một treap có cùng metadata.
- Merge L,R phải khôi phục inorder [1,2,5,7,8].
- Tổng size và total trước/sau phải giống nhau.

Trong API nội bộ, _split và _merge nhận root node và trả root node mới; chúng không tạo bản sao. Khi kiểm thử trực tiếp, không được tiếp tục dùng root cũ sau khi split.

### 13.3. Kiểm thử ngẫu nhiên có seed

Nên sinh một chuỗi thao tác insert/delete/range_sum với seed cố định. Mô hình tham chiếu dùng dictionary key → value:

- Sau insert thành công, thêm key/value vào dictionary.
- Sau delete, xóa key tương ứng.
- Với range_sum(lo,hi), cộng value của các key thỏa lo <= key < hi.
- Sau mỗi thao tác, so sánh items(), rank(), kth() và validate().

Seed cố định giúp tái tạo lỗi. Khi kiểm tra nhiều seed, ghi lại seed và chuỗi thao tác tối thiểu gây lỗi để dễ debug.

## 14. Khi nào dùng split/merge treap?

Split/merge đặc biệt hữu ích khi bài toán thường xuyên chia và ghép miền khóa:

- Tách các bản ghi theo ngưỡng key.
- Truy vấn hoặc xóa một đoạn khóa bằng hai lần split.
- Hợp các miền khóa đã sắp tách biệt.
- Duy trì ordered set/map có rank và kth.
- Xử lý sequence bằng implicit treap và split theo rank.
- Chia workload thành các phân vùng có thể xử lý độc lập rồi ghép lại.

Treap không nhất thiết là lựa chọn tốt nhất cho mọi ordered map. Nếu cần bảo đảm worst-case O(log n), cây AVL hoặc Red-Black Tree phù hợp hơn. Treap đổi bảo đảm worst-case lấy implementation split/merge gọn và hiệu năng kỳ vọng tốt.

## 15. Bài tập tự luyện và gợi ý

**Bài 1.** Theo quy ước split(T, k) trong bài, khóa đúng bằng k nằm ở cây trái hay cây phải?

*Gợi ý:* Cây trái chứa key < k; key bằng k thuộc cây phải.

**Bài 2.** Treap có khóa 1, 3, 5, 7, 9. Split tại k=6 cho hai miền nào?

*Gợi ý:* L = {1,3,5}; R = {7,9}.

**Bài 3.** Điều kiện bắt buộc để merge(L,R) hợp lệ là gì?

*Gợi ý:* Mọi khóa trong L phải nhỏ hơn mọi khóa trong R, tương đương max(L) < min(R) khi hai cây không rỗng.

**Bài 4.** Trong merge, vì sao root có priority lớn hơn được chọn làm root kết quả?

*Gợi ý:* Treap dùng max-heap priority; root phải có priority lớn hơn các con.

**Bài 5.** Sau split, vì sao phải pull root trên đường đệ quy quay lui?

*Gợi ý:* Một cây con đã bị thay bằng phần tách; size/total của root phải được tính lại.

**Bài 6.** Muốn tính tổng value của các key trong [10,20), cần split ở những ngưỡng nào?

*Gợi ý:* Split tại 10, rồi split phần >=10 tại 20; phần giữa chứa [10,20).

**Bài 7.** Có thể merge hai treap có miền khóa {1,5,9} và {4,7,12} không?

*Gợi ý:* Không theo merge cơ bản vì max cây trái là 9 lớn hơn min cây phải là 4.

**Bài 8.** Treap có 100 node nhưng priority tăng theo key tạo thành dạng cây nào trong trường hợp xấu?

*Gợi ý:* Có thể thành cây lệch như danh sách; thao tác split/merge khi đó O(n).

**Bài 9.** Nếu cần lưu nhiều bản ghi có cùng user_key, có những chính sách nào?

*Gợi ý:* Lưu count/list trong một node hoặc dùng composite key (user_key, unique_id).

**Bài 10.** Split rồi merge lại có cần tạo node mới không?

*Gợi ý:* Không. Hai thao tác thay đổi liên kết tại chỗ và giữ nguyên node/priority; phải quản lý ownership của root đúng cách.

## 16. Ghi nhớ trọng tâm

- Treap giữ đồng thời **BST invariant theo key** và **heap invariant theo priority**.
- Bài dùng max-heap priority: priority cha lớn hơn priority con.
- **split(T,k)** trả L chứa key < k và R chứa key >= k; nút bằng k thuộc R.
- Split đi theo một nhánh tại mỗi mức, giữ nguyên các cây con không cần tách và pull metadata khi quay lui.
- **merge(L,R)** chỉ hợp lệ khi mọi key trong L nhỏ hơn mọi key trong R.
- Merge chọn root có priority lớn hơn, đệ quy vào cạnh phải của L hoặc cạnh trái của R rồi pull.
- Insert có thể dùng split tại key rồi merge L, node mới và R; delete có thể merge hai cây con tại node bị xóa.
- Range query [lo,hi) dùng hai split; đọc aggregate của cây giữa rồi merge lại nếu muốn giữ nguyên treap.
- size và total phải được pull sau mọi thay đổi liên kết; có thể mở rộng metadata nếu combine hiệu quả.
- Với priority ngẫu nhiên độc lập, split/merge và các thao tác dựa trên chúng có O(log n) kỳ vọng; worst-case O(n).
- Split/merge là thao tác destructive trên node trong implementation này; không để nhiều root cùng sở hữu một cây.
- Khóa trùng cần chính sách rõ ràng: unique key, count hoặc composite key.

Hãy nhớ hai câu hỏi trước mỗi thao tác: **miền khóa có đúng thứ tự để merge không, và priority nào phải làm root để giữ heap invariant?** Split trả lời câu hỏi miền khóa bằng cách chia tại ngưỡng; merge dùng priority để nối hai miền đã có thứ tự. Khi pull metadata sau mỗi lần đổi con, cả cấu trúc lẫn thông tin tổng hợp tiếp tục nhất quán.
