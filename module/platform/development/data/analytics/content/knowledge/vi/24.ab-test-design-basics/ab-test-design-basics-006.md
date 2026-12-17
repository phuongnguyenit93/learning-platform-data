# Đánh giá nhiễm chéo, spillover và tính độc lập giữa các đơn vị

## 1. Vì sao A/B test ngẫu nhiên hóa vẫn có thể bị nhiễm?

Trong **DATA_ANALYTICS**, A/B test thường là công cụ đáng tin để đánh giá một thay đổi sản phẩm: ví dụ thêm khối gợi ý vào giao diện tìm sản phẩm, đổi thứ tự kết quả hoặc cải tiến bước thanh toán. Nhóm phát triển phân ngẫu nhiên người dùng vào **Control (A)** hoặc **Treatment (B)**, rồi so tỷ lệ booking confirmed. Tuy nhiên, có nhãn A/B trong cơ sở dữ liệu **không tự bảo đảm** thí nghiệm được thực thi đúng như thiết kế.

Một người được **gán A** vẫn có thể thấy giao diện B do đăng nhập bằng thiết bị khác, lỗi feature flag hoặc cache. Một người **được gán B** có thể không thấy tính năng vì không tải tới vị trí hiển thị. Người ở B có thể đặt hết một sản phẩm tồn kho giới hạn, khiến người ở A không còn hàng để đặt. Hoặc hệ thống gán theo phiên, trong khi một khách có năm phiên, làm năm dòng dữ liệu bị coi như năm người độc lập.

Ba khái niệm cần tách rành mạch:

- **Nhiễm chéo (cross-contamination/crossover):** nhánh thực tế được tiếp xúc không nhất quán với nhánh được gán, hoặc một đơn vị nhận cả hai biến thể trái thiết kế.
- **Spillover/interference:** can thiệp lên một đơn vị ảnh hưởng đến kết quả của **đơn vị khác**, kể cả khi không ai trực tiếp thấy sai biến thể.
- **Không độc lập giữa các quan sát:** nhiều dòng hoặc nhiều người dùng có outcome phụ thuộc nhau, ví dụ nhiều phiên của một khách, người trong cùng cửa hàng hoặc một thị trường. Điều này có thể làm **sai số chuẩn bị đánh giá thấp** nếu phân tích như các dòng độc lập.

Ba vấn đề có thể cùng tồn tại nhưng **không phải một**. Đánh giá A/B nghiêm túc cần xác định chúng ngay từ khâu thiết kế, theo dõi trong triển khai và xử lý trong phân tích. Bài học này giúp biến câu hỏi kinh doanh thành kế hoạch kiểm tra có thể tái lập bằng Python hoặc R, rồi đưa khuyến nghị có căn cứ thay vì chỉ nhìn p-value.

Sau bài học, bạn có thể xác định đơn vị gán và phân tích, tính tỷ lệ crossover, phân biệt ITT với as-treated, thiết kế phép kiểm tra spillover và phụ thuộc, kiểm tra SRM/identity, ước lượng độ bất định đúng đơn vị, và lập biên bản quyết định **tiếp tục, sửa triển khai, phân tích với cảnh báo hoặc dừng thử nghiệm**.

## 2. Hợp đồng A/B test cho ví dụ xuyên suốt

Tình huống **giả định phục vụ đào tạo**: nền tảng đặt thuê thử một khối gợi ý sản phẩm mới nhằm tăng xác suất booking confirmed trong bảy ngày sau lần đủ điều kiện đầu tiên.

| Thành phần | Quy ước đã chốt |
| --- | --- |
| Đơn vị được randomize | **Người dùng canonical_user_id**, được gán một lần và giữ nhánh ổn định |
| Nhánh A / Z=0 | Không bật khối gợi ý mới |
| Nhánh B / Z=1 | Bật khối gợi ý mới theo một phiên bản được định nghĩa |
| Thời điểm gán t0 | Trước lần đầu người dùng có thể tiếp xúc thay đổi |
| Đơn vị phân tích chính | Một người dùng đủ điều kiện, một outcome nhị phân/người |
| Outcome Y | Có ít nhất **một booking confirmed trong 7 ngày** kể từ t0 |
| Cửa sổ chốt | Chỉ phân tích cohort đã đủ 7 ngày và nguồn confirmed hoàn tất |
| Tỷ lệ phân bổ dự kiến | **50% A – 50% B** |
| Quy mô giả định | **8.000 người**, 4.000 người được gán mỗi nhánh |
| Biến tiếp xúc D | **D=1** nếu hệ thống ghi nhận khối gợi ý thực sự được hiển thị hợp lệ trước outcome |
| Estimand chính | **Intention-to-treat (ITT): tác động của chính sách được gán B thay vì A**, trong cơ chế phân bổ và triển khai đã xác định |

Trong ví dụ tính tay ban đầu, giả sử người dùng độc lập, **không có spillover**, mọi outcome đủ thời gian và assignment đúng. Những giả định này **chỉ phục vụ minh họa công thức**; các phần sau chỉ ra cách kiểm tra chúng trên thử nghiệm thật.

Chọn **user** thay vì event làm đơn vị randomization vì một người có thể truy cập nhiều phiên. Nếu muốn biết liệu hiển thị gợi ý có tăng **số booking trên mỗi phiên**, đó là một outcome và estimand khác; không thể tự thay mẫu số người bằng phiên mà giữ nguyên cách suy luận.

## 3. Bảng phân loại nhanh: nhiễm chéo, spillover và phụ thuộc

| Hiện tượng | Dấu hiệu | Nó làm hỏng điều gì? | Hướng xử lý |
| --- | --- | --- | --- |
| **Crossover A→B** | canonical_user_id gán A nhưng có exposure B | Phân biệt assignment với treatment nhận thật; làm yếu tương phản tiếp xúc | Kiểm tra flag, caching, identity; giữ phân tích ITT theo gán gốc |
| **Không tuân thủ B→không thấy** | Gán B nhưng không có exposure hợp lệ | Chênh tiếp xúc hai nhánh giảm | Xác định khả năng đủ điều kiện tiếp xúc, kiểm tra logging |
| **Đơn vị thấy cả A và B** | Một user có nhiều variant trong cùng experiment | Consistency và tính ổn định của giao diện | Audit ở cấp user, khóa assignment, loại trừ test account theo quy tắc trước |
| **Spillover qua tồn kho** | B đặt hết hàng chung, A mất cơ hội booking | Outcome của A phụ thuộc assignment của B | Randomize theo cụm cung–cầu phù hợp hoặc thiết kế saturation |
| **Spillover qua chia sẻ** | Người B gửi link hoặc lời mời cho người A | Treatment lan qua mạng liên hệ | Xác định network, exposure mapping, cluster design |
| **Nhiều dòng/người** | Một user có nhiều phiên/event nhưng bị coi là nhiều quan sát | SE và mẫu số sai; có thể đếm trùng thành công | Gom về user hoặc dùng phân tích lặp với cluster SE phù hợp |
| **Nhiều người chung cửa hàng/market** | Outcome cùng biến động vì stock/giá/sự kiện | Phụ thuộc theo cụm, ít đơn vị độc lập | Cluster assignment hoặc suy luận theo cụm/thiết kế |
| **Chạy thử nghiệm chồng lớp** | Một tính năng khác can thiệp cùng bước checkout | Hiệu ứng tương tác/can thiệp ngoài thiết kế | Ghi lớp experiment và thiết kế factorial/holdout nếu cần |

Đừng dùng một “tỷ lệ nhiễm chung” để che lấp khác biệt cơ chế. Ví dụ, **một control không nhìn thấy B** vẫn có thể bị spillover do **tồn kho chung**; dashboard exposure không phát hiện được tình huống đó.

## 4. Khung potential outcomes và giả định không interference

Với kết quả tiềm năng của người dùng i, ký hiệu:

\[
Y_i(1)=\text{kết quả nếu i được gán chính sách B},
\qquad
Y_i(0)=\text{kết quả nếu i được gán A}.
\]

Trong mô hình A/B thông thường, kết quả của i chỉ phụ thuộc **gán của chính i**, không phụ thuộc assignment của người khác. Đó là phần **no interference** của giả định SUTVA (*Stable Unit Treatment Value Assumption*). Phần còn lại là treatment cần có **phiên bản đủ rõ**: “B” không thể lúc là màn hình khác, lúc lại là thuật toán gợi ý khác mà không ghi nhận.

Với **interference**, phải viết tổng quát hơn:

\[
Y_i(\mathbf Z)=Y_i(Z_i,Z_{-i}),
\]

trong đó \(\mathbf Z\) là vector gán của toàn bộ các đơn vị có thể ảnh hưởng tới i. Nếu người khác được B làm thay đổi mức tồn kho mà i có thể mua, thì \(Y_i\) phụ thuộc \(Z_{-i}\). Hai ký hiệu \(Y_i(1),Y_i(0)\) đơn giản **không còn đủ để mô tả mọi trạng thái của hệ thống**.

**Không thể quan sát đồng thời** hai trạng thái phản thực của cùng người trong cùng bối cảnh. Ngẫu nhiên hóa giúp nhận diện một số **tác động trung bình** dưới thiết kế và giả định phù hợp; nó **không làm mất** nhiễm tiếp xúc, spillover hoặc sai cấu trúc phương sai.

Lưu ý: nếu randomize cá thể độc lập trong môi trường có interference, chênh lệch theo assignment **vẫn có thể mang ý nghĩa của một hiệu ứng biên phụ thuộc chính sách gán**, nhưng **không tự là tác động của triển khai B cho toàn bộ hệ thống**. Cần xác định lại estimand và phương pháp phương sai.

## 5. Assignment, exposure và outcome: ba sự kiện khác nhau

Ký hiệu:

\[
Z_i=\begin{cases}1&\text{gán B}\\0&\text{gán A}\end{cases},
\qquad
D_i=\begin{cases}1&\text{thấy B hợp lệ}\\0&\text{không thấy B}\end{cases},
\qquad Y_i\in\{0,1\}.
\]

Một hệ thống tốt nên ghi riêng:

1. **Assignment event:** canonical_user_id, experiment_id, assigned_variant, assigned_at, randomization_unit, bucket/version và eligibility tại t0.
2. **Exposure event:** variant thực render, exposed_at, surface, client/app version, context/experiment layer và điều kiện hợp lệ.
3. **Outcome event:** booking_id, confirmed_at, user_id, cửa sổ outcome, deduplication và trạng thái nguồn dữ liệu.

**Assignment không đồng nghĩa exposure.** Một người gán B có thể rời phiên trước khi khối gợi ý xuất hiện. **Exposure không đồng nghĩa engagement:** nhìn thấy khối gợi ý khác với click vào nó. Click xảy ra **sau assignment**, nên dùng click để định nghĩa treatment có thể tạo **post-treatment selection bias**.

Một người gán A nhưng thấy B do lỗi flag là **crossover**; một người gán B nhưng không thấy B có thể là **không tuân thủ triển khai** hoặc đơn giản **không có cơ hội render**. Cần phân biệt **lỗi hệ thống** với **cơ chế người dùng không tiếp xúc** trước khi chọn biện pháp sửa.

## 6. Dữ liệu giả định: 8.000 người được gán, hai mức exposure

Đây là một bảng **tổng hợp giả định đã đối soát ở grain người dùng**. Bốn ô phân loại người dùng theo assignment Z và exposure D, mỗi người chỉ nằm ở **một ô** và có đúng một outcome:

| Nhánh được gán Z | Thực tế D | Người dùng | Confirmed 7 ngày | Tỷ lệ confirmed |
| --- | --- | ---: | ---: | ---: |
| **A (0)** | **Không thấy B (0)** | **3.800** | **760** | **20%** |
| **A (0)** | **Có thấy B (1)** | **200** | **60** | **30%** |
| **B (1)** | **Không thấy B (0)** | **600** | **120** | **20%** |
| **B (1)** | **Có thấy B (1)** | **3.400** | **1.020** | **30%** |
| **Tổng** |  | **8.000** | **1.960** | **24,5%** |

Đối soát theo assignment:

- **A:** \(3.800+200=4.000\) người, \(760+60=820\) confirmed.
- **B:** \(600+3.400=4.000\) người, \(120+1.020=1.140\) confirmed.
- Tổng \(820+1.140=\mathbf{1.960}\), tổng người = \(4.000+4.000=\mathbf{8.000}\).

Theo exposure:

- Thấy B: \(200+3.400=\mathbf{3.600}\) người, \(60+1.020=\mathbf{1.080}\) confirmed.
- Không thấy B: \(3.800+600=\mathbf{4.400}\) người, \(760+120=\mathbf{880}\) confirmed.

**Đây không phải bằng chứng thực nghiệm** về bất kỳ sản phẩm cụ thể nào. Bảng được dựng có chủ ý để minh họa sai khác giữa so sánh theo assignment và theo exposure. Không coi các tỷ lệ của bốn ô là xác suất nhân quả đã được chứng minh.

## 7. Chẩn đoán mức độ nhiễm chéo

Trong bảng giả định:

\[
\text{Control contamination}
=P(D=1\mid Z=0)
=\frac{200}{4.000}
=\boxed{5\%}.
\]

\[
\text{Treatment non-exposure}
=P(D=0\mid Z=1)
=\frac{600}{4.000}
=\boxed{15\%}.
\]

Tỷ lệ exposure:

\[
P(D=1\mid Z=1)=85\%,
\qquad
P(D=1\mid Z=0)=5\%.
\]

**Tương phản exposure do assignment tạo ra** là:

\[
\Delta_D=85\%-5\%=\boxed{80\ \text{điểm phần trăm}}.
\]

Nghĩa là chính sách được gán B làm nhánh B **có exposure cao hơn nhánh A 80 đpt**, theo thống kê mô tả. Đơn vị là **điểm phần trăm**, không phải “80% người dùng đã nhiễm”.

Khi báo tỷ lệ nhiễm, cần đặt cạnh nhau:

| Chỉ báo | Giá trị | Cần điều tra |
| --- | ---: | --- |
| A nhưng thấy B | **200/4.000 = 5%** | Sai flag, phiên bị cache, identity, test account? |
| B nhưng không thấy B | **600/4.000 = 15%** | Không có cơ hội render, chưa tới component, lỗi tải? |
| Chênh exposure B−A | **80 đpt** | Contrast có đủ lớn so kỳ vọng thiết kế? |
| Người thấy **cả hai** biến thể | Chưa xác định từ bảng gộp | Cần lịch sử exposure **theo user, timestamp** |
| Spillover qua tồn kho/mạng | Chưa đo | Cần dữ liệu network, stock hoặc cụm ảnh hưởng |

**Không thể suy tỷ lệ “thấy cả A và B” từ bảng chỉ có D=1/0** nếu D chỉ ghi “từng thấy B”. Muốn audit mixed variants, phải có **log render của cả A và B theo user**, không được suy diễn từ bảng tổng hợp.

## 8. Phân tích chính theo ITT: giữ nhánh được gán ban đầu

Với một RCT gán đúng ở cấp người và **không interference** theo mô hình đơn giản, phép so sánh chính thường là **intention-to-treat (ITT)**:

\[
\widehat{\Delta}_{ITT}
=\widehat P(Y=1\mid Z=1)
-\widehat P(Y=1\mid Z=0).
\]

Từ bảng:

\[
\widehat p_B=\frac{1.140}{4.000}=\mathbf{28,5\%},
\qquad
\widehat p_A=\frac{820}{4.000}=\mathbf{20,5\%},
\]

\[
\boxed{
\widehat{\Delta}_{ITT}
=28,5\%-20,5\%
=+8,0\ \text{điểm phần trăm}.
}
\]

**Giữ nguyên assignment** ngay cả khi người gán B không thấy feature hoặc người gán A thấy nhầm B. Loại những người “không tuân thủ” sau randomization có thể tạo **selection bias** vì khả năng thấy feature thường liên quan hoạt động, thiết bị, tốc độ mạng hoặc ý định mua.

**Diễn giải đúng:** ITT đo khác biệt của **chính sách gán B so với gán A trong môi trường triển khai như đã xảy ra**. Khi có crossover và không có spillover, ITT không nhất thiết bằng tác động của việc **thực sự được xem B** nếu mọi người đều tuân thủ.

Để gọi ITT là **tác động nhân quả của assignment**, cần xác minh ngẫu nhiên hóa, timing, tính nhất quán, no interference phù hợp và outcome đúng; không suy ngay từ con số +8 đpt nếu chưa có audit.

## 9. Sai số chuẩn minh họa của ITT trong mô hình người dùng độc lập

Nếu 8.000 người là các **đơn vị được chọn/gán độc lập** theo giả định của bài và outcome nhị phân được ghi nhận đúng, một xấp xỉ SE không pooled cho hiệu hai tỷ lệ:

\[
\widehat{SE}(\widehat{\Delta}_{ITT})
=\sqrt{\frac{\widehat p_B(1-\widehat p_B)}{n_B}
+\frac{\widehat p_A(1-\widehat p_A)}{n_A}}.
\]

Thay \(p_B=0,285\), \(p_A=0,205\), \(n_B=n_A=4.000\):

\[
\begin{aligned}
\widehat{SE}
&=\sqrt{\frac{0,285\times0,715}{4.000}
+\frac{0,205\times0,795}{4.000}}\\
&=\sqrt{0,0000916875}
\approx\boxed{0,009575}
\end{aligned}
\]

tức khoảng **0,958 điểm phần trăm**. Khoảng Wald 95% **minh họa**:

\[
0,08\pm1,96\times0,009575
\approx[0,0612;\ 0,0988],
\]

tương đương **[+6,12; +9,88] điểm phần trăm**.

**Ranh giới áp dụng:** đây **không** là CI hợp lệ mặc định nếu user có nhiều observation bị đếm riêng, randomization theo cửa hàng/cụm, outcome tương quan do chia sẻ tồn kho hoặc quá trình chọn mẫu có cấu trúc khác. Nó cũng là xấp xỉ Wald, không nhất thiết là lựa chọn tốt khi tỷ lệ rất gần 0/1 hoặc nhóm nhỏ.

Với cluster randomization, cần sai số chuẩn theo **đơn vị randomize** và số cụm đủ lớn hoặc phương pháp thiết kế/kiểm định phù hợp khi cụm ít. Tăng n người trong cùng vài cụm không đồng nghĩa có cùng precision như tăng số cụm độc lập.

## 10. “As-treated” không tự trở thành tác động nhân quả

Nếu bỏ qua assignment và so những người **có exposure B** với người **không có exposure B**:

\[
\widehat p_{D=1}=\frac{1.080}{3.600}=\mathbf{30\%},
\qquad
\widehat p_{D=0}=\frac{880}{4.400}=\mathbf{20\%}.
\]

Chênh lệch as-treated quan sát = **+10 điểm phần trăm**, lớn hơn ITT **+8 đpt**.

Trong **chính bảng đã dựng**, cả hai nhánh đều có tỷ lệ 30% ở D=1 và 20% ở D=0, nên phép phân rã số học:

\[
\begin{aligned}
\widehat p_B
&=0,85(0,30)+0,15(0,20)=0,285,\\
\widehat p_A
&=0,05(0,30)+0,95(0,20)=0,205,\\
\widehat\Delta_{ITT}
&=(0,85-0,05)(0,30-0,20)\\
&=0,80\times0,10=\boxed{0,08}.
\end{aligned}
\]

Đẳng thức **số học trong bảng tổng hợp đặc biệt này** không chứng minh exposure có tác động nhân quả 10 đpt. Người thực sự thấy feature có thể khác người không thấy ở **ý định booking, số phiên, thiết bị, khả năng tải giao diện hoặc điều kiện đủ điều kiện exposure**.

**Không chia ITT cho chênh exposure rồi mặc định “đã sửa bias”.** Tỷ số:

\[
\widehat\Delta_{\mathrm{Wald/IV}}
=\frac{\widehat\Delta_{ITT}}{\Delta_D}
=\frac{0,08}{0,80}
=0,10
\]

có thể được diễn giải như một **local average treatment effect (LATE/CACE)** đối với *compliers* chỉ khi các giả định bổ sung rất mạnh phù hợp: assignment là công cụ ngẫu nhiên, có first stage, **exclusion restriction** (assignment tác động outcome **chỉ qua D**), **monotonicity** (không có defiers), consistency và không interference trong thiết kế. Các giả định ấy **không tự theo sau** từ bảng 2×2 hay randomization. Trong thực hành, chính assignment có thể đổi trải nghiệm ngay cả khi log render D=0, nên exclusion restriction cần xem kỹ.

## 11. Đừng lọc chỉ những người “đã có exposure” để chạy primary test

Một cám dỗ phổ biến là viết điều kiện phân tích: **chỉ giữ người có event exposed**. Đây là cách dễ làm mất randomization:

- Exposure chỉ có khi user mở app đủ lâu, tải mạng thành công hoặc đi tới vị trí UI.
- Những hành vi này có thể liên quan mạnh đến xác suất booking.
- Treatment có thể **thay đổi cơ hội exposure**, khiến bộ mẫu được lọc khác nhau giữa hai nhánh.
- Nếu chỉ giữ D=1 thì nhánh A có 200 người và B có 3.400 người trong ví dụ — không còn so hai nhóm ngẫu nhiên hóa đối xứng.

Một **triggered analysis** có thể được thiết kế hợp lệ nếu **điều kiện trigger được định nghĩa trước**, có thể xác định một cách công bằng cho cả nhánh và **không bị treatment thay đổi** (hoặc dùng phương pháp có nhận diện bổ sung). Chẳng hạn trigger theo một hành động trước khi assignment mà được đo nhất quán có thể tạo cohort hợp lệ; trigger bằng **click vào feature B** rõ ràng chỉ có nghĩa sau treatment và không thể xem là cùng bộ mẫu của A.

**Báo ITT là primary**, sau đó mô tả exposure/noncompliance như một **audit và phân tích thứ cấp có điều kiện**; nếu làm estimand mới, nêu thiết kế và giả định mới.

## 12. Đơn vị gán, đơn vị quan sát, đơn vị phân tích và đơn vị ảnh hưởng

Trước khi tạo bảng kết quả, hãy lập bảng bốn lớp:

| Lớp | Ví dụ với A/B gợi ý | Nếu chọn sai |
| --- | --- | --- |
| **Randomization unit** | Canonical user | Một người có thể nhận A và B ở hai thiết bị |
| **Observation unit** | Event render, phiên truy cập, booking | Một người có hàng chục event nên n dòng bị thổi phồng |
| **Analysis unit** | Người dùng với Y=1 nếu có ≥1 confirmed trong 7 ngày | Một booking lặp hoặc nhiều phiên làm sai mẫu số |
| **Interference unit** | Nhóm người chia sẻ tồn kho hoặc network referral | Outcome A chịu ảnh hưởng của người B |

Không có quy tắc “randomization theo user thì luôn phải phân tích một hàng/user” cho **mọi outcome**, nhưng khi nhiều dòng xuất hiện dưới một đơn vị được randomize, phương sai phải phản ánh điều đó. Với KPI *conversion per user*, gộp đúng user là cách trực tiếp.

Nếu randomization theo **cửa hàng**, thì randomization unit là **cửa hàng**, dù outcome được ghi theo hàng nghìn người; suy luận bằng 10.000 người như 10.000 lần gán độc lập là **pseudoreplication**.

## 13. Kiểm tra ổn định danh tính và không đổi variant

Một người có thể:

- Mở web ở trạng thái ẩn danh, sau đó đăng nhập trên app.
- Dùng hai tài khoản hợp lệ hoặc cùng một thiết bị có nhiều người.
- Nhận variant mới sau khi cookie hết hạn hoặc đổi client version.
- Được hash bucket bằng user_id ở một nơi, device_id ở nơi khác.
- Có nhiều phiên mà tracking gửi lại exposure event.

Quy trình audit nên xác định **canonical_user_id** và version của identity graph, rồi kiểm tra:

1. **Mỗi user có đúng một assignment hợp lệ** cho experiment_id và thời điểm t0.
2. Assignment không đổi giữa session, thiết bị, platform và ngày khi thiết kế yêu cầu sticky assignment.
3. Các render sau t0 được ghép đúng experiment_id và variant thực tế.
4. Một user có **bao nhiêu distinct variants** được render; kiểm tra cả A-render và B-render.
5. Assignment/exposure có timestamp **trước outcome**; không gắn exposure được log sau booking thành “nguyên nhân” của booking.
6. Loại internal/bot/test users, nếu cần, bằng **quy tắc đã định trước** và nhất quán giữa hai nhánh.

Khi identity graph được cập nhật, việc gộp hai ID trước đây tách biệt có thể bộc lộ một người **đã nhận cả hai variant**. Đừng âm thầm sửa nhánh người đó theo variant cuối cùng rồi coi như không có contamination; lưu **assignment ban đầu, lịch sử gán, phơi nhiễm và quy tắc xử lý**.

## 14. SRM: Sample Ratio Mismatch khác với contamination

**Sample Ratio Mismatch (SRM)** xuất hiện khi số đơn vị phân bổ **lệch đáng kể** khỏi tỷ lệ dự kiến, sau khi đã áp dụng quy tắc eligibility đúng. Nó có thể là dấu hiệu:

- Lỗi randomization/hashing, bucket hoặc rollout.
- Tracking/assignment event mất lệch theo nhánh.
- Lọc cohort sau treatment hoặc thiếu outcome khác nhau giữa nhóm.
- Gán trùng cùng user và đếm nhiều lần.
- Nhóm bị phân bổ qua những lớp thử nghiệm khác không như dự tính.

Ở bảng chính có **4.000 A và 4.000 B**, khớp 50/50. Điều đó **không chứng minh không contamination**: A vẫn có **200 người thấy B** và B có **600 người không thấy B**. Kiểm tra SRM và audit exposure **trả lời hai câu hỏi khác nhau**.

Một ví dụ **độc lập** về SRM: nếu mục tiêu 50/50 cho **10.000 người đủ điều kiện** nhưng bảng assignment có **6.000 A và 4.000 B**, lệch 60/40 quá lớn để bỏ qua trong thử nghiệm thông thường; cần kiểm định phân bổ theo thiết kế và điều tra pipeline **trước khi diễn giải treatment effect**.

**Không có một p-value SRM nào đủ phân loại nguyên nhân.** SRM không chứng minh hashing lỗi; một p-value không nhỏ không chứng minh mọi user đều được đo đúng. Nên kiểm tra SRM **trước và sau các lớp lọc** (assignment, eligibility, dữ liệu trưởng thành, outcome có mặt), giữ một denominator hợp lệ cho từng bước.

## 15. Spillover: khi người A không thấy B nhưng vẫn bị ảnh hưởng

Trong sản phẩm đặt thuê, các đơn vị có thể **cạnh tranh hoặc cộng tác**:

- **Tồn kho giới hạn:** Treatment tăng khả năng một số người đặt sản phẩm; control không còn cùng sản phẩm đó để đặt.
- **Giá/khuyến mãi động:** Lưu lượng từ treatment làm đổi giá thị trường hoặc ranking mà control nhìn thấy.
- **Giới thiệu/referral:** Người treatment gửi liên kết cho bạn ở control; người nhận thay đổi hành vi dù chưa thấy khối gợi ý.
- **Queue/công suất phục vụ:** Treatment tạo thêm ticket hoặc yêu cầu xác minh khiến thời gian xử lý của cả hai nhóm tăng.
- **Network effects:** Review, danh sách sản phẩm phổ biến, cộng đồng hoặc thông tin từ người khác ảnh hưởng tới outcome.
- **Can thiệp chéo nhiều mặt thị trường:** Bật tính năng cho khách thuê ảnh hưởng tới người đăng sản phẩm, rồi vòng lại ảnh hưởng các khách khác.

Đây là **interference giữa đơn vị**. Có thể xảy ra khi tất cả assignment và exposure trực tiếp đều được ghi **hoàn hảo**. Vì vậy không nên dùng “control không thấy B” như bằng chứng no spillover.

Trong marketplace, hãy hỏi **đơn vị chia sẻ tài nguyên là gì**: sản phẩm, chủ sở hữu, khu vực, khung giờ, kho hàng hay nhóm referral? Ranh giới thị trường có thể khác ranh giới đội vận hành đang báo cáo.

## 16. Định nghĩa tác động khi có interference

Khi outcome của i phụ thuộc cả người khác, ta có thể viết:

\[
Y_i(z_i,e_i),
\]

trong đó \(e_i\) là **mức phơi nhiễm gián tiếp** được định nghĩa từ treatment của những người có liên hệ (ví dụ tỷ lệ đồng đội trong nhóm được B). Cách tóm tắt \(e_i\) gọi là **exposure mapping**, và chỉ hợp lý nếu tóm tắt đó đủ nắm cơ chế interference quan trọng.

Ba loại contrast có thể quan tâm:

\[
\begin{aligned}
\text{Direct effect ở }e &=E[Y_i(1,e)-Y_i(0,e)],\\
\text{Spillover effect ở người không điều trị}
&=E[Y_i(0,e_1)-Y_i(0,e_0)],\\
\text{Total policy effect}
&=E[Y_i(1,e_{\mathrm{full}})-Y_i(0,e_{\mathrm{none}})].
\end{aligned}
\]

**Ví dụ xác suất tiềm năng hoàn toàn giả định** cho một người điển hình:

| Trạng thái bản thân và môi trường | Xác suất booking tiềm năng |
| --- | ---: |
| Không thấy B, không ai trong nhóm thấy B: \(p(0,0)\) | **20%** |
| Không thấy B, 50% nhóm thấy B: \(p(0,0,5)\) | **23%** |
| Thấy B, 50% nhóm thấy B: \(p(1,0,5)\) | **30%** |
| Thấy B, toàn bộ nhóm thấy B: \(p(1,1)\) | **28%** |

Từ các giá trị **oracle giả định**, không phải dữ liệu đã nhận diện:

- **Spillover** lên người không nhận treatment khi saturation từ 0 lên 50%: \(23\%-20\%=\mathbf{+3\ đpt}\).
- **Direct effect** khi saturation giữ ở 50%: \(30\%-23\%=\mathbf{+7\ đpt}\).
- **Total effect** từ không rollout tới rollout 100%: \(28\%-20\%=\mathbf{+8\ đpt}\).

Khả năng \(p(1,1)=28\%\) thấp hơn \(p(1,0,5)=30\%\) minh họa một cơ chế **congestion/tồn kho cạnh tranh** khi toàn bộ người dùng cùng nhận treatment. Vì thế **tác động ở một thử nghiệm chỉ có 50% người nhận B không thể mặc định bằng hiệu quả rollout 100%**.

Các số trên là **định nghĩa tình huống để học logic**. Trong nghiên cứu thật, chỉ có assignment và outcome quan sát, cần một thiết kế như **randomized saturation** hoặc cluster randomization phù hợp mới giúp nhận diện các contrast này.

## 17. Thiết kế theo cụm (cluster randomization) và giới hạn của nó

Khi interference chủ yếu diễn ra **bên trong nhóm tương đối tách biệt**, có thể randomize **cả nhóm** thay vì từng người: ví dụ vùng tồn kho tách biệt, cửa hàng độc lập hoặc mạng referral không giao nhau.

Thiết kế cluster cơ bản:

1. Xác định **cluster có ý nghĩa về cơ chế**, không chỉ dựa trên tên bộ phận.
2. Kiểm tra mức giao thoa giữa cluster: người dùng đổi thị trường, chủ sở hữu đăng sản phẩm ở nhiều khu vực, tài khoản di chuyển giữa nhóm.
3. Randomize cluster với số lượng đủ, có thể stratify/match theo lượng người dùng, baseline conversion hoặc quy mô tồn kho.
4. Gán tất cả đơn vị trong cluster theo chính sách đã chọn; giữ assignment ổn định qua thời gian.
5. Phân tích outcome và **SE theo cluster**, không chỉ theo user.
6. Báo **số cluster mỗi nhánh**, số người/cluster, độ chênh cluster size và độ tương quan nội cụm.

Cluster randomization có thể làm giảm **spillover trong cluster giữa hai nhánh**, nhưng **không tự loại bỏ interference xuyên cluster**. Nó cũng có thể đổi estimand: **chính sách cho toàn cluster** khác **chính sách cho từng user độc lập**.

Nếu chỉ có **sáu thị trường**, randomize ba thị trường/nhánh có rất ít đơn vị độc lập để ước lượng variance đáng tin. Thêm hàng chục nghìn user trong các thị trường ấy **không thay thế việc có nhiều thị trường**.

## 18. Intraclass correlation và design effect trong thử nghiệm theo cụm

Một minh họa gần đúng thường dùng khi các cluster **cùng cỡ m** và tương quan nội cụm (ICC) xấp xỉ \(\rho\):

\[
\boxed{DEFF\approx1+(m-1)\rho.}
\]

Nếu mỗi cluster có **100 user** và ICC của outcome là **0,04**:

\[
DEFF\approx1+99\times0,04=\boxed{4,96}.
\]

Trong một **tình huống thiết kế riêng** có **20 cluster × 100 user = 2.000 user**, cỡ mẫu hiệu dụng quy đổi theo SRS ở mức độ gần đúng:

\[
n_{\mathrm{eff}}\approx\frac{2.000}{4,96}
\approx\boxed{403,2}.
\]

**Không diễn giải 403,2 là số cluster**: thử nghiệm vẫn chỉ có **20 cluster**. Nếu mỗi nhánh có 10 cluster, một phép so trung bình cluster đơn giản có bậc tự do xấp xỉ **20−2 = 18** (tùy phương pháp thiết kế), chứ không mặc định \(2.000−2\).

Công thức DEFF trên **không phải đáp án phổ quát** cho mọi outcome và thiết kế:

- Cỡ cluster không bằng nhau làm hiệu quả khác.
- ICC có thể khác theo outcome, thời điểm, phân khúc.
- Randomization theo cặp/matched-pair hoặc stratified cluster có phương sai và bậc tự do riêng.
- Khi có interference xuyên cluster, việc dùng cluster SE vẫn chưa sửa giả định nhận diện.
- Cỡ mẫu cần tăng **số cluster** và xét power ở cấp randomization, không chỉ bổ sung người trong cluster cũ.

## 19. Randomized saturation và thiết kế hai giai đoạn

Nếu mục tiêu kinh doanh là phân biệt **direct effect** và **spillover effect**, một hướng là thiết kế **hai giai đoạn**:

1. Randomize các cụm vào **mức saturation** khác nhau, chẳng hạn 0%, 50% và 100% người được gán B.
2. Trong cụm ở mức 50%, randomize tiếp **những người được gán B**.
3. Theo dõi cả user được B và user không được B ở các cụm khác saturation.
4. Phân tích theo assignment **ở cả hai giai đoạn**, dùng estimator và variance thích hợp với thiết kế.

Ví dụ, trong cụm saturation 50%, chênh giữa người gán B và người gán A có thể giúp nghiên cứu **direct effect tại mức saturation đó**, còn chênh giữa người gán A ở cụm 50% với người ở cụm 0% có thể giúp nghiên cứu **spillover lên người không nhận B** nếu các giả định và cách trọng số phù hợp.

Rủi ro cần lưu ý:

- Cụm có thể **không tách biệt**; khách di chuyển hoặc tồn kho chia sẻ giữa cluster.
- User có thể không tuân thủ exposure; khác biệt giữa **gán** và **thấy thật** vẫn tồn tại.
- 0% và 100% rollout có thể tác động tới cân bằng cung–cầu theo cách phi tuyến.
- Khi chỉ có ít cụm ở từng saturation, ước lượng không ổn định.
- Cần tính power ở cấp cluster, đồng thời chú ý hiệu ứng toàn hệ thống khi mở rộng quy mô.

Thiết kế này có mục tiêu khác A/B đơn giản; không nên bổ sung ngẫu nhiên “một vài người B trong cluster A” mà không có kế hoạch nhận diện rõ ràng.

## 20. Đọc dấu hiệu spillover từ dữ liệu: chỉ báo, không phải bằng chứng cuối cùng

Các phép chẩn đoán có thể theo dõi:

| Tín hiệu | Cách đo | Diễn giải thận trọng |
| --- | --- | --- |
| **Tỷ lệ control gần người treatment** | Số liên hệ/network edges từ A sang B | Chỉ báo nguy cơ social spillover |
| **Mức chia sẻ tồn kho** | Tỷ lệ listing xuất hiện trong hành trình của cả A và B | Cơ chế control outcome có thể bị ảnh hưởng |
| **Cạn hàng/giá thay đổi** | Inventory, giá theo thời gian và saturation | Có thể là mediator của spillover hoặc cú sốc bên ngoài |
| **Tỷ lệ referral qua nhánh** | Mời/được mời từ user thuộc nhánh khác | Cơ chế lan truyền, cần đủ timestamp |
| **Thay đổi outcome control theo saturation vùng** | Conversion control theo tỷ trọng B trong network/market | Chỉ là liên hệ nếu saturation không randomize |
| **Di chuyển giữa cluster** | User/merchant giao dịch ở nhiều thị trường | Cảnh báo partial interference không đúng |

**Không lọc user “không bị spillover” dựa vào sự kiện xảy ra sau assignment rồi coi mẫu còn lại vẫn randomized.** Việc có kết nối hoặc cùng tồn kho sau treatment có thể bị chính treatment thay đổi; lọc như vậy có thể tạo selection bias. Nếu cần phân tích heterogeneity, ưu tiên đặc điểm network/tồn kho **đo trước assignment** hoặc thiết kế phơi nhiễm đã định nghĩa trước.

## 21. Nhiễm chéo, spillover và mất dữ liệu có thể lẫn nhau

Ba lỗi có dấu hiệu nhìn gần giống:

1. **Assignment leak:** gán A nhưng thật sự render B.
2. **Indirect spillover:** gán A, chỉ render A, nhưng outcome bị B ảnh hưởng qua thị trường.
3. **Logging mismatch:** gán A, thật ra không render B, nhưng event bị gắn sai user_id hoặc experiment_id.

Nếu chỉ nhìn bảng event exposure, (1) và (3) dễ bị nhầm. Nếu chỉ nhìn outcome, (1) và (2) đều có thể làm control conversion tăng và làm hiệu ứng gán B giảm.

Lộ trình điều tra:

- Đối soát assignment log với server-side flag evaluation và client-side render thực.
- Xác minh thứ tự thời gian: assigned_at → exposure_at → outcome window, không gán sự kiện muộn làm nguyên nhân sớm.
- Audit identity/cookie/device, event retry, duplicate và schema/version.
- Bổ sung dữ liệu liên hệ giữa người, listing, seller, market hoặc queue.
- Phân biệt **lỗi ghi nhận** với **cơ chế thật của hệ thống** trước khi thay đổi thiết kế.

Không nên khẳng định “spillover 5%” từ tỷ lệ control thấy B 5%; đó chỉ là **contamination trực tiếp theo exposure**, không phải thước đo interference.

## 22. Kiểm tra eligibility, maturity và post-treatment filtering

Trong thực tế, tỷ lệ mẫu phân tích giữa hai nhánh có thể khác assignment ban đầu vì:

- Khối gợi ý ảnh hưởng ai còn tiếp tục phiên, nên chỉ giữ user có session dài sẽ **lọc theo tác động treatment**.
- Outcome confirmed có thể đến muộn khác nhau giữa platform, dẫn tới nhãn missing bị gán 0.
- Một số người bị gỡ khỏi thử nghiệm sau khi nhận B do vấn đề kỹ thuật.
- User consent/trackability có thể khác nhau theo client version và chính treatment.

Nên lưu các tầng mẫu:

| Tầng dữ liệu | Câu hỏi |
| --- | --- |
| **Assigned** | Bao nhiêu user được gán A/B, mỗi user một assignment? |
| **Eligible at t0** | Eligibility đã được xác định **trước** treatment chưa? |
| **Matured outcome** | Mỗi người đã đủ bảy ngày và dữ liệu nguồn đã COMPLETE chưa? |
| **Observed outcome** | Bao nhiêu user missing Y? Có chênh theo Z không? |
| **Exposed** | Bao nhiêu thực sự thấy variant, và có sai variant không? |
| **Analyzed** | Những bộ lọc nào được áp và có khả năng gây post-treatment selection? |

**Không tự xem mất dữ liệu là cùng một thứ với noncompliance.** Thiếu Y làm sai ước lượng outcome, trong khi D=0 ở người gán B có thể là một phần của treatment policy. Một bảng chất lượng nên có cả **flow counts** và lý do thiếu theo nhánh.

Nếu missing outcome phụ thuộc treatment hoặc khả năng booking, complete-case analysis có thể bị bias. Có thể cần **bounds, sensitivity analysis, inverse probability of observation weighting** hoặc phương pháp xử lý thiếu khác với giả định được biện hộ; không điền 0 cho mọi missing.

## 23. Các experiment khác có thể tương tác dù bucket riêng

Một người cùng lúc tham gia thử nghiệm **gợi ý sản phẩm** và thử nghiệm **sắp xếp checkout**. Ngẫu nhiên hóa riêng từng thử nghiệm không bảo đảm hai can thiệp không tương tác:

- Thay đổi gợi ý có thể khiến nhiều người đi sâu vào checkout, làm thay đổi phân phối đối tượng tiếp xúc thử nghiệm thứ hai.
- Nếu hai thử nghiệm thay chung UI component hoặc ranking API, một flag có thể ghi đè flag khác.
- Tác động của gợi ý có thể khác nếu checkout đang ở bản mới so với bản cũ.

Hướng thiết kế:

- **Mutual exclusion layer** nếu hai thử nghiệm không thể chạy cùng hoặc phá nhất quán giao diện.
- **Factorial design** nếu mục tiêu có cả main effects và interaction, có đủ power và cơ chế triển khai ổn định.
- **Logging về đồng phơi nhiễm:** experiment_id, variant, bucket, exposure time và feature dependency.
- **Covariate/stratification** cho các lớp gán được thiết kế trước, nếu muốn giữ phân bổ cân bằng.

Đừng “sửa” kết quả sau thử nghiệm bằng cách loại tất cả người dùng tham gia experiment khác nếu việc tham gia phụ thuộc hoạt động sau assignment. Nên chọn quy tắc mutual exclusion **trước khi bắt đầu** hoặc phân tích tương tác theo thiết kế đã định.

## 24. Python: dựng bảng assignment × exposure và tính ITT

Đoạn mã sau **tự chứa bảng tổng hợp giả định** của mục 6, sử dụng pandas/NumPy/SciPy. Nó **không giả vờ** rằng có 8.000 dòng user thực; dữ liệu thô phải được audit ở grain user **trước khi** tổng hợp. Người học có thể chạy code trong môi trường riêng; bài này **không thực thi ví dụ**.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm, binomtest

# Mỗi dòng là một ô assignment Z x exposure D.
cells = pd.DataFrame({
    "assigned_b": [0, 0, 1, 1],
    "exposed_b": [0, 1, 0, 1],
    "n_users": [3800, 200, 600, 3400],
    "n_confirmed": [760, 60, 120, 1020],
})

assert len(cells) == 4
assert not cells.duplicated(["assigned_b", "exposed_b"]).any()
assert cells["assigned_b"].isin([0, 1]).all()
assert cells["exposed_b"].isin([0, 1]).all()
assert cells["n_confirmed"].between(0, cells["n_users"]).all()
assert cells["n_users"].sum() == 8000
assert cells["n_confirmed"].sum() == 1960

by_assignment = cells.groupby("assigned_b").agg(
    n=("n_users", "sum"),
    confirmed=("n_confirmed", "sum"),
)
by_assignment["rate"] = (
    by_assignment["confirmed"] / by_assignment["n"]
)

p_a = by_assignment.loc[0, "rate"]
p_b = by_assignment.loc[1, "rate"]
n_a = by_assignment.loc[0, "n"]
n_b = by_assignment.loc[1, "n"]
itt = p_b - p_a

# Wald CI minh họa CHỈ khi người dùng là đơn vị độc lập.
se_itt = np.sqrt(
    p_b * (1 - p_b) / n_b
    + p_a * (1 - p_a) / n_a
)
ci_95 = itt + norm.ppf([0.025, 0.975]) * se_itt

assert n_a == n_b == 4000
assert np.isclose(p_a, 0.205)
assert np.isclose(p_b, 0.285)
assert np.isclose(itt, 0.08)
assert np.isclose(se_itt**2, 0.0000916875)
assert np.allclose(ci_95, [0.0612, 0.0988], atol=1e-4)

print("Theo ASSIGNMENT (ITT):")
print(by_assignment)
print("ITT:", itt)
print("Independent-user SE:", se_itt)
print("Wald 95% CI:", ci_95)

# SRM về assignment: không thay bằng exposure counts.
srm = binomtest(
    k=int(n_b), n=int(n_a + n_b),
    p=0.5, alternative="two-sided"
)
print("Assignment ratio:", n_b / (n_a + n_b))
print("SRM check p-value:", srm.pvalue)
~~~

**Kỳ vọng đọc kết quả:** A = 20,5%, B = 28,5%, ITT = +8 đpt; SE độc lập-user khoảng 0,958 đpt và khoảng Wald minh họa [+6,12; +9,88] đpt. SRM trên 4.000/4.000 không phát hiện lệch assignment, dù contamination **vẫn tồn tại**.

## 25. Python: audit exposure, đối chiếu as-treated và first stage

Đoạn mã tiếp nối **cells** của mục 24, không phải một thử nghiệm mới.

~~~python
import numpy as np

by_exposure = cells.groupby("exposed_b").agg(
    n=("n_users", "sum"),
    confirmed=("n_confirmed", "sum"),
)
by_exposure["rate"] = (
    by_exposure["confirmed"] / by_exposure["n"]
)

cell_count = cells.set_index(["assigned_b", "exposed_b"])
control_exposed = (
    cell_count.loc[(0, 1), "n_users"] / n_a
)
treatment_unexposed = (
    cell_count.loc[(1, 0), "n_users"] / n_b
)
exposure_b = (
    cell_count.loc[(1, 1), "n_users"] / n_b
)
exposure_a = control_exposed
first_stage = exposure_b - exposure_a

as_treated_diff = (
    by_exposure.loc[1, "rate"]
    - by_exposure.loc[0, "rate"]
)
ratio_itt_to_first_stage = itt / first_stage

assert by_exposure.loc[1, "n"] == 3600
assert by_exposure.loc[0, "n"] == 4400
assert np.isclose(by_exposure.loc[1, "rate"], 0.30)
assert np.isclose(by_exposure.loc[0, "rate"], 0.20)
assert np.isclose(control_exposed, 0.05)
assert np.isclose(treatment_unexposed, 0.15)
assert np.isclose(first_stage, 0.80)
assert np.isclose(as_treated_diff, 0.10)
assert np.isclose(ratio_itt_to_first_stage, 0.10)

print("Theo EXPOSURE (không tự mang nghĩa nhân quả):")
print(by_exposure)
print({
    "control_exposed": control_exposed,
    "treatment_unexposed": treatment_unexposed,
    "first_stage_exposure_gap": first_stage,
    "as_treated_observed_gap": as_treated_diff,
    "itt_over_first_stage_not_automatically_causal":
        ratio_itt_to_first_stage,
})
~~~

**Giới hạn:** code chỉ phân tích một bảng gộp đã hợp lệ. Nó **không** phát hiện người thấy cả hai variant, lỗi identity graph, spillover hay phụ thuộc outcome. Những vấn đề đó phải được đo từ **log user-level và cấu trúc mạng/tồn kho**, sau đó thiết kế lại phân tích nếu cần.

## 26. Audit user-level: một assignment, nhiều render và không rò rỉ thời gian

Với dữ liệu thực, các kiểm tra nên diễn ra trước khi tạo bảng **cells** ở mục 24. Bảng dưới mô tả **schema cần có**, không giả làm dữ liệu đã truy cập:

| Bảng | Cột tối thiểu | Kiểm tra |
| --- | --- | --- |
| Assignment | user_id, experiment_id, assigned_variant, assigned_at | Một gán hợp lệ/user/experiment; đúng tỷ lệ; sticky |
| Exposure | user_id, experiment_id, rendered_variant, exposed_at, surface | Sai variant, nhiều variant/user, exposure sau outcome |
| Outcome | user_id, booking_id, confirmed_at, cohort_start, source_complete | Distinct booking và outcome user-level đúng cửa sổ |
| Identity | raw_id, canonical_user_id, mapping_version, valid_from | Gộp cross-device nhất quán, không sửa lịch sử tùy tiện |
| Context | market_id, listing_id, seller_id, referral_group, app_version | Kiểm tra cơ chế chia sẻ tài nguyên/cluster |

Ví dụ Python **tự chứa** để phát hiện sự kiện render trái gán và user thấy cả hai variant. Đây là một tập log **riêng**, không có cùng n với bộ 8.000 người:

~~~python
import pandas as pd

assignments = pd.DataFrame({
    "user_id": ["U1", "U2", "U3", "U4"],
    "variant": ["A", "B", "A", "B"],
    "assigned_at": pd.to_datetime([
        "2026-05-01 08:00", "2026-05-01 08:00",
        "2026-05-01 08:00", "2026-05-01 08:00",
    ]),
})
exposures = pd.DataFrame({
    "user_id": ["U1", "U2", "U2", "U3", "U4", "U4"],
    "rendered_variant": ["A", "B", "A", "B", "B", "B"],
    "exposed_at": pd.to_datetime([
        "2026-05-01 09:00", "2026-05-01 09:05",
        "2026-05-01 10:00", "2026-05-01 09:10",
        "2026-05-01 09:15", "2026-05-01 09:20",
    ]),
})

assert assignments["user_id"].is_unique
assert exposures["user_id"].isin(assignments["user_id"]).all()

audit = exposures.merge(
    assignments, on="user_id",
    validate="many_to_one",
)
audit["variant_mismatch"] = (
    audit["rendered_variant"] != audit["variant"]
)
audit["exposure_before_assignment"] = (
    audit["exposed_at"] < audit["assigned_at"]
)

distinct_variants = (
    audit.groupby("user_id")["rendered_variant"]
    .nunique()
)
mixed_variant_users = set(
    distinct_variants[distinct_variants > 1].index
)
mismatched_users = set(
    audit.loc[audit["variant_mismatch"], "user_id"]
)

assert mixed_variant_users == {"U2"}
assert mismatched_users == {"U2", "U3"}
assert not audit["exposure_before_assignment"].any()
print("Mixed-variant users:", mixed_variant_users)
print("Users with render not matching assignment:",
      mismatched_users)
print(audit)
~~~

**Không cộng bốn user U1–U4 vào 8.000 người ở ví dụ chính.** Tập 4 người này chỉ minh họa thao tác audit. Trong thực tế, cần giữ lịch sử mọi exposure, phiên bản UI và timestamp thay vì lấy variant cuối cùng; nếu có user không hề render, **không xuất hiện trong exposures** vẫn phải giữ trong bảng assignment để tính ITT.

## 27. Python: thiết kế theo cụm và kiểm tra số đơn vị độc lập

Đoạn mã sau **chỉ tính độ nhạy thiết kế trên số giả định**, không tạo ra một nghiên cứu có 20 cluster thật và không ước lượng SE từ dữ liệu thực:

~~~python
import numpy as np

num_clusters = 20
users_per_cluster = 100
icc = 0.04

design_effect = 1 + (users_per_cluster - 1) * icc
n_people = num_clusters * users_per_cluster
kish_style_neff_approx = n_people / design_effect

assert np.isclose(design_effect, 4.96)
assert np.isclose(n_people, 2000)
assert np.isclose(kish_style_neff_approx, 2000 / 4.96)

# Ví dụ 10 cluster/arm; df xấp xỉ cho kiểm định nhóm
# đơn giản có thể gần tổng số cluster trừ số nhóm.
clusters_per_arm = num_clusters // 2
approx_df = num_clusters - 2

print({
    "clusters_per_arm": clusters_per_arm,
    "users_total": n_people,
    "icc": icc,
    "deff_approx": design_effect,
    "effective_n_rough": kish_style_neff_approx,
    "approx_df_not_universal": approx_df,
})
~~~

**Không dùng** con số 403 làm sample size thật trong một t-test như 403 quan sát độc lập. Nó chỉ là xấp xỉ hiệu quả theo mô hình ICC đơn giản. Trong thiết kế theo cụm, cần xác định cách ước lượng theo arm, weighting và phân phối cỡ cluster, sau đó dùng estimator/inference đúng thiết kế.

## 28. R base: kiểm tra bảng contamination và ITT

Khối R độc lập với Python, dùng **cùng bộ 8.000 người tổng hợp**, không cần dữ liệu/file khác. Không có kiểm định randomization theo cụm vì ví dụ chính chưa cung cấp dữ liệu cụm.

~~~r
cells <- data.frame(
  assigned_b = c(0, 0, 1, 1),
  exposed_b = c(0, 1, 0, 1),
  n_users = c(3800, 200, 600, 3400),
  n_confirmed = c(760, 60, 120, 1020)
)

stopifnot(
  nrow(cells) == 4L,
  sum(cells$n_users) == 8000,
  sum(cells$n_confirmed) == 1960,
  all(cells$n_confirmed <= cells$n_users)
)

assignment <- aggregate(
  cbind(n_users, n_confirmed) ~ assigned_b,
  data = cells,
  FUN = sum
)
assignment$rate <- (
  assignment$n_confirmed / assignment$n_users
)

p_a <- assignment$rate[assignment$assigned_b == 0]
p_b <- assignment$rate[assignment$assigned_b == 1]
itt <- p_b - p_a

exposure <- aggregate(
  cbind(n_users, n_confirmed) ~ exposed_b,
  data = cells,
  FUN = sum
)
exposure$rate <- exposure$n_confirmed / exposure$n_users
as_treated_gap <- (
  exposure$rate[exposure$exposed_b == 1]
  - exposure$rate[exposure$exposed_b == 0]
)

control_exposed <- 200 / 4000
treatment_unexposed <- 600 / 4000
first_stage <- 3400 / 4000 - 200 / 4000
se_itt <- sqrt(
  p_b * (1 - p_b) / 4000
  + p_a * (1 - p_a) / 4000
)
ci <- itt + qnorm(c(0.025, 0.975)) * se_itt

stopifnot(
  isTRUE(all.equal(itt, 0.08)),
  isTRUE(all.equal(as_treated_gap, 0.10)),
  isTRUE(all.equal(control_exposed, 0.05)),
  isTRUE(all.equal(treatment_unexposed, 0.15)),
  isTRUE(all.equal(first_stage, 0.80)),
  abs(se_itt - sqrt(0.0000916875)) < 1e-10
)

print(assignment)
print(exposure)
print(c(itt = itt, as_treated = as_treated_gap,
        control_exposed = control_exposed,
        treatment_unexposed = treatment_unexposed,
        first_stage = first_stage))
print(ci)
print(binom.test(4000, 8000, p = 0.5))
~~~

**Đối soát:** R và Python phải cho cùng point estimates vì cùng tử số/mẫu số. Chúng không tự xác nhận giả định **không spillover**, và khoảng Wald chỉ dùng được như minh họa **người dùng độc lập** ở ví dụ này.

## 29. Quy trình audit trước, trong và sau thử nghiệm

~~~mermaid
flowchart TD
    A["Chốt estimand: assignment ITT hay full rollout policy"] --> B["Chọn đơn vị randomization, analysis và interference"]
    B --> C["Khóa identity, eligibility, variant và lịch triển khai"]
    C --> D["Kiểm thử A/A và kiểm tra flag trên thiết bị/kênh"]
    D --> E["Bắt đầu thử nghiệm; ghi assignment riêng exposure"]
    E --> F["Audit SRM, duplicate identity, crossover, missing outcome"]
    F --> G["Kiểm tra stock, network, referral và cross-cluster spillover"]
    G --> H{"Có vi phạm nghiêm trọng?"}
    H -->|"Có"| I["Điều tra, sửa rollout; cân nhắc dừng hoặc thiết kế lại"]
    H -->|"Không / kiểm soát được"| J["Chốt cohort trưởng thành và primary ITT"]
    I --> K["Ghi rõ nguyên nhân, dữ liệu bị ảnh hưởng và estimand còn nhận diện"]
    J --> L["SE/CI theo đơn vị gán và cấu trúc phụ thuộc"]
    K --> L
    L --> M["Báo effect, contamination, spillover limits và guardrails"]
    M --> N["Đề xuất rollout có điều kiện hoặc thử nghiệm bổ sung"]
~~~

### Trước khi chạy

- Xác nhận **A/A test** phù hợp có thể giúp phát hiện lỗi phân bổ/measurement, nhưng một A/A không phát hiện hết spillover xuất hiện khi B làm thay đổi thị trường.
- Lập danh mục listing/cửa hàng/nhóm có tài nguyên chia sẻ và quyết định randomization theo **user hay cluster**.
- Kiểm thử feature flag trên guest/login/cross-device, app cũ/mới, cache và fallback.
- Lập kế hoạch **guardrail**: tồn kho, giá, khiếu nại, độ trễ, tỷ lệ hủy, tác động lên chủ sở hữu và người không được B.
- Định nghĩa mốc outcome trưởng thành và chính sách xử lý missing.

### Khi thử nghiệm đang chạy

- Monitor SRM theo assignment, không bằng số exposure.
- Monitor mismatch variant, mixed-variant users, treatment non-exposure và control leakage theo platform/thời gian.
- Theo dõi luồng tồn kho/referral giữa các nhánh, cluster và những sản phẩm có cung hạn chế.
- Kiểm tra outcome và guardrail sau đủ cửa sổ; **không nhìn p-value liên tục rồi dừng tùy hứng** nếu không dùng thiết kế sequential testing phù hợp.

### Sau khi chốt

- Khóa snapshot, version identity, assignment, exposure, outcome, rollout timing và exception logs.
- Trình bày primary ITT theo assignment trước, rồi phân tích compliance và rủi ro spillover.
- Tính SE/CI theo thiết kế; nếu cluster quá ít hoặc interference lớn, ghi rõ **không thể đưa CI đáng tin bằng công thức thông thường**.
- Đưa quyết định gắn với cả **hiệu quả, chi phí, tác động phụ và độ chắc chắn**.

## 30. Khi nào nên dừng thử nghiệm hoặc đổi thiết kế?

Không có ngưỡng contamination “5% là chấp nhận, 6% là phải dừng” đúng cho mọi sản phẩm. Một **ma trận quyết định** có thể dựa trên:

| Tình huống | Quyết định phân tích/triển khai cần cân nhắc |
| --- | --- |
| Lỗi flag làm A thấy B, có thể sửa nhanh và biết thời điểm | Ngừng/sửa rollout; giữ audit theo thời gian, phân tích ITT có cảnh báo và cân nhắc khởi động lại |
| B có nhiều người không render vì chưa đến vị trí UI | Giữ ITT; định nghĩa rõ policy assignment và mục tiêu thực tế của rollout; không lọc clickers |
| Các nhóm chia sẻ tồn kho gây spillover mạnh | Cân nhắc market/cluster randomization, saturation design hoặc mô phỏng cân bằng cung–cầu |
| Một user gán A/B khác nhau trên thiết bị | Sửa canonical identity/sticky assignment; xem lại eligibility và dữ liệu đã nhiễm |
| Thiếu outcome khác nhau theo assignment | Audit tracking, maturity, thực hiện bounds/sensitivity; không gán missing=0 |
| Chỉ có 4–6 cluster độc lập | Không đưa p-value từ hàng chục nghìn user như độc lập; cần thiết kế thêm cụm hoặc phương pháp phù hợp |
| Tác động assignment ổn nhưng guardrail tồn kho xấu | Không rollout chỉ dựa conversion; đánh giá lợi ích ròng và hiệu ứng toàn hệ thống |
| SRM nặng chưa có lời giải thích | Ưu tiên sửa randomization/logging trước khi diễn giải tác động |

Các quyết định phải lưu **người phê duyệt, ngày, dữ liệu đã xem và quy tắc stop/go**, tránh thay tiêu chí sau khi thấy kết quả mong muốn.

## 31. Mẫu báo cáo doanh nghiệp cho bộ dữ liệu giả định

| Trường báo cáo | Giá trị và cách diễn giải |
| --- | --- |
| Đối tượng | 8.000 user đủ điều kiện; một assignment và một outcome/user |
| Randomization | 4.000 A / 4.000 B, 50/50 |
| Primary outcome | ≥1 booking confirmed trong 7 ngày |
| A (theo assignment) | **820/4.000 = 20,5%** |
| B (theo assignment) | **1.140/4.000 = 28,5%** |
| **ITT chênh lệch** | **+8,0 điểm phần trăm** |
| Wald CI độc lập-user minh họa | **[+6,12; +9,88] đpt**, chỉ khi giả định độc lập phù hợp |
| A thấy B ngoài dự kiến | **200/4.000 = 5%** |
| B không thấy B | **600/4.000 = 15%** |
| Chênh exposure theo assignment | **+80 đpt** |
| As-treated mô tả | **30% − 20% = +10 đpt**; **không tự là tác động nhân quả** |
| Người thấy cả A và B | **Chưa đo được từ bảng tổng hợp** |
| Spillover qua stock/referral | **Chưa được kiểm chứng** |
| Phụ thuộc theo thị trường/cluster | **Chưa có metadata để kiểm tra** |
| Khuyến nghị | Đối soát identity/flag, stock/network và SE theo design trước khi quyết định rollout |

**Đoạn kết luận mẫu:**

> “Trong một bảng học tập giả định gồm 8.000 người được phân 50/50, tỷ lệ confirmed theo assignment là **28,5% ở B** và **20,5% ở A**, chênh **+8,0 điểm phần trăm**. Tuy nhiên có **5% control thấy B** và **15% treatment chưa thấy B**. Chênh lệch theo exposure là **+10 đpt** nhưng không tự mang ý nghĩa nhân quả vì exposure không được randomize độc lập. Trước quyết định rollout, cần kiểm tra log identity, tính ổn định của assignment, spillover qua tồn kho/referral và phương sai theo đơn vị randomization. Khoảng tin cậy minh họa chỉ áp dụng dưới giả định các user độc lập và không interference.”

Đây là ví dụ **số liệu được dựng**, không phải kết quả một thử nghiệm thật.

## 32. Những lỗi phổ biến và cách phòng tránh

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi assigned=B đồng nghĩa exposed=B | Che crossover và treatment không render | Lưu và audit Z, D riêng |
| Lọc người chưa exposed khỏi nhánh B | Phá ngẫu nhiên hóa, tăng selection bias | ITT giữ mọi đơn vị gán ban đầu đủ điều kiện |
| Đếm session như user độc lập | n bị phóng đại, SE quá nhỏ | Đúng grain hoặc cluster SE theo user |
| Không có SRM nên tuyên bố không contamination | SRM và leakage là hai phép đo khác | Audit render variants và identity |
| Gọi người A bị mất stock do B là “A đã thấy B” | Nhầm spillover với exposure trực tiếp | Đo stock/network và exposure mapping |
| Lấy ITT/first-stage làm ATE cho mọi người | Cần IV assumptions; có thể chỉ là LATE | Nêu exclusion, monotonicity, no interference và population |
| Gộp user cross-device không nhất quán | Một người nhận nhiều variant | Canonical identity, sticky assignment và log lịch sử |
| Chỉ xem treatment conversion, không xem Control trend | Bỏ qua spillover và sự kiện hệ thống | Theo dõi control theo market, thời gian, saturation |
| Randomize user trong thị trường có tồn kho chung rồi mặc định SUTVA | Outcome phụ thuộc assignment người khác | Cluster/saturation design hoặc estimand interference |
| Randomize cửa hàng nhưng phân tích như user random | Pseudoreplication | SE/inference theo cluster, đủ số cluster |
| Dùng DEFF ICC như một hệ số bất biến cho mọi KPI | Precision ước tính sai | Kiểm tra ICC theo outcome/design |
| Phân nhóm người “không bị ảnh hưởng” sau treatment | Post-treatment selection | Định nghĩa exposure mapping/triggers trước |
| Cho outcome chưa đủ 7 ngày thành 0 | Tạo lệch treatment nếu data latency khác | Maturity gate hoặc xử lý censoring/missing phù hợp |
| Tắt experiment khác rồi loại tất cả người từng cùng tham gia | Có thể đổi estimand và tạo selection | Mutual exclusion/factorial design từ trước |
| Bật full rollout vì ITT dương mà không xem tồn kho | 100% saturation có effect khác thử nghiệm 50% | Thử nghiệm policy-level, guardrails, congestion |
| Chạy t-test trên 1.000.000 event không độc lập | p-value ảo tưởng | Đúng unit, SE theo randomization/interference |
| Phân tích exposure log sau outcome | Vi phạm thứ tự thời gian | assigned_at/exposed_at trước cửa sổ Y |
| Chỉ báo p-value mà giấu contamination/missing | Thiếu minh bạch và khó tái lập | Báo n, numerator/denominator, ITT, leakage, CI/limits |

## 33. Bài tập thực hành độc lập

### Đề bài A: ITT, contamination và as-treated

Một thử nghiệm **giả định riêng** của một nền tảng đặt thuê gán **3.000 người vào A** và **3.000 người vào B**, mỗi người một outcome nhị phân confirmed và đủ bảy ngày quan sát. Dữ liệu đã tổng hợp đúng grain người:

| Assignment | Exposure B | Người dùng | Confirmed |
| --- | --- | ---: | ---: |
| **A** | **Không** | **2.400** | **480** |
| **A** | **Có** | **600** | **180** |
| **B** | **Không** | **450** | **90** |
| **B** | **Có** | **2.550** | **765** |

Không giả định exposure được randomize, và **chưa xác minh có interference hay không**.

Yêu cầu:

1. Đối soát tổng số người và confirmed, tính rate A/B **theo assignment**.
2. Tính ITT chênh lệch **B − A**, tính bằng **điểm phần trăm**.
3. Tính phần trăm **control contamination**, phần trăm **B không exposure** và chênh exposure giữa B và A.
4. So tỷ lệ confirmed **theo exposure**, nhưng giải thích tại sao không thể tự xem đây là causal effect.
5. Tính tỷ số ITT / exposure gap và nêu **những điều kiện cần** trước khi gọi nó là LATE/CACE.
6. Nếu stock listing chia sẻ giữa user A và B, điều gì cần kiểm tra trước khi báo CI như người độc lập?

### Đề bài B: lựa chọn đơn vị randomization

Một thay đổi sắp xếp listing được triển khai trong thị trường có sản phẩm độc quyền, một listing có thể chỉ được một người đặt trong cùng giờ. Người dùng cùng thị trường cạnh tranh tồn kho, nhưng giữa một số thị trường có giao dịch liên vùng.

1. Vì sao randomize theo user có thể tạo **spillover** dù không có ai nhìn sai variant?
2. Randomize theo thị trường có tự giải quyết hết spillover không? Nêu một điều kiện.
3. Nếu chỉ có **4 thị trường**, mỗi thị trường 20.000 user, có thể coi 80.000 user là 80.000 assignment độc lập không?
4. Nếu muốn tách direct effect và spillover effect, thiết kế hai giai đoạn nên có những mức gán nào?

### Đề bài C: phản biện dashboard

Một dashboard ghi: “SRM p=0,83, vì vậy A/B không nhiễm chéo; as-treated conversion cao hơn 12 đpt nên bật B cho toàn bộ thị trường.” Hãy viết lại tối thiểu bốn điểm cần bổ sung trước khi có thể ra quyết định.

## 34. Tự đối chiếu bài tập

### Đáp án A

**1. Theo assignment:**

- A: \(2.400+600=\mathbf{3.000}\), confirmed \(480+180=\mathbf{660}\), rate **660/3.000 = 22,0%**.
- B: \(450+2.550=\mathbf{3.000}\), confirmed \(90+765=\mathbf{855}\), rate **855/3.000 = 28,5%**.
- Tổng **6.000 người**, **1.515 confirmed**, không được cộng với bộ 8.000 người của ví dụ chính.

**2. ITT:** \(28,5\%-22,0\%=\boxed{+6,5\ \mathrm{đpt}}\).

**3. Audit exposure:**

\[
\text{A thấy B}=\frac{600}{3.000}=\mathbf{20\%},
\qquad
\text{B không thấy B}=\frac{450}{3.000}=\mathbf{15\%}.
\]

\[
P(D=1\mid Z=B)=\frac{2.550}{3.000}=85\%,
\quad
P(D=1\mid Z=A)=20\%,
\quad
\boxed{\Delta_D=65\ \mathrm{đpt}}.
\]

**4. Theo exposure:**

- Exposed B: \(600+2.550=\mathbf{3.150}\) người, confirmed \(180+765=\mathbf{945}\), rate **30%**.
- Không exposure B: \(2.400+450=\mathbf{2.850}\) người, confirmed \(480+90=\mathbf{570}\), rate **20%**.
- As-treated chênh **+10 đpt**, chỉ là **association** nếu exposure không được ngẫu nhiên hóa, có thể bị confounding/selection.

**5. Tỷ số:** \(6,5/65=\mathbf{0,10}\), tương ứng **10 đpt** nếu dùng cùng thang tỷ lệ. Chỉ có thể diễn giải IV/LATE theo *compliers* khi assignment ngẫu nhiên hợp lệ, có first stage, **exclusion restriction**, **monotonicity**, consistency, no interference và điều kiện nhận diện phù hợp. Không phải hiệu ứng của mọi người dùng và không suy ra chỉ từ số học.

**6.** Kiểm tra ai chia sẻ listing, stock depletion, thị trường/network, tương quan outcome, đơn vị randomization và số cụm. Nếu outcome phụ thuộc assignment người khác, **CI Bernoulli độc lập** và estimand full rollout có thể không phù hợp; cần thiết kế/inference xét interference.

### Đáp án B

1. Người B có thể chiếm listing, khiến A không thể đặt, dù A chỉ nhìn giao diện A. Đây là **spillover qua nguồn lực chung**.
2. Không tự hết: nếu user ở thị trường X vẫn đặt listing thuộc thị trường Y, **interference xuyên cụm** còn tồn tại. Cluster phải phản ánh ranh giới ảnh hưởng thật.
3. **Không.** Chỉ có bốn thị trường là **bốn đơn vị gán**, không phải 80.000 randomizations độc lập. Inference thông thường có thể rất không ổn định, cần bổ sung cụm hoặc thay thiết kế.
4. Có thể randomize cluster vào các mức **0%, 50%, 100%** saturation, rồi randomize user trong cluster 50%; báo rõ direct/spillover estimands và kiểm tra giao thoa giữa cluster.

### Đáp án C

Một phản biện phù hợp:

> “SRM p=0,83 chỉ cho biết **chưa phát hiện lệch số lượng assignment** theo phép thử đã chọn; nó không đo control có thấy B, user có thấy cả A và B, hay spillover qua tồn kho. Cần báo **ITT theo assignment**, cỡ mẫu/tử số/mẫu số và outcome trưởng thành; audit **control contamination, treatment non-exposure, identity và exposure timestamps**; kiểm tra **interference, đơn vị randomize và SE/CI phù hợp**. Chênh lệch as-treated +12 đpt chưa tự là tác động nhân quả; và khi triển khai 100% thị trường, cân bằng stock/network có thể khác thử nghiệm phân bổ một phần.”

Chỉ sau khi xử lý các giới hạn và xem cả guardrails, hiệu quả kinh doanh kỳ vọng, chi phí và năng lực thị trường mới có cơ sở cho quyết định rollout.

## 35. Checklist trước khi công bố A/B test có nguy cơ nhiễm chéo

- [ ] Câu hỏi kinh doanh, **treatment policy, control và estimand** được mô tả trước khi nhìn kết quả.
- [ ] Có định nghĩa **randomization unit, observation unit, analysis unit, interference unit**.
- [ ] Assignment được ghi một lần, đúng canonical identity, đúng bucket và được giữ ổn định.
- [ ] Đã kiểm tra cross-device, guest→login, cookie reset, người nhiều tài khoản và mapping identity.
- [ ] Có log riêng cho **Z assignment, D exposure, engagement và Y outcome**, cùng timestamp.
- [ ] Có bằng chứng exposure xảy ra **trước outcome**, không ghép muộn.
- [ ] Đã audit **control exposure B, B không exposure, người thấy hai variant** và lỗi flag.
- [ ] **SRM trên assignment** được kiểm tra; không dùng SRM thay contamination audit.
- [ ] Có flow counts từ assigned → eligible at t0 → matured → observed outcome → analyzed.
- [ ] Không lọc dựa trên **click, dwell time hoặc exposure hậu assignment** cho primary ITT nếu không có thiết kế nhận diện riêng.
- [ ] Primary ITT theo assignment được báo với tử số/mẫu số và đơn vị điểm phần trăm.
- [ ] As-treated được gắn nhãn mô tả; không tự xem là causal effect.
- [ ] Nếu dùng IV/Wald ratio để hỏi exposure effect, giả định **exclusion, monotonicity, consistency, no interference** được biện hộ.
- [ ] Đã kiểm tra nguồn lực chung: listing, seller, queue, giá động, referrals và network.
- [ ] Có kế hoạch cho **interference trong/xuyên cluster**; không chỉ kiểm tra user thấy sai UI.
- [ ] Nếu randomize cluster, báo số cluster/arm, kích thước cluster, ICC/DEFF và cách suy luận.
- [ ] Không áp **independent-user SE** cho dữ liệu cluster/repeated-session/interference khi không phù hợp.
- [ ] Có kiểm tra khác biệt outcome theo platform, market, exposure timing và app version mà không p-hack theo nhóm.
- [ ] Có phân biệt hiệu ứng của phân bổ B cho một phần người với hiệu ứng **full rollout/saturation 100%**.
- [ ] Đã cân nhắc thử nghiệm chồng lớp, caching, rollout mềm và thay đổi trải nghiệm ngoài chủ đích.
- [ ] Guardrails về tồn kho, thời gian phục vụ, giá và tác động sang bên kia thị trường được báo.
- [ ] Kết quả có ước lượng, **CI/độ bất định theo thiết kế**, ý nghĩa kinh doanh và giới hạn suy luận.
- [ ] Dữ liệu, định nghĩa metric, version feature, assignment logs, identity map và quyết định dừng/tiếp tục được lưu để tái lập.

**Ghi nhớ:** **Nhiễm chéo** hỏi *“người dùng có nhận đúng variant được gán không?”*; **spillover** hỏi *“treatment của người khác có làm outcome của tôi đổi không?”*; còn **tính độc lập** hỏi *“chúng ta có bao nhiêu đơn vị thực sự độc lập để suy luận?”*. Ba câu hỏi cần ba nhóm bằng chứng. ITT thường là điểm xuất phát phù hợp cho **tác động của assignment**, nhưng không tự là hiệu ứng của exposure thật hay rollout toàn hệ thống. Muốn chuyển một A/B test thành khuyến nghị có căn cứ, phải audit identity, assignment, exposure, outcome và cơ chế chia sẻ nguồn lực; rồi dùng thiết kế và sai số chuẩn phù hợp với đơn vị ảnh hưởng thực tế.
