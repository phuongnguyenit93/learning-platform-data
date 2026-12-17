# Nêu rõ điều kiện khiến khuyến nghị không còn phù hợp

Một nhóm sản phẩm thử nghiệm checklist hướng dẫn người dùng mới. Tỷ lệ kích hoạt trong 30 ngày tăng từ **30% lên 36%**. Nhóm phân tích đề xuất triển khai theo giai đoạn vì hiệu quả quan sát tích cực, khoảng tin cậy không chứa 0 và mô hình kinh tế minh họa vẫn có giá trị dương ở cận dưới. Nhưng khuyến nghị đó có thể mất hiệu lực nếu nhóm người dùng sắp tới khác hẳn mẫu thử nghiệm, định nghĩa “kích hoạt” thay đổi, chi phí hỗ trợ tăng, hoặc hệ thống không còn ghi nhận sự kiện đầy đủ.

Một khuyến nghị có căn cứ cần nói rõ **nên làm gì, dựa trên bằng chứng nào, áp dụng cho ai, với những giả định nào, trong thời hạn nào và điều kiện nào buộc phải xem xét lại**. Không có điều kiện hiệu lực, một kết luận đúng trong bối cảnh hôm nay dễ bị sử dụng sai vào một thị trường, thời điểm hoặc quy trình khác.

Trong chương **Khuyến nghị có căn cứ** thuộc module **DATA_ANALYTICS**, bài này hướng dẫn chuyển kết quả phân tích thành quyết định có điều kiện. Người học sẽ xác định phạm vi áp dụng, theo dõi các giả định trọng yếu, đặt ngưỡng dừng/đánh giá lại, phân biệt tín hiệu với nhiễu, và ghi lại ai chịu trách nhiệm khi bằng chứng hoặc hoàn cảnh thay đổi. Toàn bộ dữ liệu, kết quả thử nghiệm và giá trị kinh tế bên dưới là **giả định phục vụ học tập**, không phải kết quả của doanh nghiệp thật.

> **Nguyên tắc:** khuyến nghị không phải một câu kết luận vĩnh viễn. Đó là một quyết định có phạm vi, phiên bản, điều kiện và cơ chế xem xét lại. Khi điều kiện nền thay đổi, phải đánh giá lại bằng chứng trước khi tiếp tục áp dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **phát hiện dữ liệu, kết luận phân tích, khuyến nghị và quyết định đã được phê duyệt**.
2. Viết khuyến nghị gồm **hành động, đối tượng, kết quả mong đợi, bằng chứng, giả định và giới hạn**.
3. Xác định **phạm vi áp dụng**: nhóm người dùng, thị trường, kênh, thiết bị, thời điểm và quy trình.
4. Xây dựng **assumption register** để ghi các giả định có thể làm thay đổi quyết định.
5. Phân biệt điều kiện **dừng ngay**, **tạm giữ để điều tra**, **mở rộng có kiểm soát** và **đánh giá lại định kỳ**.
6. Đặt ngưỡng theo metric, đơn vị, cửa sổ thời gian, mẫu số và người chịu trách nhiệm.
7. Diễn giải khoảng tin cậy và mức độ bất định mà không hứa chắc kết quả tương lai.
8. Tính tác động tuyệt đối, tương đối, chi phí và ngưỡng hòa vốn theo giả định minh bạch.
9. Phân biệt **thay đổi hiệu quả**, **thay đổi cơ cấu**, **thay đổi đo lường** và **thay đổi môi trường**.
10. Nhận diện khi một kết quả thử nghiệm không thể chuyển sang nhóm khách hàng hoặc thị trường khác.
11. Xác định các điều kiện về chất lượng dữ liệu, tính đầy đủ sự kiện và tính nhất quán của định nghĩa metric.
12. Theo dõi độ trung thành khi triển khai, tải vận hành, chất lượng dịch vụ và tác động ngoài dự kiến.
13. Phân biệt ngưỡng kinh doanh đã duyệt với ngưỡng thống kê được chọn sau khi xem kết quả.
14. Tránh dùng dữ liệu quan sát để tuyên bố tác động nhân quả.
15. Thiết kế lịch rà soát, trigger tái phân tích, người phê duyệt và nhật ký phiên bản khuyến nghị.
16. Dùng SQL kiểm tra cohort, mẫu số, độ trưởng thành và các tín hiệu vi phạm.
17. Dùng Python để tính hiệu quả, khoảng tin cậy minh họa, kịch bản kinh tế và điều kiện dừng.
18. Soạn memo khuyến nghị có giới hạn và ngôn ngữ phù hợp với mức bằng chứng.
19. Đánh giá khi nào cần thử nghiệm lại, mở rộng dữ liệu hoặc rút lại khuyến nghị.
20. Giải 20 bài tập về điều kiện hiệu lực, ngưỡng, rủi ro và tái thẩm định.

## 2. Bốn lớp phải tách trong một quyết định

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Quan sát** | Dữ liệu cho thấy điều gì? | Activation 30 ngày là 30% ở Control và 36% ở Treatment. |
| **Kết luận phân tích** | Khác biệt có thể được diễn giải thế nào trong thiết kế đã dùng? | Ước lượng ITT tăng 6 điểm phần trăm trong nhóm người dùng đủ điều kiện được phân ngẫu nhiên. |
| **Khuyến nghị** | Nên làm gì trong phạm vi nào? | Triển khai checklist theo giai đoạn cho người dùng mới có đặc điểm tương tự mẫu thử nghiệm. |
| **Quyết định** | Ai đã chấp thuận hành động và nguồn lực? | Product owner phê duyệt rollout 10%, có điều kiện dừng và lịch review. |

Không viết “dữ liệu chứng minh nên rollout toàn bộ” nếu thử nghiệm chỉ kiểm tra một nhóm, một khoảng thời gian và một phiên bản checklist. Phân tích hỗ trợ quyết định; **người có thẩm quyền vẫn chịu trách nhiệm về lựa chọn và rủi ro**.

## 3. Khuyến nghị là một mệnh đề có điều kiện

Một cấu trúc dễ kiểm tra:

\[
\boxed{\text{Nếu }A\text{ còn đúng và }G\text{ đạt, thực hiện }R
\text{ trong phạm vi }S;\text{ nếu }T\text{ xảy ra, dừng hoặc xem xét lại.}}
\]

Trong đó:

- \(A\): giả định nền và điều kiện áp dụng.
- \(G\): bằng chứng/guardrails cần đạt.
- \(R\): hành động được đề xuất.
- \(S\): phạm vi, thời gian, phiên bản và đối tượng.
- \(T\): trigger khiến khuyến nghị không còn phù hợp.

Ví dụ ngắn:

> “Triển khai checklist onboarding theo giai đoạn cho người dùng mới đủ điều kiện, **nếu** sự kiện activation 30 ngày được ghi nhận đầy đủ, lift tái xác nhận dương, mức tăng ticket hỗ trợ vẫn dưới ngưỡng đã duyệt và giá trị đóng góp ròng còn dương. **Tạm dừng mở rộng** nếu có sự cố quyền riêng tư, metric bị đổi định nghĩa hoặc guardrail vượt ngưỡng; đánh giá lại sau mỗi cohort đã đủ 30 ngày.”

Khuyến nghị này **có thể bị bác bỏ bởi dữ liệu mới**. Đó là một đặc tính tốt: người đọc biết chính xác điều gì sẽ khiến nhóm phân tích đổi ý.

## 4. Tình huống giả định và câu hỏi quyết định

Một dịch vụ S thử nghiệm checklist hướng dẫn người dùng mới hoàn thành các bước thiết lập. Mục tiêu là tăng **tỷ lệ kích hoạt trong 30 ngày** mà không làm tải hỗ trợ vượt năng lực.

**Thiết kế giả định:**

- Đơn vị phân ngẫu nhiên: **một `user_id` mới đủ điều kiện**, tại thời điểm đăng ký; không phân ngẫu nhiên từng page view.
- Phân bổ 1:1 vào Control và Treatment; phân tích theo **intention-to-treat (ITT)** từ nhánh được gán ban đầu.
- Mỗi nhánh có **2.000 người dùng**, được phân bổ không muộn hơn **10/11/2026** để đủ 30 ngày theo dõi tại snapshot.
- Kết quả chính: có hoàn thành sự kiện activation đã định nghĩa trong vòng **30 ngày kể từ lúc đăng ký**.
- Guardrail: có ít nhất một ticket hỗ trợ trong **7 ngày đầu**.
- Snapshot minh họa: **10/12/2026 08:00+07**; outcome, assignment và ticket đã đủ độ trưởng thành.
- Một `user_id` chỉ xuất hiện một lần trong bảng phân tích; event tracking và randomization được giả định đạt QA.

**Câu hỏi quyết định:** có nên triển khai checklist cho nhóm người dùng mới tương tự mẫu thử nghiệm theo từng giai đoạn, và điều kiện nào sẽ buộc phải dừng, giới hạn hoặc đánh giá lại?

## 5. Bảng kết quả thử nghiệm

| Chỉ số | Control | Treatment | Chênh lệch Treatment − Control |
| --- | ---: | ---: | ---: |
| **Người dùng được phân bổ** | **2.000** | **2.000** | — |
| **Kích hoạt trong 30 ngày** | **600** | **720** | **+120** |
| **Activation rate** | **30,0%** | **36,0%** | **+6,0 điểm phần trăm** |
| **Người dùng có ít nhất một ticket trong 7 ngày** | **160** | **180** | **+20** |
| **Support-contact rate** | **8,0%** | **9,0%** | **+1,0 điểm phần trăm** |

Chỉ số chính:

\[
\hat\Delta_{\mathrm{activation}}
=\frac{720}{2000}-\frac{600}{2000}
=0{,}36-0{,}30=\boxed{+6{,}0\text{ pp}}.
\]

Thay đổi tương đối so với Control:

\[
\frac{0{,}36-0{,}30}{0{,}30}
=\boxed{+20\%}.
\]

**+6 điểm phần trăm** và **+20% tương đối** là hai cách diễn tả khác nhau. Trong 2.000 người được Treatment, chênh lệch quan sát tương đương **120 người kích hoạt thêm so với mức kỳ vọng nếu họ có cùng tỷ lệ với Control**; đây là ước lượng chênh lệch giữa hai nhóm theo thiết kế, không phải 120 cá nhân cụ thể được xác định là “được checklist cứu”.

## 6. Khoảng tin cậy: mức độ bất định của hiệu quả chính

Để minh họa, dùng xấp xỉ Wald cho chênh hai tỷ lệ độc lập:

\[
SE(\hat p_T-\hat p_C)=
\sqrt{\frac{\hat p_T(1-\hat p_T)}{n_T}
+\frac{\hat p_C(1-\hat p_C)}{n_C}}.
\]

Với \(p_T=0{,}36,\ p_C=0{,}30,\ n_T=n_C=2000\):

\[
SE=\sqrt{\frac{0{,}36(0{,}64)}{2000}
+\frac{0{,}30(0{,}70)}{2000}}
\approx0{,}01484.
\]

Khoảng 95% xấp xỉ:

\[
0{,}06\pm1{,}96(0{,}01484)
\approx\boxed{[0{,}0309;\ 0{,}0891]}.
\]

Diễn giải: dữ liệu tương thích với lift khoảng **+3,09 đến +8,91 điểm phần trăm** theo phương pháp xấp xỉ và giả định độc lập của fixture. Đây **không phải cam kết** rằng rollout sau này chắc chắn đạt ít nhất +3,09 pp. Hiệu quả có thể thay đổi theo thời gian, đối tượng, triển khai và hành vi.

Trong production, chọn phương pháp CI phù hợp với thiết kế, phân tầng randomization, cluster theo tài khoản/nhóm, mất theo dõi và kế hoạch phân tích. Không chọn cách tính sau khi xem kết quả chỉ để khoảng tin cậy đẹp hơn.

## 7. Guardrail hỗ trợ: lợi ích đi cùng chi phí vận hành

Tỷ lệ có ticket hỗ trợ:

\[
\hat\Delta_{\mathrm{support}}
=\frac{180}{2000}-\frac{160}{2000}
=\boxed{+1{,}0\text{ pp}}.
\]

Xấp xỉ sai số chuẩn:

\[
SE=\sqrt{\frac{0{,}09(0{,}91)}{2000}
+\frac{0{,}08(0{,}92)}{2000}}
\approx0{,}00882.
\]

Khoảng 95% xấp xỉ:

\[
0{,}01\pm1{,}96(0{,}00882)
\approx\boxed{[-0{,}73;\ +2{,}73]\text{ pp}}.
\]

Giả sử trước thử nghiệm, Product và Operations đã thống nhất **mức tăng tối đa +3 điểm phần trăm** cho guardrail này. Cận trên 2,73 pp trong fixture nằm dưới ngưỡng +3 pp, nhưng khoảng vẫn bao gồm 0 và các mức tăng hỗ trợ khác nhau. Không được diễn giải thành “checklist không làm tăng ticket”; chỉ có thể nói **chưa thấy bằng chứng vượt ngưỡng +3 pp trong dữ liệu và phương pháp minh họa này**.

Ngưỡng +3 pp là **giả định chính sách của case study**, không phải tiêu chuẩn chung. Doanh nghiệp phải đặt guardrail theo năng lực, mức độ nghiêm trọng, SLA, chi phí và khẩu vị rủi ro của mình.

## 8. Quy đổi kinh tế: luôn ghi rõ các giả định

Giả sử:

- Mỗi activation tăng thêm tạo **150.000 VND đóng góp biên trong 90 ngày**.
- Checklist có chi phí triển khai biến đổi **1.500 VND/người dùng Treatment**.
- Chi phí thiết lập cho cohort minh họa là **1.000.000 VND**.
- Treatment có thêm **20 người dùng có ít nhất một ticket** so với Control; chi phí hỗ trợ tăng thêm giả định **30.000 VND cho mỗi người dùng có ticket**.

Đây là các giả định để thực hành, không phải số đã được Finance xác minh.

Giá trị theo ước lượng điểm:

\[
120\times150000=\boxed{18.000.000\text{ VND}}.
\]

Chi phí:

\[
1.000.000+2000(1500)+20(30000)
=\boxed{4.600.000\text{ VND}}.
\]

Giá trị ròng minh họa:

\[
18.000.000-4.600.000
=\boxed{13.400.000\text{ VND}}.
\]

Nếu dùng cận dưới lift 95% khoảng **3,09 pp**, số activation tăng thêm tương đương \(2000\times0{,}0309\approx61{,}8\); giá trị khoảng **9,27 triệu VND**, và giá trị ròng sau cùng chi phí minh họa khoảng **4,67 triệu VND**. Đây là **kịch bản thận trọng theo cận CI**, không phải một bảo đảm tài chính.

## 9. Khuyến nghị ban đầu có phạm vi và thời hạn

Với các dữ kiện giả định, một khuyến nghị phù hợp là:

> **Triển khai checklist onboarding theo giai đoạn** cho người dùng mới đủ điều kiện có quy trình, thị trường và kênh tương tự thử nghiệm. Bắt đầu ở **10% lưu lượng đủ điều kiện**, đánh giá sau ít nhất hai cohort đã trưởng thành đủ 30 ngày. Chỉ tăng lên 25% rồi mở rộng hơn nếu lift activation vẫn dương theo tiêu chí đã duyệt, guardrail ticket không vượt +3 pp, giá trị ròng theo chi phí hiện tại còn dương và không có vấn đề chất lượng/quyền riêng tư. Giữ nhóm đối chứng hoặc phương án so sánh hợp lệ trong thời gian rollout để kiểm tra hiệu quả có duy trì hay không.

Khuyến nghị này **không áp dụng tự động** cho khách cũ, tài khoản doanh nghiệp, thị trường chưa thử nghiệm, ứng dụng khác hoặc quy trình có bước xác minh khác. Bản thân dữ liệu thử nghiệm chỉ hỗ trợ quyết định trong **phạm vi đã thử và các giả định được ghi lại**.

## 10. Phạm vi áp dụng: ai nằm trong và ngoài quyết định?

| Thuộc tính | Phạm vi được hỗ trợ bởi fixture | Ngoài phạm vi — cần bằng chứng mới |
| --- | --- | --- |
| **Đối tượng** | Người dùng mới đủ điều kiện, được phân ngẫu nhiên ở cấp tài khoản. | Người dùng cũ, tài khoản có lịch sử khác, tài khoản dùng chung. |
| **Hành trình** | Checklist onboarding phiên bản đã thử nghiệm. | Luồng onboarding khác, checklist thay đổi lớn. |
| **Kết quả** | Activation theo định nghĩa 30 ngày đã khóa. | Activation theo metric mới hoặc 7/60/90 ngày. |
| **Guardrail** | Có ticket hỗ trợ trong 7 ngày. | Chi phí hỗ trợ toàn vòng đời, khiếu nại nghiêm trọng, retention dài hạn. |
| **Thời gian** | Các cohort đã trưởng thành tại snapshot. | Mùa cao điểm, thị trường mới, thời gian sau khi có thay đổi lớn. |
| **Địa lý/kênh** | Các vùng/kênh có mặt và được kiểm soát trong mẫu. | Quốc gia, ngôn ngữ, nguồn traffic chưa đại diện. |
| **Vận hành** | Năng lực hỗ trợ và hệ thống hiện tại theo giả định. | Khi tải hỗ trợ, nhân sự hoặc SLA thay đổi đáng kể. |

Phạm vi hẹp không phải điểm yếu. Nó giúp người ra quyết định biết **kết quả nào có thể chuyển giao** và kết quả nào cần thử nghiệm hoặc thẩm định lại.

## 11. Assumption register: những điều phải còn đúng

| ID | Giả định | Vì sao quan trọng | Cách xác minh |
| --- | --- | --- | --- |
| **A1** | Randomization và assignment được thực hiện đúng ở cấp tài khoản. | Nếu nhóm bị lệch, chênh lệch có thể do khác biệt nền. | Kiểm tra assignment uniqueness, sample ratio mismatch, cân bằng baseline. |
| **A2** | Activation 30 ngày có cùng định nghĩa ở hai nhóm và sau rollout. | Metric đổi sẽ làm kết quả không còn so sánh được. | Metric version, event schema, QA và replay test. |
| **A3** | Tất cả người dùng có đủ 30 ngày theo dõi. | Censoring làm tỷ lệ của cohort mới bị thấp giả. | Cohort maturity, cutoff và late-event watermark. |
| **A4** | Ticket hỗ trợ 7 ngày được ghi nhận đầy đủ. | Guardrail thiếu ticket có thể che tác động xấu. | Reconciliation với hệ thống support, ingestion lag. |
| **A5** | Đối tượng rollout tương tự mẫu thử nghiệm. | Hiệu quả có thể không chuyển giao khi population đổi. | So sánh channel, device, region, account type và baseline. |
| **A6** | Checklist được hiển thị và sử dụng theo thiết kế. | Non-compliance có thể làm hiệu quả triển khai khác thử nghiệm. | Exposure, version, completion và lỗi hiển thị. |
| **A7** | Giá trị 150.000 VND/activation và chi phí 1.500 VND/user là hợp lý. | Kinh tế thay đổi có thể đảo quyết định dù uplift còn dương. | Finance-approved margin, cost ledger, support cost. |
| **A8** | Chi phí setup và xử lý ticket không tăng ngoài mô hình. | Tải vận hành tăng có thể làm net value âm. | Staffing, SLA, ticket severity và cost per case. |
| **A9** | Không có can thiệp đồng thời khác làm nhiễu kết quả. | Attribution sai có thể gán tác động cho checklist. | Release calendar, campaign logs, experiment registry. |
| **A10** | Không có tác hại nghiêm trọng về bảo mật, quyền riêng tư hoặc tiếp cận. | Một lợi ích trung bình không bù được vi phạm bắt buộc. | Security/privacy review, incident monitoring, accessibility tests. |

Giả định phải có **owner và ngày kiểm tra**, không chỉ là một đoạn văn trong phụ lục. Nếu không xác minh được A1–A4, **không dùng số uplift để quyết định mở rộng**.

## 12. Điều kiện khiến khuyến nghị không còn phù hợp

Một recommendation cần nêu rõ điều kiện làm nó mất hiệu lực. Ví dụ:

| Điều kiện thay đổi | Dấu hiệu/trigger minh họa | Hệ quả đối với khuyến nghị |
| --- | --- | --- |
| **Hiệu quả không lặp lại** | Cohort đủ maturity mới cho lift gần 0 hoặc khoảng tin cậy không còn loại trừ mức không hiệu quả. | Giữ/giảm rollout; thử nghiệm lại trước khi mở rộng. |
| **Guardrail hỗ trợ vượt ngưỡng** | Support-contact delta vượt **+3 pp** theo quy tắc đã duyệt, hoặc sự cố nghiêm trọng xuất hiện. | Tạm dừng mở rộng; điều tra tải và trải nghiệm. |
| **Population drift** | Mix kênh/thiết bị/vùng lệch khỏi mẫu thử nghiệm quá **15 pp** ở chiều trọng yếu. | Không ngoại suy tự động; phân tích subgroup hoặc thử nghiệm mới. |
| **Định nghĩa metric đổi** | Event activation, attribution, cửa sổ 30 ngày hoặc eligibility thay đổi. | Đánh dấu recommendation cũ hết hiệu lực cho metric mới; tái đo. |
| **Dữ liệu không còn đáng tin** | Event completeness dưới **98%**, sample ratio mismatch hoặc outcome chưa trưởng thành. | QUALITY HOLD; không diễn giải trend cho tới khi sửa nguồn. |
| **Kinh tế đảo chiều** | Contribution/activation thấp hơn ngưỡng hòa vốn, chi phí checklist/support tăng. | Tính lại net value; thu hẹp hoặc dừng. |
| **Năng lực vận hành suy giảm** | SLA hỗ trợ, thời gian chờ hoặc backlog vượt giới hạn. | Giới hạn rollout theo capacity; ưu tiên xử lý backlog. |
| **Tác hại hoặc vi phạm bắt buộc** | Privacy/security incident, accessibility barrier nghiêm trọng, hành vi gây hại. | Dừng ngay phần liên quan; kích hoạt quy trình incident. |
| **Bối cảnh thay đổi** | Thị trường, chính sách, sản phẩm hoặc seasonality khác đáng kể. | Đánh giá lại tính chuyển giao và thời hạn hiệu lực. |
| **Can thiệp thay thế** | Onboarding, pricing, acquisition hoặc support workflow thay đổi đồng thời. | Không coi kết quả cũ là bằng chứng riêng cho checklist mới. |

Các ngưỡng **15 pp, 98%, +3 pp** là ngưỡng giả định của case study để minh họa cách đặt trigger. Trong triển khai thật, cần chốt trước với owner, dựa trên rủi ro và khả năng đo lường; không áp dụng máy móc cho mọi sản phẩm.

## 13. Phân loại trigger: dừng, giữ, xem lại hay tiếp tục?

| Trạng thái | Khi nào dùng | Hành động |
| --- | --- | --- |
| **STOP** | Sự cố an toàn, bảo mật, quyền riêng tư hoặc vi phạm bắt buộc. | Dừng can thiệp liên quan, bảo toàn log, báo incident owner. |
| **PAUSE / QUALITY HOLD** | Tracking sai, sample ratio mismatch, cohort chưa đủ 30 ngày, dữ liệu dưới completeness threshold. | Không tăng rollout; sửa nguồn và tái tạo snapshot. |
| **REVIEW** | Hiệu quả suy giảm, guardrail gần ngưỡng, population drift, chi phí tăng. | Giữ mức hiện tại hoặc giới hạn rollout; phân tích lại. |
| **CONTINUE STAGED** | Metric và nguồn hợp lệ, hiệu quả dương, guardrails đạt, kinh tế còn dương. | Tăng theo nấc đã duyệt, giữ giám sát và so sánh. |
| **RETIRED** | Bằng chứng mới cho thấy lợi ích không còn, hoặc sản phẩm/chính sách đã thay thế. | Đóng recommendation version, ghi lý do và phương án thay thế. |

Không phải mọi cảnh báo đều đòi **dừng ngay**. Phân biệt lỗi đo lường, rủi ro nghiêm trọng và biến động ngẫu nhiên để tránh phản ứng quá mức. Ngược lại, không trì hoãn dừng một vấn đề an toàn chỉ vì KPI trung bình vẫn đẹp.

## 14. Ngưỡng thống kê và ngưỡng kinh doanh không giống nhau

**Ngưỡng thống kê** mô tả mức tương thích của dữ liệu với giả thuyết hoặc độ bất định của ước lượng. **Ngưỡng kinh doanh** mô tả mức tác động mà tổ chức chấp nhận hoặc không chấp nhận.

Trong fixture:

- CI 95% của activation lift xấp xỉ **[+3,09; +8,91] pp**.
- CI 95% của support-contact delta xấp xỉ **[−0,73; +2,73] pp**.
- Guardrail kinh doanh được giả định là **không vượt +3 pp**.

Không đồng nhất “\(p<0,05\)” với “đủ an toàn để mở rộng”. Một kết quả có ý nghĩa thống kê vẫn có thể không đáng tiền, vi phạm SLA hoặc không chuyển giao sang đối tượng khác. Một kết quả chưa có ý nghĩa thống kê cũng không tự chứng minh hiệu ứng bằng 0; có thể thiếu dữ liệu.

## 15. Ngưỡng phải đặt trước và quy tắc xem nhiều lần

Nếu nhóm nhìn dashboard mỗi ngày rồi dừng đúng ngày có CI thuận lợi, xác suất kết luận dương giả tăng. Trước khi thử nghiệm/rollout, ghi:

1. **Primary metric:** activation 30 ngày.
2. **Guardrails:** support contact 7 ngày, sự cố nghiêm trọng và SLA.
3. **Population và unit:** tài khoản/người dùng đủ điều kiện, randomize cấp user.
4. **Follow-up window:** 30 ngày và 7 ngày, cùng điều kiện maturity.
5. **Minimum relevant effect:** mức lift tối thiểu có ý nghĩa kinh doanh (ví dụ **+2 pp**, giả định đã được owner phê duyệt).
6. **Non-inferiority margin:** support-contact delta tối đa **+3 pp** trong ví dụ.
7. **Sample size/stopping rule:** xác định trước hoặc dùng sequential method đã thiết kế.
8. **Subgroup analysis:** chỉ các nhóm đã định trước mới được dùng làm căn cứ rollout.
9. **Handling missingness:** mất theo dõi, identity unresolved và late events.
10. **Review schedule:** khi nào mở khóa kết quả và ai ký quyết định.

Ngưỡng +2 pp ở đây là **minimum practically important effect** giả định, khác với ngưỡng CI không chứa 0. Không chọn ngưỡng sau khi thấy uplift 6 pp.

## 16. Khi nào một khuyến nghị cần đánh giá lại vì dữ liệu đổi?

Những thay đổi sau có thể làm kết quả cũ không còn so sánh được:

- **Schema/event đổi:** activation event chuyển từ `first_project_created` sang `first_value_reached`.
- **Tracking coverage đổi:** app version mới làm mất event ở một nền tảng.
- **Identity stitching đổi:** một tài khoản trước đây được tính thành hai user hoặc ngược lại.
- **Cửa sổ conversion đổi:** 30 ngày thành 14 hoặc 60 ngày.
- **Maturity đổi:** một cohort chưa đủ 30 ngày nhưng được gắn `not activated`.
- **Refund/cost/benefit cập nhật:** contribution per activation được Finance hiệu chỉnh.
- **Sample definition đổi:** bỏ tài khoản test ở một nhánh nhưng quên bỏ ở nhánh kia.
- **Attribution đổi:** một conversion được gắn cho checklist thay vì campaign khác.

Khi định nghĩa metric thay đổi, không chỉ thêm ghi chú “data updated”. Cần **version hóa metric**, tính lại baseline nếu có thể, lưu kết quả cũ và nói rõ recommendation nào còn áp dụng.

## 17. Population drift: bằng chứng có chuyển sang nhóm mới không?

Thử nghiệm được randomize tốt trong nhóm người dùng mới đủ điều kiện không có nghĩa hiệu quả sẽ giống ở:

- Khách doanh nghiệp có nhiều người dùng chung một tài khoản.
- Người dùng đến từ referral thay vì paid acquisition.
- Thị trường khác ngôn ngữ, chính sách hoặc thiết bị.
- Người dùng có nhu cầu thiết lập phức tạp hơn.
- Khách quay lại đã có kinh nghiệm dùng sản phẩm.

So sánh phân phối của các biến **được đo trước can thiệp**: channel, device, region, account type, acquisition cohort, baseline activity. Có thể dùng chênh tỷ trọng, standardized mean difference hoặc population stability index; chọn metric drift phù hợp và ngưỡng đã thống nhất.

Ví dụ, nếu mẫu thử nghiệm có **35% paid acquisition**, còn population rollout có **58%**, chênh **23 pp** vượt trigger drift giả định **15 pp**. Khuyến nghị triển khai đại trà **không tự động được ngoại suy**; hãy xem hiệu quả theo channel đã định trước hoặc chạy thử nghiệm/holdout mới trong population hiện tại.

Không dùng các biến phát sinh **sau khi treatment bắt đầu** làm tiêu chí chọn nhóm chính mà không có kế hoạch phân tích phù hợp. Ví dụ “người đã hoàn thành 3 bước checklist” là một nhóm hậu can thiệp; so sánh họ với người chưa hoàn thành có thể tạo selection bias.

## 18. Kinh tế thay đổi: uplift dương chưa đủ để quyết định

Một khuyến nghị có thể không còn phù hợp nếu:

- Contribution thực trên một activation thấp hơn giả định 150.000 VND.
- Chi phí triển khai mỗi user tăng vì hỗ trợ nhiều ngôn ngữ hoặc hệ thống cũ.
- Ticket có severity cao hơn, tốn thời gian xử lý hơn.
- Checklist làm giảm một metric dài hạn như retention hoặc paid conversion.
- Một can thiệp rẻ hơn đạt hiệu quả tương đương.
- Giá trị activation thay đổi vì mô hình định giá hoặc biên lợi nhuận đổi.

Phải tính lại **incremental value trừ incremental cost**, cùng kỳ và cùng đơn vị. Không lấy tổng revenue của Treatment trừ Control nếu hai nhóm có số người hoặc exposure khác nhau; dùng ước lượng theo đơn vị ngẫu nhiên hóa và cách phân tích đã định.

## 19. Ngưỡng hòa vốn của case study

Chi phí minh họa cho 2.000 user Treatment là **4,6 triệu VND**. Theo cận dưới lift 95% khoảng **3,0915 pp**, số activation tăng thêm xấp xỉ **61,83**. Contribution tối thiểu trên mỗi activation để hòa vốn theo kịch bản cận dưới:

\[
\frac{4.600.000}{61{,}83}
\approx\boxed{74.400\text{ VND/activation}}.
\]

Nếu Finance xác minh contribution giảm từ **150.000 xuống 60.000 VND**, giá trị theo cận dưới chỉ khoảng \(61,83\times60.000=3,71\) triệu, thấp hơn chi phí **4,6 triệu**. Khi đó khuyến nghị rollout theo mô hình kinh tế cũ **không còn phù hợp**, dù lift activation vẫn dương.

Ngưỡng hòa vốn này chỉ đúng với **quy mô 2.000 người**, cấu trúc chi phí và cách tính support của ví dụ. Khi rollout lớn hơn, fixed cost được phân bổ khác, marginal cost có thể tăng theo tải và hiệu quả có thể bão hòa.

## 20. Công suất vận hành: một KPI tốt có thể tạo ra hàng đợi xấu

Checklist có thể tăng activation đồng thời tạo thêm câu hỏi cho support. Cần theo dõi:

- **Ticket rate** trên số user được phân bổ/đã kích hoạt.
- **Ticket severity** và loại vấn đề phát sinh.
- **First response time**, resolution time và backlog.
- **SLA breach rate** và tải nhân sự theo ca.
- **Escalation** sang engineering/security.
- Tỷ lệ ticket lặp lại sau khi người dùng đã đọc checklist.

Trong fixture, số người dùng có ít nhất một ticket tăng **20 trên 2.000 user**, tương đương **+1 pp**; chi phí thêm giả định **600.000 VND**. Nếu ticket severity tăng gấp đôi, chi phí hỗ trợ trên mỗi người dùng có ticket **không còn là 30.000 VND**; phải tính lại kinh tế và ngưỡng hỗ trợ. Nếu support capacity không thể đáp ứng, triển khai 10% hoặc giảm tốc rollout có thể phù hợp hơn full release.

## 21. Bối cảnh bên ngoài và thay đổi sản phẩm

Khuyến nghị có thể mất hiệu lực khi có thay đổi ngoài thử nghiệm:

| Thay đổi | Vì sao quan trọng | Việc cần làm |
| --- | --- | --- |
| **Mùa cao điểm/khuyến mại** | Động cơ sử dụng và nguồn traffic có thể khác. | So sánh cùng kỳ, thử nghiệm trong bối cảnh mới hoặc giữ holdout. |
| **Giá/gói sản phẩm thay đổi** | Giá trị của activation và ý định mua đổi. | Tính lại contribution và eligibility. |
| **Luồng đăng ký đổi** | Checklist có thể không còn ở đúng bước hoặc bị trùng hướng dẫn. | Kiểm tra lại exposure, version và funnel. |
| **Hệ thống support thay đổi** | Ticket rate và khả năng xử lý không còn cùng định nghĩa. | Đối soát kênh support, severity, SLA. |
| **Chính sách/pháp lý đổi** | Cách thu thập/hiển thị thông tin có thể không còn được phép. | Legal/privacy review trước khi tiếp tục. |
| **Đối thủ hoặc thị trường đổi** | Hành vi và baseline có thể dịch chuyển. | Đánh giá lại transportability, không ngoại suy máy móc. |

Không phải mọi thay đổi đều làm recommendation sai ngay. Hãy đánh giá **mức độ liên quan đến cơ chế tác động**: thay đổi nào tác động vào đối tượng, can thiệp, metric, chi phí hoặc guardrail thì cần tái thẩm định.

## 22. Chất lượng dữ liệu: khi nào phải dừng diễn giải?

Các trigger chất lượng quan trọng:

- **Event completeness** thấp hơn ngưỡng đã thống nhất (ví dụ **98%** trong case study).
- `assignment_id` không duy nhất theo user hoặc một user xuất hiện ở cả hai arm.
- **Sample ratio mismatch (SRM)**: tỷ lệ phân bổ thực tế khác đáng kể tỷ lệ thiết kế; dùng kiểm định SRM được xác định trước, ví dụ cảnh báo nếu \(p<0{,}001\).
- Outcome 30 ngày chưa trưởng thành nhưng được gán `0`.
- Ticket 7 ngày đến muộn hoặc thiếu kênh hỗ trợ quan trọng.
- Event schema/metric version khác nhau giữa Control và Treatment.
- Có sự kiện bot, test account hoặc internal user không được loại giống nhau ở hai nhánh.
- Join fanout làm một user thành nhiều dòng hoặc một activation được đếm nhiều lần.

Khi nguồn không đạt, trạng thái đúng là **QUALITY HOLD / DATA INCOMPLETE**, không phải “tác động bằng 0”. Không xóa những dòng lỗi để tỷ lệ đẹp hơn rồi vẫn gọi đó là phân tích ITT của toàn bộ nhóm được phân bổ.

## 23. Độ trung thành triển khai: thử nghiệm và rollout có giống nhau?

Trong thử nghiệm, checklist có thể xuất hiện đúng thời điểm, đúng nội dung, không lỗi. Khi rollout, một phần người dùng có thể:

- Không nhìn thấy checklist vì app version cũ.
- Nhìn thấy nhưng không tải được nội dung.
- Bỏ qua vì bước onboarding khác.
- Nhận hướng dẫn trùng từ nhân viên hỗ trợ.
- Dùng tài khoản chia sẻ khiến assignment/exposure bị trộn.

Đo **assignment, exposure, render success, completion và version** riêng biệt. Kết quả chính nên vẫn báo theo **ITT** (theo phân bổ) để giữ lợi ích của randomization; phân tích “chỉ người đã xem checklist” là phân tích phụ vì exposure có thể liên quan đến hành vi.

Ví dụ, giả định rollout cần **ít nhất 85%** người được phân vào Treatment thực sự thấy đúng phiên bản checklist. Nếu fidelity thấp hơn, **giữ rollout ở nấc hiện tại và sửa triển khai** trước khi kết luận can thiệp không hiệu quả. Ngưỡng 85% là điều kiện vận hành minh họa, không thay thế outcome ITT.

## 24. Tác hại, công bằng, quyền riêng tư và khả năng tiếp cận

Một khuyến nghị tăng activation vẫn có thể không chấp nhận được nếu:

- Checklist yêu cầu thu thập thông tin không cần thiết.
- Nội dung vô tình tiết lộ dữ liệu của người dùng khác.
- Người dùng dùng screen reader hoặc ngôn ngữ khác không thể hoàn thành.
- Hướng dẫn tạo hành vi gây hiểu nhầm, ép cấp quyền hoặc khiến người dùng bỏ qua cảnh báo bảo mật.
- Nhóm người dùng có nhu cầu hỗ trợ đặc biệt chịu tác động bất lợi.
- Có sự cố nghiêm trọng dù tỷ lệ trung bình toàn bộ vẫn tốt.

**Guardrail bắt buộc không thể được bù bằng giá trị tiền**. Khi có privacy/security incident nghiêm trọng hoặc rào cản accessibility vi phạm yêu cầu bắt buộc, dừng phần can thiệp liên quan và kích hoạt quy trình phụ trách. Không chờ đủ cỡ mẫu hoặc hết kỳ đo.

## 25. Hiệu quả có thể suy giảm theo thời gian

Một checklist mới có thể tạo **novelty effect**: người dùng chú ý nhiều lúc đầu rồi bỏ qua. Hoặc hiệu quả chỉ tồn tại khi đội support nhắc người dùng. Vì vậy:

- Theo dõi các cohort đã đủ **7 ngày** cho support và **30 ngày** cho activation.
- Tách **cohort theo thời điểm được rollout**, không so một cohort mới chưa đủ maturity với cohort cũ đã đủ 30 ngày.
- Giữ cùng định nghĩa activation và follow-up window.
- So sánh effect theo thời gian với một holdout/đối chứng hợp lệ nếu có thể.
- Xem xét **retention, repeat usage và quality** sau activation để phát hiện chuyển đổi sớm nhưng không tạo giá trị lâu dài.
- Rà soát sau hai cohort trưởng thành đầu tiên và tối đa **90 ngày** sau quyết định rollout, hoặc sớm hơn khi trigger xảy ra.

Nếu activation 30 ngày vẫn tăng nhưng retention 90 ngày giảm, khuyến nghị tối ưu activation có thể **không còn phục vụ mục tiêu kinh doanh dài hạn**. Cần xác định KPI cuối cùng trước khi mở rộng, không thay KPI giữa chừng để giữ kết luận tích cực.

## 26. Bằng chứng ngẫu nhiên và bằng chứng quan sát

Tình huống checklist là **thử nghiệm ngẫu nhiên giả định**. Nếu assignment đúng, đo lường nhất quán, mất theo dõi được xử lý và không có can thiệp chéo đáng kể, chênh lệch ITT có cơ sở diễn giải nhân quả trong phạm vi mẫu thử.

Nếu chỉ có dữ liệu quan sát, chẳng hạn người tự chọn xem checklist có activation cao hơn người không xem, không thể tự kết luận checklist gây ra khác biệt. Người chủ động đọc hướng dẫn có thể vốn đã có động lực cao hơn. Cần:

- Xác định confounders và selection mechanism.
- Đối chiếu baseline và overlap.
- Chọn phương pháp phù hợp (matching/weighting, regression, DiD, interrupted time series...) với giả định nêu rõ.
- Kiểm tra pre-trends, negative controls hoặc sensitivity analysis khi thích hợp.
- Hạ mức khẳng định trong memo nếu không thể nhận dạng tác động.

**Không dùng cùng ngôn ngữ “tăng do can thiệp”** cho cả thử nghiệm randomize và tương quan quan sát. Khuyến nghị dựa trên quan sát nên nói “liên quan đến”, “được quan sát cùng” hoặc “cần thử nghiệm để xác minh”.

## 27. Nhiều chỉ số và lựa chọn kết quả sau khi xem dữ liệu

Nếu đo 30 chỉ số rồi chỉ kể chỉ số tăng lớn nhất, khả năng tìm được kết quả có vẻ tích cực do ngẫu nhiên tăng lên. Để recommendation đáng tin:

1. Đăng ký **một primary outcome** hoặc hierarchy rõ trước khi xem kết quả.
2. Định nghĩa guardrails và ngưỡng không thua kém trước.
3. Nêu rõ subgroup nào là confirmatory và subgroup nào exploratory.
4. Điều chỉnh multiple testing nếu có nhiều giả thuyết xác nhận.
5. Báo cả outcome xấu, missingness, adverse events và các kết quả không có ý nghĩa.
6. Không thay cửa sổ 30 ngày thành 14 ngày chỉ vì 14 ngày đang cho uplift cao hơn.

Nếu phát hiện một subgroup mới có uplift mạnh sau khi đã thử nhiều lát cắt, đó là **giả thuyết để thử nghiệm tiếp**, không phải cơ sở duy nhất để triển khai cho subgroup đó.

## 28. Sensitivity analysis: điều gì làm kết luận kinh tế đảo chiều?

Với case study, giá trị ròng:

\[
\mathrm{NetValue}=
\Delta A\times V_A-C_{\mathrm{setup}}
-N_T C_{\mathrm{delivery}}-\Delta U_S C_S.
\]

Trong đó \(\Delta A\) là activation tăng thêm, \(V_A\) là contribution mỗi activation, \(N_T\) là số người Treatment, \(\Delta U_S\) là số người dùng tăng thêm có **ít nhất một ticket** trong 7 ngày, còn \(C_S\) là chi phí hỗ trợ tăng thêm trên mỗi người dùng như vậy. Case study giả định **mỗi người dùng được tính một lần**, dù họ có thể mở nhiều ticket trong thực tế. Các đại lượng phải dùng **cùng khoảng thời gian và cùng đơn vị tiền**.

| Kịch bản | Activation tăng thêm | Giá trị/activation | Tổng chi phí | Net value minh họa |
| --- | ---: | ---: | ---: | ---: |
| **Point estimate** | **120** | **150.000 VND** | **4,6 triệu** | **+13,4 triệu** |
| **Cận dưới CI** | **61,83** | **150.000 VND** | **4,6 triệu** | **+4,67 triệu** |
| **Contribution giảm** | **61,83** | **60.000 VND** | **4,6 triệu** | **−0,89 triệu** |
| **Chi phí delivery tăng** | **61,83** | **150.000 VND** | **8,0 triệu** | **+1,27 triệu** |
| **Lift chỉ còn 1 pp** | **20** | **150.000 VND** | **4,6 triệu** | **−1,6 triệu** |

Kịch bản là công cụ hiểu **độ nhạy**, không phải xác suất dự báo nếu chưa có phân phối đầu vào. Khi kết luận đổi dấu dưới giả định hợp lý, khuyến nghị cần **thu hẹp, đàm phán chi phí, thử nghiệm thêm hoặc không triển khai**.

## 29. Decision boundary: đặt điều kiện cụ thể trước khi hành động

Một quy tắc minh họa có thể là:

\[
\begin{aligned}
&\text{Activation lift: lower 95\% CI}>+2\text{ pp};\\
&\text{Support delta: upper 95\% CI}<+3\text{ pp};\\
&\text{Conservative net value}>0;\\
&\text{Data completeness}\ge98\%;\\
&\text{Không có sự cố bắt buộc phải dừng.}
\end{aligned}
\]

Nếu mọi điều kiện đạt, **tiếp tục rollout theo nấc**. Nếu activation lift không đạt nhưng dữ liệu vẫn tốt, không scale; xem xét bổ sung mẫu hoặc thiết kế lại. Nếu guardrail vượt ngưỡng hoặc xảy ra incident nghiêm trọng, dừng/giới hạn theo severity. Nếu data quality không đạt, **không ra kết luận** cho tới khi tái tạo dữ liệu hợp lệ.

Ngưỡng lift +2 pp, support +3 pp và completeness 98% đều là **điều kiện minh họa được giả định phê duyệt trước**. Tổ chức cần chọn mức phù hợp với lợi ích, rủi ro, chi phí và độ nhạy của sản phẩm.

## 30. Kế hoạch rollout có điểm kiểm tra

| Giai đoạn | Phạm vi minh họa | Điều kiện đi tiếp |
| --- | --- | --- |
| **Pilot** | Thử nghiệm ngẫu nhiên 50/50, mỗi nhánh 2.000 user. | Data QA, CI primary/guardrail, economics và review chuyên môn đạt. |
| **Canary** | 10% người dùng mới đủ điều kiện. | Event completeness ≥98%, fidelity ≥85%, không incident, ticket guardrail trong ngưỡng. |
| **Expansion 1** | 25% population tương tự thử nghiệm. | Hai cohort đã đủ maturity không cho tín hiệu xấu; net value vẫn dương. |
| **Expansion 2** | 50% hoặc mức đã duyệt. | Capacity support, segment mix và trải nghiệm được xác minh. |
| **Broad rollout** | Phần còn lại trong scope đã kiểm chứng. | Product/Operations/Data/Privacy phê duyệt; giữ cơ chế giám sát và phương án rollback. |

Không tự động tăng tỷ lệ theo lịch nếu dữ liệu chưa trưởng thành. **Thời gian trôi qua không phải bằng chứng** rằng điều kiện đã đạt.

## 31. Quy trình rà soát khuyến nghị theo vòng đời

~~~text
Phân tích + thử nghiệm
        │
        ▼
Khuyến nghị v1: scope / evidence / assumptions / expiry
        │
        ▼
Phê duyệt và rollout có kiểm soát
        │
        ├── Trigger STOP ──► Dừng / incident / bảo toàn dữ liệu
        │
        ├── Trigger HOLD ──► Giữ mức / sửa data hoặc implementation
        │
        ├── Trigger REVIEW ─► Tái phân tích / thử nghiệm lại
        │
        └── Guardrails đạt ─► Tăng nấc / tiếp tục monitoring
                                │
                                ▼
                     Hết hạn / metric đổi / bối cảnh đổi
                                │
                                ▼
                       Khuyến nghị v2 hoặc RETIRED
~~~

Mỗi lần review phải ghi **quyết định, ngày, người tham gia, snapshot, kết quả trigger và thay đổi scope**. Không sửa recommendation cũ để phản ánh dữ liệu mới mà không lưu phiên bản trước.

## 32. Decision log: tối thiểu cần lưu những gì?

| Trường | Nội dung |
| --- | --- |
| `recommendation_id`, `version` | Mã và phiên bản duy nhất. |
| `decision_owner`, `approvers` | Người đề xuất, người chịu trách nhiệm và người phê duyệt. |
| `created_at`, `approved_at`, `expires_at` | Mốc lập, phê duyệt và hết hạn review. |
| `target_population` | Đối tượng, kênh, thị trường, thiết bị và exclusions. |
| `intervention_version` | Checklist/feature/flow đã thử nghiệm. |
| `metric_version`, `snapshot_id`, `data_as_of` | Định nghĩa, nguồn và thời điểm dữ liệu. |
| `evidence_design` | RCT/observational, unit randomization, estimand, CI. |
| `assumptions` | Giả định, owner và trạng thái xác minh. |
| `guardrails`, `thresholds` | Ngưỡng, đơn vị, cửa sổ và hành động khi vi phạm. |
| `economic_model` | Contribution, cost, sensitivity và break-even. |
| `rollout_stages` | Tỷ lệ, thời hạn và điều kiện đi tiếp. |
| `review_triggers` | Data drift, population drift, metric/cost/context changes. |
| `status` | Draft/Approved/Active/Paused/Review/Retired. |
| `change_reason` | Vì sao đổi scope, dừng hoặc thay recommendation. |

Decision log giúp người khác tái hiện **vì sao tổ chức đã chọn hành động tại thời điểm đó**, kể cả khi kết quả tương lai không như mong đợi.

## 33. Ai chịu trách nhiệm khi điều kiện thay đổi?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data analyst** | Theo dõi metric, chất lượng dữ liệu, CI, drift và thông báo khi trigger xảy ra. |
| **Product owner** | Chốt mục tiêu, scope, UX trade-offs và quyết định rollout. |
| **Operations/Support** | Xác minh tải, SLA, severity, năng lực và chi phí hỗ trợ. |
| **Finance** | Xác nhận contribution, chi phí và ngưỡng hòa vốn. |
| **Engineering/Data Engineering** | Bảo đảm instrumentation, assignment, snapshot và khả năng rollback. |
| **Privacy/Security/Legal** | Đánh giá nghĩa vụ, quyền riêng tư, rủi ro và điều kiện dừng bắt buộc. |
| **Decision approver** | Chấp thuận rủi ro còn lại và ký thay đổi phạm vi/phiên bản. |

Analyst có trách nhiệm **báo hiệu**, nhưng không tự ý nới ngưỡng bảo mật hoặc quyết định chấp nhận vi phạm SLA. Owner cũng không nên tự bỏ qua cảnh báo dữ liệu chỉ vì rollout đã được công bố.

## 34. Ngôn ngữ phù hợp với mức bằng chứng

| Bằng chứng | Nên nói | Tránh nói |
| --- | --- | --- |
| RCT đủ QA trong scope | “Thử nghiệm ước lượng ITT tăng 6 pp trong nhóm đủ điều kiện.” | “Checklist chắc chắn tăng 6 pp ở mọi người dùng.” |
| Quan sát tương quan | “Nhóm dùng checklist có tỷ lệ activation cao hơn sau điều chỉnh các biến đã đo.” | “Checklist làm activation tăng.” |
| CI còn rộng | “Ước lượng chưa đủ chính xác để khẳng định vượt ngưỡng tối thiểu.” | “Không có tác động.” |
| Dữ liệu chưa maturity | “Chưa đủ dữ liệu để đánh giá cohort.” | “Người dùng chưa kích hoạt.” |
| Kinh tế theo giả định | “Kịch bản contribution minh họa cho giá trị dương nếu các giả định đúng.” | “Đã tạo ra 13,4 triệu lợi nhuận.” |
| Population drift | “Kết quả hiện chưa được xác nhận cho population mới.” | “Hiệu quả không đổi khi mở rộng.” |

Ngôn ngữ thận trọng không làm khuyến nghị yếu đi. Nó giúp người ra quyết định hiểu **đâu là điều đã biết, đâu là điều đang giả định và đâu là điều cần kiểm tra tiếp**.

## 35. SQL: tổng hợp kết quả thử nghiệm ở đúng đơn vị ngẫu nhiên hóa

Giả sử bảng `onboarding_experiment_user_snapshot` có **một dòng cho mỗi user được phân bổ**, gồm `experiment_id`, `snapshot_id`, `user_id`, `variant`, `eligible`, `activation_30d`, `support_ticket_7d`, `followup_30d_complete`, `followup_7d_complete`. Các cột outcome là Boolean; `NULL` biểu thị chưa có dữ liệu hoặc chưa trưởng thành, **không tự là False**.

~~~sql
-- PostgreSQL: ITT summary at the randomized user grain.
WITH scoped AS (
    SELECT *
    FROM onboarding_experiment_user_snapshot
    WHERE experiment_id = 'ONB_CHECKLIST_2026_11'
      AND snapshot_id = 'onb_asof_20261210_0800'
      AND eligible = TRUE
),
grain_check AS (
    SELECT
        variant,
        COUNT(*) AS n_rows,
        COUNT(DISTINCT user_id) AS n_users,
        COUNT(*) FILTER (
            WHERE followup_30d_complete IS NOT TRUE
        ) AS incomplete_30d,
        COUNT(*) FILTER (
            WHERE followup_7d_complete IS NOT TRUE
        ) AS incomplete_7d,
        COUNT(*) FILTER (WHERE activation_30d IS NULL)
            AS missing_activation,
        COUNT(*) FILTER (WHERE support_ticket_7d IS NULL)
            AS missing_support
    FROM scoped
    GROUP BY variant
),
outcomes AS (
    SELECT
        variant,
        COUNT(DISTINCT user_id) AS complete_users,
        COUNT(DISTINCT user_id) FILTER (
            WHERE activation_30d IS TRUE
        ) AS activated_users,
        COUNT(DISTINCT user_id) FILTER (
            WHERE support_ticket_7d IS TRUE
        ) AS users_with_support_ticket
    FROM scoped
    WHERE followup_30d_complete IS TRUE
      AND followup_7d_complete IS TRUE
      AND activation_30d IS NOT NULL
      AND support_ticket_7d IS NOT NULL
    GROUP BY variant
)
SELECT
    o.variant, g.n_users AS assigned_users,
    o.complete_users,
    o.activated_users,
    o.activated_users::numeric
        / NULLIF(o.complete_users, 0) AS activation_rate_complete_case,
    o.users_with_support_ticket,
    o.users_with_support_ticket::numeric
        / NULLIF(o.complete_users, 0) AS support_rate_complete_case,
    g.n_rows, g.n_users,
    g.incomplete_30d, g.incomplete_7d,
    g.missing_activation, g.missing_support
FROM grain_check g
LEFT JOIN outcomes o USING (variant)
ORDER BY g.variant;
~~~

Kết quả fixture mong đợi: Control **2.000 assigned/2.000 complete, 600 activation, 160 có ticket**; Treatment **2.000 assigned/2.000 complete, 720 activation, 180 có ticket**. Query trả tỷ lệ complete-case để QA; chỉ diễn giải là ITT đầy đủ khi `complete_users = assigned_users` ở mỗi nhánh và các outcome đã trưởng thành. Nếu có incomplete/missing, phải báo riêng và dùng quy tắc xử lý missingness đã định trước; **không lấy denominator đã lọc như thể đó là ITT đầy đủ**.

Trong production nên có kiểm tra riêng:

- `COUNT(*) = COUNT(DISTINCT user_id)` ở mỗi arm.
- Một user chỉ có **một assignment** cho experiment.
- Không có user đồng thời ở Control và Treatment.
- Tỷ lệ phân bổ đúng thiết kế hoặc SRM test đạt.
- Outcome window được tính từ mốc assignment/eligibility nhất quán.
- Cả hai arm có cùng snapshot và maturity.

## 36. SQL: tính trigger vận hành và drift trước khi mở rộng

Ví dụ dưới đây giả sử bảng `rollout_cohort_metrics` đã tổng hợp một hàng/cohort matured với các trường `eligible_users`, `activation_lift_lower_95_pp`, `support_delta_upper_95_pp`, `data_completeness`, `implementation_fidelity`, `max_abs_population_mix_delta_pp`, `severe_incident_count`, `net_value_lower_vnd`. Các giá trị pp lưu theo **điểm phần trăm** (ví dụ 3,1 nghĩa là +3,1 pp), không phải tỷ lệ 0,031.

~~~sql
-- PostgreSQL: decision rules are illustrative and must be approved.
SELECT
    cohort_id,
    CASE
      WHEN severe_incident_count > 0
        THEN 'STOP'
      WHEN data_completeness < 0.98
        THEN 'QUALITY_HOLD'
      WHEN implementation_fidelity < 0.85
        THEN 'HOLD_FIX_IMPLEMENTATION'
      WHEN max_abs_population_mix_delta_pp > 15
        THEN 'REVALIDATE_POPULATION'
      WHEN activation_lift_lower_95_pp <= 2
        THEN 'DO_NOT_EXPAND'
      WHEN support_delta_upper_95_pp >= 3
        THEN 'HOLD_GUARDRAIL_REVIEW'
      WHEN net_value_lower_vnd <= 0
        THEN 'REVIEW_ECONOMICS'
      ELSE 'CONTINUE_STAGED'
    END AS recommendation_status
FROM rollout_cohort_metrics
WHERE cohort_matured = TRUE
ORDER BY cohort_end_date DESC;
~~~

Thứ tự `CASE` là **thứ tự ưu tiên trong ví dụ**: incident nghiêm trọng được xử lý trước điều kiện hiệu quả. `max_abs_population_mix_delta_pp` là **độ lệch tuyệt đối lớn nhất trong các chiều đã đăng ký trước**, không phải tổng các chênh lệch; schema thật cần lưu chiều, giá trị gốc và baseline để kiểm tra. Một hàng SQL không tự chứng minh causal effect hoặc xác nhận approver; nó chỉ giúp **phát hiện điều kiện cần con người xem xét**.

## 37. Python: ước lượng chênh lệch, CI và giá trị kinh tế

Ví dụ dùng **NumPy** và **pandas**. Code là minh họa cho fixture, **chưa được chạy trong lúc biên soạn bài**. Dùng Wald CI để người học thấy phép tính; khi phân tích thật phải chọn phương pháp phù hợp với randomization, cluster, missingness và kế hoạch thử nghiệm.

~~~python
import numpy as np
import pandas as pd

arms = pd.DataFrame([
    ("Control", 2000, 600, 160),
    ("Treatment", 2000, 720, 180),
], columns=[
    "variant", "assigned_users",
    "activated_30d", "support_ticket_7d"
]).set_index("variant")

arms["activation_rate"] = (
    arms["activated_30d"] / arms["assigned_users"]
)
arms["support_rate"] = (
    arms["support_ticket_7d"] / arms["assigned_users"]
)

def diff_and_wald_ci(p_t, p_c, n_t, n_c, z=1.96):
    diff = p_t - p_c
    se = np.sqrt(
        p_t * (1 - p_t) / n_t
        + p_c * (1 - p_c) / n_c
    )
    return {
        "difference": diff,
        "se": se,
        "lower": diff - z * se,
        "upper": diff + z * se,
    }

activation = diff_and_wald_ci(
    arms.loc["Treatment", "activation_rate"],
    arms.loc["Control", "activation_rate"],
    int(arms.loc["Treatment", "assigned_users"]),
    int(arms.loc["Control", "assigned_users"]),
)
support = diff_and_wald_ci(
    arms.loc["Treatment", "support_rate"],
    arms.loc["Control", "support_rate"],
    2000, 2000,
)

assert activation["difference"] == 0.06
assert np.isclose(activation["lower"], 0.0309152906)
assert np.isclose(activation["upper"], 0.0890847094)
assert np.isclose(support["difference"], 0.01)
assert np.isclose(support["lower"], -0.0072824882)
assert np.isclose(support["upper"], 0.0272824882)

incremental_activations = (
    activation["difference"] * 2000
)
lower_activations = activation["lower"] * 2000
contribution_per_activation = 150_000
setup_cost = 1_000_000
delivery_cost = 2000 * 1_500
incremental_support_users = 180 - 160
support_cost_per_user_with_ticket = 30_000
support_cost = (
    incremental_support_users * support_cost_per_user_with_ticket
)
total_cost = setup_cost + delivery_cost + support_cost

point_value = incremental_activations * contribution_per_activation
lower_value = lower_activations * contribution_per_activation
point_net = point_value - total_cost
lower_net = lower_value - total_cost
break_even_lower = total_cost / lower_activations

assert incremental_activations == 120
assert np.isclose(lower_activations, 61.83058123)
assert total_cost == 4_600_000
assert point_value == 18_000_000
assert point_net == 13_400_000
assert np.isclose(lower_net, 4_674_587.18, atol=0.02)
assert np.isclose(break_even_lower, 74_396.84, atol=0.02)
~~~

`break_even_lower` là contribution/activation tối thiểu để net value bằng 0 **theo cận dưới CI và cấu trúc chi phí của case study**. Không dùng con số này như một mức giá chung cho các sản phẩm khác hoặc rollout có quy mô khác.

## 38. Python: mã hóa điều kiện tiếp tục, giữ, dừng

Một hàm quyết định giúp biến điều kiện thành logic có thể kiểm thử. **Không tự động thực thi quyết định trong hệ thống**; nó tạo trạng thái đề xuất để owner xem xét:

~~~python
def recommendation_gate(
    activation_lower_pp,
    support_upper_pp,
    net_value_lower_vnd,
    data_completeness,
    implementation_fidelity,
    max_population_mix_delta_pp,
    severe_incidents,
):
    if severe_incidents > 0:
        return "STOP"
    if data_completeness < 0.98:
        return "QUALITY_HOLD"
    if implementation_fidelity < 0.85:
        return "HOLD_FIX_IMPLEMENTATION"
    if max_population_mix_delta_pp > 15:
        return "REVALIDATE_POPULATION"
    if activation_lower_pp <= 2:
        return "DO_NOT_EXPAND"
    if support_upper_pp >= 3:
        return "HOLD_GUARDRAIL_REVIEW"
    if net_value_lower_vnd <= 0:
        return "REVIEW_ECONOMICS"
    return "CONTINUE_STAGED"

pilot_status = recommendation_gate(
    activation_lower_pp=3.0915,
    support_upper_pp=2.7283,
    net_value_lower_vnd=4_674_587,
    data_completeness=1.0,
    implementation_fidelity=0.96,
    max_population_mix_delta_pp=4.0,
    severe_incidents=0,
)
assert pilot_status == "CONTINUE_STAGED"

assert recommendation_gate(
    3.1, 2.7, 4_000_000, 0.99, 0.95, 4, 1
) == "STOP"
assert recommendation_gate(
    3.1, 2.7, 4_000_000, 0.96, 0.95, 4, 0
) == "QUALITY_HOLD"
assert recommendation_gate(
    3.1, 2.7, 4_000_000, 0.99, 0.80, 4, 0
) == "HOLD_FIX_IMPLEMENTATION"
assert recommendation_gate(
    3.1, 2.7, 4_000_000, 0.99, 0.95, 18, 0
) == "REVALIDATE_POPULATION"
assert recommendation_gate(
    1.0, 2.7, 4_000_000, 0.99, 0.95, 4, 0
) == "DO_NOT_EXPAND"
assert recommendation_gate(
    3.1, 3.4, 4_000_000, 0.99, 0.95, 4, 0
) == "HOLD_GUARDRAIL_REVIEW"
assert recommendation_gate(
    3.1, 2.7, -100_000, 0.99, 0.95, 4, 0
) == "REVIEW_ECONOMICS"
~~~

Thứ tự ưu tiên trong hàm là **quy tắc ví dụ**. Trong thực tế cần định nghĩa severity, escalation path, người nhận alert, thời gian phản hồi và điều kiện resume; một nhãn `STOP` không tự thay thế quy trình incident.

## 39. Python: phát hiện population drift so với mẫu thử nghiệm

Ví dụ so tỷ trọng kênh trước can thiệp giữa mẫu thử nghiệm và population rollout. Dùng **chênh lệch tuyệt đối theo điểm phần trăm** và một ngưỡng minh họa 15 pp:

~~~python
pilot_mix = pd.Series({
    "organic": 0.45,
    "paid": 0.35,
    "referral": 0.20,
})
rollout_mix = pd.Series({
    "organic": 0.25,
    "paid": 0.58,
    "referral": 0.17,
})

mix = pd.concat(
    [pilot_mix.rename("pilot"),
     rollout_mix.rename("rollout")],
    axis=1
).fillna(0.0)
mix["delta_pp"] = 100 * (mix["rollout"] - mix["pilot"])
max_abs_drift_pp = float(mix["delta_pp"].abs().max())

assert np.isclose(pilot_mix.sum(), 1.0)
assert np.isclose(rollout_mix.sum(), 1.0)
assert np.isclose(mix.loc["paid", "delta_pp"], 23.0)
assert np.isclose(max_abs_drift_pp, 23.0)

if max_abs_drift_pp > 15:
    drift_status = "REVALIDATE_POPULATION"
else:
    drift_status = "WITHIN_ILLUSTRATIVE_LIMIT"
assert drift_status == "REVALIDATE_POPULATION"
~~~

Đây là **một cách sàng lọc**, không phải kiểm định đầy đủ về khả năng chuyển giao. Một chiều mix ổn định không có nghĩa các biến khác ổn định; và drift không chứng minh hiệu quả đã thay đổi. Tiếp theo cần xem **effect heterogeneity đã đăng ký trước**, overlap, baseline và có thể chạy thử nghiệm mới.

## 40. Kế hoạch theo dõi và mẫu memo cho người phê duyệt

Một dashboard giám sát nên có:

| Nhóm | Chỉ số | Tần suất/điều kiện |
| --- | --- | --- |
| **Primary outcome** | Activation 30 ngày, lift ITT, CI. | Theo cohort đã đủ 30 ngày. |
| **Support guardrail** | Ticket 7 ngày, severity, SLA, backlog. | Theo ngày để phát hiện incident; cohort matured để kết luận tỷ lệ. |
| **Implementation** | Exposure, render success, version, completion. | Theo ngày và theo app version. |
| **Data quality** | Completeness, duplicate, SRM, missingness, watermark. | Trước mỗi lần công bố số và trước tăng rollout. |
| **Population** | Channel/device/region/account-type mix. | Mỗi cohort và khi mở thị trường mới. |
| **Economics** | Contribution/activation, delivery cost, ticket cost. | Mỗi kỳ Finance chốt và trước nấc mở rộng. |
| **Risk** | Privacy/security/accessibility incidents. | Giám sát liên tục theo quy trình chuyên trách. |

**Mẫu memo:**

> “Thử nghiệm giả định checklist onboarding ở 2.000 người dùng mỗi nhánh ước lượng activation 30 ngày tăng từ **30,0% lên 36,0% (+6,0 pp)**; CI Wald 95% minh họa **[+3,09; +8,91] pp**. Ticket hỗ trợ 7 ngày tăng **+1,0 pp**, CI xấp xỉ **[−0,73; +2,73] pp**, dưới guardrail giả định **+3 pp** ở cận trên. Theo contribution **150.000 VND/activation** và chi phí giả định, net value theo cận dưới khoảng **+4,67 triệu VND** cho cohort 2.000 người Treatment. Đề xuất rollout theo giai đoạn cho người dùng mới tương tự mẫu thử nghiệm, bắt đầu ở **10%**, chỉ tăng khi data completeness ≥98%, fidelity ≥85%, activation lift cận dưới >+2 pp, support guardrail đạt và net value còn dương. Dừng ngay khi có sự cố bắt buộc; giữ rollout nếu dữ liệu chưa trưởng thành hoặc population mix lệch trên 15 pp; xem lại nếu contribution/chi phí đổi. Các số kinh tế và ngưỡng là giả định học tập, cần Finance/Operations/Privacy xác minh và phê duyệt trước triển khai thật.”

Memo này không hứa hiệu quả tương lai. Nó cung cấp **quyết định đề xuất, lý do, phạm vi và điều kiện đổi quyết định**.

## 41. Checklist nghiệm thu và sai lầm thường gặp

### 41.1. Checklist trước khi gửi khuyến nghị

| Mảng | Câu hỏi kiểm tra |
| --- | --- |
| **Question** | Quyết định nào cần hỗ trợ, owner là ai, deadline nào? |
| **Scope** | Population, thị trường, kênh, thiết bị và exclusions đã nêu? |
| **Evidence** | RCT hay observational; unit, estimand, CI, missingness và maturity rõ? |
| **Metric** | Numerator, denominator, window, version, timezone có cố định? |
| **Assumptions** | Có owner, bằng chứng xác minh và ngày rà soát? |
| **Guardrails** | Ngưỡng, đơn vị, cửa sổ và hành động khi vi phạm được duyệt trước? |
| **Economics** | Contribution và cost có nguồn Finance, sensitivity và break-even? |
| **Transferability** | Population mới có tương tự mẫu thử nghiệm? |
| **Implementation** | Exposure/fidelity và rollback có đo được? |
| **Operations** | Support capacity, severity, SLA và backlog có guardrail? |
| **Risk** | Privacy, security, accessibility và tác hại nghiêm trọng có điều kiện dừng? |
| **Lifecycle** | Recommendation version, expiry, review cadence và decision log có đủ? |
| **Communication** | Phân biệt quan sát, causal evidence, giả định và kịch bản? |

### 41.2. Sai lầm thường gặp

1. **Viết khuyến nghị như một mệnh lệnh vĩnh viễn**, không có phạm vi hay thời hạn.
2. **Nêu mỗi uplift +6 pp**, bỏ qua CI, mẫu số và guardrail.
3. **Coi CI là cam kết kết quả rollout**, không phải độ bất định của ước lượng trong mẫu.
4. **Dùng p-value thay cho ngưỡng kinh doanh**, bỏ qua cost và SLA.
5. **Đặt trigger sau khi xem dashboard**, chọn ngưỡng để kết quả hiện tại luôn PASS.
6. **Đánh đồng STOP với QUALITY HOLD**, khiến lỗi tracking bị hiểu thành không có tác động.
7. **Đánh đồng “không có ý nghĩa thống kê” với “không có tác động”**.
8. **Dùng outcome chưa trưởng thành như chưa chuyển đổi**, làm sai cohort gần nhất.
9. **Mở rộng từ người dùng mới sang khách cũ** mà không kiểm tra tính chuyển giao.
10. **Dùng segment sau treatment** để chọn nhóm có hiệu quả cao rồi kết luận confirmatory.
11. **Bỏ qua sample ratio mismatch hoặc assignment trùng**, vẫn gọi là RCT hợp lệ.
12. **Đổi định nghĩa activation giữa thử nghiệm và rollout**, nhưng so sánh như cùng metric.
13. **Dùng contribution giả định như lợi nhuận thực**, không hỏi Finance.
14. **Bỏ chi phí hỗ trợ tăng**, chỉ tính giá trị activation.
15. **Không tính hiệu quả giảm theo thời gian**, chỉ dựa vào cohort đầu.
16. **Không theo dõi fidelity**, không biết can thiệp có được triển khai đúng.
17. **Coi population drift là bằng chứng hiệu quả đổi**, trong khi nó chỉ báo scope khác.
18. **Bỏ qua sự cố nghiêm trọng vì KPI trung bình tốt**, vi phạm nguyên tắc guardrail.
19. **Dùng một CI xấp xỉ cho dữ liệu cluster/repeated user**, không xét thiết kế.
20. **Không ghi người chịu trách nhiệm và ngày review**, trigger xuất hiện nhưng không ai xử lý.
21. **Tự nới guardrail sau khi vi phạm**, không có approver hay lý do.
22. **Không giữ phiên bản recommendation cũ**, không tái hiện được quyết định trước đây.

## 42. Bài tập vận dụng

**Bài 1–18** dùng case study checklist onboarding: user-level randomized 1:1, **2.000 user/arm**, Control **600/2.000 activation 30 ngày và 160/2.000 người có ít nhất một ticket trong 7 ngày**, Treatment **720/2.000 activation và 180/2.000 người có ít nhất một ticket**; snapshot **10/12/2026 08:00+07**, outcome đã đủ maturity. CI dùng xấp xỉ Wald 95%. Giả định kinh tế: **150.000 VND/activation**, **1.500 VND/user Treatment**, **1.000.000 VND setup**, **30.000 VND cho mỗi người dùng tăng thêm có ticket**. Ngưỡng minh họa đã chốt: activation lift cận dưới **>+2 pp**, support delta cận trên **<+3 pp**, completeness **≥98%**, fidelity **≥85%**, population mix drift tối đa **15 pp**, không incident nghiêm trọng. **Bài 19–20** là tình huống ra quyết định độc lập; không cộng dữ liệu ngoài fixture vào phép tính.

1. Viết lại câu hỏi kinh doanh thành một quyết định có phạm vi và kết quả cần tối ưu.
2. Tính activation rate hai nhánh, absolute lift (pp), relative lift (%) và số activation chênh trên 2.000 user.
3. Tính support-contact rate hai nhánh và chênh pp.
4. Tính SE và CI 95% Wald cho activation lift. Cận dưới có vượt +2 pp không?
5. Tính SE và CI 95% Wald cho support delta. Cận trên có thấp hơn +3 pp không? Vì sao không thể nói “không có tác động tới support”?
6. Tính chi phí setup, delivery, support tăng thêm và tổng chi phí cho 2.000 user Treatment.
7. Tính giá trị theo point estimate và net value. Nêu ít nhất ba giả định cần Finance xác minh.
8. Tính activation tăng thêm ở cận dưới CI, net value theo cận dưới và contribution/activation hòa vốn.
9. Nếu contribution giảm còn 60.000 VND/activation, net value theo cận dưới là bao nhiêu? Recommendation kinh tế thay đổi thế nào?
10. Nếu lift chỉ còn +1 pp, tính activation tăng thêm và net value với các chi phí cũ.
11. Viết ít nhất sáu điều kiện khiến recommendation không còn áp dụng nguyên trạng.
12. Phân biệt STOP, QUALITY HOLD, REVIEW và CONTINUE STAGED bằng ví dụ của case.
13. Nếu event completeness còn 96%, dù activation lift vẫn +6 pp, trạng thái nào phù hợp? Vì sao?
14. Nếu population mới có paid share 58% còn pilot 35%, chênh lệch là bao nhiêu pp và cần làm gì?
15. Nếu support-contact delta cận trên lên +3,4 pp, điều kiện rollout có đạt không?
16. Nếu checklist được hiển thị đúng cho 80% Treatment thay vì ngưỡng fidelity 85%, có được kết luận can thiệp không hiệu quả không?
17. Nêu ba nguyên nhân khiến kết quả thử nghiệm không chuyển giao sang cohort/market mới.
18. Thiết kế một decision log có ít nhất tám trường cần lưu và người sở hữu từng nhóm thông tin.
19. **Tình huống độc lập:** Có sự cố privacy nghiêm trọng trong rollout, nhưng activation vẫn tăng. Soạn phản ứng và giải thích vì sao không thể lấy giá trị kinh tế để bù sự cố.
20. **Tình huống độc lập:** Một phân tích quan sát cho thấy người xem checklist có activation cao hơn, nhưng người xem tự chọn mở checklist. Viết một khuyến nghị có mức khẳng định phù hợp và đề xuất cách kiểm chứng.

### Tự đối chiếu

1. Ví dụ: “Có nên rollout checklist phiên bản đã thử nghiệm cho người dùng mới đủ điều kiện tương tự mẫu RCT, theo từng nấc, nếu activation lift, support guardrail, data quality và net value đạt ngưỡng đã phê duyệt?” Quyết định gồm scope, owner và điều kiện dừng.
2. Control \(600/2000=\boxed{30\%}\), Treatment \(720/2000=\boxed{36\%}\); lift \(\boxed{+6,0\text{ pp}}\); relative lift \(6/30=\boxed{+20\%}\); chênh số activation \(720-600=\boxed{120}\) trên mỗi 2.000 người được phân bổ.
3. Control \(160/2000=\boxed{8\%}\), Treatment \(180/2000=\boxed{9\%}\); delta \(\boxed{+1,0\text{ pp}}\), thêm 20 user có ticket trong nhánh 2.000 người.
4. \(SE=\sqrt{0,36(0,64)/2000+0,30(0,70)/2000}\approx\boxed{0,01484}\). CI \(0,06\pm1,96(0,01484)\approx\boxed{[+3,09;+8,91]\text{ pp}}\). Cận dưới **+3,09 pp > +2 pp**, đạt ngưỡng minh họa.
5. \(SE=\sqrt{0,09(0,91)/2000+0,08(0,92)/2000}\approx\boxed{0,00882}\). CI \(0,01\pm1,96(0,00882)\approx\boxed{[-0,73;+2,73]\text{ pp}}\). Cận trên **2,73 pp < 3 pp**. Không thể nói “không tác động” vì CI chứa 0 và vẫn cho phép một số mức tăng ticket; chỉ nói chưa thấy bằng chứng vượt ngưỡng đã đặt trong fixture.
6. Setup **1.000.000 VND**; delivery \(2000×1500=\boxed{3.000.000}\); support \(20×30000=\boxed{600.000}\) cho **20 người dùng tăng thêm có ít nhất một ticket**; tổng \(\boxed{4.600.000\text{ VND}}\).
7. Giá trị point \(120×150000=\boxed{18.000.000}\); net \(18,0-4,6=\boxed{13,4\text{ triệu VND}}\). Finance cần xác minh contribution 150k (không phải revenue), delivery cost 1.5k/user, fixed setup 1m, cost hỗ trợ 30k/người dùng có ticket, và chi phí dài hạn/retention.
8. Cận dưới lift **0,0309153** × 2.000 ≈ **61,83 activation**; giá trị \(61,83×150000\approx9,27\) triệu; net \(9,27-4,6=\boxed{+4,67\text{ triệu}}\). Break-even contribution \(4.600.000/61,83\approx\boxed{74.400\text{ VND/activation}}\).
9. Giá trị cận dưới \(61,83×60.000\approx3,71\) triệu; net \(3,71-4,6=\boxed{-0,89\text{ triệu VND}}\). Dù lift còn dương, **không còn đạt ngưỡng kinh tế bảo thủ**; phải thu hẹp, giảm chi phí, xác minh contribution hoặc dừng mở rộng.
10. Lift +1 pp trên 2.000 người tương đương **20 activation**; giá trị \(20×150000=3\) triệu; net \(3,0-4,6=\boxed{-1,6\text{ triệu VND}}\). Khuyến nghị rollout theo mô hình chi phí hiện tại không còn kinh tế.
11. Ví dụ: (a) CI activation cận dưới không còn vượt +2 pp; (b) support upper CI ≥+3 pp; (c) population mix drift >15 pp; (d) completeness <98%; (e) fidelity <85%; (f) contribution <74.400 VND ở cấu trúc chi phí fixture; (g) metric definition/30d window đổi; (h) có incident privacy/security; (i) support capacity/SLA không đáp ứng; (j) cohort chưa maturity.
12. **STOP** khi privacy incident nghiêm trọng; **QUALITY HOLD** khi completeness 96%; **REVIEW** khi drift 18 pp hoặc economics sát hòa vốn; **CONTINUE STAGED** khi CI/guardrails/data/fidelity/economics đều đạt và scope tương đồng.
13. **QUALITY HOLD**, vì completeness 96% dưới ngưỡng 98%; không dùng uplift hiện tại để mở rộng trước khi khắc phục và xác minh coverage. Không coi thiếu event là không chuyển đổi.
14. Chênh paid share \(58-35=\boxed{23\text{ pp}}\), vượt trigger 15 pp. Không ngoại suy tự động; kiểm tra effect theo channel đã định trước, baseline và overlap, hoặc thử nghiệm mới trong population hiện tại.
15. Không đạt guardrail: cận trên **+3,4 pp > +3 pp**. Giữ rollout, review ticket severity/capacity, thu thêm dữ liệu theo kế hoạch hoặc sửa can thiệp trước khi tăng nấc.
16. Không. Fidelity 80% dưới ngưỡng 85%, nên **HOLD_FIX_IMPLEMENTATION**; giữ phân tích ITT theo assignment, điều tra render/exposure và thử lại triển khai. Phân tích người thực sự xem checklist là phụ, có thể chịu selection bias.
17. Ví dụ: population/channel/device khác; metric/activation event hoặc conversion window đổi; support capacity/UX/giá đổi; seasonality; identity/tracking đổi; intervention version hoặc độ trung thành triển khai khác.
18. Ví dụ trường: `recommendation_id/version` (Data owner), `scope` (Product), `metric_version/snapshot/as_of` (Data), `evidence_design/CI` (Analyst), `assumptions` (owner tương ứng), `guardrails/thresholds` (Product+Operations), `economic_model` (Finance), `approvers/status` (Decision owner), `expires_at/review_triggers` (Program owner), `change_reason` (người cập nhật).
19. **STOP** ngay phần can thiệp có sự cố, kích hoạt Privacy/Security incident response, bảo toàn log, giới hạn exposure và thông báo owner. Activation tăng hoặc net value dương không thể bù vi phạm quyền riêng tư/nghĩa vụ bắt buộc; chỉ resume sau khi người có thẩm quyền xác nhận khắc phục và cho phép.
20. “Người tự mở checklist có activation cao hơn trong dữ liệu quan sát, nhưng có thể khác về động lực và mức độ sẵn sàng; chưa đủ căn cứ nói checklist gây tăng activation. Đề xuất thử nghiệm randomize ở cấp user, khóa định nghĩa activation 30 ngày, đo ITT và support guardrails, giữ snapshot/maturity và theo dõi chi phí. Chỉ đưa ra rollout recommendation sau khi thử nghiệm và điều kiện an toàn đạt.”

## Ghi nhớ

**Một khuyến nghị tốt luôn cho biết điều kiện khiến nó không còn đúng.** Hãy ghi rõ hành động, đối tượng, bằng chứng, phạm vi, metric/version, giả định, chi phí, guardrails, owner, thời hạn và trigger. Trong case study giả định, checklist tăng activation **30%→36% (+6 pp)** với CI Wald 95% **[+3,09;+8,91] pp**; support-contact rate tăng **8%→9% (+1 pp)** với cận trên khoảng **+2,73 pp**, dưới guardrail giả định **+3 pp**. Kịch bản contribution và chi phí cho net value cận dưới khoảng **+4,67 triệu VND**, nhưng chỉ có giá trị nếu các giả định kinh tế được xác minh. Khuyến nghị phù hợp là **rollout theo giai đoạn trong scope tương tự thử nghiệm**, không mở rộng vô điều kiện. Khi activation lift không còn đạt ngưỡng, support vượt guardrail, population drift quá lớn, dữ liệu thiếu, implementation fidelity giảm, economics đảo chiều hoặc bối cảnh/metric đổi, phải **giữ, dừng, thử nghiệm lại hoặc viết phiên bản khuyến nghị mới**. Sự cố an toàn, bảo mật và quyền riêng tư nghiêm trọng cần xử lý ngay, không đánh đổi bằng KPI trung bình. Ghi decision log và lịch review để người khác biết **vì sao quyết định được đưa ra, điều gì sẽ khiến nó thay đổi và ai chịu trách nhiệm**.


