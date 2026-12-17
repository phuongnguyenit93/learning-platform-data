# Kiểm tra xác suất sau thay đổi tỷ lệ lớp huấn luyện

## 1. Vì sao cần kiểm tra lại xác suất?

Trong bài toán phân loại mất cân bằng, nhóm phát triển thường tăng mẫu lớp thiểu số, giảm mẫu lớp đa số hoặc dùng trọng số lớp để mô hình chú ý hơn tới lớp quan trọng. Những kỹ thuật này có thể cải thiện khả năng nhận diện lớp hiếm, nhưng cũng làm thay đổi phân phối mà mô hình nhìn thấy trong lúc huấn luyện.

Vì vậy, xác suất do mô hình dự đoán sau khi huấn luyện có thể không còn phản ánh trực tiếp xác suất xảy ra trong môi trường triển khai. Ví dụ, nếu tỷ lệ gian lận thực tế là 1% nhưng tập huấn luyện sau oversampling có 50% giao dịch gian lận, mô hình được học trên một tỷ lệ lớp khác xa tỷ lệ vận hành. Một dự đoán 0,8 từ mô hình không nhất thiết có nghĩa giao dịch đó có 80% khả năng gian lận trong quần thể thực tế.

**Kiểm tra xác suất sau thay đổi tỷ lệ lớp huấn luyện** là quá trình đánh giá xem xác suất dự đoán có còn được hiệu chỉnh (calibrated) với phân phối mục tiêu hay không, xác định ảnh hưởng của thay đổi prior lớp và điều chỉnh hoặc hiệu chỉnh lại xác suất khi các giả định phù hợp.

Trong mô-đun **AI_MACHINE_LEARNING**, bài học này nối kỹ thuật xử lý dữ liệu mất cân bằng với đánh giá mô hình. Người học cần phân biệt khả năng xếp hạng mẫu với độ tin cậy của xác suất, biết khi nào có thể hiệu chỉnh theo prior lớp và hiểu vì sao validation/test phải giữ tỷ lệ lớp đại diện cho môi trường triển khai.

Sau bài học, bạn có thể:

- Phân biệt tỷ lệ lớp trong train, validation/test và môi trường triển khai.
- Giải thích vì sao oversampling, undersampling và class weighting có thể làm thay đổi xác suất dự đoán.
- Phân biệt discrimination với probability calibration.
- Suy ra công thức điều chỉnh xác suất khi chỉ prior lớp thay đổi.
- Áp dụng hiệu chỉnh prior cho phân loại nhị phân và đa lớp.
- Nhận biết điều kiện khiến công thức prior correction không còn đáng tin, đặc biệt với SMOTE.
- Kiểm tra calibration bằng reliability diagram, Brier score và log loss.
- Đặt resampling đúng trong pipeline và đánh giá trên phân phối tự nhiên.
- Chọn ngưỡng quyết định sau khi đã xem xét prevalence và chi phí sai lầm.

## 2. Ba phân phối cần phân biệt

Khi xử lý dữ liệu mất cân bằng, cần ghi rõ tỷ lệ lớp ở ba nơi:

1. **Tập huấn luyện trước resampling:** phản ánh dữ liệu gốc được dùng để phát triển mô hình.
2. **Tập huấn luyện sau resampling hoặc phân phối hiệu dụng do class weighting:** là phân phối mà thuật toán tối ưu đang nhìn thấy hoặc nhấn mạnh.
3. **Phân phối mục tiêu khi triển khai:** tỷ lệ lớp trong quần thể mà hệ thống sẽ dự đoán.

Ký hiệu tỷ lệ lớp dương:

\[
\pi=P(Y=1),\qquad 1-\pi=P(Y=0).
\]

Để phân biệt các phân phối, dùng:

- \(\pi_{train}\): tỷ lệ lớp dương trong dữ liệu train gốc.
- \(\pi_s\): tỷ lệ lớp dương sau resampling hoặc trong phân phối lấy mẫu dùng để học.
- \(\pi_{target}\): tỷ lệ lớp dương mục tiêu khi triển khai.

Ví dụ, một hệ thống phát hiện giao dịch gian lận có thể có:

| Nơi dữ liệu | Tỷ lệ giao dịch gian lận |
| --- | ---: |
| Train gốc | 1% |
| Train sau oversampling | 50% |
| Môi trường triển khai dự kiến | 1,2% |

Tỷ lệ 50% có thể hữu ích cho quá trình học, nhưng không nên mặc định là tỷ lệ lớp trong môi trường thực. Validation và test dùng để đánh giá vận hành cần giữ prevalence tự nhiên hoặc được lấy mẫu theo một thiết kế có thể hiệu chỉnh trọng số.

### 2.1. Prior lớp và xác suất hậu nghiệm

Prior lớp là xác suất của nhãn trước khi quan sát đặc trưng:

\[
P(Y=1)=\pi.
\]

Xác suất hậu nghiệm là xác suất lớp sau khi đã quan sát đặc trưng \(x\):

\[
P(Y=1\mid X=x).
\]

Mô hình phân loại xác suất thường trả về một ước lượng của xác suất hậu nghiệm. Khi tỷ lệ lớp trong dữ liệu học khác tỷ lệ mục tiêu, prior thay đổi có thể làm xác suất hậu nghiệm thay đổi ngay cả khi quan hệ đặc trưng trong từng lớp giữ nguyên.

## 3. Discrimination và calibration là hai thuộc tính khác nhau

**Discrimination** mô tả khả năng xếp hạng mẫu dương cao hơn mẫu âm. ROC AUC và average precision thường được dùng để đo khả năng phân biệt/xếp hạng.

**Calibration** mô tả mức độ phù hợp giữa xác suất dự đoán và tần suất xảy ra thực tế. Nếu mô hình dự đoán xác suất 0,8 cho một nhóm lớn các trường hợp, khoảng 80% trường hợp trong nhóm đó nên thực sự là dương nếu mô hình được hiệu chỉnh tốt.

Một mô hình có thể xếp hạng tốt nhưng xác suất bị lệch. Ví dụ, mọi xác suất có thể bị đẩy lên cao do mô hình học trên tập đã oversample, trong khi thứ tự các mẫu gần như giữ nguyên.

### 3.1. Ví dụ về calibration

Giả sử có 100 dự đoán được chia thành nhóm có xác suất quanh 0,7. Nếu khoảng 70 mẫu thực sự thuộc lớp dương, nhóm dự đoán đó có calibration tốt. Nếu chỉ 20 mẫu là dương, mô hình đang quá tự tin (over-confident) ở vùng xác suất này.

Calibration được đánh giá theo nhóm xác suất, không chỉ bằng cách xem một dự đoán riêng lẻ. Một dự đoán 0,9 có thể đúng hoặc sai; điều quan trọng là tần suất thực tế trên nhiều dự đoán tương tự.

### 3.2. Thay đổi prior có thể giữ thứ hạng

Trong điều kiện chỉ prior lớp thay đổi và xác suất được hiệu chỉnh đúng theo phân phối lấy mẫu, công thức điều chỉnh nhị phân là một phép biến đổi đơn điệu theo xác suất ban đầu. Do đó, thứ hạng mẫu thường được giữ nguyên, trong khi giá trị xác suất thay đổi.

Điều này giải thích vì sao ROC AUC có thể gần như không đổi sau prior correction, nhưng precision tại một ngưỡng cố định và độ tin cậy của xác suất có thể thay đổi đáng kể. Các metric phụ thuộc prevalence như precision và PR AUC cũng cần được diễn giải theo phân phối đánh giá.

## 4. Vì sao resampling làm thay đổi xác suất?

Giả sử dữ liệu gốc có tỷ lệ lớp dương \(\pi\). Sau khi oversampling lớp dương hoặc undersampling lớp âm, thuật toán học trên một phân phối có prior mới \(\pi_s\).

Nếu mô hình tối ưu log loss trên phân phối đã thay đổi và học đủ tốt, xác suất mà mô hình ước lượng gần với:

\[
P_s(Y=1\mid X=x),
\]

trong đó chỉ số \(s\) biểu thị phân phối lấy mẫu sau resampling.

Nếu tỷ lệ lớp mục tiêu là \(\pi_{target}\), xác suất cần dùng trong môi trường đó là:

\[
P_{target}(Y=1\mid X=x).
\]

Hai xác suất có thể khác nhau vì prior lớp khác nhau. Nếu chỉ thay đổi số lượng mẫu theo lớp mà không thay đổi phân phối đặc trưng bên trong từng lớp, có thể điều chỉnh bằng công thức prior probability correction ở phần tiếp theo.

### 4.1. Random oversampling

Random oversampling lấy lại mẫu lớp thiểu số hiện có, thường bằng cách lặp lại mẫu. Nếu việc lấy mẫu chỉ phụ thuộc vào nhãn lớp và các mẫu trong mỗi lớp được lấy ngẫu nhiên, phân phối \(P(X\mid Y)\) trong từng lớp về kỳ vọng được giữ nguyên, còn prior lớp thay đổi.

Đây là trường hợp phù hợp nhất với giả định prior shift. Tuy nhiên, lặp lại quan sát không tạo thêm thông tin độc lập và có thể làm mô hình quá khớp các mẫu bị lặp.

### 4.2. Random undersampling

Random undersampling bỏ bớt mẫu lớp đa số. Nếu chọn ngẫu nhiên trong lớp đa số, phân phối đặc trưng có điều kiện theo lớp được giữ gần như nguyên về mặt kỳ vọng, nhưng số dữ liệu huấn luyện giảm và prior lớp thay đổi.

Nếu undersampling chọn mẫu dựa trên đặc trưng hoặc độ khó, nó có thể làm thay đổi cả \(P(X\mid Y)\), nên prior correction đơn giản có thể không đủ.

### 4.3. Class weighting

Class weighting không nhất thiết thay đổi số hàng trong dữ liệu, nhưng thay đổi mức đóng góp của từng lớp vào hàm mất mát. Với trọng số lớp không đổi theo đặc trưng, nghiệm tối ưu của weighted log loss tương ứng với một posterior đã bị biến đổi theo trọng số lớp.

Vì vậy, xác suất đầu ra từ mô hình dùng class weighting cũng cần được kiểm tra calibration. Không nên cho rằng chỉ resampling mới ảnh hưởng đến xác suất.

### 4.4. SMOTE và các phương pháp tạo mẫu tổng hợp

SMOTE tạo điểm mới bằng nội suy giữa các mẫu thiểu số. Khác với random oversampling, nó có thể thay đổi phân phối đặc trưng trong lớp thiểu số:

\[
P_s(X\mid Y=1)\ne P_{target}(X\mid Y=1).
\]

Khi đó, khác biệt giữa train và deployment không còn chỉ nằm ở prior lớp. Công thức điều chỉnh prior thuần túy không bảo đảm khôi phục xác suất đúng. Với SMOTE, cần kiểm tra calibration trên validation có phân phối tự nhiên và có thể cần fit bộ hiệu chỉnh xác suất trên dữ liệu đại diện.

## 5. Giả định prior probability shift

Prior correction dựa trên giả định thường được gọi là **prior probability shift** hoặc **label shift**:

\[
P_{target}(X\mid Y)=P_s(X\mid Y),
\]

trong khi:

\[
P_{target}(Y)\ne P_s(Y).
\]

Nói cách khác, tỷ lệ lớp thay đổi nhưng phân phối đặc trưng bên trong mỗi lớp được giả định giữ nguyên.

Giả định này có thể hợp lý khi ta lấy mẫu ngẫu nhiên theo lớp từ dữ liệu gốc, chẳng hạn random oversampling hoặc case-control sampling. Nó có thể không hợp lý khi:

- SMOTE hoặc augmentation làm thay đổi phân phối đặc trưng.
- Chọn mẫu theo độ khó, theo điểm số hoặc theo một đặc trưng cụ thể.
- Quan hệ giữa đặc trưng và nhãn thay đổi theo thời gian (concept drift).
- Thiết bị, quy trình thu thập hoặc định nghĩa nhãn thay đổi.
- Có covariate shift hoặc domain shift ngoài thay đổi prior lớp.

Không thể xác nhận hoàn toàn giả định chỉ bằng cách so sánh tỷ lệ lớp. Cần kiểm tra dữ liệu theo lớp, quy trình lấy mẫu và hiệu năng/calibration trên một tập đại diện cho môi trường mục tiêu.

## 6. Suy ra công thức điều chỉnh xác suất nhị phân

Gọi:

\[
p_s=P_s(Y=1\mid X=x),
\]

là xác suất mô hình ước lượng trên phân phối đã thay đổi prior. Theo định lý Bayes:

\[
\frac{P_s(Y=1\mid x)}{P_s(Y=0\mid x)}
=\frac{P_s(x\mid Y=1)}{P_s(x\mid Y=0)}
\cdot\frac{\pi_s}{1-\pi_s}.
\]

Với giả định prior shift, likelihood ratio không đổi giữa hai phân phối. Vì vậy odds ở phân phối mục tiêu là:

\[
\frac{P_{target}(Y=1\mid x)}{P_{target}(Y=0\mid x)}
=\frac{p_s}{1-p_s}
\cdot
\frac{\pi_{target}/(1-\pi_{target})}
{\pi_s/(1-\pi_s)}.
\]

Đặt:

\[
r=\frac{\pi_{target}(1-\pi_s)}
{(1-\pi_{target})\pi_s}.
\]

Khi đó odds mục tiêu bằng odds lấy mẫu nhân với \(r\). Chuyển odds trở lại xác suất:

\[
\boxed{
p_{target}=\frac{r p_s}{1-p_s+r p_s}
}
\]

Đây là công thức điều chỉnh xác suất theo prior lớp cho phân loại nhị phân.

### 6.1. Dạng log-odds

Vì odds và logit liên hệ qua:

\[
\operatorname{logit}(p)=\log\frac{p}{1-p},
\]

ta có dạng tương đương:

\[
\operatorname{logit}(p_{target})
=\operatorname{logit}(p_s)
+\operatorname{logit}(\pi_{target})
-\operatorname{logit}(\pi_s).
\]

Với mô hình logistic regression được đặc tả phù hợp, điều chỉnh này tương đương dịch intercept trong điều kiện lý tưởng. Trong thực tế, mô hình có thể chưa được calibration, nên công thức là một bước điều chỉnh theo giả định chứ không phải bảo đảm xác suất hoàn hảo.

### 6.2. Ví dụ số

Giả sử:

- Tỷ lệ lớp dương sau oversampling: \(\pi_s=0,50\).
- Tỷ lệ lớp dương mục tiêu: \(\pi_{target}=0,01\).
- Mô hình trả xác suất trên phân phối đã oversample: \(p_s=0,80\).

Ta có:

\[
r=\frac{0,01(1-0,50)}{(1-0,01)0,50}
=\frac{0,005}{0,495}\approx0,010101.
\]

Do đó:

\[
p_{target}=\frac{0,010101\times0,80}
{0,20+0,010101\times0,80}
\approx0,0388.
\]

Xác suất 0,80 trên phân phối đã cân bằng trở thành khoảng 0,039 trên phân phối có prevalence 1%, nếu giả định prior shift và calibration của mô hình trên phân phối lấy mẫu được thỏa mãn. Đây là thay đổi lớn, cho thấy không thể diễn giải trực tiếp xác suất sau oversampling như xác suất triển khai.

### 6.3. Kiểm tra chiều điều chỉnh

Nếu \(\pi_{target}<\pi_s\), prior mục tiêu ít lớp dương hơn, xác suất sau điều chỉnh thường giảm. Nếu \(\pi_{target}>\pi_s\), xác suất thường tăng.

Nếu \(\pi_{target}=\pi_s\), ta có \(r=1\) và \(p_{target}=p_s\). Đây là kiểm tra đơn giản để phát hiện lỗi đảo tử/mẫu trong công thức.

## 7. Điều chỉnh xác suất cho nhiều lớp

Với \(C\) lớp, gọi \(p_s(k\mid x)\) là xác suất lớp \(k\) theo phân phối huấn luyện đã lấy mẫu, \(\pi_{s,k}\) là prior lớp trong phân phối đó và \(\pi_{target,k}\) là prior mục tiêu.

Theo giả định label shift, xác suất chưa chuẩn hóa ở phân phối mục tiêu là:

\[
q_k(x)=p_s(k\mid x)\frac{\pi_{target,k}}{\pi_{s,k}}.
\]

Chuẩn hóa để tổng bằng 1:

\[
\boxed{
p_{target}(k\mid x)=
\frac{p_s(k\mid x)\,\pi_{target,k}/\pi_{s,k}}
{\sum_{j=1}^{C}p_s(j\mid x)\,\pi_{target,j}/\pi_{s,j}}
}
\]

Điều kiện là mọi lớp mục tiêu có prior dương phải có hỗ trợ trong dữ liệu huấn luyện; nếu một lớp không xuất hiện trong train thì không thể khôi phục xác suất của lớp đó chỉ bằng phép hiệu chỉnh prior.

## 8. Ảnh hưởng của class weighting

Với bài toán nhị phân, giả sử mô hình tối ưu weighted log loss với trọng số \(w_1\) cho lớp dương và \(w_0\) cho lớp âm. Trong trường hợp mô hình đủ linh hoạt và tối ưu đúng kỳ vọng, xác suất tối ưu của weighted loss có dạng:

\[
q(x)=\frac{w_1p(x)}{w_1p(x)+w_0(1-p(x))},
\]

trong đó \(p(x)\) là posterior theo phân phối dữ liệu gốc.

Odds của đầu ra weighted là:

\[
\frac{q(x)}{1-q(x)}
=\frac{w_1}{w_0}\frac{p(x)}{1-p(x)}.
\]

Do đó, trong điều kiện lý tưởng có thể khôi phục odds ban đầu bằng cách chia odds dự đoán cho \(w_1/w_0\). Tuy nhiên, regularization, mô hình sai đặc tả, thuật toán tối ưu chưa hội tụ và các cơ chế trọng số phức tạp có thể làm quan hệ này không chính xác.

Thực hành an toàn là kiểm tra calibration trên validation có prevalence mục tiêu. Không áp dụng đồng thời nhiều hệ số điều chỉnh theo prior và class weight nếu chưa suy ra rõ chúng biểu diễn thay đổi nào; nếu không, có thể hiệu chỉnh hai lần.

## 9. Kiểm tra calibration sau resampling

Sau khi huấn luyện, cần dùng dữ liệu validation chưa resample và có phân phối gần môi trường mục tiêu để đánh giá xác suất.

### 9.1. Reliability diagram

Chia dự đoán thành các bin theo xác suất. Với bin \(b\):

- Xác suất dự đoán trung bình: trung bình các \(p_i\) trong bin.
- Tần suất dương thực tế: trung bình các nhãn \(y_i\) trong bin.

Nếu mô hình calibrated, hai đại lượng này gần nhau. Trên reliability diagram, đường lý tưởng nằm trên đường chéo \(y=x\).

Các bin có ít mẫu có thể dao động mạnh. Nên báo cáo số mẫu mỗi bin hoặc dải bất định, và thử số bin phù hợp với kích thước validation.

### 9.2. Brier score

Với phân loại nhị phân, Brier score là:

\[
BS=\frac{1}{N}\sum_{i=1}^{N}(p_i-y_i)^2.
\]

Giá trị nhỏ hơn thường tốt hơn. Brier score phản ánh cả calibration và khả năng phân biệt theo một cách tổng hợp, vì vậy không nên xem nó là thước đo calibration thuần túy trong mọi trường hợp.

### 9.3. Log loss

Log loss nhị phân là:

\[
LL=-\frac{1}{N}\sum_{i=1}^{N}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

Log loss phạt mạnh những dự đoán tự tin nhưng sai. Cần clip xác suất trong mã để tránh log(0), đồng thời không dùng clipping quá mạnh để che giấu vấn đề calibration.

### 9.4. Calibration intercept và slope

Một cách kiểm tra sâu hơn là fit hồi quy logistic hiệu chỉnh trên logit của xác suất dự đoán:

\[
\operatorname{logit}P(Y=1)=a+b\operatorname{logit}(p).
\]

Lý tưởng, intercept \(a\) gần 0 và slope \(b\) gần 1. Intercept khác 0 có thể chỉ ra dự đoán lệch tổng thể; slope nhỏ hơn 1 thường gợi ý xác suất quá cực đoan, còn slope lớn hơn 1 có thể gợi ý dự đoán chưa đủ cực đoan. Đây là chẩn đoán phụ thuộc mô hình hồi quy calibration và dữ liệu đánh giá.

## 10. Hiệu chỉnh xác suất bằng dữ liệu đại diện

Prior correction là một lựa chọn khi giả định label shift có cơ sở. Một lựa chọn khác là fit calibrator trực tiếp trên dữ liệu validation có prevalence đại diện cho môi trường triển khai.

Các phương pháp thường gặp:

- **Platt scaling:** fit mô hình logistic trên điểm số hoặc logit đầu ra để ánh xạ thành xác suất.
- **Isotonic regression:** học ánh xạ đơn điệu linh hoạt hơn, nhưng cần nhiều dữ liệu hơn để tránh overfit.
- **Temperature scaling:** điều chỉnh độ sắc của logits, thường dùng trong phân loại nhiều lớp và mạng nơ-ron.

Calibrator phải được fit bằng dự đoán trên dữ liệu không dùng để fit mô hình cơ sở, thường là validation holdout hoặc dự đoán out-of-fold. Nếu dùng lại dự đoán trên chính dữ liệu đã fit mô hình cơ sở, calibrator có thể học trên dự đoán quá lạc quan.

### 10.1. Chọn giữa prior correction và calibration

| Tình huống | Hướng xử lý |
| --- | --- |
| Random oversampling/undersampling theo lớp; prior mục tiêu biết rõ; calibration trên phân phối lấy mẫu hợp lý | Prior correction có cơ sở để thử |
| SMOTE hoặc augmentation làm thay đổi phân phối đặc trưng | Kiểm tra trên validation tự nhiên; cân nhắc calibrator học từ dữ liệu đại diện |
| Mô hình có calibration kém ngay cả trên validation cùng prior | Fit calibrator trên dữ liệu đại diện hoặc cải thiện mô hình |
| Prevalence triển khai thay đổi theo thời gian | Theo dõi prior và calibration; cập nhật hiệu chỉnh khi có nhãn phù hợp |
| Có đủ validation đại diện và dự đoán ngoài mẫu | Có thể fit calibrator trực tiếp để ánh xạ score tới xác suất mục tiêu |

Không áp dụng prior correction rồi lại fit một calibrator trên cùng dữ liệu mà không hiểu calibrator đang học điều gì. Calibrator có thể đã hấp thụ thay đổi prior; cộng thêm một lần điều chỉnh prior có thể gây hiệu chỉnh quá mức.

## 11. Ngưỡng quyết định sau khi điều chỉnh xác suất

Xác suất và quyết định nhãn là hai bước khác nhau. Sau khi có xác suất phù hợp với phân phối mục tiêu, cần chọn ngưỡng dựa trên chi phí sai lầm hoặc yêu cầu vận hành.

Với bài toán nhị phân, giả sử:

- \(C_{FP}\): chi phí của false positive.
- \(C_{FN}\): chi phí của false negative.

Nếu dự đoán dương, chi phí kỳ vọng là \(C_{FP}(1-p)\). Nếu dự đoán âm, chi phí kỳ vọng là \(C_{FN}p\). Chọn dương khi:

\[
C_{FP}(1-p)\leq C_{FN}p.
\]

Suy ra ngưỡng Bayes:

\[
\boxed{p\geq\frac{C_{FP}}{C_{FP}+C_{FN}}}.
\]

Ngưỡng này giả định chi phí đã biết, quyết định độc lập theo từng mẫu và không có ràng buộc công suất hoặc can thiệp. Trong hệ thống thực, có thể cần tối ưu thêm theo năng lực xử lý, SLA, fairness hoặc chính sách nghiệp vụ.

Nếu dùng ngưỡng 0,5 trên xác suất sau oversampling mà không điều chỉnh, số lượng cảnh báo có thể cao hơn nhiều so với dự kiến. Sau prior correction, ngưỡng phải được áp dụng trên xác suất mục tiêu. Nếu threshold được chọn thực nghiệm, hãy chọn trên validation đại diện và khóa trước khi test.

## 12. Quy trình kiểm tra xác suất sau thay đổi tỷ lệ lớp

1. **Ghi lại prevalence gốc:** tính tỷ lệ lớp trong train trước resampling.
2. **Ghi lại prevalence học:** tính tỷ lệ lớp sau resampling hoặc mô tả class weights.
3. **Xác định prevalence mục tiêu:** lấy từ dữ liệu vận hành đại diện hoặc giả định được phê duyệt.
4. **Kiểm tra cách thay đổi dữ liệu:** lấy mẫu ngẫu nhiên theo lớp hay tạo mẫu tổng hợp/chọn mẫu theo đặc trưng.
5. **Tách dữ liệu trước resampling:** validation và test không được resample nếu dùng để ước lượng phân phối mục tiêu.
6. **Huấn luyện trong pipeline:** mọi sampler chỉ fit trên training fold.
7. **Tạo xác suất ngoài mẫu:** dùng validation holdout hoặc out-of-fold predictions.
8. **Đánh giá calibration:** reliability diagram, Brier score, log loss và các nhóm xác suất.
9. **Thử prior correction nếu giả định phù hợp:** ghi rõ \(\pi_s\), \(\pi_{target}\) và công thức.
10. **So sánh trước và sau hiệu chỉnh:** đánh giá calibration và discrimination trên cùng validation.
11. **Chọn ngưỡng quyết định:** dựa trên chi phí và yêu cầu vận hành, không mặc định 0,5.
12. **Đánh giá cuối:** chỉ dùng test độc lập sau khi quy trình hiệu chỉnh và ngưỡng đã được chốt.
13. **Theo dõi triển khai:** kiểm tra prevalence, calibration drift và chất lượng nhãn theo thời gian.

## 13. Triển khai Python: prior correction cho xác suất nhị phân

Hàm dưới đây điều chỉnh xác suất từ prior lớp dương \(\pi_s\) sang prior mục tiêu \(\pi_{target}\). Hàm giả định xác suất đầu vào đã được calibration trên phân phối lấy mẫu và giả định label shift là hợp lý.

~~~python
import numpy as np
from scipy.special import expit, logit


def adjust_binary_prior(probability_sampled, prior_sampled, prior_target):
    """Điều chỉnh posterior nhị phân theo thay đổi prior lớp.

    probability_sampled: P_s(Y=1 | X=x)
    prior_sampled:       P_s(Y=1)
    prior_target:        P_target(Y=1)

    Giả định P_target(X | Y) = P_s(X | Y).
    """
    if not 0.0 < prior_sampled < 1.0:
        raise ValueError("prior_sampled phải nằm trong (0, 1)")
    if not 0.0 < prior_target < 1.0:
        raise ValueError("prior_target phải nằm trong (0, 1)")

    p = np.asarray(probability_sampled, dtype=float)
    if np.any(~np.isfinite(p)) or np.any((p < 0.0) | (p > 1.0)):
        raise ValueError("Xác suất đầu vào phải hữu hạn và nằm trong [0, 1]")

    # Clip để logit hữu hạn khi đầu vào bằng đúng 0 hoặc 1.
    eps = np.finfo(float).eps
    p = np.clip(p, eps, 1.0 - eps)

    adjusted_logit = (
        logit(p)
        + logit(prior_target)
        - logit(prior_sampled)
    )
    return expit(adjusted_logit)


sampled_probabilities = np.array([0.20, 0.50, 0.80, 0.95])
corrected_probabilities = adjust_binary_prior(
    probability_sampled=sampled_probabilities,
    prior_sampled=0.50,
    prior_target=0.01,
)

print("Xác suất trên phân phối đã lấy mẫu:", sampled_probabilities)
print("Xác suất sau prior correction:", np.round(corrected_probabilities, 4))
~~~

### 13.1. Kiểm tra các tính chất cơ bản

~~~python
# Nếu prior không thay đổi, xác suất phải giữ nguyên (trong sai số số học).
same_prior = adjust_binary_prior(
    np.array([0.1, 0.5, 0.9]),
    prior_sampled=0.2,
    prior_target=0.2,
)
assert np.allclose(same_prior, [0.1, 0.5, 0.9])

# Khi prior mục tiêu thấp hơn prior lấy mẫu, xác suất dương giảm.
lower_prior = adjust_binary_prior(
    np.array([0.2, 0.5, 0.8]),
    prior_sampled=0.5,
    prior_target=0.01,
)
assert np.all(lower_prior < np.array([0.2, 0.5, 0.8]))
~~~

Hai kiểm tra này xác nhận chiều của công thức và trường hợp prior không đổi. Chúng không chứng minh mô hình đã calibration hoặc giả định label shift đúng; các điều đó cần được kiểm tra bằng dữ liệu đại diện.

## 14. Ví dụ pipeline huấn luyện có oversampling và kiểm tra trên validation tự nhiên

Ví dụ sau minh họa random oversampling cho Logistic Regression. Giả sử `X_train`, `y_train` là dữ liệu train gốc; `X_valid`, `y_valid` là validation được giữ theo phân phối tự nhiên. `prior_target` phải đến từ nguồn prevalence mục tiêu độc lập hoặc một ước lượng đã được xác định trước, không lấy tùy tiện từ test.

~~~python
import numpy as np

from imblearn.over_sampling import RandomOverSampler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler


# 1. Ghi nhận prior trong train gốc.
prior_train = float(np.mean(np.asarray(y_train) == 1))

# 2. Fit scaler chỉ trên train gốc.
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_valid_scaled = scaler.transform(X_valid)

# 3. Resample chỉ phần train.
sampler = RandomOverSampler(
    sampling_strategy=1.0,
    random_state=42,
)
X_resampled, y_resampled = sampler.fit_resample(
    X_train_scaled,
    y_train,
)
prior_sampled = float(np.mean(np.asarray(y_resampled) == 1))

# 4. Fit mô hình trên dữ liệu đã resample.
model = LogisticRegression(max_iter=2000)
model.fit(X_resampled, y_resampled)

# 5. Dự đoán trên validation tự nhiên.
p_sampled = model.predict_proba(X_valid_scaled)[:, 1]

# 6. Điều chỉnh theo prior mục tiêu đã biết/được ước lượng độc lập.
prior_target = 0.01
p_corrected = adjust_binary_prior(
    p_sampled,
    prior_sampled=prior_sampled,
    prior_target=prior_target,
)

# 7. Đánh giá xác suất trước và sau điều chỉnh.
print("Prior train gốc:", prior_train)
print("Prior sau oversampling:", prior_sampled)
print("Brier trước correction:", brier_score_loss(y_valid, p_sampled))
print("Brier sau correction:", brier_score_loss(y_valid, p_corrected))
print("Log loss trước correction:", log_loss(y_valid, p_sampled))
print("Log loss sau correction:", log_loss(y_valid, p_corrected))
print("ROC AUC trước correction:", roc_auc_score(y_valid, p_sampled))
print("ROC AUC sau correction:", roc_auc_score(y_valid, p_corrected))
~~~

### 14.1. Điều gì cần kiểm tra trong ví dụ?

- `RandomOverSampler` chỉ được fit trên train; validation giữ nguyên tỷ lệ lớp.
- Scaler được fit trên train gốc trước resampling. Với SMOTE, scaling trước bước tạo láng giềng cũng quan trọng vì khoảng cách phụ thuộc thang đo.
- `prior_sampled` được tính từ nhãn sau resampling thay vì giả định tỷ lệ đạt đúng 50% trong mọi cấu hình.
- `prior_target` phải phản ánh môi trường triển khai. Giá trị minh họa 0,01 cần được thay bằng prevalence có căn cứ.
- Brier và log loss đánh giá chất lượng xác suất trên validation tự nhiên. Kết quả trước/sau correction cần được so sánh.
- ROC AUC có thể gần như giữ nguyên dưới prior correction đơn điệu; nếu thay đổi đáng kể, cần kiểm tra dữ liệu hoặc cách triển khai.

Trong ví dụ này, mô hình logistic được fit bằng log loss trên dữ liệu oversampled. Công thức prior correction vẫn chỉ là một hiệu chỉnh theo giả định; regularization và sai đặc tả mô hình có thể khiến xác suất ban đầu chưa calibration. Nếu calibration còn kém, cần fit calibrator bằng dự đoán ngoài mẫu trên dữ liệu đại diện.

### 14.2. Dùng với SMOTE

Nếu thay `RandomOverSampler` bằng `SMOTE`, phải đặt SMOTE trong training fold và không được resample validation/test. Tuy nhiên, vì SMOTE thay đổi phân phối đặc trưng, không nên mặc định prior correction đã đủ. Hãy đánh giá calibration trên validation tự nhiên và cân nhắc calibrator được fit trên dữ liệu đại diện.

## 15. Theo dõi prevalence và calibration drift sau triển khai

Prevalence lớp có thể thay đổi theo mùa vụ, chiến dịch, khu vực hoặc hành vi người dùng. Một mô hình đã calibration hôm nay có thể lệch sau vài tháng.

Các chỉ báo nên theo dõi:

- Tỷ lệ lớp dương quan sát được khi nhãn đã có.
- Phân phối xác suất dự đoán và tỷ lệ dự đoán vượt ngưỡng.
- Brier score, log loss và reliability diagram theo cửa sổ thời gian.
- Calibration theo nhóm quan trọng.
- Precision, recall và số lượng cảnh báo sau khi nhãn được xác nhận.
- Thay đổi trong đặc trưng đầu vào hoặc nguồn dữ liệu.

Nếu prevalence thay đổi nhưng \(P(X\mid Y)\) gần như giữ nguyên, prior correction có thể giúp cập nhật xác suất. Nếu quan hệ đặc trưng-nhãn cũng thay đổi, chỉ thay prior là không đủ; cần điều tra drift, cập nhật mô hình và đánh giá lại toàn bộ quy trình.

Không dùng tỷ lệ dự đoán dương của mô hình làm bằng chứng duy nhất về prevalence thật. Dự đoán có thể chưa calibration và tạo ra vòng lặp tự xác nhận. Cần nhãn thực tế từ một mẫu được kiểm tra phù hợp hoặc một nguồn ước lượng prevalence có cơ sở.

## 16. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Diễn giải xác suất sau oversampling như xác suất triển khai | Đánh giá quá cao rủi ro lớp dương | Kiểm tra calibration và prior mục tiêu |
| Dùng tỷ lệ lớp sau resampling làm prevalence triển khai | Xác suất bị lệch theo phân phối nhân tạo | Ghi riêng prior train, prior sampled và prior target |
| Áp dụng prior correction khi SMOTE đã thay đổi \(P(X\mid Y)\) | Công thức không còn được bảo đảm | Kiểm tra calibration trên validation tự nhiên và dùng calibrator khi cần |
| Resample cả validation hoặc test | Đánh giá sai prevalence và gây leakage | Resample chỉ trong training fold |
| Fit scaler hoặc sampler trước khi chia fold | Thông tin validation lọt vào quá trình học | Dùng pipeline và fit từng bước trên train fold |
| Cho rằng ROC AUC tốt đồng nghĩa xác suất tốt | Bỏ qua calibration | Báo cáo thêm Brier, log loss và reliability diagram |
| Dùng ngưỡng 0,5 mặc định sau khi đổi prior | Quyết định không phản ánh chi phí hoặc prevalence | Chọn ngưỡng trên xác suất mục tiêu và validation |
| Hiệu chỉnh prior hai lần | Xác suất bị đẩy quá xa | Ghi rõ mỗi phép biến đổi và kiểm tra calibration sau cùng |
| Ước lượng prior mục tiêu từ test sau khi xem kết quả | Test bị dùng để điều chỉnh mô hình | Dùng nguồn prevalence độc lập hoặc quy trình ước lượng định trước |
| Chỉ xem calibration toàn cục | Che giấu vùng xác suất hoặc nhóm bị lệch | Kiểm tra reliability theo bin và nhóm quan trọng |
| Theo dõi prevalence bằng tỷ lệ dự đoán của chính mô hình | Vòng lặp tự xác nhận khi mô hình lệch | Dùng nhãn kiểm chứng hoặc mẫu audit đại diện |

## 17. Bài tập tự luyện

### Bài 1 — Phân biệt các prior

Một tập train có 2% mẫu dương. Sau random oversampling, tỷ lệ dương là 40%. Môi trường triển khai dự kiến có prevalence 1,5%.

1. Xác định \(\pi_{train}\), \(\pi_s\) và \(\pi_{target}\).
2. Vì sao không nên dùng trực tiếp xác suất đầu ra sau oversampling?
3. Điều kiện nào cần được xem xét trước khi dùng prior correction?

### Bài 2 — Tính prior correction

Một mô hình đã được calibration trên phân phối lấy mẫu với \(\pi_s=0,5\). Mô hình dự đoán \(p_s=0,8\). Prevalence mục tiêu là \(\pi_{target}=0,01\).

1. Tính hệ số \(r\).
2. Tính xác suất mục tiêu \(p_{target}\).
3. Giải thích vì sao xác suất giảm mạnh.
4. Nếu prior mục tiêu bằng prior lấy mẫu, kết quả điều chỉnh là gì?

### Bài 3 — Calibration và discrimination

Sau prior correction, ROC AUC gần như không đổi nhưng Brier score giảm đáng kể trên validation tự nhiên.

1. Vì sao hai kết quả này không mâu thuẫn?
2. Metric nào phản ánh khả năng xếp hạng?
3. Metric nào phản ánh sai số xác suất?
4. Có thể kết luận mô hình đã calibration hoàn hảo không? Vì sao?

### Bài 4 — Chọn phương pháp xử lý

Ba nhóm dùng ba chiến lược: random oversampling, SMOTE và class weighting.

1. Chiến lược nào gần với thay đổi prior thuần túy nhất?
2. Vì sao SMOTE có thể làm prior correction không đủ?
3. Vì sao class weighting cũng cần kiểm tra calibration?
4. Validation/test nên được xử lý tỷ lệ lớp như thế nào?

### Bài 5 — Chọn ngưỡng theo chi phí

Chi phí false positive là 2 đơn vị, chi phí false negative là 18 đơn vị. Giả sử không có chi phí khác và xác suất đã calibration theo phân phối mục tiêu.

1. Tính ngưỡng Bayes theo công thức chi phí.
2. Vì sao ngưỡng này thấp hơn 0,5?
3. Nếu xác suất vẫn là xác suất sau oversampling chưa correction, điều gì có thể xảy ra?

### Đáp án tự đối chiếu

**Bài 1:** \(\pi_{train}=0,02\), \(\pi_s=0,40\), \(\pi_{target}=0,015\). Xác suất sau oversampling phản ánh phân phối học đã thay đổi, không trực tiếp là posterior mục tiêu. Cần kiểm tra việc lấy mẫu có chỉ phụ thuộc nhãn hay không, \(P(X\mid Y)\) có giữ nguyên không và mô hình có calibration trên phân phối lấy mẫu không.

**Bài 2:** \(r=0,01(1-0,5)/((1-0,01)0,5)\approx0,010101\). \(p_{target}=0,010101\times0,8/(0,2+0,010101\times0,8)\approx0,0388\). Xác suất giảm vì lớp dương hiếm hơn nhiều trong môi trường mục tiêu. Nếu hai prior bằng nhau thì \(r=1\), nên xác suất không đổi.

**Bài 3:** Prior correction là phép biến đổi đơn điệu nên có thể giữ thứ hạng, vì vậy ROC AUC gần như không đổi. Brier score đánh giá chất lượng xác suất tổng hợp và có thể cải thiện khi xác suất phù hợp hơn với prevalence mục tiêu. ROC AUC phản ánh xếp hạng; Brier score và log loss phản ánh chất lượng xác suất. Một metric tốt hơn không chứng minh calibration hoàn hảo trên mọi vùng và mọi nhóm; cần xem reliability diagram và cỡ mẫu.

**Bài 4:** Random oversampling lấy mẫu ngẫu nhiên theo lớp gần với prior shift nhất nếu không thay đổi thành phần trong từng lớp. SMOTE tạo đặc trưng tổng hợp nên có thể làm thay đổi \(P(X\mid Y)\). Class weighting thay đổi hàm mất mát và xác suất tối ưu, nên đầu ra cũng có thể lệch calibration. Validation/test cần giữ phân phối tự nhiên hoặc dùng trọng số đánh giá phù hợp với thiết kế lấy mẫu.

**Bài 5:** Ngưỡng là \(C_{FP}/(C_{FP}+C_{FN})=2/(2+18)=0,1\). Ngưỡng thấp hơn 0,5 vì bỏ sót dương tính đắt hơn báo động giả. Nếu dùng xác suất sau oversampling chưa correction, xác suất có thể bị đẩy cao so với posterior mục tiêu, làm hệ thống cảnh báo quá nhiều và không phản ánh đúng chi phí kỳ vọng.

## 18. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Prevalence / prior | Tỷ lệ lớp trước khi quan sát đặc trưng |
| Posterior probability | Xác suất lớp sau khi quan sát đặc trưng |
| Discrimination | Khả năng xếp hạng mẫu giữa các lớp |
| Calibration | Mức phù hợp giữa xác suất dự đoán và tần suất thực tế |
| Prior probability shift | Prior lớp thay đổi nhưng \(P(X\mid Y)\) được giả định giữ nguyên |
| Prior correction | Điều chỉnh posterior bằng tỷ số odds của prior mục tiêu và prior lấy mẫu |
| Random oversampling | Lấy lại mẫu trong lớp, thường giữ phân phối đặc trưng theo lớp về kỳ vọng |
| SMOTE | Tạo mẫu nội suy, có thể thay đổi phân phối đặc trưng trong lớp |
| Class weighting | Thay đổi mức đóng góp của lớp trong hàm mất mát |
| Reliability diagram | So sánh xác suất dự đoán trung bình với tần suất dương thực tế theo bin |
| Brier score | Sai số bình phương trung bình của xác suất |
| Log loss | Phạt mạnh xác suất tự tin nhưng sai |
| Calibration drift | Calibration thay đổi theo thời gian hoặc môi trường |
| Decision threshold | Ngưỡng biến xác suất thành quyết định |

**Kết luận:** Thay đổi tỷ lệ lớp trong huấn luyện có thể làm xác suất đầu ra lệch khỏi xác suất trong môi trường triển khai. Nếu chỉ prior lớp thay đổi và phân phối đặc trưng có điều kiện theo lớp được giữ nguyên, có thể điều chỉnh posterior bằng tỷ số odds của prior mục tiêu và prior lấy mẫu. Với SMOTE, class weighting hoặc thay đổi phân phối phức tạp hơn, cần kiểm tra calibration trên validation đại diện thay vì dựa vào công thức đơn giản. Hãy giữ validation/test theo phân phối mục tiêu, đánh giá bằng reliability diagram, Brier score và log loss, rồi chọn ngưỡng theo chi phí quyết định.
