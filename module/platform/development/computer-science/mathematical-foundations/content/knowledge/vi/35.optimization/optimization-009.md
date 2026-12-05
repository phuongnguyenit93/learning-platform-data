# Quy hoạch tuyến tính và hình học miền đa diện

Quy hoạch tuyến tính (Linear Programming, LP) là phương pháp tối ưu một hàm mục tiêu tuyến tính dưới một tập các ràng buộc tuyến tính. Biến quyết định biểu diễn những lựa chọn cần tìm; hàm mục tiêu đo lợi ích hoặc chi phí; các bất đẳng thức và phương trình mô tả giới hạn tài nguyên, năng lực, nhu cầu hoặc điều kiện vận hành.

Về hình học, mỗi ràng buộc tuyến tính xác định một nửa không gian. Giao của các nửa không gian và các siêu phẳng tạo thành **miền đa diện** (polyhedron), tức miền nghiệm khả thi của bài toán. Miền này lồi: nếu hai phương án đều khả thi thì mọi tổ hợp lồi của chúng cũng khả thi. Khi miền khả thi là một đa diện bị chặn, nó là một đa diện lồi bị chặn (polytope); nếu có nghiệm tối ưu, ta có thể tìm được một đỉnh tối ưu. Tính chất này là nền tảng của phương pháp đồ thị trong hai biến và thuật toán đơn hình trong các bài toán lớn hơn.

## 1. Mô hình quy hoạch tuyến tính

### 1.1. Ba thành phần

Một mô hình LP có ba thành phần:

- **Biến quyết định:** các đại lượng cần chọn, thường ký hiệu \(x_1,\ldots,x_n\).
- **Hàm mục tiêu:** biểu diễn đại lượng cần tối đa hóa hoặc tối thiểu hóa.
- **Ràng buộc:** các phương trình hoặc bất đẳng thức tuyến tính giới hạn các lựa chọn.

Ví dụ, một xưởng sản xuất hai sản phẩm. Gọi x là số đơn vị sản phẩm A và y là số đơn vị sản phẩm B. Lợi nhuận mỗi đơn vị lần lượt là 40 và 30. Nếu nguồn lực bị giới hạn, ta muốn chọn x và y để tối đa hóa:

\[
\max z=40x+30y.
\]

Các ràng buộc tài nguyên sẽ được viết thành những bất đẳng thức tuyến tính.

### 1.2. Dạng tổng quát

Một dạng LP phổ biến:

\[
\boxed{
\begin{aligned}
\text{maximize/minimize}\quad
&c^Tx\\
\text{subject to}\quad
&Ax\leq b,\\
&x\geq0.
\end{aligned}
}
\]

Trong đó:

- \(x\in\mathbb R^n\) là vector biến quyết định.
- \(c\in\mathbb R^n\) là vector hệ số hàm mục tiêu.
- \(A\in\mathbb R^{m\times n}\) là ma trận hệ số ràng buộc.
- \(b\in\mathbb R^m\) là vector giới hạn.
- \(x\geq0\) nghĩa là từng biến không âm.

Ký hiệu \(c^Tx\) là tích vô hướng:

\[
c^Tx=\sum_{j=1}^{n}c_jx_j.
\]

### 1.3. Tính tuyến tính

Một hàm mục tiêu hoặc ràng buộc tuyến tính có dạng tổng có trọng số của các biến cộng hằng số. Mỗi biến chỉ xuất hiện ở bậc nhất, không có tích giữa các biến.

Ví dụ tuyến tính:

\[
3x+5y\leq100,\qquad
\max(7x+2y).
\]

Ví dụ không tuyến tính:

\[
xy\leq100,\qquad
x^2+y^2\leq25,\qquad
\max\frac{x}{y}.
\]

Một bài toán có hàm mục tiêu hoặc ràng buộc phi tuyến không phải LP, dù nó vẫn có thể là một bài toán tối ưu.

### 1.4. Biến liên tục

Trong LP chuẩn, biến có thể nhận giá trị thực. Nếu x biểu diễn số lượng sản phẩm không thể chia nhỏ, yêu cầu x nguyên tạo thành bài toán quy hoạch tuyến tính nguyên (Integer Linear Programming, ILP). Không được tự động làm tròn nghiệm LP rồi cho rằng kết quả vẫn tối ưu hoặc vẫn khả thi đối với bài toán nguyên.

## 2. Xây dựng mô hình từ tình huống thực tế

### 2.1. Quy trình mô hình hóa

Khi chuyển một tình huống thành LP:

1. **Xác định quyết định:** cần chọn số lượng, lịch phân bổ hay mức hoạt động nào?
2. **Định nghĩa biến:** nêu rõ ý nghĩa, đơn vị và miền giá trị của từng biến.
3. **Xác định mục tiêu:** tối đa hóa lợi nhuận, sản lượng hoặc độ bao phủ; hay tối thiểu hóa chi phí, thời gian hoặc mức sử dụng.
4. **Liệt kê giới hạn:** tài nguyên, ngân sách, công suất, nhu cầu, cân bằng và yêu cầu tối thiểu.
5. **Viết từng ràng buộc:** kiểm tra đơn vị và chiều bất đẳng thức.
6. **Thêm miền biến:** không âm, bị chặn, hoặc tự do tùy ý nghĩa.
7. **Kiểm tra mô hình:** thử một phương án đơn giản và xác nhận nó thỏa hoặc vi phạm đúng các điều kiện thực tế.

### 2.2. Ví dụ phân bổ sản xuất

Một xưởng làm hai sản phẩm A và B:

- Mỗi A cần 2 giờ máy và 1 đơn vị vật liệu.
- Mỗi B cần 1 giờ máy và 2 đơn vị vật liệu.
- Xưởng có 100 giờ máy và 80 đơn vị vật liệu.
- Lợi nhuận mỗi A là 40, mỗi B là 30.

Đặt:

\[
x=\text{số sản phẩm A},\qquad
y=\text{số sản phẩm B}.
\]

Hàm mục tiêu:

\[
\max z=40x+30y.
\]

Giới hạn giờ máy:

\[
2x+y\leq100.
\]

Giới hạn vật liệu:

\[
x+2y\leq80.
\]

Không thể sản xuất số lượng âm:

\[
x\geq0,\qquad y\geq0.
\]

Mô hình hoàn chỉnh:

\[
\boxed{
\begin{aligned}
\max\quad&40x+30y\\
\text{subject to}\quad
&2x+y\leq100,\\
&x+2y\leq80,\\
&x,y\geq0.
\end{aligned}
}
\]

### 2.3. Kiểm tra đơn vị

Trong ràng buộc \(2x+y\leq100\), hệ số 2 có đơn vị giờ máy trên một sản phẩm A; hệ số 1 có đơn vị giờ máy trên một sản phẩm B. Vế trái và vế phải đều đo bằng giờ máy.

Nếu một ràng buộc cộng những đại lượng khác đơn vị mà không có hệ số chuyển đổi, mô hình có thể sai ngay cả khi đại số trông hợp lệ.

### 2.4. Giới hạn tối thiểu

Nếu một yêu cầu phải đạt ít nhất 20 đơn vị, ta viết:

\[
ax+by\geq20.
\]

Không đảo chiều thành \(\leq\) nếu chưa đổi dấu cả hai vế. Chiều bất đẳng thức mang ý nghĩa thực tế của giới hạn.

## 3. Miền đa diện và miền khả thi

### 3.1. Nửa không gian

Một bất đẳng thức tuyến tính:

\[
a_1x_1+\cdots+a_nx_n\leq b
\]

xác định một nửa không gian. Biên của nửa không gian là siêu phẳng:

\[
a_1x_1+\cdots+a_nx_n=b.
\]

Trong hai biến, siêu phẳng là đường thẳng; trong ba biến, nó là mặt phẳng.

### 3.2. Miền khả thi

Miền khả thi (feasible region) là tập tất cả vector x thỏa mọi ràng buộc:

\[
\mathcal F=\{x:Ax\leq b,\ x\geq0\}.
\]

Mỗi ràng buộc giữ lại một nửa không gian. Miền khả thi là giao của các nửa không gian đó cùng các điều kiện khác.

Nếu không tồn tại vector nào thỏa tất cả ràng buộc, miền khả thi rỗng và bài toán vô nghiệm.

### 3.3. Đa diện

Một đa diện (polyhedron) là giao của hữu hạn nửa không gian đóng. Vì mỗi ràng buộc tuyến tính tạo một tập lồi và giao của các tập lồi vẫn lồi, miền khả thi của LP luôn là tập lồi.

Nếu đa diện bị chặn, nó là polytope. Đa diện có thể không bị chặn, chẳng hạn một miền kéo dài vô hạn theo một hướng.

### 3.4. Tính lồi

Tập \(\mathcal F\) lồi nếu với mọi \(x,y\in\mathcal F\) và \(0\leq\lambda\leq1\):

\[
\boxed{
\lambda x+(1-\lambda)y\in\mathcal F.
}
\]

Đối với ràng buộc \(Ax\leq b\), ta có:

\[
\begin{aligned}
A(\lambda x+(1-\lambda)y)
&=\lambda Ax+(1-\lambda)Ay\\
&\leq\lambda b+(1-\lambda)b\\
&=b.
\end{aligned}
\]

Điều kiện không âm cũng được bảo toàn. Vì vậy miền khả thi của LP là lồi.

### 3.5. Tổ hợp lồi

Vector \(\lambda x+(1-\lambda)y\) là tổ hợp lồi của x và y. Về trực giác, nếu hai phương án phân bổ đều thỏa các giới hạn tuyến tính, một phương án pha trộn theo tỷ lệ giữa chúng cũng thỏa các giới hạn.

Tính chất này không nói rằng mọi tổ hợp tùy ý hoặc mọi phép làm tròn đều khả thi; các hệ số phải không âm và tổng bằng 1.

## 4. Đỉnh, điểm cực biên và nghiệm cơ bản khả thi

### 4.1. Đỉnh của miền đa diện

Một đỉnh (vertex) là điểm góc của miền đa diện, nơi các ràng buộc hoạt động độc lập đủ để xác định điểm đó. Trong hai chiều, đỉnh thường là giao điểm của hai biên ràng buộc không song song.

### 4.2. Ràng buộc hoạt động

Với ràng buộc:

\[
a_i^Tx\leq b_i,
\]

nó hoạt động tại x nếu:

\[
a_i^Tx=b_i.
\]

Nếu bất đẳng thức còn dư nghiêm ngặt, ràng buộc đó không hoạt động tại điểm đang xét.

### 4.3. Điểm cực biên

Một điểm x của tập lồi là điểm cực biên (extreme point) nếu không thể biểu diễn x thành tổ hợp lồi thực sự của hai điểm khác nhau trong tập.

Đối với đa diện, các điểm cực biên chính là các đỉnh.

### 4.4. Nghiệm cơ bản khả thi

Trong dạng chuẩn:

\[
Ax=b,\qquad x\geq0,
\]

với A có hạng hàng đầy đủ m, một nghiệm cơ bản được tạo bằng cách chọn m cột độc lập tuyến tính làm cơ sở, đặt các biến ngoài cơ sở bằng 0 rồi giải các biến cơ sở.

Nếu các biến cơ sở đều không âm, đó là nghiệm cơ bản khả thi (basic feasible solution, BFS). Các BFS tương ứng với các đỉnh của miền khả thi trong dạng chuẩn.

### 4.5. Định lý về nghiệm tối ưu tại đỉnh

Nếu miền khả thi là một polytope không rỗng, hàm mục tiêu tuyến tính đạt giá trị lớn nhất và nhỏ nhất tại ít nhất một đỉnh của miền đó.

Vì thế, trong bài toán hai biến có miền khả thi bị chặn, ta chỉ cần tính giá trị mục tiêu tại các đỉnh để tìm nghiệm tối ưu.

Trong bài toán không bị chặn, cần kiểm tra thêm hướng mà hàm mục tiêu có thể tăng hoặc giảm vô hạn. Không được kết luận một bài toán có nghiệm tối ưu chỉ vì đã tìm được một vài đỉnh.

## 5. Hình học của hàm mục tiêu

### 5.1. Đường đồng mức

Với hàm mục tiêu hai biến:

\[
z=c_1x+c_2y,
\]

mỗi giá trị z cố định tạo một đường thẳng:

\[
c_1x+c_2y=z.
\]

Các đường đồng mức song song với nhau. Khi tối đa hóa, ta dịch đường đồng mức theo hướng làm z tăng; khi tối thiểu hóa, ta dịch theo hướng làm z giảm.

### 5.2. Gradient của mục tiêu

Gradient của hàm tuyến tính:

\[
\nabla z=
\begin{bmatrix}c_1\\c_2\end{bmatrix}
\]

là vector vuông góc với các đường đồng mức và chỉ hướng tăng nhanh nhất theo chuẩn Euclid.

Điểm tối ưu thường xuất hiện ở vị trí đường đồng mức cuối cùng còn tiếp xúc miền khả thi. Điểm tiếp xúc có thể là một đỉnh hoặc cả một cạnh nếu hàm mục tiêu song song với cạnh tối ưu.

### 5.3. Hình dung trong ba chiều

Với ba biến, các ràng buộc tạo thành các mặt phẳng giới hạn một khối đa diện. Mặt phẳng mục tiêu:

\[
c_1x_1+c_2x_2+c_3x_3=z
\]

được dịch chuyển song song cho đến khi đạt điểm tiếp xúc cuối cùng với miền khả thi theo hướng tối ưu.

Trong nhiều chiều hơn, ta không thể vẽ trực tiếp nhưng các lập luận về nửa không gian, tính lồi và đỉnh vẫn giữ nguyên.

## 6. Giải bài toán hai biến bằng phương pháp đồ thị

### 6.1. Các bước

Với LP hai biến:

1. Vẽ đường biên của từng ràng buộc bằng cách thay bất đẳng thức bằng đẳng thức.
2. Xác định phía thỏa bất đẳng thức bằng một điểm thử.
3. Giao các nửa mặt phẳng để có miền khả thi.
4. Tìm tất cả các đỉnh, kể cả giao với trục tọa độ.
5. Tính hàm mục tiêu tại từng đỉnh.
6. Chọn giá trị lớn nhất hoặc nhỏ nhất theo yêu cầu.

### 6.2. Ví dụ sản xuất

Xét mô hình:

\[
\begin{aligned}
\max\quad&z=40x+30y\\
\text{subject to}\quad
&2x+y\leq100,\\
&x+2y\leq80,\\
&x,y\geq0.
\end{aligned}
\]

Các đường biên:

\[
2x+y=100,\qquad x+2y=80.
\]

Giao điểm với trục:

- Đường thứ nhất cắt trục x tại \((50,0)\), trục y tại \((0,100)\).
- Đường thứ hai cắt trục x tại \((80,0)\), trục y tại \((0,40)\).

Do cả hai biến không âm và hai tài nguyên đều bị giới hạn, các đỉnh khả thi là:

\[
(0,0),\quad(50,0),\quad(40,20),\quad(0,40).
\]

Giao điểm của hai đường được tìm bằng:

\[
\begin{cases}
2x+y=100,\\
x+2y=80.
\end{cases}
\]

Từ phương trình đầu \(y=100-2x\). Thế vào phương trình thứ hai:

\[
x+2(100-2x)=80
\]

\[
-3x=-120\Rightarrow x=40,\qquad y=20.
\]

### 6.3. So sánh mục tiêu tại các đỉnh

| Đỉnh \((x,y)\) | \(z=40x+30y\) |
|---|---:|
| \((0,0)\) | 0 |
| \((50,0)\) | 2.000 |
| \((40,20)\) | 2.200 |
| \((0,40)\) | 1.200 |

Vậy nghiệm tối ưu:

\[
\boxed{x^*=40,\quad y^*=20,\quad z^*=2200.}
\]

Phương án dùng hết cả 100 giờ máy và 80 đơn vị vật liệu.

### 6.4. Kiểm tra nghiệm

Thế \((40,20)\) vào các ràng buộc:

\[
2(40)+20=100\leq100,
\]

\[
40+2(20)=80\leq80,
\]

và \(x,y\geq0\). Nghiệm khả thi. So sánh với mọi đỉnh cho thấy nó tối ưu.

## 7. Các trạng thái của bài toán LP

### 7.1. Bài toán khả thi

Một LP khả thi (feasible) nếu tồn tại ít nhất một vector x thỏa tất cả ràng buộc. Một vector như vậy gọi là nghiệm khả thi, dù nó chưa chắc tối ưu.

### 7.2. Bài toán vô nghiệm

Một LP vô nghiệm (infeasible) nếu các ràng buộc mâu thuẫn và miền khả thi rỗng.

Ví dụ:

\[
x\geq2,\qquad x\leq1.
\]

Không có giá trị x nào thỏa đồng thời hai điều kiện.

### 7.3. Bài toán không bị chặn

Một bài toán tối đa hóa không bị chặn (unbounded) nếu có thể làm giá trị mục tiêu tăng vô hạn mà vẫn giữ tính khả thi.

Ví dụ:

\[
\max z=x+y,\qquad x,y\geq0.
\]

Không có giới hạn trên cho x hoặc y, nên z có thể tăng tùy ý.

Một miền khả thi không bị chặn không nhất thiết làm bài toán tối ưu không bị chặn. Ví dụ:

\[
\max x,\quad 0\leq x\leq1,\quad y\geq0
\]

có miền khả thi kéo dài vô hạn theo y, nhưng giá trị tối ưu vẫn là 1.

### 7.4. Nghiệm tối ưu duy nhất

Một nghiệm tối ưu là duy nhất nếu chỉ có một điểm khả thi đạt giá trị mục tiêu tốt nhất. Điều này thường xảy ra khi đường đồng mức cuối cùng chỉ tiếp xúc miền khả thi tại một đỉnh.

### 7.5. Nhiều nghiệm tối ưu

Nếu hàm mục tiêu song song với một cạnh của miền khả thi và đạt cực trị trên cả cạnh đó, mọi điểm trên cạnh đều tối ưu.

Ví dụ:

\[
\max z=x+y
\]

với:

\[
x+y\leq4,\qquad x,y\geq0.
\]

Mọi điểm trên đoạn \(x+y=4\), \(x,y\geq0\), đều đạt \(z=4\).

### 7.6. Suy biến

Một nghiệm cơ bản khả thi là suy biến (degenerate) nếu có ít nhất một biến cơ sở bằng 0. Về hình học, tại một đỉnh có thể có nhiều ràng buộc hoạt động hơn số chiều cần thiết để xác định đỉnh.

Suy biến có thể khiến một bước của thuật toán đơn hình không cải thiện giá trị mục tiêu dù cơ sở thay đổi. Trong trường hợp đặc biệt, việc chọn pivot không cẩn thận có thể dẫn đến lặp chu trình.

## 8. Đưa mô hình về dạng chuẩn

### 8.1. Dạng chuẩn thường dùng

Một dạng thuận tiện cho thuật toán:

\[
\boxed{
\begin{aligned}
\max\quad&c^Tx\\
\text{subject to}\quad
&Ax\leq b,\\
&x\geq0.
\end{aligned}
}
\]

Một dạng chuẩn khác dùng phương trình:

\[
Ax=b,\qquad x\geq0.
\]

Trong dạng phương trình, ta thêm biến phụ để chuyển bất đẳng thức thành đẳng thức.

### 8.2. Ràng buộc dạng nhỏ hơn hoặc bằng

Với:

\[
a^Tx\leq b,
\]

thêm biến dư (slack variable) \(s\geq0\):

\[
a^Tx+s=b.
\]

Biến s biểu diễn lượng tài nguyên chưa dùng.

Ví dụ:

\[
2x+y\leq100
\]

được viết:

\[
2x+y+s_1=100,\qquad s_1\geq0.
\]

### 8.3. Ràng buộc dạng lớn hơn hoặc bằng

Với:

\[
a^Tx\geq b,
\]

trừ biến thừa (surplus variable) \(s\geq0\):

\[
a^Tx-s=b.
\]

Ví dụ:

\[
x+y\geq20
\]

thành:

\[
x+y-s_1=20,\qquad s_1\geq0.
\]

### 8.4. Ràng buộc đẳng thức

Ràng buộc:

\[
a^Tx=b
\]

đã ở dạng phương trình, không cần biến slack.

### 8.5. Biến tự do dấu

Nếu biến x không bị giới hạn dấu, biểu diễn:

\[
\boxed{x=x^+-x^-,\qquad x^+,x^-\geq0.}
\]

Sau đó thay x bằng hiệu hai biến không âm trong hàm mục tiêu và các ràng buộc.

### 8.6. Biến có cận dưới khác 0

Nếu:

\[
x\geq l,
\]

đặt:

\[
x'=x-l,\qquad x'\geq0.
\]

Thay \(x=x'+l\) vào mô hình. Cách này chuyển cận dưới thành điều kiện không âm.

### 8.7. Biến có cận trên

Nếu:

\[
l\leq x\leq u,
\]

đặt \(x'=x-l\), khi đó:

\[
0\leq x'\leq u-l.
\]

Với biến không âm có cận trên x≤u, có thể giữ ràng buộc x≤u như một dòng riêng.

### 8.8. Đổi dấu mục tiêu

Tối đa hóa \(c^Tx\) tương đương tối thiểu hóa \(-c^Tx\):

\[
\max c^Tx\quad\Longleftrightarrow\quad
\min -c^Tx.
\]

Điều này hữu ích khi dùng thư viện chỉ nhận bài toán tối thiểu hóa.

## 9. Ý tưởng thuật toán đơn hình

### 9.1. Vì sao không cần duyệt mọi điểm?

Miền khả thi chứa vô số điểm. Nếu miền là một polytope, định lý tối ưu tại đỉnh cho biết có thể tìm nghiệm tối ưu trong tập các đỉnh. Tuy nhiên, số đỉnh có thể rất lớn, nên duyệt tất cả không hiệu quả.

Thuật toán đơn hình (simplex) di chuyển từ một nghiệm cơ bản khả thi sang một nghiệm cơ bản khả thi kề, thường làm cải thiện giá trị mục tiêu ở mỗi bước.

### 9.2. Trực giác

Trong hai chiều, thuật toán đi dọc các cạnh của đa giác khả thi. Trong nhiều chiều, nó di chuyển giữa các đỉnh kề nhau của đa diện.

Tại mỗi bước, thuật toán chọn:

- Biến ngoài cơ sở có khả năng cải thiện mục tiêu để đưa vào cơ sở.
- Biến cơ sở rời khỏi cơ sở để duy trì tính khả thi.
- Pivot để cập nhật hệ phương trình và nghiệm cơ bản.

### 9.3. Kiểm tra tối ưu

Khi không còn biến ngoài cơ sở nào có thể cải thiện mục tiêu theo điều kiện tối ưu của bảng đơn hình, nghiệm hiện tại là tối ưu.

Nếu có hướng cải thiện nhưng không có biến nào bị giới hạn để rời cơ sở, bài toán có thể không bị chặn theo hướng đó.

### 9.4. Phép pivot

Pivot là phép biến đổi đại số tương đương với việc thay một biến cơ sở bằng một biến ngoài cơ sở. Hàng và cột pivot xác định cách cập nhật nghiệm cơ bản.

### 9.5. Suy biến và chống chu trình

Trong nghiệm suy biến, phép pivot có thể không làm tăng giá trị mục tiêu. Các quy tắc chọn pivot nhất quán, chẳng hạn quy tắc Bland trong lý thuyết, giúp tránh chu trình trong số học chính xác.

### 9.6. Độ phức tạp

Simplex thường hoạt động tốt trong nhiều ứng dụng thực tế nhưng có trường hợp xấu nhất với số bước tăng theo hàm mũ. Các thuật toán điểm trong (interior-point methods) là một họ phương pháp khác có bảo đảm đa thức trong mô hình tính toán thích hợp.

## 10. Đối ngẫu của quy hoạch tuyến tính

### 10.1. Bài toán nguyên thủy

Xét dạng nguyên thủy:

\[
\boxed{
\begin{aligned}
\max\quad&c^Tx\\
\text{subject to}\quad
&Ax\leq b,\\
&x\geq0.
\end{aligned}
}
\]

Giả sử có m ràng buộc và n biến. Mỗi ràng buộc nguyên thủy sẽ tương ứng với một biến đối ngẫu.

### 10.2. Bài toán đối ngẫu

Bài toán đối ngẫu tương ứng:

\[
\boxed{
\begin{aligned}
\min\quad&b^Ty\\
\text{subject to}\quad
&A^Ty\geq c,\\
&y\geq0.
\end{aligned}
}
\]

Trong đó \(y\in\mathbb R^m\). Số biến đối ngẫu bằng số ràng buộc nguyên thủy; số ràng buộc đối ngẫu bằng số biến nguyên thủy.

### 10.3. Diễn giải kinh tế

Trong bài toán sản xuất:

- \(b_i\) là lượng tài nguyên i sẵn có.
- \(y_i\) có thể được diễn giải là giá trị biên hoặc giá bóng của một đơn vị tài nguyên i trong điều kiện mô hình hiện tại.
- Ràng buộc \(A^Ty\geq c\) yêu cầu tổng giá trị đối ngẫu của tài nguyên dùng cho một đơn vị hoạt động ít nhất bằng lợi ích trực tiếp của hoạt động đó.

Đối ngẫu cung cấp một góc nhìn khác về cùng bài toán tối ưu.

## 11. Đối ngẫu yếu và đối ngẫu mạnh

### 11.1. Định lý đối ngẫu yếu

Với mọi nghiệm khả thi x của bài toán nguyên thủy và y của bài toán đối ngẫu:

\[
\boxed{c^Tx\leq b^Ty.}
\]

Chứng minh:

Vì \(A^Ty\geq c\) và \(x\geq0\):

\[
c^Tx\leq(A^Ty)^Tx=y^TAx.
\]

Vì \(Ax\leq b\) và \(y\geq0\):

\[
y^TAx\leq y^Tb=b^Ty.
\]

Kết hợp hai bất đẳng thức:

\[
c^Tx\leq b^Ty.
\]

Do đó mọi nghiệm khả thi đối ngẫu tạo ra một cận trên cho giá trị của mọi nghiệm khả thi nguyên thủy trong bài toán tối đa hóa.

### 11.2. Định lý đối ngẫu mạnh

Nếu bài toán LP nguyên thủy và đối ngẫu đều khả thi, thì chúng có giá trị tối ưu hữu hạn và bằng nhau:

\[
\boxed{c^Tx^*=b^Ty^*.}
\]

Phát biểu chính xác hơn cho LP hữu hạn chiều: nếu một trong hai bài toán có nghiệm tối ưu hữu hạn thì bài toán kia cũng có nghiệm tối ưu và hai giá trị tối ưu bằng nhau.

### 11.3. Chứng nhận tối ưu

Nếu ta tìm được x khả thi cho nguyên thủy và y khả thi cho đối ngẫu, đồng thời:

\[
c^Tx=b^Ty,
\]

thì theo đối ngẫu yếu, cả hai đều tối ưu. Đây là một chứng nhận tối ưu có thể kiểm tra bằng các phép nhân và so sánh tuyến tính.

## 12. Ví dụ đối ngẫu và giá bóng

### 12.1. Bài toán nguyên thủy

Xét:

\[
\begin{aligned}
\max\quad&3x+2y\\
\text{subject to}\quad
&x+y\leq4,\\
&x\leq2,\\
&y\leq3,\\
&x,y\geq0.
\end{aligned}
\]

Gọi \(u,v,w\) lần lượt là biến đối ngẫu cho ba giới hạn.

### 12.2. Bài toán đối ngẫu

Ta có:

\[
\boxed{
\begin{aligned}
\min\quad&4u+2v+3w\\
\text{subject to}\quad
&u+v\geq3,\\
&u+w\geq2,\\
&u,v,w\geq0.
\end{aligned}
}
\]

### 12.3. Hai nghiệm khả thi cùng giá trị

Chọn nghiệm nguyên thủy:

\[
x=2,\qquad y=2.
\]

Giá trị mục tiêu:

\[
3(2)+2(2)=10.
\]

Chọn nghiệm đối ngẫu:

\[
u=2,\qquad v=1,\qquad w=0.
\]

Kiểm tra:

\[
u+v=3\geq3,\qquad
u+w=2\geq2.
\]

Giá trị đối ngẫu:

\[
4(2)+2(1)+3(0)=10.
\]

Hai giá trị bằng nhau. Theo đối ngẫu yếu, cả hai nghiệm đều tối ưu.

### 12.4. Giá bóng

Trong ví dụ, u=2 và v=1 là các giá bóng tại nghiệm tối ưu theo cách diễn giải cục bộ của bài toán. Khi tăng vế phải của ràng buộc thứ nhất thêm một đơn vị và cơ sở tối ưu không thay đổi, giá trị tối ưu có thể tăng xấp xỉ 2 đơn vị. Với ràng buộc thứ hai, mức tăng tương ứng xấp xỉ 1 đơn vị.

Đây là diễn giải biên trong một khoảng biến thiên mà cơ sở tối ưu còn giữ nguyên. Nếu thay đổi tài nguyên đủ lớn để cơ sở tối ưu đổi, giá bóng có thể thay đổi.

## 13. Điều kiện bù trừ

### 13.1. Công thức

Với cặp nghiệm tối ưu x và y trong mô hình nguyên thủy–đối ngẫu ở trên, điều kiện bù trừ (complementary slackness):

\[
\boxed{
y_i\bigl(b_i-a_i^Tx\bigr)=0
\quad\text{với mọi }i,
}
\]

và:

\[
\boxed{
x_j\bigl((A^Ty)_j-c_j\bigr)=0
\quad\text{với mọi }j.
}
\]

### 13.2. Diễn giải

Điều kiện thứ nhất:

- Nếu biến đối ngẫu \(y_i>0\), ràng buộc nguyên thủy i phải hoạt động.
- Nếu ràng buộc nguyên thủy i còn dư, biến đối ngẫu tương ứng phải bằng 0.

Điều kiện thứ hai:

- Nếu biến nguyên thủy \(x_j>0\), ràng buộc đối ngẫu j phải đạt dấu bằng.
- Nếu ràng buộc đối ngẫu j còn dư, biến nguyên thủy tương ứng phải bằng 0.

### 13.3. Kiểm tra ví dụ

Với nghiệm:

\[
x=2,\quad y=2,\quad u=2,\quad v=1,\quad w=0,
\]

các ràng buộc nguyên thủy:

\[
x+y=4,\qquad x=2,\qquad y=2<3.
\]

Ràng buộc thứ ba còn dư nên biến đối ngẫu w=0. Hai biến x,y dương nên hai ràng buộc đối ngẫu tương ứng đều đạt dấu bằng:

\[
u+v=3,\qquad u+w=2.
\]

Các điều kiện bù trừ được thỏa.

## 14. Phân tích độ nhạy

### 14.1. Câu hỏi sau khi tìm nghiệm

Một nghiệm tối ưu trả lời phương án tốt nhất theo các hệ số và giới hạn hiện tại. Trong thực tế, các hệ số có thể thay đổi:

- Nguồn lực được bổ sung hoặc cắt giảm.
- Lợi nhuận hoặc chi phí thay đổi.
- Nhu cầu thị trường thay đổi.
- Năng suất hoặc định mức tài nguyên thay đổi.

Phân tích độ nhạy (sensitivity analysis) xem nghiệm và giá trị tối ưu phản ứng thế nào trước các thay đổi đó.

### 14.2. Thay đổi vế phải

Với mô hình:

\[
\max c^Tx,\qquad Ax\leq b,\quad x\geq0,
\]

thay đổi \(b_i\) làm thay đổi miền khả thi. Giá bóng \(y_i^*\) cho biết tốc độ thay đổi cục bộ của giá trị tối ưu theo \(b_i\), khi cơ sở tối ưu giữ nguyên và điều kiện khả thi còn thỏa.

### 14.3. Thay đổi hệ số mục tiêu

Thay đổi \(c_j\) làm thay đổi hướng các đường đồng mức. Nghiệm hiện tại có thể tiếp tục tối ưu trong một khoảng thay đổi của hệ số; ngoài khoảng đó, một đỉnh khác có thể trở thành tối ưu.

### 14.4. Độ dư tài nguyên

Với ràng buộc:

\[
a_i^Tx\leq b_i,
\]

độ dư (slack) tại nghiệm x:

\[
s_i=b_i-a_i^Tx.
\]

Nếu \(s_i=0\), tài nguyên được dùng hết và ràng buộc hoạt động. Nếu \(s_i>0\), còn tài nguyên chưa dùng; điều kiện bù trừ buộc biến đối ngẫu tương ứng bằng 0. Ngược lại, ràng buộc hoạt động có thể có giá bóng dương hoặc bằng 0. Trong trường hợp suy biến, nghiệm đối ngẫu và giá bóng có thể không duy nhất.

### 14.5. Giới hạn của phân tích độ nhạy

Giá bóng không phải mức tăng giá trị tối ưu cho mọi thay đổi tùy ý. Khi thay đổi vượt khoảng cho phép, cơ sở tối ưu có thể đổi và quan hệ tuyến tính cục bộ không còn đúng.

## 15. Cài đặt LP bằng Python

### 15.1. Dùng SciPy

Hàm scipy.optimize.linprog giải bài toán tối thiểu hóa:

\[
\min c^Tx.
\]

Vì vậy, để giải bài toán tối đa hóa \(40x+30y\), ta truyền vector mục tiêu \((-40,-30)\).

~~~python
from scipy.optimize import linprog

# Maximize 40*x + 30*y
# subject to:
# 2*x + y <= 100
# x + 2*y <= 80
# x, y >= 0

result = linprog(
    c=[-40, -30],
    A_ub=[
        [2, 1],
        [1, 2],
    ],
    b_ub=[100, 80],
    bounds=[(0, None), (0, None)],
    method="highs",
)

if result.success:
    x, y = result.x
    maximum_profit = -result.fun
    print("x =", x)
    print("y =", y)
    print("maximum objective =", maximum_profit)
else:
    print("solver status:", result.message)
~~~

Kết quả tối ưu dự kiến là \(x=40\), \(y=20\), giá trị mục tiêu 2200.

### 15.2. Ràng buộc đẳng thức

Nếu có \(A_{eq}x=b_{eq}\), truyền các ma trận và vector đẳng thức tương ứng cùng với các ràng buộc bất đẳng thức.

### 15.3. Cận biến

Mỗi biến có thể có cận dưới và cận trên. Ví dụ:

~~~python
bounds = [
    (0, 10),       # x1 between 0 and 10
    (2, None),     # x2 at least 2
    (None, None),  # x3 is free
]
~~~

### 15.4. Đọc trạng thái solver

Không chỉ đọc vector nghiệm. Cần kiểm tra:

- Solver báo thành công hay thất bại.
- Giá trị mục tiêu.
- Các ràng buộc và cận có được thỏa trong dung sai số hay không.
- Trạng thái là tối ưu, vô nghiệm hay không bị chặn.
- Phần dư và thông tin đối ngẫu nếu solver cung cấp.

### 15.5. Kiểm tra nghiệm độc lập

~~~python
import numpy as np

x = np.asarray(result.x)
A = np.asarray([[2, 1], [1, 2]])
b = np.asarray([100, 80])

assert np.all(A @ x <= b + 1e-8)
assert np.all(x >= -1e-8)
print("objective =", np.dot([40, 30], x))
~~~

Dung sai phải phù hợp với thang đo và độ chính xác của bài toán; không nên dùng một ngưỡng cố định thiếu cân nhắc cho mọi mô hình.

## 16. LP và quy hoạch tuyến tính nguyên

### 16.1. Khác biệt về miền nghiệm

LP cho phép biến nhận giá trị thực trong miền ràng buộc. ILP yêu cầu một số hoặc tất cả biến là số nguyên:

\[
x_j\in\mathbb Z.
\]

Miền nghiệm nguyên thường là tập rời rạc, không còn là một miền lồi liên tục như polyhedron của LP.

### 16.2. Vì sao làm tròn nghiệm LP có thể sai?

Xét:

\[
x+y=1,\qquad x,y\geq0.
\]

Nghiệm LP có thể là \((0.5,0.5)\). Nếu x,y phải nguyên, nghiệm này không hợp lệ. Làm tròn cả hai xuống cho \((0,0)\), cũng vi phạm đẳng thức.

Ngay cả khi làm tròn tạo nghiệm khả thi, nó cũng không bảo đảm tối ưu cho ILP.

### 16.3. Nghiệm thư giãn LP

Bỏ điều kiện nguyên để giải LP thư giãn (LP relaxation). Với bài toán tối đa hóa và miền nguyên là tập con miền thư giãn, giá trị tối ưu LP là một cận trên cho giá trị tối ưu nguyên. Với bài toán tối thiểu hóa, nó là một cận dưới.

Các thuật toán như branch-and-bound sử dụng cận từ LP thư giãn để tìm nghiệm nguyên tối ưu.

## 17. Những lỗi thường gặp

- **Định nghĩa biến không rõ:** cần nêu ý nghĩa và đơn vị của từng biến.
- **Viết sai chiều ràng buộc:** “không vượt quá” là \(\leq\), “ít nhất” là \(\geq\).
- **Bỏ điều kiện không âm:** biến số lượng thường không thể âm, trừ khi mô hình nói rõ biến tự do.
- **Trộn đơn vị:** các số hạng trong cùng một ràng buộc phải cùng đơn vị sau khi nhân hệ số.
- **Đưa tích hoặc bình phương vào LP:** \(xy\), \(x^2\) làm mô hình trở thành phi tuyến.
- **Nhầm miền khả thi với tập nghiệm tối ưu:** miền khả thi chứa mọi phương án hợp lệ, chỉ một phần của nó có thể tối ưu.
- **Chỉ kiểm tra một vài điểm:** phương pháp đồ thị cần xét mọi đỉnh của miền đa giác khả thi.
- **Bỏ sót giao điểm với trục:** các đỉnh tại \(x=0\) hoặc \(y=0\) thường quan trọng.
- **Kết luận miền không bị chặn đồng nghĩa mục tiêu không bị chặn:** miền có thể kéo dài theo hướng không làm mục tiêu tăng.
- **Cho rằng mọi LP có nghiệm tối ưu:** LP có thể vô nghiệm hoặc không bị chặn.
- **Dùng giá bóng ngoài khoảng ổn định:** giá bóng là thông tin biên khi cơ sở tối ưu không đổi.
- **Nhầm đối ngẫu yếu với đối ngẫu mạnh:** đối ngẫu yếu cho bất đẳng thức giữa mọi cặp nghiệm khả thi; đối ngẫu mạnh cho bằng nhau tại tối ưu khi điều kiện tồn tại thích hợp.
- **Làm tròn nghiệm LP để thay cho ILP:** làm tròn có thể phá tính khả thi và không bảo đảm tối ưu.
- **Không kiểm tra trạng thái solver:** cần phân biệt tối ưu, vô nghiệm, không bị chặn và lỗi số.

## 18. Quy trình giải và kiểm chứng một LP

Khi giải một bài toán:

1. **Đọc yêu cầu:** xác định tối đa hóa hay tối thiểu hóa.
2. **Đặt biến:** ghi ý nghĩa, đơn vị và miền giá trị.
3. **Viết hàm mục tiêu:** kiểm tra dấu và đơn vị hệ số.
4. **Viết ràng buộc:** mỗi giới hạn thực tế thành một dòng tuyến tính.
5. **Xác định miền khả thi:** kiểm tra các điều kiện có mâu thuẫn không.
6. **Chọn cách giải:** đồ thị cho hai biến; simplex hoặc interior-point cho mô hình lớn.
7. **Phân loại trạng thái:** khả thi, vô nghiệm, không bị chặn, tối ưu duy nhất hay nhiều nghiệm tối ưu.
8. **Kiểm tra nghiệm:** thay lại vào mọi ràng buộc và tính lại mục tiêu.
9. **Phân tích đối ngẫu:** dùng giá bóng và điều kiện bù trừ để hiểu tài nguyên.
10. **Phân tích độ nhạy:** kiểm tra tác động của thay đổi hệ số và giới hạn.
11. **Đối chiếu thực tế:** xem nghiệm liên tục có phù hợp hay cần mô hình nguyên.

## 19. Tự kiểm tra

1. Ba thành phần chính của một mô hình quy hoạch tuyến tính là gì?
2. Phân biệt ràng buộc tuyến tính và phi tuyến bằng ví dụ.
3. Miền khả thi của LP là gì?
4. Vì sao miền khả thi của LP là tập lồi?
5. Phân biệt polyhedron và polytope.
6. Đỉnh và điểm cực biên có quan hệ như thế nào?
7. Khi nào có thể tìm nghiệm tối ưu bằng cách so sánh các đỉnh?
8. Phân biệt bài toán vô nghiệm và không bị chặn.
9. Biến slack và surplus khác nhau ra sao?
10. Một biến tự do dấu được biểu diễn bằng hai biến không âm thế nào?
11. Thuật toán đơn hình di chuyển giữa những điểm nào?
12. Viết bài toán đối ngẫu của dạng nguyên thủy tối đa hóa với \(Ax\leq b,x\geq0\).
13. Đối ngẫu yếu phát biểu điều gì?
14. Điều kiện bù trừ cho biết điều gì về ràng buộc hoạt động?
15. Giá bóng có thể được dùng trong khoảng thay đổi nào?
16. Vì sao không thể đơn giản làm tròn nghiệm LP để giải ILP?

**Gợi ý trả lời:**

1. Biến quyết định, hàm mục tiêu và các ràng buộc.
2. \(2x+3y\leq10\) tuyến tính; \(xy\leq10\) phi tuyến.
3. Tập tất cả vector biến thỏa mọi ràng buộc và cận biến.
4. Vì mỗi ràng buộc tuyến tính xác định một nửa không gian lồi và giao của các tập lồi vẫn lồi.
5. Polyhedron là giao hữu hạn nửa không gian; polytope là polyhedron bị chặn.
6. Với đa diện, điểm cực biên chính là đỉnh.
7. Khi miền khả thi là polytope không rỗng; hàm tuyến tính đạt cực trị tại ít nhất một đỉnh.
8. Vô nghiệm nghĩa là không có phương án thỏa ràng buộc; không bị chặn nghĩa là mục tiêu có thể cải thiện vô hạn trên miền khả thi.
9. Slack được cộng vào ràng buộc \(\leq\); surplus được trừ khỏi ràng buộc \(\geq\).
10. \(x=x^+-x^-\), với \(x^+,x^-\geq0\).
11. Giữa các nghiệm cơ bản khả thi tương ứng với các đỉnh kề nhau.
12. \(\min b^Ty\) với \(A^Ty\geq c,\ y\geq0\).
13. Mọi nghiệm khả thi nguyên thủy có giá trị không vượt giá trị của mọi nghiệm khả thi đối ngẫu.
14. Biến đối ngẫu dương chỉ có thể ứng với ràng buộc nguyên thủy hoạt động; biến nguyên thủy dương buộc ràng buộc đối ngẫu tương ứng đạt dấu bằng.
15. Trong khoảng thay đổi mà cơ sở tối ưu còn giữ nguyên và nghiệm vẫn khả thi.
16. Làm tròn có thể phá ràng buộc và không bảo đảm đạt nghiệm nguyên tối ưu.

## 20. Kết nối với các chủ đề tiếp theo

Quy hoạch tuyến tính kết hợp mô hình đại số với hình học lồi. Các ràng buộc xác định một miền đa diện; hàm mục tiêu tuyến tính chọn điểm hoặc mặt tối ưu trên miền đó. Định lý tối ưu tại đỉnh giải thích phương pháp đồ thị và thuật toán đơn hình, còn dạng chuẩn cho phép biểu diễn bài toán bằng ma trận và biến phụ.

Đối ngẫu, đối ngẫu mạnh và điều kiện bù trừ cung cấp chứng nhận tối ưu cũng như cách diễn giải giá trị biên của tài nguyên. Phân tích độ nhạy giúp đánh giá độ ổn định của quyết định khi dữ liệu thay đổi. Khi biến phải nguyên, cần chuyển sang quy hoạch tuyến tính nguyên và các phương pháp như branch-and-bound. Những ý tưởng này là nền tảng cho tối ưu hóa vận hành, lập lịch, phân bổ tài nguyên, mạng và học máy.
