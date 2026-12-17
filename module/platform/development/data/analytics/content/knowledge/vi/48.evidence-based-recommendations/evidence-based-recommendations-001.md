# Viết executive summary trả lời câu hỏi kinh doanh ngay từ đầu

Người phụ trách sản phẩm hỏi: **“Có nên triển khai toàn bộ tính năng nhắc người dùng xác nhận đặt chỗ?”** Analyst đã phân tích dữ liệu, dựng bảng, tính khoảng tin cậy và cân nhắc chi phí. Nhưng nếu bản báo cáo mở đầu bằng ba trang phương pháp, người đọc phải tự đi tìm câu trả lời. Nếu bản báo cáo lại mở bằng câu “Tỷ lệ tăng 8% nên triển khai ngay”, người đọc có thể ra quyết định quá sớm, vì chưa biết tăng **8% tương đối** hay **8 điểm phần trăm**, có bằng chứng nhân quả hay không, và rủi ro/chi phí nào đi kèm.

Một **executive summary có căn cứ** cần đặt **câu trả lời cho câu hỏi kinh doanh ngay đầu**, sau đó mới giải thích bằng chứng chủ yếu, quy mô tác động, mức chắc chắn, đánh đổi và hành động tiếp theo. Trình tự diễn đạt lý tưởng là:

> **Câu trả lời/khuyến nghị → bằng chứng then chốt → điều kiện và rủi ro → bước quyết định tiếp theo.**

Bài **“Viết executive summary trả lời câu hỏi kinh doanh ngay từ đầu”** thuộc chương **Khuyến nghị có căn cứ**, học phần **DATA_ANALYTICS**. Phạm vi học phần: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này tập trung vào **đưa kết quả phân tích thành thông điệp mà người quyết định có thể hiểu, kiểm tra và hành động**, không chỉ tóm tắt một loạt biểu đồ.

**Lưu ý nguồn:** toàn bộ tên vai trò, thử nghiệm, dữ liệu người dùng, đơn đặt chỗ, chi phí, ngưỡng rủi ro, mốc thời gian và số liệu trong bài đều **hư cấu phục vụ đào tạo**; chúng không phải KPI, quyết định, chính sách, sự kiện hay dữ liệu nội bộ được xác minh của Rental App. Case chính có một phép thử ngẫu nhiên **giả định** ở cấp người dùng, một observation trên mỗi người. Các mini-case chẩn đoán, dự báo và dữ liệu lỗi ở phần sau được gắn nhãn **độc lập**, không cộng vào phép thử chính.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích executive summary là gì và không phải là gì.
2. Nhận diện **câu hỏi kinh doanh, quyết định cần đưa ra, người quyết định và thời hạn**.
3. Viết **câu mở đầu trả lời thẳng** thay vì kể lại hành trình phân tích.
4. Tách **kết quả quan sát, giải thích, suy luận nhân quả và khuyến nghị**.
5. Chọn đúng **3–5 bằng chứng trọng yếu** theo mức liên quan với quyết định.
6. Ghi **tử số/mẫu số, đơn vị, nhóm so sánh, kỳ đo và baseline** khi trình bày KPI.
7. Phân biệt **điểm phần trăm** với **% thay đổi tương đối**.
8. Trình bày **effect size, khoảng bất định, mức tin cậy** không phóng đại.
9. Nhận diện khi kết quả “có ý nghĩa thống kê” nhưng **chưa đạt ngưỡng giá trị kinh doanh**.
10. Chuyển uplift sang **giá trị kinh tế** với assumptions về margin và cost công khai.
11. Đưa **guardrail** và dữ liệu rủi ro lên summary khi chúng có thể đảo quyết định.
12. Nêu recommendation **có điều kiện** khi bằng chứng chưa đủ.
13. Biết khi nào nên nói **chưa thể trả lời** và cần thu thập gì tiếp.
14. Viết summary khác nhau cho mục tiêu **mô tả, chẩn đoán, thử nghiệm, dự báo, quyết định**.
15. Sắp xếp thông điệp theo **answer-first / pyramid principle** mà không chọn lọc bằng chứng.
16. Tạo tiêu đề, takeaway chart và bảng chứng cứ nhất quán với phần mở đầu.
17. Viết phù hợp người đọc điều hành, trưởng vận hành và analyst nhưng giữ sự thật như nhau.
18. Ghi rõ **nguồn, ngày chốt dữ liệu, phương pháp, ranh giới suy luận và owner**.
19. Soạn summary một đoạn, một trang, email/slack message và memo quyết định ngắn.
20. Nhận diện các lỗi: cherry-picking, thiếu denominator, causal overclaim, false precision.
21. Xác định **hành động, chủ sở hữu, mốc review, ngưỡng dừng và điều kiện đảo quyết định**.
22. Dùng Python/pandas/NumPy mẫu để đối soát kết quả trong case giả định.
23. Áp dụng checklist tự biên tập trước khi chia sẻ khuyến nghị.
24. Hoàn thành các bài tập với phần đáp án tách riêng.

## 2. Executive summary là bản hỗ trợ quyết định, không phải phần dẫn nhập

Executive summary là **một bản kết luận có tổ chức**, ưu tiên những nội dung người quyết định cần biết trước khi xem phân tích chi tiết. Nó thường nằm ngay đầu báo cáo/memo, đọc được **độc lập** nhưng phải có đường dẫn tới chứng cứ bên dưới.

| Thành phần | Câu hỏi người đọc cần được trả lời |
|---|---|
| **Kết luận đầu tiên** | Vậy chúng ta nên làm gì hoặc hiện biết gì? |
| **Câu hỏi/phạm vi** | Đang đánh giá phương án, nhóm khách, kỳ và outcome nào? |
| **Bằng chứng chủ chốt** | Những số nào thực sự hỗ trợ kết luận? |
| **Độ chắc chắn** | Khoảng bất định, chất lượng dữ liệu, giới hạn thiết kế? |
| **Giá trị/đánh đổi** | Lợi ích, chi phí, rủi ro và guardrails? |
| **Hành động tiếp** | Ai quyết định/làm gì/khi nào/cần chứng cứ nào? |

### 2.1. Không phải abstract nghiên cứu

*Abstract* có thể trình bày mục tiêu, phương pháp, kết quả và kết luận theo chuẩn khoa học. Executive summary phục vụ lãnh đạo cần **đề nghị quyết định ngay**, nhưng vẫn không được bỏ qua phương pháp khi nó ảnh hưởng mức tin cậy.

### 2.2. Không phải danh sách các metric

Một bảng “CTR +3%, CPC −5%, conversion +2%” chưa phải summary nếu không nói **tác động tới câu hỏi kinh doanh**, không có baseline, quyền hành động và rủi ro. Số liệu phải được **diễn giải thành luận điểm có thể kiểm**.

### 2.3. Không phải phần quảng cáo một phương án

Executive summary không có nhiệm vụ “bán” giải pháp bằng cách chỉ lấy bằng chứng thuận chiều. Nó có nhiệm vụ **đưa ra khuyến nghị hợp lý dưới các giả định hiện có**, bao gồm bằng chứng bất lợi và khả năng chưa triển khai.

## 3. Trước khi viết: xác định câu hỏi kinh doanh và người quyết định

Người viết phải làm rõ:

1. **Decision:** quyết định cụ thể là phê duyệt full rollout, pilot thêm, tạm dừng hay giữ hiện trạng?
2. **Decision owner:** ai có thẩm quyền chọn và chấp nhận rủi ro?
3. **Alternatives:** lựa chọn nào đang có, kể cả không thay đổi?
4. **Population:** nhóm người dùng/đơn đặt nào bị ảnh hưởng?
5. **Outcome:** chỉ số nào đại diện giá trị mục tiêu, trong cửa sổ nào?
6. **Constraints:** ngân sách, safety, privacy, partner capacity, SLA, chất lượng dịch vụ.
7. **Horizon:** quyết định cần đưa ra trước khi nào, tác động cần đo trong bao lâu?
8. **Evidence threshold:** điều kiện nào đủ để phê duyệt/mở rộng/ngừng?
9. **Uncertainty:** điều gì chưa biết và có thể làm đảo thứ tự lựa chọn?
10. **Reversibility:** nếu thử hoặc triển khai, có thể rollback an toàn không?

Một summary chỉ nói “chúng tôi đã phân tích hành vi booking” không trả lời bất kỳ câu nào đủ cụ thể cho quyết định.

### 3.1. Viết lại câu hỏi mơ hồ thành câu hỏi có thể trả lời

| Yêu cầu ban đầu | Câu hỏi quyết định tốt hơn |
|---|---|
| “Tình hình booking sao rồi?” | “Tỷ lệ booking được xác nhận trong 24h ở cohort đã chốt thay đổi bao nhiêu so với mục tiêu và kỳ trước?” |
| “Tính năng nhắc nhở có tốt không?” | “Ở nhóm người dùng đủ điều kiện, nhắc nhở có làm tăng xác nhận 24h, sau chi phí và guardrail, đủ để mở rộng không?” |
| “Chi phí marketing có cao không?” | “Kênh nào có incremental contribution sau cost và uncertainty đủ tốt để phân bổ thêm ngân sách?” |
| “Tại sao vùng Nam giảm?” | “Phần suy giảm nào là thay đổi mẫu số/mix, phần nào còn lại sau kiểm dữ liệu và nhóm tương đồng?” |
| “Dự báo tháng sau?” | “Dự báo booking tháng sau theo kịch bản nào, khoảng biến thiên ra sao, capacity cần bảo vệ bao nhiêu?” |

**Khả năng trả lời phụ thuộc thiết kế chứng cứ.** Dữ liệu trước–sau thường trả lời “đã quan sát gì”, không tự trả lời “thay đổi này gây ra gì”.

## 4. Nguyên tắc answer-first: câu đầu phải có động từ quyết định

Một câu mở đầu tốt có thể theo mẫu:

> **“Đề nghị [hành động] cho [phạm vi] vì [lý do/bằng chứng chính], với điều kiện [ràng buộc quan trọng].”**

Hoặc nếu chưa đủ chắc:

> **“Chưa nên [hành động lớn]: [kết quả chính] có triển vọng nhưng [rủi ro hoặc ngưỡng chưa đạt]; cần [bước kiểm tiếp] trước [mốc quyết định].”**

Nếu câu hỏi chỉ là mô tả:

> **“[KPI] đã [tăng/giảm] [mức đúng đơn vị] trong [kỳ/nhóm], chủ yếu nằm ở [phân rã], nhưng hiện chưa đủ căn cứ xác định nguyên nhân.”**

### 4.1. Một câu mở đầu kém

“Trong hai tuần qua, nhóm đã thu thập 2.000 observation, làm sạch dữ liệu bằng Python, kiểm tra các giả định rồi xây dựng đồ thị tỷ lệ xác nhận.”

Câu đó **kể quy trình**, không trả lời câu hỏi “có nên triển khai không?”. Methodology quan trọng, nhưng nên đặt sau kết luận hoặc ghi vào evidence/method note.

### 4.2. Một câu mở đầu quá mức

“Tính năng chắc chắn đem lại lợi nhuận 70 triệu đồng và nên triển khai cho toàn bộ khách ngay.”

Sai vì giá trị **70 triệu** trong bài chỉ là **kỳ vọng mô hình tại một point estimate** với assumptions cố định; khoảng bất định uplift có thể nằm dưới ngưỡng hòa vốn và guardrail support contacts tăng.

### 4.3. Câu đầu có thể nói “chưa nên”

Nếu chứng cứ chưa đủ cho full rollout, **“chưa triển khai đại trà” là câu trả lời trực tiếp**, không phải từ chối trả lời. Việc giữ nguyên hiện trạng, thiết kế thí điểm bổ sung hoặc chỉ mở rộng có điều kiện đều là quyết định có thể hợp lý.

## 5. Bản đồ logic một executive summary ngắn

~~~mermaid
flowchart TD
    Q["Câu hỏi kinh doanh cần quyết định"] --> A["1. Answer first / recommended action"]
    A --> E["2. Bằng chứng then chốt"]
    E --> I["3. Quy mô, khoảng bất định, giá trị"]
    I --> R["4. Rủi ro, guardrails, giới hạn"]
    R --> N["5. Hành động tiếp, owner, mốc review"]
    N --> S["Phụ lục: phương pháp, SQL/Python, dữ liệu"]
~~~

Năm bước này **không buộc một summary có năm đoạn**; một đoạn 120–180 từ có thể chứa đủ. Nhưng mỗi ý cần có chức năng riêng:

- **Answer:** điều đề nghị/không đề nghị.
- **Evidence:** quan sát và phương pháp hỗ trợ.
- **Magnitude:** thay đổi có đáng kể so với ngưỡng kinh doanh?
- **Risk:** yếu tố có thể làm quyết định khác đi.
- **Next step:** ai cần làm điều gì để biến phân tích thành hành động.

### 5.1. Cách viết “bottom line up front” không che bất định

Có thể mở bằng một đề nghị có điều kiện, ngay sau đó nêu hạn chế **có khả năng đảo quyết định**. Không đẩy thông tin xấu xuống phụ lục để khiến kết luận trông vững hơn.

### 5.2. Cách chọn độ dài

- **Một câu:** cho tin nhắn hỏi nhanh, nêu kết luận, số chính, caveat lớn.
- **Một đoạn:** 4–6 câu, thường đủ cho cuộc họp điều hành.
- **Một trang:** thêm bảng chứng cứ, guardrails, quyết định/owner/timeline.
- **Báo cáo chi tiết:** phương pháp, kiểm định, phân đoạn, số liệu phụ và reproducibility.

Số từ cụ thể là **hướng dẫn thực hành**, không phải quy tắc cứng. Ưu tiên đủ thông tin để quyết định an toàn hơn là đếm câu.

## 6. Case xuyên suốt — thử nghiệm nhắc xác nhận booking (giả định)

Câu hỏi giả định của product owner:

> **“Chúng ta có nên triển khai đại trà nhắc xác nhận booking chủ động cho người dùng đủ điều kiện trong quý tiếp theo không?”**

Để trả lời trong bài học, đặt tình huống **một randomized pilot hư cấu** với thiết kế như sau:

| Hạng mục | Quy ước của case |
|---|---|
| Thời gian tuyển chọn | **02–15/11/2026**, timezone Asia/Ho_Chi_Minh |
| Observation unit | **Một người dùng**, lấy **booking start đầu tiên đủ điều kiện** trong kỳ |
| Đơn vị randomization | **User**, gán Control/Treatment 1:1 trước tác động |
| Không có lặp user | **Giả định** một observation duy nhất cho mỗi user trong tập phân tích |
| Control | Trải nghiệm hiện trạng, không có nhắc mới |
| Treatment | Nhận quy trình nhắc xác nhận chủ động giả định |
| Primary outcome | Booking được xác nhận hợp lệ **≤24 giờ** kể từ booking start |
| Guardrail | **User có ≥1 yêu cầu hỗ trợ** trong vòng **7 ngày** từ booking start |
| Phân tích | **Intention-to-treat (ITT)** theo nhóm được gán, giữ đủ người đủ điều kiện |
| Source snapshot | **25/11/2026 09:00 +07**, giả định đủ 24h và 7 ngày theo dõi |
| Quality assumptions | Randomization hợp lệ, đủ dữ liệu, không cross-over nghiêm trọng, không interference, không peeking |
| Bằng chứng thực tế | **Không có**: toàn bộ counts do bài học dựng, assumptions chưa được kiểm ở đời thực |

### 6.1. Bảng kết quả pilot

| Chỉ số (cùng denominator nhóm) | Control | Treatment |
|---|---:|---:|
| Người dùng được gán hợp lệ | **1.000** | **1.000** |
| First eligible booking start | **1.000** | **1.000** |
| Confirmed ≤24h | **620** | **670** |
| Confirmed24h rate | **62,0%** | **67,0%** |
| User có ≥1 hỗ trợ trong 7 ngày | **42** | **58** |
| Support-contact rate | **4,2%** | **5,8%** |

Đây là hai **outcome khác nhau** trên cùng hai nhóm. Việc người dùng được gán treatment không đồng nghĩa đã nhận/đọc tin nhắn; ITT đánh giá hiệu quả của **assignment policy** trong điều kiện giả định của trial, không phải effect khi thực sự đọc thông báo.

### 6.2. Giới hạn dữ liệu

Bảng chỉ có các **số đếm tổng** do người viết tạo ra. Nó không tự chứng minh thực sự có random assignment balance, user-ID uniqueness, event dedup, exposure fidelity, eligibility, experiment pre-registration, privacy consent hay complete 7-day support contacts. Bất kỳ khẳng định nào về một tổ chức thực đều cần **dữ liệu nguồn và quy trình kiểm**.

## 7. Kết quả chính: effect size trước, diễn giải sau

Tỷ lệ nhóm:

\[
p_C = \frac{620}{1000} = \boxed{62,0\%},
\qquad
p_T = \frac{670}{1000} = \boxed{67,0\%}.
\]

**Chênh lệch tuyệt đối:**

\[
\widehat{\Delta}
=p_T-p_C
=0,67-0,62
=\boxed{0,05 = +5,0\text{ điểm phần trăm}}.
\]

**Thay đổi tương đối so với control:**

\[
\frac{p_T-p_C}{p_C}
=\frac{0,05}{0,62}
\approx\boxed{+8,06\%}.
\]

Nếu viết **“tăng 8%”** mà không nói so với baseline62%, nhiều người có thể tưởng từ62% lên70%; cách diễn giải đúng là **tăng 5,0 điểm phần trăm, tương đương +8,06% tương đối từ mức control62%**.

### 7.1. Bao nhiêu booking trong tập thử?

Nếu hai nhóm mỗi nhóm1.000 users, phần chênh tương ứng với **50 confirmations trên mỗi 1.000 users** theo point estimate. Vì randomization ở user và lấy một first booking start/user, thước đo này là **per eligible first booking start/user**, không phải tất cả bookings của toàn thị trường.

**Không lấy 670−620=50 rồi tuyên bố 50 đơn hàng chắc chắn do tính năng tạo ra trong dataset.** Dưới ngẫu nhiên hóa hợp lệ, chênh giữa hai nhóm cung cấp một **ước lượng** về trung bình treatment effect; mỗi nhóm có những user khác nhau và còn sampling variation.

## 8. Độ bất định: ước lượng có khoảng chứ không chỉ một số

Để minh họa, dùng **Wald normal approximation** cho chênh lệch hai tỷ lệ độc lập của nhóm được gán. Với \(n_C=n_T=1000\) và assumptions Bernoulli độc lập theo user:

\[
SE(\widehat{\Delta})
=\sqrt{\frac{p_T(1-p_T)}{n_T}
+\frac{p_C(1-p_C)}{n_C}}.
\]

Thay số:

\[
SE
=\sqrt{\frac{0,67(0,33)}{1000}
+\frac{0,62(0,38)}{1000}}
=\sqrt{0,0004567}
\approx\boxed{0,021371}.
\]

Khoảng 95% minh họa:

\[
\widehat{\Delta}\pm1,96SE
=0,05\pm1,96(0,021371)
\approx\boxed{[0,00811;\;0,09189]}.
\]

Theo **điểm phần trăm**:

\[
\boxed{+0,81\text{ pp đến }+9,19\text{ pp}}.
\]

### 8.1. Cách nói đúng

“Trong thí nghiệm ngẫu nhiên **giả định**, tỷ lệ xác nhận 24h của treatment cao hơn control **5,0 điểm phần trăm** (67% so với62%). Khoảng tin cậy 95% **xấp xỉ** cho chênh lệch là **+0,81 đến +9,19 điểm phần trăm**, nếu các giả định về assignment, independence, completeness và phương pháp khoảng tin cậy phù hợp.”

### 8.2. Không được nói

- “Có 95% xác suất tác động thật nằm trong khoảng này” theo cách hiểu xác suất hậu nghiệm — **CI tần suất không có nghĩa đó**.
- “Chúng ta chắc chắn sẽ đạt ít nhất +0,81pp trong rollout” — một CI cho hiệu ứng trung bình không bảo đảm kết quả tương lai hay external validity.
- “Tăng 5pp là tác động thực không có bất định” — point estimate có sai số.
- “Chứng minh tính năng hiệu quả cho mọi phân khúc” — không có subgroup validity từ bảng tổng.
- “Tính năng gây ra tăng conversion vì trước–sau khác nhau” — ở đây bằng chứng nhân quả chỉ có ý nghĩa **nếu trial randomization/assumptions giả định thật sự đúng**.

### 8.3. Khi không có thiết kế ngẫu nhiên hợp lệ

Nếu dữ liệu chỉ là treatment opt-in vs non-opt-in, chênh5pp có thể do khác baseline, selection hoặc timing. Executive summary cần thay câu “ước lượng tác động treatment” bằng **“khác biệt quan sát giữa hai nhóm chưa đủ căn cứ nhân quả”** và đề nghị thiết kế kiểm chứng.

## 9. Rủi ro đi kèm phải có mặt trong summary

Case có guardrail **user phát sinh ít nhất một yêu cầu hỗ trợ trong 7 ngày**:

\[
g_C=\frac{42}{1000}=\boxed{4,2\%},
\quad
g_T=\frac{58}{1000}=\boxed{5,8\%}.
\]

\[
\widehat{\Delta}_g
=5,8\%-4,2\%
=\boxed{+1,6\text{ điểm phần trăm}}.
\]

Điều đó nghĩa là ở **mẫu giả định** nhóm treatment có contact rate cao hơn1,6pp. Nhưng **không được tự tuyên bố tính năng làm tăng hỗ trợ một cách chắc chắn**: guardrail cũng có sampling uncertainty và không có thông tin severity/cost/cause của contacts.

### 9.1. Một ngưỡng guardrail giả định để học

Giả sử tổ chức **chỉ trong kịch bản học tập này** đã chốt rule:

> “Nếu point estimate tăng contact rate trên **+1,0 điểm phần trăm** trong pilot, phải review trước khi mở rộng.”

Với +1,6pp, **review trigger được kích hoạt**. Đây không tự có nghĩa “guardrail bị vi phạm có ý nghĩa thống kê”, nhưng theo rule được đặt sẵn, **không được tự bỏ qua chỉ vì primary KPI tăng**. Nếu +1,0pp là **hard no-go policy**, không được khuyến nghị rollout trước khi có phê duyệt phù hợp; nếu chỉ là review trigger, có thể đề xuất nghiên cứu và phương án kiểm soát thay vì full rollout.

### 9.2. Không đổi mẫu số âm thầm

Support-contact rate trong case tính theo **mọi users được gán đủ điều kiện**, không chỉ users đã xác nhận. Chỉ tính trên nhóm confirmed sẽ là **post-treatment selection** nếu treatment thay đổi xác suất confirmed. Summary phải ghi điều kiện denominator để hai nhóm so đúng.

## 10. Từ effect size sang giá trị kinh doanh: nêu rõ assumptions

Người quyết định thường muốn biết **tác động có đáng trả chi phí/rủi ro không**. Nhưng con số hiệu quả thử nghiệm chưa phải lợi nhuận.

Mini-model **trong cùng case chính** đặt thêm giả định tài chính để minh họa một quyết định cho **10.000 users đủ điều kiện tương tự**:

| Tham số giả định | Giá trị | Giới hạn |
|---|---:|---|
| Quy mô xem xét | **10.000 eligible users** | Là kịch bản mở rộng, không là số lượng khách thật |
| ITT uplift point estimate | **+5,0 pp** | Từ pilot giả định; có uncertainty |
| Giá trị trên một confirmation tăng thêm | **300.000 VND contribution margin** | Sau direct booking variable cost, giả định không đổi |
| Chi phí triển khai + gửi nhắc | **80.000.000 VND / 10.000 users** | Giả định; **chưa bao gồm** chi phí hỗ trợ tăng thêm và externalities |
| Thời kỳ | **Một kỳ chiến dịch tương ứng 10.000 users** | Không phải doanh thu hằng tháng/quý đã đo |
| Capacity và uptake | Tạm giả định không có saturation | Chưa kiểm ngoài pilot |
| Chất lượng | Guardrail support contacts phải được review | Chưa monetize đủ |

### 10.1. Giá trị tại point estimate

\[
\mathrm{Extra\ confirmed}
=10000(0,67-0,62)
=\boxed{500\text{ confirmations}}.
\]

\[
\mathrm{Gross\ incremental\ contribution}
=500\times300000
=\boxed{150.000.000\text{ VND}}.
\]

\[
\mathrm{Net\ scenario}
=150.000.000-80.000.000
=\boxed{+70.000.000\text{ VND}}.
\]

**Cách nói có căn cứ:** “Tại uplift point estimate +5pp và các giả định margin/cost nêu trên, mô hình cho **+70 triệu VND trên 10.000 users** *trước* chi phí/rủi ro hỗ trợ phát sinh.” Không nói “thử nghiệm đã thu thêm70 triệu”, vì trial chỉ có 2.000 users, còn 10.000 là **kịch bản ngoại suy**.

### 10.2. Ngưỡng hòa vốn

\[
\Delta_{\text{break-even}}
=\frac{\mathrm{Cost}}
{\mathrm{Users}\times\mathrm{Margin/extra\ confirmation}}
=\frac{80.000.000}{10.000\times300.000}
=\boxed{0,02667\approx2,67\text{ pp}}.
\]

Số confirmations tăng thêm cần để hòa vốn là:

\[
80.000.000/300.000
\approx266,67,
\]

tức **ít nhất 267 confirmations** nếu số đếm nguyên và những assumptions trên giữ nguyên.

Point estimate **+5,0pp vượt ngưỡng +2,67pp**, nhưng **cận dưới CI +0,81pp thấp hơn ngưỡng**. Kết quả này cho thấy chưa thể bảo đảm rủi ro lợi ích–chi phí được loại bỏ; không dùng “có ý nghĩa thống kê” thay cho kiểm break-even.

### 10.3. Propagate khoảng uplift vào kịch bản tài chính

Nếu **cố định** 10.000 users, margin300.000 và cost80 triệu, dùng hai biên của CI uplift minh họa:

- Cận dưới uplift ≈**0,0081137** → khoảng **81,1 confirmations** theo kỳ vọng mô hình; gross≈**24,34 triệu**; net≈**−55,66 triệu**.
- Cận trên uplift ≈**0,0918863** → khoảng **918,9 confirmations** theo kỳ vọng; gross≈**275,66 triệu**; net≈**+195,66 triệu**.

Đây **không phải một khoảng dự báo 95% đầy đủ cho lợi nhuận**. Nó chỉ là phép biến đổi tuyến tính của **khoảng ước lượng treatment effect**, trong khi **margin, cost, market response, capacity, contact costs và drift bị giả định cố định**. Nếu những tham số đó bất định, cần sensitivity/scenario model rộng hơn.

### 10.4. Guardrail có thể làm đảo khuyến nghị

Treatment có **16 người dùng phát sinh contact nhiều hơn trên 1.000 users** so với control theo point estimate (+1,6pp). Ngoại suy tuyến tính giả định tới10.000 sẽ là **160 users contact thêm**, không phải số ticket chính xác. Chi phí xử lý, severity, trust và hậu quả không được tính trong +70 triệu.

Vì vậy **không thể chỉ dựa vào net point estimate +70 triệu để khuyến nghị full rollout**. Summary phải ghi guardrail là yếu tố **chưa giải quyết và có thể làm thay đổi lựa chọn**.

## 11. Executive summary đúng cho case: đặt câu trả lời ở câu đầu

### 11.1. Bản khuyến nghị mặc định, một đoạn

> **Chưa nên triển khai đại trà nhắc xác nhận booking; nên xác minh guardrail hỗ trợ và bài toán hòa vốn trước khi quyết định mở rộng.** Trong randomized pilot **giả định** với 1.000 users mỗi nhóm, tỷ lệ confirmed≤24h đạt **67,0%** ở treatment so với **62,0%** control, chênh **+5,0 điểm phần trăm** (95% CI xấp xỉ **+0,81 đến +9,19pp**). Theo kịch bản 10.000 users, margin300.000 VND/confirmation tăng thêm và chi phí80 triệu VND, point estimate tương đương **+70 triệu VND** trước chi phí hỗ trợ phát sinh; ngưỡng hòa vốn là **+2,67pp**, nằm bên trong khoảng bất định của uplift. Đồng thời tỷ lệ users có contact hỗ trợ trong7 ngày là **5,8%** so với **4,2%**, tăng **+1,6pp**, vượt *review trigger* giả định **+1,0pp**. **Đề nghị** Product, Support và Finance kiểm nguồn/chi phí, nguyên nhân contact và thiết kế đánh giá tiếp với holdout, tiêu chí dừng và người phê duyệt trước ngày quyết định được thống nhất. Tất cả số liệu và ngưỡng trong đoạn là **hư cấu**.

### 11.2. Vì sao đoạn này hoạt động?

- **Câu đầu** trả lời quyết định: **chưa rollout toàn bộ**.
- Nêu điều kiện để thay đổi ý định, không chỉ nói “thêm dữ liệu”.
- Effect có **nhóm so sánh, denominator và đơn vị pp**.
- Khoảng bất định được ghi **xấp xỉ**, không giả chính xác tuyệt đối.
- Giá trị kinh tế có **scope + assumptions**, không gán thành lợi nhuận đã kiếm.
- Breakeven và guardrail **có thể làm đảo quyết định** nên xuất hiện sớm.
- Next step có **nhóm chịu trách nhiệm**, nhưng không bịa quyền phê duyệt cuối.
- Đoạn độc lập và có thể mở sang phụ lục phương pháp.

### 11.3. Nếu guardrail +1,0pp là hard gate thì sao?

Khi quy trình đã duyệt thực sự định nghĩa **bất kỳ point estimate >+1,0pp là no-go**, summary phải nói **“Chưa phê duyệt mở rộng vì điều kiện guardrail không đạt theo rule đã đặt”**. Không tự đề nghị rollout10% để né gate. Chỉ sau khi có quyết định cho phép pilot tiếp, thiết kế giám sát và trách nhiệm rõ mới có thể cân nhắc mở rộng có kiểm soát.

## 12. Bốn phiên bản câu đầu cho bốn tình huống quyết định

| Tình huống evidence | Câu mở đầu phù hợp |
|---|---|
| **Lợi ích rõ, mọi hard gate đạt** | “Đề nghị triển khai trong phạm vi X vì lợi ích Y vượt ngưỡng Z và các guardrails đã đạt, kèm theo theo dõi/rollback.” |
| **Có triển vọng, rủi ro chưa giải quyết** | “Chưa mở rộng toàn bộ; kết quả X thuận chiều nhưng chi phí/rủi ro Y chưa đạt mức chắc chắn cần thiết.” |
| **Không đủ bằng chứng để phân biệt** | “Chưa thể kết luận phương án A vượt B; khoảng ước lượng còn bao gồm cả tác động có hại và lợi ích có giá trị.” |
| **Dữ liệu không đáng tin** | “Tạm dừng dùng chỉ số X để quyết định; nguồn/cohort đang lỗi, cần phục hồi và đối soát trước khi khuyến nghị.” |

**Không chọn câu mở đầu theo mong muốn chính trị của stakeholder**; chọn theo điều mà evidence và constraints cho phép.

### 12.1. “Không có ý nghĩa thống kê” không đồng nghĩa không có tác động

Nếu CI rộng chứa0, cách viết đúng là **“chưa đủ độ chính xác để phân biệt các mức tác động liên quan”**, không mặc định “tính năng không có tác dụng”. Nếu mục tiêu là chứng minh không kém hơn/equivalence, cần thiết kế noninferiority/equivalence có margin được chốt **trước khi xem kết quả**, không dùng test khác rồi suy.

### 12.2. Khi dữ liệu hỏng, câu mở đầu vẫn phải trả lời

“**Chưa dùng dashboard doanh thu để chốt ngân sách hôm nay** vì chưa đối soát được returns/refunds và nguồn dữ liệu đang trễ; owner Data sẽ cập nhật trạng thái sau khi kiểm pipeline và Finance xác minh ledger.”

Đây là một **quyết định tạm hoãn có điều kiện**, không phải né tránh trách nhiệm.

## 13. Nêu bằng chứng đủ và đúng, không đếm số lượng biểu đồ

Executive summary thường chỉ cần những bằng chứng **thay đổi lựa chọn**:

1. **Outcome chính:** treatment/control và uplift tuyệt đối.
2. **Độ bất định:** CI/sensitivity và các giới hạn thiết kế.
3. **Economics:** giá trị theo đơn vị, chi phí, breakeven.
4. **Guardrails:** safety, support, quality hoặc fairness có thể chặn rollout.
5. **Action:** owner, test tiếp, quyết định cần người có thẩm quyền.

Đừng đưa vào mở đầu các metric không liên quan chỉ vì chúng “trông đẹp”. Ví dụ CTR của email nhắc có thể tăng mạnh, nhưng câu hỏi là **confirmed booking sau chi phí và rủi ro**. CTR chỉ là **driver/diagnostic**, không thay primary outcome.

### 13.1. Chuỗi lập luận từ claim đến nguồn

| Claim trong summary | Số hoặc bằng chứng | Câu hỏi kiểm |
|---|---|---|
| “Tỷ lệ xác nhận tăng” | 670/1000 vs620/1000 | Ngẫu nhiên hóa/ITT/cửa sổ24h đúng? |
| “Ước lượng uplift +5pp” | 0,67−0,62 | Có đúng mẫu số/denominator không? |
| “Chưa chắc đạt hòa vốn” | CI +0,81..+9,19; break-even+2,67 | CI và assumptions có phù hợp? |
| “Contact rate cao hơn” | 58/1000 vs42/1000 | Guardrail window 7d đủ maturity? |
| “Chưa rollout đại trà” | Constraint + evidence uncertainty | Quy tắc no-go/review trigger đã duyệt? |
| “Cần xác minh tiếp” | Missing costs, contact severity, external validity | Bước kiểm nào sẽ đổi quyết định? |

**Không trích “hệ thống cho biết”** làm nguồn nếu không xác định hệ thống, bảng, thời điểm chốt và metric version. Trong case học tập, ghi nguồn là **synthetic training data**, không hư cấu một data warehouse nội bộ.

## 14. Phân biệt bốn tầng ngôn ngữ: fact, estimate, hypothesis, recommendation

| Tầng | Ngôn ngữ đúng trong case | Tránh |
|---|---|---|
| **Fact trong dataset giả** | “Có 670/1.000 treatment users confirmed24h.” | “Khách của công ty tăng thật.” |
| **Estimate** | “Estimated ITT difference +5pp, CI…” | “Mọi user sẽ tăng conversion5pp.” |
| **Hypothesis** | “Contact rate tăng có thể phản ánh thông báo khó hiểu.” | “Thông báo gây khó hiểu” khi chưa kiểm |
| **Recommendation** | “Chưa rollout toàn bộ; kiểm guardrail và economics.” | “Dữ liệu tự động buộc phải chọn X.” |

### 14.1. Dùng động từ cho đúng mức chứng cứ

- **“Quan sát/ghi nhận”** cho số mô tả.
- **“Ước lượng/gợi ý/phù hợp với”** cho inference có uncertainty.
- **“Có thể do/giả thuyết”** cho cơ chế chưa chứng minh.
- **“Tác động nhân quả ước lượng”** khi thiết kế causal và assumptions đủ.
- **“Đề nghị/phê duyệt có điều kiện”** cho hành động của người có thẩm quyền.

Một cách kiểm: trước mỗi câu, hãy hỏi **“bằng chứng nào cho phép dùng động từ này?”**.

## 15. Viết con số có bối cảnh: năm quy tắc

1. **Unit:** user, booking start, order, revenue, profit, VND, phút hay lần?
2. **Denominator:** 670/1.000 người ở treatment, không chỉ “670 bookings”.
3. **Window/cohort:** confirmed trong24h; contacts trong7 ngày; trial 02–15/11/2026.
4. **Comparison:** control hay kỳ trước, cùng definition hay không?
5. **Uncertainty/quality:** CI, sample n, snapshot maturity, missing data và assumptions.

### 15.1. Khi phần trăm tương đối đánh lừa

Một tỷ lệ từ **1% lên2%** là **+1pp** nhưng **+100% tương đối**. Nếu chỉ ghi “tăng100%”, người đọc có thể đánh giá sai quy mô tuyệt đối. Ngược lại, từ62% lên67% là **+5pp**, không được viết +5% tương đối (đúng là khoảng+8,06%).

### 15.2. Khi độ chính xác ảo đánh lừa

“+5,000000pp” không đáng tin hơn “+5,0pp” khi SE≈2,14pp. Giữ đủ chữ số để kiểm lại, nhưng trình bày summary với precision **phù hợp nguồn và độ bất định**. Dùng 0,81..9,19pp như kết quả xấp xỉ, không khẳng định chính xác ở từng chữ số thập phân.

### 15.3. Không dùng icon/màu thay sự thật

Một thẻ KPI xanh chỉ vì treatment cao hơn control chưa có thông tin về **cost, guardrails và confidence**. Trạng thái “đủ căn cứ để triển khai” là một đánh giá có điều kiện, không phải tự động lấy dấu của uplift.

## 16. Kết cấu một trang: đọc được trong cuộc họp

Một **decision brief một trang** có thể gồm:

~~~text
EXECUTIVE SUMMARY / DECISION BRIEF — SYNTHETIC EXERCISE

CÂU HỎI: Có nên rollout nhắc xác nhận cho mọi user đủ điều kiện?
CÂU TRẢ LỜI: Chưa rollout đại trà; xác minh guardrail và hòa vốn.

EVIDENCE:
- Confirmed≤24h: Control 620/1000=62%; Treatment 670/1000=67%.
- ITT uplift: +5,0 điểm %; approximate 95% CI [+0,81; +9,19] pp.
- Contact≤7d: Control 42/1000=4,2%; Treatment 58/1000=5,8%.

BUSINESS CASE (GIẢ ĐỊNH, 10.000 USERS):
- Contribution/extra confirmed: 300k VND; cost80m VND.
- Net at +5pp: +70m VND before extra support costs.
- Break-even: +2,67pp. CI uplift crosses threshold.

RISK / LIMITS:
- Contact-rate point estimate +1,6pp; assumed review trigger +1,0pp.
- Unknown contact severity, incremental support costs, transportability.
- Pilot randomization/data quality assumed for teaching, not verified.

NEXT ACTION:
- Product/Support: investigate contacts and guardrail.
- Finance/Data: validate cost, margin, data and interval assumptions.
- Decision owner: agree next evaluation plan, go/no-go gates and date.
~~~

Một người đọc chỉ cần **phần đầu và khối risk** đã hiểu không nên phê duyệt đại trà ngay; phần dưới cho biết vì sao và ai làm tiếp. Sự khác biệt với dashboard là **summary đã đặt kết luận và hành động**, còn dashboard thường giúp tra cứu/truy vết số.

## 17. Bài học chỉnh sửa: từ “chúng tôi đã làm gì” sang “vậy nên làm gì”

### 17.1. Bản nháp kém — nhật ký phương pháp

> “Chúng tôi truy vấn dữ liệu hai tuần, dùng Python làm sạch, mô tả phân phối, kiểm giả định, tính chênh tỷ lệ, rồi xây các biểu đồ. Treatment có kết quả tốt hơn. Chúng tôi đề xuất kiểm tra thêm.”

Vấn đề:

- Câu trả lời cho **full rollout** đến cuối vẫn chưa rõ.
- Không có con số hoặc nhóm so sánh.
- “Tốt hơn” không nói outcome chính hay guardrail.
- “Kiểm tra thêm” không có owner, dữ liệu hoặc ngưỡng quyết định.
- Việc dùng Python không chứng minh độ tin cậy của dữ liệu.

### 17.2. Bản nháp kém — chỉ chọn số thuận chiều

> “Tỷ lệ xác nhận tăng 8,06%, tương ứng khoảng70 triệu VND giá trị, vì vậy nên triển khai ngay.”

Vấn đề:

- 8,06% là **tương đối**, thiếu 62%→67% và +5pp.
- 70 triệu là **net model point scenario**, không phải doanh thu đã kiếm.
- Chưa xét khoảng bất định, break-even, contacts, cost bổ sung.
- “Nên” không nói ai phê duyệt, liệu hard gate có đạt hay không.

### 17.3. Bản chỉnh tốt hơn

> “**Chưa mở rộng toàn bộ nhắc xác nhận.** Pilot giả định ghi nhận confirmed24h **67% ở treatment và 62% ở control** (+5pp; CI xấp xỉ +0,81..+9,19pp). Mô hình kinh tế tại point estimate cho net +70 triệu/10.000 users trước support costs, nhưng ngưỡng hòa vốn +2,67pp nằm trong khoảng bất định; tỷ lệ liên hệ hỗ trợ cũng cao hơn +1,6pp và kích hoạt review. Cần Product/Support kiểm nguyên nhân contact, Finance/Data xác nhận cost/margin và decision owner duyệt điều kiện thí điểm tiếp.”

So với hai bản trên, đoạn này **nói ngay quyết định hiện tại và vì sao**, đồng thời tránh biến một ước lượng thành sự chắc chắn.

## 18. Câu hỏi mô tả: summary không được gán nguyên nhân

**Mini-case mô tả độc lập** (không cộng vào pilot):

- Tuần A: **600 booking starts**, **240 confirmed24h** ⇒ **40,0%**.
- Tuần B: **400 booking starts**, **220 confirmed24h** ⇒ **55,0%**.
- Gộp: **460 confirmed / 1.000 starts** ⇒ **46,0%**.

Nếu có một dashboard chỉ hiển thị “AVG(40%,55%)=47,5%”, đó là **trung bình hai tỷ lệ tuần cùng trọng số**, không phải tỷ lệ xác nhận trên toàn1.000 starts. Executive summary nên nêu:

> “Trong hai cohort tuần **giả định**, tỷ lệ confirmed24h tính trên toàn 1.000 booking starts là **46,0%**; tỷ lệ từng tuần lần lượt 40,0% (240/600) và55,0% (220/400). Cần kiểm dữ liệu, mùa vụ và mix trước khi giải thích vì sao tuầnB cao hơn.”

### 18.1. Nếu câu hỏi kinh doanh là “có cần hành động?”

Nếu target hư cấu là **50% theo tổng starts** thì kết quả46% thấp hơn4pp. Executive summary có thể đề nghị **điều tra các đoạn funnel có quy mô lớn**, không tự xác định một nhóm người hoặc thay chính sách. Cần phân biệt **ngưỡng quản trị** với **mức khác biệt thống kê**.

### 18.2. Không gộp những mẫu khác nhau vì cùng tên metric

Nếu tuần A đo confirmed24h còn tuần B đo confirmed48h, phép tính460/1000 **không còn là tỷ lệ có ý nghĩa thống nhất**. Summary phải ghi structural break và ngừng so sánh trực tiếp cho tới khi chuẩn hóa định nghĩa.

## 19. Câu hỏi chẩn đoán: nêu quan sát, giả thuyết và bước kiểm

Khi business hỏi “Tại sao doanh thu giảm?”, một lỗi thường gặp là mở đầu:

> “Do nhóm người dùng mới kém chất lượng.”

Câu đó giả định cơ chế mà chưa có bằng chứng. Cấu trúc an toàn:

1. **Quan sát đã xác minh:** doanh thu giảm trong kỳ nào, mức nào, denominator?
2. **Phân rã:** thay đổi do số đơn, giá trị trung bình, mix, returns, FX hay tracking?
3. **Giả thuyết:** cơ chế nào phù hợp với số liệu, còn khác biệt không giải thích được?
4. **Kiểm chứng:** phân tích và thiết kế nào có thể xác định nguyên nhân?
5. **Quyết định tạm thời:** có hành động reversible nào an toàn lúc chưa biết không?

### 19.1. Câu mở đầu minh họa

> “**Chưa đủ chứng cứ kết luận doanh thu giảm do chất lượng người dùng mới.** Phân rã mô tả cho thấy phần giảm tập trung ở số đơn từ kênh X, nhưng cần đối soát tracking, hoàn tiền và thay đổi mix trước khi đổi ngân sách. Đề nghị giữ mức chi hiện tại trong giai đoạn kiểm số, rồi cập nhật lựa chọn sau khi phân tích có kiểm soát.”

**Không tự lấy con số giả về các kênh của một doanh nghiệp** nếu yêu cầu thực không có dữ liệu; đoạn trên là **mẫu cấu trúc diễn đạt**, không phải kết luận thực tế.

## 20. Câu hỏi dự báo: kết luận phải có phân vị, năng lực và thời điểm

**Mini-case dự báo độc lập**, mọi con số do bài học đặt:

- Dự báo monthly confirmed bookings kỳ tới:
  - **P10 = 7.800**,
  - **P50 = 9.000**,
  - **P90 = 10.500**.
- Năng lực phục vụ được giả định **9.400 bookings/tháng**.
- Mô hình đã backtest hay calibration chưa? **Chưa có thông tin**.
- Đây là **phân vị giả định của predictive distribution**, không là ước lượng thực.

Một executive summary đúng:

> “**Nên chuẩn bị phương án mở rộng capacity có thể kích hoạt theo nhu cầu, chưa cam kết tăng cố định.** Kịch bản dự báo hư cấu có median9.000 bookings/tháng so với capacity9.400; P90 là10.500, cao hơn capacity **1.100**. Cần xác minh calibration, chi phí capacity và ngưỡng thiếu hụt chấp nhận được trước khi đặt thêm năng lực.”

### 20.1. Điều không được suy từ ba phân vị

Không thể tính chính xác **xác suất nhu cầu vượt9.400** chỉ từ P10/P50/P90. Biết 9.400 nằm giữa median9.000 và P90 10.500 không cho phép khẳng định “có30% nguy cơ thiếu chỗ”. Muốn P(demand>9.400) phải có predictive CDF phù hợp hoặc mô hình/phân phối giả định được kiểm.

### 20.2. Dự báo khác suy luận nhân quả

Một forecast có thể giúp chuẩn bị capacity nhưng không cho biết **tăng quảng cáo** có gây tăng demand hay không. Summary không được biến một kịch bản forecast thành hiệu quả của một can thiệp.

## 21. Câu hỏi tài chính: dùng contribution, không tự gọi GMV là lợi nhuận

Một khoản GMV lớn chưa chắc tạo giá trị ròng. Khi đề xuất đầu tư, executive summary nên có:

- **Metric tài chính hợp lệ:** revenue net/refunds, contribution margin, incremental cost, profit, cashflow.
- **Horizon** và thời điểm chi/thu.
- **Baseline/counterfactual**.
- **Ngưỡng hòa vốn** và assumptions cost.
- **Worst realistic scenario** hoặc stress case.
- **Constraints:** cash, capacity, legal, quality, operational.
- **Chỉ số phi tài chính cần bảo vệ**.

Trong case chính, **300.000 VND** là contribution margin **giả định trên một confirmation thật sự tăng thêm**, không phải giá trị booking/GMV. Chi phí80 triệu **chưa chứa support costs bổ sung**. Một summary gọi net+70 triệu “lợi nhuận chắc chắn” sẽ bỏ qua cả estimation uncertainty và cost uncertainty.

### 21.1. Tính economics không thay dữ liệu nhân quả

Ngay cả công thức net hoàn toàn chính xác, nếu uplift là **khác biệt tự chọn** chứ không phải causal estimate đủ tin cậy, giá trị kinh tế của can thiệp sẽ không được xác định tốt. Analyst cần tách **chất lượng uplift estimate** khỏi **chất lượng margin/cost estimate**.

## 22. Câu hỏi có kết quả bất lợi hoặc chưa rõ

Một executive summary có căn cứ vẫn có thể đưa ra quyết định:

- **Không triển khai** nếu hiệu ứng bất lợi vượt ngưỡng chịu đựng và evidence đủ.
- **Tạm dừng** nếu data quality bị lỗi và có nguy cơ sai quyết định.
- **Thu thập thêm** nếu CI bao gồm cả kết quả tốt đáng giá và kết quả tệ đáng kể.
- **Giữ hiện trạng** nếu chi phí thông tin bổ sung lớn hơn giá trị dự kiến của việc đổi quyết định.
- **Cho pilot có điều kiện** khi hard gates đạt và rollback/monitoring được phép.
- **Loại phương án** nếu vi phạm safety/privacy constraint, dù ROI point estimate cao.

### 22.1. “Không có kết quả đáng kể” vẫn cần effect và interval

Bản kém: “Test không có ý nghĩa, không có gì thay đổi.”

Bản tốt hơn:

> “Chưa đủ độ chính xác để phân biệt lợi ích nhỏ với không có tác động trên outcome chính; khoảng ước lượng vẫn bao gồm cả các mức lợi/hại liên quan đến quyết định. Đề nghị giữ hiện trạng trong khi xác nhận thiết kế và ngưỡng giá trị trước đợt đánh giá tiếp.”

Nếu phân tích thật chưa có estimate/CI, không được tự điền số; summary có thể nói **“chưa có chứng cứ đủ tin cậy”** và trình bày kế hoạch thu thập phù hợp.

## 23. Ngôn ngữ về mức tin cậy: nói đúng điều mô hình hỗ trợ

| Điều thấy | Có thể nói | Không tự nói |
|---|---|---|
| A có rate cao hơn B trong sample | A cao hơn B **trong dữ liệu quan sát** | A chắc chắn gây ra cải thiện |
| Randomized ITT estimate dương | Ước lượng tác động assignment dương nếu assumptions hợp lệ | Mọi người dùng đều được lợi |
| 95% CI nằm trên0 | Khoảng tương thích với các mức tăng dương theo phương pháp | Lợi nhuận chắc chắn dương |
| 95% CI cắt breakeven | Giá trị kinh tế còn chưa xác định đủ với cost assumptions | 95% khả năng lãi |
| Guardrail estimate tăng | Có tín hiệu rủi ro cần review | Có bằng chứng chắc chắn gây hại |
| Forecast P90 vượt capacity | Có kịch bản high-demand vượt khả năng | 90% sẽ quá tải |
| Data ingestion bị gián đoạn | Metric có thể stale/underreported | Doanh nghiệp thật sự giảm |

### 23.1. Khoảng tin cậy và hypothesis testing không thay chiến lược

Ngay cả khi có một p-value nhỏ, **vấn đề kinh doanh** vẫn đòi hỏi so với cost, risk appetite, fairness và feasibility. Một hiệu ứng nhỏ có thể “significant” ở n rất lớn nhưng không đáng chi phí; một CI rộng có thể chứa tác động quan trọng cần nhiều data hơn.

### 23.2. Từ xác suất tới cách viết

Khi có credible interval Bayesian, cần ghi prior/model assumptions và gọi đúng **credible interval**, không trộn với frequentist confidence interval. Khi có prediction interval, nói về **giá trị của outcome trong quan sát tương lai**, không diễn giải như CI của trung bình. Khi có multiple tests, nêu liệu inference đã điều chỉnh hoặc exploratory; summary không được chọn chỉ một nhóm đạt significance để kể câu chuyện.

## 24. Thiết kế chart và tiêu đề theo câu trả lời

Biểu đồ trong summary nên **chứng minh thông điệp**, không chỉ làm trang đẹp.

### 24.1. Chart tốt cho case chính

| Nhiệm vụ | Visual thích hợp | Yếu tố phải hiển thị |
|---|---|---|
| So rate primary outcome | Dot plot/two bars + CI cho chênh | 62% vs67%, n1.000 mỗi nhóm |
| Đánh giá breakeven | Trục uplift với CI và đường ngưỡng | +0,81..+9,19pp, threshold+2,67pp |
| Xem guardrail | Rate comparison và uncertainty | 4,2% vs5,8%, rule trigger+1,0pp |
| Economics | Scenario table point/lower/upper | Cost/margin/horizon assumptions |
| Quyết định | Decision matrix: full rollout/holdout/more test | Constraints và next owner |

### 24.2. Action title thay vì title trung tính

- Kém: **“Kết quả thử nghiệm”**.
- Tốt: **“Confirmed24h cao hơn +5pp, nhưng chưa rõ đạt hòa vốn với đủ độ tin cậy”**.
- Kém: **“Hình 3: Support contacts”**.
- Tốt: **“Contact rate cao hơn +1,6pp ở treatment: cần review trước mở rộng”**.
- Kém: **“Phân tích doanh thu theo tháng”**.
- Tốt: **“Doanh thu giảm chủ yếu từ số đơn; phần ảnh hưởng do tracking đang xác minh”** *chỉ khi dữ liệu xác minh hỗ trợ câu đó*.

**Tiêu đề chart phải là một claim có thể truy ngược số liệu.** Một title khẳng định nhân quả cần bằng chứng nhân quả chứ không chỉ chart.

### 24.3. Dùng màu như tín hiệu thứ hai

Đừng chỉ tô xanh treatment 67% và đỏ control62%; người xem cần biết cách so, CI và guardrail. Dùng label, line, shape, units và chú thích cho người không phân biệt màu. Không dùng trục bị cắt để khuếch đại sự khác biệt nhỏ mà không cung cấp ngữ cảnh.

## 25. Source, as-of, metric contract và người chịu trách nhiệm

Một summary đủ tin cậy phải cho phép người khác **tái lập hoặc đánh giá lại claims**.

| Metadata | Ví dụ hư cấu của case |
|---|---|
| Source | Synthetic randomized-pilot teaching table |
| Assignment unit | Unique user |
| Observation | First eligible booking start/user |
| Primary | Valid confirmed≤24h |
| Guardrail | ≥1 support contact≤7d |
| Trial period | 02–15/11/2026 |
| As-of | 25/11/2026 09:00 +07 |
| Analysis | ITT, two-proportion independent normal CI |
| Semantic definitions | Rate trên eligible assigned users, cùng groups |
| Economic model | 10k eligible, margin300k, cost80m, excludes additional support costs |
| Data/decision owner | Vai trò cần được tổ chức thực tế điền, **không tự bịa** |
| Limitation | Synthetic; unverified design, data, external validity |

### 25.1. Cách trích nguồn trong memo thật

Có thể dùng:

> “Nguồn: [dataset/catalog link và version], đã đối soát với [canonical model], snapshot [date + timezone], SQL/notebook [revision], metric definition [ID], owner [role].”

Các dấu ngoặc ở trên là **vị trí phải điền bằng bằng chứng có thật**, không được điền một URL hoặc data warehouse đoán mò.

### 25.2. Nếu source chưa chắc chắn

Một bản tóm tắt có thể vẫn hữu ích nếu minh bạch:

> “Kết quả sơ bộ chưa dùng để phê duyệt vì chưa đối soát tỷ lệ missing events và cohort maturity. Dự kiến quyết định sau khi data owner hoàn tất kiểm nguồn.”

Không nên khẳng định mức độ tin cậy bằng cách “chúng tôi đã dùng Python/SQL” thay vì provenance.

## 26. Kỹ thuật ba tầng: evidence → inference → action

~~~mermaid
flowchart TD
    D["Dữ liệu có contract và nguồn"] --> E["Evidence: 620/1000 vs670/1000"]
    E --> I["Inference: ITT +5pp, CI +0.81..+9.19"]
    I --> C["Context: breakeven+2.67pp, contact risk"]
    C --> A["Action: chưa full rollout; kiểm guardrail và cost"]
    A --> O["Owner, timeline, feedback loop"]
~~~

Với mọi câu trong executive summary, xác định nó thuộc tầng nào:

- **Evidence:** số quan sát, timestamps, denominators.
- **Inference:** kết luận thống kê/causal có giả định.
- **Action:** lựa chọn, chi phí–rủi ro, quản trị.

Một phát hiện như “chênh +5pp” không tự chứa “nên triển khai”, vì giữa chúng còn economics, safety, operational capacity và constraint.

### 26.1. Kiểm tra tính đảo chiều

Giả sử margin thực chỉ **150.000 VND** thay vì300.000: ngưỡng hòa vốn với cost80 triệu và10.000 eligible users trở thành **+5,33pp**, **cao hơn point estimate +5pp**, và net tại +5pp =500×150k−80m=**−5 triệu VND**. Nếu margin giảm một nửa, summary phải **đổi khuyến nghị/đánh giá economics**, không giữ câu “point estimate mang lại +70 triệu”.

Đây là **mini-sensitivity case thay margin**, không cộng thêm với assumptions case gốc. Nó minh họa tại sao khuyến nghị cần **trigger cập nhật**.

## 27. Viết cho từng người nhận mà không thay sự thật

| Người nhận | Cần thấy trước | Nên đưa xuống phụ lục |
|---|---|---|
| Executive | Quyết định, impact, risk, owner, timing | SQL chi tiết, từng biến mô hình |
| Product manager | Metric/guardrails, rollout option, segment hypotheses | Hệ thống ingestion không liên quan |
| Finance | Contribution/cost, break-even, sensitivity, uncertainty | Diagnostic chart không ảnh hưởng giá trị |
| Support/Operations | Contact rate, severity, handling capacity, stop rule | Phương pháp CI đầy đủ |
| Analyst/DS | Estimand, design, sample, assumptions, reproducibility | Lời dẫn dài về tầm quan trọng của analytics |

**Không được thay rate +5pp thành +10pp** chỉ vì một người đọc thích số lớn. Có thể thay cách sắp xếp và chi tiết phù hợp vai trò, nhưng **tính chính xác, uncertainty và rủi ro ảnh hưởng quyết định phải nhất quán**.

### 27.1. Trình bày bất lợi theo đúng vai trò

Với Support, guardrail contact+1,6pp có thể đặt ngay câu thứ hai. Với Finance, economics break-even có thể đặt câu thứ hai. Với Executive, câu đầu vẫn là **chưa full rollout** và câu kế tiếp tóm cả hai rủi ro. Không che số bất lợi ở bản gửi một stakeholder.

## 28. Thông điệp 1 câu, 5 câu và 1 trang

### 28.1. Phiên bản một câu

> **“Chưa triển khai nhắc xác nhận đại trà: pilot giả định ước lượng tăng confirmed24h +5,0pp (CI +0,81..+9,19pp), nhưng breakeven +2,67pp còn nằm trong khoảng bất định và contact hỗ trợ cao hơn +1,6pp.”**

Một câu này trả lời ngay quyết định và hai rủi ro chính. Nếu không có chỗ ghi nguồn/assumptions, nên thêm link hoặc chú thích “synthetic educational case” ngay bên cạnh.

### 28.2. Phiên bản năm câu

1. **Đề nghị chưa mở rộng toàn bộ nhắc xác nhận** cho tới khi xác minh guardrail và economics.
2. Pilot giả định cho thấy confirmed≤24h 67% treatment so62% control (+5pp; khoảng95% xấp xỉ +0,81..+9,19pp) trên1.000 user mỗi nhóm.
3. Với margin300k/extra confirmation và cost80m/10k users, net tại point estimate là +70m, nhưng ngưỡng hòa vốn +2,67pp có thể không đạt dưới phần bất định của effect.
4. Contact≤7d ở treatment5,8% so control4,2% (+1,6pp), kích hoạt ngưỡng review +1,0pp giả định; tác động hỗ trợ và chi phí bổ sung chưa được đánh giá đủ.
5. Product/Support/Finance/Data cần xác minh nguồn, nguyên nhân contacts, assumptions và điều kiện go/no-go; người phê duyệt sẽ quyết sau review.

### 28.3. Phiên bản một trang

Dùng khung đã trình bày ở mục16. Bản một trang có thể thêm *decision alternatives*:

| Phương án | Lợi ích | Rủi ro/chưa rõ | Điều kiện |
|---|---|---|---|
| **Full rollout ngay** | Có thể hưởng uplift nhanh nếu effect chuyển được | CI chứa dưới breakeven; contact review chưa xong | **Không đề nghị hiện tại** |
| **Giữ hiện trạng + đánh giá thêm** | Bảo vệ guardrail, thu thêm thông tin | Chậm cơ hội nếu effect thật lớn | Có kế hoạch, deadline, owner |
| **Pilot mở rộng có kiểm soát** | Kiểm external validity/cost/contacts | Vẫn làm phát sinh impact; cần consent/rollback | Chỉ nếu không vi phạm hard gate và được duyệt |
| **Dừng hẳn** | Không phát sinh campaign cost/risk | Có thể bỏ lỡ lợi ích | Cần biết risk/expected value của việc dừng |

Tại đây summary không thay **quyền phê duyệt**, và không xem rollout có kiểm soát là hành động mặc định được phép. Nó chỉ hiển thị các lựa chọn cần đánh giá.

## 29. Chất lượng câu đầu: ba phép kiểm biên tập

### 29.1. Answer-first test

Đọc **chỉ câu đầu**, người ngoài dự án có thể trả lời “nên làm gì?” không? Nếu không, câu mở đầu cần viết lại.

### 29.2. Counterevidence test

Trong 5 câu đầu có nêu yếu tố **mạnh nhất chống lại khuyến nghị** không? Với case chính, đó là **contact guardrail và uncertainty so với break-even**. Nếu summary chỉ ghi uplift, nó chưa cân bằng.

### 29.3. Falsifiability/reversal test

Người đọc có biết **điều kiện nào khiến bạn đổi ý** không? Chẳng hạn:

- Nếu xác minh incremental contact cost cao ⇒ net value thấp hơn, có thể dừng.
- Nếu pilot lớn/được thiết kế đúng cho thấy effect đáng tin dưới break-even ⇒ không mở rộng.
- Nếu kiểm định tiếp cho thấy guardrail đạt và effect/ROI đủ vững ⇒ có thể trình phê duyệt rollout.
- Nếu phát hiện tracking sai/nhóm không cân bằng ⇒ thu hồi kết luận.
- Nếu capacity không đủ cho tăng booking ⇒ yêu cầu kế hoạch vận hành, không ngoại suy tuyến tính.

**Một summary không cần đưa toàn bộ danh sách này**, nhưng phải làm rõ trigger quan trọng nhất.

## 30. Cách tổ chức “headline → so what → now what”

### 30.1. Headline

Thể hiện một ý có căn cứ, ví dụ “Confirmed24h có uplift dương nhưng chưa đủ điều kiện full rollout”.

### 30.2. So what?

Giải thích vì sao số đó **quan trọng về mặt quyết định**:

- +5pp là effect tại point estimate.
- Break-even +2,67pp và CI lower +0,81pp khiến net uncertainty lớn.
- Contact +1,6pp kích hoạt review trigger.
- Data quality/design mới chỉ là assumptions trong case.

### 30.3. Now what?

Nêu **action có thể giao**:

- Product/Support phân loại contacts theo severity và chi phí.
- Finance xác minh margin và campaign costs.
- Data/Experiment owner kiểm assignment, ITT, event validity, CI/guardrail method.
- Decision owner định go/no-go threshold và mốc xem lại.
- Nếu được duyệt thử tiếp: giữ holdout, stop/rollback rules, thời gian theo dõi.

Một bản tóm tắt chỉ có **“so what?”** mà không có **“now what?”** thường không giúp ra quyết định. Một bản chỉ có “now what?” nhưng thiếu bằng chứng là một lời yêu cầu thiếu cơ sở.

## 31. So sánh observed data, inference và scenario model

| Con số | Nó thực sự là gì? | Có thể kết luận? |
|---|---|---|
| 620 và670 | Counts do bài tạo | Nhóm nào có số xác nhận nhiều hơn |
| 62% vs67% | Sample rates trong pilot giả | Chênh sample +5pp |
| 95% CI +0,81..+9,19pp | Inference theo assumptions Wald | Các effect sizes tương thích với phương pháp |
| 300k margin/confirmation | Assumption tài chính | Chỉ để dựng kịch bản |
| 80m cost/10k users | Assumption tài chính | Chỉ để dựng kịch bản |
| +70m net at point | Scenario calculation | Không là profit đã đo |
| +1,6pp contact | Sample guardrail difference | Cần đánh giá rủi ro/uncertainty |
| “Không full rollout” | Khuyến nghị có điều kiện | Cần business/risk approval |

### 31.1. Tránh ngụy biện “một con số chính xác kéo theo một kết luận chắc chắn”

Công thức \(10000\times0,05\times300000-80000000\) đúng đến đồng cuối cùng **nếu các đầu vào đúng**, nhưng các đầu vào lại có thể rất bất định. Độ chính xác tính toán **không nâng cấp chất lượng chứng cứ**.

### 31.2. Tránh đếm hai lần lợi ích hoặc chi phí

Nếu một confirmed booking tăng thêm dẫn tới 300k contribution margin **đã trừ** variable support cost, thì không trừ lại cùng khoản. Nếu cost80m **chưa trừ** support contacts phát sinh, phải ghi rõ và đưa sensitivity. Summary nên bám một **unit-economics contract** nhất quán.

## 32. Nguy cơ thiên lệch trong quá trình viết

Một executive summary có thể sai ngay cả khi mọi số đúng, vì **cách chọn và sắp xếp** không cân bằng:

- **Selection/cherry-picking:** chỉ nêu phân khúc tăng mạnh.
- **Confirmation bias:** tìm giả thuyết ủng hộ rollout rồi bỏ bằng chứng trái.
- **Outcome switching:** thay primary KPI sau khi xem kết quả.
- **Survivorship bias:** chỉ phân tích người hoàn tất booking.
- **Post-treatment conditioning:** lọc trên hành vi do treatment ảnh hưởng.
- **Base-rate neglect:** chỉ nói +8% mà không nói baseline62%.
- **Uncertainty suppression:** xóa khoảng CI vì làm slide rối.
- **False causality:** nói “do chiến dịch” từ dữ liệu trước–sau.
- **False precision:** đưa kịch bản tiền như forecast chính xác tới đồng.
- **Incentive framing:** chọn cách ghi giúp một đội “đạt target” dù đo không đổi.
- **Data-quality laundering:** coi notebook chạy thành công là data đã hợp lệ.
- **Risk burial:** đặt support contact tăng ở phụ lục trang22.

### 32.1. Cách chống thiên lệch

Viết bản **claim–evidence table** trước khi rút gọn, yêu cầu reviewer độc lập thử tìm bằng chứng đối lập, kiểm pre-specification nếu có experiment, ghi cả outcomes bất lợi đáng kể, và tránh kết luận mạnh hơn thiết kế.

### 32.2. Chống “proof by dashboard”

Một biểu đồ đẹp/BI đã certified không tự chứng minh causal identification, margin hay kết luận rollout. Executive summary cần nguồn **data/analysis/decision rules**, không chỉ screenshot.

## 33. Bài tập chuyển đổi câu khẳng định

| Câu quá mạnh/mơ hồ | Bản thay thế có căn cứ |
|---|---|
| “Tính năng tăng booking 8%.” | “Trong pilot giả định, confirmed24h treatment67% so control62% (+5pp; +8,06% tương đối).” |
| “Test chắc chắn hiệu quả.” | “Ước lượng ITT tăng +5pp; CI xấp xỉ +0,81..+9,19pp dưới assumptions nêu rõ.” |
| “Kết quả sẽ lãi70 triệu.” | “Kịch bản10k users cho net +70m ở point estimate, trước support costs chưa tính.” |
| “Không có vấn đề hỗ trợ.” | “Contact≤7d cao hơn1,6pp trong sample và cần review.” |
| “Cần phân tích thêm.” | “Support xác minh contacts; Finance xác minh margin; Data kiểm tracking; owner quyết với gates đã chốt.” |
| “Có bằng chứng hỗ trợ gây giảm conversion.” | “Chưa có design chứng minh quan hệ nhân quả giữa contact và confirmed24h.” |
| “Rủi ro thấp vì CI dương.” | “CI của uplift vẫn chứa dưới break-even và không bao gồm cost/guardrail uncertainty.” |
| “Đến tháng sau doanh thu chắc chắn tăng.” | “Chưa có forecast/calibration hoặc validation để ngoại suy effect sang tháng sau.” |
| “Khu vực Nam kém hiệu quả.” | “Cần xem numerator/denominator, sample size, mix và data quality trước khi gắn trách nhiệm.” |
| “Số trên dashboard xanh là đủ.” | “Cần kiểm KPI definition, as-of, guardrails và owner trước khi quyết định.” |

### 33.1. Sử dụng từ “do”, “nhờ” và “khiến”

Chỉ nên dùng các từ này khi bằng chứng **có khả năng nhận diện causal effect**, với assumptions/estimand phù hợp. Ngay cả randomized pilot cũng cần tránh interference, noncompliance interpretation và missing outcomes. Với observational analysis, dùng “đi kèm”, “quan sát thấy”, “liên quan đến” cho đến khi có thiết kế đủ thuyết phục.

### 33.2. Sử dụng từ “chắc chắn”, “đảm bảo”

Thông thường không dùng cho dự báo/ước lượng thống kê. Có thể nói chắc chắn về **một phép tính trên dataset đã nêu**, ví dụ “620/1000=62%”, nhưng không suy thành “mọi kỳ sau sẽ tăng”.

## 34. Notebook Python: dựng bảng kết quả hư cấu và kiểm tính nhất quán

Các đoạn mã tiếp theo **chỉ là ví dụ để người học tự chạy**, không truy xuất hệ thống thật và **chưa được thực thi trong quá trình viết bài**. Chúng sử dụng pandas/NumPy, cần chạy tuần tự vì các biến ở phần sau phụ thuộc phần trước. Không yêu cầu dữ liệu ngoài.

### 34.1. Bảng theo nhóm phân công ITT

~~~python
import numpy as np
import pandas as pd

pilot = pd.DataFrame(
    [
        (
            "Control",
            1000, 620, 42,
        ),
        (
            "Treatment",
            1000, 670, 58,
        ),
    ],
    columns=[
        "group",
        "eligible_assigned_users",
        "confirmed_within_24h",
        "contact_within_7d",
    ],
)

assert pilot["group"].is_unique

assert set(pilot["group"]) == {
    "Control", "Treatment"
}

numerators = pilot[
    ["confirmed_within_24h", "contact_within_7d"]
]
denominator = pilot["eligible_assigned_users"]

assert denominator.gt(0).all()
assert numerators.ge(0).all().all()
assert numerators.le(denominator, axis=0).all().all()

assert (
    pilot["eligible_assigned_users"].sum()
) == 2000

assert (
    pilot["confirmed_within_24h"].sum()
) == 1290

assert (
    pilot["contact_within_7d"].sum()
) == 100

pilot["confirmed_rate"] = (
    pilot["confirmed_within_24h"]
    / pilot["eligible_assigned_users"]
)

pilot["contact_rate"] = (
    pilot["contact_within_7d"]
    / pilot["eligible_assigned_users"]
)

print(pilot.to_string(index=False))
~~~

Hai outcomes có **mẫu số group user** vì case lấy một first eligible booking start/user và không có user lặp. Nếu một người có nhiều bookings, booking-level versus user-level rate phải được định nghĩa lại; không dùng hai denominator khác nhau mà vẫn gọi là cùng KPI.

### 34.2. Truy cập số theo tên nhóm, không theo thứ tự hàng

~~~python
by_group = pilot.set_index("group")

n_control = int(
    by_group.loc[
        "Control", "eligible_assigned_users"
    ]
)

n_treatment = int(
    by_group.loc[
        "Treatment", "eligible_assigned_users"
    ]
)

p_control = float(
    by_group.loc[
        "Control", "confirmed_rate"
    ]
)

p_treatment = float(
    by_group.loc[
        "Treatment", "confirmed_rate"
    ]
)

assert n_control == n_treatment == 1000
assert np.isclose(p_control, 0.62)
assert np.isclose(p_treatment, 0.67)
~~~

**Không tự sort alphabet rồi dùng hàng 0 = treatment** trong mọi dữ liệu mới; join/lookup bằng group ID giúp giảm lỗi đổi dấu của effect.

## 35. Notebook: effect tuyệt đối, tương đối và CI

~~~python
effect_rate = p_treatment-p_control
effect_pp = 100*effect_rate

relative_effect_pct = (
    100*(p_treatment/p_control-1)
)

se_effect = np.sqrt(
    p_treatment*(1-p_treatment)/n_treatment
    + p_control*(1-p_control)/n_control
)

z_approx = 1.96

ci_low = effect_rate-z_approx*se_effect
ci_high = effect_rate+z_approx*se_effect

assert np.isclose(effect_rate, 0.05)
assert np.isclose(effect_pp, 5.0)

assert np.isclose(
    relative_effect_pct, 8.064516129032258
)

assert np.isclose(
    100*se_effect, 2.1370540470,
    atol=1e-8,
)

assert np.isclose(
    100*ci_low, 0.8113740678,
    atol=1e-8,
)

assert np.isclose(
    100*ci_high, 9.1886259322,
    atol=1e-8,
)

print({
    "control_pct": p_control*100,
    "treatment_pct": p_treatment*100,
    "effect_pp": effect_pp,
    "relative_pct": relative_effect_pct,
    "CI95_approx_pp": (
        ci_low*100, ci_high*100
    ),
})
~~~

Công thức **unpooled Wald CI** là minh họa có assumptions: assignment nhóm độc lập, outcomes Bernoulli theo unique users, không bị phân tầng/cluster hoặc adaptive stopping, không thiếu dữ liệu. Với trial stratified/clustered hoặc nhiều covariates, nên sử dụng estimator/SE phù hợp protocol. Với tỷ lệ rất gần0/1 hoặc n nhỏ, Wald interval có thể kém; dùng phương pháp tốt hơn (Newcombe/Wilson/score, bootstrap phù hợp design) khi triển khai.

### 35.1. Tự kiểm câu chữ bằng numbers

Nếu một draft ghi **“+8,06 điểm phần trăm”** thay vì **“+8,06% tương đối”**, người kiểm có thể so số:

~~~python
assert np.isclose(
    p_treatment - p_control,
    0.05,
)

assert np.isclose(
    p_treatment / p_control - 1,
    0.08064516129032258,
)
~~~

Hai phép tính trả lời **hai câu hỏi**, không được chọn một giá trị lớn hơn để làm headline mà giấu baseline.

## 36. Notebook: rủi ro hỗ trợ và cách viết có giới hạn

~~~python
g_control = float(
    by_group.loc["Control", "contact_rate"]
)

g_treatment = float(
    by_group.loc["Treatment", "contact_rate"]
)

contact_effect = g_treatment-g_control
contact_effect_pp = 100*contact_effect

se_contact = np.sqrt(
    g_treatment*(1-g_treatment)/n_treatment
    + g_control*(1-g_control)/n_control
)

contact_ci_low = (
    contact_effect-1.96*se_contact
)

contact_ci_high = (
    contact_effect+1.96*se_contact
)

assert np.isclose(g_control, 0.042)
assert np.isclose(g_treatment, 0.058)
assert np.isclose(contact_effect_pp, 1.6)

assert np.isclose(
    100*se_contact,
    0.9740225870,
    atol=1e-8,
)

print({
    "contact_diff_pp": contact_effect_pp,
    "contact_CI95_approx_pp": (
        100*contact_ci_low,
        100*contact_ci_high,
    ),
})
~~~

Khoảng minh họa cho contact difference xấp xỉ:

\[
1,6\pm1,96(0,974)
\approx\boxed{[-0,31;\;+3,51]\text{ pp}}.
\]

Nó **bao gồm 0**, nên không tự tuyên bố đã xác nhận có tác động làm tăng contacts. Nhưng **rule review giả định** dựa trên point estimate +1,0pp vẫn có thể kích hoạt, vì quyết định quản trị và kiểm định thống kê không cùng một quy tắc.

### 36.1. Thêm dữ liệu nào khiến guardrail dễ giải thích?

- Tỷ lệ contacts theo severity/category; repeated contacts và chi phí mỗi case.
- Tỷ lệ nội dung thông báo gây hiểu nhầm so với các vấn đề hệ thống.
- Các contact events có liên hệ trực tiếp với booking start hay không.
- Timestamps, data-lag, unique user IDs và completeness.
- Tỷ lệ ticket được giải quyết đúng SLA và trải nghiệm khách.
- Heterogeneity theo user/device/region **nếu có đủ sample, quyền và kế hoạch kiểm**.
- Quy trình tách observed association khỏi mechanism claim.

### 36.2. Khi rule là hard guardrail

~~~python
review_trigger_pp = 1.0

requires_review = (
    contact_effect_pp > review_trigger_pp
)

assert requires_review is True

# Nếu rule được phê duyệt là hard no-go:
hard_gate_passed = not requires_review

assert hard_gate_passed is False
~~~

Chỉ dùng biểu thức trên nếu **chính sách thật sự quy định hard gate theo point estimate**. Nếu rule là safety-critical threshold với độ trễ và CI riêng, implementation phải phản ánh policy đó, không chọn lại sau khi xem kết quả.

## 37. Notebook: mô hình kinh tế và ngưỡng đảo quyết định

~~~python
eligible_rollout_users = 10_000
margin_per_extra_confirmation_vnd = 300_000
campaign_cost_vnd = 80_000_000

extra_confirmations_point = (
    eligible_rollout_users*effect_rate
)

gross_contribution_point_vnd = (
    extra_confirmations_point
    * margin_per_extra_confirmation_vnd
)

net_point_vnd = (
    gross_contribution_point_vnd
    - campaign_cost_vnd
)

break_even_rate = (
    campaign_cost_vnd
    / (
        eligible_rollout_users
        * margin_per_extra_confirmation_vnd
    )
)

break_even_pp = 100*break_even_rate

assert np.isclose(
    extra_confirmations_point, 500
)

assert np.isclose(
    gross_contribution_point_vnd, 150_000_000
)

assert np.isclose(
    net_point_vnd, 70_000_000
)

assert np.isclose(
    break_even_pp, 8/3,
)

assert ci_low < break_even_rate < ci_high

print({
    "point_extra_confirmations":
        extra_confirmations_point,
    "net_point_vnd": net_point_vnd,
    "break_even_pp": break_even_pp,
})
~~~

Kết quả “CI chứa breakeven” **không** đồng nghĩa xác suất dự án lỗ50%. Khoảng CI không cung cấp trực tiếp xác suất hậu nghiệm và còn không phản ánh uncertainty trong margin/cost/capacity.

### 37.1. Biến đổi tuyến tính interval vào money scenario

~~~python
def net_scenario(
    uplift,
    users=10_000,
    margin=300_000,
    cost=80_000_000,
):
    return (
        users*uplift*margin - cost
    )


net_lower_scenario = net_scenario(ci_low)
net_upper_scenario = net_scenario(ci_high)

assert np.isclose(
    net_lower_scenario,
    -55_658_777.96636398,
    atol=1e-4,
)

assert np.isclose(
    net_upper_scenario,
    195_658_777.966364,
    atol=1e-4,
)

print({
    "lower_effect_scenario_vnd":
        net_lower_scenario,
    "point_scenario_vnd": net_point_vnd,
    "upper_effect_scenario_vnd":
        net_upper_scenario,
})
~~~

**Không đặt tên kết quả này là `business_profit_CI95`**. Đây là *scenario range induced by effect CI under fixed economic assumptions*, không phải predictive interval cho dòng tiền.

### 37.2. Thử margin thấp hơn

~~~python
lower_margin = 150_000

net_with_lower_margin = net_scenario(
    effect_rate,
    margin=lower_margin,
)

new_break_even_pp = (
    100*campaign_cost_vnd
    / (eligible_rollout_users*lower_margin)
)

assert np.isclose(
    net_with_lower_margin, -5_000_000
)

assert np.isclose(
    new_break_even_pp, 16/3,
)

assert effect_pp < new_break_even_pp
~~~

Thay margin thành150k là **mini-sensitivity**, không phải quan sát margin mới. Tại +5pp, net từ +70m chuyển thành **−5m**; summary phải nêu rằng economics **nhạy với contribution margin**.

## 38. Notebook: kiểm claims trước khi xuất bản

Trong một báo cáo, phần lớn lỗi không xuất hiện ở bảng raw mà ở **câu chữ**: đọc pp thành %, quên denominator hoặc dùng model point estimate làm quyết định chắc chắn. Có thể dùng một bảng kiểm machine-readable để trợ giúp, nhưng người viết vẫn phải review semantics.

~~~python
evidence = {
    "source": "synthetic_training_pilot",
    "metric": "confirmed_within_24h_per_eligible_user",
    "analysis": "ITT",
    "control": {
        "n": n_control,
        "success": 620,
        "rate": p_control,
    },
    "treatment": {
        "n": n_treatment,
        "success": 670,
        "rate": p_treatment,
    },
    "effect_rate": effect_rate,
    "effect_ci95_rate": [
        ci_low, ci_high
    ],
    "contact_effect_rate": contact_effect,
    "economic_assumptions": {
        "rollout_users": eligible_rollout_users,
        "margin_per_extra_vnd":
            margin_per_extra_confirmation_vnd,
        "campaign_cost_vnd": campaign_cost_vnd,
        "extra_support_cost_included": False,
    },
    "decision": "hold_full_rollout_pending_review",
}

assert evidence["source"] == (
    "synthetic_training_pilot"
)

assert np.isclose(
    evidence["control"]["success"]
    / evidence["control"]["n"],
    evidence["control"]["rate"],
)

assert np.isclose(
    evidence["treatment"]["success"]
    / evidence["treatment"]["n"],
    evidence["treatment"]["rate"],
)

assert evidence[
    "economic_assumptions"
]["extra_support_cost_included"] is False

assert (
    evidence["decision"]
    == "hold_full_rollout_pending_review"
)
~~~

### 38.1. Không để code tự quyết quyền phê duyệt

Một chương trình có thể tạo bảng/câu nháp, nhưng **không thể tự chứng minh assumptions của trial, độ đáng tin của margin hay authority của business owner**. Trước publish, người phụ trách cần kiểm:

- Tính đúng của con số so raw events.
- Tính hợp lệ của experiment/estimand/CI.
- Business semantics và metric owner.
- Constraints, hard gates và quy tắc rollback.
- Quyền riêng tư của mọi nguồn trích dẫn.
- Kết luận có vượt quá mức chứng cứ không.

### 38.2. Không đưa PII vào bản nháp tóm tắt

Executive summary thường chỉ cần aggregate counts và phân tích. Không thêm email, tên khách, nội dung ticket nhạy cảm hoặc các nhóm có sample nhỏ dễ tái nhận diện chỉ để “câu chuyện sinh động hơn”. Nếu dùng công cụ soạn thảo hỗ trợ AI, dữ liệu đưa vào phải tuân thủ chính sách bảo mật/được phép của tổ chức.

## 39. Notebook: bảng tóm tắt kiểm toán được

~~~python
decision_evidence = pd.DataFrame(
    [
        {
            "claim_id": "PRIMARY",
            "metric": "confirmed24h_rate",
            "control_num": 620,
            "control_den": 1000,
            "treatment_num": 670,
            "treatment_den": 1000,
            "delta_pp": effect_pp,
            "source": "synthetic",
        },
        {
            "claim_id": "GUARDRAIL",
            "metric": "support_contact_7d_rate",
            "control_num": 42,
            "control_den": 1000,
            "treatment_num": 58,
            "treatment_den": 1000,
            "delta_pp": contact_effect_pp,
            "source": "synthetic",
        },
    ]
)

check_delta = (
    100*(
        decision_evidence[
            "treatment_num"
        ]/decision_evidence[
            "treatment_den"
        ]
        - decision_evidence[
            "control_num"
        ]/decision_evidence[
            "control_den"
        ]
    )
)

assert np.allclose(
    decision_evidence[
        "delta_pp"
    ].to_numpy(),
    check_delta.to_numpy(),
)

assert set(decision_evidence[
    "claim_id"
]) == {
    "PRIMARY", "GUARDRAIL"
}

print(
    decision_evidence.to_string(index=False)
)
~~~

Dạng bảng này giúp người biên tập nhìn thấy mỗi claim có **tử số, mẫu số, metric contract, nguồn và phiên bản**. Có thể thêm `as_of`, `owner`, `method`, `population`, `limitations` khi làm với dữ liệu được phép. Nó không tự đánh giá causal design; chỉ hỗ trợ đối soát.

### 39.1. Tạo bản nháp có kiểm soát

~~~python
first_sentence = (
    "Chưa nên triển khai đại trà nhắc xác nhận; "
    "cần review guardrail và giá trị kinh tế."
)

evidence_sentence = (
    f"Trong pilot GIẢ ĐỊNH, control "
    f"{p_control:.1%} và treatment "
    f"{p_treatment:.1%}, chênh "
    f"{effect_pp:+.1f} điểm phần trăm."
)

uncertainty_sentence = (
    f"Khoảng 95% xấp xỉ của effect là "
    f"[{100*ci_low:+.2f}; "
    f"{100*ci_high:+.2f}] điểm phần trăm."
)

guardrail_sentence = (
    f"Support contact rate chênh "
    f"{contact_effect_pp:+.1f} điểm phần trăm; "
    f"cần review theo quy tắc giả định."
)

draft = " ".join([
    first_sentence,
    evidence_sentence,
    uncertainty_sentence,
    guardrail_sentence,
])

assert "Chưa nên" in draft
assert "GIẢ ĐỊNH" in draft
assert "điểm phần trăm" in draft

print(draft)
~~~

**Đây là bản nháp số học, không phải executive summary hoàn chỉnh để tự gửi.** Phần economics, assumptions, owner, next action và risk caveats cần được người phụ trách chọn/gắn đúng trước khi phổ biến.

## 40. Biểu đồ cho executive summary: trình bày và tự kiểm

### 40.1. Hai tỷ lệ primary outcome

~~~python
import matplotlib.pyplot as plt

groups = ["Control", "Treatment"]
rates_pct = [
    100*p_control,
    100*p_treatment,
]

fig, ax = plt.subplots(figsize=(7, 4.5))

ax.bar(
    groups,
    rates_pct,
)

ax.set_ylim(0, 100)
ax.set_ylabel(
    "Confirmed within 24h / eligible users (%)"
)
ax.set_title(
    "Pilot synthetic: 62% control vs 67% treatment"
)

for x, y in enumerate(rates_pct):
    ax.text(
        x, y+2,
        f"{y:.1f}%",
        ha="center"
    )

plt.tight_layout()
plt.show()
~~~

Đặt trục **0–100%** trong ví dụ bar chart giúp tránh phóng đại hình ảnh khác biệt. Với biểu đồ dot/interval, có thể zoom trục nếu có nhãn và ngữ cảnh rõ; không đánh lừa người đọc.

### 40.2. Khoảng effect và ngưỡng break-even

~~~python
fig, ax = plt.subplots(figsize=(8, 3.2))

ax.errorbar(
    [effect_pp],
    [0],
    xerr=[
        [
            effect_pp-100*ci_low
        ],
        [
            100*ci_high-effect_pp
        ],
    ],
    fmt="o",
    capsize=5,
    label="Approximate 95% CI",
)

ax.axvline(
    0,
    linestyle=":",
    label="No effect",
)

ax.axvline(
    break_even_pp,
    linestyle="--",
    label="Break-even (hypothetical)",
)

ax.set_yticks([])
ax.set_xlabel("Effect on confirmed24h (pp)")
ax.set_title(
    "Effect uncertainty overlaps break-even"
)
ax.legend()

plt.tight_layout()
plt.show()
~~~

Biểu đồ minh họa tại x=5pp; CI xấp xỉ [0,81;9,19], đường break-even≈2,67pp. Nên có **alt text hoặc bảng số** để người đọc không cần suy từ màu và nhìn rõ cảnh báo “economic assumptions fixed”.

## 41. Quy trình biên tập executive summary trước khi gửi

### 41.1. Lượt 1 — Quyết định

Đọc câu hỏi đầu vào, kiểm câu đầu summary có trả lời đúng **decision** không. Nếu câu hỏi “có nên đầu tư?”, đừng mở bằng kỹ thuật SQL/ML. Nếu câu hỏi “vì sao”, đừng nói đã có nguyên nhân khi chỉ có mô tả.

### 41.2. Lượt 2 — Số và mẫu số

Đối chiếu từng con số với claim–evidence table, kiểm:

- Unit, time window, cohort, rate denominator.
- Tỷ lệ gộp đúng trọng số.
- Difference pp vs relative percent.
- Snapshot maturity và metric version.
- ITT/observational/forecast semantics.
- Định nghĩa value/margin/cost.
- Nguồn giả định vs dữ liệu thực.

### 41.3. Lượt 3 — Chứng cứ và giới hạn

Tìm từng động từ “gây ra”, “chắc chắn”, “sẽ đạt”, “do”. Nó có evidence phù hợp không? Kiểm **uncertainty, confounding, sample selection, multiple comparisons và missing data**. Đặt counterevidence cạnh primary result nếu có thể đảo quyết định.

### 41.4. Lượt 4 — Hành động và quyền

Có phương án, owner, deadline, ngưỡng go/no-go và cơ chế rollback khi cần? Nếu người viết không có thẩm quyền phê duyệt, dùng **“đề nghị trình phê duyệt”** thay vì “đã quyết định triển khai”.

### 41.5. Lượt 5 — Kiểm khả năng đọc độc lập

Nhờ một người không làm phân tích trả lời:

1. Câu hỏi đang được giải là gì?
2. Đề nghị hiện tại là gì?
3. Hai bằng chứng chính?
4. Rủi ro mạnh nhất có thể làm đổi quyết định?
5. Ai phải làm gì tiếp?
6. Bằng chứng/nguồn nào cần kiểm trước khi action?

Nếu họ không trả lời được từ một trang, viết lại cấu trúc. Nếu họ hiểu nhưng suy “chắc chắn lãi” từ point estimate, cần sửa ngôn ngữ.

## 42. Decision log và bản bàn giao

Một executive summary có ích khi được gắn với **quyết định và vòng kiểm lại**, không biến mất sau cuộc họp.

| Field | Ví dụ hoặc yêu cầu |
|---|---|
| Decision question | Rollout nhắc xác nhận cho mọi eligible users? |
| Recommended action | Chưa full rollout; đánh giá tiếp guardrail/economics |
| Alternatives | Full rollout, controlled pilot, hold, stop |
| Evidence link | Pilot giả định và phương pháp; với đời thực điền nguồn đã được kiểm |
| As-of / metric version | 25/11/2026 09:00 +07; confirmed24h/user ITT |
| Key result | +5pp, CI +0,81..+9,19pp |
| Guardrail | +1,6pp contacts, review trigger giả định+1pp |
| Economics | Net model +70m/10k users at point; break-even+2,67pp |
| Decisions needed | Có cấp phép pilot tiếp? Hard gate nào? |
| Decision owner | **Role/individual được tổ chức chỉ định**, chưa giả định |
| Action owner | Product/Support/Finance/Data roles |
| Deadline | Do decision owner chọn theo lịch thực |
| Reopen triggers | Source bug, contact severity, cost/margin đổi, CI/rollout khác |
| Limitations | Synthetic; assumptions; no real rollout approval |

### 42.1. Không đợi mọi câu hỏi xong mới viết

Có thể làm executive summary **sớm trong quá trình phân tích như một bản giả thuyết tạm thời**: “nếu số A được xác minh, đề nghị B”. Nhưng trước khi gửi như kết luận chính thức, phải thay assumptions bằng evidence, review thông tin chống lại khuyến nghị và có người chịu trách nhiệm.

### 42.2. Bản tóm tắt không thay quyết định của con người

Data analyst **đề xuất dựa trên chứng cứ**, còn người có thẩm quyền cân đối mục tiêu, ngân sách, an toàn, nhân sự và chấp nhận rủi ro. Nếu stakeholder chọn khác, decision log nên ghi **lý do/đánh đổi và assumptions**, thay vì sửa lại summary để giả vờ đó là kết luận duy nhất của dữ liệu.

## 43. Bài tập thực hành

### Đề bài và quy ước

Các câu 1–56 (trừ khi nêu **mini-case riêng**) dùng **randomized pilot hư cấu**: một observation trên mỗi user, **1.000 Control** và **1.000 Treatment** được gán, thời gian tuyển **02–15/11/2026**, snapshot **25/11/2026 09:00 +07**; primary outcome confirmed≤24h là **620/1.000** và **670/1.000**; guardrail user có ≥1 support contact≤7d là **42/1.000** và **58/1.000**. Phương pháp khoảng được minh họa bằng **Wald independent two-proportion normal approximation**, \(z=1,96\). Economic assumptions **cho 10.000 eligible users**, margin **300.000 VND** trên mỗi confirmation tăng thêm, cost **80.000.000 VND** (chưa chứa additional support cost). Ngưỡng review guardrail giả định **+1,0pp**; không phải policy thật. Số liệu, ngưỡng và toàn bộ mini-cases **chỉ phục vụ học tập**, không gộp nếu đề không yêu cầu.

Với câu trả lời bằng số, ghi rõ **đơn vị, tử số/mẫu số, phân biệt pp với % tương đối, phạm vi population và assumptions**. Với câu hỏi nghiệp vụ, viết một câu trả lời **có thể được chứng minh từ dữ kiện**; khi thiếu bằng chứng thì nói rõ thiếu gì.

1. Executive summary khác lời dẫn phân tích hoặc nhật ký phương pháp ở điểm nào?
2. Trong hai câu “Chúng tôi chạy Python ba ngày” và “Chưa nên triển khai đại trà”, câu nào phù hợp mở đầu khi stakeholder hỏi có rollout không?
3. Kể tên năm thành phần của một executive summary có căn cứ theo answer-first.
4. Xác định **câu hỏi kinh doanh** của case chính dưới dạng một quyết định cụ thể.
5. Ai là người đưa khuyến nghị, và ai phải có quyền phê duyệt rollout? Có thể tự điền tên người thực không?
6. Vì sao câu “treatment có chỉ số tốt hơn” chưa đủ làm khuyến nghị?
7. Trong case, randomization ở **user** hay booking event?
8. “Một first eligible booking start trên user” giúp tránh lỗi gì trong lập luận?
9. Thế nào là **intention-to-treat** trong case?
10. Primary outcome được đo trong cửa sổ bao lâu từ booking start?
11. Guardrail contact được đo trong cửa sổ bao lâu, mẫu số là gì?
12. Mốc as-of và khoảng tuyển chọn của pilot là gì?
13. Tính confirmed24h rate nhóm control từ tử/mẫu.
14. Tính confirmed24h rate nhóm treatment từ tử/mẫu.
15. Tính absolute effect theo điểm phần trăm.
16. Tính relative effect so với control, theo %.
17. Giải thích vì sao “tăng8,06 điểm phần trăm” là sai.
18. Số confirmed24h cộng hai nhóm và rate pooled trên toàn2.000 assigned users là bao nhiêu?
19. Tính số confirmed24h tăng thêm **trên mỗi 1.000 eligible users** tại point estimate.
20. Tại sao không được nói 50 booking trong dataset **chắc chắn do treatment tạo ra** chỉ từ chênh hai nhóm?
21. Viết công thức SE cho chênh hai tỷ lệ độc lập và tính SE xấp xỉ ở dạng tỷ lệ.
22. Tính CI 95% Wald xấp xỉ cho absolute effect theo điểm phần trăm.
23. Viết một câu diễn giải đúng CI frequentist trong bối cảnh case.
24. Vì sao không được hứa rollout sẽ tạo **ít nhất +0,81pp**?
25. Nếu pilot chỉ là opt-in observational thay vì randomized, cách dùng từ “tác động” phải thay như thế nào?
26. Trong pilot, source data đã được xác minh thật hay chỉ giả định? Nêu hai kiểm tra cần có nếu làm thực.
27. Tính support-contact rate của control và treatment.
28. Tính chênh contact rate theo điểm phần trăm.
29. Tính SE xấp xỉ của contact difference theo pp.
30. Tính khoảng 95% xấp xỉ của contact difference theo pp.
31. Contact CI chứa0, có được khẳng định chắc chắn treatment gây tăng contacts không?
32. Vì sao point estimate contact +1,6pp vẫn kích hoạt **review trigger +1,0pp giả định**?
33. Nếu guardrail là một **hard no-go gate**, có được tự pilot thêm mà không phê duyệt ngoại lệ không?
34. Tại sao không tính contact rate **chỉ trong users đã confirmed** khi đánh giá guardrail tổng?
35. Với 10.000 eligible users, uplift +5pp tương ứng bao nhiêu confirmations tăng thêm theo point estimate?
36. Tính gross incremental contribution với margin300.000 VND/confirmation.
37. Tính net scenario sau trừ campaign cost80 triệu, trước additional support costs.
38. “Net+70 triệu” là observed profit hay scenario result? Vì sao?
39. Viết công thức break-even uplift và tính theo điểm phần trăm.
40. Với số confirmations nguyên, tối thiểu cần bao nhiêu extra confirmations để bù cost80 triệu?
41. So break-even uplift với cận dưới CI của effect: điều gì chưa được bảo đảm?
42. Tại cận dưới uplift CI, net scenario xấp xỉ bao nhiêu VND?
43. Tại cận trên uplift CI, net scenario xấp xỉ bao nhiêu VND?
44. Vì sao khoảng net−55,66m đến+195,66m **không** phải predictive 95% interval của profit thật?
45. Ngoại suy tuyến tính point estimate contacts +1,6pp sang10.000 users cho bao nhiêu users phát sinh contact tăng thêm? Có phải số ticket chính xác không?
46. **Mini-sensitivity:** nếu margin giảm một nửa còn150.000 VND, net tại uplift+5pp bằng bao nhiêu?
47. **Mini-sensitivity:** ngưỡng uplift hòa vốn khi margin150.000 VND là bao nhiêu pp?
48. Nếu support costs bổ sung thực tế là **50 triệu VND trên10.000 users** (giả định mới, các yếu tố khác cố định), net tại point uplift+5pp là bao nhiêu?
49. Với additional support costs50 triệu, tổng cost thành130 triệu; break-even uplift mới là bao nhiêu pp?
50. Viết **một câu đầu** phù hợp cho case chính, nêu quyết định trước.
51. Nêu ba con số evidence quan trọng nhất phải có trong 4–6 câu đầu của summary.
52. Nêu hai rủi ro hoặc giới hạn đủ quan trọng để có thể đảo khuyến nghị.
53. Phân biệt **fact trong sample**, **estimate**, **hypothesis** và **recommendation** bằng một ví dụ mỗi loại.
54. Vì sao không nên mở đầu summary bằng tên công cụ Python/SQL?
55. Khi stakeholder hỏi “có chắc có lợi nhuận?”, cần nêu tối thiểu những assumptions nào?
56. Nêu tối thiểu bốn thành phần metadata/provenance để người khác kiểm một con số trong executive summary.
57. **Mini-case mô tả độc lập:** tuần A confirmed24h=240 trên600 starts, tuầnB=220 trên400. Rate mỗi tuần là bao nhiêu?
58. Trong mini-case trên, pooled rate qua1.000 starts là bao nhiêu? Trung bình hai rate tuần không trọng số là bao nhiêu?
59. Nếu tuần A tính within24h còn tuần B tính within48h, vì sao không được so hoặc gộp như một metric liên tục?
60. **Mini-case dự báo độc lập:** P10=7.800, P50=9.000, P90=10.500 bookings; capacity9.400. P90 cao hơn capacity bao nhiêu?
61. Có thể suy **P(demand>9.400)** chính xác từ ba phân vị trên không? Giải thích.
62. Đề xuất một câu đầu executive summary đúng cho mini-case forecast ở câu60.
63. Viết lại câu sai “Tỷ lệ tăng100%” khi rate thay từ1% lên2%, có cả pp lẫn % tương đối.
64. Chuyển câu mơ hồ “Số booking đang xấu” thành một câu mô tả có phạm vi, mẫu số và kỳ đo — **không tự bịa số thực**.
65. Vì sao không được gọi correlation của conversion và support contacts là “tác động nhân quả”?
66. Khi summary chỉ chọn một subgroup có uplift lớn nhất trong 30 subgroup đã xem, rủi ro suy luận nào xuất hiện?
67. Nêu ba thay đổi khiến đề nghị “chưa rollout” có thể phải được xem lại.
68. Viết cấu trúc của một **claim–evidence table** để QA summary.
69. Chọn ít nhất bốn bước trong checklist review trước khi gửi quyết định cho executive.
70. Viết một **executive summary 6–9 câu** bắt đầu bằng câu trả lời cho câu hỏi rollout, có uplift+CI, economics+break-even, support guardrail, giới hạn nhân quả/external validity, hành động tiếp, owner và điều kiện xem lại. Không biến số hư cấu thành KPI thật.

## 44. Gợi ý tự đối chiếu và đáp án

Các đáp án dưới đây **chỉ dành cho các bộ số hư cấu trong bài học**. Chúng không phải một kết luận phân tích về người dùng hoặc sản phẩm thực. Với bài viết, nhiều cách diễn đạt đúng có thể tồn tại nếu **không vượt chứng cứ, giữ đúng đơn vị và trả lời câu hỏi trước**. Mini-case có giả định mới phải tính **riêng**, không tự cộng vào bản pilot chính.

1. Executive summary là **bản trả lời quyết định đứng trước bằng chứng cốt yếu, độ bất định, rủi ro và hành động**, không phải nhật ký đã thu thập/chạy dữ liệu theo trình tự.
2. **“Chưa nên triển khai đại trà”** phù hợp mở đầu nếu đó là kết luận được chứng cứ hỗ trợ. Câu “chạy Python ba ngày” chỉ mô tả công cụ/quy trình, chưa trả lời quyết định.
3. **(1) Câu trả lời/khuyến nghị, (2) evidence then chốt, (3) quy mô/uncertainty/economics, (4) constraints/guardrails, (5) next steps–owner–timing.**
4. “Có nên **full rollout** nhắc xác nhận booking chủ động cho users đủ điều kiện hay chưa, xét uplift confirmed24h, chi phí, rủi ro hỗ trợ và chất lượng evidence?”
5. Analyst **đưa đề nghị và nêu evidence**; business/risk/ops owner **có thẩm quyền thực** phê duyệt theo governance. Bài không cung cấp tên người thật, nên **không tự đặt danh tính hoặc xác nhận quyền phê duyệt**.
6. Vì chưa có **mức chênh, denominator, uncertainty, cost, guardrail và quyết định cần đưa ra**. Tốt hơn không tự đồng nghĩa đáng triển khai.
7. Randomization ở **unique user**, không phải từng booking event.
8. Nó giúp mỗi người có **một observation**, tránh một người có nhiều bookings gây dependence và bị tính nhiều lần trong rate trên users. Trong thực tế vẫn phải kiểm IDs/eligibility.
9. **ITT** so outcomes theo **nhóm random assignment ban đầu**, không chỉ những ai thực nhận/đọc tin nhắc; không điều kiện hóa trên exposure sau assignment.
10. **24 giờ kể từ first eligible booking start**, tính confirmed event hợp lệ trong hoặc đúng biên thời gian.
11. **7 ngày sau booking start**, unit và denominator là **mọi eligible assigned users của mỗi nhóm**; mỗi người có ≥1 contact được tính một lần.
12. Tuyển chọn **02–15/11/2026**; snapshot **25/11/2026 lúc09:00 +07**, giả định đủ maturity và source coverage.
13. Control \(620/1000=\boxed{62,0\%}\).
14. Treatment \(670/1000=\boxed{67,0\%}\).
15. Absolute effect \(67,0\%-62,0\%=\boxed{+5,0\text{ pp}}\).
16. Relative effect \((0,67/0,62-1)100\approx\boxed{+8,06\%}\) so baseline control62%.
17. **8,06 là % tương đối**, không phải pp; mức tăng tuyệt đối là **5,0pp**. Viết “tăng8,06 điểm phần trăm” nhầm đơn vị và phóng đại thay đổi absolute.
18. Confirmed tổng \(620+670=\boxed{1290}\) trên \(2000\) users ⇒ pooled rate **64,5%**. Đây là pooled sample rate, không là treatment effect.
19. Uplift point \(0,05\times1000=\boxed{50}\) confirmations tăng thêm **trên mỗi1.000 eligible users**, theo model ITT.
20. Các groups có **người khác nhau**; chênh sample là estimator chịu random variation, không biết individual counterfactual. Không thể gán danh sách50 booking cụ thể là “do treatment” từ aggregate counts.
21. \(SE=\sqrt{0,67(0,33)/1000+0,62(0,38)/1000}=\sqrt{0,0004567}\approx\boxed{0,021371}\), tức **2,137pp**.
22. \(0,05\pm1,96(0,021371)\approx[0,0081137;0,0918863]\), tức **CI xấp xỉ [+0,81;+9,19]pp**.
23. Ví dụ: “Theo thiết kế random và giả định mô hình Wald độc lập, **khoảng tin cậy95% xấp xỉ** của treatment–control confirmed24h difference là **+0,81..+9,19pp**.” Đây không phải xác suất95% theo posterior.
24. CI cho **hiệu ứng trung bình theo mẫu/design**, không bảo đảm outcome cho từng cohort tương lai, market scale, cost hoặc transportability. Không có cam kết “ít nhất” ở rollout.
25. Chuyển sang **“khác biệt quan sát”** giữa nhóm opt-in/non-opt-in, không tự gọi causal treatment effect; cần kiểm selection/confounding hoặc thiết kế causal phù hợp.
26. Các counts và assumptions **được dựng**, chưa xác minh. Nếu thực, kiểm **assignment log/unique users** và **raw booking/timestamp dedup/window maturity**; thêm missing events/consent/guardrail coverage.
27. Control \(42/1000=\boxed{4,2\%}\), Treatment \(58/1000=\boxed{5,8\%}\).
28. \(5,8-4,2=\boxed{+1,6\text{ pp}}\), không phải +1,6% tương đối.
29. \(SE_g=\sqrt{0,058(0,942)/1000+0,042(0,958)/1000}\approx0,0097402\), tức **0,974pp**.
30. \(1,6\pm1,96(0,974)\approx\boxed{[-0,31;+3,51]\text{ pp}}\).
31. **Không.** CI xấp xỉ chứa0; không thể kết luận chắc chắn treatment làm tăng contacts từ phép so này. Cần hiểu guardrail uncertainty và mechanism.
32. Review trigger được định nghĩa **theo point estimate**, mà +1,6pp >+1,0pp. Rule quản trị có thể yêu cầu xem xét dù kiểm định chưa cho kết luận chắc chắn.
33. **Không.** Nếu là hard gate được phê duyệt, không tự tiến hành rollout/pilot ảnh hưởng khách để né gate; cần đúng thẩm quyền và quy trình risk review.
34. Vì confirmed là **post-treatment variable**, điều kiện hóa trên đó có thể tạo post-treatment selection bias và làm nhóm so không còn tương đương theo randomization.
35. \(10000(0,67-0,62)=\boxed{500}\) extra confirmations **kỳ vọng theo point estimate**, giả sử scaling tuyến tính.
36. \(500\times300000=\boxed{150.000.000\text{ VND}}\) gross incremental contribution.
37. \(150.000.000-80.000.000=\boxed{+70.000.000\text{ VND}}\), **trước** additional support costs/externalities.
38. Là **scenario result** ngoại suy tới10.000 users từ hiệu ứng ước lượng + giả định margin/cost; không phải observed profit hoặc lời hứa về cashflow.
39. \(\Delta_{BE}=80.000.000/(10000\times300000)=\boxed{0,026667\approx+2,67\text{ pp}}\).
40. \(80.000.000/300.000=266,667\) nên **ít nhất 267 confirmations** nguyên để bù cost.
41. **+0,81pp <+2,67pp**; CI effect chứa các mức không hòa vốn theo assumptions, nên không bảo đảm economic value dù point effect+5pp vượt ngưỡng.
42. \(10000(0,00811374)\times300000-80000000\approx\boxed{-55,66\text{ triệu VND}}\), kịch bản cận dưới với fixed assumptions.
43. \(10000(0,09188626)\times300000-80000000\approx\boxed{+195,66\text{ triệu VND}}\), kịch bản cận trên với fixed assumptions.
44. Chỉ chuyển **CI effect** qua công thức tuyến tính và **cố định margin, cost, capacity, contact cost, market uptake**; không mô hình hóa mọi uncertainty hoặc predictive volatility của profit.
45. \(10000\times0,016=\boxed{160}\) **users có contact tăng thêm** theo giả định transportability; **không phải số tickets** (một user có thể có nhiều tickets).
46. **Mini-sensitivity margin150k:** \(500\times150000-80000000=\boxed{-5.000.000\text{ VND}}\).
47. \(80.000.000/(10000\times150000)=0,0533333\), tức \(\boxed{+5,33\text{ pp}}\) break-even, cao hơn point uplift5pp.
48. **Mini-sensitivity support cost50m:** net tại uplift+5pp =\(150-80-50=\boxed{+20\text{ triệu VND}}\) nếu mọi assumptions khác cố định.
49. Tổng cost130m ⇒ break-even \(130.000.000/(10000\times300000)=0,0433333\), tức \(\boxed{+4,33\text{ pp}}\).
50. Ví dụ: **“Chưa mở rộng đại trà nhắc xác nhận vì uplift có triển vọng nhưng guardrail hỗ trợ và mức chắc chắn về hòa vốn chưa đủ để phê duyệt.”**
51. **Confirmed24h 67% vs62% (+5pp, CI +0,81..+9,19pp); economics net +70m at point with break-even+2,67pp; contacts5,8% vs4,2% (+1,6pp).** Có thể trình bày ba nhóm facts này trong 4–6 câu.
52. **Cận dưới effect CI dưới break-even**, **contact guardrail tăng và chưa biết cost/severity**; thêm data/design assumptions, external validity, capacity.
53. **Fact:** “Treatment có670/1000 confirmed.” **Estimate:** “ITT difference+5pp, CI…”. **Hypothesis:** “Contacts có thể tăng vì thông báo khó hiểu.” **Recommendation:** “Chưa full rollout; xác minh guardrail/economics”.
54. Python/SQL là **công cụ phương pháp**, chưa trả lời “có nên rollout”, không cho biết economic/risk guardrails; đặt sau câu kết luận và evidence chính.
55. **Incremental effect transportability, users đủ điều kiện, margin trên confirmed tăng thêm, cost campaign, additional support costs, capacity, thời kỳ, data quality và uncertainty**; thiếu một số trong các assumptions này thì không gọi profit chắc chắn.
56. Ví dụ: **dataset/catalog/SQL revision**, **metric code + numerator/denominator**, **cohort/timezone/time window**, **snapshot as-of/source watermark**, **method/estimand**, **owner**; ít nhất bốn mục.
57. **Mini-case độc lập:** tuần A \(240/600=\boxed{40,0\%}\); tuần B \(220/400=\boxed{55,0\%}\).
58. Pooled \(460/1000=\boxed{46,0\%}\); mean equal-weight \((40+55)/2=\boxed{47,5\%}\). Phải chọn theo câu hỏi và denominator.
59. Do **khác definition của numerator**; trend/gộp không có cùng business meaning. Cần tính lại cùng version hoặc đánh dấu structural break.
60. P90 cao hơn capacity \(10500-9400=\boxed{1.100\text{ bookings/tháng}}\) trong dự báo hư cấu.
61. **Không.** Ba phân vị cho biết một số mốc của predictive distribution, không xác định chính xác CDF tại9.400. Cần mô hình phân phối đầy đủ hoặc các assumptions bổ sung.
62. Ví dụ: “**Nên chuẩn bị capacity linh hoạt thay vì tăng cố định**: median forecast9.000 thấp hơn capacity9.400, nhưng P90=10.500 cao hơn1.100; cần kiểm calibration và chi phí trước cam kết.”
63. “Rate tăng từ **1% lên2%**, tức **+1 điểm phần trăm** và **+100% tương đối so baseline1%**.” Tránh dùng riêng “+100%” mà thiếu baseline.
64. Ví dụ không bịa số: “**Chưa thể kết luận booking đang xấu** vì chưa có metric contract, kỳ và denominator; cần kiểm tỷ lệ confirmed24h trên eligible starts theo cohort đã chốt và so mục tiêu/kỳ trước.” Đây là câu đầu quyết định về **tình trạng dữ liệu**, không là fake KPI.
65. Vì có thể có confounding, reverse causality, post-treatment selection hoặc một nguyên nhân chung; correlation không định danh treatment effect lên contacts/conversion.
66. **Multiple comparisons, selection/cherry-picking, inflated false positives, small n và regression-to-mean**. Cần kiểm điều chỉnh/validation và ghi exploratory status.
67. Ví dụ: **(i)** guardrail được kiểm và đáp ứng policy, **(ii)** evidence đủ mạnh cho uplift so break-even, **(iii)** margin/cost và external validity đã xác minh; hoặc ngược lại phát hiện dữ liệu sai/chi phí cao khiến phải dừng hẳn.
68. Các cột cơ bản: **claim ID, business question, wording, numerator, denominator, cohort/window, comparison, metric version, method/CI, source/as-of, limitation, owner**. Mỗi claim phải traceable.
69. Bốn bước trở lên: **answer-first test; numbers/denominator/reconciliation; uncertainty/causal language review; guardrail/counterevidence review; ownership/next action; source/privacy/access check; peer readback**.
70. Ví dụ **9 câu**: “**Chưa nên triển khai đại trà nhắc xác nhận booking; cần review guardrail hỗ trợ và hòa vốn trước khi trình phê duyệt.** Trong pilot ngẫu nhiên hoàn toàn **hư cấu**, confirmed≤24h đạt **670/1000=67%** ở treatment so với **620/1000=62%** ở control. Ước lượng ITT tăng **+5,0 điểm phần trăm** với CI95% Wald xấp xỉ **+0,81 đến+9,19pp**, dưới các giả định randomization và dữ liệu đầy đủ. Nếu ngoại suy sang **10.000 eligible users** với margin300.000VND/extra confirmation và cost80 triệu, net tại point estimate là **+70 triệu VND trước additional support costs**. Tuy nhiên break-even **+2,67pp** nằm trong khoảng bất định, nên lợi ích kinh tế chưa được bảo đảm. Contact≤7d đạt **58/1000=5,8%** ở treatment so **42/1000=4,2%** ở control, cao hơn **+1,6pp** và kích hoạt review trigger+1pp **giả định**, dù uncertainty của guardrail còn lớn. Các số này không đại diện dữ liệu thực; data/experiment assumptions, contact severity, support costs và khả năng chuyển effect sang rollout chưa được kiểm chứng. Đề nghị **Product và Support** xác minh contacts, **Finance và Data** kiểm unit economics, tracking và CI, trước khi thiết kế đánh giá tiếp có holdout/stop rules nếu được phép. **Người có thẩm quyền** cần chốt go/no-go criteria, ngày review và chỉ xem lại quyết định mở rộng khi guardrail, nguồn và các ngưỡng kinh tế có bằng chứng đáp ứng.”

## 45. Checklist trước khi gửi executive summary

### 45.1. Câu hỏi, người đọc và lựa chọn

- [ ] Câu hỏi kinh doanh được viết thành một quyết định cụ thể, không chỉ “phân tích tình hình”.
- [ ] Người nhận và quyền phê duyệt đã xác định rõ.
- [ ] Câu đầu trả lời **nên làm gì/chưa nên làm gì/đã quan sát gì**.
- [ ] Câu đầu không bắt người đọc đọc hết phương pháp mới thấy kết luận.
- [ ] Có phương án giữ hiện trạng khi phù hợp.
- [ ] Có phân biệt **đề xuất của analyst** và **quyết định của owner**.
- [ ] Đã nêu đơn vị ra quyết định, population, phạm vi và horizon.
- [ ] Có deadline/decision trigger nếu câu hỏi cần xử lý đúng kỳ.
- [ ] Summary giải thích được tác động của quyết định với khách, chất lượng, chi phí.
- [ ] Có thể đọc độc lập mà không cần tra ngay phụ lục để hiểu câu trả lời.

### 45.2. Số liệu và hợp đồng metric

- [ ] Mọi số quan trọng có numerator/denominator hoặc nguồn giải thích rõ.
- [ ] Có đơn vị: users, booking starts, confirmations, VND, tuần, pp.
- [ ] Cửa sổ thời gian outcome phù hợp câu hỏi kinh doanh.
- [ ] Cohort, nhóm so sánh, timezone và as-of được nêu.
- [ ] Metric ID/version không bị đổi nghĩa giữa các kỳ.
- [ ] Không lấy AVG subgroup rates khi cần pooled rate.
- [ ] Không trộn user rate với booking/session rate.
- [ ] Không dùng cùng tên cho GMV, revenue, contribution và profit.
- [ ] Không nhầm **+5pp** với **+5% tương đối**.
- [ ] Relative change có baseline và mẫu số rõ.
- [ ] Missing denominator=0 được hiển thị N/A, không tự lấp bằng0%.
- [ ] Có dedup/grain tests và kiểm source watermark/maturity.
- [ ] Những con số trong summary khớp bảng chi tiết và data lineage.
- [ ] Không làm tròn đến mức khiến thay đổi dấu/kết luận.
- [ ] Có reconciliation khi một số chuyển sang báo cáo/slide khác.

### 45.3. Inference, uncertainty và causal validity

- [ ] Phân biệt count quan sát với estimate và causal interpretation.
- [ ] Nêu rõ randomization/observational/forecast loại nào.
- [ ] Nếu causal claim, có estimand, identification assumptions và kiểm thiết kế.
- [ ] Không gắn nguyên nhân từ after-before hoặc correlation đơn thuần.
- [ ] CI, credible interval và prediction interval được gọi đúng loại.
- [ ] Độ bất định được đặt cạnh effect size, không chôn trong footnote.
- [ ] Không gọi CI frequentist là xác suất hậu nghiệm của parameter.
- [ ] Không dùng p-value nhỏ làm bằng chứng rằng ROI chắc chắn dương.
- [ ] Không tự kết luận “không có tác động” chỉ vì CI chứa0.
- [ ] Nếu có nhiều subgroup/tests, có lưu ý exploratory/multiple comparisons.
- [ ] Không chọn subgroup thuận chiều rồi loại outcomes bất lợi.
- [ ] Đã phân biệt ITT effect của assignment với effect của exposure nhận tin.
- [ ] Không điều kiện hóa trên biến hậu treatment khi đánh giá causal effect tổng.
- [ ] Có kiểm missingness, attrition, data lag, assignment integrity.
- [ ] Có lưu ý external validity/transportability khi ngoại suy rollout.
- [ ] Nhắc sự không chắc của forecasts và calibration nếu câu hỏi dự báo.
- [ ] Nếu chưa đủ nguồn, nói đúng “chưa thể kết luận” và bước cần kiểm.

### 45.4. Economics, guardrails và quyết định

- [ ] Benefit chuyển sang contribution margin, không lấy GMV thay profit.
- [ ] Incremental benefit dùng counterfactual phù hợp.
- [ ] Tất cả cost components và thời gian được chỉ rõ.
- [ ] Có break-even threshold nếu quyết định dựa trên giá trị kinh tế.
- [ ] Có sensitivity với cost/margin/effect và các inputs trọng yếu.
- [ ] Không gọi +70m scenario result là observed profit.
- [ ] Không gọi transformed effect CI là full predictive profit interval.
- [ ] Có guardrails về hỗ trợ, chất lượng, safety, privacy và fairness khi liên quan.
- [ ] Các constraints bắt buộc được xem trước khi đề xuất hành động.
- [ ] Không bù hard safety gate bằng một ROI point estimate cao.
- [ ] Đã kiểm các outcomes bất lợi có thể đảo quyết định.
- [ ] Có điều kiện stop, rollback hoặc human review khi thử tiếp.
- [ ] Nếu model dùng additional support costs chưa tính, đã ghi công khai.
- [ ] Các kịch bản độc lập không bị cộng dồn không có mô hình chung.
- [ ] Chưa xác nhận readiness/capacity không được trình bày là rollout feasible.

### 45.5. Hành động, trách nhiệm và bàn giao

- [ ] Mỗi next action cụ thể: kiểm data, điều tra guardrail, xác minh cost, quyết định.
- [ ] Action có owner/role, không chỉ viết “cần tìm hiểu thêm”.
- [ ] Có người chốt go/no-go criteria theo thẩm quyền.
- [ ] Có kế hoạch giữ holdout/đánh giá tiếp nếu phù hợp và được phép.
- [ ] Có điều kiện làm thay đổi khuyến nghị.
- [ ] Có mốc review hoặc sự kiện kích hoạt review.
- [ ] Có cách xử lý nếu data quality lỗi hoặc kết quả đảo chiều.
- [ ] Có nguồn/analysis version và decision log để hậu kiểm.
- [ ] Không khẳng định đã phê duyệt hoặc đã gửi thông báo khi chưa thực hiện.
- [ ] Có người tiếp nhận các câu hỏi còn mở về rủi ro và cost.

### 45.6. Ngôn ngữ, hiển thị và nguồn

- [ ] Tiêu đề và câu đầu là một **claim có thể kiểm chứng**.
- [ ] Không mở bằng danh sách công cụ hoặc timeline làm việc.
- [ ] Không dùng từ “chắc chắn”, “đảm bảo” cho estimates.
- [ ] Tách fact, estimate, hypothesis, recommendation.
- [ ] Không lược bỏ counterevidence để làm slide “đẹp hơn”.
- [ ] Số quan trọng có mẫu số hoặc link tới bảng đủ để kiểm.
- [ ] Bảng/biểu đồ dùng labels và units, không chỉ màu.
- [ ] Có accessibility cho trạng thái và khoảng bất định.
- [ ] Có source/citation thực khi viết kết luận về dữ liệu công ty; không bịa URL.
- [ ] Có ngày chốt, metric contract, phương pháp và giới hạn.
- [ ] PII/sensitive groups được tối thiểu hóa, kiểm quyền/retention.
- [ ] Không chuyển screenshot, aggregate nhóm nhỏ gây rủi ro tái nhận diện.
- [ ] Nếu sử dụng công cụ tạo nháp, có human review và giữ đúng nguồn.
- [ ] Người không trực tiếp phân tích có thể trả lời “đề nghị gì/vì sao/rủi ro/ai làm gì”.
- [ ] Toàn bộ số liệu minh họa trong bài được gắn nhãn **hư cấu**.
- [ ] Chỉ gọi executive summary “sẵn sàng gửi” sau khi có xác nhận về nguồn và quyền.

## 46. Tổng kết

Một executive summary tốt **không kể lại hành trình phân tích trước khi trả lời câu hỏi**. Nó mở bằng **câu trả lời/hành động được đề nghị**, sau đó đưa **bằng chứng mạnh nhất, độ lớn tác động, độ bất định, giá trị/chi phí, guardrails và bước tiếp theo có owner**. Cách trình bày khác nhau theo người nhận, nhưng **sự thật, giới hạn và kết luận không được thay đổi tùy sở thích người đọc**.

Trong randomized pilot **hoàn toàn hư cấu** của bài, confirmed≤24h là **620/1000=62%** ở control và **670/1000=67%** ở treatment, chênh **+5,0 điểm phần trăm**, tương đương **+8,06% tương đối**. Khoảng tin cậy 95% Wald **xấp xỉ +0,81 đến +9,19pp** theo những assumptions đã ghi. Với 10.000 eligible users, margin300k và cost80m, mô hình point estimate cho **net+70 triệu VND** trước additional support costs, nhưng **ngưỡng hòa vốn +2,67pp** nằm trong khoảng effect. Guardrail contacts **4,2%→5,8%** (+1,6pp) kích hoạt review trigger +1,0pp **giả định**, dù guardrail CI vẫn rộng. Vì vậy bản summary có căn cứ **không đề nghị full rollout ngay**, mà đề xuất xác minh cost, contact severity, dữ liệu, thiết kế và điều kiện phê duyệt trước khi xem lại lựa chọn.

Điều quan trọng là phân biệt **“số liệu trong tập mẫu là gì”**, **“ước lượng có thể nói gì”**, **“giả định tài chính dự báo gì”** và **“con người được phép quyết điều gì”**. Một con số có hai chữ số thập phân hoặc một biểu đồ đẹp không bù cho denominator sai, data quality kém, causal overclaim hay một rủi ro được giấu đi.

**Ghi nhớ cuối bài:** viết câu trả lời trước, bảo vệ nó bằng bằng chứng có nguồn, nói rõ mức chưa biết và kết thúc bằng một hành động kiểm được. **Executive summary thành công khi người quyết định hiểu đúng cả lý do nên hành động lẫn điều kiện buộc phải dừng hoặc xem lại quyết định.**








