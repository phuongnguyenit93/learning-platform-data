# Kiểm tra nhãn, dữ liệu đầu vào và quy trình đánh giá trước khi đổi mô hình

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Khi kết quả mô hình không đạt kỳ vọng, phản xạ đầu tiên thường là thử một thuật toán khác hoặc tăng độ phức tạp. Nhưng mô hình mới không thể sửa nhãn sai, dữ liệu đầu vào thiếu, feature không có sẵn tại thời điểm dự đoán hay một quy trình đánh giá bị rò rỉ.

Phân tích sai số có giá trị khi ta xác định được dự đoán nào sai, sai trong điều kiện nào và nguyên nhân có thể nằm ở nhãn, dữ liệu, cách đánh giá hay giới hạn của mô hình. Bài học này xây dựng một quy trình kiểm tra theo thứ tự: xác minh định nghĩa và chất lượng nhãn; kiểm tra schema, giá trị, độ mới và tính sẵn có của input; rà soát split, preprocessing, metric và threshold; cuối cùng mới quyết định can thiệp vào dữ liệu, quy trình hay mô hình.

Sau bài học, bạn có thể:

1. Phân biệt lỗi nhãn, lỗi input, lỗi pipeline đánh giá và lỗi mô hình.
2. Kiểm tra tính nhất quán, độ tin cậy và thời điểm tạo nhãn.
3. Phát hiện giá trị thiếu, sai đơn vị, ngoại lệ, duplicate và train-serving skew.
4. Xác minh feature có thực sự sẵn có tại thời điểm dự đoán.
5. Rà soát leakage, cách chia dữ liệu, preprocessing, metric và threshold.
6. Phân tích false positive, false negative hoặc residual theo từng nhóm.
7. Ưu tiên nguyên nhân cần xử lý dựa trên mức ảnh hưởng và chi phí.
8. Đưa ra quyết định có bằng chứng trước khi thay mô hình.

## 1. Vì sao chưa nên đổi mô hình ngay?

### 1.1. Một metric thấp có nhiều nguyên nhân

Giả sử mô hình phân loại có F1 thấp hơn mục tiêu. Có thể do:

- Nhãn positive bị gán thiếu nhất quán.
- Dữ liệu train có đơn vị khác dữ liệu production.
- Một feature quan trọng chỉ được cập nhật sau khi sự kiện đã xảy ra.
- Các mẫu cùng khách hàng xuất hiện ở cả train và test.
- Threshold mặc định không phù hợp với chi phí false positive/false negative.
- Metric được tính sai lớp positive hoặc sai cách averaging.
- Phân phối production đã thay đổi so với dữ liệu huấn luyện.
- Mô hình thực sự không biểu diễn được quan hệ cần học.

Các nguyên nhân này có thể tạo ra triệu chứng giống nhau. Nếu thay mô hình trước khi kiểm tra, ta có thể tăng chi phí và độ phức tạp nhưng vẫn giữ nguyên nguyên nhân gốc.

### 1.2. Ba lớp cần xác minh

Trước khi kết luận mô hình yếu, hãy xác minh ba lớp:

1. **Sự thật cần dự đoán:** nhãn có đúng định nghĩa, đáng tin và gắn với đúng mẫu không?
2. **Thông tin mô hình được phép dùng:** input có hợp lệ, đúng thời điểm và tương thích giữa train với inference không?
3. **Cách đo hiệu năng:** split, pipeline, metric và threshold có mô phỏng đúng tình huống sử dụng không?

Chỉ khi ba lớp này đáng tin, sai số còn lại mới là bằng chứng hữu ích về giới hạn mô hình.

### 1.3. Phân biệt triệu chứng và nguyên nhân

Ví dụ, recall thấp là triệu chứng. Nguyên nhân có thể là:

- Nhãn positive thiếu hoặc bị gán nhầm.
- Mẫu positive ít trong train.
- Feature của positive bị thiếu nhiều hơn.
- Threshold quá cao.
- Validation không đại diện cho nhóm positive production.
- Mô hình không phân biệt được lớp trong vùng dữ liệu hiện có.

Một hành động tốt cần liên kết rõ nguyên nhân với bằng chứng và phép kiểm tra có thể bác bỏ giả thuyết đó.

## 2. Chuẩn bị một bộ dữ liệu phục vụ phân tích sai số

### 2.1. Giữ dự đoán ở cấp từng mẫu

Một bảng phân tích nên có ít nhất:

| Trường | Mục đích |
|---|---|
| sample_id | Định danh mẫu ổn định |
| y_true | Nhãn hoặc giá trị thật |
| y_pred | Dự đoán cuối cùng |
| score/probability | Điểm hoặc xác suất trước threshold |
| split/fold | Mẫu đến từ tập hoặc fold nào |
| timestamp | Thời điểm quan sát hoặc dự đoán |
| segment | Nhóm nghiệp vụ cần phân tích |
| model_version | Phiên bản mô hình tạo dự đoán |

Có thể bổ sung feature quan trọng, nguồn dữ liệu, trạng thái xử lý, threshold, confidence hoặc reason code. Chỉ đưa các trường cần thiết và tuân thủ chính sách bảo vệ dữ liệu.

### 2.2. Giữ nguyên dự đoán trước và sau hậu xử lý

Nếu hệ thống có calibration, threshold, rule engine hoặc business override, hãy lưu:

- Raw model score.
- Probability sau calibration nếu có.
- Threshold áp dụng.
- Nhãn trước và sau rule engine.
- Quyết định cuối cùng được gửi cho người dùng hoặc hệ thống downstream.

Nếu chỉ lưu nhãn cuối, ta khó xác định lỗi phát sinh từ model hay từ logic hậu xử lý.

### 2.3. Không ghi đè nhãn gốc

Khi rà soát nhãn, lưu riêng:

- Nhãn ban đầu.
- Nhãn sau adjudication (nếu được phép sửa).
- Người hoặc quy trình xác nhận.
- Lý do thay đổi.
- Thời điểm và phiên bản quy tắc gán nhãn.

Giữ lịch sử thay đổi giúp kiểm tra kết quả trước và sau khi sửa nhãn. Không tự sửa nhãn chỉ vì mô hình dự đoán khác.

## 3. Kiểm tra định nghĩa và chất lượng nhãn

### 3.1. Định nghĩa target có rõ ràng không?

Một nhãn đáng tin cần có quy tắc xác định:

- Đơn vị quan sát là gì: giao dịch, khách hàng, phiên truy cập hay ngày?
- Sự kiện nào được xem là positive?
- Khoảng thời gian nào được dùng để xác định outcome?
- Nhãn được ghi nhận ngay hay sau một độ trễ?
- Trường hợp chưa đủ thông tin được gán unknown, pending hay negative?
- Quy tắc có thay đổi giữa các giai đoạn không?

Ví dụ, “khách hàng rời bỏ” có thể được định nghĩa là không phát sinh giao dịch trong 30, 60 hay 90 ngày. Nếu các nhóm dùng định nghĩa khác nhau, mô hình sẽ học một target không nhất quán.

### 3.2. Phân biệt negative với unknown

Không có bằng chứng positive không đồng nghĩa với bằng chứng negative. Trong nhiều quy trình:

- Negative: đã kiểm tra đủ và xác nhận không có sự kiện.
- Unknown: chưa có kết quả hoặc không đủ dữ liệu để kết luận.
- Pending: nhãn chưa trưởng thành vì outcome cần thời gian mới quan sát được.

Gộp unknown hoặc pending vào negative có thể tạo label noise có hệ thống, đặc biệt với sự kiện hiếm hoặc nhãn trễ.

### 3.3. Kiểm tra nguồn và thời điểm tạo nhãn

Hãy hỏi:

- Nhãn đến từ hệ thống nguồn nào?
- Có được xác nhận bởi người dùng, chuyên gia hay rule tự động?
- Có thay đổi định nghĩa theo thời gian không?
- Nhãn có bị cập nhật sau khi mẫu đã được đưa vào tập train/test không?
- Tại thời điểm đánh giá, nhãn đã đủ trưởng thành chưa?

Với target có cửa sổ tương lai, cần chờ đủ horizon để xác nhận nhãn. Ví dụ dự đoán churn trong 60 ngày thì các mẫu mới chỉ theo dõi 20 ngày chưa thể coi là negative.

### 3.4. Đánh giá nhất quán giữa người gán nhãn

Nếu nhiều người gán nhãn, chọn một tập con để gán độc lập bởi nhiều người rồi so sánh:

- Tỷ lệ đồng thuận thô.
- Confusion matrix giữa các annotator.
- Cohen's kappa cho hai người gán nhãn trong trường hợp phù hợp.
- Fleiss' kappa hoặc Krippendorff's alpha cho thiết kế nhiều người/nhiều kiểu nhãn phù hợp.

Các hệ số hiệu chỉnh đồng thuận phụ thuộc giả định và phân bố lớp. Kappa thấp là tín hiệu cần xem lại guideline, trường hợp mơ hồ và quy trình huấn luyện annotator; nó không tự xác định ai đúng.

### 3.5. Adjudication và hướng dẫn gán nhãn

Khi phát hiện bất đồng:

1. Lấy mẫu đại diện từ các nhóm và loại lỗi.
2. Ẩn dự đoán mô hình nếu có thể để giảm thiên kiến xác nhận.
3. Đối chiếu guideline và bằng chứng nguồn.
4. Chuyển trường hợp mơ hồ cho người có thẩm quyền adjudicate.
5. Ghi lý do và cập nhật guideline nếu quy tắc còn thiếu.
6. Gán nhãn lại một mẫu kiểm tra để xác nhận quy tắc mới nhất quán.

Không dùng prediction của mô hình làm ground truth chỉ vì nó có confidence cao.

### 3.6. Duplicate và nhãn xung đột

Kiểm tra:

- Cùng sample_id có nhiều nhãn khác nhau không?
- Cùng sự kiện có bị nhập nhiều lần không?
- Các bản ghi gần trùng có nằm ở các split khác nhau không?
- Nhãn có được join nhầm sang một entity khác không?
- Một mẫu có nhiều phiên bản do cập nhật nguồn không?

Duplicate có thể làm metric lạc quan nếu bản sao gần như giống nhau xuất hiện ở cả train và test. Tuy nhiên, không xóa duplicate máy móc: một khách hàng có nhiều giao dịch thực sự khác nhau không phải duplicate chỉ vì các feature gần giống.

## 4. Kiểm tra dữ liệu đầu vào và schema

### 4.1. Schema contract

Định nghĩa rõ hợp đồng dữ liệu đầu vào:

- Tên cột và kiểu dữ liệu.
- Đơn vị đo.
- Miền giá trị hợp lệ.
- Quy tắc missing.
- Danh mục hợp lệ và cách xử lý category mới.
- Múi giờ và định dạng timestamp.
- Khóa định danh và tính duy nhất.
- Tần suất cập nhật và độ trễ tối đa.

Schema contract nên được kiểm tra ở cả bước tạo dữ liệu huấn luyện và lúc inference. Một cột đổi từ phần trăm sang tỷ lệ 0–1 có thể khiến mô hình suy giảm mạnh dù tên cột không đổi.

### 4.2. Kiểu dữ liệu và đơn vị

Các lỗi thường gặp:

- Số được đọc thành chuỗi do dấu phân cách thập phân.
- Ngày tháng bị hiểu nhầm giữa DD/MM và MM/DD.
- Tiền tệ trộn nhiều loại hoặc khác đơn vị.
- Nhiệt độ trộn Celsius và Fahrenheit.
- Tỷ lệ phần trăm trộn 0–100 với 0–1.
- Mã định danh bị ép sang số và được hiểu nhầm là đại lượng liên tục.

Kiểm tra kiểu dữ liệu không đủ; phải xác minh cả đơn vị và ý nghĩa của giá trị.

### 4.3. Missing values

Đo:

- Tỷ lệ missing theo cột.
- Tỷ lệ mẫu có ít nhất một giá trị missing.
- Missing theo thời gian, nguồn và nhóm.
- Missing ở train so với validation/test/production.
- Missing có liên quan đến target hoặc quy trình thu thập không.

Missing có thể là tín hiệu nghiệp vụ, ví dụ một trường chỉ được điền khi nhân viên cần can thiệp. Nhưng nó cũng có thể là lỗi kết nối. Không tự động thay missing bằng 0 vì 0 có thể là giá trị hợp lệ và mang ý nghĩa khác.

### 4.4. Outlier và giá trị bất khả thi

Phân biệt:

- Giá trị bất khả thi do lỗi nhập hoặc đơn vị.
- Giá trị hiếm nhưng hợp lệ.
- Sự kiện cực đoan quan trọng đối với nghiệp vụ.
- Giá trị bị cắt ngưỡng hoặc giới hạn bởi hệ thống nguồn.

Kiểm tra min/max, quantile, histogram và mẫu thực tế. Không xóa outlier chỉ vì nó làm metric xấu; trước hết xác định đó là lỗi dữ liệu hay trường hợp thật cần mô hình xử lý.

### 4.5. Duplicate, khóa và join

Kiểm tra:

- Khóa có duy nhất ở cấp mong đợi không?
- Join có làm nhân số dòng không?
- Bản ghi thiếu khóa có bị loại không?
- Join có dùng bảng dimension ở phiên bản tương lai không?
- Các cột sau join có khớp đúng entity và timestamp không?

Một join sai có thể tạo feature trông hợp lệ nhưng gắn thông tin của khách hàng hoặc sự kiện khác vào mẫu.

## 5. Kiểm tra feature có sẵn tại thời điểm dự đoán

### 5.1. Point-in-time correctness

Một feature hợp lệ phải tồn tại tại thời điểm hệ thống đưa ra dự đoán. Với mỗi feature, ghi:

- Event time: sự kiện xảy ra lúc nào?
- Availability time: dữ liệu được hệ thống biết lúc nào?
- Processing time: dữ liệu được xử lý xong lúc nào?
- Source/version: dữ liệu đến từ nguồn và phiên bản nào?

Không chỉ hỏi sự kiện xảy ra trước dự đoán hay sau dự đoán. Dữ liệu có thể được ghi nhận muộn; một giao dịch xảy ra lúc 10:00 nhưng chỉ đồng bộ lúc 11:00 không thể được dùng cho dự đoán phát hành lúc 10:30.

### 5.2. Target leakage

Target leakage xảy ra khi feature chứa trực tiếp hoặc gián tiếp thông tin chỉ có sau khi outcome đã xảy ra hoặc được xác nhận.

Ví dụ:

- Dùng ngày đóng hồ sơ để dự đoán hồ sơ có được phê duyệt hay không, trong khi ngày đóng được ghi sau quyết định.
- Dùng số tiền hoàn trả cuối cùng để dự đoán giao dịch có bị hoàn trả.
- Dùng trạng thái xử lý khi sự kiện đã được điều tra xong để dự đoán cảnh báo ban đầu.
- Dùng rolling statistic có chứa target hiện tại hoặc tương lai.

Một feature có tương quan rất cao với target chưa chắc là leakage, nhưng cần kiểm tra nguồn gốc và thời điểm tạo.

### 5.3. Train-serving skew

Train-serving skew là khác biệt giữa cách tạo feature lúc huấn luyện và lúc phục vụ:

- Khác công thức biến đổi.
- Khác timezone hoặc cửa sổ thời gian.
- Khác quy tắc missing.
- Khác mapping category.
- Khác phiên bản bảng lookup.
- Khác thời điểm cập nhật dữ liệu.

Hãy tạo một tập input mẫu có thể chạy qua cả offline feature pipeline và serving pipeline, rồi so sánh từng feature sau biến đổi. Sai khác phải nằm trong tolerance được định nghĩa, không chỉ nhìn vài dòng bằng mắt.

### 5.4. Feature freshness

Một feature có thể đúng schema nhưng đã cũ:

- Số dư cập nhật mỗi ngày nhưng mô hình kỳ vọng dữ liệu gần thời gian thực.
- Hồ sơ khách hàng chưa nhận thay đổi mới nhất.
- Bảng giá chưa đồng bộ.
- Cửa sổ rolling bị thiếu những sự kiện gần đây.

Đo age của feature tại thời điểm dự đoán và tỷ lệ vượt freshness SLA. Nếu lỗi tập trung ở mẫu có feature cũ, vấn đề có thể nằm ở ingestion hoặc lịch cập nhật.

## 6. Rà soát quy trình đánh giá

### 6.1. Đánh giá có mô phỏng mục tiêu triển khai không?

Kiểm tra:

- Mục tiêu là dự đoán mẫu mới, khách hàng mới hay tương lai?
- Train/test có cùng entity không?
- Dữ liệu có phụ thuộc thời gian không?
- Test có đại diện cho nhóm và giai đoạn cần triển khai không?
- Có giữ các mẫu gần trùng hoặc cùng sự kiện ở hai phía không?

Random split có thể phù hợp với mẫu độc lập cùng phân phối. Với dữ liệu theo nhóm, cần group split; với dữ liệu thời gian, cần time-ordered split. Chọn split theo câu hỏi tổng quát hóa, không theo thói quen.

### 6.2. Kiểm tra leakage trong preprocessing

Các bước có tham số học từ dữ liệu phải fit bên trong train của từng fold:

- Imputation.
- Scaling.
- Feature selection.
- PCA hoặc dimensionality reduction.
- Target encoding.
- Resampling.
- Calibration.

Dùng Pipeline hoặc một quy trình fold-aware. Không fit transformer trên toàn bộ dữ liệu rồi mới cross-validation.

### 6.3. Kiểm tra nhãn và split

Rà soát:

- Có sample_id trùng giữa train và test không?
- Có cùng entity ở hai tập trong bài toán cần dự báo entity mới không?
- Có target window chồng lấn trong time-series không?
- Có dùng nhãn chưa trưởng thành không?
- Có sample weight hoặc class weight bị áp dụng sai không?
- Có loại mẫu lỗi chỉ ở test mà không có quy tắc tương ứng trong production không?

### 6.4. Metric và averaging

Đọc lại công thức và cách gọi metric:

- Positive class là lớp nào?
- Precision/recall được tính cho lớp nào?
- Dùng macro, micro hay weighted averaging?
- Có dùng sample weights không?
- Metric càng lớn càng tốt hay càng nhỏ càng tốt?
- Có xử lý zero division nhất quán không?
- Metric có được tính trên đúng đơn vị target không?

Với hồi quy, kiểm tra target có được inverse-transform trước khi tính metric theo đơn vị nghiệp vụ không.

### 6.5. Threshold và hậu xử lý

Nếu mô hình xuất score/probability:

- Threshold được chọn ở đâu?
- Có dùng test để chọn threshold không?
- Có khác threshold giữa các nhóm không?
- Calibration có được fit chỉ trên validation phù hợp không?
- Rule engine có thay đổi quyết định sau mô hình không?

Metric ở threshold 0,5 không đại diện cho mọi chính sách vận hành. Hãy kiểm tra cả score ranking và confusion matrix tại threshold thực tế.

### 6.6. Baseline và kiểm tra tính hợp lý

So sánh với baseline đơn giản và kiểm tra:

- Majority class hoặc stratified baseline cho phân loại.
- Naive/seasonal naive cho chuỗi thời gian.
- Mean/median predictor cho hồi quy.
- Một rule nghiệp vụ hiện có nếu có.

Nếu mô hình phức tạp thua baseline, kiểm tra dữ liệu, target, metric và pipeline trước khi tăng độ phức tạp.

## 7. Phân tích sai số ở cấp từng mẫu

### 7.1. Tạo nhãn loại lỗi

Với phân loại nhị phân:

- True positive: dự đoán positive và nhãn thật positive.
- True negative: dự đoán negative và nhãn thật negative.
- False positive: dự đoán positive nhưng nhãn thật negative.
- False negative: dự đoán negative nhưng nhãn thật positive.

Với hồi quy, dùng residual:

\[
e_i=y_i-\hat y_i.
\]

Residual dương nghĩa là mô hình dự đoán thấp hơn thực tế; residual âm nghĩa là mô hình dự đoán cao hơn thực tế.

### 7.2. Lập danh sách lỗi có thể điều tra

Với mỗi lỗi, giữ:

- Sample ID và thời điểm.
- Nhãn thật, dự đoán và score.
- Loại lỗi hoặc residual.
- Nhóm nghiệp vụ và nguồn dữ liệu.
- Feature có vấn đề hoặc thiếu.
- Model version và threshold.

Chọn cả lỗi có confidence cao lẫn lỗi gần threshold. Lỗi confidence cao nhưng sai có thể gợi ý nhãn sai, leakage trong train hoặc vùng dữ liệu mô hình hiểu nhầm.

### 7.3. Không chỉ xem những lỗi “đáng ngạc nhiên”

Một mẫu khó có thể thu hút sự chú ý nhưng không đại diện cho phần lớn lỗi. Nên lấy:

- Mẫu ngẫu nhiên trong mỗi loại lỗi.
- Mẫu từ nhóm có error rate cao.
- Mẫu theo thời gian hoặc nguồn dữ liệu.
- Mẫu có score sát threshold.
- Mẫu có score rất tự tin nhưng dự đoán sai.

Lưu quy tắc lấy mẫu để người khác có thể hiểu tập lỗi được xem xét.

## 8. Phân tích theo lát cắt (slice analysis)

### 8.1. Vì sao cần phân tích theo nhóm?

Metric tổng có thể che giấu một nhóm bị lỗi nặng. Chia theo lát cắt giúp tìm nơi mô hình hoạt động kém:

- Khu vực hoặc kênh thu thập.
- Nhóm sản phẩm hoặc loại giao dịch.
- Khoảng tuổi tài khoản.
- Thiết bị hoặc phiên bản ứng dụng.
- Khoảng thời gian.
- Mức missing hoặc freshness của feature.
- Dải score hoặc độ khó của mẫu.

Chỉ dùng các thuộc tính có mục đích hợp lệ, đủ chất lượng và phù hợp chính sách; không tự suy diễn thuộc tính nhạy cảm.

### 8.2. Tính metric theo nhóm

Với mỗi slice, báo:

- Support: số mẫu.
- Số positive/negative thật.
- Confusion matrix hoặc số lỗi.
- Metric chính.
- Khoảng bất định nếu phù hợp.

Không so sánh tỷ lệ lỗi của nhóm 8 mẫu với nhóm 8.000 mẫu mà bỏ qua độ bất định.

### 8.3. Tránh phát hiện giả do thử quá nhiều slice

Nếu chia hàng trăm lát cắt và chỉ báo nhóm xấu nhất, có thể tìm thấy chênh lệch tình cờ. Hãy:

1. Định nghĩa trước một số slice quan trọng theo nghiệp vụ.
2. Ghi số slice đã kiểm tra.
3. Xem support và khoảng tin cậy.
4. Xác nhận phát hiện trên giai đoạn hoặc dữ liệu độc lập.
5. Không kết luận nhân quả chỉ từ tương quan của slice với lỗi.

### 8.4. So sánh lỗi giữa các phiên bản

Khi thay đổi model hoặc pipeline, chạy hai phiên bản trên cùng tập mẫu và cùng quy tắc đánh giá. So sánh:

- Mẫu cũ vẫn sai.
- Mẫu cũ được sửa đúng.
- Mẫu đúng cũ trở thành sai.
- Nhóm được cải thiện hoặc suy giảm.

Chỉ so sánh hai metric tổng có thể bỏ qua việc mô hình mới sửa một loại lỗi nhưng tạo ra loại lỗi khác.

## 9. Kiểm tra riêng cho bài toán phân loại và hồi quy

### 9.1. Phân loại

Rà soát:

- Confusion matrix và nhãn positive.
- Precision, recall, specificity, F1 và balanced accuracy.
- ROC-AUC hoặc PR-AUC khi cần đánh giá score trên nhiều threshold.
- Calibration nếu xác suất được dùng trong quyết định.
- Threshold và chi phí FP/FN.

Nếu accuracy cao nhưng recall positive thấp, hãy kiểm tra mất cân bằng lớp, nhãn positive bị thiếu, threshold và phân bố feature của positive.

### 9.2. Hồi quy

Rà soát:

- MAE, RMSE và metric theo đơn vị gốc.
- Residual theo giá trị dự đoán và giá trị thật.
- Residual theo thời gian, nhóm và nguồn dữ liệu.
- Heteroscedasticity: độ phân tán lỗi có tăng theo mức target không?
- Bias có hệ thống: mô hình luôn dự đoán thấp ở vùng target lớn không?
- Outlier: lỗi lớn do dữ liệu sai hay trường hợp hiếm nhưng hợp lệ?

Residual không nên chỉ được xem bằng một histogram. Vẽ residual theo fitted value, thời gian và feature quan trọng để phát hiện cấu trúc còn sót.

### 9.3. Phân tích theo horizon cho time-series

Nếu dự báo nhiều bước, báo lỗi riêng theo horizon. Sai số tăng theo bước có thể là tính chất tự nhiên của dự báo, nhưng mức tăng bất thường có thể chỉ ra:

- Dự báo recursive tích lũy sai số.
- Feature tương lai không có sẵn.
- Mùa vụ hoặc drift chưa được mô hình hóa.
- Quy trình đánh giá đã dùng giá trị thật trong horizon.

Phải phân biệt rolling one-step với fixed-origin multi-step khi so sánh.

## 10. Ví dụ Python: lập bảng lỗi và tìm nhóm có vấn đề

### 10.1. Tạo bảng dự đoán

Giả sử đã có nhãn và dự đoán trên một tập đánh giá độc lập. Ta ghép chúng với metadata đã được phép dùng trong phân tích:

```python
import numpy as np
import pandas as pd

audit = pd.DataFrame({
    "sample_id": sample_ids,
    "y_true": y_true,
    "y_pred": y_pred,
    "p_positive": p_positive,
    "channel": channel,
    "source_version": source_version,
    "timestamp": timestamps,
    "missing_count": missing_count,
})

audit["is_correct"] = audit["y_true"] == audit["y_pred"]
audit["error_type"] = np.select(
    [
        (audit["y_true"] == 1) & (audit["y_pred"] == 1),
        (audit["y_true"] == 0) & (audit["y_pred"] == 0),
        (audit["y_true"] == 0) & (audit["y_pred"] == 1),
        (audit["y_true"] == 1) & (audit["y_pred"] == 0),
    ],
    ["TP", "TN", "FP", "FN"],
    default="UNKNOWN",
)
```

Các biến như sample_ids, y_true và channel phải đến từ cùng một thứ tự mẫu. Trước khi ghép, kiểm tra khóa duy nhất và số dòng; không ghép theo vị trí nếu các bảng có thể đã được sắp xếp khác nhau.

### 10.2. Tổng hợp confusion matrix và metric

```python
from sklearn.metrics import (
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
    balanced_accuracy_score,
)

cm = confusion_matrix(
    audit["y_true"],
    audit["y_pred"],
    labels=[0, 1],
)
tn, fp, fn, tp = cm.ravel()

summary = {
    "TN": int(tn),
    "FP": int(fp),
    "FN": int(fn),
    "TP": int(tp),
    "precision": precision_score(
        audit["y_true"], audit["y_pred"],
        zero_division=0,
    ),
    "recall": recall_score(
        audit["y_true"], audit["y_pred"],
        zero_division=0,
    ),
    "f1": f1_score(
        audit["y_true"], audit["y_pred"],
        zero_division=0,
    ),
    "balanced_accuracy": balanced_accuracy_score(
        audit["y_true"], audit["y_pred"],
    ),
}
print(summary)
```

Labels=[0,1] cố định thứ tự ma trận thành [[TN, FP], [FN, TP]]. Nếu lớp positive khác 1, cần đổi quy tắc mã hóa hoặc truyền tham số phù hợp.

### 10.3. So sánh error rate theo channel

```python
slice_report = (
    audit.groupby("channel", dropna=False)
    .agg(
        support=("sample_id", "size"),
        errors=("is_correct", lambda values: (~values).sum()),
        positive_rate=("y_true", "mean"),
        mean_score=("p_positive", "mean"),
        missing_mean=("missing_count", "mean"),
    )
)

slice_report["error_rate"] = (
    slice_report["errors"] / slice_report["support"]
)
slice_report = slice_report.sort_values(
    ["error_rate", "support"],
    ascending=[False, False],
)
print(slice_report)
```

Đây là bước sàng lọc nhóm cần điều tra, không phải bằng chứng channel gây ra lỗi. Hãy xem support, khoảng bất định và kiểm tra dữ liệu nguồn trước khi kết luận.

### 10.4. Lấy mẫu false positive và false negative

```python
false_positives = audit.loc[
    audit["error_type"] == "FP"
].sort_values("p_positive", ascending=False)

false_negatives = audit.loc[
    audit["error_type"] == "FN"
].sort_values("p_positive", ascending=True)

print("High-confidence false positives:")
print(false_positives.head(20))

print("Low-score false negatives:")
print(false_negatives.head(20))
```

Đọc mẫu cần kiểm tra nhãn và bằng chứng nguồn trước. Một false positive confidence cao có thể do nhãn sai, định nghĩa target chưa rõ hoặc mô hình thực sự nhầm; score cao không đủ để quyết định sửa nhãn.

### 10.5. Residual analysis cho hồi quy

```python
regression_audit = pd.DataFrame({
    "sample_id": sample_ids,
    "y_true": y_true_reg,
    "y_pred": y_pred_reg,
    "segment": segment,
})

regression_audit["residual"] = (
    regression_audit["y_true"] - regression_audit["y_pred"]
)
regression_audit["absolute_error"] = (
    regression_audit["residual"].abs()
)

residual_report = (
    regression_audit.groupby("segment", dropna=False)
    .agg(
        support=("sample_id", "size"),
        mean_residual=("residual", "mean"),
        mae=("absolute_error", "mean"),
        median_absolute_error=("absolute_error", "median"),
    )
    .sort_values("mae", ascending=False)
)
print(residual_report)
```

Mean residual khác 0 có thể cho thấy bias theo nhóm; MAE cao cho biết mức lỗi điển hình lớn. Cần xem phân phối và ví dụ cụ thể trước khi quyết định can thiệp.

## 11. Từ phát hiện đến giả thuyết nguyên nhân

### 11.1. Viết giả thuyết có thể kiểm tra

Một giả thuyết tốt có bốn phần:

1. **Quan sát:** điều gì đang xảy ra và ở nhóm nào?
2. **Nguyên nhân dự kiến:** cơ chế nào có thể tạo ra quan sát?
3. **Phép kiểm tra:** dữ liệu hoặc thí nghiệm nào phân biệt được giả thuyết?
4. **Tiêu chí kết luận:** kết quả nào sẽ ủng hộ hoặc bác bỏ?

Ví dụ:

- Quan sát: false negative tăng ở các mẫu từ kênh mobile.
- Giả thuyết: một feature từ mobile thường bị thiếu do pipeline đồng bộ chậm.
- Kiểm tra: so sánh missing rate và feature freshness giữa mobile với các kênh khác tại cùng thời điểm.
- Tiêu chí: nếu lỗi tập trung ở mẫu feature quá hạn và giảm trên dữ liệu đã đồng bộ đúng, nguyên nhân ingestion được củng cố.

### 11.2. Dùng kiểm tra đối chứng

Khi có thể, tạo một so sánh chỉ thay đổi một yếu tố:

- Cùng model, sửa đơn vị input.
- Cùng split, sửa label theo adjudication.
- Cùng feature, thay threshold trên validation.
- Cùng dữ liệu, chuyển preprocessing vào Pipeline.

Nếu thay nhiều thứ cùng lúc, ta khó biết yếu tố nào tạo cải thiện.

### 11.3. Kiểm tra trên cùng mẫu

Để so sánh hai model hoặc hai pipeline, dùng cùng sample IDs và cùng target definitions. Tính chênh lệch theo từng mẫu:

\[
\Delta_i=L(y_i,\hat y_i^{new})-
L(y_i,\hat y_i^{baseline}).
\]

Với loss nhỏ hơn là tốt hơn, \(\Delta_i<0\) nghĩa là phiên bản mới tốt hơn ở mẫu i. Xem phân phối chênh lệch và các nhóm được lợi hoặc bị hại, không chỉ metric tổng.

## 12. Quyết định nên sửa gì trước?

### 12.1. Bảng định hướng

| Bằng chứng | Hướng xử lý trước | Chưa nên kết luận |
|---|---|---|
| Annotator bất đồng cao, guideline mơ hồ | Làm rõ target và rà soát nhãn | Mô hình thiếu năng lực |
| Feature có đơn vị hoặc schema sai | Sửa hợp đồng và preprocessing | Cần model phức tạp hơn |
| Feature chỉ có sau outcome | Loại feature hoặc tái định nghĩa thời điểm dự đoán | Feature quan trọng cần giữ |
| Duplicate hoặc group leakage giữa split | Thiết kế lại split | Điểm test cao là generalization |
| Threshold không phù hợp chi phí | Chọn threshold trên validation | Cần đổi model family |
| Metric/averaging sai | Sửa giao thức đánh giá | Hiệu năng mô hình đã biết |
| Error tập trung ở giai đoạn mới | Kiểm tra drift và freshness | Mô hình cũ luôn kém |
| Nhãn, input và evaluation đều đáng tin nhưng lỗi còn có cấu trúc | Thử feature/model/learning strategy | Đổi mô hình mà không có giả thuyết |

### 12.2. Thứ tự xử lý thực tế

Một thứ tự thường hiệu quả:

1. Sửa lỗi dữ liệu có thể làm thay đổi ý nghĩa mẫu hoặc target.
2. Sửa nhãn sai, thiếu nhất quán hoặc chưa trưởng thành.
3. Sửa leakage, split và metric để có phép đo đáng tin.
4. Sửa preprocessing và train-serving skew.
5. Kiểm tra threshold, calibration và business rules.
6. Phân tích phần lỗi còn lại.
7. Sau đó mới thử feature engineering, model family hoặc siêu tham số mới.

Thứ tự này không cứng nhắc nếu có bằng chứng về sự cố nghiêm trọng, nhưng mọi thay đổi phải được đo bằng cùng giao thức hợp lệ.

### 12.3. Ưu tiên theo tác động và chi phí

Không phải mọi lỗi đều đáng xử lý ngay. Có thể xếp hạng theo:

- Số mẫu hoặc người dùng bị ảnh hưởng.
- Mức nghiêm trọng của lỗi.
- Mức chắc chắn của nguyên nhân.
- Khả năng sửa và thời gian thực hiện.
- Rủi ro tạo lỗi mới.
- Khả năng xác nhận cải thiện trên dữ liệu độc lập.

Một lỗi hiếm nhưng có hậu quả lớn có thể cần ưu tiên hơn lỗi phổ biến nhưng ít ảnh hưởng.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Đổi model ngay khi metric giảm | Không tìm ra nguyên nhân gốc | Kiểm tra label, input, evaluation trước |
| Coi prediction là ground truth | Sửa nhãn theo thiên kiến mô hình | Adjudicate bằng bằng chứng độc lập |
| Gộp unknown vào negative | Tạo nhãn sai có hệ thống | Tách unknown/pending/negative |
| Không kiểm tra label delay | Mẫu chưa trưởng thành bị gán sai | Chờ đủ horizon hoặc loại mẫu chưa đủ |
| Chỉ kiểm tra dtype | Bỏ sót sai đơn vị và timezone | Kiểm tra semantic schema |
| Xóa mọi outlier | Mất sự kiện thật quan trọng | Xác minh nguồn và ý nghĩa |
| Fit preprocessing trước split | Leakage làm điểm lạc quan | Fit trong từng fold |
| Bỏ qua train-serving skew | Offline tốt, production kém | So sánh feature ở hai pipeline |
| Chỉ nhìn metric tổng | Che giấu nhóm có lỗi nặng | Slice analysis có support |
| Thử quá nhiều slice rồi chọn nhóm xấu nhất | False discovery | Định nghĩa slice trước và xác nhận độc lập |
| Chọn threshold trên test | Test bị dùng để lựa chọn | Chọn trên validation |
| Chỉ xem lỗi confidence thấp | Bỏ qua lỗi tự tin nhưng sai | Lấy cả lỗi gần threshold và confidence cao |
| So sánh model trên mẫu khác nhau | Không biết cải thiện do đâu | Dùng cùng sample IDs và split |
| Kết luận nhân quả từ slice | Can thiệp sai nguyên nhân | Viết giả thuyết và kiểm tra đối chứng |

## 14. Bài tập tự luyện

**Bài 1 — Định nghĩa nhãn.** Một nhóm dự đoán khách hàng churn trong 60 ngày nhưng gán mọi khách hàng chưa có giao dịch trong 15 ngày gần nhất là negative. Sai ở đâu?

**Bài 2 — Unknown và negative.** Một giao dịch chưa được điều tra. Vì sao không nên mặc định gán nhãn hợp lệ?

**Bài 3 — Nhất quán annotator.** Hai người gán nhãn thường xuyên bất đồng ở một loại hồ sơ. Hãy nêu ba bước để xác định nguyên nhân.

**Bài 4 — Schema.** Feature amount có giá trị 5.000 trong train và 5 trong production. Nêu giả thuyết và phép kiểm tra cần thực hiện.

**Bài 5 — Point-in-time.** Sự kiện xảy ra lúc 10:00 nhưng dữ liệu chỉ được đồng bộ lúc 11:00. Một dự đoán được phát hành lúc 10:30 có được dùng feature này không?

**Bài 6 — Leakage.** Một feature chứa trạng thái “đã hoàn tiền” được dùng để dự đoán giao dịch có bị hoàn tiền. Vì sao đây có thể là target leakage?

**Bài 7 — Evaluation.** Cùng khách hàng xuất hiện ở cả train và test. Khi mục tiêu là dự đoán khách hàng mới, nên sửa cách chia thế nào?

**Bài 8 — Threshold.** Recall thấp nhưng ranking score tốt. Trước khi đổi model, hãy đề xuất các kiểm tra liên quan đến threshold và metric.

**Bài 9 — Slice analysis.** Một nhóm có error rate 40% nhưng chỉ có 5 mẫu; nhóm khác có error rate 18% với 2.000 mẫu. Vì sao chưa thể kết luận nhóm đầu có vấn đề nghiêm trọng hơn?

**Bài 10 — Root cause.** False negative tập trung ở kênh mobile và các mẫu có feature freshness thấp. Hãy viết một giả thuyết, phép kiểm tra đối chứng và tiêu chí kết luận.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Nhãn 60 ngày chưa trưởng thành sau 15 ngày. Chưa quan sát đủ horizon nên không thể kết luận negative; cần chờ đủ 60 ngày hoặc xử lý là pending.
2. Chưa điều tra không chứng minh giao dịch hợp lệ. Gộp unknown vào negative làm sai target và có thể tạo bias.
3. Kiểm tra guideline và ví dụ; phân tích confusion matrix giữa annotator; adjudicate tập bất đồng bằng chuyên gia rồi cập nhật quy tắc và đo lại đồng thuận.
4. Có thể amount đang khác đơn vị hoặc scale. So sánh schema, nguồn, đơn vị, quantile và các mẫu raw giữa train với production; sửa contract/transformer rồi kiểm tra lại.
5. Không. Tại 10:30, hệ thống chưa biết dữ liệu đó; availability time là 11:00.
6. Trạng thái hoàn tiền được ghi sau outcome, nên chứa trực tiếp thông tin cần dự đoán. Cần loại hoặc dùng một feature chỉ có trước thời điểm quyết định.
7. Dùng GroupShuffleSplit hoặc GroupKFold theo customer_id, giữ toàn bộ mẫu của một khách hàng trong cùng split.
8. Xác minh positive class, confusion matrix, PR curve, threshold đang triển khai, cách chọn threshold trên validation, calibration và metric/averaging.
9. Support 5 quá nhỏ nên error rate rất bất định; cần thêm dữ liệu, khoảng tin cậy và xác nhận trên giai đoạn độc lập.
10. Giả thuyết: pipeline mobile cập nhật feature chậm nên mô hình nhận input cũ. So sánh freshness và missing giữa mobile với kênh khác trong cùng thời gian, đồng thời replay cùng mẫu bằng snapshot feature mới nhất hợp lệ. Nếu lỗi giảm khi freshness đạt SLA và các điều kiện khác giữ nguyên, giả thuyết được củng cố.

</details>

## 15. Tổng kết

Khi mô hình có sai số cao, hãy xác minh điều mà mô hình đang học, thông tin nó được phép sử dụng và cách ta đo kết quả. Nhãn cần đúng định nghĩa, đủ trưởng thành và nhất quán; input cần đúng schema, đơn vị, nguồn, thời điểm và freshness; quy trình đánh giá cần split phù hợp, preprocessing không leakage, metric đúng lớp và threshold được chọn trên validation.

Sau đó, phân tích dự đoán ở cấp mẫu và theo lát cắt: xác định false positive, false negative hoặc residual; xem support, thời gian, nguồn và feature liên quan; kiểm tra mẫu đại diện bằng bằng chứng độc lập. Chuyển quan sát thành giả thuyết có phép kiểm tra và tiêu chí bác bỏ, rồi so sánh thay đổi trên cùng tập mẫu.

Chỉ khi nhãn, input và evaluation đáng tin mà sai số còn có cấu trúc, ta mới có cơ sở thử feature, thuật toán hoặc siêu tham số khác. Quy trình này giúp tránh đổi mô hình theo cảm tính, tập trung nguồn lực vào nguyên nhân có thể sửa và tạo ra cải thiện có thể xác nhận.
