# Vì sao kết quả chưa có ý nghĩa thống kê vẫn có thể đi kèm tác động đáng kể?

Một thử nghiệm A/B cho thấy phiên bản B có tỷ lệ hoàn tất booking cao hơn A khoảng **2 điểm phần trăm**, nhưng p-value là0,12. Báo cáo tự động kết luận: “Không có khác biệt, B không hiệu quả”. Nhóm sản phẩm vì thế bỏ qua thay đổi. Tuy nhiên, với quy mô hàng trăm nghìn booking mỗi tháng, mức tăng2 điểm phần trăm có thể tương ứng với hàng nghìn booking bổ sung nếu hiệu ứng là thật và duy trì. Mẫu thử nghiệm lại quá nhỏ để ước lượng chính xác; khoảng tin cậy còn bao gồm cả tác động gần bằng0 lẫn mức tăng đủ lớn để có giá trị kinh doanh.

Đây là một sai lầm phân tích phổ biến: **đồng nhất “chưa đủ bằng chứng để bác bỏ giả thuyết không” với “đã chứng minh không có tác động”**. Một kết quả không đạt ngưỡng ý nghĩa thống kê có thể phản ánh hiệu ứng nhỏ, dữ liệu nhiễu, mẫu chưa đủ lớn, thiết kế thiếu power hoặc khoảng ước lượng quá rộng. Ngược lại, một kết quả có ý nghĩa thống kê có thể có effect size rất nhỏ, không đáng để thay đổi sản phẩm hoặc quy trình.

Cần tách ba câu hỏi: **tác động ước lượng lớn bao nhiêu, mức bất định của ước lượng ra sao, và tác động đó có đủ quan trọng để thay đổi quyết định hay không**. P-value chỉ trả lời một câu hỏi hẹp về dữ liệu dưới giả thuyết và mô hình đã chọn; nó không tự trả lời hai câu hỏi còn lại.

Bài **“Vì sao kết quả chưa có ý nghĩa thống kê vẫn có thể đi kèm tác động đáng kể?”** thuộc chương **Sai lầm thường gặp** của học phần **DATA_ANALYTICS**. Học phần chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này giúp người học phân biệt ý nghĩa thống kê với ý nghĩa thực tiễn, đọc effect size và confidence interval, hiểu power và sample size, xác định ngưỡng tác động có giá trị kinh doanh, tránh các kết luận sai từ p-value, và chọn quyết định phù hợp với rủi ro.

**Tất cả tên sản phẩm, chỉ số, số liệu, kết quả thử nghiệm và tình huống trong bài là ví dụ hư cấu phục vụ học tập.** Chúng không phải dữ liệu, kết quả hay khuyến nghị thực tế của Rental App. Mỗi case độc lập được ghi rõ và không cộng dồn với case khác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao “không có ý nghĩa thống kê” không đồng nghĩa “không có tác động”.
2. Phân biệt statistical significance, practical significance và business significance.
3. Diễn giải đúng p-value và không xem p-value là xác suất giả thuyết không đúng.
4. Đọc effect size theo đơn vị kinh doanh, không chỉ theo standardized units.
5. Dùng confidence interval để mô tả cả hướng, độ lớn và độ chính xác của hiệu ứng.
6. Nhận diện trường hợp khoảng tin cậy bao gồm cả tác động có ý nghĩa và không có ý nghĩa.
7. Giải thích mối liên hệ giữa sample size, variance, standard error, power và minimum detectable effect.
8. Phân biệt failure to reject với evidence of absence.
9. Xác định trước ngưỡng tác động tối thiểu có giá trị thực tiễn.
10. Phân biệt superiority, equivalence và non-inferiority testing.
11. Xem xét guardrail metrics, chi phí triển khai và rủi ro khi ra quyết định.
12. Tránh kết luận dựa trên một p-value đơn lẻ hoặc nhiều lần nhìn dữ liệu.
13. Hiểu ảnh hưởng của multiple testing, optional stopping và subgroup analysis.
14. Sử dụng Python để ước lượng difference, confidence interval và power ở mức cơ bản.
15. Viết kết luận thử nghiệm phản ánh đúng bằng chứng và giới hạn.
16. Hoàn thành bài tập và tự đối chiếu đáp án.

## 2. Ba khái niệm không được đánh đồng

### 2.1. Ý nghĩa thống kê (statistical significance)

Ý nghĩa thống kê mô tả mức độ tương thích của dữ liệu với giả thuyết không và mô hình kiểm định đã chọn. Trong kiểm định frequentist, p-value là xác suất quan sát được thống kê kiểm định ít nhất cực đoan như dữ liệu thực tế, **giả sử H0 và các giả định của mô hình là đúng**.

Nếu p-value nhỏ hơn mức alpha đã định trước, analyst có thể bác bỏ H0 theo quy tắc kiểm định. Điều này không có nghĩa xác suất H0 đúng bằng p-value, cũng không nói trực tiếp effect có lớn hay đáng giá hay không.

### 2.2. Ý nghĩa thực tiễn (practical significance)

Ý nghĩa thực tiễn hỏi mức thay đổi có đủ lớn để quan trọng trong bối cảnh sử dụng hay không. Ví dụ:
- Tỷ lệ booking completion tăng0,05 điểm phần trăm có thể quá nhỏ so với chi phí phát triển.
- Thời gian xử lý giảm30 giây có thể rất quan trọng nếu hàng triệu lượt xử lý xảy ra mỗi tháng.
- Một tỷ lệ lỗi giảm0,2 điểm phần trăm có thể quan trọng nếu lỗi gây tổn thất lớn hoặc rủi ro an toàn.

Ngưỡng thực tiễn phải dựa trên tác động, chi phí, quy mô, trải nghiệm, rủi ro và mục tiêu của quyết định. Không có một ngưỡng pp dùng chung cho mọi metric.

### 2.3. Ý nghĩa kinh doanh (business significance)

Ý nghĩa kinh doanh kết nối effect với kết quả và quyết định của tổ chức:
- Giá trị tăng thêm hoặc chi phí tiết kiệm.
- Chi phí triển khai, vận hành và bảo trì.
- Tác động đến retention, satisfaction, trust hoặc chất lượng.
- Rủi ro với các nhóm người dùng khác nhau.
- Tính bền vững của hiệu ứng và khả năng mở rộng.
- Tác động lên guardrail metrics.

Một effect có thể có ý nghĩa thực tiễn nhưng chưa đủ chắc chắn để triển khai toàn bộ. Khi đó quyết định có thể là tiếp tục thu thập dữ liệu, chạy thử ở phạm vi nhỏ, hoặc chọn một hành động có thể đảo ngược.

### 2.4. Bảng so sánh

| Khái niệm | Câu hỏi | Bằng chứng thường dùng |
|---|---|---|
| Statistical significance | Dữ liệu có đủ bằng chứng chống H0 theo test đã chọn? | p-value, test statistic, alpha |
| Practical significance | Effect lớn đến mức nào và có vượt ngưỡng có ích? | Effect size, confidence interval, MDE/business threshold |
| Business significance | Effect có thay đổi quyết định sau khi xét cost/risk? | Incremental value, ROI assumptions, guardrails, rollout risk |

Không thể dùng một trong ba thay cho hai khái niệm còn lại.

## 3. P-value không phải thước đo độ lớn của tác động

P-value phụ thuộc vào nhiều yếu tố: effect quan sát, sample size, variance, test design, distribution assumptions và cách phân tích. Vì thế hai nghiên cứu có cùng effect size nhưng sample size khác nhau có thể có p-value rất khác.

### 3.1. P-value trả lời câu hỏi nào?

Giả sử H0: difference giữa hai phiên bản bằng0. P-value=0,12 nghĩa là: **nếu H0 đúng và các giả định của test đúng**, xác suất quan sát thống kê kiểm định bằng hoặc cực đoan hơn giá trị đã thấy là12%. Nó không có nghĩa:
- Có12% xác suất H0 đúng.
- Có88% xác suất B tốt hơn A.
- Effect chỉ có12% khả năng là thật.
- Tác động kinh doanh chỉ có12% giá trị.
- Kết quả “gần đạt” nên có thể gọi là significant.

### 3.2. Alpha phải được xác định trước

Nếu chọn alpha=0,05 trước thử nghiệm, p=0,12 không đạt tiêu chí bác bỏ H0. Không nên thay alpha thành0,15 sau khi xem kết quả chỉ để gọi kết quả significant. Alpha liên quan tới kiểm soát false positive dưới assumptions, không phải ngưỡng tự nhiên phân chia “có tác động” và “không tác động”.

### 3.3. Không xếp hạng mức độ tác động bằng p-value

Ví dụ:
- Test X: effect +1pp, p=0,001.
- Test Y: effect +4pp, p=0,12.

Không thể kết luận X có effect lớn hơn Y vì p-value nhỏ hơn. X có thể có mẫu lớn và estimate chính xác; Y có thể có estimate lớn hơn nhưng khoảng bất định rộng. Hãy so sánh effect size và interval trên cùng metric/estimand.

### 3.4. “Gần significant” không phải một loại kết quả

P=0,051 và p=0,049 gần như không khác nhau về mức bằng chứng; nhưng nếu chỉ gọi một cái “thành công” và cái còn lại “thất bại” thì tạo ra ranh giới giả. Báo p-value chính xác (hoặc đủ chữ số có ý nghĩa), effect estimate, interval và kế hoạch phân tích đã đăng ký.

## 4. Effect size: đo tác động bằng đơn vị có ý nghĩa

Effect size mô tả độ lớn của khác biệt hoặc mối liên hệ. Nên ưu tiên thước đo gắn với câu hỏi kinh doanh.

### 4.1. Với metric tỷ lệ

Giả sử một thử nghiệm hư cấu có:
- Control: 1.000/10.000 eligible users hoàn tất ít nhất một booking trong cửa sổ đo.
- Treatment: 1.040/10.000 eligible users hoàn tất ít nhất một booking trong cửa sổ đo.

Kết quả:
- Control rate =10,0%.
- Treatment rate =10,4%.
- Absolute difference =+0,4 percentage points (pp).
- Relative lift =\((10,4\%-10,0\%)/10,0\%=4\%\).

Cả hai cách diễn đạt đều đúng nhưng trả lời câu hỏi khác nhau. “Tăng0,4pp” là chênh lệch tuyệt đối; “tăng4% tương đối” so với baseline10%.

### 4.2. Với metric liên tục

Nếu thời gian xử lý trung bình giảm từ300 giây xuống285 giây:
- Absolute difference =−15 giây.
- Relative reduction =5%.

Nếu phân phối lệch phải, mean có thể bị outliers chi phối; median, percentile hoặc trimmed mean có thể phù hợp hơn tùy estimand. Không chọn thước đo sau khi nhìn kết quả chỉ vì nó làm treatment trông tốt hơn.

### 4.3. Standardized effect size không thay đơn vị kinh doanh

Cohen's d hoặc standardized mean difference hữu ích để so sánh effect theo độ lệch chuẩn, nhưng stakeholder thường cần giây, đồng, booking hoặc percentage points. Có thể báo cả hai khi cần tổng hợp nghiên cứu; kết luận kinh doanh phải quay lại đơn vị gốc.

### 4.4. Chọn estimand trước khi tính effect

Phải xác định đang ước lượng:
- Difference in means hay ratio of means?
- Absolute risk difference hay risk ratio?
- Odds ratio hay probability difference?
- Intention-to-treat hay treatment-on-treated?
- Effect trên user, session, booking hay account?
- Short-term outcome hay cumulative outcome sau một cửa sổ?

Một effect size chỉ có ý nghĩa khi định nghĩa population, treatment, outcome và time horizon rõ ràng.

## 5. Confidence interval cho biết cả độ lớn và độ chính xác

Point estimate là một con số đơn lẻ từ sample. Confidence interval (CI) cho thấy những giá trị effect còn tương thích với dữ liệu theo phương pháp và assumptions đã chọn. Khi diễn giải kết quả, cần xem **vị trí của interval, độ rộng của interval và ngưỡng có ý nghĩa thực tiễn**.

### 5.1. Đọc CI quanh effect

Giả sử thử nghiệm cho estimate +2pp với CI95% từ−1pp đến+5pp:

- Dữ liệu tương thích với một mức giảm nhỏ.
- Dữ liệu cũng tương thích với mức tăng2pp.
- Dữ liệu vẫn tương thích với mức tăng5pp.
- CI chứa0, vì vậy test two-sided tương ứng thường không bác bỏ H0 ở alpha0,05 (với cùng phương pháp và assumptions).
- CI chứa cả tác động bất lợi lẫn tác động có giá trị kinh doanh.

Kết quả này **chưa đủ chính xác để xác định hướng và độ lớn**, chứ không chứng minh effect bằng0.

### 5.2. So CI với ngưỡng thực tiễn

Giả sử business owner xác định trước rằng mức tăng tối thiểu đáng để cân nhắc triển khai là+1pp. Với CI[−1pp,+5pp]:
- Khoảng có chứa effect dưới ngưỡng.
- Khoảng cũng có chứa effect lớn hơn ngưỡng.
- Không thể kết luận chắc chắn effect vượt+1pp.
- Cũng không thể kết luận effect nhỏ hơn+1pp.

Đây là trường hợp **inconclusive**: estimate có thể quan trọng, nhưng dữ liệu chưa đủ precise.

### 5.3. Độ rộng CI quan trọng hơn việc nhìn có chứa zero hay không

Hai kết quả đều có CI chứa0 nhưng mức thông tin khác nhau:

| Estimate và CI95% (ví dụ) | Diễn giải |
|---|---|
| +0,1pp [−0,1pp; +0,3pp] | Hiệu ứng có thể nằm trong vùng rất nhỏ; có thể loại trừ nhiều tác động lớn |
| +2pp [−5pp; +9pp] | Rất bất định; có thể có tác động bất lợi đáng kể hoặc lợi ích lớn |
| +2pp [−1pp; +5pp] | Có thể có lợi ích thực tiễn, nhưng cũng còn khả năng effect nhỏ/âm |

Cả ba đều không đạt significance theo tiêu chí CI95% two-sided thông thường, nhưng mức độ hiểu biết và quyết định tiếp theo rất khác nhau.

### 5.4. CI không phải xác suất hậu nghiệm

Trong frequentist inference, CI95% có coverage95% của quy trình qua repeated sampling khi assumptions đúng. Không nên diễn giải một CI cụ thể như “95% xác suất effect thật nằm trong khoảng này”. Nếu cần xác suất posterior về effect, phải dùng Bayesian model và nêu prior/likelihood.

### 5.5. CI có thể hẹp nhưng vẫn sai

CI chỉ phản ánh bất định theo mô hình tính toán. Nó không tự sửa:
- Randomization bị hỏng hoặc sample selection bias.
- Tracking mất event có hệ thống.
- Denominator hoặc grain sai.
- Interference giữa treatment/control.
- Outcome definition thay đổi.
- Model misspecification hoặc standard errors không phù hợp.

Một khoảng hẹp quanh một estimate biased vẫn có thể rất tự tin nhưng sai.

## 6. Failure to reject không phải evidence of absence

Trong kiểm định superiority thông thường:

- H0 thường nói effect bằng0 (hoặc không có difference).
- H1 nói effect khác0 (two-sided) hoặc theo một hướng (one-sided).
- Nếu p-value lớn hơn alpha, ta **không bác bỏ H0**.
- Điều đó không có nghĩa ta đã chứng minh H0 đúng.

Cụm từ phù hợp là “chưa có đủ bằng chứng để bác bỏ H0 theo test đã chọn”, không phải “đã chứng minh không có tác động”.

### 6.1. Ba kết quả cần phân biệt

1. **Evidence of effect:** interval/estimate và thiết kế hỗ trợ kết luận có khác biệt theo tiêu chí.
2. **Evidence of negligible effect:** dữ liệu đủ precise để loại trừ các effect lớn hơn ngưỡng quan trọng; thường cần equivalence framework hoặc interval đủ hẹp nằm trong vùng negligible.
3. **Inconclusive:** interval còn bao gồm cả effect nhỏ và effect có ý nghĩa; cần thêm dữ liệu hoặc quyết định theo rủi ro.

Không có significance không tự cho biết mình đang ở trường hợp2 hay3.

### 6.2. Vùng tác động không đáng kể (region of practical equivalence)

Business owner và analyst có thể định nghĩa vùng \([-\delta,+\delta]\) mà effect trong đó được xem là không đủ quan trọng để thay đổi quyết định. Ví dụ \(\delta=0,5pp\).

Nếu CI đủ hẹp và nằm hoàn toàn trong vùng[−0,5pp,+0,5pp], dữ liệu có thể hỗ trợ kết luận effect negligible theo tiêu chí đã chọn. Nếu CI là[−3pp,+4pp], không thể gọi là negligible vì vẫn còn nhiều effect lớn nằm trong khoảng.

### 6.3. “Không có bằng chứng” và “bằng chứng không có tác động”

- **Không có bằng chứng rõ:** estimate chưa precise hoặc sample/power thấp.
- **Bằng chứng cho tác động nhỏ:** interval đủ hẹp để loại trừ các effect lớn có ý nghĩa.
- **Bằng chứng về tác động bất lợi:** interval có thể nằm ở phía bất lợi theo metric direction.
- **Chưa xác định:** assumptions hoặc data quality không đủ để diễn giải.

Ngôn ngữ báo cáo cần thể hiện đúng trạng thái này.

## 7. Statistical power và minimum detectable effect

**Power** là xác suất test bác bỏ H0 khi một effect cụ thể tồn tại, dưới các giả định về effect size, variance, sample size, alpha và design. Power không phải xác suất nghiên cứu “đúng”, cũng không phải xác suất effect tồn tại.

### 7.1. Vì sao sample nhỏ thường tạo p-value lớn?

Khi sample nhỏ, standard error thường lớn. Cùng một observed effect sẽ tạo test statistic nhỏ hơn và interval rộng hơn. Điều này làm khó phân biệt effect với sampling noise.

Với mean difference trong hai nhóm độc lập có phương sai gần nhau, standard error xấp xỉ:

\[
SE(\bar X_T-\bar X_C)
=
\sqrt{\frac{\sigma_T^2}{n_T}+\frac{\sigma_C^2}{n_C}}
\]

Khi sample size tăng, SE thường giảm theo căn bậc hai của n nếu variance/design giữ nguyên. Nhưng tăng n không sửa selection bias, tracking lỗi hay treatment contamination.

### 7.2. Minimum detectable effect (MDE)

MDE là effect nhỏ nhất mà thiết kế có một mức power đã chọn để phát hiện với alpha và assumptions đã định. MDE phụ thuộc:
- Baseline rate/mean.
- Outcome variance.
- Alpha và power target.
- Allocation ratio.
- One-sided/two-sided test.
- Clustering, repeated measures và attrition.
- Multiple comparisons hoặc sequential design.

MDE không phải effect nhỏ nhất có ý nghĩa kinh doanh. Nếu business threshold là+0,5pp nhưng thiết kế chỉ có thể phát hiện+2pp, nghiên cứu không đủ nhạy để trả lời quyết định đó.

### 7.3. Power 80% không có nghĩa 80% xác suất kết quả là đúng

Power80% nói rằng, nếu effect giả định đã dùng trong tính toán thực sự tồn tại và các assumptions đúng, quy trình test có80% cơ hội bác bỏ H0. Nó không phải posterior probability của H1 sau khi quan sát p-value.

### 7.4. Đừng dùng observed post-hoc power để thay CI

Sau khi có kết quả, tính “observed power” bằng observed effect thường chỉ là cách biến p-value thành một con số khác. Để hiểu kết quả, ưu tiên effect estimate, CI, sample size, design assumptions và MDE đã định trước. Nếu kết quả inconclusive, xem interval và độ rộng; không lấy post-hoc power làm bằng chứng rằng không có effect.

## 8. Ngưỡng ý nghĩa kinh doanh phải được xác định trước

Một thử nghiệm cần trả lời không chỉ “có khác biệt không?” mà còn “mức khác biệt nào đủ đáng để hành động?”. Nếu đợi xem estimate rồi mới đặt threshold, nhóm có thể vô thức chọn ngưỡng thuận lợi cho kết luận.

### 8.1. Xác định smallest effect size of interest

Trước khi chạy test, xác định **smallest effect size of interest (SESOI)** hoặc minimum practically important difference:
- Metric chính và hướng tốt/xấu.
- Mức thay đổi nhỏ nhất có thể thay đổi quyết định.
- Vì sao mức đó quan trọng với business/user.
- Đơn vị đo: pp, seconds, currency, retention days hoặc count.
- Time horizon và population.
- Guardrails và mức suy giảm có thể chấp nhận.

Ví dụ hư cấu: team chỉ cân nhắc triển khai thay đổi nếu booking completion tăng ít nhất+0,5pp và cancellation không tăng quá+0,2pp. Đây là decision threshold minh họa, không phải chuẩn dùng chung.

### 8.2. Đặt threshold dựa trên economics và experience

Với một conversion metric, incremental completed bookings ước lượng có thể là:

\[
\Delta B = N_{\text{eligible}}\times \Delta p
\]

Nếu có100.000 eligible booking starts và estimate tăng+0,5pp, mức tăng kỳ vọng theo point estimate là500 completed bookings trong cửa sổ đó. Nhưng cần phân biệt:
- Estimate có uncertainty.
- Eligible population tương lai có thể khác.
- Không phải mọi completed booking có cùng contribution margin.
- Có thể phát sinh support cost, refunds hoặc cancellations.
- Rollout có thể làm traffic mix thay đổi.

Không biến phép nhân point estimate thành forecast chắc chắn.

### 8.3. Đặt threshold cùng với guardrails

Một thay đổi có thể cải thiện conversion nhưng làm tăng:
- Cancellation/refund rate.
- Failed payments.
- Complaint/contact rate.
- Latency hoặc error rate.
- Fraud/abuse.
- Chi phí vận hành.
- Chênh lệch trải nghiệm giữa các nhóm.

Metric chính đạt threshold không đủ để triển khai nếu guardrail quan trọng bị suy giảm quá giới hạn. Các guardrail, measurement window và stop rules nên được chốt trước.

### 8.4. Phân biệt MDE và business threshold

| Khái niệm | Mục đích |
|---|---|
| Business threshold / SESOI | Effect nhỏ nhất đủ quan trọng để thay đổi quyết định |
| MDE | Effect nhỏ nhất mà thiết kế có power mục tiêu để phát hiện |
| Observed effect | Effect ước lượng từ sample |
| Confidence interval | Phạm vi giá trị tương thích với dữ liệu theo method |
| Rollout threshold | Điều kiện vận hành đã phê duyệt để mở rộng |

Một thiết kế tốt nên có MDE đủ nhỏ so với SESOI. Nếu MDE lớn hơn nhiều SESOI, test có thể không trả lời được câu hỏi kinh doanh.

## 9. Ra quyết định khi kết quả chưa significant

Không nên có một quy tắc tự động kiểu “p>0,05 thì dừng, p<0,05 thì ship”. Cần đọc estimate, interval, threshold, guardrails, design và cost of error.

### 9.1. Ma trận diễn giải theo interval và threshold

Giả sử metric càng cao càng tốt và SESOI là+\(\delta\):

| Khoảng ước lượng so với threshold | Diễn giải | Hành động có thể cân nhắc |
|---|---|---|
| CI nằm hoàn toàn trên+\(\delta\) | Bằng chứng effect có ích, theo model/design | Cân nhắc rollout nếu guardrails đạt |
| CI nằm trên0 nhưng dưới+\(\delta\) | Có thể có effect dương nhưng nhỏ hơn ngưỡng quan trọng | Đánh giá cost, có thể không đáng triển khai |
| CI chứa0 và vượt+\(\delta\) | Vừa còn khả năng negligible/âm, vừa còn khả năng có ích | Inconclusive; tăng precision hoặc thử rollout có kiểm soát |
| CI nằm hoàn toàn trong[−\(\delta\),+\(\delta\)] | Evidence effect nằm trong vùng negligible đã định nghĩa | Có thể kết luận không có khác biệt đủ lớn theo threshold |
| CI nằm hoàn toàn dưới0 | Bằng chứng effect bất lợi | Không rollout hoặc rollback theo policy |
| CI rộng qua cả mức bất lợi lớn và lợi ích lớn | Không đủ thông tin để quyết định an toàn | Thu thập thêm, kiểm data/design hoặc chọn hành động reversible |

Ma trận là khung tư duy; quyết định cuối cần xét multiplicity, alpha, interval method, design và hậu quả của false positive/false negative.

### 9.2. Ví dụ ba kết quả không significant nhưng khác nhau

SESOI giả định là+1pp:

| Case độc lập | Estimate | CI95% | Kết luận phù hợp |
|---|---:|---:|---|
| A | +0,1pp | [−0,1pp; +0,3pp] | Có thể loại trừ lợi ích+1pp trở lên; effect có vẻ nhỏ theo interval |
| B | +2pp | [−1pp; +5pp] | Có khả năng có ích nhưng chưa đủ precise; inconclusive |
| C | +0,8pp | [−2pp; +3,6pp] | Point estimate dưới threshold, nhưng interval còn chứa effect lớn hơn threshold và effect âm |

Cả ba có CI chứa0 nên không đạt significance theo cách đọc two-sided95% thông thường. Nhưng chỉ Case A có thể loại trừ SESOI+1pp theo interval đã cho. Case B và C không thể kết luận không có tác động đáng kể.

### 9.3. Khi nào nên thu thập thêm dữ liệu?

Có thể tiếp tục nếu:
- Câu hỏi vẫn quan trọng với quyết định.
- Thêm sample có thể thu hẹp CI đủ để phân biệt vùng negligible với vùng có ích.
- Data quality và design vẫn hợp lệ.
- Không vượt budget, time hoặc exposure risk.
- Kế hoạch tiếp tục được xác định bằng sequential design/alpha-spending hoặc sample size mới có cơ sở.

Không kéo dài thử nghiệm vô thời hạn chỉ vì kết quả hiện tại chưa như mong đợi.

### 9.4. Khi nào không nên tiếp tục?

- MDE thiết kế lớn hơn nhiều threshold kinh doanh và không thể tăng sample khả thi.
- Data quality/assignment bị hỏng, không thể khôi phục.
- Guardrail cho thấy tác hại vượt giới hạn.
- Giá trị kỳ vọng của thông tin mới thấp hơn chi phí/thời gian/rủi ro.
- Cơ hội kinh doanh đã qua hoặc intervention không còn khả dụng.

## 10. Equivalence và non-inferiority: câu hỏi khác với superiority

Một lỗi phổ biến là dùng p>0,05 từ superiority test để kết luận hai phương án “tương đương”. Muốn chứng minh tương đương hoặc không kém hơn, cần thiết kế và giả thuyết kiểm định phù hợp.

### 10.1. Superiority test

Câu hỏi: treatment có tốt hơn control không?

Ví dụ:
\[
H_0: \Delta \leq 0,\quad H_1: \Delta > 0
\]

hoặc two-sided:
\[
H_0: \Delta=0,\quad H_1: \Delta\neq0
\]

Không bác bỏ H0 không chứng minh hai phương án giống nhau.

### 10.2. Equivalence test

Câu hỏi: effect có nằm trong một biên nhỏ được định trước hay không?

Với equivalence margin \(\delta\), muốn chứng minh:
\[
-\delta < \Delta < +\delta
\]

Một cách frequentist phổ biến là Two One-Sided Tests (TOST). Equivalence được hỗ trợ khi cả hai kiểm định một phía đều bác bỏ phần ngoài biên theo alpha đã chọn; tương ứng CI phù hợp nằm hoàn toàn trong equivalence bounds.

Không chọn margin sau khi xem data. Margin phải có ý nghĩa nghiệp vụ/clinical/safety và được phê duyệt trước.

### 10.3. Non-inferiority test

Câu hỏi: treatment mới có không kém control quá một mức chấp nhận được không?

Nếu cao hơn là tốt và margin là\(\delta>0\), non-inferiority thường yêu cầu loại trừ khả năng treatment kém hơn control quá\(\delta\). Với \(\Delta=T-C\), cần lower confidence bound lớn hơn\(-\delta\) theo design/test đã chọn.

Non-inferiority không chứng minh treatment tốt hơn; treatment có thể tương đương hoặc tốt hơn, nhưng không kém quá mức margin.

### 10.4. Ví dụ khi đổi câu hỏi làm đổi kết luận

Một phiên bản mới giảm chi phí và thời gian tải nhưng conversion estimate thấp hơn control0,2pp, CI difference[−0,7pp;+0,3pp]. Nếu SESOI cho conversion là−0,5pp, interval vẫn chứa mức suy giảm lớn hơn margin; chưa đủ bằng chứng non-inferiority. Nếu chỉ dùng superiority test với p>0,05 để nói “không khác”, đó là kết luận sai.

### 10.5. Không chọn equivalence chỉ để cứu một test thất bại

Equivalence/non-inferiority cần:
- Margin có lý do và phê duyệt trước.
- Sample size/power phù hợp.
- Hypothesis và analysis plan được đăng ký.
- Treatment adherence và missing data được xử lý đúng.
- CI/test đúng design và estimand.

Không chuyển từ superiority sang equivalence sau khi xem p-value.

## 11. Chi phí của sai lầm và decision theory

Phân tích không kết thúc ở câu hỏi “effect có significant không?”. Quyết định phụ thuộc vào hậu quả khi chọn sai.

### 11.1. Hai loại sai lầm quyết định

- **False positive:** triển khai một thay đổi không tạo lợi ích hoặc gây hại.
- **False negative:** bỏ qua một thay đổi thực sự có lợi.

Chi phí hai loại sai lầm có thể rất khác. Với một thay đổi thanh toán có rủi ro mất tiền, false positive có thể rất đắt. Với một thay đổi copy dễ rollback, false negative do test thiếu power có thể làm mất cơ hội tăng trưởng.

### 11.2. Expected value không chỉ là effect point estimate

Một mô hình quyết định đơn giản:

\[
Expected\ Net\ Value =
Expected\ Incremental\ Benefit
- Implementation\ Cost
- Operating\ Cost
- Expected\ Harm
\]

Mỗi thành phần có uncertainty. Cần nêu assumptions về traffic, persistence, margin, rollout coverage và guardrail effects. Không dùng một p-value để thay cho mô hình giá trị kỳ vọng.

### 11.3. Quyết định reversible và irreversible

Nếu effect có tiềm năng lớn nhưng chưa chắc:
- Có thể rollout theo từng phần với guardrails và kill switch.
- Giới hạn exposure hoặc thời gian.
- Theo dõi outcome và safety metrics theo kế hoạch.
- Xác định trước điều kiện pause/rollback.

Nếu quyết định khó đảo ngược hoặc có rủi ro lớn, cần bằng chứng mạnh hơn, sample/replication phù hợp và review độc lập.

## 12. Sample size: thiết kế để trả lời câu hỏi kinh doanh

Sample size không nên được chọn theo “thử chạy vài ngày xem sao”. Nó cần xuất phát từ business threshold, baseline, variance, alpha, power và thiết kế.

### 12.1. Quy trình tính cỡ mẫu

1. Chọn primary outcome và estimand.
2. Ước lượng baseline từ dữ liệu lịch sử phù hợp.
3. Xác định SESOI/MDE theo quyết định kinh doanh.
4. Chọn alpha và power target theo rủi ro.
5. Xác định one-sided hay two-sided test.
6. Xác định allocation ratio và randomization unit.
7. Điều chỉnh clustering, repeated measures, attrition và missing outcomes.
8. Tính sample size và thời lượng cần thiết.
9. Kiểm tra khả năng tuyển đủ sample trong time window.
10. Đăng ký plan trước khi xem kết quả.

### 12.2. Công thức xấp xỉ cho hai tỷ lệ độc lập

Với hai nhóm có allocation bằng nhau, baseline \(p_1\), treatment rate mục tiêu \(p_2\), chênh lệch \(\Delta=p_2-p_1\), công thức xấp xỉ thường dùng là:

\[
n_{\text{per arm}}
\approx
\frac{
2(z_{1-\alpha/2}+z_{1-\beta})^2
\bar p(1-\bar p)
}{
\Delta^2
}
\]

Trong đó \(\bar p\) gần bằng trung bình hai tỷ lệ; \(1-\beta\) là power. Đây là công thức lập kế hoạch gần đúng cho hai proportion độc lập với alpha two-sided, allocation cân bằng. Với tỷ lệ hiếm, sample nhỏ, allocation không cân bằng hoặc design phức tạp, dùng công cụ/sample-size method phù hợp và xác minh assumptions.

### 12.3. Ví dụ cỡ mẫu hư cấu

Giả sử:
- Baseline booking completion rate:10%.
- SESOI/MDE cần phát hiện:+0,5pp, tức treatment rate10,5%.
- Alpha two-sided:0,05.
- Power mục tiêu:80%.
- Allocation:1:1.
- Mỗi eligible unit độc lập và không có attrition.

Với xấp xỉ trên, sample cần khoảng **56.000–58.000 units mỗi arm** (tổng khoảng112.000–116.000). Đây chỉ là ước lượng minh họa. Nếu mỗi user có nhiều bookings hoặc randomization theo region, effective sample size và variance phải được điều chỉnh theo design.

### 12.4. MDE quá lớn là dấu hiệu thiết kế không phù hợp

Nếu business threshold là+0,5pp nhưng test chỉ có đủ power để phát hiện+3pp, một kết quả không significant không giúp loại trừ lợi ích+0,5pp. Cần:
- Tăng sample/traffic hoặc thời gian trong giới hạn hợp lệ.
- Giảm variance bằng stratification/covariate adjustment đã định trước.
- Chọn outcome ít nhiễu hơn nhưng vẫn phù hợp business question.
- Thiết kế test khác.
- Thừa nhận câu hỏi chưa thể trả lời với nguồn lực hiện tại.

Không được hạ SESOI sau khi test chỉ để phù hợp với MDE quan sát.

### 12.5. Clustering làm giảm effective sample size

Nếu randomize theo store/region/team nhưng phân tích từng user như independent, standard errors có thể bị đánh giá thấp. Design effect gần đúng cho cluster size trung bình \(m\) và intraclass correlation \(\rho\):

\[
DE = 1+(m-1)\rho
\]

Sample size thường cần nhân với design effect (cùng các điều chỉnh khác) trong thiết kế cluster đơn giản. Với cluster size không đều, số cluster ít hoặc correlation phức tạp, cần method chuyên biệt; tăng số users trong vài clusters không thay thế việc có đủ số clusters độc lập.

## 13. Thiết kế thử nghiệm và chất lượng dữ liệu quyết định khả năng diễn giải

Một p-value và CI chỉ có ý nghĩa nếu data và design phù hợp với test.

### 13.1. Kiểm tra randomization

- Assignment có thực sự ngẫu nhiên theo đơn vị đã định không?
- Sample ratio có lệch bất thường (sample ratio mismatch) không?
- User có bị đổi group giữa các lần truy cập không?
- Một household/account có thể xuất hiện ở cả hai arms không?
- Có spillover/interference giữa treatment và control không?
- Treatment có được triển khai nhất quán không?

Randomization lỗi có thể làm effect estimate biased; CI hẹp không khắc phục được.

### 13.2. Phân tích theo assignment và adherence

Intention-to-treat (ITT) giữ người/đơn vị theo group được assign ban đầu. Per-protocol hoặc treatment-on-treated có thể trả lời câu hỏi khác và chịu selection bias nếu adherence không ngẫu nhiên. Chọn estimand trước, báo rõ cách xử lý crossovers và noncompliance.

### 13.3. Missing data và attrition

Nếu outcome missing nhiều hơn ở một arm, so sánh complete cases có thể bị bias. Kiểm:
- Missing rate theo group và baseline characteristics.
- Nguyên nhân missing và khả năng phụ thuộc outcome.
- Censoring và follow-up time.
- Cách imputation/weighting hoặc sensitivity analysis.
- Có đủ dữ liệu để xác định outcome hay chưa.

Không tự coi missing outcome là failure hoặc success nếu metric contract không định nghĩa như vậy.

### 13.4. Tracking và instrumentation

Một release có thể làm event bị mất, đổi tên hoặc phát duplicate. Khi conversion giảm/tăng, cần kiểm event counts, schema version, delivery lag và pipeline completeness trước khi diễn giải là product effect. Nếu instrumentation thay đổi giữa arms hoặc giữa thời gian, phân tích cần xử lý/đánh dấu rõ.

## 14. Multiple testing, peeking và subgroup analysis

Một kết quả không significant có thể được đọc sai khi analyst đã thử nhiều metrics, nhiều segments hoặc nhiều mốc thời gian rồi chỉ báo kết quả thuận lợi.

### 14.1. Multiple comparisons làm tăng false positives

Nếu chạy nhiều kiểm định độc lập ở alpha0,05, xác suất có ít nhất một false positive tăng theo số test. Với \(m\) tests độc lập:

\[
P(\text{at least one false positive})
=1-(1-\alpha)^m
\]

Với20 tests ở alpha0,05, xác suất có ít nhất một false positive khoảng64% nếu tests độc lập và mọi null đều đúng. Trong thực tế tests thường tương quan; công thức chỉ minh họa rủi ro.

### 14.2. Chọn primary metric trước

- Chọn một primary outcome hoặc một hierarchy có quy tắc.
- Định nghĩa secondary metrics và exploratory metrics.
- Xác định correction/adjustment khi cần (Holm, Bonferroni, FDR hoặc phương pháp phù hợp).
- Báo tất cả outcomes đã xem, không chỉ metrics significant.
- Phân biệt confirmatory analysis và exploratory discovery.

Correction không sửa metric definition sai hoặc p-hacking; nó chỉ xử lý một phần multiplicity theo assumptions.

### 14.3. Peeking và optional stopping

Liên tục xem p-value mỗi ngày rồi dừng khi p<0,05 có thể làm false positive rate tăng nếu dùng fixed-horizon test thông thường. Nếu cần xem dữ liệu tuần tự, hãy dùng sequential testing, alpha-spending hoặc always-valid methods đã định trước. Không đổi rule giữa chừng theo kết quả đang thấy.

### 14.4. Subgroup analysis

Một effect không significant tổng thể có thể khác theo subgroup; nhưng:
- Subgroup nhỏ có uncertainty lớn.
- Nhiều subgroup tạo multiplicity.
- Khác biệt significance giữa hai subgroup không chứng minh effect khác nhau giữa chúng.
- Cần interaction test hoặc contrast trực tiếp.
- Subgroup được chọn sau khi xem data là exploratory, cần replication.

Không viết “treatment chỉ hiệu quả với nhóm X” chỉ vì p<0,05 trong X nhưng p>0,05 ở Y. Cần kiểm định interaction và báo interval cho subgroup effects.

## 15. Tính effect, confidence interval và p-value bằng Python

Ví dụ dưới đây dùng hai nhóm độc lập, outcome nhị phân và randomization ở cùng grain với đơn vị phân tích. Nếu design có clustering, repeated observations hoặc weights, code đơn giản này không còn đủ.

### 15.1. Wilson interval cho từng proportion

~~~python
import math

def wilson_interval(successes, total, z=1.96):
    if total <= 0:
        raise ValueError("total must be positive")
    if not 0 <= successes <= total:
        raise ValueError("successes must be between 0 and total")

    p = successes / total
    z2 = z ** 2
    denom = 1 + z2 / total
    center = (p + z2 / (2 * total)) / denom
    half = (
        z
        * math.sqrt(
            p * (1 - p) / total
            + z2 / (4 * total ** 2)
        )
        / denom
    )
    return max(0, center - half), min(1, center + half)
~~~

### 15.2. Difference và Newcombe interval

Để so sánh hai proportions độc lập, không lấy hai CI riêng rồi trừ hai đầu mút. Một lựa chọn là Newcombe hybrid score interval, kết hợp Wilson intervals:

~~~python
def newcombe_difference_ci(
    x_control,
    n_control,
    x_treatment,
    n_treatment,
    z=1.96,
):
    p_c = x_control / n_control
    p_t = x_treatment / n_treatment
    l_c, u_c = wilson_interval(x_control, n_control, z)
    l_t, u_t = wilson_interval(x_treatment, n_treatment, z)

    difference = p_t - p_c
    lower = difference - math.sqrt(
        (p_t - l_t) ** 2 + (u_c - p_c) ** 2
    )
    upper = difference + math.sqrt(
        (u_t - p_t) ** 2 + (p_c - l_c) ** 2
    )
    return difference, lower, upper
~~~

### 15.3. Pooled two-proportion z-test

~~~python
def pooled_two_proportion_test(
    x_control,
    n_control,
    x_treatment,
    n_treatment,
):
    p_c = x_control / n_control
    p_t = x_treatment / n_treatment
    pooled = (
        x_control + x_treatment
    ) / (n_control + n_treatment)

    se_null = math.sqrt(
        pooled * (1 - pooled)
        * (1 / n_control + 1 / n_treatment)
    )
    z_stat = (p_t - p_c) / se_null
    p_value = math.erfc(abs(z_stat) / math.sqrt(2))
    return {
        "control_rate": p_c,
        "treatment_rate": p_t,
        "difference": p_t - p_c,
        "z_stat": z_stat,
        "p_value_two_sided": p_value,
    }
~~~

Đây là z-test xấp xỉ cho hai proportions độc lập, không điều chỉnh clustering hoặc multiplicity. Với sample nhỏ/success hiếm, cân nhắc exact/score method phù hợp. Với cluster-randomized trial, dùng standard errors và degrees of freedom theo cluster design.

### 15.4. Chạy ví dụ hư cấu chưa đạt significance

~~~python
control_successes = 1000
control_total = 10000
treatment_successes = 1040
treatment_total = 10000

result = pooled_two_proportion_test(
    control_successes,
    control_total,
    treatment_successes,
    treatment_total,
)

difference, lower, upper = newcombe_difference_ci(
    control_successes,
    control_total,
    treatment_successes,
    treatment_total,
)

print({
    **result,
    "ci_difference_low": lower,
    "ci_difference_high": upper,
})
~~~

Kết quả gần đúng:
- Control=10,0%.
- Treatment=10,4%.
- Difference=+0,4pp.
- p-value two-sided xấp xỉ0,35.
- CI95% Newcombe cho difference xấp xỉ[−0,44pp;+1,24pp].

P-value lớn hơn0,05 nhưng CI vẫn bao gồm mức tăng vượt+0,5pp. Nếu SESOI đã định trước là+0,5pp, kết quả này chưa cho biết effect nhỏ hơn hay lớn hơn threshold. Không được kết luận “không có tác động” hoặc “B chắc chắn có lợi”.

### 15.5. Không dùng code này cho mọi design

Nếu một user tạo nhiều bookings, observations có thể phụ thuộc. Nếu assignment theo household/store, đơn vị randomization là cluster. Nếu metric là revenue với zero inflation/heavy tails, test proportion không phù hợp. Chọn estimator, variance estimator và CI theo design, metric và estimand.

## 16. Ví dụ chuyển effect thành quy mô kinh doanh

Dùng riêng case hư cấu ở mục15. Giả sử rollout đủ điều kiện có200.000 booking starts trong cùng time horizon. Point estimate+0,4pp tương ứng:

\[
200.000 \times 0,004 = 800
\]

Tức khoảng800 completed bookings tăng thêm theo point estimate, nếu effect duy trì và population tương lai tương tự.

Nhưng CI difference gần[−0,44pp;+1,24pp] tương ứng khoảng:
- Cận dưới: \(200.000\times -0,0044\approx -880\).
- Cận trên: \(200.000\times 0,0124\approx2.480\).

Do đó dữ liệu tương thích với một mức giảm nhỏ đến mức tăng hàng nghìn booking. Khoảng quy đổi này chưa tính thay đổi traffic, margin, cancellations, operational capacity hoặc persistence. Đây là minh họa vì sao **tác động point estimate có thể quan trọng nhưng độ bất định vẫn quá lớn để cam kết lợi ích**.

### 16.1. Từ booking count sang contribution value

Nếu mỗi booking có contribution margin kỳ vọng \(m\), mô hình đơn giản có thể là:

\[
Incremental\ Contribution
= Incremental\ Completed\ Bookings \times m
\]

Phải xác định margin sau refunds, discounts, payment fees và variable costs; không dùng gross booking value như profit nếu không đúng accounting definition. Nếu margin khác theo segment, cần tính theo mix phù hợp.

### 16.2. Đưa uncertainty vào business case

Có thể chuyển cả interval của effect sang range của incremental outcomes/value, nhưng phải giữ các giả định:
- Rollout population và exposure window.
- Effect transportability từ experiment sang production.
- Stable treatment implementation.
- No material interference/seasonality shift.
- Contribution margin và variable cost assumptions.
- Guardrail effects và capacity constraints.

Không chỉ lấy upper bound để trình bày upside; phải nêu downside và base estimate.

## 17. Viết kết luận theo mức bằng chứng

### 17.1. Mẫu kết luận khi kết quả inconclusive

> Treatment có estimate booking completion cao hơn control0,4pp (10,4% so với10,0%). P-value two-sided xấp xỉ0,35; CI95% cho difference xấp xỉ[−0,44pp;+1,24pp]. Vì interval bao gồm0 và cả mức tăng vượt SESOI+0,5pp, thử nghiệm hiện chưa xác định được liệu thay đổi có tạo lợi ích đủ lớn hay không. Không thể kết luận không có effect. Cần xem xét sample/design, chi phí thu thập thêm dữ liệu và guardrails trước khi quyết định.

### 17.2. Mẫu kết luận khi effect có thể nhỏ

> Estimate là+0,1pp, CI95%[−0,1pp;+0,3pp]. Nếu SESOI+1pp được xác định trước và interval method/design hợp lệ, dữ liệu loại trừ một lợi ích đạt ngưỡng+1pp trong phạm vi mô hình này. Có thể kết luận không có bằng chứng cho một mức tăng đủ lớn để thay đổi quyết định, dù không chứng minh effect chính xác bằng0.

### 17.3. Mẫu kết luận khi effect significant nhưng không practical

> Estimate tăng+0,05pp và CI95%[+0,03pp;+0,07pp], p<0,001. Kết quả có ý nghĩa thống kê theo test đã chọn, nhưng toàn bộ interval vẫn dưới SESOI+0,5pp. Nếu chi phí triển khai vượt lợi ích kỳ vọng, không có lý do chỉ dựa vào p-value để rollout.

### 17.4. Mẫu kết luận khi effect có ý nghĩa và đủ chắc chắn

> Estimate tăng+1,4pp, CI95%[+0,9pp;+1,9pp], vượt SESOI+0,5pp theo khoảng ước lượng. Guardrails không cho thấy suy giảm vượt ngưỡng đã định, và design/data quality đạt. Có thể cân nhắc rollout theo kế hoạch đã phê duyệt, tiếp tục monitoring và kiểm tra persistence.

Các mẫu trên chỉ minh họa ngôn ngữ. Mọi kết luận cần đúng với alpha, multiplicity, design, interval method và pre-registered analysis plan.

## 18. Câu hỏi review trước khi kết luận

Trước khi đọc dòng “significant / not significant”, hãy hỏi:

1. Primary metric và estimand đã xác định trước chưa?
2. Đơn vị randomization có trùng đơn vị phân tích không?
3. Baseline, numerator, denominator và eligibility có đúng không?
4. Effect size đang được báo bằng đơn vị kinh doanh nào?
5. CI có đủ hẹp để loại trừ các effect đáng quan tâm không?
6. SESOI/MDE có được chốt trước test không?
7. Test có power phù hợp với threshold không?
8. Có sample ratio mismatch, attrition hoặc missing outcomes không?
9. Có nhiều metrics, segments hoặc lần xem kết quả không?
10. Guardrails có thể thay đổi quyết định không?
11. Tác động có bền vững và khả thi khi rollout không?
12. Chi phí false positive/false negative là bao nhiêu?

## 19. Các cách diễn giải sai thường gặp

| Câu nói sai | Vì sao sai | Cách diễn đạt tốt hơn |
|---|---|---|
| p>0,05 nên không có effect | Không bác bỏ H0 không chứng minh H0 đúng | Estimate và CI chưa đủ để kết luận |
| p=0,08 nghĩa là có8% xác suất H0 đúng | P-value là xác suất dữ liệu theo H0/model | Giải thích p-value theo conditional probability |
| p=0,049 chứng minh business impact | Significance không đo giá trị kinh doanh | Báo effect, CI, threshold và economics |
| p=0,051 là thất bại | Ranh giới alpha không tạo khác biệt bản chất | Báo mức bằng chứng và uncertainty |
| Estimate lớn nên chắc chắn tốt | Estimate có thể nhiễu/biased | Xem CI, design và replication |
| CI chứa0 nghĩa effect bằng0 | Khoảng có thể còn chứa effect đáng kể | Xem cả độ rộng và practical threshold |
| CI hẹp nghĩa mọi bias đã được xử lý | CI không bao phủ measurement/design bias | Kiểm randomization, tracking, selection |
| Power80% nghĩa 80% kết quả đúng | Power là xác suất reject H0 dưới effect giả định | Nêu assumptions, alpha, sample và MDE |
| P-value không significant nên cần thêm sample vô hạn | Thêm sample có cost và có thể không sửa design | Xác định value of information và stopping rule |
| Treatment significant, control không significant nên khác nhau | Khác significance không phải significance của difference | Kiểm interaction/contrast trực tiếp |
| TOST không significant nên equivalence | Equivalence cần chứng minh nằm trong biên | Dùng margin và TOST/CI phù hợp |
| Non-inferiority đạt nghĩa treatment tốt hơn | Chỉ loại trừ mức kém hơn margin | Không tuyên bố superiority nếu chưa test |
| Nhiều metric không significant nên không có tác động | Multiplicity, power và metric relevance khác nhau | Báo analysis plan và toàn bộ kết quả |
| Subgroup có p<0,05 chứng minh segment-specific effect | Cần interaction và multiplicity control | Báo subgroup exploratory/interaction |
| ROI dùng upper CI là cam kết | Upper bound không phải expected value | Báo estimate, interval, downside và assumptions |

### 19.1. Tách “không significant” thành câu hỏi tiếp theo

Khi p-value lớn hơn alpha, không dừng ở nhãn. Hãy hỏi:
- CI có loại trừ effect kinh doanh đáng kể không?
- Sample size có đủ để phát hiện SESOI không?
- Data/design có hợp lệ không?
- Có nhiều comparisons hoặc peeking không?
- Giá trị của việc thu thập thêm thông tin có vượt cost/risk không?

Nếu không trả lời được, kết quả nên được ghi là inconclusive thay vì “no effect”.

## 20. Case thực hành tổng hợp (hư cấu)

### 20.1. Câu hỏi kinh doanh

Một nhóm sản phẩm thử thay đổi luồng booking. Primary metric là tỷ lệ eligible users hoàn tất ít nhất một booking trong cửa sổ đo. Assignment theo user, và mỗi user chỉ được tính một lần trong phân tích theo ITT. Cửa sổ thử nghiệm đủ dài để outcome trưởng thành. Data quality và sample ratio checks đã được giả định là đạt trong case này.

### 20.2. Kết quả tổng hợp

| Metric | Control | Treatment |
|---|---:|---:|
| Eligible users | 10.000 | 10.000 |
| Users completed booking | 1.000 | 1.040 |
| Completion rate | 10,0% | 10,4% |
| Absolute difference | — | +0,4pp |
| Relative lift | — | +4,0% |

Test two-sided cho difference có p-value xấp xỉ0,35. CI95% Newcombe cho difference xấp xỉ[−0,44pp;+1,24pp]. Các con số là xấp xỉ cho ví dụ minh họa, với giả định hai nhóm độc lập ở user grain.

### 20.3. Business threshold và rollout population

Business owner đã xác định trước:
- SESOI: +0,5pp completion.
- Guardrail: cancellation không tăng quá+0,2pp.
- Rollout population giả định:200.000 eligible users trong time horizon tương ứng.
- Contribution margin giả định: 50.000 đồng/completed booking tăng thêm sau variable costs.

Estimate+0,4pp tương ứng khoảng800 completed bookings tăng thêm; contribution point estimate là40 triệu đồng. Tuy nhiên, CI cho difference quy đổi gần−880 đến+2.480 bookings, tương ứng khoảng−44 triệu đến+124 triệu đồng trước các điều chỉnh khác. Khoảng này không phải forecast cam kết; nó chỉ minh họa uncertainty của effect khi nhân với population và margin giả định.

### 20.4. Guardrail

Giả sử cancellation difference là+0,1pp với CI95%[−0,1pp;+0,4pp]. Guardrail threshold+0,2pp vẫn nằm trong khoảng có thể xảy ra. Không thể nói guardrail “chắc chắn không bị ảnh hưởng” chỉ vì test cancellation không significant.

### 20.5. Quyết định phù hợp

Kết quả primary chưa significant và CI bao gồm cả effect dưới lẫn trên SESOI. Guardrail cũng chưa loại trừ mức suy giảm vượt threshold. Các hành động có thể cân nhắc:
- Kiểm tra test còn đủ thời gian/sample và có thể tăng precision theo plan không.
- Xem chi phí và rủi ro của rollout giới hạn có kill switch.
- Thu thập thêm dữ liệu theo sequential design đã định trước nếu có.
- Không triển khai toàn bộ chỉ dựa vào point estimate+0,4pp.
- Không kết luận “thay đổi không có tác động” hoặc “đã chứng minh hiệu quả”.

### 20.6. Nếu cùng estimate nhưng sample lớn hơn

Một case khác độc lập có thể có cùng difference+0,4pp nhưng sample lớn hơn nhiều và CI hẹp hơn, chẳng hạn[+0,25pp;+0,55pp]. Nếu SESOI là+0,5pp, khoảng này vẫn chưa nằm hoàn toàn trên threshold; evidence về positive effect có thể rõ hơn, nhưng bằng chứng effect đạt mức quan trọng vẫn chưa chắc chắn. Cùng point estimate không có nghĩa cùng mức thông tin.

## 21. Bài tập thực hành

### Quy ước dữ liệu cho câu hỏi 1–35

Dùng case A/B **hư cấu** ở mục20: control có1.000/10.000 users hoàn tất booking (10,0%); treatment có1.040/10.000 (10,4%); difference+0,4pp; relative lift+4%; p-value two-sided xấp xỉ0,35; CI95% Newcombe xấp xỉ[−0,44pp;+1,24pp]. SESOI được chốt trước là+0,5pp. Không có bằng chứng về effect nhân quả ngoài randomization giả định của case. Câu36–50 là tình huống độc lập.

1. Phân biệt statistical significance, practical significance và business significance.
2. P-value=0,12 trả lời câu hỏi gì khi H0 và assumptions đúng?
3. Vì sao p-value không phải xác suất H0 đúng?
4. Vì sao p=0,049 và p=0,051 không nên được diễn giải như hai thế giới khác nhau?
5. Phân biệt absolute difference theo percentage points với relative lift.
6. Tính absolute difference và relative lift từ10,0% lên10,4%.
7. Effect size là gì? Vì sao nên báo cả đơn vị gốc?
8. Estimand cần xác định những thành phần nào?
9. CI95%[−1pp;+5pp] cho biết gì nếu estimate là+2pp?
10. CI chứa0 có chứng minh effect bằng0 không?
11. Phân biệt failure to reject và evidence of absence.
12. SESOI là gì? Vì sao cần chốt trước thử nghiệm?
13. Phân biệt SESOI và MDE.
14. Power80% có nghĩa gì? Nó không có nghĩa gì?
15. Vì sao sample nhỏ thường tạo CI rộng?
16. Nêu các yếu tố ảnh hưởng sample size cho hai proportions.
17. Tính xấp xỉ incremental bookings nếu eligible population200.000 và point estimate+0,4pp.
18. Vì sao không được gọi point estimate này là cam kết business outcome?
19. Phân biệt superiority, equivalence và non-inferiority.
20. Vì sao p>0,05 từ superiority test không chứng minh equivalence?
21. TOST kiểm tra điều gì?
22. Non-inferiority margin cần được chọn khi nào và dựa trên điều gì?
23. Nêu hai loại lỗi quyết định false positive và false negative.
24. Vì sao expected value cần xét cost, harm và uncertainty?
25. Clustering có thể làm sai standard error như thế nào?
26. Vì sao sample ratio mismatch cần điều tra?
27. Phân biệt ITT và per-protocol.
28. Missing outcome nhiều hơn ở một arm có thể gây vấn đề gì?
29. Multiple testing làm tăng rủi ro gì?
30. Vì sao peeking liên tục rồi dừng khi p<0,05 có thể sai?
31. Vì sao “treatment significant, control không significant” không chứng minh hai nhóm khác nhau?
32. Khi nào subgroup result nên được xem là exploratory?
33. Với case A/B, p≈0,35 và CI[−0,44;+1,24]pp, kết luận đúng là gì so với SESOI+0,5pp?
34. Vì sao CI hẹp nằm hoàn toàn trong[−0,5pp;+0,5pp] có thể hỗ trợ kết luận effect negligible?
35. Nêu ít nhất năm guardrail cần xem trước rollout.

36. **Tình huống độc lập:** một test có p=0,001 nhưng effect+0,03pp, trong khi SESOI+0,5pp. Nên diễn giải thế nào?
37. **Tình huống độc lập:** test có p=0,20, effect estimate−2pp, CI[−4pp;+1pp]. Vì sao không nên nói “không có tác động”?
38. **Tình huống độc lập:** p=0,08, CI[+0,1pp;+1,5pp] từ một one-sided test. Cần kiểm tra gì trước khi diễn giải?
39. **Tình huống độc lập:** business owner yêu cầu đổi SESOI từ+1pp xuống+0,2pp sau khi xem kết quả. Rủi ro là gì?
40. **Tình huống độc lập:** một test chưa significant nhưng chi phí false negative rất cao và rollout dễ rollback. Những lựa chọn quyết định nào có thể cân nhắc?
41. **Tình huống độc lập:** outcome là revenue với phân phối lệch phải và nhiều zero. Vì sao two-proportion z-test không phù hợp?
42. **Tình huống độc lập:** randomization theo region, nhưng analyst tính standard error như mỗi user độc lập. Có thể xảy ra điều gì?
43. **Tình huống độc lập:** treatment và control có tỷ lệ missing outcome khác nhau. Nêu cách điều tra.
44. **Tình huống độc lập:** analyst xem p-value hàng ngày và dừng đúng ngày p<0,05. Nên thiết kế lại quy trình ra sao?
45. **Tình huống độc lập:** 20 metrics được test độc lập ở alpha0,05. Tính xác suất ít nhất một false positive nếu mọi null đúng.
46. **Tình huống độc lập:** subgroup A significant, subgroup B không significant. Cần test gì để kết luận effect khác giữa subgroup?
47. **Tình huống độc lập:** estimate+0,4pp, CI[−0,44;+1,24]pp, rollout population200.000. Quy đổi range incremental outcomes xấp xỉ ra sao?
48. **Tình huống độc lập:** một phiên bản mới conversion không tăng rõ nhưng giảm chi phí. Cần dùng framework nào để đánh giá?
49. Viết một đoạn kết luận ngắn cho case A/B ở mục20, không overclaim.
50. Thiết kế một checklist 8–10 bước để review kết quả thử nghiệm trước khi khuyến nghị rollout.

## 22. Gợi ý tự đối chiếu và đáp án

Các đáp án dùng case A/B **hư cấu** đã quy định. Với câu thiết kế, có thể có nhiều cách làm đúng nếu nêu rõ giả định, đơn vị, uncertainty và giới hạn quyết định.

1. **Statistical significance** là bằng chứng chống H0 theo test; **practical significance** là effect có đủ lớn để quan trọng; **business significance** xét effect cùng cost, benefit, risk và decision.
2. Nếu H0 và assumptions đúng, p-value là xác suất quan sát test statistic ít nhất cực đoan như dữ liệu đã thấy.
3. Vì p-value tính xác suất dữ liệu có điều kiện trên H0/model, không phải xác suất H0 sau khi quan sát dữ liệu.
4. Hai giá trị gần nhau, không tạo ra khác biệt bản chất. Alpha là quy tắc quyết định đã định trước, không phải ranh giới tự nhiên của tác động.
5. **pp** là chênh lệch tuyệt đối giữa hai rates; **relative lift** chia chênh lệch cho baseline rate.
6. Difference=10,4%−10,0%=**+0,4pp**; relative lift=0,4/10,0=**+4%**.
7. Effect size là độ lớn khác biệt/liên hệ. Đơn vị gốc giúp stakeholder hiểu ý nghĩa thực tế như booking, giây, đồng hoặc pp.
8. Population, treatment/exposure, comparator, outcome, time horizon, unit of analysis, estimand (ITT/per-protocol) và cách xử lý intercurrent events.
9. Dữ liệu tương thích với effect từ giảm1pp tới tăng5pp theo method; bao gồm0 và mức tăng có thể quan trọng. Chưa đủ precision để xác định.
10. Không. CI chứa0 chỉ nói rằng zero còn tương thích với dữ liệu theo phương pháp; có thể vẫn chứa effect đáng kể.
11. **Failure to reject:** chưa đủ bằng chứng bác bỏ H0. **Evidence of absence/negligible effect:** interval/test đủ precise để loại trừ effect vượt biên thực tiễn.
12. SESOI là effect nhỏ nhất đủ quan trọng để thay đổi quyết định. Chốt trước để tránh chọn threshold theo kết quả đã quan sát.
13. SESOI là threshold thực tiễn; MDE là effect nhỏ nhất thiết kế có power mục tiêu để phát hiện.
14. Power80% là xác suất bác bỏ H0 nếu effect giả định tồn tại và assumptions đúng. Không phải xác suất nghiên cứu đúng hay xác suất H1.
15. Sample nhỏ thường làm standard error lớn, do đó interval rộng và test ít nhạy.
16. Baseline rate, target difference, variance, alpha, power, allocation ratio, one/two-sided, clustering, repeated measures, attrition và multiplicity.
17. \(200.000\times0,004=\boxed{800}\) completed bookings theo point estimate.
18. Vì estimate có uncertainty; population tương lai, persistence, margin, cancellations và rollout conditions có thể khác.
19. **Superiority:** tốt hơn; **equivalence:** nằm trong biên hai phía; **non-inferiority:** không kém hơn quá margin định trước.
20. P>0,05 chỉ là chưa bác bỏ H0 superiority; equivalence cần chứng minh effect nằm trong biên bằng test/CI riêng.
21. TOST dùng hai one-sided tests để kiểm tra effect lớn hơn−margin và nhỏ hơn+margin, theo alpha đã chọn.
22. Chọn trước test, dựa trên tác động có thể chấp nhận, economics, experience, safety và bằng chứng lịch sử; không chọn sau khi xem dữ liệu.
23. **False positive:** triển khai khi không có lợi ích/hoặc gây hại. **False negative:** bỏ qua một thay đổi thực sự có lợi.
24. Vì quyết định chịu chi phí triển khai, vận hành, harm và hậu quả của chọn sai; point estimate đơn lẻ không mô tả hết rủi ro.
25. Correlation trong cluster làm effective sample size nhỏ hơn row count; giả định độc lập thường đánh giá thấp SE và CI quá hẹp.
26. Vì có thể chỉ ra lỗi assignment, exposure, logging hoặc eligibility; mất cân bằng bất thường có thể làm test invalid.
27. **ITT** phân tích theo group assign ban đầu; **per-protocol** theo mức tuân thủ protocol, có thể chịu selection bias.
28. Complete-case comparison có thể biased nếu missingness khác group hoặc phụ thuộc outcome/characteristics.
29. Xác suất ít nhất một false positive tăng khi thực hiện nhiều tests.
30. Dừng ở thời điểm p<0,05 với fixed-horizon test có thể tăng false positive; cần sequential design/alpha-spending.
31. “Khác significance” không phải “significant difference”; phải test contrast hoặc interaction trực tiếp.
32. Khi không pre-specify, sample nhỏ, nhiều subgroup hoặc được chọn sau khi xem kết quả; cần ghi exploratory và replication.
33. Chưa significant, nhưng CI bao gồm0 và effect vượt+0,5pp; **inconclusive**, chưa thể loại trừ lợi ích đạt SESOI và cũng chưa chứng minh nó.
34. Nếu interval hợp lệ và nằm hoàn toàn trong vùng negligible đã chốt trước, effect lớn hơn vùng đó bị loại trừ theo method.
35. Ví dụ cancellation/refund, failed payment, latency/error rate, complaints/support, fraud, cost và segment fairness.
36. Có ý nghĩa thống kê nhưng effect+0,03pp thấp hơn nhiều SESOI+0,5pp; có thể không đáng triển khai dù p nhỏ. Xét CI và economics.
37. CI bao gồm cả tác động bất lợi tới−4pp và một mức tăng nhỏ tới+1pp; estimate âm nhưng chưa precise. Không gọi là “không có tác động”; cần kiểm CI method, power và khả năng tác động bất lợi.
38. Kiểm one-sided hypothesis đã định trước chưa, hướng test có được chọn trước không, alpha, CI one-sided tương ứng, multiplicity và design. Không đổi từ two-sided sang one-sided sau khi xem dữ liệu.
39. Đây là post-hoc threshold change gây bias/decision shopping. Giữ SESOI đã pre-specify cho phân tích confirmatory; thay đổi chỉ có thể dùng cho nghiên cứu tiếp theo và phải ghi rõ.
40. Có thể tiếp tục thu thập theo plan, rollout nhỏ/reversible với guardrails và kill switch, hoặc chấp nhận rủi ro theo decision framework. Không gọi kết quả inconclusive là proof.
41. Revenue là continuous/skewed, có zero và có thể heavy tails; two-proportion z-test chỉ phù hợp outcome nhị phân. Chọn estimator/CI phù hợp revenue, robust/bootstrap hoặc two-part model theo estimand.
42. SE có thể bị đánh giá thấp do users trong cùng region tương quan; dùng cluster-robust inference/design-based method với số clusters đủ và báo limitations.
43. So missingness theo arm, thời điểm, baseline covariates và outcome-related signals; kiểm censoring, tracking, attrition; chọn imputation/weighting/sensitivity analysis có assumptions rõ.
44. Predefine fixed horizon hoặc dùng sequential testing/alpha-spending/always-valid method; log mọi look và stop rule trước khi bắt đầu.
45. \(1-(1-0,05)^{20}=1-0,95^{20}\approx\boxed{64,2\%}\), giả sử tests độc lập và mọi null đều đúng.
46. Test interaction/treatment-by-subgroup hoặc contrast giữa subgroup effects; điều chỉnh multiplicity và báo interval.
47. Cận dưới \(200.000\times-0,0044\approx-880\); cận trên \(200.000\times0,0124\approx2.480\). Khoảng này chưa phải forecast, chỉ quy đổi uncertainty dưới giả định population ổn định.
48. Đánh giá non-inferiority/equivalence nếu câu hỏi là không làm conversion kém quá margin, đồng thời tính cost savings, margin và guardrails. Margin phải chốt trước.
49. Ví dụ: “Treatment có completion rate10,4% so với control10,0%, point difference+0,4pp (+4% relative). P-value two-sided xấp xỉ0,35; CI95% Newcombe khoảng[−0,44pp;+1,24pp]. Với SESOI+0,5pp, khoảng vẫn chứa cả effect nhỏ và effect vượt ngưỡng; kết quả hiện inconclusive. Không kết luận không có tác động hoặc khẳng định lợi ích; cần xem design, guardrails và giá trị của việc thu thập thêm dữ liệu.”
50. Một checklist: (1) chốt question/estimand; (2) xác nhận randomization và data quality; (3) xác định primary/secondary metrics; (4) chốt SESOI, alpha, power và sample size; (5) kiểm missingness/attrition; (6) tính effect và CI đúng design; (7) kiểm multiplicity/peeking/subgroups; (8) so interval với threshold và guardrails; (9) lượng hóa cost/risk/rollout options; (10) ghi kết luận, limitations và decision owner.

## 23. Checklist trước khi kết luận và ra quyết định

### 23.1. Câu hỏi và thiết kế

- [ ] Business question và primary estimand được viết rõ.
- [ ] Population, treatment, control, outcome và time horizon đã chốt.
- [ ] Đơn vị randomization và đơn vị phân tích được xác định.
- [ ] Randomization, sample ratio và exposure được kiểm.
- [ ] Primary, secondary và exploratory metrics được phân biệt.
- [ ] Alpha, one/two-sided, power và sample size được định trước.
- [ ] SESOI/business threshold có căn cứ và được phê duyệt trước.
- [ ] MDE đủ nhỏ để trả lời câu hỏi kinh doanh.
- [ ] Multiplicity, peeking và stopping rules được xác định.
- [ ] Clustering, repeated measures và interference được xem xét.

### 23.2. Dữ liệu và phép đo

- [ ] Metric contract, grain, numerator và denominator đúng.
- [ ] Tracking/schema và source completeness đạt.
- [ ] Missingness, attrition và censoring được kiểm theo arm.
- [ ] Eligibility và outcome window đủ maturity.
- [ ] ITT/per-protocol và treatment adherence được mô tả.
- [ ] Không có sample selection hoặc contamination chưa xử lý.
- [ ] Reconciliation với nguồn độc lập đạt.

### 23.3. Kết quả thống kê

- [ ] Báo effect size trong đơn vị gốc và relative scale nếu hữu ích.
- [ ] Báo CI/credible interval đúng method và target quantity.
- [ ] p-value được diễn giải đúng, không biến thành probability H0.
- [ ] CI được so với zero và SESOI, không chỉ nhìn significance.
- [ ] CI cho contrast/difference được tính trực tiếp.
- [ ] Không dùng post-hoc power thay cho uncertainty.
- [ ] Không chọn subgroup/metric thuận lợi sau khi xem data.
- [ ] Phân biệt superiority, equivalence và non-inferiority.
- [ ] Statistical significance được tách khỏi practical/business significance.

### 23.4. Quyết định và báo cáo

- [ ] Guardrails và adverse outcomes đã được xem.
- [ ] Incremental value có assumptions về population, margin và persistence.
- [ ] Downside, cost và false-positive/false-negative consequences được nêu.
- [ ] Rollout/rollback options và stop rules được định trước.
- [ ] Kết quả inconclusive không bị gọi là no effect.
- [ ] Claim nhân quả phù hợp với design.
- [ ] Reviewer, owner và decision rationale được ghi.
- [ ] Hành động tiếp theo có lý do: stop, continue, replicate, limited rollout hoặc ship.

## 24. Tổng kết

Kết quả không đạt ý nghĩa thống kê không chứng minh rằng tác động bằng0. Nó chỉ cho biết dữ liệu chưa đủ để bác bỏ giả thuyết không theo test, alpha và assumptions đã chọn. Nếu effect estimate có độ lớn đáng quan tâm nhưng confidence interval rộng, kết quả có thể còn tương thích với cả lợi ích lớn, tác động nhỏ hoặc thậm chí tác động bất lợi. Khi đó, cách diễn giải phù hợp là **inconclusive**, không phải “không có tác động”.

Ngược lại, p-value rất nhỏ không chứng minh effect có giá trị thực tiễn. Một effect cực nhỏ có thể significant khi sample lớn, nhưng vẫn thấp hơn ngưỡng đáng để triển khai. Vì vậy cần báo effect size theo đơn vị gốc, interval, sample/design, SESOI và guardrails. MDE và power giúp thiết kế thử nghiệm; chúng không phải thước đo xác suất nghiên cứu đúng. Muốn kết luận equivalence hoặc non-inferiority, phải thiết kế test với margin đã xác định trước, không dùng p>0,05 của superiority test để thay thế.

Trong case A/B **hư cấu**, completion rate tăng từ10,0% lên10,4%, tương ứng+0,4pp (+4% relative), p-value xấp xỉ0,35 và CI95% cho difference khoảng[−0,44pp;+1,24pp]. Với SESOI+0,5pp, interval vẫn bao gồm cả effect dưới và trên ngưỡng. Kết quả vì vậy chưa xác định được lợi ích đủ lớn; không thể kết luận không có tác động, cũng không thể cam kết rollout tạo thêm800 bookings. Cần xét guardrails, chi phí thông tin mới và khả năng tiếp tục/rollout giới hạn có kiểm soát.

**Ghi nhớ cuối bài:** p-value không đo độ lớn; effect estimate không nói hết uncertainty; CI không tự quyết định business value; và “không significant” không có nghĩa “không có effect”. Hãy xác định ngưỡng thực tiễn trước, thiết kế test đủ nhạy, báo cáo effect cùng khoảng bất định, rồi mới chọn hành động theo lợi ích, chi phí và rủi ro.







