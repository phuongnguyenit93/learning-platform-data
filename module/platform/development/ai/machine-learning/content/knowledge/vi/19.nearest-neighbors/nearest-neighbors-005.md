# Ảnh hưởng của đặc trưng không liên quan và curse of dimensionality

Hãy tưởng tượng bạn xây dựng hệ thống tìm khách hàng tương tự bằng K-nearest neighbors (KNN). Mỗi khách hàng được mô tả bởi tuổi, thu nhập, số lần mua hàng và mức chi tiêu. Sau đó nhóm dữ liệu bổ sung thêm 80 cột ngẫu nhiên từ nhật ký kỹ thuật, mã nội bộ và các chỉ số không liên quan đến hành vi mua. Dù các cột mới không giúp dự đoán, chúng vẫn tham gia vào phép tính khoảng cách nếu được giữ trong vector đầu vào. Kết quả là những khách hàng gần nhau theo hành vi có thể trở nên xa nhau theo khoảng cách mà KNN sử dụng.

Đây là một biểu hiện của **curse of dimensionality (lời nguyền số chiều)**: khi số chiều tăng, không gian trở nên thưa hơn rất nhanh, các điểm lân cận gần nhất có thể vẫn ở rất xa, và khoảng cách giữa các điểm có xu hướng ít phân biệt hơn. KNN đặc biệt nhạy với vấn đề này vì thuật toán dựa trực tiếp vào lân cận và khoảng cách.

Bài học thuộc chương **Láng giềng gần nhất** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Hiểu ảnh hưởng của đặc trưng không liên quan giúp thiết kế không gian đo khoảng cách tốt hơn, giảm nhiễu và đánh giá KNN một cách đáng tin cậy.

Sau bài học, bạn có thể:

- Giải thích vì sao một đặc trưng không liên quan vẫn có thể làm sai lệch thứ tự láng giềng.
- Phân biệt ảnh hưởng của scale, đặc trưng dư thừa và đặc trưng nhiễu.
- Giải thích tính thưa của không gian và hiện tượng distance concentration.
- Hiểu vì sao KNN cần nhiều dữ liệu hơn khi số chiều tăng.
- Nhận biết khi nào chuẩn hóa không đủ và cần chọn đặc trưng hoặc giảm chiều.
- So sánh filter, wrapper, embedded feature selection và metric learning.
- Đặt chọn đặc trưng bên trong pipeline/cross-validation để tránh data leakage.
- Đánh giá tác động bằng validation, độ ổn định và hiệu năng trên test độc lập.

## 1. KNN dựa vào khoảng cách như thế nào?

K-nearest neighbors dự đoán cho một điểm truy vấn bằng cách tìm K quan sát gần nhất trong dữ liệu huấn luyện. Với phân loại, thuật toán thường lấy đa số nhãn hoặc bỏ phiếu có trọng số; với hồi quy, thuật toán lấy trung bình hoặc trung bình có trọng số của các mục tiêu lân cận.

Với khoảng cách Euclidean:

$$
d(x,x_i)=\sqrt{\sum_{j=1}^{p}(x_j-x_{ij})^2},
$$

trong đó:

- x là điểm truy vấn.
- x_i là một quan sát trong tập train.
- p là số đặc trưng (số chiều).
- j là chỉ số của một đặc trưng.

Mỗi chiều đóng góp một số hạng không âm vào bình phương khoảng cách. Nếu thêm một đặc trưng biến thiên, số hạng mới cũng được cộng vào:

$$
d^2_{\mathrm{new}}(x,x_i)
=d^2_{\mathrm{old}}(x,x_i)+(x_{p+1}-x_{i,p+1})^2.
$$

Vì vậy, đặc trưng mới có thể làm thay đổi khoảng cách và thứ tự các láng giềng. Một cột hằng có cùng giá trị ở mọi quan sát đóng góp 0 và không làm thay đổi khoảng cách; một cột ngẫu nhiên hoặc không liên quan nhưng có biến thiên thì vẫn đóng góp.

### 1.1. Ví dụ hai chiều

Giả sử hai khách hàng A và B có hai đặc trưng liên quan:

| Khách hàng | Số lần mua | Chi tiêu chuẩn hóa |
| --- | ---: | ---: |
| Truy vấn Q | 5 | 0,4 |
| A | 6 | 0,5 |
| B | 5 | 0,8 |

Khoảng cách từ Q:

$$
d(Q,A)=\sqrt{(5-6)^2+(0,4-0,5)^2}
\approx1,005,
$$

$$
d(Q,B)=\sqrt{(5-5)^2+(0,4-0,8)^2}=0,4.
$$

Trong hai chiều này, B gần Q hơn.

Giờ thêm một đặc trưng kỹ thuật không liên quan:

| Điểm | Giá trị cột kỹ thuật |
| --- | ---: |
| Q | 0 |
| A | 0 |
| B | 10 |

Khoảng cách mới:

$$
d'(Q,A)\approx1,005,\qquad
d'(Q,B)=\sqrt{0,4^2+10^2}\approx10,008.
$$

Thứ tự bị đảo: A trở thành láng giềng gần hơn dù cột mới không mang thông tin về hành vi khách hàng. KNN không biết cột đó “vô nghĩa”; thuật toán chỉ thực hiện phép tính trên các tọa độ được cung cấp.

## 2. Đặc trưng không liên quan làm nhiễu khoảng cách

Một đặc trưng không liên quan (irrelevant feature) không chứa thông tin hữu ích cho mục tiêu dự đoán trong bối cảnh đang xét. Nếu đặc trưng đó biến thiên giữa các quan sát, nó có thể làm tăng khoảng cách giữa các điểm.

### 2.1. Tác động lên bình phương khoảng cách

Với Euclidean:

$$
d^2(x,x_i)=\sum_{j=1}^{p}(x_j-x_{ij})^2.
$$

Giả sử có r đặc trưng liên quan và m đặc trưng nhiễu độc lập. Khi đó:

$$
d^2=d^2_{\mathrm{signal}}+d^2_{\mathrm{noise}}.
$$

Nếu các đặc trưng nhiễu có phương sai và scale tương đương nhau, tổng phần nhiễu có thể chiếm tỷ trọng lớn khi m tăng. Tín hiệu phân biệt giữa các quan sát bị lẫn trong nhiều đóng góp ngẫu nhiên.

### 2.2. Minh họa bằng biến chuẩn hóa độc lập

Giả sử mỗi đặc trưng nhiễu của hai quan sát độc lập có phân phối chuẩn chuẩn hóa:

$$
X_j,X'_j\sim\mathcal N(0,1).
$$

Hiệu hai giá trị có phân phối:

$$
X_j-X'_j\sim\mathcal N(0,2).
$$

Vì vậy:

$$
\mathbb E[(X_j-X'_j)^2]=2,
\qquad
\operatorname{Var}((X_j-X'_j)^2)=8.
$$

Với m chiều nhiễu độc lập:

$$
\mathbb E[d^2_{\mathrm{noise}}]=2m,
\qquad
\operatorname{Var}(d^2_{\mathrm{noise}})=8m.
$$

Độ lệch chuẩn của tổng bình phương khoảng cách là \(\sqrt{8m}\), trong khi trung bình tăng theo m. Hệ số biến thiên:

$$
CV=\frac{\sqrt{8m}}{2m}
=\sqrt{\frac{2}{m}}.
$$

Khi m tăng, phần bình phương khoảng cách do nhiễu có trung bình lớn hơn nhưng biến động tương đối nhỏ hơn. Các cặp quan sát vì thế có thể có phần khoảng cách nhiễu gần giống nhau; phần tín hiệu hữu ích trở nên khó chi phối thứ tự láng giềng.

Đây là minh họa với giả định độc lập và phân phối chuẩn. Dữ liệu thực có thể lệch, tương quan hoặc có cấu trúc khác; điều quan trọng là **đặc trưng không liên quan vẫn có thể làm thay đổi metric**, chứ không phải mọi tập dữ liệu đều tuân theo chính xác các con số trên.

### 2.3. Đặc trưng dư thừa cũng gây vấn đề

Hai đặc trưng dư thừa (redundant features) có thể cùng đo một tín hiệu:

- `monthly_spend` và `total_spend_30d` có thể gần như trùng nhau.
- Chiều cao tính bằng cm và chiều cao tính bằng m là hai cách biểu diễn cùng đại lượng.
- Nhiều biến one-hot có thể cùng mã hóa một nhóm thông tin.

Nếu hai cột gần như giống nhau cùng tham gia Euclidean, tín hiệu đó bị tính nhiều lần. Một nhóm đặc trưng có nhiều cột hơn có thể chi phối khoảng cách chỉ vì cách biểu diễn, dù không mang nhiều thông tin độc lập hơn.

Đặc trưng dư thừa khác với đặc trưng nhiễu: chúng có thể liên quan đến mục tiêu, nhưng lặp lại thông tin. Cần xem cả **relevance (liên quan đến mục tiêu)** và **redundancy (trùng lặp với đặc trưng khác)**.

## 3. Scale và tính phù hợp của metric

Đặc trưng không liên quan và đặc trưng có scale lớn là hai vấn đề khác nhau.

### 3.1. Scale lớn có thể lấn át các cột khác

Giả sử:

- Tuổi nằm trong khoảng 18–80.
- Thu nhập nằm trong khoảng 5–500 triệu đồng.
- Số lần mua nằm trong khoảng 0–20.

Nếu dùng Euclidean trực tiếp, chênh lệch thu nhập hàng trăm đơn vị có thể lấn át chênh lệch tuổi hoặc số lần mua. KNN sẽ ưu tiên cột có scale lớn dù nó không nhất thiết quan trọng hơn.

### 3.2. Chuẩn hóa giúp cân bằng đơn vị, không xóa nhiễu

StandardScaler:

$$
z_j=\frac{x_j-\mu_j}{s_j}.
$$

Min-Max scaling:

$$
x'_j=\frac{x_j-\min(x_j)}
{\max(x_j)-\min(x_j)}.
$$

Các phép biến đổi này giúp đưa cột về thang đo so sánh được. Tuy nhiên, nếu một cột ngẫu nhiên được chuẩn hóa về mean 0 và standard deviation 1, nó vẫn biến thiên và vẫn đóng góp vào khoảng cách.

**Chuẩn hóa giải quyết khác biệt đơn vị; chọn đặc trưng giải quyết câu hỏi cột nào nên tham gia vào metric.** Hai bước có thể cần kết hợp.

### 3.3. Ngoại lệ và scaler

StandardScaler nhạy với ngoại lệ vì mean và standard deviation có thể bị kéo lệch. RobustScaler dùng median và IQR nên có thể ổn định hơn với một số phân phối lệch:

$$
x'_j=\frac{x_j-\operatorname{median}(x_j)}{IQR(x_j)}.
$$

RobustScaler vẫn không xác định cột có liên quan hay không, và không loại bỏ ngoại lệ. Cần kiểm tra phân phối, nguồn dữ liệu và ý nghĩa nghiệp vụ.

### 3.4. Biến phân loại trong khoảng cách

KNN cần biểu diễn số để tính khoảng cách. One-hot encoding biến một danh mục thành nhiều cột nhị phân. Với Euclidean, hai mức khác nhau thường cách nhau \(\sqrt 2\) trong nhóm cột one-hot, nhưng một biến có hàng chục mức có thể tạo ra nhiều chiều và ảnh hưởng đến tổng khoảng cách.

Mã hóa thứ bậc bằng số nguyên có thể tạo ra khoảng cách giả. Ví dụ gán north=0, central=1, south=2 khiến metric xem north gần central hơn south, dù vùng địa lý không có cấu trúc khoảng cách đó.

Với dữ liệu hỗn hợp, có thể cân nhắc:

- Hamming distance cho vector nhị phân/danh mục đã mã hóa phù hợp.
- Gower distance cho dữ liệu có cả số, danh mục và thứ bậc.
- Metric hoặc trọng số theo miền nghiệp vụ.

Không có metric tốt nhất cho mọi dữ liệu; phải xác định thế nào là “tương tự” theo mục tiêu thực tế.

## 4. Curse of dimensionality là gì?

Curse of dimensionality mô tả một nhóm hiện tượng phát sinh khi số chiều tăng:

1. Không gian tăng thể tích rất nhanh.
2. Dữ liệu trở nên thưa nếu số mẫu không tăng tương ứng.
3. Một vùng lân cận nhỏ chiếm tỷ lệ rất nhỏ của không gian.
4. Muốn tìm đủ láng giềng trong một vùng gần, cần nhiều mẫu hơn.
5. Khoảng cách giữa các điểm có thể tập trung vào một dải hẹp, làm “gần” và “xa” kém phân biệt.

Đây không chỉ là vấn đề bộ nhớ hoặc số cột. Nó ảnh hưởng đến ý nghĩa thống kê của khái niệm lân cận.

### 4.1. Thể tích tăng theo số chiều

Xét khối lập phương đơn vị trong d chiều. Một vùng con có cạnh s theo mỗi chiều chiếm tỷ lệ thể tích:

$$
V_{\mathrm{fraction}}=s^d.
$$

Nếu muốn vùng đó chứa 1% thể tích:

$$
s=0,01^{1/d}.
$$

| Số chiều d | Cạnh s để chiếm 1% thể tích |
| ---: | ---: |
| 2 | 0,100 |
| 10 | 0,631 |
| 50 | 0,912 |

Trong 2 chiều, một ô có cạnh bằng 10% mỗi chiều đã chiếm 1% diện tích. Trong 50 chiều, để chiếm 1% thể tích, ô phải trải dài hơn 91% phạm vi của từng chiều. Vì vậy một “vùng nhỏ” theo trực giác 2D không còn nhỏ trong không gian nhiều chiều.

Đây là phép minh họa hình học với dữ liệu phân bố đều trong khối lập phương; dữ liệu thực có thể chỉ nằm trên một phần không gian.

### 4.2. Số mẫu cần thiết tăng nhanh

Nếu muốn có đủ láng giềng trong một vùng cục bộ chiếm tỷ lệ q của không gian, số mẫu kỳ vọng nằm trong vùng xấp xỉ nq khi có n mẫu độc lập theo phân phối đều. Khi q rất nhỏ, cần n lớn để có đủ quan sát.

Ví dụ, nếu vùng lân cận chỉ chiếm 0,1% khối lượng dữ liệu, cần hàng nghìn mẫu chỉ để kỳ vọng có vài điểm trong vùng đó. Khi số chiều tăng, một bán kính cố định thường bao phủ tỷ lệ khối lượng ngày càng nhỏ (tùy phân phối và metric).

Do đó, KNN với số mẫu cố định thường gặp tình trạng láng giềng gần nhất vẫn xa trong không gian nhiều chiều. Tăng K có thể làm dự đoán ổn định hơn nhưng cũng mở rộng vùng lân cận và làm mất tính cục bộ.

### 4.3. Distance concentration

Trong không gian nhiều chiều, khoảng cách giữa các cặp điểm có thể trở nên tương đối giống nhau. Một cách nhìn là hệ số biến thiên của **bình phương khoảng cách** giảm khi cộng nhiều thành phần độc lập, như phép tính ở mục 2.2.

Khi khoảng cách gần nhất và xa nhất ít khác nhau theo tỷ lệ, việc chọn “K điểm gần nhất” không còn tạo ra một nhóm lân cận có ý nghĩa rõ ràng. Các láng giềng được chọn có thể không gần theo nghĩa nghiệp vụ, dù vẫn đứng đầu bảng xếp hạng khoảng cách.

Hiện tượng này phụ thuộc phân phối, chuẩn hóa, metric và cách số chiều tăng. Không phải mọi không gian nhiều chiều đều có cùng mức concentration, nhưng đây là rủi ro quan trọng với metric dựa trên khoảng cách.

## 5. Vì sao KNN nhạy với số chiều hơn một số mô hình khác?

KNN là phương pháp instance-based: nó giữ các quan sát train và dự đoán dựa trên những điểm gần truy vấn. Nó không học một hàm tham số gọn để tự bỏ qua cột không hữu ích.

Nếu một đặc trưng không liên quan được đưa vào:

- Khoảng cách giữa truy vấn và các điểm train thay đổi.
- Thứ tự láng giềng có thể thay đổi.
- Các điểm cùng nhãn có thể không còn gần nhau theo metric mới.
- Những điểm khác nhãn có thể trở thành láng giềng.

Với một mô hình tuyến tính có regularization, thuật toán có thể học hệ số nhỏ cho một số cột nhiễu (nếu dữ liệu đủ và giả định phù hợp). KNN cơ bản không tự học trọng số đặc trưng theo cách đó; mọi cột được dùng trong metric trừ khi ta chọn bỏ hoặc gán trọng số riêng.

Điều này không có nghĩa KNN luôn kém trong dữ liệu nhiều chiều. Nếu dữ liệu có cấu trúc, số mẫu đủ lớn, metric phù hợp và tín hiệu tập trung ở một không gian con, KNN vẫn có thể hoạt động tốt. Vấn đề là phải kiểm tra điều đó bằng dữ liệu validation.

## 6. Ambient dimension và intrinsic dimension

**Ambient dimension** là số cột được biểu diễn trong dữ liệu. **Intrinsic dimension** là số bậc tự do hoặc số chiều hiệu dụng cần thiết để mô tả cấu trúc dữ liệu.

Ví dụ ảnh có hàng nghìn pixel, nhưng các ảnh trong một miền hẹp có thể thay đổi theo ít yếu tố chính như góc nhìn, ánh sáng và tư thế. Khi đó số chiều hiệu dụng có thể thấp hơn rất nhiều số pixel.

Nếu dữ liệu nằm gần một manifold có số chiều nội tại thấp, giảm nhiễu hoặc tìm biểu diễn phù hợp có thể khôi phục cấu trúc lân cận. Tuy nhiên:

- Không thể giả định dữ liệu chắc chắn có manifold đơn giản.
- Phép giảm chiều có thể làm mất tín hiệu mục tiêu.
- PCA giữ phương sai lớn, không nhất thiết giữ thông tin dự đoán.
- Cần kiểm tra khoảng cách và hiệu năng sau biến đổi.

Điều quan trọng là phân biệt “nhiều cột” với “nhiều chiều thông tin độc lập có ích”.

## 7. Nhận biết vấn đề trong dữ liệu và mô hình

Không có một ngưỡng số chiều cố định để kết luận KNN thất bại. Hãy tìm bằng chứng từ dữ liệu và đánh giá.

### 7.1. Dấu hiệu cần kiểm tra

- Hiệu năng validation giảm khi thêm nhóm đặc trưng mới.
- KNN nhạy mạnh với việc thay seed hoặc mẫu train.
- Khoảng cách láng giềng gần nhất không nhỏ hơn nhiều so với khoảng cách của các điểm ngẫu nhiên.
- Các láng giềng có nhãn rất khác nhau dù truy vấn có vẻ gần theo nghiệp vụ.
- Tăng số chiều làm kết quả xấu đi dù đã scale.
- Số chiều tăng nhưng số mẫu giữ nguyên.
- Một vài nhóm cột có số lượng lớn hoặc scale lớn chi phối khoảng cách.

### 7.2. Kiểm tra khoảng cách gần nhất

Có thể xem phân phối khoảng cách tới láng giềng gần nhất và so sánh giữa các cấu hình:

- Tất cả đặc trưng.
- Chỉ nhóm đặc trưng có ý nghĩa nghiệp vụ.
- Sau feature selection.
- Sau PCA hoặc embedding.

Nếu khoảng cách gần nhất tăng rõ và phân phối khoảng cách gần/xa trở nên gần nhau, đó là dấu hiệu metric đang kém phân biệt. Nhưng khoảng cách tuyệt đối phụ thuộc scale và metric; nên so sánh trong cùng quy trình tiền xử lý.

### 7.3. Kiểm tra độ ổn định của láng giềng

Lấy một số truy vấn cố định và ghi lại danh sách láng giềng qua các lần:

- Thay đổi tập train hoặc seed.
- Bỏ một nhóm cột.
- Thay metric.
- Thay số láng giềng K.

Nếu danh sách láng giềng thay đổi rất mạnh và dự đoán cũng thay đổi, metric có thể đang dựa vào tín hiệu không ổn định.

## 8. Chọn đặc trưng để cải thiện KNN

Feature selection tìm tập con đặc trưng phù hợp hơn cho mục tiêu và metric.

### 8.1. Loại cột không có biến thiên hoặc không hợp lệ

Các cột hằng, ID thuần túy hoặc cột được tạo sau thời điểm dự đoán thường không nên đưa vào metric:

- Cột hằng không đóng góp thông tin phân biệt.
- ID có thể tạo khoảng cách số giả dù chỉ là mã định danh.
- Cột hậu nghiệm có thể gây leakage.
- Cột kỹ thuật hoặc log không liên quan có thể thêm nhiễu.

`VarianceThreshold` có thể loại cột có phương sai bằng 0 hoặc rất thấp theo ngưỡng đã đặt. Nhưng phương sai thấp không đồng nghĩa không liên quan: một biến hiếm có thể rất quan trọng cho lớp dương hiếm.

### 8.2. Filter methods

Filter method xếp hạng từng đặc trưng bằng tiêu chí thống kê/thông tin trước khi fit KNN:

- Tương quan hoặc kiểm định phù hợp với loại biến.
- ANOVA F cho đặc trưng số với mục tiêu phân loại theo giả định của kiểm định.
- Mutual information để đo mức phụ thuộc, kể cả một số quan hệ phi tuyến.
- Chi-square cho đặc trưng không âm phù hợp với nhãn phân loại.

Filter nhanh, nhưng điểm đơn biến có thể bỏ sót tương tác và có thể giữ nhiều biến dư thừa. MI cao không bảo đảm một cột hữu ích sau khi đã biết các cột khác.

### 8.3. Wrapper methods

Wrapper đánh giá các tập đặc trưng bằng hiệu năng của mô hình:

- Forward selection: thêm dần đặc trưng.
- Backward elimination: bỏ dần đặc trưng.
- Recursive feature elimination: lặp lại việc loại biến theo một estimator.

Với KNN, có thể đánh giá một số tập con bằng cross-validation. Wrapper phản ánh trực tiếp metric và mô hình hơn nhưng có thể tốn kém khi số cột lớn, vì phải thử nhiều tập đặc trưng.

### 8.4. Embedded methods

Embedded methods chọn đặc trưng trong quá trình fit một mô hình có cơ chế regularization hoặc feature importance, ví dụ L1 logistic regression hoặc mô hình cây. Có thể dùng một mô hình khác để sàng lọc rồi đưa các cột được chọn vào KNN.

Điểm cần nhớ: bộ chọn và KNN là hai thành phần khác nhau. Việc một mô hình tuyến tính chọn biến tốt không bảo đảm tập biến đó tối ưu cho KNN; hãy xác nhận lại bằng metric KNN trên validation.

### 8.5. Relevance và redundancy

Một tập đặc trưng tốt nên vừa liên quan đến mục tiêu vừa hạn chế trùng lặp. Ví dụ:

- `monthly_spend` và `total_spend_30d` có thể rất tương quan.
- `order_count` và `average_order_value` có thể bổ sung thông tin khác nhau dù cùng tạo nên tổng chi tiêu.
- Một nhóm 30 cột one-hot có thể vô tình chi phối khoảng cách hơn nhóm 3 cột số.

Có thể kết hợp xếp hạng relevance với nhóm tương quan, mRMR (minimum redundancy maximum relevance), hoặc đánh giá từng nhóm theo CV. Không nên loại biến chỉ vì tương quan cao nếu phần thông tin riêng của nó vẫn có ích.

## 9. Giảm chiều: PCA và các lựa chọn khác

Feature selection giữ một số cột gốc; dimensionality reduction tạo biểu diễn mới có ít chiều hơn.

### 9.1. PCA

Principal Component Analysis (PCA) tìm các trục trực giao giải thích phương sai lớn của X. Sau đó có thể chiếu dữ liệu lên một số thành phần chính:

$$
Z=(X-\bar X)W_k,
$$

trong đó \(\bar X\) là vector trung bình của các cột được fit trên train và W_k chứa k thành phần chính được giữ lại. PCA trong scikit-learn tự center dữ liệu; nếu các cột có đơn vị rất khác nhau, thường cần đặt scaler trước PCA trong cùng pipeline.

Ưu điểm:

- Giảm số chiều.
- Có thể gộp các biến tương quan.
- Giảm nhiễu nếu nhiễu nằm ở các hướng phương sai thấp.

Giới hạn:

- PCA không dùng nhãn y khi tìm hướng chiếu.
- Phương sai lớn không đồng nghĩa thông tin dự đoán lớn.
- Một hướng phương sai thấp vẫn có thể phân biệt lớp rất tốt.
- Thành phần chính khó diễn giải theo đơn vị nghiệp vụ.

### 9.2. Feature selection và PCA không thay thế nhau

Nếu cần giải thích cột nào hữu ích, feature selection dễ diễn giải hơn. Nếu nhiều cột tương quan và mục tiêu là tạo biểu diễn gọn, PCA có thể hữu ích. Có thể thử cả hai trong validation, nhưng mọi bước fit PCA phải nằm trong pipeline.

### 9.3. Các biểu diễn khác

Một số bài toán có thể dùng embedding học được hoặc manifold learning để tạo biểu diễn khoảng cách phù hợp. Tuy nhiên, biểu diễn đó cần được học chỉ trên train trong quy trình đánh giá; không dùng toàn bộ dữ liệu trước khi chia tập nếu phép học biểu diễn sử dụng thống kê của dữ liệu.

## 10. Chọn metric và trọng số đặc trưng

Không gian nhiều chiều không chỉ phụ thuộc cột nào được giữ mà còn phụ thuộc cách đo khoảng cách.

### 10.1. Weighted Euclidean distance

Có thể gán trọng số cho từng đặc trưng:

$$
d_w(x,x_i)=
\sqrt{\sum_{j=1}^{p}w_j(x_j-x_{ij})^2},
\qquad w_j\ge0.
$$

Nếu w_j=0, đặc trưng j không tham gia metric. Nếu w_j lớn, chênh lệch ở chiều đó ảnh hưởng mạnh hơn.

Trọng số nên được chọn theo validation hoặc học bằng metric learning với quy trình phù hợp. Không nên tùy ý tăng trọng số của cột chỉ vì nó có tương quan cao với mục tiêu trên toàn bộ dữ liệu.

### 10.2. Mahalanobis distance

Mahalanobis distance xét cấu trúc hiệp phương sai:

$$
d_M(x,x_i)=
\sqrt{(x-x_i)^T\Sigma^{-1}(x-x_i)}.
$$

Metric này có thể giảm việc đếm lặp thông tin từ các biến tương quan, nếu ma trận hiệp phương sai được ước lượng ổn định. Trong số chiều lớn hơn số mẫu hoặc khi biến rất đồng tuyến, ma trận covariance có thể suy biến; cần regularization hoặc ước lượng phù hợp. Nếu học metric có giám sát, phải tránh leakage.

### 10.3. Chọn K không sửa được metric xấu

K nhỏ thường nhạy với nhiễu và mẫu cục bộ; K lớn làm dự đoán mượt hơn nhưng có thể trộn các vùng khác lớp. Điều chỉnh K có thể giảm variance hoặc bias, nhưng không tự loại bỏ đặc trưng không liên quan. Hãy xem đồng thời:

- Số đặc trưng.
- Scale và metric.
- K và cách weighting láng giềng.
- Chất lượng dữ liệu.
- Hiệu năng validation.

## 11. Thực hành scikit-learn: so sánh KNN trước và sau chọn đặc trưng

Ví dụ dùng dữ liệu phân loại tổng hợp gồm 50 đặc trưng số, trong đó có 3 đặc trưng informative, 5 đặc trưng redundant và phần còn lại là noise. Mục tiêu là quan sát cách chọn đặc trưng trong pipeline; đây không phải kết quả benchmark cho dữ liệu thực.

### 11.1. Tạo dữ liệu và chia train/test

```python
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X_array, y = make_classification(
    n_samples=3000,
    n_features=50,
    n_informative=3,
    n_redundant=5,
    n_repeated=0,
    n_classes=2,
    random_state=42,
    shuffle=False,
)

feature_names = [f"feature_{i}" for i in range(X_array.shape[1])]
X = pd.DataFrame(X_array, columns=feature_names)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)
```

Với `shuffle=False` trong hàm tạo dữ liệu, các cột informative và redundant được đặt trước các cột noise theo cấu hình generator. Trong bài thực tế, không được dựa vào thứ tự cột để chọn biến; hãy dùng quy trình học từ train.

### 11.2. Pipeline KNN có chọn đặc trưng

```python
from functools import partial

from sklearn.feature_selection import SelectKBest, mutual_info_classif
from sklearn.impute import SimpleImputer
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
    ("select", SelectKBest(
        score_func=partial(mutual_info_classif, random_state=42),
        k=10,
    )),
    ("knn", KNeighborsClassifier(
        n_neighbors=11,
        weights="distance",
        metric="minkowski",
        p=2,
    )),
])
```

Ở đây:

- Imputer và scaler được fit trên phần train của mỗi fold.
- Mutual information chấm điểm từng đặc trưng với nhãn phân loại.
- `SelectKBest` giữ 10 cột có điểm MI cao nhất.
- KNN dùng Euclidean distance vì `metric="minkowski"` và `p=2`.
- `weights="distance"` cho láng giềng gần hơn ảnh hưởng lớn hơn khi bỏ phiếu.

MI đơn biến không tự loại hết đặc trưng dư thừa và có thể bỏ sót tương tác. Giá trị k=10 chỉ là ví dụ; cần chọn bằng validation.

### 11.3. Tìm số đặc trưng và K bằng cross-validation

```python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid={
        "select__k": [3, 5, 8, 15, "all"],
        "knn__n_neighbors": [5, 11, 21],
    },
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train, y_train)
print("Best parameters:", search.best_params_)
print("Best CV ROC AUC:", search.best_score_)
```

Vì selector nằm trong pipeline, mỗi fold chỉ học điểm MI và chọn cột từ phần train của fold đó. Nếu tính MI trên toàn bộ dữ liệu rồi mới cross-validate KNN, thông tin nhãn của validation đã tham gia lựa chọn đặc trưng và kết quả CV bị lạc quan.

### 11.4. So sánh với baseline dùng tất cả đặc trưng

Để biết bước chọn đặc trưng có thực sự giúp ích, hãy tune một baseline KNN dùng toàn bộ cột với cùng các fold và metric:

```python
baseline_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
    ("knn", KNeighborsClassifier(
        weights="distance",
        metric="minkowski",
        p=2,
    )),
])

baseline_search = GridSearchCV(
    estimator=baseline_pipeline,
    param_grid={"knn__n_neighbors": [5, 11, 21]},
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
)

baseline_search.fit(X_train, y_train)

print("Baseline CV ROC AUC:", baseline_search.best_score_)
print("Selected-feature CV ROC AUC:", search.best_score_)
```

### 11.5. Đánh giá hai cấu hình trên test độc lập

Sau khi chốt cả hai cấu hình bằng CV trên train, có thể so sánh chúng trên cùng test độc lập:

```python
from sklearn.metrics import roc_auc_score

best_model = search.best_estimator_
for name, fitted_model in [
    ("all_features", baseline_search.best_estimator_),
    ("selected_features", best_model),
]:
    positive_index = list(fitted_model.classes_).index(1)
    probability = fitted_model.predict_proba(X_test)[:, positive_index]
    print(name, roc_auc_score(y_test, probability))
```

Test chỉ được dùng sau khi đã chốt cả hai quy trình bằng CV. Không chọn lại cấu hình dựa trên test. Nếu test cho thấy một cấu hình tốt hơn, kết quả đó là báo cáo so sánh cuối; mọi thay đổi tiếp theo cần một tập đánh giá mới hoặc quy trình nested CV.

### 11.6. Xem những đặc trưng được giữ

```python
selected_mask = best_model.named_steps["select"].get_support()
selected_features = X_train.columns[selected_mask].tolist()
print(selected_features)
```

Danh sách này cho biết các cột được chọn khi fit best model trên toàn bộ train sau khi tìm siêu tham số. Nó không chứng minh từng cột đều có quan hệ nhân quả hay luôn ổn định ở dữ liệu mới. Có thể lặp CV hoặc bootstrap trên train để kiểm tra tần suất được chọn.

## 12. So sánh các cấu hình để xác định nguồn cải thiện

Khi thử chọn đặc trưng, cần so sánh với baseline KNN dùng tất cả đặc trưng trong cùng thiết kế đánh giá.

Một bảng thử nghiệm nên ghi:

| Cấu hình | Đặc trưng | Metric | K | ROC AUC / metric mục tiêu |
| --- | --- | --- | ---: | ---: |
| Baseline | Tất cả cột hợp lệ | Euclidean | Tối ưu trong CV | Đo trên CV |
| Filter | Top-k theo MI | Euclidean | Tối ưu trong CV | Đo trên CV |
| Filter + redundancy | MI và giảm cột tương quan | Euclidean | Tối ưu trong CV | Đo trên CV |
| PCA | k thành phần chính | Euclidean | Tối ưu trong CV | Đo trên CV |
| Metric có trọng số | Cột/weight học từ train | Weighted distance | Tối ưu trong CV | Đo trên CV |

Để kết luận chọn đặc trưng có ích:

- Giữ cùng cách chia fold và metric đánh giá.
- Tính trung bình và độ biến thiên giữa các fold.
- So sánh số chiều và chi phí dự đoán.
- Xem hiệu năng theo lớp, không chỉ một metric tổng.
- Kiểm tra trên test độc lập sau khi chốt cấu hình.

Nếu điểm tăng rất nhỏ so với độ biến thiên CV, chưa đủ bằng chứng để nói lựa chọn đặc trưng cải thiện ổn định. Nếu điểm tăng nhưng mất nhiều đặc trưng có ý nghĩa nghiệp vụ, cần xem cả chi phí duy trì và giải thích.

## 13. Các giới hạn và bẫy thường gặp

### 13.1. Chọn biến theo toàn bộ dữ liệu

Tính correlation, MI hoặc p-value trên cả train và test trước khi chia tập làm rò rỉ thông tin. Luôn fit bước chọn đặc trưng trong pipeline/cross-validation.

### 13.2. Chọn biến chỉ bằng phương sai

Biến ít biến thiên có thể chứa tín hiệu quan trọng cho một nhóm nhỏ. `VarianceThreshold` chỉ kiểm tra phương sai, không kiểm tra relevance với y. Cần cân nhắc prevalence, chi phí sai lầm và mục tiêu.

### 13.3. Dùng PCA rồi giả định đã loại noise

PCA giữ phương sai của X, không tối ưu trực tiếp cho nhãn. Một hướng noise có variance lớn vẫn có thể được giữ; một hướng tín hiệu có variance nhỏ có thể bị bỏ.

### 13.4. MI đơn biến bỏ sót tương tác

Hai biến có thể chỉ hữu ích khi kết hợp. Ví dụ XOR: mỗi biến riêng lẻ không cung cấp thông tin về nhãn, nhưng cặp biến xác định nhãn. Nếu filter đơn biến loại cả hai, KNN không thể khai thác tương tác đó.

### 13.5. Chỉ chuẩn hóa rồi giữ tất cả cột

StandardScaler đưa các cột về scale tương tự, nhưng một cột nhiễu chuẩn hóa vẫn góp vào khoảng cách. Scaling không thay thế feature selection.

### 13.6. Chọn quá ít đặc trưng

Loại nhiều cột có thể làm mất tín hiệu bổ sung hoặc tương tác. Không đặt k theo cảm tính; thử nhiều k trong CV và xem độ ổn định.

### 13.7. Dữ liệu hỗn hợp và khoảng cách giả

One-hot nhiều mức, ordinal encoding sai, missing value và cột ID có thể làm metric phản ánh cách mã hóa thay vì sự tương tự thực. Xem schema và định nghĩa khoảng cách trước khi huấn luyện.

## 14. Quy trình thực tế để xử lý curse of dimensionality

1. **Xác định mục tiêu và thời điểm dự đoán:** loại bỏ cột hậu nghiệm, ID không có ý nghĩa và thông tin không sẵn có lúc inference.
2. **Kiểm tra dữ liệu:** dtype, missingness, phương sai, ngoại lệ, cột hằng và nhóm biến trùng lặp.
3. **Định nghĩa metric:** xác định scale, loại biến và ý nghĩa “gần nhau” theo nghiệp vụ.
4. **Tạo baseline KNN:** dùng preprocessing hợp lý, ghi K, metric, weighting và hiệu năng.
5. **Sàng lọc đặc trưng:** dùng filter hoặc domain knowledge trên train; kiểm tra cả relevance và redundancy.
6. **Thử giảm chiều/metric:** so sánh feature selection, PCA hoặc metric có trọng số trong CV.
7. **Tune đồng thời k và K:** đặt selector trong pipeline, dùng split phản ánh nhóm/thời gian nếu cần.
8. **Đánh giá độ ổn định:** xem biến được chọn, danh sách láng giềng và metric qua folds.
9. **Đánh giá test:** chỉ dùng test sau khi đã chốt quy trình.
10. **Theo dõi khi triển khai:** drift đặc trưng, khoảng cách láng giềng, độ tin cậy dự đoán và chi phí truy vấn.

### 14.1. Checklist trước khi dùng KNN trong nhiều chiều

- Các cột có đơn vị và scale hợp lý?
- Có cột ID, timestamp thô hoặc biến hậu nghiệm không?
- Có đặc trưng nhiễu hoặc nhóm cột trùng lặp?
- One-hot/ordinal encoding có tạo khoảng cách hợp lý?
- Khoảng cách gần nhất có thực sự gần theo miền nghiệp vụ?
- Feature selection có được fit bên trong từng fold?
- K và số đặc trưng được chọn trên validation/CV?
- Có test độc lập để đánh giá cuối?
- Kết quả có ổn định khi đổi mẫu hoặc giai đoạn?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Đặc trưng nhiễu làm đảo láng giềng.** Một truy vấn Q có khoảng cách đến A là 1,0 và đến B là 0,4 trên các đặc trưng liên quan. Thêm một cột không liên quan có Q=0, A=0, B=10. Tính khoảng cách mới và xác định láng giềng gần hơn.

**Bài 2 — Số chiều và thể tích.** Một vùng con trong khối lập phương d chiều có cạnh s theo mỗi chiều. Nếu muốn vùng chiếm 1% thể tích, hãy tính s khi d=2 và d=10. Nhận xét.

**Bài 3 — Nhiễu chuẩn hóa.** Mỗi chiều nhiễu độc lập có hai giá trị của hai quan sát lấy từ N(0,1). Kỳ vọng bình phương hiệu ở một chiều là bao nhiêu? Với 20 chiều nhiễu, kỳ vọng tổng bình phương khoảng cách nhiễu là bao nhiêu?

**Bài 4 — Scale và relevance.** Vì sao StandardScaler không loại bỏ tác động của một đặc trưng ngẫu nhiên? Nêu một bước xử lý bổ sung.

**Bài 5 — Dư thừa.** Hai cột có tương quan gần 1 và cùng đo chi tiêu. Vì sao giữ cả hai có thể làm chi tiêu được tính trọng số quá lớn trong Euclidean distance? Nêu hai cách xử lý.

**Bài 6 — PCA.** Vì sao giữ 95% phương sai bằng PCA không bảo đảm giữ 95% thông tin dự đoán? Nêu một rủi ro khi dùng PCA cho KNN.

**Bài 7 — Leakage.** Một nhóm tính MI trên toàn bộ dữ liệu, chọn top 10 cột rồi cross-validate KNN. Vấn đề là gì? Sửa pipeline thế nào?

**Bài 8 — Metric hỗn hợp.** Dữ liệu có tuổi, thu nhập, vùng địa lý và loại hợp đồng. Vì sao ordinal-encode vùng địa lý thành 0, 1, 2 rồi dùng Euclidean có thể sai? Nêu một cách mã hóa hoặc metric khác.

**Bài 9 — Đánh giá cải thiện.** KNN sau chọn đặc trưng tăng ROC AUC trung bình từ 0,82 lên 0,83 nhưng độ lệch chuẩn CV là 0,03. Có thể kết luận chắc chắn cải thiện không? Cần xem thêm điều gì?

### Tự đối chiếu đáp án

1. Khoảng cách mới đến A vẫn là 1,0. Đến B là \(\sqrt{0,4^2+10^2}\approx10,008\). A trở thành láng giềng gần hơn; cột nhiễu đã đảo thứ tự.
2. \(s=0,01^{1/d}\). Với d=2, s=0,1. Với d=10, s≈0,631. Số chiều tăng khiến vùng phải trải dài hơn theo từng chiều mới giữ cùng tỷ lệ thể tích.
3. Hiệu hai biến N(0,1) độc lập có phương sai 2 nên kỳ vọng bình phương hiệu là **2**. Với 20 chiều độc lập, kỳ vọng tổng là **40**.
4. StandardScaler chỉ đổi đơn vị và tâm/scale; cột ngẫu nhiên vẫn có phương sai và vẫn đóng góp vào khoảng cách. Có thể dùng feature selection có giám sát hoặc kiểm tra relevance trên train, rồi xác nhận bằng CV.
5. Cùng một tín hiệu bị cộng nhiều lần trong tổng bình phương khoảng cách. Có thể bỏ một cột đại diện, gom nhóm/giảm trọng số hoặc dùng phương pháp giảm redundancy.
6. PCA tối đa hóa phương sai của X, không tối đa hóa thông tin về y. Tín hiệu phân lớp có phương sai thấp có thể bị loại, làm khoảng cách giữa các lớp kém phân biệt.
7. MI đã nhìn thấy nhãn của các fold validation trước khi cross-validation, gây selection leakage. Đặt `SelectKBest(mutual_info_classif, ...)` bên trong Pipeline để selector fit riêng ở từng fold.
8. Mã 0,1,2 áp đặt thứ tự và khoảng cách giả giữa các vùng. Có thể one-hot encoding hoặc dùng metric cho biến phân loại/hỗn hợp như Hamming/Gower, đồng thời scale các cột số phù hợp.
9. Chưa đủ bằng chứng. Chênh lệch 0,01 nhỏ hơn độ biến thiên CV 0,03; cần xem paired fold results, khoảng tin cậy/độ ổn định, metric theo lớp, số chiều và kết quả test độc lập.

## Ghi nhớ

KNN chọn láng giềng dựa trên khoảng cách, vì vậy mọi đặc trưng có biến thiên đều có thể tác động đến thứ tự láng giềng, kể cả khi chúng không liên quan đến mục tiêu. Chuẩn hóa giúp cân bằng đơn vị nhưng không loại bỏ nhiễu hoặc redundancy. Khi số chiều tăng, không gian trở nên thưa, lân cận khó còn cục bộ và khoảng cách có thể kém phân biệt — đó là curse of dimensionality. Hãy xác định metric phù hợp, chọn đặc trưng hoặc giảm chiều có kiểm chứng, đặt mọi bước học từ dữ liệu trong pipeline/cross-validation và xác nhận hiệu năng trên test độc lập.
