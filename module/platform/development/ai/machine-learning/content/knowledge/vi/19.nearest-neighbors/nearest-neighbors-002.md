# Lựa chọn khoảng cách Euclidean, Manhattan và cosine

## Mục tiêu học tập

Trong thuật toán k láng giềng gần nhất (k-nearest neighbors, KNN), mô hình dự đoán dựa trên những điểm dữ liệu gần một mẫu truy vấn. Nhưng “gần” được hiểu như thế nào? Hai khách hàng có thu nhập và tuổi gần nhau theo khoảng cách nào? Hai văn bản có nội dung tương tự dù độ dài khác nhau ra sao? Câu trả lời phụ thuộc vào **thước đo khoảng cách (distance metric)** và cách chuẩn bị đặc trưng.

Sau bài học, bạn có thể:

1. Giải thích vai trò của khoảng cách trong KNN phân loại và hồi quy.
2. Tính và diễn giải **Euclidean distance**, **Manhattan distance** và **cosine similarity/distance**.
3. Nhận biết khi nào ba thước đo tạo thứ tự láng giềng khác nhau và vì sao lựa chọn metric làm thay đổi dự đoán.
4. Hiểu ảnh hưởng của đơn vị đo, chuẩn hóa, mã hóa biến phân loại, giá trị ngoại lệ và số chiều.
5. Chọn metric ban đầu phù hợp với dữ liệu số liên tục, dữ liệu dạng lưới, văn bản thưa hoặc vector đặc trưng có độ lớn khác nhau.
6. Cài đặt và so sánh metric bằng scikit-learn trong pipeline tránh data leakage.
7. Đánh giá lựa chọn khoảng cách trên validation/cross-validation theo mục tiêu và phân phối dữ liệu triển khai.

Bài thuộc chương **Láng giềng gần nhất** trong module **AI_MACHINE_LEARNING**. KNN là phương pháp học dựa trên ví dụ: dữ liệu mới được so sánh với các mẫu đã biết, sau đó nhãn hoặc giá trị được suy ra từ láng giềng. Vì vậy, chất lượng metric và cách biểu diễn dữ liệu ảnh hưởng trực tiếp đến tập láng giềng mà thuật toán tìm được.

## 1. Khoảng cách quyết định láng giềng nào được chọn

Giả sử một hệ thống có các điểm khách hàng được biểu diễn bởi hai đặc trưng:

- x1: số lần mua hàng trong tháng.
- x2: số lần liên hệ bộ phận hỗ trợ trong tháng.

Một khách hàng mới có vector x = (x1, x2). KNN tính khoảng cách từ x tới từng khách hàng đã có nhãn, chọn k điểm gần nhất rồi:

- **Phân loại:** bỏ phiếu nhãn của các láng giềng, có thể bỏ phiếu đều hoặc có trọng số theo khoảng cách.
- **Hồi quy:** lấy trung bình hoặc trung bình có trọng số các giá trị mục tiêu của láng giềng.

Nếu đổi metric, thứ tự các láng giềng có thể thay đổi. Khi đó, dự đoán cũng có thể thay đổi dù dữ liệu và k không đổi.

### Ví dụ trực quan

Giả sử truy vấn q = (0, 0) và hai ứng viên:

- A = (5, 0)
- B = (3, 3)

Khoảng cách Euclidean:

\[
d_2(q,A)=\sqrt{5^2+0^2}=5,
\qquad
d_2(q,B)=\sqrt{3^2+3^2}=\sqrt{18}\approx4{,}24.
\]

Theo Euclidean, B gần q hơn A.

Khoảng cách Manhattan:

\[
d_1(q,A)=|5|+|0|=5,
\qquad
d_1(q,B)=|3|+|3|=6.
\]

Theo Manhattan, A gần q hơn B. Chỉ riêng việc đổi cách đo đã đảo thứ tự hai ứng viên.

Điều này không có nghĩa một metric luôn đúng. Nó cho thấy mỗi metric mã hóa một khái niệm gần gũi khác nhau; ta cần chọn khái niệm phù hợp với ý nghĩa của các đặc trưng và kiểm chứng bằng dữ liệu.

## 2. Euclidean distance — khoảng cách đường thẳng

**Euclidean distance** là độ dài đoạn thẳng nối hai điểm trong không gian đặc trưng. Với hai vector p và q có d thành phần:

\[
\boxed{
d_2(p,q)=\sqrt{\sum_{j=1}^{d}(p_j-q_j)^2}.
}
\]

Đây là khoảng cách L2. Trong không gian hai chiều, nó chính là định lý Pythagoras; trong nhiều chiều, ta cộng bình phương chênh lệch trên mọi đặc trưng rồi lấy căn bậc hai.

### 2.1. Ví dụ tính tay

Cho:

\[
p=(1,2),\qquad q=(4,6).
\]

Hiệu trên hai chiều lần lượt là 3 và 4:

\[
d_2(p,q)=\sqrt{(1-4)^2+(2-6)^2}
=\sqrt{9+16}=\boxed{5}.
\]

Euclidean đo độ lớn tổng hợp của sai khác theo đường thẳng. Một sai khác lớn ở một chiều bị bình phương trước khi cộng, nên có thể chi phối kết quả.

### 2.2. Khi nào Euclidean thường là lựa chọn hợp lý?

- Các đặc trưng là đại lượng số có ý nghĩa hình học và đã được đưa về thang đo phù hợp.
- Sai khác theo từng chiều có thể kết hợp theo dạng bình phương.
- Các điểm gần nhau theo khoảng cách đường thẳng cũng có ý nghĩa gần nhau trong miền ứng dụng.
- Dữ liệu có số chiều vừa phải và không bị nhiều đặc trưng nhiễu chi phối.

Euclidean thường là baseline tốt cho KNN trên dữ liệu số liên tục sau khi xử lý thang đo. Tuy nhiên, nó nhạy với đơn vị, ngoại lệ và đặc trưng không liên quan.

### 2.3. Hình học

Trong hai chiều, tập điểm cách một tâm một khoảng Euclidean cố định tạo thành đường tròn; trong d chiều là mặt cầu. KNN Euclidean tìm các điểm nằm gần tâm truy vấn theo bán kính này.

## 3. Manhattan distance — tổng độ lệch theo từng chiều

**Manhattan distance** (còn gọi là city-block distance hoặc L1 distance) cộng trị tuyệt đối của chênh lệch trên từng đặc trưng:

\[
\boxed{
d_1(p,q)=\sum_{j=1}^{d}|p_j-q_j|.
}
\]

Tên gọi Manhattan gợi đến việc di chuyển trên mạng đường phố dạng ô vuông: nếu chỉ được đi dọc theo các trục, tổng quãng đường ngang và dọc là khoảng cách cần đi.

### 3.1. Ví dụ tính tay

Với:

\[
p=(1,2),\qquad q=(4,6),
\]

ta có:

\[
d_1(p,q)=|1-4|+|2-6|=3+4=\boxed{7}.
\]

Trong ví dụ này Euclidean bằng 5 còn Manhattan bằng 7. Hai giá trị không cần bằng nhau; điều quan trọng là thứ tự tương đối giữa các ứng viên.

### 3.2. Khác biệt với Euclidean

Manhattan cộng độ lệch tuyệt đối, không bình phương chênh lệch. Vì thế, một sai khác rất lớn ở một chiều không bị bình phương làm tăng mạnh như L2. Điều này có thể hữu ích khi muốn tổng hợp độ lệch theo từng tọa độ hoặc dữ liệu có cấu trúc di chuyển theo trục.

Tuy nhiên, Manhattan **không tự động miễn nhiễm với ngoại lệ**. Một giá trị rất xa vẫn làm tăng khoảng cách tuyến tính; đặc trưng có đơn vị lớn vẫn có thể chi phối tổng. Cần xem phân phối, thang đo và mục tiêu trước khi chọn L1.

### 3.3. Ví dụ thứ tự láng giềng thay đổi

Với q = (0,0), A = (5,0), B = (3,3):

| Cặp điểm | Euclidean (L2) | Manhattan (L1) |
| --- | ---: | ---: |
| q đến A | 5 | 5 |
| q đến B | khoảng 4,24 | 6 |

Euclidean chọn B gần hơn, Manhattan chọn A gần hơn. Nếu A và B mang nhãn khác nhau, dự đoán KNN với k = 1 có thể đổi nhãn theo metric.

## 4. Minkowski distance — họ khoảng cách tổng quát

Euclidean và Manhattan là hai trường hợp của họ khoảng cách Minkowski:

\[
\boxed{
d_p(x,y)=
\left(\sum_{j=1}^{d}|x_j-y_j|^p\right)^{1/p},
\quad p\ge1.
}
\]

- p = 1: Manhattan distance.
- p = 2: Euclidean distance.
- p lớn hơn: sai khác lớn ở một chiều có ảnh hưởng tương đối mạnh hơn.

Trong scikit-learn, có thể dùng `metric="minkowski"` và đặt `p=1` hoặc `p=2`. Cần lưu ý p phải phù hợp điều kiện metric; các giá trị p nhỏ hơn 1 tạo dạng quasi-distance và không thỏa đầy đủ các tính chất của metric.

Minkowski giúp so sánh L1 và L2 trong cùng một API, nhưng không nên tìm p bằng cách tối ưu mù quáng trên một tập validation nhỏ. Hãy giới hạn cấu hình thử nghiệm và dùng cross-validation phù hợp.

## 5. Cosine similarity và cosine distance — so sánh hướng vector

Euclidean và Manhattan dựa trên chênh lệch tọa độ. **Cosine similarity** so sánh góc giữa hai vector, tập trung vào hướng hơn là độ lớn.

Với hai vector khác vector 0:

\[
\boxed{
\operatorname{cosine\_sim}(x,y)=
\frac{x^\top y}{\|x\|_2\|y\|_2}.
}
\]

Trong đó:

- xᵀy là tích vô hướng.
- ||x||₂ và ||y||₂ là độ dài Euclidean của từng vector.
- Giá trị nằm trong [-1,1] với vector tổng quát.

Cosine distance thường được định nghĩa:

\[
\boxed{
d_{\cos}(x,y)=1-\operatorname{cosine\_sim}(x,y).
}
\]

Với vector đặc trưng không âm như TF-IDF, cosine similarity thường nằm trong [0,1] và cosine distance trong [0,1]. Với vector có thành phần âm, miền giá trị có thể rộng hơn: similarity từ -1 đến 1 và distance từ 0 đến 2.

Trong thực hành, cụm “cosine distance” thường được dùng cho độ bất tương tự 1 − cosine similarity. Theo nghĩa toán học nghiêm ngặt, đại lượng này không phải metric trong mọi không gian vì không bảo đảm bất đẳng thức tam giác; nó vẫn là thước đo bất tương tự phổ biến và được hỗ trợ trong nhiều công cụ tìm kiếm láng giềng.

### 5.1. Ví dụ: cùng hướng nhưng khác độ lớn

Cho:

\[
x=(1,2),\qquad y=(2,4).
\]

Hai vector cùng hướng, vì y = 2x. Cosine similarity:

\[
\operatorname{cosine\_sim}(x,y)
=\frac{1\cdot2+2\cdot4}
{\sqrt{1^2+2^2}\sqrt{2^2+4^2}}
=\frac{10}{\sqrt5\sqrt{20}}=1.
\]

Do đó cosine distance bằng 0. Nhưng:

\[
d_2(x,y)=\sqrt{1^2+2^2}=\sqrt5,
\qquad
d_1(x,y)=|1|+|2|=3.
\]

Cosine coi hai vector giống nhau về hướng dù độ lớn khác nhau; Euclidean và Manhattan vẫn đo độ chênh về độ lớn.

### 5.2. Khi nào cosine thường phù hợp?

- Văn bản được biểu diễn bằng BoW hoặc TF-IDF.
- Vector có số chiều lớn và thưa.
- Độ dài tài liệu khác nhau, nhưng ta quan tâm tỷ lệ/phân bố token tương đối hơn tổng số token.
- Hướng vector phản ánh mẫu đặc trưng, còn độ lớn ít có ý nghĩa.
- Hệ thống truy hồi tài liệu, tìm kiếm câu hoặc gợi ý nội dung dựa trên vector.

Cosine có thể không phù hợp nếu độ lớn vector mang thông tin quan trọng. Ví dụ, số lượng giao dịch tuyệt đối có thể có ý nghĩa trong bài toán phát hiện khách hàng hoạt động nhiều hay ít; chuẩn hóa theo hướng có thể làm mất tín hiệu đó.

### 5.3. Vector 0 và trường hợp đặc biệt

Cosine similarity không xác định nếu một trong hai vector có độ dài bằng 0, vì mẫu số bằng 0. Trong xử lý văn bản, điều này có thể xảy ra khi tài liệu chỉ chứa token bị loại hoặc toàn bộ token đều không có trong vocabulary đã fit.

Cần phát hiện tài liệu vector 0 và quy định cách xử lý: xem như tài liệu rỗng/không có thông tin, dùng quy tắc fallback hoặc chuyển sang quy trình khác. Không nên diễn giải cosine giữa hai vector 0 như một giá trị similarity có ý nghĩa.

## 6. So sánh ba cách đo

| Tiêu chí | Euclidean (L2) | Manhattan (L1) | Cosine |
| --- | --- | --- | --- |
| Cách nhìn | Độ dài đoạn thẳng | Tổng độ lệch theo trục | Góc/hướng vector |
| Độ lớn vector | Có ảnh hưởng | Có ảnh hưởng | Được chuẩn hóa khỏi phép đo |
| Nhạy với đơn vị | Có | Có | Ít phụ thuộc scale đồng nhất của từng vector |
| Chênh lệch lớn ở một chiều | Bị bình phương | Cộng tuyến tính trị tuyệt đối | Phụ thuộc góc sau chuẩn hóa |
| Dữ liệu thường thử đầu tiên | Số liên tục đã scale | Dữ liệu tọa độ/trục, số liên tục | Văn bản BoW/TF-IDF, vector thưa |
| Điểm cần cẩn trọng | Scale, ngoại lệ, số chiều | Scale, ngoại lệ, số chiều | Vector 0, mất thông tin độ lớn |

Không có metric nào luôn tốt hơn. Metric tốt là metric tạo ra khái niệm “láng giềng” phù hợp với nhiệm vụ và đem lại kết quả ổn định trên dữ liệu chưa thấy.

### 6.1. Quan hệ giữa cosine và Euclidean trên vector đã chuẩn hóa

Nếu x và y đã được chuẩn hóa L2 để có ||x||₂ = ||y||₂ = 1, ta có:

\[
\begin{aligned}
\|x-y\|_2^2
&=(x-y)^\top(x-y)\\
&=\|x\|_2^2+\|y\|_2^2-2x^\top y\\
&=2(1-\operatorname{cosine\_sim}(x,y)).
\end{aligned}
\]

Vì vậy:

\[
\boxed{d_2(x,y)=\sqrt{2d_{\cos}(x,y)}.}
\]

Trên các vector đã chuẩn hóa L2, Euclidean và cosine distance tạo cùng thứ tự xếp hạng láng giềng vì căn bậc hai là hàm tăng đơn điệu. Nhưng giá trị khoảng cách và cách diễn giải vẫn khác nhau. Quan hệ này không còn đúng nếu vector chưa chuẩn hóa hoặc có cách tiền xử lý khác.

## 7. Chuẩn hóa đặc trưng trước khi tính khoảng cách

Khoảng cách Euclidean và Manhattan cộng chênh lệch theo từng cột. Nếu các cột có đơn vị hoặc phạm vi rất khác nhau, cột có giá trị lớn có thể lấn át cột còn lại.

Ví dụ một hồ sơ khách hàng có:

- Tuổi: khoảng 18–80.
- Thu nhập: khoảng 5.000.000–100.000.000 đồng.

Nếu dùng khoảng cách trực tiếp, chênh lệch thu nhập có thể lớn hơn chênh lệch tuổi hàng triệu lần về trị số, khiến khoảng cách gần như chỉ phản ánh thu nhập. Điều đó có thể không phải mục tiêu mong muốn.

### 7.1. Standardization

Chuẩn hóa z-score:

\[
\boxed{z=\frac{x-\mu}{\sigma}}
\]

trong đó μ và σ là trung bình và độ lệch chuẩn của đặc trưng tính trên dữ liệu fit. Sau chuẩn hóa, mỗi biến thường có trung bình gần 0 và độ lệch chuẩn gần 1 trên tập fit.

Ưu điểm: đưa các biến số liên tục về thang đo so sánh được. Hạn chế: nhạy với ngoại lệ vì mean và standard deviation cũng nhạy với ngoại lệ.

### 7.2. Min-max scaling

Đưa giá trị về một khoảng, thường là [0,1]:

\[
\boxed{x'=\frac{x-x_{\min}}{x_{\max}-x_{\min}}.}
\]

Phù hợp khi miền giá trị có giới hạn hợp lý và muốn kiểm soát phạm vi. Nhưng min/max của tập fit có thể bị ngoại lệ kéo giãn; dữ liệu mới nằm ngoài miền train có thể tạo giá trị ngoài [0,1].

### 7.3. Robust scaling

Có thể dùng median và IQR để giảm ảnh hưởng của ngoại lệ:

\[
x'=\frac{x-\operatorname{median}(X)}{\operatorname{IQR}(X)}.
\]

Robust scaling không loại bỏ ảnh hưởng của mọi ngoại lệ, nhưng thường ổn định hơn z-score khi phân phối lệch hoặc có một số giá trị cực đoan.

### 7.4. Chọn cách scale

| Tình huống | Cách có thể thử | Lưu ý |
| --- | --- | --- |
| Biến liên tục có phân phối tương đối ổn định | StandardScaler | Fit trên train, kiểm tra ngoại lệ |
| Biến có miền hợp lệ rõ và ít ngoại lệ | MinMaxScaler | Giá trị mới có thể vượt khoảng train |
| Phân phối lệch, có ngoại lệ | RobustScaler | IQR bằng 0 cần xử lý |
| Vector TF-IDF | Chuẩn hóa L2 của vectorizer | Thường kết hợp cosine; không chuẩn hóa lại tùy tiện |
| Biến nhị phân one-hot | Thường giữ 0/1 | Scale có thể làm nhóm hiếm có trọng số rất lớn |

Không phải mọi cột đều nên chuẩn hóa theo cùng một cách. Có thể dùng ColumnTransformer để scale biến số liên tục, mã hóa biến phân loại và giữ các cột nhị phân phù hợp.

### 7.5. Fit scaler chỉ trên train

Các tham số μ, σ, min, max hoặc median/IQR phải được học từ train. Nếu tính chúng trên cả train và test, phân phối test đã tham gia vào quá trình tiền xử lý. Hãy đặt scaler trong Pipeline để cross-validation fit riêng trong mỗi fold train.

## 8. Biến phân loại, dữ liệu hỗn hợp và giá trị thiếu

Euclidean và Manhattan được định nghĩa tự nhiên cho vector số. Nếu dữ liệu có biến phân loại:

- Không nên mã hóa danh mục không có thứ tự bằng các số tùy ý rồi tính Euclidean. Ví dụ gán Hà Nội = 1, Đà Nẵng = 2, TP.HCM = 3 tạo ra khoảng cách giả tạo giữa các thành phố.
- One-hot encoding có thể biểu diễn danh mục thành vector nhị phân, nhưng khoảng cách khi đó phản ánh số vị trí khác nhau và cần cân nhắc trọng số của nhóm biến.
- Với dữ liệu hỗn hợp số và phân loại, có thể xem xét thước đo như Gower hoặc thiết kế khoảng cách theo miền, miễn là cách kết hợp được giải thích và kiểm chứng.
- Biến thứ bậc có thể mã hóa theo thứ tự nếu khoảng cách giữa các mức có ý nghĩa; không phải mọi biến phân loại đều là ordinal.

KNN không xử lý trực tiếp NaN trong phép đo khoảng cách thông thường. Cần impute hoặc dùng một metric có quy tắc missing được xác định rõ. Imputer cũng phải fit trên train và được đặt trong pipeline.

Với dữ liệu nhiều nhóm đặc trưng, cần xem liệu một nhóm có nhiều cột hơn nên chi phối khoảng cách chỉ vì có nhiều chiều. Có thể chuẩn hóa hoặc gán trọng số theo nhóm dựa trên mục tiêu, sau đó đánh giá bằng validation.

## 9. Lựa chọn metric theo loại dữ liệu

### 9.1. Bảng dữ liệu số liên tục

Bắt đầu với Euclidean sau khi scale. So sánh Manhattan nếu sai khác theo từng chiều nên cộng tuyến tính hoặc dữ liệu có cấu trúc tọa độ/trục. Nếu có ngoại lệ, kiểm tra RobustScaler và phân tích độ nhạy.

### 9.2. Văn bản và vector thưa

Với BoW/TF-IDF, cosine thường là lựa chọn baseline tốt vì nó so sánh hướng vector và ít bị chi phối bởi độ dài tài liệu. Euclidean trên vector TF-IDF đã chuẩn hóa L2 tạo cùng thứ tự láng giềng với cosine, nhưng cosine thường diễn giải trực tiếp hơn trong bài toán tương đồng văn bản.

Nếu độ dài văn bản hoặc tổng số từ có ý nghĩa, cần cân nhắc giữ thông tin độ lớn riêng, thay vì mặc định bỏ qua nó bằng cosine.

### 9.3. Dữ liệu nhị phân hoặc tập hợp

Nếu mỗi vector mô tả sự hiện diện của một tập thuộc tính, câu hỏi có thể là mức chồng lấp giữa các tập. Jaccard distance đôi khi phù hợp hơn L1/L2 vì tập trung vào phần giao và hợp, đặc biệt khi số 0 chung không mang nhiều ý nghĩa. Chọn metric theo ý nghĩa “giống nhau” trong miền, không chỉ theo kiểu dữ liệu.

### 9.4. Dữ liệu nhiều chiều

Khi số chiều tăng, khoảng cách giữa điểm gần nhất và xa nhất có thể trở nên ít khác biệt tương đối. Đây là một biểu hiện của **curse of dimensionality**. Nhiều đặc trưng nhiễu cũng có thể làm các điểm trông xa nhau dù chúng gần nhau trên các chiều hữu ích.

Các biện pháp có thể thử:

- Chọn đặc trưng dựa trên kiến thức miền hoặc quy trình validation.
- Loại đặc trưng hằng, gần hằng và đặc trưng nhiễu.
- Giảm chiều bằng phương pháp phù hợp và fit bên trong train.
- Kiểm tra metric trên các tập con đặc trưng.
- So sánh KNN với mô hình khác nếu dữ liệu quá nhiều chiều hoặc quá thưa.

Cosine thường hữu ích cho vector văn bản nhiều chiều và thưa, nhưng không phải giải pháp tự động cho mọi vấn đề số chiều cao.

## 10. Chọn metric bằng thực nghiệm trong scikit-learn

Lựa chọn khoảng cách nên được đánh giá cùng k, cách bỏ phiếu và tiền xử lý. Không nên so sánh Euclidean trên dữ liệu đã scale với Manhattan trên dữ liệu chưa scale rồi kết luận metric nào tốt hơn; thiết kế cần công bằng.

### 10.1. So sánh Euclidean và Manhattan cho dữ liệu số

Ví dụ dưới đây dùng Pipeline với StandardScaler và KNeighborsClassifier. Giả sử X, y là dữ liệu số đã xác định đúng cột:

```python
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report


X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y,
)

pipeline = Pipeline(steps=[
    ("scale", StandardScaler()),
    ("knn", KNeighborsClassifier()),
])

param_grid = {
    "knn__n_neighbors": [3, 5, 7, 11],
    "knn__weights": ["uniform", "distance"],
    "knn__metric": ["minkowski"],
    "knn__p": [1, 2],  # p=1: Manhattan; p=2: Euclidean
}

search = GridSearchCV(
    pipeline,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=5,
    n_jobs=-1,
)
search.fit(X_train, y_train)

print("Best params:", search.best_params_)
print("CV macro-F1:", search.best_score_)

predictions = search.predict(X_test)
print(classification_report(y_test, predictions))
```

Pipeline đảm bảo StandardScaler được fit riêng trong từng fold. Test chỉ được dùng ở bước đánh giá cuối sau khi đã chọn cấu hình bằng train/CV.

Nếu dữ liệu có nhiều dòng của cùng khách hàng, bệnh nhân hoặc thiết bị, nên cân nhắc GroupKFold/StratifiedGroupKFold để các bản ghi của cùng thực thể không lọt vào cả train và validation. Nếu mục tiêu dự báo tương lai, dùng chia theo thời gian thay cho chia ngẫu nhiên.

### 10.2. Dùng cosine với văn bản TF-IDF

Ví dụ cho phân loại văn bản:

```python
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import classification_report
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline


X_train_text, X_test_text, y_train, y_test = train_test_split(
    texts,
    labels,
    test_size=0.2,
    random_state=42,
    stratify=labels,
)

text_knn = Pipeline(steps=[
    ("tfidf", TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=2,
    )),
    ("knn", KNeighborsClassifier(
        metric="cosine",
        algorithm="brute",
    )),
])

search = GridSearchCV(
    text_knn,
    param_grid={
        "knn__n_neighbors": [3, 5, 7],
        "knn__weights": ["uniform", "distance"],
    },
    scoring="f1_macro",
    cv=5,
    n_jobs=-1,
)
search.fit(X_train_text, y_train)

print("Best params:", search.best_params_)
predictions = search.predict(X_test_text)
print(classification_report(y_test, predictions))
```

TfidfVectorizer tạo sparse matrix và chuẩn hóa L2 mặc định. KNN với cosine thường chạy brute-force trên biểu diễn thưa; cách này có thể tốn thời gian khi corpus rất lớn. Cần đo chi phí truy vấn và cân nhắc hệ thống tìm kiếm vector chuyên dụng hoặc mô hình phân loại tuyến tính khi quy mô tăng.

### 10.3. So sánh metric cho cùng một thiết kế

Khi báo cáo, ghi rõ:

- Cách xử lý missing và mã hóa biến.
- Scaler và vị trí fit scaler.
- Metric và tham số (ví dụ Minkowski p=1 hoặc p=2).
- k, weights và quy tắc xử lý hòa phiếu.
- Cách chia train/validation/test và random seed hoặc mốc thời gian.
- Metric đánh giá, thời gian fit và thời gian truy vấn.

Đối với hồi quy KNN, dùng metric hồi quy như MAE/RMSE/R² và kiểm tra sai số theo vùng mục tiêu. Đối với phân loại, báo precision, recall, F1, confusion matrix; với lớp hiếm, cân nhắc macro-F1 hoặc PR-AUC thay vì chỉ accuracy.

## 11. Các yếu tố khác ảnh hưởng đến chất lượng láng giềng

### 11.1. Chọn k và cách gán trọng số

Metric quyết định điểm nào gần; k quyết định bao nhiêu điểm được dùng. k nhỏ nhạy với nhiễu và một vài điểm bất thường; k lớn làm vùng lân cận rộng hơn và có thể làm mờ ranh giới lớp.

`weights="uniform"` cho mỗi láng giềng trọng số như nhau. `weights="distance"` cho điểm gần đóng góp nhiều hơn; cách tính trọng số cụ thể do thư viện triển khai. Khi nhiều điểm trùng vị trí hoặc khoảng cách bằng 0, cần hiểu quy tắc xử lý của công cụ.

Không chọn metric tách rời k và weights. Hãy đánh giá tổ hợp trên validation/CV.

### 11.2. Mất cân bằng lớp

Nếu lớp đa số có nhiều điểm trong mọi vùng, bỏ phiếu KNN có thể nghiêng về lớp đó. Có thể thử trọng số khoảng cách, điều chỉnh k, cân nhắc chiến lược sampling chỉ trong train và chọn metric đánh giá phản ánh chi phí sai. Cần kiểm tra precision/recall của lớp quan trọng.

### 11.3. Ngoại lệ và vùng dữ liệu thưa

Một điểm truy vấn nằm rất xa toàn bộ dữ liệu train vẫn sẽ có k láng giềng gần nhất, nhưng “gần nhất” không có nghĩa là thực sự tương tự. Hãy xem khoảng cách đến láng giềng thứ k, phát hiện truy vấn ngoài phân phối và đặt quy tắc từ chối/fallback nếu cần.

Nếu dữ liệu có các cụm với mật độ khác nhau, một khoảng cách cố định có thể không biểu diễn tốt mức tương tự ở mọi vùng. Cần đánh giá theo phân khúc và xem xét mô hình khác hoặc phương pháp metric learning nếu có dữ liệu/điều kiện phù hợp.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng Euclidean trực tiếp trên các cột khác đơn vị | Cột có trị số lớn chi phối khoảng cách | Scale các biến số trong Pipeline |
| Nghĩ Manhattan không bị ảnh hưởng bởi ngoại lệ | Chênh lệch lớn vẫn làm tăng L1 | Kiểm tra ngoại lệ và dùng scaling phù hợp |
| Dùng cosine khi độ lớn mang ý nghĩa | Mất tín hiệu về độ lớn vector | Giữ độ lớn như đặc trưng riêng hoặc dùng metric khác |
| Tính cosine với vector 0 | Similarity không xác định | Phát hiện và xử lý vector rỗng |
| Mã hóa danh mục bằng số tùy ý rồi tính L2 | Tạo thứ tự/khoảng cách giả | One-hot hoặc metric cho dữ liệu hỗn hợp |
| Scale trước khi chia train/test | Leakage từ thống kê test | Đặt scaler trong Pipeline |
| Chọn metric theo accuracy duy nhất | Bỏ sót lớp hiếm và chi phí sai | Dùng metric phù hợp, báo theo lớp |
| Chọn k trên test | Overfit vào tập đánh giá | Chọn bằng CV trên train, giữ test cuối |
| Bỏ qua đặc trưng nhiễu | Khoảng cách bị pha loãng trong nhiều chiều | Chọn đặc trưng/giảm chiều trong train |
| Dùng cosine vì dữ liệu là văn bản mà không kiểm tra vector rỗng | Tài liệu rỗng không có hướng | Xử lý tài liệu không có token sau vectorization |
| Dùng brute-force cho corpus rất lớn mà không đo thời gian | Truy vấn chậm và khó mở rộng | Đo latency, giảm chiều hoặc dùng hệ thống truy hồi phù hợp |

## 13. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính Euclidean và Manhattan

Cho hai điểm:

\[
A=(2,1),\qquad B=(5,5).
\]

1. Tính Euclidean distance.
2. Tính Manhattan distance.
3. Giải thích vì sao hai kết quả khác nhau.

### Bài 2 — Metric làm đổi láng giềng

Cho truy vấn q = (0,0), hai điểm A = (5,0) và B = (3,3).

1. Tính Euclidean và Manhattan từ q đến từng điểm.
2. Metric nào chọn A là láng giềng gần hơn?
3. Nếu A và B mang nhãn khác nhau, KNN với k=1 có thể thay đổi dự đoán thế nào?

### Bài 3 — Cosine similarity

Cho x = (1,2), y = (2,4), z = (-1,-2).

1. Tính cosine similarity của x với y.
2. Tính cosine similarity của x với z.
3. Vì sao Euclidean của x và y khác 0 trong khi cosine distance bằng 0?
4. Nêu một bài toán mà việc bỏ qua độ lớn vector là hợp lý.

### Bài 4 — Chọn metric theo dữ liệu

Chọn metric ban đầu và giải thích cho từng tình huống:

1. Phân loại khách hàng từ tuổi, thu nhập và số giao dịch; các biến có đơn vị khác nhau.
2. Tìm văn bản gần giống từ TF-IDF, độ dài tài liệu khác nhau.
3. Dữ liệu mô tả vị trí trên lưới đường phố, chi phí di chuyển theo trục ngang/dọc.
4. Vector có độ lớn tổng thể mang thông tin quan trọng.

### Bài 5 — Chuẩn hóa và leakage

Một nhóm tính mean và standard deviation trên toàn bộ dữ liệu, sau đó chia train/test rồi chạy KNN Euclidean.

1. Vấn đề là gì?
2. Nêu quy trình đúng.
3. Nếu dùng Manhattan thay Euclidean, có cần xử lý chênh lệch đơn vị không?

### Bài 6 — Thiết kế thí nghiệm

Bạn xây dựng hệ thống phân loại phản hồi khách hàng tiếng Việt bằng KNN. Dữ liệu có TF-IDF, một số tài liệu rất ngắn và một số tài liệu rỗng sau tiền xử lý.

Hãy đề xuất:

1. Metric nên thử đầu tiên và lý do.
2. Cách xử lý vector rỗng.
3. Hai giá trị/khoảng k và hai cấu hình weights để so sánh.
4. Cách chia dữ liệu và metric đánh giá nếu nhãn mất cân bằng.
5. Một hạn chế vận hành cần đo khi corpus tăng lớn.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Hiệu tọa độ là 3 và 4. Euclidean = √(3²+4²) = **5**. Manhattan = |3|+|4| = **7**. L2 bình phương từng độ lệch rồi lấy căn; L1 cộng trị tuyệt đối.

**Bài 2.** q đến A: L2=5, L1=5. q đến B: L2=√18≈4,24, L1=6. Euclidean chọn B; Manhattan chọn A. Với k=1, dự đoán lấy nhãn của điểm gần nhất nên có thể đổi theo metric.

**Bài 3.** x và y cùng hướng nên cosine similarity = 1. z ngược hướng với x nên similarity = −1. Euclidean x–y = √5, còn cosine distance = 0 vì phép đo cosine bỏ qua độ lớn. Tìm văn bản tương tự theo chủ đề dù độ dài khác nhau là ví dụ phù hợp.

**Bài 4.** (1) Thử Euclidean và Manhattan sau khi scale các biến số; so sánh bằng CV. (2) Cosine trên TF-IDF là baseline hợp lý, xử lý vector 0. (3) Manhattan phản ánh tổng quãng đường theo trục. (4) Không nên bỏ qua độ lớn; thử Euclidean sau scaling phù hợp hoặc giữ độ lớn như đặc trưng bổ sung.

**Bài 5.** Mean/standard deviation đã dùng phân phối test nên có leakage. Chia dữ liệu trước; đặt StandardScaler và KNN trong Pipeline; fit/CV chỉ trên train, test dùng một lần cuối. Manhattan vẫn chịu ảnh hưởng của đơn vị vì nó cộng độ lệch trên từng cột, nên cũng cần scale khi đơn vị khác nhau.

**Bài 6.** (1) Cosine trên TF-IDF vì hướng vector phản ánh thành phần từ tương đối. (2) Phát hiện vector rỗng và xử lý bằng nhãn “không đủ nội dung”, fallback hoặc quy tắc riêng; không tính cosine như thể có hướng. (3) Thử k như 3, 5 hoặc 5, 9; so sánh uniform và distance. (4) Chia theo khách hàng/hội thoại hoặc thời gian nếu phù hợp; báo macro-F1, precision/recall theo lớp, confusion matrix và PR-AUC cho lớp hiếm. (5) Đo latency và bộ nhớ của brute-force; cân nhắc phương pháp truy hồi khác khi corpus lớn.

</details>

## Tổng kết

- **Euclidean (L2)** đo độ dài đoạn thẳng và thường là baseline cho dữ liệu số liên tục đã scale.
- **Manhattan (L1)** cộng độ lệch tuyệt đối theo từng chiều; có thể phù hợp với cấu trúc theo trục nhưng vẫn chịu ảnh hưởng của đơn vị và ngoại lệ.
- **Cosine** so sánh hướng vector, thường hữu ích với BoW/TF-IDF và dữ liệu thưa khi độ lớn tài liệu không phải tín hiệu chính. Vector 0 cần được xử lý riêng.
- Euclidean và Manhattan phụ thuộc thang đo; hãy scale trong Pipeline và fit tham số chỉ trên train/fold train. Mã hóa biến phân loại cũng phải phản ánh đúng ý nghĩa danh mục.
- Metric cần được chọn cùng k, weights và cách tiền xử lý; đánh giá bằng cross-validation và test độc lập, dùng chỉ số phù hợp với mục tiêu và lớp hiếm.
- Trong không gian nhiều chiều, đặc trưng nhiễu có thể làm khái niệm láng giềng kém hữu ích; chọn đặc trưng, giảm chiều và đo chi phí truy vấn khi triển khai.

Khoảng cách tốt không chỉ là công thức tính nhanh mà là cách đo sự tương tự đúng với bài toán. Hãy hiểu dữ liệu đang biểu diễn điều gì, chọn một vài metric có cơ sở, rồi kiểm chứng bằng dự đoán ngoài mẫu và chi phí vận hành thực tế.
