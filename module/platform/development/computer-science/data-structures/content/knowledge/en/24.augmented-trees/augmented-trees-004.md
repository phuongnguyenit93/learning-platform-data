# Tìm phần tử theo hạng và tính hạng của một khóa

Một cây tìm kiếm nhị phân cân bằng có thể hỗ trợ tìm kiếm, chèn và xóa trong `O(log n)`. Nếu mỗi nút còn lưu thêm số phần tử nằm trong cây con của nó, ta có thể trả lời hai truy vấn thứ tự:

- **Select(k):** tìm phần tử đứng ở vị trí thứ `k` trong thứ tự tăng dần.
- **Rank(key):** tính vị trí của một khóa trong thứ tự tăng dần, hoặc vị trí mà khóa sẽ được chèn nếu nó chưa tồn tại.

Đây là một ví dụ điển hình của **cây tăng cường** (*augmented tree*): ta bổ sung metadata vào nút, duy trì metadata đó sau mọi thay đổi cấu trúc, rồi dùng nó để bỏ qua cả một cây con trong lúc truy vấn.

Bài học thuộc chương **Cây tăng cường** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **tìm phần tử theo hạng và tính hạng của một khóa**, gồm bất biến kích thước cây con, thuật toán select/rank, xử lý khóa trùng và khóa vắng mặt, cập nhật metadata trong phép quay AVL và cài đặt Python hoàn chỉnh.

Sau bài học, bạn có thể:

- Giải thích vì sao cây tìm kiếm thông thường chưa đủ thông tin để chọn phần tử theo hạng nhanh.
- Duy trì `subtree_size` cho mỗi nút theo bất biến chính xác.
- Tìm phần tử thứ `k` bằng cách so sánh `k` với kích thước cây con trái.
- Tính hạng của khóa bằng cách cộng kích thước những cây con chắc chắn nhỏ hơn khóa.
- Định nghĩa rõ hạng khi có khóa trùng hoặc khóa chưa tồn tại.
- Cập nhật metadata đúng sau chèn, xóa và quay AVL.
- Phân tích thời gian `O(log n)` worst-case trên cây cân bằng và bộ nhớ `O(n)`.
- Nhận biết khi nào cây tăng cường phù hợp hơn mảng đã sắp xếp hoặc hash table.

## 1. Bài toán thứ tự trên một tập khóa

Giả sử ta lưu các số:

`[5, 10, 20, 25, 30, 40]`.

Các truy vấn có thể đặt ra:

- Phần tử nhỏ thứ `1` là gì?
- Phần tử nhỏ thứ `4` là gì?
- Khóa `25` đứng ở vị trí nào?
- Có bao nhiêu khóa nhỏ hơn `25`?
- Nếu chèn `26`, nó sẽ nằm ở vị trí nào?

Nếu dùng mảng đã sắp xếp:

- `select(k)` truy cập trực tiếp bằng chỉ số trong `O(1)`.
- `rank(key)` có thể tìm bằng binary search trong `O(log n)`.
- Nhưng chèn hoặc xóa một phần tử cần dịch chuyển `O(n)` phần tử.

Nếu dùng BST không cân bằng:

- Có thể đi trái/phải theo khóa.
- Nhưng để biết có bao nhiêu phần tử nằm trong cây con trái, ta phải duyệt đếm nếu không lưu metadata.

Ta sẽ tăng cường mỗi nút bằng kích thước cây con để giải quyết việc này.

## 2. Quy ước về hạng và khóa trùng

Trước khi viết thuật toán, cần thống nhất cách đánh số. Bài này dùng **hạng 1-based** cho `select`: phần tử nhỏ nhất có hạng `1`.

Với dãy đã sắp xếp:

`[5, 10, 20, 25, 25, 30, 40]`

| Hạng `k` | `select(k)` |
| ---: | ---: |
| 1 | 5 |
| 2 | 10 |
| 3 | 20 |
| 4 | 25 |
| 5 | 25 |
| 6 | 30 |
| 7 | 40 |

### 2.1. Định nghĩa `rank(key)`

Ta định nghĩa:

`rank(key) = 1 + số phần tử nhỏ hơn key`.

Do đó:

- Nếu `key` tồn tại, `rank(key)` là vị trí xuất hiện đầu tiên của khóa đó.
- Nếu `key` không tồn tại, `rank(key)` là vị trí chèn theo thứ tự tăng dần (*lower-bound position*).

Ví dụ với dãy trên:

- `rank(25) = 4`.
- `rank(26) = 6`, vì có năm phần tử nhỏ hơn `26`.
- `rank(5) = 1`.
- `rank(50) = 8`, tức chèn sau phần tử cuối.

### 2.2. Hạng cuối của nhóm khóa trùng

Ta định nghĩa thêm:

`rank_upper(key) = 1 + số phần tử nhỏ hơn hoặc bằng key`.

Với khóa `25` xuất hiện hai lần:

- `rank(25) = 4`.
- `rank_upper(25) = 6`.
- Hai bản sao chiếm các vị trí `4` và `5`.
- Số lần xuất hiện là `rank_upper(25) - rank(25) = 2`.

Nếu khóa không tồn tại, `rank_upper(key) == rank(key)` và số lần xuất hiện bằng `0`.

### 2.3. Vì sao cần quy ước này?

Trong một tập khóa duy nhất, rank của một khóa tồn tại là duy nhất. Trong một đa tập (*multiset*), một khóa có thể chiếm nhiều vị trí liên tiếp. API phải nói rõ rank trả về vị trí đầu, vị trí cuối hay một bản sao bất kỳ.

Trong bài này:

- `select(k)` trả giá trị ở vị trí `k`, nên các khóa trùng xuất hiện nhiều lần.
- `rank(key)` trả vị trí đầu tiên hoặc vị trí chèn.
- `rank_upper(key)` trả vị trí ngay sau nhóm khóa bằng `key`.
- `count(key)` trả số lần xuất hiện.

Trong bài này, `size` đếm **mọi lần xuất hiện**, nên một nút có `count=3` đóng góp ba phần tử vào rank/select. Nếu bài toán cần hạng giữa **các khóa phân biệt**, hãy duy trì thêm `distinct_size(x) = distinct_size(x.left) + 1 + distinct_size(x.right)`. Khi đó select theo khóa phân biệt dùng `distinct_size`, còn select theo mọi lần xuất hiện tiếp tục dùng `size`.

## 3. Tăng cường nút bằng kích thước cây con

Với mỗi nút `x`, lưu:

`size(x) = số phần tử trong toàn bộ cây con gốc x`.

Nếu mỗi nút lưu một khóa duy nhất, kích thước cây con là:

`size(x) = size(x.left) + 1 + size(x.right)`.

Nếu cho phép khóa trùng và gom chúng vào một nút với bộ đếm `count(x)`, công thức trở thành:

`size(x) = size(x.left) + count(x) + size(x.right)`.

Quy ước:

`size(None) = 0`.

### 3.1. Ví dụ

Xét cây:

```text
             20 (size=7)
            /  \
           /    \
      10 (2)    30 (4)
      /         /    \
     5 (1)   25 (2)  40 (1)

Số trong ngoặc là size của cây con tại nút đó.
```

Nút `25` đại diện cho hai lần xuất hiện của khóa `25`; mỗi nút `10`, `20`, `30`, `5` và `40` có `count=1`. Vì vậy:

- `size(5) = 1`.
- `size(10) = size(5) + 1 + 0 = 2`.
- `size(30) = size(25) + 1 + size(40) = 2 + 1 + 1 = 4`.
- `size(20) = size(10) + 1 + size(30) = 2 + 1 + 4 = 7`.

Các con số trong sơ đồ nhất quán với dãy inorder `[5, 10, 20, 25, 25, 30, 40]`.

Khi viết code, ta sẽ dùng một hàm duy nhất để cập nhật metadata, tránh tự tính ở nhiều nơi.

### 3.2. Bất biến cần giữ

Với mọi nút `x`:

1. Các khóa trong cây con trái nhỏ hơn khóa tại `x`.
2. Các khóa trong cây con phải lớn hơn khóa tại `x`.
3. `x.count >= 1`.
4. `x.size = size(x.left) + x.count + size(x.right)`.
5. Với AVL, chênh lệch chiều cao hai cây con có trị tuyệt đối không quá `1`.

`size` là metadata tăng cường. Nó không thay thế bất biến BST hoặc bất biến cân bằng AVL; cả ba phải cùng đúng.

## 4. Tìm phần tử theo hạng: `select(k)`

Giả sử ta đang ở nút `x`. Đặt:

`L = size(x.left)`.

Trong thứ tự tăng dần:

- `L` phần tử đầu tiên nằm trong cây con trái.
- Tiếp theo là `x.key`, lặp lại `x.count` lần.
- Phần còn lại nằm trong cây con phải.

Do đó:

1. Nếu `k <= L`, phần tử cần tìm nằm ở cây con trái.
2. Nếu `L < k <= L + x.count`, phần tử cần tìm chính là `x.key`.
3. Nếu `k > L + x.count`, đi sang cây con phải với hạng mới `k - L - x.count`.

### 4.1. Pseudocode

```text
select(node, k):
    if node is null or k < 1 or k > size(node):
        error

    left_size = size(node.left)

    if k <= left_size:
        return select(node.left, k)

    if k <= left_size + node.count:
        return node.key

    return select(
        node.right,
        k - left_size - node.count
    )
```

Mỗi bước loại bỏ ít nhất một nút và đi xuống đúng một nhánh. Vì vậy thời gian là `O(h)`, với `h` là chiều cao cây.

### 4.2. Ví dụ truy vấn

Với cây có thứ tự:

`[5, 10, 20, 25, 25, 30, 40]`

Tìm `select(5)`:

1. Ở gốc `20`, cây trái có `2` phần tử. Vì `5 > 2+1`, đi sang phải với `k = 5-2-1 = 2`.
2. Ở nút `30`, cây trái có `2` phần tử (hai bản sao `25`). Vì `2 <= 2`, đi sang trái.
3. Ở nút `25`, `count=2`, cây trái rỗng. Hạng `2` nằm trong nhóm `25`.
4. Kết quả là `25`.

### 4.3. Tại sao không duyệt inorder?

Duyệt inorder sẽ tạo ra dãy đã sắp xếp, rồi lấy phần tử thứ `k`. Cách đó tốn `O(n)` thời gian.

`select(k)` dùng `size(left)` để bỏ qua cả một cây con mà không duyệt từng nút. Trên cây cân bằng, chỉ đi theo một đường từ gốc đến lá, nên tốn `O(log n)`.

## 5. Tính hạng của khóa: `rank(key)`

Ta muốn đếm số phần tử nhỏ hơn `key`, sau đó cộng `1`.

Tại nút `x`:

- Nếu `key <= x.key`, mọi khóa ở cây con phải đều lớn hơn hoặc ít nhất không nhỏ hơn `key`; không thể cộng chúng vào số khóa nhỏ hơn. Ta đi trái.
- Nếu `key > x.key`, tất cả phần tử trong cây con trái và tất cả bản sao tại `x` đều nhỏ hơn `key`. Ta cộng `size(x.left) + x.count`, rồi đi phải.

### 5.1. Pseudocode

```text
rank(node, key):
    result = 1

    while node is not null:
        if key <= node.key:
            node = node.left
        else:
            result += size(node.left) + node.count
            node = node.right

    return result
```

Giá trị khởi tạo `1` làm cho hạng theo quy ước 1-based. Nếu muốn số phần tử nhỏ hơn (zero-based rank), trả về `result - 1`.

### 5.2. Ví dụ khóa tồn tại

Với:

`[5, 10, 20, 25, 25, 30, 40]`

Tính `rank(25)`:

1. Ở `20`, vì `25 > 20`, cộng `size(left)+count = 2+1 = 3`, đi phải.
2. Ở `30`, vì `25 <= 30`, đi trái.
3. Ở `25`, vì `25 <= 25`, đi trái.
4. Kết thúc. Kết quả là `1+3=4`.

Khóa `25` xuất hiện ở vị trí `4` và `5`; `rank` trả vị trí đầu tiên.

### 5.3. Ví dụ khóa không tồn tại

Tính `rank(26)`:

1. Ở `20`, cộng `3`, đi phải.
2. Ở `30`, vì `26 <= 30`, đi trái.
3. Ở `25`, vì `26 > 25`, cộng `2`, đi phải.
4. Không còn nút. Kết quả `1+3+2=6`.

Đó là vị trí chèn `26` vào dãy đã sắp xếp:

`[5, 10, 20, 25, 25, 26, 30, 40]`.

## 6. `rank_upper`, `count` và khoảng hạng của khóa trùng

`rank_upper(key)` đếm số phần tử nhỏ hơn hoặc bằng `key`, rồi cộng `1`.

Khác biệt duy nhất trong điều kiện đi cây:

- `rank`: nếu `key <= node.key`, đi trái.
- `rank_upper`: nếu `key < node.key`, đi trái; nếu `key >= node.key`, cộng cả cây trái và nhóm tại nút rồi đi phải.

Pseudocode:

```text
rank_upper(node, key):
    result = 1

    while node is not null:
        if key < node.key:
            node = node.left
        else:
            result += size(node.left) + node.count
            node = node.right

    return result
```

Từ hai hàm:

- `count(key) = rank_upper(key) - rank(key)`.
- Nếu `count(key) > 0`, các vị trí của khóa là `[rank(key), rank_upper(key)-1]`.
- Nếu `count(key) == 0`, khóa không tồn tại; `rank(key)` vẫn là vị trí chèn.

Một phép tìm kiếm BST thông thường có thể dùng để lấy `count(key)`, nhưng hiệu hai hạng cho thấy cả nhóm bản sao nằm ở một khoảng liên tiếp.

## 7. Cập nhật `subtree_size` khi chèn, xóa và quay cây

Metadata chỉ hữu ích khi luôn chính xác. Sau mọi thay đổi cấu trúc, cần cập nhật `size` ở các nút bị ảnh hưởng.

### 7.1. Chèn

Khi chèn một khóa mới:

- Tạo nút mới với `count=1`, `size=1`.
- Khi đệ quy quay lên, cập nhật `size` tại từng nút trên đường đi.
- Nếu khóa đã tồn tại, tăng `count` và cập nhật `size`.
- Nếu AVL cần quay, cập nhật lại metadata của các nút trong phép quay.

Chỉ những nút trên đường tìm kiếm và một số nút trong phép quay bị ảnh hưởng.

### 7.2. Xóa một lần xuất hiện

Khi xóa một khóa:

- Nếu `count > 1`, giảm `count` đi `1`, giữ nguyên nút.
- Nếu `count == 1` và nút có tối đa một con, thay nút bằng con còn lại.
- Nếu nút có hai con, thay khóa bằng successor (nút nhỏ nhất ở cây phải), đồng thời chuyển toàn bộ `count` của successor, rồi xóa nút successor cũ.

Điểm quan trọng khi có khóa trùng: nếu successor có `count=2`, ta phải chuyển cả hai lần xuất hiện sang nút thay thế và xóa toàn bộ nút successor cũ. Nếu chỉ xóa một bản sao successor, dữ liệu sẽ bị đếm trùng.

### 7.3. Quay phải

Trước:

```text
        y
       /
      x
       \
        T2
```

Sau quay phải:

```text
       x
        \
         y
        /
       T2
```

Sau khi nối lại con:

1. Cập nhật `y` trước vì `y` trở thành nút con.
2. Cập nhật `x` sau vì `x` là gốc mới và phụ thuộc vào kích thước của `y`.

### 7.4. Quy tắc cập nhật chung

Với mỗi nút:

`update(x): x.size = size(x.left) + x.count + size(x.right)`.

Nếu AVL cũng lưu chiều cao, cùng hàm `update` có thể cập nhật cả:

- `height(x) = 1 + max(height(left), height(right))`.
- `size(x) = size(left) + count(x) + size(right)`.

Không được cập nhật size trước khi hoàn thành việc thay đổi liên kết trái/phải rồi quên cập nhật lại sau rotation. Đây là nguyên nhân phổ biến khiến rank/select trả kết quả sai dù cây vẫn có thứ tự BST đúng.

## 8. Cài đặt Python: AVL tăng cường cho rank/select

Ví dụ dưới đây là một AVL tree lưu khóa số nguyên. Mỗi khóa chỉ có một nút; các lần xuất hiện trùng được gom vào `count`. `size` đếm tổng số phần tử, bao gồm cả các bản sao.

Code giả định khóa có một thứ tự so sánh toàn phần và ổn định. Với kiểu dữ liệu tự định nghĩa, các phép so sánh phải nhất quán; không thay đổi khóa khi nó đang nằm trong cây. Những giá trị như NaN không tạo thứ tự toàn phần thông thường và không phù hợp với phép so sánh trực tiếp này.

```python
class _Node:
    __slots__ = ("key", "count", "height", "size", "left", "right")

    def __init__(self, key):
        self.key = key
        self.count = 1
        self.height = 1
        self.size = 1
        self.left = None
        self.right = None


class OrderStatisticAVL:
    def __init__(self):
        self.root = None

    @staticmethod
    def _height(node):
        return node.height if node is not None else 0

    @staticmethod
    def _size(node):
        return node.size if node is not None else 0

    def _update(self, node):
        node.height = 1 + max(
            self._height(node.left),
            self._height(node.right),
        )
        node.size = (
            self._size(node.left)
            + node.count
            + self._size(node.right)
        )

    def _rotate_right(self, root):
        new_root = root.left
        middle = new_root.right

        new_root.right = root
        root.left = middle

        # Cập nhật nút thấp trước, nút gốc mới sau.
        self._update(root)
        self._update(new_root)
        return new_root

    def _rotate_left(self, root):
        new_root = root.right
        middle = new_root.left

        new_root.left = root
        root.right = middle

        self._update(root)
        self._update(new_root)
        return new_root

    def _rebalance(self, node):
        self._update(node)
        balance = self._height(node.left) - self._height(node.right)

        if balance > 1:
            if self._height(node.left.left) < self._height(node.left.right):
                node.left = self._rotate_left(node.left)
            return self._rotate_right(node)

        if balance < -1:
            if self._height(node.right.right) < self._height(node.right.left):
                node.right = self._rotate_right(node.right)
            return self._rotate_left(node)

        return node

    def _insert(self, node, key):
        if node is None:
            return _Node(key)

        if key < node.key:
            node.left = self._insert(node.left, key)
        elif key > node.key:
            node.right = self._insert(node.right, key)
        else:
            node.count += 1

        return self._rebalance(node)

    def insert(self, key):
        self.root = self._insert(self.root, key)

    @staticmethod
    def _minimum(node):
        while node.left is not None:
            node = node.left
        return node

    def _delete_all(self, node, key):
        """Xóa toàn bộ nút mang key; dùng để di chuyển successor."""
        if node is None:
            return None

        if key < node.key:
            node.left = self._delete_all(node.left, key)
        elif key > node.key:
            node.right = self._delete_all(node.right, key)
        else:
            if node.left is None:
                return node.right
            if node.right is None:
                return node.left

            successor = self._minimum(node.right)
            node.key = successor.key
            node.count = successor.count
            node.right = self._delete_all(node.right, successor.key)

        return self._rebalance(node)

    def _delete_one(self, node, key):
        if node is None:
            return None, False

        if key < node.key:
            node.left, removed = self._delete_one(node.left, key)
        elif key > node.key:
            node.right, removed = self._delete_one(node.right, key)
        else:
            if node.count > 1:
                node.count -= 1
                return self._rebalance(node), True

            if node.left is None:
                return node.right, True
            if node.right is None:
                return node.left, True

            successor = self._minimum(node.right)
            node.key = successor.key
            node.count = successor.count
            node.right = self._delete_all(node.right, successor.key)
            return self._rebalance(node), True

        if not removed:
            return node, False
        return self._rebalance(node), True

    def remove(self, key):
        self.root, removed = self._delete_one(self.root, key)
        return removed

    def select(self, k):
        """Trả phần tử hạng k, với k bắt đầu từ 1."""
        if not 1 <= k <= self._size(self.root):
            raise IndexError("rank out of range")

        node = self.root
        while node is not None:
            left_size = self._size(node.left)

            if k <= left_size:
                node = node.left
            elif k <= left_size + node.count:
                return node.key
            else:
                k -= left_size + node.count
                node = node.right

        raise RuntimeError("invalid subtree size metadata")

    def rank(self, key):
        """Vị trí 1-based đầu tiên của key, hoặc vị trí chèn nếu vắng mặt."""
        result = 1
        node = self.root

        while node is not None:
            if key <= node.key:
                node = node.left
            else:
                result += self._size(node.left) + node.count
                node = node.right

        return result

    def rank_upper(self, key):
        """Vị trí 1-based ngay sau nhóm key; cũng là vị trí chèn upper-bound."""
        result = 1
        node = self.root

        while node is not None:
            if key < node.key:
                node = node.left
            else:
                result += self._size(node.left) + node.count
                node = node.right

        return result

    def count(self, key):
        node = self.root
        while node is not None:
            if key < node.key:
                node = node.left
            elif key > node.key:
                node = node.right
            else:
                return node.count
        return 0

    def rank_span(self, key):
        """Khoảng hạng inclusive của key; None nếu key không tồn tại."""
        first = self.rank(key)
        last_exclusive = self.rank_upper(key)
        if first == last_exclusive:
            return None
        return first, last_exclusive - 1

    def __len__(self):
        return self._size(self.root)

    def to_list(self):
        """Duyệt inorder để kiểm tra hoặc xuất dữ liệu."""
        result = []
        stack = []
        node = self.root

        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left

            node = stack.pop()
            result.extend([node.key] * node.count)
            node = node.right

        return result
```

### 8.1. Vì sao có cả `_delete_one` và `_delete_all`?

API `remove(key)` xóa đúng một lần xuất hiện. Nhưng khi xóa một nút có hai con, ta thay nó bằng successor. Nếu successor có nhiều bản sao, phải di chuyển cả nhóm bản sao sang nút thay thế rồi xóa toàn bộ nút successor cũ.

`_delete_all` chỉ phục vụ bước cấu trúc nội bộ này. Nó không phải thao tác xóa công khai cho một lần xuất hiện.

### 8.2. Kiểm tra các thao tác

```python
tree = OrderStatisticAVL()
for value in [20, 10, 30, 25, 40, 25, 5]:
    tree.insert(value)

assert tree.to_list() == [5, 10, 20, 25, 25, 30, 40]
assert len(tree) == 7

# Select dùng hạng 1-based.
assert tree.select(1) == 5
assert tree.select(4) == 25
assert tree.select(5) == 25
assert tree.select(7) == 40

# Rank là vị trí đầu tiên hoặc vị trí chèn.
assert tree.rank(25) == 4
assert tree.rank(26) == 6
assert tree.rank(5) == 1
assert tree.rank(50) == 8

# Khoảng hạng và số lần xuất hiện của khóa trùng.
assert tree.rank_upper(25) == 6
assert tree.rank_span(25) == (4, 5)
assert tree.count(25) == 2
assert tree.count(26) == 0
assert tree.rank_span(26) is None

# Xóa một bản sao, nút vẫn còn.
assert tree.remove(25)
assert tree.count(25) == 1
assert tree.rank_span(25) == (4, 4)

# Xóa bản sao cuối cùng.
assert tree.remove(25)
assert tree.count(25) == 0
assert tree.to_list() == [5, 10, 20, 30, 40]
assert not tree.remove(25)

# Xóa nút hai con khi successor có nhiều bản sao.
other = OrderStatisticAVL()
for value in [20, 10, 30, 25, 25, 40]:
    other.insert(value)

assert other.remove(20)
assert other.to_list() == [10, 25, 25, 30, 40]
assert other.count(25) == 2
assert other.select(2) == 25
```

## 9. Vì sao metadata vẫn đúng sau rotation?

Phép quay AVL thay đổi liên kết giữa một số nút nhưng không thay đổi thứ tự inorder của các khóa.

Ví dụ quay trái tại `x`:

```text
Trước:                 Sau:

      x                     y
     / \                   / \
    A   y                 x   C
       / \               / \
      B   C             A   B
```

Tập phần tử của toàn cây con vẫn là `A`, `x`, `B`, `y`, `C` theo cùng thứ tự. Nhưng kích thước cây con của `x` và `y` thay đổi:

- Sau quay, `x` chứa `A`, chính `x`, và `B`.
- `y` chứa toàn bộ cây con mới gồm `x`, `B`, `y`, `C`.

Vì vậy phải cập nhật nút thấp hơn `x` trước, rồi cập nhật `y`. Nếu cập nhật `y` trước, `y.size` có thể đọc `x.size` cũ.

Nguyên tắc này áp dụng cho cả quay trái, quay phải và các phép quay kép LR/RL: cập nhật các nút thấp nhất trước, rồi đi lên nút gốc mới.

## 10. Phân tích độ phức tạp

Gọi:

- `n`: tổng số phần tử, tính cả bản sao.
- `d`: số khóa phân biệt (số nút).
- `h`: chiều cao cây.

Với AVL:

`h = O(log(d+1))`, và `d <= n`.

| Thao tác | Thời gian | Lý do |
| --- | --- | --- |
| `select(k)` | `O(log(d+1))` | Đi một đường từ gốc xuống |
| `rank(key)` | `O(log(d+1))` | Đi một đường, cộng size cây con |
| `rank_upper(key)` | `O(log(d+1))` | Tương tự rank |
| `count(key)` | `O(log(d+1))` | Tìm kiếm BST |
| `insert(key)` | `O(log(d+1))` | Tìm vị trí, cập nhật metadata và cân bằng |
| `remove(key)` | `O(log(d+1))` | Tìm nút, xóa, cập nhật metadata và cân bằng |
| `to_list()` | `O(n)` | Duyệt toàn bộ phần tử theo thứ tự |

Bộ nhớ của cây là `O(d)` nút. Mỗi nút lưu thêm `count`, `height`, `size` và hai liên kết con. Nếu không gom khóa trùng, mỗi bản sao có thể là một nút riêng; khi đó số nút có thể bằng `n`.

### 10.1. Nếu dùng BST không cân bằng

Thuật toán rank/select vẫn đúng vì bất biến `size` không phụ thuộc loại cây. Nhưng chiều cao có thể đạt `Θ(n)` khi khóa được chèn theo thứ tự tăng hoặc giảm:

- `rank`: `O(n)` worst-case.
- `select`: `O(n)` worst-case.
- Chèn/xóa cũng có thể `O(n)`.

Metadata giúp bỏ qua cây con; nó không tự cân bằng hình dạng cây.

## 11. Cây tăng cường so với các lựa chọn khác

| Cấu trúc | `select(k)` | `rank(key)` | Chèn/xóa |
| --- | --- | --- | --- |
| Mảng đã sắp xếp | `O(1)` | `O(log n)` bằng binary search | `O(n)` do dịch chuyển |
| Hash table | Không hỗ trợ trực tiếp | Không hỗ trợ trực tiếp | `O(1)` kỳ vọng |
| BST không cân bằng + size | `O(h)` | `O(h)` | `O(h)` |
| AVL/Red-Black tăng cường size | `O(log n)` worst-case | `O(log n)` worst-case | `O(log n)` worst-case |
| Fenwick trên miền chỉ số rời rạc | `O(log U)` với tìm hạng | `O(log U)` tùy phép ánh xạ | Phù hợp khi miền tọa độ đã nén |

`U` là kích thước miền chỉ số sau nén tọa độ hoặc miền giá trị hữu hạn. Fenwick rất hiệu quả nếu khóa có thể ánh xạ sang chỉ số nguyên và miền được biết trước; cây tăng cường linh hoạt hơn khi khóa động hoặc miền khóa không phù hợp để nén trước.

### 11.1. Khi nào chọn order-statistic tree?

- Cần vừa tìm/chèn/xóa khóa động, vừa truy vấn rank/select.
- Khóa có thứ tự so sánh nhưng miền giá trị lớn hoặc không biết trước.
- Cần đếm số phần tử nhỏ hơn một khóa.
- Cần tìm median hoặc percentile động.
- Cần lấy phần tử nhỏ thứ `k` sau mỗi lần cập nhật.

Nếu dữ liệu tĩnh, mảng đã sắp xếp có thể đơn giản và tiết kiệm bộ nhớ hơn. Nếu chỉ cần membership, hash table thường phù hợp hơn.

## 12. Ứng dụng

### 12.1. Median động

Với `n` phần tử:

- Nếu `n` lẻ, median là `select((n+1)//2)`.
- Nếu `n` chẵn, hai phần tử giữa là `select(n//2)` và `select(n//2+1)`.

Ta có thể chèn/xóa giá trị mới rồi lấy median trong `O(log n)` worst-case mỗi thao tác trên AVL tăng cường.

### 12.2. Percentile

Để lấy percentile `q` (trong khoảng `[0,1]`) theo quy ước nearest-rank:

`k = max(1, ceil(q*n))`.

Sau đó gọi `select(k)`. Các hệ thống thống kê có thể dùng định nghĩa percentile khác (nội suy giữa hai vị trí), nên phải thống nhất quy ước trước khi triển khai.

### 12.3. Đếm số phần tử nhỏ hơn một ngưỡng

`rank(x)-1` chính là số phần tử nhỏ hơn `x`.

`rank_upper(x)-1` là số phần tử nhỏ hơn hoặc bằng `x`.

Hiệu hai giá trị là số phần tử bằng `x`.

### 12.4. Phân trang theo thứ tự

Nếu dữ liệu được sắp theo khóa và thay đổi liên tục, có thể dùng `select(start)` để tìm vị trí bắt đầu của trang. Tuy nhiên, phân trang ổn định qua nhiều request cần xử lý các cập nhật xảy ra giữa các trang; rank/select không tự tạo snapshot nhất quán.

## 13. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Không lưu `subtree_size` | Phải duyệt cây con để đếm, rank/select có thể `O(n)` | Duy trì size ở mọi nút |
| Quên tính `count` khi có khóa trùng | Hạng và kích thước cây con bị thiếu | Đưa multiplicity vào công thức size |
| Nhầm rank 0-based và 1-based | Chọn sai phần tử ở biên | Ghi rõ `select(1)` là phần tử nhỏ nhất |
| Không định nghĩa rank khi khóa vắng mặt | API không rõ trả lỗi hay vị trí chèn | Chọn lower-bound hoặc chỉ trả rank khi tồn tại |
| Dùng `key < node.key` nhưng không xử lý bằng khóa | Không biết nhóm bản sao bắt đầu/kết thúc ở đâu | Định nghĩa riêng rank và rank_upper |
| Cập nhật size trước khi nối lại con | Metadata dùng kích thước cũ | Cập nhật sau khi đổi liên kết |
| Quay cây nhưng không cập nhật size | BST vẫn đúng nhưng select/rank sai | Update nút thấp trước, gốc mới sau |
| Xóa successor chỉ một bản sao khi đã copy toàn bộ count | Bản sao bị đếm hai lần | Xóa toàn bộ nút successor nội bộ |
| Nghĩ metadata tự cân bằng BST | Cây vẫn có thể thành đường thẳng | Dùng AVL/RB hoặc cấu trúc cân bằng |
| Sửa trực tiếp khóa tại nút | Phá thứ tự BST | Xóa khóa cũ rồi chèn khóa mới |
| Dùng percentile mà không thống nhất quy ước | Kết quả khác giữa hệ thống | Định nghĩa nearest-rank hay nội suy |

## 14. Bài tập vận dụng

**Bài 1 — Bất biến.** Viết công thức `size(x)` cho nút có khóa trùng được gom bằng `count`.

**Bài 2 — Select.** Với dãy `[5,10,20,25,25,30,40]`, kết quả `select(5)` là gì?

**Bài 3 — Rank.** Với cùng dãy, tính `rank(25)`, `rank_upper(25)` và `count(25)`.

**Bài 4 — Khóa vắng mặt.** Tính `rank(26)`. Ý nghĩa của kết quả là gì?

**Bài 5 — Đi cây.** Ở nút `x`, cây trái có `8` phần tử và `count(x)=2`. Với truy vấn `select(10)`, ta đi trái, trả `x.key` hay đi phải?

**Bài 6 — Đếm hạng.** Vì sao khi `key > x.key`, có thể cộng `size(x.left)+x.count` vào kết quả rank?

**Bài 7 — Rotation.** Sau phép quay trái, vì sao phải cập nhật nút cũ trước rồi mới cập nhật gốc mới?

**Bài 8 — Xóa khóa trùng.** Một nút successor có `count=3` được chuyển lên thay nút có hai con. Vì sao phải xóa toàn bộ successor cũ sau khi copy `count=3`?

**Bài 9 — Độ phức tạp.** Nếu cây là BST không cân bằng có chiều cao `n`, rank và select tốn bao nhiêu trong worst-case?

**Bài 10 — Median.** Cây có 8 phần tử. Hai hạng nào cần lấy để tính median theo trung vị của hai phần tử giữa?

**Bài 11 — Chọn cấu trúc.** Dữ liệu tĩnh, cần lấy phần tử nhỏ thứ `k` nhiều lần và không có cập nhật. Vì sao mảng đã sắp xếp có thể phù hợp?

**Bài 12 — Thiết kế.** Một bảng xếp hạng cần thêm/xóa điểm số, truy vấn thứ hạng đầu tiên của một điểm và lấy điểm ở vị trí thứ `k`. Hãy chọn cấu trúc và nêu metadata cần lưu.

<details>
<summary>Gợi ý đáp án</summary>

1. `size(x)=size(x.left)+count(x)+size(x.right)`, với `size(None)=0`.
2. `25`.
3. `rank(25)=4`, `rank_upper(25)=6`, `count(25)=2`.
4. `rank(26)=6`; có năm phần tử nhỏ hơn `26`, nên vị trí chèn 1-based là `6`.
5. `select(10)` nằm trong nhóm `x.key`, vì 10 nằm trong khoảng từ 9 đến 10 của cây con trái cộng nút hiện tại.
6. Tất cả phần tử ở cây trái nhỏ hơn `x.key`, và cả `count(x)` bản sao tại nút cũng nhỏ hơn `key`.
7. Gốc mới phụ thuộc vào `size` vừa cập nhật của nút cũ; cập nhật ngược thứ tự có thể đọc metadata lỗi thời.
8. Nếu chỉ xóa một bản sao, các bản sao còn lại ở successor cũ vẫn tồn tại trong cây, trong khi đã được copy sang nút thay thế, làm số phần tử bị nhân đôi.
9. `O(n)` vì mỗi truy vấn có thể đi qua toàn bộ một đường cao `n`.
10. `select(4)` và `select(5)`.
11. Truy vấn select là `O(1)` sau khi sắp xếp; không có chi phí dịch chuyển do cập nhật.
12. Dùng AVL hoặc Red-Black tree tăng cường `subtree_size`; mỗi nút lưu khóa/điểm, count nếu có điểm trùng, và size cây con. Rank/select là `O(log n)` worst-case.

</details>

## 15. Ghi nhớ

**Kích thước cây con biến BST cân bằng thành cấu trúc hỗ trợ thống kê thứ tự.** Với bất biến `size(x)=size(left)+count(x)+size(right)`, `select(k)` có thể bỏ qua toàn bộ cây con trái hoặc phải, còn `rank(key)` cộng kích thước những phần chắc chắn nhỏ hơn khóa.

Metadata phải được cập nhật sau chèn, xóa và mọi phép quay. Với AVL hoặc Red-Black tree, chiều cao là `O(log n)`, nên rank, select, chèn và xóa đều có cận `O(log n)` worst-case. Khi có khóa trùng, cần định nghĩa rank đầu, rank sau nhóm và multiplicity nhất quán. Nếu chỉ cần truy vấn trên dữ liệu tĩnh, mảng đã sắp xếp có thể đơn giản hơn; nếu cần cập nhật động cùng rank/select, cây tăng cường là lựa chọn phù hợp.
