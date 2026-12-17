# Đề xuất hành động phù hợp với mức độ chắc chắn của bằng chứng

## 1. Từ một phát hiện thú vị đến một quyết định có trách nhiệm

Một ứng dụng cho thuê đang thử cách hiển thị mới cho bước xác nhận đặt thuê. Nhóm Product nhận thông báo: “Biến thể B tăng conversion từ **10,0%** lên **10,8%**. Có nên triển khai cho toàn bộ người dùng?”

Câu trả lời **không thể chỉ dựa vào dấu dương của chênh lệch**. Trước khi quyết định, người phân tích cần trả lời ít nhất bốn nhóm câu hỏi:

1. **Chất lượng bằng chứng:** hai nhóm có được phân bổ hợp lệ không, dữ liệu đã đủ thời gian quan sát chưa, chỉ số có bị thay đổi cách ghi nhận không?
2. **Độ bất định:** mức tăng được ước lượng chính xác tới đâu, điều gì vẫn có thể xảy ra nếu triển khai ở quy mô khác?
3. **Giá trị và rủi ro kinh doanh:** thêm booking có đóng góp bao nhiêu, phải chi thêm bao nhiêu, có rủi ro đối với thanh toán, hoàn tiền hoặc trải nghiệm khách?
4. **Đặc điểm hành động:** có thể triển khai theo giai đoạn, giám sát, dừng hoặc rollback không; chi phí bỏ lỡ cơ hội có lớn không?

Trong chương **Hỗ trợ quyết định** của mô-đun **DATA_ANALYTICS**, ta kết nối câu hỏi kinh doanh với kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ.

**Mục tiêu bài này không phải tìm một con số “đủ chắc” áp dụng cho mọi quyết định.** Mục tiêu là biết khi nào nên **hành động ngay, thử nhỏ, thu thập thêm dữ liệu, chờ xác minh, giữ nguyên hoặc rollback**, tương ứng với độ tin cậy, quy mô hậu quả và tính đảo ngược của quyết định.

**Tất cả số liệu, mức tiền, ngưỡng, tình huống và các nhóm được nêu là dữ liệu giả định phục vụ học tập.** Không có thông tin nào trong bài là kết quả đo lường nội bộ, một policy đang áp dụng hay cam kết về tác động thật của sản phẩm.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển “có tăng không?” thành **decision question** với lựa chọn, mục tiêu, ràng buộc và thời hạn.
2. Phân loại bằng chứng **mô tả, tương quan, quan sát có điều chỉnh, quasi-experimental, randomized** và hiểu giới hạn của từng loại.
3. Tách **độ chắc chắn của dữ liệu, độ chắc chắn của ước lượng, độ chắc chắn nhân quả và độ phù hợp khi chuyển sang dân số triển khai**.
4. Đọc chênh **điểm phần trăm (pp)**, khoảng tin cậy, hiệu quả tối thiểu có ý nghĩa và chi phí thay đổi.
5. Tính **ngưỡng hòa vốn (break-even uplift)** từ contribution margin và chi phí trên đơn vị tiếp xúc.
6. Biến uncertainty thành **khoảng kịch bản giá trị**, không trình bày point estimate như lợi ích chắc chắn.
7. Chọn hành động tùy **mức rủi ro, reversibility, time pressure, learning value** và guardrails.
8. Dùng **gates và stopping rules** đã chốt trước để tránh đưa ra quyết định theo cảm giác.
9. Phân biệt frequentist CI với **xác suất kịch bản theo giả định** và hiểu EVPI/EVSI ở mức khái niệm.
10. Viết một **decision memo** có owner, bằng chứng, điều chưa biết, hành động, ngày xem lại và điều kiện rollback.
11. Kiểm tra chất lượng thử nghiệm bằng SQL, tái lập phép tính Python/R mà không nhầm mô tả với nhân quả.
12. Giải bài tập độc lập có đáp án, đọc số đúng và đưa ra khuyến nghị có điều kiện.

## 3. Đơn vị phân tích là **quyết định**, không chỉ bảng số liệu

Một bản phân tích có thể mô tả sự thay đổi rất chi tiết nhưng không giúp ra quyết định nếu thiếu **action set**. Ví dụ:

| Câu hỏi thống kê | Câu hỏi quyết định cần thêm |
| --- | --- |
| Conversion B có cao hơn A? | Có nên thay màn xác nhận ngay, theo giai đoạn hay không? |
| Chênh lệch có p-value dưới 0,05? | Mức tăng đó có bù chi phí, rủi ro và công triển khai không? |
| Phân khúc nào tăng nhiều? | Có bằng chứng hợp lệ để chỉ triển khai phân khúc đó không? |
| Ngày nào doanh thu giảm? | Giảm do dữ liệu chậm, seasonality, supply hay treatment? |
| Mô hình dự báo tăng trưởng năm tới? | Nếu forecast sai, khả năng đảo ngược quyết định ra sao? |

Khuyến nghị tốt phải chỉ rõ **hành động nào tốt hơn phương án còn lại trong điều kiện và mức rủi ro nào**, chứ không chỉ kết luận “có chênh”.

## 4. Viết một decision contract trước khi xem kết quả

Đây là hợp đồng quyết định cho ví dụ chính:

| Trường | Ví dụ được chốt trước khi ra quyết định |
| --- | --- |
| **Decision owner** | Nhóm Product/Growth với quyền deploy, phối hợp Operations/Finance/Data |
| **Lựa chọn** | Giữ A; chạy thêm thử nghiệm; mở B theo giai đoạn; triển khai toàn bộ; rollback |
| **Primary outcome** | Tỷ lệ người đủ điều kiện có **booking confirmed** trong cửa sổ quan sát |
| **Unit** | canonical eligible user, một lần phân bổ vào A hoặc B |
| **Primary estimand** | \(p_B-p_A\) (chênh tỷ lệ chuyển đổi **tuyệt đối**) |
| **Guardrails** | Payment failure, refund/cancellation, latency, support tickets, data completeness |
| **Target population** | Nhóm người đủ điều kiện tương tự nhóm đã thử nghiệm |
| **Value metric** | Contribution margin của incremental confirmed booking, trừ chi phí treatment |
| **Deadline** | Ngày họp quyết định, có cửa sổ rollback và review đã xác định |
| **Evidence gate** | Assignment hợp lệ, mẫu số đúng, outcome đủ maturity, guardrails quan sát được |
| **Risk gate** | Không vượt mức hại nghiêm trọng dù primary metric thuận lợi |

Ở ví dụ chính, dùng **người đủ điều kiện** làm đơn vị; nếu một người có nhiều session, không đếm session như nhiều independent users. Nếu nhóm gán theo **warehouse, địa điểm, nhân viên hoặc account**, phải dùng đúng đơn vị phân bổ/cluster cho ước lượng và sai số chuẩn.

**Không đổi định nghĩa chỉ số sau khi nhìn số liệu** để biến kết quả thành đạt tiêu chí. Nếu metric cần được sửa vì lỗi nghiệp vụ, phải nêu methodology break, version mới và đánh giá lại.

## 5. Các tầng bằng chứng không xếp thành một thang điểm thần kỳ

| Loại bằng chứng | Điều có thể nói thận trọng | Điều chưa tự nói được |
| --- | --- | --- |
| **Dữ liệu mô tả** | “Trong 10.000 người, 1.000 người chuyển đổi” | Vì sao chuyển đổi hoặc tác động khi đổi UI |
| **Quan sát/tương quan** | “Người dùng tính năng X có tỷ lệ mua cao hơn” | X gây tăng tỷ lệ vì self-selection/confounding |
| **Quan sát có mô hình điều chỉnh** | “Chênh vẫn xuất hiện sau khi kiểm soát biến đã đo” | Đã loại hết unmeasured confounding |
| **Quasi-experiment** | Có thể ước lượng phản thực theo giả định của DiD/ITS/RDD... | Giả định luôn đúng; tự động khái quát ra mọi nơi |
| **Randomized experiment** | Có khả năng suy luận nhân quả cho điều trị/gán trong quần thể thử nghiệm nếu triển khai hợp lệ | Không tự bảo đảm external validity, cơ chế, economics, không có interference |
| **Replication nhiều kỳ/segment** | Tăng hiểu biết về độ bền và dị biệt | Không tự khắc phục dữ liệu nguồn sai hay publication bias |

**Mức “bằng chứng mạnh” không chỉ là tên phương pháp.** Một A/B ngẫu nhiên nhưng lỗi gán, sample ratio mismatch (SRM), dữ liệu mất 30% hoặc chọn outcome sau khi xem kết quả có thể ít đáng tin hơn một phân tích quan sát có quality controls tốt về một câu hỏi thuần mô tả. Cần đánh giá **đúng estimand và assumptions**.

## 6. Bốn chiều của mức độ chắc chắn

Không gom mọi thứ vào một nhãn “confidence 95%”.

| Chiều | Câu hỏi | Cách kiểm tra |
| --- | --- | --- |
| **Measurement certainty** | Booking, user và chi phí có được đo đúng không? | Dedup, denominator, watermark, source-of-truth |
| **Statistical precision** | Biên sai số của effect estimate rộng thế nào? | CI, SE, design effect, repeated users |
| **Causal validity** | Chênh lệch do can thiệp hay do khác population/thời gian? | Randomization, confounders, interference, pre-trends |
| **Transferability/decision relevance** | Kết quả có áp dụng cho rollout thật và mục tiêu kinh tế không? | Population mix, load, cost, ops readiness, guardrails |

Ví dụ một RCT có CI rất hẹp nhưng chỉ thử trên desktop trong giờ thấp điểm: **precision cao không đồng nghĩa certainty cao cho mobile giờ cao điểm**. Ngược lại một dataset đầy đủ có thể đo tỷ lệ hiện tại rất chính xác nhưng không chứng minh nhân quả của cách thiết kế mới.

## 7. Điều kiện **không được khuyến nghị rollout** trước khi xem uplift

Có những vấn đề phải xử lý trước các phép kiểm định thống kê:

1. **Sai nguồn định nghĩa:** tính booking_started nhưng gọi booking_confirmed.
2. **Thiếu outcome maturity:** người dùng B chưa đủ cửa sổ xác nhận vì được gán muộn.
3. **Thiếu nhóm đối chứng hợp lệ:** nhiều user tự chọn vào B, không có thiết kế khử confounding.
4. **SRM không giải thích được:** tỷ lệ phân bổ khác đáng kể kỳ vọng, cần điều tra logging/exclusions.
5. **Tỷ lệ thiếu event khác nhau giữa arms:** detector data-quality chưa đạt.
6. **Rủi ro không thể chấp nhận:** ví dụ payment data breach, tổn hại bảo mật/tuân thủ.
7. **Metric có dấu hiệu thao túng:** tăng confirmed bằng cách giảm kiểm tra chống gian lận.
8. **Không có rollback hoặc quyền owner rõ:** rollout mức tác động cao khi chưa có kiểm soát.

Với những trường hợp này, hành động phù hợp có thể là **sửa dữ liệu, dừng/rollback, kiểm tra lại thiết kế hoặc lấy bằng chứng bổ sung**, bất kể điểm ước lượng chính có vẻ đẹp đến đâu.

## 8. Độ chắc chắn cao không đồng nghĩa “effect lớn”

Ta cần tách:

- **Magnitude:** chênh A/B là +0,8 pp hay +0,08 pp?
- **Precision:** khoảng cho effect rộng hay hẹp?
- **Economic significance:** effect có vượt chi phí hoặc mục tiêu quan trọng không?
- **Causal credibility:** effect có thực sự do treatment?
- **Robustness:** có lặp lại qua kênh/kỳ và guardrails không?

Một effect gần **0** với CI rất hẹp có thể là bằng chứng **khá mạnh rằng hiệu quả không đáng kể về thực tế**. Một effect +10 pp với 20 người và CI rất rộng không thể được xem là chắc chắn chỉ vì magnitude lớn.

Nếu team định nghĩa **minimum worthwhile uplift** từ chi phí và business goal, câu hỏi quyết định có thể là “effect vượt ngưỡng này đến mức nào?” thay vì chỉ “effect khác 0 không?”.

## 9. Bối cảnh dữ liệu giả định xuyên suốt: hai nhóm A và B

Trong một thử nghiệm minh họa với người dùng đủ điều kiện, hai arms được gán ngẫu nhiên **1:1** theo canonical user ID, không có crossover, interference, missing outcome hay censoring trong bộ dữ liệu toy:

| Chỉ tiêu | Control A | Treatment B |
| --- | ---: | ---: |
| Eligible assigned users | **10.000** | **10.000** |
| Confirmed conversions | **1.000** | **1.080** |
| Non-converted assigned users | **9.000** | **8.920** |
| Observed conversion rate | **10,0%** | **10,8%** |
| Outcome window | Đủ maturity | Đủ maturity |
| Giả định về gán | Randomized theo user | Randomized theo user |

Các giả định kinh tế **cũng là giả định**:

- Contribution margin **120.000 VNĐ** trên mỗi **booking confirmed gia tăng thật sự**; không phải giá bán/GMV.
- Chi phí vận hành biến thể B **500 VNĐ trên mỗi người dùng được tiếp xúc B**, bất kể có chuyển đổi hay không.
- Giả định contribution margin và cost giữ tương tự nếu rollout tới **100.000 eligible users** cùng target population.
- Chưa cộng cost fixed launch/one-off, spillover, cannibalization, refunds thay đổi, staffing thresholds hoặc chi phí rủi ro. Nếu có phải tính riêng.

Đây là phép **chiếu kịch bản**, không phải doanh thu/cost đã ghi nhận. Trong vận hành thật cần kiểm tra cả **quality of booking** và effect trên biên lợi nhuận, không chỉ count.

## 10. Phân biệt chênh tuyệt đối, thay đổi tương đối và số đơn kỳ vọng

Hai tỷ lệ:

\[
\widehat p_A=\frac{1000}{10000}=0{,}10=10{,}0\%,
\quad
\widehat p_B=\frac{1080}{10000}=0{,}108=10{,}8\%.
\]

**Chênh tỷ lệ tuyệt đối**:

\[
\boxed{
\widehat\Delta=\widehat p_B-\widehat p_A
=0{,}108-0{,}10=0{,}008
=+0{,}8\ \text{điểm phần trăm (pp)}.
}
\]

**Uplift tương đối**:

\[
\frac{0{,}108-0{,}10}{0{,}10}
=\boxed{+8\%\ \text{tương đối}}.
\]

Với quy mô rollout dự kiến \(N=100.000\) eligible users trong quần thể tương tự, **điểm ước lượng** số conversions gia tăng:

\[
100000\times0{,}008
=\boxed{800\ \text{bookings gia tăng kỳ vọng}},
\]

**không phải đã chắc chắn có 800 bookings**. Đây là phép ngoại suy từ estimate và giả định khả năng áp dụng, chưa xét uncertainty và population shift. Ở quy mô 10.000 treated users như thử nghiệm, chênh dựa trên baseline A sẽ tương ứng **80 bookings** khi dùng hiệu ứng được ước lượng.

## 11. Tính độ bất định của chênh conversion trong ví dụ

Để minh họa, dùng **khoảng tin cậy Wald hai phía xấp xỉ 95%** cho chênh hai tỷ lệ nhị phân với các **người dùng độc lập giữa và trong arms**:

\[
\widehat{SE}(\widehat\Delta)
=\sqrt{
\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+
\frac{\widehat p_B(1-\widehat p_B)}{n_B}
}.
\]

Thay số:

\[
\widehat{SE}
=\sqrt{
\frac{0{,}10(0{,}90)}{10000}
+
\frac{0{,}108(0{,}892)}{10000}
}
\approx\boxed{0{,}0043167}.
\]

Đây là **0,43167 điểm phần trăm** cho standard error, khác **0,0043167 điểm phần trăm**.

\[
CI_{95\%}\approx\widehat\Delta\pm1{,}96\,\widehat{SE}
=0{,}008\pm1{,}96(0{,}0043167).
\]

\[
\boxed{
CI_{95\%}(\Delta)
\approx[-0{,}0004607;\ 0{,}0164607]
=[-0{,}0461;\ +1{,}6461]\ \mathrm{pp}.
}
\]

Với giả định thống kê minh họa, khoảng **chứa 0**. Như vậy ta chưa thể khẳng định chênh dương với tiêu chí kiểm định hai phía 5% tương ứng với khoảng này. **Không được kết luận “không có tác động”**; dữ liệu vẫn tương thích với cả một mức hại rất nhỏ lẫn lợi ích đáng kể.

**Giới hạn phương pháp:** Wald approximation có thể không phù hợp với xác suất cực nhỏ, mẫu nhỏ hoặc thiết kế phức tạp; có thể dùng Newcombe/Wilson-based intervals, bootstrap phù hợp hay mô hình phân cấp. Nên pre-specify method; không chọn khoảng thuận lợi nhất sau khi nhìn kết quả. Nếu randomization theo cluster, hiệu chỉnh dependence và unit of inference là bắt buộc.

## 12. Cách đọc 95% CI đúng và không tự gán xác suất

Một **frequentist 95% confidence interval** được xây theo một quy trình mà, dưới các giả định, sẽ bao phủ tham số cố định khoảng 95% khi lặp lại việc lấy mẫu. Nó **không** trực tiếp phát biểu:

> “Có 95% xác suất uplift thật nằm trong khoảng vừa tính.”

Phát biểu đó là một diễn giải xác suất về tham số đòi hỏi **mô hình Bayesian/posterior** hoặc khung khác có quy ước riêng. Cũng không nên xem CI cho effect như **prediction interval** cho số booking tương lai: biến động quy mô tiếp cận, mix khách, supply, seasonality và margin có thể tạo thêm bất định.

Điều đúng để trao đổi:

> “Với phương pháp Wald xấp xỉ và giả định người dùng độc lập, khoảng tin cậy 95% cho chênh B−A là khoảng **−0,046 đến +1,646 pp**. Khoảng còn rộng so với mức cải thiện cần thiết, nên bằng chứng chưa đủ để bảo đảm hiệu quả kinh tế khi rollout.”

Nếu dùng **Bayesian posterior**, phải mô tả prior, likelihood, kiểm tra mô hình và posterior probability của **\(\Delta>\Delta_{\mathrm{hòa\ vốn}}\)**; không chuyển CI thường sang xác suất mà không tính toán.

## 13. Chuyển mục tiêu kinh doanh thành ngưỡng hòa vốn

Giả sử mỗi conversion gia tăng tạo **120.000 VNĐ contribution margin**, còn mọi người dùng tiếp xúc B chịu **500 VNĐ incremental treatment cost**. Với \(N\) người triển khai và uplift thực \(\Delta\):

\[
\boxed{
Net(\Delta,N)
=N\left(120000\,\Delta-500\right)\ \mathrm{VNĐ}.
}
\]

Hòa vốn khi:

\[
120000\,\Delta_{\mathrm{BE}}-500=0,
\]

\[
\boxed{
\Delta_{\mathrm{BE}}
=\frac{500}{120000}
=0{,}0041667
\approx+0{,}4167\ \mathrm{pp}.
}
\]

Ngưỡng này dựa trên **các giả định kinh tế**; không phải ngưỡng thống kê, cũng không bao gồm một khoản phí cố định, chargeback, thay đổi cancellation, cơ hội chiến lược hoặc tổn thất do trải nghiệm kém. Nếu có chi phí setup \(F\), công thức hòa vốn thành:

\[
\Delta_{\mathrm{BE}}
=\frac{500+F/N}{120000}.
\]

**Ngưỡng “khác 0” và ngưỡng “đáng làm” là hai câu hỏi khác nhau.** Một uplift nhỏ nhưng chắc chắn dương có thể vẫn chưa bù nổi chi phí.

## 14. Giá trị ước lượng và khoảng giá trị dưới các giả định

Tại \(N=100000\) eligible users:

| Thành phần | Điểm ước lượng |
| --- | ---: |
| Incremental conversions | **100.000×0,008 = 800** |
| Contribution từ incremental conversions | **800×120.000 = 96.000.000 VNĐ** |
| Incremental operating cost | **100.000×500 = 50.000.000 VNĐ** |
| **Net contribution trước các chi phí/rủi ro còn thiếu** | **+46.000.000 VNĐ** |
| Break-even conversion uplift | **+0,4167 pp** |

Điểm ước lượng uplift **+0,8 pp** vượt điểm hòa vốn **+0,4167 pp**. **Nhưng đó không chứng minh rollout có lợi nhuận chắc chắn.** Nếu chỉ truyền CI của \(\Delta\) qua **một hàm tuyến tính** và tạm xem margin/cost/N là hằng số:

\[
CI_{\mathrm{illustrative\ net}}
=100000\left(
120000\,[\Delta_{\mathrm{lo}},\Delta_{\mathrm{hi}}]-500
\right).
\]

Kết quả xấp xỉ:

\[
\boxed{
Net\ \mathrm{range}\approx
[-55{,}53;\ +147{,}53]\ \text{triệu VNĐ}.
}
\]

Khoảng này là **phép biến đổi của khoảng tin cậy effect theo các giả định cố định**, **không** phải forecast interval đầy đủ cho lợi nhuận rollout tương lai. Nó không bao gồm biến động future mix, conversion baseline, supply saturation, giá trị mỗi booking, refund, onboarding hoặc implementation risk.

**Điểm mấu chốt:** điểm ước lượng **+46 triệu VNĐ** nhưng kết quả vẫn tương thích với **giá trị âm**. Mức chắc chắn hiện tại **chưa loại trừ việc không đạt hòa vốn**.

## 15. So với ngưỡng đáng làm, không chỉ so với số 0

Trên trục chênh conversion, có ba mốc:

| Mốc | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| Không thay đổi | **0 pp** | Chưa có thêm conversion |
| Hòa vốn kinh tế | **+0,4167 pp** | Đủ bù 500 VNĐ cost mỗi eligible user theo toy |
| Point estimate | **+0,8 pp** | Hiệu ứng quan sát của experiment |
| 95% CI lower | **−0,0461 pp** | Vẫn có khả năng hiệu quả thấp hơn hòa vốn |
| 95% CI upper | **+1,6461 pp** | Cũng có thể lớn hơn point estimate đáng kể |

Nếu tổ chức chọn một tiêu chí bảo thủ như **“lower confidence bound của \(\Delta\) phải vượt ngưỡng hòa vốn trước khi triển khai không thể đảo ngược”**, dữ liệu ví dụ **chưa qua gate đó**.

Nhưng điều đó **không đồng nghĩa mọi hành động phải dừng**. Nếu tính năng đảo ngược dễ dàng, tác hại tối đa ở một pilot nhỏ được kiểm soát, và có phương án học thêm thông tin, **staged rollout có holdout và guardrails** là một lựa chọn có thể cân nhắc.

## 16. Vì sao p-value không thể thay quyết định

P-value của một kiểm định được định nghĩa theo xác suất của dữ liệu hoặc dữ liệu cực đoan hơn **trong điều kiện null model**, không phải xác suất giả thuyết null đúng hay xác suất rollout lỗ.

Trong bài:

- Chênh có **dấu dương**, nhưng CI 95% còn chứa 0.
- Ngưỡng hòa vốn **khác 0**, nên kiểm định null \(\Delta=0\) **không trực tiếp trả lời** \(\Delta>\Delta_{\mathrm{BE}}\).
- Có thể có kết quả “statistically significant” nhưng net contribution âm nếu chi phí lớn.
- Có thể không “statistically significant” mà một **pilot reversible** vẫn đáng thử vì chi phí học hỏi nhỏ.
- Hạ mức alpha sau khi nhìn kết quả hoặc “đọc thêm dữ liệu đến khi p<0,05” mà không dùng thiết kế sequential thích hợp sẽ làm sai kiểm soát sai lầm.

Vì vậy trong decision memo phải có **effect estimate, uncertainty, business hurdle, guardrails và action economics**, không chỉ một nhãn PASS/FAIL của p-value.

## 17. Ma trận đề xuất: độ tin cậy × hậu quả × khả năng đảo ngược

Không tồn tại một ma trận đúng cho mọi tổ chức. Bảng sau là **khung định hướng**, không phải policy tự động:

| Bằng chứng và rủi ro | Hành động phù hợp để xem xét | Điều kiện |
| --- | --- | --- |
| **Measurement invalid**, bất kỳ uplift nào | **Giữ nguyên / sửa tracking / đo lại** | Không lấy metric lỗi làm cơ sở rollout |
| **Quan sát tương quan**, rủi ro thấp, dễ đảo ngược | **Thử nhỏ có đối chứng** | Tạo bằng chứng nhân quả thay vì rollout vì correlation |
| **RCT hợp lệ nhưng CI rộng**, tác động có thể lợi/hại, dễ đảo ngược | **Pilot có giới hạn / tiếp tục test** | Pre-defined stopping, guardrails, holdout |
| **RCT hợp lệ, lower bound trên hurdle**, guardrails tốt | **Cân nhắc mở rộng** | Xác nhận population transfer và ops readiness |
| **Bằng chứng mạnh nhưng guardrail nghiêm trọng xấu** | **Dừng/rollback hoặc điều tra** | Bảo vệ khách, an toàn, compliance trước uplift |
| **Khó đảo ngược, tổn thất cao**, CI còn chứa hại lớn | **Chưa cam kết rollout toàn diện** | Thu thêm bằng chứng/giảm downside trước |
| **Không có hiệu quả đáng kể và đủ precision** | **Không triển khai** hoặc tối ưu phương án khác | CI đủ hẹp quanh vùng dưới hurdle |
| **Sự cố an toàn có dấu hiệu đáng tin**, độ bất định còn lớn | **Hành động giảm thiểu/containment trước** | Rủi ro bất đối xứng, không chờ “sig” máy móc |

Hãy phân biệt **confidence của effect estimate** với **mức rủi ro chấp nhận được**. Hai tổ chức có cùng dữ liệu và cùng CI có thể chọn pilot hoặc hold khác nhau vì chi phí rollback, risk tolerance, thời hạn và regulatory obligations khác nhau.

## 18. Lựa chọn hành động cụ thể cho bộ ví dụ

Trong bối cảnh giả định **người dùng được gán ngẫu nhiên hợp lệ, guardrails chưa thấy vấn đề, tính năng dễ rollback**, các phương án:

| Hành động | Giá trị học hỏi | Rủi ro chính | Bình luận |
| --- | --- | --- | --- |
| **Giữ A hoàn toàn** | Không tăng thêm bằng chứng | Bỏ lỡ cơ hội nếu B tốt | Có thể hợp lý nếu chi phí thử cao |
| **Chạy thêm RCT có holdout** | Thêm precision và dữ liệu guardrail | Chi phí vận hành test, time cost | Phù hợp nếu quyết định quan trọng và CI rộng |
| **Mở B cho 5% traffic kèm holdout** | Đánh giá vận hành và thêm data | Một nhóm nhỏ chịu downside | Chỉ khi có ramp/rollback guardrails |
| **Triển khai B 100% ngay** | Không còn đối chứng liên tục nếu không giữ holdout | Hậu quả lan rộng, khó đo hậu kỳ | Chưa được chứng minh hòa vốn theo gate bảo thủ |
| **Thiết kế lại B** | Có thể giảm chi phí hoặc tăng UX | Chưa biết effect mới | Khi chi phí 500/user làm hurdle quá cao |

**Ví dụ khuyến nghị có điều kiện:** “Không triển khai B 100% chỉ dựa vào điểm +0,8 pp; nếu tracking và guardrails đạt, cân nhắc thử nghiệm/ramp có kiểm soát trên một phần traffic, giữ holdout, chốt deadline và điều kiện rollback; yêu cầu thêm bằng chứng cho hiệu quả kinh tế trước cam kết lớn.”

Không có con số 5% nào tự động an toàn; mức pilot phải suy từ **population size, ảnh hưởng tối đa, tốc độ phát hiện hại và compliance**.

## 19. Minh họa quy mô pilot và rủi ro lan rộng

Nếu trong **100.000 eligible users tương lai**, mở B cho **5.000 người** thay vì 100.000 và giả định giữ cùng \(\Delta=+0{,}8\) pp:

\[
Expected\ incremental\ bookings=5000(0{,}008)
=\boxed{40}.
\]

\[
Expected\ contribution=40(120000)
=4{,}8\ \text{triệu VNĐ}.
\]

\[
Treatment\ cost=5000(500)
=2{,}5\ \text{triệu VNĐ}.
\]

\[
\boxed{Point\ net=+2{,}3\ \text{triệu VNĐ}.}
\]

Đây chỉ là **point projection theo effect của test trước**. Pilot mới có thể gặp khác biệt population/mix, và nếu chỉ 5.000 treated users mà không có đối chứng, **không tự ước lượng thêm tác động nhân quả**.

**Giới hạn exposure** làm giảm quy mô tác động tối đa, nhưng không bảo vệ tuyệt đối trước rủi ro bảo mật, lỗi thanh toán hay event cấp độ hệ thống. Phải có **kill switch/roll back plan** trước khi cấp traffic.

## 20. Thiết kế cổng quyết định và điều kiện dừng trước khi ramp

Một kế hoạch ramp nên có ít nhất:

1. **Readiness gate:** event completeness, unique IDs, assignment balance, source-of-truth, outcome maturity.
2. **Causal gate:** có đối chứng hợp lệ, metric primary pre-specified, kiểm soát multiple looks hoặc sequential design thích hợp.
3. **Economic gate:** ngưỡng \(\Delta_{\mathrm{BE}}\) và sensitivity nếu contribution/cost khác giả định.
4. **Safety/guardrail gate:** payment failures, refunds, complaints, latency, fraud/risk, compliance.
5. **Ramp schedule:** ví dụ 5% → 20% → 50% → 100%, chỉ là ví dụ; từng bước có review và quyền rollback.
6. **Stop-for-harm rule:** ngưỡng/incident severity được quy định trước theo safety, không đợi CI 95% của primary metric nếu có hại nghiêm trọng.
7. **Stop-for-futility rule:** nếu bằng chứng đáng tin cho thấy không thể đạt hurdle trong thời hạn/cost còn lại, cân nhắc dừng theo phương pháp pre-specified.
8. **Owner và decision log:** ai xác nhận từng gate; khi nào; dữ liệu as-of nào; nếu thiếu nguồn thì ai giữ quyết định.

Trong mọi ramp, **không thay đổi tùy tiện luật ra quyết định sau khi xem dashboard**. Nếu cần điều chỉnh vì rủi ro mới phát sinh, ghi rõ deviation, lý do, hậu quả lên inference và owner phê duyệt.

## 21. Guardrails: một primary metric tốt không “bù” cho mọi hại

Các guardrail phải dựa trên **nguy cơ có thể xảy ra thực tế**, không chọn cho đủ số hàng trong dashboard:

| Guardrail | Tử số / mẫu số hoặc đơn vị | Rủi ro nếu xấu |
| --- | --- | --- |
| **Payment failure rate** | Failed payment attempts / eligible payment attempts | Khách trả tiền không được, mất đơn |
| **Refund/cancellation** | Refunded/cancelled confirmed bookings / confirmed bookings đủ cửa sổ | Chất lượng booking giảm |
| **Latency** | P95 thời gian xác nhận (ms) theo user/request đúng contract | Trải nghiệm xấu ở tail |
| **Support contact rate** | New support contacts / eligible users | Tăng vận hành và phàn nàn |
| **Fraud/abuse flags** | Cases confirmed / transactions đã kiểm tra, có backlog maturity | Hệ thống dễ bị lạm dụng |
| **Data completeness** | Expected valid events arrived / expected source coverage | Không thể tin primary metric |
| **Accessibility/compliance** | Validated issues và độ nghiêm trọng | Tổn hại không được phép đánh đổi bằng conversion |

**Nhìn “không khác biệt có ý nghĩa thống kê” trên guardrail không đồng nghĩa an toàn.** Có thể guardrail quá ít sự kiện để phát hiện hại, hoặc cần quan sát dài hơn. Với sự cố nghiêm trọng, một tín hiệu có bằng chứng thực tế đủ mạnh có thể đòi hỏi **containment/rollback trước** khi thử nghiệm đạt sample size mục tiêu.

Khuyến nghị ghi rõ **threshold, detection latency, source owner, escalation path và thời điểm đo đầy đủ**. Khi người dùng chuyển đổi nhiều hơn nhưng **refunds tăng**, phần contribution margin 120.000 VNĐ giả định có thể không còn đúng.

## 22. Tính hợp lệ nhân quả của thử nghiệm: những gì randomization giải quyết và không giải quyết

Randomized assignment có thể giúp so sánh phản thực nếu:

- **Gán là ngẫu nhiên thật** theo unit đã chốt; người dùng không tự chọn vào nhóm.
- **Intention-to-treat (ITT)** tính toàn bộ người dùng được gán, không chỉ người đã xem đầy đủ/mở tính năng.
- **Outcome và exposure được ghi nhất quán**, không có leakage hay dropouts chọn lọc.
- **Không có interference đáng kể** giữa treatment và control; nếu nguồn cung xe dùng chung bị biến thể B hút hết, hai arms có thể ảnh hưởng lẫn nhau.
- **Không đổi phương pháp đo** ở B khiến chỉ số trông tăng mà booking thực không tăng.
- **Randomization và kiểm tra giả thuyết** phù hợp với repeated users hoặc clustered treatment assignment.

Randomization **không tự đảm bảo**:

1. Người dùng tương lai có cùng device/market/supply mix như người dùng thử.
2. Treatment effect còn như cũ khi mở 100% và thay đổi network effects.
3. Thời gian test đủ để phản ánh refund/cancellation hoặc retention muộn.
4. Mỗi confirmed booking tăng có contribution margin không đổi.
5. Guardrails hoàn toàn an toàn khi số lượng sự kiện hiếm còn ít.

Vì thế cần kiểm tra **internal validity** và **external validity** riêng trong decision memo.

## 23. ITT, per-protocol và điều kiện tiếp xúc tính năng

Giả sử một số người dùng đã được phân bổ B nhưng vì crash hoặc phiên bản app cũ không nhìn thấy giao diện mới:

- **ITT effect** so sánh các người được **gán B** với người được gán A, theo chính sách phân bổ; thường là estimand phù hợp khi quyết định triển khai feature flag.
- **Per-protocol/as-treated** chỉ so người đã dùng B với những người không dùng có thể bị **selection bias** vì mức sử dụng liên quan khả năng conversion.
- Nếu thật sự muốn effect trong nhóm tuân thủ/compliers, cần phương pháp và giả định riêng; không đổi sample sau hoc rồi gọi kết quả là A/B ngẫu nhiên.

Trong bảng toy, **10.000/10.000 là assigned eligible users**, không chỉ người đã thao tác. Nếu trong production có exposure mismatch, phải báo ITT và vấn đề compliance, không tự loại người “không thấy UI” ra khỏi mẫu số để đẹp uplift.

## 24. Khi nào cần chia phân khúc và khi nào phải kiềm chế?

Một average effect +0,8 pp có thể che dị biệt giữa web/mobile, khách mới/quay lại, vùng đô thị/ngoại ô. Tuy nhiên:

- Chia quá nhiều lát tạo **multiple comparisons** và dễ chọn thắng tình cờ.
- Một đoạn subgroup có uplift +4 pp với n=50 có thể rất bất định.
- **So hai p-values theo subgroup** (“có ý nghĩa ở web, không có ở app”) không phải phép kiểm định interaction đúng.
- Một subgroup được chọn sau khi nhìn dữ liệu cần **validation/replication**, không nên dùng làm launch decision chính không điều chỉnh.
- Cần đảm bảo label subgroup **as-of pre-treatment**; không segment bằng biến hậu điều trị như “đã mở trang thanh toán”.

Cách làm có căn cứ: pre-register các subgroup quan trọng, báo **effect, CI, interaction estimates, sample sizes, coverage**, điều chỉnh multiplicity hoặc hierarchical shrinkage phù hợp, và kiểm tra external population trước targeted rollout.

## 25. Nhìn nhiều lần và “chạy đến khi có ý nghĩa”

Với frequentist fixed-horizon test, nếu liên tục xem p-value mỗi giờ rồi quyết định dừng khi p<0,05 mà không điều chỉnh quy trình, **type-I error có thể lớn hơn dự kiến**.

Cần lựa chọn thiết kế ngay từ đầu:

- **Fixed horizon:** chốt n/time và ngày xem kết quả chính; đừng dừng tùy ý vì con số đẹp.
- **Group sequential:** pre-specify interim looks và alpha spending/stopping boundaries.
- **Always-valid inference/e-values:** dùng phương pháp được thiết kế cho quan sát liên tục khi phù hợp.
- **Bayesian monitoring:** định nghĩa prior, likelihood, decision loss/utility và stopping policy minh bạch, không mặc định Bayesian là miễn sai lầm.

**Safety stop** có thể áp dụng ngoài lịch nhìn primary effect, nhưng phải ghi incident và hậu quả lên inference. Kết quả khi dừng sớm vì hại có thể lệch do selection; ra quyết định an toàn và báo effect ước lượng chính xác là hai nhiệm vụ khác nhau.

## 26. Kịch bản xác suất: một bài toán quyết định riêng, không suy từ CI

Để minh họa **decision under uncertainty**, giả sử một nhóm ra quyết định có **ba kịch bản rời nhau, bao trùm toàn bộ trạng thái mà nhóm đã đặt ra** cho hiệu ứng thật khi triển khai tới **100.000 eligible users**:

| Kịch bản | Trọng số xác suất **giả định** | Uplift B−A | Net contribution so với giữ A |
| --- | ---: | ---: | ---: |
| **Hại** | **30%** | **−0,2 pp** | **−74 triệu VNĐ** |
| **Lợi vừa** | **50%** | **+0,8 pp** | **+46 triệu VNĐ** |
| **Lợi lớn** | **20%** | **+1,8 pp** | **+166 triệu VNĐ** |
| **Tổng xác suất** | **100%** | — | — |

Từng net value tính bằng:

\[
Net(\Delta)=100000(120000\Delta-500).
\]

Ví dụ tình huống hại \(\Delta=-0{,}002\):

\[
100000\big(120000(-0{,}002)-500\big)
=100000(-240-500)
=\boxed{-74\ \text{triệu VNĐ}}.
\]

Kịch bản lợi vừa:

\[
100000(960-500)=\boxed{+46\ \text{triệu VNĐ}}.
\]

Kịch bản lợi lớn:

\[
100000(2160-500)=\boxed{+166\ \text{triệu VNĐ}}.
\]

**Các trọng số 30%/50%/20% là giả định chủ quan cho bài toán quyết định, không được suy ra từ frequentist CI [−0,046; +1,646] pp của thử nghiệm.** Kịch bản −0,2 pp và +1,8 pp thậm chí nằm ngoài khoảng CI 95% nói trên; điều đó không làm chúng thành “xác suất thực 0%” hoặc xác suất 30%/20%. Muốn biến dữ liệu thành posterior probabilities, cần một mô hình suy luận xác suất riêng và kiểm định assumptions.

## 27. Tính expected value và khả năng mất tiền theo kịch bản

Giả sử **giữ A** được quy ước giá trị gia tăng bằng 0 so với baseline, còn triển khai B cho toàn bộ 100.000 người tạo net theo ba trạng thái.

Expected net value của rollout:

\[
\begin{aligned}
EV(\mathrm{launch})
&=0{,}30(-74)+0{,}50(46)+0{,}20(166)\\
&=-22{,}2+23+33{,}2\\
&=\boxed{+34\ \text{triệu VNĐ}}.
\end{aligned}
\]

Theo **chỉ tiêu expected monetary value và đúng ba xác suất giả định**, launch có \(EV=+34\) triệu so với giữ A \(EV=0\).

Nhưng **xác suất một kết quả âm theo bảng kịch bản** là **30%**, và khoản lỗ tương ứng **−74 triệu VNĐ**. Một tổ chức có giới hạn downside, rủi ro pháp lý hoặc khách hàng nhạy cảm có thể không chọn launch ngay dù EV dương.

**Không chuyển “EV dương” thành “chắc chắn nên làm”.** Expected value chỉ là một phần của decision utility, và còn tùy tính đúng của probabilities, scenario space, chi phí cơ hội, risk aversion và khả năng rollback.

## 28. Giá trị của thông tin: EVPI chỉ là một **giới hạn trên**

Giả sử có phép màu cho biết **chính xác kịch bản nào sẽ xảy ra trước khi chọn launch hay giữ A**, không tốn chi phí. Khi đó:

- Trạng thái hại \(-74\): giữ A → **0**.
- Trạng thái lợi vừa \(+46\): launch → **+46**.
- Trạng thái lợi lớn \(+166\): launch → **+166**.

Expected value **với perfect information**:

\[
EV_{\mathrm{PI}}
=0{,}30(0)+0{,}50(46)+0{,}20(166)
=\boxed{56{,}2\ \text{triệu VNĐ}}.
\]

Không có thông tin bổ sung, hành động tốt nhất theo EV giả định là launch với **34 triệu**. Do đó:

\[
\boxed{
EVPI=56{,}2-\max(34,0)
=22{,}2\ \text{triệu VNĐ}.
}
\]

EVPI là **giá trị tối đa kỳ vọng của thông tin hoàn hảo trong mô hình kịch bản**, không phải “nên chi 22,2 triệu cho một A/B test”. Một test thật có **thông tin không hoàn hảo**, chi phí, thời gian, mất cơ hội và rủi ro khi tiếp tục exposure. Giá trị thông tin mẫu (**EVSI**) phải tính bằng phân phối dự đoán dữ liệu thu thêm, quy tắc cập nhật niềm tin và phương án sau khi xem kết quả; thông thường \(EVSI\le EVPI\) trong cùng mô hình khi bỏ qua chi phí thử.

Nếu chi phí nghiên cứu nhiều hơn lợi ích thông tin thực có thể đạt, không nên tiếp tục thu thập dữ liệu chỉ để “tăng độ chắc chắn”. Phải cân nhắc **decision deadline** và hành động có thể đảo ngược.

## 29. Sensitivity của ngưỡng hòa vốn khi assumptions thay đổi

Giữ uplift point estimate \(\Delta=+0{,}008\) và quy mô 100.000 eligible users; thay đổi **giả định** margin/cost:

| Contribution / thêm booking | Chi phí / treated user | Hurdle \(\Delta_{\mathrm{BE}}\) | Point net / 100.000 users |
| --- | ---: | ---: | ---: |
| **80.000 VNĐ** | **500 VNĐ** | **+0,625 pp** | **+14 triệu VNĐ** |
| **120.000 VNĐ** | **500 VNĐ** | **+0,4167 pp** | **+46 triệu VNĐ** |
| **160.000 VNĐ** | **500 VNĐ** | **+0,3125 pp** | **+78 triệu VNĐ** |
| **120.000 VNĐ** | **1.000 VNĐ** | **+0,8333 pp** | **−4 triệu VNĐ** |
| **120.000 VNĐ** | **250 VNĐ** | **+0,2083 pp** | **+71 triệu VNĐ** |

Với chi phí 1.000 VNĐ/treated user, effect point **+0,8 pp** không đạt hòa vốn **+0,8333 pp**; ngay cả **point net cũng âm**. Vì vậy “B tăng conversion” chưa đủ quyết định: cần nhạy với **unit economics**.

Nếu contribution margin có phân bố lệch theo booking value hoặc nhóm người dùng, cách cộng net có thể cần mô hình **incremental contribution margin trực tiếp**, không nhất thiết equal to \(\text{uplift count}\times\text{historical average margin}\). Thay đổi conversion mix có thể làm margin/booking thay đổi.

## 30. Reversibility, blast radius và thời hạn quyết định

Hai hành động có cùng EV có thể có risk profiles rất khác:

| Đặc điểm | Quyết định dễ đảo ngược | Quyết định khó đảo ngược |
| --- | --- | --- |
| Ví dụ | Feature flag UI có kill switch | Di chuyển hệ thống thanh toán không dễ rollback |
| Tổn thất khi sai | Có thể giới hạn theo % traffic | Có thể lan tới toàn bộ khách hoặc dữ liệu |
| Giá trị học thêm | Thử nhỏ có thể đo nhanh | Sai sót thử nghiệm có thể rất đắt |
| Cách tiếp cận | Pilot/ramp có holdout và safety gates | Evidence cao hơn, đánh giá độc lập, contingency |
| Ngưỡng quyết định | Tùy cost/risk; không nhất thiết cần CI hẹp như một cam kết lớn | Cần chặn rủi ro cực đoan, xem lower bounds và safeguards |

**Sự đảo ngược kỹ thuật không phải lúc nào cũng đảo ngược tác hại**: hoàn tiền có thể khó, khách mất niềm tin, rò rỉ dữ liệu không thể thu hồi. Chính sách “thử nhỏ trước” chỉ thích hợp sau khi xác nhận **không vi phạm an toàn, tuân thủ và đạo đức** ngay ở pilot.

Time pressure quan trọng: nếu trì hoãn một tuần mất cơ hội quá lớn, có thể chấp nhận triển khai thận trọng với guardrails; nếu cam kết hợp đồng dài hạn, thời gian thu thập thêm bằng chứng có thể đáng giá hơn. Cần đặt **decision date** và **review date** rõ thay vì yêu cầu bằng chứng vô hạn.

## 31. Data QA trước quyết định: không lấy một con số từ dashboard làm tiên đề

Trước khi tính effect, phải kiểm tra **đơn vị và completeness**:

| Kiểm tra | Ví dụ trong quyết định A/B | Hành động nếu FAIL |
| --- | --- | --- |
| **Assignment integrity** | Mỗi canonical user một arm nhất quán | Điều tra SRM/crossover, không tuyên bố causal |
| **Intention-to-treat** | Mẫu số là assigned eligible users | Không tùy ý loại user không click |
| **Exposure eligibility** | Người dùng đủ điều kiện theo quy tắc trước treatment | Sửa leakage/eligibility logic |
| **Outcome window** | Confirmed trong cửa sổ đủ trưởng thành | UNKNOWN/provisional, không gán zero |
| **Event dedup** | Confirmed booking_id và user counted một lần phù hợp estimand | Dedup hoặc đối soát source-of-truth |
| **Cross-source consistency** | App telemetry so với backend authoritative booking | Không dùng proxy bị lệch giữa arms |
| **SRM** | Assigned 1:1 gần kỳ vọng theo randomization | Kiểm tra randomization, exclusions, platform |
| **Missingness by arm** | Tracking/outcome missing không tập trung B | Không tính người missing như failed |
| **Guardrail maturity** | Refunds cần đủ follow-up | Không gọi “no harm” khi dữ liệu chưa trưởng thành |
| **Cost accounting** | 500 VNĐ/user thật sự incremental và đúng đối tượng | Sửa economics và hurdle |

**Đối soát là hai tầng:** (1) số học \(10000=1000+9000\), \(10000=1080+8920\); (2) kiểm chứng định nghĩa/nguồn có phù hợp nghiệp vụ hay không. Số học khớp **không chứng minh** event logging hay randomization đã đúng.

## 32. SQL: đối soát bảng hai nhóm trước khi tính chênh tỷ lệ

SQL dưới đây **tự chứa** bộ số liệu tổng hợp của toy; dùng PostgreSQL-style **VALUES** để người học có thể kiểm tra các cột và phép tính. Nó **không** xác thực một hệ thống experiment logging thật.

~~~sql
WITH aggregated(arm, assigned_users, converted_users) AS (
    VALUES
      ('A', 10000, 1000),
      ('B', 10000, 1080)
),
validated AS (
    SELECT
        arm,
        assigned_users,
        converted_users,
        assigned_users-converted_users AS nonconverted_users,
        converted_users::numeric
          / NULLIF(assigned_users,0) AS conversion_rate,
        (assigned_users > 0
          AND converted_users >= 0
          AND converted_users <= assigned_users) AS counts_valid
    FROM aggregated
),
two_arms AS (
    SELECT
        MAX(conversion_rate) FILTER (WHERE arm='A') AS p_a,
        MAX(conversion_rate) FILTER (WHERE arm='B') AS p_b,
        SUM(assigned_users) AS assigned_total,
        MIN(assigned_users) AS min_arm_n,
        MAX(assigned_users) AS max_arm_n,
        COUNT(*) AS arm_count,
        BOOL_AND(counts_valid) AS all_counts_valid
    FROM validated
)
SELECT
    p_a,
    p_b,
    p_b-p_a AS delta_proportion,
    100*(p_b-p_a) AS delta_percentage_points,
    assigned_total,
    (arm_count=2 AND all_counts_valid
      AND min_arm_n=max_arm_n
      AND p_a=0.10
      AND p_b=0.108) AS toy_arithmetic_pass
FROM two_arms;
~~~

Kết quả dự kiến: \(p_A=0{,}10\), \(p_B=0{,}108\), \(\Delta=0{,}008=+0{,}8\) pp, **20.000 assigned users** và toy_arithmetic_pass=TRUE.

**Quan trọng:** equality 10.000/10.000 trong toy chỉ cho biết mẫu cân bằng; production phải tính **SRM test theo tỷ lệ gán kỳ vọng**, kiểm tra dedup, exclusions, client/backend event coverage, unknown statuses và assignment logs. SRM chiếm ít/đủ là một dấu hiệu, **không phải bằng chứng chắc chắn randomization không lỗi**.

## 33. SQL: user-level outcome với cửa sổ và nguồn chuẩn

Một pipeline production nên xây mẫu số trước từ assignment và **LEFT JOIN** tới outcome, không lấy người đã converted làm gốc. Ví dụ dưới là **khung PostgreSQL-style** dựa trên bảng giả định có sẵn; tên trường phải được đối chiếu với source contract thật.

~~~sql
WITH assignment_per_user AS (
    SELECT
        canonical_user_id,
        MIN(assigned_at) AS first_assigned_at,
        MIN(arm) AS arm,
        COUNT(DISTINCT arm) AS distinct_arm_count
    FROM experiment_assignments
    WHERE experiment_id = 'confirmation_ui_test'
      AND eligible_before_assignment IS TRUE
    GROUP BY canonical_user_id
),
cohort AS (
    SELECT
        a.canonical_user_id,
        a.arm,
        a.first_assigned_at
    FROM assignment_per_user a
    WHERE a.distinct_arm_count = 1
      AND a.first_assigned_at
          <= TIMESTAMPTZ '2026-12-15 00:00:00+07'
             - INTERVAL '7 days'
),
confirmed_user AS (
    SELECT DISTINCT
        c.canonical_user_id
    FROM cohort c
    JOIN booking_confirmed_source b
      ON b.canonical_user_id = c.canonical_user_id
     AND b.confirmed_at >= c.first_assigned_at
     AND b.confirmed_at
         < c.first_assigned_at + INTERVAL '7 days'
     AND b.booking_status = 'CONFIRMED'
     AND b.is_authoritative IS TRUE
)
SELECT
    c.arm,
    COUNT(*) AS assigned_eligible_users,
    COUNT(cu.canonical_user_id) AS converted_users,
    COUNT(cu.canonical_user_id)::numeric
      / NULLIF(COUNT(*),0) AS conversion_rate
FROM cohort c
LEFT JOIN confirmed_user cu
  ON c.canonical_user_id = cu.canonical_user_id
GROUP BY c.arm
ORDER BY c.arm;
~~~

**Lưu ý về source:** cờ is_authoritative và trạng thái CONFIRMED chỉ là ví dụ; nơi lưu dữ liệu thật phải chứng minh **watermark**, finality, cancellations và timestamp semantics. Query chưa đếm **người bị loại vì đổi arm** hay đối soát **SRM/missingness/cluster** — phải báo riêng các khoản loại trừ đó trước khi dùng kết quả làm bằng chứng. Nếu source incomplete, những người chưa thấy confirmed event không được tự coi là non-converted.

Khung này cũng chỉ tính **binary “ít nhất một confirmed booking trong D7”**, không phải tổng số bookings, GMV hay contribution margin; khi dùng margin, phải đối soát giá trị **incremental contribution** riêng.

## 34. Python: tính effect, khoảng tin cậy và business hurdle

Mã Python sau **tự chứa**, dùng standard library và các tham số toy. Đây là mã tham khảo cho người học, **không được chạy trong bước biên soạn nội dung**.

~~~python
from math import sqrt, isclose

# Giả định: two independent user-level Bernoulli arms.
n_a, x_a = 10_000, 1_000
n_b, x_b = 10_000, 1_080
assert 0 <= x_a <= n_a and 0 <= x_b <= n_b

p_a = x_a / n_a
p_b = x_b / n_b
delta = p_b - p_a  # B minus A, proportion units
se = sqrt(
    p_a*(1-p_a)/n_a + p_b*(1-p_b)/n_b
)
lo = delta - 1.96*se
hi = delta + 1.96*se

# Economics: fixed assumptions for this illustration.
margin_per_incremental_booking = 120_000
treatment_cost_per_eligible = 500
future_eligible = 100_000
hurdle = (
    treatment_cost_per_eligible
    / margin_per_incremental_booking
)

def net_value(d):
    return future_eligible * (
        margin_per_incremental_booking*d
        - treatment_cost_per_eligible
    )

assert isclose(p_a, .10)
assert isclose(p_b, .108)
assert isclose(delta, .008)
assert isclose(se, .004316665379665188)
assert isclose(lo, -.00046066414414377456)
assert isclose(hi, .01646066414414376)
assert isclose(hurdle, .004166666666666667)
assert isclose(net_value(delta), 46_000_000)

print("A/B conversion:", p_a, p_b)
print("Delta B-A, pp:", 100*delta)
print("95% Wald CI, pp:", (100*lo,100*hi))
print("Break-even uplift, pp:", 100*hurdle)
print("Projected net, VND:", net_value(delta))
print("CI-transformed net range, VND:",
      (net_value(lo),net_value(hi)))
~~~

**Đừng dùng assert toy output làm yêu cầu về độ chính xác production.** Normal SE chỉ minh họa, không bao gồm alpha spending, user clustering, estimation of margin, multiple looks, spillovers hay transferability. Kết quả CI-transformed net là range **conditional on cost/margin/N fixed**, không phải full predictive profit distribution.

## 35. Python: sensitivity và expected value theo kịch bản tách biệt

Code sau sử dụng **trọng số xác suất kịch bản được nhập thủ công**, hoàn toàn không gọi chúng là posterior suy ra từ A/B:

~~~python
from math import isclose

scenarios = [
    {"name":"harm",     "prob":.30, "uplift":-.002},
    {"name":"moderate", "prob":.50, "uplift": .008},
    {"name":"large",    "prob":.20, "uplift": .018},
]
assert isclose(sum(s["prob"] for s in scenarios),1.)

for s in scenarios:
    s["net_vnd"] = net_value(s["uplift"])

expected_launch = sum(
    s["prob"]*s["net_vnd"] for s in scenarios
)
expected_keep_a = 0
best_current = max(expected_launch,expected_keep_a)
expected_with_perfect_info = sum(
    s["prob"]*max(0,s["net_vnd"])
    for s in scenarios
)
evpi = expected_with_perfect_info-best_current
prob_negative = sum(
    s["prob"] for s in scenarios if s["net_vnd"] < 0
)

assert [s["net_vnd"] for s in scenarios] == [
    -74_000_000,46_000_000,166_000_000
]
assert isclose(expected_launch,34_000_000)
assert isclose(expected_with_perfect_info,56_200_000)
assert isclose(evpi,22_200_000)
assert isclose(prob_negative,.30)

print("Hypothetical scenarios:", scenarios)
print("Expected launch value, VND:", expected_launch)
print("Perfect-information expected value, VND:",
      expected_with_perfect_info)
print("EVPI, VND:", evpi)
print("Scenario-weighted probability of loss:", prob_negative)

for cm,cost in [
    (80_000,500), (120_000,500), (160_000,500),
    (120_000,1_000), (120_000,250)
]:
    be_pp = 100*cost/cm
    projected_net = future_eligible*(delta*cm-cost)
    print(cm, cost, be_pp, projected_net)
~~~

**Tách bạch hai phép tính:** CI dựa trên xấp xỉ lấy mẫu của RCT, còn expected launch/EVPI dựa trên **một phân phối kịch bản do người ra quyết định giả định**. Một tổ chức muốn kết hợp chúng phải xây hẳn mô hình Bayesian/decision analysis phù hợp và kiểm tra assumptions; không trộn trọng số kịch bản vào 95% CI như thể là cùng loại xác suất.

## 36. R base: đối chiếu điểm, CI, hòa vốn và net

Đây là mã R tự chứa để người học tính lại ví dụ A/B bằng **base R**, không yêu cầu package:

~~~r
nA <- 10000
xA <- 1000
nB <- 10000
xB <- 1080
pA <- xA/nA
pB <- xB/nB
delta <- pB-pA
se <- sqrt(pA*(1-pA)/nA + pB*(1-pB)/nB)
ci <- delta + c(-1,1)*1.96*se

margin <- 120000
cost <- 500
N <- 100000
be <- cost/margin
net <- function(d) N*(margin*d-cost)

stopifnot(
  abs(delta-.008)<1e-12,
  abs(se-.004316665379665188)<1e-12,
  abs(be-.004166666666666667)<1e-12,
  abs(net(delta)-46000000)<1e-6
)
cat("Rate A:",pA,"Rate B:",pB,"\n")
cat("Point uplift pp:",100*delta,"\n")
cat("95% Wald interval pp:",100*ci,"\n")
cat("Economic hurdle pp:",100*be,"\n")
cat("Net point VND:",net(delta),"\n")
cat("CI-transformed net bounds VND:",net(ci),"\n")
~~~

R/Python cùng estimand và số học sẽ cho kết quả gần giống nhau; khác biệt do rounding/CI method nếu chọn công cụ khác phải được giải thích. **Không dùng phương pháp normal-Wald như một “bảo chứng” cho mọi sản phẩm và sample size.**

## 37. Ba lỗi đo lường có thể làm đổi hoàn toàn khuyến nghị

**Trường hợp A — đổi outcome sau khi có kết quả:** dashboard báo B tăng 0,8 pp ở **booking_started**, nhưng decision contract yêu cầu **booking_confirmed**. Không được lấy effect của started rồi nhân với margin/confirmed booking. Hành động: **xây lại metric đúng, giữ quyết định chưa triển khai**.

**Trường hợp B — mất dữ liệu B:** B chỉ ghi nhận confirmed events ở một phần thiết bị. Rate B quan sát có thể thấp/đôi khi cao sai lệch. Hành động: **điều tra source coverage**, không xem missing như failed, không “correct” bằng một multiplier đoán mò.

**Trường hợp C — người dùng trả tiền bị hoàn nhiều hơn:** dù có thêm 80 confirmed conversions trong thử nghiệm, nếu 80 bookings đó bị refunded/cancelled hoặc margin thấp, giả định **120.000 VNĐ per incremental booking** không còn hợp lệ. Hành động: **đo net incremental contribution với đủ maturity**, xem lại hurdle và guardrails.

Một rule ra quyết định chỉ đúng khi **đầu vào và đơn vị kinh tế đúng**. Chất lượng dữ liệu thấp không được “bù” bởi sample size lớn.

## 38. Decision log và dữ liệu **as-of**: khả năng kiểm toán khuyến nghị

Mỗi lần họp quyết định nên ghi:

| Trường | Điều phải lưu |
| --- | --- |
| **Decision ID / version** | Một định danh nhất quán cho lựa chọn |
| **As-of date** | Dataset watermark, thời điểm dữ liệu có sẵn và maturity |
| **Owner/approver** | Người có quyền launch, rollback và risk acceptance |
| **Action alternatives** | Giữ, test thêm, pilot, full launch, rollback |
| **Primary estimand** | User-level \(\Delta=p_B-p_A\), cửa sổ D7 |
| **Effect + uncertainty** | Point 0,8 pp, CI và method |
| **Data/causal validity** | Assignment, SRM, data coverage, timing, interference |
| **Economics** | Contribution, cost, N, hurdle, sensitivity |
| **Guardrails** | Metrics, thresholds, maturity và incident states |
| **Chosen action and why** | Liên hệ trực tiếp evidence × risk × cost |
| **What would change the decision** | Ngưỡng hoặc dữ liệu bổ sung cụ thể |
| **Ramp/rollback plan** | Thời hạn, kill switch, owner, log |
| **Review date and version** | Ngày kiểm lại; các thay đổi sau test được lưu |

**Tránh hậu nghiệm hóa quyết định:** nếu tuần sau số liệu đổi vì late events, ghi **version mới** và lý do, không âm thầm chỉnh readout cũ rồi tuyên bố đã quyết định từ đầu bằng bằng chứng mới.

## 39. Khung ra quyết định minh bạch theo luồng kiểm tra

~~~mermaid
flowchart TD
    A["Chốt decision owner, action set, estimand, deadline"] --> B["Kiểm tra nguồn, denominator, assignment và maturity"]
    B --> C{"Measurement + validity đạt?"}
    C -->|"Không"| D["Dừng kết luận, sửa logging/thiết kế, đánh giá lại"]
    C -->|"Có"| E["Ước lượng effect + CI/uncertainty phù hợp"]
    E --> F["Xác định business hurdle, guardrails và cost/risk"]
    F --> G{"Có tín hiệu hại nghiêm trọng?"}
    G -->|"Có"| H["Contain/rollback/điều tra với owner"]
    G -->|"Không"| I{"Evidence đủ cho action lớn theo gate trước?"}
    I -->|"Có"| J["Cân nhắc mở rộng với holdout + monitoring"]
    I -->|"Không"| K{"Hành động reversible, pilot an toàn và hữu ích?"}
    K -->|"Có"| L["Pilot/test thêm có đối chứng, deadline và stopping"]
    K -->|"Không"| M["Giữ phương án hiện tại, nghiên cứu/giảm downside"]
    J --> N["Ghi decision log, đo thực tế, review và rollback"]
    L --> N
    M --> N
    D --> N
    H --> N
~~~

Sơ đồ **không phải thuật toán tự động thay người quyết định**. Các gate cần định nghĩa và phê duyệt phù hợp từng domain; với bảo mật, an toàn, pháp lý hay khách hàng dễ tổn thương, phải áp dụng trách nhiệm chuyên môn và quy định tương ứng.

## 40. Bài tập độc lập: có nên triển khai quy trình hỗ trợ xác nhận nhanh?

**Tình huống giả định độc lập**, không cộng số liệu với thử nghiệm A/B 10.000+10.000 ở trên.

Một nhóm vận hành muốn thử **gợi ý hỗ trợ xác nhận mới** cho người dùng đủ điều kiện. Trong thử nghiệm ngẫu nhiên 1:1, mỗi user được gán đúng một arm, outcome đã đủ cửa sổ D7, không có missing/trùng sự kiện và guardrails tạm thời không có cảnh báo nghiêm trọng. Các giả định này chỉ áp dụng cho **bài tập tính toán chính**; câu hỏi về dữ liệu thiếu ở phần dưới là **tình huống thay thế**.

| Thông số | Control C | Treatment D |
| --- | ---: | ---: |
| Assigned eligible users | **4.000** | **4.000** |
| Confirmed conversions D7 | **400** | **436** |
| Non-converted | **3.600** | **3.564** |
| Phân bổ | Randomized theo user | Randomized theo user |

Giả định economics **khác ví dụ chính**:

- Contribution margin từ mỗi **conversion gia tăng**: **80.000 VNĐ**.
- Incremental operating cost cho mỗi người dùng dùng D: **300 VNĐ**.
- Quy mô mục tiêu: **20.000 eligible users** tương tự experiment population.
- Không tính fixed setup costs hay những rủi ro chưa đo.
- Phép tính CI dùng **Wald approximation hai phía 95%**, độc lập theo user.
- Đối với quyết định cần tránh hại nghiêm trọng, **guardrail incident vẫn có quyền chặn rollout** dù economics thuận lợi.

### 40.1. Bộ câu hỏi tự giải

1. Tính conversion rate từng arm, chênh **D−C** theo **pp** và uplift **tương đối**. Hai con số có giống nhau không?
2. Tính standard error của chênh hai tỷ lệ:

\[
SE=\sqrt{\frac{\widehat p_C(1-\widehat p_C)}{4000}
+\frac{\widehat p_D(1-\widehat p_D)}{4000}}.
\]

3. Dựng Wald 95% CI với hệ số 1,96; đổi sang đơn vị **điểm phần trăm**. Khoảng có chứa 0 không?
4. Tính **break-even uplift** theo contribution 80.000 VNĐ/conversion và cost 300 VNĐ/treated user. Khoảng CI có hoàn toàn vượt hurdle không?
5. Với **20.000 eligible users**, tính **incremental conversions theo point estimate**, contribution, operating cost và point net. Ghi rõ đây là ngoại suy, không phải quan sát thật.
6. Truyền hai cận CI effect qua hàm net với margin/cost/N cố định; kết quả lower/upper xấp xỉ bao nhiêu triệu VNĐ? Đây có phải full profit prediction interval không?
7. So sánh ít nhất **ba phương án**: giữ C, tiếp tục RCT có holdout, triển khai D 100%. Nêu một hành động có điều kiện nếu D dễ rollback, không có guardrail harm và hạn quyết định còn thời gian.
8. Xây một **decision gate** đòi hỏi lower confidence bound phải cao hơn hurdle trước khi rollout quy mô lớn. Bài tập đã đạt chưa?
9. Nêu tối thiểu năm kiểm tra dữ liệu và giả định nhân quả trước khi dùng kết quả.
10. Xem **tình huống thay thế**: 200/4.000 assigned users ở D chưa xác minh được trạng thái outcome vì log chưa đủ. Có thể công bố conversion D=436/4.000 như một ước lượng đáng tin theo dữ liệu hoàn chỉnh nữa không? Xử lý ra sao?
11. Một manager nói: “CI chứa 0 nên chắc chắn D không có lợi ích.” Hãy phản biện.
12. Một manager khác nói: “Point net +8,4 triệu nên phải rollout ngay.” Hãy phản biện.
13. Nếu quyết định là **khó đảo ngược và có rủi ro compliance**, bài tập cần những loại bằng chứng và safeguards bổ sung nào?
14. Phân biệt **“không có dấu hiệu xấu trên guardrails”** với **“đã chứng minh không có hại đáng kể”**.
15. Viết một đoạn **decision memo 5–7 câu** có effect, CI, hurdle, phương án, owner, điều kiện triển khai và ngày xem lại.

### 40.2. Bài toán kịch bản xác suất riêng

Để thực hành expected value, **giả sử** một nhóm decision-makers đưa ra ba trọng số xác suất **chủ quan**, không suy từ frequentist CI:

| Trạng thái giả định | Probability | Uplift thật khi rollout D−C |
| --- | ---: | ---: |
| **Kết quả bất lợi** | **25%** | **−0,3 pp** |
| **Lợi ích vừa** | **50%** | **+0,9 pp** |
| **Lợi ích lớn** | **25%** | **+2,0 pp** |

16. Tính net value cho từng trạng thái với 20.000 users, margin/cost như phần này.
17. Tính EV của launch D, so với giữ C có incremental value bằng 0.
18. Tính expected value của **perfect information** (chọn tốt nhất trong từng trạng thái), rồi EVPI.
19. Vì sao **không được** phát biểu “dựa trên CI của trial, xác suất D làm lỗ là 25%”?
20. Nếu thu thập thêm dữ liệu sẽ tốn **4 triệu VNĐ**, có được kết luận ngay “nên làm” hay “không nên làm” chỉ từ EVPI? Vì sao?

**Hãy tự làm trước khi xem đáp án.** Các trọng số kịch bản không có nguồn xác suất khách quan và chỉ dùng để học cơ chế tính decision value; chúng không phải posterior của thử nghiệm.

## 41. Đáp án: chênh conversion và khoảng tin cậy của bài tập

### 41.1. Tỷ lệ và thay đổi

\[
\widehat p_C=400/4000=0{,}10=10\%.
\]

\[
\widehat p_D=436/4000=0{,}109=10{,}9\%.
\]

\[
\boxed{\widehat\Delta_{D-C}=0{,}109-0{,}10
=0{,}009=+0{,}9\ \mathrm{pp}.}
\]

Thay đổi tương đối:

\[
\frac{0{,}109-0{,}10}{0{,}10}
=\boxed{+9\%\ \text{tương đối}},
\]

khác **+0,9 pp** tuyệt đối.

### 41.2. Standard error và khoảng tin cậy

\[
SE
=\sqrt{\frac{0{,}1(0{,}9)}{4000}
+\frac{0{,}109(0{,}891)}{4000}}
\approx\boxed{0{,}00683957}.
\]

CI 95%:

\[
0{,}009\pm1{,}96(0{,}00683957)
\approx[-0{,}00440556;\ 0{,}02240556].
\]

Đổi sang điểm phần trăm:

\[
\boxed{
CI_{95\%}(\Delta_{D-C})
\approx[-0{,}4406;\ +2{,}2406]\ \mathrm{pp}.
}
\]

Khoảng **chứa 0**; ước lượng còn khá bất định. Đây là **Wald illustration** chứ không phải một khoảng có độ phủ đúng trong mọi thiết kế.

### 41.3. Hurdle

\[
\boxed{
\Delta_{\mathrm{BE}}
=\frac{300}{80000}
=0{,}00375
=+0{,}375\ \mathrm{pp}.
}
\]

Điểm ước lượng **+0,9 pp** vượt hurdle. **Cận dưới −0,4406 pp** thấp hơn hurdle; theo gate bảo thủ đòi toàn bộ 95% CI nằm trên **+0,375 pp**, bài tập **chưa đạt**.

**Không dùng ngưỡng 0,4167 pp của ví dụ chính**: contribution/cost khác, nên phải tính lại.

## 42. Đáp án: giá trị kinh tế và lựa chọn hành động

### 42.1. Chiếu theo point estimate

\[
N=20000,\quad\widehat\Delta=0{,}009.
\]

Incremental bookings kỳ vọng:

\[
\boxed{20000(0{,}009)=180.}
\]

Contribution:

\[
180(80000)=\boxed{14{,}4\ \text{triệu VNĐ}}.
\]

Cost:

\[
20000(300)=\boxed{6{,}0\ \text{triệu VNĐ}}.
\]

Net point projection:

\[
\boxed{14{,}4-6{,}0=+8{,}4\ \text{triệu VNĐ}}.
\]

Đây không phải số lợi nhuận đã phát sinh; còn giả định transferability, margin, cost cố định và không có rủi ro khác.

### 42.2. Truyền khoảng CI qua giá trị

\[
Net(\Delta)=20000(80000\Delta-300).
\]

Với CI effect \([-0{,}00440556;0{,}02240556]\):

\[
\boxed{
[Net_{\mathrm{lo}},Net_{\mathrm{hi}}]
\approx[-13{,}05;\ +29{,}85]\ \text{triệu VNĐ}.
}
\]

Khoảng này **cắt qua 0**. Đó là khoảng biến đổi tuyến tính theo giả định đơn giản, **không phải profit forecast interval** có tất cả bất định của margin, costs, supply, future mix hay risk.

### 42.3. Quyết định và tiêu chí

Khuyến nghị **có điều kiện**, dựa trên dữ liệu toy:

> “Chưa triển khai D 100% chỉ vì effect point +0,9 pp và net point +8,4 triệu. Nếu nguồn và randomization hợp lệ, các guardrail đã đủ maturity, tính năng dễ rollback và không vi phạm giới hạn an toàn, tiếp tục RCT có holdout hoặc pilot nhỏ theo ngưỡng rủi ro đã chốt để tăng precision. Nếu full launch đòi lower confidence bound cao hơn economic hurdle +0,375 pp, bằng chứng hiện tại chưa đạt; xem lại sau khi có dữ liệu đúng thời điểm và đủ outcome windows.”

Nếu rủi ro compliance không thể rollback, cần kiểm tra độc lập, safeguards và bằng chứng mạnh hơn **trước cả pilot** nếu pilot có nguy cơ gây hại không được phép.

### 42.4. Dữ liệu thiếu trong tình huống thay thế

Nếu **200/4.000 người D đang ở trạng thái outcome UNKNOWN** do log incomplete, không thể coi cả 200 là **non-converted** và dùng rate D theo định nghĩa outcome đã đầy đủ. Cần:

1. Phục hồi/đối soát confirmed event source-of-truth.
2. Báo completeness theo arm và cửa sổ maturity.
3. Phân biệt chưa conversion và **không biết conversion**.
4. Chỉ tính kết quả cuối sau khi đạt completeness hoặc dùng phương pháp missing-data phù hợp với giả định được kiểm tra.
5. Gắn cờ **MEASUREMENT_INVALID** nếu không đáp ứng; tạm giữ rollout decision.

**Không lấy 436 chia 3.800** để “bỏ missing cho gọn”: người complete có thể được chọn theo hành vi, nên denominator giảm tạo selection bias. Cũng không tự coi 436 là quan sát chính xác khi backend chưa xác minh.

### 42.5. Phản biện hai phát biểu quá chắc

“**CI chứa 0 nên D chắc chắn vô ích**” sai vì **absence of statistically decisive evidence ≠ evidence of no practically relevant effect**. Khoảng vẫn chứa effect tích cực lớn; cần thiết kế equivalence/noninferiority nếu muốn kết luận “không đáng làm”.

“**Point net +8,4 triệu nên phải rollout**” sai vì net còn có vùng âm theo uncertainty, assumptions cost/margin và guardrail harm chưa chắc chắn, cũng như quy mô rollout có thể làm effect thay đổi.

Với câu hỏi compliance, “chưa thấy guardrail xấu” **không đồng nghĩa chứng minh không hại**. Để tuyên bố đủ an toàn cần outcome maturity, sample size/precision đủ phát hiện hại có ý nghĩa, giám sát sự cố hiếm và tiêu chí rủi ro phù hợp.

## 43. Đáp án: expected value và EVPI của kịch bản độc lập

Các trạng thái được **giả định**, không rút ra từ CI. Hàm net:

\[
Net(\Delta)=20000(80000\Delta-300).
\]

| Trạng thái | Probability | Delta | Net nếu launch D | Net nếu giữ C |
| --- | ---: | ---: | ---: | ---: |
| **Bất lợi** | **25%** | **−0,3 pp** | **−10,8 triệu** | **0** |
| **Lợi vừa** | **50%** | **+0,9 pp** | **+8,4 triệu** | **0** |
| **Lợi lớn** | **25%** | **+2,0 pp** | **+26,0 triệu** | **0** |

Tính net kịch bản xấu \(\Delta=-0{,}003\):

\[
20000(80000(-0{,}003)-300)
=20000(-540)
=-10800000\ \mathrm{VNĐ}.
\]

Kịch bản giữa \(\Delta=0{,}009\) cho **+8,4 triệu**, cao \(\Delta=0{,}02\) cho **+26 triệu**.

Expected value nếu launch:

\[
\begin{aligned}
EV(\mathrm{launch})
&=0{,}25(-10{,}8)+0{,}50(8{,}4)+0{,}25(26)\\
&=-2{,}7+4{,}2+6{,}5\\
&=\boxed{+8{,}0\ \text{triệu VNĐ}}.
\end{aligned}
\]

EV giữ C = 0. Theo **riêng tiêu chí EV và các probabilities giả định**, launch có EV cao hơn.

Expected value với perfect information:

\[
EV_{\mathrm{PI}}
=0{,}25(0)+0{,}50(8{,}4)+0{,}25(26)
=\boxed{10{,}7\ \text{triệu VNĐ}}.
\]

\[
\boxed{EVPI=10{,}7-\max(8{,}0,0)=2{,}7\ \text{triệu VNĐ}.}
\]

Giá trị thông tin **từ một thử nghiệm thật** là **EVSI trừ chi phí và time/opportunity cost**, và thường thấp hơn EVPI trong cùng mô hình. Nếu chi phí thêm thử nghiệm là **4 triệu VNĐ**, mức EVPI **2,7 triệu** là một **giới hạn trên trước chi phí** trong mô hình giả định; khi các lựa chọn chỉ là launch/keep và mô hình đúng, một phép thu thập thông tin không hoàn hảo tốn 4 triệu **không thể tạo lợi ích ròng dương chỉ qua giá trị thông tin**. Tuy nhiên:

- Không dùng một EVPI dựa trên xác suất chủ quan chưa hiệu chuẩn làm quyết định kế toán chắc chắn.
- Thử nghiệm có thể phục vụ **nhiều quyết định/risks/guardrails hoặc populations khác** chưa đưa vào mô hình, làm model cần mở rộng.
- Nếu thử nghiệm thay đổi chính bản thân chính sách, reduces exposure harm, hoặc tạo giá trị ngoài learning, **không thể đánh giá nó chỉ bằng EVSI của mô hình hai lựa chọn này**.

**Không được phát biểu “trial chứng minh xác suất lỗ 25%”**. Xác suất 25% là giả định đầu vào, không do CI cung cấp.

## 44. Python tự đối chiếu bài tập

Mã dưới **độc lập** với bộ số liệu của thử nghiệm 10.000+10.000 và sử dụng **khác hẳn economics**:

~~~python
from math import sqrt, isclose

n_c, y_c = 4_000, 400
n_d, y_d = 4_000, 436
pc = y_c/n_c
pd = y_d/n_d
delta_cd = pd-pc
se_cd = sqrt(
    pc*(1-pc)/n_c + pd*(1-pd)/n_d
)
lo_cd = delta_cd - 1.96*se_cd
hi_cd = delta_cd + 1.96*se_cd

N_ex = 20_000
margin_ex = 80_000
cost_ex = 300
be_ex = cost_ex/margin_ex

def net_ex(delta):
    return N_ex*(margin_ex*delta-cost_ex)

assert isclose(pc,.10)
assert isclose(pd,.109)
assert isclose(delta_cd,.009)
assert isclose(se_cd,.006839572355052617)
assert isclose(lo_cd,-.0044055618159031355)
assert isclose(hi_cd,.022405561815903124)
assert isclose(be_ex,.00375)
assert isclose(N_ex*delta_cd,180)
assert isclose(net_ex(delta_cd),8_400_000)

ex_states = [
    {"p":.25, "delta":-.003},
    {"p":.50, "delta": .009},
    {"p":.25, "delta": .020},
]
state_nets = [net_ex(s["delta"]) for s in ex_states]
ev_launch = sum(
    s["p"]*net_ex(s["delta"])
    for s in ex_states
)
ev_perfect = sum(
    s["p"]*max(0,net_ex(s["delta"]))
    for s in ex_states
)
evpi = ev_perfect-max(ev_launch,0)

assert state_nets == [
    -10_800_000,8_400_000,26_000_000
]
assert isclose(ev_launch,8_000_000)
assert isclose(ev_perfect,10_700_000)
assert isclose(evpi,2_700_000)

print("Point uplift, pp:",100*delta_cd)
print("95% Wald CI, pp:",100*lo_cd,100*hi_cd)
print("Economic break-even, pp:",100*be_ex)
print("Projected net, million VND:",
      net_ex(delta_cd)/1_000_000)
print("CI-transformed net range, million VND:",
      net_ex(lo_cd)/1_000_000,
      net_ex(hi_cd)/1_000_000)
print("Hypothetical EV / EVPI, million VND:",
      ev_launch/1_000_000,evpi/1_000_000)
~~~

Kết quả kỳ vọng:

| Đại lượng | Kết quả |
| --- | ---: |
| Point uplift | **+0,9 pp** |
| Approx. 95% CI | **[−0,4406; +2,2406] pp** |
| Hurdle | **+0,375 pp** |
| Point net projection | **+8,4 triệu VNĐ** |
| CI-transformed net range | **[−13,05; +29,85] triệu VNĐ** |
| Subjective scenario EV | **+8,0 triệu VNĐ** |
| Subjective scenario EVPI | **2,7 triệu VNĐ** |

**Hai con số +8,4 triệu và +8,0 triệu không mâu thuẫn.** +8,4 là net tại **point estimate** \(\Delta=0{,}009\), còn +8,0 là **trung bình có trọng số theo kịch bản xác suất giả định**. Không được hòa trộn chúng thành một “dự báo chắc chắn”.

## 45. Decision memo mẫu cho bài tập độc lập

> “Thử nghiệm giả định gán ngẫu nhiên 4.000 user cho mỗi arm, với tỷ lệ confirmed D7 là **10,0% ở C** và **10,9% ở D**, chênh **+0,9 pp**. Khoảng tin cậy Wald 95% cho chênh là **[−0,4406; +2,2406] pp**, trong khi ngưỡng hòa vốn theo margin 80.000 VNĐ/conversion và cost 300 VNĐ/treated user là **+0,375 pp**, nên bằng chứng **chưa loại trừ mức hiệu quả dưới hòa vốn**. Point projection cho 20.000 người là **+8,4 triệu VNĐ**, nhưng range biến đổi từ CI còn chứa giá trị âm, chưa gồm toàn bộ rủi ro. **Đề xuất** nhóm Product/Operations/Data chỉ tiếp tục test hoặc ramp có giới hạn **nếu** assignment, source completeness, guardrails và rollback gate được xác nhận; chưa triển khai toàn bộ theo tiêu chí bảo thủ đã chốt. Nhóm phụ trách phải nêu ngày chốt outcome D7 và ngày họp quyết định tiếp theo, đồng thời dừng/rollback nếu xuất hiện payment/compliance harm nghiêm trọng. Các kết quả kịch bản EV/EVPI là **giả định riêng**, không phải xác suất suy ra từ A/B.”

## 46. Tình huống định tính: tương quan mạnh nhưng bằng chứng nhân quả yếu

Một dashboard **giả định khác** nhận thấy khách đã dùng **tính năng nhắc lịch** có tỷ lệ hoàn tất đơn cao hơn khách chưa dùng. Không có randomization, và những khách chủ động bật nhắc lịch vốn có thể **có nhu cầu thuê cao hơn**.

| Thông tin hiện có | Điều có thể kết luận | Hành động thận trọng |
| --- | --- | --- |
| Khách dùng nhắc lịch chuyển đổi nhiều hơn | **Association** trong population quan sát | Xem khả năng self-selection |
| Sau khi điều chỉnh device/region, chênh còn dương | Association conditional on **measured covariates** | Kiểm tra unmeasured confounding và overlap |
| Nguồn conversion còn thiếu ở một số phiên bản app | Measurement chưa đáng tin | Ưu tiên sửa tracking |
| Có thể triển khai feature flag tách treatment/control | Có đường tạo bằng chứng mới | Randomized pilot nếu an toàn |
| Gợi ý chứa thông tin cá nhân chưa có cơ chế consent | Rủi ro compliance chưa xử lý | Không pilot cho tới khi compliance đạt |

**Khuyến nghị phù hợp:** “Không nhân chênh observational với số user rồi gọi đó là incremental revenue. Kiểm tra cơ chế chọn vào feature, độ đầy đủ dữ liệu và an toàn; nếu hợp lệ, thiết kế thử nghiệm có đối chứng trên một nhóm nhỏ để ước lượng tác động trước khi mở rộng.”

Đây không phải cách phủ nhận dữ liệu quan sát: dữ liệu quan sát vẫn hữu ích để **tạo giả thuyết, ưu tiên nghiên cứu, phát hiện vấn đề, dự báo tải và mô tả population**. Sai lầm là **đề xuất nhân quả/triển khai không kiểm soát vượt quá những gì thiết kế hỗ trợ**.

## 47. Ngược lại: khi chưa đủ chắc nhưng phải hành động để giảm rủi ro

Giả sử hệ thống theo dõi lỗi thanh toán phát hiện một dấu hiệu **nghi rò rỉ thông tin nhạy cảm** sau khi mở tính năng mới. Số vụ còn nhỏ, CI cho effect chưa đủ hẹp, nhưng hậu quả có thể nghiêm trọng và **khó đảo ngược**.

Khi đó, câu hỏi không phải “đợi p-value dưới 0,05 rồi mới chặn?” mà là:

1. Evidence ban đầu có **đủ tin cậy để kích hoạt quy trình phản ứng sự cố** theo policy không?
2. Cần **containment** gì để giới hạn thiệt hại trong khi điều tra?
3. Có thể **rollback phần liên quan**, khóa truy cập hoặc vô hiệu hóa một luồng rủi ro mà không gây tác hại mới không?
4. Ai có quyền ra quyết định, ai chịu trách nhiệm bảo mật/tuân thủ và thông báo?
5. Khi nào đánh giá lại, dựa trên incident evidence nào?

Trong trường hợp nguy cơ cao, **mức độ chắc chắn thấp hơn có thể vẫn đủ cho hành động phòng ngừa** vì bất đối xứng giữa chi phí báo động nhầm và chi phí bỏ sót. Đây không đồng nghĩa được khẳng định **nguyên nhân đã được chứng minh**. Thông điệp đúng có thể là: “Dấu hiệu đủ để thực hiện containment và điều tra; nguyên nhân vẫn đang xác minh.”

## 48. Khung “điều gì làm đổi quyết định?” thay cho khuyến nghị mơ hồ

Một readout kém thường kết luận “Nên theo dõi thêm”. Một readout có thể thực thi cần có **điều kiện cụ thể**:

| Trạng thái hiện tại | Điều làm đổi quyết định | Hành động khi điều kiện xảy ra |
| --- | --- | --- |
| CI còn cắt qua economic hurdle | Bổ sung dữ liệu với method pre-specified, hẹp đủ để so hurdle | Xem lại gate mở rộng |
| SRM hoặc event completeness FAIL | Root cause đã sửa, backfill/QA hoàn chỉnh | Phân tích lại, không kế thừa CI lỗi |
| Guardrail có tín hiệu hại nghiêm trọng | Incident xác minh và policy phản ứng | Contain/rollback ngay |
| Treatment cost tăng | Ngưỡng hòa vốn được cập nhật | Tái tính net, có thể giữ A |
| Population chuyển từ desktop sang mobile | External validity chưa được kiểm chứng | Targeted holdout/validation |
| Conversion tăng nhưng refund tăng | Net contribution xấu hơn | Đổi metric và xem lại quyết định |
| Không còn đủ thời gian thêm dữ liệu | Decision deadline đến gần | Chọn phương án phù hợp risk/reversibility |
| Không có kinh phí cho pilot | Expected value of information thấp hoặc pilot không an toàn | Giữ A hoặc sửa thiết kế |

Một câu actionable:

> “**Nếu** source đủ dữ liệu D7, SRM và payment guardrails đạt, feature có kill switch, **thì** mở pilot có holdout theo giới hạn do owner duyệt; **nếu** source vẫn thiếu hoặc xuất hiện incident nghiêm trọng, **thì** giữ A/rollback; **đến ngày review đã chốt**, quyết định mở rộng dựa trên effect CI, economic hurdle và guardrails.”

**Không có nghĩa mọi gate phải là số p-value.** Một số gate là xác minh bảo mật, tính đúng của dữ liệu, khả năng rollback, giám sát và quyền ra quyết định.

## 49. Các sai lầm thường gặp trong quyết định dựa trên dữ liệu

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| **“Metric tăng, hãy launch”** | Không có uncertainty/economics | Effect + CI + hurdle + guardrails |
| **“CI chứa 0 nên bằng nhau”** | Failure to reject ≠ equivalence | Kiểm định equivalence/practical null nếu cần |
| **“p<0,05 nghĩa xác suất có lợi >95%”** | Sai diễn giải p-value | Chọn framework đúng để nói xác suất |
| **“CI 95% nghĩa 95% chance parameter nằm đây”** | Frequentist CI không phải posterior | Diễn giải coverage của procedure |
| **Dùng percent thay percentage points** | Phóng đại/méo hiệu quả | \(\Delta\) pp vs relative uplift tách riêng |
| **Nhân started conversions với confirmed margin** | Tử số khác trạng thái kinh doanh | Source-of-truth outcome |
| **Một event đếm nhiều người** | Denominator/variance sai | Grain canonical user |
| **Chỉ tính người đã tương tác B** | Post-treatment selection | ITT và compliance analysis tách |
| **Bỏ users missing như không chuyển đổi** | Differential missingness bias | Source maturity/completeness QA |
| **SRM FAIL vẫn tự kết luận causal** | Có thể sai randomization/exclusion | Điều tra trước |
| **Dùng CI Wald cho rare event và n nhỏ không kiểm tra** | Coverage sai | Chọn interval phù hợp |
| **Một thử nghiệm xem p mỗi ngày, dừng khi đẹp** | Alpha inflation/peeking | Sequential hoặc fixed-horizon design |
| **Chọn subgroup thắng sau khi nhìn nhiều lát** | Multiple comparisons/cherry-pick | Pre-specification/replication |
| **Significant ở A, nonsignificant ở B nên có interaction** | Khác p-values ≠ khác effects | Test interaction trực tiếp |
| **Chọn phương pháp CI cho ra kết quả thuận lợi** | Selective reporting | Pre-specify primary method |
| **Mức effect lớn xem như chắc chắn** | High variance có thể rất lớn | N, CI, data validity |
| **Mức effect nhỏ xem như vô nghĩa** | Có thể quan trọng khi N lớn/cost thấp | Economic hurdle |
| **Nghĩ A/B thắng ở desktop chắc thắng ở mobile** | Transferability khác | Population holdout |
| **Không tính refunds/cancellations** | Margin giả, guardrails muộn | Full outcome maturity |
| **Lấy GMV làm contribution margin** | Phóng đại lợi ích | Contribution after variable costs |
| **Chỉ trừ cost cho người converted** | Điều trị có cost cho mọi exposed | Cost unit contract |
| **Lấy expected net dương làm chứng minh chắc chắn lời** | Ignoring downside uncertainty | Decision loss/risk scenario |
| **Xác suất kịch bản là xác suất từ CI** | Trộn frequentist và chủ quan | Ghi nguồn probabilities/mô hình |
| **EVPI thành ngân sách chắc chắn cho test** | EVSI nhỏ hơn, có cost/time | Decision model đầy đủ |
| **Thu dữ liệu vô hạn vì chưa đạt 95%** | Lỡ thời điểm, tốn nguồn lực | Deadline và EVSI/cost |
| **Coi pilot nhỏ luôn an toàn** | Hại bảo mật không đảo ngược | Compliance và blast radius |
| **Không giữ holdout khi rollout** | Khó đánh giá tác động tiếp | Predefined holdout khi khả thi |
| **Gộp mọi guardrail thành “score tốt”** | Hại nghiêm trọng bị bù bằng lợi ích khác | Noncompensatory safety gates |
| **No observed harm = proof of safety** | Rare event thiếu power | Safety sample size/monitoring |
| **Tự động retrain/đổi KPI khi kết quả xấu** | Decision logic bị trôi | Version và change governance |
| **Không ghi as-of** | Late data làm lịch sử khuyến nghị sai | Dataset watermark/decision log |
| **Coi correlation là incrementality** | Confounding | RCT/quasi-experimental design |
| **Coi mọi quasi-experiment đều valid** | Assumptions không được kiểm chứng | Pre-trends/overlap/sensitivity |
| **Dùng một action cho mọi risk category** | Hậu quả khác nhau | Reversibility/impact matrix |
| **Giấu point estimate và chỉ báo màu thành công** | Không ai biết effect/hurdle | Báo exact values và limits |
| **Không nói ai chịu trách nhiệm** | Không có hành động/rollback thực | Owner, date, decision gate |
| **Không đo chi phí chờ thêm** | Bias về trì hoãn | Time cost và opportunity cost |
| **Ước lượng “số khách cứu được” như chắc chắn** | Effect tương lai có uncertainty | Range, assumptions và monitor |

## 50. Checklist nghiệm thu trước khi ký quyết định

### 50.1. Decision contract

- [ ] Câu hỏi được viết thành **lựa chọn hành động cụ thể**.
- [ ] Có phương án mặc định/status quo để so giá trị.
- [ ] Có decision owner, risk owner và deadline.
- [ ] Biết tác động tối đa, blast radius và khả năng rollback.
- [ ] KPI chính và ngưỡng có ý nghĩa kinh tế được định nghĩa **trước** phân tích.
- [ ] Có guardrails riêng không được đánh đổi bằng primary uplift.
- [ ] Mỗi hành động có chi phí, lợi ích và điều kiện chấm dứt rõ.

### 50.2. Bằng chứng và dữ liệu

- [ ] Tử số, mẫu số, grain, identity và outcome window nhất quán.
- [ ] Source-of-truth conversion và source completeness đã kiểm tra.
- [ ] Missing/pending được phân biệt với non-converted.
- [ ] Đủ maturity của primary và các guardrail quan trọng.
- [ ] Randomization, SRM, crossover, interference và exclusions đã kiểm tra.
- [ ] Nếu chỉ có observational data, không tự gọi association là causal uplift.
- [ ] Sampling/inference unit phù hợp user/cluster.
- [ ] Có mô tả population, channel, device, thời điểm thử nghiệm.
- [ ] Có record về các thay đổi instrumentation và policy.

### 50.3. Hiệu ứng, bất định và tính kinh tế

- [ ] Báo điểm ước lượng **đúng thứ tự treatment-control** và đơn vị pp.
- [ ] Phân biệt absolute uplift với relative percentage.
- [ ] Có CI/uncertainty phù hợp sample size và design.
- [ ] Không diễn giải frequentist CI như posterior probability.
- [ ] Có pre-specification cho primary metric, alpha/sequential looks, subgroup.
- [ ] Đã đối chiếu confidence interval với **hurdle**, không chỉ 0.
- [ ] Contribution margin là **incremental**, không dùng GMV thay.
- [ ] Cost per exposed user, fixed costs và downstream cost được kiểm tra.
- [ ] Quy mô rollout dự kiến và external validity được nêu.
- [ ] Có sensitivity nếu margin/cost/mix thay đổi.
- [ ] Một net interval đã tính không bị gọi là full profit prediction interval.
- [ ] Nếu dùng scenario probabilities, có nguồn giả định và không coi chúng là CI.
- [ ] EV, EVPI/EVSI được dùng theo đúng mô hình và tính cả chi phí nghiên cứu.

### 50.4. Hành động và quản trị

- [ ] Có phương án **hold, learn/test, pilot, ramp, launch, rollback** khi phù hợp.
- [ ] Điều kiện pilot và safety gates được phê duyệt trước.
- [ ] Có kill switch, incident escalation, owner và phương án phản ứng.
- [ ] Có kiểm tra compliance và hại khó đảo ngược trước mọi pilot.
- [ ] Có holdout để giám sát tiếp nếu điều kiện thử nghiệm cho phép.
- [ ] Có target false-alert/decision cost, tránh metric noise khiến rollback tùy tiện.
- [ ] Không đổi ngưỡng/nhóm sau khi xem kết quả mà không lưu deviation.
- [ ] Có ngày review, dữ liệu as-of và quyết định “nếu–thì” cụ thể.
- [ ] Có log lý do không chọn các phương án khác.
- [ ] Có cơ chế theo dõi outcome thực sau triển khai và biết khi nào dừng.

## 51. Mẫu decision memo một trang cho ví dụ A/B chính

| Thành phần | Nội dung minh họa phải giữ đủ điều kiện |
| --- | --- |
| **Decision question** | Có nên thay A bằng B trên diện rộng hay thu thêm bằng chứng? |
| **Chủ sở hữu quyết định** | Product phối hợp Data, Operations và Finance |
| **Primary metric và unit** | User-level confirmed conversion, treatment B−control A |
| **Dữ liệu thử nghiệm** | A 1.000/10.000; B 1.080/10.000; randomization và completeness giả định |
| **Effect point** | **+0,8 pp**, tương đối **+8%** |
| **95% CI** | Wald approx **[−0,0461; +1,6461] pp**, dưới independent-user assumptions |
| **Business margin/cost** | Contribution **120.000 VNĐ/incremental booking**, cost **500 VNĐ/treated user** |
| **Economic hurdle** | **+0,4167 pp** |
| **Rollout population** | 100.000 eligible users tương tự trial population |
| **Point net projection** | **+46 triệu VNĐ** trước chi phí/rủi ro còn thiếu |
| **Effect-CI-transformed net** | **[−55,53; +147,53] triệu VNĐ**, không phải full profit forecast |
| **Evidence strength** | RCT giả định hợp lệ, nhưng effect CI còn qua zero và hurdle |
| **Guardrails** | Payment, refund, latency, complaints, completeness phải đủ maturity |
| **Main uncertainty** | Net có thể âm, transferability và margin/cost chưa đo thực tế |
| **Candidate action** | Chưa full rollout theo conservative hurdle gate; cân nhắc holdout/pilot có giới hạn khi an toàn |
| **Why not full launch?** | Lower effect bound **chưa vượt** +0,4167 pp; downside có thể đáng kể |
| **What would change action?** | Dữ liệu causal và economics được QA, khoảng đủ hẹp để đạt gate, guardrails pass |
| **Rollback rule** | Theo harm thresholds/incident policy phê duyệt, không đợi primary sig khi có hại nặng |
| **Review** | Sau khi đủ D7 và guardrail windows, đúng lịch đã chốt và có as-of version |
| **Alternative analyses** | Cost/margin sensitivity, segment interactions, repeated cohort validation |

Một đoạn readout có thể gửi các bên liên quan:

> “Trong bộ thử nghiệm giả định A/B, control có **10,0%** confirmed conversion và treatment có **10,8%**, chênh **+0,8 pp**. Với xấp xỉ Wald hai phía theo giả định 10.000 người dùng độc lập mỗi nhóm, CI 95% là **[−0,0461; +1,6461] pp**; cận dưới không vượt ngưỡng hòa vốn **+0,4167 pp** được suy từ contribution 120.000 VNĐ/incremental booking và cost 500 VNĐ/treated user. Nếu ngoại suy trên 100.000 người tương tự, point net là **+46 triệu VNĐ**, nhưng khoảng chuyển đổi từ CI còn đi từ **−55,53 đến +147,53 triệu**, chưa gồm mọi rủi ro rollout. **Không khuyến nghị triển khai 100% ngay theo conservative gate hiện tại**; nếu nguồn/guardrail/compliance hợp lệ và feature rollback được, có thể tiếp tục RCT hoặc pilot nhỏ có holdout, owner và stopping rules đã chốt. Quyết định tiếp theo cần căn cứ vào dữ liệu đủ cửa sổ, tác động và guardrails sau review, không chỉ một con số uplift.”

Lưu ý rằng khuyến nghị trên là **ví dụ phương pháp trong dữ liệu giả định**, không được dùng làm policy hoặc kết luận sản phẩm đang hoạt động.

## 52. Kết luận: đề xuất là một hành động có điều kiện, không phải một nhãn “có ý nghĩa”

Khung logic:

\[
\boxed{
\text{Chất lượng dữ liệu}
\rightarrow\text{Tác động và bất định}
\rightarrow\text{Giá trị và rủi ro}
\rightarrow\text{Hành động có điều kiện}.
}
\]

Trong ví dụ thử nghiệm chính:

\[
\boxed{
\widehat\Delta=+0{,}8\ \mathrm{pp},\qquad
CI_{95\%}\approx[-0{,}0461;+1{,}6461]\ \mathrm{pp},
\qquad
\Delta_{\mathrm{BE}}\approx+0{,}4167\ \mathrm{pp}.
}
\]

Đó là một kết quả **hứa hẹn nhưng chưa đủ chắc về hiệu quả kinh tế** nếu quyết định đòi cận dưới CI phải vượt mức hòa vốn. Khi chi phí hại lớn hoặc khó đảo ngược, nên đòi evidence/safeguards cao hơn. Khi tính năng dễ rollback và pilot thực sự an toàn, có thể ưu tiên **hành động nhỏ để học thêm**, giữ đối chứng và xác định điều kiện dừng.

Trong bài tập độc lập, effect **+0,9 pp** cũng chưa làm CI **[−0,4406;+2,2406] pp** hoàn toàn vượt hurdle **+0,375 pp**, dù point net **+8,4 triệu VNĐ**. Việc tách **CI do lấy mẫu** khỏi **xác suất kịch bản chủ quan** giúp tránh ngộ nhận rằng dữ liệu đã xác nhận một kết quả kinh doanh cụ thể sẽ xảy ra.

**Ghi nhớ:** **Đề xuất hành động phù hợp với mức độ chắc chắn của bằng chứng là trình bày rõ điều đã biết, điều chưa biết, giá trị nếu đúng, thiệt hại nếu sai, mức độ đảo ngược, hành động tiếp theo và điều kiện làm thay đổi quyết định.** Không dùng “chưa có ý nghĩa thống kê” để phủ nhận mọi lợi ích, cũng không dùng một hiệu ứng dương để bỏ qua chất lượng dữ liệu, guardrails, phản thực và trách nhiệm đối với người dùng.
