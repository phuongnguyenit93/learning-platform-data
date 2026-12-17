# Lựa chọn holdout, k-fold và stratified cross-validation

Trong chương **Kiểm định và chia tập** của học phần **AI_MACHINE_LEARNING**, một mô hình không thể được đánh giá đáng tin cậy bằng chính dữ liệu đã dùng để huấn luyện. Ta cần giữ lại dữ liệu để kiểm tra khả năng dự đoán trên mẫu chưa thấy, đồng thời chọn cấu hình và siêu tham số mà không làm rò rỉ thông tin từ tập đánh giá cuối.

Có nhiều cách chia dữ liệu: **holdout** tách một tập kiểm tra cố định; **k-fold cross-validation** chia dữ liệu thành nhiều fold và lần lượt dùng một fold làm validation; **stratified k-fold** cố gắng giữ tỷ lệ lớp trong từng fold; **repeated cross-validation** lặp lại việc chia để đo độ biến động; và **nested cross-validation** dùng vòng ngoài để đánh giá quy trình lựa chọn mô hình, vòng trong để tuning.

Không có phương pháp chia tập tốt nhất cho mọi bài toán. Lựa chọn phụ thuộc vào kích thước dữ liệu, mất cân bằng lớp, cấu trúc nhóm, thứ tự thời gian, chi phí huấn luyện và câu hỏi triển khai. Random k-fold có thể phù hợp với dữ liệu độc lập cùng phân phối, nhưng sai khi nhiều hàng thuộc cùng khách hàng hoặc dữ liệu có thứ tự thời gian. Stratification giúp giữ tỷ lệ lớp nhưng không tự giải quyết leakage theo nhóm hay thời gian.

Bài học này giúp người học chọn giao thức validation đúng mục tiêu, hiểu cách mỗi phương pháp sử dụng dữ liệu, ước lượng độ biến động của metric và tránh đánh giá lạc quan do tuning quá nhiều. Các ví dụ dùng scikit-learn để minh họa holdout, k-fold, stratified k-fold, nested CV và pipeline chống leakage.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học đặt trọng tâm vào thiết kế đánh giá đúng câu hỏi, không chỉ gọi một hàm chia dữ liệu mặc định.

Sau bài học, bạn có thể:

1. Phân biệt train, validation và test theo vai trò.
2. Chọn holdout hoặc k-fold theo quy mô và cấu trúc dữ liệu.
3. Giải thích stratified k-fold và giới hạn của stratification.
4. Phân biệt repeated, leave-one-out và nested cross-validation.
5. Chọn group-aware hoặc time-aware split khi dữ liệu có phụ thuộc.
6. Đặt preprocessing và feature selection bên trong pipeline/fold.
7. Báo cáo metric trung bình, độ lệch và khoảng bất định phù hợp.
8. Xây dựng quy trình validation có thể tái lập bằng Python/scikit-learn.

## 1. Vì sao cần chia dữ liệu?

Mục tiêu của học máy là dự đoán tốt trên dữ liệu chưa thấy. Nếu đánh giá trên chính mẫu đã dùng để fit, metric thường phản ánh mức độ mô hình khớp dữ liệu huấn luyện hơn là khả năng tổng quát hóa.

### 1.1. Ba vai trò dữ liệu

| Tập | Vai trò | Có được dùng để fit tham số mô hình? |
| --- | --- | --- |
| Train | Học tham số, preprocessing và biểu diễn | Có |
| Validation | Chọn mô hình, siêu tham số, threshold, epoch | Không cập nhật gradient/tham số fit của mô hình ứng viên |
| Test | Ước lượng hiệu năng cuối sau khi khóa quy trình | Không |

Với cross-validation, mỗi fold lần lượt đóng vai trò validation; các fold còn lại là train cho lần chạy đó. Test cuối, nếu có, vẫn được giữ riêng.

### 1.2. Vì sao không dùng test để tuning?

Mỗi lần xem test score rồi thay model, feature, threshold hoặc hyperparameter, ta đang dùng test để lựa chọn. Sau nhiều lần thử, cấu hình có score cao nhất có thể chỉ tận dụng nhiễu riêng của test.

Do đó:

- Validation/CV dùng cho phát triển và lựa chọn.
- Test cuối dùng một lần sau khi quyết định đã khóa.
- Nếu không còn test độc lập vì đã dùng để tuning, cần thu thập test mới hoặc dùng thiết kế đánh giá độc lập khác.

### 1.3. Xác định câu hỏi đánh giá trước khi split

Hãy viết rõ mục tiêu:

- Dự đoán mẫu mới từ cùng phân phối?
- Dự đoán khách hàng/bệnh nhân/thiết bị mới?
- Dự đoán tương lai từ dữ liệu quá khứ?
- Chọn mô hình để triển khai trên nhiều nguồn dữ liệu?
- So sánh hai thuật toán trên cùng các quan sát?

Random holdout, stratified k-fold, group split và time split ước lượng các đại lượng khác nhau. Chọn splitter trước khi nhìn kết quả giúp tránh vô tình chọn giao thức có lợi cho mô hình.

### 1.4. Đơn vị độc lập quan trọng hơn số hàng

Nếu một khách hàng có 100 giao dịch, 100 hàng đó không tương đương 100 khách hàng độc lập. Nếu chia từng hàng ngẫu nhiên, giao dịch của cùng khách hàng có thể xuất hiện ở train và validation, làm điểm đánh giá lạc quan khi mục tiêu là khách hàng mới.

Đơn vị split cần phản ánh đơn vị tổng quát hóa: khách hàng, bệnh nhân, thiết bị, cửa hàng, video gốc hoặc khối thời gian.

## 2. Holdout validation

Holdout chia dữ liệu thành các phần cố định, thường là train và test, hoặc train/validation/test.

### 2.1. Cách hoạt động

Ví dụ với 10.000 mẫu:

- 70% train.
- 15% validation.
- 15% test.

Mô hình fit trên train, cấu hình được chọn bằng validation, và test chỉ dùng để đánh giá cuối. Tỷ lệ này chỉ là ví dụ; không có tỷ lệ bắt buộc cho mọi tập dữ liệu.

### 2.2. Ưu điểm

- Đơn giản, dễ giải thích và triển khai.
- Chi phí thấp: mỗi cấu hình thường chỉ cần một lần fit.
- Có thể dành một test độc lập lớn.
- Phù hợp khi dữ liệu rất lớn và mỗi phần đều đủ đại diện.
- Dễ giữ nguyên split để so sánh nhiều mô hình.

### 2.3. Nhược điểm

- Kết quả phụ thuộc vào một lần chia ngẫu nhiên.
- Với dữ liệu nhỏ, validation/test có thể quá ít mẫu.
- Một số lớp hoặc nhóm hiếm có thể không xuất hiện đủ trong một phần.
- Một split không thể hiện độ biến động do cách lấy mẫu.

### 2.4. Khi nào dùng holdout?

Holdout phù hợp khi:

- Có nhiều dữ liệu và một split vẫn đủ số mẫu ở các lớp/nhóm quan trọng.
- Chi phí huấn luyện cao, không thể fit nhiều lần.
- Cần test cuối độc lập để báo cáo.
- Có cấu trúc split rõ theo thời gian, nhóm hoặc domain.

Nếu dữ liệu ít, một lần chia có thể tạo ra kết quả thiếu ổn định. Khi đó cross-validation thường tận dụng dữ liệu hiệu quả hơn cho việc chọn mô hình.

### 2.5. Stratified holdout

Trong phân loại, stratified holdout cố gắng giữ tỷ lệ lớp gần giống nhau giữa các phần. Nếu toàn bộ dữ liệu có 90% lớp 0 và 10% lớp 1, mỗi split sẽ có tỷ lệ tương tự nếu đủ mẫu.

Stratification không bảo đảm đại diện theo nhóm, thời gian hoặc nguồn dữ liệu. Nếu các mẫu cùng bệnh nhân phụ thuộc nhau, stratified random split vẫn có thể leakage.

## 3. K-fold cross-validation

K-fold chia dữ liệu thành $k$ fold gần bằng nhau. Mỗi lần, một fold làm validation và $k-1$ fold còn lại làm train. Sau $k$ lần, mỗi mẫu đã được dùng làm validation đúng một lần.

### 3.1. Quy trình

Với tập dữ liệu $D$ và các fold $F_1,\ldots,F_k$:

1. Chia $D$ thành $k$ phần không giao nhau.
2. Lần $i$, dùng $D\setminus F_i$ để fit.
3. Đánh giá trên $F_i$.
4. Lưu metric $m_i$.
5. Tính trung bình và độ biến động qua các fold.

Ước lượng metric trung bình:

$$
\bar m=\frac{1}{k}\sum_{i=1}^{k}m_i.
$$

Độ lệch chuẩn mẫu giữa các fold:

$$
s_m=\sqrt{\frac{1}{k-1}
\sum_{i=1}^{k}(m_i-\bar m)^2}.
$$

Độ lệch chuẩn giữa fold mô tả mức thay đổi metric theo cách chia fold; nó không tự động là standard error độc lập vì các lần fit có tập train chồng lấn.

### 3.2. Ưu điểm

- Mỗi mẫu được validation một lần.
- Dữ liệu được tận dụng hiệu quả hơn so với một validation holdout nhỏ.
- Giảm phụ thuộc vào một split duy nhất.
- Hữu ích khi so sánh mô hình trên cùng các fold.
- Cho phép quan sát độ biến động qua fold.

### 3.3. Nhược điểm

- Cần fit mô hình $k$ lần cho mỗi cấu hình.
- Fold không hoàn toàn độc lập vì tập train chồng lấn.
- Không tự xử lý cấu trúc nhóm hoặc thời gian.
- Với dữ liệu mất cân bằng, fold có thể thiếu lớp nếu không stratify.
- Nếu pipeline có leakage, lặp lại nhiều fold vẫn cho kết quả sai.

### 3.4. Chọn k bằng cách nào?

Các lựa chọn thường gặp:

- $k=5$: cân bằng tương đối giữa chi phí và độ ổn định.
- $k=10$: validation fold nhỏ hơn, mỗi lần train dùng nhiều dữ liệu hơn, nhưng chi phí tăng.
- $k$ lớn: tập train mỗi fold gần toàn bộ dữ liệu, nhưng số lần fit và tương quan giữa kết quả tăng.

Không có giá trị k tối ưu phổ quát. Với dữ liệu rất nhỏ, k lớn có thể hữu ích nhưng metric mỗi fold dựa trên rất ít mẫu; với dữ liệu lớn, 5-fold thường đã đủ cho lựa chọn ban đầu.

### 3.5. CV không thay thế test cuối trong mọi tình huống

CV có thể được dùng để ước lượng hiệu năng và chọn mô hình. Nếu báo cáo cần một đánh giá cuối độc lập sau lựa chọn, hãy giữ test ngoài CV. Nếu dữ liệu quá ít và dùng nested CV để ước lượng quy trình lựa chọn, cần mô tả rõ estimand và không diễn giải như một test set cố định.

## 4. Stratified k-fold

Stratified k-fold là biến thể của k-fold cho phân loại. Nó cố gắng giữ tỷ lệ lớp trong mỗi fold gần với tỷ lệ lớp toàn bộ dữ liệu.

### 4.1. Vì sao cần stratification?

Giả sử có 1.000 mẫu:

- 950 mẫu lớp A.
- 50 mẫu lớp B.

Với 5-fold thông thường, một fold có thể nhận rất ít hoặc không có mẫu lớp B, tùy cách chia. Khi đó recall/F1 của lớp B không thể tính ổn định ở fold đó. Stratified k-fold phân phối các mẫu lớp B đều hơn, khoảng 10 mẫu mỗi fold trong ví dụ cân bằng hoàn hảo.

### 4.2. Cách hoạt động

Với mỗi lớp, splitter phân phối các chỉ số mẫu vào k fold sao cho tỷ lệ lớp ở các fold gần tỷ lệ toàn cục nhất có thể. Các fold vẫn không giao nhau về mẫu.

### 4.3. Ưu điểm

- Giảm nguy cơ fold thiếu lớp.
- Metric theo lớp có thể tính được ở mỗi fold.
- Giúp so sánh mô hình ổn định hơn trên dữ liệu phân loại mất cân bằng vừa phải.
- Dễ dùng với StratifiedKFold và cross_val_score.

### 4.4. Giới hạn

Stratification không:

- Giải quyết leakage theo khách hàng/bệnh nhân/thiết bị.
- Bảo đảm phân phối feature giống nhau giữa fold.
- Mô phỏng dữ liệu tương lai.
- Bảo đảm có đủ mẫu lớp cực hiếm.
- Sửa nhãn sai hoặc sampling bias.

Nếu lớp hiếm có ít mẫu hơn số fold, không thể đặt mỗi fold đều có mẫu của lớp đó. Cần giảm k, thu thập thêm dữ liệu hoặc chọn chiến lược đánh giá khác. Không nhân bản mẫu để làm đẹp metric CV.

### 4.5. Khi nào stratification không phải ưu tiên chính?

Nếu mục tiêu là dự đoán khách hàng mới, cần GroupKFold theo khách hàng; nếu dữ liệu thời gian, cần temporal split. Có thể dùng các splitter chuyên biệt, và nếu bài toán cần cân bằng lớp theo group, phải chọn phương pháp thiết kế riêng thay vì áp dụng StratifiedKFold ngẫu nhiên.

## 5. Repeated k-fold và repeated stratified k-fold

Repeated cross-validation lặp lại quá trình chia k-fold với nhiều random seed hoặc nhiều lần shuffle. Mỗi lần lặp tạo một bộ fold khác, do đó mô hình được đánh giá trên nhiều cách chia.

### 5.1. Cách hoạt động

Với $R$ lần lặp và $k$ fold mỗi lần, có tổng cộng $Rk$ lượt fit/validation. Metric trung bình:

$$
\bar m_{\mathrm{rep}}=
\frac{1}{Rk}\sum_{r=1}^{R}\sum_{i=1}^{k}m_{ri}.
$$

RepeatedStratifiedKFold áp dụng ý tưởng này và cố gắng giữ tỷ lệ lớp trong từng fold.

### 5.2. Ưu điểm

- Giảm phụ thuộc vào một cách chia cụ thể.
- Giúp quan sát độ nhạy của kết quả với random seed.
- Hữu ích khi dataset vừa/nhỏ và kết quả một lần CV dao động đáng kể.
- Có thể phát hiện mô hình chỉ hoạt động tốt ở một số split.

### 5.3. Nhược điểm

- Chi phí fit tăng theo $Rk$.
- Các lượt đánh giá phụ thuộc nhau do mẫu và tập train lặp lại.
- Không giải quyết group/time leakage nếu splitter sai.
- Không nên coi $Rk$ metric là $Rk$ quan sát độc lập để tính standard error ngây thơ.

### 5.4. Khi nào dùng?

Dùng repeated CV khi cần đo độ ổn định theo split và đủ ngân sách tính toán. Nếu dữ liệu có cấu trúc nhóm/thời gian, phải kết hợp với chiến lược split tương ứng; không dùng repeated random split để thay thế group/time-aware evaluation.

## 6. Leave-One-Out Cross-Validation (LOOCV)

LOOCV là trường hợp đặc biệt của k-fold với $k=n$, mỗi lần giữ lại đúng một mẫu làm validation và dùng $n-1$ mẫu còn lại để train.

### 6.1. Ưu điểm

- Mỗi lần fit dùng gần như toàn bộ dữ liệu.
- Có thể hữu ích khi dữ liệu cực nhỏ và mô hình fit tương đối nhanh.
- Không cần chọn một validation fold lớn.

### 6.2. Nhược điểm

- Cần fit n lần, rất tốn kém khi n lớn.
- Mỗi fold chỉ có một mẫu nên metric như F1/AUC không thể tính theo từng fold.
- Các tập train gần như giống nhau, do đó các dự đoán có tương quan mạnh.
- Ước lượng lỗi có thể có phương sai cao tùy thuật toán/dữ liệu.
- Với dữ liệu có nhóm, các mẫu cùng nhóm vẫn có thể rò rỉ qua train/validation.

LOOCV không mặc định tốt hơn 5-fold hoặc 10-fold. Với nhiều mô hình, đặc biệt mô hình phi tuyến hoặc pipeline tốn kém, k-fold thường thực tế hơn.

## 7. Nested cross-validation

Khi dùng CV để chọn hyperparameter, metric tốt nhất trong quá trình tuning thường lạc quan vì ta đã chọn cấu hình có kết quả tốt nhất trên các fold đó. Nested CV tạo hai vòng để đánh giá cả quy trình lựa chọn.

### 7.1. Vòng trong và vòng ngoài

- **Inner CV:** chọn hyperparameter hoặc mô hình.
- **Outer CV:** đánh giá cấu hình được chọn trên fold chưa tham gia inner selection.

Với mỗi outer fold:

1. Giữ một outer fold làm test.
2. Dùng phần outer train chạy inner CV để chọn cấu hình.
3. Fit cấu hình tốt nhất trên toàn bộ outer train.
4. Đánh giá trên outer test.
5. Lặp lại cho các outer fold.

Metric outer fold ước lượng hiệu năng của quy trình "tuning rồi fit" trên dữ liệu mới hơn so với báo cáo best inner score.

### 7.2. Vì sao cần nested CV?

Giả sử thử 100 bộ hyperparameter. Một bộ có thể đạt score cao chỉ do may mắn trên inner folds. Nếu báo cáo score đó như hiệu năng cuối, kết quả bị thiên lệch do selection. Outer fold chưa tham gia chọn cấu hình giúp đánh giá sự thiên lệch này.

### 7.3. Ưu điểm và chi phí

Ưu điểm:

- Ước lượng hiệu năng của toàn bộ quy trình chọn mô hình.
- Giảm selection bias khi tuning nhiều cấu hình.
- Phù hợp nghiên cứu khi dữ liệu hạn chế và cần đánh giá chặt chẽ.

Chi phí:

- Số lần fit có thể rất lớn: outer folds nhân inner folds nhân số cấu hình.
- Phân tích phức tạp hơn holdout/CV đơn.
- Nếu splitter trong/ngoài không phù hợp cấu trúc dữ liệu, nested CV vẫn có leakage.

### 7.4. Nested CV không phải cách duy nhất

Nếu có đủ dữ liệu, một train/validation/test tách biệt có thể đơn giản hơn: validation dùng tuning, test độc lập đánh giá cuối. Nested CV đặc biệt hữu ích khi muốn tận dụng dữ liệu giới hạn để ước lượng hiệu năng của quy trình lựa chọn mà không giữ lại một test cố định quá nhỏ.

### 7.5. Chọn mô hình cuối sau nested CV

Outer CV chủ yếu ước lượng hiệu năng. Sau khi hoàn tất báo cáo, để tạo mô hình triển khai, có thể chạy lại inner search trên toàn bộ development data rồi fit cấu hình được chọn trên toàn bộ development data. Không lấy outer test để chọn hyperparameter.

## 8. Group-aware và time-aware cross-validation

Random KFold/StratifiedKFold giả định cách chia ngẫu nhiên phù hợp với mục tiêu. Nếu quan sát có phụ thuộc hoặc thứ tự thời gian, cần splitter khác.

### 8.1. GroupKFold

GroupKFold bảo đảm các mẫu cùng group không xuất hiện ở cả train và validation trong một fold:

$$
G_{\mathrm{train}}\cap G_{\mathrm{valid}}=\varnothing.
$$

Ví dụ:

- Nhiều ảnh của cùng bệnh nhân.
- Nhiều giao dịch của cùng khách hàng.
- Nhiều bản ghi của cùng máy.
- Nhiều đoạn từ cùng video.

GroupKFold phù hợp khi mục tiêu là tổng quát hóa sang group mới. Nếu mục tiêu thực tế là dự đoán bản ghi tương lai của các group đã biết, temporal split theo từng group có thể phù hợp hơn.

### 8.2. StratifiedGroupKFold

StratifiedGroupKFold cố gắng đồng thời giữ các group nguyên vẹn và phân phối tỷ lệ lớp giữa các fold gần nhau. Đây là bài toán khó hơn stratification theo hàng vì kích thước group và tỷ lệ lớp từng group khác nhau.

Không phải lúc nào cũng có thể cân bằng chính xác. Cần kiểm tra phân phối lớp và số group mỗi fold sau khi tạo split.

### 8.3. TimeSeriesSplit

Với dữ liệu chuỗi thời gian, train thường nằm trước validation:

$$
t_{\mathrm{train}}<t_{\mathrm{valid}}.
$$

TimeSeriesSplit tạo các fold theo thứ tự thời gian, thường mở rộng tập train theo từng lần split. Nó tránh dùng tương lai để dự đoán quá khứ.

Các tham số như test_size, max_train_size và gap giúp điều chỉnh cửa sổ. gap có thể tạo khoảng cách giữa train và validation để giảm leakage do cửa sổ feature/label chồng lấn hoặc độ trễ thông tin.

### 8.4. Purged/embargo split

Trong một số bài toán tài chính hoặc chuỗi sự kiện có nhãn kéo dài qua nhiều khoảng thời gian, train và validation có thể chồng lấn thông tin dù timestamp khác nhau. Purging loại bỏ các quan sát train có label interval chồng với validation; embargo tạo khoảng đệm sau validation để giảm leakage.

Đây là thiết kế chuyên biệt; không thể thay bằng random KFold hoặc chỉ sắp xếp theo timestamp nếu label window chồng lấn.

### 8.5. Chọn splitter theo câu hỏi

| Câu hỏi triển khai | Splitter nên cân nhắc |
| --- | --- |
| Mẫu mới độc lập cùng phân phối | KFold hoặc StratifiedKFold |
| Khách hàng/bệnh nhân/thiết bị mới | GroupKFold hoặc StratifiedGroupKFold |
| Dự đoán tương lai | TimeSeriesSplit hoặc rolling-origin |
| Nhiều sự kiện có cửa sổ nhãn chồng lấn | Purged/embargo split |
| Miền/địa điểm mới | Group/domain holdout hoặc leave-one-domain-out |

Không kết hợp splitter chỉ để có score cao hơn. Splitter phải mô phỏng cách mô hình được dùng.

## 9. Preprocessing và feature selection bên trong từng fold

Một lỗi phổ biến là fit preprocessing trên toàn bộ dữ liệu trước khi cross-validation. Khi đó validation fold đã ảnh hưởng đến thống kê hoặc đặc trưng dùng để fit mô hình.

### 9.1. Các thao tác dễ gây leakage

- Imputation bằng median/mean của toàn bộ dữ liệu.
- StandardScaler fit trên toàn bộ dữ liệu.
- Feature selection dựa trên tương quan với target toàn bộ dữ liệu.
- PCA fit trước khi chia fold.
- Oversampling/SMOTE trước khi chia fold.
- Calibration hoặc threshold selection sử dụng validation/test sai vai trò.

### 9.2. Pipeline

Đặt preprocessing và estimator trong một Pipeline để mỗi fold chỉ fit các bước trên train fold:

$$
\text{Train fold}
\rightarrow
\text{fit preprocessing}
\rightarrow
\text{fit model}
\rightarrow
\text{transform/evaluate validation fold}.
$$

Validation fold chỉ đi qua các bước transform và predict, không được dùng để fit imputer/scaler/selector.

### 9.3. Resampling mất cân bằng

Nếu dùng SMOTE hoặc undersampling, chỉ áp dụng trên train fold. Resampling toàn bộ dataset trước CV làm các mẫu tổng hợp hoặc bản sao có thể lan sang validation.

Với imbalanced learning, dùng imblearn Pipeline để sampler được fit trong từng train fold.

### 9.4. Feature engineering có phụ thuộc dữ liệu

Feature engineering dựa trên kiến thức miền và quy tắc cố định có thể thực hiện trước split nếu không học tham số từ toàn bộ dataset và không dùng thông tin tương lai. Các biến đổi học thống kê từ dữ liệu phải fit trong fold.

Ví dụ, chuyển độ C sang độ F là phép biến đổi cố định; tính median để điền missing cần fit trên train fold. Tạo rolling mean cho dữ liệu thời gian cần bảo đảm cửa sổ chỉ nhìn về quá khứ.

## 10. So sánh phương pháp validation

| Phương pháp | Chi phí fit | Điểm mạnh | Hạn chế chính | Dùng khi |
| --- | ---: | --- | --- | --- |
| Holdout | Thấp | Đơn giản, nhanh, test cố định | Phụ thuộc một split | Dữ liệu lớn hoặc mô hình tốn kém |
| K-fold | Khoảng k lần | Tận dụng dữ liệu, đo biến động theo fold | Chi phí cao hơn; fold phụ thuộc | Dữ liệu độc lập, cùng phân phối |
| Stratified k-fold | Khoảng k lần | Giữ tỷ lệ lớp | Không xử lý group/time | Classification có lớp mất cân bằng |
| Repeated CV | R × k lần | Đo độ nhạy theo split | Chi phí cao, kết quả phụ thuộc | Dữ liệu nhỏ/vừa cần ổn định |
| LOOCV | n lần | Mỗi lần train gần toàn bộ dữ liệu | Rất tốn; metric từng fold hạn chế | Dữ liệu cực nhỏ, fit rẻ |
| Nested CV | Outer × inner × search | Đánh giá cả quy trình tuning | Rất tốn và phức tạp | Dữ liệu hạn chế, tuning nhiều |
| Group/time CV | Tùy số group/window | Mô phỏng deployment có cấu trúc | Fold có thể mất cân bằng/khó tạo | Dữ liệu phụ thuộc nhóm hoặc thời gian |

### 10.1. Ma trận lựa chọn nhanh

- **Dữ liệu lớn, mẫu độc lập:** holdout train/validation/test.
- **Dữ liệu vừa, classification mất cân bằng:** StratifiedKFold.
- **Dữ liệu nhỏ, kết quả phụ thuộc split:** RepeatedStratifiedKFold nếu ngân sách cho phép.
- **Nhiều hyperparameter, dữ liệu ít:** nested CV hoặc validation + test độc lập nếu đủ mẫu.
- **Nhiều bản ghi mỗi thực thể:** GroupKFold/StratifiedGroupKFold.
- **Dự đoán tương lai:** TimeSeriesSplit/rolling-origin.

### 10.2. Không chọn k chỉ vì điểm trung bình cao

Khi so sánh k=5 và k=10, metric khác nhau có thể do:

- Tập train mỗi fold có kích thước khác.
- Validation fold có kích thước khác.
- Thành phần lớp/nhóm khác.
- Random split khác nhau.

Hãy giữ các yếu tố khác nhất quán, kiểm tra phân phối từng fold và xem độ biến động thay vì chọn k có mean cao nhất trong một lần chạy.

## 11. Metric và cách tổng hợp kết quả cross-validation

CV tạo nhiều kết quả validation. Cách tổng hợp phải phù hợp metric và mục tiêu đánh giá.

### 11.1. Mean và standard deviation

Với metric $m_i$ của từng fold, báo:

$$
\bar m=\frac{1}{k}\sum_i m_i,\qquad s_m=SD(m_1,\ldots,m_k).
$$

Mean cho biết mức hiệu năng trung bình theo fold; standard deviation cho biết mức dao động giữa fold. Nên báo cả hai thay vì chỉ báo mean.

### 11.2. Không coi các fold là mẫu độc lập hoàn toàn

Train sets giữa các fold chồng lấn mạnh. Vì vậy, không nên lấy standard deviation chia $\sqrt{k}$ rồi diễn giải như standard error chính xác của một mẫu ngẫu nhiên độc lập. Các công thức khoảng tin cậy cho CV có nhiều biến thể và giả định riêng.

Khi cần khoảng bất định đáng tin cậy, cân nhắc bootstrap theo đơn vị độc lập, repeated CV với diễn giải thận trọng hoặc đánh giá trên test độc lập đủ lớn. Cần nói rõ phương pháp và đơn vị resampling.

### 11.3. Mean theo fold và pooled out-of-fold predictions

Hai cách tổng hợp có thể khác nhau:

- **Mean fold score:** tính metric từng fold rồi lấy trung bình.
- **Pooled OOF score:** ghép dự đoán out-of-fold của tất cả mẫu rồi tính một metric.

Với metric không tuyến tính như F1, hai kết quả không nhất thiết bằng nhau. Mean fold score cho mỗi fold trọng số như nhau; pooled score cho mỗi mẫu trọng số như nhau. Nếu fold có kích thước khác, sự khác biệt có thể đáng kể.

Nên nêu rõ đang báo cách nào. Với metric theo từng mẫu như log loss, pooled OOF thường có diễn giải trực tiếp; với F1, cần xem mục tiêu trọng số fold hay trọng số mẫu.

### 11.4. Out-of-fold prediction

Out-of-fold (OOF) prediction là dự đoán cho mỗi mẫu được tạo bởi mô hình chưa được fit trên mẫu đó. OOF hữu ích để:

- Tính pooled metric.
- Phân tích lỗi.
- Xây dựng meta-model trong stacking theo quy trình đúng.
- Kiểm tra calibration hoặc threshold trong một quy trình development phù hợp.

OOF không phải final test nếu đã dùng để lựa chọn mô hình hoặc threshold.

### 11.5. Metric theo lớp và nhóm

Với dữ liệu mất cân bằng, báo macro-F1, balanced accuracy, precision/recall từng lớp và confusion matrix. Với dữ liệu nhóm, báo metric theo group hoặc worst-group nếu mục tiêu cần tổng quát hóa sang group mới.

Một mean score cao có thể che giấu một fold hoặc một lớp có hiệu năng rất thấp. Luôn kiểm tra từng fold và từng nhóm quan trọng.

## 12. So sánh mô hình bằng cùng folds

Khi so sánh hai mô hình, dùng cùng các split để giảm nhiễu do cách chia dữ liệu khác nhau.

### 12.1. Paired comparison

Với cùng fold $i$, tính chênh lệch:

$$
d_i=m_i^{(A)}-m_i^{(B)}.
$$

Sau đó xem trung bình, độ phân tán và dấu của các chênh lệch. Nếu A tốt hơn B trên hầu hết fold, kết quả có tính nhất quán hơn so với chỉ nhìn hai mean độc lập.

Tuy nhiên, fold scores vẫn phụ thuộc vì tập train chồng lấn; không áp dụng paired t-test ngây thơ mà bỏ qua cấu trúc CV. Với so sánh thống kê, cần chọn kiểm định phù hợp thiết kế, số lần lặp và đơn vị độc lập.

### 12.2. Không chọn mô hình bằng một fold tốt nhất

Chọn model dựa trên fold có điểm cao nhất là lựa chọn theo nhiễu. Hãy dùng mean/OOF metric và xem độ ổn định qua fold, seed và nhóm.

### 12.3. Nhiều mô hình và multiple comparisons

Nếu thử rất nhiều thuật toán, feature set, hyperparameter và metric, xác suất có một cấu hình đạt điểm cao do may mắn tăng lên. Nested CV hoặc final test độc lập giúp giảm thiên lệch này. Cần lưu số lần thử và không liên tục mở test để chọn cấu hình.

## 13. Thực hành Python: Holdout và Stratified K-Fold

Ví dụ dùng dữ liệu phân loại giả lập mất cân bằng. Ta tách test trước, so sánh holdout validation và StratifiedKFold trên development data, đồng thời đặt preprocessing trong Pipeline.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    cross_validate,
)
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    balanced_accuracy_score,
    classification_report,
    f1_score,
)

X, y = make_classification(
    n_samples=3000,
    n_features=16,
    n_informative=8,
    n_redundant=4,
    weights=[0.90, 0.10],
    class_sep=1.0,
    random_state=42,
)

# Giu test rieng truoc khi tuning/chon mo hinh.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=7,
)

model = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42,
    ),
)

# Holdout validation tren development data.
X_train, X_valid, y_train, y_valid = train_test_split(
    X_dev,
    y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=8,
)
model.fit(X_train, y_train)
valid_pred = model.predict(X_valid)
print("Holdout balanced accuracy:",
      balanced_accuracy_score(y_valid, valid_pred))
print("Holdout macro F1:",
      f1_score(y_valid, valid_pred, average="macro"))

# Stratified 5-fold tren toan bo development data.
cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=9,
)
cv_result = cross_validate(
    model,
    X_dev,
    y_dev,
    cv=cv,
    scoring={
        "balanced_accuracy": "balanced_accuracy",
        "macro_f1": "f1_macro",
    },
    return_train_score=True,
)

for metric in ["test_balanced_accuracy", "test_macro_f1"]:
    values = cv_result[metric]
    print(
        metric,
        "mean=", values.mean(),
        "std=", values.std(ddof=1),
        "folds=", values,
    )

# Sau khi chot quy trinh, fit lai tren toan bo development data.
final_model = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42,
    ),
)
final_model.fit(X_dev, y_dev)
test_pred = final_model.predict(X_test)
print("Final test balanced accuracy:",
      balanced_accuracy_score(y_test, test_pred))
print("Final test macro F1:",
      f1_score(y_test, test_pred, average="macro"))
print(classification_report(y_test, test_pred))
~~~

### 13.1. Cách đọc kết quả

- Holdout validation và CV đều chỉ dùng development data.
- StratifiedKFold giữ tỷ lệ lớp tương đối đồng đều trong từng fold.
- Imputer và scaler được fit bên trong từng fold nhờ Pipeline.
- CV mean/std mô tả hiệu năng và độ dao động theo fold.
- Test chỉ được mở sau khi quy trình đã chốt.

Ví dụ tạo dữ liệu giả lập nên không chứng minh mô hình có thể tổng quát hóa trong một ứng dụng thật.

## 14. Thực hành Python: Nested cross-validation với GridSearchCV

Ví dụ sau minh họa tuning logistic regression bằng inner StratifiedKFold và đánh giá quy trình lựa chọn bằng outer StratifiedKFold. Tất cả preprocessing nằm trong pipeline.

~~~python
from sklearn.datasets import make_classification
from sklearn.model_selection import (
    StratifiedKFold,
    GridSearchCV,
    cross_validate,
)
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

X, y = make_classification(
    n_samples=1200,
    n_features=14,
    n_informative=7,
    n_redundant=3,
    weights=[0.85, 0.15],
    random_state=21,
)

pipeline = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=21,
    ),
)

param_grid = {
    "logisticregression__C": [0.01, 0.1, 1.0, 10.0],
}

inner_cv = StratifiedKFold(
    n_splits=4,
    shuffle=True,
    random_state=22,
)
outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=23,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=inner_cv,
    refit=True,
)

outer_result = cross_validate(
    search,
    X,
    y,
    cv=outer_cv,
    scoring={
        "macro_f1": "f1_macro",
        "balanced_accuracy": "balanced_accuracy",
    },
    return_estimator=True,
)

print("Outer macro-F1:",
      outer_result["test_macro_f1"])
print("Mean outer macro-F1:",
      outer_result["test_macro_f1"].mean())
print("Std outer macro-F1:",
      outer_result["test_macro_f1"].std(ddof=1))
print("Outer balanced accuracy:",
      outer_result["test_balanced_accuracy"])

for fold_index, fitted_search in enumerate(
    outer_result["estimator"], start=1
):
    print(
        "Outer fold", fold_index,
        "selected params:", fitted_search.best_params_,
        "inner best score:", fitted_search.best_score_,
    )
~~~

### 14.1. Cách diễn giải

- GridSearchCV thực hiện inner CV và chọn C trong từng outer training fold.
- cross_validate đánh giá search đã fit trên outer validation fold chưa dùng trong inner selection.
- Best inner score không phải ước lượng không thiên lệch của hiệu năng cuối; outer scores mới dùng để đánh giá quy trình chọn.
- Các outer fold vẫn phụ thuộc do tập train chồng lấn; báo cáo mean/std với diễn giải phù hợp.
- Dữ liệu ví dụ không có group/time dependency; bài toán thực tế cần thay splitter ở cả hai vòng nếu có cấu trúc.

## 15. Thực hành Python: GroupKFold và TimeSeriesSplit

### 15.1. GroupKFold cho dữ liệu nhiều bản ghi mỗi thực thể

Ví dụ này tạo nhiều quan sát cho mỗi khách hàng. Mục tiêu là đánh giá trên khách hàng chưa xuất hiện trong train.

~~~python
import numpy as np
from sklearn.model_selection import GroupKFold, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score

rng = np.random.default_rng(42)
n_groups = 60
rows_per_group = 8
groups = np.repeat(np.arange(n_groups), rows_per_group)

X = rng.normal(size=(len(groups), 6))
group_signal = rng.normal(size=n_groups)
logits = (
    0.8 * X[:, 0]
    - 0.5 * X[:, 1]
    + 0.4 * group_signal[groups]
)
probability = 1.0 / (1.0 + np.exp(-logits))
y = (rng.random(len(groups)) < probability).astype(int)

splitter = GroupKFold(n_splits=5)
model = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(max_iter=1000),
)

scores = cross_validate(
    model,
    X,
    y,
    cv=splitter,
    groups=groups,
    scoring=["balanced_accuracy", "f1_macro"],
)

print("Group balanced accuracy:", scores["test_balanced_accuracy"])
print("Group macro F1:", scores["test_f1_macro"])

# Kiem tra group khong giao nhau trong tung fold.
for train_idx, valid_idx in splitter.split(X, y, groups):
    assert set(groups[train_idx]).isdisjoint(set(groups[valid_idx]))
~~~

GroupKFold không bảo đảm tỷ lệ lớp cân bằng giữa các fold. Nếu mỗi group có thành phần lớp rất khác nhau, hãy kiểm tra phân phối sau split và cân nhắc StratifiedGroupKFold khi phiên bản scikit-learn hỗ trợ và mục tiêu cho phép.

### 15.2. TimeSeriesSplit cho dự báo tương lai

~~~python
import numpy as np
from sklearn.model_selection import TimeSeriesSplit

X_time = np.arange(100).reshape(-1, 1)
y_time = np.sin(np.arange(100) / 10.0)

time_cv = TimeSeriesSplit(
    n_splits=5,
    test_size=10,
    gap=2,
)

for fold, (train_idx, valid_idx) in enumerate(
    time_cv.split(X_time),
    start=1,
):
    assert train_idx.max() < valid_idx.min()
    print(
        "Fold", fold,
        "train:", train_idx[0], "to", train_idx[-1],
        "validation:", valid_idx[0], "to", valid_idx[-1],
    )
~~~

TimeSeriesSplit không tự tạo feature theo thời gian và không tự bảo đảm nhãn đã trưởng thành. Feature rolling, lag và target horizon phải được tạo point-in-time; nếu nhãn có khoảng thời gian chồng lấn, cần gap/purging phù hợp.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng train score làm kết quả cuối | Ước lượng quá lạc quan do mô hình đã thấy dữ liệu. | Dùng validation/CV và test độc lập. |
| Chọn split chỉ vì score cao | Giao thức không còn phản ánh deployment. | Xác định estimand trước khi chia. |
| Random split dữ liệu có group | Cùng thực thể xuất hiện ở train và validation. | GroupKFold hoặc group holdout. |
| Random split dữ liệu thời gian | Tương lai có thể lọt vào train khi dự đoán quá khứ. | TimeSeriesSplit/rolling-origin. |
| Nghĩ stratification xử lý mọi mất cân bằng | Tỷ lệ lớp được giữ nhưng group/time leakage vẫn còn. | Chọn splitter theo đơn vị độc lập và thời gian. |
| Dùng quá nhiều fold khi lớp hiếm rất ít | Một số fold thiếu lớp hoặc metric không ổn định. | Giảm k, thêm dữ liệu hoặc thiết kế đánh giá phù hợp. |
| Fit scaler/imputer/PCA trước CV | Validation ảnh hưởng preprocessing. | Đặt các bước trong Pipeline. |
| Oversampling trước khi chia fold | Mẫu gốc/tổng hợp có thể lan giữa train và validation. | Resample bên trong train fold bằng pipeline phù hợp. |
| Báo best inner CV score như kết quả cuối | Selection bias do chọn cấu hình tốt nhất. | Nested CV hoặc final test độc lập. |
| Coi fold scores độc lập để tính CI đơn giản | Khoảng bất định có thể sai. | Diễn giải phụ thuộc; bootstrap theo đơn vị độc lập hoặc test độc lập. |
| Chỉ báo mean CV | Che giấu fold kém hoặc độ biến động cao. | Báo mean, std, từng fold và per-class/group metrics. |
| Chọn mô hình theo fold tốt nhất | Tối ưu vào nhiễu của một fold. | So sánh trên cùng folds và tổng hợp đầy đủ. |
| Thay đổi split giữa các mô hình | Chênh lệch score lẫn với chênh lệch độ khó split. | Dùng cùng split indices khi so sánh. |
| Dùng test lặp đi lặp lại để tuning | Test trở thành validation. | Khóa test; nếu đã dùng để chọn, tạo test mới. |
| Dùng TimeSeriesSplit nhưng tạo feature nhìn tương lai | Leakage vẫn xảy ra dù split theo thời gian. | Tạo feature point-in-time và kiểm tra label window. |

## 17. Bài tập tự luyện

### Bài 1 — Chọn holdout hay k-fold

Một tập dữ liệu có 500.000 mẫu độc lập, mỗi lần huấn luyện mất 4 giờ và có đủ mẫu ở các lớp.

a. Holdout hay k-fold phù hợp hơn cho vòng phát triển ban đầu?

b. Nên giữ test cuối như thế nào?

c. Vì sao 10-fold có thể không đáng chi phí trong trường hợp này?

### Bài 2 — Stratified k-fold

Một bài toán phân loại có 1.000 mẫu, trong đó lớp dương chỉ có 25 mẫu.

a. Nếu dùng 5-fold, trung bình mỗi validation fold có bao nhiêu mẫu dương?

b. Vì sao stratification hữu ích?

c. Nếu dùng 10-fold thì mỗi fold có khoảng bao nhiêu mẫu dương và rủi ro gì?

### Bài 3 — Group leakage

Một bộ dữ liệu y tế có 12 lần đo cho mỗi bệnh nhân. Mục tiêu là dự đoán cho bệnh nhân mới.

a. Vì sao StratifiedKFold theo hàng có thể lạc quan?

b. Chọn splitter nào?

c. Nếu cần giữ tỷ lệ lớp, có thể cân nhắc phương pháp nào?

### Bài 4 — Nested CV

Một nhóm thử 80 cấu hình hyperparameter và báo cấu hình có CV score cao nhất làm kết quả cuối.

a. Vì sao score này có thể lạc quan?

b. Mô tả inner và outer loop.

c. Khi nào holdout validation + test độc lập đơn giản hơn?

### Bài 5 — Preprocessing leakage

Một nhóm fit StandardScaler và chọn feature trên toàn bộ dữ liệu trước khi chạy 5-fold CV.

a. Validation fold đã ảnh hưởng mô hình qua đường nào?

b. Cách sửa?

c. Nếu dùng SMOTE thì đặt ở đâu?

### Bài 6 — Tổng hợp metric

Ba fold có macro-F1 lần lượt 0,70; 0,80; 0,90.

a. Tính mean fold macro-F1.

b. Tính standard deviation mẫu xấp xỉ.

c. Vì sao không thể tự động xem các fold là quan sát độc lập?

### Bài 7 — Repeated CV

Một mô hình được đánh giá bằng 5-fold CV một lần và kết quả dao động nhiều theo fold.

a. RepeatedStratifiedKFold có thể giúp gì?

b. Nếu mỗi lần lặp 5 fold và lặp 3 lần, cần bao nhiêu lượt fit?

c. Vì sao không được xem 15 score là 15 quan sát độc lập?

### Bài 8 — TimeSeriesSplit

Một mô hình dự báo nhu cầu ngày mai dùng rolling mean 7 ngày. Dữ liệu được chia bằng TimeSeriesSplit nhưng rolling mean tính trên toàn bộ chuỗi trước khi split.

a. Có leakage không?

b. Vì sao temporal splitter chưa đủ?

c. Cần tạo rolling feature như thế nào?

### Bài 9 — Chọn giao thức

Một tập dữ liệu có 20 bệnh viện, mỗi bệnh viện có hàng nghìn hồ sơ. Mục tiêu là triển khai ở bệnh viện chưa từng xuất hiện; lớp bệnh hiếm và tỷ lệ lớp khác nhau theo bệnh viện.

a. Splitter nào nên cân nhắc?

b. Vì sao StratifiedKFold theo hàng không phù hợp?

c. Cần báo cáo metric và số lượng nào?

### Gợi ý tự đối chiếu

1. (a) Holdout vì dữ liệu lớn và fit tốn kém. (b) Giữ test độc lập, không dùng tuning; validation tách từ development. (c) 10-fold tăng chi phí nhiều trong khi một split có thể đủ mẫu.
2. (a) 25/5 = 5 mẫu dương. (b) Giúp mỗi fold có tỷ lệ lớp gần với toàn bộ dữ liệu. (c) Khoảng 2,5 mẫu/fold, một số fold có thể chỉ có 2–3 mẫu nên recall/F1 dao động mạnh.
3. (a) Cùng bệnh nhân có thể xuất hiện ở cả hai phía. (b) GroupKFold theo patient ID. (c) StratifiedGroupKFold nếu hỗ trợ và dữ liệu cho phép cân bằng group/lớp.
4. (a) Chọn cấu hình tốt nhất trong nhiều lần thử tận dụng nhiễu CV. (b) Inner chọn cấu hình trên outer train; outer fold đánh giá cấu hình đã chọn. (c) Khi đủ dữ liệu cho validation tuning và test cuối độc lập.
5. (a) Mean/scale và quan hệ feature-target được ước lượng có dùng validation. (b) Đặt scaler và selector trong Pipeline để fit trong mỗi train fold. (c) Trong imblearn Pipeline bên trong CV.
6. (a) Mean = 0,80. (b) Sample SD = 0,10. (c) Tập train chồng lấn giữa các fold làm score phụ thuộc.
7. (a) Đo độ nhạy kết quả với cách chia và seed. (b) 15 lượt fit. (c) Các lần lặp dùng lại dữ liệu và train sets phụ thuộc.
8. (a) Có thể, nếu rolling window chứa giá trị tương lai hoặc target leakage. (b) Splitter không sửa feature đã tính sai thời điểm. (c) Tạo rolling mean chỉ từ các quan sát đã có trước thời điểm dự đoán, thường shift trước khi rolling.
9. (a) GroupKFold/StratifiedGroupKFold hoặc leave-one-hospital-out. (b) Hồ sơ của cùng bệnh viện bị chia qua train/test, không mô phỏng bệnh viện mới. (c) Số bệnh viện và hồ sơ mỗi fold, số ca lớp hiếm, recall/precision/macro-F1 và metric theo từng bệnh viện cùng khoảng bất định.

## 18. Checklist chọn holdout, k-fold và stratified CV

- [ ] Đã xác định mục tiêu triển khai và estimand?
- [ ] Đã chọn đúng đơn vị độc lập (mẫu, khách hàng, bệnh nhân, thiết bị, thời gian)?
- [ ] Dữ liệu có đủ lớn để holdout vẫn có đủ mẫu mỗi lớp/nhóm?
- [ ] Nếu dùng k-fold, k có phù hợp số lượng mẫu lớp hiếm?
- [ ] Nếu classification mất cân bằng, đã cân nhắc stratification?
- [ ] Stratification có bỏ sót group/time dependency không?
- [ ] Nếu có group, đã dùng GroupKFold/StratifiedGroupKFold phù hợp?
- [ ] Nếu có thời gian, đã dùng temporal split và point-in-time features?
- [ ] Nếu tuning nhiều, đã cân nhắc nested CV hoặc test độc lập?
- [ ] Preprocessing, feature selection và resampling nằm trong pipeline/fold?
- [ ] Các mô hình được so sánh trên cùng split indices?
- [ ] Đã báo mean, std, từng fold và metric theo lớp/nhóm?
- [ ] Đã diễn giải đúng sự phụ thuộc giữa các fold?
- [ ] Test cuối chưa bị dùng để chọn mô hình hoặc threshold?
- [ ] Đã lưu random seed, splitter, indices và phiên bản dữ liệu?

## 19. Tổng kết

Holdout nhanh và đơn giản, phù hợp khi dữ liệu đủ lớn hoặc chi phí fit cao. K-fold tận dụng dữ liệu hiệu quả hơn và cho phép xem độ biến động theo fold. Stratified k-fold giữ tỷ lệ lớp trong từng fold, đặc biệt hữu ích với classification mất cân bằng, nhưng không xử lý phụ thuộc nhóm hoặc thời gian.

Repeated CV giúp quan sát độ nhạy theo cách chia; LOOCV chỉ phù hợp trong một số bài toán rất nhỏ và fit rẻ; nested CV đánh giá cả quy trình tuning bằng vòng trong/vòng ngoài. Khi dữ liệu có nhiều bản ghi mỗi thực thể hoặc có thứ tự thời gian, GroupKFold, StratifiedGroupKFold hoặc TimeSeriesSplit thường quan trọng hơn random stratification.

Preprocessing, feature selection, calibration và resampling phải được fit đúng bên trong train fold. Báo cáo nên nêu giao thức, metric từng fold, mean/standard deviation, metric theo lớp/nhóm và giới hạn của ước lượng. Test cuối cần được giữ độc lập khỏi quá trình lựa chọn.

**Phương pháp validation tốt là phương pháp mô phỏng đúng cách mô hình sẽ gặp dữ liệu mới, giữ được tính độc lập giữa train và đánh giá, đồng thời phù hợp với ngân sách và quy mô dữ liệu.**

