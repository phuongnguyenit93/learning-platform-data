# Thiết lập metric phù hợp với lợi ích, chi phí và rủi ro sai sót

Trong mô-đun **AI_MACHINE_LEARNING**, quá trình chuyển một vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy không kết thúc ở việc chọn thuật toán. Sau khi xác định nhãn, dữ liệu, đặc trưng và mô hình, ta còn phải quyết định **đánh giá thành công bằng thước đo (metric) nào**. Một mô hình có độ chính xác cao vẫn có thể gây tổn thất lớn nếu nó mắc đúng loại sai sót mà nghiệp vụ khó chấp nhận.

Bài học thuộc chương **Mô hình hóa bài toán**, tập trung vào cách chuyển lợi ích, chi phí vận hành và rủi ro của từng quyết định thành mục tiêu đánh giá có thể đo lường. Các ví dụ dùng số liệu giả định để minh họa phương pháp, không đại diện cho mức chi phí thực tế của một tổ chức.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Phân biệt **chất lượng dự đoán** với **giá trị của quyết định nghiệp vụ** được đưa ra từ dự đoán.
2. Liên kết kết quả đúng/sai của mô hình với lợi ích, chi phí, tác hại và giới hạn vận hành.
3. Chọn metric phù hợp cho phân loại, hồi quy, dự đoán xác suất và xếp hạng; giải thích những gì metric đó bỏ sót.
4. Tính chi phí dự kiến từ ma trận nhầm lẫn, so sánh mô hình với phương án cơ sở và đặt ngưỡng hành động khi có xác suất đã hiệu chỉnh.
5. Thiết kế quy trình đánh giá tránh rò rỉ dữ liệu, sai lệch tần suất lớp, tối ưu quá mức trên tập kiểm thử và bỏ qua nhóm rủi ro cao.

## 2. Bắt đầu từ hành động, không bắt đầu từ tên metric

Giả sử hệ thống phát hiện giao dịch có khả năng gian lận. Đối với mỗi giao dịch, mô hình trả ra điểm hoặc xác suất gian lận. Doanh nghiệp phải quyết định **chuyển giao dịch sang kiểm tra** hay **cho phép đi tiếp**.

Có bốn câu hỏi cần giải đáp trước khi chọn metric:

- **Đơn vị ra quyết định là gì?** Một giao dịch, một khách hàng, một khoản vay, một hồ sơ hay một phiên truy cập?
- **Hành động sau dự đoán là gì?** Cảnh báo nhân viên, chặn tự động, kiểm tra thủ công, ưu tiên một hồ sơ hay giữ nguyên hiện trạng?
- **Kết quả nào tạo lợi ích hoặc gây tổn thất?** Phát hiện đúng sự cố có thể tránh mất tiền; báo động nhầm có thể làm mất thời gian xử lý và ảnh hưởng khách hàng.
- **Có ràng buộc cứng nào không?** Ngân sách kiểm tra tối đa, thời gian phản hồi, mức độ bỏ sót cho phép, quy tắc an toàn hoặc yêu cầu pháp lý.

Cùng một bộ điểm dự đoán có thể phù hợp với hai cách sử dụng khác nhau nhưng cần metric khác nhau. Nếu chỉ có 50 nhân viên kiểm tra mỗi ngày, **precision@50** hoặc **lợi ích tại 50 cảnh báo được ưu tiên** có thể hữu ích hơn F1 ở một ngưỡng tùy ý. Nếu bỏ sót trường hợp nguy hiểm là không thể chấp nhận, cần thêm một ràng buộc **recall tối thiểu** hoặc tỷ lệ bỏ sót tối đa.

### Ba tầng mục tiêu cần tách biệt

| Tầng | Câu hỏi | Ví dụ |
|---|---|---|
| **Kết quả nghiệp vụ** | Hệ thống tạo ra giá trị gì sau khi hành động? | Tổn thất gian lận tránh được trừ chi phí kiểm tra, đền bù và xử lý khiếu nại |
| **Metric quyết định** | Ở ngưỡng hoặc ngân sách cụ thể, các hành động có tốt không? | Tổng chi phí kỳ vọng, lợi ích ròng, recall khi chỉ được kiểm tra 50 giao dịch |
| **Metric chất lượng mô hình** | Mô hình dự đoán hoặc xếp hạng có tốt không? | Precision, recall, PR-AUC, ROC-AUC, log loss, Brier score |

Mối liên hệ giữa ba tầng cần được kiểm chứng trên dữ liệu thực tế. Không thể mặc định rằng tăng 1 điểm phần trăm accuracy sẽ làm tăng lợi ích kinh doanh tương ứng.

## 3. Đọc đúng các loại sai sót trong phân loại

Với bài toán phân loại nhị phân, quy ước **lớp dương (1)** là trường hợp cần phát hiện, chẳng hạn *gian lận*; **dự đoán dương** nghĩa là hệ thống phát cảnh báo.

| Kết quả thật | Dự đoán cảnh báo (1) | Dự đoán bỏ qua (0) |
|---|---|---|
| Thật sự gian lận (1) | **TP** – phát hiện đúng | **FN** – bỏ sót gian lận |
| Thật sự hợp lệ (0) | **FP** – cảnh báo nhầm | **TN** – cho qua đúng |

Các metric phổ biến được định nghĩa như sau:

\[
\begin{aligned}
\text{Accuracy} &= \frac{TP+TN}{TP+TN+FP+FN},\\
\text{Precision} &= \frac{TP}{TP+FP},\\
\text{Recall (TPR)} &= \frac{TP}{TP+FN},\\
\text{Specificity (TNR)} &= \frac{TN}{TN+FP},\\
\text{FPR} &= \frac{FP}{FP+TN},\\
F_1 &= \frac{2\,\text{Precision}\cdot\text{Recall}}
{\text{Precision}+\text{Recall}}
=\frac{2TP}{2TP+FP+FN}.
\end{aligned}
\]

Quy ước: nếu mẫu số bằng 0, phải quy định rõ cách xử lý và báo cáo (ví dụ ghi "không xác định"), thay vì âm thầm trả về một giá trị có vẻ hợp lệ.

**Accuracy** dễ diễn giải nhưng thường gây hiểu nhầm khi lớp dương hiếm. Nếu chỉ có 1% giao dịch gian lận, mô hình luôn dự đoán "hợp lệ" đạt accuracy 99% dù không phát hiện được giao dịch gian lận nào.

**Precision** trả lời: *trong các cảnh báo đã tạo, có bao nhiêu cảnh báo đúng?* Metric này liên quan chặt đến chi phí xử lý cảnh báo nhầm. **Recall** trả lời: *trong các trường hợp gian lận thật sự, hệ thống phát hiện được bao nhiêu?* Metric này liên quan đến rủi ro bỏ sót. **Specificity/FPR** phản ánh mức độ ảnh hưởng đến phần lớn giao dịch hợp lệ.

**F1** cân bằng precision và recall theo trung bình điều hòa, nhưng bản thân nó **không biết** chi phí một FN có thể lớn gấp mười lần một FP. Khi cần coi trọng recall hơn precision, có thể dùng:

\[
F_{\beta}=(1+\beta^2)
\frac{\text{Precision}\cdot\text{Recall}}
{\beta^2\cdot\text{Precision}+\text{Recall}},
\]

trong đó \(\beta>1\) đặt trọng số lớn hơn lên recall. Tuy vậy, \(F_{\beta}\) vẫn chỉ là đại diện gián tiếp cho thiệt hại; nếu ước lượng được chi phí, nên đánh giá thêm chi phí trực tiếp.

Với mô hình cho **điểm/xác suất** thay vì nhãn cố định:

- **ROC-AUC** đo khả năng xếp hạng cặp dương/âm trên nhiều ngưỡng. Nó không phản ánh chi phí của một ngưỡng vận hành cụ thể.
- **PR-AUC** tóm tắt quan hệ precision–recall khi quét ngưỡng; thường đặc biệt hữu ích khi lớp dương hiếm và trọng tâm là tìm đúng các trường hợp dương. Phải nêu rõ cách tính (ví dụ *average precision* hay diện tích nội suy), vì các cách tính không đồng nhất.
- **Precision@k/Recall@k** đo chất lượng ở đúng ngân sách xử lý \(k\); phù hợp khi chỉ có thể kiểm tra một số lượng giới hạn.

Tỷ lệ lớp dương ảnh hưởng mạnh đến precision và đường precision–recall. Không nên so sánh PR-AUC từ hai tập dữ liệu có tần suất lớp rất khác nhau mà bỏ qua bối cảnh này.

## 4. Biến sai sót thành chi phí và lợi ích

Để mô hình hóa chi phí, đặt \(C_{TP},C_{FP},C_{FN},C_{TN}\) là chi phí ứng với từng kết quả. Đây là **chi phí sau khi thực hiện hành động**, nên cần tính cả chi phí vận hành ngay cả khi mô hình phát hiện đúng.

Với ma trận nhầm lẫn quan sát được:

\[
C_{\text{tổng}}
=TP\cdot C_{TP}+FP\cdot C_{FP}
+FN\cdot C_{FN}+TN\cdot C_{TN}.
\]

Để so sánh các tập có số lượng khác nhau, dùng **chi phí bình quân mỗi quyết định**:

\[
C_{\text{bình quân}}=\frac{C_{\text{tổng}}}{N},
\quad N=TP+FP+FN+TN.
\]

Khi hiệu quả kinh doanh được mô tả bằng **lợi ích** thay vì chi phí, có thể dùng ma trận lợi ích \(U_{TP},U_{FP},U_{FN},U_{TN}\) và tối đa hóa:

\[
U_{\text{tổng}}=TP\cdot U_{TP}+FP\cdot U_{FP}
+FN\cdot U_{FN}+TN\cdot U_{TN}.
\]

Không nên trộn chi phí và lợi ích vào cùng một công thức nếu chưa thống nhất dấu, đơn vị tiền tệ và mốc thời gian. Với các tổn thất có giá trị khác nhau theo từng giao dịch, tính chi phí **trên từng giao dịch rồi cộng**, không áp một mức tiền trung bình cho mọi mẫu.

### Ví dụ tính toán: chọn mô hình phát hiện gian lận

Giả định có **10.000 giao dịch**, trong đó **100 giao dịch gian lận** và **9.900 giao dịch hợp lệ**. Sau khi trao đổi với bộ phận nghiệp vụ, nhóm đặt ra bảng chi phí minh họa:

| Kết quả | Hành động và hệ quả giả định | Chi phí mỗi giao dịch |
|---|---|---:|
| TP | Phát hiện đúng, cần kiểm tra | 20.000 VND |
| FP | Kiểm tra nhầm giao dịch hợp lệ, ảnh hưởng trải nghiệm | 100.000 VND |
| FN | Bỏ sót gian lận gây thiệt hại | 1.000.000 VND |
| TN | Cho qua giao dịch hợp lệ | 0 VND |

Hai mô hình A và B được đánh giá trên **cùng tập dữ liệu**, cùng quy trình xác định nhãn và tại các ngưỡng đã lựa chọn:

| Kết quả | Mô hình A | Mô hình B | Không cảnh báo |
|---|---:|---:|---:|
| TP | 80 | 70 | 0 |
| FP | 200 | 60 | 0 |
| FN | 20 | 30 | 100 |
| TN | 9.700 | 9.840 | 9.900 |
| Accuracy | 97,80% | 99,10% | 99,00% |
| Precision | 28,57% | 53,85% | Không xác định |
| Recall | 80,00% | 70,00% | 0,00% |
| Chi phí tổng | **41.600.000 VND** | **37.400.000 VND** | **100.000.000 VND** |

Kiểm tra phép tính:

\[
\begin{aligned}
C_A &=80(20.000)+200(100.000)+20(1.000.000)
    =41.600.000\ \text{VND},\\
C_B &=70(20.000)+60(100.000)+30(1.000.000)
    =37.400.000\ \text{VND}.
\end{aligned}
\]

Nếu **chỉ tối thiểu hóa tổng chi phí** với các giả định này, B tốt hơn A \(4.200.000\) VND trên 10.000 giao dịch. Cả A lẫn B đều tốt hơn phương án không cảnh báo xét theo chi phí đã giả định. Điều đó không có nghĩa B luôn là lựa chọn đúng:

- Nếu quy định **recall phải đạt ít nhất 75%**, B (70%) không đáp ứng, còn A (80%) đáp ứng.
- Nếu thiệt hại của một FN lớn hơn dự tính, hoặc có nhóm FN gây hậu quả nghiêm trọng hơn nhiều, thứ tự ưu tiên có thể thay đổi.
- Nếu chi phí cảnh báo nhầm đo lường chưa đầy đủ, các con số hiện tại cần được điều chỉnh trước khi quyết định.

Bài toán lựa chọn có thể được viết thành một mục tiêu kèm ràng buộc:

\[
\min_{\text{mô hình},\,t}\ C_{\text{bình quân}}
\quad\text{với điều kiện}\quad
\text{Recall}\geq 0{,}75,\qquad
\text{số cảnh báo mỗi ngày}\leq K,
\]

trong đó \(t\) là ngưỡng cảnh báo và \(K\) là năng lực xử lý thực tế. Không được coi các ngưỡng trong ví dụ là tối ưu nếu chưa quét và so sánh những ngưỡng khả thi trên dữ liệu xác thực.

### Khi phải ước lượng chi phí

Chi phí nên được xây dựng cùng người hiểu nghiệp vụ. Có thể gồm chi phí điều tra, thời gian nhân viên, doanh thu thất thoát, hoàn tiền, độ trễ xử lý, rủi ro hợp đồng và hệ quả an toàn. Cần ghi rõ:

1. **Đơn vị:** VND/giao dịch, VND/khách hàng hay giờ xử lý/cảnh báo.
2. **Khoảng thời gian:** mất mát tức thời, 30 ngày hay toàn vòng đời.
3. **Nguồn ước lượng:** thống kê lịch sử, chuyên gia nghiệp vụ hay giả định khảo sát.
4. **Mức độ bất định:** khoảng giá trị thấp–trung bình–cao và các trường hợp hiếm nhưng tổn thất lớn.

Khi giá trị tiền tệ khó xác định, hãy kết hợp một metric đại diện với **giới hạn rủi ro rõ ràng**. Ví dụ: tối thiểu hóa số cảnh báo sai nhưng giữ recall ở mức bắt buộc; không cần bịa ra giá trị tiền của một tổn thất chưa thể định lượng.

## 5. Chọn ngưỡng dự đoán bằng chi phí

Mô hình phân loại xác suất cho \(p=P(Y=1\mid x)\). Việc biến xác suất thành hành động phụ thuộc vào chi phí, không nhất thiết dùng ngưỡng mặc định \(0{,}5\).

Với hai hành động *cảnh báo* và *bỏ qua*, tại một giao dịch có xác suất gian lận \(p\):

\[
\begin{aligned}
E[C\mid\text{cảnh báo},p] &= pC_{TP}+(1-p)C_{FP},\\
E[C\mid\text{bỏ qua},p] &= pC_{FN}+(1-p)C_{TN}.
\end{aligned}
\]

Chọn cảnh báo khi chi phí kỳ vọng của cảnh báo thấp hơn chi phí kỳ vọng của bỏ qua. Nếu \(C_{FN}>C_{TP}\) và \(C_{FP}>C_{TN}\), ngưỡng hòa vốn là:

\[
p^*=\frac{C_{FP}-C_{TN}}
{(C_{FP}-C_{TN})+(C_{FN}-C_{TP})}.
\]

Từ bảng chi phí ở mục 4:

\[
p^*=\frac{100.000}{100.000+1.000.000-20.000}
     \approx 0{,}0926.
\]

Vì vậy, trong mô hình chi phí đơn giản này, nên **cảnh báo nếu \(p>9{,}26\%\)**. Khi hai hành động có cùng chi phí kỳ vọng, cần quy định rõ cách xử lý điểm hòa vốn.

**Điều kiện áp dụng rất quan trọng:** \(p\) phải là **xác suất được hiệu chỉnh phù hợp với phân phối vận hành**, các chi phí phải phản ánh đủ hệ quả, quyết định trên từng giao dịch phải có thể tách rời và không có giới hạn công suất. Một điểm số từ cây quyết định hoặc SVM chưa được hiệu chỉnh không thể tự động hiểu là xác suất. Nếu bộ phận chỉ xử lý tối đa \(K\) cảnh báo/ngày, phải chọn các giao dịch có **lợi ích kỳ vọng khi cảnh báo cao nhất** trong giới hạn đó và đánh giá lại theo năng lực thực tế.

Ngưỡng công thức là điểm xuất phát để suy luận. Trong triển khai, nên xem đường **chi phí–ngưỡng**, **precision–recall–ngưỡng**, phân phối điểm và tính ổn định của ngưỡng trên tập validation theo thời gian. Với bất đối xứng rủi ro nghiêm trọng, nên dùng thêm ràng buộc an toàn hoặc quyết định có con người kiểm tra.

## 6. Chọn metric theo loại bài toán

Không tồn tại một metric tối ưu cho mọi bài toán học máy. Bảng sau giúp chọn metric chính và kiểm tra những hạn chế của nó.

| Loại bài toán/tình huống | Metric ứng viên | Điều cần kiểm tra thêm |
|---|---|---|
| Phân loại hai lớp tương đối cân bằng, chi phí sai sót gần nhau | Accuracy, balanced accuracy, F1 | Chi phí FP/FN có thực sự tương tự nhau không? Có lớp nào cần ưu tiên? |
| Phát hiện gian lận, sự cố hiếm | Precision, recall, PR-AUC, chi phí theo ngưỡng | Tần suất lớp, số lượng cảnh báo, chi phí bỏ sót và năng lực xử lý |
| Không được bỏ sót tình huống nghiêm trọng | Recall, FNR \(=FN/(TP+FN)\), chi phí có trọng số | Ngưỡng recall tối thiểu, sai sót ở nhóm nguy cơ cao, hậu quả hiếm |
| Chỉ có thể xử lý \(k\) hồ sơ | Precision@k, recall@k, tổng lợi ích tại \(k\) | Chi phí từng hồ sơ, \(k\) thay đổi theo ca/ngày, độ ổn định thứ hạng |
| Nhiều lớp, tần suất không cân bằng | Macro-F1, balanced accuracy, confusion matrix theo lớp | Chi phí nhầm lẫn từng cặp lớp; metric micro/macro/weighted có thể dẫn đến kết luận khác nhau |
| Dự báo một đại lượng liên tục với sai số tuyến tính | MAE | Đơn vị của nhãn, chi phí theo độ lệch tuyệt đối |
| Sai số lớn gây thiệt hại lớn hơn bình thường | RMSE hoặc tổn thất bình phương | RMSE nhạy với outlier; các điểm cực đoan là dữ liệu thật hay lỗi đo? |
| Dự báo tồn kho với thiếu hàng đắt hơn dư hàng | Pinball loss/quantile loss hoặc hàm chi phí bất đối xứng | Độ lớn hai loại thiệt hại và mức lượng tồn kho cần dự báo |
| Cần xác suất đáng tin để ra quyết định | Log loss, Brier score, biểu đồ calibration | Khả năng hiệu chỉnh, thay đổi tần suất lớp, chi phí tại ngưỡng |
| Xếp hạng gợi ý/tìm kiếm | NDCG@k, MAP@k, recall@k, giá trị hành động tại \(k\) | Vị trí hiển thị, ngân sách tiếp xúc, tác động đo được sau hành động |

### Hồi quy: sai số số học và chi phí thực tế

Với nhãn thật \(y_i\), dự đoán \(\hat y_i\) trên \(n\) quan sát:

\[
\text{MAE}=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|,
\qquad
\text{RMSE}=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2}.
\]

MAE và RMSE mang cùng đơn vị với biến cần dự báo (ví dụ: sản phẩm, giờ hoặc VND). RMSE phạt sai số lớn mạnh hơn. Nếu báo cáo **MAPE**, phải cẩn trọng khi \(y_i=0\) hoặc gần 0: tỷ lệ phần trăm có thể không xác định hoặc rất lớn.

Ví dụ, dự báo thiếu 100 sản phẩm có thể gây mất doanh thu cao hơn nhiều so với dự báo dư 100 sản phẩm gây tồn kho. MAE coi hai sai số có cùng độ lớn; hàm chi phí bất đối xứng thì không. Khi đó, hãy định nghĩa:

\[
L(y,\hat y)=c_{\text{thiếu}}\max(y-\hat y,0)
+c_{\text{dư}}\max(\hat y-y,0).
\]

Với \(c_{\text{thiếu}}>c_{\text{dư}}\), cần phạt việc dự báo quá thấp mạnh hơn. Hàm chi phí này gắn trực tiếp với bài toán đặt hàng, nhưng vẫn cần kiểm tra các ràng buộc kho, hạn dùng và thời gian cung ứng.

### Xác suất: dự đoán đúng nhãn chưa đủ

Nếu mô hình dự đoán xác suất \(p_i\) cho nhãn \(y_i\in\{0,1\}\), **Brier score** là:

\[
\text{Brier}=\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i)^2.
\]

**Log loss** cũng đánh giá xác suất, đồng thời phạt mạnh các dự đoán rất tự tin nhưng sai. Mô hình có ROC-AUC tốt vẫn có thể xác suất bị lệch. Chẳng hạn, nếu nhóm giao dịch có điểm \(0{,}8\) chỉ thật sự gian lận trong 30% trường hợp, dùng \(0{,}8\) như một xác suất sẽ dẫn đến quyết định chi phí sai. Cần kiểm tra **biểu đồ calibration**, Brier/log loss và cân nhắc hiệu chỉnh trên tập validation độc lập.

### Nhiều lớp và nhóm đối tượng

Với nhiều lớp, không đủ chỉ công bố một số F1. **Macro-F1** lấy trung bình F1 từng lớp, giúp thấy chất lượng ở lớp ít mẫu; **micro-F1** tổng hợp TP/FP/FN toàn bộ lớp, thường chịu ảnh hưởng mạnh bởi lớp phổ biến; **weighted-F1** cân theo số mẫu mỗi lớp. Nếu nhầm "nguy hiểm" thành "an toàn" tốn kém hơn nhầm "trung bình" thành "an toàn", cần **ma trận chi phí theo cặp lớp** thay vì chỉ F1.

Khi có nhiều nhóm người dùng, vùng, loại giao dịch hoặc thời điểm vận hành, cần báo cáo metric **theo phân đoạn**, đặc biệt ở nhóm có chi phí hoặc rủi ro cao. Một số trung bình tốt có thể che khuất kết quả rất kém của một nhóm nhỏ.

## 7. Quy trình thiết kế metric và đánh giá mô hình

### Bước 1 – Viết rõ quyết định và kết quả mong muốn

Mô tả đầu vào, nhãn, đơn vị quyết định, hành động, độ trễ nhận nhãn thật và tiêu chí nghiệp vụ. Ví dụ: "Mỗi giao dịch phát sinh một điểm gian lận; hệ thống chọn tối đa 300 giao dịch/ngày để kiểm tra, nhằm giảm tổng tổn thất trong 30 ngày."

### Bước 2 – Lập bảng kết quả và chi phí

Với phân loại, lập ma trận TP/FP/FN/TN hoặc ma trận nhầm lẫn nhiều lớp; với hồi quy, lập hàm chi phí theo độ lệch; với xếp hạng, quy đổi vị trí hoặc lượt tiếp xúc thành giá trị. Ghi đơn vị, phạm vi và nguồn dữ liệu. Nếu hậu quả an toàn đặc biệt nghiêm trọng, bổ sung giới hạn chấp nhận rủi ro riêng.

### Bước 3 – Chọn một mục tiêu chính và các metric bảo vệ

Ví dụ:

- **Metric chính:** Tổng chi phí ước lượng trên 10.000 giao dịch, hoặc chi phí bình quân mỗi giao dịch.
- **Ràng buộc:** Recall gian lận tối thiểu 75%; tối đa 300 cảnh báo/ngày.
- **Metric chẩn đoán:** Precision, recall, FPR, PR-AUC, Brier score và phân phối điểm theo nhóm.

Số lượng metric nên đủ để lý giải quyết định; tránh chọn mô hình bằng cách nhìn hàng chục metric rồi tùy ý lấy metric cho kết quả đẹp nhất.

### Bước 4 – Xây dựng baseline có ý nghĩa

So sánh với cách làm hiện tại: không cảnh báo, luật nghiệp vụ đơn giản, phân bổ kiểm tra ngẫu nhiên, hoặc quy trình con người. Baseline phải được chấm bằng **cùng công thức chi phí, cùng dữ liệu và điều kiện vận hành**.

### Bước 5 – Chia dữ liệu theo cách phản ánh triển khai

- Tách train/validation/test theo **thời gian** nếu dự đoán cho tương lai; tránh đưa thông tin tương lai vào đặc trưng.
- Nếu nhiều giao dịch thuộc một khách hàng hoặc thiết bị, cân nhắc tách theo **nhóm thực thể** để tránh cùng thực thể xuất hiện ở hai tập gây kết quả ảo.
- Học đặc trưng, xử lý thiếu dữ liệu, chuẩn hóa, chọn biến, hiệu chỉnh xác suất và chọn ngưỡng **chỉ bằng train/validation thích hợp**.
- Chỉ dùng tập test độc lập để đánh giá cuối cùng sau khi chốt mô hình và ngưỡng. Nếu điều chỉnh dựa vào test, test không còn là đánh giá khách quan.

**Lưu ý khi lấy mẫu:** Có thể tăng tỷ lệ mẫu gian lận trong train để học tốt hơn, nhưng phải đánh giá theo tỷ lệ xuất hiện thực tế hoặc dùng trọng số/ước lượng thích hợp. Nếu tập test cũng bị lấy mẫu lệch, precision, chi phí bình quân và hiệu quả vận hành sẽ bị sai.

### Bước 6 – So sánh ứng viên trên cùng tập dữ liệu

Với mỗi mô hình (ví dụ logistic regression, cây quyết định, random forest), đánh giá chất lượng điểm dự đoán, hiệu chỉnh xác suất và chi phí ở **nhiều ngưỡng hoặc nhiều mức công suất**. Trình bày bảng metric cùng đường đánh đổi. Chọn ứng viên đáp ứng các ràng buộc trước khi tối ưu mục tiêu chính.

### Bước 7 – Định lượng bất định và rủi ro đuôi

Nếu sự kiện hiếm, chênh lệch nhỏ giữa hai mô hình có thể do ngẫu nhiên. Báo cáo số lượng TP/FP/FN/TN tuyệt đối, khoảng tin cậy (chẳng hạn bootstrap phù hợp theo khách hàng hoặc theo chuỗi thời gian), và độ nhạy kết luận khi chi phí FP/FN thay đổi. Với sai sót có tổn thất cực lớn, nên kiểm tra các kịch bản xấu hoặc mức tổn thất đuôi, không chỉ kỳ vọng trung bình.

### Bước 8 – Theo dõi sau khi vận hành

Theo dõi tần suất lớp, phân phối đặc trưng/điểm, tỷ lệ cảnh báo, precision và recall khi nhãn về đủ, chi phí thực tế, sự cố nghiêm trọng và drift. Nhãn gian lận có thể chỉ được xác nhận sau nhiều ngày, nên phải tách metric **có thể theo dõi tức thời** khỏi metric **cần nhãn trễ**.

Các quyết định trong quá khứ có thể ảnh hưởng nhãn quan sát: ví dụ giao dịch bị chặn không tiếp tục phát sinh tổn thất như giao dịch được cho qua. Đây là **thiên lệch do chính sách can thiệp**, cần phân biệt khi ước lượng tác động thực của mô hình. Chỉ so sánh sai số dự đoán trên nhãn quan sát có thể chưa đủ để chứng minh lợi ích nhân quả.

## 8. Ví dụ mã Python: tính metric và chi phí trên cùng tập

Đoạn mã sau dùng Python chuẩn, không cần thư viện bổ sung. Nó nhận nhãn thật và quyết định nhị phân đã được áp dụng ngưỡng. Nếu đang dùng điểm xác suất, cần chốt ngưỡng trên tập validation trước khi gọi hàm với tập test.

```python
def danh_gia(y_true, y_pred, costs):
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("Hai danh sach phai cung kich thuoc va khong rong")
    if any(v not in (0, 1) for v in y_true + y_pred):
        raise ValueError("Nhan va du doan phai thuoc {0, 1}")

    tp = sum(t == 1 and p == 1 for t, p in zip(y_true, y_pred))
    fp = sum(t == 0 and p == 1 for t, p in zip(y_true, y_pred))
    fn = sum(t == 1 and p == 0 for t, p in zip(y_true, y_pred))
    tn = sum(t == 0 and p == 0 for t, p in zip(y_true, y_pred))
    n = len(y_true)

    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    total_cost = (
        tp * costs["TP"] + fp * costs["FP"]
        + fn * costs["FN"] + tn * costs["TN"]
    )
    return {
        "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "accuracy": (tp + tn) / n,
        "precision": precision, "recall": recall,
        "total_cost_vnd": total_cost,
        "cost_per_transaction_vnd": total_cost / n,
    }


# 100 gian lan dau danh sach; 9.900 giao dich con lai hop le.
actual = [1] * 100 + [0] * 9900
prediction_a = [1] * 80 + [0] * 20 + [1] * 200 + [0] * 9700
prediction_b = [1] * 70 + [0] * 30 + [1] * 60 + [0] * 9840
costs = {"TP": 20_000, "FP": 100_000, "FN": 1_000_000, "TN": 0}

result_a = danh_gia(actual, prediction_a, costs)
result_b = danh_gia(actual, prediction_b, costs)
assert result_a["total_cost_vnd"] == 41_600_000
assert result_b["total_cost_vnd"] == 37_400_000

for name, result in [("A", result_a), ("B", result_b)]:
    print(name, result)
```

Hàm trả `None` cho precision/recall khi không có mẫu ở mẫu số tương ứng; đây là trường hợp **không xác định**, không phải kết quả 0%. Trong code sản xuất nên kiểm tra thêm khóa chi phí, đơn vị đầu vào, chi phí thay đổi theo giao dịch và nguyên tắc xử lý nhãn chưa có.

## 9. Tự luyện tập

Một hệ thống phân loại sự cố có **1.000 trường hợp**, gồm **40 sự cố thật** và **960 trường hợp bình thường**. Nhóm thử hai mô hình trên cùng tập test đã chốt:

| Kết quả | Mô hình M | Mô hình N |
|---|---:|---:|
| TP | 30 | 25 |
| FP | 40 | 10 |
| FN | 10 | 15 |
| TN | 920 | 950 |

Chi phí giả định: **TP = 10.000 VND**, **FP = 50.000 VND**, **FN = 500.000 VND**, **TN = 0 VND**.

**Yêu cầu:**

1. Tính accuracy, precision, recall và tổng chi phí của M và N.
2. Nếu chỉ xét accuracy thì chọn mô hình nào? Nếu mục tiêu là chi phí kỳ vọng thì chọn mô hình nào?
3. Nếu bộ phận vận hành yêu cầu recall ít nhất 70%, ứng viên nào đáp ứng?
4. So sánh với phương án **không bao giờ cảnh báo** và nêu một yếu tố thực tế có thể làm thay đổi kết luận.

<details>
<summary>Đáp án tự đối chiếu (mở sau khi tự làm)</summary>

| Metric | Mô hình M | Mô hình N |
|---|---:|---:|
| Accuracy | 95,00% | 97,50% |
| Precision | 42,86% | 71,43% |
| Recall | 75,00% | 62,50% |
| Tổng chi phí | **7.300.000 VND** | **8.250.000 VND** |

Phép tính chi phí:

- M: \(30\cdot10.000+40\cdot50.000+10\cdot500.000=7.300.000\) VND.
- N: \(25\cdot10.000+10\cdot50.000+15\cdot500.000=8.250.000\) VND.

Accuracy ưu tiên **N**; tổng chi phí giả định ưu tiên **M**. Với ràng buộc recall tối thiểu 70%, chỉ **M** đáp ứng. Nếu không cảnh báo trường hợp nào thì FN = 40, TN = 960, tổng chi phí \(40\cdot500.000=20.000.000\) VND. Kết luận có thể đổi nếu tỷ lệ sự cố thực tế, chi phí FN, năng lực xử lý hoặc độ chính xác nhãn thay đổi.

</details>

## 10. Mẫu đặc tả metric trước khi huấn luyện

Có thể dùng bản đặc tả ngắn sau trong tài liệu dự án:

| Thành phần | Nội dung cần ghi |
|---|---|
| Bài toán và quyết định | Đối tượng dự đoán, thời điểm dự đoán, hành động theo kết quả |
| Nhãn và thời điểm có nhãn | Định nghĩa lớp dương, nguồn nhãn, độ trễ và khả năng thiếu nhãn |
| Giá trị/chi phí | Chi phí TP, FP, FN, TN hoặc hàm chi phí theo từng đối tượng; đơn vị và nguồn ước lượng |
| Metric chính | Tổng lợi ích ròng, chi phí bình quân hoặc metric đại diện có lý do rõ ràng |
| Giới hạn chấp nhận | Recall tối thiểu, số cảnh báo tối đa, an toàn, độ trễ, công bằng và quy tắc vận hành |
| Metric phụ | Confusion matrix, precision, recall, FPR, PR-AUC, calibration, chất lượng theo nhóm |
| Baseline | Cách vận hành hiện tại hoặc mô hình quy tắc đơn giản |
| Quy trình kiểm chứng | Cách chia dữ liệu, tập chọn ngưỡng, test độc lập, khoảng tin cậy, đánh giá theo thời gian |
| Tiêu chí quyết định | Mô hình được chọn khi vượt baseline, đáp ứng ràng buộc và lợi ích đủ ổn định |
| Kế hoạch theo dõi | Metric nào theo dõi được ngay, metric nào chờ nhãn, ngưỡng phát hiện drift và điều kiện rà soát |

**Nguyên tắc cốt lõi:** Chọn metric từ **quyết định và hậu quả của sai sót**, sau đó dùng dữ liệu và mô hình để ước lượng metric ấy. Precision, recall, accuracy hay RMSE là công cụ quan sát; chính lợi ích, chi phí và mức rủi ro chấp nhận được mới quyết định mô hình có phù hợp với bài toán thực tế hay không.
