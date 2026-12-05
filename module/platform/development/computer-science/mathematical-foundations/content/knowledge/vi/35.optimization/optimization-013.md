# Điều chuẩn và đánh đổi giữa độ khớp với độ ổn định

Trong **Computer Science Mathematical Foundations**, một mô hình tối ưu thường được xây dựng để khớp dữ liệu hoặc giảm một hàm chi phí. Nếu chỉ tìm cách làm sai số trên dữ liệu huấn luyện nhỏ nhất, mô hình có thể trở nên quá phức tạp, nhạy với nhiễu và thay đổi mạnh khi dữ liệu đầu vào thay đổi một chút. Ngược lại, mô hình quá đơn giản hoặc bị ràng buộc quá mạnh có thể không mô tả được cấu trúc thật của dữ liệu.

**Điều chuẩn** (regularization) là cách bổ sung một hình phạt hoặc ràng buộc để kiểm soát độ phức tạp, độ lớn hay độ biến thiên của nghiệm. Nó tạo ra sự đánh đổi giữa độ khớp với dữ liệu và tính ổn định của mô hình. Một mức điều chuẩn phù hợp có thể cải thiện khả năng tổng quát hóa và giảm độ nhạy với nhiễu; điều chuẩn quá mạnh có thể làm mô hình thiên lệch và khớp kém.

Bài học xây dựng hàm mục tiêu có điều chuẩn, giải thích đánh đổi bias–variance, so sánh L1, L2 và Elastic Net, phân tích ảnh hưởng đến độ cong và điều kiện số của bài toán, rồi trình bày cách chọn hệ số điều chuẩn trong các ứng dụng tính toán.

## 1. Độ khớp và độ phức tạp của mô hình

Giả sử dữ liệu gồm các cặp đầu vào và đầu ra:

\[
\mathcal D=\{(x_i,y_i)\}_{i=1}^{n}.
\]

Một mô hình có tham số \(\theta\) dự đoán:

\[
\hat y_i=f_\theta(x_i).
\]

**Hàm mất mát** (loss function) đo mức sai khác giữa dự đoán và giá trị quan sát. Ví dụ với hồi quy bình phương tối thiểu:

\[
L_{\text{train}}(\theta)
=
\frac{1}{2n}\sum_{i=1}^{n}
(f_\theta(x_i)-y_i)^2.
\]

Tối thiểu hóa hàm mất mát huấn luyện làm mô hình khớp tốt hơn với mẫu đã quan sát. Tuy nhiên, độ khớp trên mẫu không đồng nghĩa với khả năng dự đoán tốt trên dữ liệu mới.

Một mô hình có quá nhiều bậc tự do có thể ghi nhớ cả nhiễu ngẫu nhiên. Hiện tượng này gọi là **quá khớp** (overfitting). Mô hình quá đơn giản có thể không nắm được quan hệ thật, dẫn đến **khớp thiếu** (underfitting).

Điều chuẩn đưa thêm thông tin về cấu trúc mong muốn của nghiệm, chẳng hạn tham số không quá lớn, ít tham số khác 0 hoặc hàm dự đoán biến thiên trơn.

## 2. Hàm mục tiêu có điều chuẩn

Một dạng tổng quát là:

\[
\boxed{
J(\theta)=L_{\text{data}}(\theta)+\lambda R(\theta)
}
\]

Trong đó:

- \(L_{\text{data}}(\theta)\) đo độ khớp với dữ liệu.
- \(R(\theta)\) là **hàm điều chuẩn** (regularizer), đo độ phức tạp hoặc đặc tính muốn hạn chế.
- \(\lambda\geq0\) là **hệ số điều chuẩn** (regularization strength), quyết định mức phạt.

Nghiệm tối ưu:

\[
\theta^*=\arg\min_\theta J(\theta).
\]

Khi \(\lambda=0\), ta chỉ tối thiểu hóa mất mát dữ liệu. Khi \(\lambda\) tăng, nghiệm phải cân bằng mạnh hơn giữa độ khớp và hình phạt.

Cần chú ý quy ước chuẩn hóa hàm mất mát. Một số tài liệu dùng tổng sai số, số khác dùng trung bình sai số. Vì vậy, cùng một con số \(\lambda\) có thể tạo mức điều chuẩn khác nhau nếu hệ số \(1/n\) thay đổi.

## 3. Điều chuẩn dưới dạng ràng buộc

Điều chuẩn có thể được viết dưới dạng bài toán tối ưu có ràng buộc:

\[
\min_\theta L_{\text{data}}(\theta)
\quad\text{với}\quad R(\theta)\leq c.
\]

Ta giới hạn nghiệm trong một miền có độ phức tạp cho phép. Trong các điều kiện thích hợp của tối ưu lồi, bài toán phạt:

\[
\min_\theta L_{\text{data}}(\theta)+\lambda R(\theta)
\]

liên hệ với bài toán ràng buộc qua nhân tử Lagrange \(\lambda\). Khi đó, tăng \(\lambda\) thường tương ứng với việc siết chặt mức phạt hoặc giới hạn độ lớn của nghiệm.

Không phải mọi bài toán hay mọi giá trị tham số đều có một ánh xạ một-một đơn giản giữa \(c\) và \(\lambda\). Cách biểu diễn phạt và cách biểu diễn ràng buộc có thể thuận tiện khác nhau tùy bài toán.

## 4. Đánh đổi giữa độ khớp và độ ổn định

Một mô hình có thể đạt sai số huấn luyện rất thấp nhưng thay đổi mạnh khi thay một vài điểm dữ liệu. Mô hình khác có thể chấp nhận sai số huấn luyện lớn hơn một chút nhưng tạo ra dự đoán ổn định hơn trên các mẫu mới.

Ta có thể nhìn sự đánh đổi qua hai mục tiêu:

- **Độ khớp:** mô hình giải thích dữ liệu quan sát tốt đến đâu.
- **Độ ổn định:** nghiệm hoặc dự đoán thay đổi bao nhiêu khi dữ liệu, nhiễu hoặc điều kiện tính toán thay đổi nhẹ.

Điều chuẩn thường làm giảm độ tự do của mô hình. Điều này có thể giảm phương sai của dự đoán và cải thiện tổng quát hóa, nhưng thường làm tăng sai lệch do mô hình bị hạn chế.

Độ ổn định không chỉ có một nghĩa. Trong bài học này, cần phân biệt:

1. **Ổn định thống kê:** mô hình ít thay đổi khi mẫu huấn luyện thay đổi.
2. **Ổn định số:** nghiệm ít nhạy với sai số làm tròn hoặc nhiễu số trong phép tính.
3. **Ổn định dự đoán:** đầu ra thay đổi có kiểm soát khi đầu vào thay đổi nhỏ.

Một loại điều chuẩn có thể cải thiện một khía cạnh mà không bảo đảm mọi khía cạnh đều tốt hơn.

## 5. Đánh đổi bias–variance

Trong hồi quy với mất mát bình phương, sai số dự đoán kỳ vọng tại một điểm có thể phân rã thành:

\[
\mathbb E[(\hat f(x)-Y)^2]
=
\operatorname{Bias}(\hat f(x))^2
+\operatorname{Var}(\hat f(x))
+\sigma^2,
\]

với giả định đáp ứng mới \(Y=f(x)+\varepsilon\), nhiễu kiểm tra độc lập với mẫu huấn luyện, có kỳ vọng 0 và phương sai \(\sigma^2\); kỳ vọng được lấy theo các mẫu huấn luyện và nhiễu kiểm tra. Nếu chỉ xét sai số ước lượng hàm thật \(f(x)\), số hạng nhiễu \(\sigma^2\) không xuất hiện.

- **Bias (độ chệch):** sai khác có hệ thống giữa dự đoán trung bình của mô hình và hàm thật.
- **Variance (phương sai):** mức biến thiên của dự đoán khi thay đổi mẫu huấn luyện.
- \(\sigma^2\): phương sai nhiễu không thể loại bỏ bằng cách chỉ thay đổi mô hình.

Điều chuẩn mạnh hơn thường làm mô hình ít linh hoạt hơn, giảm variance nhưng có thể tăng bias. Điều chuẩn yếu hơn có thể giảm bias nhưng làm variance tăng.

Mục tiêu không phải làm bias hoặc variance riêng lẻ bằng 0 trong mọi trường hợp. Ta tìm sự cân bằng để giảm sai số tổng thể trên dữ liệu chưa thấy.

## 6. Điều chuẩn L2: Ridge và weight decay

Điều chuẩn L2 phạt tổng bình phương các tham số:

\[
\boxed{
R_2(\theta)=\frac12\|\theta\|_2^2
=\frac12\sum_{j=1}^{d}\theta_j^2
}.
\]

Hàm mục tiêu:

\[
J(\theta)=L_{\text{data}}(\theta)
+\frac{\lambda}{2}\|\theta\|_2^2.
\]

Gradient của phần phạt:

\[
\nabla_\theta\frac{\lambda}{2}\|\theta\|_2^2
=\lambda\theta.
\]

Trong hồi quy tuyến tính, cách làm này thường được gọi là **Ridge regression**. Trong huấn luyện mạng nơ-ron, dạng phạt L2 trên trọng số thường được gọi là **weight decay**, dù chi tiết cập nhật của một số bộ tối ưu thích nghi có thể khác cách co trọng số trực tiếp.

L2 kéo các hệ số về gần 0 một cách liên tục, nhưng thông thường không làm chúng bằng 0 chính xác. Nó hữu ích khi nhiều đặc trưng cùng đóng góp và ta muốn tránh hệ số quá lớn.

Thông thường, hệ số chệch (intercept) không bị phạt, trừ khi bài toán nêu rõ điều ngược lại. Nếu phạt intercept, mô hình còn bị kéo dự đoán nền về 0, điều có thể không phù hợp.

## 7. Ví dụ tính nghiệm Ridge một biến

Xét mô hình:

\[
\hat y=\theta x
\]

với dữ liệu:

\[
(x_1,y_1)=(1,2),\qquad
(x_2,y_2)=(2,4).
\]

Dùng hàm mục tiêu:

\[
J(\theta)
=
\frac12\sum_{i=1}^{2}(y_i-\theta x_i)^2
+\frac{\lambda}{2}\theta^2.
\]

Lấy đạo hàm và cho bằng 0:

\[
-\sum_i x_i(y_i-\theta x_i)+\lambda\theta=0.
\]

Suy ra:

\[
\boxed{
\theta^*=
\frac{\sum_i x_i y_i}
{\sum_i x_i^2+\lambda}
}.
\]

Với dữ liệu đã cho:

\[
\sum_i x_i y_i=1\cdot2+2\cdot4=10,
\qquad
\sum_i x_i^2=1+4=5.
\]

- Nếu \(\lambda=0\), \(\theta^*=10/5=2\), mô hình khớp chính xác hai điểm.
- Nếu \(\lambda=5\), \(\theta^*=10/(5+5)=1\), hệ số bị co về 0.

Khi \(\theta=1\), sai số huấn luyện tăng vì dự đoán là 1 và 2 thay vì 2 và 4. Đổi lại, hình phạt hạn chế độ lớn hệ số. Ví dụ này minh họa rõ điều chuẩn đánh đổi độ khớp với mức độ phức tạp của nghiệm.

## 8. Nghiệm Ridge dạng ma trận

Với hồi quy tuyến tính:

\[
\hat y=X\theta,
\]

và hàm mục tiêu:

\[
J(\theta)=
\frac{1}{2n}\|X\theta-y\|_2^2
+\frac{\lambda}{2}\|\theta\|_2^2,
\]

điều kiện gradient bằng 0 cho:

\[
\frac{1}{n}X^T(X\theta-y)+\lambda\theta=0.
\]

Do đó:

\[
\boxed{
\theta^*=
\left(\frac{X^TX}{n}+\lambda I\right)^{-1}
\frac{X^Ty}{n}
}
\]

khi ma trận cần nghịch đảo khả nghịch. Công thức này giả sử mọi thành phần của \(\theta\) đều được phạt L2. Với \(\lambda>0\), ma trận \(\frac{X^TX}{n}+\lambda I\) xác định dương, nên khả nghịch ngay cả khi các cột của \(X\) phụ thuộc tuyến tính. Nếu mô hình có intercept không bị phạt, cần dùng ma trận phạt có cấu trúc tương ứng và kiểm tra riêng điều kiện khả nghịch.

Trong thực hành số, thường giải hệ tuyến tính thay vì tính nghịch đảo tường minh. Cách giải bằng phân rã Cholesky hoặc phương pháp ổn định khác thường phù hợp hơn về độ chính xác và chi phí.

## 9. Điều chuẩn L1: Lasso

Điều chuẩn L1 phạt tổng trị tuyệt đối:

\[
\boxed{
R_1(\theta)=\|\theta\|_1
=\sum_{j=1}^{d}|\theta_j|
}.
\]

Hàm mục tiêu:

\[
J(\theta)=L_{\text{data}}(\theta)+\lambda\|\theta\|_1.
\]

L1 có một đặc điểm quan trọng: nghiệm tối ưu có thể có một số hệ số bằng 0 chính xác. Vì vậy, **Lasso** vừa điều chuẩn vừa thực hiện lựa chọn đặc trưng (feature selection) trong một số bài toán.

Hàm trị tuyệt đối không khả vi tại 0. Khi tối ưu, ta dùng đạo hàm dưới (subgradient) hoặc các thuật toán chuyên biệt như coordinate descent và proximal gradient.

Trong trường hợp một biến đơn giản:

\[
\min_\theta
\frac12(\theta-z)^2+\lambda|\theta|,
\]

nghiệm là phép co ngưỡng mềm:

\[
\boxed{
\theta^*=
\operatorname{sign}(z)\max(|z|-\lambda,0)
}.
\]

Nếu \(|z|\leq\lambda\), nghiệm bằng 0. Nếu \(|z|>\lambda\), độ lớn nghiệm giảm đi \(\lambda\). Đây là lý do L1 tạo được nghiệm thưa.

## 10. So sánh L1 và L2

| Đặc điểm | L1 (Lasso) | L2 (Ridge) |
|---|---|---|
| Hàm phạt | \(\sum_j|\theta_j|\) | \(\frac12\sum_j\theta_j^2\) |
| Hành vi hệ số | Có thể đưa một số hệ số về 0 chính xác | Thường co hệ số về gần 0 |
| Kết quả | Nghiệm có thể thưa | Hệ số thường nhỏ nhưng vẫn khác 0 |
| Tối ưu | Không khả vi tại 0 | Khả vi và trơn |
| Khi phù hợp | Muốn chọn một tập đặc trưng nhỏ | Muốn co nhiều hệ số, nhất là khi đặc trưng tương quan |
| Hạn chế | Có thể chọn một đặc trưng trong nhóm tương quan theo cách không ổn định | Không tự tạo lựa chọn đặc trưng chính xác |

Không có loại nào tốt nhất cho mọi dữ liệu. Nếu nhiều đặc trưng tương quan mạnh, Lasso có thể chọn một trong số chúng và lựa chọn có thể thay đổi giữa các mẫu. Ridge thường phân bổ trọng số giữa các đặc trưng tương quan ổn định hơn, nhưng không loại bỏ chúng.

## 11. Elastic Net

**Elastic Net** kết hợp L1 và L2:

\[
\boxed{
J(\theta)=L_{\text{data}}(\theta)
+\lambda_1\|\theta\|_1
+\frac{\lambda_2}{2}\|\theta\|_2^2
}.
\]

L1 khuyến khích nghiệm thưa; L2 co hệ số và có thể giúp xử lý nhóm đặc trưng tương quan. Hai hệ số \(\lambda_1,\lambda_2\) điều khiển mức đóng góp của từng loại phạt.

Elastic Net hữu ích khi ta vừa muốn giảm số đặc trưng, vừa muốn tránh hành vi chọn một đặc trưng tùy ý trong nhóm có tương quan cao. Việc lựa chọn vẫn cần được đánh giá trên dữ liệu kiểm tra hoặc qua kiểm định chéo.

## 12. Điều chuẩn trơn và Tikhonov

Không phải lúc nào độ phức tạp cũng được đo bằng độ lớn của vector tham số. Với một hàm cần ước lượng \(f\), ta có thể phạt mức biến thiên:

\[
R(f)=\int_a^b |f'(x)|^2\,dx.
\]

Hàm mục tiêu:

\[
J(f)=L_{\text{data}}(f)
+\lambda\int_a^b |f'(x)|^2\,dx.
\]

Hình phạt này khuyến khích nghiệm thay đổi trơn hơn trên miền xét. Các biến thể có thể phạt đạo hàm bậc hai để hạn chế độ cong.

Trong bài toán nghịch đảo tuyến tính \(Ax\approx b\), **điều chuẩn Tikhonov** thường có dạng:

\[
\boxed{
\min_x \|Ax-b\|_2^2+\lambda\|Lx\|_2^2
}.
\]

Ma trận \(L\) xác định đặc tính muốn hạn chế. Nếu \(L=I\), ta phạt độ lớn nghiệm; nếu \(L\) là toán tử sai phân, ta có thể phạt sự thay đổi giữa các thành phần kề nhau.

Điều chuẩn trơn hữu ích khi dữ liệu nhiễu nhưng ta kỳ vọng tín hiệu thật biến thiên chậm hoặc có cấu trúc trơn.

## 13. Điều chuẩn và độ ổn định của nghiệm

Một bài toán có nhiều nghiệm gần tương đương về mất mát dữ liệu có thể rất nhạy: thay một ít dữ liệu có thể khiến nghiệm tối ưu chuyển sang vùng tham số khác xa. Điều chuẩn có thể làm hàm mục tiêu có độ cong tốt hơn quanh nghiệm và hạn chế sự dịch chuyển đó.

Xét hàm mất mát lồi hai lần khả vi có Hessian:

\[
H_L(\theta)=\nabla^2 L_{\text{data}}(\theta).
\]

Với điều chuẩn L2:

\[
J(\theta)=L_{\text{data}}(\theta)
+\frac{\lambda}{2}\|\theta\|_2^2,
\]

ta có:

\[
\boxed{
\nabla^2J(\theta)=H_L(\theta)+\lambda I
}.
\]

Nếu \(L_{\text{data}}\) lồi, các trị riêng của Hessian không âm. Thêm \(\lambda I\) với \(\lambda>0\) nâng các trị riêng lên ít nhất \(\lambda\), làm hàm mục tiêu **lồi mạnh** (strongly convex) theo các giả định tương ứng. Lồi mạnh bảo đảm nghiệm tối ưu duy nhất trên miền lồi nếu nghiệm tồn tại.

Đây là một nguồn ổn định quan trọng: hàm mục tiêu có một nghiệm được xác định rõ hơn, thay vì một vùng phẳng gồm nhiều nghiệm gần như tương đương.

## 14. Điều kiện số và tính ổn định số

Với bài toán bình phương tối thiểu, ma trận \(X^TX\) có thể gần suy biến khi các đặc trưng phụ thuộc tuyến tính hoặc gần phụ thuộc tuyến tính. Khi đó, nghiệm có thể rất nhạy với nhiễu trong dữ liệu hoặc sai số số học.

Ridge thay ma trận Hessian chuẩn hóa bằng:

\[
\frac{X^TX}{n}+\lambda I.
\]

Nếu trị riêng của \(\frac{X^TX}{n}\) nằm trong đoạn \([\mu_{\min},\mu_{\max}]\), với \(\mu_{\min}\geq0\), thì số điều kiện theo chuẩn phổ của ma trận đã điều chuẩn là:

\[
\boxed{
\kappa=
\frac{\mu_{\max}+\lambda}
{\mu_{\min}+\lambda}
}.
\]

Khi \(\mu_{\min}\) rất nhỏ, thêm \(\lambda>0\) làm mẫu số lớn hơn và thường cải thiện số điều kiện. Tuy nhiên, nếu \(\lambda\) quá lớn, nghiệm bị co mạnh và sai lệch mô hình tăng.

Điều chuẩn cải thiện điều kiện số của hệ tuyến tính trong trường hợp này, nhưng không thay thế việc chọn thuật toán giải ổn định, chuẩn hóa dữ liệu hoặc kiểm tra chất lượng phép đo.

## 15. Định lượng độ nhạy của nghiệm

Một trực giác hữu ích là: nếu hàm mục tiêu có độ lồi mạnh \(m>0\), nghiệm tối ưu ít nhạy hơn với một nhiễu nhỏ trong gradient.

Giả sử \(F\) là \(m\)-strongly convex, có nghiệm \(\theta^*\), và một bài toán bị nhiễu có gradient \(\nabla\widetilde F\) thỏa:

\[
\|\nabla\widetilde F(\theta)-\nabla F(\theta)\|
\leq\varepsilon
\]

trong vùng đang xét. Giả sử hai hàm khả vi, hai nghiệm tối ưu đều nằm bên trong miền, nên gradient tại nghiệm bằng 0. Khi đó, từ tính lồi mạnh của \(F\) và chặn nhiễu gradient tại \(\widetilde\theta^*\), ta có thể suy ra:

\[
\boxed{
\|\widetilde\theta^*-\theta^*\|
\leq\frac{\varepsilon}{m}
}.
\]

Ý nghĩa là khi độ lồi mạnh \(m\) lớn hơn, cùng một mức nhiễu gradient có thể gây dịch chuyển nghiệm nhỏ hơn. Với điều chuẩn L2, \(\lambda\) thường đóng góp ít nhất \(\lambda\) vào mức lồi mạnh nếu phần mất mát lồi.

Đây là một kết quả về độ nhạy của nghiệm dưới các giả định cụ thể, không phải bảo đảm rằng mọi loại nhiễu dữ liệu hoặc mọi mô hình đều ổn định chỉ nhờ tăng \(\lambda\).

## 16. Chọn hệ số điều chuẩn

Hệ số \(\lambda\) thường được chọn bằng cách đánh giá khả năng dự đoán trên dữ liệu không dùng để khớp tham số.

Một quy trình phổ biến:

1. Chia dữ liệu thành tập huấn luyện và tập kiểm tra; nếu dữ liệu ít, dùng kiểm định chéo trên phần huấn luyện.
2. Chọn một dải giá trị \(\lambda\), thường trải trên nhiều bậc độ lớn theo thang logarit.
3. Với từng giá trị, huấn luyện mô hình trên các fold huấn luyện.
4. Đánh giá mất mát trên fold xác thực tương ứng.
5. Chọn \(\lambda\) có hiệu năng xác thực phù hợp với mục tiêu.
6. Huấn luyện lại trên toàn bộ tập huấn luyện với giá trị đã chọn.
7. Chỉ dùng tập kiểm tra cuối cùng để ước lượng hiệu năng tổng quát hóa sau khi đã chốt lựa chọn.

Không nên chọn \(\lambda\) bằng cách xem đi xem lại tập kiểm tra cuối cùng, vì như vậy thông tin từ tập kiểm tra đã tham gia vào quá trình lựa chọn mô hình.

## 17. Chuẩn hóa đặc trưng và lựa chọn intercept

Độ lớn hệ số phụ thuộc đơn vị đo của đặc trưng. Nếu một đặc trưng đo bằng mili giây và một đặc trưng đo bằng giây, cùng một thay đổi thực tế có thể tương ứng với hệ số có độ lớn rất khác.

Vì L1 và L2 phạt trực tiếp hệ số, nên thường cần chuẩn hóa hoặc chuẩn hóa tỷ lệ đặc trưng trước khi điều chuẩn. Các tham số chuẩn hóa phải được tính chỉ trên tập huấn luyện của từng fold để tránh rò rỉ dữ liệu.

Intercept thường được để ngoài hình phạt. Nếu không, mô hình có thể bị kéo về dự đoán 0 khi mọi đặc trưng bằng 0, dù giá trị nền thực tế khác 0. Quyết định này phụ thuộc cách mô hình hóa và cần được ghi rõ.

## 18. Các cách điều chuẩn khác

Ngoài L1, L2 và điều chuẩn trơn, còn có những cách hạn chế độ phức tạp:

- **Early stopping:** dừng huấn luyện khi hiệu năng trên tập xác thực không còn cải thiện; số bước huấn luyện đóng vai trò một dạng kiểm soát độ phức tạp.
- **Dropout:** trong một số mạng nơ-ron, ngẫu nhiên bỏ các đơn vị trong lúc huấn luyện để giảm sự phụ thuộc quá mức vào một nhóm kích hoạt.
- **Data augmentation:** tạo các biến thể dữ liệu hợp lệ nhằm khuyến khích mô hình bất biến với những biến đổi phù hợp.
- **Giới hạn chuẩn:** ràng buộc \(\|\theta\|\) hoặc chuẩn của gradient trong một miền cho phép.
- **Điều chuẩn cấu trúc:** phạt số lượng nhóm tham số hoạt động hoặc sự khác biệt giữa các tham số liên quan.

Các kỹ thuật này có cơ chế khác nhau. Không nên xem chúng là tương đương toán học trong mọi bài toán; cần chọn theo cấu trúc dữ liệu, mô hình và mục tiêu ổn định.

## 19. Ví dụ ứng dụng: hồi quy với các đặc trưng tương quan

Giả sử ta dự đoán thời gian xử lý từ hai đặc trưng: số phần tử và tổng kích thước dữ liệu. Hai đặc trưng này có thể tương quan mạnh vì dữ liệu nhiều phần tử thường có tổng kích thước lớn.

Nếu chỉ tối thiểu hóa sai số bình phương, nhiều cặp hệ số khác nhau có thể tạo dự đoán gần giống nhau. Khi dữ liệu huấn luyện thay đổi, hệ số của từng đặc trưng có thể dao động đáng kể.

- Ridge co cả hai hệ số, thường phân bổ ảnh hưởng giữa hai đặc trưng tương quan.
- Lasso có thể đặt một hệ số bằng 0, tạo mô hình gọn hơn nhưng lựa chọn đặc trưng có thể thay đổi giữa các mẫu.
- Elastic Net kết hợp tính thưa của L1 với khả năng co nhóm tương quan của L2.

Ta nên so sánh các mô hình bằng kiểm định chéo, theo dõi cả sai số xác thực lẫn độ biến thiên của hệ số giữa các fold. Nếu mục tiêu là giải thích ảnh hưởng nhân quả, điều chuẩn không tự giải quyết được vấn đề nhiễu gây nhiễu hoặc thiết kế quan sát; cần mô hình và giả định nhân quả riêng.

## 20. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Nghĩ điều chuẩn luôn làm sai số kiểm tra giảm | Điều chuẩn quá mạnh có thể gây khớp thiếu; phải chọn mức phạt bằng xác thực. |
| Chỉ nhìn sai số huấn luyện để chọn \(\lambda\) | Cần đánh giá trên dữ liệu xác thực chưa dùng để khớp tham số. |
| Đồng nhất L1 và L2 | L1 có thể tạo hệ số bằng 0; L2 thường co hệ số nhưng không triệt tiêu chính xác. |
| Cho rằng Ridge luôn loại bỏ đặc trưng | Ridge thường giữ tất cả hệ số, chỉ làm chúng nhỏ hơn. |
| Bỏ qua đơn vị đo của đặc trưng | Cần cân nhắc chuẩn hóa trước khi phạt hệ số. |
| Phạt intercept theo mặc định | Thường để intercept không bị phạt, trừ khi mô hình yêu cầu. |
| Cho rằng điều chuẩn làm dữ liệu bớt nhiễu | Nó kiểm soát nghiệm hoặc mô hình; không sửa dữ liệu gốc hay thiên lệch lấy mẫu. |
| Xem điều chuẩn L2 luôn làm bài toán có nghiệm duy nhất | Kết luận cần các giả định về miền, hàm mất mát và \(\lambda>0\). |
| Nhầm cải thiện điều kiện số với cải thiện độ chính xác mô hình | Hệ phương trình có thể dễ giải hơn nhưng nghiệm vẫn có bias cao nếu phạt quá mạnh. |
| Chọn \(\lambda\) trên tập kiểm tra cuối cùng | Việc đó gây rò rỉ thông tin và làm đánh giá kiểm tra lạc quan. |
| Coi dropout, early stopping và L2 là cùng một phép phạt | Chúng là các cơ chế điều chuẩn khác nhau. |

## 21. Tự kiểm tra

**Câu 1.** Hàm mục tiêu điều chuẩn có dạng tổng quát nào?

**Gợi ý:** \(J(\theta)=L_{\text{data}}(\theta)+\lambda R(\theta)\).

**Câu 2.** Vì sao chỉ tối thiểu hóa sai số huấn luyện có thể gây quá khớp?

**Gợi ý:** Mô hình có thể ghi nhớ nhiễu và đặc điểm riêng của mẫu huấn luyện.

**Câu 3.** Điều chuẩn L2 tác động lên hệ số như thế nào?

**Gợi ý:** Nó phạt bình phương độ lớn và thường co các hệ số về gần 0.

**Câu 4.** Vì sao L1 có thể tạo nghiệm thưa?

**Gợi ý:** Hàm trị tuyệt đối có điểm gãy tại 0; nghiệm tối ưu có thể nằm chính xác ở 0.

**Câu 5.** Khi nào Elastic Net có thể hữu ích?

**Gợi ý:** Khi vừa muốn lựa chọn đặc trưng, vừa muốn xử lý nhóm đặc trưng tương quan.

**Câu 6.** Bias và variance thay đổi ra sao khi tăng điều chuẩn?

**Gợi ý:** Thường bias tăng và variance giảm, nhưng mức thay đổi phụ thuộc mô hình và dữ liệu.

**Câu 7.** Vì sao Ridge có thể cải thiện điều kiện số của bài toán bình phương tối thiểu?

**Gợi ý:** Hessian được cộng thêm \(\lambda I\), làm các trị riêng tăng ít nhất \(\lambda\).

**Câu 8.** Vì sao phải chọn \(\lambda\) bằng dữ liệu xác thực?

**Gợi ý:** Để ước lượng khả năng tổng quát hóa và tránh chọn mức phạt chỉ vì khớp tốt với mẫu huấn luyện.

**Câu 9.** Điều chuẩn có sửa được sai lệch do mẫu không đại diện không?

**Gợi ý:** Không. Nó kiểm soát độ phức tạp của nghiệm, còn sai lệch lấy mẫu cần được xử lý bằng thiết kế dữ liệu và mô hình phù hợp.

## 22. Kết nối với các chủ đề tiếp theo

Điều chuẩn bổ sung một tiêu chí về độ phức tạp hoặc cấu trúc vào bài toán tối ưu. L1 tạo tính thưa, L2 co hệ số và thường cải thiện điều kiện số, còn Elastic Net kết hợp hai cơ chế. Những lựa chọn này làm thay đổi sự cân bằng giữa sai số khớp dữ liệu, bias, variance và độ nhạy của nghiệm.

Trong khoa học máy tính, điều chuẩn xuất hiện trong hồi quy, học máy, bài toán nghịch đảo, xử lý tín hiệu và tối ưu mạng nơ-ron. Khi xây dựng mô hình, hãy xác định rõ đại lượng cần ổn định, chọn hàm phạt phù hợp, chuẩn hóa đặc trưng khi cần và dùng dữ liệu xác thực để chọn cường độ điều chuẩn.
