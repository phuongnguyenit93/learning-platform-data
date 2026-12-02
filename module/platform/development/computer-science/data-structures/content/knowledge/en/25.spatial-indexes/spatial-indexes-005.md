# Truy vấn miền chữ nhật trên cây k-d

Khi lưu nhiều điểm trong không gian, ta thường cần tìm tất cả điểm nằm trong một miền chữ nhật hoặc hộp chữ nhật. Nếu kiểm tra từng điểm, một truy vấn tốn `O(n)` thời gian. **Cây k-d** (*k-dimensional tree*) tổ chức các điểm theo nhiều trục tọa độ, giúp loại bỏ cả vùng dữ liệu mà ta biết chắc nằm ngoài miền truy vấn.

Với truy vấn báo cáo điểm trong hình chữ nhật 2D, mỗi nút của cây đại diện cho một điểm và một phép chia theo trục `x` hoặc `y`. Một cây con còn có thể lưu **bounding box** bao tất cả điểm bên dưới nó. Khi hộp này không giao với hình chữ nhật truy vấn, ta bỏ qua toàn bộ cây con; khi hộp nằm hoàn toàn bên trong miền truy vấn, ta có thể lấy toàn bộ điểm trong cây con mà không cần kiểm tra từng tọa độ.

Bài học thuộc chương **Chỉ mục không gian** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **truy vấn miền chữ nhật trên cây k-d**, gồm cách xây cây, bounding box cho cây con, cắt tỉa không gian, truy vấn báo cáo và đếm điểm, xử lý biên/điểm trùng, cài đặt Python và các giới hạn thực tế.

Sau bài học, bạn có thể:

- Mô tả cách cây k-d chia không gian theo từng trục tọa độ.
- Xây một cây k-d cân bằng bằng cách chọn median luân phiên các trục.
- Tính bounding box bao tất cả điểm trong một cây con.
- Cắt tỉa cây con khi bounding box không giao với hình chữ nhật truy vấn.
- Thu thập nhanh một cây con khi bounding box nằm hoàn toàn trong miền truy vấn.
- Cài đặt truy vấn báo cáo điểm và truy vấn đếm điểm.
- Xử lý đúng biên đóng, điểm trùng tọa độ và cây rỗng.
- Phân tích chi phí xây dựng, truy vấn, bộ nhớ và trường hợp suy giảm.

## 1. Bài toán truy vấn miền chữ nhật

Cho tập điểm 2D:

```text
P = {
  (2, 3), (5, 4), (9, 6), (4, 7),
  (8, 1), (7, 2), (5, 4)
}
```

Ta cần trả lời truy vấn: tìm tất cả điểm `(x,y)` thỏa mãn:

`x_min <= x <= x_max` và `y_min <= y <= y_max`.

Ví dụ, hình chữ nhật:

`[4,8] × [2,6]`

chứa các điểm:

`(5,4), (5,4), (7,2)`.

Điểm `(5,4)` xuất hiện hai lần trong dữ liệu, vì vậy kết quả cũng phải giữ hai bản sao nếu đầu vào có hai bản ghi như vậy.

### 1.1. Quét tuyến tính

Cách đơn giản nhất:

```python
def range_query_linear(points, lower, upper):
    result = []
    for point in points:
        if all(
            lower[i] <= point[i] <= upper[i]
            for i in range(len(point))
        ):
            result.append(point)
    return result
```

Với `n` điểm và `d` chiều, thời gian là `O(dn)`. Nếu số chiều `d` cố định (chẳng hạn 2 hoặc 3), ta thường viết gọn là `O(n)`.

Quét tuyến tính có ưu điểm là đơn giản, không cần chỉ mục phụ và phù hợp với tập dữ liệu nhỏ hoặc thay đổi liên tục. Khi có nhiều truy vấn trên cùng một tập điểm tĩnh, chi phí quét lại toàn bộ dữ liệu có thể quá lớn.

## 2. Cây k-d chia không gian như thế nào?

Cây k-d là cây tìm kiếm nhị phân tổng quát hóa cho `d` chiều. Mỗi nút lưu:

- Một điểm có `d` tọa độ.
- Trục phân chia `axis`.
- Cây con trái và cây con phải.

Ở độ sâu `0`, ta có thể chia theo trục `x`; độ sâu `1` chia theo `y`; độ sâu `2` lại chia theo `x`, rồi tiếp tục luân phiên. Trong `d` chiều, trục thường là `depth % d`.

Với nút có điểm `p` và trục `axis`:

- Các điểm ở cây trái có tọa độ trên trục đó không lớn hơn tọa độ của `p`.
- Các điểm ở cây phải có tọa độ trên trục đó không nhỏ hơn tọa độ của `p`.

Khi tọa độ trùng tại mặt phẳng chia, hai phía có thể cùng chứa điểm có tọa độ bằng nhau. Việc chọn median theo số lượng phần tử vẫn giúp cây cân bằng về số nút.

### 2.1. Ví dụ chia hai chiều

Giả sử gốc chia theo `x` tại `x=5`. Các điểm có `x` nhỏ hơn hoặc bằng `5` được xếp về phía trái; các điểm có `x` lớn hơn hoặc bằng `5` được xếp về phía phải, theo quy tắc xử lý điểm trùng đã chọn.

Ở tầng kế tiếp, mỗi cây con chia theo `y`. Các vùng không gian được chia thành các ô chữ nhật; đi xuống cây tương ứng với việc đi vào một vùng con.

```text
                    split x
                   /       \
             x <= pivot   x >= pivot
                split y     split y
                /   \       /   \
              vùng  vùng  vùng  vùng
```

Khác với BST một chiều, một nút k-d không có một thứ tự toàn phần duy nhất trên mọi tọa độ. Việc so sánh ở mỗi nút phụ thuộc vào trục chia tại nút đó.

## 3. Xây cây cân bằng bằng median

Một cách xây cây tĩnh phổ biến:

1. Chọn trục `axis = depth % d`.
2. Sắp xếp các điểm theo tọa độ trên trục đó.
3. Chọn điểm median làm nút hiện tại.
4. Đệ quy xây cây trái từ nửa dưới và cây phải từ nửa trên.

Vì mỗi lần chia theo số lượng điểm gần bằng nhau, chiều cao cây là `O(log n)`, kể cả khi nhiều điểm có cùng tọa độ trên trục đang chia. Tính cân bằng về số nút không bảo đảm các vùng hình học tách rời hoặc có hình dạng đẹp; các điểm trùng có thể làm bounding box của hai nhánh chồng lấn mạnh.

### 3.1. Vì sao chọn median?

Nếu luôn chọn điểm đầu tiên làm nút, dữ liệu đã sắp xếp có thể tạo cây lệch như danh sách liên kết. Chọn median chia số lượng điểm thành hai phần gần bằng nhau:

```text
                 median
                /      \
          nửa trái    nửa phải
             /            \
        chia tiếp       chia tiếp
```

Do đó, chiều cao theo số nút là `O(log n)`. Đây là lợi thế cấu trúc quan trọng khi truy vấn.

### 3.2. Chi phí xây dựng

Trong cài đặt minh họa của bài, mỗi lời gọi đệ quy sắp xếp lại danh sách điểm của nó. Ở mỗi tầng, tổng số điểm được sắp xếp là `n`, nhưng mỗi điểm tham gia sắp xếp ở khoảng `log n` tầng. Vì vậy tổng thời gian là `O(n log² n)` với `d` cố định.

Có thể tối ưu xuống `O(n log n)` bằng cách sắp xếp trước theo từng trục rồi phân hoạch các danh sách đã sắp xếp trong thời gian tuyến tính ở mỗi tầng. Cách đó cần mã xây dựng phức tạp hơn; bài này ưu tiên phiên bản dễ kiểm tra.

## 4. Bounding box của cây con

Để truy vấn hình chữ nhật hiệu quả, mỗi nút lưu một **bounding box** bao tất cả điểm trong cây con có gốc tại nút đó.

Trong 2D, bounding box được mô tả bằng:

- `min_x`, `max_x`.
- `min_y`, `max_y`.

Trong `d` chiều, lưu hai vector:

- `min_coords[i]`: tọa độ nhỏ nhất trên chiều `i`.
- `max_coords[i]`: tọa độ lớn nhất trên chiều `i`.

Với nút `v`, bounding box được hợp từ:

1. Chính điểm tại `v`.
2. Bounding box của cây trái nếu có.
3. Bounding box của cây phải nếu có.

### 4.1. Bất biến bounding box

Với mọi nút `v` và mọi điểm `p` nằm trong cây con của `v`:

`v.min_coords[i] <= p[i] <= v.max_coords[i]`

cho mọi chiều `i`.

Bounding box có thể chứa những vị trí không có điểm nào. Nó là hình chữ nhật bao ngoài, không phải vùng dữ liệu đặc chính xác.

### 4.2. Bất biến kích thước cây con

Ta lưu thêm:

`subtree_size(v) = 1 + subtree_size(v.left) + subtree_size(v.right)`.

Với quy ước cây rỗng có kích thước `0`, metadata này cho phép đếm ngay số điểm trong một cây con nếu biết toàn bộ bounding box của nó nằm trong miền truy vấn.

### 4.3. Ví dụ bounding box

Giả sử cây con chứa:

`(2,3), (5,4), (4,7), (7,2)`.

Bounding box của cây con là:

`[2,7] × [2,7]`.

Nếu truy vấn là `[10,12] × [1,5]`, hai miền không giao nhau; có thể bỏ qua cả cây con mà không xét bốn điểm.

Nếu truy vấn là `[1,8] × [1,8]`, bounding box nằm hoàn toàn bên trong truy vấn; tất cả điểm trong cây con đều là kết quả.

## 5. Ba tình huống khi duyệt truy vấn

Gọi `Q` là hình chữ nhật truy vấn và `B(v)` là bounding box của cây con tại nút `v`.

### 5.1. Bounding box không giao với truy vấn

Hai hình chữ nhật không giao nhau nếu tồn tại ít nhất một chiều mà chúng tách rời:

`B.max[i] < Q.min[i]` hoặc `B.min[i] > Q.max[i]`.

Với miền đóng, dấu bằng có nghĩa là hai miền vẫn chạm nhau, nên không được cắt tỉa khi chỉ vừa chạm biên.

Nếu API dùng miền nửa mở `[lower, upper)`, phải đổi nhất quán cả ba phép kiểm tra: điểm thỏa `lower <= p < upper`; bounding box tách rời khi `box.max < lower` hoặc `box.min >= upper`; và bounding box được bao trọn khi `lower <= box.min` và `box.max < upper`. Không nên chỉ đổi phép kiểm tra điểm mà giữ nguyên điều kiện cắt tỉa.

Nếu bounding box không giao, mọi điểm trong cây con đều nằm ngoài truy vấn. Ta trả về ngay.

### 5.2. Bounding box nằm hoàn toàn trong truy vấn

Nếu với mọi chiều:

`Q.min[i] <= B.min[i]` và `B.max[i] <= Q.max[i]`,

thì mọi điểm trong cây con đều nằm trong miền truy vấn.

- Với truy vấn báo cáo, thu thập toàn bộ điểm trong cây con.
- Với truy vấn đếm, cộng trực tiếp `subtree_size(v)`.

Không cần kiểm tra từng tọa độ của các điểm trong cây con.

### 5.3. Bounding box giao một phần

Nếu hai miền giao nhau nhưng bounding box không nằm hoàn toàn trong truy vấn:

1. Kiểm tra điểm tại nút hiện tại có thuộc truy vấn không.
2. Đệ quy sang cây trái.
3. Đệ quy sang cây phải.

Mỗi cây con sẽ được cắt tỉa hoặc tiếp tục duyệt theo cùng quy tắc.

### 5.4. Sơ đồ quyết định

```text
                 thăm nút v
                      |
             B(v) giao Q không?
                /          \
              Không         Có
               |             |
             bỏ qua     B(v) nằm trọn trong Q?
                            /       \
                          Có        Không
                           |           |
                    lấy cả cây con   kiểm tra điểm v
                    hoặc cộng size   rồi thăm con
```

## 6. Cài đặt Python: cây k-d có bounding box

Ta cài đặt cây k-d tĩnh cho điểm có tọa độ số nguyên hoặc số thực hữu hạn. Mỗi bản ghi điểm được giữ riêng, kể cả khi hai bản ghi có tọa độ giống hệt nhau.

Miền truy vấn dùng hai vector `lower` và `upper`, đều có `d` tọa độ. Bài này dùng **miền đóng**: điểm nằm đúng trên cạnh hoặc góc hình chữ nhật vẫn được tính.

```python
import math


class _KDNode:
    __slots__ = (
        "point",
        "axis",
        "left",
        "right",
        "min_coords",
        "max_coords",
        "subtree_size",
    )

    def __init__(self, point, axis, left, right):
        self.point = point
        self.axis = axis
        self.left = left
        self.right = right

        minimum = list(point)
        maximum = list(point)

        for child in (left, right):
            if child is None:
                continue
            for i in range(len(point)):
                minimum[i] = min(minimum[i], child.min_coords[i])
                maximum[i] = max(maximum[i], child.max_coords[i])

        self.min_coords = tuple(minimum)
        self.max_coords = tuple(maximum)
        self.subtree_size = (
            1
            + (left.subtree_size if left is not None else 0)
            + (right.subtree_size if right is not None else 0)
        )


class KDTree:
    def __init__(self, points, dimensions=None):
        items = [tuple(point) for point in points]

        if dimensions is None:
            dimensions = len(items[0]) if items else 2

        if not isinstance(dimensions, int) or isinstance(dimensions, bool):
            raise ValueError("dimensions must be a positive integer")
        if dimensions <= 0:
            raise ValueError("dimensions must be a positive integer")

        self.dimensions = dimensions

        for point in items:
            if len(point) != dimensions:
                raise ValueError("all points must have the same dimension")
            if not all(self._valid_coordinate(value) for value in point):
                raise ValueError("coordinates must be finite int or float values")

        self.root = self._build(items, depth=0)

    @staticmethod
    def _valid_coordinate(value):
        if isinstance(value, bool):
            return False
        if not isinstance(value, (int, float)):
            return False
        return not isinstance(value, float) or math.isfinite(value)

    def _build(self, points, depth):
        if not points:
            return None

        axis = depth % self.dimensions
        points.sort(key=lambda point: point[axis])
        middle = len(points) // 2

        point = points[middle]
        left = self._build(points[:middle], depth + 1)
        right = self._build(points[middle + 1:], depth + 1)

        return _KDNode(point, axis, left, right)

    def _validate_box(self, lower, upper):
        lower = tuple(lower)
        upper = tuple(upper)

        if len(lower) != self.dimensions or len(upper) != self.dimensions:
            raise ValueError("query bounds have the wrong dimension")

        for low, high in zip(lower, upper):
            if not self._valid_coordinate(low) or not self._valid_coordinate(high):
                raise ValueError("query bounds must be finite int or float values")
            if low > high:
                raise ValueError("each lower bound must be <= its upper bound")

        return lower, upper

    @staticmethod
    def _disjoint(node, lower, upper):
        for i in range(len(lower)):
            if node.max_coords[i] < lower[i]:
                return True
            if node.min_coords[i] > upper[i]:
                return True
        return False

    @staticmethod
    def _box_inside(node, lower, upper):
        return all(
            lower[i] <= node.min_coords[i]
            and node.max_coords[i] <= upper[i]
            for i in range(len(lower))
        )

    @staticmethod
    def _point_inside(point, lower, upper):
        return all(
            lower[i] <= point[i] <= upper[i]
            for i in range(len(lower))
        )

    @staticmethod
    def _collect_subtree(node, output):
        if node is None:
            return
        output.append(node.point)
        KDTree._collect_subtree(node.left, output)
        KDTree._collect_subtree(node.right, output)

    def range_query(self, lower, upper):
        """Trả mọi điểm trong hộp đóng [lower, upper], giữ cả bản sao."""
        lower, upper = self._validate_box(lower, upper)
        result = []

        def visit(node):
            if node is None:
                return

            if self._disjoint(node, lower, upper):
                return

            if self._box_inside(node, lower, upper):
                self._collect_subtree(node, result)
                return

            if self._point_inside(node.point, lower, upper):
                result.append(node.point)

            visit(node.left)
            visit(node.right)

        visit(self.root)
        return result

    def range_count(self, lower, upper):
        """Đếm điểm trong hộp đóng mà không tạo danh sách kết quả."""
        lower, upper = self._validate_box(lower, upper)

        def visit(node):
            if node is None:
                return 0

            if self._disjoint(node, lower, upper):
                return 0

            if self._box_inside(node, lower, upper):
                return node.subtree_size

            current = int(self._point_inside(node.point, lower, upper))
            return current + visit(node.left) + visit(node.right)

        return visit(self.root)
```

### 6.1. Kiểm tra bằng ví dụ

```python
points = [
    (2, 3),
    (5, 4),
    (9, 6),
    (4, 7),
    (8, 1),
    (7, 2),
    (5, 4),  # bản ghi trùng vẫn được giữ
]

tree = KDTree(points)

found = tree.range_query((4, 2), (8, 6))
assert sorted(found) == [(5, 4), (5, 4), (7, 2)]
assert tree.range_count((4, 2), (8, 6)) == 3

# Điểm nằm đúng trên biên được tính vì miền là miền đóng.
assert sorted(tree.range_query((5, 4), (5, 4))) == [
    (5, 4), (5, 4)
]

# Hộp bao trọn tất cả điểm: trả đủ số bản ghi.
assert tree.range_count((0, 0), (10, 10)) == 7

# Miền không giao với dữ liệu.
assert tree.range_query((20, 20), (30, 30)) == []
assert tree.range_count((20, 20), (30, 30)) == 0

# Cây rỗng vẫn nhận truy vấn hợp lệ.
empty_tree = KDTree([], dimensions=2)
assert empty_tree.range_query((0, 0), (1, 1)) == []
assert empty_tree.range_count((0, 0), (1, 1)) == 0
```

Kết quả của `range_query` theo thứ tự duyệt cây, không được bảo đảm đã sắp xếp theo `x` hoặc `y`. Nếu cần thứ tự từ điển, có thể gọi `sorted(found)` với chi phí thêm `O(k log k)`, trong đó `k` là số điểm được trả về.

## 7. Vì sao bounding box giúp cắt tỉa?

Xét cây con có bounding box:

`B = [2,7] × [2,7]`.

### 7.1. Truy vấn nằm hoàn toàn bên phải

Truy vấn:

`Q = [10,12] × [1,5]`.

Theo trục `x`, `B.max_x=7 < Q.min_x=10`. Hai miền không giao. Không điểm nào trong cây con có thể nằm trong `Q`; bỏ cả cây con.

### 7.2. Truy vấn bao trọn cây con

Truy vấn:

`Q = [0,10] × [0,10]`.

Ta có:

- `Q.min_x <= B.min_x`.
- `B.max_x <= Q.max_x`.
- Tương tự trên trục `y`.

Mọi điểm của cây con đều thuộc `Q`. Với `range_count`, chỉ cần cộng `subtree_size`; với `range_query`, duyệt thu thập điểm mà không cần kiểm tra từng tọa độ.

### 7.3. Truy vấn giao một phần

Truy vấn:

`Q = [4,8] × [4,6]`.

Bounding box giao với `Q` nhưng không nằm trọn trong `Q`. Ta phải kiểm tra điểm tại nút và tiếp tục xét các cây con. Các bounding box con sẽ quyết định nhánh nào được bỏ qua.

Bounding box càng chặt thì khả năng cắt tỉa càng cao. Nếu bounding box quá rộng hoặc chồng lấn mạnh, thuật toán có thể phải thăm nhiều nút.

## 8. Truy vấn báo cáo và truy vấn đếm

Hai truy vấn có thể dùng cùng quy tắc hình học nhưng khác hành động khi một cây con được bao trọn.

### 8.1. Range reporting

Mục tiêu: trả danh sách mọi điểm thuộc miền.

- Nếu cây con nằm ngoài: không làm gì.
- Nếu cây con nằm trọn trong: thu thập toàn bộ điểm bên dưới.
- Nếu giao một phần: kiểm tra nút hiện tại và tiếp tục với hai con.

Nếu có `k` kết quả, riêng việc xuất kết quả đã cần `Ω(k)` thời gian. Không thể có thuật toán báo cáo `k` điểm mà không trả ít nhất `k` bản ghi.

### 8.2. Range counting

Mục tiêu: chỉ trả số lượng điểm, không cần danh sách.

Nếu bounding box cây con nằm trọn trong miền truy vấn, cộng ngay:

`subtree_size(node)`.

Nếu giao một phần, cộng `1` nếu điểm tại nút nằm trong miền rồi đệ quy hai con.

Với truy vấn đếm, metadata `subtree_size` tránh phải duyệt tất cả điểm ở những cây con đã được bao trọn.

### 8.3. Range existence

Nếu chỉ cần biết có ít nhất một điểm trong miền:

- Bỏ qua cây con không giao.
- Trả `True` ngay khi gặp điểm nằm trong miền.
- Dừng duyệt khi một nhánh đã tìm thấy kết quả.

Truy vấn tồn tại có thể kết thúc sớm, nhưng trường hợp xấu vẫn phải thăm nhiều nút nếu không có điểm nào trong miền và bounding box không cắt tỉa được.

## 9. Độ phức tạp và giới hạn

Gọi:

- `n`: số điểm.
- `d`: số chiều.
- `k`: số điểm thuộc miền truy vấn.
- `v`: số nút thực tế được thuật toán thăm.

### 9.1. Xây dựng

Với cách sắp xếp lại ở từng lời gọi:

- Thời gian: `O(n log² n)` khi `d` cố định.
- Số nút: `O(n)`.
- Chiều cao: `O(log n)` nhờ chọn median.
- Metadata bounding box: `O(dn)` tọa độ; với `d` cố định là `O(n)`.

### 9.2. Truy vấn

Thời gian thực tế của cài đặt là:

- `O(dv + k)` cho báo cáo điểm, tính cả việc thu thập kết quả.
- `O(dv)` cho đếm điểm.

`v` phụ thuộc hình dạng phân bố điểm, kích thước miền truy vấn và độ chặt của bounding box.

Với cây k-d cân bằng, số chiều cố định `d >= 2` và các giả định hình học chuẩn cho phân hoạch điểm, cận kinh điển thường được nêu cho truy vấn miền trực giao là `O(n^(1-1/d) + k)`. Trong 2D, biểu thức này là `O(sqrt(n) + k)`. Trường hợp một chiều có thể xử lý như tìm khoảng trên BST cân bằng, với cận `O(log n + k)`.

Đây không phải lời hứa rằng mọi dữ liệu thực tế đều đạt cận đó. Khi các điểm trùng nhiều, nằm trên một đường/thấp chiều, hoặc bounding box của nhiều nhánh chồng lấn mạnh, truy vấn có thể thăm `Θ(n)` nút. Cận worst-case tổng quát của cách duyệt này là `O(n+k)`, tức `O(n)` vì `k <= n`.

### 9.3. Bộ nhớ

- Mỗi điểm tương ứng một nút: `O(n)`.
- Mỗi nút lưu điểm `d` chiều và hai vector biên `d` chiều: `O(dn)` tọa độ.
- Với số chiều cố định, bộ nhớ là `O(n)`.
- Ngăn xếp đệ quy khi xây hoặc truy vấn cây cân bằng: `O(log n)` trong cách cài đặt này; thao tác thu thập một cây con cũng có độ sâu `O(log n)`.

Bounding box giúp cắt tỉa nhưng làm tăng bộ nhớ và chi phí xây dựng. Nếu chỉ lưu mặt phẳng chia, metadata ít hơn nhưng truy vấn có thể khó cắt tỉa mạnh bằng bounding box thực tế.

## 10. Số chiều và hiện tượng suy giảm

Cây k-d thường hữu ích trong 2D hoặc 3D. Khi số chiều tăng, nhiều bounding box có thể giao với truy vấn dù phần lớn điểm nằm ngoài. Khi đó thuật toán phải thăm nhiều nhánh.

Đây là một dạng **curse of dimensionality**:

- Số chiều tăng làm bounding box có nhiều trục cần kiểm tra.
- Thể tích miền truy vấn có thể chiếm phần lớn không gian.
- Các vùng bao ngoài của nhánh có thể chồng lấn mạnh.
- Lợi ích cắt tỉa giảm và truy vấn tiến gần quét tuyến tính.

Không có một ngưỡng số chiều cố định đúng cho mọi dữ liệu. Cần đo trên phân bố điểm và loại truy vấn thực tế.

### 10.1. Điểm trùng và tọa độ suy biến

Chọn median theo số lượng giúp chiều cao cây vẫn cân bằng, ngay cả khi nhiều điểm có cùng tọa độ chia. Tuy nhiên:

- Các điểm cùng tọa độ có thể nằm ở cả hai nhánh.
- Bounding box của hai nhánh có thể có cùng biên trên một chiều.
- Một truy vấn cắt qua vùng chồng lấn có thể phải đi sâu cả hai phía.

Không được giả định “cây cân bằng về số nút” đồng nghĩa “các vùng không gian tách biệt tốt”.

### 10.2. Điểm có trọng số hoặc ID

Nếu nhiều bản ghi có cùng tọa độ nhưng mang ID hoặc trọng số khác nhau, hãy lưu payload cùng điểm:

`(coordinates, record_id, payload)`.

Bounding box chỉ dùng `coordinates`; khi báo cáo, trả lại toàn bộ bản ghi. Nếu hai điểm có tọa độ giống nhau, không được gộp chúng trừ khi nghiệp vụ định nghĩa chúng là cùng một thực thể.

## 11. Cập nhật động

Cây k-d được xây bằng median rất phù hợp với tập điểm tĩnh hoặc cập nhật theo lô. Thêm/xóa điểm thường xuyên có thể làm cây mất cân bằng hoặc làm bounding box ở nhiều tổ tiên phải cập nhật.

### 11.1. Thêm điểm

Một cách đơn giản là đi theo các trục chia để tìm vị trí lá, thêm nút mới rồi cập nhật bounding box và `subtree_size` trên đường quay lên. Tuy nhiên, nếu chèn theo một mẫu dữ liệu bất lợi, chiều cao có thể tăng đáng kể.

### 11.2. Xóa điểm

Xóa một điểm cần tìm nút tương ứng, xử lý thay thế nút theo quy tắc của k-d tree và cập nhật lại metadata. Việc thay thế phức tạp hơn BST một chiều vì thứ tự phân chia luân phiên theo trục.

### 11.3. Rebuild

Một chiến lược thực tế:

- Gom các cập nhật trong một buffer nhỏ.
- Truy vấn trên cây nền và kiểm tra thêm buffer.
- Khi buffer đủ lớn hoặc cây mất cân bằng, xây lại cây từ tập điểm hiện hành.

Rebuild tốn `O(n log² n)` với cách xây trong bài, nhưng có thể khôi phục cân bằng và bounding box chặt. Chiến lược này đổi chi phí cập nhật tức thời lấy các lần xây lại theo lô.

## 12. So sánh với các chỉ mục không gian khác

| Cấu trúc | Mô hình dữ liệu | Điểm mạnh | Hạn chế |
| --- | --- | --- | --- |
| Quét tuyến tính | Danh sách điểm | Đơn giản, cập nhật dễ | Mỗi truy vấn `O(n)` |
| K-d tree | Điểm trong `d` chiều | Truy vấn hộp tốt ở số chiều thấp | Suy giảm khi chiều cao hoặc phân bố suy biến |
| Quadtree | Chia vùng 2D thành bốn ô | Hợp với không gian 2D và phân hoạch theo vùng | Độ sâu phụ thuộc độ phân giải/phân bố |
| Grid/spatial hash | Chia không gian thành ô cố định | Truy cập ô nhanh, dễ cập nhật | Chọn kích thước ô khó; truy vấn phải xét nhiều ô |
| R-tree | Bounding box của đối tượng hình học | Hợp với vùng, đường, polygon và GIS | Có thể chồng lấn nhánh, cần quản lý split |
| Range tree | Cấu trúc nhiều tầng theo thứ tự tọa độ | Cận truy vấn trực giao mạnh hơn trong một số chiều | Bộ nhớ và xây dựng lớn hơn |

K-d tree lưu điểm; nếu dữ liệu là hình học có diện tích như polygon hoặc đường, R-tree thường là mô hình phù hợp hơn vì nó chỉ mục bounding box của cả đối tượng.

## 13. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Cắt tỉa khi bounding box chỉ vừa chạm biên truy vấn | Bỏ sót điểm nằm trên biên | Với miền đóng, chỉ loại khi `max < lower` hoặc `min > upper` |
| Chỉ kiểm tra trục chia tại nút mà không xét cây con | Có thể bỏ sót điểm ở vùng có tọa độ trùng | Dùng bounding box bao toàn cây con |
| Chọn median nhưng cho rằng mọi nhánh tách rời hình học | Hai nhánh có thể chồng lấn khi tọa độ trùng | Phân biệt cân bằng số nút với chất lượng phân hoạch |
| Không cập nhật bounding box sau thay đổi | Cắt tỉa sai, làm mất kết quả | Recompute từ điểm nút và bounding box hai con |
| Không cập nhật `subtree_size` | Range count trả số lượng sai | Duy trì `1 + size(left) + size(right)` |
| Gộp điểm trùng ngoài ý muốn | Mất bản ghi hoặc trọng số | Giữ mỗi bản ghi riêng hoặc định nghĩa rõ phép gộp |
| Cho rằng range query luôn `O(log n + k)` | Cận không đúng cho k-d tree tổng quát | Nêu rõ số chiều, phân bố và cận truy vấn |
| Dùng k-d tree cho số chiều rất cao mà không benchmark | Hiệu quả cắt tỉa giảm | So sánh với scan, vectorized scan hoặc chỉ mục khác |
| Kỳ vọng thứ tự kết quả đã sắp xếp | Kết quả theo thứ tự duyệt cây | Sắp xếp riêng nếu API cần thứ tự |
| Dùng cây median tĩnh cho workload cập nhật liên tục | Cây có thể mất cân bằng và box lỏng | Buffer cập nhật và rebuild theo lô |

Khi kiểm tra một triển khai, nên so sánh kết quả cây k-d với quét tuyến tính trên nhiều miền ngẫu nhiên và các ca biên:

- Hộp không giao với điểm nào.
- Hộp bao toàn bộ dữ liệu.
- Hộp chỉ chạm một cạnh hoặc một góc.
- Hộp chứa một điểm duy nhất.
- Nhiều điểm trùng tọa độ.
- Tập điểm rỗng.
- Một chiều có tọa độ giống nhau ở mọi điểm.

## 14. Bài tập vận dụng

**Bài 1 — Truy vấn.** Với tập điểm trong ví dụ đầu bài, liệt kê các điểm thuộc hình chữ nhật `[4,8] × [2,6]`.

**Bài 2 — Bounding box.** Tính bounding box của các điểm `(2,3)`, `(5,4)`, `(4,7)`, `(7,2)`.

**Bài 3 — Cắt tỉa.** Bounding box `[2,7] × [2,7]` có giao với truy vấn `[10,12] × [1,5]` không? Nêu chiều đủ để kết luận.

**Bài 4 — Bao trọn.** Nếu bounding box của cây con nằm hoàn toàn trong miền truy vấn, `range_count` có thể làm gì?

**Bài 5 — Biên.** Với miền đóng `[4,8] × [2,6]`, điểm `(8,6)` có thuộc miền không? Vì sao điều kiện cắt tỉa dùng `<` và `>` thay vì `<=` và `>=`?

**Bài 6 — Cân bằng.** Vì sao chọn median theo số lượng điểm vẫn tạo cây có chiều cao `O(log n)` khi mọi điểm có cùng tọa độ `x`?

**Bài 7 — Độ phức tạp xây dựng.** Vì sao việc sắp xếp lại ở mỗi mức đệ quy tạo thời gian `O(n log² n)`?

**Bài 8 — Range reporting.** Nếu có `k` điểm trong miền, vì sao thời gian báo cáo không thể nhỏ hơn `Ω(k)`?

**Bài 9 — Range counting.** Metadata nào cho phép đếm nhanh khi cả bounding box của một cây con nằm trong truy vấn?

**Bài 10 — Số chiều.** Vì sao cây k-d thường suy giảm khi số chiều tăng?

**Bài 11 — Chọn cấu trúc.** Dữ liệu là các polygon trên bản đồ, không phải các điểm rời rạc. Vì sao R-tree thường phù hợp hơn k-d tree?

**Bài 12 — Cập nhật.** Đề xuất chiến lược cho tập điểm chủ yếu tĩnh nhưng thỉnh thoảng có batch thêm/xóa.

<details>
<summary>Gợi ý đáp án</summary>

1. `(5,4)`, `(5,4)` và `(7,2)`; điểm trùng được trả hai lần.
2. `[2,7] × [2,7]`.
3. Không. Theo trục `x`, `7 < 10`, nên hai hộp tách rời.
4. Cộng ngay `subtree_size` của nút mà không duyệt từng điểm để kiểm tra miền.
5. Có, vì cả hai tọa độ nằm đúng trên biên và miền là miền đóng. Chỉ loại khi có khoảng cách nghiêm ngặt; chạm biên vẫn là giao.
6. Median chia số lượng phần tử thành hai nửa gần bằng nhau; chiều cao phụ thuộc số nút mỗi nhánh chứ không phụ thuộc các tọa độ có phân biệt hay không.
7. Mỗi tầng xử lý tổng cộng `O(n)` phần tử, có `O(log n)` tầng; mỗi lời gọi sắp xếp các phần tử của nó, nên tổng chi phí là `O(n log² n)`.
8. Thuật toán phải xuất từng bản ghi trong kết quả; việc ghi `k` điểm cần ít nhất `Ω(k)` thời gian.
9. `subtree_size`, được duy trì bằng `1 + size(left) + size(right)`.
10. Bounding box dễ giao với truy vấn hơn, khiến nhiều nhánh không thể bị cắt tỉa; số nút phải thăm có thể tiến gần `n`.
11. R-tree chỉ mục bounding box của đối tượng hình học, phù hợp với polygon/đường/vùng có kích thước; k-d tree chủ yếu tổ chức điểm.
12. Giữ cây k-d nền, gom thay đổi vào buffer/delta, truy vấn cả hai và rebuild cây theo lô khi buffer lớn hoặc chất lượng cây giảm.

</details>

## 15. Ghi nhớ

**Cây k-d tăng tốc truy vấn miền chữ nhật bằng cách tổ chức điểm theo các trục và cắt tỉa cả cây con.** Bounding box của mỗi cây con cho biết vùng bao tất cả điểm bên dưới: không giao thì bỏ qua; nằm trọn trong truy vấn thì thu thập cả cây con hoặc cộng `subtree_size`; giao một phần thì kiểm tra nút và tiếp tục xuống hai nhánh.

Cây xây bằng median có chiều cao `O(log n)`, nhưng chiều cao cân bằng không bảo đảm bounding box luôn chặt. Với số chiều thấp và dữ liệu phù hợp, truy vấn có thể nhanh hơn quét tuyến tính; trong trường hợp xấu vẫn có thể thăm `Θ(n)` nút. Hãy xác định rõ miền đóng/mở, giữ điểm trùng theo đúng ngữ nghĩa dữ liệu, benchmark trên phân bố thực tế và cân nhắc rebuild theo lô khi dữ liệu thay đổi.
