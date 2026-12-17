# So sánh thuật toán theo hình dạng cụm, nhiễu và chi phí

## 1. Vì sao phải so sánh thuật toán phân cụm theo nhiều tiêu chí?

Phân cụm (*clustering*) là bài toán học không giám sát: ta muốn nhóm các điểm dữ liệu sao cho những điểm trong cùng nhóm có mức độ tương đồng cao hơn so với những điểm thuộc nhóm khác. Khác với phân loại có giám sát, dữ liệu thường không có nhãn đúng để cho biết trước mỗi điểm thuộc cụm nào.

Không có một thuật toán phân cụm tốt nhất cho mọi dữ liệu. Các thuật toán khác nhau dựa trên những giả định khác nhau về cấu trúc cụm:

- Một số thuật toán tìm các cụm gần hình cầu, có kích thước hoặc mật độ tương đối tương đương.
- Một số thuật toán mô tả cụm bằng phân phối xác suất, cho phép cụm có dạng elip và chồng lấn.
- Một số thuật toán tìm vùng có mật độ điểm cao, có thể phát hiện cụm cong hoặc hình dạng bất kỳ.
- Một số thuật toán xây dựng cây phân cấp hoặc đồ thị lân cận để mô tả cấu trúc phức tạp.

Khả năng xử lý **nhiễu** cũng khác nhau. K-means thường gán mọi điểm vào một cụm, kể cả điểm ngoại lai. DBSCAN có thể đánh dấu một số điểm là nhiễu. Phân cụm phân cấp và spectral clustering thường vẫn gán mọi điểm vào một nhóm nếu ta yêu cầu cắt thành một số cụm cố định.

Chi phí tính toán là tiêu chí thứ ba. Một thuật toán có thể mô tả hình dạng cụm tốt nhưng cần bộ nhớ bậc hai theo số mẫu hoặc thời gian phân rã ma trận lớn. Khi dữ liệu có hàng triệu điểm, chi phí này có thể khiến thuật toán không khả thi.

Trong mô-đun **AI_MACHINE_LEARNING**, việc chuyển bài toán thực tế thành bài toán học máy còn đòi hỏi chuẩn bị dữ liệu, xây dựng đặc trưng, so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Với phân cụm, điều đó có nghĩa là cần chọn thuật toán dựa trên cấu trúc dữ liệu, ý nghĩa của nhiễu, quy mô dữ liệu và mục tiêu sử dụng cụm sau khi học.

Sau bài học, bạn có thể:

- Giải thích vì sao K-means phù hợp với cụm gọn, còn DBSCAN có thể tìm cụm cong.
- So sánh K-means, MiniBatchKMeans, Gaussian Mixture Model, DBSCAN, HDBSCAN, OPTICS, phân cụm phân cấp và spectral clustering.
- Phân biệt điểm thuộc cụm với điểm nhiễu hoặc ngoại lai.
- Ước lượng chi phí thời gian và bộ nhớ ở mức khái quát.
- Chọn metric khoảng cách, bước chuẩn hóa và tham số phù hợp.
- Đánh giá kết quả bằng metric nội bộ, metric có nhãn chuẩn và độ ổn định.
- Thiết kế thí nghiệm so sánh thuật toán trên cùng dữ liệu.

## 2. Ba trục chính khi lựa chọn thuật toán

### 2.1. Hình dạng và cấu trúc cụm

Cần quan sát hình học của dữ liệu sau khi biểu diễn bằng các đặc trưng phù hợp:

- **Cụm lồi, gọn, gần hình cầu:** khoảng cách Euclidean tới tâm cụm thường mô tả được cấu trúc.
- **Cụm elip:** các hướng có phương sai khác nhau; mô hình phân phối với ma trận hiệp phương sai có thể phù hợp.
- **Cụm cong hoặc không lồi:** các điểm nối với nhau qua vùng mật độ cao nhưng không nhất thiết gần tâm hình học.
- **Cụm có mật độ khác nhau:** một nhóm rất dày, nhóm khác thưa; ngưỡng mật độ cố định có thể khó xử lý.
- **Cụm phân cấp:** dữ liệu có thể gồm nhóm lớn, trong đó có các nhóm con.
- **Cụm chồng lấn:** ranh giới không rõ; gán nhãn cứng có thể che giấu sự không chắc chắn.

Hình dạng quan sát được phụ thuộc vào cách đo khoảng cách. Cùng một tập dữ liệu có thể tạo cấu trúc cụm khác nhau nếu dùng Euclidean, Manhattan hoặc cosine.

### 2.2. Nhiễu và ngoại lai

Cần phân biệt:

- **Nhiễu đo lường:** sai số do thiết bị, quy trình thu thập hoặc nhập liệu.
- **Ngoại lai:** điểm khác biệt đáng kể so với phần lớn dữ liệu; có thể là lỗi hoặc một trường hợp hiếm có giá trị.
- **Điểm thuộc vùng chuyển tiếp:** điểm nằm giữa hai cụm hoặc ở rìa cụm, không nhất thiết là nhiễu.
- **Nhóm nhỏ nhưng có ý nghĩa:** một phân khúc hiếm có thể bị thuật toán mật độ đánh dấu thành nhiễu nếu tham số không phù hợp.

Không phải điểm xa tâm cụm nào cũng cần loại bỏ. Trong phát hiện gian lận, bảo trì dự đoán hoặc giám sát sự cố, các điểm hiếm có thể chính là đối tượng cần tìm.

### 2.3. Chi phí tính toán

Chi phí phụ thuộc vào:

- Số mẫu \(n\).
- Số đặc trưng \(d\).
- Số cụm \(k\).
- Số vòng lặp hoặc số mức phân cấp.
- Cấu trúc dữ liệu lân cận và metric.
- Mật độ dữ liệu, số chiều và cấu hình phần cứng.

Khi so sánh, không chỉ đếm số cụm hoặc số tham số. Cần đo thời gian fit, thời gian dự đoán nếu có, bộ nhớ, tỷ lệ điểm nhiễu và độ ổn định khi thay đổi mẫu hoặc tham số.

## 3. K-means: cụm gọn quanh tâm

### 3.1. Nguyên lý

K-means chia dữ liệu thành \(k\) cụm. Mỗi cụm được đại diện bởi một tâm (*centroid*) là trung bình các điểm thuộc cụm đó. Thuật toán tối thiểu hóa tổng bình phương khoảng cách từ điểm đến tâm cụm:

\[
\boxed{
J=\sum_{i=1}^{n}\|x_i-\mu_{c_i}\|_2^2
}
\]

Trong đó:

- \(x_i\) là điểm dữ liệu thứ \(i\).
- \(c_i\) là cụm được gán cho điểm \(i\).
- \(\mu_{c_i}\) là tâm của cụm chứa điểm đó.

Một vòng lặp cơ bản gồm:

1. Khởi tạo \(k\) tâm.
2. Gán mỗi điểm vào tâm gần nhất.
3. Tính lại tâm bằng trung bình các điểm trong cụm.
4. Lặp lại đến khi hội tụ hoặc đạt giới hạn vòng lặp.

### 3.2. Hình dạng cụm phù hợp

K-means hoạt động tốt khi cụm:

- Tương đối gọn và gần hình cầu trong không gian metric đang dùng.
- Có kích thước và mật độ không quá chênh lệch.
- Có thể phân tách tương đối rõ bằng ranh giới gần với các vùng Voronoi quanh tâm.

K-means có thể thất bại với hai cụm hình trăng lưỡi liềm, vòng đồng tâm hoặc cụm kéo dài theo các hướng khác nhau. Một cụm cong có thể bị chia thành nhiều phần vì mỗi điểm chỉ được gán theo tâm gần nhất.

### 3.3. Nhiễu

K-means không có nhãn nhiễu riêng. Mọi điểm đều được gán vào một trong \(k\) cụm. Điểm ngoại lai có thể kéo tâm cụm về phía nó, làm thay đổi ranh giới và ảnh hưởng các điểm bình thường.

Nếu dữ liệu có nhiều ngoại lai, có thể:

- Kiểm tra và xử lý lỗi dữ liệu trước khi phân cụm.
- Dùng RobustScaler hoặc biến đổi phù hợp.
- Thử K-medoids, nơi đại diện cụm là một điểm dữ liệu thực.
- Dùng thuật toán mật độ nếu mục tiêu là nhận diện vùng thưa.
- Phân tích khoảng cách từ điểm đến tâm sau khi fit để gắn cờ ứng viên ngoại lai, nhưng không tự động xem đó là nhiễu chắc chắn.

### 3.4. Chi phí

Một vòng lặp gán cụm thường cần khoảng \(O(nkd)\) phép tính. Với \(I\) vòng lặp, chi phí xấp xỉ:

\[
O(Inkd).
\]

Bộ nhớ thường gần \(O(nd+kd+n)\) nếu lưu dữ liệu, tâm và nhãn. K-means thường mở rộng tốt khi \(k\), \(d\) và số vòng lặp ở mức phù hợp.

### 3.5. Khi nào nên dùng?

- Cần baseline nhanh.
- Dữ liệu có cụm gọn, tương đối đồng đều.
- Số cụm \(k\) có thể ước lượng hoặc lựa chọn bằng validation nội bộ.
- Cần gán cụm cho điểm mới nhanh bằng cách tìm tâm gần nhất.

## 4. MiniBatchKMeans: K-means cho dữ liệu lớn

MiniBatchKMeans cập nhật tâm cụm bằng các batch nhỏ thay vì quét toàn bộ dữ liệu trong mỗi vòng lặp. Cách này thường giảm thời gian và chi phí bộ nhớ trong quá trình cập nhật, đổi lại nghiệm có thể kém chính xác hơn K-means chạy trên toàn bộ dữ liệu.

### 4.1. Hình dạng cụm và nhiễu

MiniBatchKMeans giữ các giả định hình học cơ bản của K-means:

- Phù hợp với cụm gọn, gần hình cầu theo metric sử dụng.
- Không tự phát hiện nhiễu.
- Mọi điểm vẫn được gán vào một cụm.
- Điểm ngoại lai vẫn có thể ảnh hưởng đến tâm, dù mức ảnh hưởng phụ thuộc batch và lịch cập nhật.

### 4.2. Chi phí

Chi phí cập nhật mỗi batch thường tỷ lệ với kích thước batch, số tâm và số chiều. Tổng chi phí phụ thuộc số batch, số vòng lặp và chiến lược dừng. Đây là lựa chọn đáng thử khi dữ liệu lớn đến mức K-means đầy đủ tốn thời gian.

### 4.3. Khi nào nên dùng?

- Số mẫu rất lớn.
- Cần cập nhật cụm theo batch.
- Chấp nhận nghiệm xấp xỉ.
- Dữ liệu phù hợp với giả định hình học của K-means.

## 5. Gaussian Mixture Model: cụm theo phân phối xác suất

### 5.1. Nguyên lý

Gaussian Mixture Model (GMM) giả định dữ liệu được sinh ra từ hỗn hợp \(k\) phân phối Gaussian:

\[
p(x)=\sum_{j=1}^{k}\pi_j
\mathcal{N}(x\mid\mu_j,\Sigma_j),
\]

trong đó:

- \(\pi_j\) là trọng số của thành phần \(j\), tổng các trọng số bằng 1.
- \(\mu_j\) là vector trung bình.
- \(\Sigma_j\) là ma trận hiệp phương sai.

GMM thường được ước lượng bằng thuật toán Expectation-Maximization (EM):

- **E-step:** tính xác suất mỗi điểm thuộc từng thành phần, gọi là responsibility.
- **M-step:** cập nhật trọng số, trung bình và hiệp phương sai dựa trên responsibility.

### 5.2. Hình dạng cụm phù hợp

GMM có thể mô tả cụm dạng elip và có phương sai khác nhau theo từng hướng. Với full covariance, mỗi thành phần có ma trận hiệp phương sai riêng; với diagonal hoặc spherical covariance, cấu trúc bị ràng buộc hơn nhưng tính toán nhẹ hơn.

GMM phù hợp khi:

- Dữ liệu có thể mô tả tương đối tốt bằng hỗn hợp Gaussian.
- Cụm có dạng elip.
- Cần xác suất mềm thay vì nhãn cứng.
- Các cụm có thể chồng lấn.

GMM không tự mô tả tốt mọi cụm cong hoặc hình dạng bất kỳ. Tăng số thành phần có thể xấp xỉ cấu trúc phức tạp hơn nhưng cũng tăng nguy cơ overfit và chi phí.

### 5.3. Nhiễu

GMM cơ bản không có thành phần nhiễu riêng. Mỗi điểm nhận responsibility trên các Gaussian và thường được gán vào thành phần có xác suất hậu nghiệm lớn nhất.

Điểm ngoại lai có thể làm thay đổi trung bình hoặc hiệp phương sai. Có thể bổ sung thành phần phân phối rộng hoặc dùng mô hình hỗn hợp robust, nhưng đó là thay đổi mô hình cần được kiểm định riêng.

### 5.4. Chi phí

Với \(I\) vòng EM, \(n\) mẫu, \(k\) thành phần và \(d\) chiều, full covariance thường tốn nhiều hơn đáng kể so với K-means. Chi phí mỗi vòng phụ thuộc phép tính ma trận; một mô tả khái quát thường là bậc \(O(nkd^2+kd^3)\) cho các phép tính full covariance, chưa kể các tối ưu triển khai.

- Full covariance linh hoạt nhất nhưng tốn bộ nhớ và thời gian.
- Diagonal covariance thường rẻ hơn, xấp xỉ tuyến tính theo \(d\) cho mỗi thành phần và mẫu.
- Spherical covariance có cấu trúc đơn giản nhất.

### 5.5. Khi nào nên dùng?

- Cụm có dạng elip.
- Cần xác suất thành viên cụm.
- Muốn so sánh mô hình bằng AIC/BIC.
- Có thể chấp nhận giả định Gaussian và chi phí EM.

## 6. DBSCAN: cụm theo mật độ và nhận diện nhiễu

### 6.1. Nguyên lý

DBSCAN (*Density-Based Spatial Clustering of Applications with Noise*) xác định cụm dựa trên vùng có mật độ điểm đủ cao.

Hai tham số quan trọng:

- **eps:** bán kính lân cận.
- **min_samples:** số điểm tối thiểu trong vùng lân cận để một điểm được xem là core point theo định nghĩa của thuật toán.

Các khái niệm:

- **Core point:** có đủ số điểm trong vùng lân cận eps.
- **Border point:** không đủ mật độ để là core nhưng nằm trong vùng lân cận của core point.
- **Noise point:** không thuộc cụm mật độ nào theo quy tắc DBSCAN.

Thuật toán mở rộng cụm từ các core point qua quan hệ mật độ liên thông.

### 6.2. Hình dạng cụm phù hợp

DBSCAN có thể tìm cụm không lồi, cong hoặc có hình dạng phức tạp, miễn là các điểm trong cụm được nối với nhau qua vùng mật độ đủ cao.

Đây là ưu điểm lớn so với K-means. Hai cụm hình trăng lưỡi liềm có thể được DBSCAN nhận diện tốt nếu eps và min_samples phù hợp.

### 6.3. Nhiễu

DBSCAN có cơ chế gắn nhãn nhiễu trực tiếp. Điểm không thuộc vùng mật độ nào được gán nhãn -1 trong nhiều thư viện.

Tuy nhiên:

- Một cụm nhỏ có thể bị xem là nhiễu nếu min_samples quá lớn.
- Điểm rìa có thể thay đổi nhãn khi eps thay đổi.
- Một eps duy nhất khó phù hợp nếu các cụm có mật độ rất khác nhau.
- Ở không gian nhiều chiều, khoảng cách có thể kém phân biệt và việc tìm láng giềng khó hơn.

### 6.4. Chi phí

DBSCAN cần truy vấn vùng lân cận. Trong không gian thấp chiều và với cấu trúc chỉ mục phù hợp, truy vấn có thể hiệu quả; trường hợp xấu có thể tiến tới \(O(n^2)\). Bộ nhớ phụ thuộc cách lưu danh sách láng giềng và có thể tăng mạnh khi eps lớn khiến mỗi điểm có rất nhiều hàng xóm.

Với một số triển khai như scikit-learn, truy vấn láng giềng được thực hiện theo lô và có thể tiêu tốn bộ nhớ đáng kể khi dữ liệu dày. Cần kiểm tra cả thời gian lẫn bộ nhớ trên quy mô gần với dữ liệu triển khai.

### 6.5. Khi nào nên dùng?

- Cụm có hình dạng bất kỳ.
- Có nhiễu hoặc ngoại lai cần đánh dấu.
- Số cụm chưa biết trước.
- Mật độ các cụm tương đối tương thích với một ngưỡng eps chung.
- Số chiều và metric cho phép tìm láng giềng có ý nghĩa.

## 7. HDBSCAN và OPTICS: xử lý nhiều mức mật độ

### 7.1. HDBSCAN

HDBSCAN (*Hierarchical DBSCAN*) mở rộng cách tiếp cận mật độ bằng cách xây dựng cấu trúc phân cấp trên nhiều mức khoảng cách hoặc mật độ, sau đó chọn các cụm có độ ổn định cao.

Điểm mạnh:

- Có thể xử lý tốt hơn DBSCAN khi các cụm có mật độ khác nhau.
- Có thể đánh dấu điểm không thuộc cụm ổn định thành nhiễu.
- Không cần chọn một eps duy nhất theo cách DBSCAN truyền thống.
- Có thể cung cấp thông tin về độ bền hoặc mức thành viên cụm tùy thư viện.

Các tham số thường quan tâm gồm min_cluster_size và min_samples. HDBSCAN vẫn cần chọn tham số; nó không tự loại bỏ mọi vấn đề chọn mật độ.

Chi phí phụ thuộc implementation, metric, cấu trúc láng giềng và số chiều. Việc xây dựng cây hoặc cấu trúc phân cấp có thể tiêu tốn bộ nhớ đáng kể. Không nên kết luận HDBSCAN luôn nhanh hơn hoặc chậm hơn DBSCAN nếu chưa đo trên dữ liệu thực.

### 7.2. OPTICS

OPTICS (*Ordering Points To Identify the Clustering Structure*) tạo thứ tự các điểm dựa trên khả năng tiếp cận theo mật độ và xây dựng reachability plot. Từ cấu trúc này, ta có thể trích xuất cụm ở nhiều mức mật độ.

Ưu điểm:

- Hỗ trợ khám phá cấu trúc mật độ đa mức.
- Có thể hữu ích khi DBSCAN với một eps duy nhất không mô tả tốt dữ liệu.
- Có thể quan sát điểm có reachability lớn như vùng phân tách hoặc ứng viên nhiễu.

Hạn chế:

- Cần diễn giải reachability plot và chọn cách trích xuất cụm.
- Thời gian và bộ nhớ phụ thuộc implementation; một số triển khai có chi phí bậc hai theo số mẫu.
- Kết quả không tự động là một phân hoạch duy nhất nếu chưa chọn quy tắc trích xuất.

### 7.3. So sánh DBSCAN, HDBSCAN và OPTICS

| Tiêu chí | DBSCAN | HDBSCAN | OPTICS |
| --- | --- | --- | --- |
| Cơ sở | Mật độ tại eps | Phân cấp mật độ và độ ổn định | Thứ tự reachability |
| Hình dạng cụm | Bất kỳ nếu liên thông mật độ | Bất kỳ nếu ổn định theo cấu trúc mật độ | Bất kỳ theo cấu trúc mật độ |
| Mật độ thay đổi | Khó nếu chênh lệch lớn | Thường linh hoạt hơn | Có thể khám phá nhiều mức |
| Nhận diện nhiễu | Có | Có | Có thể trích xuất điểm không thuộc cụm |
| Tham số quan trọng | eps, min_samples | min_cluster_size, min_samples | min_samples, max_eps và cách trích xuất |
| Độ phức tạp thực tế | Phụ thuộc truy vấn láng giềng | Phụ thuộc cây/cấu trúc phân cấp | Có thể cao, tùy implementation |
| Điểm cần lưu ý | Chọn eps nhạy | Chọn kích thước cụm và độ ổn định | Cần đọc reachability và trích xuất cụm |

## 8. Phân cụm phân cấp (Hierarchical Clustering)

### 8.1. Ý tưởng

Phân cụm phân cấp thường dùng cách tiếp cận bottom-up (*agglomerative*):

1. Ban đầu mỗi điểm là một cụm riêng.
2. Tính khoảng cách giữa các cụm.
3. Gộp hai cụm gần nhau nhất theo tiêu chí linkage.
4. Lặp lại cho đến khi đạt số cụm hoặc cấu trúc dừng.

Kết quả có thể biểu diễn bằng dendrogram. Cắt dendrogram ở một mức nhất định sẽ tạo ra phân hoạch cụm.

### 8.2. Linkage quyết định hình dạng

- **Ward:** chọn phép gộp làm tăng tổng phương sai trong cụm ít nhất; thường tạo cụm gọn, tương đối cầu.
- **Complete:** khoảng cách hai cụm dựa trên cặp điểm xa nhất; thường tạo cụm nhỏ gọn nhưng có thể nhạy với ngoại lai.
- **Average:** dùng khoảng cách trung bình giữa các cặp điểm; là lựa chọn trung gian.
- **Single:** dùng khoảng cách nhỏ nhất giữa hai cụm; có thể nối các cấu trúc dài hoặc cong, nhưng dễ gặp hiệu ứng chaining khi một chuỗi điểm nối các cụm.

Ward thường yêu cầu khoảng cách Euclidean trong các triển khai phổ biến. Cần kiểm tra tương thích giữa linkage và metric trước khi chạy.

### 8.3. Nhiễu

Agglomerative clustering cơ bản thường gán mọi điểm vào một cụm khi ta cắt thành số cụm cố định. Nó không có cơ chế noise label chuyên biệt như DBSCAN.

Ngoại lai có thể tạo thành nhánh riêng ở mức gộp muộn, nhưng thuật toán vẫn xem đó là một cụm nếu ta yêu cầu phân hoạch đầy đủ. Dendrogram có thể giúp nhận diện điểm hoặc nhóm tách biệt, nhưng việc gắn nhãn nhiễu cần một quy tắc bổ sung.

### 8.4. Chi phí

Nhiều cách triển khai phân cụm phân cấp cần bộ nhớ bậc \(O(n^2)\) để lưu hoặc cập nhật khoảng cách giữa các cặp điểm. Thời gian phụ thuộc linkage, cấu trúc dữ liệu và implementation; thường tăng nhanh khi n lớn. Các ràng buộc connectivity hoặc thuật toán tối ưu có thể giảm chi phí trong một số trường hợp.

### 8.5. Khi nào nên dùng?

- Muốn khám phá cấu trúc nhóm lớn và nhóm con.
- Quy mô dữ liệu vừa phải.
- Cần dendrogram để giải thích các mức gộp.
- Muốn thử nhiều số cụm bằng cách cắt cùng một cấu trúc phân cấp.
- Chấp nhận phải bổ sung bước xử lý ngoại lai nếu cần nhãn nhiễu.

## 9. Spectral Clustering: cụm qua đồ thị tương đồng

### 9.1. Ý tưởng

Spectral clustering chuyển dữ liệu thành đồ thị:

- Mỗi điểm là một nút.
- Cạnh biểu diễn mức độ tương đồng giữa hai điểm.
- Ma trận affinity mô tả trọng số cạnh.

Thuật toán xây dựng graph Laplacian, lấy các vector riêng của ma trận liên quan rồi dùng chúng làm biểu diễn mới để phân cụm, thường bằng K-means.

### 9.2. Hình dạng cụm

Vì dựa trên đồ thị tương đồng, spectral clustering có thể tìm cấu trúc không lồi như vòng hoặc hai nửa mặt trăng nếu affinity graph nối đúng các điểm trong cùng cụm và không nối quá mạnh giữa các cụm.

Kết quả phụ thuộc mạnh vào cách xây graph:

- k-nearest neighbors graph.
- RBF affinity.
- Số láng giềng.
- Tham số độ rộng kernel.

Nếu graph quá thưa, cụm có thể bị tách rời sai. Nếu graph quá dày, các cụm có thể bị nối thành một thành phần lớn.

### 9.3. Nhiễu

Spectral clustering thông thường không có noise label chuyên biệt. Khi yêu cầu \(k\) cụm, các điểm thường được gán vào một trong \(k\) cụm. Điểm ngoại lai có thể làm graph mất ổn định hoặc tạo thành nút ít liên kết.

Có thể tiền xử lý hoặc xây graph có quy tắc loại bỏ nút yếu, nhưng đó là bước bổ sung chứ không phải khả năng noise handling mặc định.

### 9.4. Chi phí

Với affinity matrix dày, bộ nhớ có thể ở mức \(O(n^2)\), còn phân rã trị riêng có thể tiến gần \(O(n^3)\) trong trường hợp tổng quát. Các phương pháp sparse graph và eigensolver lặp có thể giảm chi phí, nhưng việc xây dựng graph vẫn là một phần đáng kể.

### 9.5. Khi nào nên dùng?

- Cụm có cấu trúc phi lồi.
- Có thể xây dựng affinity graph có ý nghĩa.
- Số mẫu vừa phải hoặc có cách xấp xỉ sparse phù hợp.
- Muốn tận dụng quan hệ lân cận thay vì chỉ khoảng cách tới tâm.

## 10. Bảng so sánh tổng hợp

| Thuật toán | Hình dạng cụm phù hợp | Xử lý nhiễu | Số cụm | Chi phí khái quát |
| --- | --- | --- | --- | --- |
| K-means | Gọn, gần cầu, tương đối đồng đều | Không; mọi điểm được gán | Cần chọn k | \(O(Inkd)\) |
| MiniBatchKMeans | Như K-means | Không; mọi điểm được gán | Cần chọn k | Cập nhật theo batch, thường nhanh hơn |
| GMM | Elip, chồng lấn theo phân phối Gaussian | Không mặc định | Cần chọn số thành phần | EM; full covariance tốn ma trận |
| DBSCAN | Bất kỳ nếu liên thông mật độ | Có, gán noise | Không cần biết trước | Truy vấn láng giềng, xấu nhất có thể \(O(n^2)\) |
| HDBSCAN | Bất kỳ, hỗ trợ mật độ thay đổi tốt hơn | Có | Không cần cố định trước | Phụ thuộc cấu trúc phân cấp |
| OPTICS | Bất kỳ theo cấu trúc mật độ | Có thể trích xuất noise | Trích xuất từ reachability | Có thể cao, tùy implementation |
| Agglomerative | Phụ thuộc linkage; Ward thường gọn | Không mặc định | Có thể cắt dendrogram | Thường cần \(O(n^2)\) bộ nhớ |
| Spectral | Phi lồi nếu graph tốt | Không mặc định | Thường cần chọn k | Graph và eigen decomposition tốn kém |

Bảng này là định hướng, không phải cam kết hiệu năng. Cùng một thuật toán có thể thay đổi chi phí đáng kể theo metric, cấu trúc dữ liệu, thư viện, phiên bản và tham số.

## 11. Tiền xử lý và metric khoảng cách

### 11.1. Chuẩn hóa đặc trưng

Các thuật toán dựa trên khoảng cách rất nhạy với thang đo. Giả sử một tập dữ liệu có:

- Thu nhập tính bằng triệu đồng, từ 0 đến 500.
- Số lần mua, từ 0 đến 20.
- Tỷ lệ truy cập, từ 0 đến 1.

Nếu dùng Euclidean trực tiếp, thu nhập có thể chi phối khoảng cách chỉ vì đơn vị đo lớn hơn.

Standardization:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}
\]

đưa đặc trưng về thang đo dựa trên trung bình và độ lệch chuẩn. Nếu có ngoại lai mạnh, RobustScaler dựa trên median và quantile có thể đáng thử.

Không nên chuẩn hóa máy móc mọi đặc trưng. Cần hiểu đơn vị, phân phối, biến nhị phân và mục tiêu khoảng cách.

### 11.2. Chọn metric

- **Euclidean:** phổ biến cho K-means, GMM và nhiều thuật toán hình học.
- **Manhattan:** có thể phù hợp khi muốn giảm ảnh hưởng của chênh lệch lớn theo từng chiều.
- **Cosine distance:** hữu ích cho vector văn bản hoặc biểu diễn thưa khi hướng quan trọng hơn độ lớn.
- **Haversine:** phù hợp với tọa độ địa lý khi dữ liệu được biểu diễn đúng đơn vị góc.
- **Gower:** có thể hỗ trợ dữ liệu hỗn hợp số và phân loại trong một số quy trình phân cụm.

Metric phải phù hợp với cách diễn giải “hai mẫu giống nhau”. Chọn thuật toán trước rồi dùng metric mặc định mà không kiểm tra có thể tạo cụm không có ý nghĩa nghiệp vụ.

### 11.3. Dữ liệu phân loại và hỗn hợp

K-means với Euclidean không phù hợp trực tiếp cho category được mã hóa số tùy tiện. Ví dụ, mã hóa thành phố A=1, B=2, C=3 tạo ra thứ tự và khoảng cách giả.

Có thể cân nhắc:

- One-hot encoding kết hợp metric phù hợp, nhưng cần hiểu ảnh hưởng của số cột.
- Gower distance cho dữ liệu hỗn hợp.
- K-modes cho dữ liệu phân loại.
- K-prototypes cho dữ liệu gồm cả số và phân loại.
- Embedding học được nếu có quy trình biểu diễn phù hợp.

### 11.4. Số chiều cao

Trong không gian nhiều chiều, khoảng cách giữa các điểm có thể trở nên ít phân biệt. Điều này ảnh hưởng mạnh đến DBSCAN, OPTICS, HDBSCAN và spectral clustering dựa trên lân cận.

Có thể thử:

- Chọn đặc trưng có ý nghĩa.
- Giảm chiều bằng PCA hoặc embedding phù hợp.
- Kiểm tra cấu trúc lân cận sau giảm chiều.
- So sánh kết quả trước và sau giảm chiều.
- Tránh diễn giải trực tiếp tọa độ PCA như đặc trưng nghiệp vụ ban đầu.

## 12. Đánh giá chất lượng cụm

### 12.1. Silhouette score

Silhouette đo mức gần của một điểm với cụm của nó so với cụm lân cận gần nhất:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))},
\]

trong đó:

- \(a(i)\) là khoảng cách trung bình từ điểm \(i\) tới các điểm cùng cụm.
- \(b(i)\) là khoảng cách trung bình nhỏ nhất từ điểm \(i\) tới một cụm khác.

Giá trị gần 1 thường cho thấy điểm nằm rõ trong cụm; gần 0 là gần ranh giới; âm có thể cho thấy điểm gần cụm khác hơn cụm hiện tại.

Silhouette thường ưu ái cụm gọn, tách biệt theo metric đang dùng. Nó có thể đánh giá thấp cụm cong hoặc hình dạng phức tạp dù cụm đó có ý nghĩa theo mật độ.

Với DBSCAN/HDBSCAN, không nên coi toàn bộ điểm noise có nhãn -1 như một cụm thực sự khi tính silhouette. Có thể tính trên các điểm được gán cụm và báo cáo riêng tỷ lệ noise; phải ghi rõ cách tính vì loại noise có thể làm metric trông tốt hơn.

### 12.2. Davies-Bouldin và Calinski-Harabasz

- **Davies-Bouldin:** thấp hơn thường tốt hơn; so sánh độ phân tán trong cụm với khoảng cách giữa cụm.
- **Calinski-Harabasz:** cao hơn thường tốt hơn; so sánh độ phân tán giữa cụm với độ phân tán trong cụm.

Hai metric này hữu ích như góc nhìn bổ sung, nhưng cũng dựa trên hình học và không tự xác nhận cụm có ý nghĩa nghiệp vụ.

### 12.3. Metric có nhãn chuẩn

Nếu có nhãn tham chiếu độc lập, có thể dùng:

- Adjusted Rand Index (ARI).
- Normalized Mutual Information (NMI).
- Homogeneity, completeness và V-measure.

Nhãn tham chiếu có thể là phân khúc chuyên gia hoặc nhãn được tạo độc lập. Cần nhớ rằng phân cụm là khám phá cấu trúc: nhãn nghiệp vụ có thể không trùng với nhóm tự nhiên trong dữ liệu.

### 12.4. Đánh giá nhiễu

Với thuật toán có noise label, nên báo cáo:

\[
\text{Noise ratio}=
\frac{\text{số điểm được gán noise}}{n}.
\]

Tỷ lệ noise thấp không tự động tốt. DBSCAN có thể gán gần như mọi điểm vào một cụm nếu eps quá lớn; ngược lại eps quá nhỏ có thể đánh dấu gần như toàn bộ dữ liệu thành nhiễu.

Cần kết hợp noise ratio với số cụm, kích thước từng cụm, độ ổn định và đánh giá nghiệp vụ.

### 12.5. Độ ổn định

Chạy lại thuật toán với:

- Random seed khác nhau.
- Mẫu bootstrap hoặc subsample.
- Thay đổi nhẹ tham số.
- Thời điểm dữ liệu khác nhau.

Nếu cấu trúc cụm thay đổi mạnh với nhiễu nhỏ, kết quả có thể không đủ ổn định để dùng làm phân khúc vận hành.

## 13. Cách chọn thuật toán theo tình huống

### Trường hợp A — Cụm gọn, kích thước gần nhau, ít nhiễu

Bắt đầu với K-means. So sánh nhiều giá trị k, kiểm tra silhouette, kích thước cụm và khả năng giải thích tâm cụm. Nếu dữ liệu rất lớn, thử MiniBatchKMeans.

### Trường hợp B — Cụm dạng elip, có chồng lấn

Thử GMM với các loại covariance khác nhau. Dùng AIC/BIC như công cụ hỗ trợ lựa chọn số thành phần và kiểm tra xác suất hậu nghiệm. Cần xem thành phần Gaussian có thực sự mô tả được dữ liệu hay chỉ chia nhỏ một cụm lớn.

### Trường hợp C — Cụm cong hoặc hình dạng bất kỳ, có nhiễu

Bắt đầu với DBSCAN. Dùng k-distance plot để có gợi ý về eps, thử nhiều min_samples và xem noise ratio. Nếu mật độ giữa cụm thay đổi mạnh, thử HDBSCAN hoặc OPTICS.

### Trường hợp D — Cần xem cấu trúc nhóm lớn và nhóm con

Thử Agglomerative Clustering và dendrogram. So sánh linkage, cắt cây ở các mức khác nhau và kiểm tra ý nghĩa của nhóm con. Cân nhắc chi phí bộ nhớ khi n lớn.

### Trường hợp E — Cấu trúc phi lồi, dữ liệu vừa phải, có graph tốt

Thử Spectral Clustering. So sánh affinity, số láng giềng và tham số kernel. Theo dõi chi phí xây graph và phân rã trị riêng.

### Trường hợp F — Dữ liệu rất lớn

Bắt đầu với MiniBatchKMeans hoặc phương pháp có cấu trúc lân cận/xấp xỉ phù hợp. Không chọn thuật toán chỉ vì khả năng mô tả hình dạng nếu nó không thể chạy trên quy mô thực tế.

## 14. Ví dụ Python: so sánh K-means, DBSCAN và Agglomerative

Ví dụ tạo dữ liệu hai nửa mặt trăng và thêm một số điểm nền ngẫu nhiên. Mục tiêu là quan sát ba cách tiếp cận:

- K-means ưu tiên cụm quanh tâm.
- DBSCAN tìm vùng mật độ và có thể gắn nhãn noise.
- Agglomerative Ward tạo số cụm cố định với cấu trúc phân cấp.

~~~python
import time

import numpy as np
from sklearn.cluster import AgglomerativeClustering, DBSCAN, KMeans
from sklearn.datasets import make_moons
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

X_moons, y_moons = make_moons(
    n_samples=700,
    noise=0.06,
    random_state=42,
)

rng = np.random.default_rng(42)
n_noise = 50

X_noise = rng.uniform(
    low=[-1.5, -1.0],
    high=[2.5, 1.5],
    size=(n_noise, 2),
)

X_raw = np.vstack([X_moons, X_noise])
y_true = np.concatenate([
    y_moons,
    np.full(n_noise, -1, dtype=int),
])

# Chuẩn hóa để khoảng cách giữa hai chiều có thang đo tương đương.
X = StandardScaler().fit_transform(X_raw)

models = {
    "KMeans": KMeans(
        n_clusters=2,
        n_init=10,
        random_state=42,
    ),
    "DBSCAN": DBSCAN(
        eps=0.22,
        min_samples=8,
    ),
    "Agglomerative-Ward": AgglomerativeClustering(
        n_clusters=2,
        linkage="ward",
    ),
}

for name, model in models.items():
    start = time.perf_counter()
    labels = model.fit_predict(X)
    elapsed = time.perf_counter() - start

    is_noise = labels == -1
    assigned_mask = ~is_noise
    cluster_ids = set(labels[assigned_mask])
    n_clusters = len(cluster_ids)
    noise_ratio = float(np.mean(is_noise))

    if n_clusters >= 2 and np.sum(assigned_mask) > n_clusters:
        silhouette = silhouette_score(
            X[assigned_mask],
            labels[assigned_mask],
        )
    else:
        silhouette = float("nan")

    ari = adjusted_rand_score(y_true, labels)

    print(f"\n{name}")
    print("Clusters:", n_clusters)
    print("Noise ratio:", round(noise_ratio, 3))
    print("Silhouette (non-noise):", round(silhouette, 3))
    print("ARI (synthetic labels):", round(ari, 3))
    print("Fit time (seconds):", round(elapsed, 4))
~~~

### 14.1. Cách đọc kết quả

- **Clusters:** số cụm được phát hiện, không tính nhãn -1.
- **Noise ratio:** tỷ lệ điểm bị đánh dấu nhiễu. K-means và Agglomerative không có noise label nên tỷ lệ này bằng 0.
- **Silhouette (non-noise):** chỉ tính trên điểm được gán cụm. Đây là metric nội bộ; cần đọc cùng tỷ lệ noise và hình dạng cụm.
- **ARI:** so sánh nhãn phân cụm với nhãn sinh dữ liệu. Trong ví dụ mô phỏng, các điểm nền có nhãn tham chiếu -1.
- **Fit time:** thời gian đo trên máy hiện tại; không thể dùng một lần chạy nhỏ để kết luận thuật toán nào luôn nhanh hơn.

### 14.2. Giới hạn của ví dụ

- DBSCAN nhạy với eps và min_samples; thay đổi nhẹ tham số có thể thay đổi số cụm và tỷ lệ noise.
- K-means và Agglomerative Ward được yêu cầu tạo hai cụm nên chúng vẫn gán các điểm nền vào cụm.
- ARI chỉ có ý nghĩa vì ví dụ có nhãn sinh dữ liệu. Dữ liệu thực thường không có ground truth.
- Silhouette loại điểm noise khỏi phép tính; cần báo cáo noise ratio để tránh diễn giải metric một chiều.
- Thời gian fit phụ thuộc phần cứng, phiên bản thư viện và kích thước dữ liệu.

## 15. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng K-means cho mọi hình dạng cụm | K-means ưu tiên cụm gọn quanh tâm | Quan sát cấu trúc, thử DBSCAN hoặc spectral khi cụm phi lồi |
| Chọn DBSCAN chỉ bằng eps mặc định | eps phụ thuộc metric và thang đo | Chuẩn hóa phù hợp, dùng k-distance làm gợi ý và thử nhiều tham số |
| Coi mọi điểm xa tâm là nhiễu | Điểm hiếm có thể là nhóm có ý nghĩa | Phân tích ngữ cảnh và dùng thuật toán có noise label nếu phù hợp |
| Cho rằng DBSCAN luôn tìm được cụm mật độ khác nhau | Một eps chung khó xử lý chênh lệch mật độ lớn | Thử HDBSCAN hoặc OPTICS |
| Dùng GMM cho mọi cụm cong | Gaussian component mô tả cụm dạng elip | Kiểm tra giả định phân phối và thử phương pháp mật độ |
| Chỉ xem silhouette | Metric này có thiên hướng với cụm gọn và metric khoảng cách | Kết hợp noise ratio, stability, metric ngoài và đánh giá nghiệp vụ |
| Tính silhouette coi noise là một cụm | Nhãn -1 gộp nhiều điểm rời rạc thành một nhóm giả | Tính trên điểm không nhiễu và báo cáo tỷ lệ noise riêng |
| So sánh thời gian trên các lần chạy khác cấu hình | Kết quả không công bằng | Giữ dữ liệu, phần cứng, tiền xử lý và quy trình đo nhất quán |
| Không chuẩn hóa đặc trưng | Biến có đơn vị lớn chi phối khoảng cách | Chọn scaler và metric theo ý nghĩa dữ liệu |
| Dùng Euclidean cho mã category tùy tiện | Tạo ra khoảng cách số không có ý nghĩa | Dùng encoding/metric dành cho dữ liệu phân loại hoặc hỗn hợp |
| Bỏ qua số chiều cao | Khoảng cách láng giềng kém phân biệt | Chọn đặc trưng, giảm chiều và kiểm tra cấu trúc lân cận |
| Chỉ chọn thuật toán theo tốc độ | Cụm nhanh nhưng không có ý nghĩa vẫn vô dụng | Cân bằng chất lượng, nhiễu, ổn định và chi phí |

## 16. Quy trình thực hành đề xuất

1. **Xác định mục tiêu:** cần phân khúc, phát hiện nhóm bất thường hay khám phá cấu trúc?
2. **Hiểu đơn vị quan sát:** một dòng là khách hàng, giao dịch, cảm biến hay phiên truy cập?
3. **Kiểm tra dữ liệu:** thiếu, lỗi, ngoại lai, thang đo và biến phân loại.
4. **Chọn biểu diễn:** chọn đặc trưng và metric thể hiện đúng khái niệm tương đồng.
5. **Khảo sát hình dạng:** dùng thống kê, trực quan hóa và giảm chiều để tìm cấu trúc gợi ý.
6. **Chọn nhóm thuật toán:** tâm cụm, mô hình phân phối, mật độ, phân cấp hoặc graph.
7. **Thiết lập baseline:** bắt đầu bằng một cấu hình đơn giản, ghi lại tham số và thời gian.
8. **Điều chỉnh tham số:** thử k, covariance, eps, min_samples, linkage hoặc affinity tùy thuật toán.
9. **Đánh giá cụm:** kết hợp metric nội bộ, metric ngoài nếu có nhãn, noise ratio và kích thước cụm.
10. **Đánh giá độ ổn định:** thay đổi seed, mẫu và tham số trong phạm vi hợp lý.
11. **Kiểm tra ý nghĩa nghiệp vụ:** mô tả từng cụm bằng đặc trưng gốc và xác nhận với người hiểu miền dữ liệu.
12. **Đo chi phí triển khai:** thời gian fit, thời gian gán cụm, bộ nhớ và cách xử lý điểm mới.
13. **Giám sát:** theo dõi phân phối đặc trưng, tỷ lệ noise, kích thước cụm và drift theo thời gian.

## 17. Bài tập tự luyện

### Bài 1 — Chọn thuật toán theo hình dạng

Một tập dữ liệu có hai cụm hình trăng lưỡi liềm, mật độ gần nhau và một số điểm rời rạc ở xa.

1. Vì sao K-means có thể chia sai cấu trúc?
2. Thuật toán nào trong các thuật toán đã học có thể phù hợp hơn?
3. Hai tham số quan trọng nào cần điều chỉnh nếu chọn DBSCAN?

### Bài 2 — Cụm có dạng elip

Một tập dữ liệu có ba nhóm gần Gaussian, mỗi nhóm có phương sai khác nhau theo hai hướng và một phần chồng lấn.

1. Vì sao GMM có thể phù hợp hơn K-means?
2. Covariance full biểu diễn điều gì?
3. GMM cơ bản có tự gắn nhãn noise không?

### Bài 3 — Đếm chi phí K-means

Một tập dữ liệu có \(n=10.000\), \(k=5\), \(d=20\), chạy \(I=30\) vòng lặp.

1. Biểu thức độ phức tạp xấp xỉ là gì?
2. Thay n bằng 100.000 làm phần chi phí theo n tăng bao nhiêu lần nếu các yếu tố khác giữ nguyên?
3. Vì sao MiniBatchKMeans có thể hữu ích?

### Bài 4 — Diễn giải DBSCAN

Sau khi chạy DBSCAN, kết quả có 4 cụm và 35% điểm bị gắn nhãn noise.

1. Có thể kết luận 35% dữ liệu là lỗi không?
2. Nêu ba nguyên nhân có thể làm tỷ lệ noise cao.
3. Cần kiểm tra những thông tin nào trước khi loại bỏ các điểm đó?

### Bài 5 — Đánh giá cụm

Một nhóm chọn K-means vì silhouette cao hơn DBSCAN. DBSCAN phát hiện hai cụm cong và đánh dấu 15% điểm noise.

1. Vì sao so sánh silhouette trực tiếp có thể không công bằng?
2. Cần báo cáo thêm những chỉ số nào?
3. Nếu mục tiêu là phát hiện vùng mật độ và ngoại lai, thuật toán nào có thể phù hợp hơn dù silhouette thấp?

### Đáp án tự đối chiếu

**Bài 1:** K-means tạo ranh giới theo khoảng cách tới tâm nên có thể chia mỗi nửa mặt trăng thành các phần. DBSCAN có thể nhận diện hai vùng mật độ cong và đánh dấu điểm rời rạc thành noise. Hai tham số chính là eps và min_samples.

**Bài 2:** GMM có thể mô tả thành phần Gaussian dạng elip và xác suất thành viên mềm. Full covariance biểu diễn phương sai theo từng chiều và tương quan giữa các chiều trong mỗi thành phần. GMM cơ bản không có noise label riêng; mọi điểm vẫn nhận responsibility trên các thành phần.

**Bài 3:**

\[
O(Inkd)=O(30\times10.000\times5\times20).
\]

Nếu n tăng từ 10.000 lên 100.000 và các yếu tố khác giữ nguyên, phần công việc theo n tăng khoảng 10 lần. MiniBatchKMeans cập nhật tâm trên batch nhỏ nên có thể giảm thời gian cập nhật và phù hợp dữ liệu lớn, đổi lại nghiệm xấp xỉ.

**Bài 4:** Không thể kết luận 35% là lỗi. Tỷ lệ cao có thể do eps quá nhỏ, min_samples quá lớn, dữ liệu có mật độ thấp, thang đo chưa phù hợp hoặc thật sự có nhiều điểm ngoại lai. Cần xem phân phối đặc trưng, thang đo, k-distance, kích thước cụm, ví dụ điểm noise và ý nghĩa nghiệp vụ trước khi loại bỏ.

**Bài 5:** Silhouette thường ưu ái cụm gọn và không xử lý tự nhiên ý nghĩa của noise label. Cần báo cáo noise ratio, số cụm, kích thước cụm, độ ổn định, metric mật độ phù hợp và đánh giá nghiệp vụ. Nếu mục tiêu là tìm vùng mật độ và điểm ngoại lai, DBSCAN hoặc HDBSCAN có thể phù hợp hơn dù silhouette thấp hơn.

## 18. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **K-means** | Tối thiểu hóa tổng bình phương khoảng cách tới tâm; phù hợp cụm gọn. |
| **MiniBatchKMeans** | Cập nhật tâm bằng batch nhỏ, phù hợp dữ liệu lớn. |
| **GMM** | Mô hình hỗn hợp Gaussian, biểu diễn cụm elip và xác suất mềm. |
| **DBSCAN** | Tìm vùng mật độ, hỗ trợ cụm phi lồi và noise label. |
| **HDBSCAN** | Khám phá cấu trúc mật độ phân cấp và cụm ổn định. |
| **OPTICS** | Tạo thứ tự reachability để khám phá nhiều mức mật độ. |
| **Agglomerative** | Gộp cụm theo phân cấp; linkage quyết định cấu trúc. |
| **Spectral clustering** | Phân cụm trên biểu diễn đồ thị tương đồng. |
| **Core point** | Điểm có đủ số láng giềng trong bán kính eps. |
| **Noise point** | Điểm không thuộc cụm mật độ theo quy tắc thuật toán. |
| **Linkage** | Quy tắc đo khoảng cách giữa hai cụm trong phân cụm phân cấp. |
| **Silhouette** | Đánh giá mức gắn kết trong cụm và tách biệt với cụm khác. |
| **Noise ratio** | Tỷ lệ điểm được thuật toán gắn nhãn nhiễu. |
| **Stability** | Mức độ kết quả cụm giữ được khi thay đổi mẫu hoặc tham số. |

**Kết luận:** Chọn thuật toán phân cụm phải dựa trên hình dạng và mật độ cụm, cách xử lý nhiễu, quy mô dữ liệu và chi phí tính toán. K-means nhanh và phù hợp với cụm gọn; GMM mô tả cụm elip và xác suất mềm; DBSCAN, HDBSCAN và OPTICS khai thác cấu trúc mật độ và có thể nhận diện noise; Agglomerative cung cấp cấu trúc phân cấp; Spectral clustering tận dụng đồ thị tương đồng để tìm cụm phi lồi. Không có metric đơn lẻ nào xác nhận chất lượng cụm. Hãy kết hợp silhouette hoặc metric phù hợp, tỷ lệ noise, độ ổn định, thời gian, bộ nhớ và ý nghĩa nghiệp vụ trước khi chọn mô hình triển khai.
