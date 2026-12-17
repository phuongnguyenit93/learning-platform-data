# Giữ test set cho đánh giá cuối cùng thay vì điều chỉnh lặp lại

Trong mô-đun **AI_MACHINE_LEARNING**, một mô hình học máy cần được đánh giá trên dữ liệu mà nó chưa từng dùng để học hoặc lựa chọn. Tập test (test set) được giữ riêng để ước lượng khả năng khái quát hóa sau khi đã hoàn tất việc chọn mô hình, siêu tham số, đặc trưng, threshold và quy trình tiền xử lý. Nếu liên tục xem kết quả test rồi điều chỉnh mô hình theo kết quả đó, nhóm phát triển đang vô tình học từ test set. Khi ấy, test không còn là đánh giá độc lập và metric cuối có thể lạc quan hơn hiệu quả thật trên dữ liệu mới.

Để thử nghiệm và điều chỉnh, cần dùng train set, validation set hoặc cross-validation. Test set đóng vai trò một **lockbox**: giữ kín trong quá trình phát triển, chỉ mở khi quy trình đã được khóa và dùng để báo cáo đánh giá cuối cùng. Việc bảo vệ test không chỉ là không đưa nhãn test vào hàm loss; nó còn bao gồm tránh chọn feature, threshold, mô hình hoặc quyết định nghiệp vụ dựa trên những lần xem test trước đó.

Bài thuộc chương **Kiểm định và chia tập**, tập trung vào giữ test set cho đánh giá cuối cùng thay vì điều chỉnh lặp lại. Người học sẽ phân biệt vai trò train/validation/test, hiểu adaptive overfitting và selection bias, chọn cách chia dữ liệu phù hợp, dùng cross-validation và nested cross-validation, xây dựng pipeline chống leakage, so sánh mô hình bằng kiểm định ghép cặp và thiết kế quy trình mở test có thể tái lập.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích vai trò riêng của train, validation và test.
2. Nêu vì sao xem test nhiều lần rồi điều chỉnh mô hình làm sai lệch đánh giá cuối.
3. Phân biệt model fitting, hyperparameter tuning, model selection và final evaluation.
4. Thiết kế quy trình lockbox và ghi lại các quyết định trước khi mở test.
5. Chọn random, stratified, group hoặc time-based split theo đơn vị dự đoán.
6. Dùng cross-validation và nested cross-validation khi dữ liệu hạn chế.
7. Ngăn leakage trong preprocessing, feature selection, threshold tuning và calibration.
8. So sánh mô hình trên cùng mẫu đánh giá và diễn giải độ bất định của chênh lệch.
9. Xử lý tình huống test đã bị dùng để điều chỉnh.
10. Lập kế hoạch đánh giá cuối cùng có thể kiểm toán và tái lập.

## 2. Vì sao phải giữ riêng test set?

Mục tiêu của test set là cung cấp ước lượng về hiệu quả trên các mẫu mới từ quần thể mục tiêu. Để làm được điều đó, các quyết định phát triển không được thích nghi với kết quả test.

### 2.1. Đánh giá độc lập

Giả sử nhóm huấn luyện 5 mô hình và chọn mô hình có test F1 cao nhất. Ngay cả khi cả 5 mô hình có hiệu quả thật tương đương, mô hình được chọn có khả năng là mô hình gặp may trên tập test cụ thể. Test score của mô hình thắng cuộc vì vậy có thể cao hơn hiệu quả thật của nó.

Đây là một dạng **selection bias**: ta không chỉ đo một mô hình đã cố định, mà chọn mô hình dựa trên chính kết quả đo rồi lại báo kết quả đó như ước lượng độc lập.

### 2.2. Lặp lại điều chỉnh làm test trở thành validation

Một quy trình sai thường gặp:

1. Huấn luyện mô hình;
2. Xem test score;
3. Thay feature hoặc hyperparameter;
4. Chạy lại trên cùng test;
5. Giữ thay đổi làm test score tăng;
6. Lặp nhiều vòng rồi báo test score cao nhất.

Mỗi lần xem test tạo thêm thông tin cho người phát triển. Dù test labels không được đưa trực tiếp vào code huấn luyện, quyết định của con người đã phụ thuộc vào chúng. Test đã tham gia vào quá trình lựa chọn.

### 2.3. Adaptive overfitting

Overfitting không chỉ xảy ra trong quá trình tối ưu tham số. Người phát triển cũng có thể overfit vào một tập holdout bằng cách thử nhiều lựa chọn và giữ lựa chọn có kết quả tốt nhất.

Quá trình điều chỉnh có thể thích nghi với nhiễu riêng của test:

- Chọn threshold có F1 cao nhất trên test;
- Bỏ một feature vì nó làm test score giảm;
- Chỉ giữ một phân đoạn sau khi xem test metric;
- Chọn seed hoặc checkpoint có test score cao;
- Thử nhiều mô hình rồi báo mô hình có điểm cao nhất.

Kết quả có thể tốt trên test đã xem nhưng không lặp lại trên dữ liệu mới.

### 2.4. Test set không phải bảng điều khiển phát triển

Test không nên là nơi để kiểm tra mọi thay đổi nhỏ. Hãy dùng validation hoặc cross-validation để điều chỉnh. Test chỉ trả lời câu hỏi cuối: “Quy trình đã khóa có hiệu quả như thế nào trên tập dữ liệu độc lập này?”.

## 3. Vai trò của train, validation và test

| Tập dữ liệu | Mục đích | Có được dùng để điều chỉnh? |
|---|---|---|
| Train | Fit tham số mô hình và học biểu diễn | Có |
| Validation | Chọn mô hình, hyperparameter, threshold, calibration và early stopping | Có |
| Test | Đánh giá cuối cùng sau khi khóa quy trình | Không dùng cho điều chỉnh |

### 3.1. Train set

Train set được dùng để ước lượng tham số. Ví dụ, Logistic Regression học hệ số, cây quyết định học các phép chia, mạng neural cập nhật trọng số.

Các phép tiền xử lý có tham số như imputation, scaling, encoding hoặc feature selection cũng phải fit trên phần train của từng fold, không fit trước trên toàn bộ dữ liệu.

### 3.2. Validation set

Validation set hỗ trợ các quyết định phát triển:

- So sánh model family;
- Chọn hyperparameter;
- Chọn feature và preprocessing;
- Chọn threshold;
- Chọn calibration method;
- Early stopping;
- So sánh các phiên bản mô hình.

Validation có thể bị overfit nếu dùng quá nhiều vòng hoặc thử quá nhiều cấu hình. Khi dữ liệu đủ lớn, có thể dùng validation riêng và cross-validation trên development set; khi dữ liệu nhỏ, nested cross-validation giúp đánh giá cả quy trình lựa chọn.

### 3.3. Test set

Test set chỉ được dùng sau khi đã quyết định:

- Mô hình cuối cùng và phiên bản code;
- Feature và preprocessing;
- Hyperparameter;
- Threshold hoặc quy tắc quyết định;
- Metric chính và metric guardrail;
- Cách xử lý missing, outlier và nhãn;
- Quy tắc slice hoặc phân đoạn sẽ báo cáo.

Sau khi mở test, có thể tính các metric đã định trước và phân tích kết quả để báo cáo. Nhưng nếu dùng phát hiện từ test để sửa mô hình, thay đổi đó cần được xác nhận trên một tập độc lập mới; test cũ đã trở thành dữ liệu phát triển.

### 3.4. Test labels phải được bảo vệ

Trong quy trình có nhiều người, không phải ai cũng cần xem nhãn test hoặc từng lỗi test. Có thể:

- Giữ test labels trong kho có quyền truy cập hạn chế;
- Chỉ cung cấp metric tổng hợp cho người cần quyết định;
- Ghi lại ai truy cập và thời điểm mở test;
- Khóa snapshot dữ liệu và nhãn;
- Lưu log các lần đánh giá;
- Dùng người đánh giá độc lập để thực hiện phân tích cuối.

Quản trị truy cập không thay thế quy trình thống kê, nhưng giúp giảm việc test bị sử dụng ngoài mục đích.

## 4. Quy trình phát triển với test lockbox

Một quy trình có thể tổ chức thành các giai đoạn rõ ràng:

1. Xác định target, quần thể triển khai, đơn vị mẫu và thời điểm dự đoán.
2. Chia dữ liệu thành development set và test set trước khi fit preprocessing hoặc chọn feature.
3. Dùng train/validation hoặc cross-validation bên trong development set để phát triển.
4. Ghi lại mô hình, feature, hyperparameter, threshold và metric đã chọn.
5. Đóng băng code, pipeline, data version và quyết định đánh giá.
6. Mở test một lần cho bộ metric đã định trước.
7. Báo cáo kết quả cùng support, khoảng bất định và giới hạn.
8. Nếu cần thay đổi sau test, coi kết quả test cũ là dữ liệu phát triển và cần một tập đánh giá độc lập mới cho xác nhận cuối.

### 4.1. Khóa trước khi mở test

Một checklist trước khi mở test nên xác nhận:

- Target và cách tạo nhãn đã được khóa;
- Test snapshot và split đã được cố định;
- Không có ID trùng hoặc entity leakage giữa train và test;
- Feature chỉ dùng thông tin có sẵn tại thời điểm dự đoán;
- Preprocessing được fit trong train folds;
- Model và hyperparameter đã được chọn;
- Threshold được chọn trên validation;
- Metric chính và guardrail được định trước;
- Quy tắc xử lý missing và metric không xác định đã rõ;
- Code, seed và phiên bản thư viện được ghi lại.

### 4.2. Một lần mở test không có nghĩa chỉ được tính một metric

Có thể báo cáo nhiều metric đã xác định trước trên cùng test set: precision, recall, F1, PR-AUC, calibration, confusion matrix và metric theo nhóm. Điều cần tránh là xem kết quả rồi liên tục thay đổi quyết định, sau đó dùng cùng test để xác nhận các thay đổi ấy.

Nên lập kế hoạch metric và slice trước khi mở test, để phân tích cuối không biến thành quá trình tìm kết quả tốt nhất trong rất nhiều phép thử.


## 5. Chọn cách chia dữ liệu phù hợp

Cách chia dữ liệu phải mô phỏng câu hỏi triển khai. Một phép chia ngẫu nhiên có thể hợp lệ cho mẫu độc lập cùng phân phối, nhưng gây đánh giá lạc quan nếu dữ liệu có cấu trúc nhóm hoặc thời gian.

### 5.1. Random split

Random split chia ngẫu nhiên các hàng vào train và test. Cách này phù hợp khi:

- Mỗi hàng là một đơn vị quan sát độc lập;
- Các mẫu gần cùng phân phối;
- Không có phụ thuộc theo người dùng, thiết bị hoặc phiên;
- Mục tiêu triển khai là dự đoán các mẫu mới được lấy tương tự.

Nếu nhiều hàng đến từ cùng một thực thể, random split từng hàng có thể đặt dữ liệu của cùng người dùng vào cả train và test.

### 5.2. Stratified split

Với phân loại mất cân bằng, stratified split giữ tỷ lệ lớp gần nhau giữa các tập. Điều này giúp tránh trường hợp lớp hiếm hoàn toàn vắng mặt trong test do chia ngẫu nhiên.

Stratification không giải quyết group leakage hoặc time leakage. Có thể cần stratified group split nếu mục tiêu vừa phải giữ tỷ lệ lớp vừa phải tách thực thể.

### 5.3. Group split

Nếu mỗi khách hàng có nhiều giao dịch, mỗi bệnh nhân có nhiều lần khám hoặc mỗi thiết bị có nhiều bản ghi, các mẫu trong cùng group thường tương quan.

Dùng GroupShuffleSplit hoặc GroupKFold để giữ tất cả mẫu của một group ở cùng một phía của split. Cách này phù hợp khi mục tiêu là khái quát hóa tới khách hàng, bệnh nhân hoặc thiết bị chưa từng thấy.

Nếu mục tiêu là dự đoán tương lai của các khách hàng hiện hữu, cách chia cần phản ánh đúng kịch bản đó; group split toàn bộ thực thể có thể quá nghiêm ngặt hoặc không đúng câu hỏi.

### 5.4. Time-based split

Với dự báo tương lai, huấn luyện trên thời gian trước và đánh giá trên thời gian sau:

\[
D_{\mathrm{train}}=\{(x_t,y_t):t\leq T_0\},
\qquad
D_{\mathrm{test}}=\{(x_t,y_t):t>T_0\}.
\]

Có thể dùng rolling-origin evaluation: tăng dần cửa sổ train và đánh giá trên các giai đoạn tương lai tiếp theo.

Không dùng random split nếu dữ liệu tương lai có thể lọt vào train hoặc các đặc trưng được tính bằng cửa sổ chứa thông tin sau thời điểm dự đoán.

### 5.5. Purge và embargo cho dữ liệu có cửa sổ chồng lấn

Trong tài chính, cảm biến hoặc chuỗi sự kiện, nhãn của một mẫu có thể phụ thuộc vào một khoảng thời gian tương lai. Nếu các cửa sổ của train và test chồng lấn, thông tin có thể rò rỉ dù timestamp của hàng khác nhau.

Có thể cần purge các mẫu có khoảng nhãn chồng với test và embargo một khoảng thời gian quanh ranh giới. Quy tắc phụ thuộc cách định nghĩa target và horizon; cần ghi rõ thay vì áp dụng một số ngày cố định cho mọi bài toán.

### 5.6. Chọn split theo mục tiêu triển khai

| Kịch bản | Cách chia thường phù hợp |
|---|---|
| Mẫu độc lập, cùng phân phối | Random hoặc stratified split |
| Lớp hiếm trong phân loại | Stratified split |
| Nhiều mẫu mỗi khách hàng, mục tiêu khách mới | Group split |
| Dự báo các giai đoạn tương lai | Time-based split |
| Nhiều thực thể và drift theo thời gian | Group/time split kết hợp |
| Cửa sổ nhãn chồng lấn | Purged/embargoed split |

Không có một tỷ lệ train/validation/test cố định cho mọi bài toán. Tỷ lệ phải đủ để train, đủ dữ liệu để chọn mô hình và đủ support để test có độ chính xác hữu ích.

## 6. Cross-validation trong development set

Cross-validation (CV) sử dụng nhiều lần chia train/validation bên trong development set để đánh giá và chọn cấu hình mà không mở test.

### 6.1. K-fold cross-validation

Chia development data thành \(K\) fold. Mỗi lượt:

- Dùng \(K-1\) fold để fit;
- Dùng fold còn lại để validation;
- Lặp lại cho đến khi mỗi fold làm validation một lần;
- Tổng hợp metric qua các fold.

Ước lượng trung bình:

\[
\bar m=\frac{1}{K}\sum_{k=1}^{K}m_k.
\]

Có thể báo cáo thêm độ lệch chuẩn hoặc phân phối metric qua folds. Tuy nhiên, các fold có tập train chồng lấn nên score không độc lập hoàn toàn; không nên tự động dùng độ lệch chuẩn giữa folds như standard error chính xác.

### 6.2. Stratified K-fold

StratifiedKFold giữ tỷ lệ lớp gần nhau ở mỗi fold. Đây là lựa chọn thường dùng cho phân loại, nhất là khi lớp hiếm.

Nếu lớp hiếm có ít mẫu hơn số fold, một số fold có thể không có mẫu lớp đó. Khi ấy cần giảm số fold, dùng thiết kế khác hoặc thu thập thêm dữ liệu; không thể khắc phục chỉ bằng cách đổi seed.

### 6.3. Repeated cross-validation

Repeated K-fold chạy nhiều lần với cách chia khác nhau để quan sát độ nhạy theo split. Kết quả cho biết mô hình có ổn định qua các lần chia hay không.

Repeated CV làm tăng chi phí và không tạo ra các phép đo độc lập hoàn toàn vì dữ liệu được tái sử dụng. Không coi mọi score qua folds và repeats là quan sát độc lập để thực hiện kiểm định t đơn giản.

### 6.4. Grouped và time-series cross-validation

- GroupKFold giữ các group ở một fold duy nhất;
- StratifiedGroupKFold vừa cố gắng giữ tỷ lệ lớp vừa tách group;
- TimeSeriesSplit giữ thứ tự thời gian, train trước và validation sau;
- Purged CV loại các mẫu có nhãn hoặc cửa sổ thông tin chồng lấn theo thiết kế.

CV phải dùng cùng logic split như mục tiêu triển khai. Nếu không, CV score có thể ổn định nhưng trả lời sai câu hỏi cần đánh giá.

### 6.5. Dùng CV để chọn mô hình

Có thể đánh giá nhiều model family, hyperparameter hoặc preprocessing bằng CV trên development set. Chọn cấu hình dựa trên metric đã định trước và cân nhắc độ ổn định, chi phí, khả năng giải thích.

Việc thử rất nhiều cấu hình vẫn có thể overfit vào CV score. Nếu cần ước lượng hiệu quả của toàn bộ quy trình lựa chọn, dùng nested CV hoặc một test set độc lập được giữ kín.

## 7. Nested cross-validation

Nested CV lồng một vòng CV bên trong một vòng CV bên ngoài. Vòng trong chọn mô hình/hyperparameter; vòng ngoài đánh giá quy trình lựa chọn đó trên các mẫu không tham gia lựa chọn.

### 7.1. Cấu trúc hai vòng

- **Outer CV:** chia dữ liệu thành các outer train/outer test folds;
- **Inner CV:** chỉ chạy trên outer train để chọn cấu hình;
- Fit cấu hình được chọn trên toàn bộ outer train;
- Đánh giá một lần trên outer test;
- Lặp lại qua các outer folds.

Mỗi outer test fold đóng vai trò như một test độc lập đối với quá trình lựa chọn trong outer train.

### 7.2. Vì sao nested CV giảm selection bias?

Nếu dùng cùng CV scores để chọn hyperparameter và báo cáo hiệu quả, kết quả có xu hướng lạc quan vì cấu hình được chọn là cấu hình có score CV tốt nhất trong số các ứng viên.

Nested CV tách phần chọn cấu hình khỏi phần đánh giá outer. Nó ước lượng hiệu quả của quy trình “chọn mô hình bằng inner CV rồi fit” chứ không phải chỉ của một cấu hình cố định đã biết trước.

### 7.3. Giới hạn của nested CV

Nested CV không sửa được:

- Leakage trước khi chia outer folds;
- Split không phản ánh triển khai;
- Nhãn sai hoặc dữ liệu không đại diện;
- Việc thử quá nhiều quyết định bên ngoài quy trình đã khai báo;
- Drift giữa development data và quần thể tương lai.

Nếu dữ liệu đủ lớn, một test lockbox độc lập sau nested CV vẫn hữu ích để đánh giá mô hình cuối được fit trên toàn bộ development data.

### 7.4. Khi nào dùng nested CV?

Nested CV phù hợp khi:

- Dữ liệu không đủ lớn để dành riêng validation rộng;
- Có nhiều hyperparameter hoặc model family;
- Cần ước lượng selection procedure một cách ít thiên lệch hơn;
- Muốn so sánh quy trình lựa chọn trên nhiều outer splits.

Với dữ liệu lớn, có thể dùng development train/validation, khóa cấu hình và một test lockbox riêng. Nested CV không phải bắt buộc cho mọi dự án.


## 8. Data leakage: những con đường làm test mất tính độc lập

Data leakage xảy ra khi quy trình huấn luyện hoặc lựa chọn sử dụng thông tin mà trong kịch bản triển khai thực tế không được phép biết. Leakage có thể làm validation/test score cao giả tạo và che giấu khả năng khái quát hóa kém.

### 8.1. Leakage từ thời gian

Ví dụ dự đoán khách hàng rời bỏ trong tháng tới nhưng feature lại chứa trạng thái tài khoản được cập nhật sau khi khách đã rời bỏ. Mô hình học được tín hiệu của kết quả tương lai thay vì dự đoán trước nó.

Cần định nghĩa rõ prediction time, feature availability time, label window và thời điểm nhãn trưởng thành.

### 8.2. Leakage giữa các thực thể

Nếu các ảnh gần trùng, bản ghi cùng khách hàng hoặc nhiều đoạn từ cùng tài liệu xuất hiện ở cả train và test, mô hình có thể nhận diện thực thể đã thấy.

Cần loại bản sao, xác định entity/group và chia theo group khi mục tiêu là thực thể mới. Với dữ liệu ảnh/văn bản, có thể cần kiểm tra near-duplicate thay vì chỉ so sánh ID.

### 8.3. Leakage trong preprocessing

Các bước sau phải được fit riêng trên phần train của từng fold:

- Imputation và chuẩn hóa;
- Encoding category;
- Feature selection;
- PCA hoặc giảm chiều;
- Target encoding;
- Resampling như SMOTE hoặc undersampling;
- Chọn ngưỡng hoặc calibration model.

Nếu scaler hoặc feature selector được fit trên toàn bộ dữ liệu trước CV, thông tin phân phối từ validation/test đã đi vào quy trình.

### 8.4. Target encoding và aggregate features

Target encoding dùng thống kê nhãn theo category. Nếu tính trực tiếp trên toàn bộ dữ liệu rồi chia train/test, target của test có thể ảnh hưởng feature của chính nó.

Cần dùng out-of-fold target encoding trong train và chỉ fit mapping trên train fold; với validation/test, dùng mapping được fit từ train tương ứng.

Aggregate features như “số giao dịch của khách hàng trong 30 ngày” cũng phải tính theo dữ liệu có sẵn trước thời điểm dự đoán, tránh sử dụng giao dịch tương lai.

### 8.5. Resampling và augmentation

Oversampling, undersampling hoặc SMOTE chỉ được thực hiện trên train fold. Nếu oversample trước khi chia, bản sao hoặc điểm tổng hợp liên quan có thể xuất hiện ở cả train và test.

Augmentation phải bảo toàn nhãn và chỉ tạo biến thể cho dữ liệu train. Không augment test để tăng số lượng rồi coi các biến thể là mẫu độc lập.

### 8.6. Leakage qua con người

Người phát triển xem lỗi test rồi thêm quy tắc đặc biệt cho những mẫu đó cũng là một dạng thích nghi với test. Tương tự, chọn slice, threshold, checkpoint hoặc seed theo test score làm test tham gia model selection.

Bảo vệ test vì vậy cần cả quy trình kỹ thuật và quy trình quản trị truy cập.

## 9. Chọn mô hình, hyperparameter và threshold mà không dùng test

Mọi quyết định ảnh hưởng đến mô hình cuối phải được thực hiện trong development data.

### 9.1. Hyperparameter tuning

Grid search hoặc randomized search có thể đánh giá nhiều cấu hình bằng CV. Search object phải nhận pipeline gồm preprocessing và estimator để mỗi fold fit độc lập.

Không đưa test vào `GridSearchCV`, không chọn `best_params_` theo test score và không dùng test để quyết định số vòng boosting.

### 9.2. Feature selection

Feature selection phải được đặt bên trong pipeline hoặc thực hiện riêng trong mỗi training fold. Chọn feature một lần trên toàn bộ dữ liệu rồi CV sẽ làm validation folds ảnh hưởng vào danh sách feature.

### 9.3. Threshold tuning

Threshold là một phần của quy trình quyết định. Chọn threshold theo precision/recall, F1 hoặc chi phí nghiệp vụ trên validation hoặc OOF predictions từ development data.

Nếu dùng validation để chọn threshold, không tiếp tục thử hàng chục threshold trên test. Sau khi chọn, khóa threshold và báo cáo hiệu quả trên test.

### 9.4. Calibration

Platt scaling, isotonic regression hoặc phương pháp calibration khác cũng cần dữ liệu calibration độc lập với dữ liệu fit mô hình cơ sở, hoặc dùng cross-validation calibration phù hợp.

Không fit calibrator trên test labels. Nếu calibration được dùng trong deployment, nó phải là một phần của pipeline đã khóa trước final test.

### 9.5. Early stopping và checkpoint selection

Chọn số epoch hoặc checkpoint bằng validation. Không lưu nhiều checkpoint rồi chọn checkpoint có test score cao nhất. Test chỉ đánh giá checkpoint đã được chọn từ development data.

### 9.6. Random seed và cấu hình ngẫu nhiên

Không chạy nhiều seed rồi giữ seed có test score cao nhất. Có thể dùng nhiều seed trong CV/validation để đánh giá độ ổn định. Nếu triển khai ensemble nhiều seed, quy tắc ensemble phải được xác định trước khi mở test.

## 10. So sánh mô hình và kiểm định thống kê

Khi so sánh hai mô hình, cần phân biệt chênh lệch metric quan sát được với bằng chứng rằng hiệu quả tổng quát hóa thực sự khác nhau.

### 10.1. So sánh trên cùng tập mẫu

Nếu mô hình A và B dự đoán trên cùng test samples, kết quả là dữ liệu ghép cặp. Cách so sánh nên giữ cấu trúc ghép cặp thay vì xem hai metric như hai mẫu độc lập.

Có thể tính chênh lệch:

\[
\Delta=m_A-m_B
\]

và dùng paired bootstrap: lấy mẫu lại cùng sample IDs cho cả hai mô hình, tính metric difference ở mỗi replicate và tạo khoảng bất định.

Nếu dữ liệu có nhiều bản ghi cùng entity, bootstrap theo entity và dùng cùng các entity được chọn cho cả hai mô hình.

### 10.2. McNemar test cho hai bộ phân loại

Với hai bộ phân loại nhị phân đánh giá trên cùng mẫu, McNemar test tập trung vào các mẫu mà hai mô hình bất đồng về đúng/sai:

- \(b\): A đúng, B sai;
- \(c\): A sai, B đúng.

Nếu \(b\) và \(c\) chênh lệch lớn, có bằng chứng hai mô hình có tỷ lệ lỗi khác nhau trên tập mẫu. McNemar không cho biết metric nào tốt hơn trong mọi khía cạnh, không so sánh trực tiếp calibration hay chi phí khác biệt, và không giải quyết leakage hoặc test reuse.

Với số cặp bất đồng đủ lớn, thống kê McNemar có hiệu chỉnh liên tục thường được viết:

\[
\chi^2=\frac{(|b-c|-1)^2}{b+c},
\]

và được so sánh với phân phối chi-square một bậc tự do. Khi \(b+c\) nhỏ, nên cân nhắc phiên bản exact dựa trên phân phối nhị thức thay vì xấp xỉ chi-square. Phải xác định trước kiểm định và mức ý nghĩa; p-value không thay thế kích thước chênh lệch và khoảng tin cậy.

### 10.3. Confidence interval của metric và metric difference

Báo cáo nên gồm:

- Metric của từng mô hình;
- Chênh lệch metric;
- Khoảng tin cậy hoặc khoảng bất định;
- Support và số lỗi;
- Đơn vị bootstrap;
- Quy tắc xử lý nhiều phép so sánh nếu có.

Nếu khoảng của chênh lệch bao gồm 0 hoặc rộng, dữ liệu có thể chưa đủ để kết luận một mô hình tốt hơn.

### 10.4. Không dùng t-test ngây thơ trên K folds

Các score từ K-fold CV không độc lập hoàn toàn vì các training folds chồng lấn. Lấy K điểm rồi áp dụng paired t-test như K quan sát độc lập có thể đánh giá thấp độ bất định.

Có các kiểm định điều chỉnh cho repeated CV hoặc thiết kế thí nghiệm nhiều tập độc lập, nhưng cần nêu rõ giả định. Trong thực hành, paired bootstrap trên một holdout độc lập hoặc một thiết kế lặp phù hợp thường dễ diễn giải hơn.

### 10.5. Nhiều mô hình và nhiều metric

Nếu thử hàng chục model family, threshold, slice và metric rồi chọn kết quả thuận lợi nhất, nguy cơ false discovery tăng. Nên:

- Xác định metric chính trước;
- Đặt metric guardrail;
- Ghi số cấu hình đã thử;
- Dùng nested CV cho model selection khi phù hợp;
- Xác nhận kết luận quan trọng trên test lockbox;
- Điều chỉnh multiple comparisons nếu thực hiện nhiều kiểm định suy luận.

Không nên chọn metric sau khi xem kết quả chỉ vì nó làm mô hình mong muốn trông tốt hơn.

## 11. Quy mô test set và độ chính xác của đánh giá

Test set phải đủ lớn để ước lượng metric với độ chính xác hữu ích, đặc biệt cho lớp hiếm hoặc nhóm quan trọng.

### 11.1. Số lượng positive quan trọng hơn tổng số hàng trong một số metric

Với recall của lớp hiếm, độ chính xác phụ thuộc số positive thật trong test. Một test có 100.000 mẫu nhưng chỉ 5 positive vẫn không cho ước lượng recall ổn định.

Với precision, số mẫu được dự đoán positive cũng ảnh hưởng độ bất định. Cần dự trù số lượng theo metric chính, không chỉ tổng số hàng.

### 11.2. Lập kế hoạch support trước khi chia

Có thể dùng công thức sai số biên của tỷ lệ hoặc khoảng Wilson để ước lượng số mẫu cần thiết. Nếu cần phát hiện chênh lệch nhỏ giữa hai mô hình hoặc hai nhóm, yêu cầu mẫu thường lớn hơn việc chỉ ước lượng một tỷ lệ.

Với ước lượng tỷ lệ độc lập, một xấp xỉ sơ bộ cho cỡ mẫu để đạt sai số biên \(e\) ở mức tin cậy tương ứng với \(z\) là:

\[
n\approx\frac{z^2p(1-p)}{e^2}.
\]

Nếu chưa biết \(p\), chọn \(p=0.5\) cho cỡ mẫu bảo thủ nhất trong công thức này. Đây chỉ là xấp xỉ ban đầu; cần điều chỉnh cho prevalence của lớp hiếm, thiết kế phân tầng/cụm, tỷ lệ nhãn thiếu và mục tiêu so sánh hai mô hình.

Không nên tăng test set bằng cách sao chép mẫu hoặc augment test; cần thêm quan sát độc lập hoặc một thiết kế lấy mẫu có trọng số rõ ràng.

### 11.3. Test phân tầng và trọng số

Đôi khi cần oversample lớp hiếm trong test để có đủ số positive cho metric per-class. Nếu test không còn phản ánh prevalence triển khai, metric tổng như accuracy hoặc precision có thể không đại diện cho quần thể mục tiêu.

Có thể lưu xác suất chọn mẫu và dùng sampling weights cho ước lượng tổng thể. Báo cáo cần tách rõ metric theo lớp, metric trên mẫu đánh giá phân tầng và metric được hiệu chỉnh về phân phối mục tiêu.

### 11.4. Test theo thời gian hoặc nguồn độc lập

Với hệ thống dự đoán tương lai, test nên đến từ giai đoạn tương lai so với train. Nếu có thể, một external validation từ nguồn hoặc địa điểm khác cung cấp thêm bằng chứng về khả năng khái quát.

External test không tự động tốt hơn: cần kiểm tra target, nhãn, quy trình đo và quần thể có tương ứng với mục tiêu hay không.


## 12. Quy trình mở test và báo cáo cuối

Test lockbox chỉ có giá trị khi quy trình đã được khóa. Trước khi chạy, cần lưu manifest hoặc biên bản đánh giá.

### 12.1. Evaluation manifest

Manifest nên ghi:

- Data snapshot ID và thời gian trích xuất;
- Quy tắc tạo nhãn, label version và prediction horizon;
- Sample IDs hoặc hash của tập test;
- Split strategy và seed;
- Model artifact/version;
- Code commit hoặc phiên bản pipeline;
- Feature schema và preprocessing;
- Hyperparameter và threshold;
- Metric chính, metric guardrail và slice định trước;
- Cách tính khoảng tin cậy;
- Ngày, người chạy và số lần đánh giá.

Manifest cho phép tái lập kết quả và xác định test có bị dùng lại sau các thay đổi hay không.

### 12.2. Chạy đúng pipeline đã khóa

Test phải đi qua đúng preprocessing và model artifact được lưu. Không fit lại scaler, encoder, imputer hoặc calibrator trên test. Không điều chỉnh threshold sau khi xem confusion matrix test.

Nếu cần tính metric theo nhóm, dùng slice registry đã xác định. Có thể tạo thêm bảng chẩn đoán nhưng không dùng phát hiện mới để tuyên bố xác nhận độc lập nếu đã thích nghi với kết quả test.

### 12.3. Nội dung báo cáo cuối

Một báo cáo nên nêu:

1. Câu hỏi và quần thể mục tiêu;
2. Cách chia dữ liệu và support;
3. Model/pipeline version;
4. Metric chính và guardrail;
5. Metric theo lớp hoặc phân khúc đã định trước;
6. Khoảng bất định và cách tính;
7. Chênh lệch với baseline;
8. Giới hạn, nhóm chưa đủ dữ liệu và nguy cơ drift;
9. Quyết định triển khai hoặc bước xác nhận tiếp theo.

Không chỉ báo một số test score mà bỏ qua support, split strategy hoặc giới hạn của dữ liệu.

### 12.4. Một lần mở test và đánh giá lại có kiểm soát

Trong thực tế, có thể cần kiểm tra lại do lỗi kỹ thuật hoặc thay đổi được yêu cầu. Mỗi lần chạy cần có lý do và log. Nếu kết quả test được xem rồi dẫn tới quyết định thay đổi mô hình, test đó không còn là đánh giá độc lập cho phiên bản mới.

Không nhất thiết phải xóa test cũ; cần đánh dấu vai trò của nó đã chuyển thành development/diagnostic data và dùng một tập độc lập mới cho xác nhận cuối.

## 13. Nếu kết quả test không đạt yêu cầu thì làm gì?

Kết quả test kém không phải lý do để điều chỉnh mô hình trên chính test rồi tiếp tục báo điểm test đó.

### 13.1. Trước tiên xác minh tính hợp lệ

Kiểm tra:

- Test snapshot và label version có đúng không;
- Pipeline có chạy đúng phiên bản không;
- Mapping class và thứ tự cột có đúng không;
- Có lỗi tiền xử lý hoặc inference không;
- Test có đại diện cho quần thể mục tiêu không;
- Có drift hoặc thay đổi nghiệp vụ không.

Lỗi vận hành trong quá trình đánh giá cần được sửa và chạy lại theo cùng protocol đã định trước; mọi lần chạy phải được ghi nhận.

### 13.2. Nếu mô hình thực sự kém

Có thể dùng kết quả test để hiểu giới hạn ở mức báo cáo, nhưng các quyết định cải thiện tiếp theo phải được phát triển bằng dữ liệu development:

- Thêm hoặc sửa dữ liệu train;
- Sửa nhãn và quy trình annotation;
- Bổ sung feature;
- Thay model family hoặc regularization;
- Điều chỉnh threshold bằng validation;
- Thay đổi quy tắc preprocessing;
- Xây dựng một quy trình mới.

Sau khi thay đổi, đánh giá bằng validation/CV trong development. Để xác nhận phiên bản mới, cần test lockbox độc lập chưa bị dùng cho các quyết định đó, hoặc thu thập một cohort tương lai mới.

### 13.3. Test cũ trở thành dữ liệu phát triển

Sau khi nhóm xem chi tiết lỗi test và dùng thông tin đó để sửa mô hình, test cũ đã tham gia development. Có thể đưa các mẫu đó vào development data theo quy trình quản lý nhãn và versioning, nhưng không tiếp tục gọi score cũ là ước lượng độc lập cho phiên bản mới.

### 13.4. Không đủ dữ liệu để có test mới

Nếu không thể thu thập test mới ngay, có thể dùng nested CV hoặc repeated group/time CV trên development data để ước lượng quy trình mới, nhưng phải báo rõ giới hạn và tránh tuyên bố đã có một final independent test. Nếu quyết định có rủi ro cao, nên chờ dữ liệu độc lập hoặc triển khai thử nghiệm có kiểm soát.

## 14. Ví dụ Python: development, validation và test lockbox

Ví dụ dùng dữ liệu phân loại tổng hợp. GridSearchCV chỉ chạy trên train subset; validation được dùng để chọn threshold; test chỉ được đánh giá sau khi model và threshold đã khóa.

```python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    average_precision_score,
)
from sklearn.model_selection import (
    train_test_split,
    GridSearchCV,
    StratifiedKFold,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=5000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    weights=[0.90, 0.10],
    random_state=42,
)

# Tách test lockbox trước mọi bước fit hoặc lựa chọn.
X_development, X_test, y_development, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=11,
)

# Chia development thành train và validation.
X_train, X_valid, y_train, y_valid = train_test_split(
    X_development,
    y_development,
    test_size=0.25,
    stratify=y_development,
    random_state=17,
)

pipeline = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        max_iter=2000,
        class_weight="balanced",
        random_state=42,
    ),
)

parameter_grid = {
    "logisticregression__C": [0.01, 0.1, 1.0, 10.0],
}

inner_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=23,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=parameter_grid,
    scoring="average_precision",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)
search.fit(X_train, y_train)

selected_model = search.best_estimator_

# Chọn threshold trên validation, không xem test.
valid_scores = selected_model.predict_proba(X_valid)[:, 1]
precision, recall, thresholds = precision_recall_curve(
    y_valid,
    valid_scores,
)

# F1 tương ứng với thresholds; precision/recall cuối không có threshold.
f1_values = (
    2 * precision[:-1] * recall[:-1]
    / (precision[:-1] + recall[:-1] + 1e-12)
)
best_index = int(np.argmax(f1_values))
selected_threshold = float(thresholds[best_index])

print("Selected parameters:", search.best_params_)
print("Selected threshold:", selected_threshold)

# Khóa model và threshold trước khi đánh giá test.
test_scores = selected_model.predict_proba(X_test)[:, 1]
test_predictions = (test_scores >= selected_threshold).astype(int)

print("Final test average precision:",
      average_precision_score(y_test, test_scores))
print("Final test F1:",
      f1_score(y_test, test_predictions))
print("Final test confusion matrix:")
print(confusion_matrix(y_test, test_predictions))
print(classification_report(
    y_test,
    test_predictions,
    zero_division=0,
))
```

### 14.1. Đọc quy trình

- Test được tách trước khi fit scaler hoặc chọn hyperparameter;
- GridSearchCV chỉ nhìn thấy train subset và dùng CV bên trong;
- Validation chọn threshold theo F1;
- Test chỉ đánh giá model/threshold đã chọn;
- Ví dụ giữ model fit trên train subset để threshold validation tương ứng với model đó.

Trong một quy trình muốn refit model trên toàn bộ development sau khi chọn hyperparameter, threshold không nên được sao chép máy móc từ model fit trên train subset. Có thể tạo out-of-fold scores trên development để chọn threshold, hoặc giữ một calibration/validation set riêng. Quy tắc refit và threshold phải được thiết kế trước khi mở test.


## 15. Ví dụ Python: nested cross-validation

Nested CV đánh giá cả quy trình chọn hyperparameter. Vòng ngoài ước lượng hiệu quả; mỗi vòng ngoài chạy một GridSearchCV riêng trên outer train. Nếu có test lockbox độc lập, vẫn giữ test ngoài toàn bộ nested CV.

```python
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    cross_validate,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X_dev, y_dev = make_classification(
    n_samples=1200,
    n_features=16,
    n_informative=7,
    n_redundant=3,
    weights=[0.85, 0.15],
    random_state=31,
)

pipeline = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000, class_weight="balanced"),
)

parameter_grid = {
    "logisticregression__C": [0.01, 0.1, 1.0, 10.0],
}

inner_cv = StratifiedKFold(
    n_splits=4,
    shuffle=True,
    random_state=41,
)
outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=43,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=parameter_grid,
    scoring="average_precision",
    cv=inner_cv,
    refit=True,
)

nested_scores = cross_validate(
    estimator=search,
    X=X_dev,
    y=y_dev,
    cv=outer_cv,
    scoring={
        "average_precision": "average_precision",
        "f1": "f1",
    },
    return_train_score=False,
    n_jobs=-1,
)

print(
    "Outer average precision:",
    nested_scores["test_average_precision"],
)
print(
    "Mean outer average precision:",
    nested_scores["test_average_precision"].mean(),
)
print(
    "Outer F1:",
    nested_scores["test_f1"],
)
```

Mỗi outer fold có một inner search độc lập. Outer test fold không tham gia chọn C trong inner CV. Điểm outer phản ánh hiệu quả của quy trình chọn hyperparameter, không phải kết quả của một cấu hình được chọn sau khi nhìn toàn bộ outer scores.

Ví dụ dùng stratified split vì dữ liệu tổng hợp có các mẫu độc lập. Nếu có group hoặc thời gian, cần thay cả outer và inner splitter bằng chiến lược phù hợp; không giữ StratifiedKFold chỉ vì nó tiện.

## 16. Ví dụ Python: paired bootstrap cho chênh lệch mô hình

Nếu hai mô hình dự đoán cùng một test set, có thể bootstrap cùng chỉ số mẫu cho cả hai để giữ cấu trúc ghép cặp. Đoạn code dưới đây minh họa chênh lệch accuracy; có thể thay hàm metric bằng F1 hoặc metric đã xác định trước.

```python
import numpy as np

def paired_bootstrap_accuracy_difference(
    y_true,
    pred_a,
    pred_b,
    n_bootstrap=2000,
    random_state=42,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("Các mảng phải có cùng số mẫu.")

    rng = np.random.default_rng(random_state)
    n_samples = len(y_true)
    differences = np.empty(n_bootstrap)

    for i in range(n_bootstrap):
        indices = rng.integers(0, n_samples, size=n_samples)
        acc_a = np.mean(pred_a[indices] == y_true[indices])
        acc_b = np.mean(pred_b[indices] == y_true[indices])
        differences[i] = acc_a - acc_b

    point_difference = (
        np.mean(pred_a == y_true)
        - np.mean(pred_b == y_true)
    )
    interval = np.quantile(differences, [0.025, 0.975])

    return {
        "difference_a_minus_b": point_difference,
        "ci_95": tuple(interval),
    }
```

Đây là bootstrap theo hàng độc lập. Nếu nhiều mẫu thuộc cùng khách hàng, cần bootstrap theo khách hàng và giữ toàn bộ các dòng của khách được lấy. Nếu dữ liệu test được lấy theo tầng hoặc có sampling weights, bootstrap cần phản ánh thiết kế đó.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng test score để chọn model | Test bị biến thành validation | Chọn bằng validation/CV |
| Thử nhiều threshold trên test | Threshold overfit vào test | Chọn threshold trên validation hoặc OOF |
| Chọn seed/checkpoint có test score cao nhất | Selection bias | Chọn bằng development data |
| Fit scaler hoặc imputer trước khi split | Leakage thống kê | Đặt preprocessing trong pipeline |
| Feature selection trên toàn bộ dữ liệu | Validation/test ảnh hưởng danh sách feature | Chọn feature trong từng train fold |
| Resampling trước khi split | Bản sao hoặc mẫu tổng hợp lọt qua test | Resampling trong train fold |
| Random split dữ liệu theo entity | Cùng thực thể xuất hiện ở train và test | Group split |
| Random split cho dự báo tương lai | Thông tin tương lai lọt vào train | Time-based split |
| Dùng CV score tốt nhất như final test | Selection bias | Nested CV hoặc lockbox độc lập |
| Dùng t-test ngây thơ trên K folds | Sai số chuẩn có thể quá nhỏ | Dùng thiết kế kiểm định phù hợp |
| Mở test nhiều lần mà không ghi log | Không biết mức độ thích nghi vào test | Evaluation manifest và access log |
| Test kém rồi sửa mô hình và báo lại score cũ | Ước lượng không còn độc lập | Test mới hoặc external validation |
| Test quá nhỏ cho lớp hiếm | Metric biến động mạnh | Lập kế hoạch support và khoảng bất định |
| Chỉ báo metric điểm | Không thể hiện độ bất định | Báo CI, support và số lỗi |
| Chọn metric sau khi xem kết quả | Báo cáo thiên lệch | Định trước metric chính và guardrail |

## 18. Bài tập tự luyện

### Bài 1 – Nhận diện test reuse

Một nhóm phát triển đã thử 12 cấu hình mô hình trên cùng test set. Mỗi lần, nhóm chọn cấu hình có test F1 cao nhất và điều chỉnh feature theo lỗi quan sát được.

1. Test set còn là đánh giá độc lập không?
2. Hiện tượng thống kê nào có thể làm điểm cuối lạc quan?
3. Nhóm nên sử dụng dữ liệu nào để tiếp tục phát triển?
4. Cần làm gì để xác nhận phiên bản cuối?

### Bài 2 – Chọn chiến lược chia tập

Một bộ dữ liệu có nhiều giao dịch của cùng khách hàng trong 24 tháng. Mục tiêu là dự đoán khách hàng rời bỏ trong tháng kế tiếp.

1. Vì sao random split theo từng dòng có thể gây leakage?
2. Nên dùng time split, group split hay kết hợp?
3. Cần bảo đảm điều gì về feature availability và label window?
4. Thiết kế một test set mô phỏng triển khai trong tương lai.

### Bài 3 – Validation và nested CV

Một nhóm có 1.500 mẫu và thử 100 cấu hình hyperparameter.

1. Vì sao dùng cùng CV score để chọn cấu hình và báo hiệu quả có thể lạc quan?
2. Nested CV giải quyết phần nào của vấn đề?
3. Nested CV không sửa được những loại leakage nào?
4. Nếu có một test lockbox riêng, nó nên được dùng ở giai đoạn nào?

### Bài 4 – So sánh hai mô hình

Hai mô hình dự đoán cùng 2.000 mẫu test. Mô hình A đúng 1.720 mẫu, mô hình B đúng 1.690 mẫu; nhiều lỗi của hai mô hình trùng nhau.

1. Chênh lệch accuracy điểm là bao nhiêu?
2. Vì sao không nên xem hai accuracy như hai mẫu độc lập?
3. Paired bootstrap giữ thông tin nào?
4. McNemar test tập trung vào loại mẫu nào?
5. Nếu khoảng tin cậy của chênh lệch chứa 0, nên kết luận ra sao?

### Bài 5 – Test không đạt yêu cầu

Sau khi mở test, mô hình có recall lớp hiếm thấp hơn mục tiêu. Nhóm muốn hạ threshold và chạy lại trên cùng test.

1. Vì sao cách này không tạo ra đánh giá cuối độc lập?
2. Nhóm có thể dùng test cũ cho mục đích nào?
3. Hạ threshold cần được thử trên tập nào?
4. Sau khi khóa mô hình mới, cần nguồn đánh giá nào?
5. Nếu chưa có test mới, có thể báo cáo kết quả từ nested CV với giới hạn gì?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Test đã bị dùng trong model selection và feature adjustment nên không còn độc lập. Việc chọn điểm cao nhất trong 12 cấu hình và thích nghi theo lỗi tạo selection bias/adaptive overfitting. Tiếp tục phát triển trên development data bằng CV/validation. Xác nhận phiên bản cuối trên test lockbox mới hoặc external/future holdout độc lập.

**Bài 2.** Random split có thể đặt giao dịch của cùng khách hàng ở cả train/test và để các tháng tương lai ảnh hưởng huấn luyện. Nếu mục tiêu là dự đoán tương lai cho khách hiện hữu, dùng time-based split theo tháng và có thể group-aware nếu cần đánh giá khách hàng chưa từng thấy. Feature chỉ dùng dữ liệu có trước thời điểm dự đoán; label window phải kết thúc sau prediction time và không chồng lấn sai cách. Test nên là giai đoạn tương lai được giữ riêng, với label maturity đủ dài.

**Bài 3.** Chọn cấu hình có CV score tốt nhất trong 100 cấu hình khiến score được chọn có xu hướng lạc quan. Nested CV dùng inner folds để chọn và outer folds để đánh giá quy trình lựa chọn. Nó không sửa leakage xảy ra trước outer split, group/time split sai, nhãn sai hoặc drift. Test lockbox được mở sau khi quy trình lựa chọn đã khóa.

**Bài 4.** Accuracy A là 86%, B là 84.5%, chênh lệch 1.5 điểm phần trăm. Hai mô hình dự đoán cùng mẫu nên kết quả ghép cặp; các lỗi trùng nhau chứa thông tin về sự phụ thuộc. Paired bootstrap lấy cùng sample IDs cho cả hai mô hình. McNemar tập trung vào các mẫu mà một mô hình đúng còn mô hình kia sai. Nếu khoảng chênh lệch chứa 0 hoặc rộng, bằng chứng chưa đủ để kết luận A tốt hơn.

**Bài 5.** Chọn threshold trên test làm mô hình thích nghi với test; score sau điều chỉnh không còn là ước lượng độc lập. Test cũ có thể dùng làm dữ liệu chẩn đoán/phát triển, nhưng phải ghi nhận vai trò đã thay đổi. Hạ threshold và kiểm tra precision/recall trên validation hoặc OOF predictions. Mô hình mới cần test độc lập hoặc cohort tương lai mới. Nested CV có thể ước lượng quy trình lựa chọn trên development data, nhưng không thay thế một final external test nếu cần bằng chứng độc lập cho triển khai.

</details>

## 19. Mẫu evaluation manifest

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Câu hỏi đánh giá, quần thể và đơn vị mẫu |
| Target | Định nghĩa nhãn, prediction time và label window |
| Data snapshot | Phiên bản dữ liệu, thời gian trích xuất và checksum/hash |
| Split | Random/stratified/group/time, seed và quy tắc loại trừ |
| Test lockbox | ID/hash, quyền truy cập, ngày mở và số lần chạy |
| Development | Train/validation/CV và quy trình tuning |
| Preprocessing | Imputer, scaler, encoder, feature selection và pipeline |
| Model | Family, artifact, hyperparameter và code version |
| Decision rule | Threshold, calibration, top-k hoặc hậu xử lý |
| Metric | Metric chính, guardrail, slice và cách tính |
| Uncertainty | Bootstrap/test design, CI và đơn vị lấy mẫu |
| Model comparison | Mẫu ghép cặp, kiểm định và multiple comparisons |
| Access log | Người truy cập, thời điểm, mục đích và kết quả |
| Final report | Metric, support, giới hạn và quyết định |
| Re-test plan | Điều kiện cần test mới hoặc external validation |

**Nguyên tắc cốt lõi:** Train dùng để học tham số; validation/CV dùng để lựa chọn; test dùng để đánh giá cuối sau khi quy trình đã khóa. Xem test lặp lại rồi thay đổi mô hình, threshold, feature hoặc seed sẽ khiến test dần trở thành dữ liệu phát triển và tạo adaptive overfitting. Hãy chia dữ liệu theo đúng đơn vị và thời điểm triển khai, đặt preprocessing trong pipeline, dùng nested CV khi cần đánh giá quy trình lựa chọn, ghi lại evaluation manifest và chỉ mở lockbox khi các quyết định đã được cố định. Nếu phải điều chỉnh sau khi xem test, hãy xem test cũ là dữ liệu chẩn đoán và xác nhận phiên bản mới trên một tập độc lập khác.
