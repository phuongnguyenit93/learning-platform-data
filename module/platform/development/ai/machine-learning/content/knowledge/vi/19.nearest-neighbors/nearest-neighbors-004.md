# Lựa chọn số láng giềng và trọng số theo khoảng cách

Khi dùng K-nearest neighbors (KNN), mô hình dự đoán cho một điểm mới dựa trên các quan sát gần nó nhất trong dữ liệu huấn luyện. Nhưng “gần nhất” bao nhiêu điểm là đủ? Nên cho mọi láng giềng có quyền biểu quyết như nhau, hay điểm gần hơn cần có ảnh hưởng lớn hơn? Hai quyết định này có thể làm thay đổi đáng kể kết quả.

**Số láng giềng \(k\)** điều khiển phạm vi dữ liệu được dùng để dự đoán. **Trọng số theo khoảng cách** điều khiển mức ảnh hưởng của từng láng giềng bên trong phạm vi đó. Chọn \(k\) quá nhỏ có thể khiến dự đoán nhạy với nhiễu; chọn quá lớn có thể làm mờ cấu trúc cục bộ. Dùng trọng số khoảng cách có thể ưu tiên các điểm rất gần, nhưng cũng nhạy với sai số tọa độ, thang đo và cách định nghĩa khoảng cách.

Bài học thuộc chương **Láng giềng gần nhất** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trong bài này, ta xem \(k\), metric khoảng cách và trọng số là các lựa chọn mô hình cần đánh giá cùng nhau trên dữ liệu chưa dùng để huấn luyện.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của \(k\) trong KNN phân loại và hồi quy.
2. Phân tích đánh đổi bias–variance khi tăng hoặc giảm số láng giềng.
3. Phân biệt bỏ phiếu đều và bỏ phiếu có trọng số theo khoảng cách.
4. Tính dự đoán phân loại và hồi quy từ khoảng cách và trọng số.
5. Chọn metric khoảng cách phù hợp với kiểu dữ liệu và chuẩn hóa đặc trưng.
6. Xử lý trường hợp khoảng cách bằng 0, dữ liệu trùng và mất cân bằng lớp.
7. Dùng cross-validation để chọn đồng thời \(k\), metric và kiểu trọng số.
8. Đặt tiền xử lý trong pipeline để tránh data leakage.
9. Đánh giá giới hạn của KNN trong không gian nhiều chiều, dữ liệu lớn và dữ liệu có cấu trúc thời gian/nhóm.

## 2. KNN hoạt động như thế nào?

KNN là phương pháp học dựa trên ví dụ (instance-based learning). Khi cần dự đoán cho một điểm truy vấn \(x\), thuật toán:

1. Tính khoảng cách từ \(x\) tới các quan sát trong tập huấn luyện.
2. Sắp xếp các quan sát theo khoảng cách tăng dần.
3. Lấy \(k\) quan sát gần nhất.
4. Kết hợp nhãn hoặc giá trị mục tiêu của chúng để tạo dự đoán.

KNN thường không xây dựng một công thức tham số toàn cục như hồi quy tuyến tính. Dữ liệu huấn luyện được giữ lại để phục vụ truy vấn, vì vậy thời gian và bộ nhớ dự đoán phụ thuộc vào số lượng quan sát và cách tìm láng giềng.

### 2.1. KNN phân loại

Với tập láng giềng \(\mathcal N_k(x)\), bỏ phiếu đều chọn lớp có số phiếu lớn nhất:

\[
\hat y(x)=
\operatorname{mode}\{y_i:i\in\mathcal N_k(x)\}.
\]

Ví dụ \(k=5\), các láng giềng có nhãn:

\[
A,\ A,\ B,\ A,\ B.
\]

Mô hình dự đoán lớp A vì có 3 trong 5 phiếu.

### 2.2. KNN hồi quy

Với bỏ phiếu đều, dự đoán là trung bình mục tiêu của \(k\) láng giềng:

\[
\hat y(x)=
\frac1k\sum_{i\in\mathcal N_k(x)}y_i.
\]

Nếu ba láng giềng có giá trị mục tiêu 10, 14 và 20, dự đoán là:

\[
\hat y=\frac{10+14+20}{3}=14{,}67.
\]

Có thể dùng trung vị hoặc một phép tổng hợp khác trong các biến thể KNN, nhưng trung bình là lựa chọn cơ bản của KNeighborsRegressor.

### 2.3. “Gần” phụ thuộc vào metric

KNN không tự biết hai quan sát giống nhau theo nghĩa nghiệp vụ. Khái niệm gần được định nghĩa bằng metric trên vector đặc trưng. Nếu một biến đo bằng nghìn, biến khác đo bằng phần trăm, khoảng cách Euclidean có thể bị biến lớn chi phối.

Do đó, lựa chọn \(k\) không thể tách rời khỏi:

- Tập đặc trưng đầu vào.
- Cách mã hóa biến phân loại.
- Cách xử lý missing.
- Scaling và đơn vị đo.
- Metric khoảng cách.
- Trọng số của từng láng giềng.

## 3. Lựa chọn số láng giềng \(k\)

\(k\) xác định số quan sát huấn luyện tham gia vào mỗi dự đoán. Giá trị \(k\) nhỏ tạo vùng lân cận hẹp; giá trị lớn lấy thông tin từ vùng rộng hơn.

### 3.1. \(k\) nhỏ: mô hình linh hoạt nhưng nhạy với nhiễu

Khi \(k=1\), dự đoán dựa hoàn toàn vào một quan sát gần nhất:

- Có thể nắm bắt ranh giới rất cục bộ.
- Dễ bị ảnh hưởng bởi một nhãn sai hoặc ngoại lệ.
- Một điểm trùng lặp có thể chi phối dự đoán.
- Ranh giới phân loại có thể gấp khúc và phức tạp.

Trong hồi quy, \(k=1\) trả lại giá trị mục tiêu của điểm gần nhất, dẫn đến dự đoán rất nhạy với dữ liệu huấn luyện.

### 3.2. \(k\) lớn: dự đoán mượt hơn nhưng có thể mất cấu trúc cục bộ

Khi tăng \(k\):

- Nhiều quan sát cùng đóng góp vào dự đoán.
- Nhiễu của từng điểm có thể được làm dịu.
- Ranh giới phân loại thường mượt hơn.
- Các vùng nhỏ hoặc nhóm thiểu số có thể bị nhóm lớn lấn át.
- Những điểm ở xa hơn, có thể không còn tương tự, cũng tham gia dự đoán.

Nếu \(k\) gần bằng toàn bộ số quan sát, KNN dùng uniform weights có xu hướng dự đoán lớp phổ biến nhất trong toàn bộ tập; KNN hồi quy dùng trung bình đều có xu hướng dự đoán gần trung bình toàn cục. Với distance weighting, kết quả còn phụ thuộc phân bố khoảng cách.

### 3.3. Đánh đổi bias–variance

Một cách nhìn trực quan:

| Giá trị \(k\) | Bias | Variance | Rủi ro thường gặp |
| --- | --- | --- | --- |
| Rất nhỏ | Thấp | Cao | Nhạy với nhiễu và điểm ngoại lệ. |
| Trung bình | Vừa phải | Vừa phải | Cần xác định bằng đánh giá ngoài mẫu. |
| Rất lớn | Cao | Thấp hơn | Làm mờ cấu trúc cục bộ, thiên về xu hướng chung. |

Đây là xu hướng tổng quát, không phải quy luật đảm bảo cho mọi tập dữ liệu. Hình dạng phân phối, mật độ điểm, metric, trọng số và mức nhiễu đều ảnh hưởng tới kết quả.

### 3.4. Minh họa theo vùng lân cận

Hãy tưởng tượng một điểm truy vấn nằm gần ranh giới hai lớp. Với \(k=3\), hai điểm thuộc lớp A và một điểm thuộc lớp B có thể khiến mô hình dự đoán A. Khi tăng lên \(k=15\), các điểm xa hơn có thể làm số phiếu đổi thành B. Vì vậy, \(k\) quyết định phạm vi mà mô hình xem là “bối cảnh địa phương”.


### 3.5. Chọn \(k\) bằng validation hoặc cross-validation

Không có công thức phổ quát như \(k=\sqrt n\) luôn tối ưu. Quy tắc căn bậc hai có thể dùng để tạo điểm bắt đầu thử nghiệm, nhưng giá trị cuối phải được đánh giá.

Quy trình:

1. Tách test độc lập trước khi tuning.
2. Xác định một tập giá trị \(k\) hợp lý, luôn nhỏ hơn số mẫu trong phần train của từng fold.
3. Chọn metric đánh giá phù hợp mục tiêu.
4. Dùng cross-validation trên train để so sánh.
5. Chọn cấu hình theo điểm CV và độ biến thiên giữa các fold.
6. Fit lại trên toàn bộ train với cấu hình đã chốt.
7. Đánh giá test một lần.

Ví dụ các giá trị thử có thể là \(k\in\{1,3,5,7,11,15,21\}\). Với dữ liệu lớn, có thể thử dải rộng hơn; với dữ liệu ít, cần bảo đảm mỗi fold còn đủ quan sát.

### 3.6. \(k\) lẻ và vấn đề hòa phiếu

Trong phân loại nhị phân, chọn \(k\) lẻ có thể giảm khả năng hòa phiếu khi bỏ phiếu đều. Nhưng:

- Không bảo đảm hết hòa nếu có nhiều lớp.
- Không giải quyết mất cân bằng lớp.
- Không đảm bảo dự báo tốt hơn.
- Với trọng số khoảng cách, tổng trọng số của các lớp vẫn có thể bằng nhau dù \(k\) lẻ.

Nếu xảy ra hòa phiếu, cần xem quy tắc tie-break của thư viện hoặc định nghĩa quy tắc nghiệp vụ. Không nên chọn \(k\) chỉ vì nó lẻ.

## 4. Trọng số theo khoảng cách

Bỏ phiếu đều coi mọi láng giềng trong top-\(k\) có ảnh hưởng ngang nhau. Nhưng nếu một điểm cách truy vấn 100 m và một điểm khác cách 2 km, cho chúng trọng số bằng nhau có thể không hợp lý. **Distance weighting** gán trọng số lớn hơn cho láng giềng gần hơn.

### 4.1. Bỏ phiếu đều (uniform weights)

Với mỗi láng giềng \(i\):

\[
w_i=1.
\]

Trong phân loại, lớp được chọn theo số phiếu; trong hồi quy, dự đoán là trung bình đơn giản. Đây là baseline dễ hiểu và thường ít nhạy với một khoảng cách rất nhỏ bất thường.

### 4.2. Trọng số nghịch đảo khoảng cách

Một lựa chọn phổ biến:

\[
w_i=\frac{1}{d_i+\varepsilon},
\]

trong đó \(d_i\) là khoảng cách từ truy vấn tới láng giềng \(i\), còn \(\varepsilon>0\) là hằng số nhỏ để tránh chia cho 0.

Tổng quát hơn:

\[
\boxed{w_i=\frac{1}{(d_i+\varepsilon)^\gamma}},
\qquad \gamma>0.
\]

- \(\gamma=1\): trọng số nghịch đảo khoảng cách.
- \(\gamma=2\): khoảng cách bị phạt mạnh hơn.
- \(\gamma\) lớn: một vài điểm rất gần có thể chi phối gần như toàn bộ dự đoán.

Nếu khoảng cách đo bằng mét, giá trị số của \(\varepsilon\) phải được chọn theo thang đo; một epsilon phù hợp với khoảng cách chuẩn hóa có thể không phù hợp với mét.

### 4.3. Trọng số kernel

Một cách khác là dùng kernel giảm dần theo khoảng cách, ví dụ Gaussian:

\[
w_i=\exp\left(-\frac{d_i^2}{2h^2}\right),
\]

trong đó \(h>0\) là bandwidth điều khiển tốc độ giảm:

- \(h\) nhỏ: chỉ các điểm rất gần có trọng số đáng kể.
- \(h\) lớn: trọng số giữa các láng giềng gần nhau hơn.

Kernel có thể tạo trọng số mềm và tránh sự thay đổi quá mạnh của hàm nghịch đảo ở gần 0. Tuy nhiên, \(h\) cũng là siêu tham số cần được chọn bằng validation/CV.

### 4.4. KNN phân loại có trọng số

Xác suất lớp có thể được ước lượng bằng tổng trọng số của các láng giềng thuộc lớp đó:

\[
\hat P(Y=c\mid x)=
\frac{\sum_{i\in\mathcal N_k(x)}
w_i\,\mathbf 1(y_i=c)}
{\sum_{i\in\mathcal N_k(x)}w_i}.
\]

Lớp dự đoán là lớp có tổng trọng số lớn nhất:

\[
\hat y(x)=\operatorname{arg\,max}_c
\hat P(Y=c\mid x).
\]

Ví dụ, với \(k=3\):

| Láng giềng | Nhãn | Khoảng cách | Trọng số \(1/d\) |
| --- | --- | ---: | ---: |
| 1 | A | 2 | 0,500 |
| 2 | A | 3 | 0,333 |
| 3 | B | 1 | 1,000 |

Bỏ phiếu đều cho A vì A có 2/3 phiếu. Nhưng bỏ phiếu theo khoảng cách:

\[
W_A=0{,}500+0{,}333=0{,}833,\qquad
W_B=1{,}000.
\]

Do đó mô hình dự đoán B. Điểm B gần truy vấn hơn nên có ảnh hưởng lớn hơn dù chỉ có một láng giềng thuộc lớp B.

### 4.5. KNN hồi quy có trọng số

Dự đoán hồi quy là trung bình có trọng số:

\[
\boxed{
\hat y(x)=
\frac{\sum_{i\in\mathcal N_k(x)}w_i y_i}
{\sum_{i\in\mathcal N_k(x)}w_i}
}.
\]

Ví dụ ba láng giềng có:

| Khoảng cách | Giá trị mục tiêu | Trọng số \(1/d\) |
| ---: | ---: | ---: |
| 1 | 10 | 1,000 |
| 2 | 14 | 0,500 |
| 4 | 20 | 0,250 |

Khi đó:

\[
\hat y=
\frac{10(1)+14(0{,}5)+20(0{,}25)}
{1+0{,}5+0{,}25}
=\frac{22}{1{,}75}
\approx12{,}57.
\]

Điểm gần nhất có ảnh hưởng lớn nhất; dự đoán thấp hơn trung bình đều \(14{,}67\).

### 4.6. Khoảng cách bằng 0 và các điểm trùng

Nếu một láng giềng có \(d_i=0\), công thức \(1/d_i\) không xác định. Đây thường là trường hợp điểm truy vấn trùng với một quan sát huấn luyện hoặc có nhiều bản ghi cùng vector đặc trưng.

Một quy tắc thường dùng:

1. Nếu có một hoặc nhiều láng giềng khoảng cách bằng 0, chỉ dùng các láng giềng có khoảng cách 0.
2. Nếu có nhiều điểm trùng, kết hợp nhãn/giá trị của các điểm trùng theo quy tắc đã định.
3. Nếu không có điểm trùng, dùng trọng số nghịch đảo khoảng cách thông thường.

Quy tắc này tránh để các điểm cách xa có trọng số đáng kể khi đã có khớp chính xác. Nhưng nếu các bản ghi trùng có nhãn mâu thuẫn, cần điều tra dữ liệu, phiên bản hoặc định nghĩa đối tượng; thuật toán không thể tự giải quyết mâu thuẫn nghiệp vụ.

### 4.7. Trọng số có thể làm tăng độ nhạy

Distance weighting không phải lúc nào cũng tốt hơn uniform:

- Một điểm rất gần nhưng có nhãn sai có thể chi phối dự đoán.
- Sai số tọa độ hoặc đo lường có thể làm thứ hạng láng giềng không đáng tin.
- Khi khoảng cách giữa các láng giềng gần như bằng nhau, weighting có thể không tạo khác biệt đáng kể.
- Ở vùng dữ liệu thưa, tất cả láng giềng top-\(k\) có thể ở xa; trọng số tương đối không có nghĩa dự đoán đáng tin.

Vì vậy, cần so sánh uniform và distance weighting trên cùng thiết kế đánh giá, không mặc định chọn weighting.

## 5. Chọn đồng thời \(k\), metric và trọng số

\(k\) quyết định số điểm tham gia; metric quyết định điểm nào được coi là gần; weighting quyết định mức ảnh hưởng của từng điểm. Ba lựa chọn này tương tác với nhau.

### 5.1. Metric khoảng cách phổ biến

**Minkowski distance** là họ metric tổng quát:

\[
d_p(x,z)=
\left(\sum_{j=1}^{m}|x_j-z_j|^p\right)^{1/p}.
\]

Các trường hợp thường dùng:

- \(p=1\): Manhattan distance.
- \(p=2\): Euclidean distance.
- \(p\rightarrow\infty\): Chebyshev distance, lấy chênh lệch tuyệt đối lớn nhất.

| Metric | Đặc điểm | Khi cân nhắc |
| --- | --- | --- |
| Euclidean | Đường thẳng trong không gian; nhạy với độ lớn sai khác trên nhiều chiều. | Đặc trưng số đã scale, hình học liên tục. |
| Manhattan | Tổng sai khác tuyệt đối theo từng chiều. | Đặc trưng có tính cộng dồn theo trục; đôi khi bền hơn với một số ngoại lệ. |
| Chebyshev | Chỉ xét sai khác lớn nhất theo một chiều. | Khi chiều sai khác lớn nhất quyết định mức gần. |
| Hamming | Tỷ lệ/vị trí khác nhau giữa các thành phần rời rạc. | Chuỗi nhị phân hoặc categorical đã mã hóa phù hợp. |
| Cosine distance | Dựa trên góc giữa vector, bỏ qua độ lớn vector theo cách chuẩn hóa. | Văn bản/vector sparse khi hướng quan trọng hơn độ lớn. |
| Mahalanobis | Điều chỉnh theo hiệp phương sai giữa các chiều. | Biến số tương quan, có đủ dữ liệu để ước lượng covariance ổn định. |

Không phải mọi metric đều hỗ trợ cùng kiểu dữ liệu hoặc cấu trúc tăng tốc. Cần kiểm tra khả năng tương thích của thư viện và ý nghĩa nghiệp vụ.

### 5.2. Chuẩn hóa đặc trưng trước khi đo khoảng cách

Giả sử hai biến:

- Thu nhập: từ 5 triệu đến 100 triệu.
- Tỷ lệ chuyên cần: từ 0 đến 1.

Nếu dùng Euclidean trực tiếp, chênh lệch thu nhập có thể chi phối khoảng cách, khiến tỷ lệ chuyên cần gần như không ảnh hưởng.

Các cách scaling thường dùng:

- **StandardScaler:** trừ trung bình và chia độ lệch chuẩn.
- **MinMaxScaler:** đưa biến về một khoảng, thường [0,1].
- **RobustScaler:** dùng median và IQR, hữu ích khi có ngoại lệ.

Scaling phải được fit trên train và áp dụng nguyên trạng cho validation/test. Không fit scaler trên toàn bộ dữ liệu trước khi cross-validation.

### 5.3. Không phải biến nào cũng nên scale giống nhau

Với biến nhị phân one-hot, scale về phương sai đơn vị có thể làm một biến hiếm có trọng số khoảng cách rất lớn. Cần cân nhắc:

- Chuẩn hóa biến số liên tục.
- Giữ one-hot ở dạng 0/1 nếu khoảng cách Hamming/Euclidean có ý nghĩa.
- Gán trọng số nhóm đặc trưng theo hiểu biết miền.
- Dùng metric cho dữ liệu hỗn hợp như Gower hoặc một metric tùy chỉnh đã được xác định.

Nếu dữ liệu có cả số, thứ bậc, danh mục và nhị phân, một vector số hóa đơn giản có thể tạo khoảng cách giả. Cần xác định cách so sánh từng kiểu biến trước khi dùng KNN.

### 5.4. Mahalanobis và tương quan

Khoảng cách Mahalanobis:

\[
d_M(x,z)=
\sqrt{(x-z)^T\Sigma^{-1}(x-z)},
\]

trong đó \(\Sigma\) là ma trận hiệp phương sai. Nó điều chỉnh cho tương quan và thang đo giữa các chiều.

Nếu \(\Sigma\) gần suy biến hoặc số chiều lớn so với số mẫu, nghịch đảo covariance có thể không ổn định. Có thể cần shrinkage hoặc giảm chiều, nhưng mọi tham số phải được fit trên train trong pipeline.

### 5.5. Tuning theo lưới hoặc tìm kiếm ngẫu nhiên

Một không gian tìm kiếm có thể gồm:

- \(k\in\{3,5,7,11,15,21\}\).
- Tham số weights là uniform hoặc distance.
- Minkowski \(p\in\{1,2\}\).
- Một số lựa chọn scaling hoặc metric khác nếu có căn cứ.

Không nên mở lưới quá rộng một cách tùy tiện. Mỗi cấu hình thêm vào làm tăng số lần thử và nguy cơ lựa chọn quá khớp với validation. Nên bắt đầu từ baseline, sau đó mở rộng theo câu hỏi cụ thể.

## 6. Mất cân bằng lớp và cấu trúc láng giềng

Trong dữ liệu mất cân bằng, một vùng lân cận có thể chứa nhiều điểm thuộc lớp đa số dù các điểm gần nhất có tín hiệu của lớp thiểu số.

### 6.1. Vì sao accuracy có thể đánh lừa?

Nếu 95% dữ liệu thuộc lớp 0, mô hình luôn dự đoán 0 đã đạt accuracy 95% nhưng không phát hiện được lớp 1. Với KNN, \(k\) lớn có thể khiến láng giềng lớp đa số lấn át lớp thiểu số.

Nên xem:

- Confusion matrix.
- Precision, recall và F1 theo lớp.
- Macro F1 hoặc balanced accuracy.
- ROC AUC và PR AUC khi phù hợp với mục tiêu.
- Calibration nếu dùng xác suất để ra quyết định.

### 6.2. Distance weighting có giải quyết mất cân bằng không?

Không tự động. Nếu các điểm lớp đa số nằm gần hơn hoặc dày hơn, chúng vẫn có thể chiếm phần lớn tổng trọng số. Distance weighting chỉ ưu tiên khoảng cách, không trực tiếp cân bằng số lượng lớp.

Các hướng cân nhắc:

- Chọn metric phù hợp để khoảng cách phản ánh mức tương tự.
- Thử \(k\) nhỏ hơn hoặc radius phù hợp nếu có căn cứ.
- Điều chỉnh ngưỡng quyết định dựa trên validation.
- Cân nhắc resampling trong train hoặc phương pháp khác hỗ trợ class weighting.
- Báo recall/precision và chi phí sai lầm theo lớp.

Nếu dùng resampling, chỉ thực hiện trong fold train; không resample validation/test.

### 6.3. Local density và vùng thưa

Với \(k\) cố định, khoảng cách tới láng giềng thứ \(k\) có thể rất khác nhau giữa vùng dày và vùng thưa. Nên xem phân phối:

\[
d_k(x)=\text{distance từ }x\text{ tới láng giềng thứ }k.
\]

Nếu \(d_k(x)\) rất lớn, dự đoán dựa trên các điểm xa có thể kém tin cậy. Có thể bổ sung:

- Khoảng cách tới láng giềng gần nhất và thứ \(k\).
- Cờ truy vấn nằm ngoài vùng hỗ trợ của dữ liệu train.
- Số điểm trong một bán kính cố định.
- Cơ chế từ chối dự đoán hoặc chuyển sang quy trình xử lý khác khi không có đủ láng giềng đủ gần.

### 6.4. Radius neighbors là lựa chọn khác

KNN top-\(k\) luôn lấy đúng \(k\) điểm gần nhất nếu có đủ dữ liệu. **Radius Neighbors** lấy mọi điểm nằm trong bán kính \(r\):

\[
\mathcal N_r(x)=\{x_i:d(x,x_i)\le r\}.
\]

Số láng giềng thay đổi theo mật độ:

- Vùng dày có nhiều láng giềng.
- Vùng thưa có ít láng giềng hoặc không có điểm nào trong bán kính.

Radius-based methods phù hợp khi có một ngưỡng gần có ý nghĩa nghiệp vụ, nhưng cần xử lý trường hợp không có láng giềng trong bán kính. \(r\) cũng là siêu tham số phải chọn bằng validation.

## 7. Đánh giá và chọn cấu hình

Chọn \(k\) không chỉ là tìm giá trị có điểm CV cao nhất. Cần chọn metric đánh giá đúng với mục tiêu, xem độ biến thiên giữa các fold và cân nhắc chi phí của từng loại sai lầm.

### 7.1. Metric cho phân loại

| Metric | Trả lời câu hỏi | Khi phù hợp |
| --- | --- | --- |
| Accuracy | Tỷ lệ dự đoán đúng tổng thể? | Lớp tương đối cân bằng và chi phí lỗi tương tự. |
| Balanced accuracy | Trung bình recall theo lớp? | Mất cân bằng lớp. |
| Precision | Trong các dự đoán dương, bao nhiêu là đúng? | Dương tính giả tốn kém. |
| Recall | Trong các trường hợp dương thật, mô hình tìm được bao nhiêu? | Âm tính giả tốn kém. |
| F1 | Cân bằng precision và recall? | Cần một điểm tổng hợp cho lớp quan tâm. |
| ROC AUC | Khả năng xếp hạng dương cao hơn âm? | Đánh giá ranking nhị phân trên nhiều ngưỡng. |
| PR AUC / Average Precision | Precision–recall thay đổi ra sao? | Lớp dương hiếm và cần chú ý chất lượng dự đoán dương. |

Không có metric tốt nhất cho mọi bài toán. Nếu cần phát hiện bệnh hiếm, accuracy có thể che việc mô hình bỏ sót hầu hết ca bệnh. Nếu cần giảm cảnh báo giả, precision có thể quan trọng hơn recall.

### 7.2. Metric cho hồi quy

- **MAE:** trung bình sai số tuyệt đối; dễ diễn giải theo đơn vị mục tiêu.
- **RMSE:** phạt mạnh sai số lớn; nhạy với ngoại lệ.
- **\(R^2\):** mức biến thiên được giải thích so với baseline trung bình; có thể âm trên test.
- **Median absolute error:** ít nhạy hơn với một số sai số cực lớn.

Chọn metric theo chi phí sai số và cách sử dụng dự đoán. Nếu sai số 10 phút và 60 phút có hệ quả rất khác, RMSE có thể hữu ích; nếu cần mức sai lệch điển hình, MAE dễ giải thích hơn.

### 7.3. So sánh cả hiệu năng và độ biến thiên

Ví dụ bảng báo cáo CV:

| Cấu hình | CV mean score | CV standard deviation | Số láng giềng | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| Uniform, \(k=5\) | Chờ đo | Chờ đo | 5 | Baseline cục bộ. |
| Distance, \(k=5\) | Chờ đo | Chờ đo | 5 | Ưu tiên điểm gần. |
| Uniform, \(k=15\) | Chờ đo | Chờ đo | 15 | Vùng lân cận rộng hơn. |
| Distance, \(k=15\) | Chờ đo | Chờ đo | 15 | Nhiều điểm nhưng trọng số khác nhau. |

Không điền số giả định vào bảng. Nếu hai cấu hình có điểm trung bình gần nhau, độ biến thiên, độ ổn định theo nhóm và chi phí tính toán có thể quyết định lựa chọn.

### 7.4. Chọn \(k\) và weighting trong cùng quy trình

Không nên chọn \(k\) với uniform rồi cố định \(k\) đó trước khi thử distance weighting nếu hai cấu hình có thể tương tác. Nên so sánh các tổ hợp trong cùng cross-validation:

\[
(k,\ \text{weights},\ \text{metric},\ p,\ \text{scaler}).
\]

Tuy nhiên, chỉ đưa vào lưới các lựa chọn có căn cứ. Thử quá nhiều metric, scaler, ngưỡng và tham số rồi chọn điểm tốt nhất có thể overfit vào validation.

### 7.5. Test chỉ dùng để xác nhận cuối

Nếu xem kết quả test nhiều lần rồi điều chỉnh \(k\), metric hoặc ngưỡng, test đã trở thành một phần của quá trình lựa chọn. Điểm số cuối sẽ không còn là đánh giá độc lập.

Một thiết kế đáng tin cậy:

1. Tách test ngay từ đầu.
2. Tuning trên train bằng CV.
3. Chốt pipeline và cấu hình.
4. Fit lại trên toàn bộ train.
5. Đánh giá test một lần và báo metric cùng giới hạn.

## 8. Python với scikit-learn: chọn \(k\) và weighting

Ví dụ dưới đây tạo dữ liệu phân loại tổng hợp, so sánh \(k\), cách weighting và số mũ Minkowski \(p\). Mọi phép scaling nằm trong Pipeline để từng fold chỉ học thống kê từ phần train của fold đó.

~~~python
from sklearn.datasets import make_classification
from sklearn.metrics import (
    balanced_accuracy_score,
    classification_report,
    roc_auc_score,
)
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    train_test_split,
)
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


X, y = make_classification(
    n_samples=1200,
    n_features=12,
    n_informative=6,
    n_redundant=3,
    weights=[0.75, 0.25],
    class_sep=1.0,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("knn", KNeighborsClassifier(metric="minkowski")),
])

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid={
        "knn__n_neighbors": [3, 5, 7, 11, 15, 21],
        "knn__weights": ["uniform", "distance"],
        "knn__p": [1, 2],
    },
    scoring="roc_auc",
    cv=cv,
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)
best_model = search.best_estimator_

test_probability = best_model.predict_proba(X_test)[:, 1]
test_prediction = best_model.predict(X_test)

print("Best parameters:", search.best_params_)
print("Best mean CV AUC:", search.best_score_)
print("Test AUC:", roc_auc_score(y_test, test_probability))
print(
    "Test balanced accuracy:",
    balanced_accuracy_score(y_test, test_prediction),
)
print(classification_report(y_test, test_prediction))
~~~

### 8.1. Đọc cấu hình được chọn

- n_neighbors là số láng giềng \(k\).
- weights là uniform hoặc distance.
- p = 1 tương ứng Manhattan; p = 2 tương ứng Euclidean trong họ Minkowski.
- StandardScaler được fit riêng trong mỗi fold do nằm trong pipeline.
- StratifiedKFold giữ tỷ lệ lớp gần tương tự giữa các fold.
- AUC được chọn làm metric CV trong ví dụ; balanced accuracy được báo thêm trên test.

Vì dữ liệu ví dụ mất cân bằng, accuracy đơn thuần không đủ. Trong bài toán lớp dương hiếm hơn nữa, có thể cân nhắc Average Precision/PR AUC làm tiêu chí tuning.

### 8.2. Ví dụ KNN hồi quy

~~~python
from sklearn.datasets import make_regression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import GridSearchCV, KFold, train_test_split
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


X_reg, y_reg = make_regression(
    n_samples=1000,
    n_features=8,
    n_informative=6,
    noise=12.0,
    random_state=21,
)

Xr_train, Xr_test, yr_train, yr_test = train_test_split(
    X_reg,
    y_reg,
    test_size=0.2,
    random_state=21,
)

regression_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("knn", KNeighborsRegressor(metric="minkowski")),
])

regression_cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=21,
)

regression_search = GridSearchCV(
    regression_pipeline,
    param_grid={
        "knn__n_neighbors": [3, 5, 7, 11, 15, 21],
        "knn__weights": ["uniform", "distance"],
        "knn__p": [1, 2],
    },
    scoring="neg_root_mean_squared_error",
    cv=regression_cv,
    refit=True,
    n_jobs=-1,
)

regression_search.fit(Xr_train, yr_train)
regression_prediction = regression_search.best_estimator_.predict(Xr_test)

rmse = mean_squared_error(yr_test, regression_prediction) ** 0.5
mae = mean_absolute_error(yr_test, regression_prediction)

print("Best parameters:", regression_search.best_params_)
print("Best mean CV RMSE:", -regression_search.best_score_)
print("Test RMSE:", rmse)
print("Test MAE:", mae)
~~~

Đây là hai ví dụ độc lập dùng dữ liệu tổng hợp. Chúng minh họa cú pháp và quy trình, không đưa ra kết luận rằng một giá trị \(k\) hoặc một kiểu weighting luôn tốt hơn.

### 8.3. Trọng số nghịch đảo với số mũ tùy chỉnh

Trong scikit-learn, weights bằng distance dùng trọng số nghịch đảo khoảng cách. Nếu cần số mũ \(\gamma\) tùy chỉnh, có thể truyền một hàm:

~~~python
import numpy as np


def inverse_power_weights(power=2.0, epsilon=1e-12):
    def weight_function(distances):
        zero_mask = distances == 0
        has_zero = zero_mask.any(axis=1)
        weights = np.zeros_like(distances, dtype=float)

        # Nếu có khớp chính xác, chỉ các láng giềng khoảng cách 0
        # nhận trọng số; các điểm trùng chia sẻ phiếu đều.
        weights[has_zero] = zero_mask[has_zero].astype(float)

        # Nếu không có khoảng cách 0, dùng nghịch đảo lũy thừa.
        nonzero_rows = ~has_zero
        weights[nonzero_rows] = (
            1.0
            / np.maximum(distances[nonzero_rows], epsilon) ** power
        )
        return weights

    return weight_function


custom_knn = KNeighborsClassifier(
    n_neighbors=7,
    weights=inverse_power_weights(power=2.0),
    metric="minkowski",
    p=2,
)
~~~

Hàm trên xử lý khoảng cách bằng 0 bằng cách chỉ giữ các láng giềng trùng chính xác. Nếu có nhiều bản ghi trùng nhưng nhãn mâu thuẫn, chúng vẫn cùng chia sẻ trọng số; cần xử lý chất lượng dữ liệu hoặc định nghĩa đối tượng trước khi dùng. Số mũ power cần được chọn trong train/validation, không quyết định sau khi xem test.

### 8.4. Giới hạn của ví dụ

- Dữ liệu tổng hợp không phản ánh mọi cấu trúc dữ liệu thực.
- KFold ngẫu nhiên chỉ phù hợp khi các quan sát độc lập và cùng phân phối như ví dụ; dữ liệu thời gian/nhóm cần split khác.
- StandardScaler nhạy với ngoại lệ; có thể thử RobustScaler nếu có căn cứ.
- Lưới \(k\), \(p\) chỉ là ví dụ; cần đảm bảo \(k\) không vượt số mẫu train trong từng fold.
- Các ví dụ chưa được thực thi trong bài học; cần kiểm tra phiên bản scikit-learn và môi trường trước khi dùng.

## 9. Xác suất dự đoán, ngưỡng và độ tin cậy

KNeighborsClassifier có thể trả về tỷ lệ phiếu hoặc tỷ lệ phiếu có trọng số cho từng lớp qua predict_proba. Những giá trị này hữu ích để xếp hạng hoặc đặt ngưỡng, nhưng không mặc nhiên là xác suất đã hiệu chuẩn.

### 9.1. Xác suất KNN được hình thành như thế nào?

Với bỏ phiếu đều, xác suất lớp là tỷ lệ láng giềng thuộc lớp đó:

\[
\hat P(Y=c\mid x)=
\frac{\#\{i\in\mathcal N_k(x):y_i=c\}}{k}.
\]

Với weighting, dùng tỷ lệ tổng trọng số như mục 4.4. Ví dụ \(k=5\), ba láng giềng thuộc lớp A và hai thuộc lớp B tạo xác suất thực nghiệm 0,6 và 0,4 nếu bỏ phiếu đều.

### 9.2. Xác suất rời rạc khi \(k\) nhỏ

Với uniform weights, xác suất chỉ nhận các bước \(1/k\). Khi \(k=3\), giá trị có thể là 0, 1/3, 2/3 hoặc 1. Điều này làm dự báo xác suất thô khá rời rạc.

Tăng \(k\) làm các bước nhỏ hơn nhưng cũng mở rộng vùng lân cận. Distance weighting thay đổi tỷ lệ theo khoảng cách, song không bảo đảm hiệu chuẩn tốt.

### 9.3. Calibration

Nếu xác suất được dùng cho quyết định có chi phí, cần kiểm tra calibration: trong các trường hợp được dự đoán xác suất khoảng 0,7, tỷ lệ sự kiện thực tế có gần 70% không?

Có thể xem:

- Reliability diagram.
- Brier score.
- Log loss.
- Calibration theo nhóm nếu có đủ dữ liệu.

Nếu hiệu chuẩn lại bằng Platt scaling hoặc isotonic regression, bước calibration phải được fit trên dữ liệu validation phù hợp hoặc trong cross-validation; không fit trên test cuối.

### 9.4. Ngưỡng quyết định

Ngưỡng mặc định 0,5 không phải lúc nào cũng phù hợp. Nếu âm tính giả đắt hơn dương tính giả, có thể chọn ngưỡng thấp hơn để tăng recall; nếu cảnh báo giả đắt, có thể chọn ngưỡng cao hơn.

Ngưỡng phải được chọn theo chi phí và validation, sau đó khóa trước khi đánh giá test. Báo cáo cả metric theo ngưỡng và metric ranking như ROC AUC/PR AUC nếu phù hợp.

### 9.5. Độ tin cậy của vùng lân cận

Một dự đoán có thể kém tin cậy nếu:

- Khoảng cách tới láng giềng gần nhất lớn.
- Khoảng cách tới láng giềng thứ \(k\) lớn.
- Các láng giềng có nhãn xung đột mạnh.
- Kết quả thay đổi nhiều khi thay \(k\) hoặc metric.
- Truy vấn nằm ngoài phạm vi đặc trưng đã thấy trong train.

Có thể lưu thêm khoảng cách tới láng giềng thứ \(k\), độ đồng thuận của nhãn và số điểm trong bán kính để hỗ trợ giám sát. Những đại lượng này là tín hiệu về vùng hỗ trợ, không phải khoảng tin cậy thống kê tự động.

## 10. Chi phí tính toán và giới hạn số chiều

KNN có chi phí huấn luyện thấp vì phần lớn công việc là lưu dữ liệu; chi phí dự đoán có thể cao vì cần tìm láng giềng cho mỗi truy vấn.

### 10.1. Bộ nhớ và thời gian truy vấn

Với \(n\) mẫu, \(p\) đặc trưng và \(q\) truy vấn:

- Lưu dữ liệu thường cần bộ nhớ tỷ lệ với \(O(np)\).
- Tìm kiếm brute-force có chi phí khoảng \(O(qnp)\) cho khoảng cách dense, tùy metric và triển khai.
- Nếu phải tính khoảng cách tới mọi điểm train cho mỗi truy vấn, dữ liệu lớn có thể khiến suy luận chậm.

Các chỉ số trên là mô tả độ lớn đơn giản, chưa tính chi phí sắp xếp, vector hóa, bộ nhớ đệm và cấu trúc chỉ mục.

### 10.2. KDTree và BallTree

Một số thư viện hỗ trợ cấu trúc chỉ mục:

- **KDTree:** phân hoạch không gian theo các chiều; thường hữu ích ở số chiều thấp đến vừa và metric phù hợp.
- **BallTree:** phân vùng bằng các vùng hình cầu; hỗ trợ một số metric rộng hơn.
- **Brute force:** tính trực tiếp; đôi khi cạnh tranh hoặc tốt hơn khi dữ liệu nhiều chiều, số mẫu vừa phải hoặc truy vấn theo batch.

Khi số chiều tăng, hiệu quả cắt tỉa của KDTree/BallTree thường giảm. Không nên giả định dùng tree luôn nhanh hơn brute force.

### 10.3. Lời nguyền số chiều

Trong không gian nhiều chiều, các khoảng cách có thể trở nên gần nhau hơn về tương đối. Khi đó, khái niệm “láng giềng gần nhất” mất khả năng phân biệt rõ: điểm gần nhất không nhất thiết gần hơn đáng kể so với các điểm khác.

Hệ quả:

- Khoảng cách kNN ít phân biệt mức tương tự.
- Nhiều đặc trưng nhiễu có thể làm méo metric.
- Cần nhiều dữ liệu hơn để lấp đầy không gian.
- Dự đoán nhạy với scaling và lựa chọn đặc trưng.

Các cách xử lý:

- Feature selection dựa trên train.
- PCA hoặc giảm chiều phù hợp với dữ liệu.
- Metric learning nếu có đủ dữ liệu và mục tiêu.
- Chọn nhóm đặc trưng có ý nghĩa.
- So sánh với mô hình khác như cây, boosting hoặc mô hình tuyến tính.

Mọi bước chọn đặc trưng, PCA và metric learning phải được fit trong pipeline/CV, không dùng test để quyết định.

### 10.4. Approximate nearest neighbors

Với dữ liệu rất lớn, có thể dùng approximate nearest neighbor (ANN) để tìm ứng viên gần nhanh hơn, chấp nhận một mức sai khác so với tìm kiếm chính xác. Cần đánh giá:

- Recall@k của danh sách láng giềng so với tìm chính xác trên mẫu kiểm tra.
- Độ trễ và bộ nhớ.
- Ảnh hưởng tới metric dự báo cuối.
- Khả năng cập nhật chỉ mục khi dữ liệu mới đến.

ANN thay đổi tập láng giềng thực tế, do đó cần đánh giá cả chất lượng truy vấn và chất lượng dự báo.

## 11. Tiền xử lý và chất lượng dữ liệu

KNN dựa trực tiếp vào khoảng cách, vì vậy lỗi dữ liệu có thể thay đổi thứ tự láng giềng và kết quả dự đoán.

### 11.1. Missing values

Nhiều estimator KNN chuẩn trong scikit-learn không nhận NaN trực tiếp. Có thể:

- Dùng SimpleImputer trong pipeline.
- Dùng KNNImputer nếu cơ chế và metric phù hợp.
- Thêm cờ missing khi bản thân việc thiếu có ý nghĩa.
- Loại biến hoặc mẫu theo quy tắc nghiệp vụ có căn cứ.

KNNImputer là một công cụ **điền giá trị thiếu**, khác với KNeighborsClassifier/KNeighborsRegressor dùng để dự đoán nhãn hoặc giá trị mục tiêu. Nếu dùng KNNImputer, phải fit trong train/fold để tránh leakage.

### 11.2. Outliers và đơn vị đo

Một ngoại lệ lớn có thể làm mean và standard deviation thay đổi, ảnh hưởng StandardScaler và khoảng cách. Có thể xem RobustScaler hoặc biến đổi phân phối, nhưng cần kiểm tra:

- Ngoại lệ là lỗi hay quan sát thật?
- Đơn vị đo có nhất quán?
- Khoảng cách có phản ánh mức khác biệt nghiệp vụ?
- Scaling có được fit trên train?

Không xóa ngoại lệ chỉ vì nó làm metric xấu; có thể chính các trường hợp hiếm là mục tiêu cần dự báo.

### 11.3. Dữ liệu trùng và cùng thực thể

Nhiều dòng trùng đặc trưng nhưng nhãn khác nhau có thể làm một điểm truy vấn nhận nhiều láng giềng khoảng cách 0. Điều này có thể xuất phát từ:

- Ghi trùng sự kiện.
- Một thực thể có nhiều nhãn theo thời gian.
- Thiếu đặc trưng phân biệt bối cảnh.
- Nhãn nhiễu hoặc mâu thuẫn.

Trước khi fit KNN, xác định grain và khóa dữ liệu. Nếu một người có nhiều dòng theo thời gian, cần quyết định mục tiêu dự báo là dòng mới của người đã biết hay người hoàn toàn mới.

### 11.4. Biến phân loại

Không mã hóa danh mục bằng số nguyên rồi dùng Euclidean nếu khoảng cách số học giữa mã không có ý nghĩa. Ví dụ mã tỉnh 1 và 2 không nhất thiết gần nhau hơn mã 1 và 20.

Các hướng:

- One-hot encoding cho biến danh mục không thứ tự.
- Ordinal encoding chỉ khi có thứ tự thật và khoảng cách thứ bậc được định nghĩa hợp lý.
- Hamming/Gower hoặc metric hỗn hợp khi cần so sánh nhiều kiểu biến.
- Xem xét trọng số của từng nhóm biến để một biến có nhiều mức không chi phối khoảng cách.

Encoding và scaling cần được đặt trong pipeline. Nếu dùng target encoding, phải thực hiện out-of-fold để tránh nhãn của chính quan sát rò vào đặc trưng.

## 12. Thiết kế đánh giá cho dữ liệu có cấu trúc

Random cross-validation không phù hợp cho mọi bài toán KNN. Nếu dữ liệu có phụ thuộc theo thời gian, người dùng, thiết bị hoặc địa điểm, việc chia ngẫu nhiên có thể làm điểm đánh giá lạc quan.

### 12.1. Dữ liệu theo thời gian

Nếu dự báo tương lai:

- Train dùng dữ liệu trước mốc thời gian.
- Validation/test nằm sau mốc đó.
- Scaling, imputation và chọn đặc trưng chỉ fit trên phần quá khứ.
- Không để các bản ghi tương lai của cùng sự kiện hoặc thực thể lọt vào train.

Có thể dùng TimeSeriesSplit hoặc rolling-origin evaluation. Cần xác định rõ mô hình dự báo cho thực thể đã biết hay thực thể mới.

### 12.2. Dữ liệu theo nhóm

Nếu một khách hàng có nhiều dòng, random row split có thể đưa dòng của cùng khách hàng vào cả train và test. KNN có thể tìm thấy bản ghi gần như trùng của cùng người và đạt điểm cao giả tạo.

Nếu mục tiêu là người dùng mới, chia theo entity/group. Nếu mục tiêu là dự báo kỳ sau cho người dùng hiện tại, thiết kế split theo thời gian và chỉ sử dụng lịch sử hợp lệ.

### 12.3. Dữ liệu không gian

Các điểm gần nhau có thể chia sẻ điều kiện địa lý. Nếu mục tiêu là dự báo ở vùng mới, cân nhắc spatial block split hoặc holdout theo vùng thay vì random split từng điểm.

### 12.4. Nested CV khi tuning nhiều cấu hình

Nếu chọn \(k\), metric, weights, scaler và ngưỡng từ cùng dữ liệu, điểm CV tốt nhất có thể lạc quan do quá trình lựa chọn. Có thể:

- Giữ một test độc lập để đánh giá cuối.
- Dùng nested CV nếu cần ước lượng toàn bộ quy trình tuning.
- Giữ outer fold không tham gia chọn cấu hình; inner CV chỉ chạy trên outer train.

Không báo điểm của fold đã dùng để chọn cấu hình như một đánh giá độc lập.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chọn \(k\) chỉ theo quy tắc căn bậc hai | Bỏ qua cấu trúc dữ liệu và metric. | Dùng CV/validation để chọn. |
| Chọn \(k\) quá nhỏ | Dự đoán nhạy với nhiễu và điểm trùng. | So sánh nhiều \(k\), kiểm tra outlier và độ biến thiên. |
| Chọn \(k\) quá lớn | Mất cấu trúc cục bộ, lớp đa số lấn át. | Xem metric theo lớp và vùng lân cận. |
| Mặc định distance weighting luôn tốt hơn | Một điểm gần bất thường có thể chi phối. | So uniform và distance trên cùng CV. |
| Không chuẩn hóa biến số | Biến có đơn vị lớn chi phối khoảng cách. | Fit scaler trong pipeline. |
| Fit scaler trên toàn bộ dữ liệu trước CV | Leakage từ validation/test. | Đặt scaler trong pipeline. |
| Dùng mã category như biến liên tục | Khoảng cách giả từ thứ tự mã. | One-hot hoặc metric categorical phù hợp. |
| Không xử lý NaN | Estimator lỗi hoặc dữ liệu bị loại sai cách. | Impute trong pipeline hoặc dùng phương pháp phù hợp. |
| Không xử lý khoảng cách 0 | Trọng số vô hạn hoặc chia cho 0. | Định nghĩa quy tắc exact match và xử lý điểm trùng. |
| Dùng accuracy cho dữ liệu mất cân bằng | Che việc bỏ sót lớp hiếm. | Báo balanced accuracy, recall, F1, PR AUC. |
| Random split cho dữ liệu nhóm/thời gian | Cùng thực thể hoặc tương lai lọt vào train. | Group/time split theo mục tiêu triển khai. |
| Dùng KNN trong không gian rất nhiều chiều mà không kiểm tra | Khoảng cách mất khả năng phân biệt, tìm láng giềng kém hiệu quả. | Chọn biến, giảm chiều, thử metric/mô hình khác. |
| Chỉ báo một điểm CV tốt nhất | Không thấy độ biến thiên giữa fold. | Báo mean, standard deviation và metric theo nhóm. |
| Dùng predict_proba như xác suất đã hiệu chuẩn | Quyết định theo xác suất có thể sai lệch. | Kiểm tra calibration và hiệu chỉnh trong CV nếu cần. |

## 14. Checklist trước khi triển khai KNN

**Dữ liệu và khoảng cách**

- [ ] Đơn vị quan sát và khóa dữ liệu đã rõ.
- [ ] Biến số đã được scale phù hợp.
- [ ] Biến phân loại được mã hóa theo ý nghĩa, không theo mã số tùy tiện.
- [ ] Missing, outlier, điểm trùng và khoảng cách bằng 0 có quy tắc xử lý.
- [ ] Metric phản ánh đúng khái niệm tương tự của bài toán.

**Lựa chọn mô hình**

- [ ] Có baseline uniform.
- [ ] Đã thử nhiều giá trị \(k\) hợp lý.
- [ ] Đã so sánh uniform và distance weighting.
- [ ] Metric khoảng cách và tham số Minkowski được đánh giá cùng \(k\).
- [ ] Đã xem xét radius-based neighbors nếu ngưỡng khoảng cách có ý nghĩa.

**Đánh giá**

- [ ] Chiến lược CV phù hợp thời gian, nhóm hoặc không gian.
- [ ] Imputation, scaling, encoding và feature selection nằm trong pipeline.
- [ ] Test được giữ riêng khỏi quá trình tuning.
- [ ] Metric phù hợp mất cân bằng và chi phí sai lầm.
- [ ] Có phân tích khoảng cách tới láng giềng thứ \(k\), vùng thưa và sai số theo nhóm.

**Vận hành**

- [ ] Bộ nhớ lưu tập train và thời gian truy vấn đáp ứng yêu cầu.
- [ ] Đã thử brute force/KDTree/BallTree hoặc ANN khi phù hợp.
- [ ] Có quy tắc cho truy vấn xa ngoài vùng hỗ trợ.
- [ ] Phiên bản dữ liệu, scaler, metric, \(k\), weights và seed được lưu.

## 15. Bài tập thực hành

Các số liệu trong bài tập là **giả định để luyện tập**, không phải kết quả từ một hệ thống thực tế.

### Bài A — Ảnh hưởng của \(k\)

Một điểm truy vấn có 7 láng giềng gần nhất theo thứ tự:

| Thứ tự | Nhãn |
| ---: | --- |
| 1 | A |
| 2 | B |
| 3 | A |
| 4 | B |
| 5 | B |
| 6 | A |
| 7 | B |

1. Dự đoán khi \(k=3\), \(k=5\) và \(k=7\) bằng uniform voting.
2. Kết quả cho thấy điều gì về phạm vi lân cận?
3. Có thể kết luận \(k=7\) tốt hơn vì dùng nhiều dữ liệu hơn không?

### Bài B — Trọng số nghịch đảo khoảng cách

Ba láng giềng có nhãn và khoảng cách:

| Láng giềng | Nhãn | Khoảng cách |
| --- | --- | ---: |
| 1 | A | 2 |
| 2 | A | 3 |
| 3 | B | 1 |

1. Dự đoán với uniform voting.
2. Tính tổng trọng số từng lớp với \(w=1/d\).
3. Dự đoán với distance weighting.

### Bài C — KNN hồi quy có trọng số

Ba láng giềng có giá trị mục tiêu 10, 14, 20 và khoảng cách tương ứng 1, 2, 4.

1. Tính dự đoán uniform.
2. Tính dự đoán với \(w=1/d\).
3. Giải thích vì sao hai kết quả khác nhau.

### Bài D — Chọn metric và scaling

Một bộ dữ liệu có hai biến: thu nhập (đơn vị triệu đồng) và tỷ lệ chuyên cần (0–1). Một mô hình dùng Euclidean trên dữ liệu thô.

1. Vấn đề có thể xảy ra là gì?
2. Đề xuất một pipeline tiền xử lý.
3. Vì sao scaler phải được fit trong từng fold?

### Bài E — Mất cân bằng lớp

Trong 1.000 quan sát, 950 thuộc lớp 0 và 50 thuộc lớp 1. Một KNN đạt accuracy 95%, recall lớp 1 bằng 0.

1. Vì sao accuracy gây hiểu lầm?
2. Nêu ba metric nên xem thêm.
3. Distance weighting có chắc chắn cải thiện recall lớp 1 không?

### Bài F — Chọn \(k\) bằng CV

Kết quả CV cho một bài toán phân loại:

| \(k\) | Mean CV balanced accuracy | Standard deviation |
| ---: | ---: | ---: |
| 3 | 0,82 | 0,08 |
| 5 | 0,85 | 0,04 |
| 9 | 0,84 | 0,02 |
| 15 | 0,78 | 0,01 |

1. Cấu hình nào có mean cao nhất?
2. Nếu cần cân bằng hiệu năng và độ ổn định, nên thảo luận thêm điều gì?
3. Đã đủ để báo cáo hiệu năng cuối chưa?

### Bài G — Rò rỉ theo thực thể

Mỗi khách hàng có 20 giao dịch. Nhóm nghiên cứu chia ngẫu nhiên từng giao dịch vào train/test; KNN đạt AUC 0,98. Khi test trên khách hàng mới, AUC giảm còn 0,72.

1. Giải thích nguyên nhân có thể.
2. Nên dùng cách chia nào nếu mục tiêu là khách hàng mới?
3. Nếu mục tiêu là giao dịch mới của khách hàng cũ, thiết kế có thể khác thế nào?

### Bài H — Khoảng cách bằng 0

Một truy vấn có hai láng giềng ở khoảng cách 0, một nhãn A và một nhãn B; các láng giềng khác cách xa hơn.

1. Vì sao công thức \(1/d\) gặp vấn đề?
2. Một quy tắc xử lý exact match hợp lý là gì?
3. Cần điều tra gì nếu hai bản ghi trùng đặc trưng nhưng nhãn mâu thuẫn?

### Bài I — KNN hay Radius Neighbors?

Một ứng dụng cần dự đoán chất lượng dịch vụ trong phạm vi 500 m quanh một điểm. Ở vùng đông dân có hàng trăm điểm trong 500 m; vùng nông thôn có thể không có điểm nào.

1. Vì sao Radius Neighbors có thể phù hợp với yêu cầu?
2. Rủi ro khi không có láng giềng trong bán kính là gì?
3. KNN top-\(k\) có thể tạo ra khác biệt nào ở vùng thưa?

## 16. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. \(k=3\): A có 2/3 nên dự đoán A. \(k=5\): A có 2, B có 3 nên dự đoán B. \(k=7\): A có 3, B có 4 nên dự đoán B.
2. Khi phạm vi lân cận mở rộng, các điểm xa hơn làm thay đổi đa số. KNN nhạy với số láng giềng và phân bố cục bộ.
3. Không. Cần so sánh trên validation/CV và test độc lập; dùng nhiều điểm hơn không tự động tốt hơn.

**Bài B.**

1. Uniform: A có 2 phiếu, B có 1; dự đoán A.
2. \(W_A=1/2+1/3=5/6\approx0{,}833\); \(W_B=1/1=1\).
3. Distance weighting dự đoán B vì láng giềng B gần hơn và có tổng trọng số lớn hơn.

**Bài C.**

1. Uniform: \((10+14+20)/3=14{,}67\).
2. \(W=1+1/2+1/4=1{,}75\). Tử số \(10+7+5=22\), dự đoán \(22/1{,}75\approx12{,}57\).
3. Điểm có giá trị 10 gần nhất nên ảnh hưởng lớn hơn; trọng số giảm theo khoảng cách.

**Bài D.**

1. Thu nhập có thang đo lớn nên có thể chi phối Euclidean; tỷ lệ chuyên cần ít ảnh hưởng.
2. Chia train/test, rồi dùng Pipeline với imputer nếu cần, StandardScaler hoặc RobustScaler và KNeighborsClassifier/Regressor.
3. Fit scaler trên toàn bộ dữ liệu sẽ dùng thông tin phân phối từ validation/test, gây leakage. Pipeline fit riêng trong từng fold.

**Bài E.**

1. Luôn dự đoán lớp 0 đã đạt 95% accuracy nhưng bỏ sót toàn bộ lớp 1.
2. Có thể xem recall lớp 1, precision, F1, balanced accuracy, PR AUC và confusion matrix.
3. Không. Distance weighting ưu tiên điểm gần, không tự cân bằng lớp; cần đánh giá lại metric và cấu trúc láng giềng.

**Bài F.**

1. \(k=5\) có mean balanced accuracy cao nhất 0,85.
2. \(k=9\) thấp hơn một chút nhưng standard deviation nhỏ hơn; quyết định cần xét chi phí sai lầm, độ ổn định theo nhóm và mức chênh lệch thực tế.
3. Chưa. Cần chốt cấu hình rồi đánh giá trên test độc lập hoặc outer CV phù hợp.

**Bài G.**

1. Các giao dịch của cùng khách hàng ở cả train/test có thể rất giống nhau; KNN tìm được bản ghi gần của cùng người, làm điểm cao giả.
2. Dùng GroupShuffleSplit hoặc GroupKFold theo customer_id.
3. Nếu dự báo giao dịch mới của khách hàng đã biết, có thể dùng split theo thời gian, giữ lịch sử trước đó trong train và giao dịch tương lai trong test; không để dữ liệu tương lai lọt vào train.

**Bài H.**

1. \(1/0\) không xác định và có thể tạo trọng số vô hạn.
2. Nếu có khoảng cách 0, chỉ dùng các láng giềng khoảng cách 0 rồi kết hợp nhãn/giá trị của chúng theo quy tắc đã định.
3. Kiểm tra grain, bản ghi trùng, thiếu biến bối cảnh, nhãn thay đổi theo thời gian hoặc lỗi gán nhãn.

**Bài I.**

1. Bán kính 500 m có ý nghĩa trực tiếp với phạm vi dịch vụ; số láng giềng được phép thay đổi theo mật độ.
2. Có thể không có láng giềng, khiến dự đoán undefined; cần từ chối dự đoán hoặc quy trình fallback.
3. KNN top-\(k\) vẫn lấy đủ k điểm dù chúng ở rất xa, có thể tạo dự đoán từ các điểm không còn tương tự.

## 17. Ghi nhớ

- **\(k\)** điều khiển số láng giềng tham gia: nhỏ thường linh hoạt nhưng nhạy với nhiễu; lớn thường mượt hơn nhưng có thể làm mất cấu trúc cục bộ.
- **Uniform weighting** cho mọi láng giềng phiếu bằng nhau; **distance weighting** ưu tiên điểm gần hơn và có thể thay đổi kết quả dự đoán.
- Khoảng cách bằng 0 cần quy tắc exact match; dữ liệu trùng có nhãn mâu thuẫn cần được điều tra.
- \(k\), metric, scaling và weights cần được chọn cùng nhau bằng validation/CV phù hợp.
- Với dữ liệu mất cân bằng, không dựa vào accuracy đơn thuần; xem recall, precision, F1, balanced accuracy hoặc PR AUC theo mục tiêu.
- KNN nhạy với thang đo, biến phân loại, ngoại lệ, missing, tương quan và số chiều.
- Dùng pipeline để fit imputation, encoding, scaling và feature selection bên trong từng fold; giữ test độc lập.
- Với dữ liệu nhóm, thời gian hoặc không gian, split phải phản ánh cách mô hình được sử dụng để tránh leakage.
- KNN có chi phí lưu dữ liệu và truy vấn; cần cân nhắc KDTree, BallTree, brute force hoặc ANN theo số chiều và quy mô.
- Trong module **AI_MACHINE_LEARNING**, lựa chọn số láng giềng và trọng số theo khoảng cách là quyết định mô hình hóa cần được kiểm chứng bằng dữ liệu mới, phân tích sai số và mục tiêu triển khai.
