# Gradient Boosting như quá trình tối ưu cộng dồn mô hình yếu

Gradient Boosting xây dựng một mô hình mạnh bằng cách cộng dồn nhiều mô hình dự đoán đơn giản. Ở mỗi vòng, mô hình mới được học để cải thiện những gì tổ hợp hiện tại còn dự đoán chưa tốt. Với hàm mất mát khả vi, phần cần sửa được biểu diễn bằng **negative gradient** của loss theo dự đoán hiện tại. Mô hình yếu tiếp theo xấp xỉ hướng cải thiện đó; sau đó ta nhân với một hệ số bước nhỏ (*learning rate*) và cộng vào tổ hợp trước.

Bài học thuộc chương **Mô hình tổ hợp** của module **AI_MACHINE_LEARNING**. Nội dung tập trung vào Gradient Boosting như một quá trình **tối ưu cộng dồn theo từng giai đoạn** (*stage-wise additive optimization*): từ hàm mất mát, mô hình khởi tạo, pseudo-residual, bước tìm hệ số cập nhật đến regularization. Ta sẽ phân biệt residual với negative gradient, xem cách thuật toán hoạt động cho hồi quy và phân loại, rồi thực hành bằng scikit-learn.

Các số liệu và kết quả trong bài là **ví dụ giả lập phục vụ học tập**, không đại diện cho dữ liệu của một hệ thống thực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý tưởng cộng dồn các mô hình yếu trong Gradient Boosting.
2. Viết mô hình dưới dạng tổng cộng có trọng số của các weak learners.
3. Giải thích vai trò của loss, mô hình khởi tạo, negative gradient và line search.
4. Phân biệt residual thông thường với pseudo-residual trong các hàm mất mát khác nhau.
5. Mô tả một vòng cập nhật cho hồi quy bình phương sai số và phân loại logistic.
6. Phân tích ảnh hưởng của learning rate, số cây, độ sâu cây, subsampling và early stopping.
7. Huấn luyện, tuning và đánh giá Gradient Boosting bằng scikit-learn mà không rò rỉ dữ liệu.
8. So sánh Gradient Boosting với Bagging, Random Forest và AdaBoost.

## 1. Từ nhiều mô hình yếu đến một mô hình cộng dồn

### 1.1. Mô hình yếu là gì?

Một *weak learner* là mô hình cơ sở đơn giản, có khả năng nắm bắt một phần cấu trúc trong dữ liệu. Trong Gradient Boosting với cây quyết định, weak learner thường là cây nông (*shallow decision tree*), chẳng hạn cây chỉ có một vài tầng hoặc một stump chỉ có một lần chia.

Một cây nông có độ linh hoạt hạn chế, nhưng nhiều cây có thể bổ sung các vùng hoặc quan hệ mà cây trước chưa mô tả tốt. Mỗi cây mới được huấn luyện dựa trên sai số còn lại của tổ hợp hiện tại.

### 1.2. Cộng mô hình thay vì chọn một mô hình duy nhất

Gọi \(h_m(x)\) là mô hình yếu ở vòng \(m\). Gradient Boosting xây dựng dự đoán:

\[
\boxed{
F_M(x)=F_0(x)+\sum_{m=1}^{M}\eta\,\rho_m h_m(x),
}
\]

trong đó:

- \(F_0(x)\) là dự đoán khởi tạo.
- \(h_m(x)\) là weak learner được fit ở vòng \(m\).
- \(\rho_m\) là hệ số bước của mô hình mới, có thể được chọn bằng line search hoặc cơ chế cập nhật riêng của thuật toán.
- \(\eta\in(0,1]\) là learning rate (*shrinkage*), điều chỉnh mức đóng góp của mỗi learner.
- \(M\) là số vòng boosting.

Một số triển khai gộp \(\rho_m\) vào giá trị dự đoán của cây hoặc dùng cách cập nhật leaf riêng; công thức trên thể hiện nguyên lý tổng quát.

Điểm quan trọng: các learner được thêm **tuần tự**. Learner sau phụ thuộc dự đoán hiện tại của tổ hợp trước đó. Đây là khác biệt quan trọng với Bagging, nơi nhiều mô hình thường được fit độc lập trên các mẫu bootstrap rồi tổng hợp.

### 1.3. Vì sao gọi là boosting?

Mỗi bước bổ sung một mô hình để tăng chất lượng của tổ hợp. Nếu mô hình hiện tại dự đoán kém ở một số vùng, learner mới tập trung xấp xỉ hướng sửa những vùng đó. Từ nhiều bước cải thiện nhỏ, tổ hợp có thể đạt khả năng biểu diễn mạnh hơn một learner đơn lẻ.

Tuy nhiên, thêm nhiều cây không tự động làm mô hình tốt hơn trên dữ liệu mới. Nếu tổ hợp bắt đầu học cả nhiễu trong tập train, chất lượng tổng quát hóa có thể giảm. Vì vậy, Gradient Boosting cần regularization và đánh giá trên dữ liệu chưa thấy.

## 2. Gradient Boosting là tối ưu hóa hàm mất mát

### 2.1. Xác định hàm mất mát

Với dữ liệu \((x_i,y_i)_{i=1}^{n}\), ta muốn tìm hàm dự đoán \(F(x)\) để tối thiểu hóa:

\[
\mathcal J(F)=\sum_{i=1}^{n}L(y_i,F(x_i)).
\]

Trong đó \(L\) đo mức độ dự đoán của mô hình khác với nhãn thật. Ví dụ:

- Hồi quy: squared error, absolute error, Huber loss, quantile loss.
- Phân loại: logistic loss hoặc các loss xác suất khác.

Gradient Boosting không bắt buộc dùng một loss duy nhất. Chọn loss là xác định điều gì mô hình cần tối ưu.

### 2.2. Mô hình cộng dồn theo từng giai đoạn

Thay vì tối ưu đồng thời tất cả cây trong một không gian rất lớn, ta bắt đầu từ \(F_0\), rồi lần lượt tìm learner mới:

\[
F_m(x)=F_{m-1}(x)+\eta\rho_m h_m(x).
\]

Ở vòng \(m\), ta chọn \(h_m\) và \(\rho_m\) sao cho loss giảm:

\[
(h_m,\rho_m)
=\arg\min_{h,\rho}
\sum_{i=1}^{n}
L\left(y_i,F_{m-1}(x_i)+\rho h(x_i)\right).
\]

Trong thực tế, ta không tìm kiếm mọi hàm \(h\). Ta giới hạn learner vào một họ mô hình yếu, chẳng hạn cây quyết định có độ sâu tối đa nhỏ.

### 2.3. Mô hình khởi tạo \(F_0\)

Giá trị khởi tạo thường là một hằng số tối ưu theo loss:

\[
F_0=\arg\min_c\sum_{i=1}^{n}L(y_i,c).
\]

Ví dụ:

- Với squared error \(L(y,F)=\frac12(y-F)^2\), nghiệm là trung bình nhãn: \(F_0=\bar y\).
- Với absolute error \(L(y,F)=|y-F|\), nghiệm là trung vị nhãn.
- Với binary logistic loss và \(y\in\{0,1\}\), intercept khởi tạo tương ứng log-odds của tỷ lệ lớp dương:

\[
F_0=\log\frac{\bar y}{1-\bar y},
\]

miễn là tỷ lệ lớp dương nằm nghiêm ngặt giữa 0 và 1.

Khởi tạo tốt giúp thuật toán bắt đầu từ một dự đoán nền hợp lý trước khi học các cấu trúc chi tiết hơn.

## 3. Negative gradient và pseudo-residual

### 3.1. Đạo hàm theo dự đoán hiện tại

Ở vòng \(m\), với mỗi mẫu \(i\), tính:

\[
\boxed{
r_{im}
=-\left[
\frac{\partial L(y_i,F(x_i))}
{\partial F(x_i)}
\right]_{F=F_{m-1}}.
}
\]

\(r_{im}\) gọi là **negative gradient** hoặc **pseudo-residual**. Nó chỉ hướng mà ta nên thay đổi dự đoán hiện tại để loss giảm nhanh nhất theo hướng cục bộ.

Ta fit weak learner \(h_m(x)\) để xấp xỉ các giá trị pseudo-residual:

\[
h_m\approx r_m.
\]

Sau đó chọn độ lớn cập nhật:

\[
\rho_m=\arg\min_\rho
\sum_i L\left(y_i,F_{m-1}(x_i)+\rho h_m(x_i)\right).
\]

Cuối cùng cập nhật tổ hợp bằng:

\[
F_m(x)=F_{m-1}(x)+\eta\rho_m h_m(x).
\]

Đây là góc nhìn **gradient descent trong không gian hàm** (*functional gradient descent*): thay vì cập nhật một vector tham số cố định, ta bổ sung một hàm mới vào mô hình.

### 3.2. Residual và pseudo-residual không luôn giống nhau

Với squared error:

\[
L(y,F)=\frac12(y-F)^2,
\]

ta có:

\[
\frac{\partial L}{\partial F}=F-y,
\qquad
-\frac{\partial L}{\partial F}=y-F.
\]

Negative gradient chính là residual thông thường \(y-F\).

Nhưng với logistic loss hoặc loss khác, negative gradient có công thức khác. Vì vậy, nói Gradient Boosting luôn “fit residual” là cách diễn đạt chỉ đúng trực tiếp với một số loss, đặc biệt là squared error. Cách diễn đạt tổng quát chính xác hơn là **fit pseudo-residual/negative gradient của loss**.

### 3.3. Vì sao cần bước line search?

Learner \(h_m\) chỉ xấp xỉ hướng cập nhật. Nếu cập nhật quá lớn, loss có thể tăng thay vì giảm. Line search chọn \(\rho_m\) để giảm loss dọc theo hướng \(h_m\):

\[
\rho_m=\arg\min_\rho
\mathcal J(F_{m-1}+\rho h_m).
\]

Learning rate \(\eta\) sau đó shrink bước cập nhật. Một số thuật toán cây boosting tính trực tiếp giá trị tối ưu cho từng lá cây, thay vì một hệ số toàn cục duy nhất. Nguyên lý vẫn là chọn mức cập nhật làm giảm objective.

## 4. Một vòng Gradient Boosting cho hồi quy bình phương sai số

### 4.1. Công thức cập nhật

Với squared error:

\[
L(y,F)=\frac12(y-F)^2,
\]

negative gradient ở mẫu \(i\):

\[
r_{im}=y_i-F_{m-1}(x_i).
\]

Đây là residual hiện tại. Ta fit cây nông \(h_m(x)\) để dự đoán residual từ đặc trưng \(x\). Mỗi lá cây gom những mẫu có residual tương tự; giá trị lá thường là trung bình residual trong lá đối với squared error, tùy cách cài đặt.

Sau đó:

\[
F_m(x)=F_{m-1}(x)+\eta h_m(x)
\]

trong trường hợp hệ số bước đã được gộp vào giá trị lá hoặc được lấy bằng 1.

### 4.2. Ví dụ tính tay một bước

Giả sử có bốn quan sát và mô hình khởi tạo bằng trung bình nhãn:

| Mẫu | \(x\) | \(y\) |
| ---: | ---: | ---: |
| 1 | 1 | 2 |
| 2 | 2 | 3 |
| 3 | 5 | 7 |
| 4 | 6 | 8 |

Giá trị khởi tạo:

\[
F_0=\bar y=\frac{2+3+7+8}{4}=5.
\]

Dự đoán ban đầu cho cả bốn mẫu đều bằng 5. Residual:

| Mẫu | \(y\) | \(F_0\) | Residual \(y-F_0\) |
| ---: | ---: | ---: | ---: |
| 1 | 2 | 5 | -3 |
| 2 | 3 | 5 | -2 |
| 3 | 7 | 5 | 2 |
| 4 | 8 | 5 | 3 |

Giả sử cây nông tìm được một phép chia tách hai mẫu có \(x\) nhỏ và hai mẫu có \(x\) lớn. Giá trị dự đoán residual trung bình ở hai lá:

\[
h_1(x)=
\begin{cases}
-2{,}5,&x\le3,\\
2{,}5,&x>3.
\end{cases}
\]

Với learning rate \(\eta=0{,}1\):

\[
F_1(x)=5+0{,}1h_1(x).
\]

Do đó, dự đoán mới:

- Hai mẫu đầu: \(F_1=5-0{,}25=4{,}75\).
- Hai mẫu cuối: \(F_1=5+0{,}25=5{,}25\).

Mô hình mới dịch dự đoán về phía nhãn thật ở mỗi vùng. Nó chưa khớp hoàn toàn dữ liệu; các vòng sau tiếp tục fit phần residual còn lại. Đây là lý do boosting có thể cải thiện dần qua nhiều bước nhỏ.

## 5. Gradient Boosting cho phân loại nhị phân

### 5.1. Mô hình hóa log-odds

Với nhãn \(y\in\{0,1\}\), mô hình cộng dồn tạo một score \(F(x)\), thường được hiểu là logit:

\[
p(x)=P(Y=1\mid x)=\sigma(F(x))
=\frac{1}{1+e^{-F(x)}}.
\]

Binary cross-entropy cho một mẫu:

\[
L(y,F)
=-y\log p-(1-y)\log(1-p).
\]

Đạo hàm theo \(F\):

\[
\frac{\partial L}{\partial F}=p-y.
\]

Vì vậy negative gradient:

\[
\boxed{r=y-p.}
\]

Đây là pseudo-residual của logistic loss. Nếu mô hình dự đoán \(p\) thấp hơn nhãn 1, pseudo-residual dương và learner mới có xu hướng tăng score ở vùng đó. Nếu mô hình dự đoán \(p\) cao hơn nhãn 0, pseudo-residual âm và learner mới có xu hướng giảm score.

### 5.2. Cập nhật theo từng vòng

Quy trình:

1. Khởi tạo \(F_0\) bằng log-odds của tỷ lệ lớp dương.
2. Tính \(p_i=\sigma(F_{m-1}(x_i))\).
3. Tính pseudo-residual \(r_{im}=y_i-p_i\).
4. Fit cây hồi quy nông để dự đoán pseudo-residual.
5. Chọn giá trị cập nhật cho từng lá hoặc line search để giảm cross-entropy.
6. Shrink cập nhật bằng learning rate và cộng vào score.
7. Lặp lại đến số cây đã chọn hoặc điều kiện dừng.

Vì cây được fit vào một đại lượng liên tục \(y-p\), weak learner trong phân loại boosting thường là **cây hồi quy** tạo score, không phải cây phân loại trực tiếp dự đoán nhãn 0/1 ở từng vòng.

### 5.3. Score không phải xác suất

Trong quá trình cộng cây, \(F(x)\) là score trên thang log-odds. Chỉ sau khi áp dụng sigmoid mới có xác suất \(p(x)\). Với phân loại nhiều lớp, mô hình dùng nhiều score và bước chuẩn hóa softmax để tạo phân phối xác suất.

Nếu ứng dụng cần xác suất đáng tin cậy, ngoài log loss cần kiểm tra calibration trên dữ liệu phù hợp. Điểm số tốt hoặc AUC cao không tự đảm bảo xác suất đã hiệu chuẩn.

## 6. Cây quyết định làm weak learner

### 6.1. Vì sao thường dùng cây nông?

Cây quyết định phân vùng không gian đặc trưng thành các vùng. Trong mỗi vùng, cây tạo một giá trị cập nhật. Khi cộng nhiều cây:

- Cây nông tạo các điều chỉnh đơn giản và tương đối ổn định.
- Cây sâu mô tả tương tác phức tạp hơn trong một vòng.
- Nhiều cây nông có thể dần biểu diễn quan hệ phi tuyến và tương tác giữa các đặc trưng.

Độ sâu cây kiểm soát độ phức tạp của mỗi weak learner. Cây quá sâu có thể học nhiễu ngay ở từng vòng; cây quá nông có thể cần nhiều vòng để mô tả cấu trúc.

### 6.2. Depth và tương tác đặc trưng

Một cây stump thường tạo một điều kiện chia theo một đặc trưng tại mỗi nhánh. Cây có độ sâu lớn hơn có thể kết hợp nhiều điều kiện trong cùng một đường đi. Vì vậy, độ sâu tối đa thường được xem như cách kiểm soát mức tương tác mà từng cây có thể biểu diễn.

Đây là quy tắc trực giác, không phải định luật tuyệt đối: cấu trúc dữ liệu, số cây, learning rate và các ràng buộc lá cũng ảnh hưởng mức độ phức tạp cuối cùng.

## 7. Regularization: kiểm soát quá trình cộng dồn

### 7.1. Learning rate (shrinkage)

Learning rate \(\eta\) nhân mức đóng góp của mỗi cây:

\[
F_m=F_{m-1}+\eta\,\Delta_m.
\]

- \(\eta\) nhỏ: mỗi cây chỉ sửa một phần nhỏ; thường cần nhiều cây hơn.
- \(\eta\) lớn: học nhanh hơn nhưng dễ vượt quá mức cần thiết hoặc overfit.

Learning rate và số cây có quan hệ đánh đổi. Một mô hình dùng learning rate nhỏ thường cần nhiều vòng boosting hơn để đạt chất lượng tương đương.

### 7.2. Số lượng cây

Số cây \(M\) xác định số bước cộng dồn. Quá ít cây có thể underfit; quá nhiều cây có thể overfit, đặc biệt khi learning rate lớn hoặc cây cơ sở sâu.

Không nên chọn số cây bằng cách nhìn training score. Cần quan sát validation curve hoặc dùng early stopping trên validation.

### 7.3. Subsampling và stochastic gradient boosting

Một số triển khai chọn ngẫu nhiên một phần mẫu ở mỗi vòng:

\[
\text{subsample}\in(0,1].
\]

Khi `subsample < 1`, mỗi cây được fit trên một mẫu con của tập train. Cách này tạo thêm tính ngẫu nhiên và có thể giảm phương sai, nhưng cũng làm mỗi bước dùng ít dữ liệu hơn. Cần chọn tỷ lệ bằng validation.

Trong scikit-learn, `subsample=1.0` tương ứng dùng toàn bộ mẫu ở mỗi vòng; giá trị nhỏ hơn 1 kích hoạt stochastic gradient boosting.

### 7.4. Giới hạn độ phức tạp của cây

Các tham số thường dùng:

- `max_depth`: giới hạn độ sâu.
- `min_samples_leaf`: số mẫu tối thiểu trong một lá.
- `min_samples_split`: số mẫu tối thiểu để xét chia nút.
- `max_features`: số đặc trưng xem xét khi tìm phép chia.
- `max_leaf_nodes`: giới hạn số lá.

Các ràng buộc này làm learner đơn giản hơn, giảm nguy cơ cây chạy theo các dao động nhỏ trong dữ liệu.

### 7.5. Early stopping

Theo dõi loss hoặc metric trên validation sau mỗi vòng. Nếu chất lượng validation không cải thiện trong một số vòng liên tiếp, có thể dừng:

- Dừng quá sớm: chưa đủ vòng để mô hình học cấu trúc.
- Dừng quá muộn: mô hình có thể bắt đầu fit nhiễu.

Validation phải được tách khỏi test. Nếu dùng cross-validation để chọn siêu tham số, mọi bước tiền xử lý hoặc chọn số vòng phải nằm trong quy trình fit của từng fold.

### 7.6. Regularization bổ sung trong các biến thể

Các thư viện boosting hiện đại như XGBoost, LightGBM hoặc CatBoost còn có các dạng regularization bổ sung, ví dụ phạt độ lớn leaf output, giới hạn số lá, kiểm soát số mẫu trong lá hoặc lấy mẫu theo đặc trưng. Những tham số cụ thể phụ thuộc thuật toán; không nên giả định mọi tham số của một thư viện đều có cùng ý nghĩa trong thư viện khác.

## 8. Gradient Boosting khác Bagging, Random Forest và AdaBoost thế nào?

| Phương pháp | Cách xây dựng | Mục tiêu chính |
| --- | --- | --- |
| Bagging | Fit nhiều learner độc lập trên các mẫu bootstrap rồi tổng hợp. | Giảm phương sai bằng trung bình hóa. |
| Random Forest | Bagging cây kết hợp chọn ngẫu nhiên đặc trưng khi chia nút. | Tạo các cây ít tương quan hơn và giảm phương sai. |
| AdaBoost | Tăng trọng số mẫu bị phân loại sai qua các vòng; learner sau chú ý hơn vào các mẫu khó. | Kết hợp learner yếu theo cơ chế tái trọng số. |
| Gradient Boosting | Fit learner mới theo negative gradient của loss hiện tại và cộng vào tổ hợp. | Tối ưu loss theo từng giai đoạn. |

Các phương pháp đều là ensemble nhưng cơ chế huấn luyện khác nhau. Gradient Boosting có thể dùng nhiều loss và áp dụng cho cả hồi quy lẫn phân loại. Đổi lại, vì các vòng phụ thuộc tuần tự, huấn luyện thường khó song song hoàn toàn theo chiều cây như Bagging.

## 9. Đánh giá mô hình Gradient Boosting

### 9.1. Hồi quy

Các metric thường dùng:

- MAE: sai số tuyệt đối trung bình, dễ diễn giải theo đơn vị nhãn.
- RMSE: phạt mạnh sai số lớn.
- \(R^2\): so sánh mức giải thích biến thiên so với baseline trung bình.
- Pinball loss: phù hợp khi học quantile.

Nên xem cả phân phối residual, sai số theo nhóm và vùng dự đoán, thay vì chỉ một con số tổng.

### 9.2. Phân loại

Metric phụ thuộc mục tiêu:

- ROC-AUC: khả năng xếp hạng giữa lớp dương và âm.
- Average Precision: hữu ích khi lớp dương hiếm và quan tâm precision-recall.
- Log loss: đánh giá chất lượng xác suất.
- Precision, recall, F1, balanced accuracy: đánh giá quyết định ở một threshold.

Nếu cần chọn threshold theo chi phí FP/FN, chọn trên validation; test chỉ dùng cho đánh giá cuối sau khi khóa mô hình và quy tắc quyết định.

### 9.3. Độ quan trọng đặc trưng

Tree boosting có thể cung cấp impurity-based feature importance, nhưng chỉ số này có thể thiên lệch về đặc trưng có nhiều ngưỡng chia hoặc cardinality cao. Có thể dùng permutation importance trên tập validation/holdout phù hợp, và xem mức biến thiên qua các fold.

Feature importance mô tả mức đóng góp cho dự đoán trong mô hình đã fit; nó không tự chứng minh quan hệ nhân quả.

## 10. Thực hành Python với scikit-learn

Ví dụ dùng NumPy, Matplotlib và scikit-learn. Cài đặt:

~~~bash
pip install numpy matplotlib scikit-learn
~~~

### 10.1. Minh họa một bước fit cây vào residual

Ta dùng dữ liệu nhỏ để nhìn trực tiếp cách cây nông học phần residual của dự đoán hiện tại:

~~~python
import numpy as np
from sklearn.tree import DecisionTreeRegressor

X = np.array([[1], [2], [5], [6]], dtype=float)
y = np.array([2, 3, 7, 8], dtype=float)

# Khởi tạo mô hình bằng trung bình nhãn.
initial_value = y.mean()
current_prediction = np.full_like(y, initial_value)

# Với squared error, negative gradient chính là residual.
pseudo_residual = y - current_prediction

weak_learner = DecisionTreeRegressor(
    max_depth=1,
    random_state=42,
)
weak_learner.fit(X, pseudo_residual)

learning_rate = 0.1
update = weak_learner.predict(X)
new_prediction = current_prediction + learning_rate * update

print("Initial value:", initial_value)
print("Pseudo-residual:", pseudo_residual)
print("Tree update:", update)
print("Updated prediction:", new_prediction)
~~~

Cây chỉ có độ sâu 1 nên tạo một phép chia đơn giản. Với learning rate nhỏ, dự đoán được dịch một phần về phía nhãn. Những residual còn lại sẽ là mục tiêu của vòng tiếp theo.

### 10.2. GradientBoostingRegressor

Tạo dữ liệu hồi quy giả lập và tách test:

~~~python
from sklearn.datasets import make_friedman1
from sklearn.model_selection import train_test_split, KFold, GridSearchCV
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

X_reg, y_reg = make_friedman1(
    n_samples=1800,
    n_features=10,
    noise=1.5,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X_reg, y_reg,
    test_size=0.25,
    random_state=42,
)

regressor = GradientBoostingRegressor(
    loss="squared_error",
    random_state=42,
)

param_grid = {
    "n_estimators": [100, 200],
    "learning_rate": [0.03, 0.1],
    "max_depth": [1, 2],
    "min_samples_leaf": [2, 5],
    "subsample": [0.8, 1.0],
}

reg_search = GridSearchCV(
    estimator=regressor,
    param_grid=param_grid,
    scoring="neg_root_mean_squared_error",
    cv=KFold(n_splits=5, shuffle=True, random_state=7),
    n_jobs=-1,
    refit=True,
)
reg_search.fit(X_train, y_train)

print("Best parameters:", reg_search.best_params_)
print("Best CV RMSE:", -reg_search.best_score_)
~~~

GradientBoostingRegressor là mô hình dựa trên cây, không yêu cầu StandardScaler cho các đặc trưng số như nhiều mô hình dựa trên khoảng cách. Nếu dữ liệu có missing, cần thêm bước imputation bên trong Pipeline. Nếu dữ liệu có nhóm hoặc thời gian, thay KFold bằng GroupKFold hoặc splitter theo thời gian thích hợp.

Đánh giá mô hình đã chọn trên test:

~~~python
best_regressor = reg_search.best_estimator_
reg_prediction = best_regressor.predict(X_test)

print("Test MAE:", mean_absolute_error(y_test, reg_prediction))
print("Test RMSE:", np.sqrt(mean_squared_error(y_test, reg_prediction)))
print("Test R2:", r2_score(y_test, reg_prediction))
~~~

Các chỉ số test chỉ được tính sau khi đã chọn cấu hình bằng CV. Không tiếp tục thay đổi siêu tham số dựa trên kết quả test rồi báo chính kết quả đó như đánh giá độc lập.

### 10.3. GradientBoostingClassifier

Tạo dữ liệu phân loại nhị phân có mất cân bằng vừa phải:

~~~python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split, StratifiedKFold, GridSearchCV
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    log_loss,
    balanced_accuracy_score,
    classification_report,
)

X_clf, y_clf = make_classification(
    n_samples=2200,
    n_features=12,
    n_informative=7,
    n_redundant=3,
    weights=[0.78, 0.22],
    class_sep=1.0,
    random_state=42,
)

X_train_c, X_test_c, y_train_c, y_test_c = train_test_split(
    X_clf, y_clf,
    test_size=0.25,
    stratify=y_clf,
    random_state=42,
)

classifier = GradientBoostingClassifier(
    loss="log_loss",
    random_state=42,
)

clf_param_grid = {
    "n_estimators": [100, 200],
    "learning_rate": [0.03, 0.1],
    "max_depth": [1, 2],
    "min_samples_leaf": [3, 8],
    "subsample": [0.8, 1.0],
}

clf_search = GridSearchCV(
    estimator=classifier,
    param_grid=clf_param_grid,
    scoring="roc_auc",
    cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=11),
    n_jobs=-1,
    refit=True,
)
clf_search.fit(X_train_c, y_train_c)

print("Best parameters:", clf_search.best_params_)
print("Best mean CV ROC-AUC:", clf_search.best_score_)
~~~

Lưu ý `loss="log_loss"`: mô hình tối ưu log-loss cho phân loại nhị phân. Mỗi vòng, thuật toán fit learner vào negative gradient của loss; pseudo-residual không phải nhãn sai/đúng đơn giản.

Đánh giá trên test:

~~~python
best_classifier = clf_search.best_estimator_
test_probability = best_classifier.predict_proba(X_test_c)[:, 1]
test_prediction = best_classifier.predict(X_test_c)

print("Test ROC-AUC:", roc_auc_score(y_test_c, test_probability))
print("Test Average Precision:",
      average_precision_score(y_test_c, test_probability))
print("Test log loss:", log_loss(y_test_c, test_probability))
print("Test balanced accuracy:",
      balanced_accuracy_score(y_test_c, test_prediction))
print(classification_report(y_test_c, test_prediction))
~~~

`predict` dùng threshold mặc định của classifier. Nếu chi phí FP và FN khác nhau, chọn threshold trên validation theo tiêu chí đã xác định; không dùng test để dò threshold.

### 10.4. Quan sát loss theo số vòng boosting

Với mô hình đã fit, scikit-learn cung cấp `staged_predict` để xem dự đoán sau từng số lượng cây:

~~~python
import numpy as np
import matplotlib.pyplot as plt
from sklearn.metrics import mean_squared_error

stage_train_rmse = [
    np.sqrt(mean_squared_error(y_train, prediction))
    for prediction in best_regressor.staged_predict(X_train)
]

plt.figure(figsize=(7, 4.5))
plt.plot(np.arange(1, len(stage_train_rmse) + 1), stage_train_rmse)
plt.xlabel("Number of boosting stages")
plt.ylabel("Train RMSE")
plt.title("Train RMSE theo số vòng boosting")
plt.tight_layout()
plt.show()
~~~

Đồ thị cho thấy loss trên train thường giảm khi thêm cây, nhưng không cho biết khả năng tổng quát hóa. Chọn số vòng bằng đường cong validation hoặc early stopping trên validation riêng; test chỉ dùng để đánh giá cuối sau khi đã khóa mô hình.

## 11. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Nghĩ mỗi cây được fit độc lập | Boosting là quy trình tuần tự; cây sau phụ thuộc dự đoán hiện tại. | Tính pseudo-residual sau mỗi vòng. |
| Gọi pseudo-residual luôn là residual \(y-\hat y\) | Chỉ đúng trực tiếp với squared error. | Dùng negative gradient của loss đã chọn. |
| Dùng cây quá sâu ngay từ đầu | Weak learner quá linh hoạt có thể fit nhiễu ở từng bước. | Bắt đầu với cây nông và tuning depth. |
| Tăng số cây đến khi train error bằng 0 | Có thể overfit và làm validation xấu đi. | Theo dõi validation hoặc early stopping. |
| Learning rate lớn nhưng số cây ít | Bước cập nhật lớn có thể không ổn định hoặc thiếu regularization. | Tuning learning rate cùng số cây. |
| Chọn threshold bằng test | Test bị biến thành dữ liệu phát triển. | Chọn threshold trên validation theo chi phí. |
| Xem feature importance là nguyên nhân | Importance chỉ phản ánh đóng góp dự đoán trong mô hình. | Dùng ngôn ngữ liên hệ/dự đoán; cần thiết kế nhân quả riêng. |
| Dùng KFold ngẫu nhiên cho dữ liệu thời gian/nhóm | Có thể làm thông tin giữa train và validation bị trộn. | Dùng time-aware hoặc group-aware split. |
| So sánh mô hình với metric không phù hợp | Accuracy có thể che giấu lỗi lớp hiếm hoặc chi phí sai lầm. | Chọn metric theo mục tiêu và phân phối lớp. |

## 12. Bài tập tự luyện

### Đề bài

**Bài 1 — Mô hình cộng dồn.** Viết dạng tổng của Gradient Boosting và giải thích vai trò của \(F_0\), \(h_m\), \(\rho_m\), \(\eta\).

**Bài 2 — Mô hình khởi tạo.** Với nhãn hồi quy \(y=(2,4,6,8)\) và squared error, tìm \(F_0\) tối ưu.

**Bài 3 — Residual.** Nếu nhãn là 7 và dự đoán hiện tại là 5, tính negative gradient của squared error \(L=\frac12(y-F)^2\).

**Bài 4 — Pseudo-residual logistic.** Với nhãn \(y=1\), xác suất dự đoán \(p=0{,}3\), tính negative gradient của binary cross-entropy theo logit.

**Bài 5 — Vai trò của learning rate.** Hai mô hình có cùng learner và cùng số cây; mô hình A dùng \(\eta=0{,}02\), mô hình B dùng \(\eta=0{,}2\). Mô hình nào cập nhật mạnh hơn mỗi vòng? Vì sao không thể kết luận mô hình đó tốt hơn?

**Bài 6 — Depth.** Vì sao cây độ sâu 1 thường được xem là weak learner? Nếu tăng depth lên 8, rủi ro nào có thể tăng?

**Bài 7 — Subsampling.** `subsample=0.7` có nghĩa gì trong stochastic gradient boosting? Nêu một lợi ích và một đánh đổi.

**Bài 8 — Bagging và boosting.** Nêu khác biệt về cách huấn luyện các cây trong Random Forest và Gradient Boosting.

**Bài 9 — Chọn số cây.** Training loss tiếp tục giảm nhưng validation loss tăng sau 150 cây. Bạn sẽ xử lý thế nào?

**Bài 10 — Đánh giá phân loại.** Một GradientBoostingClassifier có ROC-AUC cao nhưng log loss kém. Điều này gợi ý điều gì? Cần kiểm tra thêm những gì nếu hệ thống dùng xác suất để ra quyết định?

### Gợi ý đối chiếu

1. \(F_M=F_0+\sum_{m=1}^{M}\eta\rho_mh_m\). \(F_0\) là dự đoán nền; \(h_m\) là learner mới; \(\rho_m\) là hệ số bước; \(\eta\) shrink cập nhật để regularize.
2. \(F_0=\bar y=(2+4+6+8)/4=5\).
3. Negative gradient \(=y-F=7-5=2\).
4. Với logistic loss, negative gradient \(=y-p=1-0{,}3=0{,}7\).
5. B cập nhật mạnh gấp 10 lần A trong mỗi vòng nếu các cập nhật \(h_m,\rho_m\) tương đương. B có thể học nhanh nhưng dễ vượt quá mức cần thiết; kết quả phụ thuộc dữ liệu và validation.
6. Cây depth 1 chỉ tạo một phép chia, biểu diễn đơn giản. Depth 8 có thể tạo nhiều vùng nhỏ và tương tác sâu, làm tăng độ phức tạp và nguy cơ overfit.
7. Mỗi vòng fit cây trên khoảng 70% mẫu train được lấy theo cơ chế ngẫu nhiên của thuật toán. Có thể giảm phương sai/tăng regularization; đánh đổi là mỗi cây học từ ít mẫu hơn và kết quả có thêm biến thiên ngẫu nhiên.
8. Random Forest fit cây tương đối độc lập trên các bootstrap samples và tổng hợp; Gradient Boosting fit tuần tự, cây sau học theo negative gradient của loss hiện tại.
9. Chọn số cây dựa trên validation (ví dụ dừng gần vùng validation tốt nhất), kiểm tra ổn định qua CV; không dùng test để điều chỉnh. Có thể giảm learning rate hoặc tăng regularization nếu cần.
10. ROC-AUC đo khả năng xếp hạng, còn log loss đánh giá chất lượng xác suất và phạt dự đoán tự tin nhưng sai. Kiểm tra calibration curve, Brier score, phân phối xác suất, class imbalance và threshold/cost trên validation.

## Ghi nhớ

- Gradient Boosting xây dựng mô hình bằng cách **cộng dồn tuần tự** các weak learners để tối thiểu hóa một loss.
- Mỗi vòng tính negative gradient của loss theo dự đoán hiện tại; learner mới xấp xỉ đại lượng đó.
- Với squared error, pseudo-residual trùng residual \(y-\hat y\); với logistic loss, pseudo-residual nhị phân là \(y-p\).
- Learning rate, số cây, độ sâu, số mẫu trong lá và subsampling là các công cụ regularization quan trọng.
- Bagging/Random Forest tổng hợp các cây fit độc lập tương đối; Gradient Boosting thêm cây tuần tự theo hướng cải thiện loss.
- Chọn siêu tham số và threshold bằng validation/CV; giữ test độc lập cho đánh giá cuối.
- Feature importance và xác suất dự đoán không tự chứng minh quan hệ nhân quả hoặc calibration tốt.
