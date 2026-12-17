# Ràng buộc tham số và regularization L1, L2

## Mục tiêu học tập

Khi huấn luyện mô hình học máy, ta thường tìm bộ tham số làm giảm lỗi trên dữ liệu huấn luyện. Nếu chỉ tối thiểu hóa lỗi, mô hình có thể dùng hệ số quá lớn, quá nhạy với nhiễu hoặc tạo ra nghiệm khó diễn giải. Trong một số bài toán, kiến thức miền còn yêu cầu tham số phải thỏa điều kiện như không âm, nằm trong một khoảng hoặc có tổng bằng một.

Ràng buộc tham số (parameter constraints) và regularization đều giúp kiểm soát nghiệm, nhưng hoạt động theo hai cách khác nhau. Ràng buộc cứng giới hạn miền giá trị được phép; regularization thêm một khoản phạt vào hàm mục tiêu để ưu tiên nghiệm có cấu trúc mong muốn.

Sau bài học, bạn có thể:

1. Phân biệt tối ưu hóa không ràng buộc, tối ưu hóa có ràng buộc và regularization.
2. Viết bài toán học máy dưới dạng hàm mất mát cộng khoản phạt L1/L2.
3. Giải thích vì sao L1 có thể tạo hệ số bằng 0 còn L2 thường co nhỏ hệ số.
4. Hiểu hình học của L1/L2 và vai trò của chuẩn \(L_1\), \(L_2\).
5. Giải thích gradient, subgradient và phép proximal trong tối ưu hóa có regularization.
6. Chọn ràng buộc không âm, giới hạn khoảng hoặc tổng bằng một khi có căn cứ nghiệp vụ.
7. Chuẩn hóa feature, xử lý intercept và tránh leakage trước khi dùng L1/L2.
8. Chọn cường độ regularization bằng validation/cross-validation và đọc đường regularization path.
9. So sánh Ridge, Lasso và Elastic Net, nhận biết giới hạn khi các feature tương quan.
10. Thực hành bằng scikit-learn và đánh giá mô hình trên dữ liệu chưa dùng để tuning.

Bài thuộc chương **Hàm mục tiêu và tối ưu** trong module **AI_MACHINE_LEARNING**. Mục tiêu của chương là biểu diễn bài toán học máy bằng hàm mất mát, lựa chọn thuật toán tối ưu và kiểm soát khả năng khái quát hóa. Ràng buộc và regularization là công cụ để đưa kiến thức miền hoặc mong muốn về độ phức tạp vào quá trình học.

## 1. Bài toán tối ưu trong học máy

Giả sử mô hình có tham số \(\theta\), dữ liệu huấn luyện \(D=\{(x_i,y_i)\}_{i=1}^{n}\), và hàm mất mát cho một mẫu là \(\ell(f_\theta(x_i),y_i)\). Empirical risk (rủi ro thực nghiệm) thường là:

\[
\mathcal{L}(\theta)=
\frac{1}{n}\sum_{i=1}^{n}
\ell(f_\theta(x_i),y_i).
\]

Mục tiêu cơ bản:

\[
\theta^\star=\arg\min_\theta \mathcal{L}(\theta).
\]

Nghiệm này tối ưu lỗi trên dữ liệu huấn luyện. Nó không tự bảo đảm mô hình sẽ dự đoán tốt trên dữ liệu mới.

Ví dụ với hồi quy tuyến tính:

\[
\hat y_i=b+\sum_{j=1}^{p}w_jx_{ij}.
\]

Nếu dùng Mean Squared Error (MSE):

\[
\mathcal{L}(b,w)=
\frac{1}{2n}\sum_{i=1}^{n}
(y_i-b-x_i^\top w)^2.
\]

Hệ số \(w_j\) mô tả mức thay đổi dự đoán khi feature \(x_j\) tăng một đơn vị, giữ các feature khác cố định. Nếu các feature có thang đo rất khác nhau hoặc tương quan mạnh, nghiệm tối ưu có thể nhạy với dữ liệu và khó diễn giải.

## 2. Ràng buộc tham số (parameter constraints)

Ràng buộc tham số quy định nghiệm phải nằm trong một tập hợp hợp lệ \(C\):

\[
\boxed{
\min_{\theta\in C}\mathcal{L}(\theta).
}
\]

Mô hình chỉ được chọn tham số thuộc C. Nếu một nghiệm không thỏa ràng buộc, nghiệm đó không được chấp nhận dù loss của nó thấp.

### 2.1. Ràng buộc không âm

Một số hệ số cần không âm theo kiến thức miền:

\[
w_j\ge 0.
\]

Ví dụ, nếu một mô hình tính tổng đóng góp từ các nguồn tài nguyên hoặc tỷ trọng thành phần, hệ số âm có thể không có ý nghĩa theo định nghĩa nghiệp vụ.

Tuy nhiên, không nên áp đặt hệ số không âm chỉ vì kỳ vọng một feature “tốt” sẽ làm target tăng. Trong hồi quy đa biến, hệ số là tác động có điều kiện khi giữ các feature khác cố định; tương quan, biến gây nhiễu và cách mã hóa có thể làm dấu hệ số khác trực giác.

### 2.2. Ràng buộc khoảng (box constraints)

Tham số có thể bị giới hạn trong khoảng:

\[
l_j\le w_j\le u_j.
\]

Ví dụ:

- Một tỷ lệ nằm trong [0,1].
- Một tham số hiệu chỉnh nằm trong miền vật lý đã xác định.
- Một biến quyết định có giới hạn dưới/trên do công suất hệ thống.

Ràng buộc khoảng có thể áp dụng cho từng tham số hoặc từng nhóm tham số.

### 2.3. Ràng buộc tổng bằng một

Với vector tỷ trọng \(w\), có thể yêu cầu:

\[
w_j\ge0,\qquad \sum_{j=1}^{p}w_j=1.
\]

Đây là simplex constraint, thường gặp trong hỗn hợp xác suất, phân bổ tỷ trọng hoặc mô hình kết hợp các thành phần.

Điều kiện tổng bằng một khác với regularization L1: nếu \(w\ge0\) và tổng bằng một thì chuẩn L1 đã cố định bằng một, nên thêm L1 penalty không tạo ra tác động chọn feature như trong Lasso thông thường.

### 2.4. Ràng buộc tuyến tính tổng quát

Có thể biểu diễn các ràng buộc tuyến tính:

\[
A\theta\le c,\qquad B\theta=d.
\]

Ví dụ, một số hệ số phải có thứ tự, tổng mức phân bổ không vượt ngân sách hoặc các nhóm tham số phải thỏa phương trình cân bằng.

### 2.5. Ràng buộc đơn điệu và ràng buộc cấu trúc

Trong một số mô hình, ta muốn dự đoán không giảm khi một feature tăng. Với mô hình tuyến tính đơn giản, \(w_j\ge0\) có thể tạo quan hệ đơn điệu theo \(x_j\) nếu các điều kiện khác được giữ cố định. Với cây quyết định, spline hoặc mạng neural, ràng buộc đơn điệu cần được áp dụng lên cấu trúc/mapping tương ứng; chỉ ràng buộc dấu một số tham số không phải lúc nào cũng bảo đảm toàn mô hình đơn điệu.

Các ràng buộc khác có thể gồm:

- Đối xứng hoặc chia sẻ tham số.
- Ma trận dương bán xác định trong một số mô hình.
- Giới hạn norm của vector trọng số.
- Ràng buộc thứ tự giữa các hệ số.

Chỉ nên dùng ràng buộc khi có căn cứ nghiệp vụ, vật lý hoặc xác suất rõ ràng. Ràng buộc sai có thể làm mô hình thiên lệch và không thể biểu diễn quan hệ thực.

## 3. Hard constraint và soft penalty

Hai cách kiểm soát tham số có thể được viết như sau.

### 3.1. Hard constraint

\[
\min_\theta \mathcal{L}(\theta)
\quad\text{subject to}\quad
\theta\in C.
\]

Nghiệm nằm ngoài C bị cấm hoàn toàn. Ví dụ \(w_j\ge0\) không cho phép hệ số âm dù hệ số âm có thể làm loss giảm.

### 3.2. Soft penalty (regularization)

\[
\boxed{
\min_\theta \mathcal{L}(\theta)+\lambda\Omega(\theta).
}
\]

Ở đây \(\Omega(\theta)\) đo mức độ phức tạp hoặc độ lớn tham số; \(\lambda\ge0\) điều khiển mức phạt.

- \(\lambda=0\): không thêm khoản phạt.
- \(\lambda\) tăng: mô hình bị khuyến khích chọn nghiệm có \(\Omega(\theta)\) nhỏ hơn.
- \(\lambda\) quá lớn: mô hình có thể bị underfit vì tham số bị co quá mạnh.

Soft penalty không nhất thiết cấm một giá trị. Ví dụ L2 phạt hệ số lớn nhưng thường không buộc chúng bằng 0.

### 3.3. Mối liên hệ giữa constraint và penalty

Một bài toán constrained có thể viết:

\[
\min_\theta\mathcal{L}(\theta)
\quad\text{subject to}\quad
\Omega(\theta)\le t.
\]

Trong điều kiện tối ưu lồi phù hợp, Lagrangian có dạng:

\[
\mathcal{J}(\theta,\lambda)=
\mathcal{L}(\theta)+
\lambda(\Omega(\theta)-t),
\qquad \lambda\ge0.
\]

Vì \(\lambda t\) là hằng số đối với \(\theta\), bài toán Lagrangian dẫn đến dạng phạt \(\mathcal{L}(\theta)+\lambda\Omega(\theta)\). Với nghiệm tối ưu và điều kiện KKT thích hợp, có thể liên hệ mức constraint t với một hệ số phạt \(\lambda\).

Tuy nhiên, không có một ánh xạ đơn giản áp dụng cho mọi bài toán và mọi giá trị t, \(\lambda\). Nếu bài toán không lồi, có nhiều nghiệm hoặc constraint không hoạt động tại nghiệm, quan hệ có thể phức tạp hơn.

## 4. Chuẩn L1 và L2

Với vector trọng số \(w=(w_1,\ldots,w_p)\):

\[
\|w\|_1=\sum_{j=1}^{p}|w_j|
\]

và:

\[
\|w\|_2=
\sqrt{\sum_{j=1}^{p}w_j^2}.
\]

Trong regularization, người ta thường dùng bình phương chuẩn L2:

\[
\|w\|_2^2=\sum_{j=1}^{p}w_j^2.
\]

L1 cộng độ lớn tuyệt đối; L2 cộng bình phương độ lớn. Sự khác biệt này tạo ra hành vi tối ưu khác nhau.

## 5. L1 regularization — Lasso

### 5.1. Hàm mục tiêu

Với hồi quy tuyến tính, Lasso thường được viết:

\[
\boxed{
\mathcal{J}_{L1}(b,w)=
\frac{1}{2n}\|y-b\mathbf{1}-Xw\|_2^2
+\lambda\|w\|_1.
}
\]

L1 penalty là:

\[
\lambda\|w\|_1=
\lambda\sum_{j=1}^{p}|w_j|.
\]

Hệ số có độ lớn càng lớn thì khoản phạt càng tăng tuyến tính theo trị tuyệt đối.

### 5.2. Vì sao L1 có thể tạo hệ số bằng 0?

Hàm trị tuyệt đối có điểm gấp khúc tại 0. Trong hình học, miền \(\|w\|_1\le t\) trong hai chiều có dạng hình thoi với các góc nằm trên trục tọa độ. Khi đường đồng mức của loss chạm miền ràng buộc tại một góc, một hoặc nhiều hệ số có thể bằng 0.

Đây là trực giác hình học cho tính thưa (sparsity) của L1. L1 có thể đưa một số hệ số về đúng 0, vì vậy thường được dùng khi muốn mô hình đơn giản hoặc chọn một tập con feature.

Tính thưa không được bảo đảm trong mọi bộ dữ liệu. Kết quả phụ thuộc dữ liệu, tương quan feature, loss và mức \(\lambda\).

### 5.3. Subgradient của L1

Với \(w_j\ne0\):

\[
\frac{\partial |w_j|}{\partial w_j}
=\operatorname{sign}(w_j).
\]

Tại \(w_j=0\), đạo hàm thông thường không tồn tại; subgradient là một khoảng:

\[
\partial |w_j|\big|_{w_j=0}=[-1,1].
\]

Do đó, điều kiện tối ưu cho một hệ số bằng 0 có thể được thỏa khi gradient của loss nằm trong khoảng do L1 penalty tạo ra. Điều này giúp giải thích vì sao nhiều hệ số bị đưa về 0.

### 5.4. Proximal operator và soft-thresholding

Một bước proximal cho L1 có dạng:

\[
\operatorname{soft}(z,\eta\lambda)=
\operatorname{sign}(z)
\max(|z|-\eta\lambda,0).
\]

Các hệ số có độ lớn nhỏ hơn ngưỡng \(\eta\lambda\) bị đưa về 0; các hệ số lớn hơn bị co lại. Đây là phép soft-thresholding, nền tảng của nhiều thuật toán tối ưu Lasso.

### 5.5. Ưu điểm và hạn chế của L1

Ưu điểm:

- Có thể tạo mô hình thưa với nhiều hệ số đúng bằng 0.
- Hữu ích khi nghi ngờ chỉ một phần feature thực sự liên quan.
- Có thể giảm độ phức tạp và hỗ trợ diễn giải.

Hạn chế:

- Khi các feature tương quan mạnh, Lasso có thể chọn tùy ý một feature và loại feature còn lại.
- Tập feature được chọn có thể thay đổi khi dữ liệu huấn luyện thay đổi.
- Nếu số feature rất lớn hoặc tín hiệu yếu, L1 có thể loại nhầm feature hữu ích.
- Hệ số bằng 0 không chứng minh feature không có quan hệ nhân quả hay không quan trọng trong mọi mô hình.

## 6. L2 regularization — Ridge

### 6.1. Hàm mục tiêu

Ridge Regression thêm bình phương chuẩn L2:

\[
\boxed{
\mathcal{J}_{L2}(b,w)=
\frac{1}{2n}\|y-b\mathbf{1}-Xw\|_2^2
+\frac{\lambda}{2}\|w\|_2^2.
}
\]

Khoản phạt:

\[
\frac{\lambda}{2}\|w\|_2^2
=\frac{\lambda}{2}\sum_{j=1}^{p}w_j^2.
\]

Hệ số lớn bị phạt mạnh hơn theo bình phương.

### 6.2. Vì sao L2 co nhỏ hệ số?

L2 có gradient:

\[
\nabla_w\frac{\lambda}{2}\|w\|_2^2
=\lambda w.
\]

Gradient này kéo hệ số về gần 0. Vì hàm phạt trơn tại 0, Ridge thường làm hệ số nhỏ đi nhưng hiếm khi đưa chúng chính xác về 0.

Miền \(\|w\|_2\le t\) trong hai chiều là hình tròn. Đường đồng mức loss thường chạm biên trơn thay vì góc trên trục, nên nghiệm thường có nhiều hệ số khác 0.

### 6.3. Nghiệm đóng của Ridge

Với objective:

\[
\frac{1}{2n}\|y-Xw\|_2^2+
\frac{\lambda}{2}\|w\|_2^2
\]

và giả sử đã xử lý intercept riêng, nghiệm Ridge là:

\[
\boxed{
w^\star=(X^\top X+n\lambda I)^{-1}X^\top y.
}
\]

Khi \(X^\top X\) gần suy biến do feature tương quan hoặc số chiều lớn, thành phần \(n\lambda I\) giúp ma trận ổn định hơn với \(\lambda>0\). Trong triển khai số, không nên tính nghịch đảo tường minh nếu có thể dùng solver tuyến tính ổn định hơn.

### 6.4. Ưu điểm và hạn chế của L2

Ưu điểm:

- Giảm độ lớn hệ số và thường làm mô hình ổn định hơn.
- Xử lý tốt hơn Lasso trong một số trường hợp có nhiều feature tương quan.
- Giữ lại tất cả feature, hữu ích khi nhiều feature cùng đóng góp tín hiệu nhỏ.
- Hàm phạt trơn, thuận tiện cho gradient-based optimization.

Hạn chế:

- Thường không tạo nghiệm thưa.
- Khó dùng trực tiếp như một phương pháp chọn feature.
- Hệ số bị co nhưng không tự động loại bỏ feature không hữu ích.
- Cần chọn \(\lambda\); phạt quá mạnh gây underfit.

## 7. So sánh L1 và L2

| Tiêu chí | L1 (Lasso) | L2 (Ridge) |
| --- | --- | --- |
| Khoản phạt | \(\lambda\sum_j|w_j|\) | \(\frac{\lambda}{2}\sum_jw_j^2\) |
| Tác động chính | Co và có thể đưa hệ số về 0 | Co hệ số về gần 0 |
| Feature selection | Có thể tạo sparsity | Thường giữ mọi feature |
| Feature tương quan | Có thể chọn một vài feature không ổn định | Thường chia sẻ trọng số giữa feature tương quan |
| Tối ưu | Không khả vi tại 0; thường dùng coordinate descent/proximal | Khả vi, thuận tiện với gradient |
| Khi phù hợp | Muốn mô hình thưa, feature ít có tín hiệu | Muốn ổn định hệ số và giữ nhiều feature |

### 7.1. Ví dụ trực giác

Giả sử một mô hình có bốn hệ số sau khi huấn luyện:

\[
w=(2.0,\ 0.8,\ 0.15,\ -0.05).
\]

L1 có thể tạo nghiệm dạng:

\[
w_{L1}=(1.7,\ 0.5,\ 0,\ 0).
\]

L2 có thể tạo nghiệm dạng:

\[
w_{L2}=(1.6,\ 0.65,\ 0.12,\ -0.04).
\]

Đây chỉ là ví dụ minh họa, không phải kết quả cố định cho cùng dữ liệu. L1 có xu hướng loại các hệ số nhỏ; L2 giảm đồng thời độ lớn nhiều hệ số.

### 7.2. Không thể so sánh alpha nếu objective khác quy ước

Một số thư viện dùng:

\[
\frac{1}{2n}\|y-Xw\|_2^2+\alpha\|w\|_1
\]

trong khi thư viện khác có thể dùng tổng loss không chia n hoặc hệ số khác trước penalty. Vì vậy, cùng giá trị alpha ở hai thư viện chưa chắc tương đương.

Ngay cả trong cùng thư viện, Ridge và Lasso có thể định nghĩa objective với hệ số chuẩn hóa khác nhau. Hãy đọc tài liệu API và không so sánh alpha một cách máy móc.

## 8. Elastic Net: kết hợp L1 và L2

Elastic Net kết hợp hai khoản phạt:

\[
\boxed{
\mathcal{J}_{EN}=
\mathcal{L}(w)+
\lambda_1\|w\|_1+
\frac{\lambda_2}{2}\|w\|_2^2.
}
\]

Hoặc dùng một cường độ tổng \(\lambda\) và tỷ lệ trộn \(\rho\):

\[
\mathcal{J}_{EN}=
\mathcal{L}(w)+
\lambda\left(
\rho\|w\|_1+
\frac{1-\rho}{2}\|w\|_2^2
\right).
\]

- \(\rho=1\): gần với Lasso.
- \(\rho=0\): gần với Ridge.
- Ở giữa: vừa khuyến khích sparsity vừa có xu hướng giữ các feature tương quan theo nhóm tốt hơn Lasso thuần.

Elastic Net thường hữu ích khi có nhiều feature tương quan và vẫn muốn mô hình thưa hơn Ridge.

## 9. Regularization và bias-variance trade-off

Một mô hình có quá nhiều tự do có thể khớp cả nhiễu trong train. Regularization giới hạn độ lớn hoặc cấu trúc tham số để giảm variance, đổi lại có thể tăng bias.

- \(\lambda\) nhỏ: mô hình linh hoạt hơn, có nguy cơ overfit.
- \(\lambda\) vừa phải: có thể cân bằng bias và variance.
- \(\lambda\) quá lớn: hệ số bị co quá mạnh, mô hình không học đủ tín hiệu và underfit.

Mục tiêu không phải làm hệ số nhỏ nhất có thể. Ta muốn chọn mức phạt cho hiệu năng tốt trên dữ liệu chưa thấy.

Regularization không thay thế việc kiểm tra dữ liệu, chọn mô hình phù hợp hoặc thiết kế validation đúng. Một mô hình bị leakage vẫn có thể đạt điểm validation giả tạo dù dùng L1/L2.

## 10. Chuẩn hóa feature, intercept và cách diễn giải hệ số

### 10.1. Vì sao cần scale?

Giả sử feature A đo bằng mét với giá trị khoảng 0–10, feature B đo bằng đồng với giá trị hàng triệu. Cùng một thay đổi nhỏ của hệ số có thể tạo ra ảnh hưởng rất khác nhau lên dự đoán.

L1/L2 phạt hệ số, không phạt trực tiếp mức đóng góp đã chuẩn hóa theo đơn vị. Nếu không scale, feature có đơn vị lớn có thể cần hệ số nhỏ để tạo cùng ảnh hưởng, và bị phạt khác với feature có đơn vị nhỏ.

Với mô hình tuyến tính, thường chuẩn hóa feature số bằng StandardScaler trước L1/L2:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}.
\]

Khi đó hệ số phản ánh thay đổi dự đoán theo một độ lệch chuẩn của feature.

### 10.2. Không fit scaler trên toàn bộ dữ liệu

Mean và standard deviation phải được học từ train trong từng fold. Nếu fit scaler trên cả train và validation/test, thống kê của dữ liệu đánh giá đã lọt vào preprocessing.

Dùng Pipeline để scaler được fit lại trong mỗi fold cross-validation.

### 10.3. Intercept thường không bị regularize

Trong nhiều triển khai, intercept \(b\) không nằm trong vector bị phạt:

\[
\mathcal{J}(b,w)=\mathcal{L}(b,w)+\lambda\Omega(w).
\]

Điều này cho phép mô hình dịch mức dự đoán mà không phải trả penalty cho bias. Tuy nhiên, cần kiểm tra API cụ thể vì quy ước có thể khác nhau.

### 10.4. Feature sparse và biến phân loại

Với dữ liệu one-hot hoặc text vectorization, ma trận feature có thể rất thưa. StandardScaler mặc định center dữ liệu có thể làm ma trận sparse thành dense; với dữ liệu sparse thường dùng StandardScaler với with_mean=False hoặc một phép scale phù hợp.

Với biến phân loại one-hot, L1 có thể chọn một số dummy và loại số khác. Kết quả phụ thuộc cách mã hóa, nhóm tham chiếu và mức phạt; không nên diễn giải hệ số của một dummy như tác động độc lập khỏi cách mã hóa.

## 11. Chọn cường độ regularization

### 11.1. Dùng validation hoặc cross-validation

Không chọn \(\lambda\) theo cảm giác. Quy trình cơ bản:

1. Chia dữ liệu thành train và test độc lập.
2. Chỉ dùng train để thực hiện cross-validation.
3. Thử một dải giá trị \(\lambda\), thường theo thang log.
4. Chọn giá trị có metric validation tốt và ổn định.
5. Fit lại mô hình trên toàn bộ train với tham số đã chọn.
6. Đánh giá một lần trên test.

Nếu dữ liệu có cấu trúc nhóm hoặc thời gian, cách chia fold phải phản ánh cấu trúc đó; KFold ngẫu nhiên không phải lúc nào cũng phù hợp.

### 11.2. Regularization path

Regularization path cho thấy hệ số thay đổi thế nào khi \(\lambda\) tăng:

- Lasso: nhiều hệ số lần lượt về 0.
- Ridge: hệ số co dần về 0 nhưng thường vẫn khác 0.
- Elastic Net: vừa co vừa có thể tạo sparsity.

Đường path giúp hiểu độ ổn định của feature selection. Nếu một feature chỉ được chọn trong một khoảng alpha rất hẹp, lựa chọn đó có thể không ổn định.

### 11.3. Chọn metric

- Regression: MAE, RMSE, \(R^2\) hoặc metric theo chi phí nghiệp vụ.
- Classification: log loss, ROC-AUC, PR-AUC, F1 hoặc metric phù hợp với lớp quan trọng.
- Nếu cần xác suất đáng tin: xem thêm calibration và proper scoring rules.

Không chọn alpha dựa trên metric train vì loss train thường giảm khi regularization yếu đi.

## 12. Thực hành Python với Ridge, Lasso và Elastic Net

Ví dụ dùng dữ liệu hồi quy tổng hợp. Dữ liệu có 30 feature nhưng chỉ một phần được tạo tín hiệu; mục tiêu là so sánh shrinkage và sparsity.

### 12.1. Tạo dữ liệu và so sánh ba mô hình

```python
import numpy as np
from sklearn.datasets import make_regression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge, Lasso, ElasticNet
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

X, y = make_regression(
    n_samples=600,
    n_features=30,
    n_informative=8,
    noise=18.0,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
)

models = {
    "Ridge": make_pipeline(
        StandardScaler(),
        Ridge(alpha=10.0),
    ),
    "Lasso": make_pipeline(
        StandardScaler(),
        Lasso(alpha=1.0, max_iter=20000),
    ),
    "ElasticNet": make_pipeline(
        StandardScaler(),
        ElasticNet(alpha=1.0, l1_ratio=0.5, max_iter=20000),
    ),
}

for name, model in models.items():
    model.fit(X_train, y_train)
    prediction = model.predict(X_test)

    mae = mean_absolute_error(y_test, prediction)
    rmse = np.sqrt(mean_squared_error(y_test, prediction))
    r2 = r2_score(y_test, prediction)

    estimator = model.steps[-1][1]
    nonzero = np.count_nonzero(np.abs(estimator.coef_) > 1e-8)

    print(
        f"{name}: MAE={mae:.2f}, RMSE={rmse:.2f}, "
        f"R2={r2:.3f}, nonzero_coefficients={nonzero}"
    )
```

Kết quả cụ thể phụ thuộc phiên bản thư viện và dữ liệu. Ridge thường giữ nhiều hệ số khác 0; Lasso có thể tạo hệ số bằng 0; Elastic Net kết hợp hai hiệu ứng. Các hệ số trong ví dụ nằm trên thang feature đã chuẩn hóa.

Các hyperparameter trong đoạn này được cố định để minh họa cách đọc metric. Nếu muốn chọn mô hình, hãy dùng cross-validation trên train; chỉ dùng test một lần sau khi đã chốt quy trình.

### 12.2. Chọn alpha bằng cross-validation

```python
import numpy as np
from sklearn.linear_model import Lasso
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error

cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

pipeline = make_pipeline(
    StandardScaler(),
    Lasso(max_iter=30000),
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid={
        "lasso__alpha": np.logspace(-3, 1, 25),
    },
    scoring="neg_mean_squared_error",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train, y_train)

best_model = search.best_estimator_
test_prediction = best_model.predict(X_test)
test_rmse = np.sqrt(
    mean_squared_error(y_test, test_prediction)
)

print("Best parameters:", search.best_params_)
print("CV RMSE from mean fold MSE:", np.sqrt(-search.best_score_))
print("Test RMSE:", test_rmse)
```

GridSearchCV fit StandardScaler bên trong từng fold vì scaler nằm trong Pipeline. Test set chỉ được dùng sau khi đã chọn alpha. Ví dụ dùng KFold vì dữ liệu tổng hợp độc lập; với dữ liệu thời gian, nhóm hoặc nhiều lần đo trên cùng đối tượng, phải thay bằng splitter phù hợp.

### 12.3. Ràng buộc hệ số không âm

Nếu kiến thức miền thực sự yêu cầu hệ số không âm, Lasso trong scikit-learn có tùy chọn positive=True:

```python
from sklearn.linear_model import Lasso
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error
import numpy as np

positive_lasso = make_pipeline(
    StandardScaler(),
    Lasso(
        alpha=0.5,
        positive=True,
        max_iter=20000,
    ),
)

positive_lasso.fit(X_train, y_train)
positive_prediction = positive_lasso.predict(X_test)

positive_estimator = positive_lasso.steps[-1][1]
print("Minimum coefficient:", positive_estimator.coef_.min())
print(
    "Positive constrained RMSE:",
    np.sqrt(mean_squared_error(y_test, positive_prediction)),
)
```

Ràng buộc positive=True chỉ nên dùng khi dấu hệ số không âm có căn cứ. Nếu quan hệ thực có thể âm, áp đặt constraint sẽ tạo bias. Việc scale bằng độ lệch chuẩn dương giữ dấu hệ số, nhưng phép biến đổi và cách diễn giải intercept vẫn cần được hiểu đúng.

### 12.4. Regularization trong Logistic Regression

L1/L2 cũng được dùng trong phân loại. Với Logistic Regression nhị phân, objective có thể viết:

\[
\mathcal{J}(w)=
-\frac{1}{n}\sum_{i=1}^{n}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right]
+\lambda\Omega(w),
\]

trong đó \(p_i=P(Y=1\mid x_i)\). Trong scikit-learn, tham số C của LogisticRegression tỷ lệ nghịch với cường độ regularization: C nhỏ tương ứng phạt mạnh hơn, C lớn tương ứng phạt yếu hơn. Solver phải hỗ trợ loại penalty được chọn; solver saga hỗ trợ L1 và L2.

```python
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score
import numpy as np

X_cls, y_cls = make_classification(
    n_samples=800,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    random_state=42,
)

Xc_train, Xc_test, yc_train, yc_test = train_test_split(
    X_cls,
    y_cls,
    test_size=0.25,
    stratify=y_cls,
    random_state=42,
)

for penalty in ["l1", "l2"]:
    classifier = make_pipeline(
        StandardScaler(),
        LogisticRegression(
            penalty=penalty,
            C=0.5,
            solver="saga",
            max_iter=5000,
            random_state=42,
        ),
    )
    classifier.fit(Xc_train, yc_train)
    probabilities = classifier.predict_proba(Xc_test)[:, 1]
    coefficients = classifier.steps[-1][1].coef_.ravel()

    print(
        penalty,
        "ROC-AUC:", roc_auc_score(yc_test, probabilities),
        "nonzero coefficients:",
        np.count_nonzero(np.abs(coefficients) > 1e-8),
    )
```

Ví dụ chỉ so sánh L1 và L2 tại một giá trị C minh họa. Khi chọn C, cần dùng cross-validation trên train; không dùng test để chọn penalty hoặc solver. Với bài toán đa lớp, mất cân bằng hoặc xác suất cần calibration, cần chọn metric và chiến lược đánh giá phù hợp.

## 13. Tối ưu hóa khi có ràng buộc

### 13.1. Projected Gradient Descent

Với miền khả thi C, một bước projected gradient có dạng:

\[
\theta_{k+1}=
\operatorname{Proj}_{C}
\left(\theta_k-\eta\nabla\mathcal{L}(\theta_k)\right).
\]

Trong đó:

- \(\eta\): learning rate.
- \(\nabla\mathcal{L}\): gradient của loss.
- \(\operatorname{Proj}_{C}\): phép chiếu điểm về miền khả thi gần nhất theo chuẩn được chọn.

Ví dụ với ràng buộc \(w\ge0\), phép chiếu đơn giản là:

\[
\operatorname{Proj}_{C}(z)=\max(z,0)
\]

theo từng phần tử.

### 13.2. Proximal Gradient cho L1

Với objective:

\[
\mathcal{L}(w)+\lambda\|w\|_1,
\]

proximal gradient thực hiện:

\[
w_{k+1}=
\operatorname{prox}_{\eta\lambda\|\cdot\|_1}
\left(w_k-\eta\nabla\mathcal{L}(w_k)\right).
\]

Proximal operator chính là soft-thresholding. Nó xử lý điểm không khả vi tại 0 mà không cần thay L1 bằng một hàm trơn gần đúng.

### 13.3. Projected và proximal khác nhau

- Projection đảm bảo tham số nằm trong miền constraint cứng C.
- Proximal operator xử lý một thành phần penalty có cấu trúc, chẳng hạn L1.
- Một bài toán có thể kết hợp cả hai nếu vừa có hard constraint vừa có penalty.

Không phải mọi optimizer đều hỗ trợ mọi constraint. Cần chọn thuật toán và solver phù hợp với cấu trúc bài toán.

## 14. Diễn giải regularization theo góc nhìn Bayesian

Regularization có thể được liên hệ với Maximum A Posteriori (MAP) estimation trong mô hình xác suất.

- L2 penalty tương ứng với prior Gaussian trên hệ số.
- L1 penalty tương ứng với prior Laplace trên hệ số.

Ví dụ, nếu:

\[
w_j\sim\mathcal{N}(0,\sigma^2),
\]

log-prior chứa một thành phần tỷ lệ với \(-\sum_jw_j^2\), dẫn đến L2 penalty trong MAP.

Nếu:

\[
w_j\sim\operatorname{Laplace}(0,b),
\]

log-prior chứa thành phần tỷ lệ với \(-\sum_j|w_j|\), dẫn đến L1 penalty trong MAP.

Đây là cách hiểu hữu ích về giả định: L2 ưu tiên hệ số gần 0 theo prior Gaussian; L1 ưu tiên hệ số thưa hơn theo prior Laplace. Mối liên hệ chính xác giữa \(\lambda\), phương sai nhiễu và tham số prior phụ thuộc cách chuẩn hóa likelihood/loss.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm hard constraint với regularization | Hiểu penalty như một điều kiện cấm tuyệt đối | Viết rõ miền khả thi và hàm mục tiêu |
| Không scale feature trước L1/L2 | Hệ số bị phạt không công bằng theo đơn vị | Scale trong Pipeline |
| Fit scaler trên toàn bộ dữ liệu | Leakage từ validation/test | Fit preprocessing trong từng fold |
| Regularize intercept ngoài ý muốn | Dịch mức dự đoán bị phạt không cần thiết | Kiểm tra quy ước API và tách bias nếu cần |
| Cho rằng L1 luôn chọn đúng feature | Feature selection có thể bất ổn, nhất là khi tương quan | Kiểm tra stability và dùng Elastic Net/kiến thức miền |
| Cho rằng L2 loại bỏ feature | Hệ số thường chỉ co nhỏ, không bằng 0 | Dùng L1 nếu cần sparsity |
| Chọn alpha theo train loss | Dễ chọn mức phạt quá yếu | Dùng validation/CV |
| Dùng alpha cùng số cho các thư viện | Objective có thể khác hệ số chuẩn hóa | Đọc định nghĩa loss và penalty |
| Regularization quá mạnh | Underfitting | Kiểm tra learning curve và giảm alpha |
| Áp đặt hệ số dương không có căn cứ | Tạo bias và bỏ lỡ quan hệ âm thật | Chỉ dùng constraint khi có lý do miền |
| So sánh số hệ số khác 0 mà không xét scale/ngưỡng số | Đếm sparsity không nhất quán | Xác định tolerance và cách scale rõ ràng |
| Xem hệ số khác 0 là quan hệ nhân quả | Diễn giải vượt quá khả năng mô hình | Phân biệt dự đoán với suy luận nhân quả |

## 16. Bài tập thực hành và tự đối chiếu

### Bài 1 — Hard constraint hay regularization?

Một mô hình dự báo lượng điện tiêu thụ cần có hệ số của công suất thiết bị không âm. Nhóm cũng muốn các hệ số còn lại nhỏ để giảm overfitting.

1. Đâu là hard constraint?
2. Đâu là regularization?
3. Viết dạng bài toán tối ưu kết hợp cả hai.

### Bài 2 — Tính penalty

Cho vector:

\[
w=(2,-1,0.5).
\]

Tính:

1. \(\|w\|_1\).
2. \(\|w\|_2^2\).
3. L1 penalty khi \(\lambda_1=0.2\).
4. L2 penalty \(\frac{\lambda_2}{2}\|w\|_2^2\) khi \(\lambda_2=0.4\).

### Bài 3 — Chọn L1 hay L2?

Bạn có 500 feature, nghi ngờ chỉ khoảng 20 feature thực sự có tín hiệu. Một số feature có tương quan mạnh theo nhóm.

Đề xuất lựa chọn giữa Lasso, Ridge và Elastic Net. Nêu lý do và kiểm tra bổ sung cần làm.

### Bài 4 — Diễn giải hệ số

Một mô hình dùng feature tuổi (năm), thu nhập (triệu đồng) và số lần truy cập. Bạn huấn luyện Lasso trực tiếp trên feature gốc không scale.

1. Vì sao penalty có thể đối xử không công bằng với các hệ số?
2. Đề xuất pipeline phù hợp.
3. Hệ số sau StandardScaler được diễn giải thế nào?

### Bài 5 — Chọn alpha

Một nhóm thử alpha từ 0 đến 100 và thấy train error tăng dần khi alpha tăng, còn validation error giảm rồi tăng.

1. Giải thích xu hướng train error.
2. Vì sao validation error có dạng chữ U?
3. Chọn alpha theo nguyên tắc nào?
4. Vì sao test không nên được dùng để chọn alpha?

### Bài 6 — Constraint không âm

Một mô hình tuyến tính có hệ số âm cho feature “chi phí vận hành”. Nhóm muốn đặt hệ số không âm vì cho rằng chi phí cao luôn làm doanh thu tăng.

Hãy đánh giá giả định này. Phân biệt dấu hệ số có điều kiện với quan hệ nhân quả và nêu dữ liệu/kiểm tra cần có trước khi áp đặt constraint.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Hard constraint là \(w_{\text{power}}\ge0\). Regularization là khoản phạt L1 hoặc L2 trên nhóm hệ số cần kiểm soát. Có thể viết \(\min_{w\in C}\mathcal{L}(w)+\lambda\Omega(w)\), trong đó C chứa điều kiện không âm.

**Bài 2.** \(\|w\|_1=2+1+0,5=3,5\). \(\|w\|_2^2=4+1+0,25=5,25\). L1 penalty bằng \(0,2\times3,5=0,7\). L2 penalty bằng \(0,4/2\times5,25=1,05\).

**Bài 3.** Lasso có thể tạo sparsity nhưng có thể chọn tùy ý giữa feature tương quan. Ridge giữ và co các feature theo nhóm nhưng không tạo sparsity. Elastic Net thường là lựa chọn đáng thử vì kết hợp sparsity và L2 stabilization. Cần scale feature, chọn hyperparameter bằng CV và kiểm tra độ ổn định tập feature qua các fold/seed.

**Bài 4.** Đơn vị khác nhau khiến hệ số có thang khác nhau; penalty trên hệ số thô không tương đương penalty trên mức đóng góp. Dùng Pipeline gồm StandardScaler và Lasso, fit scaler chỉ trên train. Hệ số chuẩn hóa mô tả thay đổi dự đoán khi feature tăng một độ lệch chuẩn, giữ các feature khác cố định.

**Bài 5.** Train error tăng khi alpha tăng vì mô hình bị hạn chế hơn. Validation error giảm lúc regularization giúp giảm overfit, rồi tăng khi penalty quá mạnh gây underfit. Chọn alpha có validation/CV metric tốt, cân nhắc độ ổn định và quy tắc one-standard-error nếu muốn mô hình đơn giản hơn. Test chỉ dùng đánh giá cuối để giữ ước lượng tổng quát hóa độc lập.

**Bài 6.** Chi phí cao có thể làm tăng doanh thu trong một số trường hợp đầu tư mở rộng, nhưng cũng có thể làm giảm lợi nhuận hoặc phản ánh quy mô hoạt động. Hệ số hồi quy là quan hệ có điều kiện theo feature đã đưa vào, không phải quan hệ nhân quả. Cần xác định chính xác biến target, chiều thời gian, biến kiểm soát, nguồn biến thiên và giả định miền trước khi áp đặt dấu.

</details>

## Tổng kết

- Hard constraint giới hạn nghiệm trong miền hợp lệ; regularization thêm penalty để ưu tiên nghiệm có cấu trúc mong muốn.
- L1 dùng tổng trị tuyệt đối và có thể tạo hệ số bằng 0; L2 dùng tổng bình phương và thường co nhỏ nhiều hệ số.
- Lasso hữu ích khi muốn sparsity; Ridge thường ổn định hơn với feature tương quan; Elastic Net kết hợp hai hiệu ứng.
- Subgradient và soft-thresholding giải thích cơ chế tối ưu của L1; gradient L2 kéo hệ số về gần 0.
- Ràng buộc không âm, khoảng hoặc simplex chỉ nên dùng khi có căn cứ miền rõ ràng.
- Scale feature và fit preprocessing trong từng fold; intercept thường không bị phạt nhưng cần kiểm tra API.
- Chọn \(\lambda\)/alpha bằng validation hoặc cross-validation, không dựa trên train loss hoặc test.
- L1 feature selection có thể không ổn định khi feature tương quan; hệ số dự đoán không tự biểu thị quan hệ nhân quả.

Ràng buộc tham số và regularization giúp đưa cấu trúc mong muốn vào quá trình học. Chọn đúng công cụ phụ thuộc vào việc ta cần cấm nghiệm không hợp lệ, giảm độ lớn hệ số hay tạo một mô hình thưa; mọi lựa chọn cần được kiểm chứng trên dữ liệu chưa dùng để huấn luyện.
