# Truyền đạt giới hạn và tránh khẳng định vượt quá bằng chứng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt điều dữ liệu quan sát trực tiếp, kết quả tính toán, mối liên hệ, kết luận nhân quả và dự báo.
2. Chọn ngôn ngữ tương ứng với mức bằng chứng, tránh biến tương quan thành nguyên nhân hoặc biến kết quả chưa rõ thành “không có tác động”.
3. Trình bày estimate cùng denominator, đơn vị, khoảng thời gian và uncertainty.
4. Giải thích đúng confidence interval, credible interval, prediction interval, p-value và statistical power ở mức cần thiết cho người ra quyết định.
5. Nhận diện giới hạn do sampling, confounding, selection, missingness, measurement, maturity, multiple testing và model assumptions.
6. Phân biệt statistical significance với practical/business significance.
7. Trình bày subgroup findings mà không phóng đại kết quả hoặc bỏ qua multiple comparisons.
8. Giải thích population nào được dữ liệu đại diện và khi nào kết quả không thể generalize.
9. Truyền đạt model uncertainty, forecast range, drift và điều kiện sử dụng.
10. Viết claim-evidence ledger, limitations statement và recommendation có điều kiện.
11. Dùng Python hoặc R để tính estimate/interval và tạo thông tin kiểm chứng được.
12. Bảo vệ privacy khi báo cáo nhóm nhỏ hoặc chia sẻ kết quả phân tích.

Bài thuộc chương **Trách nhiệm với dữ liệu** của dịch vụ **DATA_ANALYTICS**. Dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Một kết quả phân tích chỉ hữu ích khi người nghe hiểu **điều gì đã được chứng minh, điều gì còn chưa rõ, kết quả áp dụng cho ai và quyết định nào phù hợp với bằng chứng hiện có**.

> **Nguyên tắc:** Mức độ chắc chắn trong câu chữ không được vượt quá mức độ chắc chắn của thiết kế, dữ liệu và phương pháp.

**Dữ liệu trong bài:** Các số liệu, bảng và tình huống là fixture giả định phục vụ học tập; không có PRACTICE_CONTEXT bổ sung và SPECIAL_NOTE được giao là rỗng. Không coi ví dụ là kết quả thật của doanh nghiệp.

## 1. Bằng chứng quyết định cách diễn đạt

### 1.1. Năm loại phát biểu cần tách biệt

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Observation** | Điều trực tiếp thấy trong dữ liệu đã xác định | CR ghi nhận 23,2% ở P0 và 17,4% ở P1 |
| **Derived result** | Kết quả tính từ observation theo công thức | Chênh lệch CR là −5,8 điểm phần trăm |
| **Association** | Hai biến thay đổi cùng nhau trong population quan sát | Paid share cao hơn ở kỳ có CR thấp hơn |
| **Causal conclusion** | Thay đổi X làm thay đổi Y so với counterfactual | Một randomized experiment ước lượng tác động của treatment |
| **Prediction** | Ước lượng outcome chưa quan sát trong tương lai/đối tượng mới | Forecast bookings tuần tới kèm prediction interval |

Một observation có thể đúng mà interpretation vẫn sai. Một association có thể mạnh nhưng không xác định nguyên nhân. Một forecast có thể hữu ích nhưng không phải lời hứa chắc chắn.

### 1.2. Thang mức độ bằng chứng

1. **Observed:** đã xác định nguồn, population, period và metric; số liệu mô tả trực tiếp.
2. **Calculated:** công thức và phép tính đã được kiểm tra; assumptions tính toán được nêu.
3. **Associated:** mối liên hệ được ước lượng, có điều chỉnh/uncertainty phù hợp.
4. **Causally identified:** thiết kế và assumptions nhận dạng hỗ trợ kết luận nhân quả cho một estimand/population cụ thể.
5. **Predicted:** model dự báo outcome; cần backtest, calibration và uncertainty.

Không phải mọi bài phân tích đều cần đạt tầng 4. Descriptive analysis có thể trả lời rất tốt câu hỏi “điều gì đã xảy ra?”. Sai lầm là dùng câu trả lời mô tả để khẳng định “điều gì đã gây ra nó?”.

### 1.3. Claim-evidence ledger

Trước khi viết executive summary, lập bảng:

| Claim | Evidence | Status | Limitation |
| --- | --- | --- | --- |
| CR giảm giữa P0 và P1 | Numerator/denominator cùng định nghĩa, hai kỳ đã chốt | OBSERVED + CALCULATED | Mô tả thay đổi, chưa xác định nguyên nhân |
| Paid share tăng | Sessions theo channel tại thời điểm session start | OBSERVED | Phụ thuộc attribution/taxonomy |
| Mix đóng góp vào CR change | Decomposition theo rates/shares được chọn | DERIVED | Phân bổ số học, không phải causal effect |
| Campaign làm giảm intent | Cohort quality hoặc experiment/holdout | HYPOTHESIS nếu chưa kiểm tra | Có thể có product, tracking hoặc seasonality |
| CR tuần tới sẽ giảm | Forecast model và backtest | PREDICTION | Phụ thuộc model, data freshness và future conditions |

Status nên được ghi ngay trong working notes. Không đợi đến lúc viết slide mới phân biệt fact và hypothesis.

## 2. Từ câu chữ quá mạnh sang câu chữ có trách nhiệm

### 2.1. Các cặp diễn đạt

| Tránh viết | Nên viết |
| --- | --- |
| “Campaign gây ra conversion giảm.” | “CR giảm trong kỳ Paid share tăng; dữ liệu hiện tại chưa xác định campaign là nguyên nhân.” |
| “Treatment không có tác động.” | “Estimate chưa đủ chính xác để phân biệt effect bằng 0 với các effect nằm trong khoảng uncertainty.” |
| “Model chứng minh khách sẽ churn.” | “Model ước lượng xác suất churn; đây là dự báo cần được đánh giá calibration và dùng theo ngưỡng đã chọn.” |
| “Segment A tốt hơn segment B.” | “Metric X cao hơn trong mẫu quan sát; cần xem denominator, uncertainty và khác biệt về population.” |
| “Doanh thu chắc chắn tăng 12%.” | “Forecast trung tâm tăng 12%; prediction interval và assumptions được nêu kèm.” |
| “Không có khác biệt.” | “Chưa phát hiện bằng chứng đủ mạnh về khác biệt theo thiết kế và precision hiện tại.” |
| “AI xác nhận query đúng.” | “Query đã được đối soát với contract, golden fixture và các test đã liệt kê.” |

### 2.2. Từ ngữ theo mức bằng chứng

| Khi có... | Có thể dùng | Tránh dùng |
| --- | --- | --- |
| Descriptive data | ghi nhận, quan sát, tăng/giảm trong kỳ | gây ra, dẫn đến |
| Observational association | liên quan, đi cùng, có tương quan | tác động, hiệu quả nhân quả |
| Experiment hợp lệ | ước lượng tác động của treatment trong population thử nghiệm | chắc chắn áp dụng cho mọi người dùng |
| Forecast | dự báo, khoảng dự báo, theo giả định | chắc chắn, đảm bảo |
| Evidence chưa đủ | chưa xác định, chưa đủ precision, cần kiểm tra | không có tác động, không quan trọng |

“Có liên quan” cũng cần thận trọng: nếu chỉ có hai aggregate points, hãy nói “cùng xuất hiện trong hai kỳ” thay vì khẳng định có một association ổn định.

### 2.3. Không biến tỷ lệ thành nguyên nhân

Fixture độc lập:

| Period | Sessions | Bookings | CR |
| --- | ---: | ---: | ---: |
| P0 | 10.000 | 2.320 | 23,2% |
| P1 | 10.000 | 1.740 | 17,4% |

Từ fixture:

- CR thay đổi **−5,8 điểm phần trăm (pp)**.
- Relative change là \((17,4-23,2)/23,2=-25\%\).
- Bookings giảm 580 trong khi sessions giữ nguyên.

Đây là các kết quả mô tả. Chỉ hai kỳ không đủ chứng minh vì sao CR giảm, liệu xu hướng có tiếp tục hay một campaign/product change là nguyên nhân. Cần kiểm tra source, mix, funnel, seasonality, release và thiết kế causal phù hợp.

## 3. Trình bày estimate và uncertainty

### 3.1. Đừng báo point estimate một mình

Một estimate nên đi kèm tối thiểu:

- Metric và định nghĩa.
- Population và unit of analysis.
- Numerator/denominator hoặc sample size.
- Estimate và đơn vị.
- Period, timezone và outcome window.
- Interval hoặc cách mô tả uncertainty phù hợp.
- Data status: mature/provisional, missingness và source version.
- Những assumptions có thể làm thay đổi kết luận.

Ví dụ:

> “CR của eligible sessions trong tuần 02–08/11 là 18,0% (900/5.000 sessions); cohort đã mature theo cửa sổ 7 ngày. Đây là mô tả của population đo được, không phải ước lượng tác động của một campaign.”

### 3.2. Confidence interval

Trong cách diễn giải frequentist, confidence interval 95% là một thủ tục mà nếu lặp lại việc lấy mẫu và tính khoảng theo cùng quy trình rất nhiều lần, khoảng 95% trong số đó sẽ bao phủ parameter cố định. Với một khoảng cụ thể, không nên diễn giải thành “xác suất 95% parameter nằm trong khoảng” nếu đang dùng frequentist CI.

CI rộng cho thấy estimate chưa chính xác. CI hẹp cho thấy sampling uncertainty thấp hơn theo mô hình, nhưng không loại bỏ bias do measurement error, confounding, selection hoặc sai định nghĩa.

### 3.3. Credible interval

Trong Bayesian analysis, credible interval 95% có thể được diễn giải là 95% posterior probability của parameter nằm trong khoảng, **với model và prior đã chọn**. Đây là khái niệm khác với frequentist confidence interval. Khi báo cáo, nêu rõ phương pháp và prior assumptions quan trọng.

### 3.4. Prediction interval

Confidence/credible interval cho parameter hoặc expected mean khác với **prediction interval** cho một future observation hoặc future aggregate. Prediction interval thường rộng hơn vì bao gồm cả uncertainty về giá trị tương lai, không chỉ uncertainty của mean/parameter.

Ví dụ:

- CI của mean bookings tuần tới dưới model.
- Prediction interval của số bookings thực tế tuần tới.

Nếu câu hỏi là “tuần tới có thể nhận bao nhiêu bookings?”, prediction interval thường phù hợp hơn. Nếu câu hỏi là “mean demand dài hạn ước lượng bao nhiêu?”, interval cho expected mean có thể phù hợp.

### 3.5. P-value không phải xác suất giả thuyết đúng

P-value là xác suất, **giả sử null hypothesis và các assumptions của test đúng**, quan sát được statistic ít nhất cực đoan như statistic đã thấy. Nó không phải:

- Xác suất null hypothesis đúng.
- Xác suất kết quả do ngẫu nhiên theo nghĩa đời thường.
- Kích thước effect.
- Mức độ quan trọng về kinh doanh.
- Bằng chứng nhân quả nếu thiết kế không nhận dạng causal effect.

Không viết “p=0,04 nghĩa là 96% chắc chắn có tác động”. Hãy báo estimate, interval, test design, sample size và ý nghĩa thực tiễn.

### 3.6. Statistical significance và practical significance

Một effect rất nhỏ có thể có p-value thấp khi sample cực lớn. Một effect quan trọng có thể có interval rộng khi sample nhỏ.

Trước khi phân tích, nên xác định:

- Minimum practically important effect (MPE/MDE theo mục tiêu).
- Chi phí và lợi ích của thay đổi.
- Guardrails như cancellation, refund, latency hoặc complaint.
- Risk tolerance và reversibility của quyết định.

“Có ý nghĩa thống kê” không tự động có nghĩa “nên triển khai”. “Không significant” cũng không tự động có nghĩa “không có giá trị”.

## 4. Ví dụ A/B: báo cáo kết quả chưa đủ precision

### 4.1. Fixture

Một thử nghiệm độc lập, randomize theo user, có outcome activated trong 7 ngày:

| Arm | Users assigned | Activated trong 7 ngày |
| --- | ---: | ---: |
| Control | 5.000 | 900 |
| Treatment | 5.000 | 930 |

Tỷ lệ:

- Control: \(900/5000=18,0\%\).
- Treatment: \(930/5000=18,6\%\).
- ITT point estimate: **+0,6 pp**.

SE xấp xỉ cho chênh lệch hai tỷ lệ độc lập:

\[
SE=\sqrt{\frac{p_C(1-p_C)}{n_C}+
          \frac{p_T(1-p_T)}{n_T}}
\approx0,773\text{ pp}.
\]

Wald CI95%:

\[
0,6\pm1,96(0,773)
\approx[-0,92;\ 2,12]\text{ pp}.
\]

Đây là minh họa xấp xỉ Wald; phân tích chính thức có thể chọn interval/method khác phù hợp design và estimand.

### 4.2. Cách kết luận

CI chứa 0. Vì vậy, dữ liệu chưa đủ để kết luận treatment tạo uplift dương theo ngưỡng suy luận đã chọn. Khoảng này vẫn tương thích với một effect âm nhỏ và một effect dương lớn hơn.

Không được viết:

- “Treatment chắc chắn tăng activation 0,6 pp.”
- “Treatment không có tác động.”
- “Thử nghiệm thất bại.”

Có thể viết:

> “ITT estimate là +0,6 pp; CI95% xấp xỉ [−0,92; +2,12] pp. Khoảng ước lượng bao gồm 0 nên chưa xác định được uplift dương. Cần cân nhắc precision so với MPE và kiểm tra design/guardrails trước quyết định.”

### 4.3. Điều kiện để cách diễn giải có ý nghĩa

Trước khi dùng kết quả causal, cần xác minh:

1. Randomization và assignment log đúng.
2. Không có Sample Ratio Mismatch chưa giải thích.
3. Đơn vị randomize/analysis phù hợp (user trong fixture).
4. Treatment/control không bị contamination hoặc interference đáng kể.
5. Eligibility, exposure và outcome measurement nhất quán.
6. Cohort đã đủ 7 ngày follow-up và ingestion buffer.
7. Missing outcome và attrition được kiểm tra theo arm.
8. Primary metric, stopping rule và multiple testing đã được định trước.

Nếu các điều kiện không đạt, interval không tự sửa được bias của experiment.

## 5. Những giới hạn thường bị bỏ sót

### 5.1. Sampling và representativeness

Một dataset lớn không đồng nghĩa đại diện. Dữ liệu có thể chỉ bao gồm:

- Người dùng active hoặc có event tracking đầy đủ.
- Khách đã hoàn tất checkout.
- Một thị trường, app version hoặc thiết bị.
- Người trả lời survey.
- Người còn ở lại đến cuối kỳ.

Ghi rõ target population, observed sample, inclusion/exclusion và cách lấy mẫu. Nếu kết quả từ người trả lời survey, không mặc định áp dụng cho người không phản hồi.

### 5.2. Confounding và selection bias

Trong observational analysis, biến thứ ba có thể ảnh hưởng cả exposure và outcome. Ví dụ, khách có intent cao có thể tự chọn channel/campaign và cũng có khả năng booking cao hơn. So sánh conversion theo channel không tự tách được effect của channel khỏi intent, device, market, seasonality hoặc targeting.

Selection cũng có thể phát sinh khi chỉ phân tích người đã click, đã expose hoặc còn active sau treatment. Conditioning trên biến xảy ra sau exposure có thể tạo bias.

Nêu các confounders đã đo, chưa đo, assumptions của adjustment và lý do chọn design. Regression adjustment không bảo đảm loại bỏ unobserved confounding.

### 5.3. Missingness và censoring

Phân biệt:

- Missing do ingest/logging.
- Field không áp dụng.
- Unknown category.
- Outcome chưa mature.
- User bị censor vì kết thúc quan sát.

Không thay NULL bằng0 nếu chưa biết ý nghĩa. Nếu cancellation được đo trong 30 ngày, cohort mới 10 ngày tuổi chưa thể được so như cohort đã mature. Báo tỷ lệ missing theo arm/segment/time và phân tích sensitivity khi cần.

### 5.4. Measurement và attribution

Một thay đổi trong event schema, identity stitching, attribution window, status mapping hoặc currency conversion có thể tạo metric shift mà hành vi thực không đổi.

Nêu:

- Metric definition/version.
- Source tables/events và completeness.
- Attribution rule.
- Currency/unit và timezone.
- Backfill/restatement policy.
- Các nguồn đo độc lập đã đối chiếu.

Nếu measurement chưa được xác minh, hãy gắn nhãn provisional và tránh diễn giải như thay đổi hành vi.

### 5.5. Multiple comparisons và subgroup analysis

Khi thử nhiều metrics, segments, windows hoặc model specifications, xác suất tìm thấy một kết quả “significant” do chance tăng lên. Subgroup nhỏ thường có interval rộng và estimates không ổn định.

Để giảm overclaim:

- Xác định primary metric/hypothesis trước.
- Phân biệt confirmatory với exploratory analysis.
- Báo số lượng comparisons hoặc phương pháp điều chỉnh phù hợp.
- Báo denominator và interval của từng subgroup.
- Tránh kết luận subgroup winner chỉ từ point estimate.
- Xác nhận findings trên sample/period độc lập nếu có thể.

### 5.6. Generalizability và external validity

Kết quả A/B trong một thị trường, mùa vụ, kênh acquisition hoặc nhóm thiết bị không tự động áp dụng ở nhóm khác. Nêu population, thời gian, product version, market và điều kiện vận hành. Nếu muốn mở rộng, cân nhắc replication hoặc rollout theo giai đoạn với monitoring.

### 5.7. Model limitations

Với regression, classification, clustering và forecasting, báo:

- Target/population và thời điểm dự báo.
- Train/validation/test split và leakage checks.
- Performance metric, baseline và calibration.
- Prediction interval hoặc uncertainty phù hợp.
- Drift, missing inputs và conditions khiến model không còn đáng tin.
- Nhóm/segment model hoạt động kém.
- Model version và ngày đánh giá gần nhất.

Một model có AUC cao vẫn có thể calibration kém, tạo false positives tốn kém hoặc hoạt động kém ở nhóm nhỏ. Clusters là cấu trúc trong feature space, không phải sự thật cố định về con người.

### 5.8. Privacy và small cells

Kết quả tổng hợp vẫn có thể tiết lộ cá nhân nếu nhóm quá nhỏ hoặc kết hợp nhiều filters. Trước khi chia sẻ:

- Áp dụng minimum cell size theo policy.
- Gộp hoặc ẩn nhóm nhỏ khi cần.
- Không xuất raw identifiers nếu không có lý do và quyền phù hợp.
- Cẩn trọng với differencing giữa nhiều bảng/phiên bản dashboard.
- Tuân thủ access controls, retention và purpose limitation.

Không tự đặt một ngưỡng cell size chung cho mọi dữ liệu; policy phụ thuộc sensitivity, khả năng tái nhận dạng và bối cảnh sử dụng.

## 6. Truyền đạt giới hạn theo người nghe

### 6.1. Một cấu trúc báo cáo ngắn

Một summary có thể đi theo thứ tự:

1. **Decision question:** người nghe cần quyết định điều gì?
2. **Finding:** metric, estimate, population, period và denominator.
3. **Uncertainty:** interval, precision hoặc forecast range.
4. **Evidence level:** descriptive, association, causal hay prediction.
5. **Limitations:** 1–3 giới hạn có thể làm thay đổi quyết định.
6. **Action:** hành động phù hợp với mức bằng chứng.
7. **Next check:** owner, dữ liệu cần bổ sung và thời điểm review.

Đưa phát hiện chính lên đầu, nhưng đừng bỏ uncertainty xuống footnote khó nhìn.

### 6.2. Cùng một kết quả, ba cách trình bày

Giả sử A/B fixture ở mục 4 có ITT +0,6 pp và CI95% [−0,92; +2,12] pp.

**Cho lãnh đạo**

> “Ước lượng uplift activation là +0,6 pp, nhưng interval còn bao gồm cả effect âm và dương. Chưa đủ precision để xác nhận uplift có ý nghĩa kinh doanh; đề xuất giữ rollout ở mức kiểm soát và đánh giá lại theo MPE cùng guardrails.”

**Cho Product/Growth**

> “Control 18,0% (900/5.000), treatment 18,6% (930/5.000); ITT +0,6 pp, Wald CI95% xấp xỉ [−0,92; +2,12] pp. Hãy kiểm tra SRM, exposure, cohort maturity và cancellation/complaint guardrails trước khi diễn giải.”

**Cho Data/Analytics**

> “Difference in proportions = 0,006; SE Wald ≈0,00773; CI95% ≈[−0,0092; 0,0212]. Cần xác nhận user-level assignment, ITT population, missingness by arm, multiplicity plan và interval method trước khi khóa kết luận.”

Mỗi bản giữ cùng evidence. Khác nhau ở lượng kỹ thuật, không phải mức chắc chắn.

### 6.3. Bảng claim-evidence-limitation-action

| Claim | Evidence | Limitation | Action |
| --- | --- | --- | --- |
| CR giảm 5,8 pp | 2 kỳ cùng metric definition, 10.000 sessions/kỳ | Chưa xác định causal driver | Audit tracking và funnel |
| Paid share tăng | Channel mix 30% lên 60% | Attribution có thể thay đổi | Đối chiếu raw source/spend |
| A/B uplift estimate +0,6 pp | 5.000 users/arm | CI chứa0 | Đánh giá MPE, power và guardrails |
| Forecast bookings tăng | Model/backtest và prediction interval | Nhạy với seasonality và campaign | Theo dõi actual vs forecast |

Không cần đưa mọi limitation vào headline. Chọn những giới hạn có khả năng đổi quyết định hoặc mức tin tưởng.

### 6.4. Viết limitations statement có ích

Một limitation tốt nói rõ:

- **What:** giới hạn cụ thể là gì?
- **Why it matters:** nó có thể làm thay đổi estimate/claim ra sao?
- **Scope:** nhóm, thời gian hoặc metric nào bị ảnh hưởng?
- **Mitigation:** đã kiểm tra/giảm thiểu thế nào?
- **Residual risk:** điều gì vẫn chưa giải quyết?

Ví dụ:

> “Phân tích dùng attribution channel tại session start và hai kỳ tổng hợp. Nếu mapping thay đổi giữa kỳ, channel share có thể dịch chuyển mà không phản ánh thay đổi nguồn traffic thực. Nhóm đang đối chiếu raw UTM và mapping version; cho đến khi hoàn tất, decomposition chỉ được dùng như mô tả số học.”

Tránh câu chung chung như “kết quả có thể có sai số” mà không nói sai số nào, tác động gì và bước tiếp theo ra sao.

### 6.5. Nêu uncertainty mà không làm người nghe mất phương hướng

- Dùng đơn vị quen thuộc: pp cho rate difference, %, VND cho amount.
- Ghi cả absolute và relative change khi cả hai có ích; đừng chỉ dùng relative change làm effect có vẻ lớn.
- Nêu sample size/denominator bên cạnh tỷ lệ.
- Dùng khoảng và range dễ đọc; giữ full precision trong artifact kỹ thuật.
- Nêu uncertainty nào được interval phản ánh và uncertainty nào chưa được phản ánh.
- Đặt cảnh báo quan trọng gần claim liên quan.

Không cần liệt kê mọi giả định thống kê trong slide lãnh đạo, nhưng phải lưu technical appendix đủ để reviewer tái lập.

## 7. Trình bày chart không tạo ảo giác chắc chắn

### 7.1. Chọn visual theo câu hỏi

| Câu hỏi | Visual phù hợp | Điều cần hiển thị |
| --- | --- | --- |
| Metric thay đổi theo thời gian? | Line chart | Period, denominator, missing/incomplete periods |
| Hai nhóm khác nhau bao nhiêu? | Dot/interval plot | Point estimate, interval, n mỗi nhóm |
| Composition đổi ra sao? | 100% stacked bar hoặc share plot | Denominator và category definition |
| Estimate nào còn uncertain? | Forest plot | Common scale, estimate và interval |
| Forecast và actual? | Time series với prediction band | Forecast origin, horizon, interval, actuals |
| Phân phối có lệch/outliers? | Histogram/box/ECDF | Unit, n và transformation |

### 7.2. Tránh chart làm phóng đại

- Không cắt trục y của bar chart để làm chênh lệch nhỏ trông rất lớn.
- Không dùng dual axes khiến hai series có vẻ tương quan.
- Không ẩn denominator hoặc nhóm nhỏ.
- Không dùng màu sắc duy nhất để truyền đạt status.
- Không nối qua các khoảng thời gian thiếu dữ liệu như thể continuous.
- Không vẽ point estimate mà giấu interval khi uncertainty quan trọng.
- Không dùng nhiều chữ số thập phân tạo cảm giác precision giả.
- Không chọn scale/segment sau khi nhìn kết quả chỉ để câu chuyện đẹp hơn.

### 7.3. Hiển thị interval đúng

Với interval plot:

- Ghi rõ loại interval: CI, credible interval hay prediction interval.
- Ghi confidence/credible level và method.
- Dùng cùng scale cho các nhóm so sánh.
- Không suy diễn “CI không chồng lấn” là phép kiểm định tổng quát cho mọi tình huống.
- Không suy diễn CI chứa0 nghĩa effect chắc chắn bằng0.

Nếu interval quá rộng, đó là một kết quả cần báo: dữ liệu hiện tại chưa đủ precision cho quyết định mong muốn.

### 7.4. Footnote cho chart

Footnote tối thiểu nên nêu:

- Metric definition/version.
- Population và grain.
- Period/timezone.
- Numerator/denominator hoặc sample size.
- Status maturity và exclusions.
- Interval method nếu có.
- Source/snapshot và ngày cập nhật.

Footnote không thay thế headline chính xác; nó bổ sung khả năng kiểm chứng.

## 8. Thực hành Python: estimate, interval và câu chữ

Các ví dụ dùng **Python 3, NumPy và pandas**. Chạy trong cùng một session. Code minh họa phép tính Wald cho hai tỷ lệ độc lập; đây không phải lựa chọn interval phù hợp cho mọi design hoặc sample size và chưa được thực thi trong quy trình soạn bài.

### 8.1. Tính tỷ lệ và chênh lệch

~~~python
import numpy as np
import pandas as pd

control_n = 5000
control_success = 900
treatment_n = 5000
treatment_success = 930

p_c = control_success / control_n
p_t = treatment_success / treatment_n
diff = p_t - p_c

se = np.sqrt(
    p_c * (1 - p_c) / control_n
    + p_t * (1 - p_t) / treatment_n
)
z = 1.96
ci_low = diff - z * se
ci_high = diff + z * se

summary = pd.DataFrame([
    ("Control", control_success, control_n, p_c),
    ("Treatment", treatment_success, treatment_n, p_t),
], columns=["arm", "successes", "users", "rate"])

print(summary)
print({
    "absolute_difference_pp": diff * 100,
    "se_pp": se * 100,
    "wald_ci95_pp": (ci_low * 100, ci_high * 100),
    "ci_contains_zero": ci_low <= 0 <= ci_high,
})

assert np.isclose(p_c, .18)
assert np.isclose(p_t, .186)
assert np.isclose(diff * 100, .6)
assert np.isclose(se * 100, .7733, atol=.001)
assert ci_low < 0 < ci_high
~~~

Kết quả xấp xỉ: Control18,0%, Treatment18,6%, difference+0,6 pp, SE0,773 pp, CI95% [−0,92; +2,12] pp. Kết luận phù hợp là **chưa xác định được uplift dương**, không phải “không có tác động”.

### 8.2. Tạo một câu report có số liệu và giới hạn

~~~python
report = (
    f"Control: {p_c:.1%} ({control_success:,}/{control_n:,}); "
    f"Treatment: {p_t:.1%} ({treatment_success:,}/{treatment_n:,}). "
    f"ITT estimate: {diff*100:+.2f} pp; "
    f"Wald CI95%: [{ci_low*100:+.2f}, {ci_high*100:+.2f}] pp. "
    "The interval includes zero; positive uplift is not established."
)
print(report)
~~~

Trong báo cáo tiếng Việt, chuyển câu chữ tương ứng và giữ đơn vị pp. Đừng chỉ copy số mà bỏ câu diễn giải uncertainty.

### 8.3. So sánh estimate với ngưỡng có ý nghĩa kinh doanh

Giả sử Product đã xác định trước minimum practically important effect là +1,0 pp:

~~~python
mpe_pp = 1.0
ci_low_pp = ci_low * 100
ci_high_pp = ci_high * 100

if ci_low_pp > mpe_pp:
    interpretation = "Evidence supports an effect above the MPE threshold."
elif ci_high_pp < mpe_pp:
    interpretation = (
        "The interval does not support an effect as large as the MPE; "
        "consider costs, smaller effects and design assumptions."
    )
else:
    interpretation = (
        "The interval overlaps the MPE threshold; "
        "the business-relevant effect remains uncertain."
    )
print(interpretation)
~~~

Với CI ở ví dụ, interval trải từ dưới0 đến trên1 pp nên chưa xác định effect có đạt MPE hay không. MPE phải được chọn dựa trên business economics và trước khi xem kết quả, không chọn lại để hợp thức hóa kết luận.

## 9. Thực hành base R: cùng một estimate, cùng một giới hạn

### 9.1. Tính difference và Wald CI

~~~r
control_n <- 5000
control_success <- 900
treatment_n <- 5000
treatment_success <- 930

p_c <- control_success/control_n
p_t <- treatment_success/treatment_n
diff <- p_t-p_c
se <- sqrt(
  p_c*(1-p_c)/control_n +
  p_t*(1-p_t)/treatment_n
)
z <- 1.96
ci <- diff+c(-1,1)*z*se

result <- data.frame(
  arm=c("Control","Treatment"),
  successes=c(control_success,treatment_success),
  users=c(control_n,treatment_n),
  rate=c(p_c,p_t)
)
print(result)
print(c(
  difference_pp=100*diff,
  se_pp=100*se,
  ci_low_pp=100*ci[1],
  ci_high_pp=100*ci[2]
))
stopifnot(
  abs(p_c-.18)<1e-12,
  abs(p_t-.186)<1e-12,
  abs(100*diff-.6)<1e-12,
  ci[1]<0,
  ci[2]>0
)
~~~

### 9.2. Viết interpretation theo rule

~~~r
mpe_pp <- 1.0
ci_pp <- 100*ci

if (ci_pp[1] > mpe_pp) {
  interpretation <- "Evidence supports an effect above the MPE."
} else if (ci_pp[2] < mpe_pp) {
  interpretation <- paste(
    "The interval does not support an effect as large as MPE;",
    "consider smaller effects and assumptions."
  )
} else {
  interpretation <- paste(
    "The interval overlaps the MPE threshold;",
    "the business-relevant effect remains uncertain."
  )
}
print(interpretation)
~~~

Hai ngôn ngữ cho cùng point estimate và interval khi dùng cùng công thức/inputs. Sự nhất quán này là một kiểm tra tái lập, không thay thế việc xác minh randomization, independence, maturity và missingness.

## 10. Từ evidence đến recommendation có điều kiện

### 10.1. Một recommendation phải trả lời bốn câu hỏi

1. **What do we know?** Estimate và evidence status là gì?
2. **What remains uncertain?** Những giới hạn nào có thể đổi quyết định?
3. **What is the downside?** Chi phí, rủi ro và guardrails nào quan trọng?
4. **What should happen next?** Hành động nào tương xứng với bằng chứng và có thể đảo ngược?

Không cần chờ certainty tuyệt đối mới hành động. Nhưng nếu uncertainty lớn, hành động nên có phạm vi kiểm soát, guardrails và trigger để dừng/mở rộng.

### 10.2. Ghép mức bằng chứng với loại quyết định

| Evidence | Quyết định phù hợp |
| --- | --- |
| Descriptive pattern | Điều tra nguyên nhân, kiểm tra dữ liệu, theo dõi |
| Observational association | Thiết kế test/holdout, kiểm tra confounders, đánh giá tính khả thi |
| Causal evidence trong một population | Quyết định rollout có giới hạn, kiểm tra guardrails và external validity |
| Forecast với backtest/interval | Lập kế hoạch theo range, contingency và cập nhật forecast |
| Evidence yếu hoặc mâu thuẫn | Thu thập thêm dữ liệu, cải thiện measurement, giữ quyết định reversible |

Một phân tích mô tả có thể hỗ trợ ưu tiên điều tra; nó không tự cấp quyền kết luận campaign gây ra outcome.

### 10.3. Decision table cho thử nghiệm

Trước khi nhìn kết quả, chốt:

- Primary metric và estimand.
- MPE hoặc threshold kinh doanh.
- Guardrails và mức rủi ro tối đa.
- Sample size/power hoặc precision target.
- Stopping rule và multiplicity plan.
- Rollout scope, rollback trigger và monitoring owner.

Ví dụ logic:

| Kết quả | Hành động có thể cân nhắc |
| --- | --- |
| CI nằm hoàn toàn trên MPE, guardrails đạt | Cân nhắc mở rộng theo rollout plan, tiếp tục monitor |
| CI chứa cả effect âm và effect trên MPE | Chưa kết luận; cân nhắc thêm sample/test hoặc quyết định theo expected utility |
| CI loại trừ effect đủ lớn để bù chi phí | Không mở rộng vì kỳ vọng business case không đạt |
| Guardrail xấu vượt ngưỡng | Dừng/rollback theo protocol dù primary metric tốt |
| Design/measurement gate fail | Không dùng estimate để quyết định causal |

Đây là khung minh họa, không phải quy tắc tự động. Quyết định phụ thuộc cost, benefit, risk, reversibility và người chịu trách nhiệm.

### 10.4. Đừng dùng “more data” như câu trả lời mặc định

Thêm sample có thể giảm sampling uncertainty, nhưng không sửa:

- Metric definition sai.
- Selection bias hoặc confounding không được xử lý.
- Tracking thiếu theo một arm.
- Population không phù hợp.
- Model misspecification.
- Privacy/access problem.

Trước khi yêu cầu thêm dữ liệu, xác định uncertainty đến từ đâu. Nếu vấn đề là measurement, hãy sửa measurement trước.

## 11. Mẫu câu và cấu trúc báo cáo

### 11.1. Mẫu headline

**Descriptive**

> “CR của [population] thay đổi từ [baseline] lên/xuống [current], chênh [absolute delta] pp trong [period]; chưa xác định nguyên nhân.”

**Association**

> “[Exposure/segment] có metric [higher/lower] trong mẫu quan sát; kết quả chưa tách được ảnh hưởng của [key confounders/selection].”

**Experiment**

> “ITT estimate là [effect] [unit], interval [level/method] là [lower, upper]; kết luận [what is/is not established] trong [eligible population].”

**Forecast**

> “Model dự báo [outcome] trong [horizon] với central estimate [value] và prediction interval [range], theo [assumptions]; cần cập nhật khi [trigger].”

### 11.2. Mẫu limitations statement

~~~text
Scope:
Population/period/unit:
Data status and source:
Main estimate and uncertainty:
Evidence type:
Important limitations:
What the result does not establish:
Mitigations/checks completed:
Residual risk:
Recommended next check:
Owner and review date:
~~~

### 11.3. Mẫu decision memo ngắn

~~~text
Decision:
Finding:
Evidence level:
Uncertainty:
Limitations that could change the decision:
Options and trade-offs:
Recommended reversible action:
Guardrails / rollback trigger:
Owner:
Review date:
~~~

### 11.4. Ví dụ memo cho A/B fixture

> **Decision:** Có mở rollout cho toàn bộ users không?  
> **Finding:** Activation 7 ngày là 18,0% ở control và 18,6% ở treatment; ITT estimate +0,6 pp.  
> **Uncertainty:** Wald CI95% xấp xỉ [−0,92; +2,12] pp, bao gồm 0 và MPE +1,0 pp.  
> **Evidence:** A/B fixture với 5.000 users mỗi arm; causal interpretation chỉ hợp lệ nếu assignment, measurement, maturity và analysis plan đạt.  
> **Limitation:** Chưa có đủ precision để xác nhận uplift dương hoặc vượt MPE; cần xem guardrails và cost.  
> **Action:** Giữ rollout trong phạm vi kiểm soát, xác minh experiment diagnostics và quyết định sample/next test theo precision target.  
> **Owner/review:** Product và Analytics xác nhận diagnostics trước mốc review đã thống nhất.

### 11.5. Ví dụ memo cho observational channel analysis

> “CR giảm 5,8 pp giữa P0 và P1 trong hai kỳ có cùng 10.000 sessions. Paid share tăng cùng thời điểm, nhưng dữ liệu tổng hợp chưa xác định campaign là nguyên nhân. Decomposition có thể mô tả phần thay đổi gắn với mix theo convention, không phải causal attribution. Data Engineering cần đối chiếu source/mapping; Growth kiểm tra spend, audience và downstream quality; Product kiểm tra funnel/release. Chưa điều chỉnh ngân sách cho đến khi có bằng chứng incrementality và unit economics.”

### 11.6. Tách conclusion khỏi hypothesis

Một báo cáo có thể dùng hai khối:

**Kết luận được dữ liệu hỗ trợ**

- CR giảm 5,8 pp theo metric contract.
- Paid share tăng 30 pp trong cùng hai kỳ.
- Các kết quả mô tả được tính từ numerator/denominator đã nêu.

**Giả thuyết cần kiểm tra**

- Campaign targeting thay đổi intent.
- Attribution mapping thay đổi.
- Product friction làm giảm conversion.

Ghi rõ bằng chứng nào có thể hỗ trợ hoặc bác bỏ từng giả thuyết. Không đưa hypothesis vào phần conclusion chỉ vì nó là câu chuyện dễ kể nhất.

## 12. Review checklist trước khi chia sẻ kết quả

### 12.1. Evidence và wording

- [ ] Claim là observation, derived result, association, causal conclusion hay prediction?
- [ ] Câu chữ có mạnh hơn evidence không?
- [ ] Metric definition, population, grain, period và unit đã rõ?
- [ ] Numerator/denominator hoặc sample size có thể truy vết?
- [ ] Estimate có uncertainty phù hợp?
- [ ] CI/credible interval/prediction interval được gọi đúng tên và diễn giải đúng?
- [ ] Statistical significance không bị dùng thay practical significance?
- [ ] Hypothesis và unknown được gắn nhãn riêng?

### 12.2. Data và design

- [ ] Source, schema, measurement và attribution được xác minh?
- [ ] Missingness, selection, confounding và censoring đã được xem xét?
- [ ] Cohort/outcome đã mature?
- [ ] Randomization/SRM/contamination đã kiểm tra nếu là experiment?
- [ ] Multiple comparisons và subgroup exploration đã nêu?
- [ ] Model split, leakage, calibration, drift và baseline đã đánh giá?
- [ ] External validity và population boundaries được ghi?

### 12.3. Communication, privacy và decision

- [ ] Chart không cắt trục hoặc che denominator/uncertainty?
- [ ] Footnote có period, source, n, metric version và interval method?
- [ ] Small cells và re-identification risk đã được review?
- [ ] Recommendation tương xứng với evidence và risk?
- [ ] Guardrails, rollback trigger, owner và review date rõ?
- [ ] Limitations có nói tại sao chúng quan trọng và cách giảm thiểu?

## 13. Bài tập thực hành

**Bài A–C** dùng A/B fixture ở mục 4. **Bài D–E** dùng observational P0/P1 ở mục 2.3. **Bài F–H** là tình huống độc lập về model, subgroup và communication. Không cộng dồn các tình huống phụ vào fixture chính. Khi trả lời, phân biệt **finding, uncertainty, limitation và action**.

### Bài A — Viết kết luận từ estimate

Với control 900/5.000 và treatment 930/5.000:

1. Tính rate mỗi arm.
2. Tính absolute difference theo pp.
3. Tính SE xấp xỉ và Wald CI95%.
4. CI có chứa 0 không?
5. Viết một kết luận đúng bằng chứng trong hai câu.
6. Viết một câu không được phép dùng và giải thích vì sao.
7. Nếu MPE là +1,0 pp, estimate có đủ precision để xác nhận vượt MPE không?
8. Nêu bốn experiment diagnostics cần kiểm tra trước khi dùng kết quả nhân quả.

### Bài B — Phân biệt các loại interval

1. Giải thích frequentist confidence interval 95%.
2. Giải thích Bayesian credible interval 95%.
3. Giải thích prediction interval cho bookings tuần tới.
4. Vì sao prediction interval thường rộng hơn interval cho expected mean?
5. Một CI chứa0 có chứng minh effect bằng0 không?
6. Một CI rất hẹp có loại bỏ measurement bias không?
7. P-value 0,03 có nghĩa null hypothesis chỉ có 3% khả năng đúng không?
8. Nêu thông tin cần ghi khi công bố một interval.

### Bài C — Statistical hay practical significance?

Một thử nghiệm lớn có 2 triệu users mỗi arm. Treatment tăng activation từ 20,00% lên 20,05%, p-value rất nhỏ. MPE đã xác định trước là +0,5 pp.

1. Absolute effect là bao nhiêu pp?
2. Relative lift là bao nhiêu phần trăm?
3. Vì sao p-value nhỏ không tự chứng minh business value?
4. So với MPE, effect point estimate lớn hay nhỏ?
5. Nêu chi phí/guardrails cần cân nhắc.
6. Viết kết luận không overclaim.
7. Khi nào effect nhỏ vẫn có thể đáng triển khai?
8. Vì sao không được đổi MPE sau khi xem kết quả để làm effect có vẻ có ý nghĩa?

### Bài D — Observation hay causal claim?

P0 có 10.000 sessions, 2.320 bookings, CR23,2%. P1 có 10.000 sessions, 1.740 bookings, CR17,4%. Paid share tăng từ30% lên60%.

1. Tính absolute CR change theo pp.
2. Tính relative change.
3. Viết hai observation đúng.
4. Vì sao không thể kết luận Paid campaign gây ra CR drop?
5. Nêu ba giả thuyết cạnh tranh.
6. Nêu dữ liệu/thiết kế để kiểm tra mỗi giả thuyết.
7. Viết lại câu “Paid campaign làm conversion giảm 25%”.
8. Nêu một recommendation phù hợp khi causal driver chưa rõ.

### Bài E — Viết claim-evidence ledger

Với tình huống P0/P1:

1. Viết ít nhất hai observation.
2. Viết một derived result.
3. Viết hai hypotheses.
4. Viết hai unknowns.
5. Gắn status cho từng claim.
6. Nêu evidence có thể bác bỏ mỗi hypothesis.
7. Viết headline cho CEO trong tối đa 25 từ.
8. Viết limitations statement gồm scope, risk và next check.

### Bài F — Forecast và generalization

Một model dự báo bookings tuần tới:

- Point forecast: 1.900 bookings.
- 95% prediction interval: 1.500–2.400 bookings.
- Backtest chủ yếu trên 12 tuần gần nhất, trong giai đoạn không có campaign lớn.

1. Viết forecast statement đúng.
2. Vì sao không được viết “tuần tới chắc chắn có 1.900 bookings”?
3. Nêu hai giới hạn của backtest.
4. Nếu có campaign lớn chưa từng xuất hiện trong training, cần nêu điều gì?
5. Nêu ba monitoring triggers.
6. Phân biệt interval cho expected mean với prediction interval.
7. Nêu cách truyền đạt uncertainty cho Finance.
8. Khi nào cần retrain hoặc đánh giá lại model?

### Bài G — Subgroup và privacy

Một dashboard cho thấy treatment effect theo 18 segments. Chỉ hai segments có p-value dưới0,05; một segment có 14 users. Dashboard cho phép lọc thêm city, device và plan.

1. Nêu nguy cơ multiple comparisons.
2. Vì sao segment 14 users không nên được diễn giải như winner?
3. Nêu cách phân biệt confirmatory với exploratory subgroup analysis.
4. Nêu ba cách giảm overclaim.
5. Vì sao nhiều filter có thể tạo re-identification risk?
6. Đề xuất một policy hiển thị small cells.
7. Nêu cách kiểm tra stability/replication.
8. Viết một chú thích dashboard có trách nhiệm.

### Bài H — Sửa executive memo

Memo giả định:

> “A/B test chứng minh treatment tăng activation 0,6 pp. p-value cho thấy 96% chắc chắn hiệu quả. Vì conversion tăng nên triển khai toàn bộ ngay. Model dự báo 1.900 bookings, vậy Finance có thể chốt ngân sách đúng theo số này. Hai trong 18 segments significant chứng minh hiệu quả mạnh ở nhóm đó. Nhóm nhỏ 14 users cũng có uplift cao nhất nên nên target riêng.”

1. Chỉ ra ít nhất 10 lỗi về interval, p-value, causal scope, decision hoặc privacy.
2. Viết lại kết luận A/B đúng với CI.
3. Viết lại forecast statement có prediction interval.
4. Nêu vì sao 2/18 subgroup findings cần caution.
5. Nêu rủi ro ở segment 14 users.
6. Đề xuất decision path có guardrails.
7. Viết lại memo thành 5–7 câu.
8. Nêu owner và next review evidence.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Control=900/5000=**18,0%**; treatment=930/5000=**18,6%**; difference=**+0,6 pp**. \(SE=\sqrt{.18(.82)/5000+.186(.814)/5000}\approx0,773\text{ pp}\). Wald CI95% \(0,6\pm1,96(0,773)\approx[-0,92;+2,12]\text{ pp}\), chứa0. Kết luận: “ITT estimate +0,6 pp; CI95% xấp xỉ [−0,92;+2,12] pp. Dữ liệu hiện tại chưa xác định uplift dương.” Câu sai: “Treatment chắc chắn tăng activation 0,6 pp” vì point estimate không phải certainty và interval chứa0. MPE+1 pp nằm trong interval; chưa đủ precision để xác định effect vượt MPE. Diagnostics: randomization/SRM, exposure/contamination, maturity, missingness by arm, repeated assignment, metric/guardrails, stopping/multiplicity.

**Bài B.** Frequentist CI95% là coverage của procedure qua repeated samples; không diễn giải xác suất 95% cho parameter trong interval cụ thể. Bayesian credible interval 95% là 95% posterior probability dưới model/prior. Prediction interval là range cho future observation/aggregate; bao gồm uncertainty của future outcome nên thường rộng hơn mean interval. CI chứa0 không chứng minh effect=0; chỉ cho thấy interval còn tương thích với0 theo method. CI hẹp không loại measurement bias. p=0,03 không có nghĩa null có 3% probability; nó là tail probability dưới null và assumptions. Công bố interval cần estimate, interval type/level/method, population, n/denominator, period, units, assumptions và exclusions.

**Bài C.** Absolute difference=20,05−20,00=**+0,05 pp**. Relative lift=0,05/20,00=**0,25%**. P-value nhỏ có thể do sample cực lớn; effect nhỏ hơn MPE+0,5 pp. Cân nhắc incremental activations, margin/LTV, cost, latency, cancellations, support load, fairness và implementation cost. Kết luận: “Estimate +0,05 pp, nhỏ hơn MPE+0,5 pp; dù test có p-value thấp, business value cần được đánh giá theo economics/guardrails.” Effect nhỏ có thể đáng triển khai nếu cost rất thấp, scale lớn, no harm và expected net benefit dương. Không thay MPE hậu nghiệm vì tạo threshold shopping và làm mất ý nghĩa decision rule.

**Bài D.** Absolute CR change=17,4−23,2=**−5,8 pp**. Relative change=−5,8/23,2=**−25%**. Observations: CR giảm5,8 pp; Paid share tăng30 pp trong hai kỳ. Không thể suy causal vì chỉ có aggregate observational periods, confounding, attribution/tracking và temporal changes. Hypotheses: campaign traffic intent khác; mapping/attribution đổi; product funnel friction/release; seasonality/market mix cũng có thể. Kiểm tra raw UTM/spend/audience, schema/mapping/version reconciliation, funnel logs/release/device/market, holdout/experiment. Câu đúng: “CR giảm5,8 pp (−25% tương đối) giữa P0 và P1; nguyên nhân chưa được xác định.” Recommendation: audit source/funnel và thiết kế test trước khi thay ngân sách.

**Bài E.** Observation: bookings2320→1740; CR23,2→17,4; Paid share30→60. Derived: CR delta−5,8 pp, relative−25%. Hypotheses: campaign mix/intent; tracking mapping change. Unknowns: raw source traffic có tăng thật không; release/seasonality có ảnh hưởng không. Status: OBSERVED/CALCULATED/HYPOTHESIS/UNKNOWN. Falsification: raw UTM không đổi làm yếu campaign volume hypothesis; mapping stable và raw events align làm yếu tracking hypothesis. Headline mẫu: “CR giảm5,8 pp trên10.000 sessions mỗi kỳ; Paid share tăng30 pp, nhưng nguyên nhân chưa được xác định.” Limitations: “Hai kỳ aggregate không nhận dạng causal driver; channel attribution và funnel measurement cần được đối soát. Growth/Engineering sẽ kiểm tra raw source, mapping và release logs trước review ngân sách.”

**Bài F.** Forecast statement: “Model dự báo 1.900 bookings tuần tới, với 95% prediction interval 1.500–2.400 theo backtest gần đây.” Không viết chắc chắn vì forecast là distribution/range có uncertainty. Backtest 12 tuần có sample thời gian hạn chế và không có campaign lớn; seasonality/regime change có thể chưa được đại diện. Campaign mới là out-of-distribution/structural change; nêu rõ interval có thể không bao phủ đúng nếu quan hệ đổi. Triggers: actual outside interval, input drift/campaign spend shock, error/bias vượt threshold, source delay. Mean interval mô tả expected mean; prediction interval mô tả future outcome. Finance nên lập base/upside/downside scenarios trong range và contingency. Retrain/review khi drift, performance deterioration, new regime hoặc scheduled model governance date.

**Bài G.** 18 tests làm tăng family-wise false positive risk; hai p<0,05 có thể là false discoveries. n=14 estimate/interval rất không ổn định, privacy risk và selection. Confirmatory subgroup cần pre-specified; exploratory cần label, multiplicity adjustment/replication. Giảm overclaim: primary subgroup pre-register, adjust multiplicity/FDR, report interval/n, independent validation. Filter city/device/plan có thể isolate individuals; differencing giữa dashboard views có thể lộ data. Policy: suppress/aggregate cells dưới ngưỡng do privacy owner quy định; kiểm tra combination filters và access. Stability: replication, bootstrap/temporal validation, consistency across cohorts. Chú thích: “Subgroup results are exploratory; 18 comparisons were examined. Small cells are suppressed; estimates require independent validation and should not drive individual targeting.”

**Bài H.** Lỗi: (1) “chứng minh” overclaim; (2) point estimate coi như chắc chắn; (3) bỏ CI chứa0; (4) diễn giải p-value sai thành96%; (5) bỏ design assumptions; (6) rollout toàn bộ không xét MPE/cost; (7) forecast point estimate coi là exact; (8) bỏ prediction interval; (9) 2/18 subgroup comparisons multiple testing; (10) segment14 users nhỏ, uncertainty lớn; (11) targeting riêng có privacy/fairness risk; (12) không nêu guardrails/owner. A/B: “ITT+0,6 pp; CI95% [−0,92;+2,12] pp, chưa xác định uplift dương.” Forecast: “1.900 bookings, prediction interval95% 1.500–2.400 theo recent backtest; campaign mới có thể làm model error tăng.” Subgroups là exploratory, cần adjustment/replication; n=14 không đủ cơ sở target. Memo mẫu: “A/B estimate activation +0,6 pp nhưng CI95% còn chứa0 nên chưa xác nhận uplift dương. Trước rollout, nhóm xác minh assignment, maturity, missingness và guardrails, đồng thời đối chiếu MPE/business case. Forecast trung tâm là1.900 bookings với prediction interval1.500–2.400; Finance nên lập kịch bản và cập nhật khi campaign conditions thay đổi. Hai trong18 subgroup signals là exploratory và cần kiểm soát multiple comparisons; segment14 users không được dùng để target. Product/Analytics giữ rollout kiểm soát và review sau khi diagnostics cùng guardrails đạt.” Owner: Experimentation/Analytics cho design, Product cho decision, Finance cho economics, Privacy owner cho small-cell policy.

</details>

## 14. Ghi nhớ

- **Câu chữ phải theo evidence:** observation, derived result, association, causal conclusion và prediction là các loại claim khác nhau.
- Một claim tốt nêu metric, population, grain, period, numerator/denominator và unit.
- Point estimate không phải certainty. Báo uncertainty và nói rõ interval loại nào.
- Frequentist CI, Bayesian credible interval và prediction interval không thể dùng thay thế nhau.
- P-value không phải xác suất null đúng, effect size hay business importance.
- Statistical significance không tự động là practical significance; hãy xác định MPE và guardrails trước khi xem kết quả.
- CI chứa0 không chứng minh effect bằng0; interval rộng có thể phản ánh thiếu precision.
- Observational association không tự chứng minh nguyên nhân; kiểm tra confounding, selection, measurement và temporal changes.
- Subgroup, multiple comparisons và small cells cần caution, adjustment, replication và privacy review.
- Forecast là range có điều kiện; model có thể drift hoặc gặp regime mới.
- Recommendation nên tương xứng evidence, có guardrails, rollback trigger, owner và review date.
- Limitations statement hữu ích nói rõ giới hạn, tác động, scope, mitigation và residual risk.

Trước khi chia sẻ một kết quả, hãy tự hỏi: **“Người nghe có thể phân biệt điều dữ liệu cho thấy với điều tôi suy luận, hiểu uncertainty và population áp dụng, nhận ra điều gì còn chưa biết, và đưa ra quyết định mà không cần tin vào một mức chắc chắn cao hơn bằng chứng không?”**


