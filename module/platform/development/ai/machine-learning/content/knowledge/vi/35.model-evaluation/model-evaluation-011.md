# Trình bày kết quả cùng baseline, khoảng tin cậy và giới hạn

## 1. Vì sao một con số điểm số là chưa đủ?

Một mô hình đạt accuracy 92% nghe có vẻ tốt, nhưng con số đó chưa trả lời được nhiều câu hỏi quan trọng: mô hình có tốt hơn cách làm đơn giản hiện tại không, kết quả có ổn định khi lấy mẫu dữ liệu khác không, chênh lệch có đủ lớn để tạo giá trị thực tế không, và mô hình có hoạt động tốt trên nhóm người dùng quan trọng hay không?

Một báo cáo đánh giá đáng tin cậy cần đặt kết quả trong bối cảnh. Tối thiểu, báo cáo nên trình bày:

- **Baseline:** mốc so sánh có ý nghĩa, đại diện cho cách làm hiện tại hoặc một phương pháp đơn giản.
- **Metric:** thước đo phản ánh đúng mục tiêu và chi phí sai lầm của bài toán.
- **Ước lượng điểm:** hiệu năng đo được trên dữ liệu đánh giá chưa dùng để huấn luyện hoặc chọn mô hình.
- **Độ bất định:** khoảng tin cậy hoặc phân tích biến thiên phù hợp với thiết kế lấy mẫu.
- **Giới hạn:** điều kiện dữ liệu, phạm vi áp dụng, sai số còn lại và những tình huống chưa được đánh giá.

Trong mô-đun **AI_MACHINE_LEARNING**, việc trình bày kết quả cùng baseline, khoảng tin cậy và giới hạn giúp biến một kết quả huấn luyện thành bằng chứng có thể kiểm tra và dùng để ra quyết định. Mục tiêu không phải làm báo cáo trông ấn tượng hơn, mà là để người đọc hiểu kết quả thực sự hỗ trợ kết luận nào.

Sau bài học, bạn có thể:

- Chọn baseline phù hợp và thiết kế phép so sánh công bằng.
- Báo cáo metric trên tập đánh giá độc lập cùng kích thước mẫu.
- Phân biệt khoảng tin cậy của một metric với độ biến thiên giữa các fold hoặc seed.
- Tính khoảng tin cậy Wilson cho accuracy và bootstrap CI cho metric tổng quát.
- Ước lượng khoảng tin cậy của chênh lệch giữa mô hình và baseline bằng paired bootstrap.
- Phân biệt ý nghĩa thống kê với ý nghĩa thực tế.
- Trình bày kết quả theo nhóm, nêu giới hạn và tránh tuyên bố vượt quá bằng chứng.

## 2. Baseline là gì và vì sao cần baseline?

**Baseline** là phương pháp tham chiếu để biết mô hình mới có cải thiện so với một lựa chọn hợp lý hay không. Một metric riêng lẻ không có ý nghĩa đầy đủ nếu thiếu mốc so sánh.

Ví dụ, mô hình phân loại đạt accuracy 90% có thể rất tốt nếu baseline đạt 70%, nhưng gần như không tạo cải thiện nếu hệ thống hiện tại đã đạt 89,8%. Với dữ liệu mất cân bằng, accuracy 90% thậm chí có thể chỉ tương đương với việc luôn dự đoán lớp đa số.

### 2.1. Các loại baseline

| Loại baseline | Ví dụ | Khi hữu ích |
| --- | --- | --- |
| Baseline ngây thơ (naive) | Luôn dự đoán lớp phổ biến nhất; dự đoán giá trị trung bình | Kiểm tra mô hình có học được điều gì vượt qua quy tắc đơn giản nhất không |
| Baseline ngẫu nhiên có kiểm soát | Chọn lớp theo phân phối lớp hoặc xếp hạng ngẫu nhiên | Làm mốc tham khảo cho một quy trình không dùng tín hiệu dự báo |
| Baseline theo quy tắc nghiệp vụ | Ngưỡng, luật chuyên gia, bộ lọc đang vận hành | So sánh với cách giải quyết thực tế hiện tại |
| Baseline truyền thống | Logistic Regression, cây nông, hồi quy tuyến tính | Kiểm tra mô hình phức tạp có tạo thêm giá trị không |
| Baseline sản xuất | Phiên bản mô hình hoặc hệ thống đang được sử dụng | Đánh giá lợi ích của việc thay thế hệ thống hiện tại |

Không phải lúc nào baseline đơn giản nhất cũng là baseline quan trọng nhất. Khi mục tiêu là quyết định có thay hệ thống đang vận hành hay không, baseline sản xuất thường là mốc so sánh chính; naive baseline vẫn hữu ích như một kiểm tra bổ sung.

### 2.2. Chọn baseline phù hợp

Một baseline tốt cần đáp ứng các yêu cầu:

1. **Có liên quan tới quyết định:** nó đại diện cho lựa chọn mà nhóm thực sự có thể sử dụng.
2. **Được xác định trước khi xem kết quả test:** tránh chọn một baseline yếu chỉ để làm mô hình mới trông tốt hơn.
3. **Dùng cùng dữ liệu đánh giá:** mô hình mới và baseline phải được đo trên cùng các quan sát hoặc cùng quy trình chia dữ liệu.
4. **Không nhận thông tin tương lai:** baseline cũng phải tuân thủ ranh giới train, validation và test.
5. **Có ngân sách hợp lý:** nếu baseline được tinh chỉnh, cần mô tả cách tinh chỉnh và tránh dành nỗ lực không cân xứng.

Nếu baseline là hệ thống hiện tại, cần lưu phiên bản, thời điểm, cấu hình và nguồn dự đoán. Nếu baseline là quy tắc nghiệp vụ, cần mô tả rõ quy tắc và cách xử lý trường hợp thiếu dữ liệu.

### 2.3. So sánh trên cùng các mẫu

Khi có thể, hãy tạo dự đoán của mô hình mới và baseline trên cùng một tập test. Cách so sánh này có tính ghép cặp (paired comparison): mỗi mẫu được chấm bởi cả hai phương pháp.

Ví dụ, nếu mô hình mới và baseline được đánh giá trên hai tập test khác nhau, chênh lệch điểm số có thể đến từ độ khó khác nhau của hai tập. Khi dùng cùng các mẫu, biến thiên do thành phần mẫu được kiểm soát tốt hơn và ta có thể phân tích trực tiếp chênh lệch theo từng quan sát.

## 3. Chọn metric theo mục tiêu bài toán

Metric phải phản ánh loại sai lầm mà hệ thống cần hạn chế. Không có một metric tốt nhất cho mọi bài toán.

### 3.1. Phân loại

| Metric | Diễn giải | Khi nên dùng |
| --- | --- | --- |
| Accuracy | Tỷ lệ dự đoán đúng | Lớp tương đối cân bằng và chi phí lỗi các lớp tương tự nhau |
| Precision | Trong các dự đoán dương, tỷ lệ thực sự dương | Báo động giả hoặc can thiệp nhầm có chi phí cao |
| Recall / Sensitivity | Trong các mẫu dương thật, tỷ lệ được phát hiện | Bỏ sót trường hợp dương có chi phí cao |
| Specificity | Trong các mẫu âm thật, tỷ lệ được nhận diện đúng | Cần kiểm soát dương tính giả |
| F1-score | Trung bình điều hòa của precision và recall | Cần cân bằng precision và recall tại một ngưỡng |
| Balanced accuracy | Trung bình recall theo lớp | Dữ liệu mất cân bằng |
| ROC AUC | Khả năng xếp hạng mẫu dương cao hơn mẫu âm qua các ngưỡng | Quan tâm chất lượng xếp hạng tổng thể |
| Average precision / PR AUC | Tóm tắt precision-recall qua các ngưỡng | Lớp dương hiếm và chất lượng phát hiện lớp dương quan trọng |
| Log loss | Chất lượng xác suất dự đoán, phạt mạnh dự đoán tự tin nhưng sai | Cần xác suất có ý nghĩa và đánh giá calibration |

Với phân loại nhị phân, precision, recall và F1 phụ thuộc ngưỡng chuyển xác suất thành nhãn. Nếu ngưỡng được chọn bằng validation, phải cố định ngưỡng trước khi đánh giá test. Không chọn lại ngưỡng trên test để cải thiện báo cáo.

### 3.2. Hồi quy

| Metric | Diễn giải | Điểm cần lưu ý |
| --- | --- | --- |
| MAE | Sai số tuyệt đối trung bình | Dễ diễn giải theo đơn vị của biến mục tiêu, ít nhạy với ngoại lệ hơn RMSE |
| MSE | Bình phương sai số trung bình | Đơn vị bị bình phương, phạt mạnh lỗi lớn |
| RMSE | Căn bậc hai MSE | Cùng đơn vị với biến mục tiêu, nhạy với lỗi lớn |
| R² | Mức cải thiện so với dự đoán bằng trung bình trên tập được đánh giá | Có thể âm trên test; không phải tỷ lệ phần trăm dự đoán đúng |
| MAPE | Sai số phần trăm tuyệt đối trung bình | Không ổn định khi giá trị thật bằng hoặc gần 0 |

Nên báo cáo metric chính cùng một vài metric bổ sung có ý nghĩa. Ví dụ, MAE cho biết sai số điển hình theo đơn vị thực tế, còn RMSE cho biết mức độ ảnh hưởng của các lỗi lớn.

### 3.3. Metric phải gắn với chi phí thực tế

Nếu một lỗi âm tính giả nghiêm trọng hơn nhiều so với dương tính giả, accuracy hoặc F1 có thể chưa đủ. Hãy mô tả ma trận nhầm lẫn, chi phí từng loại lỗi, ngưỡng ra quyết định và cách chọn ngưỡng.

Trong bài toán xếp hạng, có thể cần Precision@k, Recall@k, NDCG hoặc MAP. Trong dự báo chuỗi thời gian, cần đánh giá theo chân trời dự báo và mốc thời gian. Chọn metric theo cách hệ thống được sử dụng, không chỉ theo metric có điểm số đẹp.

## 4. Thiết kế đánh giá trước khi tính điểm

Một kết quả chỉ đáng tin khi dữ liệu đánh giá phản ánh đúng tình huống triển khai.

### 4.1. Phân biệt train, validation và test

- **Train:** dùng để fit tham số mô hình.
- **Validation:** dùng để chọn siêu tham số, đặc trưng, ngưỡng hoặc cấu hình.
- **Test:** dùng để ước lượng hiệu năng cuối cùng sau khi các quyết định đã được chốt.

Không dùng test để chọn mô hình, ngưỡng hoặc cách tiền xử lý. Nếu đã xem kết quả test rồi thay đổi mô hình, test không còn là một đánh giá độc lập cho quyết định mới.

### 4.2. Chia dữ liệu theo cách tạo dữ liệu

| Dữ liệu | Nguyên tắc chia |
| --- | --- |
| Mẫu độc lập, phân loại | Stratified split có thể giữ tỷ lệ lớp |
| Nhiều mẫu của cùng người dùng hoặc thiết bị | Chia theo nhóm để nhóm không xuất hiện ở cả train và test nếu mục tiêu là tổng quát hóa sang nhóm mới |
| Chuỗi thời gian | Train ở quá khứ, test ở tương lai |
| Dữ liệu theo địa điểm | Cân nhắc giữ địa điểm chưa thấy ở test nếu triển khai sang vùng mới |
| Dữ liệu theo nhiều nguồn | Chia theo nguồn nếu nguồn mới là tình huống cần dự đoán |

Chia ngẫu nhiên theo hàng có thể tạo rò rỉ khi các hàng có quan hệ phụ thuộc. Ví dụ, bản ghi của cùng một khách hàng ở cả train và test có thể làm kết quả cao hơn khả năng dự đoán cho khách hàng mới.

### 4.3. Khóa quy trình trước khi đánh giá

Trước khi mở test, cần xác định:

- Phiên bản dữ liệu và quy tắc loại mẫu.
- Mã nguồn, phiên bản thư viện và cấu hình mô hình.
- Baseline và metric chính.
- Ngưỡng quyết định nếu metric phụ thuộc ngưỡng.
- Cách xử lý thiếu dữ liệu và mẫu không hợp lệ.
- Quy tắc chia dữ liệu và đơn vị lấy mẫu.
- Phân tích phụ theo nhóm nào là cần thiết.

Việc khóa quy trình giảm nguy cơ vô tình tối ưu theo kết quả test và giúp tái lập báo cáo.

## 5. Ước lượng điểm và độ bất định

### 5.1. Ước lượng điểm

Ước lượng điểm (point estimate) là một con số tính từ tập đánh giá. Ví dụ, nếu 180 trong 200 mẫu được phân loại đúng thì accuracy là:

\[
\hat p=\frac{180}{200}=0.90.
\]

Điểm 0,90 mô tả tập mẫu đã quan sát. Nếu lấy một mẫu khác từ cùng quần thể, accuracy có thể thay đổi. Khoảng tin cậy giúp mô tả một phần độ bất định do lấy mẫu.

### 5.2. Khoảng tin cậy 95% có nghĩa gì?

Trong cách diễn giải tần suất, nếu lặp lại quy trình lấy mẫu và xây dựng khoảng tin cậy rất nhiều lần, khoảng 95% các khoảng được tạo theo phương pháp đúng sẽ bao phủ tham số quần thể cố định.

Sau khi đã quan sát dữ liệu và tính được một khoảng cụ thể, không nên diễn giải rằng tham số thật có xác suất 95% nằm trong khoảng đó theo nghĩa tần suất. Khoảng tin cậy phản ánh độ bất định của quy trình ước lượng dưới các giả định lấy mẫu.

Khoảng tin cậy không sửa được dữ liệu lệch, rò rỉ, nhãn sai hoặc tập test không đại diện. Một khoảng rất hẹp trên tập dữ liệu sai lệch vẫn có thể tạo ra kết luận sai.

### 5.3. Khoảng tin cậy khác độ lệch chuẩn giữa các fold

Các báo cáo thường nhầm lẫn ba loại biến thiên:

| Đại lượng | Nó phản ánh điều gì? | Cách trình bày |
| --- | --- | --- |
| Độ lệch chuẩn giữa các fold | Kết quả thay đổi thế nào qua các fold của một quy trình CV | Mean ± SD qua fold, ghi rõ số fold |
| Biến thiên giữa các seed | Kết quả thay đổi thế nào do khởi tạo hoặc ngẫu nhiên huấn luyện | Mean ± SD hoặc phân phối qua các seed |
| Khoảng tin cậy trên test | Độ bất định của metric do lấy mẫu các quan sát đánh giá | Metric và khoảng tin cậy, kèm phương pháp tính |

Mean ± SD qua 5 fold không tự động là khoảng tin cậy 95%. Các fold có tập huấn luyện chồng lấp nên các điểm số cũng không độc lập hoàn toàn. Nếu báo cáo CV, hãy ghi rõ đó là trung bình và độ lệch chuẩn giữa fold, trừ khi đã dùng một phương pháp suy luận thống kê phù hợp.

### 5.4. Hai nguồn bất định khác nhau

Khoảng tin cậy bootstrap trên test thường mô tả biến thiên do lấy mẫu các quan sát đánh giá, với mô hình đã được huấn luyện và cố định. Nó không tự động bao gồm biến thiên do:

- Chọn tập huấn luyện khác.
- Khởi tạo ngẫu nhiên khác.
- Chọn siêu tham số khác.
- Thay đổi quy trình tiền xử lý.
- Thay đổi phân phối dữ liệu trong tương lai.

Nếu cần đánh giá cả biến thiên do huấn luyện, hãy lặp lại quy trình huấn luyện trên nhiều seed hoặc nhiều lần chia train, đồng thời mô tả riêng cách tổng hợp. Không gộp mọi nguồn bất định vào một khoảng duy nhất mà không giải thích.

## 6. Khoảng tin cậy cho accuracy bằng Wilson interval

Accuracy trên một tập test có thể xem là tỷ lệ thành công trong \(n\) phép thử nhị phân, nếu các quan sát độc lập và được lấy mẫu phù hợp. Gọi \(\hat p\) là accuracy quan sát và \(z\) là phân vị chuẩn tương ứng với mức tin cậy mong muốn.

Khoảng Wilson có tâm:

\[
c=\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}},
\]

và nửa độ rộng:

\[
h=\frac{z}{1+\frac{z^2}{n}}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}.
\]

Khoảng tin cậy là:

\[
[c-h,\;c+h].
\]

Wilson thường có hành vi tốt hơn xấp xỉ Wald đơn giản \(\hat p\pm z\sqrt{\hat p(1-\hat p)/n}\), đặc biệt khi tỷ lệ gần 0 hoặc 1 và mẫu không lớn.

### 6.1. Ví dụ

Một mô hình phân loại đúng 180 trong 200 mẫu test. Accuracy quan sát là 0,90. Với mức tin cậy 95%, dùng \(z\approx1,96\), Wilson interval xấp xỉ:

\[
[0.851,\;0.934].
\]

Khoảng này cho thấy độ bất định do số lượng mẫu test hữu hạn. Nếu cần đánh giá thêm độ bất định của quá trình huấn luyện, phải thiết kế thí nghiệm bổ sung.

## 7. Bootstrap cho metric phức tạp

Với F1, MAE, AUC hoặc metric không có công thức khoảng tin cậy đơn giản phù hợp, bootstrap là một lựa chọn thực dụng.

### 7.1. Ý tưởng bootstrap

Giả sử tập test có \(n\) quan sát. Một lần bootstrap tạo tập giả lập bằng cách lấy ngẫu nhiên \(n\) chỉ số từ tập test, có hoàn lại. Một số mẫu gốc có thể xuất hiện nhiều lần, một số mẫu không xuất hiện trong lần lấy đó.

Quy trình:

1. Tính metric trên tập test gốc.
2. Lặp \(B\) lần: lấy mẫu bootstrap, tính metric trên mẫu đó.
3. Thu được phân phối thực nghiệm gồm \(B\) giá trị metric.
4. Lấy các phân vị \(\alpha/2\) và \(1-\alpha/2\) làm khoảng bootstrap percentile ở mức tin cậy \(1-\alpha\).

Với khoảng 95%, hai phân vị thường là 2,5% và 97,5%. Có các biến thể như basic, studentized hoặc BCa; percentile bootstrap dễ triển khai nhưng không phải lúc nào cũng có độ bao phủ tốt nhất.

### 7.2. Paired bootstrap khi so sánh hai mô hình

Nếu mô hình A và baseline B được đánh giá trên cùng mẫu, cần giữ cặp dự đoán khi bootstrap. Ở mỗi lần lặp, lấy một vector chỉ số chung rồi dùng đúng vector đó cho nhãn thật, dự đoán A và dự đoán B.

Định nghĩa chênh lệch:

\[
\Delta=M_A-M_B,
\]

trong đó \(M\) là metric và chiều lớn hơn hoặc nhỏ hơn tốt hơn đã được xác định trước. Tính \(\Delta_b\) trên từng mẫu bootstrap, sau đó lấy phân vị của phân phối \(\Delta_b\) để tạo khoảng tin cậy cho chênh lệch.

Khoảng tin cậy của chênh lệch thường hữu ích hơn việc chỉ đặt hai khoảng tin cậy riêng cạnh nhau. Hai mô hình có thể có khoảng tin cậy riêng chồng lấp nhưng chênh lệch ghép cặp vẫn được ước lượng khá chính xác vì hai mô hình mắc lỗi trên các mẫu liên quan.

### 7.3. Khi nào không được bootstrap từng hàng độc lập?

Bootstrap thông thường giả định đơn vị lấy mẫu độc lập và có thể hoán đổi theo thiết kế. Nếu dữ liệu có cấu trúc phụ thuộc, cần lấy mẫu đúng đơn vị:

- Nhiều bản ghi của cùng người dùng: bootstrap theo người dùng hoặc nhóm.
- Dữ liệu theo bệnh viện, cửa hàng hoặc thiết bị: bootstrap theo cụm phù hợp.
- Chuỗi thời gian: dùng block bootstrap hoặc thiết kế đánh giá theo thời gian; không xáo trộn tùy tiện từng hàng.
- Dữ liệu phân tầng: có thể bootstrap trong từng tầng để giữ thiết kế lấy mẫu.

Lấy mẫu sai đơn vị có thể làm khoảng tin cậy hẹp giả tạo vì các quan sát phụ thuộc bị xem như nhiều bằng chứng độc lập.

## 8. Ý nghĩa thống kê và ý nghĩa thực tế

Một chênh lệch có thể khác 0 theo một phép kiểm định nhưng quá nhỏ để tạo giá trị vận hành. Ngược lại, một cải thiện thực tế lớn nhưng khoảng tin cậy rộng có thể cần thêm dữ liệu trước khi triển khai.

Khi so sánh mô hình với baseline, hãy xem:

1. **Độ lớn hiệu ứng:** metric tăng hoặc giảm bao nhiêu đơn vị?
2. **Khoảng tin cậy của chênh lệch:** dữ liệu còn tương thích với những mức cải thiện nào?
3. **Ngưỡng giá trị thực tế:** mức cải thiện tối thiểu nào đủ bù chi phí thay đổi?
4. **Chi phí và rủi ro:** mô hình mới có tăng độ trễ, chi phí, độ phức tạp hoặc tỷ lệ lỗi nghiêm trọng không?
5. **Độ ổn định:** kết quả có giữ được qua seed, thời gian và các nhóm dữ liệu không?

Ví dụ, nếu mô hình mới tăng F1 thêm 0,002 nhưng làm thời gian suy luận tăng gấp 5 lần, cải thiện đó có thể không đáng với hệ thống có giới hạn độ trễ. Nếu recall của một nhóm quan trọng tăng đáng kể mà precision gần như giữ nguyên, giá trị thực tế có thể cao hơn mức tăng trung bình toàn bộ.

Không nên kết luận “hai mô hình tương đương” chỉ vì khoảng tin cậy của chênh lệch chứa 0. Để chứng minh mức chênh lệch nằm trong vùng không đáng kể, cần định nghĩa trước biên tương đương hoặc biên không thua kém và dùng thiết kế kiểm định phù hợp.

## 9. Báo cáo theo nhóm và phân tích lỗi

Điểm trung bình toàn bộ dữ liệu có thể che giấu hiệu năng kém trên một nhóm nhỏ nhưng quan trọng. Tùy bài toán, nên đánh giá theo các lát cắt có cơ sở:

- Nhóm tuổi hoặc khu vực nếu được phép và phù hợp với mục tiêu.
- Loại thiết bị, kênh đầu vào hoặc nguồn dữ liệu.
- Khoảng thời gian hoặc mùa vụ.
- Nhóm có nhãn hiếm hoặc mức độ khó khác nhau.
- Nhóm có dữ liệu thiếu hoặc chất lượng đầu vào thấp.

Khi báo cáo theo nhóm, cần kèm số lượng mẫu và độ bất định. Một nhóm có 12 mẫu không nên được diễn giải với cùng độ chắc chắn như nhóm có 12.000 mẫu.

Ngoài metric tổng hợp, hãy xem các loại lỗi cụ thể:

- Confusion matrix cho phân loại.
- Phân phối residual và residual theo giá trị dự đoán cho hồi quy.
- Ví dụ false positive và false negative đại diện.
- Hiệu năng theo khoảng điểm tin cậy hoặc mức độ khó.
- Calibration nếu xác suất dự đoán được dùng để ra quyết định.

Phân tích lỗi cần bảo vệ dữ liệu nhạy cảm và tránh công bố các ví dụ có thể nhận diện cá nhân. Nếu nhóm nhỏ, cân nhắc gộp nhóm hợp lý hoặc không công bố thống kê có nguy cơ tiết lộ.

## 10. Giới hạn của kết quả cần trình bày

Một báo cáo tốt chủ động nêu những điều mà thí nghiệm chưa chứng minh được.

### 10.1. Giới hạn dữ liệu

- Tập test nhỏ hoặc không đại diện cho quần thể triển khai.
- Nhãn có nhiễu, thiếu hoặc được tạo theo quy trình có thiên lệch.
- Một số nhóm ít mẫu hoặc vắng mặt.
- Dữ liệu chỉ đến từ một thời điểm, khu vực hoặc nguồn.
- Các quan sát phụ thuộc nhau nhưng chưa được xử lý trong thiết kế chia dữ liệu.

### 10.2. Giới hạn phương pháp

- Chỉ thử một số baseline hoặc một miền siêu tham số hẹp.
- Kết quả nhạy với seed hoặc cách chia dữ liệu.
- Khoảng tin cậy chỉ mô tả biến thiên lấy mẫu theo giả định đã nêu.
- Metric không bao quát đầy đủ chi phí nghiệp vụ.
- Ngưỡng dự đoán được chọn trong validation có thể không còn tối ưu khi phân phối thay đổi.

### 10.3. Giới hạn triển khai

- Độ trễ và thông lượng chưa được đo trong môi trường thật.
- Chi phí lưu trữ, tính toán hoặc giám sát chưa được tính đầy đủ.
- Chưa kiểm tra drift dữ liệu và drift nhãn.
- Chưa đánh giá khả năng phục hồi khi đầu vào lỗi hoặc thiếu.
- Chưa có cơ chế theo dõi, rollback hoặc cập nhật mô hình.

Giới hạn không làm mất giá trị của kết quả. Chúng xác định phạm vi mà kết luận có thể áp dụng và thí nghiệm tiếp theo cần làm.

## 11. Cấu trúc bảng kết quả

Một bảng chính nên giúp người đọc so sánh mô hình và baseline mà không phải tìm số liệu ở nhiều nơi.

| Phương pháp | Metric chính | Ước lượng | Khoảng tin cậy 95% | Thời gian suy luận | Ghi chú |
| --- | --- | ---: | --- | ---: | --- |
| Baseline nghiệp vụ | F1-macro | ... | ... | ... ms/mẫu | Quy tắc/phiên bản ... |
| Baseline đơn giản | F1-macro | ... | ... | ... ms/mẫu | Dummy hoặc mô hình tuyến tính ... |
| Mô hình đề xuất | F1-macro | ... | ... | ... ms/mẫu | Phiên bản ... |

Nếu mục tiêu là chứng minh mô hình mới tốt hơn baseline, thêm bảng chênh lệch ghép cặp:

| So sánh | Chênh lệch metric | Khoảng tin cậy 95% của chênh lệch | Diễn giải |
| --- | ---: | --- | --- |
| Mô hình đề xuất − baseline nghiệp vụ | ... | [...] | ... |

Đừng ghi khoảng tin cậy nếu chưa tính. Nếu chỉ có kết quả cross-validation, hãy ghi rõ `mean ± SD qua K fold` thay vì gắn nhãn CI 95%.

## 12. Triển khai Python: baseline, Wilson interval và paired bootstrap

Ví dụ dưới đây dùng Logistic Regression làm mô hình đề xuất và DummyClassifier làm baseline đơn giản. `X_train`, `X_test`, `y_train`, `y_test` được giả định đã chia trước theo đúng cấu trúc dữ liệu. Pipeline giữ bước chuẩn hóa bên trong quy trình fit.

~~~python
import numpy as np
from statistics import NormalDist

from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def wilson_interval(successes, total, confidence=0.95):
    """Khoảng Wilson cho một tỷ lệ nhị thức, ví dụ accuracy."""
    if total <= 0:
        raise ValueError("total phải lớn hơn 0")
    if not 0 <= successes <= total:
        raise ValueError("successes phải nằm trong [0, total]")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence phải nằm trong (0, 1)")

    z = NormalDist().inv_cdf(0.5 + confidence / 2.0)
    p_hat = successes / total
    z2 = z * z
    denominator = 1.0 + z2 / total
    center = (p_hat + z2 / (2.0 * total)) / denominator
    half_width = (
        z
        * np.sqrt(p_hat * (1.0 - p_hat) / total + z2 / (4.0 * total**2))
        / denominator
    )
    return center - half_width, center + half_width


def macro_f1(y_true, y_pred):
    return f1_score(y_true, y_pred, average="macro", zero_division=0)


def paired_stratified_bootstrap_delta(
    y_true,
    pred_model,
    pred_baseline,
    metric,
    n_boot=5000,
    confidence=0.95,
    random_state=42,
):
    """CI bootstrap ghép cặp, lấy mẫu trong từng lớp của y_true.

    Phù hợp với các quan sát độc lập trong từng lớp. Nếu dữ liệu có nhóm
    hoặc phụ thuộc thời gian, cần thay bằng bootstrap theo cụm/block.
    """
    y_true = np.asarray(y_true)
    pred_model = np.asarray(pred_model)
    pred_baseline = np.asarray(pred_baseline)

    if not (len(y_true) == len(pred_model) == len(pred_baseline)):
        raise ValueError("y_true và hai vector dự đoán phải cùng độ dài")
    if len(y_true) == 0:
        raise ValueError("Tập đánh giá không được rỗng")
    if n_boot < 100:
        raise ValueError("Nên dùng ít nhất 100 lần bootstrap")

    class_indices = [
        np.flatnonzero(y_true == label)
        for label in np.unique(y_true)
    ]
    rng = np.random.default_rng(random_state)
    deltas = np.empty(n_boot, dtype=float)

    point_delta = metric(y_true, pred_model) - metric(y_true, pred_baseline)

    for b in range(n_boot):
        # Giữ số mẫu mỗi lớp và dùng cùng chỉ số cho cả hai mô hình.
        sampled_indices = np.concatenate([
            rng.choice(indices, size=len(indices), replace=True)
            for indices in class_indices
        ])
        rng.shuffle(sampled_indices)

        y_b = y_true[sampled_indices]
        model_b = pred_model[sampled_indices]
        baseline_b = pred_baseline[sampled_indices]
        deltas[b] = metric(y_b, model_b) - metric(y_b, baseline_b)

    alpha = 1.0 - confidence
    lower, upper = np.quantile(deltas, [alpha / 2.0, 1.0 - alpha / 2.0])
    return point_delta, (float(lower), float(upper))


# Mô hình đề xuất: scaler chỉ được fit trên dữ liệu train.
model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)
model.fit(X_train, y_train)

# Baseline đơn giản: luôn dự đoán lớp phổ biến nhất trong train.
baseline = DummyClassifier(strategy="most_frequent")
baseline.fit(X_train, y_train)

pred_model = model.predict(X_test)
pred_baseline = baseline.predict(X_test)

model_accuracy = accuracy_score(y_test, pred_model)
baseline_accuracy = accuracy_score(y_test, pred_baseline)
correct = int(np.sum(np.asarray(y_test) == pred_model))
accuracy_ci = wilson_interval(correct, len(y_test), confidence=0.95)

delta_f1, delta_f1_ci = paired_stratified_bootstrap_delta(
    y_true=y_test,
    pred_model=pred_model,
    pred_baseline=pred_baseline,
    metric=macro_f1,
    n_boot=5000,
    confidence=0.95,
    random_state=42,
)

print(f"Model accuracy:   {model_accuracy:.3f}")
print(f"Baseline accuracy:{baseline_accuracy:.3f}")
print(f"Model accuracy 95% Wilson CI: [{accuracy_ci[0]:.3f}, {accuracy_ci[1]:.3f}]")
print(f"Model macro-F1:   {macro_f1(y_test, pred_model):.3f}")
print(f"Baseline macro-F1:{macro_f1(y_test, pred_baseline):.3f}")
print(f"Delta macro-F1:   {delta_f1:.3f}")
print(f"Delta 95% paired bootstrap CI: [{delta_f1_ci[0]:.3f}, {delta_f1_ci[1]:.3f}]")
~~~

### 12.1. Diễn giải kết quả

- Wilson interval trong ví dụ mô tả độ bất định của accuracy của mô hình trên tập test, dưới giả định các mẫu đánh giá độc lập và đại diện.
- Paired stratified bootstrap lấy mẫu lại trong từng lớp thật để giữ số lượng mỗi lớp; cả hai mô hình dùng chung các chỉ số ở mỗi lần lặp.
- `delta_f1` được định nghĩa là F1 của mô hình mới trừ F1 của baseline. Giá trị dương có lợi cho mô hình mới.
- Nếu khoảng tin cậy của chênh lệch hoàn toàn lớn hơn 0, dữ liệu hỗ trợ chênh lệch dương theo phương pháp và giả định bootstrap đã chọn. Điều đó vẫn chưa tự chứng minh cải thiện đủ lớn để triển khai.
- Nếu khoảng chứa 0, kết quả chưa cung cấp bằng chứng rõ rằng chênh lệch khác 0; không có nghĩa hai mô hình chắc chắn tương đương.

Đoạn mã dùng bootstrap phân tầng theo nhãn thật và giả định mẫu độc lập trong từng lớp. Với dữ liệu nhóm hoặc chuỗi thời gian, phải thay cách lấy mẫu như đã nêu ở phần trước. Wilson interval cho accuracy cũng không thay thế đánh giá theo nhóm hay đánh giá drift.

## 13. Mẫu trình bày kết quả bằng văn bản

Một đoạn báo cáo có thể theo cấu trúc:

> Trên tập test gồm **N** quan sát được giữ riêng trước quá trình chọn siêu tham số, mô hình **[tên/phiên bản]** đạt **[metric chính] = [ước lượng]** (khoảng tin cậy 95%: **[cận dưới, cận trên]**). Baseline **[tên/phiên bản]** đạt **[điểm baseline]**. Chênh lệch ghép cặp của mô hình so với baseline là **[delta]** (khoảng tin cậy 95%: **[cận dưới, cận trên]**). Phép đánh giá sử dụng **[phương pháp CI]**, với đơn vị lấy mẫu là **[mẫu/nhóm/block]**. Kết quả cho thấy **[kết luận vừa đủ theo bằng chứng]**. Các giới hạn chính gồm **[giới hạn dữ liệu]**, **[giới hạn phương pháp]** và **[giới hạn triển khai]**.

Không điền một con số CI nếu chưa tính. Nếu chỉ chạy cross-validation, hãy thay phần CI bằng mô tả đúng như “trung bình ± độ lệch chuẩn qua 5 fold” và ghi rõ cách chia.

## 14. Checklist trước khi công bố kết quả

- [ ] Baseline đại diện cho một lựa chọn có ý nghĩa và được mô tả rõ.
- [ ] Mô hình và baseline được đánh giá trên cùng dữ liệu hoặc cùng quy trình chia.
- [ ] Metric chính phản ánh mục tiêu và chi phí lỗi.
- [ ] Test set không được dùng để chọn mô hình, siêu tham số hoặc ngưỡng.
- [ ] Quy tắc chia dữ liệu phù hợp với nhóm, thời gian và nguồn dữ liệu.
- [ ] Kích thước tập đánh giá và phân phối nhãn được báo cáo.
- [ ] Ước lượng điểm đi kèm khoảng tin cậy hoặc mô tả biến thiên phù hợp.
- [ ] Phương pháp CI, đơn vị lấy mẫu và giả định được nêu rõ.
- [ ] Chênh lệch với baseline được trình bày trực tiếp khi đó là câu hỏi chính.
- [ ] Ý nghĩa thực tế được xem xét cùng độ lớn hiệu ứng và chi phí triển khai.
- [ ] Các nhóm quan trọng và kiểu lỗi đáng chú ý được kiểm tra.
- [ ] Giới hạn dữ liệu, phương pháp và triển khai được công bố.
- [ ] Phiên bản dữ liệu, mã nguồn, thư viện và cấu hình đủ để tái lập.

## 15. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ báo cáo điểm của mô hình mới | Không biết cải thiện so với lựa chọn nào | Thêm baseline có ý nghĩa |
| Chọn baseline yếu sau khi xem test | Làm mức cải thiện trông lớn giả tạo | Xác định baseline trước khi đánh giá cuối |
| So sánh hai mô hình trên hai tập khác nhau | Chênh lệch bị lẫn với độ khó mẫu | Dùng cùng tập đánh giá và paired comparison khi phù hợp |
| Chỉ báo cáo accuracy trên dữ liệu mất cân bằng | Che giấu việc bỏ sót lớp hiếm | Thêm precision, recall, F1, balanced accuracy hoặc PR metric |
| Chọn ngưỡng trên test | Test bị dùng để tối ưu mô hình | Chọn ngưỡng trên validation rồi khóa lại |
| Gọi mean ± SD của fold là CI 95% | Diễn giải sai độ bất định | Ghi rõ SD qua fold hoặc dùng phương pháp CI phù hợp |
| Dùng bootstrap từng hàng cho dữ liệu nhóm | Khoảng tin cậy có thể hẹp giả tạo | Bootstrap theo nhóm hoặc cụm |
| Chỉ đưa hai CI riêng mà không tính CI của chênh lệch | Khó đánh giá trực tiếp mức cải thiện | Dùng paired bootstrap trên cùng mẫu |
| Coi CI chứa 0 là bằng chứng tương đương | Kết luận vượt quá phép phân tích | Định nghĩa biên tương đương và thiết kế kiểm định phù hợp |
| Chỉ nhìn ý nghĩa thống kê | Cải thiện nhỏ có thể không đáng chi phí | Đánh giá độ lớn hiệu ứng và giá trị vận hành |
| Báo cáo điểm tổng thể mà bỏ qua nhóm nhỏ | Che giấu rủi ro trên phân nhóm | Báo cáo lát cắt cùng cỡ mẫu và độ bất định |
| Không nêu giới hạn dữ liệu | Người đọc áp dụng kết luận ngoài phạm vi | Nêu rõ quần thể, thời gian và điều kiện chưa kiểm tra |

## 16. Bài tập tự luyện

### Bài 1 — Baseline có ý nghĩa

Một hệ thống phân loại email đạt accuracy 96%. Trong dữ liệu test, 96% email là không phải thư rác.

1. Vì sao accuracy 96% chưa đủ chứng minh mô hình hữu ích?
2. Baseline ngây thơ phù hợp là gì?
3. Nên báo cáo thêm metric nào nếu mục tiêu là phát hiện thư rác?
4. Nếu hệ thống hiện tại đang dùng luật nghiệp vụ, baseline nào nên được đưa vào phép so sánh chính?

### Bài 2 — Khoảng tin cậy accuracy

Một mô hình phân loại đúng 180 trong 200 mẫu độc lập.

1. Tính accuracy quan sát.
2. Vì sao không nên chỉ báo cáo 0,90?
3. Khoảng Wilson 95% xấp xỉ là [0,849; 0,934]. Hãy diễn giải đúng ý nghĩa của khoảng này.
4. Nếu 200 mẫu thực ra đến từ 20 người dùng, mỗi người có 10 mẫu tương quan, giả định độc lập có thể gặp vấn đề gì?

### Bài 3 — So sánh ghép cặp

Trên cùng tập test, mô hình A có F1-macro 0,82 và baseline B có F1-macro 0,79. Paired bootstrap cho CI 95% của chênh lệch A − B là [0,005; 0,055].

1. Chênh lệch điểm ước lượng là bao nhiêu?
2. Khoảng tin cậy cho biết điều gì theo thiết kế bootstrap đã dùng?
3. Vì sao vẫn cần đánh giá ý nghĩa thực tế của mức tăng?
4. Nếu CI là [-0,01; 0,05], có thể kết luận hai mô hình tương đương không?

### Bài 4 — Chọn phương pháp bất định

Bạn có ba bài toán: phân loại mẫu độc lập, dự đoán theo khách hàng với nhiều bản ghi mỗi khách hàng, và dự báo chuỗi thời gian.

1. Wilson interval phù hợp với metric nào trong bài toán thứ nhất?
2. Vì sao bootstrap từng hàng không phù hợp với bài toán thứ hai?
3. Nên cân nhắc đơn vị lấy mẫu nào cho hai bài toán sau?
4. Vì sao khoảng CI trên test không bao gồm toàn bộ biến thiên do huấn luyện?

### Bài 5 — Viết kết luận có giới hạn

Mô hình mới cải thiện recall từ 0,70 lên 0,78 so với baseline. Precision giảm từ 0,90 xuống 0,84. Nhóm thử nghiệm chưa đo độ trễ trên hệ thống thật và tập test chỉ gồm dữ liệu của một khu vực.

1. Vì sao không nên chỉ nói mô hình mới tốt hơn?
2. Cần nêu đánh đổi nào giữa recall và precision?
3. Hai giới hạn triển khai hoặc dữ liệu cần được công bố là gì?
4. Đề xuất một thí nghiệm tiếp theo.

### Đáp án tự đối chiếu

**Bài 1:** Mô hình luôn dự đoán không phải thư rác cũng đạt accuracy 96%, nên accuracy không chứng minh khả năng phát hiện thư rác. Baseline ngây thơ là `most_frequent`. Nên báo cáo precision, recall, F1 của lớp thư rác và có thể PR AUC. Nếu luật nghiệp vụ đang vận hành là lựa chọn cần thay thế, phải so sánh trực tiếp với baseline luật đó trên cùng tập test.

**Bài 2:** Accuracy là \(180/200=0,90\). Điểm đơn không thể hiện độ bất định do số mẫu hữu hạn. Wilson CI [0,851; 0,934] là khoảng được tạo bởi một thủ tục có mức bao phủ danh nghĩa 95% dưới giả định lấy mẫu phù hợp; không nên nói xác suất 95% tham số cố định nằm trong khoảng đã quan sát. Nếu mẫu cùng người dùng tương quan, xem chúng như 200 phép thử độc lập có thể đánh giá thấp độ bất định; cần cân nhắc bootstrap theo người dùng hoặc phương pháp theo cụm.

**Bài 3:** Chênh lệch điểm là 0,03. CI dương theo phương pháp bootstrap đã dùng hỗ trợ cải thiện F1 của A trên tập đánh giá và theo giả định lấy mẫu. Cần xem 0,03 có đủ tạo giá trị nghiệp vụ và có bù chi phí hay không. CI [-0,01; 0,05] không chứng minh tương đương; nó cho thấy dữ liệu còn tương thích với cả chênh lệch âm nhỏ lẫn cải thiện dương.

**Bài 4:** Wilson phù hợp để ước lượng khoảng cho accuracy dưới mô hình nhị thức với mẫu độc lập. Bootstrap từng hàng bỏ qua sự phụ thuộc giữa bản ghi của cùng khách hàng, làm khoảng có thể quá hẹp. Dùng khách hàng làm đơn vị bootstrap cho bài toán nhóm; với chuỗi thời gian, cân nhắc block bootstrap hoặc thiết kế đánh giá theo cửa sổ thời gian. CI trên test với mô hình cố định chủ yếu phản ánh biến thiên lấy mẫu của tập đánh giá, không bao gồm thay đổi do huấn luyện lại với seed hoặc tập train khác.

**Bài 5:** Recall tăng nhưng precision giảm, nên mô hình phát hiện được nhiều trường hợp dương hơn nhưng tạo thêm dự đoán dương sai. Cần mô tả đánh đổi và chi phí của từng loại lỗi. Giới hạn gồm chưa đo độ trễ trên hệ thống thật và test chỉ đại diện một khu vực. Thí nghiệm tiếp theo có thể đánh giá trên nhiều khu vực hoặc giai đoạn thời gian mới, đồng thời đo độ trễ và tải trong môi trường gần sản xuất.

## 17. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Baseline | Mốc tham chiếu để diễn giải mức cải thiện |
| Point estimate | Một giá trị metric tính từ tập đánh giá |
| Confidence interval | Khoảng phản ánh độ bất định của quy trình ước lượng theo các giả định |
| Wilson interval | Khoảng cho tỷ lệ nhị thức, phù hợp để báo cáo accuracy trong điều kiện lấy mẫu phù hợp |
| Bootstrap | Lấy mẫu lại có hoàn lại để xấp xỉ phân phối của metric |
| Paired bootstrap | Dùng cùng mẫu bootstrap cho hai mô hình để ước lượng chênh lệch |
| Generalization | Khả năng hoạt động trên dữ liệu mới thuộc phạm vi mục tiêu |
| Practical significance | Mức cải thiện có đủ giá trị để bù chi phí và rủi ro hay không |
| Data leakage | Thông tin đánh giá lọt vào quá trình fit hoặc lựa chọn |
| Group/block bootstrap | Lấy mẫu lại theo cụm hoặc khối khi quan sát phụ thuộc |
| Limitation | Điều kiện hoặc phạm vi mà kết quả chưa chứng minh được |

**Kết luận:** Một báo cáo đánh giá có sức thuyết phục cần so sánh với baseline phù hợp, chọn metric gắn với mục tiêu, trình bày ước lượng điểm cùng độ bất định và nêu rõ giới hạn. Khoảng tin cậy chỉ có ý nghĩa khi phương pháp lấy mẫu phù hợp với cấu trúc dữ liệu và giả định được công bố. Khi so sánh hai mô hình trên cùng mẫu, paired bootstrap giúp ước lượng trực tiếp chênh lệch. Cuối cùng, ý nghĩa thống kê phải được xem cùng giá trị thực tế, chi phí triển khai và rủi ro trên các nhóm dữ liệu quan trọng.
