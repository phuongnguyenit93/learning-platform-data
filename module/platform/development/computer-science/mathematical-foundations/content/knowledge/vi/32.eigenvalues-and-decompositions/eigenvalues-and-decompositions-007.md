# Phân rã QR và cơ sở trực chuẩn

Một tập vectơ độc lập có thể biểu diễn cùng một không gian nhưng vẫn gây khó khăn khi tính toán nếu các hướng không vuông góc với nhau. Phân rã QR thay những cột ban đầu bằng các hướng trực chuẩn, đồng thời lưu cách khôi phục chúng trong một ma trận tam giác trên.

Bài học giải thích cấu trúc \(A=QR\), cách Gram–Schmidt tạo ra phân rã và vai trò của QR trong giải hệ, phép chiếu và bình phương tối thiểu. Những kết luận về sự tồn tại, kích thước, hạng và tính duy nhất được tách rõ khỏi các vấn đề làm tròn khi cài đặt.

## 1. Cơ sở trực chuẩn là gì?

Với các vectơ thực, tích vô hướng Euclid là:

\[
\langle x,y\rangle=x^{\mathsf T}y,
\qquad
\|x\|_2=\sqrt{x^{\mathsf T}x}.
\]

Một danh sách \(q_1,\ldots,q_k\) trực chuẩn nếu:

\[
q_i^{\mathsf T}q_j=
\begin{cases}
1,&i=j,\\
0,&i\ne j.
\end{cases}
\]

Mỗi vectơ có độ dài 1, và các vectơ khác nhau trực giao. Một danh sách trực chuẩn luôn độc lập tuyến tính: nếu \(\sum_i\alpha_iq_i=0\), nhân với \(q_j^{\mathsf T}\) sẽ cho \(\alpha_j=0\) với mọi \(j\).

Nếu chúng sinh một không gian con \(W\), danh sách đó là một cơ sở trực chuẩn của \(W\). Với \(x\in W\), tọa độ theo cơ sở này được đọc trực tiếp bằng tích vô hướng:

\[
x=\sum_{i=1}^k(q_i^{\mathsf T}x)q_i.
\]

Không cần giải lại một hệ tổng quát để tìm các hệ số. Tính trực chuẩn biến bài toán tìm tọa độ thành các phép chiếu đơn giản.

## 2. Ma trận có các cột trực chuẩn

Đặt:

\[
Q=\begin{pmatrix}|&&|\\q_1&\cdots&q_k\\|&&|\end{pmatrix}
\in\mathbb R^{m\times k}.
\]

Điều kiện trực chuẩn tương đương:

\[
Q^{\mathsf T}Q=I_k.
\]

Nếu \(k=m\), \(Q\) vuông và trực giao; khi đó:

\[
Q^{-1}=Q^{\mathsf T},\qquad QQ^{\mathsf T}=I_m.
\]

Nếu \(k<m\), \(Q\) chỉ có các cột trực chuẩn. Ta vẫn có \(Q^{\mathsf T}Q=I_k\), nhưng \(QQ^{\mathsf T}\ne I_m\). Thực ra \(QQ^{\mathsf T}\) là phép chiếu trực giao lên không gian cột của \(Q\).

Với mọi \(z\in\mathbb R^k\):

\[
\|Qz\|_2^2=z^{\mathsf T}Q^{\mathsf T}Qz=\|z\|_2^2.
\]

Nhân với \(Q\) bảo toàn độ dài của vectơ tọa độ. Nhưng \(Q^{\mathsf T}\) đưa một vectơ bất kỳ trong \(\mathbb R^m\) về tọa độ chiếu; khi \(k<m\), nó có thể làm mất thành phần trực giao với không gian cột.

## 3. Phát biểu QR dạng rút gọn

Xét \(A\in\mathbb R^{m\times n}\) với \(m\ge n\), các cột độc lập tuyến tính. Phân rã QR rút gọn là:

\[
\boxed{A=QR,}
\]

trong đó:

\[
Q\in\mathbb R^{m\times n},\qquad Q^{\mathsf T}Q=I_n,
\]

và:

\[
R\in\mathbb R^{n\times n}
\]

là ma trận tam giác trên, có các phần tử đường chéo khác 0. Có thể chọn các phần tử đường chéo của \(R\) dương.

Ký hiệu rút gọn nhấn mạnh rằng chỉ cần \(n\) hướng trực chuẩn để biểu diễn \(n\) cột độc lập, không cần lưu thêm \(m-n\) hướng còn lại của toàn bộ \(\mathbb R^m\).

Vì \(R\) khả nghịch:

\[
\operatorname{Col}(A)=\operatorname{Col}(Q).
\]

Hai ma trận có cùng không gian cột nhưng các cột của \(Q\) thuận lợi hơn để đo tọa độ và thực hiện phép chiếu. Ma trận \(R\) lưu các hệ số biểu diễn những cột ban đầu trong cơ sở mới.

## 4. Dạng đầy đủ và điều kiện kích thước

Có thể bổ sung các cột của \(Q\) thành một cơ sở trực chuẩn của toàn \(\mathbb R^m\). Gọi ma trận vuông thu được là:

\[
Q_{\mathrm{full}}=\begin{pmatrix}Q&Q_\perp\end{pmatrix}
\in\mathbb R^{m\times m}.
\]

Khi đó:

\[
A=Q_{\mathrm{full}}R_{\mathrm{full}},
\qquad
R_{\mathrm{full}}=
\begin{pmatrix}R\\0\end{pmatrix}
\in\mathbb R^{m\times n}.
\]

Hai dạng cùng biểu diễn một ma trận:

| Dạng với \(m\ge n\), hạng cột đầy đủ | Kích thước \(Q\) | Kích thước \(R\) |
|---|---:|---:|
| Rút gọn | \(m\times n\) | \(n\times n\) |
| Đầy đủ | \(m\times m\) | \(m\times n\) |

Trong dạng đầy đủ, \(R_{\mathrm{full}}\) thường được gọi là tam giác trên theo nghĩa chữ nhật: mọi phần tử dưới đường chéo chính bằng 0. Khối \(n\times n\) phía trên là ma trận tam giác vuông dùng trong thế ngược.

Các thư viện có thể dùng những tên như đầy đủ, rút gọn hoặc economy với quy ước kích thước khác nhau ở những trường hợp rộng hay thiếu hạng. Khi dùng kết quả, phải đọc kích thước thực tế và điều kiện \(Q^{\mathsf T}Q\), không chỉ dựa vào tên chế độ.

## 5. Cấu trúc tam giác thể hiện điều gì?

Viết các cột của \(A\) là \(a_1,\ldots,a_n\). Từ \(A=QR\), ta có:

\[
\begin{aligned}
a_1&=r_{11}q_1,\\
a_2&=r_{12}q_1+r_{22}q_2,\\
a_3&=r_{13}q_1+r_{23}q_2+r_{33}q_3,\\
&\ \vdots
\end{aligned}
\]

Cột \(a_j\) chỉ dùng các hướng \(q_1,\ldots,q_j\), nên các hệ số \(r_{ij}\) với \(i>j\) bằng 0. Đây là nguồn gốc hình học của dạng tam giác.

Ngoài ra:

\[
R=Q^{\mathsf T}A,
\qquad r_{ij}=q_i^{\mathsf T}a_j.
\]

Với các cột độc lập và cách dựng theo thứ tự, ta có:

\[
\operatorname{span}\{a_1,\ldots,a_j\}
=\operatorname{span}\{q_1,\ldots,q_j\}
\]

cho mọi \(j\). Phân rã không chỉ bảo toàn không gian của toàn bộ cột mà còn bảo toàn chuỗi không gian sinh bởi từng đoạn đầu.

Đổi thứ tự cột của \(A\) có thể đổi các hướng được dựng và các giá trị trong \(R\), dù không gian cột cuối cùng vẫn giống nhau.

## 6. Gram–Schmidt cổ điển tạo QR như thế nào?

Giả sử các cột \(a_1,\ldots,a_n\) độc lập. Ở bước \(j\), loại khỏi \(a_j\) các thành phần theo những hướng trực chuẩn đã có:

\[
r_{ij}=q_i^{\mathsf T}a_j,\qquad i<j,
\]

\[
v_j=a_j-\sum_{i=1}^{j-1}r_{ij}q_i.
\]

Sau đó:

\[
r_{jj}=\|v_j\|_2,
\qquad
q_j=\frac{v_j}{r_{jj}}.
\]

Vì các cột độc lập, \(v_j\ne0\). Nếu nó bằng 0, \(a_j\) đã nằm trong không gian sinh của các cột trước, mâu thuẫn với độc lập tuyến tính.

Với \(k<j\):

\[
q_k^{\mathsf T}v_j
=q_k^{\mathsf T}a_j-
\sum_{i<j}r_{ij}q_k^{\mathsf T}q_i
=r_{kj}-r_{kj}=0.
\]

Vậy vectơ mới trực giao các hướng cũ. Chuẩn hóa làm độ dài bằng 1. Đồng thời:

\[
a_j=\sum_{i<j}r_{ij}q_i+r_{jj}q_j,
\]

đúng với cột thứ \(j\) của \(QR\). Chứng minh này cho cả tính trực chuẩn lẫn khả năng tái tạo \(A\).

## 7. Một ví dụ \(3\times2\) xuyên suốt

Xét:

\[
A=\begin{pmatrix}
1&1\\
1&0\\
0&1
\end{pmatrix},
\qquad
 a_1=\begin{pmatrix}1\\1\\0\end{pmatrix},
\quad
 a_2=\begin{pmatrix}1\\0\\1\end{pmatrix}.
\]

Bước đầu:

\[
r_{11}=\sqrt2,
\qquad
q_1=\frac1{\sqrt2}\begin{pmatrix}1\\1\\0\end{pmatrix}.
\]

Chiếu cột thứ hai lên \(q_1\):

\[
r_{12}=q_1^{\mathsf T}a_2=\frac1{\sqrt2}.
\]

Phần còn lại:

\[
v_2=a_2-r_{12}q_1
=\begin{pmatrix}1/2\\-1/2\\1\end{pmatrix}.
\]

Độ dài và hướng chuẩn hóa:

\[
r_{22}=\sqrt{\frac32},
\qquad
q_2=\frac1{\sqrt6}\begin{pmatrix}1\\-1\\2\end{pmatrix}.
\]

Do đó:

\[
Q=\begin{pmatrix}
1/\sqrt2&1/\sqrt6\\
1/\sqrt2&-1/\sqrt6\\
0&2/\sqrt6
\end{pmatrix},
\qquad
R=\begin{pmatrix}
\sqrt2&1/\sqrt2\\
0&\sqrt{3/2}
\end{pmatrix}.
\]

Hai cột \(Q\) có độ dài 1 và tích vô hướng bằng 0. Kiểm tra cột thứ hai của tích:

\[
\frac1{\sqrt2}q_1+\sqrt{\frac32}q_2
=\begin{pmatrix}1/2\\1/2\\0\end{pmatrix}
+\begin{pmatrix}1/2\\-1/2\\1\end{pmatrix}
=a_2.
\]

Cả hai cột được khôi phục, nên \(A=QR\). Các con số trong \(R\) có ý nghĩa cụ thể là độ dài phần mới và những tọa độ chiếu, không phải chỉ là kết quả của một thủ tục hình thức.

## 8. Tính duy nhất và tự do đổi dấu

Nếu \(A\) có hạng cột đầy đủ và yêu cầu mọi phần tử đường chéo \(R\) dương, QR rút gọn là duy nhất.

Lập luận theo từng cột cho thấy:

- Từ \(a_1=r_{11}q_1\), \(\|q_1\|_2=1\), \(r_{11}>0\), buộc \(r_{11}=\|a_1\|_2\), \(q_1=a_1/\|a_1\|_2\).
- Khi các hướng trước đã xác định, các hệ số \(r_{ij}=q_i^{\mathsf T}a_j\) và phần dư \(v_j\) đều xác định.
- Điều kiện \(r_{jj}>0\) buộc cách chuẩn hóa \(q_j\), nên bước tiếp theo cũng duy nhất.

Nếu không cố định dấu đường chéo, có thể đổi dấu một cột \(q_j\) và đồng thời đổi dấu hàng thứ \(j\) của \(R\). Tích \(QR\) vẫn giữ nguyên. Vì vậy hai thuật toán trả về các dấu khác nhau chưa chắc có thuật toán sai.

Trong QR đầy đủ với \(m>n\), phần bổ sung \(Q_\perp\) không duy nhất. Điều kiện dấu dương của khối \(R\) xác định phần rút gọn, nhưng không xác định một cơ sở duy nhất cho không gian trực giao còn lại.

## 9. Chiếu trực giao bằng \(Q\)

Với \(Q\) có các cột trực chuẩn, đặt:

\[
P=QQ^{\mathsf T}.
\]

Ta có:

\[
P^{\mathsf T}=P,
\qquad
P^2=Q(Q^{\mathsf T}Q)Q^{\mathsf T}=P.
\]

Với một vectơ \(b\), phần chiếu là:

\[
p=Pb=Q(Q^{\mathsf T}b).
\]

Nó thuộc \(\operatorname{Col}(Q)\). Phần dư \(r=b-p\) trực giao mọi cột của \(Q\):

\[
Q^{\mathsf T}r
=Q^{\mathsf T}b-Q^{\mathsf T}QQ^{\mathsf T}b=0.
\]

Vì vậy \(b\) được tách thành hai thành phần trực giao:

\[
b=p+r,
\qquad
\|b\|_2^2=\|p\|_2^2+\|r\|_2^2.
\]

Nếu chỉ cần tính phép chiếu lên một vectơ, không cần dựng toàn bộ ma trận \(P\) cỡ \(m\times m\). Có thể tính \(Q^{\mathsf T}b\), rồi nhân với \(Q\), tránh lưu một đối tượng lớn hơn yêu cầu đầu ra.

## 10. QR và bình phương tối thiểu

Xét \(A\in\mathbb R^{m\times n}\), \(m\ge n\), hạng cột đầy đủ. Nếu \(Ax=b\) không có nghiệm chính xác, có thể tìm:

\[
\min_{x\in\mathbb R^n}\|Ax-b\|_2.
\]

Với QR rút gọn, \(Ax=QRx\). Tách \(b=QQ^{\mathsf T}b+r\), trong đó \(r\perp\operatorname{Col}(Q)\). Khi đó:

\[
Ax-b=Q(Rx-Q^{\mathsf T}b)-r.
\]

Hai thành phần bên phải trực giao, nên:

\[
\boxed{
\|Ax-b\|_2^2
=\|Rx-Q^{\mathsf T}b\|_2^2
+\|(I-QQ^{\mathsf T})b\|_2^2.
}
\]

Hạng thứ hai không phụ thuộc \(x\). Vì \(R\) khả nghịch, có thể làm hạng thứ nhất bằng 0 bằng cách giải:

\[
\boxed{Rx=Q^{\mathsf T}b.}
\]

Đây là một hệ tam giác trên, giải bằng thế ngược. Nghiệm bình phương tối thiểu là duy nhất dưới giả thiết hạng cột đầy đủ. Phần dư tối ưu trực giao không gian cột của \(A\), nhưng không nhất thiết bằng 0.

Không được lấy \(Q^{\mathsf T}Q=I\) rồi suy ra \(QQ^{\mathsf T}=I\) cho QR rút gọn. Sai lầm đó sẽ xóa mất phần dư và làm người đọc tưởng mọi vế phải đều thuộc không gian cột.

## 11. Giải một bài toán bình phương tối thiểu cụ thể

Dùng ma trận \(A,Q,R\) ở ví dụ xuyên suốt và:

\[
b=\begin{pmatrix}1\\2\\0\end{pmatrix}.
\]

Ta có:

\[
Q^{\mathsf T}b
=\begin{pmatrix}
3/\sqrt2\\
-1/\sqrt6
\end{pmatrix}.
\]

Hệ tam giác cần giải là:

\[
\begin{cases}
\sqrt2x_1+\dfrac1{\sqrt2}x_2=\dfrac3{\sqrt2},\\[4pt]
\sqrt{\dfrac32}x_2=-\dfrac1{\sqrt6}.
\end{cases}
\]

Từ hàng dưới, \(x_2=-1/3\). Thế vào hàng trên cho \(x_1=5/3\). Vậy:

\[
\widehat x=\begin{pmatrix}5/3\\-1/3\end{pmatrix},
\qquad
A\widehat x=\begin{pmatrix}4/3\\5/3\\-1/3\end{pmatrix}.
\]

Phần dư theo quy ước \(r=b-A\widehat x\) là:

\[
r=\begin{pmatrix}-1/3\\1/3\\1/3\end{pmatrix},
\qquad
\|r\|_2=\frac1{\sqrt3}.
\]

Kiểm tra:

\[
a_1^{\mathsf T}r=-1/3+1/3=0,
\qquad
 a_2^{\mathsf T}r=-1/3+1/3=0.
\]

Nghĩa là \(A^{\mathsf T}r=0\), phù hợp với điều kiện tối ưu. Phần dư khác 0 cho thấy không có nghiệm chính xác của \(Ax=b\), nhưng vẫn có một nghiệm bình phương tối thiểu duy nhất.

Có thể bổ sung hướng trực chuẩn:

\[
q_3=\frac1{\sqrt3}(1,-1,-1)^{\mathsf T}.
\]

Hướng này trực giao không gian cột của \(A\), và \(r=(q_3^{\mathsf T}b)q_3\). Dạng QR đầy đủ làm hiện rõ tọa độ phần dư mà dạng rút gọn chỉ biểu diễn thông qua phép chiếu.

## 12. Quan hệ với phương trình chuẩn

Điều kiện \(A^{\mathsf T}(b-A\widehat x)=0\) tương đương:

\[
A^{\mathsf T}A\widehat x=A^{\mathsf T}b.
\]

Đó là phương trình chuẩn của bình phương tối thiểu. Với QR rút gọn:

\[
A^{\mathsf T}A=R^{\mathsf T}Q^{\mathsf T}QR=R^{\mathsf T}R.
\]

Giải \(R\widehat x=Q^{\mathsf T}b\) cũng thỏa phương trình chuẩn trong số học chính xác. Tuy nhiên QR không cần lập \(A^{\mathsf T}A\).

Khi \(A\) hạng cột đầy đủ, xét số điều kiện 2 theo các giá trị kỳ dị lớn nhất và nhỏ nhất:

\[
\kappa_2(A)=\frac{\sigma_{\max}(A)}{\sigma_{\min}(A)}.
\]

Các trị riêng của \(A^{\mathsf T}A\) là bình phương giá trị kỳ dị, nên:

\[
\kappa_2(A^{\mathsf T}A)=\kappa_2(A)^2.
\]

Việc lập tích Gram có thể làm các vấn đề điều kiện và sai số nổi bật hơn. Một phương pháp QR ổn định tránh bước tạo tích này; nó không làm thay đổi độ nhạy vốn có của dữ liệu hay tự khắc phục một mô hình gần thiếu hạng.

Cùng một bài toán đại số có thể có nhiều công thức nghiệm tương đương nhưng những đường tính số khác nhau. Lựa chọn thuật toán cần xét cả phép toán trung gian, không chỉ đáp án trong số học chính xác.

## 13. Khi các cột phụ thuộc tuyến tính

Nếu ở một bước Gram–Schmidt có \(v_j=0\), cột \(a_j\) đã thuộc không gian sinh của các cột trước. Không được chia cho \(r_{jj}=0\) để tiếp tục chuẩn hóa.

Ví dụ:

\[
A=\begin{pmatrix}1&2\\0&0\\0&0\end{pmatrix}
\]

có cột thứ hai bằng hai lần cột đầu. Một phân rã hợp lệ vẫn là:

\[
Q=\begin{pmatrix}1&0\\0&1\\0&0\end{pmatrix},
\qquad
R=\begin{pmatrix}1&2\\0&0\end{pmatrix}.
\]

Ta có \(Q^{\mathsf T}Q=I_2\), \(A=QR\), nhưng \(R\) suy biến và không gian cột của \(Q\) lớn hơn không gian cột của \(A\). Hướng thứ hai trong \(Q\) là phần bổ sung, không phải hướng mới do dữ liệu cung cấp.

Vì vậy những kết luận sau cần giả thiết hạng cột đầy đủ:

- \(R\) khả nghịch.
- Các cột của \(Q\) là đúng một cơ sở của \(\operatorname{Col}(A)\).
- Nghiệm bình phương tối thiểu là duy nhất.
- Dấu dương đường chéo tạo QR rút gọn duy nhất.

QR đầy đủ vẫn tồn tại cho mọi ma trận thực chữ nhật, chẳng hạn bằng các phép phản xạ Householder, nhưng có thể có các phần tử đường chéo bằng 0. Thuật toán tạo cơ sở bằng cách bỏ các cột phụ thuộc cũng có thể cho một cơ sở nhỏ hơn; khi đó cấu trúc và kích thước của phần hệ số cần được mô tả lại rõ ràng.

Trên dữ liệu số gần đúng, một phần dư rất nhỏ chưa tự chứng minh phụ thuộc chính xác. Xác định hạng số cần xét mức chính xác dữ liệu, thang đo và tiêu chí ứng dụng.

## 14. QR có hoán vị cột và ma trận rộng

Một biến thể dùng hoán vị cột:

\[
\boxed{A\Pi=QR,}
\]

trong đó \(\Pi\) là ma trận hoán vị. Chọn cột thích hợp ở mỗi bước có thể giúp bộc lộ những hướng độc lập và đánh giá hạng số. Không được đọc các cột của \(R\) theo thứ tự cột gốc khi đã có hoán vị.

Để giải \(Ax=b\), đặt \(x=\Pi z\). Bài toán trở thành:

\[
QRz=b,
\]

rồi cần khôi phục \(x=\Pi z\). Bỏ bước này có thể tạo đúng các con số nhưng gán sai vị trí biến.

Các đường chéo nhỏ của \(R\) trong QR có pivot cột thường cung cấp thông tin về hạng số, nhưng một ngưỡng tùy ý trên đường chéo không phải chứng minh hạng chính xác cho mọi bài toán. Mức độ bộc lộ hạng còn phụ thuộc thuật toán và cấu trúc dữ liệu.

Nếu \(A\in\mathbb R^{m\times n}\) có \(m<n\), không thể có \(n\) cột trực chuẩn trong \(\mathbb R^m\). Một QR đầy đủ vẫn có:

\[
Q\in\mathbb R^{m\times m},
\qquad
R\in\mathbb R^{m\times n},
\]

với \(R\) tam giác trên theo nghĩa chữ nhật. Khi hạng hàng đầy đủ, hệ \(Ax=b\) có nghiệm với mọi \(b\), nhưng có biến tự do và không duy nhất.

Nếu cần nghiệm có chuẩn nhỏ nhất, phải bổ sung tiêu chí đó. Có thể sử dụng cấu trúc liên quan đến QR của \(A^{\mathsf T}\), hoặc SVD, thay vì áp dụng nguyên xi công thức thế ngược của trường hợp cao, hạng cột đầy đủ.

## 15. Gram–Schmidt cải tiến

Trong số học chính xác, có thể tính các phép chiếu từ phần dư đang cập nhật thay vì luôn dùng cột ban đầu. Mã giả Gram–Schmidt cải tiến, hay MGS, là:

```text
MGS(A):
    yêu cầu A có m >= n và các cột độc lập
    tạo Q kích thước m x n, R kích thước n x n bằng 0

    với j từ 0 đến n - 1:
        v = bản sao cột j của A
        với i từ 0 đến j - 1:
            R[i, j] = tích_vô_hướng(Q[:, i], v)
            v = v - R[i, j] * Q[:, i]

        R[j, j] = chuẩn_2(v)
        nếu R[j, j] bằng 0:
            báo phụ thuộc cột trong số học chính xác
        Q[:, j] = v / R[j, j]

    trả về Q, R
```

Trong số học chính xác, các hướng đã trực chuẩn nên tích vô hướng với phần dư cho cùng các hệ số như Gram–Schmidt cổ điển. Trong số học dấu phẩy động, thứ tự cập nhật khác nhau làm sai số khác nhau.

Gram–Schmidt cổ điển có thể mất tính trực giao đáng kể khi các cột gần phụ thuộc. MGS thường giữ trực giao tốt hơn, nhưng vẫn có thể cần trực giao hóa lại trong những bài toán khó.

Khi trực giao hóa lại, ta chiếu phần dư thêm một lượt lên các hướng đã có. Các đóng góp mới vào hệ số phải được cộng vào những giá trị \(r_{ij}\) tương ứng, thay vì thay đổi \(Q\) mà quên giữ quan hệ tái tạo \(A\approx QR\).

Đo được phần dư tái tạo nhỏ chưa có nghĩa \(Q\) gần trực chuẩn. Hai mục tiêu đó cần được kiểm tra riêng khi thuật toán dựa vào \(Q^{\mathsf T}Q\approx I\).

## 16. Householder: khử bằng các phép biến đổi trực giao

Một cách tạo QR ổn định về số phổ biến dùng phản xạ Householder:

\[
H=I-2uu^{\mathsf T},\qquad\|u\|_2=1.
\]

Ta có \(H^{\mathsf T}=H\) và:

\[
H^2=I-4uu^{\mathsf T}+4u(u^{\mathsf T}u)u^{\mathsf T}=I.
\]

Vậy \(H\) trực giao và bảo toàn chuẩn Euclid. Với một vectơ khác 0 \(v\), có thể chọn \(H\) sao cho:

\[
Hv=\alpha e_1,
\qquad |\alpha|=\|v\|_2.
\]

Một cách chọn trong số học thực là:

\[
\alpha=-\operatorname{sign}_0(v_1)\|v\|_2,
\qquad
w=v-\alpha e_1,
\qquad
u=w/\|w\|_2,
\]

với \(\operatorname{sign}_0(t)=1\) khi \(t\ge0\), và \(-1\) khi \(t<0\). Cách chọn dấu giúp tránh lấy hiệu hai số cùng dấu gần bằng nhau trong tọa độ đầu. Trường hợp \(v=0\) có thể bỏ qua phép phản xạ.

Áp dụng các phản xạ lên phần cột còn lại của ma trận sẽ lần lượt làm các phần tử dưới đường chéo thành 0. Nếu:

\[
H_k\cdots H_2H_1A=R_{\mathrm{full}},
\]

thì:

\[
A=H_1H_2\cdots H_kR_{\mathrm{full}},
\qquad
Q_{\mathrm{full}}=H_1H_2\cdots H_k.
\]

Trong chương trình không cần lưu mỗi \(H_i\) thành ma trận đặc. Có thể lưu vectơ phản xạ và hệ số, rồi áp dụng nó qua các tích vô hướng và cập nhật. Điều này tiết kiệm vùng lưu và cho phép tính \(Q^{\mathsf T}b\) mà không dựng toàn bộ \(Q\).

Phương pháp số vẫn có làm tròn; tính ổn định không có nghĩa mọi phép trực giao đều chính xác từng bit. Nó mô tả cách sai số được kiểm soát trong thuật toán khi dùng số hữu hạn độ chính xác.

## 17. Givens và khử từng phần tử

Phép quay Givens chỉ tác động lên hai tọa độ. Với \(a,b\) không đồng thời bằng 0, đặt:

\[
r=\sqrt{a^2+b^2},\qquad c=a/r,\quad s=b/r.
\]

Khi đó:

\[
\begin{pmatrix}c&s\\-s&c\end{pmatrix}
\begin{pmatrix}a\\b\end{pmatrix}
=\begin{pmatrix}r\\0\end{pmatrix}.
\]

Ma trận quay trực giao vì \(c^2+s^2=1\). Nhúng phép quay vào các cặp hàng thích hợp cho phép khử từng phần tử dưới đường chéo. Khi tính bằng máy, việc tính \(r\) cần tránh bình phương gây tràn hoặc hụt trung gian, chẳng hạn dùng một phép tính độ dài hai thành phần ổn định.

Givens có ích khi muốn cập nhật cục bộ hoặc khai thác một mẫu phần tử cụ thể. Householder xử lý cả một phần cột trong một bước và thường thuận lợi cho ma trận đặc.

Không phép biến đổi nào tự bảo đảm luôn giữ nguyên tính thưa của đầu vào. Khử có thể tạo các phần tử khác không mới; thứ tự cột, cấu trúc và cách lưu vẫn ảnh hưởng vùng nhớ và chi phí.

## 18. Java: giải hệ tam giác từ QR đã biết

Mã dưới đây dùng phân rã đã tính tay để giải ví dụ bình phương tối thiểu. Nó minh họa cách sử dụng QR, không phải bộ tìm QR tổng quát.

```java
import java.util.Arrays;

public class QrLeastSquaresExample {
    static double[] backSubstitute(double[][] r, double[] c) {
        int n = c.length;
        if (r.length != n) {
            throw new IllegalArgumentException("Dimensions must match");
        }
        for (double[] row : r) {
            if (row.length != n) {
                throw new IllegalArgumentException("R must be square");
            }
        }

        double[] x = new double[n];
        for (int i = n - 1; i >= 0; i--) {
            if (r[i][i] == 0.0) {
                throw new IllegalArgumentException("R is singular");
            }
            double sum = 0.0;
            for (int j = i + 1; j < n; j++) {
                sum += r[i][j] * x[j];
            }
            x[i] = (c[i] - sum) / r[i][i];
        }
        return x;
    }

    public static void main(String[] args) {
        double s2 = Math.sqrt(2.0);
        double s6 = Math.sqrt(6.0);
        double[][] q = {
            {1.0 / s2, 1.0 / s6},
            {1.0 / s2, -1.0 / s6},
            {0.0, 2.0 / s6}
        };
        double[][] r = {
            {s2, 1.0 / s2},
            {0.0, Math.sqrt(1.5)}
        };
        double[] b = {1.0, 2.0, 0.0};

        double[] c = new double[2];
        for (int j = 0; j < 2; j++) {
            for (int i = 0; i < 3; i++) {
                c[j] += q[i][j] * b[i];
            }
        }
        double[] x = backSubstitute(r, c);
        System.out.println(Arrays.toString(x));
        // Gan [1.6666666666666667, -0.3333333333333333]
    }
}
```

Hàm thế ngược giả sử \(R\) đã là tam giác trên, các mảng và hàng khác `null`, các giá trị hữu hạn. Phép kiểm tra đường chéo bằng 0 chặn phép chia cho 0 trong ví dụ; nó không phải một chính sách xác định hạng số hoặc đánh giá điều kiện tổng quát.

Với dữ liệu thực tế, cần kiểm tra những giả thiết đó, đánh giá các đường chéo nhỏ theo thang phù hợp và tính phần dư trên \(A,b\) gốc. Lời giải tam giác không tự xác nhận phân rã đầu vào đã được tính chính xác.

## 19. Chi phí và cách lưu các phép biến đổi

Với ma trận đặc \(m\times n\), \(m\ge n\), các phương pháp QR thông thường như MGS hoặc Householder có chi phí số học ở mức \(O(mn^2)\). Khi \(m=n\), mức này là \(O(n^3)\).

Nếu đã có QR rút gọn tường minh:

- Tính \(Q^{\mathsf T}b\) cần \(O(mn)\) phép toán.
- Thế ngược với \(R\) cần \(O(n^2)\) phép toán.
- Lưu \(Q\) cần \(mn\) giá trị và lưu \(R\) theo dạng tam giác cần mức \(O(n^2)\).

QR đầy đủ có \(m^2\) phần tử trong \(Q_{\mathrm{full}}\), có thể lớn hơn đáng kể khi \(m\gg n\). Nếu chỉ cần tác động của \(Q\) hoặc \(Q^{\mathsf T}\), lưu các phản xạ Householder thường tránh được việc dựng ma trận vuông lớn này.

Với nhiều vế phải dùng cùng \(A\), có thể tái sử dụng phân rã. Với ma trận thưa, cần phân tích mẫu thưa và fill-in thay vì áp dụng máy móc đánh giá của biểu diễn đặc.

Các mức chi phí trên coi mỗi phép toán số có giá hằng số. Độ chính xác, khả năng song song, bộ nhớ đệm và cấu trúc dữ liệu có thể ảnh hưởng đáng kể đến thời gian thực tế.

## 20. Các kiểm tra xác nhận một QR gần đúng

Với kết quả \(\widehat Q,\widehat R\), cần kiểm tra ít nhất:

\[
E_A=A-\widehat Q\widehat R,
\]

\[
E_Q=\widehat Q^{\mathsf T}\widehat Q-I,
\]

và các phần tử được kỳ vọng bằng 0 dưới đường chéo của \(\widehat R\). Nếu có pivot cột, phần dư tái tạo phải là \(A\Pi-\widehat Q\widehat R\), không phải \(A-\widehat Q\widehat R\).

Chuẩn của \(E_A\) nên được xét tương đối với độ lớn của \(A\), cùng một cách xử lý riêng cho ma trận 0. Tính trực chuẩn là một kiểm tra khác; một kết quả có \(E_A\) nhỏ nhưng \(E_Q\) lớn có thể không dùng được cho các công thức phép chiếu.

Với nghiệm bình phương tối thiểu \(\widehat x\), có thể tính:

\[
r=b-A\widehat x,
\qquad A^{\mathsf T}r.
\]

Phần dư \(r\) không cần nhỏ tuyệt đối nếu dữ liệu vốn không nằm trong không gian cột; điều kiện tối ưu là nó trực giao không gian cột. Ngược lại, phần dư trực giao nhỏ theo sai số số học không tự bảo đảm các hệ số \(\widehat x\) ít nhạy khi bài toán gần thiếu hạng.

Một số khác biệt giữa các phân rã hợp lệ là do dấu đường chéo, cách bổ sung cơ sở hoặc hoán vị. Trước khi so từng phần tử, cần đưa các quy ước về cùng cách hiểu.

## 21. Phân biệt QR với phân rã trị riêng

QR không yêu cầu \(A\) vuông hoặc đối xứng. Nó tách một ma trận thành phần có cột trực chuẩn và phần tam giác trên. Các cột \(Q\) trong QR nói chung không phải vectơ riêng của \(A\).

Phân rã phổ của một ma trận thực đối xứng có dạng:

\[
A=U\Lambda U^{\mathsf T},
\]

với \(\Lambda\) đường chéo chứa trị riêng. Hai dạng giải quyết những yêu cầu khác nhau: QR tạo một cơ sở trực chuẩn theo cấu trúc cột; phân rã phổ tìm các hướng bất biến dưới tác động của ma trận.

Có một thuật toán trị riêng sử dụng lặp QR. Với ma trận vuông, nếu \(A_k=Q_kR_k\), bước lặp là:

\[
A_{k+1}=R_kQ_k=Q_k^{\mathsf T}A_kQ_k.
\]

Đó là một phép tương tự trực giao nên bảo toàn các trị riêng trong số học chính xác. Sự hội tụ cần phân tích và các kỹ thuật bổ sung như dịch; không phải chỉ tính QR một lần là đã tìm được trị riêng.

Giữ rõ mục tiêu của từng phân rã giúp tránh việc dùng các cột trực chuẩn như thể chúng tự động mô tả các hướng riêng hay các thành phần chính của dữ liệu.

## 22. Quy trình phân tích và những nhầm lẫn cần tránh

Một quy trình phù hợp là:

1. Xác định kích thước, hạng kỳ vọng và mục tiêu: tạo cơ sở, chiếu, giải hệ hay bình phương tối thiểu.
2. Chọn dạng QR và ghi rõ kích thước của hai thừa số.
3. Nếu có hoán vị cột, lưu cách ánh xạ giữa thứ tự mới và thứ tự gốc.
4. Dùng một phương pháp phù hợp với độ nhạy và cấu trúc dữ liệu.
5. Kiểm tra cả tái tạo, trực chuẩn và cấu trúc tam giác.
6. Giải bài toán đích, rồi kiểm tra phần dư bằng dữ liệu gốc.

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Cột có độ dài 1 thì đã trực chuẩn | Còn phải trực giao từng cặp |
| QR chỉ tồn tại cho ma trận vuông khả nghịch | QR tồn tại rộng hơn; kích thước và các kết luận về \(R\) phải được nêu rõ |
| \(Q^{\mathsf T}Q=I\) suy ra \(QQ^{\mathsf T}=I\) | Chỉ đúng khi \(Q\) vuông; dạng rút gọn thường cho phép chiếu |
| Gặp phần dư 0 thì vẫn chuẩn hóa bằng phép chia | Đó là dấu hiệu phụ thuộc trong số học chính xác; không được chia cho 0 |
| Các cột \(Q\) luôn là vectơ riêng | Chúng là cơ sở trực chuẩn theo QR, không tự là hướng riêng |
| Bình phương tối thiểu luôn cho nghiệm chính xác của hệ | Nó tối ưu phần dư; phần dư có thể khác 0 |
| Hai QR khác dấu thì một kết quả sai | Có thể chỉ khác quy ước dấu hợp lệ |
| Tái tạo tốt tự chứng minh trực chuẩn tốt | Đây là hai tính chất phải kiểm tra riêng |

## 23. Bài tập tự kiểm tra

### Bài 1: kích thước QR

Với \(A\in\mathbb R^{100\times5}\) hạng cột đầy đủ, kích thước QR rút gọn và đầy đủ là gì?

**Gợi ý lời giải:** Rút gọn: \(Q\) cỡ \(100\times5\), \(R\) cỡ \(5\times5\). Đầy đủ: \(Q\) cỡ \(100\times100\), \(R\) cỡ \(100\times5\), với 95 hàng 0 bên dưới khối tam giác.

### Bài 2: một bước Gram–Schmidt

Với \(a_1=(1,1,0)^{\mathsf T}\), \(a_2=(1,0,1)^{\mathsf T}\), tính \(q_1\), \(r_{12}\) và \(v_2\).

**Gợi ý lời giải:** \(q_1=(1,1,0)^{\mathsf T}/\sqrt2\), \(r_{12}=1/\sqrt2\), \(v_2=(1/2,-1/2,1)^{\mathsf T}\).

### Bài 3: phép chiếu hay đơn vị?

Với \(Q\) cỡ \(3\times2\) có các cột trực chuẩn, \(QQ^{\mathsf T}\) có bằng \(I_3\) không?

**Gợi ý lời giải:** Không. Nó là phép chiếu lên không gian hai chiều sinh bởi các cột, và triệt tiêu hướng trực giao còn lại. \(Q^{\mathsf T}Q\) mới bằng \(I_2\).

### Bài 4: kiểm tra nghiệm bình phương tối thiểu

Với ví dụ xuyên suốt và \(b=(1,2,0)^{\mathsf T}\), kiểm tra \(\widehat x=(5/3,-1/3)^{\mathsf T}\) bằng phần dư.

**Gợi ý lời giải:** \(r=(-1/3,1/3,1/3)^{\mathsf T}\), có \(A^{\mathsf T}r=0\) và \(\|r\|_2=1/\sqrt3\). Nó tối ưu nhưng không làm hệ thỏa chính xác.

### Bài 5: dấu của phân rã

Nếu đổi \(q_2\) thành \(-q_2\), phải đổi phần nào của \(R\) để giữ \(A=QR\)?

**Gợi ý lời giải:** Đổi dấu toàn bộ hàng thứ hai của \(R\). Dùng ma trận đường chéo \(D\) có phần tử thứ hai bằng \(-1\), ta có \((QD)(DR)=QR\) vì \(D^2=I\).

### Bài 6: cột phụ thuộc

Nếu \(a_2=2a_1\), Gram–Schmidt thu được phần dư thứ hai nào? Điều đó có chứng minh QR không tồn tại không?

**Gợi ý lời giải:** Phần dư bằng 0 trong số học chính xác. Không thể chuẩn hóa theo công thức đó, nhưng QR vẫn tồn tại với \(R\) suy biến và một phần bổ sung trực chuẩn thích hợp.

### Bài 7: khôi phục thứ tự biến

Cho \(A\Pi=QR\) và đặt \(x=\Pi z\). Sau khi tìm \(z\), nghiệm theo thứ tự ẩn gốc là gì?

**Gợi ý lời giải:** Là \(x=\Pi z\). Không trả \(z\) trực tiếp nếu hai thứ tự không trùng nhau.

### Bài 8: QR và phương trình chuẩn

Vì sao có thể giải \(R\widehat x=Q^{\mathsf T}b\) mà không lập \(A^{\mathsf T}A\)? Một bất lợi số học của việc lập tích Gram là gì?

**Gợi ý lời giải:** QR tách sai số thành phần trong không gian cột và phần trực giao, nên giải hệ tam giác trực tiếp tối ưu bình phương tối thiểu. Với hạng cột đầy đủ, số điều kiện 2 của \(A^{\mathsf T}A\) bằng bình phương số điều kiện của \(A\).

## 24. Những điểm cần ghi nhớ

QR biểu diễn các cột ban đầu bằng một hệ trực chuẩn và ma trận hệ số tam giác trên. Trong trường hợp cao, hạng cột đầy đủ, QR rút gọn có \(Q^{\mathsf T}Q=I\), \(R\) khả nghịch và cùng không gian cột với \(A\).

Cơ sở trực chuẩn làm tọa độ chiếu trở thành các tích vô hướng. Nhờ đó bình phương tối thiểu được chuyển thành hệ \(Rx=Q^{\mathsf T}b\), với phần dư trực giao không gian cột. Những kết luận về tính duy nhất cần giữ giả thiết hạng; QR vẫn tồn tại ở những trường hợp rộng hoặc thiếu hạng nhưng cần cách diễn giải phù hợp.

Gram–Schmidt giải thích cấu trúc của phân rã, còn MGS, Householder và Givens cung cấp những cách tổ chức phép tính khác nhau. Khi dùng số gần đúng, phải kiểm tra cả khả năng tái tạo, tính trực chuẩn, thứ tự cột và độ nhạy của bài toán đích.
