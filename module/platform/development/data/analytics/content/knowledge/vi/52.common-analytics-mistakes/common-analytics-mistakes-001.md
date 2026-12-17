# Trả lời câu hỏi dễ đo thay vì câu hỏi quyết định cần biết

## Mục tiêu học tập

Trong chương **Sai lầm thường gặp** của module **DATA_ANALYTICS**, một phân tích có thể tính đúng mọi con số nhưng vẫn không giúp tổ chức ra quyết định. Lỗi thường bắt đầu từ lúc nhận yêu cầu: nhóm chọn câu hỏi nào có dữ liệu sẵn, metric nào dễ tạo dashboard hoặc chỉ số nào đang tăng, rồi coi câu trả lời đó là điều lãnh đạo cần biết.

Câu hỏi trọng tâm của bài:

> **Làm thế nào chuyển từ một chỉ số dễ đo sang câu hỏi quyết định thực sự, để phân tích trả lời điều cần biết trước khi chọn hành động?**

Sau bài, người học có thể:

1. Phân biệt câu hỏi đo lường, câu hỏi chẩn đoán, câu hỏi dự báo và câu hỏi quyết định.
2. Nhận diện vanity metrics, proxy metrics và metric có thể hành động.
3. Viết decision brief gồm quyết định, lựa chọn, người ra quyết định, thời hạn và ràng buộc.
4. Chuyển mục tiêu mơ hồ thành estimand, population, outcome, denominator và time window.
5. Xây metric tree nối hoạt động với kết quả kinh doanh.
6. Phân biệt correlation, attribution và causal effect.
7. Chọn descriptive analysis, experiment hoặc observational design phù hợp.
8. Đưa guardrails, chi phí, uncertainty và trade-offs vào quyết định.
9. Phát hiện khi metric tăng nhưng kết quả kinh doanh không cải thiện.
10. Viết SQL/Python/R để tính kết quả ở đúng unit và denominator.
11. Trình bày khuyến nghị có điều kiện, nêu rõ bằng chứng và giới hạn.
12. Hoàn thành **24 bài tập có đáp án** về chuyển câu hỏi đo lường thành câu hỏi quyết định.

> **Tất cả dữ liệu và con số trong bài là giả lập để học tập**, không phải số liệu vận hành thực tế. Ví dụ thử nghiệm marketing là một tình huống riêng, có assignment và outcome được giả định rõ. SPECIAL_NOTE được truyền rỗng; không có ràng buộc bổ sung riêng cho bài này.

## 1. Sai lầm bắt đầu từ câu hỏi sai

Một stakeholder hỏi: “Click-through rate (CTR) tháng này tăng chưa?” Analyst truy vấn dữ liệu, tạo chart và trả lời CTR tăng từ 4% lên 5%. Câu trả lời có thể chính xác, nhưng chưa cho biết tổ chức nên tăng ngân sách, đổi creative, giữ nguyên chiến dịch hay dừng kênh.

Câu hỏi dễ đo thường có những đặc điểm:

- Dữ liệu đã có sẵn trong dashboard.
- Metric có định nghĩa đơn giản và cập nhật nhanh.
- Có thể tạo chart trong thời gian ngắn.
- Kết quả trông tích cực hoặc dễ so sánh.
- Không cần biết người nhận sẽ làm gì với câu trả lời.

Câu hỏi quyết định đi xa hơn:

- Cần chọn giữa những hành động nào?
- Ai sẽ ra quyết định?
- Hạn chót là khi nào?
- Hành động nào có chi phí hoặc rủi ro?
- Kết quả nào sẽ khiến ta chọn phương án A thay vì B?
- Bằng chứng nào đủ mạnh để thay đổi hành động?

**Phân tích không kết thúc ở việc biết một con số.** Nó cần giúp người ra quyết định hiểu lựa chọn, hệ quả, độ bất định và điều kiện để hành động.

### 1.1. Bốn loại câu hỏi

| Loại câu hỏi | Mục đích | Ví dụ |
| --- | --- | --- |
| **Measurement — đo lường** | Điều gì đã xảy ra? | CTR tuần này là bao nhiêu? |
| **Diagnostic — chẩn đoán** | Điều gì có thể giải thích kết quả? | CTR tăng do creative, audience hay channel mix? |
| **Predictive — dự báo** | Điều gì có khả năng xảy ra? | Nếu tăng ngân sách 20%, booking volume có thể ra sao? |
| **Decision — quyết định** | Nên làm gì, với điều kiện nào? | Có nên chuyển ngân sách sang campaign mới để tăng paid bookings có lãi? |

Một câu hỏi quyết định thường cần cả ba loại câu hỏi trước đó. Tuy nhiên, không phải lúc nào cũng cần một mô hình phức tạp: đôi khi một phép đối soát đơn giản cho thấy metric hiện tại không đo đúng outcome.

### 1.2. Metric dễ đo không đồng nghĩa metric quan trọng

CTR, impressions, page views, app opens, time on page và số event thường dễ lấy. Chúng có thể hữu ích để chẩn đoán, nhưng tự thân không chứng minh:

- Người dùng hoàn tất booking.
- Booking được thanh toán.
- Booking không bị hủy hoặc hoàn tiền.
- Khách hàng có giá trị dài hạn.
- Chi phí thu hút khách hàng được thu hồi.
- Một thay đổi sản phẩm hoặc campaign tạo ra kết quả tăng thêm.

Một chỉ số có thể tăng vì tracking thay đổi, audience thay đổi, cách tính thay đổi hoặc người dùng thực hiện nhiều hành động trung gian hơn nhưng không tiến gần hơn tới kết quả cuối.

## 2. Câu hỏi đo lường và câu hỏi quyết định khác nhau thế nào?

Hãy so sánh:

| Câu hỏi dễ đo | Câu hỏi quyết định cần biết |
| --- | --- |
| CTR có tăng không? | Campaign có tạo thêm paid bookings với contribution margin đủ bù chi phí không? |
| App opens tăng bao nhiêu? | Có thêm account nào đạt activation đủ điều kiện và quay lại sử dụng không? |
| Số booking starts tăng không? | Có thêm completed bookings, sau khi tính cancellation và payment failure không? |
| Số tickets giảm không? | Người dùng giải quyết được vấn đề nhanh hơn mà không tăng contact lại hoặc giảm chất lượng hỗ trợ không? |
| Average order value tăng không? | Contribution profit trên eligible customer tăng hay chỉ có ít giao dịch giá trị lớn hơn? |
| Model accuracy tăng không? | Mô hình có cải thiện quyết định và lợi ích sau chi phí, sai số và tác động lên nhóm người dùng không? |
| Dashboard được xem nhiều hơn không? | Người dùng dashboard có đưa ra quyết định tốt hơn hoặc nhanh hơn không? |

Câu hỏi bên trái vẫn có thể là một phần của phân tích. Lỗi nằm ở việc dừng tại đó rồi tuyên bố đã giải quyết vấn đề bên phải.

## 3. Viết decision brief trước khi truy vấn dữ liệu

Một decision brief ngắn giúp analyst không chạy theo metric có sẵn.

### 3.1. Bảy thành phần cần có

1. **Decision:** Quyết định cụ thể cần đưa ra.
2. **Decision owner:** Người chịu trách nhiệm chọn phương án.
3. **Options:** Những lựa chọn khả thi, bao gồm không thay đổi.
4. **Deadline:** Khi nào phải quyết định?
5. **Success criteria:** Kết quả nào được xem là đủ tốt?
6. **Constraints/guardrails:** Ngân sách, rủi ro, chất lượng, trải nghiệm hoặc quy định nào không được vi phạm?
7. **Evidence needed:** Cần mô tả, dự báo hay ước lượng causal effect?

### 3.2. Ví dụ brief

| Thành phần | Ví dụ giả lập |
| --- | --- |
| Decision | Có mở rộng campaign mới sang toàn bộ eligible audience không? |
| Owner | Growth lead |
| Options | Mở rộng; giữ test; sửa campaign; dừng |
| Deadline | Trước chu kỳ ngân sách tiếp theo |
| Primary outcome | Incremental completed paid bookings trên mỗi eligible account |
| Economic criterion | Incremental contribution sau campaign cost phải dương |
| Guardrails | Cancellation, payment failure, complaint và support load |
| Evidence | Experiment/holdout nếu khả thi; funnel diagnostics để giải thích |
| Scope | Eligible accounts thuộc population đã định trước |
| Uncertainty | Effect estimate và confidence interval, không chỉ point estimate |

Brief này nói rõ lý do cần phân tích. CTR có thể xuất hiện trong phần diagnostic, nhưng không thay primary outcome.

### 3.3. Đặt câu hỏi phản hồi cho stakeholder

Khi yêu cầu chỉ là “làm dashboard CTR”, hỏi:

- Dashboard sẽ hỗ trợ quyết định nào?
- Nếu CTR tăng nhưng paid bookings không tăng, bạn sẽ làm gì?
- Nếu bookings tăng nhưng cancellation cũng tăng, điều gì quan trọng hơn?
- Có mức chi phí tối đa cho một incremental booking không?
- Có nhóm người dùng hoặc thời kỳ nào nằm ngoài phạm vi?
- Bạn cần câu trả lời mô tả hay cần biết campaign thực sự tạo ra thay đổi?

Nếu stakeholder chưa xác định được quyết định, analyst có thể đề xuất một câu hỏi hẹp hơn và ghi rõ giới hạn. Không nên tự suy diễn rằng metric dễ đo chính là mục tiêu.

## 4. Từ business outcome tới metric tree

Metric tree nối mục tiêu cấp cao với những thành phần có thể đo và hành động.

Ví dụ mục tiêu là **tăng contribution profit từ completed paid bookings**:

~~~mermaid
flowchart TD
    A["Contribution profit"] --> B["Incremental completed paid bookings"]
    A --> C["Contribution per completed booking"]
    B --> D["Eligible audience"]
    B --> E["Conversion to completed paid booking"]
    E --> F["Reached / impressions"]
    E --> G["Click-through"]
    E --> H["Booking start"]
    E --> I["Payment success"]
    E --> J["Cancellation / refund"]
    C --> K["Price and fee"]
    C --> L["Variable service cost"]
    C --> M["Incentive / discount"]
    A --> N["Campaign cost"]
~~~

CTR nằm trong cây, nhưng nó chỉ là một mắt xích. Một campaign có thể tăng click nhưng không cải thiện completed paid bookings hoặc contribution profit.

### 4.1. Phân biệt outcome, driver và guardrail

- **Outcome metric:** kết quả quyết định cần tối ưu, ví dụ incremental contribution.
- **Driver metric:** thành phần có thể tác động, ví dụ reach, CTR, booking start hoặc payment success.
- **Guardrail metric:** điều kiện không được làm xấu quá mức, ví dụ cancellation, complaint hoặc fraud.
- **Diagnostic metric:** giúp tìm nơi xảy ra vấn đề, ví dụ latency, missing events hoặc channel mix.

Không cần biến mọi driver thành primary KPI. Chọn ít primary outcomes, ghi guardrails trước khi phân tích và dùng diagnostic metrics để giải thích.

### 4.2. Không cộng hoặc lấy trung bình các metric không cùng grain

CTR là clicks/impressions. Booking conversion có thể là completed bookings/eligible accounts. Contribution là giá trị tiền trên một đơn vị. Chúng không thể cộng trực tiếp hoặc so sánh như cùng một tỷ lệ.

Luôn ghi:

- Numerator.
- Denominator.
- Unit of analysis.
- Population.
- Time window.
- Attribution/assignment rule.
- Currency/unit.
- As-of cutoff.

## 5. Worked example: CTR tăng nhưng quyết định vẫn chưa rõ

Giả sử team chạy một experiment ngẫu nhiên ở cấp account, chia đều eligible accounts vào control và treatment. Mỗi account có đúng một assignment; outcome được đo sau khi cohort đủ maturity.

**Fixture giả lập độc lập:**

| Metric | Control | Treatment |
| --- | ---: | ---: |
| Eligible accounts | 5.000 | 5.000 |
| Delivered impressions | 5.000 | 5.000 |
| Accounts clicked | 1.000 | 1.250 |
| Booking starts | 300 | 360 |
| Completed paid bookings | 250 | 300 |
| Cancelled bookings | 20 | 36 |
| Incremental campaign cost | 0 VND | 12.000.000 VND |

Giả định thêm cho ví dụ kinh tế:

- Contribution margin trên một completed paid booking là **300.000 VND**, sau variable costs nhưng trước campaign cost.
- Treatment cost **12.000.000 VND** là chi phí tăng thêm của campaign.
- Chưa định giá riêng chi phí cancellation, support load, long-term retention hoặc các guardrails khác.
- Trong fixture này, mỗi eligible account nhận đúng một impression và có tối đa một click; vì vậy clicks/impressions cũng bằng clicked accounts/eligible accounts. Nếu có nhiều impressions hoặc clicks lặp, phải tính CTR từ impression/click events đúng grain.

### 5.1. Tính các tỷ lệ

CTR trong fixture (mỗi eligible account nhận đúng một impression):

\[
CTR_{control}=\frac{1.000}{5.000}=20\%.
\]

\[
CTR_{treatment}=\frac{1.250}{5.000}=25\%.
\]

Chênh lệch click rate là **+5 điểm phần trăm**.

Completed paid booking rate trên eligible accounts:

\[
CR_{control}=\frac{250}{5.000}=5\%.
\]

\[
CR_{treatment}=\frac{300}{5.000}=6\%.
\]

Chênh lệch là **+1 điểm phần trăm**, tương đương relative lift **20%** so với control. Đây mới là outcome gần với quyết định kinh doanh hơn CTR.

Booking-start rate:

- Control: \(300/5.000=6\%\).
- Treatment: \(360/5.000=7,2\%\).

Completion per booking start:

- Control: \(250/300=83,33\%\).
- Treatment: \(300/360=83,33\%\).

Cancellation per booking start:

- Control: \(20/300=6,67\%\).
- Treatment: \(36/360=10\%\).

Treatment tăng completed booking rate, nhưng cancellation rate trong booking starts cũng cao hơn. Đây là guardrail cần điều tra, không thể bỏ qua chỉ vì primary outcome tăng.

### 5.2. Ước lượng giá trị kinh tế

Với 5.000 treatment accounts, nếu conversion bằng control thì số completed bookings kỳ vọng theo baseline là:

\[
5.000\times 5\%=250.
\]

Treatment quan sát được 300 completed bookings, nên point estimate incremental bookings là:

\[
300-250=\boxed{50}.
\]

Incremental contribution trước campaign cost:

\[
50\times 300.000=15.000.000\text{ VND}.
\]

Net contribution ước lượng sau campaign cost:

\[
15.000.000-12.000.000
=\boxed{3.000.000\text{ VND}}.
\]

Đây là point estimate trên giả định margin và chi phí đã cho. Chưa tính uncertainty, cancellation costs, support costs hoặc tác động dài hạn. Không được xem 3 triệu VND là lợi nhuận chắc chắn.

### 5.3. Vì sao CTR chưa trả lời quyết định?

Nếu chỉ báo CTR tăng từ 20% lên 25%, người nhận có thể muốn mở rộng campaign ngay. Nhưng câu hỏi quyết định còn cần biết:

- Completed paid bookings có tăng không?
- Effect có đủ chắc chắn hay chỉ là dao động mẫu?
- Contribution sau toàn bộ chi phí có dương không?
- Cancellation tăng có làm mất lợi ích không?
- Kết quả có ổn định theo cohort/channel không?
- Có lỗi assignment, tracking hoặc maturity không?
- Population test có đại diện cho audience mở rộng không?

Một recommendation phù hợp có thể là: **“Treatment có point estimate tăng 1 pp về completed paid booking rate và net contribution giả lập +3 triệu VND; trước khi mở rộng, cần kiểm tra confidence interval, cancellation guardrail, chi phí hậu mãi và tính đại diện của population.”**

Đó là câu trả lời phục vụ quyết định, không chỉ báo cáo một metric tích cực.


## 6. Proxy metrics: chỉ số thay thế có thể đánh lạc hướng

Một **proxy metric** đại diện gián tiếp cho outcome khó đo. Proxy có thể cần thiết khi outcome cuối đến trễ hoặc tốn chi phí thu thập, nhưng phải kiểm tra nó có liên hệ đủ tốt với mục tiêu trong bối cảnh hiện tại không.

Ví dụ:

- App open là proxy cho engagement.
- Booking start là proxy cho purchase intent.
- Click là proxy cho sự quan tâm.
- Time on page là proxy cho mức độ đọc.
- Model accuracy là proxy cho chất lượng dự báo trong một số điều kiện.

Không có proxy nào tự động đúng. App opens có thể tăng vì notification gây tò mò nhưng không tạo thêm giá trị. Time on page có thể tăng vì người dùng khó tìm thông tin. Booking starts tăng nhưng payment failures cũng tăng.

### 6.1. Kiểm tra construct validity

Trước khi dùng proxy, hỏi:

1. Khái niệm cần đo là gì?
2. Proxy phản ánh khía cạnh nào của khái niệm?
3. Proxy có bỏ sót outcome quan trọng không?
4. Proxy có thể tăng trong khi outcome xấu đi không?
5. Quan hệ proxy–outcome có ổn định theo channel, segment và thời gian không?
6. Có thể kiểm tra bằng một outcome trực tiếp hoặc sample audit không?

### 6.2. Proxy không thay thế outcome vô thời hạn

Nếu completed booking chỉ có sau vài ngày, có thể dùng booking start làm early indicator. Nhưng phải:

- Gắn nhãn provisional.
- Theo dõi conversion từ start tới completion.
- Kiểm tra cancellation/payment failure.
- Backtest mối quan hệ proxy với outcome cuối.
- Không dùng proxy làm mục tiêu duy nhất nếu incentive có thể khiến hành vi bị thao túng.

### 6.3. Goodhart’s law trong vận hành metric

Khi một proxy trở thành mục tiêu thưởng/phạt, người thực hiện có thể tối ưu chính proxy thay vì mục tiêu ban đầu.

Ví dụ, nếu chỉ thưởng theo click count:

- Creative giật gân có thể kéo nhiều click nhưng ít booking.
- Audience có click propensity cao nhưng không đủ điều kiện có thể được ưu tiên.
- Click lặp hoặc bot có thể làm metric tăng.
- Team có thể tối ưu cách tracking thay vì trải nghiệm thực.

Giảm rủi ro bằng cách kết hợp outcome, guardrails, quality checks và review hành vi phát sinh. Không dùng một metric duy nhất để đại diện toàn bộ giá trị.

## 7. Attribution không đồng nghĩa incrementality

**Attribution** gán credit cho một channel/campaign theo rule. **Incrementality** hỏi điều gì đã xảy ra thêm vì hành động đó so với điều sẽ xảy ra nếu không có hành động.

Ví dụ: một user nhìn thấy quảng cáo rồi đặt booking. Last-click attribution có thể gán booking cho quảng cáo, nhưng user có thể đã đặt booking dù không thấy quảng cáo.

### 7.1. Những câu hỏi khác nhau

| Câu hỏi | Loại bằng chứng |
| --- | --- |
| Bao nhiêu booking được last-click gán cho campaign? | Attribution report |
| Những người exposed có conversion rate bao nhiêu? | Descriptive exposed cohort |
| Campaign có làm tăng conversion so với không campaign? | Causal design/experiment |
| Nếu mở rộng ngân sách, kết quả tương lai có thể ra sao? | Forecast/scenario, có uncertainty |
| Có nên mở rộng campaign? | Decision analysis kết hợp causal estimate, economics và guardrails |

Không gọi attributed bookings là incremental bookings nếu chưa có thiết kế nhận diện causal effect.

### 7.2. Vì sao exposed và non-exposed có thể khác nhau?

Người nhìn thấy quảng cáo có thể vốn đã:

- Có intent cao hơn.
- Truy cập ứng dụng thường xuyên hơn.
- Nằm trong khu vực campaign được chọn.
- Dùng thiết bị có tracking tốt hơn.
- Có khả năng thanh toán cao hơn.
- Được campaign delivery algorithm ưu tiên.

So sánh conversion giữa exposed và non-exposed không tự tách được các khác biệt này.

## 8. Denominator và population: câu trả lời đúng cho sai nhóm vẫn sai

Một metric có thể được tính đúng nhưng dùng population không phù hợp với quyết định.

Ví dụ:

- Clicks / impressions trả lời tỷ lệ click trên impressions, không phải conversion trên eligible users.
- Completed bookings / booking starts trả lời completion funnel, không phải xác suất một eligible account hoàn tất booking.
- Paid bookings / all accounts có thể sai nếu nhiều accounts không có cơ hội đặt booking trong kỳ.
- Average revenue per active user có thể bỏ người inactive và tạo selection bias.

### 8.1. Ghi denominator trong metric contract

Mỗi tỷ lệ cần ghi:

- Entity trong denominator.
- Điều kiện eligibility.
- Khoảng thời gian.
- Cohort/time anchor.
- Outcome window.
- Cách xử lý duplicates.
- Missing/unobserved outcomes.
- Maturity/censoring.
- Filter và exclusion.

### 8.2. Tránh survivor bias

Nếu chỉ phân tích người còn active vào cuối kỳ, ta đã điều kiện hóa trên một outcome có thể liên quan tới treatment hoặc behavior. Những người rời đi sớm bị loại khỏi denominator, làm metric có vẻ tốt hơn.

Dùng population được xác định tại thời điểm đủ điều kiện hoặc assignment, giữ cả người không có outcome quan sát được và phân biệt failure với missingness.

### 8.3. Outcome maturity

Nếu activation window là 7 ngày, account mới eligible hôm qua chưa thể bị gắn failure hôm nay. Chỉ đưa cohort đủ cửa sổ quan sát vào final metric, hoặc dùng phương pháp xử lý censoring phù hợp. Ghi as-of cutoff và ingestion buffer để tránh nhầm late events với không có event.

## 9. Descriptive evidence hay causal evidence?

Một câu hỏi đo lường thường cần descriptive analysis. Câu hỏi “hành động X có gây ra kết quả Y không?” cần thiết kế causal phù hợp.

### 9.1. Bốn mức kết luận

| Mức | Cách diễn đạt | Ví dụ |
| --- | --- | --- |
| **Observed** | Dữ liệu ghi nhận điều gì | CTR treatment là 25% |
| **Associated** | Hai biến cùng thay đổi | Exposed accounts có conversion cao hơn |
| **Predictive** | Mô hình dự báo điều gì | Model dự báo 6% conversion trong cohort kế tiếp |
| **Causal** | Thay đổi outcome do intervention | Randomized test ước lượng treatment tăng conversion 1 pp |

Không chuyển từ observed sang causal chỉ vì metric thay đổi sau khi release hoặc campaign.

### 9.2. Chọn thiết kế theo câu hỏi

- **Randomized experiment:** khi có thể phân bổ treatment/control và kiểm soát contamination.
- **Holdout:** khi cần đo incrementality của campaign hoặc feature.
- **Difference-in-differences:** khi có treatment/control groups và assumptions như parallel trends hợp lý.
- **Interrupted time series:** khi có thời điểm can thiệp rõ, nhiều quan sát trước/sau và không có shock đồng thời không xử lý được.
- **Matching/weighting/regression adjustment:** khi dùng observational data; cần assumptions về confounding và overlap.
- **Descriptive cohort analysis:** khi chỉ cần mô tả pattern, không tuyên bố tác động nhân quả.

Không chọn phương pháp theo việc nó cho ra một con số thuận tiện. Chọn theo cơ chế tạo dữ liệu, estimand, assumptions và quyết định.

### 9.3. Tránh post-treatment adjustment

Nếu treatment có thể làm thay đổi một biến trung gian, điều chỉnh cho biến đó có thể loại bỏ một phần treatment effect hoặc tạo bias. Trước khi thêm covariate vào regression, xác định nó là pre-treatment confounder, mediator, collider hay outcome descendant. Không thêm mọi cột sẵn có vào mô hình.

## 10. Segment analysis và Simpson’s paradox

Một overall rate có thể đổi vì hiệu suất trong từng nhóm đổi, vì tỷ trọng nhóm đổi hoặc cả hai.

Ví dụ giả lập:

| Segment | Period A | Period B |
| --- | ---: | ---: |
| High-intent conversion | 80/100 = 80% | 85/100 = 85% |
| Low-intent conversion | 10/100 = 10% | 15/100 = 15% |

Cả hai segment đều tăng 5 pp. Nhưng nếu tỷ trọng High-intent giảm mạnh và Low-intent tăng, overall conversion có thể giảm.

### 10.1. Review composition trước khi khuyến nghị

- Tính rate trong từng segment.
- Tính segment weights trong population.
- Chuẩn hóa theo một bộ weights tham chiếu khi phù hợp.
- Phân rã mix effect và within-segment effect.
- Nêu reference weights và assumptions.
- Không diễn giải decomposition mô tả như causal effect.

### 10.2. Segment phải có ý nghĩa với quyết định

Không chia 100 segment chỉ vì dữ liệu cho phép. Chọn segment theo hypothesis/decision, kiểm sample size, multiple comparisons và stability. Segment nhỏ có thể tạo kết quả cực đoan nhưng không actionable hoặc không đủ an toàn để công bố.

## 11. Đưa economics và trade-offs vào phân tích

Một chỉ số tăng chưa chắc là một quyết định tốt. Decision analysis cần xét lợi ích tăng thêm, chi phí tăng thêm, rủi ro và phương án thay thế.

### 11.1. Incremental value

Một cấu trúc đơn giản:

\[
\text{Net incremental value}
=
\text{Incremental contribution}
-
\text{Incremental cost}
-
\text{Incremental risk cost}.
\]

Tùy bài toán, có thể cần tính:

- Contribution margin, không chỉ gross revenue.
- Discount/subsidy.
- Payment processing/refund/cancellation cost.
- Support/operations cost.
- Fraud/loss.
- Cost of capital hoặc opportunity cost.
- Long-term retention/value.
- Cost of rollout và maintenance.

Không cộng doanh thu, bookings và user counts vào một con số lợi ích nếu chưa có quy tắc định giá rõ.

### 11.2. Decision threshold

Trước khi xem kết quả, xác định điều kiện hành động, ví dụ:

- Incremental contribution kỳ vọng dương.
- Lower confidence bound vượt một ngưỡng tối thiểu nếu rủi ro cao.
- Cancellation không tăng quá tolerance.
- Không có deterioration nghiêm trọng ở nhóm quan trọng.
- Chi phí triển khai nằm trong ngân sách.
- Có khả năng rollback/monitor sau rollout.

Threshold cần được owner thống nhất; analyst không tự đặt sau khi nhìn kết quả để làm recommendation dễ được chấp thuận.

### 11.3. Không chỉ tối ưu average

Một campaign có thể tăng average contribution nhưng gây thiệt hại cho một nhóm hoặc làm trải nghiệm xấu đi ở một segment. Kiểm distribution, guardrails và heterogeneity, không chỉ average effect.

## 12. Uncertainty và value of information

Point estimate không phải sự thật chắc chắn. Một quyết định tốt cần biết độ bất định và hậu quả nếu chọn sai.

### 12.1. Những nguồn uncertainty

- Sampling uncertainty.
- Measurement error.
- Missing data.
- Attribution/assignment error.
- Model uncertainty.
- Future demand/seasonality.
- Cost assumptions.
- External shocks.
- Generalizability từ test population sang rollout population.

### 12.2. Trình bày estimate cùng uncertainty

Với treatment/control, báo:

- Numerator/denominator từng arm.
- Absolute difference (pp).
- Relative difference (%) nếu hữu ích.
- Confidence interval hoặc uncertainty interval.
- Primary metric và guardrails.
- Maturity/censoring.
- Analysis population và assignment unit.

Không chỉ báo p-value, không chỉ báo uplift tương đối, và không giấu khoảng tin cậy rộng.

### 12.3. Value of information

Nếu quyết định khó đảo ngược hoặc chi phí sai cao, thu thập thêm bằng chứng có thể đáng giá. Ví dụ:

- Tiếp tục experiment để tăng precision.
- Chạy holdout ở population mới.
- Đo cancellation/support cost.
- Kiểm tracking coverage.
- Theo dõi retention dài hơn.

Nếu quyết định nhỏ, dễ rollback và rủi ro thấp, một pilot giới hạn có thể hợp lý hơn việc trì hoãn vô thời hạn. Phân tích cần nêu chi phí chờ đợi và giá trị thông tin của bước tiếp theo.


## 13. Chọn phương pháp theo câu hỏi cần trả lời

| Câu hỏi | Phương pháp phù hợp | Giới hạn cần nói |
| --- | --- | --- |
| Metric hiện tại là bao nhiêu? | Descriptive aggregation | Không giải thích nguyên nhân |
| Metric thay đổi ở đâu? | Cohort/segment decomposition | Segment mix có thể gây đảo chiều |
| Vì sao funnel rơi ở bước nào? | Funnel diagnostics, event QA | Không tự chứng minh nguyên nhân |
| Nếu xu hướng tiếp tục thì sao? | Forecasting/scenario analysis | Phụ thuộc giả định và dữ liệu tương lai |
| Campaign có tạo incrementality? | Randomized experiment/holdout | Cần assignment, maturity, power và guardrails |
| Không thể randomize thì sao? | Quasi-experimental/observational design | Cần nêu assumptions và sensitivity |
| Có nên mở rộng? | Decision analysis/economics | Cần threshold, uncertainty và rollout risk |

Không dùng machine learning để trả lời câu hỏi chỉ cần một phép tính. Không dùng dashboard descriptive để tuyên bố causal impact. Chọn công cụ theo bằng chứng cần thiết, không theo độ phức tạp của công cụ.

## 14. SQL: tính outcome gắn với assignment, không dừng ở click

Ví dụ PostgreSQL dưới đây giả định experiment được randomize ở cấp account, mỗi eligible account có một assignment duy nhất và tối đa một booking outcome trong cửa sổ quan sát. Các bảng outcome có thể có nhiều event rows; dùng EXISTS để tạo flags ở grain account.

Trước khi chạy, kiểm tra experiment_assignments có đúng một row trên mỗi account trong experiment. Query trả account click rate; nó chỉ bằng CTR theo impressions trong trường hợp fixture có đúng một delivered impression trên mỗi eligible account.

~~~sql
WITH eligible AS (
    SELECT
        account_key,
        variant,
        assigned_at
    FROM analytics.experiment_assignments
    WHERE experiment_id = :experiment_id
      AND eligible = TRUE
      AND assigned_at >= :start_at
      AND assigned_at < :end_at
      AND assigned_at + INTERVAL '7 days' <= :as_of_utc
),
account_outcomes AS (
    SELECT
        e.account_key,
        e.variant,
        CASE WHEN EXISTS (
            SELECT 1
            FROM analytics.product_events AS p
            WHERE p.account_key=e.account_key
              AND p.event_name='campaign_click'
              AND p.event_at >= e.assigned_at
              AND p.event_at < e.assigned_at + INTERVAL '7 days'
        ) THEN 1 ELSE 0 END AS clicked,
        CASE WHEN EXISTS (
            SELECT 1
            FROM analytics.bookings AS b
            WHERE b.account_key=e.account_key
              AND b.created_at >= e.assigned_at
              AND b.created_at < e.assigned_at + INTERVAL '7 days'
              AND b.status_as_of='paid'
              AND b.paid_at >= e.assigned_at
              AND b.paid_at < e.assigned_at + INTERVAL '7 days'
        ) THEN 1 ELSE 0 END AS completed_paid,
        CASE WHEN EXISTS (
            SELECT 1
            FROM analytics.bookings AS b
            WHERE b.account_key=e.account_key
              AND b.created_at >= e.assigned_at
              AND b.created_at < e.assigned_at + INTERVAL '7 days'
              AND b.status_as_of='cancelled'
              AND b.cancelled_at >= e.assigned_at
              AND b.cancelled_at < e.assigned_at + INTERVAL '7 days'
        ) THEN 1 ELSE 0 END AS cancelled,
        CASE WHEN EXISTS (
            SELECT 1
            FROM analytics.bookings AS b
            WHERE b.account_key=e.account_key
              AND b.created_at >= e.assigned_at
              AND b.created_at < e.assigned_at + INTERVAL '7 days'
        ) THEN 1 ELSE 0 END AS booking_started
    FROM eligible AS e
),
summary AS (
    SELECT
        variant,
        COUNT(*) AS eligible_accounts,
        SUM(clicked) AS clicked_accounts,
        SUM(booking_started) AS booking_start_accounts,
        SUM(completed_paid) AS completed_paid_accounts,
        SUM(cancelled) AS cancelled_accounts
    FROM account_outcomes
    GROUP BY variant
),
cost_by_variant AS (
    SELECT variant, SUM(incremental_cost_vnd) AS campaign_cost_vnd
    FROM analytics.experiment_costs
    WHERE experiment_id = :experiment_id
    GROUP BY variant
)
SELECT
    s.variant,
    s.eligible_accounts,
    s.clicked_accounts,
    s.booking_start_accounts,
    s.completed_paid_accounts,
    s.cancelled_accounts,
    s.clicked_accounts::DECIMAL
        / NULLIF(s.eligible_accounts,0) AS click_rate,
    s.completed_paid_accounts::DECIMAL
        / NULLIF(s.eligible_accounts,0) AS paid_booking_rate,
    s.cancelled_accounts::DECIMAL
        / NULLIF(s.booking_start_accounts,0) AS cancellation_rate,
    COALESCE(c.campaign_cost_vnd,0) AS campaign_cost_vnd
FROM summary AS s
LEFT JOIN cost_by_variant AS c USING(variant)
ORDER BY s.variant;
~~~

Các placeholder :experiment_id, :start_at, :end_at và :as_of_utc phải được bind an toàn bởi SQL client/BI tool, không nối chuỗi đầu vào trực tiếp. Trong production, cần kiểm assignment uniqueness, variant allocation, status as-of, eligibility, event deduplication và cohort maturity.

Query trên dùng một booking tối đa trên mỗi account theo giả định của fixture. Nếu account có thể có nhiều bookings, đổi outcome thành số booking IDs distinct hoặc định nghĩa primary outcome khác; không dùng EXISTS để âm thầm biến booking count thành account conversion mà không đổi metric contract.

## 15. Python/pandas: tính đúng metric và so sánh theo quyết định

Fixture dưới đây chứa **số tổng hợp theo arm**, không phải row-level data của người dùng. Các con số khớp với bảng ở mục 5.

~~~python
import pandas as pd

arms = pd.DataFrame([
    {
        "variant": "control",
        "eligible": 5000,
        "impressions": 5000,
        "clicked": 1000,
        "booking_started": 300,
        "completed_paid": 250,
        "cancelled": 20,
        "campaign_cost_vnd": 0
    },
    {
        "variant": "treatment",
        "eligible": 5000,
        "impressions": 5000,
        "clicked": 1250,
        "booking_started": 360,
        "completed_paid": 300,
        "cancelled": 36,
        "campaign_cost_vnd": 12_000_000
    }
])

assert arms["variant"].is_unique
assert (arms["eligible"] > 0).all()
assert (arms["completed_paid"] <= arms["booking_started"]).all()
assert (arms["cancelled"] <= arms["booking_started"]).all()

arms["click_rate"] = arms["clicked"] / arms["impressions"]
arms["paid_booking_rate"] = (
    arms["completed_paid"] / arms["eligible"]
)
arms["completion_per_start"] = (
    arms["completed_paid"] / arms["booking_started"]
)
arms["cancellation_rate"] = (
    arms["cancelled"] / arms["booking_started"]
)

control = arms.set_index("variant").loc["control"]
treatment = arms.set_index("variant").loc["treatment"]

absolute_lift = (
    treatment["paid_booking_rate"] - control["paid_booking_rate"]
)
relative_lift = absolute_lift / control["paid_booking_rate"]
incremental_bookings = (
    treatment["eligible"] * absolute_lift
)
incremental_contribution = incremental_bookings * 300_000
net_contribution = (
    incremental_contribution - treatment["campaign_cost_vnd"]
)

assert abs(arms.loc[0,"click_rate"] - 0.20) < 1e-12
assert abs(arms.loc[1,"click_rate"] - 0.25) < 1e-12
assert abs(absolute_lift - 0.01) < 1e-12
assert abs(relative_lift - 0.20) < 1e-12
assert abs(incremental_bookings - 50) < 1e-9
assert abs(incremental_contribution - 15_000_000) < 1e-6
assert abs(net_contribution - 3_000_000) < 1e-6

print(arms)
print({
    "absolute_lift_pp": absolute_lift * 100,
    "relative_lift_pct": relative_lift * 100,
    "incremental_bookings_point_estimate": incremental_bookings,
    "net_contribution_vnd_before_unmodeled_costs": net_contribution
})
~~~

Đây là phép tính point estimate. Trước khi ra quyết định, bổ sung confidence interval/uncertainty, kiểm tra guardrails và xác nhận margin/cost assumptions với owner.

## 16. Base R: kiểm tra cùng logic

~~~r
arms <- data.frame(
  variant=c("control","treatment"),
  eligible=c(5000,5000),
  impressions=c(5000,5000),
  clicked=c(1000,1250),
  booking_started=c(300,360),
  completed_paid=c(250,300),
  cancelled=c(20,36),
  campaign_cost_vnd=c(0,12000000)
)

stopifnot(
  !anyDuplicated(arms$variant),
  all(arms$eligible>0),
  all(arms$completed_paid<=arms$booking_started),
  all(arms$cancelled<=arms$booking_started)
)

arms$click_rate <- arms$clicked/arms$impressions
arms$paid_booking_rate <- arms$completed_paid/arms$eligible
arms$completion_per_start <- (
  arms$completed_paid/arms$booking_started
)
arms$cancellation_rate <- (
  arms$cancelled/arms$booking_started
)

control <- arms[arms$variant=="control",]
treatment <- arms[arms$variant=="treatment",]

absolute_lift <- (
  treatment$paid_booking_rate-control$paid_booking_rate
)
relative_lift <- absolute_lift/control$paid_booking_rate
incremental_bookings <- treatment$eligible*absolute_lift
incremental_contribution <- incremental_bookings*300000
net_contribution <- (
  incremental_contribution-treatment$campaign_cost_vnd
)

stopifnot(
  abs(control$click_rate-0.20)<1e-12,
  abs(treatment$click_rate-0.25)<1e-12,
  abs(absolute_lift-0.01)<1e-12,
  abs(incremental_bookings-50)<1e-9,
  abs(incremental_contribution-15000000)<1e-6,
  abs(net_contribution-3000000)<1e-6
)

print(arms)
print(c(
  absolute_lift_pp=absolute_lift*100,
  relative_lift_pct=relative_lift*100,
  incremental_bookings=incremental_bookings,
  net_contribution_vnd=net_contribution
))
~~~

Khi SQL, Python và R được dùng để đối soát, chúng cần cùng metric contract, population, snapshot và denominator. Ba công cụ cho cùng một con số không phải ba nguồn dữ liệu độc lập; lỗi định nghĩa chung vẫn có thể lặp lại ở cả ba.


## 17. Từ kết quả phân tích tới recommendation

Một recommendation hữu ích không chỉ nói “nên làm X”. Nó giải thích tại sao X phù hợp với mục tiêu, bằng chứng nào hỗ trợ, điều gì có thể làm khuyến nghị sai và ai sẽ theo dõi sau khi hành động.

### 17.1. Cấu trúc recommendation

1. **Decision:** hành động được đề xuất.
2. **Expected outcome:** metric quyết định sẽ thay đổi như thế nào.
3. **Evidence:** số liệu, thiết kế, population và thời gian.
4. **Uncertainty:** khoảng tin cậy, giả định, dữ liệu thiếu.
5. **Trade-offs:** chi phí, guardrails và nhóm chịu ảnh hưởng.
6. **Conditions:** điều kiện để mở rộng, dừng hoặc rollback.
7. **Next step:** phép kiểm hoặc pilot tiếp theo.
8. **Owner/time:** người chịu trách nhiệm và thời hạn review.

### 17.2. Ví dụ recommendation theo fixture

> “Chưa mở rộng campaign ra toàn bộ audience ngay. Trong experiment giả lập 5.000 eligible accounts mỗi arm, treatment tăng completed paid booking rate từ 5% lên 6% (+1 pp; relative +20%), với point estimate khoảng 50 incremental bookings trên quy mô treatment. Ở margin giả định 300.000 VND/booking và campaign cost 12 triệu VND, net contribution point estimate là +3 triệu VND trước các chi phí chưa mô hình hóa. Tuy nhiên cancellation per booking start tăng từ 6,67% lên 10%. Trước khi rollout, cần kiểm confidence interval, nguyên nhân cancellation, support/refund costs và tính đại diện của test population. Nếu primary effect vẫn đủ tốt và guardrails nằm trong ngưỡng đã thống nhất, mở rộng theo từng đợt có monitoring và rollback.”

Đây là ví dụ minh họa cách viết có điều kiện, không phải khuyến nghị vận hành thật. Recommendation không che giấu chỉ số bất lợi và không biến point estimate thành kết quả chắc chắn.

### 17.3. Khi bằng chứng chưa đủ

Có thể trả lời:

- “Chúng ta biết CTR tăng, nhưng chưa biết campaign có tạo thêm paid bookings.”
- “Data hiện tại đủ mô tả funnel, chưa đủ nhận diện causal effect.”
- “Cần thêm holdout hoặc thiết kế quasi-experimental.”
- “Cancellation cost chưa có nên chưa thể kết luận net contribution.”
- “Cohort chưa đủ maturity; kết quả hiện tại là provisional.”

Nói rõ điều chưa biết giúp người ra quyết định chọn bước tiếp theo; không phải dấu hiệu phân tích thất bại.

## 18. Khi stakeholder chỉ yêu cầu metric hoặc dashboard

Không phải mọi yêu cầu đều cần tranh luận dài. Có thể cung cấp metric được hỏi, đồng thời xác định rõ metric đó trả lời phần nào và phần nào chưa được giải quyết.

### 18.1. Cách phản hồi bốn bước

1. **Confirm metric:** xác nhận định nghĩa và scope của metric được yêu cầu.
2. **Answer directly:** đưa số liệu và denominator đúng.
3. **State boundary:** nói rõ metric không cho biết điều gì.
4. **Connect to decision:** hỏi/đề xuất câu hỏi tiếp theo nếu người dùng cần quyết định.

Ví dụ:

> “CTR tuần này là 5%, tăng 1 pp so với tuần trước trên cùng định nghĩa impressions/clicks. Đây là thay đổi về click response; nó chưa cho biết paid booking hoặc contribution có tăng. Nếu mục tiêu là quyết định ngân sách campaign, chúng ta cần đối soát completed bookings, cancellation, cost và incremental effect.”

### 18.2. Không làm phức tạp mọi câu hỏi

Nếu người dùng chỉ cần một con số để theo dõi vận hành, hãy trả lời gọn. Nhưng nếu họ yêu cầu một quyết định như tăng ngân sách, thay đổi sản phẩm hoặc phân bổ nguồn lực, hãy làm rõ outcome và bằng chứng cần thiết.

## 19. Những lỗi thường gặp khi biến metric thành quyết định

| Lỗi | Hệ quả | Cách tránh |
| --- | --- | --- |
| Chọn metric vì dễ query | Phân tích không liên quan quyết định | Viết decision brief trước |
| Dùng vanity metric làm primary outcome | Tối ưu hành vi trung gian | Metric tree và outcome rõ |
| Nhầm attribution với incrementality | Gán nhầm credit cho campaign | Holdout/causal design |
| Chọn denominator thuận tiện | Rate không đại diện population | Metric contract và eligibility |
| Bỏ người không convert | Survivor/selection bias | Giữ population từ thời điểm đủ điều kiện |
| Cohort chưa mature | Gắn nhầm pending thành failure | Outcome window và as-of |
| Chỉ báo relative lift | Hiệu ứng có thể trông lớn | Báo absolute pp và baseline |
| Bỏ qua chi phí | Growth có thể phá margin | Contribution economics |
| Bỏ guardrails | Tăng outcome nhưng giảm quality | Predefine guardrails |
| Chỉ xem overall | Bỏ qua composition/heterogeneity | Segment và mix analysis |
| Chọn subgroup sau khi xem dữ liệu | False positives/multiple testing | Pre-specify và validate |
| Dùng model phức tạp để tạo vẻ chắc chắn | Khó audit, không tăng decision quality | Baseline và phương pháp vừa đủ |
| Không nêu uncertainty | Point estimate bị hiểu như sự thật | CI/sensitivity/scenario |
| Đặt threshold sau khi xem kết quả | Decision rule thiên lệch | Owner thống nhất trước |
| Không ghi action owner | Insight không chuyển thành hành động | Recommendation có owner/deadline |

## 20. Kiểm tra logic trước khi gửi kết quả

Trước khi chốt phân tích, tự hỏi:

### 20.1. Decision fit

- Quyết định cụ thể là gì?
- Ai ra quyết định và khi nào?
- Có các phương án nào, kể cả giữ nguyên?
- Kết quả nào sẽ thay đổi lựa chọn?
- Có constraint hoặc guardrail nào không?

### 20.2. Metric fit

- Metric có đại diện cho outcome cần biết?
- Numerator/denominator có đúng population?
- Unit of analysis có đúng assignment/decision unit?
- Time window và maturity có rõ?
- Proxy có thể tăng trong khi outcome xấu đi?

### 20.3. Evidence fit

- Đây là descriptive, predictive hay causal question?
- Thiết kế có phù hợp cơ chế tạo dữ liệu?
- Có selection, confounding, missingness hoặc tracking changes?
- Có uncertainty và sensitivity?
- Kết quả có generalize sang rollout population?

### 20.4. Action fit

- Lợi ích tăng thêm có lớn hơn chi phí/rủi ro?
- Guardrails có được đáp ứng?
- Có pilot/rollback plan?
- Có owner và thời hạn review?
- Điều gì sẽ khiến ta dừng hoặc đổi hướng?

## 21. Một decision analysis memo ngắn

Một trang memo thường đủ nếu tập trung đúng câu hỏi:

~~~text
DECISION
Quyết định cần đưa ra:
Decision owner:
Deadline:
Options (including no change):

BUSINESS OUTCOME
Primary outcome:
Population / unit:
Numerator / denominator:
Time window / as-of:
Guardrails:

EVIDENCE
Descriptive findings:
Causal/predictive evidence:
Effect size and uncertainty:
Data quality / maturity:
Alternative explanations:

ECONOMICS AND TRADE-OFFS
Incremental benefit:
Incremental cost:
Unmodeled costs:
Risks / affected segments:

RECOMMENDATION
Action:
Conditions / thresholds:
Monitoring:
Rollback criteria:
Next analysis:
Owner / due date:
~~~

Memo giúp tách ba điều thường bị trộn lẫn: **điều dữ liệu quan sát được, điều phương pháp cho phép suy luận và điều tổ chức quyết định làm**.

## 22. Bài tập thực hành

**Bài 1–24** sử dụng các tình huống giả lập trong bài. Các ví dụ về campaign, metric proxy và decision memo là tình huống riêng, không cộng dữ liệu với nhau.

### Bài 1 — Nhận diện câu hỏi sai

Stakeholder hỏi “CTR tăng chưa?” nhưng mục tiêu là quyết định có tăng ngân sách quảng cáo không. Viết lại câu hỏi quyết định cần trả lời.

### Bài 2 — Phân loại câu hỏi

Phân loại các câu sau thành measurement, diagnostic, predictive hoặc decision:
- CTR tuần này là bao nhiêu?
- Vì sao payment success giảm?
- Nếu tăng ngân sách 20%, bookings có thể thay đổi thế nào?
- Có nên mở rộng campaign mới?

### Bài 3 — Decision brief

Viết bảy thành phần của decision brief cho quyết định mở rộng campaign.

### Bài 4 — Vanity metric

Nêu ba lý do CTR có thể tăng mà business outcome không cải thiện.

### Bài 5 — Proxy validity

App opens được dùng làm proxy cho engagement. Nêu bốn kiểm tra trước khi dùng proxy này làm mục tiêu chính.

### Bài 6 — Metric tree

Vẽ hoặc mô tả metric tree cho mục tiêu tăng contribution profit từ completed paid bookings. Phân biệt outcome, drivers và guardrails.

### Bài 7 — Tính CTR

Với 1.000 clicks trên 5.000 eligible accounts, tính click rate. Vì sao đây không nhất thiết là CTR theo định nghĩa impressions?

### Bài 8 — Completed paid booking rate

Control có 250 completed paid bookings/5.000 eligible; treatment có 300/5.000. Tính rate mỗi arm, absolute lift và relative lift.

### Bài 9 — Funnel

Control có 300 booking starts, 250 completions; treatment có 360 starts, 300 completions. Tính completion per start và diễn giải.

### Bài 10 — Guardrail

Control có 20 cancellations/300 starts; treatment có 36/360 starts. Tính cancellation rate mỗi arm và nêu ý nghĩa đối với decision.

### Bài 11 — Economics

Với 50 incremental completed bookings, margin 300.000 VND mỗi booking và campaign cost 12.000.000 VND, tính net contribution point estimate. Nêu ít nhất hai khoản chưa được tính.

### Bài 12 — Attribution vs incrementality

Một booking được last-click gán cho campaign. Có thể gọi là incremental booking không? Giải thích và nêu một thiết kế đo phù hợp.

### Bài 13 — Denominator

Một analyst tính conversion bằng completed bookings/booking starts nhưng stakeholder muốn xác suất eligible account hoàn tất booking. Metric hiện tại trả lời gì và cần denominator nào?

### Bài 14 — Maturity

Activation window là 7 ngày. Cohort mới eligible hai ngày trước as-of. Có nên tính họ là non-activated không? Vì sao?

### Bài 15 — Survivor bias

Một báo cáo chỉ phân tích accounts còn active cuối tháng. Nêu bias có thể phát sinh và cách xác định population.

### Bài 16 — Causal language

Sau release, conversion tăng 1 pp. Viết một câu observation và một câu causal claim cần thêm bằng chứng.

### Bài 17 — Method selection

Khi nào dùng randomized experiment, DiD, observational regression và descriptive analysis? Nêu giới hạn chính của mỗi loại.

### Bài 18 — Simpson’s paradox

High-intent và Low-intent rates đều tăng nhưng overall rate giảm. Nêu một lời giải thích có thể xảy ra và phép kiểm cần làm.

### Bài 19 — Multiple comparisons

Analyst thử 30 segments và chỉ báo segment có uplift cao nhất. Rủi ro gì? Cách giảm?

### Bài 20 — Uncertainty

Vì sao không nên mở rộng campaign chỉ dựa trên point estimate +1 pp? Nêu các thông tin cần có.

### Bài 21 — Decision threshold

Đề xuất ba điều kiện trước khi mở rộng campaign, bao gồm primary outcome, economics và guardrail.

### Bài 22 — SQL logic

Vì sao cần đảm bảo một row mỗi randomized account trước khi tính tỷ lệ? Điều gì xảy ra nếu join raw events làm một account có nhiều rows?

### Bài 23 — Recommendation

Viết một recommendation 5–7 câu dựa trên fixture: treatment tăng completed paid booking rate, net contribution point estimate +3 triệu VND nhưng cancellation rate cũng tăng.

### Bài 24 — Dashboard request

Stakeholder chỉ yêu cầu dashboard CTR. Viết một phản hồi bốn bước: confirm metric, answer, state boundary và connect to decision.

### Gợi ý tự đối chiếu

1. **Bài 1:** “Campaign có tạo thêm completed paid bookings và contribution sau campaign cost mà không làm cancellation/complaints vượt guardrail không; có nên mở rộng ngân sách không?” CTR chỉ là diagnostic.
2. **Bài 2:** (i) measurement; (ii) diagnostic; (iii) predictive; (iv) decision.
3. **Bài 3:** Decision mở rộng/dừng; owner Growth lead; options gồm rollout/pilot/hold/stop; deadline chu kỳ ngân sách; primary outcome incremental paid bookings/contribution; guardrails cancellation/payment/support; evidence cần experiment/holdout và economics.
4. **Bài 4:** Click có thể không chuyển thành booking; audience có intent thấp hoặc click lặp/bot; tracking/creative thay đổi; cancellation/payment failure tăng; click không phản ánh margin.
5. **Bài 5:** Construct có đúng không; app open có dự báo hành vi có giá trị không; quan hệ có ổn định theo segment/thời gian không; proxy có thể bị game hoặc tăng trong khi outcome xấu đi không.
6. **Bài 6:** Outcome contribution profit; drivers completed paid bookings, conversion, price/margin, cost; funnel drivers reach/click/start/payment; guardrails cancellation/refund/fraud/support/complaint.
7. **Bài 7:** \(1.000/5.000=\boxed{20\%}\). Đây là click rate trên eligible accounts. CTR chuẩn thường là clicks/impressions; denominator khác nên tên metric phải chính xác.
8. **Bài 8:** Control \(250/5.000=5\%\); treatment \(300/5.000=6\%\); absolute lift **+1 pp**; relative lift \((6\%-5\%)/5\%=\boxed{20\%}\).
9. **Bài 9:** Control \(250/300=83,33\%\); treatment \(300/360=83,33\%\). Funnel completion per start không đổi; outcome per eligible vẫn tăng do nhiều accounts bắt đầu booking hơn.
10. **Bài 10:** Control \(20/300=6,67\%\); treatment \(36/360=10\%\), tăng khoảng **3,33 pp**. Đây là guardrail xấu đi cần điều tra, không thể bỏ qua.
11. **Bài 11:** \(50\times300.000-12.000.000=\boxed{3.000.000\text{ VND}}\). Chưa tính cancellation/refund/support costs, long-term retention, rollout/maintenance costs hoặc uncertainty.
12. **Bài 12:** Không. Attribution là rule gán credit, không phải counterfactual. Có thể dùng randomized holdout hoặc experiment với assignment unit và outcome window rõ.
13. **Bài 13:** Metric hiện tại là completion per booking start. Nếu muốn xác suất eligible account hoàn tất, denominator là eligible accounts trong cùng cohort/window; numerator là eligible accounts có ít nhất một completed paid booking, nếu unit là account.
14. **Bài 14:** Không. Cohort chưa mature; chưa đủ cửa sổ D7. Chờ đủ 7 ngày cộng ingestion buffer hoặc dùng phương pháp censoring đã định trước.
15. **Bài 15:** Survivor/selection bias vì loại người inactive/rời đi sớm. Xác định population tại thời điểm eligibility/assignment, giữ cả người không còn active trong follow-up và ghi missingness.
16. **Bài 16:** Observation: “Conversion tăng 1 pp sau release trong population và window đã nêu.” Causal claim: “Release làm conversion tăng 1 pp” cần experiment/control hoặc causal design với assumptions phù hợp.
17. **Bài 17:** Randomized experiment khi có thể randomize; DiD khi có control/pre-trends và assumptions; observational regression khi không randomize nhưng phải xử lý confounding/overlap; descriptive để mô tả không kết luận causal. Mỗi loại phụ thuộc assumptions và data quality.
18. **Bài 18:** Segment weights thay đổi (ví dụ tỷ trọng low-intent tăng). Kiểm rate từng segment, composition weights và standardized/decomposition theo reference mix.
19. **Bài 19:** Multiple testing/winner's curse và false positives. Pre-specify primary segments, correction phù hợp, holdout/replication và gắn nhãn exploratory.
20. **Bài 20:** Point estimate có sampling uncertainty và có thể nhạy với population/maturity. Cần CI, sample size, assignment/guardrails, economics assumptions, cancellations, tracking QA và generalizability.
21. **Bài 21:** Ví dụ: lower confidence bound của incremental paid booking effect vượt mức tối thiểu; net contribution sau campaign/variable costs dương; cancellation/complaint/support không vượt guardrail. Owner phải thống nhất thresholds trước khi xem kết quả.
22. **Bài 22:** Một row/account giữ đúng unit randomized. Raw events có thể nhiều rows/account, làm tăng giả sample size và trọng số account hoạt động nhiều; aggregate/deduplicate về account trước khi tính ITT.
23. **Bài 23:** Ví dụ: “Treatment tăng completed paid booking rate từ 5% lên 6% (+1 pp) trong 5.000 eligible accounts mỗi arm. Với margin 300.000 VND và cost 12 triệu, net contribution point estimate là +3 triệu VND trước chi phí chưa mô hình hóa. Tuy nhiên cancellation per start tăng 6,67% lên 10%. Chưa nên rollout toàn bộ trước khi kiểm confidence interval, cancellation/support/refund costs và tính đại diện của test. Nếu primary effect vẫn đủ tốt và guardrails nằm trong ngưỡng đã thống nhất, mở rộng theo từng đợt với monitoring và rollback.”
24. **Bài 24:** Confirm CTR definition/population/window; trả giá trị thực tế đã tính trên cùng định nghĩa (ví dụ 5% nếu đó là kết quả đã đối soát) và comparison cùng kỳ; nói rõ CTR phản ánh click response chứ chưa chứng minh paid bookings/contribution tăng; nếu mục tiêu là ngân sách campaign, đề xuất đối soát completed paid bookings, cancellations, cost và incrementality.


## 23. Quy trình chuyển yêu cầu thành quyết định

Có thể dùng quy trình ngắn sau cho một yêu cầu analytics mới:

1. **Làm rõ quyết định:** ghi hành động, owner, deadline và các phương án.
2. **Viết purpose/outcome:** nêu kết quả kinh doanh cần biết và vì sao nó ảnh hưởng lựa chọn.
3. **Khóa metric contract:** population, unit, numerator, denominator, time window, maturity và exclusions.
4. **Tách outcome khỏi proxy:** xác định primary metric, drivers, diagnostics và guardrails.
5. **Chọn bằng chứng:** descriptive, predictive, experiment hoặc causal design theo câu hỏi.
6. **Kiểm chất lượng dữ liệu:** assignment, tracking, grain, missingness, selection, confounding và snapshot.
7. **Định lượng trade-offs:** uncertainty, incremental benefit, cost, risk và decision thresholds.
8. **Đề xuất hành động:** nêu recommendation, conditions, monitoring, rollback và owner.

~~~mermaid
flowchart TD
    A["Request / metric asked"] --> B["Which decision will change?"]
    B --> C["Define outcome, population and metric"]
    C --> D["Separate outcome, proxy and guardrails"]
    D --> E["Choose descriptive / predictive / causal evidence"]
    E --> F["Validate data and assumptions"]
    F --> G["Estimate effect, uncertainty and economics"]
    G --> H["Recommend action and conditions"]
    H --> I["Monitor and revisit decision"]
~~~

Nếu sau bước 2 không xác định được quyết định hoặc outcome, hãy trả lời metric ở phạm vi mô tả và ghi rõ giới hạn; không giả vờ rằng một chart đã giải quyết yêu cầu kinh doanh.

## 24. Kết luận

**Trả lời câu hỏi dễ đo thay vì câu hỏi quyết định cần biết** là lỗi framing: analyst tối ưu tốc độ lấy số thay vì tối ưu chất lượng quyết định. Khắc phục bằng cách bắt đầu từ decision brief, xác định owner/options/deadline/guardrails, rồi chuyển mục tiêu thành outcome, population, unit, denominator và time window. Metric dễ đo vẫn hữu ích nếu đặt đúng vai trò driver hoặc diagnostic; nó không thay thế outcome chỉ vì dễ có dữ liệu.

Trong fixture campaign, CTR tăng từ **20% lên 25%**, nhưng câu hỏi quyết định cần xem completed paid booking rate, cancellation và economics. Paid booking rate tăng từ **5% lên 6% (+1 pp)**; point estimate tạo **50 incremental bookings**, tương đương contribution **15 triệu VND** và net contribution **3 triệu VND** sau campaign cost theo giả định. Cancellation per booking start cũng tăng từ **6,67% lên 10%**. Vì vậy, recommendation cần xem uncertainty, chi phí chưa mô hình hóa và guardrails trước khi mở rộng.

Một phân tích tốt tách rõ **điều đã quan sát, điều có thể suy luận, điều còn bất định và hành động được đề xuất**. Dùng causal design khi cần biết tác động, metric contract để khóa denominator, economics để đánh giá lợi ích ròng và monitoring/rollback để kiểm soát triển khai. Mục tiêu của DATA_ANALYTICS không chỉ là tạo ra những con số dễ đo, mà là chuyển câu hỏi kinh doanh thành **khuyến nghị có căn cứ giúp người ra quyết định chọn hành động phù hợp**.
