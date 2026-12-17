# Kiểm tra calibration và chất lượng xác suất dự đoán

Một mô hình phân loại có thể đạt accuracy cao nhưng vẫn đưa ra xác suất thiếu tin cậy. Ví dụ, trong 100 dự đoán mà mô hình gán xác suất lớp dương khoảng 0.8, nếu chỉ có 55 trường hợp thực sự dương thì mô hình đang **quá tự tin**. Trong những ứng dụng cần xếp hạng rủi ro, ưu tiên cảnh báo, định lượng bất định hoặc hỗ trợ quyết định, việc dự đoán đúng lớp chưa đủ; ta còn cần biết xác suất dự đoán có phản ánh tần suất sự kiện quan sát được hay không.

**Calibration (hiệu chuẩn xác suất)** đánh giá mức độ phù hợp giữa xác suất mô hình dự đoán và tần suất kết quả thực tế. Một mô hình được hiệu chuẩn tốt có thể diễn giải xác suất theo nghĩa thực nghiệm: trong những trường hợp được dự đoán ở mức 0.7, tỷ lệ xảy ra sự kiện tương ứng xấp xỉ 70%, xét trên một tập đủ lớn và một phân phối dữ liệu phù hợp.

Trong module **AI_DEEP_LEARNING**, kiểm tra calibration áp dụng cho mạng ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Nó đặc biệt quan trọng khi đầu ra được dùng để sắp xếp ưu tiên, đặt ngưỡng hành động, kết hợp với quy tắc nghiệp vụ hoặc đưa vào hệ thống cần đánh giá độ tin cậy. Bài học tập trung vào phân loại nhị phân và đa lớp; các nguyên tắc về độ tin cậy và giới hạn khi dữ liệu thay đổi cũng được trình bày.

Sau bài học, người học có thể:

- Phân biệt calibration với accuracy, discrimination và ranking quality.
- Đọc reliability diagram và tính calibration error theo từng bin.
- Giải thích Brier score, log loss, ECE, MCE và giới hạn của từng metric.
- Kiểm tra calibration cho phân loại nhị phân, đa lớp và top-label confidence.
- Áp dụng temperature scaling, Platt scaling hoặc isotonic regression trên dữ liệu hiệu chuẩn độc lập.
- Thiết kế đánh giá không rò rỉ giữa train, validation, calibration và test.
- Phân tích độ bất định thống kê, mất cân bằng lớp, subgroup calibration và dataset shift.

## 1. Xác suất dự đoán và calibration là gì?

### 1.1. Xác suất không chỉ là nhãn dự đoán

Với phân loại nhị phân, mô hình thường xuất một logit \(z\in\mathbb{R}\), rồi chuyển thành xác suất:

\[
\hat p=\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Quy tắc phân lớp với ngưỡng \(\tau\) là:

\[
\hat y=\mathbb{1}[\hat p\geq\tau].
\]

Ngưỡng mặc định thường là 0.5, nhưng có thể thay đổi theo chi phí sai lầm hoặc mục tiêu vận hành. **Calibration đánh giá giá trị \(\hat p\)**, không chỉ nhãn \(\hat y\). Hai mô hình có thể tạo cùng nhãn và cùng accuracy nhưng xác suất rất khác nhau.

Với phân loại \(C\) lớp, mạng thường xuất vector logits \(\boldsymbol{z}\in\mathbb{R}^{C}\) và xác suất softmax:

\[
\hat p_k
=\frac{\exp(z_k)}
{\sum_{j=1}^{C}\exp(z_j)},\qquad
\sum_{k=1}^{C}\hat p_k=1.
\]

Nhãn dự đoán là \(\arg\max_k\hat p_k\), còn vector xác suất cho biết mức phân bổ niềm tin giữa các lớp.

### 1.2. Định nghĩa calibration lý tưởng

Với phân loại nhị phân, một mô hình được hiệu chuẩn hoàn hảo nếu:

\[
\boxed{
\Pr(Y=1\mid\hat P=p)=p
}
\]

cho mọi \(p\) trong miền xác suất có ý nghĩa. Nói cách khác, trong nhóm dự đoán có xác suất \(p\), tần suất nhãn dương thực tế phải bằng \(p\).

Với xác suất đa lớp đầy đủ, điều kiện calibration theo từng lớp (classwise calibration) là:

\[
\Pr(Y=k\mid\hat P_k=p)=p
\quad\text{cho từng lớp }k.
\]

Một điều kiện mạnh hơn là **vector calibration**:

\[
\mathbb{E}[\boldsymbol{Y}\mid\hat{\boldsymbol{P}}]
=\hat{\boldsymbol{P}},
\]

trong đó \(\boldsymbol{Y}\) là one-hot label. Điều kiện này yêu cầu xác suất mỗi lớp phù hợp khi biết toàn bộ vector xác suất. Các dạng calibration khác nhau có thể cho kết luận khác nhau; vì vậy báo cáo cần nêu rõ đang kiểm tra loại nào.

### 1.3. Ví dụ diễn giải

Giả sử mô hình phân loại email thành spam/không spam. Trên một tập kiểm tra có 200 email mà mô hình dự đoán xác suất spam trong khoảng 0.8–0.9, có 170 email thực sự là spam. Tần suất quan sát là \(170/200=0.85\), nằm trong khoảng dự đoán. Đây là dấu hiệu hiệu chuẩn tốt cho **bin đó**, không chứng minh toàn bộ mô hình đã hiệu chuẩn.

Ngược lại, nếu trong 200 email được dự đoán khoảng 0.9 chỉ có 120 email spam, tần suất thực tế là 0.6; mô hình đang quá tự tin ở vùng xác suất cao. Nếu mô hình dự đoán 0.4 nhưng tần suất thực tế là 0.7, mô hình đang đánh giá thấp xác suất sự kiện.

Calibration là một thuộc tính **theo phân phối dữ liệu đánh giá**. Một mô hình có thể được hiệu chuẩn trên một bệnh viện, miền âm thanh hoặc giai đoạn thời gian nhưng mất calibration khi chuyển sang miền khác.

## 2. Calibration khác accuracy và discrimination

### 2.1. Accuracy đo nhãn, calibration đo xác suất

Accuracy ở ngưỡng \(\tau\) là:

\[
\operatorname{Accuracy}
=\frac{1}{N}\sum_{i=1}^{N}
\mathbb{1}[\hat y_i=y_i].
\]

Accuracy chỉ xem quyết định cuối có đúng không. Nó không phân biệt dự đoán xác suất 0.51 và 0.99 nếu cả hai đều vượt ngưỡng và đúng.

**Ví dụ:** hai mô hình cùng dự đoán đúng 90/100 mẫu. Mô hình A gán xác suất 0.55 cho hầu hết dự đoán đúng và 0.45 cho dự đoán sai; mô hình B gán 0.99 cho cả dự đoán đúng lẫn sai. Accuracy có thể bằng nhau, nhưng B có thể quá tự tin nghiêm trọng. Vì vậy không thể dùng accuracy thay cho calibration.

### 2.2. Discrimination và ranking quality

**Discrimination** là khả năng xếp hạng mẫu dương cao hơn mẫu âm. ROC-AUC hoặc average precision thường được dùng để đo khía cạnh này. Một mô hình có thể xếp hạng tốt nhưng xác suất chưa hiệu chuẩn; ngược lại, xác suất có thể hiệu chuẩn ở mức tổng thể nhưng khả năng phân biệt lớp yếu.

| Khía cạnh | Câu hỏi | Ví dụ metric |
| --- | --- | --- |
| Classification performance | Mô hình gán đúng nhãn bao nhiêu? | Accuracy, precision, recall, F1 |
| Discrimination/ranking | Mẫu dương có được xếp cao hơn mẫu âm? | ROC-AUC, average precision |
| Calibration | Xác suất dự đoán có khớp tần suất thực tế? | Reliability diagram, ECE, Brier score, log loss |
| Sharpness/confidence | Xác suất có tập trung xa 0.5 hoặc gần các đỉnh? | Phân phối xác suất dự đoán; cần đọc cùng calibration |

**Sharpness** mô tả độ tập trung của phân phối dự đoán, không tự nói xác suất đúng hay sai. Một mô hình đưa ra xác suất rất cực đoan có thể rất sắc bén nhưng quá tự tin. Mục tiêu là xác suất vừa hữu ích vừa phù hợp với tần suất quan sát, chứ không đơn thuần đẩy mọi dự đoán về 0 hoặc 1.

### 2.3. Calibration có thể cải thiện mà không đổi nhãn dự đoán

Một số phương pháp hậu hiệu chuẩn (post-hoc calibration), đặc biệt temperature scaling, thay đổi độ lớn logits nhưng giữ thứ tự lớp trong từng mẫu. Với phân loại đa lớp, chia toàn bộ logits cho cùng nhiệt độ dương không đổi \(\arg\max\), nên accuracy không đổi, trong khi confidence có thể thay đổi đáng kể.

Điều này cho thấy calibration là một mục tiêu riêng. Một mô hình không cần thay đổi quyết định phân lớp để xác suất trở nên đáng tin hơn. Tuy nhiên, không phải mọi phương pháp hiệu chuẩn đều giữ nguyên nhãn hoặc thứ tự xếp hạng; isotonic regression có thể tạo các xác suất bằng nhau cho nhiều score khác nhau.

## 3. Reliability diagram

### 3.1. Ý tưởng chia bin

Reliability diagram (biểu đồ độ tin cậy) so sánh **confidence dự đoán trung bình** với **tần suất đúng thực tế** trong các nhóm dự đoán. Với bài toán nhị phân, chia \([0,1]\) thành \(M\) bin \(B_1,\ldots,B_M\). Với bin \(B_m\):

\[
\operatorname{conf}(B_m)
=\frac{1}{|B_m|}
\sum_{i\in B_m}\hat p_i,
\]

\[
\operatorname{freq}(B_m)
=\frac{1}{|B_m|}
\sum_{i\in B_m}y_i.
\]

Vẽ \(\operatorname{freq}(B_m)\) theo trục y và \(\operatorname{conf}(B_m)\) theo trục x. Đường chéo \(y=x\) là calibration hoàn hảo theo các bin. Điểm nằm dưới đường chéo nghĩa là tần suất sự kiện thấp hơn confidence dự đoán (quá tự tin); điểm nằm trên đường chéo nghĩa là mô hình dự đoán thấp hơn tần suất quan sát (chưa đủ tự tin).

~~~mermaid
flowchart LR
    A["Logits / xác suất dự đoán"] --> B["Chia thành các bin confidence"]
    B --> C["Tính confidence trung bình mỗi bin"]
    B --> D["Tính tần suất đúng / nhãn dương"]
    C --> E["Reliability diagram"]
    D --> E
    E --> F["So với đường chéo y = x"]
~~~

### 3.2. Ví dụ tính một bin

Một bin có 50 dự đoán xác suất dương. Tổng xác suất là 37.5 nên confidence trung bình:

\[
\operatorname{conf}(B)=37.5/50=0.75.
\]

Trong 50 mẫu, 30 mẫu có nhãn dương, do đó:

\[
\operatorname{freq}(B)=30/50=0.60.
\]

Điểm của bin là \((0.75,0.60)\), nằm dưới đường chéo. Mô hình dự đoán xác suất dương cao hơn tần suất thực tế 0.15 ở nhóm này.

### 3.3. Equal-width và equal-frequency bins

Có hai cách chia bin phổ biến:

- **Equal-width:** chia khoảng xác suất thành các đoạn có cùng độ rộng, ví dụ 10 bin độ rộng 0.1. Dễ diễn giải, nhưng các bin confidence cao có thể chứa rất ít mẫu.
- **Equal-frequency (quantile bins):** sắp xếp confidence rồi chia thành các nhóm có số mẫu gần bằng nhau. Giúp giảm bin quá thưa, nhưng độ rộng xác suất giữa các bin không bằng nhau và các mẫu trùng confidence có thể làm kích thước bin lệch.

Số bin là một lựa chọn phân tích, không phải hằng số phổ quát. Nhiều bin giúp nhìn chi tiết hơn nhưng mỗi bin ít mẫu nên tần suất nhiễu; ít bin ổn định hơn nhưng có thể che khuất sai lệch cục bộ. Nên báo số bin, quy tắc chia và số mẫu trong từng bin.

### 3.4. Đường chéo không phải bằng chứng chắc chắn

Một reliability diagram có điểm nằm gần đường chéo vẫn có thể che giấu sai lệch do:

- Bin quá rộng, trong đó vùng quá tự tin và thiếu tự tin triệt tiêu nhau.
- Bin ít mẫu, tần suất thực tế biến động mạnh.
- Chỉ một số vùng xác suất có dữ liệu; những vùng không có mẫu không thể kết luận.
- Calibration khác nhau giữa nhóm dữ liệu, lớp, thời gian hoặc nguồn thu thập.

Nên hiển thị thêm số lượng mẫu theo bin (histogram confidence) và khoảng tin cậy cho tần suất thực tế. Không nên nối các điểm của bin rỗng hoặc coi chúng là confidence bằng 0.

## 4. Các metric đánh giá calibration và chất lượng xác suất

### 4.1. Expected Calibration Error (ECE)

Với \(M\) bin, Expected Calibration Error (ECE) dạng phổ biến là trung bình sai lệch tuyệt đối giữa confidence và accuracy trong mỗi bin, có trọng số theo số mẫu:

\[
\boxed{
\operatorname{ECE}
=\sum_{m=1}^{M}
\frac{|B_m|}{N}
\left|
\operatorname{acc}(B_m)-\operatorname{conf}(B_m)
\right|
}.
\]

Trong công thức này, với bài toán nhị phân nếu đang kiểm tra xác suất lớp dương, \(\operatorname{acc}(B_m)\) có thể được thay bằng tần suất nhãn dương trong bin. Với **top-label calibration** đa lớp, \(\operatorname{acc}(B_m)\) là tỷ lệ dự đoán lớp cao nhất đúng và \(\operatorname{conf}(B_m)\) là xác suất lớp cao nhất trung bình.

ECE càng gần 0 càng tốt theo cách chia bin đã chọn. Nhưng ECE **không phải một con số bất biến của mô hình**: thay số bin, equal-width/equal-frequency hoặc quy tắc confidence có thể làm kết quả thay đổi.

### 4.2. Maximum Calibration Error (MCE)

MCE lấy sai lệch lớn nhất giữa các bin:

\[
\operatorname{MCE}
=\max_{m=1,\ldots,M}
\left|
\operatorname{acc}(B_m)-\operatorname{conf}(B_m)
\right|.
\]

MCE nhấn mạnh vùng có sai lệch lớn nhất nhưng rất nhạy với bin ít mẫu. Một bin có 3 dự đoán và cả 3 đều sai có thể tạo chênh lệch cực lớn; cần xem số mẫu và khoảng tin cậy trước khi diễn giải.

### 4.3. Brier score

Với phân loại nhị phân, Brier score là sai số bình phương trung bình của xác suất:

\[
\boxed{
\operatorname{BS}
=\frac{1}{N}\sum_{i=1}^{N}
(\hat p_i-y_i)^2
}.
\]

Giá trị nhỏ hơn tốt hơn; với quy ước nhị phân trên, Brier score nằm trong \([0,1]\). Đây là **proper scoring rule**: trong kỳ vọng, người dự đoán tối ưu bằng cách báo đúng xác suất thật của mình.

Với phân loại đa lớp dùng vector xác suất và one-hot target:

\[
\operatorname{BS}_{\mathrm{multi}}
=\frac{1}{N}\sum_{i=1}^{N}
\sum_{k=1}^{C}
(\hat p_{ik}-y_{ik})^2.
\]

Một số tài liệu chia thêm cho \(C\) hoặc dùng quy ước chuẩn hóa khác. Khi báo cáo, phải nêu công thức để so sánh đúng.

Brier score phản ánh đồng thời calibration và khả năng phân biệt/resolution. Vì vậy Brier tốt hơn không nhất thiết đồng nghĩa calibration tốt hơn; một mô hình có thể cải thiện Brier nhờ resolution dù reliability không cải thiện tương ứng.

### 4.4. Phân rã Brier score: reliability, resolution, uncertainty

Với các nhóm dự đoán \(B_m\), đặt:

- \(o_m\): tần suất sự kiện thực tế trong bin \(m\).
- \(p_m\): xác suất dự đoán trung bình trong bin \(m\).
- \(\bar o\): tỷ lệ sự kiện tổng thể.
- \(w_m=|B_m|/N\).

Phân rã theo nhóm có dạng:

\[
\operatorname{BS}
=\underbrace{\sum_m w_m(p_m-o_m)^2}_{\text{Reliability}}
-\underbrace{\sum_m w_m(o_m-\bar o)^2}_{\text{Resolution}}
+\underbrace{\bar o(1-\bar o)}_{\text{Uncertainty}}.
\]

**Reliability** càng thấp càng tốt; **resolution** càng cao càng tốt vì các nhóm có tần suất sự kiện khác nhau rõ hơn tỷ lệ chung; uncertainty phản ánh độ biến thiên nền của nhãn và không do mô hình quyết định. Phân rã theo bin là dạng xấp xỉ phụ thuộc cách nhóm; cách chia bin ảnh hưởng kết quả.

Điểm quan trọng: một mô hình dự đoán xác suất giống tỷ lệ dương chung cho mọi mẫu có thể được hiệu chuẩn theo nghĩa tổng thể nhưng resolution thấp, tức không phân biệt được mẫu nào rủi ro hơn.

### 4.5. Log loss / negative log-likelihood

Với phân loại nhị phân:

\[
\boxed{
\operatorname{LogLoss}
=-\frac{1}{N}\sum_{i=1}^{N}
\left[
y_i\log\hat p_i
+(1-y_i)\log(1-\hat p_i)
\right]
}.
\]

Log loss phạt rất nặng dự đoán tự tin nhưng sai. Nếu \(y=1\) mà mô hình gán \(\hat p=0.001\), khoản phạt \(-\log(0.001)\) rất lớn. Đây cũng là proper scoring rule, hữu ích khi chất lượng xác suất quan trọng.

Trong tính toán số, cần clip xác suất vào khoảng an toàn, ví dụ \([\epsilon,1-\epsilon]\), trước khi lấy log; nhiều thư viện thực hiện việc này bên trong. Không nên clip quá rộng vì có thể làm thay đổi ý nghĩa đánh giá.

Với đa lớp:

\[
\operatorname{LogLoss}
=-\frac{1}{N}\sum_{i=1}^{N}
\log\hat p_{i,y_i}.
\]

Log loss đánh giá chất lượng phân phối xác suất tổng thể, không chỉ top-label confidence. Nó vừa nhạy với xác suất sai tự tin, vừa chịu tác động từ khả năng dự đoán/phân biệt lớp.

### 4.6. So sánh metric

| Metric | Đo điều gì? | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Reliability diagram | Sai lệch theo vùng confidence | Trực quan, tìm vùng quá/thiếu tự tin | Phụ thuộc bin, nhiễu khi ít mẫu |
| ECE | Sai lệch calibration trung bình theo bin | Dễ tóm tắt và so sánh | Phụ thuộc cách chia; có thể che giấu sai lệch cục bộ |
| MCE | Sai lệch lớn nhất giữa các bin | Cảnh báo vùng xấu nhất | Rất nhạy với bin nhỏ |
| Brier score | Sai số bình phương xác suất | Proper scoring rule, dễ diễn giải | Kết hợp calibration và resolution |
| Log loss | Negative log-likelihood | Proper scoring rule, phạt mạnh dự đoán sai tự tin | Nhạy với xác suất cực đoan, cần xử lý số học |
| ROC-AUC / AP | Khả năng xếp hạng | Đo discrimination | Không đo calibration trực tiếp |

Không nên chọn chỉ một metric rồi bỏ qua các khía cạnh khác. Một báo cáo calibration thường có reliability diagram, ECE (kèm số bin), Brier score và log loss; báo thêm ROC-AUC/AP hoặc accuracy để cho thấy khả năng phân biệt và phân loại.

## 5. Calibration cho phân loại đa lớp

### 5.1. Top-label calibration

Với mỗi mẫu, xác suất lớn nhất:

\[
\hat c_i=\max_k\hat p_{ik},\qquad
\hat y_i=\arg\max_k\hat p_{ik}.
\]

Top-label calibration nhóm các mẫu theo \(\hat c_i\) và so confidence trung bình với tỷ lệ dự đoán lớp cao nhất đúng. Đây là cách kiểm tra: “Khi mô hình nói nó tự tin 90%, dự đoán lớp cao nhất đúng khoảng 90% không?”

Top-label calibration **không bảo đảm** xác suất của từng lớp đều hiệu chuẩn. Ví dụ, mô hình có thể hiệu chuẩn tổng thể về độ đúng của lớp top-1 nhưng thường xuyên đánh giá thấp một lớp hiếm hoặc đánh giá cao một lớp khác.

### 5.2. Classwise calibration

Đối với mỗi lớp \(k\), xem \(\hat p_{ik}\) như xác suất của một bài toán nhị phân one-vs-rest và so với chỉ báo \(\mathbb{1}[y_i=k]\):

\[
\Pr(Y=k\mid\hat P_k=p)=p.
\]

Có thể vẽ một reliability diagram riêng cho mỗi lớp, tính ECE theo lớp rồi báo macro average hoặc weighted average. Cần ghi cách tổng hợp, vì lớp hiếm có ít mẫu và calibration estimate thường có độ bất định lớn.

### 5.3. Vector calibration và giới hạn của kiểm tra từng lớp

Classwise calibration kiểm tra từng tọa độ xác suất một cách riêng lẻ. Nó không tương đương vector calibration có điều kiện theo toàn bộ vector \(\hat{\boldsymbol P}\). Vì vậy, một mô hình có ECE từng lớp thấp vẫn có thể có cấu trúc xác suất liên lớp chưa phù hợp khi xét đồng thời.

Trong thực tế, top-label ECE và classwise ECE là những chẩn đoán hữu ích, dễ triển khai. Nếu quyết định nghiệp vụ phụ thuộc vào **toàn bộ phân phối lớp**, nên đánh giá thêm log loss/Brier đa lớp và kiểm tra theo nhóm hoặc vùng xác suất có ý nghĩa.

Khi hiệu chuẩn từng lớp độc lập bằng các ánh xạ one-vs-rest, tổng các xác suất sau biến đổi **không nhất thiết bằng 1**. Có thể cần một phương pháp đa lớp chung như temperature/vector/matrix scaling hoặc một bước chuẩn hóa có chủ đích; nhưng chuẩn hóa sau đó cũng có thể làm thay đổi calibration từng lớp. Phải đánh giá lại trên tập độc lập sau toàn bộ pipeline.

### 5.4. Calibration theo nhóm và theo điều kiện

Calibration tổng thể có thể che giấu sai lệch giữa các nhóm. Ví dụ, mô hình dự đoán rủi ro 0.8 có thể đúng khoảng 80% ở nhóm A nhưng chỉ 50% ở nhóm B. Nếu hai nhóm được trộn, sai lệch có thể bù trừ nhau và tạo ECE tổng thể nhỏ.

Hãy cân nhắc phân tích calibration theo các nhóm có ý nghĩa trong ứng dụng: nguồn thiết bị, miền thu âm, khoảng thời gian, loại văn bản, độ dài chuỗi, nhóm node/graph hoặc cohort dữ liệu. Chỉ tạo subgroup khi có đủ mẫu và cơ sở hợp lý; quá nhiều nhóm nhỏ làm estimate nhiễu và tăng rủi ro kết luận sai.

Calibration theo nhóm cũng khác với việc hiệu chuẩn riêng từng nhóm: báo cáo theo nhóm trước để phát hiện vấn đề, sau đó chỉ áp dụng calibrator riêng nếu có dữ liệu, căn cứ và quy trình kiểm soát phù hợp.

### 5.5. Phân loại đa nhãn

Trong multi-label classification, mỗi lớp là một bài toán nhị phân độc lập và đầu ra thường dùng sigmoid riêng cho từng lớp; vector xác suất **không cần** cộng bằng 1. Có thể kiểm tra calibration one-vs-rest cho từng nhãn bằng reliability diagram, Brier và ECE nhị phân. Khi tổng hợp, báo macro average hoặc weighted average và nêu rõ cách tính, vì nhãn hiếm có thể có rất ít mẫu dương để hiệu chuẩn.

## 6. Phương pháp hiệu chuẩn xác suất

### 6.1. Khi nào cần post-hoc calibration?

Một số mô hình được huấn luyện bằng cross-entropy có thể tạo xác suất khá tốt nhưng không bảo đảm calibration hoàn hảo. Hiệu chuẩn hậu nghiệm (*post-hoc calibration*) học một ánh xạ từ score/logit của mô hình đã huấn luyện sang xác suất mới:

\[
\hat{\boldsymbol p}_{\mathrm{cal}}
=g_{\phi}(\boldsymbol z),
\]

trong đó \(\boldsymbol z\) là logits/score và \(\phi\) là tham số calibrator. Quá trình fit calibrator **không cập nhật trọng số backbone** trong cách làm tiêu chuẩn; nó chỉ học ánh xạ xác suất trên tập calibration độc lập.

Các phương pháp thường gặp:

- **Temperature scaling:** chia logits cho một nhiệt độ dương \(T\), thường dùng cho đa lớp.
- **Platt scaling:** fit một hàm sigmoid với hệ số và bias từ score, thường dùng cho nhị phân.
- **Isotonic regression:** học ánh xạ đơn điệu phi tham số, linh hoạt nhưng cần nhiều dữ liệu.
- **Vector/matrix scaling hoặc Dirichlet calibration:** các dạng đa lớp linh hoạt hơn, có nhiều tham số hơn và cần tập calibration đủ lớn.

Không có calibrator nào luôn tốt nhất. Bắt đầu từ temperature scaling hoặc Platt scaling thường hợp lý khi dữ liệu calibration vừa phải; isotonic có thể phù hợp khi có nhiều mẫu và quan hệ score–frequency không gần sigmoid.

### 6.2. Temperature scaling

Với logits đa lớp \(\boldsymbol z_i\), temperature scaling tạo:

\[
\boxed{
\hat p_{ik}(T)
=\frac{\exp(z_{ik}/T)}
{\sum_{j=1}^{C}\exp(z_{ij}/T)}
},\qquad T>0.
\]

Chỉ có một tham số \(T\), thường được học bằng cách tối thiểu hóa negative log-likelihood trên tập calibration:

\[
T^*=\arg\min_{T>0}
-\sum_{i=1}^{N_{\mathrm{cal}}}
\log\hat p_{i,y_i}(T).
\]

Diễn giải:

- \(T>1\): logits bị thu nhỏ, phân phối mềm hơn, confidence thường giảm.
- \(0<T<1\): logits được khuếch đại, phân phối sắc hơn, confidence thường tăng.
- \(T=1\): giữ nguyên xác suất softmax.

Vì \(T\) dương, chia mọi logit trong cùng một mẫu cho \(T\) không đổi thứ tự logits và không đổi lớp \(\arg\max\). Do đó temperature scaling chuẩn không đổi top-1 prediction/accuracy trên cùng các mẫu, nhưng thay đổi mức confidence và xác suất.

Với phân loại nhị phân dùng một logit \(z\), cũng có thể dùng \(\sigma(z/T)\). Đây là một ánh xạ đơn điệu theo \(z\) khi \(T>0\), nên thứ tự score giữa các mẫu không đổi. Nếu dùng hai logits cho hai lớp, công thức softmax vẫn áp dụng.

### 6.3. Platt scaling

Với score nhị phân \(s\), Platt scaling fit:

\[
\boxed{
\hat p_{\mathrm{cal}}
=\sigma(as+b)
}
\]

trong đó \(a,b\) được học bằng logistic regression trên tập calibration. Nếu score là logit của mô hình, ánh xạ học thêm slope và intercept để sửa cả độ sắc lẫn độ lệch của xác suất.

Platt scaling là mô hình tham số nhỏ, thường ổn định hơn isotonic khi dữ liệu calibration hạn chế. Tuy nhiên, nếu quan hệ giữa score và xác suất thực tế rất phi tuyến, dạng sigmoid có thể chưa đủ linh hoạt.

### 6.4. Isotonic regression

Isotonic regression học một hàm không giảm \(g(s)\) để ánh xạ score sang xác suất, tối thiểu hóa sai số bình phương trên tập calibration với ràng buộc đơn điệu:

\[
\min_{g\ \mathrm{nondecreasing}}
\sum_i\left(y_i-g(s_i)\right)^2.
\]

Phương pháp này linh hoạt hơn sigmoid, không giả định đường cong có dạng logistic. Nhưng nó có thể overfit khi tập calibration nhỏ, tạo nhiều đoạn bậc thang và xác suất bị gom thành các giá trị bằng nhau. Ngoài miền score đã quan sát, cần quy định cách ngoại suy/clip; không được mặc định calibrator sẽ tổng quát hóa tốt.

### 6.5. So sánh các phương pháp

| Phương pháp | Tham số/độ linh hoạt | Thường phù hợp | Giới hạn |
| --- | --- | --- | --- |
| Temperature scaling | Một nhiệt độ dương | Đa lớp, dữ liệu calibration vừa phải | Chỉ điều chỉnh độ sắc chung; không sửa bias riêng từng lớp |
| Platt scaling | Slope và intercept | Nhị phân, score có quan hệ gần sigmoid | Giả định dạng sigmoid |
| Isotonic regression | Hàm đơn điệu phi tham số | Nhiều dữ liệu calibration, quan hệ phi tuyến | Dễ overfit khi ít mẫu, bậc thang |
| Vector/matrix scaling | Nhiều tham số cho lớp | Đa lớp khi có dữ liệu calibration đủ | Nhiều tham số, rủi ro overfit |
| Dirichlet calibration | Ánh xạ dựa trên log-probability đa lớp | Đa lớp, cần hiệu chuẩn linh hoạt hơn | Phức tạp hơn, cần kiểm chứng/regularization |

### 6.6. Hiệu chuẩn không thay thế huấn luyện tốt

Calibrator có thể điều chỉnh độ tin cậy nhưng không tự sửa lỗi dữ liệu, nhãn sai, mô hình thiếu khả năng phân biệt hoặc phân phối test khác hẳn calibration. Nếu backbone dự đoán score gần như ngẫu nhiên, một ánh xạ xác suất không thể tạo ra thông tin phân biệt mà mô hình không có.

Nên báo cáo **trước và sau calibration** trên cùng test set: log loss, Brier score, reliability diagram, ECE (kèm số bin), accuracy và discrimination metric. Temperature scaling thường giữ accuracy, còn Platt/isotonic có thể làm thay đổi thứ tự score hoặc nhãn tùy ánh xạ và quy tắc threshold.

## 7. Tách dữ liệu đúng để fit calibrator

### 7.1. Bốn vai trò dữ liệu

Một quy trình rõ ràng có thể dùng bốn phần:

| Tập | Vai trò | Được dùng để làm gì? |
| --- | --- | --- |
| Train | Học trọng số mô hình | Fit backbone, preprocessing và các tham số học được |
| Validation | Chọn kiến trúc/siêu tham số/epoch | Early stopping, HPO, chọn checkpoint |
| Calibration | Fit calibrator | Học \(T\), \(a,b\), isotonic mapping sau khi backbone đã cố định |
| Test | Đánh giá cuối | Đánh giá backbone + calibrator đã chốt, không dùng để fit/chọn |

Nếu chỉ có ba tập, có thể dành một phần validation riêng cho calibration **sau khi** đã chốt backbone, hoặc dùng out-of-fold predictions để fit calibrator. Không nên vừa dùng cùng một validation set để thử hàng trăm cấu hình backbone, chọn best epoch, chọn phương pháp calibration và điều chỉnh calibrator liên tục rồi coi metric trên đó là ước lượng khách quan.

### 7.2. Quy trình chuẩn

~~~mermaid
flowchart TD
    A["Chia dữ liệu theo mẫu / group / thời gian"] --> B["Train: học backbone"]
    B --> C["Validation: chọn kiến trúc và checkpoint"]
    C --> D["Đóng băng backbone đã chọn"]
    D --> E["Calibration: fit mapping xác suất"]
    E --> F["Chốt calibrator và threshold"]
    F --> G["Test độc lập: đo model + calibrator"]
    G --> H["Lưu backbone, calibrator và preprocessing"]
~~~

Thứ tự quan trọng: **backbone phải được cố định trước khi fit calibrator**. Nếu tiếp tục thay trọng số backbone sau khi fit calibrator, phân phối logits có thể thay đổi và calibrator cũ không còn khớp.

### 7.3. Out-of-fold calibration

Khi dữ liệu hạn chế, có thể tạo out-of-fold (OOF) predictions:

1. Chia tập phát triển thành \(K\) folds.
2. Với mỗi fold, huấn luyện backbone trên \(K-1\) folds và dự đoán score cho fold bị giữ lại.
3. Ghép các score OOF để fit calibrator.
4. Huấn luyện backbone triển khai trên toàn bộ tập phát triển.
5. Áp calibrator đã fit lên score của backbone cuối và đánh giá trên test độc lập.

Cách này tận dụng nhiều mẫu để học calibrator, nhưng có một điểm cần chú ý: backbone cuối được huấn luyện trên nhiều dữ liệu hơn mỗi backbone tạo OOF score, nên phân phối logits có thể khác. Cần xác nhận trên một tập calibration/test riêng hoặc dùng một quy trình ensemble/OOF nhất quán; không mặc định OOF calibrator luôn chuyển hoàn hảo sang model refit.

### 7.4. Chia dữ liệu theo nhóm và thời gian

Với dữ liệu có nhiều mẫu từ cùng một thực thể, chia train/calibration/test theo **group** nếu mục tiêu là tổng quát hóa sang nhóm chưa gặp. Ví dụ, các đoạn âm thanh của cùng người nói, nhiều ảnh của cùng vật thể hoặc nhiều cửa sổ từ một chuỗi nguồn không nên bị rải ngẫu nhiên giữa các phần nếu điều đó tạo leakage.

Với dự báo chuỗi thời gian, calibration set phải nằm sau giai đoạn train/validation theo thời gian và không chứa thông tin tương lai. Nếu phân phối biến đổi theo thời gian, calibrator cũ có thể cần được đánh giá lại định kỳ trên dữ liệu mới, với một quy trình kiểm soát phiên bản và không dùng test cuối đã công bố để cập nhật.

### 7.5. Kích thước calibration set

Calibrator ít tham số như temperature scaling có thể hoạt động với tập vừa phải, nhưng vẫn cần đủ mẫu để ước lượng NLL ổn định. Isotonic hoặc calibrator nhiều tham số cần nhiều dữ liệu hơn. Với lớp hiếm, số **positive examples** trong calibration set mới là một yếu tố quan trọng, không chỉ tổng số mẫu.

Hãy báo số mẫu calibration, số mẫu mỗi lớp và phân phối score. Nếu có ít sự kiện dương, confidence interval của tần suất thực tế sẽ rộng; đừng diễn giải vài bin với một hoặc hai mẫu như bằng chứng calibration chắc chắn.

## 8. Thực hành Python: đánh giá calibration nhị phân

Ví dụ dưới đây dùng NumPy, pandas, scikit-learn và matplotlib. Ta giả định backbone đã được huấn luyện và đã **đóng băng**; logits được lấy riêng từ calibration set và test set. Mã minh họa cách tính reliability bins, ECE, Brier score, log loss và so sánh trước/sau Platt hoặc isotonic calibration.

### 8.1. Hàm tính reliability bins và ECE

~~~python
import numpy as np
import pandas as pd


def reliability_bins(y_true, probabilities, n_bins=10):
    y_true = np.asarray(y_true, dtype=int).reshape(-1)
    probabilities = np.asarray(
        probabilities, dtype=float
    ).reshape(-1)

    if len(y_true) != len(probabilities):
        raise ValueError("Nhãn và xác suất phải cùng số mẫu.")
    if len(y_true) == 0:
        raise ValueError("Tập đánh giá rỗng.")
    if not np.isin(y_true, [0, 1]).all():
        raise ValueError("y_true phải gồm 0/1.")
    if not np.isfinite(probabilities).all():
        raise ValueError("Xác suất chứa NaN hoặc Inf.")
    if ((probabilities < 0) | (probabilities > 1)).any():
        raise ValueError("Xác suất phải nằm trong [0, 1].")
    if n_bins < 1:
        raise ValueError("n_bins phải >= 1.")

    # Equal-width bins; p=1 được đưa vào bin cuối.
    bin_ids = np.minimum(
        (probabilities * n_bins).astype(int),
        n_bins - 1,
    )
    rows = []
    for bin_index in range(n_bins):
        mask = bin_ids == bin_index
        count = int(mask.sum())
        if count == 0:
            continue
        rows.append({
            "bin": bin_index,
            "count": count,
            "mean_confidence": float(probabilities[mask].mean()),
            "event_rate": float(y_true[mask].mean()),
            "gap": float(
                abs(probabilities[mask].mean() - y_true[mask].mean())
            ),
        })
    return pd.DataFrame(rows)


def expected_calibration_error(y_true, probabilities, n_bins=10):
    table = reliability_bins(y_true, probabilities, n_bins)
    weights = table["count"].to_numpy() / len(y_true)
    gaps = table["gap"].to_numpy()
    return float(np.sum(weights * gaps))


def maximum_calibration_error(y_true, probabilities, n_bins=10):
    table = reliability_bins(y_true, probabilities, n_bins)
    return float(table["gap"].max())
~~~

Các hàm này dùng equal-width bins và bỏ qua bin rỗng. ECE/MCE vì thế gắn với lựa chọn `n_bins` và cách chia; khi báo cáo cần giữ cấu hình bin nhất quán giữa các mô hình. Nếu dùng equal-frequency bins, cần thay cách tạo `bin_ids` và lưu ranh giới quantile.

### 8.2. Brier score, log loss và metric phân biệt

~~~python
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)


def evaluate_binary_probabilities(y_true, probabilities,
                                   threshold=0.5, n_bins=10):
    y_true = np.asarray(y_true, dtype=int)
    probabilities = np.asarray(probabilities, dtype=float)
    safe_probabilities = np.clip(
        probabilities, 1e-7, 1.0 - 1e-7
    )
    predictions = (probabilities >= threshold).astype(int)

    result = {
        "accuracy": accuracy_score(y_true, predictions),
        "brier": brier_score_loss(y_true, probabilities),
        "log_loss": log_loss(
            y_true, safe_probabilities, labels=[0, 1]
        ),
        "ece": expected_calibration_error(
            y_true, probabilities, n_bins=n_bins
        ),
        "mce": maximum_calibration_error(
            y_true, probabilities, n_bins=n_bins
        ),
    }
    # AUC không xác định nếu tập chỉ có một lớp.
    if np.unique(y_true).size == 2:
        result["roc_auc"] = roc_auc_score(
            y_true, probabilities
        )
        result["average_precision"] = average_precision_score(
            y_true, probabilities
        )
    else:
        result["roc_auc"] = np.nan
        result["average_precision"] = np.nan
    return result
~~~

Accuracy phụ thuộc threshold; Brier, log loss và ECE dùng xác suất; ROC-AUC và average precision đánh giá ranking. Không diễn giải metric nào ngoài định nghĩa của nó. Nếu lớp dương hiếm, cần báo prevalence và có thể ưu tiên average precision cùng các metric nghiệp vụ.

### 8.3. Vẽ reliability diagram và histogram confidence

~~~python
import matplotlib.pyplot as plt


def plot_reliability(y_true, probabilities, n_bins=10):
    table = reliability_bins(y_true, probabilities, n_bins)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].plot([0, 1], [0, 1], "--", label="Perfect calibration")
    axes[0].plot(
        table["mean_confidence"],
        table["event_rate"],
        "o-",
        label="Model",
    )
    axes[0].set(
        xlim=(0, 1), ylim=(0, 1),
        xlabel="Mean predicted probability",
        ylabel="Observed event rate",
        title="Reliability diagram",
    )
    axes[0].legend()

    axes[1].bar(
        table["mean_confidence"],
        table["count"],
        width=0.08,
        align="center",
    )
    axes[1].set(
        xlim=(0, 1),
        xlabel="Mean predicted probability",
        ylabel="Number of samples",
        title="Bin counts",
    )
    fig.tight_layout()
    return fig, axes
~~~

Histogram trong ví dụ đặt cột tại mean confidence của bin để dễ đọc; khi cần biểu diễn phân phối confidence chi tiết hơn, có thể dùng histogram trực tiếp trên toàn bộ xác suất. Không nên dùng hình này mà thiếu số lượng mẫu từng bin.

### 8.4. Dữ liệu giả lập để thử pipeline

Ví dụ này tạo một score có tín hiệu, sau đó nhân score với hệ số 1.8 để thay đổi độ sắc trước khi hiệu chuẩn. Nó chỉ minh họa tính toán và fit calibrator, **không phải kết quả từ một mô hình deep learning thật**.

~~~python
from sklearn.model_selection import train_test_split
from scipy.special import expit

rng = np.random.default_rng(42)
X = rng.normal(size=(6000, 16))
latent_score = (
    1.3 * X[:, 0]
    - 0.8 * X[:, 1]
    + 0.5 * X[:, 2] * X[:, 3]
)
true_probability = expit(latent_score)
y = rng.binomial(1, true_probability)

# Score giả lập có tín hiệu nhưng bị nhiễu; nhân 1.8 làm thay đổi độ sắc.
raw_score = latent_score + rng.normal(0, 0.6, size=len(y))

indices = np.arange(len(y))
train_ids, remaining_ids = train_test_split(
    indices,
    test_size=0.40,
    stratify=y,
    random_state=10,
)
cal_ids, test_ids = train_test_split(
    remaining_ids,
    test_size=0.50,
    stratify=y[remaining_ids],
    random_state=11,
)

# Dữ liệu này chỉ mô phỏng score; trong dự án thật, thay bằng logits
# từ backbone đã fit trên train và đã được cố định.
cal_logits = 1.8 * raw_score[cal_ids]
test_logits = 1.8 * raw_score[test_ids]
test_prob_before = expit(test_logits)

print("Calibration samples:", len(cal_ids))
print("Test samples:", len(test_ids))
print("Before calibration:",
      evaluate_binary_probabilities(
          y[test_ids], test_prob_before
      ))
~~~

Ở đây train indices được tách ra để thể hiện quy trình; score giả lập không được huấn luyện bằng train. Với mô hình thật, backbone phải được fit trên train, được chọn bằng validation, rồi sinh logits trên calibration/test. Không dùng test labels để điều chỉnh hệ số \(1.8\), calibrator hoặc threshold.

### 8.5. Fit Platt scaling và isotonic regression

~~~python
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

# Platt scaling: logistic regression trên raw logits calibration.
platt = LogisticRegression(C=1e6, solver="lbfgs")
platt.fit(
    cal_logits.reshape(-1, 1),
    y[cal_ids],
)
test_prob_platt = platt.predict_proba(
    test_logits.reshape(-1, 1)
)[:, 1]

# Isotonic: học ánh xạ score đơn điệu trên calibration set.
isotonic = IsotonicRegression(
    y_min=0.0,
    y_max=1.0,
    out_of_bounds="clip",
)
isotonic.fit(cal_logits, y[cal_ids])
test_prob_isotonic = isotonic.predict(test_logits)

comparison = pd.DataFrame([
    {
        "method": "before",
        **evaluate_binary_probabilities(
            y[test_ids], test_prob_before
        ),
    },
    {
        "method": "Platt",
        **evaluate_binary_probabilities(
            y[test_ids], test_prob_platt
        ),
    },
    {
        "method": "Isotonic",
        **evaluate_binary_probabilities(
            y[test_ids], test_prob_isotonic
        ),
    },
])
print(comparison.round(4).to_string(index=False))
~~~

Platt và isotonic được fit **chỉ trên calibration logits/labels**. Test logits chỉ đi qua phép transform, test labels chỉ dùng để tính metric cuối. Trong ví dụ, logistic regression có regularization rất yếu qua `C=1e6`; với dữ liệu calibration nhỏ, có thể cần regularization mạnh hơn. Isotonic có thể overfit khi ít positive/negative examples, nên cần so trên validation protocol phù hợp hoặc dùng nhiều folds/seed.

Bảng test ở đây là báo cáo mô tả cho các phương pháp đã định trước; **không chọn hàng có test ECE/log loss tốt nhất để quyết định calibrator**. Nếu cần chọn giữa Platt và isotonic, hãy dùng một phần calibration-selection riêng hoặc cross-validation bên trong calibration data, rồi chỉ đánh giá phương pháp đã chốt trên test.

Sau khi chọn calibrator bằng validation/calibration protocol, vẽ reliability diagram trên test độc lập:

~~~python
plot_reliability(y[test_ids], test_prob_before)
plot_reliability(y[test_ids], test_prob_platt)
plot_reliability(y[test_ids], test_prob_isotonic)
plt.show()
~~~

Không chọn calibrator bằng cách nhìn liên tục vào test diagram rồi tiếp tục thay đổi. Nếu làm vậy, test đã tham gia vào lựa chọn và không còn là đánh giá độc lập.

## 9. Thực hành PyTorch: temperature scaling cho đa lớp

### 9.1. Thu logits ở chế độ đánh giá

Temperature scaling cần logits, không cần xác suất softmax đã làm tròn. Thu logits từ backbone đã chọn, cố định model và tắt gradient:

~~~python
import torch


def collect_logits(model, loader, device):
    model.eval()
    all_logits = []
    all_labels = []
    with torch.inference_mode():
        for inputs, labels in loader:
            inputs = inputs.to(device)
            logits = model(inputs)
            all_logits.append(logits.detach().cpu())
            all_labels.append(labels.detach().cpu())
    if not all_logits:
        raise ValueError("DataLoader rỗng.")
    # Clone ngoài inference_mode để tensor có thể được dùng trong
    # autograd khi fit temperature parameter ở bước tiếp theo.
    return torch.cat(all_logits).clone(), torch.cat(all_labels).clone()


# Backbone đã được chọn xong; dùng các loader riêng:
# cal_logits, cal_labels = collect_logits(model, cal_loader, device)
# test_logits, test_labels = collect_logits(model, test_loader, device)
~~~

Hàm này giả định model trả logits shape `[B, C]` và label shape `[B]`. Nếu mô hình trả dictionary, tuple hoặc logits cho từng token/frame, cần lấy đúng output và mask đúng vị trí trước khi ghép.

### 9.2. Fit một nhiệt độ dương

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


class TemperatureScaler(nn.Module):
    def __init__(self):
        super().__init__()
        # T = exp(log_temperature) luôn dương.
        self.log_temperature = nn.Parameter(torch.zeros(()))

    def temperature(self):
        return self.log_temperature.exp().clamp(1e-3, 1e3)

    def forward(self, logits):
        return logits / self.temperature()


def fit_temperature(cal_logits, cal_labels):
    logits = cal_logits.detach().clone()
    labels = cal_labels.detach().long().to(logits.device)
    scaler = TemperatureScaler().to(logits.device)

    optimizer = torch.optim.LBFGS(
        [scaler.log_temperature],
        lr=0.1,
        max_iter=100,
    )

    def closure():
        optimizer.zero_grad()
        loss = F.cross_entropy(
            scaler(logits), labels
        )
        loss.backward()
        return loss

    optimizer.step(closure)
    return scaler.eval()


# scaler = fit_temperature(cal_logits, cal_labels)
# calibrated_test_logits = scaler(test_logits)
# calibrated_test_probs = calibrated_test_logits.softmax(dim=1)
~~~

Chỉ `log_temperature` được tối ưu; backbone không nhận gradient và không được cập nhật. Nhiệt độ fit bằng calibration NLL, không bằng accuracy. Nếu logits hoặc labels rỗng, sai shape, chứa NaN/Inf hoặc calibration set không đại diện, cần kiểm tra trước khi fit.

### 9.3. Đánh giá đa lớp trước và sau

~~~python
import numpy as np
from sklearn.metrics import log_loss


def multiclass_brier(y_true, probabilities):
    y_true = np.asarray(y_true, dtype=int)
    probabilities = np.asarray(probabilities, dtype=float)
    n_samples, n_classes = probabilities.shape
    one_hot = np.eye(n_classes)[y_true]
    return float(np.mean(np.sum(
        (probabilities - one_hot) ** 2, axis=1
    )))


def top_label_ece(y_true, probabilities, n_bins=15):
    y_true = np.asarray(y_true, dtype=int)
    probabilities = np.asarray(probabilities, dtype=float)
    predicted = probabilities.argmax(axis=1)
    confidence = probabilities.max(axis=1)
    correct = (predicted == y_true).astype(int)
    return expected_calibration_error(
        correct, confidence, n_bins=n_bins
    )


def classwise_ece(y_true, probabilities, n_bins=15):
    y_true = np.asarray(y_true, dtype=int)
    probabilities = np.asarray(probabilities, dtype=float)
    n_classes = probabilities.shape[1]
    per_class = []
    for class_id in range(n_classes):
        binary_target = (y_true == class_id).astype(int)
        per_class.append(
            expected_calibration_error(
                binary_target,
                probabilities[:, class_id],
                n_bins=n_bins,
            )
        )
    return np.asarray(per_class)


def evaluate_multiclass(y_true, probabilities, n_bins=15):
    y_true = np.asarray(y_true, dtype=int)
    probabilities = np.asarray(probabilities, dtype=float)
    safe_probabilities = np.clip(
        probabilities, 1e-7, 1.0
    )
    safe_probabilities = (
        safe_probabilities / safe_probabilities.sum(axis=1, keepdims=True)
    )
    prediction = probabilities.argmax(axis=1)
    per_class_ece = classwise_ece(
        y_true, probabilities, n_bins=n_bins
    )
    return {
        "accuracy": float(np.mean(prediction == y_true)),
        "log_loss": float(log_loss(
            y_true, safe_probabilities,
            labels=np.arange(probabilities.shape[1]),
        )),
        "brier": multiclass_brier(y_true, probabilities),
        "top_label_ece": top_label_ece(
            y_true, probabilities, n_bins
        ),
        "classwise_ece_macro": float(per_class_ece.mean()),
        "classwise_ece_by_class": per_class_ece,
    }
~~~

`classwise_ece_macro` là trung bình không trọng số ECE từng lớp; nếu dùng trọng số prevalence, kết quả sẽ khác. Báo rõ quy tắc tổng hợp. `top_label_ece` chỉ đánh giá confidence của lớp dự đoán cao nhất; nó không thay thế classwise calibration.

### 9.4. Kiểm tra accuracy và xác suất

Sau khi fit nhiệt độ:

~~~python
# Ví dụ khi các tensor đã được thu bằng collect_logits.
# test_probs_before = test_logits.softmax(dim=1).numpy()
# test_probs_after = (
#     scaler(test_logits).softmax(dim=1).detach().cpu().numpy()
# )
# labels_np = test_labels.numpy()
#
# before = evaluate_multiclass(labels_np, test_probs_before)
# after = evaluate_multiclass(labels_np, test_probs_after)
# print("Before:", before)
# print("After:", after)
#
# assert np.array_equal(
#     test_probs_before.argmax(axis=1),
#     test_probs_after.argmax(axis=1),
# )
~~~

Với temperature scaling chuẩn, phép assert top-1 prediction giữ nguyên vì \(T>0\). Nếu accuracy thay đổi, kiểm tra có đang dùng đúng logits, cùng mẫu, cùng lớp và cùng calibrator hay không; có thể đã áp dụng một biến đổi khác ngoài temperature scaling.

## 10. Chất lượng calibration: độ bất định, mất cân bằng và dataset shift

### 10.1. Khoảng tin cậy cho tần suất trong bin

Tần suất thực tế của bin là ước lượng từ mẫu hữu hạn. Nếu bin có \(n_m\) mẫu và \(k_m\) sự kiện dương, ước lượng:

\[
\hat q_m=\frac{k_m}{n_m}.
\]

Khi \(n_m\) nhỏ, \(\hat q_m\) có phương sai lớn. Một bin có tỷ lệ 100% sự kiện dương nhưng chỉ chứa 4 mẫu không đủ để kết luận mô hình rất thiếu tự tin hay quá tự tin. Có thể hiển thị khoảng tin cậy nhị thức (ví dụ Wilson interval) hoặc bootstrap theo đơn vị lấy mẫu phù hợp.

Nếu dữ liệu có cấu trúc nhóm, bootstrap từng mẫu độc lập có thể đánh giá thấp độ bất định vì các mẫu trong cùng group tương quan. Hãy bootstrap theo group hoặc chuỗi nguồn nếu đó là đơn vị độc lập của thí nghiệm. Với chuỗi thời gian, bootstrap block có thể phù hợp hơn bootstrap từng thời điểm.

### 10.2. Mất cân bằng lớp

Khi prevalence lớp dương thấp, reliability bins gần vùng xác suất cao có thể có rất ít sự kiện dương. ECE tổng thể có trọng số theo số mẫu nên có thể bị chi phối bởi lớp phổ biến hoặc vùng confidence nhiều mẫu. Calibration theo lớp, PR-AUC và Brier/log loss cần được xem cùng prevalence.

Nếu tập calibration được lấy mẫu có tỷ lệ lớp khác tỷ lệ triển khai (ví dụ oversampling lớp dương), calibrator có thể học xác suất theo **prior của tập calibration**, không theo prior thực tế. Nếu việc lấy mẫu thay đổi prevalence có kiểm soát, cần điều chỉnh theo prior hoặc dùng dữ liệu calibration đại diện với trọng số thích hợp. Không được dùng xác suất đã oversample như thể đó là xác suất triển khai mà không kiểm tra.

### 10.3. Dataset shift

Calibration không bất biến dưới mọi thay đổi phân phối:

- **Covariate shift:** phân phối đầu vào thay đổi; \(P(X)\) khác nhưng quan hệ \(P(Y\mid X)\) có thể giữ nguyên.
- **Label/prior shift:** tỷ lệ lớp \(P(Y)\) thay đổi.
- **Concept drift:** quan hệ \(P(Y\mid X)\) thay đổi theo thời gian hoặc miền.
- **Domain shift:** nguồn thiết bị, ngôn ngữ, bệnh viện, người nói hoặc môi trường khác với dữ liệu huấn luyện.

Một calibrator fit trên phân phối cũ có thể mất hiệu lực khi prevalence hoặc quan hệ nhãn thay đổi. Cần theo dõi phân phối score, prevalence, metric calibration trên dữ liệu gán nhãn mới và hiệu năng theo subgroup. Nếu cập nhật calibrator, phải có quy trình dữ liệu mới độc lập, version hóa và kiểm soát không dùng thông tin tương lai trong đánh giá.

### 10.4. Calibration và quyết định theo ngưỡng

Khi xác suất được dùng để hành động, threshold nên gắn với chi phí sai lầm. Với chi phí false positive \(C_{\mathrm{FP}}\) và false negative \(C_{\mathrm{FN}}\), trong mô hình nhị phân đơn giản, chọn hành động dương khi:

\[
C_{\mathrm{FP}}(1-p)<C_{\mathrm{FN}}p
\quad\Longleftrightarrow\quad
p>\frac{C_{\mathrm{FP}}}
{C_{\mathrm{FP}}+C_{\mathrm{FN}}}.
\]

Đây là ngưỡng tối ưu dưới giả định chỉ có hai hành động, chi phí cố định và xác suất \(p\) phản ánh đúng rủi ro. Trong thực tế, chi phí có thể phụ thuộc mẫu, năng lực xử lý, ràng buộc công suất và tác động theo thời gian; khi đó cần tối ưu chính sách quyết định theo bối cảnh.

Calibration tốt giúp diễn giải \(p\) có ý nghĩa hơn, nhưng không tự quyết định threshold. Threshold cần được chọn theo mục tiêu/chi phí trên dữ liệu phát triển phù hợp, sau đó đánh giá trên test độc lập.

### 10.5. Selective prediction và abstention

Một hệ thống có thể từ chối dự đoán khi confidence thấp, chuyển mẫu khó cho chuyên gia hoặc yêu cầu thêm thông tin. Khi đó cần đánh giá:

- **Coverage:** tỷ lệ mẫu mà mô hình chấp nhận dự đoán.
- **Selective risk:** lỗi trên những mẫu được chấp nhận.
- Quan hệ risk–coverage khi thay đổi ngưỡng confidence.
- Calibration trong nhóm được chấp nhận và nhóm bị từ chối.

Confidence thấp không phải lúc nào cũng có nghĩa mô hình sai, và confidence cao không bảo đảm đúng. Calibration giúp diễn giải confidence theo tần suất, còn selective prediction cần được đánh giá bằng risk–coverage và chi phí thực tế.

## 11. Ứng dụng calibration trong các miền dữ liệu

### 11.1. Ảnh và video

Với phân loại ảnh, xác suất có thể được dùng để quyết định ảnh nào cần con người kiểm tra hoặc để ưu tiên phát hiện lớp hiếm. Cần kiểm tra calibration theo:

- Loại ảnh, thiết bị chụp, độ phân giải và điều kiện ánh sáng.
- Nhóm lớp phổ biến/hiếm và các trường hợp gần ranh giới.
- Nguồn dữ liệu hoặc cơ sở thu thập khác nhau.
- Video theo đoạn thời gian, vì nhiều frame của cùng video có tương quan.

Nếu nhiều crop hoặc frame của cùng một ảnh/video được xem như mẫu độc lập, confidence interval có thể quá hẹp. Chọn đơn vị đánh giá là ảnh, video hoặc đối tượng theo mục tiêu ứng dụng.

### 11.2. Âm thanh

Calibration của mô hình âm thanh có thể thay đổi theo sample rate, micro, môi trường nhiễu, người nói, ngôn ngữ và độ dài đoạn. Nếu triển khai trên thiết bị thu âm mới, reliability diagram tổng thể từ dữ liệu phòng thí nghiệm có thể không phản ánh đúng confidence thực tế.

Với bài toán phát hiện sự kiện âm thanh hiếm, cần báo prevalence và PR-AUC cùng calibration; ECE có trọng số theo số mẫu có thể bị chi phối bởi vùng xác suất thấp. Có thể phân tích thêm calibration theo loại thiết bị hoặc môi trường nếu số mẫu đủ.

### 11.3. Văn bản và ngôn ngữ

Với mô hình phân loại văn bản, xác suất có thể bị ảnh hưởng bởi ngôn ngữ, miền chủ đề, độ dài, nguồn dữ liệu và thay đổi từ vựng. Một mô hình hiệu chuẩn trên văn bản ngắn có thể quá tự tin trên tài liệu dài hoặc văn bản thuộc lĩnh vực mới.

Đối với mô hình sinh token, xác suất next-token là phân phối có điều kiện ở từng vị trí. Có thể đánh giá log loss/perplexity và calibration theo token, nhưng cần mask padding, xác định token mục tiêu và không coi các token trong cùng câu là các mẫu độc lập khi ước lượng độ bất định.

### 11.4. Chuỗi thời gian

Calibration trong dự báo xác suất chuỗi thời gian thường được kiểm tra theo horizon: xác suất sự kiện trong 1 ngày tới có thể khác calibration của xác suất trong 30 ngày tới. Nên báo reliability và score theo từng horizon hoặc khoảng thời gian phù hợp.

Nếu dự báo sự kiện vượt ngưỡng, nhãn cần được định nghĩa theo cửa sổ tương lai cụ thể. Calibration set phải nằm sau train/validation theo thời gian; không trộn cửa sổ chồng lấp giữa các tập. Khi concept drift xuất hiện, theo dõi calibration drift và định nghĩa lịch cập nhật calibrator có kiểm soát.

### 11.5. Đồ thị

Trong GNN, calibration có thể khác giữa node, edge và graph-level predictions. Một số node có bậc thấp/cao hoặc thuộc cộng đồng khác nhau có thể có confidence sai lệch khác nhau. Khi đánh giá inductive generalization, chia graph hoặc node theo giao thức rõ ràng để tránh rò rỉ cấu trúc/nhãn; khi đánh giá transductive, mô tả rõ phần cấu trúc được phép quan sát.

Nếu nhiều node thuộc cùng graph, bootstrap từng node như thể độc lập có thể đánh giá thấp độ bất định. Cân nhắc lấy mẫu lại theo graph hoặc thành phần độc lập của dữ liệu.

### 11.6. Calibration và mô hình ensemble

Ensemble có thể cải thiện chất lượng dự đoán và đôi khi calibration, nhưng không bảo đảm. Nếu trung bình xác suất của nhiều mô hình:

\[
\hat{\boldsymbol p}_{\mathrm{ens}}
=\frac{1}{K}\sum_{k=1}^{K}
\hat{\boldsymbol p}^{(k)},
\]

cần đánh giá calibration trên **xác suất ensemble cuối cùng**, không chỉ trên từng thành viên. Nếu áp calibrator trước rồi mới ensemble hoặc fit calibrator sau khi ensemble, hai quy trình có thể cho kết quả khác nhau; hãy chốt pipeline và hiệu chuẩn đúng đầu ra được triển khai.

## 12. Lỗi thường gặp và cách chẩn đoán

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng accuracy để kết luận xác suất đã tốt | Không đo độ tin cậy của xác suất | Báo reliability diagram, Brier, log loss và ECE/MCE. |
| Nhầm calibration với discrimination | Mô hình xếp hạng tốt bị coi là calibrated | Báo ROC-AUC/AP riêng với metric calibration. |
| Dùng quá nhiều bin trên tập nhỏ | ECE/MCE dao động mạnh, nhiều bin rất ít mẫu | Giảm số bin, dùng quantile bins và hiển thị counts/intervals. |
| Chỉ báo ECE mà không nêu số bin | Không thể so sánh hoặc tái lập | Ghi equal-width/equal-frequency, số bin và cách tổng hợp. |
| Lấy trung bình ECE theo batch | Sai vì bin và mẫu số khác nhau giữa batch | Ghép xác suất/nhãn toàn tập hoặc dùng metric streaming đúng. |
| Fit calibrator trên test | Test bị dùng để huấn luyện ánh xạ xác suất | Dùng calibration set riêng hoặc OOF predictions. |
| Fit calibrator rồi tiếp tục fine-tune backbone | Phân phối logits thay đổi, calibrator cũ lệch | Chốt backbone trước; nếu backbone đổi, fit lại calibrator. |
| Chỉ kiểm tra top-label ECE cho đa lớp | Bỏ qua sai lệch xác suất của lớp cụ thể | Báo thêm classwise ECE và log loss/Brier đa lớp. |
| Dùng isotonic với ít mẫu | Ánh xạ bậc thang overfit | Thử Platt/temperature hoặc thu thêm calibration data. |
| Coi temperature scaling sửa mọi sai lệch | Một nhiệt độ không sửa bias riêng từng lớp | Xem classwise reliability; cân nhắc calibrator linh hoạt hơn khi đủ dữ liệu. |
| Dùng calibration set có prevalence khác triển khai | Xác suất không còn phản ánh prior thực tế | Lấy mẫu đại diện hoặc điều chỉnh prior có căn cứ. |
| Bỏ qua subgroup calibration | Sai lệch tổng thể che giấu nhóm bị ảnh hưởng | Phân tích nhóm có ý nghĩa, kèm số mẫu và khoảng tin cậy. |
| Dùng test nhiều lần để chọn calibrator | Test trở thành validation | Chọn trên calibration/validation, test cuối giữ độc lập. |
| Coi confidence cao là chắc chắn đúng | Bỏ qua bất định, shift và lỗi hiếm | Đánh giá selective risk, shift và quy trình giám sát. |
| Không lưu calibrator cùng model | Triển khai chỉ có backbone, xác suất khác báo cáo | Version hóa và đóng gói backbone + calibrator + preprocessing. |

### 12.1. Kiểm tra theo thứ tự

Khi ECE hoặc log loss bất thường, hãy kiểm tra:

1. **Đầu ra:** logits hay probabilities? Đã dùng sigmoid/softmax đúng một lần chưa? Thứ tự lớp có khớp label mapping?
2. **Nhãn:** dtype, ID lớp, thứ tự mẫu, mask và positive class có chính xác?
3. **Split:** calibration/test có độc lập theo group/thời gian? Có duplicate hoặc leakage?
4. **Prevalence:** tỷ lệ lớp trong calibration có đại diện môi trường triển khai?
5. **Metric:** binning, số bin, mẫu số, clipping và quy tắc tổng hợp có đúng?
6. **Calibrator:** được fit trên đúng logits của backbone đã chốt? Có overfit hoặc ngoại suy ngoài miền score?
7. **Shift:** nguồn dữ liệu, thiết bị, thời gian, ngôn ngữ hoặc nhóm đối tượng có đổi?
8. **Triển khai:** có áp dụng calibrator đúng thứ tự, đúng nhiệt độ/hệ số và đúng phiên bản không?

## 13. Bài tập thực hành và tự đối chiếu

Hãy giải từng bài độc lập trước khi mở đáp án. Mỗi bài cung cấp đủ dữ kiện để tính hoặc thiết kế.

### Bài 1 — Phân biệt calibration và accuracy

Hai mô hình A và B đều dự đoán đúng 90/100 mẫu. Với 90 mẫu đúng, A gán xác suất lớp được dự đoán trung bình 0.75; B gán 0.98. Với 10 mẫu sai, A gán xác suất lớp được dự đoán trung bình 0.30 cho lớp dự đoán (lớp sai), còn B gán 0.95. Có thể kết luận mô hình nào có accuracy cao hơn không? Dữ kiện cho thấy điều gì về nguy cơ overconfidence của B?

### Bài 2 — Tính ECE

Một reliability diagram có 3 bin:

| Bin | Số mẫu | Confidence trung bình | Tần suất sự kiện |
| --- | ---: | ---: | ---: |
| 1 | 50 | 0.20 | 0.10 |
| 2 | 30 | 0.60 | 0.50 |
| 3 | 20 | 0.90 | 0.80 |

Tính ECE và MCE theo định nghĩa trong bài. Bin nào đóng góp nhiều nhất vào ECE?

### Bài 3 — Brier score và log loss

Một mẫu có nhãn \(y=1\). Mô hình A dự đoán \(p_A=0.8\), mô hình B dự đoán \(p_B=0.2\). Tính Brier score và log loss cho từng mô hình (log tự nhiên). Mô hình nào tốt hơn trên mẫu này và vì sao log loss phạt B mạnh?

### Bài 4 — Temperature scaling

Một mô hình đa lớp có logits \([4,2,0]\). Với temperature \(T=2\), logits sau scaling là gì? Lớp dự đoán có đổi không? Nêu tác động định tính của \(T>1\) lên confidence.

### Bài 5 — Chọn calibrator

Bạn có 2.000 mẫu calibration và một mô hình phân loại nhị phân. Quan hệ score–frequency có dạng gần sigmoid. Nhóm đề xuất isotonic vì “linh hoạt nhất”. Nêu lựa chọn khởi đầu hợp lý và ít nhất hai lý do cần cân nhắc trước khi dùng isotonic. Nếu có 200.000 mẫu calibration, lựa chọn có thể thay đổi ra sao?

### Bài 6 — Thiết kế split đúng

Một mô hình phân loại âm thanh có 500 người nói, mỗi người có 40 đoạn ghi âm. Mục tiêu triển khai là dự đoán cho người nói mới. Hãy thiết kế train/validation/calibration/test split và giải thích vì sao chia ngẫu nhiên từng đoạn có thể tạo calibration quá lạc quan.

### Bài 7 — Top-label và classwise calibration

Một mô hình 3 lớp có top-label ECE thấp, nhưng reliability diagram one-vs-rest cho lớp C nằm dưới đường chéo ở hầu hết các bin. Điều này nói lên điều gì? Vì sao top-label ECE thấp không bảo đảm xác suất lớp C tốt?

### Bài 8 — Calibration dưới label shift

Mô hình được hiệu chuẩn khi prevalence lớp dương là 30%. Khi triển khai, prevalence giảm còn 5%, trong khi giả định phân phối score có điều kiện theo lớp gần như không đổi. Vì sao xác suất dự đoán có thể mất calibration? Nêu một hướng điều chỉnh hoặc giám sát phù hợp.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Hai mô hình có cùng accuracy \(90/100=90\%\). B gán xác suất lớp dự đoán 0.95 ngay cả trên mẫu sai nên có nguy cơ overconfidence cao hơn rõ rệt. Tuy nhiên, các giá trị trung bình riêng lẻ chưa đủ để tính ECE/Brier chính xác cho toàn bộ mô hình; cần xác suất từng mẫu hoặc các bin đầy đủ.

**Bài 2.** Trọng số các bin lần lượt 0.5, 0.3, 0.2; gaps là 0.10, 0.10, 0.10. ECE \(=0.5(0.1)+0.3(0.1)+0.2(0.1)=\boxed{0.10}\). MCE \(=\boxed{0.10}\). Bin 1 đóng góp \(0.05\), lớn nhất vì có nhiều mẫu nhất; bin 2 đóng góp 0.03 và bin 3 đóng góp 0.02.

**Bài 3.** Với \(y=1\), Brier A \(=(0.8-1)^2=\boxed{0.04}\), B \(=(0.2-1)^2=\boxed{0.64}\). Log loss A \(=-\ln(0.8)\approx\boxed{0.2231}\); B \(=-\ln(0.2)\approx\boxed{1.6094}\). A tốt hơn vì gán xác suất cao cho sự kiện đã xảy ra; B quá tự tin theo hướng sai (xác suất sự kiện rất thấp).

**Bài 4.** Logits sau scaling \([2,1,0]\). Lớp có logit lớn nhất vẫn là lớp 1 (chỉ số 0 nếu đánh số từ 0). \(T>1\) làm logits gần nhau hơn, softmax mềm hơn và top confidence thường giảm; argmax không đổi.

**Bài 5.** Platt scaling là lựa chọn khởi đầu hợp lý vì quan hệ gần sigmoid và chỉ cần slope/intercept, ít tham số hơn nên thường ổn định hơn với dữ liệu vừa phải. Isotonic cần cân nhắc nguy cơ overfit, bậc thang và số positive/negative thực tế; 2.000 mẫu tổng chưa nói đủ nếu một lớp rất hiếm. Với 200.000 mẫu, isotonic đáng thử hơn vì có dữ liệu để học ánh xạ phi tham số, nhưng vẫn phải so trên test độc lập và kiểm tra subgroup.

**Bài 6.** Chia theo người nói: các speaker ở train không xuất hiện trong validation/calibration/test. Có thể dùng khoảng 60%/15%/10%/15% người nói hoặc tỷ lệ khác theo ngân sách, bảo đảm mỗi phần có đủ người và nhãn. Fit backbone trên train, chọn checkpoint bằng validation, fit calibrator trên calibration, đánh giá cuối trên test. Chia từng đoạn ngẫu nhiên khiến giọng, thiết bị, điều kiện thu của cùng người xuất hiện ở nhiều tập, làm kết quả có vẻ tốt hơn khả năng tổng quát hóa sang người mới.

**Bài 7.** Mô hình có thể dự đoán đúng lớp top-1 với confidence tổng thể hợp lý, nhưng xác suất lớp C trong bài toán one-vs-rest bị quá tự tin (tần suất lớp C thấp hơn xác suất dự đoán). Top-label ECE chỉ kiểm tra confidence của lớp cao nhất và tỷ lệ top-1 đúng; nó không kiểm tra calibration riêng của mọi tọa độ xác suất.

**Bài 8.** Khi prevalence thay đổi, posterior \(P(Y=1\mid X)\) có thể thay đổi ngay cả khi likelihood \(P(X\mid Y)\) gần giữ nguyên. Calibrator cũ học prior 30%, nên có thể dự đoán quá cao khi prior thực tế 5%. Có thể ước lượng prior mới từ dữ liệu gán nhãn đại diện hoặc dùng prior-shift adjustment nếu giả định phù hợp; đồng thời theo dõi prevalence, reliability và log loss trên dữ liệu mới. Không điều chỉnh chỉ bằng cách xem test đã dùng để báo cáo.

</details>

## 14. Checklist trước khi phát hành xác suất dự đoán

- [ ] Phân biệt rõ calibration, accuracy, discrimination và sharpness.
- [ ] Chọn loại calibration phù hợp: binary, top-label, classwise hoặc vector-level.
- [ ] Báo reliability diagram cùng số lượng mẫu mỗi bin.
- [ ] Báo ECE/MCE với số bin và chiến lược binning rõ ràng.
- [ ] Báo thêm Brier score và log loss; không dùng ECE như metric duy nhất.
- [ ] Dùng calibration set độc lập với quá trình chọn backbone, hoặc OOF protocol được mô tả rõ.
- [ ] Fit calibrator sau khi backbone đã cố định; không fit trên test.
- [ ] Kiểm tra đủ số mẫu từng lớp và subgroup; kèm khoảng tin cậy khi cần.
- [ ] Đánh giá trước/sau calibration trên cùng test độc lập.
- [ ] Kiểm tra prevalence, dataset shift và calibration theo thời gian/miền.
- [ ] Chọn threshold theo chi phí và mục tiêu trên dữ liệu phát triển, không mặc định 0.5 luôn tối ưu.
- [ ] Lưu backbone, calibrator, preprocessing, class mapping, threshold và phiên bản dữ liệu/mã nguồn.
- [ ] Theo dõi lại calibration sau triển khai và định nghĩa quy trình cập nhật có kiểm soát.

**Kết luận:** Calibration kiểm tra xem xác suất dự đoán có khớp tần suất kết quả quan sát hay không; nó bổ sung cho accuracy và discrimination chứ không thay thế chúng. Reliability diagram cho biết sai lệch nằm ở vùng confidence nào; ECE/MCE tóm tắt sai lệch theo bin; Brier score và log loss đánh giá chất lượng xác suất bằng proper scoring rules. Temperature scaling, Platt scaling và isotonic regression có thể hiệu chuẩn hậu nghiệm, nhưng chỉ đáng tin khi fit trên dữ liệu calibration độc lập và đánh giá trên test chưa tham gia lựa chọn. Cuối cùng, calibration luôn gắn với phân phối dữ liệu: cần kiểm tra theo lớp, nhóm, thời gian và miền triển khai để xác suất tiếp tục có ý nghĩa.
