
# Underfitting, overfitting và độ phức tạp giả thuyết

Một mô hình học máy cần làm tốt trên dữ liệu chưa từng xuất hiện trong quá trình huấn luyện. Khả năng đó được gọi là **khả năng khái quát hóa** (*generalization*). Một mô hình có thể đạt lỗi huấn luyện rất thấp nhưng dự đoán kém trên dữ liệu mới; ngược lại, một mô hình quá đơn giản có thể không học được quy luật chính ngay cả trên dữ liệu huấn luyện.

Hai tình huống này tương ứng với **overfitting** và **underfitting**. Chúng có liên hệ chặt chẽ với **độ phức tạp của giả thuyết** (*hypothesis complexity*): tập hợp các hàm mà thuật toán có thể chọn để ánh xạ đầu vào sang đầu ra. Khi tập giả thuyết quá hạn chế, mô hình dễ bỏ sót cấu trúc của dữ liệu. Khi tập giả thuyết quá linh hoạt so với lượng và chất lượng dữ liệu, mô hình có thể học cả nhiễu và những chi tiết ngẫu nhiên của mẫu huấn luyện.

Bài học thuộc chương **Khả năng khái quát** của module **AI_MACHINE_LEARNING**. Ta sẽ xem cách nhận diện hai dạng sai lệch, hiểu vai trò của độ phức tạp, dùng validation và learning curves để lựa chọn mô hình, rồi kiểm soát độ phức tạp bằng regularization và quy trình đánh giá đúng cách.

Các ví dụ số trong bài là dữ liệu minh họa. Kết quả thực tế phụ thuộc dữ liệu, cách chia tập, metric và giả định của bài toán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khả năng khái quát hóa và phân biệt lỗi huấn luyện với lỗi trên dữ liệu mới.
2. Nhận diện underfitting, overfitting và dấu hiệu của từng trường hợp.
3. Giải thích mối liên hệ giữa độ phức tạp giả thuyết, bias và variance.
4. Phân tích learning curves để xác định mô hình đang thiếu năng lực hay đang quá khớp.
5. Điều chỉnh độ phức tạp bằng lựa chọn mô hình, regularization, dữ liệu và đặc trưng.
6. Sử dụng train/validation/test và cross-validation đúng vai trò.
7. Tránh data leakage và tránh dùng test set để tinh chỉnh mô hình.
8. Xây dựng quy trình lựa chọn mô hình dựa trên chất lượng dự đoán ngoài mẫu và chi phí triển khai.

## 1. Khả năng khái quát hóa

### 1.1. Mục tiêu không chỉ là ghi nhớ dữ liệu huấn luyện

Giả sử dữ liệu được sinh từ một phân phối chưa biết \(P(X,Y)\). Ta quan sát mẫu huấn luyện:

\[
D_{\text{train}}=\{(x_i,y_i)\}_{i=1}^{n}.
\]

Thuật toán học một hàm dự đoán \(f\) từ một tập giả thuyết \(\mathcal H\):

\[
f\in\mathcal H,\qquad \hat y=f(x).
\]

Với hàm mất mát \(L(y,f(x))\), **rủi ro tổng thể** (*population risk*) là:

\[
R(f)=\mathbb E_{(X,Y)\sim P}
\left[L(Y,f(X))\right].
\]

Đây là lỗi kỳ vọng trên phân phối dữ liệu mục tiêu. Ta không biết trực tiếp \(P\), nên không thể tính chính xác \(R(f)\) chỉ từ dữ liệu hữu hạn. Thay vào đó, ta ước lượng bằng lỗi thực nghiệm trên một tập dữ liệu:

\[
\hat R_{\text{train}}(f)
=\frac{1}{n}\sum_{i=1}^{n}L(y_i,f(x_i)).
\]

Mục tiêu học máy là tìm mô hình có rủi ro tổng thể thấp. Lỗi huấn luyện chỉ là một ước lượng dựa trên các mẫu đã dùng để học; nó thường lạc quan hơn lỗi trên dữ liệu độc lập chưa được dùng để fit.

### 1.2. Generalization gap

Khi có tập validation hoặc test độc lập, ta có thể ước lượng lỗi ngoài mẫu:

\[
\hat R_{\text{eval}}(f)
=\frac{1}{m}\sum_{j=1}^{m}L(y_j,f(x_j)).
\]

Hiệu giữa lỗi đánh giá và lỗi huấn luyện được gọi là **generalization gap**:

\[
\boxed{
G=\hat R_{\text{eval}}(f)-\hat R_{\text{train}}(f).
}
\]

Nếu \(G\) lớn và dương, mô hình làm tốt trên dữ liệu đã học nhưng kém hơn đáng kể trên dữ liệu mới; đây là một dấu hiệu của overfitting. Nếu cả hai lỗi đều cao, mô hình có thể đang underfit, dữ liệu có vấn đề hoặc bài toán có mức nhiễu cao. Gap nhỏ không tự động chứng minh mô hình tốt: cả hai lỗi có thể cùng cao.

Không nên xem một con số gap là kết luận tuyệt đối. Nó phụ thuộc cách chia dữ liệu, kích thước tập đánh giá, độ biến thiên của metric và việc tập đánh giá có đại diện cho phân phối triển khai hay không.

### 1.3. Ba tập dữ liệu và vai trò của chúng

| Tập dữ liệu | Dùng để làm gì? | Có được dùng để fit tham số mô hình? |
| --- | --- | --- |
| Train | Học trọng số, hệ số hoặc cấu trúc được fit từ dữ liệu. | Có |
| Validation | So sánh mô hình, chọn hyperparameter, ngưỡng và quyết định thiết kế. | Không trực tiếp fit tham số cuối cùng; có thể dùng để chọn cấu hình |
| Test | Ước lượng hiệu năng cuối cùng sau khi đã khóa quy trình lựa chọn. | Không |

Nếu liên tục xem kết quả test rồi điều chỉnh mô hình, test set dần trở thành một phần của quá trình lựa chọn. Khi đó kết quả test không còn là ước lượng độc lập đáng tin cậy.

## 2. Underfitting: mô hình chưa đủ khả năng học quy luật

### 2.1. Định nghĩa

**Underfitting** xảy ra khi mô hình không biểu diễn hoặc không học được cấu trúc quan trọng trong dữ liệu. Nó thường có lỗi cao trên cả train và validation/test.

Ví dụ, dữ liệu có quan hệ cong rõ rệt nhưng ta dùng mô hình tuyến tính:

\[
y\approx w_0+w_1x.
\]

Nếu quy luật thật cần một thành phần bậc hai, mô hình tuyến tính có thể không đủ linh hoạt để mô tả quan hệ. Tăng số vòng huấn luyện không giải quyết được giới hạn biểu diễn này.

### 2.2. Dấu hiệu thường gặp

- Lỗi train vẫn cao sau khi quá trình tối ưu đã hội tụ.
- Lỗi validation/test cũng cao và thường gần với lỗi train.
- Learning curves cho thấy cả lỗi train và validation đều cao, khoảng cách giữa chúng nhỏ.
- Thêm dữ liệu tương tự không cải thiện nhiều nếu mô hình vẫn thiếu năng lực biểu diễn.

Các dấu hiệu này cần được đối chiếu với chất lượng nhãn, tiền xử lý, metric và việc tối ưu có thực sự hội tụ hay không. Một mô hình có lỗi cao do bug hoặc do dữ liệu đầu vào sai không nên được kết luận đơn giản là underfit.

### 2.3. Cách xử lý

Tùy nguyên nhân, có thể:

1. Chọn mô hình hoặc tập giả thuyết linh hoạt hơn.
2. Bổ sung đặc trưng có ý nghĩa, tương tác hoặc biến đổi phi tuyến.
3. Giảm mức regularization nếu mô hình đang bị ràng buộc quá mạnh.
4. Huấn luyện đủ lâu hoặc cải thiện optimizer nếu mô hình chưa hội tụ.
5. Kiểm tra lại nhãn, cách đo metric và chất lượng dữ liệu.

Không nên mặc định tăng độ phức tạp là giải pháp duy nhất. Nếu tín hiệu không có trong dữ liệu hoặc nhãn không đáng tin, mô hình lớn hơn có thể chỉ học nhiễu.

## 3. Overfitting: mô hình học cả nhiễu của mẫu huấn luyện

### 3.1. Định nghĩa

**Overfitting** xảy ra khi mô hình bám quá sát các mẫu huấn luyện, bao gồm cả nhiễu, sai số đo, ngoại lệ hoặc các chi tiết ngẫu nhiên không lặp lại trong dữ liệu mới.

Ví dụ, ta có một số điểm dữ liệu gần một đường cong trơn. Một đa thức bậc rất cao có thể đi qua gần như mọi điểm huấn luyện, nhưng dao động mạnh giữa các điểm. Nó có lỗi train rất thấp nhưng dự đoán không ổn định ở các giá trị \(x\) mới.

### 3.2. Dấu hiệu thường gặp

- Lỗi train rất thấp nhưng lỗi validation/test cao hơn đáng kể.
- Generalization gap lớn và ổn định qua nhiều lần đánh giá.
- Mô hình thay đổi mạnh khi thay một phần nhỏ dữ liệu huấn luyện.
- Hệ số hoặc cấu trúc mô hình phức tạp, khó giải thích mà không có cải thiện tương ứng trên dữ liệu mới.
- Learning curves cho thấy lỗi train thấp, còn lỗi validation cao hơn và hai đường cách xa nhau.

Overfitting không chỉ xảy ra với mô hình có nhiều tham số. Một mô hình ít tham số vẫn có thể quá khớp nếu dữ liệu quá ít, có leakage, có nhiều lần thử nghiệm lựa chọn mô hình hoặc phân phối đánh giá khác phân phối huấn luyện.

### 3.3. Cách xử lý

- Giảm độ phức tạp hoặc giới hạn tập giả thuyết.
- Dùng regularization phù hợp.
- Thu thập thêm dữ liệu đại diện, nếu có thể.
- Loại bỏ đặc trưng rò rỉ hoặc không ổn định; chọn đặc trưng dựa trên quy trình chỉ fit trên train.
- Dùng cross-validation để đánh giá độ ổn định của lựa chọn.
- Dừng huấn luyện dựa trên validation khi có dấu hiệu validation loss bắt đầu tăng.
- Kiểm tra sự khác biệt giữa dữ liệu train và phân phối triển khai.

Giảm overfitting không có nghĩa là luôn chọn mô hình đơn giản nhất. Cần tìm điểm cân bằng giữa khả năng biểu diễn quy luật và mức độ nhạy với mẫu huấn luyện.

## 4. Độ phức tạp giả thuyết

### 4.1. Tập giả thuyết là gì?

Tập giả thuyết \(\mathcal H\) là tập các hàm mà thuật toán có thể chọn. Độ phức tạp của giả thuyết mô tả mức độ linh hoạt của tập hàm đó. Một tập giả thuyết càng linh hoạt thường có thể biểu diễn nhiều dạng quan hệ hơn, nhưng cũng có nhiều cách để khớp những chi tiết ngẫu nhiên của mẫu huấn luyện.

Ví dụ với hồi quy đa thức:

\[
\mathcal H_d=
\left\{
f(x)=w_0+w_1x+\cdots+w_dx^d
\right\}.
\]

Khi tăng bậc \(d\), tập hàm có thể biểu diễn thường mở rộng. Đa thức bậc 1 chỉ tạo đường thẳng; đa thức bậc cao có thể uốn cong nhiều lần.

### 4.2. Các ví dụ về cách điều chỉnh độ phức tạp

| Họ mô hình | Tham số điều khiển độ phức tạp | Khi tăng độ phức tạp |
| --- | --- | --- |
| Hồi quy đa thức | Bậc \(d\) | Có thể mô tả quan hệ phi tuyến và dao động phức tạp hơn. |
| Decision tree | Độ sâu tối đa, số mẫu tối thiểu ở lá | Có thể tạo các vùng quyết định nhỏ và chi tiết hơn. |
| k-nearest neighbors | Số láng giềng \(k\) | \(k\) nhỏ tạo biên quyết định linh hoạt hơn; \(k\) lớn làm dự đoán trơn hơn. |
| SVM | Tham số \(C\), kernel và tham số kernel | \(C\) lớn phạt lỗi huấn luyện mạnh hơn; kernel linh hoạt có thể tạo biên phức tạp hơn. |
| Neural network | Số lớp, số units, số tham số, regularization | Tăng năng lực biểu diễn; kết quả còn phụ thuộc dữ liệu và cách tối ưu. |

Lưu ý: chiều tăng của một hyperparameter không phải lúc nào cũng đồng nghĩa độ phức tạp tăng theo cùng một nghĩa. Chẳng hạn với k-NN, tăng \(k\) thường làm biên quyết định mượt hơn và giảm variance. Với SVM, tăng \(C\) giảm mức phạt cho lỗi huấn luyện nên mô hình có thể bám dữ liệu hơn.

### 4.3. Độ phức tạp không chỉ là số tham số

Số tham số là một chỉ báo thô. Hai mô hình có cùng số tham số vẫn có thể có khả năng khái quát khác nhau vì:

- Cấu trúc giả định khác nhau; một mô hình có inductive bias phù hợp với dữ liệu có thể cần ít dữ liệu hơn.
- Regularization và ràng buộc trọng số khác nhau.
- Thuật toán tối ưu có thể chỉ tìm được một vùng con của tập nghiệm có thể có.
- Dữ liệu, nhiễu, phân phối đầu vào và cách lấy mẫu ảnh hưởng đến mức độ cần thiết của độ linh hoạt.

Trong lý thuyết học thống kê, độ phức tạp còn được mô tả bằng các khái niệm như VC dimension, Rademacher complexity hoặc norm-based capacity. Các khái niệm này cố gắng đo mức độ phong phú của lớp hàm theo cách gắn với khả năng khái quát, thay vì chỉ đếm số hệ số.

### 4.4. Khi độ phức tạp tăng, lỗi thay đổi ra sao?

Với các lớp giả thuyết lồng nhau \(\mathcal H_1\subseteq\mathcal H_2\subseteq\cdots\), lỗi train tối thiểu thường không tăng khi mở rộng lớp, vì mô hình mới ít nhất có thể biểu diễn nghiệm cũ. Tuy nhiên, lỗi đánh giá ngoài mẫu có thể giảm rồi tăng:

- Ban đầu mô hình quá đơn giản, bias cao và bỏ sót quy luật.
- Khi tăng độ linh hoạt, mô hình nắm bắt tín hiệu thật tốt hơn.
- Nếu tiếp tục tăng độ linh hoạt, mô hình có thể khớp nhiễu và làm variance tăng.

Đường cong dạng chữ U là trực giác hữu ích, không phải định luật bắt buộc. Với dữ liệu lớn, regularization phù hợp hoặc một số họ mô hình hiện đại, quan hệ giữa kích thước mô hình và lỗi test có thể phức tạp hơn. Luôn cần đo trên dữ liệu đánh giá đúng quy trình.

## 5. Bias-variance trade-off

### 5.1. Trực giác

Sai số dự đoán có thể chịu ảnh hưởng từ hai nguồn:

- **Bias:** sai lệch có tính hệ thống do giả định hoặc tập giả thuyết quá hạn chế.
- **Variance:** độ nhạy của mô hình với thay đổi trong mẫu huấn luyện.

Mô hình quá đơn giản thường có bias cao: dù có lấy một mẫu huấn luyện khác, mô hình vẫn khó biểu diễn quy luật cong. Mô hình quá linh hoạt có thể có variance cao: thay vài điểm dữ liệu có thể làm đường cong hoặc ranh giới quyết định thay đổi nhiều.

### 5.2. Phân rã bias-variance trong hồi quy

Với hồi quy và hàm mất mát bình phương, giả sử:

\[
Y=f^*(X)+\varepsilon,\qquad
\mathbb E[\varepsilon\mid X]=0,\qquad
\operatorname{Var}(\varepsilon\mid X)=\sigma^2.
\]

Nếu lấy kỳ vọng trên nhiều bộ dữ liệu huấn luyện độc lập, tại một đầu vào \(x\), sai số dự đoán kỳ vọng có thể phân rã:

\[
\boxed{
\mathbb E_D[(\hat f_D(x)-f^*(x))^2]
=\operatorname{Bias}(\hat f(x))^2
+\operatorname{Var}(\hat f(x)).
}
\]

Khi đo sai số dự đoán \(Y\) thay vì hàm tín hiệu \(f^*\), thêm phương sai nhiễu không thể loại bỏ:

\[
\mathbb E_D[(\hat f_D(x)-Y)^2]
=\operatorname{Bias}^2+\operatorname{Variance}+\sigma^2.
\]

Trong đó:

\[
\operatorname{Bias}(\hat f(x))
=\mathbb E_D[\hat f_D(x)]-f^*(x).
\]

Đây là phân rã cho squared error trong các giả định đã nêu; không áp dụng nguyên xi cho mọi metric phân loại hoặc mọi loss.

### 5.3. Vì sao cần cân bằng?

Giảm bias bằng cách tăng độ linh hoạt có thể làm variance tăng. Tăng regularization hoặc giảm độ phức tạp có thể giảm variance nhưng làm bias tăng. Mục tiêu không phải làm riêng bias hoặc variance bằng 0, mà là giảm tổng rủi ro dự đoán trên phân phối mục tiêu.

Một cách thực hành là đánh giá nhiều cấu hình độ phức tạp bằng validation hoặc cross-validation, quan sát cả trung bình lẫn độ biến thiên giữa các fold. Nếu một cấu hình có điểm trung bình tốt nhưng kết quả dao động rất mạnh giữa các fold, nó có thể không ổn định khi triển khai.

## 6. Learning curves để chẩn đoán

### 6.1. Learning curve là gì?

Learning curve theo dõi lỗi train và validation khi tăng số lượng mẫu huấn luyện. Nó giúp trả lời câu hỏi: thêm dữ liệu có thể cải thiện mô hình hay giới hạn chính nằm ở độ phức tạp?

Một quy trình tạo learning curve:

1. Chọn nhiều kích thước tập train.
2. Với mỗi kích thước, fit mô hình trên một tập con train.
3. Tính metric trên phần train tương ứng và trên validation độc lập.
4. Lặp qua nhiều fold hoặc nhiều lần chia để giảm phụ thuộc vào một mẫu con.
5. Vẽ metric theo số mẫu huấn luyện.

### 6.2. Mẫu hình thường gặp

| Lỗi train | Lỗi validation | Diễn giải có thể có | Hướng kiểm tra |
| --- | --- | --- | --- |
| Cao | Cao, gần nhau | Underfitting hoặc dữ liệu/nhãn có vấn đề | Tăng năng lực mô hình, cải thiện đặc trưng, kiểm tra tối ưu và nhãn. |
| Thấp | Cao hơn nhiều | Overfitting hoặc lệch phân phối | Regularization, giảm độ phức tạp, tăng dữ liệu đại diện, kiểm tra leakage và split. |
| Thấp | Thấp, gần nhau | Mô hình có vẻ khái quát tốt trên phân phối đánh giá | Xác nhận bằng test độc lập và kiểm tra các nhóm dữ liệu quan trọng. |
| Cao ở đầu, cùng giảm khi thêm dữ liệu | Gap thu hẹp dần | Thêm dữ liệu đang giúp giảm variance | Cân nhắc thu thập thêm dữ liệu nếu chi phí hợp lý. |

Nếu lỗi validation vẫn cao dù số mẫu tăng, có thể mô hình thiếu năng lực, dữ liệu có nhiễu không thể loại bỏ, đặc trưng chưa đủ hoặc validation khác phân phối train. Cần kết hợp learning curve với phân tích lỗi theo nhóm và kiến thức miền.

### 6.3. Validation curve theo độ phức tạp

Learning curve thay đổi số lượng mẫu; **validation curve** thay đổi một hyperparameter trong khi giữ quy trình đánh giá nhất quán. Ví dụ, ta thay bậc đa thức \(d\) hoặc độ sâu cây và vẽ lỗi train/validation:

- Bậc thấp: lỗi train và validation cùng cao.
- Bậc trung bình: validation error giảm.
- Bậc rất cao: train error tiếp tục giảm nhưng validation error có thể tăng.

Validation curve giúp chọn vùng độ phức tạp phù hợp. Nên thử một lưới giá trị hợp lý và ghi nhận độ biến thiên qua cross-validation, thay vì chọn cấu hình chỉ vì một lần chia dữ liệu cho kết quả đẹp.

## 7. Kiểm soát độ phức tạp

### 7.1. Regularization

Regularization thêm một hạng tử phạt vào mục tiêu huấn luyện:

\[
\boxed{
\hat f=\arg\min_{f\in\mathcal H}
\left[
\frac{1}{n}\sum_{i=1}^{n}L(y_i,f(x_i))
+\lambda\Omega(f)
\right].
}
\]

Trong đó \(\Omega(f)\) đo một dạng độ lớn hoặc độ phức tạp của mô hình; \(\lambda\ge0\) điều khiển mức phạt. Khi \(\lambda\) tăng, mô hình bị ràng buộc mạnh hơn. Nếu phạt quá mạnh, mô hình có thể underfit; nếu phạt quá nhẹ, mô hình có thể overfit.

### 7.2. L1 và L2

Với hồi quy tuyến tính có vector hệ số \(w\):

- **L2 / Ridge:** phạt tổng bình phương hệ số.

\[
\mathcal L_{\text{Ridge}}
=\mathcal L_{\text{data}}+\lambda\sum_j w_j^2.
\]

- **L1 / Lasso:** phạt tổng trị tuyệt đối hệ số.

\[
\mathcal L_{\text{Lasso}}
=\mathcal L_{\text{data}}+\lambda\sum_j|w_j|.
\]

L2 thường co các hệ số về gần 0 một cách liên tục. L1 có thể đưa một số hệ số về đúng 0, tạo mô hình thưa. Elastic Net kết hợp cả hai loại phạt. Các hệ số và đặc trưng cần được scale hợp lý trước khi so sánh mức phạt; intercept thường được xử lý riêng theo cách cài đặt.

### 7.3. Regularization theo họ mô hình

| Kỹ thuật | Cách kiểm soát | Ví dụ |
| --- | --- | --- |
| Giới hạn cấu trúc | Hạn chế tập giả thuyết | Giảm bậc đa thức, giới hạn độ sâu cây. |
| L1/L2 | Phạt hệ số hoặc trọng số | Lasso, Ridge, weight decay. |
| Pruning | Loại nhánh ít đóng góp | Cắt tỉa decision tree. |
| Early stopping | Dừng khi metric validation không còn cải thiện | Theo dõi validation loss qua epoch. |
| Dropout | Ngẫu nhiên bỏ một phần units trong lúc huấn luyện mạng neural | Giảm phụ thuộc quá mức giữa các units. |
| Data augmentation | Tạo biến thể hợp lệ của dữ liệu train | Lật ảnh khi nhãn không đổi, biến đổi âm thanh phù hợp. |

Các kỹ thuật này tác động theo những cơ chế khác nhau. Chúng không thay thế việc đánh giá ngoài mẫu và phải phù hợp với cấu trúc dữ liệu. Augmentation không hợp lệ có thể đổi nhãn hoặc tạo mẫu phi thực tế; early stopping cần validation độc lập.

### 7.4. Thêm dữ liệu và cải thiện chất lượng dữ liệu

Thêm dữ liệu đại diện thường giúp giảm variance vì mô hình phải giải thích nhiều mẫu hơn. Tuy nhiên, thêm nhiều dữ liệu sai nhãn, trùng lặp hoặc lệch phân phối không nhất thiết cải thiện khả năng khái quát.

Trước khi tăng kích thước mô hình, hãy kiểm tra:

- Nhãn có nhất quán và phản ánh đúng mục tiêu không?
- Train và dữ liệu triển khai có cùng cách thu thập, đơn vị và quy tắc xử lý không?
- Các nhóm hiếm nhưng quan trọng có đủ mẫu không?
- Đặc trưng có rò rỉ thông tin từ tương lai hoặc từ nhãn không?
- Dữ liệu mới có bổ sung vùng thông tin chưa được bao phủ không?

## 8. Quy trình lựa chọn mô hình không làm rò rỉ dữ liệu

### 8.1. Quy trình cơ bản

1. Xác định mục tiêu dự đoán, đơn vị đánh giá và metric phù hợp.
2. Tách test set trước khi lựa chọn mô hình; giữ nó riêng.
3. Dùng train set để fit các bước tiền xử lý và tham số mô hình.
4. Dùng validation hoặc cross-validation trên phần train để chọn hyperparameter và độ phức tạp.
5. Khóa cấu hình đã chọn; có thể fit lại trên toàn bộ train+validation nếu quy trình được xác định trước.
6. Đánh giá một lần trên test set và báo cáo kết quả cùng giới hạn.

Với dữ liệu có cấu trúc thời gian, nhóm người dùng, thiết bị hoặc tổ chức, phép chia ngẫu nhiên có thể làm rò rỉ thông tin giữa các tập. Hãy chia theo thời gian hoặc theo group để mô phỏng tình huống triển khai.

### 8.2. Cross-validation

Trong \(k\)-fold cross-validation, chia dữ liệu huấn luyện thành \(k\) phần. Mỗi lượt dùng \(k-1\) phần để fit và phần còn lại để đánh giá; sau đó lấy trung bình metric qua các fold:

\[
\operatorname{CV}(f)
=\frac{1}{k}\sum_{j=1}^{k}M_j(f).
\]

Cross-validation giúp giảm phụ thuộc vào một phép chia duy nhất và hữu ích khi dữ liệu không quá lớn. Cần dùng biến thể phù hợp:

- Stratified K-fold cho phân loại khi cần giữ tỷ lệ lớp.
- Group K-fold khi các mẫu cùng nhóm không được xuất hiện ở cả train và validation của một fold.
- Time-series split khi không được dùng dữ liệu tương lai để dự đoán quá khứ.

### 8.3. Nested cross-validation khi cần ước lượng quy trình lựa chọn

Nếu vừa dùng cross-validation để chọn hyperparameter vừa báo cáo chính điểm CV tốt nhất như kết quả cuối, điểm đó có thể lạc quan do đã chọn cấu hình dựa trên cùng các fold. Nested CV tách hai vòng:

- Vòng trong chọn hyperparameter.
- Vòng ngoài đánh giá quy trình lựa chọn trên fold chưa tham gia chọn.

Khi có test set độc lập đủ lớn, có thể chọn cấu hình bằng train/validation hoặc CV trên train, rồi báo cáo test một lần. Nested CV đặc biệt hữu ích khi dữ liệu ít và muốn ước lượng hiệu năng của cả quy trình chọn mô hình.

### 8.4. Data leakage

Data leakage xảy ra khi thông tin không được phép có tại thời điểm dự đoán đi vào quá trình huấn luyện hoặc lựa chọn. Một số ví dụ:

- Chuẩn hóa toàn bộ dữ liệu trước khi chia train/test.
- Chọn đặc trưng dựa trên tương quan với nhãn trên toàn bộ dữ liệu rồi mới cross-validation.
- Dùng biến được tạo sau thời điểm cần dự đoán.
- Để bản ghi của cùng một người hoặc thiết bị xuất hiện ở cả train và test khi mục tiêu là dự đoán cho người/thiết bị mới.

Đặt các bước tiền xử lý trong `Pipeline` để chúng được fit riêng trên phần train của từng fold. Kiểm tra thời điểm phát sinh của từng đặc trưng và thiết kế phép chia phản ánh đúng kịch bản sử dụng.

## 9. Ví dụ thực hành: chọn bậc đa thức và mức regularization

### 9.1. Bối cảnh

Giả sử ta dự đoán một đại lượng liên tục \(y\) từ một biến đầu vào \(x\). Quan hệ có thể cong, nhưng dữ liệu có nhiễu. Ta so sánh:

- Bậc đa thức \(d\in\{1,2,3,5,8,12\}\).
- Mức phạt Ridge \(\lambda\in\{0.001,0.01,0.1,1,10,100\}\).

Không chọn bậc đa thức chỉ bằng lỗi train. Ta dùng cross-validation trên tập train để chọn cả \(d\) và \(\lambda\), rồi đánh giá cấu hình đã khóa trên test.

### 9.2. Cài đặt bằng scikit-learn

~~~bash
pip install numpy scikit-learn
~~~

~~~python
import numpy as np
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error

# X must have shape (n_samples, 1); y has shape (n_samples,).
# Replace this illustrative data with the actual dataset.
rng = np.random.default_rng(17)
X = np.linspace(-3, 3, 240).reshape(-1, 1)
y = 1.0 + 1.5 * X[:, 0] - 0.7 * X[:, 0] ** 2
y = y + rng.normal(0, 1.2, size=X.shape[0])

# Reserve the test set before any model or hyperparameter selection.
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

pipeline = Pipeline([
    ("poly", PolynomialFeatures(include_bias=False)),
    ("scale", StandardScaler()),
    ("ridge", Ridge()),
])

search = GridSearchCV(
    estimator=pipeline,
    param_grid={
        "poly__degree": [1, 2, 3, 5, 8, 12],
        "ridge__alpha": [0.001, 0.01, 0.1, 1.0, 10.0, 100.0],
    },
    scoring="neg_mean_squared_error",
    cv=5,
    refit=True,
)

search.fit(X_train, y_train)

# The best estimator is refit on all training data by GridSearchCV.
best_model = search.best_estimator_
test_prediction = best_model.predict(X_test)
test_mse = mean_squared_error(y_test, test_prediction)

print("Best parameters:", search.best_params_)
print("Best CV MSE:", -search.best_score_)
print("Held-out test MSE:", test_mse)
~~~

`PolynomialFeatures`, `StandardScaler` và `Ridge` nằm trong cùng một pipeline. Vì vậy, ở mỗi fold, các đặc trưng đa thức và tham số scale được fit từ phần train của fold đó. Test set chỉ được dùng sau khi đã chọn cấu hình.

### 9.3. Đọc kết quả

- Nếu bậc 1 có lỗi train và CV đều cao, mô hình tuyến tính có thể chưa đủ linh hoạt.
- Nếu bậc rất cao có lỗi train giảm nhưng CV tăng, đó là dấu hiệu mô hình quá linh hoạt so với dữ liệu.
- Nếu Ridge với alpha lớn làm cả train và CV error tăng, regularization có thể quá mạnh.
- Nếu CV và test chênh lệch đáng kể, hãy xem độ biến thiên giữa fold, kích thước test, khác biệt phân phối hoặc một lần chia chưa đại diện.

Không nên kỳ vọng một bậc đa thức hoặc alpha cố định luôn thắng. Cấu hình phù hợp phụ thuộc dữ liệu và mục tiêu.

### 9.4. Learning curve cho cấu hình đã chọn

Có thể xem lỗi thay đổi theo lượng dữ liệu huấn luyện bằng `learning_curve`:

~~~python
from sklearn.model_selection import learning_curve

train_sizes, train_scores, validation_scores = learning_curve(
    estimator=best_model,
    X=X_train,
    y=y_train,
    cv=5,
    scoring="neg_mean_squared_error",
    train_sizes=np.linspace(0.2, 1.0, 5),
    shuffle=True,
    random_state=42,
)

train_mse = -train_scores.mean(axis=1)
validation_mse = -validation_scores.mean(axis=1)

for size, train_error, validation_error in zip(
    train_sizes, train_mse, validation_mse
):
    print(
        f"n={size:4d} | "
        f"train MSE={train_error:.3f} | "
        f"validation MSE={validation_error:.3f}"
    )
~~~

Nếu train error thấp còn validation error cao và khoảng cách không thu hẹp khi thêm dữ liệu, cần xem lại độ phức tạp, regularization, leakage và sự khác biệt phân phối. Nếu cả hai cùng cao và gần nhau, kiểm tra underfitting, chất lượng đặc trưng và nhãn. Kết quả learning curve là tín hiệu chẩn đoán; không thay thế đánh giá cuối trên test.

## 10. Chẩn đoán theo loại bài toán

### 10.1. Hồi quy

Với hồi quy, có thể theo dõi MSE/RMSE hoặc MAE trên train và validation. MSE phạt lỗi lớn mạnh hơn; MAE ít nhạy với một số ngoại lệ hơn. Nếu dữ liệu có ngoại lệ thật sự quan trọng, không nên loại chúng chỉ để làm metric đẹp hơn; cần xác định chúng là lỗi đo, trường hợp hiếm hợp lệ hay một nhóm vận hành riêng.

Khi mô hình underfit, residual có thể còn cấu trúc rõ rệt, chẳng hạn sai số dương ở một vùng \(x\) và âm ở vùng khác. Khi mô hình overfit, residual train có thể rất nhỏ nhưng dự đoán validation biến động mạnh. Vẽ residual theo giá trị dự đoán, theo đặc trưng và theo thời gian có thể giúp phát hiện dạng sai lệch mà một metric trung bình không cho thấy.

### 10.2. Phân loại

Với phân loại, accuracy train cao nhưng accuracy validation thấp có thể là dấu hiệu overfit, nhưng cần xem thêm:

- Cross-entropy/log loss để đánh giá chất lượng xác suất dự đoán.
- Precision, recall và F1 khi chi phí false positive và false negative khác nhau.
- PR-AUC khi lớp dương hiếm; ROC-AUC khi cần đánh giá thứ hạng trên nhiều ngưỡng.
- Confusion matrix và metric theo từng lớp hoặc nhóm.

Một mô hình có thể có accuracy cao chỉ vì dự đoán lớp đa số. Do đó, cần chọn metric phản ánh đúng quyết định thực tế. Ngưỡng phân loại cũng là một hyperparameter quyết định; hãy chọn trên validation theo chi phí lỗi đã xác định, không điều chỉnh trên test.

### 10.3. Phân phối triển khai thay đổi

Một mô hình có thể khái quát tốt trên test nhưng vẫn giảm hiệu năng khi môi trường triển khai thay đổi. Đây là **distribution shift**. Có thể gặp:

- Covariate shift: phân phối đầu vào \(P(X)\) thay đổi.
- Label shift: tỷ lệ lớp \(P(Y)\) thay đổi.
- Concept drift: quan hệ \(P(Y\mid X)\) thay đổi.

Underfitting và overfitting mô tả mức độ học quy luật so với dữ liệu huấn luyện; distribution shift mô tả sự khác biệt giữa phân phối dữ liệu học và phân phối sử dụng. Tăng hoặc giảm độ phức tạp không tự giải quyết được mọi dạng shift. Cần giám sát dữ liệu, metric theo thời gian, chất lượng đầu vào và quy trình cập nhật mô hình.

## 11. Checklist lựa chọn độ phức tạp

Trước khi kết luận mô hình underfit hoặc overfit, hãy lần lượt kiểm tra:

1. **Mục tiêu và metric:** metric có phản ánh đúng chi phí sai lầm không?
2. **Tính hợp lệ của dữ liệu:** nhãn, đơn vị, missing values và đặc trưng có đáng tin không?
3. **Cách chia tập:** có phản ánh kịch bản triển khai, thời gian và nhóm đối tượng không?
4. **Baseline:** mô hình đơn giản hoặc quy tắc cơ sở đạt kết quả nào?
5. **Lỗi train và validation:** cả hai cao hay chỉ validation cao?
6. **Learning/validation curves:** thêm dữ liệu hoặc thay độ phức tạp làm lỗi thay đổi thế nào?
7. **Regularization:** mức phạt hiện tại có quá yếu hoặc quá mạnh không?
8. **Độ ổn định:** kết quả có biến động lớn giữa các fold, seed hoặc nhóm dữ liệu không?
9. **Leakage:** có thông tin tương lai, nhãn hoặc bản ghi cùng nhóm lọt vào train không?
10. **Test độc lập:** kết quả cuối đã được đo trên test chưa từng dùng để chọn cấu hình chưa?

Một mô hình nên được chọn dựa trên lỗi ngoài mẫu, độ ổn định và các ràng buộc triển khai như độ trễ, bộ nhớ, khả năng giải thích và chi phí bảo trì. Nếu hai mô hình có hiệu năng tương đương trong sai số đánh giá, mô hình đơn giản hơn thường dễ kiểm soát và bảo trì hơn.

## 12. Lỗi thường gặp

| Nhầm lẫn | Vì sao không đúng? | Cách hiểu phù hợp |
| --- | --- | --- |
| Lỗi train thấp nghĩa là mô hình tốt | Mô hình có thể ghi nhớ mẫu train. | Xem lỗi trên validation/test độc lập. |
| Gap nhỏ nghĩa là mô hình khái quát tốt | Cả train và validation có thể cùng lỗi cao. | Xem mức lỗi tuyệt đối và baseline. |
| Mô hình nhiều tham số luôn overfit | Dữ liệu lớn, regularization và inductive bias có thể hỗ trợ mô hình lớn. | Đo ngoài mẫu thay vì suy luận chỉ từ số tham số. |
| Mô hình đơn giản luôn tốt hơn | Mô hình quá đơn giản có thể bỏ sót quy luật. | Chọn mức phức tạp phù hợp với dữ liệu và mục tiêu. |
| Thêm dữ liệu luôn giải quyết overfit | Dữ liệu mới có thể sai nhãn, trùng lặp hoặc lệch phân phối. | Kiểm tra chất lượng và tính đại diện của dữ liệu. |
| Chuẩn hóa trước khi chia tập là vô hại | Thống kê từ validation/test đã lọt vào pipeline. | Fit scaler trong pipeline trên từng phần train. |
| Chọn hyperparameter bằng test | Lặp lại lựa chọn làm test trở thành dữ liệu tuning. | Dùng validation/CV để chọn, test để đánh giá cuối. |
| Accuracy đủ cho mọi bài phân loại | Lớp mất cân bằng hoặc chi phí lỗi không đều làm accuracy gây hiểu nhầm. | Chọn metric theo lớp và quyết định cần hỗ trợ. |
| Regularization càng mạnh càng tốt | Phạt quá mạnh làm mô hình underfit. | Chọn mức phạt bằng validation/CV. |
| Validation score tốt bảo đảm triển khai tốt | Phân phối thực tế có thể khác dữ liệu đánh giá. | Thiết kế split đại diện và giám sát sau triển khai. |

## 13. Bài tập tự luyện

### Đề bài

**Bài 1 — Generalization.** Phân biệt empirical risk trên train và population risk. Vì sao lỗi train không đủ để đánh giá khả năng khái quát?

**Bài 2 — Generalization gap.** Một mô hình có train MSE là 4 và validation MSE là 13. Tính gap và giải thích điều gì cần kiểm tra tiếp.

**Bài 3 — Underfitting.** Mô hình có train error cao và validation error cũng cao, hai giá trị gần nhau. Nêu ba nguyên nhân hoặc hướng kiểm tra có thể phù hợp.

**Bài 4 — Overfitting.** Mô hình có train error rất thấp nhưng validation error cao. Nêu ba cách giảm overfitting và một phép kiểm tra để loại trừ data leakage.

**Bài 5 — Hypothesis complexity.** Với hồi quy đa thức, điều gì thường thay đổi khi tăng bậc từ 1 lên 10? Vì sao lỗi validation không nhất thiết giảm theo?

**Bài 6 — Bias-variance.** Mô tả mô hình có bias cao và mô hình có variance cao. Cho một ví dụ thực tế cho mỗi trường hợp.

**Bài 7 — Regularization.** Phân biệt tác động thường gặp của L1 và L2 lên các hệ số hồi quy.

**Bài 8 — Learning curve.** Khi thêm dữ liệu, train error và validation error cùng giảm và khoảng cách thu hẹp. Điều này gợi ý điều gì?

**Bài 9 — Validation và test.** Vì sao không nên chọn hyperparameter dựa trên test score dù test set có nhãn?

**Bài 10 — Data split.** Nếu mỗi khách hàng có nhiều bản ghi và mục tiêu là dự đoán cho khách hàng mới, nên chia ngẫu nhiên theo hàng hay chia theo khách hàng? Giải thích.

**Bài 11 — Classification metric.** Một bộ phân loại đạt accuracy 98% nhưng lớp dương chỉ chiếm 2%. Nêu lý do accuracy có thể gây hiểu nhầm và đề xuất metric bổ sung.

**Bài 12 — Distribution shift.** Mô hình có validation score tốt nhưng hiệu năng giảm sau vài tháng vận hành. Vì sao giảm độ phức tạp có thể không giải quyết đúng nguyên nhân?

### Gợi ý đối chiếu

1. Empirical risk là trung bình loss trên mẫu quan sát; population risk là kỳ vọng trên phân phối mục tiêu. Train error chỉ phản ánh dữ liệu đã dùng fit, có thể lạc quan và không đo được lỗi trên mẫu mới.
2. Gap \(=13-4=9\). Cần kiểm tra độ phức tạp, độ đại diện của validation, leakage, biến động giữa các lần chia và lỗi theo nhóm.
3. Có thể mô hình quá đơn giản, đặc trưng thiếu tín hiệu, nhãn/nhiễu có vấn đề hoặc tối ưu chưa hội tụ. Cần kiểm tra baseline, residual, dữ liệu và learning curve.
4. Giảm độ phức tạp, tăng regularization, thu thập dữ liệu đại diện hoặc dùng early stopping. Kiểm tra mọi bước tiền xử lý/feature selection có fit riêng trong từng fold và không dùng thông tin test.
5. Tập hàm có thể biểu diễn quan hệ linh hoạt hơn; train error thường giảm hoặc không tăng với lớp giả thuyết lồng nhau. Validation error có thể tăng nếu mô hình bắt đầu học nhiễu.
6. Bias cao là sai lệch hệ thống do mô hình không đủ linh hoạt, ví dụ dùng đường thẳng cho quan hệ cong. Variance cao là mô hình nhạy với mẫu train, ví dụ cây rất sâu thay đổi mạnh khi đổi một số điểm.
7. L1 có thể đưa một số hệ số về đúng 0; L2 thường co hệ số về gần 0 nhưng ít tạo hệ số bằng 0 chính xác.
8. Thêm dữ liệu đang giúp mô hình ổn định hơn và giảm variance; có thể tiếp tục thu thập dữ liệu nếu chi phí hợp lý và dữ liệu mới đại diện.
9. Vì chọn cấu hình theo test khiến test tham gia vào quá trình lựa chọn, làm ước lượng cuối bị lạc quan. Dùng validation hoặc CV để chọn.
10. Chia theo khách hàng để mọi bản ghi của một khách hàng chỉ thuộc một tập. Chia ngẫu nhiên theo hàng có thể để thông tin của cùng khách hàng ở cả train và test.
11. Dự đoán toàn bộ là lớp âm đã đạt accuracy gần 98%. Cần xem recall, precision, F1, PR-AUC, confusion matrix và metric theo lớp.
12. Có thể đã xảy ra distribution shift hoặc concept drift, tức phân phối đầu vào hoặc quan hệ đầu vào-nhãn thay đổi. Cần giám sát và cập nhật dữ liệu/mô hình theo thời gian, không chỉ thay độ phức tạp.

## Ghi nhớ

- Khả năng khái quát là năng lực dự đoán tốt trên dữ liệu độc lập cùng phân phối mục tiêu.
- Underfitting thường có lỗi train và validation cùng cao; overfitting thường có lỗi train thấp nhưng validation cao.
- Độ phức tạp giả thuyết là mức linh hoạt của tập hàm, không chỉ là số lượng tham số.
- Bias cao gắn với mô hình quá hạn chế; variance cao gắn với độ nhạy lớn với mẫu huấn luyện.
- Learning curves, validation curves và cross-validation giúp chẩn đoán, lựa chọn độ phức tạp.
- Regularization, giới hạn cấu trúc, early stopping và dữ liệu đại diện là các cách kiểm soát overfitting.
- Tiền xử lý phải nằm trong quy trình fit của từng fold; test set chỉ dùng cho đánh giá cuối cùng.
- Mô hình cần được giám sát khi phân phối dữ liệu triển khai thay đổi.
