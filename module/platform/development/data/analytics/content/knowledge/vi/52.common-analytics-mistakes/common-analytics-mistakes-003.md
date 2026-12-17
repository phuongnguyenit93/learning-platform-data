# So sánh nhóm có cơ cấu khác nhau mà không kiểm tra tính tương đồng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao hai nhóm có cơ cấu population khác nhau có thể tạo ra so sánh tổng hợp gây hiểu lầm.
2. Phân biệt **composition effect** (khác cơ cấu) với **within-group rate difference** (khác biệt trong từng phân khúc).
3. Nhận diện nghịch lý Simpson và biết khi nào hiện tượng đảo chiều là cảnh báo cần điều tra.
4. Xác định estimand: so sánh kết quả thực tế của từng nhóm hay so sánh các nhóm trên cùng một cơ cấu tham chiếu.
5. Kiểm tra tính tương đồng về population, eligibility, thời gian, định nghĩa metric, nguồn đo, missingness và biến nền.
6. Dùng stratification, direct standardization, weighting hoặc regression adjustment đúng mục tiêu và nêu rõ assumptions.
7. Nhận diện confounding, lack of overlap/positivity, overadjustment, collider bias và nguy cơ điều chỉnh biến sau exposure.
8. Trình bày kết quả thô và kết quả đã chuẩn hóa cùng uncertainty, denominator và giới hạn.
9. Tái lập phép tính bằng Python/pandas và base R.
10. Đưa ra khuyến nghị có điều kiện thay vì xếp hạng nhóm chỉ từ một tỷ lệ tổng hợp.

Bài thuộc chương **Sai lầm thường gặp** của dịch vụ **DATA_ANALYTICS**. Dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Khi so sánh channel, market, cohort, sales team hoặc product variant, analyst cần biết **hai nhóm có thực sự được so sánh trên cùng một nền population hay không**.

> **Nguyên tắc:** Một tỷ lệ tổng hợp phản ánh cả hiệu suất trong từng phân khúc và tỷ trọng của các phân khúc. Nếu cơ cấu khác nhau, so sánh tổng có thể trả lời một câu hỏi khác với so sánh trong cùng phân khúc.

**Dữ liệu trong bài:** Các bảng và con số là fixture giả định để học tập; không có PRACTICE_CONTEXT bổ sung và SPECIAL_NOTE được giao là rỗng. Tình huống chính là so sánh observational giữa hai nhóm; không coi đó là thử nghiệm ngẫu nhiên hoặc dữ liệu thật của doanh nghiệp.

## 1. Sai lầm: so sánh tỷ lệ tổng mà không nhìn cơ cấu

### 1.1. Một ví dụ đơn giản

Giả sử nhóm A và nhóm B có hai phân khúc khách hàng được xác định **trước khi nhóm được so sánh**:

- **High intent:** khách có tín hiệu ý định đặt dịch vụ cao trước thời điểm exposure.
- **Low intent:** khách có tín hiệu ý định đặt dịch vụ thấp trước thời điểm exposure.

Conversion rate theo từng phân khúc:

| Nhóm | Phân khúc | Eligible sessions | Converting sessions | CR |
| --- | --- | ---: | ---: | ---: |
| A | High intent | 100 | 90 | **90%** |
| A | Low intent | 900 | 225 | **25%** |
| B | High intent | 900 | 720 | **80%** |
| B | Low intent | 100 | 20 | **20%** |

Trong từng phân khúc, nhóm A có CR cao hơn nhóm B:

- High intent: A **90%**, B **80%** → A cao hơn **10 điểm phần trăm (pp)**.
- Low intent: A **25%**, B **20%** → A cao hơn **5 pp**.

Nhưng khi cộng tất cả sessions:

| Nhóm | Eligible sessions | Converting sessions | Aggregate CR |
| --- | ---: | ---: | ---: |
| A | 1.000 | 315 | **31,5%** |
| B | 1.000 | 740 | **74,0%** |

Nếu chỉ nhìn aggregate CR, người đọc có thể kết luận B tốt hơn A rất nhiều: 74,0% so với 31,5%. Kết luận đó bỏ qua việc A có 90% low-intent sessions, trong khi B có 90% high-intent sessions.

### 1.2. Cơ cấu population khác nhau

| Nhóm | High-intent share | Low-intent share |
| --- | ---: | ---: |
| A | 100/1.000 = **10%** | **90%** |
| B | 900/1.000 = **90%** | **10%** |

Nhóm B có nhiều sessions thuộc phân khúc vốn có conversion cao. Nhóm A có nhiều sessions thuộc phân khúc conversion thấp. Cơ cấu này đủ lớn để đảo chiều so sánh tổng hợp, dù A có tỷ lệ cao hơn ở cả hai phân khúc.

### 1.3. Đây là nghịch lý Simpson

**Nghịch lý Simpson (Simpson's paradox)** xảy ra khi một xu hướng xuất hiện trong các nhóm con nhưng biến mất hoặc đảo chiều sau khi gộp các nhóm. Một nguyên nhân thường gặp là tỷ trọng các nhóm con khác nhau giữa các population.

Hiện tượng này không có nghĩa aggregate rate luôn sai. Aggregate rate vẫn mô tả đúng kết quả thực tế của mỗi nhóm theo cơ cấu thực tế của nhóm đó. Vấn đề là analyst dùng aggregate để trả lời một câu hỏi về hiệu suất tương đối trong điều kiện cơ cấu tương đương.

### 1.4. Hai câu hỏi khác nhau

**Câu hỏi 1 — Kết quả thực tế là gì?**

> “Trong population mà mỗi nhóm thực sự phục vụ, tỷ lệ chuyển đổi tổng là bao nhiêu?”

Aggregate CR trả lời câu hỏi này. Nếu mục tiêu là dự báo số bookings thực tế hoặc đánh giá kết quả vận hành hiện tại, cơ cấu traffic là một phần của outcome cần hiểu.

**Câu hỏi 2 — Nếu hai nhóm có cùng cơ cấu thì kết quả khác nhau thế nào?**

> “Nếu chuẩn hóa hai nhóm về cùng một tỷ trọng high-intent/low-intent, CR của mỗi nhóm là bao nhiêu?”

Stratification hoặc standardization có thể trả lời câu hỏi này, với điều kiện phân khúc và assumptions được chọn phù hợp.

Không được thay câu hỏi 1 bằng câu hỏi 2 mà không nói rõ. Hai estimands khác nhau và có thể hỗ trợ các quyết định khác nhau.

## 2. Tính toán cơ cấu và tỷ lệ từng nhóm

### 2.1. Aggregate rate là weighted average

Với nhóm \(g\), phân khúc \(s\):

\[
R_g=\frac{\sum_s Y_{gs}}{\sum_s N_{gs}}
    =\sum_s w_{gs}r_{gs},
\]

trong đó:

- \(Y_{gs}\): số converting sessions trong nhóm \(g\), phân khúc \(s\).
- \(N_{gs}\): số eligible sessions.
- \(r_{gs}=Y_{gs}/N_{gs}\): CR trong phân khúc.
- \(w_{gs}=N_{gs}/\sum_s N_{gs}\): tỷ trọng sessions của phân khúc trong nhóm.

Aggregate rate là trung bình có trọng số theo **cơ cấu thực tế của chính nhóm**. Khi weights khác nhau, hai aggregate rates không còn so sánh trên cùng một phân phối segment.

### 2.2. Tính aggregate của fixture

Nhóm A:

\[
R_A=0{,}10(0{,}90)+0{,}90(0{,}25)
    =0{,}315=\boxed{31{,}5\%}.
\]

Nhóm B:

\[
R_B=0{,}90(0{,}80)+0{,}10(0{,}20)
    =0{,}740=\boxed{74{,}0\%}.
\]

Chênh lệch thô:

\[
R_A-R_B=31{,}5\%-74{,}0\%
        =\boxed{-42{,}5\text{ pp}}.
\]

### 2.3. So sánh trong từng phân khúc

| Phân khúc | CR A | CR B | A − B |
| --- | ---: | ---: | ---: |
| High intent | 90% | 80% | **+10 pp** |
| Low intent | 25% | 20% | **+5 pp** |

Hai nhóm có thứ tự giống nhau trong từng phân khúc, nhưng thứ tự bị đảo trong aggregate. Không thể giải thích hiện tượng này bằng cách nói “A luôn tốt hơn” hoặc “B luôn tốt hơn” mà không xác định population/estimand.

## 3. Chuẩn hóa về cùng một cơ cấu

### 3.1. Direct standardization

Chọn một cơ cấu tham chiếu chung \(w_s^*\), rồi áp cùng weights cho từng nhóm:

\[
R_g^{std}=\sum_s w_s^*r_{gs}.
\]

Trong fixture, tổng sessions của cả hai nhóm là 2.000:

- High intent: 100 + 900 = 1.000 → pooled share **50%**.
- Low intent: 900 + 100 = 1.000 → pooled share **50%**.

Chọn pooled population làm reference:

\[
R_A^{std}=0{,}50(0{,}90)+0{,}50(0{,}25)
          =\boxed{57{,}5\%}.
\]

\[
R_B^{std}=0{,}50(0{,}80)+0{,}50(0{,}20)
          =\boxed{50{,}0\%}.
\]

Chênh lệch chuẩn hóa:

\[
R_A^{std}-R_B^{std}
          =\boxed{+7{,}5\text{ pp}}.
\]

Sau khi đặt hai nhóm trên cùng cơ cấu tham chiếu 50%/50%, A cao hơn B 7,5 pp. Kết quả này khác hẳn chênh lệch thô −42,5 pp.

### 3.2. Reference weights là một lựa chọn có ý nghĩa

Pooled weights 50%/50% chỉ là một lựa chọn minh họa. Có thể chọn:

- Cơ cấu population mục tiêu mà doanh nghiệp muốn phục vụ.
- Cơ cấu của một kỳ baseline.
- Cơ cấu của một market/region chuẩn.
- Một phân phối đã được định trước trong protocol.

Ví dụ nếu target population có 70% high intent và 30% low intent:

\[
R_A^{target}=0{,}70(0{,}90)+0{,}30(0{,}25)=70{,}5\%,
\]

\[
R_B^{target}=0{,}70(0{,}80)+0{,}30(0{,}20)=62{,}0\%.
\]

Chênh lệch vẫn +8,5 pp, nhưng standardized levels thay đổi. Luôn nêu reference distribution để người đọc hiểu kết quả áp dụng cho population nào.

### 3.3. So sánh hai cách trả lời

| Estimand | Nhóm A | Nhóm B | A − B |
| --- | ---: | ---: | ---: |
| Aggregate theo cơ cấu thực tế | 31,5% | 74,0% | **−42,5 pp** |
| Standardized pooled 50/50 | 57,5% | 50,0% | **+7,5 pp** |
| Standardized target 70/30 | 70,5% | 62,0% | **+8,5 pp** |

Không có một tỷ lệ “đúng duy nhất” nếu chưa xác định câu hỏi. Aggregate mô tả outcome thực tế; standardized rate mô tả kết quả khi đặt các nhóm trên cùng cơ cấu tham chiếu theo phương pháp đã chọn.

## 4. Trước khi điều chỉnh, kiểm tra tính so sánh

### 4.1. Cùng định nghĩa population và outcome

Đối chiếu các câu hỏi:

- Hai nhóm có cùng eligibility rules không?
- Denominator là session, user, booking hay account?
- Mỗi entity có được đếm một lần không?
- Outcome có cùng định nghĩa/status/window?
- Channel/segment có cùng taxonomy và thời điểm đo?
- Có khác biệt về timezone, calendar, currency hoặc unit?
- Có cùng cách loại test/fraud/cancelled records?

Nếu metric definition khác nhau, standardization không sửa được vấn đề. Trước tiên phải tạo metric contract chung hoặc báo rõ hai chỉ số không tương đương.

### 4.2. Cùng kỳ quan sát và độ trưởng thành

Một nhóm có thể có nhiều cohort mới hơn, chưa đủ conversion window; nhóm kia có nhiều cohort cũ đã mature. So sánh raw conversion khi follow-up khác nhau có thể làm nhóm mới trông kém hơn.

Kiểm tra:

- Cohort start/end và timezone.
- Observation horizon và conversion window.
- Event watermark, ingestion lag và backfill.
- Censoring/lost-to-follow-up.
- Seasonality, weekday mix, holidays và campaign dates.
- Product/price/policy versions.

Nếu thời gian đến conversion khác nhau hoặc follow-up bị censoring, có thể cần survival analysis thay vì chỉ so tỷ lệ tại một thời điểm.

### 4.3. Cơ cấu theo biến nào?

Các biến thường làm composition khác nhau:

- Intent/propensity trước exposure.
- Device, app version, platform.
- Market, region, store hoặc service category.
- New vs returning customer.
- Acquisition source/campaign.
- Tenure, plan, eligibility tier.
- Day of week, hour, season hoặc cohort age.

Không phân tầng theo mọi cột có sẵn. Chọn biến dựa trên câu hỏi, causal diagram/knowledge nghiệp vụ, thời điểm đo và khả năng giải thích.

### 4.4. Kiểm tra missing và unknown groups

Nếu channel Unknown bị loại khỏi một nhóm nhưng giữ trong nhóm kia, composition sẽ thay đổi ngay cả khi raw traffic không đổi. Tương tự, missing intent/device có thể tập trung theo group.

Luôn hiển thị:

- Missing/Unknown count và share theo nhóm.
- Exclusion rules và số rows bị loại.
- Segment coverage.
- Các thay đổi schema/mapping giữa kỳ.

Không phân bổ Unknown theo tỷ trọng đã biết nếu chưa có giả định hoặc phương pháp hợp lệ. Có thể giữ Unknown thành một stratum riêng, rồi sensitivity-check khi phù hợp.

### 4.5. Xem denominator trước khi xếp hạng

Tỷ lệ 90% từ 10 observations không có cùng precision với 90% từ 10.000 observations. Báo:

- Numerator và denominator.
- Sample size theo từng group/stratum.
- Interval/uncertainty.
- Các nhóm nhỏ hoặc sparse cells.
- Cách xử lý clustering/repeated observations.

Không kết luận một nhóm “tốt hơn” chỉ vì point estimate cao hơn vài pp nếu uncertainty lớn hoặc population khác nhau.

## 5. Phân biệt composition, confounding và effect modification

### 5.1. Composition difference

Composition difference là khác biệt về tỷ trọng các loại đối tượng giữa nhóm. Trong fixture, A có 10% high intent còn B có 90%. Điều này làm aggregate rates khác nhau ngay cả khi so sánh trong từng stratum cho thấy một xu hướng khác.

Composition difference là mô tả về dữ liệu. Nó chưa tự cho biết biến segment có phải confounder, mediator hay collider.

### 5.2. Confounding

Confounding xuất hiện khi một yếu tố liên quan tới cả exposure/group membership và outcome, làm association quan sát không phản ánh causal effect mong muốn.

Ví dụ:

- Khách có intent cao có xác suất được sales team A phục vụ khác khách intent thấp.
- Intent cũng liên quan đến khả năng booking.
- So sánh team A/B không điều chỉnh intent có thể trộn lẫn hiệu suất của team với khác biệt khách hàng được phân bổ.

Nếu intent được đo trước exposure, có thể là confounder cần xử lý trong một số causal questions. Tuy nhiên, điều chỉnh chỉ có ý nghĩa khi causal structure và assumptions phù hợp.

### 5.3. Effect modification / heterogeneity

Effect modification xảy ra khi hiệu ứng exposure khác nhau giữa các strata. Ví dụ treatment có uplift lớn ở new users nhưng nhỏ hoặc âm ở returning users.

Đây không phải sai lệch cần “xóa đi” bằng cách chỉ báo một aggregate. Đây có thể là insight kinh doanh quan trọng. Hãy:

- Ước lượng effect trong strata đã xác định trước.
- Kiểm tra interaction và uncertainty.
- Nêu số lượng subgroup comparisons.
- Tránh chọn subgroup sau khi nhìn kết quả rồi gọi đó là discovery đã xác nhận.

### 5.4. Vì sao cần biết thời điểm đo biến

Một biến phân tầng được đo **trước exposure** có thể giúp kiểm soát khác biệt baseline. Một biến được tạo **sau exposure** có thể là mediator hoặc collider.

Ví dụ:

- Baseline intent trước khi hiển thị treatment: có thể là covariate nền.
- Click sau khi thấy treatment: có thể là mediator của treatment.
- Chỉ phân tích users đã click: conditioning trên post-treatment behavior có thể tạo selection bias.

Không dùng mọi biến dự đoán outcome làm biến điều chỉnh. Prediction features và causal adjustment set có mục tiêu khác nhau.

### 5.5. Overadjustment và collider bias

Điều chỉnh biến không phù hợp có thể tạo bias:

- **Overadjustment:** điều chỉnh mediator trên causal pathway làm loại bỏ một phần total effect cần ước lượng.
- **Collider bias:** điều kiện hóa trên biến là kết quả chung của exposure và outcome (hoặc nguyên nhân của chúng) có thể tạo association giả.
- **Post-treatment adjustment:** kiểm soát biến bị treatment tác động có thể làm thay đổi estimand hoặc gây bias.

Ví dụ, nếu treatment ảnh hưởng click, còn intent cũng ảnh hưởng click và conversion, chỉ phân tích người đã click có thể làm hai yếu tố trở nên liên hệ trong selected sample. Cần causal diagram và câu hỏi estimand trước khi chọn adjustment set.

## 6. Chọn phương pháp so sánh phù hợp

### 6.1. Stratification

Tính outcome riêng trong từng stratum:

\[
r_{gs}=\frac{Y_{gs}}{N_{gs}}.
\]

Ưu điểm:

- Dễ giải thích.
- Cho thấy nhóm nào có composition khác.
- Phát hiện đảo chiều/heterogeneity.
- Ít phụ thuộc mô hình nếu strata và counts đủ rõ.

Hạn chế:

- Nhiều strata làm sample nhỏ và sparse.
- Khó kiểm soát nhiều covariates liên tục.
- Không giải quyết unmeasured confounding.
- Không cho một tổng thể tham chiếu duy nhất nếu chưa chọn weights.

### 6.2. Direct standardization

Áp một vector weights chung lên rates từng stratum:

\[
R_g^{std}=\sum_s w_s^*r_{gs},\quad
\sum_s w_s^*=1.
\]

Phù hợp khi:

- Segment definitions nhất quán giữa groups.
- Có observations đủ ở các strata quan trọng.
- Reference population có ý nghĩa cho quyết định.
- Rates có thể ước lượng tin cậy.

Phải công bố weights, reference population và cách tính uncertainty. Nếu không có observations trong một stratum của một group, không thể tự điền rate bằng 0 hoặc extrapolate mà không có model/assumption.

### 6.3. Indirect standardization

Indirect standardization dùng rates chuẩn làm reference để tính số outcome kỳ vọng cho cơ cấu của từng group, rồi so observed với expected. Một ví dụ là standardized mortality ratio:

\[
SMR=\frac{\text{Observed outcomes}}
          {\text{Expected outcomes under reference rates}}.
\]

Phương pháp này có thể hữu ích khi group-specific stratum rates không ổn định vì sample nhỏ. Nhưng phải nói rõ reference rates và phạm vi diễn giải; SMR của hai nhóm không nhất thiết so sánh trực tiếp được nếu cơ cấu khác nhau.

### 6.4. Weighting

Có thể dùng weights để làm các nhóm có phân phối covariates gần target population hơn. Ví dụ inverse probability weighting (IPW) với propensity score \(e(X)=P(G=1\mid X)\):

- ATE weights: nhóm G=1 dùng \(1/e(X)\); nhóm G=0 dùng \(1/(1-e(X))\).
- ATT weights: nhóm G=1 dùng 1; nhóm G=0 dùng \(e(X)/(1-e(X))\).

Các công thức là khung minh họa; triển khai phải kiểm tra target estimand, normalization, stabilized weights và sampling design.

Rủi ro:

- Propensity score gần 0 hoặc 1 tạo weights cực lớn.
- Positivity/overlap không đạt.
- Covariates quan trọng bị thiếu hoặc đo sai.
- Model propensity sai.
- Effective sample size giảm mạnh.
- Weighted estimate nhạy với trimming/truncation.

Không cắt weights chỉ để kết quả ổn định hơn mà không báo estimand và sensitivity.

### 6.5. Matching

Matching ghép đối tượng có covariates tương đồng giữa groups, ví dụ nearest-neighbor propensity score matching. Cần kiểm tra:

- Balance trước và sau matching (standardized mean differences).
- Common support và unmatched units.
- Caliper và replacement policy.
- Target population sau matching.
- Variance estimation phù hợp design.

Matching không tự biến observational study thành randomized experiment; unmeasured confounding vẫn có thể tồn tại.

### 6.6. Regression adjustment

Regression có thể mô hình hóa outcome theo group và covariates, ví dụ logistic regression cho binary conversion:

\[
\operatorname{logit}P(Y=1\mid G,X)
=\beta_0+\beta_1G+\beta_2X_1+\cdots.
\]

Không diễn giải trực tiếp \(\beta_1\) như risk difference/percentage-point effect trong mọi trường hợp. Với logistic model, odds ratio khác risk ratio và risk difference. Có thể tính marginal standardized predictions bằng cách dự báo từng group trên cùng reference population rồi lấy chênh lệch.

Kiểm tra functional form, interactions, collinearity, calibration, influential observations, missingness và uncertainty. Regression không tự sửa unmeasured confounding hay lack of overlap.

### 6.7. Khi nào chưa nên điều chỉnh?

- Chưa xác định câu hỏi/estimand.
- Segment được đo sau exposure và causal role chưa rõ.
- Các groups gần như không có common support.
- Metric definitions hoặc measurement khác nhau.
- Missingness/selection nghiêm trọng chưa được hiểu.
- Strata quá sparse để ước lượng ổn định.

Khi đó, ưu tiên mô tả composition, điều tra data generation process và nêu giới hạn thay vì xuất ra một “adjusted score” giả chính xác.

## 7. Ví dụ bằng causal diagram

### 7.1. Biến nền ảnh hưởng group membership và outcome

Trong một observational comparison:

~~~mermaid
flowchart LR
    I[Baseline intent] --> G[Group / channel]
    I --> Y[Conversion]
    G --> Y
    M[Market / device] --> G
    M --> Y
~~~

Baseline intent và market/device có thể liên quan cả group assignment lẫn conversion. Nếu các yếu tố này không được cân bằng/điều chỉnh, aggregate association giữa group và conversion có thể bị confounded.

### 7.2. Không điều chỉnh biến sau exposure một cách máy móc

~~~mermaid
flowchart LR
    G[Group / treatment] --> C[Click after exposure]
    I[Baseline intent] --> C
    I --> Y[Conversion]
    C --> Y
~~~

Nếu chỉ phân tích người đã click, ta condition trên C — biến chịu ảnh hưởng từ cả group và intent. Điều này có thể tạo association giữa G và I trong selected sample. Nếu mục tiêu là total effect của treatment, click có thể là mediator và điều chỉnh nó sẽ đổi estimand.

### 7.3. Câu hỏi trước khi thêm một covariate

Với mỗi biến X, ghi:

1. X được đo trước hay sau group/exposure?
2. X có ảnh hưởng assignment/group membership không?
3. X có ảnh hưởng outcome không?
4. X có thể là mediator hoặc collider không?
5. Có đo X nhất quán giữa groups không?
6. X có overlap đủ giữa groups không?
7. Việc điều chỉnh X trả lời estimand nào?

Nếu chưa trả lời được, không thêm X chỉ vì nó làm model fit tốt hơn.

## 8. Thực hành Python: raw rate và standardized rate

Các ví dụ dùng **Python 3, pandas và NumPy**. Dữ liệu được tạo trong bài, không cần file ngoài. Chạy các khối theo thứ tự trong cùng một session. Code minh họa, chưa được thực thi trong quy trình soạn bài.

### 8.1. Tạo fixture

~~~python
import pandas as pd
import numpy as np

data = pd.DataFrame([
    ("A", "High", 100, 90),
    ("A", "Low", 900, 225),
    ("B", "High", 900, 720),
    ("B", "Low", 100, 20),
], columns=["group", "segment", "eligible", "conversions"])

data["rate"] = data["conversions"] / data["eligible"]
data["share_within_group"] = (
    data["eligible"]
    / data.groupby("group")["eligible"].transform("sum")
)
assert data["eligible"].gt(0).all()
assert data["conversions"].between(0, data["eligible"]).all()
print(data)
~~~

### 8.2. Tính aggregate theo cơ cấu thực tế

~~~python
raw = data.groupby("group", as_index=True).agg(
    eligible=("eligible", "sum"),
    conversions=("conversions", "sum"),
)
raw["rate"] = raw["conversions"] / raw["eligible"]
raw["rate_pct"] = 100 * raw["rate"]

assert raw.loc["A", "eligible"] == 1000
assert raw.loc["A", "conversions"] == 315
assert raw.loc["B", "eligible"] == 1000
assert raw.loc["B", "conversions"] == 740
assert np.isclose(raw.loc["A", "rate"], .315)
assert np.isclose(raw.loc["B", "rate"], .740)
assert np.isclose(
    100*(raw.loc["A", "rate"]-raw.loc["B", "rate"]),
    -42.5,
)
print(raw)
~~~

### 8.3. Tính rates trong từng stratum

~~~python
rates = data.pivot(
    index="group", columns="segment", values="rate"
)
assert np.isclose(rates.loc["A", "High"], .90)
assert np.isclose(rates.loc["B", "High"], .80)
assert np.isclose(rates.loc["A", "Low"], .25)
assert np.isclose(rates.loc["B", "Low"], .20)

within_difference_pp = 100 * (rates.loc["A"] - rates.loc["B"])
print("Within-stratum A minus B (pp):")
print(within_difference_pp)
~~~

### 8.4. Chọn pooled reference weights

~~~python
reference_weights = (
    data.groupby("segment")["eligible"].sum()
    / data["eligible"].sum()
)
assert np.isclose(reference_weights["High"], .50)
assert np.isclose(reference_weights["Low"], .50)

standardized = rates.mul(
    reference_weights, axis="columns"
).sum(axis=1)
standardized_pp = 100 * standardized
standardized_difference_pp = (
    standardized_pp.loc["A"]-standardized_pp.loc["B"]
)

assert np.isclose(standardized.loc["A"], .575)
assert np.isclose(standardized.loc["B"], .500)
assert np.isclose(standardized_difference_pp, 7.5)
print({
    "reference_weights": reference_weights.to_dict(),
    "standardized_rate_pct": standardized_pp.to_dict(),
    "A_minus_B_pp": standardized_difference_pp,
})
~~~

### 8.5. Thử target weights khác

~~~python
target_weights = pd.Series({"High": .70, "Low": .30})
assert np.isclose(target_weights.sum(), 1.0)

target_standardized = rates.mul(
    target_weights, axis="columns"
).sum(axis=1)
target_difference_pp = 100 * (
    target_standardized.loc["A"]-target_standardized.loc["B"]
)
assert np.isclose(target_standardized.loc["A"], .705)
assert np.isclose(target_standardized.loc["B"], .620)
assert np.isclose(target_difference_pp, 8.5)
~~~

### 8.6. Kiểm tra composition shift

~~~python
composition = data.pivot(
    index="group", columns="segment", values="share_within_group"
)
print(100 * composition)
assert np.isclose(composition.loc["A", "High"], .10)
assert np.isclose(composition.loc["B", "High"], .90)

comparison = pd.DataFrame({
    "raw_rate_pct": raw["rate_pct"],
    "standardized_50_50_pct": standardized_pp,
})
print(comparison)
~~~

Đọc kết quả: raw A=31,5% thấp hơn B=74,0%; standardized A=57,5% cao hơn B=50,0%. Hai con số trả lời hai câu hỏi khác nhau. Không được chỉ chọn con số có lợi cho một nhóm.

## 9. Thực hành base R: tái lập cùng phép tính

Phần này dùng **base R**, không cần package ngoài. Chạy các khối theo thứ tự trong cùng một R session. Code minh họa, chưa được thực thi trong quy trình soạn bài.

### 9.1. Tạo dữ liệu và tính raw rates

~~~r
data <- data.frame(
  group=c("A","A","B","B"),
  segment=c("High","Low","High","Low"),
  eligible=c(100,900,900,100),
  conversions=c(90,225,720,20),
  stringsAsFactors=FALSE
)
data$rate <- data$conversions/data$eligible
data$share <- ave(
  data$eligible,
  data$group,
  FUN=function(x) x/sum(x)
)

stopifnot(
  all(data$eligible>0),
  all(data$conversions>=0),
  all(data$conversions<=data$eligible)
)
print(data)

raw <- aggregate(
  cbind(eligible,conversions)~group,
  data=data,
  FUN=sum
)
raw$rate <- raw$conversions/raw$eligible
stopifnot(
  raw$eligible[raw$group=="A"]==1000,
  raw$conversions[raw$group=="A"]==315,
  raw$eligible[raw$group=="B"]==1000,
  raw$conversions[raw$group=="B"]==740,
  abs(raw$rate[raw$group=="A"]-.315)<1e-12,
  abs(raw$rate[raw$group=="B"]-.740)<1e-12
)
print(raw)
~~~

### 9.2. Tính stratum rates và pooled weights

~~~r
rate_table <- data.frame(
  group=data$group,
  segment=data$segment,
  rate=data$rate,
  stringsAsFactors=FALSE
)
wide <- reshape(
  rate_table,
  idvar="group",
  timevar="segment",
  direction="wide"
)

pooled <- aggregate(
  eligible~segment,
  data=data,
  FUN=sum
)
pooled$weight <- pooled$eligible/sum(pooled$eligible)
weights <- setNames(pooled$weight,pooled$segment)

stopifnot(
  abs(wide$rate.High[wide$group=="A"]-.90)<1e-12,
  abs(wide$rate.High[wide$group=="B"]-.80)<1e-12,
  abs(wide$rate.Low[wide$group=="A"]-.25)<1e-12,
  abs(wide$rate.Low[wide$group=="B"]-.20)<1e-12,
  abs(weights["High"]-.50)<1e-12,
  abs(weights["Low"]-.50)<1e-12
)
print(wide)
print(weights)
~~~

### 9.3. Standardize và đối chiếu

~~~r
wide$standardized_50_50 <- (
  wide$rate.High*weights["High"] +
  wide$rate.Low*weights["Low"]
)
wide$standardized_70_30 <- (
  wide$rate.High*.70 +
  wide$rate.Low*.30
)

stopifnot(
  abs(wide$standardized_50_50[wide$group=="A"]-.575)<1e-12,
  abs(wide$standardized_50_50[wide$group=="B"]-.500)<1e-12,
  abs(wide$standardized_70_30[wide$group=="A"]-.705)<1e-12,
  abs(wide$standardized_70_30[wide$group=="B"]-.620)<1e-12
)

raw_diff_pp <- 100*(
  raw$rate[raw$group=="A"]-
  raw$rate[raw$group=="B"]
)
std_diff_pp <- 100*(
  wide$standardized_50_50[wide$group=="A"]-
  wide$standardized_50_50[wide$group=="B"]
)
stopifnot(
  abs(raw_diff_pp-(-42.5))<1e-12,
  abs(std_diff_pp-7.5)<1e-12
)
print(wide)
print(c(
  raw_difference_pp=raw_diff_pp,
  standardized_difference_pp=std_diff_pp
))
~~~

Nếu Python và R cùng dùng đúng fixture, định nghĩa, segment order và reference weights, chúng phải cho cùng kết quả. Điều đó kiểm tra tính tái lập của phép tính; không chứng minh rằng high/low intent là confounder phù hợp hoặc rằng adjusted comparison là causal.

## 10. Uncertainty, overlap và giới hạn của adjusted comparison

### 10.1. Standardized rate cũng cần interval

Không chỉ báo standardized point estimate. Mỗi stratum rate được ước lượng từ một denominator hữu hạn, nên có sampling uncertainty. Khi stratum nhỏ, adjusted estimate có thể không ổn định.

Với independent binomial observations và reference weights được coi cố định, một xấp xỉ đơn giản:

\[
\operatorname{Var}(R_g^{std})
\approx \sum_s (w_s^*)^2
 \frac{r_{gs}(1-r_{gs})}{n_{gs}}.
\]

Với hai nhóm độc lập:

\[
\operatorname{Var}(R_A^{std}-R_B^{std})
\approx \operatorname{Var}(R_A^{std})
+\operatorname{Var}(R_B^{std}).
\]

Đây là công thức minh họa dưới assumptions đơn giản. Nếu có repeated users, clustering theo market/store, sampling weights hoặc estimated reference weights, cần variance estimator/bootstrap phản ánh đúng design. Không áp dụng công thức binomial độc lập một cách máy móc.

### 10.2. Bootstrap phải giữ cấu trúc dữ liệu

Nếu dùng bootstrap:

1. Xác định sampling unit thực sự (user, account, store hay session).
2. Resample đúng unit, không resample event rows nếu outcome ở user level.
3. Giữ stratification/cluster design.
4. Quyết định reference weights cố định hay ước lượng lại trong mỗi replicate.
5. Tính lại standardized rates và contrast ở mỗi replicate.
6. Báo interval method, số replicates, seed và limitations.

Nếu weights là target population đã được xác định độc lập, thường giữ cố định. Nếu weights ước lượng từ sample, việc tính lại có thể cần thiết để phản ánh uncertainty của target composition.

### 10.3. Positivity và common support

Standardization/weighting cần có dữ liệu đủ ở những strata mà target population yêu cầu. Nếu một nhóm không có observations trong một stratum, không thể ước lượng stratum rate từ dữ liệu nhóm đó mà không extrapolate.

Ví dụ:

| Segment | Group A | Group B |
| --- | ---: | ---: |
| High intent | Có nhiều observations | Không có observations |
| Low intent | Có observations | Có observations |

Nếu target weights yêu cầu High intent, standardized rate của B không được nhận dạng trực tiếp từ observed data. Regression có thể dự đoán giá trị cho vùng thiếu support, nhưng đó là extrapolation phụ thuộc model assumptions.

Với propensity score, xem phân phối score theo group, extreme weights và effective sample size. Positivity failure không thể được chữa bằng cách chỉ tăng sample ở nơi đã có dữ liệu.

### 10.4. Effective sample size khi weighting

Một cách mô tả độ tập trung weights:

\[
ESS=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

ESS có thể nhỏ hơn số records rất nhiều khi một số observations có weight quá lớn. Báo cả raw N, ESS, weight range/quantiles và sensitivity với trimming nếu có.

### 10.5. Standardization không tự tạo ra causal effect

Một adjusted contrast chỉ có causal interpretation khi thiết kế và assumptions phù hợp, ví dụ:

- Consistency: exposure/intervention được định nghĩa rõ.
- Conditional exchangeability: không còn unmeasured confounding sau điều chỉnh covariates phù hợp.
- Positivity: mỗi covariate pattern trong target population có cơ hội thuộc mỗi exposure group.
- No relevant interference giữa units, hoặc interference được mô hình hóa.
- Correct temporal ordering, measurement và model specification.

Nếu chỉ có observational data và các assumptions này chưa được hỗ trợ, hãy gọi kết quả là **standardized/adjusted association**, không phải treatment effect.

### 10.6. Đừng gộp subgroup effect khác nhau thành một kết luận đơn giản

Nếu effect thật sự khác nhau theo segment, standardized average sẽ phụ thuộc reference weights. Hãy báo:

- Overall standardized estimate.
- Segment-specific estimates và uncertainty.
- Reference weights.
- Evidence về interaction/heterogeneity.
- Population nào được average đại diện.

Một average dương không có nghĩa mọi segment đều được lợi; một average âm cũng không có nghĩa mọi segment đều bị hại.

## 11. Mẫu báo cáo và checklist so sánh nhóm

### 11.1. Mẫu báo cáo ngắn

~~~text
Question / decision:
Groups being compared:
Population and eligibility:
Outcome definition and unit:
Observation period / timezone / maturity:
Segment variables and measurement time:
Raw numerator / denominator / rate by group:
Segment-specific rates and denominators:
Composition shares by group:
Reference population / weights:
Standardized estimates and uncertainty:
Overlap / positivity checks:
Potential confounders and post-exposure variables:
Missingness / exclusions / measurement risks:
Evidence status (descriptive / adjusted association / causal):
What this result does not establish:
Recommended next check / action:
Owner and review date:
~~~

### 11.2. Headline có trách nhiệm

**Khi cơ cấu khác nhau**

> “Aggregate CR của B cao hơn A, nhưng B có 90% high-intent sessions so với 10% ở A; cần xem segment rates và target population trước khi xếp hạng.”

**Khi standardized result khác raw result**

> “Theo pooled 50/50 reference mix, CR chuẩn hóa của A là 57,5% và B là 50,0% (+7,5 pp cho A); aggregate thực tế lần lượt là 31,5% và 74,0% do composition khác nhau.”

**Khi chưa đủ overlap**

> “Không thể chuẩn hóa đáng tin cậy cho toàn target population vì Group B thiếu observations ở một số strata; kết quả chỉ áp dụng cho vùng common support đã xác định.”

### 11.3. Checklist trước khi so sánh

- [ ] Câu hỏi quyết định và estimand đã rõ: realized performance hay same-mix comparison?
- [ ] Metric definition, grain, denominator, eligibility và status giống nhau?
- [ ] Kỳ, timezone, conversion/follow-up window và maturity tương đương?
- [ ] Segment được đo trước exposure nếu dùng làm baseline covariate?
- [ ] Composition shares và missing/unknown shares đã tính theo group?
- [ ] Numerator, denominator, rate và uncertainty được báo riêng theo stratum?
- [ ] Có sparse cells, repeated observations hoặc clustering?
- [ ] Reference population/weights có ý nghĩa và được nêu rõ?
- [ ] Có common support/positivity cho target population?
- [ ] Adjustment set có tránh mediator/collider/post-treatment variables?
- [ ] Confounding chưa đo, selection và measurement bias đã được nêu?
- [ ] Standardized estimates có uncertainty phù hợp design?
- [ ] Subgroup comparisons/multiple testing được kiểm soát?
- [ ] Kết luận có phân biệt descriptive, adjusted association và causal?
- [ ] Recommendation phù hợp population, uncertainty, cost và guardrails?

### 11.4. Quyết định theo evidence

| Tình trạng | Cách xử lý |
| --- | --- |
| Metric/population chưa tương đương | Dừng so sánh; thống nhất contract |
| Composition khác nhưng strata đủ dữ liệu | Báo raw + stratified + standardized |
| Overlap kém | Giới hạn target population/common support hoặc thu thập dữ liệu phù hợp |
| Biến điều chỉnh là post-treatment/collider | Xem lại causal diagram và estimand |
| Missingness/measurement khác nhau | Điều tra nguồn; sensitivity analysis |
| Strata nhỏ/uncertainty lớn | Báo interval, gộp strata chỉ khi có lý do, tránh xếp hạng |
| Causal assumptions không được hỗ trợ | Báo adjusted association; đề xuất experiment/quasi-experiment |

## 12. Bài tập thực hành

**Bài A–D** dùng fixture nhóm A/B với High/Low intent ở mục 1. **Bài E–H** là tình huống độc lập về phương pháp và diễn giải. Không cộng dồn các ca. Khi giải, hãy nêu **estimand, denominator, composition, reference weights và evidence status**.

### Bài A — Tính raw và within-group rates

| Group | Segment | Eligible | Conversions |
| --- | --- | ---: | ---: |
| A | High | 100 | 90 |
| A | Low | 900 | 225 |
| B | High | 900 | 720 |
| B | Low | 100 | 20 |

1. Tính CR ở từng group/segment.
2. Tính aggregate eligible, conversions và CR của A/B.
3. Tính High/Low shares của từng group.
4. Tính raw A−B difference theo pp.
5. Tính within-stratum A−B differences.
6. Vì sao thứ tự aggregate đảo chiều?
7. Viết hai câu: một mô tả aggregate, một mô tả within strata.
8. Kết quả nào phù hợp nếu mục tiêu là dự báo bookings thực tế trong population hiện tại?

### Bài B — Direct standardization

1. Tính pooled reference weights cho High và Low.
2. Tính standardized CR của A/B theo pooled 50/50.
3. Tính standardized A−B difference.
4. Tính standardized CR nếu target mix là 70% High, 30% Low.
5. So sánh raw và standardized results.
6. Vì sao phải nêu reference population?
7. Có thể kết luận A gây conversion tốt hơn B không?
8. Nếu High-intent segment không có observations ở B, cần làm gì?

### Bài C — Chọn estimand

Một lãnh đạo hỏi “Team nào đang tạo nhiều bookings hơn trên traffic thực tế?” Một người khác hỏi “Nếu hai team phục vụ cùng mix khách, team nào có CR cao hơn?”

1. Mỗi câu hỏi tương ứng với estimand nào?
2. Chỉ số nào trả lời câu hỏi đầu?
3. Chỉ số nào có thể trả lời câu hỏi thứ hai?
4. Vì sao không thay thế hai câu hỏi cho nhau?
5. Nếu mục tiêu là phân bổ ngân sách acquisition, cần thêm dữ liệu gì ngoài CR?
6. Nếu mục tiêu là đánh giá kỹ năng sales team, biến baseline nào cần xem xét?
7. Viết headline cho mỗi câu hỏi.
8. Nêu một limitation chung.

### Bài D — Phân biệt confounding và effect modification

Một treatment được triển khai ở hai market. Market A có nhiều new users, Market B có nhiều returning users. Treatment uplift khác nhau theo new/returning status.

1. Nếu new/returning được xác định trước treatment và ảnh hưởng cả assignment lẫn outcome, vai trò có thể là gì?
2. Nếu treatment effect thực sự khác nhau giữa new/returning, đó là hiện tượng gì?
3. Nên báo những estimates nào?
4. Vì sao một standardized average không đủ?
5. Nếu status được cập nhật sau treatment, điều chỉnh nó có rủi ro gì?
6. Nêu một causal diagram đơn giản cần cân nhắc.
7. Nêu cách thiết kế thử nghiệm/stratified randomization để kiểm tra.
8. Nêu một rủi ro multiple comparisons.

### Bài E — Overlap và weighting

Propensity score ước lượng:

| Group | Số records | Propensity score range |
| --- | ---: | --- |
| A | 1.000 | 0,65–0,99 |
| B | 1.000 | 0,01–0,35 |

1. Có common support không?
2. Vì sao IPW có thể tạo weights cực lớn?
3. Tính chất nào của propensity score cần kiểm tra trước weighting?
4. Nêu cách xử lý nếu overlap rất kém.
5. Vì sao trimming weights có thể đổi estimand?
6. Tính ESS nếu weights là [1,1,1,7].
7. Nêu diagnostics sau weighting.
8. Viết limitation statement đúng.

### Bài F — Chọn biến điều chỉnh

Causal story:

- Baseline intent ảnh hưởng group assignment và conversion.
- Treatment ảnh hưởng click.
- Baseline intent cũng ảnh hưởng click.
- Click ảnh hưởng conversion.

1. Baseline intent có thể là confounder không?
2. Click là biến trước hay sau treatment?
3. Nếu muốn total treatment effect, có nên điều chỉnh click không?
4. Conditioning trên clicked users có thể tạo bias thế nào?
5. Nêu sự khác nhau giữa prediction feature và causal adjustment covariate.
6. Viết một DAG bằng mũi tên.
7. Nêu câu hỏi cần trả lời trước khi thêm covariate.
8. Vì sao model fit tốt hơn không chứng minh adjustment set tốt hơn?

### Bài G — Đọc kết quả và viết báo cáo

Một analyst báo:

- Raw A=31,5%, B=74,0%.
- Standardized pooled 50/50: A=57,5%, B=50,0%.
- Một số stratum có denominator nhỏ.
- Observational data, không randomize group.

1. Viết headline có cả raw và standardized comparison.
2. Nêu ít nhất bốn limitations.
3. Nêu dữ liệu cần thêm để hỗ trợ causal interpretation.
4. Có thể nói “A tốt hơn B” không? Hãy làm rõ nghĩa.
5. Đề xuất một visual phù hợp.
6. Nêu uncertainty cần báo.
7. Nêu cách báo small strata.
8. Viết next steps cho metric owner và analyst.

### Bài H — Phản biện memo overclaim

Memo giả định:

> “Team B có CR 74%, cao hơn A 31,5%, nên B là team tốt hơn và phải nhận thêm toàn bộ traffic. Không cần xem segment vì số tổng đã đủ lớn. Standardization chỉ làm phức tạp và không cần thiết. Team A có CR 90% ở High intent nhưng vẫn kém nên kỹ năng sales yếu. Nếu muốn so sánh công bằng, cứ đưa tất cả biến vào logistic regression, chọn model có AUC cao nhất rồi gọi coefficient là causal effect. Những strata không có data có thể điền rate 0 để hoàn tất bảng.”

1. Chỉ ra ít nhất 10 lỗi về estimand, composition, causal inference, modeling hoặc missing support.
2. Viết lại conclusion theo evidence hiện có.
3. Nêu cách tính same-mix comparison.
4. Nêu điều kiện để adjusted result có causal interpretation.
5. Giải thích vì sao không điền stratum thiếu bằng0.
6. Nêu ba checks trước khi phân bổ traffic.
7. Viết recommendation có điều kiện.
8. Viết lại memo thành 5–7 câu.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** A High=90/100=**90%**; A Low=225/900=**25%**. B High=720/900=**80%**; B Low=20/100=**20%**. Aggregate A: 1.000 eligible,315 conversions, **31,5%**. B:1.000,740, **74,0%**. High share A10%, B90%; Low share A90%, B10%. Raw A−B=31,5−74=**−42,5 pp**. Within High=+10 pp; Low=+5 pp. Aggregate đảo chiều do A tập trung ở Low-intent còn B ở High-intent. Mô tả aggregate: “CR thực tế A31,5%, B74,0%.” Within: “A có CR cao hơn B ở cả High và Low trong fixture.” Nếu dự báo realized bookings với traffic mix hiện tại, aggregate rates và volume thực tế phù hợp hơn, nhưng cần ổn định theo thời gian.

**Bài B.** Pooled High=(100+900)/2000=**50%**; Low=**50%**. A standardized=.5(.90)+.5(.25)=**57,5%**. B=.5(.80)+.5(.20)=**50%**. Contrast=**+7,5 pp**. Target70/30: A=.7(.90)+.3(.25)=**70,5%**; B=.7(.80)+.3(.20)=**62,0%**; contrast+8,5 pp. Raw A31,5/B74; standardized A57,5/B50; khác câu hỏi/population. Nêu reference để biết rates áp cho cơ cấu nào. Không kết luận causal chỉ từ standardization; observational confounding còn có thể. Nếu B không có High observations, positivity/common support fail; giới hạn target/common support, thu thập dữ liệu hoặc dùng model extrapolation có nêu assumptions, không gán0.

**Bài C.** Câu 1 là realized performance trong actual traffic mix: aggregate bookings/CR và volume. Câu 2 là same-mix comparison: standardized rates theo reference population. Câu đầu dùng raw aggregate/booking count; câu hai dùng stratum rates và weights chung. Không thay thế vì một bên phản ánh population đang phục vụ, bên kia cố định cơ cấu để so within-stratum outcomes. Phân bổ acquisition cần spend, CAC, incremental bookings, margin, LTV, quality/cancellation và capacity. Đánh giá sales cần baseline intent, market, product mix, lead source, tenure/experience và assignment rules. Headline 1: “B có realized CR cao hơn trong traffic mix hiện tại.” Headline2: “Sau chuẩn hóa về cùng mix, so sánh CR là...” Limitation: observational selection/confounding, measurement and uncertainty.

**Bài D.** New/returning có thể là baseline confounder nếu ảnh hưởng assignment và outcome. Treatment heterogeneity theo status là **effect modification**. Báo overall ITT/estimand, stratum-specific effects và intervals, interaction test, weights/target population. Average không đủ vì che effect khác nhau. Nếu status cập nhật sau treatment, có thể là post-treatment variable/mediator/collider; adjustment gây overadjustment/selection bias. DAG: status_baseline→assignment; status_baseline→outcome; treatment→outcome; treatment×status→outcome. Thiết kế: randomize trong từng baseline stratum, pre-specify subgroup, adequate power. Multiple comparisons khi thử nhiều segments/outcomes; label exploratory hoặc adjust/replicate.

**Bài E.** Score A0,65–0,99 và B0,01–0,35 không overlap nếu các khoảng không giao nhau; common support gần như không có. IPW ATE có 1/e hoặc1/(1−e); propensity gần0/1 tạo weights lớn. Kiểm tra propensity model calibration/distribution, covariate balance, positivity, extreme weights và ESS. Xử lý: giới hạn target population vùng overlap, chọn estimand phù hợp (ví dụ overlap population), thiết kế data collection/experiment; không extrapolate tùy tiện. Trimming bỏ units đổi target population/estimand và phải báo. ESS weights [1,1,1,7]: sum=10, sum squares=52, ESS=100/52≈**1,923**. Diagnostics: standardized mean differences, weighted distributions, weight quantiles, ESS, overlap plots, sensitivity. Limitation: “Các nhóm không có common support; adjusted effect cho toàn population không được nhận dạng từ dữ liệu quan sát hiện có.”

**Bài F.** Baseline intent có thể là confounder. Click đo sau treatment. Nếu total effect, không điều chỉnh click nếu nó là mediator. Conditioning trên click có thể chọn sample chịu ảnh hưởng của cả treatment và intent, tạo collider/selection bias. Prediction feature tối ưu predictive performance và có thể gồm post-event features nếu task cho phép; causal adjustment covariate cần xác định vai trò trong causal graph và thời điểm trước exposure. DAG: Intent→Group; Intent→Conversion; Group→Click; Intent→Click; Click→Conversion. Hỏi: measured before exposure? confounder/mediator/collider? estimand? overlap? model? Fit tốt hơn chỉ nói prediction fit, không chứng minh causal validity.

**Bài G.** Headline: “B raw CR74,0% so với A31,5%; do composition khác lớn (High intent90% ở B vs10% ở A), pooled50/50 standardized rates là A57,5%, B50,0%.” Limitations: observational, potential unmeasured confounding, reference choice, sparse strata, measurement/missingness, uncertainty. Causal support cần assignment mechanism, covariates, overlap, consistent treatment, no interference, reliable measurement, perhaps experiment/quasi-experiment. Không chỉ nói A tốt hơn: A higher within each observed stratum and standardized under selected weights; B higher realized aggregate. Visual: paired dot/forest plot raw + standardized and segment rates, plus composition bars; show denominators/intervals. Small strata show counts/interval, suppress/aggregate by policy and avoid ranking. Metric owner confirms definitions/reference; analyst checks balance/overlap/uncertainty and documents causal limits.

**Bài H.** Lỗi: (1) chỉ raw aggregate; (2) bỏ composition; (3) gọi team B tốt hơn không nêu estimand; (4) traffic allocation không dựa incrementality/economics; (5) bỏ denominator/strata; (6) CR90% ở A High bị che; (7) standardization bị bác bỏ dù câu hỏi công bằng cần same mix; (8) regression all variables gây overadjustment/collider; (9) AUC predictive không chứng minh causal; (10) coefficient logistic không tự là risk difference/causal effect; (11) điền missing stratum=0 là sai; (12) không kiểm tra overlap; (13) không uncertainty; (14) không kiểm tra assignment/measurement. Conclusion: B realized CR74% vs A31,5%; composition High-intent B90% vs A10%; within both strata A higher; standardized pooled50/50 A57,5% vs B50%, observational and non-causal. Same-mix dùng common weights trên segment rates. Causal conditions: consistency, exchangeability, positivity, no interference, correct temporal order/measurement and model. Missing stratum không có rate quan sát, zero là outcome value bịa. Checks: metric definitions, segment timing/composition, overlap/uncertainty, confounding, source, economics. Recommendation: giữ nguyên monitoring, không chuyển toàn bộ traffic; chạy controlled test hoặc quasi-experiment, theo dõi guardrails và unit economics. Memo mẫu: “B có aggregate CR74,0%, cao hơn A31,5% trong traffic mix thực tế. Tuy nhiên B có90% High-intent sessions, A chỉ10%. Trong cả hai strata, A có CR cao hơn; standardized pooled50/50 rates là A57,5% và B50,0%. Kết quả này là adjusted descriptive comparison, chưa chứng minh A gây conversion tốt hơn vì group assignment không ngẫu nhiên và confounding có thể còn. Trước khi phân bổ traffic, nhóm cần xác minh baseline intent, overlap, measurement, uncertainty và economics. Đề xuất chạy thử nghiệm có randomization/holdout phù hợp, pre-specify metrics và guardrails, rồi review trước khi mở rộng.”

</details>

## 13. Ghi nhớ

- Aggregate rate là weighted average của stratum rates theo **cơ cấu thực tế** của từng nhóm.
- Khi composition khác nhau, raw group comparison có thể đảo chiều so với within-stratum comparisons (Simpson's paradox).
- Aggregate rate không sai nếu câu hỏi là realized performance; standardized rate trả lời câu hỏi same-mix comparison.
- Luôn xác định estimand và reference population trước khi điều chỉnh.
- Kiểm tra metric definition, denominator, grain, time window, timezone, maturity, measurement, missingness và sample size.
- Stratification/direct standardization giúp so sánh trên cùng weights; indirect standardization, weighting, matching và regression có assumptions riêng.
- Standardization/adjustment không tự tạo causal effect; observational confounding có thể còn tồn tại.
- Chỉ điều chỉnh covariates phù hợp causal structure và đo trước exposure khi mục tiêu yêu cầu; tránh mediator, collider và post-treatment variables.
- Positivity/common support là điều kiện quan trọng; không điền strata thiếu bằng rate0 hoặc extrapolate mà không nêu assumptions.
- Báo raw và adjusted results, reference weights, segment denominators, uncertainty, overlap và limitations.
- Subgroup heterogeneity có thể là insight cần giữ lại, không phải thứ luôn phải gộp thành một số.
- Recommendation phải phù hợp estimand, evidence, cost, guardrails và target population.

Trước khi xếp hạng hai nhóm, hãy tự hỏi: **“Tỷ lệ tổng khác nhau vì hiệu suất trong từng phân khúc, vì cơ cấu population, hay vì cả hai; và con số tôi đang trình bày trả lời đúng câu hỏi kinh doanh nào?”**



