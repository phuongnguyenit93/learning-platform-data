# Nhầm tương quan hoặc hệ số hồi quy với nguyên nhân

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt correlation, regression coefficient, prediction và causal effect.
2. Giải thích vì sao hai biến cùng thay đổi không chứng minh biến này gây ra biến kia.
3. Nhận diện confounding, reverse causality, simultaneity, selection bias, measurement error và omitted-variable bias.
4. Đọc hệ số hồi quy theo đúng đơn vị, population, model specification và nhóm biến đang được giữ cố định.
5. Dùng causal diagram (DAG) để xác định confounder, mediator, collider và biến sau exposure.
6. Hiểu vì sao thêm nhiều controls hoặc chọn model có fit tốt hơn không tự tạo ra causal identification.
7. Phân biệt association có điều chỉnh với causal estimate và nêu assumptions cần có.
8. Chọn thiết kế phù hợp như randomized experiment, difference-in-differences, regression discontinuity hoặc instrumental variables khi câu hỏi cần causal inference.
9. Báo estimate, uncertainty, scope và limitations mà không overclaim.
10. Tái lập một ví dụ confounding bằng Python/pandas và base R.

Bài thuộc chương **Sai lầm thường gặp** của dịch vụ **DATA_ANALYTICS**. Dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong công việc analytics, regression hữu ích để mô tả, dự báo và điều chỉnh association; muốn nói một thay đổi **gây ra** outcome cần một thiết kế và các assumptions hỗ trợ nhận dạng nhân quả.

> **Nguyên tắc:** Correlation mô tả hai biến cùng thay đổi; regression coefficient mô tả một quan hệ theo model; causal effect mô tả thay đổi outcome do một intervention so với counterfactual. Ba khái niệm này không thể dùng thay thế nhau.

**Dữ liệu trong bài:** Các bảng và con số là fixture giả định để học tập; không có PRACTICE_CONTEXT bổ sung và SPECIAL_NOTE được giao là rỗng. Ví dụ ngân sách quảng cáo và bookings là observational, không phải thử nghiệm ngẫu nhiên.

## 1. Ba câu hỏi khác nhau: correlation, regression và causation

### 1.1. Correlation

Correlation đo mức độ hai biến thay đổi cùng nhau theo một thước đo, thường là Pearson correlation cho quan hệ tuyến tính. Correlation dương nghĩa là giá trị lớn của một biến thường đi cùng giá trị lớn của biến kia trong dữ liệu đã quan sát; correlation âm biểu thị xu hướng ngược chiều.

Correlation không cho biết:

- Biến nào xảy ra trước.
- Biến nào gây ra biến kia.
- Có một biến thứ ba tác động lên cả hai hay không.
- Quan hệ có còn khi thay đổi population hoặc thời gian hay không.
- Một intervention lên X sẽ làm Y thay đổi bao nhiêu.

### 1.2. Regression coefficient

Trong hồi quy tuyến tính đơn giản:

\[
Y_i=\beta_0+\beta_1X_i+\varepsilon_i.
\]

\(\beta_1\) là mức thay đổi trung bình của giá trị dự báo \(Y\) khi \(X\) tăng một đơn vị theo mô hình. Trong hồi quy tuyến tính nhiều biến:

\[
Y_i=\beta_0+\beta_1X_i+\beta_2Z_{i1}+\cdots+\varepsilon_i,
\]

\(\beta_1\) mô tả association giữa X và Y **giữ các covariates đã đưa vào model cố định**, theo functional form đã chọn. Đây chưa phải causal effect nếu các điều kiện nhận dạng chưa được đáp ứng.

Hệ số có thể thay đổi khi:

- Thêm hoặc bỏ covariates.
- Đổi functional form, interaction hoặc transformation.
- Đổi population, time window hoặc unit of analysis.
- Xử lý missing values/outliers khác.
- Dùng fixed effects, weights hoặc standard errors khác.

Một hệ số hồi quy là kết quả có điều kiện trên model và dữ liệu; không phải một hằng số tự nhiên tách rời thiết kế.

### 1.3. Causal effect

Một câu hỏi nhân quả cần định nghĩa intervention và counterfactual. Với treatment \(T\), potential outcomes là \(Y(1)\) và \(Y(0)\): outcome của cùng một unit nếu được treatment hoặc không được treatment.

Average treatment effect (ATE) có thể viết:

\[
ATE=E[Y(1)-Y(0)].
\]

Ta không quan sát đồng thời cả hai potential outcomes cho cùng một unit. Causal design/method tìm cách ước lượng counterfactual còn thiếu bằng randomization hoặc assumptions có thể biện hộ. Regression coefficient chỉ có thể mang diễn giải nhân quả trong những điều kiện cụ thể; bản thân việc fit regression không tạo ra counterfactual.

### 1.4. Bảng phân biệt

| Khái niệm | Trả lời câu hỏi | Không tự trả lời |
| --- | --- | --- |
| Correlation | X và Y cùng thay đổi ra sao trong sample? | X gây ra Y? |
| Regression coefficient | X liên hệ với Y thế nào theo model, giữ covariates đã nêu cố định? | Hệ số có causal không? |
| Prediction | Với inputs đã biết, Y có thể là bao nhiêu? | Thay đổi X sẽ làm Y đổi bao nhiêu? |
| Causal effect | Intervention lên X/T làm Y đổi bao nhiêu so với counterfactual? | Có thể generalize sang mọi population/time? |

Một model dự báo bookings tốt có thể dùng biến tương lai hoặc proxy của outcome nếu bài toán prediction cho phép; các biến đó có thể không hợp lệ để giải thích causal effect. Prediction và causal analysis có mục tiêu khác nhau.

## 2. Ví dụ kinh doanh: quảng cáo và bookings

### 2.1. Quan sát ban đầu

Một nhóm Growth thấy những tuần chi tiêu quảng cáo cao thường có nhiều bookings. Họ chạy hồi quy đơn giản:

\[
Bookings_t=\beta_0+\beta_1AdSpend_t+\varepsilon_t.
\]

Model trả hệ số \(\hat\beta_1>0\). Nhóm kết luận: “Tăng ngân sách quảng cáo sẽ làm bookings tăng.”

Kết luận này có thể sai vì doanh nghiệp thường tăng ngân sách vào các tuần đã dự báo nhu cầu cao, ví dụ mùa du lịch hoặc giai đoạn có nhiều khách tìm kiếm. Nhu cầu nền có thể làm tăng cả spend lẫn bookings.

### 2.2. Fixture minh họa

Đơn vị là một tuần. Ad spend tính bằng **triệu VND**; bookings là số booking confirmed. Demand được phân loại thành Low/High từ tín hiệu baseline trước khi phân bổ ngân sách.

| Tuần | Baseline demand | Ad spend (triệu VND) | Bookings |
| --- | --- | ---: | ---: |
| 1 | Low | 10 | 100 |
| 2 | Low | 20 | 110 |
| 3 | Low | 10 | 105 |
| 4 | Low | 20 | 115 |
| 5 | High | 30 | 300 |
| 6 | High | 40 | 310 |
| 7 | High | 30 | 305 |
| 8 | High | 40 | 315 |

Khi gộp cả tám tuần, spend lớn thường đi cùng bookings lớn. Tuy nhiên, các tuần High demand vừa có spend cao hơn vừa có baseline bookings cao hơn. Vì thế, raw association trộn lẫn hai nguồn biến thiên:

1. Chênh lệch giữa Low-demand và High-demand weeks.
2. Chênh lệch spend trong cùng một demand stratum.

### 2.3. So sánh trong từng demand stratum

Low demand:

- Spend 10 triệu: bookings 100 và 105; trung bình 102,5.
- Spend 20 triệu: bookings 110 và 115; trung bình 112,5.
- Chênh lệch 10 triệu spend đi cùng 10 bookings trong fixture.

High demand:

- Spend 30 triệu: bookings 300 và 305; trung bình 302,5.
- Spend 40 triệu: bookings 310 và 315; trung bình 312,5.
- Chênh lệch 10 triệu spend đi cùng 10 bookings trong fixture.

Trong từng stratum, slope mô tả là **1 booking trên mỗi 1 triệu VND spend**. Khi gộp, slope OLS đơn giản là **8,2 bookings trên mỗi 1 triệu VND spend**. Phần lớn chênh lệch raw coefficient đến từ việc demand cao đi cùng cả spend cao và bookings cao.

Có thể đối chiếu phép tính OLS raw bằng các tổng centered:

- Mean spend \(\bar X=25\) triệu VND.
- Mean bookings \(\bar Y=220\).
- \(\sum (X_i-\bar X)(Y_i-\bar Y)=8.200\).
- \(\sum (X_i-\bar X)^2=1.000\).

Do đó:

\[
\hat\beta_1=\frac{8.200}{1.000}=8{,}2.
\]

Trong từng stratum, centered cross-product là100 và centered spend sum of squares là100, nên slope là1,0. Fixture được dựng để làm rõ phần association đến từ khác biệt giữa strata.

### 2.4. Đọc hệ số một cách đúng đắn

Với fixture này:

- Hệ số raw 8,2 là association tuyến tính trong tám quan sát tuần.
- Hệ số 1,0 trong từng demand stratum là within-stratum association theo các điểm minh họa.
- Không hệ số nào tự chứng minh causal effect của việc tăng spend.

Ngay cả sau khi thêm biến `baseline_demand` vào regression, hệ số còn lại chỉ là adjusted association nếu demand chưa đo đầy đủ, các tuần có serial correlation, có các thay đổi đồng thời khác hoặc model sai. Dữ liệu tám tuần cũng quá nhỏ để suy luận thống kê đáng tin cậy.

### 2.5. Điều cần hỏi trước khi khuyến nghị tăng ngân sách

- Budget được phân bổ theo forecast demand hay do analyst/executive quyết định độc lập?
- Có seasonality, holidays, pricing, inventory, competitor activity hoặc product releases cùng thay đổi không?
- Spend và bookings có được đo cùng market, attribution window và timezone không?
- Bookings có thể làm marketing tăng ngân sách ngược chiều thời gian (reverse causality) không?
- Có holdout/geographic experiment hoặc nguồn biến thiên quasi-random nào không?
- Mục tiêu là incremental bookings, incremental margin, CAC hay ROAS?

Không thể dùng hệ số hồi quy observational để tính incremental ROAS nếu chưa xác định counterfactual và chi phí/lợi nhuận phù hợp.

## 3. Cơ chế tạo ra association giả hoặc gây hiểu lầm

### 3.1. Confounding: biến thứ ba ảnh hưởng cả X và Y

Một biến U là confounder tiềm năng khi nó có quan hệ nhân quả với exposure X và outcome Y, và không phải là biến sau exposure cần giữ lại trong total effect. Ví dụ demand nền ảnh hưởng quyết định ngân sách và số bookings:

~~~mermaid
flowchart LR
    U[Baseline demand] --> X[Ad spend]
    U --> Y[Bookings]
    X -. possible causal path .-> Y
~~~

Đường đi X ← U → Y tạo association giữa spend và bookings ngay cả khi chưa có causal effect từ X tới Y. Trong thực tế, U có thể là seasonality, intent, market size, inventory, weather, pricing, competitor actions hoặc forecast demand.

Một biến có tương quan với X và Y chưa chắc là confounder; cần suy nghĩ về causal structure và thời điểm đo. Chọn covariates chỉ bằng correlation matrix hoặc p-value có thể dẫn đến adjustment sai.

### 3.2. Reverse causality và simultaneity

Hướng nhân quả có thể ngược với câu chuyện được kể:

- Nhu cầu/bookings dự báo tăng khiến Growth tăng ad spend.
- Bookings cao trong ngày khiến team tăng ngân sách remarketing ngày kế tiếp.
- Doanh số thấp khiến đội bán hàng tăng discount, làm discount tương quan âm với doanh số dù discount có thể tăng demand.

~~~mermaid
flowchart LR
    Y0[Expected / prior bookings] --> X[Ad spend]
    Y0 --> Y[Current bookings]
    X -. possible causal path .-> Y
~~~

Nếu X và Y cùng được quyết định trong một kỳ, có thể có simultaneity: outcome ảnh hưởng exposure và exposure ảnh hưởng outcome. OLS thông thường không tự giải quyết vấn đề này.

Đưa X trễ một kỳ hoặc dùng Granger causality test không tự chứng minh causal effect. Granger test hỏi liệu lịch sử X có cải thiện dự báo Y ngoài lịch sử Y hay không; đó là predictive precedence theo information set/model, không tương đương intervention effect.

### 3.3. Omitted-variable bias

Nếu model bỏ một biến quan trọng có liên hệ với X và Y, hệ số của X có thể hấp thụ một phần association của biến bị bỏ.

Trong mô hình tuyến tính đơn giản với một confounder Z, omitted-variable bias thường được minh họa:

\[
\hat\beta_X^{omit}\approx\beta_X+
\beta_Z\frac{\operatorname{Cov}(X,Z)}{\operatorname{Var}(X)}.
\]

Đây là công thức trực giác dưới mô hình tuyến tính/điều kiện phù hợp, không phải công thức sửa bias dùng máy móc. Dấu và độ lớn bias phụ thuộc hướng liên hệ giữa X-Z và tác động của Z lên Y. Thêm một biến không liên quan causal structure có thể không giảm bias và đôi khi tạo bias mới.

### 3.4. Selection bias và collider

Selection bias xuất hiện khi phân tích chỉ giữ lại một tập con được chọn theo một biến liên quan đến exposure/outcome. Ví dụ chỉ phân tích customers đã click quảng cáo, đã mở app hoặc đã hoàn tất checkout.

~~~mermaid
flowchart LR
    X[Ad exposure] --> C[Clicked]
    U[Baseline intent] --> C
    U --> Y[Booking]
    X -. possible causal path .-> Y
    C --> Y
~~~

Click có thể là hậu quả chung của exposure và baseline intent. Conditioning trên `Clicked = TRUE` có thể mở một đường association giữa X và U, dù trước đó chúng độc lập; đây là collider/selection bias. Nếu click là mediator, điều chỉnh click còn có thể loại một phần total effect cần ước lượng.

### 3.5. Measurement error và proxy variables

Nếu ad spend, exposure hoặc outcome đo sai:

- Spend có thể chỉ ghi nhận platform spend mà thiếu agency fees.
- Attribution có thể gán một booking cho nhiều channels.
- Tracking mất event khác nhau giữa app versions.
- Baseline demand proxy chỉ đo search volume, không đo toàn bộ intent.

Measurement error có thể làm hệ số bị attenuate, phóng đại hoặc lệch theo hướng khó đoán tùy loại sai số và model. Một proxy không hoàn hảo cho confounder không bảo đảm loại được confounding còn lại.

### 3.6. Survivorship và immortal-time bias

Chỉ quan sát customers còn active đến một mốc có thể bỏ các customers đã churn sớm. So sánh cohort theo “đã dùng feature ít nhất 30 ngày” cũng có thể tạo immortal-time bias nếu để được xếp vào nhóm exposed, customer phải sống sót/active đủ 30 ngày.

Xác định time zero, eligibility và exposure assignment tại cùng mốc; theo dõi outcome từ cùng time origin. Với time-varying exposure/censoring, cần thiết kế và phương pháp phù hợp thay vì hồi quy tĩnh đơn giản.

### 3.7. Ecological fallacy

Association ở cấp market/tuần không nhất thiết đúng ở cấp user. Nếu market có nhiều ad spend cũng có nhiều bookings, không thể kết luận một cá nhân nhìn thấy quảng cáo sẽ có xác suất booking cao hơn. Cần phân biệt unit of analysis, aggregation level và target population.

### 3.8. Common trends và spurious regression

Hai chuỗi thời gian có thể cùng tăng vì trend, population growth hoặc seasonality, dù không có quan hệ causal trực tiếp. Regression hai chuỗi non-stationary có thể tạo R-squared cao và test statistics gây hiểu lầm nếu không xử lý time-series properties.

Trước khi diễn giải:

- Vẽ chuỗi và xem trend/seasonality/structural breaks.
- Kiểm tra stationarity theo model/question; không áp một test máy móc làm bằng chứng duy nhất.
- Cân nhắc differencing, detrending, seasonal controls hoặc cointegration methods khi phù hợp.
- Kiểm tra autocorrelation và chọn standard errors/model phản ánh time dependence.
- Xem có common shocks, calendar effects hoặc population growth cùng tác động không.

Loại bỏ trend có thể thay đổi estimand; không differencing chỉ để hệ số trở nên significant. Time-series adjustment xử lý một số đặc tính chuỗi, không tự nhận dạng causal effect.

## 4. Vì sao “thêm controls vào regression” chưa đủ?

### 4.1. Control set phải xuất phát từ causal question

Trước khi thêm biến Z, hỏi:

1. Z được đo trước hay sau exposure?
2. Z có ảnh hưởng tới exposure và outcome không?
3. Z là confounder, mediator, collider hay proxy?
4. Z có đo nhất quán giữa nhóm/kỳ không?
5. Có đủ overlap theo Z không?
6. Điều chỉnh Z có thay đổi estimand từ total effect sang direct effect không?

Không chọn control chỉ vì p-value nhỏ, VIF thấp hoặc model R-squared tăng.

### 4.2. Mediator: điều chỉnh có thể loại một phần total effect

~~~mermaid
flowchart LR
    X[Treatment / ad exposure] --> M[Click / engagement]
    M --> Y[Booking]
    X --> Y
~~~

Nếu mục tiêu là total effect của exposure lên booking, click có thể nằm trên causal pathway. Thêm click vào regression có thể loại phần effect đi qua click; hệ số còn lại không còn là total effect. Muốn ước lượng direct/indirect effects cần mediation assumptions và phương pháp riêng.

### 4.3. Collider: điều chỉnh có thể tạo association giả

~~~mermaid
flowchart LR
    X[Exposure] --> C[Selected / clicked]
    U[Intent] --> C
    U --> Y[Booking]
~~~

Nếu conditioning trên C, một biến chung chịu ảnh hưởng từ X và U, có thể mở đường không nhân quả giữa X và U. “Kiểm soát mọi thứ” là chiến lược nguy hiểm nếu không biết causal role của từng biến.

### 4.4. Fixed effects giải quyết gì và không giải quyết gì?

Unit fixed effects có thể kiểm soát các khác biệt không đổi theo thời gian của từng unit; time fixed effects có thể kiểm soát shocks chung theo thời điểm. Nhưng chúng không tự loại:

- Confounders thay đổi theo thời gian.
- Reverse causality/simultaneity.
- Measurement changes khác nhau theo unit.
- Selection vào sample hoặc treatment.
- Time-varying omitted variables.

Không nói “đã dùng fixed effects nên causal”. Nêu rõ variation nào nhận dạng hệ số, confounders nào được kiểm soát và assumptions còn lại.

### 4.5. Model fit không phải causal validity

R-squared cao, AUC cao, residuals đẹp hoặc cross-validation tốt cho biết một số khía cạnh fit/prediction. Chúng không chứng minh:

- Không còn unmeasured confounding.
- Hướng nhân quả đúng.
- Covariates được chọn đúng.
- Coefficient có causal interpretation.
- Kết quả áp dụng cho intervention mới.

Prediction validation và causal identification là hai loại kiểm tra khác nhau.

## 5. Hệ số hồi quy nói gì trong các model thường gặp?

### 5.1. Linear regression

Với outcome liên tục, hệ số \(\beta_X\) có đơn vị là đơn vị Y trên một đơn vị X. Nếu Y là bookings và X là ad spend triệu VND, hệ số 8,2 có nghĩa model fit association +8,2 bookings cho mỗi 1 triệu VND spend trong sample/model đó. Nó không có nghĩa tăng ngân sách 1 triệu VND sẽ tạo thêm 8,2 bookings.

Khi dùng log transformation:

- \(\log(Y)=\beta_0+\beta_1X\): X tăng một đơn vị gắn với thay đổi phần trăm xấp xỉ \(100\beta_1\%\) của Y khi coefficient nhỏ, với điều kiện model phù hợp.
- \(Y=\beta_0+\beta_1\log(X)\): X tăng 1% gắn với thay đổi Y xấp xỉ \(0,01\beta_1\) đơn vị.
- \(\log(Y)=\beta_0+\beta_1\log(X)\): \(\beta_1\) là elasticity theo model.

Các diễn giải này vẫn là association nếu chưa có causal identification.

### 5.2. Logistic regression

Với binary outcome:

\[
\log\frac{P(Y=1\mid X,Z)}{1-P(Y=1\mid X,Z)}
=\beta_0+\beta_1X+\gamma Z.
\]

\(e^{\beta_1}\) là conditional odds ratio theo model, không phải risk ratio hoặc percentage-point change. Odds ratio cũng có tính non-collapsibility: coefficient có thể đổi khi thêm covariates ngay cả khi covariate không phải confounder theo nghĩa causal. Đừng gọi thay đổi coefficient sau adjustment là bằng chứng tự động rằng confounding đã được loại bỏ.

Nếu cần risk difference/risk ratio cho một target population, có thể tính marginal predicted risks dưới từng exposure scenario rồi average trên population phù hợp; causal interpretation vẫn cần assumptions.

### 5.3. Interaction terms

Model có interaction:

\[
Y=\beta_0+\beta_1X+\beta_2Z+\beta_3XZ+\varepsilon.
\]

Effect/association theo X phụ thuộc Z. Khi \(Z=0\), slope là \(\beta_1\); khi \(Z=1\), slope là \(\beta_1+\beta_3\). Không diễn giải \(\beta_1\) như hiệu ứng chung cho mọi nhóm. Với logistic models, interaction trên log-odds scale không đồng nghĩa interaction trên risk-difference scale.

### 5.4. Fixed effects và panel data

Fixed effects có thể loại bỏ confounders không đổi theo unit/time tương ứng, nhưng coefficient được nhận dạng từ variation còn lại sau khi demean/control fixed effects. Nếu X hầu như không thay đổi trong unit, estimate có thể thiếu precision. Cần xem serial correlation, clustered assignment, time-varying confounding và treatment timing.

### 5.5. Standard errors và uncertainty

Coefficient point estimate không đủ. Báo standard error/interval phù hợp design. Nếu observations lặp theo user, store, market hoặc time cluster, standard errors thông thường giả định independence có thể quá nhỏ. Cluster-robust SEs cần số clusters đủ và clustering level phù hợp assignment/error dependence.

Một CI hẹp không loại omitted-variable bias; interval phản ánh uncertainty theo model/variance estimator đã chọn, không phải mọi dạng uncertainty trong causal design.

## 6. Phương pháp causal inference và assumptions

### 6.1. Randomized experiment

Random assignment làm exposure độc lập với baseline potential outcomes theo kỳ vọng, nhờ đó tạo nền tảng mạnh cho causal inference. Cần xác định:

- Randomization unit và analysis unit.
- Assignment, exposure và ITT population.
- Noncompliance, contamination và interference.
- Sample ratio mismatch và missing outcomes.
- Outcome window, maturity và stopping rule.
- Primary metric, guardrails và multiple testing.

ITT so sánh theo assignment ban đầu; per-protocol/exposed-only analysis có thể mất lợi ích randomization do selection sau assignment. Randomization không sửa measurement failure hoặc attrition differential.

### 6.2. Observational adjustment

Regression, matching và propensity weighting có thể điều chỉnh measured baseline covariates. Causal interpretation thường cần:

- **Conditional exchangeability:** sau điều kiện hóa trên covariates, không còn unmeasured confounding quan trọng.
- **Positivity:** mỗi covariate pattern trong target population có xác suất nhận mỗi exposure cần so sánh.
- **Consistency:** exposure/intervention được định nghĩa đủ rõ; observed outcome tương ứng potential outcome dưới exposure nhận được.
- **No relevant interference:** treatment của một unit không ảnh hưởng outcome của unit khác, hoặc interference được mô hình hóa.
- Measurement, timing và model assumptions phù hợp.

Các assumptions này không được chứng minh chỉ bằng một regression table. Cần biện hộ từ domain knowledge, design, diagnostics và sensitivity analyses.

### 6.3. Difference-in-differences (DiD)

DiD so sánh thay đổi theo thời gian ở treated group với thay đổi ở comparison group:

\[
DiD=(Y_{T,post}-Y_{T,pre})-(Y_{C,post}-Y_{C,pre}).
\]

Assumption trọng tâm là **parallel trends**: nếu không có treatment, outcome trends của hai nhóm sẽ song song theo kỳ vọng. Cần xem:

- Không có anticipation đáng kể.
- Không có shocks đồng thời chỉ ảnh hưởng một group.
- Composition/measurement ổn định hoặc được xử lý phù hợp.
- Treatment timing và exposure rõ.
- Spillovers không làm contamination comparison group.
- Với staggered adoption/heterogeneous effects, estimator phải phù hợp; two-way fixed effects đơn giản có thể khó diễn giải.

Pre-trend plots/test không chứng minh parallel trends; chúng chỉ giúp phát hiện một số vi phạm có thể quan sát. Cần lập luận và sensitivity analysis.

### 6.4. Regression discontinuity design (RDD)

RDD dùng một threshold để assignment thay đổi rõ quanh cutoff. Causal interpretation cục bộ quanh cutoff cần:

- Units không thể thao túng chính xác running variable quanh threshold.
- Potential outcomes và covariates nền biến thiên liên tục tại cutoff nếu không có treatment.
- Không có intervention khác đổi cùng cutoff.
- Bandwidth, functional form và inference được chọn phù hợp.

Estimate thường là local effect quanh cutoff, không tự generalize cho toàn population.

### 6.5. Instrumental variables (IV)

Instrument Z tạo variation trong exposure X để ước lượng effect lên Y. Một IV hợp lệ cần các điều kiện như:

- **Relevance:** Z ảnh hưởng X.
- **Independence:** Z độc lập với potential outcomes/unmeasured confounders theo design.
- **Exclusion restriction:** Z ảnh hưởng Y chỉ qua X, không có đường trực tiếp khác.
- **Monotonicity** trong nhiều diễn giải LATE.

Exclusion restriction thường khó kiểm tra trực tiếp. IV estimate có thể là Local Average Treatment Effect cho compliers, không phải ATE toàn population. Một instrument tương quan mạnh với exposure chưa đủ để gọi là hợp lệ.

### 6.6. Natural experiment và interrupted time series

Một policy rollout, outage hoặc threshold có thể tạo variation gần quasi-random, nhưng cần kiểm tra assignment mechanism, concurrent events, anticipation, spillover và changes in measurement. Interrupted time series cần đủ điểm trước/sau, trend/seasonality và kiểm tra autocorrelation/structural breaks.

Không gọi một thay đổi xảy ra trước-sau là natural experiment nếu không giải thích được vì sao nhóm/thời điểm chịu exposure có thể được xem là comparison đáng tin.

### 6.7. Chọn phương pháp theo câu hỏi

| Câu hỏi/design | Phương pháp có thể cân nhắc | Giới hạn chính |
| --- | --- | --- |
| Có thể randomize intervention? | A/B test, cluster randomized trial | Noncompliance, interference, attrition |
| Policy áp dụng cho một nhóm theo thời gian? | DiD/event study | Parallel trends, concurrent shocks |
| Treatment theo cutoff rõ? | RDD | Local effect, manipulation/bandwidth |
| Có instrument hợp lệ? | IV | Exclusion/independence, LATE scope |
| Observational groups với baseline covariates? | Regression, matching, weighting | Unmeasured confounding, positivity |
| Một intervention tại mốc thời gian? | Interrupted time series | Concurrent events, trend/seasonality |

Tên phương pháp không bảo đảm causal validity. Thiết kế và assumptions mới quyết định cách diễn giải.

## 7. Thực hành Python: hệ số raw và hệ số có baseline demand

Các ví dụ dùng **Python 3, pandas và NumPy**. Dữ liệu được tạo ngay trong bài, không cần file bên ngoài. Chạy các khối theo thứ tự trong cùng một session. Đây là mã minh họa, chưa được thực thi trong quy trình soạn bài.

### 7.1. Tạo fixture

~~~python
import numpy as np
import pandas as pd

weekly = pd.DataFrame([
    (1, "Low", 10, 100),
    (2, "Low", 20, 110),
    (3, "Low", 10, 105),
    (4, "Low", 20, 115),
    (5, "High", 30, 300),
    (6, "High", 40, 310),
    (7, "High", 30, 305),
    (8, "High", 40, 315),
], columns=[
    "week", "baseline_demand", "ad_spend_m_vnd", "bookings"
])

assert len(weekly) == 8
assert weekly["week"].is_unique
assert weekly["ad_spend_m_vnd"].gt(0).all()
assert weekly["bookings"].gt(0).all()
print(weekly)
~~~

### 7.2. Correlation và hồi quy đơn giản

~~~python
x = weekly["ad_spend_m_vnd"].to_numpy(dtype=float)
y = weekly["bookings"].to_numpy(dtype=float)

correlation = np.corrcoef(x, y)[0, 1]
X_raw = np.column_stack([np.ones(len(x)), x])
beta_raw = np.linalg.lstsq(X_raw, y, rcond=None)[0]

print({
    "correlation": correlation,
    "intercept": beta_raw[0],
    "raw_spend_coefficient": beta_raw[1],
})
assert np.isclose(beta_raw[0], 15.0)
assert np.isclose(beta_raw[1], 8.2)
~~~

Hệ số 8,2 nghĩa là trong tám quan sát này, OLS fit association +8,2 bookings trên mỗi 1 triệu VND spend. Không diễn giải thành incremental bookings do tăng ngân sách.

### 7.3. Thêm baseline demand vào model

~~~python
high_demand = weekly["baseline_demand"].eq("High").astype(float)
X_adjusted = np.column_stack([
    np.ones(len(x)),
    x,
    high_demand.to_numpy(),
])
beta_adjusted = np.linalg.lstsq(
    X_adjusted, y, rcond=None
)[0]

print({
    "intercept_low_demand": beta_adjusted[0],
    "spend_coefficient_conditional_on_demand": beta_adjusted[1],
    "high_demand_offset": beta_adjusted[2],
})
assert np.allclose(beta_adjusted, [92.5, 1.0, 180.0])
~~~

Sau khi đưa baseline demand vào model, hệ số spend là 1,0. Hệ số này là within-demand-stratum association theo fixture. Nó vẫn chưa được chứng minh là causal: baseline demand có thể đo thiếu, có thể còn pricing/inventory/competitor effects, và tám tuần không đủ để khẳng định một quan hệ ổn định.

### 7.4. Tính within-stratum slopes trực tiếp

~~~python
within = {
    name: np.polyfit(g["ad_spend_m_vnd"], g["bookings"], 1)[0]
    for name, g in weekly.groupby("baseline_demand")
}
print(within)
assert np.isclose(within["Low"], 1.0)
assert np.isclose(within["High"], 1.0)
~~~

Nếu dùng pandas version không hỗ trợ `include_groups`, có thể chọn hai cột trước khi group/apply hoặc lặp qua `groupby` để tính slope. Phiên bản thư viện là một phần của reproducibility manifest.

### 7.5. Thử một mô hình có thể dự báo tốt nhưng không causal

Khối tùy chọn này cần thêm **scikit-learn**; các phép tính OLS trước đó chỉ cần NumPy/pandas.

~~~python
# This is an illustrative prediction task, not a causal estimate.
from sklearn.model_selection import LeaveOneOut, cross_val_score
from sklearn.linear_model import LinearRegression

features = weekly[["ad_spend_m_vnd", "baseline_demand"]].copy()
features["baseline_demand_high"] = (
    features.pop("baseline_demand").eq("High").astype(int)
)
model = LinearRegression()
loo = LeaveOneOut()
scores = cross_val_score(
    model, features, weekly["bookings"],
    cv=loo, scoring="neg_mean_absolute_error"
)
print("LOO MAE:", -scores.mean())
~~~

Cross-validation có thể đánh giá khả năng dự báo trong fixture, nhưng không trả lời “tăng spend sẽ làm bookings tăng bao nhiêu?”. Hơn nữa, tám rows quá ít để đánh giá generalization; đoạn code chỉ minh họa sự khác biệt giữa prediction validation và causal identification.

## 8. Thực hành base R: tái lập hệ số

Phần này dùng **base R**, không cần package ngoài. Chạy các khối theo thứ tự trong cùng một R session. Đây là mã minh họa, chưa được thực thi trong quy trình soạn bài.

### 8.1. Tạo dữ liệu

~~~r
weekly <- data.frame(
  week=1:8,
  baseline_demand=c(
    "Low","Low","Low","Low",
    "High","High","High","High"
  ),
  ad_spend_m_vnd=c(10,20,10,20,30,40,30,40),
  bookings=c(100,110,105,115,300,310,305,315)
)
stopifnot(
  nrow(weekly)==8L,
  !anyDuplicated(weekly$week),
  all(weekly$ad_spend_m_vnd>0),
  all(weekly$bookings>0)
)
print(weekly)
~~~

### 8.2. Correlation và regression không điều chỉnh

~~~r
raw_model <- lm(bookings~ad_spend_m_vnd,data=weekly)
raw_coef <- coef(raw_model)
raw_cor <- cor(
  weekly$ad_spend_m_vnd,
  weekly$bookings
)
print(raw_cor)
print(raw_coef)
stopifnot(
  abs(raw_coef[1]-15)<1e-10,
  abs(raw_coef[2]-8.2)<1e-10
)
~~~

### 8.3. Regression có baseline demand

~~~r
adjusted_model <- lm(
  bookings~ad_spend_m_vnd+baseline_demand,
  data=weekly
)
adjusted_coef <- coef(adjusted_model)
print(adjusted_coef)
stopifnot(
  abs(adjusted_coef["ad_spend_m_vnd"]-1)<1e-10,
  abs(adjusted_coef["(Intercept)"]-272.5)<1e-10,
  abs(adjusted_coef["baseline_demandLow"]+180)<1e-10
)
~~~

R dùng factor reference level theo thứ tự levels; với fixture này High là reference theo alphabetical ordering mặc định. Vì thế intercept tương ứng High-demand (272,5) và coefficient `baseline_demandLow` là −180; coefficient spend vẫn bằng1. Nếu đặt reference level khác, intercept và group coefficient đổi nhưng fitted values và spend slope không đổi.

### 8.4. Within-stratum slopes

~~~r
low <- subset(weekly,baseline_demand=="Low")
high <- subset(weekly,baseline_demand=="High")
low_slope <- coef(lm(bookings~ad_spend_m_vnd,data=low))[2]
high_slope <- coef(lm(bookings~ad_spend_m_vnd,data=high))[2]
stopifnot(
  abs(low_slope-1)<1e-10,
  abs(high_slope-1)<1e-10
)
print(c(low_slope=low_slope,high_slope=high_slope))
~~~

Python và R tái lập cùng hệ số khi cùng dữ liệu và specification. Điều đó không chứng minh baseline demand đã đo đủ mọi confounders, cũng không biến observational fixture thành experiment.

## 9. Quy trình chuyển từ association sang causal question

### 9.1. Bắt đầu bằng estimand, không bắt đầu bằng regression

Trước khi chạy model, viết rõ:

- **Population:** áp dụng cho users, sessions, stores, markets hay weeks nào?
- **Treatment/exposure:** can thiệp cụ thể là gì? Ví dụ tăng spend 1 triệu VND, bật campaign hay được assign vào campaign?
- **Comparator:** không tăng spend, business-as-usual hay một mức ngân sách khác?
- **Outcome:** bookings, incremental margin, conversion, retention hay một outcome khác?
- **Time horizon:** outcome được đo trong bao lâu sau exposure?
- **Estimand:** ATE, ATT, LATE, local effect, total effect hay direct effect?
- **Unit:** randomization/assignment unit và analysis unit là gì?

“Effect of advertising” quá mơ hồ nếu chưa nêu loại quảng cáo, mức spend, audience, channel, thời gian và counterfactual. Một intervention được định nghĩa rõ giúp tránh consistency violations và giúp người đọc hiểu estimate áp dụng cho hành động nào.

### 9.2. Dùng causal diagram trước khi chọn controls

Vẽ DAG đơn giản với:

- Exposure/treatment.
- Outcome.
- Baseline confounders đã biết.
- Potential mediators.
- Selection/collider variables.
- Những yếu tố đo được và chưa đo được.

Sau đó xác định adjustment set theo estimand. DAG không chứng minh assumptions đúng; nó buộc analyst ghi rõ causal story để reviewer phản biện.

### 9.3. Kiểm tra data-generating process

Hỏi người vận hành/owner:

- Ai quyết định exposure và dựa trên thông tin nào?
- Quyết định được đưa ra trước hay sau outcome?
- Có threshold, lottery, rollout schedule hoặc capacity constraint tạo variation không?
- Những units nào không thể nhận treatment?
- Có interference giữa users/markets không?
- Data capture có thay đổi khi treatment bật không?
- Có units bị loại khỏi dataset vì exposure/outcome không?

Thông tin quy trình có thể quan trọng hơn việc thử thêm nhiều model specifications.

### 9.4. Thiết kế bằng chứng theo thứ tự ưu tiên

Nếu khả thi và phù hợp đạo đức/vận hành:

1. Randomize treatment/holdout ở unit đúng và đo ITT.
2. Nếu không thể randomize, tìm một quasi-experiment có assignment mechanism thuyết phục.
3. Nếu dùng observational adjustment, xác định covariates trước exposure, đánh giá overlap và sensitivity với unmeasured confounding.
4. Nếu chỉ có aggregate correlation, báo mô tả và dùng kết quả để hình thành hypothesis, không gắn nhãn causal.

Không phải lúc nào experiment cũng khả thi. Cần chọn thiết kế tốt nhất có thể biện hộ, ghi assumptions và residual uncertainty.

### 9.5. Sensitivity analysis

Đặt trước các kiểm tra:

- Thay đổi adjustment set hợp lý theo causal diagram.
- Kiểm tra alternative outcome/time windows đã được định nghĩa trước.
- Kiểm tra negative-control outcome/exposure khi có cơ sở.
- Quantify mức confounding chưa đo cần có để giải thích association.
- Kiểm tra placebo/pre-treatment periods trong DiD/event studies.
- Kiểm tra bandwidth/specification trong RDD.
- Kiểm tra first-stage strength và plausibility của exclusion restriction trong IV.

Sensitivity analysis không biến assumptions sai thành đúng. Nó cho biết kết luận nhạy đến mức nào với các giả định được thử.

## 10. Cách báo cáo hệ số mà không biến nó thành causal claim

### 10.1. Mẫu báo cáo regression observational

~~~text
Question:
Population / unit of analysis:
Outcome and exposure definitions:
Time window / measurement source:
Model specification:
Coefficient and unit:
Covariates included and why:
Uncertainty / standard error method:
Potential confounders not measured:
Reverse causality / selection risks:
Overlap and diagnostics:
Interpretation (association or causal):
What the coefficient does not establish:
Next evidence needed:
Owner / review date:
~~~

### 10.2. Ví dụ câu diễn giải đúng

**Chưa điều chỉnh**

> “Trong tám tuần quan sát, ad spend cao hơn đi cùng số bookings cao hơn; OLS slope là 8,2 bookings trên mỗi 1 triệu VND. Vì demand nền ảnh hưởng cả quyết định chi tiêu và bookings, hệ số này là association và không ước lượng incremental effect của ngân sách.”

**Có điều chỉnh baseline demand**

> “Sau khi đưa High/Low baseline demand vào mô hình, hệ số spend là 1,0 booking trên mỗi 1 triệu VND trong fixture. Đây là within-stratum association; chỉ một biến demand thô và tám quan sát không đủ loại trừ confounding hoặc hỗ trợ kết luận nhân quả.”

### 10.3. Ví dụ recommendation

Không nên viết:

> “Mỗi 1 triệu VND quảng cáo tạo thêm 8,2 bookings; tăng ngân sách ngay.”

Có thể viết:

> “Ad spend và bookings có association dương trong dữ liệu quan sát, nhưng phần lớn raw slope gắn với khác biệt baseline demand. Chưa có bằng chứng đủ để quy đổi hệ số thành incremental bookings hoặc ROAS. Đề xuất thiết kế holdout theo market/audience nếu khả thi, xác định primary outcome là incremental margin, và theo dõi guardrails trước khi mở rộng ngân sách.”

### 10.4. Checklist reviewer

- [ ] Claim đang nói correlation, conditional association, prediction hay causal effect?
- [ ] Treatment/exposure và counterfactual có được định nghĩa cụ thể?
- [ ] Population, unit, outcome và time horizon rõ?
- [ ] Hướng thời gian và reverse causality đã được xem xét?
- [ ] Causal diagram có confounders, mediators, colliders và selection nodes?
- [ ] Controls có được chọn theo causal structure, không chỉ theo p-value/model fit?
- [ ] Covariates có được đo trước exposure nếu cần?
- [ ] Overlap/positivity và common support đạt?
- [ ] Missingness, measurement, attrition và interference đã xem xét?
- [ ] Standard errors/interval phản ánh clustering/repeated observations?
- [ ] Assumptions của experiment/quasi-experiment/adjustment đã nêu?
- [ ] Sensitivity/placebo/negative controls có được cân nhắc?
- [ ] Coefficient được diễn giải đúng unit và scale?
- [ ] Recommendation có vượt quá evidence không?

## 11. Bài tập thực hành

**Bài A–C** dùng fixture quảng cáo–bookings ở mục 2. **Bài D–H** là tình huống độc lập về causal structure và thiết kế. Không cộng dồn các ca độc lập. Khi giải, phân biệt **association, estimand, assumptions và action**.

### Bài A — Đọc hệ số hồi quy

Dữ liệu tám tuần ở mục 2 có ad spend triệu VND và bookings:

1. Viết mô hình hồi quy đơn giản.
2. Hệ số raw 8,2 có đơn vị gì?
3. Hệ số có nghĩa tăng 1 triệu VND sẽ tạo 8,2 bookings không?
4. Tính trung bình spend/bookings của Low và High demand.
5. Tính slope trong từng demand stratum.
6. Vì sao hệ số raw lớn hơn within-stratum slope?
7. Viết lại kết luận “quảng cáo làm bookings tăng” thành câu đúng bằng chứng.
8. Nêu ít nhất ba biến hoặc cơ chế khác cần điều tra.

### Bài B — Confounding và DAG

Một công ty tăng ngân sách quảng cáo trong các tuần dự báo demand cao. Demand cũng làm tăng bookings.

1. Vẽ DAG gồm baseline demand, ad spend và bookings.
2. Baseline demand có thể là confounder vì sao?
3. Hệ số spend trong regression đơn giản đang trộn những nguồn variation nào?
4. Nếu thêm baseline demand vào model, điều gì được cải thiện và điều gì chưa được bảo đảm?
5. Nêu hai confounders có thể còn thiếu.
6. Vì sao correlation giữa X và Y không xác định hướng nhân quả?
7. Nêu một cách kiểm tra measurement của demand.
8. Viết limitation statement ngắn.

### Bài C — Reverse causality và timing

Một team tăng ngân sách remarketing vào ngày sau khi bookings tăng. Analyst hồi quy daily bookings theo daily spend cùng ngày.

1. Vì sao có thể có reverse causality?
2. Vì sao lagging spend một ngày chưa tự giải quyết endogeneity?
3. Nêu cách xác định time zero/exposure/outcome window.
4. Nêu một design tốt hơn để ước lượng incremental bookings.
5. Nếu chỉ quan sát những users đã click, rủi ro gì phát sinh?
6. Nêu cách xử lý seasonality và autocorrelation.
7. Nêu một negative-control hoặc placebo check phù hợp.
8. Viết một câu diễn giải coefficient không causal.

### Bài D — Chọn covariates

Một experiment có sơ đồ: treatment → click → booking; baseline intent → click và baseline intent → booking.

1. Baseline intent có thể đóng vai trò gì?
2. Click có thể là mediator không?
3. Nếu muốn total effect, có nên điều chỉnh click không?
4. Nếu chỉ phân tích clicked users, collider/selection bias có thể xảy ra thế nào?
5. Vì sao thêm tất cả variables vào regression không phải chiến lược an toàn?
6. Nêu một adjustment set phù hợp cho total effect trong DAG này.
7. Nếu treatment được randomize, baseline intent có cần để loại confounding không?
8. Vì sao vẫn có thể dùng baseline intent để tăng precision hoặc phân tích heterogeneity?

### Bài E — DiD

Một market áp dụng policy mới, market khác chưa áp dụng. Analyst so sánh bookings trước/sau.

1. Viết công thức DiD.
2. Giải thích parallel trends bằng lời.
3. Nêu bốn threats to validity.
4. Pre-trend không significant có chứng minh parallel trends không?
5. Nếu một market có campaign riêng cùng lúc, điều gì xảy ra?
6. Nếu treatment rollout staggered và effect heterogeneous, cần lưu ý gì?
7. Nêu một sensitivity/placebo check.
8. Viết một kết luận có điều kiện.

### Bài F — IV và RDD

**Tình huống IV:** Một platform dùng lottery để cấp thêm ad credits, sau đó analyst dùng lottery assignment làm instrument cho ad spend.

1. Nêu relevance, independence, exclusion restriction và monotonicity.
2. Vì sao lottery assignment có thể hỗ trợ independence?
3. Nêu một đường vi phạm exclusion restriction.
4. Estimate IV có thể áp dụng cho population nào?

**Tình huống RDD:** Discount chỉ được cấp cho stores có score từ 80 trở lên.

5. Running variable và cutoff là gì?
6. Nêu hai điều kiện quan trọng quanh cutoff.
7. Vì sao effect thường là local?
8. Nêu một cách phát hiện manipulation.

### Bài G — Logistic regression và interpretation

Model churn có coefficient của treatment là −0,4 trên log-odds scale.

1. Tính odds ratio (e^{-0,4}) xấp xỉ.
2. Có thể nói churn probability giảm 40% không?
3. Vì sao odds ratio khác risk ratio?
4. Non-collapsibility có thể làm coefficient thay đổi khi thêm covariates ra sao?
5. Nếu cần risk difference, nên báo gì?
6. Model có AUC cao có chứng minh treatment giảm churn không?
7. Nêu cách kiểm tra calibration.
8. Viết một câu diễn giải coefficient đúng.

### Bài H — Phản biện memo overclaim

Memo giả định:

> “Regression cho thấy mỗi 1 triệu VND ad spend tạo thêm 8,2 bookings. R-squared cao chứng minh mô hình đáng tin. Sau khi thêm baseline demand, hệ số vẫn dương nên đã loại hết confounding. Chúng ta nên tăng ngân sách 30% ngay. Các tuần bookings cao cũng có spend cao, nên hướng nhân quả là rõ ràng. Nếu cần, thêm tất cả controls vào model và chọn model có p-value thấp nhất.”

1. Chỉ ra ít nhất 10 lỗi về causal interpretation/model/design.
2. Giải thích raw coefficient 8,2.
3. Giải thích adjusted coefficient 1,0.
4. Nêu assumptions còn thiếu.
5. Đề xuất một experiment hoặc quasi-experiment phù hợp.
6. Nêu primary outcome và guardrails.
7. Viết recommendation có điều kiện.
8. Viết lại memo thành 5–7 câu.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Model (Bookings_t=\beta_0+\beta_1AdSpend_t+\epsilon_t). Hệ số 8,2 có đơn vị bookings trên một triệu VND spend. Nó mô tả slope fitted trong tám tuần, không chứng minh 1 triệu spend can thiệp sẽ tạo 8,2 bookings. Low: spend mean15, bookings mean107,5; High: spend mean35, bookings mean307,5. Trong mỗi stratum, tăng spend10 đi cùng tăng bookings10, slope=1. Raw slope lớn vì giữa strata, demand High có spend và bookings cao hơn; between-stratum covariance cộng vào within-stratum relationship. Câu đúng: “Spend cao đi cùng bookings cao trong sample; association bị ảnh hưởng bởi baseline demand và chưa nhận dạng incremental effect.” Biến cần điều tra: seasonality, search intent, market, price, inventory, competitor, promotion, forecast demand, attribution/tracking.

**Bài B.** DAG: baseline demand→ad spend; baseline demand→bookings; ad spend có thể→bookings. Demand là common cause của exposure và outcome nên có thể confound. Regression raw trộn within-demand variation và between-demand variation. Thêm demand giúp tách một phần composition/baseline association nếu đo đúng, nhưng không loại unmeasured/time-varying confounding, measurement error, reverse causality hoặc model misspecification. Confounders còn thiếu: seasonality, price, inventory, competitor campaigns. Correlation đối xứng và không cho temporal direction/counterfactual. Kiểm tra demand proxy với search trends, organic sessions, historical booking pace, forecast version và independent market signals. Limitation: “Hệ số observational chưa tách được tác động của spend khỏi baseline demand và các yếu tố cùng thay đổi.”

**Bài C.** Bookings tăng khiến team tăng spend ngày sau, nên outcome trước ảnh hưởng exposure sau; cùng ngày còn simultaneity. Lag không giải quyết nếu spend hôm nay vẫn phản ứng với expected bookings, carryover hoặc serial correlation. Xác định eligibility/assignment time, exposure start, attribution window và follow-up. Design tốt: randomized holdout/audience split hoặc geo experiment có power và guardrails. Click-only selection conditioning trên post-exposure variable có thể tạo collider/mediator bias. Seasonality: time fixed effects/calendar controls; autocorrelation: time-series errors/clustered inference, adequate time periods. Placebo: spend tương lai không nên “dự báo” bookings quá khứ sau khi kiểm soát đúng timing; hoặc pre-period outcomes. Câu: “Daily spend có conditional association với bookings trong sample; reverse causality và common demand shocks chưa được loại trừ.”

**Bài D.** Baseline intent là pre-treatment confounder trong observational assignment vì ảnh hưởng treatment selection và booking. Click là mediator trên đường treatment→click→booking và cũng collider nhận mũi tên từ treatment và intent. Muốn total effect thì không điều chỉnh click; chỉ phân tích clickers có thể tạo selection/collider bias. Không thêm tất cả variables vì có mediator/collider/post-treatment và variables đo sai. Trong DAG, adjustment set baseline intent (và các pre-treatment common causes khác) phù hợp; nếu treatment thực sự randomized thì không cần intent để loại confounding theo kỳ vọng, nhưng có thể tăng precision hoặc pre-specified heterogeneity. Phân tích heterogeneity cần pre-specification/adequate power và uncertainty.

**Bài E.** (DiD=(Y_{T,post}-Y_{T,pre})-(Y_{C,post}-Y_{C,pre})). Parallel trends: nếu không có policy, hai groups sẽ có outcome trends tương tự theo counterfactual. Threats: concurrent market-specific campaign/shock, composition change, anticipation, spillover, measurement change, differential trends, staggered heterogeneous effects. Pre-trend test không significant không chứng minh parallel trends; power có thể thấp và post period vẫn khác. Campaign riêng ở treated market confounds policy effect. Staggered adoption cần estimator tránh problematic TWFE weighting/negative weights khi effects heterogeneous; xem group-time effects. Placebo date/pre-period, alternative comparison groups, event-study sensitivity. Conclusion: “DiD estimate là change relative to comparison group, causal interpretation phụ thuộc parallel trends, no concurrent differential shocks và stable measurement.”

**Bài F.** IV: relevance lottery ảnh hưởng credits/spend; independence lottery assignment độc lập potential outcomes; exclusion lottery chỉ ảnh hưởng bookings qua spend/credits; monotonicity không có defiers theo treatment definition. Lottery có thể randomize assignment nhưng cần kiểm tra implementation và attrition. Exclusion violation: credits làm tăng brand visibility/price discounts hoặc cashflow trực tiếp ngoài spend exposure đã định nghĩa. IV thường ước lượng LATE cho compliers. RDD: running variable store score; cutoff80. Cần continuity of potential outcomes/covariates tại cutoff và không manipulation precise; không có intervention khác cùng cutoff. Local vì so stores gần80. Check density/manipulation test, heaping, covariate continuity và bandwidth robustness.

**Bài G.** (e^{-0,4}\approx0,67), conditional odds ratio khoảng0,67, nghĩa odds churn thấp hơn khoảng33% theo model khi giữ covariates cố định; không nói probability giảm40%. Odds ratio khác risk ratio vì odds=p/(1−p). Non-collapsibility khiến conditional OR có thể khác marginal OR dù không confounding. Risk difference: standardized predicted risks/treatment contrast trên population, interval và estimand. AUC cao là prediction discrimination, không chứng minh causal effect. Calibration: reliability plot, calibration slope/intercept, Brier score trên holdout. Câu đúng: “Trong logistic model, treatment có conditional odds ratio xấp xỉ0,67; causal interpretation phụ thuộc assignment, covariates và design.”

**Bài H.** Lỗi: (1) coefficient bị gọi là causal; (2) sai cách nói “tạo thêm”; (3) bỏ unit/time/population; (4) R-squared không chứng minh causality; (5) baseline demand proxy không bảo đảm loại hết confounding; (6) reverse causality; (7) omitted variables; (8) time trends/serial correlation; (9) model specification/measurement; (10) thêm tất cả controls có thể overadjust/collider; (11) p-value shopping/multiple testing; (12) chưa có counterfactual; (13) không xem incremental margin/guardrails; (14) không có uncertainty. Raw8,2 là slope association gộp; adjusted1,0 là within-demand-stratum association trong fixture. Assumptions thiếu: exchangeability, positivity, consistency, no interference, correct timing/measurement/model. Design: randomized geo/audience holdout, define spend treatment, ITT, mature booking window; nếu không thể, quasi-experiment có assignment rule thuyết phục. Primary outcome incremental bookings/margin; guardrails CAC, cancellation/refund, quality, budget cap. Memo mẫu: “Ad spend và bookings có association dương trong tám tuần quan sát; raw OLS slope là8,2 bookings/triệu VND. Khi đưa baseline demand vào model, slope còn1,0, cho thấy phần lớn raw association đi cùng khác biệt demand giữa các tuần. Cả hai hệ số đều là observational associations và chưa chứng minh incremental effect. Trước khi tăng ngân sách, cần kiểm tra seasonality, pricing, inventory, targeting và reverse causality. Đề xuất chạy holdout theo market/audience, pre-specify incremental margin cùng guardrails và theo dõi outcome đã mature. Chỉ mở rộng khi experiment diagnostics và business case đạt.”

</details>

## 12. Ghi nhớ

- Correlation mô tả hai biến cùng thay đổi; regression coefficient mô tả association theo model; causal effect so sánh outcome dưới intervention với counterfactual.
- Hệ số hồi quy không tự là tác động nhân quả dù p-value nhỏ, R-squared cao hoặc model fit tốt.
- Confounding, omitted variables, reverse causality, simultaneity, selection/collider bias và measurement error có thể làm association gây hiểu lầm.
- Thêm controls không phải giải pháp tự động; cần xác định covariate là pre-treatment confounder, mediator, collider hay biến không liên quan.
- Fixed effects, matching, weighting và regression adjustment có assumptions riêng; tên phương pháp không bảo đảm causal validity.
- Randomized experiments, DiD, RDD và IV có thể hỗ trợ causal inference khi assignment mechanism và assumptions phù hợp.
- Đọc coefficient theo đúng scale/unit; logistic coefficient là log-odds, exponentiated coefficient là odds ratio, không phải risk difference.
- Báo population, unit, time horizon, estimate, uncertainty, assumptions và residual risks.
- Nếu chỉ có observational association, hãy dùng nó để mô tả hoặc hình thành hypothesis; đề xuất bằng chứng tiếp theo thay vì khẳng định nguyên nhân.

Trước khi viết “X làm Y tăng/giảm”, hãy tự hỏi: **“Nếu tôi can thiệp thay đổi X cho cùng một population, tôi có một counterfactual đáng tin để biết Y sẽ khác đi bao nhiêu không; hay tôi chỉ đang mô tả hai biến cùng thay đổi trong dữ liệu đã quan sát?”**




