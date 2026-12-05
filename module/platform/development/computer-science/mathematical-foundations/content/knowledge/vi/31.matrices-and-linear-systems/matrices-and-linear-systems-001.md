# Ma trận, kích thước và các loại ma trận cơ bản

Ma trận là một cách sắp xếp các số hoặc phần tử theo hàng và cột. Cấu trúc này cho phép biểu diễn dữ liệu dạng bảng, hệ phương trình tuyến tính, phép biến đổi hình học, đồ thị và nhiều mô hình tính toán. Trong khoa học máy tính, ma trận xuất hiện trong xử lý ảnh, học máy, đồ họa, phân tích mạng và các thuật toán số.

Để làm việc chính xác với ma trận, trước hết cần đọc được kích thước, xác định vị trí từng phần tử và phân biệt các loại ma trận. Kích thước quyết định hai ma trận có thể cộng hay nhân với nhau hay không; cấu trúc đặc biệt như ma trận đơn vị, ma trận đường chéo hoặc ma trận đối xứng giúp nhận ra tính chất và chọn phép tính phù hợp.

Bài học giới thiệu ký hiệu ma trận, số hàng và số cột, các loại ma trận cơ bản, phép chuyển vị, vết ma trận, ma trận thưa và ma trận khối. Các ví dụ đi từ cách đọc phần tử đến việc kiểm tra kích thước trong những phép toán thường gặp.

## 1. Ma trận là gì?

Một ma trận là một bảng chữ nhật gồm các phần tử được sắp xếp thành hàng và cột. Các phần tử có thể là số thực, số phức hoặc phần tử thuộc một trường hay cấu trúc đại số phù hợp.

Một ma trận có \(m\) hàng và \(n\) cột thường được ký hiệu:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}\\
a_{21}&a_{22}&\cdots&a_{2n}\\
\vdots&\vdots&\ddots&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}
\end{bmatrix}
\]

Trong đó \(a_{ij}\) là phần tử ở hàng \(i\), cột \(j\).

Ta viết:

\[
\boxed{A\in\mathbb{R}^{m\times n}}
\]

nếu các phần tử của \(A\) là số thực, ma trận có \(m\) hàng và \(n\) cột. Ký hiệu \(m\times n\) được đọc là “m hàng, n cột”.

Ví dụ:

\[
A=
\begin{bmatrix}
2&-1&4\\
0&3&5
\end{bmatrix}
\]

Ma trận này có 2 hàng và 3 cột, nên:

\[
A\in\mathbb{R}^{2\times3}
\]

Các phần tử cụ thể là:

\[
a_{11}=2,\quad a_{12}=-1,\quad a_{13}=4
\]

\[
a_{21}=0,\quad a_{22}=3,\quad a_{23}=5
\]

Chỉ số thứ nhất luôn chỉ hàng; chỉ số thứ hai chỉ cột.

## 2. Kích thước và cách đọc phần tử

Kích thước (dimension hoặc shape) của ma trận là cặp số:

\[
\operatorname{shape}(A)=(m,n)
\]

Trong đó:

- \(m\) là số hàng.
- \(n\) là số cột.
- Tổng số phần tử là \(mn\).

Với ma trận \(A\in\mathbb{R}^{m\times n}\), chỉ số hợp lệ của phần tử là:

\[
1\le i\le m,\qquad 1\le j\le n
\]

Trong ký hiệu toán học phổ biến, chỉ số thường bắt đầu từ 1. Trong nhiều ngôn ngữ lập trình, mảng được đánh chỉ số từ 0; khi đó phần tử ở hàng thứ \(i\), cột thứ \(j\) theo cách đếm toán học thường nằm tại chỉ số mảng \([i-1][j-1]\).

### Ví dụ đọc kích thước

Cho:

\[
B=
\begin{bmatrix}
7&8\\
-2&0\\
5&1
\end{bmatrix}
\]

Ta có:

\[
B\in\mathbb{R}^{3\times2}
\]

Ma trận có 3 hàng, 2 cột và 6 phần tử. Phần tử \(b_{3,1}=5\), còn \(b_{2,2}=0\).

Không được đọc kích thước này thành \(2\times3\). Thứ tự luôn là số hàng trước, số cột sau.

## 3. Ma trận hàng và ma trận cột

### Ma trận hàng

Ma trận hàng chỉ có một hàng:

\[
R=
\begin{bmatrix}
3&-1&2&0
\end{bmatrix}
\]

Do đó:

\[
R\in\mathbb{R}^{1\times4}
\]

Ma trận hàng thường được dùng để biểu diễn một bản ghi gồm nhiều thuộc tính hoặc một vector hàng.

### Ma trận cột

Ma trận cột chỉ có một cột:

\[
C=
\begin{bmatrix}
3\\
-1\\
2\\
0
\end{bmatrix}
\]

Do đó:

\[
C\in\mathbb{R}^{4\times1}
\]

Ma trận cột thường được gọi là vector cột. Trong đại số tuyến tính, vector thường được biểu diễn dưới dạng ma trận cột để thuận tiện cho phép nhân ma trận.

### Phân biệt vector hàng và vector cột

Hai ma trận:

\[
R=\begin{bmatrix}1&2&3\end{bmatrix},
\qquad
C=\begin{bmatrix}1\\2\\3\end{bmatrix}
\]

có cùng các giá trị theo thứ tự nhưng khác kích thước:

\[
R\in\mathbb{R}^{1\times3},\qquad
C\in\mathbb{R}^{3\times1}
\]

Vì vậy chúng không phải cùng một ma trận. Hướng hàng hay cột ảnh hưởng trực tiếp đến tính tương thích khi nhân ma trận.

## 4. Ma trận chữ nhật và ma trận vuông

### Ma trận chữ nhật

Ma trận có số hàng khác số cột được gọi là ma trận chữ nhật.

Ví dụ:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}
\in\mathbb{R}^{2\times3}
\]

Đây là ma trận chữ nhật vì \(2\ne3\).

### Ma trận vuông

Ma trận có số hàng bằng số cột được gọi là ma trận vuông. Nếu có \(n\) hàng và \(n\) cột, ta gọi đó là ma trận vuông cấp \(n\):

\[
A\in\mathbb{R}^{n\times n}
\]

Ví dụ:

\[
M=
\begin{bmatrix}
2&1\\
-3&4
\end{bmatrix}
\]

là ma trận vuông cấp 2.

Ma trận vuông có đường chéo chính gồm các phần tử:

\[
a_{11},a_{22},\ldots,a_{nn}
\]

Các khái niệm như định thức, vết, ma trận nghịch đảo và trị riêng thường được định nghĩa cho ma trận vuông.

## 5. Ma trận không

Ma trận không là ma trận mà tất cả phần tử đều bằng 0. Ký hiệu thường dùng là \(O\) hoặc \(0\), kèm kích thước khi cần phân biệt:

\[
O_{m\times n}=
\begin{bmatrix}
0&0&\cdots&0\\
0&0&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&0
\end{bmatrix}
\]

Ví dụ:

\[
O_{2\times3}=
\begin{bmatrix}
0&0&0\\
0&0&0
\end{bmatrix}
\]

Ma trận không có thể là ma trận chữ nhật hoặc ma trận vuông. Khi cộng với một ma trận cùng kích thước, nó không làm thay đổi ma trận đó:

\[
A+O_{m\times n}=A
\]

Khi nhân một ma trận phù hợp với ma trận không, kết quả là ma trận không có kích thước theo quy tắc nhân ma trận.

## 6. Ma trận đơn vị

Ma trận đơn vị cấp \(n\), ký hiệu \(I_n\), là ma trận vuông có các phần tử trên đường chéo chính bằng 1 và mọi phần tử ngoài đường chéo chính bằng 0:

\[
\boxed{
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}
}
\]

Ví dụ:

\[
I_3=
\begin{bmatrix}
1&0&0\\
0&1&0\\
0&0&1
\end{bmatrix}
\]

Ma trận đơn vị đóng vai trò tương tự số 1 trong phép nhân. Nếu \(A\) có kích thước phù hợp:

\[
AI_n=A,\qquad I_mA=A
\]

Cụ thể, với \(A\in\mathbb{R}^{m\times n}\):

\[
AI_n=A,\qquad I_mA=A
\]

Chỉ số cấp của ma trận đơn vị phải khớp với chiều tương ứng của ma trận \(A\).

## 7. Ma trận đường chéo

Ma trận đường chéo là ma trận vuông mà mọi phần tử ngoài đường chéo chính đều bằng 0:

\[
D=
\begin{bmatrix}
d_1&0&\cdots&0\\
0&d_2&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&d_n
\end{bmatrix}
\]

Ví dụ:

\[
D=
\begin{bmatrix}
2&0&0\\
0&-1&0\\
0&0&5
\end{bmatrix}
\]

Các giá trị \(d_1,\ldots,d_n\) trên đường chéo có thể bằng 0 hoặc khác 0. Ma trận đơn vị là một trường hợp đặc biệt của ma trận đường chéo khi mọi phần tử đường chéo đều bằng 1.

Ma trận đường chéo thường dễ tính toán. Chẳng hạn, nhân một vector với ma trận đường chéo chỉ làm co giãn từng tọa độ tương ứng:

\[
D
\begin{bmatrix}
x_1\\x_2\\x_3
\end{bmatrix}
=
\begin{bmatrix}
2x_1\\-x_2\\5x_3
\end{bmatrix}
\]

## 8. Ma trận vô hướng

Ma trận vô hướng (scalar matrix) là ma trận đường chéo có tất cả phần tử trên đường chéo chính bằng cùng một số \(c\):

\[
\boxed{cI_n}
\]

Ví dụ:

\[
3I_3=
\begin{bmatrix}
3&0&0\\
0&3&0\\
0&0&3
\end{bmatrix}
\]

Ma trận vô hướng biểu diễn phép co giãn đồng đều trong mọi tọa độ khi nhân với vector:

\[
(cI_n)x=cx
\]

Nếu \(c=1\), ta nhận được ma trận đơn vị. Nếu \(c=0\), ta nhận được ma trận không vuông cấp \(n\).

## 9. Ma trận tam giác trên và tam giác dưới

Ma trận tam giác là ma trận vuông có một nửa các phần tử ngoài đường chéo chính bằng 0.

### Ma trận tam giác trên

Ma trận \(U\) là tam giác trên nếu:

\[
u_{ij}=0\quad\text{khi }i>j
\]

Ví dụ:

\[
U=
\begin{bmatrix}
2&1&-3\\
0&4&5\\
0&0&7
\end{bmatrix}
\]

Mọi phần tử phía dưới đường chéo chính đều bằng 0.

### Ma trận tam giác dưới

Ma trận \(L\) là tam giác dưới nếu:

\[
l_{ij}=0\quad\text{khi }i<j
\]

Ví dụ:

\[
L=
\begin{bmatrix}
2&0&0\\
-1&4&0\\
3&5&7
\end{bmatrix}
\]

Mọi phần tử phía trên đường chéo chính đều bằng 0.

Ma trận tam giác xuất hiện trong khử Gauss, phân tích LU và giải hệ phương trình tuyến tính. Hệ tam giác có thể được giải lần lượt bằng thế tiến hoặc thế lùi.

## 10. Ma trận đối xứng

Ma trận vuông \(A\) được gọi là **đối xứng** nếu:

\[
\boxed{A^T=A}
\]

Trong đó \(A^T\) là ma trận chuyển vị. Điều kiện tương đương theo từng phần tử:

\[
a_{ij}=a_{ji}
\]

Ví dụ:

\[
A=
\begin{bmatrix}
1&2&-1\\
2&5&0\\
-1&0&3
\end{bmatrix}
\]

Ma trận này đối xứng vì các phần tử đối xứng qua đường chéo chính bằng nhau.

Ma trận đối xứng có nhiều tính chất hữu ích. Với ma trận đối xứng thực, mọi trị riêng đều là số thực và tồn tại cơ sở trực chuẩn gồm các vector riêng. Ma trận dạng này xuất hiện trong ma trận hiệp phương sai, đồ thị vô hướng và các bài toán tối ưu.

## 11. Ma trận phản đối xứng

Ma trận vuông \(A\) được gọi là phản đối xứng (skew-symmetric) nếu:

\[
\boxed{A^T=-A}
\]

Theo từng phần tử:

\[
a_{ij}=-a_{ji}
\]

Trên đường chéo chính, \(i=j\), ta có:

\[
a_{ii}=-a_{ii}\Rightarrow a_{ii}=0
\]

với ma trận trên trường số thực.

Ví dụ:

\[
K=
\begin{bmatrix}
0&2&-1\\
-2&0&4\\
1&-4&0
\end{bmatrix}
\]

Ma trận này phản đối xứng. Các phần tử ở hai vị trí đối xứng qua đường chéo chính đối nhau về dấu, còn đường chéo chính bằng 0.

Ma trận phản đối xứng thực xuất hiện trong biểu diễn phép quay vi phân, tích có hướng và một số mô hình của cơ học.

## 12. Chuyển vị của ma trận

Chuyển vị (transpose) của ma trận \(A\), ký hiệu \(A^T\), được tạo bằng cách đổi hàng thành cột và cột thành hàng.

Nếu:

\[
A\in\mathbb{R}^{m\times n}
\]

thì:

\[
\boxed{A^T\in\mathbb{R}^{n\times m}}
\]

và phần tử được xác định bởi:

\[
(A^T)_{ij}=a_{ji}
\]

Ví dụ:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}
\]

thì:

\[
A^T=
\begin{bmatrix}
1&4\\
2&5\\
3&6
\end{bmatrix}
\]

Kích thước đổi từ \(2\times3\) thành \(3\times2\).

Một số tính chất quan trọng:

\[
(A^T)^T=A
\]

\[
(A+B)^T=A^T+B^T
\]

với \(A,B\) cùng kích thước, và:

\[
(AB)^T=B^TA^T
\]

khi phép nhân \(AB\) xác định.

Thứ tự trong công thức chuyển vị của tích bị đảo ngược.

## 13. Vết của ma trận

Vết (trace) của ma trận vuông \(A\), ký hiệu \(\operatorname{tr}(A)\), là tổng các phần tử trên đường chéo chính:

\[
\boxed{
\operatorname{tr}(A)=\sum_{i=1}^{n}a_{ii}
}
\]

Ví dụ:

\[
A=
\begin{bmatrix}
2&1&0\\
4&-3&5\\
1&2&6
\end{bmatrix}
\]

thì:

\[
\operatorname{tr}(A)=2+(-3)+6=5
\]

Vết chỉ được định nghĩa cho ma trận vuông. Một số tính chất:

\[
\operatorname{tr}(A+B)
=\operatorname{tr}(A)+\operatorname{tr}(B)
\]

nếu \(A,B\) cùng cấp, và:

\[
\operatorname{tr}(A^T)=\operatorname{tr}(A)
\]

Nếu \(A\) và \(B\) có kích thước phù hợp để cả \(AB\) và \(BA\) là ma trận vuông, thì:

\[
\operatorname{tr}(AB)=\operatorname{tr}(BA)
\]

Vết được dùng trong đại số tuyến tính, thống kê và học máy, chẳng hạn trong biểu thức hàm mất mát hoặc tổng bình phương.

## 14. Ma trận thưa và ma trận đặc

### Ma trận thưa

Ma trận thưa (sparse matrix) là ma trận có phần lớn phần tử bằng 0.

Ví dụ:

\[
S=
\begin{bmatrix}
0&0&0&8\\
0&0&0&0\\
2&0&0&0\\
0&0&5&0
\end{bmatrix}
\]

Ma trận này có 16 phần tử nhưng chỉ 3 phần tử khác 0. Thay vì lưu tất cả phần tử, ta có thể lưu vị trí và giá trị của các phần tử khác 0.

Các định dạng thường dùng gồm:

- COO: lưu danh sách bộ ba (hàng, cột, giá trị).
- CSR: lưu các giá trị khác 0 theo từng hàng bằng mảng giá trị, chỉ số cột và con trỏ hàng.
- CSC: lưu tương tự CSR nhưng theo cột.

Ma trận thưa xuất hiện trong ma trận kề của đồ thị lớn, hệ phương trình từ lưới tính toán và mô hình học máy có nhiều đặc trưng bằng 0.

### Ma trận đặc

Ma trận đặc (dense matrix) có phần lớn phần tử khác 0. Ví dụ:

\[
D=
\begin{bmatrix}
1&2&3\\
4&5&6\\
7&8&9
\end{bmatrix}
\]

Với ma trận đặc, lưu trữ dạng mảng hai chiều hoặc vùng nhớ liên tục thường thuận tiện và hỗ trợ các thư viện đại số tuyến tính tối ưu.

Sự phân biệt thưa/đặc liên quan đến cách lưu trữ và thuật toán. Một ma trận có thể có kích thước lớn nhưng vẫn thưa; không nên chọn cấu trúc lưu trữ chỉ dựa vào số hàng và số cột.

## 15. Ma trận khối

Ma trận khối (block matrix) là ma trận được chia thành các nhóm con hình chữ nhật gọi là khối. Ví dụ:

\[
M=
\begin{bmatrix}
A&B\\
C&D
\end{bmatrix}
\]

Trong đó \(A,B,C,D\) là các ma trận con có kích thước phù hợp để ghép thành một ma trận lớn.

Ví dụ cụ thể:

\[
M=
\left[
\begin{array}{cc|c}
1&2&5\\
3&4&6\\ \hline
7&8&9
\end{array}
\right]
\]

Có thể xem \(M\) gồm khối \(A\) kích thước \(2\times2\), khối \(B\) kích thước \(2\times1\), khối \(C\) kích thước \(1\times2\) và khối \(D\) kích thước \(1\times1\).

Ma trận khối giúp tổ chức hệ phương trình nhiều nhóm biến, biểu diễn cấu trúc của mô hình và tối ưu phép tính trên các phần dữ liệu.

Khi cộng hoặc nhân ma trận khối, không chỉ kích thước tổng thể mà kích thước từng khối tương ứng cũng phải phù hợp.

## 16. Kiểm tra kích thước trong các phép toán

Kích thước không chỉ là thông tin mô tả. Nó quyết định phép toán nào có thể thực hiện.

### Cộng và trừ ma trận

Hai ma trận chỉ có thể cộng hoặc trừ trực tiếp khi cùng kích thước:

\[
A,B\in\mathbb{R}^{m\times n}
\]

Kết quả cũng có kích thước \(m\times n\), với:

\[
(A+B)_{ij}=a_{ij}+b_{ij}
\]

Ví dụ:

\[
\begin{bmatrix}
1&2\\
3&4
\end{bmatrix}
+
\begin{bmatrix}
5&6\\
7&8
\end{bmatrix}
=
\begin{bmatrix}
6&8\\
10&12
\end{bmatrix}
\]

Không thể cộng trực tiếp ma trận \(2\times3\) với ma trận \(3\times2\).

### Nhân ma trận

Nếu:

\[
A\in\mathbb{R}^{m\times n},\qquad
B\in\mathbb{R}^{n\times p}
\]

thì tích \(AB\) xác định và có kích thước:

\[
\boxed{AB\in\mathbb{R}^{m\times p}}
\]

Số cột của ma trận thứ nhất phải bằng số hàng của ma trận thứ hai.

Phần tử ở hàng \(i\), cột \(j\) của tích là:

\[
(AB)_{ij}=\sum_{k=1}^{n}a_{ik}b_{kj}
\]

Ví dụ:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}_{2\times3},
\qquad
B=
\begin{bmatrix}
1&0\\
0&1\\
1&1
\end{bmatrix}_{3\times2}
\]

Khi đó \(AB\) có kích thước \(2\times2\):

\[
AB=
\begin{bmatrix}
4&5\\
10&11
\end{bmatrix}
\]

Tích \(BA\) cũng xác định trong ví dụ này nhưng có kích thước \(3\times3\), và nói chung:

\[
AB\ne BA
\]

Nhân ma trận không có tính giao hoán.

### Nhân với vector cột

Nếu \(A\in\mathbb{R}^{m\times n}\) và \(x\in\mathbb{R}^{n\times1}\), thì:

\[
Ax\in\mathbb{R}^{m\times1}
\]

Kết quả là vector cột có \(m\) phần tử. Đây là phép toán trung tâm khi biểu diễn hệ phương trình tuyến tính.

## 17. Các loại ma trận và quan hệ bao hàm

Một ma trận có thể đồng thời thuộc nhiều loại. Ví dụ, ma trận đơn vị vừa là ma trận vuông, vừa là ma trận đường chéo, vừa là ma trận đối xứng.

Có thể ghi nhớ một số quan hệ:

- Mọi ma trận đơn vị đều là ma trận đường chéo.
- Mọi ma trận vô hướng đều là ma trận đường chéo.
- Mọi ma trận đường chéo thực đều đối xứng.
- Ma trận tam giác trên và tam giác dưới đều phải là ma trận vuông.
- Ma trận không cấp \(n\) vừa là ma trận tam giác trên vừa là tam giác dưới, đồng thời là ma trận đường chéo.
- Ma trận phản đối xứng thực có các phần tử đường chéo chính bằng 0.

Không phải mọi ma trận vuông đều đối xứng hoặc tam giác. Việc nhận diện loại ma trận phải dựa trên điều kiện phần tử cụ thể, không chỉ dựa vào hình dạng tổng quát.

## 18. Ứng dụng của ma trận trong khoa học máy tính

### Biểu diễn dữ liệu dạng bảng

Một tập dữ liệu có \(m\) bản ghi và \(n\) thuộc tính có thể được biểu diễn bằng ma trận \(m\times n\). Mỗi hàng tương ứng một bản ghi, mỗi cột tương ứng một thuộc tính.

### Đồ họa máy tính

Các phép quay, tịnh tiến (khi dùng tọa độ thuần nhất), co giãn và biến đổi tọa độ có thể được biểu diễn bằng phép nhân ma trận. Kích thước và cấu trúc ma trận quyết định cách ghép các phép biến đổi.

### Đồ thị và mạng

Ma trận kề \(A\) của đồ thị có \(n\) đỉnh là ma trận vuông \(n\times n\). Phần tử \(a_{ij}\) thể hiện có cạnh từ đỉnh \(i\) đến đỉnh \(j\) hay không, hoặc trọng số cạnh nếu là đồ thị có trọng số. Đồ thị thưa thường tạo ra ma trận kề thưa.

### Học máy

Dữ liệu huấn luyện thường được tổ chức thành ma trận đặc trưng. Trọng số của mô hình tuyến tính cũng có thể là ma trận hoặc vector. Các phép nhân ma trận cho phép xử lý nhiều mẫu cùng lúc.

### Giải hệ phương trình

Một hệ tuyến tính gồm \(m\) phương trình và \(n\) ẩn có thể viết dưới dạng:

\[
Ax=b
\]

Trong đó \(A\) là ma trận hệ số \(m\times n\), \(x\) là vector ẩn \(n\times1\), và \(b\) là vector vế phải \(m\times1\).

Cách viết này giúp tách cấu trúc hệ khỏi từng phương trình riêng lẻ và tạo nền tảng cho khử Gauss, phân tích ma trận và phương pháp số.

## 19. Những lỗi thường gặp

- **Đảo thứ tự kích thước:** \(m\times n\) luôn có \(m\) hàng và \(n\) cột.
- **Nhầm chỉ số hàng và cột:** \(a_{ij}\) là hàng \(i\), cột \(j\).
- **Coi vector hàng và vector cột là cùng kích thước:** \(1\times n\) khác \(n\times1\).
- **Cộng ma trận khác kích thước:** phép cộng trực tiếp yêu cầu hai ma trận cùng shape.
- **Nhân sai điều kiện:** \(AB\) yêu cầu số cột của \(A\) bằng số hàng của \(B\).
- **Cho rằng \(AB=BA\):** nhân ma trận nói chung không giao hoán; thậm chí một chiều có thể xác định còn chiều kia không xác định.
- **Nhầm ma trận đơn vị với ma trận không:** ma trận đơn vị có đường chéo chính bằng 1, ma trận không có mọi phần tử bằng 0.
- **Cho rằng ma trận đường chéo có thể là chữ nhật:** theo định nghĩa cơ bản, ma trận đường chéo là ma trận vuông.
- **Nhầm đối xứng với phản đối xứng:** đối xứng thỏa \(A^T=A\), phản đối xứng thỏa \(A^T=-A\).
- **Tính vết cho ma trận chữ nhật:** vết được định nghĩa cho ma trận vuông.
- **Giả định mọi ma trận lớn đều đặc:** ma trận thưa có thể có rất ít phần tử khác 0 và cần cách lưu trữ riêng.
- **Bỏ qua thứ tự khối:** ghép ma trận khối phải bảo đảm số hàng và cột của các khối tương thích.

## 20. Quy trình nhận diện và làm việc với ma trận

Khi gặp một ma trận mới, hãy thực hiện theo thứ tự:

1. **Đọc kích thước:** đếm số hàng trước, số cột sau.
2. **Xác định miền phần tử:** số thực, số phức hay kiểu phần tử khác.
3. **Kiểm tra dạng:** hàng, cột, chữ nhật hay vuông.
4. **Quan sát phần tử:** có phải ma trận không, đơn vị, đường chéo, tam giác, đối xứng hoặc phản đối xứng không?
5. **Tìm cấu trúc lưu trữ:** ma trận đặc hay thưa; có thể chia thành các khối không?
6. **Kiểm tra phép toán:** xác nhận kích thước trước khi cộng, trừ, chuyển vị hoặc nhân.
7. **Ghi rõ kích thước kết quả:** ví dụ \(A_{m\times n}B_{n\times p}\) tạo ra ma trận \(m\times p\).
8. **Kiểm tra bằng ví dụ nhỏ:** tính từng phần tử để phát hiện lỗi chỉ số hoặc thứ tự.

## 21. Tự kiểm tra

**Bài 1.** Ma trận có 4 hàng và 3 cột có kích thước gì, có bao nhiêu phần tử?

\[
4\times3,\qquad 4\cdot3=12\text{ phần tử}
\]

**Bài 2.** Với:

\[
A=
\begin{bmatrix}
2&5&1\\
0&-3&4
\end{bmatrix}
\]

Hãy xác định kích thước và \(a_{2,2}\).

Kích thước là \(2\times3\), và \(a_{2,2}=-3\).

**Bài 3.** Ma trận \(3\times5\) có thể cộng trực tiếp với ma trận \(5\times3\) không?

Không. Hai ma trận phải có cùng số hàng và cùng số cột.

**Bài 4.** Nếu \(A\) có kích thước \(4\times2\), \(B\) có kích thước \(2\times6\), tích \(AB\) có kích thước gì?

\[
AB\in\mathbb{R}^{4\times6}
\]

**Bài 5.** Ma trận nào sau đây là ma trận đơn vị cấp 2?

\[
\begin{bmatrix}1&0\\0&1\end{bmatrix}
\]

Đây là \(I_2\), vì các phần tử đường chéo chính bằng 1 và phần tử ngoài đường chéo bằng 0.

**Bài 6.** Ma trận:

\[
A=
\begin{bmatrix}
1&2\\
2&3
\end{bmatrix}
\]

có đối xứng không?

Có, vì \(A^T=A\).

**Bài 7.** Ma trận thực phản đối xứng có thể có phần tử đường chéo khác 0 không?

Không. Từ \(A^T=-A\), suy ra \(a_{ii}=-a_{ii}\), nên \(a_{ii}=0\).

**Bài 8.** Một ma trận kề của đồ thị có 10.000 đỉnh nhưng mỗi đỉnh chỉ nối với vài đỉnh khác. Nên cân nhắc kiểu lưu trữ nào?

Nên cân nhắc biểu diễn ma trận thưa hoặc danh sách kề, vì phần lớn phần tử của ma trận kề bằng 0.

Ma trận tổ chức dữ liệu theo hàng và cột; kích thước cho biết số hàng, số cột và quyết định tính tương thích của phép toán. Các dạng cơ bản như ma trận hàng, cột, vuông, không, đơn vị, đường chéo, tam giác, đối xứng và phản đối xứng giúp nhận ra cấu trúc của dữ liệu và mô hình. Khi đọc đúng chỉ số, kiểm tra đúng kích thước và chọn cách lưu trữ thích hợp, ta có nền tảng để học các phép biến đổi ma trận, định thức và giải hệ tuyến tính.
