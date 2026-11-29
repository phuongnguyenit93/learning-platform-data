# Ma trận Hessian và thông tin độ cong

Gradient mô tả sự thay đổi bậc nhất của một hàm nhiều biến. Hessian mô tả sự thay đổi của chính gradient, qua đó cung cấp phần bậc hai của mô hình cục bộ. Nó cho biết hàm uốn lên hay uốn xuống theo từng hướng, giúp phân loại điểm dừng và xây dựng các bước cập nhật có tính đến độ cong.

Để dùng thông tin này đúng, cần xét cả các đạo hàm hỗn hợp và các hướng đồng thời, không chỉ từng trục. Cũng cần phân biệt độ cong tại một điểm với tính lồi trên cả miền, và kiểm tra điều kiện điểm dừng trước khi kết luận cực trị.

## 1. Định nghĩa Hessian

Xét hàm vô hướng

\[
f:D\subseteq\mathbb R^n\to\mathbb R,
\]

trong một lân cận mở của điểm đang xét. Dùng gradient dạng cột:

\[
\nabla f(x)=
\begin{bmatrix}
\partial f/\partial x_1\\
\vdots\\
\partial f/\partial x_n
\end{bmatrix}.
\]

Nếu các đạo hàm riêng cấp hai tồn tại, **ma trận Hessian** có các phần tử

\[
\boxed{
(H_f(x))_{ij}
=\frac{\partial}{\partial x_j}
\left(\frac{\partial f}{\partial x_i}\right)(x).}
\]

Với quy ước này, Hessian là Jacobian của gradient:

\[
H_f(x)=J_{\nabla f}(x).
\]

Trong hai biến,

\[
H_f(x,y)=
\begin{bmatrix}
f_{xx}&f_{xy}\\
f_{yx}&f_{yy}
\end{bmatrix},
\]

trong đó \(f_{xy}=\partial_y(\partial_xf)\). Các phần tử đường chéo mô tả thay đổi bậc hai theo từng trục; các phần tử ngoài đường chéo mô tả sự tương tác giữa các biến.

Hessian có kích thước \(n\times n\), bất kể hàm vô hướng được dùng để mô hình hóa đại lượng gì. Với đầu ra vectơ, mỗi thành phần vô hướng có một Hessian riêng; không thể mặc nhiên gom mọi đạo hàm cấp hai thành cùng một ma trận \(n\times n\) cho toàn bộ đầu ra.

## 2. Khi nào Hessian đối xứng?

Nếu các đạo hàm riêng cấp hai liên tục trong một lân cận, tức \(f\) thuộc lớp \(C^2\), định lý về đạo hàm hỗn hợp cho

\[
f_{x_ix_j}=f_{x_jx_i}.
\]

Do đó,

\[
\boxed{H_f(x)^T=H_f(x).}
\]

Trong bài, các công thức Taylor và phân loại bằng Hessian được dùng dưới giả thiết trơn thích hợp, chủ yếu là \(C^2\) gần điểm đang xét.

Chỉ có các đạo hàm hỗn hợp tồn tại tại một điểm chưa đủ để tự động đổi thứ tự. Tính đối xứng cần một cơ sở giả thiết phù hợp, không phải một thao tác chỉnh số liệu cho đẹp.

Với Hessian thực đối xứng, các trị riêng đều thực và có thể chọn cơ sở vectơ riêng trực chuẩn. Đây là cầu nối giữa giải tích nhiều biến với các công cụ đại số tuyến tính để phân tích dạng toàn phương.

## 3. Ví dụ tính Hessian

Xét

\[
f(x,y)=x^2+2xy+3y^2-4x-8y.
\]

Gradient là

\[
\nabla f(x,y)=
\begin{bmatrix}
2x+2y-4\\
2x+6y-8
\end{bmatrix}.
\]

Lấy đạo hàm từng thành phần theo từng biến:

\[
\boxed{H_f(x,y)=\begin{bmatrix}2&2\\2&6\end{bmatrix}.}
\]

Hessian không phụ thuộc điểm vì hàm là bậc hai. Các số hạng tuyến tính \(-4x-8y\) ảnh hưởng gradient nhưng biến mất khi lấy đạo hàm cấp hai.

Điều này cho thấy hai loại thông tin khác nhau: gradient quyết định độ dốc hiện tại; Hessian quyết định cách độ dốc thay đổi khi dịch chuyển.

Với hàm bậc hai tổng quát

\[
f(x)=\frac12x^TQx-b^Tx+c,
\qquad Q=Q^T,
\]

ta có

\[
\nabla f(x)=Qx-b,
\qquad H_f(x)=Q.
\]

Hệ số \(1/2\) rất quan trọng. Nếu viết \(x^TQx\) với \(Q\) đối xứng mà không có hệ số đó, Hessian là \(2Q\).

## 4. Khai triển Taylor bậc hai

Nếu \(f\) thuộc \(C^2\) gần \(a\), thì khi \(h\to0\),

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h+o(\|h\|_2^2).}
\]

Ba phần chính có vai trò riêng:

- \(f(a)\): mức giá trị tại điểm làm việc.
- \(\nabla f(a)^Th\): thay đổi bậc nhất theo độ dịch chuyển.
- \(\tfrac12h^TH_f(a)h\): hiệu chỉnh bậc hai do độ cong.

Trong hai biến, nếu \(h=(u,v)^T\) và Hessian đối xứng,

\[
\frac12h^TH_f(a)h
=\frac12f_{xx}(a)u^2+f_{xy}(a)uv
+\frac12f_{yy}(a)v^2.
\]

Hệ số hỗn hợp xuất hiện từ hai phần tử đối xứng. Việc bỏ một trong hai đóng góp hoặc nhầm hệ số \(1/2\) có thể làm sai toàn bộ mô hình bậc hai.

Với hàm bậc hai ở mục 3, khai triển không có phần dư bậc cao: mô hình bậc hai là chính hàm ban đầu sau khi đổi gốc tọa độ.

## 5. Độ cong theo hướng là một dạng toàn phương

Chọn vectơ hướng \(v\) và xét hàm một biến dọc đường thẳng

\[
\varphi(t)=f(a+tv).
\]

Theo quy tắc chuỗi,

\[
\varphi'(0)=\nabla f(a)^Tv,
\]

và

\[
\boxed{\varphi''(0)=v^TH_f(a)v.}
\]

Với \(\|v\|_2=1\), đây là tốc độ thay đổi bậc hai theo mỗi đơn vị tham số cũng là mỗi đơn vị độ dài theo hướng đó. Nếu nhân \(v\) với hệ số \(c\), giá trị dạng toàn phương được nhân với \(c^2\).

- \(v^THv>0\): lát cắt theo hướng đó uốn lên đến bậc hai.
- \(v^THv<0\): lát cắt uốn xuống đến bậc hai.
- \(v^THv=0\): không có thông tin bậc hai khác không theo hướng ấy; các bậc cao hơn có thể quyết định.

“Độ cong” ở đây nói đến thông tin đạo hàm bậc hai theo tọa độ và chuẩn đang dùng. Nó không tự là mọi khái niệm độ cong hình học của đồ thị, vốn có thể dùng thêm các hệ số chuẩn hóa.

### Các đạo hàm hỗn hợp có thể quyết định dấu

Với \(f(x,y)=xy\),

\[
H=\begin{bmatrix}0&1\\1&0\end{bmatrix}.
\]

Hai phần tử đường chéo bằng không, nhưng

\[
(u,v)H(u,v)^T=2uv.
\]

Theo hướng \((1,1)\), giá trị dương; theo hướng \((1,-1)\), giá trị âm. Chỉ quan sát từng trục sẽ bỏ sót cả hai kiểu uốn này.

## 6. Trị riêng cho các hướng cong chính của mô hình bậc hai

Vì \(H=H^T\), có phân rã trực giao

\[
H=Q\Lambda Q^T,
\qquad
\Lambda=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).
\]

Đặt \(z=Q^Th\). Khi đó,

\[
h^THh=\sum_{i=1}^{n}\lambda_i z_i^2.
\]

Trong cơ sở vectơ riêng, mô hình bậc hai tách thành các thành phần độc lập. Mỗi trị riêng đo hệ số cong theo vectơ riêng đơn vị tương ứng.

Nếu \(\lambda_{\min}\) và \(\lambda_{\max}\) là hai trị riêng cực trị, với mọi \(v\),

\[
\boxed{
\lambda_{\min}\|v\|_2^2
\le v^THv
\le\lambda_{\max}\|v\|_2^2.}
\]

Với \(v\) đơn vị, độ cong theo hướng nằm giữa hai trị riêng này.

Trong ví dụ ở mục 3, các trị riêng là

\[
\lambda_{\min}=4-2\sqrt2,
\qquad
\lambda_{\max}=4+2\sqrt2,
\]

đều dương. Hàm uốn lên theo mọi hướng, dù mức uốn khác nhau theo các hướng.

## 7. Xác định dấu của Hessian

Với ma trận đối xứng \(H\), có các loại sau:

| Loại | Điều kiện dạng toàn phương với \(v\ne0\) | Điều kiện trị riêng |
|---|---|---|
| Xác định dương | \(v^THv>0\) | Mọi trị riêng dương |
| Xác định âm | \(v^THv<0\) | Mọi trị riêng âm |
| Bán xác định dương | \(v^THv\ge0\) | Mọi trị riêng không âm |
| Bán xác định âm | \(v^THv\le0\) | Mọi trị riêng không dương |
| Không xác định | Có cả giá trị dương và âm | Có cả trị riêng dương và âm |

Các phần tử đường chéo dương chưa đủ cho xác định dương. Ví dụ,

\[
H=\begin{bmatrix}2&4\\4&2\end{bmatrix}
\]

có hai phần tử đường chéo dương nhưng trị riêng \(6,-2\), nên không xác định.

Với kích thước lớn hơn hai, chỉ kiểm tra định thức dương cũng không đủ. Ma trận \(\operatorname{diag}(-1,-1,1)\) có định thức dương nhưng không xác định.

Cần xét một tiêu chuẩn phù hợp cho ma trận đối xứng, chẳng hạn các trị riêng hoặc những điều kiện định thức con thích hợp, thay vì suy dấu của mọi hướng từ một con số đơn lẻ.

## 8. Phân loại điểm dừng bằng Hessian

Một điểm \(a\) là **điểm dừng** nếu

\[
\nabla f(a)=0.
\]

Giả sử \(a\) là điểm trong của miền và \(f\) thuộc \(C^2\) gần đó. Khi ấy:

| Hessian tại điểm dừng | Kết luận |
|---|---|
| Xác định dương | Cực tiểu địa phương nghiêm ngặt |
| Xác định âm | Cực đại địa phương nghiêm ngặt |
| Không xác định | Điểm yên ngựa |
| Chỉ bán xác định, có trị riêng bằng không | Chưa đủ kết luận chung |

Tại một cực tiểu địa phương trong, nếu các điều kiện khả vi cấp hai phù hợp đúng, gradient phải bằng không và Hessian phải bán xác định dương. Đây là điều kiện cần. Xác định dương là một điều kiện đủ mạnh hơn.

### Vì sao xác định dương cho cực tiểu?

Tại điểm dừng, phần tuyến tính của Taylor mất đi:

\[
f(a+h)-f(a)=\frac12h^TH_f(a)h+o(\|h\|_2^2).
\]

Nếu \(\lambda_{\min}>0\), phần toàn phương ít nhất bằng \(\tfrac12\lambda_{\min}\|h\|_2^2\). Với \(h\) đủ nhỏ, phần dư có trị tuyệt đối không quá \(\tfrac14\lambda_{\min}\|h\|_2^2\). Tổng vẫn dương khi \(h\ne0\), nên có cực tiểu nghiêm ngặt.

Nếu Hessian có một trị riêng dương và một trị riêng âm, chọn dịch chuyển dọc các vectơ riêng tương ứng. Với bước đủ nhỏ, giá trị hàm tăng theo một hướng và giảm theo hướng khác, tạo điểm yên ngựa.

Điều kiện gradient bằng không không được bỏ. Hàm \(f(x,y)=x^2+y^2+x\) có Hessian \(2I\) ở gốc nhưng gradient bằng \((1,0)^T\); gốc không phải cực tiểu.

## 9. Tiêu chuẩn hai biến bằng định thức

Tại một điểm dừng \((a,b)\), đặt

\[
D=f_{xx}(a,b)f_{yy}(a,b)-f_{xy}(a,b)^2.
\]

Dưới giả thiết \(C^2\) gần điểm:

- Nếu \(D>0\) và \(f_{xx}>0\), có cực tiểu địa phương nghiêm ngặt.
- Nếu \(D>0\) và \(f_{xx}<0\), có cực đại địa phương nghiêm ngặt.
- Nếu \(D<0\), có điểm yên ngựa.
- Nếu \(D=0\), phép thử bậc hai chưa cho kết luận.

Tiêu chuẩn này là dạng cụ thể của việc kiểm tra dấu ma trận đối xứng \(2\times2\), không phải một quy tắc định thức duy nhất cho mọi số chiều.

### Ví dụ hoàn chỉnh

Với hàm ở mục 3, giải \(\nabla f=0\):

\[
\begin{cases}
x+y=2,\\
x+3y=4.
\end{cases}
\]

Suy ra \((x,y)=(1,1)\). Hessian có

\[
D=2\cdot6-2^2=8>0,
\qquad f_{xx}=2>0.
\]

Điểm này là cực tiểu nghiêm ngặt. Hơn nữa, có đẳng thức toàn cục

\[
f(1+h,1+k)=-6+(h+k)^2+2k^2.
\]

Vì vậy, giá trị nhỏ nhất toàn cục là \(-6\), đạt duy nhất tại \((1,1)\). Kết luận toàn cục ở đây được hỗ trợ bởi cấu trúc bậc hai trên toàn miền, không chỉ từ phép thử tại một điểm đơn lẻ.

## 10. Vì sao trường hợp bán xác định chưa đủ?

Tại gốc, ba hàm sau đều có gradient bằng không và Hessian bằng ma trận không:

\[
f_1(x,y)=x^4+y^4,
\]

\[
f_2(x,y)=-x^4-y^4,
\]

\[
f_3(x,y)=x^4-y^4.
\]

Nhưng gốc lần lượt là cực tiểu nghiêm ngặt, cực đại nghiêm ngặt và điểm yên ngựa. Hessian không thấy được các thành phần bậc bốn đang quyết định hành vi.

Ngay cả Hessian có một trị riêng dương cũng có thể chưa đủ nếu còn hướng phẳng. Hai hàm

\[
g_1(x,y)=x^2+y^4,
\qquad
g_2(x,y)=x^2-y^4
\]

cùng có Hessian \(\operatorname{diag}(2,0)\) tại gốc. Hàm đầu có cực tiểu nghiêm ngặt; hàm sau có điểm yên ngựa.

Khi có trị riêng bằng không, cần xét các bậc cao hơn, cấu trúc chính xác của hàm hoặc những đường đi đặc biệt. “Phép thử chưa kết luận” là một kết quả phân tích hợp lệ, không phải lời khẳng định không có cực trị.

## 11. Hessian trên cả miền và tính lồi

Giả sử miền là một tập mở lồi và \(f\in C^2\) trên đó. Khi ấy,

\[
\boxed{f\text{ lồi}
\iff H_f(x)\text{ bán xác định dương tại mọi }x.}
\]

Tính lồi là tính chất trên các đoạn nối mọi cặp điểm của miền. Bán xác định dương tại chỉ một điểm không đủ để suy tính lồi trên cả vùng.

Nếu có hằng số \(\mu>0\) sao cho

\[
H_f(x)\succeq\mu I
\]

trên cả miền, nghĩa là \(v^TH_f(x)v\ge\mu\|v\|_2^2\), ta có chặn lồi mạnh

\[
f(y)\ge f(x)+\nabla f(x)^T(y-x)
+\frac\mu2\|y-x\|_2^2.
\]

Nếu một điểm dừng tồn tại trong miền, nó là cực tiểu toàn cục duy nhất trong miền.

Tương tự, nếu \(H_f(x)\preceq LI\) trên các đoạn đang xét, có chặn trên bậc hai

\[
f(y)\le f(x)+\nabla f(x)^T(y-x)
+\frac L2\|y-x\|_2^2.
\]

Các chặn trên và dưới này chuyển thông tin phổ của Hessian thành bảo đảm định lượng cho mô hình cục bộ và các bước tối ưu.

## 12. Độ cong không đều và hình dạng đường mức

Với hàm bậc hai xác định dương quanh nghiệm \(x_*\),

\[
f(x_*+h)-f(x_*)=\frac12h^THh.
\]

Trong cơ sở riêng, đường mức có dạng

\[
\frac12\sum_i\lambda_i z_i^2=c.
\]

Các bán trục tương ứng có độ dài \(\sqrt{2c/\lambda_i}\). Trị riêng lớn tạo hướng dốc, hẹp; trị riêng nhỏ tạo hướng phẳng, rộng.

Nếu Hessian xác định dương, tỷ số

\[
\kappa_2(H)=\frac{\lambda_{\max}}{\lambda_{\min}}
\]

đo mức chênh lệch độ cong theo chuẩn Euclid. Tỷ số lớn tạo đường mức kéo dài và có thể làm một bước cập nhật dùng cùng thang đo cho mọi tọa độ trở nên kém hiệu quả.

Các con số này phụ thuộc cách đo đầu vào. Nếu đổi tọa độ tuyến tính \(x=Sz\), Hessian của hàm theo \(z\) là

\[
H_z=S^TH_xS
\]

khi \(S\) cố định. Đây là một phép biến đổi đồng dư; không thể mặc nhiên cho rằng trị riêng số học giữ nguyên dưới mọi cách đổi thang đo. Dấu xác định của dạng toàn phương được giữ khi \(S\) khả nghịch.

## 13. Newton sử dụng Hessian như thế nào?

Tại điểm \(x\), mô hình bậc hai theo bước \(p\) là

\[
m(p)=f(x)+g^Tp+\frac12p^THp,
\qquad g=\nabla f(x),\quad H=H_f(x).
\]

Nếu \(H\) xác định dương, cực tiểu duy nhất của mô hình thỏa

\[
\boxed{Hp=-g.}
\]

Đó là bước Newton. Trong tính toán, thường giải hệ này thay vì dựng tường minh \(H^{-1}\).

Nếu \(g\ne0\),

\[
g^Tp=-g^TH^{-1}g<0,
\]

nên \(p\) là hướng giảm. Tuy nhiên, với hàm không phải bậc hai, mô hình chỉ cục bộ; bước đầy đủ vẫn có thể đi ra ngoài vùng xấp xỉ tốt. Một phương pháp thực tế cần kiểm soát độ dài bước hoặc chất lượng mô hình.

Với hàm bậc hai ở mục 3, từ \((0,0)\), gradient là \((-4,-8)^T\). Giải

\[
\begin{bmatrix}2&2\\2&6\end{bmatrix}p
=\begin{bmatrix}4\\8\end{bmatrix}
\]

cho \(p=(1,1)^T\), đến nghiệm chính xác trong một bước vì mô hình bậc hai là chính hàm đó.

Nếu Hessian không xác định dương, phương trình Newton có thể không cho hướng giảm hoặc có thể không có nghiệm duy nhất. Ví dụ \(f(x,y)=-x^2-y^2\) có \(H=-2I\); Newton từ \((1,0)\) đi đến gốc, nơi là cực đại và giá trị hàm tăng từ \(-1\) lên \(0\).

Thông tin Hessian phải được dùng cùng dấu của độ cong, không chỉ khả năng giải một hệ tuyến tính.

## 14. Ví dụ quan trọng: Hessian của bình phương tối thiểu

Xét

\[
f(x)=\frac12\|Ax-b\|_2^2+\frac\lambda2\|x\|_2^2,
\qquad A\in\mathbb R^{m\times n},\quad\lambda\ge0.
\]

Ta có

\[
\nabla f(x)=A^T(Ax-b)+\lambda x,
\]

\[
\boxed{H_f(x)=A^TA+\lambda I.}
\]

Với mọi \(v\),

\[
v^TH_fv=\|Av\|_2^2+\lambda\|v\|_2^2\ge0.
\]

Vì vậy, hàm lồi. Nếu \(\lambda>0\), Hessian xác định dương. Nếu \(\lambda=0\), Hessian xác định dương khi và chỉ khi \(A\) có hạng cột đầy đủ.

Khi \(Av=0\) và \(\lambda=0\), độ cong theo hướng \(v\) bằng không. Đó là hướng không làm thay đổi dự đoán \(Ax\), giải thích khả năng có nhiều nghiệm tham số cho cùng kết quả.

Nếu các giá trị kỳ dị của \(A\) được xét với đủ các hướng đầu vào, các trị riêng của \(A^TA+\lambda I\) là bình phương giá trị kỳ dị tương ứng cộng \(\lambda\), với các hướng nhân có trị riêng \(\lambda\). Nhân tử điều chuẩn nâng các hướng cong bằng không hoặc rất nhỏ lên một mức dương.

Khi chỉ cần tích Hessian–vectơ, có thể tính

\[
H_fv=A^T(Av)+\lambda v
\]

mà không lưu ma trận \(A^TA\) đầy đủ. Điều này hữu ích khi số tham số lớn.

## 15. Tính toán Hessian và các giới hạn cần theo dõi

Một Hessian đặc có \(n^2\) phần tử. Tính đối xứng giảm số phần tử độc lập, nhưng lưu đầy đủ vẫn cần bộ nhớ bậc \(n^2\).

Với hàm đủ trơn, có thể xấp xỉ đạo hàm cấp hai theo tọa độ bằng

\[
f_{x_ix_i}(a)\approx
\frac{f(a+he_i)-2f(a)+f(a-he_i)}{h^2}.
\]

Các đạo hàm hỗn hợp có thể xấp xỉ bằng bốn điểm:

\[
f_{x_ix_j}(a)\approx
\frac{
f(a+he_i+he_j)-f(a+he_i-he_j)
-f(a-he_i+he_j)+f(a-he_i-he_j)
}{4h^2}.
\]

Các công thức có sai số cắt bậc \(O(h^2)\) dưới những giả thiết đủ trơn và chặn đạo hàm cấp cao phù hợp. Chúng chứa phép trừ các giá trị gần nhau rồi chia cho \(h^2\), nên sai số đánh giá hàm có thể bị khuếch đại mạnh khi \(h\) quá nhỏ.

Với gradient khả vi, tích Hessian–vectơ cũng có ý nghĩa

\[
H_f(x)v=
\left.\frac{d}{dt}\nabla f(x+tv)\right|_{t=0}.
\]

Một số phép tính chỉ cần thao tác này, không cần mọi phần tử của Hessian. Khi dùng công thức đạo hàm hoặc lan truyền đạo hàm trong đồ thị tính toán, vẫn phải kiểm tra hàm có trơn ở điểm đang xét hay không; một góc gãy không tự có Hessian cổ điển chỉ vì chương trình trả về một mảng số.

## 16. Miền xét và ràng buộc có thể đổi kết luận

Phép thử điểm dừng ở trên dành cho điểm trong của một bài toán không ràng buộc. Ở biên miền, cực trị có thể xuất hiện dù gradient không bằng không. Ví dụ, \(f(x)=x\) trên \([0,1]\) đạt nhỏ nhất tại \(0\), nhưng đạo hàm bằng \(1\).

Tương tự, \(f(x,y)=x^2-y^2\) có điểm yên ngựa tại gốc trong toàn mặt phẳng. Nếu chỉ được đi trên đường \(y=0\), hàm còn lại là \(x^2\), và gốc là cực tiểu trên miền ràng buộc đó.

Vì vậy, phân loại phải đi cùng miền và các hướng dịch chuyển khả thi. Trong bài toán có ràng buộc, cần phân tích mô hình trên các hướng được phép hoặc dùng các điều kiện tối ưu phù hợp, thay vì áp nguyên tiêu chuẩn không ràng buộc cho mọi tình huống.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Hessian chỉ cần các đạo hàm theo từng trục | Các đạo hàm hỗn hợp có thể quyết định dấu theo hướng kết hợp |
| Đường chéo dương là xác định dương | Cần kiểm tra cả dạng toàn phương hoặc trị riêng |
| Định thức dương luôn cho cực tiểu | Không đủ; ngay trong hai biến còn cần dấu một phần tử đường chéo và điều kiện điểm dừng |
| Hessian xác định dương tại một điểm là đã có cực tiểu ở đó | Cần gradient bằng không cho phép thử điểm dừng trong miền |
| Hessian bán xác định dương tại điểm dừng luôn cho cực tiểu | Các bậc cao hơn có thể tạo điểm yên ngựa |
| Trị riêng bằng không nghĩa là hàm hằng theo hướng đó | Chỉ phần bậc hai tại điểm bằng không; bậc cao hơn có thể khác không |
| Hessian tại một điểm đủ chứng minh lồi toàn miền | Cần điều kiện trên mọi điểm của một miền lồi thích hợp |
| Bước Newton luôn giảm hàm | Dấu Hessian và mức phù hợp của mô hình đều quan trọng |
| Độ cong và gradient cung cấp cùng thông tin | Một bên là bậc hai, một bên là bậc nhất |
| Đổi thang đo tọa độ giữ nguyên mọi trị riêng | Hessian biến đổi theo đồng dư, trị riêng số học có thể đổi |

## 18. Bài tập tự kiểm tra

### Bài 1: Tính và phân loại

Cho \(f(x,y)=x^2+xy+y^2\). Tìm Hessian và phân loại gốc.

**Lời giải:** Gradient tại gốc bằng không,

\[
H=\begin{bmatrix}2&1\\1&2\end{bmatrix}
\]

có trị riêng \(1,3\), đều dương. Gốc là cực tiểu nghiêm ngặt. Vì hàm bậc hai xác định dương, đây cũng là cực tiểu toàn cục duy nhất.

### Bài 2: Đường chéo dương vẫn có điểm yên ngựa

Cho \(f(x,y)=x^2+3xy+y^2\). Phân loại gốc.

**Lời giải:** Hessian là \(\begin{bmatrix}2&3\\3&2\end{bmatrix}\), định thức \(4-9=-5<0\). Gradient tại gốc bằng không và Hessian không xác định, nên gốc là điểm yên ngựa.

### Bài 3: Trị riêng bằng không

Tại gốc, \(f(x,y)=x^2+y^4\) có Hessian nào? Phép thử bậc hai có đủ kết luận không?

**Lời giải:** Hessian tại gốc là \(\operatorname{diag}(2,0)\), chỉ bán xác định dương, nên phép thử bậc hai chưa đủ. Nhưng từ \(x^2+y^4\ge0\), bằng không chỉ tại gốc, suy trực tiếp có cực tiểu nghiêm ngặt.

### Bài 4: Độ cong theo hướng đơn vị

Cho \(H=\operatorname{diag}(2,8)\), \(v=(3/5,4/5)^T\). Tính \(v^THv\).

**Lời giải:**

\[
v^THv=2\frac9{25}+8\frac{16}{25}=\frac{146}{25}.
\]

Giá trị nằm giữa hai trị riêng \(2\) và \(8\), đúng với chặn Rayleigh.

### Bài 5: Hessian bình phương tối thiểu

Với \(f(x)=\tfrac12\|Ax-b\|_2^2\), nếu \(A\) có một vectơ nhân khác không, Hessian có xác định dương không?

**Lời giải:** Không. Với \(v\ne0\) và \(Av=0\),

\[
v^TA^TAv=0.
\]

Hessian chỉ bán xác định dương. Nếu thêm \(\lambda I\) với \(\lambda>0\), nó trở thành xác định dương.

### Bài 6: Một bước Newton cho hàm bậc hai

Cho \(f(x,y)=x^2+2y^2-2x+4y\). Tính bước Newton từ gốc.

**Lời giải:** Gradient tại gốc bằng \((-2,4)^T\), Hessian bằng \(\operatorname{diag}(2,4)\). Giải \(Hp=-g\) cho \(p=(1,-1)^T\), đến nghiệm tối ưu của hàm bậc hai trong một bước.

### Bài 7: Điểm dừng có cần ở biên không?

Hàm \(f(x,y)=x+y\) trên hình vuông \([0,1]^2\) đạt nhỏ nhất tại gốc. Vì sao điều này không mâu thuẫn với gradient tại gốc bằng \((1,1)^T\)?

**Lời giải:** Gốc là điểm biên của miền ràng buộc. Điều kiện gradient bằng không là điều kiện cần cho cực trị tại điểm trong của bài toán không ràng buộc, nên không áp dụng trực tiếp ở đây.

## 19. Những điểm cần ghi nhớ

Hessian là ma trận đạo hàm của gradient. Dưới giả thiết \(C^2\), nó đối xứng và tạo phần bậc hai \(\tfrac12h^THh\) trong khai triển Taylor. Trị riêng và vectơ riêng mô tả các hệ số cong theo những hướng trực chuẩn.

Tại điểm dừng trong miền, xác định dương cho cực tiểu nghiêm ngặt, xác định âm cho cực đại nghiêm ngặt, còn không xác định cho điểm yên ngựa. Trường hợp có hướng bậc hai bằng không cần thông tin bổ sung.

Khi dùng Hessian cho tối ưu hoặc phân tích mô hình, cần giữ rõ điểm làm việc, miền, ràng buộc, thang đo tọa độ và mức trơn của hàm. Thông tin độ cong mạnh nhất khi được kết hợp với gradient và một mô hình phần dư phù hợp.