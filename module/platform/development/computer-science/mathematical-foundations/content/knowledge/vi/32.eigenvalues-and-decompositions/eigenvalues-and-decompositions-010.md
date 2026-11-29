# Bài toán bình phương tối thiểu và phần dư trực giao

Một hệ tuyến tính có thể yêu cầu nhiều điều kiện không đồng thời thỏa được. Dữ liệu đo có nhiễu, các ràng buộc có thể mâu thuẫn, hoặc mô hình chỉ biểu diễn được một phần những biến thiên quan sát thấy. Khi đó, thay vì tìm nghiệm chính xác không tồn tại, ta cần định nghĩa một tiêu chí xấp xỉ.

Bình phương tối thiểu chọn các hệ số làm nhỏ nhất tổng bình phương sai lệch. Cấu trúc cốt lõi là hình học: vectơ dự đoán tối ưu là hình chiếu trực giao của dữ liệu lên không gian cột của ma trận mô hình. Phần dư không cần bằng 0, nhưng phải trực giao với mọi hướng mà mô hình có thể tạo ra.

## 1. Từ hệ chính xác đến bài toán xấp xỉ

Cho:

\[
A\in\mathbb R^{m\times n},\qquad
b\in\mathbb R^m,
\qquad x\in\mathbb R^n.
\]

Trong hệ \(Ax=b\), \(x\) là vectơ hệ số cần tìm, còn \(Ax\) là đầu ra mà mô hình tạo ra. Hệ có nghiệm chính xác khi \(b\) thuộc không gian cột của \(A\).

Nếu điều đó không xảy ra, không có lựa chọn \(x\) nào làm mọi phương trình đúng đồng thời. Bài toán bình phương tối thiểu là:

\[
\boxed{\min_{x\in\mathbb R^n}\|Ax-b\|_2^2.}
\]

Có thể dùng \(\|Ax-b\|_2\), hoặc một nửa bình phương chuẩn, mà vẫn có cùng tập nghiệm tối ưu vì các phép biến đổi đó giữ thứ tự trên các giá trị không âm.

Bài học dùng hàm mục tiêu:

\[
f(x)=\frac12\|Ax-b\|_2^2.
\]

Hệ số \(1/2\) chỉ làm công thức đạo hàm gọn hơn; nó không thay đổi nghiệm.

## 2. Phần dư và quy ước dấu

Đặt vectơ dự đoán \(\widehat b=Ax\) và phần dư:

\[
\boxed{r=b-Ax.}
\]

Tọa độ \(r_i\) đo dữ liệu quan sát trừ giá trị mô hình tại phương trình hoặc mẫu thứ \(i\). Hàm mục tiêu là:

\[
f(x)=\frac12\sum_{i=1}^m r_i^2.
\]

Một số tài liệu đặt phần dư bằng \(Ax-b\). Hai quy ước khác dấu nhưng có cùng chuẩn, cùng bình phương và cùng điều kiện trực giao bằng 0. Khi báo từng phần dư có dấu, cần nêu quy ước nhất quán.

Phần dư là một vectơ trong không gian quan sát \(\mathbb R^m\), không phải vectơ hệ số trong \(\mathbb R^n\). Hai không gian có vai trò khác nhau dù đôi khi cùng số chiều.

Một phần dư bằng 0 xác nhận nghiệm chính xác. Phần dư khác 0 không có nghĩa thuật toán thất bại: đó có thể là sai lệch nhỏ nhất mà mô hình cho phép.

## 3. Ví dụ xuyên suốt: khớp một đường thẳng

Có ba cặp dữ liệu:

| \(t_i\) | \(y_i\) |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 2 |

Ta chọn mô hình:

\[
y\approx\beta_0+\beta_1t.
\]

Các tham số \(\beta_0,\beta_1\) là ẩn; biến \(t\) và các giá trị đo đã biết. Ma trận và vectơ tương ứng:

\[
A=\begin{pmatrix}
1&0\\
1&1\\
1&2
\end{pmatrix},
\quad
x=\begin{pmatrix}\beta_0\\\beta_1\end{pmatrix},
\quad
b=\begin{pmatrix}1\\2\\2\end{pmatrix}.
\]

Hệ chính xác yêu cầu \(\beta_0=1\), \(\beta_0+\beta_1=2\), \(\beta_0+2\beta_1=2\). Hai phương trình đầu cho \((\beta_0,\beta_1)=(1,1)\), nhưng khi đó vế trái phương trình cuối bằng 3, không phải 2. Không có đường thẳng nào đi qua cả ba điểm.

Bình phương tối thiểu không chọn tùy ý hai phương trình để thỏa rồi bỏ phương trình còn lại. Nó xét tổng bình phương của cả ba phần dư:

\[
(1-\beta_0)^2
+(2-\beta_0-\beta_1)^2
+(2-\beta_0-2\beta_1)^2.
\]

## 4. Hình học: tìm điểm gần nhất trong không gian cột

Đặt:

\[
W=\operatorname{Col}(A)
=\{Ax:x\in\mathbb R^n\}\subseteq\mathbb R^m.
\]

Mọi dự đoán có thể tạo ra đều nằm trong \(W\). Bài toán là tìm \(p\in W\) gần \(b\) nhất theo khoảng cách Euclid.

Nếu \(q_1,\ldots,q_k\) là một cơ sở trực chuẩn của \(W\), đặt:

\[
p=\sum_{i=1}^k(q_i^{\mathsf T}b)q_i.
\]

Khi đó \(p\in W\), còn \(r=b-p\) trực giao mỗi \(q_i\), nên trực giao toàn bộ \(W\). Với không gian cột bằng \(\{0\}\), tổng rỗng cho \(p=0\).

Mọi ứng viên \(w\in W\) thỏa:

\[
b-w=(b-p)+(p-w).
\]

Hai thành phần bên phải trực giao. Theo định lý Pythagore:

\[
\boxed{\|b-w\|_2^2
=\|b-p\|_2^2+\|p-w\|_2^2.}
\]

Vế phải nhỏ nhất khi và chỉ khi \(w=p\). Vì vậy phép chiếu vừa tồn tại vừa duy nhất trong không gian hữu hạn chiều.

Điểm dự đoán tối ưu \(p\) luôn duy nhất. Nhưng có thể có nhiều vectơ hệ số \(x\) cùng cho \(Ax=p\); ta sẽ xét sự khác biệt đó sau.

## 5. Điều kiện phần dư trực giao

Giả sử \(\widehat x\) là một nghiệm bình phương tối thiểu, \(p=A\widehat x\), \(r=b-A\widehat x\). Phần dư trực giao không gian cột nghĩa là:

\[
a_j^{\mathsf T}r=0
\qquad\text{với mọi cột }a_j\text{ của }A.
\]

Viết gọn:

\[
\boxed{A^{\mathsf T}r=0.}
\]

Thay định nghĩa phần dư:

\[
A^{\mathsf T}(b-A\widehat x)=0,
\]

hay:

\[
\boxed{A^{\mathsf T}A\widehat x=A^{\mathsf T}b.}
\]

Đây là **phương trình chuẩn** của bình phương tối thiểu.

Ma trận \(A^{\mathsf T}A\) có kích thước \(n\times n\), vectơ \(A^{\mathsf T}b\) có \(n\) tọa độ. Hệ mới đặt điều kiện trên các tham số, không phải yêu cầu từng phần dư phải bằng 0.

Điều kiện này đúng cả khi \(A\) thiếu hạng. Không được suy ra \(r=0\) chỉ từ \(A^{\mathsf T}r=0\); có thể có những vectơ khác 0 trực giao với toàn bộ không gian cột.

## 6. Chứng minh trực tiếp điều kiện cần và đủ

Điều kiện phần dư trực giao không chỉ cần mà còn đủ để một ứng viên tối ưu.

Giả sử \(A^{\mathsf T}r=0\), với \(r=b-A\widehat x\). Mọi ứng viên khác viết thành \(\widehat x+h\). Khi đó:

\[
b-A(\widehat x+h)=r-Ah.
\]

Do \(r^{\mathsf T}Ah=(A^{\mathsf T}r)^{\mathsf T}h=0\):

\[
\|r-Ah\|_2^2=\|r\|_2^2+\|Ah\|_2^2\ge\|r\|_2^2.
\]

Vậy \(\widehat x\) tối ưu.

Ngược lại, nếu \(A^{\mathsf T}r\ne0\), đặt \(h=A^{\mathsf T}r\). Xét thay đổi hệ số theo \(\widehat x+th\):

\[
f(\widehat x+th)
=f(\widehat x)-t\|A^{\mathsf T}r\|_2^2
+\frac{t^2}{2}\|Ah\|_2^2.
\]

Với \(t>0\) đủ nhỏ, hạng giảm tuyến tính chiếm ưu thế so với hạng tăng bậc hai. Do đó hàm mục tiêu giảm, trái với tối ưu. Suy ra mọi nghiệm tối ưu đều phải có \(A^{\mathsf T}r=0\).

Đây là một chứng minh toàn cục cho bài toán bậc hai lồi, không chỉ là phát hiện một điểm dừng rồi mặc nhiên coi nó là cực tiểu.

## 7. Cách nhìn qua gradient và ma trận Hessian

Khai triển hàm mục tiêu:

\[
f(x)=\frac12x^{\mathsf T}A^{\mathsf T}Ax
-x^{\mathsf T}A^{\mathsf T}b
+\frac12b^{\mathsf T}b.
\]

Do \(A^{\mathsf T}A\) đối xứng:

\[
\nabla f(x)=A^{\mathsf T}(Ax-b),
\qquad
\nabla^2f(x)=A^{\mathsf T}A.
\]

Với mọi \(h\):

\[
h^{\mathsf T}A^{\mathsf T}Ah=\|Ah\|_2^2\ge0,
\]

nên Hessian nửa xác định dương và \(f\) lồi. Khi các cột \(A\) độc lập, \(Ah\ne0\) với \(h\ne0\), nên Hessian xác định dương và hàm lồi nghiêm ngặt.

Nếu thiếu hạng, có các hướng \(h\ne0\) với \(Ah=0\). Đi dọc những hướng đó không thay đổi dự đoán hay hàm mục tiêu. Chúng tạo nên sự không duy nhất của hệ số, không phải những nghiệm tối ưu có mức sai lệch khác nhau.

## 8. Giải ví dụ đường thẳng bằng phương trình chuẩn

Với dữ liệu đã cho:

\[
A^{\mathsf T}A=\begin{pmatrix}3&3\\3&5\end{pmatrix},
\qquad
A^{\mathsf T}b=\begin{pmatrix}5\\6\end{pmatrix}.
\]

Hệ tham số là:

\[
\begin{cases}
3\beta_0+3\beta_1=5,\\
3\beta_0+5\beta_1=6.
\end{cases}
\]

Lấy phương trình hai trừ phương trình một cho \(2\beta_1=1\), nên:

\[
\boxed{\widehat\beta_0=\frac76,\qquad\widehat\beta_1=\frac12.}
\]

Dự đoán và phần dư:

\[
\widehat b=
\begin{pmatrix}7/6\\5/3\\13/6\end{pmatrix},
\qquad
r=b-\widehat b=
\begin{pmatrix}-1/6\\1/3\\-1/6\end{pmatrix}.
\]

Kiểm tra hai điều kiện trực giao:

\[
\sum_i r_i=-1/6+1/3-1/6=0,
\]

\[
\sum_i t_ir_i=0\cdot(-1/6)+1\cdot(1/3)+2\cdot(-1/6)=0.
\]

Tổng bình phương phần dư là:

\[
\|r\|_2^2=\frac1{36}+\frac19+\frac1{36}=\frac16,
\]

và \(f(\widehat x)=1/12\). Hai cột của \(A\) độc lập, nên đây là nghiệm hệ số duy nhất.

Điều kiện tổng phần dư bằng 0 xuất hiện vì mô hình có cột toàn 1, tức tham số chặn tự do. Mô hình không có cột này không được bảo đảm tổng phần dư bằng 0.

## 9. Tính duy nhất của dự đoán và của hệ số

Mọi bài toán bình phương tối thiểu hữu hạn chiều đều có cùng một dự đoán tối ưu \(p\), là phép chiếu của \(b\) lên \(\operatorname{Col}(A)\). Nếu \(x_p\) là một nghiệm hệ số, toàn bộ tập nghiệm tối ưu là:

\[
\boxed{x=x_p+v,\qquad v\in\operatorname{Null}(A).}
\]

Thật vậy, cộng \(v\) với \(Av=0\) không đổi dự đoán. Ngược lại, nếu \(x\) cũng tối ưu thì \(Ax=Ax_p=p\), nên \(A(x-x_p)=0\).

Do đó hệ số duy nhất khi và chỉ khi:

\[
\operatorname{Null}(A)=\{0\},
\]

tương đương hạng cột đầy đủ. Khi \(\operatorname{rank}(A)<n\), có vô hạn nghiệm hệ số trên \(\mathbb R\), nhưng chúng cùng cho một phần dư và cùng giá trị mục tiêu.

Ví dụ:

\[
A=\begin{pmatrix}1&1\\1&1\\1&1\end{pmatrix},
\qquad b=\begin{pmatrix}1\\2\\3\end{pmatrix}.
\]

Dự đoán chỉ phụ thuộc vào \(x_1+x_2\). Giá trị tối ưu là \(x_1+x_2=2\), tạo \(p=(2,2,2)^{\mathsf T}\), phần dư \((-1,0,1)^{\mathsf T}\).

Các hệ số \((2,0)\), \((1,1)\), \((0,2)\) đều tối ưu. Nếu cần thêm tiêu chí “chuẩn hệ số nhỏ nhất”, nghiệm được chọn là \((1,1)\). Tiêu chí này bổ sung vào bình phương tối thiểu, không tự nằm trong định nghĩa ban đầu.

## 10. Phép chiếu dưới dạng ma trận

Nếu \(A\) hạng cột đầy đủ, \(A^{\mathsf T}A\) khả nghịch và có thể viết về mặt đại số:

\[
\widehat x=(A^{\mathsf T}A)^{-1}A^{\mathsf T}b,
\]

\[
p=Pb,
\qquad
P=A(A^{\mathsf T}A)^{-1}A^{\mathsf T}.
\]

Ma trận \(P\) đối xứng và lũy đẳng:

\[
P^{\mathsf T}=P,
\qquad P^2=P.
\]

Đây là phép chiếu trực giao lên không gian cột. Nếu \(Q\) là một cơ sở trực chuẩn của chính không gian cột đó, thì:

\[
P=QQ^{\mathsf T}.
\]

Công thức với nghịch đảo chỉ hợp lệ khi \(A\) hạng cột đầy đủ. Khi thiếu hạng, phép chiếu vẫn tồn tại; có thể dùng một cơ sở trực chuẩn nhỏ hơn hoặc giả nghịch đảo để biểu diễn, thay vì lấy nghịch đảo của một ma trận suy biến.

Để áp dụng phép chiếu lên một hoặc vài vectơ, không cần dựng \(P\) cỡ \(m\times m\). Có thể tính thông qua cơ sở hoặc giải bài toán tham số, tránh tạo một ma trận lớn không cần thiết.

## 11. Giải bằng QR thay vì lập nghịch đảo

Với \(m\ge n\) và hạng cột đầy đủ, dùng QR rút gọn:

\[
A=QR,\qquad Q^{\mathsf T}Q=I_n,
\]

trong đó \(R\) tam giác trên khả nghịch. Khi đó:

\[
\|Ax-b\|_2^2
=\|Rx-Q^{\mathsf T}b\|_2^2
+\|(I-QQ^{\mathsf T})b\|_2^2.
\]

Hạng sau không phụ thuộc \(x\), nên nghiệm tối ưu được tính bằng:

\[
Rx=Q^{\mathsf T}b.
\]

Có thể giải hệ tam giác bằng thế ngược, không cần nghịch đảo tường minh.

Với ví dụ đường thẳng, một QR là:

\[
q_1=\frac{(1,1,1)^{\mathsf T}}{\sqrt3},
\qquad
q_2=\frac{(-1,0,1)^{\mathsf T}}{\sqrt2},
\]

\[
R=\begin{pmatrix}\sqrt3&\sqrt3\\0&\sqrt2\end{pmatrix},
\qquad
Q^{\mathsf T}b=\begin{pmatrix}5/\sqrt3\\1/\sqrt2\end{pmatrix}.
\]

Thế ngược cho \(\beta_1=1/2\), rồi \(\beta_0=7/6\), đúng như phương trình chuẩn.

Cơ sở \(Q\) làm rõ phần dư: nó nằm trong hướng trực giao với hai cột của \(Q\). Trong trường hợp này, một hướng như vậy là \((1,-2,1)^{\mathsf T}/\sqrt6\).

QR ổn định về số, chẳng hạn dùng các phản xạ Householder, là một cách tính nghiệm mà không cần tạo \(A^{\mathsf T}A\). Công thức phương trình chuẩn vẫn đúng; lựa chọn thuật toán tính là một vấn đề khác.

## 12. SVD, giả nghịch đảo và nghiệm chuẩn nhỏ nhất

Nếu \(A\) có hạng \(k\), viết SVD gọn theo các giá trị kỳ dị dương:

\[
A=U_k\Sigma_kV_k^{\mathsf T},
\]

trong đó các cột \(U_k,V_k\) trực chuẩn và:

\[
\Sigma_k=\operatorname{diag}(\sigma_1,\ldots,\sigma_k),
\qquad\sigma_i>0.
\]

Phép chiếu lên không gian cột là:

\[
p=U_kU_k^{\mathsf T}b.
\]

Nghiệm bình phương tối thiểu có chuẩn Euclid nhỏ nhất là:

\[
\boxed{x_{\min}=V_k\Sigma_k^{-1}U_k^{\mathsf T}b.}
\]

Ma trận \(A^+=V_k\Sigma_k^{-1}U_k^{\mathsf T}\) gọi là giả nghịch đảo Moore–Penrose. Nếu \(A=0\), quy ước \(A^+=0\), dự đoán tối ưu bằng 0 và nghiệm chuẩn nhỏ nhất là \(x=0\).

Mọi nghiệm tối ưu khác có dạng \(x_{\min}+v\), \(v\in\operatorname{Null}(A)\). SVD chọn \(x_{\min}\) trực giao không gian không, nên:

\[
\|x_{\min}+v\|_2^2
=\|x_{\min}\|_2^2+\|v\|_2^2.
\]

Vậy nó là nghiệm chuẩn nhỏ nhất duy nhất, dù bài toán bình phương tối thiểu ban đầu có thể có vô hạn nghiệm.

Giả nghịch đảo không làm phần dư biến mất nếu \(b\) nằm ngoài không gian cột. Nó cung cấp một cách chọn hệ số trong tập nghiệm xấp xỉ. Các giá trị kỳ dị rất nhỏ cũng cần được xử lý theo độ chính xác và mục tiêu; không tự xem mọi giá trị khác 0 trên máy là một hướng đáng tin để nghịch đảo.

## 13. Vì sao tránh lập phương trình chuẩn trong một số bài toán số?

Nếu \(A\) hạng cột đầy đủ, số điều kiện 2 là tỉ số giá trị kỳ dị lớn nhất và nhỏ nhất:

\[
\kappa_2(A)=\frac{\sigma_{\max}}{\sigma_{\min}}.
\]

Ma trận Gram \(A^{\mathsf T}A\) có trị riêng \(\sigma_i^2\), nên:

\[
\kappa_2(A^{\mathsf T}A)=\kappa_2(A)^2.
\]

Việc tạo tích Gram có thể làm các hướng nhỏ khó phân biệt với sai số hơn. Bởi vậy một cách giải đúng về đại số chưa chắc là một cách tính phù hợp cho dữ liệu gần thiếu hạng.

QR và SVD không tạo ra thông tin mà dữ liệu không có. Chúng hỗ trợ giải bài toán với cách kiểm soát sai số khác nhau; nếu mô hình có các cột gần phụ thuộc, những hệ số có thể vẫn nhạy ngay khi thuật toán được thiết kế tốt.

Một phép đổi thang cho cột có thể giúp tổ chức bài toán, nhưng cần khôi phục đúng hệ số theo đơn vị gốc. Một phép đổi thang cho hàng lại làm thay đổi trọng số của các phương trình, nên có thể đổi chính nghiệm tối ưu. Hai thao tác không có cùng ý nghĩa.

## 14. Bình phương tối thiểu có trọng số

Nếu các quan sát có mức quan trọng hoặc độ tin cậy khác nhau, có thể chọn các trọng số dương \(w_i\) và tối ưu:

\[
\min_x\frac12\sum_i w_i(b_i-(Ax)_i)^2.
\]

Đặt \(W=\operatorname{diag}(w_1,\ldots,w_m)\). Hàm mục tiêu là \(\tfrac12r^{\mathsf T}Wr\), và điều kiện tối ưu:

\[
\boxed{A^{\mathsf T}Wr=0.}
\]

Phần dư trực giao với không gian cột theo tích vô hướng có trọng số:

\[
\langle u,v\rangle_W=u^{\mathsf T}Wv.
\]

Nó không nhất thiết trực giao theo tích vô hướng Euclid thông thường. Nếu mô hình có cột toàn 1, ta có \(\sum_i w_ir_i=0\), không nhất thiết \(\sum_i r_i=0\).

Đặt \(C=\operatorname{diag}(\sqrt{w_i})\). Bài toán tương đương:

\[
\min_x\|CAx-Cb\|_2^2,
\]

nên có thể áp dụng QR hoặc SVD cho dữ liệu đã đổi thang theo hàng.

Nếu mọi trọng số cùng nhân với một số dương, tập nghiệm tối ưu không đổi. Nếu thay từng trọng số theo những tỉ lệ khác nhau, bài toán nói chung thay đổi. Trọng số âm không còn tạo ra tổng bình phương không âm; trọng số 0 bỏ qua một quan sát và làm mất tính xác định dương của tích vô hướng trên toàn không gian quan sát.

Các trọng số cần được giải thích bằng mô hình hoặc yêu cầu đánh giá. Không thể đổi chúng tùy ý rồi coi đó là cùng một bài toán ban đầu.

## 15. Thêm phạt vào hệ số: điều kiện trực giao thay đổi

Một bài toán khác là:

\[
\min_x\frac12\|Ax-b\|_2^2+\frac\lambda2\|x\|_2^2,
\qquad\lambda>0.
\]

Đây là dạng điều chuẩn Tikhonov với ma trận phạt là đơn vị, thường gọi là ridge trong mô hình hồi quy. Bài này phạt mọi tọa độ của \(x\); các quy ước không phạt hệ số chặn cần một ma trận phạt khác.

Điều kiện tối ưu trở thành:

\[
(A^{\mathsf T}A+\lambda I)x=A^{\mathsf T}b,
\]

hay với \(r=b-Ax\):

\[
\boxed{A^{\mathsf T}r=\lambda x.}
\]

Vì vậy phần dư gốc nói chung không còn trực giao không gian cột. Không được áp dụng nguyên xi điều kiện \(A^{\mathsf T}r=0\) của bài toán không phạt để bác bỏ một nghiệm điều chuẩn đúng.

Ma trận \(A^{\mathsf T}A+\lambda I\) xác định dương vì:

\[
h^{\mathsf T}(A^{\mathsf T}A+\lambda I)h
=\|Ah\|_2^2+\lambda\|h\|_2^2>0
\]

với \(h\ne0\). Bài toán có nghiệm duy nhất kể cả khi \(A\) thiếu hạng.

Có thể viết nó thành bình phương tối thiểu trên một hệ mở rộng:

\[
\min_x
\left\|
\begin{pmatrix}A\\\sqrt\lambda I\end{pmatrix}x
-
\begin{pmatrix}b\\0\end{pmatrix}
\right\|_2^2.
\]

Phần dư của hệ mở rộng trực giao với không gian cột mở rộng. Điều này giữ nguyên nguyên lý hình học, nhưng trong một không gian quan sát khác và với một mục tiêu đã được thay đổi rõ ràng.

## 16. Thêm đặc trưng và mức sai lệch tối ưu

Giả sử hai mô hình dùng cùng \(b\), cùng các quan sát và cùng tiêu chí Euclid, với các không gian dự đoán:

\[
W_1\subseteq W_2.
\]

Mô hình thứ hai có nhiều khả năng biểu diễn hơn, nên:

\[
\min_{w\in W_2}\|b-w\|_2^2
\le
\min_{w\in W_1}\|b-w\|_2^2.
\]

Gọi các phép chiếu tương ứng là \(p_1,p_2\). Ta còn có đẳng thức:

\[
\|b-p_1\|_2^2
=\|b-p_2\|_2^2+\|p_2-p_1\|_2^2.
\]

Lý do là \(b-p_2\perp W_2\), còn \(p_2-p_1\in W_2\). Mức giảm sai lệch được giải thích bởi phần dự đoán mới mà mô hình lớn hơn bổ sung.

Thêm một cột đã nằm trong không gian cột cũ không thay đổi dự đoán tối ưu; nó chỉ có thể tạo thêm cách biểu diễn hệ số. Thêm một hướng mới có thể làm giảm sai lệch, nhưng không bắt buộc giảm nếu dữ liệu không có thành phần theo hướng mới đó.

Sai lệch nhỏ hơn trên cùng dữ liệu khớp không tự chứng minh mô hình dự đoán tốt hơn trên dữ liệu khác. Nó có thể chỉ phản ánh không gian mô hình đã rộng hơn. Việc đánh giá khả năng dự đoán cần tiêu chí và dữ liệu phù hợp với mục tiêu đó.

## 17. Phần dư không phải luôn là sai số thật của mô hình

Bình phương tối thiểu là một bài toán đại số, không cần giả thiết phân phối xác suất để xác định nghiệm và tính trực giao. Khi dùng trong thống kê, thường có một mô hình thêm:

\[
b=Ax_{\mathrm{true}}+\varepsilon.
\]

Trong đó \(\varepsilon\) là sai số hoặc nhiễu thật chưa quan sát trực tiếp. Phần dư sau khớp là:

\[
r=b-A\widehat x,
\]

và nói chung khác \(\varepsilon\). Việc ước lượng hệ số đã hấp thụ một phần biến thiên của dữ liệu vào không gian cột.

Từ \(A^{\mathsf T}r=0\), không thể suy ra nhiễu thật độc lập với đặc trưng, các quan sát độc lập, hay mô hình có ý nghĩa nhân quả. Đó là điều kiện tối ưu do cách xây dựng lời giải, không phải bằng chứng tự động cho những giả thiết thống kê.

Ví dụ, tổng phần dư bằng 0 trong mô hình có hệ số chặn là một hệ quả của phép khớp. Nó không chứng minh sai số đo ban đầu có trung bình bằng 0. Các kết luận về phương sai, khoảng tin cậy hoặc dự báo cần các giả thiết và phân tích riêng.

Tương tự, một vài phần dư lớn có thể phản ánh nhiễu, quan sát đặc biệt hoặc mô hình chưa phù hợp. Giá trị phần dư cho biết mức không khớp tại dữ liệu đang xét, chưa tự xác định nguyên nhân.

## 18. Java: kiểm tra phần dư và điều kiện trực giao

Đoạn mã sau dùng nghiệm tính tay của ví dụ đường thẳng để tính dự đoán, phần dư, tổng bình phương và \(A^{\mathsf T}r\). Nó minh họa xác minh một ứng viên, không phải thuật toán giải bình phương tối thiểu tổng quát.

```java
import java.util.Arrays;

public class LeastSquaresResidualExample {
    public static void main(String[] args) {
        double[][] a = {
            {1.0, 0.0},
            {1.0, 1.0},
            {1.0, 2.0}
        };
        double[] b = {1.0, 2.0, 2.0};
        double[] coefficients = {7.0 / 6.0, 0.5};

        int rows = a.length;
        int columns = coefficients.length;
        double[] prediction = new double[rows];
        double[] residual = new double[rows];
        double[] normalResidual = new double[columns];
        double sumSquaredError = 0.0;

        for (int i = 0; i < rows; i++) {
            for (int j = 0; j < columns; j++) {
                prediction[i] += a[i][j] * coefficients[j];
            }
            residual[i] = b[i] - prediction[i];
            sumSquaredError += residual[i] * residual[i];
            for (int j = 0; j < columns; j++) {
                normalResidual[j] += a[i][j] * residual[i];
            }
        }

        System.out.println(Arrays.toString(prediction));
        // Gan [1.1666666666666667, 1.6666666666666667,
        //      2.1666666666666667]
        System.out.println(Arrays.toString(residual));
        // Gan [-1.0 / 6.0, 1.0 / 3.0, -1.0 / 6.0]
        System.out.println(sumSquaredError);
        // Gan 1.0 / 6.0
        System.out.println(Arrays.toString(normalResidual));
        // Hai gia tri gan 0, co the khac 0 do lam tron.
    }
}
```

Các kích thước và dữ liệu trong ví dụ đã được cố định hợp lệ. Một hàm thư viện cần kiểm tra ma trận hình chữ nhật, số chiều tương thích và chính sách với các giá trị số không hữu hạn.

Không nên kiểm tra mọi phần tử của `normalResidual` bằng `== 0.0` rồi coi sai khác làm tròn nhỏ là thất bại. Cần tiêu chí sai số theo thang của \(A\), \(r\), số phép tính và độ chính xác mong muốn.

## 19. Điều kiện tối ưu gần đúng và độ nhạy hệ số

Trong số học chính xác, \(A^{\mathsf T}r=0\) là chứng cứ tối ưu đầy đủ. Với số gần đúng, một giá trị nhỏ của \(A^{\mathsf T}r\) chỉ có ý nghĩa khi thang đo đã được xét.

Đặt:

\[
A=\begin{pmatrix}1&0\\0&\varepsilon\end{pmatrix},
\qquad
b=\begin{pmatrix}1\\\varepsilon\end{pmatrix},
\quad\varepsilon\ne0.
\]

Nghiệm chính xác là \(x=(1,1)^{\mathsf T}\). Với ứng viên \(\widehat x=(1,0)^{\mathsf T}\), ta có:

\[
r=\begin{pmatrix}0\\\varepsilon\end{pmatrix},
\qquad
A^{\mathsf T}r=\begin{pmatrix}0\\\varepsilon^2\end{pmatrix}.
\]

Khi \(|\varepsilon|\) nhỏ, cả hai đại lượng rất nhỏ nhưng sai số hệ số \(\|x-\widehat x\|_2=1\) không nhỏ. Một hướng được \(A\) quan sát rất yếu có thể tạo sai số hệ số lớn mà chỉ ảnh hưởng dự đoán ít.

Do đó cần xác định mục tiêu kiểm tra: giá trị mục tiêu gần tối ưu, dự đoán chính xác, hệ số chính xác hay nghiệm chuẩn nhỏ nhất. Các mục tiêu liên quan nhưng không thay thế nhau trong mọi bài toán.

Với \(A\) hạng cột đầy đủ và nghiệm tối ưu \(x_*\), tính gradient cho:

\[
A^{\mathsf T}A(\widehat x-x_*)=-A^{\mathsf T}r.
\]

Để biến chuẩn của \(A^{\mathsf T}r\) thành cận sai số hệ số, phải kiểm soát tác động của \((A^{\mathsf T}A)^{-1}\), đặc biệt hướng có giá trị kỳ dị nhỏ nhất. Điều kiện tối ưu gần đúng không tự cho một cận phổ quát độc lập dữ liệu.

## 20. Thuật toán lặp và chi phí các phép toán

Gradient của \(f\) có thể tính mà không dựng ma trận Gram:

\[
g=A^{\mathsf T}(Ax-b).
\]

Một bước hạ gradient có dạng:

\[
x_{k+1}=x_k-\eta A^{\mathsf T}(Ax_k-b).
\]

Nếu \(A\ne0\) có hạng cột đầy đủ, với bước cố định:

\[
0<\eta<\frac2{\|A\|_2^2},
\]

lặp hội tụ tới nghiệm duy nhất trong số học chính xác. Có thể thấy điều đó qua các trị riêng dương \(\sigma_i^2\) của \(A^{\mathsf T}A\): sai số theo mỗi hướng được nhân với \(1-\eta\sigma_i^2\), có trị tuyệt đối nhỏ hơn 1.

Khi các giá trị kỳ dị chênh lệch lớn, một bước phù hợp với hướng lớn có thể làm tiến triển chậm trên hướng nhỏ. Thuật toán lặp không tự loại bỏ vấn đề điều kiện. Với ma trận thiếu hạng, các thành phần theo không gian không không thay đổi dưới bước gradient, nên cần xét thêm cách chọn nghiệm và khởi tạo.

Với ma trận đặc \(m\times n\), mỗi lần tính \(Ax\) và \(A^{\mathsf T}r\) có chi phí \(O(mn)\). Với cấu trúc thưa, có thể dùng số mục lưu thay vì duyệt mọi vị trí, cộng chi phí tạo các vectơ đầu ra.

QR đặc khi \(m\ge n\) thường có chi phí mức \(O(mn^2)\). Nếu cùng \(A\) có nhiều vế phải, có thể tái sử dụng phân rã, còn mỗi vế phải mới cần phép biến đổi và thế tam giác. Lựa chọn trực tiếp hay lặp phụ thuộc kích thước, cấu trúc, số vế phải và độ chính xác cần đạt.

## 21. Quy trình làm việc và những nhầm lẫn cần tránh

Một quy trình phân tích có thể gồm:

1. Xác định các ẩn, ý nghĩa hàng và cột, đơn vị và dạng mô hình tuyến tính theo hệ số.
2. Nêu rõ tiêu chí: Euclid thông thường, có trọng số, có phạt hay có ràng buộc khác.
3. Xét hạng và phân biệt tính duy nhất của dự đoán với hệ số.
4. Chọn cách giải phù hợp, chẳng hạn QR cho hạng cột đầy đủ hoặc SVD khi cần phân tích thiếu hạng.
5. Tính phần dư trên \(A,b\) gốc, kiểm tra điều kiện tối ưu phù hợp với đúng tiêu chí.
6. Đánh giá sai số số học và độ nhạy của những đại lượng cần báo.
7. Khi diễn giải dữ liệu, giữ riêng các giả thiết thống kê hoặc ứng dụng chưa được chứng minh bằng phép khớp.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Phần dư tối ưu phải bằng 0 | Chỉ khi dữ liệu nằm trong không gian cột |
| \(A^{\mathsf T}r=0\) nghĩa mọi tọa độ \(r_i=0\) | Phần dư chỉ cần trực giao các cột |
| Bình phương tối thiểu luôn có một bộ hệ số duy nhất | Chỉ khi không gian không của \(A\) bằng \(\{0\}\) |
| Thiếu hạng làm dự đoán tối ưu không duy nhất | Dự đoán chiếu vẫn duy nhất; hệ số có thể không duy nhất |
| Mọi phần dư đều phải có tổng bằng 0 | Cần cột toàn 1 trong mô hình Euclid không ràng buộc |
| Có công thức nghịch đảo thì nên tính nghịch đảo trước | Có thể giải bằng phân rã mà không dựng nghịch đảo |
| Đổi trọng số không đổi bài toán | Trọng số khác nhau có thể đổi phép chiếu và nghiệm |
| Thêm phạt vẫn có \(A^{\mathsf T}r=0\) | Điều kiện tối ưu có thêm đóng góp của phần phạt |
| Sai lệch trên dữ liệu khớp giảm là chứng minh dự đoán tốt hơn | Còn cần đánh giá khả năng áp dụng ngoài dữ liệu đang khớp |

## 22. Bài tập tự kiểm tra

### Bài 1: phân biệt hệ chính xác và xấp xỉ

Với ba điểm \((0,1),(1,2),(2,2)\), vì sao không có đường thẳng \(\beta_0+\beta_1t\) đi qua tất cả?

**Gợi ý lời giải:** Hai điểm đầu buộc \(\beta_0=1\), \(\beta_1=1\), nhưng khi \(t=2\) mô hình cho 3 thay vì 2.

### Bài 2: lập phương trình chuẩn

Với ma trận mô hình đường thẳng trong bài, tính \(A^{\mathsf T}A\) và \(A^{\mathsf T}b\).

**Gợi ý lời giải:** Các tổng là \(m=3\), \(\sum t_i=3\), \(\sum t_i^2=5\), \(\sum y_i=5\), \(\sum t_iy_i=6\), nên hệ là \(\begin{pmatrix}3&3\\3&5\end{pmatrix}x=(5,6)^{\mathsf T}\).

### Bài 3: kiểm tra phần dư trực giao

Với \(\widehat x=(7/6,1/2)^{\mathsf T}\), tính phần dư và kiểm tra \(A^{\mathsf T}r=0\).

**Gợi ý lời giải:** \(r=(-1/6,1/3,-1/6)^{\mathsf T}\). Cả \(\sum r_i\) lẫn \(\sum t_ir_i\) đều bằng 0; tổng bình phương bằng \(1/6\).

### Bài 4: chứng minh đủ tối ưu

Giả sử \(A^{\mathsf T}r=0\), \(r=b-A\widehat x\). Chứng minh không một thay đổi hệ số \(h\) nào làm tổng bình phương nhỏ hơn.

**Gợi ý lời giải:** Khai triển \(\|r-Ah\|_2^2\). Hạng chéo bằng 0, nên kết quả là \(\|r\|_2^2+\|Ah\|_2^2\ge\|r\|_2^2\).

### Bài 5: hệ số không duy nhất

Nếu hai cột của \(A\) đều bằng vectơ toàn 1 và \(b=(1,2,3)^{\mathsf T}\), tìm điều kiện trên \(x_1,x_2\) để tối ưu. Nghiệm chuẩn nhỏ nhất là gì?

**Gợi ý lời giải:** Cần \(x_1+x_2=2\), tạo dự đoán \((2,2,2)^{\mathsf T}\). Trong các cặp đó, \((1,1)\) có chuẩn nhỏ nhất.

### Bài 6: có trọng số

Trong bài toán \(\min_x\sum_i w_ir_i^2\), điều kiện trực giao nào thay thế \(A^{\mathsf T}r=0\)?

**Gợi ý lời giải:** \(A^{\mathsf T}Wr=0\), với trọng số dương để có tích vô hướng xác định dương. Nếu có hệ số chặn tự do, tổng phần dư có trọng số bằng 0.

### Bài 7: có phạt hệ số

Với mục tiêu \(\tfrac12\|Ax-b\|_2^2+\tfrac\lambda2\|x\|_2^2\), \(\lambda>0\), viết điều kiện tối ưu theo phần dư \(r=b-Ax\).

**Gợi ý lời giải:** \(A^{\mathsf T}r=\lambda x\), tương đương \((A^{\mathsf T}A+\lambda I)x=A^{\mathsf T}b\). Phần dư gốc không nhất thiết trực giao không gian cột.

### Bài 8: thêm cột dư thừa

Nếu thêm vào \(A\) một cột đã nằm trong không gian cột cũ, dự đoán và tổng bình phương tối ưu có đổi không?

**Gợi ý lời giải:** Không, vì tập dự đoán có thể tạo được không đổi. Các hệ số có thể có thêm cách biểu diễn và không duy nhất.

### Bài 9: phần dư nhỏ và sai số hệ số

Với \(A=\operatorname{diag}(1,\varepsilon)\), \(b=(1,\varepsilon)^{\mathsf T}\), ứng viên \((1,0)^{\mathsf T}\) có thể có phần dư rất nhỏ mà vẫn sai hệ số đáng kể không?

**Gợi ý lời giải:** Có. Nghiệm đúng là \((1,1)^{\mathsf T}\); sai số hệ số bằng 1 nhưng chuẩn phần dư chỉ bằng \(|\varepsilon|\). Hướng thứ hai được quan sát yếu khi \(\varepsilon\) nhỏ.

## 23. Những điểm cần ghi nhớ

Bình phương tối thiểu chọn dự đoán gần dữ liệu nhất trong không gian cột. Phần dư tối ưu trực giao mọi cột, nên \(A^{\mathsf T}(b-A\widehat x)=0\); đây là điều kiện cần và đủ, không phải yêu cầu phần dư phải bằng 0.

Dự đoán và phần dư tối ưu luôn duy nhất, còn các hệ số chỉ duy nhất khi \(A\) có hạng cột đầy đủ. QR giải bài toán qua hệ tam giác; SVD giúp mô tả thiếu hạng và chọn nghiệm chuẩn nhỏ nhất.

Trọng số, phạt và các ràng buộc khác thay đổi bài toán cùng điều kiện tối ưu. Khi tính và diễn giải kết quả, cần phân biệt sai lệch dự đoán, sai số hệ số, độ nhạy số học và các giả thiết thống kê chưa được suy ra chỉ từ tính trực giao của phần dư.
