# Data leakage và các dạng rò rỉ trực tiếp, gián tiếp

## 1. Vì sao data leakage làm sai lệch kết quả đánh giá?

Một mô hình dự đoán khách hàng có rời bỏ dịch vụ trong 30 ngày tới. Khi xây dựng dữ liệu, nhóm vô tình đưa vào đặc trưng “ngày hủy tài khoản” được ghi nhận sau khi khách hàng đã rời bỏ. Mô hình đạt điểm gần như tuyệt đối trên tập test, nhưng khi triển khai tại thời điểm khách hàng còn đang sử dụng dịch vụ, đặc trưng này chưa tồn tại. Kết quả đánh giá cao chỉ phản ánh việc mô hình đã nhìn thấy dấu hiệu của đáp án.

Hiện tượng đó gọi là **data leakage (rò rỉ dữ liệu)**: thông tin mà mô hình không được phép biết tại thời điểm dự đoán đã ảnh hưởng đến quá trình huấn luyện, lựa chọn mô hình hoặc đánh giá. Leakage khiến ước lượng hiệu năng lạc quan, làm sai quyết định triển khai và che giấu khả năng khái quát hóa thực tế.

Rò rỉ có thể xảy ra theo cách trực tiếp, chẳng hạn đưa nhãn hoặc một bản sao của nhãn vào feature. Nó cũng có thể xảy ra gián tiếp, chẳng hạn chuẩn hóa dữ liệu trước khi chia train/test, chia ngẫu nhiên các bản ghi của cùng một khách hàng sang hai tập, hoặc chọn hyperparameter dựa trên kết quả test.

Một quy tắc thực tế giúp phát hiện nhiều dạng leakage là: **đối với mỗi dự đoán, hãy hỏi tại đúng thời điểm ra quyết định, hệ thống có thật sự biết giá trị này không?** Cần kiểm tra cả thời điểm phát sinh, thời điểm dữ liệu được ghi nhận, thời điểm dữ liệu sẵn sàng và cách feature được tổng hợp.

Trong module **AI_MACHINE_LEARNING**, người học chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào cách nhận diện rò rỉ trực tiếp và gián tiếp, thiết kế quy trình chia tập và tiền xử lý đúng, cũng như kiểm tra xem điểm số đánh giá có phản ánh tình huống triển khai hay không.

Sau bài học, người học có thể:

1. Định nghĩa data leakage và phân biệt nó với overfitting hoặc distribution shift.
2. Xác định thời điểm dự đoán, thời điểm phát sinh và thời điểm khả dụng của dữ liệu.
3. Nhận diện target leakage, post-outcome leakage và proxy leakage.
4. Phát hiện rò rỉ do chia train/test sai đơn vị, duplicate và dữ liệu theo thời gian.
5. Giải thích vì sao preprocessing, feature selection và resampling phải nằm trong pipeline của từng fold.
6. Thiết kế group split, temporal split và cross-validation phù hợp.
7. Tránh leakage khi dùng target encoding, aggregate features và rolling windows.
8. Kiểm tra leakage bằng audit feature, baseline, ablation và stress test.
9. Triển khai pipeline bằng scikit-learn và đánh giá mô hình trên dữ liệu chưa bị rò rỉ.

## 2. Định nghĩa và ranh giới của data leakage

### 2.1. Data leakage là gì?

Data leakage xảy ra khi thông tin không hợp lệ đối với quy trình dự đoán đi vào một hoặc nhiều giai đoạn:

- Huấn luyện mô hình.
- Tiền xử lý hoặc tạo đặc trưng.
- Chọn đặc trưng và hyperparameter.
- Chọn checkpoint hoặc ngưỡng quyết định.
- Đánh giá cuối cùng.

Thông tin không hợp lệ có thể là:
- Nhãn mục tiêu hoặc phép biến đổi gần như trực tiếp của nhãn.
- Dữ liệu được tạo sau thời điểm dự đoán.
- Thống kê được tính từ tập validation/test.
- Thông tin của cùng đối tượng xuất hiện ở cả train và test.
- Kết quả test đã được dùng lặp đi lặp lại để điều chỉnh mô hình.

Leakage không chỉ là một cột feature “quá tốt”. Nó có thể nằm trong cách tạo dataset, thứ tự thời gian, đơn vị chia tập, quy trình cross-validation hoặc cách nhóm nghiên cứu ra quyết định sau khi xem test score.

### 2.2. Thời điểm dự đoán là mốc tham chiếu

Với mỗi bài toán, hãy định nghĩa rõ:

- **Prediction time:** thời điểm mô hình phải đưa ra dự đoán.
- **Event time:** thời điểm sự kiện thực tế xảy ra.
- **Record time:** thời điểm sự kiện được ghi vào hệ thống.
- **Availability time:** thời điểm thông tin thực sự sẵn sàng cho hệ thống dự đoán.
- **Label horizon:** khoảng thời gian tương lai dùng để xác định nhãn.

Một feature chỉ hợp lệ nếu giá trị tương ứng đã có sẵn tại prediction time. Event time sớm hơn prediction time chưa đủ để kết luận feature hợp lệ nếu bản ghi chỉ được cập nhật hoặc đồng bộ sau đó.

Ví dụ:
- Giao dịch phát sinh lúc 10:00.
- Hệ thống ghi nhận lúc 10:07.
- Mô hình ra quyết định lúc 10:03.

Giao dịch có event time trước prediction time nhưng availability time sau prediction time. Nếu hệ thống lúc 10:03 chưa thể truy cập giao dịch đó, dùng nó vẫn là leakage.

### 2.3. Leakage khác overfitting như thế nào?

| Hiện tượng | Nguyên nhân chính | Dấu hiệu thường gặp |
| --- | --- | --- |
| Data leakage | Thông tin không hợp lệ lọt vào train/tuning/evaluation | Điểm test bất thường cao, hiệu năng triển khai giảm mạnh |
| Overfitting | Mô hình khớp quá sát nhiễu hoặc đặc điểm riêng của train | Train tốt, validation/test kém |
| Distribution shift | Phân phối dữ liệu triển khai khác dữ liệu huấn luyện | Hiệu năng suy giảm theo thời gian hoặc nhóm |
| Label noise | Nhãn sai hoặc không nhất quán | Trần hiệu năng thấp, lỗi khó học |
| Sampling bias | Tập dữ liệu không đại diện cho population mục tiêu | Metric không phản ánh nhóm triển khai |

Các hiện tượng có thể cùng xuất hiện. Leakage có thể làm train và test đều có vẻ tốt, trong khi overfitting thường thể hiện khoảng cách giữa train và tập đánh giá độc lập.

### 2.4. Direct leakage và indirect leakage

**Direct leakage (rò rỉ trực tiếp):**
- Feature chứa chính target.
- Feature là phép biến đổi xác định của target.
- Feature được tạo sau khi kết quả đã xảy ra.
- Cột trạng thái cuối cùng hoặc mã kết quả được đưa vào dự đoán trước khi kết quả có.

**Indirect leakage (rò rỉ gián tiếp):**
- Chia tập sai khiến thông tin cùng đối tượng hoặc tương lai lọt sang train.
- Fit scaler, imputer, encoder hoặc feature selector trên toàn bộ dữ liệu.
- Dùng test để chọn mô hình hoặc ngưỡng.
- Tính aggregate bằng dữ liệu tương lai.
- Dùng target encoding không cross-fit.
- Duplicate hoặc bản ghi gần trùng lặp đi qua các split khác nhau.

Ranh giới này hữu ích cho phân loại lỗi, nhưng không phải mọi hệ thống đều đặt tên hai nhóm giống nhau. Điều quan trọng là mô tả nguồn thông tin và lý do nó không hợp lệ tại thời điểm dự đoán.

## 3. Target leakage và post-outcome leakage

### 3.1. Target leakage

Target leakage xảy ra khi feature chứa target hoặc thông tin gần như xác định target.

Ví dụ dự đoán khách hàng có gia hạn hợp đồng:
- Target: hợp đồng có gia hạn trong 30 ngày tới hay không.
- Feature hợp lệ: thời gian sử dụng, số lần liên hệ hỗ trợ đã xảy ra trước prediction time.
- Feature rò rỉ: trạng thái “đã gia hạn”, mã hợp đồng mới hoặc ngày gia hạn thực tế được cập nhật sau quyết định.

Nếu mô hình nhìn thấy trạng thái đã gia hạn, bài toán dự đoán trở thành bài toán đọc lại kết quả.

### 3.2. Post-outcome leakage

Một feature có thể không trùng với nhãn nhưng vẫn được tạo sau khi outcome xảy ra.

Ví dụ dự đoán bệnh nhân có tái nhập viện trong 30 ngày:
- Thời điểm dự đoán: khi bệnh nhân xuất viện.
- Feature hợp lệ: tuổi, chẩn đoán, xét nghiệm và thuốc đã có trước lúc xuất viện.
- Feature không hợp lệ: kết quả khám sau xuất viện, cuộc gọi theo dõi sau 7 ngày, hoặc mã thanh toán được hoàn tất sau khi tái nhập viện.

Post-outcome leakage thường xuất hiện trong dữ liệu y tế, tín dụng, bảo hiểm, vận hành và dữ liệu sự kiện có cập nhật trạng thái.

### 3.3. Proxy leakage

Proxy leakage xảy ra khi một feature đóng vai trò đại diện gần như hoàn hảo cho outcome dù không mang tên target.

Ví dụ:
- Dự đoán khoản vay vỡ nợ bằng mã quy trình thu hồi nợ.
- Dự đoán gian lận bằng cờ “đã xác nhận gian lận”.
- Dự đoán khách hàng rời bỏ bằng trạng thái “đã đóng tài khoản”.
- Dự đoán giao hàng trễ bằng trường “lý do giao thất bại” được ghi sau thời điểm giao.

Một proxy có thể hữu ích nếu thực sự có sẵn tại prediction time và có quan hệ hợp lệ với target. Không thể kết luận chỉ từ tương quan cao; cần truy vết nguồn và thời điểm phát sinh.

### 3.4. Feature hợp lệ có tương quan cao không phải tự động là leakage

Ví dụ điểm tín dụng hiện tại có thể tương quan mạnh với khả năng vỡ nợ tương lai. Nếu điểm này được tính trước thời điểm cấp khoản vay và có sẵn khi ra quyết định, nó là feature hợp lệ.

Câu hỏi cần đặt không phải “feature có tương quan cao với target không?”, mà là:
- Feature được tạo khi nào?
- Ai hoặc hệ thống nào tạo ra nó?
- Nó có sử dụng target hoặc outcome tương lai không?
- Giá trị đó có sẵn trong luồng production tại prediction time không?

## 4. Leakage do chia train/test sai

### 4.1. Random split không phù hợp với mọi dữ liệu

Random split thường giả định các mẫu có thể được xem là độc lập và cùng phân phối. Giả định này có thể sai khi dữ liệu có:
- Nhiều bản ghi trên cùng khách hàng.
- Nhiều ảnh của cùng một vật thể hoặc người.
- Nhiều cửa sổ trích từ cùng chuỗi.
- Nhiều câu từ cùng tài liệu.
- Nhiều giao dịch liên quan cùng tài khoản.
- Quan hệ thời gian rõ rệt.

Nếu các mẫu liên quan bị chia sang train và test, mô hình có thể ghi nhớ danh tính, bối cảnh hoặc nội dung gần trùng lặp.

### 4.2. Group leakage

Ví dụ một bệnh nhân có 20 lần khám. Nếu 15 lần khám nằm trong train và 5 lần trong test, mô hình có thể học đặc điểm riêng của bệnh nhân rồi được kiểm tra trên chính bệnh nhân đó.

Nếu mục tiêu là dự đoán cho bệnh nhân mới, cần giữ toàn bộ bản ghi của một bệnh nhân trong cùng split. Có thể dùng GroupShuffleSplit hoặc GroupKFold.

Nếu mục tiêu là dự đoán lần khám tiếp theo của bệnh nhân đã biết, split theo bệnh nhân có thể không phản ánh đúng tình huống. Khi đó phải mô phỏng thứ tự thời gian và chỉ dùng lịch sử trước lần khám cần dự đoán. Đơn vị split phụ thuộc câu hỏi triển khai.

### 4.3. Duplicate và near-duplicate leakage

Các trường hợp thường gặp:
- Một ảnh được lưu ở nhiều đường dẫn.
- Cùng văn bản xuất hiện với khác khoảng trắng hoặc dấu câu.
- Bản ghi được nhân bản qua ETL.
- Các cửa sổ chuỗi thời gian chồng lấn gần như toàn bộ.
- Một tài liệu được tách thành nhiều đoạn và chia sang hai tập.

Exact duplicate có thể phát hiện bằng hash sau normalization. Near-duplicate cần similarity hoặc domain-specific matching. Sau khi phát hiện, phải nhóm các bản ghi tương đương trước khi chia tập nếu chúng không độc lập trong bài toán.

### 4.4. Leakage do cửa sổ chồng lấn

Giả sử tạo cửa sổ 30 ngày để dự đoán ngày kế tiếp. Hai mẫu liên tiếp chia sẻ 29 ngày dữ liệu. Nếu một mẫu ở train và mẫu còn lại ở test, phần lớn input gần như giống nhau.

Với chuỗi thời gian, cần chia theo forecast origin và bảo đảm các cửa sổ train không sử dụng thông tin sau cutoff. Tùy label horizon, có thể cần gap hoặc purge window giữa train và test để tránh overlap giữa vùng feature/label.

### 4.5. Chọn split theo mục tiêu triển khai

| Mục tiêu thực tế | Cách chia thường phù hợp |
| --- | --- |
| Dự đoán mẫu mới i.i.d. | Stratified random split hoặc K-fold |
| Dự đoán người dùng/bệnh nhân mới | Group split theo user/patient |
| Dự đoán tài liệu mới | Group split theo document |
| Dự báo tương lai | Temporal split hoặc rolling-origin |
| Dự đoán thiết bị mới | Group split theo device |
| Dự đoán tương lai cho nhóm đã biết | Temporal split bên trong từng nhóm |
| Dữ liệu vừa có nhóm vừa có thời gian | Split tùy chỉnh theo group và cutoff thời gian |

Không có một splitter phù hợp cho mọi dataset. Hãy xác định đơn vị độc lập và câu hỏi tổng quát hóa trước khi chia.

## 5. Leakage trong preprocessing

### 5.1. Scaling trên toàn bộ dữ liệu

Sai quy trình:
1. Gộp train và test.
2. Fit StandardScaler trên toàn bộ dữ liệu.
3. Chia train/test.
4. Huấn luyện và đánh giá.

Scaler đã sử dụng mean và standard deviation của test. Đây là thông tin từ phân phối đánh giá đã ảnh hưởng preprocessing của train.

Quy trình đúng:
1. Chia train/validation/test.
2. Fit scaler chỉ trên train.
3. Transform validation/test bằng scaler đã fit.
4. Khi cross-validation, fit scaler riêng trong từng training fold.

### 5.2. Imputation

Nếu tính median để điền missing values từ toàn bộ dataset trước khi split, thống kê test đã đi vào preprocessing. Dùng SimpleImputer bên trong Pipeline để mỗi fold tự học median từ training fold.

### 5.3. Encoding

One-hot encoding hoặc vocabulary learning có thể phụ thuộc tập dữ liệu. Với quy trình inductive, encoder phải fit trên train; category mới trong test cần được xử lý rõ ràng, ví dụ handle_unknown="ignore".

Nếu triển khai transductive và production thực sự được phép nhìn toàn bộ tập không nhãn trước khi dự đoán, một số phép biến đổi không giám sát trên pool có thể hợp lệ. Tuy nhiên, phải định nghĩa rõ thiết lập và không được dùng nhãn test hoặc thông tin outcome tương lai.

### 5.4. PCA và feature transformation

Fit PCA trên toàn bộ dữ liệu trước khi split cũng dùng cấu trúc phân phối của test để xác định principal components. Trong đánh giá inductive, PCA phải nằm trong pipeline và fit trên training fold.

Điều tương tự áp dụng cho:
- Feature selection dựa trên variance.
- Clustering dùng làm feature.
- Learned embeddings được fine-tune trên dữ liệu.
- Dimensionality reduction.
- Learned imputation.
- Outlier thresholds được ước lượng từ dữ liệu.

### 5.5. Text vectorization

TF-IDF học vocabulary và inverse document frequency từ tập fit. Nếu fit vectorizer trên toàn bộ corpus rồi mới chia, test đã ảnh hưởng vocabulary/IDF.

Dùng Pipeline để vectorizer fit riêng trên train. Nếu có vocabulary cố định từ bên ngoài và đã được xác định trước, có thể dùng như tài nguyên bên ngoài nhưng cần ghi rõ nguồn và thời điểm.

## 6. Leakage trong feature selection và hyperparameter tuning

### 6.1. Feature selection trước cross-validation

Giả sử nhóm tính tương quan giữa tất cả feature và target trên toàn dataset, chọn 20 feature tốt nhất rồi chạy cross-validation. Nhãn của validation fold đã tham gia chọn feature, nên điểm cross-validation lạc quan.

Feature selection có giám sát phải fit bên trong mỗi training fold. Pipeline giúp thực hiện điều này đúng.

### 6.2. Tuning lặp lại trên test

Nếu nhóm thử 100 cấu hình rồi chọn cấu hình có test score cao nhất, test đã trở thành một phần của quy trình chọn mô hình. Dù không đưa test trực tiếp vào gradient, quyết định của con người đã thích nghi với kết quả test.

Cách làm đúng:
- Dùng validation hoặc inner cross-validation để chọn hyperparameter.
- Cố định mô hình và protocol.
- Chỉ dùng test độc lập cho đánh giá cuối.
- Nếu cần ước lượng hiệu năng của toàn bộ quy trình tuning, dùng nested cross-validation hoặc một test set ngoài cùng chưa được xem.

### 6.3. Early stopping

Nếu chọn epoch tốt nhất bằng test loss, test đã tham gia chọn checkpoint. Early stopping cần dùng validation set. Test chỉ được dùng sau khi checkpoint cuối đã cố định.

### 6.4. Threshold tuning

Với bài toán phân loại, ngưỡng 0,5 không phải lúc nào cũng tối ưu. Có thể chọn threshold theo chi phí false positive/false negative trên validation. Không chọn threshold dựa trên test rồi báo test score như một đánh giá độc lập.

### 6.5. Repeated holdout và human-in-the-loop leakage

Ngay cả khi nhóm không chạy thuật toán tự động trên test, việc xem lỗi test, sửa feature, thử lại và lặp đi lặp lại cũng khiến test ảnh hưởng quyết định phát triển.

Khi test đã được dùng để định hướng nhiều vòng, cần một tập đánh giá mới hoặc nested evaluation để có ước lượng độc lập hơn.

## 7. Leakage trong resampling và target encoding

### 7.1. Oversampling trước khi split

Sai quy trình:
1. Áp dụng SMOTE trên toàn dataset.
2. Chia train/test.
3. Đánh giá mô hình.

SMOTE có thể tạo mẫu tổng hợp dựa trên láng giềng của các mẫu mà sau đó rơi vào test. Các điểm tổng hợp và điểm gốc có quan hệ gần nhau ở hai tập, làm test không còn độc lập.

Đúng quy trình:
1. Chia train/test trước.
2. Trong mỗi training fold, fit resampling chỉ trên fold train.
3. Transform/resample training fold.
4. Fit model.
5. Validation/test giữ nguyên phân phối thật.

Với scikit-learn và imbalanced-learn, dùng imblearn Pipeline để sampler chỉ chạy khi fit trên training fold.

### 7.2. Target encoding

Target encoding thay category bằng thống kê target của category đó, ví dụ mean(y) theo nhóm sản phẩm. Nếu tính mean target trên toàn dataset, nhãn của validation/test đã đi vào feature.

Ngay cả khi chỉ tính trên train, một mẫu train có thể tự đóng góp target của chính nó vào encoding, gây self-leakage và overfit, nhất là category hiếm.

Cách xử lý:
- Cross-fitting / out-of-fold target encoding cho training rows.
- Fit mapping trên toàn training fold sau khi tạo encoding OOF.
- Với validation/test, transform bằng mapping được fit trên training fold.
- Smoothing và xử lý category ít mẫu.
- Với dữ liệu thời gian, chỉ dùng target quá khứ đã có sẵn, không dùng nhãn tương lai.

### 7.3. SMOTE và pipeline

Sampler phải nằm trong pipeline dành cho imbalanced-learn, vì sampler có fit_resample thay vì transform thông thường. Nếu áp dụng sampler bên ngoài cross-validation, rò rỉ có thể xảy ra giữa fold.

## 8. Leakage trong aggregate features và dữ liệu sự kiện

### 8.1. Aggregate tính từ toàn bộ lịch sử

Giả sử dự đoán giao dịch hiện tại có gian lận hay không, feature là số giao dịch gian lận trung bình của khách hàng. Nếu aggregate được tính từ toàn bộ dữ liệu, các giao dịch gian lận tương lai có thể ảnh hưởng feature của giao dịch quá khứ.

Cần tính aggregate as-of prediction time:
- Chỉ lấy các sự kiện đã có trước cutoff.
- Loại chính bản ghi đang dự đoán nếu mục tiêu yêu cầu lịch sử trước đó.
- Không dùng target tương lai.
- Tôn trọng availability time.

### 8.2. Rolling statistics

Với chuỗi yₜ, dự đoán yₜ, rolling mean phải chỉ dùng các quan sát trước t:

**rolling_meanₜ = mean(yₜ₋₁, yₜ₋₂, …, yₜ₋ₖ)**.

Nếu tính rolling mean rồi không shift, yₜ có thể nằm trong chính feature dự đoán yₜ. Cách tạo phổ biến là shift(1) trước rolling.

### 8.3. Group aggregate và target

Các aggregate như số lần mua, số lần khiếu nại hoặc tổng chi tiêu có thể hợp lệ nếu chỉ dùng lịch sử đã có. Nhưng aggregate từ toàn bộ thời gian hoặc dùng outcome tương lai sẽ rò rỉ.

Không phải cứ groupby theo customer là leakage. Cần xác định:
- Cutoff thời gian cho từng dự đoán.
- Bản ghi được phép nhìn thấy.
- Có bao gồm chính sample hiện tại không.
- Aggregate được tính lại trong production như thế nào.

### 8.4. Join và snapshot leakage

Join dữ liệu có thể tạo leakage khi:
- Join bảng trạng thái cuối cùng thay vì snapshot tại thời điểm dự đoán.
- Chọn bản ghi mới nhất nhưng bản ghi đó phát sinh sau cutoff.
- Dùng bảng hậu kiểm đã bổ sung outcome.
- Join nhầm khóa khiến target của một mẫu khác gắn vào feature.

Nên lưu snapshot/as-of timestamp và kiểm tra cardinality của join. Đặc biệt kiểm tra quan hệ one-to-many làm tăng số dòng và nhân bản nhãn.

## 9. Leakage trong dữ liệu thời gian

### 9.1. Future leakage

Future leakage xảy ra khi feature tại thời điểm t sử dụng thông tin sau t. Ví dụ dự báo doanh số tuần tới nhưng dùng:
- Giá khuyến mại được cập nhật sau khi tuần bắt đầu.
- Tổng doanh thu cả tháng.
- Số lượng tồn kho cuối tuần.
- Bản ghi hiệu chỉnh sau khi biết kết quả.

Các biến tương lai đã biết trước, như lịch nghỉ lễ hoặc lịch khuyến mại đã được phê duyệt trước prediction time, có thể hợp lệ. Phải phân biệt “thời điểm trong tương lai” với “thông tin chỉ được biết trong tương lai”.

### 9.2. Temporal split

Một split cơ bản:
- Train: giai đoạn cũ.
- Validation: giai đoạn tiếp theo.
- Test: giai đoạn mới nhất.

Mô phỏng đúng việc huấn luyện trên quá khứ và dự đoán tương lai.

### 9.3. Purging và embargo

Trong dữ liệu có label horizon hoặc cửa sổ quan sát chồng lấn, chỉ chia theo timestamp có thể chưa đủ. Nếu nhãn train được xác định bằng kết quả trong một khoảng tương lai kéo dài sang test, các mẫu ở ranh giới có thể chia sẻ thông tin.

- **Purging:** loại khỏi train các mẫu có khoảng label/feature overlap với vùng đánh giá.
- **Embargo:** đặt một khoảng đệm thời gian sau vùng train/test để giảm phụ thuộc do các mẫu gần nhau.

Độ dài gap phải dựa trên horizon, window và cơ chế tạo nhãn; không chọn tùy ý.

### 9.4. Backtesting

Rolling-origin evaluation lặp lại nhiều cutoff:
1. Fit trên dữ liệu trước cutoff.
2. Dự đoán giai đoạn kế tiếp.
3. Dời cutoff.
4. Lặp lại.

Mỗi fold cần tái tạo preprocessing, feature generation và model fitting chỉ từ dữ liệu có sẵn tại cutoff. Nếu một feature được cập nhật muộn, phải dùng phiên bản mà production thực sự biết tại thời điểm đó.

## 10. Leakage trong dữ liệu nhóm, không gian và mạng lưới

### 10.1. Group split

Nếu mục tiêu là tổng quát hóa sang nhóm mới, các group phải tách biệt giữa train và test. Ví dụ:
- Patient ID.
- Customer ID.
- Household ID.
- Device ID.
- Document ID.
- Store ID hoặc geographic region.

Group split có thể làm metric thấp hơn random split, nhưng thường phản ánh đúng câu hỏi “mô hình có hoạt động với nhóm chưa từng thấy không?”.

### 10.2. Spatial leakage

Các điểm địa lý gần nhau thường có tương quan. Random split có thể đặt các điểm gần nhau ở hai tập, khiến mô hình nội suy vị trí lân cận thay vì tổng quát hóa sang vùng mới.

Nếu triển khai ở vùng địa lý chưa thấy, cân nhắc spatial block split hoặc giữ một số vùng hoàn toàn ngoài train.

### 10.3. Graph leakage

Trong dữ liệu đồ thị, node test có thể kết nối trực tiếp với node train. Việc dùng cấu trúc đồ thị có thể là hợp lệ trong transductive node prediction nếu production cũng biết graph đầy đủ. Nhưng nếu mục tiêu là inductive prediction cho node hoặc graph mới, cần tách đúng đối tượng và thông tin cạnh.

Cần công bố rõ:
- Inductive hay transductive.
- Node features nào có sẵn.
- Graph topology có được biết tại inference không.
- Cạnh tương lai hoặc quan hệ tạo sau outcome có bị dùng không.

## 11. Leakage trong text, image và dữ liệu đa phương thức

### 11.1. Text leakage

Các dấu hiệu:
- Câu trả lời hoặc nhãn xuất hiện trong nội dung văn bản.
- Tên file hoặc đường dẫn chứa class label.
- Template của nguồn dữ liệu mã hóa nhãn.
- Các bản sao cùng tài liệu nằm ở train và test.
- Vectorizer hoặc vocabulary fit trên toàn corpus.
- Metadata được tạo sau khi tài liệu được phân loại.

Cần kiểm tra cả nội dung, metadata, filename, document ID và nguồn xuất bản.

### 11.2. Image leakage

Các trường hợp:
- Nhiều crop hoặc augment từ cùng ảnh gốc nằm ở các split khác nhau.
- Ảnh của cùng bệnh nhân/đối tượng ở cả train và test khi mục tiêu là đối tượng mới.
- Watermark hoặc chữ trên ảnh trực tiếp chứa nhãn.
- Tên thư mục hoặc file mã hóa class.
- Ảnh hậu xử lý sau khi chuyên gia đã đánh dấu outcome.

Hãy split theo image source, subject hoặc acquisition session trước khi augment. Augmentation chỉ thực hiện trên training fold.

### 11.3. Multimodal leakage

Một modality có thể chứa kết quả hậu nghiệm dù modality khác hợp lệ. Ví dụ:
- Ảnh trước sự kiện nhưng caption được viết sau khi biết kết quả.
- Audio ban đầu nhưng transcript đã được biên tập theo nhãn.
- Metadata có trường “review outcome” được thêm sau phân tích.

Kiểm tra lineage và availability time của từng modality, không chỉ timestamp của file chính.

## 12. Quy trình phát hiện data leakage

### 12.1. Feature availability audit

Lập bảng cho từng feature:

| Trường cần kiểm tra | Câu hỏi |
| --- | --- |
| Feature name | Tên và định nghĩa nghiệp vụ là gì? |
| Source | Được lấy từ bảng/hệ thống nào? |
| Event time | Sự kiện phát sinh lúc nào? |
| Availability time | Khi nào hệ thống dự đoán biết được? |
| Transformation | Có aggregate, join hoặc hậu xử lý nào? |
| Target relation | Có dùng target hoặc outcome tương lai không? |
| Production availability | Feature có tồn tại đúng lúc inference không? |
| Owner | Ai xác nhận nguồn và quy tắc? |

Feature chưa rõ nguồn hoặc thời điểm cần được đánh dấu để điều tra trước khi đưa vào model.

### 12.2. Suspiciously high performance

Điểm gần 100% không tự động chứng minh leakage, nhưng là tín hiệu cần điều tra:
- Kiểm tra feature importance và permutation importance.
- Kiểm tra các feature có tương quan gần tuyệt đối với target.
- Loại bỏ từng feature nghi vấn và đo lại.
- Kiểm tra duplicate và group overlap.
- Dùng temporal/group split nghiêm ngặt hơn.
- So sánh với baseline đơn giản.

### 12.3. Ablation test

Ablation loại một feature hoặc nhóm feature khỏi mô hình:
1. Huấn luyện mô hình đầy đủ.
2. Loại nhóm feature nghi vấn.
3. Huấn luyện lại trên cùng split.
4. So sánh metric và lỗi.
5. Truy vết nguồn nếu metric giảm bất thường.

Nếu loại một feature làm score giảm từ gần hoàn hảo xuống mức thực tế hơn, cần điều tra feature đó. Tuy nhiên, feature quan trọng không nhất thiết là leakage; cần kiểm tra thời điểm và nguồn.

### 12.4. Permutation và label-shuffle sanity checks

- Permutation importance trên validation/test độc lập giúp xem mô hình phụ thuộc feature nào.
- Shuffle target trên train rồi huấn luyện lại: mô hình không nên đạt hiệu năng tốt trên target thật ở test.
- Nếu score vẫn cao sau khi shuffle target, có thể có lỗi trong pipeline, nhãn bị gắn sai, duplicate hoặc evaluation bug.

Label shuffling phải được thiết kế đúng theo đơn vị độc lập; với group/time data, shuffle tùy tiện có thể phá cấu trúc cần giữ.

### 12.5. Stress test bằng split khó hơn

Thử:
- Group split thay random split.
- Temporal split thay random split.
- Deduplicate trước khi chia.
- Loại feature hậu nghiệm.
- Hold out nguồn dữ liệu hoặc khu vực mới.
- Kiểm tra performance theo thời gian và nhóm.

Nếu score giảm mạnh, cần xác định liệu random split ban đầu đã đo một bài toán dễ hơn mục tiêu triển khai hay có leakage cụ thể.

## 13. Python: pipeline chống leakage với scikit-learn

Ví dụ phân loại nhị phân có cả feature số và categorical. Split trước, sau đó toàn bộ imputation, scaling và one-hot encoding nằm trong Pipeline/ColumnTransformer. Khi cross-validation, các bước preprocessing được fit riêng trên mỗi training fold.

Ví dụ giả định df là DataFrame đã được nạp, target churned được xác định theo một label horizon hoàn chỉnh và các feature đã qua bước audit availability time. Các cột feature không được chứa trạng thái được cập nhật sau khi churn xảy ra.

~~~python
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


numeric_features = ["age", "monthly_spend", "support_calls"]
categorical_features = ["plan_type", "region"]

X = df[numeric_features + categorical_features]
y = df["churned"]

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

model = Pipeline([
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000)),
])

model.fit(X_train, y_train)
predictions = model.predict(X_test)

print(classification_report(y_test, predictions))
~~~

### 13.1. Cross-validation đúng cách

~~~python
from sklearn.model_selection import StratifiedKFold, cross_validate

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

scores = cross_validate(
    model,
    X_train,
    y_train,
    cv=cv,
    scoring=["accuracy", "f1", "roc_auc"],
    return_train_score=True,
)

print("Validation F1:", scores["test_f1"])
print("Mean validation F1:", scores["test_f1"].mean())
~~~

Pipeline đảm bảo imputer, scaler và encoder được fit bên trong mỗi training fold. Ví dụ này giả định mẫu độc lập theo cách phù hợp với stratified random split; nếu có customer/document/device hoặc thời gian, cần thay splitter bằng group/time-aware strategy.

Nếu dùng cross-validation để chọn mô hình hoặc hyperparameter, hãy thực hiện bước đó trên X_train trước, cố định cấu hình, sau đó fit lại trên toàn bộ X_train và đánh giá X_test một lần. scikit-learn đặt tiền tố test_ cho điểm trên fold được giữ lại trong cross-validation; các điểm đó là validation scores của từng fold, không phải final test score độc lập.

## 14. Python: Group split và Time split

### 14.1. Group split

Nếu mục tiêu là dự đoán cho khách hàng mới, các bản ghi cùng khách hàng phải ở cùng một split.

~~~python
from sklearn.model_selection import GroupShuffleSplit

groups = df["customer_id"]

splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.2,
    random_state=42,
)

train_idx, test_idx = next(
    splitter.split(X, y, groups=groups)
)

X_train = X.iloc[train_idx]
X_test = X.iloc[test_idx]
y_train = y.iloc[train_idx]
y_test = y.iloc[test_idx]

assert set(groups.iloc[train_idx]).isdisjoint(
    set(groups.iloc[test_idx])
)
~~~

Nếu cần cross-validation theo group, dùng GroupKFold hoặc StratifiedGroupKFold khi có sẵn và phù hợp với phiên bản scikit-learn. Không chia ngẫu nhiên các dòng nếu cùng group có thể xuất hiện ở nhiều dòng.

### 14.2. Time split

~~~python
from sklearn.model_selection import TimeSeriesSplit

df_sorted = df.sort_values("prediction_time").reset_index(drop=True)

X_time = df_sorted[numeric_features + categorical_features]
y_time = df_sorted["target"]

time_cv = TimeSeriesSplit(
    n_splits=5,
    gap=7,
)

for fold, (train_idx, test_idx) in enumerate(
    time_cv.split(X_time),
    start=1,
):
    X_train = X_time.iloc[train_idx]
    X_test = X_time.iloc[test_idx]
    y_train = y_time.iloc[train_idx]
    y_test = y_time.iloc[test_idx]

    assert (
        df_sorted["prediction_time"].iloc[train_idx].max()
        < df_sorted["prediction_time"].iloc[test_idx].min()
    )

    print(
        fold,
        len(train_idx),
        len(test_idx),
        df_sorted["prediction_time"].iloc[train_idx].max(),
        df_sorted["prediction_time"].iloc[test_idx].min(),
    )
~~~

TimeSeriesSplit chia theo thứ tự mẫu đã sắp xếp. Tham số gap được tính theo số dòng, không tự động hiểu label horizon hoặc khoảng thời gian lịch. Cần chọn gap theo tần suất dữ liệu và quy trình tạo feature/label; nếu có nhiều mẫu cùng timestamp hoặc nhiều group, có thể cần custom splitter.

## 15. Python: tránh leakage trong rolling features

~~~python
import pandas as pd

df = df.sort_values(
    ["customer_id", "event_time"]
).copy()

# Dự đoán outcome của bản ghi hiện tại.
# Chỉ dùng các sự kiện trước bản ghi hiện tại của cùng khách hàng.
df["prior_7_mean"] = (
    df.groupby("customer_id")["amount"]
      .transform(
          lambda series: series.shift(1).rolling(
              window=7,
              min_periods=1,
          ).mean()
      )
)

df["prior_7_count"] = (
    df.groupby("customer_id")["amount"]
      .transform(
          lambda series: series.shift(1).rolling(
              window=7,
              min_periods=1,
          ).count()
      )
)
~~~

### 15.1. Giới hạn của ví dụ

- Ví dụ giả định dữ liệu đã sắp xếp theo event time và availability time phù hợp.
- Nếu sự kiện đến muộn, phải sắp xếp hoặc truy vấn theo availability time mà hệ thống biết được.
- Nếu nhiều sự kiện cùng timestamp, cần định nghĩa thứ tự hoặc cutoff để tránh dùng sự kiện chưa khả dụng.
- Với rolling theo thời gian thực, window theo số dòng khác window theo số ngày; cần chọn đúng nghiệp vụ.
- Khi tạo feature cho nhiều forecast origins, mỗi origin phải chỉ nhìn phần lịch sử trước origin đó.

## 16. Python: resampling chỉ trong training fold

Nếu dùng SMOTE cho dữ liệu mất cân bằng, không resample trước khi chia train/test. Sampler phải được thực thi trong mỗi training fold.

~~~python
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline

from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.preprocessing import StandardScaler


resampled_model = ImbPipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("smote", SMOTE(random_state=42)),
    ("classifier", LogisticRegression(max_iter=1000)),
])

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

scores = cross_validate(
    resampled_model,
    X_train_numeric,
    y_train,
    cv=cv,
    scoring=["f1", "roc_auc"],
)

print("Fold F1:", scores["test_f1"])
~~~

Trong pipeline này, SMOTE chỉ chạy khi fit trên training fold. Validation fold giữ phân phối tự nhiên. Với dữ liệu có group/time structure, phải thay StratifiedKFold bằng splitter phù hợp và kiểm tra khả năng áp dụng SMOTE cho loại feature cụ thể.

## 17. Target encoding và cross-fitting

### 17.1. Vì sao target encoding dễ rò rỉ?

Giả sử category là mã cửa hàng. Nếu mã hóa cửa hàng bằng tỷ lệ target trung bình tính trên toàn dataset, target của validation/test đã tham gia feature. Nếu tính trên train nhưng một mẫu train tự đóng góp nhãn của chính nó, category hiếm có thể nhận encoding quá gần target.

### 17.2. Cross-fitting

Với training data:
1. Chia training fold thành các subfold.
2. Với mỗi subfold, tính mapping target encoding trên phần còn lại.
3. Transform subfold đang giữ lại bằng mapping không dùng nhãn của chính nó.
4. Ghép các encoding out-of-fold thành feature training.
5. Fit mapping cuối trên toàn training fold để transform validation/test.

Một số thư viện có TargetEncoder hỗ trợ cross-fitting trong fit_transform. Cần đọc đúng phiên bản và API; không thay fit_transform bằng fit(...).transform(...) nếu cách đó bỏ qua cross-fitting.

### 17.3. Dữ liệu thời gian

Với time series, cross-fitting ngẫu nhiên vẫn có thể dùng nhãn tương lai để mã hóa dữ liệu quá khứ. Cần dùng ordered/temporal target encoding: mỗi mẫu chỉ được mã hóa từ target đã có trước prediction time. Validation/test chỉ dùng mapping tích lũy từ quá khứ.

## 18. Leakage trong quy trình nghiên cứu và triển khai

### 18.1. Data collection và label generation

Nhãn thường được tạo sau một khoảng thời gian. Cần định nghĩa rõ:
- Khi nào một mẫu đủ điều kiện có nhãn?
- Nhãn có được cập nhật sau khi điều tra không?
- Có dùng kết quả xử lý khiếu nại sau đó không?
- Có mẫu nào chưa đủ thời gian quan sát label horizon không?

Ví dụ churn 30 ngày cần chờ đủ 30 ngày sau prediction time để xác định nhãn. Các mẫu gần cuối dataset chưa đủ horizon không nên gán nhãn negative chỉ vì chưa thấy churn.

### 18.2. Censoring và delayed labels

Một mẫu chưa có outcome không đồng nghĩa outcome âm tính. Nếu dữ liệu bị censor hoặc nhãn đến trễ, cần xử lý bằng quy tắc thời gian hoặc phương pháp thống kê phù hợp. Gán nhãn âm tính cho mẫu chưa đủ thời gian quan sát có thể làm sai target và gây leakage nếu biết thông tin tương lai.

### 18.3. Training-serving skew

Training-serving skew không nhất thiết là leakage nhưng thường đi cùng vấn đề thời điểm dữ liệu:
- Training dùng bảng đã hoàn chỉnh sau nhiều ngày.
- Serving dùng snapshot thời gian thực chưa đầy đủ.
- Offline feature có cách aggregate khác online feature.
- Missing value được xử lý khác nhau.

Nên dùng cùng feature definitions và kiểm thử parity giữa offline/online pipelines.

### 18.4. Feedback loops

Sau khi mô hình triển khai, quyết định của mô hình có thể ảnh hưởng dữ liệu được quan sát:
- Chỉ kiểm tra giao dịch bị model gắn cờ.
- Chỉ liên hệ khách hàng mà model dự đoán rời bỏ.
- Chỉ thu thập nhãn cho nhóm model chọn.

Đây là selection/feedback bias. Dữ liệu được gán nhãn trong production không còn là mẫu ngẫu nhiên của population. Cần random audit hoặc exploration có kiểm soát để đo hiệu năng trên các nhóm ít được chọn.

## 19. Checklist audit data leakage

Trước khi chấp nhận kết quả đánh giá, hãy kiểm tra:

- [ ] Đã định nghĩa prediction time, event time và availability time.
- [ ] Mỗi feature tồn tại tại thời điểm dự đoán.
- [ ] Không có target hoặc proxy hậu nghiệm trong feature.
- [ ] Join sử dụng snapshot/as-of đúng cutoff.
- [ ] Duplicate và near-duplicate đã được kiểm tra trước khi split.
- [ ] Group liên quan không bị chia giữa train và test nếu mục tiêu là group mới.
- [ ] Dữ liệu thời gian được chia theo tương lai và có gap/purge khi cần.
- [ ] Scaler, imputer, encoder, PCA và feature selector fit trong training fold.
- [ ] Resampling chỉ diễn ra trong training fold.
- [ ] Target encoding dùng cross-fitting hoặc ordered encoding phù hợp.
- [ ] Hyperparameter, threshold và checkpoint được chọn bằng validation.
- [ ] Test chưa được dùng lặp lại để định hướng phát triển.
- [ ] Metric được báo theo nhóm và thời gian quan trọng.
- [ ] Offline feature được đối chiếu với khả năng có sẵn trong production.
- [ ] Có baseline, ablation hoặc stress test để điều tra score bất thường.

## 20. Quy trình thực hành chống leakage

1. **Xác định đơn vị dự đoán:** một giao dịch, khách hàng, bệnh nhân, tài liệu hay cửa sổ thời gian?
2. **Xác định prediction time:** mô hình phải dự đoán ở thời điểm nào?
3. **Định nghĩa label horizon:** outcome được xác định trong khoảng tương lai nào?
4. **Lập feature lineage:** nguồn, event time, availability time và transformation của từng feature.
5. **Kiểm tra target/proxy:** loại feature được tạo sau outcome hoặc chứa nhãn.
6. **Xác định split strategy:** i.i.d., group, temporal, spatial hoặc kết hợp.
7. **Deduplicate và group related samples:** thực hiện trước khi tạo split.
8. **Chia train/validation/test:** giữ test độc lập và đại diện cho câu hỏi triển khai.
9. **Đặt preprocessing trong pipeline:** fit riêng trên training fold.
10. **Đặt resampling và feature selection trong fold:** không chạy trước cross-validation.
11. **Tuning trên validation:** không chọn threshold/checkpoint bằng test.
12. **Audit suspicious performance:** kiểm tra feature importance, ablation và baseline.
13. **Stress test:** group mới, thời gian mới, nguồn mới và dữ liệu ít được đại diện.
14. **Đánh giá cuối:** chỉ chạy test sau khi protocol và model đã cố định.
15. **Kiểm tra serving parity:** feature production phải có cùng ngữ nghĩa và thời điểm.
16. **Giám sát sau triển khai:** drift, delayed labels, feedback loops và random audit.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đưa target hoặc bản sao target vào feature | Điểm số gần hoàn hảo giả tạo | Audit feature lineage và thời điểm |
| Dùng trường được tạo sau outcome | Không thể có feature đó lúc dự đoán | Dùng as-of snapshot |
| Random split dữ liệu có group | Cùng đối tượng xuất hiện hai tập | Group split theo đơn vị triển khai |
| Random split time series | Tương lai ảnh hưởng huấn luyện quá khứ | Temporal split/backtesting |
| Duplicate đi qua hai split | Test không độc lập | Deduplicate hoặc group trước split |
| Fit scaler/imputer trên toàn dữ liệu | Thống kê test ảnh hưởng train | Pipeline trong từng fold |
| Chọn feature trước CV | Nhãn validation ảnh hưởng feature selection | Feature selector trong pipeline |
| SMOTE trước split | Mẫu tổng hợp liên quan test | Resample chỉ trong training fold |
| Target encoding trên toàn dataset | Nhãn validation/test đi vào encoding | OOF/ordered target encoding |
| Tuning trên test | Test trở thành validation | Giữ test ngoài quy trình tuning |
| Tạo aggregate từ toàn bộ lịch sử | Tương lai lọt vào feature quá khứ | As-of aggregation |
| Rolling mean không shift | Target hiện tại nằm trong feature | Shift trước rolling |
| Chọn latest record không theo cutoff | Bản ghi tương lai được join | Snapshot/as-of join |
| Đánh giá node mới bằng graph transductive không đúng mục tiêu | Kết quả không phản ánh node mới | Xác định inductive/transductive |
| Chỉ xem feature importance để kết luận leakage | Tương quan bị nhầm với rò rỉ | Kiểm tra nguồn, thời điểm và ablation |
| Không giữ random audit sau triển khai | Feedback bias không được phát hiện | Lấy mẫu kiểm tra độc lập có kiểm soát |

## 22. Bài tập tự luyện

### Bài 1 — Target leakage

Một mô hình dự đoán khoản vay có vỡ nợ trong 90 ngày sau khi giải ngân. Các feature gồm:
- Thu nhập tại thời điểm nộp đơn.
- Tỷ lệ nợ/thu nhập tại thời điểm nộp đơn.
- Số cuộc gọi thu hồi nợ trong 30 ngày sau giải ngân.
- Trạng thái khoản vay hiện tại.
- Lịch sử thanh toán trước ngày nộp đơn.

1. Feature nào có nguy cơ leakage?
2. Feature nào có thể hợp lệ?
3. Cần biết thêm thông tin gì trước khi kết luận?
4. Vì sao trạng thái khoản vay hiện tại có thể là proxy của target?

### Bài 2 — Group leakage

Có 5.000 ảnh X-quang từ 800 bệnh nhân. Nhóm nghiên cứu chia ngẫu nhiên ảnh thành train/test rồi báo AUC cao.

1. Vì sao metric có thể lạc quan?
2. Nếu mục tiêu là dự đoán trên bệnh nhân mới, nên split thế nào?
3. Augmentation nên thực hiện trước hay sau split?
4. Nếu mục tiêu là ảnh mới của bệnh nhân đã biết, câu hỏi đánh giá thay đổi ra sao?

### Bài 3 — Preprocessing leakage

Nhóm nghiên cứu fit StandardScaler, PCA và feature selector trên toàn bộ dataset, sau đó chạy 5-fold cross-validation.

1. Có những nguồn leakage nào?
2. Thành phần nào cần fit lại trong từng fold?
3. Pipeline giải quyết vấn đề gì?
4. Nếu PCA được fit trên unlabeled pool trong một thiết lập transductive, cần khai báo giả định nào?

### Bài 4 — Time leakage

Một mô hình dự báo doanh thu ngày t. Feature rolling mean 7 ngày được tạo bằng rolling(7).mean() trên cột doanh thu rồi dùng để dự đoán cùng ngày.

1. Target có thể xuất hiện trong feature ở đâu?
2. Sửa feature như thế nào?
3. Nếu doanh thu ngày trước được đồng bộ chậm một ngày, cutoff phải dựa trên timestamp nào?
4. Vì sao temporal split vẫn có thể cần gap?

### Bài 5 — Tuning leakage

Nhóm thử 50 mô hình, xem test F1 mỗi lần và chọn mô hình có test F1 cao nhất.

1. Vì sao test score bị lạc quan?
2. Nên dùng validation hoặc nested CV ra sao?
3. Nếu đã dùng test nhiều vòng, có thể khôi phục tính độc lập bằng cách nào?
4. Khi nào cần một test set mới?

### Bài 6 — SMOTE và target encoding

Một pipeline:
1. Target encode category bằng mean target trên toàn dataset.
2. SMOTE toàn dataset.
3. Chia train/test.
4. Huấn luyện logistic regression.

1. Chỉ ra ít nhất hai nguồn leakage.
2. Sắp xếp lại quy trình đúng.
3. Vì sao target encoding cần OOF/cross-fitting ngay cả khi chỉ fit trên train?
4. Vì sao validation/test không nên bị SMOTE?

### Bài 7 — Feature audit

Một feature có importance rất cao và loại bỏ nó khiến AUC giảm từ 0,97 xuống 0,71. Feature được lấy từ bảng event_status.

1. Có thể kết luận feature là leakage ngay không?
2. Cần kiểm tra những metadata nào?
3. Thiết kế một ablation/stress test phù hợp.
4. Nếu feature chỉ được cập nhật sau khi outcome xảy ra, cần xử lý thế nào?

---

## 23. Đáp án tự đối chiếu

**Bài 1.**

- Có nguy cơ leakage: số cuộc gọi thu hồi nợ sau giải ngân và trạng thái khoản vay hiện tại nếu được ghi nhận sau prediction time hoặc sau khi default xảy ra.
- Có thể hợp lệ: thu nhập, tỷ lệ nợ/thu nhập tại thời điểm nộp đơn và lịch sử thanh toán trước ngày nộp đơn.
- Cần biết prediction time cụ thể, thời điểm ghi nhận/availability của từng feature và định nghĩa default trong 90 ngày.
- Trạng thái hiện tại có thể mã hóa trực tiếp việc khoản vay đã quá hạn, đã tất toán hoặc đã default.

**Bài 2.**

- Ảnh cùng bệnh nhân có thể chia sang train/test; mô hình học đặc điểm bệnh nhân hoặc thiết bị chụp.
- Dùng group split theo patient ID để bệnh nhân chỉ nằm trong một split.
- Split trước, augmentation chỉ thực hiện trên training set/fold.
- Nếu mục tiêu là ảnh mới của bệnh nhân đã biết, cần mô phỏng thời gian: dùng ảnh trước để train, ảnh sau để test và không dùng thông tin hậu nghiệm.

**Bài 3.**

- Scaler, PCA và feature selector đều đã nhìn dữ liệu/nhãn của validation fold trước khi chia.
- Cả ba phải fit trong mỗi training fold.
- Pipeline đảm bảo fit/transform được thực hiện đúng bên trong cross-validation, giảm nguy cơ quên fit lại preprocessing.
- Với transductive setting, phải nói rõ production được phép nhìn feature không nhãn của toàn pool trước dự đoán; không được dùng nhãn test hoặc outcome tương lai.

**Bài 4.**

- Rolling không shift có thể chứa chính doanh thu ngày t trong giá trị feature dùng dự đoán doanh thu ngày t.
- Dùng shift(1).rolling(7).mean() theo từng chuỗi phù hợp.
- Nếu dữ liệu chỉ khả dụng sau một ngày, cutoff phải dựa trên availability time, không chỉ event time.
- Gap giúp loại overlap giữa feature window/label horizon của train và vùng đánh giá.

**Bài 5.**

- Chọn mô hình dựa trên test khiến test tham gia tuning; điểm cao nhất bị ảnh hưởng bởi multiple comparisons và thích nghi với nhiễu test.
- Dùng validation hoặc inner CV để chọn cấu hình, outer CV hoặc test ngoài cùng để đánh giá quy trình.
- Nếu đã dùng test nhiều vòng, cần một tập đánh giá mới chưa được xem hoặc một nested evaluation độc lập.
- Cần test mới khi kết quả test cũ đã định hướng feature, hyperparameter, threshold hoặc quyết định mô hình nhiều lần.

**Bài 6.**

- Target encoding toàn dataset dùng nhãn validation/test; SMOTE trước split tạo mẫu tổng hợp liên quan giữa train/test.
- Chia tập trước; trong mỗi training fold, tạo OOF target encoding, fit mapping trên phần train rồi transform validation; resample chỉ training fold; fit classifier; đánh giá validation nguyên phân phối.
- OOF encoding ngăn mẫu train tự dùng target của chính nó trong thống kê category, đặc biệt quan trọng với category hiếm.
- Validation/test cần giữ phân phối thật để metric phản ánh population triển khai.

**Bài 7.**

- Chưa thể kết luận chỉ từ importance; feature quan trọng có thể hợp lệ.
- Kiểm tra định nghĩa event_status, source table, event time, record time, availability time, cập nhật trạng thái và logic join.
- So sánh mô hình có/không feature trên temporal/group split; kiểm tra hiệu năng theo thời điểm và truy vết các dòng cụ thể.
- Nếu feature chỉ có sau outcome, loại khỏi feature set hoặc tái tạo một snapshot đúng tại prediction time.

## 24. Ghi nhớ

- **Data leakage** xảy ra khi thông tin không hợp lệ tại thời điểm dự đoán ảnh hưởng đến huấn luyện, tuning hoặc đánh giá.
- **Direct leakage** thường liên quan target hoặc thông tin hậu nghiệm; **indirect leakage** có thể đến từ split, preprocessing, feature selection, duplicate, aggregate và tuning.
- Luôn xác định prediction time, event time, record time và availability time.
- Chọn split theo đơn vị tổng quát hóa: mẫu i.i.d., group, thời gian, không gian hoặc kết hợp.
- Fit scaler, imputer, encoder, PCA và feature selector bên trong training fold.
- Resampling chỉ chạy trên training fold; target encoding cần cross-fitting hoặc ordered encoding.
- Aggregate và rolling features chỉ được dùng dữ liệu có sẵn trước cutoff.
- Test không được dùng lặp lại để chọn feature, hyperparameter, threshold hoặc checkpoint.
- Dùng feature audit, ablation, baseline, duplicate checks và stress test để điều tra score bất thường.
- Kiểm tra training-serving parity và feedback loops sau triển khai.

Một kết quả đánh giá đáng tin cậy phải mô phỏng đúng thông tin mà hệ thống có thể biết khi ra quyết định. Trước khi tin vào một điểm số cao, hãy truy vết **nguồn dữ liệu, thời điểm khả dụng, cách chia tập và mọi phép biến đổi đã học từ dữ liệu**.
