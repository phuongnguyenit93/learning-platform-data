# Distribution shift, concept drift và giới hạn giả định dữ liệu độc lập

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao mô hình có thể giảm chất lượng khi dữ liệu triển khai khác dữ liệu huấn luyện.
2. Phân biệt covariate shift, label shift và concept shift bằng các phân phối xác suất.
3. Nhận biết concept drift đột ngột, từ từ, tăng dần và tái diễn.
4. Giải thích giả định IID và các dạng phụ thuộc theo thời gian, nhóm, không gian hoặc nguồn dữ liệu.
5. Thiết kế train/validation/test split phù hợp khi dữ liệu có thời gian, nhóm hoặc nhiều quan sát liên quan.
6. Phát hiện data leakage và đánh giá quá lạc quan do random split không phù hợp.
7. Theo dõi thay đổi feature, nhãn, calibration và hiệu suất theo phân khúc.
8. Phân biệt cảnh báo drift với bằng chứng mô hình đã suy giảm.
9. Lựa chọn reweighting, recalibration, retraining, domain adaptation hoặc abstention theo nguyên nhân.
10. Xây dựng quy trình giám sát có thể tái lập bằng Python.

Bài thuộc chương **Khả năng khái quát** của module **AI_MACHINE_LEARNING**. Một mô hình có thể đạt kết quả tốt trên tập test nhưng hoạt động kém khi đưa vào sử dụng nếu dữ liệu, người dùng hoặc quy trình tạo nhãn thay đổi. Để hiểu hiện tượng này, cần xem xét distribution shift, concept drift và giới hạn của giả định dữ liệu độc lập cùng phân phối (IID). Đây là nền tảng để thiết kế đánh giá thực tế và giám sát mô hình sau triển khai.

## 1. Khả năng khái quát và sự thay đổi phân phối

Trong học có giám sát, mô hình được huấn luyện trên các cặp:

\[
\mathcal D_{train}=\{(x_i,y_i)\}_{i=1}^{n}.
\]

Mục tiêu là học hàm dự đoán \(f(x)\) có lỗi thấp trên dữ liệu chưa thấy. Một giả định phổ biến là dữ liệu train và dữ liệu deployment được lấy từ cùng một phân phối:

\[
P_{train}(X,Y)=P_{deploy}(X,Y).
\]

Trong thực tế, phân phối có thể thay đổi:

\[
P_{train}(X,Y)\ne P_{deploy}(X,Y).
\]

Sự khác biệt này được gọi chung là distribution shift hoặc dataset shift. Khi quan hệ giữa đầu vào và nhãn thay đổi theo thời gian, ta thường gọi là concept drift.

Ví dụ:

- Mô hình phát hiện giao dịch gian lận được huấn luyện trước khi xuất hiện một kiểu gian lận mới.
- Mô hình dự đoán nhu cầu được huấn luyện trong mùa bình thường nhưng triển khai vào mùa cao điểm.
- Mô hình phân loại ảnh sản phẩm được huấn luyện trên ảnh studio nhưng nhận ảnh điện thoại trong kho.
- Mô hình tuyển dụng học từ dữ liệu lịch sử của một nhóm ứng viên nhưng triển khai cho thị trường lao động khác.

Một mô hình không nhất thiết mất khả năng khái quát chỉ vì một feature thay đổi. Cần xác định thay đổi nào đã xảy ra, nó ảnh hưởng đến dự đoán ra sao và có làm tăng lỗi trong mục tiêu triển khai hay không.

## 2. Ba phân phối cần phân biệt

Có thể phân rã phân phối chung:

\[
P(X,Y)=P(Y\mid X)P(X)
\]

hoặc:

\[
P(X,Y)=P(X\mid Y)P(Y).
\]

Các dạng shift thường được định nghĩa dựa trên thành phần nào thay đổi.

### Covariate shift

Covariate shift xảy ra khi phân phối đầu vào thay đổi nhưng quan hệ nhãn có điều kiện được giả định ổn định:

\[
P_{train}(X)\ne P_{deploy}(X),
\qquad
P_{train}(Y\mid X)=P_{deploy}(Y\mid X).
\]

Ví dụ: mô hình dự đoán thời gian giao hàng từ khoảng cách và loại đường. Sau triển khai, hệ thống nhận nhiều đơn ở khu vực ngoại thành hơn, khiến phân phối khoảng cách thay đổi. Nếu quan hệ thời gian giao hàng theo các feature vẫn giữ nguyên, đây có thể là covariate shift.

### Label shift (prior probability shift)

Label shift xảy ra khi phân phối nhãn thay đổi nhưng phân phối đầu vào có điều kiện theo nhãn được giả định ổn định:

\[
P_{train}(Y)\ne P_{deploy}(Y),
\qquad
P_{train}(X\mid Y)=P_{deploy}(X\mid Y).
\]

Ví dụ: tỷ lệ giao dịch gian lận tăng từ 1% lên 5%, trong khi đặc trưng của giao dịch gian lận và hợp lệ trong từng lớp vẫn gần như không đổi.

Label shift làm thay đổi prior của lớp. Một bộ phân loại có thể cần hiệu chỉnh xác suất hoặc ngưỡng quyết định để phản ánh prevalence mới.

### Concept shift

Concept shift xảy ra khi quan hệ giữa đầu vào và nhãn thay đổi:

\[
P_{train}(Y\mid X)\ne P_{deploy}(Y\mid X).
\]

Ví dụ: hành vi trước đây thường được xem là bình thường nhưng sau thay đổi chính sách lại được định nghĩa là vi phạm. Cùng một feature vector có thể cần nhãn khác do quy tắc nghiệp vụ hoặc ý nghĩa mục tiêu đã đổi.

Concept shift thường khó xử lý chỉ bằng reweighting phân phối feature. Mô hình cần dữ liệu có nhãn mới hoặc một cách cập nhật quan hệ dự đoán.

### Bảng so sánh

| Loại shift | Thành phần thay đổi | Giả định giữ nguyên | Ví dụ |
|---|---|---|---|
| Covariate shift | \(P(X)\) | \(P(Y\mid X)\) | Tỷ lệ khách hàng ở các khu vực thay đổi |
| Label shift | \(P(Y)\) | \(P(X\mid Y)\) | Tỷ lệ lớp gian lận tăng |
| Concept shift | \(P(Y\mid X)\) | Không giả định quan hệ này ổn định | Quy tắc gán nhãn hoặc hành vi thay đổi |

Các loại shift không nhất thiết loại trừ nhau. Một thay đổi thực tế có thể làm thay đổi cả \(P(X)\), \(P(Y)\) và \(P(Y\mid X)\).

## 3. Distribution shift và concept drift

Hai thuật ngữ có liên quan nhưng nhấn mạnh góc nhìn khác nhau:

- **Distribution shift** thường mô tả sự khác biệt giữa phân phối train và phân phối deployment hoặc giữa hai tập dữ liệu.
- **Concept drift** thường mô tả sự thay đổi theo thời gian của khái niệm cần dự đoán, thường thể hiện qua \(P(Y\mid X)\).

Trong một số tài liệu, concept drift được dùng theo nghĩa rộng hơn cho mọi thay đổi phân phối trong luồng dữ liệu. Khi báo cáo, nên nêu rõ định nghĩa đang sử dụng thay vì chỉ ghi tên hiện tượng.

Ví dụ, lượng khách hàng mới tăng theo mùa có thể làm \(P(X)\) thay đổi mà quan hệ \(P(Y\mid X)\) vẫn ổn định. Đây là covariate shift theo định nghĩa hẹp. Nếu quy tắc mua hàng thay đổi khiến cùng một hồ sơ khách hàng dẫn đến xác suất mua khác đi, đó là concept drift.

## 4. Các dạng concept drift theo thời gian

### Sudden drift

Thay đổi xảy ra tương đối đột ngột tại một thời điểm:

- Một chính sách mới có hiệu lực.
- Một loại gian lận mới xuất hiện.
- Hệ thống thanh toán chuyển sang quy trình khác.

### Gradual drift

Phân phối cũ và mới cùng tồn tại trong giai đoạn chuyển tiếp; tỷ lệ dữ liệu từ phân phối mới tăng dần.

Ví dụ: người dùng dần chuyển từ thiết bị cũ sang thiết bị mới trong vài tháng.

### Incremental drift

Khái niệm thay đổi liên tục qua nhiều bước nhỏ. Ví dụ sở thích nội dung của người dùng dịch chuyển từ từ theo thời gian.

### Recurring drift

Một số mẫu phân phối cũ quay lại theo chu kỳ:

- Nhu cầu tăng vào mùa lễ.
- Hành vi thay đổi theo ngày trong tuần.
- Hoạt động bán hàng lặp lại theo mùa.

Nếu không nhận diện recurring drift, hệ thống có thể liên tục xem mùa vụ quen thuộc là sự cố mới. Có thể cần mô hình hóa lịch, mùa vụ hoặc lưu trữ các mô hình/chế độ phù hợp.

## 5. Giả định IID là gì?

IID là viết tắt của Independent and Identically Distributed:

- **Independent:** các quan sát độc lập với nhau.
- **Identically distributed:** các quan sát được lấy từ cùng một phân phối xác suất.

Với các quan sát \(Z_1,\ldots,Z_n\), giả định IID có thể viết:

\[
P(Z_1,\ldots,Z_n)=\prod_{i=1}^{n}P(Z_i),
\]

và mọi \(Z_i\) có cùng phân phối.

Nhiều công cụ thống kê và quy trình học máy dựa trên giả định này hoặc các điều kiện gần tương tự. Khi dữ liệu phụ thuộc hoặc không cùng phân phối, ước lượng, kiểm định và đánh giá có thể không còn đáng tin theo cách thông thường.

### Independent không có nghĩa là identically distributed

Các quan sát có thể độc lập nhưng phân phối khác nhau, ví dụ mỗi tháng lấy mẫu từ một quần thể thay đổi. Ngược lại, các quan sát có thể cùng phân phối biên nhưng phụ thuộc nhau, như chuỗi thời gian dừng có tự tương quan.

Vì vậy, cần kiểm tra hai thành phần riêng:

1. Các quan sát có phụ thuộc không?
2. Phân phối có ổn định giữa các quan sát hoặc giai đoạn không?

## 6. Phụ thuộc theo thời gian

Trong chuỗi thời gian, quan sát gần nhau thường có tương quan:

\[
Cov(X_t,X_{t-k})\ne0.
\]

Ví dụ:

- Nhu cầu hôm nay liên quan đến nhu cầu hôm qua.
- Lượt truy cập theo giờ có chu kỳ ngày.
- Giá tài sản có biến động theo chế độ thị trường.

Nếu random split các hàng, train và test có thể chứa các điểm rất gần nhau trong thời gian. Kết quả đánh giá có thể quá lạc quan vì mô hình được kiểm tra trên dữ liệu gần như đã thấy.

### Autocorrelation

Autocorrelation đo quan hệ tuyến tính giữa chuỗi và các phiên bản trễ:

\[
\rho(k)=Corr(X_t,X_{t-k}).
\]

Autocorrelation lớn ở lag nhỏ cho thấy quan sát không độc lập theo thời gian. ACF hoặc PACF có thể giúp mô tả cấu trúc phụ thuộc, nhưng không thay thế việc hiểu quy trình tạo dữ liệu.

### Dữ liệu có trend và seasonality

Trend hoặc mùa vụ khiến phân phối ở các thời điểm khác nhau có thể khác nhau. Một chuỗi có thể có quan hệ ổn định sau khi loại trend/mùa vụ, nhưng bản thân các quan sát vẫn không IID.

## 7. Phụ thuộc theo nhóm và thực thể

Các quan sát có thể phụ thuộc vì cùng thuộc một nhóm:

- Nhiều giao dịch từ cùng một khách hàng.
- Nhiều ảnh từ cùng một bệnh nhân.
- Nhiều mẫu từ cùng một thiết bị hoặc nhà máy.
- Nhiều phiên truy cập từ cùng một tài khoản.

Nếu cùng một thực thể xuất hiện trong cả train và test, mô hình có thể học đặc điểm riêng của thực thể thay vì quan hệ có thể tổng quát sang thực thể mới.

Ví dụ: mô hình nhận diện bệnh từ ảnh y khoa có thể học đặc điểm máy chụp hoặc bệnh viện. Nếu ảnh của cùng bệnh nhân xuất hiện trong cả hai tập, metric test không phản ánh đúng khả năng tổng quát sang bệnh nhân mới.

### Group split

Nếu mục tiêu là dự đoán cho thực thể chưa từng thấy, cần chia theo group ID để mỗi group chỉ nằm trong một tập. Nếu mục tiêu là dự đoán lần tiếp theo của các khách hàng hiện có, cách chia theo thời gian có thể phù hợp hơn. Split phải phản ánh đúng câu hỏi triển khai.

## 8. Phụ thuộc theo không gian và nguồn

### Spatial dependence

Các điểm địa lý gần nhau thường có đặc điểm tương tự:

- Nhiệt độ ở các trạm gần nhau.
- Giá nhà trong cùng khu vực.
- Chất lượng không khí giữa các điểm đo gần nhau.

Random split có thể đặt các điểm gần nhau vào cả train và test, khiến metric cao hơn khả năng dự đoán ở vùng địa lý mới. Spatial block split hoặc leave-region-out có thể phù hợp hơn.

### Source/domain dependence

Ảnh, văn bản hoặc bản ghi có thể được tạo bởi cùng camera, bệnh viện, nhà cung cấp, website hoặc quy trình thu thập. Nếu cùng nguồn xuất hiện trong train và test, mô hình có thể tận dụng dấu hiệu nguồn.

Khi mục tiêu là triển khai sang nguồn mới, nên giữ một số nguồn hoàn toàn ngoài train.

## 9. Random split có thể đánh giá sai điều gì?

Random split thường giả định các hàng có thể hoán đổi và gần độc lập. Điều này không phù hợp khi:

- Dữ liệu có thứ tự thời gian và cần dự đoán tương lai.
- Có nhiều bản ghi từ cùng một entity.
- Có nhóm hoặc nguồn tạo dữ liệu chung.
- Các cửa sổ feature/target chồng lấp.
- Dữ liệu có cấu trúc không gian.

Random split có thể làm rò rỉ:

- Thông tin của cùng một người hoặc thiết bị.
- Quan sát tương lai vào train.
- Các đoạn thời gian chồng lấp giữa train và test.
- Dấu hiệu nguồn hoặc batch thu thập.

Không có một split đúng cho mọi bài toán. Câu hỏi quan trọng là: mô hình sẽ dự đoán cho thời điểm, nhóm, địa điểm hoặc nguồn nào chưa xuất hiện trong huấn luyện?

## 10. Chọn chiến lược chia dữ liệu

| Mục tiêu triển khai | Cách chia nên xem xét |
|---|---|
| Dự đoán dữ liệu tương lai | Temporal split hoặc rolling-origin validation |
| Dự đoán cho người dùng mới | Group split theo user |
| Dự đoán ở bệnh viện mới | Group/domain holdout theo bệnh viện |
| Dự đoán ở vùng địa lý mới | Spatial block hoặc leave-region-out |
| Dự đoán trong cùng quần thể IID hợp lý | Random split có stratification nếu cần |
| Nhiều chiều phụ thuộc cùng lúc | Kết hợp temporal, group hoặc domain holdout |

### Temporal split

Huấn luyện trên giai đoạn trước và đánh giá trên giai đoạn sau:

\[
\text{Train: }t\le T_1,\qquad
\text{Validation: }T_1<t\le T_2,\qquad
\text{Test: }t>T_2.
\]

Không shuffle trước khi chia nếu mục tiêu là dự báo tương lai.

### Group split

Giữ toàn bộ quan sát của một group ở cùng một partition. Dùng GroupShuffleSplit hoặc GroupKFold khi câu hỏi đánh giá là khả năng tổng quát sang group mới.

### Purging và embargo

Trong dữ liệu tài chính hoặc các bài toán tạo feature bằng cửa sổ thời gian, nhãn của một hàng có thể bao phủ một khoảng thời gian chồng lấp với hàng khác. Khi đó, chỉ chia theo timestamp chưa chắc đủ. Purging loại các mẫu train có khoảng thông tin/nhãn chồng lấp với validation/test; embargo tạo khoảng cách thời gian quanh ranh giới để giảm leakage.

## 11. Data leakage và target leakage

Data leakage xảy ra khi thông tin không thể có tại thời điểm dự đoán lọt vào quá trình huấn luyện hoặc đánh giá.

Ví dụ:

- Dùng trạng thái xử lý cuối cùng để dự đoán một quyết định trước đó.
- Tính mean/std trên toàn bộ dữ liệu trước khi chia train/test.
- Dùng feature tổng hợp từ tương lai.
- Dùng nhãn hoặc thông tin phát sinh sau sự kiện dự đoán.
- Dùng cùng người hoặc thiết bị trong train/test khi mục tiêu là tổng quát sang người/thiết bị mới.
- Dùng kết quả test để chọn threshold, feature hoặc checkpoint.

### Pipeline để tránh leakage

1. Chia train/validation/test theo đúng đơn vị triển khai.
2. Fit imputer, scaler, encoder và feature selection trên train.
3. Áp dụng các phép biến đổi đã fit lên validation/test.
4. Tune hyperparameter trên validation hoặc cross-validation phù hợp.
5. Khóa lựa chọn trước khi đánh giá test cuối.

Đối với cross-validation, preprocessing cần nằm trong Pipeline để mỗi fold chỉ fit biến đổi trên phần train của fold đó.

## 12. Phát hiện covariate shift

Khi chưa có nhãn mới, có thể theo dõi thay đổi phân phối feature.

### Thống kê mô tả

- Mean, median, standard deviation.
- Quantile và range.
- Tỷ lệ missing.
- Tỷ lệ giá trị ngoài miền dự kiến.
- Tần suất category mới hoặc category hiếm.

Thống kê tổng hợp dễ triển khai nhưng có thể bỏ qua thay đổi ở phần đuôi hoặc tương tác giữa các feature.

### Kolmogorov–Smirnov test

Với một feature liên tục, KS test so sánh hai phân phối thực nghiệm. Thống kê KS:

\[
D=\sup_x|F_{train}(x)-F_{current}(x)|.
\]

KS test có thể phát hiện khác biệt phân phối một chiều. Tuy nhiên, p-value phụ thuộc kích thước mẫu; với dữ liệu lớn, thay đổi rất nhỏ cũng có thể có ý nghĩa thống kê. Với dữ liệu phụ thuộc, p-value chuẩn của KS test có thể không hợp lệ.

### Population Stability Index (PSI)

PSI chia feature thành các bin và so sánh tỷ lệ mẫu giữa reference và current:

\[
PSI=\sum_{b=1}^{B}
(p_b-q_b)\ln\frac{p_b}{q_b}.
\]

Trong đó \(p_b\) là tỷ lệ ở bin \(b\) của reference, \(q_b\) là tỷ lệ ở current. Cần smoothing để tránh log của 0.

PSI nhạy với cách chọn bin và không có ngưỡng phổ quát áp dụng cho mọi ngành. Các mốc cảnh báo thường dùng chỉ là quy ước vận hành; cần hiệu chỉnh bằng dữ liệu và tác động thực tế.

### Multivariate two-sample test

Một classifier hai mẫu có thể được huấn luyện để phân biệt record thuộc reference hay current:

- Nếu AUC gần 0,5, classifier khó phân biệt hai tập bằng feature đã chọn.
- Nếu AUC cao hơn đáng kể, có dấu hiệu hai tập khác nhau.

Phải chia dữ liệu để đánh giá classifier này đúng cách. Nếu hai tập có phụ thuộc theo thời gian hoặc group, cần split theo đơn vị độc lập phù hợp. AUC cao cho thấy khác biệt phân phối, không chứng minh mô hình nhiệm vụ đã giảm hiệu suất.

## 13. Phát hiện label shift

Label shift liên quan đến thay đổi \(P(Y)\). Khi có nhãn mới, có thể theo dõi:

- Tỷ lệ từng lớp.
- Class prior theo thời gian.
- Confusion matrix trên tập được xác minh.
- Precision, recall và calibration theo lớp.

Nếu nhãn đến trễ, tỷ lệ lớp hiện tại có thể chưa biết ngay. Cần ghi rõ thời điểm nhãn được hoàn tất và tránh dùng nhãn chưa trưởng thành để kết luận.

Một số phương pháp ước lượng label shift dùng confusion matrix trên validation để suy ra prior mới. Chúng dựa trên giả định \(P(X\mid Y)\) ổn định và ma trận phân loại đủ thông tin. Nếu concept shift đồng thời xảy ra, ước lượng prior có thể sai.

## 14. Phát hiện concept drift bằng nhãn và lỗi

Để xác nhận \(P(Y\mid X)\) thay đổi, thường cần nhãn thật hoặc phản hồi có thể dùng làm proxy đáng tin.

Theo dõi:

- Loss và metric trên nhãn mới đã xác minh.
- Residual hoặc prediction error theo thời gian.
- Calibration và reliability theo cửa sổ.
- Confusion matrix theo lớp.
- Metric theo nhóm, nguồn và segment.

Ví dụ: accuracy tổng thể ổn định nhưng recall lớp lỗi nghiêm trọng giảm. Đây có thể là vấn đề quan trọng bị che bởi lớp phổ biến.

### Delayed labels

Trong nhiều hệ thống, nhãn chỉ có sau vài giờ, vài ngày hoặc sau khi chuyên gia xác minh. Khi đó:

1. Ghi lại prediction, feature snapshot và thời điểm dự đoán.
2. Khi nhãn trưởng thành, nối nhãn về đúng prediction ban đầu.
3. Tính metric theo prediction time hoặc cohort.
4. Không đánh giá prediction gần đây khi nhãn chưa đủ thời gian xuất hiện.

Nếu bỏ qua label delay, metric theo thời gian có thể bị lệch do chỉ các trường hợp dễ hoặc nhanh có nhãn được đưa vào đánh giá.

## 15. Drift detector và cảnh báo

Một số phương pháp trực tuyến theo dõi thay đổi lỗi hoặc thống kê:

- **DDM (Drift Detection Method):** theo dõi tỷ lệ lỗi và độ biến động của nó.
- **EDDM:** tập trung vào khoảng cách giữa các lỗi.
- **ADWIN:** dùng cửa sổ thích nghi để phát hiện thay đổi thống kê.
- **Page-Hinkley:** phát hiện thay đổi trung bình của một đại lượng theo thời gian.

Các detector cần được cấu hình theo:

- Tần suất dữ liệu.
- Tỷ lệ cảnh báo giả chấp nhận được.
- Mức thay đổi cần phát hiện.
- Label delay và missing feedback.
- Mức phụ thuộc giữa các quan sát.

Một cảnh báo detector không tự động có nghĩa phải retrain. Cần xác minh chất lượng nhãn, data pipeline, sự kiện vận hành và tác động lên metric mục tiêu.

## 16. Drift không đồng nghĩa model degradation

Có ba trường hợp cần phân biệt:

1. **Feature drift nhưng performance ổn định:** feature distribution thay đổi, nhưng mô hình vẫn dự đoán tốt trong mục tiêu hiện tại.
2. **Performance giảm mà feature drift khó thấy:** concept thay đổi trong tương tác giữa feature hoặc nhãn, dù từng feature riêng lẻ gần như ổn định.
3. **Cảnh báo giả:** thay đổi do sampling noise, mùa vụ quen thuộc, thay đổi logging hoặc lỗi đo lường.

Vì vậy, giám sát nên có hai lớp:

- Unlabeled monitoring: theo dõi feature, missing, schema và nguồn.
- Labeled monitoring: theo dõi loss, metric, calibration và lỗi theo phân khúc khi nhãn có sẵn.

## 17. Covariate shift và importance weighting

Nếu covariate shift xảy ra và \(P(Y\mid X)\) ổn định, risk trên deployment có thể viết:

\[
R_{deploy}(f)=
\mathbb E_{(X,Y)\sim P_{deploy}}
[\ell(f(X),Y)].
\]

Theo giả định support phù hợp, có thể viết lại bằng dữ liệu train:

\[
R_{deploy}(f)=
\mathbb E_{P_{train}}
\left[
w(X)\ell(f(X),Y)
\right],
\]

với importance weight:

\[
\boxed{
w(x)=\frac{p_{deploy}(x)}{p_{train}(x)}.
}
\]

### Điều kiện cần

- \(P(Y\mid X)\) phải ổn định.
- Mọi vùng có xác suất trong deployment cần có support trong train (overlap/positivity).
- Density ratio cần được ước lượng đủ tốt.

Nếu deployment có vùng feature chưa từng xuất hiện trong train, weight không thể tạo thông tin nhãn cho vùng đó.

### Rủi ro

- Weight rất lớn làm variance của estimator tăng.
- Density ratio ước lượng sai làm risk estimate lệch.
- Concept shift khiến giả định quan trọng không còn đúng.
- Cần clipping hoặc regularization cho weights nhưng clipping cũng tạo bias.

Importance weighting không phải biện pháp mặc định cho mọi loại shift. Cần xác định loại shift trước.

## 18. Các cách thích nghi khi phân phối thay đổi

### Reweighting

Thay đổi trọng số mẫu để phản ánh phân phối mục tiêu, phù hợp khi giả định covariate shift hoặc label shift có căn cứ.

### Recalibration

Điều chỉnh xác suất dự đoán hoặc decision threshold khi ranking còn hữu ích nhưng prior hoặc calibration thay đổi. Cần tập calibration mới có nhãn đáng tin.

### Retraining

Huấn luyện lại bằng dữ liệu gần đây khi có đủ nhãn mới và quy trình tạo dữ liệu đã ổn định. Cần giữ dữ liệu lịch sử đại diện nếu recurring drift có thể xảy ra.

### Fine-tuning hoặc domain adaptation

Điều chỉnh biểu diễn hoặc mô hình từ domain nguồn sang domain đích. Cần đánh giá riêng trên domain đích và kiểm soát catastrophic forgetting nếu vẫn cần domain cũ.

### Robust optimization

Tối ưu để giảm rủi ro trên nhiều môi trường hoặc phân phối nhóm thay vì chỉ tối ưu trung bình trên train. Có thể dùng group-wise objectives hoặc worst-group validation.

### Abstention và human review

Khi dữ liệu nằm ngoài miền tin cậy hoặc confidence thấp, hệ thống có thể từ chối tự động quyết định, chuyển cho người kiểm tra hoặc dùng quy trình an toàn dự phòng.

Không nên tự động retrain ngay sau mọi cảnh báo drift. Trước tiên cần xác minh dữ liệu, nhãn, nguyên nhân và lợi ích dự kiến của thay đổi.

## 19. Monitoring trong production

Một hệ thống monitoring cần theo dõi nhiều lớp:

| Lớp giám sát | Ví dụ chỉ số | Câu hỏi |
|---|---|---|
| Data quality | Missing, schema, range, duplicate | Dữ liệu đầu vào có hợp lệ không? |
| Feature drift | PSI, KS, quantile shift | Phân phối feature có thay đổi không? |
| Prediction drift | Class distribution, score distribution | Đầu ra mô hình có thay đổi không? |
| Label drift | Class prior trên nhãn trưởng thành | Tỷ lệ lớp có thay đổi không? |
| Performance | Loss, precision, recall, F1, MAE | Chất lượng thực tế có giảm không? |
| Calibration | Brier, reliability, ECE | Xác suất còn đáng tin không? |
| Segment | Metric theo group/domain | Nhóm nào bị ảnh hưởng? |
| Operations | Latency, error rate, timeout | Hệ thống có vận hành đúng không? |

### Reference window và current window

Reference window nên đại diện cho dữ liệu dùng để xác nhận mô hình hoặc giai đoạn vận hành ổn định. Current window là khoảng thời gian mới nhất.

Cần ghi:

- Thời gian bắt đầu/kết thúc của mỗi window.
- Kích thước mẫu.
- Cách xử lý missing và outlier.
- Mức độ chồng lấp giữa các window.
- Seasonality hoặc lịch hoạt động.

So sánh một tuần hiện tại với một tuần lịch sử khác mùa có thể tạo cảnh báo không có ý nghĩa. Có thể so sánh cùng ngày trong tuần/mùa hoặc dùng mô hình hóa seasonality trước khi phát hiện drift.

## 20. Thiết kế ngưỡng cảnh báo và phản ứng

Không có một ngưỡng PSI, KS hoặc AUC phù hợp cho mọi hệ thống. Nên thiết kế ngưỡng dựa trên:

1. Mức dao động bình thường của metric trong lịch sử.
2. Kích thước cửa sổ và tần suất kiểm tra.
3. Chi phí false alarm và missed detection.
4. Tác động của thay đổi lên metric nghiệp vụ.
5. Khả năng có nhãn xác minh.

Một quy trình phản ứng:

- **Warning:** drift score vượt ngưỡng thống kê; kiểm tra data quality và nguồn.
- **Investigation:** phân tích feature, prediction và segment; chờ hoặc lấy nhãn audit.
- **Confirmed degradation:** metric trên nhãn trưởng thành giảm có ý nghĩa thực tế.
- **Mitigation:** rollback, recalibrate, route to human review hoặc áp dụng fallback.
- **Recovery:** retrain/validate mô hình mới, canary và theo dõi sau triển khai.

Ghi lại quyết định, bằng chứng, phiên bản mô hình và thời điểm thay đổi để có thể kiểm toán.

## 21. Ví dụ Python: so sánh hai phân phối bằng KS và PSI

Ví dụ sau minh họa hai phép đo cho một feature số. Dữ liệu reference và current trong ví dụ được giả định là hai mẫu độc lập; nếu dữ liệu có phụ thuộc theo thời gian hoặc group, p-value KS thông thường không còn được diễn giải như trường hợp IID.

~~~python
import numpy as np
from scipy.stats import ks_2samp

def population_stability_index(reference, current, n_bins=10, eps=1e-6):
    reference = np.asarray(reference, dtype=float)
    current = np.asarray(current, dtype=float)
    reference = reference[np.isfinite(reference)]
    current = current[np.isfinite(current)]

    if len(reference) == 0 or len(current) == 0:
        raise ValueError("Both windows need finite observations.")
    if n_bins < 2:
        raise ValueError("n_bins must be at least 2.")

    # Bin edges are determined from the reference window only.
    edges = np.unique(
        np.quantile(reference, np.linspace(0, 1, n_bins + 1))
    )
    if len(edges) < 3:
        raise ValueError("Reference feature has too few unique values.")

    edges[0] = -np.inf
    edges[-1] = np.inf

    ref_counts, _ = np.histogram(reference, bins=edges)
    cur_counts, _ = np.histogram(current, bins=edges)

    ref_share = ref_counts / ref_counts.sum()
    cur_share = cur_counts / cur_counts.sum()

    ref_share = np.clip(ref_share, eps, None)
    cur_share = np.clip(cur_share, eps, None)

    return float(np.sum(
        (cur_share - ref_share) * np.log(cur_share / ref_share)
    ))


rng = np.random.default_rng(42)
reference = rng.normal(loc=0.0, scale=1.0, size=5000)
current = rng.normal(loc=0.35, scale=1.2, size=3000)

ks_result = ks_2samp(reference, current)
psi_value = population_stability_index(reference, current)

print("KS statistic:", ks_result.statistic)
print("KS p-value:", ks_result.pvalue)
print("PSI:", psi_value)
~~~

Diễn giải:

- KS statistic đo khoảng cách lớn nhất giữa hai empirical CDF.
- KS p-value phụ thuộc giả định lấy mẫu và kích thước mẫu; không dùng riêng p-value để quyết định mức độ quan trọng nghiệp vụ.
- PSI phụ thuộc số bin, cách đặt bin và smoothing.
- Cả hai chỉ báo khác biệt feature, không chứng minh model performance đã giảm.

## 22. Ví dụ Python: group split và temporal split

Ví dụ minh họa hai câu hỏi đánh giá khác nhau: tổng quát sang group mới và dự đoán giai đoạn tương lai.

~~~python
import numpy as np
from sklearn.model_selection import GroupShuffleSplit, TimeSeriesSplit

# X, y là dữ liệu đã sắp theo thứ tự thời gian nếu dùng temporal split.
# groups chứa entity_id tương ứng với từng hàng.

group_splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.2,
    random_state=42,
)
train_idx, test_idx = next(
    group_splitter.split(X, y, groups=groups)
)

train_groups = set(np.asarray(groups)[train_idx])
test_groups = set(np.asarray(groups)[test_idx])
assert train_groups.isdisjoint(test_groups)

# Dành cho dữ liệu có thứ tự thời gian và mục tiêu là dự đoán tương lai.
time_splitter = TimeSeriesSplit(
    n_splits=5,
    gap=0,
)
for fold, (train_idx, valid_idx) in enumerate(
    time_splitter.split(X)
):
    assert train_idx.max() < valid_idx.min()
    print(
        fold,
        "train_end=", train_idx.max(),
        "valid_start=", valid_idx.min(),
    )
~~~

Group split không bảo đảm train đứng trước test theo thời gian. TimeSeriesSplit không tự động bảo đảm các group được giữ tách biệt. Nếu dữ liệu vừa có group vừa có thời gian, cần thiết kế split kết hợp theo đúng use case, chẳng hạn giữ group mới và chỉ dùng dữ liệu trước cutoff.

## 23. Ví dụ Python: theo dõi metric theo cửa sổ khi nhãn đến trễ

Ví dụ giả định bảng đã có prediction time, label time, nhãn thật và prediction. Chỉ đưa vào đánh giá các bản ghi đã đủ thời gian để nhãn trưởng thành.

~~~python
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

# predictions có các cột:
# prediction_time, label_time, y_true, y_pred
predictions["prediction_time"] = pd.to_datetime(
    predictions["prediction_time"], utc=True
)
predictions["label_time"] = pd.to_datetime(
    predictions["label_time"], utc=True
)

as_of = pd.Timestamp.now(tz="UTC")
label_maturity_delay = pd.Timedelta(days=7)

mature = predictions.loc[
    predictions["label_time"].notna()
    & (predictions["label_time"] <= as_of - label_maturity_delay)
].copy()

mature["prediction_week"] = (
    mature["prediction_time"].dt.to_period("W").astype(str)
)

rows = []
for week, frame in mature.groupby("prediction_week"):
    rows.append({
        "prediction_week": week,
        "n": len(frame),
        "accuracy": accuracy_score(frame["y_true"], frame["y_pred"]),
        "macro_f1": f1_score(
            frame["y_true"],
            frame["y_pred"],
            average="macro",
            zero_division=0,
        ),
    })

weekly_metrics = pd.DataFrame(rows)
print(weekly_metrics)
~~~

Đây là mẫu minh họa. Trong hệ thống thật, maturity delay cần được ước lượng theo quy trình gán nhãn; nhãn có thể đến muộn không đồng đều giữa các lớp. Cần theo dõi số lượng và cơ cấu mẫu đã trưởng thành ở từng cửa sổ để tránh so sánh metric trên các cohort khác nhau.

## 24. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Đồng nhất mọi distribution shift với concept drift | Không phân biệt thay đổi \(P(X)\), \(P(Y)\) và \(P(Y\mid X)\) | Xác định thành phần phân phối thay đổi |
| Kết luận model degradation chỉ từ PSI | Feature drift không chứng minh lỗi tăng | Xác nhận bằng nhãn và metric |
| Giả định random split luôn hợp lệ | Có thể rò rỉ thời gian, group hoặc nguồn | Chọn split theo câu hỏi triển khai |
| Xem dữ liệu thời gian là IID | Bỏ qua autocorrelation và seasonality | Temporal validation và phân tích phụ thuộc |
| Cùng entity xuất hiện ở train/test | Metric có thể phản ánh nhận diện entity | Group split khi cần generalize sang entity mới |
| Fit scaler trên toàn bộ dữ liệu | Leakage thống kê | Fit preprocessing trên train/fold |
| Dùng p-value mà bỏ qua sample size | Mẫu lớn làm thay đổi nhỏ cũng có ý nghĩa thống kê | Báo effect size và tác động nghiệp vụ |
| Dùng PSI với bin tùy tiện | Kết quả phụ thuộc cách chia bin | Cố định reference bins và theo dõi sensitivity |
| Bỏ qua label delay | Metric gần hiện tại bị thiên lệch | Đánh giá cohort đã trưởng thành |
| Retrain ngay sau cảnh báo drift | Có thể học từ dữ liệu lỗi hoặc shift tạm thời | Điều tra nguồn và xác nhận degradation |
| Chỉ báo metric tổng | Nhóm hiếm có thể suy giảm mà không thấy | Theo dõi theo class, group và domain |
| Dùng importance weighting khi concept đổi | Giả định \(P(Y\mid X)\) ổn định bị vi phạm | Thu thập nhãn mới và đánh giá adaptation |
| Dùng test để chọn ngưỡng drift | Test không còn độc lập | Chọn threshold trên validation/historical windows |
| Bỏ qua recurring drift | Mùa vụ bị xem là lỗi mới liên tục | Mô hình hóa lịch và so sánh cùng mùa |

## 25. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Phân loại shift

Một mô hình dự đoán khả năng mua hàng. Sau khi mở rộng thị trường, tỷ lệ khách hàng ở thành thị giảm, nhưng quan hệ giữa feature và quyết định mua trong từng nhóm vẫn được giả định ổn định.

1. Loại shift nào có thể phù hợp nhất?
2. Thành phần phân phối nào thay đổi?
3. Có thể dùng cách nào để điều chỉnh risk estimate nếu các giả định cần thiết được thỏa?

### Bài 2 — Label shift

Tỷ lệ lớp dương tăng từ 2% lên 8%, còn phân phối feature trong từng lớp được giả định ổn định.

1. Đây là loại shift nào?
2. Vì sao precision có thể thay đổi dù TPR/FPR giữ nguyên?
3. Cần kiểm tra điều kiện nào trước khi hiệu chỉnh prior?

### Bài 3 — Concept drift

Một quy định mới làm thay đổi cách chuyên gia gán nhãn hồ sơ. Với cùng feature vector, nhãn sau ngày hiệu lực có thể khác nhãn trước đó.

1. Phân phối có điều kiện nào thay đổi?
2. Vì sao chỉ reweighting feature có thể không đủ?
3. Cần thu thập loại dữ liệu nào để cập nhật mô hình?

### Bài 4 — Giới hạn IID

Một tập dữ liệu gồm 20.000 giao dịch từ 500 khách hàng. Random split theo hàng đặt giao dịch của cùng khách hàng vào cả train và test.

1. Quan sát nào có thể phụ thuộc?
2. Khi nào nên dùng group split?
3. Nếu sản phẩm dự đoán giao dịch tiếp theo của khách hàng hiện tại, split nào có thể phù hợp hơn?

### Bài 5 — Drift detector

PSI của một feature tăng mạnh trong tuần này nhưng recall trên nhãn đã trưởng thành vẫn ổn định.

Bạn nên kết luận điều gì? Nêu ba bước kiểm tra tiếp theo.

### Bài 6 — Temporal leakage

Một mô hình dự báo nhu cầu ngày mai dùng feature rolling mean 7 ngày, nhưng rolling window được tính sau khi đã ghép toàn bộ dữ liệu rồi mới random split.

Vấn đề là gì? Mô tả cách tạo feature và split phù hợp.

### Gợi ý tự đối chiếu

1. Có thể là covariate shift nếu \(P(X)\) thay đổi và \(P(Y\mid X)\) ổn định. Có thể dùng importance weighting \(p_{deploy}(x)/p_{train}(x)\) nếu overlap và các giả định được thỏa.
2. Đây là label shift. Precision phụ thuộc prevalence của lớp dương; khi prior tăng, precision có thể tăng dù TPR/FPR không đổi. Cần kiểm tra \(P(X\mid Y)\) có ổn định và confusion matrix/ước lượng prior có đủ tin cậy không.
3. \(P(Y\mid X)\) thay đổi. Reweighting \(P(X)\) không sửa được định nghĩa quan hệ nhãn mới. Cần nhãn đã xác minh theo quy định mới và ghi rõ thời điểm hiệu lực.
4. Giao dịch của cùng khách hàng có thể phụ thuộc và chia sẻ đặc trưng. Dùng group split nếu mục tiêu là khách hàng mới. Nếu mục tiêu là giao dịch tương lai của khách hàng hiện có, dùng temporal split theo prediction time và bảo đảm chỉ dùng lịch sử có trước mỗi dự đoán.
5. Chỉ kết luận feature distribution có thay đổi theo thước đo PSI. Kiểm tra schema/source, seasonality và các feature liên quan; xem PSI theo segment; chờ nhãn đủ trưởng thành và tiếp tục theo dõi recall/calibration.
6. Rolling mean có thể bao gồm quan sát tương lai so với một số hàng, gây leakage. Tạo rolling feature bằng dữ liệu quá khứ với shift phù hợp tại mỗi prediction origin; sau đó chia temporal train/validation/test và fit mọi preprocessing trong từng train fold.

## 26. Checklist đánh giá và giám sát distribution shift

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Target use case | Mô hình dự đoán cho thời điểm, group, domain nào? |
| Distribution | \(P(X)\), \(P(Y)\) hay \(P(Y\mid X)\) có thể thay đổi? |
| Drift type | Sudden, gradual, incremental hay recurring? |
| IID | Có phụ thuộc theo thời gian, entity, không gian hoặc nguồn không? |
| Split | Train/test split có phản ánh tình huống triển khai không? |
| Leakage | Feature, preprocessing và nhãn có dùng thông tin tương lai không? |
| Feature monitoring | Có theo dõi missing, range, quantile và distribution không? |
| Prediction monitoring | Có theo dõi score và class distribution không? |
| Label monitoring | Có tính label delay và cohort maturity không? |
| Performance | Có theo dõi metric theo class, group và thời gian không? |
| Calibration | Xác suất dự đoán có còn đáng tin không? |
| Drift detector | Ngưỡng cảnh báo có được hiệu chỉnh theo false alarm không? |
| Adaptation | Reweight, recalibrate hay retrain có đúng giả định shift không? |
| Safety | Có abstention, human review hoặc fallback khi OOD không? |
| Audit trail | Có lưu model version, data window, threshold và quyết định phản ứng không? |

**Ghi nhớ:** Distribution shift mô tả thay đổi phân phối giữa train và deployment; covariate shift, label shift và concept shift khác nhau ở thành phần xác suất thay đổi. Concept drift thường nhấn mạnh thay đổi quan hệ nhãn theo thời gian. Giả định IID có thể thất bại khi dữ liệu phụ thuộc theo thời gian, group, không gian hoặc nguồn. Chọn split theo đúng câu hỏi triển khai, theo dõi cả dữ liệu lẫn hiệu suất có nhãn, và chỉ chọn biện pháp thích nghi sau khi xác định nguyên nhân cùng các giả định liên quan.
