# PCA, phương sai giải thích và phép chiếu tuyến tính

## 1. Vì sao cần giảm chiều dữ liệu?

Một hệ thống phân tích hành vi người dùng ghi nhận hàng trăm đặc trưng: số lượt truy cập, thời lượng phiên, số lần xem từng nhóm sản phẩm, mức chi tiêu, tỷ lệ tương tác và nhiều biến dẫn xuất khác. Dữ liệu nhiều chiều có thể chứa thông tin trùng lặp, nhiễu và các biến tương quan mạnh. Việc trực quan hóa, lưu trữ, huấn luyện hoặc phân tích trực tiếp trên toàn bộ đặc trưng đôi khi trở nên khó khăn.

**Dimensionality reduction (giảm chiều)** biến dữ liệu từ không gian nhiều chiều sang không gian có ít chiều hơn, với mục tiêu giữ lại phần thông tin phù hợp cho công việc tiếp theo. Một kỹ thuật nền tảng là **Principal Component Analysis (PCA)**.

PCA tìm các hướng tuyến tính mới sao cho:

- Hướng thứ nhất giữ được phương sai lớn nhất của dữ liệu đã được căn giữa.
- Hướng thứ hai vuông góc với hướng thứ nhất và giữ phương sai lớn nhất còn lại.
- Các hướng tiếp theo tiếp tục tối đa hóa phương sai còn lại dưới điều kiện trực giao.

Sau đó, dữ liệu được chiếu lên một số hướng đầu tiên. Mỗi hướng mới là một tổ hợp tuyến tính của các đặc trưng ban đầu.

PCA thường hữu ích để nén dữ liệu, giảm tương quan tuyến tính giữa các trục mới, trực quan hóa dữ liệu và tạo đặc trưng cho mô hình phía sau. Tuy nhiên, PCA giữ phương sai lớn chứ không đảm bảo giữ đúng thông tin dự đoán nhãn hoặc cấu trúc nghiệp vụ cần quan tâm.

Trong module **AI_MACHINE_LEARNING**, người học chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. PCA là công cụ giúp hiểu dữ liệu nhiều chiều và xây dựng một biểu diễn gọn hơn trước khi phân cụm, phân loại hoặc trực quan hóa.

Sau bài học, người học có thể:

1. Giải thích mục tiêu giảm chiều và nguyên lý tối đa hóa phương sai của PCA.
2. Phân biệt principal components, loadings, scores và eigenvalues.
3. Giải thích covariance matrix, eigen decomposition và SVD trong PCA.
4. Tính explained variance ratio và cumulative explained variance.
5. Thực hiện phép chiếu dữ liệu lên k thành phần đầu và tái tạo xấp xỉ dữ liệu gốc.
6. Chọn số thành phần bằng scree plot, ngưỡng phương sai, reconstruction error và đánh giá downstream.
7. Chuẩn hóa dữ liệu và đặt PCA trong Pipeline để tránh data leakage.
8. Nhận biết giới hạn của PCA với outlier, dữ liệu sparse, quan hệ phi tuyến và mục tiêu dự đoán.

## 2. Giảm chiều và biểu diễn dữ liệu

### 2.1. Ma trận dữ liệu

Giả sử có n quan sát và p đặc trưng. Ma trận dữ liệu:

**X ∈ ℝⁿˣᵖ**.

- Mỗi hàng là một quan sát.
- Mỗi cột là một đặc trưng.
- p là số chiều ban đầu.

Ví dụ có 1.000 khách hàng và 50 đặc trưng hành vi thì X có kích thước 1.000 × 50.

Giảm chiều tìm một biểu diễn mới:

**Z ∈ ℝⁿˣᵏ**, với k < p.

Mỗi quan sát ban đầu có p giá trị được biểu diễn bằng k tọa độ mới. Mục tiêu là giảm số chiều nhưng vẫn giữ phần cấu trúc quan trọng theo tiêu chí của phương pháp.

### 2.2. Giảm chiều không đồng nghĩa chọn feature

Hai hướng xử lý thường gặp:

- **Feature selection:** chọn một tập con các cột ban đầu. Ví dụ giữ 12 trong 50 feature.
- **Feature extraction:** tạo feature mới từ các feature cũ. PCA thuộc nhóm này; một principal component thường kết hợp nhiều cột ban đầu.

Nếu cần giải thích trực tiếp theo tên biến gốc, feature selection có thể dễ hiểu hơn. Nếu nhiều biến tương quan và muốn tạo một biểu diễn tuyến tính gọn, PCA có thể hữu ích.

### 2.3. Giảm chiều có giám sát và không giám sát

PCA là phương pháp **không giám sát**: chỉ dùng X, không dùng nhãn y để tìm hướng phương sai lớn.

Điều này có một hệ quả quan trọng: hướng có phương sai lớn nhất không nhất thiết là hướng phân biệt lớp tốt nhất. Một chiều có phương sai nhỏ vẫn có thể chứa tín hiệu dự đoán quan trọng.

Nếu mục tiêu là phân loại, cần đánh giá mô hình downstream có PCA so với không PCA bằng cross-validation. Không chọn số thành phần chỉ dựa trên tỷ lệ phương sai nếu mục tiêu cuối là chất lượng dự đoán.

## 3. Trực giác hình học của PCA

### 3.1. Tìm một hướng đại diện

Hãy tưởng tượng dữ liệu hai chiều nằm gần một đường chéo. Dù mỗi điểm có tọa độ x₁ và x₂, phần lớn biến động có thể nằm dọc theo một hướng chung. PCA tìm hướng đó làm trục mới đầu tiên.

### 3.2. Chiếu điểm lên trục mới

Với một hướng đơn vị v, hình chiếu của một điểm đã căn giữa x lên v là:

**z = xᵀv**.

Trong dữ liệu nhiều chiều, v là vector có p thành phần. Tọa độ z cho biết điểm nằm ở đâu dọc theo hướng mới.

Nếu chỉ giữ một thành phần, mỗi điểm p chiều được nén thành một số. Nếu giữ k thành phần, điểm được biểu diễn bằng k số.

### 3.3. Vì sao hướng đầu tiên tối đa hóa phương sai?

Giả sử X đã được căn giữa. Với vector hướng v có độ dài 1, các score là:

**z = Xv**.

Phương sai của score tỷ lệ với:

**Var(Xv) = vᵀSv**,

trong đó S là ma trận hiệp phương sai mẫu.

PCA tìm vector đơn vị v₁ để tối đa hóa:

**v₁ = argmax (vᵀSv), với ||v||₂ = 1**.

Nghiệm là eigenvector ứng với eigenvalue lớn nhất của S. Eigenvalue cho biết phương sai theo hướng eigenvector tương ứng.

### 3.4. Các thành phần tiếp theo

Thành phần thứ hai tìm hướng có phương sai lớn nhất nhưng vuông góc với thành phần thứ nhất. Các thành phần sau tiếp tục theo quy tắc đó.

Nếu eigenvalues được sắp giảm dần:

**λ₁ ≥ λ₂ ≥ … ≥ λₚ ≥ 0**,

thì principal component thứ j là eigenvector vⱼ ứng với λⱼ.

Các vector thành phần trực giao với nhau. Vì thế, các score trên những thành phần khác nhau không tương quan tuyến tính trên tập dữ liệu đã căn giữa dùng để fit PCA.

Không nên suy rộng điều này thành các thành phần độc lập thống kê trong mọi phân phối. Không tương quan không đồng nghĩa độc lập, trừ một số giả định phân phối đặc biệt như Gaussian đa biến.

## 4. Chuẩn bị dữ liệu trước PCA

### 4.1. Centering: trừ trung bình

PCA chuẩn thường phân tích phương sai quanh trung bình. Với feature j:

**Xcᵢⱼ = Xᵢⱼ − μⱼ**,

trong đó μⱼ là trung bình feature j trên tập dữ liệu dùng để fit PCA.

Sau khi center, mỗi cột có trung bình bằng 0 trên tập fit. Nếu bỏ bước này, hướng PCA có thể bị ảnh hưởng bởi vị trí gốc tọa độ thay vì chỉ phản ánh biến động quanh trung bình.

Trong scikit-learn, PCA tự động trừ mean của từng feature khi fit.

### 4.2. Standardization: khi nào cần scale?

Centering không làm các feature có cùng độ lớn phương sai. Nếu một cột đo thu nhập theo đồng và một cột đo tỷ lệ từ 0 đến 1, phương sai của cột thu nhập có thể lớn hơn rất nhiều và chi phối PCA.

Có thể chuẩn hóa bằng StandardScaler:

**zᵢⱼ = (xᵢⱼ − μⱼ)/σⱼ**.

Khi đó PCA trên dữ liệu chuẩn hóa tương đương phân tích theo cấu trúc tương quan (correlation-based PCA) trong điều kiện thông thường.

Chọn scaling theo ý nghĩa:

- Nếu đơn vị đo khác nhau và muốn mỗi feature có cơ hội đóng góp tương đương theo độ lệch chuẩn, StandardScaler là điểm bắt đầu hợp lý.
- Nếu độ lớn phương sai tuyệt đối mang ý nghĩa và feature cùng đơn vị, có thể chỉ center mà không scale.
- Nếu có outlier mạnh, StandardScaler có thể bị kéo lệch; cần kiểm tra RobustScaler, xử lý outlier có căn cứ hoặc phương pháp khác.

Không có quy tắc rằng PCA luôn phải dùng StandardScaler. Scale thay đổi covariance/correlation matrix và do đó có thể thay đổi các principal components.

### 4.3. Missing values

PCA tiêu chuẩn không xử lý NaN trực tiếp trong nhiều thư viện. Cần impute trước PCA hoặc chọn phương pháp chuyên biệt cho dữ liệu thiếu.

Imputer phải được fit trên phần train của từng fold. Đặt imputer và scaler cùng PCA trong Pipeline để tránh leakage.

### 4.4. Outlier

PCA tối đa hóa phương sai và dùng bình phương sai khác. Một số outlier rất xa trung tâm có thể kéo hướng thành phần chính về phía chúng.

Trước khi fit, cần:

- Xác minh outlier là lỗi hay quan sát hợp lệ.
- Xem phân phối và biểu đồ theo feature.
- Cân nhắc biến đổi log cho biến lệch phải nếu có cơ sở.
- Cân nhắc RobustScaler hoặc PCA robust nếu dữ liệu có nhiễu ngoại lai mạnh.
- So sánh principal components và kết quả downstream khi xử lý outlier khác nhau.

Không tự động xóa mọi điểm xa; chúng có thể đại diện cho nhóm hiếm cần phân tích.

## 5. Ma trận hiệp phương sai và eigen decomposition

### 5.1. Covariance matrix

Với Xc đã căn giữa, ma trận hiệp phương sai mẫu:

**S = (1/(n−1)) XcᵀXc**.

S có kích thước p × p. Phần tử Sⱼₖ mô tả hiệp phương sai giữa feature j và feature k.

- Đường chéo Sⱼⱼ là phương sai của feature j.
- Phần tử ngoài đường chéo thể hiện hai feature biến động cùng nhau hay ngược chiều.
- S đối xứng và nửa xác định dương.

Nếu hai feature tương quan dương mạnh, chúng có thể chứa thông tin biến động trùng lặp. PCA tìm các tổ hợp tuyến tính mới để sắp xếp phần biến động theo mức độ lớn nhỏ.

### 5.2. Eigenvalues và eigenvectors

Eigen decomposition của S:

**Svⱼ = λⱼvⱼ**.

Trong đó:

- vⱼ là eigenvector, hướng của principal component j.
- λⱼ là eigenvalue, phương sai theo hướng đó.
- Các eigenvector có thể chọn trực chuẩn: vᵢᵀvⱼ = 0 nếu i ≠ j và ||vⱼ||₂=1.

Sắp xếp eigenvalues giảm dần. Thành phần đầu giữ phương sai lớn nhất; thành phần tiếp theo giữ phần phương sai lớn nhất còn lại dưới điều kiện trực giao.

Tổng eigenvalues bằng tổng phương sai của tất cả feature sau bước tiền xử lý:

**Total variance = trace(S) = Σⱼ λⱼ**.

### 5.3. Ví dụ eigenvalues và explained variance

Giả sử PCA thu được ba eigenvalues:

**λ = [4, 1, 0,5]**.

Tổng phương sai:

**4 + 1 + 0,5 = 5,5**.

Explained variance ratio:

- PC1: 4/5,5 ≈ 72,73%.
- PC2: 1/5,5 ≈ 18,18%.
- PC3: 0,5/5,5 ≈ 9,09%.

Cumulative explained variance:

| Số thành phần giữ lại | Phương sai giải thích cộng dồn |
| ---: | ---: |
| 1 | 72,73% |
| 2 | 90,91% |
| 3 | 100% |

Nếu chọn hai thành phần, ta giữ khoảng 90,91% phương sai theo phép đo của PCA và bỏ phần còn lại khoảng 9,09%.

Đây là ví dụ minh họa eigenvalues, không phải kết quả của một dataset cụ thể.

## 6. SVD: cách tính PCA trong thực tế

### 6.1. Singular Value Decomposition

Thay vì tạo covariance matrix rồi phân rã eigen, PCA có thể tính trực tiếp bằng Singular Value Decomposition (SVD):

**Xc = UΣVᵀ**.

Trong đó:

- U chứa các hướng trong không gian quan sát.
- Σ chứa singular values trên đường chéo.
- V chứa các hướng trong không gian feature.
- Các cột của V tương ứng với các principal directions.

Eigenvalues của covariance matrix liên hệ với singular values:

**λⱼ = σⱼ²/(n−1)**.

Vì vậy explained variance ratio có thể tính từ bình phương singular values:

**EVRⱼ = σⱼ² / Σₗ σₗ²**.

### 6.2. Vì sao SVD hữu ích?

SVD là cách tính số ổn định và phổ biến cho PCA. Tạo covariance matrix p × p có thể tốn bộ nhớ khi p rất lớn; các solver SVD khác nhau có trade-off về tốc độ và độ chính xác.

scikit-learn PCA cung cấp các solver như full, randomized, arpack và auto tùy phiên bản và cấu hình. randomized có thể hiệu quả khi cần số thành phần nhỏ so với kích thước ma trận; full là phân rã đầy đủ hơn nhưng có thể tốn thời gian.

Không cần tự tính covariance matrix nếu thư viện PCA đã xử lý phù hợp. Tuy nhiên, hiểu quan hệ eigenvalue/SVD giúp kiểm tra và diễn giải kết quả.

## 7. Principal components, loadings và scores

Ba khái niệm thường bị nhầm:

### 7.1. Principal directions / components

Vector vⱼ chứa hệ số của tổ hợp tuyến tính trên các feature ban đầu. Trong scikit-learn, các vector này được lưu trong thuộc tính components_, mỗi hàng là một principal direction.

Ví dụ một component có:

**PC1 = 0,6x₁ + 0,5x₂ − 0,2x₃ + 0,58x₄**.

Hệ số cho biết feature nào đóng góp theo hướng dương/âm của trục. Dấu của toàn bộ vector có thể đảo mà không làm thay đổi PCA; PC1 và −PC1 là cùng một hướng hình học.

Một số tài liệu gọi hệ số trong vector đơn vị là loadings. Một số tài liệu định nghĩa loading là hệ số đã nhân với căn eigenvalue. Khi báo cáo cần nêu rõ quy ước.

### 7.2. Scores

Scores là tọa độ của từng quan sát sau khi chiếu lên principal components:

**Z = XcVₖ**.

Nếu Xc có n hàng và Vₖ có k cột, Z có kích thước n × k.

Trong scikit-learn, fit_transform(X) hoặc transform(X) trả về scores. Các scores là dữ liệu đã giảm chiều, có thể dùng cho trực quan hóa hoặc mô hình downstream.

### 7.3. Eigenvalues và explained variance

Eigenvalue λⱼ cho biết phương sai của score trên component j trong tập fit theo quy ước covariance mẫu. explained_variance_ của PCA chứa phương sai từng component; explained_variance_ratio_ chứa tỷ lệ so với tổng phương sai.

Không diễn giải eigenvalue lớn như bằng chứng component đó có ý nghĩa nhân quả hoặc dự đoán nhãn tốt. Nó chỉ cho biết lượng biến thiên tuyến tính được giữ theo hướng đó.

## 8. Phép chiếu tuyến tính và tái tạo dữ liệu

### 8.1. Chiếu lên k thành phần đầu

Gọi Vₖ là ma trận gồm k eigenvectors đầu tiên. Scores:

**Zₖ = XcVₖ**.

Ta đã chuyển từ p chiều sang k chiều. Nếu k nhỏ hơn p, một phần thông tin biến thiên bị bỏ qua.

### 8.2. Tái tạo xấp xỉ

Có thể chiếu ngược scores về không gian feature:

**X̂c = ZₖVₖᵀ**.

Sau đó cộng lại mean:

**X̂ = ZₖVₖᵀ + μ**.

X̂ là phiên bản xấp xỉ của X. Nếu giữ đủ các thành phần có hạng cần thiết, có thể tái tạo dữ liệu đã center trong giới hạn số học. Nếu giữ ít thành phần, sai khác X−X̂ là phần không được biểu diễn trong không gian con đã chọn.

### 8.3. PCA và bài toán reconstruction error

PCA với k thành phần đầu tối thiểu hóa tổng bình phương sai số tái tạo trong số các không gian con tuyến tính k chiều đi qua mean:

**Reconstruction SSE = ||X − X̂||F²**.

Khi tăng k, reconstruction error trên dữ liệu fit không tăng và thường giảm. Nhưng giữ nhiều thành phần hơn làm giảm lợi ích nén và có thể giữ cả nhiễu.

Reconstruction error có thể hữu ích khi chọn k cho mục tiêu nén hoặc khôi phục dữ liệu. Nó không tự bảo đảm hiệu năng phân loại hoặc phân cụm tốt.

## 9. Explained variance ratio và cumulative explained variance

### 9.1. Explained variance ratio

Với eigenvalue λⱼ:

**EVRⱼ = λⱼ / Σₗ λₗ**.

EVR cho biết component j giữ bao nhiêu phần trăm tổng phương sai của dữ liệu sau tiền xử lý.

Ví dụ PC1 có EVR=0,60 nghĩa là thành phần đầu giải thích 60% phương sai theo covariance matrix đang dùng.

### 9.2. Cumulative explained variance

Tỷ lệ cộng dồn đến k:

**CEV(k) = Σⱼ₌₁ᵏ EVRⱼ**.

Đây là căn cứ phổ biến để chọn k. Ví dụ nếu CEV(5)=0,92, năm thành phần đầu giữ 92% tổng phương sai.

### 9.3. Ngưỡng 90%, 95% hay 99%?

Các ngưỡng 90%, 95%, 99% chỉ là quy tắc thực hành, không phải định luật. Chọn ngưỡng cao hơn thường giữ nhiều chiều hơn.

- Nén mạnh: có thể chấp nhận mất nhiều phương sai hơn.
- Trực quan hóa: thường chỉ giữ 2 hoặc 3 thành phần.
- Downstream model: chọn k theo validation metric và chi phí.
- Phân tích khoa học: ngưỡng phải phù hợp sai số đo, giả thuyết và mục đích diễn giải.

Nếu một feature có phương sai nhỏ nhưng quan trọng về nghiệp vụ, PCA có thể bỏ nó khi chỉ giữ vài thành phần đầu. Vì vậy không nên chọn k chỉ bằng CEV.

## 10. Chọn số thành phần bằng nhiều bằng chứng

### 10.1. Scree plot

Scree plot vẽ eigenvalue hoặc explained variance theo thứ tự component. Có thể tìm “elbow” nơi lợi ích thêm thành phần bắt đầu giảm rõ rệt.

Elbow đôi khi không rõ ràng và phụ thuộc dữ liệu. Đây là công cụ hỗ trợ, không phải phép kiểm định tự động.

### 10.2. Cumulative explained variance

Có thể chọn số thành phần nhỏ nhất đạt một ngưỡng đã đặt trước:

**k = min{m: CEV(m) ≥ τ}**.

Trong đó τ có thể là 0,90 hoặc 0,95 tùy mục tiêu. Ngưỡng cần được ghi lại và không nên thay đổi sau khi xem test performance.

### 10.3. Reconstruction error

Nếu mục tiêu là nén và khôi phục, so sánh reconstruction error theo k. Có thể chọn k tại điểm sai số giảm đủ thấp so với chi phí lưu trữ hoặc truyền tải.

### 10.4. Downstream validation

Nếu PCA được dùng trước classifier hoặc clustering:

1. Đưa scaler và PCA vào Pipeline.
2. Tuning số thành phần trong inner cross-validation.
3. Đánh giá downstream metric trên folds chưa tham gia fit PCA.
4. So sánh với pipeline không PCA.
5. Dùng outer CV hoặc external test để đánh giá quy trình lựa chọn nếu đã thử nhiều cấu hình.

Đây thường là cách quan trọng nhất khi mục tiêu cuối không phải tái tạo dữ liệu mà là dự đoán hoặc phân nhóm.

### 10.5. Stability và khả năng diễn giải

Có thể xem các components có ổn định khi lấy mẫu lại không. Nếu eigenvalues gần nhau, các hướng riêng lẻ có thể xoay hoặc đổi thứ tự giữa các mẫu; không nên chỉ so sánh dấu vector. Có thể so sánh không gian con hoặc subspace similarity.

Một component có thể giữ phương sai lớn nhưng kết hợp nhiều feature khó đặt tên. Nếu mục tiêu cần giải thích với người dùng nghiệp vụ, cần cân nhắc tính dễ hiểu bên cạnh tỷ lệ phương sai.

## 11. Whitening và các lựa chọn biến đổi score

### 11.1. PCA scores

Scores sau PCA có phương sai theo từng component bằng eigenvalue tương ứng trên tập fit. PC1 thường có phương sai lớn nhất, các component sau nhỏ dần.

### 11.2. Whitening

Whitening chia scores cho căn bậc hai phương sai từng component:

**Zwhite,j = Zⱼ / √λⱼ**.

Kết quả có phương sai xấp xỉ 1 theo từng component trên dữ liệu fit, và covariance gần ma trận đơn vị trong không gian thành phần được giữ.

Trong scikit-learn, PCA với whiten=True thực hiện biến đổi whitening theo quy ước của thư viện.

Whitening có thể hữu ích khi downstream estimator giả định các chiều có scale tương đương. Nhưng nó khuếch đại những component có phương sai nhỏ, có thể khuếch đại cả nhiễu. Không bật whitening theo thói quen; hãy đánh giá downstream.

### 11.3. Whitening không phải standardize feature ban đầu

StandardScaler chuẩn hóa từng feature gốc. Whitening chuẩn hóa từng component sau PCA. Hai thao tác khác nhau và có thể tạo ra biểu diễn khác nhau.

## 12. PCA trong scikit-learn: fit, transform và inverse_transform

Ví dụ dưới đây tạo dữ liệu numeric có các feature tương quan, chia train/test, chuẩn hóa X và giữ đủ thành phần để giải thích ít nhất 95% phương sai trên train.

~~~python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.decomposition import PCA
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error

X, y = make_classification(
    n_samples=1200,
    n_features=20,
    n_informative=8,
    n_redundant=8,
    n_repeated=0,
    n_classes=2,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

pca_pipeline = Pipeline(
    steps=[
        ("scaler", StandardScaler()),
        (
            "pca",
            PCA(
                n_components=0.95,
                svd_solver="full",
            ),
        ),
    ]
)

Z_train = pca_pipeline.fit_transform(X_train)
Z_test = pca_pipeline.transform(X_test)

pca = pca_pipeline.named_steps["pca"]

print("Original dimensions:", X_train.shape[1])
print("Reduced dimensions:", Z_train.shape[1])
print("Explained variance ratio:", pca.explained_variance_ratio_)
print(
    "Cumulative explained variance:",
    pca.explained_variance_ratio_.sum(),
)

# Tái tạo dữ liệu train trong không gian đã chuẩn hóa.
X_train_scaled = pca_pipeline.named_steps["scaler"].transform(X_train)
X_train_reconstructed = pca.inverse_transform(Z_train)

reconstruction_mse = mean_squared_error(
    X_train_scaled,
    X_train_reconstructed,
)

print("Train reconstruction MSE:", reconstruction_mse)
~~~

### 12.1. Giải thích quy trình

- StandardScaler học mean và standard deviation từ X_train.
- PCA với n_components=0.95 chọn số thành phần nhỏ nhất giữ ít nhất 95% phương sai trên phần train đã scale.
- fit_transform chỉ được gọi trên X_train.
- X_test chỉ dùng transform, không fit lại scaler hoặc PCA.
- inverse_transform tái tạo về không gian feature đã chuẩn hóa, vì PCA nhận dữ liệu sau scaler.
- Nếu muốn tái tạo về đơn vị gốc, cần dùng scaler.inverse_transform trên X_train_reconstructed.

Tỷ lệ phương sai được tính từ train. Tỷ lệ phương sai trên test có thể khác và không cần bằng chính xác 95%.

## 13. PCA trước mô hình downstream và chống leakage

### 13.1. Vì sao PCA có thể gây leakage?

PCA học mean, covariance và các hướng thành phần từ dữ liệu dùng để fit. Nếu fit PCA trên toàn bộ X trước khi chia train/validation, cấu trúc của validation đã ảnh hưởng đến phép biến đổi.

Dù PCA không dùng nhãn y, đây vẫn là leakage trong đánh giá vì thông tin phân phối của validation đã tham gia học preprocessing.

### 13.2. Đặt PCA trong Pipeline

Ví dụ phân loại nhị phân với Logistic Regression:

~~~python
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("pca", PCA(svd_solver="full")),
        (
            "classifier",
            LogisticRegression(
                max_iter=2000,
                random_state=42,
            ),
        ),
    ]
)

param_grid = {
    "pca__n_components": [0.80, 0.90, 0.95, 0.99],
    "classifier__C": [0.01, 0.1, 1.0, 10.0],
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

print("Best parameters:", search.best_params_)
print("Best CV AUC:", search.best_score_)
print("Test AUC:", search.score(X_test, y_test))
~~~

Mỗi fold sẽ fit imputer, scaler, PCA và classifier chỉ trên training partition của fold đó. Sau khi chọn cấu hình, GridSearchCV refit pipeline tốt nhất trên toàn bộ X_train.

Đoạn mã giả định bài toán nhị phân và dùng ROC-AUC. Với đa lớp, chọn scorer phù hợp như ROC-AUC one-vs-rest hoặc metric khác theo mục tiêu.

### 13.3. Nested CV khi lựa chọn số thành phần

Nếu muốn ước lượng hiệu năng của toàn bộ quy trình chọn n_components và C, có thể lồng GridSearchCV trong outer CV:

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

Inner CV chọn số thành phần và C; outer CV đánh giá quy trình lựa chọn trên dữ liệu chưa tham gia fit PCA hoặc chọn tham số. Nếu dữ liệu có nhóm hoặc thứ tự thời gian, cả hai vòng cần dùng splitter tương ứng thay cho StratifiedKFold ngẫu nhiên.

## 14. PCA với dữ liệu nhiều chiều và dữ liệu sparse

### 14.1. Khi số feature lớn

Nếu p lớn, covariance matrix có kích thước p × p. Việc lưu và phân rã ma trận này có thể tốn bộ nhớ. SVD trực tiếp hoặc randomized SVD có thể phù hợp hơn tùy cấu hình.

Nếu số mẫu n nhỏ hơn số feature p, hạng dữ liệu đã center không vượt quá min(n−1,p). Không thể thu được nhiều hơn số chiều độc lập thực tế mà dữ liệu hỗ trợ.

### 14.2. Sparse matrix và văn bản

CountVectorizer/TF-IDF thường tạo ma trận sparse rất lớn. PCA chuẩn cần center dữ liệu, việc này có thể biến sparse matrix thành dense và tiêu tốn bộ nhớ.

Với dữ liệu sparse, thường cân nhắc **TruncatedSVD**. Phương pháp này tìm các hướng thành phần bằng SVD nhưng không cần center dữ liệu theo cách PCA chuẩn. Trong xử lý văn bản, Latent Semantic Analysis thường dùng TruncatedSVD trên TF-IDF.

Cần nhớ TruncatedSVD và PCA không hoàn toàn giống nhau: PCA phân tích dữ liệu đã center; TruncatedSVD trên sparse matrix thường không center. Explained variance và diễn giải cần theo đúng estimator đang dùng.

### 14.3. Không áp dụng PCA mù quáng cho one-hot

One-hot encoding tạo nhiều cột nhị phân. PCA có thể kết hợp chúng thành trục liên tục khó diễn giải. Điều này đôi khi hữu ích cho downstream model, nhưng có thể làm mất tính dễ hiểu của category và tạo biểu diễn phụ thuộc tỷ lệ category.

Với dữ liệu hỗn hợp numeric/nominal, cần cân nhắc cách mã hóa, weighting hoặc phương pháp giảm chiều phù hợp với dữ liệu hỗn hợp thay vì mặc định StandardScaler + PCA trên tất cả cột.

## 15. Diễn giải principal components

### 15.1. Xem hệ số component

Giả sử PC1 có các hệ số lớn về trị tuyệt đối ở:

- số lần mua,
- số ngày hoạt động,
- số sản phẩm đã xem.

Có thể diễn giải PC1 như một hướng liên quan đến mức độ hoạt động, nếu dấu và quan hệ giữa các feature hỗ trợ cách đọc đó.

Tuy nhiên, hệ số là quan hệ tuyến tính trong biểu diễn đã scale. Không được diễn giải như tác động nhân quả.

### 15.2. Dấu của component tùy ý

Nếu v là eigenvector thì −v cũng là eigenvector cùng eigenvalue. Vì vậy, toàn bộ dấu của một component có thể bị đảo mà không làm thay đổi mô hình PCA. Không kết luận ý nghĩa chỉ từ dấu dương/âm tuyệt đối; hãy đọc tương quan tương đối giữa các feature trong cùng component.

### 15.3. Loading và score

- Loading/component coefficient: mô tả cách feature gốc kết hợp tạo thành trục mới.
- Score: tọa độ của quan sát trên trục mới.
- Eigenvalue: phương sai của component.
- Explained variance ratio: tỷ lệ tổng phương sai do component giữ.

Khi báo cáo, ghi rõ đang dùng components_ của thư viện hay loading đã scale theo căn eigenvalue để tránh nhầm quy ước.

### 15.4. PCA không tự tạo tên cụm

Nếu dùng PCA để vẽ dữ liệu rồi tô màu theo nhãn cụm, PC1 và PC2 chỉ là hai trục chiếu. Không nên đặt tên PC1 là “giá trị khách hàng” nếu chưa xem loadings và xác minh ý nghĩa.

## 16. PCA trước clustering

### 16.1. Lợi ích có thể có

PCA trước clustering có thể:

- Giảm nhiễu ở những chiều phương sai rất nhỏ.
- Giảm tương quan tuyến tính giữa các trục.
- Giảm chi phí khoảng cách và tính toán.
- Giúp trực quan hóa dữ liệu nhiều chiều.
- Làm cho một số thuật toán hoạt động ổn định hơn trong dữ liệu có nhiều feature dư thừa.

### 16.2. Rủi ro

- PCA giữ phương sai lớn, không nhất thiết giữ cấu trúc cụm.
- Một chiều phương sai nhỏ có thể phân biệt hai nhóm quan trọng.
- Các cụm có thể tách nhau theo hướng bị loại.
- Khi giữ ít thành phần, khoảng cách giữa các điểm thay đổi.
- K-Means sau PCA tối ưu khoảng cách trong không gian đã chiếu, không phải không gian ban đầu.

### 16.3. Cách đánh giá

So sánh ít nhất:

1. Clustering trên feature đã chuẩn hóa nhưng chưa PCA.
2. Clustering sau PCA với một số k khác nhau.
3. Internal metrics dùng metric phù hợp.
4. Stability qua seed/subsample.
5. Hồ sơ cụm và khả năng hành động.

Nếu có nhãn ngoài để đánh giá, dùng chúng như external evaluation và không đưa vào PCA nếu mục tiêu là không giám sát.

## 17. Giới hạn của PCA

### 17.1. Chỉ mô hình hóa phép biến đổi tuyến tính

PCA tìm các tổ hợp tuyến tính. Nếu dữ liệu nằm trên manifold cong, PCA có thể không biểu diễn tốt cấu trúc đó dù giữ nhiều phương sai.

Có thể cân nhắc kernel PCA, UMAP hoặc t-SNE cho các mục tiêu phù hợp. Những phương pháp này có giả định và cách diễn giải khác; embedding của UMAP/t-SNE không nên được xem như trục tuyến tính có phương sai giải thích giống PCA.

### 17.2. Nhạy với scale và outlier

PCA dựa trên covariance; thay đổi đơn vị feature hoặc một số outlier có thể thay đổi components đáng kể. Cần scale theo mục tiêu và kiểm tra độ nhạy.

### 17.3. Phương sai không đồng nghĩa thông tin dự đoán

PCA không biết nhãn y. Nếu hướng phương sai lớn chủ yếu là biến thiên không liên quan tới target, PCA có thể giữ nhiều chiều không hữu ích và loại bỏ tín hiệu có ích.

### 17.4. Mất khả năng diễn giải theo feature gốc

Sau PCA, một component thường là tổ hợp nhiều feature. Mô hình downstream dùng component có thể khó giải thích hơn mô hình dùng các feature gốc.

### 17.5. Không đảm bảo cải thiện mọi mô hình

Một số mô hình tuyến tính có regularization đã xử lý tốt dữ liệu nhiều chiều. Cây quyết định hoặc mô hình dựa trên ngưỡng có thể không hưởng lợi từ phép chiếu tuyến tính. Cần thử nghiệm thay vì mặc định giảm chiều luôn tốt.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không center dữ liệu khi tự triển khai PCA | Hướng thành phần bị ảnh hưởng bởi gốc tọa độ | Trừ mean theo train |
| Không scale feature khác đơn vị | Feature có phương sai lớn chi phối PCA | Chọn scaling theo mục tiêu |
| Luôn StandardScaler mà không xem ý nghĩa phương sai | Có thể làm feature nhiễu nhỏ được tăng ảnh hưởng | So sánh PCA trên covariance và correlation khi có lý do |
| Fit scaler/PCA trên toàn bộ dữ liệu trước CV | Validation tham gia học phép biến đổi | Đặt mọi bước trong Pipeline |
| Chọn k chỉ bằng 95% explained variance | Có thể giữ chiều không dự đoán và bỏ tín hiệu quan trọng | Đánh giá downstream bằng CV |
| Nhầm components với scores | Diễn giải sai ma trận | Components là hướng; scores là tọa độ mẫu |
| Coi loading là feature importance nhân quả | Suy diễn sai | Diễn giải là hệ số của phép chiếu |
| Nghĩ PC có tương quan bằng 0 là độc lập | Khẳng định thống kê quá mức | Phân biệt không tương quan và độc lập |
| Bỏ qua outlier | Hướng PCA bị kéo bởi điểm cực trị | Kiểm tra và đánh giá độ nhạy |
| Dùng PCA chuẩn cho sparse text matrix lớn | Có thể làm dense và tốn bộ nhớ | Cân nhắc TruncatedSVD |
| Coi TruncatedSVD và PCA hoàn toàn giống nhau | Diễn giải sai do khác centering | Nêu rõ estimator và dữ liệu đầu vào |
| Dùng PCA để giữ cấu trúc phi tuyến | Mất cấu trúc manifold | Cân nhắc phương pháp phi tuyến phù hợp |
| Dùng hai PC để kết luận toàn bộ dữ liệu chỉ có hai chiều | Bỏ qua các component bị loại | Xem explained variance và mục tiêu phân tích |
| Đưa target vào PCA cho bài toán dự đoán | Rò rỉ nhãn vào feature representation | Fit PCA chỉ trên X |
| Chọn PCA theo test score nhiều lần | Test bị dùng để lựa chọn | Inner CV và outer CV/external test |

## 19. Quy trình thực hành PCA

1. **Xác định mục tiêu:** nén, trực quan hóa, giảm nhiễu hay cải thiện mô hình downstream.
2. **Kiểm tra ma trận dữ liệu:** số mẫu, số feature, kiểu dữ liệu và missing.
3. **Xác định feature:** loại ID, biến leakage và biến không phù hợp.
4. **Xử lý missing/outlier:** dùng quy tắc có ý nghĩa và fit transformer trên train.
5. **Chọn centering/scaling:** quyết định dựa trên đơn vị và ý nghĩa phương sai.
6. **Fit PCA trên train:** không dùng validation/test để học components.
7. **Xem eigenvalues và explained variance:** scree plot và cumulative variance.
8. **Chọn k:** kết hợp ngưỡng phương sai, reconstruction error và downstream CV.
9. **Kiểm tra loadings:** hiểu feature nào đóng góp vào từng component.
10. **Đánh giá kết quả:** so với baseline không PCA, kiểm tra stability và metric nghiệp vụ.
11. **Xem giới hạn dữ liệu:** sparse, outlier, high-dimensional hoặc quan hệ phi tuyến.
12. **Lưu pipeline:** imputer, scaler, PCA, thứ tự feature và phiên bản dữ liệu.
13. **Triển khai nhất quán:** transform dữ liệu mới bằng đúng pipeline đã fit.
14. **Theo dõi drift:** phân phối scores, reconstruction error và hiệu năng downstream.

## 20. Bài tập tự luyện

### Bài 1 — Tính explained variance

Một PCA có eigenvalues:

**λ = [6, 2, 1, 1]**.

1. Tính tổng phương sai.
2. Tính explained variance ratio của từng component.
3. Tính cumulative explained variance khi giữ 1, 2 và 3 components.
4. Nếu chọn ngưỡng 85%, cần giữ tối thiểu bao nhiêu components?

### Bài 2 — Phép chiếu tuyến tính

Một quan sát đã được center là x=(3,4). Principal direction thứ nhất:

**v₁ = (0,6; 0,8)**.

1. Tính score trên PC1.
2. Tái tạo xấp xỉ chỉ với PC1.
3. Tính sai số tái tạo vector.
4. Vì sao phép chiếu làm mất một phần thông tin?

### Bài 3 — Eigenvalue và SVD

Một ma trận dữ liệu đã center có singular values:

**σ = [4, 2, 1]**.

Với n=10:

1. Tính eigenvalues của covariance matrix mẫu.
2. Tính explained variance ratio.
3. Vì sao eigenvalues tỷ lệ với bình phương singular values?

### Bài 4 — Chọn scaling

Một dataset có feature doanh thu (đồng), số lần truy cập và tỷ lệ chuyển đổi.

1. Điều gì xảy ra nếu chạy PCA trực tiếp?
2. Khi nào nên StandardScaler?
3. Nếu doanh thu có outlier rất lớn, nên kiểm tra lựa chọn nào?
4. Vì sao scaling thay đổi kết quả PCA?

### Bài 5 — Chọn số thành phần

Một mô hình phân loại có kết quả CV:

| Cấu hình | Số PC | Cumulative variance | Mean CV AUC |
| --- | ---: | ---: | ---: |
| A | 3 | 70% | 0,81 |
| B | 6 | 90% | 0,86 |
| C | 10 | 98% | 0,84 |
| D | Không PCA | 100% feature gốc | 0,87 |

1. Cấu hình nào có CV AUC cao nhất?
2. Nếu ưu tiên giảm chiều đáng kể nhưng giữ AUC gần tốt nhất, có thể cân nhắc cấu hình nào?
3. Vì sao không nhất thiết chọn C chỉ vì giữ 98% phương sai?
4. Cần thêm bước nào trước khi báo cáo hiệu năng cuối?

### Bài 6 — Phát hiện leakage

Một nhóm StandardScaler.fit_transform(X) và PCA.fit_transform(X) trên toàn bộ dữ liệu, sau đó chia train/test để huấn luyện Logistic Regression.

1. Hai bước nào gây leakage?
2. Vì sao PCA không dùng y vẫn có thể gây leakage?
3. Sửa quy trình như thế nào?

### Bài 7 — PCA với văn bản sparse

Một tập văn bản có 100.000 token và ma trận TF-IDF sparse.

1. Vì sao PCA chuẩn có thể tốn bộ nhớ?
2. TruncatedSVD khác PCA ở điểm centering nào?
3. Vì sao không nên diễn giải explained variance của hai estimator như thể chúng hoàn toàn giống nhau?

---

## 21. Đáp án tự đối chiếu

**Bài 1.**

- Tổng phương sai = 6+2+1+1 = **10**.
- EVR: PC1 = 6/10 = **60%**; PC2 = **20%**; PC3 = **10%**; PC4 = **10%**.
- Cumulative: giữ 1 PC = **60%**; 2 PC = **80%**; 3 PC = **90%**.
- Ngưỡng 85% cần ít nhất **3 components**.

**Bài 2.**

- Score PC1 = xᵀv₁ = 3×0,6 + 4×0,8 = 1,8+3,2 = **5**.
- Tái tạo bằng một PC: x̂ = 5×(0,6;0,8) = **(3;4)**.
- Sai số bằng **0** trong ví dụ này vì x nằm đúng trên hướng v₁.
- Nói chung, phép chiếu bỏ các thành phần vuông góc với không gian con được giữ; nếu x có thành phần theo hướng bị loại thì tái tạo sẽ khác x.

**Bài 3.**

- Eigenvalues covariance mẫu: λⱼ = σⱼ²/(n−1). Với n=10: **[16/9, 4/9, 1/9]**.
- Tổng eigenvalues = 21/9. EVR lần lượt là 16/21 ≈ **76,19%**, 4/21 ≈ **19,05%**, 1/21 ≈ **4,76%**.
- SVD phân rã Xc theo các hướng trực giao. Khi nhân XcᵀXc, các trị riêng là bình phương singular values; chia cho n−1 tạo covariance mẫu.

**Bài 4.**

1. Doanh thu có thang đo rất lớn có thể chi phối covariance và hướng principal components.
2. StandardScaler phù hợp nếu muốn mỗi feature đóng góp theo độ lệch chuẩn thay vì đơn vị gốc.
3. Kiểm tra log1p nếu miền giá trị không âm, RobustScaler hoặc xử lý outlier có căn cứ.
4. PCA phụ thuộc covariance; scaling thay đổi covariance/correlation matrix, eigenvalues và eigenvectors.

**Bài 5.**

1. **D** có mean CV AUC cao nhất: 0,87.
2. **B** có thể là lựa chọn cân bằng: 6 PC, giữ 90% phương sai và AUC 0,86 gần kết quả tốt nhất.
3. Explained variance không đồng nghĩa thông tin dự đoán. C giữ thêm phương sai nhưng AUC thấp hơn B và D.
4. Chốt quy trình bằng nested CV hoặc external test độc lập chưa tham gia lựa chọn; báo cả độ phân tán và metric phù hợp.

**Bài 6.**

1. StandardScaler và PCA đều fit trên toàn bộ X trước khi chia dữ liệu.
2. PCA học mean và các hướng phương sai từ cả train lẫn test. Dù không dùng nhãn, phân phối test đã tham gia preprocessing.
3. Chia dữ liệu trước; đặt imputer, scaler, PCA và Logistic Regression trong Pipeline; tuning trong CV chỉ fit các bước trên train của từng fold.

**Bài 7.**

1. PCA chuẩn center dữ liệu. Center một ma trận sparse có thể biến phần lớn số 0 thành giá trị khác 0, khiến ma trận dense và tốn bộ nhớ.
2. TruncatedSVD có thể phân rã sparse matrix mà không cần center dữ liệu theo cách PCA chuẩn.
3. PCA phân tích covariance của dữ liệu đã center; TruncatedSVD trên dữ liệu chưa center phân tích cấu trúc SVD khác. Ý nghĩa singular values, variance và component vì thế không hoàn toàn giống nhau.

## 22. Ghi nhớ

- **PCA** là giảm chiều tuyến tính không giám sát, tìm các hướng trực giao tối đa hóa phương sai lần lượt.
- **Centering** trừ mean; **scaling** điều chỉnh đơn vị và thay đổi covariance mà PCA phân tích.
- **Eigenvectors/components** là các hướng mới; **eigenvalues** là phương sai theo hướng; **scores** là tọa độ quan sát sau phép chiếu.
- **Explained variance ratio** = eigenvalue chia tổng eigenvalues; **cumulative explained variance** cộng dồn theo thứ tự component.
- Phép chiếu lên k thành phần là Zₖ = XcVₖ; tái tạo xấp xỉ là X̂ = ZₖVₖᵀ + μ.
- SVD cung cấp cách tính PCA ổn định; eigenvalues covariance bằng bình phương singular values chia n−1.
- Chọn k bằng scree plot, cumulative variance, reconstruction error và đặc biệt là downstream validation khi có mục tiêu dự đoán.
- PCA không bảo đảm giữ tín hiệu nhãn, xử lý phi tuyến, outlier hoặc category thô.
- Với sparse text matrix, cân nhắc TruncatedSVD và hiểu khác biệt centering.
- Fit imputer, scaler và PCA trong Pipeline của từng fold; không fit trước khi chia train/test.

PCA tạo một hệ trục mới gọn hơn bằng cách giữ những hướng có phương sai lớn nhất. Việc chọn số thành phần cần dựa trên mục tiêu thực tế: **giữ bao nhiêu biến thiên, chấp nhận mất bao nhiêu thông tin và kết quả đó có giúp công việc downstream hay không**.
