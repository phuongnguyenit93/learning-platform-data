# Phân cụm khách hàng và kiểm tra tính ổn định, khả năng diễn giải

Trong chương **Dự án thực hành** của học phần **AI_MACHINE_LEARNING**, phân cụm khách hàng là một bài toán học không giám sát: dữ liệu thường không có nhãn segment đúng/sai từ trước, nên nhóm dự án phải tự xác định mục tiêu nghiệp vụ, tạo đặc trưng phù hợp, chọn thuật toán và đánh giá xem các nhóm tìm được có đủ ổn định, dễ hiểu và có ích hay không.

Một kết quả clustering có thể có silhouette score khá cao nhưng vẫn không dùng được nếu các cụm thay đổi mạnh khi đổi mẫu hoặc random seed, nếu các nhóm chỉ phản ánh một biến có thang đo lớn, hoặc nếu không thể mô tả rõ khác biệt giữa chúng. Vì vậy, dự án này xem **chất lượng phân cụm, tính ổn định và khả năng diễn giải** là ba yêu cầu phải được đánh giá cùng nhau.

Bài học dùng tình huống giả định một doanh nghiệp bán lẻ muốn hiểu hành vi mua hàng để thiết kế chăm sóc phù hợp. Các feature có thể gồm độ gần lần mua cuối, số đơn, tổng chi tiêu, giá trị đơn trung bình, tỷ lệ dùng giảm giá, số lần trả hàng, thời gian gắn bó và tương tác hỗ trợ. Mục tiêu là tìm nhóm hành vi có thể mô tả bằng dữ liệu, không gán nhãn khách hàng trước khi phân tích.

Sau bài học, bạn có thể:

1. Chuyển yêu cầu phân khúc khách hàng thành bài toán clustering có tiêu chí thành công.
2. Xây dựng feature theo cửa sổ thời gian và tránh leakage.
3. Làm sạch, biến đổi, scale dữ liệu và xử lý feature tương quan.
4. Huấn luyện K-Means và so sánh một số phương pháp phân cụm khác.
5. Đánh giá clustering bằng nhiều metric nội bộ và kiểm tra ý nghĩa nghiệp vụ.
6. Đo stability khi thay random seed, mẫu dữ liệu và giai đoạn thời gian.
7. Diễn giải cluster bằng profile, centroid, representative records và đặc trưng phân biệt.
8. Nhận biết giới hạn của cluster label, khoảng cách và feature importance trong học không giám sát.
9. Xây dựng pipeline có thể tái lập và trình bày kết quả dự án.
10. Đề xuất cách theo dõi và cập nhật phân khúc khi hành vi khách hàng thay đổi.

## 1. Xác định bài toán và tiêu chí thành công

### 1.1. Bắt đầu từ quyết định nghiệp vụ

Yêu cầu "chia khách hàng thành các nhóm" còn quá rộng. Trước khi chọn thuật toán, hãy hỏi kết quả sẽ được dùng để làm gì:

- Hiểu cấu trúc khách hàng hiện tại?
- Thiết kế nội dung chăm sóc khác nhau?
- Tìm nhóm khách hàng có giá trị cao hoặc nguy cơ rời bỏ?
- Phát hiện nhóm hành vi mới để nghiên cứu?
- Phân bổ nguồn lực chăm sóc hoặc khảo sát?

Mục tiêu khác nhau dẫn đến feature, thời điểm dữ liệu và tiêu chí đánh giá khác nhau. Nếu doanh nghiệp muốn thiết kế chương trình giữ chân khách hàng, recency, frequency và monetary value có thể hữu ích. Nếu muốn cải thiện trải nghiệm sau mua, tỷ lệ trả hàng, khiếu nại và thời gian giao hàng có thể quan trọng hơn.

### 1.2. Câu hỏi dự án

Một đề bài có thể được viết như sau:

> Dùng dữ liệu hành vi mua hàng trong 180 ngày trước ngày chốt để tìm một số nhóm khách hàng có hành vi tương đối đồng nhất bên trong nhóm và khác biệt giữa các nhóm. Kiểm tra kết quả có ổn định khi thay mẫu và random seed hay không; mô tả mỗi nhóm bằng các feature dễ hiểu; đề xuất cách sử dụng và theo dõi các nhóm.

Đề bài này nêu rõ:
- Đối tượng: khách hàng có đủ dữ liệu trong kỳ quan sát.
- Cửa sổ: 180 ngày trước ngày chốt.
- Đầu ra: cluster assignment và profile.
- Chất lượng: compactness/separation, stability và interpretability.
- Ứng dụng: gợi ý sử dụng để nhóm nghiệp vụ đánh giá.

### 1.3. Tiêu chí thành công

Không nên dùng duy nhất một con số để quyết định mô hình. Một bộ tiêu chí có thể gồm:

| Nhóm tiêu chí | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| Chất lượng hình học | Các điểm trong cụm có gần nhau và cụm có phân tách không? | Silhouette, Davies–Bouldin, Calinski–Harabasz |
| Stability | Cụm có giữ cấu trúc khi thay seed/mẫu/thời gian không? | ARI/NMI giữa các lần chạy, profile drift |
| Interpretability | Có giải thích được khác biệt của cụm không? | Profile, centroid, representative customers |
| Actionability | Có hành động phù hợp cho mỗi nhóm không? | Review của nghiệp vụ, pilot |
| Reliability | Kết quả có tái lập được và không rò rỉ dữ liệu tương lai không? | Pipeline, snapshot, version, test |

### 1.4. Không biến cluster thành sự thật tuyệt đối

Clustering tìm cấu trúc theo feature, khoảng cách và thuật toán đã chọn. Cùng một tập khách hàng có thể được chia theo nhiều cách hợp lý. Cluster là một góc nhìn phân tích để hỗ trợ quyết định, không phải nhãn bản chất cố định của con người.

## 2. Xác định dữ liệu, đơn vị phân tích và thời điểm

### 2.1. Đơn vị phân tích

Trong bài này, mỗi dòng là một khách hàng tại một thời điểm chốt. Không để mỗi dòng đại diện một giao dịch nếu mục tiêu là phân nhóm khách hàng; nếu không, một khách mua nhiều lần sẽ xuất hiện nhiều lần và có trọng số lớn hơn.

Bảng feature nên có một khóa khách hàng để join và audit, nhưng khóa đó thường không được đưa trực tiếp vào khoảng cách clustering.

### 2.2. Cửa sổ quan sát và point-in-time correctness

Chọn một snapshot_date và chỉ dùng dữ liệu đã xảy ra trước ngày đó. Ví dụ, với snapshot ngày 1/7:

- Recency: số ngày từ 1/7 đến giao dịch gần nhất trước 1/7.
- Frequency: số đơn từ 1/1 đến 30/6.
- Monetary: tổng chi tiêu trong cùng kỳ.
- Returns: số lần trả hàng có thời điểm ghi nhận trong kỳ.
- Tenure: thời gian từ ngày đăng ký đến 1/7.

Không dùng tổng chi tiêu cả năm nếu snapshot là giữa năm. Không dùng trạng thái churn hoặc doanh thu tương lai làm feature để phân cụm tại snapshot.

### 2.3. Chọn cohort

Cần quy định:
- Khách hàng mới chưa có đủ lịch sử có được phân cụm không?
- Khách không có giao dịch trong kỳ có thuộc tập phân tích không?
- Tài khoản doanh nghiệp và cá nhân có được trộn không?
- Khách hàng bị khóa hoặc dữ liệu lỗi được xử lý thế nào?
- Một khách có nhiều tài khoản được hợp nhất theo quy tắc nào?

Nếu cohort có nhiều loại hành vi rất khác nhau, có thể cần phân tích riêng hoặc đưa loại khách hàng vào feature theo cách có căn cứ.

### 2.4. Feature table

Một bảng đầu vào minh họa:

| Feature | Định nghĩa | Đơn vị | Gợi ý xử lý |
| --- | --- | --- | --- |
| recency_days | Số ngày từ lần mua gần nhất | ngày | Log/kiểm tra outlier |
| orders_180d | Số đơn trong 180 ngày | đơn | Log1p |
| spend_180d | Tổng chi tiêu trong kỳ | tiền | Log1p, kiểm tra currency |
| avg_order_value | Chi tiêu chia số đơn hợp lệ | tiền/đơn | Xử lý khi số đơn bằng 0 |
| discount_rate | Tỷ lệ đơn dùng giảm giá | 0–1 | Giữ trong miền |
| returns_180d | Số lần trả hàng | lần | Log1p |
| tenure_months | Thời gian gắn bó | tháng | Kiểm tra giá trị âm |
| support_contacts_180d | Số lượt liên hệ hỗ trợ | lượt | Log1p |

Tên và công thức feature phải được định nghĩa trong data dictionary, không chỉ dựa vào tên cột.

## 3. Thiết kế feature cho phân cụm khách hàng

### 3.1. Recency, frequency và monetary

RFM là một điểm khởi đầu dễ giải thích:

- Recency thấp thường biểu thị khách mới mua gần đây.
- Frequency cao biểu thị mua lặp lại thường xuyên.
- Monetary cao biểu thị chi tiêu lớn trong cửa sổ.

RFM không phải mô hình clustering. Đây là cách thiết kế một số feature có ý nghĩa nghiệp vụ; có thể mở rộng với tenure, discount, returns, channel hoặc service interactions.

### 3.2. Tránh feature trùng lặp ý nghĩa

spend_180d, orders_180d và avg_order_value có quan hệ toán học. Nếu đưa cả ba vào K-Means, một khía cạnh chi tiêu có thể được tính nhiều lần trong khoảng cách. Hãy xem correlation, định nghĩa business và mục tiêu trước khi giữ feature.

Tương tự, số đơn và số ngày mua có thể cùng phản ánh mức hoạt động. Tương quan cao không tự động buộc phải bỏ một feature, nhưng cần hiểu tác động lên metric khoảng cách.

### 3.3. Tạo feature có thể diễn giải

Feature tốt có định nghĩa rõ, đơn vị rõ và gắn với hành vi. Ví dụ:
- Tỷ lệ trả hàng = số đơn có trả hàng / số đơn đủ điều kiện.
- Tỷ lệ dùng giảm giá = số đơn có giảm giá / tổng số đơn.
- Giá trị đơn trung bình = tổng chi tiêu / số đơn hợp lệ.

Với mẫu số bằng 0, không tự thay bằng 0 nếu 0 mang nghĩa khác missing. Có thể để missing để imputer xử lý và giữ thêm cờ no_orders_in_window.

### 3.4. Outlier và phân phối lệch

Chi tiêu và số đơn thường lệch phải. Một số khách rất lớn có thể kéo centroid và làm nhóm còn lại bị dồn lại. Có thể:
- Log1p với feature không âm.
- Winsorize/clip theo ngưỡng được giải thích.
- Dùng RobustScaler.
- So sánh kết quả có và không có outlier treatment.

Không xóa outlier chỉ vì nó làm silhouette giảm; đó có thể là nhóm khách hàng có giá trị hoặc rủi ro đặc biệt cần được hiểu.

### 3.5. Tránh leakage và target leakage

Không đưa vào feature:
- Churn trong tương lai.
- Doanh thu sau snapshot.
- Nhãn chiến dịch được tạo sau khi đã biết cluster.
- Quyết định chăm sóc dựa trên kết quả phân cụm.
- Biến tổng hợp có sử dụng giao dịch ngoài cửa sổ.

Nếu sau này dùng outcome để đánh giá giá trị kinh doanh của cluster, giữ outcome ngoài feature matrix và chỉ dùng trong bước đánh giá hậu nghiệm.

## 4. Khám phá dữ liệu và kiểm tra chất lượng

Trước khi fit, kiểm tra:
1. Số khách hàng và số dòng có trùng customer ID.
2. Missing rate theo feature và theo cohort.
3. Giá trị âm hoặc ngoài miền.
4. Đơn vị tiền tệ và timezone.
5. Phân phối, skewness và quantiles.
6. Correlation và feature có quan hệ công thức.
7. Khách hàng không có đơn hoặc lịch sử quá ngắn.
8. Khác biệt giữa thời gian, kênh hoặc nguồn dữ liệu.

Ví dụ kiểm tra nhanh:

~~~python
import pandas as pd

print(df.shape)
print(df["customer_id"].nunique())
print(df.isna().mean().sort_values(ascending=False))
print(df.describe(percentiles=[0.01, 0.25, 0.5, 0.75, 0.99]).T)
print(df.select_dtypes("number").corr())
~~~

Nếu số dòng lớn hơn số customer ID duy nhất, kiểm tra grain của bảng. Không drop duplicate tùy tiện trước khi biết đó là duplicate thật hay một khách có nhiều snapshot.

### 4.1. Kiểm tra logic feature

discount_rate phải nằm trong [0, 1]. recency_days, orders_180d, returns_180d không âm. avg_order_value không thể có giá trị hợp lệ khi denominator bằng 0 nếu không có quy tắc riêng.

### 4.2. Missing có ý nghĩa

Missing có thể do hệ thống chưa ghi nhận, khách chưa từng mua, hoặc dữ liệu bị lỗi. Phân biệt những trường hợp này trước khi impute. Nếu "chưa từng mua" là trạng thái có ý nghĩa, giữ thêm feature chỉ báo.

## 5. Tiền xử lý trước khi tính khoảng cách

### 5.1. Vì sao cần scale?

K-Means tối ưu tổng bình phương khoảng cách Euclidean. Nếu spend_180d có đơn vị hàng triệu còn discount_rate nằm trong [0, 1], feature chi tiêu có thể chi phối khoảng cách chỉ vì scale lớn.

StandardScaler biến đổi:

$$
z_j=\frac{x_j-\mu_j}{\sigma_j}
$$

RobustScaler dùng median và quantile range, ít nhạy hơn với outlier. MinMaxScaler đưa feature về khoảng cố định nhưng vẫn nhạy với min/max cực trị.

### 5.2. Biến đổi log

Với feature không âm và lệch phải, có thể dùng:

$$
x'=\log(1+x)
$$

Log1p giảm độ lệch và nén các giá trị rất lớn. Chỉ dùng khi feature có miền phù hợp và giải thích được. Không log trực tiếp tỷ lệ đã nằm trong [0, 1] nếu không có lý do.

### 5.3. Imputation và scaler phải fit trên tập train

Fit imputer/scaler trên tập huấn luyện hoặc fold tương ứng, sau đó dùng transform cho validation/test. Nếu fit trên toàn bộ dữ liệu trước khi chia, thông tin từ tập đánh giá đã ảnh hưởng preprocessing.

### 5.4. Pipeline tiền xử lý

Dùng ColumnTransformer để áp dụng log + scale cho nhóm skewed, scale cho nhóm numeric khác và encode categorical. Lưu cả transformer đã fit cùng clustering model để inference có cùng feature space.

### 5.5. Feature weighting

Có thể nhân trọng số feature hoặc nhóm feature khi có lý do nghiệp vụ, nhưng trọng số làm thay đổi định nghĩa khoảng cách. Ghi rõ feature nào được tăng/giảm trọng số, vì sao và kiểm tra sensitivity khi thay trọng số.

## 6. K-Means và giả định của thuật toán

K-Means chia dữ liệu thành k cụm bằng cách gán mỗi điểm vào centroid gần nhất và cập nhật centroid để giảm tổng bình phương khoảng cách trong cụm:

$$
J=\sum_{i=1}^{n}\left\|x_i-\mu_{c_i}\right\|_2^2
$$

Trong đó c_i là cluster của điểm i và mu_c_i là centroid tương ứng.

### 6.1. Quy trình lặp

1. Khởi tạo k centroid.
2. Gán mỗi điểm vào centroid gần nhất.
3. Tính lại centroid bằng trung bình các điểm trong cụm.
4. Lặp cho đến khi hội tụ hoặc đạt giới hạn iteration.

Kết quả có thể phụ thuộc initialization, vì vậy cần n_init đủ lớn và kiểm tra nhiều random seed.

### 6.2. Giả định và giới hạn

K-Means phù hợp hơn khi cụm tương đối compact, gần dạng cầu và dùng được trung bình centroid. Nó có thể không phù hợp khi:
- Cụm có hình dạng phi tuyến hoặc mật độ rất khác nhau.
- Có nhiều outlier.
- Feature categorical chiếm ưu thế.
- Cluster size rất mất cân bằng.
- Khoảng cách Euclidean không phản ánh ý nghĩa nghiệp vụ.

### 6.3. Chọn k không phải bài toán tìm một đáp án đúng tuyệt đối

k là lựa chọn mô hình và cũng là lựa chọn mức độ chi tiết của phân khúc. k quá nhỏ gộp các hành vi khác nhau; k quá lớn tạo nhóm nhỏ khó hành động và dễ bất ổn. Kết hợp metric, stability, profile và khả năng sử dụng.

### 6.4. Khởi tạo và tái lập

Dùng random_state cố định để tái lập một lần chạy. Dùng n_init để thử nhiều initialization trong cùng lần fit. Sau đó vẫn cần chạy stability với nhiều seed; một seed cố định chỉ giúp tái lập, không chứng minh kết quả ổn định.

## 7. Chọn số cụm k

### 7.1. Elbow method

Inertia là tổng bình phương khoảng cách từ điểm đến centroid. Inertia luôn giảm khi k tăng, nên không thể chọn k chỉ bằng cách tìm giá trị nhỏ nhất. Elbow method tìm vùng mà việc tăng thêm cụm chỉ cải thiện inertia ít hơn trước.

### 7.2. Silhouette score

Với mỗi điểm i:
- a(i): khoảng cách trung bình đến các điểm cùng cụm.
- b(i): khoảng cách trung bình nhỏ nhất đến một cụm khác.

$$
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}
$$

Giá trị gần 1 cho thấy điểm phù hợp với cụm hiện tại; gần 0 cho thấy điểm nằm gần ranh giới; âm có thể cho thấy điểm gần cụm khác hơn cụm được gán. Silhouette trung bình cao là tín hiệu hữu ích nhưng không đủ để quyết định.

### 7.3. Davies–Bouldin và Calinski–Harabasz

Davies–Bouldin thấp thường biểu thị cụm compact và tách biệt hơn. Calinski–Harabasz cao thường biểu thị tỷ lệ dispersion giữa cụm so với trong cụm lớn hơn. Hai metric có thiên hướng và giới hạn riêng; so sánh chúng trên cùng feature space và cùng tập dữ liệu.

### 7.4. Bảng so sánh k

Tạo bảng gồm k, inertia, silhouette trung bình, Davies–Bouldin, Calinski–Harabasz, kích thước nhỏ nhất/lớn nhất của cluster, stability qua nhiều lần chạy và ghi chú về profile/khả năng hành động.

Không chọn k chỉ vì silhouette tăng một chút nếu nó tạo ra cụm rất nhỏ hoặc profile khó giải thích.

### 7.5. Kiểm tra từng cluster

Silhouette trung bình có thể che một cluster rất kém. Xem silhouette theo từng điểm và phân phối theo cluster. Xem cluster size, centroid, feature profile và các điểm sát ranh giới.

### 7.6. Metric chỉ có ý nghĩa trong feature space đã chọn

Nếu thay log transform, scaler, feature weighting hoặc feature list, khoảng cách và metric cũng đổi. Không so metric giữa hai preprocessing khác nhau như thể chỉ có thuật toán thay đổi. Ghi rõ feature space của mỗi thí nghiệm.

## 8. So sánh phương pháp phân cụm

### 8.1. K-Means

Ưu điểm: nhanh, dễ scale, centroid dễ diễn giải. Hạn chế: nhạy với outlier, scale và giả định cụm compact.

### 8.2. Gaussian Mixture Model

GMM mô hình hóa dữ liệu bằng hỗn hợp phân phối Gaussian và trả xác suất thuộc cụm. GMM linh hoạt hơn K-Means với cụm ellipsoid, nhưng cần chọn covariance type và kiểm tra độ ổn định. Xác suất của GMM phụ thuộc giả định mô hình; không tự động là xác suất đúng theo nghiệp vụ.

### 8.3. Agglomerative clustering

Phân cụm phân cấp bắt đầu từ các điểm riêng lẻ rồi gộp theo linkage. Dendrogram có thể giúp hiểu cấu trúc, nhưng việc chạy trên dữ liệu lớn có thể tốn bộ nhớ/thời gian. Linkage và metric ảnh hưởng kết quả.

### 8.4. DBSCAN/HDBSCAN

Các phương pháp dựa trên mật độ có thể tìm cụm hình dạng bất kỳ và nhận diện noise. Chúng cần chọn tham số mật độ; feature scaling vẫn quan trọng. Một số dữ liệu có mật độ khác nhau khiến DBSCAN khó dùng. HDBSCAN có thể xử lý cấu trúc mật độ đa dạng tốt hơn trong một số tình huống, nhưng không loại bỏ nhu cầu đánh giá stability.

### 8.5. Chọn thuật toán theo mục tiêu

| Tình huống | Phương pháp nên thử | Điểm cần kiểm tra |
| --- | --- | --- |
| Cần baseline nhanh, centroid dễ hiểu | K-Means | Outlier, scale, hình dạng cụm |
| Cụm ellipsoid và cần soft assignment | GMM | Covariance, ý nghĩa xác suất |
| Muốn xem cấu trúc phân cấp | Agglomerative | Linkage, dendrogram, chi phí |
| Có noise và cụm hình dạng bất kỳ | DBSCAN/HDBSCAN | Mật độ, tham số, noise ratio |

Không có thuật toán tốt nhất cho mọi tập khách hàng. Bắt đầu với baseline đơn giản, sau đó so sánh phương pháp thay thế nếu có lý do cụ thể.

## 9. Đánh giá chất lượng phân cụm

### 9.1. Internal validation

Khi không có ground-truth labels, có thể dùng silhouette, Davies–Bouldin, Calinski–Harabasz và inertia. Đây là metric hình học trên biểu diễn đã chọn, không chứng minh cluster có ý nghĩa kinh doanh.

### 9.2. External validation

Nếu có nhãn độc lập được xác định trước, có thể dùng ARI/NMI hoặc kiểm tra mối liên hệ với nhãn đó. Không tạo nhãn từ chính cluster rồi dùng nó để tuyên bố mô hình chính xác.

### 9.3. Business validation

Đưa profile và use case cho chuyên gia nghiệp vụ review:
- Các nhóm có khác biệt dễ hiểu không?
- Mỗi nhóm có quy mô đủ lớn để hành động không?
- Hành động đề xuất có hợp lý và khả thi không?
- Kết quả có thêm thông tin so với rule segmentation hiện có không?
- Có tạo ra tác động bất lợi hoặc phân biệt không mong muốn không?

### 9.4. Chất lượng theo cluster

Xem kích thước cụm, silhouette phân phối, khoảng cách tới centroid và số điểm ngoại lệ. Một cụm chiếm 1% dữ liệu có thể là nhóm đặc biệt đáng quan tâm hoặc chỉ là outlier collection; cần kiểm tra từng trường hợp.

### 9.5. Không tối ưu metric bằng mọi giá

Một partition có silhouette cao hơn nhưng không thể mô tả hoặc không thể dùng có thể kém hữu ích hơn một partition đơn giản, ổn định và có profile rõ. Quyết định cuối cần cân bằng chất lượng hình học, stability, interpretability và actionability.

## 10. Tính ổn định (stability) là gì?

Một phân cụm ổn định giữ được cấu trúc chính khi thay đổi nhỏ trong điều kiện huấn luyện hợp lý. Cần phân biệt các nguồn thay đổi:

1. **Initialization stability:** đổi random seed hoặc centroid initialization.
2. **Sample stability:** lấy mẫu con hoặc bootstrap lại dữ liệu.
3. **Feature stability:** thay đổi nhẹ feature list, cách scale hoặc weighting.
4. **Temporal stability:** fit ở kỳ trước và xem cấu trúc còn phù hợp ở kỳ sau.
5. **Operational stability:** pipeline và runtime khác nhau có tạo cùng kết quả trong tolerance không?

Stability không có nghĩa mọi khách hàng luôn ở cùng cluster. Người dùng có hành vi thay đổi thực sự có thể chuyển nhóm; điều quan trọng là cấu trúc tổng thể không thay đổi ngẫu nhiên.

### 10.1. Label switching

Cluster ID 0 ở lần chạy thứ nhất có thể tương ứng cluster ID 2 ở lần chạy thứ hai. Không so sánh trực tiếp nhãn số. Dùng metric bất biến với hoán vị như Adjusted Rand Index (ARI) hoặc Normalized Mutual Information (NMI).

### 10.2. Adjusted Rand Index

ARI so sánh hai partition dựa trên cặp điểm được gộp cùng cụm hoặc tách khác cụm, có hiệu chỉnh theo kỳ vọng ngẫu nhiên. ARI gần 1 cho partition tương tự; gần 0 tương đương mức ngẫu nhiên theo hiệu chỉnh; có thể âm khi mức bất đồng cao.

### 10.3. NMI

NMI đo lượng thông tin chung giữa hai cách gán cụm và chuẩn hóa theo entropy. NMI gần 1 biểu thị mức tương đồng cao. ARI và NMI nhìn partition theo cách khác nhau, nên có thể báo cáo cả hai.

### 10.4. Stability không phải độ đúng

Một thuật toán có thể lặp lại rất ổn định một phân cụm không hữu ích. Ngược lại, dữ liệu có cấu trúc chồng lấn thật có thể không tạo ra partition hoàn toàn ổn định. Luôn đọc stability cùng chất lượng và profile.

## 11. Kiểm tra stability theo random seed

### 11.1. Quy trình

1. Giữ nguyên dataset và preprocessing.
2. Chọn k cố định.
3. Fit K-Means nhiều lần với random_state khác nhau và n_init phù hợp.
4. So sánh assignments giữa các lần bằng ARI/NMI.
5. Tính trung bình, độ lệch chuẩn, min/max.
6. Kiểm tra cluster size và profile ở những lần khác biệt.

### 11.2. Ví dụ

~~~python
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

seed_values = [3, 11, 19, 27, 35, 43, 51, 59]
seed_labels = []

for seed in seed_values:
    model = KMeans(
        n_clusters=chosen_k,
        n_init=20,
        random_state=seed,
    )
    seed_labels.append(model.fit_predict(X_scaled))

reference = seed_labels[0]
ari_values = [
    adjusted_rand_score(reference, labels)
    for labels in seed_labels[1:]
]
nmi_values = [
    normalized_mutual_info_score(reference, labels)
    for labels in seed_labels[1:]
]

print("ARI mean/std:", np.mean(ari_values), np.std(ari_values))
print("ARI min:", np.min(ari_values))
print("NMI mean:", np.mean(nmi_values))
~~~

Đây là phép kiểm tra nhạy với initialization trên cùng dữ liệu. Nó chưa đánh giá tác động của việc thay đổi khách hàng trong tập train.

### 11.3. Đọc kết quả

Nếu ARI thấp ở một vài seed, xem inertia, centroid và cluster sizes của các lần đó. Có thể K-Means đang tìm các local minima khác nhau hoặc k/feature space chưa tạo cấu trúc rõ.

Tăng n_init có thể cải thiện khả năng tìm nghiệm tốt trong một lần fit, nhưng không thay thế báo cáo stability. Không chỉ tăng số lần chạy cho đến khi thu được con số đẹp; giữ protocol và báo cáo phân phối kết quả.

## 12. Kiểm tra stability theo mẫu dữ liệu

### 12.1. Subsampling

Lấy nhiều mẫu con từ cùng population, fit cùng pipeline/thuật toán, sau đó gán một tập anchor chung vào từng model để so sánh partition trên cùng các khách hàng.

Cách này kiểm tra kết quả nhạy thế nào với thành phần sample. Khi lấy mẫu con, cần đủ dữ liệu đại diện cho các nhóm nhỏ; nếu một nhóm hiếm bị bỏ khỏi sample, đó cũng là thông tin về độ mong manh của nhóm.

### 12.2. Bootstrap

Bootstrap lấy mẫu có hoàn lại. Một số khách hàng có thể xuất hiện nhiều lần, một số không xuất hiện. Khi dùng estimator không hỗ trợ sample weight hoặc duplicate rows có tác động khác dự kiến, cần ghi rõ cách triển khai. Subsampling không hoàn lại đôi khi dễ diễn giải hơn cho clustering.

### 12.3. So sánh trên anchor set

Không so assignments của hai mẫu khác nhau trực tiếp. Chọn cùng một anchor set và gọi predict của từng K-Means model trên anchor set đó. Sau đó tính ARI/NMI giữa các assignment.

### 12.4. Ví dụ subsampling stability

~~~python
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score

rng = np.random.default_rng(2026)
n_rows = X_scaled.shape[0]
anchor = X_scaled
subsample_assignments = []

for seed in range(10):
    sample_indices = rng.choice(
        n_rows,
        size=int(0.8 * n_rows),
        replace=False,
    )
    model = KMeans(
        n_clusters=chosen_k,
        n_init=20,
        random_state=seed,
    )
    model.fit(X_scaled[sample_indices])
    subsample_assignments.append(model.predict(anchor))

reference = subsample_assignments[0]
sample_ari = [
    adjusted_rand_score(reference, labels)
    for labels in subsample_assignments[1:]
]
print("Subsample ARI mean/std:", np.mean(sample_ari), np.std(sample_ari))
print("Subsample ARI min:", np.min(sample_ari))
~~~

Trong dự án thực tế, anchor set nên được cố định và tách biệt theo protocol đã định. Với dữ liệu lớn, có thể dùng anchor sample đại diện thay vì toàn bộ dữ liệu.

### 12.5. Diễn giải

Nếu seed stability cao nhưng sample stability thấp, thuật toán tìm nghiệm nhất quán trên cùng sample nhưng cấu trúc nhạy với thành phần khách hàng. Khi đó xem lại cohort, outlier, feature và k. Nếu một cluster hiếm biến mất ở nhiều subsample, không nên khẳng định đó là phân khúc bền vững.

### 12.6. So sánh centroid và profile

ARI đo tương đồng partition, nhưng không chỉ ra feature nào làm thay đổi. Hãy ghép cluster tương ứng theo profile/centroid và so sánh median, tỷ lệ, kích thước cụm giữa các lần chạy.

## 13. Stability theo thời gian và feature

### 13.1. Temporal stability

Fit model trên kỳ gốc, sau đó transform và predict khách hàng của kỳ tiếp theo bằng cùng preprocessing/model. Theo dõi:
- Tỷ lệ khách hàng chuyển cluster.
- Tỷ lệ từng cluster và kích thước.
- Phân phối feature theo cluster.
- Khoảng cách tới centroid.
- Thay đổi cohort và nguồn dữ liệu.

Nếu fit lại model mỗi tháng, cluster ID có thể đổi nghĩa. Cần alignment bằng profile/centroid hoặc giữ model cũ làm baseline so sánh.

### 13.2. Population drift và behavior drift

Tỷ lệ cluster thay đổi có thể do population thay đổi, mùa vụ, campaign hoặc hành vi. Phân biệt drift của đầu vào với drift của cấu trúc cluster. Không tự động retrain chỉ vì tỷ lệ nhóm biến động; tìm nguyên nhân trước.

### 13.3. Feature sensitivity

Chạy sensitivity analysis khi:
- Bỏ một feature.
- Thay log transform.
- Dùng StandardScaler so với RobustScaler.
- Thay feature weighting.
- Thay cửa sổ 90 ngày thành 180 ngày.

So sánh ARI/NMI, profile và business interpretation. Nếu kết quả thay đổi mạnh khi bỏ một feature tương quan, mô hình có thể đang phụ thuộc quá nhiều vào cách thiết kế feature đó.

### 13.4. Stability protocol phải được ghi trước

Ghi rõ seed list, sample fraction, số lần lặp, anchor set, feature version, preprocessing version và metric. Chọn protocol sau khi nhìn kết quả có thể dẫn đến cherry-picking.

## 14. Khả năng diễn giải: profile và centroid

### 14.1. Profile trên đơn vị gốc

Sau khi có cluster assignment, nối nhãn cụm về bảng feature gốc và tính median/mean theo cluster. Dùng median khi feature lệch hoặc có outlier; dùng mean khi cần diễn giải trung bình và phân phối phù hợp.

Một profile có thể trình bày số khách hàng/tỷ trọng, recency median, orders và spend median, discount/return rate, tenure và support contacts, khoảng biến thiên hoặc quantile.

### 14.2. Centroid trong feature space đã scale

Centroid K-Means nằm trong không gian đã preprocessing. Nếu dùng log và scale, centroid không còn trực tiếp là giá trị tiền hoặc số ngày. Có thể inverse transform phần numeric nếu pipeline hỗ trợ, nhưng profile trên dữ liệu gốc thường dễ giải thích hơn.

### 14.3. Đặc trưng phân biệt cụm

So sánh median/mean của từng cluster với toàn bộ population. Có thể chuẩn hóa chênh lệch theo độ lệch chuẩn toàn cục để thấy feature nào cao/thấp tương đối.

Đây là mô tả khác biệt trong partition đã tạo, không phải feature importance theo nghĩa nhân quả. Feature có chênh lệch lớn không chứng minh nó gây ra hành vi.

### 14.4. Tên cụm

Chỉ đặt tên sau khi xem profile và representative records. Ví dụ "mua thường xuyên, giá trị đơn vừa" hoặc "ít hoạt động gần đây, tỷ lệ quay lại thấp". Tránh tên phán xét như "khách xấu" hoặc khẳng định động cơ mà dữ liệu không đo được.

### 14.5. Profile không nên chỉ là một con số

Median có thể che sự đa dạng bên trong cụm. Xem quantiles, histogram/boxplot và số điểm gần ranh giới. Nếu hai cluster có profile chồng lấn mạnh, mô tả giới hạn đó thay vì ép câu chuyện thành hai nhóm tách biệt.

## 15. Giải thích assignment và điểm đại diện

### 15.1. Khoảng cách tới centroid

K-Means có thể trả khoảng cách từ một điểm đến từng centroid. Khoảng cách nhỏ nhất cho biết centroid gần nhất trong feature space đã scale. Nó không phải xác suất khách hàng thuộc cụm.

### 15.2. Khoảng cách và ranh giới

Nếu khoảng cách đến centroid gần nhất và centroid thứ hai gần nhau, assignment có thể không chắc chắn. Có thể báo nearest centroid distance, second-nearest distance, difference hoặc ratio giữa hai khoảng cách. Các giá trị này chỉ là chỉ báo hình học, không phải confidence đã calibration.

### 15.3. Representative customers

Chọn một vài điểm gần centroid nhất làm ví dụ đại diện, sau đó hiển thị feature trên đơn vị gốc. Không chỉ lấy điểm gần centroid mà bỏ qua phân phối; một cluster có thể đa dạng hoặc có nhiều nhánh nhỏ.

### 15.4. Boundary cases và outliers

Xem các điểm xa centroid hoặc có margin nhỏ. Chúng có thể là khách hàng đặc biệt, dữ liệu lỗi hoặc hành vi giao thoa. Không tự động gán họ vào một câu chuyện cluster mà không kiểm tra.

### 15.5. Không diễn giải nhân quả

Clustering là mô tả cấu trúc theo feature và metric. Không thể kết luận "dùng giảm giá làm khách hàng mua nhiều hơn" chỉ vì cluster dùng giảm giá nhiều cũng có frequency cao. Muốn kết luận nhân quả cần thiết kế phân tích hoặc thử nghiệm phù hợp.

## 16. Đánh giá giá trị nghiệp vụ và trách nhiệm sử dụng

### 16.1. Review với nghiệp vụ

Trình bày profile, stability và ví dụ đại diện cho người hiểu domain. Hỏi họ có nhận ra khác biệt không, các nhóm có thể phục vụ khác nhau không và có nhóm nào bị tạo ra do lỗi dữ liệu hay chính sách ghi nhận.

### 16.2. Pilot có kiểm soát

Có thể thử một can thiệp phù hợp cho một số nhóm và so sánh với baseline/holdout. Nếu muốn đánh giá tác động, dùng thiết kế thử nghiệm có kiểm soát; không suy luận hiệu quả chỉ từ việc cluster có profile khác nhau.

### 16.3. Công bằng và quyền riêng tư

- Chỉ dùng dữ liệu có mục đích và quyền sử dụng phù hợp.
- Hạn chế feature nhạy cảm và proxy không cần thiết.
- Kiểm tra nhóm dễ bị loại trừ hoặc nhận trải nghiệm bất lợi.
- Không dùng cluster như căn cứ duy nhất cho quyết định có tác động lớn tới cá nhân.
- Giới hạn truy cập dữ liệu khách hàng và ẩn danh trong báo cáo.

### 16.4. Actionability

Một phân khúc tốt cần có mô tả ngắn, quy mô đủ, đặc trưng đo được, mức ổn định chấp nhận được và hành động có thể thử. Nếu hai cluster có cùng hành động, có thể gộp chúng hoặc chọn k nhỏ hơn.

## 17. Ví dụ Python đầu cuối: phân cụm, stability và profile

Ví dụ dưới đây tạo dữ liệu khách hàng giả lập, xây dựng preprocessing bằng Pipeline/ColumnTransformer, so sánh k, đo stability qua seed và subsampling, rồi tạo profile. Dữ liệu tổng hợp chỉ minh họa kỹ thuật; không đại diện cho hành vi khách hàng thật.

~~~python
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler


# 1. Tao du lieu minh hoa voi ba kieu hanh vi an.
rng = np.random.default_rng(42)
n = 1800
latent_group = rng.choice(3, size=n, p=[0.40, 0.35, 0.25])

recency_days = np.select(
    [latent_group == 0, latent_group == 1],
    [rng.gamma(2.0, 4.0, n), rng.gamma(2.0, 12.0, n)],
    default=rng.gamma(3.0, 24.0, n),
)
orders_180d = np.select(
    [latent_group == 0, latent_group == 1],
    [rng.poisson(10, n), rng.poisson(4, n)],
    default=rng.poisson(1.2, n),
)
avg_order_value = np.select(
    [latent_group == 0, latent_group == 1],
    [rng.lognormal(13.0, 0.35, n), rng.lognormal(13.5, 0.45, n)],
    default=rng.lognormal(12.8, 0.55, n),
)
spend_180d = orders_180d * avg_order_value
discount_rate = np.select(
    [latent_group == 0, latent_group == 1],
    [rng.beta(2, 7, n), rng.beta(5, 3, n)],
    default=rng.beta(3, 4, n),
)
returns_180d = rng.poisson(
    np.where(latent_group == 2, 0.8, 0.25), n
)
tenure_months = rng.gamma(2.5, 9.0, n).clip(1, 120)
support_contacts_180d = rng.poisson(
    np.where(latent_group == 2, 1.8, 0.6), n
)
preferred_channel = rng.choice(
    ["web", "app", "store"], size=n, p=[0.35, 0.45, 0.20]
)

customers = pd.DataFrame({
    "customer_id": [f"C{i:05d}" for i in range(n)],
    "recency_days": recency_days,
    "orders_180d": orders_180d,
    "spend_180d": spend_180d,
    "avg_order_value": avg_order_value,
    "discount_rate": discount_rate,
    "returns_180d": returns_180d,
    "tenure_months": tenure_months,
    "support_contacts_180d": support_contacts_180d,
    "preferred_channel": preferred_channel,
})

# 2. Khai bao feature va tach nhom bien.
skewed_features = [
    "recency_days",
    "orders_180d",
    "spend_180d",
    "returns_180d",
    "support_contacts_180d",
]
numeric_features = [
    "avg_order_value",
    "discount_rate",
    "tenure_months",
]
categorical_features = ["preferred_channel"]
feature_columns = (
    skewed_features + numeric_features + categorical_features
)

# 3. Fit preprocessing tren tap phan tich.
skewed_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("log1p", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
    ("scaler", StandardScaler()),
])
numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])
categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(
    transformers=[
        ("skewed", skewed_pipeline, skewed_features),
        ("numeric", numeric_pipeline, numeric_features),
        ("categorical", categorical_pipeline, categorical_features),
    ],
    sparse_threshold=0.0,
)

X_raw = customers[feature_columns].copy()
X_scaled = preprocessor.fit_transform(X_raw)

# 4. So sanh mot so gia tri k bang nhieu metric.
candidate_results = []
for k in range(2, 9):
    candidate = KMeans(
        n_clusters=k,
        n_init=20,
        random_state=42,
    )
    labels = candidate.fit_predict(X_scaled)
    counts = pd.Series(labels).value_counts()

    candidate_results.append({
        "k": k,
        "inertia": float(candidate.inertia_),
        "silhouette": float(silhouette_score(X_scaled, labels)),
        "davies_bouldin": float(davies_bouldin_score(X_scaled, labels)),
        "calinski_harabasz": float(calinski_harabasz_score(X_scaled, labels)),
        "smallest_cluster": int(counts.min()),
        "largest_cluster": int(counts.max()),
    })

comparison = pd.DataFrame(candidate_results)
print(comparison.round(3).to_string(index=False))

# Chon k tu metric, profile va review nghiep vu.
# Quy tac max silhouette chi la diem khoi dau cho vi du.
chosen_k = int(
    comparison.sort_values("silhouette", ascending=False).iloc[0]["k"]
)

# 5. Fit model cuoi va tao assignment.
final_model = KMeans(
    n_clusters=chosen_k,
    n_init=30,
    random_state=42,
)
labels = final_model.fit_predict(X_scaled)

segmented = customers.copy()
segmented["cluster"] = labels

# 6. Stability theo random seed tren cung tap du lieu.
seed_labels = []
for seed in [3, 11, 19, 27, 35, 43, 51, 59]:
    candidate = KMeans(
        n_clusters=chosen_k,
        n_init=20,
        random_state=seed,
    )
    seed_labels.append(candidate.fit_predict(X_scaled))

seed_ari = [
    adjusted_rand_score(seed_labels[0], other)
    for other in seed_labels[1:]
]
print("Seed ARI mean/std/min:",
      np.mean(seed_ari), np.std(seed_ari), np.min(seed_ari))

# 7. Stability theo subsampling tren cung anchor set.
subsample_assignments = []
subsample_rng = np.random.default_rng(2026)
n_rows = X_scaled.shape[0]

for seed in range(8):
    indices = subsample_rng.choice(
        n_rows, size=int(0.8 * n_rows), replace=False
    )
    candidate = KMeans(
        n_clusters=chosen_k,
        n_init=20,
        random_state=seed,
    )
    candidate.fit(X_scaled[indices])
    subsample_assignments.append(candidate.predict(X_scaled))

subsample_ari = [
    adjusted_rand_score(subsample_assignments[0], other)
    for other in subsample_assignments[1:]
]
print("Subsample ARI mean/std/min:",
      np.mean(subsample_ari), np.std(subsample_ari), np.min(subsample_ari))

# 8. Profile tren don vi goc, khong tren feature da scale.
profile_features = skewed_features + numeric_features
profile = segmented.groupby("cluster")[profile_features].median()
cluster_size = segmented.groupby("cluster").size().rename("customers")
cluster_share = (cluster_size / len(segmented)).rename("share")
profile = profile.join(cluster_size).join(cluster_share)

print("\nCluster profile:")
print(profile.round(2).to_string())

# 9. Representative records: diem gan centroid nhat trong moi cluster.
distances = final_model.transform(X_scaled)
representatives = []
for cluster_id in range(chosen_k):
    member_indices = np.flatnonzero(labels == cluster_id)
    nearest_order = np.argsort(distances[member_indices, cluster_id])[:3]
    selected_indices = member_indices[nearest_order]
    representatives.append(
        segmented.iloc[selected_indices][
            ["customer_id", "cluster"] + profile_features
        ]
    )

representative_table = pd.concat(representatives, ignore_index=True)
print("\nRepresentative customers:")
print(representative_table.to_string(index=False))

# 10. Luu artifact va ket qua de tai lap.
output_dir = Path("artifacts/customer-segmentation")
output_dir.mkdir(parents=True, exist_ok=True)

joblib.dump(
    {
        "preprocessor": preprocessor,
        "cluster_model": final_model,
        "feature_columns": feature_columns,
        "chosen_k": chosen_k,
        "random_state": 42,
    },
    output_dir / "segmentation_bundle.joblib",
)

comparison.to_csv(output_dir / "k_comparison.csv", index=False)
profile.to_csv(output_dir / "cluster_profiles.csv")
segmented[["customer_id", "cluster"]].to_csv(
    output_dir / "assignments.csv", index=False
)

metadata = {
    "chosen_k": chosen_k,
    "feature_columns": feature_columns,
    "seed_ari_mean": float(np.mean(seed_ari)),
    "subsample_ari_mean": float(np.mean(subsample_ari)),
    "preprocessing": "impute; log1p selected nonnegative features; scale; one-hot",
    "data": "synthetic demonstration",
}
(output_dir / "metadata.json").write_text(
    json.dumps(metadata, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

print("Artifacts saved to:", output_dir)
~~~

### 17.1. Đọc đầu ra ví dụ

- Bảng k_comparison.csv giúp xem trade-off giữa metric và cluster size.
- seed_ari_mean cho biết độ tương đồng giữa initialization trên cùng dữ liệu.
- subsample_ari_mean cho biết độ nhạy khi fit trên các mẫu con và dự đoán trên anchor set chung.
- cluster_profiles.csv mô tả mỗi cluster theo đơn vị gốc.
- assignments.csv lưu cluster ID cho từng khách hàng.
- segmentation_bundle.joblib lưu preprocessing và K-Means đã fit để gán khách hàng mới.

Giá trị chosen_k trong ví dụ được lấy theo silhouette cao nhất để minh họa thao tác. Dự án thật cần xem thêm stability, cluster size, profile và review nghiệp vụ trước khi chốt k.

### 17.2. Gán khách hàng mới

Với khách hàng mới, phải dùng đúng preprocessing đã fit và model đã fit:

~~~python
import joblib
import pandas as pd

bundle = joblib.load(
    "artifacts/customer-segmentation/segmentation_bundle.joblib"
)

new_customers = pd.DataFrame([
    {
        "recency_days": 5,
        "orders_180d": 12,
        "spend_180d": 15_000_000,
        "avg_order_value": 1_250_000,
        "discount_rate": 0.10,
        "returns_180d": 0,
        "tenure_months": 18,
        "support_contacts_180d": 1,
        "preferred_channel": "app",
    }
])

X_new = new_customers[bundle["feature_columns"]]
X_new_scaled = bundle["preprocessor"].transform(X_new)
new_cluster = bundle["cluster_model"].predict(X_new_scaled)
print(new_cluster)
~~~

Không fit lại preprocessing hoặc K-Means trên batch khách hàng mới nếu muốn giữ nguyên định nghĩa cluster hiện tại. Nếu cần cập nhật mô hình, đó là một lần release phân cụm mới và phải chạy lại stability/interpretability review.

## 18. Đóng gói kết quả, tái lập và vận hành

### 18.1. Artifact của dự án

Một bàn giao tối thiểu nên gồm:
- Data dictionary và snapshot/cửa sổ dữ liệu.
- Danh sách feature, công thức, đơn vị và xử lý missing/outlier.
- Preprocessing đã fit và cluster model.
- Bảng so sánh k và metric.
- Stability report theo seed/sample/time.
- Cluster profiles và representative records đã ẩn danh.
- Mapping từ customer ID sang cluster ID.
- Mã nguồn, random seed, dependency versions và metadata.
- Hạn chế, giả định và khuyến nghị sử dụng.

### 18.2. Reproducibility

Ghi lại dataset snapshot/version và thời điểm chốt; code commit và Python/package versions; feature schema/version và preprocessing configuration; thuật toán, k, initialization và random seed; stability protocol, anchor set và metric; thời điểm tạo artifact và người phê duyệt.

Một notebook có kết quả đẹp nhưng không lưu được các thông tin này sẽ khó tái lập hoặc audit.

### 18.3. Gán cluster cho dữ liệu mới

Nếu giữ model cố định, khách hàng mới đi qua preprocessing đã fit rồi dùng predict. Theo dõi khoảng cách tới centroid và tỷ lệ out-of-range. K-Means luôn gán một cluster, kể cả điểm rất xa; cần ngưỡng cảnh báo hoặc quy trình review nếu điểm nằm ngoài vùng đã thấy.

### 18.4. Theo dõi theo thời gian

Theo dõi:
- Tỷ lệ khách hàng trong từng cluster.
- Profile feature của từng cluster.
- ARI giữa assignment kỳ mới và baseline trên cohort chung.
- Khoảng cách tới centroid.
- Tỷ lệ missing/unknown category.
- Tỷ lệ khách chuyển nhóm.
- Các outcome nghiệp vụ sau khi có đủ thời gian quan sát.

Không retrain chỉ vì một metric biến động ngắn hạn. Điều tra mùa vụ, thay đổi campaign, dữ liệu và hành vi trước.

### 18.5. Khi nào cần fit lại?

Có thể xem xét fit lại khi population/feature distribution thay đổi đáng kể, cluster profiles không còn hữu ích, stability suy giảm hoặc business use case đổi. Khi fit lại:
1. Tạo version mới.
2. So sánh với baseline trên cohort chung.
3. Đối chiếu profile và cluster alignment.
4. Review với nghiệp vụ.
5. Chạy pilot/shadow nếu cần.
6. Giữ artifact cũ để rollback.

### 18.6. Cluster ID không phải định danh lâu dài

Cluster 0 ở model version mới không nhất thiết tương ứng cluster 0 cũ. Khi cần so sánh qua version, alignment cluster bằng profile/centroid trên cùng feature space và cohort; lưu mapping cùng version. Không join lịch sử chỉ dựa vào số cluster ID.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng transaction làm đơn vị khi mục tiêu là customer | Khách mua nhiều lần có trọng số lớn hơn | Aggregate đúng grain customer-snapshot |
| Không chốt snapshot date | Feature chứa dữ liệu tương lai | Point-in-time feature definitions |
| Đưa customer ID vào K-Means | Cluster phản ánh mã định danh | Giữ ID để join, loại khỏi feature matrix |
| Không scale feature | Feature có đơn vị lớn chi phối distance | Scale trong pipeline |
| Fit scaler trước train/test split | Leakage từ tập đánh giá | Fit preprocessing trên train/fold |
| Dùng cả spend, frequency và AOV mà không xem tương quan | Một khía cạnh bị tính nhiều lần | Correlation/domain review và sensitivity |
| Xóa mọi outlier | Mất nhóm hành vi quan trọng | Kiểm tra và so sánh cách xử lý |
| Chọn k chỉ theo inertia | k lớn luôn giảm inertia | Kết hợp silhouette, stability, size và use case |
| Chọn k chỉ theo silhouette | Có thể tạo cụm nhỏ/khó hành động | Xem profile và nghiệp vụ |
| So sánh cluster ID trực tiếp | Nhầm do label switching | ARI/NMI hoặc cluster alignment |
| Chỉ thử một seed | Bỏ qua local minima | Repeated initialization |
| Chỉ đo seed stability | Bỏ qua sample sensitivity | Subsampling/bootstrap |
| Không có anchor set chung | So sánh partition không cùng đối tượng | Dùng fixed anchor set |
| Gọi distance là probability | Diễn giải sai độ chắc chắn | Gọi là khoảng cách/độ gần hình học |
| Đặt tên cụm trước khi xem profile | Ép dữ liệu theo câu chuyện có sẵn | Profile, examples rồi mới đặt tên |
| Kết luận nhân quả từ cluster | Đề xuất hành động thiếu bằng chứng | Thử nghiệm/thiết kế causal phù hợp |
| Không lưu preprocessing và version | Không thể gán khách mới nhất quán | Bundle model + transformer + metadata |
| Retrain hàng tháng mà không alignment | Cluster ID đổi nghĩa | Version, alignment và baseline |

## 20. Bài tập dự án và gợi ý tự đối chiếu

### Bài 1 — Xác định grain và snapshot

Doanh nghiệp có bảng giao dịch với nhiều dòng cho một khách hàng. Mục tiêu là phân nhóm khách hàng tại ngày 30/6 dựa trên hành vi 180 ngày trước đó.

a. Đơn vị một dòng trong feature table là gì?

b. Feature frequency và monetary được tính trong khoảng nào?

c. Vì sao không đưa customer ID vào K-Means?

### Bài 2 — Feature và leakage

Một nhóm dùng spend_180d, orders_180d, avg_order_value, churn_next_30d để phân cụm tại ngày 30/6.

a. Feature nào có nguy cơ leakage?

b. Ba feature chi tiêu có thể gây vấn đề gì?

c. Đề xuất cách kiểm tra và xử lý.

### Bài 3 — Scale và outlier

spend_180d có giá trị từ 0 đến hàng trăm triệu; discount_rate từ 0 đến 1.

a. Vì sao K-Means có thể bị chi phối bởi spend?

b. Đề xuất preprocessing cho hai feature.

c. Làm thế nào kiểm tra outlier treatment có làm mất nhóm có giá trị?

### Bài 4 — Chọn k

Bảng đánh giá cho kết quả: k=3 có silhouette 0,41 và cluster nhỏ nhất 8%; k=4 có silhouette 0,43 nhưng cluster nhỏ nhất 0,5%; k=5 có silhouette 0,39 và nhiều profile gần nhau.

a. Có nên tự động chọn k=4?

b. Cần kiểm tra thêm những gì?

c. Khi nào k=3 có thể hợp lý hơn?

### Bài 5 — Stability theo seed

Cùng dữ liệu và k, ARI giữa các seed có mean 0,94, min 0,88.

a. Điều gì có thể kết luận?

b. Điều gì chưa thể kết luận?

c. Cần chạy phép thử nào tiếp theo?

### Bài 6 — Stability theo mẫu

Seed stability cao nhưng subsampling ARI thấp.

a. Điều này gợi ý vấn đề gì?

b. Hãy nêu ba nguyên nhân có thể.

c. Đề xuất cách kiểm tra.

### Bài 7 — Diễn giải cluster

Cluster A có median recency 4 ngày, 12 đơn/180 ngày và AOV trung bình. Cluster B có recency 55 ngày, 1 đơn và tỷ lệ trả hàng cao.

a. Viết mô tả trung lập cho hai nhóm.

b. Nêu hai hành động có thể thử với từng nhóm.

c. Vì sao không thể kết luận hành động sẽ hiệu quả chỉ từ profile?

### Bài 8 — Temporal stability

Khi áp dụng model cũ lên tháng tiếp theo, tỷ lệ cluster B giảm từ 30% xuống 12%.

a. Những nguyên nhân nào có thể giải thích?

b. Nên kiểm tra feature và cohort ra sao?

c. Vì sao không nên lập tức fit model mới?

### Bài 9 — Khoảng cách và assignment

Một khách có khoảng cách tới centroid gần nhất là 1,8 và centroid thứ hai là 1,82 trong feature space đã scale.

a. Có thể nói khách thuộc cụm đầu tiên với xác suất nào?

b. Khoảng cách gần nhau gợi ý điều gì?

c. Có thể bổ sung tín hiệu nào vào báo cáo?

### Bài 10 — Thiết kế báo cáo cuối

Hãy lập outline báo cáo dự án phân cụm khách hàng, gồm chất lượng, stability, interpretability và khuyến nghị.

a. Nêu ít nhất năm phần.

b. Nêu ba giới hạn cần công bố.

c. Nêu tiêu chí để đưa kết quả sang pilot.

### Gợi ý tự đối chiếu

1. (a) Một dòng/customer tại snapshot. (b) 180 ngày kết thúc trước 30/6, không gồm tương lai. (c) ID không đo hành vi và có thể tạo khoảng cách vô nghĩa.
2. (a) churn_next_30d là outcome tương lai. (b) Spend, frequency và AOV có quan hệ toán học nên có thể tăng trọng số cho cùng khía cạnh. (c) Bỏ target leakage, xem correlation/domain và thử feature set thay thế.
3. (a) Chênh lệch đơn vị/scale khiến spend đóng góp lớn vào Euclidean distance. (b) Log1p spend rồi scale; discount scale phù hợp hoặc giữ [0,1] sau cân nhắc weighting. (c) So profile/outcome và sensitivity trước/sau clipping; kiểm tra khách outlier riêng.
4. (a) Không. (b) Kích thước, stability, profile, noise/outlier và khả năng hành động. (c) Khi k=4 tạo cluster rất nhỏ không ổn định hoặc không có hành động riêng.
5. (a) Initialization stability trên cùng dữ liệu tương đối cao trong protocol đã chạy. (b) Chưa chứng minh sample/time stability hoặc business usefulness. (c) Subsampling/bootstrap và temporal stability.
6. (a) Kết quả phụ thuộc thành phần mẫu. (b) Nhóm hiếm, outlier, cluster overlap, feature space kém rõ. (c) Fixed anchor, nhiều subsamples, profile/centroid và cohort review.
7. (a) A: mua gần đây và thường xuyên; B: ít mua gần đây, tần suất thấp và tỷ lệ trả hàng cao. (b) A: thử chương trình duy trì trải nghiệm; B: khảo sát nguyên nhân trả hàng hoặc cải thiện hậu mãi. (c) Profile mô tả tương quan, không chứng minh hiệu quả can thiệp; cần pilot/experiment.
8. (a) Mùa vụ, campaign, thay đổi nguồn dữ liệu, cohort mix hoặc drift hành vi. (b) So feature distribution, missing, cohort, source và profile theo cùng định nghĩa. (c) Cần xác định nguyên nhân và so sánh baseline trước khi tạo version mới.
9. (a) Không suy ra xác suất từ khoảng cách K-Means. (b) Khách gần ranh giới hai centroid. (c) Báo nearest/second distance, margin, feature profile và cờ review.
10. (a) Mục tiêu/dữ liệu, feature/preprocessing, model/k selection, metric, stability, profiles, limitations, pilot. (b) Không có ground truth, phụ thuộc feature/metric, hành vi thay đổi theo thời gian. (c) Stability đủ theo ngưỡng đã đặt, profile dễ hiểu, nhóm có quy mô và hành động khả thi, privacy/fairness review đạt.

## 21. Checklist bàn giao dự án

- [ ] Mục tiêu nghiệp vụ và quyết định cần hỗ trợ đã rõ?
- [ ] Grain là customer-snapshot và snapshot date được cố định?
- [ ] Feature window và point-in-time correctness được kiểm tra?
- [ ] Customer ID không nằm trong feature matrix?
- [ ] Data dictionary, units và missing semantics được ghi?
- [ ] Leakage và feature tương quan được xem xét?
- [ ] Outlier và skew được phân tích trước khi xử lý?
- [ ] Imputer/scaler/encoder fit trên đúng tập dữ liệu?
- [ ] Preprocessing và cluster model được lưu cùng version?
- [ ] Có bảng so sánh k với nhiều metric?
- [ ] Có cluster size và metric theo từng cụm?
- [ ] Stability được kiểm tra qua seed và subsampling?
- [ ] Có anchor set chung để so assignments?
- [ ] Temporal stability/drift được xem xét nếu có dữ liệu thời gian?
- [ ] Cluster profile dùng đơn vị gốc và có số lượng/tỷ trọng?
- [ ] Có representative records và boundary cases?
- [ ] Tên cụm trung lập, dựa trên dữ liệu?
- [ ] Không diễn giải khoảng cách thành probability?
- [ ] Không đưa ra kết luận nhân quả từ clustering?
- [ ] Có review nghiệp vụ và tiêu chí pilot?
- [ ] Có đánh giá privacy/fairness và quyền truy cập?
- [ ] Artifact, seed, data/code/dependency versions được lưu?
- [ ] Có kế hoạch monitoring, alignment và rollback?

## 22. Tổng kết

Phân cụm khách hàng là một dự án học không giám sát bắt đầu từ câu hỏi nghiệp vụ và cách tạo feature đúng thời điểm. Grain, snapshot date, cửa sổ quan sát, định nghĩa feature và preprocessing quyết định hình học của dữ liệu trước khi thuật toán được chạy. K-Means là baseline dễ hiểu nhưng cần chú ý scale, outlier, tương quan và giả định cụm compact.

Chọn k cần kết hợp inertia, silhouette, Davies–Bouldin, Calinski–Harabasz, cluster size, stability và profile. Stability phải được kiểm tra ít nhất qua random seed và thay đổi mẫu; nếu có dữ liệu theo thời gian, cần xem cấu trúc có còn phù hợp ở kỳ mới. ARI/NMI giúp so partition mà không bị ảnh hưởng bởi việc đổi số cluster ID.

Khả năng diễn giải đến từ profile trên đơn vị gốc, centroid, representative records, boundary cases và mô tả feature phân biệt. Cluster là cấu trúc mô tả phụ thuộc dữ liệu và metric, không phải nhãn cố định hay bằng chứng nhân quả. Kết quả chỉ nên chuyển sang pilot khi nhóm đủ ổn định, dễ giải thích, có thể hành động và đã được review về quyền riêng tư/công bằng.

**Một phân khúc khách hàng có giá trị khi nó vừa có cấu trúc dữ liệu đáng tin cậy, vừa ổn định trước những thay đổi hợp lý, vừa có thể giải thích và sử dụng một cách có trách nhiệm.**
