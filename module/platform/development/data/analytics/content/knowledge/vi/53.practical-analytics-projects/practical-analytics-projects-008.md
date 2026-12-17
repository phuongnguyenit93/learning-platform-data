# Phân tích kết quả thử nghiệm và đề xuất quyết định triển khai

## Mục tiêu học tập

Hoàn thành bài dự án này, người học có thể:

1. Chuyển câu hỏi “Có nên triển khai tính năng mới?” thành **estimand**, thước đo, guardrail và quy tắc ra quyết định được thống nhất trước.
2. Đọc kết quả A/B test theo **intention-to-treat (ITT)**, giữ đúng đơn vị ngẫu nhiên hóa và denominator.
3. Kiểm tra experiment integrity: assignment, sample ratio mismatch (SRM), eligibility, contamination, tracking, dữ liệu thiếu và outcome maturity.
4. Tính conversion rate, absolute/relative uplift, standard error, confidence interval và p-value mà không nhầm ý nghĩa của chúng.
5. Kiểm tra đồng thời hiệu quả mục tiêu, rủi ro cancellation và incremental contribution.
6. Phân biệt **statistical significance**, **minimum practically important effect**, rủi ro vận hành và một quyết định rollout thực tế.
7. Sử dụng Python/pandas hoặc base R để đối soát độc lập một bộ số liệu tổng hợp và tái lập các phép tính.
8. Biết cách xây dựng truy vấn SQL ở đúng grain để tạo bảng metric đầu vào.
9. Viết báo cáo kết quả, decision memo, limitations, monitoring plan và rollback triggers.
10. Đưa ra một khuyến nghị **launch / staged rollout / hold / rollback** có căn cứ, thay vì “p-value thấp nên triển khai”.

Bài thuộc chương **Dự án thực hành** của dịch vụ **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ.

**Phạm vi:** Đây là một bài thực hành *độc lập và tự chứa*. Tất cả số liệu, đơn vị tiền và danh tính sản phẩm là **giả định để học**, không phải dữ liệu thực của bất kỳ doanh nghiệp nào. Không có dữ liệu PRACTICE_CONTEXT bổ sung; SPECIAL_NOTE được giao là rỗng.

> **Tư duy cốt lõi:** Một thử nghiệm có metric chính tăng và p-value nhỏ vẫn có thể **chưa đủ điều kiện triển khai**, nếu guardrail xấu đi, economics không chắc đạt ngưỡng, chất lượng dữ liệu không tin cậy hoặc tác động khó mở rộng sang population mục tiêu.

## 1. Bối cảnh dự án và câu hỏi quyết định

Một nền tảng đặt dịch vụ trực tuyến đang cân nhắc tung tính năng **Smart Reminder**: nhắc người dùng quay lại hoàn tất đặt dịch vụ sau khi họ bắt đầu tìm kiếm. Growth kỳ vọng tính năng giúp tăng lượng người đặt dịch vụ. Operations lo rằng người được nhắc có thể đặt vội và hủy nhiều hơn. Finance muốn biết incremental contribution còn dương sau chi phí gửi nhắc.

Product manager hỏi:

> “Kết quả A/B đã đủ để bật Smart Reminder cho 100% người dùng đủ điều kiện chưa?”

Để trả lời, nhóm phân tích phải giải ít nhất bốn câu hỏi khác nhau:

1. **Có tăng booking không?** Ước lượng treatment effect lên xác suất tạo booking.
2. **Có tăng rủi ro không?** Hủy đặt dịch vụ có tăng quá ngưỡng chấp nhận?
3. **Có đáng tiền không?** Incremental contribution sau chi phí tính năng có dương và đủ chắc chắn?
4. **Có thể triển khai an toàn không?** Randomization, đo lường, độ chín outcome, vận hành và khả năng mở rộng có đáng tin?

Chúng ta sẽ đi từ experimental design đến kết quả, kiểm chứng phép tính, đánh giá ba cổng quyết định, rồi viết memo cho người ra quyết định.

## 2. Experiment contract: chốt định nghĩa trước khi phân tích

### 2.1. Treatment, population và phân bổ

| Thuộc tính | Quy ước của dự án |
| --- | --- |
| Treatment | Smart Reminder được bật theo assignment |
| Control | Trải nghiệm hiện tại, không có Smart Reminder |
| Randomization unit | **Người dùng** (user_id ổn định) |
| Assignment ratio | **50:50** |
| Primary analysis | **ITT**: theo arm được phân ngẫu nhiên, dù user thực sự nhìn thấy nhắc hay không |
| Target population của thử nghiệm | Users đủ điều kiện theo các điều kiện **xác định trước assignment** |
| Cửa sổ nhận user | 01/09–14/09/2026, giờ Việt Nam |
| Outcome chính | User có ít nhất một booking đã xác nhận trong 14 ngày từ assignment |
| Guardrail | User có ít nhất một booking đó bị hủy trong 30 ngày từ lúc booking được xác nhận |
| Economics outcome | User có booking đã xác nhận **và không bị hủy trong cửa sổ trên** |
| Observation cutoff | Snapshot ngày 02/11/2026, sau khi đủ follow-up và ingestion buffer |
| Privacy | Không đưa raw user IDs lên slide hoặc xuất dữ liệu chưa được phép |

**Giả định fixture riêng:** Mỗi user trong kỳ thử nghiệm có tối đa **một** booking đủ điều kiện. Nhờ vậy số users đặt dịch vụ cũng là số bookings đủ điều kiện. Trong production, nếu một user có nhiều bookings, phải phân biệt user-level booking conversion, booking count, cancellation users và cancellation transactions; không được mặc nhiên thay thế các mẫu số cho nhau.

### 2.2. Estimand chính

Với mỗi user \(i\), định nghĩa:

- \(T_i=1\) nếu được assign Smart Reminder, \(T_i=0\) nếu control.
- \(Y_i(1)\) là indicator user sẽ có booking đã xác nhận trong 14 ngày nếu được assign treatment.
- \(Y_i(0)\) là indicator tương ứng nếu được assign control.

Estimand chính là **average intention-to-treat effect** trên population đủ điều kiện:

\[
\Delta_{\mathrm{ITT}}=E[Y_i(1)-Y_i(0)].
\]

Ước lượng thực nghiệm bằng chênh lệch tỷ lệ:

\[
\widehat{\Delta}=
\frac{\text{booked users treatment}}{\text{assigned users treatment}}
-
\frac{\text{booked users control}}{\text{assigned users control}}.
\]

Đơn vị của \(\widehat{\Delta}\) là **điểm phần trăm** nếu nhân 100. Không thay denominator bằng số users thực sự mở tin nhắc, nhấp vào thông báo hoặc có app event, vì các hành vi này có thể xảy ra **sau assignment** và chịu ảnh hưởng treatment.

### 2.3. Các outcome và denominator

| Outcome | Tử số | Mẫu số | Ý nghĩa |
| --- | --- | --- | --- |
| Primary booking conversion | Users có booking confirmed trong 14 ngày | Tất cả eligible assigned users theo arm | ITT conversion probability |
| Cancellation guardrail | Assigned users có booking đủ điều kiện bị hủy trong 30 ngày sau xác nhận | Tất cả eligible assigned users theo arm | Rủi ro hủy trên mỗi user được assign |
| Conditional cancellation rate | Bookings đủ điều kiện bị hủy | Bookings đủ điều kiện | Chỉ số vận hành có điều kiện; **không phải** ITT risk difference |
| Retained-booking rate | Assigned users có booking đủ điều kiện và chưa bị hủy hết cửa sổ quan sát | Tất cả eligible assigned users | Cơ sở đơn giản hóa cho economics |
| Incremental contribution | Chênh lệch retained-booking contribution trừ chi phí feature | Tính theo population rollout dự kiến | Giá trị kinh tế theo giả định |

Một booking được xác nhận trước tiên rồi bị hủy vẫn thuộc **primary booking conversion**. Tuy nhiên, booking đó không đóng góp retained-booking margin trong fixture. Phải giữ logic này nhất quán; nếu primary metric được đổi thành completed booking, cần đăng ký lại định nghĩa và phân tích phù hợp.

### 2.4. Cửa sổ thời gian và độ trưởng thành outcome

Các mốc trong fixture:

- Assignment: bắt đầu từ **01/09/2026 00:00** đến hết **14/09/2026**, giờ Asia/Ho_Chi_Minh.
- Mỗi user có **14 ngày** sau assignment để có booking confirmed.
- Nếu booking confirmed, theo dõi thêm tối đa **30 ngày** để phát hiện cancellation.
- Chừa **48 giờ ingestion buffer** cho late-arriving events.
- Chốt snapshot **02/11/2026**.

Trong pipeline, hai cửa sổ outcome sử dụng quy ước **[start, end)**: bắt đầu được tính, thời điểm đúng bằng end thì không được tính. Với mỗi user, booking đủ điều kiện nếu confirmed timestamp từ assignment đến trước assignment + 14 ngày; cancellation đủ điều kiện nếu timestamp từ booking confirmation đến trước confirmation + 30 ngày. Quy ước này tránh gộp trùng ở ranh giới giữa các kỳ.

Với user được assign muộn nhất vào 14/09, booking có thể xuất hiện đến cuối 28/09; cancellation được theo dõi tiếp tới cuối 28/10 và buffer đến khoảng cuối 30/10. Snapshot 02/11 đến sau gate bảo thủ này.

**Điều kiện cần:** source watermark thực tế của assignment, booking và cancellation phải đạt mốc; một ngày snapshot muộn **không tự chứng minh** mọi partition đã được ingest đầy đủ. Nếu không đủ follow-up, ghi trạng thái **PROVISIONAL**, không coi “chưa thấy hủy” là “không hủy”.

### 2.5. Quy tắc quyết định tiền đăng ký

Nhóm thống nhất **trước khi mở kết quả** ba cổng:

1. **Primary efficacy gate:** cận dưới CI95% của uplift booking lớn hơn 0; đồng thời xem liệu CI có loại trừ các effect dưới mức có ý nghĩa thực tiễn không.
2. **Cancellation safety gate:** chỉ tuyên bố đã loại trừ rủi ro quá ngưỡng nếu **cận trên CI95% của chênh lệch cancellation trên assigned users nhỏ hơn +0,20 pp**.
3. **Economic gate:** để chấp nhận rollout toàn phần theo chính sách thận trọng, **cận dưới CI95% của incremental contribution trên user lớn hơn 0**, dưới các giả định unit economics đã duyệt.

Ngoài ra, **integrity gate bắt buộc**: không có blocker chưa xử lý về randomization/SRM, data completeness, identity stitching, outcome maturity hoặc can thiệp đồng thời. Không có quyết định launch tự động nếu safety/integrity chưa đạt.

Đây là một **policy minh họa**, không phải ngưỡng chung cho mọi doanh nghiệp. CI của mỗi outcome là interval theo mô hình thống kê đã chọn, không phải xác suất bảo đảm không có rủi ro. Guardrail có thể có nhiều kiểm định; nếu dùng confirmatory family-wise claims, cần kế hoạch multiplicity và coverage phù hợp.

## 3. Dataset tổng hợp và phép tính chuẩn để đối chiếu

### 3.1. Dữ liệu được chốt từ assignment snapshot

Các cột là **số users**, không phải số events:

| Arm | Eligible assigned users | Users có booking confirmed trong 14 ngày | Users có booking đó bị hủy trong 30 ngày tiếp theo | Users có booking không bị hủy |
| --- | ---: | ---: | ---: | ---: |
| **Control** | 10.000 | 1.800 | 54 | 1.746 |
| **Treatment** | 10.000 | 2.000 | 90 | 1.910 |
| **Tổng** | **20.000** | **3.800** | **144** | **3.656** |

Đối soát nội bộ:

- Control: \(1.800-54=1.746\).
- Treatment: \(2.000-90=1.910\).
- Tổng confirmed bookings \(1.800+2.000=3.800\).
- Tổng cancellation users \(54+90=144\).
- Tổng retained-booking users \(1.746+1.910=3.656\).
- Mỗi tử số đều không vượt mẫu số theo định nghĩa.

Theo fixture một booking/user, cancellation users cũng là số canceled bookings. Trong môi trường thực, nếu một user có nhiều bookings, phép trừ bookings−cancellations để ra **retained-booking users** có thể sai. Khi đó phải xác định outcome user-level thật sự: user có ít nhất một booking *còn lại* hoặc toàn bộ booking đã hủy, rồi tính từ canonical booking facts theo grain.

### 3.2. Không nhầm denominators

Giả sử có người hỏi “Treatment tăng tỷ lệ hủy bao nhiêu?” Có hai metric khác nhau:

| Metric | Control | Treatment | Difference |
| --- | ---: | ---: | ---: |
| Cancellation **trên assigned users** | 54/10.000 = **0,54%** | 90/10.000 = **0,90%** | **+0,36 pp** |
| Cancellation **trên booked users** | 54/1.800 = **3,00%** | 90/2.000 = **4,50%** | **+1,50 pp** |

**Guardrail tiền đăng ký là hàng thứ nhất**, vì denominator là toàn bộ assigned users như ITT. Hàng thứ hai mô tả chất lượng bookings có điều kiện; nó hữu ích cho Operations nhưng bị ảnh hưởng bởi ai trở thành booked user (một biến hậu treatment). Không được diễn giải chênh lệch conditional cancellation +1,50 pp như causal effect trên population booked users cố định.

### 3.3. Golden results cho bài dự án

| Chỉ số | Control | Treatment | Chênh lệch T − C |
| --- | ---: | ---: | ---: |
| Assigned users | 10.000 | 10.000 | 0 |
| Booking conversion rate | **18,00%** | **20,00%** | **+2,00 pp** |
| Relative booking uplift | — | — | **+11,11%** so với control |
| Cancellation per assigned user | **0,54%** | **0,90%** | **+0,36 pp** |
| Cancellation per booked user | **3,00%** | **4,50%** | **+1,50 pp** |
| Retained-booking rate | **17,46%** | **19,10%** | **+1,64 pp** |

Đây là bộ giá trị tham chiếu để đối chiếu mã Python/R và truy vấn SQL sau này. Không sử dụng bảng này như dữ liệu thật của doanh nghiệp.

## 4. Gate 0 — kiểm tra experiment integrity trước suy luận

### 4.1. Luồng dữ liệu cần có

~~~mermaid
flowchart TD
    A["Eligibility được chốt trước assignment"] --> B["User-level random assignment 50:50"]
    B --> C["Immutable assignment snapshot + experiment ID"]
    C --> D["Booking confirmed trong 14 ngày"]
    D --> E["Theo dõi cancellation thêm 30 ngày"]
    E --> F["Ingestion buffer + watermarks"]
    F --> G{"Validation và maturity PASS?"}
    G -- "Không" --> H["BLOCK: điều tra/không phát hành causal estimate"]
    G -- "Có" --> I["Freeze analysis dataset tại user grain"]
    I --> J["Tính ITT, guardrail và economics"]
    J --> K["Decision gates + review"]
~~~

### 4.2. Kiểm tra assignment và SRM

Với allocation 50:50, nếu có 20.000 eligible assigned users thì expected count là 10.000 ở mỗi arm.

SRM chi-square statistic minh họa:

\[
\chi^2_{\mathrm{SRM}}=
\frac{(O_C-E_C)^2}{E_C}
+
\frac{(O_T-E_T)^2}{E_T}.
\]

Trong fixture \(O_C=O_T=E_C=E_T=10.000\), nên \(\chi^2=0\), p-value theo chi-square(1) là 1. Điều này chỉ nói **không có dấu hiệu mất cân bằng ở tổng số lượng được ghi nhận**; nó không chứng minh assignment đúng trên mọi platform, market, batch hoặc thời điểm.

Trong production cần điều tra:

- User_id có duy nhất trong experiment không? Một user có bị assign cả hai arm?
- Assignment hash/salt có ổn định? Có tái randomize sau login hoặc reinstall?
- Eligibility được quyết định **trước** assignment hay bị lọc theo outcome/exposure?
- Có SRM trong country, device, app version, signup week hay enrollment batch?
- Có traffic bị mất hoặc delayed logging khác nhau giữa arms?
- Có thay đổi tỷ lệ allocation giữa kỳ hoặc rolling enroll không?

Không “sửa SRM” bằng cách xóa users ở arm đông hoặc reweight tùy tiện. Nếu SRM nghiêm trọng và chưa giải thích được, **hold causal interpretation**.

### 4.3. Baseline comparability

Xem covariates đo **trước assignment**, chẳng hạn market, device, past activity, acquisition source, eligibility tier. So distributions và standardized differences giữa arms nhằm tìm lỗi allocation hoặc data join. Không dùng p-value của hàng chục biến baseline như chứng minh randomization: ngay cả randomized data cũng có thể lệch ngẫu nhiên ở vài biến.

Nếu có baseline covariate đã định trước để cải thiện precision (ví dụ historical activity), có thể dùng regression adjustment/CUPED với protocol phù hợp. Không chọn covariates theo dữ liệu outcome sau khi mở kết quả mà không khai báo exploratory.

### 4.4. Tracking và outcome ascertainment

- Booking confirmation có source of truth độc lập với app event không?
- Một booking ID có bị gửi nhiều lần không?
- Cancellation record có được backfill sau kỳ không?
- Có bookings được tạo nhưng chưa confirmed trong 14 ngày?
- Có users không đủ 14+30 ngày follow-up?
- Có khác biệt logging giữa treatment/control do chính reminder thay đổi instrumentation?
- Có referrals/cross-device identity khiến cùng user ghi thành hai IDs?

Một tình huống đáng ngại: treatment phát nhiều event hơn, nên tracked booking events có thể cao hơn dù database bookings thực tế không đổi. Cần **reconciliation** với transactional source chứ không chỉ event log.

### 4.5. Contamination, noncompliance và interference

Một user assign control nhưng vẫn nhận reminder do cache/config là **contamination**. User assign treatment nhưng tắt notifications là **noncompliance**. ITT vẫn giữ các users theo arm ban đầu; không loại users “không thấy nhắc” để tăng treatment uplift.

Nếu một user chia sẻ lời nhắc cho người khác, hoặc inventory capacity giới hạn khiến bookings của treatment lấy mất slots của control, giả định no-interference có thể bị vi phạm. Khi đó effect trong thử nghiệm cá nhân có thể không bằng effect của rollout toàn hệ thống.

### 4.6. Preflight gate và severity

| Check | PASS khi | Nếu không đạt |
| --- | --- | --- |
| Assignment uniqueness | Một user, một stable arm | FAIL: sửa nguồn hoặc hold |
| Allocation/SRM | Không có SRM chưa giải thích | FAIL/REVIEW tùy protocol |
| Eligibility timing | Rule không dựa vào outcome hậu assignment | FAIL nếu selection bias |
| Outcome completeness | Booking/cancel sources reconciled | FAIL nếu thiếu outcome có hệ thống |
| Maturity | Mỗi user có đủ 14+30 ngày và buffer | Provisional, không final |
| Instrumentation parity | Không differential tracking chưa được giải thích | Hold, điều tra |
| Experiment overlap | Không có conflicting experiment quan trọng chưa kiểm soát | Review/đổi design |
| Source privacy | Chỉ truy cập dữ liệu có quyền, output không lộ PII | Chặn phát hành |

**Giả định để làm bài:** Fixture đã được tổng hợp sau một preflight đạt yêu cầu về logic, độ chín và nguồn dữ liệu. Nhưng chỉ bảng tổng hợp không đủ chứng minh các kiểm tra đó; trong môi trường thật, report phải đính kèm log/checklist có thể kiểm toán.

## 5. Gate 1 — phân tích primary booking conversion

### 5.1. Point estimate và uplift

Control:

\[
\hat p_C=\frac{1.800}{10.000}=0{,}18=18{,}00\%.
\]

Treatment:

\[
\hat p_T=\frac{2.000}{10.000}=0{,}20=20{,}00\%.
\]

**Absolute ITT uplift:**

\[
\hat\Delta_B=\hat p_T-\hat p_C
=0{,}02=\boxed{+2{,}00\text{ pp}}.
\]

**Relative uplift so với control:**

\[
\frac{\hat p_T-\hat p_C}{\hat p_C}
=\frac{0{,}02}{0{,}18}
\approx\boxed{+11{,}11\%}.
\]

Đừng viết “booking conversion tăng 11,11 điểm phần trăm”. Chênh lệch là **2,00 pp** hoặc **11,11% tương đối**. Trên mỗi 10.000 assigned users, chênh lệch kỳ vọng tương ứng **200 booked users** trong fixture.

### 5.2. Standard error và interval

Với hai groups randomized độc lập, mỗi user một binary outcome, dùng unpooled Wald approximation:

\[
SE(\hat\Delta_B)=
\sqrt{
\frac{\hat p_T(1-\hat p_T)}{n_T}
+
\frac{\hat p_C(1-\hat p_C)}{n_C}
}.
\]

Thay số:

\[
SE=
\sqrt{\frac{0{,}20(0{,}80)}{10.000}
+
\frac{0{,}18(0{,}82)}{10.000}}
\approx0{,}005546
=0{,}555\text{ pp}.
\]

Khoảng tin cậy Wald 95%:

\[
\hat\Delta_B\pm1{,}96SE
\approx0{,}0200\pm0{,}01087
\approx\boxed{[+0{,}913;\ +3{,}087]\text{ pp}}.
\]

Trong fixture, khoảng không chứa 0 và cận dưới lớn hơn 0. Nó đáp ứng **primary efficacy gate** được định trước.

Đây là **Wald CI xấp xỉ**, không phải phương pháp interval duy nhất. Đối với dữ liệu có event hiếm, sample nhỏ, cluster randomization, repeated users hoặc sequential monitoring, cần method/variance estimator thích hợp. Một CI phản ánh sampling uncertainty theo design/assumptions, không tự bao trùm instrumentation bias, unmeasured interference hoặc thay đổi population sau rollout.

### 5.3. P-value và cách diễn giải

Kiểm định hai phía \(H_0:\Delta_B=0\) với normal approximation:

\[
z=\frac{0{,}0200}{0{,}005546}\approx3{,}61,
\]

cho p-value hai phía xấp xỉ **0,00031**. Số này không phải xác suất treatment hiệu quả 99,969%; nó là tail probability của statistic dưới giả thuyết null và assumptions của phép kiểm định.

Không chuyển p-value nhỏ thành một cam kết về business value. Cần xét effect size, precision, chi phí và guardrails.

### 5.4. Minimum practically important effect

Giả sử Product đã nêu trước rằng **+1,00 pp** là ngưỡng uplift booking tối thiểu có thể đáng quan tâm trước khi xét rủi ro.

- Point estimate +2,00 pp **lớn hơn** ngưỡng +1,00 pp.
- CI95% [+0,913; +3,087] pp có cận dưới **nhỏ hơn +1,00 pp**.

Vì vậy chưa thể nói rằng dữ liệu đã loại trừ mọi effect thấp hơn +1,00 pp theo tiêu chuẩn CI95% đã chọn. Bằng chứng hỗ trợ uplift dương so với 0, nhưng độ chắc chắn về việc **vượt MPE** thấp hơn.

MPE là ngưỡng gắn với business economics, không phải ranh giới định nghĩa một treatment “có tác động” hay “không có tác động”. Nhóm cần xem chi phí, distribution of outcomes và risk tolerance.

### 5.5. Một câu kết luận đúng

> “Trong 20.000 eligible assigned users, Smart Reminder có ITT booking conversion 20,0% so với 18,0% của control. Chênh lệch +2,00 pp; CI95% Wald xấp xỉ [+0,913; +3,087] pp. Kết quả hỗ trợ uplift dương trên primary metric nếu integrity assumptions đạt, nhưng chưa đủ để quyết định rollout độc lập với cancellation guardrail và economics.”

## 6. Gate 2 — phân tích cancellation safety

### 6.1. Trên mẫu số ITT

Control: \(54/10.000=0,0054=0,54\%\).

Treatment: \(90/10.000=0,0090=0,90\%\).

\[
\hat\Delta_{\mathrm{cancel}}
=0{,}0090-0{,}0054
=\boxed{+0{,}36\text{ pp}}.
\]

Vì outcome là user có booking đủ điều kiện bị hủy trong 30 ngày, và mẫu số là assigned users, risk difference này là một **ITT outcome** nếu randomization và ascertainment hợp lệ. Không cần điều kiện hóa trên việc user đã booking để kiểm định guardrail được tiền đăng ký.

### 6.2. Uncertainty của guardrail

Dùng cùng loại unpooled Wald approximation:

\[
SE_{\mathrm{cancel}}=
\sqrt{\frac{0{,}0090(0{,}9910)}{10.000}
+
\frac{0{,}0054(0{,}9946)}{10.000}}
\approx0{,}001195
=0{,}1195\text{ pp}.
\]

Khoảng 95%:

\[
0{,}36\pm1{,}96(0{,}1195)
\approx\boxed{[+0{,}126;\ +0{,}594]\text{ pp}}.
\]

Guardrail đã chọn yêu cầu **cận trên < +0,20 pp** để coi rủi ro đáng ngại đã được loại trừ. Ở đây cận trên xấp xỉ **+0,594 pp**, lớn hơn +0,20 pp: **safety gate FAIL**. Cả interval còn nằm phía dương, nên dữ liệu có tín hiệu rủi ro cancellation tăng, không phải chỉ do thiếu precision.

Không cần viết “treatment chắc chắn gây ra hủy cho từng người”; kết luận phù hợp là **ước lượng ITT cancellation risk tăng trên population thử nghiệm**, với điều kiện integrity được xác minh. Ngưỡng +0,20 pp là một **quy ước quản trị rủi ro giả định**.

### 6.3. Conditional cancellation không phải cùng estimand

Trong số users đã booking:

- Control \(54/1.800=3{,}00\%\).
- Treatment \(90/2.000=4{,}50\%\).
- Chênh lệch **+1,50 pp**.

Đây là một chỉ số chăm sóc chất lượng booking hữu ích, nhưng các users được book ở hai arms không nhất thiết là cùng loại population: chính treatment có thể làm thêm những users khác quyết định booking. Vì vậy chênh lệch conditional **không tự là causal effect trên “booked users”**. Hãy phân biệt chỉ số này với ITT cancellation per assigned user.

### 6.4. Nếu guardrail còn chưa mature

Giả sử snapshot chỉ đến 05/10: booking users đã có đủ 14 ngày nhưng một số bookings chưa qua 30 ngày cancellation. Khi ấy:

- Không thay “chưa thấy cancellation” bằng không hủy.
- Không gọi 90/10.000 là final cancellation rate nếu nguồn chưa mature.
- Báo provisional, maturity cutoff, số cohort đủ follow-up.
- Phân tích chỉ các cohorts đã mature nếu đó là estimand được định nghĩa và không tạo chọn mẫu lệch; tốt hơn vẫn chờ dữ liệu đủ theo preregistration.

Một primary metric tốt **không được dùng để bỏ qua guardrail chưa chốt**.

## 7. Gate 3 — unit economics và business decision

### 7.1. Giả định kinh tế riêng của fixture

Finance xác nhận trước khi mở kết quả:

| Tham số | Giả định | Ý nghĩa |
| --- | ---: | --- |
| Contribution margin của một booking không hủy | **120.000 VND/booking** | Sau chi phí booking thông thường; chưa trừ Smart Reminder |
| Chi phí feature cho mỗi treatment-assigned user | **1.200 VND/user** | Áp dụng cho mọi users được assign treatment |
| Chi phí feature cho control | **0 VND/user** | Baseline không gửi Smart Reminder |
| Số eligible users trong rollout dự kiến | **200.000 users** | Scenario, không phải số đã quan sát |
| Margin, cost và mix | **Giữ cố định trong tính toán minh họa** | Giả định cần sensitivity trong thực tế |

Không mặc định margin là GMV hoặc revenue. Nếu contribution margin 120.000 VND đã tính đủ refund/cancel costs hay chưa phải được Finance xác minh. Trong fixture, một booking bị hủy không đóng góp margin retained. Nếu cancellation gây thêm thiệt hại vận hành, model economics này còn có thể **lạc quan**.

### 7.2. Retained-booking effect

Control retained booking rate:

\[
\hat p_{C,R}=\frac{1.746}{10.000}=17{,}46\%.
\]

Treatment:

\[
\hat p_{T,R}=\frac{1.910}{10.000}=19{,}10\%.
\]

Chênh lệch:

\[
\hat\Delta_R=19{,}10\%-17{,}46\%
=\boxed{+1{,}64\text{ pp}}.
\]

Ở sample size 10.000 treatment users, đây là **164 retained-booking users nhiều hơn** so với control có cùng số users, dưới fixture. Không khẳng định 164 là một tập con xác định của 200 booked users tăng thêm; đây là **chênh lệch giữa hai tổng**.

### 7.3. Incremental contribution point estimate

Trên một treatment-assigned user:

\[
\begin{aligned}
\Delta \mathrm{Contribution}/user
&=\hat\Delta_R\times120.000-1.200\\
&=0{,}0164\times120.000-1.200\\
&=1.968-1.200\\
&=\boxed{+768\text{ VND/user}}.
\end{aligned}
\]

Trong đúng **10.000** users ở mỗi arm của fixture:

\[
164\times120.000-10.000\times1.200
=19.680.000-12.000.000
=\boxed{+7.680.000\text{ VND}}.
\]

Nếu áp point estimate cho scenario **200.000 eligible users**:

\[
200.000\times768
=\boxed{+153.600.000\text{ VND}}.
\]

Đây là **scenario extrapolation**, không phải actual realized profit và càng không phải một forecast chắc chắn. Nó giả định effect, cancellation mix, margin và cost không đổi khi rollout mở rộng. Scale có thể làm tăng notification fatigue, thay đổi user mix, inventory constraints hoặc compliance cost.

### 7.4. Uncertainty của net contribution

Vì mỗi user fixture chỉ có một booking đủ điều kiện, retained booking là binary user outcome. Với hai arms độc lập:

\[
SE_R=
\sqrt{\frac{0{,}1910(0{,}8090)}{10.000}
+
\frac{0{,}1746(0{,}8254)}{10.000}}
\approx0{,}005465.
\]

Khoảng Wald 95% cho retained-booking risk difference:

\[
0{,}0164\pm1{,}96(0{,}005465)
\approx[0{,}005689;\ 0{,}027111],
\]

tương đương **[+0,569; +2,711] pp**.

Giữ margin và feature cost **cố định theo giả định**, ta biến đổi tuyến tính interval này:

\[
\Delta\mathrm{Contribution}/user
\approx
[-517;\ +2.053]\text{ VND/user}.
\]

Với 200.000 users, khoảng minh họa từ sampling uncertainty khoảng **[−103,5; +410,7] triệu VND**.

**Điểm quan trọng:** cận dưới của incremental contribution vẫn **âm**; economic gate đòi cận dưới dương nên **FAIL**. Khoảng trên chỉ phản ánh uncertainty của retained-booking rate theo giả định binomial/Wald và *fixed* margin/cost. Nó **không** tính uncertainty của unit margin, cost inflation, market shift, repeat usage, cannibalization, spillovers hay tính bất định của 200.000 users tương lai. Đây không phải prediction interval cho lợi nhuận rollout.

### 7.5. Vì sao economics của booked users khác retained bookings?

Nếu ai đó tính \(\hat\Delta_B\times120.000-1.200\), họ sẽ ra:

\[
0{,}0200\times120.000-1.200
=\boxed{+1.200\text{ VND/user}}.
\]

Con số này **cao hơn** +768 VND/user vì nhầm mọi confirmed bookings là bookings thực sự giữ lại, bỏ qua cancellations. Với fixture, economics đã quy định margin chỉ phát sinh ở booking không hủy, nên phải dùng **retained-booking difference**.

Để cải thiện financial model thực tế, cần biết thêm cancellation penalty, refund costs, service fulfillment cost, repeat booking/LTV, cannibalization và marginal infrastructure cost.

## 8. Gộp các bằng chứng thành một quyết định

### 8.1. Decision scorecard

Tất cả ngưỡng trong bảng sau được coi là **đã đăng ký trước khi mở kết quả**.

| Cổng | Tiêu chí | Kết quả thực tế fixture | Trạng thái |
| --- | --- | --- | --- |
| Data integrity | Randomization, logging, maturity và join checks đạt | Giả định preflight đạt; cần evidence thực tế nếu production | **PASS có điều kiện** |
| Primary efficacy | Cận dưới CI95% của booking uplift > 0 pp | **+0,913 pp** | **PASS** |
| Practical effect | Xem hiệu quả có đủ chắc vượt MPE +1,00 pp | Cận dưới **+0,913 pp** thấp hơn MPE | **CHƯA ĐƯỢC XÁC NHẬN** |
| Cancellation safety | Cận trên CI95% của cancellation ITT uplift < +0,20 pp | **+0,594 pp** | **FAIL** |
| Economic downside | Cận dưới CI95% của net contribution/user > 0 | Khoảng **−517 VND/user** | **FAIL** |

Đây không phải một phép “bỏ phiếu đa số”. Primary metric PASS **không bù trừ** cho safety FAIL. Nếu ngưỡng safety đã được chọn vì rủi ro khách hàng hoặc chi phí vận hành, đổi ngưỡng sau khi nhìn kết quả để được launch sẽ là **post-hoc decision-rule shopping**.

### 8.2. Khuyến nghị chính của dự án

**Không triển khai 100% Smart Reminder trên cơ sở dữ liệu này.**

Nên:

1. **Hold rollout mở rộng** theo quy trình phê duyệt; nếu đang chạy một phần, đánh giá dừng hoặc giới hạn exposure theo policy an toàn và nhu cầu đo lường.
2. Yêu cầu **Operations + Product** điều tra nguyên nhân cancellation cao: nội dung nhắc quá khẩn cấp, booking availability, hiểu nhầm điều khoản, khoảng cách từ reminder tới confirmation, segment/market mix.
3. Yêu cầu **Data Engineering + Analytics** đối soát booking và cancellation theo source of truth, maturity, unique users, channel, device, market và policy version; bảo đảm không có differential measurement.
4. Xem xét một **variant giảm hủy** hoặc thay đổi targeting/UX dựa trên nghiên cứu; giả thuyết này cần được kiểm tra, không được gọi là causal finding từ subgroup exploration.
5. Thiết kế **thử nghiệm mới có preregistration** về efficacy, safety, economics và stopping rule; chỉ rollout theo từng pha nếu các gate được phê duyệt đạt.

Trong một tổ chức có policy cho phép controlled rollout dù chưa đạt economic lower bound, người chịu trách nhiệm vẫn cần biện hộ bằng expected utility/risk appetite và safety thresholds. Nhưng **không được tuyên bố bài test hiện tại chứng minh an toàn cho full launch**.

### 8.3. Vì sao không chọn “staged rollout ngay”?

Staged rollout có thể giảm mức tiếp xúc rủi ro so với full rollout, nhưng **không tự sửa một safety signal đang có**. Nếu guardrail đã cho thấy cancellation tăng, cần kiểm tra tính hợp lệ và quyết định liệu có thể tiếp tục exposure theo policy hay phải dừng. Chỉ khi risk owner phê duyệt, mới cân nhắc một rollout cực nhỏ có monitoring/rollback để thu thập dữ liệu bổ sung, hoặc tốt hơn là thử variant đã giảm nguy cơ.

Một quyết định chính xác cần mô tả loại hành động:

- **LAUNCH:** Triển khai rộng khi efficacy, safety, economics và integrity đạt.
- **STAGED ROLLOUT:** Mở rộng từng giai đoạn có guardrails đạt, với monitoring và rollback.
- **HOLD:** Chưa tăng exposure; điều tra và/hoặc thử nghiệm tiếp.
- **ROLLBACK:** Rút tính năng nếu đang chạy và vi phạm ngưỡng rủi ro hoặc integrity.

Trong case này, quyết định đề xuất là **HOLD BROAD ROLLOUT**, không phải LAUNCH. Nếu treatment đang gây hại vượt ngưỡng an toàn vận hành, safety owner có thể yêu cầu **ROLLBACK** ở phần hiện hữu.

### 8.4. Điều gì có thể làm thay đổi quyết định?

| Bằng chứng mới | Ảnh hưởng đến quyết định |
| --- | --- |
| Tìm thấy bug làm ghi nhận hủy sai ở treatment | Rebuild snapshot, revalidate và reanalyze trước khi kết luận |
| Safety signal giữ nguyên qua transactional source | Củng cố lý do hold/rollback |
| Variant mới loại được trigger hủy và test đạt safety | Có thể xem xét staged rollout |
| Unit margin thực tế thấp hơn 120.000 VND | Economics xấu hơn |
| Cost feature giảm đủ nhiều | Economics có thể cải thiện nhưng safety gate vẫn độc lập |
| Incrementality giảm ở user/market khác | Không thể extrapolate point estimate trực tiếp sang 200.000 users |
| Sample size lớn hơn nhưng có bias đo lường | Thêm sample không sửa bias |

### 8.5. Cẩn trọng với subgroup “winner”

Giả sử exploratory slice thấy treatment rất tốt ở returning users nhưng cancellation chủ yếu ở new users. Không vội rollout chỉ returning users:

- Segment có đo **trước assignment** không?
- Subgroup được pre-specified hay phát hiện sau khi nhìn outcome?
- Có interaction evidence với uncertainty đủ không?
- Có nhiều slices được thử hay không?
- Denominator và follow-up của từng slice thế nào?
- Segment rule có thể triển khai ổn định theo thời điểm không?
- Differential cancellation trong subgroup có phải do composition/measurement?

Subgroup targeting có thể là **giả thuyết cho thử nghiệm tiếp theo**, không mặc nhiên là giải pháp đã chứng minh.

## 9. Xây dựng dataset phân tích đúng grain bằng SQL

Trong production, bước đầu là tạo **một dòng/eligible assigned user** với các outcome flags, không aggregate event rows trực tiếp. Ví dụ dưới đây minh họa cú pháp PostgreSQL và hợp đồng cột; không phải SQL đã chạy trên cơ sở dữ liệu thực.

### 9.1. Data dictionary tối thiểu

| Bảng | Grain | Cột cần |
| --- | --- | --- |
| experiment_assignments | Một row/user/experiment | experiment_id, user_id, arm, assigned_at_utc, eligible_preassignment |
| bookings | Một row/booking canonical | booking_id, user_id, confirmed_at_utc, cancelled_at_utc |
| source_watermarks | Theo source/partition | source_name, max_event_time, ingested_at, snapshot_id |

Ràng buộc quan trọng:

- Một user phải giữ đúng **một arm** trong experiment.
- Eligibility không được xác định lại bằng hành vi sau assignment.
- Bookings phải được deduplicate tại booking_id canonical.
- Timestamps lưu kiểu timezone-aware, event time và ingestion time phân biệt.
- cancelled_at_utc rỗng chỉ được diễn giải “chưa hủy trong cửa sổ” **khi đã chứng minh outcome mature**; nếu không, là pending/unknown.
- Truy vấn ở snapshot được chốt, không tự động dùng trạng thái live bị thay đổi sau as-of.

### 9.2. Query tạo user-level outcomes

~~~sql
-- PostgreSQL illustration. Snapshot inputs must be frozen and validated.
-- Full outcome maturity and source watermarks are mandatory preconditions.
WITH eligible_assignments AS (
    SELECT
        user_id,
        arm,
        assigned_at_utc
    FROM experiment_assignments
    WHERE experiment_id = 'smart-reminder-2026-09'
      AND eligible_preassignment = TRUE
      AND assigned_at_utc >=
          TIMESTAMPTZ '2026-08-31 17:00:00+00'
      AND assigned_at_utc <
          TIMESTAMPTZ '2026-09-14 17:00:00+00'
),
user_outcomes AS (
    SELECT
        a.user_id,
        a.arm,
        EXISTS (
            SELECT 1
            FROM bookings AS b
            WHERE b.user_id = a.user_id
              AND b.confirmed_at_utc >= a.assigned_at_utc
              AND b.confirmed_at_utc <
                  a.assigned_at_utc + INTERVAL '14 days'
        ) AS booked_14d,
        EXISTS (
            SELECT 1
            FROM bookings AS b
            WHERE b.user_id = a.user_id
              AND b.confirmed_at_utc >= a.assigned_at_utc
              AND b.confirmed_at_utc <
                  a.assigned_at_utc + INTERVAL '14 days'
              AND b.cancelled_at_utc >= b.confirmed_at_utc
              AND b.cancelled_at_utc <
                  b.confirmed_at_utc + INTERVAL '30 days'
        ) AS cancelled_30d,
        EXISTS (
            SELECT 1
            FROM bookings AS b
            WHERE b.user_id = a.user_id
              AND b.confirmed_at_utc >= a.assigned_at_utc
              AND b.confirmed_at_utc <
                  a.assigned_at_utc + INTERVAL '14 days'
              AND (
                  b.cancelled_at_utc IS NULL
                  OR b.cancelled_at_utc >=
                     b.confirmed_at_utc + INTERVAL '30 days'
              )
        ) AS retained_booking
    FROM eligible_assignments AS a
),
arm_counts AS (
    SELECT
        arm,
        COUNT(*) AS assigned_users,
        COUNT(*) FILTER (WHERE booked_14d) AS booked_users,
        COUNT(*) FILTER (WHERE cancelled_30d)
            AS cancelled_users,
        COUNT(*) FILTER (WHERE retained_booking)
            AS retained_users
    FROM user_outcomes
    GROUP BY arm
)
SELECT
    arm,
    assigned_users,
    booked_users,
    cancelled_users,
    retained_users,
    booked_users::numeric /
        NULLIF(assigned_users, 0) AS booking_rate,
    cancelled_users::numeric /
        NULLIF(assigned_users, 0) AS cancel_rate_itt,
    retained_users::numeric /
        NULLIF(assigned_users, 0) AS retained_rate
FROM arm_counts
ORDER BY arm;
~~~

**Giải thích về multi-booking users:** Các flags sử dụng EXISTS để giữ một row/user. Nếu một user có hai bookings, một hủy và một giữ, cả cancelled_30d và retained_booking có thể TRUE; do đó không được lấy booked_users−cancelled_users để suy retained_users trong production. Fixture một booking/user khiến phép trừ ở bảng tổng hợp mục 3 đúng.

**Điểm bắt buộc:** Query trên không tự kiểm tra SRM, duplicate assignment, timestamp source, cancellation missingness hoặc watermarks. Chỉ chạy trên nguồn canonical **đã được preflight**. Trong production, cố định input snapshot và thêm yêu cầu as-of/CDC thích hợp; chỉ lọc bằng event timestamp không bảo đảm lịch sử snapshot nếu bản ghi bị sửa sau này.

### 9.3. Diagnostic queries: uniqueness và booking integrity

~~~sql
-- Must return zero rows for the exact frozen experiment assignment cohort.
SELECT user_id, COUNT(*) AS assignment_rows,
       COUNT(DISTINCT arm) AS distinct_arms
FROM experiment_assignments
WHERE experiment_id = 'smart-reminder-2026-09'
GROUP BY user_id
HAVING COUNT(*) <> 1 OR COUNT(DISTINCT arm) <> 1;

-- Canonical booking ID should be unique.
SELECT booking_id, COUNT(*) AS row_count
FROM bookings
GROUP BY booking_id
HAVING COUNT(*) <> 1;
~~~

Query trên là minh họa kiểm tra toàn bảng booking canonical và experiment; trong hệ thống lớn, áp dụng partition/snapshot filter phù hợp và chính sách quarantine. Đừng thêm DISTINCT ở cuối một join phình dữ liệu chỉ để che duplicate.

### 9.4. Vì sao không dùng click denominator?

Query sai thường gặp:

~~~sql
-- WRONG estimand for an ITT experiment:
-- treatment-specific click/exposure filters can induce selection.
SELECT arm,
       COUNT(*) FILTER (WHERE booked_14d)::numeric
         / NULLIF(COUNT(*) FILTER (WHERE clicked), 0) AS bad_rate
FROM user_outcomes_with_clicks
GROUP BY arm;
~~~

Click là hành vi **sau assignment**. Lọc denominator theo click sẽ biến population khác nhau giữa arms và làm mất diễn giải ITT. Có thể báo click-through rate như secondary behavior metric, nhưng phải nêu estimand và design riêng.

## 10. Thực hành Python/pandas: phân tích tái lập từ dữ liệu tổng hợp

Phần này sử dụng **Python 3, pandas, NumPy** và thư viện chuẩn math. Chạy các khối tuần tự trong cùng một session. Mã dưới đây là **hướng dẫn**, không phải mã đã được thực thi hoặc xác nhận bằng runtime trong quy trình soạn bài.

### 10.1. Đọc fixture với dữ liệu tạo ngay trong bài

~~~python
import math
import numpy as np
import pandas as pd

ab = pd.DataFrame([
    ("control",   10_000, 1_800, 54, 1_746),
    ("treatment", 10_000, 2_000, 90, 1_910),
], columns=[
    "arm", "assigned_users", "booked_users",
    "cancelled_users", "retained_users"
]).set_index("arm")

assert set(ab.index) == {"control", "treatment"}
assert ab.index.is_unique
assert ab["assigned_users"].gt(0).all()
assert ab["booked_users"].le(ab["assigned_users"]).all()
assert ab["cancelled_users"].le(ab["booked_users"]).all()
assert ab["retained_users"].eq(
    ab["booked_users"] - ab["cancelled_users"]
).all()  # ONLY because fixture assumes max 1 booking/user.
assert ab["assigned_users"].sum() == 20_000
assert ab["booked_users"].sum() == 3_800
assert ab["cancelled_users"].sum() == 144
assert ab["retained_users"].sum() == 3_656

print(ab)
~~~

### 10.2. Tính CR và chênh lệch

~~~python
for numerator, rate_col in [
    ("booked_users", "booking_rate"),
    ("cancelled_users", "cancel_rate_itt"),
    ("retained_users", "retained_rate"),
]:
    ab[rate_col] = ab[numerator] / ab["assigned_users"]

ab["cancel_rate_conditional"] = (
    ab["cancelled_users"] / ab["booked_users"]
)

def diff(col):
    return float(ab.loc["treatment", col] - ab.loc["control", col])

primary_diff = diff("booking_rate")
cancel_diff = diff("cancel_rate_itt")
retained_diff = diff("retained_rate")
relative_booking_uplift = (
    primary_diff / ab.loc["control", "booking_rate"]
)

assert np.isclose(primary_diff, .0200)
assert np.isclose(cancel_diff, .0036)
assert np.isclose(retained_diff, .0164)
assert np.isclose(relative_booking_uplift, 1/9)
assert np.isclose(ab.loc["control", "cancel_rate_conditional"], .03)
assert np.isclose(ab.loc["treatment", "cancel_rate_conditional"], .045)

print(ab[[
    "booking_rate", "cancel_rate_itt",
    "cancel_rate_conditional", "retained_rate"
]])
print({
    "booking_uplift_pp": 100 * primary_diff,
    "booking_uplift_relative_pct": 100 * relative_booking_uplift,
    "cancel_risk_diff_pp": 100 * cancel_diff,
    "retained_risk_diff_pp": 100 * retained_diff,
})
~~~

### 10.3. Tính interval và p-value thống nhất

Hàm minh họa **unpooled Wald** cho risk difference của hai nhóm user độc lập. Giá trị normal p-value tính qua complementary error function. Đây là approximation; không thay thế method của experiment protocol khi có cluster randomization, repeated units hoặc sequential inference.

~~~python
def unpooled_wald_difference(table, success_col, n_col="assigned_users"):
    n_c = float(table.loc["control", n_col])
    n_t = float(table.loc["treatment", n_col])
    p_c = float(table.loc["control", success_col]) / n_c
    p_t = float(table.loc["treatment", success_col]) / n_t

    estimate = p_t - p_c
    se = math.sqrt(
        p_c * (1.0 - p_c) / n_c
        + p_t * (1.0 - p_t) / n_t
    )
    lower = estimate - 1.96 * se
    upper = estimate + 1.96 * se
    z = estimate / se if se > 0 else float("nan")
    p_value = (
        math.erfc(abs(z) / math.sqrt(2))
        if math.isfinite(z) else float("nan")
    )
    return {
        "control_rate": p_c,
        "treatment_rate": p_t,
        "difference": estimate,
        "se": se,
        "ci95": (lower, upper),
        "z": z,
        "p_two_sided_approx": p_value,
    }

primary = unpooled_wald_difference(ab, "booked_users")
cancellation = unpooled_wald_difference(ab, "cancelled_users")
retained = unpooled_wald_difference(ab, "retained_users")

for label, result in [
    ("primary", primary),
    ("cancellation", cancellation),
    ("retained", retained),
]:
    print(label, {
        "diff_pp": 100 * result["difference"],
        "se_pp": 100 * result["se"],
        "ci95_pp": tuple(100 * x for x in result["ci95"]),
        "p_two_sided_approx": result["p_two_sided_approx"],
    })
~~~

### 10.4. Kiểm tra kết quả mong đợi

~~~python
assert np.isclose(primary["difference"], .0200)
assert np.isclose(primary["se"], .005546, atol=.000002)
assert np.isclose(primary["ci95"][0] * 100, .913, atol=.005)
assert np.isclose(primary["ci95"][1] * 100, 3.087, atol=.005)

assert np.isclose(cancellation["difference"], .0036)
assert np.isclose(cancellation["se"], .0011954, atol=.000002)
assert np.isclose(cancellation["ci95"][0] * 100, .126, atol=.005)
assert np.isclose(cancellation["ci95"][1] * 100, .594, atol=.005)

assert np.isclose(retained["difference"], .0164)
assert np.isclose(retained["ci95"][0] * 100, .569, atol=.005)
assert np.isclose(retained["ci95"][1] * 100, 2.711, atol=.005)
print("Arithmetic checks against the lesson's golden values: PASS")
~~~

Lưu ý: các assertions trên là **checks được viết để người học chạy**, không phải bằng chứng chúng đã được chạy thành công trong quy trình soạn tài liệu.

### 10.5. Tính decision gates từ các con số

~~~python
primary_gate = primary["ci95"][0] > 0

max_allowed_cancel_uplift_pp = .20
cancel_gate = (
    cancellation["ci95"][1] * 100
    < max_allowed_cancel_uplift_pp
)

margin_per_retained_booking_vnd = 120_000
feature_cost_per_assigned_vnd = 1_200

net_contribution_per_user = (
    retained["difference"] * margin_per_retained_booking_vnd
    - feature_cost_per_assigned_vnd
)
net_ci95 = tuple(
    rd * margin_per_retained_booking_vnd
    - feature_cost_per_assigned_vnd
    for rd in retained["ci95"]
)
economic_gate = net_ci95[0] > 0

assert primary_gate is True
assert cancel_gate is False
assert economic_gate is False
assert np.isclose(net_contribution_per_user, 768.0)
assert net_ci95[0] < 0 < net_ci95[1]

decision = (
    "CONSIDER_ROLLOUT" if all([
        primary_gate, cancel_gate, economic_gate
    ]) else "HOLD_BROAD_ROLLOUT"
)

print({
    "primary_gate": primary_gate,
    "cancel_safety_gate": cancel_gate,
    "economic_gate": economic_gate,
    "net_vnd_per_user_point": net_contribution_per_user,
    "net_vnd_per_user_ci95": net_ci95,
    "decision": decision,
})
~~~

Hàm trên chỉ xử lý **ba cổng định lượng**; trong thực tế còn phải check integrity, source completeness, stakeholder approvals và business context. Ngay cả khi ba cổng đều true, chương trình không nên tự ý launch mà không có người phê duyệt và monitoring plan.

### 10.6. Scenario 200.000 users và sensitivity

~~~python
rollout_users = 200_000
point_rollout_vnd = rollout_users * net_contribution_per_user
range_rollout_vnd = tuple(
    rollout_users * value for value in net_ci95
)
assert np.isclose(point_rollout_vnd, 153_600_000)

scenarios = pd.DataFrame([
    ("base_margin_120k_cost_1.2k", 120_000, 1_200),
    ("margin_90k_cost_1.2k", 90_000, 1_200),
    ("margin_60k_cost_1.2k", 60_000, 1_200),
    ("margin_120k_cost_2.4k", 120_000, 2_400),
], columns=["scenario", "margin_vnd", "feature_cost_vnd"])

scenarios["net_vnd_per_user_point"] = (
    retained["difference"] * scenarios["margin_vnd"]
    - scenarios["feature_cost_vnd"]
)
scenarios["net_vnd_200k_users_point"] = (
    scenarios["net_vnd_per_user_point"] * rollout_users
)

assert np.allclose(
    scenarios["net_vnd_per_user_point"],
    [768, 276, -216, -432]
)
print(scenarios.to_string(index=False))
print("Point rollout VND:", point_rollout_vnd)
print("Mapped sampling interval VND:", range_rollout_vnd)
~~~

Scenario table:

| Margin/booking | Feature cost/user | Net contribution/user từ point estimate | Diễn giải |
| ---: | ---: | ---: | --- |
| 120.000 VND | 1.200 VND | **+768 VND** | Base giả định |
| 90.000 VND | 1.200 VND | **+276 VND** | Vẫn dương theo point |
| 60.000 VND | 1.200 VND | **−216 VND** | Âm theo point |
| 120.000 VND | 2.400 VND | **−432 VND** | Âm theo point |

Break-even retained uplift ở base economics:

\[
\Delta_R^{break-even}
=\frac{1.200}{120.000}
=0{,}01=\boxed{+1{,}00\text{ pp}}.
\]

Point estimate retained uplift +1,64 pp vượt break-even +1,00 pp, nhưng cận dưới CI95% +0,569 pp còn dưới break-even. Chính sự khác biệt giữa point scenario và downside uncertainty giải thích vì sao **không đủ cơ sở vượt economic gate**.

## 11. Thực hành base R: phép tính độc lập

Phần này dùng **base R**, không cần package ngoài. Chạy các khối trong cùng R session. Mã dùng phép tính binomial/Wald như Python; chưa được thực thi trong quy trình soạn bài.

### 11.1. Tạo input và kiểm tra invariants

~~~r
ab <- data.frame(
  arm=c("control","treatment"),
  assigned_users=c(10000L,10000L),
  booked_users=c(1800L,2000L),
  cancelled_users=c(54L,90L),
  retained_users=c(1746L,1910L),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(ab)==2L,
  !anyDuplicated(ab$arm),
  all(ab$assigned_users>0),
  all(ab$booked_users<=ab$assigned_users),
  all(ab$cancelled_users<=ab$booked_users),
  all(ab$retained_users==
      ab$booked_users-ab$cancelled_users),
  sum(ab$assigned_users)==20000L,
  sum(ab$booked_users)==3800L,
  sum(ab$cancelled_users)==144L,
  sum(ab$retained_users)==3656L
)
print(ab)
~~~

### 11.2. Tính rates và differences

~~~r
ab$booking_rate <- ab$booked_users/ab$assigned_users
ab$cancel_rate_itt <- ab$cancelled_users/ab$assigned_users
ab$retained_rate <- ab$retained_users/ab$assigned_users
ab$cancel_rate_conditional <- (
  ab$cancelled_users/ab$booked_users
)

get_rate <- function(arm_name, metric_name) {
  ab[ab$arm==arm_name,metric_name]
}
diff_rate <- function(metric_name) {
  get_rate("treatment",metric_name) -
    get_rate("control",metric_name)
}

stopifnot(
  abs(diff_rate("booking_rate")-.02)<1e-12,
  abs(diff_rate("cancel_rate_itt")-.0036)<1e-12,
  abs(diff_rate("retained_rate")-.0164)<1e-12,
  abs(get_rate("control","cancel_rate_conditional")-.03)<1e-12,
  abs(get_rate("treatment","cancel_rate_conditional")-.045)<1e-12
)
print(ab)
~~~

### 11.3. Tính CI95% và p-value xấp xỉ

~~~r
wald_two_arm <- function(success_name) {
  ctrl <- ab[ab$arm=="control",]
  trt <- ab[ab$arm=="treatment",]
  pc <- ctrl[[success_name]]/ctrl$assigned_users
  pt <- trt[[success_name]]/trt$assigned_users
  effect <- pt-pc
  se <- sqrt(
    pc*(1-pc)/ctrl$assigned_users +
    pt*(1-pt)/trt$assigned_users
  )
  z <- effect/se
  lower <- effect-1.96*se
  upper <- effect+1.96*se
  list(
    rate_control=pc,
    rate_treatment=pt,
    diff=effect,
    se=se,
    ci95=c(lower,upper),
    z=z,
    p_two_sided=2*pnorm(-abs(z))
  )
}

primary <- wald_two_arm("booked_users")
cancellation <- wald_two_arm("cancelled_users")
retained <- wald_two_arm("retained_users")

print(primary)
print(cancellation)
print(retained)

stopifnot(
  abs(primary$diff-.0200)<1e-12,
  abs(cancellation$diff-.0036)<1e-12,
  abs(retained$diff-.0164)<1e-12,
  abs(100*primary$ci95[1]-.913)<.005,
  abs(100*primary$ci95[2]-3.087)<.005,
  abs(100*cancellation$ci95[1]-.126)<.005,
  abs(100*cancellation$ci95[2]-.594)<.005,
  abs(100*retained$ci95[1]-.569)<.005,
  abs(100*retained$ci95[2]-2.711)<.005
)
~~~

### 11.4. Economics và decision rule

~~~r
margin_per_retained_vnd <- 120000
feature_cost_per_assigned_vnd <- 1200
target_rollout_users <- 200000
max_cancel_uplift_pp <- .20

net_per_user_point <- (
  retained$diff*margin_per_retained_vnd -
  feature_cost_per_assigned_vnd
)
net_ci95 <- (
  retained$ci95*margin_per_retained_vnd -
  feature_cost_per_assigned_vnd
)

primary_pass <- primary$ci95[1]>0
cancel_pass <- (100*cancellation$ci95[2]) < max_cancel_uplift_pp
economic_pass <- net_ci95[1]>0
all_pass <- primary_pass && cancel_pass && economic_pass

stopifnot(
  isTRUE(primary_pass),
  identical(cancel_pass,FALSE),
  identical(economic_pass,FALSE),
  abs(net_per_user_point-768)<1e-9,
  net_ci95[1]<0,
  net_ci95[2]>0
)

print(list(
  primary_pass=primary_pass,
  cancel_pass=cancel_pass,
  economic_pass=economic_pass,
  decision=if(all_pass) "CONSIDER_ROLLOUT" else "HOLD_BROAD_ROLLOUT",
  net_per_user_vnd=net_per_user_point,
  net_per_user_ci95=net_ci95,
  point_rollout_vnd=target_rollout_users*net_per_user_point,
  mapped_rollout_ci95_vnd=target_rollout_users*net_ci95
))
~~~

### 11.5. Sensitivity theo business assumptions

~~~r
scenarios <- data.frame(
  scenario=c(
    "base","margin90k","margin60k","cost2_4k"
  ),
  margin_vnd=c(120000,90000,60000,120000),
  feature_cost_vnd=c(1200,1200,1200,2400)
)
scenarios$net_vnd_per_user <- (
  retained$diff*scenarios$margin_vnd -
  scenarios$feature_cost_vnd
)
stopifnot(all(abs(
  scenarios$net_vnd_per_user-c(768,276,-216,-432)
)<1e-9))
print(scenarios)
~~~

**R và Python phải khớp các phép tính số học** nếu cùng fixture và formulas. Tuy nhiên, hai chương trình đồng ý về một kết quả không chứng minh dữ liệu production đầy đủ, randomization đúng hay policy triển khai phù hợp. Cần tách validation kỹ thuật khỏi đánh giá học thuật và quyết định.

## 12. Trình bày kết quả bằng biểu đồ có uncertainty

### 12.1. Visual nào giúp ra quyết định?

Đề xuất một **interval plot** ở đơn vị điểm phần trăm:

- Primary booking uplift: **+2,00 pp**, CI95% **[+0,913; +3,087] pp**, đường tham chiếu 0.
- Cancellation ITT risk uplift: **+0,36 pp**, CI95% **[+0,126; +0,594] pp**, tham chiếu 0 và ngưỡng safety **+0,20 pp**.
- Retained booking uplift: **+1,64 pp**, CI95% **[+0,569; +2,711] pp**, tham chiếu break-even +1,00 pp.

Không trộn effect sizes khác nhau trong một “score” tùy tiện. Biểu đồ nên ghi **n=10.000 assigned users/arm**, CI method và data maturity. Nếu plot nhiều metrics chung một scale, cần rõ ý nghĩa khác nhau của metrics; tốt nhất tách panel.

### 12.2. Mã Matplotlib tùy chọn

Khối này cần thêm **matplotlib** và chạy sau khối Python mục 10.

~~~python
import matplotlib.pyplot as plt

items = [
    ("Booking uplift", primary, 0.0),
    ("Cancellation risk uplift", cancellation, .20),
    ("Retained booking uplift", retained, 1.00),
]

fig, axes = plt.subplots(1, 3, figsize=(14, 3.5))
for ax, (label, result, threshold_pp) in zip(axes, items):
    estimate_pp = 100 * result["difference"]
    lower_pp, upper_pp = (100*x for x in result["ci95"])
    ax.errorbar(
        [estimate_pp], [0],
        xerr=[
            [estimate_pp - lower_pp],
            [upper_pp - estimate_pp]
        ],
        fmt="o", capsize=5
    )
    ax.axvline(0, linewidth=1, linestyle=":")
    if threshold_pp != 0:
        ax.axvline(threshold_pp, linestyle="--")
    ax.set_title(label)
    ax.set_xlabel("Treatment − control (percentage points)")
    ax.set_yticks([])
    ax.set_ylim(-.5, .5)
    ax.grid(axis="x", alpha=.2)

fig.suptitle(
    "ITT differences and approximate Wald 95% intervals"
)
fig.tight_layout()
plt.show()
~~~

**Lưu ý:** Đường threshold của primary đặt 0 là efficacy, cancellation đặt +0,20 pp là risk tolerance, còn retained đặt +1,00 pp là financial break-even ở base economics. Đường threshold **không thay thế** việc báo đầy đủ policy và uncertainty.

### 12.3. Tránh biểu đồ dẫn đến quyết định sai

- Không chỉ vẽ booking uplift mà giấu cancellation.
- Không lấy 18% và 20% làm bar chart với trục y bị cắt để tạo ấn tượng uplift cực lớn.
- Không dùng số p-value như kích thước effect.
- Không làm nổi bật +153,6 triệu VND như “lợi nhuận chắc chắn” mà giấu downside interval.
- Không báo conditional cancellation +1,50 pp như cùng metric với cancellation ITT +0,36 pp.
- Không bỏ qua rằng reference population của thử nghiệm có thể khác rollout 200.000 users.

## 13. Phân tích độ nhạy và kiểm tra giả định để tránh overclaim

### 13.1. Những giả định nào đang gánh kết luận?

| Giả định | Nếu không đúng | Cách kiểm tra hoặc giảm thiểu |
| --- | --- | --- |
| Random assignment ổn định | ITT contrast có thể bị selection | Assignment log, stable hashing, SRM by segment |
| Outcome đo như nhau hai arms | Tracking differential có thể tạo uplift giả | Booking database, reconciliation, event QA |
| Booking/cancel maturity đầy đủ | Guardrail hủy bị đánh giá thấp | Watermarks, user-level follow-up, late-event audit |
| Một booking/user trong fixture | Retained=booked−cancel có thể không đúng | Recompute user outcome bằng canonical booking IDs |
| User outcomes độc lập | Wald SE có thể sai | Cluster-aware design/SE, check repeated assignment |
| Không có interference quan trọng | Rollout effect khác experimental effect | Inventory/capacity/network-effect assessment |
| Margin 120.000 VND/retained booking | Net contribution sai | Finance source/version, cohort margin breakdown |
| Cost 1.200 VND/assigned user | Net contribution sai | Actual sending/infra/operational cost audit |
| Treatment effect ổn định khi scale | Scenario 200.000 users không hợp lệ | Stratified ramp + holdout, population drift monitoring |

### 13.2. Causal inference và external validity

Randomization, nếu thực hiện tốt, hỗ trợ causal **ITT effect của assignment** trong population và thời gian thử nghiệm. Nó **không tự bảo đảm**:

- Effect khi mọi user cùng nhận reminder và khả năng đặt dịch vụ/inventory thay đổi.
- Effect cho market chưa được thử, thiết bị khác hoặc users mới.
- Effect của việc “thực sự nhìn thấy reminder” nếu exposure phụ thuộc user behavior.
- Long-term retention/LTV khi test chỉ đo 14+30 ngày.
- Causal mechanism: reminder giúp recall, tăng urgency, hay thay đổi traffic quality.

Nên phân biệt **internal validity** (kết luận trong trial) và **external validity** (kết luận khi rollout). Cả hai quan trọng cho quyết định.

### 13.3. Subgroup analysis có thể giúp chẩn đoán, không mặc nhiên cấp phép targeting

Hãy xem cancellation theo:

- Market/region và supply density.
- Device/app version.
- User tenure (new/returning, đo trước assignment).
- Acquisition source.
- Booking lead time và service category.

Song song báo numerator, denominator, rates, intervals và missingness. Những biến như **click reminder**, **thời gian từ click đến booking** hoặc **booking amount sau treatment** có thể là post-treatment mediators/selection variables; nếu condition vào chúng, phải nêu rõ đây là descriptive diagnosis, không suy causal subgroup effect tùy tiện.

Nếu xem hàng chục slices rồi chọn nơi có p-value nhỏ nhất, false-positive risk tăng. Một targeting policy mới cần preregistered experiment hoặc validation độc lập.

### 13.4. Sequential monitoring và peeking

Nếu team kiểm tra p-value hằng ngày, dừng thử nghiệm khi p < 0,05 rồi gọi kết quả confirmatory, false-positive rate có thể tăng. Dùng:

- Fixed horizon theo sample size và outcome maturity đã định trước; hoặc
- Group sequential design/alpha spending/always-valid inference đã được thiết kế trước.

Không “đo lại” từ ngày đầu đến khi result đạt threshold mong muốn. Nếu có safety monitoring thường xuyên, phải mô tả stopping/alert policy riêng, không áp cutoff fixed-horizon một cách tùy tiện.

### 13.5. Multiple metrics và thống kê quyết định

Primary efficacy, cancellation guardrail và retained economics là **ba outcome có liên quan**, không phải ba lần tung đồng xu độc lập. Các CI95% từng outcome không tạo thành một simultaneous 95% confidence region cho toàn bộ quyết định.

Ở bài này, **policy gate** sử dụng các interval xấp xỉ ở từng metric và một risk threshold định trước. Muốn khẳng định family-wise error hoặc xác suất kết hợp đạt mức cụ thể, cần kế hoạch multiplicity/multivariate inference phù hợp. Đừng chuyển “cả ba gate PASS” thành “95% chắc chắn rollout an toàn và sinh lời”.

### 13.6. Một số kết luận bị cấm từ fixture

- “Treatment chắc chắn làm mỗi user có booking.” Sai: effect là thay đổi xác suất trung bình.
- “Booking tăng +11,11 pp.” Sai đơn vị: đó là **relative** uplift, không phải pp.
- “Không có SRM nên randomization chắc chắn hoàn hảo.” Sai: chỉ thấy count balance.
- “Cancellations 4,5% nghĩa treatment gây hủy cho 4,5% users.” Sai mẫu số: 4,5% là trong booked users; ITT cancellation=0,90%.
- “Net profit rollout chắc chắn +153,6 triệu.” Sai: scenario point estimate có uncertainty và transfer assumptions.
- “Tăng primary nên bỏ guardrail.” Sai: safety gate độc lập.
- “Trong nhóm đã click, uplift mạnh hơn nên nên target ngay.” Sai nếu post-treatment selection và exploratory testing.

## 14. Handoff: báo cáo cho Product, Finance và Operations

### 14.1. One-page executive summary

**Câu hỏi:** Có nên rollout 100% Smart Reminder?

**Population:** 20.000 eligible users randomize 1:1, enrollment 01–14/09/2026; booking 14 ngày, cancellation 30 ngày từ booking, snapshot 02/11/2026.

**Primary:** Control 18,0% (1.800/10.000), treatment 20,0% (2.000/10.000). Uplift **+2,00 pp**, CI95% Wald **[+0,913; +3,087] pp**.

**Guardrail:** Cancellation trên assigned users 0,54% so với 0,90%, chênh **+0,36 pp**, CI95% **[+0,126; +0,594] pp**. Cận trên vượt ngưỡng chấp nhận **+0,20 pp**.

**Economics:** Retained-booking uplift **+1,64 pp**; theo margin 120.000 VND và feature cost 1.200 VND/user, incremental contribution point estimate **+768 VND/user**, nhưng interval xấp xỉ **[−517; +2.053] VND/user**.

**Quyết định đề xuất: HOLD BROAD ROLLOUT.** Primary efficacy gate PASS nhưng cancellation safety và economic downside gate FAIL. Xác minh nguyên nhân hủy, đối soát dữ liệu, thử variant giảm rủi ro và đánh giá lại bằng experiment có protocol đã duyệt.

### 14.2. Phiên bản lãnh đạo và phiên bản kỹ thuật

**Bản cho lãnh đạo** (ngắn, không mất ý nghĩa):

> “Smart Reminder làm tăng booking conversion trong thử nghiệm, nhưng cancellation risk cũng tăng vượt mức chúng ta có thể xác nhận là an toàn. Lợi ích kinh tế điểm ước lượng dương song downside còn âm. Đề xuất chưa mở rộng lên 100%; xử lý nguyên nhân hủy, xác minh dữ liệu và kiểm tra variant trước khi triển khai tiếp.”

**Bản cho Product/Growth:**

> “ITT booking uplift +2,00 pp (CI95% [+0,913; +3,087]) đạt efficacy gate. ITT cancellation +0,36 pp (CI95% [+0,126; +0,594]) không đạt risk gate +0,20 pp. Kiểm tra booking confirmation, cancellation reasons, pre-treatment segments, device, supply/availability; tránh phân tích only-clickers cho causal ITT. Đề xuất thử thiết kế reminder giảm urgency với preregistered primary và safety rules.”

**Bản cho Finance/Operations:**

> “Retained-booking uplift +1,64 pp; incremental margin +768 VND/assigned user ở base economics. Mapped sampling CI cho net contribution khoảng −517 đến +2.053 VND/user; còn uncertainty về actual margin, cancel penalty và scale. Operations cần điều tra hủy; Finance xác minh contribution margin/cost và sensitivity trước khi xem xét ramp.”

### 14.3. Decision record và trách nhiệm

| Artifact/việc làm | Nội dung | Owner |
| --- | --- | --- |
| Experiment protocol | Hypothesis, ITT estimand, allocation, thresholds, sample/stop rules | Product + Experimentation |
| Assignment/eligibility audit | Stable user IDs, SRM, overlap, logs | Data Engineering |
| Outcome dataset | Booking/cancel facts, source watermark, maturity, grain | Data Engineering + Analytics |
| Statistical report | Estimate, CI, p-value, limitations, baseline/guardrail checks | Analytics |
| Economics model | Margin/cost definitions, sensitivities, scope | Finance |
| Risk assessment | Cancellation reasons, operational capacity, rollback criteria | Operations + Product |
| Decision approval | Hold/ramp/launch/rollback và rationale | Decision owner + risk owner |
| Monitoring dashboard | Control holdout, guardrail alerts, costs và event quality | Analytics + Engineering |

Không để một notebook tự quyết định launch. Một reviewer phải có thể truy lại **input snapshot, code version, data contract, interval method, thresholds, kết quả và người phê duyệt**.

### 14.4. Monitoring và rollback plan sau khi có variant an toàn hơn

Giả sử một thử nghiệm tiếp theo đạt đủ gates và được phê duyệt rollout từng pha:

1. Rollout **1% → 5% → 20% → 100%** theo milestone được phê duyệt, không theo lịch cứng khi guardrails chưa mature.
2. Theo dõi assignment stability, eligibility rate, actual exposure, booking rate, cancellation cohort maturity, refund/complaint và net contribution.
3. Giữ một control holdout nếu phù hợp nhằm theo dõi incremental effect sau ramp.
4. Alert nếu cancellation risk/missing events tăng vượt operational threshold hoặc source watermark tụt.
5. Có kill switch và rollback owner; nêu rõ điều kiện kích hoạt cùng nguồn dữ liệu.
6. Kiểm tra effect heterogeneity theo baseline population và market với kế hoạch multiple testing.
7. Khi launch quy mô lớn, đánh giá capacity/interference và distribution shift.

Không dùng cancellation 30 ngày từ cohort mới 2 ngày tuổi để quyết định đã an toàn. Cần một tầng early-warning có outcome sớm và một tầng **matured safety reporting** đúng cửa sổ.

### 14.5. Mẫu decision memo để dùng trong dự án thật

~~~text
Experiment ID / version:
Decision owner / review date:
Business question:
Intervention, control, target population:
Randomization unit / allocation / eligibility:
Assignment and outcome windows / timezone:
Data snapshot, watermarks and integrity status:

Primary metric:
  Control numerator / denominator / rate:
  Treatment numerator / denominator / rate:
  ITT difference, relative uplift, interval, test:
  MPE and preregistered efficacy gate:

Guardrails:
  Definitions / denominators / window:
  Treatment-control differences and intervals:
  Thresholds and pass/fail:

Economics:
  Retained users/bookings:
  Margin and cost assumptions / source:
  Incremental net contribution/user:
  Sampling interval, business sensitivities and scope:

Exploratory findings and multiplicity warning:
Threats to validity / missingness / interference:
External validity / rollout population differences:
Decision (LAUNCH / STAGED / HOLD / ROLLBACK):
Rationale tied to preregistered gates:
Required follow-ups / owners / due dates:
Monitoring / rollback triggers:
Links to frozen queries, code, test evidence:
~~~

## 15. Bài tập dự án: tự phân tích và bảo vệ quyết định

**Quy tắc:** Bài A–H cùng dùng duy nhất **fixture Smart Reminder** ở mục 2–3, trừ khi câu hỏi cho thêm biến đổi giả định. Những trường hợp biến đổi được xét **riêng từng bài**, không cộng dồn thay đổi từ bài trước. Hãy ghi **estimand, đơn vị, denominator, outcome window và bằng chứng** trong mọi lời giải.

### Bài A — Lập experiment contract

Từ mô tả:

1. Xác định treatment và control.
2. Nêu population, randomization unit và assignment ratio.
3. Viết primary outcome và cửa sổ quan sát.
4. Viết cancellation guardrail và mẫu số.
5. Nêu vì sao conditional cancellation per booked user không thay thế được ITT guardrail.
6. Nêu mốc assignment cuối, booking cuối, cancellation cuối và ingestion buffer.
7. Liệt kê ba loại nguồn dữ liệu và grain cần có.
8. Chọn một nguyên tắc để tránh thay đổi metric sau khi nhìn kết quả.

### Bài B — Tính tay effect chính

Control có 10.000 assigned users và 1.800 booked users; treatment có 10.000 và 2.000.

1. Tính conversion rate từng arm.
2. Tính absolute uplift theo pp.
3. Tính relative uplift so với control.
4. Tính chênh booked users trong hai arms cùng size.
5. Giải thích vì sao denominator là 10.000 chứ không phải users đã click.
6. Nếu treatment có tỷ lệ feature-open rất thấp, ITT có còn là estimand hợp lệ không?
7. Nêu hai lý do ITT có thể khác effect của exposure thực.
8. Viết câu kết luận không overclaim.

### Bài C — Suy luận thống kê và MPE

Dùng hai tỷ lệ và sample sizes ở bài B, giả định independent Bernoulli user outcomes.

1. Tính unpooled Wald SE cho risk difference.
2. Tính CI95% dùng hệ số 1,96.
3. Tính z và approximate two-sided p-value.
4. Primary efficacy gate (CI lower > 0) có đạt không?
5. Nếu MPE=+1,00 pp, CI có loại trừ mọi effect nhỏ hơn MPE không?
6. Giải thích p-value **không** có nghĩa gì.
7. Nêu hai tình huống khiến Wald CI/SE trên không còn phù hợp.
8. Vì sao không thể kết luận full rollout chỉ từ primary metric?

### Bài D — Guardrail và maturity

Control có 54 cancellation users, treatment 90, đều trên 10.000 assigned; control có 1.800 booked users, treatment 2.000.

1. Tính cancellation per assigned user ở mỗi arm.
2. Tính ITT cancellation risk difference theo pp.
3. Tính SE và Wald CI95% của chênh lệch.
4. So với safety gate “CI upper < +0,20 pp”, kết luận PASS/FAIL.
5. Tính cancellation rate per booked user ở mỗi arm.
6. Vì sao không được gọi conditional rate difference là ITT causal risk difference?
7. Nếu snapshot chỉ mới 05/10/2026, rủi ro measurement/maturity là gì?
8. Nêu ba kiểm tra nguồn để xác minh cancellation risk.

### Bài E — Retained conversion và unit economics

Với retained users control 1.746, treatment 1.910, margin 120.000 VND/retained booking, incremental feature cost 1.200 VND/treatment-assigned user:

1. Tính retained rate mỗi arm.
2. Tính retained risk difference.
3. Tính incremental contribution per assigned user theo point estimate.
4. Tính số tiền point estimate tương ứng với 10.000 treatment users.
5. Scale point estimate cho rollout scenario 200.000 users.
6. Tính Wald CI95% của retained risk difference và biến đổi sang net contribution interval.
7. Tính break-even retained uplift theo pp.
8. Nếu margin chỉ còn 60.000 VND hoặc feature cost tăng 2.400 VND/user, điểm ước lượng economics còn dương không?

### Bài F — Kiểm tra lỗi phân tích thực nghiệm

Trong một phiên bản phân tích khác, analyst đề xuất:

- Chỉ giữ users đã thấy reminder.
- Loại users không nhấp thông báo.
- Đếm số notification events thay vì user assignments.
- Dùng assignment data mới nhất thay vì snapshot thời điểm randomization.
- Chốt cancellations sau 7 ngày dù protocol yêu cầu 30 ngày.
- Dừng test giữa chừng khi p < 0,05 và không dùng sequential design.

1. Chỉ ra ít nhất sáu lỗi và hậu quả.
2. Viết ba integrity hard checks.
3. SRM 10.000/10.000 nói được gì và không nói được gì?
4. Nếu user xuất hiện ở cả hai arms, phải xử lý sao?
5. Nếu treatment có nhiều event tracking hơn nhưng booking database không đổi, giải thích mismatch.
6. Nêu cách kiểm tra missingness theo arm.
7. Vì sao eligibility phải xác định trước assignment?
8. Nêu ba metadata cần lưu để reproduce.

### Bài G — Đánh giá triển khai và kịch bản

Giả sử scorecard có:

- Primary uplift +2,00 pp, CI95% [+0,913; +3,087] pp.
- Cancellation ITT +0,36 pp, CI95% [+0,126; +0,594] pp.
- Net contribution +768 VND/user, interval [−517; +2.053] VND/user.
- Policy: primary CI lower > 0, cancellation CI upper < +0,20 pp, net CI lower > 0.

1. Gán PASS/FAIL cho ba cổng.
2. Có nên launch 100% không?
3. Có nên staged rollout ngay chỉ vì scale nhỏ hơn không?
4. Viết một khuyến nghị gồm quyết định, hai lý do và hai bước tiếp theo.
5. Nếu source cancellation bị lỗi, có được bỏ metric đó khỏi scorecard không?
6. Nêu điều kiện để xem xét controlled experiment mới.
7. Nếu population rollout khác population trial, cần kiểm tra gì?
8. Nêu monitoring và rollback triggers.

### Bài H — Phản biện memo và soạn executive decision

Memo giả định:

> “Smart Reminder tăng conversion 11,11 điểm phần trăm và p-value gần 0 nên gần như chắc chắn hiệu quả cho mọi khách hàng. Booking tăng thì doanh thu chắc chắn tăng; rollout 200.000 users sẽ tạo thêm 153,6 triệu VND lợi nhuận. Cancellation chỉ có 4,5% ở treatment nên rủi ro nhỏ và không ảnh hưởng quyết định. Nhóm đã randomize đúng 50/50 nên không cần kiểm tra tracking, maturity, identity hoặc segment mix. Hãy bật tính năng cho 100% users ngay.”

1. Tìm ít nhất mười lỗi về định nghĩa, causal inference, statistics, economics, safety hoặc external validity.
2. Viết lại absolute và relative booking uplift đúng đơn vị.
3. Viết lại cancellation đúng denominator của guardrail.
4. Nêu interval economics và vì sao 153,6 triệu chỉ là scenario.
5. Chọn decision và nêu policy gate không đạt.
6. Viết decision memo 5–7 câu.
7. Nêu owners và next checks.
8. Nêu một tiêu chí để chuyển HOLD thành staged rollout sau một thử nghiệm cải tiến.

### Tiêu chí tự chấm dự án

| Tiêu chí | Trọng số gợi ý |
| --- | ---: |
| Metric contract, grain, ITT và maturity | 20% |
| Đối soát số liệu, CI, statistical interpretation | 25% |
| Guardrail, economics, risk và sensitivity | 25% |
| Decision rule, stakeholder memo và monitoring | 20% |
| Reproducibility, limitations và privacy | 10% |

Một bài trả lời chỉ đúng số học nhưng **quên safety** hoặc khẳng định causal effect khi tracking chưa được kiểm chứng không nên được coi là hoàn chỉnh.

## 16. Tự đối chiếu — hướng dẫn lời giải

Phần này dành để kiểm tra sau khi tự làm. Các phép tính độc lập được nêu tường minh nhằm phát hiện khác biệt về denominator, đơn vị và assumptions.

<details>
<summary>Đáp án và phân tích Bài A–D</summary>

### Bài A — Contract

1. **Treatment:** được assign Smart Reminder; **control:** business-as-usual không reminder.
2. Population: users đủ điều kiện **trước assignment**; đơn vị randomize **user_id**, allocation **50:50**.
3. Primary: indicator một user có ít nhất một booking confirmed trong **14 ngày tính từ assignment**, mẫu số toàn bộ eligible assigned users theo arm, phân tích ITT.
4. Guardrail: indicator user có booking đủ điều kiện bị hủy trong **30 ngày từ booking confirmation**, mẫu số toàn bộ eligible assigned users theo arm.
5. Conditional cancellation \(54/1.800\) so \(90/2.000\) điều kiện hóa trên **booked users**, một tập chịu ảnh hưởng treatment; không thay ITT risk trên assigned users.
6. Enrollment cuối **14/09/2026**; booking cuối khoảng **28/09**; cancellation follow-up cuối khoảng **28/10**; cộng **48h buffer** đến khoảng **30/10**; snapshot **02/11**. Thời gian phải tính theo từng user's actual assignment/booking timestamp khi làm production.
7. Nguồn: **experiment_assignments** ở grain một user/experiment; **bookings canonical** một booking/row; **source watermarks/ingestion partitions** theo source/partition. Có thể có log cancellation riêng nhưng cần canonical identity và status history.
8. Preregister metric definitions, denominators, time windows, primary/guardrail thresholds, sample/stopping rules; lưu version và review thay đổi trước khi phân tích.

Không được đổi primary outcome từ booking confirmed thành retained booking sau khi thấy cancellation để tạo câu chuyện có lợi, rồi vẫn gọi là primary đã tiền đăng ký.

### Bài B — Primary result

1. Control \(1.800/10.000=\boxed{18\%}\); treatment \(2.000/10.000=\boxed{20\%}\).
2. Chênh lệch tuyệt đối **+2,00 pp**.
3. Relative uplift \(2/18=0,11111...\), tức **+11,11%** so control.
4. Trong hai arms cùng 10.000 users, chênh lệch là **200 booked users**.
5. ITT denominator là all assigned users. Click/exposure sau assignment chịu ảnh hưởng treatment và user behavior; lọc vào sẽ phá comparability của randomized groups.
6. ITT vẫn là estimand hợp lệ cho **chính sách assignment**, dù không nhiều người mở reminder; effect có thể bị “dilute” so với effect lên người thực sự tiếp xúc.
7. Noncompliance (không mở notifications), contamination (control vô tình nhận nhắc), hoặc heterogeneity/selection vào exposure. Không trộn per-protocol vào ITT.
8. Câu đúng: “Trong population thử nghiệm, assignment vào Smart Reminder đi cùng booking conversion 20% so với 18% ở control, ITT uplift +2,00 pp; causal interpretation phụ thuộc integrity checks và không tự nói về mọi người dùng tương lai.”

### Bài C — Inference và MPE

1. Với \(\hat p_T=0,20,\hat p_C=0,18,n_T=n_C=10.000\):

   \[
   SE=\sqrt{\frac{.20(.80)}{10.000}
       +\frac{.18(.82)}{10.000}}
   =\sqrt{0{,}00003076}
   \approx0{,}005546.
   \]

   Đơn vị là rate, tương đương **0,555 pp**.

2. CI95% \(0,02\pm1,96(0,005546)\), tức **[+0,913; +3,087] pp**.
3. \(z=0,02/0,005546\approx3,61\), p-value hai phía normal approximation khoảng **0,00031**.
4. **PASS** primary efficacy gate vì cận dưới CI95% >0.
5. **Chưa xác nhận** effect vượt MPE +1,00 pp theo cận dưới CI95%, vì +0,913 pp <+1,00 pp.
6. P-value **không** là xác suất null đúng, xác suất treatment hiệu quả, effect size hoặc mức chắc chắn có lợi kinh tế. Nó phản ánh tail behavior của statistic dưới null và assumptions.
7. Wald independence model không phù hợp nguyên dạng nếu cluster randomization (ví dụ market), nhiều rows/user, optional stopping, rare events/small samples hoặc interference. Cần method/SE phù hợp design.
8. Primary chỉ là một phần; guardrail, economics, data quality và external validity có thể chặn rollout.

### Bài D — Safety và maturity

1. Control \(54/10.000=\boxed{0,54\%}\); treatment \(90/10.000=\boxed{0,90\%}\).
2. Cancellation risk difference treatment−control **+0,36 pp**.
3. Xấp xỉ:

   \[
   SE=\sqrt{\frac{.009(.991)}{10.000}
      +\frac{.0054(.9946)}{10.000}}
   \approx0{,}0011954
   =0{,}1195\text{ pp}.
   \]

   CI95% \(0,36\pm1,96(0,1195)\) ≈ **[+0,126; +0,594] pp**.
4. **FAIL** vì cận trên +0,594 pp **không nhỏ hơn** safety threshold +0,20 pp. Khoảng nằm phía dương; đây là một tín hiệu rủi ro, với điều kiện đo lường valid.
5. Conditional rates: control \(54/1.800=3,00\%\); treatment \(90/2.000=4,50\%\). Chênh +1,50 pp.
6. Booked-user population có thể bị treatment thay đổi; conditional comparison có selection/post-treatment conditioning bias. ITT guardrail dùng all assigned users.
7. Snapshot 05/10 chưa bao phủ đủ 30 ngày từ booking late-September. Không được cho cancellation chưa quan sát =0; phải label provisional hoặc chờ mature.
8. Checks: transaction booking IDs/status history; event_time vs ingested_at/watermarks; duplicate user/booking; cancellation reason mapping; per-arm missingness/late-arrival; source completeness by partition.

</details>

<details>
<summary>Đáp án và phân tích Bài E–H</summary>

### Bài E — Economics

1. Retained control \(1.746/10.000=\boxed{17,46\%}\); treatment \(1.910/10.000=\boxed{19,10\%}\).
2. Retained uplift \(19,10-17,46=\boxed{+1,64\text{ pp}}\).
3. Incremental net contribution per assigned user:

   \[
   0{,}0164\times120.000-1.200
   =1.968-1.200
   =\boxed{+768\text{ VND/user}}.
   \]

4. Trên 10.000 users: \(164\times120.000-10.000\times1.200
=\boxed{7.680.000\text{ VND}}\).
5. Scenario 200.000 users: \(200.000\times768=\boxed{153.600.000\text{ VND}}\), **không phải doanh thu/lợi nhuận đã thực hiện**.
6. Retained risk difference SE ≈0,005465 (rate), CI95% **[+0,569; +2,711] pp**. Giữ margin/cost cố định và biến đổi tuyến tính, net contribution interval xấp xỉ **[−517; +2.053] VND/user**. Scenario 200.000 users tương ứng khoảng **[−103,5; +410,7] triệu VND** chỉ từ sampling uncertainty của retained effect, không phải full financial prediction interval.
7. Break-even \(1.200/120.000=0,01=\boxed{1,00\text{ pp}}\). Cận dưới retained effect +0,569 pp chưa vượt break-even.
8. Margin 60.000 VND: \(0,0164\times60.000-1.200=\boxed{-216\text{ VND/user}}\). Feature cost 2.400 VND với margin120.000: \(1.968-2.400=\boxed{-432\text{ VND/user}}\). Point estimate economics chuyển âm trong cả hai trường hợp.

Không dùng booked uplift +2,00 pp thay retained uplift +1,64 pp để tính margin booking không hủy. Một financial model production còn phải xét costs của cancellations/refunds, revenue mix, capacity, cannibalization và long-term customer value.

### Bài F — Lỗi thực nghiệm và integrity

1. Ít nhất sáu lỗi:
   - Chỉ giữ exposed users: **post-assignment selection**, mất ITT.
   - Loại non-clickers: conditioning trên behavior sau treatment, selection/collider risk.
   - Đếm notification events: sai grain, event multiplicity, không còn user-level population.
   - Dùng assignment latest: có thể reassign users hoặc dùng thông tin không tồn tại tại randomization time.
   - Chốt cancellation ngày thứ bảy: chưa mature theo protocol 30 ngày, dễ bias.
   - Optional stopping khi p<0,05: sai fixed-horizon inference nếu không có sequential design, có nguy cơ inflated false-positive.
2. Hard checks: unique (experiment_id,user_id) và stable arm; outcome sources reconciling với canonical booking IDs; user-level observation maturity/watermark; không có chưa giải thích về SRM. Đây là các **gates**, không phải “warnings” bị bỏ qua để chạy cho xong.
3. 10.000/10.000 khớp expected allocation và aggregate SRM statistic=0; không chứng minh randomization ở mọi strata/thiết bị/thời gian hay đồng nhất measurement.
4. User có hai arms: điều tra assignment/identity stitching, tìm source of truth, quarantine hoặc hold theo policy, không tùy ý chọn arm thuận lợi cho outcome.
5. Treatment có nhiều notification events có thể làm tracked “engagement” tăng; nếu actual booking database không đổi, event fanout/differential instrumentation có thể tạo uplift giả. Reconcile by immutable booking_id và one-row/user outcomes.
6. So tracking/missingness theo arm, device, app version, market, assignment day và source partition; kiểm tra late-event SLA.
7. Nếu eligibility phụ thuộc click hoặc booking sau assignment, sẽ chọn population theo outcome/treatment, làm mất comparability và đổi estimand.
8. Metadata: input snapshot/watermark và metric schema version; code commit/library versions/seed; enrollment window, timezone, config, outcome maturity rule; run ID và test results. Không log PII/secrets ngoài phạm vi được phép.

### Bài G — Rollout decision

1. Primary efficacy **PASS** vì CI lower +0,913 pp >0. Cancellation safety **FAIL** vì CI upper +0,594 pp >+0,20 pp. Economics **FAIL** vì net contribution CI lower −517 VND/user <0.
2. **Không launch 100%** theo policy đã đăng ký.
3. Staged rollout tự thân không chứng minh an toàn; khi có harm signal, cần risk owner quyết định dừng/giới hạn exposure, sửa nguyên nhân và thử lại. Không coi “chỉ 5%” là miễn trừ guardrail.
4. Khuyến nghị: “HOLD BROAD ROLLOUT. Dù booking uplift +2,00 pp đạt primary gate, cancellation +0,36 pp có CI upper vượt risk tolerance và economic downside còn âm. Operations điều tra cancellation; Analytics/Engineering đối soát sources và cùng Product thiết kế thử nghiệm variant tiếp theo.”
5. Nếu source hủy lỗi, **không bỏ metric khỏi scorecard**. Phải sửa/đối soát, version snapshot, chạy lại và giữ trạng thái chưa đủ dữ liệu trong thời gian đó.
6. Test variant mới cần giả thuyết giảm hủy rõ, assignment và outcome windows tiền đăng ký, đủ sample/precision, safety rules, guardrails và triển khai theo quyền phê duyệt.
7. Kiểm tra differences về market, user tenure, device, notification permissions, baseline conversion, booking type, margin/cost, inventory constraints, seasonality; giữ holdout nếu có thể để đo incrementality khi scale.
8. Monitoring: assignment/logging completeness, notification delivery, booked conversion theo mature cohorts, cancellation 30d theo mature cohorts, complaints/refunds và contribution per user. Rollback khi risk threshold/source integrity breach theo policy; owner và kill switch rõ ràng.

### Bài H — Sửa memo

1. Ít nhất mười lỗi trong memo gốc:
   1. Nhầm **11,11% relative** với **11,11 pp absolute**.
   2. Coi p-value nhỏ là xác suất treatment hiệu quả gần 100%.
   3. Không nói CI và assumptions.
   4. Khẳng định áp dụng cho mọi customers dù trial population cụ thể.
   5. Đồng nhất booked conversions với retained profitable bookings.
   6. Coi 153,6 triệu VND là lợi nhuận chắc chắn.
   7. Không nói cost/margin assumptions và negative lower bound.
   8. Dùng 4,5% conditional cancellation nhưng bỏ ITT denominator.
   9. Coi cancellation +0,36 pp là nhỏ dù policy safety FAIL.
   10. Coi 50:50 count là bằng chứng randomization/measurement hoàn hảo.
   11. Không kiểm tra late events/30-day maturity và identity stitching.
   12. Bỏ guardrail, external validity, interference và rollout policy.
   13. Khuyên full launch khi preregistered gates chưa đạt.
2. Đơn vị đúng: **absolute booking uplift +2,00 pp**, relative uplift **+11,11% so với control**.
3. ITT cancellation: control0,54% (54/10.000), treatment0,90% (90/10.000), difference **+0,36 pp**. Conditional booked-user cancellation 3,00% và4,50% là metric vận hành khác.
4. Net contribution point +768 VND/assigned user, mapped sampling interval [−517,+2.053] VND/user. Scenario 200.000 users point +153,6 triệu VND và downside còn âm; chưa tính drift/margin/cost uncertainty.
5. Decision: **HOLD BROAD ROLLOUT**. Primary PASS, safety FAIL, economic gate FAIL.
6. Memo ví dụ 6 câu:

   > “Thử nghiệm Smart Reminder gồm 10.000 eligible users mỗi arm và có booking conversion 20,0% ở treatment so với 18,0% ở control. ITT uplift là +2,00 pp (CI95% Wald [+0,913; +3,087] pp), đáp ứng efficacy gate theo giả định integrity đạt. Tuy nhiên cancellation trên assigned users tăng +0,36 pp (CI95% [+0,126; +0,594] pp), không đạt safety threshold +0,20 pp. Incremental contribution point estimate là +768 VND/user nhưng lower confidence bound còn âm, nên business-case downside vẫn đáng lo. Chúng tôi đề xuất chưa mở rộng rollout, đồng thời đối soát cancellation sources và điều tra nguyên nhân từ UX/market/supply. Product và Operations sẽ duyệt variant cải tiến, còn Analytics cùng Finance thiết kế phép thử/kinh tế cho vòng quyết định tiếp theo.”

7. Owners: Data Engineering kiểm tra keys/watermarks/instrumentation; Analytics xác nhận statistical report; Operations rà cancellation reasons và safety; Finance rà costs/margin; Product/decision owner phê duyệt next experiment/ramp.
8. Điều kiện chuyển từ HOLD sang staged rollout: variant đã được **thử nghiệm lại** với dữ liệu mature, randomization/logging pass, CI/decision rule đáp ứng efficacy, cancellation safety và economic gates đã định trước; risk owner phê duyệt kế hoạch rollback/monitoring.

</details>

## 17. Checklist nộp dự án

Trước khi đánh dấu một bài thực hành hoàn thành, tự kiểm tra:

- [ ] **Problem framing:** Câu hỏi quyết định, treatment, control và estimand rõ ràng.
- [ ] **Contract:** Randomization unit, eligibility, assignment time, booking/cancellation windows và source versions đã chốt.
- [ ] **Data integrity:** Stable assignment, SRM, duplicates, identity, event quality, follow-up/maturity được xác minh.
- [ ] **Counts:** 10.000/arm; booked 1.800/2.000; canceled 54/90; retained 1.746/1.910.
- [ ] **Primary:** 18% vs20%; +2,00 pp; relative +11,11%; CI95% [+0,913;+3,087] pp.
- [ ] **Safety:** cancellation per assigned users +0,36 pp; CI95% [+0,126;+0,594]; cận trên >+0,20.
- [ ] **Economics:** retained uplift +1,64 pp; margin120.000, cost1.200; point +768 VND/user và cận dưới âm.
- [ ] **Decision:** HOLD BROAD ROLLOUT; có rationale và owner.
- [ ] **Reproducibility:** Công thức, query snapshot, Python/R code, input counts và interval method được lưu.
- [ ] **Risks:** Không biến conditional booking metrics thành ITT, không hứa extrapolation chắc chắn, không bỏ qua guardrails.
- [ ] **Follow-up:** Data/source audit, Operations diagnosis, variant test và monitoring/rollback plan cụ thể.

## 18. Những điều cần nhớ khi làm dự án thử nghiệm thực tế

1. **Định nghĩa câu hỏi ra quyết định trước metric.** Booking uplift chỉ hữu ích khi biết business cần tối ưu lợi nhuận, customer quality hay safety.
2. **Giữ đúng unit ngẫu nhiên hóa.** Nếu randomize user, ITT denominator là mọi eligible assigned users; không chọn lại users theo click/exposure sau treatment.
3. **Không suy luận từ dữ liệu chưa trưởng thành.** Primary booking 14 ngày và cancellation 30 ngày yêu cầu follow-up, watermark và reconciliation riêng.
4. **Một hiệu ứng có ý nghĩa thống kê chưa chắc đáng triển khai.** CI, MPE, guardrail và economics phải cùng xuất hiện trong decision scorecard.
5. **Dùng đúng denominator và outcome.** Cancellation trên assigned users khác cancellation trên booked users; contribution từ retained bookings khác booked conversion.
6. **Báo cả point estimate và downside.** +153,6 triệu VND là scenario, không phải một lời hứa về realized profit.
7. **Không bỏ qua harm signal.** Primary PASS không ghi đè safety FAIL.
8. **Quyết định rollout là quyết định quản trị rủi ro, không chỉ là kết quả p-value.** Có owner, monitoring, rollback và điều kiện đo lại.
9. **Tái lập và thận trọng về causal scope.** Experiment hỗ trợ ITT causal claim trong trial nếu assumptions đạt, nhưng effect khi rollout cho population khác vẫn cần kiểm tra.
10. **Kết luận phải phân biệt evidence với hypothesis.** Nguyên nhân cancellation tăng cần được điều tra; số liệu tổng hợp hiện tại chưa chỉ ra UX mechanism.

**Kết luận dự án:** Với fixture Smart Reminder, booking conversion uplift **+2,00 pp** có bằng chứng dương, nhưng cancellation safety và lower-bound economics **không đạt ngưỡng quyết định tiền đăng ký**. Khuyến nghị phù hợp là **chưa triển khai rộng**, ưu tiên kiểm chứng chất lượng dữ liệu, điều tra nguyên nhân và thử nghiệm một variant giảm rủi ro trước khi xem xét mở rộng.










