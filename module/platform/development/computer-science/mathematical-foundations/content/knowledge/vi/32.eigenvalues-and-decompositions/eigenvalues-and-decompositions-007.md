# Phân rã QR và cơ sở trực chuẩn

Trong đại số tuyến tính, nhiều bài toán trở nên dễ xử lý hơn khi các vector cơ sở vuông góc với nhau và có độ dài bằng 1. Một hệ vector như vậy được gọi là **cơ sở trực chuẩn**. Phân rã QR là cách biểu diễn một ma trận thành tích của một ma trận có các cột trực chuẩn và một ma trận tam giác trên. Nhờ cấu trúc này, ta có thể xây dựng cơ sở cho không gian cột, chiếu vector lên không gian con, giải bài toán bình phương tối thiểu và tạo nền tảng cho các thuật toán tìm trị riêng.

Bài học thuộc chương **Trị riêng và phân rã** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Giải thích trực giao, trực chuẩn và cơ sở trực chuẩn trong không gian Euclid.
- Phát biểu dạng đầy đủ và dạng rút gọn của phân rã QR, đồng thời kiểm tra kích thước các ma trận.
- Dùng quy trình Gram–Schmidt để biến một hệ vector độc lập tuyến tính thành hệ trực chuẩn.
- Tính ma trận \(Q\) và \(R\) từ một ma trận nhỏ, rồi kiểm tra \(A=QR\) và \(Q^TQ=I\).
- Giải thích vai trò của Householder và phép quay Givens trong tính toán QR.
- Dùng QR để tính phép chiếu trực giao và giải bài toán bình phương tối thiểu.
- Nhận biết ảnh hưởng của phụ thuộc tuyến tính, điều kiện số và sai số làm tròn.
- Chọn dạng phân rã phù hợp với ma trận dày, ma trận thưa hoặc bài toán cập nhật.
- Liên hệ phân rã QR với thuật toán lặp QR dùng để tìm trị riêng.

## 1. Trực giao và trực chuẩn

Xét không gian vector thực \(\mathbb R^m\) với tích vô hướng chuẩn:

\[
\langle x,y\rangle=x^Ty=\sum_{i=1}^{m}x_i y_i.
\]

Hai vector \(x,y\) được gọi là **trực giao** nếu:

\[
x^Ty=0.
\]

Nếu một vector có độ dài Euclid bằng 1, vector đó là **vector đơn vị**:

\[
\|x\|_2=\sqrt{x^Tx}=1.
\]

Một tập vector vừa có độ dài bằng 1, vừa đôi một trực giao, được gọi là **hệ trực chuẩn**.

Với các vector \(q_1,\ldots,q_k\), điều kiện trực chuẩn là:

\[
q_i^Tq_j=
\begin{cases}
1,&i=j,\\
0,&i\ne j.
\end{cases}
\]

### 1.1. Ví dụ trong mặt phẳng

Hai vector:

\[
q_1=\begin{bmatrix}1\\0\end{bmatrix},
\qquad
q_2=\begin{bmatrix}0\\1\end{bmatrix}
\]

có tích vô hướng bằng 0 và đều có chuẩn bằng 1. Vì vậy chúng tạo thành một cơ sở trực chuẩn của \(\mathbb R^2\).

Một vector bất kỳ:

\[
x=\begin{bmatrix}3\\4\end{bmatrix}
\]

có thể viết:

\[
x=3q_1+4q_2.
\]

Các hệ số tọa độ thu được trực tiếp bằng tích vô hướng:

\[
q_1^Tx=3,\qquad q_2^Tx=4.
\]

Đây là một ưu điểm quan trọng của cơ sở trực chuẩn: việc tìm tọa độ và tính độ dài trở nên đơn giản.

### 1.2. Ma trận có các cột trực chuẩn

Đặt:

\[
Q=\begin{bmatrix}q_1&q_2&\cdots&q_n\end{bmatrix}
\in\mathbb R^{m\times n}.
\]

Các cột của \(Q\) trực chuẩn khi và chỉ khi:

\[
\boxed{Q^TQ=I_n.}
\]

Nếu \(m=n\), ma trận \(Q\) là ma trận trực giao. Khi đó:

\[
Q^{-1}=Q^T,\qquad QQ^T=Q^TQ=I.
\]

Nếu \(m>n\), \(Q\) chỉ có các cột trực chuẩn; nói chung \(QQ^T\ne I_m\). Khi ấy \(QQ^T\) là phép chiếu trực giao lên không gian sinh bởi các cột của \(Q\).

Không được nhầm \(Q^TQ=I_n\) với \(QQ^T=I_m\) trong trường hợp ma trận chữ nhật.

## 2. Phân rã QR là gì?

Cho ma trận thực:

\[
A\in\mathbb R^{m\times n}.
\]

Một phân rã QR biểu diễn \(A\) dưới dạng:

\[
\boxed{A=QR}
\]

trong đó:

- \(Q\) có các cột trực chuẩn.
- \(R\) có cấu trúc tam giác trên hoặc tam giác trên hình thang.

Với trường hợp thường gặp \(m\geq n\) và \(A\) có hạng cột đầy đủ \(n\), có hai dạng chính.

### 2.1. QR đầy đủ

Dạng đầy đủ có:

\[
Q\in\mathbb R^{m\times m},\qquad
R\in\mathbb R^{m\times n}.
\]

Ma trận \(Q\) là trực giao:

\[
Q^TQ=QQ^T=I_m.
\]

Ma trận \(R\) có dạng tam giác trên hình thang:

\[
R=
\begin{bmatrix}
r_{11}&r_{12}&\cdots&r_{1n}\\
0&r_{22}&\cdots&r_{2n}\\
\vdots&\ddots&\ddots&\vdots\\
0&\cdots&0&r_{nn}\\
0&\cdots&0&0\\
\vdots&&&\vdots\\
0&\cdots&0&0
\end{bmatrix}.
\]

Các cột đầu của \(Q\) tạo cơ sở trực chuẩn cho không gian cột của \(A\); các cột còn lại hoàn thiện chúng thành một cơ sở trực chuẩn của \(\mathbb R^m\).

### 2.2. QR rút gọn

Dạng rút gọn, còn gọi là economy QR hoặc thin QR, chỉ giữ \(n\) cột cần thiết:

\[
Q\in\mathbb R^{m\times n},\qquad
R\in\mathbb R^{n\times n}.
\]

Ta có:

\[
Q^TQ=I_n
\]

và:

\[
R=
\begin{bmatrix}
r_{11}&r_{12}&\cdots&r_{1n}\\
0&r_{22}&\cdots&r_{2n}\\
\vdots&\ddots&\ddots&\vdots\\
0&\cdots&0&r_{nn}
\end{bmatrix}.
\]

Vì \(A\) có hạng cột đầy đủ, các phần tử đường chéo của \(R\) khác 0. Khi đó \(R\) khả nghịch.

Trong phần lớn bài toán bình phương tối thiểu với ma trận cao và đủ hạng, QR rút gọn là dạng thuận tiện nhất.

### 2.3. Kích thước cần kiểm tra

| Ma trận | QR đầy đủ | QR rút gọn |
|---|---:|---:|
| \(A\) | \(m\times n\) | \(m\times n\) |
| \(Q\) | \(m\times m\) | \(m\times n\) |
| \(R\) | \(m\times n\) | \(n\times n\) |
| Điều kiện trực chuẩn | \(Q^TQ=I_m\) | \(Q^TQ=I_n\) |
| Tích | \(QR=A\) | \(QR=A\) |

Bảng này giả sử \(m\geq n\). Nếu ma trận rộng \(m<n\), ta vẫn có thể xây dựng QR với quy ước kích thước phù hợp, hoặc phân rã chuyển vị/LQ khi mục tiêu yêu cầu. Cần xác định dạng phân rã trước khi nhân ma trận.

### 2.4. Vì sao gọi là QR?

Tên gọi xuất phát từ hai nhân tử:

- \(Q\): ma trận trực giao (orthogonal).
- \(R\): ma trận tam giác trên (upper triangular).

Phân rã này tách phần hình học trực giao khỏi phần hệ số tam giác, nhờ vậy nhiều phép tính có thể được thực hiện bằng phép chiếu và giải hệ tam giác.

## 3. Liên hệ với cơ sở trực chuẩn của không gian cột

Giả sử các cột của \(A\) độc lập tuyến tính:

\[
A=\begin{bmatrix}a_1&a_2&\cdots&a_n\end{bmatrix}.
\]

Không gian cột:

\[
\operatorname{Col}(A)
=\operatorname{span}\{a_1,\ldots,a_n\}
\]

có số chiều \(n\).

Nếu phân rã QR rút gọn:

\[
A=QR,
\]

thì \(R\) khả nghịch và:

\[
\operatorname{Col}(A)=\operatorname{Col}(Q).
\]

Do các cột của \(Q\) trực chuẩn, chúng tạo thành một cơ sở trực chuẩn của \(\operatorname{Col}(A)\).

### 3.1. Chứng minh hai không gian cột bằng nhau

Từ \(A=QR\), mọi cột của \(A\) là tổ hợp tuyến tính các cột của \(Q\). Vì vậy:

\[
\operatorname{Col}(A)\subseteq\operatorname{Col}(Q).
\]

Mặt khác, \(R\) khả nghịch nên:

\[
Q=AR^{-1}.
\]

Mỗi cột của \(Q\) là tổ hợp tuyến tính các cột của \(A\), suy ra:

\[
\operatorname{Col}(Q)\subseteq\operatorname{Col}(A).
\]

Hai chiều bao hàm cho:

\[
\boxed{\operatorname{Col}(A)=\operatorname{Col}(Q).}
\]

Đây là lý do có thể dùng \(Q\) làm cơ sở trực chuẩn cho không gian cột ban đầu.

## 4. Quy trình Gram–Schmidt

**Gram–Schmidt** biến một hệ vector độc lập tuyến tính thành một hệ trực chuẩn sinh cùng không gian.

Cho các cột độc lập tuyến tính \(a_1,\ldots,a_n\). Ta xây dựng lần lượt:

\[
u_1=a_1,\qquad q_1=\frac{u_1}{\|u_1\|_2}.
\]

Với cột thứ \(j\), loại bỏ thành phần nằm trong không gian đã sinh bởi các vector trực chuẩn trước đó:

\[
u_j=a_j-\sum_{i=1}^{j-1}(q_i^Ta_j)q_i.
\]

Sau đó chuẩn hóa:

\[
q_j=\frac{u_j}{\|u_j\|_2}.
\]

Các hệ số chiếu được đặt vào \(R\):

\[
r_{ij}=q_i^Ta_j\quad(i<j),
\qquad
r_{jj}=\|u_j\|_2.
\]

Với \(i>j\), đặt \(r_{ij}=0\).

Khi hoàn tất:

\[
Q=[q_1,\ldots,q_n],\qquad
R=(r_{ij})
\]

và:

\[
A=QR.
\]

### 4.1. Tại sao phép trừ loại bỏ thành phần chiếu?

Với một vector đơn vị \(q\), hình chiếu của \(a\) lên đường thẳng sinh bởi \(q\) là:

\[
\operatorname{proj}_{q}(a)=(q^Ta)q.
\]

Phần còn lại:

\[
a-(q^Ta)q
\]

trực giao với \(q\), vì:

\[
q^T(a-(q^Ta)q)
=q^Ta-(q^Ta)(q^Tq)=0.
\]

Gram–Schmidt lặp phép loại bỏ này đối với toàn bộ các hướng đã xây dựng, nên vector mới trực giao với tất cả vector trước đó.

### 4.2. Chứng minh tính trực giao theo quy nạp

Giả sử \(q_1,\ldots,q_{j-1}\) đã trực chuẩn. Theo công thức:

\[
u_j=a_j-\sum_{i=1}^{j-1}(q_i^Ta_j)q_i.
\]

Với một \(k<j\):

\[
\begin{aligned}
q_k^Tu_j
&=q_k^Ta_j-\sum_{i=1}^{j-1}(q_i^Ta_j)q_k^Tq_i\\
&=q_k^Ta_j-(q_k^Ta_j)\\
&=0.
\end{aligned}
\]

Vậy \(u_j\) trực giao với mọi \(q_k\) trước đó. Chuẩn hóa \(u_j\) không làm thay đổi tính trực giao. Theo quy nạp, toàn bộ \(q_1,\ldots,q_n\) là hệ trực chuẩn.

### 4.3. Dạng cổ điển và dạng sửa đổi

Dạng cổ điển (Classical Gram–Schmidt, CGS) tính các hệ số chiếu từ vector ban đầu \(a_j\), sau đó trừ tổng các hình chiếu:

\[
u_j=a_j-\sum_{i<j}(q_i^Ta_j)q_i.
\]

Dạng sửa đổi (Modified Gram–Schmidt, MGS) lần lượt cập nhật vector còn lại sau từng phép chiếu:

\[
v\leftarrow a_j,
\]

\[
r_{ij}=q_i^Tv,\qquad
v\leftarrow v-r_{ij}q_i
\]

với \(i=1,\ldots,j-1\), rồi chuẩn hóa \(v\).

Trong số học chính xác, hai cách cho cùng kết quả toán học. Trong số học dấu phẩy động, MGS thường giữ tính trực giao tốt hơn CGS, đặc biệt khi các cột gần phụ thuộc tuyến tính. Với ma trận điều kiện xấu, có thể cần trực giao hóa lại (reorthogonalization) hoặc dùng Householder QR.

## 5. Ví dụ tính QR bằng Gram–Schmidt

Xét:

\[
A=
\begin{bmatrix}
1&1\\
1&0\\
0&1
\end{bmatrix}
=
\begin{bmatrix}
a_1&a_2
\end{bmatrix}.
\]

Hai cột độc lập tuyến tính.

### 5.1. Tìm vector trực chuẩn thứ nhất

Ta có:

\[
a_1=\begin{bmatrix}1\\1\\0\end{bmatrix},
\qquad
\|a_1\|_2=\sqrt2.
\]

Do đó:

\[
q_1=\frac{a_1}{\sqrt2}
=
\frac1{\sqrt2}
\begin{bmatrix}1\\1\\0\end{bmatrix}.
\]

Hệ số đầu tiên:

\[
r_{11}=\sqrt2.
\]

### 5.2. Loại bỏ hình chiếu của cột thứ hai

Cột thứ hai:

\[
a_2=\begin{bmatrix}1\\0\\1\end{bmatrix}.
\]

Hệ số chiếu:

\[
r_{12}=q_1^Ta_2=\frac1{\sqrt2}.
\]

Vector trực giao với \(q_1\):

\[
\begin{aligned}
u_2
&=a_2-r_{12}q_1\\
&=
\begin{bmatrix}1\\0\\1\end{bmatrix}
-\frac12
\begin{bmatrix}1\\1\\0\end{bmatrix}\\
&=
\begin{bmatrix}1/2\\-1/2\\1\end{bmatrix}.
\end{aligned}
\]

Chuẩn của nó:

\[
\|u_2\|_2
=\sqrt{\frac14+\frac14+1}
=\frac{\sqrt6}{2}.
\]

Suy ra:

\[
q_2=\frac{u_2}{\|u_2\|_2}
=\frac1{\sqrt6}
\begin{bmatrix}1\\-1\\2\end{bmatrix}
\]

và:

\[
r_{22}=\frac{\sqrt6}{2}.
\]

### 5.3. Viết hai ma trận Q và R

Ta thu được:

\[
\boxed{
Q=
\begin{bmatrix}
1/\sqrt2&1/\sqrt6\\
1/\sqrt2&-1/\sqrt6\\
0&2/\sqrt6
\end{bmatrix}
}
\]

và:

\[
\boxed{
R=
\begin{bmatrix}
\sqrt2&1/\sqrt2\\
0&\sqrt6/2
\end{bmatrix}.
}
\]

### 5.4. Kiểm tra trực chuẩn

Chuẩn của hai cột:

\[
q_1^Tq_1=1,\qquad q_2^Tq_2=1.
\]

Tích vô hướng:

\[
q_1^Tq_2
=\frac{1-1+0}{\sqrt{12}}=0.
\]

Do đó:

\[
Q^TQ=
\begin{bmatrix}1&0\\0&1\end{bmatrix}.
\]

### 5.5. Kiểm tra tích QR

Nhân hai ma trận:

\[
QR=
\begin{bmatrix}
1&1\\
1&0\\
0&1
\end{bmatrix}
=A.
\]

Ta đã kiểm tra đủ hai điều kiện cốt lõi: \(Q\) có cột trực chuẩn và \(QR=A\).

## 6. Từ cơ sở trực chuẩn đến tọa độ và phép chiếu

Giả sử các cột của \(Q\in\mathbb R^{m\times n}\) tạo thành một cơ sở trực chuẩn của không gian con \(S\subseteq\mathbb R^m\).

Nếu \(x\in S\), tồn tại duy nhất vector tọa độ \(c\in\mathbb R^n\) sao cho:

\[
x=Qc.
\]

Nhân bên trái với \(Q^T\):

\[
Q^Tx=Q^TQc=Ic=c.
\]

Vậy:

\[
\boxed{c=Q^Tx.}
\]

### 6.1. Chiếu một vector bất kỳ lên không gian con

Nếu \(x\) không nhất thiết thuộc \(S\), vector gần \(x\) nhất trong \(S\) theo chuẩn Euclid là:

\[
\boxed{\hat x=QQ^Tx.}
\]

Ma trận:

\[
\boxed{P=QQ^T}
\]

là ma trận chiếu trực giao lên \(S\).

Các tính chất:

\[
P^T=P,\qquad P^2=P.
\]

Tính đối xứng thể hiện phép chiếu trực giao; tính lũy đẳng cho biết chiếu một lần nữa không làm thay đổi kết quả.

### 6.2. Phần dư trực giao

Đặt:

\[
r=x-\hat x=(I-QQ^T)x.
\]

Vì:

\[
Q^Tr=Q^Tx-Q^TQQ^Tx=0,
\]

phần dư \(r\) trực giao với mọi cột của \(Q\), tức trực giao với toàn bộ không gian \(S\).

Đây là đặc trưng của phép chiếu trực giao: vector gốc được tách thành thành phần nằm trong không gian con và thành phần vuông góc với không gian con.

## 7. QR và bài toán bình phương tối thiểu

Một hệ tuyến tính \(Ax=b\) có thể không có nghiệm chính xác nếu \(b\) không nằm trong không gian cột của \(A\). Khi đó ta tìm \(x\) làm nhỏ nhất sai số:

\[
\boxed{
\min_x\|Ax-b\|_2.
}
\]

Đây là bài toán **bình phương tối thiểu** (least squares).

Giả sử \(m\geq n\), \(A\) có hạng cột đầy đủ và có QR rút gọn:

\[
A=QR.
\]

Ta có:

\[
\|Ax-b\|_2=\|QRx-b\|_2.
\]

Phân tích \(b\) thành hai thành phần trực giao:

\[
b=QQ^Tb+(I-QQ^T)b.
\]

Do \(Q\) có cột trực chuẩn:

\[
\|QRx-b\|_2^2
=
\|Rx-Q^Tb\|_2^2
+
\|(I-QQ^T)b\|_2^2.
\]

Số hạng thứ hai không phụ thuộc \(x\). Vì vậy, giá trị nhỏ nhất đạt được khi:

\[
Rx=Q^Tb.
\]

Do \(R\) tam giác trên và khả nghịch, ta giải hệ bằng thế lùi:

\[
\boxed{x_{\mathrm{LS}}=R^{-1}Q^Tb.}
\]

Trong triển khai số, không nên tính nghịch đảo \(R^{-1}\) tường minh; hãy giải hệ tam giác \(Rx=Q^Tb\).

### 7.1. Điều kiện tối ưu và phương trình chuẩn

Nghiệm bình phương tối thiểu thỏa:

\[
A^T(Ax-b)=0.
\]

Đây là điều kiện phần dư trực giao với không gian cột của \(A\), còn gọi là phương trình chuẩn:

\[
A^TAx=A^Tb.
\]

Nếu \(A=QR\), thì:

\[
A^TA=R^TQ^TQR=R^TR
\]

và:

\[
A^Tb=R^TQ^Tb.
\]

Thế vào phương trình chuẩn:

\[
R^TRx=R^TQ^Tb.
\]

Vì \(R\) khả nghịch, ta thu được:

\[
Rx=Q^Tb.
\]

QR vì thế giải bài toán bình phương tối thiểu mà không cần hình thành \(A^TA\).

### 7.2. Vì sao thường tránh phương trình chuẩn trực tiếp?

Số điều kiện theo chuẩn 2 của \(A^TA\) bằng bình phương số điều kiện của \(A\), khi \(A\) có hạng cột đầy đủ:

\[
\kappa_2(A^TA)=\kappa_2(A)^2.
\]

Điều này có thể khuếch đại vấn đề số khi \(A\) đã gần suy biến. QR bằng Householder thường ổn định số hơn cách giải phương trình chuẩn trực tiếp.

## 8. Ví dụ bình phương tối thiểu bằng QR

Dùng ma trận:

\[
A=
\begin{bmatrix}
1&1\\
1&0\\
0&1
\end{bmatrix}
\]

và vector:

\[
b=\begin{bmatrix}1\\2\\0\end{bmatrix}.
\]

Từ ví dụ Gram–Schmidt:

\[
Q=
\begin{bmatrix}
1/\sqrt2&1/\sqrt6\\
1/\sqrt2&-1/\sqrt6\\
0&2/\sqrt6
\end{bmatrix},
\qquad
R=
\begin{bmatrix}
\sqrt2&1/\sqrt2\\
0&\sqrt6/2
\end{bmatrix}.
\]

Tính:

\[
Q^Tb=
\begin{bmatrix}
3/\sqrt2\\
-1/\sqrt6
\end{bmatrix}.
\]

Giải hệ tam giác:

\[
\begin{bmatrix}
\sqrt2&1/\sqrt2\\
0&\sqrt6/2
\end{bmatrix}
\begin{bmatrix}x_1\\x_2\end{bmatrix}
=
\begin{bmatrix}3/\sqrt2\\-1/\sqrt6\end{bmatrix}.
\]

Từ hàng thứ hai:

\[
\frac{\sqrt6}{2}x_2=-\frac1{\sqrt6}
\quad\Longrightarrow\quad
x_2=-\frac13.
\]

Thế vào hàng thứ nhất:

\[
\sqrt2x_1-\frac1{3\sqrt2}=\frac3{\sqrt2}
\quad\Longrightarrow\quad
x_1=\frac53.
\]

Nghiệm là:

\[
\boxed{
x_{\mathrm{LS}}=
\begin{bmatrix}5/3\\-1/3\end{bmatrix}.
}
\]

Ta có:

\[
Ax_{\mathrm{LS}}
=
\begin{bmatrix}4/3\\5/3\\-1/3\end{bmatrix}
\]

và phần dư:

\[
r=b-Ax_{\mathrm{LS}}
=
\begin{bmatrix}-1/3\\1/3\\1/3\end{bmatrix}.
\]

Kiểm tra trực giao:

\[
A^Tr=
\begin{bmatrix}
-1/3+1/3\\
-1/3+1/3
\end{bmatrix}
=
\begin{bmatrix}0\\0\end{bmatrix}.
\]

Chuẩn phần dư:

\[
\|r\|_2=\frac1{\sqrt3}.
\]

Phần dư trực giao với mọi cột của \(A\), nên nghiệm đã tìm là nghiệm bình phương tối thiểu.

## 9. Các phương pháp tính QR

Gram–Schmidt giúp hiểu bản chất phân rã, nhưng các thuật toán số thường dùng phép biến đổi trực giao để tạo ma trận tam giác trên.

Ba phương pháp phổ biến:

1. Gram–Schmidt: trực tiếp xây dựng các vector trực chuẩn.
2. Householder: dùng phép phản xạ trực giao để triệt tiêu các phần tử dưới đường chéo.
3. Givens: dùng phép quay trong từng mặt phẳng tọa độ để triệt tiêu từng phần tử.

### 9.1. Phản xạ Householder

Một ma trận Householder có dạng:

\[
H=I-2\frac{vv^T}{v^Tv}
\]

với \(v\ne0\).

Ma trận này đối xứng và trực giao:

\[
H^T=H,\qquad H^TH=I.
\]

Nó phản xạ vector qua một siêu phẳng đi qua gốc tọa độ. Ta chọn \(v\) sao cho khi nhân vào một cột, các phần tử bên dưới phần tử đầu được đưa về 0.

Với vector \(x\), chọn:

\[
\alpha=-\operatorname{sign}(x_1)\|x\|_2,
\]

\[
v=x-\alpha e_1.
\]

Khi đó phép phản xạ thích hợp biến \(x\) thành vector chỉ có thành phần đầu khác 0, với dấu được chọn để tránh triệt tiêu số do phép trừ hai đại lượng gần bằng nhau. Trong cài đặt, thường dùng dạng \(H=I-\tau vv^T\) và chuẩn hóa vector theo cách ổn định.

Áp dụng liên tiếp các phản xạ vào ma trận \(A\), ta triệt tiêu từng phần tử dưới đường chéo để nhận được \(R\). Vì tích các ma trận trực giao vẫn trực giao, ta có:

\[
A=QR.
\]

**Ưu điểm:** Householder QR có độ ổn định số tốt và là lựa chọn tiêu chuẩn cho ma trận dày trong nhiều thư viện đại số tuyến tính.

### 9.2. Phép quay Givens

Phép quay Givens tác động lên hai tọa độ \(i,j\), dùng ma trận con:

\[
G_{ij}=
\begin{bmatrix}
c&s\\
-s&c
\end{bmatrix},
\qquad c^2+s^2=1.
\]

Với hai giá trị \(a,b\), chọn:

\[
r=\sqrt{a^2+b^2},\qquad
c=\frac ar,\qquad s=\frac br
\]

khi \(r\ne0\). Khi nhân:

\[
\begin{bmatrix}
c&s\\
-s&c
\end{bmatrix}
\begin{bmatrix}a\\b\end{bmatrix}
=
\begin{bmatrix}r\\0\end{bmatrix}.
\]

Như vậy một phép quay triệt tiêu một phần tử được chọn mà không làm thay đổi chuẩn Euclid.

**Ưu điểm:** Givens hữu ích khi ma trận thưa, khi chỉ cần cập nhật một vài hàng/cột, hoặc khi xử lý dữ liệu đến tuần tự. Nó có thể tránh làm mất cấu trúc thưa nếu chọn thứ tự quay phù hợp.

### 9.3. So sánh các phương pháp

| Phương pháp | Cách tạo trực giao | Điểm mạnh | Lưu ý |
|---|---|---|---|
| Gram–Schmidt cổ điển | Trừ hình chiếu rồi chuẩn hóa | Dễ hiểu, dễ trình bày | Có thể mất trực giao khi cột gần phụ thuộc |
| Gram–Schmidt sửa đổi | Cập nhật lần lượt vector còn lại | Thường ổn định hơn dạng cổ điển | Có thể cần trực giao hóa lại |
| Householder | Phản xạ qua siêu phẳng | Ổn định, hiệu quả cho ma trận dày | Thường lưu các reflector thay vì lưu toàn bộ \(Q\) |
| Givens | Quay từng cặp tọa độ | Phù hợp ma trận thưa và cập nhật cục bộ | Cần nhiều phép quay nếu ma trận dày |

## 10. Hạng ma trận và QR có pivot

Gram–Schmidt chuẩn giả định các cột độc lập tuyến tính. Nếu một cột nằm trong không gian sinh bởi các cột trước, vector sau khi loại bỏ hình chiếu sẽ bằng 0 trong số học chính xác. Khi ấy không thể chia cho chuẩn bằng 0 để tạo vector đơn vị mới.

Trong số học dấu phẩy động, một vector rất nhỏ thay vì bằng 0 có thể xuất hiện. Chuẩn hóa vector đó sẽ khuếch đại nhiễu.

### 10.1. QR có hoán vị cột

Một cách xử lý là sắp xếp cột theo mức độc lập tương đối và dùng ma trận hoán vị \(P\):

\[
\boxed{AP=QR.}
\]

Đây là phân rã QR có pivot cột (column-pivoted QR).

Các cột được chọn lần lượt để phần dư sau phép chiếu có độ lớn lớn nhất hoặc lớn theo một tiêu chí pivot. Cách này giúp phát hiện hạng số và hạn chế chọn một cột gần phụ thuộc quá sớm.

### 10.2. Nhận biết hạng từ R

Nếu \(A\) có hạng cột đầy đủ, các phần tử đường chéo của \(R\) khác 0 trong số học chính xác.

Nếu một số phần tử đường chéo rất nhỏ so với thang đo của ma trận, đó có thể là dấu hiệu cột gần phụ thuộc tuyến tính. Tuy nhiên, quyết định hạng số cần ngưỡng phụ thuộc độ chính xác máy, chuẩn ma trận và mục đích ứng dụng.

Không nên dùng phép so sánh bằng 0 tuyệt đối cho số thực dấu phẩy động.

### 10.3. QR và SVD khi ma trận gần suy biến

QR có pivot hữu ích cho ước lượng hạng và giải bài toán bình phương tối thiểu. Khi cần phân tích chính xác hơn các hướng gần suy biến hoặc giá trị kỳ dị rất nhỏ, phân rã giá trị kỳ dị (SVD) thường cung cấp thông tin đáng tin cậy hơn, dù chi phí tính toán có thể cao hơn.

## 11. QR trong số học dấu phẩy động

Máy tính biểu diễn số thực bằng độ chính xác hữu hạn. Các phép cộng, nhân và chia có thể tạo sai số làm tròn. Một thuật toán QR tốt cần kiểm soát sự tích lũy sai số đó.

### 11.1. Mất tính trực giao

Trong Gram–Schmidt, nếu hai cột gần song song, phép trừ hình chiếu có thể làm mất nhiều chữ số có nghĩa. Các vector \(q_i\) tính được có thể không còn trực giao tốt:

\[
Q^TQ\not\approx I.
\]

Một cách đo sai số trực giao là:

\[
\|I-Q^TQ\|_2
\]

hoặc dùng chuẩn Frobenius để kiểm tra thực nghiệm.

### 11.2. Ổn định lùi

Một thuật toán được gọi là ổn định lùi nếu kết quả tính được là nghiệm chính xác của một bài toán hơi nhiễu so với bài toán ban đầu.

Householder QR có tính ổn định lùi tốt trong điều kiện thông thường. Điều này không có nghĩa kết quả luôn chính xác tuyệt đối; nếu ma trận có điều kiện số rất xấu, bài toán gốc vẫn nhạy với nhiễu đầu vào.

### 11.3. Trực giao hóa lại

Với Gram–Schmidt, có thể thực hiện thêm một lượt loại bỏ các thành phần chiếu còn sót:

1. Tính phần dư sau lượt đầu.
2. Chiếu phần dư lên các vector đã xây dựng.
3. Trừ các thành phần còn sót.
4. Chuẩn hóa lại.

Cách này cải thiện tính trực giao trong nhiều trường hợp, nhưng không thay thế việc chọn thuật toán phù hợp với điều kiện ma trận.

## 12. Liên hệ phân rã QR với trị riêng

Phân rã QR không chỉ tạo cơ sở trực chuẩn. Nó còn là nền tảng của **thuật toán lặp QR** để xấp xỉ trị riêng của ma trận.

Bắt đầu với ma trận vuông \(A_0=A\). Ở bước \(k\), phân rã:

\[
A_k=Q_kR_k.
\]

Sau đó đặt:

\[
A_{k+1}=R_kQ_k.
\]

Vì \(Q_k\) trực giao:

\[
A_{k+1}
=Q_k^TA_kQ_k.
\]

Hai ma trận liên hệ bởi phép biến đổi đồng dạng nên có cùng đa thức đặc trưng và cùng trị riêng. Lặp lại quy trình, các ma trận thường tiến gần dạng tam giác trên (hoặc dạng Schur trong trường hợp thực tổng quát), từ đó có thể đọc gần đúng trị riêng trên đường chéo hoặc các khối đường chéo.

Trong thực tế, thuật toán QR cho trị riêng thường cần các bước giảm về dạng Hessenberg, dịch chuyển (shifts) và kỹ thuật tăng tốc. Bài học này tập trung vào phân rã QR cơ bản và cơ sở trực chuẩn; thuật toán trị riêng đầy đủ cần thêm các kỹ thuật số chuyên biệt.

## 13. Cài đặt và sử dụng QR

### 13.1. Mã giả Gram–Schmidt sửa đổi

~~~text
modified_gram_schmidt(A):
    m, n = shape(A)
    Q = zero_matrix(m, n)
    R = zero_matrix(n, n)

    for j = 1 to n:
        v = A[:, j]

        for i = 1 to j - 1:
            R[i, j] = dot(Q[:, i], v)
            v = v - R[i, j] * Q[:, i]

        R[j, j] = norm(v)

        if R[j, j] is numerically zero:
            report rank deficiency

        Q[:, j] = v / R[j, j]

    return Q, R
~~~

Mã giả dùng chỉ số bắt đầu từ 1 để dễ đối chiếu công thức. Trong chương trình thực tế, cần chọn ngưỡng kiểm tra gần 0 theo thang đo của ma trận.

### 13.2. Cài đặt Python với NumPy

~~~python
import numpy as np

A = np.array([
    [1.0, 1.0],
    [1.0, 0.0],
    [0.0, 1.0],
])

Q, R = np.linalg.qr(A, mode="reduced")

print("Q =")
print(Q)

print("R =")
print(R)

print("QR close to A:", np.allclose(Q @ R, A))
print("Q^T Q close to I:",
      np.allclose(Q.T @ Q, np.eye(A.shape[1])))
~~~

NumPy thường dùng thuật toán Householder cho QR. Dấu của các cột \(Q\) và các hàng tương ứng của \(R\) có thể khác ví dụ Gram–Schmidt, nhưng tích \(QR\) vẫn bằng \(A\), và các cột của \(Q\) vẫn trực chuẩn.

### 13.3. Giải bình phương tối thiểu bằng QR

~~~python
import numpy as np

A = np.array([
    [1.0, 1.0],
    [1.0, 0.0],
    [0.0, 1.0],
])
b = np.array([1.0, 2.0, 0.0])

Q, R = np.linalg.qr(A, mode="reduced")
c = Q.T @ b
x = np.linalg.solve(R, c)

residual = b - A @ x

print("x =", x)
print("residual =", residual)
print("residual norm =", np.linalg.norm(residual))
print("orthogonality check =", A.T @ residual)
~~~

Kết quả gần đúng:

- \(x_1=5/3\).
- \(x_2=-1/3\).
- Chuẩn phần dư \(1/\sqrt3\).
- \(A^T(b-Ax)\) gần vector 0 trong sai số làm tròn.

### 13.4. Kiểm tra kết quả trong thực hành

Sau khi tính QR, nên kiểm tra hai đại lượng:

\[
\varepsilon_{\mathrm{factor}}
=
\frac{\|A-QR\|_F}{\|A\|_F}
\]

và:

\[
\varepsilon_{\mathrm{orth}}
=
\|I-Q^TQ\|_F.
\]

Sai số nhỏ cho thấy phép phân rã tái tạo ma trận tốt và các cột \(Q\) gần trực chuẩn. Với ma trận có điều kiện số xấu, cần diễn giải các sai số cùng với độ chính xác máy và thang đo của dữ liệu.

## 14. Các trường hợp và lựa chọn triển khai

| Tình huống | Cách tiếp cận phù hợp |
|---|---|
| Học nguyên lý, ma trận nhỏ | Gram–Schmidt |
| Ma trận dày, cần độ ổn định tốt | Householder QR |
| Ma trận thưa, cần triệt tiêu phần tử cục bộ | Givens hoặc QR thưa |
| Ma trận gần phụ thuộc tuyến tính | QR có pivot, cân nhắc SVD |
| Giải bình phương tối thiểu cao và đủ hạng | QR rút gọn |
| Cần hoàn thiện cơ sở của toàn không gian | QR đầy đủ |
| Cập nhật ma trận khi thêm hàng hoặc cột | Givens/Householder cập nhật |

Không có một dạng QR tối ưu cho mọi bài toán. Việc chọn phương pháp phụ thuộc kích thước, cấu trúc thưa, hạng, điều kiện số, số lần cập nhật và yêu cầu độ chính xác.

## 15. Quy trình giải bài toán QR

Khi được yêu cầu tìm phân rã QR hoặc cơ sở trực chuẩn, có thể làm theo các bước:

1. **Xác định kích thước.** Ghi rõ \(m,n\) và chọn QR đầy đủ hay rút gọn.
2. **Kiểm tra hạng cột.** Xác định các cột có độc lập tuyến tính hay không.
3. **Chọn thuật toán.** Dùng Gram–Schmidt để tính tay; ưu tiên Householder cho ma trận dày trong tính toán số.
4. **Tạo \(Q\).** Xây dựng các vector trực chuẩn hoặc tích các phép biến đổi trực giao.
5. **Tạo \(R\).** Tính hệ số chiếu \(r_{ij}=q_i^Ta_j\) hoặc thu được từ các phép biến đổi.
6. **Kiểm tra trực chuẩn.** Xác nhận \(Q^TQ\approx I\).
7. **Kiểm tra tái tạo.** Xác nhận \(QR\approx A\).
8. **Dùng cấu trúc.** Nếu cần chiếu, dùng \(QQ^T\); nếu cần bình phương tối thiểu, giải \(Rx=Q^Tb\).
9. **Đánh giá số học.** Kiểm tra sai số, hạng số và điều kiện của ma trận.

## 16. Những lỗi thường gặp

**Nhầm trực giao với trực chuẩn.** Trực giao chỉ yêu cầu tích vô hướng bằng 0; trực chuẩn còn yêu cầu mỗi vector có chuẩn bằng 1.

**Cho rằng mọi ma trận Q chữ nhật đều thỏa \(QQ^T=I\).** Với \(Q\in\mathbb R^{m\times n}\), \(m>n\), điều kiện đúng là \(Q^TQ=I_n\). Tích \(QQ^T\) là ma trận chiếu, không phải ma trận đơn vị.

**Nhầm kích thước của QR đầy đủ và QR rút gọn.** Phải ghi rõ kích thước \(Q,R\) trước khi nhân hoặc sử dụng kết quả.

**Bỏ qua giả định độc lập tuyến tính trong Gram–Schmidt.** Nếu vector sau khi trừ hình chiếu có chuẩn bằng 0, không thể chuẩn hóa nó thành vector đơn vị.

**Chuẩn hóa trước khi loại bỏ các thành phần chiếu.** Làm sai thứ tự có thể khiến vector mới không trực giao với các vector trước đó.

**Nhầm hệ số chiếu.** Khi \(q_i\) là vector đơn vị, hệ số là \(q_i^Ta_j\). Nếu vector chưa chuẩn hóa, công thức chiếu cần chia cho bình phương chuẩn.

**Cho rằng QR là duy nhất mà không quy ước dấu.** Có thể đổi dấu một cột của \(Q\) và hàng tương ứng của \(R\) mà tích \(QR\) không đổi. Quy ước đường chéo \(R\) dương giúp cố định phân rã khi ma trận có hạng cột đầy đủ.

**Dùng Gram–Schmidt cổ điển cho ma trận điều kiện xấu mà không kiểm tra.** Sai số làm tròn có thể làm mất tính trực giao. Cân nhắc MGS có trực giao hóa lại hoặc Householder.

**Tính nghịch đảo của R để giải hệ.** Hãy giải hệ tam giác bằng thế lùi để giảm chi phí và sai số số học.

**Dùng phương trình chuẩn mà không xét điều kiện số.** Ma trận \(A^TA\) có thể có số điều kiện bình phương so với \(A\), khiến bài toán nhạy hơn.

**Cho rằng \(R\) luôn có đường chéo dương trong mọi thư viện.** Dấu có thể khác nhau theo quy ước triển khai; điều quan trọng là \(A=QR\) và \(Q\) trực chuẩn.

**Dùng QR chuẩn cho ma trận thiếu hạng mà không xử lý pivot.** Cần kiểm tra hạng, dùng QR có pivot hoặc cân nhắc SVD.

**Nhầm phần dư bình phương tối thiểu với sai số bằng 0.** Khi \(b\notin\operatorname{Col}(A)\), phần dư tối ưu thường khác 0 nhưng phải trực giao với không gian cột.

## 17. Bài tập tự kiểm tra

**Bài 1 — Trực chuẩn.** Cho \(q_1=(1,0,0)^T\), \(q_2=(0,1,0)^T\). Kiểm tra hai vector có trực chuẩn hay không.

**Bài 2 — Kiểm tra ma trận Q.** Cho:

\[
Q=\frac1{\sqrt2}
\begin{bmatrix}
1&1\\
1&-1
\end{bmatrix}.
\]

Tính \(Q^TQ\) và kết luận.

**Bài 3 — Một bước Gram–Schmidt.** Cho \(a_1=(1,1,0)^T\), \(a_2=(1,0,1)^T\). Tính \(q_1\), \(r_{12}\) và vector \(u_2\).

**Bài 4 — Hoàn thiện QR.** Với hai vector ở bài 3, tính \(q_2\), \(r_{11}\), \(r_{22}\) và viết \(Q,R\).

**Bài 5 — Phân biệt dạng QR.** Với \(A\in\mathbb R^{6\times3}\) có hạng cột đầy đủ, hãy ghi kích thước \(Q,R\) trong QR đầy đủ và QR rút gọn.

**Bài 6 — Phép chiếu.** Cho \(Q\) có cột trực chuẩn. Viết ma trận chiếu lên không gian cột của \(Q\), rồi nêu hai tính chất đại số của nó.

**Bài 7 — Tọa độ.** Nếu \(x=Qc\) và \(Q^TQ=I\), chứng minh \(c=Q^Tx\).

**Bài 8 — Bình phương tối thiểu.** Với \(A=QR\), \(A\) có hạng cột đầy đủ, viết hệ tam giác cần giải để tìm nghiệm bình phương tối thiểu.

**Bài 9 — Phần dư.** Giải thích vì sao phần dư tối ưu \(r=b-Ax_{\mathrm{LS}}\) thỏa \(A^Tr=0\).

**Bài 10 — So sánh thuật toán.** Nêu một ưu điểm của Householder QR so với Gram–Schmidt cổ điển trong tính toán dấu phẩy động.

**Bài 11 — Pivot cột.** Viết dạng QR có pivot và giải thích mục đích của ma trận hoán vị \(P\).

**Bài 12 — Liên hệ trị riêng.** Nếu \(A_k=Q_kR_k\) và \(A_{k+1}=R_kQ_k\), chứng minh \(A_{k+1}=Q_k^TA_kQ_k\). Vì sao hai ma trận có cùng trị riêng?

**Đáp án gợi ý:**

1. Có. Mỗi vector có chuẩn 1 và \(q_1^Tq_2=0\).
2. \(Q^TQ=I_2\), nên các cột của \(Q\) trực chuẩn.
3. \(q_1=(1,1,0)^T/\sqrt2\), \(r_{12}=1/\sqrt2\), \(u_2=(1/2,-1/2,1)^T\).
4. \(q_2=(1,-1,2)^T/\sqrt6\), \(r_{11}=\sqrt2\), \(r_{22}=\sqrt6/2\); \(Q\) và \(R\) như ví dụ ở phần 5.
5. QR đầy đủ: \(Q\) có kích thước \(6\times6\), \(R\) là \(6\times3\). QR rút gọn: \(Q\) là \(6\times3\), \(R\) là \(3\times3\).
6. \(P=QQ^T\); \(P^T=P\) và \(P^2=P\).
7. Nhân \(x=Qc\) với \(Q^T\): \(Q^Tx=Q^TQc=Ic=c\).
8. Giải \(Rx=Q^Tb\) bằng thế lùi.
9. Điều kiện tối ưu của bình phương tối thiểu là \(A^T(Ax_{\mathrm{LS}}-b)=0\), tương đương \(A^Tr=0\).
10. Householder thường giữ tính trực giao tốt và ổn định lùi hơn trong ma trận dày.
11. \(AP=QR\); \(P\) sắp xếp lại cột để chọn hướng độc lập tốt hơn và hỗ trợ ước lượng hạng số.
12. Vì \(Q_k^TQ_k=I\), \(Q_k^TA_kQ_k=Q_k^T(Q_kR_k)=R_kQ_k=A_{k+1}\). Đây là phép đồng dạng, nên bảo toàn trị riêng.

## 18. Kết luận học tập

Phân rã QR viết ma trận thành:

\[
A=QR,
\]

trong đó \(Q\) có các cột trực chuẩn và \(R\) là ma trận tam giác trên hoặc tam giác trên hình thang. Với ma trận cao và đủ hạng cột, QR rút gọn cung cấp một cơ sở trực chuẩn cho không gian cột của \(A\).

Gram–Schmidt cho thấy cách xây dựng cơ sở trực chuẩn bằng cách lần lượt loại bỏ các hình chiếu. Householder và Givens thực hiện cùng mục tiêu thông qua các phép biến đổi trực giao, thường phù hợp hơn cho tính toán số tùy cấu trúc ma trận.

Cơ sở trực chuẩn làm cho tọa độ, phép chiếu và bình phương tối thiểu trở nên đơn giản. Trong bài toán bình phương tối thiểu, ta giải hệ tam giác \(Rx=Q^Tb\), đồng thời tránh khuếch đại số điều kiện như khi hình thành \(A^TA\) trực tiếp. Phân rã QR cũng là nền tảng của thuật toán lặp QR để tìm trị riêng.

Khi sử dụng trong khoa học máy tính, cần chọn dạng phân rã theo kích thước và hạng ma trận, kiểm tra \(Q^TQ\approx I\) cùng \(QR\approx A\), và cân nhắc sai số làm tròn.
