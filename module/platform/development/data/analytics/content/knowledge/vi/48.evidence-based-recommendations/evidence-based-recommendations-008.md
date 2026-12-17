# Lập kế hoạch đo lường sau khi hành động được thực hiện

## 1. Thực hiện xong một hành động chưa có nghĩa là đã tạo ra kết quả

Một nhóm sản phẩm của nền tảng cho thuê vừa triển khai **quy trình nhắc xác nhận đặt thuê mới**. Một tuần sau, dashboard cho thấy số booking tăng. Nhóm dự án muốn báo cáo: “Hành động đã thành công”.

Nhưng người ra quyết định cần biết nhiều hơn:

- Booking tăng do thay đổi mới, hay do nhu cầu theo mùa và chiến dịch khác?
- Người dùng có thật sự nhận được và sử dụng hành động mới không?
- Chỉ số chính có tăng nhưng refund, cancellation hoặc support có xấu đi không?
- Dữ liệu đã đủ trưởng thành để đánh giá chưa?
- Kết quả có duy trì sau một tuần, một tháng và khi mở rộng không?
- Nếu tác động không đạt mục tiêu, nên giữ, điều chỉnh, mở rộng hay dừng?

**Đo lường sau hành động** là quá trình theo dõi việc triển khai, đo kết quả, so sánh với một mốc hoặc nhóm đối chứng phù hợp, đánh giá rủi ro và quyết định bước tiếp theo. Nó biến một khuyến nghị thành **chu trình học hỏi có bằng chứng** thay vì một tuyên bố thành công ngay sau khi phát hành.

Trong chương **Khuyến nghị có căn cứ** của mô-đun **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Bài này tập trung vào cách lập kế hoạch đo lường **sau khi hành động đã được thực hiện**, đồng thời nhấn mạnh một nguyên tắc: kế hoạch tốt nhất nên được xác định trước khi hành động; nếu chỉ lập sau khi xem kết quả, phải ghi rõ phần nào là đánh giá xác nhận và phần nào là khám phá hậu nghiệm.

**Mọi tổ chức, tên tính năng, số liệu, thời gian, chi phí và kết quả trong bài đều là ví dụ giả định phục vụ học tập.** Không có dữ liệu nào ở đây đại diện cho hiệu quả thật của một sản phẩm hoặc tổ chức.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **implementation monitoring**, **outcome monitoring**, **impact evaluation** và **operational review**.
2. Viết **measurement charter** gồm mục tiêu, hành động, population, owner, metric, baseline, thời gian và quyết định tiếp theo.
3. Chuyển giả thuyết hành động thành **theory of change** có đầu vào, hoạt động, đầu ra, kết quả ngắn hạn và tác động dài hạn.
4. Chọn metric chính, leading indicators, lagging indicators và guardrails theo mục tiêu.
5. Xây dựng metric contract với tử số, mẫu số, grain, time window, nguồn chuẩn và data maturity.
6. Chọn thiết kế đánh giá: randomized holdout, phased rollout, difference-in-differences, interrupted time series hoặc so sánh mô tả.
7. Phân biệt **ITT theo assignment** với phân tích theo exposure/adoption.
8. Đặt baseline và counterfactual đúng, tránh coi before–after là tác động nhân quả.
9. Lập lịch đo D0, D7, D30, review tuần/tháng và theo dõi dài hạn.
10. Đo implementation fidelity, adoption, outcome, chi phí, tác dụng phụ và độ bền của kết quả.
11. Đặt data-quality gates, cảnh báo, điều kiện dừng và rollback.
12. Tái lập phép tính bằng SQL/Python/R, diễn giải khoảng bất định và ngưỡng hòa vốn.
13. Xử lý dữ liệu thiếu, sự kiện đến muộn, thay đổi định nghĩa và phân khúc.
14. Viết báo cáo hậu triển khai nêu rõ điều đã biết, chưa biết, khuyến nghị và owner.
15. Giải bài tập độc lập có đáp án và lập kế hoạch đo lường cho một hành động khác.

## 3. Bốn loại câu hỏi cần tách biệt

| Loại đo lường | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Implementation monitoring** | Hành động có được triển khai đúng như thiết kế không? | Feature flag bật cho đúng nhóm, thông báo được gửi, nhân viên được đào tạo |
| **Outcome monitoring** | Chỉ số sau triển khai thay đổi thế nào? | Confirmed booking D7 tăng hay giảm |
| **Impact evaluation** | Thay đổi có thể quy cho hành động đến mức nào? | So nhóm được gán treatment với holdout ngẫu nhiên |
| **Operational/risk monitoring** | Có vấn đề gì cần can thiệp ngay? | Payment failures, refunds, support load, latency |

Một hành động có thể **được triển khai đúng nhưng không tạo outcome**. Ngược lại, outcome có thể tốt lên dù việc triển khai không đúng thiết kế, do mùa cao điểm hoặc một chiến dịch khác. Vì thế không dùng một KPI duy nhất để kết luận cả bốn loại câu hỏi.

## 4. Chuỗi logic từ hành động đến tác động

Trước khi chọn metric, viết một **theory of change**:

\[
\boxed{
\text{Nguồn lực}
\rightarrow\text{Hoạt động}
\rightarrow\text{Đầu ra}
\rightarrow\text{Kết quả}
\rightarrow\text{Tác động}.
}
\]

Ví dụ với quy trình nhắc xác nhận:

| Tầng | Giả định | Dữ liệu có thể đo |
| --- | --- | --- |
| **Nguồn lực** | Có nội dung, hệ thống gửi và đội hỗ trợ | Chi phí, nhân lực, uptime |
| **Hoạt động** | Gửi nhắc đúng thời điểm cho người đủ điều kiện | Eligible users, assigned users, sent events |
| **Đầu ra** | Người dùng nhận và mở hướng dẫn | Delivery, exposure, view rate |
| **Kết quả ngắn hạn** | Nhiều người hoàn tất xác nhận | Confirmed booking D7 |
| **Kết quả phụ** | Quy trình rõ hơn nhưng có thể phát sinh liên hệ hỗ trợ | Support contacts, cancellations, refunds |
| **Tác động dài hạn** | Giá trị giao dịch và trải nghiệm bền vững | Contribution margin, retention, complaint rate |

Chuỗi này giúp phát hiện một giả thuyết yếu. Ví dụ “gửi thêm thông báo” không tự động dẫn đến “tăng lợi nhuận”; người dùng có thể không nhận, không hiểu, hoặc chuyển đổi nhiều hơn nhưng cũng hủy nhiều hơn.

## 5. Định nghĩa quyết định trước khi định nghĩa dashboard

Một measurement plan cần trả lời:

> “Ai sẽ quyết định **giữ, sửa, mở rộng hay dừng** hành động? Họ cần bằng chứng nào, vào thời điểm nào, và nếu chỉ số tốt/xấu/không rõ thì bước tiếp theo là gì?”

Ví dụ decision contract:

| Trường | Nội dung |
| --- | --- |
| **Decision owner** | Product owner phối hợp Operations và Finance |
| **Action** | Quy trình nhắc xác nhận mới |
| **Population** | Eligible users đã được phân bổ vào control/treatment |
| **Primary outcome** | Tỷ lệ user có booking confirmed trong 7 ngày sau assignment |
| **Primary estimand** | Chênh lệch ITT: \(p_T-p_C\) |
| **Baseline** | 18,5% trong 4 tuần trước triển khai, dùng mô tả bối cảnh |
| **Counterfactual** | Nhóm holdout ngẫu nhiên tiếp tục quy trình hiện tại |
| **Economics** | Contribution margin và cost trên mỗi treated eligible user |
| **Guardrails** | Support contacts, refund/cancellation, payment failures, latency |
| **Review cadence** | Kiểm tra vận hành hằng ngày; outcome D7 hằng tuần; D30 hằng tháng |
| **Action gates** | Continue / adjust / expand / hold / rollback theo tiêu chí định trước |
| **Owners** | Product, Data, Operations, Engineering, Finance/Risk |

Nếu hành động đã được triển khai trước khi có measurement plan, ghi **ngày lập kế hoạch**, những metric đã được chọn sau khi xem dữ liệu và phân loại chúng là **exploratory/post hoc**. Không giả vờ rằng ngưỡng đã được pre-register từ trước.

## 6. Chọn một primary outcome, không chọn KPI thuận lợi nhất sau khi xem kết quả

Primary outcome phải gắn trực tiếp với mục tiêu hành động và có thể đo được. Một metric contract cần ghi:

- **Tên và ý nghĩa kinh doanh**.
- **Grain**: user, booking, session, transaction, location hay account.
- **Numerator** và **denominator**.
- **Eligibility** và exclusions được xác định trước treatment.
- **Time origin**: assignment, exposure hay thời điểm sự kiện khác.
- **Observation window**: D1, D7, D30 hoặc khoảng cụ thể.
- **Source of truth** và trạng thái event.
- **Maturity/watermark**.
- **Estimand** và cách xử lý người không tuân thủ.
- **Version** của metric contract.

Ví dụ **confirmed_user_rate_d7**:

\[
\frac{
\text{Eligible assigned users có ít nhất 1 booking confirmed trong D7}
}{
\text{Tất cả eligible assigned users đủ D7}
}.
\]

Không đổi sang **click rate**, **booking started** hoặc **conversion của người đã mở thông báo** chỉ vì primary metric ban đầu không đạt mục tiêu.

## 7. Phân biệt baseline, target, counterfactual và observed outcome

| Khái niệm | Định nghĩa | Vai trò |
| --- | --- | --- |
| **Baseline** | Mức trước hành động theo kỳ/đối tượng được xác định | Mô tả điểm xuất phát |
| **Target** | Mức mục tiêu mong muốn | Đặt tiêu chí thành công |
| **Counterfactual** | Kết quả dự kiến nếu không thực hiện hành động | Cần cho impact evaluation |
| **Observed outcome** | Điều thực sự đo sau hành động | Dữ liệu đã xảy ra |
| **Estimated impact** | Chênh giữa observed treatment và counterfactual được ước lượng | Đánh giá tác động |

**Baseline không mặc nhiên là counterfactual.** Nếu conversion tháng trước là 18,5%, tháng sau là 21,5%, chênh +3 pp có thể chịu ảnh hưởng của seasonality, traffic mix, giá, supply, campaign, thay đổi instrumentation hoặc các can thiệp khác. Không được gọi +3 pp là causal lift nếu chỉ có before–after.

## 8. Thiết kế counterfactual theo mức độ khả thi

| Thiết kế | Khi phù hợp | Giả định/giới hạn cần ghi |
| --- | --- | --- |
| **Randomized holdout** | Có thể giữ nhóm chưa nhận hành động trong thời gian hợp lý | Randomization, contamination, ITT, interference |
| **Randomized phased rollout** | Cần triển khai dần, có thể ngẫu nhiên thứ tự hoặc thời điểm | Cluster/time effects, spillover, period balance |
| **Difference-in-differences (DiD)** | Có nhóm can thiệp và nhóm so sánh trước/sau | Parallel trends, no differential shocks, composition |
| **Interrupted time series (ITS)** | Một đơn vị được can thiệp, có nhiều điểm trước/sau | Trend/cyclicity, concurrent events, autocorrelation |
| **Matched/comparable control** | Không randomize được nhưng có đối tượng so sánh | Unmeasured confounding, overlap, matching quality |
| **Synthetic control** | Một đơn vị được can thiệp, có donor pool phù hợp | Pre-fit, donor validity, no spillover |
| **Before–after only** | Theo dõi mô tả khi không có control | Không đủ để quy kết nhân quả |

Phụ lục cần nói rõ **thiết kế thực sự đã dùng**, không chỉ ghi “đã phân tích tác động”. Nếu không có counterfactual hợp lệ, vẫn có thể báo outcome monitoring và nêu giới hạn nhân quả.

## 9. Khi nào dùng holdout sau khi hành động được phát hành?

Trong một rollout có kiểm soát, “hành động đã được thực hiện” có thể nghĩa là **treatment đã bật cho một nhóm người dùng**, còn holdout vẫn duy trì quy trình hiện tại. Đây là cách đo tác động sau triển khai mà vẫn có đối chứng:

1. Xác định population đủ điều kiện trước treatment.
2. Gán ngẫu nhiên vào treatment và holdout.
3. Giữ assignment cố định trong cửa sổ đo.
4. Ghi exposure/fidelity riêng, không dùng exposure để thay assignment trong ITT.
5. Đo primary outcome và guardrails cùng một contract.
6. Giữ holdout đủ lâu theo quyết định và yêu cầu đạo đức/vận hành.
7. Chốt data maturity, phân tích và quyết định mở rộng.

Không phải hành động nào cũng có thể randomize. Nếu giữ holdout gây hại, trái quy định hoặc không khả thi, phải chọn thiết kế khác và công bố giới hạn.

## 10. Kế hoạch đo lường phải phân biệt triển khai với mức độ tiếp xúc

Một treatment có thể được gán nhưng không được nhận hoặc sử dụng. Đo riêng:

| Tầng | Metric ví dụ | Mẫu số |
| --- | --- | --- |
| **Eligibility** | Tỷ lệ user đủ điều kiện | Target population |
| **Assignment** | Số người được gán T/C | Eligible users |
| **Delivery** | Tỷ lệ gửi thành công | Assigned treatment users |
| **Exposure** | Tỷ lệ thấy nội dung/feature | Assigned treatment users |
| **Adoption** | Tỷ lệ thực hiện bước yêu cầu | Assigned treatment users |
| **Fidelity** | Tỷ lệ triển khai đúng thời điểm/nội dung | Assigned treatment users |
| **Outcome** | Confirmed conversion D7 | Tất cả assigned users theo ITT |

Ví dụ: 8.000 người được gán treatment, 7.360 người thấy nội dung, adoption **92%**. ITT vẫn dùng **8.000 người được gán** làm mẫu số. Phân tích trên 7.360 người đã thấy nội dung chỉ là một câu hỏi khác và có thể bị selection bias.

## 11. Leading indicators và lagging indicators

| Loại | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| **Leading** | Sent, delivery, exposure, first-step completion | Phát hiện sớm vấn đề triển khai |
| **Intermediate** | Confirmed booking D7, support contact D7 | Đánh giá thay đổi hành vi và tải vận hành |
| **Lagging** | Refund D30, contribution, retention D90 | Đánh giá giá trị bền vững và hậu quả muộn |
| **Safety** | Payment incident, privacy complaint, fraud | Kích hoạt phản ứng theo ngưỡng rủi ro |

Không dùng leading metric thay primary outcome. Tỷ lệ gửi thông báo 99% không có nghĩa hành động tạo thêm booking; tỷ lệ mở cao không chứng minh contribution tăng.

## 12. Baseline phải đủ tương đồng và có thể tái lập

Baseline là điểm tham chiếu trước hành động. Một baseline hữu ích cần:

- Cùng **metric contract** hoặc có bảng chuyển đổi/version khi định nghĩa thay đổi.
- Cùng grain, eligibility, timezone và cửa sổ quan sát.
- Đủ số kỳ để hiểu seasonality và biến động thông thường.
- Có source completeness, late-arriving events và các ngày bất thường.
- Ghi rõ các thay đổi sản phẩm, giá, campaign, supply hoặc chính sách cùng thời điểm.
- Không loại ngày xấu hoặc cohort bất lợi chỉ vì làm baseline thấp.

Ví dụ: conversion D7 là **18,5% trong bốn tuần trước hành động**. Con số này mô tả bối cảnh, nhưng không phải counterfactual cho mọi user sau rollout. Nếu sau hành động nhóm control đạt 20,0%, có thể có xu hướng chung tăng do thị trường; tác động ước lượng trong randomized holdout vẫn dựa vào chênh **treatment–control trong cùng giai đoạn**.

## 13. Ví dụ xuyên suốt: hành động đã được phát hành theo rollout có holdout

Giả sử nền tảng triển khai **quy trình nhắc xác nhận đặt thuê mới**. Để đo tác động, một đợt rollout có kiểm soát gán ngẫu nhiên eligible users:

- **Control C:** tiếp tục quy trình xác nhận hiện tại.
- **Treatment T:** nhận quy trình nhắc xác nhận mới.
- Đơn vị phân bổ: **canonical eligible user**, assignment ổn định 1:1.
- Primary outcome: có ít nhất một **booking confirmed** trong 7×24 giờ sau assignment.
- Cửa sổ theo dõi guardrails: support D7 và refund/cancellation D30.
- Data snapshot: sau khi mọi user đã đủ D7/D30 và nguồn đã hoàn tất.

Trước đợt này, baseline mô tả là **18,5%** trong bốn tuần trước. Baseline không được dùng thay cho control sau rollout.

**Số liệu, thời gian, economics và trạng thái nguồn dưới đây đều là giả định giảng dạy.** Trong ví dụ, randomization, maturity và nguồn được giả định hợp lệ để thực hành số học; không phải một cuộc kiểm toán thực.

## 14. Bảng dữ liệu sau triển khai

| Metric | Control C | Treatment T | Định nghĩa |
| --- | ---: | ---: | --- |
| **Eligible assigned users** | **8.000** | **8.000** | Mẫu số ITT |
| **Confirmed users D7** | **1.600** | **1.720** | User có ít nhất một confirmed booking |
| **Not confirmed D7** | **6.400** | **6.280** | Đủ D7 và source COMPLETE trong toy |
| **Confirmed rate D7** | **20,0%** | **21,5%** | Confirmed / assigned |
| **Users exposed to new flow** | — | **7.360** | 92% của assigned treatment |
| **Support users D7** | **320** | **360** | User có ít nhất một support contact |
| **Support rate / assigned** | **4,0%** | **4,5%** | Guardrail mô tả |
| **Refund/cancel users D30** | **80** | **104** | Đếm trên tất cả assigned users |
| **Refund/cancel rate / assigned** | **1,0%** | **1,3%** | Guardrail mô tả |

Kiểm tra tổng:

\[
8000=1600+6400,\qquad 8000=1720+6280.
\]

Tỷ lệ exposure của treatment:

\[
\frac{7360}{8000}=\boxed{92\%}.
\]

Đây là **implementation fidelity/adoption metric**. Nó không thay đổi denominator của primary ITT.

## 15. Tính primary outcome theo đơn vị rõ ràng

\[
\widehat p_C=\frac{1600}{8000}=0{,}20=20{,}0\%,
\]

\[
\widehat p_T=\frac{1720}{8000}=0{,}215=21{,}5\%.
\]

Effect tuyệt đối:

\[
\boxed{
\widehat\Delta_{T-C}=0{,}215-0{,}20
=0{,}015=+1{,}5\ \mathrm{pp}.
}
\]

Uplift tương đối:

\[
\frac{0{,}215-0{,}20}{0{,}20}
=\boxed{+7{,}5\%\ \text{tương đối}}.
\]

Phải giữ đúng cách diễn đạt:

> “Tỷ lệ confirmed D7 ở treatment là **21,5%**, so với **20,0%** ở holdout; chênh **+1,5 điểm phần trăm**, tương đương tăng **7,5% tương đối**.”

Không nói “tăng 1,5%” nếu ý là +1,5 pp.

## 16. Khoảng bất định của effect

Với hai nhóm user độc lập, dùng **Wald approximation hai phía 95%** để minh họa:

\[
\widehat{SE}(\widehat\Delta)=
\sqrt{
\frac{0{,}20(1-0{,}20)}{8000}
+
\frac{0{,}215(1-0{,}215)}{8000}
}.
\]

\[
\boxed{\widehat{SE}\approx0{,}00641068}.
\]

\[
CI_{95\%}\approx0{,}015\pm1{,}96(0{,}00641068)
=[0{,}00243506;\ 0{,}02756494].
\]

\[
\boxed{CI_{95\%}\approx[+0{,}2435;\ +2{,}7565]\ \mathrm{pp}.}
\]

Khoảng này không chứa 0 dưới các giả định toy, nhưng **cận dưới +0,2435 pp vẫn thấp hơn ngưỡng hòa vốn ở phần sau**. Vì vậy evidence có tín hiệu tăng conversion không tự chứng minh hiệu quả kinh tế đạt yêu cầu.

Đây là **Wald illustration**, không phải phương pháp mặc định cho mọi thiết kế. Với cluster randomization, repeated users, sequential monitoring, hiếm sự kiện hoặc mất cân bằng, phải chọn inference phù hợp với thiết kế và ghi method/version.

## 17. Từ effect tới ngưỡng hòa vốn

Giả định economics:

- Contribution margin: **120.000 VNĐ** cho mỗi incremental confirmed user.
- Chi phí treatment: **800 VNĐ cho mỗi eligible user được gán treatment**, kể cả không chuyển đổi.
- Quy mô rollout mục tiêu: **30.000 eligible users** tương tự population thử nghiệm.
- Chưa tính fixed setup, refund changes, supply saturation, cannibalization và các chi phí rủi ro khác.

Ngưỡng hòa vốn:

\[
\boxed{
\Delta_{\mathrm{BE}}=
\frac{800}{120000}
=0{,}0066667
=+0{,}6667\ \mathrm{pp}.
}
\]

Point effect **+1,5 pp** vượt hurdle +0,6667 pp, nhưng **lower CI +0,2435 pp không vượt hurdle**. Nếu quy tắc quyết định yêu cầu cận dưới phải vượt ngưỡng kinh tế, ví dụ này chưa đạt.

## 18. Point projection và khoảng net có điều kiện

Với \(N=30000\):

\[
Incremental\ confirmed\ users=30000(0{,}015)
=\boxed{450}.
\]

\[
Gross\ incremental\ contribution=450(120000)
=\boxed{54\ \text{triệu VNĐ}}.
\]

\[
Treatment\ cost=30000(800)
=\boxed{24\ \text{triệu VNĐ}}.
\]

\[
\boxed{Point\ net=54-24=+30\ \text{triệu VNĐ}.}
\]

Đây là **dự phóng theo point estimate**, không phải lợi nhuận đã ghi nhận.

Truyền hai cận effect CI qua hàm:

\[
Net(\Delta)=30000(120000\Delta-800).
\]

Kết quả xấp xỉ:

\[
\boxed{
Net_{\mathrm{CI\ transformed}}
\approx[-15{,}23;\ +75{,}23]\ \text{triệu VNĐ}.
}
\]

Khoảng này chỉ phản ánh uncertainty của **effect** khi coi \(N\), margin và cost cố định. Nó **không phải full profit forecast interval** vì chưa tính bất định của margin, cost, refund, mix, supply hoặc khả năng tác động thay đổi khi mở rộng.

## 19. Guardrails sau triển khai

Các guardrail mô tả trong ví dụ:

| Guardrail | C | T | Chênh T−C |
| --- | ---: | ---: | ---: |
| Support contacts / assigned | 320/8.000 = **4,0%** | 360/8.000 = **4,5%** | **+0,5 pp** |
| Refund/cancel / assigned D30 | 80/8.000 = **1,0%** | 104/8.000 = **1,3%** | **+0,3 pp** |

Đây là **số liệu mô tả của toy**, chưa có CI guardrail riêng và chưa đủ để kết luận treatment gây hại. Trong measurement plan thực tế cần:

- Predefine ngưỡng cảnh báo và **stop-for-harm**.
- Kiểm tra số lượng tuyệt đối và tỷ lệ theo đúng mẫu số.
- Kiểm tra maturity, severity, category và thời gian xảy ra.
- Đánh giá uncertainty/power cho guardrail, nhất là sự kiện hiếm.
- Không cho phép primary conversion bù trừ một sự cố an toàn hoặc compliance nghiêm trọng.

## 20. Vì sao baseline 18,5% không phải đối chứng?

Trong ví dụ, baseline trước rollout là **18,5%**; sau rollout control đạt **20,0%**, treatment **21,5%**.

So before–after:

\[
21{,}5\%-18{,}5\%=+3{,}0\ \mathrm{pp}.
\]

So treatment với control cùng giai đoạn:

\[
21{,}5\%-20{,}0\%=\boxed{+1{,}5\ \mathrm{pp}}.
\]

Hai phép so sánh trả lời **hai câu hỏi khác nhau**. Mức +3 pp bao gồm cả xu hướng chung, seasonality, campaign, traffic mix hoặc thay đổi khác. Nếu muốn quy kết causal impact trong toy, đối chứng phù hợp là **holdout sau rollout**, không phải baseline lịch sử.

## 21. Lịch đo sau khi hành động được bật

| Thời điểm | Cần kiểm tra | Mục tiêu |
| --- | --- | --- |
| **D−28 đến D−1** | Baseline, seasonality, source health, metric contract | Biết điểm xuất phát và điều kiện trước action |
| **D0** | Assignment, feature flag, deployment, event logging | Xác nhận hành động được bật đúng |
| **D1–D3** | Delivery, exposure, latency, errors, support incidents | Phát hiện lỗi triển khai sớm |
| **D7** | Primary confirmed outcome, ITT, adoption/fidelity | Đánh giá kết quả ngắn hạn đủ maturity |
| **D14** | Repeatability, cohort mix, guardrails | Kiểm tra tín hiệu theo cohort và độ ổn định |
| **D30** | Refund/cancel, support resolution, contribution update | Đánh giá hậu quả trung hạn |
| **D60–D90** | Retention, repeat booking, unit economics | Kiểm tra tính bền vững |
| **Hằng tuần** | Data quality, alert review, decision log | Quản trị vận hành và rủi ro |
| **Hằng tháng/quý** | Impact review, segment, cost, policy | Quyết định mở rộng, điều chỉnh hoặc dừng |

Lịch thực tế phụ thuộc độ trễ của outcome. Không xem D1 khi D7 chưa mature rồi gọi đó là kết quả cuối cùng; D1 có thể chỉ là **leading indicator**.

## 22. Chốt time origin và cửa sổ trước khi so sánh

Trong ví dụ:

- **t0:** assigned_at của canonical eligible user.
- **D7:** \([assigned\_at,\ assigned\_at+7\times24\text{ giờ})\).
- **D30:** \([assigned\_at,\ assigned\_at+30\times24\text{ giờ})\).
- Tính toán dùng timestamp UTC-aware; hiển thị theo Asia/Ho_Chi_Minh.
- **Data as-of:** sau khi cohort cuối cùng đã đủ cửa sổ và source watermark đã vượt end time.

Nếu dùng calendar-day D0–D6 thay vì 7×24 giờ, phải đặt metric version khác. Không đổi timezone hoặc cửa sổ giữa SQL và dashboard.

## 23. Phân biệt data freshness với outcome maturity

Một bảng dữ liệu có thể cập nhật cách đây năm phút nhưng vẫn chưa đủ D7 cho người được gán hôm qua. Ngược lại, cohort đủ D7 nhưng event pipeline chưa nhận hết sự kiện.

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **FRESH_AND_MATURE** | Pipeline mới và outcome đủ cửa sổ | Có thể vào phân tích cuối nếu QA pass |
| **FRESH_NOT_MATURE** | Dữ liệu mới nhưng cohort còn pending | Chỉ báo leading/provisional |
| **STALE_BUT_MATURE** | Cohort đủ thời gian nhưng pipeline chưa cập nhật | Đợi watermark/backfill |
| **INCOMPLETE** | Nguồn thiếu hoặc đối soát lỗi | Chặn kết luận cuối, mở data issue |
| **RESTATED** | Nguồn thay đổi sau snapshot | Tạo version mới, tính lại claim chịu ảnh hưởng |

Không dùng một badge “Updated just now” làm bằng chứng rằng mọi outcome đã được chốt.

## 24. Cách chọn cadence để không phản ứng quá mức

Đo quá thường xuyên có thể khiến nhóm phản ứng với nhiễu. Một cadence phù hợp phân biệt:

- **Real-time/near-real-time:** chỉ dùng cho incident, uptime, payment failure, latency hoặc safety signal cần hành động ngay.
- **Daily:** triển khai đúng, adoption, data pipeline, lỗi và volume bất thường.
- **Weekly:** primary outcome đủ maturity theo cohort, support/cancellation và phân khúc đã định trước.
- **Monthly:** refund, contribution, retention và cost có độ trễ.
- **Quarterly:** tác động dài hạn, external validity, chi phí duy trì và thay đổi hành vi.

Nếu dashboard được xem nhiều lần, **đừng tùy tiện dừng A/B test khi p-value đẹp**. Phải có fixed horizon, group-sequential boundaries hoặc phương pháp always-valid phù hợp. Safety stop có thể cần hành động ngay nhưng phải ghi riêng quy trình và ảnh hưởng lên inference.

## 25. Thiết kế đánh giá khi không thể giữ holdout

Nếu hành động đã triển khai toàn bộ, một số thiết kế có thể hỗ trợ đánh giá, nhưng cần assumptions:

### Difference-in-differences

Có nhóm chịu hành động và nhóm so sánh, mỗi nhóm có kỳ trước/sau:

\[
\widehat{DiD}=
(Y_{T,post}-Y_{T,pre})
-(Y_{C,post}-Y_{C,pre}).
\]

Điều kiện trọng yếu là **parallel trends**: nếu không có treatment, hai nhóm có xu hướng thay đổi tương tự. Cần xem pre-trends, thay đổi composition, spillovers và các cú sốc riêng của từng nhóm. Một đường trước treatment song song không chứng minh tuyệt đối assumptions nhưng có thể làm chúng đáng tin hơn.

### Interrupted time series

Với một đơn vị triển khai, dùng nhiều điểm thời gian trước/sau để xem thay đổi level/trend:

\[
Y_t=\beta_0+\beta_1 t+
\beta_2 I(t\ge t_0)+
\beta_3(t-t_0)_++\epsilon_t.
\]

Trong đó \(\beta_2\) minh họa thay đổi level và \(\beta_3\) thay đổi slope. Cần xét seasonality, autocorrelation, concurrent interventions, điểm gãy và độ dài chuỗi. ITS không tự biến một đường before–after thành bằng chứng nhân quả nếu có cú sốc cùng thời điểm.

### Matched control/synthetic control

Chọn đối tượng so sánh theo biến trước treatment hoặc kết hợp nhiều donor units. Phụ lục phải nêu **covariates, overlap, pre-fit, donor selection và sensitivity**; matching không loại bỏ unmeasured confounding một cách tự động.

Nếu chỉ có một nhóm và không có thiết kế hợp lệ, báo **observed change** thay vì **causal impact**.

## 26. Implementation fidelity: hành động đã diễn ra như thế nào?

Một plan sau rollout nên có bảng fidelity:

| Chỉ số | Mục tiêu minh họa | Cần đo |
| --- | --- | --- |
| **Eligible coverage** | Đúng rule trước treatment | Eligible / target population |
| **Assignment integrity** | Không sai arm | Assigned arm / assignment log |
| **Delivery success** | Hệ thống gửi đúng | Successful delivery / assigned treatment |
| **Exposure** | User thực sự thấy nội dung | Exposed / assigned treatment |
| **Timing fidelity** | Gửi trong cửa sổ đã định | On-time delivery / delivered |
| **Content fidelity** | Đúng phiên bản và ngôn ngữ | Correct variant / exposed |
| **Staff adoption** | Nhân viên thực hiện đúng SOP nếu có | Compliant cases / eligible cases |
| **System uptime** | Không gián đoạn ảnh hưởng action | Uptime, error rate, latency |

Ví dụ toy: **7.360/8.000=92%** treatment users được ghi nhận exposure. Cần xem 8% còn lại do delivery fail, không đủ điều kiện, app version, logging hay người dùng không thấy. **Không loại 640 người này khỏi ITT**; việc không tiếp xúc có thể là một phần của hiệu quả triển khai thực tế.

## 27. Đo fidelity và impact song song, không trộn lẫn

| Trường hợp | Fidelity | Outcome | Diễn giải/đáp ứng |
| --- | --- | --- | --- |
| **A** | Cao | Tăng | Có thể action hoạt động; tiếp tục đánh giá guardrails và causal effect |
| **B** | Thấp | Không tăng | Điều tra delivery/training trước khi kết luận lý thuyết action sai |
| **C** | Cao | Không tăng | Action được thực hiện đúng nhưng giả thuyết hiệu quả không được hỗ trợ |
| **D** | Thấp | Tăng | Có thể do yếu tố khác; không vội gán thành công cho action |
| **E** | Cao | Primary tăng nhưng harm tăng | Cân nhắc dừng/rollback theo safety gate |

Đây là ma trận chẩn đoán, không phải quy tắc tự động. Một fidelity metric được đo tốt không đảm bảo đo đủ cơ chế; phải có qualitative feedback và process review khi cần.

## 28. Guardrails phải có chủ sở hữu và phản ứng

| Guardrail | Metric | Trigger minh họa | Owner/response |
| --- | --- | --- | --- |
| **Payment failures** | Failed attempts / valid attempts | Vượt threshold hoặc incident nghiêm trọng | Engineering/Payments điều tra, có thể rollback |
| **Refund/cancel** | Refund/cancel users / assigned users | Tăng vượt mức risk appetite sau maturity | Operations/Finance review |
| **Support load** | Support users / assigned users, ticket volume | Backlog/SLA vượt năng lực | Operations tăng capacity hoặc tạm dừng ramp |
| **Latency/errors** | P95 latency, 5xx/error rate | Chạm SLO/incident threshold | Engineering xử lý |
| **Privacy/compliance** | Validated incident, severity | Sự cố nghiêm trọng | Risk/Security containment ngay |
| **Data completeness** | Valid outcome/source coverage | Watermark hoặc completeness fail | Data Engineering chặn readout |

Ngưỡng trong ví dụ production phải do người có thẩm quyền xác định trước, theo baseline, risk appetite, SLA và quy định. Không dùng các số liệu minh họa để tạo threshold thực tế. **Safety gate có thể không bù trừ**: conversion tăng không cho phép bỏ qua privacy/payment incident.

## 29. Data-quality checklist sau khi hành động được bật

Trước khi đọc outcome:

- Assignment logs có đủ và đúng experiment/action version?
- User/booking grain có nhất quán, duplicate và identity merge được kiểm tra?
- Event time khác ingestion time đã phân biệt?
- D7/D30 đã mature theo từng user, không chỉ theo ngày hiện tại?
- Pending/unknown được giữ riêng, không biến thành zero?
- Source-of-truth cho confirmed, refund và support đã được xác nhận?
- Missingness có khác nhau giữa control/treatment hoặc theo device/market?
- Feature exposure log có đối soát với feature flag và delivery service?
- Có instrumentation changes cùng thời gian rollout?
- Có các can thiệp khác như giá, campaign, supply hoặc policy?
- Data as-of, query version và metric contract version được ghi lại?
- Các con số aggregate khớp với nguồn kiểm soát?

Nếu gate quan trọng FAIL, báo **MEASUREMENT_INVALID/PROVISIONAL** và không tuyên bố outcome cuối cùng. Không sửa số bằng cách loại dòng khó giải thích mà không lưu exclusion rule.

## 30. Sơ đồ dữ liệu từ triển khai tới quyết định

~~~mermaid
flowchart TD
    A["Chốt action, population, owner và metric contract"] --> B["Ghi assignment và implementation fidelity"]
    B --> C["Kiểm tra source, identity, event time, maturity"]
    C --> D{"Data-quality gates đạt?"}
    D -->|"Không"| E["Giữ kết quả provisional, sửa nguồn/đối soát"]
    D -->|"Có"| F["Tính primary outcome và guardrails"]
    F --> G["Ước lượng effect với counterfactual phù hợp"]
    G --> H["So với target, economic hurdle và risk gates"]
    H --> I{"Có harm nghiêm trọng?"}
    I -->|"Có"| J["Contain, stop hoặc rollback theo owner"]
    I -->|"Không"| K{"Đạt điều kiện mở rộng?"}
    K -->|"Có"| L["Ramp tiếp và giữ holdout/monitoring"]
    K -->|"Không"| M["Điều chỉnh, học thêm hoặc giữ hiện trạng"]
    L --> N["Decision log, review date, đo tiếp"]
    M --> N
    J --> N
    E --> N
~~~

Sơ đồ mô tả luồng trách nhiệm, không phải thuật toán thay người có thẩm quyền. Một số sự cố an toàn phải được containment ngay trong khi data QA vẫn đang chạy.

## 31. SQL: đối soát bảng tổng hợp của ví dụ chính

Truy vấn PostgreSQL-style sau chỉ dùng **aggregate toy data**:

~~~sql
WITH arms(
    arm, assigned_users, confirmed_d7,
    exposed_users, support_users, refund_cancel_d30
) AS (
    VALUES
      ('C', 8000, 1600,    0, 320,  80),
      ('T', 8000, 1720, 7360, 360, 104)
),
metrics AS (
    SELECT
        arm,
        assigned_users,
        confirmed_d7,
        exposed_users,
        support_users,
        refund_cancel_d30,
        assigned_users-confirmed_d7 AS not_confirmed_d7,
        confirmed_d7::numeric/
            NULLIF(assigned_users,0) AS confirmed_rate_d7,
        support_users::numeric/
            NULLIF(assigned_users,0) AS support_rate_d7,
        refund_cancel_d30::numeric/
            NULLIF(assigned_users,0) AS refund_cancel_rate_d30,
        exposed_users::numeric/
            NULLIF(assigned_users,0) AS exposure_rate,
        (assigned_users>0
          AND confirmed_d7 BETWEEN 0 AND assigned_users
          AND support_users BETWEEN 0 AND assigned_users
          AND refund_cancel_d30 BETWEEN 0 AND assigned_users
          AND exposed_users BETWEEN 0 AND assigned_users
        ) AS counts_valid
    FROM arms
),
paired AS (
    SELECT
        COUNT(*) AS arm_count,
        BOOL_AND(counts_valid) AS all_counts_valid,
        MAX(assigned_users) FILTER (WHERE arm='C') AS n_c,
        MAX(assigned_users) FILTER (WHERE arm='T') AS n_t,
        MAX(confirmed_rate_d7) FILTER (WHERE arm='C') AS p_c,
        MAX(confirmed_rate_d7) FILTER (WHERE arm='T') AS p_t,
        MAX(support_rate_d7) FILTER (WHERE arm='C') AS s_c,
        MAX(support_rate_d7) FILTER (WHERE arm='T') AS s_t,
        MAX(refund_cancel_rate_d30)
            FILTER (WHERE arm='C') AS r_c,
        MAX(refund_cancel_rate_d30)
            FILTER (WHERE arm='T') AS r_t,
        MAX(exposure_rate) FILTER (WHERE arm='T') AS t_exposure
    FROM metrics
)
SELECT
    n_c, n_t,
    p_c, p_t,
    100*(p_t-p_c) AS primary_effect_pp,
    100*(p_t/p_c-1) AS relative_uplift_percent,
    100*(s_t-s_c) AS support_effect_pp,
    100*(r_t-r_c) AS refund_cancel_effect_pp,
    100*t_exposure AS treatment_exposure_percent,
    (arm_count=2 AND all_counts_valid
      AND n_c=8000 AND n_t=8000
      AND p_c=.20 AND p_t=.215
      AND s_c=.04 AND s_t=.045
      AND r_c=.01 AND r_t=.013
      AND t_exposure=.92) AS arithmetic_qa_pass
FROM paired;
~~~

Kết quả kỳ vọng: C=20%, T=21,5%, effect **+1,5 pp**, relative uplift **+7,5%**, support difference **+0,5 pp**, refund/cancel per assigned **+0,3 pp**, exposure treatment **92%**.

**Giới hạn:** VALUES đã nhập sẵn số đếm; query kiểm tra số học và ratio, không xác minh assignment logs, event completeness, dedup hay source truth. Cột arithmetic_qa_pass không phải chứng nhận impact evaluation hợp lệ.

## 32. SQL khung cohort: denominator phải bắt đầu từ assignment

Trong production, mẫu số cần được xây từ assignment log, sau đó LEFT JOIN outcome. Đây là khung PostgreSQL-style với tên bảng/trường giả định; phải thay bằng schema và contract thật:

~~~sql
WITH assignment_per_user AS (
    SELECT
        canonical_user_id,
        COUNT(DISTINCT arm) AS arm_count,
        MIN(arm) AS arm,
        MIN(assigned_at) AS assigned_at
    FROM experiment_assignment
    WHERE action_id='confirmation_reminder_v1'
      AND eligible_before_assignment IS TRUE
    GROUP BY canonical_user_id
),
mature_cohort AS (
    SELECT canonical_user_id, arm, assigned_at
    FROM assignment_per_user
    WHERE arm_count=1
      AND assigned_at + INTERVAL '7 days'
          <= TIMESTAMPTZ '2026-12-15 00:00:00+07'
),
confirmed_user_d7 AS (
    SELECT DISTINCT
        c.canonical_user_id
    FROM mature_cohort c
    JOIN authoritative_booking_events b
      ON b.canonical_user_id=c.canonical_user_id
     AND b.event_time>=c.assigned_at
     AND b.event_time<c.assigned_at+INTERVAL '7 days'
     AND b.canonical_status='CONFIRMED'
)
SELECT
    c.arm,
    COUNT(*) AS assigned_mature_users,
    COUNT(y.canonical_user_id) AS confirmed_users_d7,
    COUNT(y.canonical_user_id)::numeric/
        NULLIF(COUNT(*),0) AS confirmed_rate_d7
FROM mature_cohort c
LEFT JOIN confirmed_user_d7 y
  ON y.canonical_user_id=c.canonical_user_id
GROUP BY c.arm
ORDER BY c.arm;
~~~

Query này vẫn **chưa đủ cho production** nếu thiếu:

- Audit assignment duplicates/crossovers và exclusion flow.
- Source watermark/finality để xác nhận người không có event là **non-converted**, không phải **unknown**.
- Dedup booking lifecycle và identity merges.
- Refund/cancel logic, data as-of, timezone và event semantics.
- SRM, contamination, cluster design và guardrail maturity.

Nếu **arm_count<>1**, không âm thầm bỏ dòng và gọi kết quả ITT. Cần xem assignment nguyên thủy, xác định lỗi và quy tắc phân tích đã phê duyệt. Việc lọc sau treatment có thể tạo bias.

## 33. Python: tái lập effect, CI và economic hurdle

Mã Python 3 standard library dưới đây tự chứa, dùng aggregate toy data:

~~~python
from math import sqrt, isclose

# Synthetic randomized holdout, one row per assigned eligible user.
n_c, y_c = 8_000, 1_600
n_t, y_t = 8_000, 1_720
p_c = y_c/n_c
p_t = y_t/n_t
delta = p_t-p_c
relative_uplift = delta/p_c

se = sqrt(
    p_c*(1-p_c)/n_c +
    p_t*(1-p_t)/n_t
)
ci_low = delta-1.96*se
ci_high = delta+1.96*se

# Assumed economics, not observed accounting results.
rollout_n = 30_000
contribution_per_incremental_user = 120_000
treatment_cost_per_eligible = 800
break_even = (
    treatment_cost_per_eligible
    / contribution_per_incremental_user
)

def net_value(effect):
    return rollout_n * (
        contribution_per_incremental_user*effect
        - treatment_cost_per_eligible
    )

assert isclose(p_c,.20)
assert isclose(p_t,.215)
assert isclose(delta,.015)
assert isclose(relative_uplift,.075)
assert isclose(se,.006410684440837811)
assert isclose(ci_low,.002435058495957876)
assert isclose(ci_high,.027564941504042095)
assert isclose(break_even,.006666666666666667)
assert isclose(rollout_n*delta,450)
assert isclose(net_value(delta),30_000_000)

print({
    "control_rate":p_c,
    "treatment_rate":p_t,
    "effect_pp":100*delta,
    "relative_uplift_percent":100*relative_uplift,
    "wald_95_ci_pp":[100*ci_low,100*ci_high],
    "break_even_pp":100*break_even,
    "incremental_users_point":rollout_n*delta,
    "net_point_vnd":net_value(delta),
    "ci_transformed_net_vnd":[
        net_value(ci_low),net_value(ci_high)
    ],
})
~~~

Kết quả kỳ vọng:

| Đại lượng | Giá trị |
| --- | ---: |
| Control | **20,0%** |
| Treatment | **21,5%** |
| Effect | **+1,5 pp** |
| Relative uplift | **+7,5%** |
| Wald 95% CI | **[+0,2435; +2,7565] pp** |
| Break-even | **+0,6667 pp** |
| Incremental users point | **450** |
| Net point projection | **+30 triệu VNĐ** |
| Effect-CI-transformed net | **[−15,23; +75,23] triệu VNĐ** |

**Mã kiểm tra arithmetic của bộ số liệu giả định.** Nó không xác nhận source, randomization, assumptions hoặc lợi ích thực tế khi rollout. Nếu thiết kế có cluster/repeated users, standard error phải thay đổi theo design.

## 34. Python: kiểm tra fidelity và guardrails

Đo riêng implementation và outcome:

~~~python
from math import isclose

n_c = 8_000
n_t = 8_000
exposed_t = 7_360
support_c, support_t = 320, 360
refund_cancel_c, refund_cancel_t = 80, 104

exposure_rate = exposed_t/n_t
support_rate_c = support_c/n_c
support_rate_t = support_t/n_t
refund_rate_c = refund_cancel_c/n_c
refund_rate_t = refund_cancel_t/n_t

assert isclose(exposure_rate,.92)
assert isclose(support_rate_c,.04)
assert isclose(support_rate_t,.045)
assert isclose(refund_rate_c,.01)
assert isclose(refund_rate_t,.013)

print({
    "treatment_exposure_percent":100*exposure_rate,
    "support_rate_C_T":[
        100*support_rate_c,100*support_rate_t
    ],
    "support_difference_pp":
        100*(support_rate_t-support_rate_c),
    "refund_cancel_rate_C_T":[
        100*refund_rate_c,100*refund_rate_t
    ],
    "refund_cancel_difference_pp":
        100*(refund_rate_t-refund_rate_c),
})
~~~

Output mô tả không chứng minh guardrail differences là causal hoặc có ý nghĩa thực tế. Trong báo cáo, cần bổ sung CI/threshold, độ nghiêm trọng, cửa sổ và owner phản ứng.

## 35. R base: tính lại kết quả chính

~~~r
nC <- 8000
yC <- 1600
nT <- 8000
yT <- 1720
pC <- yC/nC
pT <- yT/nT
delta <- pT-pC
se <- sqrt(pC*(1-pC)/nC + pT*(1-pT)/nT)
ci <- delta + c(-1,1)*1.96*se

N <- 30000
cm <- 120000
cost <- 800
break_even <- cost/cm
net <- function(d) N*(cm*d-cost)

stopifnot(
  abs(pC-.20)<1e-12,
  abs(pT-.215)<1e-12,
  abs(delta-.015)<1e-12,
  abs(se-.006410684440837811)<1e-12,
  abs(ci[1]-.002435058495957876)<1e-12,
  abs(ci[2]-.027564941504042095)<1e-12,
  abs(break_even-.006666666666666667)<1e-12,
  abs(net(delta)-30000000)<1e-6
)

cat("C/T:",pC,pT,"\n")
cat("Effect pp:",100*delta,"\n")
cat("Wald CI pp:",100*ci,"\n")
cat("Break-even pp:",100*break_even,"\n")
cat("Net point and effect-CI transformed bounds:",
    net(delta),net(ci),"\n")
~~~

Python và R chỉ kiểm tra chéo số học với **cùng estimand và cùng assumptions**. Chúng không thay thế kiểm tra source, design hoặc external validity.

## 36. Lập dashboard sau triển khai theo câu hỏi

Một dashboard có thể chia thành năm vùng:

| Vùng | Hiển thị | Người dùng chính |
| --- | --- | --- |
| **Implementation** | Eligible, assigned, delivery, exposure, fidelity | Product/Engineering |
| **Primary outcome** | Rate C/T, effect, CI, n, maturity | Product/Data |
| **Guardrails** | Support, refund/cancel, payment, latency, privacy incidents | Operations/Risk |
| **Economics** | CM, cost, hurdle, projected net và sensitivity | Finance/Product |
| **Decision status** | Continue/adjust/expand/hold/rollback, owner, review date | Decision owner |

Không để dashboard chỉ có các thẻ màu xanh/đỏ. Mỗi thẻ phải nêu **metric, numerator, denominator, period, data as-of, source status và threshold**. Nếu outcome chưa mature, hiển thị PROVISIONAL/PENDING thay vì một tỷ lệ cuối.

## 37. Thiết kế cảnh báo: tín hiệu vận hành khác với kiểm định tác động

**Alert vận hành** thường cần nhanh và có thể dùng threshold/SLO: payment failures vượt giới hạn, latency cao, event pipeline dừng hoặc incident bảo mật. **Alert thống kê** theo outcome cần xem sample size, variation, repeated looks và method.

Ví dụ phân loại:

- **Critical:** sự cố privacy/payment nghiêm trọng → containment theo incident policy, không chờ primary metric.
- **High:** data completeness hoặc assignment integrity FAIL → chặn readout, điều tra.
- **Warning:** support/refund chạm threshold → review với owner, hạn chế ramp nếu cần.
- **Info:** exposure/adoption giảm → chẩn đoán implementation.
- **Evaluation:** effect/CI sau khi đủ maturity → quyết định theo plan.

Không đặt cảnh báo p-value 0,05 mỗi giờ rồi tự động rollback. Alert phải có **owner, severity, response time, escalation và hành động được phê duyệt**.

## 38. Quy tắc quyết định sau mỗi kỳ review

Đặt các trạng thái trước khi đọc kết quả:

| Trạng thái | Điều kiện cần xem xét | Hành động |
| --- | --- | --- |
| **CONTINUE** | Dữ liệu hợp lệ, outcome chưa đủ maturity, không có harm | Tiếp tục đo theo lịch |
| **ADJUST** | Fidelity/adoption thấp hoặc một bước triển khai không đúng | Sửa quy trình, ghi version và đánh giá lại |
| **EXPAND** | Effect và economics đạt gate, guardrails đạt, transferability đủ | Ramp có kiểm soát, giữ holdout nếu khả thi |
| **HOLD** | CI/uncertainty còn lớn, source chưa rõ hoặc assumptions chưa xác minh | Chưa mở rộng, bổ sung bằng chứng |
| **STOP** | Hành động không có giá trị theo tiêu chí đã chốt hoặc không khả thi | Dừng hành động và lưu bài học |
| **ROLLBACK** | Safety/operational harm vượt ngưỡng hoặc incident nghiêm trọng | Khôi phục trạng thái an toàn, điều tra |

Không gắn **CONTINUE** với “đã thành công”. Không gắn **HOLD** với “thất bại”. Đây là trạng thái quản trị theo bằng chứng hiện có.

## 39. Tách success criteria khỏi safety gates

Ví dụ tiêu chí success:

- Primary effect đạt mức tối thiểu có ý nghĩa kinh tế.
- Lower confidence bound vượt hurdle nếu đây là gate đã được phê duyệt.
- Chi phí vận hành nằm trong ngân sách.
- Adoption/fidelity đủ cao để đánh giá hành động.

Ví dụ safety gates:

- Không có incident nghiêm trọng về privacy/compliance/payment.
- Refund/cancellation không vượt risk appetite đã định.
- Support backlog và SLA trong năng lực.
- Data completeness và assignment integrity đạt.
- Có kill switch và người chịu trách nhiệm.

**Safety gate không phải KPI có thể lấy conversion bù vào.** Một primary metric tốt không cho phép bỏ qua vi phạm bảo mật hoặc rủi ro khách hàng nghiêm trọng.

## 40. Ramp theo giai đoạn và giữ khả năng học

Một rollout có thể tăng exposure theo từng giai đoạn, ví dụ:

| Giai đoạn | Quy mô minh họa | Gate trước bước tiếp |
| --- | ---: | --- |
| **Pilot** | 5% eligible traffic | Tracking, incident response, support capacity |
| **Ramp 1** | 20% | Fidelity, primary outcome maturity, guardrails |
| **Ramp 2** | 50% | Economics, market/device mix, operational stability |
| **Broad rollout** | 100% | Evidence đủ, owner phê duyệt, rollback readiness |

Các tỷ lệ trên chỉ minh họa cấu trúc. **Không chọn 5% hay 20% một cách tùy tiện**: quy mô pilot phải dựa trên blast radius, khả năng phát hiện harm, sample size cần thiết, supply/cluster effects và compliance.

Nếu có thể, duy trì **holdout** trong giai đoạn mở rộng để đánh giá tác động tiếp. Nếu loại holdout vì đã triển khai toàn bộ, phải chọn thiết kế thay thế và ghi rõ mức giảm độ chắc chắn.

## 41. Stopping rules và rollback

Một stopping rule phải chỉ rõ:

- **Metric/incident** nào kích hoạt.
- **Threshold hoặc severity** đã được phê duyệt.
- Cửa sổ xác nhận, trừ trường hợp cần phản ứng tức thì.
- Ai có quyền dừng, ai thực hiện rollback.
- Hành động tạm thời nào để bảo vệ người dùng.
- Cách lưu log, snapshot và đánh giá sau sự cố.
- Điều kiện để khởi động lại.

Phân biệt:

1. **Stop-for-harm:** bảo vệ người dùng/hệ thống khi có tín hiệu rủi ro nghiêm trọng; không nhất thiết đợi test đủ sample.
2. **Stop-for-futility:** dừng khi thiết kế và bằng chứng cho thấy không còn khả năng đạt tiêu chí trong budget/time; cần method pre-specified.
3. **Stop-for-success:** chỉ áp dụng nếu sequential design và decision rule cho phép; không dừng tùy ý khi dashboard vừa vượt threshold.
4. **Stop-for-data-invalidity:** ngừng readout hoặc exposure khi assignment/source không đáng tin.

Nếu rollback xảy ra, không xóa dữ liệu treatment hoặc xóa lịch sử; ghi **incident, exposure duration, affected population và hậu quả còn lại**.

## 42. Phân tích phân khúc sau triển khai

Phân khúc giúp phát hiện hành động có thể chỉ phù hợp với một nhóm:

- New vs returning users.
- Mobile vs web.
- Market/region.
- Acquisition channel.
- Booking category hoặc mức độ phức tạp của quy trình.
- Nhóm vận hành hoặc thời điểm sử dụng.

Quy tắc:

- Xác định subgroup bằng biến **pre-treatment** nếu dùng để suy luận treatment heterogeneity.
- Ưu tiên subgroup đã định trước.
- Báo **n, effect, CI, coverage và interaction test**.
- Điều chỉnh multiplicity hoặc dùng hierarchical shrinkage khi phù hợp.
- Không chọn subgroup thắng tình cờ sau hàng chục phép so sánh.
- Không triển khai targeted policy từ phân tích post hoc khi chưa xác nhận.

“Có ý nghĩa ở mobile nhưng không có ý nghĩa ở web” không tự chứng minh hai effect khác nhau. Cần kiểm tra **interaction** trực tiếp.

## 43. Độ bền của tác động và hiệu ứng muộn

Một hành động có thể tăng conversion ngắn hạn nhưng giảm retention hoặc tăng refund sau đó. Kế hoạch đo nên chia:

| Horizon | Câu hỏi |
| --- | --- |
| **D0–D3** | Hành động có được thực thi, hệ thống có ổn định? |
| **D7** | Hành vi chuyển đổi ban đầu có thay đổi? |
| **D30** | Refund/cancel, support resolution và contribution đã rõ hơn chưa? |
| **D60–D90** | Người dùng có quay lại, có repeat booking hoặc rời bỏ? |
| **Quarterly** | Chi phí duy trì, capacity, market mix và tác động dài hạn? |

Không so cohort chưa đủ D30 với cohort đã đủ D30. Với retention, survival/censoring cần được xử lý; user chưa đủ thời gian theo dõi không thể mặc định là churn.

## 44. Chi phí thực thi và tổng giá trị sau hành động

Một measurement plan có thể theo dõi:

- Chi phí xây dựng và duy trì.
- Cost per eligible/exposed user.
- Chi phí hỗ trợ và xử lý khiếu nại.
- Contribution margin trên incremental outcome.
- Refund, cancellation, payment failures và fraud losses.
- Chi phí cơ hội của holdout hoặc rollout chậm.
- Chi phí rollback, đào tạo và thay đổi quy trình.

Không cộng **GMV**, số booking và giá trị margin như thể cùng đơn vị. Nêu rõ horizon, tiền tệ, variable/fixed cost và chi phí nào đã/ chưa được trừ. Nếu chỉ có giả định, ghi **SCENARIO** thay vì gọi đó là realized ROI.

## 45. Thu thập phản hồi định tính bổ sung

Metrics cho biết **điều gì thay đổi**, nhưng đôi khi không giải thích **vì sao**. Có thể bổ sung:

- Phỏng vấn người dùng đã nhận và chưa nhận hành động.
- Phản hồi của support agents.
- Quan sát quy trình tại các nhóm vận hành.
- Phân loại lý do cancellation/refund.
- Survey về độ rõ ràng, niềm tin và trải nghiệm.
- Ghi nhận sự cố và phản hồi mở.

Khi tổng hợp, nêu cách chọn người tham gia, thời gian, câu hỏi, cách mã hóa chủ đề và hạn chế đại diện. **Một câu trích dẫn không phải ước lượng prevalence**; không chọn riêng câu nói phù hợp với khuyến nghị.

## 46. Đo survey và tránh thay đổi công cụ giữa kỳ

Nếu sử dụng survey:

- Giữ wording, thang đo và phương thức mời nhất quán.
- Ghi response rate và nonresponse patterns.
- Xem xét survey timing có làm thay đổi hành vi hoặc tạo fatigue không.
- Phân biệt satisfaction, effort, trust và intent.
- Không suy ra hành vi thực tế từ ý định nếu chưa kiểm tra.
- Nếu thay câu hỏi/thang đo, tạo version mới và xem khả năng so sánh.

Survey chỉ là một nguồn trong measurement plan; cần nối với outcome/behavior khi có thể và tôn trọng consent/privacy.

## 47. Governance: ai chịu trách nhiệm đo và quyết định?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Action owner** | Xác nhận mục tiêu, scope và thay đổi thực thi |
| **Measurement owner** | Metric contract, design, analysis plan, report |
| **Data Engineering** | Source, pipeline, watermark, quality checks |
| **Operations** | Fidelity, capacity, support/refund response |
| **Finance** | Contribution, cost, accounting assumptions |
| **Engineering** | Feature flag, monitoring, rollback |
| **Risk/Privacy** | Safety, compliance, data access |
| **Decision owner** | Continue/adjust/expand/hold/stop |

Không để cùng một người tự định nghĩa metric, tự sửa source, tự xác nhận kết quả và tự phê duyệt rollout mà không có review phù hợp. Quyền hạn phải tương xứng rủi ro.

## 48. Bảo vệ dữ liệu và quyền riêng tư trong đo lường hậu triển khai

- Chỉ thu thập trường dữ liệu cần cho metric contract.
- Dùng aggregation/pseudonymous IDs trong báo cáo phổ thông.
- Không đưa email, số điện thoại, địa chỉ, payment token hoặc raw identifiers vào dashboard chia sẻ rộng.
- Phân quyền source query và raw-level QA pack.
- Kiểm soát cell size trong subgroup để giảm nguy cơ tái nhận dạng.
- Lưu retention, access log và mục đích sử dụng.
- Không coi hash email/số điện thoại đơn giản là dữ liệu đã ẩn danh.
- Khi có privacy incident, kích hoạt policy response; không chờ báo cáo outcome.

Đo lường tốt không cần phơi bày dữ liệu cá nhân. Cần công bố **định nghĩa, quy trình, quyền truy cập và aggregate evidence** phù hợp.

## 49. Cách viết báo cáo sau hành động

Một báo cáo hậu triển khai nên gồm:

1. **Action summary:** đã triển khai gì, cho ai, ở đâu và từ khi nào?
2. **Implementation fidelity:** bao nhiêu người đủ điều kiện, được gán, tiếp xúc và thực hiện đúng?
3. **Primary outcome:** counts, rates, effect, uncertainty, baseline và counterfactual.
4. **Guardrails:** support, refund, cancellation, payment, privacy, latency.
5. **Economics:** margin, cost, hurdle, projection và sensitivity.
6. **Data quality:** source, maturity, missingness, SRM, restatement.
7. **Limitations:** causal validity, external validity, subgroup/multiple testing.
8. **Decision:** continue, adjust, expand, hold, stop hoặc rollback.
9. **Owner and timing:** hành động tiếp, deadline, review date.
10. **Version:** dataset as-of, metric contract, analysis version và revision log.

Phân biệt câu:

- “**Đã quan sát** conversion treatment cao hơn 1,5 pp.”
- “**Ước lượng ITT** của treatment so với holdout là +1,5 pp dưới thiết kế và assumptions đã nêu.”
- “**Đề xuất** mở rộng có điều kiện vì effect point vượt hurdle nhưng lower bound chưa vượt hurdle.”

Ba câu này không thay thế nhau.

## 50. Bài tập độc lập: đo lường sau khi triển khai nhắc lịch trả xe

Đây là **bộ dữ liệu giả định riêng**, không cộng dồn với ví dụ C/T chính. Một nhóm triển khai tính năng **nhắc lịch trả xe và hướng dẫn hoàn tất thủ tục**:

| Metric | Control E | Treatment F |
| --- | ---: | ---: |
| **Eligible assigned users** | **5.000** | **5.000** |
| **Confirmed/recompleted outcome D7** | **700** | **760** |
| **Not completed D7** | **4.300** | **4.240** |
| **Users exposed to reminder** | — | **4.400** |
| **Support users D7** | **150** | **180** |
| **Cancellation users D30** | **40** | **48** |

Giả định bài tập:

- Assignment ngẫu nhiên 1:1 theo canonical eligible user; không crossover/interference trong toy.
- Primary outcome: có ít nhất một **confirmed return-completion** trong D7 sau assignment; ITT theo assigned users.
- D7/D30 đã mature và source COMPLETE trong bài tập chuẩn.
- Baseline mô tả trước rollout: **13,5%** trong bốn tuần.
- Contribution margin **100.000 VNĐ** cho mỗi incremental completion.
- Cost F **600 VNĐ cho mỗi eligible treated user**, kể cả người không hoàn tất.
- Quy mô rollout dự kiến: **25.000 eligible users** tương tự.
- CI dùng **Wald two-sided 95%** với independent-user assumption để thực hành.
- Chưa tính fixed costs, cancellation impact beyond counts, capacity và long-term retention.

### 50.1. Câu hỏi tự giải

1. Viết decision contract cho Product owner: giữ E, điều chỉnh F, tiếp tục test, ramp hay rollout?
2. Tính tỷ lệ primary outcome ở E và F, chênh **điểm phần trăm** và uplift tương đối.
3. Tính SE và Wald 95% CI của effect F−E; đổi sang pp.
4. Tính break-even uplift từ CM 100.000 và cost 600 VNĐ/user.
5. So point effect và hai cận CI với hurdle. Có đủ bằng chứng để nói lower bound vượt hòa vốn không?
6. Với N=25.000, tính incremental completions, contribution, treatment cost và point net.
7. Truyền CI effect qua hàm net khi CM/cost/N cố định. Khoảng net có thể âm không?
8. Tính exposure rate F, support rate E/F và cancellation rate E/F.
9. Baseline 13,5% và treatment 15,2% tạo chênh +1,7 pp. Vì sao đây không phải estimate nhân quả chính?
10. Đề xuất lịch đo D1/D7/D30/D90 và một owner cho mỗi tầng.
11. Nêu 6 data-quality gates trước khi gọi kết quả là final.
12. Nếu adoption thấp, phân biệt implementation issue với action theory không hiệu quả.
13. Nếu cancellation tăng, primary conversion tăng có đủ để mở rộng không?
14. Nếu không thể giữ holdout, nêu một thiết kế thay thế và assumptions.
15. Viết báo cáo 5–7 câu với **điều đã biết, điều chưa biết, quyết định và ngày review**.

**Hãy tự làm trước khi xem đáp án.** Không dùng sample size, margin hoặc cost của ví dụ C/T chính.

## 51. Đáp án bài tập: effect, uncertainty và economics

### 51.1. Tỷ lệ và effect

\[
\widehat p_E=700/5000=0{,}14=14{,}0\%,
\]

\[
\widehat p_F=760/5000=0{,}152=15{,}2\%.
\]

\[
\boxed{
\widehat\Delta_{F-E}=0{,}152-0{,}14
=0{,}012=+1{,}2\ \mathrm{pp}.
}
\]

Relative uplift:

\[
\frac{0{,}012}{0{,}14}
\approx\boxed{+8{,}5714\%\ \text{tương đối}}.
\]

### 51.2. SE và CI

\[
\widehat{SE}=
\sqrt{
\frac{0{,}14(0{,}86)}{5000}
+
\frac{0{,}152(0{,}848)}{5000}
}
\approx0{,}00706110.
\]

\[
CI_{95\%}\approx0{,}012\pm1{,}96(0{,}00706110)
=[-0{,}00183977;\ +0{,}02583977].
\]

\[
\boxed{CI_{95\%}\approx[-0{,}1840;\ +2{,}5840]\ \mathrm{pp}.}
\]

Khoảng chứa 0; không thể kết luận chắc chắn effect dương theo xấp xỉ này. Cũng không được kết luận “F không hiệu quả” vì khoảng vẫn chứa lợi ích đáng kể.

### 51.3. Hurdle và giá trị

\[
\boxed{\Delta_{\mathrm{BE}}=600/100000=0{,}006=+0{,}6\ \mathrm{pp}.}
\]

Với N=25.000:

\[
Incremental\ completions=25000(0{,}012)=\boxed{300}.
\]

\[
Gross\ contribution=300(100000)=\boxed{30\ \text{triệu VNĐ}}.
\]

\[
Treatment\ cost=25000(600)=\boxed{15\ \text{triệu VNĐ}}.
\]

\[
\boxed{Point\ net=+15\ \text{triệu VNĐ}.}
\]

Effect-CI-transformed net:

\[
Net(\Delta)=25000(100000\Delta-600),
\]

\[
\boxed{
Net_{\mathrm{CI\ transformed}}
\approx[-19{,}60;\ +49{,}60]\ \text{triệu VNĐ}.
}
\]

Point effect +1,2 pp vượt hurdle +0,6 pp nhưng **lower CI −0,184 pp không vượt hurdle**. Vì vậy chưa đạt gate bảo thủ yêu cầu lower bound cao hơn hurdle. Khoảng net có thể âm và chỉ cố định economics, không phải full forecast.

### 51.4. Exposure và guardrails

Exposure F:

\[
4400/5000=\boxed{88\%}.
\]

Support:

\[
150/5000=3{,}0\%,\qquad180/5000=3{,}6\%,
\]

chênh mô tả **+0,6 pp**.

Cancellation:

\[
40/5000=0{,}8\%,\qquad48/5000=0{,}96\%,
\]

chênh mô tả **+0,16 pp**.

Các chênh guardrail này cần uncertainty, maturity và đánh giá severity trước khi kết luận harm. Tuy nhiên nếu có incident nghiêm trọng, phải phản ứng theo safety policy ngay.

### 51.5. Vì sao baseline không thay holdout?

Treatment F 15,2% so với baseline 13,5% là **+1,7 pp before–after**. Nhưng baseline không kiểm soát seasonality, traffic mix, supply, pricing hoặc campaign. Estimate nhân quả chính trong bài là **F−E cùng kỳ = +1,2 pp** theo giả định randomized holdout.

### 51.6. Lịch đo và đề xuất

| Khi nào | Đo gì | Owner |
| --- | --- | --- |
| **D1** | Exposure 88%, errors, event logging, latency | Engineering/Product |
| **D7** | Completion ITT, support, data completeness | Data/Product |
| **D30** | Cancellation, refund, support resolution | Operations/Finance |
| **D90** | Repeat usage/retention, contribution, cost duy trì | Product/Finance |

Nếu exposure chỉ 88%, cần xem delivery/version/eligibility trước khi cho rằng **hành động không hiệu quả**. Nếu cancellation tăng và có harm vượt threshold, primary completion tốt không đủ để tự động mở rộng.

Nếu không thể holdout, có thể dùng **DiD** với nhóm/địa điểm so sánh, nhưng cần parallel trends, không có shock khác nhau và composition ổn định; nếu chỉ có một chuỗi, có thể xem ITS với nhiều điểm trước/sau và kiểm soát seasonality.

### 51.7. Báo cáo mẫu

> “Sau khi triển khai giả định nhắc lịch trả xe, completion D7 là **15,2% ở F** và **14,0% ở E**, chênh ITT ước lượng **+1,2 pp**. Wald CI 95% là **[−0,184; +2,584] pp**, trong khi ngưỡng hòa vốn theo CM 100.000 VNĐ và cost 600 VNĐ/eligible user là **+0,6 pp**, nên lower bound chưa vượt hurdle. Với 25.000 users tương tự, point net projection là **+15 triệu VNĐ**, nhưng khoảng biến đổi theo CI còn có thể âm. Exposure F đạt **88%**, support và cancellation có chênh mô tả cần theo dõi; các chỉ số này chưa tự chứng minh causal harm. **Đề xuất** chưa full rollout chỉ theo point estimate; kiểm tra fidelity/source/guardrails và cân nhắc test tiếp hoặc ramp có holdout nếu an toàn. Product/Data/Operations phải chốt owner, ngày D30/D90 review và tiêu chí rollback.”

Đây là báo cáo toy, không phải quyết định thực tế.

## 52. Python: đối chiếu bài tập độc lập

~~~python
from math import sqrt, isclose

n_e, y_e = 5000, 700
n_f, y_f = 5000, 760
p_e, p_f = y_e/n_e, y_f/n_f
delta = p_f-p_e
se = sqrt(p_e*(1-p_e)/n_e + p_f*(1-p_f)/n_f)
lo, hi = delta-1.96*se, delta+1.96*se

N = 25_000
cm = 100_000
cost = 600
hurdle = cost/cm
net = lambda d: N*(cm*d-cost)

assert isclose(p_e,.14)
assert isclose(p_f,.152)
assert isclose(delta,.012)
assert isclose(se,.007061104729431507)
assert isclose(lo,-.0018397652696857704)
assert isclose(hi,.025839765269685736)
assert isclose(hurdle,.006)
assert isclose(N*delta,300)
assert isclose(net(delta),15_000_000)
assert isclose(net(lo),-19_599_413.174214426)
assert isclose(net(hi),49_599_413.17421434)

print({
    "rates":[p_e,p_f],
    "effect_pp":100*delta,
    "relative_uplift_percent":100*delta/p_e,
    "wald_95_ci_pp":[100*lo,100*hi],
    "break_even_pp":100*hurdle,
    "net_point_vnd":net(delta),
    "net_bounds_vnd":[net(lo),net(hi)],
    "exposure_rate_F":4400/5000,
    "support_rate_E_F":[150/5000,180/5000],
    "cancellation_rate_E_F":[40/5000,48/5000],
})
~~~

Mã chỉ kiểm tra phép tính từ input giả định, không chứng minh nguồn và thiết kế đánh giá thực tế.

## 53. Các sai lầm thường gặp khi đo lường sau hành động

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| **Đo sau khi làm nhưng không có câu hỏi quyết định** | Dashboard nhiều số, không ai biết làm gì | Decision contract trước |
| **Gọi triển khai xong là thành công** | Nhầm output với outcome/impact | Đo riêng fidelity, outcome và impact |
| **Dùng baseline làm counterfactual** | Gán seasonality/trend cho action | Holdout hoặc design phù hợp |
| **Chỉ đo một metric chính** | Che harm/side effects | Primary + guardrails + lagging |
| **Đổi KPI sau khi xem kết quả** | Cherry-pick | Pre-specify; hậu nghiệm ghi exploratory |
| **Lọc chỉ người đã thấy treatment** | Post-treatment selection | ITT theo assignment |
| **Exposure cao được coi là impact** | Adoption không chứng minh hiệu quả | Đo outcome và counterfactual |
| **Mẫu số thay đổi giữa kỳ** | Tỷ lệ không so sánh được | Metric contract/version |
| **Pending outcome tính bằng zero** | Đánh giá sai | UNKNOWN/PENDING và maturity |
| **D7 dùng ngày lịch ở chart nhưng 7×24h trong query** | Cửa sổ không nhất quán | Chốt time origin/window |
| **Event time lẫn ingestion time** | Late events làm méo cohort | Timestamp semantics + watermark |
| **Không dedup user/booking** | Numerator inflated | Identity/event key QA |
| **Không check SRM/assignment** | Causal inference có thể sai | Assignment audit |
| **Không có holdout vẫn gọi lift causal** | Overclaim | DiD/ITS/matched hoặc descriptive |
| **DiD không xem pre-trends** | Parallel trends không được hỗ trợ | Trend plots và sensitivity |
| **ITS bỏ qua seasonality/autocorrelation** | CI/impact sai | Model chuỗi thời gian phù hợp |
| **Xem p-value mỗi giờ và dừng khi đẹp** | Sai kiểm soát error | Sequential design/decision boundaries |
| **Không theo dõi adoption/fidelity** | Không phân biệt implementation fail với theory fail | Fidelity metrics |
| **Support/refund chỉ ghi rate không có mẫu số** | Người đọc không hiểu denominator | Counts, unit, window |
| **Guardrail không có owner** | Không ai phản ứng | Threshold, escalation, owner |
| **Conversion tăng bù cho privacy incident** | Đánh đổi không chấp nhận được | Non-compensatory safety gate |
| **Chỉ báo point estimate** | Che uncertainty | CI/effect range và assumptions |
| **CI effect biến đổi thành full P&L forecast** | Bỏ uncertainty của economics | Ghi fixed CM/cost/N |
| **GMV gọi là contribution** | Phóng đại giá trị | Finance-approved CM |
| **Cost chỉ tính trên converters** | Sai cost unit | Cost per treated eligible |
| **Không tính fixed/ongoing costs** | Net bị cao hơn thực tế | Cost model theo horizon |
| **Rollout population khác trial population** | External validity yếu | Population validation |
| **Subgroup chọn sau hoc** | Multiple testing | Pre-specification/replication |
| **Retention chưa đủ maturity bị coi là churn** | Bias do censoring | Survival/time-to-event methods |
| **Survey intent coi là behavior** | Overclaim | Triangulate behavioral outcomes |
| **Không có as-of/version** | Không tái tạo báo cáo | Dataset/metric/code versions |
| **Backfill sửa kết quả nhưng không lưu lịch sử** | Mất audit trail | Revision log và diff |
| **Chia raw PII để reviewer tự kiểm** | Rủi ro riêng tư | Permissioned QA pack/aggregates |
| **Tự ghi PASS cho giả định chưa kiểm** | Tạo cảm giác bảo đảm giả | PASS/FAIL/ASSUMED/NOT_EVALUATED |
| **Không có rollback plan** | Khó giới hạn thiệt hại | Kill switch/owner/response |
| **Không ghi ngày review** | Hành động kéo dài vô hạn | Deadline và decision gates |

## 54. Checklist nghiệm thu measurement plan

### 54.1. Mục tiêu và quyết định

- [ ] Có action ID, phạm vi, ngày triển khai và population.
- [ ] Có decision owner và các owner thực thi/đo lường.
- [ ] Biết sẽ chọn giữa **continue, adjust, expand, hold, stop, rollback**.
- [ ] Có theory of change và các giả định cơ chế.
- [ ] Có tiêu chí thành công, failure và safety gates.
- [ ] Nếu plan lập sau khi xem outcome, phân biệt exploratory/post hoc.

### 54.2. Metric, baseline và counterfactual

- [ ] Primary outcome có metric contract/version.
- [ ] Numerator, denominator, grain, eligibility, time origin/window rõ.
- [ ] Baseline có cùng định nghĩa và nêu các khác biệt.
- [ ] Target không bị nhầm với counterfactual.
- [ ] Có randomized holdout hoặc nêu rõ thiết kế thay thế.
- [ ] ITT và exposure/adoption được phân biệt.
- [ ] Leading, intermediate, lagging và guardrails có chủ sở hữu.

### 54.3. Thời gian và dữ liệu

- [ ] Lịch D0/D1/D7/D30/D90 hoặc horizon phù hợp.
- [ ] D7/D30 maturity, watermark, event time và timezone được kiểm.
- [ ] Pending/unknown khác non-converted.
- [ ] Identity, duplicates, assignment, SRM và exclusions được đối soát.
- [ ] Data completeness được đánh giá theo arm/segment.
- [ ] Có data as-of, source manifest, lineage và version.
- [ ] Data-quality FAIL có hành động cụ thể.

### 54.4. Impact, economics và risk

- [ ] Effect, direction, unit, CI và assumptions được báo.
- [ ] Phương pháp inference phù hợp design, cluster và repeated measures.
- [ ] Không peeking tùy tiện hoặc cherry-pick subgroup.
- [ ] Hurdle được tính từ CM và cost đúng đơn vị.
- [ ] Point net tách khỏi realized financial result.
- [ ] CI-transformed net ghi rõ fixed economics assumptions.
- [ ] Guardrails có threshold, severity, maturity và escalation.
- [ ] Privacy/compliance/safety là gate riêng.
- [ ] External validity và khả năng mở rộng được xem xét.

### 54.5. Thực thi và học hỏi

- [ ] Có fidelity/adoption metrics.
- [ ] Có alert routing, incident owner và response time.
- [ ] Có stop-for-harm/data-invalidity/futility rules.
- [ ] Có rollback/kick-switch và điều kiện khởi động lại.
- [ ] Có holdout hoặc thiết kế đánh giá khi mở rộng nếu khả thi.
- [ ] Có survey/qualitative feedback khi cần, không thay thế behavior metric.
- [ ] Có report cadence và decision log.
- [ ] Có review date, action owner và điều kiện làm đổi quyết định.

## 55. Mẫu measurement charter sau triển khai

| Trường | Nội dung cần điền |
| --- | --- |
| **Action ID/version** | Tên hành động, release/version |
| **Action date/scope** | Ngày bật, markets/channels/population |
| **Decision owner** | Người duyệt bước tiếp |
| **Theory of change** | Cơ chế dự kiến dẫn từ action tới outcome |
| **Primary metric** | Metric name/version, numerator/denominator/grain |
| **Estimand** | ITT/treatment effect/observed change |
| **Baseline** | Kỳ, cohort, value, source, limitations |
| **Counterfactual/design** | Holdout/RCT/DiD/ITS/descriptive |
| **Target/hurdle** | Threshold, nguồn và thời điểm xác định |
| **Implementation metrics** | Eligible, assignment, delivery, exposure, fidelity |
| **Guardrails** | Metric, window, threshold, owner |
| **Data sources** | Source of truth, watermark, access, lineage |
| **Schedule** | D1/D7/D30/D90, weekly/monthly |
| **Analysis method** | Estimator, CI, clustering, sequential plan |
| **Economics** | CM, cost, fixed costs, N, sensitivity |
| **Decision gates** | Continue/adjust/expand/hold/stop/rollback |
| **Privacy controls** | Aggregation, permissions, retention |
| **Report/version** | Data as-of, metric/code/memo version |
| **Review date** | Ngày và điều kiện xem xét lại |

## 56. Mẫu báo cáo hậu triển khai một trang cho ví dụ chính

| Thành phần | Nội dung toy |
| --- | --- |
| **Action** | Quy trình nhắc xác nhận mới |
| **Population/design** | Randomized holdout, 8.000 user mỗi arm |
| **Baseline** | 18,5% trước rollout, mô tả bối cảnh |
| **Implementation fidelity** | 7.360/8.000 treatment users exposed = 92% |
| **Primary outcome** | C 1.600/8.000=20,0%; T 1.720/8.000=21,5% |
| **Effect** | **+1,5 pp**, tương đối **+7,5%** |
| **Wald 95% CI** | **[+0,2435; +2,7565] pp** |
| **Economics** | CM=120.000 VNĐ/incremental user; cost=800 VNĐ/treated eligible |
| **Break-even** | **+0,6667 pp** |
| **Rollout scenario** | N=30.000 eligible users |
| **Point projection** | +450 incremental users; gross 54M; cost 24M; net **+30M VNĐ** |
| **Effect-CI-transformed net** | **[−15,23; +75,23]M VNĐ**, fixed economics only |
| **Guardrails** | Support 4,0→4,5%; refund/cancel 1,0→1,3% trên assigned |
| **Data status** | Giả định toy source COMPLETE/mature; production cần QA |
| **Decision implication** | Lower CI chưa vượt hurdle; không tự full rollout theo conservative gate |
| **Next action** | Kiểm tra guardrails/fidelity, tiếp tục holdout/ramp theo owner |
| **Review** | D7 primary; D30 refund/cancel; D90 durability |

Đoạn đọc trong review:

> “Quy trình nhắc xác nhận mới có confirmed D7 rate **21,5%** so với **20,0%** ở holdout, effect ITT ước lượng **+1,5 pp** với Wald CI **[+0,2435; +2,7565] pp**. Exposure treatment là **92%**, cần xem fidelity của 8% còn lại. Theo giả định contribution 120.000 VNĐ/incremental confirmed user và cost 800 VNĐ/treated eligible user, hurdle là **+0,6667 pp**; point net cho 30.000 users là **+30 triệu VNĐ**, nhưng khoảng chuyển đổi từ effect CI còn có phần âm. Support/refund-cancel là guardrails cần theo dõi và có owner phản ứng. Đề xuất chưa tự động full rollout; tiếp tục đánh giá theo holdout, D30/D90 và các safety gates đã phê duyệt.”

## 57. Kết luận: đo lường biến hành động thành chu trình học hỏi

Một measurement plan tốt nối:

\[
\boxed{
\text{Hành động}
\rightarrow\text{Fidelity}
\rightarrow\text{Outcome}
\rightarrow\text{Counterfactual}
\rightarrow\text{Economics + Guardrails}
\rightarrow\text{Quyết định tiếp theo}.
}
\]

Trong ví dụ chính, treatment đạt **92% exposure**, confirmed D7 effect **+1,5 pp**, CI **[+0,2435; +2,7565] pp**, point net dự phóng **+30 triệu VNĐ** nhưng khoảng chuyển đổi từ effect CI còn chứa net âm. Cận dưới effect chưa vượt hurdle **+0,6667 pp**, vì vậy một kết quả conversion có tín hiệu dương vẫn cần cân nhắc kinh tế, guardrails và external validity trước khi mở rộng.

Bài tập E/F cho thấy cùng quy trình áp dụng được cho hành động khác: **+1,2 pp** point effect không thay thế việc kiểm tra CI, hurdle, adoption, cancellation và lịch review. Khi không có holdout, có thể dùng thiết kế khác nhưng phải công bố assumptions và giảm mức khẳng định nhân quả tương ứng.

**Ghi nhớ:** **Đừng chỉ hỏi “hành động có được thực hiện chưa?” Hãy hỏi “được thực hiện cho ai, đúng đến đâu, kết quả nào thay đổi so với điều gì sẽ xảy ra nếu không hành động, tác dụng phụ là gì, dữ liệu đã đủ chưa và ai sẽ quyết định bước tiếp theo?”** Kế hoạch đo lường có giá trị khi mỗi kết quả gắn với một quyết định, mỗi rủi ro có người chịu trách nhiệm và mỗi lần cập nhật đều có thể kiểm tra lại.
