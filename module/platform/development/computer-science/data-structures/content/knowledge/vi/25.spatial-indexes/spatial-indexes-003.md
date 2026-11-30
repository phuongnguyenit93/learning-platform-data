# Quadtree, octree và phân chia không gian theo vùng

Quadtree và octree là các cấu trúc cây chia miền không gian thành những vùng nhỏ hơn. **Quadtree** chia một ô hai chiều thành bốn ô con; **octree** chia một khối ba chiều thành tám khối con. Mỗi nút biểu diễn một vùng, còn dữ liệu được lưu tại lá hoặc tại nút phù hợp với quy ước của biến thể.

Ý tưởng quan trọng là chỉ chia sâu ở những vùng có nhiều dữ liệu. Những vùng trống hoặc thưa có thể giữ ở mức lớn, còn vùng đông điểm được chia nhỏ để giới hạn số đối tượng cần kiểm tra trong một ô. Cách phân chia thích nghi này giúp truy vấn theo vị trí hoặc hình chữ nhật thường hiệu quả trong dữ liệu không gian phân bố tương đối đều.

Quadtree và octree không tự bảo đảm mọi truy vấn đều O(log n). Nếu nhiều điểm trùng tọa độ, tập trung trong một vùng nhỏ hoặc dữ liệu có hình dạng bất lợi, cây có thể sâu hoặc một lá vẫn chứa nhiều bản ghi. Vì vậy implementation thực tế cần quy tắc biên nhất quán, bucket capacity, giới hạn độ sâu và cách xử lý đối tượng cắt qua nhiều vùng.

Bài thuộc chương **Chỉ mục không gian** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này tập trung vào point-region quadtree dạng bucket, mở rộng ý tưởng sang octree, truy vấn vùng, tìm điểm gần nhất và các quyết định khi lập chỉ mục đối tượng có kích thước.

## 1. Vì sao cần chia không gian thành vùng?

Một danh sách điểm có thể trả lời truy vấn đơn giản bằng cách kiểm tra từng điểm. Ví dụ, để tìm mọi điểm trong hình chữ nhật R, ta quét toàn bộ n điểm và kiểm tra tọa độ:

\[
O(n)
\]

Khi dữ liệu lớn và có nhiều truy vấn không gian, ta muốn loại bỏ nhanh các vùng chắc chắn không chứa kết quả. Một cây phân vùng không gian tổ chức điểm theo các ô:

- Nếu ô không giao truy vấn, bỏ qua toàn bộ cây con.
- Nếu ô nằm hoàn toàn trong truy vấn, có thể lấy toàn bộ dữ liệu hoặc summary của ô.
- Nếu ô giao một phần, tiếp tục xét các ô con.

Đây là nguyên tắc **spatial pruning**. Cấu trúc cây cung cấp các hộp giới hạn (bounding boxes) để biết nơi nào có thể chứa kết quả.

### 1.1. Ví dụ trực quan

Giả sử một bản đồ hình vuông được chia thành bốn vùng:

~~~text
+-------------------+-------------------+
|                   |                   |
|     Tây Bắc       |      Đông Bắc     |
|                   |                   |
+-------------------+-------------------+
|                   |                   |
|     Tây Nam       |      Đông Nam     |
|                   |                   |
+-------------------+-------------------+
~~~

Nếu một truy vấn chỉ quan tâm vùng Đông Bắc, ta không cần kiểm tra các điểm nằm trong ba vùng còn lại. Nếu vùng Đông Bắc có quá nhiều điểm, ta có thể tiếp tục chia riêng vùng đó thành bốn vùng nhỏ hơn.

## 2. Quadtree là gì?

Quadtree là cây phân vùng miền hai chiều. Mỗi nút nội bộ có tối đa bốn con, thường tương ứng:

1. Tây Nam (SW).
2. Đông Nam (SE).
3. Tây Bắc (NW).
4. Đông Bắc (NE).

Một nút lưu hình chữ nhật hoặc hình vuông biểu diễn vùng mà nó quản lý. Khi chia, ta lấy trung điểm theo trục x và y:

\[
m_x=(x_{min}+x_{max})/2,\qquad
m_y=(y_{min}+y_{max})/2.
\]

Bốn vùng con được tạo bằng cách kết hợp hai nửa trái/phải và hai nửa dưới/trên.

### 2.1. Point-region quadtree và bucket quadtree

Có nhiều biến thể quadtree. Hai lựa chọn thường gặp:

- **Point-region quadtree (PR quadtree):** miền không gian được chia theo trung điểm hình học, độc lập với vị trí điểm cụ thể. Nút lá chứa điểm hoặc tham chiếu tới điểm.
- **Bucket PR quadtree:** một lá giữ tối đa một số điểm cố định. Khi vượt sức chứa, lá được chia thành bốn con và các điểm được phân phối lại.

Bài dùng bucket PR quadtree. Cách này tránh việc một nút nội bộ phải lưu một điểm làm pivot như point quadtree kiểu khác. Mọi điểm nằm ở lá; nút nội bộ chỉ điều hướng theo vùng.

Một biến thể khác là **region quadtree** dùng để biểu diễn ảnh hoặc vùng có thuộc tính đồng nhất: một ô chỉ được chia khi nó chứa nhiều trạng thái khác nhau. Không nên nhầm biến thể này với cây bucket lưu tập điểm.

### 2.2. Khi nào một lá được chia?

Một lá thường được chia khi:

- Số điểm vượt bucket_capacity.
- Độ sâu chưa đạt max_depth.
- Vùng còn đủ lớn để chia theo số học tọa độ.

Nếu nhiều điểm có cùng tọa độ, chúng luôn đi vào cùng một nhánh. Nếu không có giới hạn độ sâu, việc chia có thể tiếp tục mãi mà không tách được các điểm. max_depth giúp kết thúc quá trình; lá ở độ sâu tối đa có thể chứa nhiều hơn capacity.

Một số implementation còn dùng min_cell_size hoặc dừng khi trung điểm không còn phân biệt được hai biên do độ chính xác số thực.

## 3. Quy ước biên và phân phối điểm

Một điểm nằm đúng trên đường chia phải được đưa vào **chính xác một** ô con. Nếu không có quy tắc nhất quán, cùng một điểm có thể xuất hiện hai lần hoặc bị bỏ sót khi chia.

Bài dùng quy ước:

- Nếu x < mx, điểm thuộc nửa trái; nếu x >= mx, thuộc nửa phải.
- Nếu y < my, điểm thuộc nửa dưới; nếu y >= my, thuộc nửa trên.

Do đó:
- Điểm đúng trên đường dọc giữa được đưa sang phía phải.
- Điểm đúng trên đường ngang giữa được đưa lên phía trên.
- Điểm đúng tại giao hai đường giữa thuộc ô Đông Bắc.

Vùng hình học của các ô con được ghi bằng các biên đóng để việc kiểm tra giao hình chữ nhật đơn giản. Các hộp con có thể chạm nhau tại đường biên, nhưng quy tắc định tuyến bảo đảm mỗi điểm chỉ được lưu trong một lá.

### 3.1. Miền gốc và điểm nằm trên biên ngoài

Ta cần xác định miền gốc trước khi chèn. Bài dùng hộp:

\[
[x_{min},x_{max}]\times[y_{min},y_{max}]
\]

và cho phép điểm nằm trên cả bốn biên ngoài. Điểm có tọa độ nằm ngoài miền gốc bị từ chối.

Nếu hệ thống dùng miền nửa mở hoặc tọa độ địa lý đã chuẩn hóa, có thể chọn quy ước khác; điều quan trọng là chèn, tìm kiếm và kiểm tra vùng phải cùng một quy tắc.

## 4. Bất biến của bucket quadtree

Một bucket quadtree hợp lệ cần giữ:

1. Mỗi nút biểu diễn một hộp không gian hợp lệ.
2. Lá có children = None và chứa các bản ghi điểm.
3. Nút nội bộ có đúng bốn con và không chứa điểm trực tiếp trong implementation của bài.
4. Hộp của bốn con khớp với phép chia trung điểm của hộp cha.
5. Mỗi điểm nằm trong hộp của lá đang chứa nó.
6. Mỗi điểm được định tuyến qua từng tổ tiên đúng theo quy tắc < midpoint ở trái/dưới và >= midpoint ở phải/trên.
7. Mỗi bản ghi được lưu đúng một lần; hai bản ghi có tọa độ giống nhau vẫn có thể là hai đối tượng riêng.
8. Lá không vượt capacity nếu vẫn còn khả năng chia và chưa đạt max_depth.
9. Không có chu trình hoặc nút con được chia sẻ bởi nhiều cha.

Bất biến số 6 là điều kiện mạnh hơn việc chỉ kiểm tra điểm nằm trong hộp lá. Vì hộp hình học kề nhau cùng có thể chứa đường biên, validator cần kiểm tra điểm đã đi vào đúng nhánh theo quy tắc phân vùng.

## 5. Cấu trúc octree trong không gian ba chiều

Octree mở rộng quadtree sang ba chiều. Mỗi nút biểu diễn một khối hộp (thường là cube) và chia theo trung điểm của x, y, z:

\[
m_x=(x_{min}+x_{max})/2,\quad
m_y=(y_{min}+y_{max})/2,\quad
m_z=(z_{min}+z_{max})/2.
\]

Mỗi tọa độ có hai lựa chọn: thấp hơn midpoint hoặc lớn hơn/bằng midpoint. Tổng số vùng con là:

\[
2^3=8.
\]

Với d chiều, phép chia tương tự tạo tối đa 2^d vùng con.

### 5.1. Tám octant

Có thể đặt tên tám vùng bằng tổ hợp thấp/cao của ba trục:

| Octant | x | y | z |
| --- | --- | --- | --- |
| 000 | thấp | thấp | thấp |
| 001 | cao | thấp | thấp |
| 010 | thấp | cao | thấp |
| 011 | cao | cao | thấp |
| 100 | thấp | thấp | cao |
| 101 | cao | thấp | cao |
| 110 | thấp | cao | cao |
| 111 | cao | cao | cao |

Một cách tính index là dùng bit:
- Bit 0 biểu diễn phía cao theo x.
- Bit 1 biểu diễn phía cao theo y.
- Bit 2 biểu diễn phía cao theo z.

Nếu trục nằm đúng midpoint, quy tắc >= đưa điểm về phía cao trên trục đó.

### 5.2. Quadtree và octree khác nhau ở đâu?

| Đặc điểm | Quadtree | Octree |
| --- | --- | --- |
| Số chiều | 2D | 3D |
| Số vùng con tối đa | 4 | 8 |
| Trung điểm | x, y | x, y, z |
| Ví dụ dữ liệu | Bản đồ, ảnh, điểm 2D | Đám mây điểm, voxel, vật thể 3D |
| Một cấp sâu hơn | Ô nhỏ hơn theo hai trục | Khối nhỏ hơn theo ba trục |
| Nhánh mỗi nút | 4 | 8 |

Octree tăng số con trên mỗi nút và thường tăng bộ nhớ cho mỗi nút nội bộ. Nó phù hợp khi dữ liệu thật sự có chiều thứ ba; dùng octree cho dữ liệu phẳng có thể lãng phí nhiều vùng.

## 6. Tìm điểm và truy vấn vùng

### 6.1. Point location

Để tìm điểm có tọa độ (x,y):

1. Kiểm tra điểm nằm trong miền gốc.
2. Tại mỗi nút nội bộ, tính midpoint và xác định một trong bốn con.
3. Đi xuống cho tới lá.
4. So sánh các điểm trong bucket của lá để tìm bản ghi trùng tọa độ.

Chi phí là O(depth + bucket_size). Với bucket capacity nhỏ và cây có độ sâu phù hợp, thao tác thường nhanh. Nếu nhiều điểm trùng tọa độ hoặc dừng ở max_depth, bucket có thể lớn hơn capacity.

### 6.2. Range query

Truy vấn hình chữ nhật:

\[
Q=[q_{xmin},q_{xmax}]\times[q_{ymin},q_{ymax}].
\]

Với mỗi node:
- Nếu hộp node không giao Q, bỏ qua.
- Nếu là lá, kiểm tra từng điểm trong bucket.
- Nếu là nút nội bộ, đệ quy vào các con có hộp giao Q.

Một điểm được trả về nếu:

\[
q_{xmin}\le x\le q_{xmax}
\quad\text{và}\quad
q_{ymin}\le y\le q_{ymax}.
\]

Nếu truy vấn chứa toàn bộ hộp của một node và ứng dụng chỉ cần count/sum, có thể lưu aggregate tại node để trả kết quả mà không đi xuống lá. Nếu cần liệt kê từng điểm, vẫn phải xuất các bản ghi bên dưới.

### 6.3. Vì sao range query có thể nhanh?

Một truy vấn nhỏ trong vùng dữ liệu phân bố tương đối đều thường chỉ giao một phần nhỏ các ô. Những vùng nằm ngoài truy vấn bị loại bỏ sớm, thay vì quét toàn bộ n điểm.

Tuy vậy, một truy vấn rất lớn, dữ liệu tập trung ở một vùng hoặc nhiều ô giao truy vấn có thể buộc thuật toán thăm phần lớn cây. Độ phức tạp phụ thuộc hình học, phân bố dữ liệu và hình dạng truy vấn.

## 7. Truy vấn láng giềng gần nhất

Quadtree và octree có thể hỗ trợ tìm điểm gần nhất bằng **branch and bound**:

1. Bắt đầu với một ứng viên tốt nhất và khoảng cách d_best.
2. Tính cận dưới khoảng cách từ điểm truy vấn tới từng hộp node.
3. Nếu cận dưới lớn hơn hoặc bằng d_best, node không thể chứa điểm tốt hơn; bỏ qua.
4. Nếu node là lá, tính khoảng cách chính xác tới các điểm trong bucket.
5. Nếu node nội bộ, xét các con theo thứ tự cận dưới tăng dần để nhanh tìm được ứng viên tốt.
6. Cập nhật d_best khi tìm thấy điểm gần hơn.

Với điểm q=(qx,qy) và hộp [xmin,xmax] × [ymin,ymax], khoảng cách Euclid bình phương tối thiểu từ q tới hộp được tính bằng:

\[
dx=\max(xmin-qx,0,qx-xmax),
\]

\[
dy=\max(ymin-qy,0,qy-ymax),
\]

\[
d_{min}^2=dx^2+dy^2.
\]

Dùng khoảng cách bình phương tránh phép căn bậc hai khi chỉ cần so sánh. Đây là cận dưới an toàn vì mọi điểm trong hộp có khoảng cách ít nhất bằng khoảng cách tới hộp.

Quadtree không tự bảo đảm nearest-neighbor O(log n). Trong trường hợp xấu, thuật toán vẫn có thể phải kiểm tra O(n) điểm.

## 8. Cài đặt Python: bucket point-region quadtree

Ví dụ sau xây dựng quadtree cho các điểm 2D:

- Miền gốc là (xmin, ymin, xmax, ymax).
- Mỗi lá giữ tối đa bucket_capacity điểm trước khi chia.
- Điểm đúng midpoint được đưa sang nửa phải hoặc nửa trên.
- Các điểm trùng tọa độ vẫn được lưu thành các bản ghi riêng.
- max_depth giới hạn việc chia khi dữ liệu trùng hoặc quá gần nhau.

~~~python
import math


class QuadNode:
    __slots__ = ("bounds", "points", "children")

    def __init__(self, bounds):
        self.bounds = bounds
        self.points = []
        self.children = None


class PointQuadtree:
    def __init__(self, bounds, bucket_capacity=8, max_depth=24):
        xmin, ymin, xmax, ymax = bounds

        if not (xmin < xmax and ymin < ymax):
            raise ValueError("miền gốc phải có chiều rộng và cao dương")
        if (
            not isinstance(bucket_capacity, int)
            or isinstance(bucket_capacity, bool)
            or bucket_capacity < 1
        ):
            raise ValueError("bucket_capacity phải là số nguyên dương")
        if (
            not isinstance(max_depth, int)
            or isinstance(max_depth, bool)
            or max_depth < 0
        ):
            raise ValueError("max_depth phải là số nguyên không âm")

        self.root = QuadNode((xmin, ymin, xmax, ymax))
        self.bucket_capacity = bucket_capacity
        self.max_depth = max_depth
        self.size = 0

    @staticmethod
    def _point_in_bounds(point, bounds):
        x, y = point
        xmin, ymin, xmax, ymax = bounds
        return xmin <= x <= xmax and ymin <= y <= ymax

    @staticmethod
    def _can_split(bounds):
        xmin, ymin, xmax, ymax = bounds
        mx = (xmin + xmax) / 2
        my = (ymin + ymax) / 2

        # Tránh chia khi số thực không tạo được midpoint bên trong.
        return xmin < mx < xmax and ymin < my < ymax

    @staticmethod
    def _child_index(point, bounds):
        x, y = point
        xmin, ymin, xmax, ymax = bounds
        mx = (xmin + xmax) / 2
        my = (ymin + ymax) / 2

        east = x >= mx
        north = y >= my

        # SW=0, SE=1, NW=2, NE=3.
        return (2 if north else 0) + (1 if east else 0)

    @staticmethod
    def _child_bounds(bounds):
        xmin, ymin, xmax, ymax = bounds
        mx = (xmin + xmax) / 2
        my = (ymin + ymax) / 2

        return [
            (xmin, ymin, mx, my),  # SW
            (mx, ymin, xmax, my),  # SE
            (xmin, my, mx, ymax),  # NW
            (mx, my, xmax, ymax),  # NE
        ]

    @staticmethod
    def _intersects(a, b):
        ax0, ay0, ax1, ay1 = a
        bx0, by0, bx1, by1 = b

        return not (
            ax1 < bx0 or bx1 < ax0
            or ay1 < by0 or by1 < ay0
        )

    def _split_leaf(self, node, depth):
        old_points = node.points
        node.points = []
        child_boxes = self._child_bounds(node.bounds)
        node.children = [QuadNode(box) for box in child_boxes]

        for point in old_points:
            index = self._child_index(point, node.bounds)
            self._insert(
                node.children[index],
                point,
                depth + 1,
            )

    def _insert(self, node, point, depth):
        if node.children is not None:
            index = self._child_index(point, node.bounds)
            self._insert(node.children[index], point, depth + 1)
            return

        node.points.append(point)

        if (
            len(node.points) > self.bucket_capacity
            and depth < self.max_depth
            and self._can_split(node.bounds)
        ):
            self._split_leaf(node, depth)

    def insert(self, point):
        if len(point) != 2:
            raise ValueError("điểm phải có hai tọa độ")

        x, y = point
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError("tọa độ phải hữu hạn")

        point = (x, y)
        if not self._point_in_bounds(point, self.root.bounds):
            raise ValueError("điểm nằm ngoài miền gốc")

        self._insert(self.root, point, 0)
        self.size += 1

    def _query(self, node, query_bounds, result):
        if not self._intersects(node.bounds, query_bounds):
            return

        if node.children is None:
            qxmin, qymin, qxmax, qymax = query_bounds

            for x, y in node.points:
                if qxmin <= x <= qxmax and qymin <= y <= qymax:
                    result.append((x, y))
            return

        for child in node.children:
            if self._intersects(child.bounds, query_bounds):
                self._query(child, query_bounds, result)

    def range_query(self, query_bounds):
        qxmin, qymin, qxmax, qymax = query_bounds

        if qxmin > qxmax or qymin > qymax:
            raise ValueError("hình chữ nhật truy vấn không hợp lệ")

        result = []
        self._query(self.root, query_bounds, result)
        return result

    def validate(self):
        def visit(node, depth, path):
            if node.children is None:
                if (
                    len(node.points) > self.bucket_capacity
                    and depth < self.max_depth
                    and self._can_split(node.bounds)
                ):
                    return None

                for point in node.points:
                    if not self._point_in_bounds(point, node.bounds):
                        return None

                    for parent_bounds, expected_index in path:
                        actual_index = self._child_index(
                            point, parent_bounds
                        )
                        if actual_index != expected_index:
                            return None

                return len(node.points)

            if node.points:
                return None
            if len(node.children) != 4:
                return None
            if depth >= self.max_depth or not self._can_split(node.bounds):
                return None

            expected_boxes = self._child_bounds(node.bounds)
            total = 0

            for index, child in enumerate(node.children):
                if child.bounds != expected_boxes[index]:
                    return None

                child_result = visit(
                    child,
                    depth + 1,
                    path + [(node.bounds, index)],
                )
                if child_result is None:
                    return None

                total += child_result

            return total

        counted = visit(self.root, 0, [])
        return counted is not None and counted == self.size
~~~

### 8.1. Vì sao nút nội bộ không giữ điểm?

Implementation chọn quy ước mọi điểm nằm ở lá. Khi một lá vượt capacity, nó được thay bằng bốn nút con và mọi điểm cũ được phân phối lại. Nhờ vậy:
- Range query chỉ cần kiểm tra điểm tại lá.
- Mỗi điểm có một vị trí duy nhất.
- Nút nội bộ chỉ làm nhiệm vụ phân vùng và điều hướng.

Một số biến thể cho phép lưu đối tượng tại nút nội bộ, đặc biệt khi đối tượng cắt qua nhiều ô. Khi đó truy vấn phải kiểm tra cả đối tượng tại nút hiện tại lẫn các cây con.

### 8.2. Vì sao cần max_depth?

Nếu có nhiều bản ghi cùng tọa độ, tất cả luôn đi vào cùng một con sau mỗi lần chia. Không có phép chia hình học nào tách được chúng. max_depth bảo đảm thuật toán kết thúc và giữ các bản ghi trùng trong bucket ở mức sâu nhất.

## 9. Ví dụ chèn và truy vấn vùng

~~~python
points = [
    (2, 3),
    (5, 12),
    (10, 4),
    (14, 13),
    (8, 8),
    (8, 8),  # Bản ghi trùng tọa độ vẫn được giữ riêng.
]

tree = PointQuadtree(
    bounds=(0, 0, 16, 16),
    bucket_capacity=1,
    max_depth=8,
)

for point in points:
    tree.insert(point)

assert tree.size == 6
assert tree.validate()

# Hình chữ nhật đóng [0,9] x [0,9].
found = tree.range_query((0, 0, 9, 9))
assert len(found) == 3
assert found.count((8, 8)) == 2

# Chỉ lấy các điểm ở phía trên và bên phải.
upper_right = tree.range_query((8, 8, 16, 16))
assert len(upper_right) == 3

# Truy vấn nằm ngoài miền dữ liệu.
assert tree.range_query((20, 20, 30, 30)) == []
~~~

Điểm (8,8) nằm đúng hai đường chia trung tâm của miền gốc. Quy tắc >= midpoint đưa cả hai bản ghi vào ô Đông Bắc. Vì đây là hai bản ghi riêng, truy vấn trả về tọa độ đó hai lần.

Các hộp con trong code dùng biên đóng và chạm nhau tại midpoint. Truy vấn có thể thăm thêm một ô chỉ chạm biên, nhưng điểm vẫn chỉ nằm trong một lá nhờ quy tắc định tuyến. Đây là đánh đổi đơn giản để code kiểm tra giao vùng dễ hiểu.

## 10. Lập chỉ mục đối tượng có kích thước

Điểm có một tọa độ nên được định tuyến vào đúng một ô. Đối tượng hình học thường có kích thước: đoạn thẳng, hình chữ nhật, polygon hoặc bounding box có thể cắt qua nhiều ô.

Có ba chiến lược phổ biến:

### 10.1. Sao chép vào mọi ô giao đối tượng

Một đối tượng được lưu trong mọi leaf cell mà bounding box của nó giao nhau.

Ưu điểm:
- Truy vấn vùng có thể tìm thấy đối tượng từ các ô giao truy vấn.
- Không cần đi lên tổ tiên để tìm đối tượng nằm vắt qua ranh giới.

Nhược điểm:
- Một đối tượng lớn có thể được lưu lặp ở rất nhiều ô.
- Kết quả truy vấn có thể chứa cùng object ID nhiều lần; cần deduplicate.
- Cập nhật/xóa phải loại bản sao ở mọi ô.

### 10.2. Lưu tại tổ tiên nhỏ nhất chứa trọn đối tượng

Nếu đối tượng cắt qua ranh giới của các con, lưu nó tại node cha thay vì đẩy xuống một con. Đây là cách tổ chức thường gặp trong các biến thể MX-CIF quadtree.

Ưu điểm:
- Mỗi đối tượng chỉ được lưu một lần.
- Không nhân bản đối tượng qua nhiều lá.

Nhược điểm:
- Truy vấn phải kiểm tra các đối tượng lưu tại những node nội bộ trên đường đi.
- Một node có thể chứa nhiều đối tượng lớn, làm tăng chi phí kiểm tra.

### 10.3. Loose quadtree

Loose quadtree mở rộng hộp quản lý của mỗi cell để đối tượng có thể di chuyển trong một vùng rộng hơn mà không cần tái phân loại liên tục.

Ưu điểm:
- Hữu ích cho mô phỏng vật thể chuyển động và broad-phase collision detection.
- Giảm số lần di chuyển đối tượng giữa các node.

Nhược điểm:
- Hộp các node có thể chồng lấn.
- Truy vấn cần xử lý nhiều ứng viên hơn.
- Quy tắc tránh trùng lặp và tính đúng đắn phức tạp hơn point quadtree.

Không nên dùng trực tiếp code point quadtree ở mục 8 cho polygon hoặc bounding box nếu chưa chọn rõ một trong các chiến lược này.

## 11. Xóa điểm và gộp vùng

Khi xóa một điểm khỏi bucket leaf:
1. Đi theo quy tắc midpoint tới lá chứa điểm.
2. Xóa đúng một bản ghi khớp; nếu có bản ghi trùng tọa độ, cần ID hoặc chính sách xóa một bản ghi.
3. Đi ngược lên các tổ tiên.
4. Nếu tổng số điểm trong bốn cây con không vượt capacity, có thể thu thập chúng về node cha và biến node cha thành lá.

Bước cuối gọi là **collapse/merge**. Nó giúp cây co lại sau khi dữ liệu bị xóa nhiều.

Để gộp đúng, phải:
- Thu thập tất cả bản ghi từ bốn cây con.
- Bảo đảm tổng số bản ghi <= bucket_capacity.
- Chỉ sau đó mới giải phóng hoặc bỏ liên kết tới các node con.
- Cập nhật size/count nếu node có metadata.

Một implementation có object ID nên xóa theo ID để tránh xóa nhầm một bản ghi khác có cùng tọa độ.

## 12. Độ phức tạp và giới hạn hiệu năng

Gọi:
- n là số bản ghi.
- h là độ sâu lớn nhất.
- k là số kết quả truy vấn.
- v là số node/vùng được thăm.

| Thao tác | Chi phí |
| --- | --- |
| Tìm leaf chứa điểm | O(h + bucket_size) |
| Chèn điểm | O(h) nếu không cần chia; khi chia còn phân phối lại tối đa một bucket trên mỗi mức |
| Range query | O(v + p_v), với p_v là số điểm trong các lá được thăm |
| Duyệt toàn bộ điểm | O(n + số node) |
| Bộ nhớ | O(n + số node) |

Nếu mọi lá được thăm đều bị chặn bởi bucket capacity C, thì p_v không vượt C lần số lá được thăm; với C cố định, chi phí truy vấn là O(v) cộng chi phí xuất kết quả. Trong code ở mục 8, lá tại max_depth có thể vượt capacity nên p_v là cách ghi tổng quát an toàn. Với phân bố tương đối đều và bucket capacity cố định, chiều sâu thường tăng theo log số điểm ở vùng đông, và truy vấn cục bộ thường loại bỏ phần lớn cây. Nhưng không có bảo đảm O(log n) worst-case cho quadtree cơ bản.

Worst-case có thể tiến gần O(n) khi:
- Tất cả điểm trùng tọa độ.
- Điểm tập trung dọc một đường hoặc trong một vùng rất nhỏ.
- Truy vấn bao phủ gần toàn bộ miền.
- Các bounding box lớn chồng lấn nhiều ô.
- Độ sâu bị giới hạn sớm khiến bucket lá chứa nhiều điểm.

Vì vậy cần đo phân bố dữ liệu và workload thực tế trước khi chọn quadtree/octree.

## 13. Cải thiện và biến thể

### 13.1. Lưu aggregate tại node

Nếu truy vấn thường hỏi số điểm, tổng trọng số hoặc một thống kê trên toàn bộ vùng, lưu summary tại mỗi node:

- count: số bản ghi trong subtree.
- sum_weight: tổng trọng số.
- min/max thuộc tính.
- bounding box của các đối tượng.

Sau insert/delete, cập nhật metadata trên đường đi. Nếu truy vấn bao phủ toàn bộ cell, trả summary trong O(1) tại node đó.

### 13.2. Morton code / Z-order

Có thể mã hóa vị trí bằng cách xen kẽ bit của tọa độ x và y (hoặc x, y, z). Mã Morton biến một vị trí nhiều chiều thành khóa một chiều, giúp:
- Sắp xếp điểm theo thứ tự không gian gần đúng.
- Tạo index trên B-tree hoặc sorted array.
- Xây dựng linear quadtree theo prefix của mã.

Morton order bảo toàn tính cục bộ ở mức tương đối nhưng không biến mọi vùng hình chữ nhật thành một đoạn liên tục duy nhất; một range query có thể cần nhiều khoảng mã.

### 13.3. Linear quadtree

Thay vì tạo object node và bốn con trỏ, linear quadtree lưu mã đường đi hoặc mã Morton của các cell đang hoạt động trong mảng/bảng đã sắp xếp.

Ưu điểm:
- Ít overhead con trỏ.
- Dễ lưu tuần tự và phân phối.
- Có locality tốt khi quét.

Nhược điểm:
- Tìm cha/con và cập nhật cần thao tác trên mã.
- Chèn/xóa có thể cần sắp xếp hoặc cập nhật nhiều phần tử.
- Cần quy ước depth/prefix rõ ràng.

### 13.4. So sánh với R-tree và k-d tree

- **R-tree:** phù hợp lập chỉ mục bounding box của đối tượng có kích thước; các node chứa nhiều hình chữ nhật giới hạn và có thể chồng lấn.
- **k-d tree:** phân chia theo một trục tại mỗi mức, thường dùng cho điểm và nearest-neighbor.
- **Quadtree/octree:** chia đồng thời các trục tại mỗi mức; vùng con có hình dạng đều, phù hợp dữ liệu raster, voxel và không gian phân cấp.
- **Spatial hash/grid:** ánh xạ cell sang bucket bằng hash; đơn giản và nhanh khi cell size phù hợp nhưng không tự thích nghi theo mật độ như quadtree.

Không có cấu trúc tốt nhất cho mọi dữ liệu. Hãy chọn theo kích thước đối tượng, phân bố điểm, kiểu truy vấn, tần suất cập nhật và yêu cầu bộ nhớ.

## 14. Những lỗi thường gặp

1. **Không định nghĩa miền gốc.** Điểm ngoài vùng có thể bị bỏ sót hoặc định tuyến không xác định.
2. **Không thống nhất điểm trên midpoint.** Một điểm có thể rơi vào hai ô hoặc không vào ô nào.
3. **Chia vô hạn khi nhiều điểm trùng tọa độ.** Cần max_depth hoặc min_cell_size.
4. **Dùng quadtree điểm cho đối tượng có diện tích mà không có chiến lược.** Đối tượng cắt qua nhiều ô sẽ bị bỏ sót hoặc nhân bản.
5. **Truy vấn không kiểm tra giao bounding box.** Phải prune vùng không thể chứa kết quả.
6. **Giả định mọi lá luôn không vượt bucket capacity.** Ở max_depth hoặc vùng không thể chia, lá có thể vượt capacity.
7. **Dùng hộp con chồng biên nhưng không có quy tắc định tuyến.** Hộp đóng có thể giao nhau ở midpoint; điểm vẫn phải thuộc một con duy nhất.
8. **Không deduplicate khi đối tượng được sao chép qua nhiều ô.** Một object có thể xuất hiện nhiều lần trong kết quả.
9. **Gộp node sau delete khi chưa đếm đủ bản ghi con.** Có thể làm mất dữ liệu.
10. **Cho rằng quadtree luôn có chiều cao O(log n).** Dữ liệu lệch hoặc trùng có thể tạo nhánh sâu.
11. **Dùng khoảng cách tới tâm cell làm cận dưới nearest-neighbor.** Cần khoảng cách tới hộp cell để cận dưới an toàn.
12. **Nhầm octree có tám con với quadtree có bốn con.** Số vùng tăng theo 2^d.
13. **Không kiểm tra NaN/infinity.** So sánh midpoint và biên có thể mất ý nghĩa.
14. **Chỉ kiểm tra điểm nằm trong hộp lá mà không kiểm tra đường định tuyến.** Điểm có thể bị đặt sai nhánh nhưng vẫn nằm trên biên giao nhau.
15. **Chọn cell size hoặc max_depth mà không đo workload.** Có thể tạo quá nhiều node hoặc bucket quá lớn.

## 15. Bài tập tự luyện và gợi ý

**Bài 1.** Một quadtree chia một hình vuông thành bốn vùng. Mỗi vùng tiếp tục chia thêm một lần. Có tối đa bao nhiêu vùng ở mức thứ hai?

*Gợi ý:* Mỗi vùng có bốn con, nên 4×4 = 16.

**Bài 2.** Với miền [0,16] × [0,16], midpoint là gì? Điểm (8,8) thuộc quadrant nào theo quy tắc bài?

*Gợi ý:* Midpoint là (8,8); vì dùng >= cho phía phải/trên, điểm thuộc NE.

**Bài 3.** Vì sao bucket quadtree cần max_depth?

*Gợi ý:* Nhiều điểm trùng tọa độ có thể tiếp tục đi vào cùng một con ở mọi mức.

**Bài 4.** Một truy vấn hình chữ nhật không giao bounding box của node. Thuật toán nên làm gì?

*Gợi ý:* Bỏ qua toàn bộ subtree đó.

**Bài 5.** Octree có bao nhiêu vùng con tại mỗi node nội bộ tối đa?

*Gợi ý:* Tám, tương ứng hai lựa chọn ở mỗi trong ba trục.

**Bài 6.** Một polygon cắt qua ba ô con. Nếu lưu polygon trong mọi ô giao, truy vấn cần xử lý vấn đề gì?

*Gợi ý:* Cùng object ID có thể xuất hiện nhiều lần; cần deduplicate và xóa/cập nhật mọi bản sao.

**Bài 7.** Vì sao range query quadtree không luôn O(log n)?

*Gợi ý:* Truy vấn có thể giao nhiều vùng hoặc dữ liệu tập trung, buộc thăm O(n) điểm/node.

**Bài 8.** Để tìm điểm gần nhất bằng branch and bound, vì sao dùng khoảng cách tới hộp thay vì tâm hộp?

*Gợi ý:* Khoảng cách tới hộp là cận dưới an toàn cho mọi điểm bên trong; khoảng cách tới tâm không có tính chất đó.

**Bài 9.** Khi xóa điểm, điều kiện nào cho phép collapse bốn con thành một lá?

*Gợi ý:* Tổng bản ghi trong bốn cây con không vượt bucket capacity.

**Bài 10.** Dữ liệu là hàng triệu bounding box lớn, chồng lấn mạnh. Có nên mặc định chọn quadtree không?

*Gợi ý:* Không. R-tree hoặc chiến lược lưu đối tượng tại tổ tiên có thể phù hợp hơn; cần xét mức chồng lấn và workload.

## 16. Ghi nhớ trọng tâm

- Quadtree chia miền 2D thành bốn vùng; octree chia miền 3D thành tám vùng.
- Bucket PR quadtree chia vùng theo midpoint và giữ các điểm ở lá.
- Mỗi điểm trên midpoint phải được định tuyến theo một quy tắc duy nhất; bài dùng < midpoint ở phía thấp và >= midpoint ở phía cao.
- Bucket capacity quyết định khi nào chia; max_depth ngăn chia vô hạn khi điểm trùng hoặc quá gần nhau.
- Range query prune node có bounding box không giao truy vấn; point location đi theo một nhánh đến lá.
- Nearest-neighbor có thể dùng branch and bound với khoảng cách tối thiểu tới hộp node làm cận dưới.
- Điểm được lưu ở một lá; đối tượng có kích thước cần chính sách nhân bản, lưu tại tổ tiên hoặc loose cells.
- Sau delete có thể collapse node nếu tổng dữ liệu con vừa sức chứa bucket.
- Quadtree/octree thường hữu ích cho dữ liệu phân bố tương đối đều nhưng không có bảo đảm O(log n) worst-case.
- Validator cần kiểm tra hộp con, đường định tuyến, điểm trong lá, capacity/depth và không có node dùng chung.
- R-tree, k-d tree, spatial hash/grid và linear quadtree là các lựa chọn khác tùy workload.

Quadtree và octree tăng tốc truy vấn không gian bằng cách tổ chức dữ liệu theo vùng và loại bỏ sớm những vùng không liên quan. Để cấu trúc đúng, hãy xác định miền gốc, quy tắc xử lý biên, điều kiện chia và cách lưu đối tượng cắt qua nhiều ô trước khi viết thuật toán.
