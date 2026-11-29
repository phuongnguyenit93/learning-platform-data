# Điểm dừng, cực trị và điểm yên ngựa

Tìm được một điểm có gradient bằng 0 chưa có nghĩa đã tìm được nghiệm tối ưu. Tại điểm đó, hàm có thể nhỏ nhất trong lân cận, lớn nhất trong lân cận, hoặc tăng theo hướng này nhưng giảm theo hướng khác. Những trường hợp này có thể có cùng thông tin bậc nhất và chỉ khác ở cấu trúc bậc hai hoặc cao hơn.

Bài học xây dựng các định nghĩa, giải thích điều kiện cần tại điểm trong, chứng minh tiêu chuẩn Hessian và nêu rõ những trường hợp tiêu chuẩn không quyết định được. Một ví dụ đa thức có chín điểm dừng sẽ kết nối toàn bộ quy trình từ tìm ứng viên đến chứng minh bản chất cực trị.

## 1. Điểm cực tiểu và cực đại địa phương

Cho \(f:D\subseteq\mathbb R^n\to\mathbb R\), \(a\in D\). Điểm \(a\) là cực tiểu địa phương nếu có \(r>0\) sao cho:

\[
f(x)\ge f(a)
\quad\text{với mọi }x\in D\cap B_r(a).
\]

Nếu dấu bất đẳng thức là nghiêm với mọi \(x\ne a\) trong vùng đó, ta gọi là cực tiểu địa phương nghiêm ngặt. Cực đại được định nghĩa bằng cách đảo chiều bất đẳng thức.

Định nghĩa chỉ so sánh những điểm đủ gần và thuộc miền. Nó không yêu cầu \(f\) khả vi hoặc miền mở, dù những tiêu chuẩn dùng đạo hàm về sau sẽ cần thêm giả thiết.

Ví dụ \(f(x,y)=x^2+y^2\) có cực tiểu nghiêm ngặt tại gốc vì giá trị ở mọi điểm khác gốc đều dương. Với \(f(x,y)=x^2\), mọi điểm \((0,y_0)\) đều là cực tiểu, nhưng không nghiêm ngặt: đi theo trục \(y\) vẫn giữ giá trị bằng 0.

Một hàm hằng có mọi điểm vừa là cực tiểu vừa là cực đại không nghiêm ngặt. Vì vậy cần giữ rõ từ “nghiêm ngặt” khi kết luận tính duy nhất trong một lân cận.

## 2. Cực trị toàn cục khác cực trị địa phương

Cực tiểu toàn cục tại \(a\) yêu cầu:

\[
f(x)\ge f(a)\quad\text{với mọi }x\in D.
\]

Mọi cực tiểu toàn cục là cực tiểu địa phương, nhưng chiều đảo không đúng. Một vùng nhỏ có thể thấp hơn những điểm xung quanh nó, trong khi ở nơi khác còn có giá trị thấp hơn.

Ví dụ một biến:

\[
f(x)=x^2-x^4
\]

có cực tiểu địa phương nghiêm ngặt tại 0: với \(0<|x|<1\), \(f(x)=x^2(1-x^2)>0=f(0)\). Nhưng khi \(|x|\to\infty\), \(f(x)\to-\infty\), nên 0 không là cực tiểu toàn cục.

Trong nhiều biến, có thể dùng \(F(x,y)=x^2-x^4+y^2\) để có cùng hiện tượng tại gốc. Hessian dương tại một điểm có thể chứng minh cực tiểu gần điểm đó, không tự chứng minh một cận dưới trên toàn miền.

Từ “nghiệm tối ưu” phải đi kèm phạm vi đang xét: địa phương hay toàn cục, trên toàn không gian hay trên một miền ràng buộc.

## 3. Điểm dừng và điểm tới hạn

Với hàm khả vi trên một miền mở, \(a\) là **điểm dừng** nếu:

\[
\boxed{\nabla f(a)=0.}
\]

Mọi đạo hàm theo hướng tại đó đều bằng 0. Đây là một điều kiện bậc nhất, chưa phân loại điểm.

Thuật ngữ “điểm tới hạn” đôi khi được dùng rộng hơn để bao gồm điểm mà đạo hàm không tồn tại. Bài này dùng “điểm dừng” theo nghĩa gradient tồn tại và bằng 0, đồng thời xét riêng các điểm không trơn hoặc biên khi cần tìm cực trị trên toàn miền.

Ví dụ \(|x|\) có cực tiểu tại 0 nhưng không có đạo hàm tại 0, nên không phải điểm dừng theo quy ước trên. Ngược lại, \(x^2-y^2\) có gradient bằng 0 tại gốc nhưng không có cực đại hay cực tiểu ở đó.

Nếu dùng một công cụ giải phương trình \(\nabla f=0\), nó chỉ tìm những ứng viên trong lớp trơn mà phương trình mô tả. Các ứng viên ở biên và những điểm không khả vi không tự xuất hiện trong danh sách đó.

## 4. Điều kiện cần tại điểm cực trị trong miền mở

Giả sử \(f\) khả vi tại điểm trong \(a\) và có cực tiểu hoặc cực đại địa phương ở đó. Khi giữ mọi tọa độ khác cố định, mỗi hàm một biến theo tọa độ cũng có cực trị tại giá trị tương ứng.

Theo điều kiện Fermat một biến:

\[
\frac{\partial f}{\partial x_i}(a)=0
\qquad(i=1,\ldots,n).
\]

Vậy:

\[
\boxed{\text{Cực trị địa phương tại điểm trong, khả vi}
\Rightarrow\nabla f(a)=0.}
\]

Một cách nhìn khác: nếu \(g=\nabla f(a)\ne0\), hướng \(-g\) làm hàm giảm với bước dương đủ nhỏ, còn hướng \(g\) làm tăng. Vì \(a\) là điểm trong, cả hai hướng đều hợp lệ khi bước đủ nhỏ; do đó không thể có cực trị.

Điều kiện điểm trong rất quan trọng. Trên miền \([0,1]\), hàm \(f(x)=x\) có cực tiểu tại 0 và cực đại tại 1 dù đạo hàm bằng 1. Các hướng giúp giảm hoặc tăng hơn nữa bị miền loại bỏ.

## 5. Định nghĩa điểm yên ngựa đang dùng

Trong bài học này, với hàm khả vi tại điểm trong, một điểm dừng \(a\) là điểm yên ngựa nếu trong mọi lân cận của \(a\) có cả:

\[
x_+\text{ với }f(x_+)>f(a),
\qquad
x_-\text{ với }f(x_-)<f(a).
\]

Tức là ở gần đến đâu cũng tìm được đầu vào làm hàm cao hơn và thấp hơn. Không có một lân cận chỉ gồm những giá trị cùng ở một phía của \(f(a)\).

Ví dụ:

\[
f(x,y)=x^2-y^2.
\]

Tại gốc gradient bằng 0. Theo trục \(x\), giá trị bằng \(x^2>0\); theo trục \(y\), giá trị bằng \(-y^2<0\). Gốc là điểm yên ngựa.

Để chứng minh yên ngựa, tìm hai đường đi cho các giá trị trái phía là đủ. Để chứng minh cực tiểu, chỉ kiểm tra một số hướng không đủ: phải khống chế mọi đầu vào trong một lân cận.

Cần giữ rõ định nghĩa đang dùng khi làm việc với thuật ngữ “saddle” trong những lĩnh vực khác; bài này xét sự thay đổi của một hàm vô hướng quanh một điểm dừng.

## 6. Hessian lưu thông tin bậc hai

Nếu \(f\) có đạo hàm riêng cấp hai, ma trận Hessian là:

\[
H_f(x)=\left(\frac{\partial^2 f}
{\partial x_i\partial x_j}(x)\right)_{i,j=1}^n.
\]

Khi \(f\in C^2\) trong một lân cận, các đạo hàm hỗn hợp bằng nhau, nên Hessian đối xứng.

Khai triển Taylor cấp hai tại \(a\):

\[
f(a+h)=f(a)+\nabla f(a)^{\mathsf T}h
+\frac12h^{\mathsf T}H_f(a)h+o(\|h\|_2^2).
\]

Tại điểm dừng, hạng tuyến tính biến mất:

\[
\boxed{f(a+h)-f(a)
=\frac12h^{\mathsf T}H_f(a)h+o(\|h\|_2^2).}
\]

Dạng toàn phương \(h^{\mathsf T}Hh\) mô tả độ cong bậc hai theo hướng \(h\). Vì vậy dấu của dạng toàn phương là cơ sở của tiêu chuẩn phân loại.

Hessian chỉ được đánh giá tại điểm đang xét trong công thức này. Tính dương tại một điểm không đồng nghĩa Hessian dương trên toàn miền, còn phần dư phải được kiểm soát khi chuyển dấu của dạng bậc hai thành kết luận về hàm thật.

## 7. Tiêu chuẩn Hessian và các giả thiết

Giả sử \(f\in C^2\) quanh điểm dừng \(a\). Khi đó:

| Hessian tại \(a\) | Kết luận |
|---|---|
| Xác định dương | Cực tiểu địa phương nghiêm ngặt |
| Xác định âm | Cực đại địa phương nghiêm ngặt |
| Không xác định, có cả trị riêng dương và âm | Điểm yên ngựa |
| Nửa xác định dương hoặc âm nhưng suy biến | Chưa đủ kết luận từ Hessian tại điểm |

Với ma trận đối xứng, xác định dương nghĩa mọi trị riêng dương; xác định âm nghĩa mọi trị riêng âm. Không xác định nghĩa tồn tại cả hướng làm dạng toàn phương dương và hướng làm nó âm.

Một điều kiện cần ở cực tiểu địa phương là Hessian nửa xác định dương; tại cực đại là nửa xác định âm. Nhưng các điều kiện nửa xác định này một mình không đủ để phân loại.

Bảng kết luận bắt đầu với giả thiết điểm dừng. Nếu gradient khác 0 ở điểm trong, dù Hessian dương, điểm vẫn không phải cực tiểu tại đó. Ví dụ \(f(x,y)=x^2+y^2+x\) có Hessian dương ở gốc nhưng gradient tại gốc khác 0.

## 8. Vì sao xác định dương cho cực tiểu nghiêm ngặt?

Gọi \(H=H_f(a)\) xác định dương. Định lý phổ cho một số \(\mu>0\), là trị riêng nhỏ nhất, sao cho:

\[
h^{\mathsf T}Hh\ge\mu\|h\|_2^2.
\]

Vì phần dư Taylor là \(o(\|h\|_2^2)\), có một lân cận trong đó trị tuyệt đối phần dư không vượt \(\mu\|h\|_2^2/4\). Khi \(h\ne0\) đủ nhỏ:

\[
f(a+h)-f(a)
\ge\frac\mu2\|h\|_2^2-\frac\mu4\|h\|_2^2
=\frac\mu4\|h\|_2^2>0.
\]

Vậy cực tiểu nghiêm ngặt được chứng minh theo mọi hướng cùng lúc. Thay \(f\) bằng \(-f\) cho trường hợp xác định âm và cực đại.

Nếu \(H\) không xác định, chọn vectơ riêng đơn vị \(u,v\) với trị riêng \(\lambda_+>0\), \(\lambda_-<0\). Theo các đường \(a+tu\), \(a+tv\):

\[
f(a+tu)-f(a)=\frac12\lambda_+t^2+o(t^2)>0,
\]

\[
f(a+tv)-f(a)=\frac12\lambda_-t^2+o(t^2)<0
\]

khi \(t\ne0\) đủ nhỏ. Do đó có các giá trị hai phía trong mọi lân cận, chứng minh yên ngựa.

## 9. Công thức kiểm tra nhanh trong hai biến

Tại điểm dừng \((a,b)\), với \(f\in C^2\), đặt:

\[
H=\begin{pmatrix}f_{xx}&f_{xy}\\f_{xy}&f_{yy}\end{pmatrix},
\qquad
\Delta=f_{xx}f_{yy}-f_{xy}^2,
\]

trong đó mọi đạo hàm đều lấy tại \((a,b)\).

Kết luận:

- \(\Delta>0\), \(f_{xx}>0\): cực tiểu nghiêm ngặt.
- \(\Delta>0\), \(f_{xx}<0\): cực đại nghiêm ngặt.
- \(\Delta<0\): yên ngựa.
- \(\Delta=0\): tiêu chuẩn này chưa quyết định.

Với \(\Delta>0\), hai trị riêng cùng dấu; dấu \(f_{xx}\) xác định dấu chung. Với \(\Delta<0\), hai trị riêng trái dấu.

Không được chỉ nhìn định thức dương rồi kết luận cực tiểu: \(H=-I_2\) có định thức dương nhưng xác định âm, cho cực đại tại điểm dừng thích hợp.

Trong số chiều lớn hơn, dấu của định thức một mình càng không đủ mô tả dấu của mọi trị riêng. Cần dùng cấu trúc xác định dương, xác định âm hoặc thông tin phổ thích hợp.

## 10. Một hàm có chín điểm dừng

Xét:

\[
f(x,y)=x^4+y^4-2x^2-2y^2.
\]

Đạo hàm riêng:

\[
f_x=4x(x^2-1),
\qquad
f_y=4y(y^2-1).
\]

Điều kiện điểm dừng yêu cầu:

\[
x\in\{-1,0,1\},
\qquad y\in\{-1,0,1\}.
\]

Có đúng chín cặp ứng viên. Hessian là:

\[
H_f(x,y)=\begin{pmatrix}
12x^2-4&0\\
0&12y^2-4
\end{pmatrix}.
\]

Phân loại:

| Các điểm | Hessian | Loại điểm | Giá trị hàm |
|---|---|---|---:|
| \((0,0)\) | \(\operatorname{diag}(-4,-4)\) | Cực đại địa phương nghiêm ngặt | 0 |
| \((\pm1,\pm1)\) | \(\operatorname{diag}(8,8)\) | Cực tiểu địa phương nghiêm ngặt | -2 |
| \((\pm1,0)\) | \(\operatorname{diag}(8,-4)\) | Yên ngựa | -1 |
| \((0,\pm1)\) | \(\operatorname{diag}(-4,8)\) | Yên ngựa | -1 |

Ở hàng \((\pm1,\pm1)\), hai dấu được chọn độc lập, nên có bốn điểm. Hai hàng yên ngựa có tổng cộng bốn điểm.

Để xác định toàn cục, viết lại:

\[
f(x,y)=(x^2-1)^2+(y^2-1)^2-2\ge-2.
\]

Dấu bằng đúng tại bốn điểm \((\pm1,\pm1)\), nên đó còn là các cực tiểu toàn cục. Gốc không là cực đại toàn cục vì \(f(x,0)\to+\infty\) khi \(|x|\to\infty\).

Ví dụ cho thấy hai tầng lập luận: Hessian phân loại cục bộ, còn đẳng thức tổng bình phương chứng minh cận toàn cục.

## 11. Hessian suy biến: cần xét cao hơn

Nếu Hessian có trị riêng 0, hạng bậc hai không kiểm soát được mọi hướng. Các hạng cao hơn có thể quyết định những bản chất khác nhau.

Tại gốc, ba hàm:

\[
f_1(x,y)=x^4+y^4,
\]

\[
f_2(x,y)=-x^4-y^4,
\]

\[
f_3(x,y)=x^4-y^4
\]

đều có gradient 0 và Hessian bằng ma trận 0. Nhưng lần lượt gốc là cực tiểu nghiêm ngặt, cực đại nghiêm ngặt và yên ngựa.

Ngay khi Hessian nửa xác định dương nhưng không bằng 0, vẫn chưa đủ. Hai hàm:

\[
g_1(x,y)=x^2+y^4,
\qquad
 g_2(x,y)=x^2-y^4
\]

cùng có Hessian \(\operatorname{diag}(2,0)\) tại gốc. Hàm đầu có cực tiểu nghiêm ngặt; hàm sau có yên ngựa vì theo trục \(y\) giá trị âm, theo trục \(x\) giá trị dương.

Vì vậy “Hessian nửa xác định dương” là điều kiện cần ở cực tiểu trơn, không phải kết luận đủ khi chỉ biết nó tại một điểm. Có thể cần phân tích trực tiếp, tổng bình phương hoặc những hạng Taylor cao hơn trên các hướng còn suy biến.

## 12. Kiểm tra theo mọi đường thẳng vẫn có thể chưa đủ

Một ví dụ tinh tế là:

\[
f(x,y)=(y-x^2)(y-2x^2)
=y^2-3x^2y+2x^4.
\]

Gốc là điểm dừng và Hessian tại gốc là \(\operatorname{diag}(0,2)\), nửa xác định dương.

Trên một đường thẳng \(y=mx\), với \(m\ne0\):

\[
f(x,mx)=m^2x^2-3mx^3+2x^4
=x^2(m^2-3mx+2x^2),
\]

dương khi \(x\ne0\) đủ gần 0. Trên trục \(y=0\), hàm bằng \(2x^4>0\); trên trục \(x=0\), bằng \(y^2>0\). Hạn chế của hàm trên mỗi đường thẳng qua gốc đều có cực tiểu nghiêm ngặt tại gốc.

Nhưng trên đường cong \(y=\tfrac32x^2\):

\[
f\left(x,\frac32x^2\right)
=\left(\frac12x^2\right)\left(-\frac12x^2\right)
=-\frac14x^4<0
\]

khi \(x\ne0\). Theo trục \(x\) lại có giá trị dương, nên gốc là yên ngựa.

Khoảng đủ nhỏ để có dấu dương trên từng đường thẳng có thể phụ thuộc đường. Không có một lân cận chung kiểm soát tất cả các điểm. Cực tiểu nhiều biến yêu cầu một lân cận theo toàn bộ đầu vào, không phải một tập kết luận một biến tách rời theo từng hướng.

## 13. Tồn tại cực trị và tìm được cực trị là hai câu hỏi

Nếu \(f\) liên tục trên một tập compact không rỗng trong \(\mathbb R^n\), nó đạt cực tiểu và cực đại toàn cục. Trong số chiều hữu hạn, đóng và bị chặn là điều kiện đủ để miền compact.

Định lý bảo đảm tồn tại, không cung cấp trực tiếp tọa độ nghiệm. Để tìm, vẫn cần phân tích điểm trong, biên và những cấu trúc đặc biệt.

Trên miền không compact, cực trị có thể không được đạt dù có cận. Ví dụ:

\[
f(x,y)=e^x+y^2
\]

luôn dương, có infimum bằng 0 khi \(x\to-\infty,y=0\), nhưng không đạt 0 tại điểm hữu hạn nào.

Ngược lại, có thể có cực tiểu trên toàn \(\mathbb R^n\) nếu hàm tăng ra vô cực khi đầu vào đi xa. Với hàm liên tục thỏa:

\[
f(x)\to+\infty\quad\text{khi }\|x\|_2\to\infty,
\]

các điểm đủ xa có giá trị cao hơn một mức đã chọn, nên việc tìm cực tiểu được thu về một miền đóng bị chặn đủ lớn. Tính chất này thường gọi là tính cưỡng bức.

Hàm đa thức chín điểm dừng trong bài có tính chất đó và đạt cực tiểu toàn cục. Tuy nhiên việc phân loại từng điểm vẫn cần những lập luận đã thực hiện.

## 14. Biên và cực trị có ràng buộc

Nếu miền không mở, cần xét các thay đổi khả thi. Một điểm tối ưu trên miền có thể không phải điểm dừng trong không gian bao quanh.

Ví dụ tối ưu:

\[
f(x,y)=x^2+2y^2
\]

trên đường tròn \(x^2+y^2=1\). Thay \(x=\cos t,y=\sin t\):

\[
f=1+\sin^2t.
\]

Giá trị nhỏ nhất 1 đạt tại \((\pm1,0)\), lớn nhất 2 đạt tại \((0,\pm1)\). Gradient đầy đủ \((2x,4y)\) không bằng 0 tại những điểm này, vì chuyển động theo pháp tuyến bị ràng buộc loại bỏ.

Tại một điểm thường của ràng buộc đẳng thức \(c(x)=0\), với \(\nabla c\ne0\), một điều kiện cần cho cực trị trơn là:

\[
\nabla f=\lambda\nabla c.
\]

Nó nói gradient mục tiêu trực giao với mọi hướng tiếp tuyến khả thi. Đây là ý tưởng nhân tử Lagrange; điều kiện song song chỉ tạo các ứng viên, không tự phân loại cực trị.

Với ràng buộc cong, phân loại bậc hai phải xét cả hình học ràng buộc, thường thông qua Hessian của hàm Lagrange trên các hướng tiếp tuyến. Chỉ nhìn Hessian mục tiêu trong toàn không gian có thể không trả lời đúng câu hỏi trên miền ràng buộc.

Với một miền có biên nhiều đoạn hoặc góc, có thể phải xét từng cạnh, từng mặt, giao của chúng và các đỉnh, cùng những điểm trong. Danh sách điểm dừng trong miền mở không đủ để tìm cực trị trên toàn miền đó.

## 15. Khi tính lồi cho phép kết luận toàn cục

Trên miền lồi, hàm khả vi lồi thỏa:

\[
f(y)\ge f(x)+\nabla f(x)^{\mathsf T}(y-x).
\]

Nếu \(\nabla f(a)=0\), suy ra \(f(y)\ge f(a)\) với mọi \(y\) trong miền: mọi điểm dừng là cực tiểu toàn cục.

Nếu hàm lồi nghiêm ngặt, cực tiểu toàn cục nếu tồn tại là duy nhất. Lồi nghiêm ngặt không tự bảo đảm tồn tại trên mọi miền, nên vẫn cần xem miền và hành vi ở biên hoặc vô cực.

Với \(f\in C^2\) trên miền mở lồi, Hessian nửa xác định dương tại mọi điểm là một tiêu chuẩn cho tính lồi. Điểm quan trọng là **mọi điểm trong miền**, không chỉ tại một ứng viên.

Ví dụ bình phương tối thiểu:

\[
f(x)=\frac12\|Ax-b\|_2^2
\]

có Hessian \(A^{\mathsf T}A\), nửa xác định dương khắp nơi. Mọi nghiệm của phương trình chuẩn là cực tiểu toàn cục. Nếu \(A\) hạng cột đầy đủ, Hessian xác định dương và nghiệm duy nhất.

Nếu \(A\) thiếu hạng, có thể có cả một tập điểm dừng và cực tiểu toàn cục. Sự không duy nhất của tham số không mâu thuẫn với tính lồi; muốn duy nhất cần thêm điều kiện mạnh hơn.

## 16. Điểm yên ngựa và thuật toán dùng gradient

Với hàm trơn, một điểm có gradient 0 làm bước hạ gradient chính xác:

\[
x_{k+1}=x_k-\eta\nabla f(x_k)
\]

giữ nguyên nếu bắt đầu đúng tại đó, bất kể điểm là cực tiểu, cực đại hay yên ngựa. Vì vậy “thuật toán không đổi nữa” chưa tự xác nhận loại điểm.

Xét \(f(x,y)=x^2-y^2\). Một bước hạ gradient là:

\[
x_{k+1}=(1-2\eta)x_k,
\qquad
 y_{k+1}=(1+2\eta)y_k.
\]

Với \(0<\eta<1\), thành phần \(x\) bị co về 0, còn thành phần \(y\ne0\) tăng về độ lớn và làm mục tiêu giảm. Nếu bắt đầu với \(y_0=0\), phép lặp chính xác giữ mãi \(y_k=0\) và có thể tiến về yên ngựa theo trục đó.

Một chút thay đổi theo hướng độ cong âm có thể làm hành vi khác đi, nhưng không được từ ví dụ này suy ra một bảo đảm phổ quát rằng mọi thuật toán, mọi khởi tạo hoặc mọi nhiễu đều thoát mọi yên ngựa.

Nếu Hessian tại điểm dừng có trị riêng âm, hướng riêng tương ứng cho một hướng giảm bậc hai đối với bài toán tối thiểu hóa. Các thuật toán dùng thông tin bậc hai có thể khai thác điều đó, trong khi gradient đơn thuần tại chính điểm bằng 0 không cung cấp hướng.

## 17. Một bước Newton không tự là bước tìm cực tiểu

Tuyến tính hóa gradient quanh \(x\):

\[
\nabla f(x+s)\approx\nabla f(x)+H_f(x)s.
\]

Đặt xấp xỉ bằng 0 tạo phương trình bước Newton:

\[
H_f(x)s=-\nabla f(x).
\]

Mục tiêu trực tiếp của phương trình này là tìm nghiệm của \(\nabla f=0\), không tự ưu tiên cực tiểu. Nếu Hessian không xác định, bước có thể không là hướng giảm.

Ví dụ với \(f(x,y)=x^2-y^2\), Hessian \(\operatorname{diag}(2,-2)\) khả nghịch. Bước Newton từ mọi điểm đưa thẳng về gốc, vốn là yên ngựa.

Nếu Hessian xác định dương và gradient khác 0, bước \(s=-H^{-1}\nabla f\) thỏa:

\[
\nabla f^{\mathsf T}s=-\nabla f^{\mathsf T}H^{-1}\nabla f<0,
\]

nên là hướng giảm. Nhưng độ dài bước hữu hạn và phạm vi xấp xỉ vẫn cần quản lý.

Phân biệt bài toán “tìm điểm dừng” và “tìm cực tiểu” giúp diễn giải đúng đầu ra của bộ giải hệ đạo hàm, Newton và các tiêu chí dừng số học.

## 18. Java: phân loại các ứng viên đã biết bằng Hessian hai chiều

Mã dưới đây dùng hàm chín điểm dừng và liệt kê các ứng viên \(x,y\in\{-1,0,1\}\). Nó kiểm tra gradient, rồi áp dụng tiêu chuẩn hai chiều bằng dữ liệu số của ví dụ.

```java
public class StationaryPointExample {
    static double value(double x, double y) {
        return x * x * x * x + y * y * y * y
            - 2.0 * x * x - 2.0 * y * y;
    }

    static double[] gradient(double x, double y) {
        return new double[]{
            4.0 * x * (x * x - 1.0),
            4.0 * y * (y * y - 1.0)
        };
    }

    static String classifyKnownCandidate(double x, double y) {
        double[] g = gradient(x, y);
        if (g[0] != 0.0 || g[1] != 0.0) {
            return "Not stationary";
        }
        double fxx = 12.0 * x * x - 4.0;
        double fyy = 12.0 * y * y - 4.0;
        double fxy = 0.0;
        double determinant = fxx * fyy - fxy * fxy;

        if (determinant < 0.0) {
            return "Saddle";
        }
        if (determinant > 0.0 && fxx > 0.0) {
            return "Strict local minimum";
        }
        if (determinant > 0.0 && fxx < 0.0) {
            return "Strict local maximum";
        }
        return "Second-order test is inconclusive";
    }

    public static void main(String[] args) {
        double[] candidates = {-1.0, 0.0, 1.0};
        for (double x : candidates) {
            for (double y : candidates) {
                System.out.printf(
                    "(%g, %g): %s; value=%g%n",
                    x, y, classifyKnownCandidate(x, y), value(x, y)
                );
            }
        }
    }
}
```

Các ứng viên ở đây được tìm đầy đủ bằng phân tích \(4x(x^2-1)=4y(y^2-1)=0\) trước khi chạy ví dụ. Vòng lặp chỉ liệt kê và phân loại danh sách đó; nó không phải thuật toán tìm mọi điểm dừng của một hàm bất kỳ.

Với các số nguyên nhỏ \(-1,0,1\) và những phép toán trong ví dụ, các kiểm tra bằng 0 minh họa trực tiếp kết quả chính xác. Đối với ứng viên gần đúng và dữ liệu tổng quát, so sánh `== 0.0` hoặc dùng một ngưỡng tùy ý chưa đủ cho phân loại có chứng nhận.

Mã cũng không tự kết luận toàn cục từ nhãn cực tiểu địa phương. Bằng chứng cực tiểu toàn cục ở ví dụ đến từ biểu thức tổng bình phương, nằm ngoài phép kiểm tra Hessian cục bộ.

## 19. Phân loại số gần đúng và trị riêng gần 0

Một ứng viên do thuật toán trả về thường chỉ có \(\|\nabla f\|\) nhỏ, không chính xác bằng 0. Cần đánh giá mức nhỏ theo thang của biến, mục tiêu và độ chính xác tính đạo hàm.

Gradient nhỏ một mình không xác định khoảng cách đến một điểm dừng thật, đặc biệt khi hàm rất phẳng. Hessian tính gần đúng cũng có sai số; một trị riêng có độ lớn tương đương sai số không thể được gán chắc dấu chỉ từ những chữ số in ra.

Nếu đã có một cận sai lệch ma trận và các trị riêng cách 0 một khoảng đủ lớn, có thể xây dựng chứng nhận dấu thích hợp. Nếu không, nên báo kết quả bậc hai chưa quyết định hoặc cần phân tích thêm, thay vì biến dấu của một số rất nhỏ thành kết luận chắc chắn.

Đối xứng Hessian cũng cần được kiểm tra trong cài đặt. Với \(f\in C^2\), hai đạo hàm hỗn hợp phải bằng nhau trong số học chính xác. Sai khác lớn có thể phản ánh lỗi công thức, chỉ số hoặc phương pháp ước lượng; sai khác nhỏ có thể do làm tròn.

Lấy trung bình hai nửa của một Hessian gần đối xứng có thể là một lựa chọn xử lý số, nhưng không sửa được một gradient sai hay một mô hình không đủ trơn. Cần giữ rõ dữ liệu nào đã được thay đổi trong quá trình kiểm tra.

## 20. Thử hướng và hình vẽ có vai trò gì?

Để bác bỏ cực tiểu, chỉ cần tìm những điểm gần tùy ý có giá trị thấp hơn. Để chứng minh yên ngựa tại điểm dừng, cần thêm những điểm gần tùy ý có giá trị cao hơn. Các đường đi có công thức rõ ràng có thể cung cấp những chứng cứ này.

Ngược lại, thử hữu hạn điểm hoặc hữu hạn hướng không chứng minh mọi đầu vào gần đều có giá trị lớn hơn. Một vùng giảm hẹp hoặc một đường cong như ví dụ suy biến có thể bị lưới lấy mẫu bỏ sót.

Đồ thị ba chiều và đường đồng mức giúp nhận ra cấu trúc, nhưng độ phân giải, thang trục và phạm vi vẽ có thể che hành vi gần điểm. Đặc biệt, một hàm rất phẳng ở bậc thấp có thể nhìn như hằng trong một hình vẽ.

Một cách làm có ý nghĩa là dùng hình hoặc tính số để gợi ý hướng, sau đó chứng minh bằng Taylor có cận phần dư, tổng bình phương, tính lồi hoặc đường phản ví dụ. Những công cụ đó trả lời yêu cầu “mọi điểm đủ gần” hoặc “gần đến đâu cũng có”, thay vì chỉ báo các điểm đã quan sát.

## 21. Quy trình tìm và phân loại cực trị

Có thể thực hiện theo các bước:

1. Xác định miền, điểm trong, biên, điểm không trơn và mục tiêu địa phương hay toàn cục.
2. Trên phần khả vi trong miền mở, giải \(\nabla f=0\) và chứng minh danh sách ứng viên đầy đủ nếu cần.
3. Tính Hessian và kiểm tra giả thiết \(C^2\) quanh từng ứng viên.
4. Dùng dấu dạng toàn phương hoặc trị riêng để phân loại những trường hợp quyết định được.
5. Với Hessian suy biến, xét trực tiếp hoặc dùng bậc cao hơn, giữ kiểm soát mọi hướng và đường đi.
6. Nếu miền có ràng buộc, phân tích các phần biên và hướng khả thi bằng công cụ tương ứng.
7. Muốn kết luận toàn cục, bổ sung cận toàn miền, tính lồi, tính compact hoặc hành vi ở vô cực.
8. Với kết quả gần đúng, báo mức phần dư và giới hạn của việc xác định dấu số học.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Gradient bằng 0 chứng minh cực tiểu | Có thể là cực đại, yên ngựa hoặc một tập điểm phẳng |
| Cực tiểu nghiêm ngặt bắt buộc Hessian xác định dương | \(x^4+y^4\) tại gốc là phản ví dụ |
| Hessian nửa xác định dương tại điểm đủ chứng minh cực tiểu | Hướng suy biến có thể bị các hạng cao hơn làm giảm |
| Định thức Hessian dương luôn cho cực tiểu | Trong hai chiều còn cần dấu \(f_{xx}\); số chiều lớn cần thông tin khác |
| Kiểm tra mọi đường thẳng đủ chứng minh cực tiểu | Có thể có đường cong gây giảm |
| Cực trị trên miền ràng buộc luôn có gradient đầy đủ 0 | Hướng cải thiện có thể không khả thi |
| Cực tiểu địa phương là tốt nhất trên cả miền | Cần một chứng minh toàn cục riêng |
| Newton giải gradient bằng 0 tự tìm đúng cực tiểu | Nó cũng có thể đi tới yên ngựa hoặc cực đại |
| Thuật toán dừng là bằng chứng phân loại điểm | Cần xét cấu trúc và sai số, không chỉ độ thay đổi bước |

## 22. Bài tập tự kiểm tra

### Bài 1: điểm dừng chưa đủ

Tính gradient tại gốc cho \(x^2+y^2\), \(-x^2-y^2\), \(x^2-y^2\), rồi phân loại.

**Gợi ý lời giải:** Cả ba gradient bằng 0; lần lượt có cực tiểu nghiêm ngặt, cực đại nghiêm ngặt và yên ngựa.

### Bài 2: tiêu chuẩn hai biến

Tại một điểm dừng, Hessian là \(\begin{pmatrix}2&1\\1&3\end{pmatrix}\). Có thể kết luận gì? Nếu Hessian là \(\begin{pmatrix}-2&0\\0&-3\end{pmatrix}\) thì sao?

**Gợi ý lời giải:** Ma trận đầu có định thức 5 và \(f_{xx}=2>0\), cho cực tiểu nghiêm ngặt. Ma trận sau có định thức 6 nhưng \(f_{xx}<0\), cho cực đại nghiêm ngặt.

### Bài 3: chín ứng viên

Với \(f=x^4+y^4-2x^2-2y^2\), tìm mọi điểm dừng và số lượng từng loại.

**Gợi ý lời giải:** \(x,y\in\{-1,0,1\}\). Có một cực đại địa phương ở gốc, bốn cực tiểu tại \((\pm1,\pm1)\), bốn yên ngựa tại các điểm có một tọa độ bằng 0 và tọa độ còn lại bằng \(\pm1\).

### Bài 4: chứng minh toàn cục

Vì sao bốn cực tiểu trong bài 3 là toàn cục, còn gốc không là cực đại toàn cục?

**Gợi ý lời giải:** Viết \(f=(x^2-1)^2+(y^2-1)^2-2\ge-2\), dấu bằng tại bốn điểm. Khi \(|x|\to\infty,y=0\), \(f\to+\infty\), nên không có cực đại toàn cục tại gốc.

### Bài 5: Hessian bằng 0

Hessian tại gốc của \(x^4+y^4\) và \(x^4-y^4\) đều bằng 0. Chúng có cùng loại điểm không?

**Gợi ý lời giải:** Không. Hàm đầu có cực tiểu nghiêm ngặt; hàm sau là yên ngựa do hai trục cho giá trị trái dấu.

### Bài 6: đường cong phản ví dụ

Với \(f=(y-x^2)(y-2x^2)\), giá trị trên \(y=\tfrac32x^2\) là gì? Nó cho thấy điều gì về kiểm tra các đường thẳng?

**Gợi ý lời giải:** Giá trị \(-x^4/4<0\) khi \(x\ne0\), trong khi mỗi đường thẳng qua gốc có giá trị dương đủ gần trên đường đó. Kiểm tra các đường thẳng riêng không chứng minh cực tiểu nhiều biến.

### Bài 7: biên miền

Hàm \(f(x)=x\) trên \([0,1]\) có cực trị ở đâu? Vì sao không mâu thuẫn điều kiện gradient bằng 0?

**Gợi ý lời giải:** Cực tiểu ở 0, cực đại ở 1. Đây là các điểm biên, không thỏa giả thiết điểm trong với hai chiều thay đổi đều khả thi.

### Bài 8: tính lồi

Vì sao mọi nghiệm phương trình chuẩn của bình phương tối thiểu là cực tiểu toàn cục, thay vì chỉ là một điểm dừng chưa phân loại?

**Gợi ý lời giải:** Hàm mục tiêu lồi do Hessian \(A^{\mathsf T}A\) nửa xác định dương khắp nơi. Với hàm lồi khả vi, gradient 0 chứng minh tối ưu toàn cục.

### Bài 9: bước Newton tới yên ngựa

Tính bước Newton cho \(f(x,y)=x^2-y^2\). Đầu ra một bước từ điểm bất kỳ là gì?

**Gợi ý lời giải:** \(H=\operatorname{diag}(2,-2)\), \(\nabla f=(2x,-2y)\), nên \(s=(-x,-y)\). Một bước đưa về gốc, vốn là yên ngựa; giải điều kiện dừng không tự ưu tiên cực tiểu.

## 23. Những điểm cần ghi nhớ

Cực trị địa phương so sánh trong một lân cận; cực trị toàn cục so sánh trên toàn miền. Điểm dừng chỉ có gradient bằng 0, còn điểm yên ngựa có những giá trị cao hơn và thấp hơn ở gần tùy ý.

Với hàm \(C^2\) tại điểm dừng, Hessian xác định dương hoặc âm cho cực tiểu hoặc cực đại nghiêm ngặt; Hessian không xác định cho yên ngựa. Hessian suy biến có thể không quyết định được và cần phân tích cao hơn hoặc trực tiếp.

Biên, ràng buộc, tính lồi và hành vi toàn miền quyết định những kết luận mà thông tin cục bộ không tự cung cấp. Khi dùng thuật toán, phải phân biệt việc tìm một điểm dừng gần đúng với việc chứng minh loại điểm và mức tối ưu của nó.
