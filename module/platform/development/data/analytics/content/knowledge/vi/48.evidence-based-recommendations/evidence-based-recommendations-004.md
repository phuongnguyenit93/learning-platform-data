# Ưu tiên hành động theo tác động, chi phí và khả năng thực thi

> **Chương:** Khuyến nghị có căn cứ  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ.

## 1. Vấn đề: sáu ý tưởng tốt không có nghĩa có thể làm cả sáu

Ban điều hành một nền tảng cho thuê tài sản có sáu đề xuất: sửa lỗi retry thanh toán, nhắc đối tác xác nhận, tăng quảng cáo trả phí, đồng bộ tồn kho, thử trải nghiệm checkout mới và tự động hóa đối soát hoàn cọc. Mỗi đề xuất đều có một lập luận nghe hợp lý: cứu đơn hàng, giảm hủy, tăng nhu cầu hoặc tiết kiệm công sức.

Nhưng nguồn lực chỉ đủ cho một số việc trong **90 ngày**. Nếu chọn theo số tiền upside lớn nhất, đội có thể ưu tiên chiến dịch quảng cáo tốn nhiều hơn cả ngân sách. Nếu chọn theo “việc làm nhanh”, có thể bỏ qua lỗi thanh toán tác động lớn. Nếu chọn theo một bảng điểm tùy ý mà không kiểm nguồn chứng cứ, đề xuất được trình bày hấp dẫn nhất dễ thắng.

**Bài toán của người làm phân tích** không phải lập danh sách ý tưởng hay sắp xếp một cột điểm. Đó là chuyển các đề xuất thành quyết định có điều kiện:

\[
\boxed{
\text{Hành động khả thi}
=\text{có tác động đáng tin}
+\text{chi phí hợp lý}
+\text{nằm trong nguồn lực}
+\text{qua ràng buộc bắt buộc}.
}
\]

Trong bài, ta sẽ phân biệt **giá trị độc lập của từng hành động** với **danh mục hành động tối ưu khi ngân sách và năng lực cùng hữu hạn**. Một hành động có lợi riêng lẻ vẫn có thể bị hoãn vì lấy mất nguồn lực từ một tổ hợp tốt hơn.

**Tất cả số liệu, xác suất, chi phí, tên phương án và tình huống bên dưới đều hư cấu để học tập; không phải dữ liệu hoặc cam kết của Rental App hay bất kỳ công ty nào.**

## 2. Năng lực sau bài học

Người học có thể:

1. Viết lại một yêu cầu mơ hồ thành **quyết định, mục tiêu, kỳ đánh giá và tập phương án**.
2. Chuẩn hóa **tác động** về một đơn vị giá trị kinh tế nhất quán, không lấy GBV thay margin.
3. Phân biệt **upside tối đa có điều kiện**, **kỳ vọng mô hình**, **kết quả đã quan sát** và **tác động nhân quả đã được nhận dạng**.
4. Định nghĩa rõ **chi phí triển khai, chi phí vận hành, nhân-ngày khan hiếm** và những chi phí còn thiếu.
5. Phân biệt **mức độ tin cậy bằng chứng** với **xác suất kịch bản đạt mục tiêu**.
6. Tính **modeled net contribution, benefit–cost ratio, ROI và break-even probability** có điều kiện.
7. Giải thích khi nào ma trận impact–effort, ICE/RICE hoặc trọng số hỗ trợ triage và khi nào chúng đánh lừa.
8. Thiết kế **hard gates** cho quyền lợi khách hàng, đối tác, thanh toán, bảo mật và pháp lý.
9. Giải bài toán **chọn danh mục 0–1** dưới đồng thời ngân sách, engineering và operations capacity.
10. Kiểm **overlap/cannibalization, dependencies, diminishing returns, mutual exclusivity** trước khi cộng lợi ích.
11. Phân tích độ nhạy của xác suất thành công, chi phí, năng lực và thứ tự ưu tiên.
12. Phân biệt **scenario analysis**, khoảng tin cậy, điều tra nguyên nhân và đánh giá tác động nhân quả.
13. Ước lượng **giới hạn trên của giá trị thông tin** để chọn việc cần kiểm chứng trước.
14. Viết khuyến nghị có thứ tự: **làm ngay, làm có điều kiện, thử nhỏ, hoãn hoặc không làm**.
15. Kèm owner, dữ liệu bổ sung, stop rules, kiểm chứng sau triển khai và phương án rollback.
16. Tái lập toàn bộ bảng xếp hạng và danh mục bằng **Python/pandas, base R, PostgreSQL**.
17. Tự kiểm bằng bài tập, đáp án và checklist.

## 3. Hợp đồng quyết định trước khi xếp hạng

| Thành phần | Quy ước ca giả định |
| --- | --- |
| Quyết định | Chọn **tối đa một lần** cho mỗi phương án A–F trong một danh mục 90 ngày |
| Kỳ tác động và chi phí | **01/01–31/03/2027**, 90 ngày lịch, thời gian Việt Nam |
| `data_as_of` | **15/12/2026**; chỉ dùng làm mốc kịch bản, **không có dữ liệu thật** |
| Mục tiêu | Tối đa hóa **kỳ vọng đóng góp tăng thêm sau chi phí tiền mặt tăng thêm** trong kỳ |
| So sánh | Không triển khai hành động mới có **giá trị tăng thêm bằng 0**, không phải lợi nhuận công ty bằng 0 |
| Ngân sách | **65 triệu VND** tiền mặt tăng thêm cho cả danh mục |
| Engineering | **30 nhân-ngày** khả dụng cho danh mục trong kỳ |
| Operations | **30 nhân-ngày** khả dụng cho danh mục trong kỳ |
| Chi phí tính vào budget | Cash implementation và cash run cost phát sinh trong 90 ngày |
| Tài nguyên khác | Nhân-ngày là **giới hạn công suất**, không được coi là ngày công miễn phí về kinh tế nếu có opportunity cost; chưa quy đổi vào tiền |
| Lợi ích | Contribution từ hoàn tất thuê **thực tăng thêm** hoặc chi phí vận hành **thực tránh được**; không cộng GBV |
| Ràng buộc | Safety, hoàn cọc đúng hạn, cấm tính phí kép, quyền riêng tư, SLA đối tác/khách là **hard gates** |
| Căn cứ | Tất cả input dưới đây là **giả định minh họa**, chưa có A/B, khảo sát đã kiểm, hợp đồng đã ký hay ledger thực |

**Định nghĩa kỳ:** đây là so sánh **flow tăng thêm trong 90 ngày**, không phải LTV vô hạn, doanh thu năm hay trị giá hợp đồng nhiều kỳ. Hiệu quả ngoài 90 ngày chỉ được thêm khi có forecast, chi phí duy trì và phương pháp chiết khấu/độ bất định phù hợp.

### Hai tầng quyết định khác nhau

**Tầng 1 — Có nên làm riêng một phương án?** Một phương án có kỳ vọng giá trị dương, phù hợp đạo đức và khả thi độc lập hay không?

**Tầng 2 — Có nên chọn phương án đó trong danh mục?** Khi chia sẻ ngân sách, engineering/operations days, một phương án dương có tạo **chi phí cơ hội** khiến tổng giá trị danh mục thấp hơn phương án thay thế không?

Không được dùng ranking độc lập làm kết quả danh mục khi có nhiều ràng buộc.

## 4. Sáu hành động và nguồn giá trị được giả định

| ID | Hành động | Nhóm vấn đề | Cơ hội upside nếu đạt đủ mục tiêu |
| --- | --- | --- | --- |
| **A** | **Sửa luồng retry thanh toán thất bại** | Thanh toán/checkout | 300 giao dịch thuê tăng thêm × 400.000 VND contribution = **120 triệu** |
| **B** | **Nhắc đối tác trả lời yêu cầu đặt thuê** | Hành động sau request | 400 giao dịch tăng thêm × 200.000 VND contribution = **80 triệu** |
| **C** | **Mở rộng quảng cáo Paid acquisition** | Thu hút nhu cầu mới | 600 giao dịch tăng thêm × 300.000 VND contribution **trước spend mới** = **180 triệu** |
| **D** | **Đối soát tồn kho/khả dụng của đối tác** | Supply/availability | 550 giao dịch tăng thêm × 200.000 VND contribution = **110 triệu** |
| **E** | **Thử tối ưu trải nghiệm checkout** | UX trước request | 800 giao dịch tăng thêm × 200.000 VND contribution = **160 triệu** |
| **F** | **Tự động hóa đối soát hoàn cọc** | Chi phí vận hành | 700 hồ sơ đối soát thủ công tránh được × 100.000 VND/case = **70 triệu** |

**Các lượng 300/400/600/550/800/700 là quy mô *nếu đạt trọn mục tiêu* của từng đề xuất**, không phải kết quả thực tế, cũng không phải forecast đã được chứng minh. Contribution/giao dịch là **phần đóng góp tăng thêm của nền tảng** trước **cash implementation và run cost** của phương án; không phải GBV, không phải toàn bộ tiền khách thanh toán.

Riêng F là **chi phí xử lý tránh được**, không phải tiền cọc bị giữ lại hay khoản hoàn trả bị cắt. **Quyền nhận lại tiền cọc của khách không phải nguồn “lợi nhuận” để tối ưu.** Tự động hóa phải giữ nguyên nghĩa vụ hoàn cọc và độ chính xác.

### Giả định cộng gộp rất quan trọng

Để có phép giải danh mục minh bạch, ca học **giả định các cơ hội phục hồi là không trùng nhau** theo `primary_loss_reason` trên cùng đơn vị đơn hàng; F tiết kiệm ở ledger chi phí hỗ trợ riêng, không tính trùng phần contribution của A/B/D/E/C. Thực tế có thể **trùng một booking** vừa lỗi thanh toán vừa chậm xác nhận; khi đó tổng upside phải được hiệu chỉnh overlap/interaction **trước** tối ưu. Không xem giả định không trùng là một dữ kiện đã kiểm.

## 5. Trình bày số liệu đầu vào trước khi có “điểm ưu tiên”

Mỗi phương án có chi phí triển khai một lần, chi phí chạy trong 90 ngày, mức engineering và operations effort. Để mô hình bất định đơn giản, đặt **\(q\)** là **xác suất giả định chủ quan rằng phương án đạt trọn upside trong kỳ**; nếu không thành công, lợi ích trong mô hình hai trạng thái bằng 0, còn chi phí vẫn phát sinh.

| ID | Upside \(U_i\) (triệu VND) | \(q_i\) giả định | Setup cash (triệu) | Run cash 90 ngày (triệu) | Engineering (ngày) | Operations (ngày) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | **120** | **0,80** | **20** | **5** | **12** | **4** |
| **B** | **80** | **0,65** | **12** | **8** | **6** | **12** |
| **C** | **180** | **0,40** | **10** | **130** | **8** | **8** |
| **D** | **110** | **0,60** | **22** | **10** | **4** | **22** |
| **E** | **160** | **0,45** | **30** | **5** | **18** | **8** |
| **F** | **70** | **0,75** | **10** | **7** | **8** | **8** |

**Không được tự gọi \(q_i\) là xác suất hậu nghiệm, confidence level 80%, hoặc độ chính xác đo được.** Đây chỉ là input giả định để học bài toán decision analysis. Một hệ thống có evidence thật sẽ cần mô hình trạng thái liên tục, bất định của upside, công suất, độ trễ, thành công một phần và tương quan giữa các can thiệp.

**Cũng không được tính chi phí nội bộ hai lần:** bảng cash cost giả định chi phí vendor/cloud/công cụ, còn engineering/operations days là giới hạn công suất của đội đã có. Nếu cần thuê mới, trả overtime hoặc hy sinh một dự án khác, phải đưa **chi phí tăng thêm/opportunity cost** vào mô hình mới.

## 6. Công thức: tác động kỳ vọng, chi phí và giá trị ròng

Với hành động \(i\):

\[
\begin{aligned}
U_i &= \text{upside khi đạt đủ mục tiêu trong 90 ngày},\\
q_i &= \Pr(\text{đạt đủ mục tiêu})\text{ theo giả định mô hình},\\
C_i &= S_i+R_i\quad\text{(setup + run cash)},\\
\widehat B_i &= q_i U_i,\\
\boxed{V_i &= \widehat B_i-C_i=q_iU_i-(S_i+R_i)}.
\end{aligned}
\]

Đây là **kỳ vọng lợi ích trừ chi phí tăng thêm**, đơn vị **triệu VND/90 ngày**, theo mô hình **thành công trọn vẹn hoặc không có lợi ích**. Một trạng thái “không đạt trọn mục tiêu” trong đời thực vẫn có thể mang lại lợi ích dương hoặc có hại; muốn phản ánh phải tăng số kịch bản và đổi công thức cho phù hợp.

Ba khái niệm khác nhau:

- **Upside \(U_i\)** = lợi ích *nếu thành công hoàn toàn*, không phải expected value.
- **Modeled expected benefit \(\widehat B_i=q_iU_i\)** = kỳ vọng *với \(q_i\) đã giả định*, không phải tiền đã thu.
- **Modeled net value \(V_i\)** = \(\widehat B_i-C_i\), chưa trừ **opportunity cost nội bộ, fixed overhead không đổi, long-term effects và uncertainty model**.

Nếu cùng dự án mang lại **cost saving** và **margin uplift**, hai nguồn phải có **metric contract và ledger keys riêng** để không cộng một sự cố được giải quyết hai lần.

## 7. Tính bảng tác động–chi phí–giá trị cho từng hành động

| Hành động | Cash cost \(C_i\) | Expected benefit \(q_iU_i\) | Modeled net \(V_i\) | Lợi ích kỳ vọng / cash cost | Net / cash cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | **25** | **96** | **+71** | **3,84** | **+2,84** |
| **B** | **20** | **52** | **+32** | **2,60** | **+1,60** |
| **C** | **140** | **72** | **−68** | **0,51** | **−0,49** |
| **D** | **32** | **66** | **+34** | **2,06** | **+1,06** |
| **E** | **35** | **72** | **+37** | **2,06** | **+1,06** |
| **F** | **17** | **52,5** | **+35,5** | **3,09** | **+2,09** |

*Đơn vị của ba cột giá trị tiền: triệu VND trong 90 ngày; các cột tỷ số là lần.*

Tính cho A:

\[
\widehat B_A=0,8(120)=\boxed{96m},\quad
C_A=20+5=\boxed{25m},\quad
V_A=96-25=\boxed{+71m}.
\]

C tạo upside danh nghĩa cao nhất **180m**, nhưng chi phí Paid **130m** phát sinh dù chưa đạt mục tiêu; khi \(q=0,40\), expected benefit chỉ **72m**, net **−68m**. Ngoài ra **cash cost 140m vượt budget 65m**, nên không thể vào danh mục ngay cả khi xem upside hấp dẫn.

**Thứ tự theo net value đơn lẻ:** A **71** > E **37** > F **35,5** > D **34** > B **32** > C **−68**.

**Thứ tự theo tỷ suất net/cost lại khác:** A **2,84** > F **2,09** > B **1,60** > D **1,06** > E **1,06** > C **−0,49** (D và E khác chút ở chữ số chưa làm tròn). Không có thang xếp hạng nào tự thay thế bài toán danh mục.

## 8. Impact không phải một con số tùy ý

Trước khi coi \(U_i\) là “impact”, cần đi qua một **benefit bridge**:

\[
\text{eligible opportunities}
\rightarrow \text{avoidable failure/inefficiency}
\rightarrow \text{net additional successes}
\rightarrow \text{contribution or verified cost saving}.
\]

Ví dụ với A:

1. Xác định **các lần thanh toán thất bại do lỗi retry**, không gồm khách cố ý hủy.
2. Đối soát payment gateway, idempotency key, booking status và double-charge risk.
3. Giả định nếu khắc phục hoàn toàn thì **300 đơn tăng thêm** trong 90 ngày.
4. Margin giả định **400.000 VND/đơn**, tính sau chi phí đơn thông thường.
5. Upside \(\boxed{300\times400.000=120m}\).
6. Gán \(q_A=0,80\) **chỉ là giả định** về việc đạt đủ upside; cần kiểm bằng test và root-cause evidence.

Nếu 300 lượt thanh toán thất bại thuộc về cùng một số khách gửi lại nhiều lần, dùng raw retry count làm completed orders sẽ **thổi phồng**. Cần dedup và định nghĩa **net incremental** đối với lựa chọn không sửa.

Với F, \(\boxed{700\times100.000=70m}\) chỉ có nghĩa chi phí xử lý thủ công **thực tránh được** nếu đúng 700 cases và đúng 100.000 VND marginal savings/case; không được lấy chi phí phân bổ kế toán không giảm thực tế rồi gọi cost saving.

## 9. Evidence register: không chỉ đưa số mà phải nêu nguồn

Một khuyến nghị có căn cứ cần **hai bảng khác nhau**: bảng số liệu mô hình và **sổ bằng chứng/giả định**.

| Input | Bằng chứng cần nếu làm thật | Bẫy thường gặp |
| --- | --- | --- |
| Cơ hội phục hồi A | Payment gateway error codes, idempotency, valid orders, payment reconciliation | Cùng retry bị đếm nhiều lần, lỗi từ khách bị quy cho hệ thống |
| B: partner response | Partner response SLA, request aging, randomized reminders, unsubscribe/opt-in | Reminders tác động tới nhóm đã tự hoàn thành, spam/harassment |
| C: paid incrementality | Media invoices, randomized geo/holdout, CAC, marginal contribution after spend | Last-click attributed = incremental uplift |
| D: supply rescue | Listing availability snapshots, stale inventory incidents, contract/partner audit | Đồng nhất thiếu hàng với lỗi đồng bộ |
| E: UX impact | Randomized experiment on eligible population, ITT, segment guardrails, power | Self-selection vào checkout và before–after confounding |
| F: reconciliation savings | Refund ledger, actual manual handling cost, error rates, refund latency | “Tiết kiệm” bằng cách giữ tiền cọc hoặc giảm kiểm soát |
| Cash cost | Vendor quotes, implementation approval, run-rate contract, tax/FX if needed | Quên recurring cost, chi phí chung, phí chuyển đổi |
| Capacity days | Engineering/Operations owners, roadmap commitments, availability | Coi dự án cộng gộp mà người phụ trách trùng lịch |
| \(q\) | Prior calibrated from similar interventions; sensitivity and approval owner | Đổi “độ tự tin” thành xác suất chính xác giả |

Trong **ca học**, sổ bằng chứng sẽ ghi các input này là **SCENARIO/NOT_VALIDATED**. Không có quan sát thật để gọi “evidence grade A”. Trường `q` phải được ghi **ai đặt, theo cách nào, có tranh luận/hiệu chỉnh hay chưa**; nếu không, chỉ dùng để minh họa toán quyết định.

## 10. Bậc bằng chứng và quyết định tương ứng

| Bậc | Loại bằng chứng | Hành động phù hợp |
| --- | --- | --- |
| **E0 — Ý tưởng** | Ý kiến chuyên gia, lợi ích chưa có denominator, chi phí chưa xác minh | Chỉ đưa vào backlog khám phá |
| **E1 — Chất lượng dữ liệu** | Đếm đúng đối tượng, tỷ lệ lỗi, as-of, chi phí kế toán được đối soát | Định lượng **quy mô vấn đề**, chưa gọi causal uplift |
| **E2 — Phân tích mô tả/diagnostic** | Segment, funnel, root-cause logs, xu hướng, mức độ thiệt hại | Ưu tiên điều tra hoặc can thiệp rủi ro thấp |
| **E3 — Pilot/ước lượng với giả định** | Pilot hạn chế có đối chiếu, variance và khả năng suy rộng được nêu | Quyết định thử thêm có guardrails |
| **E4 — Bằng chứng nhân quả hợp lệ** | Randomization/holdout hoặc thiết kế nhận dạng đáng tin, CI và kiểm guardrails | Quyết định rollout có điều kiện |
| **E5 — Hiệu quả vận hành thực** | Actual contribution/cost, thời gian phản hồi, stakeholder impact sau rollout | Tối ưu, mở rộng, giảm quy mô hoặc dừng |

**E4 không tự giải quyết mọi việc.** Một A/B test trên nhóm nhỏ có thể nhận dạng tác động ngắn hạn tốt nhưng không nói được lợi ích ngoài khu vực, sự bão hòa hoặc nguồn lực để triển khai rộng.

Một hành động liên quan hoàn cọc, thanh toán, an toàn **vẫn cần hard gates** ngay cả khi bằng chứng tài chính E4 tốt.

## 11. So sánh score triage với giá trị kinh tế: đừng đánh tráo phương pháp

Một **impact–effort matrix** hữu ích để nhanh chóng chia:

- **Lợi ích kỳ vọng lớn, dễ làm:** xem làm sớm nếu bằng chứng đủ và qua gates.
- **Lợi ích lớn, khó làm:** chia giai đoạn, thử nghiệm, xác minh dependencies.
- **Lợi ích nhỏ, dễ làm:** cân nhắc nếu còn năng lực hoặc giảm rủi ro nền tảng.
- **Lợi ích nhỏ, khó làm:** hoãn hoặc ngừng.

Các heuristic như **ICE**, **RICE** hay **WSJF** có thể hỗ trợ triage backlog, nhưng:

1. Cần mô tả thang **impact, confidence, reach, effort, cost of delay**.
2. Không coi các score có cùng ý nghĩa với **triệu VND lợi ích kỳ vọng**.
3. Không nhân \(q\) vào lợi ích rồi nhân thêm **cùng một q** dưới tên “confidence” lần nữa.
4. Không bỏ chi phí vận hành, Ops days hoặc các hard gates vì score cao.
5. Không so mô hình scoring được tùy biến giữa nhóm rồi gọi kết quả khách quan.

Ví dụ heuristic **expected gross benefit trên mỗi engineering day**: B \(52/6\approx8,67m/\mathrm{eng\ day}\), A \(96/12=8m\), F \(52,5/8\approx6,56m\). B đứng trên A theo chỉ số này dù **net value** B chỉ 32m so với A 71m, và B còn chiếm **12 Ops days**. Vì thế một tỷ lệ một chiều không đủ quyết định danh mục.

## 12. Chọn thước đo nào cho mục tiêu nào?

| Metric | Công thức | Dùng khi | Không đủ khi |
| --- | --- | --- | --- |
| **Gross full-success upside** | \(U_i\) | Hiểu biên độ cơ hội | Chưa tính xác suất hay chi phí |
| **Modeled expected benefit** | \(q_iU_i\) | Đánh giá theo giả định xác suất | \(q_i\) chưa hiệu chỉnh, dependency chưa rõ |
| **Modeled net value** | \(q_iU_i-C_i\) | So giá trị thuần cash tăng thêm | Nhiều ràng buộc capacity, safety, overlap |
| **Benefit/cost ratio** | \(q_iU_i/C_i\) | Khi cần hiểu mỗi đơn vị cash thu được gì | Có thể ưu ái quy mô nhỏ |
| **Net/cost ratio** | \((q_iU_i-C_i)/C_i\) | Trình bày modeled ROI trên cash cost | Không bao gồm internal opportunity cost |
| **Break-even success probability** | \(C_i/U_i\) | Tìm điểm đảo dấu của **riêng** action | Không nói liệu \(q_i\) thật vượt điểm đó |
| **Value/engineering day** | \(V_i/e_i\) | Khắc họa bottleneck engineering | Bỏ Ops/budget |
| **Value/operations day** | \(V_i/o_i\) | Khắc họa bottleneck operations | Bỏ engineering/budget |
| **Portfolio value** | \(\sum_iV_ix_i\) | Chọn tổ hợp dưới nhiều constraints | Chỉ đúng nếu không overlap/interaction hoặc đã mô hình hóa |

**Không có một điểm số phổ quát** cho mọi quyết định. Bắt đầu từ **đơn vị giá trị thật**, kiểm nguồn, ràng buộc và khả năng thực thi; score chỉ giúp giao tiếp khi không thể định lượng đầy đủ.
## 13. Chặn trước bằng hard gates, rồi mới tối ưu giá trị

Không phải mọi việc có lợi ích kỳ vọng dương đều có thể đưa vào thực hiện. Một **hard gate** là tiêu chí bắt buộc; không cộng/trừ điểm để bù bằng lợi nhuận.

| Gate | Ví dụ yêu cầu | Hậu quả khi không đạt |
| --- | --- | --- |
| **Thanh toán an toàn** | A không tạo **duplicate charge**, retry idempotent, giao dịch có audit trail | **Không rollout A** cho đến khi sửa và kiểm |
| **Hoàn cọc đúng nghĩa vụ** | F không trì hoãn tiền khách, kiểm error/reconciliation và refund SLA | **Không rollout F** |
| **Quyền riêng tư và truyền thông** | B chỉ liên lạc đúng đối tác có cơ sở pháp lý/chính sách, tôn trọng opt-out | Chặn chiến dịch reminder |
| **Khả dụng đối tác** | D không sửa trạng thái tài sản khi chưa xác minh, có partner override | Chặn auto-publish tồn kho |
| **Trải nghiệm và experiment integrity** | E có đối chứng nếu cần causal estimate, guardrails hủy/payment | Không mở rộng tự động |
| **Quy định và chi phí Paid** | C tuân thủ chính sách quảng cáo, đo spend/incrementality minh bạch | Không phê duyệt ngân sách |
| **Data health** | Khóa unique booking/settlement keys, as-of, event watermark | Chỉ dùng estimate sơ bộ, chưa auto-action |

**Trong phép tính danh mục cơ sở**, ta **giả định mọi gate đều PASS** để minh họa tối ưu. Đây không phải bằng chứng hệ thống thật đã đáp ứng gate. Nếu gate F chưa được xác minh, **không được tự chọn F** dù nó có modeled net +35,5m.

### Quy tắc khi gate không đạt

\[
x_i\le g_i,\qquad
g_i=
\begin{cases}
1,& \text{gate đạt và được duyệt},\\
0,& \text{gate không đạt}.
\end{cases}
\]

Các `g_i` không phải một “risk-adjustment multiplier” tùy ý; chúng là trạng thái đủ điều kiện **được ký duyệt**.

## 14. Capacity không phải tiền mặt: ba nguồn lực độc lập

Giả định toàn nhóm chỉ có:

| Ràng buộc | Năng lực 90 ngày | Ghi chú |
| --- | ---: | --- |
| **Cash cap** | **65m VND** | Setup + toàn bộ cash run cost 90 ngày |
| **Engineering** | **30 person-days** | Nguồn lực khan hiếm đã trừ cam kết khác |
| **Operations** | **30 person-days** | Không được “mượn” vô hạn từ hỗ trợ khách |
| **Safety/compliance** | **PASS** theo từng action | Không bù bằng số tiền |

Một phương án có thể **rẻ nhưng tốn người**. D chi phí 32m, Engineering 4 ngày, Operations **22 ngày** — chiếm **73,33%** công suất Operations. Chỉ xếp theo cash cost sẽ bỏ qua bottleneck này.

Ngược lại, E net +37m nhưng dùng **18/30 Engineering days = 60%**, nên nếu chọn E cùng A sẽ dùng hết 30 ngày, không còn khả năng làm F hay B theo kế hoạch cơ sở.

**Hạn mức theo tổng nhân-ngày là mô hình đơn giản.** Kế hoạch thật còn phải xét ngày cụ thể, kỹ năng chuyên môn, các tuần nghỉ lễ, mốc ra mắt, người review bảo mật, outage và thời gian vendor chờ phản hồi. Tổng person-days đạt điều kiện cần nhưng **không đủ đảm bảo lịch khả thi**.

## 15. Mô hình chọn danh mục 0–1

Đặt \(x_i=1\) nếu chọn action \(i\) cho kỳ 90 ngày; nếu không chọn thì \(x_i=0\).

\[
\boxed{
\max_{x_i\in\{0,1\}}\quad
\sum_{i=A}^{F} V_i x_i.
}
\]

Dưới ba ràng buộc:

\[
\begin{aligned}
\sum_i C_ix_i&\le\boxed{65},\\
\sum_i e_ix_i&\le\boxed{30},\\
\sum_i o_ix_i&\le\boxed{30},
\end{aligned}
\]

và tất cả hard gates \(x_i\le g_i\).

Các đơn vị của \(C_i,V_i\) là **triệu VND trong kỳ**, còn \(e_i,o_i\) là **person-days**. Không cộng person-days vào tiền khi chưa có conversion rule.

**Một điều kiện mô hình quan trọng:** hàm mục tiêu là tổng các \(V_i\) vì ta **đã giả định các cơ hội và cash costs không trùng**, không có synergy/interaction và mỗi action chỉ triển khai toàn phần một lần. Nếu các action tác động vào cùng khách, cùng traffic hoặc chia sẻ fixed cost, cần sửa mục tiêu bằng cross-effects hoặc ràng buộc nhóm; **không lấy \(\sum V_i\) làm phép tính tự động đúng ngoài ca học**.

## 16. Giải không cần solver: với sáu phương án có thể liệt kê hết

Sáu quyết định nhị phân có:

\[
\boxed{2^6=64\ \text{danh mục kể cả không làm gì}.}
\]

Dùng toàn bộ ràng buộc **cash ≤65, Engineering ≤30, Operations ≤30**, trong dữ liệu hư cấu có **15 tổ hợp khả thi**, kể cả danh mục rỗng. C một mình đã có cash cost 140m >65m nên **không xuất hiện** trong danh mục khả thi.

Một số ứng viên:

| Danh mục | Cash (m VND) | Eng (ngày) | Ops (ngày) | Modeled net (m VND) | Khả thi? |
| --- | ---: | ---: | ---: | ---: | --- |
| **A+B+F** | **62** | **26** | **24** | **+138,5** | **Có** |
| **A+E** | **60** | **30** | **12** | **+108,0** | Có |
| **A+F** | **42** | **20** | **12** | **+106,5** | Có |
| **A+D** | **57** | **16** | **26** | **+105,0** | Có |
| **A+B** | **45** | **18** | **16** | **+103,0** | Có |
| **E+F** | **52** | **26** | **16** | **+72,5** | Có |
| **D+F** | **49** | **12** | **30** | **+69,5** | Có |
| **B+D** | **52** | **10** | **34** | **+66,0** | **Không: Ops 34 >30** |
| **A+E+F** | **77** | **38** | **20** | **+143,5** | **Không: cash và Eng** |
| **B+E+F** | **72** | **32** | **28** | **+104,5** | **Không: cash và Eng** |
| **A+B+D** | **77** | **22** | **38** | **+137,0** | **Không: cash và Ops** |

**Kết quả tối đa trong mô hình:** chọn **A+B+F**, modeled expected net +138,5m.

**Tại sao cần kiểm các hàng không khả thi?** Nếu chỉ sắp theo tổng giá trị, A+E+F +143,5m trông tốt hơn A+B+F nhưng **không thể thực hiện với nguồn lực đã chốt**. Các ràng buộc không phải footnote, mà là phần của câu trả lời.

## 17. Cầu nối danh mục A+B+F: số nào được cộng?

| Thành phần | A | B | F | Tổng |
| --- | ---: | ---: | ---: | ---: |
| Full-success upside \(U\) (m VND) | 120 | 80 | 70 | **270** |
| Modeled expected benefit \(qU\) (m VND) | 96 | 52 | 52,5 | **200,5** |
| Setup cash (m VND) | 20 | 12 | 10 | **42** |
| Run cash (m VND) | 5 | 8 | 7 | **20** |
| Total cash (m VND) | 25 | 20 | 17 | **62** |
| **Modeled expected net (m VND)** | **71** | **32** | **35,5** | **138,5** |
| Engineering days | 12 | 6 | 8 | **26** |
| Operations days | 4 | 12 | 8 | **24** |

\[
\boxed{V_{\{A,B,F\}}=200,5-62=+138,5\ \mathrm{triệu\ VND/90\ ngày}.}
\]

Năng lực còn lại:

- **Cash:** \(65-62=\boxed{3m}\).
- **Engineering:** \(30-26=\boxed{4\ \text{ngày}}\).
- **Operations:** \(30-24=\boxed{6\ \text{ngày}}\).

Đây là **headroom của mô hình cơ sở**, không phải dự phòng đầy đủ cho sự cố. Không thể kết luận “chắc chắn tăng lợi nhuận 138,5m” vì \(q\), upside, cash costs, overlap và completion đều chưa được xác minh.

Nếu **không phương án nào đạt upside** nhưng vẫn phát sinh toàn bộ chi phí, modeled portfolio result là **−62m**. Nếu **cả ba đạt đủ upside**, result là \(270-62=\boxed{+208m}\). Đó là hai trạng thái minh họa, **không phải CI**.

## 18. Tại sao A+B+F thắng A+E dù E đứng thứ hai theo giá trị lẻ?

So riêng:

- A: +71m.
- E: +37m.
- F: +35,5m.
- D: +34m.
- B: +32m.

Một chiến lược tham lam “chọn A rồi E” cho:

\[
\boxed{V_{\{A,E\}}=71+37=108m,}
\]

chi phí \(25+35=60m\), Engineering \(12+18=30\) ngày. E chiếm hết năng lực Engineering còn lại nên danh mục không thể thêm B/F.

Ngược lại, B và F chỉ dùng tổng \(6+8=14\) Engineering days với cash \(20+17=37m\), Ops \(12+8=20\) ngày, tạo **net 32+35,5=67,5m**; cộng cùng A:

\[
\boxed{71+67,5=138,5m}.
\]

Khoảng chênh A+B+F so với A+E:

\[
\boxed{138,5-108=+30,5m}.
\]

Đây là **lợi thế của danh mục theo mô hình**, không phải lợi ích nhân quả đã quan sát. Một hành động đứng thứ hai ở bảng ranking độc lập **không bắt buộc nằm trong danh mục tối ưu**.

## 19. Chi phí cơ hội: điều gì phải bỏ khi chọn một action?

Một quyết định phân bổ nguồn lực thường có dạng:

> “Nếu chọn E, chúng ta từ bỏ những gì với cùng Engineering và cash budget?”

So E trong A+E với B+F trong A+B+F:

| Khía cạnh | Phần thêm sau A: E | Phần thêm sau A: B+F |
| --- | ---: | ---: |
| Net value thêm (m VND) | **37,0** | **67,5** |
| Cash cần thêm (m VND) | **35** | **37** |
| Engineering cần thêm (ngày) | **18** | **14** |
| Operations cần thêm (ngày) | **8** | **20** |
| Có khả thi bên cạnh A không? | Có | Có |

B+F tạo modeled net thêm **30,5m** với hơn **2m cash**, **ít hơn 4 Engineering days** nhưng **nhiều hơn 12 Ops days**. Tùy bottleneck thực, lựa chọn có thể đổi. Nếu Operations chỉ còn 10 ngày cho giai đoạn này, B+F **không khả thi** và E có thể trở nên hợp lý hơn.

**Chi phí cơ hội không đơn giản là `V_i/C_i` thấp nhất**. Nó phụ thuộc **toàn bộ các constraint**, mốc thời gian, dependencies và những lựa chọn thay thế.

## 20. Hard gate thất bại: giá trị tài chính không cứu được phương án không đủ điều kiện

Trong mô hình cơ sở, F chỉ được chọn nếu:

- Refund ledger đối chiếu được.
- Không trễ hoàn cọc hoặc âm thầm giữ tiền khách.
- Rule xử lý exception có thể audit, hoàn tác, can thiệp thủ công.
- Có giám sát lỗi hoàn tiền và tranh chấp.

Nếu **F fail gate** (đặt \(g_F=0\)) nhưng các action khác PASS, chọn lại danh mục theo cùng dữ liệu và giới hạn:

\[
\boxed{\{A,E\}:\quad 60m\ \text{cash},\ 30\ \text{Eng},\ 12\ \text{Ops},\ +108m.}
\]

A+B còn +103m, A+D +105m, không bằng A+E +108m. **Không được bỏ qua F fail gate** và vẫn viết A+B+F “tối ưu” trong memo.

Nếu A fail gate vì duplicate-charge risk, cũng phải bỏ A và tính lại từ các action được phép. Hard gate là **điều kiện ra quyết định**, không phải một mức phạt trừ vào điểm ưu tiên.

## 21. Dự phòng 10% ngân sách có thể đổi danh mục

Một tổ chức có thể yêu cầu giữ **10% ngân sách 65m**, tức **6,5m VND**, cho phát sinh. Khi đó trần **commitment được phép** là:

\[
\boxed{65-6,5=58,5m\ \mathrm{VND}}.
\]

A+B+F cash **62m** không còn đủ điều kiện. A+E cash **60m** cũng không đủ. Trong các danh mục còn lại với Eng≤30 và Ops≤30, phương án cao nhất của ca là:

\[
\boxed{\{A,F\}:\ C=42m,\ e=20,\ o=12,\ V=+106,5m}.
\]

A+D đạt **+105m** với cash57m, Eng16, Ops26, thấp hơn A+F 1,5m trong mô hình.

**Reserve là lựa chọn quản trị cần được xác định trước khi tối ưu**, không phải lý do thay đổi ngược constraints sau khi đã thấy portfolio mình thích. Nếu policy reserve là **10% của commitment từng action**, công thức sẽ khác “giữ cố định 6,5m trên ngân sách tổng”; không đánh tráo.

## 22. Scenario: chi phí đội lên có thể vi phạm budget trước cả khi giá trị ròng chuyển âm

Với danh mục A+B+F, cash cost cơ sở **62m**. Nếu toàn bộ cash cost tăng **20%**:

\[
C'=62(1,20)=\boxed{74,4m},
\]

vượt cash cap **65m** một lượng **9,4m**.

Giữ nguyên kỳ vọng lợi ích \(200,5m\):

\[
V'=200,5-74,4=\boxed{+126,1m}.
\]

Giá trị ròng mô hình vẫn dương, nhưng **danh mục đã vi phạm ràng buộc ngân sách**. Không được nói “lãi vẫn tốt nên cứ triển khai” nếu nguồn tiền không có hoặc chi phí phát sinh khiến chậm hoàn cọc, thiếu nhân sự vận hành.

Một severe scenario khác:

- \(q_A=0,30,\ q_B=0,20,\ q_F=0,30\).
- Cash cost tăng thành **150%** so với cơ sở (93m).
- Lợi ích kỳ vọng \(0,3(120)+0,2(80)+0,3(70)=36+16+21=\boxed{73m}\).
- Modeled net \(73-93=\boxed{-20m}\).

Đây là **stress scenario có điều kiện**, không phải dự báo 90 ngày hay upper bound chắc chắn của rủi ro. Nêu rõ cùng lúc nó cũng **vượt ngân sách 28m**.

## 23. Độ nhạy theo \(q\): ngưỡng hòa vốn của từng action

Với upside \(U_i>0\), net riêng lẻ \(\displaystyle V_i=q_iU_i-C_i\ge0\) khi:

\[
\boxed{q_i\ge q_i^*=\frac{C_i}{U_i}.}
\]

| Action | \(C_i/U_i\) | \(q\) giả định cơ sở | Khoảng cách so với ngưỡng |
| --- | ---: | ---: | ---: |
| **A** | **20,83%** | **80%** | +59,17pp |
| **B** | **25,00%** | **65%** | +40,00pp |
| **C** | **77,78%** | **40%** | −37,78pp |
| **D** | **29,09%** | **60%** | +30,91pp |
| **E** | **21,88%** | **45%** | +23,13pp |
| **F** | **24,29%** | **75%** | +50,71pp |

**Những ngưỡng này chỉ đánh giá một phương án riêng lẻ** và dùng chi phí tiền mặt đúng kỳ. Không đảm bảo portfolio phù hợp khi q vượt ngưỡng, vì action có thể lấy nguồn lực của phương án tốt hơn.

**Không chuyển “ngưỡng hòa vốn 21,88%” thành “chúng ta chắc 78% sẽ lãi”.** Ngưỡng chỉ là giá trị q **phải vượt**; việc q thật có vượt hay không là bài toán bằng chứng riêng.

## 24. Ngưỡng đổi **danh mục** khác ngưỡng hòa vốn của **action**

Trong mô hình cơ sở, so hai danh mục khả thi:

\[
V_{ABF}=V_A+V_B+V_F
=71+(80q_B-20)+35,5
=\boxed{86,5+80q_B}.
\]

\[
V_{AE}=71+37=\boxed{108}.
\]

Hai danh mục hòa giá trị khi:

\[
86,5+80q_B=108
\ \Rightarrow\
\boxed{q_B^{\mathrm{switch}}=\frac{21,5}{80}=26,875\%.}
\]

- \(q_B=65\%\): A+B+F **+138,5m**, vượt A+E **+108m**.
- \(q_B=30\%\): A+B+F **+110,5m**, vẫn vượt A+E.
- \(q_B=26\%\): A+B+F **+107,3m**, **thấp hơn A+E +108m**.
- \(q_B=25\%\): B chỉ vừa hòa vốn riêng lẻ; A+B+F +106,5m **kém A+E**.

**Điểm đổi danh mục 26,875% cao hơn điểm hòa vốn riêng của B 25%.** Tại \(q_B=26\%\), B vẫn có **net +0,8m** nhưng thêm B vào A+F khiến danh mục kém phương án **A+E**. Đây là ví dụ rất quan trọng: **hành động có giá trị dương không nhất thiết được ưu tiên**.

Điểm switch chỉ so hai danh mục đã nêu và đúng khi **các input khác giữ cơ sở**; khi q_B thay mạnh hoặc nguồn lực đổi, phải **chạy lại tất cả tổ hợp khả thi**, không chỉ so hai hàng.

## 25. Tương quan thành công và rủi ro danh mục

Mô hình kỳ vọng dùng \(\sum_iq_iU_i\) vì **giả định lợi ích cộng được**. Trong trường hợp đó, ngay cả khi thành công của A/B/F có tương quan, **tuyến tính của kỳ vọng** vẫn cho:

\[
\mathbb E[U_A I_A+U_B I_B+U_F I_F]
=U_A\mathbb E[I_A]+U_B\mathbb E[I_B]+U_F\mathbb E[I_F].
\]

Nhưng **phân phối downside và xác suất lỗ của danh mục** còn phụ thuộc **tương quan** giữa các biến chỉ báo thành công \(I_i\):

- Một sự cố hệ thống chung có thể khiến A và B cùng không thành công.
- Thành công của một quy trình đối soát có thể hỗ trợ hành động khác (synergy).
- Nếu hai action cùng cứu một booking, **benefits không còn cộng được**, và kể cả **kỳ vọng tổng** phải sửa vì overlap.
- Nếu cost tăng cùng lúc do vendor hoặc lịch triển khai, risk phía chi phí cũng có tương quan.

**Không được tính \(\Pr(\text{A,B,F đều thất bại})=(1-q_A)(1-q_B)(1-q_F)\)** trừ khi giả định độc lập được biện minh. Với chỉ các q biên và chưa có joint distribution, không có con số xác suất loss danh mục đáng tin.
## 26. Giá trị của việc biết thêm trước khi chọn phương án

Một quyết định không chỉ có “làm” và “không làm”; còn có **kiểm chứng rồi mới làm**. Nếu uncertainty quan trọng có thể đảo quyết định, phân tích **value of information** giúp xác định mức chi tối đa *trong mô hình* để học thêm.

Xét **E riêng lẻ**, tách khỏi danh mục và capacity:

- Full-success upside \(U_E=160m\).
- Chi phí tiền mặt \(C_E=35m\) phát sinh dù thành công hay không.
- Xác suất kịch bản thành công giả định \(q_E=0,45\).
- Khi thành công: \(160-35=\boxed{+125m}\).
- Khi không có lợi ích: \(0-35=\boxed{-35m}\).
- Expected net nếu làm E: \(0,45(125)+0,55(-35)=\boxed{+37m}\).

Nếu biết **hoàn hảo trước lúc đầu tư** rằng E sẽ thành công hay thất bại, người quyết định chỉ làm E trong trạng thái thành công:

\[
\mathrm{EV}_{\mathrm{perfect}}
=0,45(125)+0,55\max(0,-35)
=\boxed{56,25m}.
\]

Nếu không biết trước, lựa chọn tốt theo kỳ vọng riêng lẻ là làm E với \(+37m\):

\[
\boxed{\mathrm{EVPI}_{E,\mathrm{standalone}}=56,25-37=19,25m}.
\]

**19,25m chỉ là giới hạn trên về lợi ích kỳ vọng của *thông tin hoàn hảo* trong mô hình nhị phân giả định, khi được quyết định làm/không làm E đúng lúc.** Nó **không** phải số tiền một pilot sẽ tiết kiệm, không gồm cost/delay của nghiên cứu, không phải EVPI của cả danh mục A–F. Nếu mục tiêu là **chọn portfolio tối ưu**, thông tin về E có thể ảnh hưởng lựa chọn A+B+F và giá trị sẽ cần tính lại với constraints.

Nếu nghiên cứu thực có chi phí, kết quả noisy và độ trễ, **EVSI** (expected value of sample information) cần mô hình accuracy và khả năng đổi quyết định sau kết quả. Không được kết luận “pilot đáng làm nếu giá dưới 19,25m” nếu pilot ít khả năng phân biệt trạng thái.

## 27. “Dữ liệu cần thu thêm” là một hành động ưu tiên riêng

Nếu \(q_E=0,45\) chỉ là ý kiến chuyên gia, có thể ưu tiên một **khảo sát vấn đề checkout hoặc pilot đối chứng** trước khi cấp 35m. Nhưng việc học thêm cũng sử dụng tiền, Engineering/Operations days và có thời gian chờ.

Một bảng **learning backlog**:

| Giả định quan trọng | Bằng chứng tối thiểu | Action nếu kết quả bất lợi |
| --- | --- | --- |
| A thực sự cứu 300 booking | Truy dấu error → valid booking, thử retry idempotent trên holdout | Thu hẹp scope hoặc sửa root cause trước |
| B có tác động net lên completed | Randomize eligible requests, không chỉ người đã nhận reminder | Chỉ dùng cho nhóm có uplift và không spam |
| C có 600 bookings incremental | Geo/split experiment và media ledger | Không tăng Paid khi incremental margin sau spend âm |
| D sửa lỗi tồn kho thật | Partner inventory audit + recovery sample | Tránh sửa inventory chưa xác minh |
| E UX tăng completions | A/B trên eligible users, power/ITT, completion maturity | Không scale nếu uplift chưa vượt ngưỡng hoặc guardrail xấu |
| F thực tiết kiệm 700 cases | Finance/Operations chứng minh chi phí tránh được, accuracy/latency | Không auto-refund nếu đối soát sai hoặc không giảm cost thật |

**Ưu tiên đo một giả định** khi nó vừa có tác động tới quyết định vừa có khả năng được làm rõ **trước khi cam kết chi phí không thu hồi**. Không cần đo mọi thứ đạt mức độ chính xác như nhau: với chi phí đã có hóa đơn chắc chắn, giải quyết nhanh hơn một thử nghiệm 90 ngày; với causal uplift mới, cần phương pháp mạnh hơn một buổi phỏng vấn.

## 28. Tách metric đầu ra với metric tác động nhân quả

Ví dụ B “nhắc đối tác phản hồi”:

- **Output:** đã gửi 1.000 reminders.
- **Engagement:** 400 partners đã mở reminder.
- **Intermediate outcome:** tốc độ phản hồi trung vị giảm.
- **Business outcome:** số first requests **thực sự tăng thêm được hoàn tất** nhờ reminder.
- **Economic outcome:** incremental contribution sau chi phí gửi và chi phí vận hành.
- **Guardrail:** opt-out, complaints, đối tác bị quấy rầy, hủy sau xác nhận.

**Không lấy số reminder được gửi làm “impact”.** Nếu chỉ gửi cho đối tác đã sẵn sàng phản hồi, completed có thể cao dù reminder không gây tác động.

Với A:

- **Bug fixed** là output kỹ thuật.
- **Retry success rate** là intermediate.
- **Completed rentals uplift** so với counterfactual là impact.
- **No duplicate charge**, payment reconciliation, latency là hard gates.

Một action có output đúng nhưng outcome không cải thiện nên được **điều chỉnh hoặc dừng** chứ không báo “đã hoàn thành mục tiêu kinh doanh”.

## 29. Phương pháp đo: A/B, diagnostic, audit hay phased rollout?

| Nhóm việc | Thiết kế khả thi | Điều cần kiểm |
| --- | --- | --- |
| **Thanh toán A** | Shadow mode/idempotency tests, staged rollout, holdout khi an toàn và được phép | Không gây double charge; không ngăn fix lỗi nghiêm trọng chỉ để giữ control |
| **Reminder B** | Randomize trên eligible requests/partner cohorts, ITT | Không can thiệp sai đối tượng, suppress duplicates, interference theo partner |
| **Paid C** | Geo-experiment, matched/holdout markets hoặc design hợp lệ | SUTVA/spillover, spend incrementality, seasonality, margin sau spend |
| **Tồn kho D** | Partner audit + staggered rollout hoặc thiết kế phù hợp | Không ngẫu nhiên chặn inventory chính xác gây thiệt hại |
| **Checkout E** | Randomized A/B tại exposure/eligible user với consistency | Sample ratio mismatch, power, treatment leakage, guardrail cancellations |
| **Hoàn cọc F** | Ledger replay/test sandbox, audited shadow run rồi phased deploy | Không làm chậm hoặc sai khoản hoàn; bằng chứng chi phí tránh được |

**Không phải lúc nào A/B cũng được phép.** Nếu có lỗi pháp lý/an toàn cần sửa ngay, không trì hoãn nghĩa vụ vì thiết kế thực nghiệm. Thay vào đó có thể đánh giá hậu can thiệp với phương pháp quan sát phù hợp và trình bày giới hạn.

Cần phân biệt **đơn vị randomization** với **đơn vị phân tích**. Một đối tác có nhiều requests có thể tạo tương quan; khi randomize ở partner, không dùng công thức variance coi mỗi request độc lập mà không xét clustering.

## 30. Một kết quả có ý nghĩa thống kê vẫn có thể không đủ đáng làm

Giả sử sau một pilot E, chênh \(\hat\Delta\) completed/session khác 0 về thống kê nhưng expected incremental contribution trên 90 ngày chỉ **10m**, thấp hơn cash cost **35m**. Khi ấy, bằng chứng causal “UX giúp tỷ lệ chuyển đổi tăng một lượng nhỏ” **không đồng nghĩa** “mở rộng mang net benefit”.

Khuyến nghị cần nối:

\[
\text{Causal lift}
\rightarrow \text{qualified volume}
\rightarrow \text{incremental completions}
\rightarrow \text{margin}
\rightarrow \text{cost \& guardrails}
\rightarrow \text{decision}.
\]

Ngược lại, một point estimate rất lớn nhưng CI rộng bao trùm cả lỗ và lãi cũng chưa đủ để chi tiêu vượt ngân sách. **Significance, magnitude, uncertainty, practicality** phải có tên riêng.

**Một ngưỡng quyết định có thể tiền đăng ký:** rollout E nếu lower-bound plausible benefit trừ cash cost đủ dương trong phân khúc mục tiêu, không có guardrail vi phạm, đủ năng lực và giá trị danh mục vượt phương án thay thế. Đây là quy tắc minh họa; ngưỡng chính thức phải do decision owner, Finance và Trust đồng thuận.

## 31. Thay vì một “confidence score”, dùng bảng niềm tin có cấu trúc

“Chúng tôi tin E 80%” thường mơ hồ: 80% là **xác suất thành công**, xác suất dữ liệu đúng, hay **độ tin cậy về mặt chuyên môn**?

Thay bằng bảng:

| Mệnh đề | Trạng thái | Cần gì để nâng độ tin cậy? |
| --- | --- | --- |
| Có bao nhiêu eligible checkout sessions? | **Chưa xác minh** trong ca | Event-level cohort QA và full maturity |
| UX variant tăng completed rate không? | **Giả thuyết nhân quả** | Randomized trial có power/CI |
| Nếu thành công có 800 bookings tăng thêm? | **Upside scenario** | Causal lift × eligible volume, test transportability |
| Margin 200k/booking đúng không? | **Giả định kinh tế** | Finance ledger theo channel/asset mix |
| Cash cost 35m có chắc? | **Ước tính** | Vendor quote, salary/opportunity costs, run-rate |
| \(q_E=0,45\) | **Xác suất chủ quan** | Calibration với reference class, sensitivity |
| E nằm trong portfolio tốt nhất? | **Không** ở baseline | Rerun constrained choice với constraints và gates |

Nếu có **credible ranges** từ dữ liệu, báo cùng sources, date, sample size, dependency; không ép uncertainty của nhiều đại lượng vào một số 0,8 duy nhất.

## 32. Overlap giữa action A/B/D/E: kiểm từ raw booking IDs trước khi cộng uplift

Một booking không được tính thành **bốn bookings cứu được** chỉ vì nó đi qua các trạng thái checkout, payment retry, partner response và supply.

Ví dụ nếu A và B cùng tuyên bố đã cứu một booking:

\[
\text{incremental bookings}_{A\cup B}
\ne \text{bookings}_A+\text{bookings}_B
\]

trừ khi có bằng chứng hai tập không giao nhau hoặc phương pháp nhận dạng causal cho incremental effect của từng treatment trong tổ hợp.

Các cách xử lý:

1. **Mutually exclusive action assignment** theo `primary_loss_reason` được xác định trước treatment.
2. **Factorial experiment** khi hai can thiệp có thể đồng thời áp trên đơn vị giống nhau, ước lượng interaction.
3. **Sequential rollout** với randomization/holdout, nếu thiết kế tránh selection bias.
4. Mô hình **contribution shared attribution** có contract rõ, không cộng attribution percentages như causal lift.
5. Dùng **lower-bound/discount overlap** nếu chưa đủ bằng chứng, ghi rõ nó là sensitivity assumption.

Trong bài đang dùng giả định **disjoint impact cohorts** để ra kết quả portfolio A+B+F. Trong môi trường thật, nếu overlap có thật, phải viết lại benefit model hoặc đưa nhóm hành động vào quan hệ không cùng triển khai; **không được giữ 138,5m như kết luận chắc chắn**.

## 33. Dependencies và mutual exclusion trong mô hình danh mục

Không phải mọi action độc lập. Ví dụ:

- B có thể chỉ hoạt động sau khi hệ thống gửi reminder đã qua privacy gate.
- F yêu cầu refund ledger reconciliation trước tự động hóa.
- E có thể cần A sửa lỗi payment để đo UX không bị nhiễu bởi bug.
- Hai trải nghiệm checkout có thể **loại trừ lẫn nhau** trên cùng population.
- D và B có thể dùng chung đối tác hỗ trợ, gây bottleneck triển khai dù person-days tổng còn.

Trong mô hình nhị phân có thể thêm:

\[
x_B\le x_A
\quad \text{nếu B thật sự cần A},
\]

\[
x_D+x_E\le1
\quad\text{nếu D và E thực sự loại trừ nhau},
\]

nhưng **không tự áp những ràng buộc này vào ca** nếu nghiệp vụ chưa xác minh: chúng sẽ làm đổi optimum. Ví dụ ở đây **không đặt B phụ thuộc A**, vì chúng thuộc hai workstreams tách biệt; điều kiện đó chỉ được nêu như kỹ thuật khi thật sự tồn tại.

**Dependencies về lịch** có thể khó hơn một bất đẳng thức: việc cần làm A trước B một tháng làm thay đổi kỳ phát sinh lợi ích và chi phí, do đó tính lợi ích 90 ngày ở cùng một mức giả định có thể quá lạc quan.

## 34. Thử phản chứng khuyến nghị A+B+F

Đặt câu hỏi **“Khi nào chính kết luận của chúng ta sai?”**:

- Nếu nguồn lỗi thanh toán đã được sửa ở chỗ khác, \(U_A\) thực thấp hơn 120m.
- Nếu reminder tạo complaints hơn là completions, q_B có thể không vượt điểm hòa vốn.
- Nếu F không giảm nhu cầu human review hoặc làm lỗi refund, cost saving 70m có thể không tồn tại và gate fail.
- Nếu A/B cùng tác động một booking, 200,5m expected gross của danh mục có thể **bị thổi phồng**.
- Nếu vendor cost tăng 20%, budget 65m sẽ bị vi phạm ngay cả khi expected net vẫn dương.
- Nếu Operations không có đủ 24 ngày trong cùng lịch, person-days tổng không bảo đảm triển khai.
- Nếu Paid campaigns bị thay đổi cùng thời điểm, measured uplift thiếu control có thể bị confounded.
- Nếu cost/per-unit chỉ là allocated average, marginal saving thực có thể thấp hơn.
- Nếu lợi ích chỉ xuất hiện sau tháng 3/2027, kỳ 90 ngày không thể ghi nhận đầy đủ.

**Một khuyến nghị có căn cứ phải cung cấp cơ chế bị bác bỏ**, không chỉ điều kiện để thành công. Những câu hỏi này giúp chọn audit, thử nghiệm và decision gates trước khi quyết định.

## 35. Giai đoạn thực hiện đề xuất: từ ưu tiên mô hình sang triển khai có kiểm soát

Một roadmap **minh họa, không phải lịch đã được phê duyệt**:

| Pha | Hành động | Gate để chuyển pha | Chủ sở hữu đề xuất |
| --- | --- | --- | --- |
| **P0: Trước cam kết** | Kiểm payment/refund safety, source/ledger QA, đối soát cash estimates, đặt stop rule | Gate A/B/F PASS và đủ budget/capacity | Product + Finance + Trust/Operations |
| **P1: Thu hẹp vấn đề** | Phân tầng lỗi thanh toán, request aging, refund manual work | Có unique opportunity denominators, evidence maturity | Analytics + Engineering + Operations |
| **P2: Chạy thử** | Shadow/staged A và F, random or controlled B khi phù hợp | Không double charge/refund violation, complaint/SLA pass | Engineering + Product + Trust |
| **P3: Phê duyệt scale** | So benefit/cost và uncertainty với alternative portfolio | Budget ≤65m, Eng≤30, Ops≤30, owner ký | Product lead + Finance |
| **P4: Đo và điều chỉnh** | Đối soát actual outcomes, expense ledger, stop/rollback nếu cần | Có after-action report và next decision | Analytics + functional owners |

**Không thể cam kết P1 trong “hai ngày” khi chưa biết tốc độ dữ liệu**, cũng không thể tự tuyên bố pilot đã chạy. Hãy dùng gate dựa trên **điều kiện hoàn thành và thời gian dữ liệu có thể mature**, rồi người điều hành bổ sung lịch.

Bảng roadmap phải liên kết được với cash và person-days: nếu hoạt động QA/pilot chưa tính trong action effort/cost giả định, cần **cập nhật input trước khi gọi danh mục khả thi**. Không gắn thêm giai đoạn miễn phí trong thực tế.
## 36. Python/pandas: dựng sáu action từ cùng một bảng giả định

Các đoạn Python từ mục 36–40 chạy **theo thứ tự trong một phiên**, cần Python 3, NumPy và pandas. Không sử dụng dữ liệu, hệ thống hoặc API nội bộ. Tất cả tiền biểu diễn bằng **triệu VND/90 ngày**, tránh lẫn 120 (triệu) với 120.000.000 (VND).

~~~python
import itertools
import math
import numpy as np
import pandas as pd

actions = pd.DataFrame([
    # id, action, target_cases, unit_gain_vnd,
    # upside_m_vnd, q_subjective, setup_m, run_m, eng_days, ops_days
    ("A","Payment retry",300,400_000,120,.80,20,5,12,4),
    ("B","Partner reminder",400,200_000,80,.65,12,8,6,12),
    ("C","Paid acquisition",600,300_000,180,.40,10,130,8,8),
    ("D","Availability sync",550,200_000,110,.60,22,10,4,22),
    ("E","Checkout UX",800,200_000,160,.45,30,5,18,8),
    ("F","Refund reconciliation",700,100_000,70,.75,10,7,8,8),
],columns=[
    "id","action","target_cases","unit_gain_vnd",
    "upside_m","q","setup_m","run_m","eng_days","ops_days"
])

assert actions["id"].tolist() == list("ABCDEF")
assert not actions["id"].duplicated().any()
assert len(actions) == 6
assert actions["q"].between(0,1).all()
assert (actions[[
    "target_cases","unit_gain_vnd","upside_m",
    "setup_m","run_m","eng_days","ops_days"
]] >= 0).all().all()

# The full-success upside comes from the same unit-economic bridge.
assert np.allclose(
    actions["target_cases"]*actions["unit_gain_vnd"]/1e6,
    actions["upside_m"]
)

actions["cash_m"] = actions["setup_m"]+actions["run_m"]
actions["expected_benefit_m"] = actions["q"]*actions["upside_m"]
actions["net_m"] = actions["expected_benefit_m"]-actions["cash_m"]
actions["benefit_cost_ratio"] = (
    actions["expected_benefit_m"]/actions["cash_m"]
)
actions["net_cost_ratio"] = actions["net_m"]/actions["cash_m"]
actions["q_break_even"] = actions["cash_m"]/actions["upside_m"]

expected_net = [71,32,-68,34,37,35.5]
assert np.allclose(actions["net_m"],expected_net)
assert np.allclose(actions["cash_m"],[25,20,140,32,35,17])
assert np.allclose(
    actions["expected_benefit_m"],[96,52,72,66,72,52.5]
)
assert np.allclose(
    actions["q_break_even"],
    [25/120,20/80,140/180,32/110,35/160,17/70]
)
print(actions.to_string(index=False))
~~~

**Cần hiểu rõ `q` và `upside_m` là giả định**, không phải xác suất lấy từ dữ liệu thật. Mã tái lập phép tính **không làm chúng trở thành bằng chứng**. Đơn vị `target_cases` ở F là manual refund reconciliation cases, không phải đơn thuê tăng thêm.

## 37. Python: so các ranking và các bottleneck

~~~python
single_action_rank = actions.sort_values(
    "net_m",ascending=False
)[["id","net_m","cash_m","eng_days","ops_days"]]
assert single_action_rank["id"].tolist() == list("AEFDBC")

cash_efficiency = actions.sort_values(
    "net_cost_ratio",ascending=False
)[["id","net_cost_ratio"]]
assert cash_efficiency["id"].tolist() == list("AFBDEC")

# Heuristic: expected gross benefit per engineering day.
# NOT a RICE confidence score or a decision objective.
actions["gross_benefit_per_eng_day"] = (
    actions["expected_benefit_m"]/actions["eng_days"]
)
engineering_efficiency = (
    actions.sort_values(
        "gross_benefit_per_eng_day",ascending=False
    )[["id","gross_benefit_per_eng_day"]]
)

a = actions.set_index("id")
assert np.isclose(a.loc["A","gross_benefit_per_eng_day"],8)
assert np.isclose(a.loc["B","gross_benefit_per_eng_day"],52/6)
assert np.isclose(a.loc["F","gross_benefit_per_eng_day"],52.5/8)
assert a.loc["B","gross_benefit_per_eng_day"] > (
    a.loc["A","gross_benefit_per_eng_day"]
)
assert a.loc["A","net_m"] > a.loc["B","net_m"]

print("Rank by modeled net:",single_action_rank)
print("Rank by net/cash:",cash_efficiency)
print("Rank by expected gross per engineering day:",
      engineering_efficiency)
~~~

A đứng đầu theo net value, B hơn A theo **gross benefit per Engineering day**, F vượt B theo **net/cash**, nhưng đó là các câu hỏi khác nhau. Không cho một metric tỷ lệ quyết định một portfolio có **ba constraints**.

## 38. Python: liệt kê đủ 64 danh mục và xác minh optimum

Với chỉ sáu action, brute-force enumeration là cách **rõ ràng và đáng tin** hơn một heuristic “lấy từ trên xuống”. Đây là kiểm thử cho bài học, không khẳng định cách brute force sẽ hiệu quả với hàng ngàn actions.

~~~python
CASH_CAP_M = 65.0
ENG_CAP_DAYS = 30.0
OPS_CAP_DAYS = 30.0

def enumerate_portfolios(frame, cash_cap=CASH_CAP_M,
                         eng_cap=ENG_CAP_DAYS,
                         ops_cap=OPS_CAP_DAYS,
                         disallowed=()):
    rows = []
    for bits in itertools.product([0,1],repeat=len(frame)):
        chosen = frame.loc[np.array(bits,dtype=bool)]
        ids = "".join(chosen["id"].tolist())
        cash = float(chosen["cash_m"].sum())
        eng = float(chosen["eng_days"].sum())
        ops = float(chosen["ops_days"].sum())
        value = float(chosen["net_m"].sum())
        allowed = all(x not in ids for x in disallowed)
        feasible = (
            allowed and cash<=cash_cap
            and eng<=eng_cap and ops<=ops_cap
        )
        rows.append({
            "ids":ids or "(none)",
            "cash_m":cash,
            "eng_days":eng,
            "ops_days":ops,
            "expected_net_m":value,
            "feasible":feasible,
        })
    return pd.DataFrame(rows)

portfolios = enumerate_portfolios(actions)
assert len(portfolios) == 64
feasible = (
    portfolios.loc[portfolios["feasible"]]
    .sort_values(
        ["expected_net_m","cash_m"],
        ascending=[False,True]
    ).reset_index(drop=True)
)
assert len(feasible) == 15
assert feasible.loc[0,"ids"] == "ABF"
assert np.isclose(feasible.loc[0,"cash_m"],62)
assert np.isclose(feasible.loc[0,"eng_days"],26)
assert np.isclose(feasible.loc[0,"ops_days"],24)
assert np.isclose(feasible.loc[0,"expected_net_m"],138.5)
assert feasible.loc[1,"ids"] == "AE"
assert np.isclose(feasible.loc[1,"expected_net_m"],108)
assert not portfolios.loc[
    portfolios["ids"]=="C","feasible"
].any()

print("Number of all subsets:",len(portfolios))
print("Number of feasible subsets:",len(feasible))
print(feasible.head(10).to_string(index=False))
~~~

Giá trị của **64 tổ hợp** chỉ đúng khi action selection là **0 hoặc 1**, không triển khai một phần, không phụ thuộc tiến độ và không cộng trùng benefit. Thực tế có thể cần mixed-integer programming, scheduling hoặc stochastic optimization; đừng bọc mô hình đơn giản bằng một solver phức tạp rồi tuyên bố nó đủ điều kiện vận hành.

## 39. Python: test hard gates, reserve và điểm chuyển portfolio

~~~python
# 1) F not approved by refund/safety controls:
no_F = enumerate_portfolios(actions,disallowed=("F",))
best_no_F = (
    no_F.loc[no_F["feasible"]]
    .sort_values("expected_net_m",ascending=False)
    .iloc[0]
)
assert best_no_F["ids"] == "AE"
assert np.isclose(best_no_F["expected_net_m"],108)

# 2) Reserve 10% of the TOTAL 65m budget:
budget_after_reserve = CASH_CAP_M*(1-.10)
assert np.isclose(budget_after_reserve,58.5)
reserved = enumerate_portfolios(
    actions,cash_cap=budget_after_reserve
)
best_reserved = (
    reserved.loc[reserved["feasible"]]
    .sort_values("expected_net_m",ascending=False)
    .iloc[0]
)
assert best_reserved["ids"] == "AF"
assert np.isclose(best_reserved["expected_net_m"],106.5)
assert np.isclose(best_reserved["cash_m"],42)

# 3) A lower q for B changes the optimum even when B net stays >0.
scenario_q_b = actions.copy()
idx_b = scenario_q_b["id"].eq("B")
scenario_q_b.loc[idx_b,"q"] = .26
scenario_q_b["expected_benefit_m"] = (
    scenario_q_b["q"]*scenario_q_b["upside_m"]
)
scenario_q_b["net_m"] = (
    scenario_q_b["expected_benefit_m"]-scenario_q_b["cash_m"]
)
b_net = scenario_q_b.loc[idx_b,"net_m"].iloc[0]
assert np.isclose(b_net,.8)

sensitivity_portfolios = enumerate_portfolios(scenario_q_b)
best_low_q = (
    sensitivity_portfolios.loc[sensitivity_portfolios["feasible"]]
    .sort_values("expected_net_m",ascending=False)
    .iloc[0]
)
assert best_low_q["ids"] == "AE"
assert np.isclose(best_low_q["expected_net_m"],108)

q_b_switch = (108-(71+35.5-20))/80
assert np.isclose(q_b_switch,.26875)
assert np.isclose(71+(80*.26-20)+35.5,107.3)

print("No F due to safety gate:",best_no_F.to_dict())
print("10% reserve:",best_reserved.to_dict())
print("q_B at 26%:",best_low_q.to_dict())
print("q_B switching threshold:",q_b_switch)
~~~

**Điểm chuyển \(q_B=26,875\%\)** là kết quả **trong model**. Khi điều chỉnh giả định, cần **chạy lại mọi danh mục**, không áp kết luận vĩnh viễn rằng A+E sẽ thắng ở mọi q thấp.

## 40. Python: kiểm chi phí vượt cap, stress scenario và EVPI của E riêng lẻ

~~~python
selected = actions.loc[actions["id"].isin(["A","B","F"])]

base_portfolio_cash = float(selected["cash_m"].sum())
base_portfolio_benefit = float(
    selected["expected_benefit_m"].sum()
)
base_portfolio_net = float(selected["net_m"].sum())

assert np.isclose(base_portfolio_cash,62)
assert np.isclose(base_portfolio_benefit,200.5)
assert np.isclose(base_portfolio_net,138.5)

cost_up_20 = base_portfolio_cash*1.20
net_if_cost_up_20 = base_portfolio_benefit-cost_up_20
assert np.isclose(cost_up_20,74.4)
assert np.isclose(net_if_cost_up_20,126.1)
assert cost_up_20 > CASH_CAP_M

# Severe conditional scenario, NOT a confidence interval:
severe_benefit = .30*120+.20*80+.30*70
severe_cash = base_portfolio_cash*1.50
severe_net = severe_benefit-severe_cash
assert np.isclose(severe_benefit,73)
assert np.isclose(severe_cash,93)
assert np.isclose(severe_net,-20)

# Perfect-information calculation for the standalone E decision.
success_net_E = 160-35  # +125m if full upside realized
failure_net_E = 0-35    # -35m if no benefit
expected_E = .45*success_net_E+.55*failure_net_E
perfect_info_E = .45*max(0,success_net_E)+.55*max(0,failure_net_E)
evpi_E = perfect_info_E-max(0,expected_E)

assert np.isclose(expected_E,37)
assert np.isclose(perfect_info_E,56.25)
assert np.isclose(evpi_E,19.25)

print({
    "base_ABF_expected_net_m":base_portfolio_net,
    "cost_plus_20pct_m":cost_up_20,
    "net_after_cost_plus_20pct_m":net_if_cost_up_20,
    "budget_breached":cost_up_20>CASH_CAP_M,
    "severe_scenario_net_m":severe_net,
    "standalone_E_EVPI_m":evpi_E,
})
~~~

**Không dùng \(EVPI_E=19,25m\) làm “ngân sách tối đa cho pilot E” khi còn các danh mục thay thế và chi phí/công suất nghiên cứu.** EVPI là giới hạn trên lý tưởng của thông tin hoàn hảo cho *một quyết định standalone được định nghĩa hẹp*.
## 41. Base R: tái lập expected value, chi phí và ngưỡng \(q\)

Đoạn R **tự chứa, không dùng package ngoài**. Mã là mô hình bài tập, không đọc dữ liệu sản xuất. Chạy từ mục 41 sang 42 trong cùng phiên.

~~~r
actions <- data.frame(
  id=c("A","B","C","D","E","F"),
  target_cases=c(300,400,600,550,800,700),
  unit_gain_vnd=c(400000,200000,300000,200000,200000,100000),
  q=c(.80,.65,.40,.60,.45,.75),
  setup_m=c(20,12,10,22,30,10),
  run_m=c(5,8,130,10,5,7),
  eng=c(12,6,8,4,18,8),
  ops=c(4,12,8,22,8,8),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(actions)==6,
  identical(actions$id,LETTERS[1:6]),
  !anyDuplicated(actions$id),
  all(actions$q>=0 & actions$q<=1),
  all(actions$setup_m>=0 & actions$run_m>=0),
  all(actions$eng>=0 & actions$ops>=0)
)

actions$U <- actions$target_cases*actions$unit_gain_vnd/1e6
actions$cash <- actions$setup_m+actions$run_m
actions$expected_benefit <- actions$q*actions$U
actions$net <- actions$expected_benefit-actions$cash
actions$breakeven_q <- actions$cash/actions$U

stopifnot(
  isTRUE(all.equal(actions$U,c(120,80,180,110,160,70))),
  isTRUE(all.equal(actions$cash,c(25,20,140,32,35,17))),
  isTRUE(all.equal(
    actions$expected_benefit,c(96,52,72,66,72,52.5)
  )),
  isTRUE(all.equal(actions$net,c(71,32,-68,34,37,35.5))),
  isTRUE(all.equal(
    actions$breakeven_q,c(25/120,20/80,140/180,
                          32/110,35/160,17/70)
  ))
)

print(actions)
~~~

`all.equal` được dùng thay cho so sánh `==` khi có số thực để tránh false negative do floating-point. Bảng xác thực **tính toán**, không xác thực nguồn của \(q,U,C\).

## 42. Base R: liệt kê đủ danh mục, tái ưu tiên khi điều kiện đổi

~~~r
bits <- expand.grid(
  rep(list(c(0,1)),nrow(actions)),
  KEEP.OUT.ATTRS=FALSE,
  stringsAsFactors=FALSE
)
names(bits) <- actions$id
M <- as.matrix(bits)
stopifnot(nrow(M)==64,ncol(M)==6)

portfolio <- data.frame(
  ids=apply(M,1,function(row) {
    chosen <- actions$id[row==1]
    if (length(chosen)==0) "(none)" else paste(chosen,collapse="")
  }),
  cash=as.vector(M%*%actions$cash),
  eng=as.vector(M%*%actions$eng),
  ops=as.vector(M%*%actions$ops),
  net=as.vector(M%*%actions$net),
  stringsAsFactors=FALSE
)
portfolio$feasible <- with(
  portfolio,cash<=65 & eng<=30 & ops<=30
)
stopifnot(sum(portfolio$feasible)==15)

pick_best <- function(values,eligible) {
  candidates <- which(eligible)
  if (length(candidates)==0) return(NA_integer_)
  candidates[which.max(values[candidates])]
}

winner <- pick_best(portfolio$net,portfolio$feasible)
stopifnot(
  portfolio$ids[winner]=="ABF",
  portfolio$cash[winner]==62,
  portfolio$eng[winner]==26,
  portfolio$ops[winner]==24,
  isTRUE(all.equal(portfolio$net[winner],138.5))
)

# F cannot be deployed until refund safety/reconciliation gate passes:
without_F <- portfolio$feasible & M[,"F"]==0
best_no_F <- pick_best(portfolio$net,without_F)
stopifnot(
  portfolio$ids[best_no_F]=="AE",
  portfolio$net[best_no_F]==108
)

# Cash commitment cap after reserving 10% of total budget:
with_reserve <- portfolio$feasible & portfolio$cash<=58.5
best_reserve <- pick_best(portfolio$net,with_reserve)
stopifnot(
  portfolio$ids[best_reserve]=="AF",
  isTRUE(all.equal(portfolio$net[best_reserve],106.5))
)

# B q decreases from .65 to .26.
changed_net <- actions$net
changed_net[actions$id=="B"] <- .26*80-20
new_value <- as.vector(M%*%changed_net)
best_q_B_26pct <- pick_best(new_value,portfolio$feasible)
stopifnot(
  isTRUE(all.equal(changed_net[actions$id=="B"],.8)),
  portfolio$ids[best_q_B_26pct]=="AE",
  isTRUE(all.equal(new_value[best_q_B_26pct],108))
)

print(portfolio[order(-portfolio$net),][1:10,])
print(list(
  base=portfolio$ids[winner],
  refund_gate_fail=portfolio$ids[best_no_F],
  reserve_10pct=portfolio$ids[best_reserve],
  q_B_26pct=portfolio$ids[best_q_B_26pct]
))
~~~

**Kiểm được từng dòng danh mục** quan trọng hơn chỉ in “ABF”. Nếu cap, hard gate hoặc assumptions đổi, rerun trên **tất cả 64 tập lựa chọn**.

## 43. PostgreSQL: tính từng action không cần bảng production

Truy vấn **PostgreSQL tự chứa**; `numeric` bảo đảm phép nhân xác suất và VND không bị cắt phần thập phân.

~~~sql
WITH actions (
  id,target_cases,unit_gain_vnd,q,
  setup_m,run_m,eng_days,ops_days
) AS (
  VALUES
    ('A',300::numeric,400000::numeric,0.80::numeric,
      20::numeric,5::numeric,12,4),
    ('B',400::numeric,200000::numeric,0.65::numeric,
      12::numeric,8::numeric,6,12),
    ('C',600::numeric,300000::numeric,0.40::numeric,
      10::numeric,130::numeric,8,8),
    ('D',550::numeric,200000::numeric,0.60::numeric,
      22::numeric,10::numeric,4,22),
    ('E',800::numeric,200000::numeric,0.45::numeric,
      30::numeric,5::numeric,18,8),
    ('F',700::numeric,100000::numeric,0.75::numeric,
      10::numeric,7::numeric,8,8)
),
metrics AS (
  SELECT
    id,q,setup_m,run_m,eng_days,ops_days,
    target_cases*unit_gain_vnd/1000000 AS upside_m,
    setup_m+run_m AS cash_m
  FROM actions
)
SELECT
  id,upside_m,q,cash_m,eng_days,ops_days,
  q*upside_m AS expected_benefit_m,
  q*upside_m-cash_m AS expected_net_m,
  ROUND(cash_m/NULLIF(upside_m,0),6) AS q_break_even,
  ROUND(
    (q*upside_m-cash_m)/NULLIF(cash_m,0),4
  ) AS modeled_net_to_cash
FROM metrics
ORDER BY id;
~~~

Kỳ vọng expected net theo A–F: **+71, +32, −68, +34, +37, +35,5 triệu VND**. Đây là model outputs, không phải Finance actual.

## 44. PostgreSQL: liệt kê 64 subset bằng bitmask, lấy danh mục khả thi

PostgreSQL hỗ trợ toán tử dịch bit `>>` và AND bit `&` trên integers. Mỗi `mask` từ 0 đến 63 biểu diễn sáu quyết định 0–1.

~~~sql
WITH src (id,u,q,setup,run,eng,ops) AS (
  VALUES
    ('A',120::numeric,0.80::numeric,20::numeric,5::numeric,12,4),
    ('B', 80::numeric,0.65::numeric,12::numeric,8::numeric,6,12),
    ('C',180::numeric,0.40::numeric,10::numeric,130::numeric,8,8),
    ('D',110::numeric,0.60::numeric,22::numeric,10::numeric,4,22),
    ('E',160::numeric,0.45::numeric,30::numeric,5::numeric,18,8),
    ('F', 70::numeric,0.75::numeric,10::numeric,7::numeric,8,8)
),
indexed AS (
  SELECT
    id,u,q,setup,run,eng,ops,
    (ROW_NUMBER() OVER(ORDER BY id)-1)::int AS idx
  FROM src
),
masks AS (
  SELECT generate_series(0,63)::int AS mask
),
portfolio AS (
  SELECT
    m.mask,
    COALESCE(
      STRING_AGG(a.id,'' ORDER BY a.idx)
        FILTER (WHERE ((m.mask >> a.idx) & 1)=1),
      '(none)'
    ) AS ids,
    SUM((a.setup+a.run)*((m.mask >> a.idx) & 1))
      AS cash_m,
    SUM(a.eng*((m.mask >> a.idx) & 1)) AS eng_days,
    SUM(a.ops*((m.mask >> a.idx) & 1)) AS ops_days,
    SUM(
      (a.q*a.u-a.setup-a.run)*((m.mask >> a.idx) & 1)
    ) AS expected_net_m
  FROM masks AS m
  CROSS JOIN indexed AS a
  GROUP BY m.mask
),
feasible AS (
  SELECT *
  FROM portfolio
  WHERE cash_m<=65 AND eng_days<=30 AND ops_days<=30
)
SELECT
  ids,cash_m,eng_days,ops_days,expected_net_m,
  COUNT(*) OVER () AS feasible_portfolio_count
FROM feasible
ORDER BY expected_net_m DESC,cash_m ASC
LIMIT 10;
~~~

Kết quả cần có **`feasible_portfolio_count=15`**, hàng đầu **A+B+F**, cash **62**, Eng **26**, Ops **24**, expected net **138,5m**; hàng thứ hai **A+E**, cash **60**, Eng **30**, Ops **12**, expected net **108m**.

**Không được bỏ `GROUP BY m.mask` hoặc nhân actions vào một bảng results khác rồi cộng vô điều kiện**. Một mask cho đúng một danh mục và sáu dòng action trong `CROSS JOIN`; ngoài thiết kế này, raw join có thể nhân tiền và số ngày.

## 45. PostgreSQL: bốn chế độ ra quyết định, mỗi chế độ giải lại toàn bộ portfolio

Truy vấn độc lập dưới đây áp dụng các **scenario chính sách**: cơ sở, dự phòng 10%, F không qua hard gate, và \(q_B\) chỉ còn 26%. Cả bốn đều **giải lại toàn bộ danh mục**, không chỉ so hai hành động.

~~~sql
WITH src (id,u,q,setup,run,eng,ops) AS (
  VALUES
    ('A',120::numeric,0.80::numeric,20::numeric,5::numeric,12,4),
    ('B', 80::numeric,0.65::numeric,12::numeric,8::numeric,6,12),
    ('C',180::numeric,0.40::numeric,10::numeric,130::numeric,8,8),
    ('D',110::numeric,0.60::numeric,22::numeric,10::numeric,4,22),
    ('E',160::numeric,0.45::numeric,30::numeric,5::numeric,18,8),
    ('F', 70::numeric,0.75::numeric,10::numeric,7::numeric,8,8)
),
indexed AS (
  SELECT
    s.*,
    (ROW_NUMBER() OVER(ORDER BY id)-1)::int AS idx
  FROM src AS s
),
scenarios (scenario,cash_cap,q_b,allow_f) AS (
  VALUES
    ('Base',65::numeric,0.65::numeric,1),
    ('Reserve_10pct',58.5::numeric,0.65::numeric,1),
    ('F_hard_gate_FAIL',65::numeric,0.65::numeric,0),
    ('B_q_26pct',65::numeric,0.26::numeric,1)
),
portfolio AS (
  SELECT
    s.scenario,s.cash_cap,s.allow_f,m.mask,
    COALESCE(
      STRING_AGG(a.id,'' ORDER BY a.idx)
        FILTER (WHERE ((m.mask >> a.idx)&1)=1),
      '(none)'
    ) AS ids,
    SUM((a.setup+a.run)*((m.mask>>a.idx)&1)) AS cash_m,
    SUM(a.eng*((m.mask>>a.idx)&1)) AS eng_days,
    SUM(a.ops*((m.mask>>a.idx)&1)) AS ops_days,
    SUM(
      (
        (CASE WHEN a.id='B' THEN s.q_b ELSE a.q END)*a.u
        -a.setup-a.run
      )*((m.mask>>a.idx)&1)
    ) AS expected_net_m,
    MAX(
      CASE WHEN a.id='F' THEN ((m.mask>>a.idx)&1) ELSE 0 END
    ) AS includes_f
  FROM scenarios AS s
  CROSS JOIN generate_series(0,63) AS m(mask)
  CROSS JOIN indexed AS a
  GROUP BY s.scenario,s.cash_cap,s.allow_f,m.mask
),
eligible AS (
  SELECT *
  FROM portfolio
  WHERE cash_m<=cash_cap
    AND eng_days<=30
    AND ops_days<=30
    AND (allow_f=1 OR includes_f=0)
),
ranked AS (
  SELECT *,
    ROW_NUMBER() OVER(
      PARTITION BY scenario
      ORDER BY expected_net_m DESC,cash_m ASC
    ) AS rank_within_scenario
  FROM eligible
)
SELECT
  scenario,ids,cash_m,eng_days,ops_days,expected_net_m
FROM ranked
WHERE rank_within_scenario=1
ORDER BY scenario;
~~~

Kết quả cần đối soát:

| Scenario | Optimum | Cash (m) | Eng | Ops | Modeled net (m) |
| --- | --- | ---: | ---: | ---: | ---: |
| **Base** | **A+B+F** | **62** | **26** | **24** | **138,5** |
| **Reserve_10pct** | **A+F** | **42** | **20** | **12** | **106,5** |
| **F_hard_gate_FAIL** | **A+E** | **60** | **30** | **12** | **108,0** |
| **B_q_26pct** | **A+E** | **60** | **30** | **12** | **108,0** |

**Kết quả SQL chỉ đúng trong dữ liệu hư cấu**. Một optimizer không thể chứng minh q của B là 65%, chi phí cash không đổi hay compliance của F đã PASS. Mô hình giỏi đến đâu vẫn bị giới hạn bởi dữ liệu và assumptions.
## 46. Pareto, điểm số và sự đánh đổi giữa các mục tiêu

Nếu chỉ so **một** hành động tại một thời điểm, A có net cao hơn E, cash thấp hơn E, Eng và Ops cũng thấp hơn E trong ca:

| Input | A | E |
| --- | ---: | ---: |
| Net modeled | +71m | +37m |
| Cash | 25m | 35m |
| Eng | 12 | 18 |
| Ops | 4 | 8 |

Theo bốn tiêu chí này, A **trội hơn E** khi phải chọn **một trong hai**. Nhưng **không được xóa E khỏi toàn bộ bài toán danh mục**: A và E giải quyết **hai vấn đề khác nhau**, có thể triển khai cùng nhau. Nếu A đã được chọn, việc “thay E bằng A lần nữa” không khả thi do \(x_A\le1\). Danh mục A+E vẫn có giá trị +108m và trở thành lựa chọn tốt nhất khi F không được phép triển khai.

So F với B:

- F có cash **17m** thấp hơn B **20m** và net **35,5m** cao hơn **32m**.
- F dùng Ops **8 ngày**, ít hơn B **12 ngày**.
- Nhưng F dùng Eng **8 ngày**, **nhiều hơn B 6 ngày**.

Vì vậy F **không trội B về mọi nguồn lực**; lựa chọn phụ thuộc bottleneck.

Nếu tổ chức dùng **weighted scoring** thay vì tiền, cần công bố:

\[
S_i=\sum_j w_j s_{ij},
\qquad
w_j\ge0,\quad \sum_j w_j=1.
\]

Ở đây \(s_{ij}\) là score của một tiêu chí đã chuẩn hóa, **không phải giá trị ước lượng**. Việc tăng trọng số “delivery ease” hay “risk” có thể làm thứ tự thay đổi. Công bố rõ:

1. Ai đặt trọng số, khi nào và cho mục đích gì?
2. Mỗi score có evidence/source hay chỉ ý kiến?
3. Có tiêu chí nào **bắt buộc PASS** không được lấy điểm khác bù?
4. Có tính “confidence” hai lần khi \(\widehat B=qU\) đã xác suất hóa?
5. Có chạy **weight sensitivity** để xem kết luận đảo ở đâu không?
6. Khi có tiền và person-days, tại sao không giải **constrained portfolio** trước?

**Kết luận:** ma trận/scorecard dùng để **giải thích trade-off**, nhưng khi bài toán cho phép định lượng giá trị và constraints, quyết định cuối cần thể hiện **phương án khả thi** và **điều kiện giữ lựa chọn**.

## 47. Mẫu memo khuyến nghị có căn cứ

> **Chủ đề:** Ưu tiên danh mục cải thiện thuê tài sản trong 90 ngày từ 01/01 đến 31/03/2027.  
> **Câu hỏi quyết định:** Với cash cap **65m VND**, Engineering **30** ngày và Operations **30** ngày, nên dành nguồn lực cho hành động nào để tạo đóng góp tăng thêm, không vi phạm quyền lợi khách/đối tác?  
> **Bộ giả định:** Sáu action A–F với upside, xác suất đạt đủ upside `q`, setup/run costs và person-days như bảng mục 5. Đây **hoàn toàn là kịch bản hư cấu**, chưa có bằng chứng nhân quả hay Finance actual. Các nhóm cơ hội lợi ích được **giả định không trùng nhau**, không có synergy hoặc phát sinh chi phí ngoài bảng.  
> **Kết quả tính toán:** Khi tất cả hard gates PASS, liệt kê **64 tổ hợp** và lọc ba ràng buộc còn **15 danh mục khả thi**. **A+B+F** cho modeled net cao nhất **+138,5m/90 ngày** với expected benefit **200,5m**, cash **62m**, Engineering **26** ngày, Operations **24** ngày. Danh mục kế tiếp **A+E** đạt **+108m**; chênh theo model **+30,5m**. **Không** gọi mức chênh này là saving đã được ghi nhận.  
> **Điều kiện tiên quyết:** A phải qua idempotency/double-charge gate; B phải có consent, opt-out và giới hạn nhắc; F phải có refund-ledger reconciliation, error handling và không làm chậm hoàn cọc. Finance xác nhận cash và chi phí biên; Analytics xác minh rằng A/B/F không cộng trùng booking hoặc cost saving.  
> **Độ nhạy:** Cash cost của A+B+F tăng **20%** sẽ thành **74,4m**, **vượt budget 65m** dù modeled net còn dương. Nếu giữ **dự phòng 6,5m**, danh mục cơ sở cần chuyển sang **A+F** (+106,5m). Nếu F không qua gate, **A+E** (+108m). Nếu \(q_B\) giảm còn **26%**, B vẫn có net riêng **+0,8m**, nhưng **A+E** trở thành danh mục tốt nhất. Những con số này chỉ dùng để hiểu điều kiện đổi khuyến nghị.  
> **Hành động đề xuất:** **Ưu tiên kiểm chứng và chuẩn bị A, B, F** với funding *có điều kiện*; không cam kết rollout đầy đủ khi input còn là giả định. Đối soát problem denominator và actual cost, dùng pilot/holdout an toàn, cập nhật expected value và constraints trước khi giải ngân. Không cấp ngân sách C trong phạm vi này vì cash140m vượt budget và modeled net âm; D, E đưa vào backlog phụ thuộc evidence/capacity, không tuyên bố chúng vô ích.  
> **Theo dõi:** Mỗi action có owner, adoption/completion và contribution actual, cash spend, Eng/Ops burn, SLA, refunds complaints, audit logs, rollback triggers và lịch decision review theo maturity của kết quả. Khi gate không đạt hoặc spent budget vượt cap, dừng/giới hạn triển khai và **tối ưu lại danh mục**.

### Một thông điệp để nói trong cuộc họp

**“Danh mục A+B+F có giá trị kỳ vọng mô hình cao nhất trong nguồn lực giả định, nhưng đó là một lựa chọn *có điều kiện*: phải kiểm dữ liệu tác động, không cộng trùng lợi ích, qua các rào chắn thanh toán–hoàn cọc và giữ chi phí trong 65 triệu. Nếu một điều kiện đổi, chúng ta giải lại bài toán, không bảo vệ thứ tự xếp hạng cũ.”**

## 48. Những lỗi thường gặp khi chuyển phân tích thành khuyến nghị

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chọn action có upside \(U\) lớn nhất | C upside180m nhưng expected net−68m và cash140m | Tính \(qU-C\), budget/gates trước |
| Gọi \(q=80\%\) là confidence interval | Đây là xác suất thành công **giả định chủ quan** | Ghi `q_assumption`, nguồn/prior và sensitivity |
| Nhân một “confidence score” thêm vào \(qU\) | Double discount, không đúng nghĩa xác suất | Tách evidence grade và scenario probability |
| Dùng GBV thay contribution | Tiền thuê gộp không phải lợi ích nền tảng | Dùng unit margin sau costs thích hợp |
| Tính nhầm 130m paid run cost là benefit | Tăng Paid chưa là profit | Trừ toàn bộ spend trước ROI |
| Gọi savings F là tiền cọc giữ lại | Quyền hoàn tiền là nghĩa vụ | Chỉ tính chi phí vận hành marginal tránh được |
| Xếp theo net/cash rồi chọn từ trên xuống | Có Eng/Ops constraints và tổ hợp | Giải 0–1 portfolio |
| B+D cash52m nên khả thi | Ops34 >30 | Kiểm toàn bộ constraints |
| A+E+F có net143,5 nên chọn | Cash77/Eng38 vượt cap | Không chọn tập infeasible |
| D Ops22 ngày nhưng chỉ nhìn Eng4 | Bỏ bottleneck Operations | Tính cả hai person-days |
| Còn cash3m nghĩa là đủ dự phòng | Có thể overrun/incident lớn hơn | Tách reserve policy trước khi duyệt |
| Cash +20% mà net vẫn dương ⇒ triển khai | 74,4m >cap65m | Hard cash cap không bù bằng kỳ vọng |
| Chọn F dù refund gate fail | Financial upside không bù nghĩa vụ khách | Gate \(x_F=0\), re-optimize |
| Dùng average handling cost làm savings F | Phần fixed không giảm khi tự động hóa | Dùng avoidable marginal cost đã kiểm |
| Cộng A/B/D/E net uplift từ cùng bookings | Duplicate/cannibalization | Dedup booking ID, factorial/joint model |
| Xem attributed orders C là incremental | Last-click ≠ causal lift | Holdout/geo experiment, net incrementality |
| Dùng pilot effect từ nhóm tự chọn | Selection bias | Assignment/ITT, kiểm interference |
| Một CI khác 0 ⇒ triển khai | Chi phí có thể cao hơn magnitude | Economic bridge + constraints |
| Dùng các q độc lập để báo probability of loss | Correlation chưa được biết | Joint distribution/sensitivity |
| Xem EVPI E19,25m là tiền pilot sẽ tạo | Perfect info standalone khác sample info | EVSI, pilot cost/delay và portfolio |
| Action có net riêng dương ⇒ phải chọn | B net0,8 vẫn có thể bị loại trong portfolio | Opportunity cost và re-optimize |
| Đổi \(q_B\) nhưng không tính lại danh mục | Optimum có thể chuyển AE | Rerun all feasible subsets |
| Gộp salary days vào cash lần nữa | Có thể double-count chi phí | Tách internal capacity vs incremental cash |
| Ngược lại, giả coi days miễn phí | Bỏ opportunity cost và timeline | Ghi cap và chi phí cơ hội nếu cần |
| Không kiểm thời điểm lợi ích | 90-day expected value có thể chưa hiện thực | Stage rollout, as-of, lag, benefit timing |
| Lấy q thấp làm sự thật về nhóm khách | Chưa có evidence, có thể unfair | Check group effects, appeal và human oversight |
| Chỉ hỏi Finance, bỏ Trust/Ops | Refund, spam, data misuse risk | Cross-functional hard gate review |
| Thêm metric thành công sau khi xem kết quả | Post-hoc cherry-picking | Predefine success & stop criteria |
| Cố giữ danh mục cũ khi budget thay | Decision model phải cập nhật | Version model/assumptions/caps |
| Báo net138,5m là realized saving | Chỉ là scenario expectation | Sau rollout đối soát actual/causal effects |
| Mô hình tối ưu 64 tổ hợp ⇒ đủ chứng minh đúng | Input chưa kiểm, overlap/ops schedule thiếu | Audit evidence và model limitations |
| Chỉ báo danh mục tối ưu, bỏ phương án 0 | Có thể net âm dưới stress | Luôn có no-action baseline |
| Không có người chịu trách nhiệm | Recommendation không thành execution | Owner, deliverable, decision gate, rollback |
| Kết quả 90 ngày được tự nhân 4 thành lợi nhuận năm | Seasonality, recurring costs, horizon | Forecast từng kỳ và chiết khấu nếu cần |

**Khi giải trình với stakeholder**, ghi lại cả phương án bị hoãn và **lý do bị hoãn**: vì không đủ ngân sách, thiếu năng lực, không qua gate, chưa có bằng chứng hay vì opportunity cost cao. Các lý do khác nhau dẫn đến việc cần làm tiếp khác nhau.
## 49. Bài tập: ưu tiên hành động không chỉ là sắp xếp điểm

**Dữ kiện duy nhất:** dùng sáu actions A–F trong mục 4–5, ngân sách tối đa **65 triệu VND/90 ngày**, Engineering **30 ngày**, Operations **30 ngày**; mô hình **thành công trọn upside với xác suất \(q\) giả định, nếu không thì lợi ích bằng 0 nhưng cash vẫn chi**. Giả định các lợi ích **không trùng nhau**, các hard gates PASS nếu câu không nói khác.

| Action | Upside U (m) | q | Setup (m) | Run (m) | Eng | Ops |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 120 | 80% | 20 | 5 | 12 | 4 |
| B | 80 | 65% | 12 | 8 | 6 | 12 |
| C | 180 | 40% | 10 | 130 | 8 | 8 |
| D | 110 | 60% | 22 | 10 | 4 | 22 |
| E | 160 | 45% | 30 | 5 | 18 | 8 |
| F | 70 | 75% | 10 | 7 | 8 | 8 |

Tất cả dữ liệu và mọi xác suất đều **hư cấu**. `m` nghĩa là **triệu VND** trong 90 ngày. Giải trước khi xem đáp án ở mục 50.

### A. Định nghĩa quyết định, input và phép tính riêng từng action

1. Viết câu hỏi quyết định có đề cập **hành động, kỳ, cash/engineering/operations caps** và điều kiện an toàn.
2. “Không triển khai = 0” ở đây có nghĩa gì? Có phải công ty không có doanh thu/lợi nhuận không?
3. Phân biệt upside \(U\), scenario success probability \(q\), expected benefit \(qU\) và modeled net \(qU-C\).
4. Vì sao **GBV của đơn mới** không thể thay trực tiếp contribution margin?
5. Tính full-success upside A từ số booking và unit contribution; nêu tại sao raw payment retries không là số bookings tăng thêm.
6. Tính cash cost A và modeled expected benefit của A.
7. Tính modeled net A và tỷ lệ expected benefit/cash cost.
8. Tính modeled net của C. Vì sao C vừa không có lợi ích kỳ vọng ròng theo mô hình vừa không đủ budget?
9. Tính modeled expected benefit, cost và net của F; chi phí nào được phép gọi là savings?
10. Xếp sáu actions theo **modeled net riêng lẻ** từ cao xuống thấp.
11. Tính \(q_B^*\) để B hòa vốn độc lập và khoảng cách của q giả định 65% so với ngưỡng.
12. Vì sao \(q_A=80\%\) **không phải confidence interval 80%** hay causal evidence?

### B. Xếp hạng và bài toán portfolio có ba ràng buộc

13. Với sáu actions nhị phân, có bao nhiêu danh mục kể cả không làm gì?
14. Viết mô hình tối ưu \(x_i\) với objective và ba ràng buộc; ghi đơn vị.
15. D dùng bao nhiêu phần trăm Operations capacity 30 ngày? Vì sao một action ít Engineering chưa hẳn dễ thực hiện?
16. B+D có cash và Engineering bao nhiêu, Operations bao nhiêu? Có khả thi không?
17. A+E có cash, Eng, Ops, modeled net bao nhiêu?
18. A+E+F có modeled net bao nhiêu; lý do cụ thể không khả thi?
19. Tính tổng expected benefit, cash và modeled net của A+B+F.
20. Tính Engineering và Operations used/headroom của A+B+F; cash headroom còn bao nhiêu?
21. So modeled value A+B+F với A+E; chênh bao nhiêu?
22. Vì sao action đứng thứ hai về net riêng (E) không nhất thiết là lựa chọn thứ hai trong portfolio?
23. Nếu danh mục có \(V>0\) nhưng chi phí **vượt cap**, có được coi là khả thi không? Vì sao?
24. Nếu giữ **10% budget tổng** làm dự phòng, cash commitment cap bằng bao nhiêu và danh mục mới là gì?
25. Nếu F không qua refund safety gate, danh mục tối ưu của ca là gì?
26. Nếu \(q_B\) giảm còn **26%**, modeled net riêng của B là bao nhiêu và danh mục tối ưu đổi thế nào?
27. Tính **ngưỡng \(q_B\)** mà A+B+F hòa modeled net với A+E, và giải thích vì sao ngưỡng này khác \(q_B^*\) của B riêng lẻ.

### C. Bất định, overlap, chi phí và giá trị thông tin

28. Nếu A+B+F **đều thất bại** hoặc **đều thành công trọn upside** nhưng cash vẫn chi, modeled net nằm ở hai điểm nào?
29. Cash cost A+B+F tăng **20%** cho kết quả cash và net mới ra sao? Nó có còn phù hợp cap không?
30. Trong severe scenario \(q_A=30\%,q_B=20\%,q_F=30\%\) và cash cost x1,5, benefit và net của danh mục là bao nhiêu?
31. Tính payoff của E khi thành công/trượt mục tiêu; expected net E, expected payoff có perfect information và EVPI standalone.
32. Tại sao EVPI E vừa tính không phải “lợi nhuận của pilot” hoặc giá trị thông tin của **toàn danh mục**?
33. Có được tính xác suất A, B, F đồng thời thất bại bằng cách nhân các \(1-q_i\) nếu chưa có joint distribution không?
34. Nếu một booking nằm ở cả tập “được cứu” bởi A và B, làm thế nào để tránh double-count?
35. Tính \(q_E^*=C_E/U_E\). Khi \(q_E>q_E^*\) có chắc E nằm trong danh mục tối ưu không?
36. Tại sao cần xét **opportunity cost của Engineering/Operations days** dù bảng cash chưa quy đổi ngày thành tiền?

### D. Bằng chứng, độ an toàn, hành động và memo

37. Với B, phân biệt **số reminders được gửi** và **incremental completed rentals**; muốn đo tác động nhân quả thì cần gì?
38. Với C, tại sao số attributed Paid bookings không đủ chứng minh incremental ROI? Cần ít nhất ba nguồn/thiết kế kiểm gì?
39. Nêu hai hard gates cho A, và điều gì phải xảy ra nếu fail.
40. Nêu hai hard gates cho F liên quan tiền cọc, và vì sao không được gọi tiền khách bị giữ thêm là cost saving.
41. Đề xuất một thiết kế pilot E để đo completed uplift có tính đến selection bias, outcome maturity và guardrails.
42. Liệt kê ít nhất sáu trường của **evidence register** cần lưu cho một action trước funding.
43. Đề xuất action register có **owner, delivery gate, economic metric và stop rule** cho A+B+F.
44. Viết phần mở đầu **50–80 từ** cho cuộc họp ưu tiên: nêu quyết định có điều kiện, danh mục, resource use và giới hạn bằng chứng.
45. Viết memo **150–220 từ** cho Product/Finance/Operations/Trust: ưu tiên, phương án thay thế khi hard gate hoặc reserve đổi, vì sao C hoãn, rủi ro overlap, kế hoạch kiểm chứng và điều kiện rollback. Không được gọi modeled net là actual realized saving.

## 50. Đáp án và hướng giải cho 45 bài tập

1. Ví dụ: “Trong 90 ngày 01/01–31/03/2027, chọn tổ hợp A–F nào để tối đa hóa đóng góp tăng thêm sau cash cost dưới **65m cash, 30 Eng days, 30 Ops days**, trong khi payment/refund/safety/legal hard gates phải PASS?”
2. Baseline **không làm hành động mới** có **incremental modeled value 0** so với business-as-usual; doanh nghiệp vẫn có hoạt động, doanh thu, chi phí và profit hiện hữu.
3. \(U\) là giá trị **nếu đạt đủ mục tiêu**; \(q\) là **xác suất kịch bản giả định**; \(qU\) là modeled expected benefit; \(qU-C\) là modeled expected value **sau cash costs**. Không đại lượng nào tự là actual.
4. GBV là giá trị giao dịch gộp, bao gồm tiền/chi phí không thuộc nền tảng; decision cần **marginal contribution** sau đúng payout, refund, order-related cost, tránh phóng đại.
5. A full-success upside \(300\times400.000=\boxed{120m}\). Retry có thể lặp cùng booking, một đơn thất bại có thể tự hoàn tất sau đó; cần unique booking và valid counterfactual.
6. Cash A \(20+5=\boxed{25m}\). Expected benefit \(0,8(120)=\boxed{96m}\).
7. Net A \(96-25=\boxed{+71m}\). Expected benefit/cash \(96/25=\boxed{3,84}\) lần.
8. C expected benefit \(0,4(180)=72m\); cash \(10+130=140m\); net \(\boxed{-68m}\). Cash **140m >65m cap**, nên **không khả thi** trong danh mục.
9. F expected benefit \(0,75(70)=\boxed{52,5m}\), cash \(10+7=\boxed{17m}\), net \(\boxed{+35,5m}\). Savings chỉ là **chi phí xử lý marginal thực tránh được**, không phải tiền cọc giữ lại hoặc giảm nghĩa vụ hoàn tiền.
10. **A +71 > E +37 > F +35,5 > D +34 > B +32 > C −68**, theo modeled net từng action.
11. \(q_B^*=(12+8)/80=20/80=\boxed{25\%}\). q cơ sở 65% cao hơn **40pp**; đây là chênh giả định, không phải mức chắc chắn.
12. q được **đặt chủ quan** như xác suất thành công full-upside, không lấy từ sampling distribution, không có CI hoặc randomization; dùng 80% không chứng minh hiệu quả thực của A.
13. \(2^6=\boxed{64}\) danh mục kể cả rỗng. Có **15 khả thi** dưới các giả định/gates cơ sở.
14. \(x_i\in\{0,1\}\); tối đa \(\sum V_ix_i\) (triệu VND/90 ngày); \(\sum C_ix_i\le65m\), \(\sum e_ix_i\le30\) Eng days, \(\sum o_ix_i\le30\) Ops days, \(x_i\le g_i\) hard gate.
15. \(22/30=\boxed{73,33\%}\) Ops capacity. D dùng ít Eng (4 ngày) nhưng chiếm nhiều Ops; không thể đánh giá difficulty từ một nguồn lực.
16. B+D cash \(20+32=\boxed{52m}\); Eng \(6+4=\boxed{10}\); Ops \(12+22=\boxed{34}\). **Không khả thi**, vượt Ops cap 4 ngày.
17. A+E cash \(25+35=\boxed{60m}\); Eng \(12+18=\boxed{30}\); Ops \(4+8=\boxed{12}\); net \(71+37=\boxed{+108m}\).
18. A+E+F net \(71+37+35,5=\boxed{+143,5m}\) nhưng cash \(25+35+17=\boxed{77m>65m}\), Eng \(12+18+8=\boxed{38>30}\); Ops 20.
19. A+B+F expected benefit \(96+52+52,5=\boxed{200,5m}\); cash \(25+20+17=\boxed{62m}\); net \(\boxed{+138,5m}\).
20. Eng used \(12+6+8=\boxed{26}\), headroom **4 ngày**; Ops used \(4+12+8=\boxed{24}\), headroom **6 ngày**; cash headroom \(65-62=\boxed{3m}\).
21. A+B+F +138,5m vs A+E +108m; difference \(\boxed{+30,5m}\) có điều kiện mô hình, **không** là realized saving.
22. E dùng **18 Eng days** nên A+E hết 30 Eng; B+F tạo thêm +67,5m so với E +37m và dùng 14 Eng/20 Ops, vẫn nằm trong ba caps khi đi cùng A.
23. **Không.** Cash cap và capacity là constraints bắt buộc, net dương không thay thế nguồn tiền/công suất hoặc làm hard gates biến mất.
24. Dự phòng \(10\%(65)=\boxed{6,5m}\); cash commitment cap \(\boxed{58,5m}\). Danh mục tối ưu **A+F**, cash42m, Eng20, Ops12, net \(\boxed{+106,5m}\).
25. **A+E**, cash60m, Eng30, Ops12, net \(\boxed{+108m}\), nếu các gates và input khác giữ cơ sở.
26. B net \(0,26(80)-20=\boxed{+0,8m}\). A+B+F net \(71+0,8+35,5=\boxed{107,3m}\), thấp hơn **A+E +108m**, nên optimum chuyển **A+E**.
27. \(71+(80q_B-20)+35,5=108\) ⇒ \(86,5+80q_B=108\) ⇒ \(q_B=\boxed{26,875\%}\). B hòa vốn **riêng** ở 25%, còn **đổi danh mục** liên quan opportunity cost của lựa chọn A+E.
28. Không action nào tạo benefit: \(\boxed{-62m}\) (chi phí vẫn chi). Cả ba đạt full upside: \(120+80+70-62=\boxed{+208m}\). Không gọi hai điểm này là CI.
29. Cash mới \(62(1,2)=\boxed{74,4m}\) vượt cap **9,4m**; net còn \(200,5-74,4=\boxed{+126,1m}\). **Vẫn không khả thi** khi cash cap=65.
30. Benefit \(0,3(120)+0,2(80)+0,3(70)=36+16+21=\boxed{73m}\); cash \(62(1,5)=\boxed{93m}\); net \(\boxed{-20m}\), đồng thời vượt cap.
31. E thành công net \(160-35=\boxed{+125m}\), thất bại net \(-35m\). Expected \(0,45(125)+0,55(-35)=\boxed{+37m}\). Perfect info \(0,45(125)+0,55(0)=\boxed{56,25m}\), \(EVPI=\boxed{19,25m}\).
32. Pilot cung cấp sample information **có noise, chi phí và độ trễ**; EVPI là thông tin hoàn hảo trước standalone E decision. Portfolio còn A/B/F/D, caps và opportunity cost nên cần model EVPI/EVSI riêng.
33. **Không** nếu chưa có bằng chứng độc lập. Correlation giữa thành công/thất bại làm xác suất đồng thời khác tích các q biên. Expected net cộng được chỉ trong giả định benefit additive; joint loss probability cần joint distribution.
34. Dùng unique booking IDs, primary reason cohorts, holdout/factorial experiment hoặc mô hình interaction. Không cộng hai causal uplift trên cùng booking khi không có chứng cứ độc lập.
35. \(q_E^*=35/160=\boxed{21,875\%}\approx21,88\%\). Dù \(q_E=45\%\) cao hơn, E vẫn không thuộc portfolio **A+B+F** vì nguồn lực và opportunity cost.
36. Engineering/Ops đã có cam kết khác và thời gian là tài nguyên khan hiếm; bỏ qua chúng làm sai feasibility và giá trị dự án bị hy sinh. Nếu thêm overtime/hire/new opportunity cost, cần ghi rõ vào economic model, tránh double-count cash.
37. Số reminders là **output**, không phải completed **incremental**. Cần randomize eligible requests/partners phù hợp, giữ ITT và window hoàn tất, chống interference, kiểm complaints/opt-out.
38. Last-click/attribution không đồng nghĩa causal incrementality. Cần **media spend invoices**, **geo/split holdout**, margin net sau spend, overlap attribution, saturation và seasonality; có thể dùng randomized incrementality design.
39. Hai hard gates: **idempotent retry/không duplicate charge**, **payment reconciles đúng/không xử lý giao dịch nhầm**. Nếu fail, \(g_A=0\) và không rollout; sửa kiểm soát rồi giải lại.
40. Hai hard gates: **refund amount/timing đúng quyền lợi**, **ledger accuracy + manual exception/appeal trail**. Tiền cọc là khoản phải trả, không thuộc nguồn cost-saving của công ty.
41. Ví dụ randomize eligible checkout population với treatment/holdout, đo first valid completed orders theo ITT, cố định D0–D14/as-of, kiểm SRM, cancel/refund and payment safety, variance theo unit randomization; rollout chỉ khi benefit **sau cost** và guardrails đạt, có pause rule.
42. Ví dụ: `action_id`, `model_version`, `upside_amount`, `unit_gain_source`, `q_source`, `cash_quote`, `eng_days_owner`, `ops_days_owner`, `exposure_grain`, `data_as_of`, `causal_status`, `hard_gate_result`, `overlap_rule`.
43. Ví dụ: A owner Engineering/Payments, gate idempotency, metric incremental completed × margin, stop duplicate charges; B owner Operations/Product, gate consent/opt-out, metric completed/request incremental, stop complaint spikes; F owner Finance/Operations, gate refund ledger accuracy, metric avoidable handling cost, stop wrong/late refunds.
44. Đạt nếu nêu **A+B+F được ưu tiên có điều kiện**, expected net **138,5m/90 ngày**, cash62m/Eng26/Ops24 trong caps 65/30/30; tất cả q/upside hư cấu, cần data validation và safety/rollout gates trước funding.
45. Memo đạt nếu có: ca **90 ngày**, constraints 65/30/30, A+B+F modeled net **138,5m** với **200,5m expected benefit−62m cash**; hard gates A/B/F; reserve10% → A+F **106,5m**, F fail → A+E **108m**; C cash140m vượt budget/net−68m; kiểm overlap/causal uplift/actual costs và owners, staged rollout, stop rules. **Không gọi modeled benefit là actual hoặc cam kết lợi nhuận.**
## 51. Checklist quyết định và kiểm chứng trước khi hành động

~~~text
PHẠM VI / MỤC TIÊU
[ ] Quyết định là chọn danh mục A–F một lần/90 ngày, không phải ranking đơn thuần.
[ ] Kỳ từ 01/01 đến 31/03/2027, 90 ngày theo Asia/Ho_Chi_Minh.
[ ] No-action baseline incremental value = 0.
[ ] Mục tiêu là incremental contribution AFTER incremental cash costs.
[ ] Không gọi GBV, refunds owed hoặc attributed sales là profit.
[ ] Không nhân kết quả 90 ngày thành 12 tháng nếu chưa mô hình thêm.
[ ] data_as_of 15/12/2026 chỉ là mốc giả định, không có dữ liệu thực.

MODEL / GIẢ ĐỊNH
[ ] A upside120m, q=.80, setup20m, run5m, Eng12, Ops4.
[ ] B upside80m, q=.65, setup12m, run8m, Eng6, Ops12.
[ ] C upside180m, q=.40, setup10m, run130m, Eng8, Ops8.
[ ] D upside110m, q=.60, setup22m, run10m, Eng4, Ops22.
[ ] E upside160m, q=.45, setup30m, run5m, Eng18, Ops8.
[ ] F upside70m, q=.75, setup10m, run7m, Eng8, Ops8.
[ ] q là xác suất giả định thành công FULL upside, không phải verified confidence.
[ ] Khi không đạt upside, benefit mô hình = 0, chi phí vẫn phát sinh.
[ ] Cash costs là chi phí tăng thêm, không double-count payroll.
[ ] Eng/Ops days là capacity constraints; opportunity costs được ghi chú.
[ ] Beneficial cohorts A/B/C/D/E không overlap theo giả định học tập.
[ ] F tiết kiệm avoidable manual cost, không lấy tiền cọc khách làm savings.
[ ] Nếu có overlap/dependencies/partial success, thay model trước khi tối ưu.

PHÉP TÍNH MỘT ACTION
[ ] Cost C=S+R; expected benefit=q*U; net V=q*U-C.
[ ] Cash A25, B20, C140, D32, E35, F17 triệu VND.
[ ] Expected benefit A96, B52, C72, D66, E72, F52.5 triệu.
[ ] Net A71, B32, C-68, D34, E37, F35.5 triệu.
[ ] Ranking net A > E > F > D > B > C.
[ ] Break-even q_i*=C_i/U_i có cùng phạm vi và đơn vị.
[ ] q_B break-even riêng 25%, E21.875%, C77.78%.
[ ] Không dùng điểm RICE/ICE như giá trị VND hoặc quyết định duy nhất.

HARD GATES / NGUỒN LỰC
[ ] A payment retries idempotent, không thu phí kép.
[ ] B consent/privacy, opt-out và hạn mức nhắc đối tác.
[ ] F ledger hoàn cọc chính xác, refund SLA và manual appeal.
[ ] D availability được đối tác xác nhận, không tự sửa tồn kho sai.
[ ] E UX experiment có hợp đồng metric và guardrails.
[ ] C media cost/consent/incrementality được kiểm.
[ ] Không dùng expected profit để bù vi phạm safety, pháp lý, khách hàng.
[ ] Cash cap 65m, Eng cap30 days, Ops cap30 days.
[ ] Thời gian theo lịch/kỹ năng/điểm nghẽn có kiểm riêng.
[ ] Phải tính cả QA/pilot/vendor effort thật vào budget trước funding.

PORTFOLIO / SENSITIVITY
[ ] 2^6 = 64 danh mục, 15 thỏa ba constraints, bao gồm danh mục rỗng.
[ ] Base optimum A+B+F, expected benefit200.5m, cash62m, net138.5m.
[ ] ABF engineering26 days, operations24 days, cash headroom3m.
[ ] AE modeled net108m; ABF advantage30.5m trong mô hình.
[ ] A+E+F net143.5m nhưng không khả thi cash77/Eng38.
[ ] B+D cash52, Eng10, Ops34: không khả thi Ops.
[ ] Reserve10% tổng budget => cap58.5m => optimum AF net106.5m.
[ ] F hard gate FAIL => optimum AE net108m, không bao gồm F.
[ ] q_B26% => B standalone net+0.8m, optimum AE net108m.
[ ] q_B switching threshold between ABF and AE = 26.875%.
[ ] Cost ABF +20% => cash74.4m >65m, dù net126.1m.
[ ] Severe q/cost scenario => benefit73m, cash93m, net-20m.
[ ] ABF all fail => -62m; all full success => +208m.
[ ] Prob portfolio loss CHƯA tính được nếu không có joint distribution.
[ ] EVPI_E standalone = 19.25m theo giả định, KHÔNG là pilot savings.
[ ] Khi điều kiện đổi, rerun ALL feasible portfolios; không bảo vệ ranking cũ.

EVIDENCE / ĐÁNH GIÁ CAUSAL
[ ] A: payment fail dedup theo booking_id, không đếm retry duplicates.
[ ] B: eligible randomization/ITT, không đo chỉ người mở reminder.
[ ] C: spend invoices + holdout/geo lift + net contribution.
[ ] D: supply audit và partner review, không suy chỉ từ stale status.
[ ] E: randomized checkout exposure, completed maturity và segment effects.
[ ] F: Finance ledger chứng minh marginal manual costs thực tránh được.
[ ] Source/as-of/owner/version/denominator cho mỗi upside và cost.
[ ] Q confidence calibration nếu có, uncertainty nếu chưa đủ chứng cứ.
[ ] Validated facts và hypothetical assumptions được trình bày riêng.
[ ] Không gọi descriptive lift hoặc last-click bookings là causal effect.
[ ] Không nhân thêm “confidence score” vào qU và double-discount.
[ ] CI, prediction interval, scenarios, value of information khác nhau.

THỰC THI / THEO DÕI
[ ] Có decision owner: Product, Finance, Engineering, Operations, Trust.
[ ] Mỗi action có owner, KPI output, KPI business, guardrail, stop rule.
[ ] Cần shadow/pilot/holdout thích hợp trước rollout lớn khi an toàn.
[ ] Không trì hoãn sửa lỗi bắt buộc chỉ để giữ control group.
[ ] Giới hạn chi phí và Eng/Ops burn được theo dõi trong từng pha.
[ ] Có điều kiện rollback khi double-charge, wrong/late refunds, spam.
[ ] Đo actual cost and causal incremental benefit sau launch, không gộp.
[ ] Ưu tiên lại portfolio khi q, cost, capacity hoặc gates thay đổi.
[ ] Memo ghi rõ CONDITIONAL recommendation, missing evidence và limitations.
[ ] Đã lưu decision log với model version, approval, assumptions và kết quả.
~~~

### Kiểm tra cuối trước khi ký quyết định

Hỏi ba câu:

1. **Có bằng chứng nào đủ để khẳng định giá trị và công suất của từng action, hay mới chỉ là kịch bản?**
2. **Khi một giả định hoặc hard gate đổi, chúng ta biết phải chọn lại danh mục nào và ai có quyền quyết định không?**
3. **Sau khi triển khai, chúng ta đo lợi ích tăng thêm thực tế thế nào và dừng/rollback khi nào?**

Nếu một trong ba câu chưa có câu trả lời phù hợp với rủi ro quyết định, phần khuyến nghị cần **thêm dữ liệu, pilot hoặc điều kiện** thay vì trình bày một bảng xếp hạng như kế hoạch chắc chắn.

## 52. Kết luận: ưu tiên không phải tìm “ý tưởng có điểm cao nhất”

Trong ca giả định, sáu hành động có upside từ **70m đến 180m VND** nhưng không thể chọn theo upside. Chúng sử dụng ngân sách, engineering và operations khác nhau, có rủi ro kiểm soát khác nhau và tác động phụ thuộc vào giả định. Bảng \(qU-C\) cho **A +71m**, **E +37m**, **F +35,5m**, **D +34m**, **B +32m** và **C −68m**, nhưng ranking này vẫn chưa trả lời được chọn gì.

Dưới cash cap **65m**, Engineering **30 ngày**, Operations **30 ngày**, và khi các hard gates giả định đều PASS, **64 tổ hợp có 15 tổ hợp khả thi**. Danh mục **A+B+F** có modeled expected benefit **200,5m** trừ cash **62m**, tạo modeled net **+138,5m VND/90 ngày**, dùng **26 Eng days/24 Ops days**. Danh mục **A+E** tuy có E đứng cao hơn B/F trong ranking riêng lẻ nhưng chỉ có modeled net **+108m**.

Tuy nhiên **ABF không phải câu trả lời bất biến**. Giữ 10% tổng ngân sách làm reserve chuyển optimum sang **A+F**; F không qua refund gate chuyển optimum sang **A+E**; nếu q_B giảm còn 26%, B vẫn có giá trị riêng dương nhưng danh mục cũng chuyển sang **A+E**. Chi phí ABF tăng 20% khiến cash commitment **vượt budget**, bất kể expected net mô hình vẫn dương.

Vì vậy, một khuyến nghị có căn cứ cần:

- **Định nghĩa tác động đúng:** incremental margin hoặc chi phí tránh được, không double-count bookings, không dùng GBV/refund owed làm profit.
- **Định lượng đầy đủ:** cash setup/run, Engineering/Operations capacity, dependencies và time horizon.
- **Tôn trọng ràng buộc:** hard gates thanh toán, hoàn cọc, quyền riêng tư và khả năng vận hành.
- **Phân biệt chứng cứ:** outcome quan sát, ước lượng causal, upside và \(q\) giả định, stress scenario và actual realized value.
- **Chọn danh mục thực thi được:** tối ưu dưới các caps, kiểm opportunity cost, overlap và sensitivity.
- **Theo dõi sau quyết định:** owner, kiểm nguồn, pilot có guardrails, thước đo impact thật, ngân sách, stop/rollback và quyết định lại khi dữ liệu cập nhật.

**Thông điệp cuối:** *“Chúng ta ưu tiên A+B+F theo bộ giả định hiện tại vì nó tạo giá trị kỳ vọng mô hình cao nhất trong ba giới hạn nguồn lực; nhưng chỉ giải ngân khi bằng chứng và hard gates phù hợp, và sẵn sàng đổi danh mục nếu chi phí, xác suất thành công, công suất hoặc nghĩa vụ với khách/đối tác thay đổi.”*














