# Chẩn đoán mô hình chưa hội tụ hoặc solver cho kết quả không ổn định

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt mô hình chưa hội tụ, solver dừng do giới hạn tài nguyên và mô hình đã hội tụ nhưng chất lượng dự đoán kém.
2. Đọc objective, loss, gradient norm, parameter change và thông báo trạng thái của solver.
3. Phân biệt điều kiện dừng dựa trên gradient, thay đổi objective và thay đổi tham số.
4. Phát hiện các vấn đề do feature khác thang đo, ma trận thiết kế kém điều kiện, dữ liệu lỗi và hàm mục tiêu không phù hợp.
5. Chọn cách xử lý learning rate, batch size, scaling, regularization và solver phù hợp.
6. Hiểu vai trò của line search, trust region, preconditioning và gradient clipping.
7. Phân biệt hội tụ đến điểm dừng, cực tiểu cục bộ và nghiệm tối ưu toàn cục.
8. Kiểm tra độ ổn định qua nhiều khởi tạo, seed và cách chia dữ liệu.
9. Dùng Python với scikit-learn và SciPy để đọc cảnh báo, kiểm tra gradient và xác minh kết quả tối ưu.

Bài thuộc chương **Hàm mục tiêu và tối ưu** của module **AI_MACHINE_LEARNING**. Khi huấn luyện mô hình, loss có thể giảm rất chậm, dao động, tăng đột ngột hoặc solver dừng với cảnh báo. Đôi khi solver báo đã hoàn tất nhưng mô hình vẫn dự đoán kém; ngược lại, mô hình có thể cho metric tốt dù thuật toán chưa đạt điều kiện dừng nghiêm ngặt. Vì vậy, cần phân biệt chất lượng mô hình với trạng thái tối ưu hóa, rồi chẩn đoán nguyên nhân dựa trên bằng chứng.

## 1. Nhận diện đúng vấn đề trước khi sửa solver

Một biểu hiện như loss không giảm có thể xuất phát từ nhiều nguyên nhân:

- Learning rate quá lớn khiến cập nhật vượt qua vùng cực tiểu.
- Learning rate quá nhỏ khiến tiến triển rất chậm.
- Feature có thang đo chênh lệch lớn, làm bài toán khó tối ưu.
- Gradient hoặc Hessian có điều kiện số xấu.
- Dữ liệu có giá trị thiếu, vô hạn, ngoại lệ hoặc nhãn sai.
- Hàm loss không phù hợp với loại bài toán hoặc cách mã hóa nhãn.
- Regularization quá mạnh hoặc quá yếu.
- Mô hình không đủ khả năng biểu diễn quan hệ cần học.
- Dữ liệu có thể phân tách hoàn toàn khiến một số tham số không có nghiệm hữu hạn nếu không regularize.
- Bài toán phi lồi có nhiều vùng cực tiểu, điểm yên ngựa hoặc vùng phẳng.

Không nên tăng số vòng lặp ngay lập tức. Nếu nguyên nhân là dữ liệu sai hoặc objective được định nghĩa không đúng, chạy solver lâu hơn chỉ làm lãng phí tài nguyên.

## 2. Phân biệt loss, objective và metric

Ba khái niệm này có liên quan nhưng không đồng nghĩa.

### Loss

Loss đo sai số của dự đoán so với nhãn hoặc mục tiêu. Ví dụ:

- Mean Squared Error cho hồi quy.
- Cross-entropy cho phân loại.
- Hinge loss cho một số bài toán margin.

### Objective

Objective là hàm solver thực sự tối ưu. Nó có thể bao gồm loss và regularization:

\[
\boxed{
J(\theta)=
\frac{1}{N}\sum_{i=1}^{N}\ell(f_\theta(x_i),y_i)
+\lambda\Omega(\theta).
}
\]

Trong đó:

- \(\ell\) là loss trên một mẫu.
- \(\Omega(\theta)\) là penalty hoặc regularizer.
- \(\lambda\) điều khiển cường độ regularization.

Một objective có thể giảm vì penalty giảm, trong khi loss trên dữ liệu chưa thấy không cải thiện.

### Metric

Metric đo chất lượng theo tiêu chí sử dụng, ví dụ accuracy, F1, MAE hoặc AUC. Metric có thể không phải hàm solver trực tiếp tối ưu.

Ví dụ, mô hình phân loại tối ưu cross-entropy nhưng metric F1 không đổi trong nhiều vòng do xác suất cải thiện chưa làm thay đổi nhãn sau threshold. Điều đó không nhất thiết có nghĩa solver bị kẹt.

Khi chẩn đoán, cần ghi riêng training objective, validation loss và metric nghiệp vụ.

## 3. Solver đã hội tụ hay chỉ dừng?

Solver có thể dừng vì:

- Đạt điều kiện tối ưu hoặc tolerance.
- Đạt số vòng lặp tối đa.
- Đạt giới hạn thời gian hoặc số lần đánh giá hàm.
- Line search không tìm được bước đi hợp lệ.
- Gradient hoặc objective chứa NaN/Inf.
- Bài toán không khả thi hoặc có ràng buộc mâu thuẫn.
- Phát hiện bước cập nhật không thể cải thiện theo quy tắc của thuật toán.

Do đó, trạng thái kết thúc cần được đọc cùng thông báo và các chỉ số tối ưu hóa.

### Ba câu hỏi cần trả lời

1. Solver có kết thúc theo điều kiện mong muốn hay vì giới hạn?
2. Nghiệm cuối có thỏa điều kiện dừng và ràng buộc không?
3. Nghiệm đó có tạo ra mô hình tốt trên validation/test không?

Một solver báo success thường chỉ xác nhận tiêu chí nội bộ của solver đã đạt. Nó không chứng minh mô hình tổng quát hóa tốt hoặc đạt global optimum trong bài toán phi lồi.

## 4. Các dấu hiệu thường gặp

| Triệu chứng | Khả năng nguyên nhân | Chỉ số cần kiểm tra |
|---|---|---|
| Loss tăng hoặc dao động mạnh | Learning rate cao, gradient lớn, dữ liệu batch nhiễu | Learning curve, gradient norm |
| Loss giảm rất chậm | Learning rate thấp, scaling kém, conditioning xấu | Objective change, gradient norm, feature scale |
| Loss đứng yên từ đầu | Gradient gần 0, lỗi tính gradient, tham số không được cập nhật | Gradient check, parameter change |
| Solver dừng ở max iterations | Tolerance quá chặt, bước đi kém, conditioning xấu | Solver message, iteration count, gradient norm |
| Solver báo line search failure | Hướng tìm kiếm hoặc bước thử không phù hợp, gradient sai | Directional derivative, function evaluations |
| Tham số rất lớn | Feature scale, separability, regularization yếu | Parameter norm, class separation |
| Objective giảm nhưng validation xấu đi | Overfitting hoặc mismatch train/validation | Validation loss, regularization, data split |
| Kết quả khác nhau giữa các seed | Khởi tạo nhạy, dữ liệu ít, non-convexity hoặc stochasticity | Phân phối metric qua seeds |
| Một số lần chạy NaN/Inf | Tràn số, log của 0, chia cho 0, dữ liệu không hữu hạn | Input, intermediate tensors, loss |
| Objective tốt nhưng dự đoán vô nghĩa | Sai target, preprocessing hoặc metric | Label mapping, pipeline, prediction examples |

Một triệu chứng không đủ xác định nguyên nhân. Cần dùng các phép kiểm tra tiếp theo để thu hẹp giả thuyết.

## 5. Điều kiện dừng và gradient norm

Với objective khả vi \(J(\theta)\), tại một điểm cực tiểu không ràng buộc và trơn, điều kiện cần bậc nhất là:

\[
\boxed{\nabla J(\theta^*)=0.}
\]

Trong tính toán số, hiếm khi gradient bằng đúng 0. Ta thường kiểm tra norm:

\[
\|\nabla J(\theta)\|_2\le\varepsilon_g.
\]

Gradient norm nhỏ cho thấy điểm hiện tại gần điểm dừng bậc nhất. Tuy nhiên:

- Trong bài toán phi lồi, điểm dừng có thể là cực tiểu cục bộ, cực đại cục bộ hoặc điểm yên ngựa.
- Gradient nhỏ có thể xuất hiện ở vùng phẳng nhưng objective vẫn chưa tốt.
- Với bài toán có ràng buộc, gradient bằng 0 không phải điều kiện đủ; cần xét KKT hoặc projected gradient.
- Với loss không trơn như L1, cần dùng subgradient hoặc điều kiện tối ưu tương ứng.

### Gradient norm theo từng thành phần

Norm tổng nhỏ có thể che một số tham số có gradient lớn nếu cách scale khác nhau. Có thể kiểm tra:

- Norm tổng.
- Norm theo layer hoặc block tham số.
- Giá trị gradient lớn nhất tuyệt đối.
- Tỷ lệ gradient bằng 0 hoặc không hữu hạn.

Với neural network, gradient của một số layer gần 0 trong khi layer khác rất lớn có thể gợi ý vanishing hoặc exploding gradients.

## 6. Thay đổi objective và thay đổi tham số

Hai tiêu chí khác thường dùng:

### Thay đổi objective tương đối

\[
\frac{|J_{k+1}-J_k|}
{\max(1,|J_k|)}
\le\varepsilon_J.
\]

Điều này kiểm tra objective đã thay đổi rất ít qua vòng lặp hay chưa. Nhưng objective gần như không đổi cũng có thể do learning rate quá nhỏ hoặc solver bị kẹt.

### Thay đổi tham số tương đối

\[
\frac{\|\theta_{k+1}-\theta_k\|_2}
{\max(1,\|\theta_k\|_2)}
\le\varepsilon_\theta.
\]

Tham số thay đổi nhỏ có thể là dấu hiệu ổn định, nhưng cũng có thể do clipping, learning rate quá nhỏ hoặc bước cập nhật bị giới hạn.

Nên xem ít nhất objective, gradient norm và parameter change cùng lúc. Không nên kết luận hội tụ chỉ từ một chỉ số.

## 7. Điều kiện tối ưu cho bài toán có ràng buộc

Với bài toán:

\[
\min_\theta J(\theta)
\quad\text{subject to}\quad
g_i(\theta)\le0,\quad h_j(\theta)=0,
\]

nghiệm có ràng buộc thường được phân tích bằng điều kiện Karush–Kuhn–Tucker (KKT), dưới các điều kiện chính quy phù hợp:

- **Primal feasibility:** các ràng buộc được thỏa.
- **Dual feasibility:** multiplier của bất đẳng thức không âm.
- **Stationarity:** gradient của Lagrangian bằng 0.
- **Complementary slackness:** multiplier nhân với slack của mỗi ràng buộc bằng 0.

Lagrangian:

\[
\mathcal L(\theta,\lambda,\nu)=
J(\theta)+\sum_i\lambda_i g_i(\theta)
+\sum_j\nu_j h_j(\theta).
\]

Với bài toán lồi và các điều kiện phù hợp, KKT có thể là điều kiện cần và đủ cho tối ưu toàn cục. Với bài toán không lồi, KKT thường chỉ là điều kiện cần cục bộ, không bảo đảm global optimum.

Nếu solver có hỗ trợ ràng buộc, cần kiểm tra constraint violation và trạng thái multiplier, không chỉ nhìn objective.

## 8. Feature scaling và chuẩn hóa

Feature có thang đo rất khác nhau có thể làm bề mặt objective bị kéo dài theo một số hướng. Ví dụ:

- Tuổi: khoảng 18–90.
- Thu nhập: hàng triệu đến hàng tỷ.
- Tỷ lệ: từ 0 đến 1.

Với gradient-based optimization, scale khác nhau khiến một learning rate chung khó phù hợp cho mọi chiều.

### Standardization

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}.
\]

Trong đó \(\mu_j,\sigma_j\) được ước lượng từ training set.

### Min-max scaling

\[
z_j=\frac{x_j-x_{j,\min}}
x_{j,\max}-x_{j,\min}.
\]

Min-max scaling cần chú ý trường hợp feature hằng số và giá trị test nằm ngoài khoảng train. Có thể dùng robust scaling khi feature có ngoại lệ lớn.

### Quy tắc tránh leakage

- Fit scaler chỉ trên training data.
- Dùng cùng scaler đã fit để transform validation/test.
- Đặt scaler trong pipeline để mỗi fold cross-validation fit preprocessing riêng.
- Không tính mean, standard deviation hoặc min/max từ toàn bộ dữ liệu trước khi chia tập.

Scaling không tự sửa dữ liệu sai, outlier nghiêm trọng hay objective được định nghĩa sai. Nó chỉ thay đổi biểu diễn số học và thang đo feature.

## 9. Conditioning và Hessian

Với objective khả vi bậc hai, Hessian:

\[
H(\theta)=\nabla^2J(\theta)
\]

mô tả độ cong cục bộ của objective.

Trong trường hợp Hessian xác định dương, condition number:

\[
\kappa(H)=\frac{\lambda_{\max}(H)}
{\lambda_{\min}(H)}.
\]

Condition number lớn nghĩa là độ cong khác nhau rất nhiều theo các hướng. Bề mặt objective có thể giống một thung lũng dài và hẹp:

- Gradient descent zig-zag giữa hai phía thung lũng.
- Learning rate đủ lớn theo hướng phẳng có thể quá lớn theo hướng dốc.
- Solver cần nhiều bước để tiến dọc theo hướng có độ cong nhỏ.

### Cách xử lý

- Scale feature.
- Dùng preconditioning nếu solver hỗ trợ.
- Chọn solver phù hợp với cấu trúc objective.
- Kiểm tra collinearity và feature dư thừa.
- Dùng regularization khi phù hợp với bài toán.

Với Hessian không xác định dương, condition number theo công thức trên không trực tiếp mô tả toàn bộ tình hình; cần xem eigenvalue âm hoặc gần 0 và cấu trúc không lồi.

## 10. Learning rate quá lớn hoặc quá nhỏ

Gradient descent cập nhật:

\[
\theta_{k+1}=\theta_k-\eta\nabla J(\theta_k),
\]

với \(\eta\) là learning rate.

### Learning rate quá lớn

Dấu hiệu:

- Objective tăng giảm thất thường.
- Loss dao động quanh vùng tối ưu.
- Tham số tăng rất lớn.
- Gradient hoặc loss thành NaN/Inf.

Cách xử lý:

- Giảm learning rate.
- Dùng line search hoặc trust-region method nếu phù hợp.
- Kiểm tra gradient có đúng hướng không.
- Kiểm tra scale dữ liệu và gradient clipping trong mô hình sâu.

### Learning rate quá nhỏ

Dấu hiệu:

- Objective giảm đều nhưng rất chậm.
- Parameter change nhỏ qua nhiều vòng.
- Gradient vẫn lớn nhưng bước cập nhật rất nhỏ.

Cách xử lý:

- Tăng learning rate có kiểm soát.
- Dùng learning-rate schedule hoặc adaptive optimizer phù hợp.
- Kiểm tra feature scale và conditioning.
- Đánh giá lại tolerance; không nhầm bước tiến nhỏ với hội tụ.

Không nên chỉ dựa trên một giá trị learning rate phổ biến. Độ phù hợp phụ thuộc objective, optimizer, batch size, kiến trúc và scale gradient.

## 11. Line search và trust region

### Line search

Line search chọn độ dài bước \(\alpha\) theo hướng tìm kiếm \(d_k\):

\[
\theta_{k+1}=\theta_k+\alpha d_k.
\]

Solver thử các giá trị \(\alpha\) để tìm bước đáp ứng điều kiện giảm objective hoặc điều kiện Wolfe. Nếu line search thất bại, có thể do:

- Hướng tìm kiếm không phải descent direction.
- Gradient không chính xác.
- Objective không hữu hạn ở các điểm thử.
- Hàm objective không đủ trơn cho giả định của solver.
- Thang đo hoặc điều kiện số quá xấu.

### Trust region

Trust-region method giới hạn bước cập nhật trong một vùng mà xấp xỉ cục bộ được xem là đáng tin:

\[
\|d\|\le\Delta.
\]

Solver so sánh mức giảm dự đoán từ mô hình xấp xỉ với mức giảm thực tế để điều chỉnh bán kính trust region.

Line search kiểm soát độ dài bước trên một hướng; trust region kiểm soát miền mà mô hình xấp xỉ được dùng. Cả hai nhằm làm bước cập nhật ổn định hơn, nhưng không thể bù cho objective hoặc gradient bị định nghĩa sai.

## 12. Chọn solver theo cấu trúc bài toán

| Solver/nhóm phương pháp | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| Gradient Descent | Objective trơn, có gradient, dữ liệu vừa hoặc full batch khả thi | Nhạy với learning rate và conditioning |
| SGD / Mini-batch SGD | Dữ liệu lớn, gradient có thể lấy từ batch | Loss theo batch dao động; cần schedule và averaging |
| Momentum / Adam | Mô hình sâu hoặc gradient có scale khác nhau | Adaptive step không bảo đảm tìm global optimum |
| L-BFGS | Objective trơn, tham số vừa/lớn, gradient đáng tin | Cần line search; nhạy với scale và gradient |
| Newton / trust region | Hessian hoặc phép nhân Hessian-vector khả thi | Chi phí curvature và bộ nhớ có thể lớn |
| Coordinate Descent | Objective có cấu trúc tách theo tọa độ, ví dụ một số bài toán tuyến tính | Tốc độ phụ thuộc tương quan feature |
| Proximal methods | Objective có thành phần không trơn như L1 | Cần proximal operator đúng |

Không có solver tốt nhất cho mọi bài toán. Hãy chọn theo tính trơn, convexity, số tham số, cấu trúc thưa, chi phí gradient/Hessian và ràng buộc.

## 13. Batch size và nhiễu gradient

Với mini-batch \(B_k\), gradient ước lượng:

\[
\hat g_k=\frac{1}{|B_k|}
\sum_{i\in B_k}\nabla_\theta\ell_i(\theta_k).
\]

Gradient batch chỉ là ước lượng của gradient toàn bộ dữ liệu. Batch nhỏ thường có variance lớn hơn; batch lớn thường tốn bộ nhớ và thời gian cho mỗi bước hơn.

### Dấu hiệu batch quá nhỏ

- Loss theo batch dao động mạnh.
- Hướng gradient thay đổi nhiều.
- Metric validation cải thiện không đều.

### Dấu hiệu batch quá lớn

- Mỗi bước cập nhật tốn nhiều thời gian.
- Cần nhiều tài nguyên bộ nhớ.
- Có thể cần điều chỉnh learning rate và lịch tối ưu.

Không nên kết luận solver không hội tụ chỉ từ loss của một batch. Cần theo dõi objective trên tập cố định hoặc moving average có ghi rõ cách tính.

## 14. Regularization và điều kiện tối ưu

Regularization thêm penalty vào objective để hạn chế độ phức tạp:

\[
J(\theta)=L(\theta)+\lambda\|\theta\|_2^2
\]

hoặc L1:

\[
J(\theta)=L(\theta)+\lambda\|\theta\|_1.
\]

### Khi regularization quá mạnh

- Tham số bị kéo về 0 quá nhiều.
- Training loss có thể cao.
- Mô hình underfit.

### Khi regularization quá yếu

- Tham số có thể rất lớn.
- Mô hình nhạy với nhiễu hoặc collinearity.
- Validation performance có thể kém ổn định.

Regularization có thể cải thiện conditioning trong một số bài toán, nhưng không phải biện pháp chữa mọi lỗi hội tụ. Với L1, objective không khả vi tại 0; cần solver hỗ trợ hoặc phương pháp proximal/subgradient phù hợp.

## 15. Dữ liệu và hàm mục tiêu có thể là nguyên nhân

Trước khi đổi solver, kiểm tra:

- Feature có NaN, Inf hoặc giá trị vượt miền dự kiến không?
- Nhãn có đúng kiểu, đúng thứ tự class và đúng encoding không?
- Target có bị lệch index so với feature không?
- Có duplicate hoặc leakage giữa train/validation không?
- Có mẫu bất khả thi theo ràng buộc nghiệp vụ không?
- Loss có phù hợp với bài toán và target không?
- Reduction là sum hay mean? Có vô tình làm scale loss thay đổi theo batch size không?
- Regularization có đang được cộng đúng hệ số và đúng phần tham số không?

### Kiểm tra shape và label mapping

Một lỗi thường gặp là target có shape \((N,1)\) trong khi API kỳ vọng vector \((N,)\), hoặc class id bị thay đổi giữa các tập. Những lỗi này có thể không gây exception nhưng làm objective tối ưu sai mục tiêu.

### Kiểm tra dữ liệu không hữu hạn

NaN/Inf trong feature, prediction, loss hoặc gradient có thể làm solver dừng ngay hoặc lan truyền qua nhiều bước. Cần tìm vị trí đầu tiên xuất hiện giá trị không hữu hạn thay vì chỉ thay chúng bằng 0 một cách tùy tiện.

## 16. Kiểm tra gradient bằng finite differences

Nếu nghi ngờ gradient tính sai, có thể so sánh gradient giải tích với xấp xỉ sai phân hữu hạn.

Với tham số \(\theta_i\):

\[
\frac{\partial J}{\partial\theta_i}
\approx
\frac{J(\theta+\epsilon e_i)-J(\theta-\epsilon e_i)}
{2\epsilon}.
\]

Trong đó \(e_i\) là vector đơn vị ở chiều \(i\), \(\epsilon\) là bước nhỏ.

Sai khác tương đối:

\[
E_i=
\frac{|g_i^{analytic}-g_i^{numeric}|}
{\max(1,|g_i^{analytic}|,|g_i^{numeric}|)}.
\]

Finite differences hữu ích để phát hiện lỗi dấu, index hoặc phép chain rule. Tuy nhiên:

- Chọn \(\epsilon\) quá nhỏ có thể bị sai số làm tròn.
- Chọn \(\epsilon\) quá lớn tạo sai số xấp xỉ.
- Kiểm tra tốn nhiều lần đánh giá objective.
- Không nên dùng thay thế cho gradient thực trong huấn luyện quy mô lớn.

Với objective stochastic, cần cố định batch và randomness trong phép kiểm tra để hai phía có thể so sánh.

## 17. Phân biệt hội tụ với overfitting và underfitting

Một mô hình có thể hội tụ hoàn toàn nhưng vẫn dự đoán kém:

### Overfitting

- Training loss tiếp tục giảm.
- Validation loss tăng hoặc không cải thiện.
- Khoảng cách train–validation lớn.

Giải pháp có thể gồm regularization, dữ liệu bổ sung, early stopping, feature selection hoặc giảm độ phức tạp.

### Underfitting

- Training loss và validation loss đều cao.
- Mô hình không biểu diễn được quan hệ cần học.
- Tăng số vòng lặp không cải thiện đáng kể.

Giải pháp có thể là feature tốt hơn, mô hình phù hợp hơn hoặc giảm regularization.

### Optimization failure

- Solver không đạt điều kiện dừng.
- Gradient còn lớn, objective dao động hoặc không hữu hạn.
- Kết quả phụ thuộc mạnh vào learning rate hoặc khởi tạo.

Giải pháp phải tập trung vào dữ liệu, scale, gradient, solver và điều kiện số.

Ba trường hợp có thể cùng xuất hiện. Cần kiểm tra cả learning curve và validation để phân biệt.

## 18. Nghiệm cục bộ, điểm yên ngựa và tính lồi

Với objective lồi, mọi cực tiểu cục bộ đều là cực tiểu toàn cục. Nếu objective lồi nghiêm ngặt, nghiệm tối ưu là duy nhất.

Với objective phi lồi, như nhiều neural network:

- Có thể có nhiều cực tiểu cục bộ.
- Có thể có điểm yên ngựa với gradient gần 0.
- Nhiều vùng phẳng hoặc thung lũng dài có thể làm tối ưu chậm.
- Khởi tạo khác nhau có thể dẫn đến nghiệm khác nhau.

Một solver dừng với gradient norm nhỏ chỉ chứng minh gần điều kiện dừng bậc nhất, không tự chứng minh global optimum.

Có thể thử nhiều khởi tạo, so sánh objective và metric, nhưng không nên chỉ chọn run có training loss thấp nhất nếu mục tiêu là generalization.

## 19. Độ ổn định qua nhiều lần chạy

Để đánh giá solver có nhạy với ngẫu nhiên hay không:

1. Cố định dữ liệu và preprocessing.
2. Chạy nhiều initialization hoặc random seeds.
3. Giữ solver settings giống nhau.
4. Lưu objective cuối, gradient norm, số vòng và trạng thái.
5. Đánh giá metric trên cùng validation set.
6. So sánh phân phối kết quả, không chỉ run tốt nhất.

Nếu một số runs hội tụ và một số runs thất bại, cần xem liệu:

- Initialization có nằm ở vùng bất lợi?
- Batch order hoặc sampling có làm gradient bất ổn?
- Objective có nhiều vùng tối ưu?
- Learning rate hoặc solver tolerance có quá nhạy?

Đối với solver tất định trên objective lồi, khác biệt lớn giữa các lần chạy có thể là dấu hiệu dữ liệu, môi trường số hoặc cấu hình chưa được giữ cố định.

## 20. Quy trình chẩn đoán theo thứ tự

Một quy trình thực tế:

1. **Xác minh mục tiêu:** kiểm tra loss, reduction, regularization, label mapping và metric.
2. **Kiểm tra dữ liệu:** NaN/Inf, outlier, feature scale, target alignment và split.
3. **Đọc solver status:** success flag, message, iteration count, function/gradient evaluations.
4. **Quan sát learning curve:** objective theo iteration và validation metric.
5. **Kiểm tra gradient:** norm, giá trị không hữu hạn và finite-difference check.
6. **Kiểm tra conditioning:** scaling, collinearity, parameter norm và nếu có thể Hessian/condition estimate.
7. **Điều chỉnh solver:** learning rate, line search, preconditioning, batch size, tolerance hoặc thuật toán.
8. **Điều chỉnh regularization/model:** nếu objective tối ưu được nhưng generalization kém.
9. **Chạy nhiều seeds:** xác nhận kết quả không phụ thuộc một lần chạy may mắn.
10. **Lưu cấu hình và kết quả:** bảo đảm có thể tái lập và so sánh.

Chỉ thay đổi một nhóm yếu tố mỗi lần nếu muốn biết thay đổi nào đã giải quyết vấn đề.

## 21. Ví dụ Python: kiểm tra hội tụ của Logistic Regression

Ví dụ dưới đây so sánh Logistic Regression không scaling với pipeline có StandardScaler. Mục tiêu là quan sát cảnh báo hội tụ, số vòng lặp và validation score. Kết quả phụ thuộc dữ liệu và phiên bản thư viện.

~~~python
import warnings

from sklearn.datasets import load_breast_cancer
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_breast_cancer(return_X_y=True)
X_train, X_valid, y_train, y_valid = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

models = {
    "unscaled": LogisticRegression(
        solver="lbfgs",
        max_iter=100,
        tol=1e-4,
        C=1.0,
    ),
    "scaled": make_pipeline(
        StandardScaler(),
        LogisticRegression(
            solver="lbfgs",
            max_iter=1000,
            tol=1e-4,
            C=1.0,
        ),
    ),
}

for name, model in models.items():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        model.fit(X_train, y_train)

    probabilities = model.predict_proba(X_valid)
    predictions = model.predict(X_valid)

    if name == "scaled":
        classifier = model.named_steps["logisticregression"]
    else:
        classifier = model

    convergence_warnings = [
        str(item.message)
        for item in caught
        if issubclass(item.category, ConvergenceWarning)
    ]

    print("Model:", name)
    print("Iterations:", classifier.n_iter_)
    print("Convergence warnings:", convergence_warnings)
    print("Validation log loss:", log_loss(y_valid, probabilities))
    print("Validation accuracy:", accuracy_score(y_valid, predictions))
~~~

Khi đọc kết quả:

- Nếu số vòng chạm max_iter và có ConvergenceWarning, solver chưa đạt điều kiện hội tụ theo cấu hình hiện tại.
- Scaling thường giúp tối ưu ổn định hơn khi feature có thang đo khác nhau.
- Nếu solver hội tụ nhưng validation log loss/accuracy kém, cần xem mô hình, feature, regularization và dữ liệu.
- Không nên chỉ tăng max_iter mà bỏ qua nguyên nhân conditioning.

## 22. Ví dụ Python: kiểm tra nghiệm và gradient với SciPy

Ví dụ dùng một quadratic objective lồi có nghiệm biết trước:

\[
J(x)=\frac12x^\top Hx-b^\top x,
\]

với \(H\) xác định dương. Gradient:

\[
\nabla J(x)=Hx-b.
\]

~~~python
import numpy as np
from scipy.optimize import minimize

H = np.array([
    [4.0, 1.0],
    [1.0, 2.0],
])
target = np.array([2.0, -1.0])
b = H @ target

def objective(x):
    return 0.5 * x @ H @ x - b @ x

def gradient(x):
    return H @ x - b

result = minimize(
    objective,
    x0=np.array([10.0, 10.0]),
    jac=gradient,
    method="BFGS",
    options={
        "gtol": 1e-9,
        "maxiter": 1000,
    },
)

print("Success:", result.success)
print("Message:", result.message)
print("Solution:", result.x)
print("Known optimum:", target)
print("Objective:", result.fun)
print("Gradient norm:", np.linalg.norm(gradient(result.x)))
print("Iterations:", result.nit)
print("Condition number:", np.linalg.cond(H))
~~~

Nghiệm đúng của quadratic này là target vì gradient bằng 0 tại target. Khi đọc kết quả, không chỉ xem success mà còn so solution với nghiệm biết trước, objective và gradient norm.

### Kiểm tra gradient bằng sai phân hữu hạn

~~~python
def finite_difference_gradient(fun, x, epsilon=1e-6):
    x = np.asarray(x, dtype=float)
    numeric = np.zeros_like(x)

    for index in range(len(x)):
        direction = np.zeros_like(x)
        direction[index] = epsilon
        numeric[index] = (
            fun(x + direction) - fun(x - direction)
        ) / (2.0 * epsilon)

    return numeric


probe = np.array([0.3, -0.7])
analytic = gradient(probe)
numeric = finite_difference_gradient(objective, probe)
relative_error = np.linalg.norm(analytic - numeric) / max(
    1.0,
    np.linalg.norm(analytic),
    np.linalg.norm(numeric),
)

print("Analytic gradient:", analytic)
print("Numeric gradient:", numeric)
print("Relative gradient error:", relative_error)
~~~

Với quadratic objective và gradient giải tích đúng, sai khác tương đối cần nhỏ ở epsilon hợp lý. Nếu sai khác lớn, kiểm tra công thức gradient, shape, dtype và scale epsilon trước khi tin kết quả solver.

## 23. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Chỉ tăng max_iter | Không sửa nguyên nhân khiến solver tiến chậm hoặc thất bại | Kiểm tra gradient, scale và conditioning |
| Xem loss giảm là đã hội tụ | Gradient hoặc constraint vẫn có thể chưa đạt | Theo dõi nhiều tiêu chí dừng |
| Xem solver success là mô hình tốt | Solver chỉ báo tiêu chí tối ưu nội bộ | Đánh giá validation/test |
| Chọn learning rate theo cảm tính | Có thể gây dao động hoặc tiến triển chậm | Theo dõi objective và thử có kiểm soát |
| Scale trước khi chia train/test | Gây leakage thống kê | Fit scaler trên train hoặc trong pipeline |
| Nhầm objective với metric | Metric không nhất thiết được solver tối ưu | Theo dõi cả objective và metric |
| Bỏ qua NaN/Inf | Làm solver dừng hoặc lan truyền lỗi số | Tìm nguồn phát sinh đầu tiên |
| Dùng gradient sai | Line search và cập nhật đi sai hướng | Gradient check bằng finite differences |
| Dùng solver không phù hợp loss | Giả định trơn/convex có thể không đúng | Chọn solver theo cấu trúc objective |
| Regularization quá mạnh | Underfit dù solver hội tụ | Tune hệ số trên validation |
| Regularization quá yếu | Tham số lớn và nghiệm nhạy | Kiểm tra norm và tune penalty |
| Chỉ báo run tốt nhất | Che giấu độ nhạy theo khởi tạo | Báo nhiều seeds và phân phối kết quả |
| Bỏ qua ràng buộc | Objective thấp nhưng nghiệm không khả thi | Kiểm tra feasibility và KKT |
| Dùng accuracy duy nhất | Che giấu thay đổi xác suất và lớp hiếm | Thêm log loss, F1 hoặc metric phù hợp |

## 24. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Phân biệt ba trường hợp

Một mô hình có training loss giảm đều, validation loss tăng và solver báo đã hội tụ.

1. Đây có phải solver failure không?
2. Hiện tượng nào có thể đang xảy ra?
3. Cần xem thêm metric nào?

### Bài 2 — Learning rate

Trong 20 vòng đầu, objective tăng giảm mạnh và đôi khi thành NaN. Gradient norm cũng rất lớn.

Nêu ba kiểm tra hoặc điều chỉnh nên thực hiện trước khi tăng số vòng lặp.

### Bài 3 — Gradient norm

Một solver dừng với gradient norm \(10^{-8}\), nhưng validation accuracy chỉ 55%.

Vì sao không thể kết luận mô hình tốt? Nêu ít nhất ba nguyên nhân có thể.

### Bài 4 — Feature scaling

Một bài toán có hai feature: tuổi từ 18 đến 80 và thu nhập từ 10.000 đến 5.000.000. Vì sao gradient descent có thể khó tối ưu? Đề xuất cách scaling mà không gây leakage.

### Bài 5 — Objective và metric

Cross-entropy tiếp tục giảm nhưng F1 không đổi qua nhiều epoch. Điều đó có nhất thiết là solver bị kẹt không? Giải thích.

### Bài 6 — Solver status

Một solver dừng vì đạt max iterations, objective vẫn giảm và gradient norm còn lớn hơn tolerance.

Có thể báo đã hội tụ không? Bạn sẽ kiểm tra và thử những gì tiếp theo?

### Bài 7 — Nghiệm có ràng buộc

Một bài toán tối ưu có ràng buộc không âm cho tham số. Solver trả objective thấp nhưng một tham số bằng -0,2.

Vì sao kết quả chưa thể được chấp nhận? Cần kiểm tra điều kiện nào?

### Gợi ý tự đối chiếu

1. Solver có thể đã hội tụ theo objective training. Training giảm nhưng validation tăng gợi ý overfitting; xem validation log loss, F1, confusion matrix và regularization.
2. Kiểm tra feature scale, NaN/Inf và gradient implementation; giảm learning rate, dùng clipping nếu gradient exploding trong neural network, hoặc thử line search/solver phù hợp.
3. Gradient nhỏ chỉ cho thấy điểm dừng bậc nhất gần đạt. Mô hình có thể underfit, loss/label mapping sai, feature kém hoặc nghiệm cục bộ không tốt cho generalization.
4. Hai feature khác thang đo lớn khiến objective bị conditioning kém. Fit StandardScaler trên train rồi áp dụng cùng scaler cho validation/test.
5. Không nhất thiết. Xác suất có thể được cải thiện mà nhãn dự đoán theo threshold không đổi; F1 là metric gián đoạn theo quyết định phân lớp.
6. Chưa nên báo hội tụ. Kiểm tra solver message, gradient, scale, objective và line search; sau đó cân nhắc scaling, learning rate, preconditioning, solver khác hoặc max_iter cao hơn nếu có bằng chứng tiến triển ổn định.
7. Nghiệm vi phạm primal feasibility nên không khả thi. Cần kiểm tra constraint violation, feasibility tolerance và điều kiện KKT; giải lại với ràng buộc được khai báo đúng.

## 25. Checklist chẩn đoán trước khi kết luận

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Objective | Loss, regularization và reduction có đúng định nghĩa không? |
| Metric | Metric có phải mục tiêu solver tối ưu trực tiếp không? |
| Data | Feature/target có NaN, Inf, sai shape hoặc lệch index không? |
| Scaling | Feature đã được scale phù hợp và không leakage chưa? |
| Solver status | Dừng do convergence, max_iter hay line search failure? |
| Gradient | Gradient norm có nhỏ và gradient có được kiểm tra không? |
| Objective change | Objective thay đổi tương đối ra sao? |
| Parameter change | Tham số có ổn định hay bị đứng do step quá nhỏ? |
| Conditioning | Có collinearity hoặc condition number lớn không? |
| Learning rate | Loss có dao động, tăng hoặc giảm quá chậm không? |
| Batch | Gradient noise có quá lớn hoặc batch quá tốn kém không? |
| Regularization | Hệ số penalty có gây underfit/overfit không? |
| Constraints | Nghiệm có thỏa feasibility và KKT phù hợp không? |
| Generalization | Validation loss/metric có cải thiện không? |
| Stability | Nhiều initialization/seeds có cho kết quả tương tự không? |
| Reproducibility | Có lưu dữ liệu, seed, solver, tolerance và phiên bản thư viện không? |

**Ghi nhớ:** Chẩn đoán hội tụ cần nhìn đồng thời trạng thái solver, objective, gradient norm, thay đổi tham số và chất lượng validation. Scaling, conditioning, learning rate, batch noise, regularization và chất lượng dữ liệu đều có thể ảnh hưởng đến quá trình tối ưu. Solver dừng không đồng nghĩa mô hình tốt; gradient nhỏ không bảo đảm global optimum; và loss giảm không tự chứng minh khả năng tổng quát hóa. Hãy xác định nguyên nhân bằng phép kiểm tra có thể tái lập rồi mới thay đổi solver hoặc cấu hình.
