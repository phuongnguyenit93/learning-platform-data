
# Báo cáo độ lớn cải thiện và ý nghĩa thực tế cùng ý nghĩa thống kê

Khi so sánh hai mô hình học máy, câu hỏi không chỉ là mô hình mới có điểm số cao hơn hay không. Ta còn cần biết **mức cải thiện lớn đến đâu**, kết quả có thể chỉ do biến động của mẫu đánh giá hay không, và phần cải thiện đó có đủ giá trị để thay đổi quyết định vận hành hay không.

Ba khái niệm cần tách biệt là **độ lớn hiệu ứng** (*effect size*), **ý nghĩa thống kê** (*statistical significance*) và **ý nghĩa thực tế** (*practical significance*). Một cải thiện rất nhỏ có thể đạt p-value thấp khi có nhiều dữ liệu; một cải thiện có vẻ lớn có thể vẫn bất định khi mẫu quá ít. Ngay cả khi khác biệt có ý nghĩa thống kê, chi phí triển khai, độ trễ, độ ổn định hoặc rủi ro có thể khiến thay đổi đó không đáng áp dụng.

Bài học thuộc chương **Kiểm định và chia tập** của module **AI_MACHINE_LEARNING**. Ta sẽ học cách định lượng mức cải thiện, ước lượng khoảng tin cậy, kiểm định so sánh mô hình trên cùng mẫu, xác định ngưỡng cải thiện có ý nghĩa vận hành và viết báo cáo kết quả cân bằng giữa bằng chứng thống kê với giá trị thực tế.

Các số liệu trong bài là ví dụ giả lập để minh họa. Khi làm dự án, cần chọn metric, đơn vị lấy mẫu, ngưỡng thực tế và phương pháp kiểm định phù hợp với mục tiêu cụ thể.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt effect size, statistical significance và practical significance.
2. Báo cáo cải thiện tuyệt đối, cải thiện tương đối và mức giảm lỗi.
3. Diễn giải khoảng tin cậy của chênh lệch metric.
4. Hiểu p-value, giả thuyết không và giới hạn của kiểm định thống kê.
5. Chọn cách so sánh ghép cặp khi hai mô hình được đánh giá trên cùng các mẫu.
6. Dùng bootstrap hoặc kiểm định phù hợp để ước lượng độ bất định.
7. Xác định mức cải thiện tối thiểu có ý nghĩa thực tế trước khi xem kết quả.
8. Tránh các sai lầm do nhiều lần thử nghiệm, leakage và chia tập không phù hợp.
9. Viết báo cáo nêu rõ hiệu ứng, độ bất định, ý nghĩa thực tế và giới hạn.

## 1. Ba câu hỏi khác nhau khi so sánh mô hình

### 1.1. Độ lớn hiệu ứng: cải thiện bao nhiêu?

Giả sử mô hình A là baseline và mô hình B là ứng viên. Với metric càng lớn càng tốt, độ cải thiện tuyệt đối là:

\[
\boxed{\Delta=M_B-M_A.}
\]

Với metric càng nhỏ càng tốt, chẳng hạn RMSE, MAE hoặc log loss, ta định nghĩa hướng cải thiện dương:

\[
\boxed{\Delta=M_A-M_B.}
\]

Quy ước này giúp \(\Delta>0\) luôn có nghĩa mô hình B tốt hơn theo metric đang xét. Khi báo cáo, phải nói rõ chiều tính để người đọc không nhầm dấu.

Effect size mô tả mức khác biệt theo đơn vị của metric. Ví dụ, accuracy tăng từ 92% lên 94% là tăng **2 điểm phần trăm** (*percentage points*, pp). Đây không phải tăng 2 phần trăm tương đối.

### 1.2. Ý nghĩa thống kê: khác biệt có thể chỉ do ngẫu nhiên lấy mẫu?

Ta chỉ quan sát một tập dữ liệu hữu hạn. Nếu lấy một mẫu test khác từ cùng quần thể mục tiêu, metric có thể thay đổi. Kiểm định thống kê và khoảng tin cậy giúp định lượng mức bất định do lấy mẫu dưới những giả định đã nêu.

Ý nghĩa thống kê thường được đánh giá bằng kiểm định giả thuyết hoặc khoảng tin cậy. Nó không tự trả lời mức cải thiện có đủ lớn để đáng triển khai hay không.

### 1.3. Ý nghĩa thực tế: cải thiện có đáng để sử dụng?

Ý nghĩa thực tế xem xét tác động của cải thiện trong bối cảnh ứng dụng:

- Số lỗi hoặc sự kiện được giảm trong một ngày, tháng hoặc năm.
- Chi phí xử lý false positive và false negative.
- Thời gian, tài nguyên và nhân lực tiết kiệm được.
- Độ trễ dự đoán, bộ nhớ, chi phí tính toán và chi phí bảo trì.
- Rủi ro, độ tin cậy và tác động đến từng nhóm người dùng.

Một thay đổi có thể có p-value rất nhỏ nhưng chỉ tăng accuracy 0.01 pp, không tạo ra lợi ích đủ bù chi phí triển khai. Ngược lại, một cải thiện 3 pp có thể rất đáng kể nhưng khoảng tin cậy rộng; cần thêm dữ liệu trước khi kết luận chắc chắn.

### 1.4. Bảng phân biệt

| Khái niệm | Câu hỏi | Bằng chứng thường dùng |
| --- | --- | --- |
| Effect size | Khác biệt lớn đến đâu? | Chênh lệch metric, mức giảm lỗi, odds ratio hoặc hiệu ứng theo đơn vị phù hợp. |
| Statistical significance | Dữ liệu có cung cấp bằng chứng về khác biệt so với giả thuyết không? | p-value, kiểm định giả thuyết, khoảng tin cậy. |
| Practical significance | Khác biệt có đủ giá trị để thay đổi quyết định không? | Ngưỡng cải thiện tối thiểu, chi phí-lợi ích, ràng buộc vận hành và rủi ro. |

Ba câu hỏi bổ sung cho nhau. Không nên thay thế một câu hỏi bằng một con số duy nhất.

## 2. Đo độ lớn cải thiện

### 2.1. Cải thiện tuyệt đối và tương đối

Với accuracy:

\[
\Delta_{\text{pp}}=Accuracy_B-Accuracy_A.
\]

Nếu muốn biểu diễn phần trăm thay đổi tương đối so với baseline:

\[
\Delta_{\text{relative}}
=\frac{M_B-M_A}{|M_A|}\times100\%.
\]

Chỉ số tương đối có thể gây hiểu nhầm khi baseline gần 0 hoặc metric có mốc 0 không mang ý nghĩa tỷ lệ. Vì vậy, nên báo cáo cải thiện tuyệt đối trước, rồi mới thêm tỷ lệ tương đối khi nó có diễn giải hợp lý.

### 2.2. Mức giảm lỗi

Với metric lỗi càng thấp càng tốt, mức giảm lỗi tương đối là:

\[
\boxed{
\text{Relative error reduction}
=\frac{E_A-E_B}{E_A}\times100\%.
}
\]

Ví dụ, accuracy tăng từ 92% lên 94%:

- Cải thiện accuracy tuyệt đối: \(94\%-92\%=2\) pp.
- Thay đổi tương đối của accuracy: \(2/92\approx2.17\%\).
- Error rate giảm từ 8% xuống 6%.
- Relative error reduction: \((8-6)/8=25\%\).

Ba cách diễn đạt đều đúng theo định nghĩa riêng, nhưng nhấn mạnh những góc nhìn khác nhau. Báo cáo cần ghi rõ đang nói về điểm phần trăm, thay đổi tương đối của metric hay mức giảm lỗi.

### 2.3. Chọn effect size phù hợp với metric

| Metric | Cách báo cáo cải thiện |
| --- | --- |
| Accuracy, precision, recall, F1 | Chênh lệch tuyệt đối theo điểm phần trăm; có thể thêm thay đổi tương đối. |
| RMSE, MAE, log loss | Chênh lệch theo đơn vị metric và mức giảm lỗi tương đối. |
| ROC-AUC, Average Precision | Chênh lệch AUC/AP; nêu rõ cách tính và tập đánh giá. |
| Thời gian dự đoán | Chênh lệch mili giây, tỷ lệ tăng/giảm và phân vị độ trễ. |
| Chi phí vận hành | Số tiền hoặc nguồn lực tiết kiệm trong một khoảng thời gian xác định. |

Khi metric không có đơn vị trực quan, hãy chuyển effect size thành tác động dễ hiểu nếu có thể, chẳng hạn số lỗi giảm trên 10.000 lượt dự đoán.

## 3. Khoảng tin cậy của mức cải thiện

### 3.1. Khoảng tin cậy cho biết điều gì?

Một ước lượng effect size từ test set luôn có độ bất định. Khoảng tin cậy (*confidence interval*, CI) biểu diễn một dải giá trị tương thích với dữ liệu và phương pháp lấy mẫu đã dùng.

Giả sử ta ước lượng chênh lệch metric là \(\hat\Delta\). Khoảng tin cậy 95% có dạng:

\[
\boxed{CI_{95\%}=[L,U].}
\]

Trong cách diễn giải tần suất, nếu lặp lại quy trình lấy mẫu và xây dựng khoảng tin cậy rất nhiều lần dưới cùng giả định, khoảng 95% các khoảng được tạo theo phương pháp đó sẽ bao phủ tham số thật. Không nên diễn giải CI 95% như xác suất 95% rằng tham số cố định nằm trong chính khoảng đã quan sát.

Khoảng tin cậy cho biết cả hướng lẫn độ chính xác của ước lượng. Một khoảng hẹp cho thấy ước lượng ít biến động hơn theo phương pháp lấy mẫu; khoảng rộng cho thấy dữ liệu chưa xác định được mức hiệu ứng chính xác.

### 3.2. Đọc CI cùng ngưỡng cải thiện tối thiểu

Giả sử mức cải thiện tối thiểu có ý nghĩa thực tế được xác định trước là \(\delta_{\min}>0\). Khi hướng \(\Delta>0\) là tốt hơn:

| Vị trí CI | Diễn giải |
| --- | --- |
| \(L>0\) và \(L>\delta_{\min}\) | Có bằng chứng về cải thiện; ngay cả cận dưới cũng vượt ngưỡng thực tế đã đặt. |
| \(L>0\), nhưng \(L\le\delta_{\min}<U\) | Có bằng chứng về cải thiện dương, nhưng chưa chắc mức cải thiện vượt ngưỡng thực tế. |
| \(L\le0\le U\) | Chưa xác định rõ hướng khác biệt; dữ liệu còn tương thích với không cải thiện hoặc suy giảm. |
| \(U<0\) | Khoảng tin cậy nghiêng về suy giảm của mô hình B theo quy ước dấu. |

Nếu toàn bộ CI nằm trong vùng \([-\delta_{\min},\delta_{\min}]\), hiệu ứng có thể được xem là nhỏ hơn ngưỡng thực tế đã định trong phạm vi độ chính xác của phép đo. Để kết luận tương đương hoặc không thua kém theo nghĩa kiểm định, cần thiết kế kiểm định equivalence/non-inferiority với biên được xác định trước; chỉ thấy p-value lớn hơn 0.05 không đủ để chứng minh hai mô hình tương đương.

### 3.3. Vì sao so sánh ghép cặp quan trọng?

Khi hai mô hình được đánh giá trên **cùng một tập mẫu**, dự đoán của chúng có liên hệ với nhau. Một mẫu khó có thể làm cả hai mô hình sai; một mẫu dễ có thể làm cả hai đúng. So sánh ghép cặp giữ lại cấu trúc này và thường cho ước lượng chênh lệch chính xác hơn so với coi hai nhóm kết quả là độc lập.

Với mỗi mẫu \(i\), có thể xem chênh lệch loss:

\[
d_i=L(y_i,\hat y_{B,i})-L(y_i,\hat y_{A,i}).
\]

Nếu loss càng thấp càng tốt, \(d_i<0\) có nghĩa mô hình B tốt hơn trên mẫu đó. Trung bình các chênh lệch:

\[
\bar d=\frac{1}{n}\sum_{i=1}^{n}d_i
\]

là một effect size ghép cặp cho loss. Có thể dùng bootstrap ghép cặp, permutation test hoặc phương pháp phù hợp với phân phối của \(d_i\) để ước lượng CI và kiểm định.

Không được ghép cặp hai mô hình nếu chúng được đánh giá trên hai tập mẫu khác nhau không có quan hệ tương ứng. Khi đó phải dùng phương pháp cho hai mẫu độc lập hoặc thiết kế lại phép đánh giá.

### 3.4. Bootstrap ghép cặp

Bootstrap tạo nhiều mẫu giả lập bằng cách lấy lại mẫu có hoàn lại từ tập đánh giá. Với so sánh hai mô hình trên cùng test cases, mỗi lần bootstrap phải lấy **cùng chỉ số mẫu** cho cả hai mô hình, rồi tính lại metric và chênh lệch:

1. Lấy \(n\) chỉ số mẫu có hoàn lại từ \(1,\ldots,n\).
2. Tính metric của A và B trên đúng các chỉ số đó.
3. Tính \(\Delta_b=M_B^{(b)}-M_A^{(b)}\) nếu metric càng cao càng tốt.
4. Lặp nhiều lần, thu được phân phối bootstrap của \(\Delta\).
5. Dùng các phân vị phù hợp, chẳng hạn 2.5% và 97.5%, làm CI percentile.

Bootstrap cần lấy mẫu theo đơn vị độc lập. Nếu dữ liệu có nhiều bản ghi của cùng khách hàng, bệnh nhân, thiết bị hoặc episode, lấy mẫu từng hàng có thể đánh giá thấp độ bất định; nên bootstrap theo group/cluster hoặc đơn vị triển khai độc lập.

Với dữ liệu phân loại rất mất cân bằng, bootstrap phân tầng có thể giữ số mẫu dương/âm trong mỗi lần lấy mẫu nếu mục tiêu là điều kiện theo tỷ lệ lớp quan sát. Nếu muốn phản ánh cả biến động prevalence của quần thể, phải chọn thiết kế lấy mẫu phù hợp thay vì tự động giữ tỷ lệ lớp.

## 4. Kiểm định giả thuyết và p-value

### 4.1. Đặt giả thuyết

Khi so sánh hai mô hình, một thiết lập thường gặp là:

\[
H_0:\Delta=0
\qquad\text{và}\qquad
H_1:\Delta\ne0.
\]

\(H_0\) là giả thuyết không có khác biệt theo metric đã định; \(H_1\) là có khác biệt. Nếu trước khi thu thập dữ liệu ta đã xác định chỉ quan tâm cải thiện theo một chiều, có thể dùng kiểm định một phía. Không nên chọn kiểm định một phía sau khi đã nhìn thấy hướng kết quả.

Mức ý nghĩa \(\alpha\), thường chọn 0.05, là xác suất mắc lỗi loại I được kiểm soát theo giả định của kiểm định khi \(H_0\) đúng. Nó không phải xác suất \(H_0\) đúng.

### 4.2. p-value là gì?

p-value là xác suất, **giả sử \(H_0\) và các giả định của kiểm định đúng**, quan sát được thống kê kiểm định ít nhất cực đoan như kết quả thực tế theo hướng kiểm định đã chọn.

- p-value nhỏ cho biết dữ liệu khó phù hợp với \(H_0\) theo mô hình kiểm định.
- p-value lớn cho biết chưa có đủ bằng chứng để bác bỏ \(H_0\); điều đó không chứng minh \(H_0\) đúng.
- p-value không cho biết effect size lớn hay nhỏ.
- p-value không phải xác suất mô hình B tốt hơn mô hình A.

Một p-value rất nhỏ có thể đi kèm cải thiện thực tế rất nhỏ khi cỡ mẫu lớn. Ngược lại, một cải thiện có vẻ đáng kể nhưng p-value lớn có thể xuất hiện khi dữ liệu ít hoặc biến động cao.

### 4.3. Ý nghĩa thống kê không đồng nghĩa ý nghĩa thực tế

Giả sử với một triệu dự đoán, mô hình B tăng accuracy từ 95.000% lên 95.005%. Chênh lệch rất nhỏ có thể được ước lượng đủ chính xác để đạt p-value thấp, nhưng chỉ tương ứng khoảng 5 dự đoán đúng thêm trên 100.000 mẫu. Giá trị này có đáng triển khai hay không phụ thuộc chi phí và mục tiêu ứng dụng.

Ngược lại, nếu một tập test nhỏ cho thấy accuracy tăng 3 điểm phần trăm nhưng CI rất rộng và p-value không nhỏ, kết quả có thể hứa hẹn nhưng chưa đủ chắc chắn. Cần thêm dữ liệu hoặc một lần đánh giá độc lập trước khi kết luận.

### 4.4. Lỗi loại I, lỗi loại II và power

- **Type I error:** bác bỏ \(H_0\) khi \(H_0\) thực sự đúng; xác suất mục tiêu được kiểm soát bởi \(\alpha\).
- **Type II error:** không bác bỏ \(H_0\) khi có hiệu ứng theo \(H_1\); xác suất thường ký hiệu \(\beta\).
- **Statistical power:** \(1-\beta\), xác suất phát hiện hiệu ứng đã xác định trong những giả định thiết kế.

Power phụ thuộc cỡ mẫu, độ biến thiên, mức hiệu ứng, thiết kế ghép cặp và \(\alpha\). Trước một thử nghiệm quan trọng, nên xác định effect size tối thiểu muốn phát hiện, mức ý nghĩa và power mục tiêu (chẳng hạn 80% hoặc 90%) để ước lượng cỡ mẫu cần thiết.

Nếu thử nghiệm có quá ít mẫu, việc không đạt ý nghĩa thống kê có thể chỉ phản ánh thiếu power. Không nên diễn giải nó thành kết luận không có tác động.

## 5. Chọn phép kiểm định phù hợp

Không có một kiểm định duy nhất phù hợp cho mọi cách so sánh. Hãy xác định metric, đơn vị lấy mẫu, dữ liệu có ghép cặp hay không và giả định thống kê trước khi chọn phép kiểm định.

### 5.1. McNemar cho hai bộ phân loại trên cùng mẫu

Với hai mô hình phân loại được đánh giá trên cùng các ví dụ, McNemar tập trung vào những trường hợp hai mô hình bất đồng về tính đúng/sai:

- \(b\): A dự đoán sai, B dự đoán đúng.
- \(c\): A dự đoán đúng, B dự đoán sai.

Những trường hợp cả hai cùng đúng hoặc cùng sai không đóng góp vào thống kê bất đồng. Dưới giả thuyết không về tỷ lệ đúng bằng nhau, hai hướng bất đồng có xác suất như nhau. Có thể dùng kiểm định nhị thức chính xác trên \(b+c\) trường hợp bất đồng; với số bất đồng đủ lớn, có xấp xỉ chi-square McNemar:

\[
\chi^2\approx\frac{(|b-c|-1)^2}{b+c},
\]

trong đó phép trừ 1 là hiệu chỉnh liên tục. Một dạng không hiệu chỉnh cũng thường gặp khi cỡ mẫu lớn. Khi số bất đồng nhỏ, ưu tiên phiên bản chính xác.

McNemar phù hợp để so sánh tỷ lệ phân loại đúng trên cùng mẫu. Nó không trực tiếp kiểm định chênh lệch ROC-AUC, AP hoặc log loss.

### 5.2. Paired bootstrap cho metric tổng hợp

Với accuracy, F1, ROC-AUC, AP hoặc metric tính trên toàn bộ tập, có thể dùng paired bootstrap:

- Lấy lại mẫu các quan sát test.
- Giữ nguyên cặp nhãn thật và đầu ra của hai mô hình tại cùng chỉ số.
- Tính lại metric A và B trên từng mẫu bootstrap.
- Lưu chênh lệch metric ở mỗi lần lặp.

Phân vị của phân phối chênh lệch cung cấp khoảng tin cậy bootstrap. Với dữ liệu mất cân bằng, có thể bootstrap phân tầng theo lớp nếu mục tiêu là điều kiện theo tỷ lệ lớp quan sát. Với dữ liệu theo nhóm, cần lấy mẫu theo group thay vì từng hàng.

### 5.3. Kiểm định cho chênh lệch loss theo từng mẫu

Nếu mỗi mẫu có một loss cho từng mô hình, tạo:

\[
d_i=L_{B,i}-L_{A,i}.
\]

Có thể cân nhắc:

- Paired t-test nếu các chênh lệch độc lập giữa đơn vị lấy mẫu và phân phối trung bình có thể xấp xỉ chuẩn đủ tốt.
- Paired permutation test nếu có thể hoán đổi nhãn A/B trong từng cặp theo giả định trao đổi dưới giả thuyết không.
- Wilcoxon signed-rank cho chênh lệch ghép cặp khi các giả định phù hợp; phép kiểm định này không phải lựa chọn tự động cho mọi phân phối.

Khi dữ liệu có cấu trúc nhóm hoặc thời gian, giả định độc lập giữa các \(d_i\) có thể không đúng. Cần chọn đơn vị phân tích hoặc phương pháp resampling phù hợp.

### 5.4. So sánh ROC-AUC

Khi hai ROC-AUC được tính trên cùng tập test, hai ước lượng có tương quan. Có thể dùng kiểm định DeLong cho hai AUC tương quan hoặc paired bootstrap để ước lượng CI của chênh lệch AUC.

Không nên áp dụng kiểm định dành cho hai AUC độc lập nếu cả hai mô hình dùng chung các mẫu test. Cũng cần kiểm tra test có đủ mẫu ở cả hai lớp; nếu thiếu một lớp, ROC-AUC không xác định.

### 5.5. So sánh bằng cross-validation

Nếu dùng cross-validation, hãy cho hai mô hình dùng **cùng các fold và cùng cách chia** để phép so sánh công bằng. Tuy nhiên, các fold không phải các mẫu độc lập hoàn toàn: tập train của các fold chồng lấn nhau. Vì vậy, không nên lấy \(k\) điểm số fold rồi áp dụng paired t-test thông thường như thể có \(k\) thí nghiệm độc lập.

Khi cần ước lượng quy trình lựa chọn mô hình, có thể dùng nested cross-validation; khi cần kiểm định khác biệt, chọn phương pháp đã tính đến cấu trúc phụ thuộc của thiết kế hoặc giữ một test set độc lập đủ lớn để so sánh ghép cặp. Lặp lại cross-validation giúp quan sát độ biến động nhưng không tự biến các lần lặp thành mẫu độc lập.

### 5.6. Khi hai nhóm quan sát độc lập

Nếu mô hình A và B được đánh giá trên hai nhóm người dùng hoặc hai giai đoạn hoàn toàn khác nhau, không thể ghép từng dự đoán thành cặp. Có thể dùng bootstrap độc lập hoặc kiểm định hai mẫu phù hợp với metric và thiết kế lấy mẫu. Với chênh lệch trung bình loss trên các đơn vị độc lập, Welch's t-test có thể phù hợp nếu các giả định về độc lập và phân phối được đáp ứng.

Tuy nhiên, nếu A chỉ được chạy trong giai đoạn trước còn B chỉ chạy trong giai đoạn sau, khác biệt có thể do thay đổi mùa vụ, người dùng hoặc quy trình thay vì do mô hình. Một phép kiểm định hai mẫu không tự loại bỏ nhiễu này. Nếu đánh giá online, có thể phân bổ ngẫu nhiên các đơn vị độc lập vào hai nhánh A/B, xác định trước metric và thời gian thử nghiệm, đồng thời kiểm soát việc một người dùng bị phơi nhiễm với cả hai nhánh.

## 6. Ý nghĩa thực tế và ngưỡng cải thiện tối thiểu

### 6.1. Xác định minimum practical effect trước khi xem kết quả

Đặt ngưỡng cải thiện tối thiểu có ý nghĩa thực tế, ký hiệu \(\delta_{\min}\), trước khi phân tích kết quả test. Ngưỡng này nên được xác định từ:

- Chi phí của các loại lỗi.
- Khối lượng dự đoán và số sự kiện trong một khoảng thời gian.
- Giá trị của việc giảm lỗi hoặc tăng khả năng phát hiện.
- Chi phí phát triển, triển khai, giám sát và bảo trì.
- Tác động đến độ trễ, năng lực tính toán và trải nghiệm người dùng.
- Mức rủi ro chấp nhận được.

Ví dụ, nhóm sản phẩm có thể xác định accuracy tăng tối thiểu 0.5 điểm phần trăm mới đủ bù chi phí chuyển đổi. Với một hệ thống phát hiện lỗi hiếm, nhóm có thể quan tâm số false negative giảm trên 10.000 lượt, trong khi số cảnh báo giả không vượt quá năng lực kiểm tra.

Ngưỡng phải được xác định theo mục tiêu ứng dụng, không chọn sau khi đã thấy kết quả để làm cho kết luận thuận lợi.

### 6.2. Chuyển metric thành tác động vận hành

Một chênh lệch metric sẽ dễ diễn giải hơn nếu quy đổi sang khối lượng thực:

Nếu accuracy tăng \(\Delta=0.02\) trên 50.000 lượt dự đoán tương tự tập đánh giá, số dự đoán đúng kỳ vọng tăng khoảng:

\[
50.000\times0.02=1.000.
\]

Đây là ước lượng kỳ vọng dưới giả định dữ liệu triển khai có phân phối tương tự. Nó không có nghĩa chắc chắn mỗi kỳ sẽ tăng đúng 1.000 dự đoán đúng.

Với bài toán có chi phí FP và FN khác nhau, không nên quy đổi chỉ bằng accuracy. Hãy dùng confusion matrix tại threshold vận hành và tính:

\[
\text{Expected cost}
=C_{FP}\cdot FP+C_{FN}\cdot FN
+C_{\text{operation}}.
\]

So sánh tổng chi phí hoặc lợi ích ròng giữa hai phương án trên cùng quy mô và cùng khoảng thời gian.

### 6.3. Cải thiện metric có thể đi kèm chi phí khác

Mô hình B có thể tăng F1 nhưng:

- Thời gian dự đoán tăng gấp đôi.
- Bộ nhớ cần thiết vượt giới hạn thiết bị.
- Calibration kém hơn, khiến xác suất khó dùng để ra quyết định.
- Một nhóm dữ liệu quan trọng có recall thấp hơn.
- Hệ thống phức tạp hơn, khó giải thích hoặc khó bảo trì.

Do đó, ý nghĩa thực tế là đánh giá tổng thể theo các ràng buộc. Không nên tối ưu một metric rồi bỏ qua các chỉ số quan trọng khác.

### 6.4. Ba kết luận thường gặp

| Bằng chứng thống kê | So với ngưỡng thực tế | Kết luận phù hợp |
| --- | --- | --- |
| Có bằng chứng cải thiện | CI nằm hoàn toàn trên \(\delta_{\min}\) | Cải thiện vừa có bằng chứng thống kê vừa vượt ngưỡng thực tế đã định. |
| Có bằng chứng cải thiện | CI dương nhưng còn giao với \(\delta_{\min}\) | Có cải thiện, nhưng chưa chắc đủ lớn để đáng triển khai. |
| Chưa đủ bằng chứng khác biệt | CI rộng hoặc chứa 0 | Kết quả chưa kết luận; cân nhắc thêm dữ liệu hoặc đánh giá. |

Một trường hợp khác là CI nằm trọn trong biên tương đương đã xác định. Khi đó có thể kết luận hai phương án tương đương trong giới hạn thực tế đã định nếu dùng thiết kế equivalence test thích hợp.

## 7. Ví dụ tính tay: khác biệt có ý nghĩa thống kê và thực tế

### 7.1. Dữ liệu so sánh ghép cặp

Giả sử hai mô hình A và B được đánh giá trên cùng 2.000 mẫu độc lập. Ta đếm số trường hợp hai mô hình cùng đúng/sai hoặc bất đồng:

| Kết quả trên cùng mẫu | Số mẫu |
| --- | ---: |
| A đúng, B đúng | 1.810 |
| A sai, B sai | 90 |
| A sai, B đúng | 70 |
| A đúng, B sai | 30 |
| **Tổng** | **2.000** |

Số lỗi của A là \(90+70=160\); số lỗi của B là \(90+30=120\). Do đó:

\[
Accuracy_A=\frac{2.000-160}{2.000}=92\%,
\]

\[
Accuracy_B=\frac{2.000-120}{2.000}=94\%.
\]

Mức cải thiện tuyệt đối:

\[
\Delta=94\%-92\%=\boxed{2\text{ điểm phần trăm}}.
\]

Mức giảm lỗi tương đối:

\[
\frac{160-120}{160}\times100\%=25\%.
\]

Như vậy, mô hình B tăng accuracy 2 pp và giảm 25% số lỗi so với baseline trên tập ví dụ này.

### 7.2. Kiểm định ghép cặp

Với McNemar:

- \(b=70\): A sai, B đúng.
- \(c=30\): A đúng, B sai.

Dưới \(H_0\), hai hướng bất đồng có xác suất bằng nhau. Kiểm định nhị thức chính xác trên \(b+c=100\) trường hợp bất đồng cho p-value nhỏ hơn 0.001. Điều này cung cấp bằng chứng thống kê rằng tỷ lệ đúng của hai mô hình khác nhau theo thiết kế kiểm định.

Một khoảng tin cậy ghép cặp xấp xỉ 95% cho chênh lệch accuracy trong ví dụ này vào khoảng:

\[
CI_{95\%}(\Delta)\approx[1.0,\;3.0]\text{ pp}.
\]

Có thể thấy cách ước lượng bằng biến chênh lệch đúng/sai theo từng mẫu:

\[
d_i=
\begin{cases}
1,&A\text{ sai và }B\text{ đúng},\\
-1,&A\text{ đúng và }B\text{ sai},\\
0,&\text{hai mô hình cùng đúng hoặc cùng sai}.
\end{cases}
\]

Trong ví dụ, \(\bar d=(70-30)/2.000=0.02\), độ lệch chuẩn mẫu của \(d_i\) xấp xỉ 0.223 và sai số chuẩn \(s_d/\sqrt{n}\) xấp xỉ 0.005. Khoảng Wald gần đúng là \(\bar d\pm1.96s_d/\sqrt{n}\), cho kết quả xấp xỉ [0.010, 0.030], tức [1.0, 3.0] pp sau khi làm tròn.

Khoảng này cho biết cải thiện ước lượng là dương và có độ bất định nhất định. Khi triển khai phân tích thực, nên dùng phương pháp CI phù hợp với thiết kế và báo cáo cách tính; con số trên chỉ minh họa cách đọc một CI ghép cặp.

### 7.3. Đánh giá ý nghĩa thực tế

Giả sử trước khi xem kết quả, nhóm đã đặt ngưỡng cải thiện tối thiểu là:

\[
\delta_{\min}=0.5\text{ pp}.
\]

Cận dưới CI xấp xỉ 1.0 pp, cao hơn ngưỡng 0.5 pp. Theo tiêu chí đã đặt, kết quả vừa có bằng chứng thống kê về cải thiện, vừa có bằng chứng rằng mức cải thiện vượt ngưỡng thực tế tối thiểu.

Nếu mô hình B đồng thời làm tăng độ trễ gấp ba hoặc chi phí vận hành vượt ngân sách, quyết định triển khai vẫn cần đánh giá chi phí-lợi ích. Ý nghĩa thống kê và ngưỡng metric không thay thế các ràng buộc sản phẩm.

### 7.4. Trường hợp p-value nhỏ nhưng cải thiện không đáng kể

Giả sử một tập dữ liệu rất lớn cho thấy accuracy tăng từ 99.000% lên 99.005%, với CI rất hẹp và p-value nhỏ. Chênh lệch có thể khác 0 một cách đáng tin cậy, nhưng chỉ tương ứng khoảng 5 dự đoán đúng thêm trên 100.000 lượt nếu phân phối giữ nguyên.

Nếu chi phí triển khai mô hình mới lớn hơn lợi ích của số dự đoán đúng tăng thêm, cải thiện đó có ý nghĩa thống kê nhưng chưa có ý nghĩa thực tế. Cần báo cáo cả effect size và tác động vận hành, không chỉ p-value.

## 8. Thực hành Python: McNemar và paired bootstrap

### 8.1. McNemar exact cho correctness

Đoạn mã sau so sánh hai bộ dự đoán nhị phân trên cùng nhãn thật:

~~~python
import numpy as np
from scipy.stats import binomtest

# y_true, y_pred_a and y_pred_b must refer to the same test examples.
a_wrong_b_right = np.sum(
    (y_pred_a != y_true) & (y_pred_b == y_true)
)
a_right_b_wrong = np.sum(
    (y_pred_a == y_true) & (y_pred_b != y_true)
)

n_discordant = a_wrong_b_right + a_right_b_wrong
if n_discordant == 0:
    mcnemar_p_value = 1.0
else:
    mcnemar_p_value = binomtest(
        a_wrong_b_right,
        n=n_discordant,
        p=0.5,
        alternative="two-sided",
    ).pvalue

print("A wrong, B right:", a_wrong_b_right)
print("A right, B wrong:", a_right_b_wrong)
print("Exact McNemar p-value:", mcnemar_p_value)
~~~

Đây là kiểm định cho khác biệt tỷ lệ đúng trên các cặp mẫu. Không dùng đoạn mã này để kết luận trực tiếp rằng ROC-AUC hoặc AP khác nhau; với các metric đó cần so sánh metric trên các mẫu bootstrap ghép cặp hoặc dùng kiểm định chuyên biệt.

### 8.2. Paired bootstrap cho metric

Ví dụ dưới đây dùng bootstrap phân tầng theo lớp cho bài toán phân loại nhị phân. Hai đầu ra mô hình luôn được lấy theo cùng chỉ số mẫu. Tham số `metric` có thể là hàm nhận nhãn thật và đầu ra mô hình, chẳng hạn `accuracy_score`, `f1_score`, `roc_auc_score` hoặc `average_precision_score`.

~~~python
import numpy as np


def paired_stratified_bootstrap(
    y_true,
    output_a,
    output_b,
    metric,
    n_boot=5000,
    seed=42,
    higher_is_better=True,
):
    y_true = np.asarray(y_true)
    output_a = np.asarray(output_a)
    output_b = np.asarray(output_b)

    if not (
        len(y_true) == len(output_a) == len(output_b)
    ):
        raise ValueError("All arrays must contain the same samples")

    classes = np.unique(y_true)
    if classes.size != 2:
        raise ValueError("This example expects binary classification")

    class_indices = [
        np.flatnonzero(y_true == label)
        for label in classes
    ]
    if any(indices.size == 0 for indices in class_indices):
        raise ValueError("Both classes must be present")

    sign = 1.0 if higher_is_better else -1.0
    point_delta = sign * (
        metric(y_true, output_b) - metric(y_true, output_a)
    )

    rng = np.random.default_rng(seed)
    deltas = np.empty(n_boot)

    for b in range(n_boot):
        sampled_indices = np.concatenate([
            rng.choice(indices, size=len(indices), replace=True)
            for indices in class_indices
        ])
        delta_b = sign * (
            metric(y_true[sampled_indices], output_b[sampled_indices])
            - metric(y_true[sampled_indices], output_a[sampled_indices])
        )
        deltas[b] = delta_b

    lower, upper = np.quantile(deltas, [0.025, 0.975])
    return point_delta, (lower, upper)
~~~

Ví dụ gọi cho Average Precision:

~~~python
from sklearn.metrics import average_precision_score

delta_ap, ci_ap = paired_stratified_bootstrap(
    y_true,
    y_score_a,
    y_score_b,
    metric=average_precision_score,
    higher_is_better=True,
)

print("AP improvement:", delta_ap)
print("95% paired bootstrap CI:", ci_ap)
~~~

Với dữ liệu có nhiều mẫu thuộc cùng một khách hàng, thiết bị hoặc episode, thay bootstrap từng mẫu bằng bootstrap theo group. Nếu mục tiêu là phản ánh prevalence tự nhiên thay vì giữ tỷ lệ lớp của test, cần chọn thiết kế bootstrap tương ứng và ghi rõ giả định.

## 9. Thiết kế đánh giá để kết luận đáng tin cậy

### 9.1. Xác định câu hỏi và metric chính trước

Trước khi chạy nhiều mô hình, hãy ghi rõ:

- Mô hình baseline và mô hình ứng viên.
- Metric chính và chiều tốt hơn.
- Đơn vị lấy mẫu độc lập (người, thiết bị, giao dịch, episode hoặc thời điểm).
- Mức cải thiện tối thiểu \(\delta_{\min}\).
- Mức ý nghĩa \(\alpha\), power mục tiêu và cách ước lượng cỡ mẫu.
- Phép kiểm định/CI và giả định.
- Các metric phụ và các ràng buộc vận hành.

Việc định trước giúp hạn chế lựa chọn metric hoặc ngưỡng sau khi nhìn kết quả.

### 9.2. Cỡ mẫu và power

Để thiết kế cỡ mẫu, cần ước lượng độ biến thiên của metric hoặc chênh lệch ghép cặp từ dữ liệu thí điểm, xác định hiệu ứng nhỏ nhất cần phát hiện, chọn \(\alpha\) và power mục tiêu. Với McNemar, số trường hợp bất đồng và tỷ lệ bất đồng theo hai hướng ảnh hưởng đến power; tổng số mẫu đơn thuần chưa đủ để mô tả thiết kế.

Không nên thu thập dữ liệu rồi liên tục kiểm tra p-value mỗi ngày và dừng ngay khi p nhỏ hơn 0.05 nếu chưa có kế hoạch sequential testing. Việc xem lặp lại kết quả có thể làm tăng xác suất dương tính giả; cần thiết kế quy tắc dừng và điều chỉnh phù hợp.

### 9.3. Nhiều mô hình, nhiều metric và multiple testing

Nếu thử nhiều mô hình, nhiều tập đặc trưng, nhiều threshold và nhiều metric, xác suất tìm được một kết quả có p-value nhỏ chỉ do may mắn sẽ tăng.

Các biện pháp:

- Xác định một metric chính và một phép so sánh chính.
- Đánh dấu metric còn lại là phân tích phụ hoặc khám phá.
- Dùng hiệu chỉnh như Holm/Bonferroni cho kiểm định xác nhận khi cần kiểm soát family-wise error.
- Dùng kiểm soát false discovery rate khi mục tiêu là sàng lọc nhiều giả thuyết.
- Báo cáo số lượng so sánh đã thực hiện, không chỉ kết quả thuận lợi.

Không nên chạy hàng trăm thử nghiệm rồi chỉ trình bày mô hình có p-value nhỏ nhất như thể đó là một kiểm định duy nhất.

### 9.4. Tránh leakage trong so sánh mô hình

- Huấn luyện mô hình và chọn hyperparameter trên train/validation.
- Chọn threshold trên validation, không chọn lại trên test.
- Dùng cùng test cases cho cả hai mô hình nếu muốn so sánh ghép cặp.
- Không dùng test để chọn metric, chọn nhóm con hoặc chọn phiên bản mô hình.
- Nếu test có cấu trúc group/time, giữ cấu trúc đó trong bootstrap và phép chia.
- Chỉ mở test cho đánh giá xác nhận sau khi đã khóa quy trình.

Nếu nhiều lần thay đổi mô hình dựa trên cùng test set, kết quả test sẽ dần bị overfit theo quá trình lựa chọn dù mỗi lần chỉ báo một p-value.

## 10. Mẫu báo cáo kết quả so sánh mô hình

Một báo cáo có thể dùng cấu trúc sau:

### 10.1. Thiết kế đánh giá

- **Mục tiêu:** mô hình được dùng để hỗ trợ quyết định nào?
- **Baseline:** tên/phiên bản mô hình A.
- **Ứng viên:** tên/phiên bản mô hình B.
- **Dữ liệu đánh giá:** thời gian, nguồn, số mẫu, số nhóm độc lập và prevalence nếu là phân loại.
- **Cách chia:** random, stratified, group-based hay time-based; có dùng cùng test cases không?
- **Metric chính:** định nghĩa, đơn vị và chiều tốt hơn.
- **Ngưỡng thực tế:** \(\delta_{\min}\) và lý do chọn.
- **Phương pháp thống kê:** CI, phép kiểm định, \(\alpha\), điều chỉnh multiple testing và giả định.

### 10.2. Kết quả định lượng

| Chỉ số | Baseline A | Ứng viên B | Cải thiện B so với A |
| --- | ---: | ---: | ---: |
| Metric chính | ... | ... | ... |
| CI 95% của chênh lệch | — | — | [...] |
| p-value | — | — | ... |
| Metric phụ 1 | ... | ... | ... |
| Độ trễ p50/p95 | ... | ... | ... |
| Chi phí trên mỗi 1.000 lượt | ... | ... | ... |

### 10.3. Diễn giải

Kết luận cần trả lời riêng từng câu hỏi:

1. **Độ lớn:** mô hình B cải thiện bao nhiêu theo metric chính? Có thể quy đổi thành bao nhiêu lỗi giảm hoặc lợi ích tăng trên quy mô vận hành?
2. **Độ bất định:** CI của chênh lệch là bao nhiêu? Kết quả có phụ thuộc mạnh vào mẫu hoặc nhóm dữ liệu nào không?
3. **Ý nghĩa thống kê:** phép kiểm định nào được dùng, p-value là bao nhiêu, giả định và điều chỉnh nhiều phép thử ra sao?
4. **Ý nghĩa thực tế:** CI có vượt ngưỡng \(\delta_{\min}\) không? Lợi ích có bù chi phí và rủi ro không?
5. **Giới hạn:** dữ liệu có đại diện cho triển khai không? Có nhóm nào giảm hiệu năng hoặc metric phụ nào xấu đi không?

Không chỉ ghi “mô hình B tốt hơn có ý nghĩa thống kê”. Hãy viết rõ mức cải thiện, khoảng tin cậy, ngưỡng thực tế và các đánh đổi.

### 10.4. Ví dụ câu kết luận

“Trên cùng tập test gồm 2.000 mẫu, mô hình B tăng accuracy từ 92% lên 94%, tương ứng +2.0 điểm phần trăm và giảm lỗi tương đối 25%. So sánh ghép cặp cho thấy khác biệt có ý nghĩa thống kê theo kiểm định McNemar exact (\(p<0.001\)); CI ghép cặp xấp xỉ 95% của cải thiện là [1.0, 3.0] pp. Với ngưỡng cải thiện tối thiểu đã định trước là 0.5 pp, cận dưới CI vượt ngưỡng. Kết quả ủng hộ việc thử nghiệm triển khai có kiểm soát, với điều kiện độ trễ, chi phí và hiệu năng theo nhóm vẫn đáp ứng yêu cầu.”

Đây là câu kết luận minh họa dựa trên số liệu giả lập ở mục 7. Trong báo cáo thực, thay bằng số liệu và phương pháp đã thực hiện; không sao chép p-value hoặc CI minh họa nếu chưa tính trên dữ liệu của dự án.

## 11. Lỗi thường gặp

| Lỗi | Vì sao gây hiểu nhầm? | Cách làm phù hợp |
| --- | --- | --- |
| Chỉ báo p-value | Không cho biết cải thiện lớn hay nhỏ. | Báo cáo effect size và CI. |
| Gọi tăng 2% khi thực ra tăng 2 pp | Nhầm điểm phần trăm với thay đổi tương đối. | Ghi rõ đơn vị và phép tính. |
| p-value lớn nghĩa là hai mô hình giống nhau | Có thể thiếu power hoặc mẫu quá ít. | Xem CI và thiết kế equivalence/non-inferiority nếu cần. |
| p-value nhỏ nghĩa là đáng triển khai | Khác biệt có thể quá nhỏ để tạo lợi ích. | So sánh với \(\delta_{\min}\) và chi phí vận hành. |
| Coi CI 95% là xác suất 95% tham số nằm trong khoảng đã thấy | Diễn giải sai theo thống kê tần suất. | Giải thích CI qua tính chất bao phủ khi lặp lại quy trình lấy mẫu. |
| So sánh hai mô hình trên hai tập test khác nhau rồi dùng kiểm định ghép cặp | Cặp quan sát không tương ứng. | Dùng cùng mẫu hoặc phương pháp cho mẫu độc lập. |
| Dùng McNemar để kiểm định ROC-AUC | McNemar kiểm tra bất đồng đúng/sai, không phải chênh lệch AUC. | Dùng DeLong hoặc paired bootstrap cho AUC. |
| Coi các fold CV là mẫu độc lập | Các fold có tập train chồng lấn. | Dùng thiết kế/kiểm định có tính đến phụ thuộc hoặc test độc lập. |
| Thử nhiều metric rồi chỉ báo metric tốt nhất | Tăng nguy cơ dương tính giả và cherry-picking. | Định trước metric chính và báo cáo mọi phân tích đã thực hiện. |
| Chọn threshold trên test | Test tham gia tối ưu, kết quả lạc quan. | Chọn trên validation, khóa trước khi test. |
| Bootstrap từng hàng khi dữ liệu theo group | Bỏ qua tương quan trong cùng group và làm CI quá hẹp. | Bootstrap theo đơn vị độc lập thực tế. |
| Không nêu prevalence hoặc số positive | Không đánh giá được độ ổn định của metric lớp dương. | Báo cáo support, prevalence và CI. |

## 12. Bài tập tự luyện

### Đề bài

**Bài 1 — Ba loại ý nghĩa.** Phân biệt effect size, statistical significance và practical significance bằng một ví dụ so sánh hai mô hình.

**Bài 2 — Điểm phần trăm.** Accuracy tăng từ 88% lên 90%. Tính cải thiện tuyệt đối theo pp và thay đổi tương đối của accuracy.

**Bài 3 — Giảm lỗi.** Error rate giảm từ 12% xuống 9%. Tính mức giảm lỗi tương đối.

**Bài 4 — Khoảng tin cậy.** Một chênh lệch metric có CI 95% là [0.8, 1.6] pp. Ngưỡng cải thiện thực tế đã định là 0.5 pp. Có thể kết luận gì?

**Bài 5 — CI chứa 0.** CI 95% của cải thiện là [-0.3, 1.2] pp. Vì sao không nên kết luận hai mô hình tương đương?

**Bài 6 — p-value.** Giải thích p-value = 0.01 theo giả thuyết không. Nêu hai điều không thể suy ra trực tiếp từ giá trị này.

**Bài 7 — McNemar.** Với \(b=70\) và \(c=30\), hướng bất đồng nào có lợi cho mô hình B? Vì sao các trường hợp hai mô hình cùng đúng không đi vào thống kê McNemar?

**Bài 8 — Bootstrap ghép cặp.** Vì sao khi bootstrap so sánh hai mô hình trên cùng test set phải lấy cùng chỉ số mẫu cho cả hai mô hình?

**Bài 9 — Chọn phép kiểm định.** Hai mô hình có cùng test cases và cần so sánh ROC-AUC. Nêu hai cách phù hợp và giải thích vì sao không dùng kiểm định AUC độc lập.

**Bài 10 — Cross-validation.** Vì sao không nên áp dụng paired t-test thông thường trên điểm số của 5 fold như thể chúng độc lập?

**Bài 11 — Ý nghĩa thực tế.** Một mô hình cải thiện metric chính có ý nghĩa thống kê nhưng làm tăng độ trễ p95 gấp ba. Cần thêm thông tin gì trước khi quyết định triển khai?

**Bài 12 — Multiple testing.** Nhóm thử 40 biến thể mô hình và chỉ báo cáo biến thể có p-value nhỏ nhất. Rủi ro là gì và cần thay đổi quy trình ra sao?

### Gợi ý đối chiếu

1. Effect size là mức khác biệt; statistical significance là bằng chứng thống kê so với giả thuyết không; practical significance là mức khác biệt có đủ giá trị theo chi phí và mục tiêu hay không.
2. Cải thiện tuyệt đối \(=90\%-88\%=2\) pp; thay đổi tương đối \(=2/88\approx2.27\%\).
3. Relative error reduction \(=(12-9)/12=25\%\).
4. Cận dưới 0.8 pp lớn hơn 0 và 0.5 pp, nên CI hoàn toàn trên ngưỡng thực tế; theo tiêu chí đã đặt, có bằng chứng về cải thiện đủ lớn.
5. Khoảng vẫn tương thích với suy giảm nhẹ, không khác biệt và cải thiện. Không bác bỏ \(H_0\) không chứng minh tương đương; cần biên tương đương và kiểm định phù hợp.
6. Nếu \(H_0\) và giả định kiểm định đúng, xác suất quan sát thống kê ít nhất cực đoan như kết quả là 1%. Không suy ra xác suất \(H_0\) đúng là 1%, cũng không suy ra effect size lớn.
7. \(b=70\) là A sai/B đúng, có lợi cho B; \(c=30\) là A đúng/B sai. Các cặp cùng đúng hoặc cùng sai không phân biệt hai mô hình nên không góp vào bất đồng.
8. Giữ nguyên tương quan theo từng mẫu, tạo phân phối bootstrap của chênh lệch ghép cặp thay vì chênh lệch từ hai mẫu độc lập giả tạo.
9. Có thể dùng DeLong cho hai AUC tương quan hoặc paired bootstrap. Hai AUC dùng chung mẫu nên có tương quan, không thỏa thiết kế hai mẫu độc lập.
10. Các fold dùng tập train chồng lấn, nên điểm số fold không độc lập như giả định của paired t-test thông thường.
11. Cần biết giới hạn SLA, chi phí tính toán, số yêu cầu mỗi giây, tác động người dùng, lợi ích metric quy đổi thành lỗi/chi phí, và hiệu năng theo nhóm. So sánh tổng lợi ích với chi phí và rủi ro.
12. Thử nhiều lần làm tăng xác suất tìm thấy kết quả nhỏ chỉ do may mắn. Định trước metric/so sánh chính, điều chỉnh multiple testing, dùng validation để chọn và test độc lập để xác nhận.

## Ghi nhớ

- Effect size cho biết mức cải thiện; p-value/CI mô tả bằng chứng và độ bất định; practical significance quyết định cải thiện có đáng áp dụng hay không.
- Báo cáo rõ điểm phần trăm, thay đổi tương đối và mức giảm lỗi; không trộn lẫn các cách diễn đạt.
- Định trước ngưỡng cải thiện tối thiểu \(\delta_{\min}\) và xem CI so với ngưỡng đó.
- Khi hai mô hình dùng cùng mẫu, giữ cấu trúc ghép cặp trong kiểm định hoặc bootstrap.
- McNemar so sánh tỷ lệ đúng trên cặp dự đoán; DeLong hoặc paired bootstrap phù hợp hơn cho so sánh ROC-AUC.
- p-value nhỏ không có nghĩa hiệu ứng lớn; p-value lớn không chứng minh hai mô hình tương đương.
- Cần kiểm soát power, multiple testing, leakage và phụ thuộc giữa các fold/nhóm.
- Quyết định triển khai cần cân nhắc lợi ích thực tế, độ trễ, chi phí, độ ổn định và rủi ro ngoài metric chính.
