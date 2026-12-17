# Chuẩn bị phụ lục phương pháp để người đọc kiểm tra chi tiết

## 1. Phụ lục phương pháp là lời mời kiểm tra, không phải kho giấu công thức

Giả sử một cuộc họp Product nhận được câu kết luận trên slide:

> “Màn xác nhận đặt thuê B tăng tỷ lệ booking confirmed thêm **2,0 điểm phần trăm** trong một thử nghiệm giả định. Điểm ước lượng lợi ích ròng nếu mở rộng tới 40.000 người dùng là **+72 triệu VNĐ**, nhưng bằng chứng chưa loại trừ trường hợp không đạt hòa vốn theo chi phí giả định.”

Người phê duyệt có quyền hỏi: **“Lấy 2,0 điểm phần trăm ở đâu? Tỷ lệ được tính trên những ai? Đã loại người dùng nào? Bookings đã xác nhận thật hay chỉ là lượt nhấn? Tại sao 72 triệu chỉ là ước lượng? Cận dưới nằm đâu? Nếu có dữ liệu đến muộn thì kết luận thay đổi thế nào?”**

Một bản kể chuyện bằng dữ liệu đáng tin không đòi người nghe **tin analyst chỉ vì analyst giỏi**. Nó cung cấp một **phụ lục phương pháp (*methodology appendix*)** đủ rõ, gọn và có thể truy vết để người kiểm tra lần ngược:

\[
\boxed{
\text{Kết luận}
\rightarrow\text{Con số và mẫu số}
\rightarrow\text{Dữ liệu + thời điểm}
\rightarrow\text{Phép biến đổi}
\rightarrow\text{Phương pháp + giả định}
\rightarrow\text{Kiểm tra và giới hạn}.
}
\]

Đây là kỹ năng thuộc chương **Kể chuyện bằng dữ liệu** của mô-đun **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Phụ lục không phải một bài học lập trình tách rời; nó là **phần kiểm chứng được của lập luận hướng tới quyết định**.

**Tất cả số liệu, tên bảng, thời điểm, chi phí, guardrails và outcome trong bài là dữ liệu tổng hợp giả định phục vụ giảng dạy.** Chúng không phải dữ liệu công ty, chính sách rollout hay kết luận về khách hàng thật.

## 2. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích **phụ lục phương pháp phục vụ ai** và khác gì với slide điều hành, mã nguồn, nhật ký thử nghiệm hoặc báo cáo khoa học.
2. Thiết kế **claim–evidence map**: mỗi phát biểu quan trọng có ID, số liệu, đơn vị, nguồn, phiên bản và caveat.
3. Viết **metric contract**: tử số, mẫu số, đơn vị, cửa sổ thời gian, điều kiện đủ, trường hợp loại trừ, data maturity và nguồn chuẩn.
4. Lưu **data manifest, lineage, transformation versions, as-of và quality gates** mà không làm lộ thông tin nhạy cảm.
5. Trình bày **phương pháp thống kê** với estimand, thiết kế, giả định, SE/CI và những điều không thể suy ra.
6. Nối một **economic projection** với margin, cost, scale, khoảng bất định và sensitivity.
7. Ghi nhận **dữ liệu thiếu, late events, dedup, SRM, guardrails và external validity** trước khi đưa con số vào câu chuyện.
8. Chuẩn bị phụ lục đủ tầng: **một trang cho người chất vấn quyết định** và **phần kỹ thuật cho người tái lập**.
9. Chọn **biểu đồ, thuyết minh, nguồn ảnh/chỉ số và đường tham chiếu** có thể kiểm tra, tránh phóng đại thị giác.
10. Viết SQL/Python/R tự chứa để đối soát số học và nêu chính xác giới hạn của việc tái lập bằng bộ số liệu tổng hợp.
11. Phân biệt **tái lập tính toán** với **xác minh dữ liệu nguồn và tính hợp lệ nhân quả**.
12. Hoàn thành bài tập độc lập: chuẩn bị phụ lục cho một trường hợp có số liệu khác và sửa các lỗi diễn giải thường gặp.

## 3. Đối tượng đọc phụ lục và mức độ kiểm chứng

| Người đọc | Câu hỏi họ phải kiểm tra được | Phần phụ lục ưu tiên |
| --- | --- | --- |
| **Decision owner** | Quyết định dựa trên những giả định và điểm chưa chắc nào? | Claim ledger, effect/chi phí, decision gate |
| **Product** | Chỉ số này phản ánh hành vi nào và dân số nào? | Định nghĩa KPI, nhóm đủ điều kiện, bối cảnh UX |
| **Finance** | Giá trị kinh tế có tính đúng contribution và cost không? | Economics, mức hòa vốn, sensitivity |
| **Operations/Risk** | Refunds/support và tình huống xấu có bị che không? | Guardrail contract, maturity, escalation |
| **Data analyst** | Có thể tính lại các số và CI không? | Grain, SQL, Python/R, formula, test |
| **Data engineer** | Dữ liệu xuất phát từ pipeline nào, bao giờ chốt? | Source, identity, lineage, watermark |
| **Experiment reviewer** | Gán nhóm, estimand và giả định suy luận có hợp lệ không? | Assignment, SRM, ITT, inference |
| **Auditor có quyền** | Báo cáo có thể kiểm chứng mà không phơi lộ PII không? | Manifest, access controls, revision log |

Không phải ai cũng được đọc **raw-level data**. Một phụ lục công khai cho lãnh đạo có thể chứa **số tổng hợp và mô tả phương pháp**; phần truy vấn dữ liệu nhạy cảm phải được đặt trong vùng **phân quyền**, không công bố link không kiểm soát để “minh bạch”.

## 4. Một câu chuyện nên có **hai tầng bằng chứng**

**Tầng A — có thể đọc trong vài phút:** kết luận, phạm vi, effect, cận bất định, chỉ số bảo vệ, quyết định được đề xuất và những giả định có thể đảo ngược kết luận. Không buộc người duyệt đọc 400 dòng SQL.

**Tầng B — phụ lục kiểm toán:** danh mục nguồn, metric contract, cohort flow, mã số, timestamp, kiểm tra chất lượng, phương pháp, sensitivity, version và những câu hỏi cần người kiểm tra độc lập xác nhận.

Ví dụ cùng một claim:

| Trên slide | Trong phụ lục |
| --- | --- |
| “B cao hơn A **+2,0 pp**” | 1.080/6.000 − 960/6.000 = 0,02, nhóm gán theo user và đủ D7 |
| “95% CI khoảng **+0,656 đến +3,344 pp**” | Wald two-proportion SE, independent-user assumptions, hệ số 1,96 |
| “Điểm net **+72 triệu VNĐ**” | N=40.000, CM=150.000 VNĐ/incremental confirmed user, cost=1.200 VNĐ/eligible treated |
| “Chưa chắc vượt hòa vốn” | Hurdle +0,8 pp; lower CI +0,656 pp nằm dưới hurdle |
| “Cần xem guardrails” | 300/6.000 vs 342/6.000 support; 72/960 vs 90/1.080 refund share, maturity D30 |

**Nguyên tắc:** không thay đổi kết quả giữa hai tầng. Phụ lục có thể dài hơn, chính xác hơn về dấu thập phân và có caveats, nhưng **không được phát minh một metric hoặc mẫu số khác** chỉ để ủng hộ headline.

## 5. Bảy câu hỏi mà một phụ lục tốt phải trả lời

1. **What exactly?** Phát biểu chính là gì, định nghĩa từ/đơn vị ra sao?
2. **From whom and when?** Đơn vị, cohort, dân số thử và kỳ quan sát nào?
3. **From which sources?** Bảng/cột/event nào là nguồn chuẩn, chốt phiên bản lúc nào?
4. **How computed?** Công thức, filters, grouping, joins, treatment of missing/duplicates?
5. **How reliable?** QA, randomization, errors, CI, assumptions, bias và data maturity?
6. **How decision-relevant?** Break-even, risk, alternatives, target population và giới hạn áp dụng?
7. **How to challenge or reproduce?** Đọc bản phiên bản nào, kiểm lại bằng cách nào, ai sở hữu?

Một phụ lục chỉ có ảnh screenshot code nhưng **không có phạm vi/dữ liệu/câu hỏi** sẽ khó kiểm tra. Ngược lại, một phụ lục chỉ viết “theo dữ liệu nội bộ” mà không có lineage là **không đủ kiểm toán**, dù có slide rất đẹp.

## 6. Hồ sơ bằng chứng (*evidence pack*) tối thiểu

| Thành phần | Ví dụ tên định danh trong hồ sơ bài tập | Mục đích |
| --- | --- | --- |
| **Decision brief ID** | DS-APP-2026-01 | Nối slide với kỳ họp |
| **Claim IDs** | C01–C07 | Từng phát biểu có nguồn riêng |
| **Metric contract version** | booking-confirmed-d7/v1 | Cố định tử/mẫu và cửa sổ |
| **Dataset snapshot ID** | SYNTH-RCT-2026-09/v1 | Biết chính xác bản dữ liệu nào |
| **Data as-of** | 20/10/2026, 23:59 +07 | Không dùng dữ liệu đến sau mà không khai báo |
| **Analysis version** | analysis/v1 | Công thức, method và parameters |
| **Decision memo version** | memo/v1 | Bản gửi người phê duyệt |
| **Reviewer/owner** | Product, Finance, Data, Risk (vai trò giả định) | Trách nhiệm kiểm tra |
| **Status** | DRAFT/REVIEWED/REVISED | Phân biệt nội dung chưa xác minh |

Các định danh trên **chỉ là ký hiệu dạy học**, không chỉ đến file hoặc dữ liệu có thật. Trong môi trường thực tế, cần liên kết tới hệ thống quản lý phiên bản/lineage được cấp quyền, không tự chia sẻ ID nguồn nhạy cảm.

## 7. Bảng ánh xạ **claim → bằng chứng → phép kiểm**

| ID | Claim trong bài trình bày | Dữ kiện cần tái hiện | Kiểm tra bắt buộc |
| --- | --- | --- | --- |
| **C01** | A=16,0%, B=18,0% | 960/6.000 và 1.080/6.000 | Nguồn confirmed và denominator ITT |
| **C02** | B−A=+2,0 pp | 0,18−0,16 | Đơn vị pp, treatment−control |
| **C03** | 95% CI +0,656..+3,344 pp | SE/Wald 1,96 | Assumptions và method có ghi |
| **C04** | Hòa vốn ở +0,8 pp | 1.200/150.000 | Đúng đơn vị incremental cost/margin |
| **C05** | Net point +72 triệu | 40.000×(0,02×150.000−1.200) | N, CM, cost, missing fixed costs |
| **C06** | Support B cao hơn mô tả +0,7 pp | 342/6.000−300/6.000 | Không gọi causal harm nếu chưa kiểm định |
| **C07** | Refund share 7,5% vs 8,33% | 72/960 và 90/1.080 | Post-treatment denominator, đủ D30 |

Trong hồ sơ thật, mỗi ID cần thêm **source query/run ID, data version, chart/table ID, validation owner và trạng thái**. Không nhất thiết tạo một tài liệu mới cho từng claim; có thể dùng một bảng duy nhất với liên kết có quyền.

## 8. Bộ dữ liệu giả định xuyên suốt

Một thử nghiệm giao diện B so với A, chỉ dùng để minh họa cách viết phụ lục:

| Thuộc tính | Quy ước của toy |
| --- | --- |
| **Đơn vị phân bổ** | canonical eligible user, random 1:1, arm cố định |
| **Giai đoạn gán** | 01–14/09/2026, giờ địa phương Asia/Ho_Chi_Minh |
| **Primary outcome** | Có ít nhất một booking confirmed trong **7 ngày sau assignment** |
| **Secondary guardrails** | Người liên hệ support trong D7; refunded confirmed user trong D30 |
| **Data maturity** | D7 và D30 đều đủ cửa sổ cho mọi user trước data as-of |
| **Data as-of** | **20/10/2026, 23:59 +07**, giả định source COMPLETE |
| **Counterfactual** | Randomized A/B theo user; ITT |
| **Assumptions** | Không missing, không crossover, không interference đáng kể, mỗi user đếm tối đa một lần mỗi binary outcome |
| **Business value** | CM=150.000 VNĐ/incremental confirmed user; B cost=1.200 VNĐ/eligible treated user |
| **Rollout scenario** | N=40.000 eligible users tương tự nhóm thử nghiệm |

Các giả định “randomized hợp lệ”, “source COMPLETE”, “refund D30 mature” được **đặt sẵn để tập tính toán**. Trong hệ thống thật **phải chứng minh**, không chỉ viết vào appendix rồi coi như verified.

## 9. Bảng dữ kiện đầu vào: kiểm toán được theo hàng

| Metric trên những người được gán | Control A | Treatment B |
| --- | ---: | ---: |
| **Assigned eligible users** | **6.000** | **6.000** |
| **Confirmed users D7** | **960** | **1.080** |
| **Non-converted D7** | **5.040** | **4.920** |
| **Confirmed rate D7** | **16,0%** | **18,0%** |
| **Support users D7** | **300** | **342** |
| **Support rate / assigned** | **5,0%** | **5,7%** |
| **Refunded confirmed users D30** | **72** | **90** |
| **Refund share / confirmed users** | **7,5%** | **8,33%** |
| **Refunded / all assigned** | **1,2%** | **1,5%** |

Các đẳng thức phải khớp: **6.000=960+5.040** và **6.000=1.080+4.920**. Đây chỉ là kiểm tra **số học**; không chứng minh tự thân rằng source chưa bị mất booking, phân bổ ngẫu nhiên thật hoặc refund semantics đúng.

## 10. Metric contract: một bảng định nghĩa kỹ thuật bắt buộc

| Thành phần | Contract cho primary metric |
| --- | --- |
| **Tên** | confirmed_user_rate_d7 |
| **Question** | Trong số người dùng đủ điều kiện được gán arm, bao nhiêu có booking confirmed trong D7? |
| **Grain** | Một dòng trên canonical eligible user / experiment |
| **Numerator** | Số user có ít nhất một authoritative confirmed booking trong 7×24 giờ sau assigned_at |
| **Denominator** | Số canonical eligible users đã được gán arm, **đủ maturity** |
| **Event time** | confirmed_at từ nguồn backend đã chốt |
| **Window** | assigned_at ≤ confirmed_at < assigned_at + 7×24 giờ |
| **Identity** | canonical_user_id đã dedup/resolve theo policy |
| **Eligibility** | Được xác định từ trường đã biết **trước assignment** |
| **Assigned arm** | A/B cố định, không đổi sau khi click hoặc conversion |
| **Source** | Authoritative booking status events, dedup booking_id/state transition |
| **Pending outcomes** | UNKNOWN/PROVISIONAL nếu chưa đủ cửa sổ hoặc nguồn chưa complete; không tính như zero |
| **Time zone** | Event timestamps UTC-aware; hiển thị Asia/Ho_Chi_Minh |
| **Metric version** | booking-confirmed-d7/v1 |

**D7 ở đây nghĩa là đúng 7×24 giờ kể từ assignment**, không phải “đến hết ngày lịch thứ bảy” hay “7 calendar dates tính cả ngày bắt đầu”. Nếu nghiệp vụ dùng calendar-day D0–D6 thì phải định nghĩa riêng; **không đổi công thức giữa biểu đồ và SQL**.

## 11. Data dictionary đủ để người khác hiểu kết quả

| Trường minh họa | Kiểu/đơn vị | Nguồn hoặc vai trò | Kiểm soát |
| --- | --- | --- | --- |
| experiment_id | string | Assignment log | Đúng test/version |
| canonical_user_id | protected ID | Identity mapping | Một người/arm |
| assigned_at | timestamp with timezone | Experiment allocator | Không null, đúng window |
| arm | enum A/B | Allocator | Không crossover |
| eligible_before_assignment | boolean | Pre-treatment rules | Không dùng biến hậu treatment |
| booking_id | protected ID | Backend booking | Dedup |
| confirmed_at | timestamp with timezone | Authoritative event | Window D7 |
| booking_status | enum/state | Booking lifecycle | Không nhầm STARTED/REQUESTED |
| support_contact_at | timestamp | Support system | D7, dedup user |
| refund_at / refunded state | timestamp/state | Payment/refund source | D30, status maturity |
| source_complete_until | timestamp | Data platform | Watermark kiểm tra completeness |
| unit_cm_vnd | VND / incremental booking | Finance assumption | Phân biệt GMV với CM |
| cost_per_treated_vnd | VND / assigned B user | Product/Finance assumption | Không chỉ người converted |

Trường ID riêng tư phải được **phân quyền**. Tên cột là **giả định dạy học**, không phải schema thật; người học phải chuyển metric contract thành các trường chính xác của nguồn đang sử dụng trước khi lập bảng production.

## 12. Dataset manifest: nguồn nào, thời điểm nào, trạng thái nào?

Một manifest tham khảo:

| Nguồn | Dataset role | Coverage theo toy | Quality status | Owner |
| --- | --- | --- | --- | --- |
| experiment assignment | Denominator/arm | 01–14/09/2026 | Assumed COMPLETE | Experiment platform |
| authoritative bookings | Confirmed outcomes | Assigned_at đến +7×24 giờ | Assumed COMPLETE | Booking backend |
| support ticket source | Support user D7 | Theo user/window | Assumed COMPLETE | Support data |
| refund ledger | Refunded confirmed D30 | Assigned_at đến +30×24 giờ | Assumed COMPLETE | Payments/Finance |
| finance assumptions | CM/cost | Kịch bản rollout | **HYPOTHETICAL** | Finance reviewer |

Chú ý: nếu assignment cuối cùng xảy ra **14/09/2026**, cửa sổ D30 kết thúc **14/10/2026** theo quy tắc 30×24 giờ; snapshot 20/10/2026 đủ khoảng đệm trong giả định toy. **Có ngày snapshot muộn hơn không đủ để tự chứng minh nguồn đã đến hết**: vẫn phải xem watermark, backfill và cam kết finality.

## 13. Từ bảng thô tới population: vẽ *cohort flow*

Một phụ lục tốt không chỉ đưa ra “mỗi nhóm có 6.000 người”. Nó giải thích nhóm đó được hình thành thế nào:

1. Truy vấn **toàn bộ assignment log** của experiment ID/version.
2. Chuẩn hóa identity theo quy tắc đã chốt, không hợp nhất nhầm hai người.
3. Chọn người đủ điều kiện dựa trên tín hiệu **đã có trước assignment**.
4. Xác định người được gán **một lần đúng arm**; lập danh sách crossovers để điều tra.
5. Xác định **assignment timestamp** làm t0 cho outcome window.
6. Kiểm tra user đã đủ thời gian 7 ngày; những người chưa đủ phải được phân loại **pending**, không ghi là thất bại.
7. Kiểm tra source outcome đã được chốt tại **data as-of**.
8. LEFT JOIN outcome lên cohort; dùng từng user làm đơn vị binary.
9. Xác thực lại tổng người dùng theo arm với experiment platform.
10. Chỉ sau đó mới công bố tỷ lệ và CI.

Trong toy, cohort flow **đã được giả định rút gọn** thành 6.000/6.000 hợp lệ. Nếu sản xuất một appendix từ data thật, phải có bảng **included/excluded/reason/arm counts**; việc thiếu bảng này là một giới hạn kiểm toán chứ không phải bằng chứng “không ai bị loại”.

## 14. Khả năng tái lập và tính hợp lệ là hai câu hỏi khác nhau

| Câu hỏi | Có thể kiểm bằng file tổng hợp toy? | Cần bổ sung trong thực tế |
| --- | --- | --- |
| 960/6.000 có bằng 16%? | **Có** | Định nghĩa source |
| 1.080/6.000 có bằng 18%? | **Có** | Query và raw event lineage |
| CI theo formula có đúng số học? | **Có** | Assumptions và sampling design |
| Đã randomize thật? | **Không** | Allocation logs, SRM, pre-treatment balance |
| Không bị duplicate booking? | **Không** | Booking ID/event-key checks |
| Đã đủ D7/D30? | **Không** | Watermark, finality, event-time audits |
| Refund có ảnh hưởng thực do treatment? | **Chưa** | Estimand/inference thích hợp |
| Effect chuyển được sang rollout? | **Không** | Population mix, supply/interference validation |
| Margin 150.000 VNĐ có đúng? | **Không** | Finance CM audit và refund adjustments |

**Câu quan trọng nên đặt trong appendix:** “Các phép tính từ bảng aggregate đã được tái lập. Điều đó **không đồng nghĩa** dữ liệu nguồn hoặc suy luận nhân quả đã được kiểm toán độc lập.”

## 15. Timestamp, timezone, D7 và D30: một dòng thiếu có thể làm lệch kết quả

Phụ lục cần nêu chính xác:

- **Event time** từ nguồn, khác **ingestion time** (thời điểm kho dữ liệu nhận).
- **assigned_at** làm t0, thay vì ngày đầu tiên người dùng mở tính năng.
- Khoảng D7 là **[assigned_at, assigned_at + 7×24 giờ)**.
- Khoảng D30 là **[assigned_at, assigned_at + 30×24 giờ)**; cần quy định refunded event/state semantics.
- Cửa sổ **nửa mở** tránh đếm sự kiện nằm đúng endpoint vào hai kỳ.
- **UTC-aware timestamps** cho phép tính; Asia/Ho_Chi_Minh dùng khi hiển thị.
- **as-of cutoff** cho câu hỏi “tính đến lúc xuất bản đã nhận những gì?”.
- **source watermark** để chứng minh dữ liệu ít nhất đã đến cuối cửa sổ, không chỉ xem đồng hồ hệ thống.

Nếu một user được gán lúc 23:30 ngày 14/09 và một booking xác nhận lúc 00:10 ngày 15/09, event thuộc D7 dù ở **calendar date** khác. Ngược lại, một báo cáo chỉ GROUP BY ngày địa phương không thể tự thay thế kiểm tra khoảng thời gian tương đối với t0.

## 16. Duplicate keys, người dùng lặp và event lifecycle

Các lựa chọn tưởng nhỏ nhưng đổi mẫu số hoặc tử số:

| Vấn đề | Cách xử lý rõ ràng |
| --- | --- |
| User được gán hai lần cùng arm | Giữ lần gán đầu theo contract, báo duplicate rate |
| User xuất hiện ở hai arm | Flag crossover/SRM/integrity issue; không tự chọn arm “có lợi” |
| Một booking confirmation bị retry | Dedup theo booking_id + canonical confirmed state/event semantics |
| Một user có ba confirmed bookings | Vẫn là **một confirmed user** nếu primary metric là binary |
| Confirmation rồi cancellation | Xác định trước metric: confirmed-ever, net valid hoặc cancel-adjusted |
| Session IDs bị reset | Không đếm session như user và giả định độc lập |
| User identity merge sau snapshot | Cần data version và impact assessment |
| Dữ liệu source đến muộn | Bản kết quả mới có as-of/version; không sửa lặng lẽ |

Tại sao điều này quan trọng với kể chuyện? Vì câu “tăng 120 conversions” có thể có nghĩa **120 users có ít nhất một booking** hoặc **120 booking records**, ảnh hưởng trực tiếp phép nhân với contribution margin.

## 17. Missingness và dữ liệu chưa trưởng thành: không tự điền zero

Phân biệt ít nhất bốn trạng thái:

| Trạng thái | Nghĩa | Đưa vào primary metric? |
| --- | --- | --- |
| **CONFIRMED_YES** | User có authoritative booking trong D7 | Numerator=1 |
| **CONFIRMED_NO** | Đủ D7, source COMPLETE, không có booking | Numerator=0 |
| **PENDING_WINDOW** | Chưa đủ 7×24 giờ | Chưa có nhãn cuối |
| **DATA_INCOMPLETE** | Window đã đủ nhưng source chưa được xác minh | Không coi là thất bại; mở data issue |

Ở bộ toy, tất cả 12.000 users được **giả định thuộc hai trạng thái đầu**, nên 6.000−960 và 6.000−1.080 mới là số non-converted hợp lệ.

**Tình huống thay thế, không nhập vào số liệu chính:** giả sử 200 người trong arm B chưa biết outcome do nguồn mất sự kiện. Nếu gán 200 người này thành non-converted, tỷ lệ B có thể bị sai. Nếu loại họ khỏi mẫu số, kết quả cũng có thể sai do missingness phụ thuộc hành vi. Cần **điều tra và khôi phục dữ liệu**, báo arm-specific completeness và, nếu phải xử lý missing, nêu mô hình/sensitivity assumptions rõ ràng.

Một phụ lục trung thực có thể viết: “**Source maturity gate FAIL: chưa công bố ước lượng cuối cùng**”, thay vì in một CI đẹp từ dữ liệu chưa hợp lệ.

## 18. Source-of-truth và định nghĩa booking confirmed

Trong app cho thuê, người dùng có thể:

1. Mở màn chọn xe.
2. Nhấn nút đặt.
3. Gửi request.
4. Được backend chấp nhận.
5. Thanh toán/ủy quyền.
6. Có booking với trạng thái **CONFIRMED**.
7. Hủy, hoàn tiền hoặc đổi lịch sau đó.

**Không mặc định một click hoặc front-end event “booking_success” bằng authoritative confirmed booking.** Phụ lục phải ghi:

- Canonical source của trạng thái booking.
- Chính sách retries, duplicate và update event.
- Trường timestamp nào quyết định D7.
- Cách xử lý eventual consistency.
- Nếu metric là “ever confirmed” hay “net confirmed after cancellations”.
- Cách tính refunds và contribution phù hợp thời hạn.

Nếu Finance dùng CM sau refunds trong khi bảng conversion dùng **ever confirmed**, phải kiểm tra **mẫu số/đơn vị hợp nhất** trước khi nhân hai biến. Đây là vấn đề estimand và unit economics, không chỉ vấn đề đặt tên.

## 19. Quality gates: phần chứng cứ đằng sau chữ “dữ liệu sạch”

| Gate | Tiêu chí trong vận hành thật | Khi FAIL |
| --- | --- | --- |
| **Schema** | ID, timestamps, state hợp lệ | Quarantine/repair source |
| **Identity** | One canonical user per assignment, stable arm | Xác minh merge/crossover |
| **Event dedup** | Không có confirmed event nhân đôi | Sửa dedup/key semantics |
| **Completeness** | Source watermark phủ hết eligible D7/D30 | Delay/UNKNOWN, không giả zero |
| **Balance** | Randomization/SRM phù hợp expected allocation | Điều tra allocator/exclusions |
| **Eligibility** | Chỉ dùng pre-treatment fields | Sửa cohort leakage |
| **Outcome validity** | Match backend status, refund finality | Đối soát authoritative source |
| **Economics** | CM/cost đúng đơn vị và kỳ | Review với Finance |
| **Privacy** | Access control, aggregation, no raw PII leak | Chặn export đến khi sửa |

Một phụ lục nên báo **PASS/FAIL/NOT_EVALUATED**, người kiểm tra, thời gian kiểm và số lượng lỗi. Không báo **PASS** cho những gate mới được **giả định trong ví dụ** hoặc chưa có dữ liệu kiểm tra.

## 20. Randomization và sample ratio mismatch (SRM)

Với phân bổ dự kiến 1:1, toy cho thấy **6.000/6.000 users**, không có chênh về n. Tuy nhiên:

- Balance đúng số người **không chứng minh** cơ chế gán ngẫu nhiên.
- SRM có thể phát hiện allocation, logging hoặc exclusion bất thường, nhưng test SRM không PASS tuyệt đối chỉ vì p-value lớn.
- Nếu đã randomize theo user nhưng phân tích theo sessions, independence assumption của variance có thể sai.
- Nếu traffic bị can thiệp theo nguồn cung chung, treatment có thể ảnh hưởng arm A: **interference**.
- Nếu một feature flag hiển thị khác assigned arm, cần tách **assignment (ITT)** với **exposure/compliance**.

Phụ lục production nên nêu **expected allocation ratio, observed ratio, SRM test method, exclusions, covariate checks, exposure compliance** và incident. Việc sửa source sau khi xem outcome cần version mới và có thể làm thay đổi validity.

## 21. Estimand và mô hình thống kê phải được viết thành câu

**Estimand của ví dụ:**

> “Chênh lệch xác suất có ít nhất một authoritative booking confirmed trong 7×24 giờ sau assignment giữa những người dùng đủ điều kiện được **gán B** và những người được **gán A**, theo nguyên tắc intention-to-treat, trong population của thử nghiệm.”

Ký hiệu:

\[
\boxed{
\Delta=p_B-p_A
}
\]

với \(\Delta\) đo bằng **tỷ lệ**, khi đổi sang **điểm phần trăm** nhân 100.

Nếu một manager hỏi “hiệu ứng trên người **đã thực sự xem** giao diện B”, đó là **câu hỏi khác**. Chỉ lọc người đã xem/đã click B có thể gây **post-treatment selection bias**; muốn estimate treatment-on-treated phải có thiết kế, giả định và phương pháp riêng. Không thay estimand giữa slide và appendix.

## 22. Phương pháp Wald CI cho chênh hai tỷ lệ

Với \(\widehat p_A=x_A/n_A\), \(\widehat p_B=x_B/n_B\), minh họa **hai nhóm Bernoulli độc lập theo user**:

\[
\widehat{SE}(\widehat\Delta)=
\sqrt{
\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+
\frac{\widehat p_B(1-\widehat p_B)}{n_B}
}.
\]

\[
CI_{95\%}(\Delta)\approx
\widehat\Delta\pm1{,}96\widehat{SE}.
\]

Đây là **normal-Wald approximation** chỉ dùng cho toy. Trong thực tế, có thể cần Newcombe/Wilson-based interval, bootstrap đúng unit, model-based estimator, cluster adjustment hoặc phương pháp theo thiết kế sequential. Không chọn phương pháp sau khi nhìn xem interval nào đẹp hơn.

**Frequentist CI 95%** không có nghĩa là “có 95% xác suất tham số thực nằm trong khoảng đã tính”. Coverage là thuộc tính của quy trình dưới assumptions. Nếu muốn diễn giải xác suất về tham số, phải dùng **Bayesian posterior** với prior/likelihood đã nêu, không tái gắn nhãn CI.

## 23. Tính toán effect có thể kiểm tra từng dòng

Từ bảng toy:

\[
\widehat p_A=\frac{960}{6000}=0{,}16=16{,}0\%,
\qquad
\widehat p_B=\frac{1080}{6000}=0{,}18=18{,}0\%.
\]

Chênh tuyệt đối:

\[
\boxed{\widehat\Delta=0{,}18-0{,}16
=0{,}02=+2{,}0\ \mathrm{pp}.}
\]

Chênh tương đối so với A:

\[
\frac{0{,}18-0{,}16}{0{,}16}
=\boxed{+12{,}5\%\ \text{tương đối}}.
\]

Standard error:

\[
\begin{aligned}
\widehat{SE}
&=\sqrt{
\frac{0{,}16(0{,}84)}{6000}
+
\frac{0{,}18(0{,}82)}{6000}
}\\
&=\sqrt{0{,}000047}
\approx\boxed{0{,}00685565}.
\end{aligned}
\]

Từ đó:

\[
CI_{95\%}\approx
0{,}02\pm1{,}96(0{,}00685565)
\approx[0{,}00656292;\ 0{,}03343708].
\]

\[
\boxed{CI_{95\%}\approx
[+0{,}6563;\ +3{,}3437]\ \mathrm{pp}.}
\]

**Điểm số phải giữ đúng đơn vị:** SE=0,00685565 ở đơn vị **tỷ lệ**, tương ứng **0,685565 pp**, không phải **0,00685565 pp**. Việc trình bày theo pp cho người nghe không được thay đổi phép tính thống kê.

## 24. Phụ lục nên báo những giới hạn suy luận nào?

Trong bảng toy, CI không chứa 0 dưới assumptions, nhưng phụ lục **không được viết** “B chắc chắn có lợi khi rollout 100%”.

| Giới hạn | Vì sao quan trọng |
| --- | --- |
| **Measurement** | Thiếu nguồn, sai identity hoặc event state có thể làm effect sai |
| **Internal validity** | Gán nhóm/lọc mẫu/chọn outcome sau test có thể phá inference |
| **Statistical precision** | Khoảng CI vẫn rộng so với business hurdle |
| **Multiplicity/peeking** | Xem kết quả nhiều lần hoặc nhiều phân khúc có thể làm coverage sai |
| **External validity** | Rollout user/device/market mix có thể khác experiment |
| **Interference/supply** | B thay đổi thị trường cung xe dùng chung có thể ảnh hưởng A |
| **Guardrail maturity** | Refund/support không tự đủ power hay thời gian quan sát |
| **Economic assumptions** | CM, cost, saturation và fixed costs chưa được chứng minh |

Nếu cần dữ liệu ngoài bài như margin thật, audit nguồn hoặc phương pháp randomization, ghi **NOT_EVALUATED/ASSUMED** thay vì tự tạo bằng chứng. Appendix cần giúp người đọc phân biệt **đã xác minh**, **đã tính theo giả định**, **chưa thể kết luận**.

## 25. Định nghĩa kinh tế: booking, doanh thu và contribution margin

Để giải thích một khoản lợi ích, phụ lục cần nêu **đơn vị kinh tế** và thứ tự trừ chi phí:

| Khái niệm | Giải thích |
| --- | --- |
| **GMV/gross booking value** | Giá trị giao dịch gộp, không phải lợi nhuận |
| **Revenue** | Doanh thu theo quy tắc ghi nhận tương ứng |
| **Contribution margin** | Giá trị còn lại sau các biến phí đã định nghĩa; phải xác định chính xác chi phí nào đã trừ |
| **Incremental confirmed user** | Số user có ít nhất một confirmed booking **gia tăng do B** theo estimand |
| **Cost per treated eligible user** | Chi phí tăng thêm cho mỗi người được gán B, kể cả không chuyển đổi |
| **Fixed launch cost** | Chi phí một lần, không nằm trong 1.200 VNĐ/user ở ví dụ |
| **Risk/operating spillover** | Refund, support, capacity và cannibalization chưa có trong công thức đơn giản |

Trong toy, giả định **một incremental confirmed user tương đương một đơn vị contribution margin 150.000 VNĐ**. Nếu user có nhiều bookings hoặc biến thể B làm thay đổi booking value/mix, việc nhân số user gia tăng với CM cố định **không còn được bảo đảm**. Cần phân tích trực tiếp incremental contribution hoặc sensitivity theo mix.

## 26. Ngưỡng hòa vốn là một công thức độc lập với CI

Với \(N\) người đủ điều kiện được mở B, giả định effect \(\Delta\), contribution margin mỗi incremental confirmed user \(CM=150000\) VNĐ và cost \(c=1200\) VNĐ trên mỗi eligible treated user:

\[
\boxed{
Net(\Delta,N)=N(CM\Delta-c).
}
\]

Hòa vốn khi net bằng 0:

\[
\boxed{
\Delta_{\mathrm{BE}}=\frac{c}{CM}
=\frac{1200}{150000}
=0{,}008=+0{,}8\ \mathrm{pp}.
}
\]

**Không lấy ngưỡng 0,8 pp từ mức ý nghĩa thống kê.** Nó chỉ đến từ assumptions về unit economics. Khi chi phí/cơ cấu đơn thay đổi, mức hòa vốn đổi theo, nên phụ lục phải ghi **nguồn, chủ sở hữu và ngày xác minh** của các giả định này.

Nếu có chi phí fixed \(F\), hòa vốn thành:

\[
\Delta_{\mathrm{BE}}=\frac{c+F/N}{CM}.
\]

Nếu một phần incremental conversions không có margin như giả định, cần điều chỉnh \(CM\) hoặc chuyển sang mô hình kinh tế chi tiết, không bỏ qua phần không thuận lợi.

## 27. Điểm net dự phóng: mỗi phép nhân có mẫu số

Quy mô rollout **giả định \(N=40000\)** người dùng đủ điều kiện tương tự cohort:

\[
Incremental\ confirmed\ users
=N\widehat\Delta=40000(0{,}02)
=\boxed{800}.
\]

\[
Gross\ contribution
=800(150000)
=\boxed{120\ \text{triệu VNĐ}}.
\]

\[
Incremental\ B\ cost
=40000(1200)
=\boxed{48\ \text{triệu VNĐ}}.
\]

\[
\boxed{
\widehat{Net}=120-48=+72\ \text{triệu VNĐ}.
}
\]

**Đây là số dự phóng tại point estimate, không phải 800 giao dịch đã phát sinh hoặc 72 triệu đã ghi nhận.** Nếu người nghe hỏi kết quả có chắc hơn vì 40.000 lớn hơn 12.000 thử nghiệm, câu trả lời là **không**: tăng quy mô giả định không làm giảm bất định của **effect ước lượng từ thử nghiệm ban đầu**.

## 28. Cận bất định khi truyền CI của effect qua kinh tế

Với \(N,CM,c\) được tạm coi **cố định**, phép biến đổi tuyến tính hai cận CI:

\[
Net_{\mathrm{lo}}=
40000(150000\times0{,}00656292-1200)
\approx\boxed{-8{,}62\ \text{triệu VNĐ}}.
\]

\[
Net_{\mathrm{hi}}=
40000(150000\times0{,}03343708-1200)
\approx\boxed{+152{,}62\ \text{triệu VNĐ}}.
\]

\[
\boxed{
\text{Effect-CI-transformed net range}
\approx[-8{,}62;\ +152{,}62]\ \text{triệu VNĐ}.
}
\]

Đây **không** là khoảng dự báo đầy đủ của lợi nhuận hay “xác suất 95% có lãi”; nó chỉ là kết quả biến đổi hai cận CI dưới assumptions **N,CM,c cố định**. Nếu margin, cost, refunds, tương tác cung-cầu hoặc population biến đổi, uncertainty lớn hơn hoặc khác hình dạng.

Tại sao phụ lục quan trọng? Trên slide headline có thể ghi “point net +72 triệu”. Phụ lục cho thấy **cận effect 95% còn thấp hơn hurdle 0,8 pp**, tức **chưa loại trừ tình huống không hòa vốn** mặc dù interval effect không chứa 0.

## 29. Sensitivity của economics cần công khai

Giữ effect point **+2 pp** và \(N=40000\), thay đổi assumptions:

| Contribution margin / incremental user | Cost / eligible treated user | Break-even uplift | Point net |
| --- | ---: | ---: | ---: |
| **100.000 VNĐ** | **1.200 VNĐ** | **+1,2 pp** | **+32 triệu VNĐ** |
| **150.000 VNĐ** | **1.200 VNĐ** | **+0,8 pp** | **+72 triệu VNĐ** |
| **200.000 VNĐ** | **1.200 VNĐ** | **+0,6 pp** | **+112 triệu VNĐ** |
| **150.000 VNĐ** | **2.500 VNĐ** | **+1,6667 pp** | **+20 triệu VNĐ** |
| **150.000 VNĐ** | **3.500 VNĐ** | **+2,3333 pp** | **−20 triệu VNĐ** |

Nếu cost tăng lên 3.500 VNĐ/user, **ngay cả point estimate +2 pp cũng không đạt hòa vốn**. Một appendix chỉ ghi margin/cost trong chữ nhỏ không đủ cho Finance chất vấn; nên có bảng nhạy cảm và điều kiện cập nhật giả định.

Các dòng trên **là những kịch bản khác nhau**, không cộng ngang để tạo tổng giá trị. Khi so chính sách thực tế, cần dùng cùng horizon, population và rules về chi phí.

## 30. Guardrails: mô tả đúng mẫu số trước khi nói “an toàn”

Từ bảng ví dụ:

| Guardrail | A | B | Chênh mô tả |
| --- | ---: | ---: | ---: |
| **Có liên hệ hỗ trợ D7 / assigned** | 300/6.000 = **5,0%** | 342/6.000 = **5,7%** | **+0,7 pp** |
| **Refunded / confirmed D30** | 72/960 = **7,5%** | 90/1.080 ≈ **8,33%** | **+0,8333 pp** |
| **Refunded / all assigned** | 72/6.000 = **1,2%** | 90/6.000 = **1,5%** | **+0,3 pp** |

Refund share **trong những người đã confirmed** có mẫu số bị ảnh hưởng bởi treatment; so 7,5% và 8,33% **không tự là causal effect** lên refund risk cho cùng một quần thể phản thực. Cần xác định **estimand guardrail** và kiểm định đúng trước khi nói treatment gây tăng refund.

Appendix phải ghi:

- Guardrail nào là **safety non-negotiable** và ngưỡng escalations nào áp dụng.
- Outcome window, numerator, denominator, source và maturity của từng chỉ số.
- CI/uncertainty hoặc ghi **NOT_EVALUATED**, không “không significant nên an toàn”.
- Rủi ro sự kiện hiếm có thể cần nhiều dữ liệu hơn thử nghiệm chính.
- Quyền **stop/rollback** khi phát hiện sự cố nghiêm trọng, bất kể primary conversion.

## 31. Một bảng biến động cho người đọc đối soát biểu đồ

| Nhóm biểu đồ | Số phải khớp trong phụ lục | Điều không nên suy |
| --- | --- | --- |
| **A vs B conversion bars/dots** | 16,0% vs 18,0%, n=6.000 mỗi nhóm | “Tăng 2%” nếu ý là 2 pp |
| **Effect interval** | +2,0 pp, CI +0,656..+3,344 pp | “95% xác suất effect nằm trong CI” |
| **Economic hurdle line** | +0,8 pp | Hurdle là p-value threshold |
| **Net scenario range** | −8,62..+152,62 triệu theo fixed economics | Full forecast của profits |
| **Support rate** | 5,0% vs 5,7% | Đã chứng minh tăng support causally |
| **Refund share** | 7,5% vs 8,33% (confirmed denominator) | ITT refund effect cùng đơn vị |

Nếu chart title “B tốt hơn A 12,5%” nhưng phụ lục chỉ có **+2 pp**, hãy thêm công thức **2/16=12,5% tương đối**. Những con số không khác nhau về chân trị; chúng dùng **đơn vị khác nhau**, phải minh bạch.

## 32. Provenance của một biểu đồ: từ dataset tới pixel

Một chart trong deck nên có **chart registry record**:

| Trường | Ví dụ |
| --- | --- |
| **Chart ID** | FIG-01 |
| **Purpose** | So sánh conversion A/B của đúng cohort |
| **Claim IDs** | C01, C02, C03 |
| **Data snapshot** | SYNTH-RCT-2026-09/v1 |
| **Query/analysis version** | analysis/v1 |
| **Numerator/denominator** | 960/6.000, 1.080/6.000 |
| **Unit** | User-level confirmed D7 percentage |
| **CI** | Wald 95% cho difference, không phải CI từng bar |
| **Axis** | Rõ 0–100% hoặc ghi chú nếu zoom; tránh phóng đại |
| **Hurdle** | +0,8 pp trên effect plot |
| **Data as-of** | 20/10/2026 23:59 +07 |
| **Owner/reviewer** | Data/Experiment reviewer |

**Không chỉ lưu ảnh PNG** và mong người sau đo lại độ dài cột để tìm ra số. Thông tin gốc và code tái tạo chart cần có phiên bản, file ảnh là sản phẩm hiển thị.

Với **bar charts encoding bằng chiều dài**, thường nên cho trục bắt đầu ở 0; nếu dùng **dot plot cho difference**, có thể zoom nhưng phải ghi scale, số, CI và reference line rõ ràng.

## 33. Lời chú thích dưới biểu đồ nên đủ ngắn và đủ đúng

Một chú thích tốt cho figure về effect:

> “Confirmed-user D7 rate, ITT theo eligible assigned users (A 960/6.000, B 1.080/6.000). B−A=+2,0 pp; Wald 95% CI [+0,656;+3,344] pp, với independent-user assumption. Snapshot giả định as-of 20/10/2026; dữ liệu toy. Đường +0,8 pp là economic hurdle theo CM=150.000 và cost=1.200 VNĐ/user, không phải ngưỡng p-value.”

Chú thích này có thể dài hơn thường lệ; nếu chật, giữ **metric/unit/cohort/n/CI/hurdle/source** ngay dưới hình và đưa phương pháp chi tiết vào appendix được liên kết bằng FIG-01/C03. **Đừng đưa caveat có thể đảo ngược quyết định ra khỏi tầm nhìn**.

## 34. Quyền riêng tư và bảo mật khi cho người khác kiểm tra

Minh bạch **không đồng nghĩa** công khai bản ghi người dùng:

- Không nhúng raw email, số điện thoại, payment token, địa chỉ vào appendix hoặc source code minh họa.
- Không đưa user-level CSV thực vào slide chia sẻ rộng; dùng **aggregates và metadata** khi đủ.
- Gắn nhãn mức phân quyền của các link source query: ai được mở, trong bao lâu, audit log ra sao.
- Hash trực tiếp phone/email **không tự là ẩn danh**, vì có thể bị dictionary attack.
- Có **minimum cell size/suppression** nếu các lát phân khúc quá nhỏ và có nguy cơ tái định danh.
- Không đăng toàn bộ SQL nếu nó chứa credentials, customer IDs hoặc chi tiết hạ tầng nhạy cảm.
- Nếu reviewer có quyền đọc raw-level data, tạo môi trường có audit và retention thay vì gửi file qua kênh không được phép.
- Nếu một con số không thể được kiểm độc lập vì pháp lý/riêng tư, **công bố giới hạn kiểm toán và cơ chế review an toàn** thay vì bịa “open data”.

Trong ví dụ này, **tên bảng, số đếm và code đều là toy**. Phụ lục production cần compliance/security review trước khi xuất bản, kể cả khi chỉ có metadata.

## 35. SQL tự chứa: đối soát bảng tổng hợp và tạo fact table

Phần đầu của phụ lục kỹ thuật có thể cung cấp **một truy vấn tái lập mọi số mô tả** trong toy. Ví dụ PostgreSQL-style:

~~~sql
-- Synthetic aggregates only: no real customer records are queried.
WITH arm_input(
    arm, assigned_users, confirmed_users,
    support_users, refunded_confirmed_users
) AS (
    VALUES
      ('A', 6000,  960, 300, 72),
      ('B', 6000, 1080, 342, 90)
),
per_arm AS (
    SELECT
        arm,
        assigned_users,
        confirmed_users,
        assigned_users-confirmed_users AS not_confirmed,
        support_users,
        refunded_confirmed_users,
        confirmed_users::numeric/NULLIF(assigned_users,0)
            AS conversion_rate,
        support_users::numeric/NULLIF(assigned_users,0)
            AS support_per_assigned,
        refunded_confirmed_users::numeric/
            NULLIF(confirmed_users,0) AS refund_share_confirmed,
        refunded_confirmed_users::numeric/
            NULLIF(assigned_users,0) AS refund_per_assigned,
        (assigned_users>0
          AND confirmed_users BETWEEN 0 AND assigned_users
          AND support_users BETWEEN 0 AND assigned_users
          AND refunded_confirmed_users BETWEEN 0
                                    AND confirmed_users
        ) AS counts_valid
    FROM arm_input
),
summary AS (
    SELECT
        COUNT(*) AS arm_n,
        SUM(assigned_users) AS total_assigned,
        BOOL_AND(counts_valid) AS counts_valid,
        MAX(conversion_rate) FILTER (WHERE arm='A') AS p_a,
        MAX(conversion_rate) FILTER (WHERE arm='B') AS p_b,
        MAX(support_per_assigned)
            FILTER (WHERE arm='A') AS support_a,
        MAX(support_per_assigned)
            FILTER (WHERE arm='B') AS support_b,
        MAX(refund_share_confirmed)
            FILTER (WHERE arm='A') AS refund_share_a,
        MAX(refund_share_confirmed)
            FILTER (WHERE arm='B') AS refund_share_b
    FROM per_arm
)
SELECT
    total_assigned,
    p_a, p_b,
    100*(p_b-p_a) AS difference_pp,
    100*(p_b/p_a-1) AS relative_uplift_percent,
    100*(support_b-support_a) AS support_difference_pp,
    100*(refund_share_b-refund_share_a)
        AS refund_share_difference_pp,
    (arm_n=2 AND counts_valid
      AND total_assigned=12000
      AND p_a=.16 AND p_b=.18
      AND support_a=.05 AND support_b=.057
      AND refund_share_a=.075
      AND refund_share_b=90::numeric/1080
    ) AS synthetic_arithmetic_pass
FROM summary;
~~~

Kỳ vọng: **total_assigned=12.000**, p_A=0,16; p_B=0,18; difference=+2 pp; uplift tương đối +12,5%; support difference +0,7 pp; refund-share difference khoảng +0,8333 pp; synthetic_arithmetic_pass=TRUE.

**Truy vấn này không kiểm tra chất lượng dữ liệu nguồn**, vì số đếm đã được nhập vào VALUES. Nó chỉ kiểm tra arithmetic và định nghĩa ratio; không vì cột synthetic_arithmetic_pass=TRUE mà gọi toàn bộ quality gates PASS.

## 36. SQL khung cohort D7: cách đưa nguồn thật vào phụ lục

Ví dụ bên dưới là **khung minh họa**, không tự chạy vì các tên bảng được giả định. Nó chỉ cho thấy lý do cần **cohort từ assignment** và **LEFT JOIN outcome**. Query production phải bổ sung nguồn đúng, chính sách identity, kiểm tra source completeness và loại trừ được phê duyệt.

~~~sql
WITH assignment_audit AS (
    SELECT
        canonical_user_id,
        COUNT(DISTINCT arm) AS distinct_arms,
        MIN(arm) AS arm,
        MIN(assigned_at) AS assigned_at
    FROM experiment_assignment_source
    WHERE experiment_id='synthetic_ui_ab_v1'
      AND eligible_before_assignment IS TRUE
      AND assigned_at >= TIMESTAMPTZ '2026-09-01 00:00:00+07'
      AND assigned_at <  TIMESTAMPTZ '2026-09-15 00:00:00+07'
    GROUP BY canonical_user_id
),
cohort AS (
    SELECT canonical_user_id, arm, assigned_at
    FROM assignment_audit
    WHERE distinct_arms=1
      AND assigned_at + INTERVAL '7 days'
          <= TIMESTAMPTZ '2026-10-20 23:59:00+07'
),
confirmed_users AS (
    SELECT DISTINCT c.canonical_user_id
    FROM cohort c
    JOIN authoritative_booking_source b
      ON b.canonical_user_id=c.canonical_user_id
     AND b.confirmed_at>=c.assigned_at
     AND b.confirmed_at<c.assigned_at+INTERVAL '7 days'
     AND b.canonical_status='CONFIRMED'
     AND b.is_authoritative IS TRUE
)
SELECT
    c.arm,
    COUNT(*) AS assigned_eligible_users,
    COUNT(cu.canonical_user_id) AS confirmed_users,
    COUNT(cu.canonical_user_id)::numeric/
        NULLIF(COUNT(*),0) AS confirmed_d7_rate
FROM cohort c
LEFT JOIN confirmed_users cu
  ON c.canonical_user_id=cu.canonical_user_id
GROUP BY c.arm
ORDER BY c.arm;
~~~

**Điều kiện KHÔNG được bỏ qua:**

1. Phải báo **bao nhiêu user có distinct_arms khác 1**, không âm thầm biến crossovers thành “clean sample”.
2. Việc loại crossovers có thể gây **post-randomization selection**. Khi production gặp crossovers, cần điều tra và định nghĩa cách phân tích ITT theo assignment nguyên thủy, **không tùy tiện loại mẫu** chỉ để SQL ra đẹp; phần cohort ở trên chỉ minh họa luồng kiểm tra.
3. Query chưa có chứng minh source watermark COMPLETE. Nếu nguồn thiếu, LEFT JOIN có thể ghi nhận **không có event** dù thực tế là **không biết**. Phải gate nguồn trước.
4. Query chưa xử lý toàn bộ booking lifecycle/refunds, identity merges, timezone/retention hoặc event dedup có thể thay đổi semantics.
5. Một distinct-user outcome D7 khác tổng số bookings; không nhân trực tiếp **total bookings** với margin trên **incremental users**.

Một phụ lục production tốt sẽ kèm **bảng QA exclusions và source completeness** cạnh kết quả query, và nêu chính xác trạng thái cái gì đã xác minh.

## 37. Python tiêu chuẩn: tái lập effect, CI, kinh tế và guardrails

Mã sau dùng **Python 3 standard library**, không đọc file hay kết nối tới nguồn nào; người học có thể chạy trong môi trường thực hành. **Trong bước biên soạn bài, Worker không thực thi Python.**

~~~python
from math import sqrt, isclose

# All figures in this script are synthetic teaching data.
data = {
    "A": {
        "assigned": 6000, "confirmed": 960,
        "support": 300, "refunded_confirmed": 72
    },
    "B": {
        "assigned": 6000, "confirmed": 1080,
        "support": 342, "refunded_confirmed": 90
    },
}
for row in data.values():
    assert 0 <= row["confirmed"] <= row["assigned"]
    assert 0 <= row["support"] <= row["assigned"]
    assert 0 <= row["refunded_confirmed"] <= row["confirmed"]

na, nb = data["A"]["assigned"], data["B"]["assigned"]
pa = data["A"]["confirmed"]/na
pb = data["B"]["confirmed"]/nb
delta = pb-pa
relative_uplift = delta/pa
se = sqrt(pa*(1-pa)/na + pb*(1-pb)/nb)
low = delta-1.96*se
high = delta+1.96*se

N = 40_000
cm_per_incremental_user = 150_000  # VND
cost_per_eligible_B = 1_200          # VND
hurdle = cost_per_eligible_B/cm_per_incremental_user

def net_at_effect(d):
    return N*(cm_per_incremental_user*d-cost_per_eligible_B)

support_rates = [
    data[arm]["support"]/data[arm]["assigned"]
    for arm in ["A", "B"]
]
refund_shares = [
    data[arm]["refunded_confirmed"]/data[arm]["confirmed"]
    for arm in ["A", "B"]
]
refund_per_assigned = [
    data[arm]["refunded_confirmed"]/data[arm]["assigned"]
    for arm in ["A", "B"]
]

assert isclose(pa, .16)
assert isclose(pb, .18)
assert isclose(delta, .02)
assert isclose(relative_uplift, .125)
assert isclose(se, .006855654600401044)
assert isclose(low, .0065629169832139445)
assert isclose(high, .03343708301678604)
assert isclose(hurdle, .008)
assert isclose(N*delta, 800)
assert isclose(net_at_effect(delta), 72_000_000)
assert isclose(net_at_effect(low), -8_622_498.100716334)
assert isclose(net_at_effect(high), 152_622_498.10071623)
assert all(isclose(x,y) for x,y in zip(
    support_rates, [.05,.057]
))
assert all(isclose(x,y) for x,y in zip(
    refund_shares, [.075, 1/12]
))
assert all(isclose(x,y) for x,y in zip(
    refund_per_assigned, [.012,.015]
))

print({
    "rates": {"A":pa, "B":pb},
    "difference_pp": 100*delta,
    "relative_uplift_percent": 100*relative_uplift,
    "wald_95_ci_pp": [100*low, 100*high],
    "break_even_pp": 100*hurdle,
    "incremental_users_point": N*delta,
    "net_point_vnd": net_at_effect(delta),
    "ci_transformed_net_vnd": [
        net_at_effect(low),net_at_effect(high)
    ],
    "support_rates": support_rates,
    "refund_share_confirmed": refund_shares,
})
~~~

Các asserts giúp tái lập **phép tính từ dữ liệu nhập**, không kiểm chứng source hay phương pháp randomization. Không xuất dữ liệu người dùng thật, customer IDs hoặc secrets chỉ để chạy lại ví dụ.

## 38. R base: phép đối chiếu độc lập cho số học toy

Phụ lục không nhất thiết phải có cả Python và R; ở đây dùng R để người học thấy các ngôn ngữ cùng estimand có thể tái lập số:

~~~r
nA <- 6000; yA <- 960
nB <- 6000; yB <- 1080
pA <- yA/nA
pB <- yB/nB
delta <- pB-pA
se <- sqrt(pA*(1-pA)/nA + pB*(1-pB)/nB)
ci <- delta + c(-1,1)*1.96*se

N <- 40000
cm <- 150000
cost <- 1200
hurdle <- cost/cm
net <- function(d) N*(cm*d-cost)

supportA <- 300/nA
supportB <- 342/nB
refundShareA <- 72/yA
refundShareB <- 90/yB

stopifnot(
  abs(delta-.02)<1e-12,
  abs(se-.006855654600401044)<1e-12,
  abs(ci[1]-.0065629169832139445)<1e-12,
  abs(ci[2]-.03343708301678604)<1e-12,
  abs(hurdle-.008)<1e-12,
  abs(net(delta)-72000000)<1e-6,
  abs(supportB-supportA-.007)<1e-12,
  abs(refundShareA-.075)<1e-12,
  abs(refundShareB-1/12)<1e-12
)

cat("A/B conversion:",pA,pB,"\n")
cat("Effect pp:",100*delta,"\n")
cat("Wald CI pp:",100*ci,"\n")
cat("Hurdle pp:",100*hurdle,"\n")
cat("Point net and CI-transformed bounds:",net(delta),
    net(ci),"\n")
~~~

**R và Python cho cùng số chỉ kiểm tra phép tính**, không chứng minh kiểm định thống kê là tối ưu hay kết luận sản phẩm đúng. Nếu phương pháp CI thay đổi, phải ghi method/version và giải thích lý do thay đổi thay vì chép cận cũ.

## 39. Phụ lục cần nêu cách tái tạo chứ không chỉ gắn link mã

Một runbook tối thiểu:

| Mục | Nội dung cần viết rõ |
| --- | --- |
| **Input** | Dataset snapshot ID, manifest, data as-of, quyền truy cập |
| **Parameters** | Cohort window, D7/D30, source states, expected arm split |
| **Metric version** | confirmed-user-d7/v1 và guardrail versions |
| **Code version** | Hash/commit/release của SQL và Python/R khi tồn tại |
| **Environment** | Database dialect, Python/R/library versions nếu có dependency |
| **Execution order** | Source QA → cohort → metrics → inference → economics → chart |
| **Expected outputs** | Row counts, numerator/denominator, effect, CI, hurdle, guardrails |
| **Validation** | Schema, duplicate, SRM, completeness, formula and snapshot diff |
| **Access and retention** | Reviewer roles, không xuất raw data trái quyền |
| **Known limitations** | Giả định không kiểm độc lập, assumptions của CI và rollout |

Trong **bài học toy**, chỉ có aggregate synthetic input và code minh họa; không có commit, warehouse dataset hay run ID thật. Vì thế **không được điền commit hash hoặc chứng nhận execution giả**. Một appendix có thể viết “Ví dụ mã chưa thực thi trong quá trình biên soạn” thay vì bịa đầu ra.

## 40. Thế nào là kiểm thử có thể tái lập?

Các lớp kiểm thử khác nhau:

| Lớp | Ví dụ kiểm tra | Không thay thế được |
| --- | --- | --- |
| **Parsing/schema** | Đúng kiểu số, ngày, trạng thái booking | Source validity |
| **Data QA** | Unique assignment/user, event key dedup, completeness | Causal assumptions |
| **Metric reconciliation** | 6.000−960=5.040, 6.000−1.080=4.920 | Randomization |
| **Arithmetic/formula** | SE và CI lặp lại đúng | Correct statistical design |
| **Economic reconciliation** | 800×150.000−40.000×1.200=72M | True CM and transferability |
| **Chart equivalence** | Figure axis and labels khớp claim ledger | Honesty about caveats |
| **Reviewer sign-off** | Reviewer xác minh checklist/assumptions | Automatic guarantee of truth |

Nếu code chạy PASS mà dữ liệu nguồn định nghĩa sai **booking confirmed**, kết quả vẫn có thể vô ích. Vì vậy phụ lục nên phân biệt **“ARITHMETIC_PASS”** với **“SOURCE_VERIFIED”** hoặc **“CAUSAL_REVIEWED”**.

## 41. Một hồ sơ revision: dữ liệu đến muộn không được sửa lịch sử âm thầm

Ví dụ quy trình khi nguồn bị restatement:

| Phiên bản | Data as-of | Điều thay đổi | Điều cần làm |
| --- | --- | --- | --- |
| v1 | 20/10/2026 | Kết quả toy: A960, B1080 | Gửi memo dự thảo |
| v2, **tình huống giả định** | 22/10/2026 | Phát hiện vài confirmed events bị ghi trùng | Tái tính, lập diff, ghi nguyên nhân |
| v3, **tình huống giả định** | Sau review | Reviewer xác nhận quyết định có đổi không | Phát hành bản mới hoặc giữ recommendation có giải thích |

**Không tự giả định v2 có đúng bao nhiêu events hoặc effect**, vì chưa có dữ kiện. Tên phiên bản ở hai dòng sau là ví dụ workflow, **không phải những bản dữ liệu thực sự tồn tại**.

Một revision log tốt có:

- Phiên bản trước/sau, thời điểm và owner.
- Source/metric/code nào thay đổi, vì sao.
- Chênh từng claim ảnh hưởng (C01–C07).
- Khác biệt ở chart, CI, hurdle, guardrail và quyết định.
- Người chấp thuận, ngày gửi lại cho stakeholder.
- Nguyên tắc **không overwrite** quyết định đã được đưa ra bằng bằng chứng as-of cũ.

## 42. Quy trình khi người đọc phản biện một con số

Nếu Finance chất vấn claim C05 “+72 triệu”, thay vì tranh luận dựa vào slide:

1. **Xác nhận claim ID C05** và data/analysis version.
2. **Lặp lại phép tính**: N=40.000, delta=0,02, CM=150.000, cost=1.200.
3. **Định nghĩa unit**: incremental **users** hay bookings, treated **eligible users** hay conversions.
4. **Kiểm tra assumptions**: margin và cost lấy từ source nào, có refunds hay fixed cost không.
5. **So downside**: transformed interval −8,62..+152,62 triệu under fixed economics.
6. **Ghi conclusion**: arithmetic PASS; economics assumptions chưa được kiểm toán thực.
7. **Đề xuất hành động**: Finance xác minh CM/cost hoặc thêm sensitivity, cập nhật claim/version nếu cần.

Nếu có lỗi, hãy ghi **điều gì sai và con số mới**, không chỉ thay bảng. Nếu phản biện cho thấy một guardrail nghiêm trọng, cần **quy trình incident riêng**; không chờ sửa mọi slide xong rồi mới giảm thiểu nguy cơ.

## 43. Mẫu phụ lục phương pháp có thể dùng lại

Đối với một cuộc họp quyết định, cấu trúc phụ lục nên dễ **tìm kiếm và trích dẫn theo claim**. Mẫu dưới là **nội dung minh họa**; cần thay mọi dữ kiện bằng nguồn đã kiểm chứng trong công việc thật.

### A. Header và phạm vi

| Trường | Ví dụ toy |
| --- | --- |
| **Document** | Method Appendix: Synthetic Booking UI A/B |
| **Scope** | C01–C07; các con số trong quyết định A/B |
| **Dataset as-of** | 20/10/2026 23:59 +07, giả định complete |
| **Population** | 12.000 eligible assigned users, A/B=6.000/6.000 |
| **Owners** | Product decision owner; Data analysis reviewer; Finance assumptions reviewer |
| **Document status** | **TEACHING EXAMPLE — NOT A PRODUCTION AUDIT** |
| **Version** | appendix/v1 |

### B. Quyết định mà phụ lục hỗ trợ

> “Có nên giữ A, tiếp tục test, thử mở B có đối chứng theo giai đoạn hay full rollout trên population mục tiêu, khi phải cân nhắc confirmed D7, CM/cost và guardrails?”

Không trả lời bằng mỗi p-value. Phải phân biệt phương án **có thể rollback** với phương án **khó đảo ngược**, và định nghĩa safety gates trước khi đưa khuyến nghị thật.

### C. Source và metric contract

- Assigned eligible user là đơn vị; không dùng session hay click làm denominator.
- Confirmed D7 là binary user-level outcome trong 7×24 giờ sau assignment.
- Support D7 là số users có ít nhất một contact, tính trên assigned users.
- Refund D30 được định nghĩa theo confirmed booking user; phân biệt share trên confirmed và rate trên assigned.
- Nguồn chuẩn, data as-of, watermark, duplicate rules và eligibility phải có phiên bản.
- Nếu nguồn pending/incomplete, ghi quality FAIL và chưa chốt estimate.

### D. Phương pháp và assumptions

- Randomization theo user được **giả định** trong toy, cần kiểm tra thực ở production.
- Estimand là ITT effect B−A, đơn vị tỷ lệ.
- CI là Wald normal approximation với independent Bernoulli users.
- Không thực hiện nhiều lần kiểm định/subgroup để chọn kết quả đẹp trong toy.
- Dữ liệu trong toy không chứng minh transferability hay guardrail safety.
- Economic projection giả định CM/cost/N giữ như đã ghi.

### E. Kết quả tính lại

| ID | Kết quả | Unit |
| --- | ---: | --- |
| C01 | A16,0%; B18,0% | confirmed users / assigned |
| C02 | **+2,0 pp** | B−A absolute effect |
| C03 | **[+0,6563; +3,3437] pp** | Wald 95% CI |
| C04 | **+0,8 pp** | Break-even effect |
| C05 | **+72 triệu VNĐ** | Point net projection cho N=40.000 |
| C05–range | **[−8,62; +152,62] triệu VNĐ** | Net CI-transformed, fixed economics |
| C06 | **+0,7 pp** | Support rate descriptive difference |
| C07 | **7,5% vs 8,33%** | Refund share / confirmed users |

### F. Các giới hạn làm thay đổi quyết định

- CI cắt qua **hurdle +0,8 pp**; chưa loại trừ net âm.
- Không có chứng minh CM/cost tương lai và fixed costs.
- Kết quả chỉ có thể suy rộng khi population và effect tương tự.
- Support/refund chưa có separate uncertainty/causal interpretation đủ.
- Nếu safety/compliance gate chưa đạt, không được viện dẫn uplift để bỏ qua.

### G. Tái tạo và trách nhiệm

- Tính số học bằng SQL bảng aggregate và Python/R toy ở các phần trước.
- Người duyệt có quyền cần xác minh source, SRM, data completeness và assumptions.
- Mọi thay đổi sau data as-of phải có revision log.
- Chỉ công bố aggregated/permissioned information phù hợp policy.
- Kết thúc bằng **owner, decision date, next review date và điều gì sẽ khiến đổi quyết định**.

**Một phụ lục không cần dài cho mọi câu hỏi.** Hãy giữ đủ để người đọc tin vì **có thể kiểm tra**, không vì “có rất nhiều trang”.

## 44. Phụ lục có thể có lớp public và lớp phân quyền

Đối với report được gửi rộng:

| Tầng | Người nhận | Có thể chứa | Không được chứa khi không có quyền |
| --- | --- | --- | --- |
| **Executive appendix** | Ban quản lý, các đội liên quan | Metrics, CI, assumptions, owner, aggregate QA | Raw PII, credentials |
| **Reviewer appendix** | Data/Finance/Risk được phân quyền | Query, data dictionary, test details, source IDs/versions | Dữ liệu ngoài mục đích review |
| **Restricted reproducibility pack** | Engineers/auditors được cấp quyền | Job run, row-level QA trong môi trường bảo mật | File xuất không kiểm soát hoặc nội dung không cần thiết |

Nếu có một chart về **phân khúc có quá ít người**, cần áp dụng quy tắc suppression/aggregation để tránh tái định danh. Bản công khai vẫn có thể nói “một số subgroup không được hiển thị vì ngưỡng riêng tư” và cho phép reviewer có quyền xem phương pháp kiểm tra phù hợp.

## 45. Bài tập độc lập: tự xây phụ lục cho một thử nghiệm khác

**Tình huống E/F sau đây là bộ dữ liệu giả định độc lập**, **không cộng dồn** với A/B, không dùng chung chi phí hoặc effect. Một nhóm nghiên cứu giả định kiểm tra nội dung giải thích phí thuê trước xác nhận.

| Thuộc tính | Control E | Treatment F |
| --- | ---: | ---: |
| **Assigned eligible users** | **4.000** | **4.000** |
| **Confirmed users D7** | **560** | **612** |
| **Not confirmed D7** | **3.440** | **3.388** |
| **Support users D7** | **180** | **212** |
| **Refunded confirmed users D30** | **28** | **36** |

Giả định:

- Randomized 1:1 theo canonical user, một arm/user, không missing, source COMPLETE và D7/D30 đã mature trong **bài tập chuẩn**.
- Đơn vị metric primary là **có ít nhất một confirmed booking trong D7** trên **assigned eligible users**; ITT effect F−E.
- Contribution margin **100.000 VNĐ** trên mỗi incremental confirmed user.
- Incremental treatment cost **700 VNĐ** cho mỗi eligible treated user F.
- Có thể cân nhắc rollout cho **30.000 eligible users** tương tự population.
- Chỉ sử dụng **Wald 95% CI** minh họa với independent-user assumptions.
- Chưa tính fixed costs, refund/operations risk hay future mix differences.
- Mọi giá trị đều **học tập**, không phải kết quả kinh doanh thật.

### 45.1. Bài tập lập hồ sơ

1. Viết một **decision question** cho Product owner: giữ E, test tiếp F, ramp có holdout hay mở toàn bộ.
2. Định nghĩa metric contract tối thiểu: **grain, tử số, mẫu số, t0, D7 window, source, maturity, duplicate rule và ITT**.
3. Tính conversion rates E và F, chênh **điểm phần trăm** và uplift **tương đối**.
4. Dựng SE/Wald 95% CI cho \(p_F-p_E\); chuyển cận sang pp và nói khoảng có chứa 0 không.
5. Tính break-even \(\Delta_{\mathrm{BE}}\) từ **CM 100.000** và **cost 700**; so với khoảng CI, không chỉ point estimate.
6. Dự phóng cho 30.000 eligible users: incremental confirmed users, gross contribution, incremental treatment cost và point net.
7. Truyền cận CI effect qua \(Net(\Delta,N)=N(CM\Delta-c)\) khi assumptions cố định. Khoảng có chứa net âm không?
8. Tính support rate E/F, refund share trên confirmed users, refund rate trên assigned users. Nêu **khác nhau về mẫu số**.
9. Viết bảng **claim ID → công thức → bằng chứng** ít nhất năm dòng.
10. Nêu ít nhất **bảy quality gates** cho phụ lục thực tế; ghi rõ gate nào là giả định chứ không phải đã kiểm.
11. Viết **chú thích biểu đồ** cho effect dot-and-whisker có đường 0 pp và hurdle.
12. Viết một **tóm tắt executive 4–6 câu** không gọi point net là đã phát sinh.
13. Một reviewer hỏi “Có 95% xác suất F tăng conversion không?” — giải thích vì sao cách suy từ frequentist CI là sai.
14. Một reviewer hỏi “Bấm nút F rồi chuyển đổi nhiều hơn, có cần loại người không bấm khỏi mẫu không?” — trả lời về ITT/post-treatment bias.
15. Cho **tình huống thay thế**, giả sử sau xuất bản phát hiện **18 confirmed users** trong F bị đếm trùng theo event ID. Giữ nguyên denominator 4.000, xác định tử số đã sửa, rate F, effect mới, và quy trình revision phù hợp. **Không trộn tình huống thay thế này với đáp án CI/economics chính nếu chưa tính lại toàn bộ.**
16. Lập phân quyền giữa executive appendix và restricted data QA pack, không đưa raw IDs/PII vào tài liệu cho mọi người.
17. Viết một câu nêu khác biệt giữa **“đã tái lập số học”** và **“đã xác nhận inference causal valid”**.

**Hãy tự giải trước khi đọc đáp án.** Không dùng con số 6.000/6.000 hay margin 150.000 của ví dụ A/B để tính bộ E/F.

## 46. Đáp án E/F: metric contract, tỷ lệ và độ bất định

### 46.1. Decision question và metric

> “Người phụ trách Product có nên giữ E, tiếp tục thử F có đối chứng, ramp F theo ngưỡng an toàn hay rollout 100% trên 30.000 eligible users tương tự cohort thử, xét confirmed D7, economics và support/refund guardrails?”

Metric contract phải có:

| Trường | Định nghĩa cho E/F |
| --- | --- |
| **Outcome** | Có ít nhất một authoritative confirmed booking trong D7 |
| **Grain** | canonical user đã được gán experiment |
| **Denominator** | 4.000 assigned eligible users mỗi arm đủ D7 |
| **Numerator** | 560 ở E, 612 ở F |
| **Time origin** | assigned_at |
| **Window** | [assigned_at, assigned_at + 7×24 giờ) |
| **Source** | Backend confirmed state, không phải click/request |
| **Identity** | Dedup user/booking event theo quy tắc riêng |
| **Pending/unknown** | Không coi như non-converted |
| **Estimand** | ITT \(p_F-p_E\), signed treatment−control |

### 46.2. Tỷ lệ và đơn vị effect

\[
\widehat p_E=560/4000
=0{,}14=14{,}0\%,
\]

\[
\widehat p_F=612/4000
=0{,}153=15{,}3\%.
\]

\[
\boxed{
\widehat\Delta_{F-E}
=0{,}153-0{,}14
=0{,}013=+1{,}3\ \mathrm{pp}.
}
\]

Thay đổi tương đối:

\[
\frac{0{,}013}{0{,}14}
\approx\boxed{+9{,}2857\%\ \text{tương đối}}.
\]

Vì thế **+1,3 pp** khác **+9,29% tương đối**.

### 46.3. SE và Wald 95% CI

\[
\begin{aligned}
\widehat{SE}
&=\sqrt{
\frac{0{,}14(0{,}86)}{4000}
+
\frac{0{,}153(0{,}847)}{4000}
}\\
&\approx\boxed{0{,}00790555}.
\end{aligned}
\]

\[
\begin{aligned}
CI_{95\%}(\Delta)
&\approx0{,}013\pm1{,}96(0{,}00790555)\\
&\approx[-0{,}00249488;\ 0{,}02849488].
\end{aligned}
\]

Đơn vị điểm phần trăm:

\[
\boxed{CI_{95\%}(\Delta)\approx
[-0{,}2495;\ +2{,}8495]\ \mathrm{pp}.}
\]

Khoảng chứa **0** và chứa cả effect dưới ngưỡng kinh tế. Không được kết luận “F không có lợi ích” chỉ vì chưa đủ precision; cũng không được gọi point estimate dương là lợi ích chắc chắn.

## 47. Đáp án E/F: hòa vốn, giá trị và guardrails

### 47.1. Hurdle và net point

Cost/margin của **bài tập E/F**:

\[
\boxed{
\Delta_{\mathrm{BE}}
=700/100000
=0{,}007
=+0{,}7\ \mathrm{pp}.
}
\]

Với \(N=30000\), effect point \(0{,}013\):

\[
Incremental\ confirmed=30000(0{,}013)
=\boxed{390}.
\]

\[
Gross\ contribution=390(100000)
=\boxed{39\ \text{triệu VNĐ}}.
\]

\[
Incremental\ cost=30000(700)
=\boxed{21\ \text{triệu VNĐ}}.
\]

\[
\boxed{
Point\ net=39-21=+18\ \text{triệu VNĐ}.
}
\]

Điểm uplift +1,3 pp cao hơn hurdle +0,7 pp, nhưng **cận dưới CI −0,2495 pp** thấp hơn hurdle. Không nói “đã có 18 triệu”, chỉ nói **point projection theo assumptions**.

### 47.2. Khoảng net khi giữ economics cố định

\[
Net(\Delta)=30000(100000\Delta-700).
\]

\[
\boxed{
\text{Effect-CI-transformed net range}
\approx[-28{,}48;\ +64{,}48]\ \text{triệu VNĐ}.
}
\]

Đây **chưa phải** prediction interval đầy đủ của lợi nhuận rollout vì còn uncertainty của CM, cost, mix, refund và khả năng effect duy trì.

### 47.3. Support và refund trên đúng mẫu số

| Metric | E | F | Chênh mô tả F−E |
| --- | ---: | ---: | ---: |
| Support user D7 / assigned | 180/4.000 = **4,5%** | 212/4.000 = **5,3%** | **+0,8 pp** |
| Refunded confirmed users / confirmed | 28/560 = **5,0%** | 36/612 ≈ **5,88%** | **+0,8824 pp** |
| Refunded / all assigned | 28/4.000 = **0,7%** | 36/4.000 = **0,9%** | **+0,2 pp** |

**Refund share** có mẫu số **những người đã confirmed**, tức subgroup sau treatment; nó không trực tiếp là effect ITT lên refunds. Guardrails chưa có CI/power analysis trong toy, nên **chưa được chứng minh an toàn hoặc gây hại** chỉ dựa vào bảng.

### 47.4. Đề xuất có điều kiện

Một bản tóm tắt trung thực:

> “F được ước lượng tăng confirmed D7 **+1,3 pp** trong thử nghiệm giả định, nhưng Wald CI **[−0,2495; +2,8495] pp** còn cắt qua 0 và ngưỡng hòa vốn **+0,7 pp**. Điểm net ngoại suy cho 30.000 users là **+18 triệu VNĐ**, song khoảng biến đổi theo CI có thể âm. Support và refund có dấu hiệu cần theo dõi, chưa đủ bằng chứng định lượng để khẳng định tác động guardrail. **Không cam kết full rollout từ point estimate**; nếu dữ liệu, tính hợp lệ thử nghiệm, readiness và safety gates đều đạt, cân nhắc kiểm chứng thêm/ramp có đối chứng và chốt ngày review.”

Đây là **mẫu trình bày phương pháp**, không phải quyết định sản phẩm thật.

## 48. Đáp án E/F: claim ledger và chú thích biểu đồ

### 48.1. Claim ledger tối thiểu

| ID | Phát biểu phải kiểm tra | Nguồn/tính toán | Status trong toy |
| --- | --- | --- | --- |
| **E01** | E=14%, F=15,3% | 560/4.000, 612/4.000 | ARITHMETIC |
| **E02** | Difference +1,3 pp | 0,153−0,14 | ARITHMETIC |
| **E03** | Wald CI −0,2495..+2,8495 pp | SE + 1,96 | ARITHMETIC; ASSUMPTIONS |
| **E04** | Hurdle +0,7 pp | 700/100.000 | ECONOMIC ASSUMPTION |
| **E05** | Point net +18 triệu | 30.000×(0,013×100.000−700) | PROJECTION |
| **E06** | Support +0,8 pp | 212/4.000−180/4.000 | DESCRIPTIVE |
| **E07** | Refund share 5% vs 5,88% | 28/560, 36/612 | DESCRIPTIVE; POST-TREATMENT DENOM |

Trên dữ liệu thật, thêm **data source, as-of, owner và QA status**. Không biến nhãn ARITHMETIC thành **SOURCE_VERIFIED** khi chưa kiểm chứng source.

### 48.2. Bảy quality gates để tự rà soát

1. **Eligibility trước assignment**: không chọn user theo click sau treatment.
2. **Canonical user ID**: một arm/user, duplicate và crossovers được đối soát.
3. **Assignment randomization**: allocation logs/SRM, expected split.
4. **Primary event source**: confirmed backend đúng trạng thái, timestamp và D7.
5. **Source completeness/maturity**: không xem missing là zero.
6. **Guardrail sources**: support/refund đúng cửa sổ và denominator; đủ D30.
7. **Economics**: CM/cost có chứng cứ và cùng đơn vị.
8. **External population**: kiểm tra target mix/capacity.
9. **Privacy**: không phát tán raw user IDs hoặc payment info trong pack.

Trong bài này, các điều kiện trên **chỉ được giả định**, không có dữ liệu nguồn để xác minh.

### 48.3. Caption cho dot-and-whisker

> “Confirmed-user D7 ITT: E=560/4.000 (14,0%), F=612/4.000 (15,3%). Difference F−E **+1,3 pp**; Wald 95% CI **[−0,2495; +2,8495] pp** dưới giả định independent users. Đường tham chiếu: **0 pp** và economic break-even **+0,7 pp** (CM 100.000 VNĐ, cost 700 VNĐ/treated). Dữ liệu tổng hợp giả định; chưa chứng minh economics và safety trong production.”

Nhãn effect +1,3 pp không được viết thành “+9,29 pp” chỉ vì uplift tương đối là 9,29%.

## 49. Đáp án E/F: restatement, ITT và bảo mật

### 49.1. Nếu F có 18 confirmed users bị đếm trùng

Đây là **tình huống thay thế**, không nhập vào bảng kết quả chính:

\[
Confirmed_F^{revised}=612-18=\boxed{594}.
\]

Giữ denominator 4.000:

\[
p_F^{revised}=594/4000
=\boxed{0{,}1485=14{,}85\%}.
\]

\[
\boxed{
\Delta_{F-E}^{revised}
=14{,}85\%-14{,}0\%
=+0{,}85\ \mathrm{pp}.
}
\]

Nếu tính lại CI, net, economic/guardrail semantics trên bảng mới, phải **re-run toàn bộ** với **snapshot version mới**. Không giữ CI cũ **[−0,2495;+2,8495] pp** rồi ghép với point mới +0,85 pp. Cũng cần xác minh 18 trùng có ảnh hưởng **refund/support joins** không; không mặc định guardrail numerator giữ nguyên.

Quy trình revision:

1. Ghi **v2**, nguồn/sự cố duplicate ID và thời điểm phát hiện.
2. Lưu **v1** cùng data as-of cũ; không overwrite báo cáo đã phát hành.
3. Chạy lại dedup/cohort/metric/CI/economics/figures và quality gates.
4. Tạo **diff claim ledger**: E01, E02, E03, E05 và có thể E07.
5. Gửi lại decision owner và người reviewer với ảnh hưởng lên recommendation.

**Không coi 18 duplicates là 18 khách được “cứu” nhờ xử lý dữ liệu**. Đây là lỗi đo lường, không phải thay đổi hành vi.

### 49.2. Về câu hỏi “Có 95% xác suất F tốt hơn không?”

Với một frequentist CI 95%, không thể suy ra trực tiếp xác suất effect thật dương là 95%, nhất là **CI đang chứa cả số âm và dương**. Cần Bayesian model/prior/posterior nếu muốn xác suất tham số theo giả định, hoặc dùng inference phù hợp với câu hỏi quyết định khác.

### 49.3. Về chỉ tính người thật sự xem F

Nếu người dùng **được gán F nhưng không thấy UI**, việc loại họ sau assignment có thể gây **selection bias**. ITT dùng **assigned users** làm mẫu số theo policy. Nếu cần estimate cho compliers, phải xác định estimand/design và giả định khác, không tự filter bằng exposure rồi gọi đó là randomized comparison.

### 49.4. Tách công khai và dữ liệu hạn chế quyền

**Executive appendix:** bảng aggregate, định nghĩa, method, CI, hurdle, uncertainty, data as-of và decision gate.

**Restricted QA pack:** source query, user/booking keys khi được phép, duplicate audit, access logs, source completeness và reviewer notes có phân quyền.

Minh bạch về phương pháp có thể đạt được **mà không công khai PII**; không nên gắn raw data trong slide hoặc email chỉ để người nghe thấy “chi tiết”.

## 50. Python tự đối chiếu bài tập độc lập

Mã sau chỉ dùng số E/F từ bài tập, **không lấy dữ liệu/giá trị A/B**:

~~~python
from math import sqrt, isclose

n_e, y_e = 4_000, 560
n_f, y_f = 4_000, 612
pe, pf = y_e/n_e, y_f/n_f
delta_ef = pf-pe
se_ef = sqrt(
    pe*(1-pe)/n_e + pf*(1-pf)/n_f
)
lo_ef = delta_ef - 1.96*se_ef
hi_ef = delta_ef + 1.96*se_ef

N_ex = 30_000
CM_ex = 100_000
cost_ex = 700
be_ex = cost_ex/CM_ex

def net_ex(d):
    return N_ex*(CM_ex*d-cost_ex)

support_e, support_f = 180/n_e, 212/n_f
refund_e, refund_f = 28/y_e, 36/y_f

assert isclose(pe,.14)
assert isclose(pf,.153)
assert isclose(delta_ef,.013)
assert isclose(se_ef,.007905551846645495)
assert isclose(lo_ef,-.0024948816194251874)
assert isclose(hi_ef,.028494881619425157)
assert isclose(be_ex,.007)
assert isclose(N_ex*delta_ef,390)
assert isclose(net_ex(delta_ef),18_000_000)
assert isclose(net_ex(lo_ef),-28_484_644.85827556)
assert isclose(net_ex(hi_ef),64_484_644.858275466)
assert isclose(support_e,.045)
assert isclose(support_f,.053)
assert isclose(refund_e,.05)
assert isclose(refund_f,36/612)

# A separate hypothetical revision; do not mix with main CI.
revised_f_confirmed = y_f-18
revised_pf = revised_f_confirmed/n_f
revised_delta = revised_pf-pe
assert revised_f_confirmed == 594
assert isclose(revised_pf,.1485)
assert isclose(revised_delta,.0085)

print({
    "original_effect_pp":100*delta_ef,
    "wald_95_ci_pp":[100*lo_ef,100*hi_ef],
    "hurdle_pp":100*be_ex,
    "point_net_vnd":net_ex(delta_ef),
    "ci_transformed_net_vnd": [
        net_ex(lo_ef),net_ex(hi_ef)
    ],
    "support_difference_pp":100*(support_f-support_e),
    "revised_effect_pp":100*revised_delta,
})
~~~

Các con số in ra chỉ kiểm tra toán học từ bảng toy. Để thực sự audit, người đọc phải **đối chiếu nguồn, version, watermark và phương pháp** trước khi gọi kết quả verified.

## 51. Những lỗi thường gặp khi biên soạn phụ lục phương pháp

| Lỗi | Vì sao làm người đọc kiểm sai? | Cách sửa |
| --- | --- | --- |
| **Chỉ đính kèm screenshot code** | Không có nguồn, ngày chốt, tham số | Manifest, query/version, output IDs |
| **Ghi “theo dữ liệu” mà không có source** | Không biết số đến từ đâu | Nguồn, owner, as-of, watermark |
| **Đặt tên “conversion” nhưng không định nghĩa trạng thái** | Click/request bị lẫn confirmed | Metric contract, state source-of-truth |
| **Bỏ tử số hoặc mẫu số** | Không biết tỷ lệ là user/session/booking | Nêu counts và grain |
| **Mẫu số đổi giữa slide và phụ lục** | Effect không thể tái lập | Shared fact table, claim IDs |
| **Lấy chỉ người đã dùng treatment** | Selection bias/post-treatment filtering | ITT theo assigned users |
| **Bỏ qua người bị crossover** | Có thể làm sai randomization validity | Audit crossovers và policy được phê duyệt |
| **Gán pending/missing outcome thành 0** | Đánh giá conversion sai | Source completeness/maturity states |
| **Dùng ngày lịch cho D7 nhưng giải thích 7×24 giờ** | Outcome window không nhất quán | Chốt một định nghĩa và code đúng |
| **Đếm booking retry nhiều lần** | Tử số inflated | Dedup canonical booking state |
| **Đếm tổng booking thay vì distinct confirmed users** | Sai metric grain | Binary per eligible user |
| **Gọi sample balance là randomization chứng minh** | Gán có thể lỗi dù n cân bằng | Allocation logs/SRM/covariate QA |
| **Không nêu source watermark** | Late data làm thay đổi denominator/status | As-of + completeness QA |
| **Dùng timestamp nhập kho thay event time** | Cửa sổ D7 sai | Event-time semantics |
| **Trộn timezone ở bước join và xuất chart** | Lệch ranh ngày | UTC-aware computation và display TZ |
| **Không công bố exclusions** | Reviewer không biết ai bị bỏ | Cohort flow table |
| **Viết +12,5 pp khi ý là +12,5% tương đối** | Phóng đại effect | +2 pp = +12,5% relative |
| **Đặt “SE=0,0069 pp”** | Quên đổi từ tỷ lệ sang pp | Nhân 100 khi trình bày pp |
| **Giả sử CI là xác suất 95% về tham số** | Sai frequentist interpretation | Ghi đúng coverage |
| **Chọn CI method sau khi thấy kết quả** | Selective reporting | Pre-specify estimator/method |
| **Lấy user clustering là độc lập** | SE có thể sai | Inference theo unit design |
| **Không xét repeated looks/subgroups** | False discoveries tăng | Multiplicity/sequential methodology |
| **Thấy CI effect dương rồi khẳng định chắc có lời** | Hurdle có thể cao hơn lower bound | C04 và economic comparison |
| **Dùng GMV làm contribution margin** | Lợi nhuận giả | Định nghĩa CM sau biến phí |
| **Trừ cost chỉ cho người converted** | Sai đơn vị treatment cost | Cost per eligible treated user |
| **Nhân incremental users với average booking margin không kiểm tra** | Booking mix có thể đổi | Incremental CM analysis/sensitivity |
| **Chỉ báo point net mà không có downside** | Che uncertainty | Net bounds dưới fixed economics |
| **Gọi CI-transformed net là forecast interval đầy đủ** | Không xét future uncertainty | Ghi giới hạn rõ |
| **Refund share confirmed được gọi ITT effect** | Post-treatment denominator | Guardrail estimand riêng |
| **Guardrail không có p-value nên nói an toàn** | Không có evidence of absence | Safety checks/power/incident review |
| **Mọi gate đều ghi PASS theo lời nói** | Không biết đã đo hay chỉ giả định | PASS/FAIL/ASSUMED/NOT_EVALUATED |
| **Không phân biệt source audit với arithmetic audit** | Tính đúng nhưng đầu vào sai | Hai lớp verification |
| **Một link tới file không được cấp quyền** | Reviewer không thể mở | Access policy và mô tả review path |
| **Đính raw IDs/PII vào appendix** | Vi phạm quyền riêng tư | Aggregate/permissioned QA |
| **Hash email đơn giản và coi là vô danh** | Dễ tái nhận dạng | Secure pseudonymization nếu cần |
| **Sửa số trên slide sau khi nhận late events** | Mất lịch sử quyết định | Dataset/analysis/revision log |
| **Không nêu reviewer và thời điểm** | Không rõ accountability | Owner, review date và sign-off |
| **Không ghi cái gì có thể đổi quyết định** | Phụ lục chỉ là kho tư liệu | Decision gates, scenario sensitivity |
| **Quá nhiều mã nhưng không có claim index** | Khó truy tìm số trên slide | Claim ledger và figure IDs |
| **Trình bày hình ảnh đẹp hơn độ đúng** | Trục/màu có thể gây nhầm | Axis, denominator, CI, label |
| **Dùng thực hành toy như kết quả nội bộ** | Ngụy tạo bằng chứng | Label SYNTHETIC/ASSUMED rõ |
| **Tự báo “đã chạy kiểm thử” khi chưa chạy** | Sai provenance | Ghi “example code, not executed” |

## 52. Checklist nghiệm thu phụ lục phương pháp

### 52.1. Claim và bối cảnh quyết định

- [ ] Phụ lục gắn với đúng **decision brief/deck version**.
- [ ] Mỗi claim quan trọng có **ID** và vị trí chart/table liên quan.
- [ ] Người đọc thấy rõ target population, experiment population và data as-of.
- [ ] Các chỉ số được định nghĩa theo **đơn vị/tử số/mẫu số/time window**.
- [ ] Có action set và câu hỏi quyết định, không chỉ thông số mô tả.
- [ ] Claim có thể đảo ngược quyết định xuất hiện cả ở executive summary.
- [ ] Phân biệt **observed, estimated, assumed, projected**.
- [ ] Có owner, reviewer, ngày review và mục tiêu sử dụng.

### 52.2. Dữ liệu và khả năng truy vết

- [ ] Có source manifest, source owner, data version, watermark và độ trưởng thành.
- [ ] Cohort flow nêu eligible, included, excluded, pending/unknown.
- [ ] Assignment/canonical identity và booking dedup được mô tả rõ.
- [ ] Non-converted chỉ tính khi đủ window và nguồn complete.
- [ ] Event time khác ingestion time; timezone và end boundary rõ.
- [ ] Không trộn confirmed_user với bookings hoặc sessions.
- [ ] Có kiểm tra randomization, SRM, crossover và exclusions khi cần.
- [ ] Có data QA status: PASS/FAIL/ASSUMED/NOT_EVALUATED.
- [ ] Có revision log khi source/backfill/metric logic thay đổi.
- [ ] Reviewer được cấp quyền đúng chỗ; không để lộ raw PII.

### 52.3. Phép tính, thống kê và kinh tế

- [ ] Dùng **shared source table** để slide và appendix cùng con số.
- [ ] Các tỷ lệ được đối soát bằng cả counts và formulas.
- [ ] Difference, relative uplift và pp không bị đánh tráo.
- [ ] Estimand, unit of inference và assumptions được viết rõ.
- [ ] CI method, coefficient, inference limitations được nêu.
- [ ] Có hướng dẫn xử lý group dependence, sequential looks nếu áp dụng.
- [ ] Không gọi CI là posterior probability hoặc certainty of rollout.
- [ ] Có economic hurdle từ contribution và treatment cost đúng đơn vị.
- [ ] Quy mô rollout N được phân biệt với observed trial n.
- [ ] Point net có contribution, cost và missing cost disclosures.
- [ ] Nếu biến đổi CI effect thành net range, ghi **fixed economics only**.
- [ ] Sensitivity cho margin/cost và population applicability được trình bày.
- [ ] Guardrails có đúng denominator và window, không gọi mô tả là causal harm.

### 52.4. Code, biểu đồ và xuất bản an toàn

- [ ] SQL/Python/R nếu cung cấp có input contract, version và expected outputs.
- [ ] Có kết quả đối soát độc lập; không tuyên bố đã chạy khi chưa chạy.
- [ ] Source query được kiểm tra quyền truy cập và không chứa credentials.
- [ ] Figure registry có chart ID, source version, axes, CI, labels và method.
- [ ] Trục/scale không tạo cảm giác sai về độ lớn effect.
- [ ] Có mốc 0 và business hurdle khi effect plot phục vụ decision economics.
- [ ] Các nhóm quá nhỏ có suppression/privacy controls khi cần.
- [ ] Executive appendix đủ hiểu, reviewer pack đủ kiểm, raw restricted nếu có quyền.
- [ ] Links không bị hỏng hoặc lộ dữ liệu trái mục đích.
- [ ] Có runbook, output checks và nơi báo phản biện/sửa lỗi.

## 53. Executive summary mẫu gắn với phụ lục cho ví dụ chính

| Thành phần | Dữ kiện và tình trạng |
| --- | --- |
| **Câu hỏi quyết định** | Giữ A, thử thêm, ramp B có holdout hay full launch? |
| **Metric contract** | confirmed_user_rate_d7/v1, user-level ITT |
| **Synthetic cohort** | 6.000 users ở A, 6.000 ở B, giả định đủ D7 |
| **Primary observed rates** | A 16,0%; B 18,0% |
| **Effect point** | **+2,0 pp**, tức **+12,5% tương đối** |
| **CI** | Wald approx **[+0,6563; +3,3437] pp** |
| **Economic assumptions** | CM 150.000 VNĐ/incremental confirmed user; cost 1.200 VNĐ/eligible B |
| **Break-even** | **+0,8 pp** |
| **Rollout scenario** | N=40.000 eligible users tương tự toy population |
| **Point net** | **+72 triệu VNĐ** |
| **CI-transformed net** | **[−8,62; +152,62] triệu VNĐ**, không phải full profit forecast |
| **Support** | A 5,0%, B 5,7%, descriptive difference +0,7 pp |
| **Refund share** | 7,5% vs 8,33% trên confirmed users, post-treatment denominator |
| **Validity status** | Toy giả định randomization, completeness và maturity; không phải kiểm toán thật |
| **Data as-of** | 20/10/2026, 23:59 +07, synthetic |
| **Decision implication** | Chưa loại trừ effect dưới hurdle; cần gates về data quality, economics, risk |
| **Appendix links** | C01–C07; metric contract, SQL, Python/R, source manifest, revision log |

Đoạn có thể đọc ở buổi review:

> “Phụ lục này cho phép truy từ claim **B−A +2 điểm phần trăm** tới hai tỷ lệ **960/6.000** và **1.080/6.000**, metric contract user-level confirmed D7 và phép tính Wald CI **[+0,6563;+3,3437] pp**. Với assumptions CM **150.000 VNĐ** trên mỗi incremental confirmed user và treatment cost **1.200 VNĐ** trên mỗi eligible user, mức hòa vốn là **+0,8 pp**; điểm net giả định cho 40.000 users là **+72 triệu VNĐ** nhưng khoảng biến đổi từ CI còn bao gồm **−8,62 triệu**, chưa kể uncertainty ngoài mô hình. Các bảng support/refund được trình bày đúng mẫu số và chưa xác nhận tác động guardrail; chất lượng nguồn/randomization là **giả định toy**, không phải audited status. Trước bất kỳ quyết định thực tế nào, owner cần kiểm tra dữ liệu, economics, safety gates và lịch theo dõi/rollback, rồi lưu decision log theo data as-of.”

**Câu “đã tái lập số học” là một chứng nhận hẹp.** Người duyệt được quyền phản biện metric semantics, source integrity, causal validity và economic transferability ngay cả khi mọi công thức trong phụ lục đều tính đúng.

## 54. Kết luận: người đọc có thể lần ngược và chất vấn kết luận

Một câu chuyện bằng dữ liệu đáng tin phải có **đường trở về bằng chứng**:

\[
\boxed{
\text{Claim trong deck}
\rightarrow\text{Claim ID}
\rightarrow\text{Metric contract}
\rightarrow\text{Data as-of + QA}
\rightarrow\text{Method + assumptions}
\rightarrow\text{Recomputed result}
\rightarrow\text{Decision limits}.
}
\]

Ở ví dụ chính, cùng một công thức xuất hiện nhất quán:

\[
\boxed{
960/6000=16\%,\quad
1080/6000=18\%,\quad
B-A=+2\ \mathrm{pp}.
}
\]

Ngưỡng kinh tế **+0,8 pp**, khoảng thống kê **[+0,6563;+3,3437] pp** và khoảng net biến đổi từ CI **[−8,62;+152,62] triệu VNĐ** cho thấy tại sao **một ước lượng tăng conversion có tín hiệu tích cực vẫn cần economics và risk gates** trước quyết định rollout. Bộ thực hành E/F minh họa cách người học tự dựng một hồ sơ khác và cập nhật phiên bản khi phát hiện lỗi dữ liệu.

**Ghi nhớ:** **Chuẩn bị phụ lục phương pháp không phải để làm báo cáo trông “khoa học” hơn. Đó là cách cho người đọc có quyền và đủ bối cảnh kiểm tra từng bước từ dữ liệu tới quyết định, phân biệt điều đã xác minh với giả định, nhận diện sai sót, bảo vệ quyền riêng tư và sửa kết luận có trách nhiệm khi bằng chứng thay đổi.** Phụ lục tốt khiến câu chuyện có thể **được tin vì có thể bị kiểm tra**, chứ không vì không ai chất vấn.
