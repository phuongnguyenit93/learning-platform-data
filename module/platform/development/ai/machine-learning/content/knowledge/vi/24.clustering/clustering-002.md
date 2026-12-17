# K-means với khởi tạo, số cụm và ảnh hưởng của scaling

Trong mô-đun **AI_MACHINE_LEARNING**, phân cụm là cách tìm cấu trúc trong dữ liệu khi chưa có nhãn mục tiêu. Thay vì học cách dự đoán một lớp đã biết, thuật toán nhóm các quan sát có đặc trưng gần nhau để hỗ trợ khám phá phân khúc, phát hiện mẫu hành vi, tóm tắt dữ liệu hoặc tạo đặc trưng cho bước phân tích tiếp theo. **K-means** là một trong những thuật toán phân cụm phổ biến nhờ ý tưởng đơn giản, tốc độ tốt và kết quả tương đối dễ diễn giải.

K-means tìm \(K\) tâm cụm sao cho tổng bình phương khoảng cách từ mỗi quan sát đến tâm cụm được gán là nhỏ nhất. Kết quả phụ thuộc vào cách khởi tạo tâm ban đầu, số cụm \(K\), thang đo đặc trưng và hình dạng thực tế của dữ liệu. Nếu khởi tạo không tốt, thuật toán có thể dừng ở nghiệm cục bộ; nếu chọn \(K\) không phù hợp, các cụm có thể bị chia quá nhỏ hoặc gộp quá rộng; nếu không scaling, biến có đơn vị lớn có thể chi phối khoảng cách.

Bài thuộc chương **Phân cụm**, tập trung vào K-means với khởi tạo, số cụm và ảnh hưởng của scaling. Người học sẽ hiểu hàm mục tiêu và thuật toán Lloyd, so sánh random initialization với k-means++, chọn số cụm bằng nhiều bằng chứng, thiết kế preprocessing phù hợp và đánh giá kết quả trên dữ liệu thực tế.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích mục tiêu tối ưu và cách K-means gán điểm vào cụm.
2. Mô tả hai bước assignment và update trong thuật toán Lloyd.
3. Phân biệt khởi tạo ngẫu nhiên với k-means++ và giải thích vai trò của n_init.
4. Hiểu vì sao K-means có thể hội tụ về nghiệm cục bộ và phụ thuộc random_state.
5. Chọn số cụm bằng elbow, silhouette, độ ổn định và hiểu biết miền.
6. Giải thích vì sao scaling làm thay đổi khoảng cách và cấu trúc cụm.
7. Lựa chọn cách xử lý biến số, biến danh mục, outlier và missing phù hợp.
8. Đánh giá phân cụm bằng inertia, silhouette và các chỉ số nội bộ khác.
9. Nhận diện các hình dạng dữ liệu mà K-means không mô hình hóa tốt.
10. Xây dựng pipeline K-means có thể tái lập và áp dụng cho dữ liệu mới.

## 2. Bài toán phân cụm và trực giác K-means

Giả sử có \(n\) quan sát, mỗi quan sát được biểu diễn bằng \(p\) đặc trưng số:

\[
X=\{\mathbf{x}_1,\mathbf{x}_2,\ldots,\mathbf{x}_n\},
\qquad \mathbf{x}_i\in\mathbb{R}^p.
\]

Ta muốn chia các quan sát thành \(K\) nhóm sao cho các điểm trong cùng nhóm gần nhau theo một thước đo khoảng cách, thường là Euclidean distance.

K-means đại diện mỗi cụm bằng một **centroid** (tâm cụm), là vector trung bình của các điểm thuộc cụm. Thuật toán gán mỗi điểm vào centroid gần nhất, sau đó tính lại centroid theo các điểm vừa được gán.

### 2.1. Ví dụ trực quan

Giả sử một cửa hàng có dữ liệu khách hàng gồm số lần mua hàng mỗi tháng và giá trị chi tiêu trung bình. Không có nhãn “khách hàng tiết kiệm”, “khách hàng thường xuyên” hoặc “khách hàng giá trị cao”. K-means có thể nhóm các khách hàng theo mức độ gần nhau trong không gian hai đặc trưng.

Kết quả phân cụm có thể giúp nhóm marketing khám phá hành vi, nhưng tên cụm phải được đặt sau khi xem đặc trưng và kiểm tra tính ổn định. Thuật toán chỉ tạo mã cụm 0, 1, 2; nó không tự biết ý nghĩa nghiệp vụ của từng nhóm.

### 2.2. K-means không dùng nhãn trong quá trình học

K-means là thuật toán học không giám sát. Nhãn thật nếu có thường chỉ được dùng sau khi phân cụm để đánh giá mức độ tương đồng giữa cụm và phân loại đã biết. Không dùng nhãn đó để chọn tâm hoặc gán cụm trong quá trình fit nếu mục tiêu là đánh giá phân cụm không giám sát.

## 3. Hàm mục tiêu của K-means

K-means tối thiểu hóa tổng bình phương khoảng cách từ mỗi điểm đến centroid của cụm được gán:

\[
J(C,\boldsymbol{\mu})
=
\sum_{k=1}^{K}
\sum_{\mathbf{x}_i\in C_k}
\|\mathbf{x}_i-\boldsymbol{\mu}_k\|_2^2,
\]

trong đó:

- \(C_k\) là tập điểm thuộc cụm \(k\);
- \(\boldsymbol{\mu}_k\) là centroid của cụm \(k\);
- \(K\) là số cụm;
- \(\|\cdot\|_2\) là chuẩn Euclidean.

Có thể viết bằng biến gán \(r_{ik}\):

\[
r_{ik}\in\{0,1\},\qquad
\sum_{k=1}^{K}r_{ik}=1,
\]

và:

\[
J=
\sum_{i=1}^{n}\sum_{k=1}^{K}
r_{ik}\|\mathbf{x}_i-\boldsymbol{\mu}_k\|_2^2.
\]

Mỗi điểm được gán vào đúng một cụm. K-means tối ưu đồng thời việc gán điểm và vị trí centroid, nhưng không giải trực tiếp bài toán tổ hợp toàn cục một cách chính xác trong thời gian thực tế; thuật toán Lloyd giải bằng cách luân phiên hai bước.

### 3.1. Vì sao centroid là trung bình?

Với một cụm cố định \(C_k\), ta cần tìm vector \(\boldsymbol{\mu}_k\) để tối thiểu hóa:

\[
\sum_{\mathbf{x}_i\in C_k}
\|\mathbf{x}_i-\boldsymbol{\mu}_k\|_2^2.
\]

Nghiệm là trung bình cộng của các điểm trong cụm:

\[
\boldsymbol{\mu}_k
=
\frac{1}{|C_k|}
\sum_{\mathbf{x}_i\in C_k}\mathbf{x}_i.
\]

Do đó, centroid có thể không trùng với một quan sát thực tế. Đây là điểm khác với K-medoids, nơi đại diện cụm là một quan sát cụ thể.

### 3.2. Inertia

Trong scikit-learn, tổng bình phương khoảng cách trong cụm được gọi là **inertia**. Giá trị này tương ứng với hàm mục tiêu K-means tại nghiệm tìm được.

Inertia càng nhỏ nghĩa là các điểm càng gần centroid theo thang đo đang dùng. Tuy nhiên, inertia luôn có xu hướng không tăng khi tăng \(K\), vì thêm cụm cho phép mô hình mô tả dữ liệu chi tiết hơn. Nếu đặt mỗi điểm thành một cụm, inertia có thể bằng 0. Vì vậy, không thể chọn \(K\) chỉ bằng cách lấy inertia nhỏ nhất.

## 4. Thuật toán Lloyd: assignment và update

Một cách triển khai K-means phổ biến là thuật toán Lloyd. Quy trình bắt đầu từ \(K\) centroid ban đầu rồi lặp hai bước.

### 4.1. Bước assignment

Với centroid hiện tại \(\boldsymbol{\mu}_1,\ldots,\boldsymbol{\mu}_K\), gán mỗi điểm vào centroid gần nhất:

\[
c_i=
\arg\min_{k\in\{1,\ldots,K\}}
\|\mathbf{x}_i-\boldsymbol{\mu}_k\|_2^2.
\]

Bước này giữ centroid cố định và cập nhật nhãn cụm của các điểm.

### 4.2. Bước update

Sau khi gán, tính lại centroid của từng cụm bằng trung bình các điểm hiện thuộc cụm đó:

\[
\boldsymbol{\mu}_k
=
\frac{1}{|C_k|}
\sum_{\mathbf{x}_i\in C_k}\mathbf{x}_i.
\]

Bước này giữ nhãn cụm cố định và cập nhật vị trí centroid.

### 4.3. Điều kiện dừng

Thuật toán có thể dừng khi:

- Nhãn cụm không còn thay đổi;
- Mức dịch chuyển centroid nhỏ hơn ngưỡng tolerance;
- Hàm mục tiêu cải thiện rất ít theo tiêu chí dừng;
- Đạt số vòng lặp tối đa.

Mỗi bước assignment và update không làm hàm mục tiêu tăng trong thuật toán Lloyd chuẩn, nhưng thuật toán có thể dừng ở một nghiệm cục bộ. Nghiệm cuối phụ thuộc vào centroid khởi tạo.

### 4.4. Một vòng lặp bằng tay

Giả sử có các điểm một chiều:

\[
X=\{1,2,8,9\},\qquad K=2.
\]

Khởi tạo hai centroid:

\[
\mu_1=1,\qquad \mu_2=8.
\]

Assignment gần nhất tạo hai nhóm \(\{1,2\}\) và \(\{8,9\}\). Update cho:

\[
\mu_1=\frac{1+2}{2}=1.5,\qquad
\mu_2=\frac{8+9}{2}=8.5.
\]

Ở vòng tiếp theo, assignment không đổi, nên thuật toán đã ổn định. Ví dụ đơn giản này cho thấy hai bước luân phiên hoạt động như thế nào; dữ liệu nhiều chiều có thể có nhiều cấu hình cục bộ khác nhau.

## 5. Khởi tạo centroid và ảnh hưởng đến kết quả

K-means cần chọn centroid trước khi bắt đầu Lloyd. Khởi tạo không tốt có thể khiến các cụm ban đầu tập trung vào một vùng hoặc bỏ qua một nhóm tự nhiên.

### 5.1. Khởi tạo random

Một cách đơn giản là chọn ngẫu nhiên \(K\) quan sát làm centroid ban đầu, hoặc khởi tạo theo một quy tắc ngẫu nhiên khác tùy triển khai.

Ưu điểm:

- Đơn giản;
- Chi phí khởi tạo thấp;
- Tạo được nhiều nghiệm khác nhau khi thay seed.

Giới hạn:

- Có thể chọn nhiều centroid gần nhau;
- Có thể bỏ sót một vùng dữ liệu;
- Chất lượng nghiệm thay đổi đáng kể theo lần chạy.

### 5.2. Khởi tạo k-means++

k-means++ chọn centroid ban đầu theo cách tăng khả năng phân tán chúng ra các vùng dữ liệu:

1. Chọn centroid đầu tiên ngẫu nhiên từ các quan sát.
2. Với mỗi điểm, tính khoảng cách bình phương tới centroid gần nhất đã chọn, ký hiệu \(D(\mathbf{x})^2\).
3. Chọn centroid tiếp theo với xác suất tỷ lệ với \(D(\mathbf{x})^2\).
4. Lặp cho đến khi có đủ \(K\) centroid.

Xác suất chọn một điểm có thể viết:

\[
P(\mathbf{x}_i\text{ được chọn})
=
\frac{D(\mathbf{x}_i)^2}
{\sum_jD(\mathbf{x}_j)^2}.
\]

Điểm xa các centroid hiện có có xác suất được chọn cao hơn. Điều này thường tạo khởi tạo tốt hơn random đơn giản và có bảo đảm lý thuyết về chất lượng kỳ vọng của nghiệm khởi tạo so với optimum, dưới các giả định của thuật toán.

k-means++ không bảo đảm tìm được nghiệm toàn cục tối ưu. Sau khởi tạo, Lloyd vẫn có thể hội tụ tới một nghiệm cục bộ.

### 5.3. Greedy k-means++ trong thư viện

Một số triển khai, bao gồm scikit-learn, dùng biến thể greedy k-means++: ở mỗi bước, thuật toán thử một số ứng viên được lấy theo phân phối D-squared rồi chọn ứng viên giảm inertia tốt nhất trong số đó. Đây là một cải tiến thực dụng so với chỉ lấy một ứng viên.

Khi ghi tài liệu hoặc tái lập thí nghiệm, cần lưu phiên bản thư viện và cấu hình khởi tạo vì chi tiết triển khai có thể khác giữa các thư viện.

### 5.4. So sánh random và k-means++

| Tiêu chí | Random initialization | k-means++ |
|---|---|---|
| Cách chọn tâm | Ngẫu nhiên theo quy tắc triển khai | Chọn tuần tự, ưu tiên điểm xa tâm đã chọn |
| Nguy cơ tâm ban đầu gần nhau | Có thể cao | Thường thấp hơn |
| Chất lượng ban đầu | Biến động | Thường tốt hơn |
| Chi phí khởi tạo | Thấp | Cao hơn một chút |
| Bảo đảm nghiệm toàn cục | Không | Không |
| Khuyến nghị thực hành | Dùng để đối chiếu hoặc khi có lý do | Baseline khởi tạo thường nên thử đầu tiên |

## 6. n_init: chạy nhiều lần để tránh nghiệm xấu

Ngay cả với k-means++, lựa chọn ngẫu nhiên vẫn có thể tạo các nghiệm khác nhau. Tham số **n_init** quy định số lần chạy K-means với các khởi tạo khác nhau.

Mỗi lần chạy:

1. Tạo một bộ centroid ban đầu;
2. Chạy Lloyd đến khi dừng;
3. Tính inertia;
4. Giữ lại nghiệm có inertia nhỏ nhất trong các lần chạy.

Vì vậy, n_init giúp giảm khả năng chọn phải nghiệm cục bộ kém do khởi tạo. Nó không làm thuật toán trở thành tối ưu toàn cục.

### 6.1. Chọn n_init

- n_init thấp: ít chi phí hơn nhưng kết quả nhạy với lần khởi tạo;
- n_init cao: tăng cơ hội tìm nghiệm tốt hơn nhưng tốn thời gian;
- Dữ liệu có nhiều vùng tách biệt hoặc cấu trúc phức tạp có thể cần nhiều lần khởi tạo hơn.

Trong scikit-learn, hành vi mặc định của **n_init="auto"** phụ thuộc loại init và phiên bản. Để kết quả rõ ràng và dễ tái lập, có thể chỉ định một số nguyên, ví dụ **n_init=20**, rồi điều chỉnh theo quy mô dữ liệu và ngân sách.

### 6.2. random_state

**random_state** kiểm soát nguồn ngẫu nhiên của khởi tạo và một số bước lấy mẫu. Cố định seed giúp tái lập một lần chạy, nhưng không chứng minh kết quả ổn định.

Khi đánh giá độ ổn định, hãy chạy nhiều seed khác nhau và so sánh inertia, silhouette, kích thước cụm, centroid và mức trùng khớp phân cụm. Không chỉ cố định một seed rồi xem đó là bằng chứng duy nhất.

## 7. Chọn số cụm K

K là siêu tham số quan trọng. K quá nhỏ có thể gộp các nhóm khác nhau; K quá lớn có thể chia một nhóm tự nhiên thành nhiều mảnh khó diễn giải.

Không có một chỉ số đơn lẻ luôn xác định được K đúng. Cần kết hợp chất lượng hình học, độ ổn định, kích thước cụm và mục tiêu sử dụng.

### 7.1. Elbow method

Chạy K-means với nhiều giá trị K, ghi inertia và vẽ inertia theo K. Khi tăng K, inertia giảm. Elbow method tìm vùng mà tốc độ giảm bắt đầu chậm lại.

Trực giác: trước điểm khuỷu, thêm cụm cải thiện đáng kể độ chặt; sau điểm đó, lợi ích biên nhỏ dần.

Giới hạn:

- Không phải lúc nào đường cong cũng có khuỷu rõ;
- Điểm khuỷu có thể mang tính chủ quan;
- Inertia phụ thuộc scale và kích thước dữ liệu;
- Elbow không đo trực tiếp khả năng sử dụng hoặc ý nghĩa nghiệp vụ của cụm.

### 7.2. Silhouette score

Với mỗi điểm \(i\):

- \(a(i)\): khoảng cách trung bình từ điểm đó tới các điểm khác trong cùng cụm;
- \(b(i)\): khoảng cách trung bình nhỏ nhất từ điểm đó tới các điểm trong một cụm khác.

Silhouette của điểm là:

\[
s(i)=\frac{b(i)-a(i)}
{\max(a(i),b(i))}.
\]

Giá trị nằm trong khoảng \([-1,1]\):

- Gần \(1\): điểm gần cụm của mình và xa cụm khác;
- Gần \(0\): điểm nằm gần ranh giới giữa các cụm;
- Nhỏ hơn \(0\): điểm có thể được gán vào cụm không phù hợp.

Silhouette trung bình là trung bình \(s(i)\) trên các điểm. Giá trị cao thường biểu thị cụm chặt và tách nhau theo metric đang dùng.

Silhouette chỉ được định nghĩa khi số cụm thực tế ít nhất là 2 và nhỏ hơn số mẫu. Với K=1 không thể tính silhouette.

### 7.3. Hạn chế của silhouette

Silhouette dùng khoảng cách, nên cũng bị ảnh hưởng bởi scaling và hình dạng cụm. Nó có thể ưu tiên các cụm nhỏ, tách biệt rõ và không phản ánh tốt cấu trúc có mật độ khác nhau hoặc hình dạng phi cầu.

Không nên chọn K chỉ vì silhouette trung bình cao nhất. Hãy xem silhouette theo từng cụm, kích thước cụm và các điểm có silhouette âm.

### 7.4. Các chỉ số nội bộ khác

**Davies–Bouldin Index (DBI):** so sánh mức phân tán trong cụm với khoảng cách giữa các cụm. Giá trị thấp hơn thường tốt hơn.

**Calinski–Harabasz Index (CHI):** tỷ lệ giữa độ phân tán giữa cụm và trong cụm, có điều chỉnh theo số cụm và số mẫu. Giá trị cao hơn thường tốt hơn.

Các chỉ số này cũng có giả định hình học và có thể ưu tiên những cấu trúc cụm nhất định. Nên dùng như bằng chứng bổ sung, không thay thế kiểm tra nghiệp vụ.

### 7.5. Gap statistic

Gap statistic so sánh mức độ chặt của cụm quan sát với mức chặt kỳ vọng từ dữ liệu tham chiếu không có cấu trúc cụm tương tự. Nó giúp đánh giá liệu việc tăng K có cải thiện nhiều hơn mức có thể mong đợi do ngẫu nhiên hay không.

Cách tính thường cần tạo nhiều bộ dữ liệu tham chiếu và chạy phân cụm nhiều lần, nên tốn chi phí hơn elbow đơn giản. Khi sử dụng, cần ghi rõ cách tạo phân phối tham chiếu và quy tắc chọn K.

### 7.6. Độ ổn định qua lần chạy

Một lựa chọn K hữu ích thường tạo ra các cụm tương đối ổn định khi:

- Thay random seed;
- Lấy mẫu lại một phần dữ liệu;
- Thay đổi nhỏ tập huấn luyện;
- Chạy trên một giai đoạn dữ liệu gần kề.

Có thể so sánh nhãn cụm giữa hai lần chạy bằng Adjusted Rand Index (ARI) hoặc Normalized Mutual Information (NMI). Các chỉ số này không yêu cầu mã cụm giống nhau theo thứ tự, vì nhãn cụm chỉ là định danh.

Độ ổn định không tự chứng minh cụm có ý nghĩa nghiệp vụ; một cấu trúc sai nhưng ổn định vẫn có thể tồn tại.

### 7.7. Ý nghĩa nghiệp vụ và khả năng hành động

Nếu kết quả được dùng để thiết kế chiến dịch, số cụm cần phù hợp với khả năng vận hành. Một mô hình tạo ra 30 cụm nhỏ có thể có silhouette tốt nhưng không giúp đội ngũ triển khai hành động khác nhau.

Nên xem:

- Kích thước từng cụm;
- Đặc trưng đại diện của mỗi cụm;
- Mức độ khác biệt giữa các cụm;
- Khả năng mô tả bằng ngôn ngữ nghiệp vụ;
- Chi phí và hành động có thể thực hiện;
- Tính ổn định theo thời gian.

## 8. Scaling và ảnh hưởng tới khoảng cách

K-means thường dùng Euclidean distance. Do đó, thang đo đặc trưng ảnh hưởng trực tiếp tới khoảng cách và centroid.

Giả sử một bộ dữ liệu có tuổi khoảng 18 đến 80, thu nhập khoảng 5 triệu đến 200 triệu và số lần mua khoảng 0 đến 30. Nếu dùng giá trị gốc, chênh lệch thu nhập có thể lớn hơn nhiều về mặt số học và chi phối khoảng cách. Thuật toán có thể tạo cụm chủ yếu theo thu nhập, gần như bỏ qua tuổi và số lần mua.

Đây không nhất thiết là sai nếu mục tiêu thật sự ưu tiên thu nhập. Nhưng nếu các biến cần đóng góp cân bằng, cần scaling hoặc thiết kế trọng số đặc trưng.

### 8.1. StandardScaler

Chuẩn hóa z-score:

\[
z_{ij}=\frac{x_{ij}-\mu_j}{s_j},
\]

trong đó \(\mu_j\) và \(s_j\) được ước lượng trên tập dữ liệu dùng để fit scaler.

Sau scaling, mỗi biến có trung bình gần 0 và độ lệch chuẩn gần 1 trên tập fit. Khoảng cách Euclidean khi đó phản ánh độ lệch theo số độ lệch chuẩn thay vì đơn vị đo gốc.

Ưu điểm:

- Hữu ích khi các biến liên tục có đơn vị khác nhau;
- Phù hợp với nhiều bài toán clustering trên dữ liệu số;
- Giúp một biến có scale lớn không tự động áp đảo.

Giới hạn:

- Nhạy với outlier vì mean và standard deviation bị ảnh hưởng;
- Không biến phân phối lệch thành Gaussian;
- Có thể làm giảm ý nghĩa của biến có độ biến thiên nhỏ nhưng rất quan trọng nếu không cân nhắc nghiệp vụ.

### 8.2. MinMaxScaler

MinMaxScaler thường đưa giá trị về một khoảng như [0,1]:

\[
x'=\frac{x-x_{\min}}{x_{\max}-x_{\min}}.
\]

Cách này hữu ích khi cần một khoảng cố định và dữ liệu không có outlier quá lớn. Tuy nhiên, một điểm cực trị có thể kéo giãn khoảng, làm phần lớn quan sát bị dồn gần nhau.

### 8.3. RobustScaler

RobustScaler dùng median và khoảng phân vị, thường ít nhạy với outlier hơn StandardScaler:

\[
x'=\frac{x-\operatorname{median}(x)}
{Q_{0.75}(x)-Q_{0.25}(x)}.
\]

Đây có thể là lựa chọn đáng thử khi dữ liệu có đuôi dài hoặc ngoại lệ hợp lệ. Nhưng scaling robust không loại bỏ outlier; điểm cực trị vẫn có thể ảnh hưởng tới khoảng cách Euclidean.

### 8.4. Không phải mọi đặc trưng đều cần scale giống nhau

- Biến số liên tục thường cần xem xét scaling;
- Biến nhị phân có thể giữ 0/1 nếu khoảng cách của chúng mang ý nghĩa phù hợp;
- Biến danh mục không nên tùy tiện gán số nguyên rồi coi chênh lệch số là khoảng cách;
- One-hot encoding tạo khoảng cách kiểu Hamming trong không gian Euclidean, nhưng một trường có nhiều cột có thể đóng góp nhiều hơn;
- Biến có trọng số nghiệp vụ có thể cần được scale có chủ đích.

Scaling là một phần của định nghĩa khoảng cách, không chỉ là thao tác kỹ thuật trước khi chạy thuật toán.

## 9. Outlier, missing và đặc trưng tương quan

### 9.1. Outlier

K-means tối thiểu hóa bình phương khoảng cách, nên điểm xa centroid có đóng góp rất lớn vào inertia. Một vài outlier có thể kéo centroid ra khỏi vùng tập trung của phần lớn dữ liệu.

Cách xử lý cần dựa trên hiểu biết dữ liệu:

- Kiểm tra lỗi nhập liệu và đơn vị;
- Xác định outlier có hợp lệ hay không;
- Cân nhắc biến đổi log cho biến lệch mạnh;
- Thử RobustScaler;
- So sánh với K-medoids hoặc thuật toán ít nhạy với outlier hơn;
- Báo cáo kết quả có và không có quy tắc xử lý outlier hợp lệ.

Không tự động xóa các điểm xa cụm vì đó có thể là trường hợp hiếm nhưng quan trọng.

### 9.2. Missing values

KMeans trong scikit-learn không tự xử lý NaN. Cần impute hoặc thiết kế cách xử lý missing trước khi tính khoảng cách.

Nếu dùng median imputation, nên cân nhắc thêm missing indicator khi việc thiếu có ý nghĩa. Imputer phải được fit trên tập dữ liệu huấn luyện hoặc phần fit của quy trình, rồi dùng lại cho dữ liệu mới.

### 9.3. Đặc trưng tương quan

Nếu hai biến mang thông tin gần như trùng nhau, chúng có thể làm một khía cạnh của dữ liệu được tính trọng số hai lần trong khoảng cách Euclidean.

Có thể:

- Loại một biến dư thừa;
- Dùng PCA để giảm chiều hoặc tạo trục trực giao;
- Nhóm đặc trưng và cân bằng trọng số giữa nhóm;
- Giữ cả hai nếu chúng đại diện cho hai khía cạnh nghiệp vụ có chủ đích.

PCA và feature selection cũng phải được fit trong pipeline. Nếu chọn số thành phần PCA, cần đánh giá cùng K.

## 10. K-means và hình dạng cụm

K-means thường phù hợp hơn khi các cụm tương đối lồi, gần hình cầu trong không gian Euclidean đã scale và có kích thước/phương sai không quá khác biệt.

### 10.1. Cụm hình cầu hoặc lồi

K-means chia không gian theo các vùng gần centroid. Ranh giới giữa hai centroid là một siêu phẳng trung trực. Vì vậy, các cụm được tạo có xu hướng là các vùng Voronoi lồi.

Nếu dữ liệu có các nhóm compact và tách tương đối rõ, K-means có thể hoạt động tốt.

### 10.2. Cụm có mật độ hoặc kích thước khác nhau

Nếu một cụm rất rộng và một cụm rất chặt, K-means có thể chia cụm rộng thành nhiều phần hoặc gộp cụm chặt vào nhóm khác. Hàm mục tiêu bình phương khoảng cách có thể ưu tiên giảm lỗi của cụm lớn.

### 10.3. Cụm phi lồi

Với dữ liệu dạng hai vòng tròn đồng tâm hoặc hình lưỡi liềm, K-means thường không tìm được các cụm theo hình dạng mong muốn vì centroid và ranh giới tuyến tính giữa centroid không mô tả được cấu trúc phi lồi.

Có thể cân nhắc DBSCAN, HDBSCAN, spectral clustering hoặc mô hình hỗn hợp Gaussian tùy cấu trúc và mục tiêu.

### 10.4. Cụm có nhiều outlier

Nếu dữ liệu có nhiều điểm nhiễu hoặc nhóm mật độ thấp, K-means có thể bị kéo bởi outlier. DBSCAN hoặc HDBSCAN có thể hữu ích khi muốn xác định vùng mật độ và đánh dấu nhiễu, nhưng các thuật toán đó có siêu tham số và giả định riêng.

## 11. Đánh giá chất lượng phân cụm

Không có nhãn thật thì đánh giá khó hơn phân loại có giám sát. Nên kết hợp chỉ số nội bộ, độ ổn định và kiểm tra ý nghĩa nghiệp vụ.

### 11.1. Inertia

Inertia đo tổng bình phương khoảng cách trong cụm. Nó hữu ích để theo dõi mức độ chặt của cụm nhưng giảm khi tăng K, vì vậy không phải tiêu chí độc lập để chọn K.

### 11.2. Silhouette

Silhouette đánh giá mức gần trong cụm so với cụm gần nhất khác. Nên xem cả trung bình và phân phối theo cụm; một điểm trung bình tốt có thể che giấu một cụm chất lượng thấp hoặc rất nhỏ.

### 11.3. Davies–Bouldin và Calinski–Harabasz

- Davies–Bouldin thấp hơn thường tốt hơn;
- Calinski–Harabasz cao hơn thường tốt hơn.

Cả hai phụ thuộc khoảng cách và hình dạng cụm. Khi so sánh các mô hình, cần dùng cùng biểu diễn và preprocessing.

### 11.4. Metric ngoài khi có nhãn tham chiếu

Nếu có nhãn tham chiếu độc lập, có thể dùng:

- Adjusted Rand Index (ARI);
- Normalized Mutual Information (NMI);
- Homogeneity, completeness và V-measure.

Đây là các metric so sánh cấu trúc cụm với nhãn tham chiếu. Nhãn tham chiếu không nhất thiết là chân lý tuyệt đối của phân cụm; một cụm hành vi có thể khác với nhãn phân loại sẵn có.

### 11.5. Đánh giá định tính

Sau khi chọn K, mô tả từng cụm bằng số lượng và tỷ lệ quan sát, trung vị/trung bình từng đặc trưng, phân phối và khoảng biến thiên, các đặc trưng nổi bật so với toàn bộ dữ liệu, ví dụ quan sát đại diện và tính ổn định qua thời gian.

Không chỉ xem centroid; cần xem phân phối vì hai cụm có thể có centroid gần nhau nhưng độ phân tán khác nhau.

## 12. Chọn K bằng quy trình kết hợp

Một quy trình thực tế có thể như sau:

1. Xác định mục tiêu phân cụm và đơn vị quan sát.
2. Kiểm tra dữ liệu, missing, outlier, kiểu biến và thời điểm khả dụng.
3. Xây dựng pipeline scaling/encoding phù hợp.
4. Chạy một dải K ứng viên, ví dụ từ 2 đến 10.
5. Với mỗi K, chạy nhiều khởi tạo và ghi inertia.
6. Tính silhouette và các chỉ số nội bộ trên cùng không gian biểu diễn.
7. Kiểm tra kích thước cụm, phân phối đặc trưng và độ ổn định theo seed.
8. Đối chiếu với yêu cầu nghiệp vụ và khả năng hành động.
9. Chọn K, fit lại pipeline trên dữ liệu phát triển đã xác định.
10. Lưu scaler, centroid, quy tắc gán cụm và phiên bản dữ liệu để dùng cho quan sát mới.

Không nên chọn K chỉ vì một điểm elbow hoặc silhouette cao nhất. Cần ghi rõ bằng chứng và đánh đổi được chấp nhận.

## 13. Ví dụ Python: scaling, khởi tạo và chọn K

Ví dụ sau tạo dữ liệu số giả định với ba nhóm. Ta chia train/validation trước, đặt StandardScaler trong Pipeline và thử nhiều giá trị K. Mỗi K dùng k-means++ với nhiều lần khởi tạo. Inertia được ghi trên train; silhouette được tính trên validation sau khi gán các điểm validation vào centroid đã fit.

```python
import numpy as np

from sklearn.datasets import make_blobs
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

X, _ = make_blobs(
    n_samples=1500,
    centers=3,
    n_features=4,
    cluster_std=[1.0, 1.5, 0.8],
    random_state=42,
)

X_train, X_valid = train_test_split(
    X,
    test_size=0.25,
    random_state=7,
)

results = []

for k in range(2, 9):
    pipeline = Pipeline([
        ("scale", StandardScaler()),
        ("kmeans", KMeans(
            n_clusters=k,
            init="k-means++",
            n_init=20,
            max_iter=300,
            random_state=42,
            algorithm="lloyd",
        )),
    ])

    pipeline.fit(X_train)

    valid_labels = pipeline.predict(X_valid)
    valid_scaled = pipeline.named_steps["scale"].transform(X_valid)

    n_labels = np.unique(valid_labels).size
    if 2 <= n_labels < len(X_valid):
        valid_silhouette = silhouette_score(
            valid_scaled,
            valid_labels,
            metric="euclidean",
        )
    else:
        valid_silhouette = np.nan

    results.append({
        "k": k,
        "train_inertia": pipeline.named_steps["kmeans"].inertia_,
        "validation_silhouette": valid_silhouette,
        "cluster_sizes_train": np.bincount(
            pipeline.named_steps["kmeans"].labels_,
            minlength=k,
        ).tolist(),
    })

for row in results:
    print(row)
```

Giải thích:

- StandardScaler được fit trên train rồi dùng để transform validation;
- KMeans dùng k-means++ và n_init=20 để giảm phụ thuộc vào một khởi tạo;
- Inertia được tính trên train, không so sánh trực tiếp với inertia của tập validation;
- Silhouette validation đo độ chặt và tách biệt trong chính các điểm validation theo nhãn dự đoán của mô hình;
- Nếu validation chỉ nhận một nhãn cụm hoặc mỗi điểm thành một cụm, silhouette không được tính;
- Dải K từ 2 đến 8 chỉ là ví dụ, cần điều chỉnh theo dữ liệu và mục tiêu.

Với dữ liệu thật có nhóm hoặc thời gian, cách chia train/validation phải phản ánh kịch bản triển khai. Nếu mục tiêu chỉ là khám phá một tập dữ liệu hiện có, có thể fit trên toàn bộ tập sau khi đã quyết định preprocessing; nhưng không dùng cùng dữ liệu để tuyên bố khả năng dự đoán cho quần thể tương lai mà chưa có kiểm tra phù hợp.

### 13.1. So sánh khởi tạo random và k-means++

Có thể cố định K và so sánh nhiều lần chạy với hai phương pháp khởi tạo:

```python
from sklearn.cluster import KMeans

initialization_results = []

for init_method in ["random", "k-means++"]:
    for seed in [3, 11, 23, 37, 51]:
        model = KMeans(
            n_clusters=3,
            init=init_method,
            n_init=1,
            max_iter=300,
            random_state=seed,
            algorithm="lloyd",
        )
        model.fit(X_train)

        initialization_results.append({
            "init": init_method,
            "seed": seed,
            "inertia": model.inertia_,
            "iterations": model.n_iter_,
        })

for row in initialization_results:
    print(row)
```

Ở đây đặt n_init=1 để quan sát ảnh hưởng của từng lần khởi tạo. Trong sử dụng thực tế, nên chọn nhiều lần khởi tạo và giữ nghiệm tốt nhất. So sánh nhiều seed giúp nhận diện mức biến động, không phải để chọn một seed duy nhất theo kết quả đẹp nhất.

### 13.2. Fit mô hình cuối và gán cụm cho dữ liệu mới

Sau khi chọn K và cấu hình, fit pipeline trên toàn bộ dữ liệu phát triển đã được phép dùng. Khi có quan sát mới, dùng cùng scaler và centroid đã học:

```python
import numpy as np
from sklearn.cluster import KMeans
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

final_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("kmeans", KMeans(
        n_clusters=3,
        init="k-means++",
        n_init=30,
        max_iter=300,
        random_state=42,
        algorithm="lloyd",
    )),
])

final_pipeline.fit(X)

new_observations = np.array([
    [0.2, 1.1, -0.4, 0.8],
    [3.0, -1.2, 2.1, 0.5],
])

new_cluster_ids = final_pipeline.predict(new_observations)
print(new_cluster_ids)
```

ID cụm chỉ là nhãn kỹ thuật. Sau khi fit, cần mô tả centroid và phân phối đặc trưng để gán tên nghiệp vụ. Khi retrain, thứ tự ID cụm có thể thay đổi; không được mặc định cụm 0 ở phiên bản mới là cùng nhóm với cụm 0 cũ.

## 14. Trực quan hóa và diễn giải cụm

### 14.1. Hai đặc trưng

Nếu chỉ có hai đặc trưng, có thể vẽ scatter plot theo nhãn cụm và đánh dấu centroid. Cần xem điểm biên, outlier và mức chồng lấp giữa cụm.

### 14.2. Nhiều đặc trưng

Với nhiều chiều, có thể dùng PCA để chiếu xuống hai chiều nhằm trực quan hóa. Tuy nhiên, projection có thể làm mất cấu trúc khoảng cách; cụm nhìn tách biệt trên biểu đồ không chứng minh chúng tách biệt trong không gian gốc.

Nếu dùng PCA chỉ để trực quan hóa, không thay đổi mô hình đã fit. Nếu PCA là bước preprocessing cho K-means, cần chọn số thành phần và fit PCA trong pipeline, rồi đánh giá lại.

### 14.3. Mô tả cụm bằng thống kê

Một bảng hồ sơ cụm nên có:

| Chỉ số | Cụm 0 | Cụm 1 | Cụm 2 |
|---|---:|---:|---:|
| Số quan sát (giả lập) | 120 | 85 | 95 |
| Tỷ lệ tổng mẫu (giả lập) | 40,0% | 28,3% | 31,7% |
| Trung vị đặc trưng A (giả lập) | 12,4 | 28,7 | 7,9 |
| Trung vị đặc trưng B (giả lập) | 3,1 | 6,4 | 9,2 |
| Tỷ lệ missing (giả lập) | 2,5% | 4,7% | 1,1% |
| Điểm gắn kết minh họa (đv tùy ý) | 72,0 | 54,5 | 88,2 |

Lưu ý: Toàn bộ số liệu trong bảng là số liệu tổng hợp giả lập, chỉ để minh họa; khi triển khai thực tế, phải thay bằng thống kê tính từ dữ liệu thật. Không suy diễn tên cụm từ mã ID.

### 14.4. Diễn giải centroid sau scaling

Nếu dùng StandardScaler, centroid nằm trong không gian đã chuẩn hóa. Có thể chuyển centroid về đơn vị gốc:

\[
\boldsymbol{\mu}_{k,\mathrm{original}}
=
\boldsymbol{\mu}_{k,\mathrm{scaled}}\odot\mathbf{s}
+\boldsymbol{\mu},
\]

với \(\odot\) là phép nhân từng phần tử, \(\mathbf{s}\) là scale và \(\boldsymbol{\mu}\) là mean đã fit trên train.

Trong scikit-learn, có thể dùng phương thức inverse_transform của scaler trên các centroid để diễn giải theo đơn vị ban đầu. Cần dùng đúng scaler đã fit cùng mô hình.

## 15. Giới hạn và lựa chọn thuật toán thay thế

K-means không phù hợp với mọi cấu trúc dữ liệu. Nên cân nhắc thuật toán khác nếu các giả định hình học không phù hợp.

| Đặc điểm dữ liệu | Hạn chế của K-means | Phương án có thể thử |
|---|---|---|
| Cụm phi lồi, dạng vòng hoặc lưỡi liềm | Ranh giới gần centroid không mô tả được hình dạng | Spectral clustering, DBSCAN |
| Mật độ cụm khác nhau mạnh | Có thể chia/gộp cụm không phù hợp | HDBSCAN, DBSCAN với đánh giá kỹ |
| Nhiều outlier | Bình phương khoảng cách nhạy với điểm xa | K-medoids, DBSCAN/HDBSCAN |
| Dữ liệu có biến phân loại | Euclidean trên mã số tùy tiện không phù hợp | K-modes, K-prototypes hoặc khoảng cách hỗn hợp |
| Cần mô hình xác suất và cụm có hình ellipse | K-means chỉ dùng centroid và khoảng cách Euclidean | Gaussian Mixture Model |
| Muốn cây phân cấp và xem quan hệ lồng nhau | K-means chỉ trả một phân hoạch tại K đã chọn | Hierarchical clustering |

Không có phương án thay thế nào tốt hơn trong mọi trường hợp. Cần xem quy mô dữ liệu, loại biến, mục tiêu và chi phí vận hành.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn K bằng inertia nhỏ nhất | Luôn thiên về nhiều cụm | Kết hợp elbow, silhouette, stability và mục tiêu |
| Chỉ chạy một khởi tạo | Có thể giữ nghiệm cục bộ kém | Dùng k-means++ và n_init phù hợp |
| Cố định một seed rồi kết luận ổn định | Không đo được độ nhạy theo ngẫu nhiên | Thử nhiều seed và lấy mẫu lại |
| Không scaling biến có đơn vị rất khác nhau | Một số biến chi phối khoảng cách | Chọn scaler và trọng số theo mục tiêu |
| Gán số nguyên cho danh mục rồi dùng Euclidean | Tạo khoảng cách giả | One-hot hoặc thuật toán cho dữ liệu hỗn hợp |
| Bỏ qua outlier | Centroid bị kéo và inertia tăng | Kiểm tra nguồn, thử robust scaling/thuật toán khác |
| Fit scaler trên toàn bộ dữ liệu trước split | Leakage trong đánh giá khả năng áp dụng | Đặt scaler trong pipeline |
| Diễn giải ID cụm như nhãn cố định | Nhầm cụm giữa các lần retrain | Đối chiếu centroid và hồ sơ cụm |
| Chỉ xem trung bình centroid | Bỏ qua phân phối và độ chồng lấp | Xem phân vị, kích thước và mẫu đại diện |
| Dùng K-means cho cụm phi lồi | Nhóm không phản ánh cấu trúc thật | Thử thuật toán dựa trên mật độ hoặc spectral |
| Nghĩ silhouette cao chứng minh cụm có ý nghĩa | Bỏ qua mục tiêu nghiệp vụ | Kiểm tra tính hành động và độ ổn định |

## 17. Bài tập tự luyện

### Bài 1 – Một vòng Lloyd

Cho dữ liệu một chiều:

\[
X=\{1,2,4,8,9,10\},\qquad K=2.
\]

Khởi tạo centroid:

\[
\mu_1=2,\qquad \mu_2=9.
\]

1. Gán từng điểm vào centroid gần nhất.
2. Tính centroid mới của mỗi cụm.
3. Thực hiện thêm một bước assignment.
4. Tính inertia sau bước update đầu tiên.
5. Giải thích điều kiện dừng nếu assignment không còn thay đổi.

### Bài 2 – Khởi tạo và n_init

Một nhóm chạy K-means với K=4 và ghi nhận inertia khác nhau giữa các lần chạy.

1. Vì sao cùng dữ liệu và K nhưng inertia có thể khác?
2. k-means++ cải thiện bước khởi tạo như thế nào?
3. n_init=20 có nghĩa là gì?
4. Vì sao n_init cao không bảo đảm nghiệm toàn cục?
5. Đề xuất cách đánh giá độ ổn định ngoài việc so sánh inertia.

### Bài 3 – Chọn K

Kết quả thử nghiệm:

| K | Inertia | Silhouette |
|---:|---:|---:|
| 2 | 1800 | 0,51 |
| 3 | 1250 | 0,62 |
| 4 | 980 | 0,58 |
| 5 | 810 | 0,49 |
| 6 | 690 | 0,43 |

1. Inertia thay đổi như thế nào khi K tăng?
2. K nào có silhouette cao nhất?
3. Có nên tự động chọn K=3 không? Vì sao?
4. Cần xem thêm bằng chứng nào trước khi chốt K?

### Bài 4 – Ảnh hưởng của scaling

Một bộ dữ liệu có hai biến: số lần truy cập mỗi tuần từ 0 đến 20 và doanh thu mỗi năm từ 0 đến 500 triệu.

1. Nếu không scaling, biến nào có thể chi phối Euclidean distance?
2. StandardScaler thay đổi cách so sánh hai biến như thế nào?
3. Khi nào không nên scale tất cả biến về cùng phương sai?
4. Nếu doanh thu có outlier rất lớn, nên thử cách xử lý nào?

### Bài 5 – Chọn thuật toán theo hình dạng dữ liệu

Một tập dữ liệu có hai vòng tròn đồng tâm, mỗi vòng là một nhóm mong muốn.

1. Vì sao K-means khó tìm được hai vòng tròn này?
2. Thuật toán nào có thể phù hợp hơn?
3. Nếu dữ liệu có nhiều nhiễu, cần đánh giá thêm điều gì?
4. Vì sao silhouette trong không gian Euclidean có thể không phản ánh đầy đủ cấu trúc mong muốn?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Điểm 1, 2 và 4 gần \(\mu_1=2\); điểm 8, 9 và 10 gần \(\mu_2=9\). Centroid mới là \((1+2+4)/3=7/3\) và \((8+9+10)/3=9\). Assignment tiếp theo không đổi vì điểm 4 vẫn gần \(7/3\) hơn 9. Inertia sau update là \((1-7/3)^2+(2-7/3)^2+(4-7/3)^2+(8-9)^2+(9-9)^2+(10-9)^2=35/3\). Nếu assignment ổn định, thuật toán có thể dừng.

**Bài 2.** Inertia khác nhau do centroid khởi tạo khác và Lloyd có thể dừng ở nghiệm cục bộ khác. k-means++ ưu tiên chọn tâm mới xa các tâm đã chọn theo xác suất D-squared. n_init=20 chạy 20 lần khởi tạo và giữ nghiệm có inertia thấp nhất. Đây vẫn là tìm kiếm hữu hạn nên không bảo đảm optimum toàn cục. Có thể so sánh ARI giữa các lần chạy, kích thước cụm, centroid và kết quả trên các mẫu lấy lại.

**Bài 3.** Inertia giảm khi K tăng vì thêm cụm làm hàm mục tiêu linh hoạt hơn. Silhouette cao nhất trong bảng là 0,62 tại K=3. Đây là bằng chứng ủng hộ K=3, nhưng cần xem kích thước cụm, độ ổn định, hồ sơ cụm và mục tiêu nghiệp vụ trước khi chọn.

**Bài 4.** Doanh thu có thang số lớn hơn và có thể chi phối khoảng cách. StandardScaler đo độ lệch theo đơn vị độ lệch chuẩn của train. Không nên scale đồng nhất nếu trọng số nghiệp vụ của biến khác nhau hoặc biến nhị phân/danh mục có ý nghĩa riêng. Với outlier, kiểm tra dữ liệu, thử log transform khi hợp lý, RobustScaler hoặc phương pháp ít nhạy với outlier.

**Bài 5.** K-means tạo vùng gần centroid và ranh giới tuyến tính giữa các tâm, không mô tả được hai vòng tròn đồng tâm. Spectral clustering hoặc DBSCAN có thể phù hợp hơn tùy mật độ và nhiễu. Cần xem số điểm bị xem là noise, độ ổn định theo tham số và metric phù hợp. Silhouette Euclidean có thể ưu tiên cấu trúc compact, nên có thể đánh giá thấp một cấu trúc phi lồi dù nó đúng theo mục tiêu miền.

</details>

## 18. Mẫu đặc tả thí nghiệm K-means

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Câu hỏi khám phá, đơn vị quan sát và cách dùng cụm |
| Dữ liệu | Nguồn, thời điểm, số mẫu và phạm vi áp dụng |
| Đặc trưng | Tên, kiểu, đơn vị, missing, tương quan và tính sẵn có |
| Khoảng cách | Euclidean hoặc biến thể được chọn và lý do |
| Scaling | Standard, MinMax, Robust hoặc trọng số theo miền |
| Xử lý dữ liệu | Imputation, outlier, encoding và giảm chiều |
| Số cụm | Dải K và bằng chứng elbow/silhouette/stability |
| Khởi tạo | random hoặc k-means++, n_init và random_state |
| Thuật toán | Lloyd/algorithm, max_iter và tol |
| Đánh giá | Inertia, silhouette, DBI, CHI, ARI/NMI nếu có nhãn tham chiếu |
| Độ ổn định | Nhiều seed, resampling và mức trùng khớp cụm |
| Hồ sơ cụm | Kích thước, centroid, phân vị, đặc trưng nổi bật và mẫu đại diện |
| Giới hạn | Hình dạng cụm, outlier, mật độ và khả năng chuyển miền |
| Vận hành | Scaler, centroid, quy tắc gán điểm mới và theo dõi drift |
| Phiên bản | Dataset, preprocessing, thư viện, tham số và seed |

**Nguyên tắc cốt lõi:** K-means luân phiên gán điểm vào centroid gần nhất và cập nhật centroid bằng trung bình của các điểm trong cụm. Khởi tạo k-means++ và nhiều lần chạy n_init giúp giảm nguy cơ nghiệm kém, nhưng không loại bỏ nghiệm cục bộ. K cần được chọn bằng nhiều bằng chứng như elbow, silhouette, độ ổn định và ý nghĩa nghiệp vụ. Vì khoảng cách Euclidean phụ thuộc thang đo, scaling là một phần của định nghĩa cụm; hãy fit preprocessing đúng phạm vi, kiểm tra outlier và hình dạng dữ liệu, rồi lưu cùng scaler và centroid để gán cụm nhất quán cho dữ liệu mới.
