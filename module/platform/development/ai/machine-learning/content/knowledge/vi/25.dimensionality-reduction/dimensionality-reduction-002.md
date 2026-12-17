# Chuẩn hóa dữ liệu và lựa chọn số thành phần chính

## Mục tiêu học tập

Trong chương **Giảm chiều** của module **AI_MACHINE_LEARNING**, Principal Component Analysis (PCA) biến đổi các đặc trưng ban đầu thành những trục mới gọi là thành phần chính. Các trục này được sắp theo lượng phương sai mà chúng giải thích. Trước khi fit PCA, cần quyết định cách xử lý thang đo của đặc trưng; sau khi fit, cần chọn bao nhiêu thành phần để giữ lại.

Sau bài học, bạn có thể:

1. Phân biệt chuẩn hóa theo đặc trưng với chuẩn hóa vector theo từng quan sát.
2. Giải thích vì sao PCA nhạy với đơn vị đo và khi nào nên standardize.
3. Mô tả phép biến đổi Z-score, Min-Max scaling và những giới hạn của từng cách.
4. Hiểu PCA trên ma trận covariance/correlation, eigenvalues, eigenvectors và explained variance ratio.
5. Tính phương sai giải thích tích lũy và đọc scree plot.
6. Chọn số thành phần theo mục tiêu giảm chiều, tái tạo dữ liệu hoặc hiệu quả dự đoán downstream.
7. Đặt scaling và PCA trong pipeline để tránh data leakage.
8. Nhận diện tác động của outlier, missing values, biến phân loại, dữ liệu thưa và whitening.
9. Xây dựng quy trình PCA bằng scikit-learn và báo cáo lựa chọn số thành phần có căn cứ.

**Ý tưởng cốt lõi:** Chuẩn hóa quyết định cách các đặc trưng đóng góp vào hình học PCA. Số thành phần giữ lại quyết định lượng thông tin biến thiên được bảo tồn và mức độ nén. Không có một ngưỡng phương sai hay số thành phần tối ưu áp dụng cho mọi dữ liệu; cần chọn theo mục đích và xác nhận trên dữ liệu validation.

## 1. Vì sao cần chuẩn hóa trước PCA?

### 1.1. PCA tìm các hướng có phương sai lớn

PCA tìm những hướng trong không gian đặc trưng mà dữ liệu biến thiên nhiều nhất. Thành phần chính thứ nhất giữ hướng có phương sai lớn nhất; thành phần tiếp theo giữ phương sai lớn nhất trong phần không gian vuông góc với những thành phần trước.

Vì PCA dựa trên phương sai, thang đo của đặc trưng có ảnh hưởng trực tiếp đến kết quả.

Giả sử dữ liệu khách hàng có:

- Thu nhập tính bằng đồng, từ vài triệu đến hàng chục triệu.
- Tuổi tính bằng năm, thường từ 18 đến 80.
- Số lần mua hàng, thường từ 0 đến vài chục.

Nếu đưa trực tiếp các biến này vào PCA trên covariance matrix, thu nhập có thể có phương sai số học rất lớn do đơn vị đo. Thành phần đầu tiên có thể chủ yếu mô tả biến động thu nhập, dù tuổi và số lần mua cũng có giá trị phân tích.

### 1.2. Ví dụ hai đặc trưng khác đơn vị

Giả sử một tập dữ liệu có:

- Chiều cao tính bằng mét, dao động khoảng 1,5 đến 2,0.
- Thu nhập tính bằng triệu đồng, dao động khoảng 5 đến 100.

Phương sai thu nhập có thể lớn hơn phương sai chiều cao rất nhiều. PCA trên covariance matrix sẽ ưu tiên hướng có biến thiên số học lớn, phần lớn do đơn vị đo.

Điều đó không có nghĩa thu nhập quan trọng hơn về mặt dự đoán hoặc nghiệp vụ. PCA chỉ nhìn cấu trúc phương sai trong cách biểu diễn đầu vào.

### 1.3. Chuẩn hóa làm thay đổi câu hỏi mà PCA trả lời

- PCA trên dữ liệu chưa scale đặt trọng số theo phương sai ở đơn vị gốc.
- PCA trên dữ liệu standardize đặt các đặc trưng số vào cùng thang phương sai đơn vị trước khi tìm hướng chính.
- PCA sau một phép biến đổi khác sẽ tối ưu phương sai trong không gian đã biến đổi đó.

Vì vậy, chuẩn hóa không chỉ là thao tác kỹ thuật. Nó thay đổi hình học và ý nghĩa của các thành phần chính.

### 1.4. Không phải lúc nào cũng nên standardize

Nếu tất cả đặc trưng cùng đơn vị và độ lớn phương sai phản ánh đúng mức biến thiên cần quan tâm, PCA trên covariance matrix có thể là lựa chọn hợp lý.

Ví dụ, nhiều phép đo vật lý cùng đơn vị, được hiệu chuẩn nhất quán, có thể cần giữ khác biệt về độ phân tán. Chuẩn hóa mọi cột về variance 1 sẽ xóa thông tin về mức độ biến thiên tương đối đó.

Cần hỏi: **Ta muốn mỗi đặc trưng đóng góp tương đương sau chuẩn hóa, hay muốn giữ mức biến thiên ở đơn vị đo gốc?** Câu trả lời phụ thuộc mục tiêu phân tích và kiến thức miền.

## 2. Phân biệt các phép chuẩn hóa

### 2.1. Feature standardization (Z-score)

Với đặc trưng thứ $j$, chuẩn hóa Z-score:

\[
z_{ij}=\frac{x_{ij}-\mu_j}{\sigma_j},
\]

trong đó:

- $x_{ij}$ là giá trị đặc trưng $j$ của quan sát $i$.
- $\mu_j$ là trung bình của đặc trưng $j$ trên tập fit.
- $\sigma_j$ là độ lệch chuẩn của đặc trưng $j$ trên tập fit.

Sau phép biến đổi, mỗi cột có trung bình gần 0 và độ lệch chuẩn gần 1 trên tập dữ liệu dùng để fit scaler.

Trong scikit-learn, StandardScaler ước lượng mean và variance trên dữ liệu fit; với cách tính phương sai mặc định, dùng quy ước population variance (ddof=0). Các giá trị đó được lưu để transform dữ liệu mới.

### 2.2. Ví dụ tính Z-score

Một đặc trưng có các giá trị:

\[
X=[10,12,14,16,18].
\]

Trung bình:

\[
\mu=\frac{10+12+14+16+18}{5}=14.
\]

Độ lệch chuẩn population:

\[
\sigma=\sqrt{\frac{(10-14)^2+(12-14)^2+\cdots+(18-14)^2}{5}}
=\sqrt{8}\approx2{,}828.
\]

Giá trị 18 sau standardization:

\[
z=\frac{18-14}{2{,}828}\approx1{,}414.
\]

Giá trị 18 nằm khoảng 1,414 độ lệch chuẩn trên trung bình.

### 2.3. Min-Max scaling

Min-Max scaling đưa giá trị về một khoảng, thường là [0,1]:

\[
x'_{ij}=
\frac{x_{ij}-\min_j}
{\max_j-\min_j}.
\]

Phép biến đổi này giữ thứ tự các giá trị và đưa min/max của tập fit về 0/1. Nó không đảm bảo phương sai của mọi cột bằng nhau.

Min-Max hữu ích khi cần miền giá trị giới hạn hoặc mô hình nhạy với scale. Tuy nhiên, outlier ở min/max có thể nén phần lớn quan sát vào một khoảng hẹp. Dữ liệu mới nằm ngoài miền train có thể biến đổi thành giá trị nhỏ hơn 0 hoặc lớn hơn 1 nếu không clip.

### 2.4. Robust scaling

Robust scaling dùng median và khoảng tứ phân vị:

\[
x'_{ij}=
\frac{x_{ij}-\operatorname{median}(X_j)}
{Q_{0.75}(X_j)-Q_{0.25}(X_j)}.
\]

Median và IQR ít nhạy với một số outlier hơn mean và standard deviation. Tuy nhiên, RobustScaler không làm PCA trở thành phương pháp robust hoàn toàn: PCA vẫn dựa trên covariance/phương sai của dữ liệu đã biến đổi và có thể tiếp tục nhạy với các điểm cực đoan.

### 2.5. Chuẩn hóa vector theo từng hàng

Một phép biến đổi khác là chuẩn hóa từng vector quan sát, ví dụ đưa norm L2 của mỗi hàng về 1:

\[
\tilde{\mathbf x}_i=
\frac{\mathbf x_i}{\|\mathbf x_i\|_2}.
\]

Đây không phải feature standardization. Nó thay đổi độ lớn từng quan sát và giữ chủ yếu hướng của vector. Phép này có thể phù hợp với một số biểu diễn văn bản hoặc dữ liệu mà hướng quan trọng hơn độ lớn, nhưng sẽ loại bỏ thông tin về độ lớn của mỗi hàng.

Không nên nhầm chuẩn hóa vector theo hàng với StandardScaler theo cột.

### 2.6. So sánh các cách scaling

| Phương pháp | Cách biến đổi | Điểm mạnh | Hạn chế |
| --- | --- | --- | --- |
| StandardScaler | Trừ mean, chia standard deviation | Đưa feature về scale variance gần 1 | Nhạy với outlier |
| MinMaxScaler | Đưa min/max về khoảng chỉ định | Giữ thứ tự và miền giá trị dễ kiểm soát | Nhạy với min/max cực đoan |
| RobustScaler | Trừ median, chia IQR | Ít nhạy hơn với outlier | Không loại bỏ hoàn toàn ảnh hưởng outlier |
| Normalizer | Chuẩn hóa norm từng hàng | Giữ hướng vector | Thay đổi thông tin độ lớn của quan sát |

Với PCA, StandardScaler là lựa chọn thường gặp khi các feature có đơn vị khác nhau và ta muốn phân tích trên correlation structure. Đây không phải quy tắc bắt buộc cho mọi bộ dữ liệu.

## 3. Covariance PCA và correlation PCA

### 3.1. PCA trên covariance matrix

Sau khi trừ trung bình từng cột, ma trận dữ liệu được center:

\[
\mathbf X_c=\mathbf X-\mathbf 1\boldsymbol\mu^\top.
\]

Covariance sample:

\[
\mathbf S=
\frac{1}{n-1}\mathbf X_c^\top\mathbf X_c.
\]

PCA tìm eigenvectors của $\mathbf S$. Nếu các feature có đơn vị hoặc variance rất khác nhau, feature có variance lớn có thể chi phối các eigenvectors.

### 3.2. PCA trên correlation matrix

Correlation matrix có thể viết:

\[
\mathbf R=\mathbf D^{-1/2}\mathbf S\mathbf D^{-1/2},
\]

trong đó $\mathbf D$ là ma trận đường chéo chứa variance của từng feature.

Với feature có variance dương, standardize từng cột rồi thực hiện PCA trên covariance của dữ liệu chuẩn hóa tương đương PCA trên correlation matrix của dữ liệu gốc, theo quy ước tính covariance nhất quán.

Correlation PCA đặt các biến vào cùng thang đo, nên thường phù hợp khi đơn vị đo khác nhau hoặc ta muốn mỗi feature có variance ban đầu bằng nhau.

### 3.3. Ví dụ lựa chọn

- Các phép đo cùng đơn vị, variance khác nhau có ý nghĩa: cân nhắc covariance PCA.
- Tuổi, thu nhập, số giao dịch, khoảng cách: thường cân nhắc standardization trước PCA.
- Dữ liệu đã được thiết kế với feature weights: giữ và ghi rõ trọng số đó; không tự động xóa bằng standardization.
- Dữ liệu có nhiều outlier: xem xét kiểm tra và xử lý chất lượng dữ liệu, robust transformation hoặc robust PCA chuyên biệt.

### 3.4. PCA luôn center dữ liệu

PCA cổ điển cần trừ mean trước khi tìm hướng biến thiên. Trong scikit-learn, PCA tự center các feature trước khi phân rã SVD.

Điều đó khác với scaling: PCA center nhưng **không tự chia mỗi feature cho standard deviation**. Nếu muốn correlation PCA, cần thêm bước chuẩn hóa scale trước PCA.

## 4. PCA từ góc nhìn eigenvalues và eigenvectors

### 4.1. Phân rã eigen

Với covariance matrix đối xứng $\mathbf S$, PCA giải:

\[
\mathbf S\mathbf v_j=\lambda_j\mathbf v_j.
\]

Trong đó:

- $\mathbf v_j$ là eigenvector, chỉ hướng của thành phần chính thứ $j$.
- $\lambda_j$ là eigenvalue, biểu diễn phương sai theo hướng đó.

Với covariance matrix xác định dương hoặc bán xác định dương, eigenvalues không âm. Ta sắp theo thứ tự giảm dần:

\[
\lambda_1\ge\lambda_2\ge\cdots\ge\lambda_p\ge0.
\]

Các eigenvectors được chọn trực chuẩn. Thành phần thứ nhất giữ variance lớn nhất; thành phần thứ hai vuông góc với thành phần thứ nhất và giữ variance lớn nhất còn lại, tiếp tục như vậy.

### 4.2. Principal component scores

Sau khi có eigenvector $\mathbf v_j$, score của quan sát $i$ trên thành phần $j$ là:

\[
z_{ij}=\mathbf x_{c,i}^\top\mathbf v_j.
\]

Gộp $k$ thành phần đầu:

\[
\mathbf Z_k=\mathbf X_c\mathbf V_k,
\]

trong đó $\mathbf V_k$ chứa $k$ eigenvectors đầu tiên dưới dạng các cột.

$\mathbf Z_k$ là biểu diễn mới có $k$ chiều. Các thành phần chính không tương quan tuyến tính trong tập fit theo cấu trúc PCA, nhưng không mặc nhiên độc lập thống kê trong mọi phân phối.

### 4.3. Tổng phương sai và explained variance ratio

Tổng phương sai của dữ liệu là tổng eigenvalues:

\[
\operatorname{TotalVariance}
=\sum_{j=1}^{p}\lambda_j.
\]

Tỷ lệ phương sai được giải thích bởi thành phần $j$:

\[
EVR_j=
\frac{\lambda_j}{\sum_{\ell=1}^{p}\lambda_\ell}.
\]

EVR cho biết thành phần đó giữ bao nhiêu phần tổng phương sai trong dữ liệu fit.

### 4.4. Phương sai giải thích tích lũy

Với $k$ thành phần đầu:

\[
C_k=\sum_{j=1}^{k}EVR_j.
\]

$C_k$ cho biết tổng tỷ lệ phương sai được giữ lại nếu chỉ giữ $k$ thành phần đầu.

Ví dụ:

| Thành phần | EVR | Cumulative EVR |
| --- | ---: | ---: |
| PC1 | 0,52 | 0,52 |
| PC2 | 0,24 | 0,76 |
| PC3 | 0,13 | 0,89 |
| PC4 | 0,07 | 0,96 |
| PC5 | 0,04 | 1,00 |

Nếu mục tiêu là giữ ít nhất 90% phương sai, cần 4 thành phần trong ví dụ này vì ba thành phần chỉ đạt 89%.

### 4.5. Eigenvalue và singular value

Trong triển khai thực tế, PCA thường được tính bằng Singular Value Decomposition (SVD) của ma trận đã center:

\[
\mathbf X_c=\mathbf U\mathbf\Sigma_{\mathrm{svd}}\mathbf V^\top.
\]

Các singular values $s_j$ liên hệ với eigenvalues covariance sample:

\[
\lambda_j=\frac{s_j^2}{n-1}.
\]

Dùng SVD thường ổn định số hơn so với tạo covariance rồi nghịch đảo trực tiếp, đặc biệt trong dữ liệu nhiều chiều.

### 4.6. Dấu của eigenvector không có ý nghĩa cố định

Nếu $\mathbf v_j$ là eigenvector thì $-\mathbf v_j$ cũng là eigenvector tương ứng cùng eigenvalue. Vì vậy, dấu của loading trên một thành phần có thể đảo giữa các lần chạy hoặc cách triển khai mà không làm thay đổi không gian PCA.

Khi so sánh loading, cần căn chỉnh dấu nếu muốn so sánh trực tiếp. Không diễn giải việc dấu PC1 đổi từ dương sang âm là cấu trúc dữ liệu đã đảo ngược.

## 5. Chọn số thành phần bằng cumulative explained variance

### 5.1. Ngưỡng phương sai

Một cách thường dùng là chọn số thành phần nhỏ nhất sao cho:

\[
C_k\ge\alpha,
\]

trong đó $\alpha$ là ngưỡng phương sai muốn giữ lại, ví dụ 0,90 hoặc 0,95.

Quy trình:

1. Fit PCA trên train với tất cả thành phần khả dụng.
2. Tính cumulative explained variance.
3. Tìm $k$ nhỏ nhất đạt ngưỡng đã định.
4. Fit pipeline cuối với $k$ thành phần.
5. Đánh giá downstream model trên validation/test.

### 5.2. Ngưỡng 90% hay 95% có phải quy tắc?

Không. Các ngưỡng 80%, 90%, 95% hoặc 99% là heuristic. Không có định luật nói rằng 95% variance luôn giữ đủ thông tin dự đoán.

Ví dụ, một feature có variance nhỏ nhưng rất hữu ích để dự đoán nhãn có thể bị loại ở các PC sau. Ngược lại, phương sai lớn có thể đến từ nhiễu đo lường hoặc biến động không liên quan tới target.

Chọn ngưỡng phải gắn với mục tiêu: nén dữ liệu và giữ cấu trúc tổng quát, giảm nhiễu, tăng tốc mô hình downstream, giữ chất lượng dự đoán hoặc trực quan hóa dữ liệu.

### 5.3. Ví dụ tính k

Giả sử EVR theo thứ tự là:

\[
[0{,}45,\;0{,}25,\;0{,}12,\;0{,}08,\;0{,}06,\;0{,}04].
\]

Cumulative EVR:

\[
[0{,}45,\;0{,}70,\;0{,}82,\;0{,}90,\;0{,}96,\;1{,}00].
\]

- Ngưỡng 80%: chọn $k=3$.
- Ngưỡng 90%: chọn $k=4$.
- Ngưỡng 95%: chọn $k=5$.

Chọn ngưỡng 95% thay vì 90% tăng thêm một thành phần. Cần đánh giá lợi ích thực tế của phần phương sai tăng thêm đó.

## 6. Scree plot và điểm khuỷu tay

### 6.1. Scree plot là gì?

Scree plot vẽ eigenvalue hoặc explained variance ratio theo số thứ tự thành phần.

Một số thành phần đầu thường giải thích nhiều phương sai; sau đó đường cong có thể giảm chậm và tương đối phẳng. Điểm mà độ dốc thay đổi rõ được gọi là elbow (điểm khuỷu tay).

Trực giác: giữ các thành phần trước elbow vì chúng mang nhiều biến thiên; các thành phần sau có thể đóng góp ít hơn.

### 6.2. Hạn chế của elbow

- Có thể không tồn tại elbow rõ.
- Người đọc có thể chọn các điểm khác nhau.
- Elbow không đảm bảo giữ đủ thông tin cho target.
- Dữ liệu nhiễu có thể tạo đường cong giảm đều mà không có điểm gãy.

Scree plot là công cụ khám phá, không nên là tiêu chí duy nhất.

### 6.3. Kaiser criterion

Một heuristic thường được nhắc đến là giữ các eigenvalues lớn hơn 1 khi PCA được thực hiện trên các biến đã standardize về variance 1.

Lý do: một thành phần được giữ cần giải thích nhiều variance hơn một feature chuẩn hóa ban đầu. Tuy nhiên, quy tắc này phụ thuộc correlation PCA/standardized features; không có cơ sở chung khi PCA trên covariance matrix với đơn vị gốc; có thể giữ quá ít hoặc quá nhiều thành phần; và không thay thế validation theo mục tiêu.

Chỉ dùng Kaiser criterion như tham khảo, không xem là quy tắc tối ưu phổ quát.

## 7. Chọn k theo mục tiêu downstream

### 7.1. PCA là bước tiền xử lý, không phải mục tiêu cuối

Nếu PCA dùng trước logistic regression, SVM hoặc mô hình khác, mục tiêu cuối thường là hiệu năng dự đoán trên dữ liệu mới.

Cách chọn k phù hợp:

1. Xác định dải k có ý nghĩa và khả thi.
2. Đặt StandardScaler và PCA trong cùng pipeline với mô hình downstream.
3. Dùng cross-validation trên train để so sánh các giá trị k.
4. Chọn k theo metric nghiệp vụ.
5. Đánh giá cấu hình đã chọn trên test độc lập.

Điều này có thể chọn k thấp hơn hoặc cao hơn ngưỡng cumulative variance.

### 7.2. Ví dụ variance giữ lại và dự đoán

| k | Cumulative variance | Macro F1 validation |
| ---: | ---: | ---: |
| 2 | 0,72 | 0,81 |
| 3 | 0,86 | 0,87 |
| 4 | 0,93 | 0,88 |
| 5 | 0,97 | 0,87 |
| 6 | 1,00 | 0,86 |

Nếu metric chính là macro F1, k=4 có thể là lựa chọn tốt trong ví dụ này. k=5 giữ nhiều variance hơn nhưng không cải thiện dự đoán.

Các con số chỉ minh họa; trong thực nghiệm cần xem độ dao động qua folds và độ chênh có đáng kể không.

### 7.3. Reconstruction error

PCA có thể đánh giá bằng sai số tái tạo:

\[
\hat{\mathbf X}
=\mathbf Z_k\mathbf V_k^\top+\boldsymbol\mu.
\]

Sai số tái tạo trung bình bình phương:

\[
MSE_{\mathrm{reconstruction}}
=
\frac1{np}
\|\mathbf X-\hat{\mathbf X}\|_F^2.
\]

Khi tăng k, reconstruction error trên dữ liệu fit không tăng và thường giảm. Nhưng reconstruction tốt không đồng nghĩa dự đoán target tốt.

### 7.4. Chọn theo ngân sách tài nguyên

Một số ứng dụng cần giới hạn số chiều đầu vào mô hình downstream, dung lượng lưu trữ, thời gian truyền dữ liệu, latency dự đoán hoặc chi phí hiển thị/diễn giải.

Có thể chọn k nhỏ hơn nếu chất lượng dự đoán chỉ giảm không đáng kể và tiết kiệm tài nguyên có giá trị. Cần ghi rõ trade-off.

## 8. PCA và data leakage

### 8.1. Vì sao fit PCA trước khi chia tập là sai?

PCA học mean, scale (nếu có StandardScaler), eigenvectors và explained variance từ dữ liệu dùng để fit.

Nếu fit scaler/PCA trên toàn bộ dữ liệu rồi mới chia train/test, thông tin phân phối của test đã ảnh hưởng đến biểu diễn của train. Dù không dùng nhãn test, đây vẫn là leakage từ test distribution.

### 8.2. Quy trình đúng

1. Chia train/test trước.
2. Fit imputer, scaler và PCA chỉ trên train.
3. Transform train bằng các tham số đã fit.
4. Transform validation/test bằng chính các tham số đó.
5. Chọn số thành phần và mô hình bằng validation/CV.
6. Giữ test cuối cho đánh giá độc lập.

### 8.3. Dùng Pipeline

Pipeline đảm bảo mỗi bước tiền xử lý được fit trong đúng phần train của từng fold cross-validation.

Với dữ liệu số:

~~~python
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("pca", PCA(n_components=0.95, svd_solver="full")),
    ("classifier", LogisticRegression(max_iter=2000)),
])
~~~

Trong GridSearchCV, scaler và PCA sẽ được fit riêng trong từng fold. Không tính PCA một lần trên toàn bộ dữ liệu trước khi cross-validation.

## 9. Outlier, missing values và feature có phương sai bằng 0

### 9.1. Outlier

Mean, variance và covariance nhạy với outlier. Một điểm cực đoan có thể kéo mean của feature, tăng variance, thay đổi hướng principal components hoặc khiến PC đầu tiên chủ yếu mô tả một vài điểm ngoại lệ.

Cần kiểm tra đơn vị, lỗi nhập, bản ghi bất thường và tính hợp lệ miền. Không tự động xóa mọi điểm xa vì outlier có thể là trường hợp thực tế quan trọng.

Có thể cân nhắc robust transformation, clipping theo quy tắc được xác định trên train, hoặc phương pháp Robust PCA chuyên biệt nếu bài toán yêu cầu. RobustScaler đơn thuần không biến covariance PCA thành robust PCA.

### 9.2. Missing values

PCA chuẩn không thể tính covariance/SVD trực tiếp khi ma trận còn NaN. Cần xử lý missing trước PCA:

- Impute median/mean cho feature số.
- Dùng cờ missing nếu việc thiếu mang thông tin.
- Loại feature chỉ khi có căn cứ.
- Dùng phương pháp chuyên biệt nếu missingness có cấu trúc phức tạp.

Imputer phải fit trên train trong pipeline, sau đó mới scale và PCA.

### 9.3. Feature hằng hoặc gần hằng

Nếu một feature có variance bằng 0, standard deviation bằng 0 và Z-score không xác định theo công thức thông thường. StandardScaler trong scikit-learn xử lý scale của feature hằng theo cách tránh chia cho 0, nhưng feature đó không mang thông tin biến thiên cho PCA.

Feature gần hằng có thể chứa rất ít tín hiệu và gây vấn đề số. Có thể loại bỏ bằng VarianceThreshold trong pipeline nếu phù hợp; ngưỡng phải được xác định mà không nhìn vào test.

### 9.4. Thứ tự tiền xử lý

Một pipeline thường dùng:

1. Impute missing.
2. Encode biến phân loại nếu có.
3. Scale các feature phù hợp.
4. PCA.
5. Mô hình downstream.

Thứ tự và cách xử lý từng nhóm feature phụ thuộc kiểu dữ liệu. Với dữ liệu mixed, cần dùng ColumnTransformer hoặc quy trình riêng cho numeric/categorical.

## 10. Dữ liệu phân loại, dữ liệu hỗn hợp và dữ liệu thưa

### 10.1. PCA không trực tiếp hiểu nhãn danh mục

PCA cổ điển làm việc trên ma trận số và dựa trên covariance. Nếu một biến màu sắc được mã hóa Red=1, Blue=2, Green=3, PCA sẽ coi khoảng cách số là có ý nghĩa, dù mã hóa có thể tùy ý.

Với dữ liệu danh mục không thứ bậc, cần one-hot encoding hoặc phương pháp giảm chiều phù hợp dữ liệu hỗn hợp. Tuy nhiên, one-hot tạo ma trận nhiều cột và PCA tuyến tính trên đó có thể khó diễn giải.

### 10.2. One-hot và trọng số nhóm

Khi một biến danh mục có rất nhiều mức, nó có thể tạo nhiều cột one-hot. Nhóm feature này có thể ảnh hưởng đáng kể tới covariance và PCA chỉ vì số cột lớn.

Cần cân nhắc gộp mức hiếm theo quy tắc fit trên train, trọng số nhóm feature nếu có căn cứ, feature selection trước PCA, phương pháp giảm chiều phù hợp dữ liệu hỗn hợp và so sánh hiệu quả downstream thay vì chỉ nhìn explained variance.

### 10.3. Dữ liệu sparse

PCA center dữ liệu, việc center một ma trận sparse có thể làm ma trận trở nên dense và tốn bộ nhớ.

Với dữ liệu sparse lớn như TF-IDF, có thể cân nhắc TruncatedSVD. TruncatedSVD không center dữ liệu như PCA, vì vậy kết quả không hoàn toàn tương đương PCA trên dữ liệu đã center.

StandardScaler có thể dùng với `with_mean=False` để giữ sparsity, nhưng điều này không tự giải quyết việc PCA cần center. Cần chọn thuật toán theo cấu trúc dữ liệu và ngân sách bộ nhớ.

## 11. Whitening và lựa chọn biến đổi sau PCA

### 11.1. Whitening là gì?

Whitening scale các principal component scores để variance của mỗi thành phần giữ lại xấp xỉ 1:

\[
z^{(white)}_j=
\frac{z_j}{\sqrt{\lambda_j}}.
\]

Trong scikit-learn, PCA hỗ trợ `whiten=True`. Sau whitening, các thành phần được scale để có phương sai đơn vị theo quy ước của estimator.

### 11.2. Khi nào whitening có thể hữu ích?

- Một thuật toán downstream cần các chiều có scale tương đương.
- Muốn loại bỏ chênh lệch variance giữa các thành phần chính.
- Một số thuật toán hoặc ứng dụng xử lý tín hiệu giả định dữ liệu đã whiten.

### 11.3. Rủi ro của whitening

Whitening loại bỏ thông tin về độ lớn phương sai tương đối giữa các thành phần. Các thành phần có eigenvalue nhỏ bị chia cho căn eigenvalue nhỏ, có thể khuếch đại nhiễu.

Do đó, không bật whitening mặc định chỉ vì đã dùng PCA; so sánh downstream performance có/không whitening; chỉ fit whitening trên train trong pipeline; và ghi rõ whitening khi báo cáo mô hình vì nó thay đổi scale của biểu diễn.

## 12. Chọn k bằng các phương pháp khác nhau

### 12.1. Cumulative variance

Phù hợp khi mục tiêu là nén và giữ một tỷ lệ phương sai tổng thể. Ưu điểm là đơn giản và dễ báo cáo. Hạn chế là variance không đồng nghĩa thông tin dự đoán.

### 12.2. Scree plot/elbow

Phù hợp cho khám phá cấu trúc số chiều. Ưu điểm là trực quan; hạn chế là chủ quan khi không có elbow rõ.

### 12.3. Kaiser criterion

Chỉ nên cân nhắc với PCA trên feature đã standardize, và vẫn là heuristic. Không dùng eigenvalue > 1 như quy tắc phổ quát.

### 12.4. Cross-validation downstream

Phù hợp khi PCA là bước tiền xử lý cho mô hình dự đoán. Chọn k theo metric validation, đồng thời xem độ ổn định qua folds.

### 12.5. Reconstruction error

Phù hợp khi mục tiêu là nén/tái tạo dữ liệu. Chọn k theo mức sai số tái tạo chấp nhận được, có thể kiểm tra trên validation.

### 12.6. Parallel analysis

Parallel analysis so sánh eigenvalues quan sát được với eigenvalues từ dữ liệu ngẫu nhiên có cấu trúc biên tương tự. Giữ những thành phần có eigenvalue lớn hơn ngưỡng tham chiếu ngẫu nhiên theo quy tắc đã chọn.

Phương pháp này giúp tránh giữ các thành phần chỉ phản ánh nhiễu lấy mẫu. Tuy nhiên, cách tạo dữ liệu tham chiếu, số lần mô phỏng và percentile sử dụng phải được ghi rõ; đây không phải phép thử tuyệt đối.

### 12.7. So sánh các tiêu chí

| Tiêu chí | Mục tiêu phù hợp | Câu hỏi chính |
| --- | --- | --- |
| Cumulative EVR | Nén/giữ phương sai | Giữ bao nhiêu biến thiên? |
| Scree/elbow | Khám phá số chiều | Đường eigenvalue đổi độ dốc ở đâu? |
| Kaiser | Heuristic với correlation PCA | Có eigenvalue lớn hơn 1 không? |
| Cross-validation | Dự đoán downstream | k nào cho metric tốt và ổn định? |
| Reconstruction error | Tái tạo dữ liệu | Sai số tái tạo còn chấp nhận được không? |
| Parallel analysis | Phân biệt tín hiệu và nhiễu | Eigenvalue có vượt mức ngẫu nhiên không? |

## 13. Ví dụ Python: chuẩn hóa và xem explained variance

Ví dụ dùng Iris để minh họa. Bốn đặc trưng có đơn vị tương đối tương thích nhưng vẫn thực hiện standardization để cho thấy quy trình correlation PCA. Kết quả trên Iris không đại diện cho dữ liệu thực tế khác.

### 13.1. Chia dữ liệu trước, fit scaler/PCA trên train

~~~python
import numpy as np
import pandas as pd

from sklearn.datasets import load_iris
from sklearn.decomposition import PCA
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

iris = load_iris()
X = iris.data
y = iris.target

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

pca = PCA()
Z_train = pca.fit_transform(X_train_scaled)
Z_test = pca.transform(X_test_scaled)

evr = pca.explained_variance_ratio_
cumulative_evr = np.cumsum(evr)

variance_table = pd.DataFrame({
    "component": np.arange(1, len(evr) + 1),
    "explained_variance_ratio": evr,
    "cumulative_explained_variance": cumulative_evr,
})

print(variance_table)
~~~

Scaler và PCA chỉ fit trên train. Test được transform bằng mean, scale và principal components đã học từ train.

### 13.2. Tìm số thành phần nhỏ nhất đạt ngưỡng

~~~python
target_variance = 0.95

n_components = int(
    np.searchsorted(cumulative_evr, target_variance) + 1
)

print("Components needed:", n_components)
print(
    "Retained variance:",
    cumulative_evr[n_components - 1],
)
~~~

Nếu ngưỡng 95% nằm giữa hai thành phần, chọn số nguyên nhỏ nhất đạt hoặc vượt ngưỡng. Đây là tiêu chí nén phương sai, chưa phải bằng chứng số thành phần đó tối ưu cho phân loại.

### 13.3. Scree plot và cumulative variance

~~~python
import matplotlib.pyplot as plt

component_numbers = np.arange(1, len(evr) + 1)

fig, ax1 = plt.subplots(figsize=(8, 5))
ax1.plot(
    component_numbers,
    evr,
    marker="o",
    label="Explained variance ratio",
)
ax1.set_xlabel("Principal component")
ax1.set_ylabel("Explained variance ratio")

ax2 = ax1.twinx()
ax2.plot(
    component_numbers,
    cumulative_evr,
    marker="s",
    linestyle="--",
    label="Cumulative explained variance",
)
ax2.axhline(
    target_variance,
    linestyle=":",
    label="Target variance",
)
ax2.set_ylabel("Cumulative explained variance")

fig.legend(loc="center right", bbox_to_anchor=(0.98, 0.75))
plt.title("PCA scree plot and cumulative variance")
plt.tight_layout()
plt.show()
~~~

Scree plot cho thấy mức đóng góp của từng thành phần; đường cumulative cho thấy tổng phương sai giữ lại. Elbow cần được xem như dấu hiệu khám phá, không phải lựa chọn tự động.

## 14. Ví dụ Python: chọn k bằng cross-validation

Nếu mục tiêu là phân loại, có thể chọn k bằng macro F1 của mô hình downstream. Ví dụ dùng pipeline StandardScaler → PCA → LogisticRegression.

~~~python
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("pca", PCA(svd_solver="full")),
    ("classifier", LogisticRegression(max_iter=2000)),
])

parameter_grid = {
    "pca__n_components": [1, 2, 3, 4],
    "classifier__C": [0.1, 1.0, 10.0],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    pipeline,
    parameter_grid,
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV macro F1:", search.best_score_)

best_model = search.best_estimator_
test_prediction = best_model.predict(X_test)
~~~

Trong mỗi fold, scaler và PCA được fit lại chỉ trên phần train của fold. GridSearchCV chọn k và C bằng cross-validation trên tập train ban đầu. Không dùng test để điều chỉnh tham số.

Nếu số feature hoặc số mẫu thay đổi, dải k phải phù hợp với giới hạn của từng fold. Trong ví dụ Iris có bốn đặc trưng, nên các giá trị 1–4 hợp lệ.

## 15. Ví dụ Python: reconstruction error

Nếu mục tiêu là nén và tái tạo dữ liệu, có thể so sánh reconstruction error theo k.

~~~python
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
import numpy as np

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

reconstruction_results = []

for k in range(1, X_train_scaled.shape[1] + 1):
    pca_k = PCA(n_components=k, svd_solver="full")
    Z_train_k = pca_k.fit_transform(X_train_scaled)

    X_test_projected = pca_k.transform(X_test_scaled)
    X_test_reconstructed = pca_k.inverse_transform(
        X_test_projected
    )

    reconstruction_mse = np.mean(
        (X_test_scaled - X_test_reconstructed) ** 2
    )

    reconstruction_results.append({
        "n_components": k,
        "test_reconstruction_mse": reconstruction_mse,
        "train_explained_variance": (
            pca_k.explained_variance_ratio_.sum()
        ),
    })

print(pd.DataFrame(reconstruction_results))
~~~

PCA được fit trên train; reconstruction error được tính trên test đã transform bằng scaler train. Nếu dùng test để chọn k, test sẽ trở thành dữ liệu lựa chọn. Trong quy trình thực, dùng validation cho chọn k và giữ test cuối cho báo cáo xác nhận.

## 16. PCA với dữ liệu sparse

Với ma trận sparse lớn, PCA center dữ liệu và có thể làm tăng bộ nhớ đáng kể. Ví dụ TF-IDF thường được lưu dạng sparse.

Có thể dùng TruncatedSVD:

~~~python
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

documents = [
    "machine learning builds predictive models",
    "dimensionality reduction compresses feature spaces",
    "principal component analysis finds directions of variance",
    "text classification often uses sparse tfidf features",
]

vectorizer = TfidfVectorizer()
X_sparse = vectorizer.fit_transform(documents)

svd = TruncatedSVD(
    n_components=2,
    random_state=42,
)

X_reduced = svd.fit_transform(X_sparse)

print("Original shape:", X_sparse.shape)
print("Reduced shape:", X_reduced.shape)
print("Explained variance ratio:", svd.explained_variance_ratio_)
~~~

Đây là minh họa API. Trong dự án thật, vectorizer và TruncatedSVD phải nằm trong pipeline fit trên train; tài liệu test không được tham gia xây dựng vocabulary hoặc components.

TruncatedSVD không center ma trận như PCA, vì vậy explained variance và components có cách diễn giải khác. Không gọi kết quả này là PCA chính xác trên dữ liệu sparse đã center.

## 17. Diễn giải components và loadings

### 17.1. Loading là gì?

Principal component là tổ hợp tuyến tính của các feature:

\[
PC_j=\sum_{\ell=1}^{p}v_{\ell j}X_\ell.
\]

Hệ số $v_{\ell j}$ là loading (theo cách gọi phổ biến) của feature $\ell$ trên component $j$. Loading có độ lớn lớn cho thấy feature đóng góp nhiều vào hướng đó theo biểu diễn đã chọn.

Cần xem cả dấu, độ lớn, scale và tương quan giữa feature. Dấu của cả một component có thể đảo mà không đổi kết quả PCA.

### 17.2. Đặt tên thành phần

Nếu PC1 có loading lớn dương trên thu nhập và chi tiêu, có thể mô tả là trục liên quan đến mức độ kinh tế/chi tiêu. Nhưng cần kiểm tra feature có được standardize không, loading có dấu và độ lớn ra sao, có feature tương quan mạnh làm diễn giải khó không, và cấu trúc có ổn định qua các mẫu train không.

Tên component là cách diễn giải của nhà phân tích, không phải nhãn tự động do PCA tạo ra.

### 17.3. PCA không tối ưu khả năng phân biệt lớp

PCA là unsupervised: nó không dùng nhãn $y$ khi tìm components. Một hướng có variance cao có thể không giúp phân loại.

Nếu mục tiêu là tìm chiều phân biệt nhãn, có thể cân nhắc supervised feature selection, Linear Discriminant Analysis hoặc phương pháp giảm chiều có giám sát. Cần chọn theo mục tiêu và tránh đưa nhãn test vào quy trình.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| PCA trên feature có đơn vị rất khác nhau mà không xem xét scaling | Feature variance lớn chi phối components | Xem mục tiêu covariance hay correlation PCA |
| Standardize mọi feature một cách máy móc | Mất thông tin về độ biến thiên có ý nghĩa | Chọn scaling theo kiến thức miền |
| Nhầm feature standardization với row normalization | Thay đổi sai hình học dữ liệu | Phân biệt scale theo cột và norm theo hàng |
| Nghĩ PCA tự scale dữ liệu | PCA chỉ center, không tự chia standard deviation | Đặt scaler trước PCA nếu cần |
| Fit scaler/PCA trên toàn bộ dữ liệu | Leakage từ validation/test | Dùng pipeline fit trên train |
| Chọn k chỉ theo 95% variance | Có thể giữ chiều không hữu ích cho target hoặc loại chiều quan trọng | Đánh giá downstream performance |
| Chọn k bằng test | Test không còn độc lập | Chọn bằng validation/CV |
| Coi elbow luôn rõ ràng | Chọn k chủ quan | Kết hợp nhiều tiêu chí và nêu căn cứ |
| Dùng Kaiser > 1 trên covariance PCA bất kỳ | Quy tắc không phù hợp thang đo | Chỉ cân nhắc với standardized/correlation PCA |
| Bỏ qua outlier | Components bị kéo bởi điểm cực đoan | Kiểm tra dữ liệu và độ nhạy |
| Đưa NaN trực tiếp vào PCA | Fit lỗi hoặc không xác định | Impute trong pipeline |
| PCA one-hot mà không xem cấu trúc danh mục | Components khó diễn giải, nhóm nhiều cột chi phối | Cân nhắc phương pháp cho dữ liệu hỗn hợp |
| Dùng PCA trực tiếp với sparse matrix lớn | Tốn bộ nhớ do centering | Cân nhắc TruncatedSVD và hiểu khác biệt |
| Whitening không có lý do | Khuếch đại thành phần variance nhỏ/nhiễu | Chỉ dùng khi downstream cần và đã validation |
| Diễn giải loading như tác động nhân quả | Kết luận sai về feature | Loading chỉ mô tả cấu trúc tuyến tính của dữ liệu |

## 19. Bài tập tự kiểm tra

### Bài 1. Tính Z-score

Một feature có mean bằng 20 và standard deviation bằng 4. Quan sát có giá trị 28.

**Câu hỏi:** Z-score là bao nhiêu?

**Tự đối chiếu:**

\[
z=(28-20)/4=2.
\]

Quan sát nằm hai độ lệch chuẩn trên mean.

### Bài 2. Chọn covariance hay correlation PCA

Một dataset có chiều cao tính bằng cm và thu nhập tính bằng đồng. Mục tiêu là để mỗi biến đóng góp ban đầu theo variance tương đương.

**Câu hỏi:** Nên cân nhắc cách nào?

**Tự đối chiếu:** Standardize feature rồi PCA trên dữ liệu đã chuẩn hóa, tương ứng correlation PCA. Cần xác nhận việc đặt variance ban đầu bằng nhau phù hợp mục tiêu.

### Bài 3. Tính cumulative variance

EVR của ba PC đầu lần lượt là 0,50; 0,25; 0,15.

**Câu hỏi:** Cumulative variance sau ba PC là bao nhiêu?

**Tự đối chiếu:** $0,50+0,25+0,15=0,90$, tức 90%.

### Bài 4. Chọn k theo ngưỡng

Cumulative EVR là [0,40; 0,68; 0,84; 0,93; 0,98; 1,00].

**Câu hỏi:** Số PC tối thiểu để giữ ít nhất 90% variance là bao nhiêu?

**Tự đối chiếu:** $k=4$, vì ba PC đạt 84%, bốn PC đạt 93%.

### Bài 5. Eigenvalue và explained variance

Ba eigenvalues là 6, 3, 1.

**Câu hỏi:** EVR của PC1 và cumulative EVR của hai PC đầu là bao nhiêu?

**Tự đối chiếu:** Tổng eigenvalue là 10. PC1 giải thích 60%; hai PC đầu giải thích $(6+3)/10=90\%$.

### Bài 6. Vì sao phải fit PCA trong pipeline?

Một nhóm fit PCA trên toàn bộ X trước khi chia train/test.

**Câu hỏi:** Vì sao đây là leakage dù PCA không dùng nhãn?

**Tự đối chiếu:** PCA đã học mean/covariance/eigenvectors từ phân phối test. Test ảnh hưởng đến biểu diễn train. Chia trước và fit PCA chỉ trên train hoặc trong từng fold.

### Bài 7. Variance cao nhưng ít liên quan target

PC1 giữ 70% tổng variance nhưng macro F1 của mô hình downstream giảm khi chỉ dùng PC1.

**Câu hỏi:** Vì sao điều này có thể xảy ra?

**Tự đối chiếu:** PCA tối ưu variance không giám sát nhãn. PC1 có thể mô tả biến thiên lớn nhưng không mang tín hiệu phân loại; thông tin hữu ích có thể nằm ở PC sau.

### Bài 8. Outlier

Một điểm có giá trị feature lớn gấp 100 lần phần còn lại.

**Câu hỏi:** Điểm đó có thể ảnh hưởng PCA như thế nào?

**Tự đối chiếu:** Có thể kéo mean, tăng covariance và làm hướng PC xoay về phía outlier. Cần kiểm tra tính hợp lệ và phân tích độ nhạy.

### Bài 9. Sparse matrix

Một tập TF-IDF có 100.000 cột và rất thưa.

**Câu hỏi:** Vì sao TruncatedSVD thường được cân nhắc thay PCA trực tiếp?

**Tự đối chiếu:** PCA center ma trận, có thể làm sparse matrix thành dense và tốn bộ nhớ. TruncatedSVD không center, làm việc trực tiếp với sparse matrix nhưng không tương đương hoàn toàn PCA đã center.

### Bài 10. Whitening

Một nhóm bật whitening dù mô hình downstream không cần các PC có variance bằng nhau.

**Câu hỏi:** Rủi ro là gì?

**Tự đối chiếu:** Whitening loại bỏ scale variance giữa PC và có thể khuếch đại nhiễu ở thành phần có eigenvalue nhỏ. Chỉ dùng nếu có lý do và kết quả validation hỗ trợ.

### Bài 11. Chọn k theo downstream

Hai cấu hình giữ 90% và 97% variance có macro F1 validation lần lượt 0,91 và 0,90.

**Câu hỏi:** Có nên mặc định chọn cấu hình 97%?

**Tự đối chiếu:** Không. Nếu mục tiêu là dự đoán và cấu hình 90% có hiệu năng tốt hơn, ít chiều hơn, nó có thể phù hợp hơn. Cần xem độ ổn định qua folds và xác nhận trên test độc lập.

## 20. Checklist trước khi sử dụng PCA

- [ ] Xác định mục tiêu là khám phá, nén, tái tạo hay cải thiện dự đoán.
- [ ] Kiểm tra đơn vị, variance và ý nghĩa của từng feature.
- [ ] Quyết định covariance PCA hay correlation PCA.
- [ ] Phân biệt standardization theo feature với normalization theo hàng.
- [ ] Xử lý missing values trước PCA.
- [ ] Kiểm tra outlier và feature hằng/gần hằng.
- [ ] Xem xét biến phân loại, one-hot và dữ liệu sparse.
- [ ] Chia train/test trước khi fit scaler hoặc PCA.
- [ ] Đặt imputer, scaler và PCA trong pipeline.
- [ ] Tính explained variance và cumulative explained variance trên train.
- [ ] Dùng scree plot/elbow như công cụ khám phá, không phải quy tắc duy nhất.
- [ ] Chọn k theo downstream CV nếu mục tiêu là dự đoán.
- [ ] Dùng reconstruction error nếu mục tiêu là tái tạo/nén.
- [ ] Chỉ dùng whitening khi downstream có lý do rõ.
- [ ] Ghi lại scaler, số thành phần, EVR, solver và phiên bản dữ liệu.
- [ ] Đánh giá cuối trên test độc lập sau khi đóng băng pipeline.

## Ghi nhớ

PCA tìm các hướng có phương sai lớn nhất. Vì vậy, thang đo đầu vào quyết định hình học mà PCA nhìn thấy. StandardScaler đưa mỗi feature về mean 0 và variance gần 1, tương ứng với cách tiếp cận correlation PCA; covariance PCA giữ độ lớn variance ở đơn vị gốc. Chọn cách nào phải dựa trên ý nghĩa feature và mục tiêu phân tích.

Mỗi principal component có eigenvalue và eigenvector; explained variance ratio đo phần phương sai được giữ, còn cumulative explained variance cho biết tổng phương sai sau k thành phần. Có thể chọn k bằng ngưỡng cumulative variance, scree plot, Kaiser heuristic, reconstruction error hoặc cross-validation của mô hình downstream. Các tiêu chí này trả lời những câu hỏi khác nhau, không thể thay thế lẫn nhau.

Luôn chia dữ liệu trước khi fit imputer, scaler và PCA. Dùng pipeline để mọi bước được fit bên trong từng fold, chọn k trên validation và giữ test độc lập. Một biểu diễn giữ nhiều variance chưa chắc giữ thông tin dự đoán; số thành phần phù hợp phải cân bằng chất lượng, độ ổn định, khả năng diễn giải và chi phí triển khai.

