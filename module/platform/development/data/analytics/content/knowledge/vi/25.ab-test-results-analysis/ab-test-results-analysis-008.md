# Nhận diện rủi ro xem kết quả nhiều lần rồi dừng khi vừa đạt ý nghĩa thống kê

Một A/B test có thể được thiết kế để kết thúc sau **12.000 khách đủ điều kiện** nhưng lại được tuyên bố “thành công” ngay khi dashboard lần đầu hiển thị **p-value nhỏ hơn 0,05**. Quyết định đó tưởng như dựa trên thống kê, song thực chất đã **thay đổi quy tắc lấy mẫu dựa vào chính kết quả**. Nếu phép kiểm định được thiết kế cho **một lần đọc tại cỡ mẫu cố định**, việc liên tục xem và dừng ở lần đầu đạt ý nghĩa thống kê có thể làm tăng xác suất **kết luận nhầm có tác động khi thực tế không có tác động**.

Trong chương **Đọc kết quả A/B test** của module **DATA_ANALYTICS**, bài này hướng dẫn nhận diện **peeking** (nhìn kết quả trung gian), **optional stopping** (quyết định dừng theo kết quả quan sát), cách ghi nhận các lần xem kết quả và các phương án phân tích đúng thiết kế. Nội dung gắn với mục tiêu của DATA_ANALYTICS: biến câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm và đưa ra khuyến nghị có căn cứ.

**Dữ liệu conversion, chi phí, khách hàng và ngày tháng dưới đây đều giả định để học phương pháp.** Các ô Python dành cho người học tự thực hành; lượt biên soạn bài không chạy Python, không kiểm định kết quả bằng thực thi và không thay thế bước Content QA học thuật sau này.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **p-value được tính cho một thời điểm cố định** không tự giữ mức sai lầm 5% khi xem nhiều lần rồi dừng ở lần thuận lợi.
2. Phân biệt **xem dashboard để kiểm tra chất lượng và an toàn** với **xem p-value hiệu quả để quyết định dừng và kết luận**.
3. Tính chênh tỷ lệ, thống kê z và p-value hai phía cho các lần nhìn **cộng dồn** của một A/B test nhị phân.
4. Hiểu vì sao công thức \(1-(1-\alpha)^m\) chỉ là minh họa **khi các phép thử độc lập**, không phải mức lạm phát chính xác của nhiều lần xem cùng mẫu cộng dồn.
5. Nhận diện rủi ro **tăng lỗi loại I, chọn kết quả cực đoan, phóng đại hiệu ứng và diễn giải CI sai** sau khi dừng theo ý nghĩa thống kê.
6. Thiết kế trước **fixed-horizon**, hoặc **group-sequential với ngân sách alpha**, hoặc thủ tục **anytime-valid** khi thật sự cần nhìn liên tục.
7. Giải thích cách dùng quy tắc **Bonferroni cho các lần xem đã chốt trước** như một phương án đơn giản, bảo thủ để kiểm soát lỗi loại I.
8. Phân biệt **p-value chuẩn, p-value điều chỉnh, confidence interval thông thường, CI đồng thời theo số lần xem đã chốt** và **confidence sequence**.
9. Kiểm tra **đủ cửa sổ outcome, sample ratio mismatch, guardrail, phân nhóm và metric plan** trước khi diễn giải bất kỳ tín hiệu hiệu quả nào.
10. Viết báo cáo A/B có ghi **số lần nhìn, quy tắc dừng, kích thước mẫu, chênh, độ bất định và kết luận hợp lệ theo thiết kế**.

## 2. Vấn đề kinh doanh và hợp đồng đo lường

Giả sử sản phẩm thử một luồng xác nhận booking mới. Đơn vị randomization là **khách hàng**; mỗi khách được gán **control** hoặc **treatment** theo tỷ lệ 50:50. KPI chính được chốt trước là:

> **Tỷ lệ khách có ít nhất một booking confirmed trong 7 ngày kể từ assignment**.

Đây là conversion theo **khách được phân nhóm (intention-to-treat, ITT)**, không phải tỷ lệ của riêng khách đã mở màn hình mới. Nhờ giữ đúng toàn bộ khách assigned, thiết kế bảo vệ phép so sánh ngẫu nhiên trước vấn đề lựa chọn sau phân nhóm.

### 2.1. Một kế hoạch hợp lệ ban đầu

| Thành phần | Thiết kế minh họa |
| --- | --- |
| **Câu hỏi chính** | Treatment có làm thay đổi conversion 7 ngày không? |
| **Giả thuyết null** | \(H_0:p_T=p_C\) |
| **Đối thuyết** | \(H_1:p_T\ne p_C\) — **hai phía** |
| **Đơn vị randomization** | `user_id`, một khách/nhánh |
| **Phân bổ** | 50% control, 50% treatment |
| **Metric chính** | Có ít nhất một booking confirmed trong 7 ngày tính từ assignment |
| **Ngưỡng danh nghĩa** | \(\alpha=0{,}05\), hai phía |
| **Cỡ mẫu cố định dự kiến cho ví dụ** | **6.000 khách/nhánh**, tổng **12.000** |
| **Phân tích khẳng định ban đầu** | **Một lần** sau khi 12.000 khách có outcome 7 ngày đã đủ thời gian quan sát |
| **Guardrail** | Crash, payment failure, latency và tính toàn vẹn randomization |
| **Không được phép nếu chưa thiết kế lại** | Xem p-value thường mỗi 1.000 khách rồi dừng ngay tại lần đầu p<0,05 |

Dữ liệu trong bài có **sáu đợt khách đủ điều kiện đã hoàn thành cửa sổ 7 ngày**, mỗi đợt bổ sung **1.000 khách mỗi nhánh**. Không có khách bị chuyển nhánh, và mỗi khách được tính đúng một lần.

**Cỡ mẫu 6.000/nhánh ở đây được chọn để minh họa optional stopping, không phải khẳng định đã đạt power cần thiết cho bất kỳ MDE nào.** Bài sẽ trình bày cách lập kế hoạch power riêng.

### 2.2. Khác nhau giữa thời điểm đăng ký và thời điểm kết quả chín

Nếu hôm nay đã có 6.000 khách được phân treatment nhưng nhiều người mới assigned 2 ngày, **không thể** gọi tất cả “không confirmed sau 7 ngày” là outcome=0. Một lần xem hợp lệ phải ghi:

- số khách đủ điều kiện và được assigned theo nhánh;
- số khách **đã đủ 7 ngày** theo dõi;
- thời điểm khóa outcome/event-time và watermark xử lý log đến muộn;
- cohort được chọn để phân tích có đối xứng hay không;
- lịch nhận và xử lý các event booking confirmed.

Nếu cách chọn khách “đã mature” khác nhau giữa nhánh, có thể tạo sai lệch **ngay trước khi bàn tới optional stopping**. Trong bộ dữ liệu minh họa, mỗi đợt đều đã mature, nên các phép tính không bị vấn đề này.

## 3. Ví dụ sáu lần nhìn: đạt p<0,05 rồi mất ý nghĩa thống kê

Dưới đây là chuỗi conversion **cộng dồn** được cố ý xây dựng để minh họa sự dao động của một thử nghiệm. Mỗi lần nhìn bổ sung đúng **1.000 khách mỗi nhánh** có outcome 7 ngày đã hoàn chỉnh.

| Lần nhìn | Khách/nhánh cộng dồn | Confirmed control cộng dồn | Confirmed treatment cộng dồn | Chênh T − C |
| --- | ---: | ---: | ---: | ---: |
| **1** | 1.000 | 100 | 115 | **+1,50 pp** |
| **2** | 2.000 | 200 | 245 | **+2,25 pp** |
| **3** | 3.000 | 300 | 355 | **+1,83 pp** |
| **4** | 4.000 | 400 | 455 | **+1,38 pp** |
| **5** | 5.000 | 500 | 552 | **+1,04 pp** |
| **6 — cỡ mẫu cuối dự kiến** | 6.000 | 600 | 648 | **+0,80 pp** |

Tất cả số confirmed cộng dồn đều tăng hoặc giữ nguyên; không có booking “biến mất”. Các số **không phải dữ liệu đo từ một A/B test có thật**, và cũng không chứng minh giả thuyết null đúng hay sai trong tổng thể. Chúng chỉ cho thấy **một đường đi có thể xảy ra của các thống kê tạm thời**.

### 3.1. Lần nhìn thứ hai: tín hiệu có vẻ đạt 5%

Tại 2.000 khách/nhánh:

\[
\hat p_C=\frac{200}{2000}=0{,}10,
\qquad
\hat p_T=\frac{245}{2000}=0{,}1225.
\]

Chênh lệch tỷ lệ quan sát:

\[
\hat\Delta_2
=\hat p_T-\hat p_C
=0{,}0225
=\boxed{+2{,}25\text{ điểm phần trăm}}.
\]

Với kiểm định z hai tỷ lệ dưới \(H_0:p_T=p_C\), tỷ lệ gộp:

\[
\hat p_{\mathrm{pool}}
=\frac{200+245}{2000+2000}
=\boxed{0{,}11125}.
\]

Sai số chuẩn **dưới null bằng nhau**:

\[
SE_0
=\sqrt{\hat p_{\mathrm{pool}}(1-\hat p_{\mathrm{pool}})
\left(\frac1{n_C}+\frac1{n_T}\right)}.
\]

Do đó:

\[
z_2=\frac{\hat\Delta_2}{SE_0}
\approx 2{,}26,
\qquad
p_{\text{two-sided}}\approx\boxed{0{,}024}.
\]

**Nếu đây là thời điểm duy nhất đã được chốt trước để kiểm định một giả thuyết ở mức 5%**, p-value khoảng 0,024 có thể được đọc theo quy trình fixed-horizon tương ứng. Nhưng **nếu kế hoạch vốn là 6.000/nhánh và nhóm liên tục xem nhiều lần cho đến khi p nhỏ**, thì việc dừng ngay lúc này **không thể tự viện dẫn mức sai lầm loại I 5% của kiểm định một lần**.

### 3.2. Lần nhìn cuối: kết luận theo fixed-horizon lại khác

Tại 6.000 khách/nhánh:

\[
\hat p_C=\frac{600}{6000}=0{,}100,
\qquad
\hat p_T=\frac{648}{6000}=0{,}108.
\]

Chênh lệch:

\[
\hat\Delta_6
=0{,}108-0{,}100
=\boxed{+0{,}80\text{ pp}}.
\]

Tỷ lệ gộp là \(1248/12000=0{,}104\). Khi tính z hai phía:

\[
z_6\approx1{,}44,
\qquad
p_{\text{two-sided}}\approx\boxed{0{,}151}.
\]

Vì \(0{,}151>0{,}05\), **một kiểm định fixed-horizon chỉ đọc ở lần sáu sẽ không bác bỏ \(H_0\)** trong ví dụ.

**Không kết luận:** “Ở lần thứ hai treatment có tác động, nhưng đến lần thứ sáu tác động biến mất”. Chênh mẫu và p-value biến đổi khi thêm dữ liệu; mỗi lần nhìn dùng một mẫu tích lũy có độ bất định. Quan trọng nhất: **“không bác bỏ” ở lần cuối không có nghĩa đã chứng minh treatment không có tác động**.

### 3.3. Chênh điểm cũng bị “kéo đẹp” khi dừng tại lần thuận lợi

Ước lượng điểm:

- tại lần 2: **+2,25 pp**;
- tại lần 6: **+0,80 pp**.

Nếu chỉ công bố lần 2 vì đã chạm p<0,05, ta có thể **phóng đại độ lớn hiệu ứng trong báo cáo** so với khi đọc đủ cỡ mẫu được lập kế hoạch. Cơ chế chọn một lần nhìn có kết quả lớn là một dạng **selection/winner's curse**. Nhưng một đường đi đơn lẻ không chứng minh cỡ hiệu ứng thật bằng 0,80 pp; cả hai đều là ước lượng có sai số.

### 3.4. P-value nhỏ ở một thời điểm trả lời câu hỏi gì?

Một p-value hợp lệ tại một **thời điểm kiểm định cố định** được diễn giải về phân phối thống kê dưới \(H_0\) và các điều kiện của kiểm định. Nó **không** là:

- xác suất \(H_0\) đúng;
- xác suất sản phẩm mới sẽ thành công;
- xác suất hiệu ứng lớn hơn ngưỡng kinh tế;
- bảo đảm hiệu ứng điểm sẽ giữ nguyên khi thu thập thêm dữ liệu;
- giấy phép để thử liên tục mọi thời điểm rồi chỉ giữ lần có p nhỏ nhất.

## 4. Tại sao xem nhiều lần làm tăng rủi ro kết luận sai?

### 4.1. Sai lầm loại I và ý nghĩa của alpha

Ở **một phép kiểm định** được thiết kế phù hợp với giả thuyết và thời điểm đọc đã chốt:

\[
P(\text{bác bỏ }H_0\mid H_0\text{ đúng})
\le \alpha.
\]

Nếu lấy \(\alpha=0{,}05\), thủ tục nhắm tới kiểm soát xác suất bác bỏ sai khoảng **5% hoặc thấp hơn** trong những lần lặp lại giả định dưới null. Đó là một **tính chất của thủ tục lấy mẫu và quyết định**, không phải thuộc tính của một con số p được xem tách khỏi quy tắc dừng.

### 4.2. Một công thức minh họa và giới hạn của nó

Nếu giả sử có \(m\) phép kiểm định **độc lập**, mỗi phép có xác suất báo sai chính xác \(\alpha\), và ta chỉ cần **ít nhất một lần** p<\(\alpha\), xác suất xảy ra ít nhất một phát hiện giả là:

\[
P(\text{ít nhất một bác bỏ sai})
=1-(1-\alpha)^m.
\]

Chẳng hạn với sáu phép thử **độc lập** ở \(\alpha=0{,}05\):

\[
1-0{,}95^6
\approx\boxed{26{,}5\%}.
\]

**Không được áp con số 26,5% như mức lỗi chính xác của sáu lần nhìn A/B cộng dồn trong ví dụ.** Khi đọc cùng một thử nghiệm ở \(n=1000,2000,\ldots,6000\), các phép thử dùng chung dữ liệu cũ và **phụ thuộc rất mạnh**. Xác suất false positive thực tế phụ thuộc lịch nhìn, tương quan giữa các thống kê, phép kiểm định và quy tắc dừng.

Giá trị của công thức trên là giúp hình dung cơ chế **“nhiều cơ hội bắt gặp một dao động may mắn”**, không phải cung cấp một hằng số áp dụng mọi monitoring schedule.

### 4.3. Hai kế hoạch tạo hai tính chất sai lầm khác nhau

**Kế hoạch A — fixed horizon:** thu thập đủ 6.000 khách/nhánh có outcome mature, tính p một lần và quyết định theo mức 0,05 đã chốt.

**Kế hoạch B — peeking:** mỗi khi thêm khách, tính p hai phía thường; **dừng ngay lần đầu p<0,05**; nếu chưa nhỏ thì tiếp tục tới 6.000/nhánh.

Ở kế hoạch B, quy tắc dừng phụ thuộc chính các dao động ngẫu nhiên của outcome. Do đó **mẫu tại thời điểm kết thúc được chọn dựa vào thống kê**, và phép kiểm định thông thường áp dụng như một phép thử đơn lẻ **không còn tự bảo đảm** lỗi loại I như kế hoạch A.

### 4.4. Chỉ “xem” có phải luôn làm hỏng phép kiểm định?

**Không.** Cần phân biệt hành vi:

- **Xem chất lượng tracking, SRM, tỷ lệ exposure, crash, payment failure** để bảo vệ thí nghiệm mà **không thay quy tắc dừng hiệu quả**: đây là monitoring cần thiết, vẫn phải có chính sách xử lý sự cố.
- **Nhìn bảng hiệu quả tạm thời** nhưng giữ đúng thời điểm phân tích cuối, cỡ mẫu và metric plan đã chốt, không ra quyết định hoặc chỉnh thiết kế dựa vào kết quả: việc nhìn không nhất thiết thay đổi phân phối của thủ tục cuối. Tuy vậy nên giới hạn quyền truy cập/ghi log để tránh hành vi thay đổi kế hoạch vô thức.
- **Nhìn p-value hiệu quả rồi dừng, kéo dài, đổi KPI, thay cohort hoặc chọn phân khúc thuận lợi**: đây là **data-dependent decision** cần một thiết kế suy luận khác, nếu không có thể làm sai mức lỗi công bố.

Nói “chỉ xem chứ không làm gì” **không đủ** nếu thực tế người quản lý đã thay rollout, dừng nhận khách, mở rộng thí nghiệm hoặc đổi quy tắc phân tích vì thấy kết quả.

## 5. Các dạng peeking và optional stopping trong thực tế

| Hành vi | Vì sao có rủi ro? | Cách phòng ngừa |
| --- | --- | --- |
| Kiểm tra p-value mỗi sáng, thấy <0,05 thì dừng | Tạo nhiều cơ hội phát hiện giả | Fixed horizon hoặc thiết kế sequential hợp lệ |
| Dừng khi chênh tăng trên một ngưỡng và CI vừa loại 0 | Định điều kiện dừng trên dữ liệu kết quả | Thiết kế tiêu chí dừng/CI cho nhiều lần xem |
| Khi p=0,07 thì tuyển thêm 2.000 khách | Nâng cỡ mẫu sau khi nhìn p, thay quy tắc thiết kế | Chốt sample size/power trước; adaptive design hợp lệ nếu cần |
| Đổi primary metric từ confirmed 7d sang click 1d vì metric mới thắng | Multiple testing và chọn outcome | Chốt primary, hierarchy/multiplicity; ghi rõ exploratory |
| Chọn riêng Android vì toàn bộ test p=0,08 còn Android p=0,02 | Chọn phân khúc hậu nghiệm | Pre-specify phân khúc/tương tác, điều chỉnh multiple testing |
| Thử các cửa sổ 3, 5, 7, 14 ngày rồi giữ cửa sổ p nhỏ | Thay estimand theo kết quả | Chốt window, mature và cutoff trước |
| Chỉ giữ người đã exposure sau khi thấy conversion | Selection sau randomization | Ưu tiên ITT; diagnostic exposure tách riêng |
| Đọc kết quả khi treatment đã mature lâu hơn control | Khác thời gian quan sát, rủi ro bias | Cùng quy tắc maturity theo assignment |
| Dừng khi guardrail crash tăng mạnh | Có thể là **quyết định an toàn chính đáng** | Dừng theo safety policy, ghi rõ hiệu quả chính **chưa được khẳng định** |
| Dừng khi tài nguyên ngân sách hết, độc lập outcome | Không tự là optional stopping theo outcome | Ghi nguyên nhân và phân tích theo quy tắc đã dự kiến; vẫn xem tính đại diện |

**Optional stopping không phải mọi loại dừng sớm đều sai.** Dừng vì sự cố an toàn, mất dữ liệu, lỗi sản phẩm hoặc ràng buộc vận hành có thể là cần thiết. Sai là **tuyên bố mức tin cậy của một thủ tục fixed-horizon không còn đúng với cách đã thực sự dừng/đọc**.

## 6. Các lựa chọn hợp lệ trước khi chạy thí nghiệm

### 6.1. Phương án A: fixed-horizon và một lần đọc chính

Quy tắc:

1. Chốt metric/estimand, giả thuyết, loại kiểm định, \(\alpha\), minimum detectable effect (MDE), power và cỡ mẫu trước khi mở test.
2. Thu thập đủ **6.000 khách/nhánh** được randomize theo plan của ví dụ.
3. Bảo đảm **cửa sổ 7 ngày đã mature** và sự kiện đến muộn được xử lý nhất quán.
4. Chạy **một lần kiểm định khẳng định** ở cỡ mẫu đã chốt.
5. Trong thời gian thí nghiệm vẫn giám sát **SRM, hạ tầng và guardrail** theo chính sách an toàn riêng.

**Ưu điểm:** dễ hiểu, dễ audit, giảm nguy cơ chọn mốc thuận lợi. **Nhược điểm:** không tự cho phép dừng sớm để tuyên bố thắng/thua trên cơ sở p thông thường; có thể cần ngân sách và thời gian cố định.

### 6.2. Phương án B: group-sequential với lịch nhìn và alpha được chốt trước

Nếu cần dừng sớm khi bằng chứng đủ mạnh, có thể **thiết kế nhiều lần phân tích trung gian** (*interim looks*).

Bản thiết kế cần chốt:

- số lần nhìn và **information time** (ví dụ 25%, 50%, 75%, 100% thông tin mục tiêu), không chỉ ngày lịch;
- ngưỡng bác bỏ ở mỗi lần nhìn hoặc một **hàm chi tiêu alpha (alpha-spending)**;
- tiêu chí dừng vì **efficacy**, vì **harm/safety** và nếu có vì **futility**;
- thủ tục tính p/CI và ước lượng hiệu ứng **đã điều chỉnh cho thiết kế sequential**;
- cách xử lý outcome chưa mature, missing, phụ thuộc/cụm và metric thứ cấp;
- maximum sample size, mức power, MDE và một thử nghiệm có thể kết thúc khi chưa vượt boundary.

Hai họ boundary thường được thảo luận:

- **O'Brien–Fleming:** rất nghiêm ngặt ở các lần nhìn sớm và nới hơn về cuối trong nhiều thiết kế chuẩn; cần tính boundary phù hợp số lần nhìn, information fraction và cấu trúc thống kê.
- **Pocock:** dùng ngưỡng tương đối đồng đều qua các lần nhìn; khác O'Brien–Fleming về phân bổ cơ hội dừng sớm.

**Không được lấy một tên boundary rồi tự đặt tất cả interim p<0,05.** Boundary phải được tính cho thiết kế và lịch nhìn thực tế, ví dụ bằng một thư viện thống kê sequential phù hợp.

### 6.3. Phương án C: Bonferroni cho hữu hạn lần nhìn đã chốt

Một thủ tục **đơn giản và bảo thủ** là quy định trước đúng **6 lần nhìn**, mỗi lần tính p-value hai phía hợp lệ dưới null, nhưng chỉ bác bỏ khi:

\[
\boxed{
p_j\le \frac{\alpha}{m}
=\frac{0{,}05}{6}
\approx0{,}00833
}.
\]

Vì bất đẳng thức hợp:

\[
P\left(\bigcup_{j=1}^{m}\{p_j\le\alpha/m\}\mid H_0\right)
\le\sum_{j=1}^{m}\alpha/m=\alpha,
\]

nên **không cần giả định các lần nhìn độc lập** để kiểm soát xác suất **có ít nhất một bác bỏ sai** ở mức 5%, miễn là p-value tại từng lần nhìn **hợp lệ theo giả thuyết null** và tập lần nhìn được chốt trước, không phát sinh tùy tiện thêm.

**Hạn chế:**

- Có thể bảo thủ, giảm power/dừng sớm so với boundary group-sequential được tối ưu.
- Không cho phép nhìn thêm lần thứ 7, thứ 8 mà tiếp tục dùng ngưỡng của 6 lần nhìn.
- Không tự giải quyết lựa chọn metric, phân khúc, thay window hoặc lỗi randomization.
- Việc báo **ước lượng hiệu ứng tại lần dừng** và CI vẫn cần minh bạch về selection; một CI thông thường tại lần đã chọn **không có ý nghĩa bao phủ đồng thời 95%** nếu không điều chỉnh.

Đây là giải pháp dạy học minh bạch, **không phải khẳng định Bonferroni luôn là thiết kế A/B tối ưu**.

### 6.4. Phương án D: always-valid tests và confidence sequences

Nếu mục tiêu là theo dõi liên tục nhiều lần, có thể dùng các công cụ **anytime-valid** được thiết kế phù hợp:

- **Always-valid p-values:** một quy trình cung cấp p-value sao cho rủi ro bác bỏ sai được kiểm soát dưới một lớp quy tắc dừng thích hợp.
- **e-process/e-values:** thống kê không âm với tính chất kỳ vọng thích hợp dưới null; một số e-process cho phép dùng **ngưỡng 1/alpha** theo bất đẳng thức Ville.
- **Confidence sequences (CS):** dãy khoảng được thiết kế để chứa tham số thật **đồng thời qua các thời điểm**, với xác suất bao phủ kiểm soát theo giả định.

Ở một e-process \(E_t\) hợp lệ dưới null, một kết quả nền tảng có dạng:

\[
\boxed{
P_{H_0}\!\left(\sup_{t\ge0} E_t\ge\frac1\alpha\right)
\le\alpha.
}
\]

Với \(\alpha=0{,}05\), ngưỡng tương ứng là **20**, **nhưng không có nghĩa cứ lấy likelihood ratio bất kỳ rồi dừng khi lớn hơn 20 sẽ hợp lệ**. Phải chứng minh đúng cấu trúc **e-process** cho null composite của hai nhóm và cơ chế dữ liệu đang dùng. Ví dụ kiểm định một tỷ lệ với \(p_0\) **biết chắc** không thể tự áp dụng như một kiểm định A/B với \(p_C=p_T\) nhưng mức baseline chưa biết.

**Một cảnh báo quan trọng:** “Anytime-valid” không phải nhãn có thể gắn cho p-value z thông thường bằng cách chạy lại mỗi ngày; cần dùng **thủ tục được thiết kế thật sự cho optional stopping** và kiểm tra giả định.

## 7. Mức power, sample size và ràng buộc kinh doanh

### 7.1. Cỡ mẫu nên dựa vào MDE, không chờ p may mắn

Giả sử kỳ vọng conversion control \(p_C=0{,}10\) và hiệu ứng tối thiểu có ý nghĩa kinh doanh là **+1,00 pp**, tức \(p_T=0{,}11\). Nếu muốn **kiểm định hai phía ở \(\alpha=0{,}05\)** với **power 80%**, cỡ mẫu gần đúng cho hai tỷ lệ độc lập, phân bổ 1:1 là:

\[
n_{\text{mỗi nhánh}}
\approx
\frac{\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+
z_{1-\beta}\sqrt{p_C(1-p_C)+p_T(1-p_T)}
\right]^2}
{(p_T-p_C)^2},
\]

trong đó \(\bar p=(p_C+p_T)/2=0{,}105\).

Phép tính xấp xỉ này cho cỡ mẫu khoảng **14.700–14.800 khách/nhánh** (chưa cộng dự phòng tổn thất, clustering hoặc điều chỉnh thiết kế sequential). Điều đó có nghĩa **6.000/nhánh của ví dụ đường đi chưa chắc đủ power để phát hiện +1 pp**.

Nếu có nhiều lần nhìn theo group-sequential, cần **tính lại power và maximum sample size cho chính thiết kế đó**, không dùng máy móc công thức fixed-horizon như thể alpha không được phân bổ.

### 7.2. Ngưỡng hiệu quả kinh doanh khác ngưỡng p-value

Giả sử thêm một khách có booking confirmed mang lại **150.000 VND lãi đóng góp biên**, và treatment tăng chi phí **15.000.000 VND trên mỗi 10.000 khách** được triển khai.

Với \(\Delta=p_T-p_C\), lợi ích ròng **theo phép ngoại suy điểm, nếu hiệu ứng có thể suy rộng và mọi giả định kinh tế đúng**, là:

\[
B(\Delta)=10.000\times150.000\times\Delta-15.000.000.
\]

Điểm hòa vốn:

\[
B(\Delta)=0
\iff
\Delta=\frac{15.000.000}{10.000\times150.000}
=\boxed{0{,}01=+1{,}00\text{ pp}}.
\]

Nếu dùng **chênh điểm ở lần 2** \(+2,25\) pp:

\[
B(0{,}0225)
=33.750.000-15.000.000
=\boxed{+18.750.000\text{ VND}}.
\]

Nếu dùng **chênh điểm ở lần 6** \(+0,80\) pp:

\[
B(0{,}008)
=12.000.000-15.000.000
=\boxed{-3.000.000\text{ VND}}.
\]

**Chỉ riêng việc chọn lần nhìn đã thay đổi câu chuyện kinh tế từ lãi dương sang lãi âm trong phép tính giả định.** Cả hai phép tính đều dùng hiệu ứng ước lượng điểm và giữ margin/cost cố định, **không chứng minh ROI thực**. Một quyết định đúng phải xét khoảng bất định, guardrail, khách thực sự đủ điều kiện và khả năng suy rộng.

## 8. Đọc khoảng tin cậy khi có nhiều lần nhìn

### 8.1. CI thông thường chỉ bảo đảm theo thủ tục và thời điểm hợp lệ

Với hai tỷ lệ và một thời điểm cố định, CI Wald xấp xỉ cho hiệu số tỷ lệ có dạng:

\[
\hat\Delta
\pm z_{1-\alpha/2}
\sqrt{
\frac{\hat p_T(1-\hat p_T)}{n_T}
+\frac{\hat p_C(1-\hat p_C)}{n_C}
}.
\]

Tại lần cuối trong ví dụ:

\[
\hat\Delta_6=0{,}008,
\quad SE_{\text{unpooled}}\approx0{,}00557,
\]

nên CI Wald hai phía 95% xấp xỉ:

\[
0{,}008\pm1{,}96\times0{,}00557
\ \Rightarrow\
\boxed{[-0{,}29;\ +1{,}89]\text{ pp}}.
\]

Khoảng này **bao gồm 0** và **bao gồm ngưỡng hòa vốn +1 pp**. Không có cơ sở kết luận chắc rằng hiệu ứng dương hoặc chắc rằng vượt ngưỡng kinh tế, theo thủ tục suy luận fixed-horizon đang minh họa.

**Cần lưu ý:** đây là **CI Wald gần đúng**, không phải CI tối ưu cho mọi cỡ mẫu, tỷ lệ hiếm, cụm hoặc phân tích tuần tự. Nếu nhóm chọn dừng ở một lần nhìn thuận lợi, CI 95% thông thường tại lần nhìn ấy **không tự có bảo đảm bao phủ đồng thời** qua mọi cơ hội dừng.

### 8.2. Khoảng đồng thời theo sáu lần nhìn

Với đúng sáu lần nhìn được chốt, có thể dùng **Bonferroni-adjusted intervals**: xây mỗi CI với mức lỗi \(\alpha/6\), tức mức tin cậy khoảng **99,1667% mỗi lần**.

Khi các CI thành phần có bao phủ hợp lệ, bất đẳng thức hợp cho thấy **xác suất ít nhất một khoảng không chứa tham số thật** trên sáu lần không vượt 5%. Tại từng lần, khoảng rộng hơn CI 95% thường; nếu tất cả sáu khoảng cùng chứa giá trị thật thì ta được bảo vệ trước việc chọn một trong sáu lần để xem.

**Nhưng:** đây vẫn là thủ tục chỉ cho **sáu thời điểm đã định**. Với số lần nhìn tùy ý hoặc vô hạn, cần confidence sequence hay một thiết kế phù hợp khác. Và CI Wald cho tỷ lệ có thể không đạt bao phủ chính xác khi mẫu nhỏ, nên Bonferroni **không sửa tính không hợp lệ của khoảng thành phần**.

### 8.3. Ước lượng sau dừng sớm cũng cần được giải thích

Một kiểm định sequential hợp lệ có thể kiểm soát false positives, nhưng **ước lượng điểm tại thời điểm vượt boundary** vẫn có thể bị **selection bias** nếu chỉ báo những thí nghiệm dừng vì hiệu quả.

Do đó, báo cáo tốt nên cung cấp:

- cỡ mẫu và thời điểm dừng thực tế;
- số lần nhìn và boundary;
- chênh mẫu quan sát và đơn vị;
- p-value/CI **đúng với thủ tục sequential đã dùng** khi cần suy luận khẳng định;
- độ nhạy của ước lượng và rủi ro winner's curse;
- ngưỡng lợi ích và guardrail.

Không chỉ thay ngưỡng p từ 0,05 thành một số nhỏ hơn rồi tự khẳng định **mọi estimate và CI thường** đều được sửa đúng.

## 9. Khi nào được dừng sớm mà vẫn hành xử có trách nhiệm?

### 9.1. Dừng vì an toàn

Nếu treatment gây crash nghiêm trọng, mất thanh toán hoặc lỗi ảnh hưởng khách hàng, nên có quy tắc bảo vệ như **kill switch**, giám sát thời gian thực và người chịu trách nhiệm. Dừng vì an toàn có thể là quyết định đúng **ngay cả khi A/B chưa đủ power**.

Nhưng nếu dừng bởi guardrail, hãy kết luận:

> “Thử nghiệm đã dừng vì ngưỡng an toàn, chưa có hoặc không sử dụng bằng chứng hiệu quả khẳng định theo thiết kế.”

**Không** biến p-value efficacy tại thời điểm dừng vì crash thành một chiến thắng có mức lỗi 5% nếu không có quy tắc inference phù hợp.

### 9.2. Dừng vì không có triển vọng (futility)

Một group-sequential trial có thể dự kiến **futility boundary** để tránh tốn thêm mẫu khi xác suất đạt thành công quá thấp. Việc boundary **binding hay nonbinding**, cũng như cách nó tác động tới kiểm soát alpha và power, phụ thuộc thiết kế cụ thể.

Không dùng cách làm ngẫu hứng “p>0,2 sau 1.000 khách nghĩa là chắc chắn vô hiệu” khi MDE cần nhiều khách hơn. Non-significant không phải evidence of equivalence.

### 9.3. Dừng khi đạt bằng chứng mạnh theo thiết kế sequential

Nếu có lịch nhìn/alpha-spending hoặc luôn-hợp-lệ được định nghĩa và triển khai đúng, có thể dừng khi **cross boundary** và diễn giải theo quy trình. Cần ghi lại mốc thông tin, boundary, phương pháp, sample size, maturity và tất cả lần nhìn trước đó.

**Không được hợp thức hóa hậu nghiệm:** chạy cả tháng với p thường rồi sau khi thấy một lần p nhỏ mới tuyên bố “thử nghiệm này là sequential” nhưng không tái xây dựng được design, boundary và dữ liệu đúng.

## 10. Kiểm tra hệ thống đo lường trước mỗi lần nhìn

Peeking là rủi ro của suy luận, còn tracking có lỗi là rủi ro **dữ liệu**. Hai vấn đề có thể cùng xảy ra.

### 10.1. Đủ điều kiện và assignment

- Randomization đúng cấp `user_id`; cùng người không được nhiều variant.
- Eligibility được quyết định trước khi thấy outcome.
- Phân bổ 50:50 được kiểm tra bằng **Sample Ratio Mismatch (SRM)** trên assignment cohort.
- Không dùng exposed-only denominator rồi gọi đó là assigned population.
- Khách vào sau vẫn có cửa sổ outcome giống nguyên tắc với khách vào trước.

### 10.2. Outcome và maturity

- Event booking confirmed có khóa booking chuẩn và chống trùng.
- KPI primary tính **khách có ít nhất một booking confirmed**, không phải số booking event.
- Window 7 ngày tính từ assignment, cùng quy tắc trái đóng, phải mở.
- Có watermark/late-event policy và timestamp chuẩn.
- Chỉ dùng những khách có cửa sổ 7 ngày **đã mature** cho lần đọc tương ứng.
- Không dùng nhãn “chưa có outcome” của khách mới assigned để làm tăng/giảm conversion tùy nhánh.

### 10.3. Guardrail và quyền xem dashboard

- Monitoring độ đầy đủ event, SRM, lỗi thanh toán, crash **có thể** diễn ra liên tục.
- Cần dashboard tách **Data Quality & Safety** khỏi **Efficacy Inference**.
- Nếu dùng fixed horizon, cân nhắc **ẩn p-value hiệu quả trước ngày phân tích** với người có quyền dừng sớm vì thành công.
- Log **ai xem, lúc nào, quyết định nào được đưa ra và tại sao**.
- Nếu thay thiết kế, cần quy trình phê duyệt và ghi lại **trước khi tiếp tục phân tích**, không sửa không dấu vết.

## 11. Thực hành Python: sáu lần nhìn và kiểm soát lỗi loại I

Các ô dưới đây dùng **NumPy, pandas, SciPy** và **matplotlib** (nếu chạy phần vẽ). Mã tự chứa, không tải dữ liệu thực. Mọi số liệu đều là minh họa cho bài học.

**Nguyên tắc:** người học nên chạy các ô theo thứ tự, kiểm tra phép tính và giải thích chênh giữa p-value thường với một thiết kế nhiều lần nhìn hợp lệ. Bài không tuyên bố mã đã được thực thi trong lượt biên soạn.

### Ô 1 — Cấu hình, lịch nhìn và dữ liệu tăng thêm

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

ALPHA = 0.05
N_LOOKS_PLANNED = 6
USERS_PER_ARM_PER_LOOK = 1000
CONVERSION_WINDOW_DAYS = 7

# Các batch liên tiếp được giả định đã có outcome 7d mature.
# Đây là số liệu MINH HỌA được tạo có chủ đích.
incremental = pd.DataFrame({
    "look": [1, 2, 3, 4, 5, 6],
    "new_control_users": [1000] * 6,
    "new_treatment_users": [1000] * 6,
    "new_control_converted": [100, 100, 100, 100, 100, 100],
    "new_treatment_converted": [115, 130, 110, 100, 97, 96],
})

assert incremental["look"].tolist() == list(range(1, 7))
assert incremental["new_control_users"].gt(0).all()
assert incremental["new_treatment_users"].gt(0).all()
assert (
    incremental["new_control_converted"]
    <= incremental["new_control_users"]
).all()
assert (
    incremental["new_treatment_converted"]
    <= incremental["new_treatment_users"]
).all()
assert incremental.isna().sum().sum() == 0

print(incremental.to_string(index=False))
~~~

**Thiết kế không đổi** giữa các lần nhìn: cùng KPI, cùng thời gian 7 ngày, cùng cách định nghĩa khách và cùng tỷ lệ phân bổ. Một nhóm mới có exposure cao hơn hoặc log nhanh hơn không được tự làm thay đổi mẫu số chính ITT.

### Ô 2 — Tạo các thống kê cộng dồn

~~~python
looks = incremental[["look"]].copy()

for arm in ["control", "treatment"]:
    looks[f"n_{arm}"] = incremental[
        f"new_{arm}_users"
    ].cumsum()

    looks[f"converted_{arm}"] = incremental[
        f"new_{arm}_converted"
    ].cumsum()

    looks[f"rate_{arm}"] = (
        looks[f"converted_{arm}"] / looks[f"n_{arm}"]
    )

looks["delta"] = (
    looks["rate_treatment"] - looks["rate_control"]
)
looks["delta_pp"] = 100 * looks["delta"]

assert looks["n_control"].tolist() == [
    1000, 2000, 3000, 4000, 5000, 6000
]
assert looks["n_treatment"].tolist() == [
    1000, 2000, 3000, 4000, 5000, 6000
]
assert looks["converted_control"].tolist() == [
    100, 200, 300, 400, 500, 600
]
assert looks["converted_treatment"].tolist() == [
    115, 245, 355, 455, 552, 648
]
assert np.isclose(looks.loc[1, "delta"], 0.0225)
assert np.isclose(looks.loc[5, "delta"], 0.008)

print(looks.round(4).to_string(index=False))
~~~

Hàng `look=2` có index 1 vì `DataFrame` bắt đầu từ index 0. Không lấy chênh giữa hai dòng cộng dồn làm **số converted của batch** nếu chưa trừ đúng các số cũ; trong bài đã giữ riêng bảng incremental để đối soát.

### Ô 3 — Kiểm định z hai tỷ lệ tại từng lần nhìn

~~~python
def two_proportion_z_pvalue(
    success_control, n_control,
    success_treatment, n_treatment,
):
    """p-value hai phía cho null: p_treatment == p_control."""
    x_c = np.asarray(success_control, dtype=float)
    x_t = np.asarray(success_treatment, dtype=float)
    n_c = np.asarray(n_control, dtype=float)
    n_t = np.asarray(n_treatment, dtype=float)

    if np.any(n_c <= 0) or np.any(n_t <= 0):
        raise ValueError("Cỡ mẫu phải dương")
    if np.any(x_c < 0) or np.any(x_t < 0):
        raise ValueError("Số thành công không âm")
    if np.any(x_c > n_c) or np.any(x_t > n_t):
        raise ValueError("Số thành công không vượt n")

    rate_c = x_c / n_c
    rate_t = x_t / n_t
    pooled = (x_c + x_t) / (n_c + n_t)
    se0 = np.sqrt(
        pooled * (1 - pooled) * (1 / n_c + 1 / n_t)
    )
    if np.any(se0 <= 0):
        raise ValueError("z xấp xỉ không xác định tại biên")

    z = (rate_t - rate_c) / se0
    p_two_sided = 2 * norm.sf(np.abs(z))
    return z, p_two_sided

looks["z"], looks["p_naive"] = two_proportion_z_pvalue(
    looks["converted_control"],
    looks["n_control"],
    looks["converted_treatment"],
    looks["n_treatment"],
)

assert 0.022 < looks.loc[1, "p_naive"] < 0.025
assert 0.14 < looks.loc[5, "p_naive"] < 0.16
assert looks["p_naive"].between(0, 1).all()

print(looks[[
    "look", "delta_pp", "z", "p_naive",
]].round(4).to_string(index=False))
~~~

Các p-value `p_naive` được tính **như thể từng thời điểm là một phép kiểm định cố định**. Mỗi p ở một thời điểm có diễn giải riêng nếu kế hoạch thực sự chỉ đọc tại đó. **Không** có nghĩa được dùng quy tắc “lần đầu p<0,05 thì thắng” với kiểm soát sai lầm 5%.

### Ô 4 — Dò lần đầu vượt ngưỡng cố định thông thường

~~~python
looks["naive_significant"] = looks["p_naive"] < ALPHA
crossed = looks.loc[looks["naive_significant"]]

assert len(crossed) >= 1
first_crossing_look = int(crossed["look"].iloc[0])
assert first_crossing_look == 2
assert not bool(looks.loc[5, "naive_significant"])

first_crossing = looks.loc[
    looks["look"].eq(first_crossing_look)
].iloc[0]
fixed_final = looks.iloc[-1]

print("First nominal p<0.05 at look:", first_crossing_look)
print(
    "First crossing delta (pp):",
    round(float(first_crossing["delta_pp"]), 2),
)
print(
    "Planned final delta (pp):",
    round(float(fixed_final["delta_pp"]), 2),
)
print(
    "Final fixed-horizon p:",
    round(float(fixed_final["p_naive"]), 4),
)
~~~

**Đây là mô phỏng một quyết định dừng sai quy tắc**, không phải chứng minh hiệu ứng thật biến mất. Nếu nhóm dừng ở look 2, ước lượng được chọn có xu hướng phản ánh một dao động thuận lợi hơn so với dữ liệu tiếp tục thu thập trong đường đi này.

### Ô 5 — Kiểm soát sáu lần nhìn bằng ngưỡng Bonferroni

~~~python
planned_boundary = ALPHA / N_LOOKS_PLANNED

looks["bonferroni_crossed"] = (
    looks["p_naive"] <= planned_boundary
)

# p-value điều chỉnh bảo thủ trên family 6 lần nhìn.
looks["p_bonferroni_per_look"] = np.minimum(
    1.0, N_LOOKS_PLANNED * looks["p_naive"]
)

any_bonferroni_crossing = bool(
    looks["bonferroni_crossed"].any()
)

assert np.isclose(planned_boundary, 0.05 / 6)
assert not any_bonferroni_crossing
assert (
    looks["p_bonferroni_per_look"]
    >= looks["p_naive"]
).all()

print("Planned per-look efficacy boundary:", planned_boundary)
print(looks[[
    "look", "p_naive",
    "p_bonferroni_per_look",
    "bonferroni_crossed",
]].round(5).to_string(index=False))
~~~

Bonferroni ở đây bảo vệ **một family gồm sáu lần nhìn đã chốt**. Đó là một thiết kế khác với việc có sáu lần nhìn rồi chọn p nhỏ nhất để công bố không điều chỉnh. Một p tổng hợp bảo thủ cho câu hỏi “có lần nào crossing?” trong thiết kế này có thể tính bằng `min(1, 6*min(p_naive))`, nếu các p thành phần là hợp lệ.

### Ô 6 — Tách p-value theo thời gian khỏi giới hạn đã định

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(
    looks["look"],
    looks["p_naive"],
    marker="o",
    label="Ordinary two-sided p (diagnostic only)",
)
ax.axhline(
    ALPHA, linestyle="--",
    label="Naive 0.05 threshold",
)
ax.axhline(
    planned_boundary, linestyle=":",
    label="Bonferroni 0.05/6 boundary",
)
ax.set(
    xlabel="Cumulative look",
    ylabel="Two-sided p-value",
    title="Why crossing nominal 0.05 does not validate peeking",
)
ax.set_ylim(bottom=0, top=0.20)
ax.legend()
plt.tight_layout()
plt.show()
~~~

Biểu đồ là công cụ học/kiểm tra các lần nhìn trong một chuỗi **giả định**. Trong vận hành fixed-horizon, nên giới hạn dashboard hiệu quả hoặc ghi nhãn rất rõ **“interim; not decision-ready”** để tránh một lần chạm 0,05 bị hiểu thành kết luận đã chốt.

### Ô 7 — CI thường của hiệu số tỷ lệ cho từng look

~~~python
def wald_difference_interval(frame, confidence=0.95):
    alpha = 1 - confidence
    zcrit = float(norm.ppf(1 - alpha / 2))

    rate_c = frame["rate_control"].to_numpy(dtype=float)
    rate_t = frame["rate_treatment"].to_numpy(dtype=float)
    n_c = frame["n_control"].to_numpy(dtype=float)
    n_t = frame["n_treatment"].to_numpy(dtype=float)

    se = np.sqrt(
        rate_c * (1 - rate_c) / n_c
        + rate_t * (1 - rate_t) / n_t
    )
    d = rate_t - rate_c
    return d - zcrit * se, d + zcrit * se

looks["ci95_low"], looks["ci95_high"] = (
    wald_difference_interval(looks, confidence=0.95)
)

assert looks["ci95_low"].le(looks["delta"]).all()
assert looks["delta"].le(looks["ci95_high"]).all()
assert looks.loc[5, "ci95_low"] < 0 < looks.loc[5, "ci95_high"]

print(looks[[
    "look", "delta_pp", "ci95_low", "ci95_high",
]].round(5).to_string(index=False))
~~~

Đây là **CI Wald 95% tại từng thời điểm**, chưa phải CI đồng thời cho việc chọn thời điểm sau khi xem kết quả. Wald cũng có thể lệch bao phủ khi tỷ lệ hiếm/cỡ mẫu nhỏ. Nếu cần CI chuẩn hơn cho hiệu tỷ lệ, cân nhắc phương pháp Newcombe/score phù hợp và điều chỉnh cho thiết kế sequential.

### Ô 8 — Khoảng đồng thời theo đúng sáu thời điểm đã chốt

~~~python
# Mỗi CI dùng lỗi 0.05/6; các khoảng cùng được bảo vệ
# bằng union bound khi từng CI thành phần hợp lệ.
per_look_confidence = 1 - ALPHA / N_LOOKS_PLANNED

looks["simultaneous_low"], looks["simultaneous_high"] = (
    wald_difference_interval(
        looks, confidence=per_look_confidence
    )
)

assert 0 < per_look_confidence < 1
assert (
    looks["simultaneous_low"] <= looks["ci95_low"]
).all()
assert (
    looks["simultaneous_high"] >= looks["ci95_high"]
).all()
assert looks["simultaneous_low"].le(
    looks["delta"]
).all()
assert looks["delta"].le(
    looks["simultaneous_high"]
).all()

print(
    "Per-look confidence for 6 planned looks:",
    round(per_look_confidence, 6),
)
print(looks[[
    "look", "delta_pp",
    "simultaneous_low", "simultaneous_high",
]].round(5).to_string(index=False))
~~~

Nếu ta thay đổi lịch nhìn hoặc thêm nhiều thời điểm không có trong sáu mốc đã định, thủ tục này **không còn tự bảo vệ** cho một family mới. Khoảng đồng thời không phải confidence sequence vô hạn thời gian.

### Ô 9 — Mô phỏng nhiều A/A test dưới null không có tác động

Để hiểu xác suất false positive **qua nhiều thí nghiệm giả định**, ta có thể mô phỏng **nhiều thử nghiệm A/A** trong đó:

\[
p_C=p_T=0{,}10.
\]

Từng batch có 1.000 khách/nhánh, outcome độc lập Bernoulli theo mô hình mô phỏng. Bài dùng 5.000 lần mô phỏng để minh họa **Monte Carlo**, không xem kết quả một seed là định luật.

~~~python
rng = np.random.default_rng(2026)
N_SIM = 5000
N_BATCH = 1000
N_LOOKS = 6
P_NULL = 0.10

sim_control_batch = rng.binomial(
    N_BATCH, P_NULL, size=(N_SIM, N_LOOKS)
)
sim_treatment_batch = rng.binomial(
    N_BATCH, P_NULL, size=(N_SIM, N_LOOKS)
)

sim_control_cumulative = np.cumsum(
    sim_control_batch, axis=1
)
sim_treatment_cumulative = np.cumsum(
    sim_treatment_batch, axis=1
)

sim_n = (
    np.arange(1, N_LOOKS + 1)[None, :]
    * N_BATCH
)
sim_n = np.broadcast_to(
    sim_n, (N_SIM, N_LOOKS)
)

sim_z, sim_p = two_proportion_z_pvalue(
    sim_control_cumulative,
    sim_n,
    sim_treatment_cumulative,
    sim_n,
)

assert sim_p.shape == (N_SIM, N_LOOKS)
assert np.isfinite(sim_p).all()
assert ((sim_p >= 0) & (sim_p <= 1)).all()
~~~

Các phép thử **giữa lần nhìn trong cùng một simulation phụ thuộc** vì dữ liệu cộng dồn. Các simulation khác nhau được sinh ngẫu nhiên độc lập qua generator, nên có thể ước lượng **tỷ lệ lỗi qua nhiều thí nghiệm**, dưới giả định của simulator.

### Ô 10 — So sánh mức báo sai: fixed, peeking và Bonferroni

~~~python
false_positive_fixed = float(
    (sim_p[:, -1] < ALPHA).mean()
)
false_positive_peek = float(
    (sim_p < ALPHA).any(axis=1).mean()
)
false_positive_bonferroni = float(
    (sim_p <= ALPHA / N_LOOKS).any(axis=1).mean()
)

simulation_summary = pd.DataFrame([{
    "method": "fixed_last_look",
    "estimated_type1_rate": false_positive_fixed,
}, {
    "method": "naive_stop_at_first_p_below_0.05",
    "estimated_type1_rate": false_positive_peek,
}, {
    "method": "bonferroni_6_planned_looks",
    "estimated_type1_rate": false_positive_bonferroni,
}])

assert (
    simulation_summary["estimated_type1_rate"]
    .between(0, 1).all()
)
# Bao hàm tập biến cố trong CÙNG kết quả mô phỏng:
assert false_positive_peek >= false_positive_fixed
assert false_positive_bonferroni <= false_positive_peek

print(simulation_summary.round(4).to_string(index=False))
~~~

**Không khẳng định sẵn các tỷ lệ số học chính xác trước khi chạy.** Với số simulation hữu hạn, ước lượng ngẫu nhiên có sai số Monte Carlo; điều mong đợi là peeking theo ngưỡng 0,05 có thể **tăng tỷ lệ dương tính giả**, còn boundary Bonferroni theo sáu lần đã chốt kiểm soát lỗi theo thiết kế. Kết quả mô phỏng chỉ đúng cho **mô hình null và lịch nhìn đang dùng**, không tự đại diện mọi A/B test.

### Ô 11 — Kiểm tra selection: chênh tuyệt đối tại lần crossing

Trong mô phỏng A/A, **tác động thật được đặt bằng 0**. Một lần crossing hai phía có thể là hiệu ứng dương hoặc âm giả. Vì dấu hai phía gần đối xứng, chỉ nhìn **trung bình signed lift** của các crossing có thể che sự phóng đại. Ta xét **độ lớn tuyệt đối**.

~~~python
sim_delta = (
    sim_treatment_cumulative / sim_n
    - sim_control_cumulative / sim_n
)

crossing_mask = sim_p < ALPHA
has_crossing = crossing_mask.any(axis=1)

# argmax trả chỉ số đầu tiên có True khi hàng có crossing.
# Chỉ lấy các hàng has_crossing để tránh "0" giả.
first_hit_index = crossing_mask.argmax(axis=1)

rows_idx = np.arange(N_SIM)[has_crossing]
hit_idx = first_hit_index[has_crossing]
delta_at_first_hit = sim_delta[rows_idx, hit_idx]

assert delta_at_first_hit.size == has_crossing.sum()

if delta_at_first_hit.size:
    selected_abs_lift_pp = (
        100 * np.abs(delta_at_first_hit).mean()
    )
else:
    selected_abs_lift_pp = np.nan

unselected_final_abs_lift_pp = (
    100 * np.abs(sim_delta[:, -1]).mean()
)

print(
    "Mean absolute pp gap at selected crossing:",
    selected_abs_lift_pp,
)
print(
    "Mean absolute pp gap at fixed final look:",
    unselected_final_abs_lift_pp,
)
~~~

Việc chọn “lần đầu có p nhỏ” tạo tập kết quả có độ lớn chênh **được chọn vì vượt ngưỡng**. Đây là minh họa cơ chế winner's curse. So sánh hai trung bình có **đối tượng khác nhau** (tập có crossing và toàn bộ simulation), nên **không diễn giải hiệu số của chúng là một ước lượng bias chính xác cho mọi thiết kế A/B**.

### Ô 12 — Lập kế hoạch sample size cho MDE 1 pp

~~~python
from scipy.stats import norm

p_control_plan = 0.10
p_treatment_plan = 0.11
mde = p_treatment_plan - p_control_plan

alpha_fixed = 0.05
power_target = 0.80
beta_error = 1 - power_target
p_bar = (p_control_plan + p_treatment_plan) / 2

z_alpha = norm.ppf(1 - alpha_fixed / 2)
z_power = norm.ppf(1 - beta_error)

n_per_arm_approx = (
    (
        z_alpha * np.sqrt(2 * p_bar * (1 - p_bar))
        + z_power * np.sqrt(
            p_control_plan * (1 - p_control_plan)
            + p_treatment_plan * (1 - p_treatment_plan)
        )
    ) ** 2
    / mde**2
)

assert 14_000 < n_per_arm_approx < 16_000

print(
    "Approximate fixed-horizon n per arm:",
    int(np.ceil(n_per_arm_approx)),
)
~~~

Cỡ mẫu trong ô này dành cho công thức **fixed-horizon gần đúng** với giả định hai nhóm độc lập, phân bổ 1:1, kiểm định hai phía và MDE đã nêu. Nếu KPI có cluster, multiple looks/metrics, allocation khác 1:1 hoặc tỷ lệ nền không chắc chắn, phải tính lại. Một con số power không biến dữ liệu sai tracking thành bằng chứng đúng.

### Ô 13 — Đánh giá ngưỡng kinh tế tại lần 2 và lần 6

~~~python
future_eligible_users = 10_000
contribution_per_conversion_vnd = 150_000
incremental_cost_vnd = 15_000_000

break_even_delta = (
    incremental_cost_vnd
    / (future_eligible_users * contribution_per_conversion_vnd)
)

def point_scenario_net(delta):
    return (
        future_eligible_users
        * contribution_per_conversion_vnd
        * delta
        - incremental_cost_vnd
    )

early_delta = float(first_crossing["delta"])
final_delta = float(fixed_final["delta"])

early_point_net = point_scenario_net(early_delta)
final_point_net = point_scenario_net(final_delta)

assert np.isclose(break_even_delta, 0.01)
assert np.isclose(early_point_net, 18_750_000)
assert np.isclose(final_point_net, -3_000_000)

print("Break-even lift (pp):", 100 * break_even_delta)
print("Early selected point scenario net:", early_point_net)
print("Fixed final point scenario net:", final_point_net)
~~~

Đây là **phép nhân cơ học của chênh mẫu quan sát**, không phải ROI nhân quả có xác suất cao và không phải khoảng lợi nhuận. Tính kinh tế chỉ có ý nghĩa khi margin, cost, traffic và khả năng suy rộng được xác minh, và hiệu ứng được đánh giá với độ bất định/phương pháp suy luận phù hợp.

### Ô 14 — Một bản kế hoạch phân tích có thể audit

~~~python
analysis_plan = {
    "experiment_id": "booking_confirmation_ab_demo",
    "randomization_unit": "user_id",
    "allocation_control": 0.5,
    "allocation_treatment": 0.5,
    "primary_metric": "any_confirmed_booking_within_7d",
    "primary_denominator": "eligible_assigned_mature_users",
    "primary_estimand": "ITT risk difference treatment minus control",
    "test_direction": "two-sided",
    "alpha_family": ALPHA,
    "fixed_horizon_users_per_arm": 6000,
    "allowed_efficacy_looks_fixed": [6],
    "optional_planned_sequential_looks": [1, 2, 3, 4, 5, 6],
    "optional_sequential_boundary": "bonferroni_alpha_div_6",
    "safety_monitoring": "continuous_with_separate_safety_rules",
    "data_quality": "SRM, stable bucketing, dedupe, 7d maturity",
    "outcome_cutoff_rule": "event_time_window_plus_lateness_policy",
}

assert sum([
    analysis_plan["allocation_control"],
    analysis_plan["allocation_treatment"],
]) == 1.0
assert analysis_plan["allowed_efficacy_looks_fixed"] == [6]
assert len(
    analysis_plan["optional_planned_sequential_looks"]
) == 6

print(pd.Series(analysis_plan).to_string())
~~~

**Hai thiết kế trong cùng dict là hai phương án lựa chọn**, không được trộn quyền lợi của chúng: nếu chọn fixed-horizon thì chỉ phân tích khẳng định ở look 6; nếu chọn Bonferroni sáu lần nhìn thì phải chốt thủ tục trước khi thu thập, dùng đúng ngưỡng và chấp nhận tradeoff power.

### Ô 15 — Kiểm tra điều kiện đọc outcome mature

~~~python
# Kiểm tra cửa sổ 7 ngày trên một mẫu nhỏ giả định.
assignment_at = pd.to_datetime([
    "2026-11-01T09:00:00Z",
    "2026-11-07T09:00:00Z",
    "2026-11-09T09:00:00Z",
], utc=True)
cutoff_at = pd.Timestamp("2026-11-10T09:00:00Z")

mature_7d = (
    assignment_at + pd.Timedelta(days=7)
    <= cutoff_at
)

assert mature_7d.tolist() == [True, False, False]

print(pd.DataFrame({
    "assignment_at": assignment_at,
    "mature_7d": mature_7d,
}))

# Người chưa mature không được coi là "không converted 7d".
# Các hàng này cần chờ hoặc có phương pháp censoring phù hợp.
~~~

Nếu outcome chậm từ nguồn booking hoặc khách ở hai nhánh có tốc độ ghi event khác nhau, p-value interim có thể thay đổi chỉ vì **data freshness**, không phải hiệu quả sản phẩm. Một phương pháp sequential hợp lệ **không sửa lỗi event-time/cutoff** nếu measurement plan sai.

### Ô 16 — Bảng bàn giao minh bạch về mốc dừng

~~~python
handoff = pd.DataFrame([
    {
        "design": "naive_early_peek_not_valid_for_5pct_claim",
        "analysis_look": int(first_crossing["look"]),
        "users_per_arm": int(first_crossing["n_control"]),
        "conversion_lift_pp": float(first_crossing["delta_pp"]),
        "ordinary_two_sided_p": float(first_crossing["p_naive"]),
        "meets_ordinary_0_05": bool(
            first_crossing["p_naive"] < ALPHA
        ),
        "confirmatory_claim_valid": False,
    },
    {
        "design": "fixed_horizon_only_at_look_6",
        "analysis_look": int(fixed_final["look"]),
        "users_per_arm": int(fixed_final["n_control"]),
        "conversion_lift_pp": float(fixed_final["delta_pp"]),
        "ordinary_two_sided_p": float(fixed_final["p_naive"]),
        "meets_ordinary_0_05": bool(
            fixed_final["p_naive"] < ALPHA
        ),
        "confirmatory_claim_valid": True,
    },
])

assert handoff.shape == (2, 7)
assert handoff["analysis_look"].tolist() == [2, 6]
assert handoff["users_per_arm"].tolist() == [2000, 6000]
assert handoff["confirmatory_claim_valid"].tolist() == [
    False, True
]
assert handoff["meets_ordinary_0_05"].tolist() == [
    True, False
]

print(handoff.round(4).to_string(index=False))
~~~

**Diễn giải cột `confirmatory_claim_valid`:** ở thiết kế fixed-horizon, **cách thực hiện phép kiểm định là hợp lệ theo kế hoạch mô phỏng**, chứ không phải “đã xác nhận treatment tốt hơn”. Ở hàng early peek, phương pháp **không đủ cơ sở để tuyên bố kiểm soát alpha 5%** khi đã chọn dừng theo nhiều lần xem.

## 12. Khi kết quả dương sớm nhưng không dương cuối kỳ

Nếu dashboard báo p<0,05 ở lần nhìn giữa chừng, người làm phân tích nên làm gì?

1. **Kiểm tra measurement:** data maturity, SRM, event duplication, logging delay, variant assignment và nguồn primary KPI. Một p-value “đẹp” trên dữ liệu hỏng không có giá trị.
2. **Đọc lại analysis plan:** fixed horizon hay sequential? Lần nhìn này có được chốt để ra quyết định không?
3. **Không tự kết luận efficacy** nếu chỉ là một mốc tạm thời không được bảo vệ.
4. **Giữ guardrail đang giám sát:** nếu có tác hại nghiêm trọng, áp dụng safety rule độc lập, không chờ p-value hiệu quả.
5. **Không “động viên” bằng cách đổi metric hoặc cắt mẫu:** nếu cần thay thiết kế, tài liệu hóa quyết định và đánh giá khả năng hợp lệ.
6. **Nếu thí nghiệm hoàn tất theo fixed-horizon:** báo kết quả **cuối** cùng CI và ngưỡng kinh tế, kể cả khi nó không còn vượt 0.
7. **Ghi rõ đường đi của phân tích:** số lần xem, thay đổi kế hoạch, ai duyệt, vì sao có hoặc không dừng.

Không xóa lịch sử một thử nghiệm đã bị dừng sai và chỉ trình bảng 2.000 khách/nhánh. Sự minh bạch về **quy trình lựa chọn dữ liệu** là một phần của chất lượng bằng chứng.

## 13. Một báo cáo ngắn cho người ra quyết định

> Thử nghiệm giả định có kế hoạch fixed-horizon **6.000 khách/nhánh**, với primary KPI là tỷ lệ khách có booking confirmed trong **7 ngày từ assignment**. Trong dữ liệu cộng dồn, lần nhìn thứ hai (2.000 khách/nhánh) cho chênh treatment − control **+2,25 điểm phần trăm**, p-value z hai phía thông thường khoảng **0,024**. Tuy nhiên, đây là **phép nhìn trước cỡ mẫu đã định**; nếu dùng quy tắc “dừng ngay khi p<0,05” thì không thể tuyên bố cùng mức lỗi loại I 5% của kiểm định fixed-horizon. Ở cỡ mẫu cuối **6.000/nhánh**, chênh còn **+0,80 pp**, p-value khoảng **0,151**; CI Wald 95% gần đúng **[−0,29; +1,89] pp**. Vì vậy, theo phép kiểm định fixed-horizon cuối kỳ trong kịch bản này, **chưa đủ bằng chứng để bác bỏ giả thuyết hai tỷ lệ bằng nhau**, chứ không phải đã chứng minh không có tác động. Ngưỡng hòa vốn giả định là **+1,00 pp**, nên không thể dựa vào ước lượng sớm để kết luận lợi ích triển khai; cần xét độ bất định, guardrail và tính đại diện.

Nếu ngay từ đầu dùng một **group-sequential design hợp lệ**, báo cáo phải thay phần p-value và CI thông thường bằng những kết quả đúng với boundary/thủ tục đã định, cùng lịch sử nhìn và lý do dừng.

## 14. Những nhầm lẫn phổ biến cần tránh

| Phát biểu sai hoặc thiếu | Vì sao sai/thiếu? | Cách viết đúng |
| --- | --- | --- |
| “Đã p<0,05 ở ngày thứ ba, vậy thắng” | Có thể là peeking so với fixed horizon | Kiểm tra plan và sequential boundary |
| “Nhiều lần nhìn có tỷ lệ lỗi đúng 26,5% khi xem sáu lần” | 26,5% giả định **độc lập**; cumulative looks phụ thuộc | Dùng mô phỏng hoặc lý thuyết đúng cấu trúc |
| “Dừng càng sớm càng tiết kiệm mà không ảnh hưởng alpha” | Quy tắc dừng theo outcome có thể tăng lỗi loại I | Thiết kế group sequential/anytime-valid |
| “P-value nhỏ nghĩa hiệu quả thật lớn” | P phụ thuộc độ biến thiên và cỡ mẫu | Báo chênh, CI, ngưỡng kinh tế |
| “Lần 2 có hiệu ứng, lần 6 hết hiệu ứng” | Chênh mẫu dao động; chưa biết hiệu ứng thật | Diễn giải bất định và mẫu cộng dồn |
| “Chỉ nhìn chứ không làm gì, nên hoàn toàn vô hại” | Có thể đã đổi chiến lược hoặc báo cáo dựa vào kết quả | Log thay đổi và quyền quyết định |
| “Bonferroni 6 lần, được xem vô hạn ngày” | Chỉ bảo vệ **sáu lần định trước** | Giữ lịch hoặc dùng anytime-valid hợp lệ |
| “p-value z thường là always-valid vì tôi tính mỗi ngày” | Không đúng đặc tính của phương pháp | Dùng thủ tục sequential chính thức |
| “e-value 20 chứng minh có hiệu ứng” | Phải có e-process hợp lệ cho null cụ thể | Xây/test đúng e-process, không dùng LR bất kỳ |
| “CI thường 95% tại ngày có p nhỏ vẫn bao phủ 95% qua mọi lần dừng” | Lựa chọn ngày làm sai bao phủ đồng thời | CI sequential, simultaneous hoặc confidence sequence |
| “Dừng sớm sẽ luôn làm estimate bị phóng đại dương” | Phụ thuộc hai phía, rule và điều kiện đã chọn | Báo selection và quy tắc dừng cụ thể |
| “p>0,05 cuối kỳ nghĩa treatment không có tác động” | Không bác bỏ không chứng minh null đúng | Báo CI và power; equivalence cần thiết kế riêng |
| “A/A simulation một seed ra 7% là lỗi thật của mọi test” | Monte Carlo có sai số, model/schedule phụ thuộc | Nêu điều kiện và lặp/sensitivity |
| “Chỉ có dashboard safety cũng là peeking có hại” | QA/safety monitoring có thể tách khỏi efficacy | Duy trì guardrail và log quyết định |
| “Đã đủ 6.000 assigned, không cần chờ outcome 7 ngày” | Outcome chưa mature bị tính 0 sai | Chờ cohort đủ quan sát hoặc thiết kế censoring |
| “SRM tốt thì có thể bỏ qua event loss” | SRM chỉ một kiểm tra | Audit tracking/eligibility/exposure/outcome |
| “Dừng vì crash rồi công bố efficacy theo p lúc dừng” | Safety stop khác inferential stopping | Báo dừng an toàn, giới hạn efficacy |
| “Đổi metric từ 7d sang 1d chỉ là báo thêm” | Nếu chọn vì p tốt, là selection/multiplicity | Predefine secondary/hierarchy/exploratory |

## 15. Bài tập thực hành

**Bài 1 — Chênh tỷ lệ.** Lần nhìn thứ hai có 200/2.000 converted ở control và 245/2.000 ở treatment. Tính hai tỷ lệ, chênh điểm phần trăm và relative lift so control. Đây là ước lượng ITT hay exposed-only theo định nghĩa bài?

**Bài 2 — Thống kê z.** Với số liệu bài 1, tính tỷ lệ gộp, sai số chuẩn dưới null, z và p-value hai phía gần đúng. Giải thích điều kiện để p-value được dùng như một lần kiểm định fixed-horizon hợp lệ.

**Bài 3 — Lần cuối.** Tại 6.000 khách/nhánh có 600 control và 648 treatment converted. Tính chênh, z, p-value. So với lần thứ hai, kết luận fixed-horizon cuối có bác bỏ null ở 5% không?

**Bài 4 — Xem sáu lần.** Vì sao công thức \(1-0{,}95^6\) **không** cho tỷ lệ dương tính giả chính xác khi dùng sáu mốc cộng dồn 1.000–6.000 khách/nhánh? Nó đúng trong điều kiện nào?

**Bài 5 — Bonferroni.** Nếu chốt sáu lần nhìn trước, cần ngưỡng p mỗi lần bao nhiêu để kiểm soát FWER 5% theo Bonferroni? Với p≈0,024 ở lần 2, có vượt ngưỡng không? Có được dùng cùng boundary nếu thêm lần nhìn thứ bảy?

**Bài 6 — Fixed vs sequential.** Phân biệt ba kế hoạch: (a) một lần cuối ở 6.000/nhánh; (b) sáu lần theo alpha-spending đúng thiết kế; (c) nhìn mỗi giờ và dừng khi p z thông thường <0,05. Kế hoạch nào tự giữ alpha theo cách đã mô tả?

**Bài 7 — Khoảng tin cậy.** Lần cuối có \(\hat\Delta=0,008\) và SE gần đúng 0,00557. Tính CI Wald 95% cho chênh theo pp. Vì sao CI này không đồng nghĩa 95% xác suất hiệu ứng thật nằm trong khoảng theo cách diễn giải tần suất?

**Bài 8 — MDE và power.** Nếu mục tiêu phát hiện +1 pp từ baseline 10% với alpha 5%, power 80%, tại sao 6.000/nhánh không nên được mặc nhiên coi là đủ? Kể một yếu tố khiến sample size cần tăng thêm.

**Bài 9 — Kinh tế.** Lãi đóng góp 150.000 VND cho mỗi conversion tăng thêm, 10.000 khách tương lai và chi phí tăng 15 triệu VND. Tính ngưỡng hòa vốn và net điểm theo delta 2,25 pp và 0,80 pp. Kết quả ấy đã là ROI nhân quả có thể chắc chắn triển khai chưa?

**Bài 10 — Safety.** Dashboard crash tăng nghiêm trọng trước khi có đủ 6.000 khách/nhánh; có nên chờ kết quả hiệu quả mới được dừng không? Nếu dừng vì crash, nên viết kết luận về efficacy thế nào?

**Bài 11 — Data maturity.** Một khách được assigned ngày 09/11/2026, báo cáo được chốt ngày 10/11/2026, outcome là booking confirmed trong 7 ngày. Có được gán no conversion sau 7 ngày không? Giải thích rủi ro khi hai nhánh có lịch assignment khác nhau.

**Bài 12 — Nhiều metric và phân khúc.** Analyst thử primary 7d, click 1d, booking 3d, doanh thu 14d và chỉ báo metric nào có p nhỏ nhất. Ngoài optional stopping theo thời gian, còn rủi ro thống kê nào? Nêu cách xử lý.

**Bài 13 — Always-valid.** Có đúng là chỉ cần dùng likelihood ratio lớn hơn 20 thì kiểm định A/B hai tỷ lệ có alpha 5% dưới optional stopping không? Nêu điều kiện còn thiếu.

**Bài 14 — Mô phỏng null.** Trong Ô 9–10, vì sao `false_positive_peek >= false_positive_fixed` luôn đúng trên cùng mô phỏng khi định nghĩa event bằng OR của sáu lần? Kết quả mô phỏng có phải là xác suất sai chính xác cho mọi thí nghiệm thực không?

**Bài 15 — Báo cáo kết quả.** Viết đoạn 5–7 câu có đường đi “look2 p≈0,024 → look6 p≈0,151”, mẫu số, ITT, CI cuối kỳ, quy tắc dừng, một guardrail và kết luận phù hợp. Không gọi peeking một lần “bằng chứng nhân quả đã được xác nhận”.

### Đáp án tự đối chiếu

1. **Bài 1:** Control \(200/2000=10{,}00\%\), treatment \(245/2000=12{,}25\%\), chênh **+2,25 pp**; relative lift \(2{,}25/10\times100\%=\boxed{+22{,}5\%}\). Theo bài là **ITT** trên người assigned đã mature, không lọc exposed.
2. **Bài 2:** \(\hat p_{\mathrm{pool}}=445/4000=0{,}11125\), \(SE_0\approx0{,}00994\), \(z\approx2{,}26\), p hai phía khoảng **0,024**. Đọc như kiểm định fixed-horizon chỉ khi thời điểm/phép thử/metric đã chốt và các giả định dữ liệu hợp lệ.
3. **Bài 3:** Control **10,00%**, treatment **10,80%**, chênh **+0,80 pp**; \(z\approx1{,}44\), p≈**0,151**. **Không bác bỏ \(H_0\)** ở alpha=5% cho một lần đọc cuối theo kế hoạch.
4. **Bài 4:** Các look cộng dồn dùng chung dữ liệu nên **phụ thuộc**; \(1-0{,}95^6\approx26{,}5\%\) chỉ đúng cho sáu phép có xác suất lỗi 5% **và độc lập**.
5. **Bài 5:** Ngưỡng \(0{,}05/6\approx\boxed{0{,}00833}\). P≈0,024 **không vượt** boundary. Thêm lần nhìn thứ bảy đòi điều chỉnh lại thiết kế; không tự giữ ngưỡng cũ.
6. **Bài 6:** (a) **Hợp lệ cho fixed-horizon** nếu thực hiện đúng; (b) **hợp lệ cho nhìn nhiều lần** nếu thiết kế/boundary đã chốt và kiểm định thực hiện đúng; (c) **không giữ alpha 5%** của z-test một lần khi optional stopping.
7. **Bài 7:** \(0{,}008\pm1{,}96\times0{,}00557\approx[-0{,}00292;\ 0{,}01892]\), tức khoảng **[−0,29; +1,89] pp**. CI tần suất có tính chất bao phủ của thủ tục qua những mẫu lặp lại, không phải xác suất hậu nghiệm của tham số sau khi đã thấy một khoảng cụ thể.
8. **Bài 8:** MDE +1 pp từ 10% với alpha5% hai phía và power80% cần khoảng **14.700–14.800/nhánh** theo công thức xấp xỉ, không phải 6.000. Sequential looks, clustering, loss/missing hoặc guardrail/multiple testing có thể tăng yêu cầu.
9. **Bài 9:** Hòa vốn \(\Delta^*=15.000.000/(10.000\times150.000)=0{,}01=1\) pp. Với **2,25 pp**, net điểm **+18,75 triệu VND**; với **0,80 pp**, net điểm **−3 triệu VND**. Chỉ là phép ngoại suy theo estimate và giả định kinh tế, không chứng minh ROI ngoài mẫu.
10. **Bài 10:** Có thể dừng **ngay vì an toàn** theo quy tắc guardrail/kill switch. Báo “dừng sớm vì safety; hiệu quả chưa được kết luận khẳng định theo kế hoạch”, không lấy p efficacy tại thời điểm dừng như kết quả fixed-horizon.
11. **Bài 11:** **Không**; chưa đủ 7 ngày. Khác maturity theo nhánh có thể tạo bias trong tỷ lệ; chờ đủ hoặc dùng phương pháp xử lý censoring phù hợp với estimand.
12. **Bài 12:** Có thêm **multiple testing, metric/window shopping và selection**. Chốt primary/multiple testing hierarchy, ghi rõ exploratory và chỉ xác nhận bằng kế hoạch hợp lệ.
13. **Bài 13:** **Không.** Cần **e-process hợp lệ dưới đúng null composite của A/B**, xử lý mẫu, thiết kế và phụ thuộc phù hợp, không phải LR tùy chọn. Ngưỡng 20 chỉ có ý nghĩa khi bất đẳng thức Ville áp dụng.
14. **Bài 14:** Event “p<0,05 ở **look 6**” là **tập con** của event “p<0,05 ở **ít nhất một trong sáu look**”, nên tỷ lệ OR không thể nhỏ hơn fixed trên cùng dữ liệu mô phỏng. Kết quả mô phỏng phụ thuộc null model, lịch nhìn, số simulation và seed.
15. **Bài 15:** Ví dụ: “A/B giả định randomize 12.000 khách, 6.000/nhánh, KPI ITT confirmed 7d sau khi outcome mature. Ở look 2, 200/2.000 control và 245/2.000 treatment converted: chênh +2,25 pp, p hai phía≈0,024. Đây là interim theo kế hoạch fixed-horizon, nên không được dùng làm kết luận thắng với alpha 5%. Khi hoàn tất look 6, chênh +0,80 pp, p≈0,151, CI Wald95%≈[−0,29;+1,89] pp; chưa đủ bằng chứng bác bỏ null. Cần tiếp tục bảo vệ guardrail crash và kiểm tra SRM/độ trưởng thành outcome. Nếu muốn dừng sớm vì hiệu quả ở tương lai phải chốt sequential design trước.” Không tuyên bố kết quả thật từ dữ liệu dựng.

## 16. Checklist trước, trong và sau thí nghiệm

### 16.1. Trước khi chạy

- [ ] Chốt câu hỏi kinh doanh, outcome, grain và **ITT denominator**.
- [ ] Chốt eligibility, randomization unit, tỷ lệ phân bổ và cơ chế stable assignment.
- [ ] Chốt **primary metric**, guardrail, window 7 ngày, timezone và thời điểm dữ liệu mature.
- [ ] Chốt **alpha, power, MDE, sample size** theo đúng giả định.
- [ ] Chọn rõ **fixed-horizon hoặc sequential**, không trộn hai quy tắc.
- [ ] Với sequential: chốt số lần nhìn/information time/boundary/alpha spending hoặc anytime-valid method.
- [ ] Chốt dừng vì efficacy, harm, futility, cùng người chịu trách nhiệm.
- [ ] Chốt lịch mở dashboard efficacy, metric hierarchy và chính sách đọc subgroups.
- [ ] Có kế hoạch lưu phiên bản code, event contract, cutoff, experiment log và audit trail.

### 16.2. Khi đang chạy

- [ ] Monitoring **SRM, logging, exposure, crash, payment failure** có thể liên tục theo safety plan.
- [ ] Mỗi lần đọc efficacy dùng đúng cohort/metric/window đã chốt, outcome đủ maturity.
- [ ] Ghi lại **ngày/giờ, sample size, information fraction, boundary và quyết định**.
- [ ] Không tăng cỡ mẫu vì p≈0,06 hoặc dừng vì p vừa <0,05 trừ khi thủ tục đã cho phép.
- [ ] Không đổi metric chính, lọc exposed-only hay chọn chỉ phân khúc thuận lợi.
- [ ] Nếu phát hiện lỗi dữ liệu, tạm dừng diễn giải, điều tra nguồn và version hóa việc sửa.
- [ ] Nếu dừng vì an toàn, bảo vệ khách ngay và ghi riêng quyết định safety với inference efficacy.
- [ ] Không thay mẫu số giữa các lần nhìn hoặc dùng khách chưa mature làm outcome=0.

### 16.3. Khi chốt báo cáo

- [ ] Nêu **quy tắc dừng thật sự đã thực hiện**, không chỉ quy tắc dự kiến.
- [ ] Nêu cỡ mẫu theo nhánh, ngày chốt, eligibility, assignment/exposure và maturity.
- [ ] Nêu số lần nhìn hiệu quả đã thực hiện, kèm chỉnh sửa thiết kế nếu có.
- [ ] Báo chênh tuyệt đối (pp), relative lift nếu cần, CI và phương pháp tính.
- [ ] Nếu sequential, báo boundary và inference đúng với thiết kế; không sử dụng CI thường tùy tiện.
- [ ] Phân biệt **không có bằng chứng đủ mạnh** với **đã chứng minh không có hiệu ứng**.
- [ ] So với ngưỡng kinh tế/MDE và các guardrail, không chỉ xem p-value.
- [ ] Ghi rõ giới hạn về dữ liệu, tracking, drift, nhiều metric và khả năng suy rộng.
- [ ] Nếu dừng không theo kế hoạch, minh bạch về giới hạn suy luận và đề xuất thiết kế xác nhận phù hợp.

## Ghi nhớ

- **Nhìn p-value thường nhiều lần rồi dừng khi vừa <0,05 có thể làm tăng false positives.** Alpha 5% là tính chất của **thủ tục**, không của một con số p được chọn.
- **Các lần nhìn dữ liệu cộng dồn phụ thuộc nhau**; \(1-0{,}95^6\) chỉ là minh họa độc lập, không phải xác suất đúng cho sáu look A/B.
- **Peeking có thể phóng đại hiệu ứng được công bố** vì chọn thời điểm thuận lợi; CI thường tại thời điểm được chọn không tự bảo đảm bao phủ đồng thời.
- **Fixed-horizon:** chốt cỡ mẫu và chỉ đọc hiệu quả một lần sau khi outcome đã mature.
- **Muốn dừng sớm có căn cứ:** thiết kế group-sequential/alpha-spending hoặc anytime-valid test/confidence sequence **đúng trước khi chạy**.
- **Bonferroni cho số lần nhìn hữu hạn** là một giải pháp bảo thủ, bảo vệ sáu lần được chốt nếu p thành phần hợp lệ, không cho quyền nhìn vô hạn.
- **Giám sát chất lượng và an toàn vẫn cần thiết**. Dừng vì crash không đồng nghĩa có quyền tuyên bố efficacy thắng theo p thường.
- **Kết quả cuối +0,80 pp với p≈0,151 không chứng minh không có tác động**; quyết định phải dựa cả độ bất định, MDE/giá trị kinh doanh và guardrail.

Tư duy **“chốt metric và cách dừng → đo đúng cohort mature → phân biệt monitoring an toàn với suy luận hiệu quả → kiểm soát alpha cho số lần nhìn thực tế → báo ước lượng, khoảng và giới hạn → quyết định theo chi phí/rủi ro”** giúp người làm DATA_ANALYTICS tránh biến một lần p-value tình cờ nhỏ thành một lời hứa về hiệu quả sản phẩm.
