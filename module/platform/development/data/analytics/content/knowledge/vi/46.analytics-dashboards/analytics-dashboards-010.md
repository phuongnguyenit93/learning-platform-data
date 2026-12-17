# Đo mức độ sử dụng và hiệu quả hỗ trợ quyết định của dashboard

Một dashboard có thể được mở mỗi ngày, nhiều người bấm vào và thậm chí được khen “đẹp, nhanh, dễ xem”, nhưng **không làm quyết định tốt hơn**. Ngược lại, một dashboard chuyên sâu chỉ được vài người dùng trước các quyết định quan trọng vẫn có thể tạo giá trị đáng kể. Vì vậy, đánh giá dashboard không thể chỉ dừng ở **page views, MAU hay số lượt truy cập**.

Đội DATA_ANALYTICS cần đo được một chuỗi đầy đủ hơn:

1. **Ai có nhu cầu và đủ điều kiện dùng dashboard?**
2. **Ai đã được tiếp cận, mở dashboard, đọc đúng thông tin và dùng trong ngữ cảnh công việc?**
3. **Thông tin đó có xuất hiện trước và có liên hệ với một quyết định thực tế?**
4. **Quyết định có nhanh hơn, đúng hạn hơn hoặc được biện giải tốt hơn theo thước đo độc lập không?**
5. **Sự thay đổi có thể quy cho việc triển khai dashboard, hay chỉ là biến động theo thời gian, khác biệt nhóm và các yếu tố đồng thời?**
6. **Lợi ích kỳ vọng có vượt chi phí và rủi ro không?**

Bài **“Đo mức độ sử dụng và hiệu quả hỗ trợ quyết định của dashboard”** nằm trong chương **Dashboard phân tích**, module **DATA_ANALYTICS** — mô-đun chuyển câu hỏi kinh doanh thành kế hoạch phân tích bằng Python/R, kiểm định, phân khúc và dự báo để đưa ra khuyến nghị có căn cứ.

Ta xây một mô hình đo lường **từ instrumentation → adoption → meaningful use → decision outcome → impact evaluation → action**. Ví dụ gồm **12 người phụ trách quyết định, sáu nhóm, bốn tuần và 48 cơ hội ra quyết định**, có hai giai đoạn trước/sau chương trình hướng dẫn sử dụng dashboard. Từ một bộ dữ liệu tổng hợp nhất quán, người học dùng pandas/NumPy/matplotlib, SQL và kiểm tra số học để tính funnel, active users, retention, decision cycle time, kết quả đúng hạn, đánh giá chất lượng, so sánh chênh lệch-trong-chênh lệch (*difference-in-differences*, DiD) và bài toán giá trị kinh tế.

> **Toàn bộ sự kiện, con người, nhóm, thời gian, rubric, chi phí và kết quả số trong bài đều do bài học dựng để minh họa; không lấy từ dữ liệu nhân sự, khách hàng hoặc dashboard thật của doanh nghiệp.** Nhóm được hướng dẫn không được gán ngẫu nhiên; ví dụ **không đủ cơ sở để kết luận tác động nhân quả hoặc tính ROI đã hiện thực hóa**. Các ô Python/SQL là bài thực hành để học và tự kiểm tra sau; **mã không được thực thi trong lượt biên soạn Markdown**, và vòng QA chuyên môn thuộc bước sau.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **reach, access, activation, adoption, engagement, retention, decision use, outcome và impact**.
2. Định nghĩa rõ đối tượng “user” (người, tài khoản hay bot), nhóm đối tượng đủ điều kiện và **mẫu số adoption**.
3. Thiết kế bộ sự kiện `dashboard_open`, `context_checked` và `decision_reference_attached` có identity, timestamps, opportunity key và idempotency.
4. Hiểu vì sao **một lượt mở dashboard không đồng nghĩa một lần sử dụng có ý nghĩa**.
5. Thiết lập **meaningful use** gắn ngữ cảnh, thời điểm và một quyết định; tránh tự suy “người đã hiểu/đã hành động” từ click.
6. Phân biệt **weekly active owners**, owner-week activity, sessions và cohort retention.
7. Xây **funnel theo cùng đơn vị owner-week**, không lấy numerator ở cấp người chia cho denominator ở cấp phiên.
8. Tính conversion theo funnel với **mẫu số rõ ràng**, phân tích sự mất mát giữa các bước.
9. Xác định outcome hỗ trợ quyết định từ **hệ thống độc lập**, ví dụ thời gian từ cơ hội đến quyết định, đúng hạn và rubric chất lượng.
10. Giữ **decision outcome** độc lập khỏi hành động tương tác dashboard để không tạo metric thành công theo định nghĩa vòng tròn.
11. So sánh nhóm triển khai hướng dẫn và nhóm đối chiếu trước/sau, tính **DiD mô tả**.
12. Nêu các giả định và rủi ro causal: parallel trends, self-selection, rollout theo nhóm, interference, changes in case mix và concurrent initiatives.
13. Phân biệt **intention-to-treat** theo phân nhóm với **as-treated** theo người tự sử dụng dashboard.
14. Tránh p-value/CI giả chính xác khi chỉ có ba nhóm mỗi nhánh, bốn tuần và kết quả tương quan trong cùng nhóm.
15. Biết cách thiết kế A/B hoặc stepped-wedge nếu muốn đo tác động đáng tin hơn.
16. Mô tả guardrails: chất lượng quyết định, SLA, lỗi phân tích, truy cập trái phép, monitoring/cost và survey bias.
17. Lập **value model** điều kiện, phân biệt giờ được giải phóng, tiết kiệm tiền thực và các chi phí triển khai.
18. Tạo **scorecard có thể hành động**, phân tầng từ usage tới outcome và khuyến nghị tiếp tục/điều chỉnh/thử nghiệm.

## 2. Khung đo lường: dashboard được dùng ≠ dashboard có hiệu quả

### 2.1. Các tầng chỉ số khác nhau về bằng chứng

| Tầng | Câu hỏi | Ví dụ metric | Điều **chưa** chứng minh |
| --- | --- | --- | --- |
| **Eligibility** | Ai có cơ hội ra quyết định liên quan? | Eligible owner-weeks, active decision owners | Không bảo đảm ai cũng cần dùng |
| **Access/reach** | Ai có quyền, có được hiển thị dashboard? | Access coverage, invite delivery | Quyền truy cập không có nghĩa xem |
| **Exposure** | Có thực sự mở dashboard? | Distinct owners opening, opens, active owner-weeks | Page view không chứng minh nội dung được hiểu |
| **Meaningful engagement** | Có kiểm tra ngữ cảnh và tham chiếu dashboard trong quyết định? | Qualifying owner-week use | Tương tác có thể do compliance/gaming |
| **Workflow adoption** | Hành vi có lặp ở các kỳ có quyết định? | Weekly active, 2-week retention, linked decision share | Chưa chứng minh chất lượng tăng |
| **Decision outcome** | Quyết định nhanh/chất lượng/đúng hạn hơn? | Cycle hours, on-time rate, independent rubric | Tương quan usage–outcome chưa phải causal |
| **Business impact** | Có cải thiện kết quả vận hành/khách hàng và giá trị ròng không? | Avoided loss, cost-to-serve, incremental impact | Cần đối chứng, chi phí và latency |
| **Guardrails** | Có chi phí, rủi ro hay hành vi sai phát sinh? | False confidence, rework, privacy incidents | Dashboard có “engagement cao” vẫn có thể hại |

Nếu chỉ báo cáo **“DAU tăng 60%”**, không biết điều đó có hỗ trợ quyết định hay chỉ vì gửi thêm thông báo. Nếu báo **“decision cycle giảm”** nhưng thiếu dữ liệu nguồn và nhóm đối chứng, vẫn chưa biết thay đổi đến từ dashboard, khối lượng công việc hay quy trình ra quyết định mới.

### 2.2. North-star và hệ metric phụ trợ

Với một dashboard phục vụ **quyết định vận hành hàng tuần**, có thể chọn outcome chính là:

\[
\boxed{
MeanDecisionCycleHours
=\frac{1}{N_{\mathrm{eligible\ decisions}}}
\sum_{i=1}^{N}(decision\_finalized\_at_i
-opportunity\_opened\_at_i)_{\mathrm{hours}}.
}
\]

Trong bài, **mỗi owner có một cơ hội quyết định mỗi tuần**, đã đủ điều kiện và hoàn tất; vì vậy mẫu số là số owner-weeks. Trong hệ thống thật cần policy cho **quyết định chưa đóng**, bị hủy, giao lại, thời gian ngoại lệ và right-censoring. Không loại các quyết định chậm/đang mở khỏi denominator rồi tuyên bố thời gian trung bình giảm.

Outcome đồng hành:

\[
\boxed{
OnTimeRate
=\frac{\#\{\text{eligible decisions finalized }\le10h\}}
{\#\{\text{eligible decision opportunities}\}}.
}
\]

Guardrail chất lượng:

\[
\boxed{
RubricPassRate
=\frac{\#\{\text{decisions pass independent review rubric}\}}
{\#\{\text{eligible decisions reviewed}\}}.
}
\]

Rubric phải được định nghĩa trước với tiêu chí rõ ràng: lựa chọn/giả định được ghi, mẫu số và thời kỳ KPI chính xác, phương án thay thế được xét, giới hạn dữ liệu, owner và bước theo dõi. **Tỷ lệ ghi đủ trường** không phải bằng chứng quyết định đúng về kinh tế; nên kết hợp audit chất lượng, downstream outcomes và feedback của người chịu trách nhiệm.

### 2.3. Sơ đồ causal và các yếu tố gây nhiễu

~~~text
Nhu cầu quyết định / độ khó / seniority / workload
                  ├──────────────┐
                  ▼              ▼
  Dashboard usage / insight   Decision speed & quality
                  ▲              ▲
                  │              │
           Guided briefing ───────┘
                  ▲
     Rollout by team (NONRANDOM)

Biến động đồng thời: policy updates, seasonality,
staffing, meeting cadence, data freshness, tool releases
~~~

Người giỏi và có nhiều quyết định có thể vừa dùng dashboard nhiều vừa quyết định nhanh. Vì vậy so “người dùng nhiều” với “người không dùng” dễ bị **selection bias, confounding và reverse causality**. Cần một **cơ chế phân bổ đủ tin cậy** để đánh giá tác động.

## 3. Hợp đồng đo lường cho ví dụ bốn tuần

### 3.1. Một cơ hội quyết định là gì?

Mỗi dòng dữ liệu “cơ hội quyết định” có grain:

\[
\boxed{Key=(owner\_id,week\_start\_utc,decision\_opportunity\_id).}
\]

Bài đơn giản hóa **một opportunity cho mỗi owner trong mỗi tuần**; không có một người phụ trách hai quyết định trong cùng tuần. Thời điểm mở cơ hội là **thứ Hai 09:00 UTC**, mỗi quyết định được chốt trong **6–16 giờ** sau đó. Deadline minh họa **10 giờ**. Khung này là tổng hợp để dễ kiểm tra, **không đại diện SLA doanh nghiệp thật**.

| Trường | Ý nghĩa | Bảo đảm trong bài |
| --- | --- | --- |
| `owner_id` | Người chịu trách nhiệm quyết định | 12 owner, không trùng ID |
| `team_id` | Đơn vị rollout/họp | 6 teams, 2 owner/team |
| `arm` | `guided` hoặc `comparison` | T01–T03 guided, T04–T06 comparison |
| `week_start_utc` | Tuần của opportunity | 05, 12, 19, 26/10/2026 |
| `period` | `pre` hoặc `post` | Hai tuần trước/hai tuần sau 19/10 |
| `opportunity_id` | Khóa một quyết định cần chốt | 48 unique |
| `opened_at_utc` | Bắt đầu đồng hồ quyết định | Thứ Hai 09:00 UTC |
| `finalized_at_utc` | Chốt quyết định | opened + cycle hours |
| `decision_cycle_hours` | Kết quả chính, từ hệ độc lập | 6–16h, không suy từ clicks |
| `on_time` | Hoàn tất trong ≤10h | Tính từ timestamp |
| `rubric_pass` | Kết quả audit độc lập giả định | Binary 0/1, có maturity |

**Không gọi `dashboard_open` là một “decision opportunity”.** Một owner có thể mở dashboard ba lần cho một quyết định; người khác không mở lần nào nhưng vẫn ra quyết định. Denominator của metric quyết định phải đến từ **decision ledger**, không đến từ access log.

### 3.2. Rollout là gì và không phải là gì?

Tất cả 12 owners **đều có quyền vào dashboard trước và sau**. Ngày **19/10/2026**, ba nhóm **T01–T03** bắt đầu được **hướng dẫn đọc dashboard và nhận bản tóm tắt định kỳ**; ba nhóm **T04–T06** chỉ dùng dashboard theo cách thông thường.

- Không gán ngẫu nhiên rollout.
- Không giả định guided users đều làm theo hướng dẫn.
- Nhóm đối chiếu vẫn có thể tự học/tương tác.
- Có thể có chia sẻ hướng dẫn giữa các nhóm, tức **interference/spillover**.
- 2 tuần pre **không đủ** kiểm tra song song xu hướng một cách thuyết phục.
- Chỉ **3 teams mỗi nhánh**, nên không công bố p-value chuẩn IID hoặc khoảng tin cậy nhỏ từ 48 rows.

Mục đích là học **đo lường và minh bạch điều kiện suy luận**, không “chứng minh” chương trình tăng tốc độ quyết định.

### 3.3. Mốc thời gian và maturity

| Mốc | Ngày UTC | Vai trò |
| --- | --- | --- |
| Pre tuần 1 | **05/10/2026** | Baseline |
| Pre tuần 2 | **12/10/2026** | Baseline |
| Guided briefing bắt đầu | **19/10/2026 00:00 UTC** | Thay đổi chương trình |
| Post tuần 3 | **19/10/2026** | Follow-up |
| Post tuần 4 | **26/10/2026** | Follow-up |
| Rubric hoàn tất giả định | **16/11/2026** | Đã đủ ngày để audit |
| Analytics snapshot | **15/12/2026 00:00 UTC** | Mốc đối soát cuối |

Bài **không có outcome “hài lòng sau 90 ngày”** vì tại mốc này chưa đủ 90 ngày từ cuối tháng 10. Với metric cần quan sát dài hơn, phải đánh dấu **not matured/censored**, không gán là thất bại hoặc loại im lặng.

## 4. Định nghĩa event: những gì log đo được và không đo được

### 4.1. Event taxonomy và khóa chống trùng

Một bộ event thực tế tối thiểu:

| Event | Khi nào phát ra | Grain/required fields | Ý nghĩa |
| --- | --- | --- | --- |
| `dashboard_open` | Giao diện tải trang thành công, sau authentication | event_id, owner_id, session_id, opportunity_id, event_at | Một lượt mở, **không chứng minh sử dụng** |
| `context_checked` | Owner mở metric definition/data freshness/context panel | event_id, owner_id, opportunity_id, source_version, event_at | Một proxy đã xem bối cảnh |
| `decision_reference_attached` | Owner gắn dashboard snapshot vào hồ sơ quyết định | event_id, owner_id, opportunity_id, snapshot_id, event_at | Tín hiệu workflow có liên kết |
| `decision_finalized` | Event trong **decision system độc lập** | opportunity_id, decision_at, status | Outcome timing, **không thuộc dashboard clickstream** |
| `rubric_review_completed` | Reviewer độc lập chấm hồ sơ quyết định | opportunity_id, rubric_version, review_at | Guardrail chất lượng, cần chống bias |

Mọi sự kiện trong bảng dashboard có `event_id` duy nhất ở trạng thái canonical, **event time** và **ingestion time** riêng; phải xử lý retry/bot/duplicate. Session ID có thể hết hạn, còn opportunity ID phải ổn định theo workflow. Đừng ghép dashboard event với quyết định chỉ bằng **người + ngày** nếu người đó có nhiều quyết định trong ngày; phải có **opportunity_id**, kiểm tra quyền truy cập, và **event_at trước decision_at**.

### 4.2. Định nghĩa meaningful use dùng được để kiểm chứng

Trong bài, một **meaningful owner-week** hợp lệ khi có đủ **ba event** với cùng `owner_id` và `opportunity_id` trước khi chốt:

1. Có ít nhất một `dashboard_open`.
2. Có ít nhất một `context_checked`, tại thời điểm sau open.
3. Có ít nhất một `decision_reference_attached`, sau context_checked, **trước finalized_at**.

\[
\boxed{
MeaningfulUse_i
=
\mathbf1[
Open_i\land Context_i\land Reference_i
\text{ đúng thứ tự, trước decision}
].
}
\]

**Đây là một *behavioral proxy*, không phải bằng chứng người dùng đã hiểu dashboard hoặc dùng nó đúng.** Một người có thể click đủ ba bước vì được yêu cầu. Phải audit một mẫu liên kết để xem thông tin có thực sự phù hợp, có bị copy-paste template hay không; bổ sung qualitative interviews, task usability test và logs lỗi.

Ngoài bài học, có thể yêu cầu ít nhất một hành động phân tích thật như so filter, drill-to-detail hoặc mở definitional notes, nhưng không nên biến metric thành **“số lượt click tối thiểu”** rồi khuyến khích click cho đủ chỉ tiêu. Metric tối thiểu phải có **ý nghĩa với việc ra quyết định**.

### 4.3. Vanity metrics so với opportunity metrics

| Chỉ số | Tử số | Mẫu số | Câu hỏi trả lời |
| --- | --- | --- | --- |
| Total opens | 43 events `dashboard_open` | Không có | Hệ thống có bao nhiêu lượt mở? |
| Weekly active owners | Distinct owner có ≥1 open trong tuần | Eligible owners tuần đó | Có bao nhiêu người tiếp cận? |
| Opened opportunities | Owner-weeks có ≥1 open | 48 eligible opportunities | Có dùng dashboard khi có quyết định không? |
| Meaningful opportunities | Owner-weeks có qualifying sequence | 48 eligible opportunities | Có gắn dashboard vào việc ra quyết định? |
| Open→meaningful | Meaningful opportunities | Opened opportunities | Bao nhiêu opportunities có mở đã chuyển thành use? |
| Meaningful owner retention | Owners active tuần A và tuần B | Owners meaningful tuần A | Việc sử dụng có lặp không? |
| On-time decisions | Decisions finalized ≤10h | All eligible decisions | Tốc độ có đạt SLA? |
| Independent rubric pass | Decisions đạt review rubric | Reviewed eligible decisions | Tài liệu quyết định có đủ chất lượng? |

**Không chia 27 meaningful opportunities cho 43 opens rồi gọi là “funnel conversion” nếu mục tiêu funnel đo các opportunities**: 27/43 có tử số cơ hội và mẫu số sự kiện, **khác grain**. Đúng là 27 meaningful trên **34 distinct opened owner-weeks**, tức ≈79,41% cơ hội đã mở dẫn tới meaningful use. Nếu muốn một chỉ số “references per open” thì phải đặt tên phù hợp, không diễn giải như conversion probability độc lập của phiên.

### 4.4. Quyền riêng tư và rủi ro giám sát nhân viên

Log dashboard có thể tiết lộ thói quen làm việc, nhiệm vụ và hiệu suất cá nhân. Chỉ thu **dữ liệu tối thiểu cần thiết**, có mục đích hợp lệ, phân quyền rõ, retention policy, hạn chế xem dữ liệu cấp cá nhân và **không biến metrics tổng hợp của bài thành công cụ đánh giá/kỷ luật từng nhân viên**. Vấn đề hiệu quả dashboard khác với theo dõi năng suất cá nhân; người dùng có thể tránh dashboard hoặc click giả nếu bị phạt theo click count.

Khuyến khích **aggregate theo team hoặc cohort đủ lớn**, giữ role-based access; PII và decision notes nhạy cảm không nên được copy vào analytic event payload. Nếu cần kiểm tra hành vi cụ thể, áp dụng privacy review và quy trình audit được phê duyệt.

## 5. Bộ dữ liệu giả định: 12 owners × 4 tuần

### 5.1. Ghi rõ dữ liệu đầu vào và các quy tắc

Mỗi owner có bốn giá trị theo tuần **W1/W2/W3/W4**. Các cột là:

- **O:** số lượt mở dashboard trong opportunity của tuần.
- **M:** cờ qualifying meaningful use (0/1) cho opportunity.
- **H:** thời gian chốt quyết định (giờ), lấy từ decision ledger.
- **Q:** kết quả independent rationale rubric pass (0/1), không suy từ M.
- **On-time:** được tính riêng từ \(H\le10\), không nhập thủ công.

| Owner | Team / arm | O: opens W1–W4 | M: meaningful W1–W4 | H: cycle hours W1–W4 | Q: rubric W1–W4 |
| --- | --- | --- | --- | --- | --- |
| **u01** | T01 / guided | 0,1,2,3 | 0,1,1,1 | 12,11,7,6 | 0,1,1,1 |
| **u02** | T01 / guided | 1,0,2,1 | 0,0,1,1 | 15,14,8,8 | 0,0,1,1 |
| **u03** | T02 / guided | 1,1,3,2 | 1,1,1,1 | 10,9,6,6 | 1,1,1,1 |
| **u04** | T02 / guided | 0,1,1,2 | 0,1,1,1 | 14,12,9,7 | 0,0,1,1 |
| **u05** | T03 / guided | 0,1,1,1 | 0,0,0,1 | 16,15,13,10 | 0,0,0,1 |
| **u06** | T03 / guided | 1,0,2,1 | 1,0,1,1 | 9,12,7,8 | 1,0,1,1 |
| **u07** | T04 / comparison | 0,0,1,0 | 0,0,1,0 | 12,13,10,10 | 0,0,1,0 |
| **u08** | T04 / comparison | 1,0,1,1 | 1,0,0,1 | 11,13,11,10 | 1,0,0,1 |
| **u09** | T05 / comparison | 0,1,1,1 | 0,1,1,1 | 13,10,10,9 | 0,1,1,1 |
| **u10** | T05 / comparison | 0,1,1,0 | 0,0,0,0 | 15,16,15,15 | 0,0,0,0 |
| **u11** | T06 / comparison | 1,1,1,1 | 1,1,1,1 | 10,10,9,9 | 1,1,1,1 |
| **u12** | T06 / comparison | 0,0,1,1 | 0,0,1,0 | 14,13,12,12 | 0,0,0,0 |

**Bất biến trong bài:**

- **6 teams ×2 owners =12 owners**, mỗi owner **4 quyết định**.
- **48 eligible owner-weeks**, với **24 pre và 24 post**.
- Có **43 dashboard opens** trên **34 owner-weeks có mở**.
- Có **27 meaningful owner-weeks** (9 pre, 18 post).
- Một số owners có mở dashboard nhưng **không đạt meaningful use**: u10 mở ở W2/W3 nhưng M=0 cả hai; u02 mở W1 nhưng không gắn vào quyết định.
- Có **48 decision outcomes** hoàn chỉnh và 48 kết quả rubric giả định.
- Khi tạo event log, 43 opens +27 context +27 reference = **97 canonical events**. Bài còn thêm **2 event retries**, tạo 99 raw rows, để luyện dedupe.

### 5.2. Bảng đối soát theo nhánh × giai đoạn

| Arm / period | Opportunities | Opens | Opened opportunities | Meaningful | On-time ≤10h | Rubric pass | Tổng cycle hours | Mean cycle |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Guided / pre** | 12 | **7** | 7 | **5** | **3** | **4** | **149** | **12,4167h** |
| **Guided / post** | 12 | **21** | 12 | **11** | **11** | **11** | **95** | **7,9167h** |
| **Comparison / pre** | 12 | **5** | 5 | **4** | **3** | **4** | **150** | **12,5000h** |
| **Comparison / post** | 12 | **10** | 10 | **7** | **7** | **6** | **132** | **11,0000h** |
| **Tổng** | **48** | **43** | **34** | **27** | **24** | **25** | **526** | **10,9583h** |

**Cần đọc đúng bảng:** con số 43 là **số opens**, 34 là **số opportunity có mở**, 27 là **số opportunity có meaningful use**, và 24 là **số quyết định đúng hạn**. Không được so sánh những con số này như thể tất cả cùng grain. Số 25 rubric pass cũng chỉ là mock reviewer outcome, không phải kết quả đo chất lượng người thật.

### 5.3. Bảng theo từng tuần

| Tuần | Dashboard opens | Distinct active owners | Meaningful owner-weeks | On-time decisions | Mean cycle |
| --- | ---: | ---: | ---: | ---: | ---: |
| **W1 (05/10)** | **5** | **5** | **4** | **3** | **12,5833h** |
| **W2 (12/10)** | **7** | **7** | **5** | **3** | **12,3333h** |
| **W3 (19/10)** | **17** | **12** | **9** | **8** | **9,7500h** |
| **W4 (26/10)** | **14** | **10** | **9** | **10** | **9,1667h** |

Số opens tăng rõ sau khi ba teams được hướng dẫn; tuy nhiên W3 có **12/12 owners mở dashboard** trong khi chỉ **9/12 opportunities** đạt meaningful use. **100% active reach không có nghĩa 100% dashboard-supported decision**.

### 5.4. Adoption theo người và theo cơ hội không giống nhau

Trong **hai tuần post**:

- **12/12 owners** có mở dashboard ít nhất một lần → **100% post-period unique opener reach**.
- **11/12 owners** có meaningful use ít nhất một lần → **91,67% post-period meaningful owner adoption**.
- **18/24 owner-weeks** có meaningful use → **75% post meaningful opportunity coverage**.
- **22/24 owner-weeks** có ít nhất một open → **91,67% post opened-opportunity coverage**.
- Tỷ lệ meaningful trên opened opportunities trong post: **18/22≈81,82%**, không phải **18/31 opens**.

Bốn mẫu số khác nhau. Mẫu số “owners đã mở ít nhất một lần” thích hợp với **reach**, nhưng không thay được “cơ hội cần quyết định” khi đo **hỗ trợ công việc**.

### 5.5. Retention có định nghĩa thời gian cụ thể

Trong W3 có **9 owners meaningful**, W4 cũng có **9**. Nhưng chỉ **7 trong 9 owners meaningful W3** tiếp tục meaningful ở W4:

\[
\boxed{
TwoWeekMeaningfulRetention_{W3\to W4}
=\frac{7}{9}
\approx\boxed{77{,}78\%}.
}
\]

Không được dùng \(9/9=100\%\) chỉ vì **hai tuần có cùng số active**: tập người dùng có thể khác nhau. Đây là **retention 1 tuần tiếp theo trên cohort W3**, không phải 30-day retention hoặc rolling MAU.

## 6. Từ usage sang outcome: đo riêng để tránh ngụy biện

### 6.1. Tốc độ và đúng hạn có nguồn dữ liệu độc lập

Trong dữ liệu giả định, outcome **H** và **Q** được cung cấp trực tiếp từ **decision ledger/reviewer**; không tính “quyết định nhanh” bằng cách lấy số giây dashboard mở, số click hoặc số trang được xem.

| Arm / period | Mean cycle (h) | On-time rate | Rubric pass rate | Meaningful coverage |
| --- | ---: | ---: | ---: | ---: |
| **Guided / pre** | **12,4167** | **25,00%** | **33,33%** | **41,67%** |
| **Guided / post** | **7,9167** | **91,67%** | **91,67%** | **91,67%** |
| **Comparison / pre** | **12,5000** | **25,00%** | **33,33%** | **33,33%** |
| **Comparison / post** | **11,0000** | **58,33%** | **50,00%** | **58,33%** |

Lưu ý trong post guided, meaningful/on-time/rubric đều **11/12** là một sự trùng hợp của dữ liệu dựng, **không có nghĩa ba metric tương đương**. Các quyết định cụ thể đạt các metric có thể khác nhau; công việc thật phải giữ outcome và event log **độc lập**.

### 6.2. Không so outcome giữa người dùng và người không dùng như một A/B test

Những người hoàn thành công việc nhanh có thể có nhiều kỹ năng hơn, chọn việc dễ hơn và tự tìm tới dashboard thường xuyên. Nếu chia các owner-weeks thành **meaningful** và **không meaningful** rồi so mean cycle, chênh lệch có thể do:

- **Self-selection:** người bận hoặc có kỹ năng khác nhau.
- **Reverse causality:** quyết định dễ cho phép người dùng có thời gian mở dashboard.
- **Case mix:** loại quyết định khác nhau về độ khó/tầm quan trọng.
- **Deadline effects:** quyết định gần deadline có thể tạo click liên kết muộn.
- **Measurement changes:** hướng dẫn mới bắt đầu yêu cầu gắn dashboard reference.
- **Survivorship:** dashboard thiếu một số cơ hội hủy/chưa chốt.

Cách trình bày đúng: **“Owner-weeks có meaningful use có mean cycle X dưới mô tả mẫu”**, không phải **“dashboard giúp rút ngắn X giờ”**.

### 6.3. Một thước đo chất lượng phải có kiểm định người chấm

Rubric chất lượng có thể đo **tính đầy đủ của lý do ra quyết định**, nhưng chưa đo “đúng đắn” nếu người chấm chỉ đọc mẫu tài liệu. Với hệ thống thật cần:

- định nghĩa rubric theo mục đích quyết định;
- chấm độc lập, lý tưởng là **blind với arm**;
- có nhiều reviewer và **inter-rater agreement**;
- kiểm tra availability/maturity của downstream outcomes;
- đo false confidence: dashboard làm người dùng chắc chắn hơn nhưng có thể chắc sai;
- theo dõi **rework, reversals, SLA violations, customer/financial harm**;
- cân nhắc decisions có high-stakes cần review chuyên môn.

**Không dùng “gắn dashboard vào hồ sơ” đồng thời làm cả definition meaningful use và definition quality pass**, vì khi đó chất lượng tăng theo định nghĩa, không phải bằng chứng tốt hơn.

## 7. So sánh trước–sau và difference-in-differences mô tả

### 7.1. Tính thay đổi trước–sau ở hai nhánh

Thời gian quyết định trung bình guided:

\[
\boxed{
\Delta Guided
=7{,}9167-12{,}4167
=\boxed{-4{,}5\text{ giờ}}.
}
\]

Nhánh comparison:

\[
\boxed{
\Delta Comparison
=11{,}0000-12{,}5000
=\boxed{-1{,}5\text{ giờ}}.
}
\]

Chênh lệch-trong-chênh lệch:

\[
\boxed{
DiD_{\mathrm{cycle}}
=\Delta Guided-\Delta Comparison
=(-4{,}5)-(-1{,}5)
=\boxed{-3{,}0\text{ giờ/decision}}.
}
\]

Đây là **chênh lệch mô tả sau điều chỉnh mức thay đổi chung của nhóm đối chiếu**, **không tự động là causal effect**. Để diễn giải nhân quả cần giả định **parallel trends** trong counterfactual, absence of concurrent confounding, no interference, stable outcome definition, appropriate treatment timing và các điều kiện khác.

### 7.2. DiD của các outcome tỷ lệ

Tỷ lệ đúng hạn:

\[
\boxed{
DiD_{\mathrm{on\text{-}time}}
=
\left(\frac{11-3}{12}\right)
-\left(\frac{7-3}{12}\right)
=\frac{4}{12}
=\boxed{+33{,}33\text{ pp}}.
}
\]

Tỷ lệ meaningful use:

\[
\boxed{
DiD_{\mathrm{meaningful}}
=
\left(\frac{11-5}{12}\right)
-\left(\frac{7-4}{12}\right)
=\frac{3}{12}
=\boxed{+25{,}00\text{ pp}}.
}
\]

Rubric pass:

\[
\boxed{
DiD_{\mathrm{rubric}}
=
\left(\frac{11-4}{12}\right)
-\left(\frac{6-4}{12}\right)
=\frac{5}{12}
=\boxed{+41{,}67\text{ pp}}.
}
\]

Các giá trị là **descriptive estimates** cho một dataset dựng, không có CI phù hợp và không hứa chương trình guided briefing tạo ra mức cải thiện tương tự trong thực tế.

### 7.3. Nhìn về cấp nhóm rollout, không coi 48 rows độc lập

| Team | Arm | Mean cycle pre | Mean cycle post | Δ giờ |
| --- | --- | ---: | ---: | ---: |
| **T01** | guided | **13,00** | **7,25** | **−5,75** |
| **T02** | guided | **11,25** | **7,00** | **−4,25** |
| **T03** | guided | **13,00** | **9,50** | **−3,50** |
| **T04** | comparison | **12,25** | **10,25** | **−2,00** |
| **T05** | comparison | **13,50** | **12,25** | **−1,25** |
| **T06** | comparison | **11,75** | **10,50** | **−1,25** |

Đơn vị rollout là **team**, không phải owner-week. Cùng team có người cùng quy trình/sếp và có thể chia sẻ thông tin. Chỉ có **ba clusters mỗi arm**; dùng t-test ngây thơ trên 48 quyết định như 48 observations IID sẽ cho cảm giác chính xác giả. Với 2 tuần pre không đủ kiểm tra xu hướng song song đáng tin; **không kết luận p-value hoặc 95% CI từ phép tính này**.

### 7.4. DiD không khắc phục tự động mọi loại bias

Nếu guided teams được chọn vì có thay đổi process song song (ví dụ onboarding riêng, manager mới, deadline mới), **DiD trộn tác động dashboard briefing với thay đổi đó**. Nếu hướng dẫn lan sang comparison teams thì estimate giảm do spillover. Nếu dự án làm việc chuyển từ xử lý vụ việc phức tạp sang routine, cycle có thể giảm do **case mix**. Một đo lường nhân quả tốt cần:

- thiết kế **ngẫu nhiên hóa theo team/decision owner** khi khả thi;
- nhiều giai đoạn **pre** để kiểm tra trước triển khai;
- xác nhận **không có thông tin kết quả trước thời điểm giao rollout**;
- theo dõi concurrent changes/covariates được đo trước can thiệp;
- đủ số clusters để inference theo randomization/cluster;
- định nghĩa **estimand**: ITT của *chương trình hướng dẫn* hay tác động của *dashboard use*?
- định nghĩa duration đủ dài cho learning curve và outcome maturity.

**ITT của chương trình khuyến khích** khác **effect of actual usage**. Nếu những người được hướng dẫn có quyền không dùng, vẫn giữ họ trong arm khi tính ITT. Đánh giá as-treated dựa vào clicks thường phá vỡ tính so sánh do tự lựa chọn.

## 8. Từ giờ giảm đến giá trị kinh tế: chỉ là mô hình điều kiện

Giả sử một người quản trị hỏi: “Nếu DiD −3 giờ, dashboard tiết kiệm bao nhiêu tiền?”. Cần phân biệt **thời gian quyết định được rút ngắn** với **giờ lao động được giải phóng**. Clock time từ mở tới chốt quyết định gồm thời gian chờ, họp và xử lý khác; **3 giờ cycle time giảm không đồng nghĩa 3 giờ công lao động giảm**.

Để dạy sensitivity, tạm đặt **giả định mạnh**: mỗi giờ cycle giảm đúng là một giờ lao động có thể tái phân bổ, và sự giảm là **causal**, cùng số quyết định không thay đổi.

- **12 guided post decisions** (6 owners×2 tuần).
- **3 giờ/decision** là DiD mô tả được tạm coi bằng tiết kiệm thật trong kịch bản *what-if*.
- **0,25 triệu VND/giờ** là shadow value giả định, không phải số tiền thực.
- **12 triệu VND** một lần chuẩn bị/training + **2 triệu VND** hỗ trợ pilot = **14 triệu** chi phí trong **cửa sổ pilot**.

\[
\boxed{
HypotheticalHoursFreed=12\times3
=\boxed{36\text{ giờ}}.
}
\]

\[
\boxed{
HypotheticalValue=36\times0{,}25
=\boxed{9\text{ triệu VND}}.
}
\]

\[
\boxed{
HypotheticalNetValue=9-14
=\boxed{-5\text{ triệu VND}}.
}
\]

Ngưỡng hòa vốn trong điều kiện cùng giá trị giờ và 12 quyết định:

\[
\boxed{
RequiredHoursSavedPerDecision
=\frac{14}{12\times0{,}25}
=\boxed{4{,}6667\text{ giờ}}.
}
\]

**Đây không phải ROI hay tiết kiệm tiền đã được đo.** Kết luận có thể đảo nếu cycle time không tương ứng giờ làm, nếu chi phí không phân bổ hết cho pilot, nếu hiệu quả kéo dài nhiều tháng hoặc nếu chất lượng quyết định tránh được tổn thất lớn. Cần đo **active handling time**, **rework cost**, **value of better decisions**, cost accounting và một thiết kế nhân quả đủ mạnh.

## 9. Một dashboard đo dashboard: tầng scorecard và câu hỏi nối tiếp

### 9.1. Cấu trúc recommended measurement scorecard

~~~text
TẦNG 0: Eligibility & data health
  Eligible 12 owners / 48 owner-weeks, 6 teams
  Logging completeness, missing keys, retries, freshness, data as-of
                            │
                            ▼
TẦNG 1: Reach and meaningful usage
  43 opens ≠ 34 opened opportunities ≠ 27 meaningful
  Post unique open 12/12 vs post meaningful users 11/12
  Retention W3→W4 = 7/9 (cohort-specific)
                            │
                            ▼
TẦNG 2: Decision outcomes (independent)
  Guided mean cycle 12.42→7.92h; comparison 12.50→11.00h
  On-time and reviewer rubric; n and guardrails visible
                            │
                            ▼
TẦNG 3: Evaluation & uncertainty
  Descriptive DiD −3h, NOT causal due rollout bias and 6 clusters
  Concurrent changes, trends, spillover, case mix and no CI
                            │
                            ▼
TẦNG 4: Action / follow-up
  Validate logs and audit evidence quality
  Design clustered trial; confirm cycle vs actual time saved
  Cost model, privacy review, rollout/rollback criteria and owners
~~~

Một người điều hành chỉ cần biết **người dùng có dùng đúng việc không và quyết định có cải thiện không**. Nhà phân tích phải có quyền drill xuống event-level **đã được bảo vệ** để kiểm tra identity, số trường hợp bỏ sót, confusion của rubric và lỗi instrumentation.

### 9.2. Tại sao n và tỷ lệ phải đi cùng nhau?

Một dashboard đo adoption thường có câu “Engagement đạt 92%” nhưng không ghi mẫu số, kỳ đo hoặc cách chọn nhóm. Con số **11/12 meaningful owners post** khác về ý nghĩa với **11/12 meaningful opportunities ở guided post**. Một tỷ lệ cao trên 12 trường hợp chưa tạo ra độ chính xác cao; n và population definition là thông tin **không thể cất hoàn toàn trong tooltip**.

Tất cả scorecards nên ghi:

- **Định nghĩa metric và units.**
- **Thời gian và cohort.**
- **Tử số/mẫu số**, người hay opportunity.
- **Data as-of và maturity.**
- **Assigned arm** (không phải “actual user” do tự chọn).
- **Data-quality warnings**.
- **Causal status:** mô tả, exploratory hay có xác nhận từ experiment.
- **Owner và hành động khi vượt ngưỡng**.

### 9.3. Chọn visualization không đánh đồng các tầng

| Tầng | Biểu đồ | Chú thích cần giữ |
| --- | --- | --- |
| Eligibility | KPI count và coverage | Chính sách eligibility |
| Usage funnel | Stage flow **opportunity-based** | 48→34→27, cùng grain |
| Weekly adoption | Line/bar theo W1–W4 | 12 eligible mỗi tuần, trùng owner |
| Retention | W3 cohort W4 repeat | 7/9, không phải 9/9 |
| Decision cycle | Dot/slope theo arm×pre/post | Means + n + rollout design |
| On-time/rubric | Grouped bars + counts | ≤10h, review policy |
| Team heterogeneity | Team-level pre/post table | 3 teams/arm, không IID |
| Value sensitivity | Break-even curve/table | Clock vs labor assumption |
| Qualitative feedback | Theo theme + response rate | Voluntary-response bias |

Không dùng **engagement tăng** làm bằng chứng chắc chắn dashboard hữu ích; cần chuỗi nối tới decision outcomes, causal evaluation và guardrails.
## 10. Thực hành Python A: từ opportunity ledger tới event log hợp lệ

Các ô Python dùng **Python 3, pandas, NumPy và matplotlib**; chạy theo thứ tự trong notebook. Dữ liệu có sẵn ngay trong code, **không cần tải file hay kết nối hệ thống bên ngoài**. Các `assert` đóng vai trò hướng dẫn đối soát cho bước thực hành, **không phải kết quả chạy đã được xác nhận** ở thời điểm viết.

### Ô 1 — Khóa thời gian, nhóm rollout và các định nghĩa

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

WEEKS = pd.to_datetime([
    "2026-10-05",
    "2026-10-12",
    "2026-10-19",
    "2026-10-26",
], utc=True)
ROLLOUT_AT_UTC = pd.Timestamp(
    "2026-10-19T00:00:00Z"
)
REVIEW_MATURED_AT_UTC = pd.Timestamp(
    "2026-11-16T00:00:00Z"
)
AS_OF_UTC = pd.Timestamp(
    "2026-12-15T00:00:00Z"
)
DEADLINE_HOURS = 10.0
EVENT_VERSION = "dashboard_decision_linkage_v1"
OUTCOME_VERSION = "decision_cycle_independent_v1"
RUBRIC_VERSION = "decision_rationale_review_v1"

assert len(WEEKS) == 4
assert WEEKS.is_monotonic_increasing
assert len(set(WEEKS)) == 4
assert WEEKS[1] < ROLLOUT_AT_UTC <= WEEKS[2]
assert AS_OF_UTC > REVIEW_MATURED_AT_UTC
assert DEADLINE_HOURS == 10.0
print(WEEKS,ROLLOUT_AT_UTC,AS_OF_UTC)
~~~

Mốc rollout và review được **khóa trước khi chấm**; nếu đổi định nghĩa deadline hoặc cách tính cycle sau khi xem kết quả, các số cũ không còn comparable.

### Ô 2 — Tạo 12 owners, sáu teams và bốn dãy đầu vào

~~~python
# owner, team, arm, opens W1..W4,
# meaningful W1..W4, cycle_hours W1..W4, rubric W1..W4
owner_specs = [
    ("u01","T01","guided",
     [0,1,2,3],[0,1,1,1],[12,11,7,6],[0,1,1,1]),
    ("u02","T01","guided",
     [1,0,2,1],[0,0,1,1],[15,14,8,8],[0,0,1,1]),
    ("u03","T02","guided",
     [1,1,3,2],[1,1,1,1],[10,9,6,6],[1,1,1,1]),
    ("u04","T02","guided",
     [0,1,1,2],[0,1,1,1],[14,12,9,7],[0,0,1,1]),
    ("u05","T03","guided",
     [0,1,1,1],[0,0,0,1],[16,15,13,10],[0,0,0,1]),
    ("u06","T03","guided",
     [1,0,2,1],[1,0,1,1],[9,12,7,8],[1,0,1,1]),
    ("u07","T04","comparison",
     [0,0,1,0],[0,0,1,0],[12,13,10,10],[0,0,1,0]),
    ("u08","T04","comparison",
     [1,0,1,1],[1,0,0,1],[11,13,11,10],[1,0,0,1]),
    ("u09","T05","comparison",
     [0,1,1,1],[0,1,1,1],[13,10,10,9],[0,1,1,1]),
    ("u10","T05","comparison",
     [0,1,1,0],[0,0,0,0],[15,16,15,15],[0,0,0,0]),
    ("u11","T06","comparison",
     [1,1,1,1],[1,1,1,1],[10,10,9,9],[1,1,1,1]),
    ("u12","T06","comparison",
     [0,0,1,1],[0,0,1,0],[14,13,12,12],[0,0,0,0]),
]

assert len(owner_specs) == 12
assert len({r[0] for r in owner_specs}) == 12
assert len({r[1] for r in owner_specs}) == 6
assert {r[2] for r in owner_specs} == {
    "guided","comparison"
}
assert all(
    len(seq) == 4
    for row in owner_specs
    for seq in row[3:]
)
assert all(
    m in (0,1) and q in (0,1)
    and opens >= m
    and 6 <= hours <= 16
    for row in owner_specs
    for opens,m,hours,q in zip(
        row[3],row[4],row[5],row[6]
    )
)

owner_table = pd.DataFrame([
    {"owner_id":row[0],
     "team_id":row[1],
     "arm":row[2]}
    for row in owner_specs
])
assert owner_table.groupby("team_id").size().eq(2).all()
assert owner_table.groupby("arm")[
    "owner_id"
].nunique().to_dict() == {
    "comparison":6,"guided":6
}
print(owner_table.to_string(index=False))
~~~

**Các mảng `meaningful` và `rubric` là dữ liệu đầu vào giả định** để kiểm tra: ở các ô sau, meaningful sẽ được **tái dựng từ event log**, còn rubric vẫn lấy từ một nguồn đánh giá độc lập, không suy từ những click.

### Ô 3 — Tạo 48 cơ hội ra quyết định từ owner×week

~~~python
opportunity_rows = []
for (
    owner_id,team_id,arm,
    open_counts,meaningful_flags,
    hours_list,rubric_list
) in owner_specs:
    for week_idx,week in enumerate(WEEKS):
        opened_at = (
            week+pd.Timedelta(hours=9)
        )
        cycle_hours = float(
            hours_list[week_idx]
        )
        finalized_at = (
            opened_at+pd.Timedelta(
                hours=cycle_hours
            )
        )
        opportunity_rows.append({
            "opportunity_id":
                f"{owner_id}-{week:%Y%m%d}",
            "owner_id":owner_id,
            "team_id":team_id,
            "arm":arm,
            "week_start_utc":week,
            "period":
                "pre" if week < ROLLOUT_AT_UTC
                else "post",
            "opportunity_opened_at_utc":
                opened_at,
            "decision_finalized_at_utc":
                finalized_at,
            "cycle_hours":cycle_hours,
            "on_time":int(
                cycle_hours<=DEADLINE_HOURS
            ),
            "rubric_pass":int(
                rubric_list[week_idx]
            ),
            "planned_opens":int(
                open_counts[week_idx]
            ),
            "planned_meaningful":int(
                meaningful_flags[week_idx]
            ),
        })

opportunities = pd.DataFrame(
    opportunity_rows
)
assert len(opportunities) == 48
assert opportunities["opportunity_id"].is_unique
assert not opportunities.duplicated([
    "owner_id","week_start_utc"
]).any()
assert opportunities.groupby(
    ["arm","period"]
).size().eq(12).all()
assert opportunities["owner_id"].nunique() == 12
assert opportunities["team_id"].nunique() == 6
assert opportunities[
    "decision_finalized_at_utc"
].le(AS_OF_UTC).all()
assert opportunities["cycle_hours"].between(6,16).all()
assert (
    opportunities["on_time"]
    == opportunities[
        "cycle_hours"
    ].le(DEADLINE_HOURS).astype(int)
).all()

print(opportunities.head(8).to_string(index=False))
~~~

Đây là **decision ledger**. Một decision opportunity được tính **dù owner không mở dashboard**. Nếu chỉ lập bảng từ log mở dashboard, những người không dùng sẽ **biến mất khỏi mẫu số**, gây survivorship bias.

### Ô 4 — Sinh event log, thêm hai retries rồi dedupe bằng event_id

~~~python
raw_events = []

def add_event(
    event_id,opportunity_id,owner_id,
    event_type,event_at
):
    raw_events.append({
        "event_id":event_id,
        "opportunity_id":opportunity_id,
        "owner_id":owner_id,
        "event_type":event_type,
        "event_at_utc":event_at,
        "ingested_at_utc":
            event_at+pd.Timedelta(minutes=5),
        "event_version":EVENT_VERSION,
    })

for row in opportunities.itertuples(index=False):
    start = row.opportunity_opened_at_utc
    for j in range(row.planned_opens):
        add_event(
            f"{row.opportunity_id}-open-{j+1}",
            row.opportunity_id,
            row.owner_id,
            "dashboard_open",
            start+pd.Timedelta(
                hours=1,minutes=j*10
            ),
        )
    if row.planned_meaningful:
        add_event(
            f"{row.opportunity_id}-context-1",
            row.opportunity_id,row.owner_id,
            "context_checked",
            start+pd.Timedelta(hours=2),
        )
        add_event(
            f"{row.opportunity_id}-reference-1",
            row.opportunity_id,row.owner_id,
            "decision_reference_attached",
            start+pd.Timedelta(
                hours=2,minutes=5
            ),
        )

canonical_generated = pd.DataFrame(raw_events)
assert len(canonical_generated) == 97
assert canonical_generated["event_id"].is_unique
assert canonical_generated[
    "event_type"
].value_counts().to_dict() == {
    "dashboard_open":43,
    "context_checked":27,
    "decision_reference_attached":27,
}

# Two duplicate deliveries (not additional user actions).
retry_ids = [
    "u01-20261026-open-1",
    "u09-20261019-reference-1",
]
retries = canonical_generated.loc[
    canonical_generated["event_id"].isin(
        retry_ids
    )
].copy()
assert len(retries) == 2
retries["ingested_at_utc"] = (
    retries["ingested_at_utc"]
    +pd.Timedelta(hours=1)
)
events_raw = pd.concat([
    canonical_generated,retries
],ignore_index=True)

events = (
    events_raw.sort_values(
        "ingested_at_utc",
        kind="stable",
    )
    .drop_duplicates(
        "event_id",keep="first"
    )
    .reset_index(drop=True)
)
assert len(events_raw) == 99
assert events_raw["event_id"].nunique() == 97
assert len(events) == 97
assert events["event_id"].is_unique
print(events["event_type"].value_counts())
~~~

**Event retries không phải hành động mới.** Nếu count raw `dashboard_open` trước dedupe, số opens sẽ thành 44 thay vì 43. Cần event UUID/idempotency có tính ổn định qua retries; chỉ ghép bằng timestamp thường không đủ.

### Ô 5 — Validation khóa, thứ tự và source lineage

~~~python
validated_events = events.merge(
    opportunities[[
        "opportunity_id","owner_id",
        "opportunity_opened_at_utc",
        "decision_finalized_at_utc",
    ]],
    on=["opportunity_id","owner_id"],
    how="left",
    validate="many_to_one",
    indicator=True,
)
assert len(validated_events) == 97
assert validated_events["_merge"].eq("both").all()
assert validated_events[
    "event_at_utc"
].ge(
    validated_events[
        "opportunity_opened_at_utc"
    ]
).all()
assert validated_events[
    "event_at_utc"
].lt(
    validated_events[
        "decision_finalized_at_utc"
    ]
).all()
assert validated_events[
    "ingested_at_utc"
].ge(
    validated_events["event_at_utc"]
).all()
assert validated_events[
    "event_version"
].nunique() == 1
assert validated_events["event_id"].notna().all()

print("Canonical event validation PASS")
~~~

**Kiểm tra timestamp quan trọng**: nếu người dùng chỉ gắn screenshot dashboard **sau khi quyết định đã được chốt**, nó không chứng minh dashboard hỗ trợ quyết định. Tương tự, nếu `opportunity_id` bị tái dùng hoặc không có quyền sở hữu hợp lệ, linkage sai.

### Ô 6 — Tái dựng meaningful use từ event sequence, không tin cờ đặt sẵn

~~~python
open_events = events.loc[
    events["event_type"].eq(
        "dashboard_open"
    )
]
context_events = events.loc[
    events["event_type"].eq(
        "context_checked"
    )
]
reference_events = events.loc[
    events["event_type"].eq(
        "decision_reference_attached"
    )
]

open_first = open_events.groupby(
    "opportunity_id"
)["event_at_utc"].min().rename("first_open")
context_first = context_events.groupby(
    "opportunity_id"
)["event_at_utc"].min().rename("first_context")
reference_first = reference_events.groupby(
    "opportunity_id"
)["event_at_utc"].min().rename("first_reference")

event_facts = (
    opportunities[["opportunity_id"]]
    .merge(
        open_events.groupby(
            "opportunity_id"
        ).size().rename(
            "open_events"
        ),
        on="opportunity_id",
        how="left",
        validate="one_to_one",
    )
    .merge(
        open_first,
        on="opportunity_id",
        how="left",
        validate="one_to_one",
    )
    .merge(
        context_first,
        on="opportunity_id",
        how="left",
        validate="one_to_one",
    )
    .merge(
        reference_first,
        on="opportunity_id",
        how="left",
        validate="one_to_one",
    )
)
event_facts["open_events"] = (
    event_facts["open_events"]
    .fillna(0).astype(int)
)
event_facts["has_open"] = (
    event_facts["open_events"].gt(0)
)
event_facts["meaningful"] = (
    event_facts["first_open"].notna()
    & event_facts["first_context"].notna()
    & event_facts["first_reference"].notna()
    & (event_facts["first_open"]
       <event_facts["first_context"])
    & (event_facts["first_context"]
       <event_facts["first_reference"])
)

panel = opportunities.merge(
    event_facts,
    on="opportunity_id",
    how="left",
    validate="one_to_one",
)
panel["meaningful"] = (
    panel["meaningful"].astype(int)
)
assert len(panel) == 48
assert panel["open_events"].sum() == 43
assert panel["has_open"].sum() == 34
assert panel["meaningful"].sum() == 27
assert (
    panel["meaningful"]
    == panel["planned_meaningful"]
).all()
assert (
    panel["open_events"]
    == panel["planned_opens"]
).all()
assert (
    panel.loc[
        panel["meaningful"].eq(1),
        "first_reference",
    ]
    <panel.loc[
        panel["meaningful"].eq(1),
        "decision_finalized_at_utc",
    ]
).all()

print(panel[[
    "opportunity_id","arm","period",
    "open_events","meaningful",
    "cycle_hours","on_time","rubric_pass",
]].head(16).to_string(index=False))
~~~

Trong thực tế **không đủ** lấy `min(open) < min(context) < min(reference)` khi nhiều sessions và workflow phức tạp: các sự kiện có thể ở **khác session**, khác dashboard version hoặc khác tác vụ. Cần session binding và event sequence validation, anti-bot checks; bài dùng một opportunity và các timestamps xây dựng hợp lệ để tập trung vào logic grain.

### Ô 7 — Funnel giữ cùng mẫu số owner-week

~~~python
n_eligible = len(panel)
n_opened_opportunities = int(
    panel["has_open"].sum()
)
n_meaningful = int(
    panel["meaningful"].sum()
)
n_opens = int(
    panel["open_events"].sum()
)

funnel = pd.DataFrame([
    {"stage":"Eligible opportunity",
     "n_opportunities":n_eligible},
    {"stage":"Any dashboard open",
     "n_opportunities":n_opened_opportunities},
    {"stage":"Meaningful linked usage",
     "n_opportunities":n_meaningful},
])
funnel["share_of_eligible"] = (
    funnel["n_opportunities"]/n_eligible
)
funnel["conversion_from_previous"] = (
    funnel["n_opportunities"]
    /funnel["n_opportunities"].shift(1)
)
funnel.loc[0,"conversion_from_previous"] = 1.0

assert n_eligible == 48
assert n_opens == 43
assert n_opened_opportunities == 34
assert n_meaningful == 27
assert np.isclose(
    n_meaningful/n_opened_opportunities,
    27/34
)
assert funnel["n_opportunities"].tolist() == [
    48,34,27
]
assert funnel[
    "n_opportunities"
].is_monotonic_decreasing

print("Raw opens:",n_opens)
print(funnel.round(4).to_string(index=False))
~~~

Funnel **48→34→27** đều đếm **opportunities**, nên stage rates có nghĩa. “43 opens” là chỉ số khối lượng events khác đơn vị, **không dùng làm mẫu số stage thứ hai**.

### Ô 8 — Weekly active, sessions và outcomes theo tuần

~~~python
weekly = (
    panel.groupby(
        "week_start_utc"
    )
    .agg(
        eligible=("opportunity_id","size"),
        dashboard_opens=("open_events","sum"),
        opened_owners=("has_open","sum"),
        meaningful_owners=("meaningful","sum"),
        on_time_decisions=("on_time","sum"),
        mean_cycle_hours=("cycle_hours","mean"),
    )
    .reindex(WEEKS)
)

assert weekly["eligible"].tolist() == [
    12,12,12,12
]
assert weekly["dashboard_opens"].tolist() == [
    5,7,17,14
]
assert weekly["opened_owners"].tolist() == [
    5,7,12,10
]
assert weekly["meaningful_owners"].tolist() == [
    4,5,9,9
]
assert weekly["on_time_decisions"].tolist() == [
    3,3,8,10
]
np.testing.assert_allclose(
    weekly["mean_cycle_hours"],
    [12.583333333333334,
     12.333333333333334,
     9.75,9.166666666666666],
)

weekly["opened_share"] = (
    weekly["opened_owners"]
    /weekly["eligible"]
)
weekly["meaningful_share"] = (
    weekly["meaningful_owners"]
    /weekly["eligible"]
)
print(weekly.round(4).to_string())
~~~

**Weekly active owners ở đây bằng owner-weeks có mở** vì mỗi owner chỉ có một opportunity/tuần trong bộ dựng. Nếu owner có nhiều opportunities thì phải dùng `nunique(owner_id)` cho active owners, trong khi meaningful opportunities vẫn đếm opportunity IDs; không được tái dùng shortcut này trong dữ liệu thật.

### Ô 9 — Unique adoption, cohort retention và post funnel

~~~python
post = panel.loc[
    panel["period"].eq("post")
].copy()
pre = panel.loc[
    panel["period"].eq("pre")
].copy()

post_open_owners = set(
    post.loc[
        post["has_open"],
        "owner_id",
    ]
)
post_meaningful_owners = set(
    post.loc[
        post["meaningful"].eq(1),
        "owner_id",
    ]
)
w3_meaningful = set(
    panel.loc[
        panel["week_start_utc"].eq(WEEKS[2])
        &panel["meaningful"].eq(1),
        "owner_id",
    ]
)
w4_meaningful = set(
    panel.loc[
        panel["week_start_utc"].eq(WEEKS[3])
        &panel["meaningful"].eq(1),
        "owner_id",
    ]
)
repeat_owners = (
    w3_meaningful&w4_meaningful
)

assert len(post_open_owners) == 12
assert len(post_meaningful_owners) == 11
assert len(w3_meaningful) == 9
assert len(w4_meaningful) == 9
assert len(repeat_owners) == 7
assert len(post) == 24
assert int(post["has_open"].sum()) == 22
assert int(post["meaningful"].sum()) == 18
assert int(pre["meaningful"].sum()) == 9
assert np.isclose(
    len(repeat_owners)/len(w3_meaningful),
    7/9
)
assert np.isclose(
    post["meaningful"].mean(),0.75
)

print({
    "post_unique_open_owners":
        len(post_open_owners),
    "post_unique_meaningful_owners":
        len(post_meaningful_owners),
    "post_opened_opportunities":
        int(post["has_open"].sum()),
    "post_meaningful_opportunities":
        int(post["meaningful"].sum()),
    "w3_to_w4_retention":
        len(repeat_owners)/len(w3_meaningful),
})
~~~

**Unique adopter, owner-week usage và cohort retention** là ba câu hỏi khác nhau. Đừng nhân “số người active × số tuần” để suy tổng meaningful opportunities khi một người có nhiều quyết định hoặc thay đổi eligibility.
## 11. Thực hành Python B: outcome, DiD, giá trị điều kiện và scorecard

### Ô 10 — Bảng arm×period và kiểm tra kết quả độc lập

~~~python
arm_period = (
    panel.groupby(["arm","period"])
    .agg(
        opportunities=("opportunity_id","size"),
        opens=("open_events","sum"),
        opened_opportunities=("has_open","sum"),
        meaningful_opportunities=("meaningful","sum"),
        on_time_decisions=("on_time","sum"),
        rubric_pass=("rubric_pass","sum"),
        total_cycle_hours=("cycle_hours","sum"),
        mean_cycle_hours=("cycle_hours","mean"),
    )
    .reindex(pd.MultiIndex.from_tuples([
        ("guided","pre"),
        ("guided","post"),
        ("comparison","pre"),
        ("comparison","post"),
    ],names=["arm","period"]))
)
arm_period["meaningful_rate"] = (
    arm_period["meaningful_opportunities"]
    /arm_period["opportunities"]
)
arm_period["on_time_rate"] = (
    arm_period["on_time_decisions"]
    /arm_period["opportunities"]
)
arm_period["rubric_pass_rate"] = (
    arm_period["rubric_pass"]
    /arm_period["opportunities"]
)

assert arm_period["opportunities"].tolist() == [
    12,12,12,12
]
assert arm_period["opens"].tolist() == [
    7,21,5,10
]
assert arm_period[
    "opened_opportunities"
].tolist() == [7,12,5,10]
assert arm_period[
    "meaningful_opportunities"
].tolist() == [5,11,4,7]
assert arm_period[
    "on_time_decisions"
].tolist() == [3,11,3,7]
assert arm_period["rubric_pass"].tolist() == [
    4,11,4,6
]
assert arm_period["total_cycle_hours"].tolist() == [
    149.0,95.0,150.0,132.0
]
np.testing.assert_allclose(
    arm_period["mean_cycle_hours"],
    [149/12,95/12,150/12,132/12],
)

print(arm_period.round(4).to_string())
~~~

**Nguồn on-time và rubric là decision ledger**, không lấy từ dashboard events. Nếu dashboard mở nhưng opportunity không có trong ledger, phải kiểm tra eligibility và identity; không nhập event đó vào denominator outcome để làm đẹp kết quả.

### Ô 11 — Difference-in-differences mô tả trên bốn thước đo

~~~python
def arm_change(column,arm):
    return float(
        arm_period.loc[(arm,"post"),column]
        -arm_period.loc[(arm,"pre"),column]
    )

def descriptive_did(column):
    return (
        arm_change(column,"guided")
        -arm_change(column,"comparison")
    )

cycle_guided_change = arm_change(
    "mean_cycle_hours","guided"
)
cycle_comparison_change = arm_change(
    "mean_cycle_hours","comparison"
)
did_cycle_hours = descriptive_did(
    "mean_cycle_hours"
)
did_meaningful_pp = 100*descriptive_did(
    "meaningful_rate"
)
did_ontime_pp = 100*descriptive_did(
    "on_time_rate"
)
did_rubric_pp = 100*descriptive_did(
    "rubric_pass_rate"
)

assert np.isclose(cycle_guided_change,-4.5)
assert np.isclose(
    cycle_comparison_change,-1.5
)
assert np.isclose(did_cycle_hours,-3.0)
assert np.isclose(did_meaningful_pp,25.0)
assert np.isclose(did_ontime_pp,100/3)
assert np.isclose(did_rubric_pp,125/3)

print({
    "guided_pre_post_change_h":
        cycle_guided_change,
    "comparison_pre_post_change_h":
        cycle_comparison_change,
    "descriptive_DiD_cycle_h":
        did_cycle_hours,
    "descriptive_DiD_meaningful_pp":
        did_meaningful_pp,
    "descriptive_DiD_ontime_pp":
        did_ontime_pp,
    "descriptive_DiD_rubric_pp":
        did_rubric_pp,
})
~~~

**Gọi rõ “descriptive DiD”**: đây là phép trừ hai mức thay đổi đã quan sát, không tự biến thành estimate nhân quả bởi rollout không ngẫu nhiên, số clusters nhỏ, parallel trends chưa kiểm chứng và có thể có thay đổi khác cùng lúc.

### Ô 12 — Phân tích biến động ở cấp team là đơn vị rollout

~~~python
team_period_cycle = (
    panel.groupby(
        ["team_id","arm","period"]
    )["cycle_hours"]
    .mean()
    .unstack("period")
    .reindex(columns=["pre","post"])
)
team_period_cycle["delta_h"] = (
    team_period_cycle["post"]
    -team_period_cycle["pre"]
)

assert len(team_period_cycle) == 6
assert np.isclose(
    team_period_cycle.loc[
        ("T01","guided"),"delta_h"
    ],-5.75
)
assert np.isclose(
    team_period_cycle.loc[
        ("T02","guided"),"delta_h"
    ],-4.25
)
assert np.isclose(
    team_period_cycle.loc[
        ("T03","guided"),"delta_h"
    ],-3.5
)
assert np.isclose(
    team_period_cycle.loc[
        ("T04","comparison"),"delta_h"
    ],-2.0
)
assert np.isclose(
    team_period_cycle.loc[
        ("T05","comparison"),"delta_h"
    ],-1.25
)
assert np.isclose(
    team_period_cycle.loc[
        ("T06","comparison"),"delta_h"
    ],-1.25
)
assert np.isclose(
    team_period_cycle.xs(
        "guided",level="arm"
    )["delta_h"].mean(),
    -4.5,
)
assert np.isclose(
    team_period_cycle.xs(
        "comparison",level="arm"
    )["delta_h"].mean(),
    -1.5,
)

print(team_period_cycle.round(4).to_string())
~~~

**Mỗi team là một cluster**, không có 48 đơn vị rollout độc lập. Với chỉ ba teams mỗi arm, **không dùng standard error giả IID để công bố causal p-value**. Chỉ nên trình bày descriptive team changes và yêu cầu pilot lớn hơn.

### Ô 13 — As-treated association chỉ để nhận biết selection bias

~~~python
association = (
    panel.groupby(["period","meaningful"])
    .agg(
        n_opportunities=("opportunity_id","size"),
        mean_cycle_hours=("cycle_hours","mean"),
        on_time_rate=("on_time","mean"),
        rubric_rate=("rubric_pass","mean"),
    )
    .reset_index()
)

assert association[
    "n_opportunities"
].sum() == 48
assert set(association["meaningful"]) == {
    0,1
}
assert association.groupby("period")[
    "n_opportunities"
].sum().to_dict() == {
    "post":24,"pre":24
}
assert association[
    "mean_cycle_hours"
].between(6,16).all()
assert association["on_time_rate"].between(0,1).all()

print(association.round(4).to_string(index=False))
print(
    "DESCRIPTIVE association only. Do NOT label as"
    " the causal effect of using the dashboard."
)
~~~

Người tự gắn dashboard reference có thể khác về kỹ năng, động lực, urgency hoặc độ khó quyết định. **So meaningful=1 với meaningful=0 không phải điều trị được randomize**. Dùng bảng này để thiết kế **phỏng vấn người không áp dụng**, chẩn đoán UX và phân khúc, không tính “số giờ dashboard tiết kiệm” chắc chắn.

### Ô 14 — Placebo trend giữa hai tuần trước rollout

~~~python
pre_by_arm_week = (
    panel.loc[panel["period"].eq("pre")]
    .groupby(["arm","week_start_utc"])[
        "cycle_hours"
    ]
    .mean()
    .unstack("week_start_utc")
    .reindex(columns=WEEKS[:2])
)

guided_pre_week_change = float(
    pre_by_arm_week.loc["guided",WEEKS[1]]
    -pre_by_arm_week.loc["guided",WEEKS[0]]
)
comparison_pre_week_change = float(
    pre_by_arm_week.loc["comparison",WEEKS[1]]
    -pre_by_arm_week.loc["comparison",WEEKS[0]]
)
placebo_pre_did = (
    guided_pre_week_change
    -comparison_pre_week_change
)

np.testing.assert_allclose(
    pre_by_arm_week.loc["guided"],
    [76/6,73/6],
)
np.testing.assert_allclose(
    pre_by_arm_week.loc["comparison"],
    [75/6,75/6],
)
assert np.isclose(
    guided_pre_week_change,-0.5
)
assert np.isclose(
    comparison_pre_week_change,0.0
)
assert np.isclose(placebo_pre_did,-0.5)

print(pre_by_arm_week.round(4).to_string())
print("One pre-period contrast:",placebo_pre_did)
~~~

**Một placebo/pre-change −0,5h với hai tuần không xác minh parallel trends.** Giữa các nhóm vẫn có thể có xu hướng khác, seasonality, case mix hoặc shock chưa đo. Với nhiều tháng lịch sử, cần **event-study pre-trend diagnostics** và phương pháp inference ở cấp randomization/cluster phù hợp.

### Ô 15 — Phép tính giá trị kinh tế *what-if*, không phải ROI đã đo

~~~python
PILOT_GUIDED_DECISIONS = int(
    arm_period.loc[
        ("guided","post"),"opportunities"
    ]
)
SHADOW_VALUE_M_PER_HOUR = 0.25
SETUP_COST_M = 12.0
PILOT_SUPPORT_COST_M = 2.0

hypothetical_hours_saved = (
    PILOT_GUIDED_DECISIONS
    *max(-did_cycle_hours,0.0)
)
hypothetical_value_m = (
    hypothetical_hours_saved
    *SHADOW_VALUE_M_PER_HOUR
)
pilot_cost_m = (
    SETUP_COST_M+PILOT_SUPPORT_COST_M
)
hypothetical_net_value_m = (
    hypothetical_value_m-pilot_cost_m
)
break_even_hours_per_decision = (
    pilot_cost_m
    / (
        PILOT_GUIDED_DECISIONS
        *SHADOW_VALUE_M_PER_HOUR
    )
)

assert PILOT_GUIDED_DECISIONS == 12
assert np.isclose(
    hypothetical_hours_saved,36.0
)
assert np.isclose(hypothetical_value_m,9.0)
assert np.isclose(pilot_cost_m,14.0)
assert np.isclose(
    hypothetical_net_value_m,-5.0
)
assert np.isclose(
    break_even_hours_per_decision,
    14/(12*0.25),
)
print({
    "hypothetical_hours":hypothetical_hours_saved,
    "hypothetical_value_m":hypothetical_value_m,
    "pilot_cost_m":pilot_cost_m,
    "hypothetical_net_m":hypothetical_net_value_m,
    "break_even_hours_per_decision":
        break_even_hours_per_decision,
})
~~~

**Hai giả định mạnh chưa được xác nhận:** (1) DiD −3h là effect do chương trình; (2) 3h cycle giảm =3h labor freed. Nếu phần lớn thời gian giảm là chờ email, *actual effort* có thể gần như không đổi. Chi phí 14 triệu cũng là giả định cho cửa sổ pilot; không tự quy nó thành chi phí mỗi tuần hoặc cả năm.

### Ô 16 — Vẽ pre/post theo nhánh và diễn giải đúng

~~~python
plot_data = arm_period.reset_index()

fig,ax = plt.subplots(figsize=(8,4))
for arm in ["guided","comparison"]:
    subset = (
        plot_data.loc[
            plot_data["arm"].eq(arm)
        ]
        .set_index("period")
        .reindex(["pre","post"])
    )
    ax.plot(
        ["Pre","Post"],
        subset["mean_cycle_hours"],
        marker="o",
        label=arm,
    )
    for x,y in zip(
        ["Pre","Post"],
        subset["mean_cycle_hours"]
    ):
        ax.annotate(
            f"{y:.2f} h",
            (x,y),
            xytext=(0,8),
            textcoords="offset points",
            ha="center",
        )

ax.set(
    title=(
        "Decision cycle by rollout arm"
        " — descriptive, not causal"
    ),
    ylabel="Mean cycle time (hours)",
    xlabel="Period",
)
ax.legend(title="Rollout arm")
plt.tight_layout()
plt.show()

assert np.isclose(
    plot_data.loc[
        plot_data["arm"].eq("guided")
        &plot_data["period"].eq("post"),
        "mean_cycle_hours",
    ].iloc[0],95/12
)
~~~

Line plot nêu mean có **n=12 decisions mỗi arm×period**, **không hiển thị CI** vì bài chưa có thiết kế/inference phù hợp. Hai điểm pre/post không kiểm tra được seasonal trend hay learning curve; nếu dùng executive dashboard, ghi caveat cạnh hình.

### Ô 17 — Bảng bàn giao scorecard có contract và cảnh báo

~~~python
scorecard = pd.DataFrame([{
    "metric_version":
        "dashboard_effectiveness_demo_v1",
    "event_version":EVENT_VERSION,
    "outcome_version":OUTCOME_VERSION,
    "rubric_version":RUBRIC_VERSION,
    "data_as_of_utc":str(AS_OF_UTC),
    "rollout_at_utc":str(ROLLOUT_AT_UTC),
    "rollout_unit":"team (nonrandom)",
    "arms":"guided | comparison",
    "n_teams":panel["team_id"].nunique(),
    "n_owners":panel["owner_id"].nunique(),
    "n_eligible_owner_weeks":len(panel),
    "n_raw_events":len(events_raw),
    "n_deduplicated_events":len(events),
    "n_dashboard_opens":n_opens,
    "n_opened_owner_weeks":n_opened_opportunities,
    "n_meaningful_owner_weeks":n_meaningful,
    "post_unique_open_owners":
        len(post_open_owners),
    "post_unique_meaningful_owners":
        len(post_meaningful_owners),
    "w3_to_w4_meaningful_retention":
        len(repeat_owners)/len(w3_meaningful),
    "guided_cycle_pre_h":float(
        arm_period.loc[
            ("guided","pre"),"mean_cycle_hours"
        ]
    ),
    "guided_cycle_post_h":float(
        arm_period.loc[
            ("guided","post"),"mean_cycle_hours"
        ]
    ),
    "comparison_cycle_pre_h":float(
        arm_period.loc[
            ("comparison","pre"),"mean_cycle_hours"
        ]
    ),
    "comparison_cycle_post_h":float(
        arm_period.loc[
            ("comparison","post"),"mean_cycle_hours"
        ]
    ),
    "descriptive_did_cycle_h":did_cycle_hours,
    "descriptive_did_meaningful_pp":
        did_meaningful_pp,
    "descriptive_did_ontime_pp":
        did_ontime_pp,
    "descriptive_did_rubric_pp":
        did_rubric_pp,
    "hypothetical_hours_saved":
        hypothetical_hours_saved,
    "hypothetical_value_m":
        hypothetical_value_m,
    "hypothetical_pilot_net_m":
        hypothetical_net_value_m,
    "causal_identification":
        "NOT ESTABLISHED",
    "production_readiness":
        "NOT READY: toy sample, weak assignment",
}])

assert len(scorecard) == 1
assert scorecard.shape[1] >= 30
assert scorecard.loc[
    0,"n_eligible_owner_weeks"
] == 48
assert scorecard.loc[
    0,"n_deduplicated_events"
] == 97
assert scorecard.loc[
    0,"n_meaningful_owner_weeks"
] == 27
assert np.isclose(
    scorecard.loc[0,"descriptive_did_cycle_h"],
    -3.0
)
assert scorecard.loc[
    0,"causal_identification"
] == "NOT ESTABLISHED"
print(scorecard.round(5).to_string(index=False))
~~~

**Scorecard không tự chứng minh “dashboard hiệu quả”.** Nó giữ denominator, source/metric versions và thông điệp causal chưa được xác nhận. Nếu gửi cho lãnh đạo, nên tách một câu **phát hiện chắc chắn** (usage counts/outcomes) khỏi một câu **giả thuyết** (dashboard có thể liên quan).

### Ô 18 — Thử dữ liệu lỗi: reference sau quyết định phải bị loại

~~~python
reference_sample = events.loc[
    events["event_type"].eq(
        "decision_reference_attached"
    )
].iloc[[0]].copy()

finalized_lookup = (
    opportunities.set_index(
        "opportunity_id"
    )["decision_finalized_at_utc"]
)
reference_sample["event_id"] = (
    "invalid_reference_after_decision"
)
reference_sample["event_at_utc"] = (
    reference_sample["opportunity_id"]
    .map(finalized_lookup)
    +pd.Timedelta(minutes=1)
)
reference_sample["ingested_at_utc"] = (
    reference_sample["event_at_utc"]
    +pd.Timedelta(minutes=5)
)

negative_test = reference_sample.merge(
    opportunities[[
        "opportunity_id",
        "decision_finalized_at_utc",
    ]],
    on="opportunity_id",
    validate="many_to_one",
)
invalid_after_decision = (
    negative_test["event_at_utc"]
    >=negative_test["decision_finalized_at_utc"]
)
assert len(negative_test) == 1
assert invalid_after_decision.sum() == 1

# Do not add the invalid synthetic event to canonical logs.
assert len(events) == 97
assert events["event_id"].is_unique
assert panel["meaningful"].sum() == 27
print("Negative test correctly detects late reference")
~~~

Một dashboard tốt có thể tăng số lượng **reference attachments sau khi quyết định đã chốt** do người dùng hoàn thiện giấy tờ; việc đó không chứng minh thông tin được dùng **trước quyết định**. Event sequencing, identity, as-of và source validation là phần của **measurement validity**, không phải chỉ của ETL engineering.

## 12. SQL minh họa: xây usage facts không làm mất người không sử dụng

Giả định **PostgreSQL** và ba nguồn hợp đồng:

- `decision_opportunities`: một dòng/opportunity, có owner/team, mở và chốt, review; là **bảng nguồn của denominator**.
- `dashboard_events_raw`: event log có event_id và ingestion retries.
- `team_rollout_assignments`: assignment theo team đã version/as-of, một hàng/team.

Tên bảng trong SQL chỉ là minh họa, không truy xuất nguồn thật và chưa được thực thi.

### 12.1. Dedupe trước khi join, giữ 0-open opportunities bằng LEFT JOIN

~~~sql
-- Schematic PostgreSQL; ensure as-of and one row per
-- opportunity/team in canonical source contracts.
WITH canonical_events AS (
    SELECT *
    FROM (
        SELECT
            e.*,
            ROW_NUMBER() OVER (
                PARTITION BY event_id
                ORDER BY ingested_at_utc
            ) AS rn
        FROM dashboard_events_raw AS e
        WHERE ingested_at_utc <
          TIMESTAMPTZ '2026-12-15 00:00:00+00'
    ) x
    WHERE rn = 1
),
eligible_decisions AS (
    SELECT
        d.opportunity_id,
        d.owner_id,
        d.team_id,
        DATE_TRUNC(
            'week',
            d.opportunity_opened_at_utc AT TIME ZONE 'UTC'
        ) AT TIME ZONE 'UTC' AS week_start_utc,
        d.opportunity_opened_at_utc,
        d.decision_finalized_at_utc,
        EXTRACT(
            EPOCH FROM (
                d.decision_finalized_at_utc
                -d.opportunity_opened_at_utc
            )
        ) / 3600.0 AS cycle_hours
    FROM decision_opportunities AS d
    WHERE d.opportunity_opened_at_utc >=
          TIMESTAMPTZ '2026-10-05 00:00:00+00'
      AND d.opportunity_opened_at_utc <
          TIMESTAMPTZ '2026-11-02 00:00:00+00'
      AND d.decision_finalized_at_utc IS NOT NULL
),
stage_times AS (
    SELECT
        d.opportunity_id,
        d.owner_id,
        d.team_id,
        d.week_start_utc,
        d.cycle_hours,
        COUNT(e.event_id) FILTER (
            WHERE e.event_type = 'dashboard_open'
        ) AS dashboard_opens,
        MIN(e.event_at_utc) FILTER (
            WHERE e.event_type = 'dashboard_open'
        ) AS first_open,
        MIN(e.event_at_utc) FILTER (
            WHERE e.event_type = 'context_checked'
        ) AS first_context,
        MIN(e.event_at_utc) FILTER (
            WHERE e.event_type =
                'decision_reference_attached'
        ) AS first_reference
    FROM eligible_decisions AS d
    LEFT JOIN canonical_events AS e
      ON e.opportunity_id = d.opportunity_id
     AND e.owner_id = d.owner_id
     AND e.event_at_utc >= d.opportunity_opened_at_utc
     AND e.event_at_utc < d.decision_finalized_at_utc
    GROUP BY
        d.opportunity_id,d.owner_id,d.team_id,
        d.week_start_utc,d.cycle_hours
)
SELECT
    s.*,
    CASE WHEN dashboard_opens > 0
         THEN 1 ELSE 0 END AS opened_opportunity,
    CASE WHEN first_open IS NOT NULL
           AND first_context > first_open
           AND first_reference > first_context
         THEN 1 ELSE 0 END AS meaningful_proxy
FROM stage_times AS s;
~~~

**Cần sửa cho dữ liệu thật:** user có nhiều sessions, reference phải gắn đúng dashboard session/snapshot, context + reference có thể xảy ra nhiều lần và **MIN riêng ba event không đủ** chứng minh tồn tại một chuỗi hợp lệ nếu có interleaving. Cần dùng session-id/order hoặc window matching. Với hoàn tất chưa chốt, ví dụ SQL đang **lọc bỏ** decisions pending nên không áp dụng nguyên trạng cho live scorecard: production phải giữ toàn bộ eligible opportunities và hiển thị pending/censored riêng. Bài dựng có 48 decisions đã chốt, nên không có rủi ro đó trong số học minh họa.

### 12.2. Tổng hợp metric với denominator đúng grain

~~~sql
-- Illustrative table created from a validated opportunity
-- grain; do not aggregate dashboard events directly.
SELECT
    arm,
    period,
    COUNT(*) AS eligible_opportunities,
    SUM(dashboard_opens) AS opens,
    SUM(opened_opportunity) AS opened_opportunities,
    SUM(meaningful_proxy) AS meaningful_opportunities,
    SUM(
        CASE WHEN cycle_hours <= 10
             THEN 1 ELSE 0 END
    ) AS on_time_decisions,
    AVG(cycle_hours) AS mean_cycle_hours,
    SUM(meaningful_proxy)::numeric
        / NULLIF(COUNT(*), 0)
        AS meaningful_opportunity_rate
FROM validated_decision_dashboard_facts
GROUP BY arm, period
ORDER BY arm, period;
~~~

**Không chia AVG cycle của users đã dùng dashboard cho tất cả eligible users**; outcome phải tính trên đúng population như decision opportunity ledger. Tương tự, nếu có nhiều opportunities/owner-week, dùng distinct owners cho active-user metrics và COUNT opportunities cho workflow coverage.

## 13. Đánh giá giá trị dashboard cần thử nghiệm và định tính

### 13.1. Phỏng vấn và usability quan trọng dù event log đầy đủ

Một người có thể mở dashboard nhiều nhưng không tin dữ liệu do metric definition khó hiểu. Người khác không mở vì họ có báo cáo tự động đầy đủ hơn. Vì vậy sau pilot nên hỏi:

- Đâu là **quyết định thật** cần dashboard hỗ trợ?
- Trước đây họ lấy số ở đâu, mất bao lâu để xác nhận?
- Dashboard có **giảm tranh cãi về metric definition** không?
- Họ có gặp dữ liệu sai hoặc chậm cập nhật không?
- Họ đã thay đổi hành động gì từ insight, có văn bản/decision record không?
- Có quyết định bị trì hoãn vì dashboard không đáng tin không?
- Nhóm không sử dụng thiếu quyền truy cập, kiến thức, nhu cầu hay giá trị?
- Dashboard có làm người dùng phụ thuộc quá mức và bỏ qua nguồn chứng cứ khác không?

Định tính không thay thế outcome measurement, nhưng giúp giải thích **tại sao funnel rơi** và thiết kế lại dashboard đúng nhu cầu.

### 13.2. Thử nghiệm nào sẽ mạnh hơn?

Với dashboard đã có cho mọi người, can thiệp có thể là **guided decision brief** thay vì dashboard access. Một thiết kế mạnh hơn:

1. **Randomize ở cấp team** đủ nhiều clusters để giảm spillover; stratify theo baseline workload/role nếu phù hợp.
2. Chốt **primary outcome** trước: mean time-to-decision hoặc on-time rate theo decision ledger.
3. Chốt quality guardrails và analysis plan: missing decisions, censoring, case complexity, multiple outcomes.
4. Tính **power** với intra-cluster correlation; không dùng 48 decisions như 48 randomized units nếu randomization là team.
5. Giữ **intention-to-treat** cho mọi teams được gán, dù họ không dùng dashboard.
6. Log exposure và use để hiểu compliance, nhưng **không** dùng post-treatment usage để chọn mẫu phân tích ITT.
7. Đánh giá qua đủ thời gian trước/sau để đo learning curve, workflow maturity và seasonality.
8. Kiểm tra pre-trends, balance, spillover, concurrent changes và fidelity.
9. Với stepped-wedge, cần nhiều bước rollout, calendar effects và thiết kế tránh prior treatment contamination.
10. Công bố **effect size, uncertainty và null/negative results** cùng chi phí, không chỉ p-value.

**Điểm mấu chốt:** Nếu điều trị là *nhận hướng dẫn*, kết quả xác định là ITT của hướng dẫn; nếu muốn biết *dashboard bản thân nó giúp gì*, cần thiết kế trong đó **quyền truy cập/tính năng dashboard** là can thiệp phù hợp, hoặc ước lượng có giả định bổ sung.

### 13.3. Khi không thể randomize

Có thể cân nhắc longitudinal matched cohort, interrupted time series, DiD với **nhiều pre-periods**, synthetic control/other quasi-experiments khi có dữ liệu, nhưng phải kiểm tra identification assumptions chặt:

- rollout không xảy ra vì một shock chỉ tác động treatment;
- không có khác biệt xu hướng không quan sát;
- chưa có pre-anticipation;
- không có treatment spillover hoặc xử lý interference đúng;
- changes in role/task mix được đo trước;
- outcome definition ổn định qua thời gian;
- missingness không liên quan trực tiếp tới outcome.

Với **chỉ bốn tuần và sáu teams**, ví dụ bài **không đủ** để đưa ra causal conclusion tin cậy. Một kết luận trung thực là: “Pilot có **tín hiệu tích cực về adoption và tốc độ**; cần thử nghiệm và đo hiệu quả làm việc thực tế trước khi mở rộng.”

### 13.4. Giám sát sau rollout

Nếu dashboard được triển khai dài hạn, scorecard nên phân biệt:

- **Lagging:** decision cycle, rework, quality, business impact.
- **Leading:** meaningful-use rate trên eligible opportunities, data freshness, missing-event rate.
- **Adoption:** meaningful users retention theo cohort; role-based breakdown và nonuser reasons.
- **Data health:** event duplication, identity matching, late arrivals, dashboard version, missing attribution.
- **Guardrails:** inaccurate decisions, elevated alert fatigue, privacy, extra reporting burden, access issues.
- **Cost:** engineering maintenance, training, compute, data QA, time spent reading dashboard.

Một quy tắc “nếu meaningful use giảm, gửi thêm email” chỉ hợp lý khi đã biết vấn đề là **nhận biết/khả năng tiếp cận**. Nếu dashboard không đáng tin hoặc không trả lời đúng câu hỏi, tăng số thông báo có thể khiến opens tăng mà hiệu quả giảm.

### 13.5. Metric gaming và Goodhart's law

Khi team được thưởng dựa trên số lượt mở hoặc bắt buộc attach dashboard snapshot cho mọi quyết định, các events có thể tăng mà nội dung quyết định không cải thiện. Các dấu hiệu cần giám sát:

- Spike opens ngay trước ngày báo cáo.
- Context clicks liên tiếp trong vài giây không đủ để đọc.
- References trùng một snapshot giữa các loại quyết định không liên quan.
- Nhiều reference được gắn sau thời điểm chốt.
- Rubric pass tăng do chấm dễ hơn, không phải chất lượng cao hơn.
- Decision cycle giảm vì gắn timestamp muộn hoặc loại pending decisions.
- Người dùng mở dashboard nhưng vẫn sử dụng file bên ngoài làm nguồn chính.

Không đặt một vanity KPI duy nhất thành mục tiêu thưởng/phạt. Cần **đối soát độc lập**, metrics đa chiều, qualitative review và thiết kế an toàn để người dùng báo lỗi thay vì “đẹp số”.
## 14. Những sai lầm khiến dashboard được dùng nhiều nhưng đánh giá sai hiệu quả

| Sai lầm | Vì sao sai? | Cách kiểm soát |
| --- | --- | --- |
| Xem **opens** là thành công kinh doanh | Mở trang không có hành động/decision | Phân biệt reach, meaningful và outcome |
| Chia meaningful owner-weeks cho page views | Tử số và mẫu số khác grain | Funnel cùng eligible opportunities |
| Lấy số người có quyền thay cho người có nhu cầu quyết định | Eligibility có thể khác access | Decision opportunity ledger độc lập |
| Chỉ lấy users đã mở làm mẫu số adoption | Loại người không dùng, chỉ số tự cao | Giữ tất cả eligible owners |
| Lấy “context_checked” là đã hiểu số liệu | Click là hành vi, không chứng minh nhận thức | Audit snapshot/decision evidence |
| Coi “decision_reference_attached” là quyết định tốt | Có thể là điền mẫu sau khi chốt | Independent rubric + timestamp |
| Cộng raw events có retry | Đếm lặp hành động | Stable event_id, dedupe |
| Join dashboard opens 1:n vào decisions rồi COUNT quyết định | Fanout denominator | Aggregate event log về opportunity trước |
| Gắn event với decision chỉ bằng ngày và user | Một người có nhiều quyết định | Cùng opportunity_id, owner, thời gian |
| Gọi DAU/WAU từ session count | Người dùng có thể mở nhiều phiên | Distinct owners và eligible denominator |
| Gọi cùng tổng active W3/W4 là 100% retention | Owner sets có thể khác | Cohort intersection 7/9 |
| Dùng on-time theo số quyết định đã chốt, bỏ pending | Survivorship/censoring bias | All eligible decisions + overdue policy |
| Xem time-to-decision là giờ lao động | Bao gồm waiting/collaboration time | Đo active work time riêng |
| Dùng rubric được tạo từ dashboard clicks | Metric vòng tròn, dễ gaming | Independent reviewed outcomes |
| Thấy meaningful users có outcome tốt hơn rồi gọi causal | Self-selection và case mix | Randomize/strong quasi-experiment |
| Đổi người dùng tự nguyện thành treatment arm | As-treated selection bias | Assigned arm/ITT |
| DiD hai tuần pre/post tức là tác động chính xác | Parallel trends chưa chứng minh | Nhiều pre periods, checks, robust design |
| Dùng 48 opportunity rows như 48 randomized users | Treatment theo team, correlation | Team cluster inference phù hợp |
| T-test IID, CI hẹp trên 3 teams/arm | Giả độc lập, n cluster nhỏ | Không tuyên bố p-value giả chắc |
| Không đo exposure contamination | Teams chia sẻ hướng dẫn | Log training, team/role spillover |
| Thấy chất lượng tăng chỉ vì checklist mới | Chấm theo rubric/standard đổi | Giữ rubric version và independent reviewers |
| Tính adoption ngày hôm nay khi logs chưa ingest đủ | Delayed events | As-of, completeness và lag dashboard |
| Điều chỉnh threshold sau khi thấy outcome | Metric shopping | Prespecified evaluation plan |
| Tính ROI từ 3h cycle giảm × hourly wage | Không chắc 3h là work time hoặc causal | Measure real savings, shadow value sensitivity |
| Gọi EV/ROI mô phỏng là tiền đã tiết kiệm | Không có đối chứng/cost reconciliation | Hypothetical scenario được ghi rõ |
| Chỉ nhìn happy-path, bỏ alert fatigue | Dashboard có thể khiến quyết định sai nhanh hơn | Quality, reversals, rework, SLA guardrails |
| Truy cập event-level để chấm hiệu suất cá nhân | Rủi ro privacy và trust | Privacy review, minimization, team aggregates |
| Đặt thưởng theo click count | Goodhart/gaming | Multi-metric health và qualitative audit |
| So rollout cohorts không cùng loại quyết định | Case-mix confounding | Stratification/adjustment trước intervention |

## 15. Bài tập thực hành

**Bài 1 — Xác định đối tượng đo.** Trong ví dụ, có bao nhiêu owners, teams, tuần và decision opportunities? Rollout theo đơn vị nào? Vì sao không lấy số opens làm denominator ra quyết định?

**Bài 2 — Event log và idempotency.** Từ 43 opens, 27 context checks và 27 references, tính canonical events. Hai sự kiện retry làm raw log có bao nhiêu rows? Vì sao không tính retry là hành động mới?

**Bài 3 — Funnel đúng grain.** Viết funnel eligible opportunity → opened opportunity → meaningful opportunity; tính tỷ lệ theo eligible và tỷ lệ meaningful trên opened. Vì sao 27/43 không phải conversion của opportunity funnel?

**Bài 4 — Adoption post.** Phân biệt số unique owners mở ít nhất một lần post, meaningful owners post, opened owner-weeks post và meaningful owner-weeks post. Tính từng tỷ lệ với denominator hợp lệ.

**Bài 5 — Retention.** Nếu W3 có 9 meaningful owners và W4 cũng có 9, trong đó 7 cùng người, tính tỷ lệ giữ lại W3→W4. Vì sao 9/9 hoặc 9/12 không phải cùng metric?

**Bài 6 — Weekly active.** Dùng bảng theo tuần, tính tỷ lệ owners mở và tỷ lệ meaningful của W1, W2, W3, W4 trên 12 eligible owners/tuần. Nêu hạn chế shortcut này khi một owner có nhiều opportunities.

**Bài 7 — Decision cycle.** Tính mean cycle guided pre/post và comparison pre/post từ tổng giờ và 12 opportunities mỗi cell. Nhóm nào có thay đổi trước–sau lớn hơn về số giờ? Nêu vì sao chưa suy causal.

**Bài 8 — Difference-in-differences.** Tính descriptive DiD về mean cycle hours. Viết một câu diễn giải chính xác và một câu diễn giải sai cần tránh.

**Bài 9 — On-time và rubric.** Với deadline10 giờ, tính on-time rate và rubric pass rate ở mỗi arm×period, sau đó tính hai descriptive DiD ở điểm phần trăm. Tại sao rubric phải tách khỏi dashboard events?

**Bài 10 — Team-level inference.** Nêu mean cycle pre/post và delta của T01 và T04. Tại sao không được coi 48 quyết định là 48 đơn vị treatment độc lập và công bố CI rất hẹp?

**Bài 11 — Kiểm tra song song xu hướng.** Dùng guided mean W1=76/6, W2=73/6, comparison W1=75/6 và W2=75/6. Tính chênh-lệch-trong-chênh-lệch giữa hai tuần pre; có đủ để kết luận parallel trends không?

**Bài 12 — Association vs treatment effect.** Tại sao so outcome của meaningful=1 với meaningful=0 không phải causal estimate? Nếu muốn đo tác động của *hướng dẫn dashboard*, nên chọn estimand nào khi một số người không tuân thủ?

**Bài 13 — Hypothetical value.** Nếu tạm cho rằng DiD−3h/decision là causal và đúng bằng giờ lao động tiết kiệm, có 12 guided post decisions và giá shadow 0,25 triệu VND/h, giá trị là bao nhiêu? Trừ 14 triệu chi phí pilot thì còn bao nhiêu? Giờ tiết kiệm/decision hòa vốn?

**Bài 14 — Event ordering và leakage.** Một reference được tạo sau timestamp chốt quyết định, nhưng dashboard mở trước đó. Có được tính opportunity meaningful theo quy tắc bài không? Nêu thêm hai kiểm tra timestamp/identity quan trọng.

**Bài 15 — Thiết kế nghiên cứu mạnh hơn.** Đề xuất một clustered rollout/A/B để đo chất lượng hỗ trợ quyết định của dashboard, gồm unit randomization, primary outcome, guardrail, ITT, timing, power và cách xử lý spillover.

**Bài 16 — Decision memo.** Viết 8–10 câu cho Product/Operations: mô tả usage, adoption, retention, outcome, descriptive DiD, lý do chưa suy nhân quả, rủi ro ROI clock-vs-labor, dữ liệu cần thu thập và một kế hoạch thử nghiệm tiếp theo.

## 16. Đáp án tự đối chiếu

1. **Bài 1:** Có **12 owners**, **6 teams**, **4 tuần**, **48 owner-week decision opportunities**. Rollout guided briefing ở cấp **team**, ba teams guided và ba comparison, **không randomize**. Mẫu số outcome/meaningful opportunity đến từ decision ledger, không phải page opens; người không dùng vẫn có quyết định và phải nằm trong denominator.

2. **Bài 2:** Canonical events = \(43+27+27=\boxed{97}\). Hai retries làm raw log có **99 rows**, nhưng distinct `event_id` vẫn **97**. Retry chỉ là delivery lại cùng event, không phải người dùng thao tác mới; nếu không dedupe, opens và references có thể bị tăng giả.

3. **Bài 3:** Funnel owner-week là **48 eligible →34 opened →27 meaningful**. Opened coverage \(34/48=\boxed{70,83\%}\); meaningful coverage \(27/48=\boxed{56,25\%}\); open→meaningful \(27/34=\boxed{79,41\%}\). 43 là **số event opens**, khác grain opportunities; \(27/43≈62,79\%\) không phải conversion stage đúng đơn vị và sẽ bị méo khi người dùng mở nhiều lần.

4. **Bài 4:** Post có **12/12 owners** mở ít nhất một lần = **100% unique opener reach**; **11/12 owners** meaningful ít nhất một lần = **91,67% unique meaningful adopter coverage**. Có **22/24 owner-weeks** mở = **91,67% opened-opportunity rate**, và **18/24 owner-weeks** meaningful = **75,00% meaningful opportunity coverage**. Nếu chỉ xét opportunities có mở, \(18/22=\boxed{81,82\%}\) đạt meaningful.

5. **Bài 5:** Retention cohort W3→W4 \(7/9=\boxed{77,78\%}\). Mẫu số là **owners meaningful W3**, tử số là **những người ấy cũng meaningful W4**. \(9/9=100\%\) chỉ so tổng counts, không kiểm tra danh tính; \(9/12=75\%\) là active share trên eligible owners W4.

6. **Bài 6:** Opened shares W1–W4: **5/12=41,67%**, **7/12=58,33%**, **12/12=100%**, **10/12=83,33%**. Meaningful shares: **4/12=33,33%**, **5/12=41,67%**, **9/12=75%**, **9/12=75%**. Vì một owner có **một opportunity mỗi tuần** trong bài, counts owner-week và distinct active owners trùng nhau; production có nhiều opportunities phải tách hai grain.

7. **Bài 7:** Guided pre \(149/12=\boxed{12,4167h}\), post \(95/12=\boxed{7,9167h}\), thay đổi **−4,5h**. Comparison pre \(150/12=\boxed{12,5h}\), post \(132/12=\boxed{11,0h}\), thay đổi **−1,5h**. Guided giảm nhiều hơn **3h** ở descriptive differences, nhưng teams không random, case mix và changes đồng thời chưa kiểm soát.

8. **Bài 8:** Descriptive DiD \( (7,9167-12,4167)-(11-12,5)=(-4,5)-(-1,5)=\boxed{-3,0h/decision}\). Câu đúng: “Trong dữ liệu dựng, nhóm guided giảm mean cycle thêm **3 giờ** so với mức thay đổi của comparison qua hai giai đoạn.” Câu sai: “Dashboard được chứng minh làm mỗi quyết định nhanh hơn 3 giờ” vì DiD này **không đủ nhận diện nhân quả**.

9. **Bài 9:** On-time guided **3/12=25%** pre → **11/12=91,67%** post; comparison **3/12=25%** → **7/12=58,33%**; DiD \((8/12)-(4/12)=\boxed{+33,33\text{ pp}}\). Rubric guided **4/12=33,33%** → **11/12=91,67%**; comparison **4/12=33,33%** → **6/12=50%**; DiD \((7/12)-(2/12)=\boxed{+41,67\text{ pp}}\). Rubric phải do reviewer độc lập chấm chất lượng/biện giải, không suy từ click/reference, để tránh metric vòng tròn và Goodhart.

10. **Bài 10:** T01 guided pre **13h**, post **7,25h**, Δ**−5,75h**; T04 comparison pre **12,25h**, post **10,25h**, Δ**−2h**. Treatment gán ở cấp **team**, nên within-team owners/decisions có tương quan và chia sẻ quy trình. Chỉ ba teams mỗi nhánh, không coi 48 opportunity rows là 48 randomized units; không báo CI/p-value giả chắc chắn.

11. **Bài 11:** Guided W1 \(76/6≈12,6667\), W2 \(73/6≈12,1667\), Δ**−0,5h**. Comparison W1=W2 \(75/6=12,5\), Δ0. Pre-placebo contrast **−0,5h**. **Chưa đủ** khẳng định parallel trends với chỉ hai tuần và không có randomization; cần thêm pre periods và kiểm tra case mix/concurrent interventions.

12. **Bài 12:** Meaningful use do người tự lựa chọn, cùng bị ảnh hưởng bởi kỹ năng, workload, ease/urgency và manager requirements; so hai nhóm theo use là **as-treated selection bias**, không phải treatment effect. Nếu randomize **chương trình hướng dẫn**, estimand nên là **ITT của assignment vào guided briefing** trên tất cả eligible decisions/owners theo arm, kể cả người không tuân thủ. Muốn effect of actual use cần instrumental-variable/exclusion restriction hoặc thiết kế khác, không tự suy.

13. **Bài 13:** Hypothetical freed hours \(12×3=\boxed{36h}\); giá trị \(36×0,25=\boxed{9\text{ triệu VND}}\); net \(9-14=\boxed{-5\text{ triệu VND}}\); break-even \(14/(12×0,25)=\boxed{4,6667h/decision}\). Đây là **mô hình điều kiện**, không phải tiết kiệm thật, vì clock time không bằng labor time và hiệu quả nhân quả chưa được xác nhận.

14. **Bài 14:** **Không** đạt meaningful theo hợp đồng bài vì phải có chuỗi **open→context→reference** trước `decision_finalized_at`. Cần kiểm tra event owner đúng opportunity owner, timestamps sau `opportunity_opened_at`, event order/record có cùng context/session/snapshot, dedupe event retries và dữ liệu chưa bị backfill từ tương lai.

15. **Bài 15:** Ví dụ: đủ số **teams** tương đương được randomize guided briefing vs business-as-usual (không tách owners trong một team vì có spillover); prespecify **mean decision cycle** hoặc on-time rate làm primary; quality/rework/privacy làm guardrails; đo tất cả eligible opportunities theo **ITT**; nhiều pre periods và đủ follow-up, kiểm tra maturity; power theo **intra-cluster correlation** và số teams; theo dõi contamination, rollout fidelity, case mix; tính effect/uncertainty ở cấp cluster/randomization và công bố null results.

16. **Bài 16:** Ví dụ memo: “Trong bộ dữ liệu tổng hợp có **12 owners, 6 teams và 48 cơ hội quyết định** qua bốn tuần, hệ thống ghi **43 lượt mở dashboard** nhưng chỉ **34 opportunities có mở** và **27 opportunities có meaningful linkage**. Ở hai tuần post, toàn bộ **12 owners** mở dashboard ít nhất một lần nhưng chỉ **11 owners** có meaningful use, và **18/24 opportunities** được gắn vào dashboard theo quy tắc. Retention meaningful users W3→W4 là **7/9**, tức **77,78%**. Guided teams có mean cycle **12,42→7,92 giờ**, comparison teams **12,50→11,00 giờ**, tương ứng descriptive DiD **−3 giờ/decision**. On-time rate và independent rubric đều tăng ở guided, nhưng không nên nhầm outcome với clicks. Rollout **không ngẫu nhiên**, chỉ ba teams mỗi arm, không đủ pre-trend evidence nên chưa suy được tác động nhân quả hay p-value tin cậy. Giả định 3 giờ cycle giảm đều là giờ lao động sẽ tạo value mô phỏng **9 triệu** so chi phí **14 triệu**, nhưng chưa phải cash savings hoặc ROI. Bước tiếp theo là audit event linkage và rubric, đo active working time/cost, thu thập nhiều lịch sử và xây clustered randomized pilot. Scorecard cần công bố eligibility, cohort, versions, n, data freshness, privacy và owner, không tối ưu page views đơn lẻ.”

## 17. Checklist triển khai và vận hành đo lường

### Câu hỏi, dân số và hợp đồng đo

- [ ] Có người sử dụng, quyết định cần hỗ trợ và mục tiêu kinh doanh cụ thể.
- [ ] Chốt **eligible decision opportunities**, không lấy active sessions làm mẫu số.
- [ ] Chốt user_id, team_id, opportunity_id, session_id và event_id có quyền truy cập phù hợp.
- [ ] Phân biệt người được cấp quyền, được mời, đã mở và meaningful.
- [ ] Có định nghĩa rõ **weekly active** (distinct owners theo tuần).
- [ ] Có định nghĩa **cohort retention** với tập owner giao nhau.
- [ ] Funnel đếm cùng opportunity grain từ đầu tới cuối.
- [ ] Có phiên bản định nghĩa meaningful use, không chỉ click threshold.
- [ ] Tách outcome ledger khỏi instrumentation dashboard.
- [ ] Có policy cho pending/censored decisions và outcome maturity.
- [ ] Rubric chất lượng được định nghĩa trước, chấm độc lập và kiểm tra agreement.
- [ ] Outcome thời gian có deadline/clock start/stop rõ, không bị sửa sau khi thấy kết quả.

### Dữ liệu, sự kiện và privacy

- [ ] Event `event_id` ổn định qua ingestion retries, dedupe idempotent.
- [ ] Event timestamps có UTC/clock sync, event time vs ingestion time.
- [ ] Reference thật sự trước final decision, đúng owner/opportunity/snapshot/session.
- [ ] Kiểm tra event ingestion lag và coverage theo platform/role/week.
- [ ] Chống bot, reload loops, synthetic clicks và missing event streams.
- [ ] Có data as-of, event/metric/rubric versions và source lineage.
- [ ] Một sự kiện có join 1:n không được nhân số quyết định.
- [ ] Không chứa raw decision text/PII trong event payload không cần thiết.
- [ ] Áp dụng quyền truy cập, retention, privacy review và team aggregates thích hợp.
- [ ] Không biến metric theo người thành công cụ giám sát/kỷ luật không phù hợp.

### Đánh giá hiệu quả và suy luận

- [ ] Report n và numerator/denominator cho mọi rate.
- [ ] So reach, meaningful use, workflow outcome và guardrails trên **cùng scope hợp lệ**.
- [ ] Xem retention theo cohort, không chỉ so tổng active hai tuần.
- [ ] Tách descriptive association, pre–post, DiD và causal effect.
- [ ] Nếu intervention được gán theo team, inference phải xét team clusters.
- [ ] Nêu rõ rollout có ngẫu nhiên hay không, contamination/spillover.
- [ ] Có đủ pre periods, case-mix checks và concurrently launched initiatives.
- [ ] Không gán p-value/CI quá chính xác khi số clusters rất nhỏ.
- [ ] Prespecify primary outcome, guardrails và method trước khi xem test.
- [ ] Với experiment, báo ITT theo assigned arm, không chỉ active users.
- [ ] Kiểm tra implementation quality, segment heterogeneity và null/negative outcomes.
- [ ] Dùng human feedback/usability test để giải thích low adoption.

### Tác động kinh doanh và hành động

- [ ] Tách decision clock time khỏi actual labor time và rework.
- [ ] Giả định shadow value hoặc cost savings có nguồn và sensitivity.
- [ ] Không coi illustrative value scenario là realized cash ROI.
- [ ] Có setup cost, maintenance, training, compute và opportunity cost.
- [ ] Có safety/quality/privacy/alert-fatigue guardrails, không chỉ engagement.
- [ ] Dashboard scorecard tự có data freshness và metric owner.
- [ ] Có trigger điều tra khi open tăng mà meaningful/decision outcome không tăng.
- [ ] Có owner cho từng finding, hành động và ngày đánh giá lại.
- [ ] Có kế hoạch thử nghiệm lớn hơn trước kết luận rollout rộng.

## 18. Ghi nhớ

- **Dashboard được mở nhiều không có nghĩa giúp ra quyết định tốt hơn.** Phải tách **eligible → reach → meaningful use → decision outcome → business impact**.
- Dữ liệu học tập có **12 owners, 6 teams, 4 tuần, 48 eligible decision opportunities**; guided briefing triển khai **không ngẫu nhiên** ở 3 teams từ 19/10/2026.
- Raw event log có **99 rows**, canonical **97 events** sau dedupe retry, bao gồm **43 opens, 27 context checks và 27 reference attachments**.
- **48 eligible→34 opened opportunities→27 meaningful opportunities**; open-event count 43 **không phải** opened-opportunity count34.
- Hai tuần post có **12/12 owners** mở dashboard nhưng **11/12 owners** đạt meaningful use, trong khi chỉ **18/24 owner-weeks** có meaningful linkage.
- W3 và W4 đều có 9 meaningful owners, nhưng chỉ **7/9≈77,78%** của W3 quay lại ở W4 — không gọi là retention100%.
- Guided mean decision cycle **12,4167→7,9167h**, comparison **12,5→11,0h**; descriptive DiD **−3,0h/decision**.
- On-time DiD **+33,33 pp**, meaningful DiD **+25 pp**, rubric DiD **+41,67 pp**, đều là **mô tả của số liệu dựng** chứ không phải causal estimates.
- Chỉ **ba teams/arm** với hai tuần pre, không thể khẳng định parallel trends hoặc báo CI/p-value từ 48 rows IID.
- **Decision cycle giảm ≠ giờ lao động giảm.** Value hypothetical 36h×0,25m = **9 triệu**, chi phí pilot **14 triệu**, hypothetical net **−5 triệu**, không phải ROI thật.
- Hệ thống phải kiểm tra **event order, idempotency, source/version, opportunity linkage, review maturity**, tránh metrics thay đổi do tracking.
- Tác động thật cần **randomized/robust quasi-experimental design**, outcome độc lập, chất lượng/chi phí/guardrails, qualitative review và ownership rõ ràng.
- Đừng tối ưu click count đến mức người dùng click cho đủ điểm; khi metric trở thành mục tiêu thưởng/phạt, **metric có thể mất ý nghĩa**.

Tư duy **“xác định quyết định và người đủ điều kiện → định nghĩa event/identity/cohort → đo reach khác meaningful workflow adoption → liên kết trước quyết định và đo outcome độc lập → kiểm tra dữ liệu, team rollout, case mix và bias → đánh giá thay đổi bằng thiết kế phù hợp, không suy causal từ tương quan → kiểm chứng giá trị kinh tế và guardrails → thiết kế bước thử nghiệm/triển khai có owner”** giúp người làm DATA_ANALYTICS đo mức độ sử dụng và hiệu quả hỗ trợ quyết định của dashboard một cách minh bạch, có thể kiểm toán và hữu ích cho cải tiến sản phẩm.

