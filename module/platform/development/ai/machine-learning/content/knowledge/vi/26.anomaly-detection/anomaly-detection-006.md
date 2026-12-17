# Robust covariance cho dữ liệu có giả định phù hợp

## 1. Phát hiện bất thường bằng cấu trúc hiệp phương sai

Trong nhiều bài toán, dữ liệu bình thường không nằm trong một hình cầu quanh trung bình. Các đặc trưng có thể biến thiên theo những hướng khác nhau và có tương quan với nhau. Ví dụ, nhiệt độ và áp suất của một máy công nghiệp có thể tăng cùng nhau trong chế độ vận hành bình thường. Một quan sát có từng giá trị riêng lẻ chưa quá lớn nhưng tổ hợp của chúng rất hiếm gặp vẫn có thể là bất thường.

**Robust covariance** là cách ước lượng vị trí trung tâm và ma trận hiệp phương sai sao cho ít bị ảnh hưởng bởi một số điểm ngoại lai. Từ các ước lượng bền vững này, ta tính khoảng cách Mahalanobis để đánh giá một quan sát có nằm xa vùng dữ liệu nền hay không.

Trong scikit-learn, hai công cụ liên quan là:

- **MinCovDet:** ước lượng vị trí và hiệp phương sai bền vững bằng phương pháp Minimum Covariance Determinant (MCD).
- **EllipticEnvelope:** dùng ước lượng hiệp phương sai bền vững để xây dựng bộ phát hiện ngoại lai theo giả định dữ liệu có cấu trúc gần Gaussian/elip.

Phương pháp này hữu ích khi phần lớn dữ liệu bình thường tạo thành một đám mây đơn đỉnh, có hình dạng gần elip và số chiều không quá lớn so với số mẫu. Nó không phải lựa chọn mặc định cho mọi loại bất thường.

Trong mô-đun **AI_MACHINE_LEARNING**, người học cần chuyển bài toán thực tế thành bài toán học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Với phát hiện bất thường, điều đó bao gồm việc xác định thế nào là dữ liệu nền, kiểm tra giả định phân phối và đánh giá các điểm bị gắn cờ theo ngữ cảnh vận hành.

Sau bài học, bạn có thể:

- Giải thích vai trò của vector trung tâm và ma trận hiệp phương sai trong phát hiện bất thường.
- Phân biệt khoảng cách Euclidean với khoảng cách Mahalanobis.
- Mô tả cách MCD tìm một tập con ít bị nhiễm ngoại lai để ước lượng covariance.
- Sử dụng MinCovDet và EllipticEnvelope trong scikit-learn.
- Hiểu tham số contamination, support_fraction và assume_centered.
- Nhận diện các trường hợp robust covariance không phù hợp, đặc biệt dữ liệu đa cụm và dữ liệu nhiều chiều.
- Đánh giá kết quả bằng nhãn tham chiếu, precision-recall, tỷ lệ cảnh báo và kiểm tra nghiệp vụ.

## 2. Từ khoảng cách Euclidean đến khoảng cách Mahalanobis

### 2.1. Khoảng cách Euclidean

Với một điểm dữ liệu \(x\) và tâm \(\mu\), khoảng cách Euclidean là:

\[
d_E(x,\mu)=\sqrt{\sum_{j=1}^{p}(x_j-\mu_j)^2}.
\]

Khoảng cách này xem mọi chiều có cùng thang đo và không xét tương quan giữa các đặc trưng.

Giả sử dữ liệu vận hành có hai đặc trưng là nhiệt độ và áp suất. Nếu hai biến có tương quan dương mạnh, các quan sát bình thường có thể nằm dọc theo một dải chéo. Một điểm nằm xa dải đó theo phương vuông góc có thể bất thường dù khoảng cách Euclidean tới trung tâm không quá lớn.

### 2.2. Ma trận hiệp phương sai

Với vector ngẫu nhiên \(X\in\mathbb{R}^p\), vector trung bình là:

\[
\mu=E[X].
\]

Ma trận hiệp phương sai là:

\[
\Sigma=E[(X-\mu)(X-\mu)^\top].
\]

Phần tử đường chéo biểu diễn phương sai của từng đặc trưng; phần tử ngoài đường chéo biểu diễn hiệp phương sai giữa hai đặc trưng.

Ví dụ với hai biến:

\[
\Sigma=
\begin{bmatrix}
\sigma_1^2 & \sigma_{12}\\
\sigma_{12} & \sigma_2^2
\end{bmatrix}.
\]

Nếu \(\sigma_{12}\) lớn, hai đặc trưng biến thiên cùng nhau. Ma trận covariance mô tả cả độ phân tán theo từng chiều lẫn hướng tương quan.

### 2.3. Khoảng cách Mahalanobis

Khoảng cách Mahalanobis có dạng:

\[
\boxed{
d_M(x,\mu)=
\sqrt{(x-\mu)^\top\Sigma^{-1}(x-\mu)}
}
\]

và bình phương khoảng cách là:

\[
d_M^2(x,\mu)=
(x-\mu)^\top\Sigma^{-1}(x-\mu).
\]

Khác với Euclidean, Mahalanobis điều chỉnh theo phương sai và tương quan:

- Sai lệch lớn theo hướng dữ liệu thường biến thiên có thể chưa phải bất thường.
- Sai lệch nhỏ theo hướng dữ liệu rất ít biến thiên có thể đã đáng chú ý.
- Một tổ hợp đặc trưng hiếm gặp có thể có khoảng cách lớn dù từng biến riêng lẻ nằm trong khoảng thông thường.

Nếu \(\Sigma\) là ma trận đơn vị, Mahalanobis trở về Euclidean. Nếu các đặc trưng có phương sai khác nhau nhưng không tương quan, nó tương đương Euclidean sau khi chuẩn hóa theo độ lệch chuẩn.

### 2.4. Vùng elip

Với một ngưỡng \(c\), các điểm thỏa:

\[
(x-\mu)^\top\Sigma^{-1}(x-\mu)\leq c
\]

tạo thành một vùng elip trong hai chiều hoặc ellipsoid trong nhiều chiều.

Vùng này biểu diễn cấu trúc dữ liệu nền theo phương sai và tương quan. Điểm nằm ngoài vùng được xem là ứng viên bất thường.

Đây là mô hình hình học quan trọng của robust covariance: nếu dữ liệu nền thực sự gần một đám mây Gaussian đơn đỉnh, một ellipsoid có thể mô tả vùng bình thường khá tốt.

## 3. Vì sao covariance thông thường dễ bị ngoại lai ảnh hưởng?

### 3.1. Trung bình và covariance mẫu

Ước lượng thông thường từ \(n\) quan sát:

\[
\hat\mu=
\frac{1}{n}\sum_{i=1}^{n}x_i
\]

và:

\[
\hat\Sigma=
\frac{1}{n-1}
\sum_{i=1}^{n}
(x_i-\hat\mu)(x_i-\hat\mu)^\top.
\]

Các ước lượng này hiệu quả khi dữ liệu phù hợp với giả định và không có nhiều điểm ngoại lai nghiêm trọng. Nhưng cả trung bình lẫn covariance đều nhạy với các giá trị cực đoan.

### 3.2. Ví dụ về ảnh hưởng của một điểm cực đoan

Giả sử phần lớn quan sát có nhiệt độ khoảng 60–80 độ và áp suất khoảng 8–12 đơn vị. Một bản ghi lỗi có nhiệt độ 500 độ và áp suất 100 đơn vị có thể:

- Kéo trung bình ra xa vùng dữ liệu nền.
- Làm phương sai tăng mạnh.
- Làm covariance và hướng elip thay đổi.
- Khiến các điểm bình thường trông gần trung tâm hơn theo khoảng cách Mahalanobis đã bị biến dạng.

Hiện tượng này có thể làm giảm khả năng phát hiện những điểm bất thường khác. Một số ngoại lai còn có thể “che” lẫn nhau khiến phương pháp dựa trên covariance thông thường khó phát hiện.

### 3.3. Robust estimation

Ước lượng bền vững tìm các thống kê trung tâm và độ phân tán ít bị chi phối bởi một phần dữ liệu nhiễm ngoại lai.

Ý tưởng không phải là xóa mọi điểm khác biệt. Mục tiêu là ước lượng cấu trúc của **quần thể nền** từ phần lớn quan sát, sau đó đánh giá điểm nào lệch đáng kể khỏi cấu trúc đó.

## 4. Minimum Covariance Determinant (MCD)

### 4.1. Ý tưởng cốt lõi

MCD tìm một tập con gồm \(h\) quan sát sao cho định thức của covariance trên tập con đó nhỏ nhất. Định thức covariance phản ánh thể tích của ellipsoid chứa dữ liệu theo cấu trúc ước lượng.

Với tập con \(H\), có thể viết khái quát:

\[
\hat\mu_H=
\frac{1}{h}\sum_{i\in H}x_i
\]

và covariance của tập con:

\[
\hat\Sigma_H=
\frac{1}{h}\sum_{i\in H}
(x_i-\hat\mu_H)(x_i-\hat\mu_H)^\top.
\]

MCD chọn tập con để tối thiểu hóa:

\[
\boxed{
\det(\hat\Sigma_H)
}
\]

trên các tập con có kích thước \(h\) theo quy tắc của estimator.

Trực giác: nếu phần lớn dữ liệu bình thường tạo thành một đám mây gọn, còn một số điểm ngoại lai nằm xa, tập con có covariance determinant nhỏ thường ưu tiên phần dữ liệu nền và loại bớt ảnh hưởng của ngoại lai.

### 4.2. Các bước khái quát

Một quy trình MCD có thể được hiểu như sau:

1. Chọn kích thước tập con \(h\).
2. Tìm một tập con có covariance determinant nhỏ.
3. Tính vị trí trung tâm và covariance ban đầu từ tập con.
4. Tính khoảng cách Mahalanobis robust của các điểm.
5. Có thể thực hiện bước reweighting để cải thiện hiệu quả thống kê.
6. Trả về ước lượng vị trí và covariance bền vững.

Các triển khai thực tế dùng thuật toán tìm kiếm và tối ưu hiệu quả, không duyệt mọi tổ hợp tập con vì số tổ hợp tăng rất nhanh.

### 4.3. Kích thước tập con và độ bền vững

Tham số \(h\) ảnh hưởng đến đánh đổi giữa khả năng chống ngoại lai và hiệu quả thống kê:

- Tập con nhỏ hơn có thể loại bỏ nhiều điểm nhiễm hơn, nhưng dùng ít dữ liệu hơn.
- Tập con lớn hơn thường tận dụng nhiều dữ liệu hơn, nhưng có thể chứa thêm ngoại lai.
- MCD có breakdown point cao trong các điều kiện phù hợp; mức tối đa lý thuyết xấp xỉ 50% nhưng phụ thuộc kích thước mẫu, số chiều và cách chọn \(h\).

Không nên diễn giải rằng MCD luôn chịu được chính xác 50% ngoại lai trong mọi dữ liệu. Đây là đặc tính lý thuyết dưới các điều kiện nhất định, không phải cam kết cho mọi cấu trúc dữ liệu.

### 4.4. Raw estimate và reweighting

Một số triển khai MCD phân biệt:

- **Raw estimate:** vị trí và covariance tính trực tiếp từ tập con có determinant nhỏ.
- **Reweighted estimate:** dùng khoảng cách robust từ ước lượng ban đầu để chọn các điểm phù hợp hơn, rồi tính lại ước lượng.

Reweighting có thể cải thiện hiệu quả khi phần lớn dữ liệu thật sự tuân theo cấu trúc elip. Tuy nhiên, nó vẫn dựa trên giả định rằng có một quần thể nền đơn đỉnh có thể mô tả bằng covariance.

### 4.5. MinCovDet trong scikit-learn

MinCovDet là estimator covariance bền vững:

~~~python
from sklearn.covariance import MinCovDet

mcd = MinCovDet(
    support_fraction=None,
    random_state=42,
)

mcd.fit(X_train)

robust_location = mcd.location_
robust_covariance = mcd.covariance_

squared_distances = mcd.mahalanobis(X_test)
~~~

Các thuộc tính thường dùng:

- **location_:** vector trung tâm robust đã ước lượng.
- **covariance_:** ma trận covariance robust.
- **support_:** chỉ báo các mẫu thuộc tập support được chọn trong dữ liệu fit.
- **raw_location_ / raw_covariance_:** ước lượng ban đầu trước reweighting, nếu có trong estimator.
- **mahalanobis(X):** trả về bình phương khoảng cách Mahalanobis robust của các điểm.

MinCovDet cung cấp thống kê nền và khoảng cách; nó không tự đặt ngưỡng nghiệp vụ để quyết định một điểm là bất thường trong mọi tình huống. Người dùng cần chọn ngưỡng hoặc dùng một estimator phát hiện ngoại lai có cơ chế threshold.

## 5. EllipticEnvelope: phát hiện ngoại lai bằng robust covariance

### 5.1. Ý tưởng

EllipticEnvelope kết hợp ước lượng covariance bền vững với quy tắc phát hiện ngoại lai. Mô hình ước lượng một ellipsoid mô tả vùng dữ liệu nền, rồi tính điểm dựa trên khoảng cách Mahalanobis robust.

Điểm càng xa vùng ellipsoid thì càng có khả năng là ngoại lai theo mô hình.

### 5.2. Các phương thức dự đoán

Trong scikit-learn, các phương thức thường dùng gồm:

- **fit(X):** học vị trí và covariance robust từ dữ liệu.
- **predict(X):** trả về 1 cho inlier và -1 cho outlier.
- **decision_function(X):** điểm dương thường là inlier; điểm âm là outlier theo ngưỡng đã học.
- **score_samples(X):** điểm bất thường theo quy ước của estimator; giá trị thấp hơn biểu thị quan sát bất thường hơn.
- **mahalanobis(X):** bình phương khoảng cách Mahalanobis robust.

Không được nhầm dấu của các điểm số. Nếu muốn sắp xếp từ bất thường nhất đến bình thường nhất, cần hiểu quy ước đầu ra; với EllipticEnvelope, có thể dùng số đối của decision_function để tạo anomaly score tăng theo mức bất thường.

### 5.3. Tham số contamination

**contamination** biểu diễn tỷ lệ ngoại lai dự kiến trong dữ liệu dùng để fit, theo giả định của người dùng. Trong EllipticEnvelope, tham số này chủ yếu quyết định ngưỡng phân loại thông qua phân vị của điểm số.

Ví dụ, contamination=0.05 đặt ngưỡng để gắn cờ khoảng 5% điểm có score thấp nhất trong dữ liệu fit. Đây không phải xác suất một quan sát là ngoại lai, và cũng không bảo đảm đúng 5% điểm test sẽ bị gắn cờ.

Nếu contamination đặt quá thấp, mô hình có thể bỏ sót bất thường. Nếu đặt quá cao, nhiều quan sát bình thường có thể bị cảnh báo. Cần chọn tham số dựa trên hiểu biết miền dữ liệu, ngân sách kiểm tra và validation có nhãn nếu có.

### 5.4. Tham số support_fraction

**support_fraction** điều khiển tỷ lệ mẫu dùng làm support cho ước lượng MCD:

- None: estimator chọn mức support theo quy tắc mặc định để đạt tính robust phù hợp.
- Giá trị cụ thể: người dùng điều chỉnh tỷ lệ support trong miền hợp lệ.

Support fraction ảnh hưởng đến cách ước lượng trung tâm và covariance; nó khác contamination. Không nên dùng hai tham số thay thế cho nhau:

- contamination điều khiển ngưỡng gắn cờ.
- support_fraction điều khiển tập con hỗ trợ ước lượng robust.

### 5.5. Tham số assume_centered

**assume_centered=True** giả định dữ liệu đã được định tâm quanh vector 0 và estimator không cần ước lượng lại vị trí trung tâm theo cách thông thường.

Chỉ dùng tùy chọn này khi có lý do chắc chắn rằng dữ liệu đã được center phù hợp. Nếu dữ liệu chưa được định tâm, đặt assume_centered=True có thể làm khoảng cách và ngưỡng sai lệch.

### 5.6. Ví dụ khởi tạo

~~~python
from sklearn.covariance import EllipticEnvelope

detector = EllipticEnvelope(
    contamination=0.05,
    support_fraction=None,
    random_state=42,
)

detector.fit(X_train)

labels = detector.predict(X_test)
decision_scores = detector.decision_function(X_test)
anomaly_scores = -decision_scores
~~~

Quy ước nhãn:

- 1: inlier.
- -1: outlier.

Quy ước điểm:

- decision_function lớn hơn hoặc bằng 0: phía inlier theo ngưỡng đã fit.
- decision_function nhỏ hơn 0: phía outlier.
- anomaly_scores càng lớn: càng bất thường theo phép biến đổi số đối.

## 6. Khi nào giả định elip phù hợp?

Robust covariance có hiệu quả nhất khi phần lớn dữ liệu nền có thể được mô tả bằng một phân phối đơn đỉnh gần Gaussian hoặc elip trong không gian đặc trưng.

### 6.1. Dữ liệu đơn đỉnh

Một quần thể nền đơn đỉnh có một vùng trung tâm chính và độ phân tán thay đổi theo các hướng. Ví dụ:

- Chế độ vận hành ổn định của một loại máy.
- Các phép đo chất lượng từ cùng một quy trình sản xuất.
- Một nhóm thiết bị cùng model và cùng chế độ hoạt động.
- Một nhóm đối tượng tương đối đồng nhất sau khi phân tầng.

Trong các tình huống này, covariance có thể mô tả hình dạng và tương quan của vùng bình thường.

### 6.2. Dữ liệu đa đỉnh

Giả sử dữ liệu có hai chế độ vận hành bình thường:

- Máy chạy tải thấp.
- Máy chạy tải cao.

Hai chế độ có thể tạo thành hai cụm tách biệt. Một ellipsoid duy nhất bao trùm cả hai cụm có thể chứa vùng không có quan sát bình thường ở giữa, đồng thời làm khoảng cách của các điểm bất thường bị đánh giá thấp.

MCD không phải thuật toán phân cụm và không tự tìm nhiều quần thể nền. Trong trường hợp này, có thể:

- Phân tầng theo chế độ vận hành đã biết rồi fit robust covariance riêng.
- Dùng mô hình hỗn hợp nếu giả định Gaussian mixture hợp lý.
- Dùng Isolation Forest hoặc Local Outlier Factor nếu phù hợp hơn với cấu trúc.
- Dùng phương pháp mật độ như HDBSCAN để khám phá nhiều vùng mật độ.

### 6.3. Cụm cong hoặc phi tuyến

Một vùng dữ liệu dạng vòng, hình trăng lưỡi liềm hoặc manifold cong khó được mô tả bằng một ellipsoid. Điểm nằm xa tâm hình học có thể vẫn thuộc cấu trúc bình thường; điểm nằm gần tâm có thể nằm ở vùng trống không có dữ liệu.

Nếu hình dạng phi tuyến là bản chất dữ liệu, nên cân nhắc phương pháp không dựa trên một covariance toàn cục.

### 6.4. Ngoại lai có cấu trúc

Nếu điểm bất thường tạo thành một nhóm riêng có nhiều quan sát, MCD có thể coi nhóm đó là một chế độ dữ liệu khác hoặc bị ảnh hưởng tùy tỷ lệ và khoảng cách giữa các nhóm. Không nên mặc định mọi nhóm nhỏ đều là ngoại lai.

Cần xác định mục tiêu: tìm lỗi rời rạc, phát hiện chế độ vận hành mới hay phát hiện một phân khúc hiếm. Ba mục tiêu này có thể cần phương pháp khác nhau.

## 7. Giới hạn về số chiều và chất lượng dữ liệu

### 7.1. Số mẫu phải đủ lớn so với số đặc trưng

Covariance \(p\times p\) cần đủ thông tin để ước lượng và nghịch đảo. Nếu số đặc trưng gần bằng hoặc lớn hơn số mẫu, ma trận covariance có thể suy biến hoặc rất không ổn định.

MinCovDet và EllipticEnvelope không phù hợp với trường hợp số chiều lớn hơn số mẫu. Ngay cả khi \(n>p\), cần có số mẫu đủ lớn so với \(p\), đặc biệt khi dữ liệu có tương quan mạnh.

### 7.2. Đa cộng tuyến

Nếu hai đặc trưng gần như là bản sao tuyến tính của nhau, covariance có thể gần suy biến. Khi đó nghịch đảo covariance không ổn định và khoảng cách Mahalanobis có thể biến động mạnh.

Có thể:

- Loại bỏ đặc trưng trùng lặp hoặc phụ thuộc tuyến tính mạnh.
- Chọn đặc trưng dựa trên hiểu biết nghiệp vụ.
- Giảm chiều bằng PCA trước khi fit, nhưng phải đánh giá xem phép chiếu có giữ lại tín hiệu bất thường hay không.
- Tăng số mẫu hoặc tách bài toán theo nhóm đồng nhất.

Không nên kỳ vọng MCD tự giải quyết được ma trận covariance suy biến.

### 7.3. Số chiều cao và hiện tượng concentration

Khi số chiều tăng, khoảng cách giữa các điểm có thể trở nên ít phân biệt. Ước lượng covariance cần nhiều tham số hơn; với covariance đầy đủ, số phần tử độc lập tăng theo \(p(p+1)/2\).

Điều này làm tăng nguy cơ overfit, độ bất ổn và chi phí tính toán. Trong dữ liệu nhiều chiều, có thể cần chọn đặc trưng, giảm chiều hoặc dùng phương pháp phát hiện bất thường khác.

### 7.4. Đặc trưng phân loại và dữ liệu hỗn hợp

Mahalanobis dựa trên vector số và covariance. Không thể mã hóa category tùy tiện thành 1, 2, 3 rồi xem khoảng cách Euclidean/covariance là có ý nghĩa.

Với dữ liệu hỗn hợp, cần:

- Xử lý biến phân loại bằng biểu diễn phù hợp.
- Xem xét embedding hoặc mã hóa có ý nghĩa.
- Phân tầng theo nhóm category quan trọng.
- Chọn phương pháp phát hiện bất thường hỗ trợ dữ liệu hỗn hợp.

### 7.5. Thiếu dữ liệu và giá trị không hợp lệ

MinCovDet và EllipticEnvelope cần đầu vào số hợp lệ; NaN hoặc infinity thường phải được xử lý trước theo đúng API và phiên bản. Việc imputation cần được fit trên training data để tránh leakage.

Cần phân biệt:

- Giá trị thiếu do không thu thập.
- Giá trị bằng 0 hợp lệ.
- Giá trị sentinel như -999.
- Giá trị lỗi do hệ thống.

Nếu đưa mã thiếu như -999 vào covariance, mô hình có thể hiểu đó là một giá trị số cực đoan thay vì trạng thái thiếu.

## 8. Chuẩn hóa và lựa chọn đặc trưng

### 8.1. Mahalanobis có bất biến theo đổi thang tuyến tính

Về mặt toán học, nếu biến đổi tất cả đặc trưng bằng cùng một phép biến đổi tuyến tính khả nghịch và covariance được biến đổi nhất quán, khoảng cách Mahalanobis không đổi.

Vì vậy, khác với K-means Euclidean, chuẩn hóa không phải lúc nào cũng bắt buộc để định nghĩa khoảng cách Mahalanobis đầy đủ.

Tuy nhiên, trong thực tế, chuẩn hóa hoặc biến đổi vẫn có thể hữu ích để:

- Cải thiện điều kiện số khi các đặc trưng có thang đo rất khác nhau.
- Giảm ảnh hưởng của sai số số học.
- Giúp kiểm tra dữ liệu và diễn giải mô hình.
- Kết hợp với các bước chọn đặc trưng hoặc mô hình khác.

Chuẩn hóa không khắc phục được đa cộng tuyến, đa đỉnh hay cấu trúc phi tuyến.

### 8.2. Chọn đặc trưng có ý nghĩa

Chỉ nên đưa vào covariance những biến:

- Có sẵn tại thời điểm phát hiện.
- Đo cùng chế độ hoặc cùng cửa sổ thời gian.
- Có ý nghĩa so sánh giữa các quan sát.
- Không bị trùng lặp hoặc phụ thuộc tuyến tính nghiêm trọng.
- Không chứa mã định danh hoặc biến phân loại đã mã hóa tùy tiện.

Ví dụ, để phát hiện bất thường máy móc, có thể dùng nhiệt độ, áp suất, độ rung và dòng điện được đo trong cùng một cửa sổ. Không nên trộn số liệu của các loại máy khác nhau nếu mỗi loại có chế độ bình thường riêng mà chưa phân tầng.

### 8.3. PCA trước robust covariance

PCA có thể giảm chiều bằng cách chiếu dữ liệu lên các thành phần chính. Sau đó có thể áp dụng robust covariance trong không gian thấp chiều.

Nhưng PCA thông thường cũng nhạy với ngoại lai. Nếu mục tiêu là bảo toàn cấu trúc nền trong dữ liệu nhiễm ngoại lai, có thể cần PCA robust hoặc lựa chọn đặc trưng trước khi giảm chiều.

Ngoài ra, các thành phần có phương sai thấp đôi khi chứa tín hiệu bất thường quan trọng. Chỉ giữ các thành phần giải thích phần lớn phương sai không bảo đảm giữ được tín hiệu anomaly.

## 9. Chọn ngưỡng và diễn giải điểm bất thường

### 9.1. Khoảng cách không phải xác suất

Khoảng cách Mahalanobis lớn cho thấy điểm nằm xa cấu trúc trung tâm theo covariance đã ước lượng. Nó không trực tiếp là xác suất một sự cố sẽ xảy ra.

Nếu dữ liệu nền thực sự gần Gaussian đa biến và tham số được biết, bình phương khoảng cách Mahalanobis có liên hệ với phân phối chi-square với \(p\) bậc tự do. Nhưng khi tham số được ước lượng robust từ mẫu hữu hạn, có contamination hoặc dữ liệu lệch giả định, không nên áp dụng ngưỡng chi-square một cách máy móc.

### 9.2. Ngưỡng theo contamination

EllipticEnvelope dùng contamination để xác định phân vị điểm số làm ngưỡng. Ví dụ, contamination=0.02 thể hiện kỳ vọng khoảng 2% mẫu trong tập fit là ngoại lai.

Ngưỡng này phản ánh giả định của người dùng về tỷ lệ bất thường. Nếu tỷ lệ thực tế thay đổi theo mùa hoặc theo chế độ vận hành, ngưỡng cố định có thể tạo cảnh báo quá nhiều hoặc bỏ sót.

### 9.3. Ngưỡng theo validation

Nếu có tập validation được gắn nhãn độc lập, có thể:

1. Fit robust covariance trên dữ liệu huấn luyện theo thiết kế phù hợp.
2. Tính anomaly score trên validation.
3. Thử nhiều ngưỡng.
4. Chọn ngưỡng theo precision, recall, F1 hoặc chi phí vận hành.
5. Chốt ngưỡng trước khi đánh giá test.

Nếu dữ liệu validation không có nhãn, cần kết hợp phân phối score, kiểm tra thủ công các điểm được gắn cờ, ngân sách xử lý và hiểu biết miền dữ liệu.

### 9.4. Diễn giải điểm bị gắn cờ

Một điểm bị đánh dấu outlier chỉ là ứng viên cần xem xét. Có thể do:

- Lỗi cảm biến.
- Sai đơn vị đo.
- Thay đổi chế độ hoạt động.
- Sự kiện hiếm nhưng hợp lệ.
- Nhóm dữ liệu mới.
- Một sự cố thật.

Không nên tự động xóa các điểm này. Trong một số hệ thống, điểm bất thường chính là dữ liệu quan trọng nhất để điều tra.

## 10. Đánh giá mô hình phát hiện bất thường

### 10.1. Khi có nhãn

Nếu có nhãn độc lập, dùng:

- Precision: trong số điểm bị gắn cờ, bao nhiêu điểm thật sự bất thường.
- Recall: trong số bất thường đã biết, phát hiện được bao nhiêu.
- F1: cân bằng precision và recall.
- PR-AUC: hữu ích khi lớp bất thường hiếm.
- Confusion matrix: xem false positive và false negative.

Accuracy có thể gây hiểu lầm nếu phần lớn dữ liệu là bình thường.

### 10.2. Khi không có nhãn

Có thể đánh giá bằng:

- Kiểm tra thủ công một mẫu điểm score cao.
- Đánh giá theo chuyên gia hoặc quy tắc nghiệp vụ.
- Độ ổn định của điểm số và danh sách cảnh báo.
- Tỷ lệ cảnh báo mỗi ngày/ca vận hành.
- Tỷ lệ cảnh báo được xác nhận sau điều tra.
- Khả năng phát hiện các sự kiện đã biết trong lịch sử nếu có thể tái dựng.

Không có nhãn không có nghĩa là không thể đánh giá; nhưng phải nói rõ bằng chứng nào đang được sử dụng và giới hạn của nó.

### 10.3. Theo dõi drift

Sau triển khai, cần theo dõi:

- Trung tâm và covariance của dữ liệu mới.
- Phân phối anomaly score.
- Tỷ lệ điểm bị gắn cờ.
- Tỷ lệ cảnh báo được xác nhận.
- Thay đổi theo thiết bị, khu vực, ca làm hoặc mùa vụ.

Nếu chế độ vận hành thay đổi, mô hình covariance được fit trên dữ liệu cũ có thể gắn cờ một trạng thái bình thường mới như bất thường. Cần xác định khi nào nên huấn luyện lại hoặc tách mô hình theo chế độ.

## 11. Ví dụ Python với scikit-learn

Ví dụ dưới đây tạo dữ liệu nền hai chiều có tương quan, thêm một nhóm điểm ngoại lai phân bố rộng, rồi huấn luyện EllipticEnvelope. Dữ liệu được chia thành train/test; nhãn chỉ dùng để đánh giá, không truyền vào quá trình fit.

~~~python
import numpy as np

from sklearn.covariance import EllipticEnvelope, MinCovDet
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    average_precision_score,
)
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)

n_inliers = 1200
n_outliers = 100

mean = np.array([0.0, 0.0])
covariance = np.array([
    [3.0, 1.6],
    [1.6, 1.2],
])

X_inliers = rng.multivariate_normal(
    mean,
    covariance,
    size=n_inliers,
)

X_outliers = rng.uniform(
    low=[-8.0, -8.0],
    high=[8.0, 8.0],
    size=(n_outliers, 2),
)

X = np.vstack([X_inliers, X_outliers])

# Nhãn 0 = inlier, 1 = outlier; chỉ dùng để đánh giá.
y_true = np.concatenate([
    np.zeros(n_inliers, dtype=int),
    np.ones(n_outliers, dtype=int),
])

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y_true,
    test_size=0.30,
    stratify=y_true,
    random_state=42,
)

# Ước lượng vị trí và covariance robust.
mcd = MinCovDet(random_state=42).fit(X_train)

print("Robust location:")
print(mcd.location_)

print("Robust covariance:")
print(mcd.covariance_)

# Khoảng cách Mahalanobis bình phương trên test.
mcd_distances = mcd.mahalanobis(X_test)

# Bộ phát hiện ngoại lai có ngưỡng theo contamination.
detector = EllipticEnvelope(
    contamination=0.08,
    support_fraction=None,
    random_state=42,
)

detector.fit(X_train)

prediction = detector.predict(X_test)

# Đổi quy ước -1 = outlier, 1 = inlier thành 1 = outlier.
y_pred_outlier = (prediction == -1).astype(int)

# Score lớn hơn biểu thị mức bất thường cao hơn.
anomaly_score = -detector.decision_function(X_test)

print("Classification report:")
print(
    classification_report(
        y_test,
        y_pred_outlier,
        target_names=["inlier", "outlier"],
        zero_division=0,
    )
)

print("Confusion matrix:")
print(confusion_matrix(y_test, y_pred_outlier))

print(
    "Average precision:",
    average_precision_score(y_test, anomaly_score),
)

print("First 10 squared robust Mahalanobis distances:")
print(mcd_distances[:10])
~~~

### 11.1. Đọc kết quả

- **Robust location:** trung tâm được ước lượng bằng MCD.
- **Robust covariance:** ma trận mô tả phương sai và tương quan của dữ liệu nền.
- **mcd_distances:** bình phương khoảng cách Mahalanobis robust.
- **prediction:** nhãn 1 là inlier, -1 là outlier.
- **y_pred_outlier:** đổi nhãn để phù hợp quy ước đánh giá 1 là bất thường.
- **anomaly_score:** số đối của decision_function, điểm càng lớn thì càng bất thường.
- **Average precision:** đánh giá xếp hạng bất thường, phù hợp hơn accuracy khi lớp outlier hiếm.

Ví dụ này có nhãn sinh dữ liệu nên có thể tính metric. Trong ứng dụng thực tế, nhãn thường không đầy đủ; cần kết hợp điều tra cảnh báo và kiểm tra theo thời gian.

### 11.2. Giới hạn của ví dụ

- Dữ liệu nền được tạo từ một Gaussian hai chiều, phù hợp với giả định elip của phương pháp.
- Nhóm ngoại lai được tạo ngẫu nhiên; các ngoại lai nằm gần vùng nền có thể khó phát hiện.
- contamination=0.08 là giả định tỷ lệ ngoại lai, không phải xác suất được học từ nhãn.
- Hai estimator MinCovDet và EllipticEnvelope được fit riêng để minh họa hai API; không nên nhầm điểm số của chúng là xác suất.
- Ví dụ không thay thế việc kiểm tra giả định, chọn ngưỡng theo chi phí và đánh giá trên dữ liệu vận hành.

## 12. Khi nào không nên chọn robust covariance?

Cân nhắc phương pháp khác nếu:

- Dữ liệu nền có nhiều chế độ hoặc nhiều cụm tách biệt.
- Cụm có hình dạng cong hoặc manifold phi tuyến.
- Số chiều lớn so với số mẫu.
- Có nhiều đặc trưng phụ thuộc tuyến tính khiến covariance gần suy biến.
- Dữ liệu có category hoặc cấu trúc hỗn hợp chưa được biểu diễn phù hợp.
- Tỷ lệ nhiễu hoặc cơ chế sinh bất thường không phù hợp với giả định MCD.
- Cần phát hiện bất thường cục bộ trong một vùng mật độ thay đổi mạnh.

Các lựa chọn có thể thử:

| Tình huống | Phương pháp có thể cân nhắc |
| --- | --- |
| Nhiều cụm Gaussian | Gaussian Mixture Model hoặc mô hình theo từng chế độ |
| Cụm phi tuyến, vùng mật độ | Local Outlier Factor, DBSCAN/HDBSCAN |
| Nhiều chiều, quan hệ phức tạp | Isolation Forest, phương pháp dựa trên biểu diễn |
| Dữ liệu chuỗi thời gian | Mô hình dự báo phần dư, phương pháp phát hiện change point |
| Cần phát hiện nhanh trên nhiều đặc trưng hỗn hợp | Isolation Forest hoặc mô hình chuyên biệt theo miền |

Không có phương pháp thay thế nào luôn tốt hơn. Chọn theo loại bất thường, quy mô dữ liệu, yêu cầu giải thích và chi phí cảnh báo.

## 13. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng covariance thông thường khi có ngoại lai mạnh | Ngoại lai kéo lệch trung tâm và covariance | Thử MCD hoặc phương pháp robust khác |
| Nghĩ robust covariance phù hợp mọi hình dạng | Một ellipsoid không mô tả tốt nhiều cụm hoặc manifold cong | Kiểm tra hình dạng và thử phương pháp mật độ/ensemble |
| Nhầm contamination với tỷ lệ bất thường thật | Đây là giả định để đặt ngưỡng | Chọn theo validation, ngân sách cảnh báo và chuyên môn |
| Nhầm support_fraction với contamination | Một tham số ảnh hưởng ước lượng covariance, tham số kia đặt ngưỡng | Điều chỉnh và giải thích riêng từng tham số |
| Xem decision_function là xác suất | Điểm số không được hiệu chỉnh thành xác suất | Dùng score để xếp hạng, đánh giá riêng nếu cần xác suất |
| Dùng MCD khi số chiều lớn hơn số mẫu | Covariance khó ước lượng và nghịch đảo ổn định | Chọn đặc trưng, giảm chiều hoặc đổi phương pháp |
| Fit một covariance cho dữ liệu nhiều chế độ | Ellipsoid chung có thể bao vùng trống và gắn cờ sai | Phân tầng hoặc dùng mô hình nhiều thành phần |
| Mã hóa category thành số tùy tiện | Khoảng cách và covariance không còn ý nghĩa | Dùng biểu diễn phù hợp hoặc phương pháp cho dữ liệu hỗn hợp |
| Tự động xóa mọi điểm bị gắn cờ | Điểm hiếm có thể là sự cố thật hoặc nhóm quan trọng | Điều tra, xác nhận và lưu lại quyết định |
| Chỉ đánh giá bằng accuracy | Lớp bất thường thường rất hiếm | Dùng precision, recall, PR-AUC và chi phí vận hành |
| Bỏ qua drift sau triển khai | Chế độ bình thường có thể thay đổi | Theo dõi score, tỷ lệ cảnh báo và fit lại có kiểm soát |

## 14. Quy trình thực hành đề xuất

1. **Định nghĩa bất thường:** xác định sự kiện nào cần phát hiện và hành động sau cảnh báo.
2. **Xác định quần thể nền:** chọn nhóm đối tượng và chế độ vận hành tương đối đồng nhất.
3. **Chọn đặc trưng:** dùng biến số có ý nghĩa, đo cùng thời điểm và có sẵn khi phát hiện.
4. **Khám phá phân phối:** xem biểu đồ, tương quan, đa đỉnh, ngoại lai và giá trị thiếu.
5. **Kiểm tra kích thước:** bảo đảm số mẫu đủ lớn so với số chiều.
6. **Fit baseline:** bắt đầu bằng covariance thông thường để hiểu độ nhạy nếu cần.
7. **Fit MCD:** xem robust location, covariance, support và khoảng cách Mahalanobis.
8. **Fit EllipticEnvelope:** chọn contamination theo giả định vận hành.
9. **So sánh phương pháp:** thử Isolation Forest hoặc LOF nếu giả định elip không phù hợp.
10. **Chọn ngưỡng:** dùng validation có nhãn hoặc quy trình điều tra mẫu score cao.
11. **Đánh giá:** precision, recall, PR-AUC, tỷ lệ cảnh báo và độ ổn định.
12. **Triển khai:** lưu scaler/biến đổi, estimator và ngưỡng cùng phiên bản dữ liệu.
13. **Giám sát:** theo dõi phân phối score, tỷ lệ cảnh báo và thay đổi chế độ nền.

## 15. Bài tập tự luyện

### Bài 1 — Euclidean và Mahalanobis

Hai đặc trưng nhiệt độ và áp suất có tương quan dương mạnh. Một điểm nằm lệch khỏi xu hướng tương quan nhưng không quá xa trung bình theo từng chiều.

1. Vì sao Euclidean có thể đánh giá thấp mức bất thường của điểm?
2. Mahalanobis sử dụng thông tin nào để đánh giá điểm?
3. Vùng có cùng khoảng cách Mahalanobis tạo thành hình gì trong hai chiều?

### Bài 2 — MCD

Một tập dữ liệu có 1.000 quan sát, phần lớn thuộc một chế độ bình thường và khoảng 8% là điểm ngoại lai xa.

1. MCD chọn tập con dựa trên tiêu chí nào?
2. Vì sao covariance từ tập con có thể bền vững hơn covariance mẫu?
3. Có thể khẳng định MCD luôn xử lý chính xác 50% ngoại lai không? Giải thích.

### Bài 3 — contamination và support_fraction

Một kỹ sư đặt contamination=0.20 vì nghĩ rằng khoảng 20% điểm sẽ bị gắn cờ, sau đó giảm support_fraction để tăng tính robust.

1. Hai tham số này điều khiển những phần nào của estimator?
2. contamination=0.20 có nghĩa mô hình đã học xác suất ngoại lai 20% không?
3. Làm thế nào để chọn ngưỡng đáng tin cậy hơn nếu có nhãn validation?

### Bài 4 — Giả định elip

Dữ liệu bình thường gồm hai cụm Gaussian tách biệt: máy chạy tải thấp và máy chạy tải cao.

1. Vì sao một EllipticEnvelope duy nhất có thể tạo cảnh báo sai?
2. Nêu hai cách xử lý cấu trúc nhiều chế độ.
3. Khi nào nên cân nhắc Gaussian Mixture Model?

### Bài 5 — Giới hạn số chiều

Một nhóm có 80 mẫu nhưng 120 đặc trưng cảm biến.

1. Vì sao covariance có thể không khả nghịch?
2. Điều đó ảnh hưởng thế nào đến Mahalanobis distance?
3. Nêu hai hướng xử lý trước khi dùng robust covariance.

### Đáp án tự đối chiếu

**Bài 1:** Euclidean không xét tương quan nên có thể xem điểm là gần trung tâm dù điểm lệch mạnh khỏi hướng biến thiên thông thường. Mahalanobis dùng nghịch đảo covariance để điều chỉnh theo phương sai và tương quan. Trong hai chiều, vùng có cùng khoảng cách tạo thành elip.

**Bài 2:** MCD tìm tập con kích thước h có determinant covariance nhỏ nhất. Tập con này có thể loại bớt các điểm cực đoan nên trung tâm và covariance ít bị kéo lệch. Mức breakdown tối đa xấp xỉ 50% chỉ đạt dưới các điều kiện và lựa chọn kích thước mẫu phù hợp; không phải bảo đảm cho mọi dữ liệu.

**Bài 3:** contamination chủ yếu đặt ngưỡng gắn cờ theo phân vị score; support_fraction điều khiển phần dữ liệu hỗ trợ ước lượng covariance robust. contamination không phải xác suất ngoại lai được học. Nếu có nhãn validation, thử nhiều ngưỡng và chọn theo precision, recall, PR-AUC hoặc chi phí nghiệp vụ, rồi giữ test độc lập.

**Bài 4:** Một ellipsoid có thể bao cả hai cụm và vùng trống giữa chúng, khiến điểm bình thường ở rìa hoặc điểm bất thường bị đánh giá sai. Có thể phân tầng theo chế độ đã biết và fit riêng, hoặc dùng mô hình nhiều thành phần. GMM đáng cân nhắc khi mỗi chế độ có thể được mô tả tương đối tốt bằng một Gaussian và cần xác suất thành viên.

**Bài 5:** Với p lớn hơn n, hạng của covariance mẫu tối đa là n-1 nên ma trận p x p không đủ hạng để nghịch đảo. Mahalanobis distance có thể không xác định hoặc rất không ổn định. Có thể giảm số đặc trưng, thu thập thêm mẫu, loại biến đa cộng tuyến hoặc giảm chiều có kiểm soát trước khi ước lượng.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Covariance** | Mô tả phương sai từng chiều và tương quan giữa các đặc trưng. |
| **Mahalanobis distance** | Khoảng cách điều chỉnh theo covariance, phản ánh vị trí tương đối so với ellipsoid. |
| **MCD** | Chọn tập con có covariance determinant nhỏ để ước lượng vị trí và covariance robust. |
| **MinCovDet** | Estimator scikit-learn cung cấp robust location, covariance và Mahalanobis distance. |
| **EllipticEnvelope** | Bộ phát hiện ngoại lai dựa trên robust covariance và ngưỡng điểm số. |
| **contamination** | Tỷ lệ ngoại lai giả định dùng để đặt ngưỡng gắn cờ. |
| **support_fraction** | Tỷ lệ mẫu hỗ trợ ước lượng MCD. |
| **assume_centered** | Giả định dữ liệu đã được định tâm quanh 0. |
| **Inlier** | Điểm phù hợp với cấu trúc dữ liệu nền theo mô hình. |
| **Outlier** | Điểm nằm xa vùng nền theo score và ngưỡng đã chọn. |
| **Unimodal elliptical** | Cấu trúc nền đơn đỉnh, gần ellipsoid; điều kiện quan trọng của robust covariance. |
| **Overlap / multimodality** | Nhiều chế độ hoặc cụm có thể khiến một ellipsoid chung không phù hợp. |
| **PR-AUC** | Metric hữu ích khi lớp bất thường hiếm và có nhãn tham chiếu. |
| **Drift** | Phân phối dữ liệu nền hoặc score thay đổi theo thời gian. |

**Kết luận:** Robust covariance ước lượng vị trí và ma trận hiệp phương sai ít bị ảnh hưởng bởi ngoại lai, sau đó dùng khoảng cách Mahalanobis để đánh giá mức lệch khỏi vùng dữ liệu nền. MCD và EllipticEnvelope phù hợp nhất khi phần lớn dữ liệu tạo thành một quần thể đơn đỉnh gần Gaussian/elip, số chiều thấp hơn đáng kể so với số mẫu và covariance có thể ước lượng ổn định. Cần phân biệt contamination với support_fraction, không xem anomaly score là xác suất, kiểm tra cấu trúc đa cụm và chọn ngưỡng theo validation cùng chi phí cảnh báo. Khi giả định elip không phù hợp, hãy phân tầng dữ liệu hoặc thử phương pháp phát hiện bất thường khác.
