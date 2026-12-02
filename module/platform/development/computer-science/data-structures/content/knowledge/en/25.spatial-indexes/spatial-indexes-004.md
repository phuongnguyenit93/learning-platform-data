# Cây k-d và lựa chọn trục chia

Khi lưu hàng nghìn điểm trên mặt phẳng hoặc trong không gian nhiều chiều, duyệt toàn bộ điểm cho mỗi truy vấn có thể tốn `O(n)`. **Cây k-d (k-dimensional tree)** là cây tìm kiếm nhị phân phân hoạch không gian theo từng tọa độ. Mỗi node chọn một trục, dùng tọa độ trên trục đó để chia tập điểm thành hai phần. Nhờ các phép chia này, truy vấn vùng và tìm láng giềng gần nhất có thể bỏ qua nhiều điểm không liên quan.

Một quyết định quan trọng khi xây cây là **chọn trục chia nào ở mỗi node**. Có thể luân phiên trục theo độ sâu, chọn trục có khoảng biến thiên lớn nhất, hoặc chọn trục có phương sai lớn nhất. Trục chia ảnh hưởng hình dạng các vùng không gian và khả năng cắt tỉa truy vấn; cách chọn tốt phụ thuộc phân bố dữ liệu và loại truy vấn. Để cây cân bằng theo số điểm, thường chọn điểm trung vị trên trục đã chọn làm điểm phân chia.

Bài thuộc chương **Chỉ mục không gian** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **cây k-d và lựa chọn trục chia**, bao gồm xây dựng median-split, truy vấn hộp chữ nhật, nearest neighbor, bounding box và các đánh đổi theo số chiều.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cây k-d phân hoạch tập điểm nhiều chiều như thế nào.
2. Mô tả bất biến phân hoạch tại một node theo trục chia.
3. Phân biệt lựa chọn trục cyclic, largest spread và largest variance.
4. Giải thích vì sao median split cân bằng số điểm tốt hơn midpoint split trong nhiều phân bố.
5. Xử lý tọa độ trùng và điểm nằm đúng trên mặt phẳng chia.
6. Xây dựng cây k-d tĩnh bằng median split.
7. Dùng bounding box để cắt tỉa truy vấn vùng và nearest neighbor.
8. Phân tích chi phí xây dựng, bộ nhớ, truy vấn kỳ vọng và trường hợp xấu.
9. Nhận diện ảnh hưởng của số chiều, đơn vị đo và phân bố dữ liệu.
10. So sánh cây k-d với quét tuyến tính, grid index, R-tree và các chỉ mục không gian khác.

## 2. Bài toán chỉ mục không gian

Giả sử một ứng dụng lưu tọa độ của các địa điểm:

```text
P = {
    (2, 3), (5, 4), (9, 6), (4, 7),
    (8, 1), (7, 2), (6, 5)
}
```

Ứng dụng có thể cần trả lời:

- Tìm tất cả điểm nằm trong một hộp chữ nhật.
- Tìm điểm gần vị trí người dùng nhất.
- Tìm các điểm gần một tọa độ trong bán kính cho trước.
- Lọc các điểm nằm trong một vùng bản đồ.

Nếu duyệt mọi điểm, một truy vấn cần O(n) phép kiểm tra. Cây k-d tổ chức điểm theo các phép chia tọa độ để loại bỏ toàn bộ một nhánh khi biết chắc nhánh đó không thể chứa kết quả.

## 3. Không gian k chiều và trục tọa độ

Một điểm trong không gian k chiều là vector:

\[
p=(p_0,p_1,\ldots,p_{k-1}).
\]

Ví dụ:

- k=1: một số trên đường thẳng.
- k=2: điểm (x,y) trên mặt phẳng.
- k=3: điểm (x,y,z) trong không gian.
- k>3: vector đặc trưng trong không gian nhiều chiều.

Mỗi node của cây k-d chọn một trục axis thuộc [0,k). Tọa độ của điểm trên trục đó quyết định điểm thuộc phía trái hay phía phải của phép chia.

Trong bài, cây dùng một điểm tại mỗi node. Cách triển khai thực tế cũng có thể dùng bucket leaf chứa nhiều điểm để giảm số node và chi phí quản lý.

## 4. Bất biến phân hoạch của cây k-d

Với node v lưu điểm p và trục chia a, cách định nghĩa cơ bản là:

- Các điểm ở cây con trái có tọa độ trên trục a không lớn hơn p[a].
- Các điểm ở cây con phải có tọa độ trên trục a không nhỏ hơn p[a].

Khi tọa độ không trùng, điều này tương đương chia thành hai phía nhỏ hơn và lớn hơn p[a]. Khi có tọa độ bằng nhau, cần quy ước tie-break để phân phối điểm giữa hai nhánh mà không làm mất điểm. Vì thế, với tọa độ trùng, hai phía hình học có thể cùng chạm mặt phẳng chia.

Mọi điểm trong một subtree còn phải thỏa các ràng buộc từ tất cả node tổ tiên. Trục chia thường thay đổi theo từng node, vì vậy cây k-d không phải BST thông thường theo một thứ tự toàn cục duy nhất.

## 5. Ví dụ phân hoạch trên mặt phẳng

Xét các điểm:

```text
(2,3), (5,4), (9,6), (4,7), (8,1), (7,2), (6,5)
```

Nếu node gốc chọn trục x và điểm trung vị (6,5), ta chia:

- Bên trái: các điểm có x không lớn hơn 6, ngoại trừ điểm gốc.
- Bên phải: các điểm có x không nhỏ hơn 6, ngoại trừ điểm gốc.

Các node con lại chọn trục khác, ví dụ y, rồi tiếp tục chia tập điểm tương ứng. Trên mặt phẳng, mỗi node tạo một đường thẳng đứng hoặc ngang; các đường này chia mặt phẳng thành những vùng hình chữ nhật lồng nhau.

```text
                   x = 6
                     |
       x < 6         |         x > 6
                     |
       các điểm      |        các điểm
       bên trái      |        bên phải

Ở node tiếp theo, trục có thể đổi sang y:
       y < y_split / y > y_split
```

Trong cây k-d, các mặt phẳng chia không nhất thiết phải tạo thành lưới đều. Chúng phụ thuộc tập điểm tại từng subtree và chiến lược chọn trục.

## 6. Chọn trục chia: ba chiến lược thường gặp

Tại một node, gọi S là tập điểm trong subtree và k là số chiều.

### 6.1. Luân phiên trục (cyclic)

Chọn:

\[
axis=depth\bmod k.
\]

Ví dụ trong 2D:

```text
depth 0: x
depth 1: y
depth 2: x
depth 3: y
...
```

Ưu điểm:

- Rất đơn giản và rẻ để tính.
- Dễ xây dựng và tái tạo cấu trúc.
- Phù hợp khi các chiều có phân bố tương đối đồng đều.

Hạn chế:

- Có thể chia theo một chiều gần như không biến thiên.
- Không thích ứng với dữ liệu kéo dài chủ yếu theo một hướng.

### 6.2. Trục có khoảng biến thiên lớn nhất (largest spread)

Với mỗi chiều j, tính:

\[
spread_j=\max_{p\in S}p_j-\min_{p\in S}p_j.
\]

Chọn:

\[
axis=\arg\max_j spread_j.
\]

Ý tưởng là chia theo chiều mà các điểm trải rộng nhất trong subtree hiện tại. Cách này thường tạo các vùng phân hoạch có kích thước phù hợp hơn khi dữ liệu kéo dài theo một số chiều nhất định.

Ưu điểm:

- Thích ứng với hình dạng dữ liệu tại từng subtree.
- Tránh chia theo chiều gần như không thay đổi khi chiều khác có phạm vi lớn.

Hạn chế:

- Một điểm ngoại lai có thể làm spread tăng mạnh và chi phối lựa chọn.
- Đơn vị đo khác nhau có thể làm so sánh spread thiếu ý nghĩa.

### 6.3. Trục có phương sai lớn nhất (largest variance)

Với mỗi chiều j, tính trung bình:

\[
\mu_j=\frac{1}{|S|}\sum_{p\in S}p_j
\]

và phương sai:

\[
variance_j=\frac{1}{|S|}\sum_{p\in S}(p_j-\mu_j)^2.
\]

Chọn chiều có phương sai lớn nhất. Phương sai đo mức độ phân tán quanh trung bình, thay vì chỉ nhìn hai giá trị cực trị.

Ưu điểm:

- Có thể phản ánh tốt chiều phân tán của phần lớn dữ liệu.
- Không chỉ phụ thuộc vào hai đầu mút cực trị.

Hạn chế:

- Vẫn nhạy với outlier vì bình phương độ lệch.
- Phải tính thêm trung bình và phương sai.
- Nếu thang đo khác nhau, chiều có đơn vị lớn có thể luôn thắng.

## 7. So sánh cách chọn trục

| Chiến lược | Tiêu chí | Chi phí chọn trục tại subtree | Phù hợp khi |
|---|---|---:|---|
| Cyclic | depth mod k | O(1) | Các chiều tương đối đồng đều, muốn cách làm đơn giản |
| Largest spread | max-min lớn nhất | O(km) với m điểm trong subtree | Muốn thích ứng với phạm vi dữ liệu |
| Largest variance | Phương sai lớn nhất | O(km) | Muốn xét phân tán quanh trung bình |

Không có một chiến lược luôn tốt nhất. Chọn trục ảnh hưởng đến hình dạng bounding box và số nhánh có thể bị loại khi truy vấn. Nên đánh giá bằng workload thật: phân bố điểm, kích thước vùng truy vấn, số truy vấn nearest neighbor và số chiều.

## 8. Chọn median hay midpoint để chia điểm?

Sau khi chọn trục, ta còn phải chọn vị trí chia.

**Median split:** sắp xếp điểm theo tọa độ trên trục rồi chọn điểm trung vị làm node. Hai subtree có số điểm gần bằng nhau.

**Midpoint split:** chọn trung điểm giữa tọa độ nhỏ nhất và lớn nhất:

\[
split=\frac{\min p_a+\max p_a}{2}.
\]

Sau đó phân phối điểm theo hai phía của mặt phẳng này.

Median split thường cân bằng chiều cao theo số node. Midpoint split có thể tạo một nhánh rất lớn và một nhánh rỗng nếu dữ liệu tập trung về một phía. Ngược lại, midpoint có thể phù hợp khi cần phân hoạch theo các ô không gian có kích thước hình học nhất định.

Trong bài, ta chọn median split để bảo đảm số điểm mỗi subtree giảm gần một nửa, kể cả khi mật độ điểm không đồng đều.

## 9. Vì sao median split tạo cây cân bằng?

Với n điểm theo thứ tự sắp xếp trên trục, chọn phần tử giữa làm node:

- Cây con trái có khoảng floor(n/2) điểm.
- Cây con phải có khoảng floor((n-1)/2) điểm.

Do đó chiều cao thỏa quan hệ gần:

\[
H(n)=1+H(\lfloor n/2\rfloor),
\]

nên:

\[
H(n)=O(\log n).
\]

Tính cân bằng này nói về **số node trên đường đi**, không bảo đảm các vùng không gian có diện tích hoặc thể tích bằng nhau. Nếu nhiều tọa độ trùng, median vẫn có thể chia số điểm cân bằng nhờ tie-break, nhưng hai vùng hình học có thể chồng lên mặt phẳng chia.

## 10. Xử lý tọa độ trùng và điểm trên mặt phẳng chia

Giả sử nhiều điểm có cùng tọa độ x=5. Nếu chỉ dùng điều kiện nhỏ hơn 5 và lớn hơn 5, các điểm bằng 5 không thuộc nhánh nào. Cần quy định rõ:

- Sắp xếp theo (coordinate_on_axis, full_point) để có thứ tự xác định.
- Chọn median theo thứ tự này.
- Các điểm đứng trước median vào trái; các điểm đứng sau median vào phải.
- Về hình học, điểm ở cả hai nhánh có thể có tọa độ trục bằng tọa độ node.

Khi truy vấn, phải dùng điều kiện bao gồm mặt phẳng chia ở cả hai phía nếu query có thể chạm tọa độ đó. Nếu dùng điều kiện nghiêm ngặt sai, có thể bỏ sót các điểm trùng tọa độ.

Nếu dữ liệu có rất nhiều điểm trùng hoàn toàn, có thể gom chúng thành một điểm duy nhất kèm count hoặc danh sách ID để giảm số node.

Nếu cần tìm chính xác một điểm, có thể dùng cùng thứ tự tổng hợp (tọa độ trên trục hiện tại, rồi toàn bộ vector) để quyết định nhánh khi tọa độ trục bằng nhau. Nếu chỉ so sánh tọa độ trục mà không có tie-break, khi query nằm đúng trên mặt phẳng chia thì có thể phải tìm cả hai nhánh.

## 11. Xây dựng cây k-d tĩnh

Thuật toán xây dựng đệ quy:

1. Nếu tập điểm rỗng, trả node rỗng.
2. Chọn trục theo chiến lược.
3. Sắp xếp điểm theo tọa độ trên trục và tie-break bằng toàn bộ vector.
4. Chọn median làm điểm tại node.
5. Xây cây con trái từ nửa trước median.
6. Xây cây con phải từ nửa sau median.
7. Tính bounding box của subtree từ điểm node và bounding box của hai con.

Mã giả:

```text
BUILD(points, depth):
    if points is empty:
        return NIL

    axis = CHOOSE-AXIS(points, depth)
    sort points by (point[axis], point)

    mid = length(points) // 2
    node.point = points[mid]
    node.axis = axis

    node.left = BUILD(points[0:mid], depth + 1)
    node.right = BUILD(points[mid+1:], depth + 1)

    node.bbox = BOUNDING-BOX(node.point, node.left, node.right)
    return node
```

Việc lưu bounding box là một dạng **tăng cường node**: mỗi node có thêm thông tin bao phủ mọi điểm trong subtree. Metadata này giúp truy vấn loại bỏ cả subtree bằng một phép kiểm tra hộp.

## 12. Bounding box của subtree

Với node quản lý một tập điểm S, bounding box là:

\[
B(S)=\prod_{j=0}^{k-1}
[\min_{p\in S}p_j,\ \max_{p\in S}p_j].
\]

Nó lưu hai vector:

- bbox_min[j]: tọa độ nhỏ nhất của subtree ở chiều j.
- bbox_max[j]: tọa độ lớn nhất của subtree ở chiều j.

Khi kết hợp node với hai con:

\[
bbox\_min[j]=\min(point[j],left.min[j],right.min[j])
\]

và tương tự dùng max cho bbox_max.

Bounding box không nhất thiết khớp chính xác vùng phân hoạch theo các mặt phẳng chia; nó là hình hộp trục song song nhỏ nhất chứa mọi điểm trong subtree. Hộp càng chặt, khả năng cắt tỉa càng tốt.

## 13. Truy vấn vùng (orthogonal range query)

Cho hộp truy vấn:

\[
Q=\prod_{j=0}^{k-1}[low_j,high_j].
\]

Ta muốn tìm mọi điểm nằm trong hộp này. Với mỗi node:

1. Nếu bounding box của subtree không giao hộp truy vấn, bỏ qua toàn bộ subtree.
2. Nếu điểm tại node nằm trong hộp, thêm điểm vào kết quả.
3. Tiếp tục kiểm tra hai subtree còn lại.

Hai hộp không giao nếu tồn tại chiều j mà:

\[
bbox\_max[j]<low_j
\quad\text{hoặc}\quad
bbox\_min[j]>high_j.
\]

Nếu không có chiều nào tách rời, hai hộp có thể giao nhau và subtree cần được xét tiếp.

Mã giả:

```text
RANGE-QUERY(node, low, high, result):
    if node is NIL:
        return

    if node.bbox does not intersect [low, high]:
        return

    if low[j] <= node.point[j] <= high[j] for every j:
        append node.point to result

    RANGE-QUERY(node.left, low, high, result)
    RANGE-QUERY(node.right, low, high, result)
```

Với m điểm kết quả, truy vấn thường được mô tả theo kiểu output-sensitive: thời gian phụ thuộc số node đã thăm cộng số kết quả. Trong phân tích chuẩn của cây k-d cân bằng dùng quy tắc phân hoạch thích hợp cho truy vấn hộp trực giao, cận thường gặp là O(n^(1-1/k)+m) dưới các giả định hình học tương ứng. Không nên mặc định cận này áp dụng cho mọi heuristic chọn trục thích ứng; với dữ liệu và truy vấn cụ thể, số node thực sự được thăm mới quyết định chi phí. Worst-case vẫn có thể là O(n) nếu hộp truy vấn buộc phải xét gần như toàn bộ cây.

## 14. Tìm láng giềng gần nhất (nearest neighbor)

Cho query q, cần tìm điểm p trong tập sao cho khoảng cách Euclid nhỏ nhất:

\[
\operatorname{dist}^2(p,q)=
\sum_{j=0}^{k-1}(p_j-q_j)^2.
\]

Ta dùng khoảng cách bình phương để tránh tính căn trong các bước so sánh.

Chiến lược:

1. Bắt đầu ở root, kiểm tra điểm tại node và cập nhật ứng viên tốt nhất.
2. Tính khoảng cách từ q tới bounding box của mỗi subtree.
3. Thăm subtree có cận dưới khoảng cách nhỏ hơn trước.
4. Nếu cận dưới của subtree còn lại lớn hơn khoảng cách tốt nhất hiện tại, bỏ qua subtree đó.
5. Nếu không, tiếp tục tìm trong subtree.

Khoảng cách bình phương từ điểm q tới bounding box [lo,hi]:

\[
d^2(q,B)=\sum_j
\begin{cases}
(lo_j-q_j)^2,&q_j<lo_j\\
(q_j-hi_j)^2,&q_j>hi_j\\
0,&lo_j\le q_j\le hi_j.
\end{cases}
\]

Đây là cận dưới: không điểm nào trong subtree có thể gần q hơn khoảng cách từ q tới hộp bao phủ subtree.

## 15. Cắt tỉa nearest neighbor bằng mặt phẳng chia

Ngay cả khi không lưu bounding box, mặt phẳng chia tại node cũng cho một cận dưới. Nếu node chia theo chiều a tại tọa độ s, khoảng cách từ query tới mặt phẳng là:

\[
|q_a-s|.
\]

Với khoảng cách Euclid, nếu bình phương khoảng cách này lớn hơn khoảng cách ứng viên tốt nhất, nhánh ở phía bên kia mặt phẳng không thể chứa điểm tốt hơn và có thể bỏ qua.

Bounding box thường cho cận dưới mạnh hơn vì xét tất cả các chiều, còn mặt phẳng chia chỉ xét một chiều tại node hiện tại. Dù vậy, bounding box cần thêm bộ nhớ và công sức cập nhật khi cây thay đổi.

## 16. Ví dụ range query và nearest neighbor

Với tập điểm:

```text
(2,3), (5,4), (9,6), (4,7), (8,1), (7,2), (6,5)
```

Truy vấn hộp:

\[
[4,7]\times[2,7]
\]

trả về:

```text
(5,4), (4,7), (7,2), (6,5)
```

Truy vấn nearest neighbor tại:

\[
q=(6,4.5)
\]

điểm gần nhất là (6,5), với khoảng cách 0.5.

Trong thực tế, cây không cần duyệt mọi điểm. Nó dùng bounding box để loại subtree nằm ngoài hộp truy vấn hoặc có cận dưới khoảng cách đã lớn hơn ứng viên hiện tại.

## 17. Cài đặt Python: xây dựng cây k-d và chọn trục

Code sau hỗ trợ ba chiến lược:

- cyclic: luân phiên theo độ sâu.
- spread: chọn chiều có max-min lớn nhất trong subtree.
- variance: chọn chiều có phương sai lớn nhất trong subtree.

Mỗi node lưu một điểm, trục chia, hai con và bounding box. Cây được xây tĩnh từ tập điểm; cập nhật động không nằm trong phạm vi cài đặt này.

```python
from math import sqrt


class _KDNode:
    __slots__ = (
        "point", "axis", "left", "right", "bbox_min", "bbox_max"
    )

    def __init__(self, point, axis):
        self.point = point
        self.axis = axis
        self.left = None
        self.right = None
        self.bbox_min = point
        self.bbox_max = point


class KDTree:
    def __init__(self, points, axis_strategy="spread"):
        if axis_strategy not in {"cyclic", "spread", "variance"}:
            raise ValueError("unknown axis strategy")

        normalized = [tuple(point) for point in points]
        self.axis_strategy = axis_strategy
        self.dimension = len(normalized[0]) if normalized else 0

        if self.dimension == 0 and normalized:
            raise ValueError("points must have at least one dimension")
        if any(len(point) != self.dimension for point in normalized):
            raise ValueError("all points must have the same dimension")

        self.root = self._build(normalized, depth=0)

    def _choose_axis(self, points, depth):
        if self.axis_strategy == "cyclic":
            return depth % self.dimension

        if self.axis_strategy == "spread":
            spreads = [
                max(point[j] for point in points)
                - min(point[j] for point in points)
                for j in range(self.dimension)
            ]
            return max(range(self.dimension), key=spreads.__getitem__)

        variances = []
        for j in range(self.dimension):
            mean = sum(point[j] for point in points) / len(points)
            variance = sum(
                (point[j] - mean) ** 2 for point in points
            ) / len(points)
            variances.append(variance)
        return max(range(self.dimension), key=variances.__getitem__)

    def _build(self, points, depth):
        if not points:
            return None

        axis = self._choose_axis(points, depth)
        ordered = sorted(points, key=lambda point: (point[axis], point))
        middle = len(ordered) // 2

        node = _KDNode(ordered[middle], axis)
        node.left = self._build(ordered[:middle], depth + 1)
        node.right = self._build(ordered[middle + 1:], depth + 1)
        self._pull_bbox(node)
        return node

    def _pull_bbox(self, node):
        low = list(node.point)
        high = list(node.point)

        for child in (node.left, node.right):
            if child is None:
                continue
            for j in range(self.dimension):
                low[j] = min(low[j], child.bbox_min[j])
                high[j] = max(high[j], child.bbox_max[j])

        node.bbox_min = tuple(low)
        node.bbox_max = tuple(high)

    def _check_query_point(self, point):
        point = tuple(point)
        if len(point) != self.dimension:
            raise ValueError("query dimension does not match the tree")
        return point

    def range_query(self, low, high):
        low = self._check_query_point(low)
        high = self._check_query_point(high)
        if any(low[j] > high[j] for j in range(self.dimension)):
            raise ValueError("lower bound exceeds upper bound")

        result = []

        def visit(node):
            if node is None:
                return

            for j in range(self.dimension):
                if (node.bbox_max[j] < low[j]
                        or node.bbox_min[j] > high[j]):
                    return

            if all(
                low[j] <= node.point[j] <= high[j]
                for j in range(self.dimension)
            ):
                result.append(node.point)

            visit(node.left)
            visit(node.right)

        visit(self.root)
        return result

    def nearest(self, query):
        query = self._check_query_point(query)
        if self.root is None:
            return None

        best_point = None
        best_distance2 = float("inf")

        def box_distance2(node):
            total = 0
            for j in range(self.dimension):
                if query[j] < node.bbox_min[j]:
                    delta = node.bbox_min[j] - query[j]
                    total += delta * delta
                elif query[j] > node.bbox_max[j]:
                    delta = query[j] - node.bbox_max[j]
                    total += delta * delta
            return total

        def point_distance2(point):
            return sum(
                (point[j] - query[j]) ** 2
                for j in range(self.dimension)
            )

        def visit(node):
            nonlocal best_point, best_distance2
            if node is None or box_distance2(node) > best_distance2:
                return

            distance2 = point_distance2(node.point)
            if distance2 < best_distance2:
                best_point = node.point
                best_distance2 = distance2

            children = [
                child for child in (node.left, node.right)
                if child is not None
            ]
            children.sort(key=box_distance2)
            for child in children:
                if box_distance2(child) <= best_distance2:
                    visit(child)

        visit(self.root)
        return best_point, sqrt(best_distance2)
```

Code dùng bounding box đóng để cắt tỉa. Khi query chạm đúng biên hộp, subtree vẫn được xét vì điều kiện loại bỏ dùng nhỏ hơn và lớn hơn, không loại các trường hợp bằng nhau.

## 18. Sử dụng và so sánh chiến lược trục

```python
points = [
    (2, 3), (5, 4), (9, 6), (4, 7),
    (8, 1), (7, 2), (6, 5),
]

cyclic_tree = KDTree(points, axis_strategy="cyclic")
spread_tree = KDTree(points, axis_strategy="spread")
variance_tree = KDTree(points, axis_strategy="variance")

print(sorted(spread_tree.range_query((4, 2), (7, 7))))
# [(4, 7), (5, 4), (6, 5), (7, 2)]

print(spread_tree.nearest((6, 4.5)))
# ((6, 5), 0.5)
```

Ba cây chứa cùng tập điểm và trả cùng kết quả chính xác. Khác biệt nằm ở hình dạng cây, bounding box của subtree và số node phải thăm. Để so sánh hiệu năng, hãy đo số node được thăm trên tập truy vấn đại diện thay vì chỉ so sánh chiều cao.

## 19. Độ phức tạp xây dựng

Đặt:

- n: số điểm.
- k: số chiều.

Với cách cài đặt minh họa, mỗi subtree được sắp xếp lại theo trục đã chọn. Ở một node có m điểm, sort tốn O(m log m) (bỏ qua hệ số so sánh vector), và việc chọn spread/variance tốn O(km).

Do mỗi cấp có tổng số điểm trong các subtree là n và cây median có O(log n) cấp, cận đơn giản cho cách sort tại từng node là:

\[
O(k n\log^2 n)
\]

với chi phí so sánh và tính thống kê theo chiều được tính vào cận k.

Có thể giảm chi phí xây dựng bằng quickselect để tìm median kỳ vọng tuyến tính tại mỗi subtree, hoặc duy trì các danh sách điểm đã sắp theo từng chiều. Các kỹ thuật này phức tạp hơn nhưng có thể đạt O(k n log n) trong các mô hình xây dựng chuẩn.

Với cây lưu một node cho mỗi điểm và bounding box kích thước k ở mỗi node, bộ nhớ là O(kn) cho tọa độ và metadata, cộng O(n) liên kết node.

## 20. Độ phức tạp truy vấn và ảnh hưởng số chiều

| Thao tác | Trường hợp thuận lợi / thường gặp | Trường hợp xấu |
|---|---:|---:|
| Tìm kiếm điểm theo đường phân hoạch | O(log n) với cây cân bằng | O(n) nếu cần xác minh nhiều vùng hoặc cây mất cân bằng |
| Range query | Output-sensitive; thường tốt khi hộp nhỏ và cắt tỉa mạnh | O(n) |
| Nearest neighbor | Thường gần O(log n) trong không gian thấp chiều, phân bố thuận lợi | O(n) |
| Duyệt toàn bộ điểm | O(n) | O(n) |

Khi số chiều tăng, các bounding box thường trở nên kém chọn lọc: nhiều hộp con có thể giao vùng truy vấn hoặc có cận dưới khoảng cách nhỏ. Đây là một biểu hiện của **lời nguyền số chiều (curse of dimensionality)**. Với vector hàng trăm hoặc hàng nghìn chiều, quét tuyến tính hoặc chỉ mục gần đúng có thể nhanh hơn cây k-d.

Không nên quảng bá nearest neighbor của cây k-d là luôn O(log n). Cận này thường là kỳ vọng/thực nghiệm trong dữ liệu thấp chiều và truy vấn có khả năng cắt tỉa; worst-case vẫn tuyến tính.

## 21. Chuẩn hóa tọa độ và đơn vị đo

Giả sử dữ liệu có hai chiều:

- x: khoảng cách tính bằng mét, biến thiên từ 0 tới 100000.
- y: nhiệt độ, biến thiên từ 10 tới 40.

Largest spread gần như luôn chọn x, một phần vì đơn vị và thang đo. Điều đó có thể không phản ánh cấu trúc dữ liệu mà ứng dụng quan tâm.

Một số lựa chọn:

1. Chuẩn hóa riêng từng chiều khi mục tiêu là làm các thang đo có thể so sánh.
2. Dùng spread tương đối spread_j / scale_j với scale_j được định nghĩa theo miền dữ liệu.
3. Chọn metric và phép biến đổi tọa độ theo ý nghĩa bài toán.
4. Dùng chiến lược cyclic nếu không muốn axis selection phụ thuộc thang đo.

Lưu ý: chuẩn hóa tọa độ cũng làm thay đổi khoảng cách Euclid nếu dùng tọa độ đã chuẩn hóa cho nearest neighbor. Nếu chỉ muốn thay đổi trục chia, cần phân biệt phép chọn axis với metric dùng để đánh giá khoảng cách.

## 22. Outlier và phân bố lệch

Largest spread chỉ xét cực trị. Một điểm ngoại lai ở xa có thể khiến một chiều được chọn liên tục, dù phần lớn điểm nằm trong một vùng hẹp.

Largest variance xét toàn bộ độ lệch bình phương nên cũng nhạy với outlier, dù nó không chỉ phụ thuộc hai đầu mút.

Các cách giảm ảnh hưởng:

- Dùng percentile hoặc robust scale thay cho min/max khi chọn axis.
- Chuẩn hóa dữ liệu theo miền có ý nghĩa.
- Chọn cyclic hoặc chiến lược trộn giữa cyclic và largest spread.
- Đo hiệu quả cắt tỉa trên các truy vấn thật.

Không có lựa chọn trục chỉ dựa vào thống kê dữ liệu nào bảo đảm truy vấn nhanh cho mọi workload. Truy vấn vùng nhỏ, nearest neighbor và truy vấn hộp lớn có thể ưu tiên hình dạng phân hoạch khác nhau.

## 23. Bucket leaf và cập nhật động

Thay vì lưu một điểm ở mọi node, một cây k-d có thể dừng khi subtree chỉ còn tối đa B điểm và lưu chúng trong một bucket leaf. Điều này giảm số node, giảm overhead con trỏ và cho phép quét tuyến tính một bucket nhỏ.

Lựa chọn B là đánh đổi:

- B nhỏ: nhiều node hơn, cắt tỉa chi tiết hơn.
- B lớn: ít node hơn, nhưng mỗi leaf phải quét nhiều điểm hơn.

Cây k-d median-split thường được xây tĩnh. Chèn/xóa động có thể làm cây mất cân bằng hoặc khiến bounding box ngày càng lỏng. Các hệ thống có thể:

- Chèn vào leaf rồi chia leaf khi vượt ngưỡng.
- Theo dõi độ lệch và xây lại subtree.
- Dùng cấu trúc động chuyên biệt hoặc chỉ mục khác nếu cập nhật liên tục.

Việc xây lại định kỳ là một chiến lược phổ biến khi số lần cập nhật không quá lớn so với số truy vấn.

## 24. So sánh với các chỉ mục không gian khác

| Cấu trúc | Cách tổ chức | Điểm mạnh | Hạn chế |
|---|---|---|---|
| Quét tuyến tính | Duyệt mọi điểm | Đơn giản, hiệu quả với tập nhỏ hoặc số chiều cao | Mỗi truy vấn O(n) |
| Grid index | Chia không gian thành ô đều | Tốt cho dữ liệu phân bố và truy vấn phù hợp kích thước ô | Mật độ lệch gây bucket quá lớn/nhỏ |
| K-d tree | Chia đệ quy theo từng trục tọa độ | Range query và nearest neighbor tốt trong không gian thấp chiều | Hiệu năng giảm khi số chiều cao hoặc phân bố khó |
| R-tree | Nhóm đối tượng theo bounding rectangles | Phù hợp dữ liệu không gian có hình dạng/extent, ví dụ hình học và bản đồ | Overlap giữa các bounding box có thể làm truy vấn thăm nhiều nhánh |
| Ball tree | Phân hoạch bằng các vùng hình cầu | Có thể phù hợp với một số metric và dữ liệu phân cụm | Xây dựng và cắt tỉa phụ thuộc metric, phân bố |

Chọn chỉ mục theo dữ liệu và truy vấn, không chỉ theo tên cấu trúc. K-d tree thường là lựa chọn tự nhiên cho điểm trong không gian thấp chiều; R-tree thường phù hợp với đối tượng có bounding box như đường, vùng hoặc hình học bản đồ.

## 25. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Dùng cùng một trục ở mọi node | Cây không khai thác đủ các chiều | Dùng cyclic hoặc chiến lược thích ứng |
| Chọn trục theo toàn bộ dữ liệu ở mọi node | Bỏ qua phân bố riêng của subtree | Tính spread/variance trên tập điểm hiện tại |
| Nhầm median split với midpoint split | Đánh giá sai tính cân bằng | Median cân bằng số điểm; midpoint chia theo tọa độ |
| Chỉ dùng điều kiện nghiêm ngặt khi có tọa độ trùng | Bỏ mất điểm nằm trên mặt phẳng | Tie-break và quy ước inclusive rõ ràng |
| Cắt tỉa hộp khi chỉ chạm biên | Bỏ sót điểm nằm đúng biên truy vấn | Chỉ loại khi hai hộp thực sự rời nhau |
| Chọn largest spread khi đơn vị khác nhau | Một chiều áp đảo do thang đo | Chuẩn hóa hoặc chọn tiêu chí phù hợp |
| Tin largest variance miễn nhiễm outlier | Outlier vẫn có thể chi phối bình phương độ lệch | Dùng robust scale hoặc đo trên workload |
| Chỉ kiểm tra chiều cao cây | Không biết bounding box có cắt tỉa tốt | Đo số node thăm và số điểm kết quả |
| Khẳng định nearest neighbor luôn O(log n) | Đánh giá thấp worst-case | Ghi rõ expected/typical và worst-case O(n) |
| Bỏ qua curse of dimensionality | Cây có thể chậm hơn quét tuyến tính | Benchmark theo số chiều và phân bố |
| Không cập nhật bounding box sau thay đổi cây | Cắt tỉa sai, có thể bỏ sót kết quả | Recompute metadata khi rebuild/update |
| Dùng khoảng cách sau chuẩn hóa ngoài ý muốn | Thay đổi ý nghĩa gần nhất | Tách axis heuristic khỏi metric nghiệp vụ |

## 26. Bài tập vận dụng

**Bài 1 — Trục cyclic.** Với không gian 3 chiều, node ở depth 5 chọn trục nào theo cyclic?

**Gợi ý:** 5 mod 3 = 2, tức chiều thứ ba nếu đánh số từ 0.

**Bài 2 — Largest spread.** Một subtree có spread theo ba chiều lần lượt là 4, 12, 7. Chọn trục nào?

**Gợi ý:** Chiều thứ hai, có spread 12.

**Bài 3 — Median.** Có 9 điểm trong subtree. Median split tạo hai subtree có bao nhiêu điểm nếu node giữ điểm median?

**Gợi ý:** 4 điểm bên trái, 4 điểm bên phải.

**Bài 4 — Midpoint.** Vì sao midpoint split có thể tạo cây lệch khi điểm tập trung về một phía?

**Gợi ý:** Mặt phẳng ở giữa miền tọa độ không bảo đảm hai phía chứa số điểm tương đương.

**Bài 5 — Duplicate.** Nếu nhiều điểm có cùng tọa độ trên trục chia, làm sao phân phối chúng mà không mất điểm?

**Gợi ý:** Tie-break bằng toàn bộ vector hoặc ID; query phải xét cả phía có thể chạm mặt phẳng.

**Bài 6 — Range query.** Khi nào có thể bỏ qua toàn bộ subtree dựa trên bounding box?

**Gợi ý:** Khi tồn tại một chiều mà bbox của subtree nằm hoàn toàn ngoài khoảng truy vấn.

**Bài 7 — Nearest neighbor.** Vì sao khoảng cách từ query tới bbox là cận dưới cho mọi điểm trong subtree?

**Gợi ý:** Mọi điểm của subtree nằm trong bbox; khoảng cách tới tập điểm không thể nhỏ hơn khoảng cách tới hộp bao phủ.

**Bài 8 — Complexity.** Worst-case nearest neighbor của k-d tree là bao nhiêu?

**Gợi ý:** O(n) khi phải thăm gần như mọi node.

**Bài 9 — Số chiều.** Vì sao k-d tree thường kém chọn lọc khi số chiều tăng?

**Gợi ý:** Bounding box của nhiều subtree có thể giao vùng truy vấn hoặc có cận khoảng cách thấp.

**Bài 10 — Outlier.** Largest spread và largest variance có điểm yếu gì?

**Gợi ý:** Cả hai đều có thể bị điểm ngoại lai chi phối.

**Bài 11 — Bounding box.** Nếu subtree thay đổi mà bbox không được cập nhật, truy vấn có thể sai theo cách nào?

**Gợi ý:** Bbox cũ có thể loại nhầm subtree chứa điểm mới hoặc không còn phản ánh vùng thực.

**Bài 12 — Chọn cấu trúc.** Dữ liệu là các polygon và vùng địa lý có extent, chỉ mục nào thường đáng cân nhắc?

**Gợi ý:** R-tree vì nó quản lý các bounding rectangle của đối tượng.

## 27. Checklist thiết kế cây k-d

Trước khi xây cây, hãy xác định:

1. **Dimension:** dữ liệu có bao nhiêu chiều và tất cả điểm có cùng số chiều?
2. **Axis strategy:** cyclic, largest spread hay largest variance phù hợp?
3. **Subtree statistics:** thống kê trục được tính trên toàn tập hay từng subtree?
4. **Split position:** dùng median hay midpoint?
5. **Balance:** median có chia số điểm gần bằng nhau?
6. **Duplicates:** tọa độ trùng và điểm trên mặt phẳng được xử lý ra sao?
7. **Tie-break:** có thứ tự xác định khi tọa độ trục bằng nhau?
8. **Bounding box:** mỗi node có bbox chính xác cho toàn subtree?
9. **Range query:** điều kiện giao hộp có giữ lại trường hợp chạm biên?
10. **Nearest neighbor:** cận dưới khoảng cách được tính theo metric nào?
11. **Scale:** đơn vị các chiều có so sánh được khi chọn trục?
12. **Outliers:** spread/variance có bị ngoại lai chi phối?
13. **Dimension:** số chiều có đủ thấp để cắt tỉa hiệu quả?
14. **Updates:** cây tĩnh, rebuild định kỳ hay hỗ trợ cập nhật động?
15. **Benchmark:** đã đo số node thăm trên workload thực?
16. **Alternative:** grid, R-tree, ball tree hay quét tuyến tính có phù hợp hơn?

## 28. Tổng kết

**Cây k-d tổ chức điểm nhiều chiều bằng cách chia không gian đệ quy theo một trục tọa độ tại mỗi node.** Median split chọn điểm trung vị trên trục đã chọn để giữ số điểm hai subtree gần cân bằng. Trục có thể luân phiên theo độ sâu, hoặc được chọn thích ứng theo largest spread hay largest variance. Mỗi chiến lược có ưu và nhược điểm riêng; không có lựa chọn tốt nhất cho mọi dữ liệu.

Các bất biến phân hoạch phải xử lý rõ tọa độ trùng và điểm nằm trên mặt phẳng chia. Lưu bounding box cho mỗi subtree là một cách tăng cường node, giúp cắt tỉa range query và nearest neighbor bằng cận hình học. Cây k-d cân bằng thường hữu ích cho truy vấn không gian thấp chiều, nhưng truy vấn vẫn có worst-case O(n) và hiệu năng có thể suy giảm khi số chiều tăng.

Khi chọn trục, hãy xét phân bố tại từng subtree, thang đo và outlier; khi chọn cấu trúc, hãy xét loại đối tượng và workload. **Cân bằng theo số điểm, chất lượng phân hoạch không gian và khả năng cắt tỉa truy vấn là ba yếu tố liên quan nhưng không đồng nhất.**
