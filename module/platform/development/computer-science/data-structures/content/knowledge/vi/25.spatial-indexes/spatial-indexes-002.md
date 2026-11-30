# Lưới không gian và chia miền thành các ô

**Lưới không gian** (*spatial grid*) chia miền tọa độ thành các ô đều nhau, rồi lưu mỗi điểm hoặc đối tượng vào ô chứa nó. Thay vì so sánh một truy vấn với toàn bộ dữ liệu, ta xác định các ô liên quan và chỉ kiểm tra những đối tượng nằm trong các ô đó.

Trong lưới đều 2D, mỗi ô được xác định bởi hai chỉ số nguyên (i, j). Với gốc tọa độ (x₀, y₀) và kích thước ô (sₓ, sᵧ), điểm (x, y) thuộc ô:

\[
i=\left\lfloor\frac{x-x_0}{s_x}\right\rfloor,\qquad
j=\left\lfloor\frac{y-y_0}{s_y}\right\rfloor.
\]

Lưới có thể được lưu bằng mảng hai chiều nếu miền hữu hạn và mật độ cao, hoặc bằng hash map chỉ tạo các ô đang có dữ liệu nếu miền rộng và thưa. Khi truy vấn một vùng, ta lấy các ô giao với vùng đó, thu thập ứng viên rồi kiểm tra chính xác tọa độ/hình học để loại các đối tượng chỉ nằm trong cùng ô nhưng ngoài vùng hỏi.

Bài thuộc chương **Chỉ mục không gian** của học phần cấu trúc dữ liệu. Ta sẽ xây dựng cách chia miền thành ô, ánh xạ tọa độ, lưu và cập nhật điểm, truy vấn vùng chữ nhật, phân tích ảnh hưởng của kích thước ô và so sánh lưới đều với các chỉ mục không gian khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao chia miền thành các ô giúp giảm số đối tượng cần kiểm tra.
- Tính chỉ số ô từ tọa độ bằng hàm floor.
- Phân biệt lưới dày (dense grid) và lưới thưa (sparse grid/spatial hash).
- Chọn quy ước biên ô nhất quán để không bỏ sót điểm.
- Cài đặt thêm, xóa, cập nhật điểm và truy vấn vùng chữ nhật.
- Phân biệt tập ứng viên với kết quả truy vấn chính xác.
- Phân tích chi phí theo số ô được duyệt và số ứng viên.
- Chọn kích thước ô theo mật độ dữ liệu, kích thước đối tượng và dạng truy vấn.
- Xử lý đối tượng phủ nhiều ô, dữ liệu ngoài miền và tọa độ âm.
- Nhận biết khi nào quadtree, k-d tree hoặc R-tree phù hợp hơn.

## 1. Vì sao cần chia miền thành ô?

Giả sử bản đồ có hàng trăm nghìn điểm cửa hàng. Một truy vấn hỏi “cửa hàng nào nằm trong vùng hình chữ nhật quanh trung tâm thành phố?” Nếu quét toàn bộ dữ liệu, mỗi truy vấn phải kiểm tra từng điểm, tốn O(n).

Lưới không gian tận dụng tính gần nhau của tọa độ: các điểm gần nhau thường rơi vào cùng một ô hoặc các ô lân cận. Truy vấn vùng chỉ cần xem những ô giao vùng đó.

~~~text
Miền tọa độ được chia thành các ô đều:

       x →
    +-----+-----+-----+-----+
    |     |  •  |     |  •  |
    +-----+-----+-----+-----+
    |  •  |  •  |  •  |     |
    +-----+-----+-----+-----+
    |     |     |  •  |  •  |
    +-----+-----+-----+-----+
    |  •  |     |     |     |
    +-----+-----+-----+-----+
  y ↓

Mỗi • là một điểm dữ liệu.
~~~

Nếu vùng hỏi chỉ phủ một phần nhỏ miền, ta không cần kiểm tra các ô ở xa.

### Lưới không loại bỏ bước kiểm tra chính xác

Một ô chứa nhiều vị trí. Nếu vùng truy vấn cắt qua một ô, ô đó có thể chứa cả điểm bên trong lẫn điểm bên ngoài vùng. Vì vậy, lưới tạo ra **candidate set** (tập ứng viên); thuật toán phải lọc lại theo điều kiện hình học thật.

Đây là mô hình hai giai đoạn thường gặp ở chỉ mục không gian:

1. **Lọc thô (broad phase):** tìm ô có thể chứa kết quả.
2. **Lọc chính xác (narrow phase):** kiểm tra từng đối tượng ứng viên bằng hình học hoặc điều kiện nghiệp vụ.

## 2. Miền tọa độ và kích thước ô

Với miền hai chiều, ta thường xét hình chữ nhật:

\[
D=[x_{\min},x_{\max})\times[y_{\min},y_{\max}).
\]

Lưới đều có kích thước ô theo mỗi trục:

- sₓ: chiều rộng ô.
- sᵧ: chiều cao ô.

Nếu dùng ô vuông cạnh s thì sₓ=sᵧ=s. Các kích thước phải dương.

Gốc lưới (x₀,y₀) là tọa độ bắt đầu của hệ chỉ số ô. Với miền hữu hạn thường chọn (x₀,y₀)=(x_min,y_min), nhưng lưới thưa có thể dùng gốc cố định như (0,0) và hỗ trợ chỉ số âm.

### Số hàng và số cột trong lưới hữu hạn

Với chiều rộng W=x_max−x_min và chiều cao H=y_max−y_min:

\[
columns=\left\lceil\frac{W}{s_x}\right\rceil,\qquad
rows=\left\lceil\frac{H}{s_y}\right\rceil.
\]

Nếu W hoặc H không chia hết cho kích thước ô, hàng/cột cuối có thể chỉ phủ một phần ô. Không cần ép miền phải chia hết cho sₓ hoặc sᵧ.

Ví dụ miền [0,10)×[0,6), ô vuông cạnh 2 có 5 cột và 3 hàng:

~~~text
y
6  +-----+-----+-----+-----+-----+
   |     |     |     |     |     |
4  +-----+-----+-----+-----+-----+
   |     |     |     |     |     |
2  +-----+-----+-----+-----+-----+
   |     |     |     |     |     |
0  +-----+-----+-----+-----+-----+ → x
   0     2     4     6     8    10
~~~

## 3. Ánh xạ tọa độ sang chỉ số ô

Với gốc lưới (x₀,y₀) và kích thước ô (sₓ,sᵧ), chỉ số ô của điểm (x,y) là:

\[
cell_x=\left\lfloor\frac{x-x_0}{s_x}\right\rfloor,\qquad
cell_y=\left\lfloor\frac{y-y_0}{s_y}\right\rfloor.
\]

Dùng floor để lấy số nguyên lớn nhất không vượt quá thương, tức làm tròn xuống về phía âm vô cực.

Ví dụ gốc (0,0), ô vuông cạnh 10:

| Điểm | Chỉ số ô |
|---|---|
| (2, 3) | (0, 0) |
| (9.9, 5) | (0, 0) |
| (10, 5) | (1, 0) |
| (−0.1, 5) | (−1, 0) |
| (25, 31) | (2, 3) |

### Vì sao không ép kiểu int?

Trong nhiều ngôn ngữ, ép số thực sang số nguyên cắt phần thập phân về 0. Với tọa độ âm, điều đó khác floor:

\[
\lfloor -0.1\rfloor=-1,\qquad int(-0.1)=0.
\]

Nếu dùng phép cắt về 0, điểm x=−0.1 sẽ bị xếp nhầm vào ô 0 thay vì ô −1. Trong Python, dùng `math.floor`, không dùng `int` cho phép ánh xạ này.

### Ô nửa mở và quy tắc biên

Mỗi ô theo trục x được định nghĩa:

\[
[x_0+i s_x,\ x_0+(i+1)s_x).
\]

Ô bao gồm biên trái, không bao gồm biên phải. Vì vậy điểm nằm đúng x=x₀+i·sₓ thuộc ô i, không thuộc ô i−1. Quy tắc tương tự áp dụng cho trục y.

Quy ước nửa mở bảo đảm mỗi điểm thuộc đúng một ô, kể cả khi tọa độ nằm chính xác trên đường lưới. Với miền hữu hạn [x_min,x_max), điểm có x=x_max nằm ngoài miền; hệ thống cần từ chối, mở rộng miền hoặc dùng quy tắc miền biên khác một cách nhất quán.

## 4. Lưới dày và lưới thưa

Có hai cách lưu các ô:

### Lưới dày (dense grid)

Dùng mảng hai chiều có một vị trí cho mọi ô, kể cả ô rỗng.

~~~text
grid[row][column] -> danh sách ID trong ô
~~~

Ưu điểm:

- Truy cập ô bằng hai chỉ số mảng, chi phí O(1).
- Dễ duyệt vùng ô liên tiếp.
- Phù hợp miền hữu hạn, kích thước vừa phải và nhiều ô có dữ liệu.

Nếu gốc miền là (x_min,y_min), chỉ số cột chính là cell_x và chỉ số hàng là cell_y. Trước khi truy cập mảng, kiểm tra 0≤cell_x<columns và 0≤cell_y<rows; tọa độ ngoài miền hữu hạn cần được xử lý theo chính sách đã chọn.

Nhược điểm:

- Phải cấp phát rows×columns ô.
- Miền rộng nhưng chỉ có vài điểm gây lãng phí bộ nhớ.
- Mở rộng miền có thể cần cấp phát/copy lại mảng.

### Lưới thưa (sparse grid)

Chỉ lưu các ô đang có dữ liệu trong hash map:

~~~python
cells[(cell_x, cell_y)] = {point_id_1, point_id_2}
~~~

Ưu điểm:

- Không tạo cấu trúc cho ô rỗng.
- Hỗ trợ tọa độ âm và miền rất rộng.
- Thêm/xóa ô có dữ liệu linh hoạt.

Nhược điểm:

- Có overhead của hash map và set.
- Duyệt vùng phải tạo chỉ số các ô cần xét.
- Truy cập hash map có O(1) kỳ vọng, nhưng worst-case của bảng băm không phải O(1) tuyệt đối.

### Spatial hash không phải phép làm mất tọa độ

Trong sparse grid, khóa từ điển là cặp chỉ số nguyên (cell_x, cell_y). Hash map dùng hàm băm để tìm bucket nhưng vẫn so sánh khóa đầy đủ để phân biệt các ô. Va chạm hash nội bộ không có nghĩa hai ô không gian khác nhau bị gộp thành một ô.

Cần giữ tọa độ thật của điểm để lọc chính xác sau khi thu thập ứng viên. Chỉ lưu chỉ số ô là không đủ để trả lời truy vấn hình học tùy ý.

## 5. Lưu điểm trong lưới

Với dữ liệu điểm, mỗi điểm được gán một ID và tọa độ. Ta lưu hai chiều:

- `points[id] = (x, y)` để lấy tọa độ thật.
- `cells[(i, j)]` là tập ID của các điểm trong ô.

Khi chèn điểm:

1. Tính ô chứa điểm.
2. Thêm ID vào tập của ô.
3. Lưu tọa độ điểm theo ID.

Khi xóa:

1. Đọc tọa độ cũ từ `points`.
2. Tính ô cũ.
3. Xóa ID khỏi tập của ô.
4. Nếu ô không còn điểm, xóa khóa ô khỏi hash map.
5. Xóa ID khỏi `points`.

Khi cập nhật tọa độ, cần chuyển ID từ ô cũ sang ô mới. Nếu điểm vẫn nằm trong cùng ô, chỉ cần cập nhật tọa độ thật.

### Vì sao dùng set ID?

Set giúp tránh lưu cùng một ID hai lần trong một ô và hỗ trợ xóa theo ID. Nếu một đối tượng có thể nằm trong nhiều ô, set cũng giúp loại trùng khi gom ứng viên từ nhiều ô.

Nếu ứng dụng cho phép nhiều bản ghi có cùng tọa độ, mỗi bản ghi vẫn có ID riêng; không nên dùng tọa độ làm ID nếu cần phân biệt các bản ghi trùng vị trí.

## 6. Cài đặt sparse spatial grid cho điểm 2D

Ví dụ sau dùng một ô vuông cạnh `cell_size` và một hash map có khóa là cặp chỉ số ô. Lưới không giới hạn miền tọa độ; các chỉ số âm được hỗ trợ tự nhiên.

Mỗi điểm có ID duy nhất, hashable và tọa độ thực. Nếu chèn lại một ID đã tồn tại, implementation chuyển điểm đó khỏi ô cũ trước khi lưu tọa độ mới.

~~~python
import math


class SpatialGrid:
    def __init__(self, cell_size, origin=(0.0, 0.0)):
        if not math.isfinite(cell_size) or cell_size <= 0:
            raise ValueError("cell_size must be positive and finite")

        self.cell_size = float(cell_size)
        self.origin_x = float(origin[0])
        self.origin_y = float(origin[1])
        if not math.isfinite(self.origin_x) or not math.isfinite(self.origin_y):
            raise ValueError("origin coordinates must be finite")
        self.cells = {}   # (cell_x, cell_y) -> set of point IDs
        self.points = {}  # point_id -> (x, y)

    def _cell_of(self, x, y):
        i = math.floor((x - self.origin_x) / self.cell_size)
        j = math.floor((y - self.origin_y) / self.cell_size)
        return i, j

    def insert(self, point_id, x, y):
        x = float(x)
        y = float(y)
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("coordinates must be finite")

        if point_id in self.points:
            self.remove(point_id)

        cell = self._cell_of(x, y)
        self.cells.setdefault(cell, set()).add(point_id)
        self.points[point_id] = (x, y)

    def remove(self, point_id):
        if point_id not in self.points:
            return False

        x, y = self.points.pop(point_id)
        cell = self._cell_of(x, y)
        bucket = self.cells[cell]
        bucket.remove(point_id)

        if not bucket:
            del self.cells[cell]

        return True

    def update(self, point_id, x, y):
        if point_id not in self.points:
            raise KeyError(point_id)
        self.insert(point_id, x, y)

    def query_rect(self, xmin, ymin, xmax, ymax):
        bounds = (xmin, ymin, xmax, ymax)
        if not all(math.isfinite(value) for value in bounds):
            raise ValueError("query bounds must be finite")
        if xmin > xmax or ymin > ymax:
            raise ValueError("invalid rectangle")

        ix0, iy0 = self._cell_of(xmin, ymin)
        ix1, iy1 = self._cell_of(xmax, ymax)

        candidates = set()
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                candidates.update(self.cells.get((ix, iy), ()))

        # Lọc chính xác: các ô giao vùng có thể chứa điểm ngoài vùng.
        return {
            point_id
            for point_id in candidates
            if xmin <= self.points[point_id][0] <= xmax
            and ymin <= self.points[point_id][1] <= ymax
        }


grid = SpatialGrid(cell_size=10)
grid.insert("a", 2, 3)
grid.insert("b", 9.9, 5)
grid.insert("c", 10, 5)
grid.insert("negative", -0.1, 5)

assert grid.query_rect(0, 0, 10, 10) == {"a", "b", "c"}
assert grid.query_rect(-1, 0, 0, 10) == {"negative"}

grid.update("a", 25, 25)
assert grid.query_rect(0, 0, 10, 10) == {"b", "c"}

assert grid.remove("b") is True
assert grid.remove("b") is False
assert grid.query_rect(0, 0, 10, 10) == {"c"}
~~~

### Vì sao truy vấn dùng biên đóng?

Trong ví dụ, hình chữ nhật truy vấn được hiểu là:

\[
[x_{\min},x_{\max}]\times[y_{\min},y_{\max}].
\]

Do biên phải được bao gồm, nếu xmax nằm đúng trên đường lưới thì ô ở phía bên phải đường đó cũng được xét. Điều này có thể tạo thêm ứng viên nhưng không bỏ sót điểm trên biên; bước lọc tọa độ thật quyết định kết quả cuối cùng.

Nếu ứng dụng dùng hình chữ nhật nửa mở [xmin,xmax)×[ymin,ymax), có thể tính chỉ số ô cuối bằng cách dùng quy tắc ceil phù hợp hoặc lấy cận kế tiếp nhỏ hơn biên phải. Điều quan trọng là quy ước biên của truy vấn phải nhất quán với quy ước hình học của ứng dụng.

### Vì sao dùng hash map với tuple?

Khóa (i,j) là định danh chính xác của ô. Python dictionary băm tuple để tìm nhanh, sau đó vẫn so sánh tuple đầy đủ khi có va chạm hash. Hai ô khác chỉ số không bị nhập làm một chỉ vì hash code trùng.

### Tọa độ hữu hạn

Code kiểm tra tọa độ và biên truy vấn là số hữu hạn. NaN và vô cực không phù hợp với phép floor và quy tắc phân vùng thông thường; nếu miền ứng dụng cần chúng, phải định nghĩa chính sách riêng thay vì để chúng đi vào lưới.

## 7. Truy vấn vùng hình chữ nhật

Với hình chữ nhật truy vấn, ta có thể tìm chỉ số ô đầu và cuối trên mỗi trục:

\[
i_0=\left\lfloor\frac{x_{\min}-x_0}{s_x}\right\rfloor,\qquad
i_1=\left\lfloor\frac{x_{\max}-x_0}{s_x}\right\rfloor.
\]

Tương tự cho j₀ và j₁. Với quy ước biên đóng, duyệt các ô:

\[
i_0\le i\le i_1,\qquad j_0\le j\le j_1.
\]

Số ô cần xét là:

\[
C=(i_1-i_0+1)(j_1-j_0+1).
\]

Các ô này tạo tập ứng viên. Sau đó, kiểm tra từng điểm có thỏa:

\[
x_{\min}\le x\le x_{\max},\qquad
y_{\min}\le y\le y_{\max}
\]

hay không.

### Minh họa lọc thô và lọc chính xác

~~~text
+-----+-----+-----+-----+
|     |  •  |  •  |     |
+-----+-----+-----+-----+
|  •  | [#######]  |  •  |
+-----+ [##•##] +-----+
|     |  •  |     |     |
+-----+-----+-----+-----+

[####] là vùng truy vấn.
Ô giao vùng được xét; một số điểm ở các ô đó
vẫn có thể nằm ngoài hình chữ nhật thực.
~~~

Hình chỉ minh họa ý tưởng: truy vấn có thể cắt ngang ô, nên không thể coi mọi điểm trong ô được chọn đều là kết quả.

### Truy vấn một điểm

Truy vấn “điểm nào nằm trong bán kính r quanh (x,y)?” không phải hình chữ nhật. Có thể trước tiên xét hình vuông bao ngoài [x−r,x+r]×[y−r,y+r], sau đó lọc chính xác bằng khoảng cách Euclid:

\[
(x_p-x)^2+(y_p-y)^2\le r^2.
\]

Lưới giúp thu hẹp ứng viên; phép tính khoảng cách mới xác định điểm nằm trong hình tròn. Không được trả tất cả điểm thuộc ô như thể chúng đều cách tâm không quá r.

## 8. Chọn kích thước ô

Kích thước ô s ảnh hưởng trực tiếp đến số ô phải duyệt và số ứng viên trong mỗi ô.

### Ô quá nhỏ

- Mỗi ô chứa ít điểm, nên số ứng viên giả thường thấp.
- Một truy vấn vùng cố định có thể cắt qua rất nhiều ô.
- Mỗi đối tượng có kích thước lớn có thể phải được lưu trong nhiều ô.
- Hash map có thể có rất nhiều khóa ô, làm tăng overhead.

### Ô quá lớn

- Truy vấn vùng chạm ít ô hơn.
- Mỗi ô có thể chứa rất nhiều điểm, khiến bước lọc chính xác phải kiểm tra nhiều ứng viên.
- Một truy vấn nhỏ có thể lấy gần như toàn bộ dữ liệu trong một ô lớn.
- Các vùng đông dữ liệu dễ trở thành điểm nghẽn.

| Kích thước ô | Số ô cần xét | Số ứng viên mỗi ô | Chi phí lưu đối tượng lớn |
|---|---|---|---|
| Nhỏ | Thường nhiều | Thường ít | Có thể nhân bản qua nhiều ô |
| Lớn | Thường ít | Thường nhiều | Ít ô hơn |
| Phù hợp | Cân bằng theo workload | Cân bằng theo workload | Cân bằng theo kích thước đối tượng |

### Cách chọn thực tế

Không có một kích thước ô tối ưu cho mọi bộ dữ liệu. Có thể bắt đầu bằng kích thước gần với bán kính truy vấn thường gặp hoặc kích thước điển hình của đối tượng, sau đó đo:

- Số ô trung bình mỗi truy vấn đi qua.
- Số ứng viên trung bình và percentile cao.
- Số điểm trung bình trong một ô và độ lệch giữa ô đông/ô thưa.
- Số ô mà một đối tượng phủ qua.
- Bộ nhớ dùng cho ô và ID.

Nếu dữ liệu phân bố không đều, một kích thước cố định có thể tạo ô cực đông ở trung tâm và nhiều ô rỗng ở ngoại vi. Khi đó cần cân nhắc cấu trúc phân cấp hoặc chia ô thích nghi.

## 9. Đối tượng có kích thước phủ nhiều ô

Điểm có kích thước bằng không chỉ thuộc một ô. Nhưng hình chữ nhật, hộp 3D hoặc vật thể trong mô phỏng có thể trải qua nhiều ô.

Một cách phổ biến là **đăng ký đối tượng vào mọi ô giao với bounding box** của nó:

1. Tính bounding box của đối tượng.
2. Tính chỉ số ô nhỏ nhất và lớn nhất trên từng trục.
3. Thêm ID vào mọi ô trong khoảng chỉ số đó.
4. Khi truy vấn, gom ID từ các ô giao vùng.
5. Dùng set để loại ID trùng, rồi kiểm tra hình học chính xác.

Ví dụ một đối tượng phủ 2 cột và 2 hàng sẽ được lưu vào bốn ô. Khi truy vấn cắt qua nhiều ô, ID của đối tượng có thể xuất hiện nhiều lần; bước deduplicate giữ lại một bản.

~~~text
+--------+--------+--------+
|        | ###### | ###### |
+--------+--------+--------+
|        | ###### | ###### |
+--------+--------+--------+
|        |        |        |
+--------+--------+--------+

Một bounding box (#####) giao nhiều ô.
Cùng một object ID được đăng ký ở các ô giao nhau.
~~~

### Chi phí lưu nhiều ô

Nếu đối tượng k phủ m_k ô, tổng số entry trong các bucket là:

\[
M=\sum_{k=1}^{n}m_k.
\]

Bộ nhớ cho chỉ mục tỷ lệ với M thay vì chỉ n. Đối tượng càng lớn so với cell size thì m_k càng cao. Cần theo dõi số entry nhân bản và xóa ID khỏi tất cả các ô cũ khi đối tượng di chuyển.

### Chọn quy tắc biên cho bounding box

Có thể coi bounding box là đóng và đăng ký cả ô chạm biên; điều này tạo thêm ứng viên nhưng an toàn nếu bước lọc chính xác quyết định giao cắt. Hoặc dùng hộp nửa mở và tính ô cuối bằng quy tắc tương ứng để giảm đăng ký thừa. Không được trộn hai quy ước ở insert và query, nếu không đối tượng nằm đúng biên có thể bị bỏ sót.

## 10. Lưới không gian trong phát hiện va chạm

Trong mô phỏng vật lý hoặc trò chơi, kiểm tra mọi cặp trong n vật thể có thể cần O(n²) phép so sánh. Lưới không gian thường được dùng ở **broad phase**:

1. Đăng ký bounding box của mỗi vật thể vào các ô mà nó phủ.
2. Với mỗi ô, tạo các cặp ID cùng xuất hiện trong ô.
3. Khử cặp trùng vì hai vật có thể cùng xuất hiện ở nhiều ô.
4. Kiểm tra giao cắt hình học chính xác ở narrow phase.

Nếu một ô chứa q vật thể, số cặp phát sinh trong ô có thể là O(q²). Do đó, lưới giảm số cặp trong tình huống phân bố đều nhưng không loại bỏ worst-case: nếu tất cả vật thể tập trung trong một ô, vẫn có O(n²) cặp.

Với các vật thể di chuyển liên tục, cần cập nhật vị trí hoặc bounding box trước mỗi bước mô phỏng. Nếu đối tượng vẫn nằm trong cùng tập ô, có thể chỉ cập nhật tọa độ; nếu đi qua biên ô, cần chuyển đăng ký sang các ô mới.

## 11. Mở rộng lên 3D và nhiều chiều

Với 3D, mỗi ô có ba chỉ số nguyên:

\[
(i,j,k)=
\left(
\left\lfloor\frac{x-x_0}{s_x}\right\rfloor,
\left\lfloor\frac{y-y_0}{s_y}\right\rfloor,
\left\lfloor\frac{z-z_0}{s_z}\right\rfloor
\right).
\]

Khóa sparse grid trở thành tuple ba phần tử. Một vùng truy vấn hình hộp duyệt khoảng chỉ số trên cả ba trục rồi lọc chính xác.

Với d chiều, chỉ số ô là vector:

\[
cell_t=\left\lfloor\frac{x_t-o_t}{s_t}\right\rfloor,\quad t=1,\ldots,d.
\]

Ý tưởng không đổi, nhưng số ô giao vùng tăng theo tích số ô trên từng chiều. Vì thế lưới đều thường dễ dùng ở 2D/3D; ở số chiều cao, số ô lân cận có thể tăng rất nhanh và cấu trúc khác có thể phù hợp hơn.

## 12. Độ phức tạp thời gian và bộ nhớ

Đặt:

- n: số điểm.
- C: số ô mà truy vấn cần duyệt.
- k: số điểm ứng viên nằm trong các ô đó.
- m: số ô đang có dữ liệu.
- M: tổng số entry nếu đối tượng được lưu trong nhiều ô.

Với sparse grid cho điểm, mỗi điểm chỉ thuộc một ô:

| Thao tác | Chi phí kỳ vọng | Ghi chú |
|---|---:|---|
| Tính chỉ số ô | O(1) | Một số phép toán số học |
| Insert điểm | O(1) | Hash map + set |
| Remove điểm | O(1) | Nếu biết ID |
| Update điểm | O(1) | Xóa ô cũ và thêm ô mới |
| Query hình chữ nhật | O(C+k) | Duyệt ô và lọc ứng viên |
| Bộ nhớ | O(n+m) | Điểm và các ô có dữ liệu |

Đây là cận kỳ vọng cho thao tác hash map/set và giả định mỗi phép tính tọa độ tốn O(1). Nếu vùng truy vấn bao phủ rất nhiều ô, C có thể lớn ngay cả khi ít điểm nằm trong vùng.

Với lưới dày, bộ nhớ cho mảng ô là O(rows×columns), cộng bộ nhớ chứa điểm. Với đối tượng phủ nhiều ô, bộ nhớ chỉ mục là O(M+m), trong đó M có thể lớn hơn n nhiều lần.

### Worst-case

Nếu tất cả n điểm rơi vào cùng một ô và truy vấn đi qua ô đó, k=n nên query tốn O(n). Lưới không bảo đảm truy vấn logarithmic như một cây cân bằng; hiệu quả phụ thuộc mật độ và kích thước ô so với workload.

## 13. So sánh với các chỉ mục không gian khác

| Cấu trúc | Cách chia không gian | Phù hợp khi |
|---|---|---|
| Uniform grid | Ô đều, kích thước cố định | Dữ liệu tương đối đồng đều, cập nhật thường xuyên |
| Spatial hash | Hash map theo chỉ số ô | Miền lớn/thưa, chỉ lưu ô có dữ liệu |
| Quadtree | Chia đệ quy một ô thành bốn ô con | Mật độ không đều, cần chia thích nghi |
| k-d tree | Phân hoạch theo các trục tọa độ | Truy vấn điểm, nearest neighbor trong số chiều thấp |
| R-tree | Nhóm bounding box bằng các hình chữ nhật bao | Đối tượng hình học có kích thước, dữ liệu GIS |

Lưới đều dễ cài đặt và cập nhật, nhưng khó xử lý mật độ rất không đều bằng một cell size duy nhất. Quadtree chia nhỏ vùng đông dữ liệu; R-tree thường phù hợp chỉ mục bounding box của đối tượng hình học; k-d tree thường dùng cho tập điểm và truy vấn láng giềng gần.

Không có cấu trúc tốt nhất cho mọi trường hợp. Hãy xét phân bố dữ liệu, kích thước đối tượng, loại truy vấn, tần suất cập nhật và giới hạn bộ nhớ.

## 14. Các lỗi thường gặp

1. **Dùng phép cắt về 0 thay cho floor:** tọa độ âm có thể bị xếp sai ô.
2. **Không định nghĩa biên ô:** điểm nằm trên đường lưới có thể bị lưu hai lần hoặc không được ô nào nhận.
3. **Trộn ô nửa mở với truy vấn biên đóng mà không nói rõ:** có thể bỏ sót điểm đúng biên.
4. **Coi mọi điểm trong ô giao truy vấn là kết quả:** phải lọc chính xác theo tọa độ.
5. **Dùng tọa độ ô thay cho tọa độ thật:** không thể thực hiện narrow-phase chính xác.
6. **Chọn cell size quá nhỏ:** truy vấn phải duyệt quá nhiều ô và đối tượng lớn phủ nhiều ô.
7. **Chọn cell size quá lớn:** mỗi ô chứa quá nhiều ứng viên.
8. **Giả định dữ liệu phân bố đều:** vùng đông có thể làm một ô thành nút thắt.
9. **Quên chuyển ID khỏi ô cũ khi cập nhật:** một điểm có thể xuất hiện ở cả vị trí cũ và mới.
10. **Không xóa ô rỗng:** hash map giữ nhiều bucket không còn dữ liệu.
11. **Không khử trùng lặp ID:** đối tượng phủ nhiều ô có thể xuất hiện nhiều lần trong kết quả.
12. **Lưu đối tượng lớn chỉ vào ô chứa tâm:** truy vấn cắt qua phần còn lại của đối tượng có thể bỏ sót nó.
13. **Cho rằng hash map loại bỏ mọi va chạm:** hash map xử lý collision nội bộ bằng so sánh khóa; khóa ô vẫn phải được giữ đầy đủ.
14. **Cho rằng query luôn O(1):** chi phí phụ thuộc số ô C và số ứng viên k.
15. **Dùng lưới đều cho mật độ cực kỳ không đều mà không đo đạc:** quadtree hoặc R-tree có thể phù hợp hơn.
16. **Không kiểm tra NaN/vô cực:** phép floor và so sánh tọa độ có thể không còn ý nghĩa.
17. **Không phân biệt broad phase và narrow phase:** lưới chỉ tạo ứng viên, chưa chứng minh giao cắt chính xác.

## 15. Bài tập tự kiểm tra

Giả sử lưới vuông có gốc (0,0), cell size bằng 10 và dùng floor.

**Câu 1.** Điểm (4,7) thuộc ô nào?

**Câu 2.** Điểm (10,7) thuộc ô nào nếu ô dùng biên trái đóng, biên phải mở?

**Câu 3.** Điểm (−0.1,7) thuộc ô nào? Vì sao `int` không thể thay `floor`?

**Câu 4.** Miền [0,25)×[0,18) dùng ô vuông cạnh 10 cần bao nhiêu cột và hàng?

**Câu 5.** Vì sao sparse grid phù hợp hơn dense grid khi miền rất rộng nhưng chỉ có vài điểm?

**Câu 6.** Một truy vấn hình chữ nhật giao 12 ô và thu được 40 ứng viên. Vì sao kết quả cuối có thể ít hơn 40?

**Câu 7.** Nếu một đối tượng phủ 6 ô, cần xử lý thế nào để nó chỉ xuất hiện một lần trong kết quả truy vấn?

**Câu 8.** Nêu một hậu quả khi cell size quá nhỏ và một hậu quả khi cell size quá lớn.

**Câu 9.** Nếu tất cả n điểm nằm trong cùng một ô, query đi qua ô đó có thể tốn bao nhiêu thời gian?

**Câu 10.** Khi dùng lưới cho phát hiện va chạm, vì sao vẫn cần narrow phase?

**Câu 11.** Nếu tọa độ điểm được cập nhật nhưng ID vẫn ở bucket cũ, lỗi nào có thể xảy ra?

**Câu 12.** Nêu một tình huống quadtree hoặc R-tree có thể phù hợp hơn uniform grid.

### Gợi ý đáp án

1. (0,0), vì cả hai tọa độ nằm trong [0,10).
2. (1,0), vì x=10 thuộc ô bắt đầu tại 10.
3. (−1,0), vì floor(−0.01)=−1; cắt về 0 sẽ cho 0 và gán nhầm ô.
4. columns=ceil(25/10)=3 và rows=ceil(18/10)=2.
5. Dense grid phải cấp phát mọi ô, kể cả ô rỗng; sparse grid chỉ lưu ô có dữ liệu.
6. Một số ứng viên nằm trong các ô giao vùng nhưng tọa độ thật ở ngoài hình chữ nhật; cần lọc chính xác.
7. Gom ID vào set hoặc đánh dấu đã thấy trước khi kiểm tra để khử trùng lặp.
8. Ô nhỏ: nhiều ô cần duyệt hoặc đối tượng lớn bị nhân bản nhiều lần. Ô lớn: mỗi ô chứa nhiều ứng viên giả.
9. O(n) do phải kiểm tra tất cả n điểm trong ô.
10. Các bounding box cùng ô chỉ là ứng viên; chúng có thể không thực sự giao nhau.
11. Truy vấn vùng mới có thể không tìm thấy điểm, còn truy vấn vùng cũ có thể trả về điểm đã di chuyển.
12. Quadtree khi mật độ không đều cần chia thích nghi; R-tree khi lập chỉ mục nhiều bounding box của đối tượng hình học.

## Ghi nhớ

Lưới không gian chia miền thành ô và ánh xạ tọa độ sang chỉ số nguyên bằng floor. Với gốc (x₀,y₀) và kích thước ô (sₓ,sᵧ), chỉ số là floor((x−x₀)/sₓ), floor((y−y₀)/sᵧ). Dùng ô nửa mở giúp mỗi điểm thuộc đúng một ô; floor xử lý đúng tọa độ âm.

Dense grid lưu mọi ô bằng mảng, phù hợp miền hữu hạn và dày. Sparse grid lưu các ô có dữ liệu bằng hash map, phù hợp miền rộng và thưa. Truy vấn vùng thu thập ứng viên từ các ô giao vùng rồi lọc chính xác bằng tọa độ/hình học thật.

Kích thước ô cân bằng số ô phải duyệt với số ứng viên trong mỗi ô. Với điểm, insert/remove kỳ vọng O(1), query hình chữ nhật O(C+k), bộ nhớ O(n+m); worst-case query vẫn O(n). Đối tượng có kích thước có thể phủ nhiều ô và cần khử trùng lặp ID. Nếu mật độ không đều hoặc đối tượng hình học phức tạp, hãy cân nhắc quadtree, k-d tree hoặc R-tree.

