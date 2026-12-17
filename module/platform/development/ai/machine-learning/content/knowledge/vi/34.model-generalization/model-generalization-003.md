# Bias-variance tradeoff và vai trò của dữ liệu

Trong mô-đun **AI_MACHINE_LEARNING**, mục tiêu của việc huấn luyện mô hình không chỉ là khớp tốt dữ liệu đã quan sát mà còn là dự đoán đáng tin cậy trên những quan sát mới. Khả năng này được gọi là **khả năng khái quát hóa (generalization)**. Một mô hình quá đơn giản có thể bỏ lỡ cấu trúc quan trọng của bài toán; một mô hình quá linh hoạt có thể học cả nhiễu và những chi tiết ngẫu nhiên của tập huấn luyện. Sự đánh đổi giữa hai xu hướng này được mô tả bằng **bias-variance tradeoff**.

Dữ liệu giữ vai trò trung tâm trong sự đánh đổi đó. Số lượng mẫu, chất lượng nhãn, cách lấy mẫu, mức độ đa dạng, độ đại diện của quần thể và chất lượng đặc trưng đều ảnh hưởng đến sai số trên dữ liệu mới. Thêm dữ liệu thường giúp giảm phương sai ước lượng, nhưng không tự sửa được nhãn sai có hệ thống, đặc trưng thiếu thông tin, mẫu bị lệch hoặc mô hình có giả định quá hạn chế.

Bài thuộc chương **Khả năng khái quát**, tập trung vào bias-variance tradeoff và vai trò của dữ liệu. Người học sẽ hiểu phân rã sai số trong hồi quy, nhận diện underfitting và overfitting, giải thích tác động của quy mô và chất lượng dữ liệu, đọc learning curve, thiết kế đánh giá tổng quát hóa và chọn cách cải thiện dựa trên bằng chứng.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích generalization và phân biệt lỗi huấn luyện với lỗi trên dữ liệu chưa thấy.
2. Định nghĩa bias, variance và irreducible noise trong bối cảnh hồi quy.
3. Diễn giải bias-variance tradeoff và mối liên hệ với độ phức tạp mô hình.
4. Nhận diện underfitting, overfitting và generalization gap.
5. Giải thích vì sao tăng số lượng mẫu thường giảm variance nhưng không nhất thiết giảm bias.
6. Đánh giá vai trò của chất lượng nhãn, chất lượng đặc trưng và tính đại diện của dữ liệu.
7. Phân biệt cải thiện do thêm dữ liệu với cải thiện do sửa quy trình thu thập dữ liệu.
8. Dùng learning curve và cross-validation để chẩn đoán giới hạn của mô hình.
9. Thiết kế train/validation/test split phù hợp, tránh leakage và phản ánh kịch bản triển khai.
10. Đề xuất biện pháp giảm bias hoặc variance dựa trên sai số quan sát được.

## 2. Khả năng khái quát hóa là gì?

Một mô hình học từ một tập dữ liệu hữu hạn \(D_{\mathrm{train}}\). Sau khi huấn luyện, mô hình tạo ra hàm dự đoán:

\[
\hat f_D(x).
\]

Ta muốn mô hình hoạt động tốt trên các mẫu mới được lấy từ quần thể mục tiêu, không chỉ trên chính những mẫu đã dùng để fit.

Với loss function \(\ell\), rủi ro tổng quát hóa (generalization risk) là:

\[
R(\hat f)
=
\mathbb{E}_{(X,Y)\sim P}
\left[
\ell(Y,\hat f(X))
\right],
\]

trong đó \(P\) là phân phối dữ liệu mục tiêu. Kỳ vọng này thường không biết chính xác vì ta không có toàn bộ quần thể; validation hoặc test được dùng để ước lượng nó.

### 2.1. Training error và test error

- **Training error:** lỗi đo trên những mẫu đã dùng để huấn luyện.
- **Validation error:** lỗi trên tập dùng để lựa chọn mô hình, siêu tham số hoặc quyết định dừng.
- **Test error:** lỗi trên tập giữ riêng để đánh giá cuối cùng sau khi quy trình đã được khóa.

Training error thấp không bảo đảm test error thấp. Mô hình có thể ghi nhớ mẫu huấn luyện hoặc khai thác những đặc điểm ngẫu nhiên không lặp lại trong quần thể mới.

### 2.2. Generalization gap

Một cách mô tả đơn giản là chênh lệch giữa lỗi validation/test và lỗi train:

\[
\text{Generalization gap}
=
E_{\mathrm{validation}}-E_{\mathrm{train}}.
\]

Gap lớn thường là dấu hiệu variance cao hoặc overfitting, nhưng cần xem cả mức lỗi tuyệt đối. Nếu train error và validation error đều cao, mô hình có thể underfit; nếu cả hai thấp và gần nhau, mô hình có thể đang khái quát hóa tốt trong phạm vi phân phối được đánh giá.

Gap nhỏ không tự động chứng minh mô hình tốt: hai lỗi có thể đều cao, hoặc validation/test không đại diện cho dữ liệu triển khai.

### 2.3. Phân phối mục tiêu rất quan trọng

Generalization luôn được hiểu tương đối với một quần thể và thời điểm cụ thể. Nếu dữ liệu triển khai có phân phối khác dữ liệu đánh giá, test error trên tập cũ có thể không dự báo đúng hiệu quả mới.

Ví dụ, mô hình dự đoán nhu cầu được đánh giá trên các tháng bình thường có thể kém khi bước vào mùa cao điểm. Cần xác định rõ quần thể, thời gian, nhóm người dùng và điều kiện mà mô hình sẽ phục vụ.

## 3. Bias, variance và irreducible noise

Bias-variance tradeoff thường được trình bày rõ nhất trong hồi quy với squared error. Giả sử:

\[
Y=f^*(X)+\varepsilon,
\]

trong đó \(f^*(x)=\mathbb{E}[Y\mid X=x]\) là hàm hồi quy thật và nhiễu có điều kiện thỏa:

\[
\mathbb{E}[\varepsilon\mid X=x]=0,\qquad
\operatorname{Var}(\varepsilon\mid X=x)=\sigma^2(x).
\]

Mô hình được huấn luyện trên một tập dữ liệu ngẫu nhiên \(D\), nên dự đoán \(\hat f_D(x)\) cũng là một đại lượng ngẫu nhiên theo cách lấy mẫu và huấn luyện.

### 3.1. Bias

Bias tại \(x\) đo độ lệch có hệ thống giữa dự đoán trung bình qua nhiều tập huấn luyện và giá trị hàm hồi quy thật:

\[
\operatorname{Bias}(x)
=
\mathbb{E}_D[\hat f_D(x)]-f^*(x).
\]

Bias cao nghĩa là mô hình có xu hướng dự đoán lệch theo một hướng nhất định. Một mô hình tuyến tính có thể có bias cao nếu quan hệ thật là phi tuyến mạnh nhưng mô hình không có đặc trưng hoặc cấu trúc đủ linh hoạt để biểu diễn nó.

### 3.2. Variance

Variance tại \(x\) đo mức dao động của dự đoán khi thay đổi tập huấn luyện:

\[
\operatorname{Var}_D[\hat f_D(x)]
=
\mathbb{E}_D
\left[
\left(
\hat f_D(x)-\mathbb{E}_D[\hat f_D(x)]
\right)^2
\right].
\]

Variance cao nghĩa là mô hình nhạy với việc mẫu nào được đưa vào tập train. Nếu thay một số quan sát hoặc thay seed mà mô hình thay đổi mạnh, khả năng khái quát hóa có thể không ổn định.

### 3.3. Irreducible noise

Ngay cả khi biết chính xác hàm hồi quy \(f^*\), kết quả \(Y\) vẫn có thể biến động do yếu tố ngẫu nhiên hoặc yếu tố không được quan sát. Thành phần này thường được gọi là irreducible noise.

Nếu hai khách hàng có đặc trưng ghi nhận giống nhau nhưng hành vi thực khác nhau do sở thích, hoàn cảnh hoặc yếu tố không có trong dữ liệu, mô hình không thể dự đoán chính xác mọi trường hợp chỉ từ các đặc trưng hiện có.

Thêm nhiều mẫu có thể giúp ước lượng \(f^*\) tốt hơn, nhưng không loại bỏ được phần nhiễu nội tại của kết quả.

### 3.4. Phân rã bias-variance

Với squared error, tại một điểm \(x\), lấy kỳ vọng trên cả tập huấn luyện và nhiễu đầu ra:

\[
\mathbb{E}_{D,Y\mid x}
\left[
(Y-\hat f_D(x))^2
\right]
=
\operatorname{Bias}(x)^2
+
\operatorname{Var}_D[\hat f_D(x)]
+
\sigma^2(x).
\]

Ba thành phần có ý nghĩa:

- Bias bình phương: sai lệch có hệ thống của mô hình;
- Variance: độ nhạy của mô hình với tập dữ liệu huấn luyện;
- Noise: biến động không thể giải thích từ các đặc trưng đã có.

Đây là phân rã lý thuyết dưới các giả định đã nêu. Trong thực tế, ta thường không thể quan sát riêng từng thành phần một cách trực tiếp; cần dùng learning curve, cross-validation, thí nghiệm với nhiều tập con và hiểu biết về dữ liệu để chẩn đoán.

### 3.5. Không áp dụng máy móc cho mọi metric

Phân rã trên là kết quả cụ thể cho squared error trong hồi quy. Với phân loại dùng 0-1 loss, accuracy, F1 hoặc log loss, không có cùng công thức cộng đơn giản cho ba thành phần. Tuy vậy, trực giác bias/variance vẫn hữu ích để hiểu underfitting, overfitting, độ ổn định của mô hình và tác động của dữ liệu.

## 4. Underfitting và overfitting

Hai biểu hiện phổ biến của bias và variance cao là underfitting và overfitting.

### 4.1. Underfitting: mô hình chưa học đủ cấu trúc

Underfitting xảy ra khi mô hình quá đơn giản, đặc trưng không đủ thông tin, quá trình tối ưu chưa hội tụ hoặc regularization quá mạnh.

Dấu hiệu thường gặp:

- Training error cao;
- Validation error cũng cao;
- Hai lỗi thường không cách nhau nhiều;
- Thêm dữ liệu cùng phân phối không làm kết quả cải thiện đáng kể;
- Mô hình bỏ lỡ xu hướng hoặc tương tác quan trọng.

Hướng xử lý có thể gồm tăng độ linh hoạt, thêm đặc trưng có cơ sở, giảm regularization, cải thiện biểu diễn hoặc kiểm tra quá trình tối ưu.

### 4.2. Overfitting: mô hình học cả nhiễu

Overfitting xảy ra khi mô hình khớp rất tốt tập train nhưng không giữ được hiệu quả trên dữ liệu mới.

Dấu hiệu thường gặp:

- Training error thấp;
- Validation/test error cao hơn đáng kể;
- Kết quả biến động theo seed hoặc split;
- Mô hình quá nhạy với một số mẫu;
- Hiệu quả giảm rõ khi đánh giá trên thời gian hoặc nhóm mới.

Hướng xử lý có thể gồm regularization, giảm độ phức tạp, chọn đặc trưng, tăng dữ liệu đại diện, augmentation hợp lý hoặc dùng cross-validation để lựa chọn mô hình.

### 4.3. Bảng chẩn đoán sơ bộ

| Training error | Validation error | Chẩn đoán có thể | Hướng kiểm tra |
|---|---|---|---|
| Cao | Cao và gần nhau | Bias cao/underfitting | Độ linh hoạt, đặc trưng, tối ưu |
| Thấp | Cao, gap lớn | Variance cao/overfitting | Regularization, dữ liệu, độ ổn định |
| Thấp | Thấp và gần nhau | Có thể khái quát hóa tốt | Kiểm tra đại diện, leakage, test độc lập |
| Thấp | Dao động mạnh giữa các split | Ước lượng không ổn định | Quy mô mẫu, nhóm hiếm, cách chia dữ liệu |

Đây là chẩn đoán ban đầu, không phải kết luận tự động. Validation error cao cũng có thể do phân phối validation khác train, nhãn không nhất quán hoặc metric không phù hợp.

## 5. Độ phức tạp mô hình và sự đánh đổi

Khi tăng độ phức tạp, mô hình có thêm khả năng biểu diễn quan hệ trong dữ liệu. Điều đó thường giúp giảm bias nhưng cũng có thể làm tăng variance.

Ví dụ:

- Hồi quy tuyến tính có ít tham số và giả định quan hệ gần tuyến tính;
- Hồi quy đa thức bậc cao có thể mô tả quan hệ cong phức tạp hơn;
- Cây quyết định sâu có thể tạo các vùng dự đoán rất chi tiết;
- KNN với \(k\) nhỏ phản ứng mạnh với các quan sát lân cận;
- Mô hình nhiều tham số có thể học các mẫu rất tinh vi nếu dữ liệu và regularization phù hợp.

### 5.1. Đường cong validation thường có dạng chữ U

Trong nhiều bài toán cổ điển, khi độ phức tạp tăng:

1. Mô hình ban đầu quá đơn giản, bias cao;
2. Tăng độ phức tạp làm validation error giảm;
3. Đến một vùng phù hợp, mô hình cân bằng tốt hơn;
4. Nếu tiếp tục tăng độ phức tạp mà dữ liệu không đủ, variance có thể tăng và validation error tăng trở lại.

Đường cong chữ U là trực giác hữu ích, không phải định luật bắt buộc. Một số mô hình hiện đại có hiện tượng double descent, trong đó test error có thể giảm trở lại sau vùng nội suy. Vì vậy, cần đo trên dữ liệu phù hợp thay vì suy ra hiệu quả chỉ từ số tham số.

### 5.2. Không có một mức độ phức tạp tối ưu cho mọi dữ liệu

Một mô hình phức tạp có thể khái quát hóa tốt nếu có đủ dữ liệu đại diện, tín hiệu rõ và regularization phù hợp. Mô hình đơn giản có thể vẫn kém nếu giả định của nó không phản ánh bài toán.

Lựa chọn mô hình cần dựa trên hiệu quả ngoài mẫu, độ ổn định, chi phí, khả năng giải thích và yêu cầu vận hành.


## 6. Vai trò của quy mô dữ liệu

Khi tăng số lượng mẫu huấn luyện, mô hình thường có thêm thông tin để ước lượng các tham số và cấu trúc của quần thể. Với cùng một mô hình và dữ liệu được lấy độc lập, đại diện từ cùng phân phối, variance của ước lượng thường giảm khi số mẫu tăng.

### 6.1. Vì sao thêm dữ liệu có thể giảm variance?

Một tập nhỏ có thể tình cờ chứa nhiều mẫu dễ, thiếu một nhóm quan trọng hoặc có một vài quan sát ảnh hưởng lớn. Khi tăng số mẫu đại diện, ảnh hưởng của từng quan sát riêng lẻ thường giảm và mô hình có cơ hội học được xu hướng ổn định hơn.

Ví dụ, nếu chỉ có 30 giao dịch của một nhóm khách hàng, một vài giao dịch bất thường có thể làm thay đổi mạnh hệ số hồi quy. Khi có thêm nhiều giao dịch độc lập từ cùng quần thể, ước lượng thường bớt nhạy với từng mẫu.

### 6.2. Thêm dữ liệu không tự động giảm bias

Nếu mô hình tuyến tính được dùng cho một quan hệ có cấu trúc phi tuyến rõ rệt, việc tăng dữ liệu cùng phân phối có thể làm ước lượng đường thẳng ổn định hơn nhưng không khiến mô hình biểu diễn được độ cong bị thiếu.

Tương tự, nếu tập dữ liệu không có đặc trưng quan trọng như mùa vụ, vị trí hoặc lịch sử hành vi, thêm nhiều hàng với cùng các trường thiếu đó không tạo ra thông tin mới cần thiết.

### 6.3. Lợi ích giảm dần

Khi số mẫu tăng, mỗi phần dữ liệu bổ sung thường đóng góp ít thông tin mới hơn so với giai đoạn đầu. Đường learning curve có thể cho thấy validation error giảm nhanh lúc đầu rồi dần phẳng.

Nếu đường cong vẫn giảm rõ khi tăng số mẫu, thu thập thêm dữ liệu có thể tiếp tục có ích. Nếu đã phẳng ở mức lỗi cao, cần xem xét bias, chất lượng nhãn, đặc trưng, metric hoặc thay đổi quần thể.

### 6.4. Số lượng mẫu hữu hiệu

Số dòng dữ liệu không luôn bằng số quan sát độc lập. Nếu một khách hàng tạo 500 giao dịch gần giống nhau, chúng không nhất thiết cung cấp lượng thông tin tương đương 500 khách hàng độc lập.

Dữ liệu lặp, chuỗi thời gian tự tương quan, nhiều bản sao của cùng thực thể hoặc các mẫu được lấy theo cụm làm giảm effective sample size. Cần chia dữ liệu theo khách hàng, thiết bị, bệnh nhân hoặc nhóm phù hợp để đánh giá khả năng khái quát hóa tới thực thể mới.

### 6.5. Khi dữ liệu nhiều nhưng không đại diện

Một triệu mẫu từ một khu vực không bảo đảm mô hình hoạt động tốt ở khu vực chưa từng được lấy mẫu. Quy mô lớn giúp ước lượng chính xác hơn phân phối đã quan sát; nó không tự biến phân phối đó thành phân phối mục tiêu.

## 7. Chất lượng dữ liệu và nhiễu nhãn

Chất lượng dữ liệu ảnh hưởng cả bias, variance và mức nhiễu không thể loại bỏ. Trước khi tăng quy mô, cần biết dữ liệu sai ở đâu và sai theo cơ chế nào.

### 7.1. Lỗi đo lường và lỗi nhập liệu

Ví dụ:

- Đơn vị chiều cao bị trộn giữa centimet và inch;
- Thời gian ghi nhận lệch múi giờ;
- Giá trị doanh thu bị nhập sai dấu thập phân;
- ID thực thể bị trùng hoặc thay đổi;
- Cảm biến có drift theo thời gian.

Lỗi ngẫu nhiên có thể làm tăng noise và variance. Lỗi có hệ thống có thể tạo bias vì mô hình học một quan hệ sai. Thêm nhiều dữ liệu chưa sửa lỗi có thể khiến mô hình học sai lệch đó rất ổn định.

### 7.2. Nhiễu nhãn

Nhãn có thể sai do con người, quy trình, định nghĩa lớp mơ hồ hoặc thông tin chưa đầy đủ. Nếu nhãn sai ngẫu nhiên, hiệu quả tối đa có thể bị giới hạn và mô hình khó học ranh giới rõ. Nếu nhãn sai có hệ thống theo nhóm hoặc theo thời gian, mô hình có thể học bias.

Cần kiểm tra:

- Định nghĩa nhãn có rõ và nhất quán không;
- Có ví dụ biên và quy tắc phân xử không;
- Tỷ lệ nhãn thiếu hoặc không xác định;
- Mức đồng thuận giữa người gán nhãn;
- Nhãn có được tạo bằng thông tin chỉ xuất hiện sau thời điểm dự đoán hay không.

### 7.3. Độ không chắc chắn của nhãn

Một số kết quả vốn có tính chủ quan hoặc mơ hồ. Có thể cần nhãn nhiều người đánh giá, phân phối nhãn, mức độ tin cậy hoặc nhãn “không xác định”, thay vì ép mọi mẫu vào một nhãn tuyệt đối.

Nếu mục tiêu là dự đoán quyết định của một nhóm chuyên gia, cần xác định mô hình học theo nhãn của ai hoặc theo quy tắc đồng thuận nào.

### 7.4. Outlier và điểm ảnh hưởng lớn

Outlier có thể là lỗi, nhưng cũng có thể là trường hợp hiếm hợp lệ. Không nên tự động xóa tất cả điểm xa trung vị hoặc ngoài khoảng phân vị.

Cần kiểm tra nguồn gốc, tác động lên tham số, metric và kết quả validation. Có thể so sánh mô hình có/không có quy tắc xử lý outlier, dùng robust loss hoặc phương pháp robust regression nếu phù hợp.

### 7.5. Missing data

Missing có thể xuất hiện ngẫu nhiên hoặc liên quan đến giá trị cần dự đoán. Nếu một nhóm người dùng thường bỏ qua trường thông tin vì một lý do cụ thể, việc impute đơn giản có thể tạo bias.

Cần hiểu cơ chế thiếu dữ liệu, fit imputer trên train, cân nhắc missing indicator khi phù hợp và theo dõi tỷ lệ missing trên dữ liệu triển khai.

## 8. Tính đại diện và cách lấy mẫu

Khả năng khái quát hóa phụ thuộc việc tập huấn luyện có phản ánh quần thể mục tiêu hay không.

### 8.1. Sampling bias

Sampling bias xảy ra khi cách thu thập khiến một số nhóm hoặc tình huống được đại diện quá nhiều hoặc quá ít. Ví dụ, mô hình dự đoán thời gian giao hàng chỉ học từ đơn giao ở trung tâm thành phố có thể kém ở vùng ngoại thành.

Tăng số mẫu từ nhóm đã chiếm ưu thế không nhất thiết cải thiện nhóm thiếu đại diện.

### 8.2. Coverage của các phân đoạn

Nên thống kê dữ liệu theo các phân đoạn liên quan:

- Thời gian, mùa vụ và ngày trong tuần;
- Khu vực, chi nhánh hoặc kênh;
- Nhóm khách hàng hoặc nhóm thiết bị;
- Nhóm nhãn hiếm;
- Các mức giá trị hoặc điều kiện vận hành;
- Các trường hợp biên có chi phí sai lầm cao.

Phân đoạn cần có cơ sở nghiệp vụ và được xác định trước khi xem kết quả nếu dùng để đánh giá chính thức.

### 8.3. Stratified sampling

Lấy mẫu phân tầng giúp bảo đảm các nhóm quan trọng xuất hiện trong train hoặc validation. Tuy nhiên, nếu tỷ lệ phân tầng khác phân phối triển khai, metric tổng hợp có thể không phản ánh đúng rủi ro thực tế.

Có thể dùng trọng số khi tính metric để khôi phục phân phối mục tiêu, nhưng phải nêu rõ cách chọn trọng số và kiểm tra độ ổn định.

### 8.4. Group split

Nếu các mẫu thuộc cùng một thực thể có tương quan, nên chia theo group. Ví dụ, tất cả bản ghi của một bệnh nhân, khách hàng hoặc thiết bị nên nằm trong cùng một fold khi mục tiêu là tổng quát hóa tới thực thể mới.

Nếu chia ngẫu nhiên từng hàng, cùng một thực thể có thể xuất hiện cả train và test, làm metric lạc quan vì mô hình nhận ra đặc điểm riêng của thực thể đã thấy.

### 8.5. Time-based split

Khi dự đoán tương lai, nên huấn luyện trên thời gian trước và đánh giá trên thời gian sau. Cách này phản ánh việc mô hình chỉ có thể học từ dữ liệu quá khứ tại thời điểm triển khai.

Random split có thể trộn tương lai vào train và quá khứ vào test, làm sai bối cảnh dự báo và che giấu drift.

## 9. Phân phối thay đổi và giới hạn của dữ liệu lịch sử

Ngay cả một tập train lớn và sạch cũng không bảo đảm hiệu quả khi phân phối thay đổi.

### 9.1. Covariate shift

Phân phối đặc trưng thay đổi:

\[
P_{\mathrm{train}}(X)\ne P_{\mathrm{target}}(X),
\]

trong khi quan hệ \(P(Y\mid X)\) được giả định tương đối ổn định. Ví dụ, tỷ lệ khách hàng mới tăng khiến phân phối tuổi hoặc tần suất mua thay đổi.

### 9.2. Label shift

Phân phối nhãn thay đổi:

\[
P_{\mathrm{train}}(Y)\ne P_{\mathrm{target}}(Y).
\]

Ví dụ, tỷ lệ giao dịch gian lận tăng trong một giai đoạn, dù cơ chế đặc trưng theo từng lớp có thể gần ổn định.

### 9.3. Concept drift

Quan hệ giữa đặc trưng và nhãn thay đổi theo thời gian:

\[
P_{\mathrm{train}}(Y\mid X)
\ne
P_{\mathrm{target}}(Y\mid X).
\]

Ví dụ, hành vi mua hàng thay đổi sau khi chính sách giá hoặc quy trình thanh toán thay đổi.

### 9.4. Thêm dữ liệu mới khi có drift

Dữ liệu mới có thể giúp thích nghi với phân phối hiện tại, nhưng cần kiểm tra nhãn, thời điểm, phạm vi và tính đại diện. Không nên gộp mọi dữ liệu lịch sử với dữ liệu mới một cách máy móc nếu định nghĩa mục tiêu đã thay đổi.

Có thể dùng cửa sổ thời gian, trọng số theo recency, retraining định kỳ hoặc phát hiện drift. Cần đánh giá trên giai đoạn tương lai được giữ riêng để biết biện pháp đó có thực sự cải thiện hay không.


## 10. Đặc trưng và biểu diễn dữ liệu

Mô hình chỉ có thể học từ thông tin được đưa vào. Đặc trưng thiếu tín hiệu, sai thời điểm hoặc được biểu diễn không phù hợp có thể tạo bias hoặc làm variance tăng.

### 10.1. Đặc trưng liên quan và đặc trưng nhiễu

Đặc trưng có tín hiệu giúp mô hình phân biệt các kết quả. Đặc trưng không liên quan có thể làm tăng số chiều, tạo cơ hội cho mô hình khớp ngẫu nhiên và làm việc lựa chọn mô hình khó hơn.

Không nên loại một biến chỉ vì tương quan đơn biến thấp: biến đó có thể hữu ích qua tương tác hoặc quan hệ phi tuyến. Nên đánh giá feature importance, ablation hoặc permutation importance trên validation phù hợp.

### 10.2. Số chiều và dữ liệu thưa

Khi số đặc trưng tăng nhanh so với số mẫu, mô hình có thể cần nhiều dữ liệu hơn để ước lượng quan hệ ổn định. Không gian nhiều chiều cũng làm khoảng cách và mật độ trở nên khó diễn giải.

Có thể cân nhắc feature selection, regularization, PCA hoặc biểu diễn có cấu trúc. Các bước chọn đặc trưng và giảm chiều phải được fit trong từng fold train để tránh leakage.

### 10.3. Tương tác và quan hệ phi tuyến

Nếu kết quả phụ thuộc tương tác giữa hai biến, mô hình chỉ học hiệu ứng cộng tuyến tính có thể bị bias. Có thể thêm interaction terms, spline, cây quyết định hoặc mô hình phù hợp hơn.

Tăng độ phức tạp làm giảm bias tiềm năng nhưng cần đánh giá variance và mức ổn định trên các split.

### 10.4. Đặc trưng phải có sẵn tại thời điểm dự đoán

Một biến có tương quan rất mạnh với nhãn vẫn có thể không hợp lệ nếu nó chỉ được tạo sau khi kết quả xảy ra. Ví dụ, trạng thái “đã hoàn tiền” có thể dự đoán gần như hoàn hảo việc đơn hàng có bị trả lại, nhưng nếu mục tiêu là dự đoán trước khi giao hàng thì biến này là leakage.

Cần định nghĩa thời điểm dự đoán và chỉ dùng thông tin có sẵn tại thời điểm đó.

## 11. Regularization và kiểm soát độ phức tạp

Regularization giới hạn mức độ linh hoạt hoặc độ lớn tham số để mô hình bớt nhạy với dữ liệu huấn luyện.

### 11.1. L2 regularization (Ridge)

Trong hồi quy tuyến tính, Ridge tối thiểu hóa:

\[
\sum_{i=1}^{n}(y_i-\hat y_i)^2
+
\lambda\sum_{j=1}^{p}\beta_j^2.
\]

Tham số \(\lambda\) càng lớn thì hệ số càng bị co về 0. Điều này thường giảm variance nhưng có thể tăng bias nếu co quá mạnh.

### 11.2. L1 regularization (Lasso)

Lasso thêm penalty:

\[
\sum_{i=1}^{n}(y_i-\hat y_i)^2
+
\lambda\sum_{j=1}^{p}|\beta_j|.
\]

L1 có thể đưa một số hệ số về đúng 0, tạo mô hình thưa hơn. Khi các đặc trưng tương quan mạnh, lựa chọn biến có thể không ổn định giữa các mẫu train.

### 11.3. Pruning và giới hạn cây

Với decision tree, giới hạn `max_depth`, `min_samples_leaf` hoặc pruning giúp tránh chia quá chi tiết theo các mẫu hiếm. Lá có nhiều mẫu hơn thường tạo dự đoán ổn định hơn nhưng có thể bỏ lỡ cấu trúc nhỏ.

### 11.4. Early stopping

Với mô hình huấn luyện theo vòng lặp, có thể theo dõi validation metric và dừng khi hiệu quả không còn cải thiện. Validation phải được tách khỏi dữ liệu fit gradient; nếu dùng quá nhiều lần để điều chỉnh, vẫn có thể overfit validation.

### 11.5. Regularization không thay thế dữ liệu tốt

Penalty có thể kiểm soát variance nhưng không sửa nhãn sai có hệ thống, thiếu nhóm dữ liệu, leakage hoặc phân phối triển khai khác biệt. Cần xem regularization như một công cụ trong quy trình, không phải cách khắc phục mọi vấn đề dữ liệu.

## 12. Ensemble và tác động tới bias-variance

Ensemble kết hợp nhiều mô hình để cải thiện độ ổn định hoặc chất lượng dự đoán.

### 12.1. Bagging

Bagging huấn luyện nhiều mô hình trên các mẫu bootstrap hoặc các tập con khác nhau rồi tổng hợp dự đoán. Với những mô hình có variance cao như cây sâu, trung bình nhiều dự đoán có thể giảm variance.

Random Forest là ví dụ quen thuộc: mỗi cây được huấn luyện trên mẫu bootstrap và chỉ xem một tập con đặc trưng ở mỗi lần chia.

### 12.2. Boosting

Boosting xây dựng các mô hình tuần tự, mỗi bước tập trung sửa sai số còn lại của tổ hợp trước đó. Boosting có thể giảm bias của mô hình yếu, nhưng nếu cấu hình quá mạnh hoặc không regularize, nó cũng có thể overfit.

### 12.3. Vì sao ensemble không luôn tốt hơn?

Các mô hình thành phần có lỗi tương quan cao thì trung bình dự đoán có thể không giảm variance nhiều. Ensemble cũng tăng chi phí tính toán, độ phức tạp triển khai và khó giải thích hơn.

Cần đánh giá ensemble trên cùng split và metric với baseline đơn giản; không mặc định nhiều mô hình sẽ khái quát hóa tốt hơn.

## 13. Learning curve để chẩn đoán

Learning curve biểu diễn metric train và validation theo số lượng mẫu huấn luyện. Đây là công cụ quan trọng để hiểu liệu thêm dữ liệu có thể cải thiện mô hình hay cần thay đổi cấu trúc.

### 13.1. Trường hợp bias cao

Nếu train error và validation error đều cao, gần nhau và đã ổn định khi tăng số mẫu, mô hình có thể bị bias cao.

Có thể thử:

- Tăng độ linh hoạt của mô hình;
- Bổ sung đặc trưng có cơ sở;
- Thêm tương tác hoặc biểu diễn phi tuyến;
- Giảm regularization;
- Kiểm tra feature engineering và tối ưu.

Thêm dữ liệu cùng phân phối có thể giúp ít nếu mô hình không thể biểu diễn quan hệ cần học.

### 13.2. Trường hợp variance cao

Nếu train error thấp nhưng validation error cao, khoảng cách lớn và validation error giảm khi thêm mẫu, mô hình có thể bị variance cao.

Có thể thử:

- Thu thập thêm dữ liệu đại diện;
- Tăng regularization;
- Giảm độ phức tạp;
- Loại đặc trưng nhiễu hoặc rò rỉ;
- Dùng bagging hoặc mô hình ổn định hơn;
- Kiểm tra độ nhạy qua nhiều split.

### 13.3. Trường hợp cả hai đường đều cao

Nếu cả train và validation đều kém, có thể mô hình chưa học được tín hiệu, nhãn nhiễu, đặc trưng không đủ, bài toán hoặc metric chưa phù hợp. Trước khi tăng dữ liệu, hãy kiểm tra pipeline và baseline đơn giản để xác định lỗi đến từ đâu.

### 13.4. Trường hợp validation dao động

Nếu validation score thay đổi mạnh theo số mẫu hoặc split, có thể dữ liệu nhỏ, lớp hiếm hoặc các nhóm phụ thuộc chưa được chia đúng. Cần báo cáo trung bình và độ lệch chuẩn qua folds/seeds, đồng thời xem metric theo phân đoạn.

### 13.5. Đọc learning curve cẩn thận

Learning curve phụ thuộc cách tạo các tập con và split. Nếu mỗi tập con không đại diện, dao động có thể phản ánh thay đổi thành phần dữ liệu chứ không chỉ quy mô. Nên dùng cross-validation phù hợp và ghi rõ số mẫu, cách lấy mẫu, seed và metric.

## 14. Quy trình đánh giá tổng quát hóa

Một quy trình đáng tin cậy cần bảo đảm tập đánh giá mô phỏng đúng cách mô hình sẽ được dùng.

### 14.1. Train/validation/test

- Train dùng để fit tham số;
- Validation dùng để chọn mô hình, siêu tham số, threshold và quyết định dừng;
- Test chỉ dùng đánh giá cuối sau khi khóa quy trình.

Không lặp đi lặp lại việc chọn mô hình theo test score. Nếu làm vậy, test dần trở thành validation và kết quả cuối bị lạc quan.

### 14.2. K-fold cross-validation

Chia dữ liệu thành \(K\) folds. Mỗi lượt dùng một fold làm validation và các fold còn lại làm train; cuối cùng tổng hợp metric.

K-fold hữu ích khi dữ liệu không quá lớn và các mẫu độc lập, cùng phân phối. Với dữ liệu mất cân bằng, StratifiedKFold giúp giữ tỷ lệ lớp gần nhau trong các fold.

### 14.3. Grouped và time-series validation

- Dùng `GroupKFold` hoặc `GroupShuffleSplit` khi có nhiều mẫu thuộc cùng thực thể;
- Dùng `TimeSeriesSplit` hoặc time-based split khi dự đoán tương lai;
- Tránh random split nếu nó làm thông tin tương lai hoặc cùng thực thể lọt vào train.

Cách chia phải phản ánh câu hỏi triển khai: dự đoán mẫu mới của khách hàng cũ hay dự đoán cho khách hàng hoàn toàn mới là hai kịch bản khác nhau.

### 14.4. Preprocessing trong pipeline

Imputation, scaling, encoding, feature selection và PCA phải được fit trên phần train của mỗi fold. Dùng pipeline giúp tránh fit scaler hoặc chọn đặc trưng từ toàn bộ dữ liệu trước khi cross-validation.

Nếu dùng thống kê toàn bộ dữ liệu để tiền xử lý trước split, thông tin từ validation/test có thể ảnh hưởng mô hình dù nhãn chưa được sử dụng.

### 14.5. Metric phù hợp

Chọn metric theo chi phí sai lầm và mục tiêu:

- Regression: MAE, RMSE, \(R^2\), pinball loss;
- Classification: precision, recall, F1, ROC-AUC, PR-AUC, log loss;
- Imbalanced classification: macro F1, balanced accuracy, recall lớp quan trọng;
- Probability prediction: calibration, Brier score, log loss.

Một metric tổng thể tốt có thể che giấu lỗi ở nhóm hiếm hoặc nhóm có rủi ro cao. Nên xem cả metric tổng và metric theo phân đoạn.

## 15. Ví dụ Python: so sánh độ phức tạp mô hình

Ví dụ sau tạo dữ liệu hồi quy phi tuyến có nhiễu. Ta thử hồi quy đa thức ở nhiều bậc để quan sát sự khác nhau giữa lỗi train và lỗi validation chéo. Tập test được giữ riêng và chỉ dùng sau khi đã chọn cấu hình.

```python
import numpy as np

from sklearn.model_selection import (
    train_test_split,
    KFold,
    cross_val_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error

rng = np.random.default_rng(42)

X = rng.uniform(-3, 3, size=(600, 1))
y = np.sin(X[:, 0]) + 0.3 * X[:, 0] + rng.normal(
    loc=0.0,
    scale=0.25,
    size=len(X),
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=7,
)

cv = KFold(n_splits=5, shuffle=True, random_state=11)

results = []

for degree in [1, 2, 3, 5, 10, 15]:
    model = make_pipeline(
        PolynomialFeatures(
            degree=degree,
            include_bias=False,
        ),
        StandardScaler(),
        Ridge(alpha=1.0),
    )

    cv_negative_mse = cross_val_score(
        model,
        X_train,
        y_train,
        cv=cv,
        scoring="neg_mean_squared_error",
    )
    cv_mse = -cv_negative_mse.mean()

    model.fit(X_train, y_train)

    train_mse = mean_squared_error(
        y_train,
        model.predict(X_train),
    )

    results.append({
        "degree": degree,
        "train_mse": train_mse,
        "cv_mse": cv_mse,
        "cv_std": cv_negative_mse.std(),
    })

for row in results:
    print(row)

# Sau khi chọn cấu hình bằng CV, fit trên toàn bộ train.
# Chỉ dùng test để đánh giá cấu hình đã khóa.
chosen_degree = min(
    results,
    key=lambda row: row["cv_mse"],
)["degree"]

final_model = make_pipeline(
    PolynomialFeatures(
        degree=chosen_degree,
        include_bias=False,
    ),
    StandardScaler(),
    Ridge(alpha=1.0),
)
final_model.fit(X_train, y_train)

test_mse = mean_squared_error(
    y_test,
    final_model.predict(X_test),
)
print("Held-out test MSE:", test_mse)
```

Giải thích:

- Bậc đa thức thấp có thể không biểu diễn đủ quan hệ phi tuyến, dẫn tới bias;
- Bậc cao tăng độ linh hoạt và có thể khớp cả biến động ngẫu nhiên;
- Train MSE thường giảm khi tăng bậc, nhưng CV MSE mới là bằng chứng để lựa chọn độ phức tạp;
- StandardScaler được đặt trong pipeline để mỗi fold chỉ fit scaler trên phần train của fold đó;
- Test được giữ riêng cho đánh giá sau cùng.

Không mặc định một bậc đa thức cụ thể luôn là tốt nhất. Ví dụ chọn bậc có CV MSE thấp nhất trong danh sách ứng viên; trong thí nghiệm thực, cần xem thêm độ ổn định giữa folds, độ phức tạp và mục tiêu nghiệp vụ trước khi mở test.

## 16. Ví dụ Python: đọc learning curve

Đoạn code sau ước lượng train score và validation score theo số lượng mẫu. Nó dùng cross-validation trên tập train, không dùng test để chọn số mẫu hoặc cấu hình.

Ví dụ này tiếp nối đoạn code ở mục 15, sử dụng lại `X_train` và `y_train` đã được tạo từ cùng lần chia dữ liệu.

```python
import numpy as np

from sklearn.model_selection import KFold, learning_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.linear_model import Ridge

model = make_pipeline(
    PolynomialFeatures(degree=5, include_bias=False),
    StandardScaler(),
    Ridge(alpha=1.0),
)

cv = KFold(n_splits=5, shuffle=True, random_state=11)

train_sizes, train_scores, valid_scores = learning_curve(
    estimator=model,
    X=X_train,
    y=y_train,
    train_sizes=np.linspace(0.1, 1.0, 6),
    cv=cv,
    scoring="neg_mean_squared_error",
    shuffle=True,
    random_state=19,
)

train_mse = -train_scores.mean(axis=1)
valid_mse = -valid_scores.mean(axis=1)
valid_std = valid_scores.std(axis=1)

for size, train_error, valid_error, spread in zip(
    train_sizes,
    train_mse,
    valid_mse,
    valid_std,
):
    print({
        "n_train": size,
        "train_mse": train_error,
        "validation_mse": valid_error,
        "validation_score_std": spread,
    })
```

Khi đọc kết quả:

- Nếu train MSE và validation MSE đều cao, gần nhau và phẳng, xem lại bias, đặc trưng hoặc chất lượng dữ liệu;
- Nếu train MSE thấp nhưng validation MSE cao, xem lại variance, regularization và tính đại diện;
- Nếu validation MSE còn giảm khi tăng số mẫu, thêm dữ liệu cùng phân phối có thể hữu ích;
- Nếu validation MSE đã phẳng, thu thập thêm dữ liệu tương tự có thể đem lại lợi ích nhỏ.

learning_curve có thể trả các score theo fold; độ lệch chuẩn giữa folds cho biết một phần mức biến động do cách chia dữ liệu. Nó không thay thế kiểm tra drift hoặc đánh giá theo nhóm quan trọng.

## 17. Quy trình ra quyết định khi mô hình khái quát hóa kém

Khi validation/test error cao, không nên lập tức tăng dữ liệu hoặc đổi sang mô hình lớn hơn. Hãy chẩn đoán theo thứ tự:

1. **Kiểm tra định nghĩa bài toán:** target, thời điểm dự đoán, đơn vị quan sát và metric có đúng không?
2. **Kiểm tra leakage:** có trường nào chứa thông tin tương lai hoặc thông tin từ test không?
3. **Kiểm tra chất lượng dữ liệu:** missing, lỗi đo, nhãn sai, bản sao và ngoại lệ.
4. **Kiểm tra split:** có phản ánh người dùng mới, thời gian mới hoặc nhóm triển khai không?
5. **So sánh train và validation:** phân biệt bias cao với variance cao.
6. **Đọc learning curve:** xác định thêm dữ liệu có khả năng đem lại lợi ích không.
7. **Kiểm tra theo phân đoạn:** tìm nhóm hoặc lớp mà mô hình thất bại.
8. **Thử thay đổi có kiểm soát:** một lần thay độ phức tạp, regularization, đặc trưng hoặc dữ liệu.
9. **So sánh bằng cùng quy trình:** dùng cùng folds, metric và ngân sách để tránh kết luận do split.
10. **Khóa mô hình rồi đánh giá test:** chỉ mở test sau khi lựa chọn đã hoàn tất.

### 17.1. Ma trận gợi ý hành động

| Quan sát | Giả thuyết cần kiểm tra | Thí nghiệm phù hợp |
|---|---|---|
| Train và validation đều cao | Bias, thiếu đặc trưng hoặc nhãn nhiễu | Mô hình linh hoạt hơn, feature ablation, kiểm tra nhãn |
| Train thấp, validation cao | Variance hoặc leakage/split mismatch | Regularization, learning curve, group/time split |
| Score tốt tổng thể nhưng kém nhóm hiếm | Thiếu coverage hoặc metric che khuất | Báo cáo theo nhóm, lấy mẫu bổ sung có mục tiêu |
| CV tốt, test kém | Test khác phân phối hoặc chọn mô hình quá khớp validation | Kiểm tra drift, split theo thời gian, quy trình model selection |
| Score dao động mạnh giữa folds | Dữ liệu ít, phụ thuộc nhóm hoặc lớp hiếm | Repeated CV, group split, thu thập thêm nhóm độc lập |
| Thêm dữ liệu không cải thiện | Bias, nhãn sai hệ thống hoặc dữ liệu mới không có tín hiệu | Sửa định nghĩa, nhãn, đặc trưng và sampling |

### 17.2. Ưu tiên dữ liệu hay mô hình?

- Nếu lỗi đến từ nhãn sai, hãy sửa hướng dẫn và quy trình gán nhãn;
- Nếu thiếu nhóm quan trọng, hãy thu thập dữ liệu đại diện cho nhóm đó;
- Nếu đặc trưng thiếu thông tin, hãy bổ sung dữ liệu hoặc thay đổi cách đo;
- Nếu mô hình quá đơn giản, hãy tăng khả năng biểu diễn;
- Nếu mô hình quá nhạy, hãy regularize, giảm độ phức tạp hoặc tăng dữ liệu độc lập;
- Nếu phân phối thay đổi, hãy đánh giá lại mục tiêu và cập nhật dữ liệu theo thời gian.

Cần lưu bằng chứng cho mỗi quyết định. Không nên vừa đổi dữ liệu, mô hình, metric và split trong cùng một lần thử vì sẽ khó biết yếu tố nào tạo ra cải thiện.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ nhìn training error | Mô hình ghi nhớ dữ liệu nhưng không khái quát | Đánh giá trên validation/test độc lập |
| Cho rằng mô hình phức tạp luôn tốt hơn | Variance và overfitting có thể tăng | Chọn theo CV và độ ổn định |
| Cho rằng thêm dữ liệu luôn giải quyết được lỗi | Không sửa được bias, leakage hoặc nhãn sai hệ thống | Chẩn đoán nguyên nhân trước khi thu thập |
| Gộp nhiều bản ghi cùng thực thể vào random split | Leakage giữa train và test | Chia theo group nếu mục tiêu là thực thể mới |
| Random split cho bài toán dự báo tương lai | Thông tin tương lai lọt vào train | Dùng time-based split |
| Fit scaler/imputer trên toàn bộ dữ liệu | Thống kê validation/test ảnh hưởng preprocessing | Đặt preprocessing trong pipeline |
| Chỉ xem metric tổng thể | Nhóm hiếm hoặc rủi ro cao bị che khuất | Báo cáo metric theo lớp và phân đoạn |
| Xóa mọi outlier | Mất các trường hợp hiếm nhưng hợp lệ | Kiểm tra nguồn và tác động trước khi xử lý |
| Không kiểm tra nhãn | Mô hình học sai lệch của quy trình gán nhãn | Audit nhãn, guideline và adjudication |
| Dùng biến chỉ có sau thời điểm dự đoán | Kết quả đánh giá lạc quan giả tạo | Kiểm tra thời điểm khả dụng của từng feature |
| Chọn mô hình nhiều lần theo test | Test trở thành validation | Khóa lựa chọn trước khi đánh giá test |
| Cho rằng gap nhỏ luôn là tốt | Cả train và validation có thể đều kém | Xem mức lỗi tuyệt đối cùng gap |
| Đồng nhất nhiều dòng với nhiều mẫu độc lập | Đánh giá thấp bất định | Xem dependence và effective sample size |
| Bỏ qua drift | Hiệu quả lịch sử không phản ánh hiện tại | Theo dõi phân phối và đánh giá theo thời gian |

## 19. Bài tập tự luyện

### Bài 1 – Chẩn đoán bias và variance

Một mô hình hồi quy có kết quả:

| Mô hình | Train RMSE | Validation RMSE |
|---|---:|---:|
| A | 18.2 | 19.1 |
| B | 4.5 | 15.8 |
| C | 8.0 | 8.7 |

1. Mô hình nào có dấu hiệu bias cao?
2. Mô hình nào có dấu hiệu variance cao?
3. Mô hình nào có vẻ cân bằng hơn?
4. Cần kiểm tra thêm điều gì trước khi chọn mô hình C?

### Bài 2 – Phân rã sai số

Tại một giá trị đặc trưng \(x\), giả sử:

- Bias của dự đoán là 0.2;
- Variance của dự đoán qua các tập train là 0.10;
- Irreducible noise variance là 0.25.

1. Tính bias bình phương.
2. Tính expected squared error theo phân rã bias-variance.
3. Nếu thêm dữ liệu làm variance giảm còn 0.04 nhưng bias và noise giữ nguyên, expected squared error mới là bao nhiêu?
4. Vì sao tăng dữ liệu không loại bỏ noise variance trong giả định này?

### Bài 3 – Vai trò của dữ liệu

Một mô hình được huấn luyện trên 500.000 giao dịch, phần lớn đến từ khách hàng ở thành phố lớn. Khi triển khai ở khu vực nông thôn, recall giảm mạnh.

1. Vì sao số lượng dữ liệu lớn chưa bảo đảm khả năng khái quát ở khu vực mới?
2. Đây có thể là sampling bias hoặc distribution shift như thế nào?
3. Cần thu thập thêm dữ liệu gì?
4. Thiết kế cách đánh giá để kiểm tra cải thiện ở khu vực nông thôn mà vẫn theo dõi hiệu quả tổng thể.

### Bài 4 – Đọc learning curve

Một learning curve cho thấy train error thấp và gần như không đổi, validation error cao hơn nhưng giảm đều khi tăng số mẫu.

1. Giả thuyết bias hay variance nào phù hợp hơn?
2. Thêm dữ liệu có thể giúp không?
3. Cần thử thêm biện pháp nào để giảm gap?
4. Vì sao cần kiểm tra độ đại diện của các tập con dùng để tạo learning curve?

### Bài 5 – Thiết kế đánh giá tổng quát hóa

Một hệ thống dự đoán khả năng khách hàng rời bỏ dịch vụ. Mỗi khách hàng có nhiều bản ghi theo tháng và mục tiêu là dự đoán rời bỏ trong tháng tiếp theo.

1. Vì sao random split theo từng hàng có thể gây leakage?
2. Đề xuất cách chia theo khách hàng và thời gian.
3. Nêu những trường nào có nguy cơ chứa thông tin tương lai.
4. Chọn metric phù hợp nếu tỷ lệ rời bỏ thấp.
5. Đề xuất cách báo cáo metric theo thời gian và nhóm khách hàng.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Mô hình A có cả train và validation RMSE cao, gap nhỏ, phù hợp dấu hiệu bias/underfitting. Mô hình B có train error rất thấp nhưng validation error cao hơn nhiều, phù hợp dấu hiệu variance/overfitting. Mô hình C có hai lỗi thấp và gần nhau nhất trong bảng. Trước khi chọn C, cần kiểm tra split có đại diện cho triển khai không, leakage, metric theo nhóm, độ ổn định qua folds và test độc lập.

**Bài 2.** Bias bình phương là \(0.2^2=0.04\). Expected squared error là \(0.04+0.10+0.25=0.39\). Khi variance giảm còn 0.04, tổng mới là \(0.04+0.04+0.25=0.33\). Noise variance biểu diễn biến động của kết quả không giải thích được từ \(X\) theo giả định; thêm mẫu giúp ước lượng hàm trung bình tốt hơn nhưng không loại bỏ phần ngẫu nhiên nội tại đó.

**Bài 3.** Dữ liệu lớn chủ yếu từ thành phố lớn không đại diện cho điều kiện nông thôn. Phân phối đặc trưng có thể thay đổi (covariate shift), hoặc quan hệ giữa đặc trưng và rời bỏ cũng khác (concept drift). Cần thu thập mẫu có nhãn từ khu vực nông thôn, thời gian và nhóm dịch vụ liên quan. Giữ test theo thời gian hoặc theo khu vực, báo cáo recall/precision từng khu vực và metric tổng có trọng số theo phân phối triển khai.

**Bài 4.** Train error thấp và validation error cao gợi ý variance. Validation error giảm khi tăng số mẫu cho thấy thêm dữ liệu đại diện có thể giúp. Có thể thử regularization, giảm độ phức tạp, loại đặc trưng nhiễu và kiểm tra leakage. Nếu tập con thay đổi mạnh về tỷ lệ lớp hoặc nhóm, learning curve có thể phản ánh thay đổi thành phần chứ không chỉ tác động của số lượng.

**Bài 5.** Random split có thể đưa các tháng của cùng khách hàng vào cả train và test, đồng thời để thông tin gần tương lai lọt vào train. Có thể chọn mốc thời gian: huấn luyện trên các tháng trước, validation trên giai đoạn kế tiếp, test trên giai đoạn sau cùng; nếu mục tiêu là khách hàng mới, kết hợp group split theo customer ID. Kiểm tra trạng thái hủy sau tháng dự đoán, số lần liên hệ sau đó, doanh thu tương lai và trường được cập nhật sau khi khách đã rời bỏ. Với lớp hiếm, xem PR-AUC, recall, precision, F1 và calibration; báo cáo theo cohort thời gian và phân đoạn khách hàng.

</details>

## 20. Mẫu đặc tả thí nghiệm đánh giá khả năng khái quát hóa

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Câu hỏi dự đoán, đơn vị quan sát và quần thể triển khai |
| Target | Định nghĩa nhãn, thời điểm và horizon dự đoán |
| Dữ liệu | Nguồn, snapshot, khoảng thời gian và số mẫu |
| Lấy mẫu | Sampling frame, phân tầng, nhóm thiếu đại diện |
| Chất lượng | Missing, outlier, duplicate, lỗi đo và nhiễu nhãn |
| Đặc trưng | Ý nghĩa, thời điểm khả dụng, tương tác và leakage risk |
| Split | Train/validation/test, group/time rule và random seed |
| Baseline | Mô hình đơn giản và metric tham chiếu |
| Độ phức tạp | Model family, hyperparameters và regularization |
| Bias/variance | Train/validation gap, learning curve và độ ổn định |
| Metric | Metric chính, metric phụ và chi phí sai lầm |
| Phân đoạn | Lớp hiếm, nhóm khách hàng, thời gian và khu vực |
| Dữ liệu bổ sung | Số mẫu cần thêm, nguồn và tiêu chí đại diện |
| Drift | Theo dõi \(P(X)\), \(P(Y)\), \(P(Y\mid X)\) hoặc proxy |
| Kết quả | Trung bình, độ lệch chuẩn, confidence interval và test score |
| Giới hạn | Noise, bias dữ liệu, nhóm chưa được đánh giá |
| Tái lập | Code, pipeline, data version, seed và model artifact |

**Nguyên tắc cốt lõi:** Bias phản ánh sai lệch có hệ thống của mô hình; variance phản ánh độ nhạy với tập huấn luyện; irreducible noise là phần biến động còn lại theo các đặc trưng đã quan sát. Độ phức tạp mô hình tạo ra sự đánh đổi giữa bias và variance, còn dữ liệu quyết định mô hình có thể học và khái quát đến đâu. Thêm dữ liệu thường giảm variance khi mẫu mới độc lập và đại diện, nhưng không tự sửa bias, nhãn sai có hệ thống, leakage hoặc distribution shift. Hãy chẩn đoán bằng train/validation error, learning curve, cross-validation và metric theo phân đoạn; sau đó thay đổi mô hình hoặc dữ liệu theo bằng chứng và giữ test độc lập cho đánh giá cuối cùng.
