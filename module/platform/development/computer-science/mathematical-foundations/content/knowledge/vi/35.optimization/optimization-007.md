# Nhân tử Lagrange cho ràng buộc đẳng thức

Khi tối ưu trên một tập có ràng buộc đẳng thức, không phải mọi hướng thay đổi đều hợp lệ. Một điểm có thể là tối ưu trên đường cong hay mặt ràng buộc dù gradient của mục tiêu trong toàn không gian khác 0. Nhân tử Lagrange biểu diễn sự cân bằng giữa gradient mục tiêu và các pháp tuyến của ràng buộc.

Phương pháp tạo một hệ phương trình để tìm ứng viên cực trị, nhưng cần điều kiện chính quy và một bước phân loại sau đó. Bài học giữ rõ ba vấn đề: tồn tại nghiệm tối ưu, điều kiện cần để có nhân tử và điều kiện đủ để kết luận cực trị địa phương hoặc toàn cục.

## 1. Dạng bài toán và quy ước dấu

Xét:

\[
\begin{aligned}
\min_{x\in U}\quad &f(x),\\
\text{với}\quad &c_i(x)=0,\quad i=1,\ldots,q,
\end{aligned}
\]

trong đó \(U\subseteq\mathbb R^n\) mở, các hàm là hàm thực đủ trơn theo từng kết quả sẽ dùng. Đặt:

\[
c(x)=\begin{pmatrix}c_1(x)\\\vdots\\c_q(x)\end{pmatrix},
\qquad
\mathcal F=\{x\in U:c(x)=0\}.
\]

Hàm Lagrange theo quy ước của bài là:

\[
\boxed{\mathcal L(x,\lambda)=f(x)+\lambda^{\mathsf T}c(x),}
\]

với \(\lambda=(\lambda_1,\ldots,\lambda_q)\in\mathbb R^q\). Nhân tử của ràng buộc đẳng thức không có điều kiện dấu mặc định.

Có tài liệu dùng dấu trừ thay vì dấu cộng. Khi đó giá trị nhân tử đổi dấu, còn điều kiện về biến quyết định tương đương nếu được dùng nhất quán. Cần cố định quy ước trước khi so sánh kết quả hoặc diễn giải độ nhạy.

## 2. Vì sao không chỉ giải gradient mục tiêu bằng 0?

Ví dụ:

\[
\min_{x,y}\quad x^2+2y^2,
\qquad x+y=3.
\]

Cực tiểu không ràng buộc ở \((0,0)\), nhưng điểm đó không khả thi. Trên đường thẳng \(x+y=3\), chỉ các hướng \(d=(d_1,d_2)\) thỏa \(d_1+d_2=0\) mới giữ được đẳng thức khi đi một bước thẳng.

Tại nghiệm tối ưu ràng buộc, gradient mục tiêu có thể khác 0 nhưng vuông góc với mọi hướng khả thi. Thành phần giúp giảm mục tiêu trong toàn không gian có thể chỉ hướng ra ngoài đường ràng buộc.

Điều kiện Lagrange mô tả một gradient như vậy bằng tổ hợp của các pháp tuyến ràng buộc, thay vì bắt nó bằng vectơ không trong toàn không gian.

## 3. Một ràng buộc: gradient mục tiêu song song pháp tuyến

Giả sử có một ràng buộc \(c(x)=0\), và \(\nabla c(x_*)\ne0\). Trong điều kiện trơn, gradient ràng buộc là pháp tuyến của mặt mức tại điểm đó.

Nếu \(\gamma(t)\) là một đường khả vi nằm trong miền khả thi, \(\gamma(0)=x_*\), ta có:

\[
c(\gamma(t))=0
\Rightarrow\nabla c(x_*)^{\mathsf T}\gamma'(0)=0.
\]

Tại cực trị theo những đường khả thi:

\[
\nabla f(x_*)^{\mathsf T}\gamma'(0)=0.
\]

Với điều kiện chính quy, các vận tốc khả thi mô tả toàn bộ không gian tiếp tuyến. Gradient mục tiêu trực giao không gian đó nên phải nằm trên đường pháp tuyến:

\[
\nabla f(x_*)=-\lambda_*\nabla c(x_*).
\]

Tương đương:

\[
\boxed{\nabla f(x_*)+\lambda_*\nabla c(x_*)=0,
\qquad c(x_*)=0.}
\]

Đây là điều kiện cần cho cả cực tiểu và cực đại địa phương chính quy. Nó chưa tự phân biệt hai loại điểm.

## 4. Nhiều ràng buộc và điều kiện chính quy

Đặt Jacobian ràng buộc:

\[
J_c(x)=\begin{pmatrix}
\nabla c_1(x)^{\mathsf T}\\
\vdots\\
\nabla c_q(x)^{\mathsf T}
\end{pmatrix}
\in\mathbb R^{q\times n}.
\]

Một điều kiện chính quy thường dùng tại \(x_*\) là các gradient ràng buộc độc lập tuyến tính:

\[
\boxed{\operatorname{rank}J_c(x_*)=q.}
\]

Điều này buộc \(q\le n\). Với các hàm \(C^1\), quanh điểm chính quy tập khả thi có cấu trúc trơn cục bộ, và không gian tiếp tuyến là:

\[
T_{x_*}\mathcal F
=\{d:J_c(x_*)d=0\}.
\]

Nếu \(x_*\) là cực trị địa phương và điều kiện chính quy đúng, tồn tại \(\lambda_*\) sao cho:

\[
\boxed{
\nabla f(x_*)+J_c(x_*)^{\mathsf T}\lambda_*=0,
\qquad c(x_*)=0.
}
\]

Ma trận \(J_c^{\mathsf T}\) có các cột là gradient ràng buộc; nhân với \(\lambda\) tạo tổ hợp pháp tuyến. Các kích thước là \((n\times q)(q\times1)=n\times1\), khớp gradient mục tiêu.

Khi các gradient ràng buộc độc lập, nhân tử tại một điểm thỏa hệ này là duy nhất. Nếu chúng phụ thuộc, nhân tử có thể không tồn tại hoặc có thể không duy nhất; cần xem cụ thể, không được tự dùng kết luận của định lý chính quy.

## 5. Cơ sở đại số của điều kiện Lagrange

Gọi \(J=J_c(x_*)\). Tại điểm chính quy, mọi hướng tiếp tuyến là vận tốc của một đường khả thi cục bộ. Cực trị yêu cầu:

\[
\nabla f(x_*)^{\mathsf T}d=0
\quad\text{với mọi }d\in\operatorname{Null}(J).
\]

Một đẳng thức của đại số tuyến tính là:

\[
\operatorname{Null}(J)^\perp
=\operatorname{Range}(J^{\mathsf T}).
\]

Vậy \(\nabla f(x_*)\) thuộc không gian sinh bởi các gradient ràng buộc, tạo hệ số \(-\lambda_*\).

Phần đại số giải thích tổ hợp pháp tuyến. Phần hình học dùng điều kiện chính quy để bảo đảm không gian tuyến tính \(\operatorname{Null}(J)\) thực sự mô tả các vận tốc khả thi. Nếu ràng buộc suy biến, việc tuyến tính hóa có thể cho quá nhiều hướng không tương ứng với chuyển động khả thi thật.

Đây là lý do điều kiện hạng không chỉ là một bước kiểm tra kỹ thuật: nó nối phép tuyến tính hóa với hình học của miền.

## 6. Giải ví dụ trên đường thẳng

Với:

\[
f(x,y)=x^2+2y^2,
\qquad c(x,y)=x+y-3,
\]

hàm Lagrange là:

\[
\mathcal L=x^2+2y^2+\lambda(x+y-3).
\]

Hệ cần giải:

\[
\begin{cases}
2x+\lambda=0,\\
4y+\lambda=0,\\
x+y=3.
\end{cases}
\]

Hai phương trình đầu cho \(2x=4y\), tức \(x=2y\). Thế vào ràng buộc được:

\[
\boxed{x_*=2,\qquad y_*=1,\qquad\lambda_*=-4.}
\]

Điều kiện chính quy đúng vì \(\nabla c=(1,1)\ne0\). Giá trị mục tiêu là 6.

Để chứng minh toàn cục, khử \(y=3-x\):

\[
f(x,3-x)=x^2+2(3-x)^2=3(x-2)^2+6\ge6.
\]

Dấu bằng chỉ khi \(x=2\). Vậy ứng viên là cực tiểu toàn cục duy nhất. Hệ Lagrange tìm ứng viên; đẳng thức tổng bình phương hoàn thành chứng minh tối ưu.

## 7. Đường tròn có cả cực tiểu và cực đại

Xét cùng mục tiêu:

\[
f(x,y)=x^2+2y^2,
\qquad c(x,y)=x^2+y^2-1=0.
\]

Hệ Lagrange:

\[
\begin{cases}
2(1+\lambda)x=0,\\
2(2+\lambda)y=0,\\
x^2+y^2=1.
\end{cases}
\]

Không được chia tùy ý cho \(x\) hoặc \(y\), vì có thể làm mất nghiệm trên các trục. Xét các trường hợp cho:

- \((\pm1,0)\), \(\lambda=-1\), giá trị mục tiêu 1.
- \((0,\pm1)\), \(\lambda=-2\), giá trị mục tiêu 2.

Không có nghiệm với cả \(x,y\ne0\), vì khi đó phải đồng thời có \(\lambda=-1\) và \(\lambda=-2\).

Miền đường tròn compact, hàm liên tục, nên có cực tiểu và cực đại toàn cục. Mọi điểm của đường tròn chính quy vì \(\nabla c=2(x,y)\ne0\). Danh sách ứng viên đầy đủ, nên so giá trị xác nhận hai điểm đầu là cực tiểu toàn cục, hai điểm sau là cực đại toàn cục.

Có thể kiểm tra trực tiếp bằng ràng buộc:

\[
f=x^2+y^2+y^2=1+y^2\in[1,2].
\]

Ví dụ cho thấy cùng một hệ điều kiện cần có thể trả cả cực tiểu lẫn cực đại; không được gán mọi nghiệm nhân tử là nghiệm tối thiểu.

## 8. Thiếu điều kiện chính quy có thể làm phương pháp bỏ sót

Xét bài toán một biến:

\[
\min_x f(x)=x,
\qquad c(x)=x^2=0.
\]

Miền khả thi chỉ có \(x=0\), nên đó là nghiệm tối ưu toàn cục duy nhất. Nhưng \(c'(0)=0\), và phương trình dừng Lagrange là:

\[
1+\lambda\cdot0=0,
\]

không có nhân tử nào thỏa.

Vậy không tìm thấy nghiệm hệ Lagrange chưa chứng minh bài toán không có cực trị. Định lý điều kiện cần đã thiếu giả thiết chính quy tại nghiệm.

Một tình huống khác là ràng buộc dư thừa. Với \(c_1(x,y)=x\), \(c_2(x,y)=2x\), hai gradient phụ thuộc. Nếu mục tiêu \((x-1)^2+y^2\), nghiệm ràng buộc là \((0,0)\), và nhân tử phải thỏa:

\[
\lambda_1+2\lambda_2=2.
\]

Có vô hạn cặp nhân tử. Trong trường hợp này nhân tử vẫn tồn tại nhưng không duy nhất. Có thể bỏ một ràng buộc dư thừa để có cách mô tả chính quy hơn, nếu đã chứng minh miền không đổi.

## 9. Không biến tối ưu ràng buộc thành tối ưu tự do trên mọi biến

Tại một điểm khả thi, \(c(x)=0\), ta có \(\mathcal L(x,\lambda)=f(x)\) với mọi \(\lambda\). Nhưng điều đó không có nghĩa bài toán gốc tương đương việc tối thiểu hóa \(\mathcal L\) tự do đồng thời theo \(x\) và \(\lambda\).

Với một điểm không khả thi \(c(x)\ne0\), chọn \(\lambda\) theo một hướng thích hợp có thể làm \(\lambda^{\mathsf T}c(x)\to-\infty\). Bài toán tối thiểu hóa tự do theo nhân tử có hành vi khác.

Các phương trình:

\[
\nabla_x\mathcal L=0,
\qquad
\nabla_\lambda\mathcal L=c(x)=0
\]

tạo một hệ điều kiện dừng. Chúng không tự chứng minh cặp \((x,\lambda)\) là cực tiểu của một hàm không ràng buộc trên toàn không gian ghép.

Các quan hệ min–max và đối ngẫu có cách định nghĩa riêng. Khi mới dùng phương pháp nhân tử, nên giữ mục tiêu rõ ràng: tìm ứng viên khả thi thỏa cân bằng gradient dưới điều kiện chính quy.

## 10. Điều kiện bậc hai dùng Hessian của hàm Lagrange

Giả sử \(f,c_i\in C^2\) quanh một cặp chính quy \((x_*,\lambda_*)\) thỏa hệ Lagrange. Đặt:

\[
H_{\mathcal L}
=\nabla_{xx}^2\mathcal L(x_*,\lambda_*)
=H_f(x_*)+\sum_i\lambda_{*,i}H_{c_i}(x_*).
\]

Đây là Hessian theo biến quyết định, với nhân tử được giữ cố định. Không phải Hessian theo toàn bộ vectơ \((x,\lambda)\).

Điều kiện cần cho cực tiểu ràng buộc chính quy là:

\[
d^{\mathsf T}H_{\mathcal L}d\ge0
\quad\text{với mọi }d\text{ thỏa }J_c(x_*)d=0.
\]

Một điều kiện đủ cho cực tiểu địa phương nghiêm ngặt là:

\[
\boxed{d^{\mathsf T}H_{\mathcal L}d>0
\quad\text{với mọi hướng tiếp tuyến }d\ne0.}
\]

Đổi dấu cho cực đại. Nếu dạng toàn phương có cả dấu dương và âm trên các hướng tiếp tuyến, điểm có hành vi yên ngựa khi hạn chế trên miền ràng buộc.

Không cần Hessian Lagrange dương trên mọi hướng của không gian bao quanh. Chỉ các hướng tiếp tuyến liên quan đến những biến thiên khả thi ở bậc nhất. Nếu dạng bị suy biến trên không gian này, tiêu chuẩn bậc hai có thể chưa quyết định và cần phân tích thêm.

## 11. Vì sao xuất hiện đạo hàm cấp hai của ràng buộc?

Xét một đường khả thi đủ trơn \(\gamma(t)\), \(\gamma(0)=x_*\), \(\gamma'(0)=d\). Lấy đạo hàm cấp hai của mục tiêu dọc đường:

\[
\left.\frac{d^2}{dt^2}f(\gamma(t))\right|_{0}
=d^{\mathsf T}H_fd+\nabla f(x_*)^{\mathsf T}\gamma''(0).
\]

Ràng buộc \(c_i(\gamma(t))=0\) cho:

\[
d^{\mathsf T}H_{c_i}d
+\nabla c_i(x_*)^{\mathsf T}\gamma''(0)=0.
\]

Dùng \(\nabla f=-\sum_i\lambda_{*,i}\nabla c_i\), ta có:

\[
\left.\frac{d^2}{dt^2}f(\gamma(t))\right|_{0}
=d^{\mathsf T}\left(H_f+\sum_i\lambda_{*,i}H_{c_i}\right)d.
\]

Độ cong của đường khả thi đóng góp qua các đạo hàm cấp hai của ràng buộc. Chỉ giữ \(H_f\) sẽ bỏ phần ảnh hưởng này khi mặt ràng buộc cong.

Với ràng buộc affine, mọi \(H_{c_i}=0\), nên Hessian Lagrange trùng Hessian mục tiêu. Dù vậy, vẫn chỉ cần xét dạng toàn phương trên những hướng tiếp tuyến được phép.

## 12. Phân loại lại ví dụ đường tròn bằng bậc hai

Với \(f=x^2+2y^2\), \(c=x^2+y^2-1\):

\[
H_{\mathcal L}=\begin{pmatrix}
2+2\lambda&0\\
0&4+2\lambda
\end{pmatrix}.
\]

Tại \((\pm1,0)\), \(\lambda=-1\), Hessian là \(\operatorname{diag}(0,2)\). Hướng tiếp tuyến có dạng \(d=(0,t)\), nên:

\[
d^{\mathsf T}H_{\mathcal L}d=2t^2>0\quad(t\ne0).
\]

Đó là cực tiểu nghiêm ngặt trên đường tròn, dù Hessian Lagrange không xác định dương trên toàn \(\mathbb R^2\).

Tại \((0,\pm1)\), \(\lambda=-2\), Hessian là \(\operatorname{diag}(-2,0)\). Hướng tiếp tuyến là \((t,0)\), cho dạng toàn phương \(-2t^2<0\), nên là cực đại nghiêm ngặt trên đường tròn.

Hessian mục tiêu luôn là \(\operatorname{diag}(2,4)\), dương trong toàn không gian, nhưng điều đó không ngăn xuất hiện cực đại trên một đường cong đóng. Cấu trúc miền và điều kiện dừng ràng buộc phải được tính cùng nhau.

## 13. Hessian rút gọn trên cơ sở tiếp tuyến

Giả sử các cột của \(Z\in\mathbb R^{n\times(n-q)}\) là một cơ sở của \(\operatorname{Null}(J_c(x_*))\), có thể chọn trực chuẩn. Mọi hướng tiếp tuyến viết \(d=Zp\), nên:

\[
d^{\mathsf T}H_{\mathcal L}d
=p^{\mathsf T}\underbrace{(Z^{\mathsf T}H_{\mathcal L}Z)}_{H_{\mathrm{red}}}p.
\]

Ma trận \(H_{\mathrm{red}}\) gọi là Hessian rút gọn theo cơ sở đã chọn. Tính xác định dương hoặc âm của nó kiểm tra độ cong đúng trên các bậc tự do khả thi.

Đổi cơ sở tiếp tuyến không đổi bản chất dấu của dạng toàn phương, dù các phần tử ma trận có thể thay đổi. Chọn cơ sở trực chuẩn thường thuận lợi khi so chuẩn và trị riêng số học.

Nếu còn hướng tiếp tuyến có độ cong bằng 0, bậc hai có thể chưa đủ. Ví dụ \(\min x^4+y^2\), ràng buộc \(y=0\), có cực tiểu nghiêm ngặt tại gốc nhưng Hessian rút gọn tại đó bằng 0. Hạn chế mục tiêu trên miền là \(x^4\), cần bậc cao hơn để nhận ra tính nghiêm ngặt.

Nếu các ràng buộc chính quy xác định một điểm khả thi cô lập cục bộ, không còn hướng tiếp tuyến khác 0. Khi đó việc diễn giải cực trị phải dựa trên miền cô lập, không cố tìm một hướng cong còn lại không tồn tại.

## 14. Mô hình lồi với ràng buộc affine cho chứng cứ toàn cục

Xét:

\[
\min_x f(x),\qquad Ax=b,
\]

với \(f\) lồi, khả vi trên miền phù hợp. Nếu tìm được \((x_*,\lambda_*)\) thỏa:

\[
Ax_*=b,
\qquad
\nabla f(x_*)+A^{\mathsf T}\lambda_*=0,
\]

thì \(x_*\) là cực tiểu toàn cục.

Với mọi \(x\) khả thi, bất đẳng thức tiếp xúc của hàm lồi cho:

\[
\begin{aligned}
f(x)&\ge f(x_*)+\nabla f(x_*)^{\mathsf T}(x-x_*)\\
&=f(x_*)-\lambda_*^{\mathsf T}A(x-x_*)\\
&=f(x_*).
\end{aligned}
\]

Nếu \(f\) lồi nghiêm ngặt trên miền khả thi, nghiệm tối ưu nếu tồn tại là duy nhất. Tính tồn tại vẫn cần được kiểm tra riêng.

Điều kiện chính quy thường được dùng để bảo đảm tồn tại nhân tử tại nghiệm. Chiều chứng minh tính đủ ở trên chỉ cần một cặp thực sự thỏa các phương trình và cấu trúc lồi đã nêu; không phải mọi chứng minh đủ đều cần cùng các giả thiết của định lý cần.

Nếu ràng buộc là đẳng thức phi tuyến, miền khả thi không nhất thiết lồi. Ngay cả mục tiêu lồi vẫn có thể có những ứng viên với loại cực trị khác nhau, như ví dụ đường tròn.

## 15. Một chứng cứ toàn cục qua hàm Lagrange

Tổng quát hơn, giả sử \(x_*\) khả thi và với một \(\lambda_*\) cố định:

\[
\mathcal L(x,\lambda_*)\ge\mathcal L(x_*,\lambda_*)
\quad\text{với mọi }x\text{ trong miền đang xét}.
\]

Vì \(\mathcal L(x,\lambda_*)=f(x)\) tại mọi điểm khả thi, suy ra \(f(x)\ge f(x_*)\) trên miền khả thi. Đây là một chứng cứ tối ưu toàn cục.

Với cực tiểu của mục tiêu \(x^2+2y^2\) trên đường tròn, chọn \(\lambda_*=-1\). Khi đó:

\[
\mathcal L(x,y,-1)
=x^2+2y^2-(x^2+y^2-1)=y^2+1\ge1.
\]

Điểm \((1,0)\) khả thi và đạt 1, nên có thể chứng minh tối ưu toàn cục dù bản thân đường tròn không lồi. Điểm \((-1,0)\) cũng đạt cùng cận.

Điểm mấu chốt là đã chứng minh một cận toàn miền cho hàm Lagrange tại nhân tử cố định. Chỉ có \(\nabla_x\mathcal L=0\) hoặc Hessian thuận lợi tại một điểm chưa tự cung cấp cận toàn cục này.

## 16. Nhân tử và độ nhạy của giá trị tối ưu

Xét một họ bài toán:

\[
V(b)=\min_x f(x),\qquad c(x)=b,
\]

với hàm Lagrange:

\[
\mathcal L=f(x)+\lambda^{\mathsf T}(c(x)-b).
\]

Nếu quanh một giá trị \(b\) có một nhánh nghiệm trơn cùng những điều kiện phù hợp để giá trị tối ưu khả vi, thì:

\[
\boxed{\nabla_bV(b)=-\lambda_*(b).}
\]

Có thể thấy bằng cách đạo hàm \(c(x_*(b))=b\), rồi kết hợp quy tắc dây chuyền của \(f(x_*(b))\) với phương trình dừng. Dấu trừ đến từ quy ước dấu cộng trong Lagrange.

Ví dụ:

\[
\min_{x,y}x^2+2y^2,
\qquad x+y=b.
\]

Nghiệm là \(x=2b/3,y=b/3\), nên:

\[
V(b)=\frac23b^2,
\qquad
\lambda_*(b)=-\frac43b,
\qquad V'(b)=\frac43b=-\lambda_*(b).
\]

Tại \(b=3\), tăng vế phải một lượng nhỏ \(\delta b\) làm giá trị tối ưu đổi xấp xỉ \(4\delta b\), theo dấu và đơn vị của mô hình này.

Cách diễn giải cần điều kiện về nhánh nghiệm và tính khả vi của hàm giá trị. Nếu các nghiệm tối ưu chuyển nhánh, không duy nhất hoặc mô hình suy biến, không được tự báo một đạo hàm giá trị toàn cục từ một nhân tử tìm được.

## 17. Đổi cách viết ràng buộc làm nhân tử đổi thang

Nếu thay một ràng buộc \(c(x)=0\) bằng \(\widetilde c(x)=\alpha c(x)=0\), \(\alpha\ne0\), miền khả thi giữ nguyên. Để giữ phương trình dừng:

\[
\lambda\nabla c
=\widetilde\lambda\nabla\widetilde c
=\widetilde\lambda\alpha\nabla c,
\]

nên:

\[
\widetilde\lambda=\lambda/\alpha.
\]

Vì vậy nhân tử không có một giá trị số bất biến dưới mọi cách đổi đơn vị ràng buộc. Nó phải được đọc cùng công thức, dấu và thang đo của ràng buộc.

Nếu đổi dấu \(c\) thành \(-c\), nhân tử cũng đổi dấu. Việc so nhân tử từ hai mô hình cần đưa chúng về cùng quy ước trước khi diễn giải độ nhạy.

Đối với tính toán gần đúng, thang đo còn ảnh hưởng phần dư khả thi \(c(x)\). Một ngưỡng số chung cho các ràng buộc có đơn vị rất khác nhau có thể không phản ánh cùng mức vi phạm thực tế.

## 18. Hệ tuyến tính cho bài toán bậc hai với đẳng thức affine

Xét:

\[
\min_x\frac12x^{\mathsf T}Hx+q^{\mathsf T}x,
\qquad Ax=b,
\]

với \(H\) đối xứng. Điều kiện Lagrange là:

\[
Hx+q+A^{\mathsf T}\lambda=0,
\qquad Ax=b.
\]

Viết theo khối:

\[
\boxed{
\begin{pmatrix}H&A^{\mathsf T}\\A&0\end{pmatrix}
\begin{pmatrix}x\\\lambda\end{pmatrix}
=
\begin{pmatrix}-q\\b\end{pmatrix}.
}
\]

Nếu \(H\) xác định dương và \(A\) có hạng hàng đầy đủ, hệ khối khả nghịch. Để thấy điều đó, xét nghiệm của hệ thuần nhất:

\[
Hu+A^{\mathsf T}v=0,
\qquad Au=0.
\]

Nhân phương trình đầu với \(u^{\mathsf T}\) cho \(u^{\mathsf T}Hu=0\), nên \(u=0\). Khi đó \(A^{\mathsf T}v=0\); hạng hàng đầy đủ buộc \(v=0\).

Ma trận khối đối xứng nhưng không phải ma trận xác định dương thông thường khi có ràng buộc không rỗng; cấu trúc khối 0 ở phần nhân tử đòi hỏi phương pháp giải phù hợp. Không được thấy \(H\) dương rồi áp dụng tùy ý một bộ giải chỉ chấp nhận toàn bộ ma trận xác định dương.

Hệ này nối tối ưu ràng buộc với những kiến thức về ma trận khối, hạng và hệ tuyến tính. Trong tính toán, có thể khai thác cấu trúc thay vì dựng nghịch đảo toàn bộ.

## 19. Java: kiểm tra cặp nghiệm và nhân tử của ví dụ

Mã sau xác minh tính khả thi, điều kiện dừng và độ cong tiếp tuyến của ví dụ trên đường thẳng. Nó dùng nghiệm đã tìm bằng tay, không phải bộ giải hệ Lagrange tổng quát.

```java
public class LagrangeEqualityExample {
    static double objective(double x, double y) {
        return x * x + 2.0 * y * y;
    }

    static double constraint(double x, double y, double target) {
        return x + y - target;
    }

    public static void main(String[] args) {
        double target = 3.0;
        double x = 2.0;
        double y = 1.0;
        double lambda = -4.0;

        double feasibilityResidual = constraint(x, y, target);
        double stationarityX = 2.0 * x + lambda;
        double stationarityY = 4.0 * y + lambda;

        // Don vi tiep tuyen cua x + y = target.
        double dx = 1.0 / Math.sqrt(2.0);
        double dy = -1.0 / Math.sqrt(2.0);
        double tangentConstraint = dx + dy;
        double tangentCurvature = 2.0 * dx * dx + 4.0 * dy * dy;

        System.out.println("Objective: " + objective(x, y));
        // 6.0
        System.out.println("Feasibility: " + feasibilityResidual);
        // 0.0
        System.out.println("Stationarity: "
            + stationarityX + ", " + stationarityY);
        // 0.0, 0.0
        System.out.println("Tangent constraint: " + tangentConstraint);
        // 0.0
        System.out.println("Tangent curvature: " + tangentCurvature);
        // Gan 3.0, duong.
    }
}
```

Vì không gian tiếp tuyến trong ví dụ chỉ một chiều, kiểm tra dạng toàn phương trên một vectơ cơ sở khác 0 là đủ cho dấu trên mọi hướng tiếp tuyến. Trong số chiều lớn hơn, thử một vài vectơ ngẫu nhiên không chứng minh xác định dương trên cả không gian; có thể cần Hessian rút gọn và một kiểm tra ma trận thích hợp.

Các số trong ví dụ nhỏ và hữu hạn. Với dữ liệu tổng quát, phần dư, điều kiện hạng và dấu độ cong cần được đánh giá theo dung sai, thang đo và sai số tính toán.

## 20. Kiểm tra kết quả số và những điều phương pháp chưa bảo đảm

Với cặp gần đúng \((\widehat x,\widehat\lambda)\), hai phần dư cơ bản là:

\[
r_{\mathrm{feas}}=c(\widehat x),
\]

\[
r_{\mathrm{stat}}
=\nabla f(\widehat x)+J_c(\widehat x)^{\mathsf T}\widehat\lambda.
\]

Phần dư thứ nhất đo vi phạm đẳng thức; phần thứ hai đo cân bằng gradient. Một phần nhỏ không thay thế phần còn lại. Đặc biệt, một điểm có gradient Lagrange nhỏ nhưng không khả thi chưa phải phương án của bài toán gốc.

Cần kiểm tra hạng của Jacobian ràng buộc. Gần phụ thuộc tuyến tính, nhân tử có thể nhạy ngay khi biến quyết định hoặc giá trị mục tiêu có vẻ ổn định. Số lớn của nhân tử có thể phản ánh thang đo hoặc điều kiện, không tự chứng minh một diễn giải ứng dụng mạnh.

Một hệ phương trình Lagrange có thể có nhiều nghiệm, hoặc bộ giải chỉ hội tụ tới một nghiệm tùy khởi tạo. Không có quyền kết luận danh sách ứng viên đầy đủ từ một lần chạy.

Để báo cực tiểu, cần thêm phân loại bậc hai thích hợp hoặc một chứng cứ khác. Để báo toàn cục, cần tính compact cùng việc xét đủ ứng viên, cấu trúc lồi, một cận toàn miền hoặc một lập luận tương ứng với mô hình.

## 21. Ràng buộc bất đẳng thức và điểm biên

Nhân tử đẳng thức được dùng tự do về dấu vì một đẳng thức không có phía khả thi ưu tiên. Với bất đẳng thức, hướng khả thi và trạng thái hoạt động của ràng buộc tạo thêm điều kiện dấu và bù trừ, dẫn tới khuôn khổ KKT dưới những giả thiết phù hợp.

Không được đổi mọi bất đẳng thức \(g(x)\le0\) thành \(g(x)=0\) rồi áp dụng phương pháp đẳng thức: nghiệm tối ưu có thể nằm nơi ràng buộc còn chùng. Cũng không được bỏ các cận biến vì đang tập trung giải hệ gradient.

Nếu miền bài toán gồm một phần mở cộng với các biên hoặc điểm không trơn, phương pháp trơn chính quy chỉ xử lý phần thỏa giả thiết của nó. Những phần khác cần được xét riêng.

Ví dụ tối thiểu hóa \((x-1)^2\) trên \(x\ge0\) có nghiệm ở 1, nơi bất đẳng thức không hoạt động. Ép \(x=0\) chỉ vì đó là biên sẽ tạo một bài toán khác và bỏ nghiệm đúng.

## 22. Quy trình áp dụng và những nhầm lẫn cần tránh

Một quy trình đầy đủ có thể gồm:

1. Viết mục tiêu, miền và từng đẳng thức theo cùng một quy ước.
2. Kiểm tra tính trơn và tìm những điểm có thể suy biến về hạng.
3. Lập \(\mathcal L=f+\lambda^{\mathsf T}c\), giải cả tính khả thi và điều kiện dừng theo \(x\).
4. Không chia cho các biểu thức có thể bằng 0 khi chưa tách trường hợp.
5. Đối chiếu điều kiện chính quy tại các ứng viên, đồng thời xử lý riêng các điểm suy biến.
6. Phân loại bằng Hessian Lagrange trên không gian tiếp tuyến hoặc một lập luận trực tiếp.
7. Nếu cần toàn cục, bổ sung chứng cứ toàn miền hoặc điều kiện bảo đảm phù hợp.
8. Với số gần đúng, báo riêng phần dư khả thi, dừng, hạng và độ nhạy.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Tối ưu ràng buộc luôn có \(\nabla f=0\) | Gradient có thể là tổ hợp pháp tuyến khác 0 |
| Nhân tử đẳng thức phải không âm | Không có điều kiện dấu mặc định |
| Mọi nghiệm hệ Lagrange là cực tiểu | Có thể là cực đại, yên ngựa hoặc chưa phân loại |
| Không tìm được nhân tử chứng minh không có cực trị | Có thể thiếu điều kiện chính quy |
| Dùng Hessian mục tiêu đủ cho ràng buộc cong | Cần tính cả độ cong ràng buộc trong Hessian Lagrange |
| Hessian phải dương trên mọi hướng | Tiêu chuẩn ràng buộc chỉ xét các hướng tiếp tuyến |
| Tối thiểu hóa tự do theo cả \(x,\lambda\) là bài toán gốc | Hệ điều kiện dừng không phải một phép thay thế min tự do như vậy |
| Nhân tử có giá trị số bất biến theo cách viết ràng buộc | Dấu và thang ràng buộc làm đổi nhân tử |
| Phần dư dừng nhỏ đủ xác nhận nghiệm | Còn cần tính khả thi, giả thiết và loại cực trị |

## 23. Bài tập tự kiểm tra

### Bài 1: lập hệ Lagrange

Với \(\min x^2+2y^2\), \(x+y=3\), lập hệ theo quy ước dấu cộng và tìm nghiệm.

**Gợi ý lời giải:** \(2x+\lambda=0\), \(4y+\lambda=0\), \(x+y=3\), cho \((x,y,\lambda)=(2,1,-4)\).

### Bài 2: chứng minh toàn cục

Vì sao ứng viên ở bài 1 là cực tiểu toàn cục duy nhất?

**Gợi ý lời giải:** Trên miền \(y=3-x\), mục tiêu bằng \(3(x-2)^2+6\), đạt cận 6 duy nhất khi \(x=2\).

### Bài 3: các nhánh nghiệm trên đường tròn

Tìm các ứng viên của \(x^2+2y^2\) trên \(x^2+y^2=1\), giữ các trường hợp \(x=0\) hoặc \(y=0\).

**Gợi ý lời giải:** \((\pm1,0)\), \(\lambda=-1\), giá trị 1; \((0,\pm1)\), \(\lambda=-2\), giá trị 2. Hai nhóm lần lượt là cực tiểu và cực đại toàn cục.

### Bài 4: điều kiện chính quy thất bại

Với \(\min x\), \(x^2=0\), nghiệm là gì? Hệ Lagrange có nghiệm nhân tử không?

**Gợi ý lời giải:** Nghiệm khả thi duy nhất là 0, nên tối ưu. Nhưng điều kiện dừng \(1+\lambda\cdot0=0\) vô nghiệm; gradient ràng buộc bằng 0 nên định lý chính quy không áp dụng.

### Bài 5: không gian tiếp tuyến

Tại \((1,0)\) trên đường tròn đơn vị, hướng tiếp tuyến có dạng nào? Với \(\lambda=-1\), dạng toàn phương Hessian Lagrange trên hướng đó là gì?

**Gợi ý lời giải:** \(d=(0,t)\). Hessian Lagrange là \(\operatorname{diag}(0,2)\), cho \(2t^2>0\) khi \(t\ne0\).

### Bài 6: đổi thang ràng buộc

Nếu thay \(x+y-3=0\) bằng \(2x+2y-6=0\), nhân tử tương ứng với \(-4\) của mô hình đầu là bao nhiêu?

**Gợi ý lời giải:** Bằng \(-2\), vì nhân tử mới bằng nhân tử cũ chia cho 2. Biến quyết định và miền khả thi không đổi.

### Bài 7: độ nhạy

Với \(\min x^2+2y^2\), \(x+y=b\), tính \(V'(b)\) và đối chiếu nhân tử theo quy ước trong bài.

**Gợi ý lời giải:** \(V(b)=2b^2/3\), nên \(V'(b)=4b/3\). Nhân tử là \(-4b/3\), do đó \(V'=-\lambda\).

### Bài 8: hai loại phần dư

Một ứng viên có \(\nabla_x\mathcal L\) gần 0 nhưng \(c(x)\) lớn. Có thể báo nghiệm khả thi của bài toán gốc không?

**Gợi ý lời giải:** Không. Phần dư dừng và phần dư khả thi là hai điều kiện khác nhau, cả hai cần được kiểm tra theo mức yêu cầu.

### Bài 9: ràng buộc bất đẳng thức

Vì sao không được thay \(x\ge0\) bằng \(x=0\) khi tối thiểu hóa \((x-1)^2\)?

**Gợi ý lời giải:** Nghiệm đúng là 1, nằm trong miền với bất đẳng thức chùng. Đẳng thức mới ép một biên không bắt buộc và tạo bài toán khác.

## 24. Những điểm cần ghi nhớ

Nhân tử Lagrange cân bằng gradient mục tiêu với tổ hợp pháp tuyến của các ràng buộc đẳng thức. Điều kiện hạng đầy đủ của Jacobian ràng buộc là một giả thiết quan trọng để suy ra điều kiện cần tại cực trị chính quy.

Hệ Lagrange tìm ứng viên, không tự phân loại hay chứng minh tối ưu toàn cục. Độ cong đúng là Hessian của hàm Lagrange trên các hướng tiếp tuyến; trường hợp suy biến, biên khác hoặc thiếu trơn cần phân tích riêng.

Cấu trúc lồi với đẳng thức affine hoặc một cận toàn miền của hàm Lagrange có thể cung cấp chứng cứ toàn cục. Khi tính số và diễn giải nhân tử, phải giữ rõ tính khả thi, phần dư dừng, dấu, thang đo và các giả thiết của kết luận độ nhạy.
