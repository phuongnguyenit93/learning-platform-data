# Điều kiện bậc nhất và bậc hai cho cực trị

Đạo hàm giúp loại bỏ những điểm không thể là cực trị và nhận diện những ứng viên cần xét tiếp. Nhưng “thỏa một phương trình đạo hàm” và “đã chứng minh tối ưu” là hai kết luận khác nhau. Điều kiện cần chỉ buộc mọi nghiệm thích hợp phải thỏa nó; điều kiện đủ mới cho phép suy ra một loại cực trị từ các giả thiết đã kiểm tra.

Bài học trình bày các điều kiện cho điểm trong của bài toán không ràng buộc, giải thích bằng hướng dịch chuyển và Taylor, rồi xét những thay đổi khi có biên, ràng buộc hoặc thiếu tính trơn.

## 1. Phạm vi và hai loại mệnh đề

Xét hàm

\[
f:D\subseteq\mathbb R^n\to\mathbb R
\]

và điểm \(x_*\) nằm trong phần trong của miền. Điểm này là cực tiểu địa phương nếu có \(\delta>0\) sao cho

\[
f(x_*)\le f(x)
\quad\text{khi }\|x-x_*\|_2<\delta.
\]

Nếu dấu nghiêm ngặt đúng với mọi \(x\ne x_*\) đủ gần, ta có cực tiểu địa phương nghiêm ngặt. Cực đại được định nghĩa bằng cách đảo dấu so sánh.

Trong một bài toán cực tiểu:

- **Điều kiện cần:** nếu \(x_*\) là cực tiểu và các giả thiết đúng, thì điều kiện phải được thỏa mãn.
- **Điều kiện đủ:** nếu điểm thỏa một bộ điều kiện cùng các giả thiết, thì có thể kết luận nó là cực tiểu.

Thỏa một điều kiện cần không tự làm nó thành điều kiện đủ. Khi đọc một tiêu chuẩn, cần giữ cả chiều suy luận lẫn các giả thiết về miền và tính khả vi.

## 2. Điều kiện cần bậc nhất: gradient bằng không

Nếu \(f\) khả vi tại điểm cực tiểu hoặc cực đại địa phương trong \(x_*\), thì

\[
\boxed{\nabla f(x_*)=0.}
\]

Điểm thỏa phương trình này được gọi là **điểm dừng**.

### Chứng minh bằng các hướng

Với một vectơ \(v\) bất kỳ, xét

\[
\varphi(t)=f(x_*+tv).
\]

Vì \(x_*\) là điểm trong, các bước theo cả hai dấu của \(t\) đều hợp lệ khi đủ nhỏ. Hàm \(\varphi\) có cực trị tại \(0\), nên đạo hàm một biến phải bằng không:

\[
\varphi'(0)=\nabla f(x_*)^Tv=0.
\]

Điều này đúng với mọi \(v\), đặc biệt các vectơ đơn vị tọa độ, nên mọi thành phần gradient đều bằng không.

Tính khả vi và khả năng dịch chuyển theo cả hai phía đóng vai trò cụ thể trong lập luận. Ở biên miền hoặc tại một góc không khả vi, kết luận không được áp nguyên theo cách này.

## 3. Nếu gradient khác không, có một hướng giảm nhỏ

Khi \(f\) khả vi tại \(x\) và \(g=\nabla f(x)\ne0\), chọn hướng \(-g\). Khả vi cho

\[
f(x-\alpha g)
=f(x)-\alpha\|g\|_2^2+o(\alpha)
\quad\text{khi }\alpha\to0^+.
\]

Phần âm bậc nhất thắng phần dư khi \(\alpha\) đủ nhỏ, nên có bước làm giảm giá trị. Tương tự, hướng \(+g\) tạo tăng giá trị đủ gần.

Vì vậy, tại một điểm trong khả vi có gradient khác không, không thể có cực tiểu hoặc cực đại địa phương.

Kết luận chỉ bảo đảm bước đủ nhỏ và còn ở trong miền. Nó không nói mọi độ dài bước theo \(-g\) đều giảm hàm. Một bước quá lớn có thể vượt qua vùng mà phần tuyến tính chi phối.

## 4. Điểm dừng là ứng viên, chưa phải cực trị

Bốn ví dụ cơ bản:

| Hàm | Tại gốc | Loại điểm |
|---|---|---|
| \(f(x)=x^2\) | \(f'(0)=0\) | Cực tiểu nghiêm ngặt |
| \(f(x)=-x^2\) | \(f'(0)=0\) | Cực đại nghiêm ngặt |
| \(f(x)=x^3\) | \(f'(0)=0\) | Không là cực tiểu hay cực đại |
| \(f(x,y)=x^2-y^2\) | \(\nabla f(0,0)=0\) | Điểm yên ngựa |

Ở điểm yên ngựa, có các điểm tùy gần cho giá trị lớn hơn và cũng có các điểm tùy gần cho giá trị nhỏ hơn.

Giải hệ \(\nabla f=0\) chỉ tạo một danh sách ứng viên trong phần miền trơn bên trong. Cần bước phân loại hoặc một lập luận khác để xác định vai trò của từng điểm.

## 5. Hessian và mô hình bậc hai tại điểm dừng

Giả sử \(f\in C^2\) gần \(x_*\). Hessian là ma trận đạo hàm cấp hai,

\[
H_f(x)=\left[
\frac{\partial}{\partial x_j}
\left(\frac{\partial f}{\partial x_i}\right)(x)
\right]_{i,j}.
\]

Dưới giả thiết này, Hessian đối xứng. Taylor bậc hai cho

\[
f(x_*+h)-f(x_*)
=\nabla f(x_*)^Th
+\frac12h^TH_f(x_*)h+o(\|h\|_2^2).
\]

Nếu \(x_*\) là điểm dừng, phần bậc nhất mất đi:

\[
\boxed{
f(x_*+h)-f(x_*)
=\frac12h^TH_f(x_*)h+o(\|h\|_2^2).}
\]

Dấu của dạng toàn phương \(h^THh\) mô tả thay đổi bậc hai theo mọi hướng. Các phần tử ngoài đường chéo có thể quyết định dấu khi nhiều tọa độ thay đổi cùng lúc.

Với vectơ hướng \(v\), đạo hàm cấp hai của \(t\mapsto f(x_*+tv)\) tại \(0\) là

\[
v^TH_f(x_*)v.
\]

## 6. Điều kiện cần bậc hai

Nếu \(x_*\) là cực tiểu địa phương trong và \(f\in C^2\) gần đó, thì

\[
\boxed{\nabla f(x_*)=0,
\qquad H_f(x_*)\succeq0.}
\]

Ký hiệu \(H\succeq0\) nghĩa là **bán xác định dương**:

\[
v^THv\ge0\quad\text{với mọi }v.
\]

Với cực đại, điều kiện cần tương ứng là gradient bằng không và Hessian bán xác định âm.

### Vì sao mọi hướng phải có độ cong không âm?

Tại cực tiểu, với \(t\) đủ nhỏ,

\[
f(x_*+tv)+f(x_*-tv)-2f(x_*)\ge0.
\]

Chia cho \(t^2\) và dùng khai triển cấp hai, giới hạn bằng \(v^TH_f(x_*)v\), nên số này không âm với mọi \(v\).

Hệ quả loại trừ rất hữu ích: nếu Hessian tại một điểm dừng có một trị riêng âm, điểm đó không thể là cực tiểu trong. Nếu có một trị riêng dương, điểm đó không thể là cực đại trong.

Tuy nhiên, bán xác định dương chỉ là điều kiện cần, chưa phải đủ cho cực tiểu. Những hướng có độ cong bậc hai bằng không có thể chịu tác động của các bậc cao hơn.

## 7. Điều kiện đủ bậc hai và phân loại điểm dừng

Giả sử \(\nabla f(x_*)=0\), \(f\in C^2\) gần điểm. Khi đó:

| Hessian tại \(x_*\) | Kết luận |
|---|---|
| Xác định dương | Cực tiểu địa phương nghiêm ngặt |
| Xác định âm | Cực đại địa phương nghiêm ngặt |
| Không xác định, có cả hướng dương và âm | Điểm yên ngựa |
| Bán xác định nhưng có trị riêng bằng không | Phép thử này chưa kết luận đầy đủ |

Với Hessian đối xứng, xác định dương tương đương mọi trị riêng dương; xác định âm tương đương mọi trị riêng âm; không xác định tương đương có cả trị riêng dương và âm.

### Chứng minh cho cực tiểu

Nếu trị riêng nhỏ nhất là \(\lambda_{\min}>0\),

\[
h^TH_f(x_*)h\ge\lambda_{\min}\|h\|_2^2.
\]

Với \(h\) đủ nhỏ, phần dư Taylor có trị tuyệt đối không quá \(\lambda_{\min}\|h\|_2^2/4\). Vì vậy,

\[
f(x_*+h)-f(x_*)
\ge\frac{\lambda_{\min}}4\|h\|_2^2>0
\]

khi \(h\ne0\). Điều này cho cực tiểu nghiêm ngặt.

Đối với Hessian không xác định, chọn một vectơ riêng có trị riêng dương và một vectơ riêng có trị riêng âm. Dịch chuyển đủ nhỏ theo hai hướng này tạo hai dấu khác nhau cho độ thay đổi, nên không thể là cực trị.

## 8. Phép thử hai biến và kiểm tra dấu ma trận

Trong hai biến, tại điểm dừng, đặt

\[
\Delta=f_{xx}f_{yy}-f_{xy}^2,
\]

với các đạo hàm tính tại điểm đó. Dưới giả thiết \(C^2\):

- \(\Delta>0\), \(f_{xx}>0\): cực tiểu nghiêm ngặt.
- \(\Delta>0\), \(f_{xx}<0\): cực đại nghiêm ngặt.
- \(\Delta<0\): điểm yên ngựa.
- \(\Delta=0\): chưa kết luận bằng phép thử này.

Các phần tử đường chéo dương không đủ. Chẳng hạn,

\[
H=\begin{bmatrix}2&4\\4&2\end{bmatrix}
\]

có định thức \(-12<0\), nên không xác định dù hai phần tử đường chéo đều dương.

Với ma trận đối xứng kích thước lớn hơn, có thể xét trị riêng. Một tiêu chuẩn khác cho xác định dương là mọi định thức con chính đầu đều dương:

\[
\det H_{1:k,1:k}>0,\qquad k=1,\ldots,n.
\]

Đây là tiêu chuẩn Sylvester cho xác định dương. Không nên rút nó thành việc chỉ kiểm tra định thức của cả ma trận, hoặc dùng các điều kiện đó như một phép thử đầy đủ cho mọi trường hợp bán xác định.

## 9. Ví dụ đầy đủ: tìm ứng viên, phân loại và chứng minh toàn cục

Xét

\[
f(x,y)=x^4-2x^2+y^2.
\]

### Bước 1: Tìm điểm dừng

\[
\nabla f(x,y)=
\begin{bmatrix}4x^3-4x\\2y\end{bmatrix}=0
\]

cho

\[
(-1,0),\quad(0,0),\quad(1,0).
\]

### Bước 2: Tính Hessian

\[
H_f(x,y)=\begin{bmatrix}12x^2-4&0\\0&2\end{bmatrix}.
\]

Tại \((\pm1,0)\), Hessian là \(\operatorname{diag}(8,2)\), xác định dương. Hai điểm đều là cực tiểu địa phương nghiêm ngặt.

Tại \((0,0)\), Hessian là \(\operatorname{diag}(-4,2)\), không xác định. Gốc là điểm yên ngựa.

### Bước 3: Kết luận toàn cục bằng một lập luận riêng

Viết lại

\[
f(x,y)=(x^2-1)^2+y^2-1\ge-1.
\]

Dấu bằng đúng tại \((\pm1,0)\). Vì vậy, cả hai cực tiểu địa phương đã tìm là nghiệm toàn cục, cùng giá trị \(-1\).

Phép thử Hessian chỉ cho kết luận địa phương ở bước 2. Đẳng thức tổng bình phương ở bước 3 mới cung cấp chứng nhận so sánh với mọi điểm.

## 10. Trường hợp suy biến: cùng Hessian, khác kết luận

Tại gốc, ba hàm

\[
f_1(x,y)=x^2+y^4,
\qquad
f_2(x,y)=x^2-y^4,
\qquad
f_3(x,y)=x^2
\]

đều có gradient bằng không và Hessian

\[
\begin{bmatrix}2&0\\0&0\end{bmatrix}.
\]

Tuy vậy:

- \(f_1\) có cực tiểu nghiêm ngặt tại gốc.
- \(f_2\) có điểm yên ngựa tại gốc.
- \(f_3\) có cực tiểu không nghiêm ngặt; mọi điểm trên trục \(y\) cùng giá trị nhỏ nhất.

Hướng \(y\) không có thông tin bậc hai khác không, nên Hessian không phân biệt được ba tình huống. Các số hạng bậc cao hoặc công thức chính xác của hàm phải được xét tiếp.

Cực tiểu nghiêm ngặt không bắt buộc có Hessian xác định dương. Ví dụ \(x^4+y^4\) có cực tiểu nghiêm ngặt tại gốc nhưng Hessian ở đó bằng không.

“Chưa kết luận” trong phép thử không đồng nghĩa không có cực trị, cũng không đồng nghĩa chắc chắn có một tập nghiệm phẳng.

## 11. Một biến: dấu đạo hàm và cấp đạo hàm đầu tiên khác không

Trong một biến, phép thử dấu đạo hàm thường trực quan hơn.

Giả sử \(f\) liên tục tại \(c\), khả vi ở các điểm lân cận hai phía:

| Dấu của \(f'\) khi đi qua \(c\) | Kết luận |
|---|---|
| Âm rồi dương | Cực tiểu nghiêm ngặt |
| Dương rồi âm | Cực đại nghiêm ngặt |
| Giữ dấu dương hoặc giữ dấu âm | Không có cực trị theo kiểu đổi chiều này |

Phép thử có thể dùng tại một điểm không khả vi nếu tính liên tục và dấu đạo hàm hai bên phù hợp. Chẳng hạn \(|x|\) có cực tiểu tại \(0\), với đạo hàm âm bên trái, dương bên phải, dù không có \(f'(0)\).

Nếu hàm đủ trơn, \(f'(c)=0\), \(f''(c)>0\) cho cực tiểu, còn \(f''(c)<0\) cho cực đại. Khi \(f''(c)=0\), có thể xét cấp cao hơn.

Giả sử \(f\in C^m\) gần \(c\), các đạo hàm cấp \(1\) đến \(m-1\) tại \(c\) đều bằng không, còn \(f^{(m)}(c)\ne0\). Taylor cho

\[
f(c+h)-f(c)=\frac{f^{(m)}(c)}{m!}h^m+o(|h|^m).
\]

Nếu \(m\) chẵn, dấu hệ số quyết định cực tiểu hoặc cực đại. Nếu \(m\) lẻ, dấu thay đổi giữa hai phía, nên không có cực trị tại \(c\).

Ví dụ \(x^4\) có cực tiểu, \(-x^4\) có cực đại, còn \(x^3\) không có cực trị tại gốc.

## 12. Điều kiện địa phương không tự trở thành toàn cục

Xét hàm một biến

\[
f(x)=3x^4-4x^3-12x^2.
\]

Tại \(x=-1\),

\[
f'(-1)=0,\qquad f''(-1)=36>0,
\]

nên có cực tiểu địa phương nghiêm ngặt. Nhưng

\[
f(-1)=-5,
\qquad f(2)=-32<-5.
\]

Điểm \(-1\) không phải cực tiểu toàn cục, dù thỏa điều kiện đủ bậc hai địa phương.

Để có kết luận toàn cục, có thể cần một bất đẳng thức toàn miền, phân tích mọi vùng khả thi hoặc giả thiết lồi.

Nếu \(f\) lồi khả vi trên một miền mở lồi, ta có

\[
f(y)\ge f(x)+\nabla f(x)^T(y-x).
\]

Vì vậy, \(\nabla f(x_*)=0\) đủ cho cực tiểu toàn cục trong miền. Với hàm \(C^2\), Hessian bán xác định dương tại **mọi điểm** của miền lồi là một cách chứng minh tính lồi.

Bán xác định dương tại riêng ứng viên không cho tính lồi toàn miền. Cũng cần phân biệt sự tồn tại nghiệm với điều kiện mà một nghiệm, nếu có, phải thỏa mãn.

## 13. Biên miền: gradient không nhất thiết bằng không

Với \(f(x)=x\) trên \([0,1]\), cực tiểu là \(0\), cực đại là \(1\), dù đạo hàm bằng \(1\) tại cả hai điểm theo công thức mở rộng.

Tại \(0\), chỉ các bước sang phải là khả thi. Mọi hướng khả thi nhỏ đều không giảm giá trị, nên không có mâu thuẫn với cực tiểu trên miền đó.

Nếu \(C\) lồi, \(f\) khả vi trong một lân cận và \(x_*\) là cực tiểu địa phương trên \(C\), thì

\[
\boxed{
\nabla f(x_*)^T(x-x_*)\ge0
\quad\text{với mọi }x\in C.}
\]

Lý do là đoạn từ \(x_*\) đến mỗi \(x\in C\) đều khả thi, nên đạo hàm một phía tại đầu đoạn không thể âm. Nếu \(f\) còn lồi trên \(C\), điều kiện này cũng đủ để có cực tiểu toàn cục.

Với một hàm liên tục trên khoảng đóng, khi tìm cực trị toàn cục, cần xét các loại ứng viên: điểm dừng trong phần khả vi, điểm không khả vi bên trong và hai đầu mút. Chỉ giải \(f'=0\) có thể bỏ sót nghiệm ở biên hoặc tại góc.

## 14. Ràng buộc tuyến tính và Hessian trên hướng khả thi

Giả sử tập khả thi là không gian affine

\[
C=\{x:Ax=b\}
\]

và đã có một điểm khả thi \(x_0\). Chọn các cột của \(Z\) tạo thành cơ sở của \(\ker A\). Mọi điểm khả thi viết thành

\[
x=x_0+Zz.
\]

Đặt hàm theo biến tự do \(\widetilde f(z)=f(x_0+Zz)\). Quy tắc chuỗi cho

\[
\nabla\widetilde f(z)=Z^T\nabla f(x),
\]

\[
H_{\widetilde f}(z)=Z^TH_f(x)Z.
\]

Các điều kiện không ràng buộc được áp dụng cho hàm rút gọn này: gradient rút gọn bằng không là cần; Hessian rút gọn bán xác định dương là cần cho cực tiểu; xác định dương cho điều kiện đủ nghiêm ngặt dưới giả thiết trơn phù hợp.

Ví dụ, tối ưu \(f(x,y)=x^2+2y\) với ràng buộc \(y=0\). Tại gốc, gradient đầy đủ là \((0,2)^T\), không bằng không. Nhưng chọn \(Z=(1,0)^T\), ta có gradient rút gọn bằng không và Hessian rút gọn bằng \(2>0\). Hàm trên miền chỉ còn \(x^2\), nên gốc là cực tiểu nghiêm ngặt tương đối với ràng buộc.

Không cần độ cong dương theo những hướng bị cấm đi.

## 15. Ràng buộc cong và hàm không trơn cần cách xét phù hợp

Với ràng buộc cong, chỉ lấy Hessian mục tiêu trên một hướng tiếp tuyến có thể bỏ sót ảnh hưởng độ cong của chính miền.

Ví dụ, xét \(f(x,y)=x\) trên đường tròn \(x^2+y^2=1\). Điểm \((-1,0)\) là cực tiểu toàn cục. Hessian của hàm mục tiêu bằng không, gradient bằng \((1,0)^T\).

Tham số hóa đường tròn gần điểm đó bằng

\[
\gamma(t)=(-\cos t,\sin t).
\]

Hàm khả thi là \(f(\gamma(t))=-\cos t\), có đạo hàm thứ nhất bằng không và đạo hàm thứ hai bằng \(1\) tại \(0\). Thông tin bậc hai đến từ chuyển động trên đường cong, không chỉ từ Hessian mục tiêu trong không gian xung quanh.

Với hàm không khả vi như \(|x|\) tại gốc, không thể đòi gradient cổ điển bằng không. Có thể dùng định nghĩa cực tiểu, dấu đạo hàm một phía hoặc các công cụ dành cho hàm không trơn.

Những ví dụ này giới hạn đúng phạm vi của tiêu chuẩn đã phát biểu: điểm trong, không ràng buộc và tính khả vi cần thiết. Khi mô hình khác đi, điều kiện phải được xây dựng theo các chuyển động khả thi và mức trơn thực sự có.

## 16. Điều kiện chính xác và tiêu chí dừng số học

Trong phép tính gần đúng, thường chỉ nhận được

\[
\|\nabla f(\widehat x)\|_2\le\varepsilon_g,
\]

hoặc các trị riêng Hessian gần bằng không. Đây là thông tin xấp xỉ, không phải một đẳng thức đạo hàm đã được chứng minh đúng tuyệt đối.

Gradient nhỏ có thể là tiêu chí dừng hữu ích, nhưng không tự chứng nhận cực tiểu hoặc khoảng cách nhỏ đến nghiệm. Một vùng rất phẳng có thể tạo gradient nhỏ trên một vùng rộng; một điểm yên ngựa cũng có gradient bằng không.

Nếu bài toán không ràng buộc có nghiệm \(x_*\) và \(f\) lồi mạnh với hằng số \(\mu>0\) trên miền phù hợp, ta có thể chuyển gradient thành một chặn có cơ sở:

\[
\|\widehat x-x_*\|_2
\le\frac{\|\nabla f(\widehat x)\|_2}{\mu}.
\]

Kết luận dùng thêm thông tin độ cong đều, không chỉ giá trị gradient.

Tương tự, một trị riêng âm có độ lớn đáng kể tại điểm dừng chỉ ra một hướng giảm bậc hai. Khi trị riêng ước lượng rất gần không, cần xét độ chính xác tính toán và các hạng bậc cao thay vì tự động gán kết luận xác định dương hoặc yên ngựa.

## 17. Quy trình phân tích một ứng viên cực trị

Có thể thực hiện theo thứ tự sau:

1. **Ghi rõ miền và loại điểm.** Điểm trong hay biên, có ràng buộc hay không?
2. **Kiểm tra tính trơn.** Gradient, Hessian có tồn tại theo các giả thiết cần dùng không?
3. **Tìm ứng viên bậc nhất.** Trong bài toán trơn không ràng buộc, giải \(\nabla f=0\); xét riêng biên và điểm không trơn.
4. **Tính Hessian tại từng ứng viên.** Không lấy dấu tại một điểm khác hoặc suy từ vài phần tử riêng lẻ.
5. **Phân loại theo dấu dạng toàn phương.** Dùng trị riêng, tiêu chuẩn hai biến hoặc tiêu chuẩn ma trận phù hợp.
6. **Xử lý trường hợp suy biến.** Xét bậc cao, công thức chính xác hoặc các đường đi có thể phân biệt dấu.
7. **Nếu cần toàn cục, bổ sung chứng nhận toàn cục.** Tính lồi, cận dưới đạt được hoặc phân tích miền là các công cụ khác với phép thử địa phương.

```mermaid
flowchart TD
    A["Ứng viên và miền khả thi"] --> B["Kiểm tra điểm trong, ràng buộc, tính trơn"]
    B --> C["Điều kiện bậc nhất phù hợp"]
    C --> D["Hessian hoặc mô hình bậc hai theo hướng khả thi"]
    D --> E["Xác định dấu: phân loại địa phương"]
    D --> F["Suy biến: cần xét thêm"]
    E --> G["Bổ sung lập luận nếu cần tối ưu toàn cục"]
```

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Gradient bằng không là điều kiện đủ cho cực tiểu | Nó là điều kiện cần ở điểm trong trơn; điểm dừng còn có thể là cực đại hoặc yên ngựa |
| Hessian bán xác định dương tại điểm dừng là đủ | Các hướng phẳng bậc hai có thể bị bậc cao làm giảm giá trị |
| Cực tiểu nghiêm ngặt buộc Hessian xác định dương | \(x^4+y^4\) là phản ví dụ |
| Hessian xác định dương tự cho cực tiểu dù gradient khác không | Cần điều kiện điểm dừng cho phép thử này |
| Đường chéo dương đủ cho xác định dương | Các đạo hàm hỗn hợp có thể tạo hướng âm |
| Phép thử bậc hai chưa kết luận nghĩa là không có cực trị | Cần xét thêm; có thể có nhiều loại điểm khác nhau |
| Cực tiểu địa phương nghiêm ngặt là tối ưu toàn cục | Cần một lập luận toàn miền riêng |
| Cực trị ở biên phải có gradient bằng không | Chỉ các hướng khả thi mới tham gia điều kiện cần |
| Mọi ràng buộc đều dùng trực tiếp Hessian mục tiêu đầy đủ | Cần xét hàm rút gọn hoặc các điều kiện phù hợp với ràng buộc |
| Gradient rất nhỏ chứng minh đã gần nghiệm | Cần thêm thông tin về loại điểm và độ cong |

## 19. Bài tập tự kiểm tra

### Bài 1: Điều kiện cần chưa đủ

Hàm \(f(x)=x^3\) thỏa \(f'(0)=f''(0)=0\). Gốc có là cực tiểu không?

**Lời giải:** Không. Với \(x<0\), giá trị âm; với \(x>0\), giá trị dương. Có cả giá trị thấp và cao hơn \(0\) tùy gần gốc. Điều kiện cần bậc nhất và Hessian không âm bằng không chưa đủ.

### Bài 2: Phép thử hai biến

Phân loại gốc của \(f(x,y)=x^2+xy+2y^2\).

**Lời giải:** Gradient tại gốc bằng không. Hessian là \(\begin{bmatrix}2&1\\1&4\end{bmatrix}\), có định thức \(7>0\), phần tử \(f_{xx}=2>0\), nên gốc là cực tiểu địa phương nghiêm ngặt.

### Bài 3: Cùng điểm dừng, hướng có dấu khác nhau

Phân loại gốc của \(f(x,y)=xy\).

**Lời giải:** Hessian \(\begin{bmatrix}0&1\\1&0\end{bmatrix}\) có trị riêng \(1,-1\). Gốc là điểm yên ngựa. Trực tiếp, \(f(t,t)=t^2>0\), \(f(t,-t)=-t^2<0\).

### Bài 4: Cực tiểu nghiêm ngặt với Hessian bằng không

Vì sao \(f(x,y)=x^4+y^4\) có cực tiểu nghiêm ngặt tại gốc dù Hessian tại đó bằng không?

**Lời giải:** Mọi điểm khác gốc có ít nhất một lũy thừa bậc bốn dương, nên \(f(x,y)>0=f(0,0)\). Độ tăng đầu tiên có bậc bốn, nên phép thử bậc hai chưa nhìn thấy nó.

### Bài 5: Không quên biên

Tìm cực tiểu của \(f(x)=x\) trên \([2,5]\). Việc không có nghiệm của \(f'=0\) có gây mâu thuẫn không?

**Lời giải:** Cực tiểu tại \(x=2\), giá trị \(2\). Không có mâu thuẫn vì điểm nằm ở biên; điều kiện gradient bằng không cho điểm trong không áp dụng.

### Bài 6: Điều kiện đủ địa phương chưa toàn cục

Một điểm dừng có Hessian xác định dương. Có thể kết luận ngay nó là nghiệm toàn cục duy nhất không?

**Lời giải:** Không. Kết luận là cực tiểu địa phương nghiêm ngặt. Toàn cục và duy nhất cần thêm thông tin về toàn miền, chẳng hạn tính lồi nghiêm ngặt cùng sự tồn tại thích hợp.

### Bài 7: Ràng buộc tuyến tính

Cho \(f(x,y)=x^2-y^2\) với ràng buộc \(y=0\). Phân loại gốc tương đối với miền này.

**Lời giải:** Hàm rút gọn là \(\widetilde f(x)=x^2\), nên có cực tiểu nghiêm ngặt. Hessian đầy đủ không xác định, nhưng hướng cong âm theo \(y\) không khả thi. Hessian rút gọn bằng \(2>0\).

### Bài 8: Chặn khoảng cách khi có lồi mạnh

Biết hàm không ràng buộc có nghiệm, lồi mạnh với \(\mu=2\), và tại điểm gần đúng có \(\|\nabla f\|_2\le10^{-3}\). Chặn ở mục 16 cho kết quả gì?

**Lời giải:** Khoảng cách đến nghiệm không vượt quá \(10^{-3}/2=5\cdot10^{-4}\), dưới các giả thiết lồi mạnh và miền đã nêu.

## 20. Những điểm cần ghi nhớ

Tại một cực trị trong của hàm khả vi, gradient phải bằng không. Với hàm \(C^2\), cực tiểu còn cần Hessian bán xác định dương; cực đại cần bán xác định âm. Đây là các điều kiện cần, không tự đủ để phân loại mọi điểm.

Tại điểm dừng, Hessian xác định dương đủ cho cực tiểu nghiêm ngặt, xác định âm đủ cho cực đại nghiêm ngặt, còn không xác định cho điểm yên ngựa. Khi có hướng bậc hai bằng không, cần xét các hạng cao hơn hoặc cấu trúc trực tiếp.

Các tiêu chuẩn này phụ thuộc miền, ràng buộc và tính trơn. Kết luận địa phương, chứng nhận toàn cục và tiêu chí dừng số học là những mức thông tin khác nhau; mỗi mức cần các giả thiết và bằng chứng tương ứng.