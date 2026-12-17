# Kiểm tra độ ổn định cụm qua lấy mẫu và thay đổi tham số

## Mục tiêu học tập

Một thuật toán phân cụm có thể tạo ra các nhóm rất rõ trên một lần chạy, nhưng kết quả đó có còn xuất hiện khi ta lấy một mẫu dữ liệu khác, đổi seed khởi tạo hoặc điều chỉnh nhẹ tham số hay không? **Độ ổn định cụm (cluster stability)** xem xét mức độ nhất quán của kết quả phân cụm khi dữ liệu hoặc cấu hình mô hình thay đổi trong phạm vi hợp lý.

Sau bài học, bạn có thể:

1. Giải thích vì sao một kết quả phân cụm duy nhất chưa đủ để kết luận cấu trúc cụm đáng tin cậy.
2. Thiết kế thí nghiệm lấy mẫu lại (resampling/subsampling) và thay đổi tham số có kiểm soát.
3. So sánh các phân hoạch bằng Adjusted Rand Index (ARI), Adjusted Mutual Information (AMI), NMI và Jaccard.
4. Xây dựng co-association matrix để quan sát mức độ hai điểm thường được xếp cùng cụm.
5. Phân biệt độ ổn định, độ tách biệt cụm, độ phù hợp với miền nghiệp vụ và khả năng khái quát hóa.
6. Xử lý việc nhãn cụm đổi tên giữa các lần chạy, số cụm thay đổi và điểm nhiễu trong DBSCAN.
7. Viết thí nghiệm đánh giá độ ổn định cho K-Means bằng scikit-learn.
8. Diễn giải kết quả và chọn cấu hình dựa trên nhiều bằng chứng thay vì một ngưỡng ổn định duy nhất.

Bài thuộc chương **Phân cụm** trong module **AI_MACHINE_LEARNING**. Phân cụm là học không giám sát: dữ liệu không có nhãn mục tiêu để chấm điểm trực tiếp như bài toán phân loại. Vì vậy, việc kiểm tra độ ổn định giúp ta biết cấu trúc được phát hiện có phụ thuộc quá nhiều vào một mẫu dữ liệu, seed hoặc một lựa chọn tham số cụ thể hay không.

## 1. Vì sao cần kiểm tra độ ổn định cụm?

Giả sử một cửa hàng dùng K-Means để phân nhóm khách hàng thành bốn cụm. Lần chạy đầu tạo ra bốn nhóm có vẻ dễ diễn giải. Nhưng nếu đổi seed, bỏ ngẫu nhiên 20% khách hàng rồi fit lại, các nhóm có thể thay đổi đáng kể:

- Một số khách hàng chuyển sang cụm khác.
- Một cụm nhỏ biến mất hoặc tách thành hai cụm.
- Tâm cụm di chuyển mạnh.
- Các đặc điểm mô tả cụm thay đổi đến mức tên gọi nghiệp vụ không còn phù hợp.

Nếu kết quả thay đổi mạnh chỉ vì một perturbation nhỏ, cấu trúc cụm có thể đang phản ánh nhiễu hoặc đặc điểm riêng của mẫu huấn luyện.

### 1.1. Độ ổn định trả lời câu hỏi gì?

Độ ổn định thường xem xét các câu hỏi:

- **Ổn định theo dữ liệu:** nếu lấy một mẫu con khác từ cùng quần thể, các nhóm có còn tương tự?
- **Ổn định theo khởi tạo:** nếu thuật toán bắt đầu từ seed hoặc tâm ban đầu khác, phân hoạch có thay đổi không?
- **Ổn định theo tham số:** nếu thay đổi nhẹ k, eps, min_samples, linkage hoặc số thành phần, cấu trúc cụm biến đổi ra sao?
- **Ổn định theo đặc trưng:** nếu bỏ một vài biến ít quan trọng hoặc thay đổi cách chuẩn hóa hợp lý, kết quả có còn nhất quán?
- **Ổn định theo thời gian:** nếu dùng dữ liệu của giai đoạn gần kề, các nhóm có giữ được ý nghĩa không?

Không nên gộp mọi nguồn biến động vào một con số duy nhất ngay từ đầu. Hãy thay đổi từng yếu tố có kiểm soát để biết mô hình nhạy với điều gì.

### 1.2. Ổn định không đồng nghĩa với chất lượng

Một phân hoạch có thể rất ổn định nhưng không hữu ích:

- Thuật toán luôn gom mọi điểm vào một cụm.
- Một cụm rất lớn và một cụm chỉ có vài điểm ngoại lệ.
- Các cụm ổn định nhưng không có ý nghĩa nghiệp vụ.
- Mô hình tách dữ liệu theo một biến không liên quan đến mục tiêu sử dụng.

Ngược lại, một cấu trúc có thể thay đổi vừa phải giữa các mẫu nhưng vẫn phản ánh các nhóm thật trong dữ liệu, nhất là khi ranh giới cụm chồng lấn.

Do đó, cần đánh giá ít nhất ba khía cạnh riêng:

1. **Stability:** phân hoạch có lặp lại khi perturbation không?
2. **Validity/separation:** cụm có đủ gọn và tách biệt theo metric phù hợp không?
3. **Usefulness:** cụm có hữu ích, diễn giải được và hỗ trợ quyết định thực tế không?

## 2. Thiết kế thí nghiệm lấy mẫu lại

Resampling tạo nhiều tập dữ liệu hơi khác nhau từ cùng nguồn dữ liệu. Ta fit cùng thuật toán trên từng tập, sau đó so sánh kết quả trên một tập quan sát chung.

### 2.1. Subsampling không hoàn lại

Với subsampling, mỗi lần chọn một tỷ lệ mẫu từ tập phát triển mà không lặp lại một dòng trong cùng lần lấy mẫu. Ví dụ:

- Tập phát triển có 10.000 khách hàng.
- Mỗi lần lấy ngẫu nhiên 80% số khách hàng.
- Lặp 30 lần với các tập con khác nhau.
- Fit cùng thuật toán và cấu hình trên từng tập con.

Ưu điểm là dễ kiểm soát kích thước tập fit, không tạo bản sao của cùng một quan sát và thuận tiện khi so sánh các phân hoạch trên một tập tham chiếu chung.

### 2.2. Bootstrap

Bootstrap lấy mẫu có hoàn lại: một quan sát có thể xuất hiện nhiều lần trong một mẫu bootstrap, còn một số quan sát không được chọn. Phương pháp này có thể dùng để nghiên cứu biến động do lấy mẫu, nhưng cần lưu ý:

- Các bản sao của một dòng không phải những cá thể độc lập mới.
- Khi so sánh nhãn cụm, cần theo dõi ID gốc để không đếm bản sao như các điểm khác nhau trong tập đánh giá.
- Một số thuật toán nhạy với trọng số/tần suất lặp; kết quả bootstrap có thể phản ánh cả ảnh hưởng của trọng số mẫu.

Trong bài thực hành đầu tiên, subsampling không hoàn lại thường đơn giản hơn để diễn giải.

### 2.3. Tập tham chiếu chung

Để so sánh hai lần phân cụm, các phân hoạch cần được xác định trên **cùng tập quan sát**. Có hai cách phổ biến:

**Cách A — tập tham chiếu giữ riêng:**

1. Chia dữ liệu không nhãn thành tập phát triển và tập tham chiếu.
2. Lấy nhiều mẫu con từ tập phát triển.
3. Fit một mô hình trên mỗi mẫu con.
4. Dùng mô hình đó gán cụm cho cùng tập tham chiếu.
5. So sánh các vector nhãn trên tập tham chiếu.

Cách này phù hợp với thuật toán có phương thức gán cụm cho dữ liệu mới, ví dụ K-Means. Nó đo độ ổn định của cách mô hình mở rộng cấu trúc học được sang cùng các điểm tham chiếu.

**Cách B — giao của các mẫu được lấy:**

Với thuật toán không có phương thức predict tự nhiên cho dữ liệu mới, chẳng hạn DBSCAN tiêu chuẩn, so sánh trên các quan sát xuất hiện trong cả hai mẫu (intersection). Cần bảo đảm số điểm giao đủ lớn và báo rõ tỷ lệ giao; nếu mỗi cặp lần chạy có tập giao khác nhau, độ ổn định giữa các cặp có thể không hoàn toàn so sánh trực tiếp.

Không nên so sánh trực tiếp hai vector nhãn có độ dài khác nhau hoặc khác tập quan sát.

### 2.4. Chọn tỷ lệ mẫu và số lần lặp

Không có một tỷ lệ hoặc số lần lặp đúng cho mọi bài toán. Có thể bắt đầu với:

- Tỷ lệ subsample như 70%, 80% hoặc 90%.
- Khoảng 20–50 lần lặp để quan sát phân phối kết quả.
- Một vài tỷ lệ mẫu để kiểm tra độ nhạy theo kích thước dữ liệu.

Đây là điểm khởi đầu thực nghiệm, không phải chuẩn bắt buộc. Với dữ liệu nhỏ, mỗi mẫu con phải còn đủ quan sát để thuật toán hoạt động. Với dữ liệu lớn, số lần lặp có thể bị giới hạn bởi chi phí tính toán; hãy ghi rõ ngân sách đã dùng.

## 3. So sánh phân hoạch bằng ARI và AMI

Kết quả phân cụm thường được lưu bằng nhãn số như 0, 1, 2. Nhãn này chỉ là tên định danh: cụm 0 ở lần chạy thứ nhất có thể tương ứng cụm 2 ở lần chạy thứ hai. Vì thế, không so sánh trực tiếp từng con số nhãn.

Các chỉ số so sánh phân hoạch như ARI và AMI không yêu cầu nhãn cụm phải trùng tên; chúng đánh giá quan hệ giữa các cặp điểm hoặc thông tin phân hoạch.

### 3.1. Adjusted Rand Index (ARI)

Rand Index xét các cặp điểm và kiểm tra hai phân hoạch có đồng ý về việc cặp đó nằm cùng cụm hay khác cụm hay không. Adjusted Rand Index điều chỉnh kết quả theo mức đồng ý kỳ vọng do ngẫu nhiên.

Diễn giải thường dùng:

| ARI | Diễn giải |
| ---: | --- |
| 1 | Hai phân hoạch giống hệt nhau, bỏ qua tên nhãn |
| Gần 0 | Mức đồng ý gần với kỳ vọng ngẫu nhiên theo mô hình điều chỉnh |
| Nhỏ hơn 0 | Mức đồng ý thấp hơn kỳ vọng ngẫu nhiên |

ARI có thể dùng khi hai lần chạy có số cụm khác nhau, miễn là chúng gán nhãn cho cùng các quan sát. Đây là chỉ số thuận tiện để đo độ giống nhau giữa hai phân hoạch.

### 3.2. Công thức trực giác của ARI

Gọi n_ij là số điểm thuộc cụm i của phân hoạch A và cụm j của phân hoạch B. Tổng hàng a_i và tổng cột b_j là kích thước cụm trong hai phân hoạch. Ký hiệu:

\[
\binom{n}{2}=\frac{n(n-1)}{2}
\]

là số cặp điểm có thể tạo từ n điểm.

ARI so sánh số cặp được hai phân hoạch xếp cùng/khác cụm với số cặp kỳ vọng theo phân phối ngẫu nhiên có điều kiện trên kích thước cụm. Công thức chuẩn:

\[
\operatorname{ARI}=
\frac{
\sum_{ij}\binom{n_{ij}}{2}
-\frac{
\left(\sum_i\binom{a_i}{2}\right)
\left(\sum_j\binom{b_j}{2}\right)}
{\binom{n}{2}}
}{
\frac12\left[
\sum_i\binom{a_i}{2}
+\sum_j\binom{b_j}{2}
\right]
-\frac{
\left(\sum_i\binom{a_i}{2}\right)
\left(\sum_j\binom{b_j}{2}\right)}
{\binom{n}{2}}
}.
\]

Trong thực hành, nên dùng hàm thư viện đã kiểm thử thay vì tự cài đặt công thức cho dữ liệu lớn.

### 3.3. Adjusted Mutual Information (AMI)

Mutual Information đo lượng thông tin mà một phân hoạch cung cấp về phân hoạch còn lại. AMI điều chỉnh theo kỳ vọng ngẫu nhiên, giúp giảm xu hướng đánh giá cao mức tương đồng chỉ do số cụm hoặc kích thước cụm.

- AMI gần 1: hai phân hoạch có mức thông tin tương đồng cao.
- AMI gần 0: mức tương đồng gần kỳ vọng ngẫu nhiên sau điều chỉnh.
- AMI có thể âm trong một số trường hợp.

ARI và AMI đo các khía cạnh liên quan nhưng không hoàn toàn giống nhau. Có thể báo cả hai nếu cần kiểm tra độ nhạy của kết luận với lựa chọn chỉ số.

### 3.4. Normalized Mutual Information (NMI)

NMI chuẩn hóa Mutual Information về một thang dễ so sánh, thường từ 0 đến 1. Tuy nhiên, NMI không điều chỉnh theo kỳ vọng ngẫu nhiên như AMI; với số cụm lớn hoặc phân hoạch nhỏ, NMI có thể cho mức tương đồng cao hơn mong đợi.

Khi mục tiêu là so sánh phân hoạch qua nhiều lần lấy mẫu, ARI hoặc AMI thường là lựa chọn thận trọng hơn. Nếu dùng NMI, hãy nêu rõ biến thể chuẩn hóa và không xem nó là bằng chứng duy nhất.

## 4. So sánh từng cụm bằng Jaccard

ARI/AMI đưa ra một con số tổng thể. Nhưng một phân hoạch có thể có điểm tổng thể khá cao trong khi một cụm nhỏ quan trọng bị thay đổi mạnh. Vì vậy, nên kiểm tra thêm độ ổn định theo từng cụm.

### 4.1. Jaccard similarity

Với hai tập điểm A và B đại diện cho cùng một cụm qua hai lần chạy:

\[
\boxed{J(A,B)=\frac{|A\cap B|}{|A\cup B|}.}
\]

Jaccard bằng 1 nếu hai tập thành viên giống hệt nhau và bằng 0 nếu không có điểm chung.

### 4.2. Ghép cụm giữa hai lần chạy

Do tên nhãn tùy ý, cần ghép các cụm của lần chạy A với cụm tương ứng ở lần chạy B. Có thể:

1. Tính ma trận Jaccard giữa mọi cặp cụm.
2. Dùng thuật toán matching một-một, ví dụ Hungarian algorithm, để tìm cách ghép có tổng Jaccard lớn nhất.
3. Báo Jaccard của từng cặp được ghép, kích thước cụm và những cụm không có đối tác.

Nếu số cụm giữa hai lần chạy khác nhau, matching một-một sẽ để lại cụm không được ghép. Đây là thông tin quan trọng: một cụm có thể tách thành hai hoặc hai cụm có thể nhập lại. Không nên ép ghép mọi cụm rồi bỏ qua phần dư.

### 4.3. Khi nào Jaccard hữu ích?

- Theo dõi một phân khúc nhỏ nhưng có ý nghĩa nghiệp vụ.
- Phát hiện cụm biến mất hoặc bị chia tách.
- Kiểm tra mức ổn định của nhóm ngoại lệ.
- Giải thích vì sao ARI tổng thể cao nhưng một nhóm cụ thể lại không bền.

ARI/AMI là lựa chọn tổng thể; Jaccard giúp đọc chi tiết ở cấp cụm. Hai góc nhìn bổ sung cho nhau.

## 5. Co-association matrix

Thay vì chọn một lần chạy làm chuẩn, ta có thể tổng hợp nhiều phân hoạch bằng **co-association matrix**. Phần tử C_ij biểu diễn tỷ lệ số lần hai điểm i và j được xếp cùng một cụm trong những lần chúng cùng xuất hiện ở tập đánh giá.

\[
\boxed{
C_{ij}=
\frac{
\sum_{r=1}^{R}
\mathbb{1}(i,j\text{ cùng cụm trong lần }r)
\mathbb{1}(i,j\text{ cùng được đánh giá trong lần }r)
}{
\sum_{r=1}^{R}
\mathbb{1}(i,j\text{ cùng được đánh giá trong lần }r)
}
}
\]

Trong đó R là số lần phân cụm; mẫu số chỉ đếm những lần cả hai điểm đều có mặt trong tập so sánh. Nếu mẫu số bằng 0 thì C_ij chưa xác định.

Diễn giải:

- C_ij gần 1: hai điểm thường xuyên đi cùng cụm.
- C_ij gần 0: hai điểm thường xuyên nằm ở các cụm khác nhau.
- C_ij quanh 0,5: quan hệ cùng cụm không ổn định qua các lần chạy.

Co-association giúp nhận ra:

- Nhóm lõi có thành viên thường đi cùng nhau.
- Điểm biên thường đổi nhóm.
- Hai cụm có thể nhập/tách khi thay đổi mẫu hoặc tham số.

Có thể dùng ma trận này để phân tích độ bất định hoặc tạo một phân hoạch đồng thuận (consensus clustering). Tuy nhiên, consensus clustering là một bước mô hình hóa bổ sung; không tự động bảo đảm phân hoạch cuối tốt hơn.

Với n điểm, ma trận đầy đủ có n² phần tử nên có thể tốn bộ nhớ. Trên dữ liệu lớn, chỉ lưu cặp được lấy mẫu, dùng ma trận thưa hoặc tính thống kê theo nhóm thay vì lưu toàn bộ.

## 6. Kiểm tra độ nhạy theo tham số

Mỗi thuật toán có tham số quyết định cấu trúc cụm. Thay đổi tham số trong một khoảng hợp lý giúp kiểm tra kết quả có phụ thuộc vào một lựa chọn rất cụ thể hay không.

### 6.1. K-Means

Các yếu tố cần thử:

- **k (n_clusters):** số cụm yêu cầu. Thay k có thể làm một cụm tách thành nhiều cụm hoặc nhiều cụm nhập lại.
- **Khởi tạo:** k-means++ hoặc random, seed khác nhau.
- **n_init:** số lần khởi tạo độc lập trong một lần fit; tăng n_init giúp giảm phụ thuộc một khởi tạo kém nhưng không thay thế kiểm tra ổn định theo mẫu.
- **Chuẩn hóa:** K-Means dựa trên khoảng cách Euclidean; biến có thang đo lớn có thể chi phối.

Nên tách hai thí nghiệm:

1. Giữ dữ liệu và k cố định, đổi seed/khởi tạo để đo biến động thuật toán.
2. Giữ quy tắc khởi tạo và thay đổi mẫu con để đo biến động lấy mẫu.

Sau đó mới thay k để đo độ nhạy theo số cụm.

### 6.2. DBSCAN

Hai tham số chính:

- **eps:** bán kính lân cận.
- **min_samples:** số điểm tối thiểu trong vùng lân cận để một điểm được xem là core point.

eps tăng có thể nối các vùng mật độ và nhập cụm; eps giảm có thể chia cụm hoặc biến nhiều điểm thành noise. min_samples tăng thường làm điều kiện tạo vùng mật độ nghiêm ngặt hơn.

Khi so sánh DBSCAN, cần báo:

- ARI/AMI trên cùng tập điểm.
- Tỷ lệ noise của từng lần chạy.
- Số cụm không tính noise.
- Kích thước cụm nhỏ nhất/lớn nhất.

Nhãn -1 thường đại diện cho noise. Nếu đưa tất cả điểm noise vào cùng một nhãn -1 khi tính ARI, các điểm noise có thể được xem như cùng một cụm; điều này có thể làm kết quả khó diễn giải. Hãy báo rõ cách xử lý noise và cân nhắc tính thêm chỉ số trên các điểm được gán cụm ở cả hai lần chạy.

DBSCAN tiêu chuẩn không có phương thức predict tổng quát như K-Means. Để so sánh, thường dùng giao các điểm được fit ở hai lần chạy, hoặc xây dựng quy tắc gán điểm mới riêng và mô tả rõ quy tắc đó.

### 6.3. Hierarchical clustering

Các lựa chọn quan trọng:

- Linkage: single, complete, average, Ward.
- Metric/khoảng cách.
- Ngưỡng cắt cây (distance threshold) hoặc số cụm yêu cầu.

Thay đổi linkage có thể làm cấu trúc phân cấp khác nhau. Với cùng cây phân cấp, thay ngưỡng cắt có thể làm số cụm tăng hoặc giảm. So sánh phân hoạch tại cùng tập quan sát bằng ARI/AMI; đồng thời xem dendrogram và kích thước cụm.

Ward thường gắn với khoảng cách Euclidean và mục tiêu giảm phương sai trong cụm; không nên kết hợp tùy ý Ward với mọi metric.

### 6.4. Gaussian Mixture Model (GMM)

Các tham số cần xem:

- n_components: số thành phần Gaussian.
- covariance_type: full, tied, diag hoặc spherical.
- random_state và số lần khởi tạo.
- Regularization covariance.

GMM tạo xác suất thành viên mềm. Nếu chuyển thành nhãn cứng bằng argmax để tính ARI, ta bỏ qua mức độ bất định. Có thể bổ sung entropy của posterior hoặc phân phối xác suất thành viên để kiểm tra các điểm có ranh giới mơ hồ.

### 6.5. Bảng tóm tắt

| Thuật toán | Tham số cần perturb | Dấu hiệu cần theo dõi |
| --- | --- | --- |
| K-Means | k, init, n_init, seed, tỷ lệ subsample | ARI/AMI, tâm cụm, kích thước cụm, silhouette |
| DBSCAN | eps, min_samples, tỷ lệ subsample | ARI/AMI, số cụm, tỷ lệ noise, kích thước cụm |
| Hierarchical | linkage, metric, distance threshold | ARI/AMI, dendrogram, số cụm và kích thước |
| GMM | n_components, covariance_type, seed | ARI/AMI, posterior entropy, likelihood và kích thước cụm |

## 7. Quy trình thực nghiệm có kiểm soát

Một thí nghiệm tốt thay đổi một yếu tố tại một thời điểm hoặc thiết kế ma trận thí nghiệm rõ ràng.

### Bước 1 — Xác định dữ liệu và mục đích

- Ghi rõ đơn vị quan sát: khách hàng, giao dịch, sản phẩm hay phiên truy cập.
- Xác định biến nào được dùng để phân cụm và biến nào chỉ dùng để diễn giải sau đó.
- Loại bỏ ID thuần túy nếu chúng không mang ý nghĩa khoảng cách.
- Xử lý missing và chuẩn hóa bằng quy trình có thể lặp lại.

### Bước 2 — Xây dựng baseline

Chọn thuật toán, metric khoảng cách, tham số và seed ban đầu. Ghi lại số cụm, kích thước cụm, tỷ lệ noise và các chỉ số validity phù hợp.

### Bước 3 — Perturb dữ liệu

Tạo nhiều mẫu con từ tập phát triển. Nếu có thể, giữ một tập tham chiếu chung để dự đoán/gán nhãn ở mọi lần chạy. Với thuật toán không hỗ trợ predict, so sánh trên phần giao của các tập.

### Bước 4 — Perturb tham số

Chọn khoảng tham số hợp lý quanh baseline. Ví dụ K-Means thử k=3, 4, 5; DBSCAN thử eps lân cận các giá trị đã khảo sát và một vài min_samples. Không chọn một khoảng quá rộng chỉ để tạo ra nhiều kết quả khác nhau.

### Bước 5 — Tính chỉ số ổn định

- Tính ARI/AMI giữa từng cặp phân hoạch trên cùng tập quan sát.
- Báo median, khoảng tứ phân vị hoặc phân vị 10–90%, không chỉ báo một cặp.
- Tính Jaccard theo cụm sau khi ghép nhãn.
- Xem co-association nếu cần phân tích điểm biên.

### Bước 6 — Kết hợp chỉ số validity

Tính silhouette, Davies–Bouldin hoặc Calinski–Harabasz khi điều kiện metric và cấu trúc cụm cho phép. Các chỉ số này đo độ tách biệt/độ gọn theo định nghĩa riêng, không đo trực tiếp sự lặp lại giữa các lần chạy.

### Bước 7 — Kiểm tra nghiệp vụ

Mô tả từng cụm bằng các biến gốc, xem tỷ lệ và quy mô nhóm, đánh giá tính hành động được và rủi ro khi dùng cụm để ra quyết định. Một phân hoạch ổn định nhưng không tạo ra khác biệt có ích có thể không đáng triển khai.

## 8. Thực hành: đánh giá stability của K-Means bằng scikit-learn

Ví dụ dưới đây giả sử X là DataFrame chỉ chứa các đặc trưng số đã xử lý missing. Ta giữ một tập tham chiếu chung, lấy nhiều mẫu con từ tập phát triển, chuẩn hóa bên trong Pipeline và fit K-Means. Mọi mô hình đều dự đoán trên cùng X_reference.

### 8.1. Chạy nhiều lần lấy mẫu

```python
import numpy as np
from itertools import combinations

from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


# X là DataFrame số, đã xử lý missing values.
X_dev, X_reference = train_test_split(
    X,
    test_size=0.25,
    random_state=42,
)

X_dev = X_dev.to_numpy()
X_reference = X_reference.to_numpy()


def kmeans_partitions(
    X_dev,
    X_reference,
    n_clusters,
    n_runs=30,
    sample_fraction=0.8,
):
    sample_size = int(round(len(X_dev) * sample_fraction))
    if sample_size < n_clusters:
        raise ValueError("Mẫu con phải có ít nhất n_clusters điểm.")

    partitions = []
    for sample_seed in range(n_runs):
        rng = np.random.default_rng(sample_seed)
        indices = rng.choice(
            len(X_dev),
            size=sample_size,
            replace=False,
        )

        model = make_pipeline(
            StandardScaler(),
            KMeans(
                n_clusters=n_clusters,
                n_init=10,
                random_state=42,  # giữ khởi tạo cố định để cô lập sampling
            ),
        )
        model.fit(X_dev[indices])
        partitions.append(model.predict(X_reference))

    return partitions


def pairwise_ari(partitions):
    return [
        adjusted_rand_score(partitions[i], partitions[j])
        for i, j in combinations(range(len(partitions)), 2)
    ]


partitions_k4 = kmeans_partitions(
    X_dev,
    X_reference,
    n_clusters=4,
    n_runs=30,
    sample_fraction=0.8,
)

ari_scores = pairwise_ari(partitions_k4)
print("Số cặp phân hoạch:", len(ari_scores))
print("Median ARI:", np.median(ari_scores))
print("Phân vị 10–90%:", np.quantile(ari_scores, [0.1, 0.9]))
```

Trong ví dụ, random_state của K-Means được giữ cố định trong khi sample_seed thay đổi. Như vậy, thí nghiệm chủ yếu đo ảnh hưởng của việc lấy mẫu con. Đây là một lựa chọn có chủ đích, không phải cách duy nhất để đánh giá stability.

### 8.2. Tách ảnh hưởng của khởi tạo và lấy mẫu

Để đo độ nhạy với khởi tạo, giữ nguyên một mẫu fit và thay random_state của K-Means qua nhiều lần. Để đo độ nhạy với lấy mẫu, thay tập con nhưng giữ random_state cố định như ví dụ trên. Sau đó có thể chạy thí nghiệm kết hợp để ước lượng biến động tổng thể.

Không nên thay sample, random_state, k và preprocessing cùng lúc rồi kết luận nguyên nhân khiến phân hoạch thay đổi.

### 8.3. So sánh độ nhạy theo k

Ta có thể giữ cùng các mẫu con và tập tham chiếu, sau đó thử nhiều giá trị k:

```python
candidate_ks = [3, 4, 5]
partitions_by_k = {
    k: kmeans_partitions(
        X_dev,
        X_reference,
        n_clusters=k,
        n_runs=30,
        sample_fraction=0.8,
    )
    for k in candidate_ks
}

for k in candidate_ks:
    scores = pairwise_ari(partitions_by_k[k])
    print(
        f"k={k}: median ARI={np.median(scores):.3f}, "
        f"p10-p90={np.quantile(scores, [0.1, 0.9])}"
    )

# So sánh hai giá trị k trên cùng mẫu con tương ứng.
cross_k_scores = [
    adjusted_rand_score(
        partitions_by_k[3][run],
        partitions_by_k[4][run],
    )
    for run in range(30)
]
print("ARI giữa k=3 và k=4 theo cùng sample:")
print("Median:", np.median(cross_k_scores))
```

Do hàm dùng cùng sample_seed và sample_fraction cho mỗi k, các lần chạy cùng chỉ số thường lấy cùng vị trí mẫu con. ARI giữa k=3 và k=4 đo mức thay đổi phân hoạch khi thay số cụm trên cùng tập fit và cùng tập tham chiếu. Nó không tự cho biết k nào đúng; cần xem thêm validity, kích thước cụm và ý nghĩa nghiệp vụ.

## 9. Đọc kết quả và tránh kết luận sai

### 9.1. Báo phân phối, không chỉ báo trung bình

Giả sử median ARI bằng 0,88 nhưng phân vị 10% chỉ bằng 0,35. Điều đó cho thấy phần lớn lần chạy khá nhất quán nhưng vẫn có một số perturbation gây thay đổi mạnh. Nếu chỉ báo median, ta có thể bỏ qua rủi ro ở những lần chạy xấu.

Nên báo:

- Median ARI/AMI giữa các cặp.
- Khoảng tứ phân vị hoặc phân vị 10–90%.
- Số lần chạy và số cặp đã so sánh.
- Tỷ lệ mẫu được đánh giá chung.
- Số cụm và phân phối kích thước cụm trong mỗi lần chạy.

ARI giữa mọi cặp trong R lần chạy có R(R−1)/2 giá trị; các giá trị này không độc lập vì mỗi lần chạy xuất hiện trong nhiều cặp. Không nên xem chúng như R(R−1)/2 quan sát độc lập để tạo khoảng tin cậy thông thường.

### 9.2. Ổn định cao nhưng chỉ có một cụm

Một thuật toán có thể luôn tạo cùng một cụm duy nhất, dẫn tới phân hoạch giống hệt qua mọi lần chạy. ARI sẽ rất cao nhưng kết quả không hữu ích nếu bài toán cần phân khúc.

Vì vậy, cần áp dụng điều kiện hợp lệ theo mục tiêu, chẳng hạn:

- Số cụm nằm trong phạm vi có thể hành động.
- Mỗi cụm có đủ mẫu.
- Không có một cụm chiếm gần như toàn bộ dữ liệu nếu mục tiêu yêu cầu các nhóm cân đối hơn.
- Silhouette hoặc chỉ số validity khác không quá kém trong bối cảnh metric đã chọn.
- Các cụm có khác biệt mô tả đủ rõ để sử dụng.

Không có ngưỡng ARI phổ quát như 0,8 để khẳng định một kết quả luôn ổn định. Mức chấp nhận phụ thuộc độ khó dữ liệu, mức chồng lấn, chi phí quyết định và ứng dụng.

### 9.3. Số cụm khác nhau

Khi thay k hoặc tham số DBSCAN, số cụm có thể đổi. ARI vẫn so sánh được hai phân hoạch trên cùng điểm, nhưng cần báo số cụm để giải thích. Một ARI vừa phải có thể đến từ việc một cụm tách thành hai cụm con chứ không nhất thiết toàn bộ cấu trúc bị phá vỡ.

Trong trường hợp này, xem thêm:

- Jaccard giữa cụm cha và các cụm con.
- Ma trận giao giữa thành viên của hai phân hoạch.
- Co-association của các điểm.
- Tính liên tục của mô tả nghiệp vụ qua các mức tham số.

### 9.4. Điểm nhiễu trong DBSCAN

Không gộp mọi điểm noise vào một “siêu cụm” mà không giải thích. Hãy báo tỷ lệ noise riêng và tính độ ổn định trên:

1. Toàn bộ điểm, với noise là một nhãn đặc biệt — để biết kết quả tổng thể thay đổi ra sao.
2. Các điểm được gán cụm ở cả hai lần chạy — để xem cấu trúc của các cụm thực sự được phát hiện.

Hai kết quả trả lời hai câu hỏi khác nhau. Nếu loại noise, luôn báo tỷ lệ điểm còn lại để tránh tạo ấn tượng stability cao chỉ vì đã bỏ nhiều điểm khó phân cụm.

## 10. Kết hợp stability với validity và nghiệp vụ

Một bảng đánh giá cấu hình có thể gồm:

| Nhóm bằng chứng | Chỉ số/quan sát | Câu hỏi |
| --- | --- | --- |
| Stability tổng thể | Median ARI/AMI, phân vị thấp | Phân hoạch có lặp lại qua perturbation? |
| Stability theo cụm | Jaccard, cluster matching | Cụm quan trọng có giữ thành viên? |
| Quan hệ điểm | Co-association | Điểm nào thường đi cùng nhau hoặc ở ranh giới? |
| Độ tách biệt | Silhouette, Davies–Bouldin, Calinski–Harabasz | Cụm có gọn và tách theo metric đã chọn? |
| Cấu trúc | Số cụm, kích thước, tỷ lệ noise | Có cụm quá nhỏ/lớn hoặc quá nhiều noise? |
| Ý nghĩa nghiệp vụ | Profile, khả năng hành động | Các nhóm có khác biệt hữu ích? |
| Vận hành | Thời gian, bộ nhớ, độ ổn định theo thời gian | Có thể chạy lại và duy trì được? |

Silhouette đo mức gần với cụm của chính điểm so với cụm gần nhất khác; Davies–Bouldin và Calinski–Harabasz cũng đánh giá hình dạng/tách biệt theo các giả định riêng. Chúng không phải chỉ số thay thế ARI. Một cấu hình có silhouette cao không nhất thiết ổn định qua lấy mẫu; một cấu hình ổn định không nhất thiết có silhouette cao.

Với dữ liệu có cụm không lồi hoặc mật độ khác nhau, silhouette dựa trên khoảng cách trung bình có thể không phản ánh tốt cấu trúc. Chọn validity metric phù hợp thuật toán và hình dạng cụm.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| So sánh trực tiếp số nhãn cụm | Nhãn đổi tên giữa các lần chạy dù phân hoạch giống nhau | Dùng ARI/AMI hoặc matching cụm |
| So sánh hai tập điểm khác nhau | Chỉ số không đo cùng đối tượng | Dùng tập tham chiếu chung hoặc intersection |
| Chỉ chạy một seed | Bỏ qua biến động khởi tạo | Lặp nhiều seed và báo phân phối |
| Đổi nhiều yếu tố cùng lúc | Không biết nguồn gây thay đổi | Perturb từng yếu tố có kiểm soát |
| Chỉ báo ARI trung bình | Che giấu các lần chạy rất bất ổn | Báo median và phân vị thấp/cao |
| Coi ARI cao là bằng chứng cụm tốt | Một cụm duy nhất cũng có thể ổn định | Kết hợp số cụm, validity và nghiệp vụ |
| Dùng NMI mà không điều chỉnh ngẫu nhiên | Có thể đánh giá cao phân hoạch có nhiều cụm | Cân nhắc ARI/AMI và ghi rõ metric |
| Bỏ qua cụm nhỏ | Cụm hiếm quan trọng có thể biến mất | Kiểm tra Jaccard và kích thước từng cụm |
| Gộp mọi điểm DBSCAN noise thành một cụm mà không báo | Làm sai lệch diễn giải stability | Báo noise rate và phân tích riêng |
| Dùng cùng dữ liệu để fit scaler ở mọi lần chạy | Perturbation không phản ánh pipeline thực tế | Fit preprocessing riêng trong mỗi lần fit |
| Chọn tham số chỉ để tối đa stability | Có thể chọn phân hoạch quá thô | Tối ưu đồng thời validity và usefulness |
| Xem mọi cặp ARI là độc lập | Sai khi suy luận thống kê | Ghi nhận phụ thuộc giữa các cặp, resample ở cấp lần chạy nếu cần |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Thiết kế resampling

Bạn có dữ liệu 5.000 khách hàng và muốn kiểm tra K-Means với k=4.

Hãy đề xuất:

1. Cách chia tập phát triển và tập tham chiếu.
2. Tỷ lệ subsample và số lần lặp ban đầu.
3. Cách giữ preprocessing nhất quán giữa các lần chạy.
4. Cách so sánh phân hoạch trên cùng tập điểm.

### Bài 2 — Diễn giải ARI

Hai phân hoạch trên cùng 300 điểm có ARI = 0,92. Một phân hoạch dùng nhãn 0,1,2; phân hoạch còn lại dùng nhãn 2,0,1.

1. Vì sao việc đổi số nhãn không ảnh hưởng ARI?
2. ARI = 0,92 cho thấy điều gì?
3. Cần xem thêm những thông tin nào trước khi kết luận cụm hữu ích?

### Bài 3 — Đọc stability distribution

Ba cấu hình có kết quả:

| Cấu hình | Median ARI | Phân vị 10% | Số cụm |
| --- | ---: | ---: | ---: |
| A | 0,91 | 0,84 | 2 |
| B | 0,88 | 0,72 | 4 |
| C | 0,95 | 0,30 | 1–5 |

1. Cấu hình nào có độ ổn định điển hình cao nhất?
2. Vì sao C cần được kiểm tra kỹ dù median cao?
3. Nếu bài toán cần 3–5 phân khúc có thể hành động, bạn sẽ đánh giá A và B thế nào?

### Bài 4 — DBSCAN và noise

Hai lần chạy DBSCAN trên cùng 1.000 điểm:

- Lần 1: 3 cụm, 10% noise.
- Lần 2: 4 cụm, 35% noise.

Nêu các chỉ số và phân tích cần thực hiện trước khi so sánh ARI. Vì sao cần báo noise rate riêng?

### Bài 5 — Thay đổi tham số

Với K-Means, bạn thử k=3, 4, 5 và nhiều seed. Hãy thiết kế thí nghiệm để tách:

1. Biến động do khởi tạo.
2. Biến động do lấy mẫu.
3. Biến động do thay đổi k.

Nêu cách so sánh mỗi trường hợp trên cùng tập quan sát.

### Bài 6 — Chọn cấu hình phân cụm

Một cấu hình có ARI cao nhưng silhouette thấp và tạo một cụm chiếm 95% dữ liệu. Cấu hình khác có ARI thấp hơn một chút, silhouette tốt hơn, kích thước cụm hợp lý và profile nhóm dễ diễn giải.

Bạn sẽ cần thêm bằng chứng gì để lựa chọn? Giải thích vì sao không nên tối đa stability một cách độc lập.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Có thể chia ngẫu nhiên dữ liệu không nhãn thành tập phát triển và tập tham chiếu, chẳng hạn 75/25. Lấy 80% tập phát triển không hoàn lại, lặp 20–30 lần như điểm khởi đầu. Đặt scaler trong Pipeline để fit riêng trên từng mẫu con. Fit từng K-Means trên mẫu con rồi dùng predict gán cụm cho cùng tập tham chiếu; so sánh các vector nhãn bằng ARI/AMI.

**Bài 2.** ARI dựa trên quan hệ cặp điểm và bất biến với hoán vị tên nhãn. 0,92 cho thấy hai phân hoạch rất giống nhau trên tập đang xét. Cần xem số cụm, kích thước cụm, validity metric, Jaccard theo cụm, profile nghiệp vụ và stability trên các mẫu/seed khác.

**Bài 3.** C có median cao nhất nhưng phân vị 10% thấp và số cụm biến động từ 1 đến 5, cho thấy có những perturbation làm cấu trúc thay đổi mạnh. A ổn định hơn theo phân vị nhưng chỉ có 2 cụm, có thể không đáp ứng mục tiêu 3–5 nhóm. B có 4 cụm và mức ổn định khá; cần kiểm tra validity, kích thước và ý nghĩa cụm trước khi chọn.

**Bài 4.** Báo số cụm, noise rate, kích thước từng cụm và ARI/AMI trên cùng 1.000 điểm. Có thể tính thêm ARI trên phần điểm được gán cụm ở cả hai lần chạy, nhưng phải báo tỷ lệ điểm còn lại. Noise rate cần báo riêng vì nhiều điểm chuyển thành noise có thể làm thay đổi ý nghĩa của ARI toàn bộ.

**Bài 5.** (1) Giữ nguyên mẫu fit, đổi random_state/init để đo khởi tạo. (2) Giữ random_state cố định, lấy các mẫu con khác nhau để đo sampling. (3) Dùng cùng mẫu con và tập tham chiếu, đổi k để đo độ nhạy tham số. Trong mọi trường hợp, so sánh nhãn trên cùng tập tham chiếu bằng ARI/AMI.

**Bài 6.** Cần xem kích thước cụm, tỷ lệ điểm bị gom vào cụm lớn, validity metric phù hợp, profile theo biến gốc, tính hữu ích và độ ổn định theo thời gian/nhóm. Cấu hình thứ hai có thể phù hợp hơn nếu các cụm có ý nghĩa và đủ ổn định. Stability là một tiêu chí về độ lặp lại, không thay thế chất lượng và mục tiêu nghiệp vụ.

</details>

## Tổng kết

- Độ ổn định cụm đo mức nhất quán của phân hoạch khi thay đổi mẫu, seed, tham số hoặc dữ liệu theo thời gian.
- Subsampling không hoàn lại là cách đơn giản để bắt đầu; bootstrap cần theo dõi ID gốc và ảnh hưởng của bản sao.
- Muốn so sánh hai phân hoạch, phải gán nhãn cho cùng tập quan sát. K-Means có thể dự đoán trên tập tham chiếu; DBSCAN thường cần so sánh trên phần giao.
- ARI/AMI bất biến với việc đổi tên nhãn cụm. Jaccard giúp kiểm tra từng cụm; co-association cho biết hai điểm thường đi cùng nhau đến mức nào.
- Thay đổi k, eps, min_samples, linkage hoặc n_components có thể làm số cụm và thành viên thay đổi; hãy perturb từng yếu tố có kiểm soát.
- Báo phân phối stability, số cụm, kích thước cụm và tỷ lệ noise. Với DBSCAN, không che giấu điểm noise trong một nhãn chung.
- Độ ổn định cao không bảo đảm cụm tốt. Hãy kết hợp stability với validity, profile dữ liệu, khả năng hành động và chi phí vận hành.

Một cấu trúc cụm đáng tin cậy cần lặp lại đủ tốt dưới những thay đổi hợp lý, đồng thời tạo ra nhóm có ý nghĩa với bài toán. Hãy xem độ ổn định như một phần của bằng chứng đánh giá, không phải mục tiêu duy nhất của phân cụm.
