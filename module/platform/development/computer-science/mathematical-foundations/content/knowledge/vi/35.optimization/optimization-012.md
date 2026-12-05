# Phương pháp Newton và vai trò của độ cong

Phương pháp Newton là một phương pháp tối ưu hóa bậc hai. Ở mỗi bước, nó dùng gradient để biết hàm đang thay đổi theo hướng nào, đồng thời dùng ma trận Hessian để đo độ cong và điều chỉnh độ dài bước theo từng hướng. Vì vậy, Newton thường tiến nhanh khi đang ở gần nghiệm tối ưu và Hessian được xác định dương.

Ý tưởng xuất phát từ việc thay hàm mục tiêu bằng mô hình Taylor bậc hai quanh điểm hiện tại, rồi tìm điểm cực tiểu của mô hình đó. Bước cập nhật được xác định bằng cách giải một hệ phương trình tuyến tính. Với hàm bậc hai có Hessian xác định dương, Newton tìm được nghiệm tối ưu chỉ sau một bước nếu phép giải chính xác. Với hàm phi tuyến, phương pháp có thể hội tụ rất nhanh gần nghiệm, nhưng bước Newton thuần túy không phải lúc nào cũng làm hàm giảm; line search, damping và trust region được dùng để kiểm soát hành vi này.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối đạo hàm nhiều biến, ma trận Hessian, hệ phương trình tuyến tính và tối ưu hóa. Bài học suy ra công thức Newton, giải thích vai trò của độ cong, phân tích điều kiện hội tụ và trình bày cách triển khai cho bài toán lồi, không lồi và có ràng buộc.

## 1. Bài toán tối ưu không ràng buộc

Xét hàm mục tiêu:

\[
f:\mathbb R^n\to\mathbb R
\]

Ta cần tìm:

\[
\boxed{\min_{\mathbf x\in\mathbb R^n} f(\mathbf x)}
\]

Nếu \(f\) khả vi và \(\mathbf x^*\) là một điểm cực tiểu địa phương nằm bên trong miền xác định, điều kiện cần bậc nhất là:

\[
\boxed{\nabla f(\mathbf x^*)=\mathbf0}
\]

Điểm thỏa điều kiện này được gọi là điểm dừng. Không phải mọi điểm dừng đều là cực tiểu: nó có thể là cực đại, điểm yên ngựa hoặc điểm suy biến cần xét thêm.

Nếu \(f\) khả vi hai lần, ma trận Hessian:

\[
H_f(\mathbf x)=\nabla^2 f(\mathbf x)
\]

mô tả độ cong bậc hai. Tại một điểm dừng:

- Hessian xác định dương là điều kiện đủ cho cực tiểu địa phương nghiêm ngặt.
- Hessian xác định âm là điều kiện đủ cho cực đại địa phương nghiêm ngặt.
- Hessian không xác định cho biết có hướng cong lên và hướng cong xuống, nên điểm dừng là điểm yên ngựa.
- Hessian bán xác định có thể chưa đủ để phân loại.

Phương pháp Newton sử dụng gradient và Hessian để tạo một chuỗi điểm \(\mathbf x_0,\mathbf x_1,\ldots\) nhằm tiến đến điểm dừng thích hợp.

## 2. Xấp xỉ Taylor bậc hai

Tại điểm hiện tại \(\mathbf x\), xét một bước dịch chuyển \(\mathbf p\). Nếu \(f\) có đạo hàm bậc hai liên tục, ta có xấp xỉ:

\[
f(\mathbf x+\mathbf p)
\approx
f(\mathbf x)+\nabla f(\mathbf x)^T\mathbf p
+\frac12\mathbf p^TH_f(\mathbf x)\mathbf p
\]

Đặt:

\[
\mathbf g=\nabla f(\mathbf x),\qquad H=H_f(\mathbf x)
\]

Mô hình bậc hai là:

\[
\boxed{
m_{\mathbf x}(\mathbf p)
=f(\mathbf x)+\mathbf g^T\mathbf p
+\frac12\mathbf p^TH\mathbf p
}
\]

Mô hình này thay hàm phi tuyến bằng một hàm bậc hai đơn giản hơn trong vùng lân cận điểm hiện tại.

- Thành phần \(\mathbf g^T\mathbf p\) mô tả thay đổi tuyến tính.
- Thành phần \(\frac12\mathbf p^TH\mathbf p\) mô tả ảnh hưởng của độ cong.
- Phần dư Taylor phản ánh sai khác giữa hàm thật và mô hình cục bộ.

Newton chọn \(\mathbf p\) bằng cách cực tiểu hóa mô hình bậc hai này.

## 3. Suy ra bước Newton

Gradient của mô hình theo \(\mathbf p\) là:

\[
\nabla_{\mathbf p}m_{\mathbf x}(\mathbf p)=\mathbf g+H\mathbf p
\]

Điều kiện dừng của mô hình:

\[
\mathbf g+H\mathbf p=\mathbf0
\]

Do đó:

\[
H\mathbf p_N=-\mathbf g
\]

Nếu \(H\) khả nghịch:

\[
\boxed{\mathbf p_N=-H^{-1}\mathbf g}
\]

Đây là hướng Newton. Cập nhật cơ bản:

\[
\boxed{
\mathbf x_{k+1}
=\mathbf x_k-H_f(\mathbf x_k)^{-1}\nabla f(\mathbf x_k)
}
\]

Trong triển khai số, ta thường giải hệ:

\[
\boxed{
H_f(\mathbf x_k)\mathbf p_k=-\nabla f(\mathbf x_k)
}
\]

thay vì tính ma trận nghịch đảo tường minh. Cách giải hệ thường tiết kiệm hơn và ổn định số hơn.

### 3.1. Trường hợp một biến

Với hàm \(f:\mathbb R\to\mathbb R\), gradient là đạo hàm \(f'(x)\), Hessian là \(f''(x)\). Công thức Newton trở thành:

\[
\boxed{
x_{k+1}=x_k-\frac{f'(x_k)}{f''(x_k)}
}
\]

Công thức yêu cầu \(f''(x_k)\ne0\). Nếu đạo hàm bậc hai bằng 0 hoặc rất gần 0, bước có thể không xác định hoặc có độ lớn rất lớn.

### 3.2. Trường hợp nhiều biến

Với \(n\) biến, Hessian là ma trận \(n\times n\), chứa các đạo hàm riêng bậc hai. Hệ Newton có \(n\) ẩn:

\[
H_f(\mathbf x_k)\mathbf p_k=-\nabla f(\mathbf x_k)
\]

Các phần tử ngoài đường chéo biểu diễn tương tác giữa các biến. Vì vậy Newton không tối ưu từng biến độc lập; nó xét đồng thời ảnh hưởng kết hợp của các hướng.

## 4. Vai trò của độ cong trong bước cập nhật

Gradient chỉ cho biết hướng tăng nhanh nhất. Hướng ngược gradient là hướng giảm cục bộ, nhưng gradient không cho biết hàm cong mạnh hay yếu theo từng hướng.

Hessian bổ sung thông tin đó. Nếu Hessian xác định dương, ta có thể phân rã:

\[
H=Q\Lambda Q^T
\]

với \(Q\) trực giao và:

\[
\Lambda=\operatorname{diag}(\lambda_1,\ldots,\lambda_n),
\qquad \lambda_i>0
\]

Trong hệ tọa độ theo các vectơ riêng, bước Newton được điều chỉnh theo độ cong của từng hướng:

\[
\mathbf p_N=-Q\Lambda^{-1}Q^T\mathbf g
\]

Theo hướng có độ cong lớn \(\lambda_i\), thành phần bước được chia cho một số lớn nên nhỏ hơn. Theo hướng có độ cong nhỏ, thành phần bước có thể lớn hơn.

Vì thế Newton có thể điều chỉnh hình dạng bước để phù hợp với các thung lũng hẹp và kéo dài, nơi gradient descent có thể zigzag.

### 4.1. Newton như gradient đã được điều chỉnh

Nếu \(H\succ0\), hướng Newton có dạng:

\[
\mathbf p_N=-H^{-1}\mathbf g
\]

Có thể xem \(H^{-1}\) như một phép biến đổi điều chỉnh gradient theo hình học cục bộ của hàm. Khi \(H\) gần tỷ lệ với ma trận đơn vị, bước Newton gần cùng hướng với gradient. Khi độ cong khác nhau nhiều giữa các hướng, phép điều chỉnh của \(H^{-1}\) trở nên quan trọng.

### 4.2. Độ giảm dự đoán của mô hình bậc hai

Với bước Newton chính xác \(H\mathbf p_N=-\mathbf g\), độ thay đổi của mô hình là:

\[
\begin{aligned}
m_{\mathbf x}(\mathbf p_N)-m_{\mathbf x}(\mathbf0)
&=\mathbf g^T\mathbf p_N
+\frac12\mathbf p_N^TH\mathbf p_N\\
&=\frac12\mathbf g^T\mathbf p_N
\end{aligned}
\]

Nếu \(H\succ0\) và \(\mathbf g\ne\mathbf0\), ta có:

\[
\mathbf g^T\mathbf p_N
=-\mathbf g^TH^{-1}\mathbf g<0
\]

nên mô hình dự đoán hàm sẽ giảm.

Độ giảm dự đoán là:

\[
\boxed{
-\frac12\mathbf g^TH^{-1}\mathbf g
}
\]

Đây là kết quả của mô hình bậc hai; hàm thật vẫn cần được đánh giá sau khi thử bước.

## 5. Khi nào hướng Newton là hướng giảm?

Một hướng \(\mathbf p\) là hướng giảm tại \(\mathbf x\) nếu:

\[
\nabla f(\mathbf x)^T\mathbf p<0
\]

Với bước Newton:

\[
\mathbf p_N=-H^{-1}\mathbf g
\]

ta có:

\[
\mathbf g^T\mathbf p_N=-\mathbf g^TH^{-1}\mathbf g
\]

Nếu Hessian xác định dương thì \(H^{-1}\) cũng xác định dương. Vì vậy với \(\mathbf g\ne\mathbf0\):

\[
\boxed{\mathbf g^T\mathbf p_N<0}
\]

Hướng Newton là hướng giảm.

Nếu Hessian không xác định, biểu thức trên có thể dương, âm hoặc bằng 0. Hướng Newton thuần túy khi đó không được bảo đảm là hướng giảm.

Nếu Hessian suy biến, hệ Newton có thể không có nghiệm hoặc có nhiều nghiệm. Nếu Hessian gần suy biến, bước tính được có thể rất lớn và nhạy với sai số.

Đây là lý do thuật toán tối ưu thực tế thường kiểm tra độ cong và sử dụng line search, damping hoặc trust region.

## 6. Newton cho hàm bậc hai: hội tụ trong một bước

Xét hàm:

\[
f(\mathbf x)=\frac12\mathbf x^TQ\mathbf x-\mathbf b^T\mathbf x+c
\]

với \(Q\) đối xứng xác định dương.

Gradient:

\[
\nabla f(\mathbf x)=Q\mathbf x-\mathbf b
\]

Hessian:

\[
H_f(\mathbf x)=Q
\]

Bước Newton giải:

\[
Q\mathbf p=-(Q\mathbf x-\mathbf b)
\]

suy ra:

\[
\mathbf p=-\mathbf x+Q^{-1}\mathbf b
\]

Do đó:

\[
\boxed{\mathbf x+\mathbf p=Q^{-1}\mathbf b}
\]

Đây chính là nghiệm tối ưu. Vì mô hình Taylor bậc hai trùng với hàm thật, một bước Newton chính xác đi đến nghiệm từ bất kỳ điểm bắt đầu nào.

### 6.1. Ví dụ số

Xét:

\[
f(x,y)=x^2+2y^2-2x-8y
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
2x-2\\
4y-8
\end{bmatrix}
\]

Hessian:

\[
H=
\begin{bmatrix}
2&0\\
0&4
\end{bmatrix}
\]

Điều kiện gradient bằng 0 cho:

\[
x=1,\qquad y=2
\]

Chọn điểm đầu \(\mathbf x_0=(0,0)^T\). Khi đó:

\[
\mathbf g_0=
\begin{bmatrix}-2\\-8\end{bmatrix}
\]

Bước Newton giải:

\[
\begin{bmatrix}
2&0\\0&4
\end{bmatrix}
\begin{bmatrix}p_x\\p_y\end{bmatrix}
=
\begin{bmatrix}2\\8\end{bmatrix}
\]

nên:

\[
\mathbf p_0=
\begin{bmatrix}1\\2\end{bmatrix}
\]

Cập nhật:

\[
\mathbf x_1=\mathbf x_0+\mathbf p_0
=\begin{bmatrix}1\\2\end{bmatrix}
\]

Ta đến nghiệm tối ưu ngay sau một bước.

## 7. Ví dụ Newton cho hàm phi tuyến một biến

Xét:

\[
f(x)=x^4-2x^2
\]

Đạo hàm:

\[
f'(x)=4x^3-4x,\qquad
f''(x)=12x^2-4
\]

Bước Newton:

\[
x_{k+1}
=x_k-\frac{4x_k^3-4x_k}{12x_k^2-4}
\]

Các điểm dừng thỏa:

\[
4x(x^2-1)=0
\]

nên:

\[
x=0,\quad x=1,\quad x=-1
\]

Đạo hàm bậc hai:

\[
f''(0)=-4<0
\]

nên \(x=0\) là cực đại địa phương. Còn:

\[
f''(1)=f''(-1)=8>0
\]

nên \(x=\pm1\) là các cực tiểu địa phương.

Ví dụ này cho thấy Newton giải phương trình \(f'(x)=0\), nhưng không tự phân biệt nghiệm nào là cực tiểu. Cần xét dấu Hessian hoặc có cơ chế chọn điểm dừng phù hợp.

Tùy điểm bắt đầu, Newton có thể hội tụ đến cực đại hoặc điểm yên ngựa; thuật toán tìm điểm dừng không đồng nghĩa với thuật toán bảo đảm tìm cực tiểu toàn cục.

## 8. Newton thuần túy có thể thất bại như thế nào?

Có một số tình huống khiến bước Newton không phù hợp:

- Hessian không xác định, nên hướng Newton có thể không phải hướng giảm.
- Hessian suy biến, hệ tuyến tính không có nghiệm duy nhất.
- Hessian gần suy biến, bước Newton quá lớn.
- Điểm hiện tại ở xa nghiệm, mô hình Taylor bậc hai có thể không mô tả tốt hàm.
- Hàm có nhiều điểm dừng, nên kết quả phụ thuộc điểm khởi tạo.
- Hàm không đủ trơn hoặc đạo hàm bậc hai không ổn định.

Ví dụ hàm:

\[
f(x)=x^4
\]

có cực tiểu toàn cục tại \(x=0\), nhưng:

\[
f'(x)=4x^3,\qquad f''(x)=12x^2
\]

Với \(x\ne0\), Newton cho:

\[
x_{k+1}
=x_k-\frac{4x_k^3}{12x_k^2}
=\frac23x_k
\]

Phương pháp vẫn tiến về 0, nhưng chỉ hội tụ tuyến tính với tỷ lệ \(2/3\), không phải hội tụ bậc hai. Tại nghiệm \(x=0\), Hessian bằng 0 và không khả nghịch.

Đây là ví dụ cho thấy điều kiện Hessian xác định dương tại nghiệm quan trọng đối với bảo đảm hội tụ bậc hai chuẩn.

## 9. Line search: chọn độ dài bước

Thay vì luôn cập nhật toàn bộ bước Newton, ta dùng:

\[
\boxed{
\mathbf x_{k+1}
=\mathbf x_k+\alpha_k\mathbf p_k
}
\]

với \(0<\alpha_k\le1\).

\(\alpha_k\) được gọi là độ dài bước. Nếu \(\alpha_k=1\), ta lấy bước Newton đầy đủ. Nếu \(0<\alpha_k<1\), ta chỉ đi một phần của bước.

Line search chọn \(\alpha_k\) sao cho hàm mục tiêu giảm đủ nhiều.

### 9.1. Điều kiện Armijo

Với hướng giảm \(\mathbf p_k\), điều kiện Armijo là:

\[
\boxed{
f(\mathbf x_k+\alpha_k\mathbf p_k)
\le
f(\mathbf x_k)
+c_1\alpha_k\nabla f(\mathbf x_k)^T\mathbf p_k
}
\]

trong đó \(0<c_1<1\), thường chọn một giá trị nhỏ.

Vì tích vô hướng gradient–hướng giảm là âm, vế phải nhỏ hơn \(f(\mathbf x_k)\). Điều kiện này yêu cầu mức giảm thực tế đủ lớn so với mức giảm tuyến tính dự đoán.

Một cách tìm bước là backtracking:

1. Bắt đầu \(\alpha=1\).
2. Nếu điều kiện Armijo chưa thỏa, thay \(\alpha\leftarrow\beta\alpha\), với \(0<\beta<1\).
3. Lặp đến khi điều kiện thỏa.
4. Cập nhật điểm.

### 9.2. Điều kiện Wolfe

Điều kiện Wolfe bổ sung yêu cầu về độ dốc tại điểm mới. Với \(0<c_1<c_2<1\):

\[
f(\mathbf x+\alpha\mathbf p)
\le
f(\mathbf x)+c_1\alpha\nabla f(\mathbf x)^T\mathbf p
\]

và:

\[
\nabla f(\mathbf x+\alpha\mathbf p)^T\mathbf p
\ge
c_2\nabla f(\mathbf x)^T\mathbf p
\]

Điều kiện thứ hai tránh chọn bước quá ngắn trong một số phương pháp. Strong Wolfe thay điều kiện độ dốc bằng một điều kiện trị tuyệt đối chặt hơn.

Line search giúp kiểm soát độ giảm thực tế, nhưng không tự bảo đảm hội tụ đến cực tiểu toàn cục nếu hàm không lồi hoặc các giả thiết khác không thỏa.

## 10. Damping và Newton điều chỉnh

Một cách đơn giản để kiểm soát bước là dùng hệ số damping:

\[
\boxed{
\mathbf x_{k+1}
=\mathbf x_k+\alpha_k\mathbf p_N,
\qquad 0<\alpha_k\le1
}
\]

Nếu bước đầy đủ quá mạnh, chọn \(\alpha_k\) nhỏ hơn. Khi gần nghiệm và mô hình cục bộ chính xác, có thể tăng dần về 1 để tận dụng tốc độ hội tụ của Newton.

Một cách khác là điều chỉnh Hessian:

\[
\boxed{
(H+\lambda I)\mathbf p=-\mathbf g
}
\]

với \(\lambda>0\). Khi \(H+\lambda I\) xác định dương, nghiệm hệ tạo ra hướng giảm nếu \(\mathbf g\ne0\).

Tăng \(\lambda\) làm bước thận trọng hơn; giảm \(\lambda\) đưa phương pháp gần Newton thuần túy. Cách điều chỉnh này liên hệ với Levenberg–Marquardt trong bài toán bình phương tối thiểu phi tuyến.

Không nên chọn \(\lambda\) tùy ý rồi mặc định hệ đã xác định dương. Với Hessian có giá trị riêng âm lớn về trị tuyệt đối, cần chọn độ dịch đủ lớn hoặc dùng phương pháp điều chỉnh thích hợp.

## 11. Trust region: giới hạn vùng tin cậy

Line search chọn độ dài trên một hướng đã có. Trust region đặt giới hạn cho độ lớn bước và chỉ tin mô hình Taylor trong một vùng quanh điểm hiện tại.

Mô hình bậc hai:

\[
m_k(\mathbf p)
=f(\mathbf x_k)+\mathbf g_k^T\mathbf p
+\frac12\mathbf p^TH_k\mathbf p
\]

Bài toán trust region:

\[
\boxed{
\min_{\|\mathbf p\|\le\Delta_k}m_k(\mathbf p)
}
\]

Trong đó \(\Delta_k>0\) là bán kính vùng tin cậy.

Sau khi tính bước thử \(\mathbf p_k\), so sánh mức giảm thực tế với mức giảm mô hình dự đoán:

\[
\boxed{
\rho_k=
\frac{
f(\mathbf x_k)-f(\mathbf x_k+\mathbf p_k)
}{
m_k(\mathbf0)-m_k(\mathbf p_k)
}
}
\]

Diễn giải:

- \(\rho_k\) gần 1: mô hình dự đoán tốt, có thể tăng vùng tin cậy.
- \(\rho_k\) dương nhưng nhỏ: mô hình dự đoán kém chính xác, nên thu nhỏ vùng.
- \(\rho_k\le0\): bước không cải thiện hàm, thường phải thu nhỏ vùng hoặc từ chối bước.

Trust region có thể xử lý tốt hơn các tình huống Hessian không xác định hoặc mô hình cục bộ kém tin cậy. Các thuật toán trust region giải một bài toán con có ràng buộc bán kính, thay vì dùng trực tiếp nghiệm Newton không giới hạn.

## 12. Newton cho bài toán không lồi

Trong bài toán không lồi, Hessian có thể có cả giá trị riêng dương và âm. Khi đó bước Newton có thể đi theo hướng làm mô hình tăng.

Một số cách xử lý:

### 12.1. Dịch Hessian

Chọn \(\lambda\) đủ lớn để:

\[
H+\lambda I\succ0
\]

rồi giải:

\[
(H+\lambda I)\mathbf p=-\mathbf g
\]

Đây là cách tạo một mô hình bậc hai lồi hơn quanh điểm hiện tại. Việc chọn \(\lambda\) có thể dựa trên giá trị riêng nhỏ nhất, quy tắc thích nghi hoặc chiến lược trust region.

### 12.2. Chỉnh sửa phổ

Phân rã:

\[
H=Q\Lambda Q^T
\]

sau đó thay các giá trị riêng quá nhỏ hoặc âm bằng các giá trị dương có ngưỡng:

\[
\widetilde\lambda_i=\max(\lambda_i,\epsilon)
\]

Tạo Hessian điều chỉnh:

\[
\widetilde H=Q\widetilde\Lambda Q^T
\]

và dùng \(\widetilde H\) để xác định bước. Phương pháp này thay đổi mô hình độ cong, nên cần đánh giá mức giảm của hàm thật.

### 12.3. Tìm hướng cong âm

Nếu Hessian có giá trị riêng âm, tồn tại hướng \(\mathbf v\) sao cho:

\[
\mathbf v^TH\mathbf v<0
\]

Điều này có thể chỉ ra điểm hiện tại là điểm yên ngựa hoặc mô hình cục bộ không lồi. Một số thuật toán dùng hướng cong âm để rời khỏi điểm yên ngựa thay vì cố giải hệ Newton như thể Hessian xác định dương.

## 13. Điều kiện hội tụ của Newton

Newton không có bảo đảm hội tụ toàn cục chỉ từ công thức cập nhật. Tốc độ hội tụ nhanh nhất thường được phát biểu dưới các giả thiết cục bộ.

Một tập giả thiết điển hình:

- \(f\) có đạo hàm bậc hai liên tục gần nghiệm \(\mathbf x^*\).
- \(\nabla f(\mathbf x^*)=\mathbf0\).
- Hessian \(H_f(\mathbf x^*)\) xác định dương.
- Hessian biến thiên đủ đều gần nghiệm, chẳng hạn Lipschitz.
- Điểm khởi tạo đủ gần \(\mathbf x^*\).
- Hệ Newton được giải với độ chính xác thích hợp.

Khi đó Newton thuần túy với bước đầy đủ có thể hội tụ bậc hai:

\[
\boxed{
\|\mathbf x_{k+1}-\mathbf x^*\|
\le C\|\mathbf x_k-\mathbf x^*\|^2
}
\]

với một hằng số \(C>0\) trong một lân cận thích hợp.

Hội tụ bậc hai có nghĩa là khi đã đủ gần nghiệm, sai số ở bước kế tiếp tỷ lệ với bình phương sai số hiện tại. Số chữ số chính xác có thể tăng nhanh qua các vòng lặp.

### 13.1. Phân biệt hội tụ cục bộ và toàn cục

- **Hội tụ cục bộ:** bảo đảm khi điểm đầu đủ gần nghiệm và các điều kiện địa phương thỏa mãn.
- **Hội tụ toàn cục:** thuật toán có thể bắt đầu từ một miền rộng hơn và vẫn tiến đến nghiệm phù hợp dưới các giả thiết toàn cục.

Line search và trust region giúp tăng độ tin cậy toàn cục, nhưng các bảo đảm cụ thể vẫn cần giả thiết như tính trơn, bị chặn dưới, điều kiện miền phù hợp hoặc tính lồi.

### 13.2. Hàm lồi và cực tiểu toàn cục

Nếu \(f\) lồi trên miền lồi, mọi điểm dừng là cực tiểu toàn cục. Nếu \(f\) lồi nghiêm ngặt, cực tiểu toàn cục nếu tồn tại là duy nhất.

Newton không tự tạo ra tính lồi. Hessian xác định dương tại một điểm chỉ cho thông tin cục bộ; muốn kết luận hàm lồi trên toàn miền cần Hessian bán xác định dương tại mọi điểm trong miền lồi đối với hàm hai lần khả vi.

## 14. Tiêu chuẩn dừng

Một thuật toán Newton thực tế cần xác định khi nào dừng. Một số tiêu chuẩn thường dùng:

### 14.1. Chuẩn gradient

Dừng khi:

\[
\boxed{
\|\nabla f(\mathbf x_k)\|_2\le\varepsilon_g
}
\]

Gradient nhỏ cho thấy điểm gần thỏa điều kiện dừng bậc nhất. Tuy nhiên, gradient nhỏ không tự bảo đảm đó là cực tiểu.

### 14.2. Độ dài bước

Dừng khi:

\[
\|\mathbf p_k\|_2\le\varepsilon_x(1+\|\mathbf x_k\|_2)
\]

Bước rất nhỏ cho thấy các lần cập nhật gần như không thay đổi nghiệm. Nhưng bước nhỏ cũng có thể xuất hiện do damping mạnh hoặc điều kiện số kém.

### 14.3. Mức thay đổi hàm

Dừng khi:

\[
|f(\mathbf x_{k+1})-f(\mathbf x_k)|
\le\varepsilon_f(1+|f(\mathbf x_k)|)
\]

Mức giảm nhỏ không nhất thiết có nghĩa đã tối ưu tốt; cần kết hợp với gradient và kiểm tra điều kiện.

### 14.4. Newton decrement

Khi \(H\succ0\), định nghĩa bình phương Newton decrement:

\[
\boxed{
\lambda_N^2=\mathbf g^TH^{-1}\mathbf g
}
\]

Đại lượng này liên hệ với độ giảm dự đoán của mô hình bậc hai. Trong một số lớp hàm đặc biệt, chẳng hạn hàm tự điều hòa (self-concordant), Newton decrement có thể được dùng để kiểm soát khoảng cách đến tối ưu. Với hàm tổng quát, cần tránh diễn giải nó như một bảo đảm phổ quát nếu chưa có giả thiết tương ứng.

## 15. Newton có ràng buộc

Bài học tập trung vào tối ưu không ràng buộc. Khi có ràng buộc, bước Newton phải tôn trọng điều kiện khả thi.

Xét bài toán với ràng buộc đẳng thức tuyến tính:

\[
\min_{\mathbf x} f(\mathbf x)
\quad\text{subject to}\quad C\mathbf x=\mathbf d
\]

Điều kiện tối ưu bậc nhất được viết bằng nhân tử Lagrange \(\boldsymbol\nu\):

\[
\nabla f(\mathbf x)+C^T\boldsymbol\nu=\mathbf0
\]

\[
C\mathbf x-\mathbf d=\mathbf0
\]

Một hệ Newton cho các điều kiện KKT có dạng khối:

\[
\boxed{
\begin{bmatrix}
H&C^T\\
C&0
\end{bmatrix}
\begin{bmatrix}
\mathbf p\\
\Delta\boldsymbol\nu
\end{bmatrix}
=
-
\begin{bmatrix}
\nabla f(\mathbf x)+C^T\boldsymbol\nu\\
C\mathbf x-\mathbf d
\end{bmatrix}
}
\]

Trong đó \(H\) là Hessian của hàm Lagrange theo \(\mathbf x\). Hệ này tìm đồng thời hiệu chỉnh biến và nhân tử Lagrange.

Với ràng buộc bất đẳng thức, thường cần active-set, barrier hoặc các phương pháp điểm trong. Không thể chỉ áp dụng công thức Newton không ràng buộc rồi bỏ qua tính khả thi.

## 16. Chi phí tính toán và cách triển khai

Bước Newton yêu cầu tính gradient, Hessian và giải hệ tuyến tính.

Với \(n\) biến:

- Gradient có \(n\) thành phần.
- Hessian đầy đủ có \(n^2\) phần tử.
- Lưu Hessian dày cần \(O(n^2)\) bộ nhớ.
- Phân rã Cholesky hoặc LU của ma trận dày thường có chi phí bậc \(O(n^3)\).
- Giải hệ sau khi phân rã có thể rẻ hơn đáng kể so với phân rã ban đầu.

### 16.1. Cholesky khi Hessian xác định dương

Nếu \(H\succ0\), có thể phân rã:

\[
H=LL^T
\]

với \(L\) tam giác dưới. Giải:

\[
LL^T\mathbf p=-\mathbf g
\]

qua hai bước thế tiến và thế lùi. Cholesky thường hiệu quả hơn LU tổng quát cho ma trận đối xứng xác định dương.

### 16.2. Hessian thưa

Trong nhiều mô hình, mỗi biến chỉ tương tác với một số ít biến khác. Hessian khi đó có thể thưa. Khai thác cấu trúc thưa giúp giảm bộ nhớ và chi phí phân rã.

Tuy nhiên, phép phân rã có thể tạo thêm phần tử khác 0 (fill-in). Thứ tự hoán vị biến ảnh hưởng đến mức fill-in và hiệu năng.

### 16.3. Hessian-vector product

Với số biến rất lớn, có thể tránh lưu Hessian bằng cách tính:

\[
H(\mathbf x)\mathbf v
\]

cho các vectơ \(\mathbf v\). Các phương pháp Newton-CG dùng phép nhân Hessian-vectơ trong thuật toán Krylov để xấp xỉ bước Newton.

Cách này phù hợp khi Hessian dày nhưng việc nhân Hessian-vectơ có thể tính hiệu quả bằng đạo hàm tự động hoặc cấu trúc mô hình.

### 16.4. Giải hệ không chính xác

Không phải lúc nào cũng cần giải:

\[
H\mathbf p=-\mathbf g
\]

với độ chính xác cao ở mọi vòng lặp. Newton không chính xác cho phép dùng một nghiệm gần đúng nếu residual:

\[
\mathbf r=H\mathbf p+\mathbf g
\]

được kiểm soát thích hợp. Khi còn xa nghiệm, giải hệ quá chính xác có thể lãng phí; khi gần nghiệm, độ chính xác cao hơn có thể cần thiết để đạt tốc độ hội tụ nhanh.

## 17. So sánh Newton với gradient descent và quasi-Newton

| Phương pháp | Thông tin sử dụng | Đặc điểm |
|---|---|---|
| Gradient descent | Gradient | Mỗi bước tương đối rẻ, cần chọn learning rate |
| Newton | Gradient và Hessian | Tính bước theo độ cong, chi phí mỗi bước cao hơn |
| Quasi-Newton (BFGS, L-BFGS) | Gradient và xấp xỉ nghịch đảo Hessian | Tránh tính Hessian đầy đủ, cân bằng chi phí và tốc độ |
| Gauss–Newton | Jacobian của residual và cấu trúc bình phương tối thiểu | Xấp xỉ Hessian, hữu ích cho least squares |

Gradient descent có thể phù hợp với bài toán rất lớn khi gradient dễ tính và Hessian quá tốn kém. Newton thường hiệu quả khi số biến vừa phải, Hessian có thể giải được và cần độ chính xác cao gần nghiệm.

BFGS cập nhật một xấp xỉ độ cong từ các gradient qua nhiều vòng lặp. L-BFGS chỉ lưu một số cặp thông tin gần nhất để giảm bộ nhớ, phù hợp với bài toán lớn hơn.

## 18. Quy trình áp dụng phương pháp Newton

Khi giải bài toán tối ưu, có thể theo trình tự:

1. **Xác định hàm mục tiêu và miền:** nêu rõ biến, miền xác định và các ràng buộc nếu có.
2. **Tính gradient:** xác định điều kiện dừng bậc nhất.
3. **Tính Hessian:** lấy các đạo hàm riêng bậc hai và kiểm tra tính đối xứng khi đủ điều kiện trơn.
4. **Chọn điểm khởi tạo:** điểm đầu ảnh hưởng đến hội tụ và nghiệm mà thuật toán tìm được.
5. **Phân tích độ cong:** kiểm tra Hessian xác định dương, suy biến hay không xác định.
6. **Tính hướng:** giải \(H\mathbf p=-\mathbf g\), dùng phân rã phù hợp.
7. **Kiểm tra hướng giảm:** nếu \(\mathbf g^T\mathbf p\ge0\), cân nhắc chỉnh Hessian hoặc hướng khác.
8. **Chọn độ dài bước:** dùng bước đầy đủ, damping, line search hoặc trust region.
9. **Cập nhật:** \(\mathbf x_{k+1}=\mathbf x_k+\alpha_k\mathbf p_k\).
10. **Kiểm tra dừng:** xét gradient, bước, mức thay đổi hàm và residual.
11. **Xác nhận loại điểm:** kiểm tra Hessian tại nghiệm để phân biệt cực tiểu, cực đại hoặc yên ngựa.
12. **Báo cáo:** nêu số vòng lặp, tiêu chuẩn dừng, giá trị hàm, chuẩn gradient và giới hạn của kết quả.

### 18.1. Giả mã Newton có line search

~~~text
newton_minimize(f, x, tolerance, max_iterations):
    for k in 0..max_iterations-1:
        g = gradient(f, x)
        H = hessian(f, x)

        if norm(g) <= tolerance:
            return x

        solve H * p = -g

        if dot(g, p) >= 0:
            p = choose_descent_direction(H, g)

        alpha = 1
        while f(x + alpha * p) >
              f(x) + c1 * alpha * dot(g, p):
            alpha = beta * alpha

        x = x + alpha * p

    return x
~~~

Trong đó \(0<\beta<1\) là hệ số thu nhỏ bước và \(0<c_1<1\) là hằng số Armijo. Hàm chọn hướng giảm cần được triển khai bằng một phương pháp có bảo đảm phù hợp, chẳng hạn dịch Hessian hoặc trust region; không nên thay thế tùy ý mà không kiểm tra.

## 19. Những lỗi thường gặp

1. **Nhầm giải \(\nabla f=0\) với tìm cực tiểu:** Newton có thể hội tụ đến cực đại hoặc điểm yên ngựa.
2. **Tính nghịch đảo Hessian tường minh:** nên giải hệ tuyến tính \(H\mathbf p=-\mathbf g\).
3. **Giả định Hessian luôn xác định dương:** hàm không lồi có thể có Hessian không xác định.
4. **Dùng bước đầy đủ ở mọi vòng lặp:** khi xa nghiệm, bước Newton có thể làm hàm tăng.
5. **Bỏ qua Hessian suy biến hoặc gần suy biến:** hệ có thể không giải được hoặc bước rất lớn.
6. **Nhầm tốc độ hội tụ cục bộ với bảo đảm toàn cục:** hội tụ bậc hai yêu cầu điểm đầu đủ gần và giả thiết trơn, không suy biến.
7. **Chỉ dùng gradient làm tiêu chuẩn dừng:** cần kiểm tra thêm độ cong để xác nhận loại điểm dừng.
8. **Dùng line search khi hướng không giảm:** điều kiện Armijo cần một hướng có tích vô hướng gradient–hướng âm.
9. **Dịch Hessian mà không kiểm tra độ dịch:** hệ số điều chỉnh phải đủ để tạo mô hình phù hợp.
10. **Nhầm trust region với line search:** trust region giới hạn vùng tối ưu mô hình; line search chọn độ dài trên một hướng.
11. **Bỏ qua ràng buộc:** bài toán có ràng buộc cần điều kiện KKT hoặc phương pháp chuyên biệt.
12. **Không theo dõi residual của hệ Newton:** nghiệm tuyến tính gần đúng có thể làm bước sai nếu hệ điều kiện kém.
13. **Lưu Hessian dày cho bài toán lớn:** nên cân nhắc Hessian thưa, HVP hoặc quasi-Newton.
14. **Kết luận cực tiểu toàn cục từ Hessian xác định dương tại một điểm:** cần tính lồi trên toàn miền hoặc lập luận toàn cục khác.

## 20. Bài tập tự kiểm tra

**Bài 1.** Viết công thức bước Newton cho hàm một biến.

**Đáp án:**

\[
x_{k+1}=x_k-\frac{f'(x_k)}{f''(x_k)}
\]

khi \(f''(x_k)\ne0\).

**Bài 2.** Viết hệ tuyến tính xác định bước Newton cho hàm nhiều biến.

**Đáp án:**

\[
H_f(\mathbf x_k)\mathbf p_k=-\nabla f(\mathbf x_k)
\]

và cập nhật \(\mathbf x_{k+1}=\mathbf x_k+\mathbf p_k\) nếu dùng bước đầy đủ.

**Bài 3.** Vì sao Hessian xác định dương làm hướng Newton trở thành hướng giảm?

**Đáp án:** Vì:

\[
\nabla f(\mathbf x)^T\mathbf p_N
=-\nabla f(\mathbf x)^TH^{-1}\nabla f(\mathbf x)<0
\]

khi gradient khác 0 và \(H\succ0\).

**Bài 4.** Với hàm bậc hai có Hessian xác định dương, Newton chính xác cần bao nhiêu bước để đến nghiệm tối ưu?

**Đáp án:** Một bước, vì mô hình Taylor bậc hai trùng với hàm thật.

**Bài 5.** Line search dùng để làm gì?

**Đáp án:** Chọn độ dài bước để bảo đảm mức giảm thực tế đủ phù hợp với mức giảm dự đoán, ví dụ theo điều kiện Armijo.

**Bài 6.** Trust region khác line search ở điểm nào?

**Đáp án:** Trust region giới hạn độ dài bước trong một vùng mà mô hình cục bộ được tin cậy; line search chọn độ dài trên một hướng đã xác định.

**Bài 7.** Newton có luôn tìm cực tiểu không?

**Đáp án:** Không. Phương pháp có thể hội tụ đến cực đại hoặc điểm yên ngựa vì nó giải điều kiện gradient bằng 0; cần phân tích Hessian và dùng cơ chế phù hợp.

**Bài 8.** Nêu một điều kiện điển hình cho hội tụ bậc hai cục bộ.

**Đáp án:** Hàm có Hessian Lipschitz gần nghiệm, Hessian tại nghiệm xác định dương, và điểm khởi tạo đủ gần nghiệm để bước Newton đầy đủ nằm trong vùng hội tụ.

**Bài 9.** Newton decrement được định nghĩa thế nào khi Hessian xác định dương?

**Đáp án:**

\[
\lambda_N^2=\mathbf g^TH^{-1}\mathbf g
\]

Nó đo độ giảm dự đoán theo mô hình bậc hai và có diễn giải mạnh hơn trong một số lớp hàm có giả thiết bổ sung.

**Bài 10.** Nếu Hessian không xác định, có thể xử lý bước Newton như thế nào?

**Đáp án:** Có thể dùng line search với hướng giảm thích hợp, trust region, dịch Hessian hoặc chỉnh sửa phổ để xây dựng mô hình phù hợp.

**Bài 11.** Vì sao không nên tính \(H^{-1}\) tường minh trong mỗi vòng lặp?

**Đáp án:** Giải hệ tuyến tính thường rẻ và ổn định hơn; việc tính toàn bộ nghịch đảo tạo thêm công việc và có thể khuếch đại sai số số học.

## Kết luận

Phương pháp Newton tìm bước cập nhật bằng cách cực tiểu hóa mô hình Taylor bậc hai quanh điểm hiện tại:

\[
H_f(\mathbf x_k)\mathbf p_k=-\nabla f(\mathbf x_k)
\]

Hessian mô tả độ cong theo từng hướng và điều chỉnh bước khác nhau theo các giá trị riêng. Với Hessian xác định dương, hướng Newton là hướng giảm; với hàm bậc hai xác định dương, phương pháp tìm nghiệm tối ưu trong một bước nếu giải chính xác.

Đối với hàm phi tuyến, Newton có tốc độ hội tụ bậc hai khi đã đủ gần nghiệm và các giả thiết trơn, không suy biến được thỏa mãn. Ở xa nghiệm hoặc trong bài toán không lồi, bước thuần túy có thể thất bại. Line search, damping, trust region và chỉnh sửa Hessian giúp kiểm soát bước và xử lý độ cong không thuận lợi.

Khi triển khai, cần giải hệ tuyến tính thay vì tính nghịch đảo tường minh, kiểm tra Hessian và hướng giảm, chọn tiêu chuẩn dừng phù hợp, đồng thời phân biệt hội tụ cục bộ với bảo đảm toàn cục. Những nguyên tắc này giúp sử dụng thông tin độ cong hiệu quả trong tối ưu hóa và các bài toán tính toán khoa học.
