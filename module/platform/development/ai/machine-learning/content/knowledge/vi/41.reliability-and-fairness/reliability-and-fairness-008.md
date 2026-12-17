# Phân biệt các định nghĩa công bằng và xung đột giữa tiêu chí

## Mục tiêu học tập

Một mô hình có thể đạt accuracy cao nhưng vẫn gây bất lợi có hệ thống cho một nhóm người. Ngược lại, hai nhóm có tỷ lệ được chọn giống nhau chưa chắc có tỷ lệ bỏ sót hoặc cảnh báo sai giống nhau. Nguyên nhân là công bằng trong học máy có nhiều định nghĩa khác nhau; mỗi định nghĩa tập trung vào một loại kết quả hoặc sai lầm và có thể xung đột với định nghĩa khác.

Sau bài học, bạn có thể:

1. Phân biệt demographic parity, equalized odds, equal opportunity, predictive parity và calibration.
2. Tính selection rate, TPR, FPR, FNR, PPV và các chênh lệch giữa nhóm.
3. Giải thích vai trò của tỷ lệ nền (base rate) khi so sánh các tiêu chí công bằng.
4. Dùng ví dụ confusion matrix để thấy vì sao các định nghĩa có thể không đồng thời thỏa mãn.
5. Phân biệt group fairness, individual fairness và counterfactual fairness.
6. Hiểu giới hạn của việc chỉ loại bỏ thuộc tính nhạy cảm khỏi feature.
7. Chọn tiêu chí đánh giá dựa trên loại quyết định, chi phí sai lầm và bối cảnh sử dụng.
8. Đánh giá sai số theo nhóm, nhóm giao thoa và độ bất định khi support nhỏ.
9. Dùng scikit-learn và Fairlearn để lập báo cáo metric theo nhóm.
10. Thiết kế quy trình kiểm tra, giảm thiểu và giám sát rủi ro công bằng trong vòng đời mô hình.

Bài thuộc chương **Độ tin cậy và công bằng** trong module **AI_MACHINE_LEARNING**. Module học cách chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, huấn luyện và đánh giá mô hình. Trong bối cảnh đó, đánh giá công bằng là một phần của đánh giá chất lượng và khả năng khái quát hóa: mô hình cần được xem xét trên các nhóm người chịu ảnh hưởng, không chỉ qua một metric trung bình.

## 1. Vì sao có nhiều định nghĩa công bằng?

Hãy xét một hệ thống hỗ trợ xét duyệt hồ sơ. Có thể đặt nhiều câu hỏi:

- Các nhóm có được hệ thống chọn với tỷ lệ tương đương không?
- Nếu hai người thực sự đủ điều kiện, hệ thống có cơ hội chọn họ như nhau không?
- Nếu hệ thống đưa ra quyết định tích cực, xác suất quyết định đó đúng có giống nhau giữa các nhóm không?
- Một score 0,8 có cùng ý nghĩa rủi ro thực tế ở mọi nhóm không?
- Những người có hoàn cảnh và nhu cầu tương tự có nhận được quyết định tương tự không?

Đây là các câu hỏi khác nhau. Không có một chỉ số duy nhất trả lời tất cả.

### 1.1. Ký hiệu chung

Ta dùng:

- \(A\): thuộc tính nhóm hoặc thuộc tính nhạy cảm, ví dụ nhóm tuổi, giới tính hoặc khu vực.
- \(A=a\): một nhóm cụ thể.
- \(Y\in\{0,1\}\): nhãn thực tế theo định nghĩa của bài toán.
- \(\hat Y\in\{0,1\}\): quyết định nhị phân của mô hình.
- \(S\in[0,1]\): score hoặc xác suất dự đoán của mô hình.
- \(N_a\): số quan sát trong nhóm a.

Quy ước lớp dương \(Y=1\) phải được xác định rõ. Ví dụ, trong hệ thống phát hiện gian lận, lớp dương có thể là giao dịch gian lận; trong xét duyệt hồ sơ, lớp dương có thể là người đáp ứng tiêu chí đủ điều kiện.

### 1.2. Confusion matrix theo nhóm

Với từng nhóm:

| | Thực tế dương \(Y=1\) | Thực tế âm \(Y=0\) |
| --- | ---: | ---: |
| Dự đoán dương \(\hat Y=1\) | TP | FP |
| Dự đoán âm \(\hat Y=0\) | FN | TN |

Các chỉ số cơ bản:

\[
\operatorname{TPR}=\operatorname{Recall}
=\frac{TP}{TP+FN}
\]

\[
\operatorname{FPR}=\frac{FP}{FP+TN}
\]

\[
\operatorname{FNR}=\frac{FN}{TP+FN}=1-\operatorname{TPR}
\]

\[
\operatorname{TNR}=\operatorname{Specificity}
=\frac{TN}{TN+FP}=1-\operatorname{FPR}
\]

\[
\operatorname{PPV}=\operatorname{Precision}
=\frac{TP}{TP+FP}
\]

\[
\operatorname{SelectionRate}
=P(\hat Y=1\mid A=a)
=\frac{TP+FP}{N_a}.
\]

TPR đo tỷ lệ người thực sự thuộc lớp dương được nhận diện. FPR đo tỷ lệ người thuộc lớp âm bị dự đoán nhầm thành dương. PPV đo tỷ lệ dự đoán dương thực sự đúng. Selection rate đo tỷ lệ được hệ thống đưa ra quyết định dương, bất kể nhãn thực tế.

Nếu mẫu số bằng 0, metric tương ứng không xác định. Không nên âm thầm thay bằng 0 rồi diễn giải như một kết quả đo được; cần báo rõ support và quy ước xử lý.

### 1.3. Nhóm tham chiếu và cách đo chênh lệch

Với metric \(M_a\) của nhóm a, một số cách so sánh thường dùng:

- Difference: \(M_a-M_b\), hoặc chênh lệch lớn nhất giữa các nhóm.
- Ratio: \(M_a/M_b\), hoặc tỷ lệ nhỏ nhất trên lớn nhất.
- Reference comparison: so từng nhóm với nhóm tham chiếu đã xác định.

Difference dễ diễn giải theo đơn vị metric. Ratio thể hiện mức tương đối nhưng có thể bất ổn khi mẫu số gần 0. Luôn nêu nhóm tham chiếu, chiều trừ và cách tổng hợp.

## 2. Demographic parity (parity về tỷ lệ được chọn)

Demographic parity yêu cầu tỷ lệ dự đoán dương giống nhau giữa các nhóm:

\[
\boxed{
P(\hat Y=1\mid A=a)
=P(\hat Y=1\mid A=b)
}
\]

Điều này tương đương với việc quyết định \(\hat Y\) độc lập với thuộc tính nhóm A:

\[
\hat Y\perp A.
\]

### 2.1. Ý nghĩa

Demographic parity hỏi: các nhóm có được chọn hoặc nhận quyết định dương với tỷ lệ tương đương không?

Ví dụ, nếu hệ thống chọn 40% hồ sơ nhóm A và 40% hồ sơ nhóm B, selection rate parity được thỏa mãn giữa hai nhóm đó.

### 2.2. Ưu điểm

- Dễ tính và dễ truyền đạt.
- Không cần nhãn thực tế Y để tính selection rate.
- Có thể hữu ích khi mục tiêu chính là phân bổ cơ hội hoặc nguồn lực giữa các nhóm.

### 2.3. Hạn chế

Demographic parity không quan tâm ai thực sự thuộc lớp dương. Hai nhóm có tỷ lệ đủ điều kiện khác nhau vẫn có thể có selection rate giống nhau, nhưng khi đó TPR, FPR hoặc PPV có thể khác nhau.

Chỉ số này cũng không trả lời liệu một quyết định cụ thể có đúng hay không. Tỷ lệ chọn ngang nhau không đồng nghĩa với sai số ngang nhau hoặc lợi ích thực tế ngang nhau.

### 2.4. Disparate impact ratio

Một cách báo cáo liên quan là tỷ lệ selection rate nhỏ nhất trên lớn nhất:

\[
\operatorname{SelectionRateRatio}
=\frac{\min_a SR_a}{\max_a SR_a}.
\]

Giá trị gần 1 cho thấy selection rate giữa các nhóm gần nhau hơn. Nếu mẫu số bằng 0, tỷ lệ không xác định. Các ngưỡng sàng lọc thường gặp trong một số bối cảnh pháp lý không phải là định nghĩa phổ quát của công bằng và không tự chứng minh một hệ thống tuân thủ pháp luật.

## 3. Equalized odds và equal opportunity

### 3.1. Equalized odds

Equalized odds yêu cầu tỷ lệ dự đoán dương giống nhau giữa các nhóm trong từng trạng thái nhãn thực tế:

\[
\boxed{
P(\hat Y=1\mid Y=y,A=a)
=P(\hat Y=1\mid Y=y,A=b)
}
\]

cho cả \(y=0\) và \(y=1\).

Trong cách diễn giải bằng confusion matrix, điều này yêu cầu:

\[
\operatorname{TPR}_a=\operatorname{TPR}_b
\]

và

\[
\operatorname{FPR}_a=\operatorname{FPR}_b.
\]

Nói cách khác, các nhóm có cùng tỷ lệ nhận diện đúng lớp dương và cùng tỷ lệ báo động nhầm ở lớp âm.

### 3.2. Equal opportunity

Equal opportunity là phiên bản tập trung vào lớp dương của equalized odds:

\[
\boxed{
\operatorname{TPR}_a=\operatorname{TPR}_b.
}
\]

Tiêu chí này quan tâm liệu những người thực sự đủ điều kiện hoặc thực sự thuộc lớp dương có cơ hội được hệ thống nhận diện như nhau hay không.

Equal opportunity không yêu cầu FPR bằng nhau. Vì vậy, nó yếu hơn equalized odds và thường ít ràng buộc hơn.

### 3.3. Predictive equality

Predictive equality thường chỉ yêu cầu FPR bằng nhau:

\[
\operatorname{FPR}_a=\operatorname{FPR}_b.
\]

Thuật ngữ này dễ bị nhầm với predictive parity. Trong bài học này:

- Predictive equality: parity về false positive rate.
- Predictive parity: parity về positive predictive value (precision).

Equalized odds bao gồm cả predictive equality và equal opportunity.

### 3.4. Khi nào các tiêu chí này hữu ích?

- Equalized odds hữu ích khi cả bỏ sót lớp dương và báo động nhầm ở lớp âm đều quan trọng.
- Equal opportunity phù hợp khi bỏ sót người thực sự đủ điều kiện là loại sai lầm cần ưu tiên kiểm soát.
- Trong phát hiện bệnh, bỏ sót ca bệnh có thể là rủi ro lớn; tuy nhiên false positive cũng có thể gây xét nghiệm hoặc can thiệp không cần thiết.

Không có tiêu chí nào tự động phù hợp cho mọi bài toán. Cần xác định loại sai lầm nào gây hại và nhãn thực tế có đáng tin cậy hay không.

## 4. Predictive parity và calibration

### 4.1. Predictive parity

Predictive parity yêu cầu precision hoặc positive predictive value giống nhau giữa các nhóm:

\[
\boxed{
P(Y=1\mid \hat Y=1,A=a)
=P(Y=1\mid \hat Y=1,A=b).
}
\]

Nếu hệ thống đưa ra quyết định dương, predictive parity yêu cầu tỷ lệ quyết định dương đúng tương đương giữa các nhóm.

Ví dụ, trong xét duyệt hồ sơ, nếu hệ thống chấp thuận hai nhóm với độ chính xác dự đoán khác nhau, cùng một nhãn chấp thuận có thể mang ý nghĩa khác nhau giữa hai nhóm.

### 4.2. Negative predictive parity

Có thể xét thêm negative predictive value:

\[
\operatorname{NPV}
=P(Y=0\mid \hat Y=0,A=a)
=\frac{TN}{TN+FN}.
\]

Parity về NPV yêu cầu độ tin cậy của quyết định âm tương đương giữa các nhóm. Chỉ số này quan trọng khi quyết định âm có hậu quả đáng kể, chẳng hạn loại một trường hợp cần được kiểm tra thêm.

### 4.3. Calibration within groups

Calibration của score yêu cầu score dự đoán phản ánh tần suất thực tế. Với mọi giá trị score s:

\[
\boxed{
P(Y=1\mid S=s,A=a)=s.
}
\]

Ví dụ, trong nhóm các trường hợp được mô hình gán score khoảng 0,8, tỷ lệ thực sự thuộc lớp dương nên xấp xỉ 80%. Calibration within groups yêu cầu quan hệ này được giữ trong từng nhóm.

Trong dữ liệu hữu hạn, không thể kiểm tra từng giá trị s liên tục một cách chính xác. Thực tế thường chia score thành các bin, so sánh mean predicted probability với observed event rate và xem reliability diagram theo nhóm.

### 4.4. Calibration khác predictive parity

Calibration đánh giá score trên nhiều mức xác suất. Predictive parity đánh giá tỷ lệ đúng trong nhóm quyết định dương sau khi áp dụng threshold.

Nếu score đã được calibration, PPV tại một threshold phụ thuộc vào phân phối score của các mẫu vượt threshold. Hai nhóm có phân phối score khác nhau vẫn có thể có PPV khác nhau dù từng score có ý nghĩa xác suất hợp lý.

Do đó, không nên dùng hai thuật ngữ này thay thế nhau.

## 5. Ví dụ số: equalized odds nhưng không có demographic parity

Giả sử hai nhóm A và B mỗi nhóm có 1.000 người. Tỷ lệ nền của lớp dương khác nhau:

- Nhóm A có 500 người thực sự thuộc lớp dương, prevalence = 50%.
- Nhóm B có 200 người thực sự thuộc lớp dương, prevalence = 20%.

Một mô hình đạt cùng TPR = 0,8 và FPR = 0,2 ở cả hai nhóm.

### 5.1. Confusion matrix của nhóm A

Nhóm A có 500 người dương và 500 người âm:

| | Y=1 | Y=0 | Tổng |
| --- | ---: | ---: | ---: |
| Dự đoán dương | TP=400 | FP=100 | 500 |
| Dự đoán âm | FN=100 | TN=400 | 500 |

Kết quả:

- TPR = 400/500 = 0,8.
- FPR = 100/500 = 0,2.
- Selection rate = 500/1.000 = 0,5.
- PPV = 400/500 = 0,8.

### 5.2. Confusion matrix của nhóm B

Nhóm B có 200 người dương và 800 người âm:

| | Y=1 | Y=0 | Tổng |
| --- | ---: | ---: | ---: |
| Dự đoán dương | TP=160 | FP=160 | 320 |
| Dự đoán âm | FN=40 | TN=640 | 680 |

Kết quả:

- TPR = 160/200 = 0,8.
- FPR = 160/800 = 0,2.
- Selection rate = 320/1.000 = 0,32.
- PPV = 160/320 = 0,5.

### 5.3. Các tiêu chí nào được thỏa mãn?

| Tiêu chí | Nhóm A | Nhóm B | Kết quả |
| --- | ---: | ---: | --- |
| TPR | 0,80 | 0,80 | Equal opportunity đạt |
| FPR | 0,20 | 0,20 | Equalized odds đạt |
| Selection rate | 0,50 | 0,32 | Demographic parity không đạt |
| PPV | 0,80 | 0,50 | Predictive parity không đạt |

Ví dụ cho thấy cùng tỷ lệ TPR và FPR không đảm bảo selection rate hoặc PPV giống nhau khi prevalence khác nhau.

## 6. Ví dụ số: demographic parity và equal opportunity nhưng không có equalized odds

Vẫn dùng hai nhóm với prevalence lần lượt là 50% và 20%. Giả sử hệ thống sử dụng quy tắc quyết định theo nhóm và đạt selection rate bằng 0,41 ở cả hai nhóm, đồng thời TPR bằng 0,8.

Để có selection rate 0,41:

- Nhóm A cần FPR = 0,02.
- Nhóm B cần FPR = 0,3125.

### 6.1. Bảng kết quả

| Chỉ số | Nhóm A | Nhóm B |
| --- | ---: | ---: |
| Số người | 1.000 | 1.000 |
| Người thực tế dương | 500 | 200 |
| TP | 400 | 160 |
| FN | 100 | 40 |
| FP | 10 | 250 |
| TN | 490 | 550 |
| TPR | 0,80 | 0,80 |
| FPR | 0,02 | 0,3125 |
| Selection rate | 0,41 | 0,41 |
| PPV | 400/410 ≈ 0,976 | 160/410 ≈ 0,390 |

### 6.2. Diễn giải

- Demographic parity đạt vì selection rate bằng nhau.
- Equal opportunity đạt vì TPR bằng nhau.
- Equalized odds không đạt vì FPR khác nhau.
- Predictive parity không đạt vì PPV khác nhau.

Ví dụ này minh họa việc điều chỉnh ngưỡng theo nhóm có thể thay đổi đồng thời nhiều loại sai lầm. Nó không phải khuyến nghị mặc định sử dụng threshold riêng cho từng nhóm; quyết định đó cần được đánh giá về mục tiêu, tính hợp pháp, tính minh bạch và tác động thực tế trong bối cảnh triển khai.

## 7. Vì sao các tiêu chí có thể xung đột?

### 7.1. Tỷ lệ nền khác nhau

Base rate của nhóm a là:

\[
\pi_a=P(Y=1\mid A=a).
\]

Selection rate có thể viết:

\[
SR_a=TPR_a\pi_a+FPR_a(1-\pi_a).
\]

PPV có thể viết:

\[
PPV_a=
\frac{TPR_a\pi_a}
{TPR_a\pi_a+FPR_a(1-\pi_a)}.
\]

Hai công thức cho thấy selection rate và PPV phụ thuộc không chỉ vào TPR/FPR mà còn vào prevalence của nhóm.

Nếu hai nhóm có prevalence khác nhau và mô hình có cùng TPR/FPR, selection rate thường khác nhau; PPV cũng thường khác nhau.

### 7.2. Xung đột giữa equalized odds và demographic parity

Khi TPR và FPR giống nhau giữa các nhóm, selection rate vẫn là:

\[
SR_a=TPR\pi_a+FPR(1-\pi_a).
\]

Nếu prevalence khác nhau, selection rate sẽ khác nhau trừ các trường hợp đặc biệt, chẳng hạn bộ phân loại không phân biệt được hai lớp ở điểm hoạt động đó (TPR = FPR), hoặc các trường hợp suy biến khác.

Vì vậy, với base rate khác nhau và bộ phân loại có khả năng phân biệt hữu ích, không thể mặc định vừa đạt equalized odds vừa đạt demographic parity.

### 7.3. Xung đột giữa equalized odds và predictive parity

Viết PPV dưới dạng odds:

\[
\frac{PPV_a}{1-PPV_a}
=\frac{TPR_a}{FPR_a}
\cdot
\frac{\pi_a}{1-\pi_a},
\]

trong trường hợp các mẫu số khác 0.

Nếu equalized odds làm TPR và FPR bằng nhau giữa các nhóm, tỷ số \(TPR/FPR\) giống nhau. Khi prevalence khác nhau, odds của PPV cũng khác nhau nếu cả TPR và FPR đều dương và prevalence nằm giữa 0 và 1. Do đó, ở một điểm hoạt động không suy biến, equalized odds và predictive parity không thể cùng đạt chính xác khi base rate khác nhau.

Có các ngoại lệ như FPR bằng 0 (PPV bằng 1 nếu có dự đoán dương), TPR bằng 0 (PPV bằng 0 nếu có dự đoán dương), không có dự đoán dương nên PPV không xác định, hoặc các trường hợp dự đoán hoàn hảo. Không nên diễn giải thành mệnh đề rằng mọi cặp tiêu chí luôn xung đột trong mọi dữ liệu.

### 7.4. Calibration và parity của sai số

Một score có thể được calibration trong từng nhóm nhưng phân phối score và base rate giữa nhóm khác nhau. Khi đó, các quyết định sau threshold có thể có TPR/FPR hoặc PPV khác nhau.

Trong các thiết lập phân loại nhị phân thông dụng, một số điều kiện cân bằng score theo lớp thực tế được định nghĩa như sau:

- Balance for the positive class: trung bình score trong nhóm có \(Y=1\) giống nhau giữa các nhóm.
- Balance for the negative class: trung bình score trong nhóm có \(Y=0\) giống nhau giữa các nhóm.

Với hai nhóm a và b, có thể viết:

\[
E[S\mid Y=1,A=a]=E[S\mid Y=1,A=b]
\]

và

\[
E[S\mid Y=0,A=a]=E[S\mid Y=0,A=b].
\]

Có những kết quả bất khả tương thích giữa calibration within groups và đồng thời hai điều kiện cân bằng score này khi base rate khác nhau và score không hoàn hảo. Chúng không đồng nhất với mọi cách định nghĩa equalized odds trên quyết định nhị phân sau threshold. Vì vậy, cần nêu rõ đang kiểm tra score-level fairness hay decision-level fairness.

### 7.5. Không có một metric duy nhất chứng minh công bằng

Các tiêu chí có thể cùng hữu ích nhưng đo các khía cạnh khác nhau:

- Demographic parity: phân bổ quyết định.
- Equal opportunity: cơ hội nhận diện lớp dương.
- Equalized odds: cân bằng cả nhận diện đúng lớp dương và báo động nhầm lớp âm.
- Predictive parity: độ tin cậy của quyết định dương.
- Calibration: ý nghĩa xác suất của score.
- Individual fairness: đối xử tương tự với các cá nhân tương tự theo một thước đo phù hợp.

Lựa chọn tiêu chí là quyết định kỹ thuật và chuẩn tắc (normative): cần nói rõ loại lợi ích, sai lầm và tác động nào được ưu tiên.

## 8. Individual fairness và counterfactual fairness

Group fairness so sánh thống kê giữa các nhóm. Tuy nhiên, ngay cả khi các metric nhóm bằng nhau, các cá nhân tương tự vẫn có thể nhận quyết định khác nhau.

### 8.1. Individual fairness

Individual fairness đặt yêu cầu: những cá nhân tương tự nhau theo một thước đo tương đồng phù hợp với nhiệm vụ nên nhận đầu ra tương tự.

Có thể mô tả trực giác:

\[
d_Y(f(x),f(x'))\le L\cdot d_X(x,x'),
\]

trong đó:

- \(d_X\) đo khác biệt giữa hai cá nhân.
- \(d_Y\) đo khác biệt giữa đầu ra.
- L là giới hạn mức thay đổi đầu ra cho một mức thay đổi đầu vào.

Điểm khó nhất là xây dựng \(d_X\). Thước đo tương đồng phải phản ánh các yếu tố liên quan chính đáng đến nhiệm vụ và không mã hóa lại định kiến. Không có một metric khoảng cách phổ quát phù hợp cho mọi bài toán.

### 8.2. Counterfactual fairness

Counterfactual fairness dùng mô hình nhân quả để hỏi: với cùng bối cảnh nền của một cá nhân, dự đoán có thay đổi trong thế giới giả định nơi thuộc tính nhạy cảm nhận giá trị khác hay không?

Khái niệm này đòi hỏi:

- Một causal model mô tả quan hệ giữa thuộc tính nhạy cảm, các biến trung gian và kết quả.
- Giả định về biến nền và đường tác động được xem là hợp lệ.
- Quyết định rõ những đường tác động nào được phép hoặc không được phép ảnh hưởng đến dự đoán.

Counterfactual fairness không thể được xác định chỉ bằng cách thay giá trị một cột trong bảng dữ liệu mà bỏ qua cấu trúc nhân quả.

### 8.3. Group fairness và individual fairness bổ sung nhau

Một hệ thống có thể đạt parity ở cấp nhóm nhưng vẫn đối xử không nhất quán với các cá nhân tương tự. Ngược lại, một quy tắc xử lý từng cặp cá nhân nhất quán theo metric đã chọn vẫn có thể tạo ra chênh lệch tổng thể giữa nhóm.

Do đó, cần xem cả kết quả nhóm và các trường hợp cá nhân có ảnh hưởng lớn.

## 9. Vì sao bỏ thuộc tính nhạy cảm khỏi feature chưa đủ?

Một cách tiếp cận đơn giản là loại bỏ A khỏi tập feature. Cách này thường được gọi là fairness through unawareness: mô hình không nhận trực tiếp thuộc tính nhạy cảm.

Tuy nhiên, các feature khác có thể là proxy của A:

- Khu vực cư trú có thể liên hệ với nhóm dân cư.
- Lịch sử nghề nghiệp có thể phản ánh cơ hội tiếp cận khác nhau.
- Hành vi sử dụng dịch vụ có thể phản ánh rào cản hệ thống.
- Một biến tổng hợp có thể chứa thông tin suy ra từ thuộc tính nhạy cảm.

Vì vậy, không cung cấp A cho mô hình không bảo đảm đầu ra độc lập với A.

Ngược lại, giữ A trong dữ liệu kiểm toán có thể cần thiết để đo metric theo nhóm. Cần tách mục đích sử dụng thuộc tính nhạy cảm: dùng để audit có kiểm soát không đồng nghĩa với dùng làm feature để ra quyết định.

## 10. Đánh giá công bằng trong bài toán hồi quy

Với hồi quy, không có nhãn quyết định nhị phân tự nhiên trong mọi trường hợp. Có thể đánh giá:

- Mean error hoặc mean residual theo nhóm.
- MAE và RMSE theo nhóm.
- Phân vị của absolute error.
- Calibration của khoảng dự báo hoặc dự báo phân vị.
- Tỷ lệ dự báo nằm trong ngưỡng sai số chấp nhận được.

Ví dụ:

\[
MAE_a=\frac{1}{N_a}\sum_{i:A_i=a}|y_i-\hat y_i|.
\]

Chênh lệch MAE giữa nhóm có thể cho biết một nhóm chịu sai số dự báo lớn hơn. Tuy nhiên, cần xem thang đo, phân phối mục tiêu và mức độ khó vốn có của từng nhóm trước khi kết luận nguyên nhân.

Không nên tự động áp dụng demographic parity cho giá trị dự đoán liên tục bằng cách yêu cầu trung bình dự đoán bằng nhau. Nếu nhu cầu thực tế hoặc phân phối kết quả hợp lệ khác nhau, điều kiện đó có thể không phản ánh công bằng.

## 11. Chọn tiêu chí theo bối cảnh và loại sai lầm

Không có công thức chọn metric áp dụng cho mọi ngành. Có thể dùng các câu hỏi sau để xác định tiêu chí cần theo dõi:

| Bối cảnh | Câu hỏi cần ưu tiên | Metric có thể xem xét |
| --- | --- | --- |
| Phân bổ cơ hội hoặc lời mời | Các nhóm có được tiếp cận cơ hội với tỷ lệ tương đương không? | Selection rate, demographic parity |
| Sàng lọc trường hợp cần kiểm tra | Người thực sự thuộc lớp cần phát hiện có bị bỏ sót không? | TPR, FNR, equal opportunity |
| Hệ thống cảnh báo | Nhóm nào chịu nhiều cảnh báo sai hơn? | FPR, TNR, equalized odds |
| Quyết định chấp thuận | Khi hệ thống chấp thuận, độ tin cậy giữa các nhóm có tương đương không? | PPV, predictive parity |
| Dự báo rủi ro | Cùng một score có cùng ý nghĩa giữa các nhóm không? | Calibration within groups |
| Đánh giá từng cá nhân | Những trường hợp tương tự có nhận kết quả tương tự không? | Individual fairness với similarity metric có căn cứ |
| Hồi quy | Nhóm nào chịu sai số dự báo lớn hơn? | MAE, RMSE, residual và prediction interval theo nhóm |

### 11.1. Xác định loại sai lầm và hậu quả

Trước khi chọn metric, hãy ghi rõ:

1. Ai chịu ảnh hưởng của quyết định?
2. False positive gây hậu quả gì?
3. False negative gây hậu quả gì?
4. Nhãn Y có phản ánh kết quả mong muốn hay chỉ là quyết định lịch sử?
5. Tỷ lệ nền khác nhau có thể do nguyên nhân nào?
6. Nhóm nào cần được kiểm tra và vì sao?
7. Mức chênh lệch nào có ý nghĩa thực tế?

Không nên chọn tiêu chí chỉ vì mô hình hiện tại dễ đạt tiêu chí đó.

### 11.2. Ngưỡng quyết định chung và ngưỡng theo nhóm

Một threshold chung trên score có thể tạo TPR, FPR hoặc selection rate khác nhau giữa các nhóm. Threshold riêng theo nhóm có thể cải thiện một tiêu chí parity nhưng làm thay đổi tiêu chí khác.

Khi đánh giá các chính sách threshold:

- Chọn chính sách trên validation, không chọn trên test.
- Báo tất cả metric theo nhóm trước và sau thay đổi.
- Đánh giá tác động lên từng loại sai lầm.
- Kiểm tra độ ổn định khi phân phối dữ liệu thay đổi.
- Xem xét yêu cầu pháp lý, chính sách và quyền riêng tư của bối cảnh triển khai.

## 12. Các giới hạn quan trọng khi đánh giá fairness

### 12.1. Nhãn thực tế có thể mang thiên lệch

Equalized odds và predictive parity dùng nhãn Y làm cơ sở. Nếu Y là kết quả của một quy trình lịch sử có thiên lệch, metric cân bằng theo Y vẫn có thể tái tạo bất công trong quy trình đó.

Ví dụ, dữ liệu lịch sử có thể ghi nhận ai được phát hiện hoặc xử lý, thay vì ai thực sự vi phạm. Một mô hình dự đoán tốt nhãn lịch sử chưa chắc dự đoán đúng trạng thái thực tế mà tổ chức muốn giải quyết.

### 12.2. Base rate không nhất thiết phản ánh khác biệt bản chất

Chênh lệch prevalence có thể xuất phát từ:

- Khác biệt thực tế của quần thể.
- Khác biệt trong cách thu thập hoặc gán nhãn.
- Rào cản tiếp cận cơ hội hoặc dịch vụ.
- Quyết định lịch sử và quy trình quan sát không đồng đều.

Không nên mặc định base rate là đúng, khách quan và không cần kiểm tra.

### 12.3. Nhóm giao thoa (intersectional groups)

Đánh giá riêng từng thuộc tính có thể bỏ sót bất lợi ở giao điểm của nhiều thuộc tính, ví dụ một nhóm vừa thuộc nhóm tuổi cụ thể vừa thuộc một khu vực hoặc giới tính cụ thể.

Nên xem xét các nhóm giao thoa có ý nghĩa nghiệp vụ và hợp lệ về quyền riêng tư. Tuy nhiên, chia quá nhiều nhóm khiến support mỗi nhóm nhỏ, metric biến động và nguy cơ nhận diện cá nhân tăng.

### 12.4. Support nhỏ và độ bất định

Một chênh lệch TPR lớn ở nhóm chỉ có vài chục mẫu có thể rất không ổn định. Báo cáo nên có:

- Số mẫu của mỗi nhóm.
- Số mẫu thực tế dương và âm.
- Confusion matrix.
- Metric và khoảng tin cậy hoặc phân tích độ bất định phù hợp.
- Quy tắc xử lý nhóm có mẫu số bằng 0.

Không nên kết luận nhóm công bằng hay bất công chỉ từ một tỷ lệ điểm mà không xét support.

### 12.5. Fairness có thể thay đổi theo thời gian

Phân phối nhóm, base rate, hành vi và cách thu thập dữ liệu có thể thay đổi. Một mô hình đạt metric parity khi triển khai ban đầu có thể mất parity sau một thời gian.

Cần giám sát định kỳ:

- Selection rate và error rates theo nhóm.
- Calibration theo nhóm nếu dùng score xác suất.
- Support và tỷ lệ nhãn thực tế khi nhãn đã có.
- Data drift, label drift và thay đổi quy trình nghiệp vụ.
- Các thay đổi mô hình, threshold hoặc nguồn dữ liệu.

## 13. Thực hành Python: tính metric theo nhóm bằng scikit-learn

Ví dụ dưới đây tạo dữ liệu nhị phân có hai nhóm. Ta huấn luyện Logistic Regression, dự đoán trên test và tính selection rate, TPR, FPR, FNR theo từng nhóm.

```python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix

rng = np.random.default_rng(42)
X, y = make_classification(
    n_samples=3000,
    n_features=10,
    n_informative=6,
    n_redundant=2,
    weights=[0.65, 0.35],
    random_state=42,
)

# Nhóm minh họa có base rate khác nhau.
group = rng.choice(["A", "B"], size=len(y), p=[0.5, 0.5])
y = y.copy()
y[(group == "A") & (rng.random(len(y)) < 0.08)] = 1
y[(group == "B") & (rng.random(len(y)) < 0.08)] = 0

X_train, X_test, y_train, y_test, g_train, g_test = (
    train_test_split(
        X,
        y,
        group,
        test_size=0.25,
        stratify=y,
        random_state=42,
    )
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)
model.fit(X_train, y_train)
y_pred = model.predict(X_test)


def group_metrics(y_true, y_pred, group_values):
    rows = []
    for group_name in np.unique(group_values):
        mask = group_values == group_name
        yt = y_true[mask]
        yp = y_pred[mask]
        tn, fp, fn, tp = confusion_matrix(
            yt,
            yp,
            labels=[0, 1],
        ).ravel()

        def safe_divide(numerator, denominator):
            return (
                numerator / denominator
                if denominator > 0
                else np.nan
            )

        rows.append({
            "group": group_name,
            "support": int(mask.sum()),
            "positive_support": int((yt == 1).sum()),
            "negative_support": int((yt == 0).sum()),
            "selection_rate": float(yp.mean()),
            "TPR": safe_divide(tp, tp + fn),
            "FPR": safe_divide(fp, fp + tn),
            "FNR": safe_divide(fn, fn + tp),
            "PPV": safe_divide(tp, tp + fp),
        })

    return pd.DataFrame(rows).set_index("group")


report = group_metrics(y_test, y_pred, g_test)
print(report)
```

Hàm safe_divide trả NaN khi mẫu số bằng 0 để biểu thị metric không xác định. Trong dữ liệu thực, cần kiểm tra support theo lớp trong từng nhóm; nếu một nhóm không có mẫu dương thì TPR không thể ước lượng từ tập đó.

Dữ liệu nhóm trong ví dụ chỉ nhằm minh họa cách tính. Việc tạo nhóm ngẫu nhiên không mô phỏng đầy đủ các nguồn thiên lệch xã hội hoặc quy trình gán nhãn thực tế.

## 14. Thực hành Python: dùng Fairlearn MetricFrame

Fairlearn cung cấp MetricFrame để tính metric tổng thể và theo nhóm, đồng thời hỗ trợ difference và ratio giữa nhóm.

```python
from fairlearn.metrics import (
    MetricFrame,
    selection_rate,
    true_positive_rate,
    false_positive_rate,
    false_negative_rate,
)

metrics = {
    "selection_rate": selection_rate,
    "TPR": true_positive_rate,
    "FPR": false_positive_rate,
    "FNR": false_negative_rate,
}

frame = MetricFrame(
    metrics=metrics,
    y_true=y_test,
    y_pred=y_pred,
    sensitive_features=g_test,
)

print("Metrics by group:")
print(frame.by_group)

print("Between-group difference:")
print(frame.difference(method="between_groups"))

print("Between-group ratio:")
print(frame.ratio(method="between_groups"))
```

Difference theo between_groups thường là chênh lệch lớn nhất trừ nhỏ nhất giữa các nhóm. Ratio là tỷ lệ nhỏ nhất trên lớn nhất; cần cẩn trọng khi metric có giá trị 0 hoặc gần 0. Hãy đọc tài liệu phiên bản Fairlearn đang sử dụng để xác nhận chi tiết API và cách xử lý nhóm thiếu dữ liệu.

MetricFrame hỗ trợ nhiều metric, nhưng không tự quyết định tiêu chí nào là công bằng. Người phân tích vẫn phải chọn metric, xác định nhóm, hiểu nhãn và giải thích trade-off.

## 15. Thực hành Python: khảo sát threshold và trade-off

Với mô hình có predict_proba, có thể tính metric theo nhóm ở nhiều threshold để quan sát trade-off. Ví dụ:

```python
scores = model.predict_proba(X_test)[:, 1]


def metrics_at_threshold(y_true, scores, groups, threshold):
    predictions = (scores >= threshold).astype(int)
    return group_metrics(y_true, predictions, groups)


threshold_rows = []
for threshold in [0.30, 0.40, 0.50, 0.60, 0.70]:
    table = metrics_at_threshold(
        y_test,
        scores,
        g_test,
        threshold,
    )
    for group_name, row in table.iterrows():
        threshold_rows.append({
            "threshold": threshold,
            "group": group_name,
            "selection_rate": row["selection_rate"],
            "TPR": row["TPR"],
            "FPR": row["FPR"],
            "PPV": row["PPV"],
            "support": row["support"],
        })

threshold_report = pd.DataFrame(threshold_rows)
print(threshold_report)
```

Đoạn code dùng threshold chung cho mọi nhóm. Nếu khảo sát threshold riêng theo nhóm, phải mô tả rõ đó là một chính sách quyết định khác, lựa chọn threshold trên validation và đánh giá lại trên dữ liệu độc lập. Không chọn threshold tốt nhất bằng cách nhìn test rồi báo kết quả trên chính test.

## 16. Quy trình đánh giá và cải thiện fairness

Một quy trình thực tế có thể gồm:

1. **Xác định bối cảnh:** mô hình hỗ trợ quyết định gì, ai chịu tác động và hậu quả của sai lầm.
2. **Xác định nhóm cần kiểm tra:** thuộc tính nhạy cảm, nhóm tham chiếu và nhóm giao thoa phù hợp.
3. **Kiểm tra dữ liệu:** support, chất lượng nhãn, cách thu thập, missingness và proxy.
4. **Chọn tiêu chí:** demographic parity, equal opportunity, equalized odds, predictive parity, calibration hoặc tiêu chí khác theo loại tác động.
5. **Thiết lập baseline:** metric tổng thể và theo nhóm, confusion matrix, score distribution.
6. **Định lượng bất định:** khoảng tin cậy hoặc resampling phù hợp, chú ý phụ thuộc theo người/đơn vị.
7. **Phân tích trade-off:** xem tiêu chí nào cải thiện, tiêu chí nào xấu đi và ai chịu ảnh hưởng.
8. **Thử biện pháp:** cải thiện dữ liệu, nhãn, feature, thuật toán, threshold hoặc quy trình con người.
9. **Đánh giá độc lập:** dùng validation để phát triển và test độc lập cho đánh giá cuối.
10. **Giám sát sau triển khai:** theo dõi drift, thay đổi base rate và các metric nhóm định kỳ.

Các biện pháp giảm thiểu có thể tác động ở nhiều giai đoạn:

- Pre-processing: cải thiện đại diện, kiểm tra nhãn và xử lý dữ liệu thiếu.
- In-processing: thêm ràng buộc hoặc mục tiêu công bằng trong huấn luyện.
- Post-processing: điều chỉnh score hoặc threshold theo chính sách đã đánh giá.
- Quy trình vận hành: human review, quyền khiếu nại, giải thích và giám sát quyết định.

Không có biện pháp nào tự động bảo đảm công bằng. Cần kiểm tra tác động phụ, độ ổn định, khả năng giải trình và tính phù hợp với bối cảnh.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đồng nhất demographic parity với equalized odds | Đánh giá sai loại chênh lệch | Nêu rõ selection rate, TPR và FPR |
| Chỉ xem accuracy tổng thể | Che khuất nhóm có error rate cao | Báo confusion matrix và metric theo nhóm |
| Cho rằng equal opportunity đồng nghĩa equalized odds | Bỏ qua chênh lệch FPR | Kiểm tra cả TPR và FPR khi cần |
| Nhầm predictive parity với calibration | Diễn giải sai score và quyết định | Tách PPV sau threshold khỏi calibration của score |
| Bỏ A khỏi feature rồi kết luận công bằng | Proxy vẫn có thể mã hóa thông tin nhóm | Audit đầu ra theo nhóm và proxy |
| Coi base rate khác nhau là lỗi dữ liệu chắc chắn | Bỏ qua nguyên nhân xã hội và quy trình | Kiểm tra nguồn gốc prevalence và nhãn |
| Dùng nhãn lịch sử như ground truth tuyệt đối | Tái tạo thiên lệch của quy trình cũ | Audit label quality và cơ chế quan sát |
| Báo tỷ lệ mà không có support | Chênh lệch nhỏ mẫu bị hiểu quá mức | Báo số mẫu và độ bất định |
| Bỏ qua nhóm giao thoa | Bất lợi ở nhóm nhỏ bị che khuất | Phân tích intersectional có kiểm soát |
| Chọn tiêu chí vì mô hình dễ đạt | Tối ưu metric thay vì giảm hại | Xác định hậu quả và mục tiêu trước |
| Tối ưu threshold trên test | Selection bias | Chọn threshold trên validation |
| Chỉ audit một lần | Không phát hiện fairness drift | Giám sát định kỳ sau triển khai |
| Xem parity là bằng chứng tuân thủ pháp luật | Kết luận pháp lý không có căn cứ | Đánh giá theo luật và bối cảnh cụ thể |

## 18. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính metric theo nhóm

Hai nhóm có confusion matrix:

| Nhóm A | Y=1 | Y=0 |
| --- | ---: | ---: |
| Dự đoán dương | TP=80 | FP=20 |
| Dự đoán âm | FN=20 | TN=80 |

| Nhóm B | Y=1 | Y=0 |
| --- | ---: | ---: |
| Dự đoán dương | TP=40 | FP=40 |
| Dự đoán âm | FN=10 | TN=110 |

Tính TPR, FPR, PPV và selection rate của từng nhóm. Tiêu chí nào được thỏa mãn?

### Bài 2 — Nhận diện xung đột

Hai nhóm có prevalence khác nhau. Một mô hình có TPR=0,8 và FPR=0,2 ở cả hai nhóm.

1. Equalized odds có đạt không?
2. Nếu prevalence nhóm A là 50% và nhóm B là 20%, selection rate của mỗi nhóm là bao nhiêu?
3. PPV của mỗi nhóm là bao nhiêu?
4. Vì sao demographic parity và predictive parity không đạt?

### Bài 3 — Chọn tiêu chí theo loại sai lầm

Một hệ thống sàng lọc ca bệnh. Bỏ sót người thực sự mắc bệnh gây rủi ro cao, nhưng cảnh báo sai cũng dẫn đến xét nghiệm bổ sung.

1. Vì sao equal opportunity có thể là tiêu chí cần theo dõi?
2. Vì sao chỉ equal opportunity chưa đủ?
3. Cần theo dõi thêm metric nào?

### Bài 4 — Calibration và predictive parity

Giải thích sự khác nhau giữa:

1. Một score 0,8 có nghĩa khoảng 80% trường hợp thực sự dương trong từng nhóm.
2. Trong các trường hợp được dự đoán dương, tỷ lệ thực sự dương giống nhau giữa các nhóm.

Hai yêu cầu này có giống nhau không? Vì sao?

### Bài 5 — Proxy và fairness through unawareness

Một mô hình không nhận trực tiếp thuộc tính khu vực cư trú, nhưng sử dụng mã bưu chính, lịch sử nghề nghiệp và thời gian di chuyển.

Vì sao việc loại thuộc tính khu vực chưa bảo đảm đầu ra công bằng? Hãy đề xuất ít nhất ba bước audit.

### Bài 6 — Thiết kế audit

Bạn cần audit mô hình phân loại dùng trong một quy trình phân bổ cơ hội. Hãy đề xuất:

1. Các nhóm và nhóm giao thoa cần xem xét.
2. Metric theo nhóm và lý do chọn.
3. Cách xử lý support nhỏ.
4. Cách kiểm tra chất lượng nhãn.
5. Quy trình chọn threshold và đánh giá cuối.
6. Cách giám sát sau triển khai.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Nhóm A: TPR=80/(80+20)=0,8; FPR=20/(20+80)=0,2; PPV=80/(80+20)=0,8; selection rate=100/200=0,5. Nhóm B: TPR=40/(40+10)=0,8; FPR=40/(40+110)≈0,267; PPV=40/(40+40)=0,5; selection rate=80/200=0,4. Equal opportunity đạt vì TPR bằng nhau; equalized odds không đạt vì FPR khác; demographic parity và predictive parity cũng không đạt.

**Bài 2.** Equalized odds đạt vì TPR và FPR bằng nhau. Selection rate A=0,8×0,5+0,2×0,5=0,5. Selection rate B=0,8×0,2+0,2×0,8=0,32. PPV A=(0,8×0,5)/0,5=0,8. PPV B=(0,8×0,2)/0,32=0,5. Chênh lệch prevalence làm selection rate và PPV khác nhau dù TPR/FPR bằng nhau.

**Bài 3.** Equal opportunity giúp kiểm tra tỷ lệ ca bệnh thực sự được nhận diện có tương đương giữa các nhóm không. Tuy nhiên, chỉ số này không kiểm soát FPR; cần theo dõi FPR, specificity, PPV, số cảnh báo sai và hậu quả của xét nghiệm bổ sung. Có thể cần xem equalized odds nếu cả hai loại lỗi đều quan trọng.

**Bài 4.** Yêu cầu thứ nhất là calibration within groups của score trên nhiều mức xác suất. Yêu cầu thứ hai là predictive parity của quyết định dương sau threshold. Hai yêu cầu khác nhau vì PPV phụ thuộc vào phân phối score của những trường hợp vượt threshold.

**Bài 5.** Mã bưu chính, nghề nghiệp và thời gian di chuyển có thể tương quan với khu vực hoặc nhóm dân cư, nên hoạt động như proxy. Có thể kiểm tra tương quan/proxy, đo selection rate và error rates theo nhóm, phân tích feature importance hoặc sensitivity, kiểm tra các slice và xác nhận tác động trên dữ liệu độc lập.

**Bài 6.** Cần xác định nhóm theo bối cảnh và quyền riêng tư, chọn metric gắn với loại sai lầm, báo support và độ bất định, audit nhãn lịch sử, chọn threshold trên validation, đánh giá cuối trên test độc lập và giám sát định kỳ các metric cùng drift sau triển khai.

</details>

## Tổng kết

- Công bằng trong học máy có nhiều định nghĩa; mỗi tiêu chí đo một khía cạnh khác nhau.
- Demographic parity so sánh selection rate giữa nhóm.
- Equalized odds yêu cầu TPR và FPR bằng nhau; equal opportunity chỉ yêu cầu TPR bằng nhau.
- Predictive parity so sánh PPV sau quyết định; calibration đánh giá ý nghĩa xác suất của score trong từng nhóm.
- Khi base rate khác nhau, các tiêu chí như demographic parity, equalized odds và predictive parity có thể xung đột với nhau.
- Group fairness không thay thế individual fairness hoặc counterfactual fairness.
- Loại thuộc tính nhạy cảm khỏi feature không loại bỏ proxy hoặc thiên lệch trong nhãn.
- Đánh giá phải báo support, metric theo nhóm, nhóm giao thoa và độ bất định.
- Chọn tiêu chí theo loại sai lầm, hậu quả, chất lượng nhãn và bối cảnh triển khai.
- Fairness cần được audit và giám sát xuyên suốt vòng đời mô hình.

Không có một định nghĩa công bằng duy nhất phù hợp cho mọi hệ thống. Một đánh giá có trách nhiệm cần nêu rõ tiêu chí được chọn, lý do ưu tiên, những tiêu chí không thể đồng thời tối ưu, nhóm chịu ảnh hưởng và bằng chứng kiểm tra trên dữ liệu độc lập.
