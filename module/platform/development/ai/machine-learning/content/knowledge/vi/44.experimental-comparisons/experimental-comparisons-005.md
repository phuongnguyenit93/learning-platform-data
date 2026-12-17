# So sánh thuật toán phân cụm theo dữ liệu có hình dạng khác nhau

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao không có một thuật toán phân cụm tốt nhất cho mọi hình dạng dữ liệu.
2. Phân biệt giả định của K-Means, Gaussian Mixture, hierarchical clustering, spectral clustering và density-based clustering.
3. Tạo benchmark gồm cụm cầu, cụm kéo dài, vòng tròn, hai nửa mặt trăng, mật độ khác nhau và dữ liệu có nhiễu.
4. Chuẩn hóa dữ liệu và lựa chọn khoảng cách phù hợp trước khi so sánh.
5. Dùng internal metrics và hiểu giới hạn của Silhouette, Davies–Bouldin và Calinski–Harabasz.
6. Dùng external metrics như ARI và NMI khi có nhãn tham chiếu mà không biến nhãn thành tiêu chí tuning.
7. Đánh giá coverage, tỷ lệ noise và số cụm được tìm thấy.
8. Đo stability của kết quả qua nhiều lần lấy mẫu hoặc thay đổi nhỏ trong dữ liệu.
9. So sánh chất lượng, độ phức tạp tính toán và khả năng giải thích của các phương pháp.
10. Thiết kế quy trình chọn thuật toán dựa trên cấu trúc dữ liệu và mục tiêu sử dụng.

Bài thuộc chương **So sánh thực nghiệm** của module **AI_MACHINE_LEARNING**. K-Means có thể hoạt động tốt với các cụm compact, nhưng thường thất bại trên dữ liệu dạng vòng hoặc hai nửa mặt trăng. DBSCAN có thể nhận ra cụm phi lồi và đánh dấu điểm nhiễu, nhưng nhạy với eps và khó xử lý các cụm có mật độ rất khác nhau. Vì vậy, so sánh thuật toán phân cụm cần nhiều bộ dữ liệu có hình dạng khác nhau, nhiều tiêu chí đánh giá và một protocol tuning công bằng.

## 1. Vì sao phải so sánh trên nhiều hình dạng?

Phân cụm là bài toán không giám sát. Ta thường không biết trước ranh giới cụm thật, và mỗi thuật toán định nghĩa “cụm” theo một cách khác nhau.

Một thuật toán có thể:

- Tìm cụm quanh tâm và có kích thước tương đối cân bằng.
- Tìm vùng có mật độ điểm cao được ngăn cách bởi vùng mật độ thấp.
- Mô hình hóa dữ liệu như hỗn hợp các phân phối xác suất.
- Tạo cụm theo cấu trúc đồ thị lân cận.
- Tạo cây phân cấp từ các khoảng cách giữa điểm hoặc cụm.

Nếu chỉ benchmark trên dữ liệu gồm các đám mây hình cầu, kết quả có thể ưu ái K-Means và bỏ qua thuật toán phù hợp hơn cho cấu trúc phi lồi.

Một benchmark có ích cần kiểm tra nhiều tình huống:

1. Cụm compact, gần hình cầu.
2. Cụm kéo dài hoặc có tương quan.
3. Cụm phi lồi như hai nửa mặt trăng.
4. Cụm lồng nhau hoặc dạng vòng.
5. Cụm có mật độ khác nhau.
6. Dữ liệu có nhiễu và điểm ngoại lệ.
7. Dữ liệu có kích thước, số chiều và số điểm khác nhau.

## 2. Xác định thế nào là một cụm

Không có định nghĩa duy nhất về cụm. Một số quan niệm phổ biến:

- **Centroid-based:** các điểm thuộc cụm gần một tâm đại diện.
- **Distribution-based:** các điểm được giải thích bởi cùng một phân phối xác suất.
- **Connectivity-based:** các điểm kết nối với nhau qua chuỗi lân cận.
- **Density-based:** các vùng có mật độ đủ cao được xem là cụm, vùng thưa có thể là noise.
- **Graph-based:** các đỉnh được nhóm theo cấu trúc liên kết và độ tương đồng.

Định nghĩa cụm ảnh hưởng trực tiếp đến kết quả. Với hai vòng tròn đồng tâm, K-Means có thể chia theo vùng gần tâm; density-based hoặc spectral clustering có thể nhận ra hai vòng. Không nên gọi một kết quả là sai chỉ vì nó khác một định nghĩa cụm khác, nếu mục tiêu chưa được xác định.

## 3. Chuẩn bị benchmark

Trước khi chạy thuật toán, cần thống nhất:

- Các bộ dữ liệu và số lượng mẫu.
- Cách tạo nhiễu và random seed.
- Quy tắc scaling hoặc metric khoảng cách.
- Không gian hyperparameter được thử.
- Tiêu chí chọn cấu hình.
- Metric đánh giá cuối.
- Ngân sách thời gian và bộ nhớ.

Với dữ liệu tổng hợp, ta biết nhãn sinh dữ liệu nên có thể dùng external metrics để kiểm tra khả năng khôi phục cấu trúc đã tạo. Trong dữ liệu thực, nhãn tham chiếu có thể không tồn tại hoặc không phải ground truth tự nhiên; khi đó cần kết hợp internal metrics, stability và đánh giá chuyên gia.

## 4. Tạo các bộ dữ liệu có cấu trúc khác nhau

### Blobs hình cầu

Các cụm được tạo quanh tâm với độ phân tán tương đối đồng đều. Đây là trường hợp phù hợp với giả định của K-Means.

### Cụm kéo dài (anisotropic)

Một phép biến đổi tuyến tính làm các cụm bị xoay hoặc kéo giãn. K-Means có thể chia không tốt nếu các vùng kéo dài chồng lấn theo khoảng cách Euclidean; Gaussian Mixture với covariance phù hợp có thể biểu diễn hình elip.

### Two moons

Hai nửa mặt trăng là hai cụm phi lồi. K-Means thường chia theo đường gần tuyến tính giữa các tâm và có thể cắt ngang cấu trúc cong.

### Circles

Hai vòng tròn đồng tâm là ví dụ khác về cụm phi lồi. Phương pháp dựa trên tâm có thể không giữ được cấu trúc vòng.

### Mật độ khác nhau

Một cụm có thể rất dày trong khi cụm khác thưa hơn. DBSCAN dùng một eps toàn cục có thể gom cụm dày đúng nhưng xem cụm thưa là noise, hoặc tăng eps đến mức hai vùng nhập làm một.

### Nhiễu và outliers

Các điểm rải rác không thuộc cụm rõ ràng giúp kiểm tra thuật toán có thể để lại điểm không gán cụm hay bị buộc vào một cluster.

## 5. K-Means

K-Means tối thiểu hóa tổng bình phương khoảng cách từ điểm đến centroid gần nhất:

\[
J=\sum_{i=1}^{n}\min_{k\in\{1,\ldots,K\}}
\|x_i-\mu_k\|_2^2.
\]

Thuật toán luân phiên:

1. Gán mỗi điểm vào centroid gần nhất.
2. Cập nhật centroid bằng trung bình các điểm trong cụm.
3. Lặp đến khi hội tụ hoặc đạt giới hạn iteration.

### Điểm mạnh

- Dễ hiểu và dễ triển khai.
- Tốc độ tốt trên dữ liệu số có kích thước vừa/lớn.
- Dễ mở rộng và có nhiều biến thể.
- Kết quả thường dễ mô tả bằng centroid.

### Hạn chế

- Cần chọn số cụm K.
- Nhạy với scale và outliers.
- Phù hợp hơn với cụm compact, tương đối lồi và có kích thước/độ phân tán gần nhau.
- Có thể hội tụ đến nghiệm cục bộ; cần nhiều lần khởi tạo.
- Không có khái niệm noise riêng: mọi điểm đều bị gán vào một cụm.

K-Means không phải lựa chọn tự nhiên cho vòng tròn đồng tâm hoặc hai nửa mặt trăng nếu mục tiêu là giữ nguyên hình dạng phi lồi.

## 6. Gaussian Mixture Model (GMM)

GMM mô hình hóa phân phối dữ liệu như hỗn hợp của K Gaussian:

\[
p(x)=\sum_{k=1}^{K}\pi_k
\mathcal N(x\mid\mu_k,\Sigma_k),
\]

trong đó \(\pi_k\) là trọng số mixture, \(\mu_k\) là mean và \(\Sigma_k\) là covariance của component k.

GMM thường được fit bằng Expectation-Maximization (EM):

- E-step: ước lượng xác suất mỗi điểm thuộc từng component.
- M-step: cập nhật trọng số, mean và covariance theo các xác suất đó.

### Điểm mạnh

- Cung cấp soft assignment thay vì chỉ nhãn cứng.
- Có thể biểu diễn cụm hình elip với covariance phù hợp.
- Hữu ích khi dữ liệu gần với hỗn hợp phân phối Gaussian.
- Có AIC/BIC để so sánh số component trong cùng họ mô hình.

### Hạn chế

- Cần chọn số component hoặc so sánh các giá trị.
- Nhạy với khởi tạo và cấu hình covariance.
- Có thể gặp covariance suy biến nếu dữ liệu ít hoặc component quá nhỏ.
- Không tự nhiên tách noise thành nhãn riêng.
- Không biểu diễn tốt mọi cấu trúc phi Gaussian hoặc phi lồi.

GMM không đồng nghĩa với K-Means mềm trong mọi trường hợp. K-Means có thể xem như một giới hạn đặc biệt của một số cấu hình GMM với giả định covariance và trọng số tương ứng, nhưng GMM tổng quát linh hoạt hơn.

## 7. Hierarchical Agglomerative Clustering

Agglomerative clustering bắt đầu với mỗi điểm là một cụm, rồi lần lượt gộp các cụm gần nhau theo linkage đã chọn.

Các linkage phổ biến:

- **Single:** khoảng cách nhỏ nhất giữa hai điểm thuộc hai cụm.
- **Complete:** khoảng cách lớn nhất.
- **Average:** khoảng cách trung bình.
- **Ward:** gộp cặp làm tăng within-cluster variance ít nhất; thường dùng với Euclidean distance.

### Điểm mạnh

- Tạo dendrogram thể hiện cấu trúc phân cấp.
- Không cần khởi tạo centroid.
- Có thể cắt cây ở các mức khác nhau để lấy số cụm.
- Linkage khác nhau thể hiện các quan niệm cụm khác nhau.

### Hạn chế

- Nhiều triển khai có chi phí bộ nhớ/thời gian cao khi số điểm lớn.
- Kết quả phụ thuộc linkage và metric.
- Single linkage có thể tạo chaining effect.
- Ward ưu tiên cụm compact và không phù hợp mọi metric.

Agglomerative clustering có thể phù hợp khi cần phân cấp hoặc khi cấu trúc dữ liệu thể hiện rõ qua khoảng cách. Dendrogram không tự xác định số cụm tối ưu; điểm cắt cần được chọn theo mục tiêu và kiểm tra độ ổn định.

## 8. Spectral Clustering

Spectral clustering xây dựng đồ thị tương đồng giữa các điểm, sau đó dùng eigenvectors của graph Laplacian để đưa dữ liệu vào không gian mới và phân cụm trong không gian đó.

Quy trình khái quát:

1. Xây dựng affinity/similarity graph.
2. Tạo graph Laplacian.
3. Tính các eigenvectors liên quan.
4. Dùng K-Means hoặc phương pháp khác trên embedding.

### Điểm mạnh

- Có thể tìm cụm phi lồi.
- Hữu ích khi cấu trúc cụm thể hiện qua connectivity trên đồ thị.
- Linh hoạt theo affinity và neighborhood graph.

### Hạn chế

- Cần chọn số cụm.
- Nhạy với cách xây dựng affinity, số láng giềng và scale.
- Tính eigenvectors có thể tốn bộ nhớ và thời gian.
- Kết quả có thể thay đổi đáng kể khi graph không ổn định.

Spectral clustering là lựa chọn đáng thử cho moons hoặc circles, nhưng không nên mặc định tốt hơn DBSCAN. Hai phương pháp định nghĩa cấu trúc cụm theo cách khác nhau và có trade-off tính toán khác nhau.

## 9. DBSCAN

DBSCAN (Density-Based Spatial Clustering of Applications with Noise) xác định vùng có mật độ điểm đủ cao.

Hai tham số chính:

- eps: bán kính lân cận.
- min_samples: số điểm tối thiểu trong lân cận để xác định core point.

Các loại điểm:

- Core point: có đủ số láng giềng trong bán kính eps.
- Border point: nằm gần core point nhưng không tự đủ điều kiện core.
- Noise: không thuộc vùng mật độ được xác định là cụm.

### Điểm mạnh

- Không cần biết trước số cụm.
- Có thể phát hiện cụm phi lồi.
- Có thể để lại điểm noise.
- Không yêu cầu cụm có hình cầu.

### Hạn chế

- eps rất nhạy với scale và metric.
- Một eps toàn cục khó phù hợp khi mật độ cụm khác nhau.
- Trong chiều cao, khái niệm lân cận theo khoảng cách có thể kém phân biệt.
- Có thể tạo một cụm lớn khi các vùng được nối bởi chuỗi điểm.

DBSCAN thường là baseline quan trọng khi dữ liệu có vùng mật độ cao tách bởi vùng thưa. Cần kiểm tra số cụm, tỷ lệ noise và kết quả theo nhiều giá trị eps.

## 10. OPTICS

OPTICS (Ordering Points To Identify the Clustering Structure) tạo một thứ tự các điểm theo reachability distance để thể hiện cấu trúc mật độ ở nhiều mức.

OPTICS có liên hệ với DBSCAN nhưng không chỉ phụ thuộc vào một ngưỡng eps cố định để tạo cấu trúc thứ tự. Kết quả có thể được trích xuất thành cụm bằng các quy tắc như xi hoặc một ngưỡng reachability.

### Điểm mạnh

- Có thể quan sát cấu trúc mật độ ở nhiều thang.
- Hữu ích khi dữ liệu có cụm mật độ khác nhau.
- Có thể nhận diện noise và cấu trúc lồng nhau theo thiết lập.

### Hạn chế

- Cần chọn cách trích xuất cụm và tham số liên quan.
- Reachability plot cần được diễn giải.
- Chi phí tính toán có thể đáng kể với dữ liệu lớn và metric phức tạp.
- Không tự động giải quyết mọi trường hợp variable density.

OPTICS phù hợp khi DBSCAN nhạy với một ngưỡng mật độ duy nhất, nhưng kết quả vẫn cần đánh giá theo mục tiêu và cấu trúc dữ liệu.

## 11. HDBSCAN và BIRCH

### HDBSCAN

HDBSCAN xây dựng cấu trúc phân cấp theo mật độ và trích xuất các cụm ổn định. Nó thường hữu ích khi cụm có mật độ khác nhau và khi muốn ước lượng điểm không thuộc cụm rõ ràng.

HDBSCAN có thêm khái niệm cluster persistence/stability và có thể trả về membership strengths. Tuy nhiên, kết quả phụ thuộc min_cluster_size, min_samples, metric và cách chọn cluster extraction. Thư viện hdbscan là một gói bổ sung phổ biến; khả năng có sẵn trong scikit-learn phụ thuộc phiên bản.

### BIRCH

BIRCH xây dựng CF tree để tóm tắt dữ liệu thành các subclusters, hữu ích với dữ liệu lớn và quy trình tăng dần.

Ưu điểm:

- Có thể giảm chi phí nhờ tóm tắt cụm.
- Hữu ích như bước tiền phân cụm.
- Có thể xử lý dữ liệu lớn hơn một số phương pháp phân cấp đầy đủ.

Hạn chế:

- Kết quả phụ thuộc threshold và branching factor.
- Không tự nhiên tìm mọi hình dạng phi lồi.
- Tóm tắt có thể làm mất cấu trúc chi tiết.

## 12. Bảng so sánh giả định và đặc tính

| Thuật toán | Quan niệm cụm | Cần K? | Noise riêng? | Điểm mạnh nổi bật |
|---|---|---:|---:|---|
| K-Means | Gần centroid, compact | Có | Không | Nhanh, dễ mô tả |
| GMM | Gaussian components | Có số component | Không mặc định | Soft assignment, cụm elip |
| Agglomerative | Theo linkage/khoảng cách | Thường cần điểm cắt | Không mặc định | Phân cấp, dendrogram |
| Spectral | Connectivity trên graph | Có | Không mặc định | Cụm phi lồi |
| DBSCAN | Vùng mật độ cao | Không | Có | Cụm phi lồi và noise |
| OPTICS | Cấu trúc mật độ nhiều mức | Không cố định | Có | Mật độ thay đổi |
| HDBSCAN | Cụm ổn định theo mật độ | Không cố định | Có | Variable density |
| BIRCH | CF subclusters | Có thể cần số cụm cuối | Không mặc định | Tóm tắt dữ liệu lớn |

Không đọc bảng như một thứ hạng tuyệt đối. Hiệu suất thực tế phụ thuộc metric, scaling, hyperparameter, số chiều và cấu trúc dữ liệu.

## 13. Chuẩn hóa và metric khoảng cách

Khoảng cách Euclidean nhạy với đơn vị đo. Nếu một feature có range hàng nghìn còn feature khác chỉ từ 0 đến 1, feature có scale lớn có thể chi phối khoảng cách.

Các lựa chọn:

- StandardScaler: trừ mean và chia standard deviation.
- RobustScaler: dùng median và quantile range.
- MinMaxScaler: đưa feature vào một khoảng xác định.
- Normalization theo vector: phù hợp với một số bài toán hướng/cosine.

### Không scaling một cách máy móc

Scaling thay đổi hình học dữ liệu và do đó có thể thay đổi khái niệm cụm.

Ví dụ:

- Nếu đơn vị đo khác nhau, scaling thường cần thiết.
- Nếu độ lớn tuyệt đối mang ý nghĩa nghiệp vụ, scaling có thể xóa thông tin.
- Nếu dữ liệu ảnh đã có embedding chuẩn hóa, cần xem metric phù hợp.
- Với categorical features, Euclidean distance trên mã số category thường không hợp lệ.

Fit scaler trên dữ liệu dùng để xây dựng clustering model theo protocol; nếu có validation/test, không dùng thống kê từ test để quyết định preprocessing.

## 14. Chọn metric khoảng cách

| Metric | Khi có thể phù hợp | Lưu ý |
|---|---|---|
| Euclidean | Feature số liên tục, scale phù hợp | Nhạy với scale và chiều cao |
| Manhattan | Dữ liệu số, muốn giảm ảnh hưởng sai lệch theo từng trục | Cần cân nhắc hình học cụ thể |
| Cosine distance | Vector embedding, hướng quan trọng hơn độ lớn | Không phù hợp mọi dữ liệu tabular |
| Mahalanobis | Feature có scale/tương quan tuyến tính | Cần covariance ổn định |
| Hamming | Vector nhị phân hoặc category đã mã hóa phù hợp | Cần biểu diễn đúng semantics |
| Gower | Dữ liệu hỗn hợp số/categorical | Cần định nghĩa range và weights |

Không nên chọn metric chỉ theo mặc định của thư viện. Metric phải phản ánh ý nghĩa “gần nhau” trong bài toán.

## 15. Internal evaluation metrics

Internal metrics chỉ dùng dữ liệu feature và nhãn cluster do thuật toán tạo ra.

### Silhouette score

Với điểm i:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))},
\]

trong đó:

- a(i): khoảng cách trung bình đến các điểm trong cùng cụm.
- b(i): khoảng cách trung bình nhỏ nhất đến một cụm khác.

Silhouette nằm trong [-1, 1]. Giá trị cao thường biểu thị điểm gần cụm của mình và xa cụm kế tiếp.

### Hạn chế của Silhouette

- Có xu hướng phù hợp với cụm compact và tách biệt.
- Có thể đánh giá thấp cụm phi lồi hoặc cụm dạng vòng.
- Nhạy với metric khoảng cách.
- Không xử lý trực tiếp khái niệm noise như một trạng thái chưa gán.

Không dùng Silhouette một mình để chọn thuật toán cho moons, circles hoặc cấu trúc mật độ phức tạp.

## 16. Davies–Bouldin và Calinski–Harabasz

### Davies–Bouldin Index (DBI)

DBI so sánh độ phân tán trong cụm với khoảng cách giữa các cụm. Giá trị thấp hơn thường được xem là tốt hơn.

DBI thiên về cụm compact và có thể không phản ánh tốt cấu trúc phi lồi.

### Calinski–Harabasz Index (CH)

CH so sánh độ phân tán giữa cụm với độ phân tán trong cụm. Giá trị cao hơn thường được xem là tốt hơn.

CH cũng dựa trên cấu trúc centroid/variance và có thể ưu ái cụm compact.

### So sánh metric nội tại

| Metric | Hướng tốt | Giới hạn chính |
|---|---|---|
| Silhouette | Cao | Không lý tưởng với cụm phi lồi/noise |
| Davies–Bouldin | Thấp | Dựa vào compactness/separation |
| Calinski–Harabasz | Cao | Dựa vào centroid và dispersion |
| DBCV | Cao | Hướng đến density-based; cách tính và triển khai phụ thuộc thư viện |

Metric nội tại khác nhau có thể đưa ra thứ hạng khác nhau. Đây là dấu hiệu cần xem cấu trúc và mục tiêu, không phải lý do chọn metric nào cho kết quả mong muốn.

## 17. External metrics khi có nhãn tham chiếu

Với dữ liệu tổng hợp hoặc tập có nhãn tham chiếu đáng tin cậy, có thể so cluster assignment với nhãn thật.

### Adjusted Rand Index (ARI)

ARI đo mức đồng thuận của cặp điểm thuộc cùng/khác cụm, đã điều chỉnh theo mức đồng thuận ngẫu nhiên. Giá trị gần 1 biểu thị tương đồng cao; gần 0 gần mức ngẫu nhiên theo mô hình điều chỉnh; có thể âm khi kém hơn mức ngẫu nhiên.

ARI không phụ thuộc tên nhãn cụm. Cluster 0 và cluster 3 có thể hoán đổi mà ARI không đổi.

### Normalized Mutual Information (NMI)

NMI đo lượng thông tin chung giữa partition dự đoán và partition tham chiếu sau chuẩn hóa. Giá trị cao hơn biểu thị hai cách phân chia chia sẻ nhiều thông tin hơn.

### Homogeneity, completeness và V-measure

- Homogeneity: mỗi cluster chủ yếu chứa điểm từ một lớp tham chiếu.
- Completeness: các điểm cùng lớp tham chiếu có được gom vào cùng cluster không.
- V-measure: trung bình điều hòa của homogeneity và completeness.

External metrics chỉ hợp lệ khi nhãn tham chiếu có ý nghĩa. Trong bài toán thực, nhãn có thể là category do con người đặt chứ không phải cấu trúc cụm tự nhiên duy nhất.

## 18. Không dùng nhãn tham chiếu để tuning không giám sát

Trong benchmark tổng hợp, có thể biết nhãn sinh dữ liệu. Nhưng nếu mục tiêu là mô phỏng bài toán clustering không giám sát, không nên thử hàng trăm hyperparameter rồi chọn cấu hình có ARI cao nhất mà vẫn tuyên bố đó là quy trình không giám sát.

Protocol rõ ràng:

1. Chọn cấu hình dựa trên thông tin được phép: giả định miền, internal criteria, stability hoặc validation không nhãn.
2. Khóa thuật toán và tham số.
3. Dùng nhãn tham chiếu để báo external metrics như một phép đánh giá cuối.

Nếu có nhãn một phần và mục tiêu là semi-supervised clustering, phải gọi đúng bài toán và mô tả cách nhãn được sử dụng.

## 19. Xử lý noise và coverage

DBSCAN, OPTICS và HDBSCAN có thể gán nhãn -1 cho điểm không thuộc cụm.

Điều này tạo ra một trade-off:

- Giữ nhiều điểm hơn có thể làm cụm kém thuần nhất.
- Loại nhiều điểm hơn có thể làm metric trên phần được gán đẹp hơn nhưng coverage giảm.

Nên báo ít nhất:

- Số cụm không tính noise.
- Tỷ lệ điểm được gán vào cụm (coverage).
- Tỷ lệ noise.
- Metric trên các điểm được gán.
- Quy tắc đánh giá các điểm bị loại.

Silhouette trên phần non-noise có thể hữu ích để mô tả cấu trúc các cụm được chấp nhận, nhưng không so sánh trực tiếp với thuật toán gán mọi điểm nếu không báo coverage. Một phương pháp có thể đạt silhouette cao bằng cách chỉ giữ lại phần dữ liệu dễ phân cụm.

ARI trên phần non-noise cũng có selection effect. Nếu dùng, hãy báo tỷ lệ giữ lại và nêu rõ ARI được tính trên subset nào. Không xem nhãn -1 như một cluster thông thường trừ khi noise thực sự là một lớp tham chiếu có ý nghĩa.

## 20. Stability của phân cụm

Clustering không có nhãn đích nên stability là một kiểm tra quan trọng:

1. Lấy nhiều subsamples từ cùng tập dữ liệu.
2. Fit lại thuật toán trên từng subsample.
3. So sánh partition trên các điểm chung giữa các subsamples.
4. Dùng ARI hoặc NMI để đo mức tương đồng.
5. Báo số cụm, tỷ lệ noise và biến động theo lần lặp.

ARI phù hợp để so partition vì không cần căn chỉnh tên cluster. Nếu một thuật toán tạo ra số cụm khác nhau giữa các lần chạy, điều đó cũng là thông tin quan trọng.

Stability cao không đảm bảo clustering có ý nghĩa. Một thuật toán có thể lặp lại một phân vùng sai lệch một cách ổn định. Cần kết hợp với domain validity và metric khác.

## 21. Chọn số cụm và hyperparameter

### Với K-Means

- Elbow/inertia curve.
- Silhouette trên validation không nhãn.
- Stability theo subsampling.
- Kiểm tra kích thước và khả năng diễn giải của cụm.

Elbow không phải lúc nào cũng rõ. Inertia luôn giảm khi tăng K, nên không chọn K chỉ vì inertia nhỏ nhất.

### Với GMM

- AIC/BIC trong cùng họ mô hình và cùng dữ liệu.
- Log-likelihood.
- Kiểm tra covariance và component size.
- Stability theo khởi tạo.

AIC/BIC không phải metric chung để so GMM với DBSCAN hoặc K-Means.

### Với DBSCAN

- K-distance plot để tìm vùng chuyển tiếp gợi ý eps.
- Thử một dải eps và min_samples có căn cứ.
- Theo dõi số cụm, noise rate, coverage và stability.

K-distance plot là heuristic, không thay thế đánh giá.

### Với Spectral và Hierarchical

- Chọn K hoặc ngưỡng cắt dựa trên mục tiêu.
- Kiểm tra số láng giềng/affinity và linkage.
- Theo dõi stability của graph hoặc dendrogram.

## 22. So sánh công bằng

Một benchmark công bằng cần tránh:

- Tuning một thuật toán kỹ hơn các thuật toán còn lại.
- Dùng nhãn thật để chọn tham số nhưng chỉ báo như unsupervised.
- Cho mỗi thuật toán một tập preprocessing khác nhau mà không giải thích.
- Đánh giá noise-aware methods trên subset dễ và bỏ qua coverage.
- So thời gian chạy trên phần cứng hoặc cấu hình khác nhau.

Một protocol có thể:

1. Tạo các dataset với cùng seed và lưu rõ generator.
2. Xác định preprocessing hợp lý cho từng dataset.
3. Định trước search budget cho từng thuật toán.
4. Tuning trên dữ liệu development hoặc criteria không dùng nhãn.
5. Khóa cấu hình.
6. Báo internal metrics, external metrics nếu có, coverage, stability và runtime.
7. Lặp lại trên seed/dataset size khác.

Không bắt buộc mọi thuật toán phải dùng cùng hyperparameter value. Công bằng nghĩa là cơ hội tuning và điều kiện đánh giá tương đương, không phải ép các tham số khác bản chất về cùng một con số.

## 23. Runtime và khả năng mở rộng

Chất lượng clustering không phải tiêu chí duy nhất:

- Fit time.
- Predict/assignment time cho dữ liệu mới.
- Peak memory.
- Khả năng xử lý incremental data.
- Khả năng tái sử dụng mô hình để gán điểm mới.
- Độ nhạy với số chiều và số lượng mẫu.

K-Means có thể chạy hiệu quả với dữ liệu lớn; Spectral và một số phương pháp hierarchical có thể tốn bộ nhớ do graph hoặc pairwise distances. DBSCAN phụ thuộc cấu trúc index và metric. OPTICS, HDBSCAN và BIRCH có trade-off riêng.

Đo runtime trên cùng phần cứng, cùng số thread và cùng cách tính thời gian. Tách thời gian preprocessing khỏi thời gian fit nếu muốn so riêng thuật toán; cũng nên báo end-to-end time khi đánh giá pipeline triển khai.

## 24. Ví dụ Python: tạo benchmark nhiều hình dạng

Ví dụ dùng scikit-learn để tạo các bộ dữ liệu có cấu trúc khác nhau. Nhãn y chỉ dùng để đánh giá bên ngoài sau khi clustering, không truyền vào thuật toán.

~~~python
import numpy as np
from sklearn.datasets import (
    make_blobs,
    make_moons,
    make_circles,
)

rng = np.random.default_rng(42)

# Compact, approximately spherical clusters.
X_blobs, y_blobs = make_blobs(
    n_samples=600,
    centers=3,
    cluster_std=0.55,
    random_state=42,
)

# Non-convex clusters.
X_moons, y_moons = make_moons(
    n_samples=600,
    noise=0.06,
    random_state=42,
)
X_circles, y_circles = make_circles(
    n_samples=600,
    factor=0.42,
    noise=0.045,
    random_state=42,
)

# Elongated clusters created by a linear transformation.
X_base, y_aniso = make_blobs(
    n_samples=600,
    centers=3,
    cluster_std=0.65,
    random_state=42,
)
transform = np.array([
    [0.65, -0.55],
    [-0.35, 0.85],
])
X_anisotropic = X_base @ transform

# Different cluster densities.
X_variable, y_variable = make_blobs(
    n_samples=[400, 400],
    centers=[(-2.0, 0.0), (2.0, 0.0)],
    cluster_std=[0.22, 0.85],
    random_state=42,
)

# Compact clusters with additional uniform outliers.
X_core, y_core = make_blobs(
    n_samples=500,
    centers=3,
    cluster_std=0.45,
    random_state=42,
)
X_outliers = rng.uniform(
    low=-7,
    high=7,
    size=(60, 2),
)
X_with_noise = np.vstack([X_core, X_outliers])
y_with_noise = np.concatenate([
    y_core,
    np.full(len(X_outliers), -1),
])

datasets = {
    "blobs": (X_blobs, y_blobs),
    "moons": (X_moons, y_moons),
    "circles": (X_circles, y_circles),
    "anisotropic": (X_anisotropic, y_aniso),
    "variable_density": (X_variable, y_variable),
    "blobs_with_outliers": (X_with_noise, y_with_noise),
}

for name, (X, y) in datasets.items():
    print(name, X.shape, np.unique(y, return_counts=True))
~~~

Các bộ dữ liệu có cùng số chiều nhưng khác hình dạng và mật độ. Với dữ liệu thực, cần tạo benchmark theo các cấu trúc quan sát được và các tình huống có ý nghĩa nghiệp vụ; không giả định một bộ synthetic benchmark đại diện cho mọi domain.

## 25. Ví dụ Python: chạy nhiều thuật toán và báo nhiều metric

Ví dụ dưới dùng K-Means, GMM, Agglomerative, Spectral, DBSCAN và OPTICS. Một số tham số density-based được đặt theo từng bộ dữ liệu để minh họa sự phụ thuộc vào scale; các giá trị này không phải cấu hình tối ưu chung.

~~~python
import time
import numpy as np
import pandas as pd

from sklearn.cluster import (
    KMeans,
    AgglomerativeClustering,
    SpectralClustering,
    DBSCAN,
    OPTICS,
)
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    adjusted_rand_score,
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score,
)

dbscan_eps = {
    "blobs": 0.30,
    "moons": 0.22,
    "circles": 0.18,
    "anisotropic": 0.25,
    "variable_density": 0.24,
    "blobs_with_outliers": 0.24,
}

# K values are metadata from the synthetic data generator, not inferred
# from y_true. This is an oracle-K benchmark for algorithms that require K.
known_k = {
    "blobs": 3,
    "moons": 2,
    "circles": 2,
    "anisotropic": 3,
    "variable_density": 2,
    "blobs_with_outliers": 3,
}

def make_clusterers(n_clusters, eps):
    return {
        "kmeans": KMeans(
            n_clusters=n_clusters,
            n_init=10,
            random_state=42,
        ),
        "gmm": GaussianMixture(
            n_components=n_clusters,
            covariance_type="full",
            n_init=5,
            random_state=42,
        ),
        "agglomerative_ward": AgglomerativeClustering(
            n_clusters=n_clusters,
            linkage="ward",
        ),
        "spectral": SpectralClustering(
            n_clusters=n_clusters,
            affinity="nearest_neighbors",
            n_neighbors=15,
            assign_labels="kmeans",
            random_state=42,
        ),
        "dbscan": DBSCAN(
            eps=eps,
            min_samples=8,
        ),
        "optics": OPTICS(
            min_samples=8,
            xi=0.05,
            min_cluster_size=0.05,
        ),
    }

rows = []

for dataset_name, (X, y_true) in datasets.items():
    X_scaled = StandardScaler().fit_transform(X)
    n_clusters_for_oracle_methods = known_k[dataset_name]

    for algorithm_name, algorithm in make_clusterers(
        n_clusters_for_oracle_methods,
        dbscan_eps[dataset_name],
    ).items():
        start = time.perf_counter()
        predicted = algorithm.fit_predict(X_scaled)
        elapsed = time.perf_counter() - start

        assigned = predicted != -1
        coverage = float(assigned.mean())

        # Silhouette/DB/CH are computed only on assigned points.
        labels_assigned = predicted[assigned]
        X_assigned = X_scaled[assigned]
        unique_assigned = np.unique(labels_assigned)
        valid_internal = (
            len(unique_assigned) >= 2
            and len(unique_assigned) < len(labels_assigned)
        )

        silhouette = np.nan
        davies_bouldin = np.nan
        calinski_harabasz = np.nan
        if valid_internal:
            silhouette = silhouette_score(
                X_assigned,
                labels_assigned,
            )
            davies_bouldin = davies_bouldin_score(
                X_assigned,
                labels_assigned,
            )
            calinski_harabasz = calinski_harabasz_score(
                X_assigned,
                labels_assigned,
            )

        # Exclude known synthetic outliers and points rejected as noise.
        # Report coverage separately because this ARI is selective.
        inlier_assigned = (y_true != -1) & assigned
        ari = np.nan
        if (
            inlier_assigned.sum() >= 2
            and len(np.unique(y_true[inlier_assigned])) >= 2
        ):
            ari = adjusted_rand_score(
                y_true[inlier_assigned],
                predicted[inlier_assigned],
            )

        rows.append({
            "dataset": dataset_name,
            "algorithm": algorithm_name,
            "n_clusters_found": len(set(predicted) - {-1}),
            "coverage": coverage,
            "noise_rate": 1.0 - coverage,
            "ari_on_assigned_inliers": ari,
            "silhouette_assigned": silhouette,
            "davies_bouldin_assigned": davies_bouldin,
            "calinski_harabasz_assigned": calinski_harabasz,
            "fit_seconds": elapsed,
        })

results = pd.DataFrame(rows)
print(results.sort_values(["dataset", "algorithm"]).to_string(index=False))
~~~

Lưu ý khi đọc bảng:

- K cho K-Means/GMM/Agglomerative/Spectral lấy từ cấu hình generator đã biết. Đây là oracle-K comparison để cô lập khả năng khôi phục hình dạng; không dùng nhãn y_true để chọn K. Trên dữ liệu thực, phải chọn K bằng quy trình không nhãn hoặc báo riêng kết quả khi K chưa biết.
- coverage và noise_rate cần được đọc cùng silhouette.
- ARI trong ví dụ được tính trên inlier được thuật toán gán cụm; đây là metric có chọn lọc, không so sánh độc lập với coverage.
- Với thuật toán không có noise label, coverage thường bằng 1 và các điểm ngoại lệ vẫn được gán vào cụm.
- Silhouette/DB/CH trên assigned points có thể ưu ái phương pháp loại bỏ điểm khó.
- Các tham số DBSCAN minh họa được chọn theo scale từng bộ dữ liệu; trong thực nghiệm thật cần có tuning protocol rõ ràng và không dùng nhãn tham chiếu để chọn.

## 26. Ví dụ Python: đo stability bằng repeated subsampling

Ví dụ dùng Adjusted Rand Index trên các điểm chung giữa từng cặp subsamples. ARI không yêu cầu tên cluster giữa hai lần chạy giống nhau.

~~~python
import numpy as np
from itertools import combinations
from sklearn.metrics import adjusted_rand_score
from sklearn.cluster import KMeans

def repeated_subsample_stability(
    X,
    make_clusterer,
    n_runs=20,
    sample_fraction=0.8,
    random_state=42,
):
    X = np.asarray(X)
    rng = np.random.default_rng(random_state)
    sample_size = max(2, int(len(X) * sample_fraction))
    runs = []

    for run_id in range(n_runs):
        indices = np.sort(
            rng.choice(
                len(X),
                size=sample_size,
                replace=False,
            )
        )
        labels = make_clusterer(run_id).fit_predict(X[indices])
        runs.append((indices, labels))

    pair_scores = []
    for (indices_a, labels_a), (indices_b, labels_b) in combinations(
        runs,
        2,
    ):
        common, pos_a, pos_b = np.intersect1d(
            indices_a,
            indices_b,
            return_indices=True,
        )
        if len(common) < 2:
            continue

        pair_scores.append(
            adjusted_rand_score(
                labels_a[pos_a],
                labels_b[pos_b],
            )
        )

    return {
        "pairwise_ari_mean": float(np.mean(pair_scores)),
        "pairwise_ari_std": float(np.std(pair_scores)),
        "n_comparisons": len(pair_scores),
    }

stability = repeated_subsample_stability(
    X_blobs,
    make_clusterer=lambda seed: KMeans(
        n_clusters=3,
        n_init=10,
        random_state=seed,
    ),
)
print(stability)
~~~

Ví dụ dùng K-Means để minh họa. Với DBSCAN hoặc OPTICS, cần báo thêm độ ổn định của noise rate và số cụm. Nếu dữ liệu có group hoặc thời gian, subsampling phải giữ cấu trúc phụ thuộc phù hợp thay vì lấy mẫu ngẫu nhiên từng hàng.

## 27. Cách diễn giải kết quả benchmark

Giả sử kết quả minh họa cho thấy:

- K-Means có silhouette tốt nhất trên blobs.
- Spectral và DBSCAN có ARI cao hơn trên moons/circles.
- DBSCAN loại nhiều điểm trong variable-density data.
- GMM hoạt động tốt trên cụm anisotropic.
- OPTICS tìm được cấu trúc ở nhiều mức mật độ nhưng runtime cao hơn.

Không nên kết luận thuật toán có điểm trung bình cao nhất là tốt nhất cho mọi ứng dụng. Hãy hỏi:

1. Hình dạng cụm nào phù hợp với dữ liệu thực?
2. Noise có phải cần loại khỏi cluster assignment hay phải gán vào một nhóm?
3. Cụm có cần giải thích bằng centroid hoặc phân phối không?
4. Số cụm có biết trước không?
5. Dữ liệu có cần gán điểm mới sau khi fit không?
6. Chi phí tính toán có đáp ứng vận hành không?
7. Kết quả có ổn định khi dữ liệu thay đổi nhẹ không?

## 28. Lựa chọn thuật toán theo cấu trúc

| Đặc điểm dữ liệu/mục tiêu | Thuật toán nên thử trước | Cần kiểm tra |
|---|---|---|
| Cụm compact, số cụm biết trước | K-Means | Scale, outlier, init |
| Cụm elip, muốn soft assignment | GMM | Covariance, BIC, convergence |
| Cần cấu trúc phân cấp | Agglomerative | Linkage, cut level, runtime |
| Cụm phi lồi, graph rõ | Spectral | Affinity, neighbors, memory |
| Cụm mật độ cao, có noise | DBSCAN | eps, min_samples, coverage |
| Mật độ thay đổi | OPTICS/HDBSCAN | Extraction, min cluster size |
| Dữ liệu lớn, cần tóm tắt | BIRCH hoặc MiniBatch K-Means | Mất chi tiết, incremental behavior |

Đây là danh sách khởi đầu để thử nghiệm, không phải quy tắc chọn tự động.

## 29. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Chỉ benchmark trên blobs | Không kiểm tra hình dạng phi lồi | Thêm moons, circles, anisotropic và variable density |
| Dùng một metric duy nhất | Metric có thiên hướng hình dạng cụm | Kết hợp internal, external, stability và domain review |
| Không scaling dữ liệu số | Feature lớn chi phối khoảng cách | Chọn preprocessing phù hợp đơn vị và semantics |
| Scaling mọi feature máy móc | Có thể làm đổi ý nghĩa khoảng cách | Chọn scaling theo domain |
| Dùng ARI để tuning bài toán unsupervised | Nhãn tham chiếu biến thành giám sát | Khóa cấu hình rồi mới báo external metric |
| Bỏ qua noise rate | Density method có thể chỉ giữ điểm dễ | Báo coverage và noise cùng metric |
| So silhouette trên subset mà không báo coverage | Kết quả có thể trông tốt giả tạo | Nêu rõ tập tính metric và coverage |
| Ép DBSCAN dùng cùng eps cho mọi dataset | Scale/mật độ khác nhau | Tuning theo protocol trên từng dataset |
| Dùng Ward với metric không phù hợp | Ward dựa trên within-cluster variance Euclidean | Tuân theo điều kiện linkage |
| Bỏ qua stability | Kết quả có thể thay đổi theo sample/seed | Repeated subsampling và ARI |
| Chỉ xem số cụm | Không đánh giá chất lượng hoặc ý nghĩa | Kiểm tra metric, size và domain validity |
| So runtime trên máy khác nhau | Điều kiện tính toán không công bằng | Cố định phần cứng, thread và protocol |
| Dùng GMM AIC/BIC để xếp DBSCAN | Các tiêu chí không cùng giả định | Chỉ dùng AIC/BIC trong họ likelihood phù hợp |
| Xem cluster label như lớp thật | Clustering không nhất thiết có ground truth duy nhất | Diễn giải theo mục tiêu và cấu trúc |

## 30. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Chọn thuật toán cho circles

Một tập dữ liệu có hai vòng tròn đồng tâm. K-Means tạo hai vùng chia gần theo đường thẳng, trong khi DBSCAN và Spectral tạo hai vòng.

1. Vì sao K-Means gặp khó?
2. Hai phương pháp còn lại đang khai thác cấu trúc nào?
3. Cần kiểm tra điều gì trước khi kết luận?

### Bài 2 — Mật độ khác nhau

DBSCAN tìm đúng cụm dày nhưng đánh dấu phần lớn cụm thưa là noise.

1. Vì sao một eps duy nhất gây khó?
2. OPTICS hoặc HDBSCAN có thể giúp gì?
3. Metric nào cần báo ngoài Silhouette?

### Bài 3 — Internal và external metrics

Một thuật toán có Silhouette cao nhưng ARI thấp trên dữ liệu tổng hợp.

Nêu các lý do có thể xảy ra và cách điều tra.

### Bài 4 — Noise handling

DBSCAN có Silhouette 0,72 trên 55% dữ liệu; K-Means có Silhouette 0,48 trên 100% dữ liệu.

Có thể kết luận DBSCAN tốt hơn không? Cần báo thêm gì?

### Bài 5 — Feature scaling

Một feature đo thu nhập theo triệu đồng, feature khác là tỷ lệ trong [0,1]. Vì sao khoảng cách Euclidean có thể bị chi phối? Có nên StandardScaler luôn luôn không?

### Bài 6 — Stability

Một thuật toán có ARI giữa các lần subsample chỉ 0,35 nhưng Silhouette cao.

Điều này gợi ý điều gì? Có thể kết luận thuật toán không hữu ích không?

### Bài 7 — Tuning không giám sát

Nhóm thử nhiều eps của DBSCAN và chọn giá trị có ARI cao nhất nhờ biết nhãn sinh dữ liệu, sau đó tuyên bố đây là kết quả unsupervised.

Vấn đề nằm ở đâu? Đề xuất protocol đúng hơn.

### Bài 8 — Chọn cho dữ liệu thực

Một dữ liệu khách hàng có hàng trăm feature, nhiều categorical và một số feature rất thưa.

Vì sao không nên chạy trực tiếp K-Means trên mã hóa số tùy ý? Hãy nêu các bước thiết kế biểu diễn và metric.

### Gợi ý tự đối chiếu

1. K-Means tối ưu khoảng cách đến centroid và tạo vùng Voronoi compact, không mô tả tự nhiên vòng đồng tâm. DBSCAN khai thác vùng mật độ; Spectral khai thác connectivity của graph. Cần kiểm tra scaling, tham số, stability và metric phù hợp.
2. Một eps toàn cục không thể đồng thời phù hợp vùng dày và thưa. OPTICS biểu diễn cấu trúc reachability nhiều mức; HDBSCAN trích xuất cụm ổn định theo mật độ. Báo số cụm, coverage/noise, stability và runtime.
3. Silhouette có thể ưu ái compact clusters trong khi cấu trúc thật phi lồi; ARI thấp có thể do thuật toán chia khác ground truth hoặc số cụm không phù hợp. Vẽ dữ liệu, kiểm tra nhãn generator, metric và partition.
4. Chưa thể kết luận. DBSCAN chỉ tính trên phần được gán, có thể bỏ 45% điểm khó. Báo coverage, noise rate, ARI/metric trên subset xác định rõ và chất lượng phần bị loại.
5. Thu nhập có scale lớn nên chi phối Euclidean distance. StandardScaler có thể hữu ích nhưng cần xét skew, outliers, semantics, categorical và feature sparse; cân nhắc RobustScaler, Gower, cosine hoặc biểu diễn phù hợp.
6. Kết quả nhạy với mẫu hoặc seed dù một lần phân cụm trông compact. Kiểm tra số cụm, noise, sample size và domain validity; chưa thể kết luận không hữu ích nhưng cần xem stability là rủi ro.
7. ARI đã được dùng để chọn hyperparameter nên nhãn tham chiếu tham gia tuning. Chọn tham số bằng protocol không nhãn hoặc domain constraints, khóa cấu hình rồi báo ARI cuối.
8. Mã hóa category thành số tùy ý tạo khoảng cách giả. Cần xử lý missing, encoding theo semantics, chọn metric hỗn hợp hoặc embedding phù hợp, giảm chiều nếu có căn cứ và kiểm tra stability/cluster validity.

## 31. Checklist so sánh thuật toán phân cụm

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Objective | “Cụm” được định nghĩa theo centroid, density, distribution hay connectivity? |
| Shapes | Benchmark có blobs, anisotropic, moons, circles và variable density không? |
| Noise | Có kiểm tra outliers và báo noise/coverage không? |
| Preprocessing | Scale và encoding có phản ánh semantics không? |
| Distance | Metric khoảng cách có phù hợp không? |
| Hyperparameters | Search budget và quy tắc tuning có công bằng không? |
| Internal metrics | Có Silhouette/DB/CH và nêu giới hạn không? |
| External metrics | Chỉ dùng khi có nhãn tham chiếu và sau khi khóa cấu hình? |
| Stability | Có repeated subsampling và partition agreement không? |
| Cluster structure | Có báo số cụm, kích thước và hình dạng không? |
| Noise handling | Metric trên assigned points có đi cùng coverage không? |
| Runtime | Phần cứng, thread và timing protocol có nhất quán không? |
| Scalability | Có kiểm tra số điểm/số chiều lớn hơn không? |
| Interpretability | Cụm có giải thích được theo nghiệp vụ không? |
| Reproducibility | Có lưu seed, preprocessing, tham số và phiên bản thư viện không? |

**Ghi nhớ:** So sánh thuật toán phân cụm phải bắt đầu từ định nghĩa cụm và hình dạng dữ liệu. K-Means phù hợp với cụm compact; GMM mô hình hóa các Gaussian components; hierarchical tạo cấu trúc phân cấp; spectral khai thác graph connectivity; DBSCAN/OPTICS/HDBSCAN khai thác mật độ và có thể nhận diện noise. Dùng nhiều dataset, nhiều metric, báo coverage và stability, rồi chọn phương pháp theo mục tiêu, khả năng mở rộng và ý nghĩa nghiệp vụ thay vì một điểm số duy nhất.
