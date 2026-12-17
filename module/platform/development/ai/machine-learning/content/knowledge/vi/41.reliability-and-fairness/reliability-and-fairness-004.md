# Tạo khoảng dự đoán cho hồi quy và tập nhãn phân loại bằng split conformal prediction với tập hiệu chỉnh tách khỏi tập train và test

Một mô hình hồi quy thường trả về một con số, còn mô hình phân loại thường trả về một nhãn hoặc xác suất cho từng lớp. Nhưng trong nhiều ứng dụng, một dự đoán đơn lẻ chưa thể hiện đầy đủ mức độ bất định. Người dùng có thể cần biết một khoảng giá trị hợp lý cho kết quả hồi quy hoặc một tập nhãn có khả năng chứa nhãn đúng.

**Split conformal prediction** là một phương pháp tạo khoảng dự đoán cho hồi quy và tập dự đoán cho phân loại bằng cách dành riêng một tập hiệu chỉnh (calibration set). Mô hình được huấn luyện trên tập train; tập calibration được dùng để ước lượng ngưỡng điểm không phù hợp; tập test được giữ độc lập để đánh giá sau cùng. Dưới giả định các mẫu calibration và mẫu tương lai có tính exchangeable, phương pháp đạt bảo đảm coverage biên hữu hạn mẫu mà không cần giả định phân phối Gaussian hay mô hình xác suất phải được chỉ định đúng.

Bài học thuộc chương **Độ tin cậy và công bằng** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Split conformal bổ sung một lớp định lượng về độ bao phủ cho dự đoán, đồng thời đặt ra yêu cầu rõ ràng về cách chia dữ liệu, kiểm tra độ bao phủ theo nhóm và giám sát khi phân phối thay đổi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mục tiêu của conformal prediction và ý nghĩa của coverage.
2. Phân biệt khoảng dự đoán với khoảng tin cậy của tham số hoặc giá trị trung bình.
3. Mô tả quy trình split conformal với ba tập train, calibration và test độc lập.
4. Tính ngưỡng phân vị hữu hạn mẫu từ các điểm không phù hợp.
5. Tạo khoảng dự đoán cho hồi quy bằng absolute residual.
6. Tạo tập nhãn phân loại bằng score dựa trên xác suất lớp.
7. Giải thích bảo đảm coverage biên và các giả định exchangeability.
8. Đánh giá coverage cùng độ rộng khoảng hoặc kích thước tập nhãn.
9. Nhận biết giới hạn của coverage có điều kiện, dữ liệu theo thời gian và dữ liệu phân nhóm.
10. Kiểm tra chênh lệch coverage giữa các nhóm và cân nhắc Mondrian conformal.
11. Xây dựng ví dụ scikit-learn không dùng calibration/test để fit mô hình.
12. Trình bày giới hạn và cách vận hành conformal prediction một cách có trách nhiệm.

## 2. Dự đoán điểm và dự đoán có độ bao phủ

Một mô hình hồi quy có thể dự đoán doanh thu tháng tới là 120 triệu đồng. Con số này không cho biết sai số có thể lớn đến đâu. Khoảng dự đoán có thể trả lời bằng một dải như [95, 148] triệu đồng.

Một mô hình phân loại có thể dự đoán một giao dịch là gian lận với xác suất 0,42. Nếu cần giảm rủi ro bỏ sót, hệ thống có thể trả về một tập nhãn gồm cả “gian lận” và “hợp lệ” thay vì ép thành một nhãn duy nhất.

Conformal prediction xây dựng các đầu ra dạng tập:

- **Hồi quy:** một khoảng chứa giá trị mục tiêu tương lai với xác suất bao phủ mục tiêu theo nghĩa biên.
- **Phân loại:** một tập gồm một hoặc nhiều lớp; mục tiêu là tập này chứa nhãn thật với tần suất ít nhất gần mức coverage đã chọn.

Một đầu ra rộng hoặc chứa nhiều nhãn thường thận trọng hơn nhưng kém hữu ích hơn. Vì vậy, cần đánh giá đồng thời coverage và độ hiệu quả (efficiency) của khoảng hoặc tập dự đoán.

## 3. Khoảng dự đoán khác khoảng tin cậy

Hai loại khoảng này trả lời hai câu hỏi khác nhau:

| Loại khoảng | Đối tượng | Câu hỏi |
| --- | --- | --- |
| Khoảng tin cậy (confidence interval) | Tham số hoặc đại lượng tổng thể, ví dụ trung bình | Giá trị tham số chưa biết có thể nằm ở đâu? |
| Khoảng dự đoán (prediction interval) | Một quan sát hoặc kết quả tương lai | Giá trị của một trường hợp mới có thể nằm ở đâu? |

Khoảng dự đoán thường rộng hơn khoảng tin cậy của trung bình vì còn bao gồm biến thiên giữa các quan sát. Split conformal trong bài này tạo khoảng dự đoán cho nhãn của một mẫu mới, không phải khoảng tin cậy cho hệ số mô hình.

## 4. Coverage và mức sai số alpha

Chọn mức sai số không bao phủ alpha, với 0 < alpha < 1. Mức coverage mục tiêu là:

\[
1-\alpha.
\]

Ví dụ:

- alpha = 0,10 tương ứng coverage mục tiêu 90%.
- alpha = 0,05 tương ứng coverage mục tiêu 95%.
- alpha = 0,01 tương ứng coverage mục tiêu 99%.

Coverage thực nghiệm trên test được tính bằng tỷ lệ mẫu mà giá trị thật nằm trong khoảng hoặc nhãn thật thuộc tập dự đoán:

\[
\widehat{Coverage}=
\frac{1}{n_{test}}\sum_{i=1}^{n_{test}}
\mathbb{1}\{y_i\in C(x_i)\}.
\]

Coverage là thuộc tính của quy trình dự đoán trên các mẫu tương lai theo giả định exchangeability. Nó không có nghĩa mỗi cá nhân cụ thể có xác suất đúng chính xác 90% hoặc 95% sau khi đã quan sát feature của họ.

## 5. Ý tưởng của conformal prediction

Conformal prediction đánh giá mức độ “khác thường” của một cặp đầu vào và nhãn bằng một điểm không phù hợp (nonconformity score). Điểm càng lớn thì cặp đó càng khó phù hợp với hành vi của mô hình.

Quy trình tổng quát:

1. Huấn luyện mô hình dự đoán trên tập train.
2. Dùng mô hình đã cố định để tính điểm không phù hợp cho từng mẫu calibration.
3. Tính phân vị hữu hạn mẫu của các điểm calibration.
4. Với đầu vào mới, đưa ra các giá trị nhãn mà điểm không phù hợp không vượt ngưỡng.

Tập calibration không dùng để fit tham số mô hình dự đoán. Việc tách riêng này giúp điểm calibration và điểm của mẫu tương lai có vai trò đối xứng dưới giả định exchangeability.

## 6. Chia dữ liệu thành train, calibration và test

Split conformal cần ba partition có vai trò khác nhau:

| Tập | Vai trò | Được dùng để làm gì? |
| --- | --- | --- |
| Train (proper training set) | Học mô hình | Fit preprocessing, feature selection, mô hình và các tham số đã chọn |
| Calibration | Hiệu chỉnh ngưỡng conformal | Tính điểm không phù hợp và phân vị q |
| Test | Đánh giá cuối | Đo coverage, độ rộng/kích thước tập và metric sau khi khóa quy trình |

Một cách chia minh họa là 60% train, 20% calibration và 20% test. Tỷ lệ phù hợp phụ thuộc kích thước dữ liệu, độ hiếm của nhóm hoặc lớp và mức alpha cần đạt.

Nếu cần chọn hyperparameter, feature hoặc mô hình, thực hiện việc đó bên trong dữ liệu train bằng validation hoặc cross-validation. Sau khi chốt cấu hình, fit mô hình cuối trên phần train được phép, rồi mới tính score trên calibration. Không dùng calibration để chọn mô hình và sau đó vẫn xem ngưỡng conformal là độc lập.

Không fit lại mô hình bằng cách gộp calibration vào train sau khi đã tính q. Mô hình thay đổi sẽ làm phân phối score của nó thay đổi, khiến ngưỡng cũ không còn được hiệu chỉnh cho predictor mới.

## 7. Exchangeability: giả định nền tảng

Một dãy quan sát được gọi là exchangeable nếu phân phối chung không thay đổi khi hoán vị thứ tự các quan sát. Dữ liệu độc lập và cùng phân phối (i.i.d.) là một trường hợp đặc biệt đủ để có exchangeability, nhưng exchangeability không yêu cầu phải mô hình hóa một phân phối cụ thể.

Split conformal đạt coverage biên hữu hạn mẫu khi các mẫu calibration và mẫu tương lai có thể xem là exchangeable, với mô hình dự đoán được cố định độc lập với calibration.

Giả định này có thể không phù hợp khi:

- Dữ liệu tương quan theo thời gian và phân phối thay đổi.
- Calibration đến từ một bệnh viện hoặc địa điểm khác hẳn môi trường triển khai.
- Có thay đổi chính sách, thiết bị, quy trình đo hoặc hành vi người dùng.
- Cách lấy mẫu calibration khác cách các trường hợp tương lai xuất hiện.

Khi giả định bị vi phạm, bảo đảm coverage chuẩn không còn tự động áp dụng. Cần kiểm tra drift, thiết kế đánh giá phù hợp và cân nhắc biến thể conformal dành cho cấu trúc dữ liệu cụ thể.

## 8. Điểm không phù hợp cho hồi quy

Giả sử mô hình hồi quy đã fit là f(x). Với mẫu calibration thứ i, dự đoán là f(x_i) và giá trị thật là y_i.

Điểm không phù hợp đơn giản nhất là absolute residual:

\[
s_i=|y_i-f(x_i)|.
\]

Residual lớn nghĩa là mô hình dự đoán mẫu đó kém chính xác hơn. Ta sắp xếp các score calibration từ nhỏ đến lớn và lấy một phân vị hữu hạn mẫu q.

Với đầu vào mới x, khoảng dự đoán đối xứng là:

\[
C(x)=[f(x)-q,\ f(x)+q].
\]

Đây là khoảng có cùng bán kính q quanh dự đoán điểm. Nó dễ triển khai và có bảo đảm coverage biên dưới exchangeability, nhưng không thích nghi với mức nhiễu khác nhau giữa các vùng feature.

## 9. Phân vị hữu hạn mẫu

Gọi n_cal là số điểm calibration và alpha là mức sai số không bao phủ. Đặt:

\[
k=\left\lceil(n_{cal}+1)(1-\alpha)\right\rceil.
\]

Sắp xếp các score:

\[
s_{(1)}\leq s_{(2)}\leq\cdots\leq s_{(n_{cal})}.
\]

Ngưỡng conformal là:

\[
q=
\begin{cases}
s_{(k)}, & k\leq n_{cal},\\
+\infty, & k>n_{cal}.
\end{cases}
\]

Việc dùng n_cal + 1 thay vì chỉ lấy phân vị thực nghiệm 1 - alpha tạo hiệu chỉnh hữu hạn mẫu. Nếu calibration set quá nhỏ so với mức coverage yêu cầu, k có thể lớn hơn n_cal và q bằng vô cực; khi đó khoảng trở nên không hữu ích nhưng vẫn thể hiện đúng giới hạn thông tin của dữ liệu.

Nếu có nhiều score bằng nhau, cách xử lý ties có thể làm coverage bảo thủ hơn. Có thể dùng randomized conformal để xử lý ties theo một quy tắc ngẫu nhiên, nhưng cần ghi rõ cách triển khai.

## 10. Ví dụ tính khoảng hồi quy bằng tay

Giả sử có 9 residual calibration đã sắp xếp:

\[
[1,\ 1.5,\ 2,\ 2.2,\ 2.8,\ 3,\ 3.5,\ 4,\ 5].
\]

Chọn alpha = 0,20. Khi đó:

\[
k=\lceil(9+1)(1-0.20)\rceil=8.
\]

Do đó q = 4. Nếu mô hình dự đoán cho một khách hàng mới là 120, khoảng conformal là:

\[
[120-4,\ 120+4]=[116,\ 124].
\]

Diễn giải: dưới giả định exchangeability và với predictor đã cố định, quy trình được thiết kế để bao phủ ít nhất 80% các giá trị mục tiêu tương lai theo nghĩa biên. Không được diễn giải rằng xác suất có điều kiện cho riêng khách hàng này chính xác là 80%.

## 11. Khoảng hồi quy thích nghi theo mức nhiễu

Khoảng đối xứng với absolute residual dùng cùng q cho mọi x. Nếu sai số thay đổi theo vùng feature, khoảng có thể quá rộng ở vùng ít nhiễu và quá hẹp ở vùng nhiễu cao.

Một biến thể dùng normalized residual:

\[
s_i=\frac{|y_i-f(x_i)|}{\hat\sigma(x_i)},
\]

trong đó sigma-hat(x) là ước lượng thang sai số dương. Khoảng dự đoán:

\[
C(x)=
[f(x)-q\hat\sigma(x),\ f(x)+q\hat\sigma(x)].
\]

Mô hình thang sai số phải được fit chỉ bằng dữ liệu train hoặc quy trình cross-fitting độc lập với calibration scores. Nó không được fit bằng residual calibration rồi dùng chính các residual đó như thể score chưa bị thích nghi.

Normalized conformal có thể tạo khoảng rộng hơn ở vùng khó và hẹp hơn ở vùng dễ, nhưng bảo đảm chuẩn vẫn là coverage biên; nó không tự đảm bảo coverage chính xác tại từng x.

## 12. Điểm không phù hợp cho phân loại

Với phân loại nhiều lớp, mô hình tạo xác suất p-hat(y=c | x) cho từng lớp c. Một score đơn giản cho cặp (x_i, y_i) là:

\[
s_i=1-\hat p(y_i\mid x_i).
\]

Nếu mô hình gán xác suất cao cho nhãn thật, score nhỏ. Nếu xác suất nhãn thật thấp, score lớn.

Sau khi tính q từ các score calibration, tập dự đoán cho x mới là:

\[
C(x)=
\{c:\ 1-\hat p(c\mid x)\leq q\}.
\]

Tập có thể chứa một nhãn, nhiều nhãn hoặc trong một số cấu hình score/ngưỡng có thể rỗng. Tập nhiều nhãn thể hiện sự bất định; không nên ép nó thành một nhãn duy nhất nếu mục tiêu là giữ coverage.

## 13. Ví dụ tính tập nhãn phân loại

Giả sử mô hình dự đoán ba xác suất:

| Lớp | Xác suất | Score 1 - p |
| --- | ---: | ---: |
| A | 0,70 | 0,30 |
| B | 0,22 | 0,78 |
| C | 0,08 | 0,92 |

Nếu ngưỡng calibration q = 0,80, tập dự đoán gồm A và B vì score của hai lớp này không vượt q. Lớp C bị loại.

Nếu q tăng lên 0,95, cả ba lớp được giữ lại. Nếu q giảm xuống 0,25, không lớp nào có score đủ nhỏ trong ví dụ này; tập rỗng là một kết quả có thể xảy ra với quy tắc score đơn giản.

Kích thước tập trung bình là một chỉ số hiệu quả quan trọng. Tập luôn chứa mọi lớp sẽ đạt coverage 100% nhưng không giúp thu hẹp quyết định.

## 14. Các score phân loại khác: margin và APS

Score 1 - p của nhãn thật dễ hiểu, nhưng không phải lựa chọn duy nhất.

- **Margin score:** dựa trên chênh lệch giữa xác suất lớp đứng đầu và lớp được xét; có thể biểu diễn mức cạnh tranh giữa các lớp.
- **APS (Adaptive Prediction Sets):** sắp xếp lớp theo xác suất dự đoán và dùng tổng xác suất tích lũy đến vị trí của nhãn thật làm score. Một số biến thể dùng randomized tie-breaking.
- **RAPS (Regularized APS):** bổ sung penalty theo thứ hạng để kiểm soát kích thước tập ở bài toán nhiều lớp.

Các score khác nhau tạo tập dự đoán có kích thước và cấu trúc khác nhau. Khi thay score, phải tính lại calibration scores và q; không dùng lại ngưỡng của score cũ.

## 15. Bảo đảm coverage biên có nghĩa gì?

Dưới exchangeability, split conformal cung cấp bảo đảm dạng:

\[
P\{Y_{new}\in C(X_{new})\}\geq 1-\alpha.
\]

Xác suất ở đây được xét trên ngẫu nhiên của tập calibration và mẫu mới (với predictor đã được fit độc lập). Đây là **marginal coverage**.

Nó không đồng nghĩa:

- Mỗi giá trị x đều có coverage đúng 1 - alpha.
- Mỗi nhóm tuổi, giới tính, khu vực hoặc bệnh viện đều có coverage như nhau.
- Mọi lần chạy trên một dataset cố định đều có coverage thực nghiệm chính xác bằng mục tiêu.
- Mô hình dự đoán trung tâm là không thiên lệch hoặc nguyên nhân đã được xác định.

Coverage thực nghiệm trên một test set hữu hạn dao động quanh mức mục tiêu. Nên báo cả khoảng tin cậy nhị thức hoặc độ bất định khi test set nhỏ.

## 16. Đánh giá khoảng dự đoán hồi quy

Ít nhất cần báo cáo:

- **Empirical coverage:** tỷ lệ y thật nằm trong khoảng.
- **Mean interval width:** độ rộng trung bình của khoảng.
- **Median hoặc phân vị độ rộng:** cho thấy các trường hợp khoảng rất rộng.
- **Coverage theo nhóm:** nếu có nhóm quan trọng và đủ dữ liệu.
- **Coverage theo vùng dự đoán hoặc thời gian:** để phát hiện vùng mô hình hoạt động kém.

Một mô hình có khoảng rất rộng dễ đạt coverage cao nhưng ít hữu ích. Một mô hình có khoảng hẹp nhưng coverage thấp có thể khiến người dùng quá tin vào dự đoán. Cần xem trade-off coverage-width và đặt mức alpha theo chi phí rủi ro.

## 17. Đánh giá tập nhãn phân loại

Với classification set, các chỉ số quan trọng:

- **Set coverage:** tỷ lệ mẫu mà nhãn thật thuộc tập dự đoán.
- **Mean set size:** số nhãn trung bình trong mỗi tập.
- **Singleton rate:** tỷ lệ mẫu có đúng một nhãn trong tập.
- **Empty-set rate:** tỷ lệ tập rỗng nếu score cho phép tình huống này.
- **Class-conditional coverage:** coverage riêng theo lớp.
- **Coverage theo subgroup:** coverage riêng theo nhóm nghiệp vụ hoặc nhóm nhạy cảm.

Một tập đơn nhãn thường dễ ra quyết định hơn; tập nhiều nhãn báo hiệu mô hình chưa đủ phân biệt ở vùng đó. Tuy nhiên, set size nhỏ không có ý nghĩa nếu coverage không đạt mục tiêu.

## 18. Tách calibration khỏi train và test trong thực tế

Một quy trình an toàn:

1. Chia dữ liệu ban đầu thành train, calibration và test trước khi fit sampler hoặc preprocessing có học tham số.
2. Dùng train để chọn feature, hyperparameter và huấn luyện predictor.
3. Khóa predictor và toàn bộ preprocessing.
4. Tính score trên calibration bằng đúng predictor đã khóa.
5. Tính q theo công thức hữu hạn mẫu.
6. Dự đoán khoảng hoặc tập nhãn cho test.
7. Đánh giá coverage và efficiency trên test một lần sau khi quy trình đã cố định.

Không dùng calibration để chọn giữa nhiều predictor rồi báo cáo coverage conformal như thể calibration độc lập. Nếu cần so sánh nhiều mô hình, dùng validation bên trong train; sau khi chọn mô hình, fit predictor cuối và dùng calibration mới.

Nếu dữ liệu có group, duplicate hoặc mẫu lặp theo người dùng, cần chia theo đơn vị độc lập phù hợp. Nếu cùng một người xuất hiện ở cả calibration và test, giả định exchangeability ở cấp dòng có thể không phản ánh câu hỏi tổng quát hóa sang người mới.

## 19. Ví dụ Python: split conformal cho hồi quy

Ví dụ dưới đây dùng dữ liệu tổng hợp. Dữ liệu được chia thành train, calibration và test. Mô hình chỉ fit trên train; q chỉ được tính từ residual calibration; test chỉ được dùng để đo coverage và độ rộng.

~~~python
import numpy as np
from sklearn.datasets import make_regression
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split

def finite_sample_quantile(scores, alpha):
    scores = np.sort(np.asarray(scores, dtype=float))
    n_cal = len(scores)
    k = int(np.ceil((n_cal + 1) * (1 - alpha)))
    if k > n_cal:
        return np.inf
    return scores[k - 1]

X, y = make_regression(
    n_samples=5000,
    n_features=12,
    n_informative=8,
    noise=18.0,
    random_state=42,
)

# 20% test được giữ riêng; 25% của phần còn lại làm calibration.
X_proper, X_test, y_proper, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42
)
X_train, X_cal, y_train, y_cal = train_test_split(
    X_proper, y_proper, test_size=0.25, random_state=17
)

model = RandomForestRegressor(
    n_estimators=300,
    min_samples_leaf=3,
    random_state=42,
    n_jobs=-1,
)
model.fit(X_train, y_train)

# Calibration scores: absolute residuals on data unseen by the fitted model.
cal_prediction = model.predict(X_cal)
cal_scores = np.abs(y_cal - cal_prediction)

alpha = 0.10
q = finite_sample_quantile(cal_scores, alpha)

# Evaluate only after model and q are fixed.
test_prediction = model.predict(X_test)
lower = test_prediction - q
upper = test_prediction + q
coverage = np.mean((y_test >= lower) & (y_test <= upper))
mean_width = np.mean(upper - lower)

print("Target coverage:", 1 - alpha)
print("Calibration threshold:", q)
print("Test coverage:", coverage)
print("Mean interval width:", mean_width)
~~~

Nếu q là vô cực, calibration set chưa đủ lớn để đạt mức alpha theo hiệu chỉnh hữu hạn mẫu. Không nên thay q bằng một phân vị thấp hơn chỉ để tạo khoảng hữu hạn; cần tăng calibration data hoặc chấp nhận mức alpha lớn hơn nếu phù hợp với yêu cầu rủi ro.

## 20. Ví dụ Python: split conformal cho phân loại

Ví dụ dùng Logistic Regression trên dữ liệu tổng hợp. Mỗi lớp được đưa vào tập dự đoán nếu score 1 - xác suất lớp không vượt q.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

def finite_sample_quantile(scores, alpha):
    scores = np.sort(np.asarray(scores, dtype=float))
    n_cal = len(scores)
    k = int(np.ceil((n_cal + 1) * (1 - alpha)))
    if k > n_cal:
        return np.inf
    return scores[k - 1]

X, y = make_classification(
    n_samples=6000,
    n_features=16,
    n_informative=8,
    n_redundant=3,
    n_classes=3,
    n_clusters_per_class=2,
    weights=[0.70, 0.22, 0.08],
    random_state=42,
)

X_proper, X_test, y_proper, y_test = train_test_split(
    X, y, test_size=0.20, stratify=y, random_state=42
)
X_train, X_cal, y_train, y_cal = train_test_split(
    X_proper,
    y_proper,
    test_size=0.25,
    stratify=y_proper,
    random_state=17,
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=3000),
)
model.fit(X_train, y_train)

classes = model.classes_
class_to_col = {label: col for col, label in enumerate(classes)}

cal_prob = model.predict_proba(X_cal)
cal_true_col = np.array([class_to_col[label] for label in y_cal])
cal_scores = 1.0 - cal_prob[np.arange(len(y_cal)), cal_true_col]

alpha = 0.10
q = finite_sample_quantile(cal_scores, alpha)

test_prob = model.predict_proba(X_test)
prediction_sets = (1.0 - test_prob) <= q
test_true_col = np.array([class_to_col[label] for label in y_test])
covered = prediction_sets[np.arange(len(y_test)), test_true_col]

coverage = covered.mean()
mean_set_size = prediction_sets.sum(axis=1).mean()
empty_rate = (prediction_sets.sum(axis=1) == 0).mean()

print("Target coverage:", 1 - alpha)
print("Calibration threshold:", q)
print("Test set coverage:", coverage)
print("Mean prediction-set size:", mean_set_size)
print("Empty-set rate:", empty_rate)
~~~

Ví dụ dùng một score phân loại đơn giản. Với bài toán nhiều lớp, APS hoặc RAPS có thể tạo tập dự đoán hữu ích hơn tùy cấu trúc xác suất. Dù dùng score nào, phải hiệu chỉnh q bằng đúng score đó trên calibration độc lập.

## 21. Conformal và độ tin cậy theo nhóm

Coverage biên có thể che giấu chênh lệch giữa các nhóm. Ví dụ, mô hình đạt 95% coverage tổng thể nhưng chỉ đạt 82% ở một nhóm nhỏ và 97% ở nhóm còn lại.

Nên kiểm tra:

- Coverage theo nhóm tuổi, giới tính, khu vực hoặc nhóm nghiệp vụ khi phù hợp và được phép.
- Độ rộng khoảng hoặc set size theo nhóm.
- Số lượng calibration/test của từng nhóm.
- Tỷ lệ lỗi và chất lượng dữ liệu theo nhóm.

**Mondrian conformal** có thể tính ngưỡng q riêng cho từng nhóm đã định nghĩa trước. Nếu exchangeability được thỏa trong từng nhóm và calibration group đủ lớn, phương pháp có thể tạo bảo đảm coverage biên theo nhóm. Đây không phải bảo đảm coverage có điều kiện cho từng cá nhân, cũng không tự động bảo đảm mọi định nghĩa fairness khác.

Với nhóm ít mẫu, quantile riêng có thể rất thô hoặc bằng vô cực. Có thể cần gộp nhóm theo quy tắc có cơ sở, thu thập thêm dữ liệu hoặc dùng phương pháp khác; không nên âm thầm bỏ nhóm có kết quả kém.

## 22. Dữ liệu theo thời gian, nhóm và phân phối thay đổi

Split conformal chuẩn dựa trên exchangeability. Dữ liệu chuỗi thời gian thường vi phạm giả định này do tự tương quan và drift.

Các cách tiếp cận cần cân nhắc:

- **Rolling/online conformal:** cập nhật calibration window theo thời gian để phản ánh dữ liệu gần đây.
- **Block conformal:** giữ các khối thời gian hoặc nhóm phụ thuộc cùng nhau trong quy trình đánh giá.
- **Weighted conformal:** điều chỉnh trọng số khi có giả định về covariate shift và ước lượng density ratio phù hợp.
- **Group-aware calibration:** chia calibration theo thực thể hoặc nhóm triển khai nếu mục tiêu yêu cầu.

Các biến thể này có giả định và bảo đảm riêng. Không thể chỉ sắp xếp dữ liệu theo thời gian rồi dùng công thức split conformal thông thường và tuyên bố bảo đảm exchangeability vẫn còn.

Khi triển khai, cần giám sát coverage theo cửa sổ thời gian, nhóm, độ rộng khoảng và set size; cập nhật calibration khi có nhãn mới và quy trình đã được xác thực.

## 23. Những lựa chọn thiết kế và lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng calibration để fit predictor | Score không còn độc lập với predictor | Fit predictor trên train, calibration chỉ tính score |
| Dùng test để chọn q hoặc alpha | Rò rỉ thông tin đánh giá | Khóa alpha và q từ calibration trước khi test |
| Fit lại mô hình sau khi tính q | Ngưỡng không còn khớp predictor | Không refit sau calibration hoặc hiệu chỉnh lại bằng tập calibration mới |
| Chọn hyperparameter bằng calibration | Mất tính độc lập của calibration scores | Tuning bên trong train |
| Calibration set quá nhỏ | q thô hoặc vô cực | Tăng số mẫu calibration |
| Báo coverage mà không báo width/set size | Khoảng quá rộng vẫn trông tốt | Báo coverage cùng efficiency |
| Diễn giải marginal coverage thành conditional coverage | Tuyên bố quá mức về từng cá nhân/nhóm | Báo đúng loại bảo đảm và kiểm tra subgroup |
| Dùng split conformal trên chuỗi drift mạnh | Coverage có thể suy giảm | Rolling/weighted/block conformal phù hợp và giám sát |
| Chỉ báo coverage tổng thể | Bỏ qua nhóm có coverage thấp | Báo cáo theo nhóm khi đủ dữ liệu |
| Dùng score khác nhưng giữ q cũ | Sai hiệu chỉnh | Tính lại q cho score mới |

## 24. Quy trình triển khai và báo cáo

Quy trình gợi ý:

1. Xác định loại đầu ra cần có: khoảng hồi quy hay tập nhãn phân loại.
2. Chọn alpha theo yêu cầu rủi ro và chi phí quyết định.
3. Xác định đơn vị exchangeability: dòng, cá nhân, thiết bị, bệnh viện hay nhóm thời gian.
4. Chia train, calibration và test trước mọi bước học từ dữ liệu.
5. Tuning và fit preprocessing/model chỉ trong train.
6. Khóa predictor và chọn nonconformity score phù hợp.
7. Tính q bằng phân vị hữu hạn mẫu trên calibration.
8. Tạo khoảng hoặc tập nhãn trên test mà không thay đổi q.
9. Báo coverage, width/set size, subgroup và độ bất định của metric.
10. Kiểm tra drift và lập kế hoạch cập nhật calibration sau triển khai.

Một báo cáo có thể tái lập cần ghi:

- Phiên bản dữ liệu, cách chia và random seed.
- Kích thước train, calibration và test.
- Mô hình dự đoán và quy trình preprocessing.
- Nonconformity score, alpha, n_cal và q.
- Coverage cùng interval width hoặc prediction-set size.
- Kết quả theo nhóm và theo thời gian nếu phù hợp.
- Giới hạn của giả định exchangeability.

## 25. Bài tập, đáp án và checklist

Các số liệu sau là **giả định để luyện tập**, không phải kết quả của một hệ thống thực tế.

### Bài A — Chia tập đúng

Một nhóm có 10.000 hồ sơ và muốn tạo khoảng dự đoán 90% cho thời gian xử lý.

1. Hãy đề xuất cách chia train, calibration và test.
2. Tập nào được dùng để fit mô hình?
3. Vì sao không được dùng calibration để chọn hyperparameter rồi tính q trên cùng tập?

### Bài B — Tính phân vị hữu hạn mẫu

Calibration có 99 score đã sắp xếp tăng dần. Chọn alpha = 0,10.

1. Tính k.
2. Chọn score nào làm q?
3. Nếu chỉ có 8 score với cùng alpha, điều gì xảy ra?

### Bài C — Tạo khoảng hồi quy

Mô hình dự đoán giá bán một căn nhà là 3,2 tỷ đồng. Calibration cho q = 0,25 tỷ đồng.

1. Khoảng conformal là bao nhiêu?
2. Coverage mục tiêu nếu alpha = 0,05 là bao nhiêu?
3. Khoảng này có phải confidence interval của giá trung bình không?

### Bài D — Tập nhãn phân loại

Một classifier dự đoán ba lớp với xác suất [0,65; 0,25; 0,10]. Ngưỡng q = 0,80 theo score 1 - p.

1. Tính score của từng lớp.
2. Tập dự đoán gồm những lớp nào?
3. Nếu q = 0,30 thì có thể xảy ra điều gì?

### Bài E — Coverage và fairness

Một mô hình đạt coverage 95% trên toàn bộ test. Nhóm A đạt 97%, nhóm B đạt 78%.

1. Vì sao coverage tổng thể chưa đủ để kết luận hệ thống đáng tin với mọi nhóm?
2. Mondrian conformal có thể thay đổi điều gì?
3. Vì sao nhóm B có ít calibration sample sẽ là một thách thức?

### Bài F — Drift

Mô hình dự báo nhu cầu theo ngày. Sau khi có chính sách mới, phân phối nhu cầu thay đổi đáng kể.

1. Giả định nào của split conformal chuẩn có thể bị vi phạm?
2. Nên giám sát những chỉ số nào?
3. Vì sao rolling hoặc online conformal cần được đánh giá lại thay vì được xem là bảo đảm tự động?

### Gợi ý đáp án

**Bài A.**

1. Ví dụ 60% train, 20% calibration và 20% test; điều chỉnh theo số lượng và độ hiếm của dữ liệu.
2. Chỉ train dùng để fit predictor và preprocessing.
3. Việc chọn mô hình dựa trên calibration làm predictor phụ thuộc vào calibration; score không còn được tạo từ một predictor cố định độc lập với tập hiệu chỉnh.

**Bài B.**

1. k = ceil((99 + 1) × 0,90) = 90.
2. q là score lớn thứ 90 theo thứ tự tăng dần.
3. k = ceil(9 × 0,90) = 9, lớn hơn 8; q = +infinity theo quy tắc hữu hạn mẫu, nên khoảng không hữu hạn.

**Bài C.**

1. [3,2 - 0,25; 3,2 + 0,25] = [2,95; 3,45] tỷ đồng.
2. 95%.
3. Không. Đây là khoảng dự đoán cho giá trị của một căn nhà mới.

**Bài D.**

1. [0,35; 0,75; 0,90].
2. Với q = 0,80, tập gồm lớp 1 và lớp 2 (hai lớp có score không vượt ngưỡng).
3. Với q = 0,30, không lớp nào đạt ngưỡng trong ví dụ; tập rỗng có thể xuất hiện với score này.

**Bài E.**

1. Coverage biên tổng thể có thể che giấu chênh lệch lớn giữa nhóm.
2. Mondrian conformal có thể dùng ngưỡng riêng theo nhóm để đạt coverage biên trong từng nhóm dưới exchangeability trong nhóm.
3. Quantile riêng không ổn định, độ phân giải kém hoặc bằng vô cực; cần thêm dữ liệu và báo rõ giới hạn.

**Bài F.**

1. Exchangeability giữa calibration và dữ liệu tương lai có thể bị vi phạm do drift.
2. Coverage theo cửa sổ, độ rộng khoảng, residual, drift feature/target và coverage theo nhóm.
3. Các biến thể có giả định riêng và cần kiểm tra trên dữ liệu theo thời gian; cập nhật cửa sổ không tự bảo đảm coverage nếu drift quá mạnh hoặc cách cập nhật không phù hợp.

### Checklist

**Thiết kế và chia dữ liệu**

- [ ] Đã xác định đầu ra là prediction interval hay prediction set.
- [ ] Đã chọn alpha theo yêu cầu rủi ro.
- [ ] Đã xác định đơn vị exchangeability.
- [ ] Đã chia train, calibration và test riêng biệt.
- [ ] Predictor và preprocessing được fit độc lập với calibration.
- [ ] Hyperparameter được chọn bên trong train.

**Hiệu chỉnh conformal**

- [ ] Nonconformity score phù hợp với bài toán.
- [ ] Dùng phân vị hữu hạn mẫu với k = ceil((n_cal + 1)(1 - alpha)).
- [ ] Xử lý trường hợp k > n_cal bằng q = +infinity.
- [ ] Không refit predictor sau khi tính q.
- [ ] Score thay đổi thì q được tính lại.

**Đánh giá và công bằng**

- [ ] Test chỉ dùng sau khi predictor, alpha và q đã khóa.
- [ ] Báo coverage cùng interval width hoặc set size.
- [ ] Đã kiểm tra coverage theo lớp, nhóm và thời gian khi phù hợp.
- [ ] Không diễn giải marginal coverage thành bảo đảm cho từng cá nhân.
- [ ] Đã kiểm tra exchangeability và drift.
- [ ] Đã ghi rõ giới hạn và kế hoạch cập nhật calibration.

Ghi nhớ:

- Split conformal tách tập train, calibration và test để tạo khoảng hoặc tập dự đoán có coverage biên hữu hạn mẫu.
- Hồi quy có thể dùng absolute residual; phân loại có thể dùng score 1 - xác suất của nhãn thật.
- Ngưỡng q dùng phân vị k = ceil((n_cal + 1)(1 - alpha)); nếu k vượt n_cal thì q vô cực.
- Bảo đảm chuẩn dựa trên exchangeability và là marginal coverage, không phải coverage có điều kiện cho từng x hoặc từng nhóm.
- Coverage cần được xem cùng độ rộng khoảng hoặc kích thước tập nhãn.
- Calibration không được dùng để fit predictor hoặc chọn hyperparameter; test không được dùng để chọn q.
- Fairness cần kiểm tra coverage và efficiency theo nhóm; Mondrian conformal có thể hỗ trợ coverage biên theo nhóm khi giả định phù hợp và đủ dữ liệu.
- Drift, phụ thuộc theo thời gian và thay đổi quần thể có thể phá vỡ giả định chuẩn; cần giám sát và chọn biến thể conformal phù hợp.

Trong module **AI_MACHINE_LEARNING**, split conformal prediction bổ sung khoảng dự đoán và tập nhãn có kiểm soát coverage cho mô hình hồi quy và phân loại. Giá trị của phương pháp phụ thuộc vào việc tách dữ liệu đúng vai trò, giữ calibration độc lập, đánh giá cả coverage lẫn efficiency và kiểm tra các nhóm mà hệ thống phục vụ.
