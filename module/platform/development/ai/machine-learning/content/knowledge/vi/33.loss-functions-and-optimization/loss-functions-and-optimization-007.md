# Newton method, quasi-Newton và đánh đổi chi phí tính toán

## 1. Bài toán tối ưu trong học máy

Trong học máy, huấn luyện mô hình thường được biểu diễn thành bài toán tìm tham số làm nhỏ nhất một hàm mục tiêu. Với tập dữ liệu gồm \(n\) mẫu và vector tham số \(\theta\in\mathbb{R}^d\), một dạng phổ biến là:

\[
F(\theta)=\frac{1}{n}\sum_{i=1}^{n}\ell(f_\theta(x_i),y_i)+\lambda R(\theta),
\]

trong đó \(\ell\) là hàm mất mát, \(R\) là thành phần điều chuẩn và \(\lambda\) điều khiển mức điều chuẩn. Mục tiêu là tìm:

\[
\theta^*=\arg\min_{\theta}F(\theta).
\]

Các phương pháp tối ưu bậc nhất như gradient descent chỉ dùng gradient để xác định hướng cập nhật. **Newton method** dùng thêm Hessian để mô tả độ cong của hàm mục tiêu. **Quasi-Newton** ước lượng thông tin độ cong từ các lần cập nhật và thay đổi gradient, nhờ đó tránh phải tính Hessian chính xác ở mỗi vòng lặp.

Hai nhóm phương pháp này có thể giảm số vòng lặp cần thiết, nhưng thường đòi hỏi nhiều phép tính và bộ nhớ hơn gradient descent. Vì vậy, lựa chọn thuật toán phải xét đồng thời tốc độ hội tụ, chi phí mỗi vòng lặp, kích thước mô hình và cấu trúc dữ liệu.

Sau bài học, bạn có thể:

- Giải thích vai trò của gradient và Hessian trong tối ưu hóa.
- Suy ra bước cập nhật Newton từ xấp xỉ Taylor bậc hai.
- Nhận biết khi nào bước Newton không phải hướng giảm và cách xử lý.
- Giải thích điều kiện secant và cập nhật BFGS.
- Phân biệt BFGS, L-BFGS và Newton-CG.
- Ước lượng chi phí thời gian và bộ nhớ theo số mẫu \(n\) và số tham số \(d\).
- Chọn phương pháp phù hợp với bài toán học máy và giải thích đánh đổi.

## 2. Gradient và Hessian

Với hàm mục tiêu khả vi \(F(\theta)\), gradient là vector đạo hàm riêng:

\[
g(\theta)=\nabla F(\theta)
=\begin{bmatrix}
\frac{\partial F}{\partial\theta_1}\\
\vdots\\
\frac{\partial F}{\partial\theta_d}
\end{bmatrix}.
\]

Gradient cho biết hướng tăng nhanh nhất tại điểm hiện tại. Vì ta đang cực tiểu hóa, hướng \(-g(\theta)\) là hướng giảm cục bộ nhanh nhất theo chuẩn Euclid.

Hessian là ma trận đạo hàm bậc hai:

\[
H(\theta)=\nabla^2F(\theta),\qquad
H_{ij}(\theta)=\frac{\partial^2F}{\partial\theta_i\partial\theta_j}.
\]

Hessian mô tả độ cong của hàm theo từng hướng và mối liên hệ giữa các tham số. Nếu Hessian xác định dương tại một điểm, hàm có độ cong dương theo mọi hướng tại điểm đó. Nếu Hessian có cả trị riêng dương và âm, điểm đó có thể là điểm yên ngựa.

Trong trường hợp hàm đủ trơn, Hessian đối xứng. Việc lưu hoặc phân tích toàn bộ Hessian cần khoảng \(d^2\) phần tử, nên trở nên tốn kém khi số tham số rất lớn.

## 3. Suy ra Newton method từ xấp xỉ Taylor

### 3.1. Mô hình bậc hai cục bộ

Tại tham số hiện tại \(\theta_k\), xét một bước dịch chuyển \(p\). Xấp xỉ Taylor bậc hai của hàm mục tiêu là:

\[
F(\theta_k+p)\approx F(\theta_k)
+g_k^Tp+\frac{1}{2}p^TH_kp,
\]

với \(g_k=\nabla F(\theta_k)\) và \(H_k=\nabla^2F(\theta_k)\).

Newton method chọn \(p\) làm cực tiểu mô hình bậc hai này. Lấy đạo hàm theo \(p\) và cho bằng vector không:

\[
g_k+H_kp=0.
\]

Nếu \(H_k\) khả nghịch, ta có hệ tuyến tính:

\[
H_kp_k=-g_k.
\]

Đây là cách viết thực tế nên dùng khi triển khai. Về mặt toán học có thể viết \(p_k=-H_k^{-1}g_k\), nhưng trong mã nguồn không nên tính ma trận nghịch đảo tường minh. Hãy giải hệ tuyến tính bằng phân rã phù hợp, chẳng hạn Cholesky khi ma trận xác định dương.

### 3.2. Quy tắc cập nhật

Newton method với bước đầy đủ cập nhật:

\[
\theta_{k+1}=\theta_k+p_k.
\]

Trong thực tế, để kiểm soát độ dài bước, thường dùng hệ số bước \(\alpha_k\):

\[
\theta_{k+1}=\theta_k+\alpha_kp_k,
\qquad 0<\alpha_k\leq 1.
\]

Nếu hàm mục tiêu gần tối ưu và các giả định hội tụ phù hợp được thỏa mãn, bước đầy đủ \(\alpha_k=1\) thường hoạt động tốt. Xa vùng tối ưu, cần line search hoặc trust region để tránh bước quá lớn.

### 3.3. Trường hợp một chiều

Với hàm một biến \(F(x)\), công thức Newton trở thành:

\[
x_{k+1}=x_k-\frac{F'(x_k)}{F''(x_k)}.
\]

Ví dụ, xét \(F(x)=\frac{1}{2}(x-3)^2\). Khi đó \(F'(x)=x-3\), \(F''(x)=1\), nên:

\[
x_{k+1}=x_k-(x_k-3)=3.
\]

Từ bất kỳ điểm bắt đầu nào, một bước Newton đưa ta tới nghiệm chính xác vì hàm là bậc hai và xấp xỉ Taylor bậc hai trùng với hàm.

## 4. Vì sao thông tin độ cong có ích?

Gradient descent cập nhật:

\[
\theta_{k+1}=\theta_k-\alpha g_k.
\]

Một tốc độ học duy nhất \(\alpha\) được áp dụng cho mọi hướng. Nếu hàm có độ cong rất khác nhau theo các hướng, tốc độ học phải đủ nhỏ để không vượt qua vùng có độ cong lớn; kết quả là tiến triển theo hướng có độ cong nhỏ có thể rất chậm.

Newton method điều chỉnh bước theo Hessian. Trong trường hợp Hessian xác định dương, các hướng có độ cong lớn thường nhận bước nhỏ hơn, còn các hướng có độ cong nhỏ có thể nhận bước lớn hơn. Điều này giúp xử lý các đường đồng mức kéo dài và hiện tượng zigzag mà gradient descent có thể gặp.

Tuy nhiên, thông tin độ cong chỉ hữu ích nếu Hessian được tính và giải hệ đủ ổn định. Một Hessian gần suy biến hoặc không xác định dương có thể khiến bước Newton rất lớn, không xác định hoặc không phải hướng giảm.

## 5. Các vấn đề khi dùng Newton method

### 5.1. Hessian suy biến hoặc gần suy biến

Nếu Hessian không khả nghịch, hệ \(H_kp_k=-g_k\) có thể không có nghiệm duy nhất. Nếu Hessian gần suy biến, sai số số học trong phép giải hệ có thể bị khuếch đại và tạo ra bước cập nhật rất lớn.

Nguyên nhân thường gặp gồm:

- Các đặc trưng trùng lặp hoặc gần phụ thuộc tuyến tính.
- Tham số dư thừa khiến hàm mục tiêu không có độ cong theo một số hướng.
- Điểm hiện tại nằm trong vùng phẳng hoặc gần điểm yên ngựa.
- Dữ liệu quá ít so với số tham số và không có điều chuẩn phù hợp.

Có thể xử lý bằng điều chuẩn, loại bỏ tham số dư thừa, cải thiện điều kiện số của dữ liệu hoặc dùng phương pháp giải hệ có khả năng xử lý ma trận suy biến. Thêm một lượng nhỏ vào đường chéo Hessian cũng có thể giúp ổn định, nhưng cần xem đây là thay đổi mô hình bước cập nhật và đánh giá ảnh hưởng của nó.

### 5.2. Hessian không xác định dương

Trong bài toán cực tiểu hóa, nếu \(H_k\) không xác định dương thì nghiệm của hệ Newton không nhất thiết là hướng giảm. Khi đó có thể xảy ra:

\[
g_k^Tp_k\geq 0,
\]

trong khi một hướng giảm cần có \(g_k^Tp_k<0\) nếu gradient khác không.

Một cách xử lý là dùng Hessian đã hiệu chỉnh:

\[
(H_k+\mu I)p_k=-g_k,
\]

với \(\mu\) đủ lớn để ma trận trở nên xác định dương. Có thể tăng \(\mu\) khi bước không đạt yêu cầu và giảm dần khi mô hình bậc hai đáng tin cậy hơn. Cách tiếp cận này có liên hệ với damping và phương pháp Levenberg-Marquardt.

Không nên nhầm \(\mu\) ở đây với hệ số điều chuẩn \(\lambda\) trong hàm mất mát. \(\lambda\) thay đổi hàm mục tiêu mà mô hình học; \(\mu\) điều chỉnh hệ tuyến tính dùng để tạo bước cập nhật tại vòng lặp hiện tại.

### 5.3. Bước cập nhật quá lớn

Ngay cả khi Hessian xác định dương, xấp xỉ Taylor bậc hai chỉ mô tả tốt hành vi cục bộ quanh \(\theta_k\). Bước Newton đầy đủ có thể đi quá xa khỏi vùng mà xấp xỉ còn chính xác.

Hai cách phổ biến để kiểm soát bước là:

- **Line search:** xác định hướng \(p_k\), sau đó tìm \(\alpha_k\) sao cho hàm mục tiêu giảm đủ mức.
- **Trust region:** chỉ tối ưu mô hình bậc hai trong một vùng bán kính giới hạn quanh điểm hiện tại; điều chỉnh bán kính theo mức độ mô hình dự đoán đúng mức giảm thực tế.

Với line search, điều kiện Armijo thường được dùng:

\[
F(\theta_k+\alpha p_k)
\leq F(\theta_k)+c_1\alpha g_k^Tp_k,
\]

trong đó \(0<c_1<1\). Điều kiện này yêu cầu mức giảm thực tế đạt một phần mức giảm dự kiến theo đạo hàm theo hướng.

### 5.4. Hội tụ cục bộ

Newton method có thể hội tụ bậc hai khi bắt đầu đủ gần nghiệm tối ưu, Hessian tại nghiệm khả nghịch và các điều kiện trơn thích hợp được thỏa mãn. Nói trực quan, khi sai số đã nhỏ, số chữ số chính xác có thể tăng rất nhanh qua mỗi vòng lặp.

Đây là tính chất cục bộ, không phải bảo đảm rằng mọi điểm khởi tạo đều hội tụ. Với hàm không lồi, Newton method có thể đi về điểm yên ngựa hoặc cực tiểu không mong muốn. Với bài toán lồi nhưng điều kiện số kém, các bước vẫn có thể cần damping hoặc line search.

## 6. Damped Newton, line search và trust region

### 6.1. Damped Newton

Damped Newton kết hợp hướng Newton với một hệ số bước nhỏ hơn hoặc bằng 1:

\[
\theta_{k+1}=\theta_k+\alpha_kp_k.
\]

Một chiến lược đơn giản là bắt đầu với \(\alpha=1\), kiểm tra điều kiện giảm, rồi giảm dần \(\alpha\) cho đến khi đạt điều kiện. Damped Newton hữu ích khi điểm hiện tại còn xa nghiệm và mô hình bậc hai chưa dự đoán chính xác toàn cục.

### 6.2. Line search

Line search chọn độ dài bước dọc theo hướng đã xác định. Ngoài Armijo, điều kiện Wolfe còn kiểm soát đạo hàm dọc theo hướng sau cập nhật. Điều kiện Wolfe thường hữu ích với BFGS vì giúp đảm bảo điều kiện độ cong cần thiết cho cập nhật ma trận xấp xỉ.

Line search có thể cần nhiều lần đánh giá hàm mục tiêu và gradient. Nếu mỗi lần đánh giá đều tốn kém, chi phí tìm bước có thể đáng kể. Vì vậy cần cân đối giữa chất lượng bước và số lần đánh giá.

### 6.3. Trust region

Trust region giải một bài toán con có ràng buộc độ dài bước:

\[
\min_p\quad g_k^Tp+\frac{1}{2}p^TH_kp
\quad\text{với}\quad \|p\|\leq\Delta_k.
\]

\(\Delta_k\) là bán kính vùng tin cậy. Sau khi thử bước, thuật toán so sánh mức giảm thực tế với mức giảm mà mô hình bậc hai dự đoán. Nếu dự đoán tốt, bán kính có thể tăng; nếu dự đoán kém, bán kính giảm và bước có thể bị từ chối.

Trust region có thể xử lý tốt hơn trường hợp Hessian không xác định dương, nhưng việc giải bài toán con cũng có chi phí. Các phương pháp thực tế thường dùng nghiệm xấp xỉ của bài toán con thay vì giải chính xác.

## 7. Quasi-Newton: xấp xỉ độ cong từ dữ liệu các bước

### 7.1. Ý tưởng

Newton method cần Hessian thật \(H_k\). Quasi-Newton thay Hessian hoặc nghịch đảo Hessian bằng một ma trận xấp xỉ được cập nhật qua các vòng lặp.

Đặt:

\[
s_k=\theta_{k+1}-\theta_k,
\qquad
y_k=g_{k+1}-g_k.
\]

Vector \(s_k\) ghi lại thay đổi tham số, còn \(y_k\) ghi lại thay đổi gradient. Nếu gradient gần tuyến tính trên đoạn cập nhật, ta kỳ vọng:

\[
y_k\approx H_{k+1}s_k.
\]

Điều này dẫn tới **điều kiện secant** cho ma trận xấp xỉ Hessian \(B_{k+1}\):

\[
B_{k+1}s_k=y_k.
\]

Nếu lưu xấp xỉ nghịch đảo Hessian \(G_k\), điều kiện tương ứng là:

\[
G_{k+1}y_k=s_k.
\]

Có nhiều cách cập nhật thỏa điều kiện secant. BFGS là một trong những lựa chọn phổ biến vì có tính chất tốt trong bài toán lồi trơn khi điều kiện độ cong được thỏa mãn.

### 7.2. BFGS

BFGS cập nhật xấp xỉ nghịch đảo Hessian bằng công thức:

\[
\rho_k=\frac{1}{y_k^Ts_k},
\]

\[
G_{k+1}=
(I-\rho_ks_ky_k^T)G_k(I-\rho_ky_ks_k^T)
+\rho_ks_ks_k^T.
\]

Ma trận \(G_k\) được dùng để tạo hướng cập nhật:

\[
p_k=-G_kg_k.
\]

Thay vì tính Hessian chính xác, BFGS dùng các cặp \((s_k,y_k)\) để cải thiện xấp xỉ. Khởi tạo thường dùng \(G_0=I\) hoặc một bội số dương của ma trận đơn vị.

Nếu \(G_k\) xác định dương và \(y_k^Ts_k>0\), cập nhật BFGS duy trì tính xác định dương. Điều kiện \(y_k^Ts_k>0\) thường được hỗ trợ bằng line search thỏa điều kiện Wolfe. Nếu điều kiện độ cong không được đáp ứng do nhiễu hoặc sai số số học, cần bỏ qua, điều chỉnh hoặc làm trơn cặp cập nhật theo quy tắc của thuật toán đang dùng.

### 7.3. L-BFGS

BFGS dạng đầy đủ lưu ma trận \(G_k\) kích thước \(d\times d\), nên bộ nhớ tăng theo \(O(d^2)\). Với mô hình có hàng triệu tham số, chi phí này có thể không khả thi.

Limited-memory BFGS (L-BFGS) chỉ giữ lại một số nhỏ \(m\) cặp gần nhất:

\[
(s_{k-m},y_{k-m}),\ldots,(s_{k-1},y_{k-1}).
\]

Thuật toán dùng các cặp này trong quy trình two-loop recursion để tính gần đúng tích \(G_kg_k\), không cần lưu ma trận nghịch đảo Hessian đầy đủ. Bộ nhớ cho lịch sử xấp xỉ \(O(md)\), với \(m\) nhỏ hơn nhiều so với \(d\).

L-BFGS thường phù hợp với bài toán có số tham số lớn nhưng gradient đầy đủ vẫn có thể tính được. Nó tiết kiệm bộ nhớ hơn BFGS đầy đủ, song vẫn cần lưu các vector lịch sử và thường dùng line search.

### 7.4. BFGS và L-BFGS khác nhau ở đâu?

| Tiêu chí | BFGS đầy đủ | L-BFGS |
| --- | --- | --- |
| Thông tin độ cong | Lưu ma trận xấp xỉ đầy đủ | Lưu một số cặp cập nhật gần nhất |
| Bộ nhớ phụ | \(O(d^2)\) | \(O(md)\) |
| Tính hướng cập nhật | Nhân ma trận xấp xỉ với gradient | Two-loop recursion từ các cặp lịch sử |
| Bài toán phù hợp | Số tham số nhỏ đến vừa | Số tham số lớn, hạn chế bộ nhớ |
| Khả năng lưu thông tin lịch sử | Có trong ma trận cập nhật | Giới hạn ở \(m\) cặp gần nhất |

## 8. Newton-CG và Hessian-vector product

Có một lựa chọn trung gian giữa Newton chính xác và quasi-Newton: giữ thông tin Hessian nhưng không tạo toàn bộ ma trận. Newton-CG giải gần đúng hệ:

\[
H_kp_k=-g_k
\]

bằng phương pháp gradient liên hợp (Conjugate Gradient, CG). CG chỉ cần phép nhân Hessian với một vector, gọi là Hessian-vector product (HVP):

\[
v\mapsto H_kv.
\]

Với hàm mục tiêu khả vi bậc hai, HVP có thể được tính bằng kỹ thuật vi phân tự động mà không cần lưu ma trận Hessian đầy đủ. Một số triển khai dùng finite differences, nhưng cần chú ý sai số xấp xỉ và độ ổn định.

Newton-CG có thể dừng sớm sau một số vòng CG, tạo ra bước Newton không chính xác nhưng rẻ hơn. Đây là lý do phương pháp còn được gọi là truncated Newton trong một số thiết lập.

Newton-CG hữu ích khi số tham số lớn, Hessian đầy đủ quá tốn bộ nhớ, nhưng HVP có thể tính hiệu quả. Với Hessian không xác định dương, CG chuẩn có thể gặp vấn đề; cần biến thể xử lý độ cong âm hoặc dùng trust region phù hợp.

## 9. Ví dụ trong hồi quy logistic

Xét hồi quy logistic với nhãn \(y_i\in\{0,1\}\), vector đặc trưng \(x_i\) và tham số \(w\). Xác suất dự đoán lớp 1 là:

\[
p_i=\sigma(x_i^Tw)=\frac{1}{1+e^{-x_i^Tw}}.
\]

Hàm mất mát cross-entropy có điều chuẩn L2:

\[
F(w)=-\frac{1}{n}\sum_{i=1}^{n}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right]
+\frac{\lambda}{2}\|w\|_2^2.
\]

Để đơn giản, công thức dưới đây giả sử tất cả tham số đều được điều chuẩn. Nếu có intercept, thực tế thường không điều chuẩn intercept; khi đó dùng một ma trận mặt nạ để loại intercept khỏi phần phạt.

Đặt \(X\) là ma trận đặc trưng và \(p\) là vector xác suất dự đoán. Gradient có dạng:

\[
g(w)=\frac{1}{n}X^T(p-y)+\lambda w.
\]

Đặt \(W=\operatorname{diag}(p_i(1-p_i))\). Hessian là:

\[
H(w)=\frac{1}{n}X^TWX+\lambda I.
\]

Trong trường hợp \(\lambda>0\), thành phần điều chuẩn giúp Hessian xác định dương nếu công thức điều chuẩn áp dụng lên toàn bộ các hướng tham số. Nếu không điều chuẩn intercept hoặc có cấu trúc dư thừa, cần xem xét tính khả nghịch của Hessian và damping.

Ví dụ này cho thấy Hessian có thể được xây dựng từ dữ liệu và xác suất dự đoán. Tuy nhiên, nếu \(d\) lớn, tạo \(X^TWX\) tốn kém. Newton-CG hoặc L-BFGS có thể phù hợp hơn tùy kích thước dữ liệu và chi phí HVP.

## 10. Triển khai Newton method cho logistic regression bằng NumPy

Đoạn mã sau minh họa Newton có damping đường chéo nhỏ và backtracking line search theo Armijo. Dữ liệu đầu vào `X` không chứa cột intercept; hàm tự thêm intercept và không điều chuẩn hệ số này. Nhãn `y` phải là 0 hoặc 1.

~~~python
import numpy as np


def sigmoid(z):
    # Tính ổn định số mà không làm thay đổi đạo hàm ở vùng logit lớn.
    p = np.empty_like(z)
    positive = z >= 0
    p[positive] = 1.0 / (1.0 + np.exp(-z[positive]))
    exp_z = np.exp(z[~positive])
    p[~positive] = exp_z / (1.0 + exp_z)
    return p


def make_logistic_objective(X, y, l2=1e-2):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    X = np.column_stack([np.ones(X.shape[0]), X])

    n_samples, n_params = X.shape
    penalty = np.ones(n_params)
    penalty[0] = 0.0  # Không phạt intercept.

    def objective_and_gradient(w):
        z = X @ w
        p = sigmoid(z)

        loss = np.mean(np.logaddexp(0.0, z) - y * z)
        loss += 0.5 * l2 * np.sum(penalty * w**2)

        gradient = X.T @ (p - y) / n_samples
        gradient += l2 * penalty * w
        return loss, gradient

    def hessian(w):
        z = X @ w
        p = sigmoid(z)
        curvature = p * (1.0 - p)

        H = (X.T * curvature) @ X / n_samples
        H += l2 * np.diag(penalty)
        return H

    return objective_and_gradient, hessian


def fit_logistic_newton(X, y, l2=1e-2, max_iter=50, tol=1e-8):
    objective_and_gradient, hessian = make_logistic_objective(X, y, l2)
    w = np.zeros(X.shape[1] + 1)
    damping = 1e-8

    for iteration in range(max_iter):
        loss, gradient = objective_and_gradient(w)
        if np.linalg.norm(gradient) < tol:
            break

        H = hessian(w)
        direction = np.linalg.solve(
            H + damping * np.eye(H.shape[0]),
            -gradient,
        )

        slope = gradient @ direction
        if slope >= 0:
            raise RuntimeError("Newton direction không phải hướng giảm")

        step = 1.0
        while step >= 1e-8:
            candidate = w + step * direction
            candidate_loss, _ = objective_and_gradient(candidate)

            armijo_bound = loss + 1e-4 * step * slope
            if candidate_loss <= armijo_bound:
                break
            step *= 0.5

        if step < 1e-8:
            break

        w = candidate
        if np.linalg.norm(step * direction) <= tol * (1.0 + np.linalg.norm(w)):
            break

    intercept = w[0]
    coefficients = w[1:]
    return intercept, coefficients
~~~

Một số điểm cần hiểu khi đọc mã:

- `objective_and_gradient` trả về cùng hàm mục tiêu và gradient để line search đánh giá nhất quán.
- `hessian` xây dựng Hessian từ ma trận đặc trưng và trọng số độ cong của logistic loss.
- `np.linalg.solve` giải hệ tuyến tính; mã không tạo nghịch đảo Hessian tường minh.
- `damping` làm hệ ổn định hơn khi Hessian gần suy biến. Giá trị này khác với `l2`, vốn là điều chuẩn trong hàm mục tiêu.
- Backtracking giảm `step` cho đến khi điều kiện Armijo được thỏa mãn.
- Đây là ví dụ học tập cho batch logistic regression. Với dữ liệu lớn hoặc số chiều cao, việc tạo và phân rã Hessian đầy đủ có thể quá tốn kém.

## 11. Dùng L-BFGS với SciPy

Với cùng hàm mục tiêu và gradient, có thể dùng L-BFGS để tránh lưu ma trận Hessian đầy đủ. Hàm `make_logistic_objective` ở phần trước trả về hàm có thể dùng trực tiếp với `scipy.optimize.minimize` khi đặt `jac=True`:

~~~python
import numpy as np
from scipy.optimize import minimize


objective_and_gradient, _ = make_logistic_objective(X, y, l2=1e-2)
initial_weights = np.zeros(X.shape[1] + 1)

result = minimize(
    objective_and_gradient,
    x0=initial_weights,
    jac=True,
    method="L-BFGS-B",
    options={"maxiter": 500, "ftol": 1e-9},
)

print("Hội tụ:", result.success)
print("Thông báo:", result.message)
print("Giá trị loss:", result.fun)
print("Số vòng lặp:", result.nit)
~~~

L-BFGS-B còn hỗ trợ ràng buộc cận dưới và cận trên cho biến. Nếu bài toán không có ràng buộc cận, vẫn có thể dùng phương pháp này như một bộ tối ưu L-BFGS thực tế. Khi so sánh với Newton, hãy dùng cùng hàm mục tiêu, cùng dữ liệu và tiêu chí dừng tương đương.

## 12. Đánh đổi chi phí tính toán

Không có một thuật toán luôn nhanh nhất. Chi phí phụ thuộc số mẫu \(n\), số tham số \(d\), độ thưa của dữ liệu, cấu trúc Hessian, số vòng lặp và cách giải hệ tuyến tính.

### 12.1. Chi phí với Hessian dày

Với hồi quy logistic dày, tính gradient thường có chi phí xấp xỉ \(O(nd)\). Tạo Hessian dày \(X^TWX\) có chi phí xấp xỉ \(O(nd^2)\), còn phân rã Cholesky để giải hệ kích thước \(d\times d\) có chi phí xấp xỉ \(O(d^3)\). Lưu Hessian cần \(O(d^2)\) bộ nhớ.

Đây là ước lượng cho trường hợp dense và cách triển khai trực tiếp. Dữ liệu sparse, Hessian có cấu trúc, phân rã thưa hoặc thuật toán giải lặp có thể thay đổi đáng kể chi phí thực tế.

### 12.2. So sánh các phương pháp

| Phương pháp | Thông tin cần dùng | Chi phí/bộ nhớ nổi bật | Khi nên cân nhắc |
| --- | --- | --- | --- |
| Gradient descent / SGD | Gradient | Một lượt full batch thường khoảng \(O(nd)\); SGD dùng mini-batch nên mỗi bước rẻ hơn | Mô hình lớn, dữ liệu lớn, có thể chấp nhận nhiều bước cập nhật |
| Newton đầy đủ | Gradient và Hessian | Tạo Hessian dense khoảng \(O(nd^2)\), giải hệ khoảng \(O(d^3)\), lưu \(O(d^2)\) | Số tham số nhỏ đến vừa, Hessian có thể tính và giải hiệu quả |
| BFGS đầy đủ | Gradient và ma trận xấp xỉ độ cong | Cập nhật và lưu ma trận khoảng \(O(d^2)\) mỗi vòng | Bài toán trơn với số chiều vừa phải |
| L-BFGS | Gradient và \(m\) cặp lịch sử | Bộ nhớ khoảng \(O(md)\), two-loop recursion khoảng \(O(md)\) ngoài chi phí gradient | Số chiều lớn, muốn thông tin độ cong với bộ nhớ giới hạn |
| Newton-CG | Gradient và HVP | Không cần lưu Hessian dense; mỗi bước CG cần một số HVP | Số chiều lớn nhưng HVP có thể tính hiệu quả |

### 12.3. Số vòng lặp và tổng thời gian

Newton hoặc quasi-Newton có thể cần ít vòng lặp hơn gradient descent vì tận dụng thông tin độ cong. Tuy nhiên, mỗi vòng lặp có thể đắt hơn đáng kể. Vì vậy không thể chỉ so sánh số vòng lặp.

Tổng thời gian huấn luyện nên được đo cùng các chỉ số:

- Thời gian thực tế đến khi đạt ngưỡng loss hoặc gradient norm.
- Số lần tính gradient, Hessian hoặc HVP.
- Số lần đánh giá hàm mục tiêu trong line search.
- Bộ nhớ cực đại trong quá trình huấn luyện.
- Chất lượng nghiệm cuối cùng và độ ổn định số.

Một phương pháp dùng ít vòng lặp hơn vẫn có thể chậm hơn nếu mỗi vòng cần phân rã ma trận lớn hoặc nhiều lần đánh giá hàm.

## 13. Chọn phương pháp theo bài toán

| Đặc điểm bài toán | Hướng lựa chọn ban đầu | Lý do |
| --- | --- | --- |
| Số tham số nhỏ, loss trơn, Hessian ổn định | Newton có line search | Có thể tận dụng độ cong chính xác và hội tụ nhanh gần nghiệm |
| Số chiều vừa, gradient tin cậy, muốn giảm số vòng lặp | BFGS | Xấp xỉ Hessian mà không cần tính đạo hàm bậc hai trực tiếp |
| Số chiều lớn, bộ nhớ hạn chế | L-BFGS | Lưu một số cặp lịch sử thay vì ma trận dày |
| Số chiều lớn, HVP hiệu quả | Newton-CG | Dùng thông tin Hessian mà không lưu toàn bộ ma trận |
| Dữ liệu rất lớn, huấn luyện mini-batch hoặc trực tuyến | SGD hoặc Adam thường là baseline phù hợp | Mỗi bước cập nhật rẻ và dễ mở rộng |
| Hàm mục tiêu không lồi, Hessian có độ cong âm | Trust-region hoặc phương pháp có xử lý độ cong âm | Tránh dùng trực tiếp một hướng Newton không phải hướng giảm |

Đây là hướng khởi đầu, không phải quy tắc tuyệt đối. Cần đo trên dữ liệu và phần cứng thực tế, đồng thời kiểm tra điều kiện dừng và chất lượng nghiệm.

## 14. Quy trình thực nghiệm so sánh

Khi so sánh Newton, BFGS và L-BFGS trong một bài toán học máy, hãy thực hiện theo trình tự:

1. **Cố định bài toán:** dùng cùng tập dữ liệu, hàm mất mát, điều chuẩn và cách tiền xử lý.
2. **Chuẩn hóa đặc trưng:** đặc biệt với các đặc trưng có thang đo chênh lệch lớn, để cải thiện điều kiện số.
3. **Chọn điểm khởi tạo:** dùng cùng điểm khởi tạo khi mục tiêu là so sánh thuật toán.
4. **Đặt tiêu chí dừng:** thống nhất ngưỡng gradient norm, thay đổi loss hoặc ngân sách thời gian.
5. **Cấu hình line search:** ghi lại điều kiện và số lần đánh giá hàm trong mỗi lần tìm bước.
6. **Ghi nhận chi phí:** thời gian, số vòng lặp, số lần tính gradient/Hessian/HVP và bộ nhớ.
7. **Kiểm tra nghiệm:** so sánh loss cuối, độ ổn định, khả năng dự đoán trên tập validation và hiện tượng dừng sớm.
8. **Lặp lại khi có ngẫu nhiên:** nếu điểm khởi tạo hoặc dữ liệu lấy mẫu có ngẫu nhiên, chạy nhiều seed.
9. **Báo cáo đánh đổi:** giải thích vì sao một phương pháp phù hợp hơn theo ràng buộc tính toán của bài toán.

Không nên kết luận một thuật toán tốt hơn chỉ vì đạt loss thấp hơn sau cùng một số vòng lặp. Một phép so sánh có ý nghĩa cần xét ngân sách thời gian hoặc số phép tính tương đương.

## 15. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Tính nghịch đảo Hessian tường minh | Tốn phép tính và có thể làm tăng sai số số học | Giải hệ tuyến tính trực tiếp |
| Giả định Hessian luôn xác định dương | Bước Newton có thể không phải hướng giảm | Kiểm tra độ cong, dùng damping hoặc trust region |
| Luôn dùng bước đầy đủ | Có thể vượt qua vùng mà mô hình Taylor còn chính xác | Dùng line search hoặc trust region |
| Bỏ qua điều kiện số | Bước cập nhật rất lớn hoặc không ổn định | Chuẩn hóa đặc trưng, điều chuẩn và kiểm tra Hessian |
| Nhầm damping với L2 regularization | Thay đổi sai mục tiêu hoặc sai cách diễn giải | Tách rõ điều chỉnh hệ tuyến tính và điều chuẩn hàm mất mát |
| Dùng BFGS đầy đủ cho số chiều quá lớn | Bộ nhớ \(O(d^2)\) không khả thi | Dùng L-BFGS hoặc Newton-CG |
| Dùng L-BFGS nhưng không lưu đủ thông tin gradient | Cập nhật secant không chính xác | Tính gradient nhất quán tại hai điểm liên tiếp |
| Bỏ qua điều kiện \(y_k^Ts_k>0\) | Mất tính xác định dương của xấp xỉ BFGS | Dùng line search phù hợp và xử lý cặp cập nhật không hợp lệ |
| So sánh số vòng lặp mà không đo thời gian | Kết luận sai về hiệu quả tính toán | Đo tổng thời gian và số phép tính quan trọng |
| So sánh với tiêu chí dừng khác nhau | Kết quả không công bằng | Thống nhất ngưỡng và ngân sách đánh giá |

## 16. Bài tập tự luyện

### Bài 1 — Tính bước Newton

Cho hàm mục tiêu:

\[
F(x)=\frac{1}{2}(x-4)^2+2.
\]

1. Tính gradient và Hessian.
2. Viết công thức cập nhật Newton.
3. Nếu bắt đầu tại \(x_0=1\), tính \(x_1\).
4. Giải thích vì sao bước này đưa tới nghiệm tối ưu ngay lập tức.

### Bài 2 — Hệ Newton nhiều chiều

Tại một vòng lặp, gradient và Hessian là:

\[
g=\begin{bmatrix}2\\-4\end{bmatrix},\qquad
H=\begin{bmatrix}2&0\\0&4\end{bmatrix}.
\]

1. Giải hệ \(Hp=-g\).
2. Với \(\alpha=0,5\), viết bước cập nhật tham số.
3. Kiểm tra dấu của \(g^Tp\) và giải thích ý nghĩa.

### Bài 3 — Điều kiện secant của BFGS

Cho:

\[
s=\begin{bmatrix}1\\0\end{bmatrix},\qquad
y=\begin{bmatrix}3\\2\end{bmatrix}.
\]

1. Tính \(y^Ts\).
2. Điều kiện độ cong có được thỏa mãn không?
3. Giải thích điều kiện secant \(B_{k+1}s=y\) yêu cầu ma trận xấp xỉ Hessian thể hiện điều gì.

### Bài 4 — Chọn thuật toán theo ngân sách

Một mô hình có 500.000 tham số, gradient có thể tính bằng mini-batch và bộ nhớ GPU bị giới hạn.

1. Vì sao BFGS đầy đủ thường không phù hợp?
2. L-BFGS giảm chi phí bộ nhớ như thế nào?
3. Trong trường hợp nào Newton-CG có thể là lựa chọn đáng cân nhắc?
4. Khi nào SGD hoặc Adam có lợi thế thực tế?

### Bài 5 — Thiết kế thí nghiệm

Bạn cần so sánh Newton và L-BFGS cho hồi quy logistic trên cùng tập dữ liệu.

1. Những yếu tố nào cần được cố định để phép so sánh công bằng?
2. Ngoài loss cuối, cần ghi nhận những chỉ số nào?
3. Vì sao không nên chỉ so sánh số vòng lặp?
4. Nếu Newton có ít vòng lặp hơn nhưng thời gian chạy dài hơn, bạn sẽ diễn giải kết quả thế nào?

### Đáp án tự đối chiếu

**Bài 1:** \(F'(x)=x-4\), \(F''(x)=1\). Newton cho \(x_{k+1}=x_k-(x_k-4)=4\). Với \(x_0=1\), ta có \(x_1=4\). Hàm là bậc hai với Hessian không đổi, nên mô hình Taylor bậc hai chính xác trên toàn miền.

**Bài 2:** Hệ phương trình cho \(p=[-1,1]^T\). Với \(\alpha=0,5\), \(\theta_{k+1}=\theta_k+[-0,5,0,5]^T\). Ta có \(g^Tp=2(-1)+(-4)(1)=-6<0\), nên đây là hướng giảm theo đạo hàm bậc nhất tại điểm hiện tại.

**Bài 3:** \(y^Ts=3>0\), nên điều kiện độ cong được thỏa mãn. Điều kiện secant yêu cầu ma trận mới ánh xạ thay đổi tham số quan sát được \(s\) thành thay đổi gradient \(y\), qua đó khớp thông tin độ cong theo hướng vừa đi.

**Bài 4:** Ma trận BFGS đầy đủ cần bộ nhớ bậc \(d^2\), quá lớn với 500.000 tham số. L-BFGS chỉ lưu \(m\) cặp vector nên bộ nhớ bậc \(md\). Newton-CG đáng cân nhắc khi có HVP hiệu quả và muốn tận dụng độ cong mà không tạo Hessian. SGD hoặc Adam có lợi thế khi dữ liệu lớn, gradient mini-batch rẻ và giới hạn bộ nhớ quan trọng.

**Bài 5:** Cần cố định dữ liệu, tiền xử lý, hàm mất mát, điều chuẩn, điểm khởi tạo và tiêu chí dừng. Nên ghi nhận loss, gradient norm, thời gian, số lần đánh giá hàm/gradient, số lần tính Hessian hoặc HVP và bộ nhớ. Số vòng lặp không phản ánh chi phí của mỗi vòng. Nếu Newton ít vòng hơn nhưng lâu hơn, điều đó cho thấy chi phí tạo và giải hệ Hessian lớn hơn phần lợi ích do giảm số vòng lặp trong cấu hình thí nghiệm đó.

## 17. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Gradient | Vector đạo hàm bậc nhất, chỉ hướng tăng nhanh nhất |
| Hessian | Ma trận đạo hàm bậc hai, mô tả độ cong |
| Newton method | Giải \(H_kp_k=-g_k\) để tạo bước cập nhật |
| Damped Newton | Dùng \(\alpha_k\) để kiểm soát độ dài bước |
| Line search | Tìm độ dài bước đáp ứng điều kiện giảm |
| Trust region | Giới hạn bước trong vùng mà mô hình cục bộ được tin cậy |
| Quasi-Newton | Xấp xỉ thông tin Hessian từ thay đổi tham số và gradient |
| Secant condition | \(B_{k+1}s_k=y_k\) |
| BFGS | Cập nhật ma trận xấp xỉ nghịch đảo Hessian |
| L-BFGS | BFGS giới hạn bộ nhớ bằng một số cặp lịch sử |
| Newton-CG | Giải hệ Newton bằng CG và Hessian-vector product |
| Damping | Điều chỉnh hệ tuyến tính để cải thiện độ ổn định hoặc hướng bước |
| L2 regularization | Thành phần phạt trong hàm mục tiêu để kiểm soát độ lớn tham số |

**Kết luận:** Newton method sử dụng Hessian để điều chỉnh bước theo độ cong và có thể hội tụ rất nhanh gần nghiệm, nhưng chi phí tạo và giải hệ tuyến tính tăng mạnh theo số tham số. Quasi-Newton như BFGS và L-BFGS ước lượng thông tin độ cong từ lịch sử cập nhật, giảm nhu cầu tính Hessian chính xác. Newton-CG khai thác Hessian-vector product để tránh lưu ma trận đầy đủ. Lựa chọn phù hợp phụ thuộc vào kích thước mô hình, cấu trúc dữ liệu, độ ổn định của hàm mục tiêu, ngân sách thời gian và bộ nhớ.
