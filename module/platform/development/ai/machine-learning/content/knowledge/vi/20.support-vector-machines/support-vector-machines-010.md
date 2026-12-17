# So sánh SVM với logistic regression, kNN và mô hình cây

## Mục tiêu học tập

Trong chương **Máy vector hỗ trợ** của module **AI_MACHINE_LEARNING**, SVM là một trong nhiều phương pháp học máy cổ điển dùng cho phân loại. Để chọn mô hình phù hợp, cần hiểu SVM khác gì với logistic regression, k-nearest neighbors (kNN) và cây quyết định hoặc các mô hình cây tổ hợp.

Sau bài học, bạn có thể:

1. Giải thích nguyên lý dự đoán của SVM, logistic regression, kNN và mô hình cây.
2. So sánh ranh giới quyết định, hàm mất mát, cách xử lý phi tuyến và cách tạo đầu ra xác suất.
3. Phân tích tác động của kích thước dữ liệu, số chiều, thang đo, outlier, dữ liệu thiếu và mất cân bằng lớp.
4. Đánh giá chi phí huấn luyện, dự đoán, bộ nhớ và khả năng mở rộng của từng nhóm mô hình.
5. Chọn mô hình baseline và thiết kế thí nghiệm so sánh công bằng trên cùng dữ liệu.
6. Dùng pipeline, cross-validation và metric phù hợp để tránh data leakage.
7. Diễn giải kết quả theo mục tiêu dự đoán, độ tin cậy, khả năng giải thích và điều kiện triển khai.

**Nguyên tắc quan trọng:** Không có mô hình nào tốt nhất cho mọi dữ liệu. Lựa chọn cần dựa trên cách dữ liệu được tạo, mục tiêu nghiệp vụ, chi phí của từng loại lỗi và kết quả đánh giá ngoài mẫu.

## 1. Bốn nhóm mô hình giải quyết cùng bài toán theo cách nào?

Giả sử ta cần phân loại một yêu cầu hỗ trợ vào một trong các lớp: tài khoản, thanh toán, giao hàng hoặc kỹ thuật. Mỗi hàng dữ liệu được biểu diễn bởi vector đặc trưng $\mathbf x$ và nhãn $y$.

Bốn nhóm mô hình có cách học khác nhau:

| Mô hình | Ý tưởng chính | Cách tạo dự đoán |
| --- | --- | --- |
| SVM | Tìm ranh giới có margin lớn, kiểm soát vi phạm bằng regularization | Dấu hoặc lớp có score quyết định phù hợp |
| Logistic regression | Mô hình hóa log-odds/xác suất bằng hàm sigmoid hoặc softmax | Chọn lớp có xác suất lớn nhất hoặc áp dụng threshold |
| kNN | Dựa vào các quan sát gần nhất trong không gian đặc trưng | Bỏ phiếu nhãn hoặc tổng hợp giá trị láng giềng |
| Cây quyết định / mô hình cây | Chia không gian thành các vùng bằng chuỗi điều kiện | Đi theo nhánh cây tới lá và lấy lớp/giá trị ở lá |

Cả bốn đều có thể dùng cho phân loại, nhưng chúng tạo ra ranh giới và đầu ra khác nhau. Logistic regression ở đây là **mô hình phân loại**, không phải hồi quy giá trị số như linear regression.

## 2. SVM: tối đa hóa margin

### 2.1. Nguyên lý

Với phân loại nhị phân, SVM tuyến tính dùng hàm quyết định:

\[
f(\mathbf x)=\mathbf w^\top\mathbf x+b.
\]

Ranh giới là siêu phẳng:

\[
\mathbf w^\top\mathbf x+b=0.
\]

SVM tìm ranh giới có margin lớn giữa các lớp. Trong hard-margin, dữ liệu phải phân tách hoàn hảo. Trong soft-margin, mô hình cho phép một số điểm nằm trong margin hoặc bị phân loại sai, với mức phạt được điều khiển bởi $C$.

Một dạng mục tiêu soft-margin:

\[
\min_{\mathbf w,b,\boldsymbol\xi}
\frac12\|\mathbf w\|_2^2+C\sum_i\xi_i
\]

với các ràng buộc:

\[
y_i(\mathbf w^\top\mathbf x_i+b)\ge1-\xi_i,
\qquad \xi_i\ge0.
\]

SVM thường dùng hinge loss; các điểm gần biên hoặc vi phạm margin có vai trò quan trọng trong nghiệm và được gọi là support vectors.

### 2.2. Tuyến tính và kernel

- **Linear SVM:** tạo ranh giới tuyến tính trong không gian đặc trưng hiện tại.
- **Kernel SVM:** dùng kernel như RBF hoặc polynomial để tạo ranh giới phi tuyến trong không gian đầu vào.

Kernel RBF thường dùng khoảng cách giữa các điểm để tạo độ linh hoạt. Tham số gamma điều khiển phạm vi ảnh hưởng của một điểm; gamma quá lớn có thể tạo vùng ảnh hưởng rất cục bộ và overfit.

### 2.3. Điểm mạnh và giới hạn

SVM thường là lựa chọn đáng thử khi số chiều lớn, đặc trưng được scale phù hợp và ranh giới có thể được mô tả tốt bằng một siêu phẳng hoặc kernel đã chọn. Linear SVM đặc biệt hữu ích với biểu diễn thưa, chẳng hạn TF-IDF trong phân loại văn bản.

Giới hạn cần lưu ý:

- Nhạy với scale đặc trưng; thường cần chuẩn hóa trong pipeline.
- C và tham số kernel cần được chọn bằng validation.
- Score từ decision function không phải xác suất.
- Kernel SVM có thể tốn nhiều thời gian và bộ nhớ khi số mẫu tăng lớn.
- Diễn giải mô hình kernel thường khó hơn linear SVM.

## 3. Logistic regression: tối ưu xác suất phân loại

### 3.1. Nguyên lý nhị phân

Logistic regression tạo logit tuyến tính:

\[
z=\mathbf w^\top\mathbf x+b
\]

và chuyển thành xác suất lớp dương bằng sigmoid:

\[
P(Y=1\mid\mathbf x)
=\sigma(z)=\frac1{1+\exp(-z)}.
\]

Với hai lớp, dự đoán có thể dùng threshold 0,5 hoặc threshold khác được chọn theo chi phí false positive/false negative.

Với nhiều lớp, multinomial logistic regression dùng softmax:

\[
P(Y=k\mid\mathbf x)
=\frac{\exp(z_k)}
{\sum_j\exp(z_j)}.
\]

Các tham số thường được học bằng cách tối thiểu hóa log loss/cross-entropy, có thể kết hợp regularization L1 hoặc L2.

### 3.2. Ranh giới và diễn giải

Trong phân loại nhị phân, ranh giới tại threshold 0,5 tương ứng $z=0$, do đó là một siêu phẳng tuyến tính. Với đa lớp, các ranh giới giữa cặp lớp cũng tuyến tính theo đặc trưng.

Hệ số có thể diễn giải theo log-odds khi giữ các biến khác không đổi. Với một hệ số $\beta_j$, tăng một đơn vị ở $x_j$ làm log-odds thay đổi $\beta_j$; odds được nhân với $\exp(\beta_j)$. Cách diễn giải phụ thuộc đơn vị, mã hóa, tương quan và đặc tả mô hình; nó không tự chứng minh tác động nhân quả.

### 3.3. Điểm mạnh và giới hạn

- Là baseline mạnh, nhanh và thường dễ huấn luyện.
- Có đầu ra xác suất trực tiếp qua sigmoid/softmax.
- Hệ số dễ kiểm tra hơn mô hình kernel hoặc tổ hợp cây.
- Thường hoạt động tốt với dữ liệu nhiều chiều, thưa và regularization phù hợp.
- Ranh giới cơ bản là tuyến tính; cần feature engineering hoặc mô hình khác khi quan hệ phức tạp.
- Xác suất đầu ra không tự động được calibration hoàn hảo.
- Scaling hữu ích khi regularization được dùng và các feature có đơn vị rất khác nhau.

## 4. k-nearest neighbors: dự đoán từ vùng lân cận

### 4.1. Nguyên lý

kNN lưu các quan sát huấn luyện. Với một điểm mới, mô hình tính khoảng cách tới dữ liệu train, chọn $k$ láng giềng gần nhất và tổng hợp nhãn của chúng.

Trong phân loại, một quy tắc đơn giản là bỏ phiếu đa số:

\[
\hat y=\operatorname{mode}\{y_i:i\in N_k(\mathbf x)\}.
\]

Có thể dùng trọng số khoảng cách để điểm gần ảnh hưởng mạnh hơn. Trong hồi quy, kNN lấy trung bình hoặc trung bình có trọng số các giá trị mục tiêu của láng giềng.

### 4.2. Ranh giới quyết định

kNN tạo ranh giới cục bộ, phụ thuộc dữ liệu train, metric và số láng giềng. Ranh giới có thể phức tạp và không tuyến tính ngay cả khi không dùng kernel.

### 4.3. Điểm mạnh và giới hạn

- Trực giác đơn giản; có thể giải thích dự đoán bằng các ví dụ gần nhất.
- Không cần giả định một dạng phương trình toàn cục.
- Có thể mô tả ranh giới cục bộ phức tạp.
- Nhạy với scale, metric và đặc trưng nhiễu.
- Chi phí dự đoán và bộ nhớ có thể cao vì cần tìm láng giềng trong dữ liệu train.
- Dễ gặp curse of dimensionality khi số chiều lớn.
- $k$ nhỏ dễ nhạy nhiễu; $k$ lớn có thể làm mất cấu trúc cục bộ.
- Khoảng cách lớn tới mọi láng giềng là dấu hiệu cần thận trọng với dự đoán.

## 5. Cây quyết định và mô hình cây tổ hợp

### 5.1. Cây quyết định

Cây quyết định chia không gian đặc trưng bằng các câu hỏi như:

- Diện tích lớn hơn 60 m² không?
- Số lần giao dịch trong tuần vượt 5 không?
- Có xuất hiện từ khóa cụ thể không?

Mỗi nút chọn một đặc trưng và ngưỡng chia để làm các nhóm con thuần hơn theo tiêu chí như Gini impurity hoặc entropy. Dự đoán được tạo ở nút lá bằng lớp đa số hoặc giá trị mục tiêu tổng hợp.

Cây tạo ranh giới từng đoạn, thường song song với trục đặc trưng trong không gian số. Cấu trúc này có thể mô tả tương tác và phi tuyến mà không cần chuẩn hóa feature.

### 5.2. Random forest và boosting

**Random forest** huấn luyện nhiều cây trên các mẫu bootstrap và tập con đặc trưng ngẫu nhiên, sau đó tổng hợp dự đoán. Cách kết hợp này thường giảm variance so với một cây đơn.

**Gradient boosting** xây dựng các cây tuần tự, mỗi bước cải thiện lỗi của mô hình trước. Các thư viện phổ biến có thể đạt hiệu năng tốt trên dữ liệu bảng, nhưng cần điều chỉnh learning rate, số cây, độ sâu và regularization.

Mô hình cây tổ hợp không đơn giản để diễn giải như một cây nhỏ. Feature importance và SHAP có thể hỗ trợ phân tích, nhưng mỗi phương pháp có giới hạn và không chứng minh quan hệ nhân quả.

### 5.3. Điểm mạnh và giới hạn

- Bắt được tương tác và quan hệ phi tuyến mà ít cần feature scaling.
- Cây đơn có thể giải thích bằng đường đi từ gốc tới lá.
- Random forest và boosting thường mạnh trên dữ liệu bảng hỗn hợp.
- Cây đơn dễ overfit nếu không giới hạn độ sâu/số lá.
- Mô hình tổ hợp khó giải thích toàn cục hơn một cây đơn hoặc logistic regression.
- Dữ liệu phân loại cần được mã hóa theo yêu cầu estimator; không tự coi mã integer là thứ bậc có ý nghĩa.
- Cách xử lý missing phụ thuộc loại cây và thư viện; cần kiểm tra khả năng của estimator cụ thể.

## 6. So sánh trực tiếp theo tiêu chí

| Tiêu chí | SVM | Logistic regression | kNN | Cây / mô hình cây |
| --- | --- | --- | --- | --- |
| Cơ chế | Margin và hinge loss; kernel nếu cần | Sigmoid/softmax và log loss | Láng giềng theo metric | Chia vùng bằng điều kiện |
| Ranh giới | Tuyến tính hoặc phi tuyến qua kernel | Tuyến tính theo feature | Cục bộ, có thể phức tạp | Từng đoạn, có tương tác |
| Scale feature | Quan trọng | Hữu ích, nhất là với regularization | Rất quan trọng với metric khoảng cách | Thường không cần |
| Dữ liệu nhiều chiều | Linear SVM thường phù hợp | Thường phù hợp với regularization | Có thể suy giảm do curse of dimensionality | Có thể cần chọn feature; nhiều chiều nhiễu gây khó |
| Số mẫu lớn | Linear SVM có thể mở rộng tốt; kernel SVM đắt hơn | Thường mở rộng tốt | Lưu trữ/tìm kiếm dự đoán có thể đắt | Tùy loại cây, số cây và độ sâu |
| Phi tuyến | Kernel hoặc feature transform | Cần feature transform | Tự tạo ranh giới cục bộ | Tự mô hình hóa bằng các phép chia |
| Xác suất | Score mặc định; cần calibration nếu cần xác suất | Có xác suất sigmoid/softmax, vẫn nên kiểm tra calibration | Tỷ lệ phiếu có thể dùng làm ước lượng cục bộ | Có thể lấy tần suất/vote ở lá hoặc ensemble; cần kiểm tra calibration |
| Giải thích | Linear SVM có hệ số; kernel khó hơn | Hệ số và odds ratio | Xem các láng giềng cụ thể | Cây đơn dễ theo dõi; ensemble khó hơn |
| Nhạy outlier | Có thể nhạy, phụ thuộc C và kernel | Có thể bị điểm ảnh hưởng lớn | Điểm gần bất thường ảnh hưởng trực tiếp | Chia nhánh có thể bị ảnh hưởng; ensemble giảm một phần variance |
| Thiếu dữ liệu | Cần impute hoặc estimator hỗ trợ | Cần impute | Cần xử lý trước khi tính khoảng cách | Phụ thuộc estimator/thư viện |

Bảng này mô tả xu hướng chung, không phải bảo đảm cho mọi triển khai. Solver, phiên bản thư viện, cấu hình, kích thước dữ liệu và cách tiền xử lý đều có thể thay đổi kết quả.

## 7. Chọn mô hình theo đặc điểm dữ liệu và yêu cầu

### 7.1. Dữ liệu văn bản nhiều chiều, thưa

Với TF-IDF có hàng chục nghìn đặc trưng, logistic regression và linear SVM thường là hai baseline đáng thử:

- Cả hai có thể xử lý biểu diễn sparse hiệu quả.
- Logistic regression tối ưu log loss và cung cấp xác suất sigmoid/softmax.
- Linear SVM tối ưu margin và thường dùng decision score.
- RBF SVM hoặc kNN có thể tốn kém hoặc kém phù hợp hơn khi số chiều rất lớn.

Cần thử trên cùng split, cùng vectorizer và đánh giá theo macro F1 nếu lớp mất cân bằng.

### 7.2. Dữ liệu bảng có quan hệ phi tuyến và tương tác

Với dữ liệu bảng có tương tác phức tạp, random forest hoặc gradient boosting thường là ứng viên mạnh vì có thể học các phép chia phi tuyến mà không cần khai báo mọi tương tác.

Tuy nhiên, logistic regression hoặc linear SVM vẫn có thể cạnh tranh nếu feature engineering tốt, dữ liệu nhỏ hoặc cần mô hình gọn. Không nên mặc định boosting luôn thắng; hãy so với baseline đơn giản và kiểm tra validation/test.

### 7.3. Dữ liệu nhỏ, ranh giới gần tuyến tính

Logistic regression và linear SVM thường là điểm bắt đầu hợp lý. Chúng có ít bậc tự do hơn kNN hoặc cây sâu, có thể ổn định hơn khi số mẫu hạn chế.

Nếu có bằng chứng về quan hệ phi tuyến, thử SVM RBF hoặc cây có giới hạn độ sâu. Cần dùng cross-validation phù hợp vì metric trên một split nhỏ có thể dao động lớn.

### 7.4. Cần giải thích quy tắc nghiệp vụ

- Logistic regression: hệ số, dấu, odds ratio và tác động có điều kiện.
- Cây đơn: các điều kiện trên đường đi tới lá.
- Linear SVM: hệ số xác định hướng ranh giới và margin, nhưng score không phải xác suất.
- kNN: các quan sát gần nhất tạo ra dự đoán.
- Random forest/boosting: cần công cụ giải thích bổ sung; feature importance không tự cho biết tác động nhân quả.

Chọn hình thức giải thích phù hợp với người sử dụng và quyết định cần đưa ra. Một mô hình dễ giải thích vẫn cần được đánh giá độ chính xác và độ ổn định.

### 7.5. Cần xác suất và quyết định theo chi phí

Logistic regression thường thuận tiện vì cung cấp xác suất trực tiếp từ sigmoid/softmax. Nhưng calibration phải được kiểm tra.

SVM cần calibration nếu cần xác suất. kNN có thể dùng tỷ lệ láng giềng theo lớp, còn cây/forest có thể dùng tần suất hoặc vote; những đầu ra này cũng không mặc nhiên calibrated.

Nếu false negative và false positive có chi phí khác nhau, hãy chọn threshold hoặc hành động dựa trên validation và ma trận chi phí, không mặc định threshold 0,5 hay argmax là tối ưu nghiệp vụ.

## 8. Đánh giá công bằng: cùng dữ liệu, cùng giao thức

### 8.1. Xác định câu hỏi trước khi chạy mô hình

Trước khi so sánh, cần chốt:

- Dự đoán cho quan sát mới từ cùng phân phối hay cho nhóm/thời gian chưa thấy?
- Một nhãn duy nhất hay nhiều nhãn?
- Lỗi nào đắt hơn?
- Có cần xác suất calibrated không?
- Mô hình chạy online, batch hay tại thiết bị biên?
- Giới hạn latency, bộ nhớ và khả năng cập nhật là gì?

Nếu mục tiêu khác nhau, thứ hạng mô hình có thể thay đổi.

### 8.2. Chia train, validation và test

Một quy trình phổ biến:

1. Tách test trước và giữ riêng.
2. Dùng train và cross-validation/validation để chọn mô hình, feature và hyperparameter.
3. Đóng băng pipeline và quy tắc quyết định.
4. Đánh giá cuối cùng trên test.

Với dữ liệu có cấu trúc:

- **Thời gian:** dùng chronological split hoặc rolling-origin.
- **Nhóm:** dùng group split để các mẫu cùng khách hàng/thiết bị không rò giữa train và test khi mục tiêu là nhóm mới.
- **Không gian:** cân nhắc chia theo khu vực nếu cần khái quát sang vùng chưa thấy.
- **Dữ liệu độc lập:** stratified split có thể giữ tỷ lệ lớp.

Không dùng random split một cách máy móc khi nó không mô phỏng cách mô hình được sử dụng.

### 8.3. Tiền xử lý phải nằm trong pipeline

Imputer, scaler, encoder và feature selection có thể học thống kê từ dữ liệu. Chúng phải được fit trong từng fold train, rồi transform validation/test.

Một pipeline công bằng có thể có các nhánh tiền xử lý khác nhau:

- Logistic/SVM/kNN: impute, encode, scale các feature số phù hợp.
- Cây: impute/encode theo yêu cầu estimator; thường không cần scale số.
- Tất cả mô hình: dùng cùng tập dữ liệu, nhãn, split và quy tắc đánh giá.

Không nhất thiết ép mọi mô hình dùng một scaler nếu điều đó không phù hợp với thuật toán. Công bằng nghĩa là mỗi mô hình được tiền xử lý hợp lý, nhưng chỉ học từ dữ liệu train và được đánh giá trên cùng các quan sát.

## 9. Chọn metric theo mục tiêu

### 9.1. Accuracy

\[
Accuracy=\frac{\text{số dự đoán đúng}}{\text{tổng số quan sát}}.
\]

Dễ hiểu nhưng có thể gây hiểu nhầm khi lớp mất cân bằng. Một mô hình dự đoán lớp phổ biến cho mọi quan sát có thể đạt accuracy cao mà bỏ sót lớp hiếm.

### 9.2. Precision, recall và F1

\[
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN}.
\]

\[
F1=2\frac{Precision\cdot Recall}{Precision+Recall}.
\]

- Precision quan trọng khi dự đoán dương sai gây chi phí cao.
- Recall quan trọng khi bỏ sót mẫu dương gây hậu quả lớn.
- F1 cân bằng precision và recall, nhưng không phản ánh mọi loại chi phí.

Với nhiều lớp, báo cáo metric theo từng lớp và macro/weighted average. Macro cho mỗi lớp trọng số như nhau; weighted chịu ảnh hưởng nhiều hơn từ lớp phổ biến.

### 9.3. Balanced accuracy và ROC-AUC

Balanced accuracy là trung bình recall của các lớp, hữu ích khi lớp mất cân bằng.

ROC-AUC nhị phân đo khả năng xếp hạng mẫu dương cao hơn mẫu âm qua nhiều threshold. Với đa lớp cần quy ước OvR hoặc OvO và cách average. Không so ROC-AUC giữa các mô hình nếu cách tính hoặc tập lớp khác nhau.

### 9.4. Log loss và calibration

Log loss đánh giá xác suất dành cho nhãn đúng. Chỉ so sánh khi các mô hình cung cấp xác suất có ý nghĩa trên cùng lớp và thứ tự lớp. Với SVM, cần calibration trước nếu muốn so xác suất.

Calibration đánh giá xác suất dự đoán có khớp tần suất thực nghiệm không. Xác suất 0,8 nên tương ứng với khoảng 80% đúng trong nhóm dự đoán tương tự nếu calibration tốt. Cần dùng dữ liệu hiệu chỉnh độc lập với test cuối.

### 9.5. Độ trễ và bộ nhớ

Một mô hình accuracy cao nhưng không đáp ứng latency hoặc memory budget có thể không triển khai được. Báo cáo nên đo:

- Thời gian fit.
- Thời gian dự đoán trên batch đại diện.
- Bộ nhớ mô hình và dữ liệu cần giữ.
- Throughput khi có nhiều truy vấn.
- Chi phí cập nhật khi dữ liệu mới đến.

Đo trên cùng phần cứng, cùng batch size và cùng cách tính preprocessing. Không dùng một lần chạy đơn lẻ làm kết luận hiệu năng nếu thời gian dao động lớn.

## 10. Ví dụ Python: benchmark các bộ phân loại

Ví dụ dưới đây dùng Iris để minh họa cách so sánh logistic regression, linear SVM, RBF SVM, kNN, decision tree và random forest trên cùng một train/test split. Iris là dữ liệu nhỏ, sạch và cân bằng tương đối; kết quả không đại diện cho bài toán thực tế khác.

### 10.1. Tạo split và định nghĩa pipeline

~~~python
import pandas as pd
from time import perf_counter

from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
)
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

X, y = load_iris(return_X_y=True)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

models = {
    "logistic": make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=2000),
    ),
    "linear_svm": make_pipeline(
        StandardScaler(),
        SVC(kernel="linear", C=1.0),
    ),
    "rbf_svm": make_pipeline(
        StandardScaler(),
        SVC(kernel="rbf", C=1.0, gamma="scale"),
    ),
    "knn": make_pipeline(
        StandardScaler(),
        KNeighborsClassifier(n_neighbors=5),
    ),
    "decision_tree": DecisionTreeClassifier(
        max_depth=4,
        random_state=42,
    ),
    "random_forest": RandomForestClassifier(
        n_estimators=300,
        random_state=42,
    ),
}
~~~

Các mô hình dựa trên khoảng cách hoặc regularization được scale trong pipeline. Cây quyết định và random forest không cần StandardScaler trong ví dụ này.

### 10.2. Fit và đo metric trên cùng test

~~~python
results = []

for name, estimator in models.items():
    start_fit = perf_counter()
    estimator.fit(X_train, y_train)
    fit_seconds = perf_counter() - start_fit

    start_predict = perf_counter()
    prediction = estimator.predict(X_test)
    predict_seconds = perf_counter() - start_predict

    results.append({
        "model": name,
        "accuracy": accuracy_score(y_test, prediction),
        "balanced_accuracy": balanced_accuracy_score(
            y_test, prediction
        ),
        "macro_f1": f1_score(
            y_test, prediction, average="macro"
        ),
        "fit_seconds": fit_seconds,
        "predict_seconds": predict_seconds,
    })

results_table = (
    pd.DataFrame(results)
    .sort_values("macro_f1", ascending=False)
)

print(results_table)
~~~

Đây là benchmark minh họa. Thời gian chạy trên dataset nhỏ có thể bị chi phối bởi overhead khởi tạo thư viện và không đại diện latency khi triển khai. Với dữ liệu thực, cần lặp phép đo trên batch đại diện và phần cứng mục tiêu.

### 10.3. Chọn siêu tham số bằng cross-validation

Không nên dùng kết quả test để chọn C, gamma, k hoặc độ sâu cây. Ví dụ dưới đây chọn tham số cho SVM RBF trên train bằng GridSearchCV:

~~~python
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

svm_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("svm", SVC(kernel="rbf")),
])

parameter_grid = {
    "svm__C": [0.1, 1, 10, 100],
    "svm__gamma": ["scale", 0.01, 0.1, 1],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    svm_pipeline,
    parameter_grid,
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
)

search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV macro F1:", search.best_score_)

selected_model = search.best_estimator_
final_prediction = selected_model.predict(X_test)
print(
    "Test macro F1:",
    f1_score(y_test, final_prediction, average="macro"),
)
~~~

Scaler nằm trong pipeline nên được fit lại trong từng fold. Sau khi chọn cấu hình trên train, test chỉ được dùng để đánh giá cuối. Với dữ liệu thời gian/nhóm, thay StratifiedKFold bằng splitter phù hợp.

## 11. Mở rộng: so sánh khi mục tiêu là hồi quy

Logistic regression là thuật toán phân loại; không dùng nó như mô hình hồi quy giá trị số liên tục. Nếu bài toán là hồi quy, có thể so sánh các mô hình tương ứng:

| Nhóm ý tưởng | Mô hình hồi quy |
| --- | --- |
| SVM | SVR hoặc LinearSVR |
| Mô hình tuyến tính | LinearRegression, Ridge, Lasso |
| kNN | KNeighborsRegressor |
| Cây | DecisionTreeRegressor, RandomForestRegressor, GradientBoostingRegressor |

Các metric thường dùng gồm MAE, RMSE và $R^2$. Quy trình so sánh vẫn cần cùng split, pipeline fit trên train và đánh giá theo đúng cấu trúc thời gian/nhóm. Không so trực tiếp chỉ số phân loại với chỉ số hồi quy vì chúng đo các mục tiêu khác nhau.

## 12. Ma trận quyết định thực tế

Bảng sau là gợi ý bắt đầu thử nghiệm, không phải quy tắc chọn tự động:

| Bối cảnh | Mô hình nên đưa vào baseline | Lý do cần thử |
| --- | --- | --- |
| Văn bản TF-IDF nhiều chiều | Logistic regression, linear SVM | Xử lý feature sparse và ranh giới tuyến tính |
| Dữ liệu bảng có tương tác phi tuyến | Random forest, gradient boosting | Học tương tác và ngưỡng chia |
| Cần hệ số dễ diễn giải | Logistic regression | Hệ số và odds ratio có thể kiểm tra |
| Cần ví dụ tương tự để giải thích | kNN | Có thể truy xuất láng giềng |
| Ít mẫu, ranh giới gần tuyến tính | Logistic regression, linear SVM | Mô hình gọn, regularization |
| Phi tuyến và số mẫu vừa phải | SVM RBF, cây/ensemble | Thử các ranh giới linh hoạt |
| Latency suy luận rất thấp | Logistic/linear model hoặc cây nhỏ | Phép tính dự đoán gọn |
| Xác suất là đầu vào quyết định | Logistic regression làm baseline; các mô hình khác cần calibration | Có thể kiểm tra log loss và calibration |
| Dataset rất lớn | Logistic/linear SVM hoặc cây/boosting phù hợp | Tránh kernel SVM hoặc kNN exact nếu chi phí quá cao |

Sau baseline, hãy loại bỏ mô hình không đáp ứng giới hạn triển khai và tập trung tinh chỉnh những ứng viên có chất lượng, độ ổn định và chi phí phù hợp.

## 13. Những lỗi thường gặp khi so sánh

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng một split khác nhau cho từng mô hình | Khác biệt metric có thể do dữ liệu test | Dùng cùng split và cùng nhãn |
| Scale trên toàn bộ dữ liệu trước khi chia | Leakage từ test | Fit preprocessing trong pipeline trên train |
| Chỉ so accuracy | Bỏ sót lỗi lớp hiếm | Báo cáo per-class recall, macro F1 và confusion matrix |
| Chọn tham số bằng test | Test không còn độc lập | Dùng validation/CV rồi đánh giá test một lần |
| Không scale SVM/kNN | Metric hình học bị chi phối bởi đơn vị | Scale trong pipeline |
| Scale cây một cách máy móc | Thêm bước không cần thiết, khó giải thích | Dùng preprocessing phù hợp từng estimator |
| So decision score với xác suất | Kết luận sai về độ tin cậy | Calibration nếu cần so xác suất |
| Chỉ đo accuracy, bỏ latency | Mô hình có thể không triển khai được | Đo fit, predict, throughput và memory |
| Chọn mô hình theo một fold | Kết quả có thể do chia mẫu may mắn | Dùng CV hoặc nhiều giai đoạn phù hợp |
| Bỏ qua nhóm/thời gian | Leakage và đánh giá lạc quan | Dùng group/time split |
| Coi feature importance là nhân quả | Diễn giải sai tác động | Tách giải thích dự đoán khỏi nhận diện nhân quả |

## 14. Bài tập tự kiểm tra

### Bài 1. Chọn mô hình cho văn bản

Một hệ thống phân loại email có 80.000 đặc trưng TF-IDF thưa và 30.000 email đã gán nhãn.

**Câu hỏi:** Vì sao logistic regression và linear SVM là baseline đáng thử hơn kNN exact hoặc RBF SVM?

**Tự đối chiếu:** Hai mô hình tuyến tính thường xử lý sparse high-dimensional features hiệu quả. kNN cần tìm láng giềng trong không gian nhiều chiều; kernel SVM có thể tốn kém hơn nhiều khi số mẫu tăng. Kết luận cuối vẫn cần validation.

### Bài 2. Cần giải thích hệ số

Một nhóm vận hành muốn biết đặc trưng nào làm tăng odds của một nhãn và theo hướng nào.

**Câu hỏi:** Logistic regression có ưu điểm gì so với RBF SVM?

**Tự đối chiếu:** Logistic regression có hệ số trên log-odds, có thể diễn giải theo đơn vị và giữ biến khác cố định. RBF SVM có ranh giới phi tuyến khó diễn giải bằng một hệ số toàn cục.

### Bài 3. Dữ liệu bảng phi tuyến

Giá nhà phụ thuộc vào ngưỡng diện tích, vị trí, loại nhà và tương tác giữa chúng.

**Câu hỏi:** Vì sao random forest hoặc gradient boosting đáng được thử?

**Tự đối chiếu:** Mô hình cây có thể học các phép chia ngưỡng và tương tác mà không cần khai báo toàn bộ biến đổi. Cần so với baseline tuyến tính và kiểm tra overfit.

### Bài 4. Dự đoán từ ví dụ tương tự

Một chuyên viên muốn xem những khách hàng lịch sử gần nhất với khách hàng mới để hiểu dự đoán.

**Câu hỏi:** Mô hình nào hỗ trợ cách giải thích này trực tiếp?

**Tự đối chiếu:** kNN vì có thể truy xuất các láng giềng và nhãn/giá trị mục tiêu của họ. Cần kiểm tra metric và khoảng cách để xác nhận các ví dụ thực sự tương tự.

### Bài 5. Scale feature

Một bộ dữ liệu có thu nhập tính bằng đồng và tuổi tính bằng năm. Nhóm dùng kNN và SVM.

**Câu hỏi:** Vì sao scaling quan trọng và phải fit scaler ở đâu?

**Tự đối chiếu:** Thang thu nhập có thể chi phối khoảng cách và hình học margin. Fit scaler trên train trong pipeline hoặc từng fold, rồi transform validation/test.

### Bài 6. Accuracy và lớp hiếm

Lớp nguy hiểm chiếm 1% dữ liệu. Mô hình đạt accuracy 99% bằng cách luôn dự đoán bình thường.

**Câu hỏi:** Metric nào cho thấy mô hình vô dụng với lớp nguy hiểm?

**Tự đối chiếu:** Recall lớp nguy hiểm bằng 0; macro F1 và balanced accuracy cũng làm lộ vấn đề. Cần xem confusion matrix và chi phí bỏ sót.

### Bài 7. Xác suất của SVM

Một SVM trả decision score 1,7.

**Câu hỏi:** Có thể gọi đây là xác suất 170% không?

**Tự đối chiếu:** Không. Đây là decision score. Nếu cần xác suất, phải calibration trên dữ liệu phù hợp và đánh giá calibration.

### Bài 8. Chia tập theo khách hàng

Nhiều bản ghi của cùng một khách hàng xuất hiện trong dữ liệu. Mục tiêu là dự đoán cho khách hàng hoàn toàn mới.

**Câu hỏi:** Vì sao random split theo hàng có thể đánh giá quá lạc quan?

**Tự đối chiếu:** Bản ghi của cùng khách hàng có thể xuất hiện cả train và test, làm mô hình tận dụng đặc điểm riêng đã thấy. Dùng group split theo customer ID.

### Bài 9. Chọn siêu tham số

Nhóm thử nhiều C, gamma, k và độ sâu cây rồi chọn cấu hình có accuracy cao nhất trên test.

**Câu hỏi:** Vấn đề là gì?

**Tự đối chiếu:** Test đã được dùng để điều chỉnh, nên không còn là đánh giá cuối độc lập. Dùng validation/CV để chọn, sau đó đánh giá test một lần.

### Bài 10. Chất lượng và latency

Mô hình A có macro F1 cao hơn mô hình B một ít nhưng chậm gấp 20 lần và vượt giới hạn latency.

**Câu hỏi:** Có nên chọn A ngay không?

**Tự đối chiếu:** Không. Cần đánh giá trade-off chất lượng, latency, throughput, memory và chi phí vận hành theo yêu cầu sản phẩm. Mô hình B có thể phù hợp hơn nếu A không đáp ứng SLA.

## 15. Checklist chọn và so sánh mô hình

- [ ] Xác định rõ bài toán phân loại hay hồi quy, nhãn đơn hay đa nhãn.
- [ ] Ghi mục tiêu nghiệp vụ và chi phí của từng loại lỗi.
- [ ] Tạo baseline đơn giản trước khi tinh chỉnh mô hình phức tạp.
- [ ] Đưa các mô hình phù hợp vào cùng một thí nghiệm so sánh.
- [ ] Dùng cùng split và cùng tập nhãn để so metric.
- [ ] Chia theo thời gian/nhóm khi cấu trúc dữ liệu yêu cầu.
- [ ] Đặt imputer, scaler, encoder và feature selection trong pipeline.
- [ ] Scale SVM, logistic regression và kNN khi phù hợp; không scale cây theo thói quen.
- [ ] Chọn hyperparameter bằng validation/CV, giữ test độc lập.
- [ ] Báo cáo accuracy cùng macro F1, recall từng lớp và confusion matrix khi cần.
- [ ] Kiểm tra calibration nếu xác suất tham gia quyết định.
- [ ] Đo fit time, predict latency, throughput và memory trên môi trường đại diện.
- [ ] Kiểm tra hiệu năng theo nhóm, thời gian và vùng dữ liệu thưa.
- [ ] Ghi lại dữ liệu, feature schema, preprocessing, tham số, seed và phiên bản thư viện.
- [ ] Chọn mô hình theo chất lượng tổng thể và điều kiện triển khai, không theo một chỉ số duy nhất.

## Ghi nhớ

SVM tìm ranh giới có margin lớn; logistic regression tối ưu log loss và mô hình hóa xác suất; kNN dựa vào các điểm gần nhất; cây quyết định chia không gian thành các vùng và mô hình cây tổ hợp kết hợp nhiều cây để cải thiện dự đoán.

SVM và kNN thường nhạy với scale; logistic regression cũng thường hưởng lợi từ scaling khi có regularization; cây thường không cần chuẩn hóa. Logistic regression có đầu ra xác suất thuận tiện nhưng vẫn cần kiểm tra calibration; decision score của SVM không phải xác suất. kNN dễ giải thích bằng láng giềng nhưng tốn chi phí truy vấn trong dữ liệu lớn. Mô hình cây bắt được tương tác và phi tuyến nhưng ensemble khó diễn giải hơn cây đơn.

Hãy so sánh các ứng viên bằng cùng dữ liệu và giao thức đánh giá, chọn metric theo chi phí lỗi, fit mọi bước tiền xử lý chỉ trên train, đo cả chất lượng lẫn chi phí triển khai và giữ test độc lập. Mô hình phù hợp là mô hình đáp ứng mục tiêu thực tế với mức độ tin cậy và chi phí có thể chấp nhận.

