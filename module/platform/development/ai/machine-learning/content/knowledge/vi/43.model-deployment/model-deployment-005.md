# Kiểm tra tương đương dự đoán giữa môi trường nghiên cứu với môi trường chạy

Một mô hình được đánh giá tốt trong notebook hoặc môi trường nghiên cứu chưa chắc tạo ra cùng dự đoán khi được đóng gói và đưa vào dịch vụ. Sai khác có thể xuất hiện từ bước tiền xử lý, thứ tự đặc trưng, kiểu dữ liệu, phiên bản thư viện, cách nạp artifact, phép tính số học hoặc quy tắc chuyển score thành nhãn. Nếu không kiểm tra, nhóm có thể triển khai một hệ thống có hành vi khác với mô hình đã được phê duyệt.

**Prediction parity** (tương đương dự đoán) là việc kiểm tra đầu ra của mô hình trong môi trường chạy có phù hợp với đầu ra tham chiếu từ môi trường nghiên cứu trên cùng đầu vào hay không. Việc kiểm tra cần xem cả hợp đồng dữ liệu, score/probability, nhãn cuối cùng và các trường hợp biên. Mức tương đương phải được định nghĩa trước: có hệ thống cần khớp chính xác, có hệ thống chấp nhận sai khác số học nhỏ trong tolerance, nhưng vẫn phải bảo đảm quyết định nghiệp vụ không bị thay đổi ngoài giới hạn cho phép.

Bài học thuộc chương **Triển khai mô hình** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Kiểm tra tương đương dự đoán là bước nối kết quả nghiên cứu với hành vi thực tế của mô hình sau khi đóng gói và triển khai.

Sau bài học, bạn có thể:

- Giải thích vì sao đầu ra trong nghiên cứu có thể khác đầu ra trong serving.
- Phân biệt tương đương hợp đồng, tương đương số học và tương đương quyết định.
- Thiết kế bộ dữ liệu tham chiếu (golden set) để kiểm tra parity.
- So sánh score, probability, nhãn, thứ tự class và metadata.
- Chọn atol/rtol phù hợp với loại đầu ra.
- Nhận biết quyết định có thể đổi khi score nằm gần threshold hoặc decision boundary.
- Kiểm tra preprocessing, schema, kiểu dữ liệu, batch và single-request.
- Xây dựng kiểm thử tự động cho hai môi trường bằng Python.
- Đánh giá tác động của quantization, ONNX hoặc thay đổi runtime.
- Thiết lập kiểm tra trước triển khai, canary và giám sát sau triển khai.

## 1. Vì sao cần kiểm tra tương đương dự đoán?

Trong môi trường nghiên cứu, mô hình thường chạy cùng một pipeline đã được viết trong notebook hoặc script huấn luyện. Khi triển khai, pipeline có thể được chuyển sang một service, container, framework suy luận khác hoặc phần cứng khác.

Ví dụ, nhóm huấn luyện mô hình phân loại rủi ro bằng scikit-learn. Khi triển khai, nhóm chuyển mô hình sang ONNX để phục vụ dự đoán. Dù dùng cùng bộ trọng số, kết quả vẫn có thể khác nếu:

- Dữ liệu đầu vào được encode khác.
- Thứ tự cột đặc trưng bị thay đổi.
- Missing value được thay bằng giá trị khác.
- Một bên chuẩn hóa trước khi dự đoán, bên kia quên chuẩn hóa.
- Runtime dùng kiểu float32 thay cho float64.
- Thứ tự class trong vector probability khác.
- Ngưỡng quyết định hoặc quy tắc tie-breaking không giống nhau.
- Một runtime áp dụng calibration hoặc hậu xử lý khác.

### 1.1. Ví dụ sai khác nhỏ gây đổi quyết định

Giả sử mô hình nghiên cứu trả xác suất lớp dương là 0,5002, còn service trả 0,4998. Sai khác xác suất chỉ là 0,0004, nhưng với threshold = 0,5:

| Môi trường | Probability dương | Threshold | Nhãn |
| --- | ---: | ---: | --- |
| Nghiên cứu | 0,5002 | 0,5 | 1 |
| Serving | 0,4998 | 0,5 | 0 |

Hai probability rất gần nhau nhưng quyết định đã đổi. Vì vậy, chỉ kiểm tra nhãn cuối là chưa đủ; chỉ kiểm tra sai khác số học trung bình cũng chưa đủ. Cần xem score/probability, threshold, margin và tác động của các trường hợp đổi nhãn.

### 1.2. Mục tiêu của parity test

Parity test cần trả lời:

1. Hai môi trường nhận cùng ý nghĩa dữ liệu đầu vào?
2. Pipeline tạo đặc trưng có cùng định nghĩa và thứ tự?
3. Hai mô hình có trả score/probability tương đương trong tolerance?
4. Nhãn hoặc quyết định cuối có khớp theo quy tắc đã định?
5. Sai khác tập trung ở nhóm, kiểu dữ liệu hoặc trường hợp nào?
6. Sai khác có làm thay đổi metric, chi phí hoặc rủi ro nghiệp vụ không?

## 2. Ba lớp tương đương cần phân biệt

### 2.1. Tương đương hợp đồng (contract parity)

Hai môi trường phải hiểu dữ liệu theo cùng một hợp đồng:

- Tên trường, kiểu dữ liệu và đơn vị.
- Thứ tự hoặc mapping đặc trưng.
- Quy tắc xử lý missing, null và giá trị ngoài miền.
- Mã hóa category và mapping nhãn.
- Shape, batch dimension và quy ước tensor.
- Thứ tự class và ý nghĩa của từng score.
- Quy tắc threshold, argmax và tie-breaking.

Contract parity là điều kiện nền tảng. Nếu một vector probability có cùng shape nhưng vị trí class 0 và class 1 bị đảo, so sánh số học có thể báo sai hoặc kết luận nhầm.

### 2.2. Tương đương số học (numerical parity)

Đầu ra số của hai môi trường bằng nhau chính xác hoặc sai khác trong tolerance đã định. Tolerance phụ thuộc loại mô hình, kiểu dữ liệu, runtime và mức độ nhạy của quyết định.

Với dự đoán regression, có thể so sánh giá trị dự đoán trực tiếp. Với classification, nên so sánh logits hoặc probabilities trước khi chuyển thành nhãn.

### 2.3. Tương đương quyết định (decision parity)

Sau khi áp dụng cùng decision rule, hai môi trường phải đưa ra cùng nhãn, nhóm hành động hoặc quyết định nghiệp vụ trong phạm vi yêu cầu.

Decision parity không thay thế numerical parity. Hai score có thể khác đáng kể nhưng cùng nằm về một phía threshold; nhãn vẫn khớp dù mô hình đã thay đổi. Ngược lại, sai khác số rất nhỏ gần threshold có thể làm nhãn đổi.

### 2.4. Ma trận kiểm tra

| Lớp | Câu hỏi | Ví dụ kiểm tra |
| --- | --- | --- |
| Contract | Cùng ý nghĩa input/output? | Schema, dtype, feature order, class order |
| Numerical | Giá trị đầu ra có đủ gần? | allclose, max absolute error |
| Decision | Kết quả cuối có khớp? | Label equality, threshold, action mapping |
| Operational | Service xử lý đúng cách? | Batch, timeout, serialization, error handling |

## 3. Xác định môi trường tham chiếu và môi trường chạy

**Môi trường tham chiếu** (reference environment) là môi trường đã tạo ra kết quả được dùng làm chuẩn so sánh, thường là môi trường nghiên cứu sau khi đã khóa artifact và pipeline.

**Môi trường chạy** (serving/runtime environment) là môi trường thực sự nhận request và tạo prediction sau triển khai, có thể là Python service, container, ONNX Runtime, Java service hoặc thiết bị biên.

Để so sánh có ý nghĩa, phải khóa các thành phần:

- Cùng model artifact hoặc hai artifact được chuyển đổi có quan hệ rõ ràng.
- Cùng input sample và cùng sample ID.
- Cùng phiên bản preprocessing hoặc cùng đặc tả biến đổi.
- Cùng thứ tự class và mapping nhãn.
- Cùng threshold, calibration và hậu xử lý.
- Cùng quy tắc xử lý lỗi và missing values.

Nếu mục tiêu là kiểm tra tác động của việc chuyển đổi framework, giữ nguyên dữ liệu và cấu hình, chỉ thay runtime. Nếu đồng thời đổi model, feature pipeline và threshold, không thể quy nguyên nhân sai khác cho riêng runtime.

### 3.1. Đóng băng artifact tham chiếu

Lưu:

- Model artifact ID và checksum.
- Preprocessing artifact hoặc pipeline version.
- Class mapping và decision threshold.
- Phiên bản thư viện dùng trong nghiên cứu.
- Prediction tham chiếu trên golden set.
- Run ID hoặc evaluation ID tạo ra các prediction đó.

Không dùng một notebook đang thay đổi làm chuẩn tham chiếu. Hãy tạo artifact và prediction reference bất biến trước khi bắt đầu parity test.

### 3.2. Tách kiểm tra chuyển đổi khỏi kiểm tra cập nhật mô hình

Hai câu hỏi khác nhau:

- **Conversion parity:** cùng một mô hình được xuất sang định dạng/runtime khác có giữ được hành vi dự đoán không?
- **Model version parity:** mô hình mới có hành vi phù hợp với mô hình cũ hoặc tiêu chuẩn nghiệp vụ không?

Conversion parity thường yêu cầu so sánh score sát hơn. Model version parity có thể chấp nhận thay đổi dự đoán nếu thay đổi đó đã được đánh giá và phê duyệt theo metric, dữ liệu và tiêu chí nghiệp vụ.

## 4. Xây dựng hợp đồng dự đoán

Hợp đồng dự đoán (prediction contract) mô tả chính xác service nhận gì và trả gì. Hợp đồng phải đủ rõ để hai môi trường diễn giải cùng một request theo cùng cách.

### 4.1. Hợp đồng đầu vào

Ghi rõ:

- Tên trường và kiểu dữ liệu.
- Trường bắt buộc, trường tùy chọn và giá trị mặc định.
- Đơn vị đo, timezone và định dạng ngày giờ.
- Miền giá trị hợp lệ và cách xử lý giá trị ngoài miền.
- Quy tắc null, NaN, chuỗi rỗng và giá trị thiếu.
- Quy tắc category chưa từng xuất hiện.
- Thứ tự đặc trưng nếu đầu vào là vector hoặc tensor.
- Quy tắc chuẩn hóa, clipping, encoding và biến đổi.

Ví dụ, trường age có thể được gửi dưới dạng số nguyên năm tuổi. Nếu một môi trường hiểu age theo tháng hoặc chuyển chuỗi rỗng thành 0 trong khi môi trường kia xem là missing, hai hệ thống không còn nhận cùng ý nghĩa dữ liệu.

### 4.2. Hợp đồng đầu ra

Ghi rõ:

- Tên và thứ tự class.
- Score là logit, decision function, probability hay nhãn.
- Shape và dtype.
- Probability có được hiệu chỉnh hay chưa.
- Threshold cho từng class hoặc từng nhóm nếu có.
- Quy tắc argmax và xử lý trường hợp bằng điểm.
- Cách ánh xạ nhãn nội bộ thành response API.
- Định dạng lỗi khi đầu vào không hợp lệ.

Không đặt tên trường chung chung như score nếu không ghi rõ ý nghĩa. Score = 2,4 có thể là logit, nhưng không phải probability 240%.

### 4.3. Phiên bản hợp đồng

Mỗi thay đổi có thể ảnh hưởng tới cách diễn giải request hoặc response nên có schema version. Khi thêm trường tùy chọn tương thích ngược, ghi rõ default. Khi đổi tên, đơn vị hoặc thứ tự class, coi đó là thay đổi contract cần kiểm thử và phát hành có kiểm soát.

## 5. Kiểm tra preprocessing và feature parity

Trong nhiều hệ thống, sai khác lớn nhất không nằm ở thuật toán mô hình mà ở dữ liệu trước khi mô hình nhận đầu vào.

### 5.1. Kiểm tra thứ tự và tên đặc trưng

Giả sử mô hình được huấn luyện với thứ tự:

~~~text
[income, age, debt_ratio]
~~~

Serving tạo vector:

~~~text
[age, income, debt_ratio]
~~~

Shape vẫn là 3, dtype vẫn là float, nhưng mô hình nhận sai ý nghĩa của hai cột đầu. Đây là lỗi contract/preprocessing nghiêm trọng và có thể không tạo exception.

Nên lưu feature schema cùng model artifact và kiểm tra:

- Danh sách feature name.
- Thứ tự feature.
- Kiểu dữ liệu và đơn vị.
- Mapping category.
- Quy tắc missing và unknown category.
- Phiên bản feature transformation.

### 5.2. Fit và transform phải cùng ngữ nghĩa

Các transformer đã fit trong nghiên cứu phải được lưu cùng pipeline hoặc được triển khai với tham số tương đương. Không tự fit lại scaler, imputer hoặc encoder trên dữ liệu serving.

Ví dụ StandardScaler dùng mean và standard deviation học từ train. Nếu service tính lại mean/std theo từng request hoặc theo batch, cùng một mẫu có thể nhận đặc trưng khác tùy request đến cùng batch nào.

### 5.3. Kiểm tra phép biến đổi có thứ tự

Một pipeline có thể gồm:

1. Validate schema.
2. Xử lý missing.
3. Encode category.
4. Scale số liên tục.
5. Chọn hoặc sắp xếp feature.
6. Gọi model.
7. Calibration và decision rule.

Thứ tự bước có thể làm thay đổi kết quả. Hãy so sánh intermediate representation ở từng bước để xác định sai khác bắt đầu ở đâu, thay vì chỉ xem đầu ra cuối cùng.

### 5.4. Trường hợp biên của dữ liệu

Golden set nên có các trường hợp:

- Missing value ở từng trường quan trọng.
- Giá trị nhỏ nhất/lớn nhất hợp lệ.
- Giá trị ngoài miền hoặc unknown category.
- Chuỗi Unicode, dấu tiếng Việt và ký tự đặc biệt.
- Timestamp sát ranh giới ngày, timezone hoặc daylight saving nếu có.
- Giá trị rất lớn/nhỏ và số âm nếu miền cho phép.
- Batch có một mẫu và batch có nhiều mẫu.
- Mẫu trùng lặp và request lặp lại.

Không tự đưa dữ liệu sai hợp đồng vào nhóm expected-success. Hãy tách test đầu vào hợp lệ và test xác minh hệ thống từ chối đầu vào không hợp lệ theo cùng một quy tắc.

## 6. Sai khác số học giữa các runtime

Máy tính biểu diễn số thực với độ chính xác hữu hạn. Hai runtime có thể dùng kiểu dữ liệu, thứ tự phép toán hoặc thư viện toán học khác nhau.

### 6.1. Float32 và float64

Float32 dùng ít bit hơn float64, thường tiết kiệm bộ nhớ và tăng tốc trên một số phần cứng nhưng có sai số làm tròn lớn hơn. Nếu mô hình nghiên cứu dùng float64 và runtime dùng float32, không nên mặc định kết quả phải khớp từng bit.

### 6.2. Thứ tự phép toán

Phép cộng số thực không có tính kết hợp chính xác:

$$
(a+b)+c \ne a+(b+c)
$$

trong một số trường hợp do làm tròn. Tính toán song song, kernel GPU và các thư viện BLAS có thể thay đổi thứ tự tích lũy.

### 6.3. Logits và probabilities

Với classification, nên so sánh logits hoặc score trước softmax nếu cả hai môi trường có thể cung cấp chúng. Softmax biến đổi vector score thành xác suất và có thể khuếch đại hoặc làm nhỏ sai khác tùy phân phối score.

Nếu chỉ có probability, vẫn có thể so sánh, nhưng cần xác nhận cả hai bên dùng cùng class order và cùng quy tắc calibration.

### 6.4. Kiểm tra tính hợp lệ của probability

Đối với xác suất phân loại:

- Mỗi giá trị hữu hạn và nằm trong [0, 1] trong tolerance cho phép.
- Tổng xác suất mỗi mẫu xấp xỉ 1 nếu mô hình trả phân phối đầy đủ.
- Thứ tự class khớp với class mapping.
- Không có NaN hoặc infinity.

Một vector có tổng bằng 1 nhưng bị đảo thứ tự class vẫn sai về ngữ nghĩa.

## 7. Chọn tolerance cho so sánh số

Không nên chọn tolerance tùy ý sau khi đã thấy kết quả. Hãy xác định trước dựa trên loại mô hình, dtype, runtime, mức sai số chấp nhận được và độ nhạy của quyết định.

### 7.1. Absolute và relative tolerance

Một phần tử được xem là đủ gần nếu:

$$
|y_{runtime}-y_{reference}|
\le atol+rtol\cdot|y_{reference}|.
$$

Trong đó:

- atol (absolute tolerance) kiểm soát sai khác tuyệt đối, hữu ích khi giá trị gần 0.
- rtol (relative tolerance) kiểm soát sai khác theo tỷ lệ độ lớn của giá trị tham chiếu.

Ví dụ, với reference = 100, atol = 0,00001 và rtol = 0,0001, sai khác cho phép xấp xỉ 0,01001. Với reference = 0, rtol không đóng góp; chỉ atol quyết định.

### 7.2. Không có một tolerance chung cho mọi mô hình

Tolerance cho xác suất thường khác tolerance cho logit, regression output hoặc embedding. Với mô hình lượng tử hóa, sai khác có thể lớn hơn mô hình float32. Với hệ thống tính tiền hoặc điều khiển, một sai khác nhỏ cũng có thể quan trọng do đơn vị hoặc ngưỡng nghiệp vụ.

Hãy ghi atol, rtol, dtype, runtime và lý do chọn chúng trong test configuration. Nếu không thể chứng minh một tolerance phù hợp, cần phân tích thêm trước khi cho phép triển khai.

### 7.3. Metric sai khác cần báo cáo

Không chỉ báo pass/fail. Nên ghi:

- Maximum absolute error.
- Mean absolute error.
- Root mean squared error nếu phù hợp.
- Maximum relative error, với quy ước mẫu số gần 0.
- Số phần tử vượt tolerance.
- Số mẫu có predicted label thay đổi.
- Mức thay đổi top-1/top-k và margin.

Trung bình sai số nhỏ có thể che một vài outlier rất lớn; maximum error và số mẫu vượt tolerance giúp nhìn rõ phần đuôi.

## 8. Threshold, margin và quyết định đổi nhãn

Với binary classification, giả sử positive khi probability \(p\ge t\). Margin tới threshold là:

$$
m=|p-t|.
$$

Nếu sai khác probability lớn nhất giữa hai môi trường là \(\epsilon\), các mẫu có margin lớn hơn \(\epsilon\) khó bị đổi nhãn chỉ do sai khác đó. Các mẫu có margin nhỏ hơn hoặc bằng \(\epsilon\) cần được kiểm tra riêng.

Đây là điều kiện sàng lọc, không thay thế kiểm tra decision parity trực tiếp. Sai khác theo từng mẫu có thể không đạt mức cực đại trên mọi mẫu và threshold có thể khác giữa các nhóm.

### 8.1. Ví dụ

Threshold = 0,5 và sai khác tuyệt đối tối đa = 0,002:

| Reference probability | Margin | Có thể đổi nhãn do sai khác tối đa 0,002? |
| ---: | ---: | --- |
| 0,80 | 0,30 | Khó đổi |
| 0,53 | 0,03 | Khó đổi |
| 0,501 | 0,001 | Có thể đổi |
| 0,499 | 0,001 | Có thể đổi |

Nếu mô hình phục vụ quyết định quan trọng, cần báo số mẫu gần threshold và kiểm tra chúng theo quy trình nghiệp vụ.

### 8.2. Multiclass decision boundary

Với nhiều lớp, dự đoán là lớp có score lớn nhất. Margin có thể định nghĩa là chênh lệch giữa score cao nhất và score đứng thứ hai:

$$
m_i=s_{i,(1)}-s_{i,(2)}.
$$

Nếu sai khác score giữa hai môi trường có thể lớn hơn margin, top-1 class có thể thay đổi. Nên kiểm tra top-1 agreement, top-k agreement và margin distribution.

### 8.3. Calibration và threshold

Nếu một môi trường có calibration còn môi trường kia không, probability có thể khác dù ranking gần như giữ nguyên. Cần xác định parity cần so sánh trước hay sau calibration. Threshold phải được lưu cùng artifact hoặc manifest đánh giá; không tự chọn lại threshold trong serving nếu chưa có bước phê duyệt.

## 9. Thiết kế golden set

Golden set là tập đầu vào cố định cùng đầu ra tham chiếu đã được lưu để kiểm tra các phiên bản model, preprocessing hoặc runtime. Nó không nhất thiết là toàn bộ test set; đây là bộ kiểm tra có chủ đích để phát hiện thay đổi hành vi.

### 9.1. Thành phần của golden set

Mỗi bản ghi nên có:

- Sample ID ổn định hoặc mã giả danh.
- Input đã chuẩn hóa theo schema serving.
- Expected reference score/probability.
- Expected label hoặc decision.
- Phiên bản model/preprocessing tạo ra kết quả tham chiếu.
- Nhóm hoặc tag tình huống để phân tích.

Golden set cần được lưu bất biến và có checksum. Nếu thay đổi expected output, phải tạo phiên bản mới, ghi lý do, người phê duyệt và run tạo ra kết quả tham chiếu.

### 9.2. Chọn mẫu có chủ đích

Golden set nên bao gồm:

1. Mẫu phổ biến đại diện cho lưu lượng thường ngày.
2. Mẫu gần decision boundary hoặc threshold.
3. Mẫu có missing value hợp lệ.
4. Mẫu thuộc từng class và nhóm quan trọng.
5. Mẫu biên trong miền giá trị.
6. Mẫu có category hiếm hoặc unknown category nếu hợp đồng cho phép.
7. Mẫu có đầu vào dài/ngắn, batch nhỏ/lớn.
8. Mẫu dễ gây lỗi serialization, Unicode hoặc timezone.

Không nên chỉ chọn các mẫu mà mô hình dự đoán dễ và ổn định. Golden set có mục tiêu kiểm tra hành vi, bao gồm cả những trường hợp nhạy cảm.

### 9.3. Golden set khác test set

Test set dùng để ước lượng khả năng tổng quát hóa trên dữ liệu chưa dùng chọn mô hình. Golden set dùng để kiểm tra tính nhất quán giữa các phiên bản hoặc môi trường trên những trường hợp đã xác định.

Golden set có thể được xem nhiều lần trong quá trình phát triển, vì vậy không nên dùng nó làm bằng chứng duy nhất cho hiệu năng tổng quát. Giữ một test/holdout độc lập để đánh giá chất lượng mô hình.

### 9.4. Bảo vệ dữ liệu golden set

Nếu đầu vào chứa dữ liệu cá nhân hoặc bí mật nghiệp vụ, lưu trong kho có kiểm soát, dùng mã giả danh, giới hạn người truy cập và không đưa bản ghi nhạy cảm vào log. Golden set không phải lý do để sao chép dữ liệu production ra môi trường phát triển không an toàn.

## 10. Tự động hóa so sánh đầu ra bằng Python

Ví dụ sau so sánh hai ma trận score hoặc probability có cùng shape. Hàm báo cáo sai khác tuyệt đối lớn nhất, trung bình và số phần tử vượt tolerance.

### 10.1. Hàm so sánh số

~~~python
import numpy as np


def compare_numeric_outputs(
    reference,
    runtime,
    atol=1e-6,
    rtol=1e-5,
):
    ref = np.asarray(reference, dtype=np.float64)
    got = np.asarray(runtime, dtype=np.float64)

    if ref.shape != got.shape:
        raise ValueError(
            f"Shape mismatch: reference={ref.shape}, runtime={got.shape}"
        )
    if ref.size == 0:
        raise ValueError("Output không được rỗng")
    if not np.isfinite(ref).all() or not np.isfinite(got).all():
        raise ValueError("Output chứa NaN hoặc infinity")
    if (
        not np.isfinite(atol)
        or not np.isfinite(rtol)
        or atol < 0
        or rtol < 0
    ):
        raise ValueError("atol và rtol phải hữu hạn và không âm")

    abs_error = np.abs(got - ref)
    allowed = atol + rtol * np.abs(ref)
    passed = abs_error <= allowed

    denominator = np.maximum(
        np.abs(ref),
        max(atol, np.finfo(np.float64).tiny),
    )
    relative_error = abs_error / denominator

    return {
        "passed": bool(passed.all()),
        "max_absolute_error": float(abs_error.max()),
        "mean_absolute_error": float(abs_error.mean()),
        "max_relative_error": float(relative_error.max()),
        "elements_checked": int(ref.size),
        "elements_over_tolerance": int((~passed).sum()),
    }


reference_scores = np.array([
    [0.80, 0.20],
    [0.5002, 0.4998],
])
runtime_scores = np.array([
    [0.8000002, 0.1999998],
    [0.4998, 0.5002],
])

report = compare_numeric_outputs(
    reference_scores,
    runtime_scores,
    atol=1e-5,
    rtol=1e-4,
)
print(report)
~~~

Hàm trên so sánh phần tử theo công thức atol + rtol × abs(reference). Chuyển về float64 để tính sai khác giúp tránh một số sai số cộng dồn trong phép tính báo cáo, nhưng không làm mất sai số đã có trong output float32 ban đầu.

### 10.2. Kiểm tra probability và decision parity

~~~python
import numpy as np


def validate_probability_matrix(probabilities, probability_atol=1e-6):
    values = np.asarray(probabilities, dtype=np.float64)
    if not np.isfinite(probability_atol) or probability_atol < 0:
        raise ValueError("probability_atol phải hữu hạn và không âm")
    if values.ndim != 2 or values.shape[0] == 0:
        raise ValueError("Probability phải là ma trận 2 chiều không rỗng")
    if not np.isfinite(values).all():
        raise ValueError("Probability chứa NaN hoặc infinity")
    if (
        (values < -probability_atol).any()
        or (values > 1 + probability_atol).any()
    ):
        raise ValueError("Probability nằm ngoài [0, 1]")
    if not np.allclose(
        values.sum(axis=1),
        1.0,
        atol=probability_atol,
        rtol=0.0,
    ):
        raise ValueError("Tổng probability mỗi mẫu không gần 1")
    return values


def compare_classification_predictions(
    sample_ids_reference,
    sample_ids_runtime,
    class_order_reference,
    class_order_runtime,
    probabilities_reference,
    probabilities_runtime,
    atol=1e-6,
    rtol=1e-5,
    probability_atol=1e-6,
):
    ids_ref = list(sample_ids_reference)
    ids_run = list(sample_ids_runtime)
    if ids_ref != ids_run:
        raise ValueError("Sample ID hoặc thứ tự mẫu không khớp")
    if len(set(ids_ref)) != len(ids_ref):
        raise ValueError("Sample ID phải duy nhất")
    if list(class_order_reference) != list(class_order_runtime):
        raise ValueError("Thứ tự class không khớp")
    if len(set(class_order_reference)) != len(class_order_reference):
        raise ValueError("Class label phải duy nhất")

    ref = validate_probability_matrix(
        probabilities_reference,
        probability_atol=probability_atol,
    )
    got = validate_probability_matrix(
        probabilities_runtime,
        probability_atol=probability_atol,
    )
    if ref.shape != got.shape:
        raise ValueError("Shape probability không khớp")
    if ref.shape[0] != len(ids_ref):
        raise ValueError("Số hàng probability không khớp sample ID")
    if ref.shape[1] != len(class_order_reference):
        raise ValueError("Số cột probability không khớp class order")

    numeric = compare_numeric_outputs(
        ref,
        got,
        atol=atol,
        rtol=rtol,
    )
    labels_ref = np.argmax(ref, axis=1)
    labels_run = np.argmax(got, axis=1)
    label_mismatches = labels_ref != labels_run

    return {
        "numeric": numeric,
        "decision_agreement": float((~label_mismatches).mean()),
        "decision_mismatches": int(label_mismatches.sum()),
        "mismatch_sample_ids": [
            ids_ref[i] for i in np.flatnonzero(label_mismatches)
        ],
    }
~~~

Trong code, class order và sample ID được kiểm tra trước khi so sánh số. Điều này tránh việc hai ma trận có cùng shape nhưng hàng hoặc cột mang ý nghĩa khác nhau. Hàm dùng argmax với tie-breaking theo vị trí đầu tiên; nếu serving dùng quy tắc khác, cần triển khai cùng decision rule thay vì mặc định dùng hàm này.

Hàm validate_probability_matrix giả định bài toán multiclass single-label với vector probability có tổng mỗi hàng gần 1. Với multilabel classification, mỗi class có probability riêng và tổng hàng không cần bằng 1; khi đó chỉ kiểm tra từng giá trị hữu hạn trong [0, 1] và dùng decision rule riêng cho từng class. probability_atol kiểm tra miền và tổng probability; atol/rtol trong hàm so sánh kiểm soát sai khác giữa hai runtime, nên hai loại tolerance có thể được cấu hình độc lập.

### 10.3. Kiểm tra threshold cho binary classification

~~~python
import numpy as np


def binary_decisions(probability_positive, threshold):
    scores = np.asarray(probability_positive, dtype=np.float64)
    if scores.size == 0:
        raise ValueError("Probability không được rỗng")
    if not np.isfinite(scores).all():
        raise ValueError("Score chứa NaN hoặc infinity")
    if (scores < 0).any() or (scores > 1).any():
        raise ValueError("Probability phải nằm trong [0, 1]")
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold phải nằm trong [0, 1]")
    return (scores >= threshold).astype(np.int64)


reference_labels = binary_decisions(
    reference_scores[:, 1],
    threshold=0.5,
)
runtime_labels = binary_decisions(
    runtime_scores[:, 1],
    threshold=0.5,
)

print("Decision agreement:", np.mean(
    reference_labels == runtime_labels
))
~~~

Đoạn code minh họa cần probability của positive class ở đúng cột. Trong hệ thống thực tế, hãy lấy cột theo class label đã khai báo, không mặc định class dương luôn ở index 1.

## 11. Kiểm tra batch, request đơn và serialization

Một service có thể xử lý nhiều mẫu trong một batch để tăng throughput. Kết quả của một mẫu không nên thay đổi chỉ vì nó được gửi một mình hay đi cùng các mẫu khác, trừ khi mô hình được thiết kế rõ ràng cho xử lý theo batch hoặc theo ngữ cảnh.

### 11.1. Batch parity

Với từng mẫu x, kiểm tra:

$$
f([x_1,x_2,\ldots,x_n])_i
\approx f([x_i]).
$$

Điều này phát hiện các lỗi như:

- Chuẩn hóa được tính lại theo batch thay vì dùng tham số đã fit.
- Padding hoặc truncation phụ thuộc batch.
- State của service bị giữ lại giữa các request.
- Lỗi ghép kết quả với sample ID khi request được xử lý song song.
- Code vô tình dùng batch dimension sai.

### 11.2. Ví dụ kiểm tra batch và single

~~~python
import numpy as np


def assert_batch_single_parity(predict, inputs, atol=1e-6, rtol=1e-5):
    if len(inputs) == 0:
        raise ValueError("Batch không được rỗng")
    batch_output = np.asarray(predict(inputs))
    single_outputs = [
        np.asarray(predict([item]))[0]
        for item in inputs
    ]
    single_output = np.stack(single_outputs, axis=0)

    report = compare_numeric_outputs(
        batch_output,
        single_output,
        atol=atol,
        rtol=rtol,
    )
    if not report["passed"]:
        raise AssertionError(
            f"Batch/single parity failed: {report}"
        )
    return report
~~~

Hàm giả định predict nhận một danh sách mẫu và trả kết quả có batch dimension đầu tiên. Nếu API dùng tensor, request object hoặc response JSON, hãy viết adapter để chuẩn hóa về cùng định dạng trước khi so sánh.

### 11.3. Serialization và deserialization

Kiểm tra dữ liệu trước và sau khi serialize:

- Số nguyên có bị chuyển thành float hoặc ngược lại?
- Null có bị chuyển thành chuỗi None, null hoặc giá trị mặc định?
- Timestamp có giữ timezone và độ chính xác?
- Unicode có bị normalize hoặc mất ký tự?
- Float có bị làm tròn khi chuyển qua JSON?
- Thứ tự trường có được ánh xạ đúng?
- Tensor có bị transpose hoặc flatten sai?

JSON không có kiểu NaN/Infinity chuẩn theo JSON specification. Nếu dữ liệu có giá trị này, phải quy định cách từ chối hoặc mã hóa riêng; không để mỗi runtime xử lý tùy ý.

### 11.4. Kiểm tra thứ tự request và tính độc lập

Nếu service xử lý bất đồng bộ, cần xác nhận response được ghép với đúng request ID. Gửi cùng một mẫu nhiều lần để kiểm tra tính ổn định, đồng thời gửi các mẫu theo thứ tự khác nhau để phát hiện state rò rỉ giữa request.

Nếu mô hình có state theo phiên hoặc xử lý chuỗi, không yêu cầu cùng kết quả khi đảo thứ tự dữ liệu. Khi đó, contract phải xác định state, thứ tự thời gian và ranh giới phiên rõ ràng.

## 12. Chuyển đổi định dạng và tối ưu hóa mô hình

Triển khai có thể chuyển mô hình sang ONNX, TensorRT, TorchScript hoặc định dạng khác; cũng có thể dùng quantization, pruning, compilation hoặc batching. Mỗi phép chuyển đổi cần được xem như một thay đổi có nguy cơ ảnh hưởng tới prediction.

### 12.1. ONNX hoặc runtime khác

Khi export:

- Ghi phiên bản exporter và opset.
- Ghi input/output names, shapes và dtypes.
- Xác nhận dynamic axes hoặc batch dimension.
- Xác nhận thứ tự class và output semantics.
- Chạy golden set qua cả model gốc và model đã export.
- Kiểm tra các operator được runtime hỗ trợ.

Không giả định model file export tương đương chỉ vì export thành công hoặc runtime load được.

### 12.2. Quantization

Quantization giảm độ chính xác biểu diễn số, ví dụ từ float32 xuống int8. Nó có thể giảm kích thước và tăng tốc, nhưng tạo sai khác score và có thể làm đổi quyết định ở mẫu gần boundary.

Kiểm tra:

- Tolerance score đã định trước.
- Decision agreement và số mẫu đổi nhãn.
- Metric tổng thể và metric theo nhóm.
- Các mẫu có margin nhỏ.
- Latency, throughput và memory trong điều kiện tương đương.

Quantization cần được đánh giá như một biến thể mô hình có hành vi riêng. Nếu sai khác vượt ngưỡng đã phê duyệt, không được chỉ nới tolerance để làm test pass.

### 12.3. Pruning và compilation

Pruning thay đổi cấu trúc hoặc trọng số; compilation có thể thay đổi thứ tự phép toán và kernel. Dù mục tiêu là tối ưu hiệu năng, cần chạy lại parity test trên golden set và đánh giá holdout phù hợp.

### 12.4. Hậu xử lý

Một số hệ thống thêm calibration, threshold theo nhóm, smoothing hoặc business rules sau model. Hãy kiểm tra riêng:

1. Model score trước hậu xử lý.
2. Score sau calibration.
3. Nhãn sau threshold.
4. Hành động cuối cùng sau business rule.

Việc này giúp xác định sai khác bắt đầu ở mô hình hay ở lớp quyết định.

## 13. Kiểm thử tự động và ngưỡng chấp nhận

Parity test nên chạy tự động trong quy trình build hoặc release. Không nên chỉ dựa vào việc một kỹ sư chạy notebook và nhìn vài dòng output.

### 13.1. Ví dụ pytest

~~~python
import numpy as np
import pytest


ATOL = 1e-5
RTOL = 1e-4


def test_runtime_matches_reference(golden_inputs):
    reference = reference_predict(golden_inputs)
    runtime = serving_predict(golden_inputs)

    report = compare_numeric_outputs(
        reference,
        runtime,
        atol=ATOL,
        rtol=RTOL,
    )

    assert report["passed"], report


def test_decisions_match(
    golden_inputs,
    class_order_reference,
    class_order_runtime,
):
    assert class_order_reference == class_order_runtime
    reference = reference_predict_proba(golden_inputs)
    runtime = serving_predict_proba(golden_inputs)

    labels_ref = np.argmax(reference, axis=1)
    labels_runtime = np.argmax(runtime, axis=1)

    assert np.array_equal(labels_ref, labels_runtime)


def test_invalid_input_is_rejected():
    with pytest.raises(ValueError):
        serving_predict([{"age": "not-a-number"}])
~~~

Các hàm reference_predict, serving_predict và golden_inputs là adapter/fixture của dự án. Test invalid input phải khớp với hợp đồng API; nếu service trả HTTP 400, adapter có thể kiểm tra status code và error schema thay vì yêu cầu ValueError.

### 13.2. Tolerance và ngưỡng quyết định là hai thứ khác nhau

Atol/rtol kiểm soát sai khác số học giữa hai output. Decision threshold quyết định khi nào score được chuyển thành nhãn. Không dùng tolerance để thay đổi threshold và không dùng tỷ lệ nhãn khớp để thay thế kiểm tra score.

### 13.3. Tiêu chí pass nên được định nghĩa trước

Một chính sách có thể yêu cầu:

- Contract/schema: 100% trường bắt buộc khớp.
- Output shape và class order: khớp chính xác.
- Probability: không NaN/Inf, nằm trong miền hợp lệ, tổng hàng gần 1.
- Numerical parity: mọi phần tử hoặc một tỷ lệ đã định nằm trong atol/rtol.
- Decision parity: 100% với hệ thống yêu cầu quyết định tuyệt đối; hoặc có ngưỡng sai khác được phê duyệt rõ ràng cho hệ thống chấp nhận xấp xỉ.
- Critical cases: không có sai khác ở các tình huống rủi ro cao đã định.

Không có bộ ngưỡng chung cho mọi hệ thống. Ngưỡng cần dựa trên hậu quả của sai số, yêu cầu pháp lý/nghiệp vụ và đặc tính của mô hình.

### 13.4. Không chỉ dùng một golden set nhỏ

Golden set giúp phát hiện hồi quy nhanh, nhưng không thay thế tập đánh giá đại diện. Nên kết hợp:

- Unit tests cho từng bước preprocessing.
- Golden parity tests cho đầu ra cố định.
- Holdout evaluation cho metric tổng quát.
- Stress tests cho input size và tải.
- Tests theo nhóm và các trường hợp hiếm.

## 14. Đọc và phân tích sai khác

Khi parity test thất bại, hãy xác định tầng đầu tiên có sai khác. So sánh theo chuỗi:

1. Request thô và parsed input.
2. Validated/canonical input.
3. Intermediate features sau từng bước preprocessing.
4. Model raw output (logits/score).
5. Probability sau calibration.
6. Predicted label.
7. API response và business action.

### 14.1. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Chỉ một vài feature khác | Encoding, missing, rounding hoặc timezone | So sánh intermediate features |
| Toàn bộ score lệch có hệ thống | Scale/normalization hoặc model artifact khác | Kiểm tra transformer và checksum |
| Shape đúng nhưng class sai | Class order hoặc label mapping | So sánh class metadata |
| Probability gần nhau nhưng label khác | Threshold hoặc margin nhỏ | Kiểm tra threshold và boundary cases |
| Chỉ batch lớn bị sai | Padding, batching hoặc concurrency | So sánh batch/single và request ID |
| Kết quả thay đổi giữa request giống nhau | State rò rỉ, randomness hoặc nondeterminism | Lặp request và kiểm tra state/seed |
| Chỉ runtime tối ưu bị lệch | Quantization, compiler hoặc unsupported operator | So sánh raw outputs từng bước |
| Prediction giống nhưng response khác | Serialization hoặc API mapping | Kiểm tra response schema |

### 14.2. Phân tích theo nhóm và theo độ khó

Không chỉ tính một tỷ lệ parity chung. Chia sai khác theo:

- Class hoặc nhóm nghiệp vụ.
- Nhóm dữ liệu và thiết bị.
- Nhóm score/margin.
- Missing/unknown category.
- Kích thước input và batch.
- Thời điểm hoặc phiên bản request.

Một tỷ lệ mismatch 0,1% có thể không chấp nhận được nếu toàn bộ mismatch rơi vào nhóm rủi ro cao.

### 14.3. Tách sai khác mô hình khỏi sai khác vận hành

Nếu raw score đã khác, kiểm tra input features và model runtime. Nếu raw score giống nhưng response khác, kiểm tra calibration, threshold, mapping class, serialization và business rules. Nếu score và response giống nhưng lỗi request tăng, đó là vấn đề operational parity như timeout, memory, concurrency hoặc error handling.

## 15. Triển khai an toàn sau khi parity test

Parity pass là điều kiện cần, nhưng không chứng minh mô hình tốt trên toàn bộ dữ liệu production hoặc service đủ nhanh. Trước khi mở rộng lưu lượng, cần đánh giá chất lượng và vận hành riêng.

### 15.1. Shadow deployment

Trong shadow mode, request production được gửi tới mô hình mới để ghi nhận dự đoán nhưng response vẫn do mô hình hiện tại phục vụ. So sánh:

- Tỷ lệ request xử lý thành công.
- Score/label disagreement.
- Latency, throughput và tài nguyên.
- Nhóm hoặc loại request có mismatch.

Không dùng shadow prediction để tự động thực hiện hành động có tác động nếu chưa được phê duyệt.

### 15.2. Canary release

Sau khi parity và kiểm thử vận hành đạt yêu cầu, có thể chuyển một phần lưu lượng sang phiên bản mới. Tăng dần tỷ lệ theo các cổng kiểm tra:

- Error rate và timeout.
- Latency p50/p95/p99.
- CPU/GPU/memory.
- Prediction distribution và mismatch.
- Metric có nhãn khi nhãn đã được xác nhận.
- Metric theo nhóm quan trọng.

Định nghĩa rollback condition trước khi phát hành. Nếu vượt ngưỡng, quay lại artifact đã biết hoạt động đúng và điều tra nguyên nhân.

### 15.3. Theo dõi sau triển khai

Serving logs nên có model version, schema version, runtime version, request ID và timestamp. Không ghi dữ liệu nhạy cảm hoặc payload thô nếu không có mục đích và quyền phù hợp.

Khi có nhãn thật, đánh giá lại metric và phân phối sai số. Prediction parity với môi trường nghiên cứu không thay thế giám sát data drift, concept drift, calibration hoặc chất lượng mô hình trên dữ liệu mới.

## 16. Quy trình kiểm tra tương đương dự đoán

1. **Xác định phạm vi:** conversion parity hay model version parity; xác định output cần khớp.
2. **Khóa tham chiếu:** model artifact, preprocessing, class mapping, threshold và run ID.
3. **Định nghĩa contract:** input schema, dtype, đơn vị, missing policy, output schema và error behavior.
4. **Tạo golden set:** gồm mẫu phổ biến, mẫu biên, nhóm quan trọng và mẫu gần decision boundary.
5. **Chạy hai môi trường:** cùng sample ID, cùng thứ tự, cùng artifact logic và cùng decision rule.
6. **Kiểm tra contract:** schema, feature order, class order, shape và dtype.
7. **So sánh số:** score/probability với atol/rtol được định trước; báo max/mean error và outlier.
8. **So sánh quyết định:** label agreement, threshold flips, top-k agreement và margin.
9. **Phân tích sai khác:** theo preprocessing step, class, nhóm, batch và loại input.
10. **Đánh giá tác động:** metric trên holdout, nhóm rủi ro, latency và tài nguyên.
11. **Tự động hóa:** đưa parity test vào CI/release gate và lưu báo cáo.
12. **Rollout có kiểm soát:** shadow, canary, rollback và giám sát sau phát hành.

### 16.1. Checklist trước khi cho phép triển khai

- Reference artifact và serving artifact có định danh rõ?
- Cùng sample ID và thứ tự mẫu được dùng ở cả hai môi trường?
- Input/output schema, dtype, units và class order khớp?
- Preprocessing và feature order đã được kiểm tra?
- Missing, null, unknown category và boundary values đã được kiểm tra?
- Score/probability không có NaN/Inf và nằm trong miền hợp lệ?
- atol/rtol đã được chọn trước và có lý do?
- Numerical error và số phần tử vượt tolerance đã được báo?
- Decision agreement và số mẫu đổi nhãn đã được báo?
- Các mẫu gần threshold/decision boundary đã được phân tích?
- Batch, single request, serialization và concurrency đã được kiểm tra?
- Quantization/export/compilation đã có parity evaluation riêng?
- Holdout metric và metric theo nhóm không suy giảm ngoài giới hạn?
- Latency, throughput, memory và error rate đạt yêu cầu?
- Shadow/canary và rollback condition đã được chuẩn bị?

## 17. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Ba lớp parity.** Phân biệt contract parity, numerical parity và decision parity. Nêu một ví dụ khi score gần nhau nhưng decision khác.

**Bài 2 — Threshold.** Reference probability = 0,5002 và serving probability = 0,4998, threshold = 0,5. Tính sai khác tuyệt đối và cho biết nhãn có khớp không.

**Bài 3 — Tolerance.** Với reference = 100, atol = 0,00001 và rtol = 0,0001, sai khác tuyệt đối tối đa theo công thức là bao nhiêu?

**Bài 4 — Feature order.** Vì sao hai vector cùng shape nhưng đảo thứ tự feature vẫn có thể tạo dự đoán sai?

**Bài 5 — Golden set.** Nêu ít nhất năm loại mẫu nên có trong golden set. Vì sao golden set không thay thế test set?

**Bài 6 — Batch parity.** Một mẫu cho probability 0,7 khi gửi riêng nhưng 0,6 khi gửi cùng batch. Nêu ba nguyên nhân cần kiểm tra.

**Bài 7 — Quantization.** Vì sao không nên chỉ kiểm tra accuracy tổng thể sau quantization?

**Bài 8 — Chẩn đoán.** Nếu raw score giống nhau nhưng API response khác, nên kiểm tra những tầng nào?

**Bài 9 — Rollout.** Nêu vai trò của shadow deployment và canary release sau khi parity test đạt.

### Tự đối chiếu đáp án

1. Contract parity bảo đảm hai bên hiểu cùng input/output; numerical parity so sánh giá trị score; decision parity so sánh nhãn/hành động cuối. Ví dụ 0,5002 và 0,4998 khác 0,0004 nhưng nằm hai phía threshold 0,5 nên nhãn khác.
2. Sai khác tuyệt đối = \(|0,5002-0,4998|=0,0004\). Reference cho nhãn 1, serving cho nhãn 0; decision không khớp.
3. \(atol+rtol|reference|=0,00001+0,0001\times100=0,01001\).
4. Mô hình gắn mỗi vị trí với một ý nghĩa đặc trưng. Đảo vị trí khiến giá trị của một feature bị hiểu thành feature khác dù số chiều không đổi.
5. Mẫu phổ biến, mẫu gần threshold, mẫu missing hợp lệ, mẫu của từng class/nhóm, mẫu biên, unknown category, batch lớn/nhỏ và mẫu Unicode/timezone. Golden set được xem nhiều lần để kiểm tra hồi quy nên không ước lượng khách quan hiệu năng tổng quát như holdout độc lập.
6. Kiểm tra preprocessing có fit lại theo batch, padding/truncation, batch dimension, state rò rỉ, mapping response hoặc concurrency.
7. Accuracy có thể che khuất thay đổi score, mẫu đổi nhãn ở nhóm nhỏ, lỗi near-boundary hoặc suy giảm metric theo nhóm. Cần xem numerical error, decision flips và holdout metrics.
8. Kiểm tra calibration, threshold, class mapping, business rules, response serialization, schema và adapter API.
9. Shadow gửi request tới mô hình mới nhưng giữ response từ mô hình hiện tại để quan sát an toàn. Canary chuyển một phần lưu lượng, theo dõi chất lượng/vận hành và cho phép rollback trước khi mở rộng.

## Ghi nhớ

Kiểm tra tương đương dự đoán phải bao gồm hợp đồng dữ liệu, sai khác số học và quyết định cuối. Hãy khóa artifact tham chiếu, preprocessing, class order, threshold và golden set; so sánh cùng sample ID, score/probability, nhãn và các trường hợp biên. Tolerance atol/rtol cần được chọn trước và không thay thế kiểm tra decision parity. Kiểm tra riêng batch/single, serialization, quantization và runtime conversion; phân tích sai khác theo tầng để tìm nguyên nhân. Parity là cổng kiểm tra trước phát hành, không thay thế holdout evaluation, đánh giá metric theo nhóm, kiểm thử tải và giám sát sau triển khai. Rollout qua shadow/canary với điều kiện rollback rõ ràng giúp phát hiện sai khác trước khi ảnh hưởng toàn bộ lưu lượng.
