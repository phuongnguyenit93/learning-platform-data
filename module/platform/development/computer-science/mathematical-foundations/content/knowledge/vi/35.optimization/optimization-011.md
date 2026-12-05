# Hạ gradient, lựa chọn bước và tiêu chí dừng

Hạ gradient (gradient descent) là một phương pháp lặp để giảm một hàm mục tiêu khả vi. Ở mỗi vòng lặp, thuật toán tính gradient tại nghiệm hiện tại rồi dịch chuyển theo hướng ngược gradient. Hai quyết định ảnh hưởng trực tiếp đến hành vi của thuật toán là **hướng cập nhật** và **độ dài bước**. Hướng ngược gradient cho biết phía giảm nhanh nhất tại điểm hiện tại; độ dài bước quyết định ta đi xa đến đâu theo hướng đó.

Nếu bước quá lớn, hàm mục tiêu có thể tăng, thuật toán dao động hoặc mất ổn định. Nếu bước quá nhỏ, tiến độ có thể rất chậm. Thuật toán cũng cần một tiêu chí dừng hợp lý: dừng quá sớm có thể để lại sai số lớn, còn chạy quá lâu có thể chỉ tốn tài nguyên để cải thiện không đáng kể. Vì vậy, chọn bước và tiêu chí dừng là phần cốt lõi của việc triển khai tối ưu hóa bằng hạ gradient.

Bài học thuộc chương **Tối ưu hóa** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Viết quy tắc cập nhật hạ gradient và giải thích vai trò của gradient, hướng giảm và độ dài bước.
- Phân biệt hướng tìm kiếm với kích thước bước (learning rate).
- Dùng bổ đề giảm để xác định điều kiện bước đủ nhỏ cho hàm có gradient Lipschitz.
- So sánh bước cố định, tìm kiếm bước (line search), lịch giảm bước và phương pháp bước thích nghi.
- Áp dụng điều kiện Armijo và hiểu mục đích của điều kiện Wolfe.
- Giải thích ảnh hưởng của độ cong, số điều kiện và cách chuẩn hóa biến đến lựa chọn bước.
- Chọn tiêu chí dừng dựa trên chuẩn gradient, độ dịch chuyển, thay đổi hàm mục tiêu, phần dư và ngân sách tính toán.
- Phân biệt tiêu chí dừng số với một chứng minh rằng nghiệm đã tối ưu toàn cục.
- Điều chỉnh cách dừng cho bài toán có ràng buộc và gradient ngẫu nhiên.
- Đọc, cài đặt và kiểm tra một vòng lặp hạ gradient trên ví dụ số.

## 1. Bài toán và quy tắc cập nhật

Xét bài toán tối thiểu hóa:

\[
\min_{x\in\mathbb R^n} f(x),
\]

trong đó \(f:\mathbb R^n\to\mathbb R\) khả vi. Tại điểm hiện tại \(x_k\), gradient:

\[
\nabla f(x_k)
\]

chỉ hướng tăng nhanh nhất theo chuẩn Euclid. Vì vậy, hướng ngược gradient:

\[
p_k=-\nabla f(x_k)
\]

là hướng giảm nhanh nhất trên một đơn vị khoảng cách, nếu gradient khác 0.

Quy tắc hạ gradient:

\[
\boxed{
x_{k+1}=x_k-\alpha_k\nabla f(x_k)
}
\]

trong đó:

- \(x_k\): nghiệm hiện tại ở vòng lặp \(k\).
- \(\nabla f(x_k)\): gradient tại nghiệm hiện tại.
- \(-\nabla f(x_k)\): hướng cập nhật.
- \(\alpha_k>0\): độ dài bước, thường gọi là learning rate hoặc step size.

Gradient quyết định hướng; \(\alpha_k\) quyết định khoảng cách di chuyển. Hai yếu tố này có vai trò khác nhau.

### 1.1. Vì sao hướng ngược gradient làm giảm hàm tại chỗ?

Với hướng \(p=-\nabla f(x)\), đạo hàm theo hướng là:

\[
D_pf(x)=\nabla f(x)^Tp
=-\|\nabla f(x)\|_2^2.
\]

Nếu \(\nabla f(x)\ne0\), biểu thức âm. Vì vậy, với một bước dương đủ nhỏ, hàm giảm ở bậc nhất:

\[
f(x-\alpha\nabla f(x))
\approx f(x)-\alpha\|\nabla f(x)\|_2^2.
\]

Đây là kết luận cục bộ. Nó không khẳng định mọi bước \(\alpha>0\) đều làm hàm giảm; khi đi quá xa, độ cong của hàm có thể khiến giá trị mục tiêu tăng trở lại.

### 1.2. Điểm dừng của hạ gradient

Nếu:

\[
\nabla f(x_k)=0,
\]

thì bước cập nhật bằng 0 với mọi \(\alpha_k\). Điểm đó là điểm dừng bậc nhất. Nó có thể là cực tiểu, cực đại, điểm yên ngựa hoặc một điểm phẳng khác. Hạ gradient không tự phân loại được điểm dừng chỉ từ điều kiện này.

## 2. Độ dài bước và độ cong của hàm

Một bước cố định đơn giản dễ cài đặt, nhưng cần hiểu mức bước phù hợp với độ cong của hàm.

Xét hàm một biến:

\[
f(x)=\frac12x^2.
\]

Gradient là \(f'(x)=x\), nên:

\[
x_{k+1}=x_k-\alpha x_k=(1-\alpha)x_k.
\]

- Nếu \(0<\alpha<1\), độ lớn của \(x_k\) giảm đều về 0.
- Nếu \(\alpha=1\), thuật toán đến nghiệm 0 ngay trong một bước.
- Nếu \(1<\alpha<2\), dấu của \(x_k\) đổi qua mỗi bước nhưng độ lớn vẫn giảm.
- Nếu \(\alpha=2\), độ lớn không giảm.
- Nếu \(\alpha>2\), độ lớn tăng và thuật toán phân kỳ, trừ trường hợp khởi đầu đúng tại nghiệm.

Ví dụ này cho thấy một bước lớn hơn không phải lúc nào cũng nhanh hơn. Bước quá lớn có thể làm thuật toán vượt qua nghiệm và khuếch đại sai lệch.

### 2.1. Bước cố định

Chọn:

\[
\alpha_k=\alpha>0
\]

cho mọi vòng lặp. Ưu điểm là đơn giản, chi phí thấp và dễ tái lập. Hạn chế là một giá trị phù hợp ở vùng này có thể quá lớn hoặc quá nhỏ ở vùng khác.

Bước cố định thường phù hợp khi:

- Thang đo của biến và hàm mục tiêu tương đối ổn định.
- Có thể ước lượng độ cong hoặc hằng số Lipschitz của gradient.
- Muốn có chi phí mỗi vòng lặp thấp.
- Có thể kiểm tra hội tụ trên dữ liệu đại diện.

### 2.2. Bước thay đổi theo vòng lặp

Có thể chọn \(\alpha_k\) thay đổi theo \(k\), ví dụ giảm dần theo lịch. Điều này hữu ích khi muốn bước lớn ở giai đoạn đầu để tiến nhanh và bước nhỏ hơn về sau để tinh chỉnh nghiệm.

Tuy nhiên, giảm bước quá nhanh có thể khiến thuật toán gần như dừng trước khi đến vùng nghiệm. Giảm quá chậm có thể gây dao động quanh nghiệm hoặc làm nhiễu ngẫu nhiên còn lớn.

## 3. Bổ đề giảm cho hàm có gradient Lipschitz

Một điều kiện thường dùng để phân tích hạ gradient là gradient của \(f\) Lipschitz liên tục với hằng số \(L>0\):

\[
\boxed{
\|\nabla f(x)-\nabla f(y)\|_2
\leq L\|x-y\|_2
}
\]

với mọi \(x,y\) trong miền đang xét.

Điều kiện này giới hạn tốc độ thay đổi của gradient, tương đương việc kiểm soát độ cong theo nghĩa thích hợp. Với hàm hai lần khả vi, một điều kiện đủ là chuẩn toán tử của Hessian không vượt quá \(L\) trên miền đó.

### 3.1. Bổ đề giảm (descent lemma)

Nếu gradient của \(f\) là \(L\)-Lipschitz, thì:

\[
\boxed{
f(y)\leq f(x)+\nabla f(x)^T(y-x)
+\frac L2\|y-x\|_2^2.
}
\]

Thay:

\[
y=x-\alpha\nabla f(x),
\]

ta thu được:

\[
\begin{aligned}
f(x-\alpha\nabla f(x))
&\leq f(x)
-\alpha\|\nabla f(x)\|_2^2
+\frac L2\alpha^2\|\nabla f(x)\|_2^2\\
&=f(x)
-\alpha\left(1-\frac{L\alpha}{2}\right)
\|\nabla f(x)\|_2^2.
\end{aligned}
\]

Do đó:

\[
\boxed{
f(x_{k+1})
\leq f(x_k)
-\alpha_k\left(1-\frac{L\alpha_k}{2}\right)
\|\nabla f(x_k)\|_2^2.
}
\]

### 3.2. Điều kiện bước để bảo đảm giảm

Nếu:

\[
0<\alpha_k<\frac2L
\]

và gradient khác 0, vế trừ là dương, nên bổ đề bảo đảm:

\[
f(x_{k+1})<f(x_k).
\]

Một lựa chọn bảo thủ và thường dễ dùng là:

\[
\boxed{0<\alpha_k\leq\frac1L.}
\]

Khi đó:

\[
f(x_{k+1})
\leq f(x_k)
-\frac{\alpha_k}{2}\|\nabla f(x_k)\|_2^2.
\]

Điều kiện \(0<\alpha<2/L\) là điều kiện đủ để giảm theo bổ đề trên; nó không có nghĩa mọi bước ngoài khoảng đó đều thất bại với mọi hàm. Nó cũng không tự bảo đảm hội tụ đến cực tiểu toàn cục nếu hàm không lồi hoặc các giả định khác không được thỏa.

### 3.3. Phác thảo chứng minh bổ đề giảm

Đặt \(d=y-x\) và xét hàm một biến:

\[
\phi(t)=f(x+td),\qquad 0\leq t\leq1.
\]

Theo quy tắc dây chuyền:

\[
\phi'(t)=\nabla f(x+td)^Td.
\]

Từ định lý cơ bản của giải tích:

\[
f(y)-f(x)
=\int_0^1\nabla f(x+td)^Td\,dt.
\]

Cộng trừ \(\nabla f(x)\) trong tích phân:

\[
\begin{aligned}
f(y)-f(x)
&=\nabla f(x)^Td\\
&\quad+\int_0^1
(\nabla f(x+td)-\nabla f(x))^Td\,dt.
\end{aligned}
\]

Dùng Cauchy–Schwarz và tính Lipschitz:

\[
\begin{aligned}
&|(\nabla f(x+td)-\nabla f(x))^Td|\\
&\leq
\|\nabla f(x+td)-\nabla f(x)\|_2\|d\|_2\\
&\leq Lt\|d\|_2^2.
\end{aligned}
\]

Tích phân từ 0 đến 1 cho cận \(L\|d\|_2^2/2\), suy ra bổ đề.

## 4. Chọn bước từ cấu trúc của hàm

### 4.1. Hàm bậc hai

Xét:

\[
f(x)=\frac12x^TAx-b^Tx+c,
\]

với \(A\) đối xứng xác định dương. Gradient:

\[
\nabla f(x)=Ax-b.
\]

Hessian bằng \(A\). Nếu trị riêng nhỏ nhất và lớn nhất của \(A\) lần lượt là:

\[
0<\mu=\lambda_{\min}(A)
\leq\lambda_{\max}(A)=L,
\]

thì gradient là \(L\)-Lipschitz.

Điều kiện:

\[
0<\alpha<\frac2L
\]

bảo đảm hạ gradient với bước cố định hội tụ về nghiệm duy nhất trong trường hợp hàm bậc hai xác định dương này.

### 4.2. Ảnh hưởng của số điều kiện

Số điều kiện phổ của ma trận Hessian xác định dương:

\[
\kappa=\frac{L}{\mu}.
\]

Nếu \(\kappa\) lớn, độ cong theo các hướng khác nhau chênh lệch mạnh. Các đường đồng mức có thể kéo dài và hẹp; hạ gradient thường zigzag trong thung lũng và tiến chậm theo hướng có độ cong nhỏ.

Số điều kiện lớn là dấu hiệu bài toán nhạy hoặc khó tối ưu hơn. Chuẩn hóa biến, tiền điều kiện (preconditioning) hoặc dùng phương pháp bậc hai có thể cải thiện tốc độ.

### 4.3. Bước tối ưu cho mô hình bậc hai

Với hàm bậc hai xác định dương, bước cố định:

\[
\alpha^\ast=\frac2{L+\mu}
\]

là lựa chọn tối ưu theo hệ số co tệ nhất của phép lặp gradient trong chuẩn phù hợp. Hệ số co tương ứng:

\[
q=\frac{L-\mu}{L+\mu}
=\frac{\kappa-1}{\kappa+1}.
\]

Khi \(\kappa\) gần 1, \(q\) nhỏ và tiến độ nhanh. Khi \(\kappa\) rất lớn, \(q\) gần 1 và tiến độ chậm.

Công thức này dựa trên giả định hàm bậc hai với Hessian đối xứng xác định dương và bước không đổi. Không nên dùng nó như công thức tối ưu phổ quát cho mọi hàm phi tuyến.

## 5. Ví dụ số với bước cố định

Xét:

\[
f(x)=\frac12(x-3)^2.
\]

Ta có:

\[
f'(x)=x-3,\qquad L=1.
\]

Chọn \(x_0=0\) và \(\alpha=0.5\), thỏa \(0<\alpha<2/L=2\).

Cập nhật:

\[
x_{k+1}=x_k-0.5(x_k-3).
\]

Các vòng đầu:

| \(k\) | \(x_k\) | \(f(x_k)\) |
|---:|---:|---:|
| 0 | 0 | 4.5 |
| 1 | 1.5 | 1.125 |
| 2 | 2.25 | 0.28125 |
| 3 | 2.625 | 0.0703125 |
| 4 | 2.8125 | 0.017578125 |

Nghiệm tối ưu là \(x^\ast=3\), và các giá trị tiến dần về nghiệm. Sai số vị trí giảm một nửa mỗi vòng:

\[
|x_{k+1}-3|=0.5|x_k-3|.
\]

Nếu chọn \(\alpha=2.2\), bước vượt quá khoảng giảm được bảo đảm. Khi đó hệ số cập nhật \(1-\alpha=-1.2\), sai số đổi dấu và tăng độ lớn theo mỗi vòng, nên thuật toán phân kỳ trong ví dụ này.

## 6. Tìm kiếm bước (line search)

Thay vì chọn trước một bước cố định, **line search** tìm độ dài bước dọc theo hướng giảm \(p_k\).

Tại \(x_k\), xét hàm một biến:

\[
\phi(\alpha)=f(x_k+\alpha p_k),
\qquad \alpha>0.
\]

Với hướng giảm:

\[
\nabla f(x_k)^Tp_k<0.
\]

Line search chọn một \(\alpha_k\) sao cho bước đi tạo ra mức giảm đủ tốt mà không cần tính chính xác nghiệm cực tiểu của \(\phi\).

### 6.1. Tìm kiếm bước chính xác

Exact line search chọn:

\[
\alpha_k=\arg\min_{\alpha\geq0}
f(x_k+\alpha p_k).
\]

Cách này có thể hiệu quả với một số bài toán nhỏ hoặc hàm bậc hai, nhưng thường tốn chi phí vì phải giải một bài toán tối ưu một chiều ở mỗi vòng.

Trong thực tế, line search không chính xác thường cân bằng giữa mức giảm và chi phí đánh giá hàm.

### 6.2. Điều kiện Armijo

Điều kiện Armijo yêu cầu mức giảm thực tế phải đạt ít nhất một tỷ lệ của mức giảm tuyến tính dự đoán:

\[
\boxed{
f(x_k+\alpha p_k)
\leq
f(x_k)+c_1\alpha\nabla f(x_k)^Tp_k
}
\]

với \(0<c_1<1\).

Vì \(\nabla f(x_k)^Tp_k<0\), vế phải nhỏ hơn \(f(x_k)\). Điều kiện này loại bỏ các bước không tạo mức giảm đủ theo mô hình tuyến tính.

Với hạ gradient \(p_k=-\nabla f(x_k)\):

\[
f(x_k-\alpha\nabla f(x_k))
\leq f(x_k)-c_1\alpha\|\nabla f(x_k)\|_2^2.
\]

### 6.3. Backtracking line search

Quy trình backtracking thường dùng:

1. Chọn bước thử ban đầu \(\alpha_0>0\).
2. Chọn hệ số co \(\beta\in(0,1)\), thường nhỏ hơn 1.
3. Kiểm tra điều kiện Armijo.
4. Nếu điều kiện không đạt, thay \(\alpha\leftarrow\beta\alpha\).
5. Lặp lại đến khi đạt điều kiện hoặc chạm giới hạn thử đã đặt.

Mã giả:

~~~text
backtracking(f, grad, x, p, alpha0, beta, c1):
    alpha = alpha0

    while f(x + alpha * p) >
          f(x) + c1 * alpha * dot(grad(x), p):
        alpha = beta * alpha

    return alpha
~~~

Với hàm trơn và hướng giảm, bước đủ nhỏ thường thỏa Armijo. Trong triển khai cần đặt số lần thử tối đa, kiểm tra giá trị hàm hữu hạn và xử lý trường hợp không tìm được bước hợp lệ.

### 6.4. Điều kiện Wolfe

Điều kiện Wolfe kết hợp yêu cầu giảm Armijo với một điều kiện độ cong:

\[
\nabla f(x_k+\alpha p_k)^Tp_k
\geq c_2\nabla f(x_k)^Tp_k,
\]

trong đó:

\[
0<c_1<c_2<1.
\]

Điều kiện độ cong ngăn việc chọn một bước quá ngắn khi đạo hàm theo hướng vẫn còn âm rất lớn. Một dạng mạnh (strong Wolfe) dùng:

\[
|\nabla f(x_k+\alpha p_k)^Tp_k|
\leq c_2|\nabla f(x_k)^Tp_k|.
\]

Wolfe thường được dùng trong các phương pháp quasi-Newton và gradient liên hợp. Với hạ gradient cơ bản, Armijo thường đủ để xây dựng một line search đơn giản.

## 7. Lịch giảm bước

Khi không dùng line search ở mỗi vòng, ta có thể định nghĩa trước một lịch \(\alpha_k\).

### 7.1. Lịch nghịch đảo

Một lựa chọn là:

\[
\boxed{
\alpha_k=\frac{\alpha_0}{1+\lambda k}
}
\]

với \(\alpha_0>0\), \(\lambda>0\).

Bước giảm dần theo vòng lặp. Lịch này dễ tính và thường dùng trong tối ưu ngẫu nhiên.

### 7.2. Lịch lũy thừa

Một dạng tổng quát:

\[
\boxed{
\alpha_k=\frac{\alpha_0}{(k+1)^\gamma}
}
\]

với \(\gamma>0\). Giá trị \(\gamma\) quyết định tốc độ giảm. Nếu giảm quá nhanh, thuật toán có thể chưa tiến gần nghiệm đã mất khả năng cập nhật đáng kể.

### 7.3. Lịch theo giai đoạn

Có thể giữ bước cố định trong một số vòng, sau đó giảm theo hệ số:

\[
\alpha_k=\alpha_0\rho^j
\]

ở giai đoạn \(j\), với \(0<\rho<1\). Lịch theo giai đoạn thường được dùng khi cần giảm bước sau khi loss không còn cải thiện đủ.

### 7.4. Cosine decay và warm-up

Trong huấn luyện mô hình học sâu, có thể tăng dần learning rate ở giai đoạn warm-up rồi giảm theo lịch cosine. Các lịch này có thể hữu ích trong thực nghiệm lớn, nhưng không thay thế phân tích hội tụ của một bài toán cụ thể. Cần đánh giá trên dữ liệu và kiến trúc đang dùng.

## 8. Gradient ngẫu nhiên và bước học

Trong học máy, gradient toàn bộ dữ liệu có thể rất tốn kém. Stochastic gradient descent (SGD) dùng gradient ước lượng từ một mẫu hoặc mini-batch:

\[
g_k=\nabla f(x_k;\xi_k),
\]

và cập nhật:

\[
x_{k+1}=x_k-\alpha_k g_k.
\]

Nếu \(g_k\) là ước lượng không chệch của gradient thật, kỳ vọng có điều kiện thỏa:

\[
E[g_k\mid x_k]=\nabla f(x_k).
\]

Tuy nhiên, từng bước có thể không làm hàm mục tiêu giảm vì gradient ước lượng chứa nhiễu.

### 8.1. Bước cố định trong SGD

Bước cố định có thể giúp tiến nhanh đến vùng gần nghiệm và duy trì khả năng thích nghi khi dữ liệu thay đổi. Nhưng nhiễu gradient có thể khiến thuật toán dao động quanh nghiệm thay vì hội tụ chính xác đến một điểm.

### 8.2. Bước giảm dần

Trong một số bài toán lồi với giả định thích hợp về gradient và nhiễu, điều kiện kinh điển cho lịch bước là:

\[
\sum_{k=0}^{\infty}\alpha_k=\infty,
\qquad
\sum_{k=0}^{\infty}\alpha_k^2<\infty.
\]

Tổng bước không hữu hạn giúp thuật toán còn khả năng tiến đủ xa; tổng bình phương bước hữu hạn giúp kiểm soát ảnh hưởng tích lũy của nhiễu. Đây là điều kiện trong các định lý hội tụ nhất định, không phải bảo đảm độc lập với mọi mô hình và cách lấy mẫu.

Ví dụ:

\[
\alpha_k=\frac{\alpha_0}{k+1}
\]

thỏa hai điều kiện tổng trên.

## 9. Phương pháp bước thích nghi

Một số thuật toán điều chỉnh bước theo lịch sử gradient hoặc từng tọa độ.

- **Momentum:** kết hợp gradient hiện tại với vận tốc tích lũy từ các bước trước để làm mượt hướng cập nhật.
- **AdaGrad:** tích lũy bình phương gradient theo từng tọa độ và giảm bước hiệu dụng ở tọa độ thường xuyên có gradient lớn.
- **RMSProp:** dùng trung bình trượt của bình phương gradient để chuẩn hóa bước.
- **Adam:** kết hợp trung bình trượt của gradient và bình phương gradient, kèm hiệu chỉnh độ lệch ban đầu.

Các phương pháp này có thể cải thiện thực nghiệm trên dữ liệu có thang đo không đồng nhất hoặc gradient nhiễu. Tuy nhiên, không nên mặc định chúng luôn hội tụ nhanh hơn hoặc tốt hơn hạ gradient cơ bản. Cần chọn theo cấu trúc bài toán, ngân sách tính toán và tiêu chí đánh giá.

### 9.1. Chuẩn hóa biến

Nếu một biến có thang đo hàng triệu còn biến khác có thang đo phần nghìn, gradient có thể có độ lớn rất khác nhau theo từng tọa độ. Chuẩn hóa dữ liệu hoặc biến có thể làm hình học bài toán thuận lợi hơn cho bước gradient.

Ví dụ, thay biến \(x\) bằng biến không thứ nguyên \(z=x/s\), với \(s\) là thang tham chiếu phù hợp, có thể cân bằng độ lớn các tọa độ. Cần biến đổi lại nghiệm và diễn giải kết quả theo đơn vị ban đầu.

## 10. Tiêu chí dừng: khi nào nên kết thúc?

Thuật toán lặp cần một điều kiện dừng có thể kiểm tra được. Một tiêu chí tốt phải phù hợp với ý nghĩa bài toán và không đòi hỏi biết nghiệm chính xác nếu nghiệm đó chưa biết.

Không nên chỉ dựa vào một dấu hiệu duy nhất. Trong thực tế thường kết hợp tiêu chí tối ưu, tiêu chí tiến triển và giới hạn tài nguyên.

### 10.1. Chuẩn gradient nhỏ

Một điều kiện phổ biến:

\[
\boxed{
\|\nabla f(x_k)\|_2\leq\varepsilon_g.
}
\]

Gradient nhỏ cho biết không có hướng tăng hoặc giảm bậc nhất lớn theo chuẩn Euclid tại điểm hiện tại.

Có thể dùng tiêu chí tương đối:

\[
\|\nabla f(x_k)\|_2
\leq\varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}\max(1,\|\nabla f(x_0)\|_2).
\]

Cách này kết hợp ngưỡng tuyệt đối và tương đối, giảm phụ thuộc vào quy mô ban đầu của gradient.

Với hàm không lồi, gradient nhỏ chỉ cho biết gần điểm dừng bậc nhất; nó không bảo đảm cực tiểu toàn cục.

### 10.2. Thay đổi nghiệm nhỏ

Theo dõi:

\[
\boxed{
\|x_{k+1}-x_k\|_2\leq\varepsilon_x.
}
\]

Nếu các bước cập nhật rất nhỏ, nghiệm gần như không thay đổi. Tuy nhiên, điều này có thể xảy ra vì learning rate quá nhỏ, gradient bị triệt tiêu số hoặc thuật toán bị kẹt. Do đó, nên kết hợp với chuẩn gradient hoặc một tiêu chí khác.

### 10.3. Thay đổi hàm mục tiêu nhỏ

Theo dõi:

\[
|f(x_{k+1})-f(x_k)|\leq\varepsilon_f.
\]

Có thể chuẩn hóa tương đối:

\[
\frac{|f(x_{k+1})-f(x_k)|}
{\max(1,|f(x_k)|)}
\leq\varepsilon_{\mathrm{rel},f}.
\]

Một thay đổi nhỏ có thể cho thấy thuật toán đã chậm lại. Nhưng nó cũng có thể xuất hiện do bước quá nhỏ hoặc hàm rất phẳng trong vùng hiện tại, nên không đủ để khẳng định nghiệm tốt.

### 10.4. Phần dư hoặc vi phạm ràng buộc

Với bài toán có phương trình \(Ax=b\), phần dư:

\[
r=Ax-b
\]

có thể được dùng để đánh giá mức độ thỏa phương trình. Với bài toán có ràng buộc bất đẳng thức, ta có thể theo dõi mức vi phạm:

\[
v_i(x)=\max(0,g_i(x)).
\]

Tiêu chí dừng cần kiểm tra cả chất lượng mục tiêu và tính khả thi. Một điểm có hàm mục tiêu tốt nhưng vi phạm ràng buộc không phải nghiệm hợp lệ.

### 10.5. Giới hạn vòng lặp và thời gian

Đặt:

\[
k\geq k_{\max}
\]

hoặc vượt quá ngân sách thời gian là một điều kiện dừng vận hành cần thiết. Khi đạt giới hạn này mà tiêu chí hội tụ chưa thỏa, nên báo trạng thái “dừng do giới hạn”, không ghi nhận như đã hội tụ.

## 11. Tiêu chí dừng cho bài toán có ràng buộc

Với bài toán có ràng buộc, gradient có thể khác 0 tại nghiệm tối ưu vì không phải mọi hướng đều khả thi.

Ví dụ, tối thiểu hóa:

\[
f(x)=x
\]

với \(x\geq0\). Nghiệm tối ưu là \(x^\ast=0\), nhưng gradient \(f'(0)=1\ne0\). Hướng giảm theo trục số là âm, song hướng đó vi phạm ràng buộc.

Vì vậy, tiêu chí \(\|\nabla f(x)\|\) nhỏ không phù hợp một cách trực tiếp cho mọi bài toán có ràng buộc.

### 11.1. Gradient chiếu

Với miền khả thi đóng, lồi \(\mathcal C\), một cập nhật gradient chiếu có dạng:

\[
\boxed{
x_{k+1}
=\Pi_{\mathcal C}(x_k-\alpha\nabla f(x_k)),
}
\]

trong đó \(\Pi_{\mathcal C}\) là phép chiếu Euclid lên miền khả thi.

Một đại lượng dừng thường dùng là gradient mapping:

\[
\boxed{
G_\alpha(x)
=\frac1\alpha
\left(x-\Pi_{\mathcal C}(x-\alpha\nabla f(x))\right).
}
\]

Nếu \(G_\alpha(x)=0\), điểm \(x\) thỏa điều kiện tối ưu bậc nhất cho bài toán lồi khả vi trên miền lồi trong các giả định tương ứng. Với bài toán không lồi, đây là một điều kiện dừng chiếu bậc nhất, không bảo đảm tối ưu toàn cục.

## 12. Tốc độ hội tụ và ý nghĩa của tiêu chí dừng

Tiêu chí dừng cho biết khi nào thuật toán kết thúc trong thực thi; phân tích hội tụ cho biết sai số giảm ra sao khi số vòng lặp tăng.

### 12.1. Hàm lồi và gradient Lipschitz

Với hàm lồi có gradient \(L\)-Lipschitz và bước thích hợp, hạ gradient có thể đạt tốc độ giảm sai số hàm mục tiêu ở cấp:

\[
f(x_k)-f(x^\ast)=O(1/k)
\]

cho một lựa chọn khởi tạo và điều kiện chuẩn. Đây là tốc độ hội tụ theo bậc, không phải công thức chính xác cho mọi bài toán.

### 12.2. Hàm lồi mạnh

Nếu hàm còn \(\mu\)-lồi mạnh, nghiệm cực tiểu là duy nhất và hạ gradient với bước phù hợp có thể hội tụ tuyến tính:

\[
f(x_k)-f(x^\ast)\leq C\rho^k,
\qquad 0<\rho<1,
\]

với hằng số và hệ số phụ thuộc \(L,\mu\), bước và chuẩn đang dùng.

Lồi mạnh tạo ra độ cong tối thiểu theo mọi hướng, giúp tránh các vùng phẳng kéo dài.

### 12.3. Hàm không lồi

Với hàm không lồi, mục tiêu thực tế thường là tìm điểm dừng bậc nhất hoặc một điểm thỏa tiêu chí tối ưu gần đúng. Nếu hàm bị chặn dưới và điều kiện trơn phù hợp, phân tích giảm có thể bảo đảm tổng bình phương chuẩn gradient hữu hạn; từ đó chuẩn gradient nhỏ ở ít nhất một vòng lặp trong một số lượng bước tăng theo ngân sách.

Không thể kết luận nghiệm là cực tiểu toàn cục chỉ từ việc thuật toán dừng hoặc gradient nhỏ.

## 13. Ví dụ backtracking với điều kiện Armijo

Xét:

\[
f(x)=\frac12x^2,\qquad x_0=2.
\]

Gradient tại điểm đầu:

\[
f'(2)=2.
\]

Chọn hướng giảm \(p=-2\), bước thử \(\alpha_0=2\), hệ số co \(\beta=0.5\), và \(c_1=0.1\).

Điều kiện Armijo:

\[
f(2+2p)\leq f(2)+0.1(2)(2p).
\]

Vế trái:

\[
f(-2)=2.
\]

Vế phải:

\[
f(2)+0.2(-4)=2-0.8=1.2.
\]

Vì \(2\leq1.2\) sai, bước \(\alpha=2\) bị từ chối.

Giảm bước còn \(\alpha=1\):

\[
f(2+1(-2))=f(0)=0.
\]

Vế phải:

\[
2+0.1(1)(-4)=1.6.
\]

Vì \(0\leq1.6\), bước được chấp nhận. Cập nhật:

\[
x_1=0.
\]

Ví dụ cho thấy line search kiểm tra mức giảm thực tế thay vì mặc định bước thử ban đầu luôn phù hợp.

## 14. Cài đặt một vòng lặp hạ gradient

### 14.1. Mã giả với bước cố định và nhiều tiêu chí dừng

~~~text
gradient_descent(f, grad, x, alpha,
                 grad_tol, step_tol, max_iter):
    for k = 0 to max_iter - 1:
        g = grad(x)

        if norm(g) <= grad_tol:
            return x, "converged_by_gradient", k

        x_new = x - alpha * g
        step_norm = norm(x_new - x)

        if step_norm <= step_tol:
            return x_new, "small_step", k + 1

        x = x_new

    return x, "max_iterations", max_iter
~~~

Mã giả minh họa cấu trúc. Trong ứng dụng thực tế nên bổ sung kiểm tra giá trị hàm, thay đổi mục tiêu, số hữu hạn, ràng buộc và điều kiện dừng phù hợp với mô hình.

### 14.2. Ví dụ Python

~~~python
import math

def f(x):
    return 0.5 * (x - 3.0) ** 2

def grad(x):
    return x - 3.0

def gradient_descent(
    x0,
    alpha=0.5,
    grad_tol=1e-8,
    step_tol=1e-12,
    max_iter=1000,
):
    x = float(x0)

    for k in range(max_iter):
        g = grad(x)

        if not math.isfinite(g) or not math.isfinite(f(x)):
            return x, "non_finite", k

        if abs(g) <= grad_tol:
            return x, "converged_by_gradient", k

        x_new = x - alpha * g
        step = abs(x_new - x)

        if not math.isfinite(x_new):
            return x, "non_finite", k

        if step <= step_tol:
            return x_new, "small_step", k + 1

        x = x_new

    return x, "max_iterations", max_iter


solution, status, iterations = gradient_descent(x0=0.0)
print(solution, f(solution), status, iterations)
~~~

Với ví dụ này, \(L=1\), nên bước \(\alpha=0.5\) nằm trong vùng giảm được bảo đảm. Thuật toán tiến về \(x^\ast=3\).

### 14.3. Những kiểm tra nên có trong triển khai

- Kiểm tra gradient và hàm mục tiêu không phải NaN hoặc vô cực.
- Ghi nhận giá trị hàm và chuẩn gradient theo vòng lặp để quan sát tiến triển.
- Phân biệt dừng do hội tụ với dừng do hết thời gian hoặc số vòng lặp.
- Kiểm tra ràng buộc sau mỗi cập nhật nếu bài toán có miền khả thi.
- Dùng dung sai phù hợp với đơn vị và độ chính xác dữ liệu.
- Không dùng một tiêu chí dừng duy nhất cho mọi loại mô hình.

## 15. Chẩn đoán khi hạ gradient không tiến triển

### 15.1. Hàm mục tiêu tăng hoặc dao động mạnh

Nguyên nhân thường gặp là bước quá lớn, gradient sai hoặc thang đo biến không phù hợp.

Cách xử lý:

- Giảm bước hoặc dùng backtracking.
- Kiểm tra dấu trong quy tắc cập nhật.
- Kiểm tra gradient bằng sai phân hữu hạn trên ví dụ nhỏ.
- Chuẩn hóa biến hoặc dùng phương pháp bước thích nghi phù hợp.

### 15.2. Tiến độ rất chậm

Có thể bước quá nhỏ, hàm có số điều kiện lớn, hoặc gradient rất nhỏ trong vùng hiện tại.

Cách xử lý:

- Ước lượng độ cong hoặc hằng số Lipschitz.
- Dùng line search để tránh bước quá bảo thủ.
- Chuẩn hóa dữ liệu hoặc tiền điều kiện.
- Cân nhắc momentum, quasi-Newton hoặc Newton khi chi phí và giả định cho phép.

### 15.3. Bước nhỏ nhưng gradient còn lớn

Đây có thể là dấu hiệu learning rate quá nhỏ, bước bị giới hạn bởi ràng buộc hoặc phép tính bị làm tròn. Không nên kết luận đã hội tụ chỉ vì \(\|x_{k+1}-x_k\|\) nhỏ.

### 15.4. Gradient nhỏ nhưng chất lượng nghiệm chưa đạt

Hàm có thể có điểm yên ngựa, cực tiểu địa phương không mong muốn hoặc vùng rất phẳng. Cần xem giá trị mục tiêu, cấu trúc lồi, nhiều điểm khởi tạo và yêu cầu ứng dụng.

### 15.5. Với gradient mini-batch

Gradient ngẫu nhiên có nhiễu. Chuẩn gradient của một mini-batch riêng lẻ có thể không giảm đều. Có thể theo dõi trung bình trượt, đánh giá trên một tập cố định hoặc dùng tiêu chí dựa trên nhiều batch.

## 16. Quy trình chọn bước và tiêu chí dừng

Một quy trình thực hành có thể gồm:

1. **Kiểm tra mô hình.** Xác định hàm mục tiêu, miền biến, ràng buộc và khả năng khả vi.
2. **Kiểm tra gradient.** Xác nhận công thức gradient bằng đạo hàm giải tích, tự động hoặc sai phân hữu hạn trên ví dụ nhỏ.
3. **Đánh giá thang đo.** Chuẩn hóa biến và dữ liệu nếu các tọa độ có đơn vị hoặc quy mô quá khác nhau.
4. **Ước lượng độ cong.** Nếu biết hoặc ước lượng được hằng số Lipschitz \(L\), thử bước không vượt quá \(1/L\) như lựa chọn bảo thủ.
5. **Chọn cách lấy bước.** Dùng bước cố định cho bài toán ổn định; Armijo/backtracking khi cần thích nghi; lịch giảm hoặc SGD khi gradient nhiễu.
6. **Chọn tiêu chí dừng.** Kết hợp chuẩn gradient, thay đổi mục tiêu, độ dịch chuyển và giới hạn tài nguyên.
7. **Chạy và ghi log.** Theo dõi loss, gradient, bước và mức vi phạm ràng buộc.
8. **Chẩn đoán nếu không tiến triển.** Kiểm tra bước, gradient, điều kiện số, thang đo và tính lồi.
9. **Xác minh kết quả.** Kiểm tra tính khả thi, chất lượng mục tiêu và điều kiện tối ưu thích hợp.
10. **Báo cáo trạng thái.** Nêu rõ dừng do hội tụ, do ngưỡng thực dụng hay do giới hạn tính toán.

## 17. Những lỗi thường gặp

**Nhầm hướng cập nhật với độ dài bước.** Gradient xác định hướng; learning rate xác định khoảng dịch chuyển.

**Chọn learning rate càng lớn càng tốt.** Bước lớn có thể vượt qua vùng giảm, gây dao động hoặc phân kỳ.

**Dùng điều kiện \(0<\alpha<2/L\) như một bảo đảm phổ quát.** Điều kiện này dựa trên giả định gradient \(L\)-Lipschitz và bổ đề giảm; nó không tự bảo đảm tối ưu toàn cục cho hàm không lồi.

**Không phân biệt line search chính xác và không chính xác.** Tìm cực tiểu chính xác theo một đường có thể tốn kém; Armijo/Wolfe chỉ cần các điều kiện chấp nhận phù hợp.

**Dùng Armijo với hướng không phải hướng giảm.** Cần \(\nabla f(x)^Tp<0\); nếu không, vế phải không mô tả một mức giảm dự kiến.

**Giảm learning rate quá nhanh.** Thuật toán có thể mất khả năng tiến đáng kể trước khi đạt chất lượng mong muốn.

**Dừng chỉ vì thay đổi nghiệm nhỏ.** Bước nhỏ có thể do learning rate nhỏ hoặc kẹt số học, trong khi gradient vẫn lớn.

**Dừng chỉ vì thay đổi hàm nhỏ.** Hàm có thể phẳng hoặc bước cập nhật quá nhỏ; cần kết hợp với tiêu chí khác.

**Coi gradient nhỏ là chứng minh cực tiểu toàn cục.** Với hàm không lồi, gradient nhỏ chỉ là điều kiện dừng bậc nhất.

**Dùng chuẩn gradient thông thường cho bài toán có ràng buộc.** Tại nghiệm biên, gradient có thể khác 0; cần kiểm tra điều kiện KKT hoặc gradient mapping.

**Bỏ qua nhiễu của SGD.** Một batch riêng lẻ có thể làm loss tăng dù tiến trình trung bình vẫn tốt.

**Không ghi trạng thái dừng.** Hết số vòng lặp không đồng nghĩa hội tụ. Cần báo rõ nguyên nhân dừng.

**Không kiểm tra giá trị không hữu hạn.** Bước quá lớn có thể tạo NaN hoặc vô cực; thuật toán nên phát hiện và xử lý.

## 18. Bài tập tự kiểm tra

**Bài 1 — Một bước hạ gradient.** Cho \(f(x)=\frac12(x-4)^2\), \(x_0=0\), \(\alpha=0.25\). Tính gradient và \(x_1\).

**Bài 2 — Điều kiện giảm.** Nếu gradient của \(f\) là \(L\)-Lipschitz, viết điều kiện đủ theo bổ đề giảm để một bước hạ gradient làm hàm giảm khi gradient khác 0.

**Bài 3 — Chọn bước cho hàm bậc hai.** Với \(f(x)=\frac12x^2\), xác định khoảng \(\alpha\) để hạ gradient hội tụ về 0.

**Bài 4 — Số điều kiện.** Một Hessian xác định dương có trị riêng nhỏ nhất \(\mu=2\), lớn nhất \(L=10\). Tính số điều kiện phổ và bước cố định \(\alpha^\ast=2/(L+\mu)\).

**Bài 5 — Armijo.** Cho \(f(x)=\frac12x^2\), \(x=2\), \(p=-2\), \(c_1=0.1\). Kiểm tra bước \(\alpha=2\) có thỏa Armijo không.

**Bài 6 — Backtracking.** Với dữ liệu bài 5, thử \(\alpha=1\). Bước có được chấp nhận theo Armijo không?

**Bài 7 — Lịch giảm bước.** Cho \(\alpha_k=0.2/(k+1)\). Tính \(\alpha_0,\alpha_1,\alpha_4\).

**Bài 8 — SGD.** Nêu hai điều kiện tổng kinh điển của lịch bước trong một số định lý hội tụ SGD và giải thích vai trò trực giác của từng điều kiện.

**Bài 9 — Tiêu chí dừng.** Chuẩn gradient hiện tại là \(0.0008\), ngưỡng \(\varepsilon_g=0.001\). Tiêu chí gradient đã đạt chưa? Điều đó có chứng minh nghiệm tối ưu toàn cục không?

**Bài 10 — Bước nhỏ.** Một thuật toán có \(\|x_{k+1}-x_k\|=10^{-10}\) nhưng \(\|\nabla f(x_k)\|=5\). Có nên kết luận hội tụ không? Giải thích.

**Bài 11 — Ràng buộc.** Tối thiểu hóa \(f(x)=x\) với \(x\geq0\). Nghiệm tối ưu là \(x=0\), nhưng gradient bằng 1. Vì sao tiêu chí gradient bằng 0 không phù hợp trực tiếp?

**Bài 12 — Trạng thái dừng.** Một thuật toán dừng sau 500 vòng vì chạm giới hạn số vòng lặp, trong khi chuẩn gradient vẫn lớn hơn ngưỡng. Nên báo trạng thái nào và cần làm gì tiếp theo?

**Đáp án gợi ý:**

1. \(f'(x)=x-4\), nên \(g_0=-4\). \(x_1=0-0.25(-4)=1\).
2. \(0<\alpha<2/L\) là điều kiện đủ để giảm theo bổ đề; lựa chọn bảo thủ \(\alpha\leq1/L\) cho mức giảm ít nhất \(\alpha\|\nabla f(x)\|^2/2\).
3. \(0<\alpha<2\), vì \(x_{k+1}=(1-\alpha)x_k\).
4. \(\kappa=L/\mu=10/2=5\); \(\alpha^\ast=2/(10+2)=1/6\).
5. \(f(2-2\alpha)=f(-2)=2\). Vế phải \(f(2)+c_1\alpha f'(2)p=2+0.1(2)(-4)=1.2\). \(2\leq1.2\) sai, nên từ chối.
6. \(f(0)=0\). Vế phải \(2+0.1(1)(-4)=1.6\). \(0\leq1.6\) đúng, nên chấp nhận.
7. \(\alpha_0=0.2\), \(\alpha_1=0.1\), \(\alpha_4=0.04\).
8. \(\sum_k\alpha_k=\infty\) để tổng bước không bị hữu hạn quá sớm; \(\sum_k\alpha_k^2<\infty\) để kiểm soát ảnh hưởng tích lũy của nhiễu trong các giả định định lý tương ứng.
9. Có, vì \(0.0008\leq0.001\). Không; với hàm không lồi, gradient nhỏ chỉ biểu thị gần điểm dừng bậc nhất.
10. Chưa. Bước nhỏ có thể do learning rate quá thấp hoặc thuật toán bị kẹt; gradient vẫn lớn nên cần kiểm tra cách chọn bước, ràng buộc và số học.
11. Hướng giảm theo trục số là âm nhưng không khả thi. Nghiệm biên thỏa điều kiện tối ưu có ràng buộc; dùng điều kiện KKT hoặc gradient mapping.
12. Báo dừng do giới hạn số vòng lặp, không báo hội tụ. Kiểm tra learning rate, gradient, điều kiện số và tăng ngân sách nếu phù hợp.

## 19. Kết luận học tập

Hạ gradient cập nhật:

\[
x_{k+1}=x_k-\alpha_k\nabla f(x_k).
\]

Gradient xác định hướng giảm cục bộ; \(\alpha_k\) quyết định độ dài bước. Với gradient \(L\)-Lipschitz, bổ đề giảm cho điều kiện đủ \(0<\alpha_k<2/L\), còn \(\alpha_k\leq1/L\) là lựa chọn bảo thủ thường tiện cho phân tích.

Bước có thể được chọn cố định, bằng line search như Armijo/Wolfe, theo lịch giảm dần hoặc bằng phương pháp thích nghi. SGD cần cân bằng tiến độ với nhiễu gradient; bài toán có ràng buộc cần tiêu chí dừng phù hợp như gradient mapping.

Một tiêu chí dừng thực dụng thường kết hợp chuẩn gradient, thay đổi nghiệm, thay đổi hàm mục tiêu và giới hạn tài nguyên. Cần phân biệt dừng do hội tụ với dừng do hết vòng lặp, và phân biệt điểm dừng bậc nhất với nghiệm tối ưu toàn cục. Khi lựa chọn bước, hãy dựa trên độ cong, thang đo, tính trơn và cấu trúc của mô hình; khi kết thúc, hãy kiểm tra tính khả thi và báo rõ điều kiện đã đạt.
