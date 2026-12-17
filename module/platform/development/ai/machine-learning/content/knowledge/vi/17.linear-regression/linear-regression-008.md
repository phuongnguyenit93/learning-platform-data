# Hồi quy đa thức và đánh đổi giữa độ linh hoạt với khả năng khái quát

Trong mô-đun **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, rồi phân tích sai số và khả năng khái quát hóa. Hồi quy tuyến tính với một đường thẳng đôi khi chưa mô tả được quan hệ giữa đầu vào và kết quả. **Hồi quy đa thức** mở rộng biểu diễn bằng các lũy thừa và tương tác của đặc trưng để mô hình có thể học đường cong.

Độ linh hoạt tăng cũng làm mô hình có khả năng bám sát nhiễu trong dữ liệu huấn luyện. Bậc đa thức quá cao có thể khiến dự đoán dao động mạnh, nhạy với vài quan sát và thiếu tin cậy khi ngoại suy ra ngoài vùng dữ liệu đã thấy. Vì vậy, mục tiêu không phải chọn bậc cao nhất, mà là tìm mức linh hoạt phù hợp với dữ liệu, chi phí sai số và điều kiện triển khai.

Bài thuộc chương **Hồi quy tuyến tính**. Nội dung trình bày cách xây dựng đặc trưng đa thức, hiểu đánh đổi bias–variance, chọn bậc và regularization bằng validation, kiểm tra phần dư và giới hạn ngoại suy. Các ví dụ và số liệu trong bài là giả định nhằm minh họa phương pháp.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích hồi quy đa thức và vì sao mô hình vẫn tuyến tính theo tham số.
2. Xây dựng các đặc trưng lũy thừa và tương tác từ biến đầu vào.
3. Phân biệt underfitting, overfitting và đánh đổi bias–variance khi tăng bậc.
4. Chọn bậc đa thức bằng validation hoặc cross-validation mà không làm rò rỉ dữ liệu.
5. Giải thích vai trò của chuẩn hóa, điều kiện số và regularization.
6. Đánh giá mô hình bằng metric, đồ thị phần dư và kiểm tra độ ổn định.
7. Nhận diện rủi ro khi dự đoán ngoài vùng dữ liệu huấn luyện.
8. So sánh hồi quy đa thức với Ridge, Lasso và spline theo yêu cầu bài toán.

## 2. Từ đường thẳng đến đường cong

Hồi quy tuyến tính đơn giản mô tả quan hệ giữa đầu vào \(x\) và đầu ra \(y\):

\[
\hat y=\beta_0+\beta_1x.
\]

Mô hình chỉ tạo được một đường thẳng theo \(x\). Nếu quan hệ thật có dạng cong, sai số có cấu trúc có thể còn lại: mô hình liên tục dự đoán thấp ở hai đầu và cao ở giữa, hoặc ngược lại.

Hồi quy đa thức bổ sung các lũy thừa của \(x\):

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2+\cdots+\beta_dx^d.
\]

Trong đó \(d\) là bậc đa thức. Khi \(d=1\), mô hình trở về hồi quy tuyến tính đơn. Khi \(d=2\), mô hình có thể biểu diễn một đường cong dạng parabol; bậc cao hơn cho phép đường cong thay đổi hình dạng phức tạp hơn.

### 2.1. Vì sao gọi là hồi quy tuyến tính?

Dù quan hệ theo \(x\) là phi tuyến, mô hình vẫn **tuyến tính theo các hệ số** \(\beta_j\). Ta có thể tạo vector đặc trưng:

\[
\phi(x)=[1,x,x^2,\ldots,x^d]^\top
\]

và viết:

\[
\hat y=\boldsymbol{\beta}^{\top}\phi(x).
\]

Đây là mô hình tuyến tính theo tham số \(\boldsymbol{\beta}\). Vì vậy, ta vẫn có thể ước lượng bằng bình phương tối thiểu hoặc các biến thể có regularization như Ridge và Lasso.

Tính linh hoạt nằm trong cách biến đổi đầu vào; cách kết hợp các đặc trưng đã biến đổi vẫn là tổng có trọng số.

### 2.2. Ví dụ trực quan

Giả sử nhiệt độ \(x\) ảnh hưởng tới lượng điện tiêu thụ \(y\). Ở nhiệt độ vừa phải, nhu cầu có thể thấp; khi quá nóng, điều hòa hoạt động nhiều hơn; khi quá lạnh, hệ thống sưởi cũng làm tiêu thụ tăng. Quan hệ có thể có dạng cong thay vì một đường thẳng duy nhất.

Đa thức bậc hai có thể là mô hình ban đầu:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2.
\]

Nếu đường cong có nhiều điểm uốn, bậc cao hơn có thể phù hợp hơn, nhưng cũng làm tăng nguy cơ khớp nhiễu. Cần kiểm tra trên dữ liệu chưa dùng để fit.

## 3. Xây dựng đặc trưng đa thức

### 3.1. Một biến đầu vào

Với một biến \(x\), bậc \(d\) tạo các đặc trưng:

| Bậc | Các đặc trưng (không kể intercept) |
|---|---|
| 1 | \(x\) |
| 2 | \(x,\ x^2\) |
| 3 | \(x,\ x^2,\ x^3\) |
| 4 | \(x,\ x^2,\ x^3,\ x^4\) |

Không nên chỉ giữ \(x^d\) mà bỏ các bậc thấp hơn nếu mục tiêu là mô hình đa thức đầy đủ. Chẳng hạn, mô hình bậc ba thường có cả \(x,x^2,x^3\), giúp đường cong kết hợp được nhiều thành phần.

### 3.2. Nhiều biến đầu vào và tương tác

Với hai biến \(x_1,x_2\), bậc hai đầy đủ có dạng:

\[
\hat y=
\beta_0+\beta_1x_1+\beta_2x_2
+\beta_3x_1^2+\beta_4x_1x_2+\beta_5x_2^2.
\]

Ngoài các lũy thừa riêng, mô hình có thêm tích \(x_1x_2\), gọi là **đặc trưng tương tác**. Tương tác cho phép tác động của \(x_1\) lên dự đoán phụ thuộc vào giá trị \(x_2\).

Ví dụ, ảnh hưởng của nhiệt độ lên điện năng tiêu thụ có thể khác nhau tùy quy mô tòa nhà. Một mô hình chỉ có hai hiệu ứng riêng chưa mô tả được sự phụ thuộc đó; thêm tích \(x_1x_2\) cho phép biểu diễn tương tác.

### 3.3. Số lượng đặc trưng tăng nhanh

Với \(p\) biến đầu vào và khai triển đa thức đầy đủ đến bậc \(d\), số hạng bao gồm cả intercept là:

\[
N_{\mathrm{terms}}=\binom{p+d}{d}.
\]

Nếu không tính intercept:

\[
N_{\mathrm{features}}=\binom{p+d}{d}-1.
\]

Ví dụ, với 10 biến đầu vào và bậc 3:

\[
\binom{10+3}{3}-1=285
\]

đặc trưng, chưa tính các biến mã hóa khác. Khi tăng số biến hoặc bậc, số cột tăng nhanh, kéo theo bộ nhớ, thời gian huấn luyện và nguy cơ overfitting.

Với nhiều biến, không phải lúc nào cũng cần toàn bộ tương tác. Có thể chỉ tạo tương tác có cơ sở nghiệp vụ, giới hạn bậc hoặc dùng regularization để kiểm soát độ phức tạp.

## 4. Đánh đổi giữa độ linh hoạt và khả năng khái quát

Một mô hình đơn giản có thể không đủ linh hoạt để mô tả quy luật. Một mô hình quá linh hoạt có thể ghi nhớ cả nhiễu. Đây là đánh đổi **bias–variance**.

### 4.1. Underfitting – mô hình quá đơn giản

Nếu quan hệ thật cong nhưng chỉ fit đường thẳng, mô hình có thể bỏ sót cấu trúc. Dấu hiệu:

- Sai số train còn cao;
- Sai số validation cũng cao;
- Phần dư có hình dạng có hệ thống, ví dụ hình chữ U theo giá trị dự đoán hoặc theo \(x\);
- Tăng độ linh hoạt hợp lý có thể cải thiện cả train và validation.

### 4.2. Overfitting – mô hình quá linh hoạt

Đa thức bậc cao có thể đi qua gần như mọi điểm train, tạo ra nhiều đoạn uốn mạnh. Dấu hiệu:

- Sai số train rất thấp;
- Sai số validation cao hơn đáng kể;
- Đường dự đoán dao động mạnh ở vùng có ít dữ liệu;
- Kết quả thay đổi nhiều khi bỏ một vài điểm hoặc đổi seed;
- Dự đoán ở biên dữ liệu hoặc ngoài miền train trở nên cực đoan.

Một mô hình khớp dữ liệu huấn luyện tốt chưa chắc dự đoán tốt trên dữ liệu mới.

### 4.3. Đánh đổi bias–variance

Với một số giả định chuẩn trong hồi quy bình phương, sai số dự đoán kỳ vọng có thể được phân tích thành:

\[
E[(Y-\hat f(X))^2]
=\operatorname{Bias}(\hat f(X))^2
+\operatorname{Var}(\hat f(X))
+\sigma^2,
\]

trong đó \(\sigma^2\) là phương sai nhiễu không thể giải thích trong mô hình giả định.

- Bậc thấp thường có bias cao hơn nhưng variance thấp hơn;
- Bậc cao có thể giảm bias nhưng tăng variance;
- Bậc phù hợp cân bằng hai thành phần để giảm sai số trên dữ liệu mới.

Đây là cách phân tích khái niệm; trong dữ liệu thực, ta không quan sát trực tiếp bias và variance riêng biệt. Có thể dùng validation, cross-validation và nhiều lần lấy mẫu để đánh giá tính ổn định.

### 4.4. Đường cong sai số theo bậc

Với mô hình OLS đa thức lồng nhau trên cùng tập train, khi thêm bậc và không có ràng buộc, tổng bình phương sai số train thường không tăng vì mô hình bậc cao có thể tái tạo mô hình bậc thấp bằng cách đặt các hệ số mới bằng 0. Tuy nhiên, sai số validation không có bảo đảm giảm theo bậc; nó thường giảm đến một vùng phù hợp rồi có thể tăng do overfitting.

Vì vậy, không chọn bậc chỉ dựa vào sai số train. Cần xem đồng thời train error, validation/CV error, độ lệch giữa hai loại sai số, độ ổn định qua fold, chi phí và khả năng giải thích.

## 5. Chọn bậc đa thức

Bậc \(d\) là một siêu tham số. Cần chọn bằng dữ liệu dành cho lựa chọn mô hình, không chọn theo test cuối.

### 5.1. Quy trình cơ bản

1. Chia dữ liệu thành train, validation và test theo kịch bản triển khai.
2. Xác định tập bậc ứng viên, ví dụ \(d\in\{1,2,3,4,5\}\).
3. Fit từng mô hình chỉ trên train.
4. Đo metric trên validation.
5. So sánh thêm độ phức tạp, residual và độ ổn định.
6. Chọn bậc phù hợp, khóa quy trình.
7. Đánh giá test một lần sau khi đã chốt mọi quyết định.

Nếu dữ liệu ít, có thể dùng cross-validation trên phần train để so sánh bậc. Khi đó, mọi phép tiền xử lý và tạo đặc trưng đa thức phải nằm bên trong pipeline của từng fold.

### 5.2. Dùng nhiều metric phù hợp

Với hồi quy, các metric thường dùng:

**MAE:**

\[
\operatorname{MAE}=\frac1n\sum_{i=1}^n|y_i-\hat y_i|.
\]

MAE dễ diễn giải theo đơn vị của biến mục tiêu và ít nhạy với sai số cực lớn hơn RMSE.

**RMSE:**

\[
\operatorname{RMSE}
=\sqrt{\frac1n\sum_{i=1}^n(y_i-\hat y_i)^2}.
\]

RMSE phạt mạnh các sai số lớn, hữu ích khi lỗi lớn gây hậu quả cao.

**\(R^2\):**

\[
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

\(R^2\) so sánh mô hình với baseline dự đoán trung bình trên tập đang đánh giá. \(R^2\) có thể âm trên validation/test nếu mô hình kém hơn baseline đó. Không nên chỉ báo cáo \(R^2\) mà bỏ qua sai số theo đơn vị thực tế.

Chọn metric dựa trên mục tiêu nghiệp vụ. Nếu dự báo nhu cầu để chuẩn bị tồn kho, sai số lớn ở các ngày cao điểm có thể quan trọng hơn sai số trung bình.

### 5.3. Cross-validation và nested selection

Nếu thử nhiều bậc, nhiều alpha và nhiều cấu hình đặc trưng, kết quả validation có thể bị tối ưu quá mức do thử quá nhiều lựa chọn. Cross-validation giúp đánh giá ổn định hơn trên train; nested CV có thể giảm thiên lệch khi cần đánh giá toàn bộ quy trình lựa chọn.

Với dữ liệu chuỗi thời gian, không dùng K-fold ngẫu nhiên nếu mục tiêu là dự báo tương lai. Dùng time-series split hoặc forward chaining. Với dữ liệu có nhiều mẫu trên cùng thực thể, dùng group-aware split nếu mục tiêu là thực thể mới.

## 6. Chuẩn hóa và điều kiện số

Các lũy thừa làm giá trị đặc trưng tăng rất nhanh. Nếu \(x\) có độ lớn hàng nghìn, \(x^4\) có thể lớn tới hàng nghìn tỷ. Điều này gây khó khăn cho tối ưu số và làm ma trận thiết kế kém điều kiện.

### 6.1. Centering và scaling trước khi tạo lũy thừa

Có thể chuẩn hóa đầu vào:

\[
z=\frac{x-\mu_{\mathrm{train}}}{s_{\mathrm{train}}},
\]

trong đó \(\mu_{\mathrm{train}}\) và \(s_{\mathrm{train}}\) được ước lượng chỉ từ train.

Sau đó tạo:

\[
z,\ z^2,\ldots,z^d.
\]

Đưa biến về thang đo quanh 0 giúp hạn chế độ lớn của lũy thừa và giảm một phần tương quan giữa các cột. Cách này không loại bỏ hoàn toàn vấn đề điều kiện số nhưng thường giúp tính toán ổn định hơn.

### 6.2. Chuẩn hóa các cột sau khi mở rộng

Các cột \(z,z^2,z^3\) vẫn có độ phân tán khác nhau. Với Ridge/Lasso, thang đo đặc trưng ảnh hưởng trực tiếp tới mức phạt. Vì vậy, một pipeline thường:

1. Chuẩn hóa đầu vào;
2. Tạo đặc trưng đa thức;
3. Chuẩn hóa các đặc trưng sau mở rộng;
4. Fit mô hình có regularization.

Cả hai bộ scaler đều phải fit trên train hoặc train fold. Validation/test chỉ dùng transform bằng các thống kê đã học.

### 6.3. Tương quan giữa các lũy thừa

Các cột \(x,x^2,x^3\) có thể tương quan mạnh, nhất là khi \(x\) chỉ nằm trong một khoảng hẹp hoặc không được center. Điều này khiến hệ số OLS nhạy với dữ liệu, sai số chuẩn lớn và việc diễn giải riêng từng hệ số khó khăn.

Các lựa chọn hỗ trợ:

- Center/scale trước khi tạo đa thức;
- Dùng Ridge để giảm độ lớn hệ số;
- Dùng cơ sở đa thức trực giao khi cần phân tích số;
- Giới hạn bậc và chỉ tạo tương tác có lý do;
- Kiểm tra condition number và độ nhạy theo mẫu.

## 7. Regularization: kiểm soát độ lớn hệ số

Regularization thêm một khoản phạt vào hàm mất mát để hạn chế hệ số quá lớn.

### 7.1. Ridge regression (L2)

\[
\hat{\boldsymbol{\beta}}
=\arg\min_{\boldsymbol{\beta}}
\left[
\sum_{i=1}^{n}(y_i-\hat y_i)^2
+\lambda\sum_{j=1}^{m}\beta_j^2
\right].
\]

Ridge làm các hệ số co về gần 0 nhưng thông thường không đặt chúng chính xác bằng 0. Nó hữu ích khi có nhiều đặc trưng tương quan, chẳng hạn các lũy thừa và tương tác.

### 7.2. Lasso (L1)

\[
\hat{\boldsymbol{\beta}}
=\arg\min_{\boldsymbol{\beta}}
\left[
\sum_{i=1}^{n}(y_i-\hat y_i)^2
+\lambda\sum_{j=1}^{m}|\beta_j|
\right].
\]

Lasso có thể đưa một số hệ số về đúng 0, từ đó tạo mô hình thưa hơn. Tuy nhiên, khi các lũy thừa tương quan mạnh, biến được giữ lại có thể thay đổi giữa các lần chia dữ liệu. Không nên xem Lasso như một bộ chọn biến ổn định tuyệt đối.

### 7.3. Chọn alpha

- Alpha quá nhỏ: mô hình gần với OLS, có thể còn nhạy và overfit;
- Alpha quá lớn: hệ số bị co mạnh, mô hình quá đơn giản và underfit;
- Alpha phù hợp: cân bằng độ khớp và độ ổn định trên validation.

Trong scikit-learn, tham số thường gọi là alpha; trong công thức toán học thường dùng \(\lambda\). Giá trị alpha phụ thuộc thang đo dữ liệu và cách chuẩn hóa, nên không thể chuyển nguyên một con số giữa các pipeline khác nhau mà không kiểm tra.

### 7.4. Bậc và regularization cần được chọn cùng nhau

Bậc cao với Ridge có thể khái quát tốt hơn bậc thấp không regularization trong một số dữ liệu. Vì vậy, nên xem \((d,\alpha)\) là cặp siêu tham số và tìm kiếm trên validation/CV. Không thể kết luận chỉ bậc cao là xấu hoặc regularization luôn sửa được mọi vấn đề.

## 8. Giới hạn ngoại suy của đa thức

Hồi quy đa thức thường linh hoạt trong vùng có dữ liệu, nhưng có thể rất thiếu ổn định ngoài vùng đó.

Ví dụ, mô hình bậc ba fit tốt trên \(x\in[0,10]\). Khi dự đoán tại \(x=30\), các thành phần \(x^2,x^3\) có thể tăng mạnh và tạo ra giá trị không thực tế. Mô hình không biết rằng quy luật vật lý hoặc nghiệp vụ có thể đổi ngoài vùng quan sát.

### 8.1. Nội suy và ngoại suy

- **Nội suy:** dự đoán tại vùng nằm giữa hoặc bên trong miền dữ liệu đã quan sát.
- **Ngoại suy:** dự đoán ngoài miền dữ liệu đã quan sát.

Sai số nội suy và ngoại suy có thể rất khác. Một mô hình có RMSE thấp trên test được lấy ngẫu nhiên từ cùng miền train chưa chứng minh nó dự đoán tốt ở các giá trị đầu vào xa hơn.

### 8.2. Runge phenomenon và dao động biên

Đa thức bậc cao fit các điểm phân bố đều có thể dao động mạnh ở biên khoảng, một hiện tượng thường được minh họa qua Runge phenomenon. Khi tăng bậc, mô hình có thể giảm sai số tại các điểm train nhưng tạo đường cong lắc lư giữa hoặc gần biên.

Để hạn chế:

- Tránh bậc cao không cần thiết;
- Dùng regularization;
- Có đủ dữ liệu ở vùng biên quan trọng;
- Kiểm tra dự đoán ở vùng triển khai;
- Cân nhắc spline hoặc mô hình từng đoạn khi quan hệ có độ cong cục bộ.

### 8.3. Khi nào cần từ chối hoặc cảnh báo dự đoán?

Nếu đầu vào nằm ngoài khoảng train hoặc ngoài vùng hỗ trợ nhiều chiều, hệ thống có thể:

- Đánh dấu dự đoán là ngoại suy;
- Trả thêm cảnh báo hoặc khoảng bất định;
- Dùng baseline/fallback đã được đánh giá;
- Yêu cầu người vận hành xác minh;
- Thu thập dữ liệu mới trước khi mở rộng phạm vi.

Không nên âm thầm giới hạn đầu vào vào min/max train rồi coi kết quả như dự đoán chính xác; clipping có thể thay đổi ý nghĩa của biến và che giấu tình huống ngoài miền.

## 9. Kiểm tra phần dư và giả định mô hình

Phần dư:

\[
e_i=y_i-\hat y_i.
\]

Một mô hình có metric tốt vẫn có thể bỏ sót cấu trúc sai số quan trọng. Nên kiểm tra:

### 9.1. Residual vs fitted

Vẽ phần dư theo giá trị dự đoán. Nếu phần dư phân bố ngẫu nhiên quanh 0, không có hình dạng rõ, mô hình có thể đã mô tả được phần lớn quan hệ trung bình. Nếu còn hình chữ U hoặc xu hướng cong, bậc hiện tại có thể chưa đủ hoặc còn thiếu biến quan trọng.

### 9.2. Phương sai sai số

Nếu độ phân tán phần dư tăng theo giá trị dự đoán, có thể có heteroscedasticity. Khi đó, RMSE tổng thể có thể bị chi phối bởi vùng giá trị lớn; cần xem metric theo phân đoạn hoặc cân nhắc biến đổi mục tiêu/mô hình sai số phù hợp.

### 9.3. Tự tương quan

Với dữ liệu thời gian, phần dư ở các thời điểm gần nhau có thể tương quan. Đa thức theo một biến thời gian không tự động xử lý được cấu trúc chuỗi, mùa vụ hoặc phụ thuộc trễ. Cần xem residual theo thời gian và cân nhắc đặc trưng trễ, mô hình chuỗi hoặc chia dữ liệu theo thời gian.

### 9.4. Điểm ảnh hưởng mạnh

Một số quan sát có leverage cao hoặc residual lớn có thể ảnh hưởng mạnh đến hệ số đa thức. Cần kiểm tra dữ liệu lỗi, điều kiện thu thập và tính hợp lệ nghiệp vụ trước khi loại bỏ. Không xóa điểm chỉ vì nó làm metric xấu; một điểm cực đoan có thể là sự kiện quan trọng mà mô hình phải xử lý.

### 9.5. Phân phối phần dư

Giả định phần dư chuẩn thường liên quan đến một số suy luận thống kê và khoảng tin cậy trong mô hình tuyến tính. Nó không phải điều kiện bắt buộc để tính dự đoán OLS, nhưng vi phạm có thể ảnh hưởng đến suy luận và khoảng bất định. Nên phân biệt mục tiêu dự đoán với mục tiêu suy luận tham số.

## 10. Ví dụ Python: chọn bậc và regularization bằng cross-validation

Ví dụ dưới đây tạo dữ liệu giả định có quan hệ bậc ba và nhiễu. Ta chia riêng test trước, rồi dùng GridSearchCV chỉ trên train để chọn bậc và alpha. Pipeline chuẩn hóa đầu vào, tạo đặc trưng đa thức, chuẩn hóa các cột mở rộng và fit Ridge.

```python
import numpy as np

from sklearn.model_selection import train_test_split, GridSearchCV, KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

rng = np.random.default_rng(42)
X = np.linspace(-3, 3, 240).reshape(-1, 1)
noise = rng.normal(0, 1.2, size=len(X))
y = 2.0 + 1.5 * X[:, 0] - 0.7 * X[:, 0] ** 2 + 0.2 * X[:, 0] ** 3 + noise

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=7
)

pipeline = Pipeline([
    ("input_scale", StandardScaler()),
    ("poly", PolynomialFeatures(include_bias=False)),
    ("feature_scale", StandardScaler()),
    ("regressor", Ridge()),
])

parameter_grid = {
    "poly__degree": [1, 2, 3, 4, 5, 6],
    "regressor__alpha": [0.01, 0.1, 1.0, 10.0, 100.0],
}

cv = KFold(n_splits=5, shuffle=True, random_state=11)
search = GridSearchCV(
    pipeline,
    param_grid=parameter_grid,
    scoring="neg_root_mean_squared_error",
    cv=cv,
    n_jobs=-1,
)
search.fit(X_train, y_train)

best_model = search.best_estimator_
test_prediction = best_model.predict(X_test)

print("Best parameters:", search.best_params_)
print("CV RMSE:", -search.best_score_)
print("Test MAE:", mean_absolute_error(y_test, test_prediction))
print("Test RMSE:", mean_squared_error(y_test, test_prediction) ** 0.5)
print("Test R2:", r2_score(y_test, test_prediction))
```

Giải thích:

- input_scale fit trung bình và độ lệch chuẩn trên phần train của từng fold;
- PolynomialFeatures tạo lũy thừa và tương tác theo bậc được thử;
- feature_scale chuẩn hóa các cột sau mở rộng để regularization hoạt động trên thang đo phù hợp;
- GridSearchCV chọn đồng thời bậc và alpha bằng cross-validation trên train;
- Test chỉ được dùng sau khi đã chọn mô hình.

Dữ liệu ví dụ là một chuỗi mẫu độc lập, nên KFold ngẫu nhiên được dùng để minh họa. Nếu dữ liệu thực tế có thời gian, nhóm hoặc nguồn khác nhau, cần thay splitter bằng phương pháp phù hợp. Không dùng test để sửa lưới tham số hoặc chọn lại bậc.

### 10.1. Vẽ đường dự đoán và phần dư

Có thể dùng matplotlib để quan sát độ linh hoạt và sai số:

```python
import matplotlib.pyplot as plt

order = np.argsort(X_test[:, 0])
x_sorted = X_test[order, 0]
y_sorted = y_test[order]
pred_sorted = test_prediction[order]

plt.figure()
plt.scatter(X_test[:, 0], y_test, alpha=0.6, label="Test observations")
plt.plot(x_sorted, pred_sorted, label="Polynomial Ridge")
plt.xlabel("x")
plt.ylabel("y")
plt.legend()
plt.title("Polynomial regression on held-out test data")
plt.show()

residuals = y_test - test_prediction
plt.figure()
plt.scatter(test_prediction, residuals, alpha=0.6)
plt.axhline(0, linestyle="--")
plt.xlabel("Predicted value")
plt.ylabel("Residual")
plt.title("Residuals versus fitted values")
plt.show()
```

Biểu đồ chỉ là công cụ chẩn đoán. Đường cong trông mượt không chứng minh mô hình khái quát tốt; cần xem metric, độ phủ, phần dư và điều kiện dữ liệu triển khai.

## 11. So sánh đa thức với các mô hình linh hoạt khác

| Mô hình | Đặc điểm | Ưu điểm | Giới hạn |
|---|---|---|---|
| Hồi quy tuyến tính | Một đường/hyperplane | Đơn giản, dễ diễn giải, ổn định | Không mô tả độ cong nếu thiếu đặc trưng phù hợp |
| Hồi quy đa thức | Lũy thừa và tương tác toàn cục | Biểu diễn đường cong bằng mô hình tuyến tính theo hệ số | Nhạy với bậc cao, ngoại suy có thể cực đoan |
| Ridge/Lasso đa thức | Đa thức có regularization | Kiểm soát hệ số, hữu ích khi nhiều biến tương quan | Vẫn cần chọn bậc và alpha |
| Spline | Hàm từng đoạn nối tại knots | Linh hoạt cục bộ, thường kiểm soát biên tốt hơn đa thức bậc cao toàn cục | Cần chọn knots/bậc và quản lý số tham số |
| Tree-based regression | Chia miền thành vùng | Bắt tương tác phi tuyến, ít cần chuẩn hóa | Dự đoán dạng bậc thang; ngoại suy thường hạn chế |
| Generalized Additive Model | Tổng các hàm trơn theo biến | Có thể diễn giải tác động từng biến | Tương tác cần được thêm rõ hoặc mở rộng mô hình |

### 11.1. Khi nào spline đáng cân nhắc?

Nếu quan hệ cong cục bộ và có thể thay đổi độ dốc ở nhiều vùng, spline có thể dùng các đa thức bậc thấp nối tại các điểm knots. Cách này giảm việc một đa thức bậc cao phải điều khiển toàn bộ miền cùng lúc.

Spline không tự động tốt hơn đa thức. Vẫn cần chọn độ linh hoạt, vị trí knots và đánh giá trên dữ liệu chưa thấy. Ở biên, hành vi ngoại suy của spline cũng phụ thuộc loại spline và quy tắc triển khai.

## 12. Cách diễn giải hệ số và tác động biên

Trong hồi quy đa thức:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2+\cdots+\beta_dx^d,
\]

tác động biên của \(x\) lên dự đoán là:

\[
\frac{d\hat y}{dx}
=\beta_1+2\beta_2x+3\beta_3x^2+\cdots+d\beta_dx^{d-1}.
\]

Điều đó có nghĩa tác động của \(x\) không còn cố định mà phụ thuộc giá trị hiện tại của \(x\). Với mô hình bậc hai:

\[
\frac{d\hat y}{dx}=\beta_1+2\beta_2x.
\]

Nếu \(\beta_2<0\), đường cong lõm xuống; nếu \(\beta_2>0\), đường cong lõm lên. Điểm cực trị của mô hình bậc hai nằm tại:

\[
x^*=-\frac{\beta_1}{2\beta_2},
\]

nếu \(\beta_2\ne0\). Chỉ diễn giải điểm cực trị nếu nó nằm trong vùng dữ liệu có hỗ trợ và có ý nghĩa nghiệp vụ. Một cực trị ngoài vùng train có thể chỉ là hệ quả toán học của biểu thức.

Với nhiều biến, đạo hàm riêng theo từng biến cho biết độ thay đổi dự đoán khi biến đó thay đổi và giữ các biến khác cố định. Nếu có tương tác, tác động biên còn phụ thuộc các biến còn lại.

**Không diễn giải hệ số đa thức như tác động nhân quả.** Mô hình mô tả quan hệ dự đoán dưới dữ liệu và giả định hiện có; để kết luận nhân quả cần thiết kế và giả định nhận dạng riêng.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn bậc theo sai số train | Dễ chọn mô hình overfit | Dùng validation/CV |
| Tạo đa thức trước khi chia và fit scaler trên toàn bộ dữ liệu | Rò rỉ thống kê validation/test | Đặt scaler và PolynomialFeatures trong pipeline |
| Dùng bậc rất cao với nhiều biến | Bùng nổ số cột, điều kiện số xấu | Giới hạn bậc, chọn tương tác có căn cứ, regularization |
| Không chuẩn hóa đầu vào | Lũy thừa có giá trị rất lớn, tối ưu kém ổn định | Center và scale trong pipeline |
| Chỉ báo cáo \(R^2\) | Không thấy sai số theo đơn vị hoặc lỗi lớn | Báo cáo MAE/RMSE và residual |
| Dùng mô hình trong vùng ngoại suy mà không cảnh báo | Dự đoán có thể cực đoan, không đáng tin | Kiểm tra support và giới hạn phạm vi |
| Bỏ qua điểm ảnh hưởng mạnh | Hệ số có thể bị chi phối bởi vài mẫu | Kiểm tra leverage, residual và tính hợp lệ |
| Cho rằng bậc cao luôn tốt hơn | Nhầm độ khớp train với khái quát hóa | So sánh validation, độ ổn định và chi phí |
| Diễn giải hệ số như quan hệ nhân quả | Kết luận vượt quá bằng chứng | Phân biệt dự đoán và suy luận nhân quả |

## 14. Bài tập tự luyện

### Bài 1 – Xây dựng mô hình đa thức

Một nhóm đo thời gian xử lý \(y\) theo tải hệ thống \(x\). Dữ liệu gợi ý thời gian tăng chậm ở tải thấp và tăng nhanh khi tải cao.

1. Viết mô hình hồi quy tuyến tính bậc 1 và đa thức bậc 2.
2. Diễn giải ý nghĩa của hệ số \(x^2\) trong mô hình bậc 2.
3. Nêu cách kiểm tra liệu bậc 2 có cải thiện khả năng khái quát so với bậc 1.
4. Nếu bậc 5 có train RMSE thấp hơn nhưng validation RMSE cao hơn, bạn kết luận gì?

### Bài 2 – Đếm số đặc trưng

Một bài toán có 6 biến đầu vào và dùng đa thức đầy đủ đến bậc 3.

1. Tính số đặc trưng không kể intercept.
2. Vì sao số cột tăng nhanh khi tăng số biến và bậc?
3. Đề xuất hai cách giảm độ phức tạp mà vẫn giữ tín hiệu quan trọng.
4. Khi nào nên chỉ tạo một số tương tác được xác định theo nghiệp vụ?

### Bài 3 – Chọn bậc và regularization

Kết quả cross-validation:

| Bậc | Alpha | CV RMSE |
|---:|---:|---:|
| 1 | 0,1 | 8,4 |
| 2 | 0,1 | 6,1 |
| 3 | 0,1 | 5,7 |
| 5 | 0,1 | 7,2 |
| 5 | 10 | 5,9 |
| 7 | 100 | 6,0 |

1. Cấu hình nào có CV RMSE thấp nhất?
2. Vì sao bậc 5 với alpha 10 có thể tốt hơn bậc 5 với alpha 0,1?
3. Nếu cấu hình bậc 3 có độ trễ thấp và hệ số ổn định hơn, cần cân nhắc gì trước khi chọn bậc 5?
4. Tập test nên được dùng ở bước nào?

### Bài 4 – Ngoại suy

Một mô hình bậc 4 được huấn luyện trên \(x\in[10,30]\), đạt RMSE thấp trên test ngẫu nhiên cùng khoảng. Bộ phận vận hành muốn dự đoán tại \(x=45\).

1. Vì sao điểm RMSE hiện tại không xác nhận dự đoán ở \(x=45\)?
2. Nêu hai kiểm tra cần thực hiện trước khi dùng dự đoán.
3. Đề xuất cách xử lý nếu \(x=45\) thường xuyên xuất hiện trong vận hành.
4. Vì sao chỉ clipping \(x\) về 30 không giải quyết được vấn đề về mặt khoa học?

### Bài 5 – Chẩn đoán phần dư

Mô hình bậc 2 có residual plot hình chữ U, độ phân tán phần dư tăng theo giá trị dự đoán và các điểm cuối có leverage cao.

1. Hình chữ U gợi ý vấn đề gì?
2. Độ phân tán tăng gợi ý điều gì?
3. Leverage cao có nghĩa điểm dữ liệu sai không?
4. Đề xuất quy trình kiểm tra và cải thiện mô hình mà không loại bỏ tùy tiện các điểm cực trị.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Bậc 1: \(\hat y=\beta_0+\beta_1x\). Bậc 2: \(\hat y=\beta_0+\beta_1x+\beta_2x^2\). Hệ số \(\beta_2\) điều khiển độ cong; nếu dương, độ dốc tăng theo \(x\). So sánh trên cùng split hoặc CV, xem RMSE/MAE và residual. Bậc 5 có train tốt hơn nhưng validation kém hơn là dấu hiệu overfitting; không chọn chỉ theo train.

**Bài 2.** Số đặc trưng không kể intercept là \(\binom{6+3}{3}-1=\binom93-1=84-1=83\). Số hạng tổ hợp tăng theo số biến và bậc. Có thể giới hạn bậc, chỉ tạo tương tác có căn cứ, dùng Ridge/Lasso hoặc chọn biến trong CV. Tương tác theo nghiệp vụ hữu ích khi có giả thuyết cụ thể về tác động kết hợp và đủ dữ liệu để kiểm tra.

**Bài 3.** Bậc 3, alpha 0,1 có CV RMSE 5,7, thấp nhất trong bảng. Regularization lớn hơn co hệ số, có thể giảm variance của đa thức bậc 5. Bậc 5 chỉ hơn 0,2 RMSE so với bậc 3; cần xem độ bất định, độ ổn định, độ trễ và chi phí. Test chỉ dùng sau khi đã chốt cấu hình và quy trình.

**Bài 4.** Test ngẫu nhiên cùng khoảng chỉ đánh giá nội suy trong khoảng 10–30, không đánh giá ngoại suy tới 45. Cần kiểm tra support, dữ liệu thực tế quanh 45, tính hợp lý vật lý/nghiệp vụ và sai số trên các giai đoạn/nhóm có tải cao. Nếu thường xuyên có 45, thu thập dữ liệu ở vùng đó và thiết kế lại train/validation; cân nhắc mô hình phù hợp hơn. Clipping 45 về 30 làm mô hình dự đoán cho một giá trị khác, che giấu vùng vận hành ngoài miền.

**Bài 5.** Hình chữ U cho thấy quan hệ phi tuyến còn sót hoặc bậc chưa phù hợp. Độ phân tán tăng gợi ý heteroscedasticity. Leverage cao chỉ nói điểm có vị trí đặc biệt trong không gian đầu vào, không chứng minh dữ liệu sai. Kiểm tra nguồn và đơn vị, residual, Cook's distance/leverage, phân tích theo vùng; so sánh bậc khác, biến đổi mục tiêu, weighted/robust regression hoặc spline trên validation. Chỉ loại mẫu khi có lý do dữ liệu/định nghĩa rõ ràng.

</details>

## 15. Mẫu đặc tả lựa chọn mô hình đa thức

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Biến đầu ra, đơn vị, thời điểm dự đoán và quần thể áp dụng |
| Đặc trưng đầu vào | Ý nghĩa, đơn vị, miền giá trị và thời điểm khả dụng |
| Bậc ứng viên | Danh sách \(d\), lý do chọn và giới hạn tương tác |
| Cơ sở đa thức | Đầy đủ, chỉ lũy thừa, tương tác chọn lọc hoặc cơ sở trực giao |
| Tiền xử lý | Centering/scaling, missing, encoding và phạm vi fit |
| Regularization | OLS/Ridge/Lasso, lưới alpha và lý do |
| Validation | Random/group/time split hoặc CV phù hợp |
| Metric | MAE, RMSE, \(R^2\), metric theo vùng nghiệp vụ |
| Chẩn đoán | Residual, heteroscedasticity, leverage, condition number |
| Ngoại suy | Khoảng hỗ trợ, cảnh báo và chính sách fallback |
| Chi phí | Số cột, bộ nhớ, thời gian fit và độ trễ dự đoán |
| Quyết định | Bậc/alpha được chọn và phương án thay thế |
| Phiên bản | Dataset, feature pipeline, thư viện, seed và cấu hình |

**Nguyên tắc cốt lõi:** Hồi quy đa thức tăng khả năng biểu diễn quan hệ cong bằng cách mở rộng đặc trưng, nhưng độ linh hoạt lớn hơn cũng có thể làm mô hình nhạy với nhiễu và ngoại suy thiếu tin cậy. Hãy chuẩn hóa và tạo đặc trưng bên trong pipeline, chọn bậc cùng regularization bằng validation/CV, kiểm tra phần dư và vùng hỗ trợ, rồi chỉ đánh giá test sau khi đã khóa quy trình. Mô hình phù hợp là mô hình đạt chất lượng đủ tốt trên dữ liệu mới và vẫn đáp ứng yêu cầu ổn định, giải thích và vận hành.
