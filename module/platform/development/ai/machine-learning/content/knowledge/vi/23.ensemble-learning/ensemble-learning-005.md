# AdaBoost và cập nhật trọng số theo lỗi dự đoán

## 1. Vì sao cần AdaBoost?

Một ngân hàng muốn dự đoán giao dịch có gian lận hay không. Một cây quyết định nông có thể phân loại nhanh và dễ hiểu, nhưng có thể bỏ sót những trường hợp khó. Nếu huấn luyện nhiều cây nông theo cách mỗi cây tập trung hơn vào các mẫu mà mô hình trước dự đoán sai, rồi kết hợp các cây thành một bộ phân loại, hệ thống có thể học được ranh giới quyết định tốt hơn một cây đơn lẻ.

**AdaBoost (Adaptive Boosting)** là một thuật toán ensemble thuộc nhóm boosting. Thuật toán huấn luyện các weak learners theo tuần tự. Sau mỗi vòng, nó điều chỉnh trọng số của các mẫu huấn luyện dựa trên lỗi dự đoán để learner tiếp theo chú ý nhiều hơn tới những mẫu khó. Cuối cùng, các learner được kết hợp bằng một phép bỏ phiếu có trọng số.

Ý tưởng cốt lõi:

1. Khởi tạo trọng số bằng nhau cho các mẫu huấn luyện.
2. Huấn luyện một weak learner trên dữ liệu có trọng số.
3. Tính lỗi có trọng số của learner.
4. Gán trọng số cho learner dựa trên mức độ tốt của nó.
5. Tăng trọng số của những mẫu bị phân loại sai và giảm tương đối trọng số của mẫu phân loại đúng.
6. Lặp lại và kết hợp các learner thành mô hình cuối.

Trong module **AI_MACHINE_LEARNING**, người học cần huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. AdaBoost là ví dụ quan trọng về cách kết hợp nhiều mô hình đơn giản thành một mô hình mạnh hơn bằng việc học tuần tự từ lỗi dự đoán.

Sau bài học, người học có thể:

1. Giải thích boosting và sự khác nhau cơ bản giữa AdaBoost với bagging.
2. Mô tả vai trò của weak learner và trọng số mẫu.
3. Tính weighted error, learner weight và cập nhật trọng số trong AdaBoost nhị phân.
4. Giải thích cách các learner đóng góp vào dự đoán cuối.
5. Phân tích ảnh hưởng của learning_rate và n_estimators.
6. Phân biệt công thức AdaBoost nhị phân kinh điển với SAMME cho phân loại đa lớp.
7. Huấn luyện và tuning AdaBoost bằng scikit-learn trong cross-validation.
8. Đánh giá hiệu năng, độ nhạy với nhiễu/outlier và khả năng tổng quát hóa.

## 2. Ensemble learning: boosting và bagging

### 2.1. Ensemble là gì?

Ensemble learning kết hợp dự đoán từ nhiều mô hình thành một mô hình tổng hợp. Mục tiêu là tận dụng điểm mạnh của các learner và cải thiện chất lượng dự đoán so với một mô hình đơn lẻ.

Hai họ phương pháp phổ biến:

- **Bagging:** huấn luyện nhiều learner tương đối độc lập trên các mẫu bootstrap hoặc các tập con dữ liệu, rồi tổng hợp dự đoán. Random Forest là ví dụ tiêu biểu.
- **Boosting:** huấn luyện learner theo tuần tự; mỗi vòng học tập trung vào phần dữ liệu mà ensemble hiện tại còn dự đoán chưa tốt.

### 2.2. Bagging và boosting khác nhau thế nào?

| Tiêu chí | Bagging | Boosting |
| --- | --- | --- |
| Cách huấn luyện | Các learner có thể huấn luyện độc lập/song song | Learner được huấn luyện tuần tự |
| Tập huấn luyện | Bootstrap hoặc các tập con | Thường dùng toàn bộ mẫu với trọng số thay đổi |
| Trọng tâm | Giảm variance bằng tổng hợp nhiều learner | Tập trung dần vào lỗi của ensemble |
| Kết hợp | Trung bình hoặc bỏ phiếu | Tổng có trọng số hoặc quy tắc cộng dồn |
| Ví dụ | Bagging, Random Forest | AdaBoost, Gradient Boosting |

Bagging và boosting đều có thể cải thiện mô hình, nhưng cơ chế và rủi ro khác nhau. AdaBoost đặc biệt nhạy với cách trọng số mẫu thay đổi qua các vòng.

### 2.3. Vì sao gọi là Adaptive Boosting?

Tên “Adaptive” thể hiện việc thuật toán thích nghi với những mẫu mà learner trước xử lý chưa tốt. Sau mỗi vòng, trọng số mẫu sai được tăng lên tương đối so với các mẫu đúng. Learner tiếp theo vì thế được huấn luyện dưới một phân phối trọng số khác.

Điều này không có nghĩa thuật toán biết nguyên nhân thực sự của lỗi. Một mẫu bị dự đoán sai có thể khó do ranh giới lớp phức tạp, do thiếu đặc trưng, do nhãn sai hoặc do nhiễu. AdaBoost vẫn tăng trọng số cho mẫu đó theo quy tắc của thuật toán.

## 3. Weak learner và trọng số mẫu

### 3.1. Weak learner là gì?

Weak learner là một mô hình đơn giản có hiệu năng tốt hơn mức đoán ngẫu nhiên một cách có ý nghĩa trong bài toán đang xét. Với phân loại nhị phân cân bằng, một learner có weighted error nhỏ hơn 0,5 là tốt hơn mức ngẫu nhiên theo ngưỡng của AdaBoost nhị phân.

Một lựa chọn phổ biến là **decision stump**: cây quyết định chỉ có một phép chia, thường có độ sâu tối đa bằng 1.

Ví dụ stump:

~~~text
          account_age_days <= 30?
                 /       \
               Có         Không
              /             \
          Rủi ro cao      Rủi ro thấp
~~~

Một stump riêng lẻ có thể không đủ sức giải quyết bài toán phức tạp. Nhưng nhiều stump có thể học những quy tắc khác nhau và kết hợp thành ranh giới quyết định phong phú hơn.

### 3.2. Trọng số mẫu

Giả sử tập huấn luyện có n mẫu:

**D = {(x₁,y₁), (x₂,y₂), …, (xₙ,yₙ)}**.

AdaBoost duy trì trọng số:

**wᵢ ≥ 0,  Σᵢ wᵢ = 1**.

Ở vòng đầu, mọi mẫu có trọng số như nhau:

**wᵢ⁽¹⁾ = 1/n**.

Sau mỗi learner, trọng số được cập nhật để thay đổi mức độ ảnh hưởng của từng mẫu trong vòng tiếp theo.

Trọng số này là trọng số huấn luyện, không phải xác suất một mẫu thuộc lớp dương. Không được diễn giải wᵢ như xác suất gian lận hoặc xác suất lỗi.

### 3.3. Learner nhận trọng số mẫu như thế nào?

Ở vòng t, thuật toán huấn luyện learner hₜ bằng dữ liệu huấn luyện và vector trọng số w⁽ᵗ⁾. Với decision tree trong scikit-learn, sample_weight được dùng để tính tiêu chí chia và đánh giá các mẫu có mức ảnh hưởng khác nhau.

Base estimator cần hỗ trợ sample_weight để tương thích với AdaBoostClassifier. DecisionTreeClassifier là lựa chọn phù hợp.

## 4. AdaBoost nhị phân: các công thức cốt lõi

Phần này trình bày AdaBoost nhị phân kinh điển với nhãn được mã hóa:

**yᵢ ∈ {−1, +1}**.

Learner cũng dự đoán:

**hₜ(xᵢ) ∈ {−1, +1}**.

### 4.1. Bước 1 — Khởi tạo trọng số

Với n mẫu, khởi tạo:

**wᵢ⁽¹⁾ = 1/n**.

Tổng trọng số bằng 1. Mỗi mẫu ban đầu có ảnh hưởng ngang nhau.

### 4.2. Bước 2 — Huấn luyện weak learner

Tại vòng t, huấn luyện hₜ trên dữ liệu với trọng số wᵢ⁽ᵗ⁾.

Learner được chọn có thể là decision stump hoặc một mô hình yếu khác có hỗ trợ trọng số mẫu.

### 4.3. Bước 3 — Tính weighted error

Lỗi có trọng số:

**εₜ = Σᵢ wᵢ⁽ᵗ⁾ I(yᵢ ≠ hₜ(xᵢ))**.

Trong đó I(.) bằng 1 nếu điều kiện đúng và bằng 0 nếu sai.

Vì tổng trọng số bằng 1, εₜ nằm trong [0,1]. Nó phản ánh tỷ lệ lỗi theo trọng số hiện tại, không nhất thiết bằng tỷ lệ lỗi đếm thông thường.

Nếu learner dự đoán sai những mẫu có trọng số lớn, weighted error sẽ tăng mạnh.

### 4.4. Bước 4 — Tính trọng số của learner

Với AdaBoost nhị phân kinh điển:

**αₜ = ½ ln((1 − εₜ)/εₜ)**.

Ý nghĩa:

- εₜ nhỏ: learner tốt, αₜ lớn và learner có ảnh hưởng lớn hơn trong ensemble.
- εₜ gần 0,5: learner chỉ nhỉnh hơn ngẫu nhiên, αₜ gần 0.
- εₜ = 0,5: αₜ = 0.
- εₜ > 0,5: learner tệ hơn ngẫu nhiên theo quy ước nhị phân; không nên thêm learner này như một weak learner hợp lệ.

Trong triển khai thực tế, nếu learner phân loại hoàn hảo thì công thức lý thuyết cho α tiến tới vô hạn. Thuật toán thường dừng sớm hoặc xử lý trường hợp này theo cách triển khai cụ thể.

### 4.5. Bước 5 — Cập nhật trọng số mẫu

Cập nhật theo công thức:

**wᵢ⁽ᵗ⁺¹⁾ = wᵢ⁽ᵗ⁾ exp(−αₜ yᵢ hₜ(xᵢ)) / Zₜ**.

Zₜ là hằng số chuẩn hóa để tổng trọng số sau cập nhật bằng 1.

Vì yᵢ và hₜ(xᵢ) chỉ nhận −1 hoặc +1:

- Dự đoán đúng: yᵢhₜ(xᵢ)=+1, trọng số nhân exp(−αₜ), tức giảm.
- Dự đoán sai: yᵢhₜ(xᵢ)=−1, trọng số nhân exp(+αₜ), tức tăng.

Như vậy, các mẫu bị phân loại sai được nhấn mạnh ở vòng tiếp theo.

### 4.6. Bước 6 — Kết hợp learner

Dự đoán cuối là dấu của tổng có trọng số:

**H(x) = sign(Σₜ αₜ hₜ(x))**.

Learner có weighted error thấp hơn sẽ nhận αₜ lớn hơn và có tiếng nói mạnh hơn trong quyết định cuối.

## 5. Ví dụ số về cập nhật trọng số

Giả sử có 5 mẫu ban đầu với trọng số bằng nhau:

**wᵢ = 1/5 = 0,2**.

Một stump phân loại đúng 4 mẫu và sai 1 mẫu. Weighted error:

**ε₁ = 0,2**.

Trọng số learner:

**α₁ = ½ ln((1−0,2)/0,2) = ½ ln(4) ≈ 0,6931**.

Hệ số cập nhật:

- Mẫu đúng: exp(−0,6931) ≈ 0,5.
- Mẫu sai: exp(+0,6931) ≈ 2.

Trọng số chưa chuẩn hóa:

- Mỗi mẫu đúng: 0,2 × 0,5 = 0,1.
- Mẫu sai: 0,2 × 2 = 0,4.

Tổng trọng số chưa chuẩn hóa:

**Z = 4 × 0,1 + 0,4 = 0,8**.

Sau chuẩn hóa:

- Mỗi mẫu đúng: 0,1/0,8 = 0,125.
- Mẫu sai: 0,4/0,8 = 0,5.

| Nhóm mẫu | Trọng số trước | Trọng số sau |
| --- | ---: | ---: |
| Mỗi mẫu dự đoán đúng | 0,20 | 0,125 |
| Mẫu dự đoán sai | 0,20 | 0,50 |

Mẫu sai hiện chiếm 50% tổng trọng số. Ở vòng tiếp theo, learner sẽ chú ý nhiều hơn đến mẫu đó. Lưu ý trọng số đúng của cả bốn mẫu giảm tương đối để tổng trọng số vẫn bằng 1.

## 6. Vì sao AdaBoost tập trung vào lỗi?

### 6.1. Học tuần tự từ những mẫu khó

Sau vòng đầu, mô hình có thể phân loại tốt các mẫu phổ biến nhưng bỏ sót một số trường hợp khó. Cập nhật trọng số khiến các trường hợp sai có ảnh hưởng lớn hơn trong vòng tiếp theo.

Learner sau đó có thể học một điều kiện khác để sửa một phần lỗi. Ensemble tích lũy nhiều quy tắc nhỏ thành quyết định tổng hợp.

### 6.2. Một mẫu sai không nhất thiết là một mẫu quan trọng về nghiệp vụ

Trọng số tăng vì thuật toán dự đoán sai, không phải vì mẫu đó có chi phí sai lầm cao hơn theo nghiệp vụ. Nếu muốn phản ánh chi phí khác nhau, cần thiết kế trọng số ban đầu hoặc phương pháp cost-sensitive phù hợp và kiểm tra cẩn thận. Không tự ý diễn giải AdaBoost chuẩn là đã tối ưu chi phí kinh doanh.

### 6.3. Khi learner tiếp theo không thể sửa lỗi

Một mẫu có thể liên tục bị phân loại sai do:

- Nhãn bị gán sai.
- Đặc trưng thiếu thông tin cần thiết.
- Mẫu nằm trong vùng chồng lấn giữa các lớp.
- Outlier hoặc nhiễu đo lường.
- Lớp có cấu trúc quá phức tạp so với base learner.

Trọng số của mẫu đó có thể tiếp tục tăng tương đối, làm mô hình chú ý quá nhiều tới một quan sát bất thường. Đây là một nguyên nhân AdaBoost có thể nhạy với nhiễu nhãn và outlier.

## 7. Learning rate và số lượng learner

### 7.1. n_estimators

n_estimators là số learner tối đa được kết hợp.

- Quá ít learner: ensemble có thể chưa học đủ các quy tắc cần thiết.
- Tăng learner: có thể cải thiện hiệu năng, nhất là khi từng learner yếu.
- Quá nhiều learner: tăng thời gian và kích thước mô hình; hiệu năng validation có thể chững lại hoặc giảm tùy dữ liệu.

Không nên mặc định càng nhiều learner càng tốt.

### 7.2. learning_rate

learning_rate (η) điều chỉnh mức đóng góp của mỗi learner. Trong AdaBoost, hệ số learner được nhân với learning_rate.

Trực giác:

- learning_rate nhỏ: mỗi learner đóng góp ít hơn; thường cần nhiều vòng hơn.
- learning_rate lớn: mỗi learner có ảnh hưởng mạnh hơn; có thể học nhanh nhưng nhạy hơn với cấu hình và dữ liệu.
- Cần phối hợp learning_rate với n_estimators.

Một giá trị learning_rate thấp kết hợp nhiều learner có thể tạo ensemble tốt, nhưng chi phí huấn luyện tăng. Đây là trade-off cần đánh giá bằng validation.

### 7.3. Không nhầm learning_rate với trọng số mẫu

Hai khái niệm khác nhau:

- **Trọng số mẫu wᵢ:** quyết định learner hiện tại chú ý đến từng quan sát bao nhiêu.
- **Trọng số learner αₜ:** quyết định learner đó đóng góp bao nhiêu vào ensemble.
- **learning_rate:** điều chỉnh cường độ đóng góp của learner trong quá trình boosting.

Learning_rate không phải xác suất học đúng và cũng không phải tỷ lệ dữ liệu dùng để huấn luyện.

## 8. AdaBoost đa lớp và SAMME

### 8.1. Vì sao cần biến thể đa lớp?

Công thức AdaBoost nhị phân ở trên dùng nhãn −1 và +1. Với K lớp, thuật toán cần quy tắc cập nhật và kết hợp learner phù hợp với nhiều nhãn.

Một biến thể phổ biến là **SAMME (Stagewise Additive Modeling using a Multi-class Exponential loss)**.

Với K lớp, weighted error εₜ và learner dự đoán một trong K lớp, hệ số learner theo SAMME thường có dạng:

**αₜ = η [ln((1−εₜ)/εₜ) + ln(K−1)]**.

Trong đó η là learning_rate.

Điều kiện learner tốt hơn đoán ngẫu nhiên là:

**εₜ < 1 − 1/K**.

Khi K=2, ngưỡng là 0,5. Với nhiều lớp, ngưỡng lỗi chấp nhận được thay đổi theo số lớp.

### 8.2. Cách hiểu SAMME

- Learner có weighted error thấp được trọng số lớn.
- Các mẫu phân loại sai được tăng trọng số.
- Learner tiếp theo cố gắng cải thiện vùng dữ liệu ensemble đang xử lý kém.
- Dự đoán cuối kết hợp phiếu của các learner theo trọng số.

Trong SAMME, cách tính alpha và biểu diễn trọng số learner khác hệ số ½ của công thức AdaBoost nhị phân kinh điển. Vì vậy, không lấy trực tiếp alpha tính từ hai công thức để so sánh số học nếu chưa xét đúng biến thể.

### 8.3. AdaBoostClassifier trong scikit-learn

AdaBoostClassifier của scikit-learn hỗ trợ phân loại nhị phân và đa lớp. Trong các phiên bản hiện hành, estimator mặc định là một decision stump và thuật toán phân loại đa lớp sử dụng SAMME.

Các thuộc tính như estimator_weights_ và estimator_errors_ giúp kiểm tra trọng số learner và lỗi của từng vòng. Khi đọc các giá trị này, cần nhớ chúng theo biến thể được thư viện triển khai, không mặc định bằng công thức alpha của AdaBoost nhị phân ở phần trước.

## 9. Chọn weak learner

### 9.1. Decision stump

Decision stump là lựa chọn phổ biến vì:

- Đơn giản, huấn luyện nhanh.
- Có thể học một ngưỡng trên một đặc trưng.
- Có thể nhận sample_weight.
- Nhiều stump khác nhau có thể kết hợp thành quy tắc phức tạp hơn.

Ví dụ:

~~~python
from sklearn.tree import DecisionTreeClassifier

stump = DecisionTreeClassifier(
    max_depth=1,
    random_state=42,
)
~~~

### 9.2. Learner sâu hơn

Có thể dùng cây có độ sâu 2 hoặc 3. Learner mạnh hơn có thể giảm lỗi nhanh hơn, nhưng cũng làm từng thành phần phức tạp hơn và có thể tăng nguy cơ overfit.

Cần kiểm tra hiệu năng theo validation, số learner, kích thước cây và độ ổn định. Không nên giả định weak learner càng yếu càng tốt hoặc càng mạnh càng tốt.

### 9.3. Yêu cầu sample_weight

AdaBoost cần truyền trọng số mẫu vào base estimator. Base learner phải hỗ trợ cơ chế sample_weight trong fit. Nếu estimator không hỗ trợ, không thể áp dụng quy trình AdaBoost tiêu chuẩn theo cách đó.

Với scikit-learn, DecisionTreeClassifier hỗ trợ sample_weight nên thường là lựa chọn an toàn để bắt đầu.

## 10. Ưu điểm và giới hạn của AdaBoost

### 10.1. Ưu điểm

- Kết hợp nhiều learner đơn giản thành mô hình mạnh hơn.
- Có thể tạo ranh giới quyết định phức tạp từ các learner nông.
- Có thể hoạt động tốt trên dữ liệu bảng với cấu hình phù hợp.
- Có cơ chế tập trung vào các mẫu bị phân loại sai.
- Tương đối dễ kiểm tra số lượng learner, lỗi và trọng số từng vòng.

### 10.2. Giới hạn

- Huấn luyện tuần tự nên khó song song hóa các vòng boosting như bagging.
- Nhạy với nhiễu nhãn và outlier vì các mẫu sai được tăng trọng số.
- Có thể overfit nếu learner quá mạnh hoặc cấu hình quá lớn.
- Cần base learner hỗ trợ sample_weight.
- Hiệu năng phụ thuộc learning_rate, n_estimators và độ phức tạp learner.
- Xác suất dự đoán không mặc nhiên được hiệu chuẩn tốt.

### 10.3. Khi nào nên thử AdaBoost?

- Dữ liệu bảng có quan hệ mà một learner đơn giản chưa nắm bắt đủ.
- Muốn thử ensemble boosting làm baseline.
- Có thể huấn luyện tuần tự và tuning bằng validation.
- Nhiễu nhãn được kiểm soát ở mức hợp lý.
- Cần so sánh với Decision Tree, Random Forest hoặc Gradient Boosting.

### 10.4. Khi nào cần thận trọng?

- Nhãn có nhiều lỗi hoặc dữ liệu chứa outlier mạnh.
- Một số mẫu bất thường có trọng số tăng liên tục.
- Số mẫu lớn khiến huấn luyện tuần tự tốn thời gian.
- Yêu cầu giải thích toàn bộ quy tắc trở nên khó khi có nhiều learner.
- Xác suất đầu ra được dùng cho quyết định quan trọng nhưng chưa kiểm tra calibration.

## 11. Tiền xử lý và chuẩn bị dữ liệu

### 11.1. Numeric features

Với base learner là DecisionTreeClassifier, thường không cần StandardScaler vì cây chia theo ngưỡng. Tuy vậy, cần xử lý missing values và kiểm tra đơn vị, outlier, dữ liệu bất hợp lệ.

Nếu dùng base learner nhạy với scale, preprocessing phải phù hợp với learner đó và nằm trong Pipeline.

### 11.2. Categorical features

DecisionTreeClassifier trong scikit-learn cần đầu vào số. Có thể dùng OneHotEncoder cho category không có thứ tự. Không nên mã hóa category bằng số nguyên rồi để cây hiểu các mã như một đại lượng có thứ tự nếu điều đó không có ý nghĩa.

Với category có cardinality cao, cần xem kích thước ma trận sau encoding và nguy cơ cây học nhánh quá đặc thù.

### 11.3. Missing values

Có thể dùng SimpleImputer trong Pipeline để học median/mode từ phần train của từng fold. Không tính giá trị điền thiếu từ toàn bộ dữ liệu trước cross-validation.

### 11.4. Mất cân bằng lớp

AdaBoost chuẩn không tự bảo đảm xử lý tốt lớp hiếm. Nên:

- Dùng stratified split khi phù hợp.
- Chọn metric như recall, precision, F1 hoặc PR-AUC.
- Kiểm tra confusion matrix.
- Xem chi phí false positive và false negative.
- Nếu dùng sample_weight ban đầu hoặc resampling, đặt trong quy trình train của từng fold và đánh giá trên phân phối validation/test phản ánh thực tế.

Không oversample toàn bộ dữ liệu trước khi chia folds vì có thể làm rò rỉ thông tin.

## 12. Python: huấn luyện AdaBoost với decision stumps

Ví dụ dưới đây dùng dữ liệu giả lập cho phân loại nhị phân. Base learner là cây độ sâu 1. AdaBoost huấn luyện tuần tự tối đa 100 learner.

~~~python
from sklearn.datasets import make_classification
from sklearn.ensemble import AdaBoostClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

X, y = make_classification(
    n_samples=2000,
    n_features=15,
    n_informative=7,
    n_redundant=3,
    n_classes=2,
    weights=[0.75, 0.25],
    class_sep=1.0,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

base_tree = DecisionTreeClassifier(
    max_depth=1,
    random_state=42,
)

model = AdaBoostClassifier(
    estimator=base_tree,
    n_estimators=100,
    learning_rate=0.5,
    random_state=42,
)

model.fit(X_train, y_train)

predictions = model.predict(X_test)
probabilities = model.predict_proba(X_test)[:, 1]

print("Accuracy:", accuracy_score(y_test, predictions))
print(confusion_matrix(y_test, predictions))
print(classification_report(y_test, predictions, zero_division=0))
print("ROC-AUC:", roc_auc_score(y_test, probabilities))
print("Estimators fitted:", len(model.estimators_))
print("Estimator errors:", model.estimator_errors_[:10])
print("Estimator weights:", model.estimator_weights_[:10])
~~~

### 12.1. Đọc kết quả

- estimator là decision stump có max_depth=1.
- n_estimators là số learner tối đa; thuật toán có thể dừng sớm trong một số trường hợp như learner phân loại hoàn hảo hoặc learner không tốt hơn ngưỡng ngẫu nhiên.
- estimator_errors_ lưu lỗi của các learner đã fit.
- estimator_weights_ lưu trọng số đóng góp của từng learner theo triển khai SAMME.
- predict_proba cung cấp xác suất dự đoán, nhưng cần đánh giá calibration nếu xác suất dùng để ra quyết định.

Ví dụ trên dùng dữ liệu giả lập và test holdout để minh họa. Không thể suy ra chất lượng AdaBoost cho dữ liệu thực từ kết quả này.

## 13. Tuning AdaBoost bằng cross-validation

### 13.1. Tham số quan trọng

| Tham số | Vai trò | Hướng thử |
| --- | --- | --- |
| n_estimators | Số learner tối đa | Thử từ vài chục đến vài trăm tùy dữ liệu |
| learning_rate | Mức đóng góp của learner | Thử giá trị nhỏ, vừa và lớn |
| estimator.max_depth | Độ phức tạp base tree | Bắt đầu từ 1, thử 2 hoặc 3 |
| estimator.min_samples_leaf | Số mẫu tối thiểu mỗi lá | Tăng để giảm nhánh quá nhỏ |
| random_state | Tính tái lập | Cố định khi so sánh |

Các tham số tương tác với nhau. Learning_rate thấp thường cần nhiều learner hơn. Base tree sâu hơn có thể cần ít learner hơn nhưng tăng nguy cơ overfit.

### 13.2. GridSearchCV với Pipeline

Ví dụ sau đặt imputer và AdaBoost trong Pipeline. Dữ liệu X là numeric features; y là nhãn phân loại nhị phân vì scorer roc_auc và cách lấy cột xác suất lớp dương trong đoạn mã được thiết kế cho hai lớp. Với đa lớp, cần chọn scorer ROC-AUC one-vs-rest/one-vs-one và cách lấy xác suất phù hợp.

~~~python
from sklearn.ensemble import AdaBoostClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        (
            "ada",
            AdaBoostClassifier(
                estimator=DecisionTreeClassifier(random_state=42),
                random_state=42,
            ),
        ),
    ]
)

param_grid = {
    "ada__n_estimators": [50, 100, 200],
    "ada__learning_rate": [0.05, 0.1, 0.5, 1.0],
    "ada__estimator__max_depth": [1, 2, 3],
    "ada__estimator__min_samples_leaf": [1, 5, 10],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=cv,
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)

print("Best params:", search.best_params_)
print("Best CV AUC:", search.best_score_)

best_model = search.best_estimator_
test_probabilities = best_model.predict_proba(X_test)[:, 1]
print("Test AUC:", roc_auc_score(y_test, test_probabilities))
~~~

Pipeline giúp imputer được fit riêng trong train của từng fold. Decision tree không cần scaler trong ví dụ này. Nếu có categorical features, hãy dùng ColumnTransformer với OneHotEncoder bên trong Pipeline.

### 13.3. Nested CV khi đánh giá quy trình tuning

Với cùng bài toán nhị phân ở ví dụ trên, nếu cần ước lượng hiệu năng của toàn bộ quy trình chọn n_estimators, learning_rate và base tree, có thể lồng GridSearchCV trong outer cross-validation:

~~~python
from sklearn.model_selection import cross_validate

inner_cv = StratifiedKFold(
    n_splits=4,
    shuffle=True,
    random_state=7,
)

outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

inner_search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)

nested_result = cross_validate(
    estimator=inner_search,
    X=X,
    y=y,
    scoring="roc_auc",
    cv=outer_cv,
    return_estimator=True,
    n_jobs=1,
)

outer_scores = nested_result["test_score"]

print("Outer AUC:", outer_scores)
print("Mean outer AUC:", outer_scores.mean())
print("Std outer AUC:", outer_scores.std())

for fold, fitted_search in enumerate(
    nested_result["estimator"],
    start=1,
):
    print("Fold", fold, "best params:", fitted_search.best_params_)
~~~

Inner CV chọn siêu tham số. Outer CV đánh giá quy trình đã chọn trên outer-test chưa tham gia tuning. Nếu dữ liệu có nhóm hoặc thứ tự thời gian, cả hai vòng cần dùng splitter phù hợp thay cho StratifiedKFold ngẫu nhiên.

## 14. Theo dõi quá trình boosting bằng staged prediction

AdaBoost có thể cung cấp dự đoán sau từng số lượng learner thông qua staged_predict hoặc staged_predict_proba. Điều này giúp quan sát hiệu năng thay đổi ra sao khi ensemble được bổ sung từng learner.

Ví dụ với một validation set đã tách riêng:

~~~python
from sklearn.metrics import accuracy_score

for stage, stage_predictions in enumerate(
    model.staged_predict(X_validation),
    start=1,
):
    score = accuracy_score(y_validation, stage_predictions)

    if stage in [1, 5, 10, 25, 50, 100]:
        print("Stage:", stage, "validation accuracy:", score)
~~~

Nếu muốn dùng staged prediction để chọn số learner, cần xem validation là một phần của quy trình lựa chọn. Không được tiếp tục báo chính validation score tốt nhất như kết quả cuối độc lập. Có thể đưa n_estimators vào inner CV hoặc dùng outer CV để đánh giá quy trình chọn stage.

AdaBoostClassifier không tự động dừng theo validation score trong ví dụ này. Việc thuật toán dừng sớm do learner hoàn hảo hoặc lỗi vượt ngưỡng khác với early stopping dựa trên validation.

## 15. Đánh giá lỗi và khả năng tổng quát hóa

### 15.1. Confusion matrix và metric

Với lớp dương là gian lận:

- **Precision:** trong các giao dịch bị đánh dấu gian lận, bao nhiêu giao dịch thực sự gian lận?
- **Recall:** trong các giao dịch gian lận thực tế, mô hình phát hiện được bao nhiêu?
- **F1:** cân bằng precision và recall.
- **ROC-AUC:** khả năng xếp hạng mẫu dương cao hơn mẫu âm ở nhiều ngưỡng.
- **PR-AUC / Average Precision:** hữu ích khi lớp gian lận hiếm.
- **Log loss/Brier score:** đánh giá chất lượng xác suất.

Không dùng accuracy một mình nếu lớp dương rất hiếm. Mô hình luôn dự đoán lớp phổ biến có thể đạt accuracy cao nhưng bỏ sót toàn bộ lớp quan trọng.

### 15.2. So sánh với baseline

Nên so sánh AdaBoost với:

- DummyClassifier.
- DecisionTreeClassifier nông.
- LogisticRegression.
- RandomForestClassifier hoặc GradientBoostingClassifier nếu phù hợp.

Dùng cùng train/test split hoặc cùng outer folds, metric và định nghĩa target. Mỗi pipeline có preprocessing riêng phù hợp thuật toán, nhưng mọi bước fit phải chỉ dùng phần train của fold.

### 15.3. Phân tích mẫu có trọng số cao

Có thể xem các mẫu bị dự đoán sai ở nhiều vòng và những quan sát có trọng số cuối cao. Đây là cách phát hiện:

- Nhãn sai hoặc không nhất quán.
- Outlier.
- Phân khúc khó.
- Thiếu feature quan trọng.
- Vùng chồng lấn giữa các lớp.

Không nên tự động xóa các mẫu có trọng số cao. Trước hết cần xác minh dữ liệu và ý nghĩa nghiệp vụ; mẫu hiếm có thể là trường hợp thật sự quan trọng.

### 15.4. Feature importance

Với base estimator là cây, AdaBoostClassifier có thể cung cấp feature_importances_ tổng hợp từ các learner. Chỉ số này hữu ích để khám phá, nhưng có thể thiên lệch theo đặc điểm của cây và cách mã hóa. Với feature tương quan, tầm quan trọng có thể bị chia sẻ hoặc thay thế.

Có thể dùng permutation importance trên dữ liệu validation/test độc lập như một kiểm tra bổ sung. Không diễn giải feature importance như quan hệ nhân quả.

### 15.5. Calibration

AdaBoost có thể tạo predict_proba, nhưng xác suất không mặc nhiên được hiệu chuẩn tốt. Nếu xác suất được dùng để tính rủi ro hoặc ra quyết định theo ngưỡng, cần kiểm tra log loss, Brier score và calibration curve. Nếu cần hiệu chuẩn, dùng quy trình validation riêng hoặc CalibratedClassifierCV với splitter phù hợp, không fit calibrator trên chính dự đoán in-sample.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm trọng số mẫu với trọng số learner | Hiểu sai cơ chế boosting | Phân biệt wᵢ và αₜ |
| Nghĩ AdaBoost huấn luyện các learner độc lập | Bỏ qua tính tuần tự | Mỗi learner dùng phân phối trọng số từ vòng trước |
| Dùng base estimator không hỗ trợ sample_weight | Không thể huấn luyện đúng quy trình | Chọn learner hỗ trợ sample_weight |
| Dùng learner quá phức tạp | Từng learner đã dễ overfit | Bắt đầu với decision stump, tuning độ sâu |
| Tăng n_estimators vô hạn | Tăng thời gian, có thể overfit | Chọn bằng validation/CV |
| Learning_rate quá lớn | Mỗi learner ảnh hưởng mạnh, có thể thiếu ổn định | Tuning cùng n_estimators |
| Learning_rate quá nhỏ nhưng ít learner | Ensemble chưa học đủ | Tăng n_estimators trong CV |
| Bỏ qua nhiễu nhãn và outlier | Trọng số có thể tập trung vào mẫu bất thường | Kiểm tra chất lượng nhãn và mẫu khó |
| Chỉ dùng accuracy với lớp mất cân bằng | Bỏ sót lỗi lớp hiếm | Xem recall, precision, F1, PR-AUC |
| Dùng test để chọn n_estimators | Test bị tham gia lựa chọn | Inner CV hoặc nested CV |
| Fit imputer/encoder trước CV | Leakage | Đặt preprocessing trong Pipeline |
| Coi predict_proba là đã calibrated | Ra quyết định sai theo rủi ro | Đánh giá calibration |
| Diễn giải trọng số cao là mẫu quan trọng nghiệp vụ | Có thể xóa nhầm trường hợp hợp lệ | Xác minh nhãn và bối cảnh |
| Coi feature importance là nhân quả | Kết luận sai về nguyên nhân | Diễn giải là mức đóng góp dự đoán của mô hình |

## 17. Quy trình thực hành AdaBoost

1. **Xác định bài toán:** target, lớp dương, thời điểm dự đoán và chi phí sai lầm.
2. **Khảo sát dữ liệu:** mất cân bằng, nhiễu nhãn, outlier, missing và cấu trúc nhóm/thời gian.
3. **Xây baseline:** DummyClassifier, Decision Stump và Logistic Regression.
4. **Chọn weak learner:** bắt đầu với DecisionTreeClassifier(max_depth=1).
5. **Đóng gói preprocessing:** imputer/encoder trong Pipeline; tránh leakage.
6. **Chọn metric:** ROC-AUC, PR-AUC, precision, recall, F1 hoặc metric theo chi phí.
7. **Tuning:** n_estimators, learning_rate và độ phức tạp base estimator.
8. **Dùng CV phù hợp:** stratified cho mẫu độc lập, group-aware hoặc time-aware khi cần.
9. **Đánh giá độc lập:** nested CV hoặc external test chưa tham gia lựa chọn.
10. **Phân tích lỗi:** confusion matrix, mẫu khó, trọng số learner và calibration.
11. **Đánh giá vận hành:** thời gian huấn luyện tuần tự, độ trễ, kích thước mô hình và khả năng giải thích.
12. **Fit mô hình cuối:** dùng toàn bộ dữ liệu phát triển sau khi đã chốt quy trình.
13. **Lưu và giám sát:** pipeline, base learner, tham số, schema, phiên bản dữ liệu và drift.

## 18. Bài tập tự luyện

### Bài 1 — Weighted error

Một vòng AdaBoost có 5 mẫu với trọng số:

**w = [0,1; 0,2; 0,15; 0,25; 0,3]**.

Weak learner phân loại sai mẫu 2 và mẫu 5.

1. Tính weighted error.
2. Learner có tốt hơn ngưỡng ngẫu nhiên 0,5 trong AdaBoost nhị phân không?
3. Vì sao weighted error có thể khác tỷ lệ lỗi đếm thông thường?

### Bài 2 — Tính learner weight

Một weak learner có weighted error ε = 0,2.

1. Tính α = ½ ln((1−ε)/ε).
2. Nếu ε giảm xuống 0,1, α thay đổi theo hướng nào?
3. Diễn giải ý nghĩa của α trong ensemble.

### Bài 3 — Cập nhật trọng số

Có 5 mẫu ban đầu đều có trọng số 0,2. Một learner phân loại đúng 4 mẫu và sai 1 mẫu. Biết α ≈ 0,6931.

1. Hệ số nhân của trọng số mẫu đúng là bao nhiêu?
2. Hệ số nhân của mẫu sai là bao nhiêu?
3. Sau chuẩn hóa, trọng số của mẫu sai là bao nhiêu?
4. Tổng trọng số sau chuẩn hóa bằng bao nhiêu?

### Bài 4 — Learning rate và n_estimators

Một thử nghiệm có hai cấu hình:

- A: learning_rate=1.0, n_estimators=50.
- B: learning_rate=0.1, n_estimators=300.

1. Cấu hình nào có đóng góp mỗi learner được điều chỉnh nhỏ hơn?
2. Vì sao cấu hình B có thể cần nhiều learner hơn?
3. Có thể khẳng định B tốt hơn chỉ vì có nhiều learner hơn không?

### Bài 5 — Nhiễu nhãn

Một mẫu bị gán nhãn sai và bị AdaBoost phân loại sai qua nhiều vòng.

1. Trọng số mẫu có xu hướng thay đổi thế nào?
2. Điều này có thể gây vấn đề gì?
3. Nêu các bước kiểm tra trước khi quyết định loại mẫu.

### Bài 6 — Chọn weak learner

Một nhóm so sánh stump max_depth=1 với cây max_depth=5 làm base estimator.

1. Vì sao stump được gọi là weak learner?
2. Cây sâu hơn có lợi ích và rủi ro gì?
3. Những metric hoặc thuộc tính nào cần theo dõi để chọn?

### Bài 7 — Đánh giá AdaBoost

Một tập dữ liệu có 2% mẫu dương. AdaBoost đạt accuracy 98%, recall 0,20 và precision 0,60.

1. Vì sao accuracy 98% chưa đủ để kết luận mô hình tốt?
2. Có bao nhiêu phần mẫu dương thực tế được phát hiện theo recall?
3. Nêu ít nhất ba metric hoặc kiểm tra bổ sung cần xem.
4. Vì sao cần so sánh với DummyClassifier?

---

## 19. Đáp án tự đối chiếu

**Bài 1.**

- Weighted error = trọng số mẫu sai = 0,2 + 0,3 = **0,5**.
- Với AdaBoost nhị phân, ε = 0,5 là ngưỡng đoán ngẫu nhiên; learner không có lợi thế theo tiêu chí này.
- Tỷ lệ lỗi đếm coi mọi mẫu như nhau; weighted error tính mẫu theo trọng số hiện tại nên các mẫu khó từ vòng trước ảnh hưởng lớn hơn.

**Bài 2.**

- Với ε = 0,2: α = ½ ln(0,8/0,2) = ½ ln(4) ≈ **0,6931**.
- Khi ε giảm xuống 0,1: α = ½ ln(0,9/0,1) = ½ ln(9) ≈ **1,0986**, lớn hơn.
- α quyết định mức đóng góp của learner vào tổng bỏ phiếu; learner có weighted error thấp nhận trọng số lớn hơn.

**Bài 3.**

- Mẫu đúng nhân exp(−0,6931) ≈ **0,5**.
- Mẫu sai nhân exp(0,6931) ≈ **2**.
- Trọng số chưa chuẩn hóa: bốn mẫu đúng mỗi mẫu 0,1; mẫu sai 0,4; tổng 0,8.
- Trọng số mẫu sai sau chuẩn hóa = 0,4/0,8 = **0,5**.
- Tổng trọng số sau chuẩn hóa = **1**.

**Bài 4.**

1. Cấu hình B có learning_rate=0,1 nên mỗi learner được giảm cường độ đóng góp nhiều hơn cấu hình A.
2. Mỗi learner đóng góp ít hơn nên ensemble có thể cần nhiều vòng để tích lũy mức biểu diễn tương đương.
3. Không. Cần so sánh validation/CV, metric, độ phân tán, thời gian và nguy cơ overfit; nhiều learner không tự bảo đảm hiệu năng tốt hơn.

**Bài 5.**

1. Mẫu sai được tăng trọng số tương đối sau mỗi vòng nếu tiếp tục bị phân loại sai.
2. Mô hình có thể tập trung quá nhiều vào nhãn sai/outlier, làm giảm khả năng tổng quát hóa.
3. Kiểm tra nguồn nhãn, bản ghi gốc, lỗi nhập liệu, đặc trưng thiếu, tính đại diện và bối cảnh nghiệp vụ. Chỉ loại hoặc sửa khi có bằng chứng; không xóa tự động chỉ vì mô hình khó dự đoán.

**Bài 6.**

1. Stump chỉ có một phép chia hoặc độ sâu tối đa 1, năng lực biểu diễn yếu và thường có thể học nhanh.
2. Cây sâu hơn nắm bắt tương tác phức tạp hơn nhưng từng learner có thể overfit, khiến ensemble nhạy với nhiễu.
3. Theo dõi ROC-AUC/PR-AUC, precision, recall, F1, log loss, độ phân tán CV, số learner, thời gian, kích thước mô hình và hiệu năng theo phân khúc.

**Bài 7.**

1. Với 2% mẫu dương, mô hình dự đoán toàn âm đã có thể đạt accuracy xấp xỉ 98%. Accuracy không phản ánh khả năng phát hiện lớp hiếm.
2. Recall 0,20 nghĩa là mô hình phát hiện **20%** số mẫu dương thực tế.
3. Xem precision, F1, PR-AUC/Average Precision, confusion matrix, recall theo phân khúc và calibration nếu dùng xác suất.
4. DummyClassifier tạo baseline đơn giản để biết mô hình có thực sự tốt hơn chiến lược đoán lớp phổ biến hay không.

## 20. Ghi nhớ

- **AdaBoost** kết hợp các weak learners được huấn luyện tuần tự; mỗi vòng điều chỉnh trọng số mẫu theo lỗi của learner trước.
- **Weighted error** đo lỗi theo trọng số mẫu hiện tại, không chỉ theo số lượng mẫu sai.
- Trong AdaBoost nhị phân, learner weight là **αₜ = ½ ln((1−εₜ)/εₜ)**.
- Mẫu dự đoán sai được tăng trọng số tương đối; mẫu đúng được giảm tương đối sau chuẩn hóa.
- Dự đoán cuối là bỏ phiếu có trọng số của các learner.
- **learning_rate** điều chỉnh đóng góp learner; **n_estimators** giới hạn số vòng.
- Với nhiều lớp, SAMME dùng công thức và ngưỡng weighted error tương ứng số lớp; không nhầm với công thức nhị phân kinh điển.
- Decision stump là weak learner phổ biến; base estimator phải hỗ trợ sample_weight.
- AdaBoost có thể nhạy với nhiễu nhãn và outlier vì các mẫu khó liên tục nhận trọng số lớn.
- Tuning trong inner CV, dùng outer CV hoặc external test để đánh giá quy trình và chọn metric phù hợp với lớp hiếm.

AdaBoost cải thiện mô hình bằng cách học tuần tự từ những lỗi còn lại. Hiệu quả phụ thuộc vào chất lượng nhãn, năng lực weak learner, cách cân bằng **learning_rate với n_estimators**, và quy trình đánh giá không rò rỉ thông tin.
