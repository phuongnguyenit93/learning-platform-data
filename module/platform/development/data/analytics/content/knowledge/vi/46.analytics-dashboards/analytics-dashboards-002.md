# Phân biệt dashboard điều hành, vận hành và khám phá

Một giám đốc hỏi: “Tỷ lệ xác nhận đơn trong hai tuần gần đây có đi đúng mục tiêu không, và có cần điều chỉnh ưu tiên sản phẩm?”. Một trưởng ca hỗ trợ lại hỏi: “Ngay bây giờ có ticket ưu tiên khẩn cấp nào chưa được phản hồi đúng hạn?”. Còn analyst hỏi: “Tỷ lệ xác nhận thay đổi do khu vực nào, do mix khách khác đi hay do một bước trong hành trình?”. Cả ba câu hỏi liên quan trải nghiệm khách hàng, nhưng **người dùng, nhịp ra quyết định, đơn vị dữ liệu, cách tương tác và chuẩn chất lượng của dashboard rất khác nhau**.

Bài **“Phân biệt dashboard điều hành, vận hành và khám phá”** thuộc chương **Dashboard phân tích** của học phần **DATA_ANALYTICS**. Phạm vi học phần: *Chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.* Trọng tâm bài là biết **thiết kế đúng loại dashboard cho một quyết định**, trước khi chọn biểu đồ, công cụ BI hoặc mô hình.

**Lưu ý về nguồn:** tất cả người dùng, phiên làm việc, đơn hàng, khu vực, hỗ trợ, thời gian, SLA và các con số trong bài là **tình huống hư cấu để học**, không phải chỉ tiêu, dữ liệu hay chính sách đang áp dụng của Rental App. Bài có hai bộ dữ liệu mô phỏng **khác grain và thời điểm chốt**: (1) bảng cohort booking starts theo **hai tuần**, (2) bảng **12 ticket** tại thời điểm **19/10/2026 12:00, Asia/Ho_Chi_Minh**. Chúng được dùng để học hai loại dashboard, **không được tự join hay suy một bộ giải thích bộ kia** khi thiếu liên kết và thiết kế phân tích hợp lệ.

Nguyên tắc xuyên suốt: **mục tiêu → người xem → quyết định → metric contract → độ tươi và grain → ngữ cảnh → cách tương tác → hành động**. Một dashboard đẹp nhưng không ai biết phải làm gì với nó chưa hoàn thành chức năng hỗ trợ quyết định. Một bảng gần thời gian thực nhưng chưa rõ mẫu số có thể gây phản ứng sai nhanh hơn. Một bảng khám phá với hàng chục bộ lọc không thể thay báo cáo điều hành có định nghĩa nhất quán.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **dashboard điều hành** (executive/strategic), **dashboard vận hành** (operational) và **dashboard khám phá** (exploratory/analytical) bằng **quyết định được hỗ trợ**, không chỉ bằng hình thức biểu đồ.
2. Xác định người dùng chính, quyền ra quyết định, tần suất xem, horizon hành động và mức chi tiết cần thiết.
3. Lập **user–question–metric–action matrix** để xác định loại dashboard phù hợp.
4. Phân biệt KPI chiến lược, chỉ số sức khỏe quy trình, tín hiệu cảnh báo và chỉ số diagnostic.
5. Định nghĩa **grain và mẫu số**: session, booking start cohort, confirmed booking, ticket, user và thời điểm chụp trạng thái.
6. Chọn metric có semantics ổn định, tránh nhầm **tổng tỷ lệ** với **trung bình tỷ lệ của từng nhóm**.
7. Tính và diễn giải một **confirmation-within-24h rate** theo tuần từ bảng synthetic.
8. Giải thích sự khác nhau giữa **giảm phần trăm tương đối** và **giảm điểm phần trăm**.
9. Thiết kế một trang điều hành hiển thị mục tiêu, xu hướng, phân rã trách nhiệm và khuyến nghị có căn cứ.
10. Thiết kế dashboard vận hành theo **as-of time, data latency, trạng thái queue, SLA và runbook**.
11. Phân biệt ticket **đang quá hạn chưa phản hồi** với ticket **đã phản hồi trễ** hoặc **chưa đến hạn**.
12. Tránh dùng tỷ lệ SLA từ snapshot đang censored như một KPI chất lượng toàn kỳ đã đóng.
13. Viết drill-down khám phá từ metric tổng sang **khu vực/cohort/loại khách/kênh** mà không tự suy nhân quả.
14. Biết khi nào dùng KPI card, line chart, bar chart, distribution, heatmap, table có điều kiện và biểu đồ funnel.
15. Xác định độ tươi dữ liệu cần theo quyết định; phân biệt **event time**, **processing time**, **as-of** và **last refreshed**.
16. Tách semantic layer được chứng thực khỏi bảng khám phá tạm thời, kiểm lineage và metric version.
17. Kiểm các lỗi data quality, backfill, duplicate, timezone, incomplete period, RLS và quyền truy cập.
18. Dùng SQL/Python/pandas để tái lập số liệu minh họa, kiểm tỷ lệ và tạo báo cáo theo role.
19. Thiết kế guardrails tránh gây hiểu nhầm bởi chỉ số nhỏ, selection bias, seasonality và multiple comparisons.
20. Quy định ownership, escalation, alert fatigue, notification thresholds và hậu kiểm incident.
21. Đánh giá dashboard theo **tính chính xác, dễ hiểu, có hành động, độ tươi, accessibility và adoption**.
22. Viết một decision brief nêu rõ **điều đã biết, điều chưa biết, quyết định có thể đưa ra và bước kiểm tiếp**.
23. Hoàn thành bài tập, đáp án riêng và checklist thực hành.

## 2. Ba loại dashboard là ba hợp đồng ra quyết định

Dashboard không được định nghĩa chỉ bởi việc “có các biểu đồ trong một trang”. Định nghĩa hữu ích hơn là **một giao diện theo dõi hoặc kiểm tra tập hợp metric có ngữ cảnh để hỗ trợ một loại quyết định có chủ sở hữu**.

| Loại | Câu hỏi gốc | Người xem chính | Quyết định |
|---|---|---|---|
| **Điều hành** | Chúng ta có đi đúng mục tiêu không? | Ban điều hành, trưởng bộ phận, owner chương trình | Phân bổ ưu tiên, nguồn lực, thay đổi kế hoạch |
| **Vận hành** | Hiện có điều gì cần xử lý ngay? | Trực ca, support lead, operations/on-call | Triage, điều phối, gỡ nghẽn, escalation |
| **Khám phá** | Vì sao metric đổi, giả thuyết nào đáng kiểm? | Analyst, product manager, data scientist | Điều tra, phân tích phân nhóm, thiết kế phép kiểm |

Ba loại này có thể cùng dùng một **metric contract đã được xác minh**, nhưng không vì thế phải cùng layout, refresh cadence hoặc quyền truy cập chi tiết.

### 2.1. Phân biệt bằng câu hỏi phản thực tế

Hãy hỏi: “**Nếu người xem thấy một ô màu đỏ, họ phải làm gì trước?**”

- Nếu là lãnh đạo: xem xu hướng, mục tiêu và đề nghị **đổi ưu tiên/chủ trì review** → thiên về **điều hành**.
- Nếu là trực ca: mở **ticket cụ thể, nhận việc, báo escalation** → **vận hành**.
- Nếu là analyst: mở **cohort/segment/metric definition, đối chiếu nguồn và đặt giả thuyết** → **khám phá**.

Không có một hành động rõ → dashboard có thể chỉ là **trang hiển thị** hoặc nhu cầu chưa được xác định đủ.

### 2.2. Cùng biểu đồ, chức năng khác

Một line chart tỷ lệ xác nhận đơn theo ngày:

- Trên dashboard điều hành: dùng xu hướng **4–12 tuần**, target, maturity flag và bình luận tổng quan.
- Trên dashboard vận hành: không đủ để biết **ticket nào phải xử lý ngay**; cần queue, trạng thái, thời điểm và action owner.
- Trên dashboard khám phá: cho phép đổi cohort definition, tách vùng/kênh, xem phân phối và truy ngược numerator/denominator.

Hình vẽ là **phương tiện**, không phải tiêu chí phân loại chính.

## 3. Dashboard điều hành: quản trị hướng đi

Dashboard điều hành thường trả lời các câu hỏi:

- Mục tiêu quý/năm có đang ở mức kỳ vọng không?
- Chỉ số nào **vật chất** với doanh nghiệp đã cải thiện hoặc suy giảm?
- Diễn biến có vượt mức biến động tự nhiên hay do đổi dữ liệu?
- Trọng tâm đầu tư/nguồn lực ở đâu?
- Những rủi ro nào cần một quyết định quản lý thay vì ticket-level action?
- Owner nào phải cập nhật kế hoạch và đến ngày nào?

### 3.1. Thành phần nên có

Một trang điều hành thường gồm:

1. **KPI headline** có metric definition, thời kỳ và target.
2. **Trend** theo kỳ đã đủ điều kiện, không chỉ số hôm nay.
3. **Delta** với kỳ trước/target, có phân biệt điểm phần trăm và thay đổi tương đối.
4. **Breakdown cấp quản lý** theo đơn vị phụ trách, không lộ dữ liệu từng cá nhân.
5. **Guardrails** liên quan an toàn, chất lượng và chi phí.
6. **Interpretation**: lý do hoặc giả thuyết có ghi mức tin cậy.
7. **Decision owner** và next action/ETA.
8. **Freshness/as-of** và nguồn/snapshot version.

### 3.2. Tối giản có chủ đích

Không nhất thiết mọi lãnh đạo đều cần cùng 12 thẻ KPI. Một trang quá nhiều số có thể làm mất hierarchy. Gợi ý sắp xếp theo **north-star/value outcome → guardrails → drivers**. Dùng biểu đồ xu hướng phù hợp, phần cắt giảm có lý do và không để visual đẹp thay thế metric có quyết định.

### 3.3. Tần suất và ngưỡng

Đối với quyết định đổi ưu tiên quý, xem **hàng tuần/tháng theo cohort đã chín** thường hữu ích hơn làm mới mỗi vài giây. Nếu metric tuần cần 24 giờ để chốt conversion, dashboard phải **chờ đủ kỳ** chứ không dùng số hôm nay chưa mature. Alert điều hành là **decision review trigger**, không nhất thiết là cảnh báo tức thời.

### 3.4. Bẫy điều hành

- Dùng **GMV tăng** mà bỏ qua margin, refunds hoặc quality.
- Dùng “% giảm” nhưng không ghi baseline hoặc denominator.
- So tháng có 31 ngày với tháng có 28 ngày bằng raw count.
- Gắn **trạng thái xanh** chỉ vì target đạt ở một phân khúc, trong khi safety guardrail vi phạm.
- Chỉ hiển thị tổng mà giấu một vùng có sự cố lớn.
- Diễn giải trước–sau thô như hiệu quả can thiệp.
- Dùng dữ liệu chưa được kiểm, chưa đủ maturity hoặc định nghĩa KPI đổi giữa kỳ.

## 4. Dashboard vận hành: quyết định trong dòng công việc

Dashboard vận hành trả lời:

- **Đang tồn tại ticket/đơn hàng/đối tác nào cần chú ý?**
- Có **P0 chưa phản hồi**, đơn sắp vi phạm cam kết, backlog tăng hay lỗi hệ thống?
- Ai nhận việc, bước tiếp theo là gì và deadline nào?
- Cảnh báo có đang **thực sự còn hiệu lực** hay chỉ do dữ liệu cũ?
- Khi xử lý xong, hệ thống có ghi nhận và đóng vòng phản hồi không?

### 4.1. Thành phần nên có

1. **Current queue / exceptions** theo ID và độ ưu tiên.
2. **Age / time to breach / overdue by** với time convention.
3. **Owner / assignment / escalation contact**.
4. **Near-real-time freshness**: last event, last successful pipeline run, data lag.
5. **Action link** tới hệ thống xử lý có kiểm quyền.
6. **Acknowledged/owned state** để tránh nhiều người thao tác trùng.
7. **Retry/backoff và dedup alerts** để tránh spam.
8. **Runbook** khi nguồn dữ liệu ngừng cập nhật.
9. **History** để đánh giá SLA trên tập đã đủ theo dõi.
10. **Manual fallback** khi dashboard không thể tin cậy.

### 4.2. Ngưỡng phải bám chính sách, không chỉ chọn màu

Ví dụ bài học đặt **first-response SLA giả định 24/7**: P0=15 phút, P1=60 phút, P2=240 phút kể từ ticket được tạo. Đây **không phải cam kết dịch vụ hoặc chính sách nội bộ thật**.

- **Overdue unanswered:** hiện chưa có first response và elapsed minutes đã **vượt** giới hạn.
- **Late responded:** đã có first response, nhưng thời gian tới first response **vượt** SLA.
- **Open backlog:** ticket chưa resolved, bao gồm cả ticket đã được phản hồi.
- **Priority:** do rule/triage được phê duyệt; không tự suy từ một từ khóa.

Một ticket **open nhưng đã phản hồi đúng hạn** không thuộc queue **chưa phản hồi**; nếu hiển thị chung làm “SLA breach”, có thể tạo cảnh báo giả.

### 4.3. Giao diện thực thi, không phải biểu đồ thuần túy

Một bảng 10 ticket có owner, priority, due time và đường dẫn xử lý có thể tốt hơn biểu đồ donut hoành tráng. Người trực ca quan tâm **ticket nào trước**, không chỉ tổng số đỏ. Chỉ cho phép thao tác cập nhật/đóng ticket trong hệ thống được phân quyền; dashboard không được tự suy “resolved” từ việc dòng đã biến mất.

## 5. Dashboard khám phá: tìm lý do và tạo giả thuyết

Dashboard khám phá dành cho những câu hỏi chưa có một nhánh hành động duy nhất:

- Tỷ lệ xác nhận giảm ở khu vực nào?
- Có bao nhiêu booking starts trong mẫu số từng nhóm?
- Xu hướng vẫn tồn tại nếu giữ nguyên channel mix, device và thời điểm?
- Người mới và người quay lại có cùng hành vi không?
- Lệch dữ liệu, duplicate event, attribution hoặc cohort maturity có gây giảm giả không?
- Nếu nghi ngờ một thay đổi sản phẩm, cần thiết kế kiểm định hay thử nghiệm nào?

### 5.1. Nên có

- Bộ lọc **theo cùng semantic contract**: thời gian, vùng, platform, cohort, source, segment hợp lệ.
- Drill-down từ overview → subgroup → session/booking sample **đã kiểm quyền**, không phơi bày dữ liệu nhạy cảm.
- Xem **numerator/denominator** cùng tỷ lệ.
- Distribution, scatter, cohort/funnel và uncertainty khi cần.
- Khả năng ghi lại **saved view, filter state, metric version, snapshot**.
- Cảnh báo **small n, missingness, incomplete period, selection bias**.
- Một đường **export insight sang decision brief** thay vì để mãi ở exploratory mode.

### 5.2. Tự do phân tích nhưng không tự do định nghĩa lại KPI

Có thể khám phá một metric thử nghiệm trong notebook, nhưng nếu muốn đưa thành KPI điều hành, cần:

1. Định nghĩa grain và metric contract.
2. Đối soát nguồn, coverage và mẫu số.
3. Xem relevance, bias, reliability và quyền truy cập.
4. Review theo owner.
5. Đưa vào semantic layer/version.
6. Kiểm so sánh với lịch sử và cách rollout.
7. Thiết kế trải nghiệm cho người không trực tiếp viết truy vấn.

Một workbook ad hoc **không trở thành nguồn sự thật chỉ vì có nhiều chart**.

## 6. Ma trận phân biệt ba loại dashboard

| Chiều so sánh | Điều hành | Vận hành | Khám phá |
|---|---|---|---|
| **Người dùng chính** | Lãnh đạo/department owner | Operator, on-call, trưởng ca | Analyst, PM, researcher |
| **Câu hỏi** | “Có đúng mục tiêu?” | “Xử lý gì ngay?” | “Vì sao/còn cách nhìn nào?” |
| **Quyết định** | Nguồn lực/ưu tiên | Ticket/incident/routing | Giả thuyết/điều tra |
| **Horizon** | Tuần–quý | Phút–giờ, đôi khi ngày | Linh hoạt theo giả thuyết |
| **Độ tươi** | Theo kỳ đủ maturity | Càng sát hiện tại càng cần biết lag | Snapshot ổn định để tái lập |
| **Grain hiển thị** | KPI tổng, vùng, chương trình | Entity/ticket/queue hiện tại | Đủ để slice/drill |
| **Số lượng metric** | Ít, đã duyệt | Ít chỉ số actionable và queue | Có thể nhiều, theo câu hỏi |
| **Tương tác** | Xem trend, drill vừa đủ | Acknowledge, assign, escalate | Filter, cohort, compare, export |
| **Alert** | Review trigger có owner | Threshold/event triage có runbook | Diagnostic flag, data caveats |
| **Ngữ cảnh** | Target, prior, risk, narrative | Due time, owner, last update | Definitions, distributions, denominator |
| **Tính ổn định** | Contract cao, publish có phê duyệt | Rule chặt, real-time tested | Tự do giả thuyết nhưng traceable |
| **Rủi ro lớn** | Hướng sai chiến lược | Phản ứng chậm/sai và alert fatigue | P-hacking, data snooping, diễn giải sai |
| **Đầu ra** | Quyết định/đổi ưu tiên | Xử lý/đóng incident | Giả thuyết, phân tích, đề xuất kiểm tiếp |
| **Quyền truy cập** | Tổng hợp/least privilege | Entity theo role cần xử lý | Chi tiết theo authorization và audit |

**Không phải cứ số giờ thực = vận hành, số ngày = điều hành.** Một hệ thống kho có thể cần daily ops queue; một giám đốc xử lý sự cố P0 sẽ dùng operational view. Loại dashboard xác định theo **quyết định và workflow**, rồi mới chọn cadence.

## 7. Dashboard, báo cáo định kỳ và notebook khác nhau ra sao?

- **Dashboard:** giao diện sử dụng lặp lại, có semantic/refresh/ownership, phục vụ quyết định trong nhịp công việc.
- **Báo cáo phân tích:** tài liệu giải thích một câu hỏi cụ thể, có phương pháp, giới hạn, bằng chứng và khuyến nghị; có thể là ảnh chụp tại một thời điểm.
- **Notebook:** nơi chuẩn bị dữ liệu, thử giả thuyết, kiểm code, phát triển mô hình; không tự có quyền phân phối metric công khai.
- **Alert/runbook:** điều kiện chuyển từ tín hiệu thành hành động, có triage/escalation/dedup; thường đi kèm operational dashboard.
- **Decision log:** bản ghi ai chọn phương án nào, vì sao, input version và trigger xem lại; dashboard không thay trách nhiệm quyết định.

Một screenshot báo cáo có thể được đặt trên trang điều hành, nhưng nếu không có **định nghĩa, độ tươi và owner**, người xem sẽ không biết nên dùng để ra quyết định khi nào. Ngược lại, một bảng exploratory được làm mới hàng giờ vẫn không tự thành operational nếu không có action workflow.

### 7.1. Câu hỏi nên dừng ở một báo cáo hơn là làm dashboard

Không phải câu hỏi nào cũng đáng xây dashboard. Nếu một vấn đề xuất hiện một lần, cần phân tích causal sâu và người đọc chỉ dùng kết quả một lần, **memo/report** có thể phù hợp hơn. Dashboard chỉ đáng đầu tư khi câu hỏi **tái diễn, có người sở hữu quyết định và cập nhật số liệu làm thay đổi hành động**.

## 8. Metric contract: một KPI không chỉ là một nhãn

Ví dụ “tỷ lệ xác nhận” phải được mô tả bằng các trường:

| Thành phần | Ví dụ contract hư cấu |
|---|---|
| Metric code | `booking_confirmed_24h_rate_v1` |
| Business question | Tỷ lệ booking starts được xác nhận trong 24h |
| Numerator | Số `booking_id` hợp lệ bắt đầu trong cohort, có first confirmed event trong vòng 24h |
| Denominator | Số `booking_id` start hợp lệ trong cùng cohort |
| Grain | Một booking start duy nhất, không đếm mỗi event row |
| Cohort time | `booking_started_at` theo Asia/Ho_Chi_Minh |
| Confirm window | 24 giờ kể từ start, không phải “trong cùng ngày lịch” |
| Maturity | Chỉ báo cohorts đã có đủ 24 giờ theo dõi và ETL watermark |
| Status contract | Cần quy định restart/reopen/cancel/refund và final status |
| Filters | Region theo booking-start event, có kiểm quyền; channel nếu được phép |
| Version/owner | Business+Data owner, semantic version, review log |
| Freshness | Dashboard điều hành đọc snapshot đã chốt; operational không dùng metric này để dispatch ticket |
| Caveat | Không phải tỷ lệ người dùng hay số booking completed |

### 8.1. Không trộn metric vì tên gọi giống nhau

Ba công thức khác nhau:

\[
\text{Start rate}
=\frac{\#\text{booking starts}}
{\#\text{eligible sessions}},
\]

\[
\text{Confirmation rate}_{24h}
=\frac{\#\text{starts được confirmed trong 24h}}
{\#\text{booking starts}},
\]

\[
\text{Confirmed per eligible session}
=\frac{\#\text{starts được confirmed trong 24h}}
{\#\text{eligible sessions}}.
\]

Với những assumptions về nested events, metric thứ ba bằng tích của hai rate đầu **nếu cùng unit/window/cohort logic**; trong data thật cần kiểm một session có thể tạo nhiều booking starts, one-to-many mappings và cross-channel attribution. Nếu denominator là eligible **sessions** thì confirmed/session có thể lớn hơn 100% khi một session tạo nhiều booking; không tự gọi là conversion probability per user. Bài chỉ chọn số giả định có nesting đơn giản để minh họa.

### 8.2. Quy tắc NULL, zero và không xác định

- Denominator=0 ⇒ rate **không xác định (NULL/NaN)**, không tự điền 0%.
- Missing numerator do pipeline fail ≠ numerator thực sự bằng 0.
- “Không có ticket P0” đúng khi source cập nhật và coverage đạt; nếu source down thì trạng thái phải là **unknown/stale**.
- Không có user trong subgroup không phải “performance tuyệt vời” hoặc “thất bại”.
- Kỳ chưa đủ maturation cần ẩn hoặc đánh dấu **partial**, không nối thẳng xu hướng.

## 9. Case điều hành: hai tuần cohort, hai khu vực

Bảng nguồn **hư cấu** theo **một hàng trên mỗi (tuần bắt đầu thứ Hai, khu vực)**. Đơn vị là **eligible sessions**, **booking starts**, **starts confirmed within 24h**. Các cohort thuộc:

- Tuần W1: **05–11/10/2026**.
- Tuần W2: **12–18/10/2026**.
- Timezone: **Asia/Ho_Chi_Minh**.
- Số liệu đã được dựng như **cohorts đủ 24h và ETL chốt tại 21/10/2026 09:00 +07:00**; không có backfill trong mini-case.
- Khu vực **Bắc/Nam** là nhãn vùng hư cấu, không dùng để nói về người dùng thực.

| Cohort week | Khu vực | Eligible sessions | Booking starts | Confirmed ≤24h |
|---|---|---:|---:|---:|
| **05/10** | Bắc | **1.000** | **240** | **180** |
| **05/10** | Nam | **800** | **160** | **120** |
| **12/10** | Bắc | **1.200** | **300** | **225** |
| **12/10** | Nam | **900** | **180** | **126** |

Cả bốn dòng thỏa:

\[
0\le\mathrm{confirmed}_{24h}
\le\mathrm{booking\ starts}
\le\mathrm{eligible\ sessions}.
\]

**Đây là một giản lược didactic**, không phải quy luật luôn đúng cho dữ liệu thực: một eligible session có thể tạo nhiều starts, nên muốn kiểm inequality thứ hai như business rule phải đảm bảo session-to-start mapping tối đa một hoặc dùng một đối tượng/định nghĩa phù hợp. Với bảng bài tập, các con số cố ý thỏa inequality để học viên có thể phát hiện lỗi dữ liệu.

### 9.1. Bảng dùng cho điều hành phải có ai sở hữu metric

Khi một card hiển thị “Confirmation 73,13%”, nó phải ghi:

- **73,13% của booking starts**, không phải users.
- Cohort **tuần 12–18/10**, confirmed trong **24h kể từ start**.
- Số **351 confirmed / 480 starts**.
- Snapshot **21/10/2026 09:00 +07**, đã đủ maturity.
- Metric version `booking_confirmed_24h_rate_v1`.
- Owner nghiệp vụ và data steward.
- Target chỉ được đặt theo mục tiêu được phê duyệt; trong bài, ví dụ **target 74% là giả định**, không phải KPI thật.

## 10. Tính tỷ lệ xác nhận đúng từ tổng tử số và mẫu số

### 10.1. Tuần 05/10

\[
Starts_{\mathrm{W1}}=240+160=\boxed{400},
\]

\[
Confirmed_{\mathrm{W1}}=180+120=\boxed{300}.
\]

\[
Rate_{\mathrm{W1}}=\frac{300}{400}
=\boxed{75,00\%}.
\]

Eligible sessions W1 \(=1000+800=\boxed{1800}\).

### 10.2. Tuần 12/10

\[
Starts_{\mathrm{W2}}=300+180=\boxed{480},
\]

\[
Confirmed_{\mathrm{W2}}=225+126=\boxed{351}.
\]

\[
Rate_{\mathrm{W2}}=\frac{351}{480}
=\boxed{73,125\%}\approx\boxed{73,13\%}.
\]

Eligible sessions W2 \(=1200+900=\boxed{2100}\).

### 10.3. Thay đổi theo điểm phần trăm và tương đối

Thay đổi tuyệt đối tính theo **điểm phần trăm (percentage points, pp)**:

\[
\Delta_{\mathrm{pp}}
=73,125\%-75,00\%
=\boxed{-1,875\text{ pp}}.
\]

Thay đổi tương đối so với W1:

\[
\Delta_{\mathrm{relative}}
=\frac{0,73125-0,75}{0,75}
=\boxed{-2,50\%}.
\]

**Không viết “giảm 1,875%”** khi ý định là giảm **1,875 điểm phần trăm**. Dùng hai cách diễn đạt đúng và có thể kèm cả hai khi đối tượng đọc cần.

### 10.4. Theo vùng

| Khu vực | W1 confirmed/starts | W1 rate | W2 confirmed/starts | W2 rate | Δ (pp) |
|---|---:|---:|---:|---:|---:|
| **Bắc** | 180/240 | **75%** | 225/300 | **75%** | **0 pp** |
| **Nam** | 120/160 | **75%** | 126/180 | **70%** | **−5 pp** |
| **Tổng đúng mẫu số** | 300/400 | **75%** | 351/480 | **73,125%** | **−1,875 pp** |

Mục tiêu dashboard điều hành là nhìn thấy **tổng có xu hướng giảm** và xác định **phần cần điều tra**, không tự kết luận vùng Nam gây giảm vì một chính sách nào đó. Tỷ lệ vùng Nam giảm có thể do channel mix, đo lường, đặc điểm booking, ngẫu nhiên hoặc tác động sản phẩm; chưa có identification.

### 10.5. Không lấy trung bình không trọng số giữa các tỷ lệ vùng

Ở W2:

\[
\frac{75\%+70\%}{2}=\boxed{72,5\%}
\]

**không bằng** tỷ lệ tổng đúng:

\[
\frac{225+126}{300+180}
=\boxed{73,125\%}.
\]

Công thức đúng:

\[
r_{\mathrm{total}}
=\frac{\sum_g N_g}{\sum_g D_g}
=\sum_g\frac{D_g}{\sum_hD_h}r_g.
\]

Trọng số là **số booking starts** của mỗi vùng, không phải số vùng hay eligible sessions. W2 Bắc có 300/480=**62,5%** starts; Nam 180/480=**37,5%**. Vì vậy 0,625×75%+0,375×70%=73,125%.

### 10.6. Một KPI thứ hai không được đọc nhầm

Start rate W1:

\[
400/1800\approx\boxed{22,22\%}.
\]

Start rate W2:

\[
480/2100\approx\boxed{22,86\%}.
\]

Confirmed per eligible session W1: \(300/1800=\boxed{16,67\%}\).

Confirmed per eligible session W2: \(351/2100\approx\boxed{16,71\%}\).

Tức **tỷ lệ xác nhận trên starts giảm**, nhưng **confirmed per eligible sessions gần như đi ngang hoặc nhích lên** vì start rate tăng. Từ đây có thể đặt câu hỏi về hành trình, nhưng không thể nói toàn bộ chuyển đổi sản phẩm giảm nếu chưa xác định KPI quan trọng nhất.

## 11. Trang điều hành mẫu: trình bày cho quyết định, không cho sự tò mò

Giả sử owner đã thống nhất **target confirmation-within-24h =74%** (mốc hoàn toàn hư cấu), một card W2 có thể là:

~~~text
KỲ CHỐT: Tuần 12–18/10/2026        SNAPSHOT: 21/10 09:00 +07
CONFIRMED WITHIN 24H / BOOKING STARTS
73,13%   (351 / 480)        TARGET GIẢ ĐỊNH: 74,00%
vs tuần trước: -1,875 điểm phần trăm
PHÂN RÃ: Bắc 75,00% (225/300); Nam 70,00% (126/180)
CẦN REVIEW: kiểm denominator, mix và data quality vùng Nam
OWNER: Product Analytics + phụ trách vùng; ACTION: lên lịch đối soát
~~~

**Đừng tô đỏ chỉ dựa trên chênh 73,13% và target 74% mà bỏ qua độ bất định.** Target là ngưỡng quản trị, không phải kiểm định thống kê; quyết định escalations nên xét mức biến động dự kiến, effect size, số mẫu, cost và guardrails.

### 11.1. Progressive disclosure

Một trang điều hành có thể có:

1. Header: kỳ, as-of, data status.
2. 2–4 metric cards trọng tâm với numerator/denominator.
3. Trend nhiều tuần, target/reference và chú thích biến động.
4. Một breakdown lớn nhất theo vùng/sản phẩm/kênh.
5. Khối “cần quyết định/owner/điều chưa biết”.
6. Link tới workspace khám phá với filter state đã khóa.

Không đặt bảng **12 ticket thô** vào trang điều hành chính trừ khi có một sự cố cần governance; đó là nội dung vận hành hoặc escalation phụ.

### 11.2. Nếu giám đốc hỏi “Có nên thay chính sách không?”

Bảng ở mục 10 chỉ có **hai tuần và hai vùng**; nó chưa đủ để đưa ra kết luận nhân quả hoặc chi phí–lợi ích của thay đổi chính sách. Một câu trả lời có căn cứ:

> “Tỷ lệ xác nhận within24h giảm 1,875 điểm phần trăm trên starts; vùng Nam giảm 5 điểm, vùng Bắc không đổi trong bảng mô phỏng. Cần kiểm coverage, segmentation và uncertainty; nếu có nghi ngờ từ thay đổi sản phẩm, hãy thiết kế phép đánh giá phù hợp trước khi rollout.”

## 12. Case vận hành: 12 ticket hỗ trợ ở một thời điểm

Bộ dữ liệu **độc lập với bảng cohort tuần**. Snapshot quy ước:

- **Thời điểm quan sát:** **19/10/2026 12:00 +07:00**.
- **Timezone:** Asia/Ho_Chi_Minh.
- **SLA first response giả định, tính phút đồng hồ 24/7:** P0=**15**, P1=**60**, P2=**240**.
- **Status:** `open` là chưa resolved; `resolved` đã xử lý xong.
- **First response:** thời điểm gửi phản hồi đầu tiên hợp lệ cho khách, không phải internal note/bot acknowledgement nếu quy tắc thực tế loại trừ.
- Ticket đã phản hồi nhưng vẫn open **không** còn thuộc nhóm “chưa có first response”.
- **Mỗi ID trong bảng là một ticket duy nhất**, không phải message logs.
- Chúng không phản ánh quy mô/hiệu suất hỗ trợ thật và không kết nối với bốn dòng booking cohorts.

| Ticket | Vùng | Priority | Created (+07) | First response (+07) | Status as-of |
|---|---|---|---|---|---|
| K01 | Bắc | **P0** | 19/10 11:20 | — | **open** |
| K02 | Nam | P1 | 19/10 10:30 | — | open |
| K03 | Bắc | P2 | 19/10 07:30 | — | open |
| K04 | Nam | P2 | 19/10 09:00 | — | open |
| K05 | Bắc | P1 | 19/10 11:45 | — | open |
| K06 | Nam | P0 | 19/10 11:50 | 19/10 11:58 | open |
| K07 | Bắc | P2 | 19/10 06:30 | 19/10 09:45 | resolved |
| K08 | Nam | P1 | 19/10 08:00 | 19/10 09:30 | resolved |
| K09 | Bắc | P1 | 19/10 11:10 | 19/10 11:50 | open |
| K10 | Nam | P2 | 19/10 06:00 | 19/10 11:00 | open |
| K11 | Bắc | P2 | **18/10 16:00** | **18/10 16:30** | resolved |
| K12 | Nam | P1 | 19/10 11:10 | 19/10 11:50 | resolved |

Dấu **—** nghĩa chưa có first response được ghi nhận **tại snapshot**; không có nghĩa ticket đã bị bỏ qua vĩnh viễn. Mẫu có cả K11 từ ngày trước, nên không được gọi toàn bộ 12 ticket là **tất cả ticket tạo trong ngày 19/10**.

## 13. Chỉ số vận hành từ 12 tickets: backlog khác SLA

### 13.1. Đếm queue theo trạng thái

Tại snapshot:

- **Open backlog = 8** tickets: **K01, K02, K03, K04, K05, K06, K09, K10**.
- **Resolved = 4** tickets: **K07, K08, K11, K12**.
- **Open và chưa có first response = 5**: **K01–K05**.
- **Open nhưng đã có first response = 3**: **K06, K09, K10**.
- **Đã có first response (bất kể còn open hay resolved) = 7**: K06–K12, không gồm các K01–K05.
- Trong **7 tickets đã phản hồi**, **5** phản hồi đúng ngưỡng giả định, **2** phản hồi trễ.

**Không viết “5/12 ticket đạt SLA”** từ tập đã phản hồi: năm ticket chưa có phản hồi còn bị *censoring* — một số chưa đến hạn, một số đã quá hạn. Nếu muốn KPI SLA theo cohort đã chốt, phải định nghĩa ticket cohort, thời gian đủ theo dõi, quy tắc first response hợp lệ và phương pháp xử lý còn chờ.

### 13.2. Bảng độ trễ first response

| Ticket | Priority | Ngưỡng (phút) | Từ created đến first response | Kết luận với first response |
|---|---|---:|---:|---|
| K06 | P0 | 15 | **8** | Đúng hạn |
| K07 | P2 | 240 | **195** | Đúng hạn |
| K08 | P1 | 60 | **90** | **Trễ 30** |
| K09 | P1 | 60 | **40** | Đúng hạn |
| K10 | P2 | 240 | **300** | **Trễ 60** |
| K11 | P2 | 240 | **30** | Đúng hạn |
| K12 | P1 | 60 | **40** | Đúng hạn |

Trong ví dụ, **đúng tại ngưỡng** được coi là **đúng hạn**: late khi `response_minutes > sla_minutes`. Nếu tổ chức dùng quy ước >= hoặc business-hours timer, phải thay contract và reprocess lịch sử.

### 13.3. Unanswered overdue là tín hiệu xử lý ngay

Với ticket **chưa first response**:

\[
\mathrm{elapsed}
=\mathrm{as\_of}-\mathrm{created\_at}
\quad(\text{phút}).
\]

\[
\mathrm{overdue\_by}
=\max(0,\mathrm{elapsed}-\mathrm{SLA}).
\]

| Ticket | Priority | Elapsed tại 12:00 | SLA | Overdue by | Hành động |
|---|---|---:|---:|---:|---|
| **K01** | **P0** | 40 | 15 | **25 phút** | **Escalate/triage trước** |
| **K02** | P1 | 90 | 60 | **30 phút** | Assign, liên hệ owner |
| **K03** | P2 | 270 | 240 | **30 phút** | Kiểm queue/nguồn lực |
| K04 | P2 | 180 | 240 | 0 | **Còn 60 phút** trước ngưỡng |
| K05 | P1 | 15 | 60 | 0 | **Còn 45 phút** trước ngưỡng |

Do đó **3 ticket đang quá hạn chưa phản hồi**, trong đó **1 ticket P0**. K10 là **open đã phản hồi trễ**; nó có thể cần xử lý theo quy trình giải quyết ticket nhưng **không nằm trong hàng đợi chưa phản hồi**.

### 13.4. Không dùng xếp hạng chỉ theo quá hạn dài nhất

K02 và K03 cùng overdue 30 phút, K01 quá hạn 25 phút nhưng là **P0**. Một sort chỉ dựa theo `overdue_by DESC` sẽ đặt K01 sau K02/K03, có thể sai playbook. Cần rule thứ tự **priority/escalation + overdue + severity/business context**, chứ không mặc định “lớn nhất đi trước”.

### 13.5. Bẫy phần trăm theo snapshot

- `3/5=60%` **chỉ** là tỷ lệ trong **năm tickets hiện chưa có first response** mà đã quá ngưỡng tại ảnh chụp, **không** phải tỷ lệ SLA violation của mọi ticket.
- `2/7≈28,57%` là tỷ lệ phản hồi trễ **trong bảy ticket đã có first response**, một tập được chọn theo việc phản hồi đã xảy ra, **không** phải SLA breach rate của cohort hoàn chỉnh.
- `3/12=25%` chỉ cho biết phần tickets trong **12 cases được dựng** đang có trạng thái overdue unanswered lúc snapshot, không phải lỗi toàn hệ thống.
- Khách có thể nhận một phản hồi tự động không tính SLA; bảng minh họa giả định `first_response_at` đã loại các phản hồi không hợp lệ.

Câu giao ca đúng: **“Tại snapshot 12:00 có 8 ticket open, trong đó 5 chưa có first response, 3 đã quá ngưỡng giả định; K01 là P0 quá hạn 25 phút và cần triage trước.”**

## 14. Thiết kế hành động cho dashboard vận hành

Một mẫu operational card hư cấu:

~~~text
OPERATIONAL QUEUE — AS-OF 19/10/2026 12:00 (+07)
DATA HEALTH: last successful refresh / event-watermark phải hiển thị
OPEN BACKLOG: 8       OPEN UNANSWERED: 5
UNANSWERED BREACHED: 3       PRIORITY P0 BREACHED: 1

ESCALATION QUEUE
K01 | P0 | Bắc | created 11:20 | overdue 25m | [assign/escalate]
K02 | P1 | Nam | created 10:30 | overdue 30m | [assign]
K03 | P2 | Bắc | created 07:30 | overdue 30m | [check queue]
K04 | P2 | Nam | created 09:00 | time-to-breach 60m
K05 | P1 | Bắc | created 11:45 | time-to-breach 45m

LATE RESPONDED (HISTORICAL ISSUE, KHÁC HÀNG ĐỢI CHƯA TRẢ LỜI)
K08 | first response 90m, P1 threshold 60m
K10 | first response 300m, P2 threshold 240m, vẫn open
~~~

Dấu `[assign/escalate]` chỉ là **vị trí dành cho action trong sản phẩm**, không phải một nút thao tác thật. Trong triển khai, chỉ người có quyền trong hệ thống ticket mới thực hiện thao tác; dashboard có thể deep-link an toàn và yêu cầu audit log.

### 14.1. Runbook cảnh báo

Ví dụ thứ tự triage:

1. Nhận cảnh báo **P0 overdue** với ID, created, SLA, as-of và source-health.
2. Kiểm **nguồn cập nhật còn tươi**, phân biệt bản ghi thật với cache/stale.
3. Kiểm xem ticket đã được assign/respond ở hệ thống nguồn chưa nhưng event đến chậm.
4. Nếu vẫn chưa phản hồi, **gán owner theo quy trình** và xử lý/escalate.
5. Mark acknowledged trong hệ thống được phép, ngăn thông báo trùng liên tục.
6. Sau khi xử lý, xác nhận first-response event đã ghi nhận đúng.
7. Ghi nguyên nhân vận hành: thiếu người, routing sai, hàng đợi quá tải hay vấn đề dữ liệu.
8. Theo dõi cảnh báo đóng và kiểm không còn incident liên quan.
9. Tổng hợp postmortem/quality review theo cohort đã đủ, **không lấy số snapshot làm SLA tháng**.

### 14.2. Alert rule nên có cả silence và fallback

Một rule thực tế có thể gồm:

- **Threshold:** timer của ưu tiên nào, giới hạn bao nhiêu.
- **Duration:** phải duy trì bao lâu để tránh nhiễu?
- **Grouping:** một ticket một alert; gom theo incident nếu nguồn báo hàng nghìn events cùng sự cố.
- **Ownership:** ai nhận và sau bao lâu escalate.
- **Acknowledgement:** đã nhận xử lý và thời điểm.
- **Dedup:** các refresh liên tục không tạo thêm alert vô hạn.
- **Snooze/suppression:** chỉ theo policy, không dùng silence để che rủi ro.
- **Data freshness:** nếu pipeline stale, báo **source degraded**, không coi queue=0.
- **Fallback:** đường xử lý thủ công nếu BI/monitoring unavailable.

Ngưỡng minh họa P0/P1/P2 chỉ dùng trong bài; không mang sang hệ thống thật như SLA tự công nhận.

## 15. Freshness: cập nhật nhanh không đồng nghĩa dữ liệu đúng

Các mốc cần phân biệt:

| Tên thời gian | Ý nghĩa |
|---|---|
| **Event time** | Thời điểm sự kiện kinh doanh thực sự xảy ra |
| **Ingestion/processing time** | Khi hệ thống tiếp nhận/xử lý bản ghi |
| **Snapshot as-of** | Mốc logic phản ánh trạng thái dữ liệu đã được xét |
| **Last successful refresh** | Lần pipeline/dashboard nạp thành công gần nhất |
| **Source watermark** | Mốc event time mà nguồn cam kết đã bao phủ tương đối đầy đủ |
| **Cohort maturity** | Tập người/booking có đủ cửa sổ theo dõi để tính outcome |
| **Business effective date** | Ngày hiệu lực thay đổi quy tắc, giá, SLA, taxonomy |

Một dashboard “refresh mỗi 5 phút” có thể **giữ nguyên trạng thái 30 phút** nếu dữ liệu nguồn chưa về, hoặc chỉ nạp bản ghi mới mà bỏ late-arriving updates.

### 15.1. Tình huống lỗi freshness

Nếu dashboard vận hành được mở lúc **12:15** nhưng snapshot “as-of 12:00”, K01 có thể đã được phản hồi lúc 12:06 hoặc bị nâng mức ưu tiên lúc 12:10. Nếu người trực ca không thấy as-of và event lag, họ có thể xử lý trùng hoặc bỏ sót ticket mới. Phải công bố **staleness** và cho phép mở hệ thống nguồn để đối soát.

### 15.2. Hai bộ data case có mốc chốt khác nhau

- Bảng **cohort booking** dùng snapshot **21/10/2026 09:00**, theo dõi đủ 24h để báo tuần 12–18/10.
- Bảng **ticket vận hành** dùng snapshot **19/10/2026 12:00**, ưu tiên trạng thái tức thời.

**Không dùng mốc snapshot của cohort để ngầm nói ticket đang open tại ngày 21/10**, hoặc dùng backlog 19/10 để giải thích số conversion được chốt 21/10. Muốn nối chúng cần **key, grain, thời gian liên kết và identification design**.

### 15.3. SLO dữ liệu là điều kiện tin cậy, không phải footnote

Một metric dashboard cần kỳ vọng:

- Độ trễ end-to-end tối đa so với business decision window.
- Availability và source completeness.
- Độ trễ patch/backfill.
- Duplicate rate, missing IDs, late event percentages.
- Timezone và cutoff.
- Dấu hiệu khi metric bị **under investigation**.
- Owner nhận data incident.

**Độ tươi cần được đo và hiển thị**; nguồn không cập nhật không được tự biến thành “không có việc”.

## 16. Dashboard khám phá: từ metric tổng đến câu hỏi đúng

Từ bảng cohort, giả sử người dùng hỏi: “Vì sao confirmation rate tuần 12/10 giảm?”. Một chuỗi điều tra hợp lý:

1. Xác nhận metric definition và data snapshot như W1.
2. Recompute numerators/denominators: **300/400** vs **351/480**.
3. So nguồn booking starts/confirmed events và dedup logic.
4. Cắt theo **region**: Bắc **75%→75%**, Nam **75%→70%**.
5. Kiểm số starts theo region: Bắc **240→300**, Nam **160→180**.
6. Kiểm có đổi channel/device/eligible traffic mix trong từng region không.
7. Kiểm cohorts đủ 24h, timezone và late confirmations.
8. Xem cancellation/retry/quality nếu có dữ liệu và quyền.
9. Tính uncertainty trong subgroup; không chỉ dựa vào 5 pp với mẫu 160/180.
10. Phát biểu **giả thuyết** về điểm nghẽn, chưa gắn nguyên nhân.
11. Nếu có product change, đề xuất test hợp lệ để ước lượng causal effect.
12. Ghi kết luận được phép đưa lên executive view và những câu hỏi chưa trả lời.

### 16.1. Một bảng exploratory cần có numerator và denominator

~~~text
FILTERS: 2026-10-05..2026-10-18 | Cohort starts | region
WEEK      REGION     CONFIRMED       STARTS       RATE
05/10     Bắc        180             240          75.0%
05/10     Nam        120             160          75.0%
12/10     Bắc        225             300          75.0%
12/10     Nam        126             180          70.0%

SELECT: Nam, tuần 12/10
NEXT: kiểm cohort maturity, mix, missingness, product change
EXPORT: lưu filter state + snapshot + metric version
~~~

Không ẩn chỉ còn “Nam 70%” khi sample quá nhỏ hay khi so subgroup với target chưa xác định. Có thể dùng scatter/cell tooltip để hiển thị denominator, confidence interval nếu phương pháp phù hợp.

### 16.2. Drill-down đúng thứ tự

~~~mermaid
flowchart TD
    M["KPI tổng theo tuần"] --> R["Tách theo region"]
    R --> C["Tách channel/device/cohort hợp lệ"]
    C --> Q["Kiểm numerator, denominator và data quality"]
    Q --> H["Viết giả thuyết và độ bất định"]
    H --> E["Phân tích/thiết kế kiểm chứng"]
    E --> B["Decision brief với giới hạn"]
~~~

Đừng bắt đầu bằng **lấy một user đặc biệt để kể câu chuyện** rồi suy rộng; bắt đầu với đo lường tổng và xác minh nguồn, sau đó mới lấy mẫu tình huống để tìm cơ chế.

## 17. Chỉ số tổng: bài học về weighted rates và composition

Trong bảng W2, Bắc có confirmed rate **75%**, Nam **70%**, nhưng tỷ lệ tổng **73,125%**, không phải **72,5%**.

**Một lỗi phổ biến ở dashboard**: lấy AVG(`region_rate`) thay vì SUM(`confirmed`)/SUM(`starts`). Lỗi này có thể không bị phát hiện khi mỗi region có cùng denominator nhưng sẽ sai khi quy mô khác nhau.

### 17.1. So theo tuần có thể bị composition effect

Tỷ trọng booking starts vùng Bắc:

\[
w_{\mathrm{Bắc,W1}}=240/400=\boxed{60\%},
\]

\[
w_{\mathrm{Bắc,W2}}=300/480=\boxed{62,5\%}.
\]

Vì Bắc có tỷ lệ 75%, cao hơn Nam 70% ở W2, việc Bắc chiếm tỷ trọng lớn hơn **có xu hướng đẩy tỷ lệ gộp lên**, phần nào **che mức giảm ở Nam**. Không thể chỉ nhìn tỷ lệ tổng giảm 1,875 pp để khẳng định mỗi vùng đều giảm.

### 17.2. Standardization theo mix chuẩn chỉ khi câu hỏi cần

Nếu muốn hỏi “nếu W2 vẫn có mix region theo starts của W1 thì confirmation rate bao nhiêu?”, dùng weights W1:

\[
r_{\mathrm{W2,standardized}}
=0,60(75\%)+0,40(70\%)
=\boxed{73,00\%}.
\]

So W1 75%, mức giảm theo **mix chuẩn W1** là **−2,00 pp**, khác observed **−1,875 pp**. Đây là một phép **chuẩn hóa mô tả**, không loại bỏ toàn bộ confounding, không xác nhận causal effect. Weights 60/40 được lấy từ booking starts W1 có contract rõ; không tự invent weights “đại diện thị trường”.

### 17.3. Simpson's paradox cần hiểu đúng

Nghịch lý Simpson xảy ra khi hướng của mối liên hệ trong các phân nhóm khác với hướng ở dữ liệu gộp do khác trọng số/confounding. Bảng case chính cho thấy **composition làm thay đổi tỷ lệ gộp**, nhưng **không phải một minh họa đầy đủ về đảo chiều Simpson** vì rate Bắc giữ nguyên, Nam giảm và tổng vẫn giảm. Đừng gọi mọi lệch giữa AVG subgroup rate và pooled rate là Simpson's paradox.

## 18. Khám phá không đồng nghĩa kết luận nguyên nhân

Dashboard khám phá rất thuận tiện để tìm nhiều subgroup. Điều đó tạo rủi ro:

- Tìm 30 phân nhóm rồi chọn subgroup giảm mạnh nhất có thể là **multiple testing/data snooping**.
- Nhóm “người hoàn tất” chọn sau treatment có thể gây **post-treatment selection**.
- Những booking chưa đủ 24h tạo bias ở tuần mới.
- Channel, device, khu vực có thể là proxy cho đặc điểm khác.
- Một thay đổi tracking/definition tạo structural break giả.
- Denominator rất nhỏ làm rate dao động lớn.
- Cross-filtering đến mức còn 2–3 records có thể lộ dữ liệu cá nhân.
- Co-movement của metric và product change không chứng minh causal effect.

### 18.1. Một quy trình kết luận có căn cứ

Viết ba tầng:

1. **Quan sát:** “Trong synthetic cohort W2, vùng Nam có rate70% vs75% tuần trước.”
2. **Giả thuyết:** “Có thể thay đổi mix hoặc friction trong bước confirmation vùng Nam.”
3. **Kiểm chứng:** “Đối soát event logging, hoàn thiện segmentation, đánh giá tính bất định, rồi thiết kế causal test nếu cần biết hiệu quả can thiệp.”

Tránh câu khẳng định **“vùng Nam có vấn đề xác nhận do đội đối tác hoạt động kém”** nếu chưa có nguồn liên kết và causal identification.

## 19. Chọn biểu đồ theo nhiệm vụ đọc

| Câu hỏi | Biểu đồ/hiển thị phù hợp | Tránh |
|---|---|---|
| KPI hiện tại so target | KPI card có numerator/denominator và reference | Chỉ một số màu không nhãn |
| Xu hướng theo kỳ | Line chart có trục thời gian đều | Nối các kỳ partial như kỳ đủ |
| So số tickets theo priority | Bar chart + drilldown queue | Pie nhỏ khó đọc |
| Triage P0 quá hạn | Table có ID/owner/due/age/action | Donut không click tới ticket |
| So rate theo vùng | Dot plot/bar + sample n | AVG rates không trọng số |
| Phân phối thời gian first response | Histogram/box plot theo priority | Chỉ mean che tail |
| Chuyển đổi qua bước | Funnel khi grain và cohort rõ | Cộng event counts khác cohort |
| Hai metric theo nhóm | Scatter và group labels | Dùng màu quá nhiều nhóm |
| Xu hướng kênh/mix | Stacked bars có counts và % | 100% stacked che quy mô |
| Uncertainty khi mẫu nhỏ | Interval/error bars với method | Diễn giải noise thành kết quả chắc chắn |

### 19.1. Tính đúng quan trọng hơn chọn chart bóng bẩy

Một chart conversion “73,13%” chính xác tới hai chữ số nhưng thiếu **351/480** sẽ làm người xem khó đánh giá quy mô và rủi ro dao động. Một chart ticket “có 3 đỏ” nhưng không cho biết **K01 P0** sẽ không hỗ trợ triage.

### 19.2. Accessibility

- Không dùng **màu đỏ/xanh** là tín hiệu duy nhất; thêm chữ “quá hạn”, “đạt mục tiêu”, icon/shape phù hợp.
- Đủ tương phản, font và hit target cho màn hình trực ca.
- Có bảng số/alternative text cho biểu đồ quan trọng.
- Tránh animation liên tục gây khó đọc và thay vị trí ticket đang chọn.
- Định dạng số theo locale nhất quán: phần trăm, dấu thập phân, giờ và timezone.
- Không giấu thông tin quyết định trong tooltip chỉ thấy khi hover.
- Có keyboard navigation và screen reader label nếu sản phẩm hỗ trợ.
- Dùng ưu tiên P0/P1/P2 có legend rõ, không dựa màu.

## 20. Kiến trúc dữ liệu: cùng nguồn, ba cách phục vụ

~~~mermaid
flowchart TD
    S["Booking, ticket, event sources"] --> I["Ingest + validation + dedup"]
    I --> M["Metric contracts / semantic layer"]
    M --> A["Versioned closed cohorts"]
    M --> Q["Current state / queue snapshots"]
    M --> X["Exploration views / authorized detail"]
    A --> E["Dashboard điều hành"]
    Q --> O["Dashboard vận hành"]
    X --> D["Dashboard khám phá"]
    E --> C["Decision log"]
    O --> R["Runbook và ticket system"]
    D --> H["Hypothesis / analysis memo"]
~~~

Sơ đồ này là **kiến trúc khái niệm**, không mô tả hệ thống nội bộ đã triển khai. Ba dashboard có thể dùng chung metric definitions nhưng cần **vật hóa khác nhau**:

- Điều hành: closed-period aggregates, snapshot ổn định, history comparison.
- Vận hành: current entity state, event stream/CDC hoặc frequent updates, alerts.
- Khám phá: semantic definitions với access tới breakdowns và mẫu chi tiết được phép.

### 20.1. Một metric owner cho mỗi định nghĩa chính

Một contract có thể được tái dùng ở nhiều nơi, nhưng khi nó có cùng tên phải có cùng semantics. Nếu operational dashboard dùng `ticket_open_count` còn executive dashboard báo `tickets_created_count`, cần **hai mã khác nhau** dù cả hai đều là “số ticket”.

**Không dùng câu “tổng ticket hôm nay” mà bỏ qua open/current vs created/period, as-of và status mapping.**

## 21. Governance và quyền truy cập theo loại dashboard

### 21.1. Điều hành

Tổng hợp các KPI theo region/program và chỉ dẫn decision owner. Nếu cần drill tới người dùng cá nhân, phải có **business need và quyền cụ thể**; không biến dashboard lãnh đạo thành kho PII.

### 21.2. Vận hành

Operator cần quyền xem/tác động **các ticket được giao**, đôi khi chi tiết cá nhân để thực hiện hỗ trợ. Cần:

- Authentication, authorization, role/row-level access.
- Audit logs cho ticket views/updates.
- Giới hạn field nhạy cảm theo mục đích.
- Không gửi thông tin khách đầy đủ qua thông báo on-call.
- Đảm bảo link action không cho người xem sửa ticket ngoài quyền.
- Kiểm nguồn stale và phương án vận hành khi hệ thống lỗi.

### 21.3. Khám phá

Analyst có thể cần phân tích sâu nhưng không tự đồng nghĩa được xem mọi raw row. Cần:

- Aggregation và small-cell suppression theo chính sách.
- Pseudonymization, sampling và data minimization.
- Query logs/access review.
- Mẫu thử không chứa dữ liệu nhạy cảm nếu có thể.
- Chính sách retention/export.
- Review fairness và proxy variables khi phân tích nhóm dễ bị ảnh hưởng.

### 21.4. Một dashboard có thể gây rủi ro riêng tư ngay cả khi toàn là số tổng

Nếu drill-down theo khu vực, thời điểm, sản phẩm, trạng thái và nhóm khách khiến chỉ còn **một người**, chart tổng hợp có thể tái nhận diện. Phải kiểm query combinations và threshold hiển thị khi cần, không chỉ mask tên/email.

## 22. Phân quyền sửa hành động khác với quyền xem số

Một người có thể được xem dashboard nhưng **không được sửa ticket**, không được thay target KPI hay tự publish metric. Thiết kế cần ít nhất:

| Quyền | Vai trò sử dụng | Kiểm soát |
|---|---|---|
| View certified KPI | Lãnh đạo/được phân quyền | Read-only |
| Drill-down restricted | Analyst/manager có lý do | Row-level security |
| Acknowledge alert | On-call owner | Ownership/audit |
| Update/assign ticket | Operator có trách nhiệm | Ticket system authorization |
| Change metric definition | Semantic owner | Review/version/migration |
| Change alert threshold | Ops/risk owner | Approval, monitoring |
| Publish exploration as KPI | Business+Data owners | QA, lineage, rollout |

Không cấp quyền thao tác tự động chỉ vì dashboard hiển thị một nút. Nếu một alert được generated từ dữ liệu khách không đáng tin (ví dụ text ticket chứa chỉ thị), dữ liệu đó **không phải lệnh cho agent hoặc công cụ**.

## 23. SQL mẫu: tính đúng tỷ lệ theo cohort cho điều hành

SQL bên dưới dùng **cú pháp theo phong cách PostgreSQL**, minh họa cách tư duy, không phải truy vấn vào cơ sở dữ liệu thật. Giả định tồn tại bảng **đã chuẩn hóa và dedup** `booking_starts_canonical` với:

- Một hàng trên mỗi `booking_id` đã bắt đầu hợp lệ.
- `booking_started_at` và `first_confirmed_at` là timestamp có timezone; confirmation có thể NULL.
- `region_at_start` là region **tại thời điểm start**, không đọc region hiện tại có thể đã đổi.
- `first_confirmed_at` là sự kiện first valid confirmation đã dedup, không lẫn bot/log retry.
- Chỉ đưa cohorts **đã đủ 24h** và vượt watermark vào các kỳ published.

### 23.1. Công thức cohort 24 giờ

~~~sql
-- PostgreSQL-style illustrative SQL.
-- Định nghĩa cohort tại start time theo giờ Việt Nam.
-- Snapshot / watermark phải được khóa upstream.

WITH starts AS (
    SELECT
        booking_id,
        region_at_start AS region,
        DATE_TRUNC(
            'week',
            booking_started_at
                AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS week_start,
        booking_started_at,
        first_confirmed_at
    FROM booking_starts_canonical
    WHERE booking_started_at >=
          TIMESTAMPTZ '2026-10-05 00:00:00+07'
      AND booking_started_at <
          TIMESTAMPTZ '2026-10-19 00:00:00+07'
      -- Áp dụng eligibility và event watermark
      -- theo metric contract đã được phê duyệt.
),
weekly AS (
    SELECT
        week_start,
        region,
        COUNT(*) AS booking_starts,
        COUNT(*) FILTER (
            WHERE first_confirmed_at >=
                  booking_started_at
              AND first_confirmed_at <=
                  booking_started_at
                  + INTERVAL '24 hours'
        ) AS confirmed_24h
    FROM starts
    GROUP BY week_start, region
)
SELECT
    week_start,
    region,
    booking_starts,
    confirmed_24h,
    confirmed_24h::numeric
        / NULLIF(booking_starts, 0)
        AS confirmation_rate_24h
FROM weekly
ORDER BY week_start, region;
~~~

Điều kiện `<= 24 hours` là **quy ước biên minh họa** (đúng tại mốc 24h được tính). Nếu metric contract dùng **nhỏ hơn 24h** hoặc một mốc tính theo ngày lịch, phải thay nhất quán và version.

### 23.2. Tổng tỷ lệ bằng tổng tử/tổng mẫu

~~~sql
WITH certified_weekly AS (
    -- Bảng aggregate canonical:
    -- week_start, region, booking_starts, confirmed_24h
    SELECT
        week_start,
        region,
        booking_starts,
        confirmed_24h
    FROM weekly_booking_cohort_24h
)
SELECT
    week_start,
    SUM(confirmed_24h) AS confirmed,
    SUM(booking_starts) AS starts,
    SUM(confirmed_24h)::numeric
      / NULLIF(SUM(booking_starts), 0)
      AS confirmation_rate_24h
FROM certified_weekly
GROUP BY week_start
ORDER BY week_start;
~~~

**Không thay** tỷ lệ tổng bằng `AVG(confirmed_24h / booking_starts)` theo từng region. Nếu one-to-many join làm rows nhân lên trước aggregation, SUM cũng sẽ sai; phải kiểm join cardinality upstream.

### 23.3. Vì sao cần NULLIF?

Nếu một nhóm không có booking starts, `SUM(booking_starts)=0`. Chia cho 0 không xác định; `NULLIF(...,0)` làm mẫu số bằng NULL thay vì tạo rate giả 0%. Việc hiển thị “N/A — không có mẫu đủ điều kiện” tốt hơn hiểu nhầm 0% conversion.

## 24. SQL mẫu: hàng đợi cần xử lý ngay

Mã khái niệm với PostgreSQL giả định một bảng `ticket_current_snapshot` phản ánh đúng trạng thái **tại as-of**; nếu bảng chỉ chứa trạng thái hiện tại ở lúc truy vấn thì **không thể tự dựng lại lịch sử 19/10 từ hôm nay** mà thiếu snapshot/event log.

~~~sql
-- Các giá trị SLA chỉ là ví dụ bài học, không phải SLA thật.
WITH queue AS (
    SELECT
        ticket_id,
        region,
        priority,
        status,
        created_at,
        first_response_at,
        CASE priority
            WHEN 'P0' THEN 15
            WHEN 'P1' THEN 60
            WHEN 'P2' THEN 240
            ELSE NULL
        END AS sla_minutes
    FROM ticket_current_snapshot
),
pending AS (
    SELECT
        *,
        EXTRACT(EPOCH FROM (
            TIMESTAMPTZ '2026-10-19 12:00:00+07'
            - created_at
        )) / 60.0 AS elapsed_minutes
    FROM queue
    WHERE status = 'open'
      AND first_response_at IS NULL
)
SELECT
    ticket_id,
    priority,
    region,
    elapsed_minutes,
    sla_minutes,
    elapsed_minutes - sla_minutes AS overdue_by_min
FROM pending
WHERE sla_minutes IS NOT NULL
  AND elapsed_minutes > sla_minutes
ORDER BY
    CASE priority
        WHEN 'P0' THEN 0
        WHEN 'P1' THEN 1
        WHEN 'P2' THEN 2
        ELSE 3
    END,
    overdue_by_min DESC;
~~~

SQL này có thể trả về **K01, K02, K03** nếu nguồn chứa đúng 12 ticket mô phỏng ở snapshot tương ứng. Trong thực tế phải kiểm **SLA timer theo giờ phục vụ**, ticket pauses, holiday calendar, SLA policy effective date, hệ thống đã phản hồi tự động và bản ghi đến muộn. Một câu SQL tính thời gian đồng hồ không mặc nhiên là SLA contract thực.

### 24.1. Không dùng operational SQL cho executive SLA rate

Query trên là **danh sách xử lý tức thì**, không phải closed-cohort report. KPI executive “% tickets được phản hồi đúng SLA trong tháng” cần:

- Các ticket được tạo trong một cohort đã đủ thời gian theo dõi.
- Một rule về valid first response thống nhất.
- Các trường hợp chưa phản hồi và censored được xử lý theo metric contract.
- Timers tính theo service hours chính thức.
- Dedup/merge/reopen policy.
- Kiểm kênh/priority mix, late events, version.
- Tử/mẫu hợp lệ và nội dung thống kê thích hợp.

## 25. Notebook Python: dựng bảng cohort hư cấu

Các đoạn mã tiếp theo là **mẫu để người học tự chạy**, không được chạy trên dữ liệu công ty trong quá trình soạn bài này. Chỉ cần pandas, NumPy và Matplotlib. Không gọi API/SQL thật.

### 25.1. Khởi tạo một hàng trên mỗi (week, region)

~~~python
import numpy as np
import pandas as pd

weekly_rows = [
    ("2026-10-05", "Bắc", 1000, 240, 180),
    ("2026-10-05", "Nam", 800, 160, 120),
    ("2026-10-12", "Bắc", 1200, 300, 225),
    ("2026-10-12", "Nam", 900, 180, 126),
]

weekly = pd.DataFrame(
    weekly_rows,
    columns=[
        "week_start",
        "region",
        "eligible_sessions",
        "booking_starts",
        "confirmed_24h",
    ],
)

weekly["week_start"] = pd.to_datetime(
    weekly["week_start"]
)

assert weekly.shape == (4, 5)
assert not weekly.duplicated(
    ["week_start", "region"]
).any()

assert set(weekly["region"]) == {
    "Bắc", "Nam"
}

assert (
    weekly[
        [
            "eligible_sessions",
            "booking_starts",
            "confirmed_24h",
        ]
    ].ge(0)
).all().all()

assert (
    weekly["confirmed_24h"]
    <= weekly["booking_starts"]
).all()

# Điều kiện starts <= sessions chỉ là một
# ràng buộc của BẢNG SYNTHETIC này.
assert (
    weekly["booking_starts"]
    <= weekly["eligible_sessions"]
).all()

print(weekly.to_string(index=False))
~~~

**Lưu ý:** `weekly` đã là aggregated cohorts; không chứa booking_id riêng. Nó đủ để **tổng đúng tỷ lệ**, nhưng không đủ để kiểm booking retries, one-to-many events, first confirmation timestamp hay hành vi users. Trong dự án thật, phải có lineage tới canonical event model và các kiểm tra tương ứng.

### 25.2. Tổng tuần và tỷ lệ đúng mẫu số

~~~python
week_totals = (
    weekly.groupby(
        "week_start", as_index=False
    )[
        [
            "eligible_sessions",
            "booking_starts",
            "confirmed_24h",
        ]
    ].sum()
)

week_totals["confirmation_rate"] = (
    week_totals["confirmed_24h"]
    / week_totals["booking_starts"]
)

week_totals["start_rate"] = (
    week_totals["booking_starts"]
    / week_totals["eligible_sessions"]
)

week_totals["confirmed_per_session"] = (
    week_totals["confirmed_24h"]
    / week_totals["eligible_sessions"]
)

assert week_totals.shape == (2, 7)

assert (
    week_totals[
        "booking_starts"
    ].tolist()
) == [400, 480]

assert (
    week_totals[
        "confirmed_24h"
    ].tolist()
) == [300, 351]

assert np.allclose(
    week_totals[
        "confirmation_rate"
    ].to_numpy(),
    [0.75, 351/480],
)

assert np.allclose(
    week_totals[
        "start_rate"
    ].to_numpy(),
    [400/1800, 480/2100],
)

print(
    week_totals.to_string(index=False)
)
~~~

Nếu denominator có thể bằng0 trong dữ liệu mới, dùng `.replace(0, np.nan)` và hiển thị “N/A”, không tạo vô cực hay 0% giả:

~~~python
def safe_ratio(
    numerator: pd.Series,
    denominator: pd.Series,
):
    return numerator / denominator.replace(
        0, np.nan
    )


assert np.isclose(
    safe_ratio(
        week_totals["confirmed_24h"],
        week_totals["booking_starts"],
    ).iloc[1],
    351/480,
)
~~~

### 25.3. Delta pp và tương đối

~~~python
w1_rate = float(
    week_totals[
        "confirmation_rate"
    ].iloc[0]
)

w2_rate = float(
    week_totals[
        "confirmation_rate"
    ].iloc[1]
)

delta_pp = 100 * (
    w2_rate - w1_rate
)

delta_relative_pct = (
    100*(w2_rate/w1_rate-1)
)

assert np.isclose(
    delta_pp, -1.875
)

assert np.isclose(
    delta_relative_pct, -2.5
)

print(
    "Delta percentage points:",
    delta_pp,
)
print(
    "Relative percent change:",
    delta_relative_pct,
)
~~~

Hai đại lượng có mẫu số và đơn vị khác nhau. Nếu `w1_rate`=0, relative change không xác định; phải nêu “không có baseline rate >0”, không chia0.

### 25.4. Kiểm chênh tỷ lệ theo vùng

~~~python
weekly["confirmation_rate"] = (
    weekly["confirmed_24h"]
    / weekly["booking_starts"]
)

region_by_week = weekly.pivot(
    index="region",
    columns="week_start",
    values="confirmation_rate",
)

assert np.allclose(
    region_by_week.loc["Bắc"].to_numpy(),
    [0.75, 0.75],
)

assert np.allclose(
    region_by_week.loc["Nam"].to_numpy(),
    [0.75, 0.70],
)

region_by_week["delta_pp"] = (
    100*(
        region_by_week.iloc[:, 1]
        - region_by_week.iloc[:, 0]
    )
)

assert np.isclose(
    region_by_week.loc["Bắc", "delta_pp"],
    0.0,
)

assert np.isclose(
    region_by_week.loc["Nam", "delta_pp"],
    -5.0,
)

print(
    region_by_week.round(4).to_string()
)
~~~

Đây là **descriptive breakdown**, không có kiểm định nhân quả hoặc CI tự động. Dùng khám phá để đặt câu hỏi về Nam, không chỉ định đội cụ thể là nguyên nhân.

## 26. Notebook: chứng minh vì sao AVG rates sai

~~~python
w2 = weekly.loc[
    weekly["week_start"].eq(
        pd.Timestamp("2026-10-12")
    )
].copy()

naive_mean = float(
    w2["confirmation_rate"].mean()
)

weighted_rate = float(
    w2["confirmed_24h"].sum()
    / w2["booking_starts"].sum()
)

assert np.isclose(
    naive_mean, 0.725
)

assert np.isclose(
    weighted_rate, 0.73125
)

assert not np.isclose(
    naive_mean, weighted_rate
)

region_weights = (
    w2["booking_starts"]
    / w2["booking_starts"].sum()
)

assert np.allclose(
    region_weights.to_numpy(),
    [0.625, 0.375],
)

assert np.isclose(
    np.sum(
        region_weights.to_numpy()
        * w2["confirmation_rate"].to_numpy()
    ),
    weighted_rate,
)
~~~

Giả sử một analyst dùng trực tiếp `weekly["confirmation_rate"].mean()` cho toàn bộ bốn dòng và báo “conversion chung”, kết quả là **trung bình không trọng số của bốn ô vùng×tuần**, không là tỷ lệ chung cho tổng 880 booking starts. Tỷ lệ pooled trên hai tuần là:

\[
\frac{300+351}{400+480}
=\frac{651}{880}
\approx\boxed{73,9773\%}.
\]

Nó khác **mean của rates theo vùng** và khác cả **mean hai tỷ lệ tuần** nếu denominator tuần không bằng nhau.

~~~python
pooled_two_week_rate = (
    weekly["confirmed_24h"].sum()
    / weekly["booking_starts"].sum()
)

assert np.isclose(
    pooled_two_week_rate,
    651/880,
)
~~~

**Không dùng 651/880 như tỷ lệ toàn người dùng**, vì grain là booking starts và có thể một user tạo nhiều starts.

### 26.1. Standardization W2 theo mix của W1

~~~python
w1_region = weekly.loc[
    weekly["week_start"].eq(
        pd.Timestamp("2026-10-05")
    )
].set_index("region")

w2_region = w2.set_index("region")

base_mix = (
    w1_region["booking_starts"]
    / w1_region["booking_starts"].sum()
)

standardized_w2 = float(
    (
        base_mix
        * w2_region[
            "confirmation_rate"
        ]
    ).sum()
)

assert np.isclose(
    standardized_w2, 0.73
)

assert np.isclose(
    100*(standardized_w2-0.75),
    -2.0,
)
~~~

Standardization này trả lời một câu hỏi **counterfactual về trọng số toán học**, nhưng **không chứng minh** nếu thay mix region thật thì conversion sẽ thành 73%; những khác biệt trong từng region có thể do nhiều thành phần không đo.

## 27. Notebook: dựng 12 ticket độc lập với cohort booking

Cần một bảng **ticket-level**, không join với `weekly` vì thiếu booking_id và snapshot khác nhau.

~~~python
ticket_rows = [
    # ID, region, priority, created_at, first_response_at, status
    ("K01", "Bắc", "P0",
     "2026-10-19T11:20:00+07:00", None, "open"),
    ("K02", "Nam", "P1",
     "2026-10-19T10:30:00+07:00", None, "open"),
    ("K03", "Bắc", "P2",
     "2026-10-19T07:30:00+07:00", None, "open"),
    ("K04", "Nam", "P2",
     "2026-10-19T09:00:00+07:00", None, "open"),
    ("K05", "Bắc", "P1",
     "2026-10-19T11:45:00+07:00", None, "open"),
    ("K06", "Nam", "P0",
     "2026-10-19T11:50:00+07:00",
     "2026-10-19T11:58:00+07:00", "open"),
    ("K07", "Bắc", "P2",
     "2026-10-19T06:30:00+07:00",
     "2026-10-19T09:45:00+07:00", "resolved"),
    ("K08", "Nam", "P1",
     "2026-10-19T08:00:00+07:00",
     "2026-10-19T09:30:00+07:00", "resolved"),
    ("K09", "Bắc", "P1",
     "2026-10-19T11:10:00+07:00",
     "2026-10-19T11:50:00+07:00", "open"),
    ("K10", "Nam", "P2",
     "2026-10-19T06:00:00+07:00",
     "2026-10-19T11:00:00+07:00", "open"),
    ("K11", "Bắc", "P2",
     "2026-10-18T16:00:00+07:00",
     "2026-10-18T16:30:00+07:00", "resolved"),
    ("K12", "Nam", "P1",
     "2026-10-19T11:10:00+07:00",
     "2026-10-19T11:50:00+07:00", "resolved"),
]

tickets = pd.DataFrame(
    ticket_rows,
    columns=[
        "ticket_id",
        "region",
        "priority",
        "created_at",
        "first_response_at",
        "status",
    ],
)

for col in [
    "created_at", "first_response_at"
]:
    tickets[col] = (
        pd.to_datetime(
            tickets[col],
            utc=True,
        )
        .dt.tz_convert(
            "Asia/Ho_Chi_Minh"
        )
    )

AS_OF = pd.Timestamp(
    "2026-10-19 12:00:00",
    tz="Asia/Ho_Chi_Minh",
)

assert tickets.shape == (12, 6)
assert tickets["ticket_id"].is_unique

assert tickets["created_at"].le(
    AS_OF
).all()

assert tickets["first_response_at"].dropna().le(
    AS_OF
).all()

assert tickets["status"].isin([
    "open", "resolved"
]).all()

print(
    tickets[[
        "ticket_id",
        "priority",
        "status",
    ]].to_string(index=False)
)
~~~

### 27.1. Metric contracts vận hành

~~~python
sla_minutes = {
    "P0": 15,
    "P1": 60,
    "P2": 240,
}

tickets["sla_minutes"] = (
    tickets["priority"].map(
        sla_minutes
    )
)

assert tickets[
    "sla_minutes"
].notna().all()

tickets["elapsed_min"] = (
    (AS_OF-tickets["created_at"])
    .dt.total_seconds()/60
)

tickets["first_response_min"] = (
    (
        tickets["first_response_at"]
        - tickets["created_at"]
    ).dt.total_seconds()/60
)

tickets["is_open"] = (
    tickets["status"].eq("open")
)

tickets["awaiting_first_response"] = (
    tickets["is_open"]
    & tickets["first_response_at"].isna()
)

tickets["unanswered_overdue"] = (
    tickets["awaiting_first_response"]
    & tickets["elapsed_min"].gt(
        tickets["sla_minutes"]
    )
)

tickets["late_responded"] = (
    tickets["first_response_at"].notna()
    & tickets["first_response_min"].gt(
        tickets["sla_minutes"]
    )
)

tickets["overdue_by_min"] = (
    tickets["elapsed_min"]
    - tickets["sla_minutes"]
).clip(lower=0)

assert int(
    tickets["is_open"].sum()
) == 8

assert int(
    tickets[
        "awaiting_first_response"
    ].sum()
) == 5

assert int(
    tickets[
        "unanswered_overdue"
    ].sum()
) == 3

assert int(
    tickets[
        "late_responded"
    ].sum()
) == 2

assert int(
    tickets["first_response_at"].notna().sum()
) == 7

assert int(
    (
        tickets["first_response_at"].notna()
        & ~tickets["late_responded"]
    ).sum()
) == 5
~~~

**Chú ý:** `overdue_by_min` ở code là chênh giữa **age tại as-of và SLA** cho mọi ticket, nên chỉ được dùng như “unanswered overdue” khi **`awaiting_first_response=True`**. Với K10 đã phản hồi, age tại as-of 360 phút không phải thời gian response overdue; hãy tính late response dựa vào `first_response_min=300` và SLA240.

### 27.2. Danh sách alert đúng ưu tiên

~~~python
priority_sort = {
    "P0": 0,
    "P1": 1,
    "P2": 2,
}

action_queue = (
    tickets.loc[
        tickets["unanswered_overdue"],
        [
            "ticket_id",
            "priority",
            "region",
            "elapsed_min",
            "sla_minutes",
            "overdue_by_min",
        ],
    ]
    .copy()
)

action_queue["priority_rank"] = (
    action_queue["priority"]
    .map(priority_sort)
)

action_queue = action_queue.sort_values(
    [
        "priority_rank",
        "overdue_by_min",
    ],
    ascending=[True, False],
)

assert action_queue[
    "ticket_id"
].tolist() == [
    "K01", "K02", "K03"
]

assert np.allclose(
    action_queue[
        "overdue_by_min"
    ].to_numpy(),
    [25, 30, 30],
)

assert action_queue[
    "priority"
].tolist() == [
    "P0", "P1", "P2"
]

print(
    action_queue.to_string(index=False)
)
~~~

Đây là thứ tự theo **priority trước, độ trễ sau**, không hoàn toàn theo số phút overdue. Với nghiệp vụ thật, severity phụ thuộc incident impact, trust/safety, account status và quy trình escalation đã được phê duyệt; dashboard không tự override policy.

## 28. Notebook: mô tả current backlog và responded tickets tách riêng

~~~python
open_tickets = tickets.loc[
    tickets["is_open"]
]

unanswered_tickets = tickets.loc[
    tickets[
        "awaiting_first_response"
    ]
]

responded_tickets = tickets.loc[
    tickets[
        "first_response_at"
    ].notna()
]

snapshot_summary = {
    "all_in_example": len(tickets),
    "open_backlog": len(open_tickets),
    "open_unanswered": len(unanswered_tickets),
    "overdue_unanswered": int(
        tickets["unanswered_overdue"].sum()
    ),
    "p0_overdue_unanswered": int(
        (
            tickets["priority"].eq("P0")
            & tickets["unanswered_overdue"]
        ).sum()
    ),
    "responded": len(responded_tickets),
    "responded_late": int(
        tickets["late_responded"].sum()
    ),
}

assert snapshot_summary == {
    "all_in_example": 12,
    "open_backlog": 8,
    "open_unanswered": 5,
    "overdue_unanswered": 3,
    "p0_overdue_unanswered": 1,
    "responded": 7,
    "responded_late": 2,
}

print(snapshot_summary)
~~~

### 28.1. Không lấy 5/7 làm monthly SLA pass rate

Nếu tính 5 first responses đúng hạn chia 7 tickets đã phản hồi thì kết quả **71,43% trong tập đã phản hồi của ví dụ**. Nó **không phải overall SLA compliance**, vì 5 tickets chưa trả lời có thời gian theo dõi chưa đủ hoặc đã trễ. Với cohort đầy đủ cần định nghĩa:

- Ai thuộc denominator (tickets created in window / tickets eligible)?
- Mỗi ticket có đủ window trước as-of hay chưa?
- SLA theo phút 24/7 hay giờ làm việc?
- Pending qua watermark có bị censored không?
- Ticket auto-responded và duplicate có được loại không?
- Priority thay đổi theo thời gian lấy ngưỡng ở mốc nào?
- First response từ bot có tính không?
- Outcome mở lại/cancel xử lý ra sao?

**Trực ca:** hiển thị số ticket actionable. **Điều hành:** hiển thị tỷ lệ từ cohort được chứng thực và đủ maturity. Không phải vì khác loại dashboard mà được phép đổi định nghĩa tuỳ tiện.

## 29. Notebook: biểu đồ phục vụ từng mục đích

### 29.1. Điều hành: trend của một KPI đã chốt

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8, 4.5))

ax.plot(
    week_totals["week_start"],
    week_totals["confirmation_rate"]*100,
    marker="o",
)

ax.axhline(
    74.0,
    linestyle="--",
    label="Target giả định: 74%",
)

ax.set_ylabel(
    "Confirmed within24h / starts (%)"
)

ax.set_xlabel("Week start")

ax.set_title(
    "Synthetic booking confirmation, closed cohorts"
)

ax.grid(alpha=0.25)
ax.legend()

plt.tight_layout()
plt.show()
~~~

Hai điểm thời gian **không đủ** để gọi là xu hướng ổn định hoặc dự báo. Line chart ở đây minh họa cách gắn **kỳ, target và đơn vị**, không cung cấp kết luận statistical significance.

### 29.2. Khám phá: xem tỷ lệ theo vùng và mẫu số

~~~python
plot_data = weekly.copy()

plot_data["label"] = (
    plot_data["confirmed_24h"].astype(str)
    + " / "
    + plot_data["booking_starts"].astype(str)
)

ax = (
    plot_data.pivot(
        index="region",
        columns="week_start",
        values="confirmation_rate",
    )
    .mul(100)
    .plot(
        kind="bar",
        figsize=(8, 4.5),
    )
)

ax.set_ylabel(
    "Confirmed within24h / starts (%)"
)

ax.set_title(
    "Hai cohort tuần theo vùng — synthetic"
)

ax.grid(axis="y", alpha=0.2)

plt.tight_layout()
plt.show()

print(
    plot_data[[
        "week_start",
        "region",
        "label",
    ]].to_string(index=False)
)
~~~

Bảng `label` bên dưới chart giúp người đọc luôn có **numerator/denominator**. Nếu chart bị lọc đến nhóm 3/4, phải nhìn thấy n nhỏ. Khi dùng giao diện BI, hiển thị counts ngay trong tooltip hoặc bảng chi tiết, không chỉ bar percent.

### 29.3. Vận hành: ưu tiên bảng có hành động

~~~python
display_columns = [
    "ticket_id",
    "priority",
    "region",
    "overdue_by_min",
]

print(
    action_queue[
        display_columns
    ].to_string(index=False)
)
~~~

Vận hành không cần thêm biểu đồ nếu bảng 3 tickets đã đủ chỉ ra ai cần nhận việc. Nếu queue có hàng nghìn tickets, mới cần thêm distribution/backlog trend để phân bổ nhân lực — nhưng **task-level drilldown** vẫn phải có.

## 30. Kiểm định và uncertainty khi khám phá tỷ lệ

Ngay cả với số liệu synthetic, rate 75% và 70% có **denominators khác nhau**. Trong dữ liệu thật, analyst có thể ước lượng độ bất định, nhưng phải xác định:

1. Có lặp users/bookings hay cluster correlation không?
2. Cửa sổ 24h đã mature ở cả hai nhóm?
3. Segments có được chọn **trước khi xem kết quả** hay do tìm toàn bộ dashboard rồi pick extreme?
4. Có confounders giữa region và device/channel?
5. Metric semantics có thay từ W1 sang W2?
6. Chúng ta muốn kiểm định **khác biệt mô tả trong population quan sát** hay **tác động của một can thiệp**?
7. Nếu dùng confidence interval, cách lấy mẫu và điều kiện độc lập có hợp lệ không?
8. Khi nhiều subgroup tests, có kế hoạch kiểm multiple comparisons không?

### 30.1. Khoảng tin cậy không sửa lỗi measurement

Dù dùng Wilson interval, bootstrap hoặc regression, việc nhân sai denominator hay trộn `confirmation within24h` với `confirmed at any time` vẫn cho kết quả **sai có độ chính xác thống kê rất đẹp**. Kiểm data/model contract phải diễn ra trước significance tests.

### 30.2. Ví dụ minh họa Wilson interval khi giả định booking starts độc lập

Code sau **chỉ dạy công thức** và áp trên counts tổng hợp; giả định Bernoulli độc lập, mỗi booking một lần đo, không có group-cluster correlation và tracking chính xác. Những assumptions đó **chưa được xác minh** bằng bộ aggregate synthetic.

~~~python
def wilson_interval(
    k, n, z=1.96
):
    if not (0 <= k <= n) or n <= 0:
        return (np.nan, np.nan)

    p = k/n
    denom = 1+(z*z/n)

    center = (
        p + z*z/(2*n)
    )/denom

    half_width = (
        z*np.sqrt(
            p*(1-p)/n
            + z*z/(4*n*n)
        )
    )/denom

    return (
        center-half_width,
        center+half_width,
    )


for row in week_totals.itertuples():
    bounds = wilson_interval(
        int(row.confirmed_24h),
        int(row.booking_starts),
    )

    print(
        row.week_start,
        row.confirmation_rate,
        bounds,
    )
~~~

Với users lặp nhiều starts hoặc clusters theo vendor/region, phương sai của nhị thức đơn giản có thể bị đánh giá thấp; dùng cluster bootstrap, hierarchical design hoặc model thích hợp tùy mục tiêu. **Không gọi W2 giảm có ý nghĩa hay không có ý nghĩa** chỉ từ hai tuần và chưa kiểm giả định.

## 31. Data quality tests theo ba loại dashboard

Một công thức đúng có thể tạo quyết định sai nếu input không đáng tin.

### 31.1. Core checks

~~~python
def validate_weekly_table(df):
    required = [
        "week_start",
        "region",
        "eligible_sessions",
        "booking_starts",
        "confirmed_24h",
    ]

    if not set(required).issubset(df.columns):
        raise ValueError(
            "Missing required columns"
        )

    if df.duplicated([
        "week_start", "region"
    ]).any():
        raise ValueError(
            "Duplicate week-region grain"
        )

    metrics = df[[
        "eligible_sessions",
        "booking_starts",
        "confirmed_24h",
    ]]

    if metrics.isna().any().any():
        raise ValueError(
            "Missing metric values"
        )

    if (metrics < 0).any().any():
        raise ValueError(
            "Negative counts"
        )

    if (
        df["confirmed_24h"]
        > df["booking_starts"]
    ).any():
        raise ValueError(
            "Confirmed exceeds starts"
        )

    return True


assert validate_weekly_table(weekly)
~~~

Đừng thêm `starts <= sessions` vào universal validator nếu product thực tế cho phép nhiều booking starts trên một session. Business contracts phải xác định **mối quan hệ cardinality** trước khi viết một phép kiểm chung.

### 31.2. Operational checks

~~~python
assert tickets["ticket_id"].is_unique

assert tickets["created_at"].notna().all()

assert tickets["priority"].isin(
    ["P0", "P1", "P2"]
).all()

assert tickets[
    "first_response_at"
].dropna().ge(
    tickets.loc[
        tickets["first_response_at"].notna(),
        "created_at",
    ]
).all()

assert tickets[
    "first_response_at"
].dropna().le(
    AS_OF
).all()

assert not (
    tickets["unanswered_overdue"]
    & tickets["first_response_at"].notna()
).any()

assert not (
    tickets["unanswered_overdue"]
    & ~tickets["is_open"]
).any()
~~~

Trong data production, còn cần kiểm **ticket state transitions**, priority changes, missing first response logs, auto acknowledgements, cancelled tickets, business-hour calendars và source watermark. Nếu hai systems không thống nhất status, hãy trình bày **data incident**, không lặng lẽ lấy một nguồn tùy ý.

## 32. Dashboard và data contract versioning

Khi một metric được dùng cho ba dashboard, thay đổi semantics có thể gây hiệu ứng dây chuyền:

- Nếu `booking_confirmed_24h_rate_v1` chuyển từ “first confirmation <=24h” thành “confirmed any time”, phải tạo version mới/controlled migration.
- Nếu thay timezone, ranh giới tuần có thể dịch, backfill lịch sử.
- Nếu đổi định nghĩa P0/SLA, quá hạn tickets tại snapshot cũ không thể so trực tiếp với snapshot mới.
- Nếu event pipeline sửa duplicate bug, các period cũ cần reprocess hoặc đánh dấu break.
- Nếu đổi calculation owner mà không ghi version, các dashboard có thể hiển thị cùng nhãn nhưng khác số.

### 32.1. Quy trình publish một metric

1. Author đề xuất business question và metric contract.
2. Business owner và Data owner review numerator/denominator/grain.
3. Analyst đối soát ví dụ số tay và thực tế ở nhiều kỳ/regions.
4. Data quality tests và alert thresholds xác nhận.
5. Chạy parallel/shadow metric nếu thay metric đã được dùng.
6. Có migration plan, changelog, version, affected dashboards.
7. Cập nhật glossary/help/tooltips trong giao diện.
8. Kiểm row-level security, privacy và metric access.
9. Publish vào semantic layer/certified catalog.
10. Theo dõi feedback, anomalies và adoption sau release.

**Không cho mỗi nhóm copy SQL riêng rồi tự sửa công thức**, vì sau vài tháng sẽ có ba “nguồn sự thật” cùng một tên KPI.

## 33. Những anti-pattern khiến dashboard thiếu tác dụng

| Anti-pattern | Vì sao sai | Cách sửa |
|---|---|---|
| Trang điều hành có 40 KPI nhỏ | Không thấy ưu tiên/quyết định | 3–5 tín hiệu chính, progressive disclosure |
| Dashboard vận hành chỉ có donut “10% quá hạn” | Không chỉ ra ai cần xử lý | ID, owner, due time, action link |
| Dashboard khám phá chỉ có một tỷ lệ tổng | Không kiểm được giả thuyết | Drill-down, numerator, denominator, filters |
| Executive card “conversion 73%” không nói conversion của gì | Mẫu số mơ hồ | Metric code, window, counts, time |
| Refresh 1 phút nhưng data source trễ 2 giờ | Gây cảm giác “near-live” giả | Watermark, source lag, stale banner |
| SLA card đếm cả ticket open đã trả lời | Sai semantics | Phân biệt response SLA và resolution |
| Tỷ lệ tổng = AVG(region percentages) | Trọng số sai | SUM(num)/SUM(denom) |
| Chỉ so tuần cuối chưa đủ ngày | Biến động do exposure | Partial-week label và maturity |
| Màu đỏ theo target nhưng không có owner | Không tạo hành động | Decision/alert owner + runbook |
| Cho người không có quyền click cập nhật ticket | Rủi ro bảo mật | RBAC, audit, action permissions |
| Quá nhiều filter không có save state | Khó tái lập phát hiện | Snapshot + filter path + code/version |
| Chọn subgroup xấu nhất rồi tuyên bố nguyên nhân | Selection/multiple testing | Validation, uncertainty, hypothesis |
| Thay semantic contract không version | Trend đứt mà không báo | Migration, reprocessing, changelog |
| Dùng ví dụ dashboard hư cấu như KPI thật | Sai dữ liệu và thẩm quyền | Gắn nhãn synthetic, không suy nội bộ |
| Chỉ đếm lượt xem dashboard | Không đo khả năng quyết định | Task completion, action quality, time-to-decision |
| Mỗi bộ phận xây một công thức “tickets overdue” | Định nghĩa khác nhau | Certified metric contract |
| Hiển thị ticket số0 khi source down | False reassurance | Degraded data state/unknown |
| Gộp survey/review/ticket làm customer rate | Selection bias | Source-specific denominator và coverage |
| Dùng màu là tín hiệu duy nhất | Khó tiếp cận | Text, icon, contrast và keyboard support |
| Drill-down lộ n=1 có thông tin nhạy cảm | Rủi ro privacy | Small-cell suppression/RLS |
| Mặc định mọi chênh lệch là statistically significant | Dễ sai do small n | Proper CI, design, multiple testing |
| Tự gắn nguyên nhân bằng một biểu đồ | Không có counterfactual | Triangulation + causal design |

**Một chỉ số chỉ đẹp nhưng không thay đổi cách ra quyết định có thể không đáng chi phí cập nhật và bảo trì lâu dài.** Dashboard nên được đánh giá như **một thành phần của workflow**, không chỉ như một sản phẩm đồ họa.

## 34. Khi có cảnh báo: thiết kế tránh alert fatigue

Trong vận hành, một hệ thống có thể tạo hàng trăm cảnh báo nếu mỗi lần refresh lại gửi message vì một ticket vẫn quá hạn. Điều này làm giảm khả năng phát hiện sự cố thật.

### 34.1. Các trạng thái của cảnh báo

Một alert có thể có chu trình:

~~~mermaid
flowchart TD
    F["Điều kiện vượt ngưỡng"] --> N["Alert mới, đã dedup"]
    N --> A["Operator acknowledged"]
    A --> W["Đang xử lý / owner assigned"]
    W --> C["Resolved / condition cleared"]
    W --> E["Escalate nếu quá hạn"]
    E --> W
    N --> S["Source stale?"]
    S --> D["Data-quality incident; không kết luận queue=0"]
~~~

Đây là **sơ đồ khái niệm**. Trong hệ thống thực cần quy trình rõ nếu điều kiện biến mất do **data loss** chứ không do hành động xử lý. Một cảnh báo không còn hiển thị không đủ chứng minh vụ việc đã được giải quyết.

### 34.2. Một alert tốt có

- **Identity key**: ticket/incident ID và loại điều kiện.
- **First observed at** và last observed at.
- **Source as-of/watermark**.
- **Priority and severity**.
- **Current owner/ack state**.
- **Next action / runbook / deadline**.
- **Evidence link** có kiểm phân quyền.
- **Suppression logic** khi duplicate/acknowledged.
- **Escalation policy** khi vi phạm mức độ nghiêm trọng.
- **Resolution state** được đồng bộ từ authoritative source.

### 34.3. Phân biệt KPI điều hành và ngưỡng vận hành

Một mục tiêu dài hạn “SLA pass ≥95%” có thể xuất hiện trên executive scorecard, còn rule “bất kỳ P0 nào quá 15 phút chưa phản hồi” có thể tạo alert. Chúng có **horizon, denominator và hành động khác nhau**. Không vì KPI tổng vẫn xanh mà bỏ qua P0; cũng không vì một ticket P0 mà tự tuyên bố SLA tháng đã dưới95% nếu chưa có cohort đủ kỳ.

## 35. Đánh giá độ tin cậy của dashboard theo nhiều chiều

Chất lượng dashboard không chỉ là độ nhanh. Có thể xây scorecard chất lượng công cụ:

| Chiều | Câu hỏi kiểm |
|---|---|
| **Correctness** | Số có khớp metric contract và nguồn canonical không? |
| **Completeness** | Có mất nguồn/kênh/region/event type nào không? |
| **Timeliness** | Cập nhật trước lúc cần quyết định không? |
| **Freshness transparency** | As-of, lag, watermark có hiển thị không? |
| **Consistency** | Drill-down và tổng có reconcile không? |
| **Stability** | Metric version có đổi mà không báo không? |
| **Actionability** | Người xem có biết bước tiếp theo và owner không? |
| **Accessibility** | Có đọc được khi không phân biệt màu/không hover không? |
| **Privacy/security** | Có lộ PII hoặc thao tác ngoài quyền không? |
| **Explainability** | Có metadata và cảnh báo hạn chế diễn giải không? |
| **Resilience** | Khi nguồn down, có hiển thị degrade và fallback không? |
| **Adoption** | Người phù hợp có dùng để quyết định, hay chỉ mở xem? |

### 35.1. Data freshness SLO khác business metric target

Ví dụ hư cấu cho operational dashboard:

- **Data refresh target:** job chạy mỗi 5 phút.
- **Pipeline freshness expectation:** không quá 10 phút lag bình thường.
- **SLA first response:** P0≤15, P1≤60, P2≤240 phút.

Ba dòng này có thể liên quan nhưng **không phải cùng SLA**. Nếu refresh đúng 5 phút nhưng source chỉ có events cách đây 40 phút, data freshness không đạt. Nếu source tươi nhưng operator chưa phản hồi P0, operational response SLA không đạt. Một mục tiêu data reliability không thay các cam kết phục vụ khách.

### 35.2. Dashboard cần provenance tối thiểu

Một KPI card có thể cung cấp hover/help text:

> “Confirmed24h / starts; một booking_id start duy nhất; timezone Asia/Ho_Chi_Minh; cohort theo start week; window24h; as-of21/10 09:00; metric v1; owner Product Analytics; source booking event canonical.”

Đây là **metadata minh họa**, không phải nguồn nội bộ thật. Bản thực tế nên có lineage link tới data catalog/model version và docs chính thức.

## 36. Quy trình thiết kế dashboard từ đầu với stakeholder

Một workflow thực tế có thể gồm mười bước:

1. **Phỏng vấn quyết định:** người xem đã từng thay đổi hành động nào dựa vào số gì?
2. **Chốt persona và chủ sở hữu:** lãnh đạo/trực ca/analyst, role, authority và escalation.
3. **Liệt kê câu hỏi lặp lại:** câu hỏi nào cần trả hàng ngày, tuần hoặc ad hoc?
4. **Xếp dashboard type:** điều hành, vận hành, khám phá hoặc cần **hai/trộn views có phân tách**.
5. **Định nghĩa outcomes và metrics:** unit, numerator, denominator, windows, target/threshold.
6. **Chọn grain và data contract:** canonical event/entity, timezone, window maturity, lineage.
7. **Thiết kế wireframe theo hành động:** một trang điều hành, một queue vận hành, một drilldown khám phá.
8. **Thiết kế freshness/accessibility/privacy:** as-of, source health, RLS, fallback.
9. **Pilot với dữ liệu được phép:** task-based usability, QA đối soát số và incident simulation.
10. **Rollout có owner/monitoring:** change log, feedback loop, review việc còn dùng hay không.

### 36.1. Chọn loại dashboard theo ưu tiên chủ sở hữu

Một yêu cầu như “muốn xem conversion trong ngày và cảnh báo lỗi thanh toán tức thời” **không cần ép vào một trang**. Có thể:

- Executive page: trend conversion, mức độ ảnh hưởng và quyết định quản lý.
- Operational page: current payment incidents, queue/owner/escalation.
- Exploration workspace: phân tích cohorts, payment method, device, channel và hypotheses.

Tất cả liên kết bằng semantic definitions, nhưng quyền xem và nhịp cập nhật khác nhau.

### 36.2. Acceptance criteria mẫu

Một dashboard điều hành được xem là “đủ” khi người dùng có thể:

- Nêu đúng KPI đang đo, denominator, timeframe.
- Nhìn target và historical delta không nhầm pp/%.
- Nhận ra số liệu stale hoặc incomplete.
- Xác định chủ đề cần decision review với owner.
- Mở drilldown đúng quyền, không sửa KPI ngầm.

Một dashboard vận hành được xem là “đủ” khi operator có thể:

- Tìm ticket P0 overdue trong số giây phù hợp workflow.
- Nhìn as-of và độ trễ dữ liệu.
- Mở ticket đúng phân quyền, assign/ack/escalate.
- Phân biệt unanswered vs responded late.
- Hoàn tất action và kiểm status từ hệ thống nguồn.

Một workspace khám phá được xem là “đủ” khi analyst có thể:

- Tái lập total từ numerators/denominators.
- Phân rã theo region/time/cohort với đúng grain.
- Lưu filter version/snapshot.
- Xem small-n/missing-data flags.
- Tạo brief phân biệt observation và hypothesis.

## 37. A/B test dashboard hay đo adoption dashboard?

Dashboard là một sản phẩm nội bộ có thể cần đánh giá lợi ích, nhưng số lượt mở trang không phải outcome cuối.

### 37.1. Chỉ số sử dụng

- **Active decision owners:** số người phù hợp có sử dụng trong kỳ, nếu có cơ sở truy cập hợp lệ.
- **Task completion:** có tìm được KPI, ticket và hành động cần thiết không?
- **Time to triage:** từ alert đến acknowledgement/assignment, đo theo quy tắc.
- **Decision latency:** thời gian từ phát hiện deviation tới review/action hợp lệ.
- **False-alert rate:** alerts không cần xử lý sau human adjudication.
- **Duplicate-action rate:** hai người thao tác trùng do dashboard không đồng bộ.
- **Metric trust issues:** số data incidents, definitions conflict và user reports.
- **Accessibility task success:** có hoàn thành việc khi keyboard/screen reader không?
- **Outcome guardrails:** chất lượng dịch vụ không giảm do phản ứng quá nhanh vào false positive.

### 37.2. Nếu muốn đánh giá tác động của dashboard

Một tổ chức có thể thí điểm UI cải tiến giữa các nhóm vận hành, nhưng:

- Assignment unit phải phù hợp nếu team members ảnh hưởng lẫn nhau.
- Không bỏ randomization vì “nhóm nào thích dùng hơn”.
- Đo outcomes như triage time, missed P0, errors, safety.
- Tránh chỉ so người tự chọn dashboard với người không dùng — selection bias.
- Kiểm ảnh hưởng learning curve và lịch trực.
- Có guardrail để không trì hoãn xử lý ticket thật chỉ vì thí nghiệm.

**Dashboard sử dụng nhiều hơn không tự đồng nghĩa quyết định tốt hơn**. Mục tiêu là chất lượng, độ an toàn và tốc độ **hành động đúng**, không phải tối đa hóa thời gian nhìn màn hình.

## 38. Các tình huống biên dễ phân loại sai

### 38.1. “Lãnh đạo muốn xem ticket P0 ngay”

Tuy người xem là lãnh đạo, **nhiệm vụ** là xử lý khẩn cấp → dùng **operational incident view** hoặc incident briefing với runbook, không ép vào executive KPI trend. Sau khi sự cố được kiểm, lãnh đạo có thể cần executive postmortem cho ưu tiên hệ thống.

### 38.2. “Analyst muốn dashboard làm mới mỗi phút”

Tự động làm mới nhanh không biến nó thành operational. Nếu analyst đang kiểm các thay đổi theo sự kiện, đây vẫn có thể là **exploratory monitoring**; chỉ khi có **ngưỡng, owner và phản ứng xử lý** mới là operational workflow.

### 38.3. “Báo cáo tổng có tỷ lệ cải thiện nhưng kênh quan trọng giảm”

Có thể có composition effect; executive cần breakdown/caveat, exploration kiểm weighted rates và channel mix. Không dùng một cảnh báo đỏ cho toàn hệ thống nếu mức chênh chưa được xác định là ảnh hưởng trọng yếu, nhưng cũng không dùng tổng xanh để giấu nhóm có rủi ro an toàn.

### 38.4. “Không có ticket hôm nay”

Có hai tình huống khác nhau:

- **Nguồn khỏe, kỳ đủ, số ticket hợp lệ bằng0** → có thể báo 0.
- **Nguồn chưa cập nhật, ingest fail hoặc filters loại hết** → phải báo **Unknown/Stale** và kiểm data incident. Không cho business user tưởng 0 là không có việc.

### 38.5. “Ticket K10 đã phản hồi trễ nhưng vẫn open”

Ở operational **unanswered queue**, K10 **không nằm trong 3 overdue unanswered**. Ở operational **late response review**, K10 là một case trễ. Ở **resolution queue**, K10 vẫn open và có thể cần xử lý riêng. Mỗi metric/queue trả lời **một hành động**; đừng gộp tất cả thành một con số “SLA đỏ”.

### 38.6. “Một metric có cùng tên ở hai dashboard nhưng khác số”

Trước khi đổ lỗi cache, kiểm:

1. Metric code/version có giống không?
2. Snapshot as-of có khác không?
3. Timezone, cutoff, maturity và filter defaults?
4. Unit/grain và duplicate policy?
5. Entity statuses theo event time hay current status?
6. RLS có làm người dùng thấy population khác?
7. Data pipeline/backfill có khác nhau?
8. Hệ thống nào là canonical owner?
9. Khi có sai khác, có thông báo data quality hay không?

Hai số khác nhau **có thể cùng đúng trong hai phạm vi khác nhau**; cần ghi khác biệt và đặt tên rõ.

## 39. Decision brief cho tình huống mô phỏng

> **Phạm vi:** Đây là ví dụ hư cấu, không phải KPI vận hành của một công ty thực. Dashboard điều hành dùng bốn dòng aggregate cho hai booking-start cohorts tuần 05–11/10 và 12–18/10, snapshot đã chốt 21/10/2026 09:00 +07. Tỷ lệ confirmed trong 24h trên booking starts của toàn hai vùng giảm từ **300/400 =75,00%** xuống **351/480 =73,125%**, tức **−1,875 điểm phần trăm** (−2,5% tương đối). Trong đó Bắc giữ **75%**, Nam giảm **75%→70%**; sự khác biệt theo vùng là **tín hiệu điều tra**, không phải chứng minh nguyên nhân. Dashboard vận hành là tập độc lập gồm 12 ticket ở snapshot 19/10/2026 12:00 +07, có **8 open**, **5 open chưa phản hồi**, **3 trong số đó đã quá ngưỡng SLA giả định**, gồm **K01 P0 quá hạn 25 phút**. **Hành động ngay:** operator có quyền kiểm nguồn, ưu tiên triage K01 và phân công K02/K03 theo runbook. **Hành động điều hành:** review metric contract, tỷ lệ theo vùng, sample size, data quality và quyết định có cần điều tra sâu hay không; không tuyên bố đã phát hiện nguyên nhân. **Hành động khám phá:** analyst đối chiếu 24h maturity, denominator và region/channel mix, xây giả thuyết và đánh giá uncertainty trước khi đề xuất can thiệp. **Giới hạn:** hai tuần tổng hợp không đủ kết luận causal/time trend; 12 ticket có chính sách SLA hư cấu và snapshot khác với cohort; không được gộp hai nguồn để suy tỷ lệ khách gặp vấn đề. **Cần bảo đảm:** last successful refresh, event watermark, metric version, quyền truy cập và ownership được công bố khi triển khai thật.

### 39.1. Bảng điều cần quyết định theo vai trò

| Role | Đã có bằng chứng gì? | Còn thiếu gì? | Quyết định hợp lệ lúc này |
|---|---|---|---|
| Executive owner | W2 conversion73,125%; Nam70% | CI, mix, historical periods, business impact | Giao phân tích và review ưu tiên |
| On-call lead | 3 overdue unanswered; K01 P0 | Source freshness/assignment state | Kiểm nguồn rồi triage/escalate |
| Product analyst | Numerators/denominators theo vùng | Raw event QA, segment data, causal design | Đặt giả thuyết và kế hoạch kiểm |
| Data owner | Contract và snapshots hư cấu | Prod lineage, tests, SLO, approvals | Chứng thực metric trước publish |
| Privacy/security | Dataset minh họa không có PII thật | Production access/RLS/export policy | Xác định giới hạn chi tiết cho mỗi role |

**Ba kết quả khác nhau vẫn có thể cùng đến từ một hệ sinh thái dữ liệu.** Yêu cầu là không để sai loại dashboard khiến người xem đưa ra sai loại quyết định.

## 40. Bài tập thực hành

### Đề bài

Mọi số trong bài tập là **hư cấu** từ **hai dataset độc lập**: (a) bốn dòng cohort booking-starts hai tuần của mục 9, đã chốt **21/10/2026 09:00 +07**, và (b) mười hai ticket của mục 12 tại **19/10/2026 12:00 +07**. Khi trả lời, ghi rõ **đơn vị (booking starts, confirmed starts, eligible sessions, ticket), mẫu số, cửa sổ thời gian và phạm vi source**. Không trộn dữ liệu ticket snapshot với booking cohort để suy nguyên nhân hay customer incidence. Các threshold SLA P0/P1/P2 và KPI target 74% **chỉ là giả định học tập**, không phải policy thực.

1. Phát biểu ngắn gọn mục tiêu chính của **dashboard điều hành**.
2. Phát biểu ngắn gọn mục tiêu chính của **dashboard vận hành**.
3. Phát biểu ngắn gọn mục tiêu chính của **dashboard khám phá**.
4. Ba loại dashboard khác nhau chủ yếu theo **biểu đồ** hay **quyết định**? Giải thích.
5. Cho ba câu hỏi: (i) “Có nên đổi ưu tiên quý?”, (ii) “Ticket P0 nào cần xử lý ngay?”, (iii) “Vì sao confirmation rate giảm ở vùng Nam?”. Gắn mỗi câu với đúng loại dashboard.
6. Một giám đốc mở một bảng xử lý P0. Bảng đó nên được phân loại thế nào và vì sao?
7. Một analyst có dashboard refresh mỗi phút để thử phân nhóm. Nó tự thành operational không?
8. Nêu ba thành phần tối thiểu của KPI card điều hành giúp tránh hiểu sai.
9. Vì sao dashboard vận hành cần **ID, owner, due time và runbook**, không chỉ tổng số ticket?
10. Vì sao dashboard khám phá nên hiển thị **numerator và denominator** cùng tỷ lệ?
11. Đơn vị metric `booking_confirmed_24h_rate_v1` là gì?
12. Viết công thức **start rate**, confirmation rate và confirmed per eligible session.
13. Trong bảng cohort, có bao nhiêu dòng, tuần và khu vực? Nêu chính xác hai tuần.
14. Tính tổng eligible sessions, booking starts và confirmed24h của W1.
15. Tính tổng eligible sessions, booking starts và confirmed24h của W2.
16. Tính confirmation rate W1.
17. Tính confirmation rate W2 với sáu chữ số thập phân ở dạng tỷ lệ nếu cần.
18. Tính thay đổi W2–W1 theo **điểm phần trăm**.
19. Tính thay đổi **tương đối** W2 so với W1 theo phần trăm.
20. Tính confirmation rate W1 và W2 của vùng Bắc.
21. Tính confirmation rate W1 và W2 của vùng Nam và mức đổi pp.
22. Lấy trung bình **không trọng số** confirmation rate của hai vùng ở W2, được bao nhiêu?
23. Tính **pooled confirmation rate** W2 đúng cách.
24. Tỷ trọng **booking starts** vùng Bắc/Nam trong W2 là bao nhiêu?
25. Tỷ trọng **booking starts** vùng Bắc/Nam trong W1 là bao nhiêu?
26. Dùng mix W1 60/40 chuẩn hóa confirmation rates W2, kết quả là bao nhiêu?
27. So standardized W2 với W1, thay đổi bao nhiêu pp? Vì sao khác observed delta?
28. Tỷ lệ confirmed24h/booking starts gộp **cả hai tuần** là bao nhiêu?
29. Tính start rate của W1 trên eligible sessions.
30. Tính start rate của W2 trên eligible sessions.
31. Tính confirmed24h per eligible session của W1 và W2.
32. Vì sao chỉ có hai tuần không đủ kết luận có **xu hướng bền vững** hoặc một thay đổi gây hiệu quả?
33. Vì sao không được gọi 351/480 là “tỷ lệ toàn khách hàng xác nhận”?
34. Tại sao cohort tuần 12–18/10 cần maturity ≥24h sau booking start trước khi công bố?
35. Trong SQL, `NULLIF(SUM(starts),0)` giúp tránh lỗi/diễn giải nào?
36. Vì sao `AVG(region_rate)` có thể làm sai tỷ lệ tổng?
37. Nếu một người tạo hai booking starts trong hai session, cần kiểm grain và keys thế nào?
38. Thời điểm **as-of** của bảng 12 ticket là khi nào?
39. P0, P1, P2 có ngưỡng first response **giả định** lần lượt bao nhiêu phút?
40. Tại snapshot có bao nhiêu ticket `open`?
41. Có bao nhiêu ticket `resolved`?
42. Có bao nhiêu ticket đã có `first_response_at`, bất kể còn open hay resolved?
43. Có bao nhiêu ticket **open nhưng chưa first response**?
44. Những ID nào thuộc hàng đợi **open, unanswered và overdue**?
45. Tính tuổi và phút quá hạn của K01, K02, K03 tại 12:00.
46. K04 và K05 còn bao nhiêu phút đến ngưỡng first-response SLA?
47. Ticket nào đã phản hồi **trễ**, mỗi ticket trễ bao nhiêu phút?
48. Trong bảy ticket đã phản hồi, có bao nhiêu đúng hạn?
49. Vì sao 5/7 responded-on-time không được gọi là SLA compliance của cả 12 ticket/tháng?
50. Vì sao K10 vẫn `open` nhưng không thuộc **unanswered overdue queue**?
51. Vì sao K01 P0 phải ưu tiên dù quá hạn 25 phút, ít hơn K02/K03 30 phút?
52. Nếu nguồn ticket dừng nhận events 40 phút, dashboard hiện “0 P0”, phải hiển thị/rà soát thế nào?
53. Phân biệt event time, ingestion time, snapshot as-of và last refresh.
54. Vì sao không được dùng backlog snapshot 19/10 để nói nó **gây** confirmation rate cohort chốt 21/10 giảm?
55. Nêu quyền xem/điều khiển khác nhau giữa executive viewer, on-call operator và analyst.
56. Vì sao drill-down tổ hợp bộ lọc có n=1 vẫn có privacy risk dù không hiển thị tên?
57. Vì sao không dùng mỗi màu đỏ/xanh để mã hóa trạng thái KPI/SLA?
58. Đề xuất một loại chart/display phù hợp cho từng nhiệm vụ: (i) KPI theo tuần, (ii) triage P0, (iii) phân tích tỷ lệ theo vùng.
59. Nếu đổi từ confirmed within24h thành confirmed any time, có được giữ nguyên metric version không?
60. Khi mẫu số booking starts bằng0, tỷ lệ nên hiển thị gì?
61. Target 74% là ngưỡng quản trị hay kết quả kiểm định thống kê? Nếu W2 đạt73,125%, có kết luận tác động sản phẩm không?
62. Chênh giữa AVG regional rates và pooled rate trong case này đã là **Simpson's paradox đảo chiều** chưa?
63. Analyst thử 30 phân nhóm rồi chọn nhóm giảm lớn nhất. Những rủi ro thống kê nào phát sinh?
64. Chênh W1→W2 vùng Nam có thể do những nguyên nhân dữ liệu/thiết kế quan sát nào ngoài sự cố sản phẩm?
65. Vì sao alert cần dedup, acknowledgement và cơ chế escalation?
66. Nêu ít nhất bốn kiểm tra data quality cho cohort hoặc ticket tables.
67. Vì sao `ticket_open_count` và `tickets_created_count` không được cùng đặt một nhãn “tổng ticket hôm nay”?
68. Nêu ít nhất ba chỉ tiêu **chất lượng sử dụng/ra quyết định** của dashboard tốt hơn chỉ đếm page views.
69. Nêu hậu quả của một dashboard không công bố metric version, as-of và source health.
70. Viết memo 8–10 câu: phân loại dashboard theo vai trò, số booking cohorts hai tuần, delta rate, breakdown vùng, ba ticket cần xử lý, giới hạn source/snapshot, hành động tiếp theo và trách nhiệm xác minh.

## 41. Gợi ý tự đối chiếu và đáp án

Phần này là **đáp án cho hai bộ dữ liệu hư cấu** được định nghĩa ở mục 9 và 12. Chúng không dựa trên kết quả truy vấn một hệ thống doanh nghiệp thực. Các số demo hoàn toàn không phải KPI, SLA hay tình trạng ticket đang xảy ra.

1. **Dashboard điều hành** trả lời “chúng ta có đạt mục tiêu, cần đổi chiến lược hoặc ưu tiên nguồn lực không?”, dựa trên KPI đã chứng thực, xu hướng, mục tiêu, rủi ro và owner.
2. **Dashboard vận hành** trả lời “hiện việc gì cần được xử lý và ai chịu trách nhiệm?”, cần entity/queue hiện hành, độ trễ, priority, runbook và action link.
3. **Dashboard khám phá** giúp analyst tách nhóm, kiểm số liệu/mẫu số, tìm mối liên hệ và xây giả thuyết cần kiểm trước khi khuyến nghị.
4. Phân biệt theo **quyết định và workflow**, không chỉ theo chart. Cùng line chart có thể phục vụ quản trị mục tiêu hoặc khám phá dưới mức tương tác khác.
5. (i) **Điều hành**, (ii) **vận hành**, (iii) **khám phá**. Dashboard có thể liên kết từ overview qua detail nhưng mỗi role có hành động khác.
6. Vẫn là **operational incident view** vì nhiệm vụ là xử lý P0. Danh tính người xem không làm thay đổi loại quyết định; sau incident có thể tạo executive postmortem.
7. **Không.** Refresh rate chỉ là đặc tính dữ liệu. Nếu analyst thử hypothesis mà không có owner, action runbook và triage, đó là exploratory monitoring.
8. Cần ít nhất **tên metric/denominator/period**, **numerator + denominator**, **target/reference và snapshot as-of/data health**; thêm owner/next action giúp có quyết định.
9. Tổng đỏ không chỉ ra ticket phải ưu tiên. ID/owner/due/runbook biến tín hiệu thành **hành động đúng và kiểm toán được**, tránh xếp nhầm và thao tác trùng.
10. Cùng rate70% có thể từ 7/10 hoặc 7.000/10.000; số mẫu, độ tin cậy và relevance khác. Số tử/mẫu cũng giúp phát hiện denominator sai.
11. Một **booking start hợp lệ** là observation unit; numerator là starts confirmed trong 24h, denominator là tất cả booking starts cùng cohort. Nó không là tỷ lệ người dùng.
12. **Start rate** = booking starts/eligible sessions; **confirmation rate** = confirmed24h/starts; **confirmed per session** = confirmed24h/eligible sessions, cùng cohort semantics.
13. **4 rows**, **2 weeks** (05–11/10 và 12–18/10/2026), **2 vùng** Bắc/Nam; mỗi row là một (week, region).
14. W1 eligible **1.800**, starts **400**, confirmed24h **300**.
15. W2 eligible **2.100**, starts **480**, confirmed24h **351**.
16. W1 \(300/400=\boxed{75,00\%}\).
17. W2 \(351/480=\boxed{0,731250}\) ở dạng tỷ lệ, hay **73,125%≈73,13%**.
18. \(73,125\%-75,00\%=\boxed{-1,875\text{ điểm phần trăm}}\).
19. \((0,73125/0,75-1)\times100=\boxed{-2,50\%}\) thay đổi tương đối. Không nhầm với −1,875 pp.
20. Bắc W1 \(180/240=75\%\), W2 \(225/300=75\%\); **0 pp** thay đổi.
21. Nam W1 \(120/160=75\%\), W2 \(126/180=70\%\); **−5 pp** thay đổi.
22. Mean vùng không trọng số W2 \((75\%+70\%)/2=\boxed{72,5\%}\); **không** là pooled rate.
23. Pooled W2 \((225+126)/(300+180)=351/480=\boxed{73,125\%}\).
24. W2: Bắc **300/480=62,5%**, Nam **180/480=37,5%** starts.
25. W1: Bắc **240/400=60%**, Nam **160/400=40%** starts.
26. Standardized W2 theo mix W1: \(0,6(75\%)+0,4(70\%)=\boxed{73,00\%}\).
27. Chuẩn hóa W2 so W1: \(73\%-75\%=\boxed{-2,00\text{ pp}}\). Observed −1,875 pp khác vì tỷ trọng Bắc (rate cao hơn) **tăng từ60 lên62,5%**, kéo pooled W2 lên +0,125 pp so mix cố định.
28. Gộp 2 tuần: \((300+351)/(400+480)=651/880\approx\boxed{73,9773\%}\). Mẫu số là 880 booking starts, không là 3.900 eligible sessions.
29. Start rate W1 \(400/1800\approx\boxed{22,22\%}\).
30. Start rate W2 \(480/2100\approx\boxed{22,86\%}\).
31. Confirmed per eligible session W1 \(300/1800\approx\boxed{16,67\%}\); W2 \(351/2100\approx\boxed{16,71\%}\). Đây khác confirmation rate trên booking starts.
32. Hai điểm thời gian không xác định seasonality, drift, biến động ngẫu nhiên hay thay đo lường; một khác biệt trước–sau không có counterfactual và không tự là causal effect.
33. Unit là **booking starts** và có thể cùng user tạo nhiều starts; cohort chỉ là eligible starts trong hai tuần, không đại diện mọi khách hàng.
34. Booking bắt đầu cuối 18/10 có thể confirmed vào cuối 19/10. Nếu chốt trước đủ 24h và source watermark, numerator bị thiếu có hệ thống; tỷ lệ tuần mới thấp giả.
35. `NULLIF` trả NULL khi tổng starts bằng0, tránh chia0 và tránh hiển thị **0% giả** cho nhóm không có mẫu đủ điều kiện.
36. AVG theo vùng gán trọng số bằng nhau cho 2 nhóm, dù W2 Bắc có300 starts, Nam180. Pooled đúng phải là SUM(confirmed)/SUM(starts).
37. Chốt grain là **một booking start hợp lệ** và kiểm unique booking_id, session-to-booking cardinality và event dedup. Không coi số booking starts đương nhiên ≤ số sessions trong mọi mô hình.
38. **19/10/2026 lúc 12:00 +07**, timezone Asia/Ho_Chi_Minh, độc lập với snapshot executive21/10.
39. Ngưỡng minh họa **P0=15 phút, P1=60 phút, P2=240 phút**, tính 24/7 và chỉ là giả định bài học.
40. **8 open**: K01, K02, K03, K04, K05, K06, K09, K10.
41. **4 resolved**: K07, K08, K11, K12.
42. **7 đã có first response**: K06, K07, K08, K09, K10, K11, K12.
43. **5 open chưa first response**: K01, K02, K03, K04, K05.
44. **K01, K02, K03** là open, unanswered và overdue tại as-of; không gồm K10 vì đã phản hồi dù trễ.
45. K01: elapsed **40 phút**, SLA15, overdue **25**. K02: elapsed **90**, SLA60, overdue **30**. K03: elapsed **270**, SLA240, overdue **30**.
46. K04 P2: 240−180=**60 phút** còn lại; K05 P1: 60−15=**45 phút**.
47. **K08** P1 phản hồi sau90 phút so SLA60 → trễ **30**; **K10** P2 sau300 so SLA240 → trễ **60**.
48. **5/7 đã phản hồi đúng hạn**: K06, K07, K09, K11, K12. K08/K10 là hai responded late.
49. Tập bảy đã phản hồi có **selection/censoring**; 5 chưa phản hồi có 3 quá hạn, 2 chưa đến hạn; còn K11 từ ngày trước. Muốn SLA rate toàn kỳ cần một cohort/eligible denominator đã đủ cửa sổ, đúng lịch SLA, dedup và maturity.
50. K10 open vì **chưa resolved**, nhưng first response có lúc11:00 nên không còn **unanswered**. Nó thuộc late-responded review và resolution backlog, không thuộc hàng đợi chưa trả lời.
51. **Priority P0** là thứ tự escalation theo policy giả định, nên K01 cần xử lý trước dù overdue25 < K02/K03 overdue30. Không chỉ sort elapsed descending.
52. Hiển thị **data stale/degraded/unknown**, as-of và source watermark; kiểm hệ thống nguồn/fallback. Không coi “0 P0” là an toàn khi nguồn down.
53. **Event time:** khi ticket/booking xảy ra; **ingestion:** khi hệ thống nhận; **snapshot as-of:** trạng thái logic tại mốc chọn; **last refresh:** lần giao diện/pipeline cập nhật thành công. Chúng không nhất thiết trùng.
54. Hai bộ không có booking↔ticket key, grain và thời điểm chốt khác nhau; correlation chưa được kiểm, không có causal identification. Không dùng một snapshot giải thích metric cohort.
55. Executive xem **aggregate certified KPIs**; on-call xem/sửa ticket **được phân quyền** với audit; analyst được drill/khám phá theo RLS/privacy, nhưng không tự publish KPI hay thao tác ticket ngoài vai trò.
56. Tổ hợp vùng, thời gian, sản phẩm và nhóm có thể xác định lại một cá nhân dù tên đã ẩn. Cần cell suppression/minimum cell sizes, access control và review nguy cơ liên kết.
57. Vì có người không phân biệt màu, màn hình không hỗ trợ màu hoặc màu bị hiểu khác; cần **text status, icon/shape, contrast và accessibility label**.
58. (i) **Line chart hoặc KPI trend card** với kỳ/mẫu số/target; (ii) **bảng ticket ưu tiên có owner/due/action**; (iii) **bar/dot plot theo vùng kèm numerator/denominator**, cho phép drilldown.
59. **Không.** Metric semantics đổi; phải version, review và migrate/re-label historical periods hoặc công bố structural break.
60. **N/A / NULL / không xác định**, kèm n=0, không tự chuyển thành0% hoặc100%.
61. Target74% là **ngưỡng quản trị hư cấu**, không là statistical test. W2 rate73,125% thấp hơn target nhưng không chứng minh nguyên nhân sản phẩm; cần QA, uncertainty và business impact.
62. **Chưa.** Bảng thể hiện weighted-vs-unweighted discrepancy và composition effect, **không có đảo chiều hướng quan hệ kiểu Simpson**.
63. **Multiple testing, selection bias/p-hacking, overfitting to noise**, vấn đề phân nhóm n nhỏ và post hoc storytelling. Cần hypothesis preregistration khi có thể, correction/validation và sample size review.
64. Các khả năng: channel/device mix, region attribution, event dedup, ETL lag, incomplete24h window, cohort composition, traffic/marketing changes, seasonality, sampling, non-random user mix hoặc confounders; chưa khẳng định nguyên nhân nào.
65. **Dedup** tránh thông báo lặp từng refresh; **acknowledgement** biết ai nhận; **escalation** xử lý khi không ai phản hồi/priority cao; còn cần data-health guardrails và resolution confirmation.
66. Ví dụ: unique `(week,region)`; `0≤confirmed≤starts`; counts nonnegative và không NULL; source freshness; time-zone cutoff; unique ticket_id; response≥created; first_response≤as-of; priority mapping hợp lệ; no duplicate events.
67. `ticket_open_count` là **current backlog tại as-of**, `tickets_created_count` là **số ticket tạo trong kỳ**. Chúng có time/grain khác, nên một label mơ hồ gây so sai.
68. Ví dụ: **time-to-triage**, task completion, missed-P0 rate, duplicate-action rate, decision latency, alert precision, data incidents, accessibility task success; không chỉ page views.
69. Người xem không biết KPI thuộc **phiên bản nào**, dữ liệu cập nhật tới đâu, hay nguồn có bị lỗi; có thể so sai các kỳ, hành động trên stale data hoặc tưởng0 do source down là tình trạng bình thường.
70. Ví dụ memo: “Dashboard điều hành dùng **booking-start cohorts đã chốt ngày21/10/2026**, còn dashboard vận hành dùng snapshot **ticket lúc19/10/2026 12:00 +07**; dashboard khám phá giúp kiểm giả thuyết từ hai nguồn theo phạm vi riêng. Trong hai tuần hư cấu, confirmed24h rate trên booking starts chuyển từ **300/400=75,00%** xuống **351/480=73,125%**, tức **−1,875 điểm phần trăm**. Bắc giữ75%, Nam giảm từ75% xuống70%; đó là tín hiệu cần điều tra **data quality và channel/region mix**, không khẳng định nguyên nhân. Operational queue có **8 open tickets**, trong đó **5 chưa first response**, **3 đã quá hạn**, gồm **K01 P0 quá hạn25 phút**. Operator được phân quyền cần kiểm freshness và ưu tiên triage K01 theo runbook, sau đó K02/K03. Lãnh đạo có thể giao owner phân tích hiệu quả/cohort maturity trước khi thay đổi ưu tiên sản phẩm. Analyst cần tái lập tử/mẫu, kiểm missingness, segment breakdown, độ bất định và dữ liệu liên kết được phép. Hai dataset không có khóa linkage, snapshot khác và không đo cùng outcome nên **không suy nhân quả** giữa chúng. Dashboard production cần metric version, as-of/watermark, privacy/RLS, owner và alert escalation. Mọi chỉ số/threshold ở đây chỉ là **ví dụ hư cấu**, không phải KPI hay SLA của doanh nghiệp.”

## 42. Checklist trước khi thiết kế, review hoặc công bố dashboard

### 42.1. Quyết định và người dùng

- [ ] Đã xác định **ai dùng** dashboard, chức danh không thay thế nhu cầu quyết định.
- [ ] Có mô tả rõ **quyết định/hành động** sau khi thấy thay đổi KPI hoặc alert.
- [ ] Dashboard được phân loại điều hành, vận hành, khám phá **theo workflow**, không chỉ hình vẽ.
- [ ] Mỗi vai trò có quyền truy cập và quyền hành động được ghi rõ.
- [ ] Có owner của business metric, data, giao diện và người xử lý escalation.
- [ ] Đã phỏng vấn người xem về một việc thực sự họ cần làm lặp lại.
- [ ] Câu hỏi ad hoc không bị ép xây dashboard bảo trì vĩnh viễn.
- [ ] Mỗi card/charts có lý do phục vụ quyết định.
- [ ] Có decision log hoặc đường ghi lại action khi phù hợp.
- [ ] Bài toán vừa chiến lược vừa xử lý tức thời được tách views và liên kết rõ.

### 42.2. Metric contract và tính toán

- [ ] Có numerator, denominator, unit, event/cohort window, timezone.
- [ ] Định nghĩa `booking_confirmed_24h_rate_v1` không bị trộn với confirmed any time.
- [ ] Có điều kiện eligibility và cohort maturity trước khi chốt.
- [ ] Tổng rate tính **SUM(numerator)/SUM(denominator)**.
- [ ] Không dùng AVG of percentages trừ khi business question thực sự là average group rate.
- [ ] Mọi tỷ lệ có sample sizes và quy tắc xử lý n=0.
- [ ] Phân biệt **điểm phần trăm** và **% thay đổi tương đối**.
- [ ] Không dùng cùng tên cho ticket open backlog và tickets created trong kỳ.
- [ ] Đã phân biệt **first response**, **resolution** và SLA đã đủ theo dõi.
- [ ] Duplicate/reopened tickets, user-session-booking cardinality được kiểm.
- [ ] Có version, changelog, lineage và business/data owner.
- [ ] Thay contract có migration/backfill hoặc structural-break marker.
- [ ] Các chart drilldown reconcile về tổng cùng lọc và snapshot.

### 42.3. Điều hành

- [ ] Trang đầu chỉ có KPI quan trọng, target/reference và period đã rõ.
- [ ] Có historical trend đủ kỳ, không nối dữ liệu chưa mature như dữ liệu chốt.
- [ ] Có numerator/denominator và cảnh báo sample nhỏ khi cần.
- [ ] Có breakdown phục vụ phân bổ owner/nguồn lực.
- [ ] Có guardrails về quality/safety/cost bên cạnh KPI giá trị.
- [ ] Có interpretation với **mức bằng chứng** thay vì causal claim tự động.
- [ ] Cần decision review có owner và next action cụ thể.
- [ ] Snapshot as-of và metric version hiển thị/tra được.
- [ ] Chênh với target không bị gọi là statistical significance.
- [ ] Không so GMV với contribution, booking starts với users hoặc cohort khác định nghĩa.

### 42.4. Vận hành

- [ ] Hàng đợi entity-level có ID, priority, created, age/due, status và owner.
- [ ] First response hợp lệ được định nghĩa theo nguồn/policy thực tế.
- [ ] Phân biệt open backlog và unanswered queue.
- [ ] Phân biệt unanswered overdue và late responded.
- [ ] SLA đúng effective date, business hours, pauses và escalation policy.
- [ ] Có data freshness, last successful refresh, source watermark và stale flag.
- [ ] Nguồn lỗi không hiển thị **0 bình thường**.
- [ ] Alerts có dedup, acknowledge, escalation và resolution validation.
- [ ] P0 và sự cố nghiêm trọng không bị xếp thấp chỉ vì overdue ngắn hơn.
- [ ] Nút/link thao tác được kiểm quyền, audit logs và fallback.
- [ ] Có runbook khi data degraded, ticket routing lỗi hoặc on-call không phản hồi.
- [ ] Đã test tình huống cập nhật chậm, duplicate events, status đảo và ticket reopen.
- [ ] Không dùng phần trăm snapshot censored như monthly SLA compliance.

### 42.5. Khám phá và phân tích

- [ ] Có thể tách theo region/channel/device/cohort khi hợp lý và được phép.
- [ ] Numerator và denominator đi cùng mọi tỷ lệ subgroup.
- [ ] Có xác minh filter state, metric code, snapshot và SQL/data lineage.
- [ ] Có sample-size, missingness và incomplete-period warnings.
- [ ] Có hướng dẫn không chọn subgroup cực trị rồi kể câu chuyện nhân quả.
- [ ] Có đánh giá confounding, channel mix và selection bias.
- [ ] Có xem multiple comparisons/p-hacking khi khảo sát nhiều phân đoạn.
- [ ] Nếu cần kết luận tác động can thiệp, có thiết kế causal riêng.
- [ ] Exploratory metric cần owner/QA trước khi nâng thành certified KPI.
- [ ] Saved view có filter/version để người khác tái lập.
- [ ] Không tự join hai bảng khác grain/snapshot khi thiếu khóa và assumptions.

### 42.6. Thiết kế, vận hành sản phẩm và bảo mật

- [ ] Chọn chart phù hợp nhiệm vụ đọc, không dùng chỉ số màu vô nghĩa.
- [ ] Có accessibility: contrast, text status, keyboard/screen reader nếu áp dụng.
- [ ] Hiển thị địa phương hóa ngày, múi giờ, phần trăm và đơn vị.
- [ ] Có small-cell suppression và row-level security theo policy.
- [ ] Không để drill-down tiết lộ PII hoặc nhóm nhạy cảm không cần thiết.
- [ ] Export/share được kiểm quyền và ghi audit khi cần.
- [ ] Performance, caching và refresh cadence đáp ứng decision latency.
- [ ] Pipeline/data quality monitoring và outage fallback đã được kiểm thử.
- [ ] Có process đánh giá use/adoption dựa trên **task completion và action quality**, không chỉ page views.
- [ ] Có owner review định kỳ, sunset dashboard không còn giá trị.
- [ ] Mọi ví dụ và số liệu mô phỏng được ghi rõ **hư cấu**, không phải KPI hoặc SLA thực.

## 43. Tổng kết

**Dashboard điều hành** tập trung vào **có đi đúng mục tiêu không và nên thay ưu tiên nào**, nên cần KPI đã chứng thực, xu hướng theo kỳ chốt, ngưỡng/target, ngữ cảnh và owner ra quyết định. **Dashboard vận hành** tập trung vào **có việc gì cần xử lý ngay**, nên cần hàng đợi trạng thái hiện tại, ID, mức ưu tiên, due time, độ trễ dữ liệu, owner và runbook. **Dashboard khám phá** tập trung vào **vì sao chỉ số thay đổi và giả thuyết nào đáng kiểm**, nên cần khả năng phân rã, numerator/denominator, dữ liệu lineage, cảnh báo sai lệch và giới hạn suy luận. Cùng một biểu đồ có thể xuất hiện ở nhiều loại, nhưng **quyết định và cách sử dụng** mới phân biệt được.

Trong case **booking cohort hư cấu**, tỷ lệ confirmed trong 24h trên booking starts chuyển từ **300/400=75,00%** ở tuần 05/10 xuống **351/480=73,125%** ở tuần 12/10, giảm **1,875 điểm phần trăm**. Bắc giữ **75%**, Nam giảm từ **75% xuống70%**. Điều đó đủ để **điều tra** định nghĩa, mẫu số và nguồn theo vùng, nhưng không đủ để kết luận nguyên nhân hay tác động của chính sách. Nếu lấy trung bình hai tỷ lệ vùng W2 sẽ ra **72,5%**, sai so với pooled **73,125%** do mẫu số khác nhau.

Trong case **ticket hư cấu độc lập**, tại **19/10/2026 12:00 +07** có **8 tickets open**, **5 open chưa phản hồi**, **3 trong số này quá hạn** theo ngưỡng giả định, gồm **K01 ưu tiên P0 quá hạn25 phút**. K08 và K10 **đã phản hồi trễ** là hai trường hợp lịch sử khác với ba ticket hiện chưa phản hồi quá hạn; một operational view tốt phải tách chúng. Không dùng 12 tickets snapshot này để báo tỷ lệ SLA cả tháng hay nối nó với dữ liệu booking cohort được chốt ngày21/10 khi chưa có nguồn liên kết hợp lệ.

**Ghi nhớ cuối bài:** trước khi mở công cụ BI, hãy viết rõ **ai ra quyết định, họ cần hành động nào, metric có unit/mẫu số và phiên bản gì, dữ liệu tươi đến đâu, quyền truy cập ra sao, và phải làm gì khi chỉ số xấu hoặc nguồn dữ liệu lỗi**. Một dashboard đáng tin không chỉ hiển thị sự thật đã đo — nó còn nói rõ **sự thật đó được đo như thế nào và hành động nào là hợp lệ**.


