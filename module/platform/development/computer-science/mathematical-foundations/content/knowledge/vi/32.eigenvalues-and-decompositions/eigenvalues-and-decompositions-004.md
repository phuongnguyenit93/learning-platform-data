# Ma trận đối xứng và định lý phổ

Một ma trận vuông bất kỳ có thể không có đủ vectơ riêng độc lập để chéo hóa, thậm chí không có trị riêng thực. Ma trận thực đối xứng có cấu trúc mạnh hơn: luôn tồn tại một cơ sở trực chuẩn gồm các vectơ riêng. Trong cơ sở đó, phép biến đổi chỉ còn là nhân riêng từng tọa độ với một trị riêng.

Định lý phổ phát biểu chính xác điều này và kết nối hình học, hệ phương trình, tối ưu dạng toàn phương và biểu diễn dữ liệu. Bài học làm việc trên không gian thực \(\mathbb R^n\), sử dụng tích vô hướng Euclid và phân biệt các khẳng định đại số chính xác với việc tính gần đúng trên máy.

## 1. Ma trận đối xứng là gì?

Ma trận \(A\in\mathbb R^{n\times n}\) đối xứng nếu:

\[
\boxed{A^{\mathsf T}=A.}
\]

Theo phần tử, điều kiện này là \(a_{ij}=a_{ji}\) với mọi \(i,j\). Ví dụ:

\[
A=\begin{pmatrix}2&1\\1&2\end{pmatrix}
\]

đối xứng. Ma trận:

\[
B=\begin{pmatrix}2&1\\0&2\end{pmatrix}
\]

không đối xứng vì hai phần tử ngoài đường chéo không bằng nhau.

Ma trận đường chéo thực luôn đối xứng, nhưng ma trận đối xứng không bắt buộc đã là đường chéo. Các phần tử có thể dương, âm hoặc bằng 0. Tính đối xứng không tự bảo đảm khả nghịch hay xác định dương.

Chẳng hạn \(\operatorname{diag}(1,0)\) đối xứng nhưng suy biến; \(\operatorname{diag}(1,-1)\) đối xứng và khả nghịch nhưng có hướng làm dạng toàn phương âm.

## 2. Tích vô hướng giải thích cấu trúc đối xứng

Với \(x,y\in\mathbb R^n\), tích vô hướng là:

\[
\langle x,y\rangle=x^{\mathsf T}y.
\]

Chuẩn Euclid tương ứng là \(\|x\|_2=\sqrt{x^{\mathsf T}x}\). Hai vectơ trực giao khi \(x^{\mathsf T}y=0\).

Nếu \(A\) đối xứng, ta có:

\[
\langle Ax,y\rangle
=(Ax)^{\mathsf T}y
=x^{\mathsf T}A^{\mathsf T}y
=x^{\mathsf T}Ay
=\langle x,Ay\rangle.
\]

Nói cách khác, có thể chuyển phép tác động của \(A\) từ phía này sang phía kia của tích vô hướng. Tính chất này được gọi là tự liên hợp trong không gian thực với tích vô hướng Euclid.

Đây là ý nghĩa đại số quan trọng của đối xứng, vượt ra ngoài việc hai nửa của bảng số trông giống nhau. Nó tạo ra quan hệ trực giao giữa các hướng riêng và bảo đảm các không gian trực giao thích hợp được bảo toàn.

## 3. Nhắc lại trị riêng và vectơ riêng

Một vectơ \(v\ne0\) là vectơ riêng của \(A\) với trị riêng \(\lambda\) nếu:

\[
Av=\lambda v.
\]

Theo hướng \(v\), phép biến đổi chỉ nhân độ lớn với \(|\lambda|\), đồng thời đảo hướng nếu \(\lambda<0\). Nếu \(\lambda=0\), hướng đó bị đưa về vectơ không.

Tập:

\[
E_\lambda=\{v:Av=\lambda v\}
=\operatorname{Null}(A-\lambda I)
\]

là không gian riêng, có chứa vectơ không; những phần tử khác không trong đó mới được gọi là vectơ riêng.

Nhân một vectơ riêng với một số khác 0 vẫn cho vectơ riêng cùng trị riêng. Vì vậy độ dài và dấu của một vectơ riêng không được xác định duy nhất. Có thể chuẩn hóa nó về độ dài 1 khi cần tạo một cơ sở trực chuẩn.

## 4. Các trị riêng khác nhau cho các hướng trực giao

Giả sử \(A\) thực đối xứng và:

\[
Au=\lambda u,\qquad Av=\mu v,
\qquad\lambda\ne\mu.
\]

Tính đối xứng cho:

\[
\lambda u^{\mathsf T}v
=(Au)^{\mathsf T}v
=u^{\mathsf T}Av
=\mu u^{\mathsf T}v.
\]

Suy ra:

\[
(\lambda-\mu)u^{\mathsf T}v=0.
\]

Vì \(\lambda\ne\mu\), ta có \(u^{\mathsf T}v=0\).

Điều kiện hai trị riêng khác nhau là cần cho lập luận này. Hai vectơ bất kỳ trong cùng một không gian riêng không bắt buộc trực giao. Ví dụ với \(A=I_2\), mọi vectơ khác không đều có trị riêng 1; các vectơ \((1,0)\) và \((1,1)\) không trực giao.

Tuy nhiên, trong mỗi không gian riêng có thể chọn một cơ sở trực chuẩn bằng các phép trực chuẩn hóa. Tính trực giao giữa những không gian riêng khác nhau cho phép ghép các cơ sở đó lại mà không phá vỡ trực giao.

## 5. Phát biểu định lý phổ thực

Với mọi ma trận thực đối xứng \(A\in\mathbb R^{n\times n}\), tồn tại một ma trận trực giao \(Q\) và một ma trận đường chéo thực \(\Lambda\) sao cho:

\[
\boxed{A=Q\Lambda Q^{\mathsf T}.}
\]

Ở đây:

\[
Q=\begin{pmatrix}|&&|\\q_1&\cdots&q_n\\|&&|\end{pmatrix},
\qquad
Q^{\mathsf T}Q=QQ^{\mathsf T}=I,
\]

và:

\[
\Lambda=\operatorname{diag}(\lambda_1,\ldots,\lambda_n),
\qquad Aq_i=\lambda_iq_i.
\]

Các cột \(q_i\) là một cơ sở trực chuẩn của \(\mathbb R^n\), và các trị riêng đều là số thực. Biểu thức tương đương là:

\[
Q^{\mathsf T}AQ=\Lambda.
\]

Thuật ngữ **chéo hóa trực giao** nhấn mạnh rằng phép đổi cơ sở dùng ma trận trực giao, nên nghịch đảo của \(Q\) chính là chuyển vị \(Q^{\mathsf T}\).

Chiều ngược lại cũng đúng: nếu một ma trận thực có dạng \(Q\Lambda Q^{\mathsf T}\) với \(Q\) trực giao và \(\Lambda\) đường chéo thực, thì nó đối xứng, vì chuyển vị biểu thức vẫn cho cùng ma trận.

Vì vậy, đối với ma trận thực, đối xứng tương đương với khả năng chéo hóa trực giao trên \(\mathbb R\). Đây là điều kiện mạnh hơn chỉ chéo hóa bằng một ma trận khả nghịch bất kỳ.

## 6. Ý tưởng chứng minh: tìm một hướng rồi xét phần trực giao

Một chứng minh định lý có thể dựa trên tính liên tục, tính compact và quy nạp theo số chiều.

### Bước 1: tìm một vectơ riêng thực đơn vị

Xét hàm:

\[
f(x)=x^{\mathsf T}Ax
\]

trên mặt cầu đơn vị \(\|x\|_2=1\). Mặt cầu trong không gian hữu hạn chiều là compact, còn \(f\) liên tục, nên tồn tại một điểm \(q\) đạt giá trị lớn nhất.

Với mọi vectơ đơn vị \(h\) trực giao \(q\), xét đường đi trên mặt cầu:

\[
x(t)=q\cos t+h\sin t.
\]

Vì \(q\) là điểm cực đại, đạo hàm của \(f(x(t))\) tại \(t=0\) bằng 0. Tính đạo hàm và dùng đối xứng:

\[
\left.\frac{d}{dt}f(x(t))\right|_{t=0}
=2h^{\mathsf T}Aq=0.
\]

Do đó \(Aq\) trực giao mọi hướng vuông góc với \(q\), nên \(Aq\) phải nằm trên đường thẳng sinh bởi \(q\):

\[
Aq=\lambda q,
\qquad\lambda=q^{\mathsf T}Aq\in\mathbb R.
\]

### Bước 2: phần trực giao được bảo toàn

Nếu \(x\perp q\), thì:

\[
q^{\mathsf T}Ax=(Aq)^{\mathsf T}x
=\lambda q^{\mathsf T}x=0.
\]

Vậy \(Ax\perp q\). Không gian \(q^\perp\) có số chiều \(n-1\) và bất biến dưới \(A\).

### Bước 3: quy nạp

Hạn chế của \(A\) trên \(q^\perp\) vẫn tự liên hợp theo tích vô hướng được hạn chế ở đó. Chọn một cơ sở trực chuẩn cho không gian này rồi áp dụng lập luận quy nạp, ta có một cơ sở trực chuẩn gồm các vectơ riêng trong \(q^\perp\).

Ghép thêm \(q\) tạo cơ sở trực chuẩn của toàn bộ \(\mathbb R^n\). Số chiều 1 là trường hợp khởi đầu hiển nhiên. Như vậy chứng minh đồng thời tạo đủ hướng riêng và bảo đảm các trị riêng là thực.

## 7. Một phép chéo hóa cụ thể

Xét:

\[
A=\begin{pmatrix}2&1\\1&2\end{pmatrix}.
\]

Ta có:

\[
A\begin{pmatrix}1\\1\end{pmatrix}
=3\begin{pmatrix}1\\1\end{pmatrix},
\qquad
A\begin{pmatrix}1\\-1\end{pmatrix}
=1\begin{pmatrix}1\\-1\end{pmatrix}.
\]

Chuẩn hóa:

\[
q_1=\frac1{\sqrt2}\begin{pmatrix}1\\1\end{pmatrix},
\qquad
q_2=\frac1{\sqrt2}\begin{pmatrix}1\\-1\end{pmatrix}.
\]

Hai vectơ có độ dài 1 và tích vô hướng bằng 0. Đặt:

\[
Q=\frac1{\sqrt2}\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\qquad
\Lambda=\begin{pmatrix}3&0\\0&1\end{pmatrix}.
\]

Khi đó \(Q^{\mathsf T}Q=I\), \(AQ=Q\Lambda\), nên:

\[
A=Q\Lambda Q^{\mathsf T}.
\]

Không cần triển khai lại mọi phần tử để kiểm tra: các phương trình \(Aq_i=\lambda_iq_i\) cùng tính trực chuẩn đã đủ xác nhận phân rã.

Thứ tự cột của \(Q\) phải khớp thứ tự trị riêng trên đường chéo. Nếu đổi chỗ hai vectơ riêng, phải đổi chỗ hai trị riêng tương ứng.

## 8. Ba bước hình học của phép tác động

Với \(x\in\mathbb R^n\):

\[
Ax=Q\Lambda Q^{\mathsf T}x.
\]

Có thể đọc từ phải sang trái:

1. \(z=Q^{\mathsf T}x\): lấy tọa độ của \(x\) theo các hướng riêng trực chuẩn.
2. \(w=\Lambda z\): nhân tọa độ thứ \(i\) với \(\lambda_i\).
3. \(Qw\): đưa kết quả trở lại hệ tọa độ ban đầu.

Phép đổi cơ sở trực giao bảo toàn tích vô hướng và chuẩn Euclid:

\[
\|Qz\|_2^2=z^{\mathsf T}Q^{\mathsf T}Qz=\|z\|_2^2.
\]

Vì vậy toàn bộ sự co giãn nằm ở các trị riêng. Đổi cơ sở không gây co giãn thêm theo chuẩn Euclid. Ma trận trực giao có thể bao gồm phản xạ, nên không nên gọi mọi phép đổi cơ sở này là một phép quay thuần túy.

Với ví dụ \(2\times2\), hướng \((1,1)\) được kéo dài ba lần; hướng \((1,-1)\) giữ nguyên. Một vectơ bất kỳ được tách thành hai thành phần theo hai hướng đó rồi xử lý riêng.

## 9. Trị riêng lặp không làm mất cơ sở riêng

Ma trận đối xứng vẫn chéo hóa được khi có trị riêng lặp. Không cần mọi trị riêng phân biệt.

Ví dụ đặt \(u=(1,1,1)^{\mathsf T}/\sqrt3\) và:

\[
A=I+uu^{\mathsf T}
=\begin{pmatrix}
4/3&1/3&1/3\\
1/3&4/3&1/3\\
1/3&1/3&4/3
\end{pmatrix}.
\]

Ta có \(Au=2u\). Nếu \(v\perp u\), thì \(uu^{\mathsf T}v=0\), nên \(Av=v\). Vậy trị riêng 2 có một hướng riêng, trị riêng 1 có cả mặt phẳng riêng \(u^\perp\).

Có thể chọn:

\[
q_1=\frac{(1,1,1)^{\mathsf T}}{\sqrt3},
\quad
q_2=\frac{(1,-1,0)^{\mathsf T}}{\sqrt2},
\quad
q_3=\frac{(1,1,-2)^{\mathsf T}}{\sqrt6}.
\]

Ba vectơ trực chuẩn, với các trị riêng tương ứng \(2,1,1\). Có nhiều cách chọn hai hướng trực chuẩn trong mặt phẳng riêng của trị riêng 1; chúng tạo các ma trận \(Q\) khác nhau nhưng cùng mô tả một \(A\).

Với ma trận đối xứng, số chiều mỗi không gian riêng bằng bội đại số của trị riêng đó. Tính chất này ngăn hiện tượng thiếu vectơ riêng khi trị riêng lặp.

Ngược lại, ma trận không đối xứng \(\begin{pmatrix}1&1\\0&1\end{pmatrix}\) có trị riêng 1 lặp hai lần nhưng không gian riêng chỉ một chiều. Nó không chéo hóa được. Trị riêng thực hoặc trị riêng lặp một mình không quyết định kết luận; cấu trúc ma trận là thiết yếu.

## 10. Phân rã thành các phép chiếu trực giao

Khai triển tích theo cột của \(Q\):

\[
\boxed{A=\sum_{i=1}^n\lambda_iq_iq_i^{\mathsf T}.}
\]

Ma trận \(q_iq_i^{\mathsf T}\) chiếu một vectơ lên hướng \(q_i\):

\[
q_iq_i^{\mathsf T}x=(q_i^{\mathsf T}x)q_i.
\]

Các phép chiếu lên những hướng trực giao triệt tiêu lẫn nhau khi hợp thành, và tổng tất cả bằng đơn vị:

\[
\sum_i q_iq_i^{\mathsf T}=I.
\]

Nếu có trị riêng lặp, có thể nhóm theo từng trị riêng phân biệt \(\lambda\):

\[
P_\lambda=\sum_{i:\lambda_i=\lambda}q_iq_i^{\mathsf T},
\qquad
A=\sum_\lambda\lambda P_\lambda.
\]

Khi đó:

\[
P_\lambda^{\mathsf T}=P_\lambda,\quad
P_\lambda^2=P_\lambda,\quad
P_\lambda P_\mu=0\;(\lambda\ne\mu),\quad
\sum_\lambda P_\lambda=I.
\]

Mỗi \(P_\lambda\) là phép chiếu trực giao lên toàn bộ không gian riêng tương ứng. Dù cơ sở trực chuẩn bên trong một không gian riêng có thể thay đổi, phép chiếu lên không gian đó vẫn là cùng một toán tử.

Cách viết này phân biệt điều không duy nhất là lựa chọn vectơ riêng với cấu trúc không gian riêng được xác định bởi ma trận.

## 11. Dạng toàn phương và thương Rayleigh

Dạng toàn phương gắn với \(A\) là:

\[
q(x)=x^{\mathsf T}Ax.
\]

Đặt \(z=Q^{\mathsf T}x\), rồi dùng định lý phổ:

\[
x^{\mathsf T}Ax
=z^{\mathsf T}\Lambda z
=\sum_{i=1}^n\lambda_i z_i^2.
\]

Trong hệ tọa độ riêng, các hạng chéo đã biến mất. Dấu và độ lớn của từng trị riêng mô tả đóng góp của hướng riêng tương ứng.

Với \(x\ne0\), thương Rayleigh là:

\[
R_A(x)=\frac{x^{\mathsf T}Ax}{x^{\mathsf T}x}
=\frac{\sum_i\lambda_i z_i^2}{\sum_i z_i^2}.
\]

Đó là trung bình có trọng số của các trị riêng, với trọng số không âm và tổng bằng 1. Nếu gọi trị riêng nhỏ nhất và lớn nhất là \(\lambda_{\min},\lambda_{\max}\), thì:

\[
\boxed{\lambda_{\min}\le R_A(x)\le\lambda_{\max}.}
\]

Các cận đạt được tại vectơ riêng tương ứng. Tương đương:

\[
\min_{\|x\|_2=1}x^{\mathsf T}Ax=\lambda_{\min},
\qquad
\max_{\|x\|_2=1}x^{\mathsf T}Ax=\lambda_{\max}.
\]

Với ví dụ \(A=\begin{pmatrix}2&1\\1&2\end{pmatrix}\), giá trị trên mặt cầu đơn vị nằm từ 1 đến 3. Hướng \((1,-1)/\sqrt2\) đạt cực tiểu, hướng \((1,1)/\sqrt2\) đạt cực đại.

Giá trị lớn nhất theo thứ tự số học khác với giá trị có trị tuyệt đối lớn nhất. Nếu phổ là \(-10,2\), cực đại của thương Rayleigh là 2, nhưng hướng trị riêng \(-10\) tạo độ co giãn Euclid lớn nhất.

## 12. Xác định dương và nửa xác định dương

Một ma trận thực đối xứng là nửa xác định dương nếu:

\[
x^{\mathsf T}Ax\ge0\quad\text{với mọi }x.
\]

Nó xác định dương nếu:

\[
x^{\mathsf T}Ax>0\quad\text{với mọi }x\ne0.
\]

Nhờ biểu thức \(\sum_i\lambda_i z_i^2\), ta có:

\[
\boxed{A\text{ nửa xác định dương}\iff\lambda_i\ge0\text{ với mọi }i,}
\]

\[
\boxed{A\text{ xác định dương}\iff\lambda_i>0\text{ với mọi }i.}
\]

Nếu có trị riêng âm, chọn vectơ riêng tương ứng sẽ cho dạng toàn phương âm. Nếu mọi trị riêng dương, mọi vectơ khác 0 có ít nhất một tọa độ riêng khác 0, nên tổng chắc chắn dương.

Nếu có cả trị riêng dương và âm, dạng toàn phương nhận cả giá trị dương lẫn âm; ma trận được gọi là không xác định. Một ma trận đối xứng khả nghịch chỉ yêu cầu mọi trị riêng khác 0, không yêu cầu chúng cùng dấu.

Các phần tử riêng lẻ không thay thế được điều kiện phổ. Ma trận \(\begin{pmatrix}1&2\\2&1\end{pmatrix}\) có mọi phần tử dương nhưng trị riêng là 3 và \(-1\), nên không nửa xác định dương. Ngược lại, \(\begin{pmatrix}2&-1\\-1&2\end{pmatrix}\) có phần tử âm nhưng hai trị riêng 1 và 3 đều dương.

Với \(A\) xác định dương, hàm \(f(x)=\tfrac12x^{\mathsf T}Ax-b^{\mathsf T}x\) có gradient \(Ax-b\) và nghiệm cực tiểu duy nhất thỏa \(Ax=b\). Tính dương của các trị riêng bảo đảm mọi hướng đều có độ cong dương, thay vì chỉ quan sát một vài tọa độ.

## 13. Lũy thừa, nghịch đảo và hàm của ma trận

Từ \(Q^{\mathsf T}Q=I\), các thừa số trung gian triệt tiêu khi nhân:

\[
A^k=Q\Lambda^kQ^{\mathsf T},
\qquad k\in\{0,1,2,\ldots\}.
\]

Nếu \(A\) khả nghịch, mọi \(\lambda_i\ne0\) và:

\[
A^{-1}=Q\operatorname{diag}(1/\lambda_1,\ldots,1/\lambda_n)Q^{\mathsf T}.
\]

Với một đa thức \(p\):

\[
p(A)=Q\operatorname{diag}(p(\lambda_1),\ldots,p(\lambda_n))Q^{\mathsf T}.
\]

Có thể mở rộng cách định nghĩa cho một hàm thực được xác định trên toàn bộ các trị riêng:

\[
f(A)=\sum_\lambda f(\lambda)P_\lambda.
\]

Cách viết bằng phép chiếu cho thấy kết quả không phụ thuộc vào lựa chọn cơ sở trực chuẩn bên trong các không gian riêng lặp.

Nếu \(A\) nửa xác định dương, căn bậc hai nửa xác định dương là:

\[
A^{1/2}
=Q\operatorname{diag}(\sqrt{\lambda_1},\ldots,\sqrt{\lambda_n})Q^{\mathsf T}.
\]

Nó đối xứng, nửa xác định dương và có bình phương bằng \(A\). Đây là căn bậc hai nửa xác định dương duy nhất, nhưng không có nghĩa mọi ma trận \(B\) thỏa \(B^2=A\) đều duy nhất. Ví dụ \(I\) và \(-I\) đều có bình phương bằng \(I\).

Nếu có trị riêng âm, công thức lấy căn thực trên phổ không áp dụng. Không thể lấy căn hoặc nghịch đảo tùy ý mà bỏ qua miền xác định và các trị riêng bằng 0.

Định lý phổ cũng cho:

\[
e^{tA}=Q\operatorname{diag}(e^{t\lambda_1},\ldots,e^{t\lambda_n})Q^{\mathsf T}.
\]

Trong một hệ động lực tuyến tính \(x'(t)=Ax(t)\), mỗi thành phần riêng biến đổi theo một thừa số \(e^{t\lambda_i}\). Các hướng riêng giúp phân tích tăng trưởng và suy giảm độc lập.

## 14. Vết, định thức, hạng và chuẩn Euclid

Các trị riêng trong phần này được tính cả số lần lặp. Định lý phổ dẫn đến:

\[
\operatorname{tr}(A)=\sum_i\lambda_i,
\qquad
\det(A)=\prod_i\lambda_i.
\]

Ma trận \(A\) khả nghịch khi và chỉ khi không có trị riêng 0. Hạng bằng số trị riêng khác 0; không gian không là không gian riêng ứng với trị riêng 0.

Chuẩn ma trận cảm sinh từ chuẩn Euclid là:

\[
\|A\|_2=\max_{x\ne0}\frac{\|Ax\|_2}{\|x\|_2}.
\]

Với \(A\) đối xứng:

\[
\boxed{\|A\|_2=\max_i|\lambda_i|.}
\]

Thật vậy, đặt \(x=Qz\):

\[
\|Ax\|_2^2=\sum_i\lambda_i^2z_i^2
\le\left(\max_i|\lambda_i|\right)^2\sum_i z_i^2.
\]

Chọn một vectơ riêng có trị tuyệt đối trị riêng lớn nhất sẽ đạt cận. Nếu \(A\) khả nghịch:

\[
\kappa_2(A)=\|A\|_2\|A^{-1}\|_2
=\frac{\max_i|\lambda_i|}{\min_i|\lambda_i|}.
\]

Với ma trận xác định dương, có thể bỏ dấu giá trị tuyệt đối và viết \(\lambda_{\max}/\lambda_{\min}\). Nếu \(\lambda_{\min}\) dương nhưng rất nhỏ so với \(\lambda_{\max}\), hệ có thể nhạy với nhiễu dù ma trận đối xứng và khả nghịch.

Với một ma trận không đối xứng tổng quát, chuẩn 2 không nhất thiết bằng trị tuyệt đối trị riêng lớn nhất. Điều kiện cấu trúc trong công thức là cần thiết.

## 15. Ma trận Gram, hiệp phương sai và ý tưởng PCA

Với một ma trận thực bất kỳ \(X\):

\[
G=X^{\mathsf T}X
\]

luôn đối xứng, vì \(G^{\mathsf T}=G\). Nó cũng nửa xác định dương:

\[
v^{\mathsf T}Gv=(Xv)^{\mathsf T}(Xv)=\|Xv\|_2^2\ge0.
\]

Vì vậy mọi trị riêng của \(G\) không âm. Nhưng có thể có trị riêng 0 khi các cột của \(X\) phụ thuộc tuyến tính; đối xứng nửa xác định dương không tự đồng nghĩa khả nghịch.

Giả sử \(X\in\mathbb R^{m\times n}\), \(m\ge2\), lưu \(m\) mẫu theo hàng và đã trừ trung bình của từng đặc trưng. Ma trận hiệp phương sai mẫu là:

\[
\Sigma=\frac1{m-1}X^{\mathsf T}X.
\]

Với hướng đơn vị \(w\), các tọa độ chiếu của mẫu lên hướng đó là \(Xw\), và phương sai mẫu của chúng là:

\[
\frac1{m-1}\|Xw\|_2^2=w^{\mathsf T}\Sigma w.
\]

Theo thương Rayleigh, hướng đạt phương sai lớn nhất là một vectơ riêng ứng với trị riêng lớn nhất của \(\Sigma\). Chọn các hướng tiếp theo trực giao với những hướng đã chọn dẫn đến ý tưởng các thành phần chính trong PCA.

Nếu một trị riêng lặp, những hướng cụ thể trong không gian riêng tương ứng không được xác định duy nhất; không gian đó mới là đối tượng ổn định về mặt mô tả đại số. Việc đổi thang đo đặc trưng cũng có thể làm thay đổi hiệp phương sai và những hướng chính.

Định lý phổ giải thích vì sao có thể chọn những trục chính trực chuẩn. Việc tính thực tế có thể dùng phân rã trị riêng hoặc SVD tùy biểu diễn dữ liệu và thuật toán; không bắt buộc phải lập \(X^{\mathsf T}X\) chỉ vì công thức giải thích sử dụng ma trận này.

## 16. Một ứng dụng rời rạc: Laplacian đồ thị

Xét đồ thị vô hướng đơn với ma trận kề \(W\), trong đó \(w_{ij}=1\) khi có cạnh và 0 khi không có. Vì đồ thị vô hướng, \(W\) đối xứng. Đặt \(D\) là ma trận đường chéo chứa bậc các đỉnh và:

\[
L=D-W.
\]

Ma trận \(L\) gọi là Laplacian của đồ thị, đối xứng và thỏa:

\[
x^{\mathsf T}Lx
=\sum_{\{i,j\}\in E}(x_i-x_j)^2\ge0,
\]

trong đó mỗi cạnh vô hướng được tính một lần. Vì vậy các trị riêng của \(L\) đều không âm.

Vectơ toàn 1 thỏa \(L\mathbf1=0\). Tổng bình phương ở trên bằng 0 khi và chỉ khi các giá trị \(x_i\) bằng nhau trên hai đầu mọi cạnh. Tức là \(x\) phải hằng trên từng thành phần liên thông.

Do đó số chiều không gian riêng của trị riêng 0 bằng số thành phần liên thông. Định lý phổ nối một tính chất tổ hợp của đồ thị với cấu trúc trị riêng của ma trận.

Ví dụ đồ thị có hai thành phần độc lập có thể được đổi thứ tự đỉnh để Laplacian thành đường chéo khối. Mỗi khối liên thông cung cấp một hướng riêng bằng 0. Cấu trúc khối và cấu trúc phổ cùng mô tả sự tách rời của các nhóm đỉnh.

## 17. Java: dùng một phân rã đã biết

Đoạn mã sau minh họa ba bước \(x\mapsto Q^{\mathsf T}x\mapsto\Lambda Q^{\mathsf T}x\mapsto Q\Lambda Q^{\mathsf T}x\) cho ma trận ví dụ. Nó không phải thuật toán tìm trị riêng tổng quát.

```java
import java.util.Arrays;

public class SymmetricSpectralExample {
    public static void main(String[] args) {
        double scale = 1.0 / Math.sqrt(2.0);
        double[][] q = {
            {scale, scale},
            {scale, -scale}
        };
        double[] eigenvalues = {3.0, 1.0};
        double[] x = {2.0, -1.0};

        double[] coordinates = new double[2];
        for (int j = 0; j < 2; j++) {
            for (int i = 0; i < 2; i++) {
                coordinates[j] += q[i][j] * x[i];
            }
        }

        double[] scaled = new double[2];
        for (int j = 0; j < 2; j++) {
            scaled[j] = eigenvalues[j] * coordinates[j];
        }

        double[] reconstructed = new double[2];
        for (int i = 0; i < 2; i++) {
            for (int j = 0; j < 2; j++) {
                reconstructed[i] += q[i][j] * scaled[j];
            }
        }

        double[] direct = {
            2.0 * x[0] + x[1],
            x[0] + 2.0 * x[1]
        };

        System.out.println(Arrays.toString(reconstructed));
        // Gan [3.0, 0.0], co the co sai so lam tron.
        System.out.println(Arrays.toString(direct));
        // [3.0, 0.0]
    }
}
```

Vòng lặp đầu dùng cột \(j\) của \(Q\) để tính \(q_j^{\mathsf T}x\); đó là nhân với \(Q^{\mathsf T}\), không phải \(Q\) trong trường hợp tổng quát. Ma trận \(Q\) của ví dụ tình cờ cũng đối xứng, nhưng cách viết vòng lặp vẫn giữ đúng vai trò chỉ số.

Các cột và các trị riêng phải khớp nhau. Nếu đổi dấu một cột của \(Q\), tọa độ theo hướng đó cũng đổi dấu, nên tác động tổng thể không thay đổi. Nếu đổi thứ tự cột nhưng giữ nguyên thứ tự trị riêng, kết quả có thể sai.

## 18. Kiểm tra một kết quả tính gần đúng

Một thuật toán số có thể trả về \(\widehat Q\), \(\widehat\Lambda\). Có ít nhất ba nhóm phần dư cần xét:

\[
R=A\widehat Q-\widehat Q\widehat\Lambda,
\]

\[
E=\widehat Q^{\mathsf T}\widehat Q-I,
\]

\[
F=A-\widehat Q\widehat\Lambda\widehat Q^{\mathsf T}.
\]

\(R\) đo mức thỏa các phương trình riêng, \(E\) đo sai lệch trực chuẩn, còn \(F\) đo sai lệch tái tạo. Các chuẩn phần dư nên được xét theo thang đo của dữ liệu và độ chính xác cần có, không chỉ một ngưỡng tuyệt đối dùng cho mọi ma trận.

Một cặp gần đúng \((\widehat\lambda,\widehat q)\), với \(\|\widehat q\|_2=1\), có phần dư:

\[
r=A\widehat q-\widehat\lambda\widehat q.
\]

Đối với \(A\) đối xứng, tồn tại một trị riêng thật \(\lambda_i\) sao cho:

\[
|\lambda_i-\widehat\lambda|\le\|r\|_2.
\]

Để thấy điều đó, khai triển \(\widehat q=\sum_i c_iq_i\), \(\sum_i c_i^2=1\). Khi đó:

\[
\|r\|_2^2=\sum_i c_i^2(\lambda_i-\widehat\lambda)^2
\ge\min_i|\lambda_i-\widehat\lambda|^2.
\]

Nhưng phần dư nhỏ không tự bảo đảm một vectơ riêng riêng lẻ gần một vectơ đã chọn trước. Nếu các trị riêng rất gần nhau hoặc lặp, các hướng bên trong không gian liên quan có thể xoay mạnh dưới nhiễu nhỏ. Cần xét khoảng cách giữa các trị riêng hoặc so sánh cả không gian con.

Khi so kết quả từ hai lần tính, vectơ riêng khác dấu vẫn tương đương. Với trị riêng lặp, chỉ so từng cột có thể báo khác dù cả hai cơ sở đều đúng. Có thể so các phép chiếu lên không gian riêng để tránh phụ thuộc vào một cách chọn cơ sở cụ thể.

## 19. Phạm vi của định lý và cách dùng tính đối xứng

Ma trận thực không đối xứng không được bảo đảm có phân rã trực giao thực dạng \(Q\Lambda Q^{\mathsf T}\). Một ma trận quay phẳng góc 90 độ:

\[
R=\begin{pmatrix}0&-1\\1&0\end{pmatrix}
\]

không có trị riêng thực. Đây là phản ví dụ cho việc áp dụng định lý phổ thực cho mọi ma trận vuông.

Nếu một ma trận \(B\) bất kỳ không đối xứng, có thể tách:

\[
B=S+K,
\qquad
S=\frac{B+B^{\mathsf T}}2,
\quad
K=\frac{B-B^{\mathsf T}}2.
\]

Trong số thực, \(x^{\mathsf T}Kx=0\), nên \(x^{\mathsf T}Bx=x^{\mathsf T}Sx\). Vì thế phần đối xứng quyết định dạng toàn phương. Tuy nhiên, thay \(B\) bằng \(S\) thường thay đổi ánh xạ \(Bx\), hệ phương trình và các trị riêng. Không được coi đó chỉ là thay cách trình bày.

Nếu dữ liệu về lý thuyết đối xứng nhưng có sai lệch nhỏ do làm tròn, lấy trung bình hai nửa có thể là một lựa chọn mô hình hóa có chủ đích. Cần nêu rõ đã sửa dữ liệu và kiểm tra mức thay đổi; không tự làm với mọi ma trận gần đối xứng.

Trong không gian phức, khái niệm tương ứng là ma trận Hermite \(A^*=A\), với \(^*\) là chuyển vị liên hợp. Định lý phổ khi đó dùng ma trận unitary và vẫn có trị riêng thực. Một ma trận phức chỉ thỏa \(A^{\mathsf T}=A\) chưa đáp ứng điều kiện Hermite.

Cũng cần phân biệt trị riêng và giá trị kỳ dị. Với ma trận thực đối xứng, các giá trị kỳ dị là \(|\lambda_i|\), không phải luôn là \(\lambda_i\). Chúng trùng với các trị riêng không âm khi ma trận nửa xác định dương.

## 20. Quy trình phân tích một ma trận đối xứng

Có thể thực hiện theo trình tự:

1. Xác nhận ma trận thực, vuông và đối xứng theo mô hình chính xác hoặc theo chính sách dữ liệu đã nêu.
2. Tìm các trị riêng và không gian riêng bằng phép tính phù hợp với kích thước, cấu trúc của ma trận.
3. Chọn cơ sở trực chuẩn trong mỗi không gian riêng, rồi ghép thành \(Q\).
4. Sắp trị riêng theo một quy ước rõ ràng và giữ thứ tự cột tương ứng.
5. Kiểm tra \(AQ=Q\Lambda\), \(Q^{\mathsf T}Q=I\) và khả năng tái tạo \(A\).
6. Dùng phổ để trả lời câu hỏi đích: dấu dạng toàn phương, khả nghịch, hướng biến thiên hay tác động của lũy thừa.
7. Khi tính gần đúng, đánh giá phần dư, độ tách trị riêng và ý nghĩa của các trị riêng gần 0.

Với ma trận đặc lớn, tìm toàn bộ các vectơ riêng có chi phí và lượng lưu trữ đáng kể. Với ma trận thưa và chỉ cần một số hướng, các thuật toán dựa trên phép nhân ma trận–vectơ có thể tránh dựng mọi thành phần của phân rã. Phát biểu tồn tại của định lý không yêu cầu mọi ứng dụng phải tính toàn bộ \(Q\).

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Đối xứng thì mọi phần tử hoặc trị riêng đều dương | Đối xứng chỉ bảo đảm phổ thực và cơ sở riêng trực chuẩn |
| Có trị riêng lặp thì không chéo hóa được | Ma trận đối xứng vẫn luôn chéo hóa trực giao |
| Mọi vectơ riêng đều trực giao với nhau | Chỉ tự động với các trị riêng khác nhau; trong cùng không gian riêng cần chọn cơ sở |
| Ma trận trực giao trong phân rã luôn là phép quay | Nó có thể gồm phản xạ |
| \(Q\) là duy nhất | Có tự do về dấu, thứ tự và cơ sở của không gian riêng lặp |
| Trị riêng lớn nhất luôn tạo độ kéo dài lớn nhất | Độ kéo dài Euclid phụ thuộc trị tuyệt đối |
| Tái tạo gần đúng đủ thay mọi kiểm tra khác | Cần xét đúng mục tiêu, phương trình riêng, trực chuẩn và thang sai số |
| Một ma trận gần đối xứng có thể được sửa tùy ý | Đối xứng hóa thay dữ liệu và cần có lý do mô hình |

## 21. Bài tập tự kiểm tra

### Bài 1: nhận biết đối xứng

Các ma trận \(\begin{pmatrix}2&-1\\-1&5\end{pmatrix}\), \(\begin{pmatrix}2&1\\0&2\end{pmatrix}\) có đối xứng không? Có thể áp dụng trực tiếp định lý phổ thực cho cả hai không?

**Gợi ý lời giải:** Ma trận đầu đối xứng, ma trận sau không đối xứng. Chỉ ma trận đầu đáp ứng giả thiết của định lý đang xét; ma trận sau có thể cần phân tích riêng, không được suy ra từ định lý này.

### Bài 2: kiểm tra phân rã

Với \(A=\begin{pmatrix}2&1\\1&2\end{pmatrix}\), xác nhận các vectơ \((1,1)/\sqrt2\), \((1,-1)/\sqrt2\) là trực chuẩn và tìm trị riêng tương ứng.

**Gợi ý lời giải:** Mỗi vectơ có độ dài 1, tích vô hướng bằng 0; các trị riêng tương ứng là 3 và 1. Đặt chúng làm cột tạo \(A=Q\operatorname{diag}(3,1)Q^{\mathsf T}\).

### Bài 3: dạng toàn phương trên mặt cầu

Với ma trận ở bài 2, tìm giá trị nhỏ nhất, lớn nhất của \(x^{\mathsf T}Ax\) khi \(\|x\|_2=1\).

**Gợi ý lời giải:** Nhỏ nhất 1, lớn nhất 3, đạt trên các hướng riêng tương ứng. Cả hai dấu của một vectơ riêng đơn vị đều đạt cùng giá trị.

### Bài 4: ma trận có trị riêng âm

Một ma trận thực đối xứng có phổ \((-4,1,2)\). Nó có khả nghịch, xác định dương không? Chuẩn 2 là bao nhiêu?

**Gợi ý lời giải:** Khả nghịch vì không có trị riêng 0. Không xác định dương, cũng không nửa xác định dương, vì có trị riêng âm. Chuẩn 2 bằng 4, không phải trị riêng lớn nhất là 2.

### Bài 5: trị riêng lặp

Với \(A=I+uu^{\mathsf T}\), \(\|u\|_2=1\), chứng minh \(u\) có trị riêng 2, còn mọi vectơ khác không trực giao với \(u\) có trị riêng 1.

**Gợi ý lời giải:** \(Au=u+u(u^{\mathsf T}u)=2u\). Nếu \(u^{\mathsf T}v=0\), thì \(Av=v\). Lựa chọn cơ sở trực chuẩn trong \(u^\perp\) không duy nhất nhưng không gian riêng này cố định.

### Bài 6: ma trận Gram

Vì sao \(X^{\mathsf T}X\) không thể có trị riêng âm trong số học chính xác? Nó có bắt buộc khả nghịch không?

**Gợi ý lời giải:** Dạng toàn phương bằng \(\|Xv\|_2^2\ge0\), nên các trị riêng không âm. Nếu các cột của \(X\) phụ thuộc tuyến tính, tồn tại \(v\ne0\) với \(Xv=0\), nên Gram suy biến.

### Bài 7: căn bậc hai phổ

Nếu \(A=Q\operatorname{diag}(4,0,9)Q^{\mathsf T}\), hãy viết căn bậc hai nửa xác định dương của \(A\). Có tồn tại nghịch đảo thông thường của \(A\) không?

**Gợi ý lời giải:** Căn là \(Q\operatorname{diag}(2,0,3)Q^{\mathsf T}\). Không có nghịch đảo vì có trị riêng 0.

### Bài 8: Laplacian và liên thông

Một Laplacian của đồ thị vô hướng đơn có không gian riêng ứng với trị riêng 0 ba chiều. Đồ thị có bao nhiêu thành phần liên thông?

**Gợi ý lời giải:** Có ba thành phần liên thông. Vectơ trong không gian không là các vectơ hằng trên từng thành phần, với ba giá trị độc lập.

### Bài 9: kết quả vectơ riêng khác dấu

Hai chương trình trả về \(q\) và \(-q\) cho cùng một trị riêng. Chỉ từ khác biệt đó có thể kết luận một chương trình sai không?

**Gợi ý lời giải:** Không. Cả hai thỏa cùng phương trình riêng, và \(qq^{\mathsf T}=(-q)(-q)^{\mathsf T}\). Với trị riêng lặp, ngay cả các cột không chỉ khác dấu vẫn có thể là các cơ sở đúng của cùng không gian riêng.

## 22. Những điểm cần ghi nhớ

Ma trận thực đối xứng luôn có một cơ sở trực chuẩn gồm các vectơ riêng và một phân rã \(A=Q\Lambda Q^{\mathsf T}\) với phổ thực. Trong hệ tọa độ riêng, phép tác động, dạng toàn phương và các hàm của ma trận được mô tả theo từng trị riêng.

Dấu của phổ quyết định tính xác định dương, trị riêng 0 quyết định tính suy biến, còn trị tuyệt đối của phổ quyết định độ kéo dài Euclid. Các phép chiếu lên không gian riêng mô tả cấu trúc không phụ thuộc một lựa chọn cơ sở cụ thể.

Định lý phổ giải thích các hướng chính của hiệp phương sai và cấu trúc không gian không của Laplacian đồ thị. Khi tính trên máy, cần giữ đúng giả thiết đối xứng, ghép đúng trị riêng với vectơ riêng và đánh giá phần dư cùng sự không duy nhất của các hướng riêng.
