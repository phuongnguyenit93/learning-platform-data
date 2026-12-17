# Ghi lại quyết định và bài học để cải thiện các phân tích tiếp theo

> **Chương:** Khuyến nghị có căn cứ  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Tại sao cần ghi lại quyết định sau khi báo cáo đã kết thúc?

Một nhóm phân tích có thể làm rất tốt một báo cáo, trình bày các biểu đồ rõ ràng và đưa ra khuyến nghị hợp lý. Nhưng sau vài tuần, những câu hỏi quan trọng thường không còn câu trả lời:

- Ai đã quyết định triển khai hay hoãn?
- Quyết định dựa trên dữ liệu nào, phiên bản nào và những giả định gì?
- Nhóm đã dự đoán điều gì sẽ xảy ra, với mức bất định bao nhiêu?
- Điều kiện nào khiến quyết định phải thay đổi?
- Kết quả sau triển khai có giống dự đoán không?
- Nếu làm lại, nhóm sẽ thay đổi cách đo, phân tích hoặc phối hợp ở điểm nào?

Nếu không lưu lại, tổ chức thường chỉ nhớ **kết quả cuối cùng**. Người mới có thể lặp lại một phân tích đã thất bại, một giả định sai có thể tiếp tục được dùng, và nhóm không thể phân biệt quyết định tốt gặp vận rủi với quyết định yếu tình cờ gặp may.

**Decision log** là hồ sơ có cấu trúc ghi lại câu hỏi, lựa chọn, bằng chứng, giả định, quyết định, người chịu trách nhiệm và kết quả theo thời gian. **Learning review** là hoạt động quay lại hồ sơ đó để so sánh dự đoán với kết quả, giải thích sai lệch và chuyển bài học thành thay đổi cụ thể cho những phân tích sau.

\[
\boxed{
\text{Ghi trước}
\rightarrow \text{Quyết định}
\rightarrow \text{Thực hiện}
\rightarrow \text{Đo kết quả}
\rightarrow \text{Giải thích sai lệch}
\rightarrow \text{Cập nhật cách làm}.
}
\]

Một hồ sơ tốt không nhằm chứng minh người ra quyết định đã đúng. Nó giúp tổ chức **học được điều gì, từ bằng chứng nào và trong điều kiện nào**.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt decision log, experiment log, project status, analysis report và postmortem.
2. Ghi lại câu hỏi quyết định, phương án thay thế, lựa chọn “không làm” và thời hạn.
3. Đóng băng metric contract, dữ liệu, giả định, dự báo và tiêu chí thành công **trước khi biết kết quả**.
4. Tách fact, estimate, assumption, hypothesis, forecast, causal estimate và decision.
5. Ghi confidence/probability theo đúng nghĩa, không trộn với chất lượng bằng chứng.
6. Lưu owner, người phê duyệt, nguồn lực, hard gates, stop rules và rollback.
7. Theo dõi quyết định theo trạng thái, phiên bản, thay đổi phạm vi và lý do.
8. Đối chiếu outcome thực tế với prediction, counterfactual và khoảng bất định.
9. Phân biệt **decision quality** với **outcome quality**, tránh hindsight bias.
10. Dùng Brier score và calibration review để đánh giá dự báo xác suất qua nhiều quyết định.
11. Phân tích sai lệch giữa dự báo và kết quả bằng cách tách volume, rate, mix, cost và thời gian.
12. Phân biệt kết quả trước–sau với tác động nhân quả.
13. Chuyển một bài học thành thay đổi quy trình, metric, data QA, experiment hoặc approval.
14. Quản lý lịch sử và lineage để không ghi đè dấu vết quyết định.
15. Dùng Python/pandas, base R và PostgreSQL để tổng hợp decision log và review.
16. Viết bản review ngắn, có bằng chứng, hành động và người chịu trách nhiệm.
17. Tự kiểm bằng bài tập, đáp án và checklist.

## 3. Decision log khác gì các loại hồ sơ khác?

| Hồ sơ | Câu hỏi chính | Nội dung cốt lõi |
| --- | --- | --- |
| **Analysis report** | Dữ liệu cho thấy điều gì? | Phương pháp, metric, kết quả, giới hạn |
| **Experiment log** | Thử nghiệm được thiết kế và vận hành thế nào? | Hypothesis, assignment, exposure, sample, protocol, deviations |
| **Project tracker** | Công việc đang ở trạng thái nào? | Task, owner, deadline, blocker, delivery |
| **Decision log** | Ai quyết định điều gì, dựa trên căn cứ nào? | Options, evidence, assumptions, trade-offs, decision, conditions |
| **Incident/postmortem** | Sự cố đã xảy ra thế nào và hệ thống cần đổi gì? | Timeline, impact, contributing factors, remediation |
| **Learning review** | Dự đoán và cách làm đã học được gì từ outcome? | Prediction vs actual, uncertainty, attribution, lessons, next changes |

Các hồ sơ có thể liên kết bằng ID, nhưng không nên nhập thành một tài liệu khổng lồ. Ví dụ decision log có thể trỏ tới report version `AN-042-v3`, experiment `EXP-017`, incident `INC-008` và project `PRJ-091`.

**Decision log không thay thế phân tích.** Nó lưu lý do và bối cảnh của quyết định để người khác có thể hiểu, kiểm tra và học lại sau này.

## 4. Ca thực hành: thử nghiệm nhắc đối tác phản hồi yêu cầu thuê

Một nền tảng cho thuê tài sản cân nhắc gửi lời nhắc cho đối tác khi có yêu cầu đặt thuê đang chờ phản hồi. Nhóm muốn tăng tỷ lệ hoàn tất mà không làm tăng khiếu nại hoặc tạo áp lực không phù hợp cho đối tác.

**Đây là dữ liệu giả định dùng cho học tập**, không phải số liệu thực tế của Rental App.

Thử nghiệm được thiết kế trong tháng 01/2027:

- **Đơn vị randomization:** đối tác đủ điều kiện; mỗi đối tác chỉ có một yêu cầu đủ điều kiện trong cửa sổ thử nghiệm để tránh nhận cả treatment và control.
- **Phân nhóm:** 2.000 đối tác/request units vào control và 2.000 vào treatment, phân bổ ngẫu nhiên 1:1.
- **Treatment:** gửi một reminder theo chính sách đã duyệt.
- **Control:** quy trình phản hồi thông thường.
- **Outcome chính:** yêu cầu có trạng thái hoàn tất trong vòng **7 ngày** từ thời điểm đủ điều kiện, tính theo ITT trên toàn bộ đơn vị được phân nhóm.
- **Guardrail:** tỷ lệ khiếu nại về nhắc nhở trên số đơn vị đủ điều kiện; không có sự cố nghiêm trọng về quyền riêng tư hoặc quấy rầy.
- **Data as of:** 15/02/2027, sau khi cửa sổ 7 ngày của tất cả đơn vị trong cohort đã kết thúc.

| Kết quả | Control | Treatment |
| --- | ---: | ---: |
| Đơn vị đủ điều kiện được phân nhóm | **2.000** | **2.000** |
| Yêu cầu hoàn tất trong 7 ngày | **1.100** | **1.180** |
| Tỷ lệ hoàn tất | **55,0%** | **59,0%** |
| Khiếu nại liên quan reminder | **10** | **14** |
| Tỷ lệ khiếu nại | **0,50%** | **0,70%** |

Các giả định kinh tế bổ sung:

- Contribution tăng thêm ròng trên một lượt thuê hoàn tất: **150.000 VND**.
- Chi phí gửi reminder và vận hành treatment trong pilot: **4.000.000 VND**.
- Trước khi thử nghiệm, nhóm đặt guardrail: điểm ước lượng tỷ lệ khiếu nại không tăng quá **0,30 điểm phần trăm**; mọi sự cố nghiêm trọng về quyền riêng tư phải dừng ngay.
- Ngưỡng lợi ích tối thiểu để hòa vốn trong pilot được tính từ chi phí và contribution/booking; không chọn sau khi đã thấy kết quả.

Đây là một ví dụ đủ để thực hành cách **ghi quyết định trước, đo sau, review và cập nhật cách làm**.

## 5. Hợp đồng đo lường của thử nghiệm

| Trường | Quy định |
| --- | --- |
| Decision ID | `D-017` |
| Experiment ID | `EXP-017` |
| Population | Đối tác đủ điều kiện có một yêu cầu thuê đủ điều kiện trong kỳ |
| Randomization unit | Partner ID; mỗi đối tác chỉ đóng góp một đơn vị |
| Analysis unit | Partner/request unit được phân nhóm ban đầu |
| Treatment | Một reminder theo template, channel và time window được phê duyệt |
| Control | Quy trình thông thường, không có reminder thử nghiệm |
| Primary outcome | Hoàn tất trong 7 ngày / tất cả đơn vị được phân nhóm |
| Estimand | ITT risk difference: \(p_T-p_C\) |
| Guardrail | Complaint rate / all assigned eligible units; privacy incident |
| Economic value | Incremental completed × contribution/booking − incremental pilot cost |
| Outcome maturity | D0–D7; mọi đơn vị đã có đủ 7 ngày theo dõi |
| Data as of | 15/02/2027 |
| Exclusions | Chỉ loại test records đã định nghĩa trước randomization; không loại đơn vị không mở reminder |
| Reporting | Chênh điểm phần trăm, CI, sample size, missingness, cost và guardrails |

**Vì sao dùng ITT?** Mẫu số bao gồm tất cả đơn vị được phân nhóm, kể cả đối tác không mở reminder. Nếu chỉ tính người mở hoặc người đã trả lời, ta đang điều kiện hóa trên hành vi sau treatment và có thể tạo selection bias.

**Một điểm cần kiểm:** dữ liệu giả định coi các đơn vị partner-level độc lập nhờ mỗi đối tác chỉ có một đơn vị. Nếu một đối tác có nhiều yêu cầu hoặc nhiều đối tác thuộc cùng một cụm vận hành, variance và thiết kế phân tích phải xét clustering/interference.

## 6. Kết quả quan sát: điều gì đã xảy ra trong ca giả định?

Tỷ lệ hoàn tất:

\[
\hat p_C=\frac{1.100}{2.000}=\boxed{55,0\%},
\qquad
\hat p_T=\frac{1.180}{2.000}=\boxed{59,0\%}.
\]

Chênh lệch tuyệt đối:

\[
\widehat\Delta=\hat p_T-\hat p_C
=0,59-0,55=\boxed{+4,00\text{ điểm phần trăm}}.
\]

Lift tương đối so với control:

\[
\frac{0,59-0,55}{0,55}
=\boxed{+7,27\%}.
\]

Trong 2.000 đơn vị treatment, nếu tỷ lệ hoàn tất bằng control 55%, số hoàn tất counterfactual theo point estimate là:

\[
2.000(0,55)=1.100.
\]

Số hoàn tất tăng thêm ước lượng:

\[
1.180-1.100=\boxed{80\text{ lượt}}.
\]

**80 lượt là point estimate từ thử nghiệm**, không phải 80 đơn hàng đã được quan sát ở một cột “incremental” riêng. Counterfactual là ước lượng dựa trên control group.

## 7. Khoảng bất định và ý nghĩa kinh doanh

Nếu minh họa bằng xấp xỉ hai tỷ lệ độc lập, standard error của chênh lệch là:

\[
SE(\widehat\Delta)=
\sqrt{\frac{\hat p_C(1-\hat p_C)}{n_C}
+\frac{\hat p_T(1-\hat p_T)}{n_T}}.
\]

Thay số:

\[
SE\approx
\sqrt{\frac{0,55(0,45)}{2.000}
+\frac{0,59(0,41)}{2.000}}
\approx0,01564.
\]

Khoảng Wald 95% minh họa:

\[
0,04\pm1,96(0,01564)
\approx[0,00934;\,0,07066].
\]

Tức khoảng **+0,93pp đến +7,07pp**. Khi phân tích thực, cần chọn phương pháp CI phù hợp với thiết kế, số cụm, phân tầng, missing outcomes và metric; Wald ở đây chỉ minh họa.

Ngưỡng hòa vốn theo số lượt hoàn tất tăng thêm:

\[
\text{Bookings}_{BE}
=\frac{4.000.000}{150.000}
\approx\boxed{26,67\text{ lượt}}.
\]

Trên 2.000 đơn vị treatment, lift hòa vốn:

\[
\Delta_{BE}=\frac{26,67}{2.000}
\approx\boxed{1,33pp}.
\]

Point estimate +4pp vượt ngưỡng +1,33pp. Nhưng **cận dưới CI +0,93pp thấp hơn +1,33pp**. Do đó chưa thể nói khoảng 95% của incremental contribution sau chi phí chắc chắn dương.

### Cầu nối kinh tế có điều kiện

\[
80(150.000)=12.000.000\ \mathrm{VND}
\]

\[
\text{Modeled net pilot contribution}
=12m-4m=\boxed{+8m\ \mathrm{VND}}.
\]

Nếu chuyển hai đầu CI thành giá trị tiền, giữ nguyên margin và chi phí giả định:

- Cận dưới: \(0,00934(2.000)(150.000)-4m\approx\boxed{-1,20m}\).
- Cận trên: \(0,07066(2.000)(150.000)-4m\approx\boxed{+17,20m}\).

Đây chỉ là **khoảng lợi ích có điều kiện trên margin/cost cố định**, không bao gồm bất định của contribution/booking, chi phí scale, hiệu ứng dài hạn hay sai số đo. Kết quả gợi ý **tiếp tục học có kiểm soát**, chưa đủ để cam kết rollout rộng nếu tiêu chí yêu cầu cận dưới của lợi ích ròng phải dương.

## 8. Guardrail: điểm ước lượng đạt chưa có nghĩa rủi ro đã được loại trừ

Complaint rate:

\[
r_C=\frac{10}{2.000}=0,50\%,
\qquad
r_T=\frac{14}{2.000}=0,70\%.
\]

Chênh lệch điểm ước lượng là **+0,20pp**, nhỏ hơn ngưỡng +0,30pp đã đặt trước. Tuy nhiên mẫu nhỏ và số khiếu nại ít; uncertainty quanh chênh lệch vẫn đáng kể. Không thể từ điểm ước lượng đơn thuần kết luận reminder chắc chắn không làm tăng khiếu nại.

Quy tắc:

- **Không có sự cố nghiêm trọng** về quyền riêng tư/quấy rầy: tiếp tục review theo quy trình.
- Điểm ước lượng complaint increase **+0,20pp**: chưa vượt ngưỡng vận hành đã đặt.
- Nhưng nếu upper confidence bound vượt mức harm tolerance, hoặc có pattern khiếu nại nghiêm trọng theo nhóm đối tác, cần mở rộng sample/điều tra trước khi scale.
- Bất kỳ sự cố nghiêm trọng nào thuộc stop rule đều có thể **pause ngay**, không chờ đủ sample.

Guardrail là giới hạn bảo vệ khách/đối tác; nó không phải một KPI có thể đánh đổi bằng thêm contribution.

## 9. Decision record tối thiểu: ghi gì trước khi bấm nút?

Một bản ghi quyết định có thể dùng schema sau:

| Nhóm trường | Nội dung phải ghi |
| --- | --- |
| **Identity** | Decision ID, title, created_at, version, status |
| **Decision owner** | Người có quyền chốt, approver, contributor, người được thông báo |
| **Question** | Câu hỏi kinh doanh, phạm vi, deadline và lý do cần quyết định |
| **Options** | Các lựa chọn khả thi, gồm **không làm/giữ hiện trạng** |
| **Objective** | Primary outcome, secondary metrics, guardrails, đơn vị đo |
| **Population/time** | Đối tượng, thời gian, timezone, outcome maturity |
| **Evidence** | Report/experiment IDs, source versions, as-of, methods, limitations |
| **Assumptions** | Giá trị chưa xác minh, owner, nguồn, khoảng hợp lý, cách nhạy cảm |
| **Prediction** | Outcome dự kiến, xác suất, khoảng dự báo, deadline kiểm tra |
| **Economics** | Expected benefit, incremental costs, capacity, opportunity cost |
| **Constraints** | Safety, privacy, SLA, legal, cash, staff, dependencies |
| **Decision** | Chọn option nào, lý do, lựa chọn bị loại và lý do |
| **Conditions** | Điều kiện triển khai, stop rules, rollback, trigger xem lại |
| **Execution** | Owner, deliverable, milestones, spend/effort cap |
| **Review** | Review date, actual outcome, deviations, causal status |
| **Learning** | Prediction error, bài học, thay đổi cho lần sau |

Không phải mọi quyết định đều cần một tài liệu dài. Với quyết định rủi ro thấp, có thể dùng biểu mẫu ngắn. Nhưng **identity, options, evidence, assumptions, decision, owner, review trigger và outcome** phải truy xuất được.

## 10. Ghi cả lựa chọn không được chọn

Nếu log chỉ lưu “đã chọn reminder”, người đọc sau này không biết nhóm đã cân nhắc những phương án nào. Một decision record cần lưu:

- **Làm pilot reminder**.
- **Mở rộng ngay**.
- **Thay đổi quy trình phản hồi mà không gửi reminder**.
- **Không làm gì trong kỳ**.
- **Thu thập thêm dữ liệu trước khi chọn**.

Lựa chọn **không làm** rất quan trọng: nó là baseline của giá trị tăng thêm. Nếu không ghi, nhóm có thể đánh giá thành công bằng cách so với trạng thái tệ nhất thay vì phương án thật sự có thể chọn.

Một option bị loại cần có lý do cụ thể: chi phí vượt hạn mức, thiếu evidence, không qua privacy gate, capacity không đủ, lợi ích biên thấp hơn lựa chọn khác, hoặc không phù hợp mục tiêu. Tránh ghi “không ưu tiên” mà không giải thích điều kiện có thể khiến option được xét lại.

## 11. Định nghĩa trước tiêu chí thành công và điều kiện thay đổi quyết định

Trong ca D-017, decision owner ghi trước:

| Tiêu chí | Ngưỡng/điều kiện | Vai trò |
| --- | --- | --- |
| Primary outcome | ITT completion lift trong 7 ngày | Đo hiệu quả chính |
| Economic break-even | Lift ít nhất **+1,33pp** nếu cost=4m và contribution=150k/booking | Ngưỡng hòa vốn point estimate |
| Conservative rollout gate | Cận dưới CI của net benefit phải dương, nếu đây là policy đã duyệt | Kiểm rủi ro downside |
| Complaint guardrail | Point estimate tăng không quá **+0,30pp**, tiếp tục kiểm uncertainty | Bảo vệ đối tác |
| Severe privacy incident | **Không chấp nhận** | Hard stop |
| Outcome maturity | Đủ D0–D7 cho tất cả units | Tránh so sánh non-mature |
| Review date | Sau khi đóng cửa sổ outcome và đối soát cost | Không review quá sớm |

Các ngưỡng phải được **chốt trước khi đọc kết quả**. Nếu thay đổi sau khi thấy kết quả, cần tạo version mới, ghi người duyệt và giải thích tại sao; không sửa âm thầm để thử nghiệm “đạt”.

**Break-even +1,33pp không tự là rollout gate.** Đây là điểm mà point estimate của contribution vừa đủ bù chi phí trong mô hình. Một tổ chức có thể yêu cầu lower bound dương, ROI tối thiểu, guardrails chặt hơn hoặc pilot thêm tùy mức rủi ro.

## 12. Phân biệt fact, assumption, hypothesis, forecast và decision

| Loại | Ví dụ trong D-017 | Cách ghi |
| --- | --- | --- |
| **Fact/observed** | 1.180/2.000 treatment units hoàn tất trong 7 ngày | Đã quan sát, có source và as-of |
| **Estimate** | ITT risk difference +4pp | Ước lượng, kèm SE/CI/method |
| **Assumption** | Contribution/booking 150.000 VND | Chưa xác minh hoặc được Finance duyệt theo phạm vi |
| **Hypothesis** | Reminder giúp đối tác nhớ phản hồi đúng lúc | Cơ chế cần kiểm chứng |
| **Forecast** | Xác suất đạt lift ít nhất 1,33pp trước khi pilot | Dự đoán lập trước, có xác suất và owner |
| **Causal claim** | Reminder làm tăng completion | Chỉ khi thiết kế nhận dạng và assumptions hỗ trợ |
| **Decision** | Tiếp tục pilot giới hạn, chưa rollout rộng | Lựa chọn có điều kiện do owner chốt |
| **Lesson** | Cần tính uncertainty của net benefit thay vì chỉ nhìn lift | Kết luận sau review, có bằng chứng |

Một câu trong báo cáo có thể đúng ở một tầng nhưng sai ở tầng khác. “Treatment có tỷ lệ cao hơn control” là fact mô tả; “reminder gây tăng 4pp” là causal interpretation từ randomized design; “scale sẽ đem lại 8m net” là extrapolation kinh tế có điều kiện. Đừng viết cả ba như thể chúng có cùng độ chắc chắn.

## 13. Evidence register phải nối mỗi kết luận với nguồn cụ thể

| Evidence ID | Nội dung | Source/version | As-of | Method | Limitation |
| --- | --- | --- | --- | --- | --- |
| EV-017-01 | Assignment và exposure | EXP-017/randomization-v1 | 15/02/2027 | Randomization audit | Cần kiểm allocation/contamination |
| EV-017-02 | Completed D0–D7 | analytics.completed_7d/v2 | 15/02/2027 | ITT aggregation | Event delay/missingness |
| EV-017-03 | Complaints | support.complaints/v1 | 15/02/2027 | Eligible denominator | Reporting lag, under-report |
| EV-017-04 | Contribution/booking | finance.unit_margin/v3 | 10/02/2027 | Net contribution estimate | Mix theo loại tài sản |
| EV-017-05 | Reminder cost | finance.campaign_cost/v1 | 15/02/2027 | Incremental cost ledger | Scale cost chưa biết |

Đây là **mã và tên nguồn giả định**, minh họa kiểu lineage cần có. Trong hệ thống thật, mỗi evidence record nên kèm query/run ID, owner, source snapshot, access policy, definition version và checksum hoặc snapshot reference phù hợp.

**Không nên chỉ ghi “theo dashboard”.** Dashboard có thể được cập nhật lại, metric logic có thể đổi và người xem có thể không tái lập được con số tại thời điểm quyết định.

## 14. Ghi dự báo trước outcome để sau này mới đánh giá được calibration

Trước pilot, team ghi các dự báo có thể kiểm tra:

| Prediction ID | Sự kiện dự báo | Xác suất giả định trước pilot | Khi nào chấm kết quả? |
| --- | --- | ---: | --- |
| P-017-01 | Treatment completion lift **dương** | **70%** | Khi D0–D7 mature |
| P-017-02 | Lift đạt **ít nhất +1,33pp** | **55%** | Khi primary analysis khóa |
| P-017-03 | Complaint increase **không quá +0,30pp** | **80%** | Khi complaint window mature |
| P-017-04 | Incremental net contribution **dương** | **60%** | Khi Finance xác minh cost/margin |

Các xác suất trên là **forecast chủ quan**, không phải p-value, confidence interval hoặc posterior đã tính từ dữ liệu. Chúng có ích chỉ khi:

- Định nghĩa sự kiện là rõ và có thể chấm 0/1 hoặc mức độ.
- Xác suất được ghi **trước** khi biết outcome.
- Có deadline và rule xử lý missing/ambiguous.
- Không thay xác suất sau đó mà không lưu version mới.
- Qua đủ nhiều dự báo tương tự mới đánh giá calibration.

Một dự báo “có thể thành công” không thể chấm được nếu không nói rõ **thành công là gì**.

## 15. Không chỉ lưu một điểm dự báo: lưu khoảng và điều kiện

Ví dụ trước pilot, thay vì ghi “expected lift = 4pp”, có thể ghi:

- Point estimate kỳ vọng: **+3pp**.
- Range planning: **+0,5pp đến +5pp**, dựa trên các pilot tham chiếu (nếu có).
- Probability đạt ít nhất break-even +1,33pp: **55%**.
- Giả định: cùng population, reminder không làm đổi supply, treatment được triển khai đúng, outcome mature đủ 7 ngày.
- Downside: cost phát sinh nhưng lift thấp hoặc complaints tăng.

Trong ca học, khoảng planning và probability là giả định để minh họa. **Khoảng planning không tự là CI hoặc prediction interval thống kê.** Nếu có CI từ dữ liệu, lưu phương pháp, level, sample, cluster structure và estimand riêng.

Nên lưu phân phối hoặc nhiều kịch bản khi:
- Outcome có heavy tail.
- Chi phí có thể vượt cap.
- Tác động thay đổi theo kênh/đối tác.
- Có nhiều outcome và trade-off.
- Thời gian tới lợi ích khác nhau.
- Rủi ro downside lớn hơn upside.

## 16. Lưu quyết định theo phiên bản, không chỉnh lại lịch sử

Một decision record có thể có trạng thái:

\[
\text{Draft}\rightarrow\text{Reviewed}\rightarrow\text{Approved}
\rightarrow\text{In progress}\rightarrow\text{Closed}
\rightarrow\text{Reviewed for learning}.
\]

Một decision không nhất thiết đi qua hết các trạng thái. Nó có thể bị **Cancelled**, **Superseded** hoặc **Reopened**.

Nguyên tắc:

1. Bản ghi đã được phê duyệt là **snapshot bất biến** về nội dung tại thời điểm chốt.
2. Khi thay đổi, tạo version mới và trỏ tới version trước.
3. Ghi changed_by, changed_at, reason và trường đã đổi.
4. Không sửa lại prediction ban đầu để khớp actual.
5. Không xóa một option bị loại khỏi history chỉ vì sau này nó trở nên hấp dẫn.
6. Khi sửa sai dữ liệu, lưu cả số đã báo, số sửa, lý do, phạm vi và quyết định nào bị ảnh hưởng.

Ví dụ:
- D-017-v1: phê duyệt pilot 2.000/2.000.
- D-017-v2: giảm scope do capacity, ghi lại lý do và reforecast.
- D-017-review-v1: kết quả pilot và bài học, liên kết với D-017-v1, không thay nội dung cũ.

**Version mới không có nghĩa quyết định cũ sai.** Nó cho thấy thông tin, điều kiện hoặc phạm vi đã thay đổi.

## 17. Tách prediction, decision, action và outcome

Một hệ thống tracking nên dùng các thực thể hoặc bảng riêng:

| Thực thể | Ví dụ ID | Ghi gì |
| --- | --- | --- |
| Decision | D-017 | Lựa chọn, owner, rationale, conditions |
| Prediction | P-017-02 | Event, probability, forecast date |
| Experiment | EXP-017 | Assignment, protocol, exposure, outcome |
| Action | ACT-017-01 | Reminder rollout, owner, start/end, scope |
| Metric snapshot | MET-017-20270215 | Frozen KPI, source version, as-of |
| Review | REV-017-01 | Actual, deviations, lessons, follow-up |
| Follow-up | FUP-017-02 | Process change, owner, due date |

Tách riêng giúp không nhầm:
- **Quyết định** có được duyệt hay không.
- **Hành động** có được thực hiện đúng phạm vi không.
- **Outcome** có xảy ra không.
- **Causal impact** có thể được nhận dạng không.
- **Learning** có được chuyển thành thay đổi thật không.

Một pilot không triển khai đúng treatment không nên bị chấm đơn giản là “hypothesis sai”. Đầu tiên phải review **implementation fidelity**.

## 18. Ai chịu trách nhiệm cho mỗi phần?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Decision owner** | Chọn phương án, chấp nhận trade-offs, ký điều kiện và review date |
| **Analytics owner** | Metric contract, phương pháp, uncertainty, evidence lineage, review |
| **Experiment owner** | Randomization, assignment, protocol, sample, deviations |
| **Data owner** | Event quality, access, data freshness, schema and retention |
| **Finance partner** | Contribution, cash cost, ledger, realized value |
| **Operations/Product owner** | Triển khai, customer/partner impact, workflow, rollback |
| **Trust/Legal/Security** | Hard gates liên quan privacy, consent, safety, policy |
| **Scribe/Log custodian** | Giữ schema, version, permissions, review completeness |

Một người có thể kiêm nhiều vai trong nhóm nhỏ, nhưng **decision owner không nên bị mờ**. Analytics có thể tư vấn phương pháp và evidence; người có thẩm quyền kinh doanh chịu trách nhiệm chọn trade-off.

## 19. Ghi rationale có cấu trúc thay vì chỉ viết “vì data tốt”

Một rationale có thể theo bốn phần:

1. **Evidence:** điều gì đã được quan sát/ước lượng và nguồn nào hỗ trợ?
2. **Trade-off:** lợi ích, chi phí, rủi ro, capacity và lựa chọn bị bỏ?
3. **Assumptions:** điều gì chưa biết có thể đảo quyết định?
4. **Conditions:** cần điều gì đúng để tiếp tục, dừng hoặc scale?

Ví dụ D-017:

> “Chọn tiếp tục pilot có giới hạn vì ITT completion lift là +4pp, cao hơn điểm hòa vốn +1,33pp và modeled net point estimate +8m. Tuy nhiên cận dưới CI của lift (+0,93pp) thấp hơn break-even; complaint rate tăng điểm ước lượng +0,20pp, trong khi uncertainty chưa loại trừ harm vượt ngưỡng. Chưa rollout rộng. Tiếp tục thu thập outcome mature, đối soát contribution/cost và complaints; dừng ngay nếu có privacy incident hoặc vi phạm guardrail nghiêm trọng.”

Rationale này cho biết **vì sao không scale ngay dù point estimate dương**. Nó cũng ghi điều kiện có thể làm thay đổi quyết định.

## 20. Quyết định phải có “what would change our mind?”

Một record tốt có thể hoàn thành câu:

> “Chúng ta sẽ đổi quyết định nếu ________ xảy ra, được đo bằng ________, do ________ chịu trách nhiệm, trước ________.”

Ví dụ:

- Nếu lower confidence bound của incremental net contribution vượt 0 và guardrails đạt, Product/Finance xem xét rollout rộng.
- Nếu complaint harm vượt stop rule hoặc có privacy incident, Trust/Operations pause ngay.
- Nếu cost thực tế vượt 4m pilot budget, Finance yêu cầu phê duyệt lại hoặc giảm scope.
- Nếu completion effect mất đi khi kiểm tra assignment/missingness, Analytics điều tra trước khi scale.
- Nếu kết quả theo nhóm đối tác rất khác nhau, mở review fairness/heterogeneity thay vì dùng average để triển khai cho tất cả.

**Điều kiện thay đổi quyết định phải đo được.** “Khi thấy ổn” không đủ rõ để review.

## 21. Ghi lại các thay đổi trong quá trình thực hiện

Trong lúc rollout, cần lưu:

- Ngày bắt đầu/kết thúc thật và phạm vi.
- Số đơn vị eligible, assigned, exposed, treated và missing.
- Treatment deviations, downtime, bugs, contamination.
- Spend thực tế và person-days đã dùng.
- Mọi sự cố, khiếu nại, opt-out, refund hoặc SLA impact.
- Thay đổi nội dung reminder, channel, timing hoặc target.
- Quyết định pause, resume, scale, reduce hay cancel và người phê duyệt.

Nếu treatment thay đổi giữa chừng, không nên gộp các giai đoạn mà không ghi rõ. Có thể cần phân tích theo **intention-to-treat ban đầu**, kèm implementation fidelity và phân tích phụ theo protocol. Không chuyển sang per-protocol chỉ vì kết quả đẹp hơn.

## 22. Chốt thời điểm review: không nhìn outcome trước khi đủ trưởng thành

Outcome trong D-017 cần **7 ngày** từ eligible request. Nếu một request được tạo vào 31/01, dữ liệu chưa thể xem là mature vào 01/02.

Một review plan nên lưu:

| Mốc | Thời điểm giả định | Điều kiện |
| --- | --- | --- |
| Pilot start | 01/01/2027 | Assignment và event QA PASS |
| Pilot enrollment end | 31/01/2027 | Không thêm unit mới sau cutoff |
| Outcome maturity | 07/02/2027 | Đủ D0–D7 cho unit cuối cùng |
| Data reconciliation | 15/02/2027 | Event, complaints, cost ledger được đối soát |
| Review meeting | 20/02/2027 | Frozen snapshot, analysis version, owners có mặt |
| Follow-up review | 20/03/2027 | Kiểm scale effect, drift, complaints và actual costs |

Đây là timeline hư cấu. Thực tế cần tính cả timezone, event lateness, refunds/cancellations có độ trễ dài hơn và lịch Finance chốt sổ.

**Không kết luận “không có khiếu nại” khi cửa sổ báo cáo chưa đóng.** Một metric chưa mature phải được đánh dấu provisional và không được coi là 0.
## 23. Post-decision review: so sánh prediction với outcome theo cùng định nghĩa

Một review hữu ích không chỉ mở dashboard hiện tại và hỏi “KPI tốt hơn chưa?”. Nó cần đối chiếu **đúng thứ đã dự báo** với **đúng thứ đã đo**.

| Nội dung | Trước pilot | Sau pilot |
| --- | --- | --- |
| Primary metric | ITT completion trong D0–D7 | ITT completion trong D0–D7 |
| Forecast point | Lift **+3pp** | Estimate **+4pp** |
| Forecast event | Xác suất lift ≥ +1,33pp là **55%** | Event đạt: **Có** |
| Expected incremental completions | \(2.000(0,03)=60\) | \(2.000(0,04)=80\) point estimate |
| Unit contribution | **150.000 VND** giả định | Finance cần xác minh thực tế |
| Pilot cost | **4m VND** dự toán | **4m VND** theo giả định của ca; khi review thật phải đối soát invoice/ledger |
| Net point estimate | \(60(150k)-4m=\boxed{+5m}\) | \(80(150k)-4m=\boxed{+8m}\) |
| Uncertainty | Planning range trước test | CI lift **+0,93pp đến +7,07pp** |

Forecast lift +3pp thấp hơn estimate +4pp **1pp**. Nhưng không được kết luận dự báo “sai” chỉ vì point estimate khác. Estimate +4pp cũng có uncertainty; +3pp nằm trong khoảng CI minh họa.

**Không so hai metric gần giống tên nhưng khác mẫu số**: ví dụ forecast completed/request với actual completed/eligible sessions. Khi định nghĩa đổi, ghi metric bridge hoặc đánh dấu forecast không còn so sánh trực tiếp được.

## 24. Tách sai lệch dự báo thành các nguyên nhân có thể hành động

Khi prediction và outcome khác nhau, phân rã:

1. **Population/volume:** số eligible units khác forecast?
2. **Rate:** conversion/completion rate khác?
3. **Mix:** tỷ trọng nhóm đối tác/kênh/tài sản thay đổi?
4. **Implementation:** treatment được gửi đúng thời gian, đúng nhóm, đủ coverage?
5. **Economics:** contribution/unit, refund, incentive, variable cost khác?
6. **Timing:** outcome hoặc chi phí rơi sang kỳ khác?
7. **Data:** event late, missing, dedup hoặc attribution thay đổi?
8. **External factors:** mùa vụ, chính sách, thời tiết, nguồn cung hoặc sự cố?

Một bảng variance bridge:

| Thành phần | Forecast | Outcome estimate | Sai lệch | Cách kiểm |
| --- | ---: | ---: | ---: | --- |
| Eligible units | 2.000 | 2.000 | 0 | Assignment snapshot |
| Completion lift | +3pp | +4pp | **+1pp** | ITT query/version |
| Incremental completions | 60 | 80 | **+20** | Rate × eligible volume |
| Contribution/unit | 150k | 150k giả định | 0 | Finance ledger |
| Pilot cash cost | 4m | 4m giả định | 0 | Invoice/cost ledger |
| Modeled net | +5m | +8m | **+3m** | Recompute |

Không được tự gán toàn bộ +3m sai lệch cho reminder nếu volume, mix, margin hoặc cost cũng thay đổi. **Variance bridge là mô tả sai lệch; causal attribution cần thiết kế phù hợp.**

## 25. Decision quality khác outcome quality

Hai trục phải được review riêng:

| | **Outcome tốt** | **Outcome xấu** |
| --- | --- | --- |
| **Decision process tốt** | Lựa chọn dựa trên evidence phù hợp, dự báo hợp lý, guardrails rõ; kết quả tốt | Quyết định hợp lý tại thời điểm đó nhưng biến cố/ngẫu nhiên làm kết quả xấu; học từ sai lệch |
| **Decision process yếu** | Kết quả tốt do may mắn hoặc yếu tố ngoài dự đoán; không chứng minh quy trình tốt | Thiếu evidence, bỏ qua rủi ro và kết quả xấu; cần sửa quy trình |

Ví dụ:
- Nếu pilot có thiết kế tốt, sample đủ, metric chốt trước và quyết định tiếp tục có điều kiện, nhưng một sự cố supply ngoài dự báo làm completions giảm, **outcome xấu không tự biến quyết định ban đầu thành quyết định tệ**.
- Nếu nhóm bỏ qua privacy gate nhưng reminder tình cờ làm conversion tăng, **outcome tốt không hợp thức hóa quyết định yếu**.

Review cần hỏi: **“Với thông tin có sẵn tại thời điểm quyết định, quy trình và lựa chọn có hợp lý không?”** rồi mới hỏi “kết quả ra sao?”. Không dùng outcome để viết lại lịch sử của evidence.

## 26. Tránh hindsight bias và outcome bias

Các câu sau là dấu hiệu hindsight bias:

- “Rõ ràng reminder sẽ làm đối tác khó chịu.”
- “Ai cũng biết completion sẽ tăng 4pp.”
- “Đã thấy complaints tăng thì đáng ra phải dừng ngay.”
- “Kết quả tốt chứng minh chúng ta đã chọn đúng.”

Cách kiểm:

1. Đọc lại **decision snapshot trước outcome**, không sửa forecast.
2. Liệt kê những thông tin thực sự có tại thời điểm đó.
3. Xem các alternative có hợp lý với thông tin khi ấy không.
4. Tách biến cố không thể dự báo hợp lý khỏi rủi ro đã biết nhưng bị bỏ qua.
5. Đánh giá chất lượng guardrail, owner, monitoring và khả năng rollback.
6. Ghi lại phần nào là **bài học mới sau sự kiện**, không giả vờ rằng trước đó ai cũng biết.

Learning review nên tập trung vào hệ thống và bằng chứng, không dùng để tìm một cá nhân để đổ lỗi.

## 27. Calibration: dự báo 70% có nghĩa gì qua nhiều quyết định?

Một dự báo xác suất 70% **không có nghĩa** một quyết định cụ thể phải thành công 70% của một lần. Calibration là thuộc tính của **tập dự báo qua thời gian**:

> Trong số nhiều sự kiện được dự báo gần 70%, khoảng 70% nên xảy ra, nếu dự báo được hiệu chỉnh tốt và các sự kiện đủ tương đồng.

Ví dụ một nhóm có 100 forecast sự kiện “completion lift vượt ngưỡng” với probability từ 65% đến 75%. Nếu chỉ 42 sự kiện xảy ra, nhóm có thể đang **overconfident** ở dải này. Nhưng cần đủ số forecast, kiểm cùng loại event, horizon, population và quy trình chấm kết quả.

Không nên đánh giá calibration bằng 4 forecast của một pilot; số lượng quá ít. D-017 là một record để **bắt đầu tích lũy**, không phải bằng chứng q=55% được calibrate.

## 28. Brier score: đánh giá dự báo nhị phân qua nhiều quyết định

Với forecast probability \(p_i\) và outcome \(y_i\in\{0,1\}\):

\[
\boxed{
BS=\frac{1}{N}\sum_{i=1}^{N}(p_i-y_i)^2.
}
\]

- \(BS=0\): dự báo hoàn hảo trong tập đã chấm.
- Càng thấp càng tốt.
- Không có một “điểm đạt” phổ quát; phải so với baseline hợp lý trên cùng loại event/horizon.

Ví dụ **năm dự báo giả định**:

| Forecast | Probability \(p\) | Outcome \(y\) | Squared error |
| --- | ---: | ---: | ---: |
| P1 | 0,80 | 1 | 0,04 |
| P2 | 0,60 | 0 | 0,36 |
| P3 | 0,70 | 1 | 0,09 |
| P4 | 0,40 | 1 | 0,36 |
| P5 | 0,90 | 1 | 0,01 |
| **Tổng** | | | **0,86** |

\[
BS=\frac{0,86}{5}=\boxed{0,172}.
\]

Mẫu chỉ có năm event nên không kết luận mô hình forecast kém hay tốt. Brier score kết hợp **calibration và resolution**; một score không nói riêng được nhóm xác suất nào đang overconfident. Nên thêm reliability diagram/bin counts, baseline và phân tích theo loại quyết định.

## 29. Calibration table: nhìn tỷ lệ dự báo theo từng dải

| Dải probability | Số forecast | Mean forecast probability | Tỷ lệ outcome xảy ra | Diễn giải |
| --- | ---: | ---: | --- |
| 0–20% | 40 | 10,0% | 12,5% | Gần dải dự báo |
| 20–40% | 55 | 30,0% | 30,9% | Gần dải dự báo |
| 40–60% | 80 | 50,0% | 52,5% | Gần dải dự báo |
| 60–80% | 70 | 70,0% | 68,6% | Gần dải dự báo |
| 80–100% | 35 | 90,0% | 91,4% | Gần dải dự báo |

Bảng này là **ví dụ minh họa**. Không nên đọc 12,5% ở nhóm 0–20% là bằng chứng calibration chính xác nếu chỉ có 40 forecast và event khác nhau về độ khó.

Quy tắc thực hành:

- Chọn bin và loại event **trước** khi review nếu có thể.
- Báo cả số forecast và số outcome.
- So calibration theo horizon và loại quyết định.
- Dùng proper scoring rules như Brier hoặc log loss.
- Kiểm tra drift: sau khi sản phẩm, population hoặc môi trường đổi, calibration cũ có thể không còn đúng.
- Không hiệu chỉnh probability để đạt score đẹp mà không lưu model/version.

## 30. Đừng dùng Brier score để thay đánh giá chất lượng phân tích

Brier score đánh giá **forecast xác suất**, không đánh giá toàn bộ decision log.

Một nhóm có thể dự báo xác suất tốt nhưng:
- Chọn metric sai với mục tiêu.
- Bỏ sót hard gate.
- Ghi thiếu cost.
- Chọn một action không khả thi.
- Đưa ra khuyến nghị không có owner.
- Không triển khai đúng treatment.

Ngược lại, nhóm có forecast chưa calibrate tốt vẫn có thể đưa ra quyết định an toàn nếu chọn pilot nhỏ, giữ option value và đặt stop rule hợp lý.

Review nên có **scorecard nhiều chiều**: forecast accuracy, evidence quality, metric correctness, implementation fidelity, economics, guardrails, decision rationale và follow-through.

## 31. Khi nào có thể nói kết quả là tác động của quyết định?

Một quyết định được ghi trước và outcome xảy ra sau đó **không tự chứng minh** quyết định gây ra outcome.

Để quy tác động:
- Xác định treatment/exposure và estimand.
- Có control/counterfactual đáng tin.
- Kiểm randomization, sample ratio mismatch, contamination, missingness và interference.
- Dùng ITT cho phân tích chính nếu assignment là ngẫu nhiên.
- Tính uncertainty đúng đơn vị randomization/cluster.
- Kiểm outcome maturity và pre-specified primary metric.
- Xem xét spillover, concurrent changes, seasonality và selection.
- Nêu assumptions/limitations khi dùng observational methods.

Nếu chỉ có before–after, nên viết **“sau khi triển khai, KPI thay đổi…”**, không viết **“triển khai làm KPI thay đổi…”** nếu chưa có thiết kế nhận dạng.

Trong D-017, randomized partner-level assignment hỗ trợ diễn giải ITT causal trong phạm vi pilot **nếu protocol, assignment và independence assumptions giữ đúng**. Nó không bảo đảm hiệu quả giống hệt khi rollout toàn bộ đối tác.

## 32. Kiểm implementation fidelity trước khi phán xét giả thuyết

Trước khi kết luận “reminder không hiệu quả”, cần biết:
- Reminder có được gửi đúng thời gian và đúng nội dung không?
- Bao nhiêu partner được assigned, bao nhiêu exposed?
- Có lỗi gửi, duplicate, outage hoặc delay không?
- Có control bị nhận treatment ngoài ý muốn không?
- Nhóm vận hành có đổi quy trình song song không?
- Các đơn vị đã đủ cửa sổ outcome chưa?

Nếu assignment đúng nhưng delivery chỉ đạt 60%, ITT vẫn phản ánh **policy được phân công** trong điều kiện triển khai thực tế. Phân tích theo exposed có thể trả lời câu hỏi khác nhưng dễ có selection bias. Ghi cả **ITT chính** và fidelity diagnostics, không thay primary outcome sau khi xem số.

## 33. Chuyển bài học thành thay đổi có owner

Một lesson không nên dừng ở “lần sau cần cẩn thận hơn”. Hãy biến nó thành hành động:

| Bài học | Thay đổi cụ thể | Owner | Cách xác minh |
| --- | --- | --- | --- |
| Chỉ nhìn lift chưa đủ quyết định scale | Thêm net-benefit CI và break-even threshold vào decision template | Analytics | Decision log tiếp theo có đủ hai trường |
| Complaint window mature chậm | Bổ sung data maturity flag và review date | Data owner | Không còn chấm provisional thành zero |
| Reminder delivery không đồng đều | Ghi assignment/exposure/delivery riêng | Experiment owner | Fidelity report trước review |
| Cost scale khác pilot | Yêu cầu cost estimate theo rollout tiers | Finance | Có ledger/quote và variance |
| Quyết định đổi nhưng lý do không rõ | Versioning và changed_reason bắt buộc | Log custodian | Audit sample hàng tháng |

Mỗi lesson nên có:
- **Finding:** bằng chứng nào hỗ trợ?
- **Implication:** điều gì cần thay đổi?
- **Action:** công việc cụ thể.
- **Owner:** một người chịu trách nhiệm.
- **Due date:** thời điểm kiểm.
- **Verification:** dấu hiệu cho thấy thay đổi đã xảy ra.
- **Status:** open/in progress/verified/closed.

## 34. Đo “learning realized”, không chỉ đếm số lessons được viết

Số lượng lessons trong wiki không phải thước đo learning. Một lesson chỉ có giá trị khi thay đổi hành vi hoặc giảm sai lệch trong các quyết định sau.

Một số chỉ số vận hành:

| Metric | Cách đo | Giới hạn |
| --- | --- | --- |
| Decision record completeness | Tỷ lệ record có đủ owner/evidence/options/assumptions/review | Có đủ field không đồng nghĩa nội dung tốt |
| Review completion | Tỷ lệ quyết định đến hạn đã được review | Không đánh giá chiều sâu |
| Prediction calibration | Brier/log loss theo cohort forecast | Cần event tương đồng và sample đủ |
| Forecast bias | Mean error theo horizon/metric | Có thể che sai lệch theo phân khúc |
| Action follow-through | Tỷ lệ lesson có owner và verification hoàn tất | Không đồng nghĩa outcome đã cải thiện |
| Repeat incident/analysis error | Lỗi cùng nguyên nhân lặp lại | Cần taxonomy nguyên nhân ổn định |
| Time to decision update | Thời gian từ evidence mới đến cập nhật quyết định | Nhanh không luôn tốt nếu chưa đủ evidence |

Đừng đặt KPI “100% decision logs phải có lesson” vì sẽ tạo **lessons hình thức**. Chất lượng và tính kiểm chứng quan trọng hơn số lượng.




## 35. Một template decision log có thể dùng ngay

~~~text
DECISION ID:
VERSION:
TITLE:
CREATED AT / DECISION DEADLINE:
DECISION OWNER:
APPROVERS:
CONTRIBUTORS:

1. DECISION QUESTION
- Câu hỏi kinh doanh:
- Phạm vi / population / horizon:
- Vì sao cần quyết định lúc này?

2. OPTIONS
- Option A:
- Option B:
- No action / maintain current process:
- Gather more information:
- Lý do loại từng option:

3. SUCCESS CONTRACT
- Primary outcome + numerator/denominator:
- Secondary metrics:
- Guardrails / hard stop:
- Randomization/analysis unit nếu có:
- Outcome window / timezone / data maturity:
- Minimum economically relevant effect:

4. EVIDENCE
- Evidence IDs:
- Source/query/version:
- Data as-of:
- Method:
- Missingness / uncertainty / limitations:
- Causal status:

5. ASSUMPTIONS AND PREDICTIONS
- Assumption:
- Owner/source:
- Forecast event:
- Probability or range:
- Forecast date / resolution date:
- Sensitivity / downside:

6. ECONOMICS AND FEASIBILITY
- Incremental benefit:
- Incremental setup/run cost:
- Opportunity cost/capacity:
- Budget/staff/time constraints:
- Expected net / break-even:
- Dependencies / overlap:

7. HARD GATES
- Privacy / safety / finance / SLA:
- Gate owner:
- PASS/FAIL/PENDING:
- What happens if FAIL?

8. DECISION
- Chosen option:
- Decision rationale:
- Trade-offs accepted:
- Conditions:
- What would change our mind?

9. EXECUTION
- Action owner:
- Deliverable:
- Start/end:
- Spend/effort cap:
- Monitoring:
- Stop / rollback:

10. REVIEW
- Review date:
- Frozen metric snapshot:
- Actual outcome:
- Prediction vs actual:
- Implementation fidelity:
- Decision quality:
- Outcome quality:
- Lessons:
- Follow-up action / owner / due date:
~~~

Template cần **vừa đủ với rủi ro**. Không buộc một quyết định nhỏ có cùng mức tài liệu như quyết định ảnh hưởng lớn tới tiền, quyền lợi khách, đối tác hoặc an toàn.

## 36. Python/pandas: tính kết quả thử nghiệm và tạo review snapshot

Đoạn mã dùng Python 3, pandas và NumPy; dữ liệu giả định được tạo trong bộ nhớ. Chạy mục 36–38 trong cùng phiên.

~~~python
import math
import numpy as np
import pandas as pd

arms = pd.DataFrame([
    ("control",2000,1100,10),
    ("treatment",2000,1180,14),
],columns=["arm","assigned","completed_7d","complaints_7d"])

assert arms["arm"].tolist() == ["control","treatment"]
assert (arms["assigned"] > 0).all()
assert (arms["completed_7d"] <= arms["assigned"]).all()
assert (arms["complaints_7d"] <= arms["assigned"]).all()

arms["completion_rate"] = (
    arms["completed_7d"]/arms["assigned"]
)
arms["complaint_rate"] = (
    arms["complaints_7d"]/arms["assigned"]
)

c = arms.set_index("arm").loc["control"]
t = arms.set_index("arm").loc["treatment"]

lift = t["completion_rate"]-c["completion_rate"]
relative_lift = lift/c["completion_rate"]
se = math.sqrt(
    c["completion_rate"]*(1-c["completion_rate"])/c["assigned"]
    + t["completion_rate"]*(1-t["completion_rate"])/t["assigned"]
)
ci_low = lift-1.96*se
ci_high = lift+1.96*se

incremental_completions = lift*t["assigned"]
unit_contribution_vnd = 150_000
pilot_cost_vnd = 4_000_000
net_point_vnd = (
    incremental_completions*unit_contribution_vnd-pilot_cost_vnd
)
break_even_lift = (
    pilot_cost_vnd/(t["assigned"]*unit_contribution_vnd)
)

complaint_diff = t["complaint_rate"]-c["complaint_rate"]

assert np.isclose(c["completion_rate"],.55)
assert np.isclose(t["completion_rate"],.59)
assert np.isclose(lift,.04)
assert np.isclose(relative_lift,.04/.55)
assert np.isclose(incremental_completions,80)
assert np.isclose(net_point_vnd,8_000_000)
assert np.isclose(break_even_lift,1/75)
assert np.isclose(complaint_diff,.002)

review_snapshot = {
    "decision_id":"D-017",
    "experiment_id":"EXP-017",
    "data_as_of":"2027-02-15",
    "primary_metric":"completed_within_7d_per_assigned_unit",
    "control_rate":float(c["completion_rate"]),
    "treatment_rate":float(t["completion_rate"]),
    "itt_lift":float(lift),
    "ci_95_approx":[float(ci_low),float(ci_high)],
    "relative_lift":float(relative_lift),
    "incremental_completions_point":float(incremental_completions),
    "break_even_lift":float(break_even_lift),
    "complaint_diff":float(complaint_diff),
    "net_point_vnd":float(net_point_vnd),
}
print(review_snapshot)
~~~

Code trên giả định đơn vị phân tích độc lập, một partner chỉ đóng góp một unit, outcome đã mature và không có missingness. Nếu không đúng, phải thay variance/method; **không giữ CI độc lập chỉ vì code chạy**.

## 37. Python: ghi prediction, chấm Brier và so forecast với estimate

~~~python
predictions = pd.DataFrame([
    ("P1",.80,1),
    ("P2",.60,0),
    ("P3",.70,1),
    ("P4",.40,1),
    ("P5",.90,1),
],columns=["prediction_id","probability","outcome"])

assert predictions["probability"].between(0,1).all()
assert predictions["outcome"].isin([0,1]).all()

predictions["squared_error"] = (
    predictions["probability"]-predictions["outcome"]
)**2
brier = predictions["squared_error"].mean()
assert np.isclose(brier,.172)

forecast_lift = .03
observed_estimated_lift = .04
forecast_incremental = forecast_lift*2000
estimated_incremental = observed_estimated_lift*2000
forecast_net_vnd = forecast_incremental*150_000-4_000_000
estimated_net_vnd = estimated_incremental*150_000-4_000_000

assert np.isclose(forecast_incremental,60)
assert np.isclose(estimated_incremental,80)
assert np.isclose(forecast_net_vnd,5_000_000)
assert np.isclose(estimated_net_vnd,8_000_000)

print("Brier score:",brier)
print("Lift forecast error, pp:",
      100*(observed_estimated_lift-forecast_lift))
print("Net forecast vs estimate:",
      forecast_net_vnd,estimated_net_vnd)
~~~

Brier score ở đây dùng **năm event giả định** để minh họa công thức. Không dùng nó để tuyên bố năng lực dự báo của một analyst hoặc một team. Cần nhiều forecast cùng loại, baseline và cohort review.

## 38. Python: đóng gói decision record và learning action

~~~python
decision_record = {
    "decision_id":"D-017",
    "version":1,
    "question":"Có nên scale reminder cho đối tác?",
    "owner":"Product Operations Lead",
    "options":[
        "scale_all",
        "continue_limited_pilot",
        "stop",
        "redesign_message"
    ],
    "primary_metric":{
        "name":"completed_within_7d_per_assigned_unit",
        "estimand":"ITT risk difference",
        "window_days":7,
        "data_as_of":"2027-02-15"
    },
    "pre_registered_thresholds":{
        "break_even_lift":1/75,
        "complaint_increase_point_limit":.003,
        "severe_privacy_incident":"hard_stop"
    },
    "prediction":{
        "probability_lift_at_least_break_even":.55,
        "forecast_lift":.03,
        "forecast_net_vnd":5_000_000
    },
    "evidence_ids":[
        "EV-017-01","EV-017-02","EV-017-03",
        "EV-017-04","EV-017-05"
    ],
    "decision":"continue_limited_pilot",
    "rationale":"Point estimate positive; lower CI below economic break-even.",
    "conditions":[
        "No severe privacy incident",
        "Complaint guardrail remains monitored",
        "Finance validates contribution and scale cost"
    ],
    "review_date":"2027-02-20",
    "follow_up_owner":"Analytics Lead"
}

learning_action = {
    "lesson_id":"L-017-01",
    "finding":"Point lift alone can overstate rollout certainty.",
    "change":"Add lower-bound net-benefit and break-even check to template.",
    "owner":"Analytics Lead",
    "due_date":"2027-03-15",
    "verification":"Next decision record contains CI-to-economics bridge.",
    "status":"open"
}

assert decision_record["version"] == 1
assert decision_record["decision"] == "continue_limited_pilot"
assert learning_action["status"] == "open"
print(decision_record)
print(learning_action)
~~~

**Lưu ý về quyền truy cập:** code minh họa chỉ tạo object trong bộ nhớ. Decision record thật có thể chứa thông tin kinh doanh nhạy cảm; không xuất PII, payment tokens, nội dung complaint nhận dạng cá nhân hoặc bí mật đối tác vào log chung.

## 39. Base R: tính ITT, CI và economics

Đoạn R tự chứa, chỉ dùng base R.

~~~r
arms <- data.frame(
  arm=c("control","treatment"),
  assigned=c(2000,2000),
  completed=c(1100,1180),
  complaints=c(10,14),
  stringsAsFactors=FALSE
)

arms$completion_rate <- arms$completed/arms$assigned
arms$complaint_rate <- arms$complaints/arms$assigned

ctrl <- arms[arms$arm=="control",]
trt <- arms[arms$arm=="treatment",]

lift <- trt$completion_rate-ctrl$completion_rate
relative_lift <- lift/ctrl$completion_rate
se <- sqrt(
  ctrl$completion_rate*(1-ctrl$completion_rate)/ctrl$assigned+
  trt$completion_rate*(1-trt$completion_rate)/trt$assigned
)
ci <- lift+c(-1,1)*1.96*se

incremental <- lift*trt$assigned
unit_margin <- 150000
pilot_cost <- 4000000
net_point <- incremental*unit_margin-pilot_cost
break_even <- pilot_cost/(trt$assigned*unit_margin)
complaint_diff <- trt$complaint_rate-ctrl$complaint_rate

stopifnot(
  isTRUE(all.equal(lift,.04)),
  isTRUE(all.equal(relative_lift,.04/.55)),
  isTRUE(all.equal(incremental,80)),
  isTRUE(all.equal(net_point,8000000)),
  isTRUE(all.equal(break_even,1/75)),
  isTRUE(all.equal(complaint_diff,.002))
)

print(arms)
print(list(
  lift=lift,
  ci_approx=ci,
  incremental_completions=incremental,
  net_point_vnd=net_point,
  break_even_lift=break_even,
  complaint_diff=complaint_diff
))
~~~

## 40. Base R: chấm Brier và tạo review summary

~~~r
forecast <- data.frame(
  id=paste0("P",1:5),
  probability=c(.8,.6,.7,.4,.9),
  outcome=c(1,0,1,1,1)
)
stopifnot(
  all(forecast$probability>=0 & forecast$probability<=1),
  all(forecast$outcome %in% c(0,1))
)
forecast$squared_error <- (
  forecast$probability-forecast$outcome
)^2
brier <- mean(forecast$squared_error)
stopifnot(isTRUE(all.equal(brier,.172)))

review_summary <- data.frame(
  decision_id="D-017",
  control_rate=.55,
  treatment_rate=.59,
  lift=.04,
  lower_ci=ci[1],
  upper_ci=ci[2],
  incremental_completions=80,
  modeled_net_vnd=8000000,
  review_status="continue_limited_pilot",
  stringsAsFactors=FALSE
)
print(forecast)
print(review_summary)
print(brier)
~~~

## 41. PostgreSQL: thiết kế bảng để truy xuất decision, evidence và outcome

Một schema đơn giản có thể tách các thực thể thay vì lưu mọi thứ trong một cột JSON lớn. DDL dưới đây dùng PostgreSQL và chỉ là ví dụ học tập:

~~~sql
CREATE TABLE decision_record (
    decision_id       text NOT NULL,
    version           integer NOT NULL CHECK (version > 0),
    title             text NOT NULL,
    decision_owner    text NOT NULL,
    created_at        timestamptz NOT NULL,
    decision_deadline date,
    question          text NOT NULL,
    decision          text,
    rationale         text,
    status            text NOT NULL CHECK (
        status IN (
            'draft','reviewed','approved','in_progress',
            'closed','cancelled','superseded'
        )
    ),
    supersedes_version integer,
    PRIMARY KEY (decision_id,version),
    FOREIGN KEY (decision_id,supersedes_version)
        REFERENCES decision_record(decision_id,version)
);

CREATE TABLE evidence_record (
    evidence_id       text PRIMARY KEY,
    decision_id       text NOT NULL,
    decision_version  integer NOT NULL,
    claim             text NOT NULL,
    evidence_type     text NOT NULL,
    source_version    text NOT NULL,
    data_as_of        timestamptz,
    method            text,
    limitation        text,
    owner             text,
    FOREIGN KEY (decision_id,decision_version)
        REFERENCES decision_record(decision_id,version)
);

CREATE TABLE prediction_record (
    prediction_id     text PRIMARY KEY,
    decision_id       text NOT NULL,
    decision_version  integer NOT NULL,
    event_definition  text NOT NULL,
    probability       numeric(8,6) NOT NULL
                      CHECK (probability BETWEEN 0 AND 1),
    forecasted_at     timestamptz NOT NULL,
    resolve_by        timestamptz NOT NULL,
    forecaster        text NOT NULL,
    FOREIGN KEY (decision_id,decision_version)
        REFERENCES decision_record(decision_id,version)
);

CREATE TABLE prediction_resolution (
    prediction_id     text PRIMARY KEY
                      REFERENCES prediction_record(prediction_id),
    outcome           boolean NOT NULL,
    resolved_at       timestamptz NOT NULL,
    resolution_evidence_id text REFERENCES evidence_record(evidence_id),
    resolution_note   text
);

CREATE TABLE action_record (
    action_id         text PRIMARY KEY,
    decision_id       text NOT NULL,
    decision_version  integer NOT NULL,
    action_name       text NOT NULL,
    owner             text NOT NULL,
    status            text NOT NULL,
    planned_start     date,
    actual_start      date,
    actual_end        date,
    budget_vnd        numeric(18,2),
    actual_spend_vnd  numeric(18,2),
    stop_reason       text,
    FOREIGN KEY (decision_id,decision_version)
        REFERENCES decision_record(decision_id,version)
);

CREATE TABLE review_record (
    review_id         text PRIMARY KEY,
    decision_id       text NOT NULL,
    decision_version  integer NOT NULL,
    reviewed_at       timestamptz NOT NULL,
    metric_snapshot   text NOT NULL,
    outcome_summary   text NOT NULL,
    decision_quality  text,
    outcome_quality   text,
    lessons           text,
    follow_up_owner   text,
    follow_up_due     date,
    FOREIGN KEY (decision_id,decision_version)
        REFERENCES decision_record(decision_id,version)
);
~~~

Schema production còn cần role-based access, audit events, retention, encryption, correction protocol và partitioning. Việc tách prediction resolution cho phép giữ forecast ban đầu, chỉ thêm outcome khi đã được chấm.

## 42. PostgreSQL: lưu decision và prediction theo version

Ví dụ ghi một decision snapshot và một forecast trước pilot:

~~~sql
INSERT INTO decision_record (
    decision_id,version,title,decision_owner,created_at,
    decision_deadline,question,decision,rationale,status
)
VALUES (
    'D-017',1,
    'Partner reminder pilot',
    'Product Operations Lead',
    '2026-12-20 09:00:00+07',
    '2026-12-22',
    'Có nên thử reminder có kiểm soát để tăng completed requests?',
    'continue_limited_pilot',
    'Pilot trước; chưa scale khi uncertainty của net benefit còn lớn.',
    'approved'
);

INSERT INTO prediction_record (
    prediction_id,decision_id,decision_version,
    event_definition,probability,forecasted_at,
    resolve_by,forecaster
)
VALUES (
    'P-017-02','D-017',1,
    'ITT completion lift trong D0-D7 đạt ít nhất 1.33pp',
    0.55,
    '2026-12-20 10:00:00+07',
    '2027-02-15 23:59:59+07',
    'Analytics Lead'
);
~~~

Trong hệ thống có nhiều version, mỗi lần quyết định đổi phạm vi phải tạo version mới. Không update lại forecast probability từ 0,55 thành 0,80 sau khi biết outcome.

## 43. PostgreSQL: Brier score và calibration theo dải probability

~~~sql
-- Brier score trên các forecast đã được resolve.
SELECT
    COUNT(*) AS resolved_predictions,
    AVG(POWER(
        p.probability-CASE WHEN r.outcome THEN 1.0 ELSE 0.0 END,
        2
    )) AS brier_score
FROM prediction_record AS p
JOIN prediction_resolution AS r
  ON r.prediction_id=p.prediction_id;

-- Calibration bins: so mean forecast probability với
-- observed event frequency; cần sample count và CI.
WITH scored AS (
  SELECT
    p.prediction_id,
    p.probability,
    r.outcome,
    LEAST(
      9,
      FLOOR(p.probability*10)::integer
    ) AS probability_bin
  FROM prediction_record AS p
  JOIN prediction_resolution AS r
    ON r.prediction_id=p.prediction_id
)
SELECT
  probability_bin,
  COUNT(*) AS n_forecasts,
  AVG(probability) AS mean_forecast_probability,
  AVG(CASE WHEN outcome THEN 1.0 ELSE 0.0 END)
    AS observed_frequency,
  AVG(POWER(
    probability-CASE WHEN outcome THEN 1.0 ELSE 0.0 END,
    2
  )) AS brier_component
FROM scored
GROUP BY probability_bin
ORDER BY probability_bin;
~~~

Query đầu dùng một điều kiện đơn giản về resolution time; hệ thống thật phải xử lý forecast được resolve sớm, forecast quá hạn, outcome chưa xác định và corrections. Query calibration không nên chỉ đọc chênh lệch giữa hai tỷ lệ; hãy hiển thị **n**, interval và cùng cohort event/horizon.

## 44. PostgreSQL: danh sách quyết định đến hạn review và bài học chưa đóng

~~~sql
-- Phiên bản mới nhất của mỗi decision.
WITH latest_version AS (
  SELECT
    d.*,
    ROW_NUMBER() OVER(
      PARTITION BY decision_id
      ORDER BY version DESC
    ) AS version_rank
  FROM decision_record AS d
)
SELECT
  decision_id,version,title,decision_owner,status,
  decision_deadline
FROM latest_version
WHERE version_rank=1
  AND status IN ('approved','in_progress','closed')
ORDER BY decision_deadline NULLS LAST;

-- Các forecast đã quá hạn nhưng chưa có resolution.
SELECT
  p.prediction_id,p.decision_id,p.event_definition,
  p.probability,p.resolve_by,p.forecaster
FROM prediction_record AS p
LEFT JOIN prediction_resolution AS r
  ON r.prediction_id=p.prediction_id
WHERE r.prediction_id IS NULL
  AND p.resolve_by < CURRENT_TIMESTAMP
ORDER BY p.resolve_by;

-- Các follow-up được lưu ở review record nhưng chưa có owner/due date.
SELECT
  review_id,decision_id,lessons,follow_up_owner,follow_up_due
FROM review_record
WHERE lessons IS NOT NULL
  AND (follow_up_owner IS NULL OR follow_up_due IS NULL);
~~~

Query cuối coi thiếu owner hoặc due date là **record cần bổ sung**, không khẳng định lesson đã hoặc chưa thực hiện. Nếu muốn theo dõi status của follow-up, nên tạo bảng riêng với trạng thái open/in progress/verified/closed và bằng chứng hoàn thành.


## 45. Mẫu learning review hoàn chỉnh cho D-017

> **Review ID:** REV-017-01  
> **Decision:** D-017-v1 — thử nghiệm reminder có giới hạn  
> **Review date:** 20/02/2027  
> **Data snapshot:** 15/02/2027  
> **Owner:** Product Operations Lead; Analytics chuẩn bị phân tích; Finance xác minh economics.

### A. Câu hỏi và dự đoán trước pilot

Nhóm muốn tăng completed requests trong D0–D7, đồng thời giữ complaint increase không quá +0,30pp theo ngưỡng điểm ước lượng đã đặt và không có privacy incident. Trước khi chạy, forecast lift point là +3pp; xác suất lift đạt break-even +1,33pp là 55%; forecast net point là +5m VND theo margin 150k và cost 4m.

### B. Outcome quan sát và ước lượng

- Control completion: **55,0%**.
- Treatment completion: **59,0%**.
- ITT lift: **+4,00pp**, khoảng Wald 95% minh họa **+0,93pp đến +7,07pp**.
- Point estimate incremental completions: **80**.
- Modeled net point: **+8m VND**, với contribution/booking 150k và pilot cost 4m.
- Complaint increase point estimate: **+0,20pp**, dưới threshold +0,30pp; uncertainty còn rộng và không chứng minh guardrail chắc chắn được đáp ứng.
- Không có severe privacy incident được ghi nhận trong ca giả định; điều này không thay thế việc kiểm đầy đủ incident/reporting window.

### C. So forecast với outcome

| Mục | Forecast trước pilot | Estimate sau pilot | Sai lệch |
| --- | ---: | ---: | ---: |
| Completion lift | +3pp | +4pp | +1pp |
| Incremental completions | 60 | 80 | +20 |
| Modeled net point | +5m | +8m | +3m |
| Complaint increase | ≤+0,30pp | +0,20pp point estimate | Dưới ngưỡng point, uncertainty còn |

Forecast +3pp nằm trong CI minh họa của estimate. Không kết luận forecast “sai” hoặc mô hình “quá bảo thủ” chỉ từ một thử nghiệm.

### D. Chất lượng quyết định và outcome

**Decision process:** tốt trong phạm vi ca giả định nếu randomization, ITT, metric contract, outcome maturity, guardrail và break-even được ghi trước; có lựa chọn continue/stop/scale; không đổi primary metric sau khi xem kết quả.

**Outcome:** primary metric có point estimate thuận lợi; net benefit point estimate dương; nhưng lower CI chuyển sang net benefit còn âm khoảng **−1,20m** theo margin/cost cố định. Complaint point estimate nằm dưới threshold nhưng sample chưa đủ để loại trừ harm. Do đó **chưa đủ cơ sở scale rộng**.

### E. Quyết định sau review

**Tiếp tục pilot có giới hạn**, mở rộng sample theo kế hoạch đã duyệt và kiểm uncertainty/complaint; chưa bật reminder cho toàn bộ đối tác. Pause ngay nếu có privacy incident hoặc complaint/partner harm vượt stop rule. Finance xác minh contribution/booking và cost ở scale; Analytics kiểm clustering, assignment, missingness và CI phù hợp.

### F. Bài học được chuyển thành hành động

| Lesson ID | Finding | Thay đổi | Owner | Verification |
| --- | --- | --- | --- | --- |
| L-017-01 | Point lift +4pp chưa đảm bảo net benefit chắc chắn dương | Thêm CI-to-economics vào memo | Analytics Lead | Decision log kế tiếp có lower-bound net |
| L-017-02 | Complaint point estimate không đủ loại trừ harm | Bổ sung guardrail CI/sample planning | Trust + Analytics | Review có upper bound và incident audit |
| L-017-03 | Scale cost có thể khác pilot | Tạo cost tiers theo rollout volume | Finance | Có ledger/quote trước approval |
| L-017-04 | ITT phụ thuộc allocation và outcome maturity | Bắt buộc assignment snapshot/as-of QA | Data owner | QA report được lưu cùng experiment ID |

Đây là một review mẫu: không gọi +8m là tiền đã thực nhận, không gán outcome hoàn toàn cho một người, và không scale chỉ vì primary point estimate tốt.

## 46. Review không chỉ khi thành công: ghi cả quyết định dừng hoặc không tạo uplift

Một kết quả null hoặc bất lợi vẫn tạo learning nếu được ghi đúng:

- **Không có hiệu ứng:** khoảng ước lượng đủ hẹp để loại trừ mức lợi ích kinh doanh cần thiết.
- **Chưa đủ bằng chứng:** CI còn rộng, sample nhỏ hoặc outcome chưa mature.
- **Treatment không được thực hiện đúng:** delivery/fidelity thấp, nên chưa kiểm được chính sách dự kiến.
- **Guardrail vi phạm:** dừng vì harm, kể cả primary metric tăng.
- **Chi phí cao hơn dự kiến:** economics đảo chiều dù hiệu ứng outcome vẫn tốt.
- **Không còn cần quyết định:** business context đổi, option hết giá trị hoặc baseline đã được cải thiện.

Đừng gộp tất cả thành “thử nghiệm thất bại”. Một thử nghiệm có thể **thành công về delivery nhưng không có uplift**, hoặc **đúng phương pháp nhưng chưa đủ power**, hoặc **có uplift nhưng không đáng scale**. Mỗi trường hợp cần action khác nhau.

### Negative-result record

Một negative-result record cần ghi:
- Outcome và uncertainty đúng theo primary metric.
- Mức effect tối thiểu có ý nghĩa kinh doanh.
- Implementation fidelity và missingness.
- Guardrails, cost và lý do stop.
- Điều gì đã được loại trừ, điều gì vẫn chưa biết.
- Có nên thử population, treatment hoặc thời gian khác không.
- Owner và ngày review nếu có hành động tiếp.

**Không đổi primary metric sau khi thấy null result** để tuyên bố thử nghiệm “thành công ở metric phụ”.

## 47. Từ bài học cá nhân thành cải tiến hệ thống

Một learning loop có thể có bốn tầng:

1. **Cá nhân:** analyst học cách đặt metric, dự báo hoặc giải thích uncertainty tốt hơn.
2. **Nhóm:** thay đổi review checklist, peer review, query QA hoặc cách ước lượng chi phí.
3. **Quy trình:** thêm gate, decision template, sample-size review, owner hoặc approval.
4. **Tổ chức:** thay metric definitions, data contract, forecasting reference class, policy hoặc portfolio allocation.

Một bài học chỉ nằm trong ghi chú cá nhân sẽ mất khi người đó chuyển nhóm. Chuyển lesson thành **một thay đổi có owner và verification** mới giúp tổ chức giữ được kiến thức.

Không phải mọi bài học đều cần biến thành policy toàn công ty. Có thể chỉ là thay đổi một query hoặc bổ sung một guardrail cho một loại experiment. Phạm vi cải tiến phải tương xứng với evidence.

## 48. Các lỗi thường gặp khi ghi quyết định và review

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ lưu slide cuối | Không biết options, assumptions, owner | Ghi decision snapshot trước khi hành động |
| Chỉ ghi lựa chọn được chọn | Không thấy no-action và opportunity cost | Lưu cả alternatives và lý do loại |
| Forecast không có event definition | Không thể chấm đúng/sai | Ghi event, threshold, horizon và resolver |
| Sửa probability sau outcome | Phá hỏng calibration | Giữ forecast bất biến, tạo version mới |
| Dùng p-value như probability thành công | Nhầm xác suất dữ liệu với xác suất event | Ghi đúng estimand và ý nghĩa |
| Gọi planning range là CI | Thổi phồng độ chắc chắn | Ghi rõ nguồn/range type |
| Chỉ nhìn point estimate | Bỏ qua downside | Nối CI với economics và thresholds |
| Chỉ nhìn outcome cuối | Hindsight/outcome bias | Review process và outcome riêng |
| Gán toàn bộ kết quả cho quyết định | Causal overclaim | Kiểm control/counterfactual và confounding |
| Bỏ implementation fidelity | Đổ lỗi sai cho giả thuyết | Ghi assignment, delivery, exposure, deviations |
| Chấm outcome trước maturity | Đánh giá thiếu do late events | Khóa cửa sổ và as-of |
| Bỏ missingness | Denominator lệch | Ghi missing/unknown, sensitivity |
| Chỉ giữ dashboard link | Số thay đổi theo thời gian | Lưu query/version/snapshot/as-of |
| Log có PII không cần thiết | Tạo rủi ro riêng tư | Dùng IDs không định danh, phân quyền |
| Lessons không có owner | Không ai thực hiện | Owner, due date, verification |
| Đếm số lessons làm KPI | Khuyến khích ghi bài học hình thức | Đo thay đổi được kiểm chứng |
| Coi Brier score là toàn bộ chất lượng | Bỏ metric, process và guardrails | Scorecard đa chiều |
| Gộp các loại quyết định khác nhau khi calibration | Score không có nghĩa | So cùng event type/horizon |
| Xóa quyết định bị hủy | Mất lịch sử | Đánh dấu cancelled/superseded |
| Chỉnh record cũ để hợp với thực tế | Không audit được | Append version/event, giữ snapshot |
| Không ghi phương án không làm | Không biết baseline | Luôn có no-action |
| Không ghi điều kiện đổi quyết định | Không biết khi nào review lại | What would change our mind |
| Dùng review để tìm người có lỗi | Giảm trung thực, giấu sự cố | Blameless, tập trung vào hệ thống |
| Dừng vì outcome xấu dù process tốt | Không học được yếu tố ngẫu nhiên | Tách decision quality và outcome quality |
| Mở rộng vì outcome tốt dù process yếu | Tái tạo may mắn thành policy | Kiểm evidence và hard gates trước scale |
| Không đóng follow-up | Lesson nằm trên giấy | Review trạng thái open/in progress/verified |


## 49. Bài tập thực hành: từ decision log đến learning review

**Dữ liệu duy nhất:** dùng ca D-017 trong mục 4–8 và các forecast ở mục 14. Tất cả là giả định để học tập. Hãy làm trước khi xem lời giải mục 50.

### A. Thiết kế decision record

1. Viết câu hỏi quyết định một câu cho D-017, có đối tượng, hành động và thời điểm.
2. Nêu ít nhất bốn option phải có trong decision log, gồm baseline.
3. Vì sao primary outcome phải là ITT completion trong 7 ngày / tất cả units assigned?
4. Ghi ba metric cần theo dõi ngoài primary outcome.
5. Nêu ba trường dữ liệu phải ghi trong evidence register để tái lập số liệu.
6. Phân biệt một fact, một estimate, một assumption và một causal claim trong ca.
7. Viết một câu “what would change our mind?” có metric, owner và trigger.
8. Ai là decision owner, ai chịu trách nhiệm về phương pháp và ai xác minh contribution/cost?

### B. Tính kết quả và ngưỡng kinh tế

9. Tính completion rate control và treatment.
10. Tính ITT risk difference theo điểm phần trăm.
11. Tính relative lift so với control.
12. Tính standard error xấp xỉ của chênh hai tỷ lệ theo giả định độc lập.
13. Tính khoảng Wald 95% minh họa.
14. Tính số incremental completions point estimate trên 2.000 treatment units.
15. Tính break-even number of incremental completions khi cost 4m và contribution 150k.
16. Tính break-even lift trên 2.000 units.
17. Tính modeled net point estimate từ lift quan sát.
18. Tính complaint rate mỗi arm và chênh lệch điểm phần trăm. Điểm ước lượng có dưới guardrail +0,30pp không? Có đủ chứng minh không có harm không?

### C. Dự báo, calibration và learning review

19. Trước pilot, forecast lift +3pp tương ứng bao nhiêu incremental completions và modeled net point?
20. So forecast lift +3pp với estimate +4pp: forecast error là bao nhiêu pp?
21. Cận dưới CI +0,93pp khi chuyển sang net benefit với margin/cost cố định cho khoảng net nào?
22. Vì sao không thể kết luận scale rộng chỉ vì net point estimate +8m?
23. Tính Brier score cho năm forecast P1–P5 trong mục 28.
24. Brier score thấp hơn hay cao hơn thì tốt hơn? Score 0,172 có đủ chứng minh team calibrate tốt không?
25. Trong nhóm 100 forecast probability 65–75%, có 42 outcome xảy ra. Đây là tín hiệu gì? Cần kiểm thêm điều gì?
26. Phân biệt decision quality với outcome quality bằng một ví dụ kết quả tốt do may mắn và một quyết định tốt nhưng outcome xấu.
27. Vì sao không được sửa forecast ban đầu sau khi đã biết kết quả?

### D. Chuyển bài học thành hành động

28. Với D-017, lựa chọn sau review phù hợp là scale rộng, stop hoàn toàn hay tiếp tục pilot giới hạn? Giải thích.
29. Nêu hai trường hợp cần pause ngay dù primary outcome đang tăng.
30. Viết một learning action từ phát hiện “point lift chưa đủ để quyết định scale”, có owner và cách xác minh.
31. Nêu ba nguyên nhân có thể làm forecast và outcome khác nhau ngoài lỗi mô hình.
32. Nếu reminder delivery chỉ đạt 60% assigned units, cần review điều gì trước khi nói hypothesis thất bại?
33. Nêu hai điều kiện để nói outcome là causal impact trong D-017.
34. Đề xuất một bộ trường tối thiểu cho follow-up record để bài học không nằm trên giấy.
35. Viết learning review **120–180 từ** cho D-017: prediction, outcome, uncertainty, guardrail, decision quality, quyết định sau review và follow-up owner. Không gọi +8m là lợi nhuận đã thực nhận.

## 50. Đáp án và hướng suy luận cho 35 bài tập

1. Ví dụ: “Có nên tiếp tục thử reminder có giới hạn cho các đối tác đủ điều kiện sau khi pilot D0–D7, trước khi quyết định rollout rộng vào tháng 3/2027?”
2. **Scale all**, **continue limited pilot**, **stop**, **redesign reminder**, **no action/current process** hoặc **gather more information**. Luôn lưu baseline.
3. ITT giữ mẫu số là tất cả units assigned, tránh chỉ phân tích người mở reminder hoặc phản hồi; nó đo hiệu quả của **policy assignment** trong phạm vi thiết kế.
4. Ví dụ **complaint rate**, **privacy incident**, **cancellation/opt-out**, cost per incremental completion, contribution net of cost.
5. Ví dụ source/query/version, data_as_of, metric definition/denominator, method, owner, missingness/limitation.
6. Fact: 1.180/2.000 treatment units hoàn tất; estimate: ITT lift +4pp; assumption: margin 150k; causal claim: reminder gây tăng completion — chỉ được nói nếu thiết kế và assumptions hợp lệ.
7. Ví dụ: “Nếu lower CI của net benefit vẫn ≤0 sau khi đạt sample plan, Analytics/Finance đề nghị tiếp tục pilot hoặc stop; nếu có privacy incident, Trust pause ngay.”
8. Product Operations Lead là decision owner; Analytics Lead chịu phương pháp/evidence; Finance xác minh contribution và cost; Experiment/Data owner chịu assignment và data quality.
9. Control \(1100/2000=\boxed{55\%}\); treatment \(1180/2000=\boxed{59\%}\).
10. \(59\%-55\%=\boxed{+4,00pp}\).
11. \((0,59-0,55)/0,55=\boxed{+7,27\%}\) tương đối.
12. \(SE=\sqrt{0,55(0,45)/2000+0,59(0,41)/2000}\approx\boxed{0,01564}\), tức **1,564pp**.
13. \(0,04\pm1,96(0,01564)\approx\boxed{[+0,93pp;+7,07pp]}\).
14. \(0,04(2000)=\boxed{80}\) incremental completions theo point estimate.
15. \(4.000.000/150.000=\boxed{26,67}\) lượt; thực thi phải đạt ít nhất **27 lượt nguyên** để vượt hòa vốn theo point estimate.
16. \(26,67/2000=\boxed{0,01333}\), tương đương **+1,33pp**.
17. \(80(150.000)-4.000.000=\boxed{+8.000.000\ \mathrm{VND}}\), modeled net point estimate.
18. Control \(10/2000=\boxed{0,50\%}\); treatment \(14/2000=\boxed{0,70\%}\); diff **+0,20pp**, dưới point threshold +0,30pp. Không đủ chứng minh không có harm vì uncertainty và reporting lag.
19. \(0,03(2000)=\boxed{60}\) incremental completions; net \(60(150k)-4m=\boxed{+5m}\).
20. \(+4pp-(+3pp)=\boxed{+1pp}\) forecast error theo point estimate.
21. Lower lift \(0,00934\); net \(0,00934(2000)(150k)-4m\approx\boxed{-1,20m}\). Upper bound tương ứng khoảng **+17,20m** nếu giữ margin/cost cố định.
22. Vì lower bound của net còn âm, complaints chưa loại trừ harm, scale cost có thể khác pilot, và causal effect có thể không transport sang toàn bộ đối tác.
23. Squared errors \(0,04;0,36;0,09;0,36;0,01\); tổng \(0,86\); \(BS=0,86/5=\boxed{0,172}\).
24. **Thấp hơn tốt hơn**. Năm forecast là quá ít và có thể khác event type/horizon; không đủ chứng minh calibration.
25. Tỷ lệ observed \(42\%\) thấp hơn dải dự báo trung bình khoảng 70%, là dấu hiệu có thể **overconfident**. Cần số forecast, CI/bin size, event definition, horizon, population và cùng cách chấm.
26. Quyết định tốt/outcome xấu: pilot được randomize, guardrails rõ nhưng sự cố supply ngoài dự báo làm completions giảm. Quyết định yếu/outcome tốt: bỏ qua privacy gate nhưng tình cờ conversion tăng.
27. Sửa forecast sau outcome tạo hindsight bias, làm mất calibration và không audit được dự đoán tại thời điểm quyết định. Giữ bản cũ, tạo version mới nếu cần.
28. **Tiếp tục pilot giới hạn**, chưa scale rộng: point lift và net thuận lợi nhưng lower CI net còn âm; complaint uncertainty chưa loại trừ harm.
29. Ví dụ có **privacy incident nghiêm trọng** hoặc **complaints/partner harm vượt stop rule**; không chờ primary KPI.
30. Ví dụ: Finding: point lift +4pp nhưng lower net CI âm; Change: thêm CI-to-economics vào template; Owner: Analytics Lead; Due date: 15/03/2027; Verification: decision log kế tiếp có lower-bound net và break-even.
31. Population/volume, channel/partner mix, implementation fidelity, event lag/missingness, unit margin, cost, concurrent changes, seasonality.
32. Kiểm assignment/exposure, delivery logs, lỗi gửi, outage, contamination và khác biệt giữa assigned/exposed. Giữ ITT là primary; không chỉ chọn người được gửi thành công để báo effect.
33. Random assignment được thực hiện đúng, không contamination/interference đáng kể; ITT, sample, outcome window và variance phù hợp; missingness/attrition được kiểm và không làm hỏng inference.
34. Lesson ID, finding/evidence, change/action, owner, due date, status, verification artifact, verified_by và closed_at.
35. Bài đạt nếu nêu forecast +3pp/55% đạt break-even; outcome estimate +4pp, CI +0,93 đến +7,07, modeled net point +8m nhưng lower net khoảng −1,20m; complaint +0,20pp point và uncertainty; quyết định continue limited pilot, không scale rộng; follow-ups có owner Analytics/Finance/Trust/Data. **Không gọi +8m là realized profit.**


## 51. Checklist trước khi đóng một decision record

~~~text
A. CÂU HỎI VÀ QUYỀN QUYẾT ĐỊNH
[ ] Có decision ID, title, version, created_at và deadline.
[ ] Câu hỏi nêu rõ hành động, population, kỳ và lý do cần quyết định.
[ ] Có decision owner và approver.
[ ] Ghi đủ các option, gồm no-action và gather-more-information.
[ ] Ghi lý do loại các option không được chọn.

B. METRIC CONTRACT / EVIDENCE
[ ] Primary metric có numerator, denominator, unit và outcome window.
[ ] Randomization unit/analysis unit được phân biệt nếu có experiment.
[ ] Timezone, as-of, maturity, attribution và exclusion rule được khóa.
[ ] Source/query/version và evidence IDs có thể truy xuất.
[ ] Ghi missingness, data QA, limitations và causal status.
[ ] Tách fact, estimate, assumption, hypothesis, forecast và decision.
[ ] Không gọi descriptive before-after là causal impact.

C. PREDICTION / ECONOMICS / GUARDRAILS
[ ] Forecast event có định nghĩa và resolution date.
[ ] Probability/range được ghi trước outcome, không chỉnh lùi.
[ ] Planning range, CI, prediction interval và scenario được gọi đúng tên.
[ ] Expected benefit nối với incremental volume và contribution/cost.
[ ] Có break-even, uncertainty và downside nếu ảnh hưởng quyết định.
[ ] Ghi setup/run cost, capacity và opportunity cost.
[ ] Guardrails có threshold, owner, stop/rollback và escalation.
[ ] Privacy/safety/legal/partner obligations là hard gates.

D. DECISION / EXECUTION
[ ] Rationale nêu evidence, trade-off, assumptions và conditions.
[ ] Có what-would-change-our-mind trigger đo được.
[ ] Owner, deliverable, start/end, spend/effort cap được ghi.
[ ] Có implementation fidelity và treatment deviation tracking.
[ ] Không mở rộng chỉ vì một KPI point estimate tốt.
[ ] Không trì hoãn xử lý sự cố nghiêm trọng để chờ sample.

E. REVIEW / LEARNING
[ ] Outcome đã đủ mature và metric snapshot được freeze.
[ ] Forecast và actual được so cùng định nghĩa.
[ ] Review cả decision quality lẫn outcome quality.
[ ] Ghi uncertainty, variance bridge và external factors.
[ ] Không sửa forecast ban đầu sau outcome.
[ ] Causal claims phù hợp thiết kế và assumptions.
[ ] Brier/calibration chỉ tính trên forecast đã resolve và cohort phù hợp.
[ ] Lessons có finding, action, owner, due date và verification.
[ ] Record cũ được giữ; thay đổi tạo version/event mới.
[ ] Access, retention, PII và sensitive business data được kiểm.
[ ] Follow-up đã verified trước khi đóng lesson.
~~~

### Ba câu tự kiểm trước khi đóng review

1. **Nếu bỏ tên người đã quyết định, người khác có thể hiểu vì sao lựa chọn đó hợp lý với thông tin tại thời điểm ấy không?**
2. **Chúng ta có phân biệt được outcome đã quan sát, tác động nhân quả, dự báo và giả định kinh tế không?**
3. **Bài học đã tạo ra thay đổi có owner và cách xác minh, hay chỉ là một câu kết trong báo cáo?**

Nếu chưa trả lời được, hãy giữ review ở trạng thái **open** và ghi rõ phần bằng chứng còn thiếu. Không đóng hồ sơ chỉ để đạt tỷ lệ completion.

## 52. Kết luận: lưu lại lý do để lần sau quyết định tốt hơn

Một phân tích không hoàn tất khi slide được gửi đi hoặc một action được bật. Nó hoàn tất vòng học khi tổ chức có thể quay lại và trả lời: **đã biết gì, đã chọn gì, dự đoán gì, điều gì thực sự xảy ra, vì sao có sai lệch và lần tới cần thay đổi điều gì**.

Trong ca D-017, reminder tạo ITT completion lift point estimate **+4pp**, so với forecast trước pilot **+3pp**. Với 2.000 units treatment, point estimate tương ứng **80 incremental completions** và modeled net **+8m VND** theo margin 150k và cost 4m. Tuy nhiên khoảng 95% minh họa của lift là **+0,93pp đến +7,07pp**; khi chuyển sang economics với giả định cố định, lower bound của net vẫn khoảng **−1,20m**. Complaint rate tăng điểm ước lượng **+0,20pp**, dưới threshold +0,30pp, nhưng uncertainty chưa đủ để tuyên bố không có harm.

Vì vậy quyết định phù hợp là **tiếp tục pilot giới hạn, chưa scale rộng**, theo dõi complaints, kiểm cost/margin, xác minh implementation fidelity và chỉ mở rộng khi evidence, economics và guardrails đáp ứng tiêu chí đã chốt. Learning review phải ghi cả điều làm tốt (metric contract, ITT, break-even) và khoảng trống (uncertainty của net benefit, complaint sample, scale cost), rồi chuyển chúng thành việc có owner và ngày xác minh.

**Thông điệp cuối:** Decision log giữ nguyên bối cảnh và lý do tại thời điểm quyết định; learning review biến outcome thành thay đổi có thể kiểm chứng. Khi ghi cả điều đúng, điều sai, điều chưa biết và điều kiện đổi quyết định, mỗi phân tích tiếp theo có cơ hội bắt đầu từ bằng chứng tốt hơn thay vì lặp lại cùng một giả định.

