# Kiểm soát multiple comparisons và tránh chọn kết quả may mắn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao thử nhiều giả thuyết, metric hoặc cấu hình làm tăng xác suất phát hiện dương tính giả.
2. Phân biệt family-wise error rate (FWER), false discovery rate (FDR), p-value thô và p-value đã hiệu chỉnh.
3. Áp dụng Bonferroni, Holm và Benjamini–Hochberg trong các tình huống phù hợp.
4. Giải thích selection bias, winner's curse và hiện tượng overfitting trên validation set.
5. Thiết kế train/validation/test split và nested cross-validation cho model selection.
6. Phân biệt xác nhận giả thuyết đã định trước với phân tích khám phá sau khi xem dữ liệu.
7. So sánh mô hình trên cùng mẫu bằng phương pháp paired phù hợp.
8. Hiểu vì sao nhiều seed, fold hoặc lần random split không tự động trở thành các quan sát độc lập.
9. Báo cáo effect size, confidence interval và ý nghĩa thực tiễn bên cạnh p-value.
10. Xây dựng quy trình đánh giá có kiểm soát để giảm nguy cơ chọn mô hình tốt chỉ do may mắn.

Bài thuộc chương **Kiểm định và chia tập** của module **AI_MACHINE_LEARNING**. Khi thử nhiều giả thuyết hoặc huấn luyện hàng chục mô hình, sớm muộn cũng có một kết quả trông nổi bật chỉ vì nhiễu lấy mẫu. Nếu chọn kết quả tốt nhất rồi báo cáo như thể đó là một giả thuyết duy nhất được kiểm tra từ đầu, ta có thể đánh giá quá cao bằng chứng. Bài này trình bày cách kiểm soát multiple comparisons và thiết kế quy trình chọn mô hình để kết quả cuối có thể tin cậy hơn.

## 1. Multiple comparisons là gì?

Multiple comparisons (so sánh nhiều lần) xuất hiện khi ta thực hiện nhiều phép kiểm định hoặc nhiều phép lựa chọn dựa trên cùng một tập dữ liệu.

Ví dụ:

- Kiểm định 20 feature để tìm feature liên quan đến nhãn.
- So sánh 8 mô hình trên cùng một test set.
- Thử 100 cấu hình hyperparameter rồi chọn cấu hình có validation score cao nhất.
- Đánh giá 5 metric và chỉ báo cáo metric có kết quả thuận lợi.
- Chạy nhiều random seeds, nhiều split hoặc nhiều nhóm con rồi chỉ chọn lần có kết quả đẹp.

Mỗi phép kiểm định riêng lẻ có thể có mức lỗi loại I là \(\alpha\). Khi thực hiện nhiều phép kiểm định, xác suất có ít nhất một kết quả dương tính giả tăng lên.

### Ví dụ trực giác

Giả sử 20 giả thuyết đều không có hiệu ứng thật và mỗi phép kiểm định dùng mức ý nghĩa 0,05. Ngay cả khi mọi giả thuyết đều là null, một số phép kiểm định vẫn có thể cho p-value nhỏ hơn 0,05 chỉ do ngẫu nhiên.

Nếu ta chỉ công bố phép kiểm định có p-value nhỏ nhất, người đọc có thể tưởng đó là một giả thuyết được xác định trước, trong khi thực tế đó là kết quả được chọn từ nhiều lần thử.

## 2. Family-wise error rate

Family-wise error rate (FWER) là xác suất mắc ít nhất một lỗi loại I trong một họ kiểm định:

\[
FWER=P(\text{có ít nhất một false positive trong family}).
\]

Nếu thực hiện \(m\) phép kiểm định độc lập, mỗi phép có mức lỗi loại I \(\alpha\), xác suất không mắc lỗi loại I nào là:

\[
P(\text{không false positive})=(1-\alpha)^m.
\]

Do đó:

\[
\boxed{FWER=1-(1-\alpha)^m.}
\]

Với \(\alpha=0,05\) và \(m=20\):

\[
FWER=1-0,95^{20}\approx0,642.
\]

Tức là xác suất có ít nhất một false positive xấp xỉ 64,2% nếu các phép kiểm định độc lập và mọi null đều đúng.

Khi các phép kiểm định phụ thuộc nhau, công thức trên không còn chính xác. Tuy nhiên, nguy cơ tích lũy false positive vẫn là lý do cần xem xét multiple testing.

### Khi nào kiểm soát FWER?

FWER phù hợp khi chỉ một false positive cũng có chi phí lớn, ví dụ:

- Một quyết định y tế hoặc an toàn quan trọng.
- Một kết luận khoa học mang tính xác nhận.
- Một danh sách rất ngắn các giả thuyết quan trọng cần kiểm soát nghiêm ngặt.

## 3. False discovery rate

False discovery rate (FDR) kiểm soát tỷ lệ kỳ vọng các phát hiện sai trong số những giả thuyết bị bác bỏ.

Gọi:

- \(V\): số false positives.
- \(R\): tổng số giả thuyết bị bác bỏ.

FDR được định nghĩa:

\[
\boxed{
FDR=E\left[\frac{V}{\max(R,1)}\right].
}
\]

Nếu không có giả thuyết nào bị bác bỏ, tỷ lệ false discovery được quy ước bằng 0.

Khác với FWER, FDR không cố gắng bảo đảm xác suất xuất hiện bất kỳ false positive nào là thấp. Nó kiểm soát tỷ lệ false discovery kỳ vọng trong tập kết quả được tuyên bố có ý nghĩa.

### Ví dụ trực giác

Nếu một nghiên cứu khám phá chọn ra 100 feature có liên quan, FDR 5% có nghĩa tỷ lệ false discovery kỳ vọng được kiểm soát ở mức 5% theo điều kiện của phương pháp. Nó không bảo đảm chính xác 5 feature trong danh sách hiện tại là sai.

### Khi nào dùng FDR?

FDR thường phù hợp với:

- Sàng lọc hàng nghìn feature.
- Phân tích gene hoặc tín hiệu có nhiều phép kiểm định.
- Khám phá nhóm biến có khả năng liên quan.
- Các bài toán ưu tiên tìm nhiều ứng viên, chấp nhận một tỷ lệ phát hiện sai được kiểm soát.

## 4. p-value thô và p-value đã hiệu chỉnh

P-value thô của một phép kiểm định được tính theo giả thuyết và mô hình kiểm định riêng. Khi có nhiều phép kiểm định, ta có thể điều chỉnh p-value hoặc ngưỡng quyết định để kiểm soát lỗi tổng thể.

P-value đã hiệu chỉnh không phải xác suất giả thuyết null đúng. Nó là đại lượng được điều chỉnh theo quy trình multiple testing.

Một bảng kết quả nên phân biệt:

| Trường | Ý nghĩa |
|---|---|
| p-value | Kết quả kiểm định chưa hiệu chỉnh |
| adjusted p-value | P-value sau điều chỉnh theo phương pháp đã chọn |
| alpha | Mức lỗi hoặc ngưỡng ý nghĩa được đặt trước |
| effect size | Độ lớn của khác biệt hoặc mối liên hệ |
| confidence interval | Khoảng giá trị tương thích với dữ liệu và mô hình suy luận |

Không nên chỉ báo adjusted p-value mà bỏ tên phương pháp hiệu chỉnh và số phép kiểm định trong family.

## 5. Bonferroni correction

Bonferroni là cách đơn giản để kiểm soát FWER. Nếu có \(m\) phép kiểm định và muốn FWER không vượt \(\alpha\), dùng ngưỡng cho từng phép:

\[
\boxed{\alpha_{per-test}=\frac{\alpha}{m}.}
\]

Hoặc tính adjusted p-value:

\[
\boxed{p_{adj}=\min(mp,1).}
\]

### Ví dụ

Có 20 phép kiểm định và mức FWER mong muốn là 0,05:

\[
\alpha_{per-test}=0,05/20=0,0025.
\]

Một phép kiểm định có p-value 0,0018 sẽ vượt qua ngưỡng Bonferroni; p-value 0,01 thì không.

### Ưu điểm

- Dễ giải thích và dễ triển khai.
- Kiểm soát FWER dưới mọi cấu trúc phụ thuộc giữa các kiểm định nếu từng p-value hợp lệ.
- Phù hợp khi số kiểm định không quá lớn hoặc cần kiểm soát nghiêm.

### Hạn chế

- Có thể bảo thủ khi số kiểm định lớn.
- Giảm statistical power, làm tăng nguy cơ bỏ sót hiệu ứng thật.
- Các phép kiểm định tương quan mạnh vẫn bị tính vào số lượng \(m\), dù thông tin có phần trùng lặp.

Bonferroni nên được chọn theo mục tiêu kiểm soát lỗi, không phải vì nó luôn là phương pháp tốt nhất.

## 6. Holm correction

Holm (Holm–Bonferroni) là phương pháp step-down để kiểm soát FWER, thường mạnh hơn Bonferroni đơn giản.

Quy trình:

1. Sắp xếp p-value tăng dần:

\[
p_{(1)}\le p_{(2)}\le\cdots\le p_{(m)}.
\]

2. So sánh lần lượt:

\[
p_{(i)}\le\frac{\alpha}{m-i+1}.
\]

3. Tiếp tục bác bỏ từ p-value nhỏ nhất cho đến lần đầu không đạt ngưỡng. Tại lần đầu không đạt, dừng và không bác bỏ các giả thuyết còn lại.

### Ví dụ

Với \(m=4\), \(\alpha=0,05\), các p-value đã sắp xếp:

\[
[0,004;\ 0,012;\ 0,021;\ 0,040].
\]

Các ngưỡng:

- Bước 1: \(0,05/4=0,0125\). P-value 0,004 đạt.
- Bước 2: \(0,05/3\approx0,0167\). P-value 0,012 đạt.
- Bước 3: \(0,05/2=0,025\). P-value 0,021 đạt.
- Bước 4: \(0,05\). P-value 0,040 đạt.

Cả bốn giả thuyết đều bị bác bỏ theo quy trình Holm.

Nếu một bước không đạt ngưỡng, quy trình dừng; không được tiếp tục kiểm tra các p-value lớn hơn như thể chúng độc lập với bước trước.

## 7. Benjamini–Hochberg để kiểm soát FDR

Benjamini–Hochberg (BH) là phương pháp step-up kiểm soát FDR trong điều kiện độc lập hoặc một số dạng phụ thuộc dương phù hợp.

Quy trình:

1. Sắp xếp p-value tăng dần:

\[
p_{(1)}\le\cdots\le p_{(m)}.
\]

2. Với mức FDR mục tiêu \(q\), tìm chỉ số lớn nhất \(k\) thỏa:

\[
\boxed{p_{(k)}\le\frac{k}{m}q.}
\]

3. Bác bỏ các giả thuyết từ hạng 1 đến hạng \(k\).

### Ví dụ

Có 5 p-value đã sắp xếp:

\[
[0,001;\ 0,009;\ 0,018;\ 0,031;\ 0,20].
\]

Chọn \(q=0,05\). Các ngưỡng BH:

| Hạng \(i\) | P-value | Ngưỡng \(iq/m\) |
|---:|---:|---:|
| 1 | 0,001 | 0,010 |
| 2 | 0,009 | 0,020 |
| 3 | 0,018 | 0,030 |
| 4 | 0,031 | 0,040 |
| 5 | 0,200 | 0,050 |

Hạng lớn nhất đạt điều kiện là \(k=4\), nên bác bỏ bốn giả thuyết đầu.

### BH không phải FWER

BH kiểm soát FDR chứ không bảo đảm xác suất có ít nhất một false positive dưới 5%. Không nên diễn giải hai mục tiêu này thay thế cho nhau.

## 8. Benjamini–Yekutieli và phụ thuộc

BH có bảo đảm FDR dưới độc lập và một số cấu trúc phụ thuộc dương. Nếu cấu trúc phụ thuộc tùy ý, có thể cân nhắc Benjamini–Yekutieli (BY), với ngưỡng:

\[
p_{(i)}\le
\frac{i}{m}\frac{q}{H_m},
\qquad
H_m=\sum_{j=1}^{m}\frac{1}{j}.
\]

BY thường bảo thủ hơn BH, đặc biệt khi số kiểm định lớn.

Không phải cứ có tương quan là phải dùng BY. Cần hiểu thiết kế kiểm định, cấu trúc phụ thuộc và điều kiện của phương pháp. Với dữ liệu có nhóm hoặc chuỗi thời gian, đôi khi vấn đề cốt lõi là mô hình thống kê và cách lấy mẫu không hợp lệ; hiệu chỉnh p-value không tự sửa được giả định độc lập bị vi phạm.

## 9. So sánh các phương pháp hiệu chỉnh

| Phương pháp | Mục tiêu | Đặc điểm |
|---|---|---|
| Bonferroni | FWER | Đơn giản, thường bảo thủ |
| Holm | FWER | Step-down, thường mạnh hơn Bonferroni |
| Benjamini–Hochberg | FDR | Tìm nhiều phát hiện hơn khi sàng lọc |
| Benjamini–Yekutieli | FDR | Kiểm soát trong cấu trúc phụ thuộc rộng hơn, thường bảo thủ |

Chọn phương pháp dựa trên hậu quả false positive và mục tiêu nghiên cứu. Không chọn phương pháp sau khi xem kết quả chỉ để có thêm p-value dưới ngưỡng.

## 10. Selection bias và winner's curse

Selection bias xuất hiện khi kết quả được chọn dựa trên cùng dữ liệu dùng để ước lượng chất lượng.

Giả sử ta thử \(m\) mô hình có chất lượng thật tương đương. Điểm validation quan sát được:

\[
\hat S_j=S_j+\epsilon_j,
\]

trong đó \(S_j\) là chất lượng thật và \(\epsilon_j\) là nhiễu ước lượng.

Nếu chọn mô hình có điểm lớn nhất:

\[
\hat S_{best}=\max_j\hat S_j,
\]

thì nhiễu của mô hình được chọn có xu hướng dương. Vì thế, điểm validation của winner thường lạc quan hơn chất lượng thật. Hiện tượng này thường được gọi là winner's curse.

### Ví dụ

Thử 50 cấu hình gần như tương đương trên một validation set nhỏ. Một cấu hình có thể đạt F1 cao hơn các cấu hình còn lại chỉ do validation chứa một số mẫu thuận lợi. Nếu triển khai, lợi thế đó có thể biến mất.

### Càng thử nhiều, winner càng dễ được lợi từ nhiễu

Khi số cấu hình tăng, cơ hội tìm thấy một điểm số tình cờ cao cũng tăng. Tăng số lần thử mà không tăng dữ liệu độc lập hoặc không có quy trình xác nhận sẽ làm selection bias nặng hơn.

## 11. Model selection cũng là multiple comparisons

Multiple comparisons không chỉ xuất hiện trong kiểm định p-value. Chọn mô hình tốt nhất trong một cuộc tìm kiếm hyperparameter cũng là một quá trình lựa chọn thích nghi.

Ví dụ, thử:

- 10 thuật toán.
- 20 bộ hyperparameter cho mỗi thuật toán.
- 5 cách preprocessing.
- 3 feature sets.

Tổng cộng có thể có hàng nghìn cấu hình. Nếu tất cả được đánh giá trên cùng validation set, score tốt nhất sẽ bị lạc quan do selection.

Không thể đơn giản lấy số cấu hình rồi Bonferroni-adjust validation scores để có một ước lượng tổng quát hóa đáng tin. Model selection cần thiết kế đánh giá riêng, thường dùng nested cross-validation và một test set holdout.

## 12. Train, validation và test có vai trò khác nhau

### Training set

Dùng để fit tham số mô hình, preprocessing và các thành phần học được từ dữ liệu.

### Validation set

Dùng để:

- Chọn hyperparameter.
- Chọn feature hoặc pipeline.
- Chọn checkpoint.
- Chọn threshold.
- Chọn mô hình trong quá trình phát triển.

Vì được xem nhiều lần và tác động đến quyết định, validation set dần trở thành một phần của quá trình phát triển. Score trên validation không còn là ước lượng hoàn toàn độc lập sau nhiều lần thử.

### Test set

Test set được giữ riêng để ước lượng hiệu suất cuối cùng sau khi đã khóa:

- Model family.
- Hyperparameter.
- Preprocessing.
- Feature selection.
- Decision threshold.
- Quy tắc chọn checkpoint.

Nếu dùng test để điều chỉnh bất kỳ quyết định nào, test đã trở thành validation. Cần một test holdout mới hoặc một thiết kế đánh giá độc lập khác.

## 13. Nested cross-validation

Nested cross-validation (nested CV) dùng hai vòng chia dữ liệu:

- Inner CV: chọn hyperparameter hoặc pipeline.
- Outer CV: ước lượng hiệu suất của quy trình chọn mô hình trên dữ liệu chưa dùng trong inner search.

Quy trình ở mỗi outer fold:

1. Chia dữ liệu thành outer-train và outer-test.
2. Chỉ dùng outer-train cho inner CV.
3. Inner CV chọn cấu hình tốt nhất.
4. Fit cấu hình được chọn trên toàn bộ outer-train.
5. Đánh giá một lần trên outer-test.
6. Lặp lại cho các outer folds.

Điểm outer-test ước lượng hiệu suất của cả quy trình lựa chọn mô hình, không chỉ một cấu hình cố định.

### Ưu điểm

- Giảm selection bias do hyperparameter tuning.
- Mỗi outer fold được giữ ngoài quá trình chọn cấu hình tương ứng.
- Phù hợp khi dữ liệu không đủ lớn để giữ riêng một validation set lớn.

### Hạn chế

- Chi phí tính toán cao.
- Cần chọn splitter phù hợp với cấu trúc dữ liệu.
- Kết quả vẫn có độ bất định do dữ liệu và cách chia fold.
- Không thay thế test holdout độc lập nếu dự án có đủ dữ liệu và cần một lần đánh giá cuối.

Với dữ liệu thời gian, group hoặc không gian, cả inner và outer splitter phải phản ánh đúng mục tiêu triển khai. Random KFold không tự động hợp lệ cho mọi bài toán.

## 14. Không được chọn mô hình bằng outer test

Trong nested CV, outer test dùng để đánh giá quy trình lựa chọn, không được dùng để:

- Chọn hyperparameter.
- Chọn feature.
- Chọn threshold.
- Chọn loại mô hình sau khi xem outer scores.

Nếu xem kết quả của tất cả outer folds rồi chọn mô hình có điểm trung bình cao nhất để báo như kết quả xác nhận, ta lại tạo thêm một tầng selection bias. Khi so sánh nhiều model families, cần xác định trước phạm vi so sánh và dùng một test holdout độc lập hoặc thiết kế thống kê phù hợp.

## 15. Paired comparison trên cùng mẫu

Khi so sánh hai mô hình trên cùng test examples, kết quả có cấu trúc paired: mỗi mẫu có dự đoán của cả A và B.

Không nên coi score của hai mô hình như hai mẫu độc lập nếu chúng được tính trên cùng các quan sát.

### Paired bootstrap

1. Lấy mẫu có hoàn lại các test units.
2. Dùng cùng chỉ số mẫu bootstrap cho cả model A và model B.
3. Tính metric của từng mô hình.
4. Lấy hiệu số metric \(S_A-S_B\).
5. Lặp lại để tạo phân phối bootstrap của chênh lệch.

Nếu khoảng tin cậy của hiệu số nằm hoàn toàn trên 0, dữ liệu cung cấp bằng chứng rằng A có metric cao hơn B theo protocol bootstrap đó. Tuy nhiên, cần xét độ lớn hiệu ứng và tính đại diện của test set.

Nếu dữ liệu có nhiều bản ghi trên cùng entity, phải bootstrap theo entity. Với chuỗi thời gian, có thể cần block bootstrap để giữ cấu trúc phụ thuộc.

### McNemar test cho phân loại

Với hai classifier trên cùng mẫu phân loại, McNemar test tập trung vào các trường hợp hai mô hình bất đồng:

- \(b\): A đúng, B sai.
- \(c\): A sai, B đúng.

Nếu \(b\) và \(c\) khác nhau đáng kể, có bằng chứng về khác biệt error rate có điều kiện trên các mẫu bất đồng. McNemar không trực tiếp so sánh mọi metric như macro F1 hoặc AUC.

## 16. Nhiều metric và nhiều subgroup

Một nhóm có thể đánh giá cùng mô hình bằng accuracy, precision, recall, F1, AUC, log loss và calibration. Nếu sau đó chỉ báo metric có lợi nhất, đó cũng là một hình thức chọn kết quả.

Tương tự, nếu thử nhiều subgroup:

- Theo độ tuổi.
- Theo vùng.
- Theo thiết bị.
- Theo loại khách hàng.
- Theo thời gian.

thì xác suất tìm thấy một subgroup có kết quả cực đoan do ngẫu nhiên cũng tăng.

### Cách kiểm soát

- Chọn primary metric trước khi đánh giá.
- Xác định subgroup quan trọng theo mục tiêu và rủi ro.
- Ghi rõ metric nào là confirmatory, metric nào là exploratory.
- Dùng hiệu chỉnh multiple testing khi đưa ra nhiều kết luận xác nhận.
- Báo cả số lượng phép kiểm định và toàn bộ kết quả liên quan.

Không nên che giấu subgroup có kết quả xấu chỉ vì metric tổng thể tốt.

## 17. Repeated holdout và repeated cross-validation

Chạy nhiều random splits có thể giúp xem độ nhạy với cách chia dữ liệu. Tuy nhiên, các lần split thường dùng lại nhiều quan sát nên score không độc lập hoàn toàn.

Điều này có nghĩa:

- Không thể mặc định số lần split là số quan sát độc lập để tính standard error như mẫu IID.
- Không nên dùng t-test đơn giản trên scores của các folds mà bỏ qua sự phụ thuộc do tập train chồng lấp.
- Repeated CV hữu ích để mô tả độ nhạy, nhưng cách suy luận thống kê cần tính đến thiết kế.

Nếu mục tiêu là ước lượng hiệu suất của quy trình model selection, nested CV phù hợp hơn việc chọn cấu hình tốt nhất từ repeated CV rồi báo score của chính cấu hình đó trên cùng các folds.

## 18. P-hacking và researcher degrees of freedom

P-hacking là việc thử nhiều lựa chọn phân tích rồi chỉ báo cáo kết quả tạo ra p-value thuận lợi, trong khi không minh bạch toàn bộ quá trình thử.

Các hành vi thường gặp:

- Thử nhiều cách lọc dữ liệu rồi giữ cách có ý nghĩa thống kê.
- Thử nhiều metric hoặc subgroup rồi chỉ công bố kết quả tốt.
- Dừng thu thập dữ liệu khi p-value vừa nhỏ hơn ngưỡng.
- Loại bỏ quan sát sau khi xem chúng làm kết quả xấu đi.
- Thay đổi giả thuyết sau khi biết kết quả nhưng vẫn trình bày như giả thuyết định trước.
- Thử nhiều seed và chỉ công bố seed tốt nhất.

### HARKing

HARKing là đặt giả thuyết sau khi đã biết kết quả rồi trình bày như thể giả thuyết được đặt ra trước khi phân tích.

Phân tích khám phá vẫn có giá trị. Vấn đề nằm ở việc không phân biệt khám phá với xác nhận.

## 19. Preregistration và analysis plan

Preregistration hoặc analysis plan ghi trước các quyết định quan trọng:

- Primary hypothesis.
- Primary metric.
- Population và tiêu chí đưa mẫu vào/loại mẫu.
- Sample size hoặc stopping rule.
- Statistical test.
- Multiple-comparison family và phương pháp hiệu chỉnh.
- Subgroup đã định trước.
- Cách xử lý missing data và outlier.
- Quy tắc chọn model/checkpoint.

Không phải mọi dự án ML đều cần đăng ký công khai. Nhưng ghi lại quyết định trước khi xem test outcomes giúp giảm việc thay đổi phân tích theo kết quả.

Nếu có thay đổi sau đó, hãy ghi rõ thay đổi, lý do và phân tích nào là exploratory.

## 20. Sequential testing và xem kết quả nhiều lần

Nếu kiểm tra p-value sau mỗi batch dữ liệu rồi dừng ngay khi \(p<0,05\), xác suất false positive có thể cao hơn mức 0,05 của một phép kiểm định cố định.

Đây là vấn đề optional stopping.

Các hướng xử lý:

- Đặt sample size và stopping rule trước.
- Dùng alpha-spending hoặc group sequential design khi cần phân tích giữa kỳ.
- Dùng confidence sequence hoặc phương pháp anytime-valid phù hợp khi giám sát liên tục.
- Tách giai đoạn khám phá và xác nhận.

Không nên áp dụng Bonferroni một cách máy móc cho mọi lần xem nếu cấu trúc kiểm định có thiết kế tuần tự riêng; hãy dùng phương pháp được xây dựng cho sequential inference.

## 21. Statistical significance và practical significance

P-value nhỏ không đồng nghĩa hiệu ứng lớn hoặc có giá trị thực tiễn.

Ví dụ, với hàng triệu mẫu, chênh lệch accuracy 0,1 điểm phần trăm có thể cho p-value rất nhỏ nhưng không đáng để tăng chi phí triển khai.

Ngược lại, một cải thiện có ý nghĩa thực tiễn nhưng khoảng tin cậy rộng có thể chưa đủ bằng chứng thống kê.

Nên báo:

- Effect size: chênh lệch metric hoặc độ lớn tác động.
- Confidence interval của effect.
- P-value và phương pháp kiểm định.
- Chi phí triển khai và mức cải thiện tối thiểu có ý nghĩa.

Trước khi phân tích, có thể xác định minimum practically important difference, tức mức cải thiện nhỏ nhất đủ tạo khác biệt trong quyết định.

## 22. Ví dụ Python: hiệu chỉnh nhiều p-value

Ví dụ dùng statsmodels để tính Bonferroni, Holm và Benjamini–Hochberg. P-value đầu vào phải đến từ các phép kiểm định hợp lệ; hiệu chỉnh không sửa được sai mô hình hoặc vi phạm giả định kiểm định.

~~~python
import numpy as np
from statsmodels.stats.multitest import multipletests

p_values = np.array([
    0.001,
    0.009,
    0.018,
    0.031,
    0.200,
])

alpha = 0.05

methods = {
    "bonferroni": "bonferroni",
    "holm": "holm",
    "benjamini_hochberg": "fdr_bh",
    "benjamini_yekutieli": "fdr_by",
}

for name, method in methods.items():
    reject, adjusted, _, _ = multipletests(
        p_values,
        alpha=alpha,
        method=method,
    )
    print(name)
    print("  reject:", reject)
    print("  adjusted p-values:", adjusted)
~~~

Diễn giải:

- Bonferroni và Holm kiểm soát FWER.
- BH kiểm soát FDR theo các điều kiện phụ thuộc phù hợp.
- BY kiểm soát FDR dưới cấu trúc phụ thuộc tổng quát hơn nhưng thường bảo thủ.
- Cần xác định family kiểm định trước khi gọi hàm.

## 23. Ví dụ Python: nested cross-validation cho model selection

Ví dụ dùng pipeline để scaling được fit bên trong mỗi fold, và GridSearchCV được đặt trong outer cross-validation. Outer scores đánh giá quy trình chọn cấu hình.

~~~python
from sklearn.datasets import load_breast_cancer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    cross_validate,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_breast_cancer(return_X_y=True)

pipeline = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=3000),
)

param_grid = {
    "logisticregression__C": [0.01, 0.1, 1.0, 10.0],
    "logisticregression__class_weight": [None, "balanced"],
}

inner_cv = StratifiedKFold(
    n_splits=4,
    shuffle=True,
    random_state=11,
)
outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=29,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=inner_cv,
    refit=True,
)

outer_results = cross_validate(
    search,
    X,
    y,
    cv=outer_cv,
    scoring={
        "auc": "roc_auc",
        "accuracy": "accuracy",
    },
    return_estimator=True,
)

print("Outer AUC:", outer_results["test_auc"])
print("Mean outer AUC:", outer_results["test_auc"].mean())
print("Outer accuracy:", outer_results["test_accuracy"])

for fold, fitted_search in enumerate(outer_results["estimator"]):
    print(
        "Fold", fold,
        "selected params:", fitted_search.best_params_,
    )
~~~

Trong mỗi outer fold, GridSearchCV chỉ thấy phần dữ liệu outer-train. Outer-test không tham gia chọn hyperparameter. Ví dụ này minh họa IID classification; nếu dữ liệu có thời gian hoặc group, cần thay cả inner và outer splitter bằng cách chia phù hợp.

## 24. Ví dụ Python: paired bootstrap để so sánh hai mô hình

Giả sử hai mô hình dự đoán trên cùng một test set độc lập với quá trình phát triển. Bootstrap dùng cùng chỉ số mẫu cho hai mô hình để giữ cấu trúc paired.

~~~python
import numpy as np
from sklearn.metrics import f1_score

def paired_bootstrap_f1(
    y_true,
    pred_a,
    pred_b,
    n_bootstrap=5000,
    random_state=0,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)

    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("All arrays must have equal length.")
    if len(y_true) == 0:
        raise ValueError("Test data must not be empty.")

    rng = np.random.default_rng(random_state)
    n = len(y_true)
    differences = np.empty(n_bootstrap, dtype=float)

    for index in range(n_bootstrap):
        sample_index = rng.integers(0, n, size=n)
        score_a = f1_score(
            y_true[sample_index],
            pred_a[sample_index],
            average="macro",
            zero_division=0,
        )
        score_b = f1_score(
            y_true[sample_index],
            pred_b[sample_index],
            average="macro",
            zero_division=0,
        )
        differences[index] = score_a - score_b

    lower, upper = np.quantile(differences, [0.025, 0.975])
    return {
        "observed_difference": (
            f1_score(y_true, pred_a, average="macro", zero_division=0)
            - f1_score(y_true, pred_b, average="macro", zero_division=0)
        ),
        "bootstrap_ci_95": (float(lower), float(upper)),
    }
~~~

Đây là bootstrap theo từng test row, phù hợp khi các test rows độc lập. Nếu nhiều hàng thuộc cùng khách hàng, bệnh nhân hoặc thiết bị, cần resample theo group. Nếu là chuỗi thời gian phụ thuộc, cân nhắc block bootstrap. Khoảng bootstrap không tự xử lý selection bias nếu test set đã bị dùng nhiều lần để chọn mô hình.

## 25. Quy trình kiểm soát multiple comparisons trong dự án ML

Một quy trình thực tế:

1. Xác định mục tiêu và primary metric.
2. Ghi trước giả thuyết xác nhận và các phân tích khám phá.
3. Xác định family của các phép kiểm định.
4. Chọn FWER hoặc FDR theo hậu quả false positive.
5. Tách train, validation và test theo cấu trúc dữ liệu.
6. Dùng nested CV hoặc validation nội bộ cho hyperparameter search.
7. Không xem test để chọn mô hình, threshold hoặc checkpoint.
8. So sánh mô hình bằng dữ liệu paired khi cùng test units.
9. Báo effect size, CI, số lần thử và toàn bộ metric quan trọng.
10. Khóa lựa chọn rồi đánh giá trên test holdout.
11. Nếu test bị dùng lại để ra quyết định, tạo bộ xác nhận độc lập mới hoặc mô tả kết quả là exploratory.

## 26. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Thực hiện nhiều test nhưng giữ alpha 0,05 cho từng test | FWER tăng theo số phép kiểm định | Chọn phương pháp FWER/FDR phù hợp |
| Dùng FDR như thể là FWER | Diễn giải sai mức kiểm soát lỗi | Nêu rõ mục tiêu và phương pháp |
| Chọn correction sau khi xem p-value | Tạo thêm researcher degrees of freedom | Xác định family và correction trước |
| Chỉ báo p-value nhỏ nhất | Che giấu số phép thử và selection | Báo toàn bộ kết quả liên quan |
| Chọn cấu hình tốt nhất trên validation rồi báo score đó là test performance | Validation bị overfit qua model selection | Dùng test holdout hoặc nested CV |
| Dùng outer test để chọn model family | Tạo selection bias ở tầng ngoài | Giữ outer test chỉ để đánh giá quy trình đã định |
| Xem nhiều seed là nhiều mẫu dữ liệu độc lập | Nhầm đơn vị suy luận | Tách biến động giữa runs và giữa test units |
| Dùng t-test trên CV folds như độc lập | Fold scores có phụ thuộc do train sets chồng lấp | Dùng thiết kế suy luận phù hợp và báo giới hạn |
| Chỉ báo metric thuận lợi | Multiple comparisons trên metric/subgroup | Định trước primary metric và công bố metric phụ |
| Dừng thu thập khi p-value vừa đạt ngưỡng | Optional stopping làm tăng false positive | Định trước stopping rule hoặc dùng sequential method |
| Không phân biệt khám phá và xác nhận | HARKing làm bằng chứng trông mạnh hơn | Ghi rõ exploratory/confirmatory |
| Chỉ báo mean, bỏ qua effect size | P-value không cho biết tác động thực tế | Báo effect size và confidence interval |
| Bootstrap từng hàng khi có group/time dependence | Khoảng bất định có thể quá hẹp | Cluster hoặc block bootstrap |
| Hiệu chỉnh p-value nhưng kiểm định sai giả định | Correction không sửa mô hình thống kê sai | Kiểm tra sampling, dependence và test assumptions |

## 27. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — FWER

Thực hiện 10 phép kiểm định độc lập, mỗi phép dùng \(\alpha=0,05\), và giả sử mọi null đều đúng.

1. Tính xác suất có ít nhất một false positive.
2. Vì sao con số này lớn hơn 0,05?

### Bài 2 — Bonferroni

Một nghiên cứu kiểm tra 25 feature và muốn FWER không vượt 0,05.

1. Ngưỡng p-value cho từng phép kiểm định là bao nhiêu?
2. P-value 0,0015 có vượt ngưỡng không?

### Bài 3 — Chọn FWER hay FDR

Một nhóm sàng lọc 5.000 gene để tìm ứng viên cho nghiên cứu tiếp theo. Họ chấp nhận một tỷ lệ phát hiện sai nhỏ được kiểm soát.

Nên cân nhắc FWER hay FDR? Vì sao?

### Bài 4 — Winner's curse

Một nhóm thử 100 hyperparameter trên cùng validation set và chọn cấu hình có F1 cao nhất.

1. Vì sao score được chọn có xu hướng lạc quan?
2. Thiết kế nào giúp ước lượng hiệu suất của quy trình lựa chọn?

### Bài 5 — Paired comparison

Hai mô hình được đánh giá trên cùng 500 test examples. Vì sao bootstrap cần lấy cùng chỉ số mẫu cho cả hai mô hình? Nếu 500 dòng thuộc 50 khách hàng, cần thay đổi gì?

### Bài 6 — Test set reuse

Một nhóm liên tục kiểm tra test score sau mỗi lần sửa feature, rồi chọn phiên bản có test score cao nhất.

Vì sao kết quả cuối không còn là đánh giá độc lập? Cần làm gì để khôi phục một phép đánh giá xác nhận?

### Bài 7 — Statistical và practical significance

Một mô hình mới tăng accuracy từ 95,00% lên 95,08%, với p-value rất nhỏ trên tập test lớn. Cần thêm thông tin nào trước khi quyết định triển khai?

### Gợi ý tự đối chiếu

1. \(FWER=1-(1-0,05)^{10}=1-0,95^{10}\approx0,401\), tức khoảng 40,1%. Nhiều phép thử tạo nhiều cơ hội để một kết quả nhỏ xuất hiện do ngẫu nhiên.
2. Ngưỡng là \(0,05/25=0,002\). P-value 0,0015 nhỏ hơn ngưỡng nên vượt Bonferroni.
3. FDR thường phù hợp hơn cho sàng lọc khám phá quy mô lớn vì kiểm soát tỷ lệ false discovery kỳ vọng và có power cao hơn FWER trong nhiều tình huống.
4. Cấu hình tốt nhất được chọn vì có score quan sát cao nhất, nên nhiễu dương có xu hướng được chọn. Dùng nested CV hoặc validation cho search và test holdout độc lập cho đánh giá cuối.
5. Cùng bootstrap indices giữ cặp dự đoán trên cùng test units và giảm nhiễu do mẫu. Nếu nhiều dòng thuộc cùng khách hàng, resample khách hàng như cluster thay vì từng dòng.
6. Test đã ảnh hưởng đến lựa chọn feature nên bị biến thành validation. Cần khóa mô hình/quy trình rồi đánh giá trên test holdout mới chưa được xem, hoặc dùng thiết kế xác nhận độc lập.
7. Cần xem confidence interval của chênh lệch, số lỗi thay đổi, hiệu ứng theo subgroup, chi phí, latency và mức cải thiện tối thiểu có ý nghĩa thực tiễn.

## 28. Checklist kiểm soát multiple comparisons

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Hypotheses | Có xác định giả thuyết chính trước khi xem kết quả không? |
| Family | Các phép kiểm định nào thuộc cùng một family? |
| Error control | Mục tiêu là FWER hay FDR? |
| Correction | Bonferroni, Holm, BH hay BY có phù hợp giả định không? |
| Model search | Có ghi số cấu hình và metric đã thử không? |
| Data split | Train/validation/test có phản ánh cấu trúc dữ liệu không? |
| Nested CV | Hyperparameter selection có được tách khỏi outer evaluation không? |
| Test holdout | Test có bị dùng để chọn model/checkpoint/threshold không? |
| Pairing | So sánh trên cùng mẫu có giữ cấu trúc paired không? |
| Dependence | Bootstrap/test có tính đến group hoặc temporal dependence không? |
| Seeds | Có phân biệt training seeds và test units không? |
| Reporting | Có báo effect size, CI, p-value và số lần thử không? |
| Exploration | Kết quả khám phá có được gắn nhãn rõ không? |
| Stopping | Có stopping rule định trước cho phân tích tuần tự không? |
| Practical value | Cải thiện có đủ lớn để biện minh chi phí triển khai không? |

**Ghi nhớ:** Thử nhiều giả thuyết hoặc nhiều cấu hình làm tăng cơ hội chọn nhầm kết quả tốt do nhiễu. FWER kiểm soát xác suất có ít nhất một false positive; FDR kiểm soát tỷ lệ false discovery kỳ vọng. Bonferroni và Holm phù hợp với FWER; BH và BY phù hợp với FDR theo điều kiện tương ứng. Trong model selection, nested CV và test holdout độc lập giúp tách quá trình chọn khỏi đánh giá. Luôn báo số lần thử, effect size và confidence interval, đồng thời phân biệt phân tích khám phá với kết luận xác nhận.
