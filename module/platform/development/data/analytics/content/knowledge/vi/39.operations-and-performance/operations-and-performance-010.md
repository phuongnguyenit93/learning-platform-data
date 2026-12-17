# Kiểm tra đánh đổi giữa chi phí, tốc độ và chất lượng

Một đội hỗ trợ của ứng dụng kết nối khách thuê với chủ nhà muốn giải quyết yêu cầu nhanh hơn nhưng không được tăng chi phí vô hạn hay hy sinh chất lượng. Ba cách xử lý được đưa ra: **Tiết kiệm** (ít kiểm tra và xử lý thủ công), **Cân bằng** (xử lý và kiểm soát ở mức vừa đủ), **Ưu tiên nhanh** (phản hồi sớm, thêm bước xác minh và phí dịch vụ ưu tiên). **Chính sách nào đáng chọn?**

Trong bộ dữ liệu giả định, lead time trung bình ba nhóm là **59,33 giờ – 37 giờ – 20 giờ**. Chi phí xử lý và theo dõi chất lượng là **278.333 – 333.333 – 545.000 VND/yêu cầu**. Chính sách rẻ nhất có **50% yêu cầu mở lại trong 7 ngày**, hai chính sách còn lại chỉ **16,67%**. Chính sách nhanh nhất đắt hơn đáng kể nhưng không có tỷ lệ QA pass tốt hơn Cân bằng trong mẫu.

Bài **“Kiểm tra đánh đổi giữa chi phí, tốc độ và chất lượng”** thuộc chương **Vận hành và hiệu suất**, module **DATA_ANALYTICS**. Bài hướng dẫn chuyển câu hỏi kinh doanh thành phép phân tích Python có thể đối soát: định nghĩa grain, thời gian giải quyết và chờ, chi phí theo driver, SLA, QA và reopen theo kỳ theo dõi, so sánh Pareto và guardrails, độ bất định, tình huống chi phí tăng thêm và quyết định có căn cứ.

> **Dữ liệu, người dùng, phí và kết quả trong bài đều là giả định phục vụ học tập**, không phải kết quả vận hành thực. Có 18 yêu cầu, chia ba nhóm, mỗi nhóm ba case đơn giản và ba case phức tạp. Việc giữ cơ cấu khó/dễ giống nhau **không thay thế randomization hay nghiên cứu nhân quả**. Chi phí là phạm vi quản trị minh họa, không phải tổng chi phí kế toán. Các ô Python được cung cấp để tự thực hành; **lượt viết Markdown này không chạy Python/Gradle hoặc kiểm tra chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **throughput**, **lead time**, **cycle time**, **active handling time**, **prestart wait**, **internal wait** và tồn đọng WIP.
2. Đặt ranh giới một **logical case**, không đếm log retry hoặc reopen như case mới.
3. Tính chi phí **nhân công thực hành, kiểm tra QA, dịch vụ ưu tiên và xử lý sau mở lại**.
4. Phân biệt **chi phí/case hoàn tất**, **chi phí/case đạt SLA** và **marginal cost**.
5. Chốt SLA **≤48 giờ lịch**, QA pass và reopen trong bảy ngày cùng denominator.
6. Đo thời gian, chi phí, chất lượng ở **cùng population và horizon**.
7. Phát hiện trường hợp tăng throughput nhưng chất lượng xấu hoặc backlog vẫn cao.
8. Xử lý case chưa đủ bảy ngày theo dõi, event đến muộn và **right-censoring**.
9. Đối soát **lead = prestart wait + internal wait + active handling**.
10. Đối soát **total cost = labour + QA + expedite + remediation**.
11. Báo các thống kê **mean, median, p90** theo nhóm và độ khó.
12. Tính **tỷ lệ đạt SLA, QA pass, reopen**, cùng số case và khoảng bất định.
13. Đánh giá **ràng buộc guardrails** trước khi lựa chọn chính sách.
14. Xác định phương án bị trội hoặc không bị trội trên **biên Pareto**.
15. Tính **chi phí tăng thêm cho tốc độ cải thiện**, không nhầm elapsed hours với person-hours.
16. Phân biệt **CSAT của người phản hồi** với chất lượng của toàn population.
17. Viết sensitivity/scenario với cost assumptions và không nhận nhầm là causal effect.
18. Thiết kế pilot/thử nghiệm an toàn, kiểm soát mix và có guardrail chất lượng.

## 2. Hợp đồng số liệu và thời gian

### 2.1. Chọn cùng tập case và cửa sổ theo dõi

| Thuộc tính | Quy ước bài học | Hệ quả |
| --- | --- | --- |
| **Đơn vị phân tích** | Một yêu cầu logic `case_id` | 18 case, không phải 18 log |
| **Nhóm policy** | Tiết kiệm / Cân bằng / Ưu tiên nhanh | 6 case mỗi nhóm |
| **Case mix** | 3 simple +3 complex mỗi nhóm | Cân bằng một biến quan sát, chưa loại confounding |
| **Arrival window** | [02/11/2026 00:00, 09/11/2026 00:00) UTC | Mỗi nhóm có 6 arrivals |
| **Completion window** | [02/11/2026 00:00, 16/11/2026 00:00) UTC | Tất cả 18 case đã đóng lần đầu |
| **Quality as-of** | **20/11/2026 00:00 UTC**, exclusive | Mọi case có đủ ≥7 ngày theo dõi |
| **SLA** | Lead từ created tới first resolution ≤48 giờ | Giờ lịch 24/7, không phải giờ làm việc |
| **Quality audit** | Kết quả kiểm tra độc lập sau lần giải quyết đầu | QA pass ≠ không reopen |
| **Reopen** | Có mở lại trong 7×24 giờ kể từ first resolution | Chốt theo effective reopen time |
| **Chi phí nhân công** | 100.000 VND/active work hour | Không phải person-hour cost chuẩn cho mọi nhóm |
| **QA cost** | 20k / 50k / 80k VND/case theo nhóm | Chi phí xảy ra dù QA pass hay fail |
| **Expedite vendor fee** | 0 / 0 / 90k VND/case | Chỉ nhóm Ưu tiên nhanh |
| **Reopen remediation** | 150.000 VND/case reopen trong 7 ngày | Chi phí hậu quả sau first resolution |
| **Currency** | VND, giá trị số nguyên | Không trộn tiền tệ |
| **Ngoài phạm vi** | VAT, fixed overhead, loss-of-trust, refund phức tạp | Không gọi là full-company cost |

Bài sử dụng **effective event time UTC**. Nếu hệ thống có `ingested_at` khác `occurred_at`, phải dùng event time để đo nghiệp vụ, lưu ingestion time để xác định **watermark và backfill**. Việc khách tạo case cuối tuần có thể khiến lead calendar hours tăng dù đội không trực; muốn đánh giá business-hours SLA phải xây calendar riêng.

### 2.2. Tốc độ: lead, cycle, thời gian làm việc và chờ

Với case đã đóng lần đầu:

\[
\boxed{
Lead_i=Resolved_i-Created_i,\qquad
Cycle_i=Resolved_i-Started_i.
}
\]

\[
\boxed{
PrestartWait_i=Started_i-Created_i.
}
\]

Trong dữ liệu dựng, `ActiveHandling_i` lấy từ work log và không có các đoạn làm việc chồng lấp. Khi đó:

\[
\boxed{
InternalWait_i=Cycle_i-ActiveHandling_i.
}
\]

\[
\boxed{
Lead_i=PrestartWait_i+InternalWait_i+ActiveHandling_i.
}
\]

**Cycle time không phải active handling.** Nhân viên có thể thao tác hai giờ, chờ chủ nhà phản hồi một ngày rồi mới giải quyết. Nếu thực tế nhiều người cùng xử lý, **person-hours** có thể khác **elapsed active hours**; không trừ thời gian làm việc song song khỏi cycle theo cách gây giá trị âm.

Throughput là **số unique cases lần đầu được giải quyết trong cửa sổ**, chứ không phải số case mới đến hoặc số đoạn công việc. Với cửa sổ \([a,b)\):

\[
\boxed{
Throughput_{[a,b)}
=\#\{case_i:a\le first\_resolved_i<b\}.
}
\]

Nếu một case được mở lại, có thể tính **resolution episodes** theo một metric khác; trong bài, throughput một case được tính **một lần** tại first resolution và reopen dùng làm guardrail chất lượng.

### 2.3. Chất lượng: ít nhất hai chiều độc lập

**QA pass** là kết quả đánh giá theo tiêu chuẩn kiểm tra chất lượng sau first resolution. **Reopen trong 7 ngày** là một event mới xảy ra sau khi đã đóng. Hai kết quả **không bắt buộc đối nhau**: có thể QA pass nhưng khách vẫn mở lại do vấn đề phát sinh; có thể QA fail mà khách chưa mở lại.

Định nghĩa:

\[
\boxed{
QAPassRate
=\frac{\#\text{case có QA pass}}
{\#\text{case đã được đánh giá đủ điều kiện}}.
}
\]

\[
\boxed{
Reopen7dRate
=\frac{\#\text{case có reopen trong 7 ngày}}
{\#\text{case có đủ 7 ngày follow-up}}.
}
\]

Ở ví dụ, **cả 18 case được QA và đủ bảy ngày theo dõi**, nên mỗi nhóm dùng mẫu số **6** cho cả hai tỷ lệ. Khi production có case chưa đủ maturity hoặc QA chưa đánh giá, **không gán missing thành pass**.

### 2.4. Chi phí: một phạm vi tính minh bạch

\[
\boxed{
TotalCost_i=
100.000\times ActiveHours_i
+QAFee_i+ExpediteFee_i
+150.000\times ReopenFlag7d_i.
}
\]

**Remediation** được tính như chi phí hậu quả trong 7 ngày sau lần đóng đầu; **không cộng nó vào active handling của lần giải quyết đầu** khi đo initial lead/cycle. Trong dữ liệu thật có thể thiếu infrastructure, payroll fixed, training, chargeback, refund, lost revenue, insurance, vendor retainer hoặc chi phí phục vụ các case chưa hoàn tất. Vì vậy bài nói rõ **all-in within the chosen scope**, không phải đầy đủ mọi chi phí doanh nghiệp.

## 3. Dữ liệu giả định: ba chính sách, mỗi nhóm sáu case

Mỗi nhóm có sáu case được tạo lúc **09:00 UTC** liên tiếp các ngày **02, 03, 04, 05, 06 và 07/11/2026**. Ba case đầu được gắn `simple`, ba case sau `complex`. Thời điểm first resolved được tạo bằng **created + lead hours**. Case chậm nhất L06 hoàn tất ngày **11/11 09:00**, nên tất cả đều đã đủ bảy ngày hậu kiểm trước cutoff **20/11**.

| Policy | Case | Độ khó | Lead (h) | Chờ trước (h) | Active work (h) | QA pass | Reopen 7d | CSAT |
| --- | --- | --- | ---: | ---: | ---: | --- | --- | ---: |
| **Tiết kiệm** | L01 | Simple | 32 | 16 | 1 | Có | Không | 3 |
| Tiết kiệm | L02 | Simple | 36 | 20 | 1 | Có | Không | 4 |
| Tiết kiệm | L03 | Simple | 40 | 24 | 1 | Không | Có | — |
| Tiết kiệm | L04 | Complex | 72 | 36 | 2 | Không | Có | 2 |
| Tiết kiệm | L05 | Complex | 80 | 40 | 3 | Có | Có | 3 |
| Tiết kiệm | L06 | Complex | 96 | 48 | 3 | Không | Không | — |
| **Cân bằng** | B01 | Simple | 20 | 8 | 1,5 | Có | Không | 4 |
| Cân bằng | B02 | Simple | 24 | 10 | 1,5 | Có | Không | 5 |
| Cân bằng | B03 | Simple | 28 | 12 | 2 | Có | Không | 4 |
| Cân bằng | B04 | Complex | 44 | 16 | 3 | Không | Không | 4 |
| Cân bằng | B05 | Complex | 46 | 18 | 3,5 | Có | Không | 4 |
| Cân bằng | B06 | Complex | 60 | 24 | 4 | Có | Có | — |
| **Ưu tiên nhanh** | F01 | Simple | 8 | 2 | 2 | Có | Không | 5 |
| Ưu tiên nhanh | F02 | Simple | 12 | 3 | 2,5 | Có | Không | 4 |
| Ưu tiên nhanh | F03 | Simple | 16 | 4 | 3 | Có | Không | 5 |
| Ưu tiên nhanh | F04 | Complex | 20 | 5 | 4 | Không | Không | — |
| Ưu tiên nhanh | F05 | Complex | 24 | 6 | 4,5 | Có | Có | 4 |
| Ưu tiên nhanh | F06 | Complex | 40 | 10 | 5 | Có | Không | 5 |

**Chỉ có 4/6, 5/6 và 5/6 phản hồi CSAT** ở ba nhóm. Điểm trung bình responders là **3,0 / 4,2 / 4,6**; không kết luận nhóm nhanh tốt hơn mọi người dùng chỉ từ những ai chọn trả lời.

### 3.1. Đối soát thời gian

| Policy | Tổng lead (h) | Chờ trước (h) | Chờ nội bộ (h) | Active work (h) |
| --- | ---: | ---: | ---: | ---: |
| **Tiết kiệm** | **356** | **184** | **161** | **11** |
| **Cân bằng** | **222** | **88** | **118,5** | **15,5** |
| **Ưu tiên nhanh** | **120** | **30** | **69** | **21** |
| **Tổng** | **698** | **302** | **348,5** | **47,5** |

\[
\boxed{
698=302+348{,}5+47{,}5
\quad\text{giờ lead}.
}
\]

Với **Tiết kiệm**, phần lớn thời gian trong 356 giờ là **345 giờ chờ**, chỉ **11 giờ active work**. Phương án Ưu tiên nhanh có **21 giờ active work** nhưng tổng lead chỉ **120 giờ**. Đây là kết quả mô tả của giả định; **không suy tăng active work là nguyên nhân duy nhất** làm giảm wait nếu chưa kiểm tra các dependency và phân bổ case.

### 3.2. Đối soát chi phí theo từng nguồn

| Chi phí cho 6 case | Tiết kiệm | Cân bằng | Ưu tiên nhanh |
| --- | ---: | ---: | ---: |
| Labour: 100k VND/giờ | **1.100.000** | **1.550.000** | **2.100.000** |
| QA review | **120.000** | **300.000** | **480.000** |
| Vendor expedite | **0** | **0** | **540.000** |
| Remediation: 150k/reopen | **450.000** | **150.000** | **150.000** |
| **Tổng cost 7d** | **1.670.000** | **2.000.000** | **3.270.000** |
| **Cost per resolved case** | **≈278.333** | **≈333.333** | **545.000** |

Tổng ngân sách theo phạm vi này:

\[
\boxed{
6.940.000
=4.750.000\ (\text{labour})
+900.000\ (\text{QA})
+540.000\ (\text{expedite})
+750.000\ (\text{remediation}).
}
\]

**Không bỏ chi phí remediation** chỉ vì case đã bị đánh dấu resolved: chính chi phí sau closure là một hậu quả của chất lượng cần tính khi so chính sách.

## 4. Bảng so sánh tốc độ, chất lượng và chi phí

### 4.1. Tốc độ và SLA

| Metric | Tiết kiệm | Cân bằng | Ưu tiên nhanh |
| --- | ---: | ---: | ---: |
| **Số case hoàn tất** | 6 | 6 | 6 |
| **Mean lead time** | **59,33h** | **37h** | **20h** |
| **Median lead time** | **56h** | **36h** | **18h** |
| **P90 lead** (linear quantile) | **88h** | **53h** | **32h** |
| **Mean active handling** | **1,83h** | **2,58h** | **3,5h** |
| **Mean total waiting** | **57,5h** | **34,42h** | **16,5h** |
| **Số đạt SLA ≤48h** | **3/6** | **5/6** | **6/6** |
| **SLA pass rate** | **50%** | **83,33%** | **100%** |

P90 dùng **linear interpolation**: với sáu observations sorted, p90 ở chỉ số \(0{,}9(6-1)=4{,}5\), trung bình hai giá trị cuối. Những con số percentile từ sáu case rất nhạy với một outlier.

**Throughput của mỗi nhóm vẫn bằng 6 case trong cửa sổ 14 ngày** vì toàn bộ case đều hoàn tất trước ngày 16/11. **Lead time giảm không tự đồng nghĩa throughput sẽ tăng** trong cùng cửa sổ; tốc độ dài hạn còn phụ thuộc arrivals, scheduling, capacity và WIP.

### 4.2. Chất lượng có nhiều góc nhìn

| Metric | Tiết kiệm | Cân bằng | Ưu tiên nhanh |
| --- | ---: | ---: | ---: |
| **QA pass** | **3/6 =50%** | **5/6 =83,33%** | **5/6 =83,33%** |
| **Reopen trong 7 ngày** | **3/6 =50%** | **1/6 =16,67%** | **1/6 =16,67%** |
| **Không reopen trong 7 ngày** | 3/6 | 5/6 | 5/6 |
| **CSAT responses** | 4/6 | 5/6 | 5/6 |
| **CSAT mean của responders** | **3,0/5** | **4,2/5** | **4,6/5** |

**QA pass không có nghĩa chắc chắn không reopen.** L05 đã QA pass nhưng lại mở lại; B04 chưa đạt QA nhưng không reopen trong bảy ngày. Cần báo cả **QA sampling criteria**, **reopen reasons**, **serious incidents** và **customer complaint** thay vì tối ưu một proxy.

### 4.3. Cost per case đạt SLA không phải marginal cost

Nếu chia tổng chi phí 7 ngày cho số case đạt SLA:

\[
\begin{aligned}
CostPerSLAPass_{\mathrm{Lean}}
&=1.670.000/3\approx556.667,\\
CostPerSLAPass_{\mathrm{Balanced}}
&=2.000.000/5=400.000,\\
CostPerSLAPass_{\mathrm{Fast}}
&=3.270.000/6=545.000.
\end{aligned}
\]

Thước đo này có thể hỗ trợ ngân sách, nhưng **không phải “chi phí để biến một case fail thành pass”**, vì numerator là tổng chi phí phục vụ cả các case thất bại, không có counterfactual.

## 5. Quyết định theo guardrail và Pareto

### 5.1. Giả định ngưỡng được chốt trước khi xem bảng

Giả sử chủ vận hành đưa ra **bốn ngưỡng minh họa**: SLA pass **≥80%**, QA pass **≥80%**, reopen 7 ngày **≤20%** và cost/case **≤400.000 VND**.

| Policy | SLA≥80% | QA≥80% | Reopen≤20% | Cost≤400k | Đạt bốn ngưỡng **trên mẫu** |
| --- | --- | --- | --- | --- | --- |
| **Tiết kiệm** | Không | Không | Không | Có | **Không** |
| **Cân bằng** | Có | Có | Có | Có | **Có** |
| **Ưu tiên nhanh** | Có | Có | Có | Không | **Không** |

Trong ví dụ, **Cân bằng** là phương án **duy nhất đáp ứng bốn tiêu chí trên bộ số liệu dựng**, nhưng **không phải bằng chứng nó chắc chắn đáp ứng các ngưỡng trong hệ thống thật**. Sáu quan sát mỗi nhóm là rất ít; cần dữ liệu đủ lớn và monitoring trước khi rollout.

Các rủi ro an toàn nghiêm trọng cần đặt **hard gates** riêng; không hợp thức hóa một policy gây hại cao chỉ vì average QA đủ 80%.

### 5.2. Pareto: rẻ nhất và nhanh nhất không đồng thời đạt

Một lựa chọn \(A\) trội Pareto \(B\) nếu không kém B ở **mọi mục tiêu** và tốt hơn ở **ít nhất một mục tiêu**.

Trong không gian **minimize cost/case**, **minimize mean lead hours**, **maximize QA pass rate**:

- Tiết kiệm **rẻ nhất** nhưng **chậm và ít QA pass**.
- Cân bằng **đắt hơn** Tiết kiệm nhưng **nhanh hơn và nhiều QA pass hơn**.
- Ưu tiên nhanh **đắt hơn** Cân bằng, **QA pass bằng nhau** và **nhanh hơn**.

**Không có phương án nào trội Pareto hoàn toàn hai phương án còn lại**; cả ba thuộc tập không bị trội trong đúng ba phương án đang so. Một **Pareto frontier** chỉ nêu lựa chọn đánh đổi, **không tự thay thế ngưỡng ngân sách và chất lượng**.

### 5.3. Chi phí tăng thêm để rút ngắn thời gian

**Tiết kiệm → Cân bằng** (cùng sáu case trong mô hình):

\[
\boxed{
\Delta Cost=2.000.000-1.670.000=330.000,
}
\]

\[
\boxed{
\Delta LeadHours=356-222=134.
}
\]

Ratio \(330.000/134≈2.463\) VND cho một **case-hour lead giảm** chỉ là **so sánh mô tả**; không có nghĩa tiết kiệm 134 giờ lao động vì nhiều lead hours là thời gian chờ.

**Cân bằng → Ưu tiên nhanh**:

\[
\boxed{
\Delta Cost=3.270.000-2.000.000=1.270.000,
}
\]

\[
\boxed{
\Delta MeanLead=37-20=17h/case.
}
\]

Tổng lead giảm \(222-120=102\) case-hours. Chi phí trên một case-hour lead giảm:

\[
\frac{1.270.000}{102}\approx
\boxed{12.451\text{ VND/case-hour}}.
\]

Đây **không phải ROI** hay giá trị kinh tế đã tạo ra. Để tính giá trị của việc giảm 17 giờ cần đo **churn, refunds, penalty, CSAT, repeat booking, mức độ nghiêm trọng** và tác động tới case khác.

## 6. Điều kiện thống kê để không chọn sai

### 6.1. Mẫu nhỏ và khoảng tin cậy

Cân bằng có **5/6 =83,33%** SLA pass. Đây là point estimate, không chứng minh tỷ lệ thật **≥80%** với độ tin cậy cao. Khoảng tin cậy Wilson 95% cho 5/6 **xấp xỉ 43,6%–97,0%** nếu giả định các case độc lập với xác suất pass ổn định. Tương tự, 1/6 reopen quan sát không đảm bảo reopen thật ≤20%.

Cần báo cả **n**, số failures, confidence intervals, phân nhóm severity và dependence theo nhân viên/ca. Trong production, các case có thể chung host hoặc team, nên không độc lập như mô hình nhị thức.

### 6.2. Cân bằng theo độ khó không đồng nghĩa causal

Dù mỗi policy có ba simple và ba complex, vẫn có thể lệch theo người xử lý, giờ trong ngày, mức độ khẩn cấp, đối tác, loại booking, khách dễ liên hệ và lịch trực. Vì vậy **chênh giữa ba nhóm không phải ước lượng nhân quả**.

Nếu chính sách có thể thử nghiệm an toàn, lựa chọn thiết kế:

- **Randomize theo case, stratify theo severity** khi từng case có thể độc lập và không gây spillover.
- **Switchback/cluster randomization theo team/ca** nếu thay routing/queue ảnh hưởng tất cả case cùng ca.
- Chốt **eligible population, primary metric, guardrails, horizon và cách xử lý reopen** trước khi thử.
- Giám sát adverse outcomes, không thử cách giảm QA cho case nguy cơ cao khi không bảo đảm an toàn.
- Báo hiệu ứng và khoảng tin cậy, không chỉ so điểm trung bình.

Nếu không thể randomize, phân tích hồi cứu/diễn giải có thể giúp **đặt giả thuyết**, nhưng cần ghi confounding và không gọi difference observed là uplift causal.

### 6.3. Theo dõi reopen đủ 7 ngày và open cases

Để so reopen 7 ngày công bằng:

\[
\boxed{
resolved_i+7\times24h\le quality\_as\_of.
}
\]

**Một case đóng hôm qua chưa reopen không được tính là không reopen trong 7 ngày.** Case chưa đủ maturity cần nhãn `pending_followup`, theo dõi đủ thời gian hoặc sử dụng time-to-reopen với censoring phù hợp.

Tương tự, nếu một policy vẫn có case **chưa resolved**, chỉ tính mean lead của completed sẽ có **survivorship/selection bias**. Phải báo **WIP, open age, overdue SLA** và completion theo creation cohort đủ thời gian theo dõi. Bộ ví dụ không có open cases tại completion cutoff, nhưng production thường có.

### 6.4. CSAT có missing-not-at-random

Tiết kiệm có **4 phản hồi/6 case**, Cân bằng và Ưu tiên nhanh có **5/6**. Mean CSAT của responders có thể bị lệch nếu khách bức xúc phản hồi nhiều hơn hoặc khách hài lòng phản hồi nhiều hơn. Không gán nonresponders=0, cũng không tự xem là 5 sao; nên báo response rate, QA/reopen và đo thêm complaints/cancellation.

## 7. Thiết kế nguồn dữ liệu và kiểm soát chi phí

| Nguồn | Grain | Khóa gợi ý | Kiểm soát |
| --- | --- | --- | --- |
| `case_lifecycle` | Case hoặc resolution episode | `case_id, episode_id` | First/final resolution, reopen |
| `case_status_events` | Một transition | `status_event_id` | Retry, hiệu lực timestamp |
| `work_logs` | Một đoạn thao tác/nhân viên | `work_log_id` | Overlap, nhiều nhân viên, cost rate |
| `qa_reviews` | Một review | `review_id` | Sampling, reviewer blinded, effective result |
| `reopen_events` | Một lần mở lại | `reopen_event_id` | Dedupe, event time và reason |
| `cost_ledger` | Một chi phí / khoản phân bổ | `cost_event_id` | Trừ một lần, invoices vendor |
| `csat_responses` | Một phản hồi khách | `response_id` | Response rate, multi-response policy |
| `case_metrics_asof` | Case × snapshot | `case_id, as_of` | Same population, horizon và version |

**Join fanout nguy hiểm:** một case có ba work logs, hai QA events và hai cost lines, nếu join thẳng bằng `case_id` sẽ có \(3\times2\times2=12\) hàng, nhân tổng giờ và tiền. Đúng hơn cần **dedupe từng nguồn, aggregate theo case**, rồi join với `validate="one_to_one"` hoặc kiểm tra rõ cardinality.

**Phân biệt elapsed và person-hours:** một giờ hai người cùng làm là **hai person-hours**, nhưng chỉ **một giờ elapsed**; không dùng một số cho cả hai. Phí vendor theo ca cố định hoặc retainer cũng không nên tự gán 90k/case nếu hợp đồng thực tính khác.

**Không tự biến cost/case thành incremental cost:** chi phí trực ca, capacity, scheduling, vendor minimum commitments và work rework sau 7 ngày có thể làm marginal cost phi tuyến.

## 8. Thực hành Python: xây bảng trade-off

Các ô dưới đây dùng **Python 3, pandas, NumPy và matplotlib**, dữ liệu dựng ngay trong bài, không cần tệp ngoài. Chạy **theo thứ tự** khi thực hành; các assertions chưa được thực thi tại lượt soạn Markdown.

### Ô 1 — Khai báo kỳ quan sát và cost contract

~~~python
import math
import numpy as np
import pandas as pd

ARRIVAL_START = pd.Timestamp("2026-11-02T00:00:00Z")
ARRIVAL_END = pd.Timestamp("2026-11-09T00:00:00Z")
COMPLETION_END = pd.Timestamp("2026-11-16T00:00:00Z")
QUALITY_AS_OF = pd.Timestamp("2026-11-20T00:00:00Z")
FOLLOWUP_DAYS = 7
SLA_HOURS = 48.0
HOURLY_LABOUR_VND = 100_000
REOPEN_REMEDIATION_VND = 150_000
MODEL_VERSION = "ops_cost_speed_quality_case7d_v1"
POLICIES = ["Tiết kiệm", "Cân bằng", "Ưu tiên nhanh"]

assert ARRIVAL_START < ARRIVAL_END < COMPLETION_END
assert COMPLETION_END < QUALITY_AS_OF
assert SLA_HOURS == 48
assert QUALITY_AS_OF.tzinfo is not None
print(MODEL_VERSION, QUALITY_AS_OF)
~~~

### Ô 2 — Tạo bộ 18 case có lead, work, QA, reopen và CSAT

~~~python
# id, policy, difficulty, created day, lead hours,
# prestart wait hours, active work hours,
# QA pass, reopen within 7d, CSAT response (optional)
case_specs = [
    ("L01","Tiết kiệm","simple","2026-11-02",32,16,1.0,1,0,3),
    ("L02","Tiết kiệm","simple","2026-11-03",36,20,1.0,1,0,4),
    ("L03","Tiết kiệm","simple","2026-11-04",40,24,1.0,0,1,None),
    ("L04","Tiết kiệm","complex","2026-11-05",72,36,2.0,0,1,2),
    ("L05","Tiết kiệm","complex","2026-11-06",80,40,3.0,1,1,3),
    ("L06","Tiết kiệm","complex","2026-11-07",96,48,3.0,0,0,None),
    ("B01","Cân bằng","simple","2026-11-02",20,8,1.5,1,0,4),
    ("B02","Cân bằng","simple","2026-11-03",24,10,1.5,1,0,5),
    ("B03","Cân bằng","simple","2026-11-04",28,12,2.0,1,0,4),
    ("B04","Cân bằng","complex","2026-11-05",44,16,3.0,0,0,4),
    ("B05","Cân bằng","complex","2026-11-06",46,18,3.5,1,0,4),
    ("B06","Cân bằng","complex","2026-11-07",60,24,4.0,1,1,None),
    ("F01","Ưu tiên nhanh","simple","2026-11-02",8,2,2.0,1,0,5),
    ("F02","Ưu tiên nhanh","simple","2026-11-03",12,3,2.5,1,0,4),
    ("F03","Ưu tiên nhanh","simple","2026-11-04",16,4,3.0,1,0,5),
    ("F04","Ưu tiên nhanh","complex","2026-11-05",20,5,4.0,0,0,None),
    ("F05","Ưu tiên nhanh","complex","2026-11-06",24,6,4.5,1,1,4),
    ("F06","Ưu tiên nhanh","complex","2026-11-07",40,10,5.0,1,0,5),
]
cases = pd.DataFrame(case_specs, columns=[
    "case_id","policy","difficulty","created_date",
    "lead_h","prestart_h","active_work_h",
    "qa_pass","reopen_7d","csat_score",
])
cases["created_at_utc"] = pd.to_datetime(
    cases["created_date"] + "T09:00:00Z", utc=True
)
cases["started_at_utc"] = (
    cases["created_at_utc"]
    + pd.to_timedelta(cases["prestart_h"], unit="h")
)
cases["resolved_at_utc"] = (
    cases["created_at_utc"]
    + pd.to_timedelta(cases["lead_h"], unit="h")
)

assert len(cases) == 18
assert cases["case_id"].is_unique
assert cases.groupby("policy").size().reindex(
    POLICIES
).tolist() == [6,6,6]
assert cases.groupby(
    ["policy","difficulty"]
).size().eq(3).all()
assert cases["created_at_utc"].ge(ARRIVAL_START).all()
assert cases["created_at_utc"].lt(ARRIVAL_END).all()
assert cases["resolved_at_utc"].lt(COMPLETION_END).all()
print(cases[[
    "case_id","policy","difficulty","lead_h",
    "active_work_h","qa_pass","reopen_7d",
]].to_string(index=False))
~~~

### Ô 3 — Kiểm tra tính đủ bảy ngày hậu kiểm

~~~python
cases["qa_reviewed_at_utc"] = (
    cases["resolved_at_utc"]
    + pd.Timedelta(days=1)
)
cases["followup_mature_at_utc"] = (
    cases["resolved_at_utc"]
    + pd.Timedelta(days=FOLLOWUP_DAYS)
)
cases["quality_matured"] = (
    cases["followup_mature_at_utc"]
    <= QUALITY_AS_OF
)
cases["reopened_at_utc"] = pd.Series(
    pd.NaT, index=cases.index,
    dtype="datetime64[ns, UTC]",
)
reopened = cases["reopen_7d"].eq(1)
cases.loc[reopened,"reopened_at_utc"] = (
    cases.loc[reopened,"resolved_at_utc"]
    + pd.Timedelta(days=3)
)

assert cases["quality_matured"].all()
assert cases["qa_reviewed_at_utc"].lt(
    QUALITY_AS_OF
).all()
assert cases["reopened_at_utc"].notna().sum() == 5
assert (
    cases.loc[reopened,"reopened_at_utc"]
    > cases.loc[reopened,"resolved_at_utc"]
).all()
assert (
    cases.loc[reopened,"reopened_at_utc"]
    <= cases.loc[reopened,"followup_mature_at_utc"]
).all()
print("7d matured", cases["quality_matured"].sum())
~~~

Trong bài, giả định QA được thực hiện **sau một ngày**, reopen sau **ba ngày** đối với case có flag. Đó là cách dựng dữ liệu để học, **không phải quy tắc dùng để tạo reopen event từ QA fail** trong vận hành thật.

### Ô 4 — Đối soát lead, cycle, waiting và active work

~~~python
cases["measured_lead_h"] = (
    cases["resolved_at_utc"]
    - cases["created_at_utc"]
).dt.total_seconds() / 3600
cases["cycle_h"] = (
    cases["resolved_at_utc"]
    - cases["started_at_utc"]
).dt.total_seconds() / 3600
cases["internal_wait_h"] = (
    cases["cycle_h"] - cases["active_work_h"]
)
cases["total_wait_h"] = (
    cases["prestart_h"] + cases["internal_wait_h"]
)

np.testing.assert_allclose(
    cases["measured_lead_h"], cases["lead_h"]
)
np.testing.assert_allclose(
    cases["measured_lead_h"],
    cases["prestart_h"]
    + cases["internal_wait_h"]
    + cases["active_work_h"],
)
assert cases["internal_wait_h"].ge(0).all()
assert cases["measured_lead_h"].sum() == 698
assert cases["prestart_h"].sum() == 302
assert cases["internal_wait_h"].sum() == 348.5
assert cases["active_work_h"].sum() == 47.5
print(cases[[
    "case_id","measured_lead_h","cycle_h",
    "prestart_h","internal_wait_h","active_work_h",
]].to_string(index=False))
~~~

### Ô 5 — Chi phí theo driver: không bỏ remediation

~~~python
qa_fees = {
    "Tiết kiệm":20_000,
    "Cân bằng":50_000,
    "Ưu tiên nhanh":80_000,
}
expedite_fees = {
    "Tiết kiệm":0,
    "Cân bằng":0,
    "Ưu tiên nhanh":90_000,
}
cases["labour_cost_vnd"] = (
    cases["active_work_h"] * HOURLY_LABOUR_VND
).astype("int64")
cases["qa_review_cost_vnd"] = (
    cases["policy"].map(qa_fees).astype("int64")
)
cases["expedite_cost_vnd"] = (
    cases["policy"].map(expedite_fees).astype("int64")
)
cases["remediation_cost_vnd"] = (
    cases["reopen_7d"] * REOPEN_REMEDIATION_VND
).astype("int64")

cost_cols = [
    "labour_cost_vnd","qa_review_cost_vnd",
    "expedite_cost_vnd","remediation_cost_vnd",
]
cases["all_in_7d_cost_vnd"] = (
    cases[cost_cols].sum(axis=1)
)
assert cases["labour_cost_vnd"].sum() == 4_750_000
assert cases["qa_review_cost_vnd"].sum() == 900_000
assert cases["expedite_cost_vnd"].sum() == 540_000
assert cases["remediation_cost_vnd"].sum() == 750_000
assert cases["all_in_7d_cost_vnd"].sum() == 6_940_000
assert cases["all_in_7d_cost_vnd"].ge(0).all()
print(cases[[
    "case_id",*cost_cols,"all_in_7d_cost_vnd",
]].to_string(index=False))
~~~

### Ô 6 — Bảng speed và cost mỗi chính sách

~~~python
speed_cost = (
    cases.groupby("policy")
    .agg(
        n_cases=("case_id","nunique"),
        lead_total_h=("measured_lead_h","sum"),
        mean_lead_h=("measured_lead_h","mean"),
        median_lead_h=("measured_lead_h","median"),
        p90_lead_h=(
            "measured_lead_h",
            lambda s:s.quantile(
                0.90, interpolation="linear"
            ),
        ),
        active_work_h=("active_work_h","sum"),
        prestart_wait_h=("prestart_h","sum"),
        internal_wait_h=("internal_wait_h","sum"),
        total_wait_h=("total_wait_h","sum"),
        labour_cost_vnd=("labour_cost_vnd","sum"),
        qa_cost_vnd=("qa_review_cost_vnd","sum"),
        expedite_cost_vnd=("expedite_cost_vnd","sum"),
        remediation_cost_vnd=("remediation_cost_vnd","sum"),
        total_cost_vnd=("all_in_7d_cost_vnd","sum"),
    )
    .reindex(POLICIES)
)
speed_cost["cost_per_case_vnd"] = (
    speed_cost["total_cost_vnd"]
    / speed_cost["n_cases"]
)
assert speed_cost["n_cases"].tolist() == [6,6,6]
assert speed_cost["lead_total_h"].tolist() == [
    356,222,120
]
np.testing.assert_allclose(
    speed_cost["mean_lead_h"],
    [356/6,37,20],
)
assert speed_cost["median_lead_h"].tolist() == [
    56,36,18
]
assert speed_cost["p90_lead_h"].tolist() == [
    88,53,32
]
assert speed_cost["active_work_h"].tolist() == [
    11,15.5,21
]
assert speed_cost["total_cost_vnd"].tolist() == [
    1_670_000,2_000_000,3_270_000
]
np.testing.assert_allclose(
    speed_cost["cost_per_case_vnd"],
    [1_670_000/6,2_000_000/6,545_000],
)
print(speed_cost.round(2).to_string())
~~~

### Ô 7 — SLA, QA, reopen và CSAT với mẫu số thích hợp

~~~python
cases["met_sla_48h"] = (
    cases["measured_lead_h"].le(SLA_HOURS)
)
quality = (
    cases.groupby("policy")
    .agg(
        n_cases=("case_id","nunique"),
        n_sla_pass=("met_sla_48h","sum"),
        n_qa_pass=("qa_pass","sum"),
        n_reopen=("reopen_7d","sum"),
        n_csat_response=("csat_score","count"),
        mean_csat_responders=("csat_score","mean"),
    )
    .reindex(POLICIES)
)
quality["sla_rate"] = (
    quality["n_sla_pass"] / quality["n_cases"]
)
quality["qa_rate"] = (
    quality["n_qa_pass"] / quality["n_cases"]
)
quality["reopen_rate"] = (
    quality["n_reopen"] / quality["n_cases"]
)
quality["csat_response_rate"] = (
    quality["n_csat_response"] / quality["n_cases"]
)

assert quality["n_sla_pass"].tolist() == [3,5,6]
assert quality["n_qa_pass"].tolist() == [3,5,5]
assert quality["n_reopen"].tolist() == [3,1,1]
assert quality["n_csat_response"].tolist() == [4,5,5]
np.testing.assert_allclose(
    quality["mean_csat_responders"], [3,4.2,4.6]
)
np.testing.assert_allclose(
    quality["sla_rate"], [0.5,5/6,1]
)
np.testing.assert_allclose(
    quality["qa_rate"], [0.5,5/6,5/6]
)
np.testing.assert_allclose(
    quality["reopen_rate"], [0.5,1/6,1/6]
)
print(quality.round(4).to_string())
~~~

### Ô 8 — Throughput và arrivals có thể bằng nhau khi speed khác

~~~python
arrivals = (
    cases.loc[
        cases["created_at_utc"].ge(ARRIVAL_START)
        & cases["created_at_utc"].lt(ARRIVAL_END)
    ]
    .groupby("policy")["case_id"].nunique()
    .reindex(POLICIES, fill_value=0)
)
throughput = (
    cases.loc[
        cases["resolved_at_utc"].ge(ARRIVAL_START)
        & cases["resolved_at_utc"].lt(COMPLETION_END)
    ]
    .groupby("policy")["case_id"].nunique()
    .reindex(POLICIES, fill_value=0)
)

assert arrivals.tolist() == [6,6,6]
assert throughput.tolist() == [6,6,6]
np.testing.assert_allclose(
    throughput/14, [6/14,6/14,6/14]
)
assert throughput.sum() == 18
print(pd.DataFrame({
    "arrivals_7d":arrivals,
    "completed_14d":throughput,
    "completed_per_calendar_day":throughput/14,
}).to_string())
~~~

Vì **toàn bộ 18 case đều được đóng lần đầu trong cửa sổ 14 ngày**, throughput trên nhóm bằng nhau dù lead times rất khác. Muốn suy capacity dài hạn, cần arrival rates theo nhiều kỳ, WIP, staffing schedules và throughput khi volume thay đổi. 
### Ô 9 — Kết hợp cost/speed/quality, áp ràng buộc guardrails

~~~python
decision = speed_cost.join(
    quality[[
        "n_sla_pass","n_qa_pass","n_reopen",
        "n_csat_response","mean_csat_responders",
        "sla_rate","qa_rate","reopen_rate",
        "csat_response_rate",
    ]],
    how="inner",
    validate="one_to_one",
)
decision["gate_sla"] = decision["sla_rate"].ge(0.80)
decision["gate_qa"] = decision["qa_rate"].ge(0.80)
decision["gate_reopen"] = (
    decision["reopen_rate"].le(0.20)
)
decision["gate_cost"] = (
    decision["cost_per_case_vnd"].le(400_000)
)
gate_cols = [
    "gate_sla","gate_qa","gate_reopen","gate_cost"
]
decision["all_gates_met_in_sample"] = (
    decision[gate_cols].all(axis=1)
)

assert decision.index.tolist() == POLICIES
assert decision["gate_sla"].tolist() == [
    False,True,True
]
assert decision["gate_qa"].tolist() == [
    False,True,True
]
assert decision["gate_reopen"].tolist() == [
    False,True,True
]
assert decision["gate_cost"].tolist() == [
    True,True,False
]
assert decision["all_gates_met_in_sample"].tolist() == [
    False,True,False
]

print(decision[[
    "cost_per_case_vnd","mean_lead_h",
    "sla_rate","qa_rate","reopen_rate",
    "all_gates_met_in_sample",
]].round(4).to_string())
~~~

**Cân bằng đạt cả bốn ngưỡng trên mẫu dựng**. Đây là một **rule-based selection trong bộ dữ liệu**, không phải kết quả thử nghiệm chứng minh ngưỡng sẽ được duy trì với khách hàng thực; cần làm rõ ai phê duyệt các ngưỡng và ngày áp dụng.

### Ô 10 — Tìm các lựa chọn không bị trội Pareto

~~~python
def dominates(a, b):
    """Min cost, min lead, max QA. True nếu a trội b."""
    weakly_better = (
        a["cost_per_case_vnd"] <= b["cost_per_case_vnd"]
        and a["mean_lead_h"] <= b["mean_lead_h"]
        and a["qa_rate"] >= b["qa_rate"]
    )
    strictly_better = (
        a["cost_per_case_vnd"] < b["cost_per_case_vnd"]
        or a["mean_lead_h"] < b["mean_lead_h"]
        or a["qa_rate"] > b["qa_rate"]
    )
    return weakly_better and strictly_better

pareto = {}
for candidate in decision.index:
    is_dominated = any(
        dominates(
            decision.loc[other],
            decision.loc[candidate],
        )
        for other in decision.index
        if other != candidate
    )
    pareto[candidate] = not is_dominated

decision["pareto_non_dominated"] = (
    pd.Series(pareto)
)
assert decision["pareto_non_dominated"].tolist() == [
    True,True,True
]

# Bài không dùng Pareto để tự phá guardrails.
assert decision.loc[
    "Cân bằng","all_gates_met_in_sample"
]
assert decision["pareto_non_dominated"].all()

print(decision[[
    "cost_per_case_vnd","mean_lead_h","qa_rate",
    "pareto_non_dominated","all_gates_met_in_sample",
]].to_string())
~~~

Tập không bị trội Pareto có thể thay đổi khi thêm **outcomes hoặc policies**: ví dụ nếu có phương án mới **rẻ như Cân bằng, nhanh hơn và QA không thấp hơn**, nó có thể trội Cân bằng. Trọng số và điều kiện chọn cuối phải gắn giá trị kinh doanh, không suy từ tên policy.

### Ô 11 — Chi phí tăng thêm và giờ khách phải chờ giảm

~~~python
def adjacent_tradeoff(from_policy, to_policy):
    former = decision.loc[from_policy]
    latter = decision.loc[to_policy]
    extra_cost = (
        latter["total_cost_vnd"]
        - former["total_cost_vnd"]
    )
    saved_lead_case_hours = (
        former["lead_total_h"]
        - latter["lead_total_h"]
    )
    saved_mean_lead_hours = (
        former["mean_lead_h"]
        - latter["mean_lead_h"]
    )
    return {
        "from":from_policy,
        "to":to_policy,
        "extra_cost_vnd":extra_cost,
        "saved_case_hours_of_lead":
            saved_lead_case_hours,
        "saved_mean_lead_h":
            saved_mean_lead_hours,
        "vnd_per_case_hour_lead_reduced":
            extra_cost / saved_lead_case_hours,
    }

lean_to_balanced = adjacent_tradeoff(
    "Tiết kiệm","Cân bằng"
)
balanced_to_fast = adjacent_tradeoff(
    "Cân bằng","Ưu tiên nhanh"
)

assert lean_to_balanced["extra_cost_vnd"] == 330_000
assert lean_to_balanced[
    "saved_case_hours_of_lead"
] == 134
assert np.isclose(
    lean_to_balanced[
        "vnd_per_case_hour_lead_reduced"
    ], 330_000/134,
)
assert balanced_to_fast["extra_cost_vnd"] == 1_270_000
assert balanced_to_fast[
    "saved_case_hours_of_lead"
] == 102
assert balanced_to_fast[
    "saved_mean_lead_h"
] == 17
assert np.isclose(
    balanced_to_fast[
        "vnd_per_case_hour_lead_reduced"
    ], 1_270_000/102,
)

print(pd.DataFrame([
    lean_to_balanced,balanced_to_fast
]).round(2).to_string(index=False))
~~~

**Case-hours elapsed lead giảm** không phải **person-hours tiết kiệm**. Trong bảng, nhóm nhanh dùng **nhiều active work hours hơn**, vì vậy không thể nói nó giảm chi phí lao động; tác động kinh tế của rút ngắn chờ phải được định giá từ SLA penalties, refunds, retention hoặc lợi ích khác nếu có bằng chứng.

### Ô 12 — Wilson confidence interval cho SLA/QA/reopen rate

~~~python
def wilson_interval(k, n, z=1.96):
    if n <= 0:
        return (float("nan"),float("nan"))
    p = k/n
    z2 = z*z
    denom = 1 + z2/n
    center = (p + z2/(2*n)) / denom
    spread = (
        z / denom
        * math.sqrt(
            p*(1-p)/n + z2/(4*n*n)
        )
    )
    return (max(0,center-spread),
            min(1,center+spread))

wilson_rows = []
for policy in POLICIES:
    row = quality.loc[policy]
    n = int(row["n_cases"])
    for metric,success_col in [
        ("sla_pass","n_sla_pass"),
        ("qa_pass","n_qa_pass"),
        ("reopen_7d","n_reopen"),
    ]:
        k = int(row[success_col])
        lower,upper = wilson_interval(k,n)
        wilson_rows.append({
            "policy":policy,
            "metric":metric,
            "k":k,"n":n,
            "point_estimate":k/n,
            "ci_low_95":lower,
            "ci_high_95":upper,
        })

uncertainty = pd.DataFrame(wilson_rows)
balanced_sla = uncertainty.loc[
    uncertainty["policy"].eq("Cân bằng")
    & uncertainty["metric"].eq("sla_pass")
].iloc[0]

assert len(uncertainty) == 9
assert balanced_sla["k"] == 5
assert balanced_sla["n"] == 6
assert np.isclose(
    balanced_sla["point_estimate"], 5/6
)
assert 0.43 < balanced_sla["ci_low_95"] < 0.45
assert 0.96 < balanced_sla["ci_high_95"] < 0.98
assert uncertainty["ci_low_95"].le(
    uncertainty["point_estimate"]
).all()
assert uncertainty["ci_high_95"].ge(
    uncertainty["point_estimate"]
).all()

print(uncertainty.round(4).to_string(index=False))
~~~

Khoảng Wilson 95% minh họa **bất định lấy mẫu** nếu các case độc lập nhị thức với xác suất ổn định; điều kiện này có thể không đúng khi các yêu cầu chung nhân viên, host hoặc ca. **5/6 pass** không đủ để tự chứng nhận SLA true rate ≥80%; nếu muốn formal noninferiority cần thiết kế và cỡ mẫu được tính trước.

### Ô 13 — Theo dõi 7 ngày chưa đủ làm reopen rate bị đẹp giả

~~~python
EARLY_AS_OF = pd.Timestamp(
    "2026-11-14T00:00:00Z"
)
early_quality = cases.copy()
early_quality["matured_7d_asof"] = (
    early_quality["followup_mature_at_utc"]
    <= EARLY_AS_OF
)
early_quality["observed_reopen_asof"] = (
    early_quality["reopened_at_utc"].notna()
    & early_quality["reopened_at_utc"].lt(
        EARLY_AS_OF
    )
)

early_summary = (
    early_quality.groupby("policy")
    .agg(
        all_cases=("case_id","nunique"),
        matured_cases=("matured_7d_asof","sum"),
    )
    .reindex(POLICIES)
)

# Only reopened among matured cases are in denominator.
early_matured = early_quality.loc[
    early_quality["matured_7d_asof"]
]
reopens_matured = (
    early_matured.groupby("policy")[
        "observed_reopen_asof"
    ]
    .sum()
    .reindex(POLICIES,fill_value=0)
)
early_summary["reopens_in_matured"] = reopens_matured
early_summary["reopen_rate_matured"] = (
    early_summary["reopens_in_matured"]
    / early_summary["matured_cases"]
)

assert early_summary["all_cases"].tolist() == [6,6,6]
assert early_summary["matured_cases"].tolist() == [
    3,3,4
]
assert early_summary["reopens_in_matured"].tolist() == [
    1,0,0
]
np.testing.assert_allclose(
    early_summary["reopen_rate_matured"],
    [1/3,0,0],
)
assert cases["quality_matured"].sum() == 18
print(early_summary.to_string())
~~~

Ngày **14/11**, mới có **3, 3 và 4 case** đủ follow-up 7 ngày trong ba nhóm. Tỷ lệ 0/3 hoặc 0/4 khi ấy **không chứng minh policy không gây reopen**. Bộ case đủ maturity có thể khác case chưa đủ maturity theo độ khó và thời điểm resolution, nên thậm chí rate trên những case mature sớm cũng dễ lệch. Đến snapshot 20/11, cả 18 case đã mature nên dùng cùng scope trong bảng chính.

### Ô 14 — Phân tích riêng simple và complex, tránh Simpson's paradox

~~~python
severity_view = (
    cases.groupby(["policy","difficulty"])
    .agg(
        n_cases=("case_id","nunique"),
        mean_lead_h=("measured_lead_h","mean"),
        qa_pass_rate=("qa_pass","mean"),
        reopen_rate=("reopen_7d","mean"),
        total_cost_vnd=("all_in_7d_cost_vnd","sum"),
    )
    .sort_index()
)
severity_view["cost_per_case_vnd"] = (
    severity_view["total_cost_vnd"]
    / severity_view["n_cases"]
)

assert severity_view.loc[
    ("Tiết kiệm","simple"),"n_cases"
] == 3
assert severity_view.loc[
    ("Tiết kiệm","complex"),"n_cases"
] == 3
assert np.isclose(
    severity_view.loc[
        ("Tiết kiệm","simple"),"mean_lead_h"
    ], 36,
)
assert np.isclose(
    severity_view.loc[
        ("Tiết kiệm","complex"),"mean_lead_h"
    ], 248/3,
)
assert np.isclose(
    severity_view.loc[
        ("Cân bằng","simple"),"mean_lead_h"
    ], 24,
)
assert np.isclose(
    severity_view.loc[
        ("Cân bằng","complex"),"mean_lead_h"
    ], 50,
)
assert np.isclose(
    severity_view.loc[
        ("Ưu tiên nhanh","simple"),"mean_lead_h"
    ], 12,
)
assert np.isclose(
    severity_view.loc[
        ("Ưu tiên nhanh","complex"),"mean_lead_h"
    ], 28,
)

print(severity_view.round(3).to_string())
~~~

Nhờ tỷ lệ **3/6 simple và 3/6 complex** đồng đều, *mix* hai cấp độ không làm méo so sánh tổng trong bộ dữ liệu dựng. Nhưng trong mỗi nhãn **complex** vẫn có thể có case rất khác nhau; khi production phát hiện một nhóm nhiều high-severity hoặc khách phản hồi chậm hơn, so group mean mà không điều chỉnh sẽ sai.

### Ô 15 — Độ nhạy chi phí khi hậu quả reopen đắt hơn

~~~python
def scenario_cost(reopen_cost_vnd, labour_rate_vnd=100_000,
                  extra_fast_vendor_vnd=0):
    scenario = cases.copy()
    scenario["scenario_cost_vnd"] = (
        scenario["active_work_h"] * labour_rate_vnd
        + scenario["qa_review_cost_vnd"]
        + scenario["expedite_cost_vnd"]
        + scenario["reopen_7d"] * reopen_cost_vnd
        + np.where(
            scenario["policy"].eq("Ưu tiên nhanh"),
            extra_fast_vendor_vnd,0
        )
    )
    result = (
        scenario.groupby("policy")["scenario_cost_vnd"]
        .sum().reindex(POLICIES)
    )
    return result

base_scenario = scenario_cost(150_000)
double_reopen_cost = scenario_cost(300_000)
higher_vendor_fee = scenario_cost(
    150_000,extra_fast_vendor_vnd=60_000
)
higher_labour_rate = scenario_cost(
    150_000,labour_rate_vnd=150_000
)

assert base_scenario.tolist() == [
    1_670_000,2_000_000,3_270_000
]
assert double_reopen_cost.tolist() == [
    2_120_000,2_150_000,3_420_000
]
assert higher_vendor_fee.tolist() == [
    1_670_000,2_000_000,3_630_000
]
assert higher_labour_rate.tolist() == [
    2_220_000,2_775_000,4_320_000
]

print(pd.DataFrame({
    "base":base_scenario,
    "reopen_cost_300k":double_reopen_cost,
    "fast_vendor_plus_60k":higher_vendor_fee,
    "labour_150k_per_hour":higher_labour_rate,
}).to_string())
~~~

**Sensitivity không phải causal forecast**: tăng remediation cost giả định chỉ thay giá, chưa thay số reopen. Trong thực tế, nếu quality gates thay đổi, số reopen và staffing có thể đổi; cost variation còn phụ thuộc mix. Dùng kịch bản để xác định điều gì cần xác minh trước khi đưa chính sách vào hoạt động.

### Ô 16 — Join fanout và case-level cost ledger

~~~python
# Một case có bốn dòng cost. Nếu join 1:N rồi
# SUM lead_h sẽ nhân duration lên bốn lần.
cost_events = cases[[
    "case_id",*cost_cols
]].melt(
    id_vars="case_id",
    value_vars=cost_cols,
    var_name="cost_category",
    value_name="cost_vnd",
)
case_duration = cases[[
    "case_id","measured_lead_h"
]]
joined_events = case_duration.merge(
    cost_events,on="case_id",
    how="left",validate="one_to_many"
)

wrong_lead_hours = float(
    joined_events["measured_lead_h"].sum()
)
correct_lead_hours = float(
    case_duration["measured_lead_h"].sum()
)
correct_cost = int(
    cost_events["cost_vnd"].sum()
)

assert len(cost_events) == 72  # 18 case × 4 cost categories
assert len(joined_events) == 72
assert wrong_lead_hours == 2792
assert correct_lead_hours == 698
assert correct_cost == 6_940_000

# Đúng: aggregate cost về 1 row/case trước khi join
cost_per_case = (
    cost_events.groupby("case_id")["cost_vnd"]
    .sum().rename("cost_from_ledger")
)
safe_join = case_duration.merge(
    cost_per_case,on="case_id",
    validate="one_to_one"
)
assert len(safe_join) == 18
assert safe_join["cost_from_ledger"].sum() == 6_940_000
assert safe_join["measured_lead_h"].sum() == 698

print({
    "wrong_lead_after_fanout":wrong_lead_hours,
    "correct_lead":correct_lead_hours,
    "reconciled_cost":correct_cost,
})
~~~

**Không dùng `SUM(DISTINCT lead_h)` để chữa fanout**: hai case khác nhau hoàn toàn có thể có cùng lead duration, và DISTINCT sẽ xóa những quan sát hợp lệ. Sửa đúng là **đưa từng nguồn về cùng grain** trước khi join.

### Ô 17 — Log reopen retry và chi phí remediation bị tính trùng

~~~python
reopen_events = cases.loc[
    cases["reopened_at_utc"].notna(),
    ["case_id","reopened_at_utc"],
].copy()
reopen_events["logical_reopen_id"] = (
    "REOPEN-" + reopen_events["case_id"]
)

retry_l04 = reopen_events.loc[
    reopen_events["case_id"].eq("L04")
].copy()

raw_reopen_logs = pd.concat(
    [reopen_events,retry_l04],
    ignore_index=True
)
canonical_reopens = (
    raw_reopen_logs.sort_values(
        ["reopened_at_utc","logical_reopen_id"]
    )
    .drop_duplicates("logical_reopen_id",keep="first")
)

wrong_rework_cost = (
    len(raw_reopen_logs) * REOPEN_REMEDIATION_VND
)
correct_rework_cost = (
    len(canonical_reopens) * REOPEN_REMEDIATION_VND
)

assert len(reopen_events) == 5
assert len(raw_reopen_logs) == 6
assert len(canonical_reopens) == 5
assert wrong_rework_cost == 900_000
assert correct_rework_cost == 750_000
assert wrong_rework_cost - correct_rework_cost == 150_000

print({
    "raw_reopen_log_rows":len(raw_reopen_logs),
    "canonical_reopen_events":len(canonical_reopens),
    "incorrect_rework_cost":wrong_rework_cost,
    "correct_rework_cost":correct_rework_cost,
})
~~~

Một **reopen event retry** không phải một lỗi chất lượng thứ hai. Nếu cùng case có hai reopen **hợp lệ** trong bảy ngày, phải phân biệt **count case reopened** (mẫu số case) với **number of reopen events** và chi phí xử lý thực; không dedupe nhầm hai event khác nhau chỉ vì cùng `case_id`.

### Ô 18 — Biểu đồ Pareto và bảng bàn giao quyết định

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9,5))
for policy in POLICIES:
    r = decision.loc[policy]
    ax.scatter(
        r["mean_lead_h"],
        r["cost_per_case_vnd"]/1_000,
        s=100 + 200*r["qa_rate"],
    )
    ax.annotate(
        policy,
        (
            r["mean_lead_h"],
            r["cost_per_case_vnd"]/1_000,
        ),
        xytext=(6,6),
        textcoords="offset points",
    )
ax.set(
    xlabel="Mean lead time (giờ, nhỏ hơn tốt hơn)",
    ylabel="Cost per case (nghìn VND, nhỏ hơn tốt hơn)",
    title="Trade-off policy — diện tích điểm tỷ lệ QA pass",
)
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "metric_version":MODEL_VERSION,
    "arrival_window_start_utc":str(ARRIVAL_START),
    "arrival_window_end_exclusive_utc":str(ARRIVAL_END),
    "completion_window_end_exclusive_utc":str(COMPLETION_END),
    "quality_as_of_exclusive_utc":str(QUALITY_AS_OF),
    "sla_calendar_hours":SLA_HOURS,
    "quality_followup_days":FOLLOWUP_DAYS,
    "n_cases_total":len(cases),
    "n_cases_lean":int(quality.loc["Tiết kiệm","n_cases"]),
    "n_cases_balanced":int(quality.loc["Cân bằng","n_cases"]),
    "n_cases_fast":int(quality.loc["Ưu tiên nhanh","n_cases"]),
    "cost_lean_vnd":int(
        decision.loc["Tiết kiệm","total_cost_vnd"]
    ),
    "cost_balanced_vnd":int(
        decision.loc["Cân bằng","total_cost_vnd"]
    ),
    "cost_fast_vnd":int(
        decision.loc["Ưu tiên nhanh","total_cost_vnd"]
    ),
    "mean_lead_lean_h":float(
        decision.loc["Tiết kiệm","mean_lead_h"]
    ),
    "mean_lead_balanced_h":float(
        decision.loc["Cân bằng","mean_lead_h"]
    ),
    "mean_lead_fast_h":float(
        decision.loc["Ưu tiên nhanh","mean_lead_h"]
    ),
    "sla_lean":float(
        decision.loc["Tiết kiệm","sla_rate"]
    ),
    "sla_balanced":float(
        decision.loc["Cân bằng","sla_rate"]
    ),
    "sla_fast":float(
        decision.loc["Ưu tiên nhanh","sla_rate"]
    ),
    "qa_lean":float(
        decision.loc["Tiết kiệm","qa_rate"]
    ),
    "qa_balanced":float(
        decision.loc["Cân bằng","qa_rate"]
    ),
    "qa_fast":float(
        decision.loc["Ưu tiên nhanh","qa_rate"]
    ),
    "reopen_lean":float(
        decision.loc["Tiết kiệm","reopen_rate"]
    ),
    "reopen_balanced":float(
        decision.loc["Cân bằng","reopen_rate"]
    ),
    "reopen_fast":float(
        decision.loc["Ưu tiên nhanh","reopen_rate"]
    ),
    "total_cost_vnd":int(
        cases["all_in_7d_cost_vnd"].sum()
    ),
    "total_lead_case_hours":float(
        cases["measured_lead_h"].sum()
    ),
    "total_active_work_hours":float(
        cases["active_work_h"].sum()
    ),
    "eligible_policy_in_sample":"Cân bằng",
    "causal_inference_note":
        "synthetic, not randomized, no causal impact claim",
    "data_limitation_note":
        "n=6/arm, 7d followup, no severe incident modelling",
}])

assert handoff.shape == (1,32)
assert handoff.loc[0,"n_cases_total"] == 18
assert handoff.loc[0,"cost_lean_vnd"] == 1_670_000
assert handoff.loc[0,"cost_balanced_vnd"] == 2_000_000
assert handoff.loc[0,"cost_fast_vnd"] == 3_270_000
assert handoff.loc[0,"total_cost_vnd"] == 6_940_000
assert handoff.loc[0,"total_lead_case_hours"] == 698
assert handoff.loc[0,"total_active_work_hours"] == 47.5
assert handoff.loc[0,"eligible_policy_in_sample"] == (
    "Cân bằng"
)
print(handoff.to_string(index=False))
~~~

Bảng bàn giao này dành cho **bài tập**, không phải xác nhận triển khai thực. Khi production cần thêm policy eligibility, randomization cluster, issue severity, business-hours timezone, cost/rate owner, liability/incident categories, CSAT missingness, QA reviewer, reopen/duplicate handling, consent/privacy, snapshot watermark, as-of/version và ngày phê duyệt guardrails.
## 9. Bàn sâu về ba đánh đổi

### 9.1. Tiết kiệm xử lý rẻ có thật sự tiết kiệm?

Ở lớp chi phí **trước remediation**, Tiết kiệm mất **1,22 triệu VND** cho sáu case, thấp hơn Cân bằng (**1,85 triệu**) và Ưu tiên nhanh (**3,12 triệu**). Nhưng **sau chi phí reopen 7 ngày**, Tiết kiệm tăng lên **1,67 triệu**, vì phải xử lý lại ba yêu cầu; Cân bằng lên **2,00 triệu** và Ưu tiên nhanh lên **3,27 triệu**.

| Policy | Cost trước remediation | Remediation | Total |
| --- | ---: | ---: | ---: |
| Tiết kiệm | 1.220.000 | **450.000** | **1.670.000** |
| Cân bằng | 1.850.000 | **150.000** | **2.000.000** |
| Ưu tiên nhanh | 3.120.000 | **150.000** | **3.270.000** |

Nếu chi phí mở lại thực tế cao hơn do compensation, mất niềm tin hoặc chủ nhà phải hỗ trợ nhiều lần, khoảng cách chi phí giữa các policy sẽ thay đổi; kịch bản ở Ô 15 thử tăng **150.000 →300.000 VND/reopen**. Tuy nhiên, **không thể chỉ nhân chi phí 7 ngày để suy lifetime cost** nếu còn reopen/complaint sau tuần đầu.

Một tổ chức chọn Tiết kiệm khi mục tiêu chỉ là giảm chi phí xử lý đầu tiên rất dễ **chuyển chi phí sang khách hàng hoặc đội xử lý sau**. Vì vậy cần metric **cost-to-serve đủ vòng đời** hoặc ít nhất cửa sổ chất lượng được thống nhất.

### 9.2. Ưu tiên nhanh đem lại thêm điều gì so Cân bằng?

Cả hai nhóm đều có **5/6 QA pass** và **1/6 reopen**. Ưu tiên nhanh:

- giảm mean lead từ **37 giờ xuống 20 giờ**, tức **17 giờ/case**;
- giảm p90 từ **53 giờ xuống 32 giờ**;
- tăng SLA pass từ **5/6 lên 6/6**;
- nâng cost từ **333.333 lên 545.000 VND/case**.

Nếu các case là sự cố nghiêm trọng có phạt SLA hoặc rủi ro tài chính cao, tăng thêm khoảng **211.667 VND/case** có thể đáng cân nhắc. Nếu là những tác vụ thông thường không có giá trị tăng thêm rõ ràng từ 17 giờ rút ngắn, phương án nhanh hơn có thể **không xứng đáng với chi phí**. **Không gán một định giá tiền cụ thể cho tốc độ khi chưa có dữ liệu**.

### 9.3. Vì sao vẫn cần chỉ số năng lực?

Ba nhóm đều có throughput **6 case/14 ngày**, nhưng chỉ số này không nói nếu arrivals tăng gấp đôi thì phương án nào duy trì backlog thấp nhất. Nhóm Ưu tiên nhanh dùng **21 giờ thao tác** so Cân bằng **15,5 giờ** và Tiết kiệm **11 giờ**, nên **năng lực cần giờ công/ca trực** có thể tạo đánh đổi khác dưới tải cao.

Nếu lượng đến vượt mức đội xử lý được, ưu tiên fast-track một số case có thể **đẩy case thường vào queue lâu hơn**. Cần theo dõi **WIP, tuổi của case đang mở, idle capacity, staffing hours, arrival variability, escalation và fairness** trước khi mở rộng. Tránh lấy **completed-only lead time** để khen nhóm có thói quen đóng case dễ nhưng để case khó mở lâu.

### 9.4. Không dùng “điểm tổng hợp” che mất guardrail

Một bảng điểm kiểu:

\[
Score=-\alpha\,Cost-\beta\,Lead
+\gamma\,QA-\delta\,Reopen
\]

đòi hỏi quy đổi đơn vị và trọng số \(\alpha,\beta,\gamma,\delta\) có cơ sở. Nếu chọn trọng số sau khi xem policy nào thắng, rất dễ làm thành **metric shopping**. Hơn nữa, **an toàn, chất lượng pháp lý, bảo mật, quyền khách hàng** thường không nên đánh đổi vô hạn bằng giảm vài nghìn đồng; chúng cần **hard constraints**.

Quy trình an toàn hơn là:

1. Định nghĩa **nhóm case đủ điều kiện áp dụng** và ranh giới an toàn.
2. Chốt **ngưỡng chất lượng tối thiểu và ngân sách**, cùng horizon đo.
3. Loại policy **không đạt hard guardrails trên bằng chứng đủ tin cậy**.
4. So **Pareto/cost-effectiveness** giữa các policy còn lại.
5. Chạy pilot/experiment nếu cần suy **incremental impact**.
6. Theo dõi hậu rollout và có rollback triggers.

## 10. Đánh giá kết quả dưới bất định

### 10.1. Khoảng tin cậy không phải một điều kiện bất biến của case

Tại nhóm Cân bằng:

\[
\widehat p_{SLA}=\frac{5}{6}=83{,}33\%.
\]

Với công thức Wilson 95% cho \(k\) successes trên \(n\) thử nhị thức độc lập:

\[
\widehat p=\frac{k}{n},\qquad
D=1+\frac{z^2}{n},\qquad
z\approx1{,}96.
\]

\[
\boxed{
CI_{\mathrm{Wilson}}
=
\frac{\widehat p+\frac{z^2}{2n}
\ \pm\
z\sqrt{
\frac{\widehat p(1-\widehat p)}{n}
+\frac{z^2}{4n^2}
}}
{D}.
}
\]

Khi \(k=5,n=6\), khoảng khoảng **43,6%–97,0%**. Độ rộng cho thấy không thể chỉ vì tỷ lệ điểm **83,33%** vượt ngưỡng **80%** mà tuyên bố sẽ duy trì SLA đạt chuẩn với xác suất cao.

Tương tự, reopen **1/6=16,67%** có khoảng bất định rất rộng. Khi thiết kế thử nghiệm thật, phải chỉ rõ **primary outcome**, mức tăng/giảm quan trọng tối thiểu, phương pháp phân tích, confidence level, số case và ảnh hưởng clustering.

### 10.2. Không hoàn thành theo dõi 7 ngày là một dạng censoring

Tại snapshot **14/11**, chỉ có:

| Policy | Case đã đủ 7 ngày follow-up | Số reopen trong những case đủ tuổi |
| --- | ---: | ---: |
| Tiết kiệm | **3/6** | **1** |
| Cân bằng | **3/6** | **0** |
| Ưu tiên nhanh | **4/6** | **0** |

Nếu báo “Cân bằng và Ưu tiên nhanh **0% reopen**” ngay ngày 14/11, người đọc có thể hiểu sai rằng tất cả sáu case mỗi nhóm đã qua cửa sổ bảy ngày. **Không được biến “chưa có evidence về reopen” thành “đã xác nhận không reopen”**.

Trong production có thể áp dụng cohort đủ maturity, dự báo tạm thời kèm uncertainty, hoặc time-to-reopen/survival analysis khi cần. Nếu end-of-month report gần deadline, phải gắn nhãn **provisional** và restate sau ngày maturity.

### 10.3. Các metric chất lượng có thể chịu nhiễu riêng

**QA pass** có thể khác nhau giữa reviewers do rubric không rõ hoặc biết case thuộc nhóm nào. **Reopen** bị ảnh hưởng bởi mức độ dễ liên hệ với support và thói quen khách hàng. **CSAT** phụ thuộc người quyết định phản hồi, ngôn ngữ survey và thời điểm hỏi. **SLA** có thể bị thao túng nếu agent được đổi effective start hoặc pause clock tùy ý.

Không nên xem ba biến “QA, reopen, CSAT” là ba phép đo hoàn toàn độc lập rồi cộng điểm đơn giản. Hãy bổ sung kiểm tra **inter-rater agreement**, tỷ lệ survey responses, complaint severity và cửa sổ đủ theo dõi.

### 10.4. Đổi population làm đảo thứ hạng

Trong bộ ví dụ, cả ba nhóm đều có **3 simple +3 complex**. Nhưng một tuần khác, nhóm Tiết kiệm có thể nhận 80% case đơn giản trong khi Ưu tiên nhanh nhận 80% case complex. **Mean lead và QA tổng sẽ chịu ảnh hưởng case mix**.

Một cách báo tốt hơn khi có dữ liệu thật là tách theo **difficulty × priority × market × channel**, dùng **standardized mix** chung và ước lượng bất định. Tuy nhiên **standardization theo một vài biến vẫn không loại mọi confounding**.

## 11. Thiết kế pilot kiểm chứng đánh đổi

### 11.1. Giả thuyết, outcome và guardrail

**Ví dụ giả thuyết**: policy Cân bằng so với chính sách hiện tại làm **giảm lead time** nhưng không làm tăng reopen trong 7 ngày và không vượt ngân sách theo case. Đừng đặt ba primary outcomes tùy ý mà không xử lý vấn đề multiple testing.

Một thiết kế phù hợp khi an toàn:

| Thành phần | Cách chốt trước khi thử |
| --- | --- |
| **Eligible population** | Các case có severity phù hợp, không áp dụng thử nghiệm thiếu QA cho vụ việc rủi ro cao |
| **Randomization** | Theo case, chia block simple/complex; hoặc theo team/ca nếu queue gây interference |
| **Primary outcome** | Chẳng hạn lead time trên creation cohort đã đủ 7 ngày theo dõi |
| **Guardrails** | Reopen7d, QA pass, serious incidents, overdue SLA, CSAT, complaint escalation |
| **Cost metric** | Cost-to-serve có cả downstream 7d remediation, tránh chỉ tính first-touch labour |
| **Horizon** | Từ created tới closure +7 ngày; có thể dài hơn nếu rủi ro phát sinh muộn |
| **Analysis** | Intent-to-treat theo assignment; reporting n, missingness, effect size và confidence intervals |
| **Rollback** | Trigger khi có sự cố nghiêm trọng hoặc chất lượng vượt ngưỡng chấp nhận |
| **Data audit** | Dedupe case/QA/reopen/cost, watermark, exposure time và consistency |
| **Governance** | Owner nghiệp vụ, QA, privacy, Finance và ngày ra quyết định |

**Không phân tích chỉ các case tự lựa chọn dùng fast-track** để ước lượng causal effect của fast-track: đó là biến hậu treatment hoặc bị selection vào nhóm ưu tiên.

### 11.2. Chọn đơn vị randomization theo interference

Nếu một nhân viên xử lý cả hai nhóm trong một queue, ưu tiên case treatment có thể làm case control chậm hơn. Randomize theo case có nguy cơ **spillover**, làm effect đo được không đại diện rollout toàn hệ thống. Có thể dùng:

- **Cluster randomization** theo team nếu team đủ độc lập;
- **Switchback** theo ca/ngày/tuần khi can thiệp vào queue chung, kiểm soát carryover;
- **Staggered pilot** với guardrails và đối chiếu phù hợp nếu không randomize trực tiếp.

Tùy mô hình, chi phí vendor/shift và capacity có thể tăng theo **cluster**, không theo case; phải ghi đúng marginal cost của deployment. Khi bằng chứng không đủ, nêu rõ là *descriptive analysis* và thiết kế thu thập thêm dữ liệu.

### 11.3. Nên làm gì với kết quả mẫu này?

**Khuyến nghị có điều kiện cho bộ ví dụ**: Cân bằng đáng được **đưa vào vòng kiểm chứng tiếp theo** vì đạt bốn guardrails quan sát trên mẫu và chi phí thấp hơn Ưu tiên nhanh, đồng thời QA/reopen tỷ lệ điểm bằng Ưu tiên nhanh. **Không rollout toàn bộ chỉ vì 5/6 case đạt SLA**.

Nếu có phân khúc **high-priority** với penalty và giá trị thời gian rõ, nên kiểm tra policy Ưu tiên nhanh **riêng cho phân khúc ấy** bằng tiêu chí safety và economic value phù hợp, thay vì dùng fast-track cho mọi case.

Nếu tổ chức đang xem Tiết kiệm là chuẩn, hãy điều tra **vì sao 3/6 case reopen** (loại lỗi, đào tạo, công cụ, QA rubric) trước khi chấp nhận chất lượng thấp như mức bình thường.

## 12. Lỗi phân tích thường gặp

| Lỗi | Vì sao nguy hiểm? | Cách phòng tránh |
| --- | --- | --- |
| “Nhanh nhất chắc tốt nhất” | Không xét chi phí và chất lượng | Bảng cost–speed–quality và guardrails |
| “Rẻ nhất có lãi nhất” | Bỏ hậu quả reopen, churn, refund | Cost-to-serve đủ horizon |
| Chỉ tính chi phí trước lần đóng | Rework bị ẩn | 7d remediation/chargeback/complaint |
| Gọi lead time là active handling | Bỏ queue/internal wait | Tách created, started, work, resolved |
| Gọi 134 case-hours lead giảm là 134 labour hours tiết kiệm | Sai đơn vị | Phân biệt elapsed case-time và person-hours |
| “Lead giảm thì throughput tăng cùng tỷ lệ” | Capacity/arrival không tuyến tính | Đo arrivals, WIP, staffing, completions |
| “6/6 SLA nghĩa là policy luôn đạt100%” | N=6 và selection | Wilson CI, pilot đủ n |
| “Không reopen sau một ngày nghĩa là pass 7d” | Chưa mature | Dùng quality follow-up window |
| QA pass=không reopen | Rubric độc lập với hành vi khách | Hai metrics tách riêng |
| CSAT missing=5 sao | Response bias | Báo response rate và score responders |
| Chọn ngưỡng sau khi xem winner | Hợp thức hóa kết quả | Pre-register guardrails |
| Coi Pareto là xếp hạng tuyệt đối | Nhiều policy không bị trội | Pareto + constraints + values |
| So completion cohort với creation cohort | Selection/lag | Same population/horizon |
| Chỉ so completed cases, bỏ open | Survivor bias | WIP aging/censored time |
| Dùng QA pass của reviewer không blind | Detection bias | Chuẩn hóa QA rubric, blind review khi được |
| Nhóm fast nhận case khó hơn nhưng bị so raw | Confounding | Severity stratification và randomization |
| Ghép cost logs 1:N vào case rồi SUM lead | Fanout | Aggregate cost per case trước |
| SUM(DISTINCT duration) để sửa fanout | Xóa các case hợp lệ cùng duration | Unique case key và validate join |
| Một reopen retry được tính hai lần | Phóng đại rework cost | Logical reopen ID và idempotency |
| Thiếu event reopen đến muộn | Quality/cost artificially tốt | Watermark/backfill |
| Trừ vendor fee hai lần | Báo cost cao giả | Source reconciliation |
| Gọi cost per SLAPass là marginal cost | Tổng chi phí chia số pass | Phân biệt ratio và causal incremental cost |
| Đặt trọng số score theo sở thích người phân tích | Metric shopping | Nghiệp vụ/Finance phê duyệt |
| Đánh giá pilot chỉ người tuân thủ treatment | Post-treatment selection | Intent-to-treat |
| Bỏ safety incidents vì tỷ lệ thấp | Nặng hậu quả, tỷ lệ nhỏ | Hard stop/incident review |

## 13. Bài tập tự thực hành

**Bài 1 — Định nghĩa.** Nêu grain của case, work log, QA review, reopen event và cost event. Phân biệt throughput, lead, cycle, active handling và waiting. Vì sao cần gộp theo case trước khi so policy?

**Bài 2 — Tổng thời gian.** Từ ba bảng thời gian, tính tổng lead, chờ trước, chờ nội bộ và active handling trên 18 case; kiểm tra equality. Tính tỷ trọng waiting trong lead của toàn bộ 18 case.

**Bài 3 — Tốc độ theo policy.** Tính mean, median, p90 lead (linear) của từng policy. Vì sao từ sáu case chưa thể khẳng định p90 tương lai?

**Bài 4 — Throughput.** Mỗi nhóm nhận sáu case trong 02–08/11 và đóng trước 16/11. Tính throughput mỗi nhóm trong 14 ngày và theo ngày lịch. Lead nhanh hơn có tự làm throughput tăng trong dữ liệu này không?

**Bài 5 — SLA.** Với SLA ≤48h, xác định số case đạt của từng policy và tỷ lệ. Case đúng 48 giờ có được tính là đạt không?

**Bài 6 — QA và reopen.** Tính QA pass, reopen 7d và no-reopen 7d của ba nhóm. Chỉ ra một case có QA pass nhưng reopen và một case QA fail nhưng không reopen.

**Bài 7 — CSAT.** Tính response rate và mean score trong những người trả lời của ba nhóm. Nếu hai người missing ở Tiết kiệm đều cho 1 sao thì average toàn bộ sáu case giả định bằng bao nhiêu; nếu đều cho 5 sao thì bằng bao nhiêu?

**Bài 8 — Chi phí hoàn chỉnh.** Từ 47,5 giờ thao tác, QA fee, expedite và năm reopen, tính toàn kỳ labour, QA, vendor, remediation, total cost. Tính cost per completed case theo policy.

**Bài 9 — Chi phí trên outcome đạt.** Tính cost per SLA-pass của Tiết kiệm, Cân bằng, Ưu tiên nhanh. Có được gọi đây là chi phí tăng thêm để “mua” một SLA pass không?

**Bài 10 — Guardrails.** Nếu SLA≥80%, QA≥80%, reopen≤20%, cost/case≤400k, policy nào đạt toàn bộ trên bộ dữ liệu dựng? Có đủ căn cứ rollout không?

**Bài 11 — Pareto và incremental cost.** Theo min cost, min lead, max QA rate, phương án nào bị trội Pareto? Tính chi phí tăng thêm và case-hours lead giảm từ Tiết kiệm→Cân bằng và Cân bằng→Ưu tiên nhanh.

**Bài 12 — Độ bất định.** Với QA pass5/6 ở Cân bằng, mô tả độ rộng khoảng Wilson95% và vì sao không thể bảo đảm tỷ lệ thật≥80%. Nếu phân nhóm theo nhân viên/ca, giả định độc lập thay đổi ra sao?

**Bài 13 — Maturity.** Tại 14/11 00 UTC, mỗi nhóm có bao nhiêu case đã đủ 7 ngày follow-up? Đã ghi bao nhiêu reopen trên những case matured? Có nên dùng 0/3 làm tỷ lệ churn chất lượng kết luận không?

**Bài 14 — Sensitivity.** Giữ outcomes không đổi, nếu remediation tăng lên300k/reopen, chi phí ba nhóm thành bao nhiêu? Nếu vendor Ưu tiên nhanh tăng60k/case, total cost nhóm ấy bằng bao nhiêu?

**Bài 15 — Data QA.** Join 18 case với bốn cost lines mỗi case khiến tổng lead bị nhân thành bao nhiêu nếu SUM sau join? Một retry reopen L04 làm remediation sai thêm bao nhiêu? Nêu cách sửa không dùng SUM(DISTINCT lead).

**Bài 16 — Báo cáo quyết định.** Viết 8–10 câu cho stakeholder giải thích bảng đánh đổi ba policy, guardrails, cỡ mẫu, maturity 7 ngày, Pareto, uncertainty, ngân sách và kế hoạch thử nghiệm/rollback với guardrails.

### Đáp án tự đối chiếu

1. **Bài 1:** Case một logical `case_id`; work log một interval/person; QA một decision/review; reopen một event có key; cost một expense/allocation event. Throughput là unique first resolutions/window; lead=resolved−created; cycle=resolved−started; active hours từ work logs; waiting=lead−active work (nếu không chồng lấp). Aggregate về case trước khi join tránh fanout.
2. **Bài 2:** Tổng **lead698h = prestart302h + internal348,5h + active47,5h**. Waiting \(302+348,5=\boxed{650,5h}\), share \(650,5/698≈\boxed{93,19\%}\). Không diễn giải 93,19% là thời gian nhân viên không làm việc; đó là elapsed waiting của case.
3. **Bài 3:** Tiết kiệm mean \(356/6≈\boxed{59,33h}\), median **56h**, p90 **88h**. Cân bằng mean **37h**, median **36h**, p90 **53h**. Ưu tiên nhanh mean **20h**, median **18h**, p90 **32h**. N=6/nhóm, quantile cực nhạy với case lớn và mix.
4. **Bài 4:** Mỗi nhóm **6 completions trong 14 ngày** ⇒ **6/14≈0,429 case/ngày lịch**; tổng 18/14≈1,286 case/ngày. **Không**, throughput được dựng bằng nhau, dù lead khác.
5. **Bài 5:** SLA Tiết kiệm **3/6=50%**, Cân bằng **5/6≈83,33%**, Ưu tiên nhanh **6/6=100%**. Nếu quy tắc là **≤48h**, đúng 48h được tính pass; dữ liệu này không có case với lead đúng 48.
6. **Bài 6:** QA pass **3/6,5/6,5/6**; reopen **3/6,1/6,1/6**; no-reopen **3/6,5/6,5/6**. Ví dụ L05 QA pass nhưng reopen; B04 QA fail nhưng không reopen trong 7 ngày.
7. **Bài 7:** Response rate **4/6≈66,67%** Tiết kiệm, **5/6≈83,33%** Cân bằng/Ưu tiên nhanh. Responders' mean **3,0;4,2;4,6**. Tiết kiệm có tổng 12 điểm từ bốn phản hồi; giả định hai missing=1 ⇒ \((12+2)/6≈2,33\); missing=5 ⇒ \((12+10)/6≈3,67\). Không xem các giả định là CSAT đã quan sát.
8. **Bài 8:** Labour \(47,5×100k=\boxed{4,75m}\); QA **0,9m**; expedite **0,54m**; reopen \(5×150k=\boxed{0,75m}\). Total **6,94m**. Tiết kiệm total **1,67m/6≈278.333**, Cân bằng **2m/6≈333.333**, Ưu tiên nhanh **3,27m/6=545.000 VND/case**.
9. **Bài 9:** Tiết kiệm \(1,67m/3≈\boxed{556.667}\), Cân bằng \(2m/5=\boxed{400.000}\), Ưu tiên nhanh \(3,27m/6=\boxed{545.000}\) VND trên một SLA pass. Đây là **total cost / achieved cases**, không phải cost nhân quả của một pass thêm.
10. **Bài 10:** **Cân bằng** vượt qua cả bốn thresholds trong **dữ liệu dựng**; Tiết kiệm trượt SLA/QA/reopen, Ưu tiên nhanh trượt cost cap. **Không đủ để rollout** vì 6 case/nhóm, không random và quality horizon mới 7 ngày.
11. **Bài 11:** Theo ba mục tiêu, **cả ba không bị trội** vì trade-off cost vs speed/QA. Tiết kiệm→Cân bằng +**330k VND**, giảm **134 case-hours lead**. Cân bằng→Ưu tiên nhanh +**1,27m VND**, giảm **102 case-hours**, tương đương giảm **17 giờ mean/case**. Không chuyển elapsed case-hours thành labour hours.
12. **Bài 12:** Wilson95% cho 5/6 xấp xỉ **43,6%–97,0%**. Tỷ lệ điểm **83,33%** không bảo đảm tỷ lệ population≥80%. Chung nhân viên/ca làm responses tương quan, yêu cầu cluster-aware inference/cỡ mẫu lớn hơn.
13. **Bài 13:** Ở 14/11, matured **3/6 Tiết kiệm, 3/6 Cân bằng, 4/6 Ưu tiên nhanh**; reopen trong matured **1,0,0**. Không thể tuyên bố Cân bằng/Ưu tiên nhanh có true reopen rate0%; nhiều case chưa đủ follow-up, selection theo thời điểm đóng.
14. **Bài 14:** Remediation300k/reopen làm total cost Tiết kiệm **2,12m**, Cân bằng **2,15m**, Ưu tiên nhanh **3,42m**. Nếu tăng riêng vendor cost nhanh +60k×6, tổng Fast **3,63m**, các nhóm khác giữ **1,67m/2m**.
15. **Bài 15:** Join bốn cost rows/case và SUM lead cho ra \(698×4=\boxed{2.792\text{ giờ}}\) sai thay vì 698h. Retry reopen L04 làm sai thêm **150k**, từ **750k lên 900k** remediation. Sửa bằng unique event ID và aggregate cost theo case trước join; không dùng SUM(DISTINCT duration).
16. **Bài 16:** Ví dụ: “Trên bộ dữ liệu dựng có 18 yêu cầu, ba nhóm đều có ba simple và ba complex. Lead trung bình của Tiết kiệm, Cân bằng và Ưu tiên nhanh lần lượt là **59,33;37;20 giờ**, nhưng chi phí mỗi case là **278 nghìn;333 nghìn;545 nghìn VND**. QA pass tương ứng **50%;83,33%;83,33%**, còn reopen7d **50%;16,67%;16,67%**. Tỷ lệ SLA≤48h là **50%;83,33%;100%**. Nếu áp các ngưỡng SLA/QA≥80%, reopen≤20% và chi phí≤400k, **Cân bằng** là phương án duy nhất đạt cả bốn trong mẫu. Cả ba vẫn có thể nằm trên biên Pareto của lựa chọn hiện tại vì không có phương án vừa rẻ hơn vừa nhanh hơn vừa tốt hơn về QA ở mọi chiều. Mỗi nhóm mới có sáu case và chưa được randomize, nên không chứng minh tác động nhân quả hay đảm bảo vượt ngưỡng thật. Các tỷ lệ reopen trong bảng chính đã có đủ bảy ngày theo dõi; pilot mới cần tiếp tục chờ maturity và theo dõi dữ liệu muộn. Nên chạy thử nghiệm stratified theo severity hoặc cluster/switchback khi có queue interference và theo dõi SLA, reopen, QA, CSAT, incident severity, cost cùng rollback triggers.” 

## 14. Checklist triển khai trong vận hành thực

### Chốt hợp đồng chỉ số

- [ ] Một `case_id` logic, định nghĩa rõ first resolution và final resolution.
- [ ] Tách arrivals, throughput, WIP và time-to-resolution.
- [ ] Lead/ cycle/active-work/ prestart/ internal-wait không trộn định nghĩa.
- [ ] Dùng cùng timezone và lịch SLA (calendar vs business-hours).
- [ ] Severity/priority/market/host type được giữ trước treatment nếu có.
- [ ] Có giá trị tiền cho labour, QA, vendor, rework và cost coverage.
- [ ] Chi phí một lần, biến đổi và cố định được phân biệt.
- [ ] SLA pass, QA pass, reopen được đo trên mẫu số và horizon có thể so.
- [ ] CSAT report có response count/rate và không điền missing giả.
- [ ] Phân biệt actual, allocated cost, forecast và causal incremental cost.

### QA và reconciliation

- [ ] Có status/reopen/QA event IDs, dedupe retry và phát hiện payload conflict.
- [ ] Work interval không bị nhân khi join cùng QA/cost 1:N.
- [ ] Cost components cộng đúng all-in total, không đếm remediation hai lần.
- [ ] Event time/ingestion watermark được lưu và có chính sách backfill.
- [ ] Cases chưa completed được báo WIP/age, không ép vào completed lead.
- [ ] Reopen 7 ngày chỉ tính khi đủ maturity; late events được đối soát.
- [ ] Interval lead nonnegative và đủ dấu vết từ created tới resolved.
- [ ] Cập nhật monthly/weekly cohorts theo snapshot, không sửa âm thầm báo cáo đã chốt.
- [ ] QA reviewer, rubric, tỷ lệ audit và blind review khi phù hợp được ghi.
- [ ] Cost totals đối soát với payroll/vendor invoices và scope kế toán.

### Đánh đổi và quyết định

- [ ] Có n cases và case mix của mỗi policy.
- [ ] Báo mean/median/p90 cùng đơn vị giờ, thuật toán quantile và cỡ mẫu.
- [ ] Báo SLA, QA, reopen, CSAT response rate và serious incidents.
- [ ] Guardrails được phê duyệt trước, không chọn ngưỡng theo policy thắng.
- [ ] Safety guardrails không bị bình quân hóa với chi phí thấp.
- [ ] Pareto so theo đúng mục tiêu, không tự thành bảng xếp hạng giá trị.
- [ ] Chênh cost/lead được gọi là descriptive nếu không có counterfactual.
- [ ] Khi scale, xem staffing capacity, queue interference và vendor contract tối thiểu.
- [ ] Có sensitivity với giá labour, rework, QA và thời gian chờ.
- [ ] Nếu cần causal impact, chuẩn bị randomization/pilot, power, ITT và cluster effects.
- [ ] Theo dõi sau rollout, rollback khi quality/severity guardrails xấu.
- [ ] Không suy con số giả định đại diện cho business thực.

## Ghi nhớ

- **Chi phí, tốc độ và chất lượng không quy về một thước đo duy nhất nếu không có trọng số hoặc guardrails được chấp thuận.**
- Dữ liệu giả định gồm **18 case**, ba policy ×6 case, mỗi nhóm 3 simple +3 complex, toàn bộ hoàn tất và đủ **7 ngày** hậu kiểm.
- Lead time mean: **Tiết kiệm59,33h, Cân bằng37h, Ưu tiên nhanh20h**; P90 tương ứng **88h,53h,32h**.
- **SLA≤48h**: **3/6, 5/6, 6/6**. **QA pass**: **3/6, 5/6, 5/6**. **Reopen7d**: **3/6, 1/6, 1/6**.
- **All-in 7d cost**: **1,67m;2,00m;3,27m VND** trên sáu case; cost/case ≈**278k;333k;545k**.
- Toàn kỳ **698 case-hours lead** gồm **302 giờ chờ trước, 348,5 giờ chờ nội bộ, 47,5 giờ active work**; giảm lead không đồng nghĩa tiết kiệm tương ứng giờ lao động.
- **Throughput 14 ngày bằng 6 case mỗi nhóm**, dù thời gian trung bình khác.
- Theo bốn guardrails giả định **SLA/QA≥80%, reopen≤20%, cost≤400k/case**, **Cân bằng duy nhất đạt cả bốn trên mẫu**, nhưng chưa có bằng chứng đảm bảo hiệu quả ngoài mẫu.
- **Pareto frontier** nêu các đánh đổi chứ không tự chọn “best”; cả ba phương án có thể không bị trội theo cost–lead–QA.
- Mỗi nhóm chỉ **6 case** nên khoảng bất định rộng; dữ liệu không random, không được suy causal impact.
- Cần **đủ maturity cho reopen**, dedupe event retries, sửa join fanout, báo CSAT missing và open backlog nếu có.
- Đề xuất triển khai thực phải đi kèm **pilot, quality/safety guardrails, cost reconciliation và rollback**.

Tư duy **“khóa case grain và cùng population → chốt thời gian/SLA/quality horizon → tính elapsed lead khác active work → theo dõi downstream reopen cost → đối soát chi phí và chất lượng theo case → báo phân phối, confidence intervals và mức độ khó → dùng guardrails trước Pareto → tính incremental differences đúng đơn vị → kiểm chứng causal bằng pilot khi khả thi”** giúp người làm DATA_ANALYTICS kiểm tra đánh đổi giữa chi phí, tốc độ và chất lượng một cách minh bạch, có căn cứ và có thể chuyển thành hành động vận hành an toàn.
