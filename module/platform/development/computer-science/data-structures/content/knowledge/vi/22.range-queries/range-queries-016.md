# Truy vấn hai chiều và chi phí tăng theo số chiều

## 1. Khi một truy vấn đoạn không còn nằm trên một đường thẳng

Trong mảng một chiều, truy vấn đoạn thường hỏi về các phần tử từ chỉ số l đến r: tổng, cực tiểu, cực đại hoặc số phần tử thỏa điều kiện. Nhưng nhiều dữ liệu có vị trí theo hai tọa độ:

- Bản đồ có trục ngang và trục dọc.
- Bảng điểm có hàng và cột.
- Ảnh số có chiều rộng và chiều cao.
- Dữ liệu bán hàng có thời gian và khu vực.
- Tập điểm trong mặt phẳng có tọa độ (x, y).

Khi đó, vùng truy vấn thường là một hình chữ nhật thay vì một đoạn thẳng. Ví dụ, ta muốn tính tổng giá trị của mọi ô trong hình chữ nhật có góc trái trên (x1,y1) và góc phải dưới (x2,y2).

Đây là **truy vấn đoạn hai chiều** (*2D range query*), một trường hợp của truy vấn vùng trực giao (*orthogonal range query*). Với d chiều, vùng truy vấn tổng quát là một hộp có các biên song song với các trục tọa độ.

Khó khăn tăng lên khi số chiều tăng: bảng dữ liệu có thể cần nhiều ô hơn, phép cộng trừ bao hàm–loại trừ có nhiều góc hơn, và cấu trúc chỉ mục thường cần thêm bộ nhớ cùng các tầng tìm kiếm.

Trong chương **Truy vấn đoạn** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này tập trung vào truy vấn hình chữ nhật hai chiều và cách chi phí thay đổi khi mở rộng lên nhiều chiều. Ta sẽ phân biệt lưới dày với tập điểm thưa, xây dựng prefix sum 2D, dùng Fenwick tree 2D khi có cập nhật điểm, so sánh với segment tree và range tree, rồi rút ra cách chọn cấu trúc theo loại dữ liệu và workload.

**Sau bài học, bạn có thể:**

1. Mô tả truy vấn hình chữ nhật trên ma trận hoặc tập điểm hai chiều.
2. Dùng bao hàm–loại trừ để tính tổng hình chữ nhật từ bảng prefix sum 2D.
3. Phân biệt cấu trúc phù hợp cho dữ liệu tĩnh và dữ liệu có cập nhật.
4. Cài đặt truy vấn tổng 2D tĩnh và Fenwick tree 2D.
5. Giải thích vì sao truy vấn d chiều có thể cần 2^d góc trong công thức prefix sum.
6. Ước lượng sự tăng trưởng bộ nhớ và thời gian khi số chiều tăng.
7. Chọn giữa prefix sum, Fenwick tree, segment tree, range tree và quét trực tiếp.

## 2. Mô hình dữ liệu hai chiều

Có hai mô hình phổ biến. Chúng có cùng hình học truy vấn nhưng khác cách lưu trữ.

### 2.1. Lưới hoặc ma trận dày

Ta có ma trận A gồm n hàng và m cột. Mỗi ô (i,j) chứa một giá trị:

\[
A[i][j],\quad 0\le i<n,\quad 0\le j<m.
\]

Một truy vấn hình chữ nhật lấy các hàng từ r1 tới r2 và các cột từ c1 tới c2. Nếu dùng chỉ số bao gồm hai đầu mút:

\[
Q=[r_1,r_2]\times[c_1,c_2].
\]

Ví dụ:

```text
       c0  c1  c2  c3  c4
    +---+---+---+---+---+
r0  | 1 | 2 | 3 | 4 | 5 |
    +---+---+---+---+---+
r1  | 6 | 7 | 8 | 9 | 1 |
    +---+---+---+---+---+
r2  | 2 | 3 | 4 | 5 | 6 |
    +---+---+---+---+---+
r3  | 7 | 8 | 9 | 1 | 2 |
    +---+---+---+---+---+

Truy vấn [r1..r2] × [c1..c3]
chọn một hình chữ nhật gồm 2 hàng và 3 cột.
```

Với ma trận dày, mọi vị trí trong miền đều có thể tồn tại, kể cả ô chứa 0.

### 2.2. Tập điểm thưa

Trong không gian tọa độ, dữ liệu có thể chỉ gồm một số điểm:

\[
P=\{(x_i,y_i,w_i)\mid 1\le i\le N\}.
\]

Mỗi điểm có tọa độ (xi,yi) và có thể mang trọng số wi. Một truy vấn hình chữ nhật hỏi tổng trọng số, số điểm, hoặc liệt kê các điểm nằm trong:

\[
[x_1,x_2]\times[y_1,y_2].
\]

Miền tọa độ có thể rất lớn, nhưng số điểm thực tế nhỏ. Ví dụ, bản đồ có tọa độ nguyên từ 0 tới một tỷ nhưng chỉ lưu vài trăm nghìn địa điểm. Tạo ma trận một tỷ nhân một tỷ là không khả thi; cần cấu trúc thưa hoặc nén tọa độ.

### 2.3. Phải lưu rõ miền tọa độ

Với lưới, kích thước n × m xác định miền hợp lệ. Với tập điểm, tọa độ có thể âm, lớn, thực hoặc rời rạc. Cần xác định:

- Truy vấn dùng biên đóng [x1,x2] hay biên nửa mở [x1,x2).
- Điểm nằm đúng trên biên có được tính không.
- Nhiều điểm có thể trùng tọa độ không.
- Giá trị tại tọa độ là một ô, một điểm hay tổng hợp nhiều bản ghi.

Định nghĩa biên ngay từ đầu giúp tránh lỗi lệch một đơn vị trong công thức và code.

## 3. Các loại truy vấn vùng

Một truy vấn vùng không chỉ có một dạng kết quả.

| Loại truy vấn | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Sum | Tổng trọng số trong vùng là bao nhiêu? | Tổng doanh thu trong vùng thời gian–khu vực |
| Count | Có bao nhiêu điểm/ô trong vùng? | Số cửa hàng trong một hình chữ nhật |
| Min/Max | Giá trị nhỏ nhất/lớn nhất trong vùng? | Nhiệt độ cực đại trong vùng ảnh |
| Reporting | Những điểm nào nằm trong vùng? | Liệt kê địa điểm trên bản đồ |
| Aggregate có điều kiện | Tổng các bản ghi thỏa thêm bộ lọc? | Tổng đơn hàng trạng thái đã giao |

Một cấu trúc hỗ trợ tổng chưa chắc hỗ trợ min/max hoặc liệt kê điểm hiệu quả. Cần chọn cấu trúc theo phép gộp (*aggregate*) và loại truy vấn thực tế.

### 3.1. Truy vấn tổng và tính kết hợp

Tổng có tính kết hợp và có phần tử đơn vị 0:

\[
(a+b)+c=a+(b+c),\qquad a+0=a.
\]

Quan trọng hơn, tổng có phép trừ nên ta có thể lấy tổng của vùng con bằng cách cộng trừ các prefix sum. Min và max không có phép nghịch đảo tương tự: từ min của hai vùng prefix không thể suy ra min của hình chữ nhật bằng bao hàm–loại trừ.

Đó là lý do prefix sum 2D rất tự nhiên cho tổng và đếm, nhưng không tự giải quyết mọi loại truy vấn vùng.

## 4. Bảng prefix sum hai chiều

Với ma trận A, định nghĩa prefix sum:

\[
P[i][j]=\sum_{0\le r<i,\ 0\le c<j} A[r][c].
\]

Ta dùng bảng P có kích thước (n+1) × (m+1). Hàng 0 và cột 0 đều bằng 0. Vì vậy P[i][j] là tổng của hình chữ nhật từ góc trên trái tới trước hàng i và cột j.

Với chỉ số ma trận 0-based, công thức xây dựng:

\[
P[i+1][j+1]
=A[i][j]+P[i][j+1]+P[i+1][j]-P[i][j].
\]

Hai prefix phía trên và bên trái được cộng vào; vùng giao nhau bị cộng hai lần nên phải trừ một lần.

### 4.1. Minh họa bao hàm–loại trừ khi xây prefix

```text
P[i][j+1]       P[i+1][j]
    +----------------+
    |       A[i][j]  |
    |                |
    +----------------+

Vùng giao giữa hai prefix bị tính hai lần.
Trừ P[i][j] để chỉ tính mỗi ô đúng một lần.
```

## 5. Tổng hình chữ nhật bằng bốn góc

Ta muốn tính tổng ma trận trong hình chữ nhật bao gồm:

\[
r_1\le r\le r_2,\qquad c_1\le c\le c_2.
\]

Từ bảng prefix sum, lấy prefix tới góc dưới phải, trừ phần nằm phía trên, trừ phần nằm bên trái, rồi cộng lại phần giao bị trừ hai lần:

\[
\begin{aligned}
S={}&P[r_2+1][c_2+1]\\
&-P[r_1][c_2+1]\\
&-P[r_2+1][c_1]\\
&+P[r_1][c_1].
\end{aligned}
\]

Đây là công thức bao hàm–loại trừ bốn góc.

### 5.1. Vì sao phải cộng lại góc trên trái?

Hai vùng bị trừ:

- Các hàng phía trên r1.
- Các cột phía trái c1.

Phần giao giữa chúng nằm ở hình chữ nhật phía trên-trái. Phần giao này đã bị trừ hai lần, trong khi ban đầu nó chỉ được tính một lần trong prefix lớn. Vì vậy phải cộng lại một lần.

```text
                 c1          c2
          +----------------------+
          | vùng A |             |
     r1   +--------+-------------+
          |        |             |
          |        |   vùng cần  |
          |        |   truy vấn  |
     r2   +--------+-------------+

Tổng vùng cần truy vấn:
prefix lớn - prefix trên - prefix trái + prefix giao.
```

## 6. Cài đặt prefix sum 2D bằng Python

Hàm dưới đây nhận ma trận hình chữ nhật, xây prefix một lần và trả về đối tượng có thể truy vấn nhiều hình chữ nhật.

```python
class PrefixSum2D:
    def __init__(self, matrix):
        rows = len(matrix)
        cols = len(matrix[0]) if rows else 0

        if any(len(row) != cols for row in matrix):
            raise ValueError("matrix must be rectangular")

        self.rows = rows
        self.cols = cols
        self.prefix = [
            [0] * (cols + 1)
            for _ in range(rows + 1)
        ]

        for r in range(rows):
            row_running = 0
            for c in range(cols):
                row_running += matrix[r][c]
                self.prefix[r + 1][c + 1] = (
                    self.prefix[r][c + 1] + row_running
                )

    def rectangle_sum(self, r1, c1, r2, c2):
        # Chỉ số đầu vào 0-based, hai đầu mút đều được lấy.
        if not (0 <= r1 <= r2 < self.rows):
            raise IndexError("invalid row range")
        if not (0 <= c1 <= c2 < self.cols):
            raise IndexError("invalid column range")

        p = self.prefix
        return (
            p[r2 + 1][c2 + 1]
            - p[r1][c2 + 1]
            - p[r2 + 1][c1]
            + p[r1][c1]
        )


matrix = [
    [1, 2, 3, 4],
    [5, 6, 7, 8],
    [9, 1, 2, 3],
]

prefix = PrefixSum2D(matrix)
assert prefix.rectangle_sum(0, 0, 2, 3) == 51
assert prefix.rectangle_sum(1, 1, 2, 2) == 16
assert prefix.rectangle_sum(0, 1, 1, 2) == 18
```

### 6.1. Độ phức tạp

Với ma trận n × m:

- Xây bảng prefix: O(nm).
- Bộ nhớ prefix: O(nm).
- Mỗi truy vấn hình chữ nhật: O(1).

Nếu chỉ có một truy vấn, xây prefix có thể tốn hơn quét trực tiếp hình chữ nhật. Prefix sum phát huy lợi thế khi có nhiều truy vấn trên cùng dữ liệu tĩnh.

## 7. Cập nhật dữ liệu làm thay đổi lựa chọn cấu trúc

Prefix sum 2D ở phần trước phù hợp khi ma trận không thay đổi sau khi xây bảng. Nếu một ô thay đổi, nhiều prefix ở phía dưới và bên phải có thể bị ảnh hưởng.

Ví dụ thay A[1][1] thêm delta sẽ làm thay đổi mọi P[i][j] với i > 1 và j > 1. Trong trường hợp xấu, cập nhật prefix sum trực tiếp cần O(nm).

Nếu workload gồm:

- Cập nhật giá trị tại một ô.
- Hỏi tổng nhiều hình chữ nhật.

ta cần cấu trúc hỗ trợ cả hai thao tác hiệu quả, chẳng hạn **Fenwick tree hai chiều** (*2D Binary Indexed Tree*) hoặc segment tree hai chiều.

### 7.1. Bảng chọn nhanh

| Workload | Cấu trúc nên cân nhắc |
| --- | --- |
| Ma trận tĩnh, nhiều truy vấn tổng | Prefix sum 2D |
| Ma trận có cập nhật điểm và truy vấn tổng | Fenwick tree 2D |
| Truy vấn min/max hoặc phép gộp không có nghịch đảo | Segment tree 2D hoặc cấu trúc chuyên biệt |
| Tập điểm thưa, tọa độ lớn | Nén tọa độ, Fenwick thưa hoặc range tree |
| Chỉ có rất ít truy vấn | Quét trực tiếp vùng |

## 8. Fenwick tree hai chiều

Fenwick tree 1D lưu các tổng khối để hỗ trợ cập nhật điểm và truy vấn prefix trong O(log n). Phiên bản hai chiều áp dụng ý tưởng tương tự trên cả hai trục.

Ta dùng mảng tree kích thước (n+1) × (m+1) và chỉ số nội bộ bắt đầu từ 1.

Hai hàm chỉ số:

\[
lowbit(i)=i\ \&\ (-i).
\]

- Khi cập nhật một điểm (x,y), đi lên theo các khối Fenwick ở cả hai chiều.
- Khi hỏi prefix (x,y), đi xuống qua các khối trong cả hai chiều.

Mỗi vòng lặp theo một chiều có O(log n) hoặc O(log m) bước. Hai chiều lồng nhau tạo chi phí O(log n log m).

### 8.1. Cập nhật điểm

Giả sử muốn cộng delta vào ô (x,y) với tọa độ đầu vào 0-based. Chuyển sang 1-based:

\[
i=x+1,\qquad j=y+1.
\]

Với mỗi i, cập nhật các j trong khối Fenwick:

```text
i = x + 1
while i <= n:
    j = y + 1
    while j <= m:
        tree[i][j] += delta
        j += lowbit(j)
    i += lowbit(i)
```

### 8.2. Truy vấn prefix

Prefix (x,y) là tổng các ô có hàng 0..x và cột 0..y. Nếu x < 0 hoặc y < 0, prefix rỗng có tổng 0.

```text
result = 0
i = x + 1
while i > 0:
    j = y + 1
    while j > 0:
        result += tree[i][j]
        j -= lowbit(j)
    i -= lowbit(i)
```

Mỗi truy vấn prefix tốn O(log n log m).

## 9. Cài đặt Fenwick tree 2D

Phiên bản sau hỗ trợ cộng delta tại một ô và truy vấn tổng hình chữ nhật đóng hai đầu mút. Nó dùng lưới dày có kích thước biết trước.

```python
class Fenwick2D:
    def __init__(self, rows, cols):
        if rows < 0 or cols < 0:
            raise ValueError("dimensions must be non-negative")

        self.rows = rows
        self.cols = cols
        self.tree = [
            [0] * (cols + 1)
            for _ in range(rows + 1)
        ]

    @staticmethod
    def _lowbit(index):
        return index & -index

    def add(self, row, col, delta):
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            raise IndexError("cell outside the grid")

        i = row + 1
        while i <= self.rows:
            j = col + 1
            while j <= self.cols:
                self.tree[i][j] += delta
                j += self._lowbit(j)
            i += self._lowbit(i)

    def prefix_sum(self, row, col):
        # Prefix đóng [0..row] x [0..col].
        if row < 0 or col < 0:
            return 0
        if row >= self.rows or col >= self.cols:
            raise IndexError("prefix endpoint outside the grid")

        result = 0
        i = row + 1
        while i > 0:
            j = col + 1
            while j > 0:
                result += self.tree[i][j]
                j -= self._lowbit(j)
            i -= self._lowbit(i)
        return result

    def rectangle_sum(self, r1, c1, r2, c2):
        if not (0 <= r1 <= r2 < self.rows):
            raise IndexError("invalid row range")
        if not (0 <= c1 <= c2 < self.cols):
            raise IndexError("invalid column range")

        return (
            self.prefix_sum(r2, c2)
            - self.prefix_sum(r1 - 1, c2)
            - self.prefix_sum(r2, c1 - 1)
            + self.prefix_sum(r1 - 1, c1 - 1)
        )


bit = Fenwick2D(3, 4)
bit.add(0, 0, 1)
bit.add(0, 1, 2)
bit.add(1, 1, 6)
bit.add(2, 3, 5)

assert bit.rectangle_sum(0, 0, 2, 3) == 14
assert bit.rectangle_sum(0, 1, 1, 1) == 8

bit.add(1, 1, 4)  # tăng ô (1, 1) thêm 4
assert bit.rectangle_sum(1, 1, 1, 1) == 10
```

### 9.1. Phân tích độ phức tạp

Với lưới n × m:

| Thao tác | Thời gian |
| --- | ---: |
| add(row, col, delta) | O(log n log m) |
| prefix_sum(row, col) | O(log n log m) |
| rectangle_sum(...) | O(log n log m) |
| Bộ nhớ | O(nm) |

Truy vấn hình chữ nhật gọi bốn prefix sum, nhưng hệ số 4 là hằng số nên bậc vẫn là O(log n log m).

### 9.2. Cập nhật gán giá trị

Fenwick tree ở trên hỗ trợ phép cộng delta. Nếu muốn gán ô từ giá trị cũ old thành new, hãy gọi:

\[
add(row,col,new-old).
\]

Muốn làm điều này, ứng dụng phải lưu giá trị hiện tại của từng ô hoặc có cách lấy nó. Fenwick tree không tự cung cấp giá trị điểm riêng chỉ từ một truy vấn tổng vùng.

## 10. Ví dụ so sánh prefix sum và Fenwick 2D

Giả sử ma trận ban đầu:

```text
1  2  0
3  4  1
0  2  5
```

Tổng toàn bộ ma trận là 18.

- Prefix sum 2D xây bảng một lần; truy vấn toàn ma trận trả 18 trong O(1).
- Nếu ô giữa (1,1) tăng từ 4 lên 7, bảng prefix cũ không còn đúng. Có thể xây lại trong O(nm).
- Fenwick 2D nhận add(1,1,3) trong O(log n log m) rồi truy vấn tổng vùng mới trả 21.

Nếu dữ liệu tĩnh và có hàng triệu truy vấn, prefix sum có thể nhanh hơn đáng kể. Nếu cập nhật và truy vấn xen kẽ, Fenwick tree thường phù hợp hơn.

## 11. Segment tree hai chiều

Một segment tree 2D có thể xem là segment tree theo hàng, trong đó mỗi nút của cây ngoài chứa một cấu trúc segment tree theo cột. Một cách xây dựng khác là segment tree lồng nhau.

Với ma trận dày:

- Truy vấn hình chữ nhật cho phép phép gộp phù hợp thường có chi phí khoảng O(log n log m).
- Cập nhật một ô thường có chi phí O(log n log m).
- Cấu trúc lồng nhau có thể cần O(nm) bộ nhớ với hằng số lớn, tùy cách cài đặt.

Segment tree linh hoạt hơn Fenwick tree cho nhiều phép gộp, đặc biệt khi không có phép nghịch đảo đơn giản. Tuy nhiên, code và bộ nhớ phức tạp hơn.

Không nên xem mọi segment tree 2D là cùng một implementation: cách lưu cây ngoài, cây trong, lazy propagation và phép gộp quyết định chi tiết độ phức tạp cũng như hằng số.

### 11.1. Khi nào cần segment tree 2D?

Cân nhắc khi:

- Cần min/max hoặc phép gộp khác tổng.
- Có cập nhật và truy vấn vùng xen kẽ.
- Fenwick tree không đáp ứng phép toán cần thiết.
- Kích thước dữ liệu và ngân sách bộ nhớ cho phép.

Với tổng điểm cộng, Fenwick 2D thường đơn giản hơn.

## 12. Range tree cho tập điểm thưa

Nếu chỉ có N điểm trong mặt phẳng, một ma trận n × m có thể lãng phí rất nhiều ô trống. **Range tree** là cấu trúc chỉ mục không gian cho các truy vấn vùng trên tập điểm.

Ý tưởng 2D cơ bản:

1. Xây một cây tìm kiếm theo tọa độ x.
2. Mỗi nút lưu thêm một danh sách hoặc cấu trúc phụ chứa các điểm trong cây con, được sắp theo y.
3. Truy vấn khoảng x phân rã thành một số cây con chuẩn.
4. Trên cấu trúc phụ theo y, tìm các điểm có tọa độ nằm trong [y1,y2].

Với range tree 2D cân bằng tiêu chuẩn:

- Không gian lưu trữ thường là O(N log N).
- Thời gian truy vấn báo cáo điểm thường là O(log² N + k), với k là số điểm được trả về.
- Tiền xử lý thường ở mức O(N log N) với cách xây dựng chuẩn.

Các biến thể dùng fractional cascading có thể giảm một tầng log trong truy vấn, đổi lại việc xây dựng và bảo trì cấu trúc phụ phức tạp hơn.

### 12.1. Reporting khác aggregate

Range tree thường được giới thiệu cho truy vấn báo cáo: trả về danh sách điểm nằm trong hình chữ nhật. Nếu chỉ cần tổng trọng số hoặc số điểm, có thể lưu metadata tổng/count trong các cấu trúc phụ và kết hợp chúng.

Không nên cộng thêm k vào mọi truy vấn nếu truy vấn chỉ trả một số tổng. Thành phần k biểu diễn chi phí xuất k điểm trong bài toán reporting.

## 13. KD-tree và chỉ mục không gian

**KD-tree** phân chia không gian theo từng trục:

- Tầng đầu chia theo x.
- Tầng tiếp theo chia theo y.
- Sau đó luân phiên các trục hoặc chọn trục có độ trải rộng lớn hơn.

Mỗi nút đại diện một điểm hoặc một vùng phân chia. Truy vấn hình chữ nhật có thể bỏ qua toàn bộ vùng nằm ngoài truy vấn và thu nhận toàn bộ vùng nằm trong truy vấn.

KD-tree thường hữu ích cho tìm kiếm không gian, nearest neighbor và truy vấn vùng trên tập điểm. Hiệu năng phụ thuộc cách xây dựng, phân bố điểm, số chiều và hình dạng truy vấn. Trong trường hợp xấu, cây có thể phải thăm nhiều nút hoặc gần như toàn bộ dữ liệu.

Với dữ liệu động có chèn/xóa liên tục, KD-tree cũng cần chiến lược tái cân bằng hoặc xây dựng lại. Không có một bảo đảm đơn giản duy nhất phù hợp cho mọi phân bố dữ liệu và mọi dạng truy vấn.

## 14. Từ hai chiều lên d chiều

Trong d chiều, một vùng trực giao có dạng:

\[
R=[l_1,r_1]\times[l_2,r_2]\times\dots\times[l_d,r_d].
\]

Mỗi chiều có một khoảng độc lập. Một điểm nằm trong vùng nếu mọi tọa độ của nó đều thỏa điều kiện trong chiều tương ứng.

Ví dụ:

- 1D: một đoạn trên trục số.
- 2D: hình chữ nhật.
- 3D: hình hộp chữ nhật.
- 4D: một hộp theo bốn thuộc tính, chẳng hạn thời gian, x, y và mức giá.

Hình dạng trực quan khó vẽ khi d > 3, nhưng định nghĩa tích Descartes vẫn rõ ràng.

## 15. Bao hàm–loại trừ có 2^d góc

Trong một chiều, tổng đoạn có thể lấy từ hai prefix:

\[
S(l,r)=P(r)-P(l-1).
\]

Trong hai chiều, có bốn góc prefix. Trong ba chiều, có tám góc. Tổng quát, mỗi chiều tạo hai lựa chọn biên trong công thức bao hàm–loại trừ, nên có:

\[
\boxed{2^d\text{ hạng prefix}.}
\]

Định nghĩa prefix d chiều P(a1,...,ad) là tổng của mọi ô có tọa độ từ 1 tới ai trên từng trục; nếu một ai bằng 0 thì prefix bằng 0. Với định nghĩa này, tổng hộp đóng có thể viết:

\[
S(R)=
\sum_{b\in\{0,1\}^{d}}
(-1)^{d-\sum_i b_i}
P(q_1(b_1),\ldots,q_d(b_d)),
\]

trong đó q_i(1)=r_i và q_i(0)=l_i-1 với quy ước chỉ số nguyên 1-based. Mỗi vector nhị phân chọn biên phải hoặc biên trước biên trái ở từng chiều. Sau khi đã xây bảng prefix dày, một truy vấn cần 2^d lần đọc prefix và phép cộng trừ, tức O(2^d) thời gian.

### 15.1. Bảng số hạng theo số chiều

| Số chiều d | Số prefix cần kết hợp | Hình dung |
| ---: | ---: | --- |
| 1 | 2 | Đoạn |
| 2 | 4 | Hình chữ nhật |
| 3 | 8 | Hình hộp |
| 4 | 16 | Hộp bốn chiều |
| 5 | 32 | Hộp năm chiều |
| 10 | 1.024 | Hộp mười chiều |

Số hạng tăng theo hàm mũ của số chiều. Công thức vẫn đúng, nhưng triển khai trực tiếp trở nên nặng khi d lớn.

### 15.2. Ví dụ ba chiều

Với khối [x1..x2] × [y1..y2] × [z1..z2], có tám prefix:

- Cộng prefix ở góc phải-phải-phải.
- Trừ ba prefix có đúng một tọa độ lấy biên trước.
- Cộng ba prefix có đúng hai tọa độ lấy biên trước.
- Trừ prefix có cả ba tọa độ lấy biên trước.

Quy tắc dấu xen kẽ chính là bao hàm–loại trừ.

## 16. Chi phí bộ nhớ tăng theo số chiều

Nếu mỗi chiều có M vị trí và ta lưu một tensor dày, số ô là:

\[
M^d.
\]

Ví dụ:

| Mỗi chiều có M vị trí | 2 chiều | 3 chiều | 4 chiều |
| ---: | ---: | ---: | ---: |
| 100 | 10.000 | 1.000.000 | 100.000.000 |
| 1.000 | 1.000.000 | 1.000.000.000 | 1.000.000.000.000 |

Ngay cả khi mỗi chiều chỉ có 1.000 vị trí, tensor 4D đã có một nghìn tỷ ô. Vì vậy, cách lưu dày thường chỉ khả thi ở số chiều thấp hoặc kích thước mỗi chiều nhỏ.

### 16.1. Tăng theo tích kích thước từng chiều

Nếu kích thước mỗi chiều khác nhau là n1, n2, ..., nd, số ô là:

\[
\prod_{i=1}^{d}n_i.
\]

Không nhất thiết mọi chiều đều có cùng số vị trí. Một chiều có cardinality rất lớn cũng có thể làm tensor dày vượt ngân sách.

### 16.2. Cấu trúc thưa giảm phần ô không tồn tại

Nếu chỉ có N điểm thực tế và N nhỏ hơn nhiều so với tích kích thước miền, có thể dùng:

- Hash map theo tọa độ.
- Fenwick tree thưa với nén tọa độ offline.
- Range tree hoặc KD-tree.
- Chia khối hoặc cấu trúc phân cấp theo không gian.

Cấu trúc thưa không làm mọi truy vấn tự động thành hằng số; nó chuyển chi phí sang chỉ mục và thao tác tìm kiếm.

## 17. Fenwick tree d chiều và chi phí logarit

Fenwick tree có thể mở rộng lên d chiều. Mỗi lần cập nhật điểm chạy vòng lặp Fenwick lồng nhau qua mọi chiều. Với kích thước n1, ..., nd, chi phí cập nhật hoặc prefix query có dạng:

\[
O\left(\prod_{i=1}^{d}\log n_i\right).
\]

Nếu mỗi chiều có khoảng n vị trí:

\[
O((\log n)^d).
\]

Một truy vấn hộp dùng 2^d prefix query theo bao hàm–loại trừ, nên bậc thời gian:

\[
O\left(2^d(\log n)^d\right)
\]

với cách triển khai trực tiếp và kích thước các chiều tương đương.

Mảng Fenwick dày vẫn cần O(∏ n_i) bộ nhớ. Có thể tránh tensor dày bằng Fenwick thưa hoặc cấu trúc nén, nhưng cách cài đặt phức tạp hơn.

## 18. Nén tọa độ cho dữ liệu thưa

Giả sử tọa độ x là:

\[
\{10,\ 1{,}000{,}000,\ 9{,}000{,}000{,}000\}.
\]

Nếu chỉ cần bảo toàn thứ tự, ta có thể nén thành:

\[
\{1,2,3\}.
\]

Nén tọa độ thay giá trị lớn bằng chỉ số thứ hạng:

1. Thu thập các tọa độ cần hỗ trợ.
2. Loại trùng và sắp xếp.
3. Gán chỉ số 1-based hoặc 0-based cho mỗi tọa độ.
4. Dùng chỉ số nén trong cấu trúc dữ liệu.
5. Khi truy vấn, dùng tìm kiếm nhị phân để chuyển biên thực thành biên thứ hạng.

### 18.1. Nén hai chiều

Với tập điểm (x,y), có thể nén trục x và y độc lập nếu cấu trúc chỉ cần thứ tự từng trục. Tuy nhiên, tạo một ma trận |X| × |Y| vẫn có thể quá lớn nếu điểm thưa.

Một Fenwick 2D nén cho dữ liệu điểm cập nhật offline thường dùng Fenwick ngoài theo x; tại mỗi nút Fenwick ngoài, lưu danh sách các tọa độ y có thể xuất hiện trong vùng nút đó và một Fenwick nhỏ bên trong. Mỗi điểm chỉ được ghi vào O(log N) danh sách y, giúp bộ nhớ thường ở mức O(N log N) thay vì O(|X||Y|). Với cách cài đặt chuẩn, cập nhật điểm và truy vấn prefix thường tốn O(log² N); truy vấn hình chữ nhật kết hợp bốn prefix vẫn có bậc O(log² N).

Đây là một cấu trúc phức tạp hơn mảng Fenwick 2D dày. Nó thường cần biết trước tập tọa độ có thể cập nhật; nếu tọa độ mới xuất hiện tùy ý, cần chiến lược tái xây dựng hoặc cấu trúc động khác.

### 18.2. Biên truy vấn sau nén

Nếu truy vấn dùng khoảng đóng [x1,x2], tìm:

- Chỉ số đầu tiên có tọa độ >= x1.
- Chỉ số cuối cùng có tọa độ <= x2.

Nếu dùng khoảng nửa mở [x1,x2), tìm:

- Chỉ số đầu tiên có tọa độ >= x1.
- Chỉ số đầu tiên có tọa độ >= x2 làm biên kết thúc loại trừ.

Không nên dùng phép ánh xạ tọa độ bằng dictionary cho biên truy vấn nếu biên không nhất thiết xuất hiện trong dữ liệu; dùng lower_bound/bisect để tìm vị trí chèn phù hợp.

## 19. Đếm và tổng trên tập điểm

Nếu mỗi điểm có trọng số w, ta có thể xem nó là một cập nhật điểm vào cấu trúc cộng:

- Để đếm điểm, dùng trọng số 1.
- Để tính tổng trọng số, dùng w.
- Để tính tổng doanh thu, dùng giá trị doanh thu tại điểm.

Một truy vấn hình chữ nhật dùng cùng cấu trúc, chỉ khác giá trị được cộng.

Nếu nhiều bản ghi trùng tọa độ:

- Có thể cộng gộp chúng thành một điểm có tổng trọng số.
- Hoặc giữ từng bản ghi riêng nếu cần reporting theo ID.

Với count/sum, cộng gộp thường đơn giản. Với truy vấn liệt kê từng bản ghi, phải giữ định danh riêng hoặc một danh sách payload tại tọa độ.

## 20. Các loại phép gộp không thể dùng prefix subtraction trực tiếp

Prefix sum hoạt động nhờ phép trừ. Với một số phép toán khác:

- min: không thể lấy min hình chữ nhật bằng cách trừ hai min prefix.
- max: không có phép trừ để loại phần thừa.
- gcd: không có nghịch đảo tổng quát.
- OR: không thể loại bỏ phần tử đã gộp bằng phép XOR/OR một cách tổng quát trong mọi trường hợp.

Một số cấu trúc thay thế:

| Phép gộp | Cấu trúc có thể cân nhắc |
| --- | --- |
| Sum/count với cập nhật điểm | Fenwick 2D |
| Sum/count tĩnh | Prefix sum 2D |
| Min/max có cập nhật | Segment tree 2D hoặc cấu trúc chuyên biệt |
| Min/max tĩnh | Sparse table đa chiều hoặc decomposition phù hợp |
| Liệt kê điểm trong hộp | Range tree, KD-tree |

Lựa chọn chính xác còn phụ thuộc cập nhật, số truy vấn, kích thước miền và yêu cầu trả kết quả.

## 21. Quy trình chọn cấu trúc cho truy vấn nhiều chiều

Trước khi cài đặt, hãy trả lời:

1. Dữ liệu là lưới dày hay tập điểm thưa?
2. Có bao nhiêu chiều và kích thước mỗi chiều?
3. Truy vấn cần tổng, đếm, min/max hay liệt kê phần tử?
4. Dữ liệu tĩnh hay có cập nhật?
5. Cập nhật là thay giá trị một điểm, thêm điểm mới hay xóa điểm?
6. Có biết trước toàn bộ tọa độ có thể xuất hiện không?
7. Số truy vấn nhiều hơn hay số cập nhật nhiều hơn?
8. Ngân sách bộ nhớ cho phép tensor dày không?

### 21.1. Một số mẫu workload

**Ảnh tĩnh, nhiều truy vấn tổng vùng:** prefix sum 2D thường phù hợp. Xây một lần O(nm), mỗi truy vấn O(1).

**Bảng dữ liệu có cập nhật điểm liên tục:** Fenwick 2D phù hợp cho tổng/đếm. Cập nhật và truy vấn O(log n log m).

**Tập địa điểm thưa trên bản đồ:** range tree hoặc KD-tree có thể phù hợp hơn ma trận dày. Chọn theo yêu cầu báo cáo điểm, đếm hay nearest neighbor.

**Dữ liệu nhiều chiều:** cân nhắc nén tọa độ, cấu trúc thưa, chia khối hoặc giảm số chiều bằng cách tận dụng miền nghiệp vụ. Tránh cấp phát tensor dày chỉ vì công thức tổng quát cho phép.

**Rất ít truy vấn:** quét trực tiếp các điểm hoặc ô có thể đơn giản và nhanh hơn xây chỉ mục.

## 22. Lỗi thường gặp

### Lỗi 1 — Nhầm chỉ số đóng và nửa mở

Công thức prefix và code phải dùng cùng một quy ước. Bài này dùng đầu vào 0-based với hai đầu mút đóng, còn bảng prefix có hàng/cột sentinel.

### Lỗi 2 — Quên cộng lại vùng giao

Trong công thức bốn góc, vùng trên-trái bị trừ hai lần. Phải cộng lại prefix giao.

### Lỗi 3 — Chỉ lưu endpoint xuất hiện trong cạnh/điểm

Với đồ thị hay dữ liệu không gian, các phần tử cô lập hoặc miền trống vẫn có thể có ý nghĩa. Cần giữ miền hoặc tập phần tử riêng khi bài toán yêu cầu.

### Lỗi 4 — Dùng prefix sum cho dữ liệu thay đổi mà không cập nhật bảng

Một thay đổi điểm ảnh hưởng nhiều prefix. Nếu cập nhật thường xuyên, dùng Fenwick/segment tree hoặc xây lại theo workload.

### Lỗi 5 — Dùng Fenwick cho min/max như dùng cho sum

Fenwick chuẩn dựa trên phép cộng và cập nhật delta. Min/max vùng tổng quát cần cấu trúc khác hoặc biến thể có điều kiện.

### Lỗi 6 — Cho rằng truy vấn d chiều chỉ có thêm một vòng lặp

Số góc trong bao hàm–loại trừ tăng 2^d; bộ nhớ lưới dày tăng theo tích kích thước các chiều.

### Lỗi 7 — Nén tọa độ rồi vẫn cấp phát tích mọi trục

Nén giảm độ lớn từng trục nhưng tích số tọa độ khác nhau vẫn có thể lớn. Dữ liệu thưa cần cấu trúc thưa phù hợp.

### Lỗi 8 — Quên xử lý tọa độ trùng

Nhiều bản ghi có thể cùng tọa độ. Với sum/count có thể cộng gộp; với reporting phải giữ ID hoặc payload riêng.

### Lỗi 9 — Bỏ qua trọng số âm trong tổng

Prefix sum và Fenwick sum vẫn hoạt động với giá trị âm vì phép cộng/trừ vẫn hợp lệ. Không cần giả định mọi ô đều không âm.

### Lỗi 10 — Đánh đồng truy vấn aggregate và reporting

Trả về một tổng không cần xuất mọi điểm. Reporting có thêm chi phí tỷ lệ với số kết quả k.

### Lỗi 11 — Cấp phát mảng dày trong không gian lớn

Hai hoặc ba chiều có thể đã tiêu tốn nhiều bộ nhớ; số chiều cao làm tensor tăng theo hàm tích. Ước lượng số ô trước khi cấp phát.

### Lỗi 12 — Không xác minh biên truy vấn

Kiểm tra r1 <= r2, c1 <= c2, và mọi chỉ số nằm trong miền hợp lệ. Với tọa độ thực, định nghĩa rõ biên đóng/nửa mở.

## 23. Bài tập tự kiểm tra

**Bài 1 — Công thức prefix.** Với ma trận 3×3, hãy viết công thức P[2][2] theo các ô của ma trận.

**Bài 2 — Bốn góc.** Vì sao công thức tổng hình chữ nhật phải có bốn số hạng prefix?

**Bài 3 — Tính tổng.** Ma trận là [[1,2,3],[4,5,6],[7,8,9]]. Tính tổng vùng hàng 1..2 và cột 0..1 theo chỉ số 0-based.

**Bài 4 — Cập nhật.** Vì sao thay một ô có thể làm thay đổi nhiều giá trị trong bảng prefix 2D?

**Bài 5 — Fenwick 2D.** Nếu ma trận có 1.024 hàng và 2.048 cột, một cập nhật điểm có bậc thời gian nào?

**Bài 6 — Đỉnh cô lập/ô rỗng.** Vì sao tập tọa độ hoặc tập đỉnh cần được giữ riêng nếu phần tử không xuất hiện trong bản ghi nào?

**Bài 7 — Số góc.** Truy vấn hộp trong 3D cần bao nhiêu prefix trong bao hàm–loại trừ? Trong 5D thì sao?

**Bài 8 — Bộ nhớ.** Mỗi chiều có 500 vị trí. Tensor dày 3D có bao nhiêu ô? 4D có bao nhiêu?

**Bài 9 — Chọn cấu trúc.** Dữ liệu ma trận tĩnh, chỉ có truy vấn tổng hình chữ nhật. Nên dùng gì và vì sao?

**Bài 10 — Cập nhật động.** Dữ liệu có cập nhật điểm và truy vấn tổng xen kẽ. Vì sao Fenwick 2D phù hợp hơn prefix sum tĩnh?

**Bài 11 — Min.** Vì sao không thể lấy min hình chữ nhật bằng công thức bốn prefix min tương tự tổng?

**Bài 12 — Dữ liệu thưa.** Có một tỷ vị trí tọa độ nhưng chỉ 100.000 điểm. Vì sao không nên cấp phát ma trận dày? Nêu hai lựa chọn.

**Bài 13 — Nén tọa độ.** Nếu truy vấn có biên x=15 nhưng không có điểm nào đúng x=15, vì sao phải dùng lower_bound thay vì tra cứu trực tiếp dictionary tọa độ?

**Bài 14 — Reporting.** Range tree trả về k điểm trong vùng. Vì sao độ phức tạp cần có thành phần +k?

### Gợi ý đáp án chọn lọc

- **Bài 1:** P[2][2] = A[0][0] + A[0][1] + A[1][0] + A[1][1].
- **Bài 2:** Cộng prefix lớn, trừ phần trên và trái, rồi cộng lại phần giao đã bị trừ hai lần.
- **Bài 3:** 4+5+7+8 = 24.
- **Bài 4:** Mọi prefix có góc dưới-phải nằm ở hoặc phía dưới/phải ô thay đổi đều chứa ô đó.
- **Bài 5:** O(log 1024 × log 2048), tức O(log n log m).
- **Bài 6:** Nếu chỉ suy ra phần tử từ bản ghi có liên thuộc, phần tử không xuất hiện trong bản ghi sẽ biến mất khỏi mô hình.
- **Bài 7:** 3D cần 8; 5D cần 32.
- **Bài 8:** 3D có 500³ = 125.000.000 ô; 4D có 500⁴ = 62.500.000.000 ô.
- **Bài 9:** Prefix sum 2D; xây O(nm), truy vấn O(1).
- **Bài 10:** Fenwick 2D cập nhật điểm và truy vấn vùng trong O(log n log m); prefix sum phải cập nhật lại nhiều ô.
- **Bài 11:** Min không có phép nghịch đảo để loại phần thừa; min của prefix không giữ đủ thông tin về phần giao.
- **Bài 12:** Ma trận dày có một nghìn tỷ ô; dùng range tree, KD-tree hoặc Fenwick thưa sau nén tọa độ.
- **Bài 13:** Biên truy vấn có thể nằm giữa hai tọa độ đã nén; lower_bound tìm vị trí thứ hạng phù hợp dù không có khóa chính xác.
- **Bài 14:** Phải xuất từng kết quả, nên chỉ riêng việc ghi k điểm đã tốn Ω(k).

## 24. Ghi nhớ

Truy vấn hai chiều hỏi về hình chữ nhật trên ma trận hoặc tập điểm; truy vấn d chiều hỏi về một hộp trực giao. Với dữ liệu tĩnh và phép cộng, prefix sum 2D xây trong O(nm), truy vấn hình chữ nhật trong O(1) bằng bốn góc. Khi có cập nhật điểm, Fenwick 2D hỗ trợ cập nhật và truy vấn tổng trong O(log n log m) trên lưới dày. Segment tree 2D phù hợp với nhiều phép gộp hơn; range tree và KD-tree hữu ích cho tập điểm thưa và truy vấn không gian. Khi tăng lên d chiều, bao hàm–loại trừ có 2^d prefix, Fenwick d chiều có chi phí logarit theo mọi trục, còn tensor dày cần bộ nhớ bằng tích kích thước các chiều. Hãy phân biệt dữ liệu dày/thưa, tĩnh/động, aggregate/reporting và kiểm tra ngân sách bộ nhớ trước khi chọn cấu trúc.
