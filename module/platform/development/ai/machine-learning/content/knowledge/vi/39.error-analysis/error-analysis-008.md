# Ưu tiên cải thiện dữ liệu hoặc mô hình theo mức độ ảnh hưởng

## 1. Vì sao cần ưu tiên thay vì sửa mọi lỗi cùng lúc?

Sau khi đánh giá mô hình, nhóm phát triển thường có nhiều phát hiện: nhãn sai, thiếu dữ liệu ở một nhóm đầu vào, một số đặc trưng chưa biểu diễn đủ thông tin, mô hình bỏ sót lớp hiếm, ngưỡng dự đoán chưa phù hợp hoặc hiệu năng suy giảm theo thời gian. Nguồn lực để xử lý các vấn đề này luôn có giới hạn. Nếu sửa theo cảm tính hoặc chỉ chọn lỗi dễ nhìn thấy, nhóm có thể tốn nhiều công sức nhưng tác động tới chất lượng hệ thống rất nhỏ.

**Ưu tiên cải thiện dữ liệu hoặc mô hình theo mức độ ảnh hưởng** là quy trình dùng bằng chứng từ phân tích sai số để xác định vấn đề nào gây tổn thất lớn, can thiệp nào có khả năng giảm tổn thất và cần kiểm chứng ra sao trước khi triển khai.

Trong mô-đun **AI_MACHINE_LEARNING**, mục tiêu là chuyển từ câu hỏi “mô hình sai ở đâu?” sang các câu hỏi có thể hành động:

- Lỗi nào ảnh hưởng nhiều nhất đến mục tiêu nghiệp vụ?
- Lỗi xuất phát từ dữ liệu, nhãn, đặc trưng, thuật toán, ngưỡng hay môi trường triển khai?
- Cải thiện dữ liệu hay thay đổi mô hình có khả năng giải quyết nguyên nhân đó?
- Mức cải thiện dự kiến có đáng với chi phí, độ trễ và rủi ro không?
- Thí nghiệm nào có thể xác nhận tác động một cách công bằng?

Sau bài học, bạn có thể:

- Phân loại lỗi theo nguyên nhân và mức độ ảnh hưởng.
- Định lượng tác động theo tần suất, chi phí sai lầm và quy mô nhóm.
- Phân biệt vấn đề cần cải thiện dữ liệu với vấn đề cần cải thiện mô hình.
- Ước lượng lợi ích, độ tin cậy, chi phí và rủi ro của một can thiệp.
- Lập backlog cải thiện có thứ tự và giả thuyết kiểm chứng được.
- Thiết kế thí nghiệm tránh data leakage và đánh giá quá lạc quan.
- Theo dõi kết quả sau triển khai để cập nhật thứ tự ưu tiên.

## 2. Bắt đầu từ mục tiêu và loại lỗi

Một lỗi chỉ có ý nghĩa khi được đặt trong mục tiêu sử dụng. Trong phân loại, false negative có thể đắt hơn false positive; trong dự báo nhu cầu, sai số ở mùa cao điểm có thể gây hậu quả lớn hơn sai số ở giai đoạn ít nhu cầu. Vì vậy, không nên mặc định số lỗi hoặc accuracy là thước đo duy nhất của mức độ ảnh hưởng.

### 2.1. Xác định đơn vị quyết định

Trước khi phân tích, hãy xác định hệ thống đưa ra quyết định trên đơn vị nào:

- Một giao dịch, yêu cầu hỗ trợ, hình ảnh hoặc tài liệu.
- Một khách hàng hoặc bệnh nhân.
- Một ngày, cửa hàng, tuyến đường hoặc khu vực.
- Một phiên dự báo hoặc một khoảng thời gian.

Đơn vị này quyết định cách tính tần suất lỗi, cách chia dữ liệu và cách ước lượng chi phí. Nếu nhiều hàng thuộc cùng một khách hàng, không được mặc định mỗi hàng là một quan sát độc lập khi ước lượng độ bất định.

### 2.2. Xác định metric và chi phí sai lầm

Với phân loại nhị phân, có thể bắt đầu từ confusion matrix:

| Thực tế / Dự đoán | Dương | Âm |
| --- | ---: | ---: |
| Dương | True positive (TP) | False negative (FN) |
| Âm | False positive (FP) | True negative (TN) |

Nếu chi phí FN và FP khác nhau, một hàm tổn thất đơn giản là:

\[
L=C_{FN}\,FN+C_{FP}\,FP,
\]

trong đó \(C_{FN}\) và \(C_{FP}\) là chi phí ước tính của từng loại lỗi. Có thể mở rộng thêm chi phí can thiệp, xử lý thủ công, chậm trễ hoặc bỏ lỡ cơ hội.

Với hồi quy, có thể dùng MAE, RMSE hoặc một hàm chi phí theo ngưỡng nghiệp vụ. Nếu sai số dự báo thiếu hàng gây thiệt hại khác với dự báo thừa hàng, loss đối xứng như MAE có thể chưa phản ánh đúng mục tiêu.

**Nguyên tắc:** chọn metric chính và chi phí sai lầm trước khi xếp hạng các vấn đề. Nếu metric không phản ánh tác động thực tế, thứ tự ưu tiên có thể sai ngay từ đầu.

## 3. Xây dựng taxonomy lỗi

Taxonomy lỗi là cách phân loại các trường hợp mô hình hoạt động kém thành những nhóm có nguyên nhân hoặc hướng xử lý tương tự. Một taxonomy hữu ích cần đủ cụ thể để dẫn tới hành động, nhưng không quá chi tiết đến mức mỗi mẫu trở thành một nhóm riêng.

### 3.1. Lỗi về nhãn

- Nhãn sai hoặc không nhất quán giữa người gán nhãn.
- Quy tắc gán nhãn mơ hồ hoặc thay đổi theo thời gian.
- Nhãn được tạo từ proxy không phản ánh đúng mục tiêu.
- Nhãn thiếu ở một nhóm hoặc bị trễ so với thời điểm dự đoán.

Hướng xử lý thường là rà soát guideline, kiểm tra mẫu, gán nhãn lại, bổ sung chuyên gia hoặc thiết kế quy trình kiểm soát chất lượng nhãn.

### 3.2. Lỗi về độ phủ và chất lượng dữ liệu

- Nhóm đầu vào hiếm hoặc chưa xuất hiện đủ trong train.
- Thiếu trường quan trọng, định dạng không đồng nhất hoặc đơn vị đo sai.
- Dữ liệu trùng lặp, sai thời điểm hoặc không đại diện cho triển khai.
- Dữ liệu bị lệch theo nguồn, khu vực, thiết bị hoặc nhóm người dùng.

Hướng xử lý có thể là thu thập thêm dữ liệu, cải thiện logging, chuẩn hóa schema, loại bỏ bản ghi lỗi hoặc thiết kế lấy mẫu có chủ đích.

### 3.3. Lỗi về đặc trưng và biểu diễn

- Đặc trưng hiện tại không mô tả được tín hiệu cần thiết.
- Thông tin thời gian, ngữ cảnh hoặc quan hệ giữa các trường bị bỏ qua.
- Đặc trưng có thang đo không phù hợp với thuật toán.
- Mã hóa biến phân loại hoặc xử lý giá trị thiếu làm mất thông tin.
- Feature leakage khiến validation tốt bất thường nhưng triển khai thất bại.

Hướng xử lý là thiết kế lại đặc trưng, kiểm tra pipeline, bổ sung ngữ cảnh hợp lệ hoặc cải thiện cách biểu diễn dữ liệu.

### 3.4. Lỗi về mô hình và quá trình học

- Mô hình quá đơn giản, không biểu diễn được quan hệ.
- Mô hình quá phức tạp và overfit.
- Hàm mất mát không phản ánh đúng mục tiêu.
- Siêu tham số, regularization hoặc quá trình tối ưu chưa phù hợp.
- Mô hình không tận dụng được cấu trúc dữ liệu.

Hướng xử lý là thử baseline khác, thay đổi đặc trưng, loss, regularization, thuật toán hoặc ngân sách huấn luyện.

### 3.5. Lỗi về quyết định và vận hành

- Ngưỡng phân loại không phù hợp với chi phí FP/FN.
- Xác suất chưa calibration.
- Dữ liệu đầu vào sau triển khai khác dữ liệu đánh giá.
- Hệ thống tích hợp làm mất trường, đổi đơn vị hoặc dùng phiên bản mô hình sai.
- Độ trễ, timeout hoặc fallback làm kết quả thực tế khác dự đoán offline.

Không phải mọi vấn đề đều cần huấn luyện lại. Một lỗi do ngưỡng hoặc tích hợp có thể được giải quyết bằng thay đổi quy trình quyết định hoặc sửa pipeline vận hành.

## 4. Định lượng mức độ ảnh hưởng của một nhóm lỗi

Đếm số lỗi là điểm khởi đầu, nhưng chưa đủ. Một nhóm nhỏ có thể có chi phí sai lầm rất cao; một nhóm lớn có thể chỉ chứa các lỗi nhẹ.

Với nhóm \(g\), ký hiệu:

- \(N_g\): số quyết định thuộc nhóm.
- \(e_g\): tỷ lệ lỗi trong nhóm.
- \(C_g\): chi phí trung bình của một lỗi trong nhóm.

Tổn thất ước tính của nhóm là:

\[
L_g=N_g\times e_g\times C_g.
\]

Nếu có nhiều loại lỗi trong cùng nhóm, hãy tính riêng từng loại:

\[
L_g=\sum_j N_{g,j}\,e_{g,j}\,C_{g,j}.
\]

Trong đó \(j\) có thể là FN, FP, sai số vượt ngưỡng hoặc một loại sự cố nghiệp vụ khác.

### 4.1. Ví dụ định lượng

Một hệ thống xử lý 100.000 yêu cầu mỗi tháng. Phân tích cho thấy nhóm thiết bị cũ chiếm 12.000 yêu cầu, có tỷ lệ lỗi 18%, trong khi toàn hệ thống có tỷ lệ lỗi 5%. Giả sử mỗi lỗi ở nhóm thiết bị cũ gây tổn thất trung bình 3 đơn vị chi phí.

Tổn thất ước tính của nhóm này:

\[
L_{old}=12.000\times0,18\times3=6.480.
\]

Nếu một thí nghiệm có thể giảm tỷ lệ lỗi của nhóm từ 18% xuống 10%, lợi ích gộp kỳ vọng là:

\[
\Delta L=12.000\times(0,18-0,10)\times3=2.880.
\]

Đây là lợi ích ước tính theo giả định chi phí và hiệu quả can thiệp. Cần kiểm chứng bằng thí nghiệm; không xem 2.880 là khoản tiết kiệm đã đạt được.

### 4.2. Tách quy mô, tỷ lệ lỗi và độ nghiêm trọng

Khi xếp hạng, hãy hiển thị riêng:

- Số mẫu trong nhóm.
- Tỷ lệ lỗi và số lỗi.
- Chi phí hoặc mức độ nghiêm trọng của lỗi.
- Tỷ trọng tổn thất của nhóm trên tổng tổn thất.
- Độ bất định của ước lượng nếu số mẫu ít.

Điều này tránh việc một nhóm có tỷ lệ lỗi cao nhưng chỉ có vài mẫu được tự động xếp đầu mà không xét độ tin cậy, hoặc một nhóm có nhiều lỗi nhẹ bị bỏ qua dù tổng tổn thất lớn.

## 5. Ưu tiên theo lợi ích kỳ vọng, độ tin cậy và chi phí

Sau khi định lượng vấn đề, cần so sánh các can thiệp có thể thực hiện. Một cách tư duy là ước lượng lợi ích ròng:

\[
NetBenefit(a)=ExpectedLossReduction(a)-Cost(a)-Risk(a),
\]

với \(a\) là một hành động cải thiện. Các thành phần phải được quy đổi về cùng thang giá trị nếu muốn tính số học; nếu không, hãy trình bày thành các tiêu chí riêng.

Một bảng ưu tiên thực dụng có thể dùng:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Tác động | Nếu thành công, giảm bao nhiêu lỗi hoặc tổn thất? |
| Độ tin cậy | Bằng chứng về nguyên nhân và hiệu quả dự kiến mạnh đến đâu? |
| Phạm vi | Can thiệp tác động tới nhóm nhỏ hay phần lớn lưu lượng? |
| Chi phí | Cần bao nhiêu thời gian, dữ liệu, nhân lực và tài nguyên? |
| Rủi ro | Có thể gây lỗi mới, thiên lệch hoặc suy giảm nhóm khác không? |
| Khả năng đảo ngược | Có thể rollback nhanh nếu kết quả xấu không? |
| Thời gian có kết quả | Bao lâu mới biết can thiệp có hiệu quả? |

Có thể dùng một điểm ưu tiên nội bộ như:

\[
PriorityScore=\frac{Impact\times Confidence}{Effort},
\]

nhưng chỉ nên dùng để sắp xếp sơ bộ. `Impact`, `Confidence` và `Effort` cần có thang điểm được nhóm thống nhất. Điểm này không phải xác suất thành công hay mô hình thống kê; không nên tạo cảm giác chính xác giả tạo.

Nếu chi phí hoặc rủi ro không thể quy đổi đáng tin cậy, hãy dùng ma trận định tính và ghi rõ lý do xếp hạng.

## 6. Khi nào nên cải thiện dữ liệu?

Ưu tiên dữ liệu khi bằng chứng cho thấy mô hình thiếu thông tin đúng hoặc đang học từ dữ liệu không đáng tin cậy.

### 6.1. Dấu hiệu nên ưu tiên dữ liệu

- Lỗi tập trung ở nhóm hiếm, nguồn mới hoặc điều kiện chưa có đủ trong train.
- Rà soát cho thấy nhãn sai, guideline không nhất quán hoặc nhãn thiếu.
- Đầu vào có lỗi schema, đơn vị, timestamp, encoding hoặc giá trị thiếu.
- Mô hình hoạt động tốt trên nhóm phổ biến nhưng kém trên nhóm có ít ví dụ.
- Thêm dữ liệu hợp lệ hoặc sửa nhãn trong một thử nghiệm nhỏ cải thiện kết quả rõ rệt.
- Mô hình và thuật toán khác nhau đều mắc cùng một kiểu lỗi trên cùng nhóm.

### 6.2. Các can thiệp dữ liệu

| Vấn đề | Can thiệp có thể thử | Điều cần kiểm tra |
| --- | --- | --- |
| Nhãn không nhất quán | Viết lại guideline, gán nhãn lại mẫu khó, phân xử bất đồng | Độ đồng thuận, chất lượng nhãn sau sửa |
| Thiếu nhóm hiếm | Thu thập thêm mẫu đại diện, lấy mẫu có chủ đích | Độ phủ nhóm và tính đại diện |
| Dữ liệu lỗi | Kiểm tra schema, đơn vị, timestamp, quy tắc validation | Tỷ lệ lỗi dữ liệu và tác động tới metric |
| Dữ liệu trùng | Deduplicate theo khóa và quy tắc nghiệp vụ | Tránh xóa các sự kiện lặp hợp lệ |
| Mất cân bằng lớp | Class weighting, random sampling hoặc phương pháp tổng hợp phù hợp | Calibration, precision/recall và leakage |
| Thiếu ngữ cảnh | Bổ sung trường hợp lệ, nguồn dữ liệu hoặc lịch sử phù hợp | Tính sẵn có tại thời điểm dự đoán và nguy cơ leakage |

### 6.3. Thu thập thêm dữ liệu có mục tiêu

Không nên chỉ tăng số lượng dữ liệu tổng thể. Nếu lỗi tập trung ở một nhóm cụ thể, cần thu thập dữ liệu có chủ đích cho nhóm đó, đồng thời giữ các nhóm khác để tránh làm lệch phân phối.

Khi lấy mẫu có chủ đích, phải ghi lại xác suất chọn mẫu hoặc cách lấy mẫu. Nếu tập đánh giá được lấy quá mẫu từ nhóm lỗi, metric tổng thể cần được tính lại theo trọng số phù hợp với prevalence triển khai.

### 6.4. Chất lượng nhãn trước số lượng nhãn

Thêm nhiều nhãn sai có thể làm mô hình học kém hơn. Trước khi mở rộng gán nhãn, nên lấy một mẫu đại diện để đo:

- Tỷ lệ nhãn cần sửa.
- Mức độ bất đồng giữa người gán nhãn.
- Nhóm trường hợp guideline chưa rõ.
- Tác động của việc sửa nhãn lên metric trên validation độc lập.

Nếu nhiều chuyên gia cũng không thể thống nhất nhãn vì định nghĩa mục tiêu mơ hồ, cần giải quyết định nghĩa bài toán trước khi yêu cầu thêm dữ liệu.

## 7. Khi nào nên cải thiện mô hình?

Ưu tiên mô hình khi dữ liệu đủ tin cậy và có độ phủ tương đối tốt, nhưng cách biểu diễn hoặc thuật toán hiện tại chưa khai thác được tín hiệu.

### 7.1. Dấu hiệu nên ưu tiên mô hình

- Cả train và validation đều có lỗi cao, cho thấy mô hình có thể underfit.
- Các mô hình khác nhau tạo ra mức hiệu năng khác nhau rõ rệt trên cùng dữ liệu và cùng quy trình đánh giá.
- Lỗi còn lại có cấu trúc mà đặc trưng hiện tại chưa biểu diễn được.
- Một thay đổi loss, regularization, feature engineering hoặc kiến trúc cải thiện kết quả trong thí nghiệm kiểm soát.
- Dữ liệu đủ đại diện, nhãn đáng tin và pipeline không có lỗi rõ ràng.

### 7.2. Các can thiệp mô hình

| Dấu hiệu | Can thiệp có thể thử | Điều cần kiểm tra |
| --- | --- | --- |
| Underfitting | Tăng khả năng biểu diễn, thêm tương tác hoặc đặc trưng hợp lệ | Train và validation có cùng cải thiện không |
| Overfitting | Tăng regularization, giảm độ phức tạp, early stopping | Validation có ổn định hơn không |
| Bỏ sót lớp quan trọng | Class weighting, loss phù hợp, điều chỉnh ngưỡng | Precision/recall và calibration |
| Xác suất lệch | Probability calibration hoặc prior correction khi giả định phù hợp | Brier, log loss, reliability diagram |
| Không học được quan hệ phi tuyến | Thử mô hình phi tuyến hoặc feature transformation | Cải thiện có tổng quát hóa không |
| Quá nhạy với seed | Tăng dữ liệu, regularization, kiểm soát huấn luyện | Mean và SD qua nhiều seed |

### 7.3. Không phải lỗi nào cũng cần mô hình phức tạp hơn

Nếu lỗi do nhãn sai, đơn vị đo sai hoặc đặc trưng không tồn tại tại thời điểm dự đoán, đổi sang mô hình lớn hơn thường không giải quyết nguyên nhân. Mô hình phức tạp có thể học cả sai lệch của dữ liệu và khiến việc chẩn đoán khó hơn.

Trước khi tăng độ phức tạp, hãy kiểm tra baseline đơn giản, dữ liệu và pipeline. Một mô hình đơn giản trên dữ liệu sạch có thể đáng tin cậy hơn mô hình phức tạp trên dữ liệu nhiễu.

## 8. Khi nào vấn đề nằm ở ngưỡng hoặc quy trình vận hành?

Một mô hình có thể xếp hạng tốt nhưng hệ thống vẫn đưa ra quyết định kém vì ngưỡng không phù hợp. Nếu ROC AUC tốt nhưng recall thấp tại ngưỡng hiện tại, hãy xem xét ngưỡng trên validation theo chi phí FP/FN trước khi thay mô hình.

Các trường hợp nên kiểm tra ngoài dữ liệu và mô hình:

- Ngưỡng quyết định được đặt mặc định 0,5 dù prevalence hoặc chi phí lỗi không cân bằng.
- Xác suất chưa calibration nhưng được dùng như xác suất rủi ro.
- Hệ thống downstream bỏ qua score hoặc dùng sai chiều score.
- Đầu vào triển khai khác schema hoặc đơn vị so với train.
- Fallback, timeout hoặc xử lý lỗi làm thay đổi quyết định thực tế.

Một thay đổi ngưỡng có thể đem lại cải thiện nhanh và ít chi phí hơn huấn luyện lại, nhưng cần đánh giá trade-off trên validation đại diện và xem tác động tới tải xử lý thủ công.

## 9. Phân tích theo lát cắt (error slices)

Lát cắt là nhóm con được xác định bởi thuộc tính có ý nghĩa, chẳng hạn loại thiết bị, khu vực, khoảng thời gian, nhóm khách hàng hoặc dải giá trị đặc trưng. Phân tích lát cắt giúp tìm nơi lỗi tập trung.

### 9.1. Quy trình tạo lát cắt

1. Xác định các thuộc tính có cơ sở nghiệp vụ hoặc kỹ thuật.
2. Tạo nhóm trước khi xem quá nhiều kết quả, nếu có thể.
3. Tính số mẫu, số lỗi, metric và chi phí lỗi cho từng nhóm.
4. Đặt ngưỡng tối thiểu về số mẫu để tránh diễn giải nhóm quá nhỏ.
5. Xem độ bất định và so sánh với mức tổng thể.
6. Kiểm tra các lát cắt có thể chồng lấp hoặc phụ thuộc nhau.
7. Xác nhận phát hiện trên một giai đoạn hoặc tập đánh giá khác.

### 9.2. Tránh overfit vào lát cắt

Nếu thử hàng trăm cách chia nhóm rồi chỉ báo cáo nhóm có tỷ lệ lỗi cao nhất, ta có thể tìm thấy một nhóm xấu do ngẫu nhiên. Đây là một dạng multiple comparisons.

Để giảm rủi ro:

- Ưu tiên lát cắt có giả thuyết từ trước.
- Ghi lại số lượng lát cắt đã kiểm tra.
- Báo cáo kích thước nhóm và độ bất định.
- Xác nhận nhóm lỗi trên dữ liệu mới hoặc giai đoạn khác.
- Không biến một nhóm nhỏ có vài lỗi thành kết luận tổng quát.

### 9.3. Lỗi giao nhau giữa các nhóm

Một mẫu có thể vừa thuộc nhóm thiết bị cũ, vừa thuộc khu vực xa, vừa có dữ liệu thiếu. Các lát cắt không nhất thiết độc lập. Khi một mẫu xuất hiện ở nhiều nhóm, không cộng tổn thất của các nhóm để suy ra tổng tổn thất toàn hệ thống vì có thể đếm trùng.

Nếu cần phân tích tương tác, dùng bảng chéo hoặc mô hình phân tích phù hợp và kiểm soát số nhóm được thử. Bắt đầu từ nhóm đơn giản, sau đó chỉ đào sâu vào các tương tác có cơ sở.

## 10. Ước lượng lợi ích của can thiệp

Một phát hiện lỗi chưa chứng minh rằng một can thiệp cụ thể sẽ sửa được lỗi đó. Cần có giả thuyết nhân quả hoặc ít nhất một thiết kế thử nghiệm đủ tin cậy.

Với can thiệp \(a\) trên nhóm \(g\), lợi ích gộp kỳ vọng có thể ước lượng:

\[
Benefit(a,g)=N_g\times(e_{before}-e_{after})\times C_g.
\]

Trong đó \(e_{after}\) phải đến từ pilot, thí nghiệm hoặc một ước lượng có căn cứ, không chỉ là mục tiêu mong muốn.

### 10.1. Dùng khoảng ước lượng thay vì một con số duy nhất

Nếu tỷ lệ lỗi trước và sau được ước lượng từ mẫu, hãy tính khoảng bất định cho chênh lệch. Khi hai phiên bản được đánh giá trên cùng mẫu, dùng thiết kế ghép cặp phù hợp. Nếu đánh giá trên các nhóm độc lập, cần tính đến thiết kế lấy mẫu và kích thước mẫu.

Một can thiệp có lợi ích trung bình cao nhưng khoảng ước lượng rất rộng có thể cần pilot lớn hơn trước khi triển khai rộng. Một cải thiện nhỏ nhưng rất ổn định có thể phù hợp nếu chi phí thấp và rủi ro gần như không đáng kể.

### 10.2. Ước lượng chi phí đầy đủ

Chi phí can thiệp có thể bao gồm:

- Thu thập, làm sạch và gán nhãn dữ liệu.
- Phát triển đặc trưng hoặc sửa pipeline.
- Huấn luyện, tuning và hạ tầng tính toán.
- Độ trễ suy luận, thông lượng và chi phí vận hành.
- Giám sát, bảo trì và cập nhật dữ liệu.
- Rủi ro suy giảm ở nhóm khác hoặc phát sinh thiên lệch.

Đừng chỉ so sánh số giờ viết code. Một thay đổi mô hình có thể rẻ khi thử nhưng tốn kém khi triển khai; một đợt cải thiện nhãn có thể tốn công ban đầu nhưng đem lại lợi ích cho nhiều mô hình về sau.

## 11. Thiết kế thí nghiệm cải thiện có kiểm soát

Mỗi can thiệp nên được chuyển thành giả thuyết có thể bác bỏ. Ví dụ:

> Nếu bổ sung dữ liệu được gán nhãn cho nhóm thiết bị cũ, recall trên nhóm này sẽ tăng ít nhất 5 điểm phần trăm trên validation theo thời gian, trong khi precision toàn hệ thống không giảm quá 1 điểm phần trăm.

Giả thuyết cần nêu rõ nhóm, metric, mức cải thiện mong muốn và điều kiện không được suy giảm.

### 11.1. Các bước thử nghiệm

1. **Ghi baseline:** lưu phiên bản dữ liệu, mô hình, pipeline, metric và kết quả theo nhóm.
2. **Nêu nguyên nhân giả định:** giải thích bằng chứng cho thấy vấn đề nằm ở dữ liệu, đặc trưng, mô hình hay quyết định.
3. **Chọn một can thiệp chính:** thay đổi một thành phần quan trọng để dễ diễn giải kết quả.
4. **Giữ nguyên thiết kế đánh giá:** cùng split, metric, ngưỡng và quy trình tiền xử lý khi so sánh.
5. **Ngăn leakage:** mọi bước học từ dữ liệu phải fit trong training fold; không dùng test để chọn can thiệp.
6. **Đo toàn cục và theo nhóm:** xem cải thiện ở nhóm mục tiêu có làm nhóm khác suy giảm không.
7. **Đánh giá chi phí:** đo thời gian huấn luyện, độ trễ, bộ nhớ và công sức vận hành.
8. **Lặp lại khi có ngẫu nhiên:** dùng seed đã định trước và báo cáo độ biến thiên.
9. **Xác nhận độc lập:** dùng test hoặc outer fold chưa tham gia lựa chọn để đánh giá cuối.
10. **Ghi quyết định:** triển khai, thử thêm, rollback hoặc dừng; nêu bằng chứng và giới hạn.

### 11.2. Không thay nhiều thứ cùng lúc

Nếu vừa sửa nhãn, thêm đặc trưng, đổi mô hình và thay ngưỡng trong cùng một lần thử, dù kết quả tăng cũng khó biết nguyên nhân. Khi cần kết hợp nhiều thay đổi, có thể dùng ablation hoặc factorial design để ước lượng đóng góp và tương tác của từng yếu tố.

## 12. Ví dụ Python: xếp hạng lát cắt theo tổn thất ước tính

Đoạn mã sau giả sử đã có DataFrame `evaluation` chứa dự đoán trên tập đánh giá độc lập, cùng các cột `segment`, `y_true`, `y_pred` và `error_cost`. `error_cost` là chi phí của một lỗi tại từng hàng, được xác định từ quy tắc nghiệp vụ trước khi xem kết quả. Ví dụ dùng lỗi 0/1 để minh họa; với bài toán có loại lỗi khác nhau, hãy thay bằng hàm chi phí tương ứng.

~~~python
import numpy as np
import pandas as pd


def summarize_error_slices(
    evaluation,
    segment_col="segment",
    min_count=30,
):
    required = {segment_col, "y_true", "y_pred", "error_cost"}
    missing = required.difference(evaluation.columns)
    if missing:
        raise ValueError(f"Thiếu cột: {sorted(missing)}")

    data = evaluation.copy()
    data["is_error"] = (data["y_true"] != data["y_pred"]).astype(int)
    data["loss"] = data["is_error"] * data["error_cost"]

    summary = (
        data.groupby(segment_col, dropna=False)
        .agg(
            n=("is_error", "size"),
            errors=("is_error", "sum"),
            error_rate=("is_error", "mean"),
            estimated_loss=("loss", "sum"),
        )
        .reset_index()
    )

    total_loss = summary["estimated_loss"].sum()
    if total_loss > 0:
        summary["loss_share"] = summary["estimated_loss"] / total_loss
    else:
        summary["loss_share"] = 0.0

    summary["eligible_for_review"] = summary["n"] >= min_count
    return summary.sort_values(
        ["estimated_loss", "error_rate"],
        ascending=[False, False],
    )


# Ví dụ dữ liệu minh họa; thay bằng dự đoán và chi phí thực tế.
evaluation = pd.DataFrame({
    "segment": ["mobile_old"] * 120 + ["mobile_new"] * 400 + ["desktop"] * 480,
    "y_true": ([1, 0, 0, 1] * 30) + ([0, 0, 1, 0] * 100) + ([0, 1, 0, 0] * 120),
    "y_pred": ([0, 0, 0, 1] * 30) + ([0, 0, 1, 0] * 100) + ([0, 1, 0, 0] * 120),
    "error_cost": ([3.0] * 120) + ([1.0] * 400) + ([1.0] * 480),
})

slice_report = summarize_error_slices(evaluation, min_count=30)
print(slice_report.to_string(index=False))
~~~

### 12.1. Cách đọc bảng

- `n` là số quyết định trong lát cắt.
- `errors` và `error_rate` cho biết số lượng và tỷ lệ dự đoán sai.
- `estimated_loss` cộng chi phí của từng lỗi.
- `loss_share` là tỷ trọng tổn thất ước tính của lát cắt trong các lát cắt đang báo cáo.
- `eligible_for_review` đánh dấu nhóm có đủ số mẫu tối thiểu để xem xét tiếp; đây không phải kiểm định thống kê.

Ví dụ minh họa chỉ dùng một cột `error_cost` chung cho mọi lỗi trong từng hàng. Trong thực tế, nên tính riêng chi phí FP/FN hoặc dùng một hàm nghiệp vụ đầy đủ. Các lát cắt có thể chồng lấp, vì vậy không cộng `estimated_loss` giữa các báo cáo lát cắt khác nhau nếu một mẫu xuất hiện ở nhiều nhóm.

## 13. Ví dụ lập backlog cải thiện

Giả sử sau phân tích, nhóm có ba phát hiện:

| Phát hiện | Bằng chứng | Can thiệp đề xuất | Ưu tiên sơ bộ |
| --- | --- | --- | --- |
| Lỗi cao ở thiết bị cũ | Nhóm chiếm 12% lưu lượng, tỷ lệ lỗi 18%, nhãn audit đáng tin | Thu thập thêm dữ liệu đại diện và kiểm tra đặc trưng thiết bị | Cao: tác động lớn, nguyên nhân có bằng chứng |
| Recall lớp hiếm thấp | Lớp dương chiếm 1%, nhiều FN; calibration cũng lệch sau oversampling | Kiểm tra prior, calibration và ngưỡng; thử class weighting trong CV | Cao: liên quan trực tiếp chi phí FN, cần đo trade-off |
| Train và validation đều lỗi cao | Lỗi phân bố rộng, dữ liệu sạch và đủ độ phủ | Thử đặc trưng tương tác hoặc mô hình có khả năng biểu diễn cao hơn | Trung bình: giả thuyết mô hình cần thí nghiệm xác nhận |

Thứ tự trên là kết quả của tác động, độ tin cậy và chi phí trong bối cảnh giả định. Nếu thu thập dữ liệu thiết bị cũ mất nhiều tháng nhưng điều chỉnh ngưỡng có thể kiểm tra trong một ngày, nhóm có thể chạy thử ngưỡng trước trong khi chuẩn bị cải thiện dữ liệu dài hạn.

### 13.1. Mẫu backlog

| Trường | Nội dung cần ghi |
| --- | --- |
| ID vấn đề | Mã duy nhất để theo dõi |
| Lát cắt / loại lỗi | Nhóm hoặc kiểu lỗi được xác định |
| Tác động hiện tại | Số mẫu, tỷ lệ lỗi, chi phí ước tính |
| Bằng chứng | Kết quả phân tích, audit nhãn, ví dụ lỗi |
| Nguyên nhân giả định | Dữ liệu, đặc trưng, mô hình, ngưỡng hoặc vận hành |
| Can thiệp | Thay đổi cụ thể sẽ thử |
| Metric thành công | Metric chính và guardrail |
| Mức cải thiện tối thiểu | Ngưỡng có ý nghĩa thực tế |
| Chi phí / rủi ro | Nhân lực, thời gian, tài nguyên, tác động phụ |
| Chủ sở hữu / thời hạn | Người phụ trách và mốc đánh giá |
| Kết quả | Đạt, không đạt, cần thêm bằng chứng hoặc rollback |

## 14. Theo dõi sau triển khai và cập nhật ưu tiên

Ưu tiên không phải danh sách cố định. Sau khi một can thiệp được triển khai, cần kiểm tra:

- Metric tổng thể và metric theo nhóm có thay đổi như dự kiến không?
- Nhóm mục tiêu có cải thiện mà không làm nhóm khác suy giảm đáng kể không?
- Dữ liệu đầu vào, prevalence và nhãn thực tế có thay đổi không?
- Chi phí vận hành và độ trễ có nằm trong giới hạn không?
- Lợi ích dự kiến có xuất hiện trong thực tế không?
- Có lỗi mới hoặc tác động ngoài dự kiến không?

Nếu có thể, triển khai theo canary hoặc A/B test với phân bổ phù hợp và cơ chế rollback. Với hệ thống có rủi ro cao, cần xác định trước điều kiện dừng, ngưỡng cảnh báo và người có quyền quyết định.

Sau một khoảng thời gian, cập nhật backlog bằng dữ liệu mới. Một vấn đề từng có tác động cao có thể giảm khi đã được xử lý; một vấn đề mới có thể trở nên quan trọng do drift hoặc thay đổi sản phẩm.

## 15. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Ưu tiên nhóm có tỷ lệ lỗi cao nhất mà không xét số mẫu | Dồn nguồn lực vào nhóm rất nhỏ và thiếu ổn định | Xem đồng thời quy mô, tỷ lệ lỗi, chi phí và độ bất định |
| Chỉ nhìn accuracy tổng thể | Bỏ qua lỗi đắt hoặc nhóm yếu | Dùng metric theo mục tiêu và phân tích lát cắt |
| Mặc định mọi lỗi đều do mô hình | Huấn luyện lại nhưng không sửa nhãn hoặc pipeline | Dùng taxonomy và kiểm tra nguyên nhân trước can thiệp |
| Thu thập thêm dữ liệu mà không xác định nhóm thiếu | Tăng chi phí nhưng không tăng độ phủ cần thiết | Lấy mẫu có mục tiêu và ghi rõ phân phối |
| Gán nhãn thêm khi guideline chưa rõ | Tạo thêm nhãn không nhất quán | Làm rõ quy tắc và audit chất lượng nhãn trước |
| Dùng SMOTE hoặc resampling trước khi chia fold | Data leakage và đánh giá lạc quan | Resample trong training fold bằng pipeline |
| Thay nhiều thành phần cùng lúc | Không xác định được nguyên nhân cải thiện | Thử từng can thiệp hoặc dùng ablation có thiết kế |
| Chọn lát cắt sau khi thử quá nhiều nhóm | Overfit vào tập đánh giá | Định trước lát cắt và xác nhận trên dữ liệu khác |
| Chỉ báo cáo lợi ích gộp | Bỏ qua chi phí, độ trễ và tác động phụ | Báo cáo lợi ích ròng và guardrail |
| Cộng tổn thất của các lát cắt chồng lấp | Đếm trùng lỗi | Dùng phân hoạch rời nhau hoặc đánh dấu chồng lấp |
| Triển khai rộng ngay sau một kết quả validation | Rủi ro thất bại ngoài mẫu | Xác nhận độc lập, canary và rollback |

## 16. Bài tập tự luyện

### Bài 1 — Xếp hạng theo tổn thất

Một hệ thống có hai lát cắt:

| Lát cắt | Số mẫu/tháng | Tỷ lệ lỗi | Chi phí mỗi lỗi |
| --- | ---: | ---: | ---: |
| A | 20.000 | 4% | 1 |
| B | 2.000 | 20% | 8 |

1. Tính tổn thất ước tính của A và B.
2. Lát cắt nào nên được điều tra trước nếu chỉ xét tổn thất hiện tại?
3. Vì sao tỷ lệ lỗi cao nhất không phải tiêu chí duy nhất?
4. Nêu một thông tin bổ sung cần có trước khi quyết định can thiệp.

### Bài 2 — Chọn dữ liệu hay mô hình

Một mô hình nhận diện lỗi sản phẩm hoạt động tốt trên ảnh chụp trong phòng sáng nhưng kém trên ảnh từ dây chuyền ban đêm. Audit cho thấy train gần như không có ảnh ban đêm và nhãn của một số ảnh tối không nhất quán.

1. Những nguyên nhân dữ liệu nào có thể giải thích lỗi?
2. Vì sao tăng độ phức tạp mô hình chưa phải bước đầu tiên hợp lý?
3. Đề xuất một can thiệp dữ liệu và một metric để kiểm chứng.
4. Cần bảo đảm điều gì khi chia train/validation/test theo dây chuyền hoặc thời gian?

### Bài 3 — Phân biệt lỗi ngưỡng và lỗi mô hình

Một bộ phân loại có ROC AUC tốt nhưng recall tại ngưỡng 0,5 thấp hơn yêu cầu. Calibration trên validation tự nhiên khá tốt.

1. Vì sao chưa cần kết luận phải thay mô hình?
2. Có thể thử can thiệp nào trước?
3. Metric hoặc guardrail nào cần theo dõi để tránh tăng recall bằng cách tạo quá nhiều false positive?
4. Vì sao ngưỡng phải được chọn trên validation thay vì test?

### Bài 4 — Ước lượng lợi ích

Một nhóm có 5.000 mẫu mỗi tháng, tỷ lệ lỗi hiện tại 12%. Pilot dự kiến giảm xuống 8%. Mỗi lỗi gây chi phí trung bình 4 đơn vị.

1. Tính lợi ích gộp dự kiến mỗi tháng.
2. Nếu chi phí triển khai và vận hành tăng thêm 300 đơn vị/tháng, lợi ích ròng ước tính là bao nhiêu?
3. Vì sao vẫn cần khoảng bất định hoặc pilot lớn hơn trước khi kết luận?

### Bài 5 — Thiết kế thí nghiệm

Bạn muốn kiểm tra giả thuyết “bổ sung dữ liệu cho nhóm khách hàng mới giúp giảm lỗi mà không làm suy giảm hiệu năng ở khách hàng hiện tại”.

1. Nêu metric chính và ít nhất một guardrail.
2. Thiết kế cách chia dữ liệu để đánh giá khách hàng mới.
3. Làm thế nào để tránh leakage khi tiền xử lý và lấy mẫu?
4. Kết quả nào sẽ khiến bạn triển khai, thử thêm hoặc dừng?

### Đáp án tự đối chiếu

**Bài 1:** Tổn thất A là \(20.000\times0,04\times1=800\). Tổn thất B là \(2.000\times0,20\times8=3.200\). B nên được điều tra trước nếu chỉ xét tổn thất hiện tại, dù quy mô nhỏ hơn. Cần xem độ bất định, nguyên nhân, khả năng can thiệp, chi phí và nguy cơ tác động tới nhóm khác.

**Bài 2:** Dữ liệu thiếu ảnh ban đêm là vấn đề độ phủ; nhãn không nhất quán là vấn đề chất lượng nhãn. Tăng độ phức tạp có thể học tốt hơn ảnh ban ngày nhưng không tạo ra thông tin còn thiếu hoặc sửa nhãn sai. Có thể thu thập ảnh ban đêm đại diện, gán nhãn lại theo guideline và đo recall hoặc tỷ lệ lỗi trên nhóm ban đêm. Nếu mục tiêu là dây chuyền hoặc giai đoạn mới, cần chia theo dây chuyền/thời gian để tránh các ảnh gần trùng hoặc cùng phiên xuất hiện ở cả train và test.

**Bài 3:** ROC AUC tốt cho thấy khả năng xếp hạng có thể đã đủ; vấn đề có thể nằm ở ngưỡng quyết định. Chọn ngưỡng trên validation theo chi phí hoặc mục tiêu recall. Theo dõi precision, false positive rate, số cảnh báo và tải xử lý thủ công. Test chỉ dùng đánh giá cuối sau khi ngưỡng đã được khóa.

**Bài 4:** Lợi ích gộp là \(5.000\times(0,12-0,08)\times4=800\) đơn vị/tháng. Lợi ích ròng ước tính là \(800-300=500\) đơn vị/tháng. Pilot có sai số lấy mẫu và hiệu quả có thể thay đổi theo tháng; cần ước lượng độ bất định, kiểm tra nhóm khác và xác nhận trong điều kiện gần triển khai.

**Bài 5:** Có thể chọn error rate hoặc recall trên khách hàng mới làm metric chính, và giữ metric khách hàng hiện tại làm guardrail. Chia theo customer ID để khách hàng không xuất hiện ở cả train và validation/test; nếu còn yếu tố thời gian, giữ thứ tự thời gian phù hợp. Fit mọi bước tiền xử lý, chọn đặc trưng và sampler chỉ trên training fold. Triển khai nếu metric chính đạt mức cải thiện định trước, guardrail không vi phạm và chi phí chấp nhận được; thử thêm nếu khoảng bất định rộng; dừng hoặc rollback nếu có suy giảm đáng kể hay rủi ro không chấp nhận được.

## 17. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Error taxonomy | Phân loại lỗi theo nguyên nhân và hướng xử lý |
| Error slice | Nhóm con dùng để tìm nơi lỗi tập trung |
| Error impact | Tác động kết hợp giữa quy mô, tỷ lệ lỗi và chi phí lỗi |
| Expected loss | Tổn thất kỳ vọng theo tần suất và chi phí sai lầm |
| Data-centric improvement | Cải thiện chất lượng, độ phủ, nhãn và biểu diễn dữ liệu |
| Model-centric improvement | Cải thiện đặc trưng, thuật toán, loss và quá trình học |
| Guardrail metric | Metric giới hạn suy giảm không mong muốn khi tối ưu metric chính |
| Pilot | Thử nghiệm nhỏ để ước lượng hiệu quả và rủi ro trước triển khai rộng |
| Ablation | Thử bỏ/thêm từng thành phần để hiểu đóng góp của chúng |
| Net benefit | Lợi ích dự kiến sau khi xét chi phí và rủi ro |
| Data leakage | Thông tin đánh giá lọt vào quá trình fit hoặc lựa chọn |
| Rollback | Quay lại phiên bản trước khi thay đổi gây hại |

**Kết luận:** Ưu tiên cải thiện cần dựa trên tổn thất thực tế, độ tin cậy của bằng chứng và khả năng can thiệp. Lỗi do thiếu dữ liệu, nhãn sai hoặc pipeline thường cần cải thiện dữ liệu; lỗi do biểu diễn, underfitting hoặc regularization có thể cần cải thiện mô hình; lỗi do ngưỡng hoặc tích hợp cần được xử lý ở tầng quyết định và vận hành. Hãy định lượng tác động theo nhóm, lập giả thuyết có thể kiểm chứng, thử nghiệm có kiểm soát và đánh giá cả lợi ích lẫn tác động phụ trước khi triển khai rộng.
