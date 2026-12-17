# Chuyển phát hiện phân tích thành các phương án hành động cụ thể

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **phát hiện mô tả**, **giả thuyết về nguyên nhân**, **ước lượng tác động của can thiệp** và **quyết định kinh doanh**; không nhảy từ tương quan sang mệnh lệnh hành động.
2. Viết một **decision statement** gồm người quyết định, thời hạn, tập phương án, kết quả mong muốn, ràng buộc và lựa chọn giữ nguyên hiện trạng.
3. Dịch một bất thường KPI thành **cơ hội có quy mô và đơn vị xác định**, tách quy mô vấn đề đã quan sát khỏi lợi ích **giả định** của từng phương án.
4. Xây dựng các phương án **khả thi, đo được, có chủ sở hữu**, bao gồm “không thay đổi”, thu thập thêm bằng chứng, can thiệp sản phẩm, vận hành hoặc truyền thông.
5. Mô hình hóa **số người hưởng tác động × uplift giả định × giá trị trên mỗi kết quả**, chi phí, hòa vốn, rủi ro và ba kịch bản; giữ nguyên đối tượng, horizon và đơn vị khi so sánh.
6. Phân tích **giá trị kỳ vọng, sensitivity, downside, tính đảo ngược và time-to-value**, hiểu giới hạn của xác suất chủ quan.
7. Thiết kế **thử nghiệm/rollout theo giai đoạn**, xác định primary metric, guardrails, đơn vị ngẫu nhiên hóa, thời điểm dữ liệu chín, success criteria và rollback.
8. Tạo một **decision memo một trang**, trình bày rõ điều đã biết, điều chưa biết, phương án khuyến nghị **có điều kiện**, owner, mốc ra quyết định và kế hoạch đo lường.
9. Viết mã **Python/pandas/NumPy** hoặc **base R** để tái lập phép tính, tự kiểm tra các phép đối soát và nhận biết rủi ro double counting.

Đây là bài thuộc chương **Hỗ trợ quyết định** của dịch vụ **DATA_ANALYTICS**. Dịch vụ này chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài tập trung vào bước **sau khi đã có một phân tích**: từ phát hiện “KPI biến động” chuyển thành **lựa chọn hành động mà người chịu trách nhiệm có thể chấp thuận, từ chối hoặc yêu cầu kiểm chứng**.

> **Câu hỏi xuyên suốt:** “Tỷ lệ kích hoạt của người dùng mới giảm. Chúng ta nên sửa một lỗi ở luồng mobile, thiết kế lại onboarding, gửi nhắc nhở có đồng ý nhận thông báo, hay chưa thay đổi gì? Quyết định nào đáng ưu tiên, nếu hiệu quả thật của các can thiệp còn bất định?”

**Phạm vi dữ liệu:** Toàn bộ số người dùng, mức cải thiện, chi phí và giá trị kinh tế là **giả định phục vụ học tập**, không phải số liệu của doanh nghiệp cụ thể. Không có dữ liệu thực hành bổ sung do Prime gửi và không có SPECIAL_NOTE ràng buộc bổ sung. Các giả định được ghi minh bạch; mọi tình huống độc lập sẽ được tách rõ, không cộng dồn vào bộ số chính.

## 1. Vì sao insight hay vẫn chưa phải một quyết định?

### 1.1. Bốn tầng kết luận khác nhau

| Tầng | Câu có thể nói | Chưa được tự suy ra |
| --- | --- | --- |
| **Quan sát (observation)** | “Activation rate giảm 40% xuống 36%.” | Tại sao giảm? |
| **Định vị (diagnosis/decomposition)** | “Phần giảm tập trung ở mobile.” | Mobile UX chắc chắn gây ra giảm? |
| **Giả thuyết cơ chế (hypothesis)** | “Một bước xác thực mobile có thể tạo ma sát.” | Nếu sửa sẽ tăng được 2 pp? |
| **Ước lượng can thiệp (effect)** | “Trong thử nghiệm/giả định, sửa bước đó có thể nâng activation.” | Mọi thị trường và cohort đều hưởng đúng hiệu quả đó? |
| **Quyết định (decision)** | “Ưu tiên xác minh lỗi, rồi rollout có điều kiện và guardrails.” | Được phép bỏ qua chi phí, rủi ro, công suất? |

Tầng **định vị** cho biết nên điều tra ở đâu. Tầng **quyết định** cần thêm tác động dự kiến, nguồn lực, độ chắc chắn, khả năng đảo ngược, quyền của người dùng và kết quả kinh doanh dài hạn.

Một câu “Mobile giảm mạnh, hãy redesign toàn bộ onboarding” là **quá xa** so với dữ liệu nếu chưa kiểm tra tracking, thay đổi cohort hoặc nguyên nhân vận hành. Ngược lại, “chỉ báo số liệu không đề xuất gì” cũng chưa hỗ trợ người phải quyết định trong điều kiện thông tin không hoàn hảo.

### 1.2. Công thức tư duy

~~~text
Kết quả phân tích được kiểm tra
       ↓
Vấn đề / cơ hội cần quyết định
       ↓
Điều đã biết ── điều chưa biết ── giả thuyết
       ↓
Các lựa chọn (kể cả không thay đổi / kiểm chứng thêm)
       ↓
Tác động kỳ vọng + chi phí + rủi ro + ràng buộc
       ↓
Thử nghiệm / hành động có điều kiện / chủ sở hữu
       ↓
Giám sát, học và quyết định tiếp
~~~

**Một phương án tốt** không đơn giản là phương án có KPI tăng nhiều nhất. Nó là lựa chọn tốt **theo mục tiêu kinh doanh và ràng buộc thực**, với rủi ro và điều kiện xác nhận được công khai.

## 2. Viết “decision statement” trước khi xây dashboard đẹp

### 2.1. Sáu thành phần bắt buộc

1. **Decision owner:** Ai có quyền chọn, phê duyệt ngân sách, phân bổ đội triển khai?
2. **Đối tượng:** Tập người dùng, thị trường, thiết bị và loại trải nghiệm nào?
3. **Thời hạn:** Quyết định phải có khi nào, phương án mất bao lâu có hiệu lực?
4. **Mục tiêu:** Tối ưu activation, lợi nhuận, SLA, retention hay một hàm lợi ích đa mục tiêu?
5. **Tập phương án:** A/B/C và **giữ nguyên hiện trạng (D)**; có lựa chọn kiểm chứng thêm không?
6. **Ràng buộc/đạo đức:** Ngân sách, nhân lực, privacy/consent, khả năng rollback, chất lượng khách hàng, trải nghiệm không được làm xấu.

Ví dụ decision statement:

> “Trưởng bộ phận Product cùng Growth cần chọn **một hướng ưu tiên đầu tiên** để cải thiện **tỷ lệ người dùng mới hoàn tất booking đầu tiên trong 7 ngày sau đăng ký** trên mobile. Quyết định dùng dữ liệu các cohort đã đủ 7 ngày theo dõi; ngân sách tối đa minh họa **20 triệu VND** cho mỗi phương án. So sánh net contribution dự kiến trên **bốn cohort tuần sau khi phương án đã hoạt động**, cùng các yêu cầu bảo vệ quyền người dùng, không giảm chất lượng booking và không tạo lỗi thanh toán. Nếu chưa biết nguyên nhân, ưu tiên audit và thử nghiệm trước khi rollout rộng.”

**Mốc “bốn cohort sau khi có hiệu lực” khác “bốn tuần tính từ hôm nay”.** Một phương án mất hai tuần xây dựng không thể nhận trọn bốn tuần lợi ích trong một deadline bốn tuần bắt đầu hôm nay. Bài giữ cùng bốn cohort **sau khi mỗi phương án bắt đầu vận hành** để so phép tính cơ bản; thời gian triển khai sẽ được đưa vào **ma trận quyết định** riêng.

### 2.2. Viết rõ phương án “không làm”

Lựa chọn D = **chưa thay đổi sản phẩm/chương trình**, tiếp tục đo dữ liệu và duy trì quy trình hiện hành. Trong **mô hình lợi ích gia tăng so với hiện trạng**, D có **incremental benefit = 0** và **intervention cost = 0**. Điều này **không** có nghĩa D không có chi phí cơ hội hoặc rằng activation sẽ không biến động tự nhiên; nó chỉ là **mốc so sánh của mô hình quyết định**.

Nếu có hành động kiểm tra an toàn hoặc sửa lỗi bắt buộc, đó là **nghĩa vụ vận hành** chứ không nên cho D quyền né tránh một sự cố nghiêm trọng. Với những thay đổi có rủi ro không thể đảo ngược, “điều tra thêm” có thể là một phương án hợp lý.

## 3. Bộ dữ liệu xuyên suốt: quan sát activation giảm

### 3.1. Target và denominator

**Activation rate** trong ví dụ:

\[
r=\frac{\text{số người dùng đăng ký hợp lệ hoàn tất booking đầu tiên trong 7 ngày}}
{\text{số người dùng đăng ký hợp lệ cùng cohort}}.
\]

Grain = **một người dùng đăng ký hợp lệ**. Mỗi người dùng xuất hiện **một lần trong cohort**, không phải một click/session. Device ghi theo **thiết bị lúc đăng ký**. Một booking hoàn tất sau ngày thứ 7 không được tính vào target 7-day activation này.

Hai kỳ so sánh được gọi là **Kỳ trước (P0)** và **Kỳ quan sát (P1)**. Giả định cả hai:

- Cùng định nghĩa eligible signup, activation event, thời gian địa phương và exclusions.
- Đều **đã chờ đủ 7 ngày theo dõi** cộng thời gian trễ ingestion.
- Có cùng độ dài một tuần, không có thay đổi lớn về lịch, nguồn hoặc population mà chưa được kiểm tra.
- Device groups Mobile/Desktop tạo **phân hoạch không chồng nhau**.

### 3.2. Bảng quan sát đã chuẩn hóa

| Nhóm device | Eligible users P0 | Activated P0 | Rate P0 | Eligible users P1 | Activated P1 | Rate P1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Mobile** | **6.000** | **2.400** | **40,0%** | **6.000** | **1.980** | **33,0%** |
| **Desktop** | **4.000** | **1.600** | **40,0%** | **4.000** | **1.620** | **40,5%** |
| **Tổng** | **10.000** | **4.000** | **40,0%** | **10.000** | **3.600** | **36,0%** |

Tổng eligible users không đổi: 10.000. Số activated users giảm:

\[
\Delta A=3.600-4.000=\boxed{-400\text{ người/kỳ}}.
\]

Tỷ lệ activation:

\[
\Delta r=0{,}36-0{,}40
=\boxed{-0{,}04=-4\text{ điểm phần trăm (pp)}}.
\]

Thay đổi tương đối của rate:

\[
\frac{0{,}36-0{,}40}{0{,}40}
=\boxed{-10\%}.
\]

**−4 pp khác −10% tương đối.** Một báo cáo chỉ viết “activation giảm 4%” khi muốn nói −4 pp sẽ dẫn tới ước tính quy mô cơ hội sai.

### 3.3. Đóng góp theo nhóm khi shares không đổi

- Mobile: \(1.980-2.400=\boxed{-420}\) activated users.
- Desktop: \(1.620-1.600=\boxed{+20}\) activated users.
- Net: \(-420+20=\boxed{-400}\).

Vì tỷ trọng Mobile/Desktop giữ ở **60%/40%** ở cả hai kỳ, đóng góp vào thay đổi rate tổng:

\[
\Delta r_{\mathrm{mobile}}
=0{,}6(0{,}33-0{,}40)
=\boxed{-4{,}2\text{ pp}},
\]

\[
\Delta r_{\mathrm{desktop}}
=0{,}4(0{,}405-0{,}40)
=\boxed{+0{,}2\text{ pp}}.
\]

Tổng = **−4,0 pp**. Đây là **định vị mô tả**, không chứng minh nguyên nhân từ một sự cố mobile. Phải kiểm tra phiên bản phần mềm, đường đi checkout, thông số acquisition, ngẫu nhiên và instrumentation trước khi hành động.

### 3.4. “400 người thiếu so với P0” chưa phải uplift của một can thiệp

400 là **khoảng chênh quan sát** giữa hai kỳ. Chưa có cơ sở nói “sửa lỗi X sẽ khôi phục cả 400”. Nếu thị trường, retention, traffic quality hoặc chính sách thay đổi, ngay cả khi không làm gì, activation có thể tự hồi phục hoặc giảm tiếp.

Khi xây mô hình phương án, bài dùng **mức uplift giả định** (chưa kiểm chứng) thay vì lấy 400 làm effect chắc chắn. Đây là khác biệt cốt lõi giữa **size of problem** và **causal incremental benefit of an action**.

## 4. Chuyển insight thành các phương án có thể thực hiện

### 4.1. Nguyên tắc thiết kế

Một phương án hành động phải trả lời tối thiểu:

- **Thay đổi gì?** Ví dụ: thay quy trình xử lý thất bại xác thực mobile, không phải “cải thiện trải nghiệm”.
- **Cho ai?** Người dùng đăng ký mới trên mobile hoặc nhóm đã đồng ý nhận nhắc nhở.
- **Phát hành ở đâu và bằng cơ chế nào?** Feature flag, phiên bản ứng dụng, thử nghiệm randomization hay hệ thống CRM.
- **Khi nào?** Thời gian xây, ngày có hiệu lực, thời gian chờ đủ dữ liệu.
- **Ai sở hữu?** Product/Engineering/Growth/CRM, một người chịu trách nhiệm cuối.
- **Mức tác động nào là giả định?** Uplift theo **điểm phần trăm** đối với denominator cụ thể.
- **Bao nhiêu chi phí/rủi ro?** Build, vận hành, hỗ trợ, consent, rollback.
- **Thành công/không thành công là gì?** Primary metric, guardrails, stopping và review.

Tránh phương án kiểu “dùng AI tối ưu” hoặc “đẩy mạnh marketing” không có population, intervention, measurement và owner xác định.

### 4.2. Bốn lựa chọn ban đầu

Các mức hiệu quả bên dưới **là kịch bản do người phân tích đặt để học cách ra quyết định**, không phải kết quả A/B hay causal model.

| Phương án | Can thiệp cụ thể | Đối tượng chịu tác động | Cơ chế giả thuyết | Điều cần xác minh |
| --- | --- | --- | --- | --- |
| **A — Sửa luồng xác thực/booking mobile** | Sửa retry state và hiển thị lỗi rõ; có feature flag/rollback | **6.000 người đăng ký mobile/tuần** | Bớt rơi rụng ở bước hoàn tất booking | Error logs, funnel, reproduction, version cohort |
| **B — Onboarding hướng dẫn từng bước** | Thử flow hướng dẫn/giảm bước trên mobile | **6.000 người mobile/tuần** | Giảm tải nhận thức và khó hiểu thao tác | Drop-off step, task testing, accessibility |
| **C — Nhắc nhở đúng quy định** | Gửi thông báo có opt-in tới người chưa kích hoạt | **3.000 người đủ điều kiện đồng ý nhận/tuần** | Quay lại hoàn tất hành trình bị bỏ dở | Consent, deliverability, holdout, fatigue |
| **D — Giữ nguyên, giám sát** | Không triển khai thay đổi sản phẩm/growth | Không có exposed users mới | Không nhận incremental effect từ intervention | Kiểm tra nguồn, drift, cơ hội bị bỏ lỡ |

**Các phương án được xem là loại trừ nhau tại quyết định ưu tiên đầu tiên.** Không tự cộng uplift A+B+C vì có thể cùng tác động lên một người, tác động chồng lấn, cannibalization hoặc lẫn đối tượng. Chỉ sau khi đo incremental effect có thể thiết kế phối hợp.

### 4.3. Phương án kiểm chứng trước khi triển khai

Trong thực tế còn một lựa chọn **“Q — chỉ audit/đo bổ sung”**:

1. Đối soát activation tracking và 7-day maturity.
2. Điều tra logs trên mobile, funnel errors, app versions, nguồn acquired traffic.
3. Xác thực người dùng thực có gặp lỗi hay chỉ thiếu activation events.
4. Xác định điều kiện để mở một thử nghiệm nhỏ; không thay hệ thống diện rộng trước khi phân biệt measurement incident với product issue.

**Q là một bước kiểm chứng**, không mặc định là “cải thiện conversion”. Trong bảng tính lợi ích dưới đây, chi phí audit cơ sở chưa được định lượng nên **không nằm trong net của A/B/C**; cần cộng chi phí thực tế nếu có vào business case cuối.

Nếu có lỗi thanh toán/an toàn nghiêm trọng đã xác nhận, sửa khẩn cấp có thể là **nghĩa vụ khôi phục dịch vụ**, không nên cố tình duy trì lỗi để làm đối chứng A/B. Thử nghiệm chỉ thích hợp cho các biến thể **an toàn và có khả năng đảo ngược**, phù hợp đạo đức và quy trình triển khai.

## 5. Chốt đơn vị đánh giá trước khi tính ROI

### 5.1. Cửa sổ mô hình hóa

Giả định mỗi tuần sau khi phương án có hiệu lực có:

| Dân số dự kiến mỗi tuần | Số người |
| --- | ---: |
| Mobile eligible new users | **6.000** |
| Desktop eligible new users | **4.000** |
| Tổng eligible new users | **10.000** |
| Opt-in eligible subset trong mobile, áp dụng C | **3.000** |

Đánh giá **4 cohort tuần sau khi phương án đã đi vào vận hành**, do đó:

\[
N_{\mathrm{mobile}}=6.000\times4
=\boxed{24.000\text{ người}},
\]

\[
N_{\mathrm{opt\mbox{-}in}}=3.000\times4
=\boxed{12.000\text{ người}}.
\]

**Điều kiện:** Dự báo quy mô 6.000 và 3.000 mỗi tuần là **giả định kịch bản**, không phải cam kết. Nếu acquisition mix, luật consent hoặc nhu cầu đổi, impact phải tính lại.

### 5.2. Giá trị trên một activation tăng thêm

Giả sử Finance dùng một hệ số kế hoạch:

\[
v=\boxed{120.000\text{ VND trên một activated user gia tăng thực sự}}.
\]

Đây là **contribution sau biến phí liên quan** trong **30 ngày tiếp sau activation của từng cohort**, trước chi phí triển khai/nhắc nhở. Để dùng \(v\) cho người được can thiệp, ta **giả định** người tăng thêm do can thiệp có contribution trung bình đúng bằng 120.000 VND. Đây **không phải** một kết quả đã được đo về marginal user: họ có thể ít giao dịch hoặc hoàn tiền nhiều hơn người kích hoạt tự nhiên.

Vì mỗi weekly cohort cần **7 ngày để chốt activation và 30 ngày nữa để đo contribution**, tiền có thể **không thu hết trong chính bốn tuần triển khai**. Model ở đây là contribution economics của **bốn cohort sau khi kết quả chín**, không phải cash flow trong bốn tuần lịch.

### 5.3. Mô hình lợi ích ròng

Với phương án \(j\):

\[
\begin{aligned}
\mathrm{IncrementalActivations}_j
&=N_j\,u_j,\\
\mathrm{GrossContribution}_j
&=N_j\,u_j\,v,\\
\mathrm{NetIncrementalValue}_j
&=N_j\,u_j\,v-C_j,
\end{aligned}
\]

trong đó \(u_j\) là **uplift tuyệt đối trên activation rate của đúng population được phơi nhiễm** (ví dụ \(0{,}02\) tương đương +2 pp), \(C_j\) là chi phí triển khai và vận hành của phương án trong phạm vi đánh giá.

Nếu có fixed cap hoặc uptake rate, cần mô hình hóa riêng. **Không nhân “2% tương đối” thành 0,02 pp**; muốn dùng relative lift phải chuyển qua baseline rate trước.

### 5.4. Chi phí của từng phương án

| Phương án | Build/thiết lập | Vận hành trên 4 cohort | Tổng \(C_j\) |
| --- | ---: | ---: | ---: |
| **A** | 12 triệu VND | 4 triệu VND | **16 triệu VND** |
| **B** | 15 triệu VND | 3 triệu VND | **18 triệu VND** |
| **C** | 3 triệu VND | 3 triệu VND | **6 triệu VND** |
| **D** | 0 | 0 | **0 VND can thiệp** |

Các khoản này **không bao gồm** chi phí vốn, opportunity cost của Engineering, thời gian chờ rollout, chi phí audit chưa định giá, rủi ro pháp lý hoặc rủi ro sản phẩm phát sinh ngoài giả định. Một business case thật cần xác nhận **cost scope và cost owner**, không biến số net minh họa thành ngân sách phê duyệt.

## 6. Tính phương án trung tâm: tác động, doanh thu đóng góp và net

### 6.1. Các giả định uplift chính

| Phương án | Exposed users trong 4 cohort | Uplift tuyệt đối trung tâm | Uplift tương đương trên toàn bộ mobile |
| --- | ---: | ---: | ---: |
| **A** | 24.000 mobile | **+2,0 pp** trên mobile | **+2,0 pp** |
| **B** | 24.000 mobile | **+1,5 pp** trên mobile | **+1,5 pp** |
| **C** | 12.000 opted-in mobile | **+2,0 pp** trên opted-in | **+1,0 pp** nếu quy mô như dự kiến |
| **D** | 0 | **0 pp** can thiệp | **0 pp** |

Với C, uplift +2 pp là **trên 12.000 người có consent và đủ điều kiện gửi**, **không phải** +2 pp trên toàn bộ 24.000 mobile users. Nếu opt-in subset có activation baseline khác nhóm không opt-in, ta vẫn có thể tính **số activated tăng thêm** từ \(N_j u_j\) theo giả định, nhưng không được tự gán baseline rate của subgroup khi chưa biết.

### 6.2. Phương án A

\[
\mathrm{Activations}_A
=24.000\times0{,}02
=\boxed{480\text{ người}},
\]

\[
\mathrm{Gross}_A
=480\times120.000
=\boxed{57{,}6\text{ triệu VND}},
\]

\[
\mathrm{Net}_A
=57{,}6-16
=\boxed{41{,}6\text{ triệu VND}}.
\]

### 6.3. Phương án B

\[
\mathrm{Activations}_B
=24.000\times0{,}015
=\boxed{360},
\]

\[
\mathrm{Gross}_B
=360\times120.000
=\boxed{43{,}2\text{ triệu VND}},
\]

\[
\mathrm{Net}_B
=43{,}2-18
=\boxed{25{,}2\text{ triệu VND}}.
\]

### 6.4. Phương án C

\[
\mathrm{Activations}_C
=12.000\times0{,}02
=\boxed{240},
\]

\[
\mathrm{Gross}_C
=240\times120.000
=\boxed{28{,}8\text{ triệu VND}},
\]

\[
\mathrm{Net}_C
=28{,}8-6
=\boxed{22{,}8\text{ triệu VND}}.
\]

### 6.5. Bảng so sánh trung tâm

| Phương án | Người kích hoạt tăng thêm *giả định* | Gross contribution | Chi phí | Net incremental value |
| --- | ---: | ---: | ---: | ---: |
| **A** | **480** | **57,6 triệu** | **16 triệu** | **+41,6 triệu VND** |
| **B** | **360** | **43,2 triệu** | **18 triệu** | **+25,2 triệu VND** |
| **C** | **240** | **28,8 triệu** | **6 triệu** | **+22,8 triệu VND** |
| **D** | **0** | **0** | **0** | **0 triệu VND** |

**Trong kịch bản trung tâm, A đứng đầu về net**. Đây **không phải bằng chứng A sẽ tạo 41,6 triệu**: uplift chưa được nhận dạng nhân quả, value/activated user chưa được đo cho marginal compliers, chi phí và vận hành chỉ là kế hoạch, và thời gian bắt đầu có hiệu lực khác nhau.

### 6.6. Ảnh hưởng lên KPI tổng (nếu population giữ nguyên)

Rate current nền tảng =36%; có 10.000 eligible users/tuần. Giả sử chỉ thay Mobile, Desktop giữ 40,5% và các giả định về mix không đổi:

| Phương án | Activations tăng thêm/tuần | Mobile activation rate *giả định* | Toàn nền tảng *giả định* |
| --- | ---: | ---: | ---: |
| **D — hiện trạng** | 0 | **33,0%** | **36,0%** |
| **A** | +120 | **35,0%** | **37,2%** |
| **B** | +90 | **34,5%** | **36,9%** |
| **C** | +60 trên opted-in | **34,0%** khi gộp mobile | **36,6%** |

Các tỷ lệ trên chỉ là **central scenario**. A phục hồi 1,2 pp của aggregate, **không phải** toàn bộ khoảng giảm 4 pp. Nếu sample composition hoặc concurrent changes đổi, hiệu quả thực khác bảng.

## 7. Break-even: phải tăng bao nhiêu mới đáng chi?

### 7.1. Ngưỡng theo số activated users

Tại hòa vốn:

\[
N_j u_j v-C_j=0
\quad\Longrightarrow\quad
N_j u_j=\frac{C_j}{v}.
\]

Với \(v=120.000\) VND mỗi incremental activation:

| Phương án | Chi phí | Số activation hòa vốn về mặt đại số | Ngưỡng activation nguyên |
| --- | ---: | ---: | ---: |
| **A** | 16 triệu | 133,333… | **134** để net dương |
| **B** | 18 triệu | 150 | **150** để net không âm; **151** để net dương |
| **C** | 6 triệu | 50 | **50** để net không âm; **51** để net dương |
| **D** | 0 | 0 | Không có chi phí can thiệp |

Đây là **economic break-even**, không phải statistical significance threshold. Số tiền thực có thể phát sinh theo fixed/variable cost không tuyến tính; ví dụ mỗi thông báo làm tăng chi phí tin nhắn hay support tickets, phải mở rộng \(C_j\) theo exposure.

### 7.2. Ngưỡng uplift tuyệt đối

\[
u^{BE}_j=\frac{C_j}{N_j v}.
\]

Do \(N_A=N_B=24.000\):

\[
u_A^{BE}
=\frac{16.000.000}{24.000\times120.000}
\approx0{,}005556
=\boxed{0{,}556\text{ pp}}.
\]

\[
u_B^{BE}
=\frac{18.000.000}{24.000\times120.000}
=0{,}00625
=\boxed{0{,}625\text{ pp}}.
\]

Với C, denominator **12.000 opted-in**, không phải 24.000:

\[
u_C^{BE}
=\frac{6.000.000}{12.000\times120.000}
\approx0{,}004167
=\boxed{0{,}417\text{ pp trên opted-in}}.
\]

Chuyển ra tăng trung bình trên **toàn bộ mobile** theo cơ cấu giả định 50% opted-in, C cần \(0{,}417\times0{,}5\approx0{,}208\) pp. Nhưng khi nghiệm thu C, nên đo **intent-to-treat uplift trên population thực sự được randomize/eligible**, không đổi mẫu số sau khi nhìn kết quả.

**Nói “A cần ít nhất +0,556%” là nhập nhằng**: ở đây là **+0,556 điểm phần trăm tuyệt đối**, không phải +0,556% relative lift. Nếu mobile baseline 33%, mức break-even rate gần 33,556%.

### 7.3. Ngưỡng theo giá trị người kích hoạt

Nếu uplift trung tâm là đúng, giá trị đóng góp mỗi activation cần đạt:

\[
v^{BE}_j=\frac{C_j}{N_j u_j}.
\]

- A: \(16.000.000/480=\boxed{33.333{,}33\text{ VND/activation}}\).
- B: \(18.000.000/360=\boxed{50.000\text{ VND/activation}}\).
- C: \(6.000.000/240=\boxed{25.000\text{ VND/activation}}\).

Ở giả định \(v=120.000\), cả ba có net dương trong central case. Tuy nhiên nếu **marginal activations ít giá trị hơn**, thực tế có thể đảo thứ hạng. Một analyst nên kiểm tra cả **uplift** lẫn **value per marginal activation**, không chỉ tỷ lệ conversion.

## 8. Kịch bản thấp – trung tâm – cao để không đánh cược một con số

### 8.1. Công khai phân bố giả định, không giả danh CI

Đặt ba mức uplift cho mỗi phương án:

| Phương án | Low | Central | High | Population |
| --- | ---: | ---: | ---: | --- |
| **A** | **+0,5 pp** | **+2,0 pp** | **+3,0 pp** | 24.000 mobile |
| **B** | **0 pp** | **+1,5 pp** | **+2,5 pp** | 24.000 mobile |
| **C** | **0 pp** | **+2,0 pp** | **+4,0 pp** | 12.000 opted-in |
| **D** | 0 pp | 0 pp | 0 pp | Không can thiệp |

Đây là **ba trạng thái giả định được chọn để nghiên cứu độ nhạy**, **không phải phân vị thống kê, 95% CI hay prediction interval đã hiệu chỉnh**. Nếu Product nêu “2 pp” mà không biết từ đâu, nên gắn trạng thái **assumption/no causal estimate**.

### 8.2. Tính net mỗi kịch bản

Áp dụng \(Nuv-C\), đơn vị **triệu VND**:

| Phương án | Low net | Central net | High net |
| --- | ---: | ---: | ---: |
| **A** | **−1,6** | **+41,6** | **+70,4** |
| **B** | **−18,0** | **+25,2** | **+54,0** |
| **C** | **−6,0** | **+22,8** | **+51,6** |
| **D** | **0,0** | **0,0** | **0,0** |

Kiểm tra A-low: \(24.000\times0{,}005=120\) activation, gross \(120\times120.000=14,4\) triệu, trừ 16 triệu ⇒ **−1,6 triệu VND**. Vậy kết luận “A luôn lời” là **sai ngay trong bảng giả định**.

### 8.3. Giá trị kỳ vọng nếu buộc phải đặt xác suất

Để minh họa **expected value (EV)**, giả sử người quyết định gán xác suất chủ quan:

\[
P(\mathrm{Low})=25\%,\quad
P(\mathrm{Central})=50\%,\quad
P(\mathrm{High})=25\%.
\]

Xác suất này **không được ước lượng từ dữ liệu** và có thể thay đổi sau khi thu thêm bằng chứng. EV:

\[
\mathrm{EV}_j=\sum_s P(s)\,\mathrm{Net}_{j,s}.
\]

| Phương án | Phép tính EV, triệu VND | EV |
| --- | --- | ---: |
| **A** | 0,25(−1,6)+0,5(41,6)+0,25(70,4) | **+38,0** |
| **B** | 0,25(−18)+0,5(25,2)+0,25(54) | **+21,6** |
| **C** | 0,25(−6)+0,5(22,8)+0,25(51,6) | **+22,8** |
| **D** | 0 | **0,0** |

Theo **đúng tập giả định này**, A có EV lớn nhất. Nhưng bảng EV **không phải giá trị chắc chắn thu về** và không tự đủ để chọn A khi có rủi ro vận hành/consent, hạn chót và khả năng rollback.

**Lưu ý:** Cùng nhãn “Low/Central/High” giữa các phương án không tự có nghĩa hiệu quả của A/B/C cùng tăng giảm trong một trạng thái thị trường; muốn tính **giá trị thông tin hoàn hảo, regret theo state hoặc phân bố portofolio**, phải mô tả **joint uncertainty** giữa các phương án, không chỉ marginal scenarios.

### 8.4. Nếu giá trị marginal activation không phải 120.000 VND?

Giữ A ở **central uplift +2 pp**, tức 480 activations, nhưng thay \(v\):

| Giá trị VND/activation | Gross A | Net A |
| --- | ---: | ---: |
| **80.000** | 38,4 triệu | **+22,4 triệu** |
| **120.000** | 57,6 triệu | **+41,6 triệu** |
| **160.000** | 76,8 triệu | **+60,8 triệu** |

Kết quả nhạy với **marginal value**. Dữ liệu Finance có thể cho average margin của tất cả activated users nhưng **không phản ánh marginal users tăng thêm nhờ can thiệp**. Nếu họ có ít booking giá trị thấp hoặc chi phí chăm sóc cao, \(v\) thực có thể thấp hơn nhiều.

### 8.5. Nếu eligible population giảm 20%?

Giữ uplift và \(v\) cố định, giảm mobile exposure từ 24.000 xuống **19.200**:

\[
\mathrm{Net}_A
=19.200\times0{,}02\times120.000-16.000.000
=\boxed{30{,}08\text{ triệu VND}}.
\]

Nói “A vẫn dương” đúng trong ví dụ này, nhưng chưa cho biết rủi ro tương tác: nếu vừa ít người dùng vừa uplift nhỏ, net có thể âm. Tốt nhất là xây một **scenario matrix** hoặc mô phỏng phân bố có nguồn assumptions hợp lý.

## 9. Chọn theo nhiều tiêu chí: đâu là điều kiện bắt buộc?

### 9.1. Không mọi thứ nên quy về VND

| Tiêu chí | A — sửa xác thực | B — redesign | C — nhắc opt-in | D — giữ nguyên |
| --- | --- | --- | --- | --- |
| **Net trung tâm** | +41,6 triệu | +25,2 triệu | +22,8 triệu | 0 |
| **Downside low-case** | −1,6 triệu | −18 triệu | −6 triệu | 0 |
| **Ước thời gian có hiệu lực** | **1 tuần** giả định | **2 tuần** giả định | **3 ngày** giả định | Ngay |
| **Khả năng rollback** | Cao nếu có feature flag | Trung bình/cần migration | Cao nếu campaign tắt được | Không phát sinh thay đổi |
| **Evidence về efficacy** | **Chưa có thử nghiệm** | Chưa có thử nghiệm | Chưa có thử nghiệm | Không có effect mới |
| **Rủi ro nổi bật** | Lỗi auth/booking regression | Usability/accessibility | Consent, fatigue, deliverability | Bỏ lỡ cơ hội, không chữa lỗi |
| **Chủ sở hữu** | Engineering/Product | Product/Design | CRM/Legal/Growth | Product/Analytics |

Các mốc **3 ngày/1 tuần/2 tuần là giả định planning**, cần đội triển khai xác nhận. Bảng không tuyên bố phương án C chắc chắn được triển khai nhanh hay hợp pháp chỉ vì có vẻ nhẹ hơn.

### 9.2. Thứ tự lựa chọn phù hợp hơn cộng điểm tùy ý

1. **Veto criteria:** Không vi phạm pháp lý/consent, bảo mật, thanh toán, accessibility; đủ data-quality để không hành động trên measurement incident giả.
2. **Feasibility:** Có owner, kỹ thuật, ngân sách và thời gian thật trước deadline.
3. **Quantitative impact:** Net/impact/uncertainty ở cùng horizon và target population.
4. **Reversibility:** Có thể đo và rollback nếu guardrail hỏng?
5. **Learning value:** Có thể thiết kế thử nghiệm giúp quyết định sau?
6. **Phân bổ nguồn lực:** Chi phí cơ hội của team và các dự án khác.

Nếu một phương án có **net rất lớn nhưng vi phạm consent hoặc thanh toán**, không nên “bù” vi phạm ấy bằng vài điểm tài chính trong weighted score. Một số điều kiện là **hard constraints**, không phải preferences.

### 9.3. Khi có deadline khác, phương án khác có thể phù hợp

Giả sử Leadership đặt yêu cầu **triển khai thay đổi có thể bật/tắt trong 5 ngày** và mọi yêu cầu pháp lý đã đạt:

- A cần 7 ngày và B cần 14 ngày theo giả định → **không đáp ứng deadline**.
- C cần 3 ngày → có thể đáp ứng **nếu consent và nguồn thật sự sẵn**.
- D/điều tra thêm vẫn là lựa chọn nếu không đủ chứng cứ và rủi ro cao.

Ở deadline này, A có EV lớn nhất **không làm A trở thành phương án khả thi**. Người ra quyết định cần chọn trong **feasible set**, có thể tách lựa chọn “ngắn hạn C/Q” khỏi “trung hạn A thử nghiệm”.

### 9.4. Người chịu trách nhiệm có mức chịu rủi ro khác nhau

Một Finance team có ngưỡng **không chấp nhận worst-case net dưới −5 triệu VND** trên ba kịch bản minh họa:

- A low-case **−1,6 triệu**: qua ngưỡng này.
- B **−18 triệu**: không qua.
- C **−6 triệu**: không qua.
- D **0**: qua.

Đây chỉ là bài tập chính sách **trên ba tình huống đã định**, không phải chứng minh A có tail loss tối đa −1,6 triệu trong thực tế. Nếu tác động có thể âm hoặc chi phí vượt dự toán, loss thật có thể lớn hơn; cần thêm stress scenarios.

## 10. Tách quyết định “triển khai ngay” khỏi “đầu tư để học”

### 10.1. Hai loại hành động khác nhau

**Operational decision:** thay đổi một quy trình đã biết gây lỗi nghiêm trọng, có reproduction/countermeasure đáng tin và trách nhiệm khôi phục dịch vụ. Trong trường hợp này nên xử lý theo incident management; không trì hoãn sửa lỗi an toàn chỉ để giữ control bị hỏng.

**Learning decision:** chưa chắc bước onboarding nào là nguyên nhân, cần lựa chọn một thiết kế để thử nghiệm. Lúc này **A/B testing có holdout** là cách nâng chất lượng bằng chứng, nếu test an toàn và đủ người dùng/công suất.

Một điều tra data quality cũng là hành động: đôi khi **tránh triển khai sai** có giá trị cao hơn cố tối ưu một KPI đang đo nhầm.

### 10.2. Giá trị thông tin (value of information)

Hỏi: “Một thử nghiệm/audit có khả năng thay đổi quyết định không? Giá trị tránh sai lầm có vượt chi phí và trì hoãn không?”

Về nguyên tắc:

\[
\mathrm{EVSI}
=E[\max_j E[U_j\mid\mathrm{new\ evidence}]]
-\max_jE[U_j],
\]

trong đó \(U_j\) là utility phù hợp, bao gồm chi phí/rủi ro. **EVSI** là *expected value of sample information* trước khi trừ chi phí thu thập thông tin; trong thực tế cần mô hình prior, chất lượng tín hiệu và cách tín hiệu làm đổi hành động. Không lấy **max high-case − max central-case** rồi gọi đó là EVSI.

Ví dụ tối giản độc lập: một audit tốn **2 triệu VND**, analyst giả định **20% khả năng** có lỗi đo lường làm việc triển khai A ở thời điểm này **lãng phí hoàn toàn 16 triệu VND**; audit được giả định phát hiện đúng toàn bộ lỗi ấy và ngăn được chi phí A:

\[
20\%\times16\text{ triệu}=3{,}2\text{ triệu VND}.
\]

Lợi ích tránh chi phí giả định **3,2 triệu** trừ chi phí audit **2 triệu** = **+1,2 triệu VND**; đó chỉ là ví dụ về logic kiểm chứng, **không phải tính EVSI chính thức** và bỏ qua false positives, opportunity cost, delay, giá trị sửa dữ liệu/khôi phục niềm tin. Cần xác thực xác suất và độ nhạy audit trước khi dùng cho kế hoạch thật.

## 11. Biến phương án A thành một thử nghiệm có thể kiểm chứng

### 11.1. Hypothesis, estimand và đơn vị ngẫu nhiên hóa

Nếu audit xác nhận có một vấn đề UX **không nguy hiểm** và hai flow đều đáp ứng tiêu chuẩn an toàn, có thể thử:

> **Giả thuyết:** Khi một người dùng đủ điều kiện đăng ký mobile được phân vào flow xác thực mới, xác suất hoàn tất booking đầu tiên trong 7 ngày tăng so với flow hiện hành, không làm tăng lỗi thanh toán, hoàn tiền, crash hoặc khiếu nại hỗ trợ.

**Primary estimand**:

\[
\mathrm{ATE}_{\mathrm{eligible\ mobile}}
=P(Y=1\mid \mathrm{assigned\ treatment})
-P(Y=1\mid \mathrm{assigned\ control})
\]

theo thiết kế randomization, với \(Y=1\) nếu người dùng đã hoàn tất booking đầu tiên trong 7 ngày kể từ đăng ký.

**Randomization unit = người dùng đăng ký mới**, không phải session hay page view. Nếu user đăng nhập nhiều thiết bị, assignment phải **nhất quán theo user ID** để tránh thấy hai flow lẫn nhau. Trường hợp có network spillover hoặc đơn vị xử lý theo store, cần thiết kế cluster thích hợp.

**Ước lượng intention-to-treat (ITT)** phải theo **toàn bộ người dùng được randomize có eligibility hợp lệ**, kể cả không mở flow hoặc trải nghiệm lỗi; chỉ tính người thực sự nhận đủ thay đổi có thể gây bias.

### 11.2. Số liệu thử nghiệm giả định — không phải kết quả đã quan sát

Giả sử trong bốn tuần thử nghiệm có **24.000 mobile eligible users**, chia **12.000 control và 12.000 treatment**, và kết quả *nếu* uplift đúng trung tâm là:

| Arm | Randomized eligible users | 7-day activated users giả định | Activation rate |
| --- | ---: | ---: | ---: |
| **Control** | **12.000** | **3.960** | **33,0%** |
| **Treatment** | **12.000** | **4.200** | **35,0%** |
| **Difference** | — | **+240 so với control rate** | **+2,0 pp** |

Ở đây +240 là **số activation dự kiến thêm trong 12.000 người treatment so với counterfactual họ giữ rate control 33%**. Nó **không phải** +480. **Con số +480 trong bảng business case là scenario khi flow A được áp dụng cho toàn bộ 24.000 eligible mobile users của bốn cohort vận hành sau khi rollout**.

Điểm này rất quan trọng: cùng uplift +2 pp, nhưng số người thực sự được exposed trong **thử nghiệm 50/50** là 12.000, còn trong **full rollout** là 24.000. Không dùng benefit của full rollout để mô tả realized benefit của giai đoạn A/B.

### 11.3. Ví dụ SE/CI cho chênh hai tỷ lệ — điều kiện mạnh

Giả sử mỗi user là một Bernoulli observation độc lập, assignment đúng và không có missing outcomes:

\[
\widehat d=\frac{4.200}{12.000}
-\frac{3.960}{12.000}=0{,}02.
\]

SE Wald xấp xỉ:

\[
\widehat{\mathrm{SE}}(\widehat d)
=\sqrt{
\frac{0{,}35(1-0{,}35)}{12.000}
+\frac{0{,}33(1-0{,}33)}{12.000}
}
\approx\boxed{0{,}00611=0{,}611\text{ pp}}.
\]

Khoảng Wald minh họa 95%:

\[
0{,}02\pm1{,}96(0{,}00611)
\approx\boxed{[0{,}0080;\,0{,}0320]},
\]

tức **[+0,80; +3,20] điểm phần trăm**. Kết quả này chỉ là **ví dụ nếu counts giả định thực sự xảy ra**, không phải interval từ một thử nghiệm đã chạy. Trong thực tế, cần kiểm tra balance, sample-ratio mismatch, mature outcomes, interference, multiple comparisons và sequential testing.

### 11.4. Đừng nhầm CI của uplift với điều kiện launch

Một **điều kiện thống kê** có thể là CI 95% của ITT uplift loại trừ 0 trong hướng tích cực. Một **điều kiện kinh tế** có thể là uplift lớn hơn ngưỡng hòa vốn **+0,556 pp cho full rollout A trên 24.000 users**. Một **điều kiện an toàn** là guardrails không suy giảm quá ngưỡng.

Trong số liệu thử nghiệm giả định, cận dưới Wald khoảng **+0,80 pp** lớn hơn **+0,556 pp**. Tuy vậy **không tự phát lệnh launch** từ so sánh này:

- Break-even A được tính trên **4 full-rollout cohorts** sau khi flow có hiệu lực; test 50/50 có exposure, chi phí và delay khác.
- Ước lượng \(v=120.000\) VND/marginal activation và total costs vẫn là assumptions.
- Tác động có thể khác khi mở 100% (network, performance, selection, seasonality).
- Một kết quả có CI tốt vẫn có thể **không qua guardrails** (ví dụ payment failures).
- Quyết định phải tuân thủ quy trình thử nghiệm đã đăng ký; không nhìn p-value hằng ngày rồi dừng bất ngờ.

**Không biến một threshold tài chính thành statistical p-value threshold.** Hai điều kiện trả lời hai câu hỏi khác nhau.

### 11.5. Primary metric và guardrails

| Loại | Metric | Quy tắc đo | Cách dùng |
| --- | --- | --- | --- |
| **Primary** | 7-day activation rate | Activated unique eligible users / assigned eligible users | ITT uplift, CI theo randomization |
| **Denominator QA** | Eligible assignments per arm | Count unique user IDs, pre-specified eligibility | SRM và sample leakage |
| **Funnel diagnostic** | OTP retries, valid booking retries | Correct logging, sample maturity | Kiểm tra cơ chế, không thay primary hậu nghiệm |
| **Payment guardrail** | Payment/booking failure rate | Same scope, version, timezone | Có ngưỡng không suy giảm |
| **Quality guardrail** | Refund/cancellation rate | Mature enough follow-up | Tránh “activation giả” kém chất lượng |
| **Experience guardrail** | App crash rate, p95 latency | Technical monitoring | Rollback nếu lỗi nghiêm trọng |
| **Customer protection** | Support tickets, opt-out/complaints | Per eligible user và segment | Không làm tổn hại trải nghiệm |
| **Economic** | 30-day incremental contribution | Đo trên matured treatment/control cohorts | Kiểm tra giả định v, không chỉ score |

Ngưỡng ví dụ do team **phải chốt trước rollout**: không tăng payment failures trên **+0,2 pp** hoặc crash rate trên **+0,1 pp**, theo baseline/measurement contract đã được QA; critical privacy/security failure ⇒ **dừng ngay**, không yêu cầu kiểm định p-value mới hành động. Các ngưỡng là **policy minh họa**, không phải chuẩn ngành.

### 11.6. Khi nào dừng sớm?

Không “peek” liên tục vào significance của primary metric rồi dừng ngay khi \(p<0{,}05\) nếu design ban đầu là fixed horizon; optional stopping có thể làm tăng false positives. Có thể:

- Định trước fixed sample và maturity window, hoặc
- Dùng group-sequential/always-valid inference đã được thiết kế trước.

**Safety stops** (outage, payments, security) khác **efficacy stops**: sự cố nghiêm trọng phải được xử lý ngay theo incident policy, không cần chờ đủ mẫu.

### 11.7. Học gì khi thử nghiệm không thắng?

Nếu treatment không cải thiện activation và CI đủ hẹp:

- Có thể cơ chế giả thuyết không chi phối vấn đề.
- Có thể fix không đi tới đủ population vì app-version adoption thấp.
- Có thể activation event bị mất hoặc mốc 7 ngày chưa mature.
- Có thể uplift chỉ ở một segment nhỏ, nhưng không được p-hack để tuyên bố toàn cohort thắng.

Nên ghi **effect estimate, CI, rollout fidelity, guardrails và learning**, không chuyển outcome không như ý thành “thí nghiệm thất bại vô ích”.

## 12. Kế hoạch rollout theo giai đoạn và quyền quyết định

### 12.1. Decision gates

| Gate | Câu hỏi | Tiêu chí minh họa | Nếu không đạt |
| --- | --- | --- | --- |
| **G0 — Data quality** | Activation drop có thật? | Metric/taxonomy/window/watermark khớp | Tạm dừng kết luận, sửa data |
| **G1 — Mechanism** | Có bằng chứng lỗi/ma sát trên mobile? | Reproduction, error logs, funnel corroboration | Điều tra thêm; không vội xây A |
| **G2 — Safe experiment** | Có thể randomize/rollout an toàn? | Feature flag, QA, consent/policy, owner | Khôi phục incident hoặc chọn thiết kế khác |
| **G3 — Efficacy** | ITT uplift đủ lớn/đủ tin cậy? | Pre-specified primary endpoint + CI | Không mở rộng hoặc test giả thuyết khác |
| **G4 — Economics** | Contribution thực đủ bù chi phí? | Marginal value, full-rollout costs, threshold | Thu nhỏ phạm vi/không launch |
| **G5 — Guardrails** | Có hại user, payment, privacy? | Non-inferiority/safety boundaries | Rollback/khắc phục |
| **G6 — Scale** | Hiệu quả giữ khi rollout? | 5%→25%→50%→100% có giám sát | Hold/rollback/re-evaluate |

Mức 5/25/50/100% là **ví dụ rollout stages**, không phải tỷ lệ chuẩn. Một lỗi đã được xác nhận làm hại người dùng có thể yêu cầu phục hồi nhanh thay vì giữ người dùng trong flow lỗi vì A/B.

### 12.2. Ai có quyền dừng?

Nên xác định trước:

- **Product owner:** ra quyết định tính năng và primary outcome.
- **Engineering/on-call:** có quyền rollback khi performance/security lỗi.
- **Data Analytics:** bảo vệ metric contract, randomization/inference và report.
- **Finance:** xác nhận cost scope và contribution assumptions.
- **Privacy/Legal/CRM:** kiểm duyệt consent và messaging nếu chọn C.
- **Operations/Support:** cảnh báo hoàn tiền, ticket volume và tác động khách hàng.

**Một owner chịu trách nhiệm cuối**, nhưng các team chức năng có **veto đối với tiêu chuẩn an toàn/pháp lý trong phạm vi trách nhiệm**. Tránh thiết kế “ai cũng đồng thuận” mà không rõ người có quyền chốt hoặc rollback.

### 12.3. Cảnh báo khi learning loop bị đảo ngược

Một flow sai thường là:

~~~text
Insight: mobile activation giảm
     ↓
Sếp chọn sẵn redesign
     ↓
Analytics tìm chart ủng hộ redesign
     ↓
Chỉ đo completed bookings tăng, bỏ qua refunds/cost
     ↓
Quyết định "đã thành công" không có counterfactual
~~~

Flow tốt hơn:

~~~text
Metric contract + problem statement
     ↓
Evidence và giả thuyết cạnh tranh
     ↓
Lựa chọn A/B/C/D (+ audit Q)
     ↓
Assumptions + economics + feasibility/vetoes
     ↓
Thử nghiệm/rollout có holdout hoặc causal design phù hợp
     ↓
Decision gates + guardrails + monitoring
     ↓
Update belief và chọn tiếp
~~~

### 12.4. Khi không thể randomize

Có những can thiệp phải sửa khẩn, triển khai ở một thị trường hoặc xảy ra do chính sách. Khi không thể randomize, cân nhắc **difference-in-differences, synthetic controls, interrupted time series** hoặc các thiết kế nhân quả khác nếu có controls và assumptions phù hợp. Cần kiểm tra parallel trends, spillover, seasonality, changing composition, measurement changes; **trước-sau đơn thuần không tự là causal effect**.

**Đối với quyết định nhỏ, khả năng đảo ngược cao**, đôi khi triển khai có giám sát và đo trước/sau đúng cách có thể chấp nhận về mặt vận hành, nhưng không nên báo hiệu ứng nhân quả đã được xác nhận nếu thiếu nhận dạng.

## 13. Thực hành Python: tái dựng phát hiện và phạm vi vấn đề

Phần mã sử dụng **Python 3, pandas, NumPy và Matplotlib**, không cần dữ liệu hay file đầu vào. Chạy theo thứ tự trong cùng một Python session. **Các số liệu là fixture**, không phải phân tích hoạt động thật; bài không thực thi Python trong quy trình soạn.

### 13.1. Dựng bảng cohort × device

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

df = pd.DataFrame([
    ("P0", "Mobile", 6000, 2400),
    ("P0", "Desktop", 4000, 1600),
    ("P1", "Mobile", 6000, 1980),
    ("P1", "Desktop", 4000, 1620),
], columns=[
    "period", "device", "eligible", "activated"
])

assert len(df) == 4
assert not df.duplicated(["period", "device"]).any()
assert df[["period", "device", "eligible", "activated"]].notna().all().all()
assert df["eligible"].gt(0).all()
assert df["activated"].ge(0).all()
assert df["activated"].le(df["eligible"]).all()

df["activation_rate"] = df["activated"] / df["eligible"]
period_totals = (
    df.groupby("period")[["eligible", "activated"]]
    .sum().sort_index()
)
period_totals["rate"] = (
    period_totals["activated"] / period_totals["eligible"]
)

assert period_totals.loc["P0", "eligible"] == 10000
assert period_totals.loc["P1", "eligible"] == 10000
assert period_totals.loc["P0", "activated"] == 4000
assert period_totals.loc["P1", "activated"] == 3600
assert np.isclose(period_totals.loc["P0", "rate"], 0.40)
assert np.isclose(period_totals.loc["P1", "rate"], 0.36)
print(df.to_string(index=False))
print(period_totals.to_string())
~~~

### 13.2. So rate, numerator, denominator cùng một lần

~~~python
r0 = float(period_totals.loc["P0", "rate"])
r1 = float(period_totals.loc["P1", "rate"])
delta_rate_pp = 100 * (r1 - r0)
relative_rate_change_pct = 100 * (r1-r0)/r0
delta_activated = int(
    period_totals.loc["P1", "activated"] -
    period_totals.loc["P0", "activated"]
)

assert np.isclose(delta_rate_pp, -4.0)
assert np.isclose(relative_rate_change_pct, -10.0)
assert delta_activated == -400
print({
    "activation_P0": r0,
    "activation_P1": r1,
    "change_pp": delta_rate_pp,
    "relative_change_pct": relative_rate_change_pct,
    "delta_activated_users": delta_activated,
})
~~~

**Không phải mọi báo cáo “activation drop” đều dùng cùng target.** Một nơi có thể đếm “hoàn thành onboarding” ngay trong ngày, một nơi đếm “booking đầu tiên trong 7 ngày”. Nếu định nghĩa thay đổi, các bảng đều cộng khớp nhưng câu chuyện kinh doanh sai.

### 13.3. Group contribution và điều kiện partition

~~~python
wide = df.pivot(
    index="device", columns="period",
    values=["eligible", "activated"]
)
wide = wide.sort_index()
device = pd.DataFrame({
    "device": wide.index,
    "E0": wide[("eligible", "P0")].to_numpy(),
    "E1": wide[("eligible", "P1")].to_numpy(),
    "A0": wide[("activated", "P0")].to_numpy(),
    "A1": wide[("activated", "P1")].to_numpy(),
})
device["w0"] = device["E0"] / device["E0"].sum()
device["w1"] = device["E1"] / device["E1"].sum()
device["r0"] = device["A0"] / device["E0"]
device["r1"] = device["A1"] / device["E1"]
device["delta_activated"] = device["A1"] - device["A0"]
device["rate_contribution_pp"] = 100 * (
    device["w1"]*device["r1"] -
    device["w0"]*device["r0"]
)

mobile = device.set_index("device").loc["Mobile"]
desktop = device.set_index("device").loc["Desktop"]
assert mobile["delta_activated"] == -420
assert desktop["delta_activated"] == 20
assert np.isclose(
    mobile["rate_contribution_pp"], -4.2
)
assert np.isclose(
    desktop["rate_contribution_pp"], 0.2
)
assert device["delta_activated"].sum() == -400
assert np.isclose(
    device["rate_contribution_pp"].sum(), -4
)
assert np.allclose(device["w0"], device["w1"])

print(device.round(4).to_string(index=False))
~~~

Trong fixture shares không đổi, nên biến động aggregate rate đơn thuần là **within-device effect**. Nếu shares thay đổi, cần phân rã mix/within đúng, không tự lấy \(\Delta r_{\mathrm{mobile}}\times60\%\) nếu mẫu số và weights khác kỳ.

## 14. Thực hành Python: mô hình hóa options, net và hòa vốn

### 14.1. Khai báo lựa chọn bằng dữ liệu, không cài số rải rác

~~~python
WEEKS_AFTER_LAUNCH = 4
MOBILE_PER_WEEK = 6000
OPTED_IN_PER_WEEK = 3000
VALUE_PER_INCREMENTAL_ACTIVATION_VND = 120_000

option_specs = pd.DataFrame([
    # name, eligible per week, central uplift pp,
    # build cost, operating cost, days to effective
    ("A", 6000, 2.0, 12_000_000, 4_000_000, 7),
    ("B", 6000, 1.5, 15_000_000, 3_000_000, 14),
    ("C", 3000, 2.0,  3_000_000, 3_000_000, 3),
    ("D",    0, 0.0,          0,         0, 0),
], columns=[
    "option", "eligible_per_week", "uplift_pp",
    "build_cost_vnd", "operating_cost_vnd",
    "lead_days"
])

option_specs["eligible_4_cohorts"] = (
    option_specs["eligible_per_week"] *
    WEEKS_AFTER_LAUNCH
)
option_specs["uplift_rate"] = (
    option_specs["uplift_pp"] / 100
)
option_specs["extra_activations"] = (
    option_specs["eligible_4_cohorts"] *
    option_specs["uplift_rate"]
)
option_specs["total_cost_vnd"] = (
    option_specs["build_cost_vnd"] +
    option_specs["operating_cost_vnd"]
)
option_specs["gross_vnd"] = (
    option_specs["extra_activations"] *
    VALUE_PER_INCREMENTAL_ACTIVATION_VND
)
option_specs["net_vnd"] = (
    option_specs["gross_vnd"] -
    option_specs["total_cost_vnd"]
)

assert option_specs["option"].is_unique
assert option_specs["eligible_per_week"].ge(0).all()
assert option_specs["uplift_rate"].ge(0).all()
assert option_specs["total_cost_vnd"].ge(0).all()
print(option_specs.round(4).to_string(index=False))
~~~

### 14.2. Kiểm tra chéo từng phương án

~~~python
op = option_specs.set_index("option")

assert op.loc["A", "eligible_4_cohorts"] == 24000
assert op.loc["B", "eligible_4_cohorts"] == 24000
assert op.loc["C", "eligible_4_cohorts"] == 12000
assert op.loc["D", "eligible_4_cohorts"] == 0
assert np.allclose(
    op.loc[["A", "B", "C", "D"], "extra_activations"],
    [480, 360, 240, 0]
)
assert np.allclose(
    op.loc[["A", "B", "C", "D"], "gross_vnd"]/1e6,
    [57.6, 43.2, 28.8, 0]
)
assert np.allclose(
    op.loc[["A", "B", "C", "D"], "total_cost_vnd"]/1e6,
    [16, 18, 6, 0]
)
assert np.allclose(
    op.loc[["A", "B", "C", "D"], "net_vnd"]/1e6,
    [41.6, 25.2, 22.8, 0]
)
assert np.allclose(
    op["net_vnd"]+op["total_cost_vnd"],
    op["gross_vnd"]
)
print("Central-case arithmetic: PASS")
~~~

### 14.3. Break-even và cách xử lý denominator khác nhau

~~~python
break_even = option_specs.copy()
break_even["break_even_extra_activations"] = np.where(
    break_even["total_cost_vnd"].gt(0),
    break_even["total_cost_vnd"] /
    VALUE_PER_INCREMENTAL_ACTIVATION_VND,
    0.0
)
break_even["break_even_uplift_pp"] = np.where(
    break_even["eligible_4_cohorts"].gt(0),
    100 * break_even["break_even_extra_activations"] /
    break_even["eligible_4_cohorts"].replace(0, np.nan),
    0.0
)
be = break_even.set_index("option")
assert np.isclose(
    be.loc["A", "break_even_uplift_pp"], 5/9
)
assert np.isclose(
    be.loc["B", "break_even_uplift_pp"], 0.625
)
assert np.isclose(
    be.loc["C", "break_even_uplift_pp"], 5/12
)
assert np.isclose(
    be.loc["D", "break_even_uplift_pp"], 0.0
)
print(break_even[[
    "option", "break_even_extra_activations",
    "break_even_uplift_pp"
]].round(5).to_string(index=False))
~~~

**Không đổi C thành 24.000 trong bảng break-even**: C chỉ gửi cho 12.000 eligible opted-in users. Trên dữ liệu thật phải lưu **đối tượng eligible** và **đơn vị uplift** cạnh mỗi phương án, nếu không bảng xếp hạng sẽ so các mẫu số khác nhau mà không biết.

### 14.4. Tỷ lệ nền tảng theo phương án

~~~python
TOTAL_ELIGIBLE_PER_WEEK = 10000
MOBILE_ELIGIBLE_PER_WEEK = 6000
CURRENT_TOTAL_ACTIVATED_PER_WEEK = 3600

platform = option_specs[["option", "extra_activations"]].copy()
platform["incremental_per_week"] = (
    platform["extra_activations"] /
    WEEKS_AFTER_LAUNCH
)
platform["new_platform_rate"] = (
    CURRENT_TOTAL_ACTIVATED_PER_WEEK +
    platform["incremental_per_week"]
) / TOTAL_ELIGIBLE_PER_WEEK
platform["new_mobile_rate"] = (
    .33 * MOBILE_ELIGIBLE_PER_WEEK +
    platform["incremental_per_week"]
) / MOBILE_ELIGIBLE_PER_WEEK

platform = platform.set_index("option")
assert np.allclose(
    platform.loc[["A","B","C","D"], "new_platform_rate"],
    [.372, .369, .366, .36]
)
assert np.allclose(
    platform.loc[["A","B","C","D"], "new_mobile_rate"],
    [.35, .345, .34, .33]
)
print(platform.round(4).to_string())
~~~

Đây là **đơn vị dự báo công suất/KPI aggregate** của mô hình giả định, không phải một forecast đã được kiểm định. Nếu C opt-in subset có propensity khác, chính xác hơn phải đo trực tiếp \(+60\) activated/week từ incremental effect giả định, **không suy baseline 33% của riêng subset** khi chưa biết.

## 15. Thực hành Python: scenarios, expected value và sensitivity

### 15.1. Một bảng long theo phương án × kịch bản

~~~python
uplifts_pp = {
    "A": {"Low": 0.5, "Central": 2.0, "High": 3.0},
    "B": {"Low": 0.0, "Central": 1.5, "High": 2.5},
    "C": {"Low": 0.0, "Central": 2.0, "High": 4.0},
    "D": {"Low": 0.0, "Central": 0.0, "High": 0.0},
}
probabilities = {
    "Low": 0.25,
    "Central": 0.50,
    "High": 0.25,
}
assert np.isclose(sum(probabilities.values()), 1.0)

scenario_rows = []
for opt_name, mapping in uplifts_pp.items():
    spec = op.loc[opt_name]
    for scen_name, uplift_pp in mapping.items():
        extra = (
            spec["eligible_4_cohorts"] *
            uplift_pp / 100
        )
        gross = extra * VALUE_PER_INCREMENTAL_ACTIVATION_VND
        net = gross - spec["total_cost_vnd"]
        scenario_rows.append({
            "option": opt_name,
            "scenario": scen_name,
            "probability_assumed": probabilities[scen_name],
            "uplift_pp": uplift_pp,
            "extra_activations": extra,
            "net_million_vnd": net / 1_000_000,
        })

scenarios = pd.DataFrame(scenario_rows)
assert len(scenarios) == 12
assert not scenarios.duplicated(["option", "scenario"]).any()
assert scenarios.groupby("option")[
    "probability_assumed"
].sum().pipe(lambda x: np.allclose(x.to_numpy(), 1.0))
print(scenarios.round(4).to_string(index=False))
~~~

### 15.2. Pivot kịch bản và assert từng ô

~~~python
scenario_matrix = scenarios.pivot(
    index="option",
    columns="scenario",
    values="net_million_vnd"
).loc[["A", "B", "C", "D"], ["Low", "Central", "High"]]

expected_matrix = np.array([
    [-1.6, 41.6, 70.4],
    [-18.0, 25.2, 54.0],
    [-6.0, 22.8, 51.6],
    [0.0, 0.0, 0.0],
])
assert np.allclose(
    scenario_matrix.to_numpy(), expected_matrix
)
print(scenario_matrix.round(2).to_string())
~~~

### 15.3. Expected value chỉ có nghĩa với probabilities được công khai

~~~python
ev = (
    scenarios.assign(
        contribution=lambda x: (
            x["probability_assumed"] *
            x["net_million_vnd"]
        )
    )
    .groupby("option")["contribution"]
    .sum()
    .reindex(["A", "B", "C", "D"])
)
assert np.allclose(
    ev.to_numpy(), [38.0, 21.6, 22.8, 0.0]
)
print("Subjective scenario EV (million VND):")
print(ev.round(2).to_string())

best_under_assumptions = str(ev.idxmax())
assert best_under_assumptions == "A"
print("Best EV under these assumptions:", best_under_assumptions)
~~~

Nếu Finance không chấp nhận xác suất chủ quan 25/50/25, **đừng báo EV=38 triệu như kết quả khách quan**; thay bằng bảng low/central/high và ngưỡng hòa vốn. Khi có bằng chứng mới, update cả probabilities và effect size, không chỉ chọn lại phương án theo trực giác.

### 15.4. Sensitivity theo marginal value và exposure

~~~python
value_candidates = [80_000, 120_000, 160_000]
mobile_counts = [19_200, 24_000]

sensitivity_rows = []
for n in mobile_counts:
    for unit_value in value_candidates:
        net = n*0.02*unit_value - 16_000_000
        sensitivity_rows.append({
            "eligible_mobile": n,
            "vnd_per_incremental_activation": unit_value,
            "A_net_million_vnd": net/1e6,
        })
sensitivity = pd.DataFrame(sensitivity_rows)

assert np.isclose(
    sensitivity.loc[
        (sensitivity["eligible_mobile"] == 24000) &
        (sensitivity[
            "vnd_per_incremental_activation"
        ] == 80000),
        "A_net_million_vnd"
    ].iloc[0], 22.4
)
assert np.isclose(
    sensitivity.loc[
        (sensitivity["eligible_mobile"] == 19200) &
        (sensitivity[
            "vnd_per_incremental_activation"
        ] == 120000),
        "A_net_million_vnd"
    ].iloc[0], 30.08
)
print(sensitivity.to_string(index=False))
~~~

**Đừng chỉ báo một chiều sensitivity**: cùng một lúc exposure, uplift, per-activation value và costs có thể dịch chuyển. Trong mô hình cuối, những đại lượng này phải có **giả định phân phối/miền giá trị và nguồn xác thực**.

### 15.5. Biểu đồ net theo phương án, kịch bản

~~~python
ax = scenario_matrix.plot(
    kind="bar",
    figsize=(9, 5),
    rot=0
)
ax.axhline(0, linestyle="--")
ax.set_ylabel("Net incremental value (triệu VND)")
ax.set_xlabel("Phương án")
ax.set_title("Scenarios giả định; không phải CI đã đo")
ax.legend(title="Kịch bản")
ax.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.show()
~~~

Nếu dùng chart này trong memo, ghi **cùng bốn cohort sau launch**, giá trị **30 ngày sau activation**, chi phí đánh giá đã gồm build+ops, **đối tượng C chỉ 12.000** người và uplift chưa được kiểm chứng bằng thử nghiệm.

## 16. Thực hành Python: minh họa ITT và khoảng bất định

### 16.1. Thiết kế 50/50 với 24.000 mobile users

~~~python
experiment = pd.DataFrame({
    "arm": ["Control", "Treatment"],
    "assigned_eligible_users": [12_000, 12_000],
    "activated_within_7d": [3_960, 4_200],
})
experiment["activation_rate"] = (
    experiment["activated_within_7d"] /
    experiment["assigned_eligible_users"]
)

assert experiment["assigned_eligible_users"].sum() == 24000
assert experiment["assigned_eligible_users"].nunique() == 1
assert experiment["activated_within_7d"].le(
    experiment["assigned_eligible_users"]
).all()
assert np.allclose(
    experiment["activation_rate"].to_numpy(),
    [.33, .35]
)

control = experiment.set_index("arm").loc["Control"]
treatment = experiment.set_index("arm").loc["Treatment"]
itt_uplift = (
    treatment["activation_rate"] -
    control["activation_rate"]
)
expected_incremental_test_activations = (
    treatment["assigned_eligible_users"] * itt_uplift
)
assert np.isclose(itt_uplift, 0.02)
assert np.isclose(
    expected_incremental_test_activations, 240
)
print(experiment.to_string(index=False))
~~~

Các con số **3.960/4.200 là kết quả dựng sẵn**, không phải evidence thật. Trong nghiên cứu thực, cần thiết kế trước **power/sample size** theo target effect, randomization, base rate, traffic và độ trễ theo dõi; không chọn các counts sau khi biết mong muốn để bảo đảm significance.

### 16.2. Chênh lệch tỷ lệ và Wald CI minh họa

~~~python
n0 = int(control["assigned_eligible_users"])
n1 = int(treatment["assigned_eligible_users"])
p0 = float(control["activation_rate"])
p1 = float(treatment["activation_rate"])

se_diff = np.sqrt(
    p0*(1-p0)/n0 + p1*(1-p1)/n1
)
ci_low = (p1-p0) - 1.96*se_diff
ci_high = (p1-p0) + 1.96*se_diff

assert np.isclose(se_diff, 0.00611, atol=1e-5)
assert 0.007 < ci_low < 0.009
assert 0.031 < ci_high < 0.033
print({
    "illustrative_ITT_uplift_pp": 100*itt_uplift,
    "illustrative_SE_pp": 100*se_diff,
    "illustrative_Wald_CI95_pp": (100*ci_low, 100*ci_high),
})
~~~

**Lưu ý suy luận:** Wald interval này chỉ là approximation dưới assumptions hai groups Bernoulli độc lập và randomization phù hợp. Với outcome correlation, batch assignment, missingness, multiple looks hoặc severe imbalance, phương pháp CI phải điều chỉnh. Đây **không phải** business case đã được chứng minh.

### 16.3. Kiểm tra quyết định có điều kiện

~~~python
economic_break_even_pp = float(
    be.loc["A", "break_even_uplift_pp"]
)
illustrative_lower_pp = 100*ci_low

print({
    "economic_break_even_full_rollout_pp":
        economic_break_even_pp,
    "illustrative_lower_ITT_CI_pp":
        illustrative_lower_pp,
    "lower_above_economic_threshold":
        bool(illustrative_lower_pp >
             economic_break_even_pp),
    "decision_status": (
        "CONDITIONAL_REVIEW_NOT_AUTOMATIC_LAUNCH"
    ),
})
~~~

**Không dùng boolean trên như nút tự động bật 100% rollout.** Mô hình v, cost, trial/rollout population, maturity và guardrails vẫn cần phê duyệt. Nếu thử nghiệm 50/50, chỉ có 12.000 users thực sự nhận treatment trong bốn cohort đó; exposure và economics khác full rollout forecast.

## 17. Thực hành Python: ưu tiên theo feasible set

### 17.1. Budget và deadline là hard constraints

~~~python
MAX_BUDGET = 20_000_000
DEADLINE_DAYS = 5

candidate_policy = option_specs[[
    "option", "total_cost_vnd",
    "lead_days", "net_vnd"
]].copy()
candidate_policy["within_budget"] = (
    candidate_policy["total_cost_vnd"] <= MAX_BUDGET
)
candidate_policy["within_deadline"] = (
    candidate_policy["lead_days"] <= DEADLINE_DAYS
)
candidate_policy["numeric_feasible"] = (
    candidate_policy["within_budget"] &
    candidate_policy["within_deadline"]
)

assert candidate_policy.loc[
    candidate_policy["option"].eq("A"),
    "numeric_feasible"
].iloc[0] == False
assert candidate_policy.loc[
    candidate_policy["option"].eq("B"),
    "numeric_feasible"
].iloc[0] == False
assert candidate_policy.loc[
    candidate_policy["option"].eq("C"),
    "numeric_feasible"
].iloc[0] == True
assert candidate_policy.loc[
    candidate_policy["option"].eq("D"),
    "numeric_feasible"
].iloc[0] == True
print(candidate_policy.to_string(index=False))
~~~

**numeric_feasible không đồng nghĩa “được phép triển khai”.** Ví dụ C còn cần compliance consent, approved messaging templates, đủ opt-in users, budget tính đủ chi phí, và safety guardrails; nếu thiếu, C bị **veto** dù vượt qua deadline/budget.

### 17.2. Cách biểu diễn kết luận có điều kiện

~~~python
decision_log = pd.DataFrame([
    {
        "gate": "Data quality",
        "status": "NOT_VERIFIED",
        "owner": "Data Engineering / Analytics",
        "next_evidence": "Activation event and 7d maturity audit",
    },
    {
        "gate": "Mechanism",
        "status": "HYPOTHESIS_ONLY",
        "owner": "Product / Engineering",
        "next_evidence": "Mobile funnel and retry logs",
    },
    {
        "gate": "Economics",
        "status": "SCENARIO_ONLY",
        "owner": "Finance",
        "next_evidence": "Marginal contribution and actual cost",
    },
    {
        "gate": "Consent for C",
        "status": "NOT_VERIFIED",
        "owner": "Privacy / CRM",
        "next_evidence": "Opt-in eligibility and compliance review",
    },
    {
        "gate": "Rollout",
        "status": "NOT_APPROVED",
        "owner": "Product",
        "next_evidence": "Test protocol and guardrail approvals",
    },
])
assert len(decision_log) == 5
assert decision_log["gate"].is_unique
assert "APPROVED" not in decision_log["status"].tolist()
print(decision_log.to_string(index=False))
~~~

Một kết luận đúng với bảng hiện tại có dạng: **“A đáng ưu tiên kiểm chứng ở horizon dài hơn theo net/EV kịch bản; nếu cần bật trong 5 ngày, C có thể xem xét khi điều kiện consent và nguồn dữ liệu đạt; chưa có phương án nào được phê duyệt triển khai chỉ dựa trên phép tính giả định.”**

## 18. Thực hành base R: kết quả quan sát và phân rã device

Phần này dùng **base R** (không cần package ngoài) và **độc lập hoàn toàn với các biến Python ở trên**. Chạy các khối R theo thứ tự trong cùng một R session. Không dùng dữ liệu thật hay file khác.

### 18.1. Xây dữ liệu và kiểm tra cohort

~~~r
df <- data.frame(
  period = c("P0","P0","P1","P1"),
  device = c("Mobile","Desktop","Mobile","Desktop"),
  eligible = c(6000,4000,6000,4000),
  activated = c(2400,1600,1980,1620),
  stringsAsFactors = FALSE
)
df$rate <- df$activated/df$eligible

stopifnot(
  nrow(df) == 4L,
  !anyDuplicated(paste(df$period,df$device)),
  !anyNA(df),
  all(df$eligible > 0),
  all(df$activated >= 0),
  all(df$activated <= df$eligible)
)

totals <- aggregate(
  cbind(eligible,activated) ~ period,
  data=df,
  FUN=sum
)
totals <- totals[order(totals$period), ]
totals$rate <- totals$activated/totals$eligible

stopifnot(
  all(totals$eligible == c(10000,10000)),
  all(totals$activated == c(4000,3600)),
  all(abs(totals$rate-c(.40,.36))<1e-12)
)
print(df)
print(totals)
~~~

### 18.2. Delta pp, relative change và group contributions

~~~r
old <- df[df$period=="P0", ]
new <- df[df$period=="P1", ]
old <- old[order(old$device), ]
new <- new[order(new$device), ]
rownames(old) <- NULL
rownames(new) <- NULL
stopifnot(identical(old$device,new$device))

contrib <- data.frame(
  device = old$device,
  E0=old$eligible,
  E1=new$eligible,
  A0=old$activated,
  A1=new$activated,
  stringsAsFactors=FALSE
)
contrib$w0 <- contrib$E0/sum(contrib$E0)
contrib$w1 <- contrib$E1/sum(contrib$E1)
contrib$r0 <- contrib$A0/contrib$E0
contrib$r1 <- contrib$A1/contrib$E1
contrib$delta_activated <- contrib$A1-contrib$A0
contrib$rate_contribution_pp <- (
  100*(contrib$w1*contrib$r1 -
         contrib$w0*contrib$r0)
)

r0 <- totals$rate[totals$period=="P0"]
r1 <- totals$rate[totals$period=="P1"]
delta_rate_pp <- 100*(r1-r0)
relative_change_pct <- 100*(r1-r0)/r0

stopifnot(
  abs(delta_rate_pp-(-4))<1e-12,
  abs(relative_change_pct-(-10))<1e-12,
  sum(contrib$delta_activated)== -400,
  all(contrib$w0==contrib$w1),
  abs(sum(contrib$rate_contribution_pp)-(-4))<1e-12,
  contrib$delta_activated[
    contrib$device=="Mobile"
  ]== -420,
  contrib$delta_activated[
    contrib$device=="Desktop"
  ]== 20
)
print(contrib)
~~~

Nếu đầu vào production có **users lặp lại giữa các cohorts**, activation của một user có thể được đếm nhiều lần khi quy trình không định nghĩa đúng grain. Phải khóa eligibility và unique signup IDs, không coi việc SUM ra 10.000 là bằng chứng không duplicate.

## 19. Thực hành base R: business case và ba kịch bản

### 19.1. Cùng bốn phương án và chi phí

~~~r
WEEKS_AFTER_LAUNCH <- 4L
VALUE_VND <- 120000

options <- data.frame(
  option=c("A","B","C","D"),
  eligible_per_week=c(6000,6000,3000,0),
  central_uplift_pp=c(2.0,1.5,2.0,0.0),
  build_cost_vnd=c(12000000,15000000,3000000,0),
  operating_cost_vnd=c(4000000,3000000,3000000,0),
  lead_days=c(7,14,3,0),
  stringsAsFactors=FALSE
)
options$N <- options$eligible_per_week*WEEKS_AFTER_LAUNCH
options$central_extra <- (
  options$N*options$central_uplift_pp/100
)
options$cost_vnd <- (
  options$build_cost_vnd+options$operating_cost_vnd
)
options$gross_vnd <- options$central_extra*VALUE_VND
options$net_vnd <- options$gross_vnd-options$cost_vnd

stopifnot(
  !anyDuplicated(options$option),
  all(options$N==c(24000,24000,12000,0)),
  all(abs(options$central_extra-
          c(480,360,240,0))<1e-12),
  all(abs(options$gross_vnd-
        c(57600000,43200000,28800000,0))<1e-6),
  all(options$cost_vnd==
        c(16000000,18000000,6000000,0)),
  all(abs(options$net_vnd-
        c(41600000,25200000,22800000,0))<1e-6)
)
print(options)
~~~

### 19.2. Hòa vốn với đúng denominator của mỗi phương án

~~~r
options$break_even_activated <- (
  options$cost_vnd/VALUE_VND
)
options$break_even_pp <- ifelse(
  options$N>0,
  100*options$break_even_activated /
    ifelse(options$N>0, options$N, 1),
  0
)
stopifnot(
  abs(options$break_even_pp[1]-5/9)<1e-12,
  abs(options$break_even_pp[2]-0.625)<1e-12,
  abs(options$break_even_pp[3]-5/12)<1e-12,
  options$break_even_pp[4]==0
)
print(options[,c(
  "option","break_even_activated","break_even_pp"
)])
~~~

**Điều kiện consent của C** cũng cần xác minh: N=12.000 là số opted-in dự kiến; không được giả định một người chưa đồng ý nhận tin có thể tham gia chỉ để tăng N và làm đẹp business case.

### 19.3. Scenario table, net và EV

~~~r
scenarios <- data.frame(
  option=rep(c("A","B","C","D"), each=3),
  scenario=rep(c("Low","Central","High"), times=4),
  uplift_pp=c(
    .5,2,3,   0,1.5,2.5,   0,2,4,   0,0,0
  ),
  probability=rep(c(.25,.50,.25),times=4),
  stringsAsFactors=FALSE
)

scenarios$N <- options$N[
  match(scenarios$option, options$option)
]
scenarios$cost_vnd <- options$cost_vnd[
  match(scenarios$option, options$option)
]
scenarios$extra <- (
  scenarios$N * scenarios$uplift_pp/100
)
scenarios$net_million_vnd <- (
  scenarios$extra*VALUE_VND -
    scenarios$cost_vnd
)/1e6
scenarios$weighted_net <- (
  scenarios$net_million_vnd *
  scenarios$probability
)

stopifnot(
  nrow(scenarios)==12L,
  all(abs(scenarios$net_million_vnd -
          c(-1.6,41.6,70.4,
            -18,25.2,54,
            -6,22.8,51.6,
            0,0,0))<1e-12)
)
ev <- aggregate(
  weighted_net ~ option,
  data=scenarios, FUN=sum
)
ev <- ev[order(ev$option), ]
stopifnot(
  all(abs(ev$weighted_net-
          c(38.0,21.6,22.8,0))<1e-12)
)
print(scenarios)
print(ev)
~~~

R cho cùng kết quả Python: **A highest subjective EV** nếu xác suất và hiệu quả được đặt như trong ví dụ. Không được viện dẫn những xác suất đó như tỷ lệ thành công lịch sử đã được đo.

### 19.4. Đánh đổi deadline và ngân sách

~~~r
deadline_days <- 5
max_budget_vnd <- 20000000

options$within_deadline <- (
  options$lead_days<=deadline_days
)
options$within_budget <- (
  options$cost_vnd<=max_budget_vnd
)
options$numeric_feasible <- (
  options$within_deadline &
  options$within_budget
)

stopifnot(
  all(options$numeric_feasible ==
        c(FALSE,FALSE,TRUE,TRUE))
)
print(options[,c(
  "option","net_vnd","lead_days","cost_vnd",
  "numeric_feasible"
)])
~~~

**Không đưa một boolean feasibility làm phê duyệt hành động**. Luật, quyền riêng tư, ngân sách thật, app release dependencies và quyết định của owner là những tiêu chí chưa được xác minh trong fixture.

## 20. Thực hành base R: ví dụ test ITT, không nhầm với rollout

### 20.1. So sánh hai arms giả định

~~~r
trial <- data.frame(
  arm=c("Control","Treatment"),
  assigned_eligible=c(12000,12000),
  activated_7d=c(3960,4200),
  stringsAsFactors=FALSE
)
trial$rate <- trial$activated_7d /
  trial$assigned_eligible

p0 <- trial$rate[trial$arm=="Control"]
p1 <- trial$rate[trial$arm=="Treatment"]
n0 <- trial$assigned_eligible[
  trial$arm=="Control"
]
n1 <- trial$assigned_eligible[
  trial$arm=="Treatment"
]

itt <- p1-p0
se <- sqrt(
  p0*(1-p0)/n0+p1*(1-p1)/n1
)
ci <- c(
  lower=itt-1.96*se,
  upper=itt+1.96*se
)

stopifnot(
  sum(trial$assigned_eligible)==24000,
  abs(itt-0.02)<1e-12,
  abs(se-0.00611)<1e-5,
  ci[["lower"]]>0.007 &&
    ci[["lower"]]<0.009,
  ci[["upper"]]>0.031 &&
    ci[["upper"]]<0.033,
  abs(n1*itt-240)<1e-9
)
print(trial)
print(c(itt_uplift_pp=100*itt,
        se_pp=100*se,
        ci_lower_pp=100*ci["lower"],
        ci_upper_pp=100*ci["upper"]))
~~~

Đây là **sample giả định đã thiết kế sẵn**, không phải actual experiment result. Nếu 12.000 người mỗi arm theo mẫu độc lập, Wald CI là minh họa. Nếu assignment theo cửa hàng hoặc có cross-user dependence, phải chọn đúng **randomization unit, covariance/inference**.

### 20.2. Bảng memo tự sinh nhưng chưa được phê duyệt

~~~r
decision_memo <- data.frame(
  item=c(
    "Observation",
    "Localization",
    "Conditional best central net",
    "Conditional best scenario EV",
    "Mandatory prerequisite",
    "Rollout status"
  ),
  value=c(
    "Activation 40% to 36%; -4 pp",
    "Mobile -420; Desktop +20 activated users",
    "A: +41.6m VND, unvalidated assumption",
    "A: +38.0m VND, subjective probabilities",
    "Data and mechanism audit, then safe test",
    "NOT APPROVED"
  ),
  stringsAsFactors=FALSE
)
stopifnot(
  nrow(decision_memo)==6L,
  decision_memo$value[6]=="NOT APPROVED"
)
print(decision_memo)
~~~

**Yêu cầu tài liệu cuối:** Báo cáo nên có **một khuyến nghị được điều kiện hóa rõ**, không một tuyên bố “A là phương án chắc chắn có lợi nhất”. Tiến tới quyết định thật cần cost proof, effect proof, operational feasibility và risk owners.

## 21. Mẫu decision memo một trang

### 21.1. Cấu trúc thuyết phục mà không thổi phồng kết quả

| Mục trong memo | Cần có |
| --- | --- |
| **Decision required** | Chọn một ưu tiên đầu tiên? Có cần audit/trial trước rollout? Deadline? |
| **Owner/approval** | Product owner; người chịu trách nhiệm tài chính, an toàn và vận hành |
| **Situation** | Activation 40→36%; 4 pp; mobile −420/desktop +20; cohort maturity |
| **Why now** | Tác động KPI, cửa sổ quyết định, hệ quả nếu chậm, urgency thực |
| **Evidence quality** | Observational decomposition; chưa xác định causal effect |
| **Options** | A mobile flow, B onboarding, C opt-in reminder, D no change; audit Q |
| **Incremental economics** | Nhóm eligible, uplift assumptions, v, cost, net, break-even |
| **Uncertainty** | Low/central/high, subjective probabilities, downside, sensitivity |
| **Feasibility** | Lead time, team capacity, budget, privacy, rollback, system dependencies |
| **Recommendation** | Ưu tiên điều tra/kiểm chứng A, không phê duyệt full launch ngay |
| **Decision gate** | Data audit → safe test → effect/CI/economics/guardrails → rollout |
| **Measurement** | ITT 7-day activation, payment failure, quality, 30-day contribution |
| **Ask** | Ai ký quyết định gì, cần dữ liệu nào, mốc review |

Không bắt buộc mọi dòng phải có một con số. **“Chưa xác định” là thông tin có giá trị** khi đính kèm nguyên nhân thiếu bằng chứng, người chịu trách nhiệm và hành động để giải quyết.

### 21.2. Memo hoàn chỉnh cho fixture

**Tiêu đề:** Đề xuất xác minh và thử nghiệm nhằm khôi phục kích hoạt trên mobile.

**Người quyết định:** Product owner phối hợp Engineering/Growth, Finance và Data Analytics; các quyền veto an toàn và consent ở các đội có trách nhiệm. **Tình trạng:** *Chưa phê duyệt triển khai diện rộng.*

**Phát hiện:** Trong hai kỳ giả định có cùng 10.000 eligible signups và đủ theo dõi 7 ngày, 7-day activation rate giảm **40%→36% (−4 pp)**, số người kích hoạt giảm **400**. Mobile giảm **420** trong khi Desktop tăng **20**. Việc biến động tập trung ở mobile là **định vị mô tả**, chưa đủ chỉ ra một lỗi trải nghiệm làm nguyên nhân.

**Phương án:** A sửa luồng xác thực/booking mobile; B onboarding hướng dẫn; C nhắc nhở tới người có consent; D giữ nguyên và monitor. Phương án Q kiểm tra instrumentation/attribution/data maturity trước can thiệp. Bốn phương án can thiệp/không can thiệp được xem là **lựa chọn ưu tiên đầu tiên**, không cộng uplift khi chưa có interaction evidence.

**Tính kinh tế kịch bản:** Với bốn cohort tuần **sau khi có hiệu lực**, 24.000 eligible mobile users cho A/B, 12.000 opted-in cho C, \(v=120.000\) VND/conversion gia tăng và uplift trung tâm chưa xác thực, A/B/C có net **+41,6 / +25,2 / +22,8 triệu VND**, D=0. Low-case net tương ứng **−1,6/−18/−6 triệu**. Break-even uplift của A **0,556 pp**, B **0,625 pp** và C **0,417 pp trên opted-in**. Đây là **scenario model**, không phải forecast được hiệu chỉnh hay doanh thu chắc chắn.

**Khuyến nghị có điều kiện:** Ưu tiên **kiểm tra dữ liệu và xác minh cơ chế mobile**. Nếu có bằng chứng rõ về ma sát không nguy hiểm có thể cải thiện an toàn, chuẩn bị **thử nghiệm ngẫu nhiên theo người dùng**, đo activation ITT sau khi chín 7 ngày, payment/quality guardrails và contribution sau 30 ngày. Chỉ rollout khi cả evidence, finance, privacy và kỹ thuật đạt các tiêu chí đã chốt. Nếu phải bật một thay đổi trong **5 ngày**, A/B không đáp ứng lead time giả định; có thể cân nhắc C **chỉ khi** quyền nhận thông báo, technical readiness và guardrails hợp lệ, hoặc chọn Q/D.

**Quyết định cần xin:** Phê duyệt owner để audit và xây protocol kiểm chứng; **chưa xin phê duyệt 100% rollout hoặc chuyển ngân sách chỉ dựa vào 2 pp uplift giả định**. Mốc review được đặt theo thời gian đủ cho audit, trial exposure, 7-day maturation và economic outcomes. Ghi rõ chi phí audit và opportunity cost trước khi Finance duyệt business case thật.

### 21.3. Đổi phiên bản memo khi có bằng chứng mới

Mỗi decision memo cần có:

- **Memo version, analysis owner, reviewed_at, decision_at**.
- **Metric version, eligibility, 7-day activation event**, và data maturity watermark.
- **Data scope**: cohort P0/P1; thị trường, device, app version, acquisition, excluded users.
- **Source lineage** và quality flags.
- **Intervention version**: old/new flow hoặc message template, consent policy, feature flag.
- **Effect source**: assumed, observational, randomized estimate, quasi-experimental.
- **Decision rule/threshold** và các trường không thể đánh đổi.
- **Decision status**: pending, approved-limited, scaled, stopped, rolled-back.

Không sửa memo phiên bản cũ như thể hiệu quả mới đã được biết tại thời điểm quyết định. Lưu **assumptions and forecast vintages** để học từ các quyết định trước.

## 22. Khung hành động: ai làm gì, khi nào, đo bằng gì?

### 22.1. Chuyển “cần cải thiện mobile” thành công việc có thể giao

| Workstream | Hành động cụ thể | Owner ví dụ | Deliverable / exit criterion |
| --- | --- | --- | --- |
| **Metric audit** | Đối soát unique signup IDs, activation events, 7-day window | Data Engineering | QA table; sai lệch nguồn đã xử lý hoặc documented |
| **Segment audit** | So mobile app versions, acquisition source, age cohort | Product Analytics | Distribution shift report; đủ n ở slices |
| **Incident triage** | Kiểm tra auth retry, app crash, payment errors | Mobile Engineering | Reproduction/bug status; severity |
| **Hypothesis review** | Map funnel drop to actionable design | Product/UX | Can thiệp A/B và alternatives được mô tả |
| **Experiment protocol** | Randomize user IDs, success and guardrails, power | Experimentation | Pre-approved plan; safe stop/rollback |
| **Economics** | Validate v và build/ops costs; check marginal customers | Finance | Incremental unit contribution range |
| **Consent for C** | Check opt-in, frequency cap, message templates | Privacy/CRM | Permission checklist và no-go conditions |
| **Decision gate** | Review result/CI/guardrails/economics | Product owner | Approve limited rollout/hold/stop |
| **Monitoring** | Track activation, payments, refunds, support, retention | Product Analytics/On-call | Weekly decision log và rollback signal |

Một “next step” tốt có **đầu ra có thể chấp nhận hoặc từ chối**, không chỉ “tiếp tục nghiên cứu”. Ví dụ “phân tích user funnel” quá rộng; “đối soát tỷ lệ failed OTP attempts theo app version, acquisition source và cohort maturity” có scope rõ.

### 22.2. Success criteria không được đổi sau khi xem kết quả

Trước thử nghiệm cần chốt:

1. **Primary:** ITT difference of 7-day activation trên randomized eligible mobile users.
2. **Direction/threshold:** improvement đủ ý nghĩa kinh tế trong miền population dự kiến, CI hoặc decision rule được thiết kế phù hợp.
3. **Sample/maturity:** minimum sample, 7-day observation window, ingestion buffer.
4. **Guardrails:** payment failure, refunds, app crash, support contacts, accessibility/security.
5. **Data QA:** no sample-ratio mismatch và không mất activation events giữa arms.
6. **Analysis plan:** chính sách missing outcomes, exclusions, clusters, heterogeneity/segment analysis, multiple testing.
7. **Rollout:** 5%→25%→50%→100% chỉ khi safety/quality đạt; owner được quyền dừng.

**Không chọn metric thay thế sau khi primary không thắng** để tuyên bố dự án thành công. Secondary metrics dùng để giải thích và xây giả thuyết tiếp theo, với lưu ý post-hoc.

### 22.3. Leading indicator, primary outcome và guardrail

Một cải tiến auth có thể làm **OTP retry rate giảm ngay**, nhưng **7-day activation** cần thêm thời gian mới chín; contribution 30-day lâu hơn nữa. Cách báo:

| Chỉ số | Khi nào có thể quan sát? | Vai trò |
| --- | --- | --- |
| OTP error rate | Gần realtime nếu logging ổn | Mechanism/technical health |
| App crash, payment failure | Gần realtime | Hard safety guardrail |
| Booking conversion ngay sau signup | Sau hành trình ngắn | Leading indicator, không thay primary |
| **7-day activation** | Sau 7 ngày + ingestion buffer | Primary business outcome |
| **30-day contribution** | Sau 30 ngày tiếp theo mỗi activation/cohort | Economic validation |
| Retention và cancellations | Theo maturity window riêng | Quality/long-term guardrail |

Không tuyên bố **“trial thành công”** chỉ vì số OTP retries giảm trong vài giờ nếu activation chưa đủ 7 ngày và có lỗi booking phía sau.

## 23. Tài liệu dữ liệu bắt buộc: measurement trước optimism

### 23.1. Metric contract cho activation

| Field | Câu trả lời cần có |
| --- | --- |
| **Eligible signup** | User thật, không fraud/test, định nghĩa một lần đầu |
| **Event time** | Thời điểm đăng ký, booking completion, timezone |
| **Unique user ID** | Stable across sessions/devices; assignment ID |
| **Activation condition** | Ít nhất một qualified first booking trong 7 ngày |
| **Attribution window** | [signup timestamp, signup+7d] theo quy tắc rõ |
| **Maturity** | Chỉ cohort đã đủ 7d + ingestion delay |
| **Device** | Device tại signup, immutable grouping rule |
| **Control/treatment assignment** | Logged at allocation; no per-session redraw |
| **Exclusions** | Predefined, transparent; avoid post-treatment exclusion |
| **Economic attribution** | Contributions from actually incremental activated users |
| **C-consent** | Verifiable active opt-in, send eligibility at action time |

Nguy cơ quan trọng: **dùng status Premium hoặc device ở cuối kỳ để phân nhóm quyết định có thể là hậu nghiệm**, không còn là group baseline đã biết tại enrollment. Ghi đúng thuộc tính tại thời điểm đủ điều kiện.

### 23.2. Tác động của phân khúc và denominator

Một giả định uplift +2 pp trên **mọi mobile users** khác +2 pp trên **người opted-in**. Nếu 12.000 opted-in accounts không đại diện cho 24.000 mobile, hiệu quả C không được ngoại suy từ subset sang toàn mobile chỉ bằng cách nhân đôi rate.

Một user có nhiều signup events vì reset cookies có thể làm denominator tăng giả; một người bị chặn privacy consent không nên coi như eligible C. Nếu không kiểm tra denominator, công thức ROI chính xác chỉ làm **sai số được tính đẹp hơn**.

### 23.3. Tương quan, cluster và mẫu có thể không độc lập

Nếu randomization theo user nhưng người cùng hộ gia đình/nhóm cùng thực hiện booking, có spillover. Nếu rollout theo market/app version, assignment unit khác; SE cần tương thích. **Không mặc định 24.000 observations là 24.000 independent Bernoulli draws** khi có clusters, bot, shared accounts hoặc seasonality.

Nếu P0/P1 là hai kỳ liên tiếp, sự khác biệt rate không tự là causal effect vì cả marketing, lịch ngày, nguồn traffic và product releases có thể đồng thời thay đổi. **Phân rã theo device chỉ định vị biến động**, không thay randomized evidence.

### 23.4. Bảo mật và quyền riêng tư

Để đưa decision support vào vận hành, thường chỉ cần **aggregate eligible counts, activation flags và experiment assignment pseudonymous** với quyền truy cập có kiểm soát. Không lưu tràn lan phone/email, lịch sử booking chi tiết hoặc thông tin thanh toán vào file phân tích chỉ để tính activation rate.

Đối với C:

- Chỉ gửi khi có **consent còn hiệu lực**, đúng phạm vi và tần suất.
- Có opt-out, frequency cap, template review và quy trình xử lý complaints.
- Không target người đã kích hoạt hoặc người không đủ điều kiện.
- Phân tích hiệu quả bằng randomized holdout trong population **được phép liên hệ**, không lấy danh sách chưa opt-in để đạt mục tiêu N.

**Không được lấy một chỉ số ROI tốt để biện minh cho hành động thiếu quyền hợp lệ.**

## 24. Mười kiểu sai lầm làm một bản phân tích dẫn đến quyết định kém

### 24.1. Lẫn vấn đề quan sát với hiệu quả can thiệp

**Sai:** “Kỳ này thiếu 400 người kích hoạt so với kỳ trước; sửa lỗi mobile sẽ kéo lại chính xác 400 người.”

**Đúng:** 400 là **gap observed** giữa hai cohort. Hiệu quả của A cần được ước lượng so **counterfactual cùng kỳ và population**, thông qua test hoặc thiết kế nhận dạng phù hợp. Một fix +2 pp trên 6.000 mobile/wk chỉ cho scenario **+120/wk**, không phải +400.

### 24.2. Dùng “uplift” mà không ghi absolute hay relative

Với mobile baseline 33%:

- **+2 pp tuyệt đối** ⇒ 35%.
- **+2% relative** ⇒ \(33\%\times1{,}02=33{,}66\%\), tức chỉ **+0,66 pp**.

Trên 24.000 eligible mobile, hai cách hiểu tạo **480** so với **158,4** activations kỳ vọng; khác lớn. **Không thể đổi chéo đơn vị uplift mà giữ nguyên ROI**.

### 24.3. Bỏ qua mẫu số tiếp cận được

**Sai:** C gửi cho 12.000 opted-in nhưng tính +2 pp trên toàn bộ 24.000 mobile và ghi 480 activations.

**Đúng:** \(12.000\times0{,}02=\boxed{240}\). Nếu hệ thống chỉ gửi thành công cho một phần opt-in, ITT denominator vẫn theo **eligible randomized population** đã định trước; thay denominator hậu nghiệm thành “người đã đọc tin” có thể gây selection bias.

### 24.4. Đếm trùng giá trị giữa các phương án

A và B cùng thay mobile booking flow. Nếu A +2 pp và B +1,5 pp, không thể mặc định phối hợp sẽ +3,5 pp; có thể:

- Hai phương án xử lý cùng một bottleneck nên effect overlap.
- B làm giảm hoặc tăng hiệu quả A do thay pathway.
- User đã activation nhờ A sẽ không được **đếm lại** là activation incremental nhờ B.

Muốn kết hợp cần **factorial experiment hoặc incremental lift trên nền đã triển khai**, có định nghĩa tương tác.

### 24.5. Nhầm value trung bình và marginal value

Trong business case, 120.000 VND là **giá trị giả định trên activation thực sự tăng thêm**, không tự bằng contribution trung bình của tất cả khách đang active. Nếu phương án C kéo những người ít quan tâm quay lại nhưng booking thấp, marginal value có thể khác. Đừng ghi “đã dự báo net 22,8 triệu chắc chắn” từ một average KPI.

### 24.6. Nhầm 4-week cohort economics với 4-week cash flow

Các cohort mới tuần 4 còn cần 7 ngày activation + 30 ngày contribution. Nếu forecast công nhận toàn bộ 57,6 triệu gross của A như tiền về trong 4 tuần kể từ hôm nay, **sai thời điểm hiện thực hóa**. Finance cần cash-flow schedule, accounting recognition, build lead time và discounting nếu thời gian dài.

### 24.7. Chọn phương án có EV cao nhất mà không xét veto

A có EV 38 triệu trong ví dụ nhưng không thể bật trong deadline 5 ngày theo lead time giả định; C kịp nhưng cần consent. **Hard constraints và quyền người dùng không thể bù bằng EV tốt**.

### 24.8. Dùng hồi quy/tương quan như effect chắc chắn

Nếu users có nhiều sessions cũng activation cao hơn, không có nghĩa gửi thêm thông báo tạo thêm activation cùng mức. **Causal effect cần counterfactual**; cohort mix, acquisition source, marketing spend, app version và self-selection có thể gây confounding.

### 24.9. Tuyên bố trial thắng khi kết quả còn immature

7-day activation không mature nếu mới 3 ngày. Payments/returns và 30-day value cần thêm thời gian. Nếu quyết định phải ra sớm, tạm dùng **leading indicators và conservative safeguards**, ghi rõ provisional status; không biến incomplete outcomes thành final effect.

### 24.10. Không có owner, stop rule hay vòng học tiếp theo

“Triển khai flow mới và xem dashboard” không đủ: Ai rollback khi lỗi checkout tăng? Ai xác nhận chỉ số không bị duplicate? Khi nào review? Nếu một phương án không tạo được log, randomization unit, guardrail và rollback, **chưa phải operational action plan hoàn chỉnh**.

## 25. Bảng kiểm phân biệt “evidence” với “assumption”

| Thông tin | Trạng thái trong fixture | Có thể dùng để làm gì? |
| --- | --- | --- |
| Activation P0 40%, P1 36% | **Observed trong bảng giả định** | Mô tả gap, tạo alert |
| Mobile −420, Desktop +20 | **Arithmetic decomposition** | Định vị vấn đề |
| Lỗi retry mobile gây drop | **Hypothesis** | Lập kế hoạch logs/audit |
| A cải thiện +2 pp | **Assumed scenario** | Tính ROI/break-even, thiết kế test |
| B cải thiện +1,5 pp | **Assumed scenario** | So phương án |
| C cải thiện +2 pp opted-in | **Assumed scenario** | So trên đúng denominator |
| 120.000 VND mỗi incremental activation | **Financial planning assumption** | Sensitivity và ngưỡng hòa vốn |
| 25/50/25% scenario probabilities | **Subjective probabilities** | Minh họa expected value |
| A/B test counts 3.960/4.200 | **Illustrative hypothetical results** | Dạy ITT và Wald CI |
| Mức giảm payment failure/OTP | **Chưa có observed evidence** | Guardrail/diagnostic cần thu |
| Consent của 3.000 mobile/tuần | **Eligibility planning assumption** | Kiểm tra CRM trước khi gửi |
| Net A +41,6 triệu | **Model output có điều kiện** | Quyết định cần xác thực, không phải realized value |
| Tác động A lên contribution 30-day | **Chưa được đo** | Ưu tiên test economic outcome |

**Đây là information ladder quan trọng nhất trong hỗ trợ quyết định:** Không trình bày các dòng thuộc **assumption** như thể đã được dữ liệu chứng minh, và không trình bày arithmetic contribution như causal effect.

## 26. Checklist trước khi gửi quyết định

### 26.1. Câu hỏi và metric

- [ ] Decision owner và deadline rõ; biết ai phê duyệt, ai veto/rollback.
- [ ] Đối tượng là eligible **new users**, không nhầm sessions/booking events.
- [ ] Activation = first qualified booking trong **7 ngày** sau đăng ký.
- [ ] User ID deduplicated; device phân theo signup; groups không chồng.
- [ ] Cả P0/P1 đã mature 7 ngày + ingestion buffer.
- [ ] Chênh tuyệt đối ghi đúng **−4 pp**, tương đối **−10%**.
- [ ] Tổng activated giảm **400**, Mobile **−420**, Desktop **+20**; các khoản khớp.
- [ ] Có data-quality flags, metric version, source cutoffs và cohort scope.

### 26.2. Từ finding đến lựa chọn

- [ ] Tách observed gap khỏi giả thuyết cơ chế và uplift của can thiệp.
- [ ] A, B, C, D được mô tả thành intervention/target/time/owner/metrics.
- [ ] Có lựa chọn **Q audit/test thêm**, không buộc phải triển khai ngay khi còn thiếu evidence.
- [ ] Các phương án được xem loại trừ nhau khi xếp ưu tiên; không cộng uplift overlap.
- [ ] C chỉ áp dụng cho người **opted-in**; thông báo có consent hợp lệ.
- [ ] Có hard constraints về privacy, payments, accessibility, technical readiness.
- [ ] Thời gian có hiệu lực của phương án được tách khỏi 4 cohorts đánh giá.

### 26.3. Tính kinh tế đúng

- [ ] Eligible exposures 4 cohorts: A/B=**24.000**, C=**12.000**, D=0.
- [ ] Central uplifts là **absolute pp**: A2, B1, C2 trên opted-in, D0.
- [ ] Activated users incremental: **480/360/240/0**.
- [ ] Value = **120.000 VND/marginal activation** là giả định cần Finance xác nhận.
- [ ] Gross contribution: **57,6/43,2/28,8/0 triệu VND**.
- [ ] Cost: **16/18/6/0 triệu VND**, xác định phạm vi chưa gồm audit/opportunity.
- [ ] Net: **+41,6/+25,2/+22,8/0 triệu VND**.
- [ ] Hòa vốn: A **0,556 pp**, B **0,625 pp**, C **0,417 pp trên opted-in**.
- [ ] Low/central/high net được ghi như **scenarios**, không gọi confidence intervals.
- [ ] EV 38,0/21,6/22,8/0 triệu chỉ dưới **subjective 25/50/25 probabilities**.
- [ ] Sensitivity theo eligible population, uplift, value/cost có ít nhất một downside scenario.
- [ ] Không chuyển contribution của 30 ngày thành cash flow ngay khi rollout.

### 26.4. Thử nghiệm và rollout

- [ ] Randomization unit là **user**, assignment nhất quán xuyên sessions/devices.
- [ ] ITT denominator dựa trên **eligible assigned users**, không chỉ hoàn tất exposure.
- [ ] Primary metric đo sau 7 ngày; economic contribution sau 30 ngày tiếp theo.
- [ ] Thử nghiệm 50/50 trên 24.000 users có **12.000 treatment**, không ghi 24.000.
- [ ] 3.960/4.200 và CI Wald chỉ là **số liệu minh họa** trong bài.
- [ ] Có pre-specified sample size/power/analysis và optional stopping policy.
- [ ] Có SRM, missingness và instrumentation QA trước khi tin kết quả.
- [ ] Guardrails bao gồm payment failure, refunds, crash, support, security/privacy.
- [ ] Có owner của stop/rollback và feature flag hoạt động.
- [ ] Decision gates G0–G6 được ghi, không tự động launch vì boolean điều kiện tài chính.
- [ ] Memo có status, owner, assumptions, next evidence và mốc review rõ.

## 27. Bài tập thực hành

Các bài A–F dùng đúng **bộ dữ liệu giả định P0/P1 và phương án A/B/C/D trong bài**. Bài G–H là tình huống phản biện/ra quyết định có thể bổ sung giả định riêng; không tự nhập thêm người dùng, tiền hoặc mức uplift vào bảng gốc. Phần đáp án ở cuối mục cho phép tự đối chiếu.

### Bài A — Phân biệt phát hiện với giả thuyết

Số liệu:

| Nhóm | Eligible P0 | Activated P0 | Eligible P1 | Activated P1 |
| --- | ---: | ---: | ---: | ---: |
| Mobile | 6.000 | 2.400 | 6.000 | 1.980 |
| Desktop | 4.000 | 1.600 | 4.000 | 1.620 |

1. Tính activation rate toàn nền tảng ở P0 và P1.
2. Tính thay đổi rate theo **điểm phần trăm** và theo **% tương đối**.
3. Tính thay đổi số activated users từng device và tổng.
4. Tính đóng góp vào aggregate activation rate theo device, biết shares 60%/40% giữ nguyên.
5. Từ bảng trên, có chứng minh lỗi đăng nhập mobile **gây ra** sụt giảm không? Vì sao?
6. “Chúng ta mất 400 users vì lỗi mobile” có chính xác không? Viết lại một câu có căn cứ.
7. Kể năm câu hỏi data-quality/metric-definition cần kiểm tra trước khi hành động.
8. Phân biệt **một phát hiện**, **một giả thuyết cơ chế** và **một đề xuất kiểm chứng** trong tình huống này.

### Bài B — Chuyển một insight thành phương án và business case

Giả sử bốn cohort tuần sau launch có **24.000 mobile eligible users**, trong đó **12.000** đủ điều kiện opted-in cho C. Value mỗi incremental activated user là **120.000 VND**. Uplift trung tâm và total costs:

| Phương án | Uplift | Exposed | Chi phí |
| --- | ---: | ---: | ---: |
| A | +2 pp | 24.000 | 16 triệu VND |
| B | +1,5 pp | 24.000 | 18 triệu VND |
| C | +2 pp | 12.000 opted-in | 6 triệu VND |
| D | 0 | 0 | 0 |

1. Tính số activated users incremental mỗi phương án.
2. Tính gross contribution và net contribution của A/B/C/D.
3. Xếp theo central net, nhưng ghi rõ điều kiện khiến xếp hạng có thể đổi.
4. Với C, tại sao không được nhân 24.000×2%?
5. Tính expected increase **mỗi tuần** trong total platform activated users nếu A/B/C được triển khai lần lượt.
6. Tính total platform activation rate kịch bản tương ứng, baseline P1=3.600/10.000.
7. Nếu A và B cùng hướng vào một mobile flow, có được cộng +2pp và +1,5pp không?
8. Viết mỗi phương án thành **một câu hành động** có owner, target, intervention, metric.

### Bài C — Hòa vốn và cỡ hiệu ứng tối thiểu

Giữ các số của B:

1. Công thức số incremental activated users cần đạt để hòa vốn là gì?
2. Tính số activated users hòa vốn và số nguyên nhỏ nhất cho **net dương** của A/B/C.
3. Tính threshold absolute uplift theo pp trên đúng đối tượng của A/B/C.
4. Nếu Mobile rate hiện tại 33%, break-even rate A vào khoảng bao nhiêu?
5. Nếu unit value giảm xuống **80.000 VND**, nhưng A vẫn uplift +2 pp trên 24.000 users, net A còn bao nhiêu?
6. Nếu eligible mobile users giảm 20% còn **19.200**, A ở central uplift và v=120.000, net là bao nhiêu?
7. Nếu uplift A chỉ **+0,5 pp**, net còn bao nhiêu?
8. Tại sao break-even uplift không phải p-value threshold?

### Bài D — Kịch bản và expected value

Các net theo kịch bản (triệu VND):

| Phương án | Low | Central | High |
| --- | ---: | ---: | ---: |
| A | −1,6 | +41,6 | +70,4 |
| B | −18 | +25,2 | +54 |
| C | −6 | +22,8 | +51,6 |
| D | 0 | 0 | 0 |

Giả sử xác suất **Low=25%, Central=50%, High=25%**:

1. Tính EV của từng phương án.
2. Theo EV thuần túy, phương án nào đứng đầu?
3. Theo mục tiêu **không chấp nhận low-case loss dưới −5 triệu VND**, còn những phương án nào?
4. Nếu một quyết định phải có hiệu lực **trong 5 ngày**, A cần7 ngày, B14 ngày, C3 ngày, D ngay; phương án nào thỏa thời gian?
5. Với budget cap20 triệu, phương án nào thỏa ngân sách?
6. Vì sao “A EV lớn nhất” không đủ để launch A?
7. Có thể tính EVPI tin cậy từ **chỉ ba kịch bản marginal** trên không? Còn thiếu thông tin gì?
8. Đề xuất khi nào cần test Q/audit trước khi hành động.

### Bài E — Đọc thử nghiệm A/B mà không nhầm với rollout

Trong **tình huống thử nghiệm giả định**, 24.000 mobile eligible users được chia ngẫu nhiên 50/50:

| Arm | Users | Activated within 7 days |
| --- | ---: | ---: |
| Control | 12.000 | 3.960 |
| Treatment | 12.000 | 4.200 |

1. Tính rate từng arm và absolute ITT uplift.
2. So treatment với rate control: có bao nhiêu activated users incremental **trong thử nghiệm**?
3. Nếu cùng uplift +2 pp nhưng **24.000 người đều nhận A trong bốn cohort full rollout tương lai**, incremental activations dự kiến là bao nhiêu?
4. Dùng công thức SE Wald cho chênh hai tỷ lệ độc lập; tính xấp xỉ CI 95%.
5. Vì sao CI đó chưa phải kết luận một thử nghiệm thật?
6. Liệt kê bốn primary/guardrail/diagnostic metrics cần chốt trước.
7. Nếu trial mới chạy ba ngày, có được kết luận metric 7-day activation thắng không?
8. Nếu payment failures tăng nghiêm trọng, nên làm gì ngay cả khi activation tăng?

### Bài F — Đơn vị uplift và giá trị người dùng

**Tình huống độc lập về cách ghi uplift**: Mobile baseline **33%**, có **24.000 eligible users** trong bốn cohort.

1. Nếu uplift là **+2 điểm phần trăm tuyệt đối**, rate mới bằng bao nhiêu? Activations tăng thêm kỳ vọng bao nhiêu?
2. Nếu uplift là **+2% tương đối**, rate mới bằng bao nhiêu? Activations tăng thêm kỳ vọng bao nhiêu?
3. Hai phát biểu có tương đương nhau không?
4. Tại sao value trung bình của tất cả activated users chưa chắc bằng value của users được “kéo thêm” nhờ A?
5. Vì sao không được tính 57,6 triệu VND gross của bốn cohort như **tiền đã thu hết trong bốn tuần kể từ hôm nay**?
6. Nếu test A 50/50, tại sao không dùng economics 480 uplift activations của full rollout làm realized ROI của test?
7. Nêu một nguyên nhân khiến tác động thử nghiệm trên 12.000 treatment users không chuyển nguyên vẹn sang 100% rollout.
8. Ghi ít nhất bốn assumptions cần gắn version vào memo.

### Bài G — Tranh luận về quyết định có điều kiện

Một đội Product đề nghị: “A có central net +41,6 triệu, cứ rollout 100% ngay; không cần audit. Nếu không thấy tăng KPI thì tháng sau mới kiểm tra.” Đồng thời, Finance cho biết ngân sách tối đa 20 triệu; Legal chưa xác minh người dùng nhận thông báo của C đã consent; Engineering ước lượng A cần bảy ngày và B cần mười bốn ngày; Leadership có hạn chót năm ngày.

1. Hành động A có thỏa deadline không? Có thỏa budget không?
2. C có phải giải pháp được tự động phê duyệt vì kịp deadline không?
3. Nêu ba **veto criteria** không được trade-off bằng net.
4. Xây **ba decision gates đầu tiên** mà Product phải đi qua.
5. Đưa ra một đề xuất **ngắn hạn** và một **trung hạn**, mỗi đề xuất có điều kiện rõ.
6. Vì sao không nên dừng phân tích ngay khi thấy A có EV cao?
7. Một lỗi auth thật sự ảnh hưởng an toàn/người dùng đã được xác minh thì có nên giữ holdout trên flow lỗi vì trial không?
8. Ai nên có quyền rollback và metric nào là trigger?

### Bài H — Phản biện một decision memo sai

Memo giả định:

> “Activation giảm 4%, chắc chắn do lỗi Mobile. A sẽ sửa được 400 users bị mất mỗi tuần và tăng conversion 2% tương đối nên lợi ích chắc chắn 480×120.000 VND. B, C có thể cộng với A nên tổng effect +5,5 điểm phần trăm. Vì kịch bản cao +70,4 triệu, có 95% xác suất A lời hơn các phương án còn lại. Trong trial 50/50 có 24.000 users nên chúng ta ghi nhận đủ 480 incrementals. Không cần theo dõi payment failures, refunds hay consent vì primary KPI activation đã tăng. A nên triển khai ngay dù data P1 chưa đủ 7 ngày theo dõi. Chủ dự án sẽ đánh giá kết quả khi có thời gian, không cần owner hoặc rollback.”

1. Chỉ ra ít nhất **mười lỗi** hoặc giả định bị trình bày như sự thật.
2. Viết lại hai câu mô tả **phát hiện** đúng đơn vị và attribution.
3. Viết lại hai câu mô tả economics A như **kịch bản có điều kiện**.
4. Nêu ít nhất sáu data-quality hoặc experiment checks cần kiểm tra.
5. Lập một kế hoạch 5 bước audit→test→decision→rollout→monitor.
6. Kể bốn guardrails và người chủ trì khi phát hiện sai lệch nghiêm trọng.
7. Viết **decision memo ngắn 4–6 câu** mà lãnh đạo có thể dùng để yêu cầu nhóm hành động, không mặc định A đã thắng.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** P0 eligible \(6.000+4.000=\boxed{10.000}\), activated \(2.400+1.600=\boxed{4.000}\), rate **40%**. P1 eligible **10.000**, activated \(1.980+1.620=\boxed{3.600}\), rate **36%**. Chênh \(\boxed{-4\text{ pp}}\), tương đối \((-4)/40=\boxed{-10\%}\). Mobile \(\Delta A=1.980-2.400=\boxed{-420}\); Desktop \(1.620-1.600=\boxed{+20}\); total \(-400\). Shares giữ \(60/40\), Mobile contribution \(0{,}6(0{,}33-0{,}40)=\boxed{-4{,}2\text{ pp}}\), Desktop \(0{,}4(0{,}405-0{,}40)=\boxed{+0{,}2\text{ pp}}\), net \(-4{,}0\) pp. Không thể khẳng định lỗi mobile gây drop nếu chưa kiểm tra instrumentation/traffic/seasonality/causal mechanism. Câu đúng: “Trong hai kỳ giả định, số activated users giảm 400, trong đó Mobile giảm 420 và Desktop tăng20; cần điều tra nguyên nhân biến động mobile.” QA: unique user IDs, cùng eligibility, chốt 7-day window và ingestion buffer, device at signup cố định, denominator completeness, activation event mapping, app-version releases, acquisition source/market, bots/fraud. Observation: “Mobile activation rate giảm 7 pp.” Hypothesis: “OTP retry khiến nhiều người bỏ bước booking.” Test: “Audit lỗi OTP và đối chiếu funnel theo app version; nếu an toàn, randomize flow mới với ITT 7-day activation.”

**Bài B.** A \(24.000(0{,}02)=\boxed{480}\), B \(24.000(0{,}015)=\boxed{360}\), C \(12.000(0{,}02)=\boxed{240}\), D **0**. Gross A \(480(120.000)=\boxed{57{,}6\text{ triệu}}\), B **43,2 triệu**, C **28,8 triệu**, D0. Net trừ chi phí tương ứng **\(+41{,}6,+25{,}2,+22{,}8,0\) triệu VND**. Xếp central net A>B>C>D, **chỉ theo assumptions**; thứ hạng có thể đổi khi uplift/consent/exposure/value/cost, deadline hoặc safety đổi. C chỉ có **12.000 opted-in** chứ không phải mọi 24.000 Mobile. Extra activations/week A \(480/4=\boxed{120}\), B \(360/4=\boxed{90}\), C \(240/4=\boxed{60}\). Toàn platform rate từ baseline36% sẽ thành A **37,2%**, B **36,9%**, C **36,6%**, D **36,0%** nếu population không đổi. Không cộng A+B nếu trùng bottleneck/users mà chưa có factorial/incremental interaction evidence. Hành động mẫu: “Engineering sửa trạng thái retry auth cho eligible Mobile, bật bằng flag, đo ITT activation 7-day và payment failures”; “Product Design thử onboarding hướng dẫn trên Mobile, đo ITT activation và usability”; “CRM gửi nhắc đúng consent cho opted-in Mobile chưa activation, đo ITT và opt-outs”; “Product giữ quy trình hiện tại, Data Analytics theo dõi dữ liệu và dựng giả thuyết tiếp theo”.

**Bài C.** Số activated hòa vốn \(C/v\). A \(16.000.000/120.000=\boxed{133{,}333\ldots}\), số nguyên nhỏ nhất net **dương** là **134**. B \(18.000.000/120.000=\boxed{150}\), net không âm tại150 và **dương từ151**. C \(6.000.000/120.000=\boxed{50}\), net không âm tại50 và dương từ51. Uplift break-even A \(133{,}333/24.000=\boxed{0{,}556\text{ pp}}\); B \(150/24.000=\boxed{0{,}625\text{ pp}}\); C \(50/12.000=\boxed{0{,}417\text{ pp trên opted-in}}\). Mobile rate A tại hòa vốn khoảng \(33\%+0{,}556\text{ pp}=\boxed{33{,}556\%}\). Nếu \(v=80.000\), A gross \(480(80.000)=38{,}4\) triệu, net \(\boxed{22{,}4\text{ triệu}}\). Với N=19.200, A gross \(19.200(0{,}02)(120.000)=46{,}08\) triệu, net \(\boxed{30{,}08\text{ triệu}}\). Với uplift A=0,5 pp, activated extra \(24.000(0{,}005)=120\), gross14,4 triệu, net \(\boxed{-1{,}6\text{ triệu}}\). Break-even là ngưỡng **kinh tế**, không phải kết quả kiểm định thống kê.

**Bài D.** EV dùng trọng số 0,25/0,50/0,25: A \(0{,}25(-1{,}6)+0{,}5(41{,}6)+0{,}25(70{,}4)=\boxed{38{,}0}\) triệu; B \(0{,}25(-18)+0{,}5(25{,}2)+0{,}25(54)=\boxed{21{,}6}\); C \(0{,}25(-6)+0{,}5(22{,}8)+0{,}25(51{,}6)=\boxed{22{,}8}\); D0. A đứng đầu EV **theo giả định xác suất chủ quan**. Low-case loss không quá −5 triệu ⇒ **A và D** qua ba scenario đề; B/C không qua. Trong 5 ngày ⇒ **C và D** có lead time phù hợp; A7 và B14 ngày không đạt. Budget cap20 triệu ⇒ **cả bốn** theo costs 16/18/6/0 triệu, nhưng compliance/safety có thể veto. EV cao không xác minh causal uplift, không xóa downside, deadline, rủi ro payment/privacy hoặc nguồn lực thiếu. Không thể tính EVPI đáng tin chỉ với marginal low/central/high và probabilities chủ quan; cần **joint distribution** hiệu quả các options, error structure, khả năng học và policy lựa chọn sau thông tin mới. Audit Q có giá trị khi thông tin có thể đổi hành động, đặc biệt chưa xác minh tracking hoặc data maturity; chi phí và delay cũng phải tính.

**Bài E.** Control \(3.960/12.000=\boxed{33\%}\), Treatment \(4.200/12.000=\boxed{35\%}\); ITT \(\boxed{+2\text{ pp}}\). Activated extra trên 12.000 treatment so với cùng baseline control rate là \((0{,}35-0{,}33)(12.000)=\boxed{240}\). Nếu full rollout **24.000** users khác nhưng cùng uplift2pp thì kỳ vọng **480**. Wald SE \(\sqrt{0{,}33(0{,}67)/12.000+0{,}35(0{,}65)/12.000}\approx\boxed{0{,}00611}\), tương đương **0,611 pp**; Wald CI95 xấp xỉ \(2\pm1{,}96(0{,}611)\) pp ≈ **[0,80;3,20] pp**. Đây là số liệu dựng sẵn, không có randomization thật; chưa kiểm tra balance, maturity, optional stopping, clusters. Metric: ITT 7-day activation primary, eligible user assignment/SRM, payment failure/crash, refund/cancellation, support tickets, 30-day contribution. Kỳ 7-day chưa mature sau 3 ngày ⇒ không kết luận primary. Nếu payment failures/security trở nên nghiêm trọng, **dừng/rollback theo safety policy ngay**, không chờ primary metric đủ mẫu.

**Bài F.** +2 pp tuyệt đối trên baseline33% ⇒ **35%**, extra \(24.000(0{,}02)=\boxed{480}\). +2% tương đối ⇒ \(0{,}33(1{,}02)=0{,}3366=\boxed{33{,}66\%}\); extra \(24.000(0{,}0066)=\boxed{158{,}4\text{ activation kỳ vọng}}\), không phải một số người thực đếm được trước khi quan sát. Hai phát biểu khác hẳn về đơn vị và tác động. Marginal users có thể có retention, AOV, refund rate khác users tự activation, nên value/activated trung bình chưa đại diện. Bốn cohort có 7-day activation và 30-day contribution maturity, lại cần build lead time, nên **không phải cash nhận hết trong bốn tuần kể từ quyết định**. Thử nghiệm 50/50 chỉ exposes12.000 users nên uplift expected240, không nhận480 như full rollout. Trial-to-full-rollout transfer có thể khác do acquisition mix, app version adoption, network/capacity, regression-to-mean, seasonality, change of payment gateways. Memo cần version: metric/eligibility, cost, v, population/opt-in, assumed uplift source, data cutoff, intervention version, experiment design và approval.

**Bài G.** A cost16 triệu **đạt budget20 triệu** nhưng lead7 ngày **không đạt hạn5 ngày**. C lead3 ngày có thể hợp deadline và budget6 triệu, nhưng consent còn **chưa được xác minh**, nên chưa được phê duyệt tự động. Veto: privacy/consent, security/payment integrity, accessibility/customer safety, critical instrumentation reliability. Ba gates: **G0 nguồn/7-day maturity**, **G1 cơ chế mobile và safety**, **G2 thiết kế thử nghiệm/consent/feature flag**. Đề xuất ngắn hạn: Q audit ngay, nếu hợp lệ và ưu tiên thay đổi trong5 ngày thì xem xét C có consent cùng guardrails, không nhắn tới người không cho phép. Trung hạn: xác minh auth friction, chuẩn bị A có thử nghiệm an toàn hoặc incident fix phù hợp; quyết định mở rộng chỉ sau kiểm chứng ITT/economics/safety. Không dừng ở EV vì hiệu quả và value đều giả định, cần feasibility/risk. Một lỗi auth gây hại thật đã xác nhận nên **khôi phục dịch vụ theo incident protocol**, không duy trì control lỗi để có p-value. Engineering/on-call có quyền rollback theo payment/crash/security, Product theo outcome; Analytics xác minh metric, Finance kiểm tra economics, Legal/Privacy veto consent.

**Bài H.** Lỗi gồm: (1) “giảm 4%” không phân biệt −4 pp/−10% relative; (2) chưa chứng minh lỗi Mobile gây drop; (3) 400 là **chênh kỳ** chứ không phải causal effect; (4) A giả định +2 pp **tuyệt đối**, không phải +2% relative; (5) 480 là full-rollout scenario không phải chắc chắn; (6) chưa tính cost/lead time/guardrails đúng; (7) uplift A+B+C không cộng khi populations overlap và effects tương tác; (8) kịch bản High không có xác suất 95%; (9) không có uncertainty distribution được ước lượng; (10) trong trial 50/50 chỉ 12.000 treatment, extra240 ở giả định; (11) payment/refund/crash có thể xấu đi; (12) consent bắt buộc cho C; (13) chưa mature 7-day P1; (14) không có control causal; (15) thiếu owner/rollback; (16) đưa gross 30-day contribution thành cash hiện tại. Kết luận observed: “Activation của hai cohort giả định giảm **40%→36% (−4 pp)** trên cùng 10.000 eligible users; activated users giảm400, Mobile −420 và Desktop +20.” Economics: “Nếu **A thực sự** nâng activation mobile thêm **2 pp tuyệt đối** cho 24.000 users trong bốn cohort sau launch và marginal contribution bằng120.000 VND, gross dự kiến57,6 triệu, sau cost16 triệu net dự kiến41,6 triệu. Đây là **kịch bản chưa có causal effect estimate**, còn phụ thuộc dữ liệu, cost và chất lượng khách mới.” QA: unique signup IDs, 7-day maturity, activation event logging, cohort/device definitions, treatment/control assignment, sample-ratio mismatch, payment/refund data, consent, platform rollout versions, marketing mix. Quy trình: **audit nguồn và cơ chế → protocol/consent/safety approval → randomize/đo đủ maturity → review CI/guardrails/economics/decision gates → staged rollout/monitor/rollback**. Guardrails: payment failures (Engineering/on-call), security/privacy incidents (Security/Privacy), refunds and quality (Operations/Finance), crash rate (Engineering), support complaints (Support/CRM). Memo mẫu: “Phát hiện cho thấy activation giảm −4 pp, tập trung ở Mobile, nhưng chưa rõ nguyên nhân. Trước quyết định thay đổi sản phẩm, Data Engineering và Analytics sẽ đối soát định nghĩa activation, 7-day maturity và logs mobile. Trong kịch bản giả định, A có net trung tâm cao nhất nhưng lead time 7 ngày và uplift chưa kiểm chứng; chưa phê duyệt full rollout. Product cùng Finance sẽ chốt ngưỡng economics, Engineering kiểm duyệt an toàn và thử nghiệm có thể rollback; nếu cần thay đổi trước 5 ngày, C chỉ được xét sau khi consent và QA đạt. Sau thử nghiệm, quyết định mở rộng phải dựa trên ITT, guardrails và giá trị contribution đã đo, không chỉ KPI mô tả.”

</details>

## 28. Ghi nhớ

- **Insight không tự là action.** Tách **điều quan sát**, **giả thuyết**, **tác động can thiệp chưa biết** và **quyết định cần đưa ra**.
- Decision statement cần **owner, target population, deadline, mục tiêu, lựa chọn D không thay đổi, hard constraints** và learning option Q.
- Fixture: activation tổng **40%→36% (−4 pp; −10% tương đối)**, activated users **4.000→3.600**, Mobile **−420**, Desktop **+20**. Đây là định vị mô tả, **không chứng minh nguyên nhân từ lỗi mobile**.
- Khi so phương án, dùng **incremental activations = exposed users × uplift tuyệt đối**, có denominator đúng: A/B trên **24.000 mobile**, C trên **12.000 opted-in** trong bốn cohort.
- Giá trị kinh tế kịch bản: **net A +41,6 triệu; B +25,2 triệu; C +22,8 triệu; D 0**, dựa trên **uplift chưa kiểm chứng, v=120.000 VND/marginal activation và chi phí giả định**.
- Break-even uplift tuyệt đối: A **0,556 pp**, B **0,625 pp**, C **0,417 pp trên opt-in population**; không gọi chúng là p-value.
- Low-case cho A **−1,6 triệu**, B **−18 triệu**, C **−6 triệu**. Subjective EV A/B/C **38,0/21,6/22,8 triệu** không phải xác suất thành công đã quan sát.
- **Feasible set** thay đổi lựa chọn: hạn 5 ngày giả định chỉ cho C/D theo lead time, nhưng C còn consent/technical approval; an toàn và pháp lý là **veto**, không quy đổi bù bằng doanh thu.
- A/B test 50/50 với **12.000 control và 12.000 treatment** chỉ có **12.000 users exposed treatment**, không được ghi lợi ích như full rollout 24.000.
- **7-day activation cần đủ maturity**, còn **30-day contribution** của từng activated cohort chín muộn hơn; không đồng nhất cohort economics với cash ngay.
- Có **guardrails, feature flag, owner, stopping policy, rollback** và quyết định từng gate; không launch chỉ vì điểm kỳ vọng hoặc p-value đẹp.
- Một memo đáng tin phải ghi **evidence quality, assumptions, alternatives, thresholds, costs, uncertainty, risk và next test**; không xóa lịch sử quyết định khi có số liệu mới.
- **Không được lấy thống kê mô tả làm hiệu ứng nhân quả**. Sửa tracking hoặc lỗi an toàn đã xác nhận phải theo quy trình khôi phục dịch vụ, trong khi thay đổi UX/growth chưa chắc chắn nên ưu tiên đo bằng thiết kế phù hợp.

Trước khi chuyển một phát hiện phân tích thành hành động, hãy tự hỏi: **“Tôi biết chắc điều gì, còn đang giả định điều gì, có những lựa chọn nào thật sự khả thi, điều kiện nào phải đạt trước khi triển khai, và làm sao biết quyết định này đã cải thiện kết quả kinh doanh chứ không chỉ làm đẹp KPI?”**










