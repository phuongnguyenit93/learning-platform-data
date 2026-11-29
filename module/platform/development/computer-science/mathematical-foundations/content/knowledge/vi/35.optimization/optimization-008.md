# Điều kiện KKT và các giả thiết chính quy

Trong tối ưu không ràng buộc, một cực tiểu trơn ở điểm trong phải có gradient bằng không. Khi có ràng buộc, gradient mục tiêu có thể khác không: mọi hướng giảm trực tiếp có thể bị miền khả thi ngăn lại. Điều kiện Karush–Kuhn–Tucker, viết tắt là **KKT**, mô tả sự cân bằng giữa gradient mục tiêu và gradient các ràng buộc.

Tuy nhiên, KKT không tự là một phép thử tối ưu toàn cục cho mọi bài toán. Tính cần của nó phụ thuộc các giả thiết chính quy; tính đủ có thể đến từ cấu trúc lồi hoặc những điều kiện cấp hai bổ sung. Việc ghi đúng quy ước dấu và kiểm tra đúng giả thiết là một phần của lập luận.

## 1. Dạng bài toán và quy ước dấu

Xét bài toán cực tiểu

\[
\begin{aligned}
\min_{x\in\mathbb R^n}\quad &f(x)\\
\text{với}\quad &g_i(x)\le0,\qquad i=1,\ldots,m,\\
&h_j(x)=0,\qquad j=1,\ldots,p.
\end{aligned}
\]

Giả sử các hàm có đạo hàm liên tục trong một miền mở chứa những điểm đang xét. Tập khả thi là

\[
C=\{x:g_i(x)\le0\ \forall i,\ h_j(x)=0\ \forall j\}.
\]

Trong toàn bài:

- Bất đẳng thức luôn viết dạng \(g_i\le0\).
- Hệ số nhân bất đẳng thức \(\lambda_i\ge0\).
- Hệ số nhân đẳng thức \(\nu_j\in\mathbb R\), không bị giới hạn dấu.

Nếu ràng buộc ban đầu viết \(q(x)\ge0\), cần chuyển thành \(-q(x)\le0\) trước khi dùng các công thức dưới đây.

Hàm Lagrange là

\[
\boxed{
\mathcal L(x,\lambda,\nu)
=f(x)+\sum_{i=1}^{m}\lambda_i g_i(x)
+\sum_{j=1}^{p}\nu_j h_j(x).}
\]

Giữ nhất quán quy ước dấu giúp tránh gán sai dấu cho hệ số nhân hoặc diễn giải sai ảnh hưởng của ràng buộc.

## 2. Bốn nhóm điều kiện KKT

Một bộ \((x_*,\lambda_*,\nu_*)\) thỏa KKT nếu có đủ bốn nhóm sau.

### 2.1. Khả thi nguyên thủy

\[
g_i(x_*)\le0,\qquad h_j(x_*)=0.
\]

Điểm cần thỏa các ràng buộc của bài toán gốc.

### 2.2. Khả thi đối ngẫu theo dấu

\[
\lambda_{*,i}\ge0.
\]

Không áp điều kiện không âm cho \(\nu_*\).

### 2.3. Dừng của hàm Lagrange

\[
\boxed{
\nabla f(x_*)+
\sum_i\lambda_{*,i}\nabla g_i(x_*)+
\sum_j\nu_{*,j}\nabla h_j(x_*)=0.}
\]

Tương đương \(\nabla_x\mathcal L(x_*,\lambda_*,\nu_*)=0\). Đạo hàm ở đây lấy theo biến quyết định \(x\), với các hệ số nhân được giữ cố định.

### 2.4. Bù trừ bổ sung

\[
\boxed{\lambda_{*,i}g_i(x_*)=0\quad\text{với mọi }i.}
\]

Mỗi ràng buộc bất đẳng thức có ít nhất một trong hai yếu tố bằng không: hệ số nhân hoặc độ dư của ràng buộc. Không thay điều kiện tích này bằng yêu cầu cả hai đều bằng không.

## 3. Tập ràng buộc hoạt động

Tại một điểm khả thi \(x\), đặt

\[
I(x)=\{i:g_i(x)=0\}.
\]

Đây là tập các bất đẳng thức **hoạt động**, tức chạm biên tại điểm đó. Nếu \(g_i(x)<0\), ràng buộc không hoạt động.

Bù trừ bổ sung cho ngay:

\[
g_i(x_*)<0\implies\lambda_{*,i}=0.
\]

Vì vậy, chỉ các ràng buộc hoạt động mới có thể đóng góp hệ số nhân khác không trong phương trình dừng.

Chiều ngược không đúng: hoạt động không bắt buộc hệ số nhân dương. Ví dụ,

\[
\min_x x^2\quad\text{với }-x\le0
\]

có nghiệm \(x_*=0\). Ràng buộc hoạt động, nhưng điều kiện dừng là \(2x_* -\lambda=0\), nên \(\lambda=0\).

Yêu cầu \(\lambda_i>0\) với mọi ràng buộc hoạt động được gọi là một tính chất bù trừ nghiêm ngặt; đó là điều kiện bổ sung, không phải một phần bắt buộc của KKT thông thường.

## 4. Trực giác hình học của phương trình dừng

Không có ràng buộc, gradient khác không tạo một hướng giảm \(-\nabla f\). Có ràng buộc, hướng này có thể đi ra ngoài miền khả thi.

Gradient \(\nabla g_i\) tại một biên chính quy chỉ về phía làm tăng \(g_i\), tức phía vi phạm \(g_i\le0\). Hệ số nhân không âm cho phép các pháp tuyến ràng buộc hoạt động cùng cân bằng gradient mục tiêu:

\[
-\nabla f(x_*)
=\sum_{i\in I(x_*)}\lambda_{*,i}\nabla g_i(x_*)
+\sum_j\nu_{*,j}\nabla h_j(x_*).
\]

Đẳng thức ràng buộc cho phép hệ số hai dấu vì hai phía của một mặt đẳng thức đều không phải chuyển động tự do trong miền.

Giả thiết chính quy bảo đảm các gradient mô tả đủ tốt hình học của tập khả thi gần điểm đang xét. Nếu ràng buộc bị phẳng bậc nhất hoặc biểu diễn suy biến, các gradient có thể bỏ sót những giới hạn thật của chuyển động.

## 5. Ví dụ một biến: nghiệm ở biên và hệ số nhân

Xét

\[
\min_x f(x)=(x-2)^2,
\qquad g(x)=x-1\le0.
\]

Miền khả thi là \(x\le1\). Nghiệm không ràng buộc \(2\) không khả thi; nghiệm của bài toán là \(x_*=1\), giá trị \(1\).

Hàm Lagrange:

\[
\mathcal L(x,\lambda)=(x-2)^2+\lambda(x-1).
\]

KKT cho

\[
x\le1,\qquad\lambda\ge0,
\]

\[
2(x-2)+\lambda=0,
\qquad\lambda(x-1)=0.
\]

Nếu ràng buộc không hoạt động, \(\lambda=0\), điều kiện dừng cho \(x=2\), không khả thi. Do đó phải có \(x=1\), và phương trình dừng cho \(\lambda=2\).

Kiểm tra đủ cả bốn nhóm:

\[
g(1)=0,
\quad\lambda=2\ge0,
\quad2(1-2)+2=0,
\quad2\cdot0=0.
\]

Gradient mục tiêu tại nghiệm là \(-2\), không bằng không. Nó được cân bằng bởi gradient ràng buộc nhân với \(\lambda=2\).

## 6. Khi nào KKT là điều kiện cần?

Với bài toán khả vi, nếu \(x_*\) là cực tiểu địa phương và một **điều kiện chính quy ràng buộc** phù hợp được thỏa mãn tại đó, thì tồn tại các hệ số nhân để \((x_*,\lambda_*,\nu_*)\) thỏa KKT.

Cấu trúc logic là

\[
\boxed{\text{Cực tiểu địa phương + chính quy}
\implies\text{tồn tại hệ số nhân KKT}.}
\]

Điều này không nói rằng mọi nghiệm của hệ KKT đều là cực tiểu. Trong trường hợp không có ràng buộc, KKT trở thành \(\nabla f=0\); hàm \(-x^2\) tại \(0\) đã cho một điểm KKT là cực đại.

Cũng không được bỏ chính quy rồi kết luận một điểm không thỏa KKT chắc chắn không tối ưu. Các ví dụ suy biến ở những mục sau cho thấy chiều cần có thể thất bại.

## 7. LICQ: các gradient hoạt động độc lập tuyến tính

Điều kiện **LICQ**, từ *Linear Independence Constraint Qualification*, tại điểm khả thi \(x_*\) yêu cầu tập vectơ

\[
\{\nabla g_i(x_*):i\in I(x_*)\}
\cup\{\nabla h_j(x_*):j=1,\ldots,p\}
\]

độc lập tuyến tính.

Chỉ lấy các bất đẳng thức hoạt động; những ràng buộc đang có độ dư âm không tham gia kiểm tra này.

Dưới giả thiết khả vi thích hợp, LICQ tại cực tiểu địa phương bảo đảm tồn tại hệ số nhân KKT. Hơn nữa, các hệ số nhân tại một điểm KKT như vậy là duy nhất: phương trình dừng biểu diễn \(-\nabla f\) qua một tập gradient độc lập, còn các hệ số của bất đẳng thức không hoạt động đều bằng không.

Nếu có quá nhiều ràng buộc hoạt động hoặc ràng buộc trùng lặp, LICQ có thể thất bại. Điều đó chỉ làm mất khả năng viện dẫn điều kiện đủ chính quy này; không tự chứng minh bài toán không có nghiệm hay không có hệ số nhân.

## 8. MFCQ: có hướng đi vào trong các bất đẳng thức hoạt động

Điều kiện **MFCQ**, từ *Mangasarian–Fromovitz Constraint Qualification*, tại \(x_*\) yêu cầu:

1. Các gradient đẳng thức \(\nabla h_j(x_*)\) độc lập tuyến tính.
2. Tồn tại vectơ \(d\) sao cho

\[
\nabla h_j(x_*)^Td=0\quad\forall j,
\]

\[
\nabla g_i(x_*)^Td<0\quad\forall i\in I(x_*).
\]

Hướng \(d\) giữ các đẳng thức đến bậc nhất và đi nghiêm ngặt vào phía trong của mọi bất đẳng thức hoạt động đến bậc nhất.

MFCQ cũng đủ để có tính cần của KKT tại cực tiểu địa phương. LICQ kéo theo MFCQ, nhưng chiều ngược không đúng. Khi các gradient hoạt động độc lập, ta có thể giải một hệ tuyến tính để gán các tích vô hướng bằng \(0\) cho đẳng thức và bằng \(-1\) cho các bất đẳng thức hoạt động.

### Ví dụ MFCQ đúng nhưng LICQ sai

Xét

\[
\min_x x,
\qquad -x\le0,\quad -2x\le0.
\]

Miền là \(x\ge0\), nghiệm \(x_*=0\). Hai gradient hoạt động \(-1,-2\) phụ thuộc tuyến tính, nên LICQ sai. Nhưng chọn \(d=1\) cho cả hai tích vô hướng âm, nên MFCQ đúng.

Điều kiện dừng là

\[
1-\lambda_1-2\lambda_2=0,
\qquad\lambda_1,\lambda_2\ge0.
\]

Có nhiều hệ số nhân, chẳng hạn \((1,0)\) hoặc \((0,1/2)\). Nghiệm nguyên thủy vẫn duy nhất. Tính duy nhất của điểm tối ưu và tính duy nhất của hệ số nhân là hai vấn đề khác nhau.

## 9. Phản ví dụ khi thiếu chính quy

Xét

\[
\min_x x,
\qquad x^2\le0.
\]

Miền khả thi chỉ có \(x=0\), nên điểm này chắc chắn là nghiệm toàn cục. Nhưng tại đó,

\[
f'(0)=1,\qquad g'(0)=0.
\]

Phương trình dừng KKT sẽ là

\[
1+\lambda\cdot0=0,
\]

không thể thỏa mãn với bất kỳ \(\lambda\). LICQ thất bại vì gradient hoạt động bằng không. MFCQ cũng thất bại vì không có hướng làm \(0\cdot d<0\).

Gradient ràng buộc không thấy rằng miền thật chỉ còn một điểm. Đây là lỗi của mô hình hóa bậc nhất tại điểm suy biến, không phải bằng chứng điểm đó chưa tối ưu.

### Cách biểu diễn cùng một miền có thể ảnh hưởng chính quy

Bài toán \(\min -x\) với \(x\le0\) có nghiệm \(0\), và KKT cho \(\lambda=1\).

Nếu viết cùng miền bằng \(x^3\le0\), gradient ràng buộc tại \(0\) bằng không. Phương trình dừng trở thành \(-1+\lambda\cdot0=0\), nên không có hệ số nhân KKT.

Điểm \(x=-1\) vẫn thỏa bất đẳng thức nghiêm ngặt \(x^3<0\). Ví dụ này cũng cảnh báo rằng chỉ có một điểm khả thi nghiêm ngặt chưa đủ để viện dẫn kết quả Slater ngoài phạm vi bài toán lồi.

## 10. Điều kiện Fritz John giải thích hệ số bất thường

Một dạng điều kiện cần tổng quát hơn cho cực tiểu địa phương trơn cho phép thêm hệ số mục tiêu \(\alpha\ge0\):

\[
\alpha\nabla f(x_*)+
\sum_i\lambda_i\nabla g_i(x_*)+
\sum_j\nu_j\nabla h_j(x_*)=0,
\]

cùng khả thi, \(\lambda_i\ge0\), bù trừ bổ sung, và các hệ số \((\alpha,\lambda,\nu)\) không đồng thời bằng không. Đây là điều kiện Fritz John.

Nếu \(\alpha>0\), chia các hệ số cho \(\alpha\) sẽ đưa hệ số mục tiêu về \(1\), thu được KKT. Trường hợp \(\alpha=0\) gọi là bất thường: phương trình có thể được thỏa chỉ bằng thông tin ràng buộc mà không cân bằng gradient mục tiêu.

Trong ví dụ \(\min x\), \(x^2\le0\), có thể chọn \(\alpha=0\), \(\lambda=1\). Phương trình cần tổng quát đúng nhưng không thể chuẩn hóa thành KKT.

Một vai trò của các điều kiện chính quy như MFCQ là loại trừ cấu hình bất thường này, cho phép dùng hệ số mục tiêu bằng \(1\).

## 11. Slater trong bài toán lồi

Xét phạm vi rõ ràng sau:

- \(f\) và các \(g_i\) là hàm lồi, khả vi, có giá trị hữu hạn trên \(\mathbb R^n\).
- Các \(h_j\) là hàm affine.
- Có ít nhất một điểm \(\bar x\) sao cho

\[
g_i(\bar x)<0\quad\forall i,
\qquad h_j(\bar x)=0\quad\forall j.
\]

Điểm cuối là điều kiện **Slater** trong dạng đang xét. Nếu bài toán có nghiệm tối ưu, Slater bảo đảm tồn tại hệ số nhân KKT tại nghiệm, trong bối cảnh lồi này.

Khác với LICQ và MFCQ được kiểm tra tại ứng viên, Slater dùng một điểm khả thi nghiêm ngặt có thể nằm ở nơi khác. Nó là một điều kiện đủ quen thuộc trong tối ưu lồi, không yêu cầu các gradient hoạt động độc lập tại nghiệm.

Cần giữ toàn bộ phạm vi phát biểu. Ở ví dụ dùng ràng buộc \(x^3\le0\), có điểm khả thi nghiêm ngặt nhưng hàm ràng buộc không lồi trên \(\mathbb R\), nên không thuộc định lý trên.

Slater cũng không tự tạo ra một nghiệm nguyên thủy nếu cận dưới không được đạt. Kết quả về hệ số nhân tại nghiệm được phát biểu với giả thiết nghiệm đó tồn tại.

## 12. KKT đủ cho tối ưu toàn cục trong bài toán lồi

Vẫn xét \(f,g_i\) lồi khả vi và \(h_j\) affine. Nếu một bộ \((x_*,\lambda_*,\nu_*)\) thỏa KKT, thì \(x_*\) là nghiệm tối ưu toàn cục.

Chiều đủ này không cần dùng Slater để chứng minh. Slater giúp bảo đảm tìm được hệ số nhân khi bắt đầu từ một nghiệm tối ưu; một khi đã có bộ KKT trong bài toán lồi, nó tự cung cấp chứng nhận toàn cục.

### Chứng minh bằng hàm Lagrange

Vì \(\lambda_{*,i}\ge0\), hàm \(x\mapsto\mathcal L(x,\lambda_*,\nu_*)\) lồi. Điều kiện dừng cho thấy \(x_*\) là điểm nhỏ nhất toàn cục của hàm này.

Với mọi \(x\) khả thi,

\[
f(x)\ge\mathcal L(x,\lambda_*,\nu_*)
\ge\mathcal L(x_*,\lambda_*,\nu_*)=f(x_*).
\]

Bất đẳng thức đầu dùng \(g_i(x)\le0\), \(\lambda_i\ge0\), \(h_j(x)=0\). Đẳng thức cuối dùng khả thi và bù trừ bổ sung tại \(x_*\).

Đây là một chứng nhận bằng cận dưới. Nếu \(f\) còn lồi nghiêm ngặt trên tập khả thi lồi, nghiệm nguyên thủy là duy nhất; các hệ số nhân vẫn cần điều kiện riêng nếu muốn kết luận duy nhất.

## 13. Ví dụ hai biến có cả đẳng thức và bất đẳng thức

Xét

\[
\min_{x,y}\quad
f(x,y)=\frac12x^2+\frac12(y-2)^2
\]

với

\[
g(x,y)=3-x-y\le0,
\qquad h(x,y)=x-y=0.
\]

Từ đẳng thức, \(x=y=t\). Bất đẳng thức cho \(t\ge3/2\), còn hàm mục tiêu trở thành

\[
(t-1)^2+1.
\]

Nghiệm là \(x_*=y_*=3/2\), giá trị \(5/4\).

Hàm Lagrange:

\[
\mathcal L=
\frac12x^2+\frac12(y-2)^2
+\lambda(3-x-y)+\nu(x-y).
\]

Điều kiện dừng:

\[
x-\lambda+\nu=0,
\qquad y-2-\lambda-\nu=0.
\]

Thay \(x=y=3/2\), ta được

\[
\boxed{\lambda=1/2,\qquad\nu=-1.}
\]

Hệ số đẳng thức âm hoàn toàn hợp lệ. Kiểm tra khả thi, dấu và bù trừ bổ sung đều đúng.

Hai gradient hoạt động

\[
\nabla g=(-1,-1)^T,
\qquad\nabla h=(1,-1)^T
\]

độc lập, nên LICQ đúng. Chọn \(d=(1,1)^T\) giữ đẳng thức đến bậc nhất và làm giảm \(g\), nên MFCQ cũng đúng.

Điểm \((2,2)\) thỏa đẳng thức và \(g=-1<0\), nên Slater đúng. Bài toán lồi với mục tiêu lồi nghiêm ngặt, vì vậy bộ KKT còn chứng nhận nghiệm toàn cục duy nhất.

## 14. Trong bài toán không lồi: cần thêm thông tin bậc hai

KKT vẫn chủ yếu là điều kiện bậc nhất. Để phân tích cực tiểu địa phương, ma trận cần xét là Hessian theo \(x\) của **hàm Lagrange**:

\[
\boxed{
H_{xx}\mathcal L
=H_f+\sum_i\lambda_iH_{g_i}
+\sum_j\nu_jH_{h_j}.}
\]

Các ràng buộc cong có đóng góp độ cong riêng; chỉ lấy Hessian mục tiêu có thể bỏ sót chúng.

Tại một điểm KKT, một cách mô tả các hướng tới hạn là

\[
\mathcal C_*=
\left\{d:
\begin{array}{l}
\nabla h_j(x_*)^Td=0\quad\forall j,\\
\nabla g_i(x_*)^Td\le0\quad\forall i\in I(x_*),\\
\nabla f(x_*)^Td=0
\end{array}\right\}.
\]

Các hướng này khả thi đến bậc nhất và không làm mục tiêu tăng đến bậc nhất. Dưới giả thiết \(C^2\) và LICQ, một cực tiểu địa phương phải thỏa

\[
d^TH_{xx}\mathcal L(x_*,\lambda_*,\nu_*)d\ge0
\quad\text{với mọi }d\in\mathcal C_*.
\]

Một điều kiện đủ bậc hai, cùng các giả thiết đó và KKT, là biểu thức dương nghiêm ngặt với mọi \(d\ne0\) trong nón tới hạn. Khi đó có cực tiểu địa phương nghiêm ngặt.

Nếu một bất đẳng thức hoạt động có hệ số nhân bằng không, không được tự đổi mọi điều kiện tuyến tính của nó thành đẳng thức. Những hướng đi vào phía trong vẫn có thể là hướng cần xét.

## 15. Ví dụ độ cong của ràng buộc xuất hiện trong Lagrange

Xét

\[
\min_{x,y} x
\qquad\text{với }h(x,y)=x^2+y^2-1=0.
\]

Nghiệm nhỏ nhất trên đường tròn là \((-1,0)\). Tại đó,

\[
\nabla f=(1,0)^T,
\qquad\nabla h=(-2,0)^T.
\]

Điều kiện dừng cho \(\nu=1/2\). Gradient đẳng thức khác không, nên LICQ đúng.

Hessian mục tiêu bằng không, nhưng

\[
H_{xx}\mathcal L=\nu H_h=\frac12\cdot2I=I.
\]

Các hướng tiếp tuyến thỏa \((-2,0)d=0\), tức \(d_x=0\). Với mọi hướng tiếp tuyến khác không,

\[
d^TId=\|d\|_2^2>0.
\]

Điều kiện đủ bậc hai phù hợp với cực tiểu nghiêm ngặt trên đường tròn. Thông tin cong ở đây đến từ ràng buộc, cho thấy vì sao Hessian Lagrange là đối tượng đúng.

## 16. Ý nghĩa hệ số nhân và ảnh hưởng của thang đo

Trong ví dụ một biến ở mục 5, thay cận thành \(x\le b\), với \(b\) gần \(1\). Giá trị tối ưu là

\[
p(b)=(b-2)^2,
\]

nên \(p'(1)=-2\), trong khi hệ số nhân tại \(b=1\) bằng \(2\). Khi ràng buộc được viết \(x-b\le0\), việc nới cận có tác động bậc nhất bằng \(-\lambda\) trong ví dụ này.

Một diễn giải độ nhạy như vậy trong bài toán tổng quát cần giả thiết thêm về nghiệm và khả năng vi phân của giá trị tối ưu theo tham số. KKT một mình không bảo đảm mọi công thức độ nhạy đều tồn tại.

Giá trị hệ số nhân còn phụ thuộc cách chuẩn hóa ràng buộc. Nếu thay \(g_i\) bằng \(c g_i\), với \(c>0\), cùng miền khả thi được giữ lại nhưng hệ số nhân tương ứng có thể đổi thành \(\lambda_i/c\).

Ví dụ \(x-1\le0\) có hệ số \(2\); viết thành \(2x-2\le0\) cho hệ số \(1\). Tích đóng góp trong phương trình dừng giữ nguyên. Không nên so độ lớn các hệ số nhân mà bỏ qua đơn vị và cách viết ràng buộc.

## 17. Quy trình lập và kiểm tra hệ KKT

Có thể dùng thứ tự sau:

1. **Chuẩn hóa bài toán.** Ghi cực tiểu, bất đẳng thức \(g_i\le0\), đẳng thức \(h_j=0\).
2. **Viết Lagrange.** Gắn \(\lambda_i\ge0\), còn \(\nu_j\) tự do dấu.
3. **Viết đủ bốn nhóm KKT.** Không chỉ giải phương trình dừng.
4. **Xác định khả năng hoạt động.** Với mỗi bất đẳng thức, xét hệ số bằng không hoặc độ dư bằng không.
5. **Giải các hệ ứng viên và lọc lại.** Kiểm tra cả khả thi, dấu hệ số và bù trừ bổ sung.
6. **Kiểm tra giả thiết chính quy nếu dùng chiều cần.** Nêu rõ đang dùng LICQ, MFCQ hay Slater trong phạm vi lồi.
7. **Chọn cơ sở cho kết luận tối ưu.** Trong bài toán lồi, KKT đủ cho toàn cục; trong bài toán không lồi cần thêm phân loại hoặc chứng nhận khác.

Có \(m\) bất đẳng thức thì việc thử thô mọi tập hoạt động có thể có tới \(2^m\) khả năng. Nó hữu ích cho ví dụ nhỏ, nhưng không tự là một thuật toán hiệu quả cho mọi kích thước.

```mermaid
flowchart TD
    A["Bài toán và quy ước dấu"] --> B["Lập bốn nhóm KKT"]
    B --> C["Tìm và lọc bộ ứng viên"]
    C --> D["Kiểm tra giả thiết chính quy cho chiều cần"]
    C --> E["Kiểm tra cấu trúc để kết luận"]
    E --> F["Lồi: chứng nhận toàn cục"]
    E --> G["Không lồi: xét thêm bậc hai hoặc lập luận khác"]
```

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| KKT chỉ là phương trình gradient Lagrange bằng không | Còn khả thi nguyên thủy, dấu hệ số và bù trừ bổ sung |
| Hệ số nhân đẳng thức phải không âm | Chúng tự do dấu |
| Ràng buộc hoạt động bắt buộc có hệ số dương | Có thể hoạt động nhưng hệ số bằng không |
| Không tìm được KKT nghĩa là điểm không tối ưu | Cần chính quy để dùng KKT như điều kiện cần |
| LICQ sai thì không có KKT | MFCQ hoặc điều kiện khác vẫn có thể đúng; KKT cũng có thể tồn tại trực tiếp |
| Một điểm khả thi nghiêm ngặt đủ trong mọi bài toán | Slater đang dùng cần cấu trúc lồi và đẳng thức affine |
| KKT trong bài toán không lồi là chứng nhận toàn cục | Nó có thể bao gồm cực đại hoặc điểm yên ngựa |
| Slater là cần cho chiều KKT suy tối ưu trong bài toán lồi | Một bộ KKT lồi đã đủ cho chứng nhận; Slater phục vụ chiều tồn tại hệ số nhân |
| Chỉ xét Hessian mục tiêu khi có ràng buộc cong | Điều kiện bậc hai dùng Hessian Lagrange trên các hướng thích hợp |
| Hệ số nhân không đổi khi nhân ràng buộc với hằng số | Chúng đổi thang đo tương ứng |
| Chính quy bảo đảm bài toán có nghiệm | Nó không tự chứng minh sự tồn tại nghiệm nguyên thủy |

## 19. Bài tập tự kiểm tra

### Bài 1: Chọn đúng dấu hệ số

Xét \(\min x^2\) với \(x\ge1\). Viết KKT và tìm nghiệm.

**Lời giải:** Đặt \(g(x)=1-x\le0\), \(\mathcal L=x^2+\lambda(1-x)\). Điều kiện dừng \(2x-\lambda=0\), khả thi \(x\ge1\), \(\lambda\ge0\), \(\lambda(1-x)=0\). Nghiệm là \(x_*=1\), \(\lambda_*=2\). Bài toán lồi nên bộ KKT chứng nhận toàn cục.

### Bài 2: Không hoạt động thì hệ số bằng không

Với \(\min x^2\), ràng buộc \(x\le2\), tìm hệ số nhân tại nghiệm.

**Lời giải:** Nghiệm \(x_*=0\) có \(g(0)=-2<0\), nên bù trừ bổ sung buộc \(\lambda=0\). Điều kiện dừng \(2x+\lambda=0\) được thỏa.

### Bài 3: Hoạt động nhưng hệ số bằng không

Với \(\min x^2\), ràng buộc \(x\ge0\), tại nghiệm \(0\) có bắt buộc \(\lambda>0\) không?

**Lời giải:** Không. Với \(g=-x\), điều kiện dừng cho \(0-\lambda=0\), nên \(\lambda=0\), dù ràng buộc hoạt động.

### Bài 4: Phân biệt LICQ và MFCQ

Tại \(x=0\), các ràng buộc \(-x\le0\), \(-3x\le0\) có thỏa LICQ và MFCQ không?

**Lời giải:** LICQ không đúng vì hai gradient phụ thuộc tuyến tính trong một chiều. MFCQ đúng với \(d=1\), vì cả hai tích vô hướng đều âm; không có đẳng thức cần kiểm tra.

### Bài 5: Một nghiệm tối ưu không có KKT

Giải thích vì sao \(\min x\) với \(x^2\le0\) có nghiệm nhưng không có hệ số nhân KKT tại đó.

**Lời giải:** Miền chỉ có \(0\), nhưng phương trình dừng là \(1+\lambda\cdot0=0\), vô nghiệm. Các điều kiện chính quy như LICQ, MFCQ đều thất bại.

### Bài 6: KKT lồi đủ mà không cần kiểm tra thêm điểm khác

Một bộ khả thi thỏa KKT cho bài toán có mục tiêu, bất đẳng thức lồi khả vi và đẳng thức affine. Có cần so sánh giá trị với từng điểm khả thi để chứng minh toàn cục không?

**Lời giải:** Không. Chuỗi bất đẳng thức qua hàm Lagrange ở mục 12 đã chứng minh \(f(x)\ge f(x_*)\) với mọi điểm khả thi. Các giả thiết lồi và đủ bốn nhóm KKT là cơ sở của chứng nhận.

### Bài 7: Hệ số nhân đẳng thức âm

Trong ví dụ hai biến ở mục 13, \(\nu=-1\) có vi phạm khả thi đối ngẫu không?

**Lời giải:** Không. Chỉ hệ số của bất đẳng thức \(g_i\le0\) phải không âm. Hệ số đẳng thức được phép âm, dương hoặc bằng không.

### Bài 8: Đổi thang đo ràng buộc

Một nghiệm có hệ số \(\lambda=6\) cho ràng buộc \(g(x)\le0\). Nếu thay bằng \(3g(x)\le0\), hệ số tương ứng để giữ đóng góp dừng phải là bao nhiêu?

**Lời giải:** \(\widetilde\lambda=2\), vì \(2\nabla(3g)=6\nabla g\). Miền khả thi và đóng góp trong phương trình dừng được giữ nguyên.

## 20. Những điểm cần ghi nhớ

KKT gồm khả thi nguyên thủy, dấu hệ số bất đẳng thức, dừng của Lagrange và bù trừ bổ sung. Tập hoạt động quyết định những ràng buộc có thể đóng góp hệ số khác không, nhưng một ràng buộc hoạt động vẫn có thể có hệ số bằng không.

Các giả thiết chính quy quyết định khi nào một cực tiểu địa phương phải có hệ số nhân KKT. LICQ, MFCQ và Slater là các điều kiện đủ trong những phạm vi khác nhau; chúng không nên bị hoán đổi hoặc dùng thiếu giả thiết.

Trong bài toán lồi với đẳng thức affine, một bộ KKT là chứng nhận tối ưu toàn cục. Trong bài toán không lồi, cần thêm thông tin, thường gồm độ cong của hàm Lagrange theo các hướng khả thi tới hạn, trước khi kết luận cực tiểu.