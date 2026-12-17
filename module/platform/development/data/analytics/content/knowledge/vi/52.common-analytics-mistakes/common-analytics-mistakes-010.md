# Khám phá nhiều phân khúc rồi chỉ báo cáo kết quả nổi bật

## 1. Sai lầm: thử rất nhiều, chỉ kể về người thắng

Một analyst kiểm tra kết quả A/B test trên 20 phân khúc khách hàng. Trên toàn bộ người được gán thử nghiệm, tỷ lệ booking confirmed gần như không đổi. Nhưng trong một phân khúc, treatment cao hơn control **4,6 điểm phần trăm** với p-value xấp xỉ **0,026**. Analyst đưa duy nhất phân khúc đó lên slide:

> “Thông báo mới giúp khách hàng thuộc phân khúc S07 chuyển đổi tốt hơn 46% tương đối. Kết quả đã có ý nghĩa thống kê. Nên bật tính năng cho toàn bộ phân khúc S07.”

Slide có thể trình bày đúng một phép chia số học, nhưng **không trung thực về quá trình chọn phát hiện**. Người xem không biết analyst đã xem 20 phân khúc, chọn phân khúc có kết quả nổi bật nhất rồi diễn giải p-value và confidence interval như thể S07 được chọn từ trước.

Khi xem nhiều phân khúc, nhiều chỉ số và nhiều cửa sổ thời gian rồi chỉ công bố kết quả đẹp, ta gặp **selective reporting**, **multiple comparisons**, **data snooping** và **winner's curse**. Nếu một phân khúc được chọn chính vì ước lượng của nó lớn bất thường, ước lượng được chọn thường lạc quan hơn tác động thật.

Trong mô-đun **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm định, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ. Bài thuộc chương **Sai lầm thường gặp** này tập trung vào việc **khám phá nhiều phân khúc rồi chỉ báo cáo kết quả nổi bật** và cách sửa quy trình để kết luận thống kê, kinh doanh và nhân quả không bị thổi phồng.

**Toàn bộ nhóm khách hàng, số liệu, chi phí, hiệu ứng và mã trong bài là ví dụ tổng hợp phục vụ học tập.** Các kết quả số được tính để minh họa logic; không đại diện cho một doanh nghiệp hoặc thử nghiệm thực.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện selective reporting, cherry-picking, subgroup fishing, HARKing và p-hacking.
2. Phân biệt khám phá (exploratory) với xác nhận (confirmatory) và nhãn báo cáo tương ứng.
3. Giải thích vì sao p-value đơn lẻ không có cùng ý nghĩa khi được chọn sau hàng chục phép kiểm định.
4. Tính family-wise error rate khi có nhiều kiểm định độc lập dưới global null.
5. Áp dụng các nguyên tắc Bonferroni, Holm và Benjamini–Hochberg (BH/FDR) đúng mục tiêu.
6. Nhận diện hiệu ứng winner's curse và sự bất định sau chọn lọc.
7. Giữ primary overall effect và toàn bộ search space trong kết quả công bố.
8. Phân biệt “có ý nghĩa ở phân khúc A nhưng không ở B” với kiểm định **khác biệt tác động giữa A và B**.
9. Tránh dùng phân khúc tạo sau treatment như thể là moderator có sẵn trước randomization.
10. Xây quy trình giữ holdout/confirmation sample, pre-analysis plan và evidence ledger.
11. Viết code Python/R kiểm tra đa kiểm định mà không che đi những phân khúc còn lại.
12. Đánh giá ý nghĩa kinh tế, rủi ro công bằng và quyền riêng tư của segment report.
13. Giải một bài tập độc lập có dữ liệu, tính toán, điều kiện và đáp án.

## 3. Từ một câu hỏi đúng đến báo cáo sai

Câu hỏi ban đầu có thể hợp lệ:

> “Thông báo nhắc xác nhận booking có tác động khác nhau ở khách hàng mới, quay lại hoặc các nhóm nhu cầu khác nhau không?”

Phân tích sai lệch khi quy trình thực tế là:

1. Tạo nhiều cách chia nhóm.
2. Thử nhiều metric và lookback windows.
3. Sắp xếp theo effect lớn nhất hoặc p-value nhỏ nhất.
4. Giữ một vài kết quả thuận lợi.
5. Bỏ số lượng phép thử và những nhóm không có tác động.
6. Tường thuật phát hiện như giả thuyết được chọn trước.
7. Khuyến nghị triển khai dựa trên ước lượng đã được chọn lọc.

Phân khúc không phải vấn đề. **Lựa chọn theo kết quả rồi không nói cách lựa chọn** mới là vấn đề.

## 4. Những khái niệm dễ bị nhầm

| Khái niệm | Mô tả | Sai lầm cần tránh |
| --- | --- | --- |
| **Subgroup analysis** | Ước lượng kết quả trong từng nhóm | Không phải subgroup nào cũng có power đủ |
| **Exploratory analysis** | Tìm pattern và đặt giả thuyết | Không gọi kết quả khám phá là xác nhận |
| **Selective reporting** | Chỉ công bố một phần kết quả đã thử | Giấu denominator của quá trình tìm kiếm |
| **Cherry-picking** | Chọn số liệu/phạm vi thuận lợi | Không có tiêu chí chọn minh bạch |
| **P-hacking** | Thay cách phân tích để đạt ngưỡng p | Nhầm p nhỏ nhất với bằng chứng độc lập |
| **HARKing** | Đặt giả thuyết sau khi biết kết quả nhưng kể như có từ trước | Làm sai lịch sử nghiên cứu |
| **Winner's curse** | Estimate được chọn có xu hướng bị phóng đại | Lấy effect lớn nhất để forecast thẳng |
| **Multiplicity** | Nhiều cơ hội tìm false positive | Dùng p<0,05 cho từng test mà không xét family |
| **Effect heterogeneity** | Tác động thật có thể khác theo nhóm | Không kết luận chỉ từ p_A<0,05 và p_B≥0,05 |

Các khái niệm liên quan nhưng không đồng nhất. Ví dụ: công bố tất cả 20 kết quả vẫn cần xét multiplicity nếu mục tiêu là 20 khẳng định xác nhận. Ngược lại, dùng BH đúng không cho phép giấu rằng đã thử rất nhiều cách định nghĩa phân khúc ngoài family được công bố.

## 5. Vì sao tìm nhiều phân khúc dễ thấy “điểm sáng”?

Ngay cả khi tất cả treatment effects thật bằng không, các estimate trên mẫu hữu hạn vẫn dao động do sampling noise. Nếu thử nhiều giả thuyết:

- Một vài estimate có thể dương lớn chỉ do may rủi.
- Một vài confidence interval có thể không chứa 0.
- Phân khúc được xếp hạng đầu có thể thay đổi ở lần đo khác.
- Nếu chọn phân khúc theo observed effect, ta đã tạo selection bias ở cấp **ước lượng**.

Điểm cần nhớ: việc kết quả nổi bật được tạo ra bằng quy trình có thể gây sai lệch là một nhận xét về **độ tin cậy của claim**, không phải lời khẳng định rằng mọi phân khúc nổi bật đều là false positive. Có thể có heterogeneity thật; ta cần thiết kế và bằng chứng để phân biệt.

## 6. P-value nói gì và không nói gì?

Một p-value được tính theo một giả thuyết không và mô hình lấy mẫu cụ thể:

\[
p=P(\text{thống kê ít nhất cực đoan như quan sát}
\mid H_0,\ \text{giả định của phép kiểm định}).
\]

Không diễn giải:

- p=0,026 **không có nghĩa** “xác suất tác động bằng 0 là 2,6%”.
- p=0,026 **không có nghĩa** “xác suất kết luận đúng là 97,4%”.
- p<0,05 **không có nghĩa** “tác động đủ lớn để triển khai”.
- p≥0,05 **không chứng minh** “không có tác động”.

Nếu giả thuyết được chọn vì có p-value nhỏ nhất trong một bộ test, phân phối của “p-value được chọn” không giống p-value của một test đơn lẻ được định trước.

## 7. Một family of hypotheses là gì?

**Family** là tập những kiểm định liên quan đến các claim mà ta định rút ra cùng nhau. Ví dụ:

- 20 pre-treatment segments của một thử nghiệm.
- 8 metrics được xem là primary/confirmatory.
- 4 time windows của cùng outcome.
- 12 interaction hypotheses.

Việc định nghĩa family phải theo **câu hỏi và quy trình quyết định**, không phải chọn lại để correction nhẹ nhất. Nếu analyst thử 20 segment definitions, 3 outcomes và 4 windows, số cơ hội tìm kết quả đáng chú ý có thể lên đến \(20\times3\times4=240\), trước cả các subgroup giao nhau.

Không tự động dùng m=240 nếu nhiều test thực sự trùng nhau hoặc phụ thuộc theo cấu trúc phức tạp. Tuy nhiên cũng không được nói “chỉ thử 20” sau khi đã xem cả 240 combinations. Hồ sơ phân tích phải ghi **toàn bộ search space**, các phép thử thực tế và đơn vị family được dùng để kiểm soát lỗi.

## 8. Family-wise error rate (FWER)

Nếu thực hiện \(m\) kiểm định **độc lập**, mỗi test có xác suất false rejection bằng \(\alpha\) khi tất cả null hypotheses đúng, xác suất có ít nhất một false positive là:

\[
FWER=1-(1-\alpha)^m.
\]

Với \(\alpha=0{,}05\) và \(m=20\):

\[
FWER=1-0{,}95^{20}
\approx\boxed{64{,}15\%}.
\]

Đó là xác suất **có ít nhất một false positive** dưới global null trong mô hình 20 phép thử độc lập, không phải xác suất phân khúc S07 được chọn là false positive.

Nếu các test phụ thuộc, không áp dụng công thức trên như một đẳng thức. Giới hạn hợp đơn giản (union bound) cho:

\[
P(\text{ít nhất một false rejection})
\leq\min(1,m\alpha).
\]

Với \(m=20\), bound đơn giản bằng 1 nên khá lỏng; phương pháp hiệu chỉnh cần xét mục tiêu và assumptions về dependence.

## 9. Vì sao “chỉ báo cáo một kết quả” là nguy hiểm?

Hai câu trình bày tưởng giống nhau:

> “Chúng tôi dự đoán trước S07 sẽ được lợi và kiểm định riêng S07 theo analysis plan.”

> “Chúng tôi xem 20 phân khúc rồi chọn S07 vì nó có p-value thấp nhất.”

Cả hai có thể có cùng point estimate và cùng nominal p-value, nhưng **sức mạnh chứng cứ khác nhau**. Trong trường hợp thứ hai, người đọc cần biết quá trình chọn lọc, multiplicity, độ bất định sau chọn và bằng chứng xác nhận độc lập trước khi khẳng định tác động của S07.

Minh bạch không phải chỉ thêm chữ “exploratory” ở cuối slide. Báo cáo phải cho thấy **đã thử những gì và vì sao chọn kết quả này**.

## 10. Ví dụ xuyên suốt: thử nghiệm nhắc xác nhận với 20 phân khúc

Giả sử một platform cho thuê chạy A/B test giả định:

- **Treatment T:** nhắc xác nhận booking mới.
- **Control C:** quy trình hiện tại.
- Randomization 1:1 ở cấp canonical eligible user.
- 20 **phân khúc không giao nhau**, định nghĩa từ thông tin **trước assignment**, mỗi phân khúc gồm **500 C** và **500 T**.
- Tổng cộng **10.000 control** và **10.000 treatment**, không có crossovers trong dữ liệu toy.
- Outcome: user có ít nhất một confirmed booking trong D7 sau assignment.
- Dataset toy đủ D7 maturity, source completeness và một booking user-level flag.
- Người phân tích đã **xem cả 20 phân khúc** và chọn kết quả đẹp nhất để báo cáo.

Ở đây ta **giả định** randomization, identity và measurement hợp lệ chỉ để học thống kê. Không phải mọi nhóm phân khúc trong thực tế đều không giao nhau hoặc được chia đều như vậy.

## 11. Dữ liệu tổng hợp của 20 phân khúc

Mỗi phân khúc đều có **500 C và 500 T**. Số bên dưới là **confirmed users D7**:

| Phân khúc | C confirmed | T confirmed | T−C (user) |
| --- | ---: | ---: | ---: |
| S01 | 50 | 48 | −2 |
| S02 | 50 | 52 | +2 |
| S03 | 50 | 45 | −5 |
| S04 | 50 | 57 | +7 |
| S05 | 50 | 49 | −1 |
| S06 | 50 | 50 | 0 |
| **S07** | **50** | **73** | **+23** |
| S08 | 50 | 42 | −8 |
| S09 | 50 | 58 | +8 |
| S10 | 50 | 51 | +1 |
| S11 | 50 | 49 | −1 |
| S12 | 50 | 55 | +5 |
| S13 | 50 | 44 | −6 |
| S14 | 50 | 56 | +6 |
| S15 | 50 | 47 | −3 |
| S16 | 50 | 53 | +3 |
| S17 | 50 | 50 | 0 |
| S18 | 50 | 46 | −4 |
| S19 | 50 | 54 | +4 |
| S20 | 50 | 51 | +1 |
| **Tổng** | **1.000** | **1.030** | **+30** |

Trong bộ số liệu cố ý được đơn giản hóa này, control có 50 conversions ở từng phân khúc, còn treatment thay đổi nhẹ ở đa số nhóm. S07 đứng đầu theo observed effect. Đây là ví dụ học tập về **hành vi chọn kết quả**, không phải dữ liệu được sinh từ một simulation đã chạy.

## 12. Estimate của phân khúc S07

\[
\widehat p_{C,S07}=\frac{50}{500}=10{,}0\%,\quad
\widehat p_{T,S07}=\frac{73}{500}=14{,}6\%.
\]

\[
\boxed{\widehat\Delta_{S07}=14{,}6\%-10\%
=+4{,}6\ \text{điểm phần trăm (pp)}.}
\]

Uplift tương đối:

\[
\frac{14{,}6\%-10\%}{10\%}
=\boxed{+46\%\ \text{tương đối}}.
\]

Đây là **chênh lệch quan sát**. Trong randomization giả định, có thể dùng để ước lượng treatment effect của một phân khúc được xác định trước. Nhưng S07 được **chọn sau khi xem kết quả** nên phải giải thích selection và multiple testing trước khi coi CI/p-value danh nghĩa là bằng chứng xác nhận.

## 13. Khoảng Wald danh nghĩa của S07

Để minh họa phép tính hai tỷ lệ Bernoulli độc lập:

\[
\widehat{SE}(\widehat\Delta_{S07})=
\sqrt{
\frac{0{,}146(1-0{,}146)}{500}
+
\frac{0{,}10(1-0{,}10)}{500}
}.
\]

\[
=\sqrt{0{,}000249368+0{,}00018}
=\sqrt{0{,}000429368}
\approx0{,}0207212.
\]

Wald interval hai phía 95% **nếu S07 được chỉ định trước**:

\[
0{,}046\pm1{,}96(0{,}0207212)
\approx[0{,}0053865;\ 0{,}0866135].
\]

\[
\boxed{CI_{\text{nominal},S07}\approx
[+0{,}539;\ +8{,}661]\ \mathrm{pp}.}
\]

Vì lựa chọn S07 dựa trên dữ liệu, **đây không phải khoảng 95% đồng thời cho toàn bộ search process**. Nó chỉ là CI danh nghĩa từ một phép tính đã được chọn. Không lấy việc khoảng không chứa 0 làm bằng chứng đủ để triển khai.

## 14. Giá trị p của S07: cần ghi đúng nguồn và số phép thử

Thống kê Wald \(z=\widehat\Delta/\widehat{SE}\):

\[
z_{S07}\approx0{,}046/0{,}0207212
\approx2{,}220.
\]

Với xấp xỉ chuẩn hai phía, nominal p-value vào khoảng **0,0264**. Nó nhỏ hơn 0,05 nhưng được chọn từ một family 20 phân khúc.

Khi áp dụng Bonferroni cho 20 giả thuyết:

\[
p_{\text{Bonferroni},S07}
=\min(1,20\times p_{\text{nominal}})
\approx\boxed{0{,}5284}.
\]

Vì \(0{,}5284>0{,}05\), S07 **không vượt ngưỡng kiểm soát FWER 5% bằng Bonferroni** trong bộ ví dụ này.

Điều này không chứng minh S07 không có effect. Nó nói rằng mức bằng chứng chưa đủ cho **khẳng định xác nhận** theo tiêu chí FWER đã chọn, sau khi tính đến 20 cơ hội tìm ra một kết quả nổi bật.

## 15. Kết quả overall không được biến mất khỏi báo cáo

Tổng hợp tất cả 20 phân khúc không chồng lấn:

\[
\widehat p_C=\frac{1000}{10000}=10{,}0\%,\quad
\widehat p_T=\frac{1030}{10000}=10{,}3\%.
\]

\[
\boxed{\widehat\Delta_{\text{overall}}
=10{,}3\%-10{,}0\%=+0{,}3\ \mathrm{pp}.}
\]

SE và khoảng Wald đơn giản:

\[
SE_{\mathrm{overall}}=
\sqrt{\frac{0{,}1(0{,}9)}{10000}
+\frac{0{,}103(0{,}897)}{10000}}
\approx0{,}004271.
\]

\[
CI_{95\%,\mathrm{overall}}
\approx0{,}003\pm1{,}96(0{,}004271)
\approx[-0{,}00537;\ +0{,}01137].
\]

\[
\boxed{CI_{95\%,\mathrm{overall}}
\approx[-0{,}537;\ +1{,}137]\ \mathrm{pp}.}
\]

Nếu overall effect là primary estimand được định trước, nó cần được báo cáo **trước hoặc cùng** các subgroup explorations. Overall interval chứa cả hiệu ứng âm nhỏ lẫn hiệu ứng dương. Không nên che nó vì S07 nổi bật hơn. Tuy nhiên, **overall gần 0 không chứng minh mọi subgroup đều bằng 0**; heterogeneity thật vẫn có thể tồn tại.

## 16. Tách bốn lớp kết luận

| Lớp | Ví dụ | Bằng chứng cần |
| --- | --- | --- |
| **Quan sát mô tả** | S07 có 14,6% T và 10% C | Source, metric, denominator |
| **Estimate trên subgroup** | Observed difference +4,6 pp | Unit, estimator, uncertainty |
| **Khẳng định sau tìm kiếm** | S07 có tác động khác 0 | Search space, multiple testing/selection |
| **Khuyến nghị kinh doanh** | Chỉ bật T cho S07 | Lợi ích, chi phí, guardrails, validation |

Không nhảy thẳng từ lớp đầu tới lớp cuối. Chữ “significant” không thay được câu hỏi liệu effect được **chọn sau khi nhìn dữ liệu** và có **giá trị kinh tế/ngoại suy** hay không.

## 17. Bonferroni: kiểm soát ít nhất một false rejection

Để kiểm soát FWER ở mức \(\alpha\) trên \(m\) giả thuyết, Bonferroni dùng:

\[
\alpha_{\mathrm{per\ test}}=\alpha/m.
\]

Với 20 phân khúc và \(\alpha=0{,}05\):

\[
\alpha_{\mathrm{per\ test}}=0{,}0025.
\]

Một p-value danh nghĩa 0,0264 **không đạt** 0,0025. Ưu điểm của Bonferroni là kiểm soát FWER mà không cần giả định test độc lập, nếu từng p-value hợp lệ. Hạn chế: khá bảo thủ khi kiểm định nhiều và tương quan, có thể giảm power để phát hiện heterogeneity thật.

Không dùng Bonferroni để biến một exploratory search không ghi nhận đầy đủ thành một confirmatory design hoàn chỉnh. Nó giải quyết một phần multiplicity đã định nghĩa, không tự khắc phục measurement bias, post-treatment selection hoặc data leakage.

## 18. Holm: step-down FWER

Holm thường mạnh hơn hoặc không yếu hơn Bonferroni khi cùng kiểm soát FWER. Sắp xếp p-values:

\[
p_{(1)}\leq p_{(2)}\leq\cdots\leq p_{(m)}.
\]

So sánh tuần tự:

\[
p_{(1)}\stackrel{?}{\leq}\frac{\alpha}{m},
\quad
p_{(2)}\stackrel{?}{\leq}\frac{\alpha}{m-1},\ldots
\]

Dừng lần đầu không đạt; không bác bỏ các giả thuyết còn lại. Trong toy, S07 là p-value nhỏ nhất xấp xỉ 0,0264, đã lớn hơn 0,0025. **Holm không bác bỏ giả thuyết nào** ở FWER 5%.

Đừng bỏ qua bước chọn **family**. Holm chỉ kiểm soát tập kiểm định được đưa vào, không tính tự động những cách chia nhóm đã thử nhưng không ghi.

## 19. Benjamini–Hochberg (BH): kiểm soát FDR

**False discovery rate (FDR)** là kỳ vọng tỷ lệ false discoveries trong số discoveries được tuyên bố, theo quy ước bằng 0 nếu không có discovery.

BH sắp xếp p-values \(p_{(1)}\le\cdots\le p_{(m)}\), rồi tìm \(k\) lớn nhất thỏa:

\[
p_{(k)}\leq\frac{k}{m}q,
\]

với \(q\) là ngưỡng FDR mục tiêu.

Với \(m=20\) và \(q=0{,}05\), ngưỡng ở hạng đầu là \(0{,}0025\). Trong toy, **chỉ S07 có nominal p<0,05** và p≈0,0264; các test còn lại đều lớn hơn 0,05. Vì thế **BH không bác bỏ giả thuyết nào** tại q=5%.

BH kiểm soát FDR dưới các điều kiện thích hợp như p-values hợp lệ và independence hoặc một số dạng positive dependence. Với dependence tùy ý, cần phương pháp thích hợp hơn hoặc thiết kế resampling/permutation; không tự nhận BH luôn bảo đảm cùng mức kiểm soát cho mọi cách tạo segment.

## 20. FWER và FDR phục vụ mục tiêu khác nhau

| Vấn đề | FWER | FDR |
| --- | --- | --- |
| **Mục tiêu** | Xác suất có ≥1 false rejection | Kỳ vọng tỷ lệ false discoveries |
| **Ví dụ phương pháp** | Bonferroni, Holm | BH; phương pháp khác theo dependence |
| **Phù hợp khi** | Mỗi false claim có hậu quả lớn; cần rất thận trọng | Sàng lọc nhiều giả thuyết để nghiên cứu tiếp |
| **Đánh đổi** | Có thể bảo thủ, giảm power | Cho phép một tỷ lệ false discoveries có kiểm soát |
| **Không bảo đảm** | Estimate không bị chọn lọc/phóng đại | Mỗi discovery riêng lẻ có 95% xác suất đúng |

Chọn mục tiêu trước khi đọc kết quả. Với quyết định ảnh hưởng lớn đến quyền lợi khách hàng hoặc rủi ro tài chính, FWER/confirmatory design có thể được ưu tiên. Với hàng trăm gene/features hoặc ý tưởng nghiên cứu, FDR có thể hữu ích, nhưng cần xác nhận trước triển khai.

## 21. BH-adjusted p-values (q-values) cần đọc cẩn thận

Một bảng BH-adjusted p-values có thể giúp trình bày kết quả nhiều test, nhưng:

- Nó phụ thuộc toàn bộ tập p-values đưa vào và thứ tự của chúng.
- Không thể tính chính xác adjusted p-value của S07 khi chỉ biết mỗi p-value S07 mà không biết những p-values còn lại.
- Không phải “xác suất S07 là false discovery”.
- Không sửa lỗi chọn subgroup dựa trên post-treatment outcome.

Trong bộ toy có đủ 20 counts, người học có thể tính lại tất cả p-values và BH adjustment bằng Python/R. Không tùy tiện gắn một q-value cho S07 khi thiếu family.

## 22. “Đạt ở A, không đạt ở B” không chứng minh A khác B

Ví dụ analyst nhận thấy:

- Nhóm A: treatment effect +4 pp, p=0,04.
- Nhóm B: treatment effect +2 pp, p=0,10.

Kết luận “treatment chỉ hiệu quả ở A” **không theo sau** từ hai p-values. Cần trực tiếp kiểm định:

\[
H_0:\tau_A-\tau_B=0.
\]

Với các subgroup độc lập và estimator thích hợp:

\[
\widehat\Delta_{\mathrm{interaction}}
=\widehat\tau_A-\widehat\tau_B,
\]

\[
SE(\widehat\Delta_{\mathrm{interaction}})
\approx\sqrt{SE(\widehat\tau_A)^2+SE(\widehat\tau_B)^2}.
\]

Nếu chung đơn vị, overlap hoặc model phức tạp, phải dùng covariance/design-specific inference. **Kiểm định interaction** giúp trả lời câu hỏi khác biệt tác động; **các p-values riêng lẻ** trả lời câu hỏi từng effect khác 0. Cả hai vẫn chịu multiple testing nếu đã xem rất nhiều interactions.

## 23. Interaction mô hình hồi quy

Khi segment S là biến **trước treatment** và T là random assignment, một mô hình tuyến tính minh họa:

\[
Y_i=\beta_0+\beta_1T_i+\beta_2S_i
+\beta_3(T_i\times S_i)+\epsilon_i.
\]

- \(\beta_1\): treatment contrast ở nhóm tham chiếu S=0 theo model.
- \(\beta_3\): **chênh lệch treatment contrast giữa S=1 và S=0**.
- \(\beta_1+\beta_3\): treatment contrast tại S=1 theo mô hình.

Nếu outcome là binary và dùng linear probability model, cần standard errors phù hợp; nếu dùng logistic regression, interaction trên log-odds scale **không bằng** interaction trên probability/risk difference scale. Chọn effect scale theo câu hỏi nghiệp vụ, không diễn giải hệ số logistic interaction như pp.

Với nhiều segment, cần định trước family interactions và chỉnh multiplicity hoặc dùng mô hình hierarchical phù hợp.

## 24. Phân khúc trước hay sau treatment?

Một moderator phù hợp cho subgroup effect thường được đo **trước assignment**, ví dụ:

- Khách hàng mới/quay lại tại thời điểm assignment.
- Market hoặc loại thiết bị có trước rollout.
- Lịch sử booking trong cửa sổ trước t0.
- Segment từ mô hình score đã đóng băng trước assignment.

Các nhóm sau treatment như:

- Người đã mở notification.
- Người đã click CTA.
- Người đã phát sinh booking.
- Người còn active ở D7.
- Người đạt milestone do feature gây ra.

không thể được dùng tùy tiện như phân khúc so sánh causal treatment effects. Điều kiện hóa theo biến post-treatment có thể chọn mẫu, chặn mediator hoặc mở collider path. Nếu cần nghiên cứu exposure/adoption, đặt **estimand mới** và chọn phương pháp phù hợp.

## 25. Simpson's paradox và thay đổi mix

Giả sử treatment overall có conversion cao hơn vì có tỷ trọng khách quay lại lớn hơn. Trong từng nhóm khách mới và quay lại, treatment lại có conversion thấp hơn. Đây là một dạng **Simpson's paradox**.

Điểm cần lưu ý:

1. Kiểm tra tỷ lệ và **denominator từng segment**, không chỉ sorted effect.
2. Phân biệt mix được randomize/stratified với mix thay đổi do selection.
3. Nếu chuẩn hóa, ghi population weights và vì sao chọn.
4. Không tự ghép subgroup rate của các thời kỳ khác nhau.
5. Không dùng subgroup tạo từ hành vi sau treatment để “chữa” Simpson mà gây bias mới.

Việc chia nhóm có thể giúp hiểu nguyên nhân của aggregate pattern nhưng cũng có thể tạo nhiều opportunities for false positives. Cần cả tư duy thống kê lẫn định nghĩa causal graph.

## 26. Winner's curse: estimate được chọn thường quá lạc quan

Giả sử effect thật của 20 phân khúc đều bằng 0 nhưng estimated effects dao động quanh 0. Sau khi xếp hạng, phân khúc đứng đầu có xu hướng nhận **sai số ngẫu nhiên dương lớn nhất**.

Với một estimate:

\[
\widehat\tau_j=\tau_j+\epsilon_j.
\]

Khi chọn:

\[
j^\ast=\arg\max_j\widehat\tau_j,
\]

thì:

\[
\widehat\tau_{j^\ast}
=\tau_{j^\ast}+\epsilon_{j^\ast},
\]

trong đó selection ưu tiên các trường hợp \(\epsilon_{j^\ast}\) lớn. Vì vậy observed top effect thường **không phải forecast tốt** cho rollout tiếp theo.

Selection làm tăng độ lớn estimate được chọn ngay cả khi bias của từng estimator chưa chọn bằng 0. Đây là lý do **confirmation sample** và shrinkage có giá trị.

## 27. Confidence interval sau chọn lọc

Một nominal CI 95% được dựng cho một hypothesis **cố định trước khi nhìn data** có coverage theo mô hình lấy mẫu đã nêu. Nếu ta chọn hypothesis có z-score lớn nhất rồi dựng CI thông thường, coverage **có điều kiện trên việc được chọn** có thể thấp hơn mức mong muốn.

Có nhiều cách xử lý với mục tiêu khác nhau:

- Simultaneous confidence intervals kiểm soát coverage cho cả family.
- Selection-aware/selective inference nếu quy tắc lựa chọn được mô hình hóa.
- Independent confirmatory sample với hypothesis được khóa trước khi xem sample đó.
- Hierarchical shrinkage cho **ước lượng ổn định hơn**, nhưng phải kiểm tra model assumptions và phân biệt estimation với multiplicity control.

Không cho rằng “chạy bootstrap trên subgroup đã chọn” tự động chữa selection bias. Nếu resampling không phản ánh **toàn bộ quá trình chọn nhóm**, nó có thể đánh giá sai uncertainty; ngay cả khi phản ánh selection, mục tiêu inference phải được định nghĩa rõ.

## 28. Shrinkage và partial pooling

Khi nhiều segment nhỏ và noisy, một mô hình hierarchical có thể **kéo ước lượng cực đoan về phân phối chung**:

\[
\widehat\tau_j^{\mathrm{shrink}}
\approx w_j\widehat\tau_j+
(1-w_j)\widehat\mu,
\]

với \(w_j\) phụ thuộc độ chính xác của segment và mô hình đã chọn.

Ý tưởng:

- Nhóm ít dữ liệu được shrink mạnh hơn.
- Nhóm lớn có evidence rõ ràng được shrink ít hơn.
- Kết quả thường ổn định hơn so với xếp hạng raw effects.

Tuy nhiên, shrinkage **không thay thế** randomization, source QA, pre-specification hoặc external validation. Một mô hình hierarchical được chỉnh sau khi xem dữ liệu cũng cần provenance và diagnostics.

## 29. Sample splitting: khám phá trên A, xác nhận trên B

Một quy trình hiệu quả:

1. Tách dữ liệu thành discovery và confirmation **trước khi tìm pattern**.
2. Trên discovery, thử nhiều segment definitions và đề xuất giả thuyết.
3. Khóa segment rule, metric, estimator, direction và correction plan.
4. Trên confirmation **chưa từng được xem**, kiểm định đúng giả thuyết đã khóa.
5. Báo effect/CI và decision rule dựa trên confirmation.
6. Giữ history của những hypothesis không qua confirmation.

Đơn vị tách phải phù hợp:

- User-level independence: tách theo canonical user, không theo event của cùng user.
- Cluster randomization: có thể cần tách theo cluster.
- Time dependence: tách theo thời gian nhưng kiểm soát drift/seasonality và không để future leakage.
- Segment training: không học segment rule từ confirmation labels.

Nếu đã mở confirmation để sửa hypothesis nhiều lần, confirmation không còn độc lập. Cần phân bổ thêm sample hoặc điều chỉnh thiết kế.

## 30. Pre-analysis plan và đăng ký phân khúc trước

Trước khi mở dữ liệu outcome, nên ghi:

- Primary overall metric/estimand và time window.
- Các subgroup hypotheses **confirmatory** cụ thể.
- Định nghĩa segment từ pre-treatment attributes.
- Thứ tự ưu tiên/giả thuyết định hướng.
- Đơn vị randomization, inference và SE.
- Family of tests và correction method.
- Sample size, power/MDE và stopping rule.
- Missing-data, exclusion và data-maturity rules.
- Guardrails và economic decision thresholds.
- Các phép thử exploratory được phép nhưng không là claim chính.

Không cần “cấm khám phá”. Cần **phân biệt rõ khám phá để học với xác nhận để quyết định**.

## 31. Luồng phân tích chống selective reporting

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và primary estimand"] --> B["Kế hoạch trước khi xem outcome"]
    B --> C["Audit assignment, metric, source"]
    C --> D["Primary overall result"]
    D --> E["Công bố toàn bộ family subgroup tests"]
    E --> F["Multiplicity, interaction và uncertainty"]
    F --> G{"Subgroup đã được định trước?"}
    G -->|Có| H["Confirmatory inference theo plan"]
    G -->|Không| I["Exploratory: khóa hypothesis để xác nhận độc lập"]
    H --> J["Economic/guardrail review"]
    I --> J
    J --> K["Decision log và follow-up"]
~~~

Ngay cả một segment được định trước vẫn cần source QA và inference phù hợp. Nếu một segment được phát hiện từ exploration, hãy gắn nhãn rõ và dùng confirmation thay vì âm thầm thay lịch sử.

## 32. Ví dụ: chi phí có thể đổi khuyến nghị

Giả định minh họa, tách bạch với dữ liệu xác nhận:

- Contribution margin **200.000 VNĐ** trên mỗi *incremental* confirmed user.
- Treatment cost **1.000 VNĐ** trên mỗi user được gán treatment, kể cả không converted.
- 20 segment, mỗi segment có 500 treatment users; tổng 10.000 treatment users.
- Chưa tính fixed cost, cannibalization, refund/cancel, capacity, supply hoặc effect drift.

Ngưỡng hòa vốn:

\[
\Delta_{\mathrm{BE}}=
\frac{1000}{200000}
=0{,}005=\boxed{+0{,}5\ \mathrm{pp}}.
\]

Tính theo **overall point estimate**:

\[
\widehat{Incremental}_{\mathrm{overall}}
=10000(0{,}003)=30\ \text{users}.
\]

\[
\widehat{Gross\ contribution}=30(200000)
=6\ \text{triệu VNĐ}.
\]

\[
Cost=10000(1000)=10\ \text{triệu VNĐ},
\]

\[
\boxed{Net_{\mathrm{point,overall}}=-4\ \text{triệu VNĐ}.}
\]

Những phép tính này là **projection từ chênh lệch quan sát với kinh tế giả định**, không phải lợi nhuận nhân quả đã kiểm toán. Overall point effect +0,3 pp còn thấp hơn hurdle +0,5 pp; CI overall rộng nên cần xét uncertainty, chưa thể kết luận chắc chắn net âm.

## 33. Vì sao forecast riêng S07 theo observed effect có thể quá cao?

Nếu dùng ngay S07:

\[
500(0{,}046)=23\ \text{estimated incremental users},
\]

\[
23(200000)-500(1000)
=\boxed{+4{,}1\ \text{triệu VNĐ point net}}.
\]

Đó là **point projection có điều kiện** nếu effect quan sát được giữ nguyên. Nhưng S07 được chọn vì effect lớn nhất của 20 tests, nên con số +4,6 pp và +4,1 triệu VNĐ có thể bị winner's curse.

Hành động phù hợp:

- Không xem +4,1 triệu như expected profit đã được xác nhận.
- Khóa định nghĩa S07 từ pre-treatment attributes.
- Chạy confirmation sample hoặc thử nghiệm lặp lại với tiêu chí trước định.
- Đánh giá guardrails và effect heterogeneity trước khi rollout.
- Ước lượng full net uncertainty gồm margin/cost/supply nếu dùng để quyết định đầu tư.

## 34. Khoảng net overall chỉ mang tính điều kiện

Với \(N=10000\) treatment users, margin và cost giả định cố định:

\[
Net(\Delta)=10000(200000\Delta-1000).
\]

Thay hai cận CI overall \([-0{,}0053706;\ 0{,}0113706]\):

\[
\boxed{Net_{\mathrm{effect\ CI\ transformed}}
\approx[-20{,}74;\ +12{,}74]\ \text{triệu VNĐ}.}
\]

Khoảng này **chỉ chuyển đổi uncertainty của effect ước lượng**, không bao gồm uncertainty của margin, treatment cost, customer mix, refunds, capacity hay effect ở thị trường mới. Không được gọi đây là full profit forecast interval.

## 35. Power và minimum detectable effect (MDE)

Subgroup nhỏ có sample size thấp, SE cao và confidence interval rộng. Việc chia một RCT đủ power ở cấp overall thành 20 subgroup không bảo đảm từng nhóm đủ power.

Một power plan cần:

- Baseline conversion trong từng segment.
- Size dự kiến ở treatment/control.
- MDE có ý nghĩa kinh doanh.
- Variance/cluster design và allocation ratio.
- Multiplicity strategy, alpha và power mục tiêu.
- Thời gian cần để cohort đủ outcome maturity.

Power thấp tạo hai rủi ro: bỏ sót heterogeneity thật và **estimate được chọn từ những lần trúng may mắn có xu hướng lớn quá mức**. Đừng chỉ chọn phân khúc có số đếm nhỏ nhưng effect lớn rồi xem đó là cơ hội chắc chắn.

## 36. Đừng biến segment discovery thành một thuật toán triển khai mù

Một rule nguy hiểm:

> “Cứ mỗi tuần chọn top 3 segment có uplift cao nhất và bật feature cho họ.”

Nếu rule không có confirmation, cost model, governance hoặc guardrails, nó có thể liên tục chạy theo noise và thay đổi phân khúc được ưu tiên. Thậm chí phân khúc được tạo bởi kênh/thiết bị có thể gây fairness hoặc privacy risk.

Một rule có kiểm soát cần:

1. Mô tả mục tiêu và economic threshold.
2. Định nghĩa segment trước outcome trong kỳ được đánh giá.
3. Chỉ rõ discovery vs confirmation.
4. Có minimum sample size và quality gates.
5. Xử lý multiplicity và selection.
6. Có guardrails, fairness/disclosure review.
7. Có monitoring và rollback.
8. Có owner và decision log.

## 37. Python: tái tính đủ 20 phân khúc

Đoạn mã minh họa dữ liệu giả định của mục 11. Nó không đọc dữ liệu cá nhân và **không được thực thi trong bài học**.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests

t_confirmed = [
    48, 52, 45, 57, 49, 50, 73, 42, 58, 51,
    49, 55, 44, 56, 47, 53, 50, 46, 54, 51,
]

df = pd.DataFrame({
    "segment": [f"S{i:02d}" for i in range(1, 21)],
    "n_c": 500,
    "y_c": 50,
    "n_t": 500,
    "y_t": t_confirmed,
})

df["p_c"] = df["y_c"] / df["n_c"]
df["p_t"] = df["y_t"] / df["n_t"]
df["rd"] = df["p_t"] - df["p_c"]
df["se"] = np.sqrt(
    df["p_t"] * (1 - df["p_t"]) / df["n_t"]
    + df["p_c"] * (1 - df["p_c"]) / df["n_c"]
)
df["p_nominal"] = 2 * norm.sf(np.abs(df["rd"] / df["se"]))
df["ci_lo_nominal"] = df["rd"] - 1.96 * df["se"]
df["ci_hi_nominal"] = df["rd"] + 1.96 * df["se"]

for method in ["bonferroni", "holm", "fdr_bh"]:
    _, adjusted, _, _ = multipletests(
        df["p_nominal"], alpha=0.05, method=method
    )
    df[f"p_{method}"] = adjusted
    df[f"reject_{method}"] = adjusted <= 0.05

overall_c = df["y_c"].sum() / df["n_c"].sum()
overall_t = df["y_t"].sum() / df["n_t"].sum()
overall_rd = overall_t - overall_c

assert df["y_c"].sum() == 1000
assert df["y_t"].sum() == 1030
assert np.isclose(overall_rd, 0.003)
assert np.isclose(df.loc[df["segment"] == "S07", "rd"].iloc[0], .046)
assert not df["reject_bonferroni"].any()
assert not df["reject_holm"].any()
assert not df["reject_fdr_bh"].any()

print(df.sort_values("p_nominal").to_string(index=False))
print({
    "segments_tested": len(df),
    "overall_control_rate": overall_c,
    "overall_treatment_rate": overall_t,
    "overall_risk_difference": overall_rd,
})
~~~

**Điểm quan trọng trong code:** DataFrame giữ **toàn bộ 20 hàng**, có cả p-values không nổi bật và kết quả hiệu chỉnh. Không lấy dòng đầu tiên rồi xóa 19 hàng còn lại khi xuất báo cáo.

## 38. R: cùng bộ số liệu, cùng family tests

~~~r
t_confirmed <- c(
  48,52,45,57,49,50,73,42,58,51,
  49,55,44,56,47,53,50,46,54,51
)

df <- data.frame(
  segment = sprintf("S%02d", 1:20),
  n_c = rep(500, 20),
  y_c = rep(50, 20),
  n_t = rep(500, 20),
  y_t = t_confirmed
)

df$p_c <- df$y_c / df$n_c
df$p_t <- df$y_t / df$n_t
df$rd <- df$p_t - df$p_c
df$se <- sqrt(
  df$p_t * (1-df$p_t)/df$n_t +
  df$p_c * (1-df$p_c)/df$n_c
)
df$p_nominal <- 2 * pnorm(-abs(df$rd/df$se))
df$p_bonferroni <- p.adjust(df$p_nominal, method="bonferroni")
df$p_holm <- p.adjust(df$p_nominal, method="holm")
df$p_bh <- p.adjust(df$p_nominal, method="BH")

stopifnot(
  sum(df$y_c)==1000,
  sum(df$y_t)==1030,
  abs(df$rd[7]-.046)<1e-12,
  !any(df$p_bonferroni<=.05),
  !any(df$p_holm<=.05),
  !any(df$p_bh<=.05)
)

print(df[order(df$p_nominal), ], row.names=FALSE)
cat("Overall RD pp:",
    100*(sum(df$y_t)/sum(df$n_t)
         -sum(df$y_c)/sum(df$n_c)), "\n")
~~~

Hai ngôn ngữ tái tính cùng công thức, không tạo thêm sample hoặc kiểm chứng causal design. Nếu kết quả khác nhau, cần kiểm data definition, method, package và numeric tolerance, không chọn output thuận lợi hơn.

## 39. SQL: giữ grain user và report mọi segment

Giả sử warehouse có các bảng đã được phép:

- experiment_assignments: một hàng cho mỗi canonical user/experiment với assignment, arm, segment **được đóng băng trước assignment**.
- confirmed_booking_facts: authoritative confirmed booking events, có thể nhiều booking một user.

SQL dưới đây minh họa cú pháp PostgreSQL; tên bảng/trường và tham số phải thay theo contract thực tế.

~~~sql
WITH eligible AS (
    SELECT
        a.user_id,
        a.arm,
        a.segment_at_assignment AS segment,
        a.assigned_at
    FROM experiment_assignments a
    WHERE a.experiment_id = :experiment_id
      AND a.eligible_flag = TRUE
      AND a.assigned_at + INTERVAL '7 days' <= :data_as_of
),
user_outcomes AS (
    SELECT
        e.user_id,
        e.arm,
        e.segment,
        CASE WHEN EXISTS (
            SELECT 1
            FROM confirmed_booking_facts b
            WHERE b.user_id = e.user_id
              AND b.confirmed_at >= e.assigned_at
              AND b.confirmed_at < e.assigned_at
                                   + INTERVAL '7 days'
              AND b.is_test_booking = FALSE
        ) THEN 1 ELSE 0 END AS confirmed_d7
    FROM eligible e
)
SELECT
    segment,
    arm,
    COUNT(*) AS assigned_users,
    SUM(confirmed_d7) AS confirmed_users,
    AVG(confirmed_d7 * 1.0) AS confirmed_rate
FROM user_outcomes
GROUP BY segment, arm
ORDER BY segment, arm;
~~~

**Gates trước query:** assignment phải duy nhất theo user/experiment, segment không null hoặc có chính sách xử lý rõ, control/treatment coverage được đối soát, snapshot/watermark đã complete, mỗi user thuộc một segment theo contract. Câu lệnh không âm thầm dedup khi assignment trùng; nếu có trùng, dừng và điều tra. Không lấy COUNT(*) sau join booking 1-n mà coi là số user.

SQL tạo bảng đủ mọi segment, **không có ORDER BY uplift LIMIT 1** làm biến mất 19 kết quả.

## 40. Python: mô phỏng rủi ro nhiều phép thử

Ví dụ dưới đây mô phỏng 20 p-values đồng đều độc lập dưới global null để minh họa \(1-0{,}95^{20}\). Đây là một mô hình lý tưởng, **không phải mô phỏng đầy đủ** A/B test có correlations, small samples hoặc phân khúc overlap.

~~~python
import numpy as np

SEED = 20261215
N_REPLICATIONS = 100_000
M_TESTS = 20
ALPHA = 0.05

rng = np.random.default_rng(SEED)
p_values = rng.uniform(0, 1, size=(N_REPLICATIONS, M_TESTS))

at_least_one_nominal = (p_values < ALPHA).any(axis=1)
at_least_one_bonf = (p_values < ALPHA / M_TESTS).any(axis=1)

theoretical_fwer = 1 - (1 - ALPHA)**M_TESTS
print({
    "nominal_family_fwer_simulated": at_least_one_nominal.mean(),
    "nominal_family_fwer_theoretical": theoretical_fwer,
    "bonferroni_any_rejection_simulated": at_least_one_bonf.mean(),
})
~~~

Không trích một giá trị simulated cụ thể nếu chưa thực sự chạy. Công thức lý thuyết ở mục 8 mới là kết quả có thể xác định trước của mô hình uniform independent p-values.

## 41. Phụ thuộc giữa các kiểm định khi segment chồng lấn

Thực tế các segment thường giao nhau:

- User mới dùng iOS có thể đồng thời thuộc market A.
- Người đã quay lại có thể thuộc nhóm high-intent.
- Cùng user xuất hiện ở phân khúc theo device, channel, age band và acquisition cohort.
- Nhiều metric dùng chung numerator hoặc cùng users.

Khi đó p-values có dependence. Công thức \(1-(1-\alpha)^m\) ở mục 8 chỉ là minh họa cho **các kiểm định độc lập**. Các phương pháp như Bonferroni/Holm vẫn có đặc tính kiểm soát FWER với p-values hợp lệ mà không cần các test độc lập, nhưng BH phụ thuộc điều kiện cụ thể.

Nếu muốn dùng permutation hoặc max-statistic procedure để tận dụng dependence, cần tái tạo đúng cơ chế assignment và **toàn bộ quá trình chọn phân khúc/thống kê**. Permute từng row event một cách tùy tiện khi randomization ở cấp user/market sẽ cho null distribution sai.

## 42. Nhiều lần “nhìn kết quả” cũng là multiplicity

Không chỉ 20 phân khúc; analyst còn có thể xem dashboard ở D1, D3, D5, D7, D14 và dừng khi p-value nhỏ hơn 0,05. Đây là **optional stopping/peeking** nếu thiết kế không có cơ chế inference phù hợp.

Giải pháp:

- Fixed horizon và fixed analysis time theo pre-analysis plan.
- Group-sequential boundaries/alpha spending phù hợp nếu cần interim looks.
- Always-valid methods khi được thiết kế và triển khai đúng.
- Separate safety monitoring khỏi efficacy claim.
- Log mọi lần xem và lý do thay đổi protocol.

Không đợi p-value đẹp rồi gọi thời điểm đó là “kỳ cuối”. Safety stop có thể cần hành động trước nhưng không cho phép tự động diễn giải interim efficacy như final confirmatory result.

## 43. Nhiều time windows và nhiều metric

Giả sử một notification không có tác động rõ đến D7 primary conversion, nhưng analyst thử:

- Open rate, click rate, booking started, booking confirmed, completed rental.
- D1, D3, D7, D14, D30.
- User-level và session-level denominator.
- First touch, last touch, exposed-only.

Nếu chỉ giữ D3 clicked-session conversion của một nhóm, không còn là câu hỏi ban đầu. Cần ghi:

1. Câu hỏi và primary estimand từ đầu.
2. Những outcome khác được xem là secondary/exploratory.
3. Time window và denominator từng metric.
4. Mức liên quan/dependence giữa các tests.
5. Family/correction hoặc sự xác nhận độc lập.

Một “finding” có thể hữu ích để hiểu funnel nhưng không tự chuyển thành incremental confirmed booking.

## 44. Các cách vô tình mở rộng search space

Ngoài các phép kiểm định có tên, còn những lựa chọn:

- Đổi cutpoint của RFM hoặc customer value score.
- Tạo nhóm top 10%, 20%, 30% sau khi nhìn kết quả.
- Chia lại tenure 7/14/30/60 ngày.
- Bỏ một market “bất thường” sau khi thấy effect.
- Thử one-sided thay vì two-sided sau khi biết dấu.
- Chọn giữa Wald, Fisher exact và regression tùy p-value.
- Giữ/loại null/missing theo phương án cho kết quả lớn nhất.
- Đổi định nghĩa “confirmed” hoặc time origin.
- Chọn một trong nhiều model feature importances để dựng segment.

Đây là **researcher degrees of freedom**. Không thể lượng hóa multiplicity chỉ bằng cách đếm số tên segment cuối cùng nếu nhiều đường tìm kiếm bị bỏ khỏi log. Cần giữ query history, analyst notes và những lựa chọn đã thử.

## 45. Heterogeneity thật không phải lúc nào cũng cần “significant subgroup”

Đôi khi mục tiêu là **ra quyết định theo expected utility**, không phải tuyên bố tất cả từng subgroup có p<0,05. Một khung decision analysis có thể dùng:

- Point estimates kèm uncertainty.
- Hierarchical/shrinkage estimates.
- Incremental contribution và cost.
- Risk tolerance, guardrails, capacity.
- Giá trị của việc thử nghiệm thêm (value of information).

Tuy vậy, một quyết định dựa trên mô hình dự báo lợi ích vẫn phải ghi việc lựa chọn và kiểm định ngoài mẫu. Không dùng bài toán tối ưu hóa làm đường vòng để tuyên bố finding đã được xác nhận thống kê.

## 46. Cách báo cáo đầy đủ mà không nhấn chìm người đọc

Một executive readout tốt có ba tầng:

| Tầng | Nội dung bắt buộc |
| --- | --- |
| **Executive summary** | Primary overall effect, CI, decision gate, số subgroup đã thử, trạng thái exploratory/confirmatory |
| **Subgroup overview** | Bảng/forest plot tất cả subgroup, sample size, effect, interval, adjusted inference |
| **Appendix/audit** | Search history, metric versions, query/source snapshot, alternative specifications, excluded/failed tests |

Có thể làm nổi bật S07 như **hypothesis cần kiểm tra**, nhưng không xóa 19 nhóm còn lại hoặc viết “đã xác nhận” nếu inference không cho phép.

## 47. Bảng readout đúng cho ví dụ chính

| Chỉ số | Giá trị toy | Cách diễn giải |
| --- | ---: | --- |
| Primary overall C | 1.000/10.000 = 10,0% | Tham chiếu |
| Primary overall T | 1.030/10.000 = 10,3% | Tăng +0,3 pp |
| Overall CI 95% | [−0,537; +1,137] pp | Chưa có bằng chứng chính xác về direction |
| Số segment được xem | **20** | Search space đã thực hiện trong toy |
| Segment nổi bật nhất | S07: C50/500; T73/500 | Được chọn **sau khi xem** |
| S07 effect | +4,6 pp; +46% tương đối | Estimate được chọn |
| S07 nominal p | ≈0,0264 | Không phải adjusted inference |
| S07 Bonferroni p | ≈0,5284 | Không qua FWER 5% |
| Holm / BH | Không rejection ở mức 5% | Theo family 20 đã ghi |
| Economic hurdle | +0,5 pp | Giả định margin/cost |
| Overall point net | −4,0 triệu VNĐ | Point projection, không phải final profit |
| Next action | Khóa S07; independent confirmation | Không rollout chỉ vì S07 đứng đầu |

Nên lưu full table 20 nhóm ở appendix/machine-readable artifact và chỉ tóm tắt nhóm nổi bật trong executive view kèm số lượng tests, correction và trạng thái.

## 48. Trường hợp không nên hiệu chỉnh một family mơ hồ

Không phải cứ chia nhóm là phải nhân p-value với tổng mọi phân tích tổ chức từng làm. Ví dụ:

- Một **primary hypothesis duy nhất** được định trước, không có tìm kiếm để chọn hypothesis, được đánh giá bằng test đúng protocol.
- Một report **thuần mô tả** không hề đưa ra các confirmatory claims, nhưng vẫn phải ghi uncertainty và selection.
- Một secondary descriptive chart được dùng để đề xuất hypothesis cho thử nghiệm khác.

Khi có nhiều claims confirmatory trong cùng decision process, xác định family và phương pháp kiểm soát. Khi phân tích thuần exploratory, minh bạch search process và dùng confirmation độc lập trước claim mạnh. Không nên tạo ra một “m thần kỳ” tùy ý để làm bộ số đẹp hơn hoặc xấu hơn.

## 49. Các chỉ số business và guardrail không phải bằng chứng thay thế

Một subgroup có effect point dương có thể:

- Không đủ profitability sau chi phí.
- Tăng support contacts/refunds.
- Khiến inventory bị tranh giành và ảnh hưởng control.
- Gây bất lợi cho một nhóm khác.
- Có baseline khác do selection.
- Không đủ exposure hoặc data maturity.

Trong báo cáo, hãy đặt primary effect cùng:

- Contribution/GMV/revenue definitions.
- Cost per assigned/exposed user.
- Guardrail effect và uncertainty.
- Source completeness và late events.
- Fairness hoặc customer harm checks phù hợp.

Không chọn một metric tốt để “bù” cho guardrail nguy hiểm nếu policy yêu cầu dừng/điều tra.

## 50. Tránh phân khúc nhỏ có nguy cơ tái nhận diện

Subgroup fishing có thể tạo các cell rất nhỏ: một market hiếm, một dòng thiết bị hiếm, một nhóm khách có thuộc tính kết hợp đặc biệt. Ngoài vấn đề thống kê (SE lớn), còn có rủi ro tiết lộ cá nhân.

Thực hành:

1. Xác định ngưỡng/minimum cell size theo policy.
2. Aggregate hoặc suppress cell không đủ an toàn.
3. Không đưa raw IDs/PII vào appendix.
4. Giới hạn drill-down/export và phép lấy hiệu qua nhiều filter.
5. Kiểm tra purpose, permission và access trước khi thêm thuộc tính nhạy cảm.
6. Báo rằng một số subgroup bị suppress, không giả vờ chúng không được xem.

Không thu thập thuộc tính nhạy cảm chỉ để tăng số lượng segment khi không có mục đích/quyền phù hợp.

## 51. Fairness và subgroup monitoring

Phân tích theo subgroup có thể cần thiết để phát hiện bất lợi cho các nhóm người dùng. **Kiểm soát multiplicity không phải lý do bỏ kiểm tra safety/fairness**.

Phân biệt:

- **Exploratory discovery:** phát hiện rủi ro mới cần điều tra.
- **Pre-specified safety monitoring:** ngưỡng cảnh báo được xác lập vì hậu quả cao.
- **Confirmatory efficacy claim:** yêu cầu thiết kế/kiểm định và uncertainty rõ.

Một tín hiệu safety nghiêm trọng có thể yêu cầu dừng hoặc kiểm tra ngay theo quy trình, không chờ p đã điều chỉnh đạt 0,05. Nhưng trong báo cáo cần ghi rằng đây là **safety response**, không phải chứng minh causal effect bằng phép kiểm định confirmatory.

## 52. Dùng AI để khám phá segment không miễn trừ selection

AI có thể tự sinh:

- Hàng trăm rules dựa trên RFM, device, channel, market.
- Clusters học từ hành vi.
- Decision trees tìm interactions.
- Những tiêu đề báo cáo nghe thuyết phục cho top winners.

Nếu AI tìm kiếm trên cùng outcome rồi xuất chỉ top 5 rules, đây vẫn là một search procedure. Ghi:

- Dữ liệu/model/feature cutoff mà AI được dùng.
- Prompt, code/model version nếu ảnh hưởng kết quả.
- Tổng số rules/candidates thực sự được thử.
- Biến nào đo trước/sau treatment.
- Cách rank, prune và select.
- Validation data được giữ độc lập hay không.
- Human reviewer và decision owner.

Không nhờ AI tạo câu chuyện hậu nghiệm rồi trình bày như giả thuyết ban đầu của nhóm.

## 53. Prompt phản biện báo cáo “chỉ có nhóm thắng”

Prompt minh họa, chỉ gửi aggregate/synthetic data hoặc thông tin được phép:

~~~text
Bạn là reviewer thống kê độc lập.
Tôi có báo cáo A/B test chọn ra một subgroup nổi bật.

Hãy yêu cầu các thông tin còn thiếu:
1. Primary overall estimand, metric, sample size và CI?
2. Tổng số segment definitions, outcomes, windows,
   model variants và lần xem interim?
3. Những subgroup được chọn trước hay sau khi thấy outcome?
4. Có pre-/post-treatment selection không?
5. Multiplicity strategy và giả định dependence?
6. Có direct interaction test không?
7. Confirmatory holdout/replication đã đủ độc lập chưa?
8. Winner's curse ảnh hưởng projection thế nào?
9. Guardrails, privacy, fairness và economics?

Phân biệt fact, giả định và hypothesis.
Không bịa nguồn, test result hoặc claim rằng đã chạy code.
Đề xuất một readout đầy đủ thay vì chỉ top winner.
~~~

AI giúp tạo checklist phản biện, không tự tạo bằng chứng xác nhận. Người phân tích phải kiểm từ assignment source, data snapshot, script version và outputs thực sự.

## 54. Evidence ledger và search log

Một ledger mẫu:

| ID | Nội dung | Thời điểm khóa | Đã xem kết quả? | Trạng thái |
| --- | --- | --- | --- | --- |
| H01 | Overall D7 confirmed conversion | Trước outcome | Không khi khóa | Primary confirmatory |
| H02 | Treatment×new-vs-returning interaction | Trước outcome | Không khi khóa | Secondary, có correction plan |
| E01 | S07 có uplift lớn hơn 0 | Sau khi xem 20 segment | Có | Exploratory |
| E02 | D3 user-clicked conversion tại S07 | Sau khi xem windows | Có | Exploratory, cần khai báo thêm |
| V01 | Re-test S07 trên sample mới | Trước confirmation | Không khi khóa | Planned confirmatory |

Mỗi record nên có:

- Analysis/question ID và owner.
- Hypothesis/metric/segment version.
- Source snapshot, code, data as-of.
- Toàn bộ alternatives và order đã thử.
- Adjustment method và family.
- Selection rule.
- Estimate/CI/p-value/adjusted result.
- Limitation và next action.

Không tạo ledger hồi tố giả như thể pre-specification đã có từ trước. Nếu không có pre-analysis plan, viết “khám phá sau khi xem dữ liệu” và chuyển sang xác nhận mới.

## 55. Mẫu câu báo cáo có trách nhiệm

**Không nên viết:**

> “Chúng tôi chứng minh S07 tăng conversion 46%, nên bật cho nhóm này.”

**Nên viết:**

> “Trong thử nghiệm tổng hợp giả định, overall confirmed-user rate D7 tăng từ 10,0% lên 10,3% (chênh +0,3 pp; CI danh nghĩa [−0,537; +1,137] pp). Chúng tôi khảo sát 20 pre-treatment segments và **sau khi xem kết quả** chọn S07 vì observed difference lớn nhất: +4,6 pp (+46% tương đối), nominal p≈0,0264. Sau Bonferroni cho 20 tests, adjusted p≈0,5284; không đạt ngưỡng FWER 5%. S07 được xem là giả thuyết khám phá cần xác nhận trên sample độc lập, không phải effect đã được chứng minh. Chúng tôi chưa khuyến nghị rollout chỉ dựa trên subgroup point estimate và sẽ review guardrails, costs và confirmation data.”

Câu thứ hai vẫn làm nổi bật cơ hội nhưng giữ đầy đủ **search process, uncertainty, multiplicity và quyết định**.

## 56. Bài tập độc lập: AI tìm “nhóm chiến thắng” trong 12 phân khúc

Một analyst hỏi AI: “Hãy tìm nhóm khách hàng có hiệu quả tốt nhất sau khi bật nút đặt thuê nhanh.” AI quét 12 phân khúc và trả:

> “Phân khúc K03 tăng conversion từ 10% lên 15%. p-value khoảng 0,032, đạt ngưỡng 5%. Đây là nhóm đáng ưu tiên rollout.”

Giả định độc lập với ví dụ 20 phân khúc:

- Một A/B test mới có **12 pre-treatment segments không giao nhau**.
- Mỗi segment gồm **400 control** và **400 treatment**.
- Đơn vị là canonical eligible user; assignment 1:1 trong toy.
- Outcome: user có ít nhất một confirmed booking trong D7.
- D7 mature, source COMPLETE, không có crossover/interference trong giả định.
- Analyst xem đủ 12 segments rồi để AI chọn group có effect lớn nhất.
- Bốn tính toán Wald/normal, Bonferroni, BH và projection chỉ dùng để **học cơ chế selection**.
- Contribution margin giả định **150.000 VNĐ** trên mỗi incremental converted user.
- Chi phí giả định **900 VNĐ** cho mỗi treated assigned user.

### 56.1. Dữ liệu phân khúc

Mỗi dòng đều có \(n_C=n_T=400\):

| Segment | C confirmed | T confirmed | Chênh số user T−C |
| --- | ---: | ---: | ---: |
| K01 | 40 | 39 | −1 |
| K02 | 40 | 42 | +2 |
| **K03** | **40** | **60** | **+20** |
| K04 | 40 | 36 | −4 |
| K05 | 40 | 45 | +5 |
| K06 | 40 | 39 | −1 |
| K07 | 40 | 41 | +1 |
| K08 | 40 | 38 | −2 |
| K09 | 40 | 43 | +3 |
| K10 | 40 | 40 | 0 |
| K11 | 40 | 37 | −3 |
| K12 | 40 | 40 | 0 |
| **Tổng** | **480** | **500** | **+20** |

Đây là một bộ dữ liệu mới, **không cộng gộp** với ví dụ chính S01–S20. Các số đếm này được tạo để minh họa; không có dữ liệu cá nhân.

### 56.2. Câu hỏi tự giải

1. Tính conversion C/T và risk difference theo **pp** cho K03.
2. Tính relative uplift của K03.
3. Tính Wald SE và CI hai phía 95% danh nghĩa của K03.
4. Ước lượng nominal p-value từ z-statistic.
5. Tính ngưỡng Bonferroni và adjusted p-value cho **m=12**.
6. Nếu 12 tests độc lập dưới global null và \(\alpha=0,05\), xác suất có ít nhất một nominal false positive là bao nhiêu?
7. Tính overall conversion C/T và overall risk difference.
8. Tính CI overall đơn giản cho hai tỷ lệ độc lập.
9. Tính economic break-even risk difference.
10. Tính point net ở cấp overall và K03. Vì sao không nên dùng K03 point net làm expected rollout profit?
11. Viết ít nhất 5 thông tin bị AI bỏ sót trong câu trả lời.
12. Nêu cách khóa hypothesis K03 rồi xác nhận bằng dữ liệu mới.
13. Nếu K03 là “user đã click nút mới”, vì sao thiết kế phân tích có vấn đề?
14. Viết một câu executive summary 3–5 câu có nêu trạng thái exploratory, uncertainty và bước tiếp theo.

## 57. Đáp án bài tập: tỷ lệ, effect và uncertainty

Với K03:

\[
p_{C,K03}=40/400=0{,}10=10\%,\quad
p_{T,K03}=60/400=0{,}15=15\%.
\]

\[
\boxed{\Delta_{K03}=+0{,}05=+5\ \mathrm{pp}},
\]

\[
\boxed{\text{relative uplift}=(15\%-10\%)/10\%=+50\%.}
\]

Wald SE danh nghĩa:

\[
SE_{K03}=\sqrt{
\frac{0{,}15(0{,}85)}{400}
+
\frac{0{,}10(0{,}90)}{400}}
\approx\boxed{0{,}02331845}.
\]

\[
CI_{95\%,\mathrm{nominal}}
=0{,}05\pm1{,}96(0{,}02331845)
\approx[0{,}004296;\ 0{,}095704].
\]

\[
\boxed{CI_{95\%,\mathrm{nominal}}
\approx[+0{,}4296;\ +9{,}5704]\ \mathrm{pp}.}
\]

Thống kê z:

\[
z_{K03}\approx0{,}05/0{,}02331845
\approx2{,}1442,
\]

cho nominal p hai phía xấp xỉ **0,0320**. Đây là **p của subgroup đã được chọn** từ 12, không phải independent confirmation của K03.

## 58. Đáp án: Bonferroni và FWER

Với m=12:

\[
\alpha_{\mathrm{per\ test}}=\frac{0{,}05}{12}
\approx\boxed{0{,}004167}.
\]

\[
p_{\mathrm{Bonferroni},K03}
\approx12\times0{,}0320149
\approx\boxed{0{,}3842}.
\]

K03 không qua Bonferroni FWER 5%, dù nominal p<0,05. Với cả 11 segment còn lại có nominal p-value lớn hơn 0,05 trong bộ số liệu toy, **BH/Holm cũng không bác bỏ giả thuyết nào** tại ngưỡng 5%.

Nếu cả 12 tests độc lập và tất cả null hypotheses đúng:

\[
FWER=1-0{,}95^{12}
\approx\boxed{45{,}96\%}.
\]

Đây là khả năng có **ít nhất một** nominal false positive trong giả định global null và independence, không phải posterior probability “K03 sai”.

## 59. Đáp án: overall effect và CI

Từ bảng:

\[
p_C=480/4800=10{,}0\%,\quad
p_T=500/4800\approx10{,}4167\%.
\]

\[
\boxed{\Delta_{\mathrm{overall}}
\approx+0{,}4167\ \mathrm{pp}.}
\]

SE overall:

\[
SE_{\mathrm{overall}}
=\sqrt{
\frac{0{,}10(0{,}90)}{4800}
+
\frac{(500/4800)(1-500/4800)}{4800}
}
\approx0{,}0061799.
\]

Wald CI:

\[
\Delta\pm1{,}96 SE
\approx[-0{,}0079459;\ 0{,}0162792],
\]

\[
\boxed{CI_{95\%,\mathrm{overall}}
\approx[-0{,}7946;\ +1{,}6279]\ \mathrm{pp}.}
\]

Overall interval chứa 0, vẫn có thể chứa hiệu ứng dương có ý nghĩa kinh tế. Không kết luận “chắc chắn không có tác động”, nhưng cũng không được giấu overall chỉ vì K03 có nominal p nhỏ.

## 60. Đáp án: economic hurdle và selected winner's curse

Ngưỡng hòa vốn:

\[
\Delta_{\mathrm{BE}}=\frac{900}{150000}
=0{,}006=\boxed{+0{,}6\ \mathrm{pp}}.
\]

Overall point estimate +0,4167 pp thấp hơn hurdle +0,6 pp. Số incremental conversions *ước lượng từ chênh lệch nhóm*:

\[
4800(500/4800-480/4800)=20.
\]

\[
Gross_{\mathrm{overall}}
=20(150000)=3{,}0\ \text{triệu VNĐ}.
\]

\[
Cost_{\mathrm{overall}}
=4800(900)=4{,}32\ \text{triệu VNĐ}.
\]

\[
\boxed{Net_{\mathrm{point,overall}}
=-1{,}32\ \text{triệu VNĐ}.}
\]

Nếu dùng ngay K03:

\[
Incremental_{\mathrm{K03}}=400(0{,}05)=20,
\]

\[
Net_{\mathrm{point,K03}}
=20(150000)-400(900)
=\boxed{+2{,}64\ \text{triệu VNĐ}.}
\]

Con số K03 có thể bị **phóng đại do chọn sau khi xem 12 tests**. Không dùng +2,64 triệu VNĐ như lợi nhuận sẽ chắc chắn đạt khi triển khai. Cả overall và K03 đều là toy point projections giả định margin/cost cố định, chưa tính guardrails, supply và effect uncertainty.

## 61. Đáp án: điều gì AI đã bỏ sót?

Ít nhất:

- Có **12 tests** được thực hiện trước khi chọn K03.
- K03 được chọn **sau khi xem outcome**.
- Primary overall result là **+0,4167 pp** chứ không phải +5 pp.
- CI overall còn rộng và chứa 0.
- Nominal p của K03 cần multiplicity/selection caveat.
- Bonferroni p xấp xỉ **0,3842**.
- Need-to-confirm, không phải đã xác nhận subgroup effect.
- Không có direct interaction test chứng minh K03 tốt hơn các nhóm khác.
- Chưa có guardrails, fairness và economics đầy đủ.
- Chưa biết effect có giữ ở population/period mới.

Nếu K03 được định nghĩa bằng việc user **đã click nút mới** sau assignment, nó là post-treatment selection. ITT và randomization không còn bảo vệ so sánh nhóm clicked-only với nhóm khác. Cần định nghĩa K03 từ **pre-treatment attributes** hoặc chọn estimand/design khác.

## 62. Đáp án: kế hoạch confirmation

1. Khóa pre-treatment definition của K03 trước khi thu outcome mới.
2. Viết primary hypothesis, metric D7, direction, unit và denominator.
3. Chọn confirmation cohort hoặc holdout chưa sử dụng trong discovery.
4. Tính sample size/power cho MDE có ý nghĩa kinh doanh.
5. Khóa correction plan nếu có nhiều hypotheses confirmatory.
6. Đặt data maturity, source QA, exclusion và guardrails từ trước.
7. Chạy lại cùng estimator và CI thích hợp cho design.
8. Đánh giá interaction với các nhóm khác nếu muốn claim về heterogeneity.
9. Tính net economics với uncertainty, costs, capacity và rollout scope.
10. Báo cả kết quả xác nhận không đạt, không tìm winner mới rồi lại gọi confirmatory.

## 63. Đáp án: mẫu executive summary của bài tập

> “Phân tích giả định trên 12 phân khúc không giao nhau cho thấy overall D7 confirmed-user rate tăng từ 10,0% lên 10,4167% (chênh +0,4167 pp, Wald CI danh nghĩa [−0,7946; +1,6279] pp). Sau khi xem 12 nhóm, chúng tôi chọn K03 vì observed effect lớn nhất (+5 pp; nominal p≈0,0320), nhưng Bonferroni-adjusted p≈0,3842 và đây là phát hiện **exploratory**. Với contribution/cost giả định, overall point net khoảng −1,32 triệu VNĐ; K03 point projection +2,64 triệu VNĐ có thể chịu winner's curse. Chúng tôi sẽ khóa định nghĩa K03 và xác nhận trên sample độc lập, đồng thời kiểm tra interaction, guardrails và economics trước khi rollout.”

Đây là một báo cáo có thể sử dụng để thảo luận **bước nghiên cứu tiếp theo**, không phải một claim đã được chứng minh để rollout ngay.

## 64. Simultaneous CI khác nominal CI như thế nào?

Với 20 subgroup hypotheses được định nghĩa trước, có thể xây **Bonferroni simultaneous intervals** từ Wald intervals bằng cách dùng mức hai phía \(\alpha/m\):

\[
CI_{j,\mathrm{Bonf}}:
\widehat\Delta_j\pm
z_{1-\alpha/(2m)}SE(\widehat\Delta_j).
\]

Với \(m=20\) và \(\alpha=0{,}05\):

\[
z_{1-0{,}05/(2\cdot20)}\approx3{,}02334.
\]

Cho S07 với RD=0,046 và SE≈0,0207212:

\[
0{,}046\pm3{,}02334(0{,}0207212)
\approx[-0{,}0166473;\ +0{,}1086473].
\]

\[
\boxed{CI_{\mathrm{simultaneous},S07}
\approx[-1{,}665;\ +10{,}865]\ \mathrm{pp}.}
\]

Khoảng chứa 0 và rộng hơn nominal CI [+0,539; +8,661] pp. Đây là minh họa **family-wise coverage trong một family cố định với từng interval hợp lệ**, không chứng minh mô hình Wald đúng trong mọi mẫu và không khắc phục việc thử nhiều segment definitions không được ghi.

## 65. Python: tự kiểm bài tập 12 phân khúc

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests

converted_t = [39, 42, 60, 36, 45, 39, 41, 38, 43, 40, 37, 40]

df = pd.DataFrame({
    "segment": [f"K{i:02d}" for i in range(1, 13)],
    "n_c": 400,
    "y_c": 40,
    "n_t": 400,
    "y_t": converted_t,
})

df["p_c"] = df.y_c / df.n_c
df["p_t"] = df.y_t / df.n_t
df["rd"] = df.p_t - df.p_c
df["se"] = np.sqrt(
    df.p_c * (1-df.p_c) / df.n_c
    + df.p_t * (1-df.p_t) / df.n_t
)
df["nominal_p"] = 2 * norm.sf(np.abs(df.rd / df.se))
df["p_bonf"] = multipletests(
    df.nominal_p, method="bonferroni"
)[1]
df["p_holm"] = multipletests(
    df.nominal_p, method="holm"
)[1]
df["p_bh"] = multipletests(
    df.nominal_p, method="fdr_bh"
)[1]

winner = df.loc[df.segment == "K03"].iloc[0]
overall_c = df.y_c.sum() / df.n_c.sum()
overall_t = df.y_t.sum() / df.n_t.sum()

assert df.y_c.sum() == 480 and df.y_t.sum() == 500
assert np.isclose(winner.rd, 0.05)
assert np.isclose(winner.se, 0.02331844763272204)
assert np.isclose(winner.nominal_p, 0.0320148573)
assert np.isclose(winner.p_bonf, 0.3841782874)
assert np.isclose(overall_t-overall_c, 1/240)
assert not (df.p_bonf <= 0.05).any()
assert not (df.p_holm <= 0.05).any()
assert not (df.p_bh <= 0.05).any()

margin_vnd = 150_000
cost_per_assigned_vnd = 900
treated_n = df.n_t.sum()
net_point_vnd = treated_n * (
    (overall_t-overall_c) * margin_vnd - cost_per_assigned_vnd
)
assert np.isclose(net_point_vnd, -1_320_000)

print(df.sort_values("nominal_p").to_string(index=False))
print({
    "total_segments": len(df),
    "overall_control": overall_c,
    "overall_treatment": overall_t,
    "overall_effect_pp": 100*(overall_t-overall_c),
    "overall_net_point_vnd": net_point_vnd,
})
~~~

Code minh họa một cách **bảo toàn đủ mọi nhóm được thử**. Để audit thực tế, input phải đến từ snapshot/assignment source được duyệt, có log đầy đủ những segment definitions/windows khác đã thử và metric contract.

## 66. R: tự kiểm bài tập và correction

~~~r
t_converted <- c(39,42,60,36,45,39,41,38,43,40,37,40)
df <- data.frame(
  segment = sprintf("K%02d", 1:12),
  n_c = rep(400,12),
  y_c = rep(40,12),
  n_t = rep(400,12),
  y_t = t_converted
)
df$p_c <- df$y_c / df$n_c
df$p_t <- df$y_t / df$n_t
df$rd <- df$p_t-df$p_c
df$se <- sqrt(
  df$p_t*(1-df$p_t)/df$n_t +
  df$p_c*(1-df$p_c)/df$n_c
)
df$p_nominal <- 2*pnorm(-abs(df$rd/df$se))
df$p_bonf <- p.adjust(df$p_nominal,"bonferroni")
df$p_holm <- p.adjust(df$p_nominal,"holm")
df$p_bh <- p.adjust(df$p_nominal,"BH")

overall_c <- sum(df$y_c)/sum(df$n_c)
overall_t <- sum(df$y_t)/sum(df$n_t)
net_vnd <- sum(df$n_t)*(
  (overall_t-overall_c)*150000-900
)

stopifnot(
  sum(df$y_c)==480,
  sum(df$y_t)==500,
  abs(df$rd[3]-.05)<1e-12,
  abs(df$se[3]-.02331844763272204)<1e-12,
  abs(df$p_bonf[3]-.3841782874)<1e-7,
  abs(net_vnd+1320000)<1e-7,
  !any(df$p_bonf<=.05),
  !any(df$p_holm<=.05),
  !any(df$p_bh<=.05)
)

print(df[order(df$p_nominal), ], row.names=FALSE)
cat("Overall RD pp:",100*(overall_t-overall_c),"\n")
cat("Overall point net VND:",net_vnd,"\n")
~~~

Python và R không thay thế xác nhận ngoài mẫu. Chúng chỉ tái tính số học từ cùng một bộ dữ liệu toy và công thức đã chỉ rõ.

## 67. Mẫu pre-analysis plan cho subgroup research

Mẫu YAML là **khung tham khảo**, không phải một plan đã được phê duyệt:

~~~yaml
analysis_id: "EXP-BOOKING-EXAMPLE"
version: "v1"
purpose: "Evaluate new booking confirmation flow"
primary:
  estimand: "ITT treatment minus control"
  outcome: "confirmed_user_rate_d7"
  time_origin: "assigned_at"
  window: "7x24h"
  unit: "canonical eligible user"
  method: "difference in proportions"
  confidence_level: 0.95
subgroups:
  pre_treatment_required: true
  confirmatory_segments: []
  exploratory_allowed: true
  exploratory_label: "HYPOTHESIS_GENERATING"
  family_definition: "record before outcome"
  multiplicity_method: "record chosen method"
  interaction_test: "record if heterogeneity is claimed"
selection:
  discovery_source: "record data snapshot"
  confirmation_source: "independent, unopened data"
  confirmation_hypothesis_freeze: "before opening outcome"
quality:
  assignment_audit: "REQUIRED"
  data_maturity: "REQUIRED"
  metric_contract: "versioned"
  privacy_review: "REQUIRED"
decision:
  economic_hurdle: "record units, cost and margin"
  guardrails: "pre-specified"
  owner: "assigned-decision-owner"
~~~

Khi chưa thể định trước hypotheses cụ thể, hãy giữ bản kế hoạch khám phá và dành sample độc lập để xác nhận các phát hiện đáng theo đuổi. Không điền backdated approval hoặc ghi một hypothesis post-hoc thành confirmatory.

## 68. Mẫu search log và báo cáo công khai nội bộ

~~~yaml
search_id: "SUBGROUP-SEARCH-001"
analysis_id: "EXP-BOOKING-EXAMPLE"
source_snapshot: "approved-snapshot-id"
analysis_revision: "commit-id"
status: "EXPLORATORY"
metrics_tested:
  - "confirmed_user_rate_d7"
windows_tested:
  - "D7"
segment_rules_tested: 20
segment_definitions_reference: "versioned-segment-catalog"
tests_run: 20
selection_rule: "minimum nominal two-sided p-value"
selected_segment: "S07"
selection_was_posthoc: true
primary_overall:
  control_rate: 0.100
  treatment_rate: 0.103
  difference_pp: 0.3
selected_subgroup:
  nominal_difference_pp: 4.6
  nominal_p_approx: 0.0264
  bonferroni_p_approx: 0.5284
  confirmation_status: "NOT_CONFIRMED"
next_step:
  - "freeze S07 using pre-treatment attributes"
  - "obtain independent confirmation data"
  - "review interaction, guardrails, economics"
~~~

Search log không nên chứa raw user identifiers hoặc thông tin nhạy cảm không cần thiết. Nếu có thêm model variants, outcome windows hoặc segment intersections, ghi chúng để search space không bị báo thiếu.

## 69. Checklist trước khi gửi subgroup slide

### Thiết kế và dữ liệu

- [ ] Primary outcome/estimand và window được khóa trước khi xem kết quả?
- [ ] Assignment, eligibility, duplicate, SRM, outcome maturity đã QA?
- [ ] Từng segment có population, grain, denominator và pre-treatment definition?
- [ ] Có segment overlap và dependence cần xem xét?
- [ ] Không dùng exposed-only, clicked-only hoặc post-treatment group làm ITT subgroup?

### Quá trình khám phá

- [ ] Đã ghi **tất cả** segment definitions đã thử?
- [ ] Đã ghi outcomes, windows, models, exclusions và interim looks?
- [ ] Có phân biệt confirmatory với exploratory?
- [ ] Có khóa family và correction method có lý do?
- [ ] Không chọn one-sided test sau khi thấy dấu?
- [ ] Có search log và selection rule?

### Kết quả và uncertainty

- [ ] Báo primary overall result và CI?
- [ ] Báo counts, rates và CI cho toàn bộ segment family?
- [ ] Báo nominal và adjusted inference đúng mục tiêu?
- [ ] Nêu winner's curse/post-selection uncertainty?
- [ ] Không diễn giải p_A<0,05 và p_B≥0,05 thành interaction?
- [ ] Có direct interaction test nếu claim dị biệt tác động?
- [ ] Có plan xác nhận độc lập?

### Quyết định và đạo đức

- [ ] Có economic hurdle, margin, cost và guardrails?
- [ ] Có fairness/disclosure review cho nhóm nhỏ hoặc nhạy cảm?
- [ ] Có owner, decision rule và review date?
- [ ] Không dùng một phát hiện exploratory để tuyên bố rollout đã được chứng minh?

## 70. Những lỗi diễn giải thường thấy

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Một p<0,05 trong 20 nhóm nên chắc chắn hiệu quả” | Multiple opportunities for false positive | Family/adjustment/confirmation |
| “p=0,026 nghĩa là 97,4% khả năng effect có thật” | Nhầm p-value với posterior probability | Giải thích p đúng điều kiện H0 |
| “S07 tăng 46%” nhưng không nói relative | Nhầm 46% tương đối với 46 pp | Báo +4,6 pp và +46% relative |
| “Only S07 works” | Không kiểm direct interaction | Ước lượng contrast of effects |
| “Không cần overall vì chúng tôi chỉ quan tâm S07” | S07 được chọn sau khi xem toàn bộ | Báo overall và selection history |
| “Bonferroni làm effect thành 0” | Correction không thay point estimate | Phân biệt effect, p-value và CI |
| “BH q=5% thì S07 có 5% xác suất sai” | FDR không phải xác suất cho mỗi discovery | Ghi chính xác target của FDR |
| “Randomized nên exposed-only vẫn causal” | Post-treatment selection | Quay lại assignment ITT |
| “Cứ bootstrap selected subgroup là xong” | Không tự xử lý selection | Independent validation/selective inference |
| “Tăng p-value adjustment đủ để chữa mọi lỗi” | Không sửa missingness, leakage, confounding | Audit design/source và mục đích |
| “Power overall đủ nên 20 subgroup đủ” | Subgroup sample nhỏ | Power/MDE từng giả thuyết |
| “Top winner = highest expected ROI” | Winner's curse và economic uncertainty | Shrinkage/confirmation/net decision |
| “Chỉ show forest plot nhóm p<0,05” | Che family và giới hạn | Show mọi subgroup có phép thử |
| “AI tìm segment nên không tính là chúng tôi đã thử” | AI search cũng là search | Log candidates và model/prompt |
| “Không có nhóm nào significant thì không có nhóm nào có lợi” | Inconclusive không bằng null effect | Báo CI, MDE, next test |

## 71. Câu hỏi phản biện trước quyết định

Khi một stakeholder hỏi “Vậy segment thắng là nhóm nào?”, người phân tích cần hỏi lại:

- Chúng ta muốn **tìm ý tưởng để thử tiếp** hay **khẳng định tác động để triển khai**?
- Tổng cộng đã có bao nhiêu cơ hội tìm kết quả nổi bật?
- Người được xem kết quả có đang chọn sau khi biết outcomes không?
- Chênh lệch của segment có thật sự khác segment khác không?
- Nếu dùng dữ liệu chưa xem, rule này có khả năng lặp lại không?
- Một result có thể đổi quyết định không nếu tính cả CI, guardrails và cost?
- Có nhóm nào bị hại hoặc có nguy cơ lộ dữ liệu khi drill-down không?

Một câu trả lời có trách nhiệm có thể là: “**S07 là giả thuyết tốt nhất để kiểm tra tiếp**, nhưng chưa phải phân khúc được chứng minh có lợi.” Điều đó giúp chuyển khám phá thành kế hoạch thử nghiệm rõ ràng.

## 72. Kết luận: đừng biến may mắn sau tìm kiếm thành bằng chứng đã xác nhận

Một quy trình báo cáo tốt theo chuỗi:

\[
\boxed{
\text{Primary result}
\rightarrow\text{Toàn bộ search space}
\rightarrow\text{Multiplicity/selection}
\rightarrow\text{Heterogeneity}
\rightarrow\text{Independent confirmation}
\rightarrow\text{Decision}.
}
\]

Trong ví dụ chính, **S07 +4,6 pp** xuất hiện sau khi xem 20 phân khúc, trong khi overall effect chỉ **+0,3 pp**. Nominal p≈0,0264 có thể gây ấn tượng nhưng Bonferroni-adjusted p≈0,5284; không thể gọi S07 là một kết luận confirmatory đã được chứng minh. Bài tập K03 lặp lại bài học với một bộ dữ liệu độc lập: kết quả được chọn đẹp hơn overall, nhưng vẫn cần adjustment, confirmation và economics.

**Ghi nhớ:** **Khám phá bao nhiêu phân khúc cũng được nếu có mục đích rõ ràng và quyền sử dụng phù hợp; sai lầm là chỉ giữ kết quả nổi bật rồi kể như đó là giả thuyết đã định trước.** Hãy lưu tất cả phép thử, báo primary overall, xét multiplicity và winner's curse, kiểm interaction nếu muốn tuyên bố heterogeneity, rồi dùng dữ liệu độc lập và guardrails để xác nhận trước khi hành động.
