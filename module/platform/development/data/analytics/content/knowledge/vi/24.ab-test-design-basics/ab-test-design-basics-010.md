# Chuẩn bị phương án khi thử nghiệm không thể triển khai đúng thiết kế

## Mục tiêu học tập

Trong chương **Thiết kế A/B test cơ bản** của module **DATA_ANALYTICS**, một thử nghiệm không chỉ cần giả thuyết và bảng tính cỡ mẫu. Kế hoạch tốt còn phải trả lời: **“Nếu việc phân nhóm, phát hành tính năng, ghi log, đo outcome hoặc thời gian chạy không diễn ra đúng như dự kiến, chúng ta làm gì?”**

Ví dụ: một A/B test đã được thiết kế để phân bổ 50/50 theo người dùng, nhưng sau triển khai có thể xảy ra sự cố: mẫu đổ về 42/58, biến thể mới không hiển thị cho một số người đã được gán, lỗi ứng dụng tăng, sự kiện chuyển đổi không được ghi đủ, hoặc người dùng nhóm đối chứng vẫn nhìn thấy tính năng qua một đường dẫn khác. Khi đó, tiếp tục tính p-value như thể không có vấn đề có thể tạo ra **kết luận không đáng tin** và **rủi ro sản phẩm**.

Bài này giúp bạn:

1. Chốt **thiết kế gốc** với đơn vị randomization, estimand, KPI, guardrail và thời điểm đo để biết thế nào là “lệch thiết kế”.
2. Phân loại sự cố thành **vấn đề an toàn, phân nhóm, phân phối can thiệp, tracking, thiếu outcome, contamination, thiết kế thống kê hoặc thay đổi môi trường**.
3. Thiết kế **contingency plan/runbook trước khi thử nghiệm**, gồm tín hiệu phát hiện, ngưỡng phản ứng, người quyết định, dữ liệu cần bảo toàn và lựa chọn **continue / pause / fix / restart / stop / cannot conclude**.
4. Kiểm tra **sample ratio mismatch (SRM)**, chất lượng exposure logging, cửa sổ outcome, tỷ lệ thiếu theo nhóm và mức độ bảo vệ guardrail.
5. Phân biệt **intention-to-treat (ITT)** với phân tích chỉ người thật sự thấy tính năng, hiểu tại sao đổi quần thể sau randomization có thể gây bias.
6. Quyết định khi nào có thể **khắc phục lỗi nhưng giữ tính hợp lệ**, khi nào cần **khởi động nghiên cứu mới**, hoặc khi nào **không thể suy luận tác động nhân quả**.
7. Xem xét phương án thiết kế khác như **cluster randomization, switchback, phased/waitlist rollout** hoặc nghiên cứu quan sát với giả định bổ sung nếu A/B test cá nhân không khả thi.
8. Thực hành bằng **Python/SciPy** và **R** với những ca giả lập tự chứa, sau đó viết khuyến nghị kinh doanh minh bạch.

> **Các số liệu trong bài đều là giả lập cho mục đích đào tạo.** Những tình huống sự cố độc lập được đánh dấu rõ; không cộng số liệu giữa chúng. Các p-value, khoảng tin cậy và ngưỡng hành động chỉ minh họa cách làm, không phải kết quả nghiên cứu của một doanh nghiệp thực. **Quy tắc dừng để bảo vệ người dùng có thể phải được thực hiện trước khi có đủ dữ liệu đánh giá hiệu quả.**

## 1. Chốt thiết kế gốc để biết khi nào phải kích hoạt phương án dự phòng

Giả sử một nền tảng cho thuê muốn thử giao diện **gợi ý khung giờ nhận hàng** trên màn hình xác nhận booking.

**Câu hỏi kinh doanh:**

> “Nếu gán ngẫu nhiên người dùng đủ điều kiện vào giao diện có gợi ý, tỷ lệ người hoàn tất ít nhất một booking trong bảy ngày có khác giao diện hiện tại không, đồng thời không làm tăng lỗi nghiêm trọng?”

Để phân tích được, mọi bên cần có **hợp đồng thử nghiệm** được chốt trước khi phân bổ:

| Thành phần | Quy định giả lập đã chốt |
| --- | --- |
| **Population** | Người dùng lần đầu đủ điều kiện vào màn hình xác nhận trong kỳ |
| **Randomization unit** | **user_id**, gán một lần và giữ nhóm ổn định |
| **Allocation** | **50% control / 50% treatment** |
| **Control** | Giao diện xác nhận hiện tại |
| **Treatment** | Giao diện xác nhận có gợi ý khung giờ |
| **Treatment assignment** | Nhóm **được gán**, lưu bởi dịch vụ phân nhóm trước khi hiển thị |
| **Exposure** | Sự kiện **render thành công giao diện được gán**; là thông tin triển khai, không thay assignment |
| **Outcome chính** | converted_7d = 1 nếu hoàn tất **ít nhất một booking** trong 7 ngày kể từ t0, nếu không bằng 0 |
| **t0** | Thời điểm user_id **được gán nhóm lần đầu** và đủ điều kiện |
| **Mẫu số ITT** | Tất cả user_id được gán hợp lệ, đủ bảy ngày quan sát outcome |
| **Guardrail** | Tỷ lệ **lỗi crash nghiêm trọng trong 48 giờ sau t0**, trên mỗi user_id được gán |
| **Mức ý nghĩa** | \(\alpha=0{,}05\), kiểm định **hai phía** cho hiệu quả chính, chỉ phân tích khi mature |
| **Phân tích chính** | **ITT theo nhóm được gán**, hiệu tỷ lệ treatment − control |
| **Kiểm tra quality** | SRM, assignment consistency, exposure parity, missingness, contamination, phiên bản tính năng |
| **Quy tắc an toàn minh họa** | **Dừng/rollback nếu tỷ lệ crash treatment − control vượt +1 điểm phần trăm** theo tín hiệu đã được xác minh |
| **Điều kiện kết luận** | Không có lỗi nghiêm trọng khiến randomization, outcome hoặc estimand không còn được xác định hợp lệ |

**Quy tắc guardrail +1 điểm phần trăm là một ví dụ giả lập**, không phải ngưỡng phổ quát. Với dữ liệu thật, ngưỡng cần được phê duyệt dựa trên mức độ rủi ro, chính sách an toàn, cỡ mẫu, thời gian phản ứng và năng lực rollback.

### 1.1. Đơn vị randomization không được nhầm với đơn vị sự kiện

Một người có thể:

- Mở màn hình xác nhận 5 lần.
- Nhận 1 nhóm assignment ổn định.
- Có 1 hoặc nhiều lần render.
- Hoàn tất 0, 1 hoặc nhiều booking.

Trong bài, **chỉ có một dòng/user_id ở phân tích ITT**. Outcome converted_7d = 1 nếu ít nhất một booking hoàn tất trong cửa sổ bảy ngày.

Không được chia theo **số event render**, hoặc tính mỗi lượt mở màn hình là một người được randomize. Làm vậy gây **unit mismatch** và có thể phóng đại cỡ mẫu.

### 1.2. ITT đang ước lượng cái gì?

Với treatment assignment \(Z\in\{0,1\}\), outcome tiềm năng \(Y(1),Y(0)\) theo **phương án được gán**, estimand:

\[
ITT=E[Y(1)-Y(0)]
\]

trên population đã định trước.

Nếu gán nhóm được thực hiện ngẫu nhiên đúng và không có sai lệch phá hỏng thiết kế, so nhóm theo **assignment ban đầu** là cách bảo vệ logic thử nghiệm. ITT là **tác động của chính sách gán** tính năng trong điều kiện triển khai đã quan sát, có thể bị làm loãng nếu nhiều người treatment không thực sự nhận giao diện.

Đừng lặng lẽ đổi câu hỏi từ “tác động khi được gán” sang “tác động trên người thực sự thấy giao diện” chỉ vì hệ thống gặp lỗi.

### 1.3. Bất cứ biến đổi nào phải giữ dấu vết phiên bản

Các thành phần cần có phiên bản và nhật ký:

- Giả thuyết, estimand, KPI chính/guardrail, cửa sổ đo.
- Rule eligibility, hashing/bucketing key, allocation percentage.
- Feature flag, phiên bản code frontend/backend, đường dẫn fallback.
- Event schema và bản phát hành instrumentation.
- Ngày giờ triển khai, lỗi, rollback, hotfix, ramp-up.
- Quy tắc làm sạch và xác định user_id.
- Phương pháp phân tích, số lần nhìn dữ liệu, quyết định ở mỗi thời điểm.

**Không sửa ngược kế hoạch ban đầu sau khi thấy outcome** rồi trình bày bản mới như bản đã đăng ký từ đầu. Có thể bổ sung amendment có thời gian và lý do rõ ràng.

## 2. Những cách một A/B test có thể lệch khỏi thiết kế

Một thử nghiệm có thể **còn chạy về mặt kỹ thuật** nhưng **không còn trả lời câu hỏi đã định**. Phân loại sự cố trước khi cố tìm p-value.

| Nhóm sự cố | Dấu hiệu | Nguy cơ | Cần ưu tiên |
| --- | --- | --- | --- |
| **An toàn/guardrail** | Crash, thanh toán lỗi, rò dữ liệu, khiếu nại tăng | Gây hại người dùng; chi phí vận hành | **Ngừng hại, rollback/cô lập, điều tra** |
| **Randomization** | SRM, đổi nhóm giữa các phiên, trùng assignment, lệch theo vùng | Mất đảm bảo so sánh ngẫu nhiên | **Tạm dừng phân tích hiệu quả, truy vết** |
| **Delivery/noncompliance** | Gán treatment nhưng không render, old UI xuất hiện | Can thiệp không đúng hoặc không đồng nhất | **Đối soát assignment–delivery** |
| **Contamination/spillover** | Control nhận chức năng qua link, người dùng chia sẻ giao diện | Hiệu ứng lan sang nhóm đối chứng, vi phạm giả định độc lập can thiệp | **Xác định cơ chế lan tỏa** |
| **Instrumentation** | Render event thiếu, conversion event không lên, timestamp lệch | Missingness khác nhau giữa nhóm, sai denominator | **Kiểm tra nguồn sự kiện và đối soát** |
| **Outcome maturity** | Nhiều user chưa đủ 7 ngày, dữ liệu giao dịch cập nhật muộn | Chưa biết Y thật, phân tích sớm sai | **Chờ maturity hoặc dùng thiết kế outcome khác đã định** |
| **Operational changes** | Sửa giá, chạy chiến dịch mới, outage chỉ ảnh hưởng một nhóm | Môi trường thay đổi, hiệu ứng khó tách | **Ghi timeline và đánh giá phạm vi** |
| **Statistical plan** | Xem p-value liên tục rồi dừng khi nhỏ, đổi metric | Tăng false positive/selection bias | **Tuân thủ analysis plan hoặc phân tích tuần tự hợp lệ** |
| **Thiếu overlap/cụm** | Một cửa hàng chỉ có treatment, có tương tác giữa người dùng | Thiết kế theo người không phù hợp | **Cân nhắc thiết kế khác, không vá bằng p-value** |

Không phải sự cố nào cũng bắt buộc **hủy toàn bộ thử nghiệm**. Quyết định phụ thuộc liệu ta còn xác định được assignment, outcome, population, tác động của thay đổi và đường kiểm tra hợp lệ hay không.

## 3. Viết contingency plan trước ngày launch

Một phương án dự phòng nên được chốt như một **cây quyết định có trách nhiệm** thay vì một câu chung chung “nếu lỗi thì sửa”.

### 3.1. Bốn loại hành động

- **CONTINUE WITH DOCUMENTATION:** chất lượng hợp lệ, sự cố nhỏ không phá thiết kế và guardrail trong giới hạn đã định; tiếp tục theo kế hoạch, ghi log.
- **PAUSE & DIAGNOSE:** có nghi ngờ SRM, delivery, tracking, maturity hoặc thay đổi code; ngừng ramp-up/ra quyết định hiệu quả cho đến khi có bằng chứng sửa lỗi.
- **STOP/ROLLBACK:** sự cố an toàn, vi phạm guardrail hoặc rủi ro nghiêm trọng; ưu tiên người dùng, không chờ p-value hiệu quả.
- **RESTART NEW EXPERIMENT / REPORT INCONCLUSIVE:** dữ liệu hoặc can thiệp thay đổi đến mức không thể nối hợp lệ hai giai đoạn; khóa kết quả cũ, thiết kế vòng mới với ID và kế hoạch mới. Nếu không thể randomize, cân nhắc phương pháp khác với giả định được nêu rõ.

### 3.2. Cây quyết định khi có sự cố

~~~mermaid
flowchart TD
  A["Phát hiện tín hiệu bất thường"] --> B{"Có rủi ro an toàn nghiêm trọng?"}
  B -->|Có| C["STOP hoặc ROLLBACK, bảo toàn log"]
  B -->|Không| D{"Randomization / outcome / exposure có tin cậy?"}
  D -->|Chưa rõ| E["PAUSE: kiểm tra SRM, assignment, event, thời gian"]
  D -->|Có| F{"Can thiệp và population có còn đúng phiên bản?"}
  E --> G{"Có thể xác minh và sửa mà không dùng outcome chọn mẫu?"}
  G -->|Có| H["Sửa, ghi amendment, kiểm tra tính hợp lệ"]
  G -->|Không| I["Báo INCONCLUSIVE và lên thiết kế mới"]
  H --> F
  F -->|Không| I
  F -->|Có| J{"Outcome mature và đúng analysis plan?"}
  J -->|Không| K["Chờ đủ cửa sổ hoặc thiết kế phân tích mới"]
  J -->|Có| L["CONTINUE / phân tích ITT đã định"]
  C --> M["Điều tra và quyết định restart riêng nếu an toàn"]
~~~

**Ưu tiên:** nếu có nguy cơ ảnh hưởng nghiêm trọng đến người dùng, không để quy trình thống kê trì hoãn biện pháp bảo vệ. **Khóa báo cáo causal** là việc riêng với **dừng hoặc rollback kỹ thuật**; hai quyết định có thể xảy ra đồng thời.

### 3.3. Runbook tối thiểu cho mỗi loại sự cố

Mỗi nhánh nên định trước:

1. **Tín hiệu phát hiện:** metric/log nào, nguồn nào, tần suất kiểm tra, có kiểm soát chất lượng?
2. **Ngưỡng kích hoạt:** ví dụ SRM p rất nhỏ, tỷ lệ render lệch, crash chạm ngưỡng, outcome missing bất thường. Không tự giả là ngưỡng chuẩn chung.
3. **Người/nhóm chịu trách nhiệm:** owner sản phẩm, kỹ thuật phát hành, data engineering, analytics và người được quyền rollback.
4. **Hành động ngay:** giảm ramp-up, freeze feature flag, tạm dừng kết luận, rollback, thông báo các bên.
5. **Bằng chứng giữ lại:** user_id, assignment, timestamp, phiên bản giao diện, event, transaction, lỗi, danh sách affected.
6. **Tiêu chí phục hồi:** fix đã qua QA kỹ thuật, log ổn định, guardrail trong giới hạn, population & randomization rõ.
7. **Quy tắc dữ liệu cũ:** giữ, phân đoạn, hay loại khỏi phân tích chính với lý do pre-specified; không chọn theo kết quả tốt/xấu.
8. **Đầu ra:** continue / restart / abandon / report inconclusive, kèm giới hạn.
9. **Quy tắc thay đổi kế hoạch:** amendment có ngày và người duyệt, giữ bản gốc.

**Không dùng kết quả hiệu quả để quyết định xem một data-quality rule có được “bỏ qua” hay không.** Ví dụ không nên nói “SRM không quan trọng vì treatment thắng”, hoặc “chỉ giữ 3 tuần treatment hiệu quả”.

## 4. Ca giả lập A: phân nhóm đúng nhưng delivery và guardrail bất thường

Giả sử sau một đợt gán ngẫu nhiên theo user_id, có **4.000 người**, được gán **2.000 control** và **2.000 treatment**. Tất cả đã đủ bảy ngày quan sát outcome, và **booking hoàn tất được đối soát từ nguồn giao dịch đáng tin**.

Bảng giả lập:

| Chỉ số | Control | Treatment |
| --- | ---: | ---: |
| User_id được gán hợp lệ | **2.000** | **2.000** |
| Được ghi nhận render đúng giao diện gán | **1.980** | **1.650** |
| Hoàn tất ≥1 booking trong 7 ngày | **160** | **190** |
| Crash nghiêm trọng trong 48 giờ | **10** | **50** |

**Các số ở trên thuộc cùng một ca A.** Tuy nhiên, render event là **dữ liệu kiểm tra delivery/tracking**, không phải điều kiện loại người khỏi denominator ITT. Con số 1.650 có thể do **không render thật** hoặc **mất event**; từ bảng này **chưa thể phân biệt nguyên nhân**.

### 4.1. Đối soát sample ratio ban đầu

Vì allocation 50/50, kỳ vọng:

\[
E_C=E_T=4000\times0{,}5=2000.
\]

Quan sát:

\[
O_C=O_T=2000.
\]

Thống kê SRM:

\[
\chi^2=\sum_g\frac{(O_g-E_g)^2}{E_g}=0.
\]

**Không có tín hiệu SRM ở đếm assignment gộp**. Nhưng một kiểm tra SRM không phát hiện mọi lỗi, ví dụ một khu vực sai bucketing nhưng bị khu vực khác bù số.

### 4.2. Conversion ITT: hiệu ứng điểm phần trăm

Đặt:

\[
\widehat p_T=\frac{190}{2000}=9{,}5\%,
\]

\[
\widehat p_C=\frac{160}{2000}=8{,}0\%.
\]

Hiệu ITT theo nhóm được gán:

\[
\widehat\Delta=\widehat p_T-\widehat p_C
=\boxed{+1{,}5\text{ điểm phần trăm}}.
\]

**Không viết “+1,5%” nếu muốn nói hiệu tuyệt đối.** Mức tăng tương đối so với control là:

\[
\frac{9{,}5\%-8{,}0\%}{8{,}0\%}\times100\%
=\boxed{18{,}75\%}.
\]

Hai cách đo khác nhau: **+1,5 pp** (absolute lift) và **+18,75%** (relative lift).

### 4.3. Độ bất định của hiệu tỷ lệ

Trong mô hình đơn giản có **user độc lập**, dùng sai số chuẩn **không gộp** cho hiệu hai tỷ lệ:

\[
SE(\widehat\Delta)
=\sqrt{
\frac{\widehat p_T(1-\widehat p_T)}{n_T}
+\frac{\widehat p_C(1-\widehat p_C)}{n_C}
}.
\]

Với dữ liệu ca A:

\[
SE\approx0{,}008932
=\boxed{0{,}8932\text{ điểm phần trăm}}.
\]

Khoảng Wald hai phía 95% **minh họa**:

\[
\widehat\Delta\pm1{,}96\,SE
\approx\boxed{[-0{,}25;\,+3{,}25]\text{ điểm phần trăm}}.
\]

Khoảng này **chứa 0**, nên không đủ cơ sở từ thủ tục xấp xỉ đó để bác bỏ hiệu bằng 0 ở mức 5% hai phía. Với kiểm định z hai tỷ lệ gộp theo H0, **p-value hai phía khoảng 0,093**.

**Giới hạn:** đây là xấp xỉ hai tỷ lệ độc lập, không tính phụ thuộc theo cụm, thay đổi thiết kế, dừng tuần tự hay missing outcome. Trong dự án thật có thể ưu tiên các khoảng tin cậy phù hợp hơn như Newcombe/Wilson hoặc phương pháp ngẫu nhiên hóa theo thiết kế, nhất là mẫu nhỏ, tỷ lệ gần 0/1 hoặc nhiều nhóm.

### 4.4. Delivery/logging khác biệt mạnh

Tỷ lệ **render event được ghi nhận**:

\[
render_T=1650/2000=82{,}5\%,
\]

\[
render_C=1980/2000=99{,}0\%.
\]

Chênh lệch event treatment − control:

\[
82{,}5\%-99{,}0\%
=\boxed{-16{,}5\text{ điểm phần trăm}}.
\]

Đây là **cờ đỏ về delivery hoặc instrumentation**. Không được kết luận 350 người treatment “không được can thiệp” một cách chắc chắn chỉ từ event render, vì cũng có thể sự kiện không được ghi.

Không được đổi mẫu số conversion treatment từ 2.000 thành 1.650 rồi so tỷ lệ đó với control 1.980 và gọi đây là **ITT**. Lọc theo render thành công là điều kiện **sau assignment** có thể liên quan trải nghiệm hoặc outcome, gây selection bias.

### 4.5. Guardrail crash kích hoạt phản ứng an toàn

Tỷ lệ crash:

\[
crash_T=50/2000=2{,}5\%,
\]

\[
crash_C=10/2000=0{,}5\%.
\]

Hiệu treatment − control:

\[
\boxed{+2{,}0\text{ điểm phần trăm}}.
\]

Trong kế hoạch giả lập, quy tắc an toàn đã chốt là **ngưỡng +1 pp sau xác minh dữ liệu crash**. Hiệu +2 pp vượt ngưỡng, nên hành động phù hợp là **kích hoạt STOP/ROLLBACK theo quy trình an toàn**, kiểm tra bản phát hành và hỗ trợ người dùng bị ảnh hưởng.

**Không được nói “conversion +1,5 pp nên tiếp tục”** khi guardrail đã vi phạm. Ngược lại, dừng vì an toàn **không đồng nghĩa hiệu conversion là âm**; nó chỉ nói sản phẩm không đạt điều kiện vận hành an toàn đã định.

### 4.6. Quyết định đối với ca A

- **Ngay lập tức:** kiểm tra nguồn crash và kích hoạt cơ chế rollback khi guardrail đã xác minh. Bảo toàn log assignment, render, crash, phiên bản.
- **Về phân tích:** ghi ITT quan sát +1,5 pp với bất định và nhấn mạnh đây là hiệu quả của **assignment trong giai đoạn triển khai không ổn định**; chưa được xem như hiệu quả của trải nghiệm hoạt động đúng.
- **Về khởi động lại:** sau khi khắc phục crash và instrumentation, nếu **treatment thực tế đã thay đổi về bản chất**, cần một vòng thử nghiệm mới hoặc một kế hoạch phân tích theo phiên bản được duyệt trước khi thu thập dữ liệu mới.
- **Không cherry-pick:** không lấy riêng người có render event và tuyên bố đây là hiệu quả nhân quả của tính năng mới.

## 5. Python: đối soát ca A và đặt tín hiệu sự cố

Đoạn code dưới đây chạy độc lập với các gói **NumPy, SciPy và pandas**, không cần dữ liệu thật.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import chi2, norm

case_a = pd.DataFrame({
    "arm": ["control", "treatment"],
    "assigned_users": [2000, 2000],
    "render_logged": [1980, 1650],
    "converted_7d": [160, 190],
    "severe_crashes_48h": [10, 50],
}).set_index("arm")

assert list(case_a.index) == ["control", "treatment"]
assert (case_a["assigned_users"] > 0).all()

for col in ["render_logged", "converted_7d", "severe_crashes_48h"]:
    assert (case_a[col] >= 0).all()
    assert (case_a[col] <= case_a["assigned_users"]).all()

n_c = int(case_a.loc["control", "assigned_users"])
n_t = int(case_a.loc["treatment", "assigned_users"])
y_c = int(case_a.loc["control", "converted_7d"])
y_t = int(case_a.loc["treatment", "converted_7d"])

p_c = y_c / n_c
p_t = y_t / n_t
diff = p_t - p_c

# Wald CI hai tỷ lệ minh họa, independent Bernoulli.
se_unpooled = np.sqrt(
    p_t*(1-p_t)/n_t
    + p_c*(1-p_c)/n_c
)

ci = (
    diff - norm.ppf(0.975)*se_unpooled,
    diff + norm.ppf(0.975)*se_unpooled,
)

# Z test H0 p_t = p_c, dùng pooled rate.
p_pooled = (y_t + y_c)/(n_t + n_c)
se_h0 = np.sqrt(
    p_pooled * (1-p_pooled) * (1/n_t + 1/n_c)
)
z_stat = diff / se_h0
p_two_sided = 2 * norm.sf(abs(z_stat))

# SRM trên assignment.
expected = np.array([2000.0, 2000.0])
observed_assignment = np.array([n_c, n_t], dtype=float)
srm_chi2 = np.sum(
    (observed_assignment - expected)**2 / expected
)
srm_p = chi2.sf(srm_chi2, df=1)

# Event coverage và crash guardrail.
render_rate_c = case_a.loc["control", "render_logged"]/n_c
render_rate_t = case_a.loc["treatment", "render_logged"]/n_t

crash_rate_c = case_a.loc["control", "severe_crashes_48h"]/n_c
crash_rate_t = case_a.loc["treatment", "severe_crashes_48h"]/n_t
crash_delta = crash_rate_t - crash_rate_c

# Ngưỡng chỉ phục vụ bài giảng, không phải chuẩn chung.
guardrail_max_delta = 0.01
safety_triggered = crash_delta > guardrail_max_delta

print(f"SRM chi2={srm_chi2:.3f}, p={srm_p:.3f}")
print(f"ITT lift={100*diff:+.2f} pp")
print(f"Approx CI95: [{100*ci[0]:+.2f}; {100*ci[1]:+.2f}] pp")
print(f"Two-sided z-test p={p_two_sided:.4f}")
print(f"Render event delta={100*(render_rate_t-render_rate_c):+.1f} pp")
print(f"Crash delta={100*crash_delta:+.1f} pp")
print("Safety rollback rule triggered:", safety_triggered)

assert np.isclose(diff, 0.015)
assert np.isclose(crash_delta, 0.02)
assert np.isclose(render_rate_t-render_rate_c, -0.165)
assert ci[0] < 0 < ci[1]
assert safety_triggered
~~~

**Code chỉ in ra kết quả và tín hiệu cần xử lý; nó không tự động thực hiện rollback.** Một quyết định an toàn phải dùng nguồn log đã được kiểm tra, quyền phê duyệt đúng người và quy trình quản trị thay đổi của tổ chức.

## 6. Ca giả lập B độc lập: Sample Ratio Mismatch (SRM)

**Ca B là một tình huống khác**, không phải phân rã của 4.000 người ở ca A.

Một thử nghiệm khác dự kiến 50/50, có đúng 4.000 assignment hợp lệ, nhưng quan sát:

| Nhóm | Expected | Observed |
| --- | ---: | ---: |
| Control | 2.000 | **1.700** |
| Treatment | 2.000 | **2.300** |
| Tổng | **4.000** | **4.000** |

### 6.1. Kiểm định goodness-of-fit cho allocation

Dưới giả thuyết phân bổ 50/50 và giả định mỗi đơn vị được gán độc lập với xác suất đã chốt:

\[
\chi^2
=\frac{(1700-2000)^2}{2000}
+\frac{(2300-2000)^2}{2000}.
\]

\[
=\frac{90000}{2000}+\frac{90000}{2000}
=\boxed{90}.
\]

Với 1 bậc tự do, p-value của phân phối \(\chi^2_1\) **cực nhỏ (dưới \(10^{-15}\))**.

Đây là **tín hiệu SRM rất mạnh**. Nó không tự kết luận chính xác nguyên nhân là bug randomization; cũng có thể do **lọc sau randomization, ghép bảng mất dòng, ghi log lỗi, chia ramp-up không như kế hoạch, hoặc bucket khác nhau theo hệ thống**.

**Trình tự đúng:** xác minh trước xem dữ liệu dùng để tính SRM có thật là **assignment gốc của mọi user đủ điều kiện** không, rồi mới truy tìm cơ chế.

### 6.2. Code kiểm tra SRM cho nhiều tỷ lệ phân bổ

~~~python
import numpy as np
from scipy.stats import chi2

def srm_check(observed_counts, allocation_probs):
    obs = np.asarray(observed_counts, dtype=float)
    probs = np.asarray(allocation_probs, dtype=float)

    if len(obs) != len(probs) or len(obs) < 2:
        raise ValueError("Số nhóm không hợp lệ")
    if (obs < 0).any() or obs.sum() <= 0:
        raise ValueError("Observed counts phải không âm và tổng dương")
    if (probs <= 0).any() or not np.isclose(probs.sum(), 1.0):
        raise ValueError("Allocation probabilities phải dương và tổng bằng 1")

    expected_counts = obs.sum() * probs
    chi2_stat = np.sum(
        (obs - expected_counts)**2/expected_counts
    )
    p_value = chi2.sf(chi2_stat, df=len(obs)-1)

    return {
        "expected": expected_counts,
        "chi2": chi2_stat,
        "p_value": p_value,
    }

result = srm_check([1700, 2300], [0.5, 0.5])

print(result)

assert np.isclose(result["chi2"], 90.0)
assert result["p_value"] < 1e-15
~~~

### 6.3. SRM nên được tính ở đâu trong pipeline?

Có thể xem một luồng gồm:

1. **Eligible / assignment request**.
2. **Assignment được lưu**.
3. **Render event**.
4. **Conversion event**.
5. **Người đủ maturity để phân tích**.

**SRM chính của randomization cần đối soát assignment theo thiết kế đã chốt.** Nếu chỉ lấy **người có render hoặc conversion event** để đếm 50/50, nhóm treatment có thể tự nhiên xuất hiện khác do chính tác động của treatment hoặc lỗi sau gán.

Chẩn đoán có thể bổ sung:

- SRM theo **thiết bị, app version, khu vực, thời điểm, cohort**.
- Số người bị loại ở **mỗi bước** sau assignment theo nhóm.
- Tỷ lệ người đổi arm giữa phiên; gán lại bởi nhiều service.
- Assignment trước/sau ramp-up hoặc thay đổi bucket.
- Hash key dùng user_id hay session_id? Có người thiếu ID?
- SQL JOIN có làm **một-nhiều hoặc mất người không**?

**Không “sửa SRM” bằng cách lấy ngẫu nhiên thêm bớt người ở nhóm lớn cho cân bằng rồi tính hiệu ứng**. Việc cân bằng con số hậu kiểm không khôi phục tính ngẫu nhiên của cơ chế gán ban đầu.

### 6.4. Hành động với SRM nghiêm trọng

- **PAUSE phân tích hiệu quả/không ramp-up** cho tới khi xác định lỗi.
- Đối soát assignment nguồn với exposure và bảng kết quả.
- Xác định lỗi là **ghi log**, **filter**, hay **phân bổ thực**.
- Nếu biết chính xác bug chỉ ảnh hưởng **những cohort đã xác định độc lập với outcome**, có thể phân tích lại theo kế hoạch sửa có tài liệu; phải đánh giá xem randomization còn bảo toàn không.
- Nếu không thể xác minh cơ chế gán hoặc thay đổi population không thể kiểm soát, báo **inconclusive** và **restart** với phân bổ đúng.
- Không chọn chỉ phân khúc “đẹp” có p-value thuận lợi.

## 7. Ca giả lập C độc lập: outcome bị thiếu không ngẫu nhiên

**Ca C cũng là một ví dụ riêng**, không cộng với ca A hoặc B.

Giả sử assignment vẫn 2.000 người mỗi arm, nhưng đến thời điểm phân tích có lỗi pipeline khiến:

- Control: outcome đầy đủ cho **2.000 người**, trong đó **160 converted**.
- Treatment: outcome chỉ đầy đủ cho **1.800 người**, trong đó **150 converted**.
- Treatment còn **200 người thiếu outcome**, chưa biết là converted hay không.

Nếu analyst **dropna rồi tính 150/1.800 = 8,33%** và so với 160/2.000 = 8%, đó là **complete-case contrast** có thể bị sai khi mất dữ liệu liên quan tới kết quả hoặc treatment.

### 7.1. Những gì dữ liệu cho phép kết luận mà không gán outcome tùy tiện

Với treatment, số người converted thực trong 2.000 assigned nằm từ:

\[
150\quad\text{đến}\quad150+200=350.
\]

Do đó tỷ lệ treatment trong quần thể assignment nằm trong:

\[
p_T\in[150/2000,350/2000]
=[7{,}5\%,17{,}5\%].
\]

Với control có outcome đầy đủ:

\[
p_C=160/2000=8{,}0\%.
\]

Hiệu treatment − control có **cận toán học không giả định thêm**:

\[
\boxed{\Delta\in[-0{,}5;\,+9{,}5]\text{ điểm phần trăm}}.
\]

**Đây không phải CI 95%.** Nó chỉ là **worst-case logical bounds** dưới giả định outcome nhị phân và đúng số người missing. Khoảng chứa giá trị âm và nhiều giá trị dương, nên dữ liệu không xác định rõ dấu tác động mà không đưa thêm giả định về missingness.

### 7.2. Code đối soát missing outcome bounds

~~~python
n_t, converted_observed_t, missing_t = 2000, 150, 200
n_c, converted_observed_c, missing_c = 2000, 160, 0

assert 0 <= converted_observed_t <= n_t - missing_t
assert 0 <= converted_observed_c <= n_c - missing_c

t_min = converted_observed_t/n_t
t_max = (converted_observed_t+missing_t)/n_t

c_min = converted_observed_c/n_c
c_max = (converted_observed_c+missing_c)/n_c

diff_lower = t_min - c_max
diff_upper = t_max - c_min

print(
    "Worst-case bounds for ITT risk difference (pp):",
    [100*diff_lower, 100*diff_upper],
)

assert abs(diff_lower - (-0.005)) < 1e-12
assert abs(diff_upper - 0.095) < 1e-12
~~~

### 7.3. Những bước xử lý trước khi kết luận

1. Kiểm tra missing do **log lỗi**, **kỳ outcome chưa đủ bảy ngày**, **không join được user_id**, hay lỗi giao dịch.
2. Bắt đầu từ **tất cả user được gán**, không từ chỉ những user có conversion event.
3. Thử đối soát từ **nguồn sự thật giao dịch** khác khi hợp lệ; giữ dấu vết nguồn và phiên bản.
4. Báo missing theo **arm, thời điểm, thiết bị, kênh**, không chỉ tỷ lệ gộp.
5. Nếu có phương pháp như **multiple imputation, inverse-probability weighting, sensitivity bounds**, phải nêu rõ giả định missingness và thiết kế; không coi chúng tự động chữa missing-not-at-random.
6. Nếu không thể phục hồi outcome và kết luận phụ thuộc mạnh vào giả định missing, báo **không đủ cơ sở suy luận**.

**Tuyệt đối không gán mọi outcome thiếu thành 0** chỉ vì hệ thống chưa thấy conversion event, trừ khi định nghĩa pipeline và dữ liệu nguồn bảo đảm việc thiếu event **chính xác tương đương** không hoàn tất trong cửa sổ đã mature.

## 8. Khi assignment đúng nhưng treatment không được nhận đúng

Trong một A/B test thực tế, việc người được gán treatment thực sự thấy hoặc dùng tính năng có thể không đầy đủ:

- Feature flag bật nhưng app chưa tải cấu hình.
- Người dùng không vào màn hình chứa tính năng.
- Sự cố render khiến rơi về giao diện cũ.
- SDK hoặc event tracking không ghi lại exposure.
- Người dùng chủ động tắt gợi ý.
- Cả hai arm vô tình thấy nội dung mới qua một luồng khác.

### 8.1. Assignment khác exposure và adherence

Ký hiệu:

- **Z**: nhóm **được gán** ngẫu nhiên.
- **D**: trạng thái **thật sự nhận can thiệp** theo định nghĩa vận hành.
- **Y**: outcome.

**ITT** so sánh Y theo Z.

Một **per-protocol** hoặc **as-treated** analysis so theo D hoặc lọc người tuân thủ. Vì D xảy ra sau randomization và có thể liên quan hành vi/nguy cơ của người dùng, so theo D **không còn được bảo đảm cân bằng như ban đầu**.

Ví dụ, người dùng có động lực mua cao có thể chủ động xem gợi ý, còn người ít quan tâm thoát màn hình sớm. So hai tập người “đã xem” và “chưa xem” có thể tạo khác biệt ngay cả khi gợi ý không có tác động.

### 8.2. Nếu delivery thực sự lỗi, ITT nói gì?

Nếu assignment chính xác và outcome đầy đủ, ITT vẫn có thể có nghĩa là:

> “Tác động của **chính sách gán phiên bản mới như nó được triển khai trong giai đoạn ấy**.”

Nhưng ITT có thể không trả lời câu:

> “Nếu giao diện được render đúng cho mọi người thuộc treatment, tác động sẽ là bao nhiêu?”

Đó là một **estimand khác**. Không thể lấy tỷ lệ render rồi chia ITT một cách tùy tiện để gọi là “hiệu quả thật”.

### 8.3. Có thể ước lượng complier effect không?

Trong những điều kiện rất mạnh, assignment Z có thể đóng vai trò **instrumental variable (IV)** để xem xét tác động trên những người tuân thủ (thường gọi **CACE/LATE**):

- Z được randomize đúng.
- Z có ảnh hưởng đến việc nhận treatment D (**relevance/first stage**).
- Z ảnh hưởng outcome **chỉ qua D** (**exclusion restriction**) theo estimand.
- Không có nhóm chống tuân thủ theo định nghĩa thích hợp (**monotonicity**).
- Điều kiện độc lập, consistency và không interference phù hợp.
- D **đo đúng** chứ không chỉ dựa vào event render bị lỗi.

Trong mô hình nhị phân đơn giản và những giả định ấy, một tỷ số Wald có thể được xem xét:

\[
\widehat{CACE}
=
\frac{
E[Y\mid Z=1]-E[Y\mid Z=0]
}{
E[D\mid Z=1]-E[D\mid Z=0]
}.
\]

**Trong ca A, render logging đang đáng nghi**, nên **không có cơ sở áp dụng tỷ số này**. Cả việc gán Z có thể làm người dùng thay đổi hành vi dù họ không render theo log, khiến exclusion restriction không hiển nhiên.

**Điều cần làm trước:** sửa delivery/tracking, xác minh định nghĩa D, rồi xem liệu causal question và điều kiện IV có thực sự phù hợp hay không. Bài cơ bản không yêu cầu ước lượng CACE trên dữ liệu lỗi.

## 9. Contamination, spillover và phương án thay đơn vị randomization

Một thử nghiệm theo user_id có thể không phù hợp nếu treatment của một người ảnh hưởng người khác.

Ví dụ:

- Nền tảng cho thuê có tài nguyên khan hiếm: gợi ý giờ đẹp cho treatment khiến control không còn khung giờ tương đương.
- Một nhân viên hỗ trợ quản lý cả người dùng treatment và control.
- Người dùng chia sẻ mã ưu đãi hoặc liên kết giao diện với bạn bè.
- Cửa hàng vận hành thay đổi quy trình cho **tất cả khách** khi một nhóm dùng tính năng mới.

Khi đó **no interference/SUTVA** theo đơn vị cá nhân có thể bị vi phạm.

### 9.1. Có thể chuyển sang thiết kế cụm không?

**Cluster-randomized experiment:** phân bổ theo cửa hàng, khu vực hoặc đội vận hành để hạn chế người dùng trong cùng cụm thấy nhiều trạng thái.

Ví dụ:

- 40 cửa hàng.
- 20 cửa hàng control, 20 treatment.
- Trong mỗi cửa hàng có nhiều user_id.

Tuy có thể có hàng nghìn người dùng, **số đơn vị randomization chính là 40 cửa hàng**, và outcome giữa người trong cùng cửa hàng có tương quan.

**Không được** tính SE như thể hàng nghìn user là hàng nghìn đơn vị được randomize độc lập.

Hiệu ứng thiết kế đơn giản (khi cụm cùng cỡ m và tương quan nội cụm ICC phù hợp):

\[
DE=1+(m-1)\rho.
\]

Với \(m=50\) người/cụm và \(\rho=0{,}05\):

\[
DE=1+49(0{,}05)=\boxed{3{,}45}.
\]

Đây là **xấp xỉ để thấy ảnh hưởng của clustering**, không phải công thức cỡ mẫu đầy đủ cho mọi thiết kế. Khi số cụm ít hoặc kích thước không đều, cần tính power và inference ở cấp cụm, có thể theo randomization inference hoặc phương pháp cluster-robust với hiệu chỉnh phù hợp.

### 9.2. Switchback theo thời gian

Nếu tính năng ảnh hưởng cả một hệ thống vận hành không thể chia người, có thể cân nhắc **switchback experiment**: cả một địa điểm/hệ thống nhận treatment trong một số khung giờ/ca, control ở khung khác theo lịch **ngẫu nhiên có cấu trúc**.

Rủi ro:

- **Carryover:** tác động treatment kéo dài sang block control.
- **Time trend và seasonality:** buổi tối/cuối tuần khác ngày thường.
- **Cạnh tranh tài nguyên:** giao dịch của block trước ảnh hưởng block sau.
- **Ít đơn vị block độc lập:** SE tính theo user là sai.

Phải định trước **block length, washout, stratification theo thời gian và cách phân tích**. Không lấy số đo sau khi thay lịch một cách ngẫu hứng rồi gọi là randomized switchback.

### 9.3. Thay thiết kế nghĩa là một thử nghiệm mới?

Nếu một nghiên cứu ban đầu randomize **user_id** nhưng giữa chừng đổi sang **cửa hàng**, quần thể và đơn vị gán đã thay đổi, nên **không ghép chung hai giai đoạn như thể cùng một thiết kế**.

Có thể giữ giai đoạn cũ làm dữ liệu mô tả/chẩn đoán, rồi **đăng ký một nghiên cứu mới** với experiment_id, unit, estimand, metric, power và analysis plan mới.

## 10. Khi không thể chạy đúng thời lượng hoặc cỡ mẫu

### 10.1. Thời gian chạy không chỉ là “đủ một tuần”

Cần đủ ít nhất:

- **Thời gian tuyển user mới** theo kế hoạch.
- **Cửa sổ outcome bảy ngày** sau t0 cho từng cohort.
- Chu kỳ sử dụng sản phẩm có ngày thường/cuối tuần hoặc mùa vụ.
- Khoảng chờ để dữ liệu giao dịch và refund được **mature**.
- Một lượng quan sát đủ để ước lượng hiệu ứng với độ bất định chấp nhận được.

Nếu quyết định stop vào ngày 10, **user được gán ngày 9 chưa có đủ kết quả bảy ngày**. Không được tự động coi họ chưa converted chỉ vì chưa có event.

### 10.2. Giảm cỡ mẫu khiến precision và power thay đổi

Giả sử thử nghiệm được thiết kế để phát hiện hiệu tuyệt đối nhỏ \(\delta\) với power định trước. Khi chỉ tuyển được một phần cỡ mẫu:

- **SE thường lớn hơn**.
- CI thường rộng hơn.
- Xác suất phát hiện hiệu thật tại ngưỡng mục tiêu có thể thấp hơn.
- **p-value không nhỏ** không chứng minh “không có hiệu ứng”.

Một công thức cỡ mẫu xấp xỉ cho hai tỷ lệ với hai arm bằng nhau là:

\[
n_{\text{mỗi arm}}
\approx
\frac{
2(z_{1-\alpha/2}+z_{1-\beta})^2
\bar p(1-\bar p)
}{
\delta^2
},
\]

trong đó \(\delta\) là **hiệu tuyệt đối ở thang tỷ lệ**, \(\bar p\) là tỷ lệ tham chiếu phù hợp. Đây là **xấp xỉ lập kế hoạch**, không áp dụng nguyên xi cho cluster randomization, nhiều interim look, dữ liệu phụ thuộc hoặc risk metric đặc thù.

### 10.3. Không “peeking” rồi dừng khi p-value thấp

Nếu cứ mỗi giờ kiểm tra p-value hai phía 0,05 rồi dừng khi **lần đầu** nhỏ hơn 0,05, xác suất false positive của toàn thủ tục có thể **lớn hơn 5%**. Một p-value cố định-thời gian sau khi dừng tùy theo kết quả không còn có bảo đảm sai lầm như kế hoạch gốc.

Nếu cần interim monitoring cho **hiệu quả**, phải dùng kế hoạch hợp lệ như:

- Group-sequential design với **alpha spending** hoặc ranh giới dừng đã định.
- Phương pháp **always-valid p-value/e-value** hoặc thiết kế tuần tự có kiểm soát.
- Bayesian decision rule có giả định prior/loss rõ và kiểm tra các thuộc tính vận hành theo mục tiêu.

**Giám sát an toàn (guardrail) cần phản ứng nhanh**, nhưng **không được dùng lý do an toàn để chọn thời điểm công bố hiệu quả theo p-value nhỏ nhất**.

### 10.4. Khi nào kéo dài thử nghiệm là hợp lệ?

Có thể xem xét **kéo dài lịch tuyển** nếu nguyên nhân chậm là vận hành và:

- Việc kéo dài **đã được quy định trước** hoặc amendment được chấp thuận **không dựa trên kết quả hiệu quả**.
- Cửa sổ outcome và population vẫn nhất quán.
- Không đổi treatment, randomization hoặc chính sách ngoài mô hình.
- Sự thay đổi theo thời gian được cân nhắc trong estimand và phân tích.
- Có log bảo toàn quyết định.

Không kéo dài “thêm vài ngày cho tới khi p<0,05” rồi dùng kiểm định fixed-horizon như không có sự thay đổi.

## 11. Một số phương án thiết kế có kiểm soát nếu A/B cá nhân không khả thi

Đừng coi “A/B test theo user_id không chạy được” là đồng nghĩa “mọi lựa chọn đều là phân tích quan sát không có thiết kế”. Vẫn có thể chọn **đơn vị hoặc nhịp triển khai khác**, tùy ràng buộc sản phẩm.

| Phương án | Khi nên cân nhắc | Điều cần giữ | Giới hạn |
| --- | --- | --- | --- |
| **Randomize theo user_id** | Người dùng độc lập, exposure kiểm soát được | Gán ổn định, no interference | Contamination, user nhiều thiết bị |
| **Cluster randomization** | Thay đổi ở cấp cửa hàng/nhóm/khu vực | Cụm độc lập tương đối, đủ số cụm | ICC, hiệu lực thống kê thấp hơn |
| **Switchback randomization** | Can thiệp toàn hệ thống theo khung giờ | Khối thời gian ngẫu nhiên, kiểm soát carryover | Seasonality và tác động kéo dài |
| **Stratified randomization** | Cần cân bằng ở nhóm quan trọng trước gán | Randomize trong từng strata đã định | Nhiều strata nhỏ và phân tích phức tạp |
| **Waitlist / delayed rollout randomized** | Có thể trì hoãn quyền tiếp cận mà vẫn phù hợp | Nhóm nhận sớm/muộn được randomize đúng | Tác động thời điểm, contamination |
| **Phased rollout randomized** | Không thể mở đồng thời cho tất cả đơn vị | Thứ tự rollout ngẫu nhiên, time effects | Drift, tác động lan tỏa |
| **Shadow mode / A/A testing** | Muốn kiểm tra log, assignment, hệ thống trước | Không tác động người dùng khi chưa đủ QA | **Không ước lượng hiệu ứng treatment** |
| **Observational/quasi-experiment** | Không thể randomize theo điều kiện khả thi | Giả định nhận dạng minh bạch | Confounding và các giả định khó kiểm chứng |

**A/A test** là một bước hữu ích để kiểm tra phân bổ, event logging và quy trình chấm trước khi phát hành can thiệp. Nhưng một A/A thành công **không bảo đảm** treatment sẽ không gây lỗi, vì treatment có thể thay đổi chính cơ chế ghi log hoặc hành vi.

### 11.1. Có thể dùng stepped-wedge không?

Trong **stepped-wedge cluster randomized trial**, các cụm chuyển từ control sang treatment theo **lịch ngẫu nhiên đã định**, thường mọi cụm cuối cùng đều nhận treatment.

Phù hợp khi:

- Không thể triển khai đồng thời.
- Có ràng buộc vận hành hoặc yêu cầu tiếp cận theo thời gian.
- Cụm và thời điểm chuyển trạng thái được quy hoạch và randomize.

Nhưng phải mô hình hóa **time effects, cluster effects, carryover**, tính power theo cụm, và xác định estimand đúng. **Không tự gọi rollout tuần tự không ngẫu nhiên là stepped-wedge randomized trial**.

### 11.2. Khả năng rollback là một phần thiết kế

Một thí nghiệm an toàn nên có:

- Feature flag được kiểm soát và audit.
- Khả năng rollback thật, không chỉ nút tắt trên dashboard.
- Cơ chế dừng nhận thêm eligible users.
- Cách cô lập người đang trong transaction để giảm gián đoạn.
- Theo dõi crash, thanh toán, độ trễ và support metrics.
- Kênh thông báo và chủ trách nhiệm ngoài giờ.
- Kế hoạch lưu các version và log để truy cứu sự cố.

**Không triển khai A/B chỉ để lấy dữ liệu nếu chưa có biện pháp bảo vệ người dùng phù hợp với rủi ro sản phẩm.**

## 12. Nếu chỉ còn nghiên cứu quan sát: phải nói rõ những gì không được nhận dạng

Một thử nghiệm ngẫu nhiên không khả thi có thể khiến nhóm phân tích cân nhắc **quasi-experimental analysis**. Đây không phải “đổi nhãn” cho bảng so sánh trước/sau.

### 12.1. Difference-in-differences (DiD)

Giả sử **ví dụ riêng**, không liên quan số liệu ca A/B/C:

| Nhóm | Trước | Sau |
| --- | ---: | ---: |
| Control | 8% | 9% |
| Nhóm triển khai | 9% | 12% |

Đặt outcome là tỷ lệ converted_7d của những cohort đủ maturity, thu thập nhất quán theo kỳ. Hiệu DiD dạng đơn giản:

\[
\widehat{DiD}
=(12\%-9\%)-(9\%-8\%)
=\boxed{+2\text{ điểm phần trăm}}.
\]

Nhưng **+2 pp không tự là tác động nhân quả**. DiD dựa trên điều kiện như **parallel trends của kết quả tiềm năng khi không can thiệp**, cùng khả năng ảnh hưởng của thay đổi cơ cấu, anticipation, spillover và đồng thời nhiều chính sách.

**Một mốc trước duy nhất không kiểm chứng được parallel trends.** Cần nhiều giai đoạn trước, hiểu cơ chế triển khai, kiểm tra placebo/pre-trends có điều kiện, và dùng phương pháp thích hợp nếu điều trị theo cohort khác thời điểm.

### 12.2. Interrupted time series (ITS)

Nếu chỉ có một hệ thống được thay đổi tại ngày D, có thể phân tích chuỗi thời gian trước/sau với mức và xu hướng, kiểm soát mùa vụ và các biến động đồng thời.

Giới hạn:

- Outage, chiến dịch hoặc thay đổi giá đúng ngày D có thể tạo **nhiễu theo thời gian**.
- Cần đủ quan sát trước/sau để ước lượng xu hướng và tự tương quan.
- Một mô hình đơn giản “before mean vs after mean” không đủ thay thế ITS.

### 12.3. Regression discontinuity (RDD)

Nếu can thiệp được phân bổ theo một **ngưỡng rõ ràng** của biến running (ví dụ đơn được ưu tiên khi score vượt ngưỡng) và điều kiện nhận dạng phù hợp, có thể dùng RDD để ước lượng **tác động cục bộ quanh ngưỡng**.

Cần xem manipulation/sorting quanh cutoff, continuity của potential outcomes và cấu trúc dữ liệu. Không suy rộng RDD gần cutoff thành ATE của mọi người dùng.

### 12.4. Matching/IPW và synthetic control

- **Matching/propensity/IPW:** tạo so sánh theo covariate đã đo, nhưng vẫn phụ thuộc vào **không còn nhiễu chưa đo theo giả định** và đủ overlap.
- **Synthetic control:** kết hợp nhóm đối chứng để tái tạo xu hướng trước can thiệp cho một đơn vị tổng hợp, nhưng đòi donor pool phù hợp và giả định về không có can thiệp lan tỏa.
- **Thay đổi chính sách tự nhiên:** có thể là cơ hội nhận dạng khi cơ chế gán gần ngẫu nhiên; phải chứng minh cơ chế, không chỉ đặt tên “natural experiment”.

**Nếu không có chiến lược nhận dạng đủ tin cậy**, kết quả nên được gọi là **mối liên hệ mô tả**, không phải tác động nhân quả xác định.

### 12.5. Bảng lựa chọn khi randomization thất bại

| Tình huống | Phương án nên cân nhắc | Điều không được làm |
| --- | --- | --- |
| Bug tracking nhưng assignment và outcome nguồn giao dịch còn tin cậy | Khôi phục log, đối soát ITT theo assignment | Lọc chỉ người có exposure để cải thiện hiệu |
| Assignment theo user không thể đảm bảo | Sửa hệ thống và **restart**, hoặc randomize theo cụm nếu phù hợp | Sửa cân bằng hậu kiểm bằng thủ công |
| Control nhìn thấy treatment do chia sẻ tài nguyên | Cluster/switchback với kiểm soát interference | Coi tất cả user là độc lập |
| Không đủ mature 7d | Chờ đủ cohort hoặc đổi thiết kế outcome có chấp thuận | Gán chưa thấy booking thành 0 |
| Guardrail nghiêm trọng | Stop/rollback, bảo vệ người dùng, điều tra | Chờ hiệu conversion significant |
| Chỉ có rollout không ngẫu nhiên | DiD/ITS/RDD/SCM nếu giả định phù hợp | Gọi chênh lệch sau/trước là A/B causal lift |
| Thiết kế thay đổi giữa chừng | Tách experiment_id/version, đăng ký lại | Gộp hai thiết kế khác nhau không báo |

## 13. Runbook triển khai: ai làm gì và cần bàn giao bằng chứng nào?

Không nên để đến khi sự cố xảy ra mới tranh luận rằng ai có quyền dừng.

### 13.1. Mẫu phân công vai trò

| Vai trò | Trách nhiệm tối thiểu |
| --- | --- |
| **Product owner** | Định nghĩa mục tiêu/guardrail, phê duyệt rollout, quyết định lợi ích/rủi ro sản phẩm |
| **Engineering owner** | Feature flags, assignment service, rollback, versioning, log sự cố |
| **Data engineering** | Event schema, pipeline outcome, dedup user_id, timestamp, data quality |
| **Analytics / experimentation** | Analysis plan, SRM, ITT, uncertainty, tính hợp lệ suy luận |
| **Risk / support / operations** | Phân loại sự cố, ảnh hưởng người dùng, phương án hỗ trợ |
| **Experiment decision owner** | Quyết định và ghi nhận **continue / pause / rollback / restart** theo quyền đã xác lập |

Các vai trò có thể nằm trong cùng một đội ở tổ chức nhỏ, nhưng **trách nhiệm và người thay thế khi vắng mặt** phải rõ.

### 13.2. Một bản ghi sự cố nên có gì?

Mẫu tối thiểu:

~~~text
EXPERIMENT_ID: (định danh)
DATE_TIME_UTC: (thời gian phát hiện, thời gian bắt đầu)
TREATMENT_VERSION: (build/flag)
EXPECTED_UNIT: user_id
EXPECTED_ALLOCATION: 50/50
AFFECTED_COHORTS: (nhóm người/ngày/thiết bị)
ISSUE_TYPE: (SRM / CRASH / DELIVERY / TRACKING / MISSING / OTHER)
TRIGGER_METRIC: (giá trị, cách tính, nguồn)
SAFETY_ACTION: (pause / rollback / continue / n/a)
DECISION_OWNER: (vai trò)
EVIDENCE: (assignment snapshots, exposure, transaction, error logs)
ROOT_CAUSE_STATUS: confirmed / under_investigation
ANALYSIS_IMPACT: (denominator/ITT/estimand/maturity)
AMENDMENT_ID: (nếu có)
RESTART_REQUIRED: yes / no / pending
RESOLUTION_CRITERIA: (đã chốt trước hoặc được phê duyệt)
~~~

**Đây là template văn bản**, không phải tệp phải tạo thêm trong lượt Worker này. Các quyết định ngoài đời phải tuân theo quy định dữ liệu và bảo mật, đặc biệt khi log chứa định danh người dùng.

### 13.3. Go/no-go checklist trước ramp-up

| Điều kiện | Câu hỏi kiểm tra |
| --- | --- |
| **Assignment** | Một user_id chỉ có một arm? Hash/bucket ổn định qua phiên? |
| **Eligibility** | Filter có tính tại trước assignment và nhất quán giữa nhóm? |
| **Delivery** | Feature flag có bật đúng build, control không vô tình thấy treatment? |
| **Logging** | Render và conversion đối soát được bằng nguồn riêng? |
| **Safety** | Crash, thanh toán, latency và support metric có dashboard và alert? |
| **Maturity** | Outcome có đủ thời gian đo, nguồn booking có trễ cập nhật? |
| **Stat plan** | KPI chính, hướng kiểm định, alpha, MDE/power, interim look đã chốt? |
| **Analysis grain** | User là mẫu số; không đếm render/booking làm người? |
| **Contingency** | Trigger, owner, rollback/restart criteria và timeline đã lưu? |
| **Documentation** | Experiment ID, version, amendment và snapshot có thể tái lập? |

Nếu một điều kiện thiết yếu không đạt, không nên mở rộng thử nghiệm chỉ vì “dashboard chưa báo lỗi”.

## 14. R: phân tích ba ca sự cố riêng biệt

Đoạn **base R** sau có thể chạy độc lập, không cần Python, dữ liệu thực hoặc gói ngoài.

~~~r
# CA A: assignment đúng 50/50, conversion và safety event.
n_c <- 2000
n_t <- 2000

conv_c <- 160
conv_t <- 190

render_c <- 1980
render_t <- 1650

crash_c <- 10
crash_t <- 50

p_c <- conv_c/n_c
p_t <- conv_t/n_t
delta <- p_t-p_c

se <- sqrt(
  p_t*(1-p_t)/n_t +
  p_c*(1-p_c)/n_c
)

zcrit <- qnorm(0.975)
ci <- delta + c(-1, 1)*zcrit*se

pooled <- (conv_c+conv_t)/(n_c+n_t)
se_h0 <- sqrt(
  pooled*(1-pooled)*(1/n_t+1/n_c)
)
z <- delta/se_h0
p_two <- 2*pnorm(abs(z), lower.tail=FALSE)

crash_delta <- crash_t/n_t - crash_c/n_c
render_delta <- render_t/n_t - render_c/n_c

cat("CA A: ITT lift (pp):", 100*delta, "\n")
cat("CA A: Approx CI95 (pp):", 100*ci, "\n")
cat("CA A: p two-sided:", p_two, "\n")
cat("CA A: render delta (pp):", 100*render_delta, "\n")
cat("CA A: crash delta (pp):", 100*crash_delta, "\n")

stopifnot(
  isTRUE(all.equal(delta, 0.015)),
  ci[1] < 0 && ci[2] > 0,
  isTRUE(all.equal(crash_delta, 0.02)),
  isTRUE(all.equal(render_delta, -0.165))
)

# CA B: ví dụ độc lập, allocation 1700/2300.
obs <- c(control=1700, treatment=2300)
expected <- c(control=2000, treatment=2000)

chi_stat <- sum((obs-expected)^2/expected)
srm_p <- pchisq(chi_stat, df=1, lower.tail=FALSE)

cat("CA B: SRM chi-square:", chi_stat, "\n")
cat("CA B: SRM p-value:", srm_p, "\n")

stopifnot(
  chi_stat == 90,
  srm_p < 1e-15
)

# CA C: ví dụ độc lập, 200 treatment thiếu outcome.
n_t <- 2000
observed_conv_t <- 150
missing_t <- 200

n_c <- 2000
observed_conv_c <- 160
missing_c <- 0

t_min <- observed_conv_t/n_t
t_max <- (observed_conv_t+missing_t)/n_t
c_min <- observed_conv_c/n_c
c_max <- (observed_conv_c+missing_c)/n_c

bounds <- c(
  lower=t_min-c_max,
  upper=t_max-c_min
)

cat("CA C: logical bounds for ITT RD (pp):", 100*bounds, "\n")

stopifnot(
  isTRUE(all.equal(unname(bounds), c(-0.005, 0.095)))
)
~~~

**Đối chiếu Python/R:** ba ca phải cho cùng các kết quả lý thuyết vì tính trên cùng số đếm giả lập. Không cần biến ba ca thành một DataFrame chung; việc gộp chúng sẽ khiến denominator và câu chuyện ngẫu nhiên hóa không còn đúng.

## 15. Thực hành lập kế hoạch dự phòng trước một sự cố

### 15.1. Ví dụ một contingency matrix được duyệt trước

| Tín hiệu | Trigger giả lập | Hành động kỹ thuật | Trạng thái suy luận |
| --- | --- | --- | --- |
| **Crash nghiêm trọng** | Treatment−control **> +1 pp**, nguồn đã xác minh | **STOP/ROLLBACK** | Không lấy efficacy làm lý do bỏ qua safety |
| **SRM** | p-value kiểm tra ratio rất nhỏ hoặc số gán/ID không nhất quán | **PAUSE** và kiểm tra assignment | Chưa công bố ITT causal cho tới khi xác minh |
| **Render event giảm** | Parity giảm rõ/đột ngột; ngưỡng theo plan | Tìm lỗi delivery vs tracking | Giữ assignment denominator; báo dilution |
| **Outcome missing** | Missing lệch arm hoặc cohort chưa mature | Khôi phục nguồn/đối soát | Báo bounds hoặc inconclusive nếu không nhận dạng |
| **Cross-arm contamination** | Control nhận treatment qua đường khác | Cô lập hoặc đổi thiết kế | Không mặc định SUTVA |
| **Chậm tuyển mẫu** | Không đạt n đã đăng ký theo lịch | Xem kéo dài pre-specified hoặc kết thúc với CI rộng | Không “đợi đến khi significant” |
| **Treatment đổi phiên bản** | UI/logic khác tính năng đăng ký | Version/log và cân nhắc **restart** | Không gộp effect không đồng nhất tùy tiện |
| **Thay đổi thị trường lớn** | Giá/chính sách/chạy campaign đồng thời | Ghi timeline, kiểm tra cohort | Cần nói rõ phạm vi và nhận dạng |

**Các trigger là ví dụ mô phỏng**; tổ chức thật cần bổ sung ngưỡng, tần suất giám sát, quyền phê duyệt và phương án hỗ trợ người dùng.

### 15.2. Mẫu báo cáo khi phải dừng

Một báo cáo **không có kết quả hiệu quả đáng tin** vẫn là kết quả có giá trị. Nó cần nói:

1. Mục tiêu thử nghiệm và phiên bản treatment ban đầu.
2. Phạm vi user/assignment đã xảy ra.
3. Thời điểm và bản chất sự cố.
4. Hành động an toàn đã thực hiện.
5. Tại sao dữ liệu **còn/không còn** trả lời estimand đã chốt.
6. Những phân tích mô tả vẫn có thể báo, gắn nhãn rõ.
7. Điều kiện kỹ thuật và thống kê cần có trước khi chạy lại.
8. Những quyết định **không được hỗ trợ** bởi dữ liệu hiện có.

Không được diễn đạt “không thành công” như đồng nghĩa “tính năng không có tác động”. **Không thể kết luận** có thể do lỗi thiết kế hoặc dữ liệu, không phải bằng chứng treatment vô hiệu.

### 15.3. Ví dụ báo cáo cho ca A

> “Trong ca A giả lập, 4.000 người dùng được phân bổ đều 2.000/2.000 theo assignment ban đầu. Tỷ lệ hoàn tất booking bảy ngày là 9,5% ở treatment và 8,0% ở control, hiệu ITT quan sát +1,5 điểm phần trăm, khoảng Wald 95% xấp xỉ [−0,25; +3,25] pp. Tuy nhiên, render event treatment chỉ ghi được 82,5% so với 99,0% control, nên phải điều tra delivery/tracking. Quan trọng hơn, crash nghiêm trọng tăng từ 0,5% lên 2,5%, vượt ngưỡng guardrail +1 pp đã giả định cho nghiên cứu; phương án phù hợp là kích hoạt quy trình dừng/rollback sau xác minh và không mở rộng rollout. Kết quả hiện tại không đủ chứng minh một bản treatment hoạt động đúng sẽ tạo mức tăng conversion đáng tin hoặc an toàn.”

Đoạn này có **số liệu, bất định, dữ liệu chất lượng và hành động**; tránh việc chỉ nhìn chênh lệch tỷ lệ rồi quyết định mở rộng.

## 16. Những sai lầm cần tránh khi thử nghiệm lệch kế hoạch

| Sai lầm | Vì sao nguy hiểm | Phương án đúng hơn |
| --- | --- | --- |
| “Conversion tăng nên bỏ qua crash” | Vi phạm guardrail gây hại | Ưu tiên safety và quy tắc rollback |
| SRM nghiêm trọng nhưng vẫn báo p-value như thử nghiệm ngẫu nhiên chuẩn | Có thể lỗi phân nhóm/denominator | PAUSE, audit assignment và filter |
| Tính SRM trên **người đã converted** | Treatment có thể làm converted khác nhau | Tính theo assignment đủ điều kiện |
| Xóa bớt user treatment cho 50/50 | Hậu chọn làm mất tính ngẫu nhiên | Sửa nguồn, không cân bằng thủ công |
| Lọc chỉ người đã render rồi gọi ITT | Render sau assignment có thể selection | Giữ assignment, ghi rõ estimand khác nếu có |
| Chia conversion theo số pageview | Unit mismatch | User-level conversion và denominator |
| Gán người chưa đủ 7 ngày là 0 | Outcome chưa mature | Chờ đủ maturity hoặc mô hình khác |
| Coi missing event = nonconversion mà không đối soát | Logging error dẫn đến bias | Dùng nguồn giao dịch chuẩn |
| Thay code treatment giữa chừng và gộp mọi phiên bản | Can thiệp không đồng nhất | Ghi version, cân nhắc nghiên cứu mới |
| Dừng khi p<0,05 sau nhiều lần xem | Tăng false-positive | Thiết kế interim hợp lệ |
| Kéo dài đến khi “đủ significant” | Optional stopping | Chốt trước rule hoặc amendment độc lập outcome |
| Coi cluster randomization có n độc lập bằng tổng user | Underestimated uncertainty | Phân tích theo thiết kế cụm |
| Randomize theo user dù có interference | Control bị ảnh hưởng bởi treatment | Cluster/switchback hoặc thiết kế khác |
| Giữ cùng experiment ID nhưng đổi user→store | Đổi đơn vị gán và estimand | Restart/version và power plan mới |
| Tính uplift từ rollout trước/sau không nhóm control | Time confounding | DiD/ITS hoặc kiểm chứng khác với giả định |
| Nói p-value không nhỏ chứng minh không hiệu quả | Low power/CI rộng không chứng minh 0 | Báo effect, CI, MDE và hạn chế |
| Chọn cohort đẹp nhất sau sự cố | Cherry-picking theo outcome | Chốt rule độc lập outcome, báo exploratory |
| SRM p lớn được coi bằng chứng assignment đúng hoàn toàn | Kiểm định có thể không phát hiện lỗi nhóm/phân khúc | Audit kỹ thuật và segment diagnostics |
| Đổi metric chính sau khi thấy treatment thua | HARKing/multiple comparisons | Giữ analysis plan, báo amendment |
| Không lưu snapshot log phiên bản lỗi | Không tái lập nguồn bất thường | Bảo toàn data lineage và incident timeline |

## 17. Bài tập thực hành

Mỗi bài dưới đây dùng **một ca đã được xác định rõ**. Không cộng dữ liệu của **ca A/B/C**, vì chúng đại diện cho **những tình huống thử nghiệm độc lập**.

### Bài 1 — Định nghĩa thiết kế và estimand

Một thử nghiệm gán người dùng vào control/treatment theo user_id. Người dùng có thể mở màn hình nhiều lần và hoàn tất nhiều booking.

1. Randomization unit là gì?
2. Outcome converted_7d được định nghĩa thế nào?
3. ITT dùng denominator gì?
4. Vì sao đếm các pageview như các user độc lập là sai?

### Bài 2 — ITT và hai loại lift

Dùng **ca A**: Control 160/2.000 converted, Treatment 190/2.000 converted.

1. Tính conversion của từng arm.
2. Tính absolute lift theo **điểm phần trăm**.
3. Tính relative lift theo **phần trăm so control**.
4. Diễn giải CI 95% giả lập [−0,25; +3,25] pp.

### Bài 3 — Guardrail và hiệu quả

Ca A có crash 10/2.000 control và 50/2.000 treatment. Guardrail giả lập là treatment−control **không vượt +1 pp**.

1. Tính hai crash rates.
2. Tính absolute difference theo pp.
3. Có được tiếp tục rollout chỉ vì conversion treatment cao hơn không?
4. Nêu tối thiểu ba việc cần làm ngay.

### Bài 4 — Render event không đầy đủ

Trong ca A, render event ghi 1.980/2.000 control và 1.650/2.000 treatment.

1. Tính tỷ lệ render event từng nhóm.
2. Có thể khẳng định 350 treatment user **không nhận** giao diện không?
3. Nếu chỉ dùng người có render event, còn là ITT không?
4. Kể ba nguyên nhân tiềm năng của khác biệt.

### Bài 5 — Sample ratio mismatch

Dùng **ca B độc lập**: 4.000 assignment, allocation 50/50, observed Control=1.700 và Treatment=2.300.

1. Tính expected mỗi arm.
2. Tính \(\chi^2\) bằng công thức.
3. Đây có phải tín hiệu SRM đáng điều tra không?
4. Có nên cắt bớt 600 treatment users cho bằng 1.700 control không?

### Bài 6 — Missing outcome bounds

Dùng **ca C độc lập**: Treatment có 2.000 assignment, 1.800 outcome quan sát, 150 converted, 200 thiếu; control 2.000 outcome đầy đủ, 160 converted.

1. Tính tỷ lệ converted tối thiểu và tối đa có thể của treatment.
2. Tính logical bounds của ITT risk difference theo pp.
3. Vì sao đây không phải confidence interval 95%?
4. Nếu missing tập trung vào người gặp crash, complete-case analysis có thể sai thế nào?

### Bài 7 — Sự khác nhau giữa Z và D

Giải thích **assignment Z**, **actual delivery D**, **outcome Y**, và vì sao chỉ phân tích những người thực sự nhìn thấy treatment không tự cho hiệu ứng causal của treatment.

Khi nào một hướng ước lượng CACE/IV có thể được cân nhắc, và những giả định nào cần kiểm tra?

### Bài 8 — Dừng sớm khi có p-value nhỏ

Một nhóm xem p-value mỗi giờ và dừng khi lần đầu p<0,05, sau đó báo rằng kiểm định hai phía có false-positive rate đúng 5%.

Điều gì sai? Đề xuất hai thiết kế nếu thực sự cần interim monitoring cho efficacy. Phân biệt với dừng vì an toàn.

### Bài 9 — Randomize theo cụm

Một nền tảng có 40 cửa hàng; gợi ý một người có thể ảnh hưởng tài nguyên của toàn cửa hàng.

1. Vì sao user-level randomization có thể vi phạm no interference?
2. Đơn vị randomization phù hợp hơn là gì?
3. Nếu mỗi cửa hàng có 50 người, ICC=0,05, tính design effect xấp xỉ.
4. Vì sao không thể tính sai số chuẩn như có 2.000 user độc lập?

### Bài 10 — Switchback

Một hệ thống không thể hiển thị hai thuật toán định tuyến khác nhau cùng lúc. Đội kỹ thuật muốn bật phiên bản mới vào giờ cao điểm, phiên bản cũ vào giờ thấp điểm rồi so outcome.

Phương án này có phải switchback randomized hợp lệ chưa? Cần thêm gì về **randomization khung giờ, washout, seasonality và phân tích theo block**?

### Bài 11 — Cỡ mẫu và maturity

Một thử nghiệm đặt conversion trong 7 ngày làm primary outcome nhưng đến ngày báo cáo chỉ 60% user đủ thời gian theo dõi.

1. Có thể coi 40% còn lại là chưa converted không?
2. Nên làm gì với timeline tuyển và maturity?
3. Nếu buộc phải kết thúc sớm, nên báo gì về CI/power thay vì “không có hiệu ứng”?

### Bài 12 — Quasi-experiment không tự thay thế randomization

Ví dụ riêng: Control conversion 8% trước, 9% sau; nhóm triển khai 9% trước, 12% sau.

1. Tính DiD.
2. Nêu ít nhất ba giả định/rủi ro trước khi gọi nó là tác động.
3. Vì sao chỉ có một kỳ trước chưa đủ chứng minh parallel trends?

### Bài 13 — Viết contingency plan cho sự cố

Một A/B test gặp đồng thời SRM mạnh, mất exposure logging và treatment crash tăng sau bản phát hành.

Viết runbook năm bước, có **thứ tự ưu tiên**, người chịu trách nhiệm, dữ liệu cần bảo toàn và điều kiện restart. Có được ưu tiên “kiểm tra uplift trước” không?

### Bài 14 — Python hoặc R có đối soát

Dùng Python hoặc R:

1. Tính ca A ITT lift, CI minh họa, guardrail.
2. Tính ca B SRM \(\chi^2\).
3. Tính ca C worst-case missing bounds.
4. Viết kiểm tra assertion đảm bảo không có số người converted lớn hơn assigned.
5. In ra một **tín hiệu cảnh báo**, không thực hiện hành động rollback tự động chỉ từ script học tập.

### Bài 15 — Quyết định tiếp tục, restart hay inconclusive

Phân loại tình huống:

1. SDK render event trục trặc, nhưng assignment và nguồn giao dịch đều còn toàn vẹn; không có vấn đề safety.
2. Randomization service gán lại user ở mỗi phiên, không phục hồi được assignment ban đầu.
3. Treatment mới thay đổi cả nội dung cốt lõi giữa tuần hai.
4. User chưa đủ bảy ngày outcome nhưng nhóm muốn công bố kết quả ngay.
5. Crash treatment vượt ngưỡng guardrail đã định và được xác minh.

Nêu hành động và giới hạn suy luận tương ứng.

### Bài 16 — Báo cáo cho người ra quyết định

Viết 5–7 câu cho ca A: nêu assignment, conversion ITT và bất định, delivery event, crash guardrail, hành động cần làm, và **tại sao không được tuyên bố giao diện mới đã được chứng minh hiệu quả và an toàn**.

### Gợi ý tự đối chiếu

1. **Bài 1:** Unit = **user_id**; Y=1 khi có ≥1 booking hoàn tất trong 7 ngày từ t0. Denominator ITT là user_id được gán hợp lệ, outcome đã mature; một user có nhiều pageview không tạo thêm randomization unit độc lập.
2. **Bài 2:** Control **8,0%**, Treatment **9,5%**; absolute lift **+1,5 pp**, relative lift **+18,75%** so control. CI minh họa **[−0,25; +3,25] pp** chứa 0 nên chưa có bằng chứng hai phía 5% theo thủ tục đó; còn phụ thuộc giả định thống kê và chất lượng triển khai.
3. **Bài 3:** Crash control **0,5%**, treatment **2,5%**, chênh **+2,0 pp** vượt guardrail **+1 pp** đã chốt; **stop/rollback sau xác minh**, bảo toàn log, điều tra nguyên nhân và hỗ trợ người ảnh hưởng. Không đợi conversion significant.
4. **Bài 4:** Control render event **99,0%**, Treatment **82,5%**; chênh **−16,5 pp**. Không kết luận 350 người chắc chắn không được render vì có thể mất log. Lọc theo render không còn ITT. Có thể do feature flag, lỗi client hoặc mất instrumentation.
5. **Bài 5:** Expected 2.000/2.000. \(\chi^2=45+45=\boxed{90}\), p-value rất nhỏ. **PAUSE** phân tích, kiểm tra assignment/eligibility/JOIN. Không cắt 600 người treatment vì đó là chỉnh mẫu hậu kiểm và không khôi phục randomization.
6. **Bài 6:** Treatment true conversion có thể từ **7,5% đến 17,5%**; control **8%**, nên ITT bounds **[−0,5; +9,5] pp**. Đây là cận logic theo missing, **không phải CI 95%**. Complete-case analysis có thể bias khi missing liên quan treatment và outcome.
7. **Bài 7:** Z = assignment ngẫu nhiên, D = delivery thật sự, Y = outcome. D sau gán có thể liên hệ đặc điểm người dùng/outcome, nên so theo D phá cân bằng. CACE/IV chỉ cân nhắc khi assignment là instrument hợp lệ, có first-stage, exclusion, monotonicity, đo D đúng, consistency/no interference phù hợp.
8. **Bài 8:** Dừng tùy theo p-value sau nhiều lần xem có thể tăng false positive so fixed-horizon 5%. Có thể dùng **group sequential/alpha-spending** hoặc always-valid testing; safety monitoring có quy tắc phản ứng riêng, không đồng nghĩa được chọn thời điểm báo efficacy.
9. **Bài 9:** Có resource spillover trong cửa hàng, nên cân nhắc randomize theo **store_id**. Design effect \(1+(50-1)\times0,05=\boxed{3,45}\). Chỉ có **40 đơn vị randomization**, user trong cùng cửa hàng tương quan.
10. **Bài 10:** Bật treatment chỉ giờ cao điểm và control chỉ giờ thấp điểm là **time confounding**, chưa phải randomized switchback. Cần phân bố ngẫu nhiên các block trong strata thời gian, xác định block length, washout/carryover, seasonality và inference theo block.
11. **Bài 11:** Không gán chưa đủ theo dõi là 0; chờ đủ bảy ngày và độ trễ giao dịch, hoặc dùng thiết kế outcome/analysis được duyệt. Nếu dừng sớm, báo n mature, effect, CI rộng, power/MDE và giới hạn, không khẳng định không hiệu quả.
12. **Bài 12:** \((12-9)-(9-8)=\boxed{+2 pp}\). Cần parallel trends counterfactual, không anticipation, không spillover, ít thay đổi đồng thời và thành phần nhóm ổn định. Chỉ một kỳ trước không xác nhận xu hướng song song.
13. **Bài 13:** **Safety stop/rollback trước**; bảo toàn assignment/exposure/crash/transaction; engineering và risk điều tra lỗi, analytics khóa diễn giải efficacy; xác định root cause, cập nhật kế hoạch/version và restart chỉ sau kiểm chứng. Không đợi uplift để quyết định bảo vệ người dùng.
14. **Bài 14:** Ca A: ITT **+1,5 pp**, CI minh họa **[−0,25; +3,25] pp**, crash delta **+2 pp**. Ca B SRM \(\chi^2=90\). Ca C bounds **[−0,5; +9,5] pp**. Kiểm tra 0≤converted≤assigned, 0≤missing≤assigned. Script in cảnh báo, không tự tạo quyết định rollout khi chưa có nguồn log xác minh.
15. **Bài 15:** (1) **PAUSE và sửa instrumentation**, ITT theo assignment có thể còn hợp lệ nếu verified. (2) **INCONCLUSIVE/RESTART** vì assignment không ổn định. (3) Version hóa, cân nhắc **RESTART** với treatment mới; không gộp như cùng treatment. (4) **Chờ maturity** hoặc báo chưa thể kết luận. (5) **STOP/ROLLBACK theo guardrail** và điều tra an toàn.
16. **Bài 16:** Ví dụ: “Trong ca A giả lập, 4.000 user được randomize 2.000/2.000. Tỷ lệ conversion treatment 9,5% so control 8%, ITT lift +1,5 pp, CI Wald minh họa [−0,25; +3,25] pp, chưa đủ bằng chứng hai phía 5%. Render event ghi nhận 82,5% ở treatment so 99% ở control, cần điều tra delivery/tracking. Crash nghiêm trọng tăng từ 0,5% lên 2,5%, vượt ngưỡng guardrail +1 pp đã giả định. Vì vậy cần kích hoạt rollback sau xác minh, bảo toàn log và xử lý lỗi, không mở rộng tính năng chỉ theo conversion. Kết quả hiện tại không chứng minh một bản treatment vận hành đúng sẽ đồng thời hiệu quả và an toàn.”

## Kết luận

**Một A/B test có kế hoạch tốt phải có cả phương án khi thử nghiệm không thể triển khai đúng thiết kế.** Khi thấy SRM, delivery khác biệt, thiếu outcome, contamination, crash hoặc thay đổi can thiệp, không nên cố duy trì một p-value như thể thiết kế ban đầu vẫn nguyên vẹn.

Trong DATA_ANALYTICS, cách làm có trách nhiệm là **chốt unit–estimand–metric–guardrail–timeline trước khi chạy; giám sát chất lượng và an toàn; phát hiện sự cố bằng log có thể đối soát; phân loại continue/pause/stop/restart; bảo vệ dữ liệu gốc và công khai các amendment; chỉ đưa ra suy luận mà thiết kế thực tế còn hỗ trợ**. Nếu randomization không thể duy trì, cân nhắc một thiết kế khác với giả định nhận dạng rõ ràng, không biến một bảng trước/sau thành A/B test. Đó là cách chuyển cả những tình huống thử nghiệm không hoàn hảo thành **khuyến nghị kinh doanh có căn cứ**.
