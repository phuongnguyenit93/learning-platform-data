# Tìm láng giềng gần nhất và cắt nhánh bằng cận khoảng cách

> **Chương:** Chỉ mục không gian
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Tìm láng giềng gần nhất (*nearest-neighbor search*) là bài toán tìm điểm dữ liệu gần một điểm truy vấn nhất theo một thước đo khoảng cách. Nếu quét toàn bộ tập dữ liệu, mỗi truy vấn phải tính khoảng cách tới mọi điểm. Chỉ mục không gian như KD-tree có thể giảm số điểm cần kiểm tra bằng cách nhóm các điểm vào những vùng bao (*bounding boxes*).

Kỹ thuật quan trọng là **cắt nhánh bằng cận dưới khoảng cách** (*distance-based branch and bound*). Với mỗi vùng, ta tính khoảng cách nhỏ nhất có thể từ điểm truy vấn tới vùng đó. Nếu cận dưới đã lớn hơn khoảng cách của ứng viên tốt nhất hiện tại, toàn bộ nhánh đó không thể cải thiện đáp án và có thể được bỏ qua.

Bài học xây dựng lập luận từ cận dưới, ngưỡng ứng viên, rồi áp dụng cho tìm một láng giềng và tìm k láng giềng gần nhất (k-NN). Phần cài đặt dùng KD-tree hai chiều làm ví dụ, nhưng nguyên lý cận khoảng cách áp dụng rộng hơn cho nhiều chỉ mục không gian trong phạm vi `COMPUTER_SCIENCE_DATA_STRUCTURES`.

Trong bức tranh cấu trúc dữ liệu rộng hơn — từ mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap đến đồ thị — bài này kết hợp bất biến của cây không gian với heap ưu tiên. Việc lựa chọn cấu trúc vẫn phải cân nhắc cả độ phức tạp thời gian lẫn bộ nhớ, thay vì chỉ nhìn độ cao cây.

## 1. Bài toán láng giềng gần nhất

Cho tập điểm dữ liệu `P={p1,p2,...,pn}`, mỗi điểm thuộc không gian d chiều, và điểm truy vấn `q`. Với hàm khoảng cách `d(q,p)`, nearest neighbor tìm điểm `p* = argmin d(q,p)` với `p` thuộc `P`.

Bài toán k-NN tìm `k` điểm có khoảng cách nhỏ nhất. Nếu chỉ cần khoảng cách của láng giềng thứ k, ta cần giá trị thứ k trong danh sách khoảng cách đã sắp xếp; nếu cần danh sách, cần quy định cách xử lý các điểm đồng khoảng cách.

### 1.1. Láng giềng hình học khác với đường đi ngắn nhất

Trong bài này, “gần” được xác định bởi tọa độ và một metric hình học, ví dụ Euclidean. Hai điểm gần nhau trong không gian tọa độ không nhất thiết có đường đi ngắn giữa chúng trong mạng đường phố hoặc đồ thị có trọng số. Với khoảng cách đường đi trên mạng, cần cận dưới phù hợp với metric mạng; không thể tự động thay bằng khoảng cách Euclidean.

### 1.2. Vì sao quét toàn bộ tốn kém?

Quét tuyến tính tính khoảng cách tới cả n điểm, tốn `O(nd)` nếu tính khoảng cách trong d chiều. Cách này đơn giản, chính xác và hữu ích làm mốc kiểm thử, nhưng có thể chậm khi dữ liệu lớn, có nhiều truy vấn và mỗi truy vấn chỉ cần một vài láng giềng.

Chỉ mục không gian không làm thay đổi đáp án; nó tổ chức dữ liệu để tránh tính khoảng cách cho những vùng chắc chắn không thể chứa điểm tốt hơn.

## 2. Bounding box của một nút

Một nút trong chỉ mục không gian đại diện cho một tập điểm con. Với dữ liệu hai chiều, ta có thể bao các điểm đó bằng hình chữ nhật:

`B = [xmin,xmax] x [ymin,ymax]`.

Trong d chiều, bounding box là tích các khoảng tọa độ: `B = [a1,b1] x [a2,b2] x ... x [ad,bd]`.

Điều kiện bắt buộc: **mọi điểm thuộc cây con phải nằm bên trong bounding box của nút**. Hình bao có thể rộng hơn tập điểm thực tế; điều đó làm cận yếu đi nhưng không làm mất tính đúng. Nếu box quá nhỏ và bỏ sót một điểm con, cận khoảng cách có thể lớn hơn khoảng cách thật và gây cắt nhánh sai.

### 2.1. Khoảng cách từ điểm tới một khoảng trên một trục

Trên một trục, xét tọa độ truy vấn `q_j` và khoảng `[a_j,b_j]`. Khoảng cách theo trục tới khoảng này là:

- `delta_j = a_j - q_j` nếu `q_j < a_j`;
- `delta_j = 0` nếu `a_j <= q_j <= b_j`;
- `delta_j = q_j - b_j` nếu `q_j > b_j`.

Có thể viết gọn: `delta_j = max(a_j - q_j, 0, q_j - b_j)`. Nếu tọa độ truy vấn nằm bên trong khoảng, khoảng cách theo trục bằng 0; nếu nằm ngoài, khoảng cách là tới biên gần nhất.

### 2.2. Cận dưới Euclidean

Với khoảng cách Euclidean, bình phương khoảng cách từ q tới điểm p là tổng các bình phương độ lệch trên từng trục. Cận dưới từ q tới box là:

`LB2_squared(q,B) = delta_1^2 + delta_2^2 + ... + delta_d^2`.

Khoảng cách chưa bình phương là căn bậc hai của tổng trên. Trong cài đặt, thường dùng bình phương để tránh căn bậc hai.

Với mọi điểm `p` nằm trong box, trên từng trục có `abs(q_j-p_j) >= delta_j`. Bình phương rồi cộng các trục cho thấy `distance2(q,p) >= LB2_squared(q,B)`. Do đó đây là cận dưới an toàn.

### 2.3. Ví dụ tính cận dưới

Điểm truy vấn `q=(2,3)` và bounding box `[5,8] x [1,4]`.

- Theo trục x, q nằm bên trái box nên `delta_x = 5-2 = 3`.
- Theo trục y, tọa độ 3 nằm trong `[1,4]` nên `delta_y = 0`.

Vì vậy `LB2_squared = 3^2 + 0^2 = 9`, tức cận Euclidean là 3. Mọi điểm trong box đều cách q ít nhất 3 đơn vị. Nếu ứng viên tốt nhất hiện tại cách q chỉ 2 đơn vị, toàn bộ cây con này chắc chắn không thể chứa đáp án tốt hơn.

Nếu q nằm bên trong box, mọi delta đều bằng 0 và cận dưới bằng 0. Điều đó không chứng minh có điểm dữ liệu ngay tại q; box chỉ là vùng bao và có thể chứa khoảng trống.

### 2.4. Cận dưới cho các metric khác

| Metric | Cận dưới từ điểm tới box |
|---|---|
| Manhattan (L1) | Tổng các delta theo trục |
| Euclidean (L2) | Căn bậc hai của tổng delta bình phương |
| Euclidean bình phương | Tổng delta bình phương |
| Chebyshev (L-infinity) | Delta lớn nhất trên mọi trục |
| Minkowski (Lp), p >= 1 | Căn bậc p của tổng delta mũ p |

Với Euclidean có trọng số `sqrt(sum(w_j * (q_j-p_j)^2))`, nếu mọi trọng số dương thì cận bình phương là `sum(w_j * delta_j^2)`.

Phải dùng cận phù hợp với đúng metric truy vấn. Không được so sánh cận Euclidean với ngưỡng Manhattan, hoặc so sánh khoảng cách bình phương với khoảng cách chưa bình phương. Với metric không tách theo trục, chẳng hạn một số metric Mahalanobis hay khoảng cách mạng đường đi, cần xây dựng và chứng minh một cận dưới riêng.

## 3. Cận dưới, ứng viên và ngưỡng cắt nhánh

Cắt nhánh dựa trên việc so sánh hai đại lượng:

- **Cận dưới của vùng:** mọi điểm trong vùng đều cách q ít nhất `LB(q,B)`.
- **Cận trên của đáp án hiện tại:** ta đã tìm được một điểm thật cách q một khoảng `D`; vì đó là ứng viên hợp lệ nên đáp án tối ưu không thể tệ hơn ứng viên này.

Với nearest neighbor, gọi khoảng cách ứng viên tốt nhất hiện tại là `tau`. Ta có thể loại vùng B nếu:

`LB(q,B) > tau`.

Với mọi điểm p trong cây con, `distance(q,p) >= LB(q,B) > tau`. Ta đã có một ứng viên ở khoảng cách tau, vì vậy không điểm nào trong cây con có thể thay thế ứng viên bằng kết quả tốt hơn.

### 3.1. k-NN dùng ngưỡng của ứng viên tệ nhất

Với k-NN, duy trì tối đa k ứng viên tốt nhất đã thấy. Khi chưa đủ k điểm, chưa có ngưỡng hữu ích để cắt theo khoảng cách. Khi đã đủ k điểm, gọi khoảng cách của ứng viên tệ nhất trong tập hiện tại là:

`tau = distance(q, worst_candidate)`.

Đây là khoảng cách của láng giềng thứ k tạm thời. Nếu `LB(q,B) > tau`, không điểm nào trong B có thể lọt vào top-k hiện tại.

Khi tìm thấy một điểm tốt hơn, thay ứng viên tệ nhất và ngưỡng tau có thể giảm. Ngưỡng giảm làm cho nhiều vùng hơn đủ điều kiện bị cắt.

### 3.2. Quy tắc bằng nhau và tie-breaking

Cần phân biệt hai yêu cầu:

- Nếu chỉ cần **bất kỳ k điểm** trong trường hợp đồng khoảng cách và không quan tâm thứ tự giữa các điểm bằng nhau, có thể dùng quy tắc tie phù hợp với hợp đồng đó.
- Nếu phải giữ điểm thắng theo tie-break xác định, hoặc trả mọi điểm đồng hạng, không được loại vùng chỉ vì cận bằng khoảng cách thứ k.

Quy tắc an toàn tổng quát là chỉ cắt khi `LB > tau`. Nếu `LB = tau`, vùng vẫn có thể chứa điểm cùng khoảng cách nhưng thắng theo tie-break, hoặc chứa một điểm đồng hạng cần trả về. Mã Python bên dưới sắp xếp kết quả theo cặp `(distance_squared, id)` và dùng bất đẳng thức nghiêm ngặt để không bỏ sót trường hợp bằng nhau.

Nếu yêu cầu trả **tất cả** điểm đồng hạng tại vị trí thứ k, kết quả có thể nhiều hơn k điểm. Một cách làm là tìm ngưỡng khoảng cách thứ k trước, sau đó thu thập mọi điểm có khoảng cách không vượt ngưỡng đó.

## 4. Hai chiến lược duyệt: depth-first và best-first

Cả hai chiến lược đều dùng cùng cận dưới; khác nhau ở thứ tự khám phá vùng.

### 4.1. Depth-first với nhánh gần trước

Tại một nút trong:

1. Tính cận dưới tới box của hai con.
2. Thăm con có cận dưới nhỏ hơn trước để sớm tìm ứng viên tốt.
3. Trước khi thăm con còn lại, tính lại ngưỡng từ tập ứng viên hiện tại.
4. Nếu cận dưới của con lớn hơn ngưỡng mới, bỏ qua con đó.

Ưu điểm là dùng ngăn xếp đệ quy đơn giản, không cần priority queue toàn cục. Việc thăm nhánh có vẻ gần trước thường làm ngưỡng giảm sớm, tăng khả năng cắt nhánh còn lại.

### 4.2. Best-first bằng hàng đợi ưu tiên

Best-first duy trì min-heap các nút chưa thăm, ưu tiên nút có cận dưới nhỏ nhất:

1. Đưa nút gốc vào frontier với khóa `LB(q,B_root)`.
2. Lấy nút có cận dưới nhỏ nhất.
3. Nếu đã có đủ k ứng viên và cận dưới nhỏ nhất lớn hơn ngưỡng tau, dừng toàn bộ quá trình.
4. Nếu nút là lá, tính khoảng cách thật tới các điểm trong lá và cập nhật tập ứng viên.
5. Nếu nút trong, tính cận dưới của các con rồi đưa những con còn có khả năng cải thiện kết quả vào frontier.

Vì frontier luôn được lấy theo cận dưới tăng dần, khi nút nhỏ nhất đã có cận lớn hơn tau thì mọi nút còn lại cũng lớn hơn tau. Dừng toàn cục là an toàn.

Best-first thường hữu ích khi muốn tìm ứng viên gần nhất sớm và dùng một ngưỡng toàn cục. Đổi lại, frontier cần thêm bộ nhớ và mỗi lần push/pop heap có chi phí logarithm.

## 5. Pseudocode cho nearest neighbor và k-NN

### 5.1. Một láng giềng gần nhất

```text
NEAREST(root, query):
    if root is NONE:
        return NONE

    best_point = NONE
    best_distance = INFINITY

    frontier = min_priority_queue()
    push(frontier, (lower_bound(query, root.box), root))

    while frontier is not empty:
        (lb, node) = pop_min(frontier)

        if lb > best_distance:
            break

        if node is a leaf:
            for point in node.points:
                d = distance(query, point)
                if d < best_distance:
                    best_distance = d
                    best_point = point
        else:
            for child in node.children:
                child_lb = lower_bound(query, child.box)
                if child_lb <= best_distance:
                    push(frontier, (child_lb, child))

    return best_point
```

Pseudocode giả định đã xác định chính sách tie. Nếu muốn kết quả xác định theo id, khi so sánh ứng viên cần so cả cặp (distance, id), và vẫn giữ quy tắc cắt nghiêm ngặt theo cận khoảng cách nếu cận chưa chứa thông tin tie-break.

### 5.2. k láng giềng gần nhất

```text
K_NEAREST(root, query, k):
    if root is NONE or k <= 0:
        return []

    candidates = max_heap()  # tối đa k điểm; đỉnh là điểm tệ nhất
    frontier = min_heap()    # đỉnh là node có lower bound nhỏ nhất
    push(frontier, (lower_bound(query, root.box), root))

    while frontier is not empty:
        (lb, node) = pop_min(frontier)

        if size(candidates) == k and lb > worst_distance(candidates):
            break

        if node is a leaf:
            for point in node.points:
                d = distance(query, point)
                if size(candidates) < k:
                    push(candidates, point keyed by d)
                else if point is better than worst(candidates):
                    replace_worst(candidates, point)
        else:
            for child in node.children:
                child_lb = lower_bound(query, child.box)
                if size(candidates) < k or
                   child_lb <= worst_distance(candidates):
                    push(frontier, (child_lb, child))

    return candidates sorted from nearest to farthest
```

Hai heap phục vụ hai vai trò ngược nhau:

- Frontier là min-heap theo cận dưới: node có khả năng gần nhất được xử lý trước.
- Candidates là max-heap theo chất lượng ứng viên: điểm tệ nhất trong top-k nằm ở đỉnh để thay thế nhanh.

Nếu số điểm hợp lệ nhỏ hơn k, thuật toán trả về tất cả điểm đã tìm thấy. Nếu cần loại chính điểm truy vấn khỏi kết quả, bỏ qua record có id tương ứng trước khi cập nhật candidates.

## 6. Cài đặt Python: KD-tree 2D và tìm k láng giềng

Ví dụ sau xây KD-tree hai chiều. Mỗi node giữ bounding box bao toàn bộ điểm trong cây con. Node lá lưu một nhóm điểm; node trong chỉ lưu hai cây con và box.

Để dễ đọc, hàm build sắp xếp danh sách con ở mỗi mức rồi chia median. Đây là cách xây dựng minh họa, không phải cách tối ưu nhất cho dữ liệu cực lớn. Mỗi record có dạng (id, x, y), và id phải duy nhất.

```python
from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush, heapreplace
from itertools import count
from math import sqrt


Point = tuple[int, float, float]
Box = tuple[float, float, float, float]  # xmin, ymin, xmax, ymax


@dataclass
class KDNode:
    bbox: Box
    left: KDNode | None = None
    right: KDNode | None = None
    points: list[Point] | None = None  # Có giá trị khi đây là lá


def build_kd_tree(
    points: list[Point],
    leaf_size: int = 8,
) -> KDNode | None:
    if leaf_size < 1:
        raise ValueError("leaf_size must be positive")
    if not points:
        return None

    xs = [point[1] for point in points]
    ys = [point[2] for point in points]
    bbox = (min(xs), min(ys), max(xs), max(ys))

    if len(points) <= leaf_size:
        return KDNode(bbox=bbox, points=list(points))

    width = bbox[2] - bbox[0]
    height = bbox[3] - bbox[1]
    axis = 0 if width >= height else 1

    ordered = sorted(points, key=lambda point: point[1 + axis])
    middle = len(ordered) // 2

    left = build_kd_tree(ordered[:middle], leaf_size)
    right = build_kd_tree(ordered[middle:], leaf_size)

    return KDNode(bbox=bbox, left=left, right=right)


def bbox_distance2(
    query: tuple[float, float],
    box: Box,
) -> float:
    """Bình phương cận dưới Euclidean từ query tới hình chữ nhật."""
    qx, qy = query
    xmin, ymin, xmax, ymax = box

    dx = max(xmin - qx, 0.0, qx - xmax)
    dy = max(ymin - qy, 0.0, qy - ymax)

    return dx * dx + dy * dy


def knn(
    root: KDNode | None,
    query: tuple[float, float],
    k: int,
    exclude_id: int | None = None,
) -> list[tuple[int, float, float, float]]:
    """
    Trả tối đa k record theo thứ tự (distance, id).
    Khoảng cách trả về là Euclidean chưa bình phương.
    """
    if k <= 0 or root is None:
        return []

    # Min-heap theo lower bound; counter tránh so sánh hai KDNode khi hòa khóa.
    frontier: list[tuple[float, int, KDNode]] = []
    sequence = count()
    heappush(
        frontier,
        (bbox_distance2(query, root.bbox), next(sequence), root),
    )

    # Max-heap giả lập bằng số âm:
    # (-distance2, -id, id, x, y). Đỉnh là ứng viên tệ nhất.
    candidates: list[tuple[float, int, int, float, float]] = []

    qx, qy = query

    while frontier:
        lower_bound, _, node = heappop(frontier)

        # Frontier đã sắp theo lower bound; các node còn lại không thể tốt hơn.
        if len(candidates) == k and lower_bound > -candidates[0][0]:
            break

        if node.points is not None:
            for point_id, x, y in node.points:
                if point_id == exclude_id:
                    continue

                dx = x - qx
                dy = y - qy
                distance2 = dx * dx + dy * dy
                entry = (-distance2, -point_id, point_id, x, y)

                if len(candidates) < k:
                    heappush(candidates, entry)
                else:
                    worst_key = (-candidates[0][0], -candidates[0][1])
                    if (distance2, point_id) < worst_key:
                        heapreplace(candidates, entry)
        else:
            for child in (node.left, node.right):
                if child is None:
                    continue

                child_bound = bbox_distance2(query, child.bbox)

                if (
                    len(candidates) < k
                    or child_bound <= -candidates[0][0]
                ):
                    heappush(
                        frontier,
                        (child_bound, next(sequence), child),
                    )

    ordered = sorted(candidates, key=lambda item: (-item[0], item[2]))
    return [
        (point_id, x, y, sqrt(-negative_distance2))
        for negative_distance2, _, point_id, x, y in ordered
    ]


records = [
    (10, 0.0, 0.0),
    (11, 1.0, 1.0),
    (12, 2.0, 2.0),
    (13, 5.0, 5.0),
    (14, 1.0, 0.0),
    (15, -1.0, 0.0),
]

index = build_kd_tree(records, leaf_size=2)

nearest_three = knn(index, (0.0, 0.0), k=3)
assert [record[0] for record in nearest_three] == [10, 14, 15]

without_query_point = knn(
    index, (0.0, 0.0), k=2, exclude_id=10
)
assert [record[0] for record in without_query_point] == [14, 15]
```

### 6.1. Đọc cấu trúc heap ứng viên

Python chỉ cung cấp min-heap. Ta lưu khoảng cách và id dưới dạng số âm để phần tử có khoảng cách lớn nhất (và id lớn nhất khi hòa) nằm ở đỉnh. Khi gặp ứng viên mới, so sánh cặp (distance2, id) với cặp của ứng viên tệ nhất; chỉ thay đỉnh nếu ứng viên mới tốt hơn.

Việc dùng distance2 thay cho khoảng cách Euclidean chưa bình phương không đổi thứ tự vì căn bậc hai là hàm tăng trên các số không âm. Chỉ khi trả kết quả mới cần tính căn bậc hai.

### 6.2. Vì sao điều kiện cắt dùng dấu lớn hơn?

Code dùng điều kiện:

```python
if len(candidates) == k and lower_bound > -candidates[0][0]:
    break
```

Nếu cận bằng khoảng cách của ứng viên tệ nhất, box vẫn có thể chứa điểm có cùng khoảng cách nhưng id nhỏ hơn và thắng theo thứ tự kết quả (distance2, id). Vì vậy chỉ cắt khi cận **lớn hơn** ngưỡng. Điều này bảo toàn chính sách tie-break xác định của ví dụ.

### 6.3. Phạm vi của cài đặt

Ví dụ là KD-tree 2D dùng Euclidean. Để dùng cho số chiều khác, cần tổng quát hóa box và hàm cận theo từng chiều. Để dùng cho metric khác, phải thay cả hàm khoảng cách điểm lẫn hàm lower bound sao cho chúng cùng metric và lower bound được chứng minh hợp lệ.

Cài đặt dùng cú pháp type union `T | None`, có trong Python 3.10 trở lên. Nếu dùng phiên bản cũ hơn, thay các khai báo đó bằng `Optional[T]` từ module `typing`.

## 7. Chứng minh cắt nhánh không làm mất đáp án

Giả sử node N có bounding box B chứa tất cả điểm trong cây con. Gọi `LB(q,B)` là cận dưới hợp lệ, nghĩa là với mọi điểm p thuộc N, `distance(q,p) >= LB(q,B)`.

### 7.1. Nearest neighbor

Giả sử đã có ứng viên p* với khoảng cách `tau = distance(q,p*)`. Nếu `LB(q,B) > tau` thì với mọi điểm p trong N:

`distance(q,p) >= LB(q,B) > tau = distance(q,p*)`.

Mọi điểm trong N đều tệ hơn p*. Vì vậy loại N không thể loại mất một nearest neighbor tốt hơn.

### 7.2. k nearest neighbors

Giả sử đã có đủ k ứng viên và khoảng cách lớn nhất trong top-k hiện tại là tau. Nếu `LB(q,B) > tau`, mọi điểm trong N đều có khoảng cách lớn hơn khoảng cách của cả ứng viên thứ k. Do đó không điểm nào trong N có thể lọt vào top-k, nên loại N là an toàn.

Nếu `LB = tau`, kết luận “không thể lọt top-k” không còn đúng khi có tie-break hoặc yêu cầu giữ tất cả điểm đồng hạng. Đó là lý do thuật toán tổng quát ưu tiên điều kiện nghiêm ngặt lớn hơn.

### 7.3. Điều kiện tiên quyết

Chứng minh trên chỉ đúng nếu:

- Bounding box chứa tất cả điểm trong cây con.
- Lower bound không lớn hơn khoảng cách thật tới bất kỳ điểm nào trong box.
- Khoảng cách điểm và lower bound dùng cùng metric, cùng đơn vị và cùng phép biến đổi (ví dụ đều bình phương).
- Ngưỡng tau được lấy từ ứng viên thật, không phải một ước lượng thấp hơn khoảng cách ứng viên.

Nếu một trong các điều kiện này bị vi phạm, cắt nhánh có thể loại nhầm đáp án.

## 8. Độ phức tạp và hiệu quả thực tế

Gọi v là số node được thăm, p là số điểm thật được kiểm tra và k là số láng giềng cần giữ.

| Thành phần | Chi phí |
|---|---:|
| Tính cận dưới cho một box trong d chiều | `O(d)` |
| Cập nhật max-heap k ứng viên | `O(log(k+1))` mỗi điểm được kiểm tra |
| Push/pop frontier best-first | `O(log(v+1))` mỗi node được đưa vào/lấy ra |
| Bộ nhớ của chỉ mục | `O(n)` |
| Bộ nhớ candidates | `O(k)` |
| Bộ nhớ frontier | Tối đa `O(v)` node đang chờ |

Với best-first, phần truy vấn có thể mô tả là `O(v log(v+1) + p log(k+1) + k log(k+1))`, gồm frontier, cập nhật candidates và sắp xếp tối đa k kết quả cuối cùng. Đây là mô tả theo số node và điểm thực tế được thăm, không phải bảo đảm rằng v luôn nhỏ.

Cây cân bằng và dữ liệu có cấu trúc tốt thường giúp cắt nhiều nhánh trong số chiều thấp. Tuy nhiên, trường hợp xấu nhất vẫn có thể phải thăm mọi node và kiểm tra mọi điểm, tức không tốt hơn quét toàn bộ; priority queue còn thêm chi phí heap. Nếu v và p đều cỡ n, best-first có thể tốn `O(n log n + n log k)`.

### 8.1. Chi phí dựng KD-tree minh họa

Hàm build trong ví dụ sắp xếp lại từng tập con ở mỗi mức. Với cách viết đơn giản này, cận thời gian là khoảng `O(n log^2 n)` trong trường hợp cân bằng: mỗi mức có tổng chi phí sắp xếp cỡ `O(n log n)` và có `O(log n)` mức.

Cách chia median bằng selection/in-place partition có thể giảm chi phí dựng kỳ vọng xuống `O(n log n)` và giảm cấp phát danh sách tạm. Vì vậy, code minh họa ưu tiên tính dễ đọc hơn hiệu năng dựng tối đa.

Không nên suy từ việc cây có độ cao logarithm rằng mọi truy vấn nearest-neighbor đều logarithm. Độ cao chỉ giới hạn đường đi; một truy vấn vẫn có thể phải khám phá nhiều nhánh nếu các bounding box có cận dưới gần nhau.

### 8.2. Số chiều ảnh hưởng khả năng cắt

Khi số chiều tăng, bounding box thường chứa nhiều khoảng trống và cận dưới từ q tới box trở nên kém phân biệt. Nhiều nhánh có lower bound nhỏ hơn ngưỡng nên không thể cắt. Đây là một biểu hiện của “lời nguyền số chiều” (*curse of dimensionality*).

Trong số chiều cao, có thể cần so sánh KD-tree với quét tuyến tính, approximate nearest-neighbor index hoặc phương pháp giảm chiều. Quyết định nên dựa trên dữ liệu và workload thực tế, không chỉ dựa vào độ phức tạp lý thuyết của cây cân bằng.

## 9. Lỗi thường gặp và cách phòng tránh

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Bounding box không chứa hết điểm con | Lower bound có thể cao giả tạo và cắt mất đáp án | Duy trì box bao toàn bộ subtree |
| Dùng khoảng cách từ q tới tâm box làm lower bound | Tâm box không phải điểm gần nhất trong box | Dùng khoảng cách tới từng khoảng tọa độ |
| Cắt khi `LB >= tau` mà không xét tie | Có thể bỏ điểm đồng khoảng cách thắng tie-break | Dùng `LB > tau` nếu cần an toàn tổng quát |
| So sánh distance bình phương với tau chưa bình phương | Hai đại lượng khác đơn vị | Bình phương cả hai hoặc dùng căn cho cả hai |
| Lower bound và distance dùng metric khác nhau | Không còn bảo đảm cận dưới | Dùng cùng metric và chứng minh bound |
| Chưa đủ k ứng viên đã cắt theo worst candidate | Chưa có ngưỡng thứ k hợp lệ | Chỉ dùng tau sau khi heap đủ k |
| Box cũ sau khi cập nhật dữ liệu | Box có thể không còn bao điểm con | Cập nhật box tổ tiên hoặc rebuild |
| Chỉ nhìn độ cao cây để kết luận query O(log n) | Query có thể thăm gần hết cây | Đo số node và điểm được thăm |
| Nhầm láng giềng hình học với đường đi ngắn nhất | Euclidean không phản ánh trở ngại mạng | Dùng metric và lower bound của bài toán đường đi |

### 9.1. Cập nhật dữ liệu phải giữ box hợp lệ

Nếu điểm được di chuyển hoặc chèn vào cây, bounding box của các nút tổ tiên phải được mở rộng để vẫn bao tất cả điểm con. Nếu xóa điểm, có thể giữ box rộng hơn (vẫn an toàn nhưng cận yếu hơn) hoặc tính lại box chặt hơn. Nếu box không còn chứa một điểm con, mọi chứng minh cắt nhánh dựa trên box đó mất hiệu lực.

### 9.2. Sai số số thực

Với tọa độ dấu phẩy động, phép tính khoảng cách có thể có sai số làm tròn. Cần dùng cùng cách tính cho cận và khoảng cách điểm; tránh làm tròn cận lên hoặc ngưỡng xuống theo cách có thể khiến cận bị phóng đại. Trong hệ thống yêu cầu độ tin cậy cao, có thể dùng số học khoảng hoặc một biên sai số bảo thủ để cận vẫn không vượt quá khoảng cách thật.

## 10. Chọn nearest-neighbor search theo yêu cầu

| Yêu cầu | Quyết định cần làm |
|---|---|
| Chỉ một láng giềng | Duy trì một ứng viên tốt nhất và một ngưỡng tau |
| k láng giềng | Duy trì max-heap tối đa k ứng viên |
| Muốn kết quả gần nhất được tìm sớm | Cân nhắc best-first theo lower bound |
| Muốn ít cấu trúc phụ và dễ triển khai | Cân nhắc depth-first, thăm nhánh gần trước |
| Cần kết quả xác định khi đồng khoảng cách | Quy định tie-break, ví dụ theo id |
| Cần trả tất cả điểm đồng hạng ở vị trí k | Tìm ngưỡng thứ k rồi thu thập toàn bộ điểm bằng ngưỡng |
| Dữ liệu nhiều chiều hoặc phân bố khó | Đo thực tế số node được thăm; so sánh với quét hoặc ANN |

Trước khi chọn chỉ mục, cần xác định metric, số chiều, kích thước dữ liệu, tần suất cập nhật và chính sách tie. Một chỉ mục chỉ hiệu quả khi cận của nó đủ chặt để loại được nhiều vùng.

## 11. Bài tập tự luyện và gợi ý

**Bài 1 — Xác định khoảng cách tới box.** Điểm q=(2,3), box `[5,8] x [1,4]`. Tính `delta_x,delta_y` và cận Euclidean.

*Gợi ý:* `delta_x=3`, `delta_y=0`, cận là 3.

**Bài 2 — Điểm nằm trong box.** Nếu q=(6,2) nằm trong box ở Bài 1, lower bound là bao nhiêu? Điều đó có chứng minh có điểm dữ liệu tại q không?

*Gợi ý:* Cận bằng 0; không, box chỉ là vùng bao, có thể chứa khoảng trống.

**Bài 3 — Cận L1.** Với `delta=(3,0,2)`, lower bound Manhattan bằng bao nhiêu?

*Gợi ý:* `3+0+2=5`.

**Bài 4 — Điều kiện cắt nearest.** Ứng viên hiện tại cách q 4 đơn vị. Một box có lower bound 4,5. Có thể cắt không?

*Gợi ý:* Có, vì cận lớn hơn ngưỡng.

**Bài 5 — Trường hợp bằng nhau.** Nếu lower bound bằng đúng ngưỡng thứ k và cần tie-break theo id, có thể cắt ngay không?

*Gợi ý:* Không nếu box chưa cung cấp thông tin tie-break; có thể chứa điểm đồng khoảng cách với id tốt hơn.

**Bài 6 — Chưa đủ k.** Vì sao chưa đủ k ứng viên thì không thể dùng khoảng cách ứng viên tệ nhất làm ngưỡng top-k?

*Gợi ý:* Chưa tồn tại ứng viên thứ k; vùng chưa thăm vẫn có thể chứa các điểm cần thiết để hoàn thành kết quả.

**Bài 7 — Chứng minh cận dưới.** Chứng minh với mọi điểm p trong box, `abs(q_j-p_j) >= delta_j` trên từng trục.

*Gợi ý:* Xét ba trường hợp q nằm bên trái, bên trong hoặc bên phải khoảng tọa độ.

**Bài 8 — Best-first dừng sớm.** Vì sao khi lower bound nhỏ nhất trong frontier đã lớn hơn tau thì có thể dừng toàn bộ?

*Gợi ý:* Mọi node còn lại có lower bound ít nhất bằng khóa nhỏ nhất vừa lấy.

**Bài 9 — Max-heap và min-heap.** Vì sao k-NN dùng max-heap cho candidates nhưng min-heap cho frontier?

*Gợi ý:* Cần lấy ứng viên tệ nhất để thay nhanh, nhưng cần thăm vùng có cận thấp nhất trước.

**Bài 10 — Bình phương khoảng cách.** Vì sao có thể dùng bình phương Euclidean trong quá trình tìm top-k?

*Gợi ý:* Bình phương là hàm tăng trên khoảng cách không âm, nên không đổi thứ tự; cần dùng bình phương nhất quán cho cả cận và ngưỡng.

**Bài 11 — Bounding box sai.** Nếu một điểm con nằm ngoài box do cập nhật mà không nới box, điều gì có thể xảy ra?

*Gợi ý:* Lower bound không còn được bảo đảm; nhánh chứa điểm gần nhất có thể bị loại nhầm.

**Bài 12 — Số chiều cao.** Vì sao KD-tree có thể kém hiệu quả khi số chiều tăng?

*Gợi ý:* Box chứa nhiều khoảng trống, lower bound yếu và ít nhánh bị cắt.

**Bài 13 — Metric mạng.** Vì sao khoảng cách Euclidean tới box không tự động là lower bound hữu ích cho khoảng cách đường đi?

*Gợi ý:* Cần chứng minh quan hệ giữa metric tọa độ và chi phí đường đi; vật cản và trọng số có thể làm thay đổi quan hệ.

**Bài 14 — Kiểm thử đối chiếu.** Làm sao kiểm tra kết quả k-NN của chỉ mục trên bộ dữ liệu nhỏ?

*Gợi ý:* So sánh với cách tính khoảng cách tới tất cả điểm rồi sắp xếp theo cùng cặp (distance, id).

**Bài 15 — Trả mọi tie.** Nếu có năm điểm cùng khoảng cách với vị trí thứ k, nhưng chỉ cần k láng giềng, có thể trả ít hơn năm điểm đồng hạng không?

*Gợi ý:* Có nếu hợp đồng cho phép chọn bất kỳ k điểm; nếu yêu cầu mọi điểm đồng hạng thì phải trả tất cả, kết quả có thể vượt k.

---

**Điểm cần nắm:** Mỗi bounding box phải bao toàn bộ điểm trong cây con. Khoảng cách từ q tới box tạo ra lower bound không lớn hơn khoảng cách từ q tới bất kỳ điểm nào trong vùng. Duy trì ứng viên thật để có upper bound tau; nếu lower bound lớn hơn ngưỡng, có thể cắt cả nhánh. Với k-NN, max-heap giữ k ứng viên tốt nhất, còn frontier min-heap ưu tiên vùng có lower bound nhỏ nhất. Dùng dấu lớn hơn nghiêm ngặt khi cần bảo toàn tie-break; giữ metric, đơn vị và bounding box nhất quán. Cắt nhánh có thể giảm mạnh số điểm kiểm tra trong số chiều thấp, nhưng worst case vẫn có thể phải thăm toàn bộ dữ liệu.
