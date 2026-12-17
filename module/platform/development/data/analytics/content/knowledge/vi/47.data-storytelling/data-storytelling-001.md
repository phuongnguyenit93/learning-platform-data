# Xác định người nghe, bối cảnh và quyết định cần thúc đẩy

## 1. Biểu đồ đúng chưa chắc đã tạo ra quyết định đúng

Nhóm phân tích của một nền tảng cho thuê vừa thử nghiệm một màn hình hướng dẫn xác nhận đặt thuê mới. Analyst đưa cho ban quản lý một biểu đồ có hai cột: **20,0% ở A**, **22,0% ở B**. Người nghe hỏi:

- **Giám đốc sản phẩm:** “Có nên bật giao diện mới cho tất cả người dùng?”
- **Tài chính:** “Nếu thêm đơn nhưng phải trả phí xử lý, còn lợi nhuận không?”
- **Vận hành:** “Đội hỗ trợ có bị quá tải khi mở rộng?”
- **Kỹ thuật và Data:** “Kết quả có đáng tin? Khi triển khai có phát hiện lỗi và rollback được không?”

Cùng một bộ dữ liệu, nhưng mỗi người cần **ngữ cảnh, độ sâu và quyền quyết định khác nhau**. Nếu trả lời tất cả bằng một biểu đồ cột hoặc một câu “tăng 10%”, bài trình bày có thể đẹp mà vẫn không giúp ai hành động.

Đây là bài học trong chương **Kể chuyện bằng dữ liệu** của mô-đun **DATA_ANALYTICS**. Mô-đun giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này tập trung vào một năng lực riêng: **xác định ai đang nghe, họ đang đối diện quyết định gì, biết gì, cần tin vào bằng chứng tới mức nào và có thể làm gì ngay sau buổi trao đổi**.

**Tất cả tên vai trò, số liệu, thời điểm, quy tắc và tình huống trong bài đều là ví dụ tổng hợp giả định để thực hành.** Chúng không đại diện kết quả, chính sách hoặc kế hoạch triển khai thực tế của bất kỳ công ty nào.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết **decision statement** rõ: ai phải chọn giữa những phương án nào, vào lúc nào.
2. Phân biệt **đối tượng chính, người phê duyệt, người triển khai, người phản biện và người bị ảnh hưởng**.
3. Xác định **kiến thức nền, động cơ, rủi ro, tiêu chí chấp nhận và thời gian chú ý** của từng nhóm.
4. Mô tả bối cảnh gồm population, đơn vị phân tích, kỳ thời gian, nguồn, điều kiện vận hành và điểm đối chiếu.
5. Chuyển kết quả phân tích thành chuỗi **quan sát → diễn giải có giới hạn → hàm ý → lựa chọn → hành động**.
6. Viết **one-sentence takeaway**, *message pyramid*, executive summary và decision memo mà không phóng đại bằng chứng.
7. Chọn **đồ thị, mức chi tiết, từ ngữ và phương án trình bày** theo nhiệm vụ người nghe.
8. Phân biệt thay đổi **điểm phần trăm** và **phần trăm tương đối**; nêu mẫu số và độ bất định.
9. Giải thích khuyến nghị khi mức ước lượng dương nhưng chưa chắc vượt **ngưỡng hòa vốn kinh tế**.
10. Chuẩn bị phương án trả lời câu hỏi khó về guardrails, external validity, chi phí và nguồn dữ liệu.
11. Viết mã Python/R và SQL để tạo các **facts có thể đối soát**, trước khi dựng câu chuyện.
12. Tự giải một bài tập độc lập, chuyển cùng kết quả thành thông điệp khác nhau cho từng đối tượng.

## 3. Định nghĩa: kể chuyện bằng dữ liệu không đồng nghĩa kể một chuyện hấp dẫn

Trong công việc phân tích, **data storytelling** là tổ chức bằng chứng có xuất xứ thành một lập luận dễ hiểu, đúng giới hạn và gắn với lựa chọn hành động của người nghe.

\[
\boxed{
\text{Story hữu ích}
=\text{Câu hỏi quyết định}
+\text{Bối cảnh}
+\text{Bằng chứng}
+\text{Ý nghĩa}
+\text{Hành động có điều kiện}.
}
\]

Đây là **khung tư duy**, không phải một phương trình đo lường. Nó không có ý cho phép thay chứng cứ bằng lời kể. Nếu dữ liệu không đủ để kết luận, **điều chưa biết** là một phần quan trọng của câu chuyện.

Một câu chuyện tốt:

- Có **một thông điệp trung tâm** có thể kiểm chứng.
- Nêu **tại sao kết quả đáng quan tâm** với mục tiêu cụ thể.
- Cho thấy **cách đi từ dữ liệu tới kết luận**, không nhảy cóc từ tương quan sang nhân quả.
- Nói rõ **phương án còn lại**, không ép người nghe chỉ có một lựa chọn.
- Công bố **mức bất định, rủi ro và điều kiện đảo ngược quyết định**.
- Đủ ngắn cho bối cảnh giao tiếp, nhưng có **appendix** để kiểm toán khi cần.

Một câu chuyện tệ có thể dùng màu sắc, animation và con số đúng, nhưng lại che mẫu số, nhãn metric, điều kiện dữ liệu hoặc mặt trái của tác động.

## 4. Bắt đầu bằng người nghe và quyết định, không phải slide đầu tiên

Trước khi vẽ biểu đồ, điền sáu chỗ trống:

> “Vào **[thời hạn]**, **[người có quyền quyết định]** cần chọn **[hành động A/B/C]** cho **[population và phạm vi]**, dựa trên **[metric và bằng chứng]**, dưới các ràng buộc **[rủi ro, chi phí, nguồn lực]**. Sau buổi trao đổi, họ cần **[phê duyệt, giao việc, giữ nguyên, thí điểm hoặc yêu cầu dữ liệu bổ sung]**.”

Ví dụ giả định:

> “Trước cuộc họp triển khai tuần tới, Product owner cần chọn **giữ màn hình hiện tại, chạy thêm thử nghiệm, mở theo giai đoạn hay bật toàn bộ** cho người dùng đủ điều kiện. Đề xuất phải dựa trên tác động tới **booking confirmed D7**, chi phí xử lý, guardrails và độ tin cậy của phép thử; người phê duyệt cần xác định **một phương án cùng điều kiện kiểm tra lại**.”

Đây là **decision brief**, chưa phải lời kết luận. Đặt câu hỏi này từ đầu giúp analyst tránh làm 20 biểu đồ mà không có ai sử dụng.

## 5. Ai là người nghe chính, ai là người tham gia quyết định?

| Vai trò | Họ có thể quyết định gì? | Điều họ quan tâm trước tiên | Độ sâu phù hợp |
| --- | --- | --- | --- |
| **Product owner** | Giữ, thử thêm, mở/rút feature | Tác động lên hành trình và mục tiêu | Kết luận, điều kiện, kế hoạch |
| **Finance lead** | Duyệt ngân sách hoặc thách thức ROI | Contribution, costs, downside, giả định | Bảng economics và sensitivity |
| **Operations lead** | Cam kết năng lực hỗ trợ và quy trình | Ticket rate, SLA, staffing, incident handling | Phân khúc vận hành, cảnh báo |
| **Data/Experiment lead** | Xác nhận methodology và metric | Randomization, denominator, CI, leakage, guardrails | Công thức, QA, data lineage |
| **Engineering lead** | Chịu trách nhiệm release/rollback | Khả năng bật tắt, latency, logging, ownership | Runbook, monitoring, failure modes |
| **Risk/Compliance** | Chặn rủi ro không chấp nhận | Privacy, payment safety, policy | Safety gates và bằng chứng kiểm tra |
| **Customer-facing teams** | Chuẩn bị hướng dẫn, xử lý phản hồi | Người dùng nào bị tác động và cách hỗ trợ | Tình huống, training, playbook |
| **Người dùng cuối** | Không dự họp nhưng chịu hệ quả | Sự rõ ràng, công bằng, quyền riêng tư | Cần được đại diện trong guardrails |

Người **phê duyệt** không nhất thiết là người **sử dụng dữ liệu hàng ngày**, và người **bị ảnh hưởng** không nhất thiết có mặt trong phòng họp. Không đồng nhất “người nghe” với “người đã gửi lời mời họp”.

## 6. Lập bản đồ stakeholder theo quyền quyết định và mức độ ảnh hưởng

Ghi cho mỗi stakeholder:

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| **Decision right** | Họ có quyền đề xuất, phê duyệt, phủ quyết hay thực thi? |
| **Knowledge baseline** | Họ hiểu tỷ lệ, pp, CI, cohort và source-of-truth ở mức nào? |
| **Primary objective** | Conversion, contribution, customer safety hay SLA? |
| **Main worry** | Tiền, false positive, quá tải, uy tín, rollback, dữ liệu sai? |
| **Proof required** | Họ cần bảng số, đối chứng, bằng chứng tài chính hay thử nhỏ? |
| **Time budget** | 30 giây, 5 phút, 15 phút hay một tài liệu đọc trước? |
| **Action after meeting** | Ký duyệt, điều tra, chạy test, cấp nguồn lực, giữ nguyên? |
| **Likely objection** | Điều gì khiến họ có lý do từ chối? |

Nếu cùng một quyết định liên quan nhiều người, **đừng gộp mọi mối lo thành một dashboard dày đặc**. Có thể có **một thông điệp gốc giống nhau** nhưng bản tóm tắt khác nhau; mọi bản phải dùng **cùng dữ liệu nền và giới hạn**.

## 7. Phân biệt người dùng nội dung và người có thể thay đổi tình hình

Một bản tin “cho mọi nhân viên” không nhất thiết dẫn tới hành động. Hãy hỏi:

1. Ai là **single accountable owner**?
2. Họ có **action set** thật hay chỉ đọc để biết?
3. Ai có quyền **veto** nếu rủi ro bảo mật hoặc pháp lý?
4. Những đội nào phải **phân bổ nhân lực/chi phí**?
5. Ai xác minh **metric và điều kiện dữ liệu đủ trưởng thành**?
6. Người dùng cuối có thể bị tổn hại ở khâu nào và cần phản hồi nào?

Nếu người nghe không có quyền quyết định, mục tiêu hợp lý có thể là **tạo hiểu biết chung hoặc yêu cầu họ chuyển đề xuất tới owner**. Không đánh giá thất bại của người làm storytelling chỉ vì một khán giả không có quyền ký duyệt không triển khai.

## 8. Bối cảnh là một phần của bằng chứng, không phải lời dẫn cho đẹp

Trong một slide, cần trả lời tối thiểu:

- **What:** metric gì? Booking **confirmed**, không phải booking started hoặc GMV.
- **Who:** eligible users nào, đã phân bổ, có lặp hay không?
- **When:** thời gian thu thập, cửa sổ chuyển đổi D7, dữ liệu đã đủ maturity?
- **Where:** thị trường, nền tảng, nguồn traffic và giới hạn triển khai?
- **Compared with what:** A/B randomized, before/after hay chỉ quan sát theo thời gian?
- **How measured:** event source-of-truth, dedup, time zone, watermark?
- **Why now:** decision date, thời hạn release, budget, nguy cơ nếu trì hoãn?

Mất một thành phần có thể làm kết quả bị hiểu sai: ví dụ **22% conversion của người click nút** không thể so với **20% của toàn bộ người được gán**, vì khác denominator.

## 9. Phân biệt dữ kiện, phát hiện, insight và recommendation

| Tầng | Ví dụ | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Data fact** | A 1.000/5.000, B 1.100/5.000 | Con số từ đâu, có đúng grain không? |
| **Analytical finding** | B−A **+2,0 pp** trên assigned users | Phép tính và uncertainty đúng không? |
| **Interpretation** | Biến thể B có tín hiệu tăng chuyển đổi trong thử nghiệm | Nhân quả được hỗ trợ tới đâu? |
| **Business implication** | Nếu giữ được effect, nhiều booking hơn nhưng có cost xử lý | Hurdle và rủi ro có xét chưa? |
| **Decision recommendation** | Thử/ramp có holdout thay vì rollout không kiểm soát | Vì sao chọn, điều kiện dừng gì? |
| **Execution** | Product giao việc, Data tiếp tục đo, Ops theo dõi SLA | Có owner, lịch và threshold chưa? |

**Không nhảy từ “B có 1.100 bookings” thẳng tới “phải thay A”**. Một con số mô tả chỉ trở thành luận cứ khi có so sánh, độ bất định, giả định chi phí và hệ quả của các phương án.

## 10. Viết một câu thông điệp trước khi chọn biểu đồ

Thông điệp tốt nên là **một câu có hành động và giới hạn**, ví dụ:

> “Biến thể B tăng confirmed conversion **+2,0 pp** trong thử nghiệm giả định; hiệu quả có tín hiệu tích cực nhưng cận dưới ước lượng chưa vượt ngưỡng hòa vốn theo chi phí giả định, nên **đề xuất tiếp tục đo có đối chứng hoặc mở giới hạn**, kèm giám sát refund và hỗ trợ trước khi duyệt toàn bộ.”

Thông điệp yếu:

- “B là người chiến thắng tuyệt đối.”
- “Phần trăm conversion đã tăng rất nhiều.”
- “Chúng ta cần khai thác sâu hơn.”
- “Kết quả có ý nghĩa nên triển khai ngay.”

Thông điệp yếu thường thiếu **mẫu số, đơn vị thay đổi, độ chắc chắn hoặc hành động rõ**. Nếu chưa có bằng chứng nhân quả, phải nói “liên quan đến” hoặc “quan sát thấy” thay vì “làm tăng”.

## 11. Cấu trúc thông điệp hình kim tự tháp

Tổ chức câu chuyện theo nhu cầu ra quyết định:

1. **Recommendation/answer:** nên làm gì và trong điều kiện nào?
2. **Hai hoặc ba lý do mạnh nhất:** tác động, economics, risk.
3. **Evidence:** biểu đồ/bảng, CI, denominator, QA.
4. **Limitations:** độ bất định, population transfer, missing outcomes.
5. **Next action:** owner, deadline, guardrail và rollback.
6. **Appendix:** SQL, công thức, sensitivity, data dictionary.

Ví dụ:

- **Kết luận chính:** chưa full rollout tự động; tiếp tục thử có holdout và gate.
- **Lý do 1:** B tăng **+2 pp** trong test.
- **Lý do 2:** điểm net dự phóng dương nhưng khoảng rủi ro kinh tế còn chứa lỗ.
- **Lý do 3:** refund/support guardrails cần đủ maturity và được kiểm tra.
- **Hành động:** người có quyền duyệt phương án, Data/Ops kiểm soát đo lường.

Đây không phải kỹ thuật “giấu phần xấu xuống appendix”. **Những điều có thể đảo ngược kết luận phải xuất hiện trong phần tóm tắt**, không chỉ cuối tài liệu.

## 12. Ba câu hỏi kiểm tra người nghe trước khi bắt đầu thuyết trình

Để chuẩn bị một bản brief, hãy tự trả lời:

**(1) Người nghe đã biết gì?** Nếu họ hiểu A/B và CI, không cần giảng lại xác suất từ đầu; nếu họ ít quen, cần giải thích **pp khác % tương đối** bằng ví dụ.

**(2) Họ muốn quyết định hay muốn học cách phân tích?** Executive cần *action + why + risk*; analyst reviewer cần **dataset cut, test methodology, missingness, code**.

**(3) Họ sẽ phản ứng theo tiêu chí nào?** Finance hỏi **break-even**; Operations hỏi **SLA và staffing**; Risk hỏi **những rủi ro không thể chấp nhận**. Một thông điệp có thể đúng với tất cả nhưng **nhấn mạnh bằng chứng khác nhau**, không sửa số cho vừa ý từng bên.

## 13. Hợp đồng dữ liệu cho tình huống xuyên suốt

Một thử nghiệm **hoàn toàn giả định** so sánh:

- **A – Control:** giao diện xác nhận đặt thuê hiện tại.
- **B – Treatment:** giao diện mới hiển thị các bước xác nhận rõ ràng hơn.

Đơn vị phân bổ là **canonical eligible user**; mỗi người được gán một arm theo cơ chế ngẫu nhiên 1:1, không có crossover hoặc interference trong giả định toy. Outcome chính là **người được gán có ít nhất một booking confirmed hợp lệ trong bảy ngày sau assignment (D7)**, đếm user đúng một lần; tất cả đã đủ D7 và nguồn giả định COMPLETE.

| Thuộc tính | Giả định đã khóa cho ví dụ |
| --- | --- |
| **Experiment scope** | 10.000 eligible users được gán, gồm 5.000 mỗi arm |
| **Population** | Một nhóm user đủ điều kiện trong một giai đoạn thử giả định |
| **Primary estimand** | Intention-to-treat \(p_B-p_A\), tuyệt đối, theo user |
| **Primary metric** | Confirmed booking user D7 / assigned eligible user |
| **Group assignment** | Randomization hợp lệ theo user, giữ assignment ổn định |
| **Observation maturity** | Đủ D7; không có missingness trong toy |
| **Guardrails** | Support contacts và refunds là tín hiệu cần kiểm tra |
| **Economic assumptions** | Contribution margin **90.000 VNĐ** trên mỗi incremental confirmed user; chi phí B **600 VNĐ** mỗi eligible treated user |
| **Potential rollout** | **50.000 eligible users** tương tự population thử nghiệm |
| **Economic excludes** | Fixed setup, refund changes, cannibalization, supply spillovers, potential risk costs |
| **Decision** | Giữ A, thử thêm, ramp có kiểm soát hay full launch |

**Quan trọng:** dữ liệu thử nghiệm và economics đều là **giả định phục vụ bài giảng**, không có câu hỏi thực tế được trả lời từ bảng này. Bất kỳ khuyến nghị nào chỉ là **khuyến nghị phương pháp** dưới những điều kiện cụ thể.

## 14. Bảng số nền: tất cả vai trò phải dùng chung

| Chỉ tiêu | A | B | Định nghĩa |
| --- | ---: | ---: | --- |
| **Assigned eligible users** | **5.000** | **5.000** | Mẫu số ITT |
| **Users confirmed D7** | **1.000** | **1.100** | Tử số metric chính |
| **Users not confirmed D7** | **4.000** | **3.900** | Phần bù trong nguồn hoàn chỉnh |
| **Confirmed conversion rate** | **20,0%** | **22,0%** | Confirmed / assigned |
| **Users contacting support D7** | **200** | **235** | Guardrail giả định riêng |
| **Support contact rate / assigned** | **4,0%** | **4,7%** | Mỗi user tối đa một cờ |
| **Refunded confirmed users D30** | **50** | **66** | Guardrail giả định, đủ D30 cho toy |
| **Refund share of confirmed users** | **5,0%** | **6,0%** | **Mẫu số hậu điều trị**, chỉ mô tả |

Support contact rates chênh **+0,7 pp** (B−A). Refund share chênh **+1,0 pp** trong nhóm đã confirmed, nhưng **không được gọi trực tiếp là tác động nhân quả lên xác suất refund của cùng quần thể người dùng** vì phân nhóm “đã confirmed” có thể bị can thiệp làm thay đổi.

Nếu báo guardrail refund theo **all assigned users**, dùng **50/5.000=1,0%** ở A và **66/5.000=1,32%** ở B, chênh **+0,32 pp**. Các mô tả guardrail này **chưa có confidence intervals riêng** và không đủ để khẳng định B làm tăng refunds; cần đánh giá phương pháp, sample size, độ trưởng thành và ảnh hưởng kinh tế.

## 15. Từ dữ liệu nền sang phát hiện định lượng

Tỷ lệ chuyển đổi:

\[
\widehat p_A=1000/5000=0{,}20,\qquad
\widehat p_B=1100/5000=0{,}22.
\]

Chênh tuyệt đối:

\[
\boxed{
\widehat\Delta_{B-A}=0{,}22-0{,}20
=0{,}02=+2{,}0\ \mathrm{pp}.
}
\]

Thay đổi tương đối so với A:

\[
\frac{0{,}22-0{,}20}{0{,}20}
=\boxed{10\%\ \text{tương đối}}.
\]

Nên nói:

> “Conversion B cao hơn A **2 điểm phần trăm**, từ **20% lên 22%**, tương đương tăng **10% tương đối**.”

Không nói “tăng **10 điểm phần trăm**”; câu này sai. Nếu dành vài giây để giải thích **đơn vị và mẫu số**, người nghe sẽ ít bị đánh lạc hướng bởi headline hấp dẫn.

## 16. Độ bất định: một mảnh thông tin phải đi cùng headline

Minh họa xấp xỉ **Wald 95% confidence interval** cho chênh hai tỷ lệ, giả sử người dùng độc lập và mỗi arm có phân bổ hợp lệ:

\[
\widehat{SE}=
\sqrt{
\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+
\frac{\widehat p_B(1-\widehat p_B)}{n_B}
}.
\]

\[
=\sqrt{
\frac{0{,}20(0{,}80)}{5000}
+
\frac{0{,}22(0{,}78)}{5000}
}
\approx0{,}00814371.
\]

\[
\boxed{
CI_{95\%}(\Delta)
\approx0{,}02\pm1{,}96(0{,}00814371)
=[0{,}0040383;\ 0{,}0359617].
}
\]

Đổi sang pp:

\[
\boxed{
CI_{95\%}(\Delta_{B-A})
\approx[+0{,}4038;\ +3{,}5962]\ \mathrm{pp}.
}
\]

Khoảng không chứa 0, với các giả định của **xấp xỉ thống kê này**. Nhưng đó không phải “95% xác suất treatment thật nằm trong khoảng” theo nghĩa Bayesian, và **không tự chứng minh hiệu quả kinh tế hoặc an toàn**. Khi test theo cluster, kiểm tra liên tục nhiều lần hoặc outcome có dependence, phải dùng phương pháp inference tương ứng. Trong production có thể ưu tiên interval phù hợp hơn Wald theo thiết kế.

## 17. Bối cảnh tài chính: lợi ích trung bình và chi phí

Giả định contribution margin là **90.000 VNĐ** trên mỗi confirmed conversion gia tăng, B tốn **600 VNĐ cho mọi user được xử lý**, không chỉ người chuyển đổi. Nếu triển khai tới \(N=50000\) người giống population thử nghiệm:

\[
Incremental\ users
=N\widehat\Delta
=50000(0{,}02)
=\boxed{1000}.
\]

\[
Gross\ incremental\ contribution
=1000(90000)
=\boxed{90\ \text{triệu VNĐ}}.
\]

\[
Incremental\ treatment\ cost
=50000(600)
=\boxed{30\ \text{triệu VNĐ}}.
\]

\[
\boxed{
\widehat{Net}=90-30=+60\ \text{triệu VNĐ}.
}
\]

Đây là **point projection**, chưa phải doanh thu/lợi nhuận đã thu được. Chưa có fixed costs, refund margin changes, supply constraints, risk losses hoặc transportability adjustments.

Ngưỡng hòa vốn theo uplift tuyệt đối:

\[
\boxed{
\Delta_{\mathrm{BE}}=\frac{600}{90000}
=0{,}0066667
=+0{,}6667\ \mathrm{pp}.
}
\]

Điểm +2,0 pp vượt ngưỡng. Nhưng cận dưới CI **+0,4038 pp** vẫn thấp hơn **+0,6667 pp**. Vì vậy **không nên kể rằng bằng chứng đã chắc chắn đạt hòa vốn**, ngay cả khi CI cho effect không chứa 0.

## 18. Độ bất định khi quy đổi sang giá trị kinh tế

Dưới **giả định margin/cost/N cố định** và hàm net tuyến tính:

\[
\boxed{
Net(\Delta)
=50000(90000\Delta-600).
}
\]

Lấy hai cận effect CI ở mục 16:

\[
Net_{\mathrm{lo}}
\approx50000(90000\times0{,}0040383-600)
\approx\boxed{-11{,}83\ \text{triệu VNĐ}}.
\]

\[
Net_{\mathrm{hi}}
\approx50000(90000\times0{,}0359617-600)
\approx\boxed{+131{,}83\ \text{triệu VNĐ}}.
\]

**Khoảng biến đổi từ CI là [−11,83; +131,83] triệu VNĐ**, chỉ phản ánh uncertainty của effect **dưới economics cố định**. Nó **không phải prediction interval đầy đủ** của net contribution khi rollout; margin, mix, tỷ lệ hoàn tiền, số người tiếp xúc và chi phí hoạt động còn bất định.

Đây chính là khác biệt giữa:

- **Analytical finding:** “effect trên conversion có tín hiệu dương”.
- **Decision implication:** “chưa loại trừ net âm dưới economics và rủi ro đã nêu”.

Nếu Finance hỏi “có chắc có lời không?”, trả lời **“chưa đủ cơ sở để cam kết”** trung thực hơn câu “test thắng”.

## 19. Vì sao cùng một bộ số mà thông điệp cho các vai trò khác nhau?

| Người nghe | Câu hỏi của họ | Thông điệp gốc và điều cần nhấn |
| --- | --- | --- |
| **Product** | “Mở B hay giữ A?” | +2 pp; xem gate, holdout, external validity |
| **Finance** | “Net có đáng risk?” | Point +60 triệu; hurdle +0,667 pp; range còn âm |
| **Operations** | “Ai chịu support/refund?” | Support 4,0→4,7%; refund share 5→6%, chưa kết luận harm |
| **Data** | “Có thể tin con số?” | Unit user ITT, randomized toy, D7/D30 maturity, method CI |
| **Engineering** | “Mở theo giai đoạn có vận hành được?” | Kill switch, logging, monitoring, owner |
| **Risk** | “Có sự cố không được đánh đổi?” | Incident gates không bị bù bằng conversion |

**Không được thay số hoặc đổi uncertainty theo người nghe.** Tùy chỉnh đúng nghĩa là lựa chọn **ngôn ngữ, thứ tự bằng chứng và mức chi tiết**, không dùng một mẫu số khác chỉ để đạt mục tiêu thuyết phục.

## 20. Phiên bản 30 giây cho người phê duyệt

> “Trong thử nghiệm giả định 5.000 người mỗi nhóm, giao diện B đưa confirmed conversion từ **20% lên 22%**, chênh **+2,0 pp**. Điểm ước lượng quy đổi cho 50.000 người có thể tạo **+60 triệu VNĐ net trước các chi phí/rủi ro còn thiếu**, nhưng khoảng bất định vẫn chứa kịch bản lỗ và cận dưới effect chưa vượt ngưỡng hòa vốn **+0,667 pp**. Support/refund là các tín hiệu cần xem thêm. **Đề xuất:** chưa duyệt mở 100% chỉ theo điểm ước lượng; Product/Data/Ops xác minh guardrails và cân nhắc ramp hoặc RCT tiếp có holdout, với điều kiện dừng và ngày xem lại.”

Để người nghe nắm được nội dung trong 30 giây, mở bằng **đề xuất**, đưa **ba con số quan trọng** (effect, hurdle, downside) và kết thúc bằng **người chịu trách nhiệm + bước tiếp**. Không cần đọc toàn bộ bảng event QA trên phần thuyết trình chính, nhưng phải có sẵn khi được hỏi.

## 21. Phiên bản cho Finance: từ uplift đến net

Một CFO không chỉ cần biết có thêm bookings. Bản cập nhật nên có:

| Dòng đọc | Giá trị/toy | Cần kiểm tra |
| --- | ---: | --- |
| Incremental confirmations ở N=50.000 | **1.000** theo point effect | Effect có chuyển sang population mới? |
| Contribution per incremental confirmation | **90.000 VNĐ** | Có phải CM sau biến phí và refunds? |
| Incremental contribution | **90 triệu VNĐ** | Mix booking và cannibalization |
| Cost 600 VNĐ/eligible B user | **30 triệu VNĐ** | Tất cả exposed users, fixed costs? |
| **Net point** | **+60 triệu VNĐ** | Chưa tính các chi phí/rủi ro còn thiếu |
| **Net interval, chỉ theo effect CI** | **[−11,83; +131,83] triệu** | Không phải full P&L forecast |
| **Hurdle** | **+0,6667 pp** | Sensitivity theo margin/cost |

Thông điệp:

> “Có cơ hội tạo net dương, nhưng evidence hiện tại chưa loại trừ downside. Trước khi duyệt nguồn lực triển khai rộng, Finance cần xác nhận margin, cost trên mỗi người được tiếp xúc, refund economics và ngưỡng chấp nhận rủi ro; triển khai có giai đoạn giúp giới hạn cam kết và đo thêm thực tế.”

**Tránh dùng GMV như contribution margin.** Cũng không cộng “1000 bookings × giá niêm yết” rồi đặt tên lợi nhuận, vì economics của incremental users cần tính margin thực và tác động phụ.

## 22. Phiên bản cho Operations: năng lực và tín hiệu sớm

Operations cần biết **điều gì có thể làm đội quá tải ngay sau launch**. Dưới đây là những điều có thể nói từ toy:

- **Support contact rate A=200/5000=4,0%; B=235/5000=4,7%**, chênh **+0,7 pp** theo assigned users.
- Nếu coi chênh rate này là ổn định trên 50.000 users, **ước lượng mô tả** sẽ tương ứng thêm **350 người cần support**, nhưng đây **không phải effect chắc chắn**; không có CI và chưa chứng minh nguyên nhân là B.
- **Refund share trong confirmed users** từ **5,0%** lên **6,0%**, nhưng denominator là nhóm post-treatment, phải tránh suy luận nhân quả tùy tiện.
- Điều cần biết thêm: loại ticket nào tăng, thời điểm phát sinh, thời lượng xử lý, capacity theo ca, refunds đủ D30, backlog.

Một thông điệp phù hợp:

> “Chưa phát hiện cơ sở để kết luận Operations chắc chắn chịu tăng tải; tuy nhiên support/refund là tín hiệu đủ để thiết kế monitoring và capacity check trước ramp. Cần tách theo nguồn/loại ticket, đặt threshold sự cố, người trực và khả năng bật/tắt B.”

**Không chọn từ “ổn định” khi mới chỉ quan sát vài con số không có uncertainty.** Tránh biến một quan sát mô tả thành khẳng định “giao diện B gây thêm 350 tickets”.

## 23. Phiên bản cho nhóm Data/Experiment: phần chứng minh ở sau một câu

Khi analyst reviewer hỏi, cần chỉ ra:

1. **Cohort:** canonical eligible user, assignment cố định A/B, không đếm session.
2. **Outcome:** ít nhất một confirmed booking D7; event source authoritative.
3. **Time:** assignment time và bảy ngày hậu phân bổ; D30 cho refund.
4. **Estimand:** ITT B−A; không chuyển sang chỉ người click màn mới.
5. **Randomization:** kiểm tra allocation logs, SRM, crossover, sample exclusions.
6. **Missingness:** kiểm tra late events và source completeness theo arm.
7. **Uncertainty:** Wald approximation 95% là illustrative; không đại diện mọi inference methods.
8. **Subgroups:** nếu khám phá nhiều lát sau hoc, phải thận trọng với multiplicity.
9. **External validity:** liệu rollout population và supply/traffic mix có giữ hiệu ứng?
10. **Economics:** có báo rõ CM, chi phí mỗi treated user, missing cost/risk hay không?

Cùng con số **+2 pp** nhưng một nhóm A/B được randomize đúng có **thang bằng chứng khác** với so sánh “người dùng B tự chọn” có thể bị self-selection. Vì thế trong bản gửi Data, **methodology và limitations là nội dung chính**, không phải phụ chú mỹ thuật.

## 24. Phiên bản cho Engineering và Risk: điều kiện để hành động an toàn

Hai nhóm này có thể không cần tranh luận mỗi chữ số uplift. Họ cần biết:

- Feature flag có kiểm soát theo cohort và **kill switch** hoạt động không?
- Có monitor **booking confirmed integrity, payment errors, latency, support và refund** không?
- Khi nào phải **stop-for-harm**, ai được quyền rollback?
- Có dữ liệu **exposure/assignment** để so test và rollout không?
- Rủi ro bảo mật, riêng tư hoặc compliance nào **không thể được “bù” bằng conversion tốt**?
- Có kênh báo cáo incident, customer-impact assessment và lịch review không?

Một bản trình bày cho Engineering/Risk có thể bắt đầu bằng **sơ đồ điều kiện triển khai và rollback**, rồi mới liên kết tới phân tích conversion. Nếu có vấn đề tuân thủ nghiêm trọng, việc “CI uplift dương” không phải lý do để bỏ qua safeguard.

## 25. Thiết kế câu chuyện theo bối cảnh họp: cùng một dữ liệu, khác thứ tự

| Bối cảnh | Thời lượng / kênh | Thứ tự kể đề xuất |
| --- | --- | --- |
| **Họp lãnh đạo quyết định** | 3–5 phút, một trang | Decision → effect + hurdle → downside → conditions/owner |
| **Họp Finance duyệt nguồn lực** | 10–15 phút, memo + bảng | Contribution/cost model → sensitivity → risk → next step |
| **Ops review** | 15 phút, dashboard | Guardrail trend → capacity → incident ownership → ramp |
| **Data review** | 30–45 phút, notebook + appendix | Source contract → QA → inference → caveats → conclusion |
| **Bản tin cho teams phụ thuộc** | 1–2 phút, ghi chú | Điều gì sẽ thay đổi → khi nào → ai phụ trách → contact |
| **Tài liệu đọc sau họp** | Có thể tra cứu | Facts, limitations, decisions, assumptions, code provenance |

Đừng giải thích toàn bộ chuỗi ETL cho CFO nếu câu hỏi trước mắt là **có duyệt ngân sách không**; cũng đừng bỏ data quality chỉ vì executive không hỏi. Tạo **two-layer communication**: câu chuyện chính ngắn và bằng chứng kiểm toán ở phần sau.

## 26. Chọn mô hình kể chuyện: vấn đề → bằng chứng → quyết định

Một storyline dễ kiểm tra gồm:

**Context:** xác nhận booking là một điểm quan trọng của hành trình; có một giao diện B được thử.

**Tension:** số liệu conversion có tín hiệu tốt, nhưng vận hành và chi phí có thể bù mất lợi ích; chưa được phép cam kết rollout chỉ từ cột B cao hơn.

**Finding:** +2 pp với CI giả định **[+0,404; +3,596] pp**.

**Implication:** ngưỡng hòa vốn là **+0,667 pp**, nằm **bên trong** CI; point net **+60 triệu** nhưng khoảng biến đổi từ effect CI còn có phần âm.

**Choice:** giữ A, thử tiếp hoặc mở B theo giai đoạn có holdout; full launch cần đáp ứng gate đã định.

**Action:** xác minh metrics và guardrails, đặt owner, điều kiện rollback, lịch xem lại.

**Không thêm “tension” giả chỉ để kịch tính**. Nếu dữ liệu không có mâu thuẫn, câu chuyện có thể ngắn; nếu chưa có kết luận, nói thật rằng cần quyết định giữa learning và risk.

## 27. Dùng sơ đồ người nghe–bằng chứng–hành động

~~~mermaid
flowchart TD
    A["Bối cảnh: A/B UI, 5k eligible users mỗi nhóm"] --> B["Bằng chứng chung: B-A +2pp, CI, QA"]
    B --> C["Product: chọn giữ / test tiếp / ramp"]
    B --> D["Finance: margin, cost, hurdle, downside"]
    B --> E["Operations: support, refund, capacity"]
    B --> F["Data/Engineering/Risk: validity, logging, rollback"]
    C --> G["Decision owner tổng hợp và chốt phương án"]
    D --> G
    E --> G
    F --> G
    G --> H["Ghi decision log, giao owner, ấn định review date"]
~~~

Mỗi nhánh nhận **cùng core evidence** nhưng được trình bày theo câu hỏi riêng. Không tạo bốn “sự thật” cho bốn stakeholder.

## 28. Quy tắc một biểu đồ – một câu trả lời

Trước khi làm biểu đồ, ghi cạnh tên biểu đồ **câu hỏi mà nó phải trả lời**:

| Câu hỏi | Biểu đồ/hiển thị phù hợp | Lưu ý |
| --- | --- | --- |
| B conversion cao hơn A bao nhiêu? | Hai điểm tỷ lệ với đường chênh, nhãn pp rõ | Ghi n, time window, CI |
| Ước lượng effect chắc đến đâu? | **Dot-and-whisker / interval plot** của B−A | Vẽ đường 0 **và hurdle +0,667 pp** |
| Tỷ lệ support khác nhau thế nào? | Bảng/điểm 4,0% vs 4,7%, kèm số người | Chưa có CI guardrail, tránh khẳng định hại |
| B có lợi ở những economics nào? | Bảng nhạy cảm margin×cost hoặc tornado | Rõ units, scenario assumptions |
| Ramp cần kiểm tra những gate gì? | Checklist / sơ đồ điều kiện, không cần chart | Đưa threshold và owner |
| Có khác biệt theo segment không? | Small multiples với CI, n và phương pháp | Multiplicity, heterogeneity |

**Đừng vẽ biểu đồ chỉ để đầy slide.** Một câu nêu quyết định có thể hữu ích hơn ba biểu đồ khó đọc. Khi thông tin chỉ gồm vài số và người nghe cần đối soát, một **bảng nhỏ có tiêu đề kết luận** thường hiệu quả.

## 29. Chọn trục và màu sắc không làm người nghe hiểu sai

Với tỷ lệ chuyển đổi A=20% và B=22%, một trục cột **bắt đầu từ 19,5%** có thể phóng đại mức khác biệt thị giác. Nếu dùng **bar chart encoding bằng độ dài**, thường bắt đầu trục tại 0; hoặc dùng **dot plot** ghi rõ chênh +2 pp để tập trung vào effect.

Nguyên tắc:

- Trục có **đơn vị và mẫu số**, không chỉ ghi “Conversion”.
- Với percent, phân biệt **0–100%** với **0–1**; đừng trộn.
- Chênh **tuyệt đối** phải hiển thị **pp**, không ghi “+2%” nếu ý là +2 pp.
- **Confidence interval** được vẽ có chú thích method/assumptions; không dùng dải trang trí vô nghĩa.
- Màu sắc phải nhất quán theo A/B; không gán **màu xanh = chắc chắn nên launch**.
- Có chỉ dẫn đủ rõ cho người xem khó phân biệt màu; dùng shape, label, text.
- Tối giản các đường lưới/3D/pictograms gây hiểu nhầm về quy mô.

Nếu biểu đồ được cắt để phóng vùng 20–22%, **phải giải thích scale** và chọn hình thức phù hợp; không để người nghe nhầm “B cao gấp đôi A”.

## 30. Dấu hiệu một tiêu đề slide có tác dụng

So sánh:

| Tiêu đề kém | Tiêu đề có thông điệp |
| --- | --- |
| “Kết quả A/B” | “B tăng confirmed conversion +2 pp trong thử nghiệm giả định” |
| “Tác động tài chính” | “Net point +60 triệu nhưng cận dưới kịch bản effect còn âm” |
| “Giám sát vận hành” | “Support rate B cao hơn 0,7 pp; cần kiểm tra tải trước ramp” |
| “Kết luận” | “Đề xuất chưa full rollout, thử tiếp có holdout và guardrail gates” |

Tiêu đề có tính hành động vẫn phải **có giới hạn**. “B chắc chắn tốt hơn trong mọi thị trường” là tiêu đề xấu vì đi xa hơn dữ liệu.

## 31. Phân biệt message – evidence – caveat trên một slide

Một slide điều hành có thể được thiết kế thành ba lớp:

1. **Message:** “B cho tín hiệu tăng conversion, nhưng net chưa chắc đạt hurdle”.
2. **Evidence:** hai tỷ lệ 20%/22%, effect +2 pp, CI [+0,404; +3,596] pp, threshold +0,667 pp.
3. **Caveat & action:** “Population khác có thể khác; support/refund cần theo dõi; đề xuất thí điểm có holdout”.

**Không giấu caveat bằng chữ quá nhỏ** khi nó có thể thay đổi quyết định. Phần phụ lục có thể chứa chi tiết công thức và test design, nhưng lý do chưa full rollout phải **nhìn thấy ngay**.

## 32. Lựa chọn từ ngữ theo loại bằng chứng

| Bằng chứng có được | Nên viết | Tránh viết |
| --- | --- | --- |
| Mô tả từ warehouse | “Quan sát thấy tỷ lệ...” | “Tính năng làm tăng...” |
| Association | “Hai biến có tương quan...” | “X gây ra Y...” |
| A/B randomization hợp lệ | “Trong thử nghiệm, B có hiệu ứng ước lượng...” | “Mọi user rollout chắc chắn tăng...” |
| Forecast | “Theo mô hình và giả định, dự kiến...” | “Sẽ có đúng N giao dịch...” |
| Cost model giả định | “Nếu margin/cost giữ như giả định...” | “Đã tạo lợi nhuận...” |
| CI chứa vùng dưới hurdle | “Chưa loại trừ hiệu quả không đạt hòa vốn” | “Đã chắc chắn có lợi về tài chính” |
| Guardrail chưa đủ dữ liệu | “Chưa đủ evidence để đánh giá an toàn” | “Không có rủi ro” |

Một câu đúng không chỉ ở số mà còn ở **động từ**. Từ “gây ra”, “cứu được”, “cam kết”, “không có nguy cơ” mang hàm ý bằng chứng mạnh; người viết phải xác minh design có hỗ trợ chúng không.

## 33. Data storytelling không được biến tương quan thành tác động

Giả sử dashboard quan sát thấy người dùng **tự chọn** xem hướng dẫn xác nhận thường có conversion cao hơn. Đó có thể vì họ có ý định thuê mạnh hơn từ đầu. Nếu không có randomization hoặc thiết kế nhân quả phù hợp:

\[
\text{Observed difference}
\neq\text{Treatment effect (tự động)}.
\]

Một câu phù hợp:

> “Nhóm người dùng mở hướng dẫn có tỷ lệ xác nhận cao hơn. Đây là **association**, cần đánh giá selection bias hoặc thử nghiệm có đối chứng trước khi nói tính năng tạo ra incremental confirmations.”

**Không thay bằng vài biến hồi quy rồi mặc định đã loại hết confounding**. Storytelling phải nêu đúng mức hỗ trợ nhân quả của design, và tránh tối ưu hình thức nhằm che đi độ yếu của bằng chứng.

## 34. Đừng chỉ nói average: cần đúng audience và đúng population

Một thử nghiệm có thể được chạy trên **một nhóm user đủ điều kiện**, trong khi rollout toàn hệ thống có:

- Thành phố và nguồn cung khác nhau.
- Tỷ lệ người dùng mới/quay lại khác.
- Mức tải hạ tầng và kênh hỗ trợ khác.
- Các phiên bản app khác.
- Thời điểm khuyến mãi và nhu cầu theo mùa khác.

Vì vậy phần bối cảnh nên ghi **population đã thử** và **population muốn áp dụng** thành hai ô riêng. Khi hai ô khác nhau, phải có **transportability assessment, sensitivity hoặc validation**. Không đưa con số “+2 pp” lên headline toàn quốc nếu chỉ thử một nhóm mà chưa có kiểm tra.

Một analyst giỏi biết thay một câu tự tin bằng:

> “Trong population đã thử, effect ước lượng là +2 pp. Khả năng duy trì hiệu quả khi mở rộng tới nhóm user khác cần được xác minh qua holdout/ramp có đối chứng.”

## 35. Một câu chuyện có nhiều mục tiêu mâu thuẫn phải trình bày trade-off

Các stakeholder có thể muốn:

- Product: tăng số confirmed bookings.
- Finance: giảm cost trên mỗi incremental booking.
- Operations: giảm ticket backlog.
- Risk: tránh payment/compliance incidents.
- Người dùng: giảm thao tác khó hiểu, không bị tính phí bất ngờ.

Không nhất thiết tồn tại một phương án tốt nhất cho **mọi** mục tiêu. Một decision memo nên có:

| Phương án | Ưu điểm có thể có | Điều có thể khiến không chấp nhận |
| --- | --- | --- |
| **Giữ A** | Không phát sinh cost/risk mới do B | Bỏ lỡ uplift nếu B tốt |
| **Thử B tiếp** | Tăng precision/kiểm tra guardrails | Tốn thời gian và cost |
| **Ramp giới hạn có holdout** | Học operational impact, giới hạn exposure | Cần kill switch và kiểm soát measurement |
| **Mở 100% ngay** | Tận dụng effect nếu bền vững | Cost và rủi ro lan rộng, mất đối chứng |

Đừng giấu mâu thuẫn bằng một điểm tổng hợp không minh bạch. Các **guardrails không được phép đánh đổi** nên là **gate riêng**, không cộng vào trung bình với conversion để tạo ra score có vẻ khoa học.

## 36. Lập kế hoạch nội dung từ cuộc họp, không từ danh sách biểu đồ

Một kế hoạch giao tiếp có thể gồm bốn cột:

| Thời điểm | Thông tin người nghe cần | Artifact | Phản hồi mong đợi |
| --- | --- | --- | --- |
| **Trước họp** | Quyết định, dữ liệu as-of, các lựa chọn | One-page decision brief | Đọc trước, xác nhận agenda |
| **Mở họp** | Recommendation, 2–3 reasons, risk gate | Một slide tổng quan | Hiểu vấn đề cần chốt |
| **Thảo luận** | Assumptions, CI, economics, guardrails | Backup slides/appendix | Challenge bằng chứng, sửa assumptions |
| **Chốt** | Phương án, owner, trách nhiệm và deadline | Decision log | Phê duyệt/tạm giữ/yêu cầu kiểm tra |
| **Sau họp** | Điều kiện thay đổi, kết quả thực thi | Theo dõi rollout + memo cập nhật | Thực thi/review/rollback |

Nếu cuộc họp chỉ nhằm **thông báo**, đừng đòi người nghe phải duyệt rollout. Nếu cuộc họp nhằm **duyệt**, không được dành toàn bộ thời gian trình diễn EDA mà hết giờ chưa nêu lựa chọn.

## 37. Viết các câu hỏi phản biện trước khi thuyết trình

| Câu hỏi có thể được hỏi | Một câu trả lời trung thực |
| --- | --- |
| “B hơn A bao nhiêu?” | **+2 pp**, từ 20 lên 22%, tức +10% tương đối |
| “Có chắc B tốt hơn không?” | CI xấp xỉ cho effect là **[+0,404; +3,596] pp** dưới assumptions, không đảm bảo mọi rollout |
| “Có chắc kinh tế có lời?” | **Không**; hurdle +0,667 pp nằm trong effect CI, net range còn phần âm |
| “+60 triệu là tiền đã có?” | **Không**, là point projection cho 50.000 eligible users tương lai |
| “Tại sao không rollout luôn nếu CI không chứa 0?” | **Different question**: \(\Delta>0\) không đồng nghĩa \(\Delta>\Delta_{\mathrm{BE}}\), còn guardrails |
| “Support có tăng không?” | B quan sát +0,7 pp; chưa đánh giá uncertainty và causality của guardrail |
| “Kết quả dùng được cho mọi khu vực?” | Chưa xác minh external validity trên population khác |
| “Nếu số liệu event thiếu thì sao?” | Đánh dấu invalid/provisional, điều tra trước khi quyết định |
| “Đến khi nào mới chốt?” | Cần decision date, maturity và gate được phê duyệt trong plan |
| “Ai chịu trách nhiệm rollback?” | Engineering/Product owner được giao và ký trong decision log |

**Không tạo vẻ tự tin bằng cách trả lời thay một câu khác.** Nếu stakeholder hỏi **sự khác nhau ở khách mới**, mà experiment không đủ sample subgroup, hãy nói “chưa đủ bằng chứng” rồi nêu phương án kiểm tra.

## 38. Phân biệt mức chắc chắn với mức khẩn cấp

Hai yếu tố có thể khác nhau:

- **Độ chắc chắn cao, quyết định không khẩn:** có thể kiểm tra kỹ triển khai, làm migration plan và review tài chính.
- **Độ chắc chắn thấp, hậu quả nếu bỏ qua rất lớn:** phải kích hoạt cơ chế an toàn/phòng ngừa trước, dù nguyên nhân còn điều tra.
- **Độ chắc chắn thấp, tác động nhỏ và đảo ngược dễ:** có thể pilot có đối chứng để học tiếp.
- **Độ chắc chắn cao nhưng không đủ giá trị kinh tế:** có thể không triển khai dù effect có ý nghĩa thống kê.

Vì vậy story phải có **mức độ rủi ro của quyết định**, không chỉ mức “statistical significance”. Một cải thiện UX có thể được phép học theo giai đoạn; một thay đổi đe dọa bảo mật dữ liệu không nên được thử bừa chỉ vì cần thêm số liệu.

## 39. SQL: một bảng fact chung để các câu chuyện không lệch số

Ví dụ PostgreSQL-style dưới đây tự chứa số liệu **giả định**, để kiểm tra tử số/mẫu số trước khi truyền thông. **SQL không thay cho kiểm toán event source, assignment hay outcome maturity ở production.**

~~~sql
WITH experiment_summary(
    arm, assigned_users, confirmed_users,
    support_users, refunded_confirmed_users
) AS (
    VALUES
      ('A', 5000, 1000, 200, 50),
      ('B', 5000, 1100, 235, 66)
),
facts AS (
    SELECT
        arm,
        assigned_users,
        confirmed_users,
        support_users,
        refunded_confirmed_users,
        assigned_users - confirmed_users AS not_confirmed_users,
        confirmed_users::numeric
          / NULLIF(assigned_users, 0) AS confirmed_rate,
        support_users::numeric
          / NULLIF(assigned_users, 0) AS support_rate,
        refunded_confirmed_users::numeric
          / NULLIF(confirmed_users, 0) AS refund_share_confirmed,
        refunded_confirmed_users::numeric
          / NULLIF(assigned_users, 0) AS refund_per_assigned_rate,
        (assigned_users > 0
          AND confirmed_users BETWEEN 0 AND assigned_users
          AND support_users BETWEEN 0 AND assigned_users
          AND refunded_confirmed_users BETWEEN 0
                                   AND confirmed_users) AS counts_valid
    FROM experiment_summary
),
paired AS (
    SELECT
        MAX(confirmed_rate) FILTER (WHERE arm='A') AS p_a,
        MAX(confirmed_rate) FILTER (WHERE arm='B') AS p_b,
        MAX(support_rate) FILTER (WHERE arm='A') AS s_a,
        MAX(support_rate) FILTER (WHERE arm='B') AS s_b,
        MAX(refund_share_confirmed)
          FILTER (WHERE arm='A') AS r_a,
        MAX(refund_share_confirmed)
          FILTER (WHERE arm='B') AS r_b,
        COUNT(*) AS arms,
        SUM(assigned_users) AS assigned_n,
        BOOL_AND(counts_valid) AS all_counts_valid
    FROM facts
)
SELECT
    assigned_n, p_a, p_b,
    100*(p_b-p_a) AS conversion_diff_pp,
    100*(s_b-s_a) AS support_diff_pp,
    100*(r_b-r_a) AS refund_share_diff_pp,
    (arms=2 AND all_counts_valid
      AND assigned_n=10000
      AND p_a=0.20 AND p_b=0.22
      AND s_a=0.04 AND s_b=0.047
      AND r_a=0.05 AND r_b=0.06
    ) AS arithmetic_qa_pass
FROM paired;
~~~

Expected arithmetic output: 10.000 assigned users; conversion **20% và 22%**; **+2 pp**; support **4,0% và 4,7%**, **+0,7 pp**; refund share **5% và 6%**, **+1 pp**; arithmetic_qa_pass=TRUE.

**Lưu ý về ngữ nghĩa:** refund_share_confirmed có mẫu số **những người confirmed trong mỗi arm**. Không diễn giải nó như effect ITT trên refunds vì subgroup hậu treatment khác nhau. Trong production còn cần check unique user, assignment/event-time, D7/D30 maturity, SRM, refunds restatement và cost source.

## 40. Python: tính các facts mà mọi bản trình bày dùng chung

Mã Python standard library tự chứa sau tái lập effect và economics; **được cung cấp để người học chạy sau**, không chạy trong bước biên soạn bài:

~~~python
from math import sqrt, isclose

# Synthetic ITT example: independent assigned eligible users.
n_a, x_a = 5_000, 1_000
n_b, x_b = 5_000, 1_100
p_a, p_b = x_a/n_a, x_b/n_b
effect = p_b-p_a
relative = effect/p_a

se = sqrt(
    p_a*(1-p_a)/n_a +
    p_b*(1-p_b)/n_b
)
ci = (effect-1.96*se, effect+1.96*se)

future_users = 50_000
margin_per_incremental_user = 90_000
cost_per_treated_user = 600
break_even = cost_per_treated_user/margin_per_incremental_user

def projected_net(delta):
    return future_users * (
        margin_per_incremental_user*delta
        - cost_per_treated_user
    )

facts = {
    "control_conversion": p_a,
    "treatment_conversion": p_b,
    "effect_pp": 100*effect,
    "relative_uplift": relative,
    "effect_ci_pp": tuple(100*x for x in ci),
    "hurdle_pp": 100*break_even,
    "incremental_confirmed_point": future_users*effect,
    "incremental_contribution_vnd":
        future_users*effect*margin_per_incremental_user,
    "treatment_cost_vnd":
        future_users*cost_per_treated_user,
    "net_point_vnd": projected_net(effect),
    "net_effect_ci_vnd":
        (projected_net(ci[0]), projected_net(ci[1])),
}

assert isclose(p_a, .20)
assert isclose(p_b, .22)
assert isclose(effect, .02)
assert isclose(se, .008143709228600932)
assert isclose(ci[0], .004038329911942164)
assert isclose(ci[1], .03596167008805781)
assert isclose(break_even, .006666666666666667)
assert isclose(facts["net_point_vnd"],60_000_000)
assert isclose(facts["incremental_confirmed_point"], 1000)
print(facts)
~~~

Đầu ra là **các facts giả định có cấu trúc**, không phải một quyết định tự động. Việc in dictionary có thể phù hợp môi trường thực hành, nhưng trong hệ thống thật cần **source governance**; dữ liệu nhạy cảm không nên log tự do.

## 41. Python: chuyển facts thành các câu dùng chung, không tự sửa kết quả

Hàm định dạng dưới tiếp tục từ **facts** ở mục 40:

~~~python
def fmt_million(v):
    return f"{v/1_000_000:+.2f} triệu VNĐ"

main_fact = (
    f"B-A = {facts['effect_pp']:+.1f} pp; "
    f"95% Wald CI = "
    f"[{facts['effect_ci_pp'][0]:+.3f}, "
    f"{facts['effect_ci_pp'][1]:+.3f}] pp."
)
finance_fact = (
    f"Net point = {fmt_million(facts['net_point_vnd'])}; "
    f"economic hurdle = {facts['hurdle_pp']:.3f} pp; "
    f"fixed-economics CI-transformed net = "
    f"[{fmt_million(facts['net_effect_ci_vnd'][0])}; "
    f"{fmt_million(facts['net_effect_ci_vnd'][1])}]."
)
decision_sentence = (
    "Chưa full rollout tự động từ point estimate; "
    "xác minh guardrails và cân nhắc thử tiếp có holdout."
)

assert "+2.0 pp" in main_fact
assert "-11.83 triệu VNĐ" in finance_fact
assert "+131.83 triệu VNĐ" in finance_fact
print("CORE FACT:", main_fact)
print("FINANCE:", finance_fact)
print("DECISION:", decision_sentence)
~~~

Đây là **template xuất bản nội dung**, không phải công thức tự động quyết định. Các câu về causal validity, guardrails, risk tolerance và external population vẫn cần người có trách nhiệm xác minh. Đừng để template thay các câu hỏi thực sự quan trọng.

## 42. R base: đối chiếu con số, không thay đổi câu chuyện

Mã dùng base R để người học kiểm tra chéo số liệu:

~~~r
nA <- 5000; cA <- 1000
nB <- 5000; cB <- 1100
pA <- cA/nA
pB <- cB/nB
effect <- pB-pA
se <- sqrt(pA*(1-pA)/nA + pB*(1-pB)/nB)
ci <- effect + c(-1,1)*1.96*se

N <- 50000
margin <- 90000
cost <- 600
be <- cost/margin
net <- function(d) N*(margin*d-cost)

stopifnot(
  abs(effect-.02)<1e-12,
  abs(se-.008143709228600932)<1e-12,
  abs(ci[1]-.004038329911942164)<1e-12,
  abs(ci[2]-.03596167008805781)<1e-12,
  abs(be-.006666666666666667)<1e-12,
  abs(net(effect)-60000000)<1e-6
)
cat("A/B rates:",pA,pB,"\n")
cat("Difference in pp:",100*effect,"\n")
cat("Wald 95% CI pp:",100*ci,"\n")
cat("Break-even pp:",100*be,"\n")
cat("Net point and transformed bounds VND:",
    net(effect),net(ci),"\n")
~~~

Python và R đều dùng **cùng estimand và cùng assumptions**, nên chỉ nên khác nhau do rounding nếu cùng method. Không dùng câu “R và Python cho giống nhau” để chứng minh **source-of-truth, randomization hoặc external validity đã đúng**; chúng chỉ kiểm tra lại phép tính toy.

## 43. Bố cục một decision slide có thể kiểm toán

Gợi ý bố cục **không phụ thuộc phần mềm trình chiếu**:

| Vị trí | Nội dung | Giới hạn |
| --- | --- | --- |
| **Đầu trang** | Câu đề xuất có điều kiện | Không có headline phóng đại |
| **Trái** | Dot plot B−A +2 pp, CI [+0,404;+3,596] pp | Hiển thị zero và hurdle +0,667 pp |
| **Phải** | Economics: +60 triệu point; range [−11,83;+131,83] triệu | Ghi “effect CI transformed; fixed assumptions” |
| **Dưới** | Guardrails: support 4,0→4,7%; refund share 5,0→6,0% | Ghi dữ liệu mô tả, refund post-treatment denom |
| **Chân trang** | Source/test cut, D7/D30, n, method, as-of, owner | Đủ đọc, không giấu limitations |

**Bản một trang không nhất thiết là một slide.** Nếu các caveat quan trọng không thể đọc trên màn hình, một **memo 1–2 trang** có hyperlink tới appendix có thể là hình thức phù hợp hơn. Mục tiêu là **quyết định được kiểm soát**, không phải tối đa mật độ hình ảnh.

## 44. Bài tập độc lập: một kết quả, bốn nhóm người nghe

Đây là một **bộ dữ liệu giả định riêng biệt**, không cộng vào ví dụ A/B ở trên. Một đội thử một phiên bản **hướng dẫn trả xe** khác, với control **C** và treatment **D**. Người học đóng vai analyst phải chuẩn bị **một decision brief** cho cuộc họp mà Product quyết định, Finance duyệt chi phí, Operations chịu tải hỗ trợ và Data kiểm tra phép thử.

Giả định được cho sẵn:

- Đơn vị gán là **eligible user**, randomization **1:1**, không crossover/interference trong toy, D7 đã mature, nguồn COMPLETE.
- Outcome chính: một người dùng có ít nhất một **booking confirmed D7** sau assignment; ITT theo assigned user.
- Chi phí phương án D **700 VNĐ cho mỗi eligible user được gán D**, kể cả người không chuyển đổi.
- Contribution margin trên **mỗi incremental confirmed user** là **100.000 VNĐ**, nếu effect giữ khi rollout.
- Có thể mở D cho **20.000 eligible users tương lai** cùng target population, nhưng phải xem transportability.
- Chưa tính fixed setup, refund/complaint harm, supply mix và các rủi ro khác.
- Khoảng bất định dùng **normal-Wald two-sided 95%** chỉ để thực hành, giả định người dùng độc lập.

| Chỉ tiêu | Control C | Treatment D |
| --- | ---: | ---: |
| **Assigned eligible users** | **4.000** | **4.000** |
| **Confirmed users D7** | **800** | **848** |
| **Not confirmed D7** | **3.200** | **3.152** |
| **Users contacting support D7** | **160** | **204** |

Tất cả con số chỉ thuộc **bài tập C/D**; không lấy hurdle, margin, cost hoặc số người từ ví dụ A/B để giải.

### 44.1. Câu hỏi số học

1. Tính confirmed conversion C và D, chênh **D−C** theo pp và uplift tương đối theo C.
2. Tính **SE** và Wald 95% CI cho chênh hai tỷ lệ. Chuyển hai cận sang pp và kiểm tra có chứa 0 không.
3. Tính **break-even uplift** theo 100.000 VNĐ margin và 700 VNĐ cost mỗi treated user.
4. Với 20.000 eligible users, tính incremental confirmed users theo point effect, contribution, incremental treatment cost và point net.
5. Biến đổi cận CI của effect qua \(Net(\Delta)=N(CM\Delta-Cost)\) khi N, CM, Cost cố định. Khoảng net có thể âm không? Đó có phải full forecast profit interval không?
6. Tính support contact rates C/D và chênh theo pp. Có thể khẳng định D **gây** tăng support từ bốn số quan sát này không?
7. Nêu ít nhất năm điều kiện nguồn/dữ liệu phải xác thực nếu muốn coi thử nghiệm thật có giá trị nhân quả.

### 44.2. Câu hỏi theo người nghe

8. Viết một **tiêu đề slide cho Product owner** cần chọn “giữ C / tiếp tục RCT / ramp D / rollout toàn bộ”.
9. Viết một **bản cập nhật Finance 3–4 câu**, nêu net point, hurdle, downside và các giả định.
10. Viết một **thông điệp Operations 3 câu**: điều gì đã quan sát, điều gì chưa biết, cần giám sát gì?
11. Viết **hai câu cho Data reviewer** về estimand, đơn vị và limitations của confidence interval.
12. Viết một **câu hành động** có chữ “nếu... thì...” và owner, thay vì nói “cần theo dõi”.
13. Nếu có thêm bằng chứng compliance risk khó đảo ngược, decision gate thay đổi ra sao dù conversion point dương?
14. Chọn một đồ thị cho effect/uncertainty, nêu **đường tham chiếu nào** cần có để tránh hiểu nhầm.
15. Phát hiện lỗi trong headline: “**D tăng tỷ lệ đặt xe 6 điểm phần trăm và chắc chắn mang lại 10 triệu đồng**.”
16. Chỉ ra vì sao một email 30 giây cho người duyệt không nên chứa 20 dòng SQL, nhưng vẫn cần **link tới phương pháp/QA**.
17. Viết **decision memo 5–7 câu**, gồm bối cảnh, bằng chứng, giới hạn, lựa chọn, gate, owner và review date.

**Hãy tự giải trước khi xem đáp án.** Mục tiêu không chỉ là số tính đúng mà còn là **phạm vi diễn giải và hành động phù hợp với từng vai trò**.

## 45. Đáp án bài tập: từ chênh tỷ lệ tới bất định và giá trị

### 45.1. Tỷ lệ và effect

\[
\widehat p_C=\frac{800}{4000}
=0{,}20=20{,}0\%.
\]

\[
\widehat p_D=\frac{848}{4000}
=0{,}212=21{,}2\%.
\]

\[
\boxed{
\widehat\Delta_{D-C}=0{,}212-0{,}20
=0{,}012
=+1{,}2\ \mathrm{pp}.
}
\]

Tăng tương đối:

\[
\frac{0{,}212-0{,}20}{0{,}20}
=\boxed{+6\%\ \text{tương đối}}.
\]

**Không được đổi +6% tương đối thành +6 pp**. Hai đơn vị khác nhau.

### 45.2. Standard error và CI 95%

\[
\widehat{SE}=\sqrt{
\frac{0{,}20(0{,}80)}{4000}
+
\frac{0{,}212(0{,}788)}{4000}}
\approx\boxed{0{,}00904234}.
\]

\[
\boxed{
CI_{95\%}(\Delta)
\approx0{,}012\pm1{,}96(0{,}00904234)
=[-0{,}005723;\ +0{,}029723].
}
\]

\[
\boxed{
CI_{95\%}\approx[-0{,}5723;\ +2{,}9723]\ \mathrm{pp}.
}
\]

Khoảng **chứa 0**. Đó không chứng minh D không có effect; nó cho biết còn độ bất định đáng kể với 4.000 người mỗi nhóm và phương pháp minh họa. Một frequentist CI không phải xác suất 95% rằng effect cố định nằm trong khoảng vừa thấy.

### 45.3. Economic hurdle

\[
\boxed{
\Delta_{\mathrm{BE}}
=700/100000
=0{,}007=+0{,}7\ \mathrm{pp}.
}
\]

Điểm effect **+1,2 pp** cao hơn hurdle **+0,7 pp**. Nhưng CI còn bao gồm effect **dưới ngưỡng hòa vốn**, thậm chí âm, nên không có cơ sở tuyên bố chắc chắn D mang lại net dương.

### 45.4. Projection cho 20.000 người

\[
Incremental\ confirmed
=20000(0{,}012)=\boxed{240}.
\]

\[
Gross\ incremental\ contribution
=240(100000)=\boxed{24\ \text{triệu VNĐ}}.
\]

\[
Incremental\ cost
=20000(700)=\boxed{14\ \text{triệu VNĐ}}.
\]

\[
\boxed{
Point\ net=24-14=+10\ \text{triệu VNĐ}.
}
\]

Đây là **dự phóng từ point estimate**, không phải số tiền thực tế hay net chắc chắn.

### 45.5. Khoảng net từ CI effect

\[
Net(\Delta)=20000(100000\Delta-700).
\]

\[
\boxed{
CI\text{-transformed net range}
\approx[-25{,}45;\ +45{,}45]\ \text{triệu VNĐ}.
}
\]

Khoảng có phần **âm**. Vì giả định margin/cost/N là hằng số nên chưa phải prediction interval đầy đủ cho P&L khi rollout.

### 45.6. Support guardrail

\[
Support_C=160/4000=4{,}0\%,
\]

\[
Support_D=204/4000=5{,}1\%.
\]

Chênh mô tả:

\[
\boxed{5{,}1-4{,}0=+1{,}1\ \mathrm{pp}.}
\]

Không từ đó kết luận D **chắc chắn gây** tăng support +1,1 pp. Với giả định gán ngẫu nhiên và đo lường đúng, có thể ước lượng effect ITT của guardrail, nhưng vẫn cần SE/CI hoặc thiết kế inference phù hợp, outcome maturity, multiple metrics policy, xem loại ticket và chi phí hỗ trợ.

### 45.7. Kiểm tra chất lượng trước khi kể chuyện

Trong hệ thống thật phải có:

1. Assignment logs theo **canonical user ID** và stable A/B.
2. Eligible cohort trước treatment, không lọc người đã tương tác D.
3. Confirmed event authoritative, đúng D7, watermark và dedup.
4. SRM và crossovers được kiểm tra, exclusions được ghi.
5. Missingness theo arm không dẫn tới bias.
6. Guardrail support cùng time window, unit và source có thể đối soát.
7. Không có interference hoặc phải đổi design/inference.
8. Population rollout và CM/cost mới có evidence thực tế hỗ trợ.

Chưa đạt những kiểm tra này thì một con số tính đúng vẫn có thể là **bằng chứng sai để quyết định**.

## 46. Đáp án: cùng một kết quả, bốn thông điệp khác nhau

### 46.1. Tiêu đề cho Product

> “D cho tín hiệu tăng confirmed conversion **+1,2 pp**, nhưng uncertainty còn lớn; đề xuất **chưa full rollout**, tiếp tục kiểm chứng có đối chứng và monitoring.”

### 46.2. Tóm tắt cho Finance

> “Nếu hiệu quả +1,2 pp bền vững trên 20.000 users và contribution/cost giữ đúng giả định, điểm net dự phóng **+10 triệu VNĐ**. Hurdle hòa vốn là **+0,7 pp**, nhưng khoảng effect còn bao gồm mức thấp hơn hurdle; khoảng net biến đổi từ CI là **[−25,45; +45,45] triệu**, chưa gồm các nguồn bất định khác. Cần xác minh CM thực, cost trên mọi treated user và downside trước khi duyệt triển khai toàn diện.”

### 46.3. Thông điệp cho Operations

> “Support contact rate quan sát là **4,0% ở C** và **5,1% ở D** (+1,1 pp). Chưa có đủ inference để khẳng định D gây tăng tải; cần phân loại ticket, đo uncertainty và bảo đảm dữ liệu hoàn chỉnh. Trước một đợt ramp, Operations cần biết owner, capacity theo ca, ngưỡng escalation và cách rollback.”

### 46.4. Thông điệp cho Data

> “Primary estimand là **ITT D−C trên assigned eligible users**, confirmed booking D7, n=4.000 mỗi arm; point +1,2 pp với Wald CI xấp xỉ **[−0,5723; +2,9723] pp** trong giả định người dùng độc lập. Cần kiểm tra randomization/SRM, source completeness, D7 maturity, multiple looks và applicability cho population rollout trước khi dùng làm causal recommendation.”

### 46.5. Một câu hành động có điều kiện

> “**Nếu** nguồn confirmed D7, assignment và support guardrails qua kiểm tra, không có rủi ro nghiêm trọng và feature có kill switch, **thì** Product owner phê duyệt kế hoạch thử thêm có holdout do Data đo lường và Operations giám sát; **nếu không**, giữ C, sửa vấn đề và đánh giá lại vào ngày đã chốt.”

Đây chỉ là **decision pattern**, không phải chỉ thị thực thi cho một hệ thống thật.

### 46.6. Chọn hình và bắt lỗi headline

Với effect và uncertainty, chọn **dot-and-whisker plot** của D−C kèm **đường 0 pp** và **đường hurdle +0,7 pp**. Hãy ghi CI method, n và cửa sổ metric. Vì CI **[−0,5723; +2,9723] pp** đi qua cả 0 và hurdle, hình cần cho thấy **sự thiếu chắc chắn** chứ không bôi màu “thắng”.

Headline sai: “D tăng tỷ lệ đặt xe **6 điểm phần trăm** và **chắc chắn** mang lại 10 triệu”. Có ít nhất hai lỗi:

1. **6% tương đối** bị đánh tráo thành **6 pp**; chênh đúng là **+1,2 pp**.
2. **+10 triệu** là point projection theo giả định economics, trong khi effect CI còn phủ net âm.

Một email 30 giây cho người duyệt cần **recommendation, con số chính, risk và next step**. 20 dòng SQL có thể đặt ở appendix/link kiểm toán; **không nên thay bằng một câu “Data đã check hết” thiếu chứng cứ**.

### 46.7. Decision memo mẫu 5–7 câu

> “Trong thử nghiệm giả định 4.000 người mỗi nhóm, D có confirmed conversion **21,2%** so với C **20,0%**, chênh ITT **+1,2 pp**. Wald CI 95% xấp xỉ **[−0,5723; +2,9723] pp**, còn ngưỡng hòa vốn theo contribution 100.000 VNĐ/incremental confirmed và cost 700 VNĐ/treated user là **+0,7 pp**, nên hiện **chưa loại trừ kết quả không đạt hòa vốn**. Nếu ngoại suy trên 20.000 eligible users tương tự, point net **+10 triệu VNĐ**, nhưng khoảng biến đổi theo CI còn có thể âm. Support contact rate D cao hơn mô tả **1,1 pp**, cần kiểm tra uncertainty và năng lực xử lý. **Đề xuất** Product owner giữ đối chứng hoặc thử thêm có giới hạn thay vì full rollout, chỉ khi Data xác nhận assignment/source đủ maturity, Operations xác nhận guardrails và Engineering có rollback. Buổi review tiếp theo phải có ngày, owner, dataset as-of và gate xác nhận rõ ràng.”

Nếu có một rủi ro compliance khó đảo ngược, hành động cần **ưu tiên hạn chế nguy cơ và xác minh** theo policy trước cả pilot; một effect point dương không thay thế xác minh an toàn.

## 47. Python kiểm tra bài tập, không trộn hai tình huống

Mã Python standard library **độc lập** với biến A/B ở mục 40:

~~~python
from math import sqrt, isclose

# Independent synthetic exercise C/D.
n_c, x_c = 4000, 800
n_d, x_d = 4000, 848
p_c, p_d = x_c/n_c, x_d/n_d
delta_cd = p_d-p_c
se_cd = sqrt(
    p_c*(1-p_c)/n_c +
    p_d*(1-p_d)/n_d
)
lo_cd = delta_cd-1.96*se_cd
hi_cd = delta_cd+1.96*se_cd

N_ex = 20000
margin_ex = 100000
cost_ex = 700
hurdle_ex = cost_ex/margin_ex
def net_ex(d):
    return N_ex*(margin_ex*d-cost_ex)

support_c, support_d = 160/4000, 204/4000

assert isclose(p_c,.20)
assert isclose(p_d,.212)
assert isclose(delta_cd,.012)
assert isclose(se_cd,.0090423448286382)
assert isclose(lo_cd,-.00572299586413089)
assert isclose(hi_cd,.029722995864130856)
assert isclose(hurdle_ex,.007)
assert isclose(N_ex*delta_cd,240)
assert isclose(net_ex(delta_cd),10_000_000)
assert isclose(net_ex(lo_cd),-25445991.72826178)
assert isclose(net_ex(hi_cd),45445991.72826172)
assert isclose(support_d-support_c,.011)

print({
    "effect_pp":100*delta_cd,
    "ci_pp":[100*lo_cd,100*hi_cd],
    "hurdle_pp":100*hurdle_ex,
    "net_point_million":net_ex(delta_cd)/1e6,
    "net_bounds_million":[net_ex(lo_cd)/1e6,
                          net_ex(hi_cd)/1e6],
    "support_diff_pp":100*(support_d-support_c),
})
~~~

Code xác minh tính toán toy, **không tự xác nhận randomization, data validity, external validity hay safety**. Không copy kết quả C/D vào câu chuyện A/B vì sample size, cost, margin và effect khác nhau.

## 48. Khi bằng chứng chưa đủ để kể một kết luận mạnh

Một analyst có thể gặp tình huống:

- Thiếu đối chứng, nên chưa đo được tác động.
- Dataset chưa mature D7/D30, nên mẫu số chưa đủ.
- Một subgroup có sample size quá ít.
- Kết quả phụ thuộc vào một giả định margin/cost chưa xác nhận.
- Hệ thống tracking thay đổi trong quá trình thu thập.
- Các stakeholder chưa thống nhất **mục tiêu/tiêu chí quyết định**.

Khi đó, cấu trúc câu chuyện tốt là:

1. **Điều biết chắc:** dữ kiện có thể đối chiếu và chất lượng nguồn.
2. **Điều chưa biết:** impact, causal attribution, applicability, risk.
3. **Ảnh hưởng của thiếu thông tin:** nếu sai thì quyết định sẽ thay đổi thế nào?
4. **Việc cần làm để giảm uncertainty:** dữ liệu, thí nghiệm, owner và thời gian.
5. **Quyết định tạm thời:** giữ trạng thái hiện tại, hành động an toàn, hay thử ở quy mô đủ nhỏ.

Ví dụ:

> “Chúng ta quan sát conversion ở nhóm dùng hướng dẫn cao hơn, nhưng người dùng tự chọn vào hướng dẫn và tracking còn thiếu ở một số phiên bản app. **Hiện không đủ bằng chứng nhân quả để cam kết rollout.** Đề xuất trước mắt là sửa nguồn và thiết kế thử nghiệm có đối chứng khi rủi ro cho phép; sau khi dữ liệu đạt chất lượng mới quay lại quyết định.”

Đây vẫn là **storytelling hữu ích** vì người nghe biết **vì sao chưa hành động và điều gì sẽ mở khóa quyết định**. Không được biến sự thiếu bằng chứng thành một câu “không làm gì cả” vô thời hạn.

## 49. Đánh giá bản trình bày bằng hành vi hiểu và quyết định, không bằng số slide

Trước khi gửi, thử bản tóm tắt với một người **không tham gia phân tích**:

| Câu hỏi kiểm tra | Dấu hiệu bản brief đạt |
| --- | --- |
| Người nghe nói lại được **metric và mẫu số**? | “Confirmed D7 trên assigned users” |
| Phân biệt **2 pp và 10% tương đối**? | Không dùng lẫn %/pp |
| Nêu đúng **quy mô áp dụng**? | 5.000/user mỗi arm trong trial; 50.000 rollout chỉ là projection |
| Biết con số nào là **ước lượng**? | +60 triệu không phải lợi nhuận đã có |
| Biết **điều chưa chắc**? | Hurdle nằm trong CI, guardrails/external validity |
| Nói được **ai quyết định và lựa chọn gì**? | Product owner cân nhắc hold/test/ramp/launch |
| Biết **điều gì sẽ làm đổi quyết định**? | Data quality, economics, safety gate, review |
| Có thể truy ngược về **source/method**? | Phụ lục chỉ rõ công thức, QA, dataset as-of |

Một bài thuyết trình có thể gây ấn tượng nhưng **thất bại** nếu khán giả nhớ “B +10% nên chắc có lợi” thay vì nắm rủi ro. Hãy đánh giá theo **độ đúng của hiểu biết và chất lượng quyết định**, không chỉ theo mức độ bị thuyết phục.

Sau họp, theo dõi xem decision log có **phương án, owner, thời hạn, điều kiện review/rollback** không. Nếu không, cần cải thiện cách nối evidence với action, kể cả khi biểu đồ rất được yêu thích.

## 50. Những sai lầm phổ biến khi xác định người nghe và kể chuyện

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| **Làm biểu đồ trước khi biết ai quyết định** | Nhiều hình nhưng không có lựa chọn | Viết decision statement trước |
| **Gửi cùng một bộ 40 slide cho mọi vai trò** | Người nghe không tìm được phần liên quan | Core facts chung, layers theo persona |
| **Không xác định người phê duyệt** | Cuộc họp không ai chốt việc | Decision owner và approval path |
| **Chỉ quan tâm người có mặt, quên người bị ảnh hưởng** | Bỏ guardrail/UX/privacy | Stakeholder map bao gồm người dùng |
| **Không nói mục tiêu cuộc họp** | Người nghe không biết đang duyệt hay cập nhật | Agenda: decide / inform / review |
| **Tiêu đề chỉ ghi “Kết quả”** | Không có insight/action | Message title có số và điều kiện |
| **Tiêu đề “B thắng tuyệt đối”** | Phóng đại evidence | Effect/uncertainty đúng population |
| **Dùng conversion % nhưng không ghi mẫu số** | Không biết session hay user | Explicit metric contract |
| **Lẫn tăng +2 pp với +2%** | Hiểu sai effect magnitude | Định nghĩa absolute và relative |
| **Cắt trục cột để +2 pp trông rất lớn** | Sai lệch thị giác | Scale trung thực/dot plot |
| **Dùng green badge như bằng chứng chắc chắn** | Color lấn át nội dung | Có nhãn CI, hurdle, limitations |
| **Bỏ confidence interval vì executive không thích toán** | Che uncertainty quan trọng | Diễn giải bằng ngôn ngữ và khoảng |
| **Dùng 95% CI như xác suất posterior** | Sai nghĩa thống kê | Coverage vs probability phân biệt |
| **Không nêu comparison group** | Trộn before/after với randomization | Design và counterfactual rõ |
| **Kể association thành causation** | Có thể triển khai sai | Động từ chính xác, design phù hợp |
| **Đổi denominator giữa hai slides** | Kết quả mâu thuẫn | Shared fact table và unit tests |
| **Lấy GMV làm contribution** | Phóng đại kinh tế | Cost/margin đúng đơn vị |
| **Chỉ kể point net +60 triệu** | Che downside | CI-transformed range, limitations |
| **Gọi khoảng net từ effect CI là forecast profit** | Bỏ economics uncertainty | Ghi điều kiện fixed parameters |
| **Bỏ guardrails vì conversion tốt** | Có thể gây hại khách | Noncompensatory safety gates |
| **Chốt rằng support B tăng là causal khi chưa có inference** | Overclaim | Guardrail uncertainty và method |
| **So refund share của confirmed như ITT refund effect** | Post-treatment selection | Đổi mẫu số/estimand phù hợp |
| **Không kiểm tra D7 và D30 maturity** | Thiếu outcome bị xem là zero | Watermark, pending flags |
| **Nói 50.000 rollout sẽ có đúng 1.000 booking mới** | Ngoại suy không chắc | Point projection + transferability |
| **Hứa rollout toàn quốc từ một population thử hẹp** | External validity thấp | Market/device mix review |
| **Không ghi nguồn và as-of** | Không tái tạo được slide | Data cut + model/version |
| **Đưa công thức dài vào slide một trang** | Không còn chỗ cho decision | Appendix có phương pháp |
| **Giấu rủi ro trong chữ nhỏ** | Người duyệt không thấy downside | Caveat làm đổi quyết định phải nổi rõ |
| **Dùng animation thay bằng chứng** | Đánh lạc hướng | Đồ thị có mục đích và nhãn |
| **Đổi số theo persona để “dễ hiểu”** | Mất sự thật thống nhất | Core facts bất biến |
| **Chỉ trả lời câu hỏi mình muốn nghe** | Stakeholder không tin tưởng | Q&A gồm phản biện thực tế |
| **Đề xuất “nghiên cứu thêm” không thời hạn** | Không ai thực thi | Scope, owner, date, success criterion |
| **Không nêu phương án giữ nguyên** | Ép người nghe vào launch | Action set đầy đủ |
| **Không có rollback dù pilot có rủi ro** | Blast radius không kiểm soát | Readiness, monitoring, kill switch |
| **Chỉ đo hiệu quả thuyết trình bằng mức thích thú** | Dễ bị đánh lừa | Kiểm tra comprehension + decision log |
| **Lặp lại số từ test nhưng quên data quality** | Số học đúng, kết luận sai | Source/assignment QA |
| **Không ghi ai chịu trách nhiệm kết luận** | Khó audit và sửa sai | Owner/reviewer và version |

## 51. Checklist nghiệm thu: người nghe, bối cảnh và quyết định

### 51.1. Người nghe và quyền quyết định

- [ ] Biết **người ra quyết định chính** và người có quyền phủ quyết nếu có.
- [ ] Phân biệt owner, approver, implementer, analyst reviewer và affected users.
- [ ] Nắm **mức kiến thức thống kê**, mục tiêu và rủi ro của mỗi nhóm.
- [ ] Có một core evidence không đổi giữa các bản kể.
- [ ] Biết người nghe cần **phê duyệt, thực hiện, phản biện hay chỉ được cập nhật**.
- [ ] Đã xác định thời lượng và kênh phù hợp (brief, meeting, memo, dashboard).

### 51.2. Bối cảnh và chất lượng bằng chứng

- [ ] Business question, metric, grain, numerator, denominator được viết rõ.
- [ ] Có population của thử nghiệm, target population và decision horizon.
- [ ] Outcome maturity, timezone, as-of, source-of-truth được xác định.
- [ ] Thiết kế đối chứng hoặc nguồn tương quan được mô tả trung thực.
- [ ] Measurement/data quality, randomization và exclusions được kiểm tra theo design.
- [ ] Có point estimate, effect direction, pp vs % tương đối và uncertainty.
- [ ] Không diễn giải CI thành posterior probability hoặc chắc chắn rollout.
- [ ] Không bỏ qua external validity, clustering, peeking hoặc multiple comparisons khi liên quan.

### 51.3. Cấu trúc câu chuyện và cách hiển thị

- [ ] Có **one-sentence takeaway** gắn với lựa chọn thật.
- [ ] Phân biệt **fact → finding → implication → recommendation → execution**.
- [ ] Tiêu đề biểu đồ nói rõ thông điệp, trục/đơn vị/mẫu số không gây hiểu nhầm.
- [ ] Đồ thị effect/CI có mốc 0 và hurdle nếu quyết định là economic choice.
- [ ] Caveats có thể đổi quyết định xuất hiện ở **phần tóm tắt**.
- [ ] Có phiên bản executive ngắn và appendix để kiểm toán.
- [ ] Giữ ngôn ngữ dễ hiểu nhưng không sửa hoặc lược bỏ fact then chốt.
- [ ] Mọi màu/symbol có nhãn, biểu đồ dễ đọc và không phụ thuộc chỉ vào màu.

### 51.4. Economics, rủi ro và hành động

- [ ] Contribution margin, cost per treated, N và các giả định dự phóng rõ.
- [ ] So effect với **hurdle có ý nghĩa kinh tế**, không chỉ so 0.
- [ ] Ghi point projection không phải kết quả đã thực hiện.
- [ ] Guardrails/safety gates được nêu, có source và outcome maturity.
- [ ] Có hành động thay thế (giữ, học thêm, pilot, ramp, rollback) khi phù hợp.
- [ ] Điều kiện dừng/roll back rõ, không chỉ “tiếp tục theo dõi”.
- [ ] Có owner, hạn, data as-of và review date.
- [ ] Biết chính xác điều gì sẽ **thay đổi quyết định** trong tương lai.
- [ ] Với safety/compliance khó đảo ngược, không coi pilot nhỏ đương nhiên an toàn.

## 52. Mẫu decision brief một trang cho ví dụ A/B

| Trường | Nội dung phải xuất hiện |
| --- | --- |
| **Decision question** | Giữ A, thử B tiếp, ramp có holdout hay full rollout? |
| **Target audience** | Product owner phê duyệt; Finance, Ops, Data, Engineering, Risk phối hợp |
| **Population/time** | Trial 5.000 assigned users mỗi arm; D7 confirmed, D30 refunds, giả định nguồn COMPLETE |
| **Primary estimand** | User-level ITT \(p_B-p_A\) |
| **Observed rates** | A **20,0%** (1.000/5.000), B **22,0%** (1.100/5.000) |
| **Effect** | **+2,0 pp**, tương đối **+10%** |
| **95% CI** | Wald illustrative **[+0,4038; +3,5962] pp** |
| **Hurdle** | **+0,6667 pp** với CM 90.000 VNĐ và cost 600 VNĐ/exposed user |
| **Potential rollout** | 50.000 eligible users, ngoại suy khi population/margin/cost tương tự |
| **Point economics** | 1.000 incremental confirmed users, gross +90 triệu, cost −30 triệu, net **+60 triệu VNĐ** |
| **Effect CI-transformed net** | **[−11,83; +131,83] triệu VNĐ**, fixed economics only |
| **Operational guardrails** | Support 4,0→4,7%; refund share trong confirmed 5,0→6,0%; chưa xác nhận harm |
| **Evidence credibility** | Randomized user-level trong toy; cần QA/SRM/source integrity trên dữ liệu thật |
| **Known limitations** | External population, fixed costs, refund economics, guardrail precision |
| **Conditional recommendation** | Không tự full rollout; thử/ramp có đối chứng khi readiness và safety qua gate |
| **Owner/action** | Product quyết định; Data xác minh và đo; Ops/Risk theo dõi; Engineering rollback |
| **What changes decision** | Source pass, cost/margin được kiểm chứng, evidence vượt hurdle theo risk policy, guardrails pass |
| **Review timestamp** | Ngày được chốt trước với dataset as-of, không bỏ trống |

Đoạn đọc to trong cuộc họp:

> “Trong thử nghiệm giả định, giao diện B có confirmed conversion **22%** so với **20%** ở A, chênh **+2 điểm phần trăm**. Với phương pháp Wald xấp xỉ trong giả định người dùng độc lập, khoảng effect 95% là **[+0,404; +3,596] pp**. Khi giả định mỗi incremental confirmed user mang 90.000 VNĐ contribution và chi phí xử lý B là 600 VNĐ mỗi người được tiếp xúc, ngưỡng hòa vốn là **+0,667 pp**; điểm net dự phóng cho 50.000 users là **+60 triệu VNĐ**, nhưng khoảng chuyển đổi từ CI còn có phần âm và chưa bao gồm các rủi ro khác. Support và refund cũng cần được đánh giá trước khi mở rộng. **Đề xuất** Product owner chưa tự động triển khai toàn bộ chỉ theo point estimate; nếu source, guardrails, readiness và compliance đạt, xem xét thí điểm có đối chứng và lịch chốt lại theo điều kiện đã phê duyệt.”

**Không coi mẫu này là khuyến nghị triển khai thực tế.** Các số và ngưỡng chỉ để dạy cách điều chỉnh câu chuyện theo người nghe mà vẫn bảo toàn bằng chứng.

## 53. Kết luận: câu chuyện đúng là câu chuyện người nghe có thể hành động và kiểm chứng

Trình tự căn bản:

\[
\boxed{
\text{Người nghe và quyền quyết định}
\rightarrow\text{Bối cảnh và câu hỏi}
\rightarrow\text{Bằng chứng có giới hạn}
\rightarrow\text{Lựa chọn}
\rightarrow\text{Hành động và review}.
}
\]

Trong bộ dữ liệu A/B giả định, cùng một hiệu ứng **+2,0 pp** có thể được kể với:

- Product: **lựa chọn giữ A, thử thêm hay ramp B**.
- Finance: **hurdle +0,667 pp, point net +60 triệu và downside**.
- Operations: **support/refund signals, capacity và incident response**.
- Data/Engineering/Risk: **measurement validity, inference, source, rollback và safety gates**.

Không câu chuyện nào được phép bỏ **mẫu số, population, khoảng bất định hoặc limitations làm thay đổi kết luận** chỉ để thuyết phục nhanh. Bài tập độc lập C/D cho thấy thêm một trường hợp mà point effect dương nhưng CI còn cắt qua 0 và hurdle — vẫn có thể kể một câu chuyện hữu ích về **quyết định cần học thêm và cách quản trị rủi ro**.

**Ghi nhớ:** **Bắt đầu bằng người nghe, tình huống và quyết định cần thúc đẩy. Giữ một sự thật dữ liệu cho mọi vai trò, chọn cách giải thích theo câu hỏi của họ, nói đúng mức chắc chắn và kết thúc bằng hành động có owner, thời hạn, điều kiện dừng và khả năng kiểm toán.** Mục tiêu của data storytelling không phải khiến mọi người đồng ý với analyst, mà là giúp họ **hiểu đúng bằng chứng và ra quyết định tốt hơn**.
