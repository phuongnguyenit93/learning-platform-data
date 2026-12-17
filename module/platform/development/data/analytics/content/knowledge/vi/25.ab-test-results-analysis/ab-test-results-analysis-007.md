# Nhận diện novelty effect, mùa vụ và tác động thay đổi theo thời gian

Một giao diện gợi ý tài sản mới có thể làm tỷ lệ tạo yêu cầu thuê tăng mạnh trong tuần đầu, rồi chênh lệch giữa phiên bản mới B và đối chứng A giảm dần. Có thể đó là **novelty effect**: người dùng tò mò trước một trải nghiệm mới, nhưng hiệu ứng ban đầu không bền. Tuy nhiên, cùng mẫu hình ấy còn có thể xuất hiện vì **mùa vụ**, người dùng **học cách dùng** giao diện, thay đổi trong **thành phần cohort**, lỗi tracking, sự cố sản phẩm hoặc đơn giản là **dao động lấy mẫu**. Nếu chỉ nhìn biểu đồ theo tuần mà gọi mọi chênh lệch giảm dần là novelty, nhóm có thể chọn sai thời điểm và phạm vi rollout.

Bài học **“Nhận diện novelty effect, mùa vụ và tác động thay đổi theo thời gian”** thuộc chương **Đọc kết quả A/B test** của module **DATA_ANALYTICS**. Module hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Chủ đề này tập trung vào việc **đọc tác động thử nghiệm trong chiều thời gian**, phân biệt các đồng hồ thời gian, kiểm tra giả thuyết thay thế và đánh giá xem lợi ích có đủ **bền vững** cho quyết định kinh doanh hay không.

**Nguyên tắc:** Một thay đổi của hiệu ứng theo thời gian có thể được quan sát và ước lượng trong dữ liệu A/B; gán nguyên nhân cho nó là **novelty, seasonality hay learning** đòi hỏi thiết kế và giả định bổ sung. Không được xem xu hướng đẹp trên dashboard, một p-value đơn lẻ hoặc một nhóm thời gian có ý nghĩa thống kê là lời giải nhân quả hoàn chỉnh.

*Các con số và dữ liệu minh họa trong bài hoàn toàn giả định cho học tập, không phải số liệu sản phẩm thực.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **novelty effect**, **learning/adaptation**, **primacy/habituation**, **seasonality** và **time-varying treatment effects**.
2. Tách **calendar time** (ngày/tuần trên lịch) khỏi **exposure age/tenure** (thời gian kể từ lần được phân bổ hoặc thật sự tiếp xúc).
3. Viết metric contract theo đơn vị randomization, cohort, cửa sổ outcome, độ trưởng thành, ngày trong tuần và múi giờ.
4. Tính **A/B lift theo từng tuần**, trung bình kỳ, tương phản đầu–cuối và khoảng tin cậy theo giả định mẫu độc lập.
5. Phân biệt biến thiên do **mốc lịch chung** với tương tác treatment × thời gian và giải thích vì sao sự khác nhau giữa hai p-value không phải kiểm định tương tác.
6. Xem xét cấu trúc **người dùng được đo lặp**, cohort gia nhập nhiều đợt và số quan sát độc lập.
7. Thiết kế phân tích theo tuần/tenure, đồ thị, mô hình tương tác và các kiểm tra âm/cân bằng để giảm nguy cơ kết luận sai.
8. Thực hành tái tạo bảng tổng hợp bằng **Python và R**, ghi rõ giả định, kết quả và giới hạn.
9. Đề xuất kế hoạch thử nghiệm hoặc theo dõi bổ sung khi chưa tách được novelty khỏi mùa vụ và thay đổi cơ cấu.
10. Viết khuyến nghị **triển khai, giữ thử nghiệm hay cần thêm dữ liệu** theo tiêu chuẩn lợi ích bền vững và guardrails.

## 1. Điều thực sự cần quyết định: hiệu ứng có còn sau giai đoạn đầu?

Trong A/B test, nhóm thường muốn trả lời câu hỏi:

> “Nếu đưa giao diện B tới người dùng đủ điều kiện và duy trì trong nhiều tuần, tỷ lệ tạo yêu cầu thuê hợp lệ có **tăng đủ nhiều và ổn định** so với A không?”

Đây không nhất thiết là cùng câu hỏi với:

> “Trong **7 ngày đầu tiên** sau phân bổ, B có làm nhiều người tạo yêu cầu hơn A không?”

Hai câu hỏi có **horizon, đối tượng chịu can thiệp và estimand khác nhau**.

Giả sử \(Z_i=1\) nếu user \(i\) được gán B, \(Z_i=0\) nếu gán A. Với outcome nhị phân \(Y_i(t)\) được định nghĩa cho một khoảng thời gian \(t\), một hiệu ứng theo thời gian có thể viết:

\[
\Delta(t)=
E[Y_i(t;Z_i=1)]-
E[Y_i(t;Z_i=0)].
\]

Công thức này chỉ mang ý nghĩa rõ ràng sau khi xác định **\(t\) là ngày lịch, tuổi exposure hay một cửa sổ cố định**, và **\(Y_i(t)\) là kết quả mới theo kỳ hay kết quả cộng dồn từ lúc phân bổ**.

Một thử nghiệm có thể có:
- Tác động ban đầu cao nhưng giảm khi người dùng quen giao diện.
- Tác động ban đầu thấp nhưng tăng vì cần thời gian học cách dùng.
- Tác động mạnh vào cuối tuần, yếu vào ngày thường.
- Tác động dao động vì mix khách hoặc chương trình marketing thay đổi.
- Tác động thực tế ổn định nhưng đồ thị theo tuần trồi sụt vì ít người.
- Hiệu ứng ở nhóm cũ khác nhóm mới do đặc điểm cohort, không phải vì họ đã dùng lâu.

**Không mặc định hiệu ứng là một hằng số theo thời gian**, nhưng cũng không mặc định nó thay đổi chỉ vì 3–4 điểm trên biểu đồ không nằm trên một đường thẳng.

## 2. Từ vựng: novelty, learning, seasonality và tác động biến thiên

| Khái niệm | Mô tả | Dấu hiệu có thể thấy | Điều chưa thể kết luận chỉ từ dấu hiệu |
| --- | --- | --- | --- |
| **Novelty effect** | Phản ứng tạm thời vì tính mới gây chú ý/tò mò, thường phai dần | B tăng mạnh ngay khi bắt đầu, rồi chênh B−A giảm | Sự giảm ấy do tò mò hay do sự kiện khác |
| **Learning effect** | Người dùng cần thời gian học và tận dụng tính năng | Hiệu ứng B có thể tăng theo tenure | Kết quả tăng không nhất thiết do học; có thể do cohort chọn lọc |
| **Habituation/adaptation** | Người dùng quen trải nghiệm, hành vi trở lại mức khác sau giai đoạn đầu | Click/engagement ban đầu cao rồi ổn định | Chỉ số kinh doanh cũng giảm tương ứng hay không |
| **Primacy/initial friction** | B gây khó khăn ban đầu; sau khi quen, người dùng phục hồi | B−A âm lúc đầu, về 0 hoặc dương sau | Không tự chứng minh sự phục hồi do học |
| **Seasonality** | Mẫu hình lặp gắn ngày trong tuần, mùa, kỳ lương, lễ/tết | A và B cùng thay đổi theo lịch | Tác động B−A cũng đổi hay chỉ baseline chung đổi |
| **Calendar shocks** | Sự kiện bất thường có ngày xác định: downtime, quảng cáo, quy định, giá | Cùng hoặc khác tác động tới A/B | Shock đồng thời không tự là mùa vụ lặp lại |
| **Time-varying treatment effect** | Độ lớn hoặc hướng của chênh \(B-A\) phụ thuộc thời gian | Tương tác treatment × time | Cơ chế gây biến thiên là gì |
| **Cohort/composition effect** | Người tham gia các đợt khác nhau về nhu cầu, thiết bị, khu vực | Hiệu ứng theo tuần thay đổi khi cơ cấu thay đổi | Sự thay đổi có phải do thời gian tiếp xúc không |
| **Measurement drift** | SDK, metric definition, data freshness, tracking đổi theo kỳ | Tỷ lệ trên dashboard nhảy sau cập nhật log | Có tác động sản phẩm thật hay chỉ đo sai |

**Novelty** là **giả thuyết cơ chế**, còn **time-varying effect** là thuộc tính của estimand/ước lượng. Quan sát hiệu ứng theo tuần giảm dần không tự chứng minh cơ chế novelty. Cùng lúc cũng có thể tồn tại novelty, learning và mùa vụ.

### 2.1. KPI nào dễ có novelty?

Một thay đổi trực quan có thể làm **tỷ lệ nhấp**, **lượt xem chi tiết**, **thời gian khám phá** tăng vì tò mò. Nhưng chỉ số cuối phễu như **yêu cầu thuê hợp lệ**, **xác nhận**, **hoàn tất giao dịch**, **doanh thu ròng** có thể có quỹ đạo khác, do thời gian ra quyết định và độ trưởng thành.

Trong báo cáo nên xem:
- **Primary metric** đủ horizon để phản ánh giá trị mục tiêu.
- **Secondary metrics** như click, view, search depth để thử hiểu cơ chế.
- **Guardrails** như lỗi, ticket, latency, hủy hoặc gian lận; tác hại có thể xuất hiện muộn dù click sớm tăng.

Không được thay primary bằng secondary tăng mạnh ở tuần đầu rồi kết luận B thắng nếu điều kiện ra quyết định đã được chốt khác.

## 3. Hai đồng hồ: ngày lịch và tuổi kể từ exposure

Đây là phân biệt quan trọng nhất trong bài.

**Calendar time**: thứ Hai 3/8, tuần 35, dịp lễ, cuối tháng, ngày ứng dụng bị gián đoạn. Mọi user cùng lúc có thể chịu điều kiện môi trường tương tự.

**Exposure age**: “ngày thứ 1 sau khi được gán B”, “tuần thứ 2 đã có quyền dùng B”, “lượt tương tác thứ 3”. Hai user được gán ở các tuần khác nhau có thể có cùng exposure age nhưng khác calendar time.

Ví dụ giả định:

| Người dùng | Ngày assignment | Tuần lịch đang xem | Tuổi kể từ assignment | Ý nghĩa |
| --- | --- | --- | --- | --- |
| U1 | Tuần lịch 1 | Tuần lịch 3 | Khoảng tuần thứ 3 | Người dùng cũ |
| U2 | Tuần lịch 3 | Tuần lịch 3 | Tuần thứ 1 | Người dùng mới |
| U3 | Tuần lịch 2 | Tuần lịch 4 | Khoảng tuần thứ 3 | Tuổi giống U1 khi ở tuần 3 nhưng lịch khác |

Nếu B−A giảm theo **tuần lịch**, ta đang đo một **calendar-time interaction**, chưa chứng minh người dùng cũ mất hứng. Nếu B−A giảm theo **thời gian kể từ lần được gán**, nó phù hợp hơn với giả thuyết novelty/learning nhưng vẫn có thể bị **aging, selection, cohort differences hoặc sự kiện thời gian** ảnh hưởng.

### 3.1. Assignment age khác actual-exposure age

Trong ITT, mốc \(t_0\) thường là **thời điểm assignment**. Nhưng người dùng được gán B có thể **không mở ứng dụng ngay**, nên thời điểm nhìn thấy B khác nhau.

Nếu chỉ lấy những người **thực sự nhìn thấy B** để vẽ hiệu ứng theo thời gian tiếp xúc, nhóm này được chọn bởi **hành vi sau assignment**; ngẫu nhiên hóa ban đầu có thể không còn bảo đảm so sánh trực tiếp. Có thể phân tích adoption/exposure như **secondary descriptive**, hoặc thiết kế randomized trigger/encouragement và estimand phù hợp, nhưng không gọi đó là ITT từ phép lọc sau treatment.

### 3.2. Khi hai đồng hồ hoàn toàn trùng nhau

Nếu **tất cả user đều được gán trong một ngày duy nhất**, thì calendar week 1 đồng thời là tenure week 1, calendar week 2 đồng thời là tenure week 2, v.v. Không thể phân tách riêng các tác động của hai đồng hồ bằng dữ liệu ấy nếu mô hình cho phép cả hai biến đổi tùy ý — chúng **đồng tuyến hoàn toàn**.

Một chiến lược cải thiện là **phân bổ cohort gia nhập ở nhiều tuần**, có cohort tuổi exposure khác nhau cùng tồn tại trong một tuần lịch, kèm randomization và phân tích đủ cấu trúc. Thiết kế ấy giúp phân biệt calendar và tenure **khi có overlap**, nhưng không tự loại hết hiệu ứng cohort và thay đổi người dùng.

## 4. Metric contract cho phân tích hiệu ứng theo thời gian

Với primary “user có ≥1 yêu cầu thuê hợp lệ trong 7 ngày kể từ assignment”, contract cần nói rõ:

| Trường | Định nghĩa minh họa | Rủi ro khi bỏ qua |
| --- | --- | --- |
| **Randomization unit** | Một `user_id` | Event/request lặp bị coi độc lập |
| **Assignment** | A/B theo cấu hình gốc, 1:1 | Người đổi nhánh gây leakage |
| **Eligibility** | Được xác định trước khi gán nhánh | Lọc người sau treatment tạo selection |
| **Outcome** | Có ≥1 request hợp lệ trong cửa sổ | Click không tương đương request |
| **Cửa sổ** | `[assigned_at, assigned_at+7 days)` | Hai cohort có horizon khác nhau |
| **Maturity** | Assignment cách thời điểm chốt ít nhất 7 ngày + ingestion lag | User chưa trưởng thành bị coi thất bại |
| **Cohort lịch** | Tuần dựa trên `assigned_at` theo timezone chốt | Lệch ngày do timezone |
| **Tử số** | Số user có outcome=1 | JOIN nhân người lên nhiều dòng |
| **Mẫu số** | Số user được phân bổ, đủ điều kiện và trưởng thành | Chỉ tính người còn hoạt động |
| **As-of & snapshot** | Cùng thời điểm chốt cho mọi nhánh | Backfill làm thay đổi kết quả |
| **Guardrail** | Ticket/crash theo cùng người và horizon phù hợp | Rủi ro bị đo thiếu |
| **Estimand** | ITT theo cohort, chênh \(B-A\) trong 7 ngày | Bị chuyển sang nhóm “đã click” |

**Cohort theo thời điểm gán** khác cohort theo thời điểm **chuyển đổi**. Nếu chỉ phân tích “những người có request trong tuần 3” rồi tính conversion, mẫu số đã điều kiện hóa trên outcome và làm sai chỉ số.

### 4.1. Cửa sổ cộng dồn và cửa sổ theo kỳ là hai loại metric

- **7-day conversion:** user có request ít nhất một lần trong 7 ngày đầu.
- **Cumulative 28-day conversion:** user có request ít nhất một lần trong 28 ngày đầu.
- **Weekly activity (tuần k):** user có request trong **tuần thứ k**, có thể cùng một user có kết quả 1 ở nhiều tuần.

Tỷ lệ chuyển đổi **cộng dồn** thường không giảm theo horizon trên cùng tập người và dữ liệu đầy đủ, vì đã chuyển đổi thì vẫn thuộc tử số. Nhưng **tỷ lệ hoạt động theo từng tuần** có thể tăng hoặc giảm. Không vẽ cumulative conversion giảm rồi gọi đó là novelty mà không kiểm tra lại metric contract.

## 5. Thiết kế A/B cho kết luận theo thời gian

Một thử nghiệm tốt bắt đầu từ **quy tắc phân bổ và theo dõi**, không phải từ một biểu đồ theo tuần được vẽ sau khi thu dữ liệu.

### 5.1. Randomize đồng thời và giữ đối chứng

Nếu A và B chạy **đồng thời** trong cùng giai đoạn và user được phân bổ hợp lệ, thay đổi chung của mùa vụ, thị trường hoặc sự cố thường sẽ xuất hiện ở **cả hai nhánh**. So \(B-A\) trong cùng giai đoạn giúp loại một số yếu tố lịch chung khỏi so sánh.

Tuy nhiên:
- Một sự kiện mùa vụ có thể **tác động khác nhau** lên B và A, làm \(B-A\) đổi theo lịch.
- Thay đổi mix cohort theo thời gian có thể khiến hiệu ứng trung bình thay đổi.
- Hệ thống tracking mới có thể ảnh hưởng nhánh B khác nhánh A.
- Nếu một nhánh rollout ở khu vực khác hoặc thời điểm khác, concurrent control có thể không tồn tại.

**So trước–sau của B mà không dùng A đồng thời** dễ trộn tác động B với biến động lịch chung.

### 5.2. Giữ randomization và đủ thời gian trưởng thành

Cần:
1. Khóa assignment theo user_id để không đổi nhánh tùy ngày.
2. Xác định assignment từ thời điểm đủ điều kiện và lưu đúng mốc.
3. Cho hai nhánh cùng cửa sổ 7 ngày và độ trễ outcome.
4. Giữ user không hoạt động trong mẫu số ITT khi thiết kế yêu cầu.
5. Đếm unique user mỗi cohort/arm; kiểm tra sample ratio mismatch (SRM).
6. Theo dõi guardrails và sự cố trong suốt thử nghiệm.
7. Chốt phân tích chính, tương tác theo thời gian và quy tắc stop trước khi nhìn kết quả confirmatory.

### 5.3. Đơn vị lặp, cụm và interference

Nếu một user có outcome theo bốn tuần, **bốn dòng ấy phụ thuộc**, và SE phải được xử lý theo user hoặc một mô hình repeated-measures. Nếu một chi nhánh được gán toàn bộ B, số chi nhánh độc lập và tương quan trong chi nhánh mới là yếu tố thiết kế quan trọng, không phải số event.

Interference còn có thể xảy ra khi một tài sản được người dùng A và B cùng tìm thuê, khiến inventory, phản hồi của nhà cung cấp và trải nghiệm một nhóm bị ảnh hưởng bởi nhóm kia. Khi đó ngay cả randomization ở cấp user cũng cần được đánh giá về giả định can thiệp giữa các đơn vị.


## 6. Ví dụ 1: bốn cohort gia nhập theo tuần, mỗi cohort có cùng 7 ngày đo

**Dữ liệu giả định độc lập:** Bốn tuần lịch liên tiếp, mỗi tuần có **4.000 người dùng mới** đủ điều kiện, được randomize **2.000 A và 2.000 B**. Mỗi user chỉ được gia nhập **một** cohort, không lặp giữa các tuần. Chúng ta đợi đủ 7 ngày cho **tất cả** user và đo primary là **có ≥1 yêu cầu thuê hợp lệ trong 7 ngày sau assignment**.

| Tuần assignment | A: thành công / user | A: tỷ lệ | B: thành công / user | B: tỷ lệ | Chênh B−A |
| --- | ---: | ---: | ---: | ---: | ---: |
| **W1** | **200 / 2.000** | **10,00%** | **270 / 2.000** | **13,50%** | **+3,50 pp** |
| **W2** | **220 / 2.000** | **11,00%** | **270 / 2.000** | **13,50%** | **+2,50 pp** |
| **W3** | **240 / 2.000** | **12,00%** | **260 / 2.000** | **13,00%** | **+1,00 pp** |
| **W4** | **260 / 2.000** | **13,00%** | **265 / 2.000** | **13,25%** | **+0,25 pp** |
| **Tổng** | **920 / 8.000** | **11,50%** | **1.065 / 8.000** | **13,3125%** | **+1,8125 pp** |

**Điểm thiết kế quyết định:** Mỗi tỷ lệ trên là **conversion trong bảy ngày đầu** của một **cohort gia nhập tuần đó**. Người W1 không được đo lại ở W2 trong bảng này. Vì vậy, W1 đến W4 là **calendar/cohort effect**, không phải quỹ đạo hiệu ứng trên cùng người theo tuần thứ nhất, thứ hai, thứ ba, thứ tư đã dùng B.

### 6.1. Bảng cho thấy gì?

- Tỷ lệ A tăng từ **10% lên 13%** theo các cohort lịch.
- Tỷ lệ B nằm trong khoảng **13%–13,5%**.
- Chênh lệch B−A giảm từ **+3,5 pp xuống +0,25 pp**.
- Tổng thể B cao hơn A **+1,8125 pp** trong bốn cohort.

**Quan sát:** hiệu ứng trung bình **trong 7 ngày đầu sau assignment** phụ thuộc tuần cohort, hoặc ít nhất ước lượng theo tuần khác nhau.

**Chưa thể khẳng định:** người dùng B mất hứng ở tuần thứ tư. Mỗi tuần là **nhóm người mới**, có thể khác nhau về nhu cầu, chiến dịch, thiết bị, giá và loại tài sản. Mẫu hình giảm chênh cũng có thể phản ánh việc **đối chứng A cải thiện** do thay đổi thị trường/seasonality hoặc yếu tố calendar tương tác với tính năng.

### 6.2. Hiệu ứng gộp không phải “hiệu ứng cuối kỳ”

Tỷ lệ gộp theo đúng mẫu số:

\[
\hat p_A=\frac{920}{8.000}=0{,}115=11{,}5\%.
\]

\[
\hat p_B=\frac{1.065}{8.000}=0{,}133125=13{,}3125\%.
\]

Hiệu tuyệt đối:

\[
\widehat\Delta_{\mathrm{pooled}}
=0{,}133125-0{,}115
=\boxed{0{,}018125=+1{,}8125\text{ pp}}.
\]

Lift tương đối so với A:

\[
\frac{0{,}133125-0{,}115}{0{,}115}
\approx\boxed{15{,}76\%}.
\]

Vì n mỗi arm của mỗi tuần bằng nhau, hiệu gộp cũng bằng trung bình không trọng số của bốn hiệu tuần:

\[
\frac{3{,}5+2{,}5+1{,}0+0{,}25}{4}
=\boxed{1{,}8125\text{ pp}}.
\]

Nếu tuần có kích thước khác nhau, **không** lấy trung bình đơn giản các hiệu theo tuần mà mặc định đó là ITT của toàn cohort. Cần xác định **phân phối quần thể đích**, trọng số và cách tổng hợp tỉ lệ phù hợp. Một thay đổi mix người dùng theo tuần có thể gây **Simpson's paradox**.

## 7. Tính đầu kỳ, cuối kỳ và độ suy giảm chênh lệch

Định nghĩa **early** = W1+W2, **late** = W3+W4. Đây là một cách phân đoạn để học thống kê; trong phân tích confirmatory, ranh giới cần được **chốt trước**.

### 7.1. Kết quả hai nửa thử nghiệm

**Early (W1+W2)**, mỗi arm 4.000 user:

\[
\hat p_{A,E}=\frac{200+220}{4.000}
=\boxed{10{,}5\%}.
\]

\[
\hat p_{B,E}=\frac{270+270}{4.000}
=\boxed{13{,}5\%}.
\]

\[
\widehat\Delta_E=13{,}5\%-10{,}5\%
=\boxed{+3{,}0\text{ pp}}.
\]

**Late (W3+W4)**, mỗi arm 4.000 user:

\[
\hat p_{A,L}=\frac{240+260}{4.000}
=\boxed{12{,}5\%}.
\]

\[
\hat p_{B,L}=\frac{260+265}{4.000}
=\boxed{13{,}125\%}.
\]

\[
\widehat\Delta_L
=13{,}125\%-12{,}5\%
=\boxed{+0{,}625\text{ pp}}.
\]

**Tương phản giữa hai chênh lệch** (late − early):

\[
\widehat\delta_{\mathrm{time}}
=\widehat\Delta_L-\widehat\Delta_E
=0{,}625-3{,}0
=\boxed{-2{,}375\text{ pp}}.
\]

Con số âm **−2,375 pp** mô tả việc chênh B−A nhỏ hơn ở những cohort lịch cuối. Đây là một dạng **tương tác treatment × calendar-period** theo dữ liệu, **không phải phép ước lượng trực tiếp mức suy giảm novelty trên cùng user**.

### 7.2. Khác biệt giữa hai p-value không phải kiểm định tương tác

Một lỗi diễn giải:

> “W1 có p<0,05, W4 có p>0,05; vậy hiệu ứng đã biến mất do novelty.”

Sai ở hai chỗ:

1. “Một tuần có ý nghĩa, tuần khác không” **không đủ** chứng minh hai hiệu ứng khác nhau. Cần ước lượng **\(\Delta_{W1}-\Delta_{W4}\)** hoặc hệ số **treatment × time** và bất định của tương phản ấy.
2. Cho dù chứng minh **hiệu ứng theo tuần khác**, vẫn chưa phân biệt được **novelty với mùa vụ, mix cohort, sự cố hoặc tracking drift**.

Thay vì xem bốn ngưỡng p-value rời rạc, cần báo **hiệu và CI theo từng tuần**, tương phản đầu–cuối hoặc kiểm định tương tác được định nghĩa hợp lý, cùng giới hạn suy luận.

### 7.3. Tính bất định cho chênh lệch gộp

Với bốn cohort **không trùng người**, randomization 1:1 đúng và kết quả Bernoulli độc lập theo user, một xấp xỉ sai số chuẩn **không gộp phương sai** của hiệu hai tỷ lệ:

\[
SE(\hat p_B-\hat p_A)
=\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+
\frac{\hat p_B(1-\hat p_B)}{n_B}
}.
\]

Thế \(n_A=n_B=8.000\):

\[
SE_{\mathrm{pooled}}
=\sqrt{
\frac{0{,}115(0{,}885)}{8.000}
+
\frac{0{,}133125(0{,}866875)}{8.000}
}
\approx\boxed{0{,}00521=0{,}521\text{ pp}}.
\]

Khoảng Wald hai phía 95%, chỉ để minh họa:

\[
\widehat\Delta_{\mathrm{pooled}}
\pm 1{,}96SE
\approx1{,}8125\pm1{,}0212\text{ pp},
\]

\[
\boxed{CI_{\mathrm{pooled}}\approx[+0{,}79;\ +2{,}83]\text{ pp}}.
\]

Đây là **bất định cho trung bình hiệu ứng trên quần thể cohort đang gộp** theo các giả định trên. Nó **không** bảo đảm lợi ích +1,8 pp tiếp tục trong tháng sau, hoặc hiệu ứng cuối kỳ tương đương hiệu ứng gộp.

### 7.4. Tương phản đầu–cuối và CI minh họa

Vì các cohort ở hai giai đoạn **không trùng user**, xấp xỉ phương sai của hiệu hai chênh lệch là:

\[
SE(\widehat\delta_{\mathrm{time}})
=
\sqrt{
SE(\widehat\Delta_E)^2+
SE(\widehat\Delta_L)^2
}.
\]

Với các tỷ lệ đã nêu:

\[
SE(\widehat\Delta_E)
=\sqrt{
\frac{0{,}105(0{,}895)+0{,}135(0{,}865)}{4.000}
}
\approx0{,}00726.
\]

\[
SE(\widehat\Delta_L)
=\sqrt{
\frac{0{,}125(0{,}875)+0{,}13125(0{,}86875)}{4.000}
}
\approx0{,}00747.
\]

\[
SE(\widehat\delta_{\mathrm{time}})
\approx\boxed{0{,}01042=1{,}042\text{ pp}}.
\]

Khoảng Wald 95%:

\[
CI_{\delta}
\approx-2{,}375\pm1{,}96(1{,}042)
\approx\boxed{[-4{,}42;\ -0{,}33]\text{ pp}}.
\]

Nếu tương phản được chốt trước và giả định mô hình/phân bổ đúng, khoảng minh họa này cung cấp bằng chứng về **khác biệt giữa hiệu ứng của hai giai đoạn cohort lịch**. Nếu cắt early/late **vì thấy đồ thị**, phải gọi là **phân tích khám phá**; multiplicity và tính chọn lựa có thể khiến khoảng 95% thông thường không còn mô tả đầy đủ quy trình đã làm.

**Không suy “có novelty” chỉ từ CI tương tác không chứa 0.** Tương tác là một kết quả thống kê; cơ chế cần bằng chứng khác.

## 8. Mùa vụ: so hai nhánh đồng thời, không chỉ nhìn sự đổi mức nền

Giả sử tuần lễ hoặc ngày trả lương làm nhu cầu thuê tăng ở tất cả user. Trong hai phiên bản cùng kỳ:

| Tuần | A conversion | B conversion | B−A |
| --- | ---: | ---: | ---: |
| Tuần bình thường | 10% | 11% | **+1 pp** |
| Tuần nhu cầu cao | 14% | 15% | **+1 pp** |

Ở đây **tỷ lệ của cả A và B cùng tăng 4 pp**, nhưng **chênh B−A không đổi**. Đó là một ví dụ baseline biến động mạnh theo calendar time trong khi hiệu quả tuyệt đối của B so A ổn định.

Ngược lại, nếu trong tuần nhu cầu cao A tăng 4 pp và B chỉ tăng 1 pp, **chênh lệch B−A thay đổi**. Khi đó có thể có **treatment × season interaction**, nhưng vẫn phải kiểm tra cơ cấu người dùng, đo lường và nguyên nhân thay thế.

### 8.1. Những nguồn mùa vụ cần lập bản đồ trước thử nghiệm

- **Ngày trong tuần:** cuối tuần so ngày thường; sự khác biệt thường liên quan hành vi tìm nhà/tài sản.
- **Giờ trong ngày/múi giờ:** người dùng ở nhiều khu vực có giờ cao điểm khác nhau.
- **Ngày lương, cuối tháng, đầu năm học, kỳ du lịch:** ảnh hưởng ngân sách và nguồn cung.
- **Lễ/tết và chiến dịch tiếp thị:** lưu ý những sự kiện **một lần** không đủ để gọi là pattern mùa vụ.
- **Nguồn cung và giá thay đổi theo kỳ:** inventory có thể tạo cấu trúc lịch.
- **Sự cố hệ thống hoặc phiên bản SDK:** không phải seasonality, cần audit riêng.

Không dùng đường trend đơn giản trên một tháng để chứng minh mùa vụ hàng năm. **Seasonality là mẫu hình có cấu trúc lặp hoặc căn cứ cơ chế theo lịch**; cần đủ chu kỳ hoặc bằng chứng lịch sử phù hợp, không chỉ hai điểm dữ liệu.

### 8.2. Randomization trong cùng strata lịch

Nếu có lý do trước khi chạy để nghi ngờ ảnh hưởng khác theo ngày trong tuần/thiết bị/khu vực, có thể:

1. Randomize A/B **đồng thời trong các strata hợp lệ**.
2. Đăng ký trước phân tích có hiệu ứng cố định theo tuần/strata và tương tác quan tâm.
3. Theo dõi balance/assignment trong từng strata, không chỉ tổng.
4. Dùng mô hình/ước lượng phù hợp với randomization scheme và correlation.

Đối chứng đồng thời giúp hạn chế **common shocks**, nhưng không tự loại trừ **shock tương tác khác nhau với B/A**, interference hoặc người ở hai nhánh bị theo dõi khác nhau.

## 9. Ví dụ 2: cùng cohort được đo lặp bốn tuần sau assignment

Đây là **một bộ dữ liệu giả định độc lập khác**, không cộng với ví dụ cohort gia nhập phần 6.

Tất cả **10.000 user được gán cùng ngày**, gồm 5.000 A và 5.000 B. Mỗi người được quan sát liên tục trong bốn tuần; outcome trong mỗi tuần là **có ≥1 yêu cầu hợp lệ trong riêng tuần đó**. Một người có thể có outcome =1 ở nhiều tuần, và số đếm mỗi tuần **không độc lập giữa các tuần**.

| Tuần kể từ assignment | A: user active / 5.000 | A rate | B: user active / 5.000 | B rate | B−A |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Tuần 1** | 500 | 10,0% | 700 | 14,0% | **+4,0 pp** |
| **Tuần 2** | 550 | 11,0% | 670 | 13,4% | **+2,4 pp** |
| **Tuần 3** | 600 | 12,0% | 650 | 13,0% | **+1,0 pp** |
| **Tuần 4** | 650 | 13,0% | 660 | 13,2% | **+0,2 pp** |

Dữ liệu tương thích với giả thuyết **lợi thế ban đầu của B giảm dần** trong cùng nhóm người theo thời gian. Nó gần hơn với câu hỏi “tác động có bền với tenure không?” so với bảng cohort mới từng tuần.

**Tuy nhiên**, vì tất cả user bắt đầu cùng ngày, **tuần thứ k kể từ assignment trùng hoàn toàn tuần lịch k**. Từ bảng này **không thể phân biệt** hiệu ứng tuổi sử dụng với cú sốc lịch hoặc sự điều chỉnh chung/khác nhau của thị trường trong cùng kỳ.

### 9.1. Không cộng các số user tuần như thể là unique 28-day conversions

Ví dụ nhóm A có \(500+550+600+650=2.300\) “user-week có hành động”, **không nhất thiết là 2.300 user duy nhất**. Một người có thể nằm trong cả bốn tử số. Tương tự B có \(700+670+650+660=2.680\) “user-week”.

Không tính \(2.300/5.000\) rồi gọi đó là “tỷ lệ user có request trong 28 ngày” nếu không có dữ liệu unique-user across weeks. Để tính outcome cộng dồn 28 ngày:

\[
Y_i^{(28d)}=
\mathbf 1(\text{user i có ≥1 request trong 28 ngày}).
\]

Cần dedup theo user trên toàn cửa sổ. Đối với hoạt động **bình quân số tuần có request/user**, có thể dùng tổng user-weeks / 5.000, nhưng estimand và phương sai khác.

### 9.2. Phương sai khi một user có nhiều tuần

Bốn tỷ lệ mỗi arm được tính từ **cùng 5.000 user**. Nếu so chênh B−A ở tuần 1 với tuần 4, phương sai của hiệu giữa hai chênh lệch phải xét **hiệp phương sai của kết quả trong cùng người**. Không cộng SE của các tuần như thể hai cohort độc lập.

Giải pháp có thể gồm:
- **Cluster bootstrap theo user_id**: lấy mẫu lại user, giữ **toàn bộ các tuần** của user ấy trong mỗi lần rút.
- **GEE** hoặc mô hình hồi quy với **cluster-robust SE theo user** khi điều kiện số cụm đủ và mô hình phù hợp.
- **Mixed-effects** với random intercept hoặc cấu trúc covariance thích hợp.
- **Randomization inference** dựa trên assignment theo user với thống kê được định nghĩa trước.

Dữ liệu tổng hợp số user active/tuần **không chứa cross-week overlap**, nên không đủ để tính chính xác covariance lặp. Cần dữ liệu user-level, không giả định các tuần độc lập chỉ vì có bốn dòng bảng.

## 10. Vì sao baseline, novelty và composition có thể trộn lẫn?

Ở ví dụ 1, A tăng từ 10% lên 13%, trong khi B gần 13%. Một diễn giải hấp dẫn là “B chỉ mới hấp dẫn đầu kỳ”. Nhưng các giả thuyết khác cần xem:

| Giả thuyết | Dấu hiệu cần điều tra | Kiểm tra bổ sung |
| --- | --- | --- |
| **Novelty của B** | Hiệu ứng giảm theo **exposure tenure** trong nhiều cohort gia nhập độc lập | So các nhóm cùng calendar time nhưng khác tenure; theo dõi đủ lâu |
| **Learning của A** | Người dùng đối chứng cải thiện theo thời gian vì hướng dẫn hoặc quen sản phẩm | Đánh giá các thay đổi khác đã triển khai với A |
| **Mùa vụ chung** | A/B cùng biến động theo ngày/tuần, không nhất thiết hiệu đổi | Vẽ A và B đồng thời; so chênh cùng kỳ |
| **Season × treatment** | B có phản ứng khác A trong ngày lương/lễ | Kiểm tra interaction đã định trước, nhiều chu kỳ |
| **Cohort mix** | Tuần cuối nhiều khách nhu cầu cao/mobile/khu vực khác | So balance theo tuần, chuẩn hóa cùng cấu trúc |
| **Supply/inventory shock** | Giá, tài sản còn trống, phản hồi nhà cung cấp thay đổi | Theo dõi nguồn cung và guardrails liên quan |
| **Tracking drift** | SDK mới, event schema thay đổi, B thiếu log hơn | Đối soát server và client, event parity, A/A |
| **Delayed outcome** | Cohort cuối chưa đủ thời gian chuyển đổi | Cố định horizon, maturity và as-of |
| **Random variation** | Mẫu ít, CI theo tuần rộng; trend không ổn định | CI, interaction, pre-specified pooling |
| **Attrition/selection** | Chỉ giữ active user khiến nhóm cuối khác | ITT trên assignment gốc, audit missingness |

**Bằng chứng cơ chế** đòi hỏi loại trừ hoặc lượng hóa những giải thích cạnh tranh quan trọng. Một đường trend giảm là điểm khởi đầu để đặt giả thuyết, không phải nhãn chẩn đoán hoàn chỉnh.


## 11. Kiểm định time-varying treatment effect: phải kiểm tra tương tác trực tiếp

Để đánh giá chênh lệch B−A có khác giữa các giai đoạn không, một cách tiếp cận là mô hình outcome theo **arm, time và arm × time**. Với kết quả nhị phân user-level:

\[
Y_i\sim\operatorname{Bernoulli}(p_i),\qquad
\operatorname{logit}(p_i)
=\beta_0+\beta_ZZ_i+\gamma_{w(i)}
+\delta_{w(i)}Z_i.
\]

Trong đó:
- \(Z_i=1\) nếu user được gán B, 0 nếu A.
- \(w(i)\) là tuần lịch/cohort mà user được gán.
- \(\gamma_w\) mô tả thay đổi baseline theo tuần trên thang log-odds.
- \(\delta_w\) mô tả **tương tác của treatment với tuần**, cũng trên thang log-odds.

Đây là mô hình **cohort tuần độc lập** trong ví dụ 1. Hệ số logistic đo thay đổi **log-odds**, không tự là chênh lệch **điểm phần trăm**. Để trả lời câu hỏi kinh doanh trên thang pp, hãy trình bày **estimated marginal probabilities** \(p_{B,w}\) và \(p_{A,w}\), rồi tính:

\[
\Delta_w=p_{B,w}-p_{A,w}.
\]

Có thể kiểm định giả thuyết **không có tương tác trên thang log-odds** bằng một phép so mô hình có/không có `arm × week`, với giả định phù hợp và kế hoạch phân tích. Nhưng khi câu hỏi chính là **khác nhau về risk difference**, nên trực tiếp ước lượng **tương phản risk differences theo tuần**; không đánh đồng “không có tương tác trên log-odds” với “không có tương tác trên risk difference”, vì hai thang không tương đương.

### 11.1. Tương phản tuyến tính trên thang điểm phần trăm

Nếu có hai giai đoạn early và late, một estimand trên thang tỷ lệ là:

\[
\delta =
[P(Y=1\mid B,L)-P(Y=1\mid A,L)]
-
[P(Y=1\mid B,E)-P(Y=1\mid A,E)].
\]

Kết quả ví dụ 1 là **−2,375 pp**. Để làm kiểm định xác nhận, cần chốt cách chia giai đoạn, loại metric, kỹ thuật CI và số kiểm định trước khi phân tích. Nếu chia vì thấy đường gãy, đó là **exploratory**.

### 11.2. Khi đo lặp cùng user

Nếu dùng ví dụ 2, mỗi user xuất hiện bốn lần. Một mô hình có thể gồm **user-specific random intercept** hoặc phân tích **marginal repeated outcomes** với cấu trúc tương quan, chẳng hạn GEE, SE theo user hoặc cluster bootstrap. **Không** dùng hồi quy coi 40.000 user-week trong hai nhánh là 40.000 người độc lập.

Nếu mục tiêu là **tác động dài hạn lên số lần request**, cần định nghĩa chính sách can thiệp liên tục, tình trạng đổi treatment, missing theo thời gian và cơ chế retention. Không dùng một hệ số tuyến tính duy nhất để mô tả đường ảnh hưởng rõ ràng là phi tuyến mà không kiểm tra.

### 11.3. Continuous time và spline

Tác động có thể không đổi tuyến tính qua bốn tuần. Khi có đủ dữ liệu, có thể dùng:
- **Factor tuần** cho các khoảng cụ thể, dễ diễn giải.
- **Spline** của thời gian và tương tác arm × spline cho đường cong mềm.
- **Hierarchical partial pooling theo cohort/tuần** nếu nhiều nhóm có n nhỏ.
- **Bayesian time-varying effects** nếu có prior phù hợp, với posterior predictive check và đánh giá ngoài mẫu.

Nhưng càng linh hoạt càng dễ **overfit dao động** nếu số tuần ít. Nếu có chỉ bốn điểm, không nên tuyên bố chính xác “novelty hết ở ngày 17” từ một đường spline đẹp.

## 12. Cohort composition và Simpson's paradox theo thời gian

Một xu hướng A/B gộp có thể đổi khi **người dùng của các tuần khác nhau** về nhu cầu, thiết bị, độ tuổi tài khoản, khu vực, inventory hoặc nguồn tuyển. Randomization tốt **trong mỗi tuần** giúp so sánh A/B ở tuần đó; nhưng nếu quần thể W1 khác W4, **tác động trung bình theo tuần** có thể khác vì hiệu ứng thật dị biệt theo nhóm, không phải vì tenure.

Ví dụ minh họa độc lập với bảng phần 6:

| Phân khúc trước treatment | A conversion | B conversion | Hiệu B−A |
| --- | ---: | ---: | ---: |
| **Khách mới** | 8% | 12% | **+4 pp** |
| **Khách quay lại** | 20% | 21% | **+1 pp** |

Nếu trong **tuần đầu**, mỗi arm có **80% khách mới** và **20% khách quay lại**, hiệu ứng tổng theo cơ cấu chung là:

\[
\Delta_{W1}=0{,}8(4)+0{,}2(1)
=\boxed{+3{,}4\text{ pp}}.
\]

Nếu ở **tuần sau**, mỗi arm có **20% khách mới** và **80% khách quay lại**:

\[
\Delta_{W2}=0{,}2(4)+0{,}8(1)
=\boxed{+1{,}6\text{ pp}}.
\]

**Hiệu ứng ở từng phân khúc không đổi**, nhưng hiệu ứng trung bình giảm **1,8 pp** vì composition thay đổi. Không có cơ sở gọi xu hướng này là novelty: trong mỗi nhóm, hiệu ứng được giả định ổn định.

### 12.1. Chuẩn hóa theo cơ cấu quần thể tham chiếu

Để so “cùng một loại quần thể” qua các tuần, có thể định nghĩa tỷ trọng tham chiếu \(w(c)\) cho các phân khúc \(c\) **trước treatment** và tính:

\[
\Delta_w^{std}
=\sum_c w(c)
\left[
E(Y\mid B,w,c)-E(Y\mid A,w,c)
\right].
\]

Nếu tham chiếu là 50% khách mới và 50% quay lại, cả hai tuần trong ví dụ có:

\[
\Delta^{std}=0{,}5(4)+0{,}5(1)
=\boxed{+2{,}5\text{ pp}}.
\]

Sự chuẩn hóa cho biết phần thay đổi do **mix của các phân khúc đã đo**. Nhưng nó:
- Không chứng minh các nhóm bên trong không có sự khác biệt chưa đo.
- Có thể ngoại suy nếu một tuần **không có nhóm đủ dữ liệu** trong vài tầng (positivity).
- Không được chọn trọng số sau khi thấy kết quả chỉ nhằm làm xu hướng đẹp.
- Cần phương sai/CI phù hợp với quy trình chuẩn hóa và thiết kế randomization.

### 12.2. Tỷ lệ aggregate và hiệu ứng heterogeneity khác nhau

Nếu randomization giữa A/B không cân trong một tầng theo tuần (do lỗi hoặc dao động), **chênh gộp** còn có thể khác vì **mẫu A/B có cơ cấu không giống nhau** ngay trong tuần. Cần kiểm tra balance theo arm × week, không chỉ đầu vào toàn kỳ.

Đồng thời, nếu các nhóm được chọn **sau treatment** (ví dụ “người đã click”), việc chuẩn hóa theo nhóm đó không tự là điều chỉnh confounder hợp lệ; nó có thể đưa selection/collider bias vào phân tích.

## 13. Đo lợi ích lâu dài: không chỉ nhìn conversion tuần đầu

Một tính năng có thể tăng hành vi khám phá tuần đầu nhưng không cải thiện kết quả dài hạn; ngược lại, tính năng cần học có thể chậm phát huy lợi ích. Thiết kế nên có scorecard với thời gian và vai trò rõ:

| Metric | Horizon | Vai trò | Lưu ý suy luận |
| --- | --- | --- | --- |
| **7-day user conversion** | 0–7 ngày sau assignment | Primary ngắn hạn hoặc secondary | Không là 28-day effect |
| **28-day unique user conversion** | 0–28 ngày | Đo lợi ích dài hơn | Cần user duy nhất và đủ trưởng thành |
| **Weekly request-active user rate** | Tuần tuổi 1, 2, 3, 4 | Đánh giá tính bền theo tuần | Repeated outcomes cần variance theo user |
| **Requests per assigned user** | 28 ngày | Mức hoạt động tích lũy | Phân phối lệch, nhiều 0 và heavy tail |
| **Confirmed requests** | Thời hạn xác nhận cụ thể | Kiểm tra chất lượng downstream | Cửa sổ trưởng thành dài hơn |
| **Support-ticket user rate** | 7/28 ngày | Guardrail | Đau thương có thể đến muộn |
| **Crash/latency theo kỳ** | Theo ngày/thiết bị | Guardrail kỹ thuật | Giám sát liên tục có ngưỡng an toàn |
| **Retention/return visit** | Tuần 2–4 | Secondary hoặc primary tùy mục tiêu | Không lọc chỉ người có hoạt động ban đầu |

Nếu primary chính thức là **7-day conversion**, không tùy tiện đổi sang **28-day conversion** sau khi thấy tuần cuối yếu. Nếu ngay từ đầu mục tiêu là tác động bền vững, cần định nghĩa **primary dài hạn hoặc co-primary/gatekeeping** phù hợp với cỡ mẫu và multiplicity.

### 13.1. Survivorship và “chỉ giữ người còn dùng app”

Giả sử ở tuần 4 chỉ còn 40% người A và 50% người B mở app. Nếu tính conversion **trong số người còn hoạt động**, nhóm còn lại bị chọn lọc sau treatment, nên so kết quả có thể không phản ánh ITT cho mọi người đã randomize. Cần xem **retention là một outcome**, không mặc định nó là điều kiện mẫu số.

Đối với metric nhị phân tuần 4 theo ITT, người không hoạt động có thể đóng góp 0 **nếu nguồn xác minh không có request và quy tắc outcome cho phép**. Nhưng **mất tracking** không phải kết quả 0 đã biết; cần đối soát và phân tích thiếu dữ liệu. Trường hợp outcome bị kiểm duyệt hoặc user không thể được theo dõi, phải nêu giả định.

### 13.2. Rủi ro dài hạn ngoài conversion

Sản phẩm có thể làm số yêu cầu tăng nhưng chất lượng thấp, nhà cung cấp quá tải, tỷ lệ hủy tăng hoặc người dùng khó chịu sau vài tuần. Các guardrail quan trọng có thể cần theo dõi dài hơn primary. Không cho phép “novelty tăng click” bù lại sự cố an toàn rõ ràng.

## 14. Checklist data QA trước khi kết luận tác động theo thời gian

Trước bất kỳ phép phân tích tuần/tenure nào, cần kiểm tra:

| Hạng mục | Câu hỏi cụ thể | Lỗi dễ gây nhầm novelty |
| --- | --- | --- |
| **Assignment identity** | Một user có đổi A/B giữa tuần không? | Treatment status drift |
| **SRM theo tuần** | Số user A/B trong mỗi cohort có hợp tỷ lệ phân bổ? | Cơ cấu nhóm bất thường |
| **Eligibility** | Có loại user sau khi thấy hành vi/kết quả? | Selection bias |
| **Metric version** | Có đổi điều kiện request hợp lệ giữa tuần không? | Đứt gãy định nghĩa |
| **Event-time vs ingest-time** | Log đến muộn có được backfill đúng kỳ? | Cuối kỳ trông kém giả |
| **Observation maturity** | Cửa sổ 7/28 ngày đã hoàn tất cho cả hai nhánh? | Cohort cuối kém do censored |
| **Timestamp/timezone** | Cùng chuẩn UTC/local và ngày nửa mở? | Sai week boundary |
| **Source parity** | SDK/server ghi nhận giống nhau giữa A/B? | Treatment×time giả |
| **ID dedup** | Một người nhiều request/session có bị nhân dòng? | n và tỷ lệ sai |
| **User mix** | Device, vùng, traffic channel thay đổi giữa cohort? | Composition effect |
| **Inventory/marketing** | Nguồn cung, chiến dịch, giá, chính sách có đổi? | Calendar shock/interaction |
| **Guardrail** | Ticket/crash/latency có tăng trong một kỳ? | Thời gian tác hại không đồng bộ |
| **Interference** | Hai nhánh cùng tranh nguồn cung/đặt lịch? | Spillover |
| **Data snapshot** | Có đủ phiên bản dữ liệu và query để tái lập? | Kết quả thay mỗi lần xem |

**Dấu hiệu “đường hiệu ứng đổi” phải được đặt cạnh dữ liệu chất lượng nguồn**. Một thay đổi ở tracking SDK đúng ngày W3 có thể tạo đường gãy rõ rệt mà không có thay đổi hành vi sản phẩm.

### 14.1. Kiểm tra giả thuyết âm/đầu vào không chịu tác động

Nếu treatment chỉ thay giao diện tìm kiếm từ W1, một metric **được ghi trước assignment** không thể bị gây ra bởi treatment về mặt thời gian. Nếu phân tích thấy các biến nền được ghi trước assignment **đổi khác nhau giữa nhánh theo tuần**, đó là dấu hiệu cần kiểm tra selection, phân bổ, chuẩn hóa thời gian hoặc lỗi số mẫu.

Không có khác biệt có ý nghĩa thống kê ở baseline **không bảo đảm** randomization hoàn hảo; cần đánh giá toàn bộ quá trình và SRM, không chỉ vài p-value balance.

## 15. Phân tích tuần và nhiều lần xem: tránh “săn” xu hướng có ý nghĩa

Xem kết quả theo W1, W2, W3, W4 giúp phát hiện mẫu hình. Nhưng nếu sau khi thấy đường giảm, nhóm thử hàng chục cách chia early/late, chọn biến thể cho CI không chứa 0 rồi trình bày như phân tích định trước, false-positive và sự tự tin sai sẽ tăng.

### 15.1. Pre-registration cho tính bền

Trong kế hoạch phân tích cần xác định:
- **Primary outcome và horizon**, ví dụ 28-day unique user conversion.
- **Các contrast thời gian quan tâm**, ví dụ W1–W2 so W3–W4 hoặc tuổi 0–7 ngày so 21–28 ngày.
- **Cửa sổ đủ trưởng thành**, mẫu số và tiêu chuẩn loại test account.
- **Method**: difference in proportions, interaction regression, cluster bootstrap hoặc randomization inference.
- **Multiplicity** cho nhiều cohort/time contrasts và subgroup.
- **Quy tắc dừng/guardrails**, các lần interim look nếu có.
- **Ngưỡng lợi ích bền vững có ý nghĩa kinh doanh**, chẳng hạn cận dưới CI late-stage của \(\Delta\) phải cao hơn giá trị đã chốt.

Không dùng “W4 không còn ý nghĩa” để suy **hiệu ứng thật =0**: dữ liệu W4 có thể thiếu power. Muốn đánh giá hiệu ứng đã **nhỏ tới mức không đáng kể**, nên định nghĩa **equivalence/non-inferiority/sustained-benefit margin** và kiểm tra bằng khoảng tin cậy phù hợp.

### 15.2. Chiếu chart hằng ngày và phân tích confirmatory là hai việc khác

Giám sát liên tục để phát hiện lỗi tracking và guardrail có hại là cần thiết. Nhưng **dừng thử nghiệm ngay khi đường primary có p<0,05** có thể làm sai mức lỗi loại I nếu dùng phương pháp fixed-horizon bình thường.

Nếu cần kết luận ở nhiều thời điểm, dùng phương pháp sequential/group-sequential hoặc confidence sequences phù hợp được đăng ký trước. Không thay chúng bằng việc tính lại cùng một khoảng Wald 95% mỗi ngày.

### 15.3. Phân biệt exploratory và confirmatory trong báo cáo

Một cách ghi đúng:

> “Sau khi kiểm tra đồ thị, nhóm nhận thấy chênh B−A theo tuần giảm. Phân tích early/late được thực hiện để **khám phá**, nên cần xác minh lại trên cohort hoặc thử nghiệm tiếp theo trước khi gán đó là cơ chế novelty.”

Một kết quả khám phá có thể rất hữu ích để thiết kế nghiên cứu, nhưng không tự nâng thành bằng chứng xác nhận chỉ vì công thức thống kê có vẻ chuẩn.


## 16. Thiết kế xác minh novelty, mùa vụ và độ bền của hiệu ứng

Không phải thử nghiệm nào cũng đủ dữ liệu để tách cơ chế. Cách đáng tin nhất thường là **bổ sung thiết kế thực nghiệm** thay vì chỉ tăng số tham số trong mô hình.

### 16.1. Enrollment phân kỳ có randomization đồng thời

Một thiết kế hữu ích:

- Giữ **A là đối chứng đồng thời** trong mỗi tuần.
- Cho các user mới đủ điều kiện gia nhập theo **nhiều đợt assignment**.
- Theo dõi mỗi user theo cả **calendar week** và **weeks since assignment**, giữ ID xuyên suốt.
- Trong một calendar week, có các user thuộc **nhiều tenure khác nhau**.
- Bảo đảm cách phân bổ A/B và hệ thống đo không thay đổi giữa các đợt.
- Có đủ overlap giữa các ô **calendar × tenure × arm** để phân biệt hiệu ứng, không chỉ 1–2 quan sát.

Ví dụ trong calendar week 4 có:
- Người được gán trong tuần 4, tenure≈tuần 1.
- Người được gán trong tuần 3, tenure≈tuần 2.
- Người được gán trong tuần 2, tenure≈tuần 3.
- Người được gán trong tuần 1, tenure≈tuần 4.

Nếu lợi thế B giảm **theo tenure** ở nhiều cohort, kể cả khi so người có tenure khác nhau **trong cùng tuần lịch**, giả thuyết novelty/habituation được ủng hộ hơn so với chỉ nhìn đường calendar. Tuy nhiên khác biệt về **cohort tuyển người, attrition và sự thích nghi chung của thị trường** vẫn phải xét.

### 16.2. Randomize lịch triển khai khi hợp lệ

Nếu sản phẩm và vận hành cho phép, có thể randomize **thời điểm nhận quyền dùng B** giữa các nhóm, trong khi giữ một đối chứng tương ứng. Đó là một dạng thiết kế **staggered rollout** hoặc **randomized rollout**.

Điểm mạnh là thời điểm bắt đầu dùng không hoàn toàn phụ thuộc nhu cầu người dùng. Nhưng thiết kế này cần:
- Định nghĩa estimand: tác động của **được cho truy cập B tại mốc nào**, hoặc tác động **đã dùng B k tuần**.
- Kiểm soát mốc lịch và thời gian kể từ assignment.
- Tránh nhiễm chéo: user không được tự chuyển sang B sớm hoặc bị quay lại A không theo kế hoạch.
- Xét carryover và không đảo A/B tùy tiện nếu hành vi học tập không thể hoàn tác.
- Cân nhắc spillover nếu marketplace có nguồn cung chung và người B làm thay đổi trải nghiệm A.

Không phải mọi sản phẩm có thể randomize thời điểm một cách đạo đức hoặc khả thi. Cần phối hợp với chủ sở hữu sản phẩm và nhóm an toàn.

### 16.3. Long-term holdout và test dài hơn

Một **holdout đối chứng duy trì đủ lâu**, với đo outcome/guardrails nhất quán, có thể cho biết hiệu ứng có còn sau vài chu kỳ hành vi không. Nhưng nếu B đã rollout toàn bộ rồi chỉ giữ nhóm người dùng có thể phục hồi sau can thiệp, cần xác định rõ lịch sử exposure/carryover.

Giữ holdout không miễn trừ việc kiểm tra:
- User churn và outcome mất theo kỳ.
- Sự thay đổi cách định nghĩa event.
- Các chiến dịch hoặc policy đặc biệt.
- Tác động marketplace/interference.
- Power đủ để đánh giá phần hiệu ứng muộn.

### 16.4. Phân biệt tác động "thời gian kể từ assignment" với "thời gian kể từ first use"

**ITT theo assignment** thường là estimand rõ cho chính sách bật feature. **Hiệu ứng theo first use** có thể hữu ích để giải thích cơ chế nhưng dễ bị **self-selection**: user dùng ngay thường có nhu cầu cao hơn user chưa dùng. Nếu muốn ước lượng causal effect của actual use hoặc tenure of use, cần thiết kế khuyến khích/điều kiện hóa có kiểm soát và giả định nhận diện riêng.

Trong báo cáo nên ghi rõ: “Theo tenure kể từ **assignment**” hay “Theo tenure kể từ **lần nhìn thấy tính năng**”. Không tráo hai khái niệm khi vẽ biểu đồ.

## 17. Python: tái tạo bốn cohort độc lập và khoảng tin cậy

Đoạn mã sau là **ví dụ tự chứa** dùng Python 3, pandas, NumPy và matplotlib. Mỗi hàng đầu vào đại diện **một cohort tuần với hai arm và số user riêng**, không có user bị đếm lại ở tuần khác. Nó tính:
- Tỷ lệ A/B và hiệu B−A theo tuần.
- Chênh gộp tất cả cohort.
- Chênh early và late.
- Tương phản late−early với SE cho **các cohort độc lập**.
- Biểu đồ hai tỷ lệ song song và biểu đồ hiệu theo tuần.

Mọi số liệu đều **được khai báo ngay trong code**, không đọc từ nguồn bên ngoài.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from math import sqrt


# Mỗi cohort là nhóm user mới, không trùng user giữa tuần.
df = pd.DataFrame({
    "week": ["W1", "W2", "W3", "W4"],
    "n_A": [2000, 2000, 2000, 2000],
    "success_A": [200, 220, 240, 260],
    "n_B": [2000, 2000, 2000, 2000],
    "success_B": [270, 270, 260, 265],
})

assert len(df) == 4
assert (df["success_A"] <= df["n_A"]).all()
assert (df["success_B"] <= df["n_B"]).all()
assert (df[["n_A", "n_B"]] > 0).all().all()
assert df["week"].is_unique

df["p_A"] = df["success_A"] / df["n_A"]
df["p_B"] = df["success_B"] / df["n_B"]
df["delta"] = df["p_B"] - df["p_A"]
df["se_delta"] = np.sqrt(
    df["p_A"] * (1 - df["p_A"]) / df["n_A"]
    + df["p_B"] * (1 - df["p_B"]) / df["n_B"]
)
df["ci_low"] = df["delta"] - 1.96 * df["se_delta"]
df["ci_high"] = df["delta"] + 1.96 * df["se_delta"]

print(
    df[["week", "p_A", "p_B", "delta", "ci_low", "ci_high"]]
    .to_string(index=False)
)


def rate_difference(counts: pd.DataFrame):
    """Gộp các cohort USER KHÔNG TRÙNG, mỗi user chỉ có 1 outcome."""
    n_a = int(counts["n_A"].sum())
    n_b = int(counts["n_B"].sum())
    a = int(counts["success_A"].sum())
    b = int(counts["success_B"].sum())

    p_a, p_b = a / n_a, b / n_b
    delta = p_b - p_a
    se = sqrt(
        p_a * (1 - p_a) / n_a
        + p_b * (1 - p_b) / n_b
    )
    return {
        "n_A": n_a, "n_B": n_b,
        "p_A": p_a, "p_B": p_b,
        "delta": delta, "se": se,
        "low": delta - 1.96 * se,
        "high": delta + 1.96 * se,
    }


overall = rate_difference(df)
early = rate_difference(df.iloc[:2])
late = rate_difference(df.iloc[2:])

time_contrast = late["delta"] - early["delta"]
# Được phép cộng phương sai ở đây vì hai giai đoạn KHÔNG
# có user trùng nhau trong dữ liệu GIẢ ĐỊNH này.
time_contrast_se = sqrt(early["se"]**2 + late["se"]**2)
time_contrast_ci = (
    time_contrast - 1.96 * time_contrast_se,
    time_contrast + 1.96 * time_contrast_se,
)

print("OVERALL:", overall)
print("EARLY:", early)
print("LATE:", late)
print("LATE minus EARLY:", time_contrast)
print("Interaction-like CI:", time_contrast_ci)

# Các mốc tính bằng tay.
assert np.isclose(overall["p_A"], 0.115)
assert np.isclose(overall["p_B"], 0.133125)
assert np.isclose(overall["delta"], 0.018125)
assert np.isclose(early["delta"], 0.03)
assert np.isclose(late["delta"], 0.00625)
assert np.isclose(time_contrast, -0.02375)
assert overall["low"] > 0
assert time_contrast_ci[1] < 0  # Theo xấp xỉ của ví dụ.

# Đồ thị tỷ lệ A và B theo TUẦN GIA NHẬP.
fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(df["week"], df["p_A"] * 100, marker="o", label="A")
ax.plot(df["week"], df["p_B"] * 100, marker="o", label="B")
ax.set_xlabel("Tuần assignment / calendar cohort")
ax.set_ylabel("7-day user conversion (%)")
ax.set_title("Cohort mới mỗi tuần, cùng 7 ngày sau assignment")
ax.legend()
plt.tight_layout()
plt.show()

# Đồ thị chênh B-A và CI theo cohort, không gán nhãn novelty.
fig, ax = plt.subplots(figsize=(8, 4))
ax.errorbar(
    df["week"],
    df["delta"] * 100,
    yerr=1.96 * df["se_delta"] * 100,
    fmt="o-",
    capsize=4,
)
ax.axhline(0, linestyle="--")
ax.set_xlabel("Tuần assignment")
ax.set_ylabel("B - A (điểm phần trăm)")
ax.set_title("Hiệu ứng 7-day theo calendar cohort")
plt.tight_layout()
plt.show()
~~~

### 17.1. Kết quả cần đối chiếu

| Giá trị | Kết quả số học |
| --- | ---: |
| A gộp | **920/8.000 = 11,5%** |
| B gộp | **1.065/8.000 = 13,3125%** |
| B−A gộp | **+1,8125 pp** |
| CI gộp theo Wald, giả định độc lập | Khoảng **[+0,79; +2,83] pp** |
| B−A early | **+3,0 pp** |
| B−A late | **+0,625 pp** |
| Late−early | **−2,375 pp** |
| CI tương phản, độc lập giữa cohort | Khoảng **[−4,42; −0,33] pp** |

Đây là **con số kỳ vọng theo phép tính được trình bày**, không phải khẳng định người học đã chạy code trong môi trường thật. Biểu đồ hiển thị hai nhánh riêng và chênh lệch để tránh “B tăng/giảm” bị nhầm với “hiệu ứng B−A đổi”.

### 17.2. Khi nào code này không hợp lệ?

- Nếu **cùng user** được đưa vào W1 và W2, cộng phương sai early và late như thể độc lập là sai.
- Nếu randomize ở cấp **chi nhánh**, số dòng user không phải số đơn vị randomization.
- Nếu có outcome thiếu khác nhau giữa nhánh hoặc cohort chưa trưởng thành, tỷ lệ đã gộp có thể bias.
- Nếu W1–W4 là bốn lần xem lại cùng cohort, **không** dùng code kiểu independent-cohort này.
- Nếu phân bổ B khác nhau theo tuần và target population cần weighting riêng, cần chỉ rõ estimand.
- Nếu phân đoạn early/late được tạo **sau khi xem biểu đồ**, CI không tự kiểm soát tính chọn lựa và nhiều so sánh.

### 17.3. Code trong dự án thật cần thêm gì?

Kiểm tra uniqueness `user_id` trên toàn kỳ, `assigned_at`, assignment arm, cửa sổ outcome đủ trưởng thành, ingestion lag, event source, các biến cohort và chỉ số guardrail. Không nhân bản một user thành nhiều hàng vì nhiều request. Với biểu đồ tenure của cùng user, phải xây **longitudinal panel** và dùng inference theo user, không tái sử dụng cùng công thức independence.

## 18. R: tính chênh gộp và tương tác early−late

Ví dụ này dùng **base R**; không cần package ngoài. Mỗi hàng là một tuần cohort gồm user A/B **khác nhau giữa các tuần**.

~~~r
cohorts <- data.frame(
  week = c("W1", "W2", "W3", "W4"),
  n_A = rep(2000L, 4),
  success_A = c(200L, 220L, 240L, 260L),
  n_B = rep(2000L, 4),
  success_B = c(270L, 270L, 260L, 265L)
)

stopifnot(
  nrow(cohorts) == 4L,
  all(cohorts$success_A <= cohorts$n_A),
  all(cohorts$success_B <= cohorts$n_B),
  all(cohorts$n_A > 0L),
  all(cohorts$n_B > 0L)
)

cohorts$p_A <- cohorts$success_A / cohorts$n_A
cohorts$p_B <- cohorts$success_B / cohorts$n_B
cohorts$delta <- cohorts$p_B - cohorts$p_A

print(cohorts[, c("week", "p_A", "p_B", "delta")])


difference_ci <- function(d) {
  n_A <- sum(d$n_A)
  n_B <- sum(d$n_B)
  p_A <- sum(d$success_A) / n_A
  p_B <- sum(d$success_B) / n_B
  delta <- p_B - p_A
  se <- sqrt(
    p_A * (1 - p_A) / n_A +
    p_B * (1 - p_B) / n_B
  )
  c(
    p_A = p_A,
    p_B = p_B,
    delta = delta,
    se = se,
    ci_low = delta - 1.96 * se,
    ci_high = delta + 1.96 * se
  )
}

overall <- difference_ci(cohorts)
early <- difference_ci(cohorts[1:2, , drop = FALSE])
late <- difference_ci(cohorts[3:4, , drop = FALSE])

# Vì early và late gồm user KHÔNG TRÙNG, ta cộng phương sai.
time_diff <- unname(late["delta"] - early["delta"])
time_se <- sqrt(
  unname(early["se"])^2 +
  unname(late["se"])^2
)
time_ci <- c(
  low = time_diff - 1.96 * time_se,
  high = time_diff + 1.96 * time_se
)

print(overall)
print(early)
print(late)
print(time_ci)

stopifnot(
  abs(unname(overall["p_A"]) - 0.115) < 1e-12,
  abs(unname(overall["p_B"]) - 0.133125) < 1e-12,
  abs(unname(overall["delta"]) - 0.018125) < 1e-12,
  abs(unname(early["delta"]) - 0.03) < 1e-12,
  abs(unname(late["delta"]) - 0.00625) < 1e-12,
  abs(time_diff + 0.02375) < 1e-12,
  unname(time_ci["high"]) < 0
)

# Binomial GLM: kiểm tra tương tác trên THANG LOG-ODDS.
# Đây là phân tích bổ sung, không thay hiệu risk difference ở trên.
long <- data.frame(
  week = factor(
    rep(cohorts$week, each = 2),
    levels = cohorts$week
  ),
  arm = factor(
    rep(c("A", "B"), times = 4),
    levels = c("A", "B")
  ),
  n = rep(2000L, 8),
  success = c(
    200L, 270L,
    220L, 270L,
    240L, 260L,
    260L, 265L
  )
)

fit_without_interaction <- glm(
  cbind(success, n - success) ~ arm + week,
  data = long, family = binomial()
)
fit_with_interaction <- glm(
  cbind(success, n - success) ~ arm * week,
  data = long, family = binomial()
)

# Likelihood-ratio comparison; diễn giải theo giả định mô hình.
print(anova(
  fit_without_interaction,
  fit_with_interaction,
  test = "Chisq"
))

matplot(
  1:4,
  100 * cbind(cohorts$p_A, cohorts$p_B),
  type = "b", pch = c(1, 16), lty = 1,
  xlab = "Tuần cohort",
  ylab = "7-day user conversion (%)"
)
legend(
  "topleft",
  legend = c("A", "B"),
  pch = c(1, 16), lty = 1, bty = "n"
)
~~~

**Chú ý:** Model có `arm * week` ở đây có đủ tham số để mô tả tám ô trong dữ liệu gộp; cần kiểm tra inference và mục tiêu so sánh khi dùng thật. Kiểm định chi-square về tương tác **trên log-odds** không trực tiếp kiểm tra chênh risk difference theo pp. Việc một hệ số tương tác có p nhỏ cũng **không định danh nguyên nhân** như novelty hoặc seasonality.

### 18.1. Không dùng mã R trên bảng user-week lặp mà không sửa thiết kế

Trong một bảng repeated theo user, `glm` ở trên mặc định xem outcome độc lập có điều kiện theo các covariate đưa vào. Cần phương pháp tính covariance lặp theo user/cụm hoặc mô hình cho panel. Một user có bốn tuần không phải bốn user độc lập. Nếu muốn dùng `cluster bootstrap`, hãy lấy mẫu **các user**, giữ nguyên toàn bộ dòng của mỗi user, không bootstrap bốn tuần riêng lẻ.

## 19. Một báo cáo thực hành nên trình bày thời gian thế nào?

Thay vì chỉ một đường **cumulative B−A**, nên có một bộ biểu đồ nhất quán:

1. **A và B theo calendar cohort** trên cùng trục: cho thấy baseline từng arm và môi trường chung.
2. **B−A và CI theo calendar cohort**: trực tiếp trả lời tác động thay đổi theo tuần nào.
3. **B−A theo tenure/exposure age** nếu có thiết kế và dữ liệu panel phù hợp: quan sát hiệu ứng bền khi người dùng ở tuổi sử dụng khác nhau.
4. **Heatmap calendar time × tenure × arm** hoặc bảng hai chiều khi enrollment phân kỳ, kèm n từng ô.
5. **Composition và QA theo tuần**: tỷ lệ khách mới, thiết bị, khu vực, n A/B, maturity và missingness.
6. **Guardrails theo tuần/tenure**: xác định rủi ro xuất hiện muộn hoặc tập trung ở một cohort.

### 19.1. Quy tắc vẽ số liệu

- Trục y phải ghi **rate (%), lift (%) hay difference (pp)**.
- Nếu có CI, nêu rõ **loại CI, đơn vị mẫu và giả định độc lập**.
- Cửa sổ “7-day conversion” phải tính đồng nhất cho mọi cohort; **không** ghép nó với “conversion trong 2 ngày” vì dữ liệu chưa trưởng thành.
- Mỗi điểm nên có **n riêng theo arm**, không chỉ đường tỷ lệ.
- Phân biệt tuần **assignment**, tuần **của event**, và tuần **kể từ exposure** trong tiêu đề/nhãn.
- Tránh đường trơn quá mức trên bốn điểm hoặc mở trục y tùy ý để tạo ấn tượng hiệu ứng “biến mất”.

### 19.2. Bản ghi giả thuyết giải thích

Sau phần biểu đồ, nên viết một bảng ngắn:

| Quan sát | Giả thuyết | Bằng chứng ủng hộ/đối nghịch | Kiểm tra tiếp |
| --- | --- | --- | --- |
| B−A giảm giữa cohort W1 và W4 | Novelty | Cùng user không được theo dõi trong bảng cohort; **chưa đủ** | Dữ liệu tenure, staggered enrollment |
| A tăng rõ qua các tuần | Seasonality hoặc mix | Cả baseline và marketing có thể thay đổi | Lịch chiến dịch, composition, baseline lịch sử |
| Chênh khác khi xem khách mới | Heterogeneous treatment effect | Có thể do mix hoặc tương tác thật | Pre-treatment strata, interaction, CI |
| Ticket tăng ở tuần cuối | Tác hại trễ | Guardrail hiện diện dù primary còn dương | QA ticket, mức độ, quy trình an toàn |

Mỗi giả thuyết cần được trình bày là **đã xác minh**, **còn khả dĩ** hoặc **không phù hợp với dữ liệu**, tránh nhãn nguyên nhân mang tính khẳng định khi chỉ có một đường trend.


## 20. Quy trình phân tích từ dữ liệu A/B tới khuyến nghị

### Bước 1 — Chốt mục tiêu và metric

Viết rõ “muốn tối ưu **7-day user conversion** của cohort mới” hay “muốn giữ lợi ích **trên cùng user suốt 28 ngày**”. Cùng một đồ thị theo tuần có thể trả lời hai câu khác nhau tùy outcome.

Chốt:
- Primary, secondary, guardrails; định nghĩa numerator/denominator.
- ITT theo assignment hay một estimand khác.
- Đơn vị randomization và target population.
- Ngưỡng lợi ích tối thiểu và ngưỡng hại không chấp nhận.
- Horizon và phân tích thời gian đăng ký trước.

### Bước 2 — Xây timeline và hai đồng hồ

Với mỗi user có: `user_id`, `arm`, `assigned_at`, `first_exposed_at` nếu đáng tin, `event_time` của outcome, trạng thái đủ quan sát, `calendar_week` và `weeks_since_assignment`.

Vẽ sơ đồ ai có thể xuất hiện ở **tuần lịch** nào, ở **độ tuổi exposure** nào. Kiểm tra calendar và tenure có đồng tuyến tuyệt đối không; nếu có, **không tuyên bố đã tách hai ảnh hưởng**.

### Bước 3 — QA theo arm và cohort trước khi tính p-value

Kiểm tra SRM, n per arm, identity, dedup, tracking parity, ingested-late outcomes, cohort maturity, missingness, feature rollout, thay đổi điều kiện eligibility và các sự kiện ngoại sinh quan trọng.

**Nếu nguồn khác nhánh hoặc cohort chưa trưởng thành, dừng diễn giải thống kê và sửa nguồn trước.**

### Bước 4 — Mô tả A, B và B−A cùng lúc

Xuất bảng cho mỗi cohort:
- n đủ điều kiện, tử số, tỷ lệ của A/B.
- Chênh tuyệt đối B−A trên thang **pp**.
- CI phù hợp và cỡ mẫu.
- Guardrail/secondary theo cùng định nghĩa thời gian.
- Các covariate tiền treatment quan trọng để kiểm tra mix.

Không vẽ mỗi đường B mà bỏ A. Tăng hoặc giảm trong B đơn thuần có thể do seasonality tác động lên cả hai nhánh.

### Bước 5 — Đánh giá tương tác được đăng ký

Với cohort độc lập, so chênh early/late theo thiết kế và tính CI cho **hiệu giữa hai chênh lệch**. Với repeated user-week, chọn covariance/cluster inference theo user. Không suy từ “tuần 1 significant, tuần 4 không significant”.

### Bước 6 — Phân biệt cơ chế và các giả thuyết cạnh tranh

Lập danh mục novelty, learning, seasonality, composition, tracking drift, inventory shocks và missingness. Dùng evidence ngoài bảng chính khi có: lịch rollout, marketing, cấu trúc cohort, logs hệ thống, retention, thời điểm exposure thật. Gắn mức độ tin cậy cho từng giả thuyết.

### Bước 7 — Kiểm tra tính bền và rủi ro

Đánh giá primary dài hạn nếu đã lên kế hoạch; guardrails và tác động ở nhóm được ưu tiên. Không để một hiệu ứng đầu kỳ dương che biến cố bất lợi muộn.

### Bước 8 — Quyết định hoặc thiết kế bước xác minh

Có thể chọn một trong ba kết luận:

1. **Đủ bằng chứng triển khai có kiểm soát:** lợi ích phù hợp horizon và margin đã chốt; guardrails ổn; nguồn QA; rủi ro time variation không phá điều kiện triển khai.
2. **Chưa đủ bằng chứng bền vững:** early dương nhưng late không đủ độ chính xác hoặc kết quả khác theo time, cần holdout/staggered enrollment/đo dài hơn.
3. **Không triển khai hoặc dừng vì rủi ro:** có hại trên guardrails, nguồn lỗi nghiêm trọng hoặc tác động late không đáp ứng điều kiện chấp nhận.

**Một “không đủ bằng chứng” không đồng nghĩa chứng minh hiệu ứng bằng 0.** Cần nêu cả điều biết được và điều chưa biết.

## 21. Bài tập thực hành: ba mẫu hình thời gian khác nhau

*Tất cả dữ liệu trong các tình huống A, B, C là giả định **độc lập với nhau** và độc lập với ví dụ xuyên suốt phần 6. Không cộng dồn các bộ số hoặc đổi định nghĩa outcome giữa các tình huống.*

### Tình huống A — Cohort mới theo ba tuần lịch

Một thử nghiệm giao diện tìm kiếm nhận **2.000 user mới mỗi tuần**, phân bổ 1:1, và chỉ theo dõi outcome “có ≥1 yêu cầu hợp lệ trong **7 ngày đầu sau assignment**”. Không có user trùng giữa tuần, và mọi cohort đã đủ 7 ngày theo dõi.

| Tuần assignment | A: thành công / 1.000 | B: thành công / 1.000 |
| --- | ---: | ---: |
| W1 | **120 / 1.000** | **160 / 1.000** |
| W2 | **140 / 1.000** | **155 / 1.000** |
| W3 | **150 / 1.000** | **150 / 1.000** |

**Câu hỏi:**

1. Tính tỷ lệ A/B và chênh B−A theo từng tuần (pp).
2. Tính tổng tỷ lệ gộp và chênh B−A cả ba cohort. Có được gọi chênh gộp là **hiệu ứng W3** không?
3. Gộp W1+W2 thành early, W3 thành late. Tính \(\Delta_E\), \(\Delta_L\) và \(\Delta_L-\Delta_E\).
4. Bảng này có trực tiếp chứng minh novelty **giảm khi người dùng sử dụng giao diện lâu hơn** không? Vì sao?
5. Nếu người W3 chưa trưởng thành đủ 7 ngày, một dashboard coi user chưa tạo request là thất bại sẽ gây nguy cơ gì?
6. Nêu hai giả thuyết khác novelty có thể giải thích xu hướng và một phép kiểm tra cho từng giả thuyết.

### Tình huống B — Cùng user được đo lại qua ba tuần

Một bộ số **khác** gồm 2.000 A và 2.000 B đều được gán cùng ngày. User có thể tạo request ở nhiều tuần; outcome mỗi tuần là **có ≥1 request riêng trong tuần đó**.

| Tuần kể từ assignment | A: user có request / 2.000 | B: user có request / 2.000 |
| --- | ---: | ---: |
| Tuần 1 | **200** | **270** |
| Tuần 2 | **230** | **265** |
| Tuần 3 | **240** | **250** |

**Câu hỏi:**

7. Tính chênh B−A theo từng tuần.
8. Vì sao \(200+230+240=670\) **không phải số user duy nhất** có request trong 21 ngày ở A?
9. Vì sao không được xem ba chênh lệch tuần là độc lập khi tính CI cho thay đổi tuần 1 → tuần 3?
10. Do mọi người được gán cùng ngày, khả năng tách calendar time khỏi tenure như thế nào? Đề xuất một cải thiện thiết kế.

### Tình huống C — Calendar seasonality và composition

**C1.** Trong tuần bình thường, A=8%, B=9%. Tuần nhu cầu cao sau đó A=12%, B=13%. Hãy tính chênh B−A của cả hai tuần và giải thích vì sao “cả A/B cùng tăng” không tự chứng minh treatment effect tăng.

**C2.** Ở một thử nghiệm khác, hiệu ứng B−A **ổn định trong từng phân khúc trước treatment**: khách mới **+4 pp**, khách quay lại **+1 pp**. Tuần đầu gồm 60% khách mới và 40% quay lại; tuần sau gồm 20% mới và 80% quay lại ở cả hai arm. Hãy tính hiệu ứng trung bình theo cơ cấu từng tuần và sau khi chuẩn hóa cả hai tuần về 50%/50%.

**C3.** Khi kết quả early có p<0,05 nhưng kết quả late có p>0,05, phát biểu nào đúng hơn?

- **A:** “Đã chứng minh novelty hết sau giai đoạn đầu.”
- **B:** “Cần trực tiếp ước lượng tương tác/tương phản giữa hai hiệu ứng cùng CI, kiểm tra power và các cơ chế thay thế.”

Giải thích lựa chọn.

## 22. Lời giải tự đối chiếu và cách đọc kết quả

### Đáp án tình huống A

**1. Tỷ lệ/chênh theo tuần.**

| Tuần | A | B | B−A |
| --- | ---: | ---: | ---: |
| W1 | 12% | 16% | **+4,0 pp** |
| W2 | 14% | 15,5% | **+1,5 pp** |
| W3 | 15% | 15% | **0,0 pp** |

**2. Kết quả gộp.** A có \(120+140+150=410\) thành công trên 3.000 user:

\[
p_A=\frac{410}{3.000}
=\boxed{13{,}6667\%\text{ (xấp xỉ)}}.
\]

B có \(160+155+150=465\) thành công trên 3.000 user:

\[
p_B=\frac{465}{3.000}=\boxed{15{,}5\%}.
\]

Hiệu:

\[
\Delta_{\mathrm{pooled}}
=\frac{465-410}{3.000}
=\frac{55}{3.000}
\approx\boxed{+1{,}8333\text{ pp}}.
\]

Đây là hiệu ứng bình quân trong **ba cohort** trên mẫu số tương ứng, **không phải** hiệu ứng W3, nơi chênh quan sát bằng 0 pp.

**3. Early/late.**

Early gồm W1+W2, mỗi arm 2.000 user:

\[
p_{A,E}=\frac{120+140}{2.000}=13\%,
\]

\[
p_{B,E}=\frac{160+155}{2.000}=15{,}75\%.
\]

\[
\Delta_E=15{,}75\%-13\%
=\boxed{+2{,}75\text{ pp}}.
\]

Late là W3: \(15\%-15\%=\boxed{0\text{ pp}}\).

\[
\Delta_L-\Delta_E=0-2{,}75
=\boxed{-2{,}75\text{ pp}}.
\]

Đây là chênh lệch theo **cohort lịch**, không phải đo lặp cùng người.

**4. Novelty?** **Chưa.** Mỗi người chỉ có kết quả trong **7 ngày đầu sau assignment**. Các tuần lịch có nhóm user khác nhau; không có thông tin một user đã dùng B 1, 2, 3 tuần thay đổi ra sao. Cần dữ liệu tenure hoặc thiết kế enrollment phân kỳ có đủ overlap.

**5. Cohort chưa trưởng thành.** Nếu user W3 mới có 1–3 ngày theo dõi mà được tính 0 khi chưa request, tỷ lệ W3 có thể bị giảm giả tạo hoặc thiên lệch khác nhánh. Cần chốt cohort mature, cùng horizon và ingestion grace cho A/B.

**6. Giả thuyết khác và kiểm tra.** Ví dụ:
- **Mùa vụ/common shock:** xem tỷ lệ đối chứng A qua các kỳ, lịch chiến dịch, nguồn cung và dữ liệu lịch sử.
- **Composition:** so tỷ lệ khách mới, thiết bị, khu vực, nhu cầu trước treatment; chuẩn hóa theo cơ cấu tham chiếu hợp lệ.
- **Tracking drift:** đối soát server với client, metric version và tỷ lệ missing theo nhánh/tuần.
- **Random variation:** tính CI và kiểm định interaction thay vì suy từ bốn điểm.

Chỉ cần nêu **hai** cơ chế có kiểm tra cụ thể.

### Đáp án tình huống B

**7. Chênh theo tuần cùng user.**

- Tuần 1: \(270/2.000-200/2.000=13{,}5\%-10\%=\boxed{+3{,}5\text{ pp}}\).
- Tuần 2: \(265/2.000-230/2.000=13{,}25\%-11{,}5\%=\boxed{+1{,}75\text{ pp}}\).
- Tuần 3: \(250/2.000-240/2.000=12{,}5\%-12\%=\boxed{+0{,}5\text{ pp}}\).

**8. Đếm unique.** Một user có thể tạo request ở cả ba tuần và đóng góp ba lần cho số `user-week`. Tổng \(670\) là **số lượt user-week có request**, không phải số user độc lập có request trong 21 ngày. Cần dedup trên toàn horizon để lấy user conversion 21 ngày.

**9. Tính SE.** Các tuần dùng lại **cùng 2.000 user mỗi arm**; outcome trong user tương quan, nên covariance giữa tỷ lệ theo tuần không mặc nhiên bằng 0. Cần dữ liệu user-level để cluster bootstrap theo user, GEE/mixed model hoặc randomization inference phù hợp.

**10. Hai đồng hồ.** Tất cả user được gán cùng ngày, nên **tuổi exposure và tuần lịch trùng nhau**; không thể tách một đường giảm do tenure khỏi shock lịch tương tác theo B chỉ từ dữ liệu này. Thiết kế nhiều **cohort gán ở các thời điểm khác nhau** với đối chứng đồng thời, đủ user ở các ô calendar × tenure và theo dõi lặp sẽ giúp đánh giá, dù vẫn cần kiểm tra composition/missingness.

### Đáp án tình huống C

**C1.** Tuần bình thường: \(9\%-8\%=\boxed{+1\text{ pp}}\). Tuần nhu cầu cao: \(13\%-12\%=\boxed{+1\text{ pp}}\). Baseline cả A/B tăng 4 pp, **hiệu ứng chênh tuyệt đối không đổi**. Đây là ví dụ calendar variation **không đồng nghĩa effect variation**.

**C2.** Tuần đầu:

\[
0{,}6(4)+0{,}4(1)=\boxed{+2{,}8\text{ pp}}.
\]

Tuần sau:

\[
0{,}2(4)+0{,}8(1)=\boxed{+1{,}6\text{ pp}}.
\]

Chuẩn hóa cùng tham chiếu 50%/50%:

\[
0{,}5(4)+0{,}5(1)
=\boxed{+2{,}5\text{ pp}}
\]

cho **cả hai tuần**. Hiệu ứng trong từng phân khúc được giả định không đổi; xu hướng gộp khác nhau vì cơ cấu quần thể thay đổi, không chứng minh novelty.

**C3.** Đúng là **B**. Hai p-value khác trạng thái vượt ngưỡng chưa phải kiểm định của **hiệu giữa hai hiệu ứng**. Cần ước lượng tương tác/contrast trực tiếp, phương sai đúng cấu trúc lặp/cụm, xem power và các giả thuyết thay thế. Cho dù interaction rõ, vẫn chưa xác định nó là novelty.

### Bài học từ ba tình huống

Ba bảng đều có thể hiển thị **đường B−A giảm dần**, nhưng câu hỏi và giới hạn hoàn toàn khác:
- **Cohort mới:** hiệu ứng khác nhau giữa những nhóm người ở các tuần lịch khác nhau.
- **Cùng cohort lặp:** hiệu ứng theo tenure quan sát trong người đã theo dõi, nhưng đồng tuyến với calendar nếu cùng ngày khởi động.
- **Composition hoặc seasonality:** đường gộp thay đổi do môi trường hoặc tỷ trọng nhóm, dù hiệu ứng trong phân khúc/giá trị chênh tuyệt đối có thể không đổi.

Chỉ khi hiểu **đơn vị, hai đồng hồ và cơ chế quan sát** mới có thể xem nên chạy tiếp thử nghiệm nào.

## 23. Checklist đọc hiệu ứng A/B thay đổi theo thời gian

- [ ] Đã nêu quyết định kinh doanh và horizon **ngắn hạn/dài hạn**.
- [ ] Primary, secondary, guardrails và mức lợi ích/hại chấp nhận được được chốt.
- [ ] Estimand là ITT theo assignment hay một loại tác động khác, không tráo sau khi xem số.
- [ ] Randomization unit và analysis unit được xác định.
- [ ] Có một assignment ổn định cho mỗi user hoặc cấu trúc cluster tương ứng.
- [ ] Phân biệt rõ **calendar time** với **exposure/assignment age**.
- [ ] Cột tuần được ghi là **assignment week**, **event week** hay **tenure week**.
- [ ] Cửa sổ 7/28 ngày tính từ mốc thích hợp, nhất quán giữa A/B.
- [ ] Chỉ phân tích cohort đã trưởng thành hoặc có phương pháp censoring thích hợp.
- [ ] Không coi outcome thiếu do tracking là 0 đã xác minh.
- [ ] Đã đối soát assignment, identity, dedup, event source, timezone và metric version.
- [ ] Đã kiểm tra sample ratio mismatch và balance theo **arm × week**.
- [ ] Có số n, tử số và tỷ lệ cho **A và B riêng theo từng cohort**.
- [ ] Có biểu đồ **B−A cùng CI** chứ không chỉ một đường B.
- [ ] Hiệu gộp được tính từ đúng mẫu số và mục tiêu quần thể.
- [ ] Không gọi hiệu gộp bốn tuần là “hiệu ứng tuần cuối”.
- [ ] Đã xác định user có xuất hiện ở nhiều tuần hay không.
- [ ] Nếu cùng user lặp, CI/SE xét covariance theo user hoặc cụm.
- [ ] Không cộng số user-week có action để gọi là unique 28-day conversion.
- [ ] Đã kiểm tra calendar seasonality, ngày trong tuần, marketing, nguồn cung và sự cố.
- [ ] Đã kiểm tra composition theo phân khúc **trước treatment** và overlap khi chuẩn hóa.
- [ ] Không chuẩn hóa theo nhóm được chọn bởi hành vi sau treatment mà gọi là ITT.
- [ ] Phân biệt tác động thay đổi theo tuần với **nguyên nhân novelty/learning**.
- [ ] Nếu calendar và tenure đồng tuyến, không tuyên bố mô hình đã tách chúng.
- [ ] Không kết luận hai hiệu ứng khác nhau chỉ vì một p<0,05 và một p>0,05.
- [ ] Tương tác/contrast được kiểm tra **trực tiếp** và ở thang phù hợp với estimand.
- [ ] Phân tích thời gian chọn sau khi xem dữ liệu được đánh dấu **exploratory**.
- [ ] Có kế hoạch multiplicity, fixed-horizon hoặc sequential inference nếu cần.
- [ ] Không gọi late p>0,05 là bằng chứng late effect chính xác bằng 0.
- [ ] Có guardrails theo thời gian và quy trình dừng khi có hại nghiêm trọng.
- [ ] Có cân nhắc enrollment phân kỳ, long-term holdout hoặc thử nghiệm xác nhận.
- [ ] Báo cáo có as-of, snapshot, code version, metric definition, số người/cụm và giới hạn.
- [ ] Kết luận nêu rõ **quan sát, giả thuyết cơ chế chưa xác minh, hành động tiếp theo**.

**Ghi nhớ:** Khi kết quả A/B thay đổi theo thời gian, điều đầu tiên cần hỏi không phải “đây có phải novelty?” mà là **“tuần nào, của ai, được đo theo đồng hồ nào, và có cùng mẫu số/đơn vị hay không?”**. Một chênh lệch giảm dần có thể là novelty, learning, seasonality, composition, sai đo lường hoặc dao động ngẫu nhiên. Trong DATA_ANALYTICS, hãy đọc cả hai nhánh, kiểm tra tương tác đúng thiết kế, xác minh dữ liệu và đánh giá lợi ích bền vững cùng guardrails trước khi khuyến nghị triển khai.
