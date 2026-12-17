# Theo dõi lỗi đã biết và bộ kiểm thử hồi quy theo tình huống

Một mô hình học máy có thể đạt metric tổng thể tốt nhưng vẫn lặp lại những lỗi đã từng được phát hiện: dự đoán sai ở một phân khúc, xử lý không đúng một kiểu dữ liệu biên, bỏ sót một trường hợp hiếm hoặc thay đổi hành vi sau khi cập nhật pipeline. Nếu mỗi lần phát hiện lỗi chỉ được ghi trong ticket hoặc cuộc trao đổi mà không biến thành kiểm thử có thể chạy lại, nhóm phát triển dễ sửa một lỗi rồi vô tình làm lỗi cũ quay trở lại.

**Theo dõi lỗi đã biết** là quy trình ghi nhận, phân loại, ưu tiên và quản lý các trường hợp mô hình từng xử lý sai. **Bộ kiểm thử hồi quy theo tình huống (scenario-based regression test suite)** là tập các tình huống đại diện cho lỗi, rủi ro và hành vi quan trọng đã được chuyển thành kiểm thử có thể chạy lặp lại trên mỗi phiên bản mô hình hoặc pipeline.

Mục tiêu không phải ghi nhớ mọi dự đoán sai thành một quy tắc cứng. Một lỗi đơn lẻ có thể là nhiễu nhãn, dữ liệu bất thường hoặc một trường hợp không thể dự đoán từ thông tin sẵn có. Cần điều tra nguyên nhân, xác định hành vi mong đợi có căn cứ, rồi mới biến trường hợp đó thành test. Bộ test tốt giúp phát hiện hồi quy mà không khiến mô hình chỉ học thuộc một danh sách ví dụ.

Bài học này trình bày cách xây dựng sổ đăng ký lỗi, chuyển error analysis thành tình huống kiểm thử, tổ chức test theo mức độ và lát cắt, đặt tiêu chí chấp nhận cho dự đoán xác suất hoặc giá trị liên tục, tích hợp scikit-learn với pytest, quản lý dữ liệu và phiên bản, cũng như đưa regression suite vào quy trình triển khai.

Sau bài học, người học có thể:

1. Phân biệt lỗi đã biết, lỗi mới, lỗi dữ liệu và giới hạn vốn có của bài toán.
2. Ghi nhận một lỗi với dữ kiện, bằng chứng, nguyên nhân giả thuyết và mức độ ảnh hưởng.
3. Chuyển lỗi đã xác minh thành một scenario test có đầu vào, điều kiện và hành vi mong đợi.
4. Thiết kế bộ test bao phủ tình huống điển hình, biên, hiếm và theo nhóm.
5. Đặt tolerance hợp lý cho dự đoán số, xác suất và quyết định phân loại.
6. Tránh rò rỉ dữ liệu khi tạo test case từ error analysis.
7. Dùng scikit-learn Pipeline, pandas và pytest để kiểm thử hồi quy.
8. Quản lý golden cases, test fixtures, model version và data version.
9. Theo dõi lỗi production và cập nhật regression suite có kiểm soát.
10. Thiết kế tiêu chí pass/fail, ưu tiên sửa lỗi và rollback khi có hồi quy.

## 1. Lỗi đã biết và kiểm thử hồi quy là gì?

### 1.1. Lỗi đã biết (known error)

Lỗi đã biết là một tình huống mà nhóm đã quan sát, xác minh và ghi nhận mô hình hoặc pipeline xử lý không đạt hành vi mong đợi. Một bản ghi lỗi hữu ích cần mô tả:
- Đầu vào hoặc đặc trưng có liên quan.
- Giá trị thực tế/nhãn đã xác minh.
- Dự đoán, score hoặc hành động của mô hình.
- Phiên bản mô hình và pipeline.
- Thời điểm, nhóm hoặc nguồn dữ liệu.
- Mức độ ảnh hưởng.
- Nguyên nhân đã xác nhận hoặc giả thuyết đang điều tra.
- Hành vi mong đợi và bằng chứng cho hành vi đó.

Một ticket chỉ ghi “mô hình dự đoán sai” chưa đủ để trở thành test case. Cần biết điều gì được xem là đúng, tại sao và trong điều kiện nào.

### 1.2. Regression là gì?

Regression (hồi quy chức năng) xảy ra khi thay đổi mới làm một hành vi trước đó đúng trở nên sai, hoặc làm chất lượng ở một tình huống quan trọng suy giảm ngoài mức cho phép.

Ví dụ:
- Thay scaler khiến một mẫu biên trước đây được dự đoán đúng nay bị dự đoán sai.
- Thêm feature làm mô hình tốt hơn trung bình nhưng giảm recall của một nhóm quan trọng.
- Đổi threshold khiến số cảnh báo vượt năng lực xử lý.
- Nâng phiên bản thư viện làm thay đổi thứ tự lớp hoặc định dạng đầu ra.
- Sửa logic missing values làm các giá trị thiếu bị biến đổi khác với lúc huấn luyện.

### 1.3. Scenario-based regression test

Một scenario test mô tả tình huống có ý nghĩa và điều kiện kiểm tra cụ thể. Nó thường có:
1. ID duy nhất.
2. Mục đích hoặc lỗi cần ngăn tái diễn.
3. Dữ liệu đầu vào hoặc cách tạo dữ liệu.
4. Điều kiện trước khi chạy.
5. Hành vi/đầu ra mong đợi.
6. Tiêu chí pass/fail và tolerance.
7. Nguồn dữ liệu, phiên bản và người chịu trách nhiệm.

Test có thể kiểm tra một dự đoán cụ thể, một invariant của pipeline, metric trên một lát cắt hoặc hành vi tổng thể của mô hình.

## 2. Phân loại lỗi trước khi viết test

Không phải mọi lỗi đều cần sửa bằng mô hình. Phân loại đúng giúp tránh tạo test sai mục tiêu.

### 2.1. Lỗi dữ liệu và nhãn

- Sai đơn vị hoặc kiểu dữ liệu.
- Missing values không được xử lý nhất quán.
- Nhãn sai, không nhất quán hoặc chưa đủ thời gian để xác minh.
- Duplicate hoặc lỗi ghép bản ghi.
- Giá trị ngoài miền hợp lệ.
- Feature được ghi nhận sau thời điểm dự đoán.

Nếu nguyên nhân là dữ liệu, test nên kiểm tra validation/schema hoặc quy trình tạo feature, không nhất thiết ép mô hình trả một nhãn cụ thể cho dữ liệu sai.

### 2.2. Lỗi tiền xử lý và pipeline

Ví dụ:
- Encoder gặp category mới.
- Thứ tự cột thay đổi.
- Scaler được fit trên toàn bộ dữ liệu trước khi split.
- Missing value ở production được xử lý khác training.
- Timestamp bị chuyển timezone hoặc cắt sai cửa sổ.

Các lỗi này thường phù hợp với unit/integration tests vì hành vi mong đợi có thể xác định rõ.

### 2.3. Lỗi mô hình và đặc trưng

Ví dụ:
- Mô hình bỏ qua tương tác giữa hai feature.
- Sai số lớn ở vùng target cao.
- Ranking kém với một loại trường hợp hiếm.
- Dự đoán lệch theo phân khúc.
- Mô hình quá nhạy với một feature không ổn định.

Test có thể kiểm tra hành vi trên scenario đã xác minh, nhưng cần tránh hard-code dự đoán nếu nhãn hoặc đầu vào không đủ chắc chắn.

### 2.4. Lỗi quyết định và hậu xử lý

Mô hình có thể tạo score hợp lý nhưng hệ thống vẫn ra quyết định sai do:
- Chọn nhầm cột xác suất.
- Đảo chiều score.
- Threshold sai phiên bản.
- Mapping nhãn không nhất quán.
- Làm tròn score trước khi so sánh threshold.
- Xử lý tie hoặc missing prediction không được định nghĩa.

Các lỗi này nên có test riêng ở lớp decision policy.

### 2.5. Giới hạn không thể sửa bằng một test

Có những trường hợp nhãn vốn mơ hồ, thông tin đầu vào không đủ hoặc hai chuyên gia không đồng thuận. Không nên tạo một expected label giả chính xác. Ghi rõ uncertainty, quy trình human review hoặc kết quả mong đợi ở mức an toàn thay vì ép một đáp án duy nhất.

## 3. Sổ đăng ký lỗi đã biết

### 3.1. Trường thông tin tối thiểu

Một registry có thể lưu các trường:

| Trường | Nội dung |
| --- | --- |
| error_id | ID ổn định, ví dụ ERR-REG-001 |
| title | Mô tả ngắn lỗi |
| status | new, investigating, confirmed, fixed, monitored, retired |
| severity | Mức ảnh hưởng theo tiêu chí đã thống nhất |
| model_version | Phiên bản mô hình khi phát hiện |
| pipeline_version | Phiên bản preprocessing/decision logic |
| first_seen | Thời điểm phát hiện |
| last_seen | Lần gần nhất tái xuất hiện |
| affected_slice | Nhóm, thời gian hoặc loại đầu vào bị ảnh hưởng |
| evidence | ID bản ghi, metric, log hoặc nguồn xác minh |
| root_cause | Nguyên nhân đã xác nhận hoặc giả thuyết |
| expected_behavior | Hành vi mong đợi có căn cứ |
| test_id | ID test hồi quy tương ứng |
| owner | Người/nhóm chịu trách nhiệm |
| resolution | Cách sửa và phiên bản sửa |

Không lưu thông tin nhận dạng cá nhân hoặc dữ liệu nhạy cảm không cần thiết trong test fixture. Dùng ID giả danh và quyền truy cập phù hợp.

### 3.2. Trạng thái lỗi

Một vòng đời đơn giản:

- **New:** mới được ghi nhận, chưa xác minh.
- **Investigating:** đang kiểm tra dữ liệu, nhãn và nguyên nhân.
- **Confirmed:** lỗi được xác minh và có tiêu chí mong đợi.
- **Fixed:** đã có thay đổi nhằm xử lý lỗi.
- **Monitored:** đã triển khai, tiếp tục theo dõi ngoài thực tế.
- **Retired:** test không còn phù hợp do thay đổi định nghĩa hoặc sản phẩm, có lý do và phê duyệt.

Không xóa một lỗi chỉ vì phiên bản hiện tại pass. Giữ lịch sử để biết vì sao test được tạo và khi nào có thể ngừng áp dụng.

### 3.3. Severity và ưu tiên

Có thể định nghĩa:
- **Critical:** gây rủi ro nghiêm trọng, vi phạm quy định hoặc làm sai quyết định có hậu quả lớn.
- **High:** ảnh hưởng đáng kể đến nhóm quan trọng hoặc chi phí vận hành.
- **Medium:** lỗi có phạm vi hẹp, có workaround.
- **Low:** ảnh hưởng nhỏ, chủ yếu về chất lượng hoặc trải nghiệm.

Ưu tiên nên dựa trên severity, tần suất, phạm vi, khả năng phát hiện và chi phí khắc phục. Một lỗi hiếm nhưng gây hậu quả lớn vẫn có thể cần ưu tiên cao.

## 4. Chuyển error analysis thành scenario test

### 4.1. Từ quan sát sang giả thuyết

Quy trình:
1. Phát hiện mẫu sai từ validation, production audit hoặc phản hồi chuyên gia.
2. Kiểm tra dữ liệu và nhãn có chính xác không.
3. Xác định nhóm, thời gian và điều kiện đầu vào.
4. Tìm xem lỗi lặp lại hay chỉ là một điểm đơn lẻ.
5. Đưa ra giả thuyết nguyên nhân.
6. Xác định hành vi mong đợi có căn cứ.
7. Chọn loại test phù hợp.
8. Ghi test ID và liên kết với error registry.

Ví dụ, “dự đoán sai ở khách hàng mới” còn quá rộng. Một scenario rõ hơn là “category new_channel chưa từng xuất hiện trong training phải được encoder xử lý mà không làm pipeline lỗi; đầu ra phải là một dự đoán hợp lệ hoặc một trạng thái review theo policy”.

### 4.2. Không biến nhãn chưa xác minh thành ground truth

Một lỗi được báo cáo nhưng nhãn chưa được điều tra không nên lập tức trở thành golden case. Cần trạng thái nhãn:
- Confirmed label.
- Provisional label.
- Disputed/ambiguous.
- Missing/unobserved.

Chỉ các trường hợp đủ tin cậy mới được dùng làm expected output cứng. Các trường hợp chưa rõ có thể trở thành test kiểm tra an toàn, chẳng hạn không crash, phát hiện missing label hoặc chuyển review.

### 4.3. Một lỗi có thể cần nhiều test

Một incident có thể gồm:
- Unit test cho parser.
- Integration test cho preprocessing và estimator.
- Scenario test cho prediction.
- Slice-level test cho metric.
- End-to-end test cho decision policy.

Không nên gom tất cả vào một test lớn khó chẩn đoán. Test nhỏ giúp biết chính xác lớp nào bị regression.

## 5. Thiết kế bộ test theo tình huống

### 5.1. Nhóm test cơ bản

| Nhóm test | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Typical cases | Hành vi phổ biến | Mẫu đại diện từng lớp |
| Boundary cases | Giá trị biên | Ngay dưới/trên giới hạn hợp lệ |
| Rare cases | Tình huống hiếm quan trọng | Nhóm ít gặp, lỗi nghiêm trọng |
| Segment cases | Khác biệt theo nhóm | Khu vực, thiết bị, kênh |
| Temporal cases | Thay đổi theo thời gian | Mùa vụ, ngày lễ, giai đoạn mới |
| Data-quality cases | Độ bền pipeline | Missing, category mới, out-of-range |
| Decision cases | Logic hậu xử lý | Threshold, tie, mapping nhãn |
| Safety/fallback cases | Hành vi an toàn | Dữ liệu không đủ phải review |

### 5.2. Test cố định và test theo phân phối

- **Fixed scenario tests:** một số đầu vào cụ thể có expected behavior rõ ràng. Dễ tái lập và giải thích.
- **Distribution/slice tests:** đánh giá metric trên một tập đại diện hoặc phân khúc. Phát hiện thay đổi chất lượng tổng thể trong lát cắt.
- **Property/invariant tests:** kiểm tra tính chất luôn phải đúng, ví dụ đầu ra hữu hạn, xác suất nằm trong [0,1], không đổi thứ tự cột hoặc không dùng feature tương lai.

Một regression suite tốt kết hợp cả ba. Chỉ dùng fixed examples dễ dẫn đến việc mô hình học thuộc ví dụ; chỉ dùng aggregate metrics có thể bỏ sót lỗi hiếm nhưng nghiêm trọng.

### 5.3. Phủ tình huống có chủ đích

Tạo ma trận coverage:

| Chiều | Các mức cần cân nhắc |
| --- | --- |
| Nhãn | Mỗi lớp, lớp hiếm, lớp mới |
| Giá trị feature | Thấp, điển hình, cao, ngoài miền |
| Nhóm | Các phân khúc nghiệp vụ quan trọng |
| Thời gian | Giai đoạn thường, mùa vụ, giai đoạn thay đổi |
| Missingness | Đủ dữ liệu, thiếu một phần, thiếu nhiều |
| Nguồn | Kênh/thiết bị/hệ thống thu thập |
| Quyết định | Positive, negative, sát threshold, fallback |

Không cần tạo mọi tổ hợp nếu số lượng bùng nổ. Chọn các tổ hợp có rủi ro và ý nghĩa nghiệp vụ, ghi rõ những vùng chưa có dữ liệu kiểm thử.

## 6. Định nghĩa expected behavior và tolerance

### 6.1. Exact match không phải lúc nào cũng phù hợp

Với một số test, kết quả cần đúng chính xác:
- Schema và tên cột.
- Mapping nhãn.
- Số chiều đầu ra.
- Tính hữu hạn của dự đoán.
- Quy tắc fallback.

Với dự đoán số hoặc xác suất, có thể cần tolerance do khác biệt thư viện, nền tảng hoặc phép tính dấu phẩy động.

### 6.2. Absolute và relative tolerance

Với giá trị thực kỳ vọng y* và dự đoán y_hat:

\[
|y\_hat-y^*|\le \epsilon_{abs}
\]

hoặc:

\[
\frac{|y\_hat-y^*|}{\max(|y^*|,\delta)}
\le \epsilon_{rel},
\]

trong đó delta tránh chia cho 0. Tolerance phải dựa trên đơn vị target và mức sai số có thể chấp nhận trong nghiệp vụ, không chọn tùy tiện để test pass.

### 6.3. Tolerance cho xác suất

Có thể kiểm tra:
- Xác suất hữu hạn và nằm trong [0,1].
- Tổng xác suất các lớp gần 1.
- Xác suất lớp đúng nằm trong khoảng đã xác minh nếu test là golden case.
- Calibration hoặc Brier score trên tập scenario đủ lớn.

Không nên yêu cầu xác suất một mẫu luôn giống hệt đến nhiều chữ số nếu thay đổi môi trường tính toán có thể gây sai khác nhỏ. Nhưng cũng không nên đặt tolerance rộng đến mức che giấu regression.

### 6.4. Threshold boundary cases

Nếu policy là score >= threshold thì positive, test nên có:
- Score thấp hơn threshold một lượng nhỏ.
- Score đúng bằng threshold.
- Score cao hơn threshold một lượng nhỏ.
- Score NaN hoặc missing nếu có thể xuất hiện.
- Score ở sai chiều hoặc sai lớp.

Xác định rõ dùng >= hay >; khác biệt tại đúng ngưỡng có thể ảnh hưởng quyết định.

### 6.5. Tolerance không thay thế metric

Một số dự đoán đơn lẻ có thể nằm trong tolerance nhưng metric theo nhóm vẫn giảm. Ngược lại, một mẫu golden có thể khác nhẹ do phiên bản thư viện nhưng metric tổng thể không thay đổi. Cần dùng tiêu chí ở đúng cấp độ: unit, scenario, slice và model-level.

## 7. Dữ liệu test, golden cases và chống leakage (data leakage prevention)

### 7.1. Golden cases

Golden case là một tình huống đã được xác minh, có đầu vào, nhãn hoặc hành vi mong đợi và nguồn gốc rõ ràng. Mỗi case nên có:
- Case ID.
- Feature values hoặc dữ liệu giả lập tái tạo.
- Expected output/constraint.
- Provenance và label status.
- Model/pipeline version khi phát hiện.
- Lý do case quan trọng.
- Ngày review gần nhất.

Golden set nên nhỏ đủ để chạy thường xuyên và đủ đa dạng để bao phủ các lỗi đã biết.

### 7.2. Không dùng test để huấn luyện

Nếu một case được đưa vào train, nó không còn là kiểm thử độc lập cho khả năng tổng quát hóa. Có thể dùng một số lỗi đã biết để cải thiện mô hình, nhưng cần giữ các case độc lập hoặc tạo holdout mới để kiểm tra regression.

Việc dùng một case làm training example không có nghĩa phải xóa nó khỏi registry; chỉ cần đánh dấu vai trò của case đã thay đổi.

### 7.3. Tránh leakage từ cách tạo scenario

- Không tạo feature từ nhãn hoặc thông tin xuất hiện sau prediction time.
- Không dùng target-derived values làm expected feature.
- Không để bản sao hoặc bản ghi gần trùng lặp lọt vào train và regression holdout nếu điều đó làm test quá dễ.
- Không fit imputer, scaler, encoder hoặc sampler trên test suite.
- Không dùng test để chọn threshold rồi tiếp tục gọi đó là regression test độc lập.

### 7.4. Synthetic fixtures

Có thể tạo dữ liệu giả lập để kiểm tra schema, biên, missing values và invariants. Synthetic data không thay thế các case thực đã được xác minh, vì nó có thể không phản ánh tương quan và cấu trúc population.

Đánh dấu rõ:
- Synthetic fixture.
- De-identified real case.
- Production audit case.
- Expert-authored case.

## 8. Kiểm thử theo nhóm và theo metric

### 8.1. Slice-level regression

Một tập scenario có thể không đủ để đánh giá metric của nhóm. Với mỗi slice quan trọng, theo dõi:
- Số mẫu.
- MAE/RMSE hoặc precision/recall tùy bài toán.
- Bias hoặc tỷ lệ lỗi.
- Khoảng bất định khi cỡ mẫu nhỏ.
- So sánh với baseline đã khóa.

### 8.2. Guardrail theo nhóm

Ví dụ:
- MAE của nhóm A không được tăng quá 5% so với baseline.
- Recall lớp hiếm không được giảm quá 2 điểm phần trăm.
- Tỷ lệ dự đoán missing không được vượt 0,1%.
- Không có nhóm quan trọng nào vượt ngưỡng sai số tối đa.

Ngưỡng cần được định nghĩa trước khi chạy candidate. Không đặt lại guardrail sau khi thấy kết quả chỉ để candidate pass.

### 8.3. Aggregate và worst-slice

Báo cả:
- Metric tổng theo population.
- Metric của các slice quan trọng.
- Worst-slice metric.
- Support từng slice.
- Mức thay đổi so với model đang phục vụ.

Worst-slice rất nhạy với nhóm cực nhỏ. Cần xem số mẫu và khoảng tin cậy trước khi dùng nó làm điều kiện promotion.

### 8.4. Không so sánh nhóm nếu định nghĩa đã thay đổi

Nếu logic tạo nhóm hoặc cách ghi nhận feature thay đổi, metric theo nhóm giữa hai phiên bản có thể không còn so sánh trực tiếp. Version hóa group definition và kiểm tra lại mapping trước khi kết luận.

## 9. Tổ chức regression suite theo tầng

### 9.1. Unit tests

Kiểm tra thành phần nhỏ:
- Feature transformation.
- Missing-value handling.
- Encoding và label mapping.
- Threshold logic.
- Hàm tính metric hoặc chi phí.
- Kiểm tra schema và kiểu dữ liệu.

Unit test thường chạy nhanh và giúp khoanh vùng nguyên nhân.

### 9.2. Integration tests

Kiểm tra các thành phần kết hợp:
- Preprocessing + estimator.
- Model + calibrator.
- Model + decision policy.
- Feature store output + inference interface.
- Serialization + model loading.

Integration test phát hiện sai khác giữa training pipeline và serving pipeline.

### 9.3. Model-level scenario tests

Chạy model trên golden cases và kiểm tra:
- Output hữu hạn, đúng shape.
- Nhãn/score có chiều đúng.
- Hành vi ở case quan trọng không regression.
- Prediction nằm trong tolerance đã định.
- Các invariant miền vẫn được giữ.

### 9.4. Slice-level evaluation

Chạy một tập lớn hơn để đo metric theo nhóm, thời gian hoặc nguồn. Tầng này thường tốn thời gian hơn nhưng cần thiết để phát hiện regression không thể biểu diễn bằng vài ví dụ cố định.

### 9.5. End-to-end tests

Kiểm tra luồng gần production: nhận input, validate schema, transform, predict, apply policy và ghi log. Không cần chạy toàn bộ end-to-end cho mọi commit nếu chi phí cao; có thể dùng smoke suite thường xuyên và full suite trước promotion.

## 10. Thực hành scikit-learn: tạo golden regression cases

Ví dụ dùng một pipeline hồi quy Ridge trên đặc trưng số. Các giá trị trong ví dụ là fixture giả lập, không phải dữ liệu production.

### 10.1. Fit pipeline

```python
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

model = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("regressor", Ridge(alpha=1.0)),
])

model.fit(X_train, y_train)
```

Pipeline đóng gói imputation, scaling và estimator để cùng một phép biến đổi được áp dụng lúc train và inference.

### 10.2. Định nghĩa scenario registry

```python
golden_cases = [
    {
        "case_id": "REG-001",
        "description": "Typical input in the central feature range",
        "features": {"feature_a": 10.0, "feature_b": 2.0},
        "expected_range": (18.0, 22.0),
        "severity": "medium",
        "source": "synthetic_fixture",
    },
    {
        "case_id": "REG-002",
        "description": "Missing optional feature",
        "features": {"feature_a": 12.0, "feature_b": np.nan},
        "expected_range": (18.0, 24.0),
        "severity": "high",
        "source": "synthetic_fixture",
    },
]
```

Các khoảng expected_range chỉ là ví dụ minh họa. Khi dùng case thật, cần tạo khoảng từ đặc tả hoặc nhãn đã xác minh, không lấy dự đoán của model cũ làm chân lý nếu model cũ chính là nguồn gây lỗi.

### 10.3. Chạy scenario suite

```python
def run_golden_cases(model, cases, feature_columns):
    rows = []

    for case in cases:
        X_case = pd.DataFrame(
            [case["features"]],
            columns=feature_columns,
        )
        prediction = float(model.predict(X_case)[0])
        lower, upper = case["expected_range"]

        rows.append({
            "case_id": case["case_id"],
            "prediction": prediction,
            "lower": lower,
            "upper": upper,
            "passed": lower <= prediction <= upper,
            "severity": case["severity"],
        })

    return pd.DataFrame(rows)


results = run_golden_cases(
    model,
    golden_cases,
    feature_columns=["feature_a", "feature_b"],
)
print(results)
```

Trong một dự án, expected range phải gắn với đơn vị và mức sai số cho phép. Nếu target có thể thay đổi theo bối cảnh, scenario cần chứa context cần thiết hoặc kiểm tra invariant thay vì dùng một giá trị cố định.

### 10.4. Kiểm tra output invariants

```python
predictions = model.predict(X_scenarios)

assert predictions.shape[0] == len(X_scenarios)
assert np.isfinite(predictions).all()

def assert_probability_invariants(classifier, X_cases):
    probabilities = classifier.predict_proba(X_cases)
    assert np.isfinite(probabilities).all()
    assert np.all(probabilities >= 0.0)
    assert np.all(probabilities <= 1.0)
    assert np.allclose(probabilities.sum(axis=1), 1.0, atol=1e-6)


# Call this helper with a fitted classifier that supports predict_proba.
# assert_probability_invariants(classifier, X_scenarios)
```

Hàm kiểm tra xác suất được tách riêng vì pipeline hồi quy ở ví dụ này không có predict_proba. Gọi hàm với classifier đã fit và dữ liệu scenario phù hợp; không giả định mọi estimator đều cung cấp xác suất.

## 11. Thực hành pytest: kiểm tra hành vi và tolerance

### 11.1. Test một scenario

```python
import numpy as np
import pytest

@pytest.mark.parametrize(
    "features, lower, upper",
    [
        ({"feature_a": 10.0, "feature_b": 2.0}, 18.0, 22.0),
        ({"feature_a": 12.0, "feature_b": np.nan}, 18.0, 24.0),
    ],
)
def test_known_regression_cases(model, features, lower, upper):
    X_case = pd.DataFrame([features])
    prediction = float(model.predict(X_case)[0])

    assert np.isfinite(prediction)
    assert lower <= prediction <= upper
```

Fixture model cần được tạo từ pipeline và dữ liệu huấn luyện cố định, có version. Không tải model production đang thay đổi theo thời gian trong unit test vì kết quả sẽ khó tái lập.

### 11.2. Test threshold boundary

```python
def apply_threshold(scores, threshold):
    return (np.asarray(scores) >= threshold).astype(int)


def test_threshold_boundary():
    scores = np.array([0.49, 0.50, 0.51])
    predictions = apply_threshold(scores, threshold=0.50)

    assert predictions.tolist() == [0, 1, 1]
```

Test này xác nhận policy dùng >=. Nếu sản phẩm quy định dùng >, expected output phải thay đổi tương ứng. Đây là test cho decision logic, không phải test chất lượng estimator.

### 11.3. Test không thay đổi schema

```python
def test_pipeline_accepts_expected_feature_order(model, feature_frame):
    expected_columns = ["feature_a", "feature_b"]

    X_case = feature_frame[expected_columns]
    predictions = model.predict(X_case)

    assert predictions.shape == (len(feature_frame),)
    assert np.isfinite(predictions).all()
```

Nếu pipeline dùng DataFrame và estimator lưu feature_names_in_, có thể kiểm tra thêm tên/cột theo interface. Không nên chỉ dựa vào thứ tự cột ngầm nếu dữ liệu có thể đến từ nhiều nguồn.

## 12. So sánh candidate với baseline

### 12.1. Khóa baseline

Trước khi thay model, lưu:
- Model artifact và hash.
- Pipeline/preprocessing version.
- Dataset snapshot.
- Golden case results.
- Slice metrics.
- Threshold hoặc decision policy.
- Thư viện và cấu hình runtime.

Baseline là phiên bản tham chiếu để đo thay đổi. Không thay baseline sau mỗi lần candidate fail vì sẽ làm mất khả năng nhận biết regression tích lũy.

### 12.2. So sánh theo từng case

Một bảng so sánh:

| Case ID | Baseline | Candidate | Expected behavior | Kết quả |
| --- | ---: | ---: | --- | --- |
| REG-001 | 20,1 | 20,3 | Trong [18, 22] | Cả hai pass |
| REG-002 | 21,0 | 25,4 | Trong [18, 24] | Candidate fail |
| REG-003 | 0,92 | 0,91 | Probability >= 0,90 | Pass |
| REG-004 | 0,08 | 0,12 | Alert rate <= 0,10 | Candidate fail |
| REG-005 | 15,0 | 15,2 | Output hữu hạn | Cả hai pass |

Số liệu trên là ví dụ giả lập. Case REG-002 cần điều tra xem candidate có làm mất khả năng xử lý missing value hay không, đồng thời kiểm tra fixture có còn đúng với đặc tả.

### 12.3. Regression không chỉ là candidate khác baseline

Một dự đoán thay đổi không tự động là regression. Candidate có thể cải thiện một lỗi đã biết và làm thay đổi một số dự đoán hợp lệ khác. Cần so sánh với expected behavior và metric/guardrail đã định, không yêu cầu mọi output phải giống baseline tuyệt đối.

### 12.4. Tiêu chí promotion

Một candidate chỉ nên được promote khi:
- Unit và integration tests pass.
- Không có regression ở case severity cao.
- Slice metrics nằm trong guardrail.
- Metric tổng thể đạt yêu cầu.
- Latency và tài nguyên trong giới hạn.
- Artifact và dữ liệu có thể tái lập.
- Các lỗi mới có người chịu trách nhiệm và kế hoạch xử lý.

Nếu một lỗi critical fail, cần dừng promotion ngay cả khi metric trung bình tăng.

## 13. Cập nhật bộ test từ production incidents

### 13.1. Thu thập lỗi có kiểm soát

Khi phát hiện lỗi production:
1. Lưu prediction, model version, feature version và timestamp.
2. Đợi nhãn hoặc kết quả nghiệp vụ được xác minh.
3. Kiểm tra dữ liệu đầu vào và điều kiện phát sinh.
4. Đánh giá ảnh hưởng tới cá nhân/nhóm và hệ thống.
5. Tạo error registry entry.
6. Xác định test ở tầng phù hợp.
7. Tạo fixture đã loại bỏ dữ liệu nhận dạng không cần thiết.
8. Thêm test và xác minh test fail trên phiên bản lỗi, pass trên candidate đã sửa.

### 13.2. Test phải tái hiện lỗi

Một regression test có giá trị nếu:
- Fail trên phiên bản chứa lỗi (khi có thể tái lập).
- Pass trên phiên bản đã sửa.
- Không phụ thuộc dữ liệu production đang thay đổi.
- Có expected behavior rõ ràng.
- Không quá rộng khiến mọi thay đổi đều fail.

Nếu test không tái hiện được incident, cần xem lại fixture, label, preprocessing và thời điểm dự đoán.

### 13.3. Không biến một ngoại lệ thành luật toàn cục

Một trường hợp đặc biệt có thể cần human review thay vì buộc mô hình dự đoán một nhãn. Ví dụ, dữ liệu thiếu căn cứ có thể cần output insufficient_information hoặc route sang kiểm tra thủ công. Ghi rõ policy này trong test.

### 13.4. Retire test có kiểm soát

Một test có thể hết hiệu lực khi:
- Định nghĩa sản phẩm hoặc nhãn thay đổi.
- Feature không còn tồn tại.
- Quy trình vận hành đã thay đổi có phê duyệt.
- Case không còn đại diện cho population mục tiêu.

Đánh dấu retired với lý do, ngày và người phê duyệt. Không xóa lịch sử lỗi.

## 14. Quản lý tính tái lập và flaky tests

### 14.1. Tính tái lập

Để chạy lại cùng một regression suite, cần lưu:
- Model artifact/version.
- Data fixture/version.
- Feature schema.
- Preprocessing và threshold.
- Random seed.
- Phiên bản thư viện.
- Runtime/hardware khi có ảnh hưởng.
- Metric implementation và tolerance.

### 14.2. Randomness

Một số thuật toán có randomness trong sampling, initialization hoặc training. Cố định random_state giúp tái lập một phần nhưng không bảo đảm bit-for-bit giống nhau trên mọi phần cứng hoặc phiên bản thư viện.

Với test model-level, nên kiểm tra tolerance và invariants phù hợp. Không dùng một expected float có quá nhiều chữ số nếu môi trường có thể khác biệt nhỏ.

### 14.3. Flaky test

Test flaky lúc pass lúc fail có thể do:
- Random seed không được cố định.
- Test data quá nhỏ hoặc metric dao động.
- Môi trường hoặc thư viện không khóa phiên bản.
- Thứ tự xử lý không xác định.
- Test phụ thuộc API hoặc dữ liệu bên ngoài.
- Tolerance quá sát với sai khác số học.

Không đơn giản retry cho đến khi pass. Xác định nguyên nhân, phân loại flaky và có người chịu trách nhiệm.

### 14.4. Snapshot và artifact

Lưu test result dưới dạng có thể so sánh:
- Case-level output.
- Slice-level metrics.
- Error IDs fail.
- Runtime và memory.
- Model/data version.

Tránh lưu thông tin cá nhân không cần thiết. Với dữ liệu thật, dùng fixture giả danh hoặc synthetic có kiểm soát.

## 15. Tích hợp regression suite vào quy trình phát triển

### 15.1. Các tầng CI

Có thể tổ chức:
- Mỗi commit: unit tests và schema/invariant tests nhanh.
- Mỗi pull request: integration tests và golden cases.
- Trước release: full slice evaluation và temporal/group regression suite.
- Trước promotion: canary/shadow evaluation và guardrail production.

### 15.2. Pass/fail có giải thích

Một báo cáo tốt cần cho biết:
- Test ID nào fail.
- Baseline và candidate output.
- Expected range hoặc invariant.
- Severity và owner.
- Model/data/pipeline version.
- Slice metric bị ảnh hưởng.
- Link tới error registry hoặc incident.

Không chỉ trả “regression suite failed” mà không có thông tin chẩn đoán.

### 15.3. Không chặn release bởi metric không phù hợp

Một test phải phản ánh yêu cầu có căn cứ. Nếu metric không ổn định do nhóm rất nhỏ, có thể cần ngưỡng thống kê, confidence interval hoặc kiểm tra thủ công thay vì một con số tuyệt đối. Ngược lại, lỗi critical không nên bị bỏ qua vì metric tổng thể vẫn tốt.

### 15.4. Canary và rollback

Sau khi pass offline:
1. Triển khai candidate cho một phần lưu lượng hoặc chạy shadow.
2. Theo dõi lỗi đã biết, metric và slice.
3. So sánh với baseline.
4. Dừng rollout nếu guardrail fail.
5. Rollback model và pipeline đồng bộ.
6. Ghi incident mới nếu xuất hiện lỗi chưa có trong registry.

## 16. Ví dụ số: bộ test phát hiện hồi quy

Giả sử regression suite có 5 tình huống đã xác minh. Bảng dưới là **dữ liệu giả lập để minh họa**, không phải kết quả benchmark:

| Test ID | Severity | Baseline | Candidate | Expected | Kết quả candidate |
| --- | --- | ---: | ---: | --- | --- |
| REG-001 | Medium | 20,1 | 20,3 | [18, 22] | Pass |
| REG-002 | High | 21,0 | 25,4 | [18, 24] | Fail |
| REG-003 | Critical | 0,92 | 0,91 | Probability >= 0,90 | Pass |
| REG-004 | High | 0,08 | 0,12 | Alert rate <= 0,10 | Fail |
| REG-005 | Low | 15,0 | 15,2 | Output hữu hạn | Pass |

Kết quả:
- 3/5 case pass.
- REG-002 fail vì dự đoán vượt upper bound 24.
- REG-004 fail vì alert rate vượt giới hạn 0,10.
- REG-003 pass vì xác suất vẫn đạt guardrail 0,90.

Candidate không nên được promote nếu REG-002 hoặc REG-004 là guardrail bắt buộc. Cần kiểm tra lỗi do model, preprocessing, calibration hay decision policy. Nếu thay đổi được phê duyệt làm expected behavior thay đổi, phải cập nhật đặc tả và test với lý do, không chỉ sửa expected value để làm test xanh.

## 17. Bài tập thực hành

### Bài tập 1 — Phân loại lỗi

Một model dự đoán sai vì feature transaction_hour bị chuyển từ UTC sang giờ địa phương ở serving.

1. Đây là lỗi dữ liệu, preprocessing hay model?
2. Nên tạo unit test, integration test hay chỉ model-level golden case?
3. Cần lưu thông tin nào để tái hiện lỗi?

### Bài tập 2 — Tạo scenario

Một nhóm phát hiện model thường dự đoán thấp ở các hồ sơ có giá trị target cao.

1. Cần kiểm tra dữ liệu và nhãn nào trước?
2. Hãy đề xuất một scenario test.
3. Vì sao một case đơn lẻ chưa đủ chứng minh lỗi có hệ thống?

### Bài tập 3 — Expected behavior

Một hồ sơ thiếu hai feature quan trọng và nhãn chưa được xác minh.

1. Có nên đặt expected label cứng cho hồ sơ này không?
2. Có thể kiểm tra hành vi nào thay thế?
3. Khi nào case đủ điều kiện trở thành golden case?

### Bài tập 4 — Tolerance

Một target có đơn vị triệu đồng. Expected prediction là 100; sai số tuyệt đối tối đa được nghiệp vụ chấp nhận là 3.

1. Khoảng prediction hợp lệ là gì?
2. Prediction 103,2 pass hay fail?
3. Vì sao không nên chọn tolerance 20 chỉ để test pass?

### Bài tập 5 — Leakage

Một nhóm oversample toàn bộ dữ liệu rồi tạo regression holdout từ dữ liệu đã oversample.

1. Rủi ro nào phát sinh?
2. Test suite nên được tạo từ nguồn nào?
3. Sampler nên chạy ở đâu trong cross-validation?

### Bài tập 6 — Promotion

Candidate cải thiện RMSE tổng 8% nhưng một scenario critical đã biết bắt đầu fail.

1. Có nên promote ngay không?
2. Cần điều tra những thành phần nào?
3. Khi nào có thể chấp nhận thay đổi expected behavior?

### Bài tập 7 — Quản lý registry

Một test cũ không còn phù hợp vì định nghĩa nhãn đã thay đổi.

1. Có nên xóa test không?
2. Cần ghi lại những thông tin gì?
3. Làm sao bảo đảm báo cáo metric cũ và mới không bị so sánh sai?

## 18. Đáp án tự đối chiếu

**Bài 1:** Đây là lỗi preprocessing/feature pipeline. Nên có unit test cho chuyển đổi timezone và integration test xác nhận feature đầu vào serving giống quy ước training. Lưu timestamp gốc, timezone, feature schema, pipeline version và ví dụ đầu vào có expected local hour.

**Bài 2:** Kiểm tra đơn vị target, outlier, phân phối target và support vùng giá trị cao. Scenario có thể là một fixture hợp lệ ở vùng target cao với expected range dựa trên nhãn đã xác minh hoặc đặc tả nghiệp vụ. Một case đơn lẻ có thể là nhiễu hoặc lỗi đo; cần nhiều mẫu và validation slice để xác nhận mẫu hình.

**Bài 3:** Không nên đặt expected label cứng khi nhãn chưa xác minh và feature thiếu thông tin. Có thể kiểm tra pipeline không crash, đánh dấu thiếu dữ liệu, trả uncertainty hoặc route sang human review theo policy. Chỉ chuyển thành golden case có nhãn cứng khi nhãn được xác minh và expected behavior có căn cứ.

**Bài 4:** Khoảng hợp lệ là [97, 103]. Prediction 103,2 fail vì vượt giới hạn 3. Tolerance 20 không phản ánh yêu cầu nghiệp vụ và có thể che giấu regression đáng kể.

**Bài 5:** Oversampling trước split có thể tạo bản sao hoặc điểm tổng hợp gần với dữ liệu holdout, khiến kết quả lạc quan. Test suite nên lấy từ nguồn holdout độc lập, giữ đúng population/thiết kế đánh giá. Sampler đặt trong imbalanced-learn Pipeline và chỉ fit trên training fold.

**Bài 6:** Không promote nếu scenario critical là guardrail bắt buộc. Kiểm tra fixture, nhãn, feature pipeline, model output, calibration và decision logic. Chỉ thay expected behavior khi định nghĩa nghiệp vụ thực sự đổi, có bằng chứng, phê duyệt, version và kế hoạch thay test liên quan.

**Bài 7:** Không xóa lịch sử. Đánh dấu test retired, ghi lý do, ngày hiệu lực, label definition cũ/mới và người phê duyệt. Báo cáo metric cần gắn phiên bản taxonomy/label definition và không so sánh trực tiếp nếu hai định nghĩa không tương đương.

## 19. Ghi nhớ

Theo dõi lỗi đã biết và regression suite giúp chuyển kinh nghiệm từ các lần mô hình thất bại thành kiểm tra có thể lặp lại:

1. **Ghi nhận trước khi sửa:** lưu input, label đã xác minh, prediction, version, thời điểm và ảnh hưởng.
2. **Phân loại nguyên nhân:** dữ liệu, nhãn, preprocessing, model, decision policy hay giới hạn bài toán.
3. **Scenario có expected behavior:** mỗi test cần ID, điều kiện, bằng chứng và tiêu chí pass/fail.
4. **Bao phủ nhiều tầng:** typical, boundary, rare, segment, temporal, data-quality và decision cases.
5. **Tolerance có căn cứ:** dựa trên đơn vị, chi phí và yêu cầu nghiệp vụ.
6. **Chống leakage:** không fit preprocessing/resampling trên test; không dùng test để tune model.
7. **Kết hợp test:** unit, integration, golden case, slice-level và end-to-end.
8. **So sánh với baseline:** output thay đổi chưa chắc là regression; đánh giá theo expected behavior và guardrail.
9. **Tái lập:** version hóa model, data, feature schema, pipeline, threshold và runtime.
10. **Vòng đời lỗi:** theo dõi từ new tới confirmed, fixed, monitored hoặc retired; giữ lịch sử và lý do.
11. **Promotion có điều kiện:** lỗi critical và guardrail quan trọng không được che bởi metric tổng thể tốt.
12. **Học từ production:** xác minh incident, tạo fixture an toàn và thêm test sau khi tái hiện được lỗi.

Một regression suite tốt không cố đóng băng mọi dự đoán của mô hình. Nó bảo vệ những hành vi quan trọng đã được xác minh, giúp phát hiện thay đổi ngoài ý muốn và tạo bằng chứng rõ ràng trước khi một phiên bản mới được triển khai.

