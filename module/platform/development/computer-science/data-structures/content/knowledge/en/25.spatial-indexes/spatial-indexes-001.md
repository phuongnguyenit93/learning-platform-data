# Điểm, hộp bao và truy vấn trên dữ liệu nhiều chiều

## 1. Vì sao cần chỉ mục không gian?

Nhiều bài toán lưu dữ liệu có vị trí hoặc tọa độ:

- Bản đồ lưu tọa độ của cửa hàng, trạm xe buýt và giao lộ.
- Hệ thống ảnh lưu vị trí của vùng phát hiện trong ảnh.
- Ứng dụng CAD lưu điểm, đoạn thẳng và hình chữ nhật trong bản vẽ.
- Hệ thống phân tích lưu điểm dữ liệu có nhiều thuộc tính số.
- Trò chơi lưu vị trí nhân vật và vật thể trong không gian 2D hoặc 3D.

Nếu cần tìm mọi điểm nằm trong một vùng, cách đơn giản là duyệt toàn bộ n điểm và kiểm tra từng điểm. Một truy vấn như vậy tốn O(n) phép kiểm tra. Khi số điểm lớn và truy vấn lặp lại thường xuyên, ta cần một **chỉ mục không gian (spatial index)** để loại bỏ sớm những vùng chắc chắn không chứa kết quả.

Hai khái niệm nền tảng là:

- **Điểm nhiều chiều:** một vị trí được mô tả bởi d tọa độ.
- **Hộp bao (bounding box):** một vùng hình chữ nhật trong 2D hoặc hình hộp trong d chiều, bao phủ một tập điểm hay một đối tượng.

Chỉ mục lưu các điểm hoặc nhóm đối tượng cùng với hộp bao của chúng. Khi truy vấn, ta so sánh vùng cần tìm với các hộp bao; nếu hai vùng không giao nhau, có thể bỏ qua toàn bộ nhóm tương ứng.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Chỉ mục không gian** này giới thiệu điểm, hộp bao và cách dùng chúng để tổ chức truy vấn trên dữ liệu nhiều chiều.

Sau bài học, bạn có thể:

1. Biểu diễn điểm trong không gian d chiều.
2. Xây dựng hộp bao trục song song (AABB) cho tập điểm hoặc đối tượng.
3. Kiểm tra điểm nằm trong hộp và hai hộp có giao nhau hay không.
4. Mô tả truy vấn vùng (range query) và truy vấn láng giềng gần nhất.
5. Giải thích cách hộp bao giúp cắt tỉa nhánh trong chỉ mục.
6. Cài đặt KD-tree đơn giản có hộp bao ở mỗi nút.
7. Phân tích chi phí truy vấn, giới hạn trong trường hợp xấu nhất và ảnh hưởng của số chiều.

## 2. Điểm trong không gian d chiều

Một điểm d chiều là bộ có thứ tự gồm d tọa độ:

\[
p=(x_1,x_2,\ldots,x_d).
\]

Ví dụ:

| Không gian | Điểm | Ý nghĩa |
| --- | --- | --- |
| 1D | (7) | Một vị trí trên trục số |
| 2D | (3, 5) | Vị trí trên mặt phẳng |
| 3D | (2, 4, 1) | Vị trí trong không gian |
| 4D | (0.2, 0.8, 12, 5) | Bốn thuộc tính số của một bản ghi |

Các tọa độ không nhất thiết là vị trí địa lý. Chúng có thể là thuộc tính đã được chuẩn hóa, đặc trưng của ảnh hoặc các đại lượng đo được.

### 2.1. Thứ tự tọa độ là một phần của dữ liệu

Điểm (2, 7) khác điểm (7, 2). Mọi thao tác phải dùng cùng thứ tự chiều:

- Chiều 0 có thể là x hoặc longitude.
- Chiều 1 có thể là y hoặc latitude.
- Các chiều tiếp theo phải có ý nghĩa và đơn vị được xác định.

Nếu lúc xây chỉ mục dùng (longitude, latitude) nhưng lúc truy vấn lại dùng (latitude, longitude), kết quả có thể sai dù mỗi giá trị đều hợp lệ.

### 2.2. Các điểm phải cùng số chiều

Một chỉ mục d chiều yêu cầu mọi điểm có đúng d tọa độ. Không thể so sánh trực tiếp điểm 2D với điểm 3D nếu chưa định nghĩa phép ánh xạ hoặc quy tắc chuyển đổi.

Một chiều có thể là số nguyên hoặc số thực. Trong ví dụ Python, tọa độ được chuyển thành float và phải là số hữu hạn; NaN và vô cực bị từ chối để phép so sánh có hành vi nhất quán.

### 2.3. Điểm trùng tọa độ

Hai bản ghi có thể có cùng tọa độ:

~~~text
P1 = (4, 6)
P2 = (4, 6)
~~~

Chúng có thể là hai đối tượng khác nhau ở cùng vị trí. Chỉ mục điểm có thể lưu cả hai bản ghi. Nếu ứng dụng cần phân biệt chúng, hãy lưu thêm ID bản ghi bên cạnh tọa độ.

## 3. Hộp bao trục song song (AABB)

**Axis-aligned bounding box (AABB)** là hộp bao có các cạnh song song với các trục tọa độ. Trong d chiều, hộp được xác định bởi hai vector:

- **lower = (l1, l2, ..., ld):** tọa độ nhỏ nhất theo từng chiều.
- **upper = (u1, u2, ..., ud):** tọa độ lớn nhất theo từng chiều.

Điều kiện hợp lệ:

\[
l_i\le u_i\quad\text{với mọi }i.
\]

Một điểm p nằm trong hộp đóng B khi:

\[
l_i\le p_i\le u_i\quad\text{với mọi }i.
\]

Ví dụ hộp 2D:

~~~text
y
^
|       upper=(8,7)
|       +---------+
|       |  * P    |
|       |         |
|   +---+---------+
|   lower=(2,2)
+--------------------> x
~~~

Hộp bao có thể chỉ chứa một điểm; khi đó lower = upper = điểm đó. Nó cũng có thể có độ rộng bằng 0 ở một số chiều.

### 3.1. Hộp bao của một tập điểm

Với tập điểm S, hộp bao nhỏ nhất song song trục được tính độc lập trên từng chiều:

\[
l_i=\min_{p\in S}p_i,\qquad
u_i=\max_{p\in S}p_i.
\]

Ví dụ:

~~~text
P1 = (1, 4)
P2 = (5, 2)
P3 = (3, 8)
P4 = (7, 5)

lower = (1, 2)
upper = (7, 8)
~~~

Hộp này chứa tất cả bốn điểm. Nó có thể chứa thêm nhiều vị trí không có điểm dữ liệu; đó là vùng trống bên trong hộp bao.

### 3.2. Hộp bao của đối tượng hình học

Một đoạn thẳng, polygon hoặc hình phức tạp cũng có thể được bao bởi AABB. Với polygon, chỉ cần lấy min/max của tất cả tọa độ đỉnh để tạo hộp bao.

Hộp bao thường lớn hơn hoặc bằng vùng thật của đối tượng. Vì vậy, hộp bao phù hợp để **lọc ứng viên nhanh**, nhưng không phải lúc nào cũng đủ để kết luận hai hình học thật sự giao nhau.

## 4. Hộp bao trong d chiều

Trong 3D, AABB là hình hộp chữ nhật có sáu mặt song song với các mặt phẳng tọa độ. Trong d chiều, nó là tích Descartes của d đoạn:

\[
B=[l_1,u_1]\times[l_2,u_2]\times\cdots\times[l_d,u_d].
\]

Mỗi chiều đóng góp một khoảng độc lập. Điểm thuộc hộp khi nó thuộc tất cả d khoảng.

Ví dụ 3D:

~~~text
lower = (0, 2, 1)
upper = (5, 8, 4)

P = (3, 5, 2)  -> nằm trong hộp
Q = (3, 9, 2)  -> nằm ngoài hộp vì chiều thứ hai vượt 8
~~~

Số chiều d ảnh hưởng trực tiếp đến chi phí:

- Kiểm tra một điểm trong hộp cần O(d).
- Kiểm tra hai hộp giao nhau cần O(d).
- Tính khoảng cách từ điểm tới hộp cần O(d).

Khi d là hằng số nhỏ như 2 hoặc 3, các phép này rất rẻ. Khi d tăng cao, chi phí tính toán và hiệu quả cắt tỉa đều có thể thay đổi đáng kể.

## 5. Quy ước biên: hộp đóng và hộp nửa mở

Trong bài này, AABB mặc định là **hộp đóng**:

\[
[l_i,u_i].
\]

Điểm nằm đúng trên biên được xem là thuộc hộp. Hai hộp chỉ chạm cạnh hoặc chạm góc cũng được xem là giao nhau.

Ví dụ hai hộp 1D:

~~~text
A = [1, 4]
B = [4, 7]
~~~

Theo quy ước đóng, chúng giao nhau tại điểm 4.

Một số ứng dụng như phân vùng ô lưới dùng hộp nửa mở [lower, upper) để tránh một điểm trên ranh giới thuộc đồng thời hai ô kề nhau. Cả hai quy ước đều có thể dùng, nhưng phải thống nhất giữa:

- Xây hộp.
- Kiểm tra điểm thuộc hộp.
- Kiểm tra giao nhau.
- Chia vùng và phân trang.

Không trộn điều kiện < với <= tùy tiện.

## 6. Kiểm tra điểm nằm trong hộp

Với hộp đóng B và điểm p, điều kiện là:

\[
contains(B,p)=
\bigwedge_{i=1}^{d}(l_i\le p_i\le u_i).
\]

Ví dụ:

~~~text
B = [(2, 2), (7, 8)]
P = (7, 8) -> nằm trong hộp vì biên được tính
Q = (7.1, 8) -> nằm ngoài hộp
~~~

Thuật toán duyệt từng chiều và trả False ngay khi phát hiện một tọa độ vượt biên. Nếu mọi chiều đều hợp lệ, trả True.

## 7. Kiểm tra hai hộp có giao nhau

Hai hộp đóng A và B giao nhau khi các khoảng chiếu của chúng giao nhau trên **mọi chiều**.

Trên chiều i, hai khoảng [a_i, A_i] và [b_i, B_i] không giao nhau nếu:

\[
A_i < b_i\quad\text{hoặc}\quad B_i < a_i.
\]

Vì vậy, hai hộp giao nhau khi không có chiều nào tách rời:

\[
intersects(A,B)=
\bigwedge_{i=1}^{d}
(a_i\le B_i\land b_i\le A_i).
\]

Ví dụ 2D:

~~~text
A = [(1,1), (5,5)]
B = [(4,3), (7,6)]  -> giao nhau
C = [(6,1), (8,4)]  -> không giao nhau với A
~~~

Hộp A và C tách rời theo chiều x vì 5 < 6. Chỉ cần một chiều tách rời là đủ kết luận hai hộp không giao nhau.

## 8. Chứa hộp và hợp hai hộp

### 8.1. Hộp A chứa hộp B

Với hộp đóng, A chứa B khi:

\[
a_i\le b_i\quad\text{và}\quad B_i\le A_i
\]

ở mọi chiều i.

Điều này hữu ích khi một nút chỉ mục có hộp bao của toàn bộ các nút con. Nếu hộp truy vấn chứa trọn hộp của nút, mọi điểm trong nút đều thỏa truy vấn vùng; ta có thể thu nhận toàn bộ nhóm mà không cần kiểm tra từng điểm.

### 8.2. Hộp bao của hai hộp

Hộp bao nhỏ nhất song song trục chứa A và B có:

\[
lower_i=\min(a_i,b_i),\qquad
upper_i=\max(A_i,B_i).
\]

Đây là phép hợp hộp (bounding-box union). Nó không có nghĩa vùng hình học bên trong là hợp chính xác của A và B; nó chỉ là hộp chữ nhật nhỏ nhất bao phủ cả hai.

## 9. Khoảng cách từ điểm tới điểm

Với hai điểm p và q trong không gian Euclid d chiều, khoảng cách Euclid:

\[
dist(p,q)=\sqrt{\sum_{i=1}^{d}(p_i-q_i)^2}.
\]

Trong thuật toán so sánh khoảng cách, có thể dùng bình phương khoảng cách:

\[
dist^2(p,q)=\sum_{i=1}^{d}(p_i-q_i)^2.
\]

Không cần căn bậc hai cho tới khi trả kết quả cuối cùng, vì căn bậc hai là hàm tăng trên các số không âm.

### 9.1. Ví dụ 2D

Với p=(1,2), q=(4,6):

\[
dist^2=3^2+4^2=25,\qquad dist=5.
\]

### 9.2. Chuẩn hóa đơn vị

Nếu một chiều đo bằng mét còn chiều kia đo bằng mili giây, khoảng cách Euclid trực tiếp có thể không mang ý nghĩa. Cần chuẩn hóa hoặc định nghĩa trọng số cho từng chiều trước khi dùng nearest-neighbor.

Với dữ liệu địa lý latitude/longitude, khoảng cách Euclid trên độ kinh/vĩ không phải khoảng cách mặt đất chính xác. Ứng dụng địa lý cần phép chiếu phù hợp hoặc công thức khoảng cách địa cầu và chỉ mục phải dùng cận bao tương thích với metric đó.

## 10. Khoảng cách tối thiểu từ điểm tới hộp

Đây là phép tính quan trọng để cắt tỉa truy vấn láng giềng gần nhất.

Với điểm q và hộp B, ở mỗi chiều:

- Nếu q_i nằm trong [l_i,u_i], độ lệch ở chiều đó bằng 0.
- Nếu q_i < l_i, độ lệch là l_i − q_i.
- Nếu q_i > u_i, độ lệch là q_i − u_i.

Đặt:

\[
\delta_i=
\max(l_i-q_i,\ 0,\ q_i-u_i).
\]

Khi đó:

\[
dist^2(q,B)=\sum_{i=1}^{d}\delta_i^2.
\]

Đây là cận dưới của khoảng cách từ q tới mọi điểm nằm trong B. Không điểm nào trong hộp có thể gần q hơn khoảng cách tối thiểu từ q tới hộp.

### 10.1. Ví dụ

~~~text
B = [(2, 3), (6, 7)]
q = (8, 5)

delta_x = 8 - 6 = 2
delta_y = 0

distance_squared(q, B) = 2^2 + 0^2 = 4
~~~

Mọi điểm trong B cách q ít nhất 2 đơn vị. Nếu ta đã tìm được một điểm cách q chỉ 1.5 đơn vị, có thể bỏ qua toàn bộ hộp B.

## 11. Truy vấn vùng (range query)

Range query nhận một hộp truy vấn Q và trả về mọi điểm nằm trong Q:

\[
R(Q)=\{p\in S\mid contains(Q,p)\}.
\]

Cách duyệt brute force:

1. Duyệt mọi điểm p.
2. Kiểm tra p có nằm trong Q không.
3. Nếu có, thêm p vào kết quả.

Chi phí O(nd), với n điểm d chiều. Chỉ mục không gian cố gắng bỏ qua những nhóm điểm có hộp bao không giao Q.

### 11.1. Ba quan hệ giữa hộp nút và hộp truy vấn

Với hộp bao N của một nhóm điểm và hộp truy vấn Q:

- **Không giao nhau:** bỏ qua toàn bộ nhóm.
- **Q chứa N:** mọi điểm trong nhóm đều nằm trong vùng truy vấn; có thể thu nhận toàn bộ nhóm.
- **Giao một phần:** cần xét các nút con hoặc kiểm tra điểm ở lá.

Đây là nguyên tắc cắt tỉa (pruning) cơ bản.

### 11.2. Hộp bao không phải kết quả chính xác cho mọi hình học

Nếu chỉ mục lưu polygon hoặc đường, giao giữa AABB của đối tượng và Q chỉ cho biết đối tượng có thể liên quan. Khi hộp bao giao nhau, vẫn cần kiểm tra hình học chính xác nếu truy vấn yêu cầu polygon/đường thật sự nằm trong hoặc cắt vùng Q.

Đối với tập điểm, hộp truy vấn và kiểm tra điểm trong hộp là điều kiện chính xác.

## 12. Truy vấn láng giềng gần nhất (nearest neighbor)

Nearest-neighbor query nhận điểm q và tìm điểm dữ liệu p có khoảng cách nhỏ nhất tới q:

\[
NN(q)=\arg\min_{p\in S}dist(q,p).
\]

Brute force tính khoảng cách tới mọi điểm, chi phí O(nd). Một chỉ mục có hộp bao có thể loại bỏ nhóm mà cận dưới khoảng cách của nó lớn hơn khoảng cách tốt nhất đã tìm được.

### 12.1. Quy trình cắt tỉa

1. Bắt đầu từ gốc chỉ mục.
2. Tính khoảng cách tối thiểu từ q tới hộp bao của nút.
3. Nếu cận dưới lớn hơn khoảng cách tốt nhất hiện tại, bỏ qua nút.
4. Nếu là nút lá, tính khoảng cách tới từng điểm trong lá.
5. Nếu là nút trong, thăm con có hộp gần q hơn trước để sớm có ứng viên tốt.
6. Cập nhật kết quả tốt nhất khi tìm thấy điểm gần hơn.

So sánh bình phương khoảng cách giúp tránh căn bậc hai trong vòng lặp.

### 12.2. Điều kiện prune phải an toàn

Nếu cận dưới của hộp **lớn hơn** khoảng cách tốt nhất, chắc chắn không có điểm trong hộp cải thiện kết quả.

Nếu cận dưới bằng khoảng cách tốt nhất, hộp có thể chứa một điểm đồng hạng. Nếu API cần trả tất cả điểm đồng hạng hoặc có quy tắc tie-break, không được bỏ qua trường hợp bằng nhau một cách tùy tiện.

Trong ví dụ Python bên dưới, ta chỉ prune khi cận dưới lớn hơn best distance và chọn điểm có tuple tọa độ nhỏ hơn khi khoảng cách bằng nhau. Vì vậy, các nhánh có thể chứa kết quả đồng hạng vẫn được xét.

## 13. Các họ chỉ mục không gian

Hộp bao xuất hiện trong nhiều cấu trúc, nhưng cách chia dữ liệu khác nhau:

| Cấu trúc | Cách tổ chức | Phù hợp |
| --- | --- | --- |
| Uniform grid | Chia không gian thành ô có kích thước cố định | Dữ liệu phân bố tương đối đều, truy vấn cục bộ |
| Quadtree | Chia vùng 2D thành bốn vùng con | Bản đồ, ảnh, dữ liệu 2D phân bố không đều |
| Octree | Chia vùng 3D thành tám vùng con | Không gian 3D, mô hình vật thể |
| KD-tree | Chia điểm theo các trục tọa độ luân phiên hoặc được chọn | Tập điểm, nearest-neighbor và range query ở số chiều thấp |
| R-tree | Nhóm đối tượng bằng các hộp bao có thể chồng lấn | Đối tượng hình học có extent như đường, polygon, vùng |

### 13.1. KD-tree

KD-tree thường phân chia điểm theo một chiều tại mỗi nút. Một nút có thể lưu trục chia và giá trị chia; các điểm được đưa sang nhánh trái/phải theo tọa độ ở trục đó.

Biến thể leaf-oriented trong bài này lưu điểm ở các nút lá. Mỗi nút lưu AABB bao phủ toàn bộ điểm trong cây con. Khi range query hoặc nearest-neighbor, AABB giúp cắt tỉa nhánh.

### 13.2. R-tree

R-tree được thiết kế cho các đối tượng có diện tích/thể tích như hộp, đường và polygon. Mỗi nút trong lưu hộp bao của các nút con. Các hộp có thể chồng lấn, vì vậy một truy vấn có thể phải thăm nhiều nhánh.

R-tree dùng hộp bao để tạo tập ứng viên; các phép hình học chính xác vẫn được thực hiện ở bước lọc cuối nếu cần.

## 14. Cài đặt hộp bao trong Python

Ta dùng hộp đóng với hai tuple lower và upper. Ví dụ này yêu cầu tọa độ số hữu hạn và cùng số chiều.

~~~python
import math


def coordinates(values):
    result = tuple(float(value) for value in values)
    if not result:
        raise ValueError("điểm phải có ít nhất một chiều")
    if not all(math.isfinite(value) for value in result):
        raise ValueError("tọa độ phải hữu hạn")
    return result


class Box:
    def __init__(self, lower, upper):
        self.lower = coordinates(lower)
        self.upper = coordinates(upper)
        if len(self.lower) != len(self.upper):
            raise ValueError("lower và upper phải cùng số chiều")
        if any(lo > hi for lo, hi in zip(self.lower, self.upper)):
            raise ValueError("mỗi lower phải nhỏ hơn hoặc bằng upper")

    @property
    def dimensions(self):
        return len(self.lower)

    def contains_point(self, point):
        point = coordinates(point)
        if len(point) != self.dimensions:
            raise ValueError("số chiều không khớp")
        return all(
            lo <= value <= hi
            for lo, value, hi in zip(self.lower, point, self.upper)
        )

    def intersects(self, other):
        if self.dimensions != other.dimensions:
            raise ValueError("số chiều không khớp")
        return all(
            a_lo <= b_hi and b_lo <= a_hi
            for a_lo, a_hi, b_lo, b_hi in zip(
                self.lower, self.upper, other.lower, other.upper
            )
        )

    def contains_box(self, other):
        if self.dimensions != other.dimensions:
            raise ValueError("số chiều không khớp")
        return all(
            a_lo <= b_lo and b_hi <= a_hi
            for a_lo, a_hi, b_lo, b_hi in zip(
                self.lower, self.upper, other.lower, other.upper
            )
        )

    def distance_squared_to_point(self, point):
        point = coordinates(point)
        if len(point) != self.dimensions:
            raise ValueError("số chiều không khớp")

        total = 0.0
        for value, lo, hi in zip(point, self.lower, self.upper):
            if value < lo:
                delta = lo - value
            elif value > hi:
                delta = value - hi
            else:
                delta = 0.0
            total += delta * delta
        return total

    @classmethod
    def from_points(cls, points):
        points = [coordinates(point) for point in points]
        if not points:
            raise ValueError("cần ít nhất một điểm")
        dimensions = len(points[0])
        if any(len(point) != dimensions for point in points):
            raise ValueError("các điểm phải cùng số chiều")

        lower = tuple(min(p[i] for p in points) for i in range(dimensions))
        upper = tuple(max(p[i] for p in points) for i in range(dimensions))
        return cls(lower, upper)
~~~

### 14.1. Ví dụ kiểm tra hộp

~~~python
box = Box((2, 2), (7, 8))

assert box.contains_point((2, 2))
assert box.contains_point((7, 8))
assert not box.contains_point((7.1, 8))

touching = Box((7, 3), (9, 6))
separate = Box((8, 3), (9, 6))

assert box.intersects(touching)  # Chạm biên tại x = 7.
assert not box.intersects(separate)
assert box.distance_squared_to_point((9, 5)) == 4
~~~

## 15. KD-tree tăng cường bằng hộp bao

Ta xây một KD-tree dạng leaf-oriented:

- Nút trong lưu trục chia, giá trị chia và hai nút con.
- Nút lá lưu một nhóm điểm nhỏ.
- Mỗi nút, cả trong lẫn lá, lưu AABB bao phủ toàn bộ điểm trong cây con.

Khi truy vấn vùng, nếu AABB của nút không giao hộp truy vấn, toàn bộ cây con có thể bị bỏ qua. Khi truy vấn nearest-neighbor, nếu khoảng cách tối thiểu tới AABB lớn hơn kết quả tốt nhất, cũng có thể bỏ qua cây con.

### 15.1. Chọn trục và chia điểm

Ở mỗi nút, chọn chiều có độ trải lớn nhất:

\[
axis=\arg\max_i(upper_i-lower_i).
\]

Sắp điểm theo tọa độ trên trục đó rồi chia tại trung vị. Cách chia theo median giúp số điểm ở hai nhánh gần bằng nhau, tránh cây lệch chỉ vì dữ liệu đã có thứ tự.

Nếu số điểm không vượt leaf_size, tạo nút lá. Nếu mọi điểm có cùng tọa độ, cũng giữ chúng trong một lá vì chia tiếp không tạo ra phân hoạch không gian hữu ích.

### 15.2. Cấu trúc nút

~~~text
KDNode
  box          # AABB của toàn bộ điểm trong cây con
  axis         # trục chia tại nút trong
  split        # tọa độ chia
  left
  right
  points       # chỉ có ở nút lá
~~~

Hộp bao ở nút cha chứa hộp bao của hai nút con. Đây là bất biến giúp thuật toán truy vấn an toàn khi cắt tỉa.

## 16. Cài đặt KD-tree trong Python

Ví dụ dưới đây là chỉ mục tĩnh cho điểm số thực d chiều. Mỗi điểm được chuẩn hóa thành tuple float; các điểm trùng tọa độ vẫn được giữ thành nhiều phần tử.

~~~python
class KDNode:
    def __init__(
        self,
        box,
        points=None,
        axis=None,
        split=None,
        left=None,
        right=None,
    ):
        self.box = box
        self.points = points
        self.axis = axis
        self.split = split
        self.left = left
        self.right = right

    @property
    def is_leaf(self):
        return self.points is not None


class KDTree:
    def __init__(self, points, leaf_size=8):
        if type(leaf_size) is not int or leaf_size < 1:
            raise ValueError("leaf_size phải là số nguyên dương")

        normalized = [coordinates(point) for point in points]
        if normalized:
            dimensions = len(normalized[0])
            if any(len(point) != dimensions for point in normalized):
                raise ValueError("các điểm phải cùng số chiều")
        else:
            dimensions = None

        self.dimensions = dimensions
        self.leaf_size = leaf_size
        self.root = self._build(normalized) if normalized else None

    def _build(self, points):
        box = Box.from_points(points)
        dimensions = len(box.lower)
        spread = [
            box.upper[i] - box.lower[i]
            for i in range(dimensions)
        ]

        if len(points) <= self.leaf_size or max(spread) == 0:
            return KDNode(box, points=tuple(points))

        axis = max(range(dimensions), key=lambda i: spread[i])
        ordered = sorted(points, key=lambda point: point[axis])
        middle = len(ordered) // 2

        if middle == 0 or middle == len(ordered):
            return KDNode(box, points=tuple(points))

        return KDNode(
            box=box,
            axis=axis,
            split=ordered[middle][axis],
            left=self._build(ordered[:middle]),
            right=self._build(ordered[middle:]),
        )

    def range_query(self, query_box):
        if not isinstance(query_box, Box):
            raise TypeError("query_box phải là Box")
        if self.root is None:
            return []
        if query_box.dimensions != self.dimensions:
            raise ValueError("số chiều không khớp")

        result = []

        def visit(node):
            if not node.box.intersects(query_box):
                return

            if node.is_leaf:
                for point in node.points:
                    if query_box.contains_point(point):
                        result.append(point)
                return

            visit(node.left)
            visit(node.right)

        visit(self.root)
        return result

    def nearest(self, query_point):
        if self.root is None:
            return None

        query_point = coordinates(query_point)
        if len(query_point) != self.dimensions:
            raise ValueError("số chiều không khớp")

        best_point = None
        best_distance_squared = math.inf

        def visit(node):
            nonlocal best_point, best_distance_squared

            lower_bound = node.box.distance_squared_to_point(query_point)
            if lower_bound > best_distance_squared:
                return

            if node.is_leaf:
                for point in node.points:
                    distance_squared = sum(
                        (a - b) ** 2
                        for a, b in zip(point, query_point)
                    )
                    if (
                        distance_squared < best_distance_squared
                        or (
                            distance_squared == best_distance_squared
                            and (
                                best_point is None
                                or point < best_point
                            )
                        )
                    ):
                        best_point = point
                        best_distance_squared = distance_squared
                return

            children = [node.left, node.right]
            children.sort(
                key=lambda child:
                    child.box.distance_squared_to_point(query_point)
            )
            for child in children:
                visit(child)

        visit(self.root)
        return best_point, math.sqrt(best_distance_squared)
~~~

### 16.1. Vì sao lưu hộp ở mỗi nút?

Range query có thể kiểm tra hộp truy vấn với hộp nút trước khi đi sâu. Nearest query có thể tính cận dưới tới hộp nút mà không cần xem từng điểm trong cây con.

Nếu hộp không giao vùng truy vấn hoặc cận dưới khoảng cách đã lớn hơn kết quả tốt nhất, ta loại được cả nhóm bằng một phép kiểm tra O(d).

### 16.2. Nút lá và leaf_size

leaf_size điều khiển số điểm tối đa trong một lá, ngoại trừ trường hợp mọi điểm trùng tọa độ thì lá có thể lớn hơn ngưỡng để tránh chia vô ích.

- Lá nhỏ: hộp bao chi tiết hơn, có thể cắt tỉa tốt hơn nhưng cây có nhiều nút.
- Lá lớn: cây ít nút hơn, nhưng mỗi truy vấn phải kiểm tra nhiều điểm hơn trong lá.

Không có leaf_size tốt nhất cho mọi phân phối dữ liệu; cần đo trên workload thực tế.

## 17. Ví dụ range query và nearest neighbor

~~~python
points = [
    (2, 3),
    (5, 4),
    (9, 6),
    (4, 7),
    (8, 1),
    (7, 2),
]

index = KDTree(points, leaf_size=2)

window = Box((3, 1), (8, 5))
found = index.range_query(window)

assert set(found) == {
    (5.0, 4.0),
    (8.0, 1.0),
    (7.0, 2.0),
}

nearest_point, distance = index.nearest((6, 3))
assert nearest_point == (5.0, 4.0)
assert math.isclose(distance, math.sqrt(2))
~~~

Điểm (5,4) và (7,2) cùng cách (6,3) một khoảng sqrt(2). Cài đặt dùng quy tắc tie-break từ điển trên tuple tọa độ, nên chọn (5,4).

Thứ tự các điểm trong kết quả range query phụ thuộc thứ tự duyệt cây; nếu API cần thứ tự xác định, hãy sort kết quả theo khóa hoặc ID ở bước cuối.

### 17.1. Chỉ mục rỗng

~~~python
empty_index = KDTree([])

assert empty_index.range_query(Box((0, 0), (1, 1))) == []
assert empty_index.nearest((0, 0)) is None
~~~

Với chỉ mục rỗng, không có số chiều để kiểm tra truy vấn; ví dụ trả kết quả rỗng/None mà không cần biết chiều của truy vấn.

### 17.2. Đối chiếu với brute force

Trong kiểm thử, brute force là oracle đơn giản để đối chiếu kết quả chỉ mục:

~~~python
expected_range = [
    point for point in points
    if window.contains_point(point)
]
assert sorted(found) == sorted(expected_range)

expected_nearest = min(
    points,
    key=lambda point: (
        sum((a - b) ** 2 for a, b in zip(point, (6.0, 3.0))),
        point,
    ),
)
assert nearest_point == expected_nearest
assert index.validate()
~~~

Brute force chỉ dùng để kiểm thử hoặc cho tập dữ liệu nhỏ; nó không phải cách truy vấn mà chỉ mục đang tối ưu.

### 17.3. Kiểm tra bất biến của KD-tree

Thêm phương thức sau vào class KDTree:

~~~python
    def validate(self):
        if self.root is None:
            return True

        def inspect(node):
            if node.is_leaf:
                if not node.points:
                    raise AssertionError("nút lá không có điểm")
                exact_box = Box.from_points(node.points)
                if (
                    node.box.lower != exact_box.lower
                    or node.box.upper != exact_box.upper
                ):
                    raise AssertionError("hộp lá không khớp các điểm")
                return

            if node.left is None or node.right is None:
                raise AssertionError("nút trong phải có hai con")
            if not node.box.contains_box(node.left.box):
                raise AssertionError("hộp cha không chứa hộp trái")
            if not node.box.contains_box(node.right.box):
                raise AssertionError("hộp cha không chứa hộp phải")
            if node.left.box.upper[node.axis] > node.split:
                raise AssertionError("điểm nhánh trái vượt mặt phẳng chia")
            if node.right.box.lower[node.axis] < node.split:
                raise AssertionError("điểm nhánh phải nằm trước mặt phẳng chia")

            inspect(node.left)
            inspect(node.right)

        inspect(self.root)
        return True
~~~

Validator kiểm tra hộp lá khớp các điểm, hộp cha chứa hộp con và hai nhánh tôn trọng mặt phẳng chia. Nó duyệt mọi nút nên tốn O(n) thời gian và chỉ nên dùng trong test/debug.

## 18. Cách range query cắt tỉa nhánh

Giả sử gốc có hộp bao N chứa toàn bộ điểm trong cây. Truy vấn Q:

1. Nếu N không giao Q, trả về ngay.
2. Nếu N giao Q và là nút trong, xét hai nút con.
3. Nếu N giao Q và là nút lá, kiểm tra từng điểm trong lá.

~~~text
                 Root box
                /        \
          Left box      Right box
           /   \          /   \
         leaf  leaf     leaf  leaf

Query box chỉ giao Right box
=> bỏ toàn bộ Left box
=> chỉ xét các lá bên phải có hộp giao query
~~~

Hộp bao của nút là cận bao ngoài. Nếu không giao Q thì chắc chắn không có điểm con nào thuộc Q. Nếu có giao Q thì chưa chắc có điểm nào thuộc Q; cần đi sâu hoặc kiểm tra điểm.

## 19. Cách nearest-neighbor cắt tỉa nhánh

Giả sử đã tìm được ứng viên tốt nhất cách q một khoảng bình phương D. Với nút có hộp bao B:

\[
LB^2=dist^2(q,B).
\]

Nếu LB² > D, mọi điểm trong B đều cách q xa hơn ứng viên tốt nhất; có thể bỏ qua nút.

Nếu LB² ≤ D, nút vẫn có thể chứa điểm tốt hơn hoặc đồng hạng; cần xét tiếp.

### 19.1. Vì sao thăm con gần hơn trước?

Thăm hộp có cận dưới nhỏ hơn trước thường giúp tìm ứng viên tốt sớm. D càng nhỏ thì càng nhiều hộp ở xa có thể bị cắt tỉa.

Đây là heuristic cải thiện hiệu năng; tính đúng đắn đến từ cận dưới của hộp và điều kiện prune an toàn, không phụ thuộc vào việc chọn nhánh gần trước.

## 20. Độ phức tạp và giới hạn của chỉ mục không gian

Gọi:

- n: số điểm.
- d: số chiều.
- k: số điểm được trả về.
- v: số nút chỉ mục được thăm trong truy vấn.

### 20.1. Xây KD-tree

Cài đặt ở bài này sort điểm tại mỗi mức đệ quy để chia median. Với d cố định:

\[
T_{build}=O(n\log^2 n).
\]

Mỗi mức xử lý tổng cộng O(n log n) do sắp xếp các nhóm; cây có O(log n) mức khi chia cân bằng. Các phép tạo hộp tốn thêm O(d n log n), nằm trong cận trên khi d cố định.

Có thể giảm chi phí xây bằng selection tuyến tính kỳ vọng hoặc duy trì danh sách đã sắp theo từng trục, nhưng đổi lại thuật toán phức tạp hơn.

### 20.2. Range query

Chi phí phụ thuộc số nút và số điểm thực sự được xét:

\[
O(dv+d\,c),
\]

trong đó c là số điểm nằm trong các lá đã thăm. Cận trên vẫn O(nd) nếu hộp bao không cắt tỉa được.

Không nên khẳng định range query luôn O(log n + k). Với dữ liệu phân bố bất lợi hoặc hộp truy vấn lớn, KD-tree có thể phải thăm gần như toàn bộ cây.

### 20.3. Nearest neighbor

Nearest-neighbor query có thể nhanh hơn brute force đáng kể khi hộp bao cắt tỉa tốt. Tuy nhiên, trường hợp xấu nhất vẫn O(nd), vì thuật toán có thể phải kiểm tra mọi điểm.

### 20.4. Bộ nhớ

Mỗi điểm được lưu trong một lá. Các nút chỉ mục lưu hộp bao có d cặp min/max, cùng liên kết và metadata chia. Với leaf_size cố định và d cố định, tổng bộ nhớ là O(nd) tọa độ cộng O(n) nút; có thể viết gọn O(nd+n).

## 21. Lời nguyền số chiều (curse of dimensionality)

KD-tree thường hiệu quả nhất ở số chiều thấp hoặc vừa. Khi d tăng:

- Chi phí kiểm tra hộp tăng theo d.
- Hộp bao của nhiều nhóm có thể giao vùng truy vấn.
- Cận dưới khoảng cách tới hộp có thể kém chặt.
- Nhiều nhánh không thể bị cắt tỉa, khiến truy vấn gần với brute force.

Đây là một biểu hiện của **curse of dimensionality**: không gian nhiều chiều trở nên thưa theo trực giác hình học, và các chỉ mục dựa trên phân vùng không gian khó loại bỏ ứng viên.

Nếu d cao, cân nhắc:

- Giảm chiều bằng PCA hoặc embedding phù hợp.
- Dùng approximate nearest neighbor (ANN) nếu chấp nhận kết quả gần đúng.
- Dùng vector index chuyên dụng theo metric và workload.
- So sánh với brute force được tối ưu bằng vectorization.

Luôn đo recall, latency và bộ nhớ trên dữ liệu thật trước khi chọn.

## 22. Hộp bao của hình học và lọc hai giai đoạn

Với đối tượng phức tạp như polygon, một truy vấn không gian thường có hai giai đoạn:

1. **Filter:** dùng AABB để lấy các đối tượng có hộp bao giao vùng truy vấn.
2. **Refine:** kiểm tra hình học chính xác trên tập ứng viên.

Ví dụ, hai polygon có hộp bao giao nhau nhưng phần polygon thật có thể không chạm nhau. AABB giúp không bỏ sót kết quả, nhưng có thể trả về false positive.

Với truy vấn điểm trong hộp, bước filter chính là phép kiểm tra chính xác. Với giao polygon, containment đường hoặc khoảng cách tới hình, cần phép hình học tương ứng ở bước refine.

### 22.1. Hộp bao lỏng và hộp bao chặt

Hộp bao chặt (tight bounding box) vừa khít các tọa độ min/max. Hộp bao lỏng (loose bounding box) lớn hơn để hỗ trợ cập nhật hoặc nhóm các đối tượng chuyển động.

Hộp bao lỏng vẫn an toàn nếu luôn chứa toàn bộ đối tượng, nhưng thường làm tăng số ứng viên và giảm hiệu quả cắt tỉa.

## 23. Hệ tọa độ, metric và dữ liệu thực tế

Trước khi xây chỉ mục, xác định:

- Hệ tọa độ và thứ tự trục.
- Đơn vị đo của từng chiều.
- Phép biến đổi hoặc chuẩn hóa dữ liệu.
- Metric dùng cho nearest-neighbor.
- Quy ước biên đóng/nửa mở.
- Cách xử lý dữ liệu thiếu và giá trị không hữu hạn.

### 23.1. Dữ liệu địa lý

Latitude/longitude thường biểu diễn góc, không phải tọa độ phẳng theo mét. Một hộp kinh/vĩ độ gần cực hoặc băng qua kinh tuyến 180 độ cần quy tắc riêng; không nên áp dụng trực tiếp công thức Euclid phẳng mà không xét hệ tọa độ.

### 23.2. Dữ liệu có thang đo khác nhau

Giả sử chiều thứ nhất nằm trong [0, 1] còn chiều thứ hai nằm trong [0, 1.000.000]. Khoảng cách Euclid sẽ bị chiều thứ hai chi phối. Nếu cả hai chiều quan trọng như nhau, cần chuẩn hóa trước khi index và truy vấn.

### 23.3. Cập nhật dữ liệu

KD-tree trong bài là chỉ mục tĩnh: dữ liệu được chia khi xây cây. Nếu điểm thay đổi liên tục, hộp bao và vị trí phân hoạch có thể không còn phù hợp.

Các lựa chọn:

- Xây lại chỉ mục theo batch.
- Dùng cấu trúc hỗ trợ insert/delete như một số biến thể R-tree.
- Giữ buffer cho dữ liệu mới và định kỳ merge/rebuild.

Không sửa tọa độ của điểm trong cây mà không cập nhật lại các hộp bao liên quan.

## 24. So sánh brute force, grid, KD-tree và R-tree

| Cấu trúc | Điểm mạnh | Hạn chế |
| --- | --- | --- |
| Brute force | Đơn giản, không tốn chi phí build index | Mỗi truy vấn xét O(n) điểm |
| Uniform grid | Truy vấn cục bộ nhanh khi phân bố đều | Nhạy với kích thước ô và mật độ không đều |
| KD-tree | Tốt cho điểm nhiều chiều thấp, range/nearest query | Worst-case O(n), giảm hiệu quả khi d cao |
| R-tree | Hợp với hình học có extent và truy vấn giao nhau | Hộp có thể chồng lấn, truy vấn có thể thăm nhiều nhánh |
| Quadtree/Octree | Chia không gian phân cấp trực quan | Có thể sâu/lệch nếu phân bố hoặc quy tắc chia bất lợi |

Không có cấu trúc nào tốt nhất cho mọi loại dữ liệu. Hãy chọn theo kiểu đối tượng (điểm hay hình học), số chiều, tần suất cập nhật và loại truy vấn.

## 25. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Đảo thứ tự trục khi xây và truy vấn | Kết quả vùng sai | Ghi rõ schema tọa độ |
| Trộn điểm khác số chiều | Phép so sánh không hợp lệ | Kiểm tra dimension ở đầu vào |
| Không thống nhất biên đóng/nửa mở | Bỏ sót hoặc trả trùng điểm trên biên | Chọn một quy ước cho toàn hệ thống |
| Kiểm tra giao hộp chỉ trên một chiều | Có thể báo giao sai | Phải kiểm tra tất cả d chiều |
| Xem AABB giao nhau là hai polygon giao nhau | False positive | Thêm bước kiểm tra hình học chính xác |
| Không cập nhật hộp bao sau khi đổi điểm | Pruning có thể loại nhầm kết quả | Cập nhật/rebuild chỉ mục |
| Dùng Euclid trực tiếp cho latitude/longitude | Khoảng cách sai về địa lý | Dùng projection hoặc metric địa cầu |
| Không chuẩn hóa chiều khác đơn vị | Một chiều lấn át các chiều khác | Chuẩn hóa hoặc đặt trọng số |
| Prune khi lower bound bằng best distance | Có thể bỏ sót điểm đồng hạng | Chỉ prune theo quy tắc tie-break đã chứng minh |
| Cho rằng KD-tree luôn O(log n) | Đánh giá quá cao hiệu năng | Nêu expected/practical và worst-case O(n) |
| Dùng KD-tree ở số chiều quá cao mà không đo | Hầu như không cắt tỉa | Benchmark và cân nhắc ANN/vector index |
| Bỏ qua điểm trùng tọa độ | Mất bản ghi khác nhau | Lưu ID hoặc giữ nhiều điểm trong lá |

## 26. Mini project: tìm địa điểm trong vùng và điểm gần nhất

**Bối cảnh:** Một ứng dụng bản đồ lưu tọa độ các điểm dịch vụ trong mặt phẳng đã chiếu. Người dùng có thể chọn một vùng trên bản đồ để liệt kê điểm dịch vụ bên trong và tìm điểm gần vị trí hiện tại nhất.

### 26.1. Yêu cầu

- Mỗi địa điểm có ID, tên và tọa độ 2D.
- Xây KD-tree từ tọa độ.
- Nhận AABB do người dùng chọn.
- Trả mọi điểm nằm trong AABB.
- Trả địa điểm gần một điểm truy vấn nhất.
- Xử lý điểm trùng tọa độ.
- Nêu rõ hệ tọa độ và đơn vị.

### 26.2. Bất biến

- Tất cả điểm có cùng số chiều.
- Hộp của mỗi nút chứa mọi điểm thuộc cây con.
- Hộp con nằm trong hộp cha.
- Range query chỉ loại một nút khi hộp nút không giao hộp truy vấn.
- Nearest query chỉ loại một nút khi cận dưới lớn hơn best distance theo quy tắc tie-break.
- Mỗi bản ghi địa điểm được giữ, kể cả khi hai địa điểm cùng tọa độ.

### 26.3. Dữ liệu thử

~~~python
places = [
    ("p-01", (106.700, 10.770)),
    ("p-02", (106.705, 10.775)),
    ("p-03", (106.710, 10.765)),
    ("p-04", (106.690, 10.780)),
    ("p-05", (106.700, 10.770)),
]

ids_by_point = {}
for place_id, point in places:
    coordinate = tuple(float(value) for value in point)
    ids_by_point.setdefault(coordinate, []).append(place_id)

# Gộp tọa độ trùng trong index; map phụ vẫn giữ mọi ID bản ghi.
place_index = KDTree(ids_by_point.keys(), leaf_size=2)
map_window = Box((106.695, 10.768), (106.708, 10.778))

inside_points = place_index.range_query(map_window)
inside_ids = [
    place_id
    for point in inside_points
    for place_id in ids_by_point[point]
]
nearest = place_index.nearest((106.702, 10.772))
nearest_ids = ids_by_point[nearest[0]]

assert set(inside_ids) == {"p-01", "p-02", "p-05"}
assert nearest is not None
assert set(nearest_ids) == {"p-01", "p-05"}
assert place_index.validate()
~~~

Ví dụ tọa độ chỉ minh họa cách dùng AABB trên mặt phẳng số. Một hệ thống địa lý thực tế cần xác định CRS, phép chiếu và metric khoảng cách phù hợp trước khi dùng chỉ mục.

### 26.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi range query không bỏ sót điểm trong hộp, nearest trả về điểm gần nhất theo metric đã chọn, các điểm trùng vẫn được giữ, và báo cáo nêu rõ độ phức tạp tốt/xấu nhất cùng giới hạn theo số chiều.

## 27. Bài tập tự luyện và gợi ý

### Bài 1 — Điểm 3D

Điểm (2, 5, 7) có bao nhiêu chiều?

**Gợi ý:** 3 chiều.

### Bài 2 — Hộp bao

Với hai điểm (1, 4) và (6, 2), AABB nhỏ nhất có lower và upper là gì?

**Gợi ý:** lower = (1, 2), upper = (6, 4).

### Bài 3 — Kiểm tra điểm

Điểm (3, 8) có thuộc hộp [(2, 2), (7, 8)] theo quy ước đóng không?

**Gợi ý:** Có, điểm nằm trên biên trên theo chiều y.

### Bài 4 — Giao hộp

Hai hộp [1,4] và [4,7] có giao nhau theo quy ước đóng không?

**Gợi ý:** Có, chúng chạm tại 4.

### Bài 5 — Không giao nhau

Nếu hai hộp tách nhau trên một chiều nhưng chồng lấn ở các chiều còn lại, chúng có giao nhau không?

**Gợi ý:** Không; chỉ cần một chiều tách rời.

### Bài 6 — Hộp chứa hộp

Điều kiện để A chứa B trong d chiều là gì?

**Gợi ý:** Mỗi lower của A không lớn hơn lower của B và upper của B không lớn hơn upper của A.

### Bài 7 — Khoảng cách

Khoảng cách Euclid giữa (1,2) và (4,6) là bao nhiêu?

**Gợi ý:** 5.

### Bài 8 — Bình phương khoảng cách

Vì sao nearest-neighbor có thể so sánh bình phương khoảng cách?

**Gợi ý:** Căn bậc hai đơn điệu tăng trên số không âm nên không đổi thứ tự.

### Bài 9 — Cận dưới tới hộp

q=(8,5), hộp có upper=(6,7) và q nằm ngoài theo chiều x. Bình phương khoảng cách tối thiểu là bao nhiêu?

**Gợi ý:** (8−6)^2 = 4.

### Bài 10 — Range query

Vì sao hộp nút không giao hộp truy vấn cho phép bỏ qua cả cây con?

**Gợi ý:** Mọi điểm trong cây con đều nằm trong hộp nút; nếu hộp nút không giao query thì không điểm nào thuộc query.

### Bài 11 — False positive

Hai AABB giao nhau có chứng minh hai polygon bên trong giao nhau không?

**Gợi ý:** Không; cần bước refine bằng phép kiểm tra polygon chính xác.

### Bài 12 — KD-tree

Vì sao chia median thường giúp cây cân bằng hơn chia theo một giá trị cố định?

**Gợi ý:** Hai nhánh có số điểm gần bằng nhau.

### Bài 13 — Leaf size

Leaf size quá lớn ảnh hưởng thế nào?

**Gợi ý:** Ít nút hơn nhưng phải kiểm tra nhiều điểm hơn trong mỗi lá.

### Bài 14 — Nearest pruning

Khi nào có thể prune một nút trong nearest-neighbor?

**Gợi ý:** Khi cận dưới khoảng cách tới hộp lớn hơn best distance hiện tại.

### Bài 15 — Tie

Nếu cận dưới bằng best distance, có thể bỏ qua nút không?

**Gợi ý:** Không nếu cần bảo toàn kết quả đồng hạng hoặc tie-break chưa loại trừ nút đó.

### Bài 16 — Worst-case

Range query trên KD-tree có thể tốn O(nd) trong trường hợp nào?

**Gợi ý:** Khi hộp truy vấn giao nhiều hộp nút hoặc dữ liệu khiến pruning không hiệu quả.

### Bài 17 — Số chiều

Vì sao KD-tree thường kém hiệu quả khi số chiều tăng cao?

**Gợi ý:** Hộp bao chồng lấn nhiều và cận dưới khoảng cách kém chặt, nên ít nhánh bị cắt.

### Bài 18 — Đối tượng hình học

Muốn truy vấn polygon giao một vùng, AABB dùng ở bước nào?

**Gợi ý:** Filter ứng viên; sau đó refine bằng phép giao polygon chính xác.

### Bài 19 — Dữ liệu địa lý

Vì sao không nên mặc định dùng Euclidean distance trực tiếp trên latitude/longitude?

**Gợi ý:** Độ kinh/vĩ là góc, thang đo thay đổi theo vị trí; cần projection hoặc metric địa cầu.

### Bài 20 — Cập nhật

Nếu tọa độ điểm thay đổi sau khi xây KD-tree, cần làm gì?

**Gợi ý:** Cập nhật chỉ mục đúng cách hoặc rebuild; không để hộp bao cũ.

## 28. Checklist và tổng kết

Trước khi xây chỉ mục không gian, hãy kiểm:

1. **Dimension:** mọi điểm và truy vấn có cùng số chiều?
2. **Axis order:** thứ tự trục có nhất quán?
3. **Units:** các chiều có đơn vị tương thích?
4. **Bounds:** lower có luôn nhỏ hơn hoặc bằng upper?
5. **Boundary:** dùng hộp đóng hay nửa mở?
6. **Containment:** điểm thuộc hộp đã kiểm tra đủ mọi chiều?
7. **Intersection:** hai hộp đã kiểm tra tách rời trên mọi chiều?
8. **Union:** hộp cha có bao phủ tất cả hộp con?
9. **Range query:** chỉ prune khi hộp nút không giao query?
10. **Nearest:** cận dưới tới hộp có hợp lệ với metric?
11. **Ties:** có quy tắc xử lý điểm đồng hạng?
12. **Geometry:** có bước refine sau lọc AABB khi cần?
13. **Duplicates:** có giữ các bản ghi trùng tọa độ?
14. **Dimension curse:** đã benchmark trên số chiều thực tế?
15. **Updates:** hộp bao có được cập nhật khi dữ liệu đổi?
16. **Complexity:** có nêu rõ worst-case O(nd)?

### Những điểm cần nhớ

- Điểm d chiều là một bộ có thứ tự gồm d tọa độ.
- AABB được xác định bởi vector lower và upper.
- Điểm thuộc hộp khi mọi tọa độ đều nằm trong khoảng tương ứng.
- Hai hộp giao nhau khi các khoảng chiếu giao nhau trên mọi chiều.
- Khoảng cách tối thiểu từ điểm tới hộp là cận dưới để prune nearest-neighbor.
- Range query bỏ qua cây con nếu hộp bao không giao hộp truy vấn.
- AABB của hình học thường chỉ lọc ứng viên; cần refine để xác nhận quan hệ hình học chính xác.
- KD-tree dùng hộp bao để tăng tốc truy vấn điểm ở số chiều thấp, nhưng worst-case vẫn O(n).
- Số chiều cao có thể làm giảm hiệu quả cắt tỉa.
- Hệ tọa độ, metric, đơn vị và quy ước biên phải nhất quán.

**Kết luận:** Điểm và hộp bao là nền tảng của chỉ mục không gian. Hộp bao tóm tắt phạm vi của một điểm, nhóm điểm hoặc đối tượng hình học bằng min/max theo từng chiều. Các phép kiểm tra containment, intersection và khoảng cách tới hộp cho phép range query và nearest-neighbor loại bỏ sớm những vùng không thể chứa kết quả. KD-tree minh họa cách lưu AABB ở mỗi nút để cắt tỉa truy vấn; hiệu quả thực tế phụ thuộc phân bố dữ liệu và số chiều, còn trường hợp xấu nhất vẫn có thể phải xét mọi điểm.
