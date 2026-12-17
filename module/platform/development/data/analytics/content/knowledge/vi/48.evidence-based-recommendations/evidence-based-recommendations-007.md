# Đề xuất chủ sở hữu, thời gian và chỉ số theo dõi kết quả

## Mục tiêu học tập

Một báo cáo có thể xác định chính xác rằng **tỷ lệ phản hồi hỗ trợ đúng hạn đang giảm**, nhưng điều đó chưa đủ để cải thiện dịch vụ. Nếu báo cáo chỉ kết thúc bằng câu “cần tối ưu vận hành”, sẽ không ai biết ai phải bắt đầu, bắt đầu lúc nào, nguồn lực lấy từ đâu, đo kết quả bằng chỉ số nào và khi nào quyết định tiếp tục hay dừng.

Trong chương **Khuyến nghị có căn cứ**, bài học này hướng dẫn chuyển kết quả phân tích thành **một đề xuất có người chịu trách nhiệm, mốc thời gian, chỉ số đo lường, điều kiện thành công và kế hoạch kiểm chứng**. Đây là phần nối giữa phân tích dữ liệu và thực thi trong **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ.

Sau bài này, người học có thể:

1. Phân biệt **phát hiện, giả thuyết, khuyến nghị, quyết định và hành động**.
2. Viết đề xuất theo cấu trúc **bằng chứng → nguyên nhân có thể → lựa chọn → hành động → chủ sở hữu → thời hạn → chỉ số → điều kiện quyết định**.
3. Chỉ định **accountable owner** và người thực hiện; không nhầm người nhận báo cáo với người có quyền quyết.
4. Chuyển mục tiêu mơ hồ thành chỉ số có **định nghĩa, tử số, mẫu số, grain, nguồn, baseline, target, guardrail và kỳ đo**.
5. Lập timeline với mốc kiểm tra, phụ thuộc, nguồn lực, tiêu chí nghiệm thu và người phê duyệt.
6. Phân biệt **leading indicator**, **outcome metric** và **guardrail** để tránh tuyên bố thành công quá sớm.
7. Chọn giữa triển khai ngay, pilot, thử nghiệm có đối chứng, thu thêm dữ liệu hoặc chưa hành động.
8. Thiết kế decision gate và rollback/stop condition dựa trên bằng chứng, rủi ro và chi phí.
9. Ước lượng hiệu quả kinh tế bằng giả định minh bạch, không biến scenario thành ROI đã xác nhận.
10. Dùng SQL, Python/pandas và R để tái tạo baseline, theo dõi tiến độ và đánh giá kết quả.
11. Viết recommendation register, action brief và executive memo có thể bàn giao cho người thực thi.
12. Đánh giá sau triển khai xem hành động có thực sự tạo kết quả, có tác dụng phụ và có cần điều chỉnh hay không.

**Toàn bộ số liệu, mốc thời gian, mục tiêu và ngưỡng trong bài là dữ liệu học tập giả định.** Chúng không mô tả một công ty, khách hàng hoặc hệ thống thực. Những target/guardrail minh họa phải được business owner phê duyệt và điều chỉnh theo dữ liệu thật trước khi áp dụng.

## 1. Từ phát hiện phân tích tới khuyến nghị có thể thực hiện

### 1.1. Sáu lớp cần tách rõ

| Lớp | Câu hỏi | Ví dụ trong bài |
|---|---|---|
| **Observation** | Dữ liệu ghi nhận điều gì? | 760/1.000 ticket được phản hồi đầu tiên trong 24 giờ |
| **Interpretation** | Điều đó gợi ý điều gì? | Tỷ lệ đúng hạn 76%, giảm từ 80% xuống 72% qua bốn tuần |
| **Hypothesis** | Nguyên nhân nào cần kiểm tra? | Ticket thanh toán có thể cần triage hoặc chuyên môn khác |
| **Recommendation** | Nên làm gì dựa trên bằng chứng hiện có? | Thử một quy trình triage và bàn giao ca có kiểm soát |
| **Decision** | Ai có quyền chấp thuận lựa chọn? | Operations Lead phê duyệt phạm vi pilot và nguồn lực |
| **Action** | Ai thực hiện, khi nào, đo ra sao? | Support supervisor triển khai theo lịch; analyst theo dõi SLA và guardrails |

**Không được bỏ qua các lớp trung gian.** Từ việc tỷ lệ giảm không thể tự động kết luận nguyên nhân là thiếu nhân sự; từ giả thuyết cũng không thể tự động biến thành một thay đổi chính sách.

### 1.2. Khuyến nghị tốt phải trả lời bảy câu hỏi

1. **Tại sao cần hành động?** Bằng chứng và mức độ tin cậy nào đang hỗ trợ đề xuất?
2. **Làm gì cụ thể?** Thay đổi quy trình, sản phẩm, phân bổ nguồn lực hay thu thêm dữ liệu?
3. **Ai chịu trách nhiệm?** Một accountable owner duy nhất có quyền điều phối và xác nhận kết quả?
4. **Khi nào?** Ngày bắt đầu, mốc hoàn tất, thời hạn và thời điểm review?
5. **Đo bằng gì?** Baseline, target, denominator, nguồn và kỳ đo?
6. **Điều gì không được xấu đi?** Guardrails, rủi ro và điều kiện dừng?
7. **Quyết định tiếp theo là gì?** Rollout, sửa, tiếp tục pilot, dừng hay thu thêm dữ liệu?

Nếu đề xuất không trả lời được **ai làm và khi nào**, nó mới là ý tưởng. Nếu có người làm nhưng không có metric và decision gate, nó mới là một hoạt động, chưa phải một kế hoạch có thể đánh giá.

### 1.3. Công thức của một recommendation statement

Một cấu trúc ngắn:

> **Đề xuất [hành động cụ thể]** cho [phạm vi] do [bằng chứng và lý do]. **[Owner]** chịu trách nhiệm hoàn thành [deliverable] trước [mốc thời gian]. Thành công được đánh giá bằng [primary KPI] từ baseline [giá trị] tới target [giá trị/điều kiện], đồng thời giữ [guardrails]. Tại [review date], [decision owner] quyết định [rollout/điều chỉnh/dừng] dựa trên [evidence gate].

Ví dụ minh họa:

> Đề xuất thử quy trình phân loại ưu tiên và bàn giao ca cho nhóm ticket thanh toán trong một pilot có nhóm so sánh. Operations Lead chịu trách nhiệm phê duyệt phạm vi trước cuối tuần chuẩn bị; Support Supervisor vận hành; Data Analyst khóa metric contract và báo cáo hàng tuần. KPI chính là tỷ lệ có phản hồi đầu tiên từ nhân viên trong 24 giờ, với baseline toàn bộ ticket giả định 76%; mục tiêu thực tiễn minh họa là cải thiện ít nhất 5 điểm phần trăm so với nhóm đối chứng. Tỷ lệ mở lại ticket, chất lượng xử lý và backlog hiện tại là guardrails. Sau khi đủ cỡ mẫu đã tính trước và dữ liệu qua quality gate, Operations Lead quyết định mở rộng, điều chỉnh hay dừng.

**Target +5 pp là mục tiêu minh họa**, không phải bằng chứng rằng quy trình chắc chắn đạt được. Nó cũng không phải cam kết cho tới khi owner chấp thuận và phân tích cỡ mẫu/khả năng thực thi.

### 1.4. Từ ngữ phải phản ánh độ mạnh bằng chứng

| Bằng chứng | Cách viết phù hợp |
|---|---|
| Quan sát mô tả | “Dữ liệu bốn tuần ghi nhận…” |
| Mẫu hình chưa rõ nguyên nhân | “Điều này gợi ý cần kiểm tra…” |
| Phân tích quan sát có giới hạn | “Có liên hệ trong mẫu; chưa chứng minh nguyên nhân…” |
| Pilot chưa có đối chứng | “Sau khi thử quy trình, chỉ số thay đổi; chưa thể tách tác động khỏi các yếu tố cùng thời điểm…” |
| Thử nghiệm hợp lệ có uncertainty | “Ước lượng tác động là… với khoảng… dưới các giả định…” |
| Đề xuất dựa trên bằng chứng | “Đề xuất thử có giới hạn, với điều kiện… và review…” |

Tránh những từ như **“chắc chắn”, “đảm bảo”, “sẽ tăng”** khi kết quả còn phụ thuộc nhiều giả định. Khuyến nghị mạnh không cần câu chữ chắc nịch; nó cần nêu đúng căn cứ và điều kiện.

## 2. Ca dữ liệu giả định: chất lượng phản hồi ticket hỗ trợ

### 2.1. Câu hỏi kinh doanh

Một nhóm vận hành giả định muốn biết:

> “Có nên thay đổi cách phân loại ticket và bàn giao ca để tăng tỷ lệ phản hồi đầu tiên đúng hạn mà không làm chất lượng hỗ trợ xấu đi?”

Baseline gồm **bốn tuần đầy đủ**, từ **02/11/2026 00:00+07 đến 30/11/2026 00:00+07**. Mỗi tuần là thứ Hai 00:00 tới thứ Hai kế tiếp. Snapshot dữ liệu được giả định chốt **01/12/2026 00:00+07**, đủ 24 giờ quan sát cho các ticket cuối kỳ và đã qua kiểm tra ingestion trong bài tập.

Đơn vị quan sát là **ticket mới đủ điều kiện**, mỗi ticket chỉ được tính một lần. Chỉ tính **phản hồi đầu tiên hợp lệ từ nhân viên hỗ trợ**, không tính tin nhắn tự động, bot acknowledgement hoặc email xác nhận nhận yêu cầu. Một ticket chỉ được tính đúng hạn nếu phản hồi đầu tiên xảy ra trong vòng **24 giờ kể từ thời điểm tạo ticket**.

### 2.2. Bảng baseline theo tuần

| Tuần | Khoảng bắt đầu | Eligible tickets | First response ≤24h | Overdue >24h |
|---|---|---:|---:|---:|
| **W1** | 02/11/2026 | **250** | **200** | **50** |
| **W2** | 09/11/2026 | **250** | **195** | **55** |
| **W3** | 16/11/2026 | **250** | **185** | **65** |
| **W4** | 23/11/2026 | **250** | **180** | **70** |
| **Tổng** | 4 tuần | **1.000** | **760** | **240** |

Kiểm tra:

\[
200+195+185+180=\boxed{760},
\]

\[
50+55+65+70=\boxed{240},
\qquad760+240=\boxed{1.000}.
\]

Tỷ lệ phản hồi đúng hạn toàn kỳ:

\[
\frac{760}{1.000}=\boxed{76\%}.
\]

Theo tuần:

\[
W1=200/250=\boxed{80\%},
\quad W2=195/250=\boxed{78\%},
\]

\[
W3=185/250=\boxed{74\%},
\quad W4=180/250=\boxed{72\%}.
\]

Chênh W4 so W1 là **−8 điểm phần trăm**. Đây là xu hướng mô tả của bốn tuần; không đủ để kết luận nguyên nhân là lịch ca, số nhân sự hay thay đổi sản phẩm.

### 2.3. Phân rã theo loại vấn đề

| Issue type | Eligible tickets | First response ≤24h | Overdue >24h | Tỷ lệ đúng hạn |
|---|---:|---:|---:|---:|
| **Payment** | **300** | **195** | **105** | **65%** |
| **Booking change** | **400** | **320** | **80** | **80%** |
| **General inquiry** | **300** | **245** | **55** | **81,67%** |
| **Tổng** | **1.000** | **760** | **240** | **76%** |

Kiểm tổng:

\[
300+400+300=1.000,\quad
195+320+245=760.
\]

Nhóm payment có **tỷ lệ đúng hạn thấp nhất (65%)** trong bảng. Đây là căn cứ để ưu tiên **điều tra quy trình payment ticket**, nhưng chưa chứng minh ticket payment khó hơn hay nguyên nhân đến từ thiếu chuyên môn. Có thể còn khác biệt về độ phức tạp, thời điểm tạo, mức ưu tiên, nguồn phát sinh hoặc phân công.

### 2.4. Phân rã theo kênh (một chiều riêng)

| Channel | Eligible tickets | First response ≤24h | Overdue >24h | Tỷ lệ đúng hạn |
|---|---:|---:|---:|---:|
| **App** | **600** | **438** | **162** | **73%** |
| **Web** | **400** | **322** | **78** | **80,5%** |
| **Tổng** | **1.000** | **760** | **240** | **76%** |

Kiểm tổng:

\[
600+400=1.000,\quad438+322=760.
\]

App có tỷ lệ thấp hơn web **7,5 pp**. Bảng theo loại vấn đề và bảng theo channel là **hai marginal breakdown riêng**; bài không cung cấp cross-tab channel × issue type. **Không được suy** rằng 105 overdue payment đều ở app hoặc kết hợp hai bảng để tạo một nhóm chưa có dữ liệu.

### 2.5. Những điều dữ liệu chưa trả lời

Baseline không có:

- Staffing hours, số agent theo ca, số giờ làm thêm.
- Ticket complexity/severity, thời gian xử lý, số lần chuyển tuyến.
- First-contact resolution, reopen rate hoặc chất lượng trả lời.
- CSAT/NPS và tỷ lệ khách không phản hồi.
- Open overdue backlog **tại thời điểm hiện tại**; 240 là số ticket cohort đã quá hạn, có thể đã được trả lời sau đó.
- Chi phí hỗ trợ, chi phí đào tạo, giá trị khách hàng hay margin.
- Assignment ngẫu nhiên hoặc nhóm so sánh cho một intervention.

Vì vậy, câu chuyện đúng là **“có vấn đề cần điều tra và một nhóm ứng viên để pilot”**, không phải “chúng ta biết chắc nguyên nhân và phải tăng nhân sự”.

## 3. Chọn hành động theo mức độ bằng chứng và khả năng đảo ngược

### 3.1. Ma trận các lựa chọn

| Lựa chọn | Khi phù hợp | Bằng chứng cần | Rủi ro |
|---|---|---|---|
| **Không hành động, tiếp tục theo dõi** | Chênh lệch nhỏ, không ảnh hưởng quyết định, dữ liệu chưa đủ | Baseline đáng tin, lý do không đổi | Bỏ lỡ vấn đề kéo dài |
| **Kiểm tra dữ liệu/định nghĩa** | Có dấu hiệu missing, duplicate, đổi SLA hoặc source | Data lineage, audit log | Tốn thời gian nhưng tránh quyết định sai |
| **Phân tích sâu/định tính** | Chưa hiểu nguyên nhân, nhóm khác nhau | Segments, sample case, agent feedback | Thiên lệch lựa chọn mẫu |
| **Pilot có giới hạn** | Có hành động khả thi, rủi ro kiểm soát được | Baseline, owner, guardrails, control plan | Pilot không đủ mẫu hoặc spillover |
| **Thử nghiệm ngẫu nhiên** | Có thể randomize mà không vi phạm chính sách/dịch vụ | Eligibility, assignment, sample-size plan | Contamination và triển khai phức tạp |
| **Rollout toàn bộ** | Lợi ích và guardrails đủ bằng chứng, economics hợp lý | Replication, outcome, cost, approval | Chi phí và tác động khó đảo ngược |
| **Dừng/rollback** | Critical harm, data integrity fail hoặc điều kiện dừng đạt | Incident evidence và quyền dừng | Có thể bỏ mất cơ hội nếu tín hiệu giả |

**Độ lớn của hành động phải tương xứng với độ mạnh của bằng chứng và mức độ đảo ngược.** Khi chưa biết nguyên nhân, một pilot nhỏ có đo lường có thể hợp lý hơn một thay đổi toàn hệ thống.

### 3.2. Ưu tiên một giả thuyết thay vì triển khai nhiều thay đổi cùng lúc

Từ ca toy, có ít nhất ba giả thuyết:

1. **H1 — triage:** payment ticket chưa được phân loại/chuyển tới đúng nhóm đủ sớm.
2. **H2 — handoff:** các ticket tồn đọng qua thời điểm giao ca không có người nhận trách nhiệm rõ.
3. **H3 — capacity/complexity:** lượng ticket hoặc độ phức tạp vượt năng lực theo một số khung giờ.

Không thể khẳng định H1/H2/H3 chỉ từ tỷ lệ 65% của payment. Cần kiểm thêm timestamps, routing events, queue age, assignment và staffing. Nếu thay cả triage, staffing và công cụ cùng lúc, không biết thay đổi nào tạo ra kết quả.

### 3.3. Khuyến nghị chính cho ca học tập

**Đề xuất thử nghiệm quy trình triage và bàn giao ca cho payment tickets**, theo một pilot có nhóm so sánh hoặc thiết kế phân bổ phù hợp với cách vận hành. Mục tiêu là kiểm xem một quy trình có thể cải thiện tỷ lệ phản hồi đầu tiên đúng hạn mà không làm tăng ticket reopen, backlog, chất lượng xử lý hoặc chi phí vượt ngưỡng.

Phạm vi khởi đầu:

- Payment tickets đủ điều kiện theo metric contract.
- Có nhãn issue type, priority, created time và first human response event.
- Có người phụ trách triage và owner nhận ticket khi giao ca.
- Không đổi cùng lúc giao diện thanh toán, chính sách hủy hoặc SLA khách hàng.
- Duy trì quy trình hiện tại ở nhóm so sánh khi có thể phân bổ hợp lệ.

**Chưa đề xuất tuyển thêm nhân sự hoặc rollout toàn bộ** vì chưa có workload theo ca, cost, staffing baseline và bằng chứng intervention effect. Nếu audit phát hiện vấn đề data contract, sửa đo lường trước khi bắt đầu pilot.

## 4. Xác định chủ sở hữu, người thực hiện và quyền quyết định

### 4.1. Một đầu mối chịu trách nhiệm cuối

Một đề xuất thường có nhiều người tham gia, nhưng mỗi deliverable phải có **một accountable owner**. Người đó chịu trách nhiệm bảo đảm công việc hoàn tất, điều phối phụ thuộc và đưa ra quyết định trong phạm vi quyền hạn.

| Vai trò | Trách nhiệm trong pilot giả định |
|---|---|
| **Accountable / decision owner** | Operations Lead: phê duyệt charter, phạm vi, nguồn lực, điều kiện mở rộng/dừng |
| **Responsible / action owner** | Support Supervisor: vận hành triage, bàn giao ca, đào tạo và xử lý ngoại lệ |
| **Analytics owner** | Data Analyst: metric contract, thiết kế đo, baseline, dashboard, phân tích và báo cáo |
| **Data steward / engineering** | Kiểm nguồn event, ID, timestamp, freshness, quyền truy cập và pipeline |
| **Quality / customer experience** | Xác định chất lượng trả lời, reopen, khiếu nại và guardrails |
| **Finance / workforce planning** | Đối soát chi phí giờ công và năng lực nếu quyết định cần economics |
| **Agent / shift lead** | Thực hiện quy trình tại ca, ghi nhận blocker và phản hồi về tính khả thi |

**Accountable không đồng nghĩa phải tự làm tất cả.** Support Supervisor chịu trách nhiệm thực hiện công việc hằng ngày; Operations Lead chịu trách nhiệm cuối về việc pilot có được phê duyệt, tiếp tục hay mở rộng.

### 4.2. RACI minh họa

R = Responsible (thực hiện); A = Accountable (chịu trách nhiệm cuối); C = Consulted (tham vấn); I = Informed (được thông báo).

| Deliverable | Ops Lead | Support Supervisor | Analyst | Data Steward | CX/QA | Finance |
|---|---|---|---|---|---|---|
| Phê duyệt mục tiêu và phạm vi | **A** | C | C | I | C | C |
| Metric contract và baseline | I | C | **A/R** | R | C | I |
| Kiểm nguồn dữ liệu | I | C | R | **A/R** | C | I |
| Quy trình triage/handoff | **A** | **R** | C | I | C | I |
| Đào tạo và vận hành pilot | A | **R** | I | I | C | I |
| Theo dõi KPI/guardrails | I | R | **A/R** | R | C | I |
| Đánh giá chi phí | A | C | C | I | I | **R** |
| Quyết định rollout/stop | **A** | C | C | C | C | C |

Một số deliverables có thể cần thêm owner chuyên môn; bảng chỉ là mẫu. Tránh gán **hai A cho cùng một quyết định**. Nếu quyền phê duyệt thay đổi chính sách SLA thuộc một vai trò khác, phải ghi rõ người đó trước khi bắt đầu.

### 4.3. Viết tên owner theo vai trò có thể hành động

Không nên ghi:

- “Team Analytics” — không xác định ai theo dõi và ký kết quả.
- “Ops” — quá rộng, không biết ai phân ca hoặc phê duyệt.
- “Mọi người” — không ai chịu trách nhiệm cuối.
- “AI/automation” — công cụ không thay thế người có quyền quyết.

Nên ghi **vai trò cụ thể và tên người trong hệ thống quản trị công việc khi giao thực tế**, ví dụ “Support Supervisor — owner vận hành pilot”. Bài học không tự đặt tên nhân sự thật.

### 4.4. Owner cần quyền và năng lực tương xứng

Trước khi gán trách nhiệm, kiểm tra:

- Người đó có quyền phân công ca/queue trong phạm vi đề xuất không?
- Có quyền tiếp cận dữ liệu cần thiết và được đào tạo về privacy không?
- Có thời gian và năng lực xử lý công việc phát sinh không?
- Có quyền escalte khi thiếu nhân sự hoặc source lỗi không?
- Ai thay thế khi người phụ trách nghỉ hoặc đổi vai trò?

**Giao KPI mà không giao quyền và nguồn lực là thiết kế trách nhiệm không khả thi.**

## 5. Chuyển mục tiêu thành KPI, baseline, target và guardrails

### 5.1. Primary KPI phải có metric contract

Với ca học tập:

\[
\boxed{
\text{First-response SLA rate}
=\frac{\text{Eligible tickets có first human response }\le24h}
{\text{Tất cả eligible tickets có đủ 24h quan sát}}
}
\]

**Grain:** một ticket duy nhất. **Numerator:** ticket có phản hồi đầu tiên hợp lệ của nhân viên trong vòng 24 giờ từ lúc tạo. **Denominator:** mọi ticket đủ điều kiện trong cohort và đã có trọn 24 giờ quan sát. Ticket chưa được trả lời sau 24 giờ được tính vào overdue; ticket chưa đủ 24 giờ chưa được coi là thất bại hay thành công.

**Không tính:** auto-reply, bot acknowledgement, email xác nhận tiếp nhận, ticket test/spam, duplicate theo quy tắc đã khóa. Không loại ticket vì kết quả xấu hoặc vì đã chuyển queue sau khi được phân vào pilot.

### 5.2. Baseline phải đi cùng phạm vi và thời gian

Baseline toàn bộ bốn tuần:

\[
p_0=\frac{760}{1.000}=\boxed{76\%}.
\]

Baseline payment:

\[
p_{\text{payment},0}
=\frac{195}{300}=\boxed{65\%}.
\]

Baseline theo tuần là **80%, 78%, 74%, 72%**. Chỉ số này cho thấy mức tổng thể và xu hướng; nhưng baseline lịch sử không tự làm nhóm đối chứng cho pilot tương lai. Mùa vụ, volume, issue mix và staffing có thể đổi.

### 5.3. Tách ba lớp chỉ số

| Loại | Metric ví dụ | Vai trò |
|---|---|---|
| **Leading indicator** | % ticket được gắn issue type trong 5 phút; % ca hoàn tất handoff checklist | Cho biết quy trình mới có được triển khai đúng không |
| **Primary outcome** | First human response ≤24h / eligible tickets mature | Đo mục tiêu dịch vụ chính |
| **Secondary outcomes** | Median/P90 first response time; thời gian tới resolution | Hiểu tốc độ và kết quả sâu hơn |
| **Guardrails** | Reopen rate, complaint rate, CSAT, transfer rate, backlog age, agent overtime | Bảo đảm cải thiện tốc độ không làm hại chất lượng/công suất |
| **Implementation measures** | Training completion, triage coverage, handoff completion | Kiểm mức độ tuân thủ quy trình |
| **Cost measures** | Giờ công bổ sung, chi phí công cụ, cost per additional on-time ticket | Đánh giá tính bền vững |

**Leading indicator không thay outcome metric.** 100% ticket được gắn nhãn đúng không chứng minh SLA cải thiện; SLA tốt hơn nhưng reopen tăng mạnh cũng chưa chắc là cải thiện chất lượng tổng thể.

### 5.4. Target thực tiễn và target thống kê là hai khái niệm khác nhau

Đặt một **mục tiêu thực tiễn minh họa**:

- Baseline payment đúng hạn: **65%**.
- Mục tiêu cải thiện: **ít nhất +5 pp** so với nhóm so sánh đồng thời.
- Tỷ lệ tương ứng ở mức target tham chiếu: **70%**.

Mục tiêu +5 pp có nghĩa **70%**, không phải tăng tương đối 5% thành 68,25%. Tuy nhiên:

- +5 pp là **minimum practically relevant effect** được đề xuất để thảo luận.
- Cỡ mẫu và thời gian pilot phải được tính từ baseline, mức effect muốn phát hiện, alpha, power, cluster design và volume.
- Nếu sample không đủ, kết quả là **inconclusive**, không tự hạ target hoặc thay metric sau khi xem.

### 5.5. Guardrails cần định nghĩa trước

Ví dụ danh sách cần owner phê duyệt:

| Guardrail | Metric contract cần | Ngưỡng minh họa để thảo luận |
|---|---|---|
| Chất lượng xử lý | Reopen trong 7 ngày / ticket đã có phản hồi | Không tăng quá **+2 pp** so nhóm so sánh |
| Trải nghiệm khách hàng | CSAT theo thang đã khóa và survey response coverage | Không giảm quá **3 điểm** trên thang 100 |
| Backlog hiện tại | Số open overdue và tuổi queue tại snapshot | Không tăng quá ngưỡng capacity được Ops duyệt |
| Chuyển tuyến | Số ticket chuyển đội / eligible tickets | Không tăng vượt biên do owner duyệt |
| Năng lực nhân viên | Overtime hours / scheduled hours | Không vượt giới hạn workforce policy |
| An toàn/chính sách | Sự cố nghiêm trọng và vi phạm policy | **Zero critical incident** do quy trình pilot gây ra; điều tra mọi trường hợp |

Các con số **+2 pp, 3 điểm và zero critical incident** là ví dụ chính sách cho bài tập, không phải chuẩn ngành. Reopen, CSAT và backlog chưa có baseline trong bảng toy; phải bổ sung phép đo và được owner phê duyệt trước khi dùng làm decision gate.

### 5.6. Một chỉ số cần có đầy đủ thuộc tính

| Thuộc tính | Ví dụ |
|---|---|
| Metric ID | `first_human_response_sla_24h_v1` |
| Business definition | Ticket có phản hồi đầu tiên hợp lệ trong ≤24 giờ |
| Numerator | Eligible ticket có first human response trong 24h |
| Denominator | Eligible ticket có đủ 24h observation |
| Grain | `ticket_id` duy nhất |
| Time basis | `created_at` và `first_human_response_at`, cùng timezone |
| Exclusions | Spam/test/duplicate theo rule đã khóa trước |
| Source | Canonical support ticket event stream |
| Baseline | 760/1.000 = 76% tổng; payment 195/300 = 65% |
| Target | Pilot treatment − concurrent control ≥ +5 pp (min practical target, minh họa) |
| Guardrails | Reopen, CSAT, backlog age, transfer, overtime, critical incidents |
| Freshness/maturity | Đủ 24h quan sát và ingestion watermark PASS |
| Owner/version | Analyst metric owner, business owner phê duyệt, version v1 |

Không dùng một nhãn ngắn như “SLA %” mà thiếu định nghĩa. Nếu thay từ phản hồi đầu tiên sang giải quyết hoàn tất, đó là **metric khác**.

### 5.7. KPI không phải target cá nhân để thưởng/phạt máy móc

Một tỷ lệ theo queue có thể chịu ảnh hưởng từ:

- Độ phức tạp và severity của ticket.
- Ca đêm/cuối tuần và giờ hoạt động.
- Kênh tiếp nhận, sự cố hệ thống hoặc đối tác.
- Khả năng chuyển chuyên môn và thời gian chờ khách phản hồi.
- Cách ticket được tạo, merge hoặc phân loại.

Không nên dùng **một tỷ lệ SLA tổng** để xếp hạng agent hoặc phạt cá nhân nếu chưa kiểm các yếu tố kiểm soát được và fairness. Bài học đề xuất cải thiện **quy trình và hệ thống**, không tạo cơ chế khuyến khích phản hồi nhanh nhưng chất lượng thấp.

## 6. Thiết kế pilot để kiểm chứng khuyến nghị

### 6.1. Vì sao baseline trước–sau chưa đủ?

Nếu sau pilot SLA tăng từ 65% lên 72% trong payment queue, không thể tự động nói quy trình mới tạo ra +7 pp. Cùng thời gian có thể:

- Volume giảm hoặc issue mix nhẹ hơn.
- Có thêm nhân sự hoặc thay đổi lịch ca.
- Sự cố thanh toán đã tự kết thúc.
- Chính sách SLA, nguồn event hoặc cách phân loại thay đổi.
- Có campaign/seasonality làm thay đổi thời điểm tạo ticket.

**Baseline lịch sử là điểm tham chiếu**, còn nhóm so sánh đồng thời giúp kiểm các thay đổi xảy ra cùng thời điểm. Nếu không thể randomize, cần nói rõ đây là đánh giá quan sát và các confounders còn lại.

### 6.2. Chọn đơn vị phân bổ phù hợp với vận hành

Có hai hướng minh họa:

1. **Randomize ở cấp ticket** nếu ticket được định tuyến độc lập, agent có thể tuân theo hai quy trình mà không lẫn, và không có spillover đáng kể.
2. **Randomize theo team-shift/ca** nếu các agent trong cùng ca dễ dùng lẫn quy trình hoặc chia sẻ queue; khi đó phải có đủ số cụm độc lập và phân tích theo cluster.

Không được randomize ở cấp ticket rồi giả định tất cả tickets độc lập nếu cùng agent xử lý nhiều ticket trong một ca và can thiệp ảnh hưởng cả ca. Nếu cluster count quá ít, thiết kế có thể không đủ power; cần tính trước hoặc chọn phương pháp rollout có kiểm soát khác.

### 6.3. Nhánh can thiệp và nhóm so sánh

**Treatment workflow (minh họa):**

- Ticket payment được gắn priority/issue type theo rule đã định nghĩa.
- Có người triage nhận ticket trong khung thời gian đã thống nhất.
- Ticket chưa xử lý trước giao ca có owner nhận tiếp và handoff note.
- Có checklist escalation khi thiếu dữ liệu hoặc cần nhóm chuyên môn.

**Control workflow:** quy trình hiện hành được mô tả và khóa trong thời gian đánh giá, vẫn tuân thủ SLA và policy bảo vệ khách hàng.

**Không được cố tình làm chậm control** hoặc giữ lại hỗ trợ khẩn cấp để tạo chênh lệch. Nếu có critical incident, xử lý theo chính sách dịch vụ bất kể nhánh; ghi deviation và đánh giá tác động.

### 6.4. Analysis plan cần chốt trước khi bắt đầu

- Population: payment tickets đủ điều kiện trong kỳ pilot.
- Assignment unit: ticket hoặc team-shift, tùy design được phê duyệt.
- Primary KPI: first human response ≤24h / eligible mature tickets.
- Estimand: effect của **được phân vào quy trình mới** theo intention-to-treat nếu randomize.
- Window: ticket có trọn 24h quan sát; maturity và snapshot giống nhau ở hai nhánh.
- Stratification: ưu tiên theo channel, severity/priority và khung giờ nếu được xác định trước.
- Sample size: tính từ baseline, target +5 pp, alpha/power, cluster design/ICC và expected volume.
- Guardrails: reopen, CSAT, backlog, transfer, overtime, critical incidents.
- Missing data: rule cho timestamp thiếu, duplicate, unassigned và late-arriving events.
- Stopping: fixed horizon hoặc sequential design được phê duyệt; không dừng tùy tiện vì tỷ lệ vừa tăng.

### 6.5. Không bịa cỡ mẫu và thời gian khi chưa có volume phù hợp

Baseline payment có **300 tickets trong bốn tuần**, trung bình **75 ticket/tuần**. Nếu chia thành hai nhánh, lượng quan sát mỗi nhánh sẽ ít hơn nhiều so với tổng. **Không thể mặc định một pilot hai tuần đủ để phát hiện +5 pp**. Analyst cần:

1. Tính cỡ mẫu ở mức baseline **65%**, MDE **5 pp**, alpha/power đã được phê duyệt.
2. Nếu phân cụm theo ca, tính thêm số cluster, ICC và cluster size.
3. Ước lượng số ticket eligible thực tế theo tuần và độ trễ nhãn.
4. Tính thêm thời gian chuẩn bị, training và maturity sau ticket cuối.
5. Nếu timeline kinh doanh ngắn hơn thời gian đủ mẫu, trình bày **đánh đổi precision** để owner quyết, không hạ chuẩn sau khi thấy kết quả.

### 6.6. Một decision gate minh họa

**Chỉ cân nhắc mở rộng** khi tất cả điều kiện được phê duyệt trước:

1. Primary effect treatment−control có point estimate **ít nhất +5 pp**.
2. Khoảng tin cậy phù hợp thiết kế có lower bound **trên 0** (nếu đây là tiêu chí inference đã thống nhất).
3. Guardrails không vượt biên đã duyệt và không có critical incident.
4. Metric/source quality PASS; sample và maturity đủ theo plan.
5. Chi phí triển khai và chi phí vận hành nằm trong giới hạn được owner/Finance phê duyệt.
6. Support Supervisor xác nhận quy trình vận hành được và không làm tăng rủi ro workload không bền vững.

Đây là **gate minh họa**, không phải policy thực tế. Nếu point estimate đạt +5 pp nhưng CI vẫn cắt 0, kết quả chưa đủ để gọi là thành công có xác nhận; có thể tiếp tục thu dữ liệu nếu design cho phép hoặc giữ nguyên quy trình. Nếu primary tốt nhưng guardrail vượt biên, không rollout cho đến khi điều tra và giải quyết.

## 7. Lập timeline, mốc bàn giao và phụ thuộc

### 7.1. Timeline phải bắt đầu từ điều kiện sẵn sàng

Không nên ghi “triển khai trong hai tuần” khi chưa biết:

- Data source có timestamp và ID đáng tin không?
- Nhãn 24h đã đủ maturity chưa?
- Cỡ mẫu cần bao nhiêu tuần?
- Ca nào có thể chạy quy trình mới?
- Ai đào tạo và ai thay thế người vắng mặt?
- Quyền truy cập và dashboard đã được kiểm chưa?

Timeline dưới đây là **khung tương đối sau ngày được phê duyệt (D0)**. Thời gian pilot chính thức phụ thuộc sample-size plan; “4 tuần” chỉ là cửa sổ lập kế hoạch ban đầu, không phải cam kết đủ mẫu.

### 7.2. Kế hoạch theo giai đoạn

| Giai đoạn | Thời gian dự kiến | Deliverable | Owner | Điều kiện hoàn tất |
|---|---|---|---|---|
| **G0 — Phê duyệt** | D0 | Recommendation charter, phạm vi, decision rights | Operations Lead | Có người chịu trách nhiệm, nguồn lực và guardrails được duyệt |
| **G1 — Data readiness** | D1–D3 | Metric dictionary, baseline query, QA report | Data Analyst + Data Steward | Unique ticket grain, timestamps, maturity và reconciliation PASS |
| **G2 — Design & capacity** | D4–D5 | Pilot protocol, sample-size calculation, roster/shift plan | Analyst + Support Supervisor | Phân bổ, sample, guardrails, stop rules và training được duyệt |
| **G3 — Training & dry run** | D6–D7 | Handoff checklist, triage rules, test tickets | Support Supervisor | Agent hiểu quy trình; không có critical workflow defect |
| **G4 — Pilot** | Kế hoạch ban đầu 4 tuần hoặc đến khi đủ mẫu | Daily ops monitoring, weekly evidence snapshots | Support Supervisor | Mỗi ticket có assignment và log; control không bị bỏ SLA |
| **G5 — Maturity & analysis** | Sau ticket cuối ít nhất 24h + ingestion buffer | Final dataset, ITT/cluster analysis, guardrail report | Data Analyst + Data Steward | Cỡ mẫu, maturity và quality gate PASS |
| **G6 — Review decision** | Trong 3 ngày làm việc sau báo cáo final | Go/adjust/extend/stop decision record | Operations Lead | Đã xem primary, guardrails, cost và limitations |
| **G7 — Follow-up** | 2 và 4 tuần sau quyết định | Outcome review và incident/cost report | Support Supervisor + Analyst | Kết quả duy trì hoặc có phương án điều chỉnh |

**Không được rút G4 hoặc G5 chỉ để kịp ngày trình bày.** Nếu chưa đủ mẫu hoặc nhãn chưa trưởng thành, báo cáo phải ghi **“chưa đủ bằng chứng”** và nêu ngày kiểm tiếp.

### 7.3. Milestone có đầu vào và đầu ra

```mermaid
flowchart TD
    A["D0: Operations Lead approves charter"] --> B["D1-D3: metric contract + data QA"]
    B --> C{"Data quality PASS?"}
    C -->|No| D["Fix source / delay pilot"]
    D --> B
    C -->|Yes| E["D4-D5: sample size + pilot design"]
    E --> F["D6-D7: training + dry run"]
    F --> G["Pilot: approved duration / required sample"]
    G --> H["Wait for 24h outcome maturity + ingestion"]
    H --> I["Final analysis + guardrails + cost"]
    I --> J{"Decision gate"}
    J -->|Pass| K["Limited rollout + monitoring"]
    J -->|Uncertain| L["Extend / redesign / no rollout"]
    J -->|Harm or quality fail| M["Stop / rollback / investigate"]
```

Một mốc hoàn tất phải có **deliverable kiểm được**, không chỉ trạng thái “đã họp” hoặc “đã làm xong”.

### 7.4. Định nghĩa tiêu chí nghiệm thu từng giai đoạn

**G1 — Data readiness**

- 100% records trong sample kiểm tra có ticket ID hợp lệ và không duplicate theo contract.
- Created time và first-human-response time có timezone, source và quy tắc null.
- Bot/auto acknowledgements được loại khỏi numerator.
- Ticket chưa đủ 24h được đánh dấu immature, không coi là late.
- Count theo ngày/tuần đối soát với canonical support source.

**G2 — Design & capacity**

- Có decision owner, action owner và danh sách shift/team.
- Có sample-size calculation, duration range và phương án khi thiếu volume.
- Có control/treatment definition và phân bổ hợp lệ.
- Guardrails, stop condition, escalation và missingness rule được ký duyệt.

**G3 — Training & dry run**

- Support Supervisor xác nhận agents được đào tạo.
- Handoff checklist chạy được qua một ca mô phỏng.
- Ticket priority không gây bỏ sót case khẩn cấp.
- Quy trình rollback về standard routing được kiểm thử.

**G5 — Final analysis**

- Mọi ticket đưa vào analysis đã đủ 24h observation và qua ingestion watermark.
- Assignment, issue type và source coverage đạt quality gate.
- Báo primary, uncertainty, guardrails và subgroup đã định trước.
- Có log deviations và người review độc lập.

### 7.5. Cadence báo cáo không thay đổi decision horizon

| Nhịp | Người nhận | Nội dung | Mục đích |
|---|---|---|---|
| Mỗi ca | Shift lead/Supervisor | Open queue, critical incidents, handoff completion | Điều phối vận hành, không tuyên bố experiment win |
| Hàng ngày | Support Supervisor | Coverage, process adherence, data freshness | Phát hiện implementation/data issue |
| Hàng tuần | Ops Lead + Analyst | Sample accumulation, descriptive primary, guardrails | Giám sát an toàn và tiến độ; không tùy tiện dừng vì p-value |
| Kết thúc plan | Decision owner + stakeholders | Final estimate, CI, quality, cost, risks | Quyết định go/adjust/extend/stop |
| Sau rollout | Ops + Analyst | Outcome durability, guardrails, cost | Đánh giá hiệu quả dài hạn |

**Không gửi cùng một con số provisional cho lãnh đạo như final result.** Mọi báo cáo phải ghi snapshot/as-of, maturity và trạng thái phân tích.

## 8. Nguồn lực, chi phí và tính khả thi

### 8.1. Đừng đề xuất hành động mà không tính năng lực thực hiện

Một pilot triage/handoff cần ít nhất:

- Thời gian Support Supervisor thiết kế quy tắc và tổ chức đào tạo.
- Agent/shift lead tham gia dry run và ghi nhận handoff.
- Analyst thiết kế metric, sample-size plan, theo dõi và báo cáo.
- Data Steward kiểm nguồn ticket, timestamp và event pipeline.
- CX/QA xác định chất lượng trả lời và kiểm sample case.
- Finance/workforce planning nếu cần đánh giá giờ công hoặc chi phí.

Nếu những người này không có thời gian, timeline phải điều chỉnh hoặc scope phải thu hẹp. **Không ghi “không tốn thêm nguồn lực” khi chưa đo giờ công.**

### 8.2. Bảng ước lượng chi phí cần thu thập

| Hạng mục | Đơn vị đo | Owner cung cấp |
|---|---|---|
| Thiết kế quy trình | Giờ Supervisor | Support Supervisor |
| Đào tạo | Giờ người × số người | Support Supervisor |
| Triage bổ sung | Giờ triage/tuần | Ops |
| Handoff | Phút/ca và số ca | Shift lead |
| Analytics | Giờ Analyst/tuần | Analytics Lead |
| Data engineering | Giờ triển khai/duy trì | Data Steward |
| Tooling | Phí license/configuration | Tool owner/Finance |
| Overtime | Giờ và chi phí | Workforce/Finance |
| Chi phí chất lượng | Reopen, complaint, refund nếu có | CX/Finance |

Không có đơn giá trong ca toy, vì vậy **không tính tổng chi phí bằng tiền** và không tự đưa ra ROI.

### 8.3. Cost per incremental on-time response

Nếu có một pilot với control/treatment cùng điều kiện, có thể định nghĩa:

\[
\text{Additional on-time tickets}
=N_T(\hat p_T-\hat p_C),
\]

trong đó `N_T` là số eligible tickets trong nhóm treatment và `p_T, p_C` là các tỷ lệ đúng hạn theo design. Đây là ước lượng số ticket tăng thêm **so với phản thực ước lượng**, không phải số quan sát chắc chắn.

\[
\text{Cost per additional on-time response}
=\frac{\text{Incremental pilot cost}}
{\text{Estimated additional on-time tickets}}.
\]

Nếu denominator **≤0 hoặc quá bất định**, cost per additional response không có ý nghĩa hoặc không ổn định; báo là chưa ước lượng được, không thay bằng 0.

### 8.4. Tính scenario khi chưa có dữ liệu chi phí

Một **kịch bản minh họa độc lập**: giả sử pilot có **400 ticket** thuộc treatment và tỷ lệ đúng hạn tăng **5 pp** so với control.

\[
400\times0{,}05=\boxed{20}
\]

Tương ứng **20 ticket đúng hạn tăng thêm theo point estimate** trong nhóm treatment, nếu effect +5 pp được xác nhận và không có thay đổi mẫu số.

Nếu pilot tốn **40 giờ công bổ sung**, ta có:

\[
\frac{40\text{ giờ}}{20\text{ ticket}}
=\boxed{2\text{ giờ/ticket tăng thêm}}.
\]

Hai con số **400, +5 pp và 40 giờ** chỉ là giả định để học phép tính; không phải volume, target đã duyệt hoặc cost thật. Không được suy giá trị tiền từ 2 giờ/ticket nếu chưa có giá trị kinh tế của việc phản hồi đúng hạn.

### 8.5. Tính cơ hội và chi phí cơ hội

Nếu ưu tiên payment queue, có thể tạm trì hoãn các cải tiến khác. Hãy ghi:

- Việc nào không được làm trong cùng thời gian pilot?
- Nguồn lực bị điều chuyển từ queue/ca nào?
- Nếu pilot kéo dài, backlog hoặc các SLA khác có chịu ảnh hưởng không?
- Ai quyết định ưu tiên giữa payment và case khẩn cấp khác?

**Chi phí cơ hội cũng là chi phí**, dù không xuất hiện trong hóa đơn. Guardrail phải bao phủ các queue liên quan nếu việc điều phối làm thay đổi phân bổ nhân lực.

## 9. Rủi ro, phụ thuộc và phương án dự phòng

### 9.1. Risk register

| Rủi ro | Tín hiệu sớm | Phòng ngừa | Owner | Phương án |
|---|---|---|---|---|
| Timestamp phản hồi sai hoặc thiếu | Source counts không khớp, null tăng | Audit event và canonical definition trước pilot | Data Steward | Dừng phân tích, sửa pipeline, kéo dài timeline |
| Ticket bị gắn nhầm issue type | Tỷ lệ reclassification tăng | Rule và QA sample trước launch | Support Supervisor | Quay lại routing an toàn, sửa nhãn |
| Handoff không có owner | Ticket unassigned cuối ca | Checklist và người nhận thay thế | Shift lead | Escalate Supervisor, phân công thủ công |
| Nhóm control nhiễm quy trình mới | Agents dùng chung checklist | Randomize theo cluster phù hợp | Analyst + Ops | Ghi deviation, phân tích theo assignment |
| Ticket khẩn cấp bị chậm | Critical incident hoặc complaint | Không trì hoãn support vì experiment | Operations Lead | Dừng can thiệp liên quan, xử lý ngay |
| Sample quá nhỏ | Volume thấp hơn forecast | Power/sample-size và duration plan | Analyst | Extend hoặc kết luận inconclusive |
| Guardrail xấu đi | Reopen/backlog/CSAT vượt biên | Monitoring và stop rule | CX/Ops | Rollback hoặc điều chỉnh có phê duyệt |
| Nhân viên quá tải | Overtime tăng, handoff thiếu | Capacity check và workload cap | Workforce/Ops | Giảm scope, thêm nguồn lực có duyệt |
| Policy/definition thay đổi giữa kỳ | SLA hoặc ticket taxonomy đổi | Freeze definition và change log | Metric owner | Phân tích riêng version, không trộn |
| Privacy/access lỗi | Người không có quyền xem case | Role-based access và audit | Data Steward | Thu hồi quyền, xử lý incident |

### 9.2. Điều kiện dừng phải rõ trước khi bắt đầu

Ví dụ stop conditions cần được phê duyệt:

- Critical customer harm hoặc vi phạm policy có liên quan tới quy trình mới.
- Metric/source quality FAIL khiến không thể đánh giá an toàn.
- Backlog hoặc workload vượt giới hạn vận hành đã duyệt.
- Reopen/CSAT/complaint guardrail vượt ngưỡng trong rule monitoring.
- Thiếu người chịu trách nhiệm hoặc không thể bảo đảm hỗ trợ khẩn cấp.

**Dừng pilot không có nghĩa thất bại của nhân viên**. Đó là cơ chế bảo vệ dịch vụ khi điều kiện an toàn hoặc khả năng đo không còn đáp ứng.

### 9.3. Rollback phải có quy trình thực thi

Một rollback plan tối thiểu:

1. Operations Lead hoặc incident owner kích hoạt theo quyền.
2. Support Supervisor đưa ticket về standard routing.
3. Hệ thống lưu assignment và timestamp để phân tích deviation.
4. Critical tickets tiếp tục được xử lý theo SLA hiện hành.
5. Data Analyst đóng băng snapshot và báo rõ thời điểm dừng.
6. Nhóm review nguyên nhân trước khi đề xuất thử lại.

Không ghi “rollback khi cần” mà không nêu **ai kích hoạt, ai làm và trong bao lâu**.

## 10. Recommendation register và action brief

### 10.1. Recommendation register

Một register giúp nhiều đề xuất được so sánh và theo dõi cùng cấu trúc:

| Trường | Nội dung |
|---|---|
| Recommendation ID | Mã duy nhất, có version |
| Problem / opportunity | Vấn đề cần giải quyết |
| Evidence reference | Dataset, query, snapshot, baseline và caveat |
| Hypothesis | Nguyên nhân hoặc cơ chế cần kiểm tra |
| Proposed action | Thay đổi cụ thể, phạm vi và phương án thay thế |
| Accountable owner | Một vai trò chịu trách nhiệm cuối |
| Action owner | Người/nhóm thực hiện |
| Decision owner | Người có quyền approve/stop |
| Start / due / review | Mốc bắt đầu, hạn và ngày review |
| Dependencies | Dữ liệu, quyền, staffing, tool, approvals |
| Primary KPI | Công thức, baseline, target, source, cadence |
| Guardrails | Ngưỡng, cách đo và stop condition |
| Resources / cost | Giờ công, ngân sách, capacity |
| Evidence gate | Điều kiện tiếp tục, rollout, adjust hoặc stop |
| Status | Draft, approved, in progress, blocked, complete |
| Outcome / decision log | Kết quả đo, lý do quyết và follow-up |

**Không dùng status “complete” chỉ vì hoạt động đã diễn ra.** Một action có thể hoàn tất nhưng outcome chưa đạt; hai trạng thái đó phải được ghi riêng.

### 10.2. Recommendation register mẫu cho ca payment

| Trường | Nội dung minh họa |
|---|---|
| ID | `REC-SUP-001-v1` |
| Problem | Payment tickets đúng hạn **195/300=65%** trong baseline |
| Evidence | Baseline 4 tuần; tổng support **760/1.000=76%**; W1→W4 80%→72% |
| Caveat | Chưa có severity, staffing-by-shift, routing logs, cost, control group |
| Hypothesis | Triage/handoff chưa rõ có thể làm ticket payment chờ quá lâu |
| Proposed action | Pilot quy trình triage và handoff có owner, giữ standard workflow làm control nếu design hợp lệ |
| Accountable owner | Operations Lead |
| Action owner | Support Supervisor |
| Analytics owner | Data Analyst |
| Data owner | Data Steward |
| Initial timeline | D0 phê duyệt; D1–D7 readiness/training; pilot theo sample-size plan |
| Primary KPI | First human response ≤24h / eligible mature payment tickets |
| Baseline | **65%** payment |
| Practical target | Treatment−control **≥+5 pp**, mục tiêu giả định |
| Guardrails | Reopen, CSAT, open backlog, transfer, overtime, critical incidents |
| Decision gate | Data PASS, đủ sample/maturity, effect/CI, guardrails và cost đạt rule |
| Next review | Sau khi có final dataset và independent review |
| Status | Draft recommendation — chờ phê duyệt |

### 10.3. Action brief để bàn giao

Một action brief một trang nên có:

**Bối cảnh:** payment SLA 65% trong 300 ticket giả định, thấp hơn các nhóm còn lại.

**Mục tiêu:** xác định liệu triage/handoff có cải thiện phản hồi đầu tiên ≤24h mà không làm giảm chất lượng.

**Phạm vi:** payment tickets đủ điều kiện; không đổi SLA khách hàng hoặc giao diện sản phẩm trong pilot.

**Owner:** Operations Lead accountable; Support Supervisor responsible; Data Analyst và Data Steward đo/kiểm dữ liệu.

**Thời gian:** readiness trước launch; pilot đủ cỡ mẫu theo analysis plan; final review sau 24h maturity và ingestion.

**KPI:** baseline 65%; target practical +5 pp so với concurrent control; guardrails đã định nghĩa và phê duyệt.

**Quyết định cần xin:** phê duyệt phạm vi, thời gian chuẩn bị, capacity, control design và điều kiện stop.

**Điều chưa biết:** nguyên nhân, cost, sample size thực tế, mức độ bền vững.

### 10.4. Phân biệt deliverable, output và outcome

| Loại | Ví dụ | Được coi là thành công khi |
|---|---|---|
| **Deliverable** | Metric dictionary, checklist, dashboard, training | Được review/accept theo tiêu chí |
| **Output** | 300 ticket được triage theo workflow | Count/coverage đúng và audit được |
| **Outcome** | Tỷ lệ first response ≤24h tăng | Metric theo cohort/so sánh đạt target và quality gate |
| **Impact** | Khách hàng hài lòng hơn, giảm chi phí phục vụ | Được đo bằng dữ liệu bổ sung và design phù hợp |

Đừng báo cáo “đã training 100% agent” như thể đã chứng minh SLA cải thiện. Training là **deliverable/implementation measure**, không phải outcome cuối.

## 11. Theo dõi tiến độ và chỉ số sau khi hành động bắt đầu

### 11.1. Dashboard tiến độ phải theo dõi cả thực thi và kết quả

| Câu hỏi | Chỉ số theo dõi | Người dùng |
|---|---|---|
| Quy trình mới có được dùng đúng? | % ticket eligible được triage trong thời gian quy định | Support Supervisor |
| Handoff có đủ trách nhiệm? | % ca có checklist và owner nhận ticket tồn | Shift lead |
| Primary outcome có đổi? | First response ≤24h / eligible mature tickets | Analyst/Ops Lead |
| Chất lượng có bị ảnh hưởng? | Reopen, CSAT, complaint, transfer | CX/Ops |
| Backlog có bền vững? | Open overdue count và age distribution tại snapshot | Ops |
| Nguồn dữ liệu có đáng tin? | Missing timestamps, duplicates, late-arrival, freshness | Data Steward |
| Chi phí có phù hợp? | Overtime, triage hours, cost per incremental on-time ticket | Finance/Ops |

**Đừng gộp implementation adherence và SLA outcome thành một KPI tổng hợp tùy tiện.** Nếu quy trình được tuân thủ nhưng SLA không đổi, giả thuyết có thể sai hoặc can thiệp không đủ mạnh. Nếu SLA tăng mà adherence thấp, có thể thay đổi đến từ yếu tố khác.

### 11.2. Phân biệt theo dõi vận hành hằng ngày và đánh giá tác động

- **Operational monitoring:** open backlog hiện tại, critical tickets, thiếu owner, queue age; có thể cập nhật theo ca.
- **Pilot monitoring:** số lượng ticket được phân bổ, compliance, safety incidents và freshness; dùng để phát hiện vấn đề vận hành.
- **Outcome evaluation:** cohort đã đủ 24h, assignment theo plan, comparison và uncertainty; chỉ kết luận ở mốc đã định trước.

Một dashboard có thể hiển thị cả ba, nhưng phải gắn nhãn **live queue / provisional / final cohort**. Không dùng số live để thay denominator của phân tích cuối.

### 11.3. Theo dõi tiến độ không được biến thành optional stopping

Trong pilot, có thể kiểm:

- Có critical incident cần dừng theo policy không?
- Data source có hỏng không?
- Handoff/triage có vận hành được không?
- Volume có đạt tốc độ dự kiến?

Nếu muốn xem efficacy theo tuần và dừng sớm khi primary KPI vượt ngưỡng, cần **sequential analysis/alpha-spending** hoặc quy tắc thống kê đã phê duyệt. Không liên tục tính p-value theo fixed-horizon plan rồi dừng ngay khi có một tuần “đẹp”.

### 11.4. Status của recommendation phải nói rõ điều gì đang diễn ra

| Status | Ý nghĩa | Điều kiện chuyển |
|---|---|---|
| **Draft** | Đề xuất đang viết | Có owner và evidence packet |
| **Under review** | Stakeholder đang đánh giá | Feedback và quyết định được ghi |
| **Approved** | Có quyền, phạm vi và nguồn lực | Có start date và action owner |
| **In progress** | Đang thực thi | Deliverables cập nhật đúng cadence |
| **Blocked** | Thiếu dependency hoặc data | Blocker có owner và due date |
| **Completed — implementation** | Hành động đã triển khai xong | Acceptance criteria đạt |
| **Evaluated** | Outcome đã được đánh giá | Final metric, caveats và decision log |
| **Rolled out / adjusted / stopped** | Quyết định cuối đã ghi | Follow-up owner và monitoring |

**Không đánh đồng “approved” với “successful” hoặc “completed implementation” với “business impact achieved”.**

### 11.5. Ví dụ status report hàng tuần

```text
Recommendation: REC-SUP-001-v1
Accountable owner: Operations Lead
Action owner: Support Supervisor
Reporting week: Pilot week 2 (illustrative)

Implementation:
  Triage coverage: <measured value>
  Handoff completion: <measured value>
  Training status: <measured value>

Primary:
  Eligible mature tickets by arm: <n>
  First response <=24h: <numerator>/<denominator>
  Effect and uncertainty: <pre-specified analysis>

Guardrails:
  Reopen / CSAT / backlog / overtime: <measured values>
  Critical incidents: <status>

Data quality:
  Timestamp coverage: <value>
  Duplicate rate: <value>
  Snapshot as-of / maturity: <value>

Decision:
  Continue / pause for safety / fix data / wait for sample
  Owner + next checkpoint: <role and date>
```

Các dấu ngoặc placeholder không phải số liệu đã thu thập. Báo cáo thực tế phải thay bằng số đo có source và timestamp hoặc ghi **chưa có dữ liệu**.

## 12. SQL PostgreSQL: tái tạo baseline và đo kết quả

### 12.1. Tạo các bảng baseline giả định

Chạy trong một PostgreSQL session. Các bảng là **TEMP TABLE** và chỉ có số liệu học tập. Ba bảng phân rã tuần, issue type và channel là ba góc nhìn riêng; không join chúng với nhau để tạo cross-tab chưa được cung cấp.

```sql
CREATE TEMP TABLE toy_sla_weekly (
    week_start DATE PRIMARY KEY,
    eligible_tickets INTEGER NOT NULL,
    on_time_24h INTEGER NOT NULL,
    CHECK (eligible_tickets>=0),
    CHECK (on_time_24h>=0),
    CHECK (on_time_24h<=eligible_tickets)
);

INSERT INTO toy_sla_weekly VALUES
  (DATE '2026-11-02',250,200),
  (DATE '2026-11-09',250,195),
  (DATE '2026-11-16',250,185),
  (DATE '2026-11-23',250,180);

CREATE TEMP TABLE toy_sla_issue (
    issue_type TEXT PRIMARY KEY,
    eligible_tickets INTEGER NOT NULL,
    on_time_24h INTEGER NOT NULL,
    CHECK (eligible_tickets>=0),
    CHECK (on_time_24h>=0),
    CHECK (on_time_24h<=eligible_tickets)
);

INSERT INTO toy_sla_issue VALUES
  ('payment',300,195),
  ('booking_change',400,320),
  ('general_inquiry',300,245);

CREATE TEMP TABLE toy_sla_channel (
    channel TEXT PRIMARY KEY,
    eligible_tickets INTEGER NOT NULL,
    on_time_24h INTEGER NOT NULL,
    CHECK (eligible_tickets>=0),
    CHECK (on_time_24h>=0),
    CHECK (on_time_24h<=eligible_tickets)
);

INSERT INTO toy_sla_channel VALUES
  ('app',600,438),
  ('web',400,322);
```

### 12.2. Đối soát tổng baseline

```sql
SELECT
  SUM(eligible_tickets) AS eligible,
  SUM(on_time_24h) AS on_time,
  SUM(eligible_tickets-on_time_24h) AS overdue,
  ROUND(
    100.0*SUM(on_time_24h)
      /NULLIF(SUM(eligible_tickets),0),2
  ) AS on_time_pct
FROM toy_sla_weekly;
-- Expected: 1000, 760, 240, 76.00.

SELECT
  SUM(eligible_tickets) AS eligible,
  SUM(on_time_24h) AS on_time
FROM toy_sla_issue;
-- Expected: 1000, 760.

SELECT
  SUM(eligible_tickets) AS eligible,
  SUM(on_time_24h) AS on_time
FROM toy_sla_channel;
-- Expected: 1000, 760.
```

**Ba bảng độc lập cùng đối soát về tổng 1.000/760**. Trong production, phải xác minh mỗi bảng xuất phát từ cùng một canonical population và không bị filter khác nhau; trùng tổng số không tự chứng minh từng record mapping đúng.

### 12.3. Tính xu hướng theo tuần

```sql
SELECT
  week_start,
  eligible_tickets,
  on_time_24h,
  eligible_tickets-on_time_24h AS overdue_24h,
  ROUND(
    100.0*on_time_24h/
      NULLIF(eligible_tickets,0),2
  ) AS on_time_pct
FROM toy_sla_weekly
ORDER BY week_start;
-- 80.00%, 78.00%, 74.00%, 72.00%.
```

### 12.4. Tính baseline theo issue type và channel

```sql
SELECT
  issue_type,
  eligible_tickets,
  on_time_24h,
  eligible_tickets-on_time_24h AS overdue_24h,
  ROUND(
    100.0*on_time_24h/
      NULLIF(eligible_tickets,0),2
  ) AS on_time_pct
FROM toy_sla_issue
ORDER BY on_time_pct;

SELECT
  channel,
  eligible_tickets,
  on_time_24h,
  eligible_tickets-on_time_24h AS overdue_24h,
  ROUND(
    100.0*on_time_24h/
      NULLIF(eligible_tickets,0),2
  ) AS on_time_pct
FROM toy_sla_channel
ORDER BY channel;
-- Payment 65%; booking_change 80%;
-- general_inquiry 81.67%.
-- App 73%; web 80.50%.
```

### 12.5. Không lấy trung bình tỷ lệ nhóm

Nếu số ticket từng nhóm không bằng nhau, tổng SLA phải tính:

```sql
SELECT
  SUM(on_time_24h)::numeric/
    NULLIF(SUM(eligible_tickets),0) AS weighted_rate,
  AVG(
    on_time_24h::numeric/
      NULLIF(eligible_tickets,0)
  ) AS unweighted_mean_of_group_rates
FROM toy_sla_issue;
```

Kết quả đầu là **760/1.000=76%**, phản ánh toàn bộ tickets. Kết quả thứ hai cho mỗi issue type trọng số ngang nhau dù sample sizes khác; nó trả lời một câu hỏi khác và không phải overall ticket SLA.

### 12.6. Skeleton đánh giá pilot theo assignment

Ví dụ schema logic cho nguồn thật, **không phải bảng production đã xác nhận**:

```sql
-- Illustrative query contract only.
WITH eligible AS (
  SELECT
    ticket_id,
    assigned_arm,
    issue_type,
    created_at,
    first_human_response_at,
    snapshot_as_of
  FROM pilot_ticket_snapshot
  WHERE pilot_id=:pilot_id
    AND eligible_before_assignment=TRUE
    AND snapshot_as_of=:snapshot_as_of
),
mature AS (
  SELECT
    *,
    CASE
      WHEN created_at + INTERVAL '24 hours'
             <= snapshot_as_of
       AND first_human_response_at IS NOT NULL
       AND first_human_response_at
             <= created_at + INTERVAL '24 hours'
      THEN 1
      WHEN created_at + INTERVAL '24 hours'
             <= snapshot_as_of
       AND first_human_response_at IS NULL
      THEN 0
      WHEN created_at + INTERVAL '24 hours'
             <= snapshot_as_of
       AND first_human_response_at
             > created_at + INTERVAL '24 hours'
      THEN 0
      ELSE NULL
    END AS on_time_24h
  FROM eligible
)
SELECT
  assigned_arm,
  COUNT(*) FILTER (
    WHERE on_time_24h IS NOT NULL
  ) AS n_mature,
  SUM(on_time_24h) AS n_on_time,
  SUM(on_time_24h)::numeric/
    NULLIF(COUNT(*) FILTER (
      WHERE on_time_24h IS NOT NULL
    ),0) AS on_time_rate
FROM mature
GROUP BY assigned_arm;
```

**Cần bổ sung**: duplicate policy, timezone/168h definition, late-arriving events, ticket merge, assignment unit, cluster/shift, treatment exposure, critical incident và event coverage. Ticket immature phải ở trạng thái unknown, không tính vào denominator final; một snapshot chưa đủ ingestion cũng không được xem là negative.

### 12.7. Tính effect của pilot chỉ sau khi design được xác định

Nếu assignment là độc lập ở cấp ticket và không có cluster effect đáng kể, có thể tính descriptive difference:

\[
\hat\Delta=\hat p_T-\hat p_C.
\]

Nếu randomize theo team-shift, phải **điều chỉnh clustering**; không áp standard error hai tỷ lệ độc lập lên từng ticket. Nếu design là phased rollout/observational, cần estimator và assumptions tương ứng, không gọi difference đơn giản là causal effect.

### 12.8. Kiểm tra chất lượng tối thiểu trước khi báo KPI

```sql
-- Example checks on a canonical ticket snapshot.
SELECT
  COUNT(*) AS rows,
  COUNT(DISTINCT ticket_id) AS unique_tickets,
  COUNT(*) FILTER (
    WHERE ticket_id IS NULL
  ) AS null_ticket_ids,
  COUNT(*) FILTER (
    WHERE created_at IS NULL
  ) AS missing_created_at,
  COUNT(*) FILTER (
    WHERE first_human_response_at<created_at
  ) AS response_before_created,
  COUNT(*) FILTER (
    WHERE is_automated_response=TRUE
  ) AS automated_events
FROM canonical_ticket_events
WHERE snapshot_as_of=:snapshot_as_of;
```

Tên bảng/cột chỉ minh họa. Trong dữ liệu thật, phải xử lý **nhiều event cho một ticket** bằng canonical first-human-response logic trước khi tính ticket grain; không dùng COUNT(*) trên event log làm số ticket.

## 13. Python/pandas: tái tạo baseline và theo dõi recommendation

### 13.1. Tạo ba bảng aggregate độc lập

Ví dụ dùng Python 3, pandas và NumPy. Chạy trong một notebook; không cần file ngoài. Đây là **mã học tập**, không phải pipeline production.

```python
import numpy as np
import pandas as pd

weekly = pd.DataFrame({
    "week": ["W1","W2","W3","W4"],
    "eligible": [250,250,250,250],
    "on_time": [200,195,185,180],
})
weekly["overdue"] = (
    weekly["eligible"]-weekly["on_time"]
)
weekly["rate"] = (
    weekly["on_time"]/weekly["eligible"]
)

by_issue = pd.DataFrame({
    "issue_type": [
        "payment","booking_change","general_inquiry"
    ],
    "eligible": [300,400,300],
    "on_time": [195,320,245],
})
by_issue["overdue"] = (
    by_issue["eligible"]-by_issue["on_time"]
)
by_issue["rate"] = (
    by_issue["on_time"]/by_issue["eligible"]
)

by_channel = pd.DataFrame({
    "channel": ["app","web"],
    "eligible": [600,400],
    "on_time": [438,322],
})
by_channel["overdue"] = (
    by_channel["eligible"]-by_channel["on_time"]
)
by_channel["rate"] = (
    by_channel["on_time"]/by_channel["eligible"]
)
```

### 13.2. Assertions để kiểm tổng

```python
assert len(weekly) == 4
assert weekly["eligible"].sum() == 1000
assert weekly["on_time"].sum() == 760
assert weekly["overdue"].sum() == 240

assert by_issue["eligible"].sum() == 1000
assert by_issue["on_time"].sum() == 760
assert by_channel["eligible"].sum() == 1000
assert by_channel["on_time"].sum() == 760

baseline_rate = (
    weekly["on_time"].sum()
    / weekly["eligible"].sum()
)
assert np.isclose(baseline_rate, .76)
assert np.all(weekly["on_time"] <= weekly["eligible"])
assert np.all(weekly["eligible"] >= 0)

print("Baseline:", baseline_rate)
print("Weekly:")
print(weekly)
print("Issue:")
print(by_issue)
print("Channel:")
print(by_channel)
```

Kỳ vọng: baseline **76%**; weekly **80%, 78%, 74%, 72%**; payment **65%**; app **73%**; web **80,5%**.

### 13.3. So sánh chênh điểm phần trăm đúng cách

```python
w1 = weekly.loc[weekly["week"].eq("W1")].iloc[0]
w4 = weekly.loc[weekly["week"].eq("W4")].iloc[0]

change_pp = 100*(w4["rate"]-w1["rate"])
relative_change_pct = (
    (w4["rate"]/w1["rate"])-1
)*100

assert np.isclose(change_pp, -8.0)
assert np.isclose(relative_change_pct, -10.0)

print({
    "W1_pct": 100*w1["rate"],
    "W4_pct": 100*w4["rate"],
    "change_pp": change_pp,
    "relative_change_pct": relative_change_pct,
})
```

Từ **80% xuống 72%** là **−8 pp**, tương đương **−10% tương đối** so với 80%. Không ghi “giảm 8%” nếu chưa rõ đơn vị.

### 13.4. Tính target thực tiễn, không biến target thành kết quả

```python
payment_baseline = (
    by_issue.loc[
        by_issue["issue_type"].eq("payment"),
        "rate"
    ].iloc[0]
)
minimum_practical_lift = .05
illustrative_target = (
    payment_baseline+minimum_practical_lift
)

assert np.isclose(payment_baseline, .65)
assert np.isclose(illustrative_target, .70)

print({
    "baseline": payment_baseline,
    "minimum_practical_lift_pp":
        100*minimum_practical_lift,
    "illustrative_target": illustrative_target,
})
```

**70% là target tham chiếu** nếu owner chọn +5 pp. Đoạn code không chứng minh target có thể đạt, không tính power và không tạo ra pilot result.

### 13.5. Hàm tính outcome cho một pilot thực tế

Giả sử đã có một bảng ticket-level sạch với `assigned_arm`, `eligible`, `mature_24h`, `on_time_24h`. Đây là **schema minh họa**, chưa có kết quả pilot trong bài.

```python
def summarize_pilot(tickets):
    required = {
        "ticket_id","assigned_arm","eligible",
        "mature_24h","on_time_24h"
    }
    missing = required-set(tickets.columns)
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    eligible = tickets.loc[
        tickets["eligible"].eq(True)
        & tickets["mature_24h"].eq(True)
    ].copy()

    if eligible["ticket_id"].isna().any():
        raise ValueError("Null ticket_id")
    if eligible["ticket_id"].duplicated().any():
        raise ValueError("Duplicate ticket grain")

    if not eligible["on_time_24h"].isin([0,1]).all():
        raise ValueError("Outcome must be 0/1 for mature tickets")

    result = (
        eligible.groupby("assigned_arm")
        .agg(
            n=("ticket_id","nunique"),
            on_time=("on_time_24h","sum"),
        )
    )
    result["rate"] = result["on_time"]/result["n"]
    return result
```

**Không dùng function này như phân tích cluster-randomized hoàn chỉnh.** Nếu assignment theo team-shift, cần dữ liệu cluster và inference có điều chỉnh ICC/cluster; function chỉ tổng hợp descriptive counts theo arm.

### 13.6. Kiểm gate minh họa sau khi có kết quả

```python
def evaluate_decision_gate(
    effect_pp,
    ci_lower_pp,
    data_quality_pass,
    sample_plan_complete,
    guardrails_pass,
    economics_approved,
    target_pp=5.0,
):
    checks = {
        "practical_effect":
            effect_pp >= target_pp,
        "evidence_lower_bound":
            ci_lower_pp > 0,
        "data_quality":
            bool(data_quality_pass),
        "sample_and_maturity":
            bool(sample_plan_complete),
        "guardrails":
            bool(guardrails_pass),
        "economics":
            bool(economics_approved),
    }
    return {
        "checks": checks,
        "all_pass": all(checks.values()),
    }
```

Đây là **logic minh họa**. Trong production phải định nghĩa CI theo đúng design, guardrail margin, economics và quyền phê duyệt. Nếu kết quả all_pass=False, không tự rollout; owner xem từng điều kiện để chọn extend, fix data, adjust hay stop.

### 13.7. Tính cost per incremental on-time ticket

```python
def cost_per_incremental_response(
    treatment_n,
    treatment_rate,
    control_rate,
    incremental_cost,
):
    additional = treatment_n*(
        treatment_rate-control_rate
    )
    if additional <= 0:
        return {
            "additional_point_estimate": additional,
            "cost_per_additional": np.nan,
            "status": "not_meaningful_from_point_estimate",
        }
    return {
        "additional_point_estimate": additional,
        "cost_per_additional":
            incremental_cost/additional,
        "status": "scenario_only_until_effect_is_validated",
    }

scenario = cost_per_incremental_response(
    treatment_n=400,
    treatment_rate=.70,
    control_rate=.65,
    incremental_cost=40,  # illustrative staff hours
)
assert np.isclose(
    scenario["additional_point_estimate"],20
)
assert np.isclose(
    scenario["cost_per_additional"],2
)
```

Scenario **20 ticket tăng thêm và 2 giờ/ticket** phụ thuộc hoàn toàn giả định đầu vào. Không gọi nó là chi phí thực hay ROI đã đo.

### 13.8. Vẽ baseline để giải thích vì sao cần xem xét

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8,4))
ax.plot(
    weekly["week"],
    100*weekly["rate"],
    marker="o",
)
ax.set(
    xlabel="Baseline week",
    ylabel="First human response within 24h (%)",
    title="Synthetic support SLA baseline",
    ylim=(0,100),
)
ax.axhline(
    76,
    linestyle="--",
    label="Four-week weighted baseline",
)
ax.legend()
plt.tight_layout()
plt.show()
```

Biểu đồ này cho thấy **xu hướng giảm mô tả**, không chứng minh nguyên nhân hoặc hiệu quả của một hành động chưa được thực hiện. Khi đưa vào báo cáo, ghi rõ số ticket mỗi tuần (**250**) và snapshot.

## 14. R base: kiểm baseline và tạo bảng theo dõi

Các đoạn sau dùng **base R**, không cần package bổ sung. Chạy nối tiếp trong cùng một session. Đây là mã học tập; **không được thực thi trong bước viết Knowledge** và chưa phải pipeline đo lường production.

### 14.1. Tạo các bảng baseline

```r
weekly_r <- data.frame(
  week=c("W1","W2","W3","W4"),
  eligible=c(250L,250L,250L,250L),
  on_time=c(200L,195L,185L,180L)
)
weekly_r$overdue <- (
  weekly_r$eligible-weekly_r$on_time
)
weekly_r$rate <- (
  weekly_r$on_time/weekly_r$eligible
)

issue_r <- data.frame(
  issue_type=c(
    "payment","booking_change","general_inquiry"
  ),
  eligible=c(300L,400L,300L),
  on_time=c(195L,320L,245L)
)
issue_r$overdue <- (
  issue_r$eligible-issue_r$on_time
)
issue_r$rate <- issue_r$on_time/issue_r$eligible

channel_r <- data.frame(
  channel=c("app","web"),
  eligible=c(600L,400L),
  on_time=c(438L,322L)
)
channel_r$overdue <- (
  channel_r$eligible-channel_r$on_time
)
channel_r$rate <- (
  channel_r$on_time/channel_r$eligible
)

stopifnot(
  nrow(weekly_r)==4L,
  sum(weekly_r$eligible)==1000L,
  sum(weekly_r$on_time)==760L,
  sum(weekly_r$overdue)==240L,
  sum(issue_r$eligible)==1000L,
  sum(issue_r$on_time)==760L,
  sum(channel_r$eligible)==1000L,
  sum(channel_r$on_time)==760L
)
```

### 14.2. Kiểm tra tỷ lệ baseline và thay đổi

```r
baseline_rate_r <- (
  sum(weekly_r$on_time)/
  sum(weekly_r$eligible)
)
payment_rate_r <- issue_r$rate[
  issue_r$issue_type=="payment"
]
app_rate_r <- channel_r$rate[
  channel_r$channel=="app"
]
web_rate_r <- channel_r$rate[
  channel_r$channel=="web"
]

stopifnot(
  isTRUE(all.equal(baseline_rate_r,.76)),
  isTRUE(all.equal(payment_rate_r,.65)),
  isTRUE(all.equal(app_rate_r,.73)),
  isTRUE(all.equal(web_rate_r,.805)),
  isTRUE(all.equal(
    weekly_r$rate,c(.80,.78,.74,.72)
  ))
)

w1 <- weekly_r$rate[weekly_r$week=="W1"]
w4 <- weekly_r$rate[weekly_r$week=="W4"]
change_pp <- 100*(w4-w1)
relative_change_pct <- 100*(w4/w1-1)

stopifnot(
  isTRUE(all.equal(change_pp,-8)),
  isTRUE(all.equal(relative_change_pct,-10))
)
print(weekly_r)
print(issue_r)
print(channel_r)
```

### 14.3. Hàm tổng hợp KPI an toàn

```r
safe_rate_r <- function(numerator,denominator) {
  stopifnot(length(numerator)==length(denominator))
  out <- rep(NA_real_,length(numerator))
  valid <- !is.na(denominator) &
    denominator>0 & !is.na(numerator)
  out[valid] <- numerator[valid]/denominator[valid]
  out
}

stopifnot(
  is.na(safe_rate_r(0,0)),
  isTRUE(all.equal(safe_rate_r(76,100),.76))
)
```

Nếu denominator bằng 0, trả **NA (không xác định)**, không trả 0%. Dashboard cần phân biệt không có ticket với có ticket nhưng tất cả đều quá hạn.

### 14.4. Tạo target tham chiếu

```r
minimum_practical_lift <- 0.05
payment_target <- payment_rate_r+
  minimum_practical_lift

stopifnot(
  isTRUE(all.equal(payment_target,.70))
)
cat(
  "Payment baseline:",payment_rate_r,
  "Target tham chiếu:",payment_target,"\n"
)
```

**Target 70% là baseline 65% cộng 5 pp**. Đây là target thực tiễn giả định, chưa phải kết quả pilot hay cỡ mẫu đủ power.

### 14.5. Skeleton tổng hợp pilot theo nhánh

Giả sử đã có bảng ticket-level sạch với các trường `ticket_id`, `assigned_arm`, `eligible`, `mature_24h`, `on_time_24h`. Đây là **schema minh họa**, chưa có kết quả thực tế.

```r
summarize_pilot_r <- function(tickets) {
  required <- c(
    "ticket_id","assigned_arm","eligible",
    "mature_24h","on_time_24h"
  )
  missing <- setdiff(required,names(tickets))
  if (length(missing)>0) {
    stop(
      paste("Missing columns:",
            paste(missing,collapse=", "))
    )
  }

  eligible <- tickets[
    tickets$eligible %in% TRUE &
      tickets$mature_24h %in% TRUE,
    ,drop=FALSE
  ]
  if (anyNA(eligible$ticket_id)) {
    stop("Null ticket_id")
  }
  if (anyDuplicated(eligible$ticket_id)) {
    stop("Duplicate ticket grain")
  }
  if (!all(eligible$on_time_24h %in% c(0L,1L))) {
    stop("Outcome must be 0/1 for mature tickets")
  }

  aggregate(
    cbind(n=rep(1L,nrow(eligible)),
          on_time=eligible$on_time_24h),
    by=list(arm=eligible$assigned_arm),
    FUN=sum
  )
}
```

Hàm chỉ tổng hợp descriptive theo nhánh. Nếu phân bổ theo team-shift, phải phân tích cluster và uncertainty đúng design; không coi ticket-level rows độc lập.

### 14.6. Bảng gate và decision

```r
evaluate_gate_r <- function(
  effect_pp,
  lower_ci_pp,
  data_quality_pass,
  sample_complete,
  guardrails_pass,
  economics_approved,
  target_pp=5
) {
  checks <- c(
    practical_effect=effect_pp>=target_pp,
    evidence_lower_bound=lower_ci_pp>0,
    data_quality=isTRUE(data_quality_pass),
    sample_and_maturity=isTRUE(sample_complete),
    guardrails=isTRUE(guardrails_pass),
    economics=isTRUE(economics_approved)
  )
  list(
    checks=checks,
    all_pass=all(checks)
  )
}
```

Đây là logic minh họa. Owner phải phê duyệt định nghĩa CI, guardrails và economics trước khi dùng. **Không biến điều kiện chưa biết thành TRUE** để gate pass.

### 14.7. Vẽ baseline theo tuần

```r
plot(
  1:4,
  100*weekly_r$rate,
  type="b",
  pch=16,
  xaxt="n",
  ylim=c(0,100),
  xlab="Baseline week",
  ylab="First response <=24h (%)",
  main="Synthetic support SLA baseline"
)
axis(1,at=1:4,labels=weekly_r$week)
abline(h=76,lty=2)
```

Biểu đồ mô tả bốn tuần **80%, 78%, 74%, 72%**. Nó không chứng minh tác động của triage/handoff vì can thiệp chưa xảy ra và không có nhóm so sánh.

## 15. Từ kết quả pilot đến quyết định và học hỏi

### 15.1. Bốn trạng thái kết quả phổ biến

| Primary | Guardrails | Data quality | Khuyến nghị tiếp theo |
|---|---|---|---|
| Đạt target, CI đủ bằng chứng | Đạt | PASS | Cân nhắc rollout giới hạn, theo dõi sau triển khai |
| Point estimate tốt nhưng CI rộng | Chưa rõ | PASS | Tiếp tục theo sample plan hoặc kết luận inconclusive |
| Không đạt target | Đạt | PASS | Điều tra cơ chế, điều chỉnh hoặc dừng |
| Primary tốt nhưng guardrail vượt biên | Fail | PASS | Không rollout; điều tra harm/rollback |
| Primary bất kỳ | Bất kỳ | FAIL | Dừng kết luận, sửa nguồn và phân tích lại |

**Không có một cột “success” duy nhất** nếu primary và guardrails mâu thuẫn. Recommendation phải chỉ ra ưu tiên và quyền quyết định trade-off.

### 15.2. Ví dụ các kịch bản kết quả (độc lập, không phải dữ liệu pilot)

Các kịch bản dưới đây chỉ để luyện decision logic; không cộng vào baseline 1.000 tickets và không mô tả một pilot đã diễn ra.

**Kịch bản A — tín hiệu tốt và đủ bằng chứng:** effect +6 pp, CI [ +1; +11 ] pp, guardrails PASS, data quality PASS, economics được duyệt. Có thể đề xuất rollout theo giai đoạn với monitoring, nếu owner chấp thuận.

**Kịch bản B — điểm ước lượng tốt nhưng bất định:** effect +6 pp, CI [ −2; +14 ] pp. Chưa đủ bằng chứng để tuyên bố đạt; cân nhắc kéo dài theo plan hoặc không rollout.

**Kịch bản C — tốc độ tăng nhưng chất lượng xấu:** effect +8 pp, reopen rate vượt biên và complaint tăng. Không rollout; điều tra vì nhân viên có thể trả lời nhanh nhưng câu trả lời không giải quyết vấn đề.

**Kịch bản D — nguồn dữ liệu lỗi:** effect +12 pp nhưng event missing khác nhau giữa treatment/control. Không dùng estimate để quyết; sửa data, kiểm assignment và tính lại.

### 15.3. Rollout theo giai đoạn vẫn cần đánh giá

Ngay cả khi gate pass:

1. Mở rộng sang một phần queue/team/ca có khả năng giám sát.
2. Theo dõi leading indicators và guardrails trong thời gian ngắn hơn.
3. Kiểm sample cases, customer complaints và workload.
4. So outcome theo cùng định nghĩa và maturity.
5. Mở rộng tiếp chỉ khi không có drift hoặc harm.

**Rollout không phải điểm kết thúc của phân tích**; đó là thay đổi population và bối cảnh cần được kiểm chứng.

### 15.4. Kết quả cần được so với mục tiêu ban đầu

Một post-implementation review cần trả lời:

- KPI primary đạt target không? Cả effect và uncertainty ra sao?
- Kết quả có giữ qua các tuần/nhóm không?
- Guardrails có xấu đi không?
- Quy trình mới có được tuân thủ không?
- Chi phí thực tế so với estimate?
- Có nhóm nào chịu tác động không mong muốn?
- Những giả định ban đầu nào bị bác bỏ?
- Có nên giữ, sửa, mở rộng hay rollback?

Nếu chỉ báo “đã hoàn tất triển khai”, nhóm không học được liệu recommendation có hiệu quả hay không.

### 15.5. Học từ thất bại mà không đổ lỗi

Nếu pilot không cải thiện SLA, các giả thuyết có thể:

- Triage không phải bottleneck chính.
- Thời gian chờ phụ thuộc vào staffing/capacity.
- Issue taxonomy không phản ánh độ phức tạp.
- Agent không thể thực hiện workflow mới do công cụ chậm.
- Handoff chỉ xử lý một phần nguyên nhân.
- Outcome definition hoặc data source chưa đúng.

Ghi rõ **giả thuyết nào bị bác bỏ, bằng chứng nào cho thấy điều đó và bước nào tiếp theo**. Không đổi metric sau khi thấy kết quả chỉ để báo cáo thành công.

## 16. Chọn ngôn ngữ và mức độ khuyến nghị theo bằng chứng

### 16.1. Bậc thang từ dữ liệu đến quyết định

| Mức | Điều đã có | Ngôn ngữ khuyến nghị |
|---|---|---|
| **1 — Signal** | Dấu hiệu từ một biểu đồ hoặc phản ánh định tính | “Kiểm tra định nghĩa và xác minh tín hiệu” |
| **2 — Descriptive pattern** | Baseline, count, tỷ lệ và segment đã đối soát | “Ưu tiên điều tra nhóm/khâu này” |
| **3 — Plausible mechanism** | Có log/process evidence hỗ trợ một giả thuyết | “Thiết kế pilot để kiểm tra cơ chế” |
| **4 — Evaluated intervention** | Có control/causal design, estimate, uncertainty và guardrails | “Cân nhắc mở rộng trong điều kiện…” |
| **5 — Replicated and economically viable** | Kết quả lặp lại, cost/value, operational capacity và risk đã kiểm | “Triển khai theo giai đoạn, tiếp tục giám sát” |

Đây không phải thang điểm tuyến tính hoặc quy tắc tự động. Một sự cố nghiêm trọng đã được xác minh có thể cần hành động bảo vệ ngay cả khi chưa có causal estimate; khi đó hãy nêu **căn cứ an toàn/vận hành**, không giả vờ đã có thí nghiệm.

### 16.2. Mức độ đảo ngược của hành động

| Hành động | Khả năng đảo ngược | Bằng chứng và kiểm soát nên có |
|---|---|---|
| Thêm data QA / log kiểm tra | Cao | Source owner, privacy, acceptance criteria |
| Phỏng vấn agent và review sample case | Cao | Sampling rule, bảo mật, tránh chỉ chọn case thuận lợi |
| Thử checklist trên một ca mô phỏng | Cao | Supervisor giám sát, rollback rõ |
| Pilot có nhóm so sánh | Trung bình | Protocol, guardrails, sample, owner và stop rules |
| Thay SLA khách hàng toàn hệ thống | Thấp hơn | Policy approval, legal/operations review, risk assessment |
| Tuyển thêm nhân sự dài hạn | Khó đảo ngược | Workload forecast, economics, capacity plan |
| Rollout automation toàn bộ | Có thể gây tác động rộng | Testing, staged rollout, monitoring, rollback và incident owner |

**Hành động càng khó đảo ngược càng cần bằng chứng, phê duyệt và kế hoạch dự phòng mạnh hơn.** Không dùng một baseline mô tả để biện minh cho một cam kết nhân sự hoặc policy dài hạn.

### 16.3. Ma trận quyết định khi evidence chưa đầy đủ

| Data quality | Effect/precision | Guardrails | Hành động hợp lý |
|---|---|---|---|
| Fail | Bất kỳ | Bất kỳ | Dừng kết luận; sửa data trước |
| Pass | Chưa đủ sample | Chưa rõ | Tiếp tục theo plan hoặc báo inconclusive |
| Pass | Có tín hiệu nhưng CI rộng | Đạt | Cân nhắc thu thêm dữ liệu nếu giá trị thông tin đủ lớn |
| Pass | Không có improvement thực tiễn | Đạt | Dừng/điều chỉnh giả thuyết, tránh mở rộng vô ích |
| Pass | Primary đạt | Guardrail fail | Không rollout; xử lý tác dụng phụ |
| Pass | Primary và guardrails đạt | Cost/ops chưa rõ | Chưa phê duyệt rollout rộng; hoàn thiện economics/capacity |
| Pass | Đủ effect, precision, guardrails, cost | Đạt | Cân nhắc rollout giới hạn và follow-up |

### 16.4. Câu khuyến nghị khi chưa biết nguyên nhân

Trong ca toy, một câu phù hợp:

> “Tỷ lệ phản hồi đầu tiên trong 24 giờ giảm từ **80% xuống 72%** qua bốn tuần; nhóm payment có tỷ lệ đúng hạn **65%** trên **300 ticket**. Dữ liệu này đủ để ưu tiên kiểm tra quy trình payment, nhưng chưa cho biết nguyên nhân. Đề xuất audit routing, staffing-by-shift và timestamp trước khi chạy pilot triage/handoff có nhóm so sánh; Operations Lead phê duyệt phạm vi, Support Supervisor vận hành và Data Analyst theo dõi KPI cùng guardrails.”

Điểm mạnh: có **baseline, nhóm ưu tiên, giới hạn, hành động, owner và bước kiểm**. Không đổ lỗi cho agent hoặc khẳng định thiếu nhân sự.

### 16.5. Khi dữ liệu ủng hộ hành động ngay

Nếu một chỉ số an toàn cho thấy ticket khẩn cấp bị bỏ quên và có bằng chứng trực tiếp từ queue hiện tại, recommendation có thể là:

> “Phân công một owner xử lý ngay các ticket khẩn cấp đang mở, đồng thời điều tra nguyên nhân hệ thống sau khi bảo đảm khách hàng được hỗ trợ.”

Đây là **hành động bảo vệ vận hành**, không cần chờ một thử nghiệm có đối chứng để cứu ticket đang tồn. Tuy nhiên, nếu sau đó muốn tuyên bố thay đổi staffing/triage làm SLA cải thiện, vẫn cần đánh giá tác động riêng.

### 16.6. Khi khuyến nghị là thu thêm dữ liệu

Đề xuất thu thập dữ liệu là một hành động hợp lệ nếu:

- Chỉ ra quyết định đang bị chặn bởi trường dữ liệu nào.
- Có owner nguồn và owner sử dụng.
- Có schema/event definition và quality checks.
- Có thời gian, chi phí và tiêu chí dừng việc thu thập.
- Có giải thích **dữ liệu mới sẽ làm thay đổi quyết định ra sao**.

Ví dụ: “Data Steward bổ sung first-human-response timestamp và routing history cho mọi eligible ticket trong 2 tuần; Analyst đối soát coverage và xác định payment delay theo shift. Nếu coverage đạt ngưỡng QA được duyệt, trình pilot protocol; nếu không, tiếp tục sửa instrumentation.”

**Không nên thu dữ liệu vô hạn chỉ vì có thể hữu ích.** Phải có câu hỏi và quyết định mà dữ liệu sẽ phục vụ.

### 16.7. Viết executive summary theo thứ tự quyết định

Một memo ngắn thường có:

1. **Decision requested:** cần phê duyệt gì?
2. **Evidence:** số nào và từ đâu?
3. **Interpretation:** điều gì được hỗ trợ và điều gì chưa rõ?
4. **Recommendation:** hành động nào, phạm vi nào?
5. **Ownership/timing:** ai, khi nào?
6. **Success metrics:** baseline, target, guardrails, cadence?
7. **Risks/dependencies:** điều gì có thể làm kế hoạch thất bại?
8. **Decision gate:** khi nào và dựa trên gì để rollout/dừng?

Không đặt **hàng chục phép tính** trước yêu cầu quyết định. Chi tiết phương pháp có thể nằm trong evidence appendix, nhưng **caveat có thể đổi quyết định phải nằm ngay phần chính**.

## 17. Sai lầm thường gặp khi chuyển phân tích thành hành động

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Kết thúc báo cáo bằng “cần cải thiện” | Không ai biết bắt đầu ở đâu | Ghi hành động cụ thể, phạm vi, owner và deadline |
| Dùng phát hiện như nguyên nhân | Chọn sai can thiệp | Tách observation, hypothesis và causal evidence |
| Gán “team” làm owner | Trách nhiệm bị phân tán | Một accountable owner cho mỗi quyết định |
| Owner không có quyền hoặc capacity | Kế hoạch không thể thực hiện | Kiểm quyền, thời gian và người thay thế |
| Chỉ ghi ngày bắt đầu, không có mốc nghiệm thu | Công việc kéo dài không kiểm soát | Milestone có deliverable và acceptance criteria |
| Dùng baseline lịch sử làm control group | Nhầm thay đổi thời gian với tác động | Nhóm so sánh đồng thời hoặc nêu giới hạn quan sát |
| Target không có baseline | Không biết cải thiện bao nhiêu | Chốt numerator, denominator, kỳ và baseline |
| Nhầm +5 pp thành tăng tương đối 5% | Target sai | Ghi rõ điểm phần trăm hay relative percent |
| Chỉ đo leading indicator | Quy trình làm đủ nhưng outcome không đổi | Có primary outcome và guardrails |
| Chỉ đo primary KPI | Tốc độ tăng nhưng chất lượng xấu | Đặt reopen, CSAT, backlog, overtime và safety |
| Mẫu số thay đổi giữa baseline và pilot | Rate không so được | Khóa eligibility, grain và maturity |
| Tính ticket events thay vì unique tickets | Denominator bị nhân đôi | Canonical ticket grain, dedup và first response logic |
| Tính bot acknowledgement là first response | SLA giả tốt | Định nghĩa human response và loại auto event |
| Ticket chưa đủ 24h được tính overdue | Tỷ lệ xấu giả | Chỉ dùng cohort mature |
| Ticket chưa có response do source lag bị coi là late | Phân loại unknown thành fail | Ingestion watermark và missingness state |
| Randomize từng ticket nhưng agent dùng lẫn hai quy trình | Contamination | Chọn unit phù hợp hoặc randomize theo cluster |
| Cluster count quá ít nhưng phân tích như từng ticket độc lập | Standard error quá nhỏ | Tính ICC/cluster size và inference đúng design |
| Pilot chạy quá ngắn so với sample-size | CI rộng, kết luận inconclusive | Tính cỡ mẫu và duration trước launch |
| Hạ target sau khi thấy kết quả | Confirmation bias | Khóa MDE/decision gate trước |
| Xem p-value hàng ngày rồi dừng khi nhỏ | Optional stopping | Fixed horizon hoặc sequential design đúng |
| Không ghi control workflow | Không biết so với gì | Mô tả standard process và giữ điều kiện an toàn |
| Thay nhiều can thiệp cùng lúc | Không biết yếu tố nào tác động | Thử từng cơ chế hoặc thiết kế factorial có plan |
| Không có stop condition | Khó xử lý harm | Owner, trigger, escalation và rollback |
| Dùng “rollback khi cần” không có owner | Không ai kích hoạt | Ghi người có quyền và người thực hiện |
| Coi training completion là business outcome | Báo thành công quá sớm | Tách deliverable, output, outcome và impact |
| Coi completed implementation là successful | Không đánh giá hiệu quả | Có final evaluation và decision log |
| Không tính giờ công/chi phí cơ hội | Kế hoạch thiếu khả thi | Resource/cost register và capacity approval |
| Gọi scenario thành ROI | Gây hiểu lầm tài chính | Gắn nhãn giả định, báo thiếu dữ liệu economics |
| Tính cost per additional khi effect ≤0 | Chia cho 0/số âm và diễn giải sai | Báo không có ý nghĩa từ point estimate |
| Rollout rộng sau một pilot nhỏ | Ngoại suy quá mức | Rollout từng giai đoạn, monitoring và replication |
| Đặt KPI SLA làm chỉ tiêu cá nhân | Khuyến khích phản hồi nhanh nhưng kém chất lượng | Đánh giá hệ thống và fairness, kèm guardrails |
| Không kiểm queue khác bị mất nguồn lực | Chuyển vấn đề sang nơi khác | Guardrails và cost opportunity |
| Coi 240 overdue trong cohort là open backlog | Phân công sai ticket hiện tại | Dùng queue state snapshot riêng |
| Kết hợp hai bảng marginal thành cross-tab | Bịa phân phối chưa có | Chỉ phân tích dimensions có dữ liệu cùng grain |
| Không ghi status provisional/final | Người xem tưởng dữ liệu đầy đủ | Snapshot, maturity và freshness |
| Gửi alert không có người nhận | Alert fatigue | Owner, action path, deadline và escalation |
| Không lưu decision log | Không biết ai đã quyết gì | Record evidence, decision, owner và outcome |
| Chỉ báo cáo KPI đẹp | Bỏ qua dữ liệu bất lợi | Công bố guardrails và limitations cạnh primary |
| Không review sau rollout | Không phát hiện hiệu quả mất dần | Lịch follow-up và rollback criteria |

### 17.1. Một ví dụ khuyến nghị yếu và bản sửa

**Yếu:**

> “SLA đang thấp. Cần tối ưu quy trình support trong tháng tới. Analytics sẽ theo dõi.”

Vấn đề:

- “SLA” chưa rõ metric và denominator.
- Không nêu baseline hay nhóm cần ưu tiên.
- Không có người phê duyệt và người thực hiện.
- “Trong tháng tới” không có mốc hoặc deliverable.
- Không có target, guardrail hay điều kiện dừng.
- “Analytics theo dõi” không tạo quyền thực thi.

**Bản sửa minh họa:**

> “Trong baseline giả định bốn tuần, tỷ lệ first human response trong 24 giờ là **760/1.000=76%**; nhóm payment là **195/300=65%**. Đề xuất Operations Lead phê duyệt audit routing và pilot triage/handoff cho payment tickets sau khi Data Steward xác nhận ticket grain, timestamps và maturity. Support Supervisor chịu trách nhiệm quy trình và đào tạo; Data Analyst khóa metric, tính cỡ mẫu và báo cáo hàng tuần. Mục tiêu thực tiễn để thảo luận là treatment−control **ít nhất +5 pp** so với baseline payment 65%, đồng thời không vượt guardrails reopen, CSAT, backlog, overtime và critical incidents đã được duyệt. Chỉ cân nhắc rollout sau khi đủ sample, dữ liệu PASS, ước lượng và uncertainty phù hợp design, guardrails và chi phí được review. Nếu nguồn dữ liệu lỗi hoặc xảy ra critical harm, owner dừng pilot/rollback và ghi decision log.”

**Bản sửa không tuyên bố nguyên nhân đã biết hoặc kết quả đã đạt.** Nó giao trách nhiệm cho hành động kiểm chứng và quy định cách quyết định sau đó.

## 18. Bài tập tự luyện

**Bài 1–14 và 18–20** sử dụng đúng baseline giả định ở mục 2. **Bài 15–17** sử dụng các kịch bản minh họa riêng được nêu trong đề; không cộng chúng vào 1.000 ticket baseline. Phần đáp án ở mục 19 để tự đối chiếu sau khi hoàn thành.

### Bài 1 — Phân biệt observation, hypothesis và recommendation

Một báo cáo ghi: “Payment SLA là 65%, thấp hơn booking change 80%. Nguyên nhân là thiếu nhân viên nên cần tuyển thêm ngay.” Hãy tách câu thành:

1. Observation có số liệu.
2. Hypothesis cần kiểm chứng.
3. Recommendation phù hợp với bằng chứng hiện có.
4. Dữ liệu cần có trước khi quyết định tuyển thêm.

### Bài 2 — Tính baseline toàn kỳ

Từ bốn tuần, tính tổng eligible tickets, first responses ≤24h, overdue >24h và tỷ lệ đúng hạn. Kiểm tổng numerator + overdue bằng denominator.

### Bài 3 — Đọc xu hướng theo tuần

Tính tỷ lệ đúng hạn của W1–W4 và chênh lệch W4 so W1 theo **điểm phần trăm**. Tính thay đổi tương đối. Vì sao chưa thể kết luận có một nguyên nhân cụ thể?

### Bài 4 — Xác định nhóm ưu tiên

Tính tỷ lệ đúng hạn cho payment, booking change và general inquiry. Nhóm nào thấp nhất? Có thể khẳng định nhóm này có nhiều ticket nhất hoặc agent xử lý kém nhất không?

### Bài 5 — Phân rã theo channel

Tính tỷ lệ đúng hạn app và web, chênh pp. Vì sao không được kết hợp bảng channel với bảng issue type để suy tỷ lệ payment-app?

### Bài 6 — Chọn metric contract

Viết định nghĩa đầy đủ cho first-response SLA ≤24h gồm grain, numerator, denominator, time basis, exclusions, maturity, source và null handling. Ticket chưa đủ 24h quan sát nên được xử lý thế nào?

### Bài 7 — Chuyển target thành số

Baseline payment là 65%. Nếu owner đặt minimum practical target **+5 pp**, tỷ lệ target tham chiếu là bao nhiêu? Nếu tăng tương đối 5% thì tỷ lệ sẽ là bao nhiêu? Hai con số khác nhau thế nào?

### Bài 8 — Chỉ định owner

Với pilot triage/handoff, phân biệt:

- Người chịu trách nhiệm cuối và phê duyệt.
- Người vận hành quy trình.
- Người định nghĩa/đo KPI.
- Người quản lý nguồn dữ liệu.
- Người tham vấn chất lượng và chi phí.

Vì sao không nên ghi “Team Ops” làm accountable owner?

### Bài 9 — RACI

Tạo RACI cho bốn deliverables: metric contract, phê duyệt pilot, đào tạo agent và final evaluation. Mỗi deliverable phải có một A duy nhất. Chỉ ra khi nào Finance/CX cần được consult.

### Bài 10 — Lập timeline

Viết các mốc D0–D7 từ phê duyệt đến dry run, sau đó pilot và final review. Mỗi mốc cần deliverable, owner và điều kiện nghiệm thu. Điều gì xảy ra nếu data quality chưa PASS ở D3?

### Bài 11 — Leading, outcome và guardrail

Phân loại các chỉ số:

1. Tỷ lệ ticket được gắn issue type trong 5 phút.
2. Tỷ lệ first response ≤24h.
3. Reopen rate trong 7 ngày.
4. Handoff checklist completion.
5. Overtime hours.
6. CSAT.

Chỉ số nào là primary outcome cho mục tiêu của bài? Vì sao?

### Bài 12 — Chọn đơn vị randomization

Nếu cùng một agent xử lý cả ticket treatment và control, quy trình triage có thể lan sang control. Đề xuất đơn vị randomization phù hợp hơn và nêu rủi ro về cluster count/ICC. Khi nào ticket-level randomization vẫn hợp lý?

### Bài 13 — Cỡ mẫu và thời gian

Payment có 300 tickets trong bốn tuần, trung bình 75/tuần. Vì sao không thể khẳng định pilot hai tuần đủ phát hiện +5 pp? Liệt kê ít nhất sáu đầu vào cần có để tính sample size/duration.

### Bài 14 — Decision gate

Viết tối thiểu năm điều kiện cần đạt trước khi rollout: primary effect, uncertainty, data quality, sample/maturity, guardrails và economics. Nếu primary đạt +5 pp nhưng CI cắt 0, bạn đề xuất gì?

### Bài 15 — Scenario chi phí độc lập

Giả sử một pilot có 400 ticket treatment, effect +5 pp so control và 40 giờ công bổ sung. Tính số ticket đúng hạn tăng thêm theo point estimate và số giờ/ticket tăng thêm. Vì sao đây chưa phải ROI?

### Bài 16 — Kịch bản kết quả độc lập

Một pilot khác có effect +8 pp, nhưng reopen rate tăng vượt guardrail và complaint tăng. Có rollout không? Nêu quyết định và owner cần tham gia.

### Bài 17 — Kịch bản nguồn dữ liệu độc lập

Một pilot khác báo effect +12 pp, nhưng first-response timestamps thiếu ở treatment nhiều hơn control. Vì sao không dùng estimate? Đề xuất các bước xử lý.

### Bài 18 — Viết recommendation statement

Viết 4–6 câu cho ca baseline payment 65%, gồm hành động cụ thể, bằng chứng, hypothesis, accountable owner, action owner, timeline, KPI/target và guardrail. Không được khẳng định nguyên nhân đã biết.

### Bài 19 — Phân biệt deliverable và outcome

Một báo cáo nói “100% agent đã training và checklist đã phát hành, do đó pilot thành công”. Phân biệt deliverable, output, outcome và impact. Đề xuất cách đánh giá đúng.

### Bài 20 — Executive action memo

Viết memo **8–10 câu** cho Operations Lead: tóm tắt baseline, nhóm ưu tiên, đề xuất pilot, owner, timeline, primary KPI, guardrails, decision gate, giới hạn dữ liệu và điều kiện dừng. Dùng đúng dữ liệu giả định, không bịa chi phí hoặc kết quả pilot.

## 19. Đáp án và cách tự đối chiếu

<details>
<summary>Mở lời giải sau khi tự làm</summary>

**Bài 1 — Tách các lớp.**

- **Observation:** Payment có **195/300=65%** ticket được phản hồi đầu tiên trong 24h; thấp hơn booking change **320/400=80%** và general inquiry **245/300≈81,67%**.
- **Hypothesis:** routing, triage, chuyên môn, issue complexity, thời điểm hoặc capacity có thể liên quan đến chậm phản hồi.
- **Recommendation hiện có:** audit routing/staffing/timestamps, review sample case payment và thiết kế pilot triage/handoff có nhóm so sánh.
- **Dữ liệu cần trước tuyển thêm:** volume theo ca, staffing hours, ticket complexity/severity, handling time, queue age, overtime, cost, các queue bị ảnh hưởng và forecast nhu cầu.

Không thể từ 65% tự kết luận thiếu người; đó mới là một giả thuyết.

**Bài 2 — Tổng baseline.**

\[
\text{Eligible}=250\times4=\boxed{1.000},
\]

\[
\text{On time}=200+195+185+180=\boxed{760},
\]

\[
\text{Overdue}=50+55+65+70=\boxed{240}.
\]

\[
\text{SLA rate}=760/1.000=\boxed{76\%}.
\]

Kiểm: **760+240=1.000**.

**Bài 3 — Xu hướng tuần.**

- W1: **200/250=80%**.
- W2: **195/250=78%**.
- W3: **185/250=74%**.
- W4: **180/250=72%**.

Chênh W4−W1 = **72%−80%=−8 pp**. Thay đổi tương đối:

\[
\frac{72\%-80\%}{80\%}=\boxed{-10\%}.
\]

Đây là bốn điểm mô tả. Không có nhóm đối chứng hoặc dữ liệu staffing/issue mix/seasonality để xác định nguyên nhân.

**Bài 4 — Nhóm ưu tiên.**

- Payment: `195/300=\boxed{65\%}`.
- Booking change: `320/400=\boxed{80\%}`.
- General inquiry: `245/300≈\boxed{81,67\%}`.

Payment thấp nhất. Không suy ra payment có nhiều ticket nhất (booking change có **400**), cũng không thể kết luận agent xử lý kém; độ khó, severity, ca và routing có thể khác.

**Bài 5 — Channel.**

- App: `438/600=\boxed{73\%}`.
- Web: `322/400=\boxed{80,5\%}`.
- App−web: **−7,5 pp**.

Không có cross-tab channel×issue type. Chỉ biết marginal totals theo channel và issue; không biết trong 300 payment ticket có bao nhiêu app/web. Kết hợp hai bảng sẽ tạo dữ liệu chưa được cung cấp.

**Bài 6 — Metric contract.** Một định nghĩa đủ:

> First-response SLA 24h = số ticket duy nhất đủ điều kiện có first **human** response trong vòng 24 giờ kể từ created time, chia cho tất cả ticket đủ điều kiện có trọn 24 giờ quan sát tại cùng snapshot. Grain là ticket ID; loại auto-reply/bot, test/spam và duplicate theo rule đã khóa; created/response timestamps cùng timezone; source là canonical support events; denominator bằng 0 thì rate là không xác định; ticket chưa đủ 24h là immature/unknown và chờ maturity.

**Bài 7 — Target.** Baseline payment 65%. Tăng **+5 pp**:

\[
65\%+5\text{ pp}=\boxed{70\%}.
\]

Tăng tương đối 5%:

\[
65\%\times1{,}05=\boxed{68{,}25\%}.
\]

Hai target khác nhau: **70%** là +5 pp; **68,25%** là +5% tương đối. Phải ghi đúng đơn vị.

**Bài 8 — Owner.**

- Accountable/decision owner: **Operations Lead**.
- Action owner: **Support Supervisor**.
- KPI/analysis owner: **Data Analyst**.
- Source owner: **Data Steward**.
- Quality guardrail: **CX/QA**.
- Cost/capacity: **Finance/workforce planning**.

“Team Ops” quá rộng; không xác định ai phê duyệt, giao việc và chịu trách nhiệm khi deadline trễ hoặc guardrail fail.

**Bài 9 — RACI.** Một phương án:

| Deliverable | Ops Lead | Support Supervisor | Analyst | Data Steward | CX/QA | Finance |
|---|---|---|---|---|---|---|
| Metric contract | I | C | **A/R** | R | C | I |
| Phê duyệt pilot | **A** | C | C | C | C | C |
| Đào tạo agent | A | **R** | I | I | C | I |
| Final evaluation | **A** | C | **R** | R | C | C |

CX được tham vấn về reopen, CSAT, complaints và chất lượng; Finance được tham vấn khi tính giờ công, tooling, chi phí và giá trị. Mỗi deliverable chỉ có **một A**.

**Bài 10 — Timeline.**

Ví dụ: D0 Operations Lead duyệt charter; D1–D3 Analyst/Data Steward khóa metric và QA; D4–D5 Analyst/Supervisor chốt sample, design, roster và guardrails; D6–D7 Supervisor đào tạo và dry run; pilot theo duration/sample-size; sau ticket cuối chờ đủ 24h + ingestion; Analyst khóa final data và báo cáo; Operations Lead quyết trong 3 ngày làm việc sau final review. Nếu quality **FAIL ở D3**, dừng launch, Data Steward sửa source và chạy lại QA; không dùng timeline để ép chạy pilot bằng dữ liệu lỗi.

**Bài 11 — Phân loại metric.**

1. Issue type trong 5 phút: **leading/implementation indicator**.
2. First response ≤24h: **primary outcome**.
3. Reopen 7 ngày: **guardrail/quality outcome**.
4. Handoff checklist completion: **implementation indicator**.
5. Overtime hours: **capacity guardrail/cost measure**.
6. CSAT: **customer-experience guardrail/secondary outcome**.

Primary phù hợp câu hỏi là first human response ≤24h trên eligible mature tickets; các chỉ số khác giúp hiểu quy trình và bảo vệ chất lượng.

**Bài 12 — Unit randomization.** Nếu cùng agent dễ dùng chung hai workflow, có thể randomize theo **team-shift/ca** để giảm contamination. Cần đủ số cụm độc lập và phân tích cluster/ICC; ít cluster làm uncertainty lớn. Ticket-level randomization hợp lý khi routing tách biệt, agent không bị spillover và assignment/outcome độc lập đủ điều kiện.

**Bài 13 — Sample size.** 300 payment tickets trong 4 tuần tương đương 75/tuần; chia hai nhánh làm n mỗi arm thấp hơn. Chưa thể kết luận 2 tuần đủ vì chưa có power/precision. Cần ít nhất: baseline 65%; MDE +5 pp; alpha; power; assignment unit; cluster size/ICC nếu randomize theo ca; volume forecast; missingness/eligibility; maturity/ingestion delay; seasonality; guardrails và stopping plan.

**Bài 14 — Decision gate.** Ví dụ năm điều kiện:

1. Effect primary treatment−control đạt practical target +5 pp.
2. CI/inference đúng design có precision và lower bound theo tiêu chí đã định.
3. Sample-size và maturity đủ.
4. Data quality PASS, assignment và event logging audit được.
5. Guardrails không vượt biên, không có critical incident.
6. Economics/capacity được phê duyệt và có owner rollout.

Nếu point estimate +5 pp nhưng CI cắt 0, chưa gọi là thành công xác nhận; có thể tiếp tục theo plan, thu thêm dữ liệu hoặc dừng nếu giá trị thông tin thấp. Không rollout rộng chỉ dựa point estimate.

**Bài 15 — Scenario chi phí độc lập.**

\[
400\times0{,}05=\boxed{20\text{ ticket tăng thêm}}
\]

theo point estimate. Chi phí giờ công trên mỗi ticket:

\[
40/20=\boxed{2\text{ giờ/ticket}.
\]

Đây không phải ROI vì +5 pp và 400 là giả định, 40 giờ là giả định, chưa có giá trị kinh tế của SLA, margin, chi phí cơ hội và uncertainty của effect.

**Bài 16 — Guardrail fail.** Không rollout dù primary +8 pp. Operations Lead giữ quyết định, Support Supervisor dừng/điều chỉnh workflow, CX/QA điều tra reopen và complaint, Analyst xác định mức độ/chênh và Data Steward kiểm source. Nếu vượt stop threshold hoặc có harm, rollback theo policy.

**Bài 17 — Data quality fail.** Timestamp thiếu khác nhau theo arm có thể làm một nhánh bị tính trễ hoặc unknown nhiều hơn; estimate bị measurement bias. Dừng kết luận, khóa snapshot và source version; audit missingness, ingestion, event coverage, assignment và timestamp; sửa pipeline; định nghĩa cách xử lý missing trước khi rerun. Không tự impute thành on-time hoặc overdue.

**Bài 18 — Recommendation statement.** Ví dụ:

> “Baseline giả định cho thấy payment có first-response SLA **195/300=65%**, thấp hơn booking change và general inquiry. Chưa rõ nguyên nhân; cần audit routing, severity và staffing-by-shift trước khi kết luận thiếu năng lực. Đề xuất Operations Lead phê duyệt pilot triage/handoff có nhóm so sánh sau khi Data Steward xác nhận metric/source quality. Support Supervisor chịu trách nhiệm đào tạo và vận hành; Data Analyst chịu trách nhiệm metric contract, sample-size plan và final evaluation. Mục tiêu thực tiễn để thảo luận là effect treatment−control tối thiểu **+5 pp** trên first human response ≤24h, đồng thời giữ reopen, CSAT, backlog, overtime và critical incidents trong guardrails đã duyệt. Quyết định rollout chỉ được xem xét khi đủ sample/maturity, data quality PASS và chi phí được phê duyệt.”

**Bài 19 — Deliverable/output/outcome/impact.**

- Training và checklist phát hành: **deliverables**.
- Số ticket được triage đúng quy trình: **output**.
- SLA cải thiện theo cohort/nhóm so sánh: **outcome**.
- Trải nghiệm khách hàng tốt hơn hoặc chi phí phục vụ giảm: **impact**, cần đo bổ sung.

Muốn đánh giá đúng cần primary KPI, guardrails, baseline, comparison, quality/maturity và final review. Training 100% không tự chứng minh outcome.

**Bài 20 — Executive memo 9 câu.**

> “Trong bốn tuần baseline giả định, hệ thống ghi nhận **760/1.000=76%** ticket có phản hồi đầu tiên hợp lệ trong 24 giờ; tỷ lệ theo tuần giảm từ **80% xuống 72%**. Nhóm payment có **195/300=65%**, thấp nhất trong các issue type đã tổng hợp, trong khi app là **73%** và web **80,5%** ở bảng phân rã riêng. Các số liệu mô tả cho thấy cần ưu tiên kiểm tra payment routing và bàn giao ca, nhưng chưa xác định nguyên nhân. Đề xuất thử quy trình triage/handoff cho payment tickets với nhóm so sánh nếu vận hành cho phép, sau khi audit ticket grain, timestamps và maturity. Operations Lead là accountable owner; Support Supervisor vận hành, Data Analyst khóa KPI và Data Steward kiểm nguồn. Giai đoạn chuẩn bị dự kiến D1–D7, còn thời gian pilot phải theo sample-size calculation và volume thực tế. Primary KPI là first human response ≤24h trên eligible mature tickets, baseline payment 65% và target thực tiễn minh họa +5 pp so với control. Guardrails gồm reopen, CSAT, backlog, transfer, overtime và critical incidents; rollout chỉ được cân nhắc khi sample, CI, quality, cost và guardrails đạt decision gate đã duyệt. Nếu nguồn dữ liệu lỗi hoặc có critical harm, dừng/rollback và ghi quyết định; hiện chưa có staffing cost, economics hoặc pilot effect nên không kết luận tuyển thêm người hay triển khai toàn bộ.”

</details>

## Checklist trước khi bàn giao một khuyến nghị

### A. Bằng chứng và vấn đề

- [ ] Có câu hỏi kinh doanh và quyết định cần hỗ trợ.
- [ ] Đã tách observation, interpretation, hypothesis, recommendation và action.
- [ ] Bằng chứng có source, snapshot, grain, denominator và quality status.
- [ ] Không suy nguyên nhân chỉ từ chênh lệch quan sát.
- [ ] Có nêu giới hạn, dữ liệu chưa có và giả thuyết cạnh tranh.
- [ ] Đã đối soát số liệu theo các bảng/segment có cùng population.
- [ ] Không kết hợp hai marginal breakdown thành cross-tab chưa có.

### B. Owner và quyền quyết định

- [ ] Có một **accountable owner** cho quyết định cuối.
- [ ] Có action owner thực hiện và người thay thế khi vắng mặt.
- [ ] Owner có quyền, năng lực và thời gian tương ứng.
- [ ] Analyst/Data Steward/CX/Finance được gán đúng vai trò.
- [ ] Có decision owner phê duyệt scope, resources và stop/rollback.
- [ ] Có escalation path khi thiếu capacity, quality hoặc policy approval.

### C. KPI và mục tiêu

- [ ] Primary KPI có định nghĩa, numerator, denominator, grain và time basis.
- [ ] Baseline có kỳ đo, sample size và nguồn.
- [ ] Target ghi rõ **pp hay relative %** và có lý do nghiệp vụ.
- [ ] Có leading indicator, outcome, secondary metrics và guardrails.
- [ ] Ticket immature/missing không bị tự coi là fail hoặc success.
- [ ] Denominator 0 hiển thị không xác định.
- [ ] Guardrails có metric owner, baseline, threshold và stop rule.
- [ ] Không dùng một KPI SLA tổng để đánh giá cá nhân khi chưa xét fairness/complexity.

### D. Timeline và nguồn lực

- [ ] Timeline có ngày/mốc, deliverable và acceptance criteria.
- [ ] Dependencies data, staffing, training, access và approvals đã rõ.
- [ ] Sample size, power/precision và duration được tính trước.
- [ ] Có thời gian maturity/ingestion sau ticket cuối.
- [ ] Có cadence operational monitoring và final evaluation riêng.
- [ ] Có nguồn lực/giờ công/chi phí và chi phí cơ hội.
- [ ] Không cam kết pilot ngắn hơn khả năng đạt sample mà không nêu trade-off.

### E. Thiết kế đánh giá và rủi ro

- [ ] Có nhóm so sánh phù hợp hoặc ghi rõ giới hạn pre-post.
- [ ] Assignment unit phù hợp spillover; nếu cluster, phân tích cluster.
- [ ] Có analysis plan, missingness, stopping và multiple-testing policy.
- [ ] Có kiểm data quality, assignment, duplicate, timestamps và maturity.
- [ ] Có risk register với tín hiệu, owner, phòng ngừa và phương án.
- [ ] Stop conditions và rollback được phê duyệt trước.
- [ ] Không làm chậm hỗ trợ khẩn cấp để bảo toàn thử nghiệm.
- [ ] Có kiểm các queue/nhóm khác bị ảnh hưởng do điều chuyển nguồn lực.

### F. Decision gate và theo dõi sau hành động

- [ ] Có primary effect threshold và uncertainty criterion.
- [ ] Guardrails không vượt biên và không có critical incident.
- [ ] Data quality và sample/maturity PASS.
- [ ] Economics/capacity được review nếu quyết định cần.
- [ ] Có lựa chọn continue, adjust, extend, rollout hoặc stop.
- [ ] Có decision log ghi bằng chứng, owner, ngày và lý do.
- [ ] Phân biệt implementation complete với outcome achieved.
- [ ] Có follow-up 2/4 tuần hoặc cadence phù hợp sau rollout.
- [ ] Kết quả sau triển khai được đánh giá theo cùng metric definition.

### G. Đối soát ca dữ liệu học tập

- [ ] Baseline tổng **1.000 eligible, 760 on-time, 240 overdue**.
- [ ] SLA toàn kỳ **76%**.
- [ ] W1–W4 **80%, 78%, 74%, 72%**; W4−W1 **−8 pp** và **−10% tương đối**.
- [ ] Payment **195/300=65%**.
- [ ] Booking change **320/400=80%**.
- [ ] General inquiry **245/300≈81,67%**.
- [ ] App **438/600=73%**, web **322/400=80,5%**.
- [ ] Các bảng issue và channel là marginal breakdown riêng, không có cross-tab.
- [ ] Target payment 65% + 5 pp = **70%**.
- [ ] Scenario độc lập: 400 × 5 pp = **20 ticket** theo point estimate.
- [ ] Scenario 40 giờ / 20 ticket = **2 giờ/ticket**, không phải ROI.
- [ ] Toàn bộ số liệu, owner, threshold và timeline là **giả định học tập**.
- [ ] Bài đã hoàn tất viết Knowledge STEP 4; **chưa thực hiện Content QA STEP 6**.

## Ghi nhớ

**Một khuyến nghị có căn cứ không kết thúc ở câu “nên làm gì”; nó phải chỉ ra ai có quyền quyết, ai thực hiện, khi nào hoàn tất, đo bằng gì và điều kiện nào khiến ta tiếp tục, điều chỉnh hoặc dừng.** Trong ca học tập, bốn tuần ghi nhận **760/1.000=76%** ticket có phản hồi đầu tiên trong 24 giờ; nhóm payment chỉ **195/300=65%**, thấp hơn booking change **80%** và general inquiry **81,67%**. Dữ liệu đủ để ưu tiên **kiểm tra routing/triage và bàn giao ca của payment tickets**, nhưng chưa chứng minh nguyên nhân là thiếu nhân sự hoặc chất lượng agent. Đề xuất phù hợp là pilot có kiểm soát sau khi audit nguồn, với **Operations Lead** chịu trách nhiệm quyết định, **Support Supervisor** vận hành, **Data Analyst** khóa KPI/đánh giá và **Data Steward** bảo đảm dữ liệu. Primary KPI cần có **baseline, target theo điểm phần trăm, mẫu số, maturity và cadence**; guardrails phải bảo vệ reopen, CSAT, backlog, overtime và sự cố nghiêm trọng. Timeline cần mốc, deliverable, phụ thuộc và thời gian đủ mẫu; decision gate cần effect, uncertainty, quality, guardrails và economics. Nếu kết quả chưa đủ chính xác, dữ liệu lỗi hoặc có harm, câu trả lời đúng có thể là **thu thêm bằng chứng, sửa quy trình, tạm dừng hoặc rollback**. Trong **DATA_ANALYTICS**, chất lượng của một recommendation được thể hiện ở **khả năng bàn giao và kiểm chứng kết quả**, không phải mức độ tự tin của câu chữ.
