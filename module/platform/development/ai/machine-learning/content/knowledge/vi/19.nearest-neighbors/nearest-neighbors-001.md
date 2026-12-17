# Nguyên lý k-nearest neighbors cho phân loại và hồi quy

## Mục tiêu học tập

Trong chương **Láng giềng gần nhất** của module **AI_MACHINE_LEARNING**, k-nearest neighbors (KNN) là một phương pháp học có giám sát dựa trên độ tương tự giữa các quan sát. Khi cần dự đoán cho một điểm mới, KNN tìm những điểm huấn luyện gần nhất rồi tổng hợp nhãn hoặc giá trị mục tiêu của chúng.

Sau bài học, bạn có thể:

1. Mô tả quy trình KNN và phân biệt KNN cho **phân loại** với KNN cho **hồi quy**.
2. Giải thích vai trò của số láng giềng $k$, metric khoảng cách và quy tắc tổng hợp dự đoán.
3. Tính khoảng cách Euclidean, Manhattan và Minkowski; hiểu khi nào cần cân nhắc metric khác.
4. Chuẩn hóa đặc trưng để tránh biến có thang đo lớn chi phối khoảng cách.
5. Chọn $k$, khoảng cách có trọng số và quy tắc xử lý hòa phiếu dựa trên validation.
6. Nhận diện tác động của mất cân bằng lớp, dữ liệu nhiều chiều, biến phân loại, giá trị thiếu và outlier.
7. Phân biệt chi phí dự đoán, lưu trữ và huấn luyện của KNN; hiểu các cấu trúc tìm kiếm láng giềng.
8. Xây dựng pipeline KNN bằng scikit-learn, đánh giá đúng cách và tránh data leakage.

**Ý tưởng cốt lõi:** KNN không học một phương trình hệ số cố định như hồi quy tuyến tính. Mô hình giữ lại dữ liệu huấn luyện và dự đoán bằng cách tìm những quan sát gần điểm cần dự đoán theo một định nghĩa khoảng cách đã chọn.

## 1. KNN là gì?

### 1.1. Nguyên lý láng giềng gần nhất

Giả sử mỗi quan sát được biểu diễn bằng vector đặc trưng:

\[
\mathbf x_i=(x_{i1},x_{i2},\ldots,x_{ip}).
\]

Ta có tập huấn luyện gồm các cặp $(\mathbf x_i,y_i)$. Với một điểm mới $\mathbf x_q$, KNN thực hiện:

1. Tính khoảng cách từ $\mathbf x_q$ đến các điểm huấn luyện.
2. Sắp xếp theo khoảng cách tăng dần.
3. Chọn $k$ điểm gần nhất.
4. Tổng hợp nhãn hoặc giá trị mục tiêu của $k$ láng giềng để tạo dự đoán.

Những điểm gần nhau được giả định có xu hướng có nhãn hoặc kết quả tương tự nhau. Đây là giả định về cấu trúc dữ liệu, không phải quy luật luôn đúng.

KNN thường được gọi là **lazy learner** (học lười): giai đoạn fit chủ yếu lưu dữ liệu và chuẩn bị cấu trúc tìm kiếm; phần lớn công việc được thực hiện khi có yêu cầu dự đoán.

### 1.2. KNN dùng cho hai loại bài toán

| Bài toán | Mục tiêu | Cách tổng hợp láng giềng |
| --- | --- | --- |
| Phân loại | Dự đoán nhãn rời rạc | Bỏ phiếu đa số hoặc bỏ phiếu có trọng số |
| Hồi quy | Dự đoán giá trị số | Trung bình hoặc trung bình có trọng số |

Ví dụ phân loại: một yêu cầu hỗ trợ mới được gán vào nhóm tài khoản, thanh toán, giao hàng hoặc kỹ thuật dựa trên những yêu cầu gần nhất.

Ví dụ hồi quy: dự đoán giá căn hộ mới bằng cách tổng hợp giá của những căn có diện tích, số phòng và vị trí tương tự.

### 1.3. KNN là phương pháp dựa trên dữ liệu

KNN không tạo ra một ranh giới quyết định toàn cục đơn giản như hồi quy logistic. Quyết định tại mỗi điểm phụ thuộc vào vùng dữ liệu huấn luyện xung quanh nó.

Vì vậy:

- Thêm hoặc xóa một số quan sát có thể thay đổi dự đoán gần các quan sát đó.
- Thay đổi cách scale hoặc metric có thể làm thay đổi thứ tự láng giềng.
- Một điểm mới nằm xa mọi quan sát huấn luyện vẫn sẽ có $k$ láng giềng, dù chúng có thể không thực sự tương tự.
- Việc chọn $k$ và metric là một phần quan trọng của mô hình, không phải chi tiết phụ.

## 2. KNN cho phân loại

### 2.1. Bỏ phiếu đa số

Với điểm truy vấn $\mathbf x_q$, gọi $N_k(\mathbf x_q)$ là tập $k$ láng giềng gần nhất. Dự đoán phân loại theo bỏ phiếu đa số:

\[
\hat y_q=
\operatorname{mode}
\{y_i:i\in N_k(\mathbf x_q)\}.
\]

Lớp xuất hiện nhiều nhất trong nhóm láng giềng được chọn.

Ví dụ, với $k=5$, nhãn của năm láng giềng là:

\[
[A,A,B,A,B].
\]

Lớp A có ba phiếu, lớp B có hai phiếu, nên KNN dự đoán A.

Bỏ phiếu đa số coi mọi láng giềng có ảnh hưởng như nhau, bất kể một điểm cách truy vấn 0,1 đơn vị hay 10 đơn vị. Khi khoảng cách mang nhiều thông tin, có thể dùng bỏ phiếu có trọng số.

### 2.2. Xác suất lớp từ tần suất láng giềng

Một ước lượng đơn giản cho xác suất lớp $c$ là tỷ lệ láng giềng thuộc lớp đó:

\[
\hat P(Y=c\mid\mathbf x_q)
=\frac{1}{k}
\sum_{i\in N_k(\mathbf x_q)}
\mathbb 1(y_i=c).
\]

Với năm láng giềng có ba nhãn A và hai nhãn B, ước lượng là:

\[
\hat P(A\mid\mathbf x_q)=3/5=0{,}6,
\qquad
\hat P(B\mid\mathbf x_q)=2/5=0{,}4.
\]

Đây là tần suất cục bộ trong nhóm láng giềng, không tự động là xác suất đã được calibration. Khi cần ra quyết định nhạy với xác suất, cần đánh giá calibration trên dữ liệu độc lập.

### 2.3. Bỏ phiếu có trọng số khoảng cách

Có thể cho điểm gần ảnh hưởng nhiều hơn. Một dạng trọng số:

\[
w_i=\frac{1}{(d(\mathbf x_q,\mathbf x_i)+\epsilon)^r},
\]

trong đó $r>0$ điều khiển mức giảm trọng số và $\epsilon>0$ tránh chia cho 0.

Điểm cho lớp $c$:

\[
S_c(\mathbf x_q)
=\sum_{i\in N_k(\mathbf x_q)}
w_i\mathbb 1(y_i=c).
\]

Mô hình chọn lớp có tổng trọng số lớn nhất.

Một lựa chọn khác là trọng số nghịch đảo khoảng cách $1/d_i$. Thư viện có thể xử lý riêng trường hợp điểm trùng chính xác với truy vấn để tránh chia cho 0. Cần hiểu hành vi cụ thể của API và không tự đặt một epsilon tùy tiện nếu khoảng cách đã được định nghĩa theo quy ước khác.

### 2.4. Ví dụ bỏ phiếu có trọng số

Một điểm mới có ba láng giềng:

| Láng giềng | Lớp | Khoảng cách | Trọng số minh họa $1/d$ |
| --- | --- | ---: | ---: |
| 1 | A | 0,2 | 5,00 |
| 2 | B | 0,4 | 2,50 |
| 3 | B | 1,5 | 0,67 |

Bỏ phiếu đa số chọn B vì B có hai trong ba láng giềng.

Bỏ phiếu có trọng số:

- Điểm lớp A: 5,00.
- Điểm lớp B: 2,50 + 0,67 = 3,17.

Do láng giềng gần nhất thuộc A có trọng số lớn, mô hình có trọng số chọn A. Ví dụ này cho thấy hai quy tắc tổng hợp có thể tạo kết quả khác nhau.

## 3. KNN cho hồi quy

### 3.1. Trung bình của các láng giềng

Với biến mục tiêu số $y_i$, dự đoán cơ bản là trung bình các giá trị của $k$ láng giềng:

\[
\hat y_q=
\frac{1}{k}\sum_{i\in N_k(\mathbf x_q)}y_i.
\]

Ví dụ, ba căn hộ gần nhất có giá thuê 8, 9 và 10 triệu đồng/tháng. Với $k=3$:

\[
\hat y_q=(8+9+10)/3=9.
\]

Mô hình dự đoán giá thuê 9 triệu đồng/tháng.

### 3.2. Trung bình có trọng số

Nếu muốn căn hộ gần hơn ảnh hưởng mạnh hơn:

\[
\hat y_q=
\frac{\sum_{i\in N_k(\mathbf x_q)}w_i y_i}
{\sum_{i\in N_k(\mathbf x_q)}w_i}.
\]

Dùng trọng số nghịch đảo khoảng cách có thể làm dự đoán nhạy hơn với những quan sát rất gần. Điều này hữu ích nếu độ tương tự cục bộ thực sự đáng tin, nhưng cũng có thể làm mô hình nhạy với nhiễu hoặc một điểm đo sai nằm cực gần truy vấn.

### 3.3. Giới hạn của dự đoán hồi quy KNN

KNN hồi quy thường dự đoán trong vùng giá trị của các láng giềng được chọn. Nó không tự ngoại suy một xu hướng tuyến tính ra xa dữ liệu huấn luyện.

Nếu cần dự đoán cho căn hộ lớn hơn rất nhiều so với mọi căn đã quan sát, KNN vẫn trả trung bình các căn gần nhất theo metric, nhưng kết quả có thể không đáng tin. Cần theo dõi khoảng cách đến láng giềng gần nhất và miền dữ liệu huấn luyện.

## 4. Khoảng cách: nền tảng của KNN

### 4.1. Euclidean distance

Khoảng cách Euclidean là độ dài đường thẳng giữa hai điểm:

\[
d_2(\mathbf x,\mathbf z)
=\sqrt{\sum_{j=1}^{p}(x_j-z_j)^2}.
\]

Với hai điểm $(1,2)$ và $(4,6)$:

\[
d_2=\sqrt{(4-1)^2+(6-2)^2}
=\sqrt{9+16}=5.
\]

Euclidean thường phù hợp với đặc trưng số liên tục có thang đo tương thích và hình học không gian được mô tả hợp lý bằng khoảng cách L2.

### 4.2. Manhattan distance

Khoảng cách Manhattan là tổng trị tuyệt đối chênh lệch từng chiều:

\[
d_1(\mathbf x,\mathbf z)
=\sum_{j=1}^{p}|x_j-z_j|.
\]

Với hai điểm $(1,2)$ và $(4,6)$:

\[
d_1=|4-1|+|6-2|=3+4=7.
\]

Manhattan có thể phù hợp trong một số bối cảnh mà tổng độ lệch theo từng chiều dễ diễn giải hoặc ít muốn bình phương chênh lệch lớn.

### 4.3. Minkowski distance

Minkowski là họ khoảng cách tổng quát:

\[
d_r(\mathbf x,\mathbf z)
=\left(\sum_{j=1}^{p}|x_j-z_j|^r\right)^{1/r}.
\]

- $r=1$: Manhattan.
- $r=2$: Euclidean.
- $r$ lớn hơn: chênh lệch lớn ở một chiều có ảnh hưởng mạnh hơn.

Không có metric luôn tốt nhất. Cần chọn theo bản chất đặc trưng, kiến thức miền và kết quả validation.

### 4.4. Chebyshev distance

Khoảng cách Chebyshev lấy chênh lệch lớn nhất trên mọi chiều:

\[
d_\infty(\mathbf x,\mathbf z)
=\max_j|x_j-z_j|.
\]

Nó có thể hữu ích khi một điểm được coi là gần nếu sai khác lớn nhất ở bất kỳ thuộc tính nào vẫn nhỏ.

### 4.5. Cosine distance và dữ liệu văn bản

Cosine similarity đo góc giữa hai vector:

\[
\operatorname{cosine\_sim}(\mathbf x,\mathbf z)
=\frac{\mathbf x^\top\mathbf z}
{\|\mathbf x\|_2\|\mathbf z\|_2}.
\]

Cosine distance thường được định nghĩa là:

\[
d_{\cos}=1-\operatorname{cosine\_sim}.
\]

Cosine thường hữu ích với vector thưa như TF-IDF, khi hướng của vector biểu diễn mẫu từ quan trọng hơn độ lớn tổng thể. Cần xử lý vector zero vì cosine không xác định khi một vector có norm bằng 0.

Không nên dùng cosine chỉ vì dữ liệu là văn bản; hãy đánh giá trên validation và kiểm tra cách vector hóa, tokenization và độ dài tài liệu.

### 4.6. Khoảng cách Mahalanobis

Khi đặc trưng có tương quan hoặc thang đo khác nhau, có thể cân nhắc Mahalanobis:

\[
d_M(\mathbf x,\mathbf z)
=\sqrt{(\mathbf x-\mathbf z)^\top
\mathbf\Sigma^{-1}
(\mathbf x-\mathbf z)}.
\]

$\mathbf\Sigma$ là ma trận hiệp phương sai. Metric này tính đến tương quan và độ phân tán theo các hướng. Việc ước lượng ma trận hiệp phương sai phải chỉ dùng dữ liệu train; ma trận có thể không khả nghịch khi số chiều lớn hoặc đặc trưng phụ thuộc mạnh, khi đó cần regularization hoặc cách ước lượng khác.

## 5. Vì sao cần scale đặc trưng?

### 5.1. Đơn vị lớn có thể chi phối khoảng cách

Giả sử dữ liệu khách hàng có:

- Tuổi từ 18 đến 80.
- Thu nhập từ 5.000.000 đến 100.000.000 đồng.
- Số lần mua từ 0 đến 50.

Nếu tính Euclidean trực tiếp, chênh lệch thu nhập hàng triệu có thể lấn át tuổi và số lần mua. Mô hình khi đó gần như xếp láng giềng theo thu nhập, dù nghiệp vụ có thể cần cả ba biến.

**Scale không thay đổi thông tin gốc nhưng thay đổi hình học khoảng cách.** Vì KNN dựa trực tiếp vào hình học, scaling là một phần định nghĩa mô hình.

### 5.2. Standardization

Z-score đưa mỗi đặc trưng về trung bình 0 và độ lệch chuẩn 1:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}.
\]

$\mu_j$ và $\sigma_j$ phải được tính từ tập train. Sau đó dùng đúng tham số đó để transform validation, test và dữ liệu mới.

Standardization hữu ích khi các biến số có phân phối và thang đo khác nhau. Tuy nhiên, outlier có thể làm trung bình và độ lệch chuẩn bị kéo lệch.

### 5.3. Min-max scaling

Min-max đưa giá trị về khoảng thường dùng [0,1]:

\[
x'_j=\frac{x_j-\min_j}
{\max_j-\min_j}.
\]

Min và max cũng phải fit trên train. Nếu dữ liệu mới vượt miền train, giá trị sau transform có thể nhỏ hơn 0 hoặc lớn hơn 1; không tự động clip trừ khi đó là chính sách có chủ đích.

Min-max nhạy với outlier vì một giá trị cực lớn có thể nén phần lớn quan sát còn lại vào một khoảng hẹp.

### 5.4. Robust scaling

Robust scaling dùng median và IQR:

\[
x'_j=\frac{x_j-\operatorname{median}(X_j)}
{Q_{0.75}(X_j)-Q_{0.25}(X_j)}.
\]

Cách này ít nhạy với outlier hơn standardization trong một số phân phối. Nếu IQR bằng 0, cần xử lý cột hằng hoặc gần như hằng theo quy tắc phù hợp.

### 5.5. Scaling có phải lúc nào cũng bắt buộc?

Không phải mọi feature đều cần cùng cách scale. Các trường hợp cần cân nhắc:

- Biến nhị phân 0/1 có thể giữ nguyên nếu khoảng cách và trọng số đã được xác định phù hợp.
- Biến thứ bậc cần cân nhắc khoảng cách giữa các mức; mã 1, 2, 3 không mặc nhiên có khoảng cách bằng nhau.
- Biến định danh không được xem là số liên tục chỉ vì được lưu dưới dạng integer.
- Một số biến có ý nghĩa nghiệp vụ cần trọng số riêng; không nên chuẩn hóa máy móc làm mất cấu trúc mong muốn.

Việc scale, chọn metric và gán trọng số đặc trưng phải được quyết định trên train/validation, không dựa trên test cuối.

## 6. Biến phân loại và dữ liệu hỗn hợp

### 6.1. One-hot encoding

Với một biến danh mục không có thứ tự như màu sắc, có thể dùng one-hot encoding:

| Màu | Red | Blue | Green |
| --- | ---: | ---: | ---: |
| Red | 1 | 0 | 0 |
| Blue | 0 | 1 | 0 |
| Green | 0 | 0 | 1 |

Trong Euclidean, hai màu khác nhau có khoảng cách $\sqrt{2}$ và cùng màu có khoảng cách 0. Điều đó ngầm quy định mọi cặp màu khác nhau cách nhau như nhau; có thể phù hợp hoặc không tùy bài toán.

### 6.2. Không mã hóa danh mục tùy tiện thành số

Nếu gán Red=1, Blue=2, Green=3, Euclidean sẽ coi Red gần Blue hơn Green, dù thứ tự đó không có ý nghĩa. Với danh mục không thứ bậc, dùng one-hot hoặc metric phù hợp.

Với danh mục thứ bậc, chỉ mã hóa số nếu khoảng cách giữa các mức có ý nghĩa theo nghiệp vụ. Nếu các mức có thứ tự nhưng khoảng cách không bằng nhau, cần cách biểu diễn phù hợp hơn.

### 6.3. Khoảng cách Hamming

Với vector danh mục, Hamming đếm số vị trí khác nhau:

\[
d_H(\mathbf x,\mathbf z)
=\sum_{j=1}^{p}\mathbb 1(x_j\ne z_j).
\]

Có thể dùng cho dữ liệu rời rạc cùng kiểu. Với dữ liệu hỗn hợp gồm số và danh mục, cần metric kết hợp có trọng số, ví dụ Gower distance, hoặc thiết kế biến đổi rõ ràng cho từng nhóm đặc trưng.

### 6.4. Không để nhóm biến có nhiều cột chi phối

One-hot một biến có hàng trăm danh mục tạo ra nhiều cột. Khi dùng Euclidean, nhóm biến này có thể đóng góp lớn vào khoảng cách chỉ vì có nhiều chiều. Có thể cân nhắc:

- Gộp nhóm hiếm theo quy tắc được học từ train.
- Dùng metric phù hợp cho dữ liệu hỗn hợp.
- Đặt trọng số theo nhóm đặc trưng có căn cứ.
- Giảm chiều bằng phương pháp fit trên train nếu điều đó giữ được thông tin cần thiết.

Không loại bỏ nhóm danh mục chỉ để làm khoảng cách đẹp hơn mà không đánh giá tác động.

## 7. Chọn số láng giềng k

### 7.1. k nhỏ và k lớn

$k$ điều khiển mức độ cục bộ của dự đoán.

- **k nhỏ:** vùng ảnh hưởng hẹp, mô hình linh hoạt, dễ nhạy với nhiễu và outlier.
- **k lớn:** tổng hợp nhiều điểm, dự đoán mượt hơn nhưng có thể làm mất cấu trúc cục bộ và thiên về lớp phổ biến hoặc mức trung bình toàn cục.

Đây là đánh đổi bias-variance:

- $k$ quá nhỏ có thể có variance cao.
- $k$ quá lớn có thể có bias cao.

Không có một giá trị $k$ tối ưu cho mọi dataset.

### 7.2. Minh họa trực giác

Giả sử một điểm mới nằm gần ranh giới giữa hai lớp:

- Với $k=1$, nhãn của đúng một điểm gần nhất quyết định kết quả.
- Với $k=3$, hai trong ba láng giềng có thể tạo kết quả khác.
- Với $k=15$, nhiều điểm ở vùng xa hơn tham gia, có thể làm ranh giới mượt hơn nhưng bỏ qua cấu trúc cục bộ.

Trong phân loại nhị phân, chọn $k$ lẻ đôi khi giảm khả năng hòa phiếu, nhưng không giải quyết mọi tình huống. Với nhiều lớp, hòa phiếu vẫn có thể xảy ra.

### 7.3. Chọn k bằng validation

Một quy trình cơ bản:

1. Chia dữ liệu thành train và validation theo cấu trúc phù hợp.
2. Fit scaler và các bước tiền xử lý trên train.
3. Thử một dải $k$, metric, weights.
4. Đánh giá bằng metric phù hợp mục tiêu.
5. Chọn cấu hình tốt trên validation/cross-validation.
6. Đánh giá cuối cùng một lần trên test chưa dùng để điều chỉnh.

Với dữ liệu phân loại mất cân bằng, có thể ưu tiên macro F1, balanced accuracy hoặc recall lớp quan trọng thay vì chỉ accuracy. Với hồi quy, cân nhắc MAE, RMSE và sai số theo nhóm.

### 7.4. Số láng giềng phải phù hợp kích thước mẫu

Nếu $k$ gần bằng số quan sát train, dự đoán có thể gần với tổng hợp toàn bộ dataset và mất tính cục bộ. Nếu $k$ lớn hơn số mẫu train, một số API sẽ báo lỗi hoặc yêu cầu xử lý khác. Hãy kiểm tra $1\le k\le n_{train}$ trong từng fold.

## 8. KNN có trọng số và các biến thể

### 8.1. Uniform weights

Mọi láng giềng có trọng số bằng nhau:

\[
w_i=1.
\]

Đây là bỏ phiếu đa số cho phân loại và trung bình cho hồi quy.

### 8.2. Distance weights

Trọng số phụ thuộc khoảng cách, thường tăng khi khoảng cách giảm. Một cách phổ biến là nghịch đảo khoảng cách. Cách này làm các điểm gần ảnh hưởng nhiều hơn.

Nếu có nhiều điểm trùng đúng vị trí truy vấn, cần xử lý nhất quán để không chia cho 0 và không tạo kết quả bất ngờ. Một số thư viện có quy tắc riêng ưu tiên các điểm có khoảng cách 0.

### 8.3. Chọn trọng số theo validation

Có thể so sánh:

- Uniform: ổn định, dễ hiểu.
- Distance: nhấn mạnh láng giềng gần.
- Trọng số theo kernel: giảm trọng số theo hàm liên tục của khoảng cách.
- Trọng số đặc trưng: điều chỉnh đóng góp của từng chiều nếu có cơ sở.

Tăng độ phức tạp của weighting có thể cải thiện một số vùng nhưng cũng làm mô hình nhạy với dữ liệu. Cần chọn theo validation và ghi lại metric, exponent/kernel hoặc cách đặt trọng số.

## 9. Mất cân bằng lớp, hòa phiếu và điểm bất thường

### 9.1. Mất cân bằng lớp

Nếu lớp A chiếm 95% dữ liệu, láng giềng của phần lớn truy vấn có thể chủ yếu thuộc A. Bỏ phiếu đa số dễ thiên về lớp phổ biến.

Có thể cân nhắc:

- Đánh giá bằng macro F1, balanced accuracy và recall từng lớp.
- Tăng trọng số cho lớp có chi phí lỗi cao.
- Resampling chỉ trên tập train trong từng fold.
- Thu thập thêm dữ liệu cho lớp hiếm.
- Kiểm tra mật độ và chất lượng nhãn quanh vùng lớp hiếm.

Resampling không tự giải quyết vùng lớp chồng lấn và có thể tạo láng giềng giả nếu oversampling không phù hợp.

### 9.2. Hòa phiếu

Hòa phiếu có thể xuất hiện khi:

- $k$ chẵn trong phân loại nhị phân.
- Nhiều lớp có số phiếu bằng nhau trong bài toán đa lớp.
- Trọng số tổng của các lớp bằng nhau.

Các cách xử lý gồm chọn lớp theo score có trọng số, dùng quy tắc tie-break được xác định trước, hoặc chọn $k$/weighting khác trên validation. Không dùng nhãn test để phá hòa.

### 9.3. Outlier và điểm nhiễu

KNN nhạy với điểm dữ liệu sai vì một điểm bất thường có thể trở thành láng giềng rất gần của truy vấn. Cần kiểm tra:

- Đơn vị và lỗi nhập.
- Trùng lặp hoặc bản ghi gần trùng.
- Điểm có đặc trưng nằm ngoài miền hợp lệ.
- Nhãn sai hoặc không nhất quán.
- Điểm có khoảng cách rất nhỏ nhưng mục tiêu rất khác các láng giềng khác.

Không tự động xóa mọi điểm hiếm; có thể là nhóm thực tế quan trọng. Nên giữ cờ chất lượng và đánh giá độ nhạy trước khi quyết định.

## 10. Lời nguyền số chiều (curse of dimensionality)

### 10.1. Vì sao nhiều chiều làm KNN khó hơn?

Khi số chiều tăng, không gian trở nên thưa. Với cùng số mẫu, khoảng cách giữa các điểm thường trở nên ít phân biệt hơn: điểm gần nhất và điểm xa nhất có thể có khoảng cách tương đối gần nhau.

Khi đó, khái niệm «láng giềng gần» kém hữu ích vì những điểm được chọn có thể vẫn rất xa hoặc không thực sự tương tự theo ý nghĩa nghiệp vụ.

### 10.2. Hệ quả

- Cần nhiều dữ liệu hơn để phủ kín không gian đặc trưng.
- Nhiều feature nhiễu có thể làm loãng tín hiệu.
- Chi phí tính khoảng cách tăng theo số chiều.
- Khoảng cách Euclidean có thể mất khả năng phân biệt.
- KNN dễ bị ảnh hưởng bởi feature engineering và metric.

### 10.3. Cách giảm tác động

Có thể:

- Chọn đặc trưng dựa trên kiến thức miền và validation.
- Loại cột ID hoặc biến không mang thông tin dự đoán.
- Chuẩn hóa thang đo.
- Giảm chiều bằng PCA hoặc phương pháp khác, fit trên train.
- Dùng metric phù hợp với loại dữ liệu.
- Thu thập thêm quan sát hoặc dùng mô hình khác nếu không gian quá thưa.

PCA có thể làm giảm chiều nhưng cũng làm mất khả năng diễn giải theo đặc trưng gốc. Cần đặt nó trong pipeline để tránh fit trên validation/test.

## 11. Dữ liệu thiếu và quy tắc tiền xử lý

KNN cần tính khoảng cách giữa các vector có định nghĩa nhất quán. Nhiều triển khai không chấp nhận NaN trực tiếp trong KNN chuẩn.

Có thể xử lý:

- Impute số bằng median/mean fit trên train.
- Impute danh mục bằng mode hoặc nhãn thiếu riêng nếu có ý nghĩa.
- Thêm cờ missing để giữ tín hiệu việc thiếu dữ liệu.
- Loại đặc trưng hoặc quan sát chỉ khi có lý do và báo cáo ảnh hưởng.
- Dùng metric có hỗ trợ missing nếu được định nghĩa rõ, nhưng phải hiểu cách khoảng cách được tính khi một số chiều thiếu.

Không fit imputer trên toàn bộ dữ liệu trước khi chia tập. Việc đó làm lộ phân phối validation/test cho pipeline.

Với dữ liệu hỗn hợp, các bước impute, encode và scale nên được tổ chức trong ColumnTransformer/Pipeline. Thứ tự cần hợp lý: xử lý missing trước khi scale hoặc tính khoảng cách, và đảm bảo các bước được fit trên train.

## 12. Chi phí tính toán và cấu trúc tìm kiếm

### 12.1. Fit và predict

KNN thường có chi phí fit thấp vì chủ yếu lưu dữ liệu. Nhưng dự đoán có thể tốn kém vì phải tìm láng giềng trong tập train.

Nếu có $n$ điểm train và $p$ chiều, tìm kiếm brute-force cho một truy vấn thường cần tính khoảng cách tới khoảng $n$ điểm, chi phí cỡ $O(np)$. Với $m$ truy vấn, chi phí tăng theo số truy vấn.

Bộ nhớ lưu dữ liệu cũng có thể lớn, nhất là khi số mẫu và số chiều cao.

### 12.2. Brute force

Brute force tính khoảng cách từ truy vấn tới mọi điểm rồi chọn $k$ điểm nhỏ nhất. Cách này đơn giản và có thể hiệu quả với dataset nhỏ, số chiều cao hoặc khi dùng phép tính vector hóa/GPU.

### 12.3. KD-tree và Ball-tree

- **KD-tree:** phân hoạch không gian theo các chiều để loại bớt vùng không thể chứa láng giềng gần.
- **Ball-tree:** phân hoạch thành các vùng dạng quả cầu, có thể hữu ích với một số metric và phân phối.

Các cấu trúc này có thể tăng tốc truy vấn trong một số trường hợp thấp chiều. Khi số chiều tăng, khả năng cắt tỉa suy giảm và tìm kiếm có thể gần brute force.

### 12.4. Tìm kiếm xấp xỉ

Với tập rất lớn, approximate nearest neighbor (ANN) có thể tìm láng giềng gần trong thời gian thấp hơn bằng cách chấp nhận khả năng không tìm đúng chính xác tất cả láng giềng gần nhất.

Cần đánh giá trade-off giữa tốc độ, bộ nhớ và chất lượng dự đoán. Nếu hàng xóm xấp xỉ làm thay đổi nhãn ở vùng ranh giới, ảnh hưởng có thể lớn hơn ở những vùng khác.

## 13. Ví dụ Python: KNN phân loại và hồi quy

### 13.1. Phân loại trên Iris

Ví dụ dùng bộ dữ liệu Iris với ba lớp. Dữ liệu này thuận tiện để minh họa cách tạo pipeline; kết quả không đại diện cho mọi bài toán thực tế.

~~~python
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)

X, y = load_iris(return_X_y=True)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

knn_classifier = make_pipeline(
    StandardScaler(),
    KNeighborsClassifier(
        n_neighbors=5,
        weights="uniform",
        metric="minkowski",
        p=2,  # p=2: Euclidean
    ),
)

knn_classifier.fit(X_train, y_train)
y_pred = knn_classifier.predict(X_test)

print("Accuracy:", accuracy_score(y_test, y_pred))
print(confusion_matrix(y_test, y_pred))
print(classification_report(y_test, y_pred))
~~~

Pipeline đặt StandardScaler trước KNeighborsClassifier. Scaler chỉ học mean/std trên train và transform test bằng các tham số đó. Nếu scale toàn bộ X trước khi chia, thông tin test đã tham gia vào bước tiền xử lý.

### 13.2. So sánh k và weighting bằng validation

~~~python
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("knn", KNeighborsClassifier()),
])

param_grid = {
    "knn__n_neighbors": [3, 5, 7, 9, 13, 17],
    "knn__weights": ["uniform", "distance"],
    "knn__p": [1, 2],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    pipeline,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV macro F1:", search.best_score_)

best_model = search.best_estimator_
test_pred = best_model.predict(X_test)
print(classification_report(y_test, test_pred))
~~~

GridSearchCV fit lại pipeline trong từng fold, nên scaler được fit riêng trên phần train của fold đó. Test chỉ được dùng sau khi chọn cấu hình.

Trong ví dụ Iris, split ngẫu nhiên có phân tầng là lựa chọn minh họa vì dữ liệu không được tổ chức như chuỗi thời gian. Với dữ liệu nhóm hoặc thời gian, phải thay CV bằng chiến lược split tương ứng.

### 13.3. Xem láng giềng gần nhất

~~~python
from sklearn.neighbors import NearestNeighbors

# Dung scaler da fit tren train de bien doi truy van va du lieu.
scale = StandardScaler()
X_train_scaled = scale.fit_transform(X_train)
X_test_scaled = scale.transform(X_test)

neighbor_search = NearestNeighbors(
    n_neighbors=5,
    metric="euclidean",
    algorithm="auto",
)
neighbor_search.fit(X_train_scaled)

distances, indices = neighbor_search.kneighbors(
    X_test_scaled[:3]
)

print("Distances:")
print(distances)
print("Train row indices:")
print(indices)
print("Neighbor labels:")
print(y_train[indices])
~~~

Mỗi hàng trong distances và indices tương ứng với một truy vấn. indices là vị trí hàng trong tập train được truyền vào NearestNeighbors; không phải ID nghiệp vụ nếu chưa ánh xạ lại. Có thể xem nhãn của các láng giềng để giải thích vì sao KNN chọn một lớp.

### 13.4. Hồi quy KNN

~~~python
from sklearn.datasets import make_regression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

X_reg, y_reg = make_regression(
    n_samples=500,
    n_features=5,
    noise=15,
    random_state=42,
)

Xr_train, Xr_test, yr_train, yr_test = train_test_split(
    X_reg,
    y_reg,
    test_size=0.25,
    random_state=42,
)

knn_regressor = make_pipeline(
    StandardScaler(),
    KNeighborsRegressor(
        n_neighbors=7,
        weights="distance",
        metric="minkowski",
        p=2,
    ),
)

knn_regressor.fit(Xr_train, yr_train)
yr_pred = knn_regressor.predict(Xr_test)

print("MAE:", mean_absolute_error(yr_test, yr_pred))
print("RMSE:", mean_squared_error(yr_test, yr_pred) ** 0.5)
print("R2:", r2_score(yr_test, yr_pred))
~~~

Dữ liệu hồi quy được tạo tổng hợp để minh họa API. Không nên dùng kết quả của ví dụ làm bằng chứng KNN phù hợp với một bài toán kinh doanh khác.

## 14. Đánh giá và diễn giải mô hình KNN

### 14.1. Phân loại

Các chỉ số có thể dùng:

- Accuracy khi các lớp có tầm quan trọng và phân phối phù hợp.
- Precision, recall và F1 theo từng lớp.
- Macro F1 khi cần coi trọng lớp hiếm tương đương lớp phổ biến.
- Balanced accuracy khi muốn trung bình recall của các lớp.
- Confusion matrix để xem cặp lớp bị nhầm.
- Log loss hoặc calibration khi xác suất là đầu ra quan trọng.

Không chỉ báo accuracy nếu dữ liệu mất cân bằng. KNN có thể dự đoán tốt lớp phổ biến nhưng bỏ sót lớp hiếm.

### 14.2. Hồi quy

Có thể dùng:

- MAE: sai số tuyệt đối trung bình, cùng đơn vị với target.
- RMSE: phạt mạnh sai số lớn.
- $R^2$: so sánh với baseline trung bình theo định nghĩa metric.
- Sai số theo nhóm và theo vùng mật độ dữ liệu.

KNN hồi quy có thể hoạt động tốt trong vùng có nhiều dữ liệu gần, nhưng yếu ở vùng thưa hoặc ngoài miền train.

### 14.3. Kiểm tra khoảng cách và độ tin cậy

Một dự đoán có thể có đa số láng giềng cùng nhãn nhưng tất cả đều ở rất xa. Do đó, ngoài tỷ lệ phiếu, hãy xem:

- Khoảng cách tới láng giềng gần nhất.
- Khoảng cách trung bình trong nhóm $k$ láng giềng.
- Mật độ dữ liệu quanh truy vấn.
- Mức đồng thuận nhãn.
- Truy vấn có nằm ngoài miền đặc trưng train hay không.

Có thể đặt quy tắc từ chối hoặc chuyển người kiểm tra khi khoảng cách vượt ngưỡng đã chọn trên validation. Ngưỡng này phụ thuộc scale và metric, không dùng một con số chung cho mọi bài toán.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không scale biến số | Biến có đơn vị lớn chi phối khoảng cách | Đặt scaler trong pipeline fit trên train. |
| Chọn k bằng kết quả test | Đánh giá bị lạc quan | Chọn trên validation/CV, giữ test cuối. |
| Dùng ID như một biến số | Khoảng cách giữa mã không có ý nghĩa | Loại ID khỏi metric hoặc dùng đúng vai trò khóa. |
| Mã hóa danh mục không thứ bậc thành 1, 2, 3 | Tạo khoảng cách giả | One-hot hoặc metric cho categorical. |
| Dùng Euclidean cho mọi loại dữ liệu | Metric không phản ánh tương tự nghiệp vụ | Chọn metric theo kiểu và ý nghĩa feature. |
| Bỏ qua mất cân bằng lớp | Lớp phổ biến lấn át bỏ phiếu | Xem macro metrics, weights và dữ liệu lớp hiếm. |
| Chọn k quá nhỏ | Nhạy nhiễu và điểm sai | Thử k lớn hơn và distance weighting trên validation. |
| Chọn k quá lớn | Mất cấu trúc cục bộ | Chọn k theo CV và kiểm tra bias. |
| Bỏ qua curse of dimensionality | Láng giềng gần không còn thực sự gần | Feature selection, giảm chiều, metric phù hợp. |
| Impute/scale trước khi split | Leakage từ validation/test | Đặt tiền xử lý trong pipeline. |
| Dùng random split cho dữ liệu nhóm/thời gian | Điểm gần trùng rơi vào hai tập | Group/time split theo mục tiêu triển khai. |
| Tin dự đoán dù khoảng cách rất lớn | Ngoại suy trong vùng không có dữ liệu | Kiểm tra distance/coverage và có chính sách reject. |

## 16. Bài tập tự kiểm tra

### Bài 1. Nguyên lý KNN

Một điểm mới có năm láng giềng gần nhất với nhãn A, A, B, A, C.

**Câu hỏi:** Với bỏ phiếu đa số đồng trọng số, dự đoán là lớp nào?

**Tự đối chiếu:** A có ba phiếu, B và C mỗi lớp một phiếu. KNN dự đoán A.

### Bài 2. Tính Euclidean và Manhattan

Hai điểm là $(1,2)$ và $(4,6)$.

**Câu hỏi:** Tính khoảng cách Euclidean và Manhattan.

**Tự đối chiếu:**

\[
d_2=\sqrt{3^2+4^2}=5,\qquad
d_1=|3|+|4|=7.
\]

### Bài 3. Bỏ phiếu có trọng số

Ba láng giềng có nhãn A, B, B và khoảng cách lần lượt 0,2; 0,4; 1,5. Dùng trọng số $1/d$.

**Câu hỏi:** Lớp nào có tổng trọng số lớn hơn?

**Tự đối chiếu:** A có trọng số 5. B có $2,5+0,667\approx3,167$. Kết quả có trọng số là A, dù bỏ phiếu đa số đồng trọng số chọn B.

### Bài 4. KNN hồi quy

Ba láng giềng có target 8, 9, 10.

**Câu hỏi:** Dự đoán khi dùng trung bình đồng trọng số là bao nhiêu?

**Tự đối chiếu:** $(8+9+10)/3=9$.

### Bài 5. Tác động của scale

Một feature là tuổi từ 18 đến 80; feature khác là thu nhập từ 5 triệu đến 100 triệu.

**Câu hỏi:** Vì sao Euclidean trên dữ liệu gốc có thể bị chi phối bởi thu nhập?

**Tự đối chiếu:** Chênh lệch số học của thu nhập lớn hơn nhiều do đơn vị và thang đo, nên bình phương chênh lệch thu nhập đóng góp áp đảo vào khoảng cách. Cần scale hoặc đặt metric/trọng số có căn cứ.

### Bài 6. Chọn k

Một mô hình với $k=1$ đạt accuracy train rất cao nhưng validation thấp hơn nhiều.

**Câu hỏi:** Nguyên nhân có thể là gì và nên thử gì?

**Tự đối chiếu:** $k=1$ nhạy với nhiễu, điểm ngoại lệ và overfit cục bộ. Thử dải k lớn hơn, weights uniform/distance và chọn trên validation/CV.

### Bài 7. Mất cân bằng lớp

Tập train có 900 mẫu A và 100 mẫu B. Một điểm thuộc vùng lớp B nhưng phần lớn láng giềng của nó là A.

**Câu hỏi:** Vì sao KNN có thể bỏ sót B và cần đánh giá metric nào?

**Tự đối chiếu:** Mật độ mẫu A cao làm nhiều láng giềng gần thuộc A, nên bỏ phiếu đa số thiên về A. Xem recall B, macro F1, balanced accuracy và confusion matrix; cân nhắc class weighting hoặc dữ liệu bổ sung.

### Bài 8. Dữ liệu phân loại

Một cột màu có ba giá trị Red, Blue, Green. Nhóm mã hóa lần lượt 1, 2, 3 rồi dùng Euclidean.

**Câu hỏi:** Vấn đề nằm ở đâu?

**Tự đối chiếu:** Mã số tạo thứ tự và khoảng cách giả; Red gần Blue hơn Green theo mã nhưng không có cơ sở. Dùng one-hot hoặc metric danh mục.

### Bài 9. Curse of dimensionality

Một tập có 20 mẫu và 500 đặc trưng, phần lớn đặc trưng nhiễu.

**Câu hỏi:** Vì sao KNN có thể gặp khó khăn?

**Tự đối chiếu:** Không gian rất thưa, khoảng cách khó phân biệt và feature nhiễu làm loãng tín hiệu. Cân nhắc chọn đặc trưng, giảm chiều fit trên train, metric phù hợp hoặc mô hình khác.

### Bài 10. Leakage trong scaling

Nhóm tính mean/std trên toàn bộ dữ liệu rồi chia train/test và fit KNN.

**Câu hỏi:** Vì sao đây là leakage?

**Tự đối chiếu:** Thống kê scale đã sử dụng phân phối test. Phải chia trước và fit scaler trong pipeline trên train của từng fold.

### Bài 11. Khoảng cách rất lớn

Một truy vấn có năm láng giềng nhưng khoảng cách tới điểm gần nhất vẫn rất lớn so với phân phối khoảng cách trong validation.

**Câu hỏi:** Có nên tự động tin nhãn dự đoán?

**Tự đối chiếu:** Không. Mô hình vẫn phải chọn láng giềng nhưng chúng có thể không tương tự. Cần theo dõi khoảng cách, vùng dữ liệu train và cân nhắc từ chối/chuyển người xử lý theo ngưỡng được chọn trên validation.

## 17. Checklist trước khi sử dụng KNN

- [ ] Xác định rõ bài toán là phân loại hay hồi quy.
- [ ] Xác định đơn vị quan sát và loại bỏ ID khỏi khoảng cách nếu ID không mang ý nghĩa đo lường.
- [ ] Chọn metric phù hợp với biến số, danh mục, thứ bậc hoặc dữ liệu hỗn hợp.
- [ ] Kiểm tra scale và fit scaler chỉ trên train.
- [ ] Xử lý missing, outlier, trùng lặp và nhãn sai theo quy tắc có thể truy vết.
- [ ] Chọn k, weights, metric và tham số khoảng cách bằng validation/CV.
- [ ] Đảm bảo k không vượt số mẫu train trong từng fold.
- [ ] Với phân loại mất cân bằng, xem recall từng lớp, macro F1 và balanced accuracy.
- [ ] Với hồi quy, xem MAE, RMSE và sai số theo vùng/nhóm.
- [ ] Kiểm tra khoảng cách tới láng giềng gần nhất và mức đồng thuận.
- [ ] Cân nhắc curse of dimensionality và chi phí tìm kiếm khi số mẫu/chiều lớn.
- [ ] Chọn split theo nhóm/thời gian khi dữ liệu có phụ thuộc.
- [ ] Đặt pipeline tiền xử lý và mô hình chung để tránh leakage.
- [ ] Ghi lại metric, scale, k, weighting, phiên bản dữ liệu và ngưỡng reject nếu có.

## Ghi nhớ

KNN dự đoán dựa trên những quan sát gần nhất theo một metric khoảng cách. Trong **phân loại**, nhãn được chọn bằng bỏ phiếu đa số hoặc bỏ phiếu có trọng số; trong **hồi quy**, giá trị mục tiêu được tổng hợp bằng trung bình hoặc trung bình có trọng số.

Chất lượng KNN phụ thuộc mạnh vào định nghĩa khoảng cách, scale, số láng giềng $k$, weighting và cấu trúc dữ liệu. Khi dữ liệu nhiều chiều, mất cân bằng, có danh mục hoặc thiếu giá trị, cần thiết kế tiền xử lý và metric phù hợp. Hãy chọn cấu hình trên validation, đánh giá theo đúng cấu trúc nhóm/thời gian và kiểm tra khoảng cách của truy vấn với dữ liệu train trước khi dùng dự đoán trong thực tế.

