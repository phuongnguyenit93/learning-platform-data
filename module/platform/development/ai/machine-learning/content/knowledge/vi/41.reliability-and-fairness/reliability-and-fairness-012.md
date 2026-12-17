# Chuẩn bị model card và xác định phạm vi sử dụng phù hợp

## 1. Model card là gì?

Một mô hình có thể đạt điểm số tốt trên tập kiểm tra nhưng người sử dụng vẫn chưa biết mô hình được tạo ra để giải quyết vấn đề nào, dữ liệu nào phù hợp, nhóm nào chưa được đánh giá, khi nào không nên dùng và ai chịu trách nhiệm khi kết quả sai. **Model card** là tài liệu mô tả mô hình theo cách có cấu trúc để người xây dựng, người triển khai, người vận hành và bên chịu tác động hiểu được khả năng, giới hạn và điều kiện sử dụng của mô hình.

Model card không chỉ là bảng metric. Một tài liệu hữu ích cần nối các kết quả kỹ thuật với bối cảnh sử dụng:

- Mô hình được phát triển cho mục đích gì và phục vụ ai?
- Đầu vào, đầu ra và quy trình tạo dự đoán là gì?
- Mô hình được huấn luyện và đánh giá trên dữ liệu nào?
- Hiệu năng tổng thể và theo nhóm được đo ra sao?
- Các rủi ro, giới hạn và tình huống ngoài phạm vi là gì?
- Ai được phép sử dụng kết quả, cần giám sát như thế nào và khi nào phải dừng?
- Phiên bản nào đã được đánh giá, phê duyệt và triển khai?

Trong mô-đun **AI_MACHINE_LEARNING**, model card giúp chuyển kết quả huấn luyện, phân tích sai số, đánh giá độ tin cậy và công bằng thành thông tin có thể kiểm tra trước khi đưa mô hình vào sử dụng. Tài liệu này cũng giúp ngăn việc dùng một mô hình ngoài quần thể hoặc điều kiện mà nhóm phát triển đã đánh giá.

Sau bài học, bạn có thể:

- Giải thích mục đích và cấu trúc của model card.
- Xác định intended use, users, target population và out-of-scope use.
- Mô tả dữ liệu, quy trình huấn luyện, đầu vào và đầu ra.
- Trình bày hiệu năng tổng thể, theo nhóm và độ bất định.
- Ghi nhận fairness, reliability, robustness, privacy và security considerations.
- Xác định giới hạn, điều kiện vận hành, giám sát và human oversight.
- Phân biệt model card với datasheet và system card.
- Tạo, rà soát, quản lý phiên bản và cập nhật model card theo vòng đời mô hình.

## 2. Model card phục vụ ai và quyết định nào?

Một model card nên được viết cho nhiều nhóm người đọc, nhưng mỗi nhóm cần thông tin khác nhau.

| Người đọc | Câu hỏi họ cần trả lời | Nội dung cần có |
| --- | --- | --- |
| Nhà phát triển ML | Mô hình được huấn luyện và đánh giá như thế nào? | Dữ liệu, pipeline, cấu hình, metric, giới hạn kỹ thuật |
| Chủ sản phẩm/nghiệp vụ | Mô hình hỗ trợ quy trình nào và tạo giá trị gì? | Mục tiêu, intended use, đầu ra, KPI, điều kiện sử dụng |
| Người vận hành | Khi nào cần kiểm tra, chuyển cấp hoặc dừng? | Ngưỡng, cảnh báo, human oversight, fallback, rollback |
| Người tích hợp | API nhận gì, trả gì và có giả định nào? | Schema, đơn vị, tiền xử lý, phiên bản, lỗi đầu vào |
| Người kiểm toán/quản trị | Bằng chứng nào hỗ trợ việc sử dụng? | Phạm vi đánh giá, fairness, rủi ro, phê duyệt, lịch sử thay đổi |
| Người chịu tác động | Kết quả ảnh hưởng đến họ ra sao? | Cách dùng kết quả, giới hạn, quyền yêu cầu xem xét hoặc khiếu nại |

Không phải mọi người đọc đều cần xem chi tiết triển khai nội bộ. Tuy nhiên, thông tin quan trọng về phạm vi, giới hạn, rủi ro và trách nhiệm phải được truyền đạt bằng ngôn ngữ phù hợp với đối tượng.

### 2.1. Model card không phải giấy chứng nhận an toàn

Model card là tài liệu minh bạch và hỗ trợ quản trị. Việc có một model card đầy đủ không tự chứng minh mô hình an toàn, công bằng, hợp pháp hoặc phù hợp với mọi trường hợp sử dụng. Các tuyên bố trong tài liệu phải được hỗ trợ bằng bằng chứng, quy trình kiểm tra và trách nhiệm vận hành tương ứng.

Một model card có thể giúp người đánh giá phát hiện thiếu sót, nhưng không thay thế đánh giá tác động, kiểm tra pháp lý, kiểm thử bảo mật, thử nghiệm người dùng hoặc quy trình phê duyệt cần thiết cho lĩnh vực cụ thể.

## 3. Xác định intended use

**Intended use** là mục đích sử dụng được thiết kế, kiểm tra và chấp nhận cho mô hình. Mô tả này phải cụ thể hơn câu “dùng AI để dự đoán rủi ro”.

Một mô tả intended use tốt trả lời ít nhất:

1. **Nhiệm vụ:** mô hình dự đoán, phân loại, xếp hạng hay ước lượng điều gì?
2. **Người sử dụng:** ai xem đầu ra và có quyền quyết định gì?
3. **Đối tượng được dự đoán:** cá nhân, giao dịch, thiết bị, tài liệu hay sự kiện nào?
4. **Thời điểm:** dự đoán được tạo ở thời điểm nào và dùng cho quyết định nào?
5. **Bối cảnh:** kênh, khu vực, quy trình và môi trường nào đã được đánh giá?
6. **Vai trò đầu ra:** thông tin tham khảo, ưu tiên xử lý, cảnh báo hay quyết định tự động?
7. **Giám sát:** có người xem xét, xác nhận hoặc quyền ghi đè kết quả không?

Ví dụ về mô tả cụ thể:

> Mô hình xếp hạng yêu cầu hỗ trợ khách hàng theo khả năng cần xử lý ưu tiên, dựa trên thông tin của yêu cầu tại thời điểm tiếp nhận. Điểm số được hiển thị cho nhân viên hỗ trợ để sắp xếp hàng đợi; nhân viên vẫn quyết định thứ tự xử lý và có thể thay đổi thứ tự khi có thông tin bổ sung.

Mô tả này xác định nhiệm vụ, dữ liệu theo thời điểm, người sử dụng và vai trò hỗ trợ của đầu ra. Nó không tuyên bố mô hình tự quyết định quyền lợi của khách hàng.

### 3.1. Intended use phải gắn với bằng chứng

Không nên đưa vào intended use những năng lực chưa được đánh giá. Nếu mô hình chỉ được kiểm tra trên dữ liệu tiếng Việt từ một kênh, không nên mô tả rằng mô hình phù hợp với mọi ngôn ngữ và mọi kênh.

Nếu intended use thay đổi đáng kể, chẳng hạn từ gợi ý cho nhân viên sang tự động từ chối yêu cầu, đó là thay đổi mục đích sử dụng cần đánh giá lại. Không thể dựa vào model card cũ để mặc nhiên mở rộng quyền sử dụng.

## 4. Xác định out-of-scope use

**Out-of-scope use** là những cách sử dụng mà mô hình chưa được thiết kế, đánh giá hoặc phê duyệt để hỗ trợ. Nêu rõ ngoài phạm vi giúp người dùng không suy rộng năng lực từ một kết quả benchmark.

Ví dụ:

- Dùng mô hình ngoài khu vực, ngôn ngữ hoặc loại dữ liệu đã đánh giá.
- Dùng đầu ra làm quyết định tự động có tác động lớn khi mô hình chỉ được đánh giá cho mục đích hỗ trợ.
- Dùng mô hình để đánh giá một cá nhân trong bối cảnh khác với mục tiêu phát triển.
- Dùng dự đoán như bằng chứng nhân quả hoặc kết luận chắc chắn về tương lai.
- Dùng dữ liệu đầu vào có schema, đơn vị hoặc cách thu thập không tương thích.
- Dùng mô hình sau khi phân phối dữ liệu thay đổi đáng kể mà chưa đánh giá lại.

### 4.1. Phân biệt chưa đánh giá và bị cấm

Không phải mọi tình huống chưa đánh giá đều giống nhau. Model card nên phân biệt:

| Trạng thái | Ý nghĩa | Cách ghi |
| --- | --- | --- |
| Đã đánh giá và được chấp nhận | Có bằng chứng trong phạm vi cụ thể | Nêu điều kiện và kết quả |
| Có thể thử nghiệm có kiểm soát | Có giả thuyết hợp lý nhưng bằng chứng chưa đủ | Chỉ cho phép pilot có giám sát và tiêu chí dừng |
| Chưa đánh giá | Không có đủ bằng chứng | Không suy diễn rằng mô hình phù hợp |
| Không được phép sử dụng | Có rủi ro, chính sách hoặc yêu cầu quản trị loại trừ | Ghi rõ hạn chế và cơ chế ngăn chặn |

Ngôn ngữ phải tránh mơ hồ. “Không khuyến nghị” có thể chưa đủ nếu hệ thống cần ngăn một cách sử dụng bị cấm rõ ràng.

## 5. Xác định target population và bối cảnh áp dụng

**Target population** là quần thể mà mô hình dự kiến tạo dự đoán hoặc hỗ trợ quyết định. Đây là cơ sở để đánh giá khả năng khái quát hóa.

Model card nên mô tả:

- Nhóm đối tượng và điều kiện được đưa vào hệ thống.
- Khu vực, thời gian, kênh hoặc thiết bị liên quan.
- Điều kiện loại trừ và tiêu chí dữ liệu không hợp lệ.
- Những nhóm ít xuất hiện hoặc chưa có đủ mẫu đánh giá.
- Cách target population khác với quần thể của dữ liệu huấn luyện.

### 5.1. Phân biệt quần thể mục tiêu với tập dữ liệu

Tập train là mẫu dữ liệu đã thu thập; nó không tự động đại diện cho target population. Một tập dữ liệu lớn vẫn có thể thiếu nhóm quan trọng, bị lệch theo kênh hoặc chỉ phản ánh một giai đoạn.

Ví dụ, mô hình dự đoán thời gian giao hàng được huấn luyện trên đơn nội thành trong mùa thấp điểm. Nếu intended use bao gồm giao hàng liên tỉnh và mùa cao điểm, cần đánh giá các điều kiện đó riêng. Không thể suy ra khả năng hoạt động từ số lượng mẫu tổng thể.

### 5.2. Thời điểm dự đoán và tính sẵn có của dữ liệu

Model card cần ghi rõ thời điểm mà mô hình được phép sử dụng thông tin. Một đặc trưng có thể hữu ích trong dữ liệu lịch sử nhưng chỉ xuất hiện sau khi sự kiện xảy ra. Nếu dùng đặc trưng đó trong huấn luyện, mô hình có thể bị leakage và không thể triển khai theo thời điểm dự kiến.

Hãy ghi:

- Mốc thời gian tạo dự đoán.
- Các trường đầu vào sẵn có tại mốc đó.
- Độ trễ cập nhật dữ liệu.
- Quy tắc xử lý trường đến muộn hoặc thiếu.
- Những trường tuyệt đối không được dùng vì chỉ có sau quyết định.

## 6. Mô tả mô hình và đầu vào/đầu ra

Phần tổng quan kỹ thuật giúp người tích hợp và người đánh giá hiểu mô hình đang làm gì.

### 6.1. Thông tin định danh

Nên ghi:

- Tên mô hình và mã định danh duy nhất.
- Phiên bản model artifact.
- Phiên bản pipeline tiền xử lý và hậu xử lý.
- Ngày huấn luyện, ngày đánh giá và ngày phát hành.
- Thuật toán hoặc họ mô hình.
- Framework và phiên bản thư viện chính.
- Người hoặc nhóm chịu trách nhiệm kỹ thuật.
- Mã commit, checksum artifact hoặc registry reference nếu có.

Không ghi thông tin bí mật như token, mật khẩu, khóa API hoặc dữ liệu cá nhân vào model card. Liên kết tới hệ thống quản lý quyền truy cập chỉ nên được đưa vào nếu người đọc được phép truy cập.

### 6.2. Đầu vào

Mô tả đầu vào theo schema có thể kiểm tra:

| Trường | Nội dung cần mô tả |
| --- | --- |
| Tên và ý nghĩa | Trường đại diện cho thông tin gì? |
| Kiểu dữ liệu | Số, phân loại, văn bản, thời gian, ảnh... |
| Đơn vị/miền giá trị | Đơn vị đo, miền hợp lệ và mã hóa |
| Tính bắt buộc | Bắt buộc, tùy chọn hay có thể thiếu |
| Nguồn | Hệ thống hoặc quy trình tạo dữ liệu |
| Thời điểm khả dụng | Có sẵn tại thời điểm dự đoán không? |
| Xử lý đầu vào | Chuẩn hóa, mã hóa, cắt ngưỡng hoặc kiểm tra nào được áp dụng? |

Không cần công bố mọi chi tiết nội bộ nếu không phù hợp, nhưng cần đủ thông tin để xác định đầu vào có tương thích với mô hình hay không.

### 6.3. Đầu ra

Mô tả rõ:

- Nhãn, điểm số, xác suất, khoảng dự báo hoặc thứ hạng.
- Ý nghĩa của mỗi giá trị và đơn vị.
- Chiều điểm số: lớn hơn có nghĩa rủi ro cao hơn hay mức phù hợp cao hơn?
- Ngưỡng quyết định và cách chọn ngưỡng.
- Độ tin cậy hoặc calibration nếu đầu ra được diễn giải là xác suất.
- Cách xử lý trường hợp không đủ dữ liệu hoặc dự đoán ngoài phân phối.

Một số mô hình trả về score chưa được calibration. Không gọi score là “xác suất” nếu chưa có bằng chứng rằng giá trị đó có thể được diễn giải theo xác suất.

## 7. Mô tả dữ liệu và quy trình huấn luyện

Model card không cần thay thế datasheet chi tiết, nhưng phải tóm tắt dữ liệu đủ để người đọc hiểu phạm vi bằng chứng.

### 7.1. Dữ liệu huấn luyện và đánh giá

Nên mô tả:

- Nguồn và thời gian thu thập dữ liệu.
- Số lượng mẫu, số lượng nhóm hoặc đơn vị độc lập.
- Định nghĩa nhãn và cách tạo nhãn.
- Tỷ lệ lớp hoặc phân phối mục tiêu.
- Cách chia train/validation/test.
- Cách xử lý nhóm, thời gian, trùng lặp và dữ liệu thiếu.
- Tiền xử lý, resampling, augmentation và chọn đặc trưng.
- Những hạn chế đã biết về độ đại diện.

Nếu dữ liệu bị giới hạn quyền công bố, hãy mô tả ở mức tổng hợp và nêu rõ phần nào không thể chia sẻ. Không đưa bản ghi cá nhân, dữ liệu nhạy cảm hoặc ví dụ có thể nhận diện người dùng vào tài liệu công khai.

### 7.2. Quy trình huấn luyện

Tóm tắt các yếu tố có ảnh hưởng tới kết quả:

- Họ thuật toán và cấu hình chính.
- Hàm mất mát và chiến lược tối ưu.
- Siêu tham số được tìm kiếm và phương pháp lựa chọn.
- Seed, số lần chạy và cách tổng hợp kết quả.
- Điều kiện dừng, early stopping hoặc checkpoint selection.
- Cách calibration và chọn threshold.
- Kiểm tra leakage và các bước chỉ fit trên train fold.

Không nhất thiết công bố toàn bộ code trong model card, nhưng cần có định danh phiên bản hoặc tham chiếu có thể truy xuất theo quyền truy cập.

## 8. Báo cáo hiệu năng đúng phạm vi

Model card nên nêu metric chính, metric bổ sung, thiết kế đánh giá và độ bất định. Một con số đơn lẻ không đủ để mô tả năng lực.

### 8.1. Metric theo nhiệm vụ

| Loại nhiệm vụ | Metric có thể dùng | Lưu ý |
| --- | --- | --- |
| Phân loại cân bằng | Accuracy, F1, ROC AUC | Nêu prevalence và ngưỡng nếu metric phụ thuộc ngưỡng |
| Phân loại mất cân bằng | Precision, recall, F1, balanced accuracy, PR AUC | Báo cáo hiệu năng lớp quan trọng và prevalence |
| Dự báo hồi quy | MAE, RMSE, R² | Nêu đơn vị và phân phối sai số |
| Xếp hạng | NDCG, MAP, Precision@k, Recall@k | Nêu k và cách tạo tập ứng viên |
| Dự báo xác suất | Brier score, log loss, calibration curve | Phân biệt chất lượng xác suất với khả năng xếp hạng |
| Phân đoạn/nhận diện | IoU, Dice, precision/recall theo đối tượng | Nêu cách xử lý đối tượng nhỏ hoặc hiếm |

Metric phải gắn với quyết định. Ví dụ, nếu bỏ sót lớp dương có chi phí cao, accuracy có thể che giấu rủi ro; cần báo cáo recall, precision và tải cảnh báo.

### 8.2. Kết quả trên tập đánh giá độc lập

Ghi rõ:

- Tập test hoặc outer fold có độc lập với quá trình lựa chọn không.
- Số mẫu và đơn vị lấy mẫu.
- Thời gian và quần thể được đại diện.
- Ước lượng điểm và khoảng tin cậy hoặc độ biến thiên phù hợp.
- Baseline được dùng để so sánh.
- Các giới hạn về cỡ mẫu và tính đại diện.

Mean ± SD giữa các fold không tự động là khoảng tin cậy 95%. Nếu chỉ có cross-validation, hãy ghi đúng là trung bình và độ lệch chuẩn qua fold hoặc repeat. Nếu có khoảng tin cậy, phải nêu phương pháp và đơn vị bootstrap/lấy mẫu.

### 8.3. Hiệu năng theo nhóm

Hiệu năng tổng thể có thể che giấu nhóm hoạt động kém. Tùy mục tiêu và điều kiện pháp lý, cân nhắc đánh giá theo:

- Nhóm người dùng hoặc khách hàng có ý nghĩa nghiệp vụ.
- Khu vực, ngôn ngữ, thiết bị hoặc kênh.
- Thời gian, mùa vụ hoặc nguồn dữ liệu.
- Nhóm nhãn hiếm hoặc nhóm có chất lượng đầu vào khác nhau.
- Giao điểm của nhiều thuộc tính khi có đủ dữ liệu và lý do rõ ràng.

Với mỗi nhóm, ghi số lượng mẫu, metric và độ bất định. Không kết luận chắc chắn từ nhóm quá nhỏ. Nếu các lát cắt chồng lấp, không cộng số lỗi giữa các lát cắt để suy ra tổng lỗi vì có thể đếm trùng.

## 9. Fairness và tác động theo nhóm

Model card cần nêu những đánh giá công bằng đã thực hiện và những khía cạnh chưa được đánh giá. Không có một metric fairness duy nhất phù hợp cho mọi bài toán.

### 9.1. Xác định nhóm và quyết định có tác động

Trước khi tính metric, hãy xác định:

- Quyết định hoặc kết quả nào ảnh hưởng đến con người?
- Nhóm nào có liên quan về mặt nghiệp vụ, xã hội hoặc pháp lý?
- Dữ liệu về nhóm được thu thập hợp pháp và có chất lượng không?
- Có đủ mẫu để đánh giá từng nhóm và giao điểm nhóm không?
- Sai lầm nào gây tác động không đồng đều?

Không tự suy đoán thuộc tính nhạy cảm từ tên, vị trí hoặc dữ liệu đại diện chỉ để tạo bảng fairness. Nếu không có dữ liệu phù hợp, hãy ghi rõ chưa thể đánh giá thay vì tuyên bố mô hình công bằng.

### 9.2. Một số chỉ số thường gặp

| Chỉ số | Ý nghĩa | Giới hạn cần lưu ý |
| --- | --- | --- |
| Demographic parity difference | Chênh lệch tỷ lệ dự đoán dương giữa nhóm | Không xét tỷ lệ nhãn thật và có thể không phù hợp với mọi mục tiêu |
| Equal opportunity difference | Chênh lệch true positive rate giữa nhóm | Chỉ tập trung vào một loại lỗi |
| Equalized odds | So sánh cả TPR và FPR giữa nhóm | Có thể xung đột với calibration hoặc các mục tiêu khác |
| Predictive parity | So sánh precision/PPV giữa nhóm | Phụ thuộc prevalence và ngưỡng |
| Calibration by group | Xác suất dự đoán phù hợp tần suất thực tế trong từng nhóm | Cần đủ mẫu và kiểm tra theo vùng xác suất |

Các tiêu chí có thể xung đột khi tỷ lệ nền giữa các nhóm khác nhau. Không nên chọn một metric rồi tuyên bố mọi khía cạnh công bằng đã được giải quyết. Cần giải thích tiêu chí được chọn phù hợp với quyết định và chi phí lỗi như thế nào.

### 9.3. Báo cáo khoảng bất định và nhóm ít mẫu

Chênh lệch metric giữa hai nhóm có thể dao động lớn nếu một nhóm có ít mẫu. Nên báo cáo cỡ mẫu, khoảng tin cậy hoặc phương pháp ước lượng bất định và hạn chế diễn giải. Khi không đủ dữ liệu, có thể lập kế hoạch thu thập bổ sung hoặc kiểm tra định tính có kiểm soát.

### 9.4. Fairness không chỉ là metric

Đánh giá fairness còn cần xem quy trình thu thập dữ liệu, định nghĩa nhãn, quyền tiếp cận, khả năng khiếu nại, chất lượng human review và tác động sau triển khai. Một mô hình có metric tương đối cân bằng vẫn có thể được sử dụng trong quy trình gây bất lợi không công bằng.

## 10. Reliability, calibration và robustness

Độ tin cậy cần được mô tả theo các khía cạnh có liên quan đến cách sử dụng.

### 10.1. Calibration

Nếu đầu ra được diễn giải là xác suất, model card nên nêu:

- Mô hình có được calibration không và bằng phương pháp nào?
- Calibration được đánh giá trên phân phối nào?
- Brier score, log loss hoặc reliability diagram ra sao?
- Xác suất có thay đổi khi prevalence lớp thay đổi không?
- Ngưỡng quyết định được chọn trên dữ liệu nào?

Không dùng từ “xác suất 90%” nếu đầu ra chỉ là score chưa được hiệu chỉnh. Với dữ liệu mất cân bằng, cần ghi rõ prevalence trong train, validation và môi trường mục tiêu vì resampling hoặc class weighting có thể làm xác suất lệch.

### 10.2. Robustness

Mô tả những thay đổi đầu vào mà mô hình đã được kiểm tra:

- Nhiễu đo lường hoặc dữ liệu thiếu.
- Thay đổi định dạng, thiết bị hoặc chất lượng đầu vào.
- Dữ liệu ngoài phân phối (out-of-distribution).
- Biến động theo thời gian hoặc mùa vụ.
- Các trường hợp biên và dữ liệu bất thường.

Ghi rõ kiểm tra nào đã thực hiện, kết quả và giới hạn. Không nói mô hình “robust” chung chung nếu chỉ thử một loại nhiễu nhỏ.

### 10.3. Stability và reproducibility

Nếu kết quả phụ thuộc seed, fold hoặc lần huấn luyện, cần ghi cách đo độ biến thiên. Model card nên lưu phiên bản dữ liệu, mã, thư viện, seed và artifact để tái lập. Tính tái lập trong cùng môi trường không đồng nghĩa với ổn định trên dữ liệu mới.

### 10.4. Abstention và trường hợp không đủ tin cậy

Một hệ thống có thể cần từ chối đưa ra dự đoán hoặc chuyển cho con người khi:

- Đầu vào thiếu trường bắt buộc.
- Dữ liệu nằm ngoài miền đã đánh giá.
- Mô hình có độ bất định cao theo cơ chế đã kiểm tra.
- Nhiều mô hình hoặc kiểm tra chất lượng bất đồng.
- Hệ thống phát hiện drift hoặc lỗi pipeline.

Model card cần mô tả điều kiện abstention, fallback và cách xử lý tiếp theo. Không nên biến một score thấp hoặc confidence không được calibration thành tiêu chí từ chối tùy tiện.

## 11. Limitations và known failure modes

Phần giới hạn nên cụ thể và có thể hành động. Tránh các câu chung như “mô hình có thể sai”.

Các nhóm giới hạn thường gặp:

### 11.1. Giới hạn dữ liệu

- Dữ liệu chỉ bao phủ một khu vực hoặc giai đoạn.
- Một số nhóm có ít mẫu.
- Nhãn được tạo từ quy trình có sai số hoặc độ trễ.
- Dữ liệu đầu vào có trường thiếu hoặc thay đổi schema.
- Mẫu train và test có thể chưa đại diện cho triển khai dài hạn.

### 11.2. Giới hạn mô hình

- Hiệu năng suy giảm trên một số nhóm hoặc kiểu đầu vào.
- Calibration chưa đạt yêu cầu.
- Mô hình nhạy với seed, threshold hoặc thay đổi nhỏ.
- Mô hình không mô tả quan hệ nhân quả.
- Khả năng giải thích hoặc tính ổn định của lời giải thích còn hạn chế.

### 11.3. Giới hạn vận hành

- Chưa kiểm tra đủ tải, độ trễ hoặc chi phí trong môi trường thật.
- Phụ thuộc vào nguồn dữ liệu bên ngoài.
- Cần human review cho một số loại quyết định.
- Chưa có đủ bằng chứng về drift dài hạn.
- Chưa đánh giá tất cả đường tích hợp hoặc tình huống lỗi.

### 11.4. Gắn giới hạn với biện pháp

| Giới hạn | Tác động có thể có | Biện pháp hoặc điều kiện sử dụng |
| --- | --- | --- |
| Nhóm X có ít mẫu | Ước lượng hiệu năng không ổn định | Không dùng làm căn cứ tự động; thu thập thêm dữ liệu và đánh giá riêng |
| Dữ liệu mới khác schema | Dự đoán sai hoặc lỗi pipeline | Kiểm tra schema, từ chối đầu vào không hợp lệ |
| Calibration chưa tốt | Xác suất không phản ánh tần suất thực | Không dùng score làm xác suất; hiệu chỉnh và kiểm tra lại |
| Chưa đánh giá ngoài khu vực A | Không biết khả năng khái quát hóa | Giới hạn triển khai ở khu vực đã đánh giá |
| Độ trễ chưa được đo ở tải cao | Không bảo đảm SLA | Pilot tải giới hạn và theo dõi latency trước mở rộng |

## 12. Human oversight và trách nhiệm vận hành

Nếu mô hình hỗ trợ quyết định có ảnh hưởng đáng kể, model card cần mô tả vai trò của con người.

Các câu hỏi cần trả lời:

- Ai xem đầu ra và có đủ năng lực diễn giải không?
- Người dùng có thể bỏ qua hoặc ghi đè dự đoán không?
- Khi nào bắt buộc chuyển cấp cho người có thẩm quyền?
- Người dùng có được cung cấp thông tin về giới hạn không?
- Có quy trình khiếu nại, sửa dữ liệu hoặc xem xét lại không?
- Quyết định cuối cùng được ghi nhận và kiểm toán như thế nào?
- Ai chịu trách nhiệm giám sát mô hình và xử lý sự cố?

Human oversight phải có thực chất. Nếu người vận hành chỉ có nút xác nhận nhưng không đủ thời gian, thông tin hoặc quyền thay đổi quyết định, đó có thể là giám sát hình thức.

### 12.1. Automation boundary

Ghi rõ mô hình được phép tự động hóa đến đâu:

- Chỉ tạo điểm số để tham khảo.
- Sắp xếp thứ tự ưu tiên.
- Đưa ra gợi ý cần người xác nhận.
- Tự động xử lý các trường hợp rủi ro thấp đã được phê duyệt.
- Không được tự động đưa ra quyết định cuối cùng trong các trường hợp đã loại trừ.

Phạm vi tự động hóa phải được hỗ trợ bởi đánh giá phù hợp và quy trình kiểm soát. Nếu thay đổi automation boundary, cần đánh giá lại tác động và phê duyệt.

## 13. Privacy, security và quản trị dữ liệu

Model card nên tóm tắt các rủi ro liên quan đến dữ liệu và mô hình, không tiết lộ thông tin nhạy cảm.

### 13.1. Privacy

Ghi nhận:

- Dữ liệu có chứa thông tin cá nhân hoặc nhạy cảm không?
- Mục đích xử lý và cơ sở cho việc sử dụng dữ liệu đã được xác định chưa?
- Dữ liệu có được giảm thiểu, ẩn danh hoặc giả danh phù hợp không?
- Ai được truy cập dữ liệu và artifact?
- Có rủi ro ghi nhớ hoặc suy luận thông tin từ mô hình không?
- Quy trình lưu trữ, xóa và lưu giữ dữ liệu là gì?

Không công bố ví dụ đầu vào, log hoặc dự đoán có thể nhận diện cá nhân. Nếu cần ví dụ minh họa, hãy dùng dữ liệu tổng hợp hoặc dữ liệu đã được xử lý và kiểm tra rủi ro tái nhận diện.

### 13.2. Security

Tùy hệ thống, cần xem xét:

- Đầu vào độc hại hoặc được tạo để thao túng mô hình.
- Data poisoning hoặc nguồn dữ liệu không đáng tin.
- Model extraction, membership inference hoặc rò rỉ thông tin.
- Quyền truy cập model artifact và endpoint.
- Kiểm tra đầu vào, rate limiting, logging và quản lý secret.
- Quy trình cập nhật dependency và xử lý lỗ hổng.

Model card không cần chứa chi tiết khai thác có thể gây rủi ro. Có thể mô tả loại kiểm tra, kết quả tổng hợp và nơi quản lý chi tiết bảo mật theo quyền truy cập.

## 14. Monitoring, incident response và điều kiện dừng

Một mô hình sau triển khai cần được theo dõi liên tục vì phân phối dữ liệu, hành vi người dùng và quy trình nghiệp vụ có thể thay đổi.

### 14.1. Chỉ số giám sát

Tùy ứng dụng, có thể theo dõi:

- Chất lượng dữ liệu đầu vào, tỷ lệ thiếu và lỗi schema.
- Data drift và thay đổi prevalence.
- Metric khi nhãn thực tế đã có.
- Calibration drift và reliability theo nhóm.
- Tỷ lệ abstention, chuyển cấp hoặc ghi đè bởi con người.
- Độ trễ, throughput, lỗi endpoint và chi phí.
- Sự cố công bằng hoặc khiếu nại.

### 14.2. Điều kiện cảnh báo và dừng

Không nên chỉ nói “theo dõi thường xuyên”. Model card cần tham chiếu ngưỡng hoặc quy trình cụ thể:

- Metric chính giảm dưới mức chấp nhận đã định trước.
- Chênh lệch giữa các nhóm vượt ngưỡng cần điều tra.
- Calibration hoặc prevalence lệch đáng kể.
- Tỷ lệ đầu vào không hợp lệ tăng.
- Độ trễ hoặc lỗi hệ thống vượt SLA.
- Xuất hiện sự cố nghiêm trọng hoặc cách sử dụng ngoài phạm vi.

Ngưỡng phải được xác định theo mục tiêu, dữ liệu và mức rủi ro. Không dùng một con số phổ quát cho mọi hệ thống.

### 14.3. Incident response

Ghi rõ:

1. Ai nhận cảnh báo và phân loại sự cố?
2. Ai có quyền tạm dừng hoặc rollback?
3. Có phiên bản mô hình trước đó để quay lại không?
4. Dữ liệu, log và dự đoán nào cần lưu để điều tra?
5. Khi nào phải thông báo cho chủ sản phẩm, người dùng hoặc bộ phận quản trị?
6. Điều kiện nào phải được đáp ứng trước khi khôi phục?

## 15. Phân biệt model card, datasheet và system card

Ba tài liệu có phạm vi liên quan nhưng không thay thế nhau.

| Tài liệu | Đối tượng chính | Nội dung trọng tâm |
| --- | --- | --- |
| Model card | Một mô hình hoặc phiên bản mô hình | Intended use, dữ liệu, hiệu năng, fairness, giới hạn, giám sát |
| Datasheet for dataset | Một bộ dữ liệu | Nguồn, mục đích thu thập, thành phần, quy trình gán nhãn, giới hạn và cách sử dụng |
| System card | Một hệ thống AI hoàn chỉnh | Các thành phần mô hình, công cụ, luồng tương tác, biện pháp an toàn, đánh giá hệ thống và rủi ro tổng thể |

Một sản phẩm có thể cần cả ba. Model card mô tả mô hình cụ thể; datasheet mô tả dữ liệu; system card mô tả cách các thành phần kết hợp trong sản phẩm và tương tác với người dùng.

## 16. Cấu trúc đề xuất cho một model card

Không có một biểu mẫu duy nhất bắt buộc cho mọi lĩnh vực. Cấu trúc dưới đây là khung thực hành có thể điều chỉnh theo mức độ rủi ro và đối tượng đọc.

### 16.1. Tóm tắt

- Tên, phiên bản, ngày phát hành.
- Nhóm chịu trách nhiệm.
- Mô tả ngắn về nhiệm vụ.
- Trạng thái: nghiên cứu, thử nghiệm, pilot, sản xuất, ngừng sử dụng.
- Liên kết tới artifact, mã nguồn hoặc tài liệu liên quan theo quyền truy cập.

### 16.2. Intended use và out-of-scope use

- Mục đích sử dụng.
- Người dùng và người chịu tác động.
- Target population và bối cảnh.
- Vai trò đầu ra và automation boundary.
- Những cách sử dụng chưa đánh giá hoặc không được phép.

### 16.3. Dữ liệu và phương pháp

- Nguồn, thời gian, kích thước và định nghĩa nhãn.
- Chia train/validation/test.
- Tiền xử lý, resampling và feature engineering.
- Thuật toán, loss, siêu tham số và seed.
- Quy trình chọn mô hình và calibration.

### 16.4. Đánh giá

- Metric chính và lý do chọn.
- Baseline và thiết kế so sánh.
- Kết quả tổng thể và độ bất định.
- Kết quả theo nhóm.
- Calibration, robustness và stress tests.
- Các kiểm tra chưa thực hiện.

### 16.5. Rủi ro và giới hạn

- Known failure modes.
- Data limitations và population coverage.
- Fairness considerations.
- Privacy/security considerations.
- Giới hạn nhân quả, giải thích và khả năng khái quát hóa.

### 16.6. Vận hành và quản trị

- Human oversight và escalation.
- Monitoring metrics và cảnh báo.
- Điều kiện dừng, rollback và cập nhật.
- Chủ sở hữu mô hình và người phê duyệt.
- Lịch sử phiên bản và ngày rà soát tiếp theo.

## 17. Mẫu model card có thể điền

Mẫu sau dùng placeholder. Chỉ điền thông tin có bằng chứng; nếu chưa đánh giá, ghi “Chưa đánh giá” cùng kế hoạch hoặc điều kiện hạn chế phù hợp. Không tự điền số liệu minh họa thành kết quả thật.

~~~markdown
# Model Card: [Tên mô hình]

## 1. Model overview
- Model ID:
- Version:
- Status: [Research / Pilot / Production / Retired]
- Owner/team:
- Release date:
- Training date:
- Artifact or registry reference:
- Code/version reference:

## 2. Summary
[Mô tả nhiệm vụ, đầu ra và vai trò của mô hình trong quy trình.]

## 3. Intended use
- Primary use:
- Intended users:
- Target population:
- Deployment context:
- Prediction time:
- Decision supported:
- Human oversight:
- Automation boundary:

## 4. Out-of-scope use
- [Use case chưa đánh giá hoặc không được phép.]
- [Điều kiện dữ liệu/môi trường không phù hợp.]

## 5. Inputs and outputs
- Inputs and schema:
- Required fields:
- Units and valid ranges:
- Missing/invalid input handling:
- Outputs and interpretation:
- Threshold/calibration:

## 6. Data
- Data sources and collection period:
- Sample size and independent unit:
- Label definition and quality:
- Train/validation/test split:
- Class prevalence / population coverage:
- Preprocessing and sampling:
- Known data limitations:

## 7. Training
- Algorithm/model family:
- Objective/loss:
- Key hyperparameters:
- Search and selection procedure:
- Seeds/repeats:
- Software/hardware environment:

## 8. Evaluation
- Primary metric and rationale:
- Baselines:
- Test design and sample size:
- Overall results and uncertainty:
- Subgroup results and sample sizes:
- Calibration:
- Robustness/stress tests:
- Evaluations not performed:

## 9. Fairness and impact
- Groups assessed:
- Metrics and rationale:
- Results and uncertainty:
- Known limitations:
- Mitigations and review process:

## 10. Limitations and known failure modes
- [Failure mode, affected conditions, impact, mitigation.]

## 11. Privacy and security
- Data sensitivity and access controls:
- Privacy considerations:
- Security tests and mitigations:

## 12. Monitoring and incident response
- Monitoring metrics:
- Alert thresholds/process:
- Escalation owner:
- Stop/rollback criteria:
- Update/retraining policy:

## 13. Governance
- Technical owner:
- Product/business owner:
- Reviewer/approver:
- Approval date and scope:
- Next review date:

## 14. Change log
| Version | Date | Change | Re-evaluation performed | Approver |
|---|---|---|---|---|
~~~

## 18. Ví dụ minh họa cách xác định phạm vi

Giả sử một mô hình phân loại yêu cầu hỗ trợ thành hai nhóm ưu tiên cao và thông thường. Đây là ví dụ giả định để minh họa cách viết phạm vi, không phải kết quả của một hệ thống thật.

### 18.1. Mô tả mục đích phù hợp

> Mô hình tạo điểm ưu tiên cho yêu cầu hỗ trợ dựa trên nội dung và metadata có sẵn tại thời điểm tiếp nhận. Điểm số được dùng để hỗ trợ nhân viên sắp xếp hàng đợi. Nhân viên có thể xem nội dung, điều chỉnh thứ tự và chuyển cấp trường hợp khẩn cấp theo quy trình nghiệp vụ.

### 18.2. Phạm vi chưa được chứng minh

- Chưa có bằng chứng cho các ngôn ngữ không nằm trong tập đánh giá.
- Chưa đánh giá đầy đủ yêu cầu có hình ảnh hoặc tệp đính kèm đặc biệt.
- Không dùng điểm số để từ chối hỗ trợ hoặc xác định quyền lợi của khách hàng.
- Không dùng điểm số làm kết luận về mức độ nghiêm trọng nếu chưa có xác minh của nhân viên.
- Không dùng mô hình khi metadata bắt buộc thiếu hoặc nguồn dữ liệu không tương thích.

### 18.3. Giám sát cần thiết

- Theo dõi tỷ lệ yêu cầu bị xếp sai ưu tiên.
- Đo hiệu năng theo kênh, ngôn ngữ và loại yêu cầu đã được phép đánh giá.
- Theo dõi tỷ lệ nhân viên ghi đè thứ tự do mô hình đề xuất.
- Kiểm tra drift về chủ đề yêu cầu và thời gian phản hồi.
- Chuyển người xử lý khi phát hiện tín hiệu khẩn cấp hoặc trường hợp ngoài phạm vi.

Điểm quan trọng của ví dụ là giới hạn vai trò của mô hình: nó hỗ trợ sắp xếp, còn nhân viên chịu trách nhiệm xử lý theo ngữ cảnh. Phạm vi này chỉ được mở rộng khi có bằng chứng đánh giá và quy trình quản trị tương ứng.

## 19. Kiểm tra tính đầy đủ của model card

Trước khi phát hành, người viết và người rà soát có thể dùng checklist sau:

- [ ] Tên, ID, phiên bản và trạng thái mô hình rõ ràng.
- [ ] Intended use cụ thể, có đối tượng sử dụng và bối cảnh.
- [ ] Target population được mô tả và liên hệ với dữ liệu đánh giá.
- [ ] Out-of-scope use và điều kiện không được dùng được nêu rõ.
- [ ] Vai trò đầu ra và automation boundary không mơ hồ.
- [ ] Schema đầu vào, đầu ra, đơn vị và thời điểm khả dụng được mô tả.
- [ ] Nguồn dữ liệu, nhãn, cách chia và giới hạn dữ liệu được ghi nhận.
- [ ] Metric chính có lý do lựa chọn và baseline phù hợp.
- [ ] Kết quả có cỡ mẫu, độ bất định và thiết kế đánh giá.
- [ ] Hiệu năng theo nhóm được kiểm tra hoặc ghi rõ chưa đánh giá.
- [ ] Fairness metrics được chọn theo bối cảnh, không tuyên bố công bằng chung chung.
- [ ] Calibration và robustness được đánh giá khi phù hợp với đầu ra.
- [ ] Known failure modes đi kèm điều kiện và biện pháp giảm thiểu.
- [ ] Human oversight, escalation và quyền ghi đè được mô tả.
- [ ] Privacy, security và quyền truy cập được xem xét.
- [ ] Monitoring, cảnh báo, dừng và rollback có chủ sở hữu.
- [ ] Phiên bản dữ liệu, mã, artifact và môi trường có thể truy xuất.
- [ ] Người rà soát, người phê duyệt và ngày rà soát tiếp theo được ghi.
- [ ] Mọi số liệu và tuyên bố đều có nguồn hoặc bằng chứng.

## 20. Quy trình tạo và cập nhật model card

1. **Xác định chủ sở hữu:** chỉ định người chịu trách nhiệm kỹ thuật và người chịu trách nhiệm nghiệp vụ.
2. **Thu thập bằng chứng:** lấy thông tin từ hồ sơ dữ liệu, thí nghiệm, đánh giá, kiểm thử và vận hành đã được phê duyệt.
3. **Xác định phạm vi:** viết intended use, target population, out-of-scope và automation boundary.
4. **Tóm tắt mô hình:** mô tả ID, phiên bản, đầu vào, đầu ra và pipeline.
5. **Tổng hợp đánh giá:** trình bày metric, baseline, khoảng bất định và kết quả theo nhóm.
6. **Ghi giới hạn và rủi ro:** nêu failure modes, fairness, privacy, security và robustness.
7. **Định nghĩa vận hành:** monitoring, human oversight, escalation, stop criteria và rollback.
8. **Rà soát liên chức năng:** kỹ thuật, nghiệp vụ, dữ liệu, bảo mật, quyền riêng tư và quản trị theo mức rủi ro.
9. **Phê duyệt phạm vi:** ghi rõ ai phê duyệt, ngày và môi trường được phép sử dụng.
10. **Phát hành cùng phiên bản:** liên kết model card với artifact và cấu hình chính xác.
11. **Theo dõi thay đổi:** cập nhật khi dữ liệu, mô hình, threshold, mục đích hoặc môi trường thay đổi.
12. **Rà soát định kỳ:** kiểm tra lại bằng chứng, giới hạn và phạm vi sử dụng theo lịch đã định.

### 20.1. Khi nào phải cập nhật?

Nên tạo phiên bản model card mới hoặc cập nhật có kiểm soát khi:

- Mô hình hoặc pipeline tiền xử lý thay đổi.
- Dữ liệu huấn luyện hoặc định nghĩa nhãn thay đổi đáng kể.
- Metric, threshold hoặc calibration thay đổi.
- Target population, khu vực hoặc kênh triển khai mở rộng.
- Automation boundary hoặc người dùng dự kiến thay đổi.
- Xuất hiện drift, lỗi nghiêm trọng hoặc khiếu nại mới.
- Kết quả fairness, robustness hoặc security thay đổi.
- Có yêu cầu chính sách hoặc pháp lý mới.

Một thay đổi nhỏ về mã cũng có thể ảnh hưởng đầu ra nếu thay đổi cách tiền xử lý hoặc thư viện. Cần đánh giá mức ảnh hưởng trước khi quyết định có phải cập nhật model card và tái phê duyệt hay không.

## 21. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ liệt kê accuracy hoặc AUC | Người đọc không hiểu phạm vi, giới hạn và rủi ro | Bổ sung intended use, dữ liệu, fairness, reliability và vận hành |
| Intended use quá rộng | Người dùng áp dụng mô hình ngoài bằng chứng | Mô tả nhiệm vụ, đối tượng, thời điểm và bối cảnh cụ thể |
| Không nêu out-of-scope use | Dễ suy rộng năng lực và tự động hóa quá mức | Ghi rõ tình huống chưa đánh giá hoặc không được phép |
| Gọi score là xác suất | Người dùng hiểu sai mức tin cậy | Ghi rõ đầu ra và đánh giá calibration trước khi diễn giải xác suất |
| Chỉ báo cáo metric tổng thể | Che giấu nhóm hoạt động kém | Đánh giá theo nhóm và ghi cỡ mẫu, độ bất định |
| Tuyên bố mô hình công bằng vì một metric đạt ngưỡng | Bỏ qua trade-off và tác động quy trình | Nêu tiêu chí, nhóm, giới hạn và đánh giá định tính |
| Ghi “human in the loop” nhưng không có quyền can thiệp | Giám sát chỉ mang tính hình thức | Mô tả người chịu trách nhiệm, quyền ghi đè và quy trình escalation |
| Không nêu thời điểm đầu vào khả dụng | Có nguy cơ leakage hoặc không triển khai được | Ghi rõ prediction time và trường dữ liệu hợp lệ |
| Không gắn tài liệu với phiên bản artifact | Không biết kết quả áp dụng cho mô hình nào | Ghi model ID, version, checksum/registry reference |
| Dùng model card thay datasheet hoặc system card | Bỏ sót rủi ro của dữ liệu hoặc hệ thống tích hợp | Dùng tài liệu bổ sung theo đúng phạm vi |
| Không cập nhật sau khi đổi mục đích | Tài liệu không còn phản ánh cách dùng thật | Trigger review khi intended use hoặc deployment đổi |
| Điền các mục chưa biết bằng giả định | Tạo cảm giác đã có bằng chứng | Ghi “Chưa đánh giá”, giới hạn và kế hoạch bổ sung |

## 22. Bài tập tự luyện

### Bài 1 — Viết intended use

Một mô hình dự đoán khả năng khách hàng hủy dịch vụ trong 30 ngày tới. Nhóm sản phẩm muốn dùng điểm số để hỗ trợ nhân viên chăm sóc khách hàng chọn trường hợp cần liên hệ trước.

1. Viết một mô tả intended use có nêu nhiệm vụ, người dùng, thời điểm và vai trò đầu ra.
2. Nêu hai cách sử dụng cần đưa vào out-of-scope nếu chưa được đánh giá.
3. Vì sao không nên mô tả mô hình là công cụ tự động quyết định khách hàng nào bị cắt dịch vụ?

### Bài 2 — Xác định target population

Mô hình được huấn luyện trên dữ liệu khách hàng dùng ứng dụng di động trong 12 tháng, nhưng sản phẩm muốn dùng cho cả khách hàng web và khách hàng tại cửa hàng.

1. Target population dự kiến rộng hơn dữ liệu train ở điểm nào?
2. Cần đánh giá riêng những nhóm hoặc kênh nào?
3. Nếu chưa có dữ liệu web và cửa hàng, model card cần ghi gì?
4. Có thể mở rộng intended use chỉ vì metric tổng thể trên mobile cao không?

### Bài 3 — Báo cáo fairness

Một mô hình có recall 0,82 ở nhóm A và 0,68 ở nhóm B. Nhóm B có 40 mẫu test, nhóm A có 2.000 mẫu.

1. Vì sao không nên kết luận chắc chắn rằng mô hình đối xử bất công chỉ từ hai điểm này?
2. Cần bổ sung thông tin nào về độ bất định và chất lượng nhãn?
3. Nêu hai hướng điều tra nguyên nhân chênh lệch.
4. Nếu không đủ dữ liệu để kết luận, model card nên ghi như thế nào?

### Bài 4 — Xác định automation boundary

Một mô hình phát hiện yêu cầu hỗ trợ có dấu hiệu khẩn cấp. Nhóm muốn tự động chuyển tất cả yêu cầu có score trên 0,9 cho một nhóm chuyên trách.

1. Cần kiểm tra những yếu tố nào trước khi cho phép tự động chuyển?
2. Ai chịu trách nhiệm khi mô hình bỏ sót một yêu cầu khẩn cấp?
3. Cần có fallback nào khi đầu vào thiếu hoặc mô hình không hoạt động?
4. Model card cần mô tả quyền ghi đè và escalation ra sao?

### Bài 5 — Khi nào cập nhật model card?

Sau khi phát hành, nhóm thay đổi từ Logistic Regression sang Gradient Boosting, bổ sung một nguồn dữ liệu mới và mở rộng sang khu vực khác. Metric tổng thể gần như không đổi.

1. Vì sao vẫn phải rà soát model card?
2. Những phần nào cần đánh giá lại?
3. Có cần đổi version và ghi change log không?
4. Vì sao metric tổng thể gần như không đổi chưa đủ chứng minh phạm vi mới an toàn?

### Đáp án tự đối chiếu

**Bài 1:** Có thể viết: “Mô hình ước lượng khả năng hủy dịch vụ trong 30 ngày tiếp theo từ dữ liệu có sẵn tại thời điểm tạo điểm số. Điểm số hỗ trợ nhân viên chăm sóc khách hàng ưu tiên liên hệ; nhân viên xem xét ngữ cảnh và quyết định hành động.” Out-of-scope có thể gồm tự động chấm dứt dịch vụ hoặc dùng điểm số để từ chối quyền lợi khi chưa đánh giá. Không nên tự động cắt dịch vụ vì intended use chỉ là hỗ trợ liên hệ và mô hình chưa được đánh giá cho quyết định đó.

**Bài 2:** Dữ liệu train chỉ có mobile trong 12 tháng, còn intended population có web và cửa hàng. Cần đánh giá riêng theo kênh, nguồn và có thể theo giai đoạn thời gian. Nếu chưa có dữ liệu đại diện, ghi rõ các kênh đó chưa được đánh giá và giới hạn sử dụng trong phạm vi mobile đã kiểm tra. Metric mobile cao không chứng minh khả năng hoạt động trên kênh khác.

**Bài 3:** Nhóm B có cỡ mẫu nhỏ nên recall ước lượng có thể dao động lớn. Cần khoảng tin cậy, số dương thật, quy trình lấy mẫu, độ nhất quán nhãn và phân tích các lát cắt liên quan. Có thể kiểm tra khác biệt về phân phối đầu vào, chất lượng nhãn, prevalence hoặc threshold. Nếu chưa đủ bằng chứng, ghi rõ chênh lệch quan sát được, cỡ mẫu nhỏ và kết luận chưa chắc chắn; không tuyên bố công bằng hoặc bất công một cách tuyệt đối.

**Bài 4:** Cần kiểm tra recall của yêu cầu khẩn cấp, false negative, calibration, prevalence, tải của nhóm chuyên trách, độ trễ và kết quả theo nhóm/kênh. Cần chỉ định chủ sở hữu quy trình và người có trách nhiệm xử lý sự cố. Khi đầu vào thiếu hoặc endpoint lỗi, chuyển sang hàng đợi kiểm tra thủ công hoặc quy trình an toàn đã định. Model card phải ghi ai nhận cảnh báo, ai có quyền ghi đè, cách chuyển cấp và điều kiện dừng tự động.

**Bài 5:** Mô hình, nguồn dữ liệu và target population đều thay đổi, nên bằng chứng cũ không tự động áp dụng. Cần đánh giá lại hiệu năng tổng thể/theo nhóm, chất lượng dữ liệu, calibration, robustness, fairness, privacy và điều kiện vận hành ở khu vực mới. Cần đổi version hoặc ít nhất ghi change log có thể truy xuất. Metric tổng thể có thể che giấu suy giảm ở nhóm/kênh mới và không chứng minh dữ liệu mới phù hợp.

## 23. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Model card | Tài liệu có cấu trúc mô tả mô hình, bằng chứng, giới hạn và điều kiện sử dụng |
| Intended use | Mục đích, người dùng và bối cảnh mà mô hình được thiết kế/đánh giá |
| Out-of-scope use | Tình huống chưa được đánh giá hoặc không được phép áp dụng |
| Target population | Quần thể mà dự đoán dự kiến áp dụng |
| Automation boundary | Phạm vi quyết định được phép tự động hóa |
| Model performance | Kết quả metric trong thiết kế đánh giá cụ thể |
| Subgroup evaluation | Đánh giá hiệu năng và rủi ro theo nhóm |
| Calibration | Mức phù hợp giữa xác suất dự đoán và tần suất thực tế |
| Known failure modes | Điều kiện hoặc kiểu đầu vào mô hình thường thất bại |
| Human oversight | Vai trò, quyền can thiệp và trách nhiệm của con người |
| Datasheet | Tài liệu mô tả bộ dữ liệu và quy trình tạo dữ liệu |
| System card | Tài liệu mô tả hệ thống AI hoàn chỉnh và các rủi ro ở cấp hệ thống |
| Monitoring | Theo dõi chất lượng, drift, sự cố và điều kiện vận hành |
| Change log | Lịch sử thay đổi và đánh giá lại theo phiên bản |

**Kết luận:** Model card giúp người dùng hiểu mô hình được thiết kế cho mục đích nào, bằng chứng nào hỗ trợ việc sử dụng và những giới hạn nào phải được tôn trọng. Một model card tốt xác định rõ intended use, out-of-scope use, target population, đầu vào/đầu ra, hiệu năng tổng thể và theo nhóm, fairness, reliability, known failure modes, human oversight và monitoring. Tài liệu phải gắn với phiên bản mô hình cụ thể, được cập nhật khi dữ liệu, mô hình hoặc phạm vi triển khai thay đổi. Model card hỗ trợ minh bạch và quản trị; nó không thay thế đánh giá tác động, kiểm tra độc lập hay phê duyệt cần thiết.
