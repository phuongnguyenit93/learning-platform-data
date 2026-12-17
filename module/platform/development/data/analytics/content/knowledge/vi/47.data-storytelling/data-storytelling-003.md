# Viết thông điệp chính rõ ràng trước khi chọn biểu đồ

> **Nguyên tắc:** Đừng hỏi ngay “Nên dùng biểu đồ cột, đường hay tròn?”. Hãy hỏi **“Người đọc cần hiểu điều gì, để quyết định hoặc hành động khác đi?”** rồi viết **một câu thông điệp có thể kiểm chứng bằng số liệu**. Sau khi thống nhất câu đó, mới chọn hình thức so sánh và biểu đồ có khả năng chứng minh nó, cùng các giới hạn không được giấu.

Bài nằm trong chương **Kể chuyện bằng dữ liệu** thuộc module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra **khuyến nghị có căn cứ**. Bài này dạy cách **chắt lọc kết luận chính thành thông điệp cụ thể, trung thực, phù hợp đối tượng trước khi vẽ biểu đồ**, không đồng nhất kể chuyện với trang trí slide.

**Lưu ý:** Mọi lượng truy cập, booking, ngày, kênh, mục tiêu kinh doanh, ví dụ khuyến nghị trong bài đều là **dữ liệu tổng hợp giả định để học**, không đại diện doanh nghiệp hay khách hàng thật. Những phép tính đã diễn giải là phép toán trên bộ dữ kiện này; mã Python/R/SQL chỉ là ví dụ thực hành, **chưa được thực thi ở bước biên soạn**. Không tự suy ra tác động nhân quả, hiệu quả marketing hoặc độ tin cậy của ước lượng khi thiếu dữ liệu và thiết kế phù hợp.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **chủ đề** (*topic*), **câu hỏi kinh doanh**, **phát hiện** (*finding*), **thông điệp chính** (*key message*) và **khuyến nghị** (*recommendation*).
2. Xác định **độc giả, quyết định, chỉ số, grain, kỳ so sánh và bằng chứng** trước khi chọn chart.
3. Viết câu thông điệp **có chủ ngữ, hướng thay đổi, độ lớn, mốc thời gian, mẫu số và giới hạn** mà vẫn ngắn gọn.
4. Tách **mô tả**, **phân rã số học**, **giải thích giả thuyết** và **kết luận nhân quả**.
5. Tự tính một ví dụ hai tuần theo Organic/Paid, hiểu vì sao **booking tăng** nhưng **CVR toàn bộ giảm nhẹ** dù CVR từng kênh đều cải thiện.
6. Lập một **message hierarchy** gồm headline, 2–3 luận cứ và một quyết định/việc kiểm chứng tiếp theo.
7. Phát hiện các cách đặt tiêu đề gây hiểu lầm như “tăng trưởng đột phá”, “hiệu quả quảng cáo giảm mạnh”, “có ý nghĩa thống kê” không có cơ sở.
8. Chọn biểu đồ **sau** khi chốt câu thông điệp: so sánh mức, chênh lệch, phân rã, phân nhóm và xu hướng.
9. Dùng **Python/pandas**, **R** và **SQL** để kiểm chứng số đứng trong câu thông điệp và chuẩn bị dữ liệu cho hình.
10. Biên tập báo cáo theo bằng chứng, tính đọc được, quyền riêng tư và quy tắc **không che điều ngược chiều với câu chuyện**.

## 2. Câu chuyện bắt đầu bằng quyết định, không bắt đầu bằng biểu đồ

Một nhà phân tích nhận yêu cầu: **“Làm dashboard về hiệu quả kênh trong hai tuần.”** Đây chỉ là **đầu ra được yêu cầu**, chưa rõ quyết định. Ba người có thể cần ba câu trả lời khác nhau từ **cùng dữ liệu**:

| Người đọc | Quyết định thật cần hỗ trợ | Điều cần nhìn trước |
|---|---|---|
| **Nhóm vận hành** | Có cần bố trí thêm nhân viên xử lý booking tuần tới? | **Số booking tuyệt đối, cao điểm, năng lực xử lý** |
| **Nhóm tăng trưởng** | Có cần xem lại phân bổ traffic Organic/Paid và luồng chuyển đổi? | **CVR theo kênh, tỷ trọng lưu lượng, chi phí và mục tiêu** |
| **Người phụ trách sản phẩm** | Có dấu hiệu UX/checkout bị ảnh hưởng không? | **CVR trong cohort so sánh được, lỗi funnel, thay đổi tracking** |

Nếu chưa biết độc giả và quyết định, “chọn một chart đẹp” có thể dẫn đến **đúng số nhưng sai trọng tâm**.

### 2.1. Mẫu ghi brief chỉ một phút

Trước khi mở phần mềm vẽ, điền:

- **Ai** đọc? Người có quyền **quyết định gì**?
- **Câu hỏi:** Giá trị nào đã thay đổi, so với mốc nào?
- **Thước đo và mẫu số:** Booking, khách, session, doanh thu, tỷ lệ, margin?
- **Khoảng thời gian và tính so sánh:** Cùng lịch, timezone, đối tượng, định nghĩa?
- **Thông điệp dự kiến:** Một câu có thể chứng minh hoặc bác bỏ.
- **Bằng chứng:** 1–3 con số hoặc so sánh đủ để làm rõ câu đó.
- **Giới hạn:** Điều gì dữ liệu **chưa** chứng minh?
- **Hành động:** Điều gì thay đổi nếu thông điệp đúng; có cần kiểm thêm?

Không phải slide nào cũng cần khuyến nghị thực thi. Nếu bằng chứng chỉ mô tả, **khuyến nghị phù hợp có thể là xác thực nguyên nhân hoặc làm rõ mục tiêu trước khi hành động**.

## 3. Phân biệt năm tầng nội dung trong data storytelling

| Tầng | Ví dụ | Đánh giá |
|---|---|---|
| **Chủ đề** | “Hiệu quả kênh Organic và Paid” | Nêu lĩnh vực, **chưa có phát hiện** |
| **Câu hỏi** | “Booking và CVR đổi thế nào giữa hai tuần?” | Xác định điều cần phân tích |
| **Phát hiện** | “Booking 580→690; CVR tổng 5,80%→5,75%.” | **Có dữ kiện**, chưa lý giải cơ chế |
| **Thông điệp chính** | “Booking tăng 19% nhờ lưu lượng tăng; CVR tổng giảm nhẹ trong khi CVR hai kênh đều cải thiện.” | Cần sửa chữ **“nhờ”** nếu chỉ có phân rã số học, tránh suy nhân quả; thêm rõ mix |
| **Khuyến nghị có điều kiện** | “Kiểm phần dịch chuyển cơ cấu và chi phí Paid trước khi chuyển ngân sách; đồng thời lập kế hoạch tải booking cao hơn.” | Hành động gắn câu hỏi, **không khẳng định hiệu quả chiến dịch** |

Một câu có thể **đúng toán** nhưng sai mức bằng chứng. Nên sửa thông điệp chưa chặt thành:

> “**Booking tăng gần 19% khi sessions tăng 20%; CVR tổng giảm 0,05 điểm phần trăm dù CVR từng kênh tăng 0,5 điểm.**”

Khi cần giải thích **vì sao hai hướng ngược nhau**, bổ sung câu phụ về tỷ trọng Paid và phân rã ở các mục tiếp.

### 3.1. Câu chuyện không đồng nghĩa phóng đại

Viết “**tăng trưởng đột phá**” khi +19% trong hai tuần nhưng không có mục tiêu, độ dao động lịch sử hoặc bối cảnh là một **nhận định cảm tính**. Viết “**giảm mạnh CVR**” khi 5,80%→5,75% là sai cảm nhận về **độ lớn tuyệt đối**.

Câu chuyên nghiệp:
- Phải có **đại lượng rõ**, không dùng “khách hàng tăng” nếu chỉ có sessions.
- Nêu **mốc so sánh** và số chênh cả tuyệt đối/tương đối khi có ích.
- Không gọi một biến động quan sát là **tác động của chiến dịch** nếu chưa xác định causal effect.
- Không giấu số đo **ngược chiều**: tăng booking nhưng CVR gộp giảm nhẹ vẫn phải được thể hiện trung thực.

## 4. Bộ ví dụ tự chứa: hai tuần booking theo Organic/Paid

**Bối cảnh tổng hợp:** ứng dụng đặt lịch/xác nhận booking thuê nhà, so hai tuần **02–08/11/2026** và **09–15/11/2026** (thứ Hai–Chủ nhật), theo múi giờ **Asia/Ho_Chi_Minh**. Mỗi session đủ điều kiện được gán vào **một** trong hai kênh Organic/Paid; một booking confirmed có đúng một kênh quy thuộc trong mô hình này. Số liệu dưới đã được giả định **hoàn chỉnh và dedup**, không có traffic bot/test, không có chuyển định nghĩa tracking giữa hai tuần.

- **Sessions:** số phiên đủ điều kiện, không phải số **người dùng duy nhất**.
- **Confirmed bookings:** số booking xác nhận, không phải doanh thu, đơn trả tiền hoặc người thuê thành công.
- **Session CVR:** `confirmed\ bookings / eligible\ sessions`; booking và session dùng cùng cửa sổ quy thuộc.
- **Channel:** một nhãn quy thuộc đúng một kênh/booking/session trong bài học; thực tế cần kiểm luật attribution.
- **Chất lượng dữ liệu:** giả định không có chậm nhận event, duplicate, thay đổi logic confirmed hoặc lệch timezone.
- **Mục tiêu:** học viết thông điệp và chọn biểu đồ, **không đánh giá ROI quảng cáo hay nhân quả**.

| Tuần | Kênh | Sessions | Confirmed bookings | CVR = bookings/sessions |
|---|---|---:|---:|---:|
| **02–08/11** | **Organic** | **6.000** | **420** | **7,00%** |
| **02–08/11** | **Paid** | **4.000** | **160** | **4,00%** |
| **02–08/11 – Tổng** | | **10.000** | **580** | **5,80%** |
| **09–15/11** | **Organic** | **5.000** | **375** | **7,50%** |
| **09–15/11** | **Paid** | **7.000** | **315** | **4,50%** |
| **09–15/11 – Tổng** | | **12.000** | **690** | **5,75%** |

**Tự kiểm:**
- Tuần 1: `6\,000+4\,000=10\,000` sessions; `420+160=580` bookings.
- Tuần 2: `5\,000+7\,000=12\,000` sessions; `375+315=690` bookings.
- Tuần 1: `580/10\,000=0.058=5.80\%`.
- Tuần 2: `690/12\,000=0.0575=5.75\%`.

**Không thêm biến không có dữ liệu:** Bảng không có **ad spend, CAC, revenue, contribution margin, A/B assignment, customer IDs, rủi ro hủy booking hay chỉ tiêu công ty**. Vì thế không được suy “Paid có ROI tốt hơn”, “chi phí chuyển đổi giảm” hoặc “chiến dịch đã gây tăng booking” từ các số này.

## 5. Phát hiện cấp toàn hệ thống: chênh tuyệt đối và tương đối

### 5.1. Booking tăng

\[
\begin{aligned}
\Delta B&=690-580=\boxed{+110\text{ bookings}},\\
g_B&=\frac{690-580}{580}\times100\%
=\frac{110}{580}\times100\%
\approx\boxed{+18{,}97\%}.
\end{aligned}
\]

Khi nói ngắn cho lãnh đạo, có thể làm tròn **+19%**, nhưng trong bảng kiểm nên lưu số tuyệt đối **+110** và tỷ lệ chưa làm tròn.

### 5.2. Sessions tăng nhanh hơn booking

\[
\begin{aligned}
\Delta S&=12\,000-10\,000=\boxed{+2\,000},\\
g_S&=\frac{2\,000}{10\,000}\times100\%=\boxed{+20\%}.
\end{aligned}
\]

Vì tăng số phiên **20%** lớn hơn tăng booking **18,97%**, session CVR toàn bộ giảm nhẹ.

### 5.3. CVR gộp giảm 0,05 **điểm phần trăm**, không phải 0,05%

\[
\begin{aligned}
CVR_1&=580/10000=5.80\%,\\
CVR_2&=690/12000=5.75\%,\\
\Delta CVR&=5.75\%-5.80\%
=\boxed{-0.05\text{ điểm phần trăm}}.
\end{aligned}
\]

**Phân biệt thang đo:**
- Chênh **điểm phần trăm (pp)**: `-0.05\ pp`.
- Thay đổi **tương đối của tỷ lệ**: `(5.75-5.80)/5.80\approx-0.8621\%`.
- Không viết “CVR giảm **0,05%**” mà không rõ đang nói **relative percent** hay **percentage points**.

Sự thay đổi gộp **−0,05 pp** là nhỏ về độ lớn tuyệt đối, chưa có bằng chứng về **ý nghĩa thống kê** hay **tác động kinh doanh**; cần số kỳ lịch sử, phân phối, đơn vị độc lập và chi phí quyết định để đánh giá.

## 6. Phát hiện cấp kênh: cả hai CVR đều cải thiện

| Kênh | Sessions tuần 1 → 2 | Bookings tuần 1 → 2 | CVR tuần 1 | CVR tuần 2 | Δ CVR |
|---|---|---|---:|---:|---:|
| **Organic** | 6.000→5.000 | 420→375 | **7,00%** | **7,50%** | **+0,50 pp** |
| **Paid** | 4.000→7.000 | 160→315 | **4,00%** | **4,50%** | **+0,50 pp** |
| **Tổng** | 10.000→12.000 | 580→690 | **5,80%** | **5,75%** | **−0,05 pp** |

**Đây không phải mâu thuẫn số học:** CVR tổng là **trung bình có trọng số theo sessions**, và **trọng số kênh đã đổi**. Nếu chỉ đọc hàng Tổng, ta có thể kể sai câu chuyện “quy trình chuyển đổi kém đi ở mọi nhóm”.

Tỷ trọng sessions:
- Paid tuần 1: `4\,000/10\,000=\boxed{40\%}`.
- Paid tuần 2: `7\,000/12\,000=\boxed{58.33\%}`.
- Paid tăng **18,33 pp về tỷ trọng**; Organic giảm từ **60% xuống 41,67%**.
- Paid có CVR thấp hơn Organic **ở cả hai tuần** (4 vs 7%; 4,5 vs 7,5%).

Một câu đã có cơ sở bằng bảng: **“Mặc dù tỷ lệ booking/session trong từng kênh tăng 0,5 pp, tỷ trọng sessions Paid (kênh có CVR thấp hơn) tăng từ 40% lên 58,3%, kéo CVR gộp giảm nhẹ.”**

**Giới hạn:** “Kéo” ở đây nói về **phân rã trung bình có trọng số**, không chứng minh Paid gây giảm conversion của cùng một khách hoặc việc chuyển ngân sách sẽ cải thiện business outcome.

## 7. Phân rã có thể kiểm: cơ cấu kênh và tỷ lệ trong kênh

Gọi:
- `w_{c,t}=S_{c,t}/\sum_jS_{j,t}` là **trọng số sessions** của kênh `c` tuần `t`;
- `r_{c,t}=B_{c,t}/S_{c,t}` là **CVR trong kênh**;
- `R_t=\sum_cw_{c,t}r_{c,t}` là **CVR gộp**.

Chọn quy tắc phân rã **mix-first, rate-second**:

\[
\Delta R=
\underbrace{\sum_c(w_{c,2}-w_{c,1})r_{c,1}}_{\mathrm{Mix\ effect}}
+
\underbrace{\sum_cw_{c,2}(r_{c,2}-r_{c,1})}_{\mathrm{Within\ effect}}.
\]

Đây là **đồng nhất thức số học**, nhưng kết quả “đóng góp từng yếu tố” **phụ thuộc thứ tự quy ước** nếu chọn baseline khác; không đồng nghĩa causal attribution.

### 7.1. Giữ tỷ lệ từng kênh như tuần 1, thay cơ cấu sang tuần 2

\[
R_{\mathrm{newmix,oldrates}}
=\frac{5000}{12000}(7\%)
+\frac{7000}{12000}(4\%)
=\frac{350+280}{12000}
=\boxed{5.25\%}.
\]

Phần đổi do **cơ cấu theo quy tắc đã chọn**:

\[
\mathrm{Mix\ effect}
=5.25\%-5.80\%
=\boxed{-0.55\ pp}.
\]

### 7.2. Sau đó giữ cơ cấu tuần 2 và cập nhật tỷ lệ từng kênh

\[
\begin{aligned}
\mathrm{Within\ effect}
&=\frac{5000}{12000}(7.5\%-7\%)\\
&\quad+\frac{7000}{12000}(4.5\%-4\%)\\
&=\boxed{+0.50\ pp}.
\end{aligned}
\]

Kiểm lại:

\[
\boxed{\Delta R=-0.55+0.50=-0.05\ pp}.
\]

**Thông điệp sau phân rã:** “Cơ cấu traffic dịch về Paid đóng góp −0,55 pp, còn CVR từng kênh cải thiện đóng góp +0,50 pp; hai phần gần triệt tiêu, nên CVR toàn bộ giảm nhẹ −0,05 pp.”

Cách diễn giải này **mạnh hơn** câu “CVR toàn hệ thống giảm”, vì nêu được **cấu trúc đối nghịch** thay vì giả định hiệu suất mọi kênh đi xuống. Nhưng nó vẫn là **mô tả có điều kiện trên cách nhóm kênh**, chưa chứng minh yếu tố nào gây ra conversion sau khi kiểm soát khách/thiết bị/sản phẩm.

### 7.3. Dùng đơn vị booking để kể chuyện khác nhưng nhất quán

Từ **580 booking tuần 1**:
1. **Hiệu ứng số phiên:** Giữ CVR tổng tuần 1 5,8%, tăng sessions lên 12.000 ⇒ `12\,000(5.8\%)=696` booking giả định, tức **+116**.
2. **Hiệu ứng cơ cấu kênh:** Giữ tỷ lệ từng kênh tuần 1, chuyển sang session mix tuần 2 ⇒ **630 booking**, tức **−66** so 696.
3. **Hiệu ứng cải thiện trong kênh:** Dùng CVR thực tuần 2 ⇒ **690 booking**, tức **+60** so 630.

\[
\boxed{580+116-66+60=690}.
\]

| Bước quy ước | Booking phản thực theo công thức | Chênh với bước trước |
|---|---:|---:|
| Mốc tuần 1 | **580** | — |
| Sessions tuần 2 × CVR gộp cũ | **696** | **+116** |
| Sessions kênh tuần 2 × CVR từng kênh cũ | **630** | **−66** |
| Sessions và CVR kênh tuần 2 thực | **690** | **+60** |

Đây là **counterfactual arithmetic** (đổi từng biến trong công thức) chứ không phải **causal counterfactual** được nhận diện từ thí nghiệm. Không nói “thêm 2.000 sessions đã **gây ra chính xác** 116 bookings” hoặc “Paid đã làm mất 66 bookings thật”: chúng là **các thành phần trong phân rã theo thứ tự cố định**, không là outcome có thể quan sát song song.

## 8. Viết câu thông điệp trước rồi mới quyết định xem biểu đồ nào hữu ích

Từ cùng bảng, có thể đưa ra ba headline **đúng nhưng phục vụ các quyết định khác nhau**:

| Câu hỏi của độc giả | **Thông điệp trước** | Loại bằng chứng cần nhìn | Loại biểu đồ phù hợp **sau** |
|---|---|---|---|
| **Capacity**: số việc phải xử lý đổi thế nào? | “Booking tăng **110 (+19%)** từ tuần 1 sang tuần 2; cần kiểm năng lực xử lý trước tuần tới.” | **580 vs 690** và tải cao điểm nếu có | Hai cột cùng mốc 0, hoặc slope chart hai điểm |
| **Conversion**: tỷ lệ trong kênh đổi ra sao? | “CVR Organic/Paid đều tăng **0,5 pp**, dù CVR gộp giảm **0,05 pp** khi cơ cấu chuyển về Paid.” | Hai tỷ lệ theo nhóm và tổng, cùng denominator | Slope/dumbbell theo kênh + chú thích mix; bảng nhỏ nếu ít số |
| **Growth mix**: vì sao tổng CVR khác từng kênh? | “Phân rã CVR: mix **−0,55 pp**, cải thiện trong kênh **+0,50 pp**, tổng **−0,05 pp**.” | Các bước của một phân rã có quy ước | Waterfall từ 5,80%→5,25%→5,75% với mốc và giải thích |

**Không đưa cả ba thông điệp lên một biểu đồ rối.** Một màn hình chính nên làm rõ **một câu hỏi/đề xuất**, số phụ chuyển vào chú thích, bảng chi tiết hoặc phụ lục.

**Chọn chart là hệ quả của quan hệ cần chứng minh:**
- **So hai mức tuyệt đối** → cột hoặc slope.
- **So nhiều nhóm cùng thước đo** → bar/dumbbell/small multiples.
- **Đi qua các bước cộng–trừ** → waterfall, nếu các bước là một đồng nhất thức có ghi quy tắc.
- **Đọc chuỗi thời gian** → đường khi có nhiều kỳ và dữ liệu được chuẩn hóa.
- **Cơ cấu share** → stacked bars hoặc 100%-stacked khi thật sự cần composition; giữ số tuyệt đối ở nơi khác.
- **Phân phối/bất định** → histogram, box/interval plot và sample sizes.
- **Tương quan** → scatterplot; **không** tự đặt headline quan hệ nhân quả.

## 9. “Một câu một ý”: thông điệp phải kiểm chứng được

Một cấu trúc hữu dụng:

> **[Đại lượng/đối tượng] + [thay đổi/hướng] + [độ lớn] + [kỳ/mốc] + [giải thích có mức bằng chứng] + [hệ quả hoặc điều cần kiểm].**

Tùy không gian, có thể dùng **headline một câu ngắn** rồi ghi kỳ và mẫu số ở subheading; không ép nhét mọi chi tiết vào 25 từ và làm khó đọc.

### 9.1. Ba lần biên tập cùng một ý

| Cấp | Câu viết | Vấn đề/cải thiện |
|---|---|---|
| **Rất yếu** | “Báo cáo hiệu quả kênh tuần” | Chỉ là chủ đề, không có kết luận |
| **Yếu** | “Kênh Paid thay đổi mạnh” | Không rõ chỉ số, hướng, mốc; có thể gây hiểu lầm |
| **Còn thiếu** | “CVR tổng giảm nhẹ 0,05 điểm phần trăm” | Đúng số, nhưng có thể khiến người đọc tưởng các kênh cùng giảm |
| **Tốt** | “CVR từng kênh đều tăng 0,5 pp; CVR gộp giảm 0,05 pp khi tỷ trọng Paid tăng.” | Nêu nghịch lý, hướng và bối cảnh |
| **Tốt cho quyết định** | “Booking tăng 19%; trước khi đổi ngân sách, kiểm cơ cấu Paid và hiệu quả chi phí vì CVR gộp che cải thiện từng kênh.” | Kết nối hành động kiểm chứng, không khẳng định ROI |

**Biên tập cuối:** Với tiêu đề đồ thị, nên thêm **“tuần 09–15/11 so với 02–08/11/2026”** ở subheading hoặc trong caption. Nếu người đọc phải đoán tháng, đơn vị hoặc baseline, headline chưa tự chứa.

### 9.2. Tránh chủ ngữ và động từ mơ hồ

- “**Hiệu quả tăng**” → Hiệu quả là booking, tỷ lệ, CAC, NPS hay doanh thu?
- “**Paid tăng 75%**” → Paid sessions tăng `(7000-4000)/4000=75\%`; nhưng **Paid bookings** tăng `(315-160)/160=96.875\%`. Cần nêu cái nào.
- “**Tăng 0,5%**” → Organic CVR tăng **0,5 pp**, tương đối `(7.5-7)/7\approx7.14\%`; hai cách đo khác nhau.
- “**Organic giảm**” → Organic **sessions** giảm 6.000→5.000, còn Organic **CVR** tăng 7→7,5%; tuyệt đối không dùng chung từ “giảm” cho mọi metric.

### 9.3. Một câu không được chứa bốn nguyên nhân chưa kiểm

Không viết “Paid tăng nhờ tối ưu SEO, quảng cáo tốt hơn, khách trung thành hơn và checkout mới tốt hơn” khi bảng chỉ có channel/session/booking. Bài phân tích hiện tại **chưa biết** spend, source mix chi tiết, đối tượng, chiến dịch, người dùng lặp lại, checkout changes hay randomization.

**Nguyên tắc:** Chỉ nói bằng mức chứng cứ bạn có. Khi thiếu dữ liệu, câu **“Cần kiểm X trước khi quyết Y”** là một thông điệp hữu ích, không phải dấu hiệu thất bại phân tích.

## 10. Kiểm tra một headline bằng phép thử “So what?” và “Show me”

Hai câu hỏi có thể dùng trong mọi buổi review:

1. **So what?** Nếu câu đúng, người đọc sẽ quyết định, hỏi hoặc hành động khác đi điều gì?
2. **Show me.** Chỉ ra những ô dữ liệu, công thức và nhóm so sánh nào khiến câu đó đáng tin; có cách giải thích khác không?

Ví dụ kiểm lần lượt:

| Headline thử nghiệm | So what? | Show me | Phán đoán |
|---|---|---|---|
| “Số booking tăng.” | Nhóm vận hành có thể cần kiểm tải. | 580→690, +110 | **Đúng nhưng thiếu mốc và độ lớn** |
| “Paid hoạt động kém hơn trước.” | Có thể dẫn đến cắt budget. | Paid CVR **4%→4,5%** | **Sai theo định nghĩa CVR** |
| “Tất cả kênh đều có CVR tốt hơn.” | Có thể nghĩ CVR tổng cũng tăng. | Organic +0,5 pp, Paid +0,5 pp; tổng **−0,05 pp** | **Đúng trong từng kênh nhưng cần nêu mix** |
| “Đổi mix gây giảm CVR 0,55 pp.” | Hấp dẫn nhưng dễ hiểu như hiệu ứng causal. | Phân rã **mix-first −0,55 pp** | **Chỉ nói đóng góp số học**, không nhân quả |
| “Booking tăng 19%, cần tăng 19% số nhân viên.” | Quyết định nhân sự ngay. | Chưa có hourly distribution, backlog, productivity | **Khuyến nghị vượt bằng chứng** |
| “CVR tổng giảm 0,05 pp dù từng kênh +0,5 pp; kiểm mix/chi phí Paid trước khi phân bổ budget.” | Biết cần kiểm gì tiếp. | Tỷ trọng Paid 40→58,33%, decomposition | **Phù hợp scope và giới hạn** |

Nếu không thể chỉ ra ô hoặc mã tính chứng minh câu, đó thường là **giả thuyết** hoặc **ý kiến**, không phải headline đã chứng minh. Có thể giữ giả thuyết nhưng **phải gắn nhãn**.

### 10.1. Quy tắc đổi tên sau khi nhìn chứng cứ

Khi thông điệp ban đầu bị số liệu bác bỏ, **sửa thông điệp** chứ không sửa chart để bảo vệ câu chuyện. Ví dụ người phụ trách muốn thấy “Organic giảm hiệu quả” nhưng CVR Organic đã tăng 7→7,5%; không cắt trục hoặc đổi thứ tự biểu đồ để gợi cảm giác giảm. Có thể nói “Organic **sessions** giảm 1.000 trong khi CVR cải thiện 0,5 pp”; hai thay đổi khác thước đo.

## 11. Bốn cấp độ lời khẳng định và bằng chứng tương ứng

Người viết cần xác định **cấp độ** của từng câu trước khi công bố:

| Cấp | Cách nói | Điều kiện cần | Câu ví dụ phù hợp |
|---|---|---|---|
| **Mô tả** | “Số đo A tăng/giảm.” | Chỉ số được định nghĩa và đối soát, mốc so sánh rõ | “Booking 580→690 (+19%) giữa hai tuần.” |
| **Phân rã định lượng** | “Theo quy tắc X, thành phần Y góp +/− Z.” | Đồng nhất thức và thứ tự phân rã minh bạch | “Mix-first đóng góp −0,55 pp; within-rate +0,50 pp.” |
| **Giả thuyết cơ chế** | “Có thể do thay đổi phân khúc/thiết bị/giá.” | Dấu hiệu hỗ trợ, kế hoạch kiểm chứng và giả thuyết cạnh tranh | “Cần kiểm Paid mix theo thiết bị và chiến dịch để xem chất lượng phiên.” |
| **Nhân quả** | “Can thiệp X làm Y thay đổi so với nếu không can thiệp.” | Thiết kế nhận diện và giả định hợp lệ: thí nghiệm/đối chứng hoặc phương pháp causal thích hợp | “Hiệu ứng tăng thêm từ thử nghiệm random hóa là ...” **chỉ sau khi có kết quả** |

**Bẫy:** Từ **“do”**, **“nhờ”**, **“khiến”**, **“gây”** dễ chuyển một so sánh có thật thành claim causal **không có thiết kế phù hợp**. Cụm “theo phân rã số học” giúp giới hạn diễn giải ở **thang mô tả**.

### 11.1. Điểm cần thiết của cấp độ dự báo

Một dự báo còn là loại thông điệp khác: “Dự kiến booking tăng 10–15% tuần tới” cần **mô hình dự báo**, điểm chốt dữ liệu, khoảng bất định, kiểm backtest và quy tắc sử dụng. **Hai tuần số liệu** ở bài **không đủ để tự tạo dự báo tuần thứ ba đáng tin**, dù đường nối 580→690 trông đi lên.

## 12. Viết thông điệp có số nhưng không biến tương quan thành nhân quả

Trong bộ ví dụ, Paid sessions tăng **4.000→7.000 (+75%)** và total bookings tăng **580→690 (+19%)**. Một headline kiểu:

> “Chiến dịch Paid đã tạo thêm 110 booking.”

**Không hợp lệ.** Bảng không có thí nghiệm phân bổ, thời gian exposure, đối chứng, organic spillover hay chi phí Paid. Số **+110** là tăng booking **tổng hệ thống**, không phải incremental bookings do Paid.

Câu đúng ở mức dữ liệu:

> “Paid chiếm tỷ trọng phiên cao hơn trong tuần 2 (58,3% so với 40%); booking toàn hệ thống tăng 110, nhưng bảng hiện chưa xác định được hiệu quả tăng thêm của Paid.”

### 12.1. Khi cần câu trả lời mang tính quyết định, yêu cầu bằng chứng nào?

Nếu quyết định là **tăng ngân sách Paid**, cần thêm:
- **Chi phí** theo kênh và chu kỳ, cách ghi nhận hoàn/khuyến mại;
- **Số lượng booking thực có lợi nhuận**, không chỉ count confirmed;
- **Attribution contract**, cửa sổ đo lường, đa thiết bị và organic cannibalization;
- **Incremental lift** từ randomized holdout/geo test hoặc thiết kế causal phù hợp;
- **Uncertainty** và rủi ro ảnh hưởng nhóm người dùng;
- **Giới hạn vận hành** (supply, đối tác, tỷ lệ hủy, SLA).

Khi chưa có chúng, khuyến nghị an toàn là **kiểm ROI/incrementality trước khi tái phân bổ**; không tự ý chốt tăng/giảm spend chỉ từ CVR.

## 13. Chọn baseline: cùng kỳ, cùng mùa, cùng định nghĩa

Câu “tăng 19%” chỉ có ý nghĩa khi rõ **so với gì**. Hai tuần kế tiếp 02–08 và 09–15/11/2026 đã cùng thứ Hai–Chủ nhật, nhưng **chưa biết**:
- có ngày lễ, khuyến mại, thiếu nguồn, chiến dịch lớn hoặc thay đổi sản phẩm không;
- có biến động mùa vụ trong tháng, ngày trả lương, cuối tuần không;
- có thay đổi tracking `confirmed_booking`, sessionization, attribution không;
- hai tuần có tập khách và nguồn truy cập so sánh được không;
- mức tăng 19% có vượt độ dao động thông thường không.

**Mốc so sánh** có thể là tuần trước, cùng tuần năm trước, target, dự báo baseline hay đối chứng; mỗi mốc trả lời **một câu hỏi khác**. Không chọn baseline chỉ vì nó làm % đẹp hơn.

### 13.1. Một checklist định nghĩa cho số trong headline

| Thành phần | Trong bài ví dụ | Nếu thực tế thiếu |
|---|---|---|
| **Numerator** | Confirmed bookings dedup | Không gọi raw event count là booking |
| **Denominator** | Eligible sessions | Không gọi CVR là tỷ lệ khách hàng unique |
| **Channel assignment** | Một session/booking thuộc Organic hoặc Paid | Nêu missing/multi-touch và quy tắc phân bổ |
| **Time** | Hai tuần địa phương 02–08, 09–15/11/2026 | Kiểm timezone và ngày đủ event |
| **Status maturity** | Booking đã confirmed hoàn chỉnh | Báo provisional hoặc backfill nếu chưa chốt |
| **Mix** | Paid 40%→58,33% sessions | Không suy hiệu suất toàn bộ từ mỗi kênh đơn lẻ |
| **Decision cost** | Không có spend/margin | Không dùng chỉ số volume làm ROI |

Nếu một trong các điều kiện nền không được thỏa mãn, câu headline phải **hạ mức chắc chắn**, thêm chú thích hoặc dừng công bố.

## 14. Cấu trúc “kết luận trước, bằng chứng sau”: message pyramid

Thay vì lần lượt trình bày 20 bước SQL rồi cuối cùng mới có nhận định, người phân tích có thể dùng:

1. **Kết luận chính (headline):** người đọc cần biết gì nhất?
2. **Bằng chứng số 1:** quy mô tuyệt đối và kỳ so sánh.
3. **Bằng chứng số 2:** phân tích theo nhóm/baseline giúp giải thích phần gây hiểu nhầm.
4. **Bằng chứng số 3 (nếu cần):** độ tin cậy, giới hạn hoặc kiểm chứng độc lập.
5. **Hành động/next check:** quyết định gì đã có đủ cơ sở; còn thiếu dữ liệu nào?

### 14.1. Cấu trúc cho người quản lý vận hành

**Headline:** “Booking tăng 110 (+19%) giữa hai tuần; cần kiểm tải nhận booking trước kỳ kế tiếp.”

**Số hỗ trợ:** 580→690 booking; tăng 110. **Giới hạn:** không biết phân bố booking theo giờ, thời gian xử lý hay số ca. **Hành động có căn cứ:** yêu cầu số lượng booking theo khung giờ, tồn đọng và SLA trước khi tăng nhân sự; chưa quyết ngay “cần thêm 19% người”.

### 14.2. Cấu trúc cho người quản lý tăng trưởng

**Headline:** “CVR trong Organic/Paid đều cải thiện 0,5 pp; CVR tổng giảm 0,05 pp khi Paid chiếm tỷ trọng phiên lớn hơn.”

**Số hỗ trợ:** Paid sessions 4.000→7.000, tỷ trọng 40→58,33%; CVR Organic 7→7,5%, Paid 4→4,5%. **Giới hạn:** không có spend, marginal profit, incremental lift. **Việc tiếp theo:** kiểm chất lượng Paid traffic và lợi nhuận tăng thêm trước thay đổi ngân sách.

### 14.3. Cấu trúc cho người phụ trách sản phẩm

**Headline:** “Chưa thấy CVR trong từng kênh đi xuống ở hai tuần được quan sát; không nên suy lỗi checkout chỉ từ CVR gộp −0,05 pp.”

**Số hỗ trợ:** cả hai CVR kênh +0,5 pp. **Giới hạn:** thay đổi cohort/người dùng hoặc các bước funnel khác có thể che vấn đề trong nhóm nhỏ. **Việc tiếp theo:** kiểm funnel theo thiết bị/phiên bản, event QA và thử nghiệm nếu muốn kết luận tác động UX.

**Đồng nhất dữ liệu; khác thứ tự ưu tiên thông điệp.** Khi nội dung cho ba độc giả, vẫn phải bảo đảm các số chính tương thích trên cùng metric và không che đi số phản chứng.

## 15. Chỉ chọn biểu đồ sau khi xác định phép so sánh

Thay vì chọn chart theo tính thẩm mỹ, dùng **mối quan hệ cần chứng minh**:

| Quan hệ trong headline | Biểu đồ đầu tiên cân nhắc | Trường hợp tránh |
|---|---|---|
| **Thay đổi tổng booking 580→690** | Hai cột, cùng trục 0; gắn +110/+19% | Đường nhiều điểm tưởng tượng từ hai quan sát |
| **CVR Organic/Paid tuần 1 vs 2** | Dumbbell/slope theo kênh, cùng thang % | Trục khác nhau cho từng kênh, không so được |
| **Paid session share 40→58,33%** | 100%-stacked bars, kèm số sessions tuyệt đối | Pie riêng từng tuần khó so góc và che mẫu số |
| **Phân rã −0,55 pp và +0,50 pp** | Waterfall hoặc bảng có thứ tự, bắt đầu 5,80% kết thúc 5,75% | Stacked “parts of whole” vì các số có dấu |
| **Số booking theo nhiều tháng/ngày** | Line chart **nếu thật có nhiều kỳ** | Tưởng tượng chuỗi ngày từ tổng tuần |
| **Độ phân tán khách/session** | Histogram/violin/box tùy mục đích và dữ liệu raw | Dùng average đơn thuần để kết luận tail |
| **Ước lượng lift có CI** | Interval/dot plot gắn mẫu và mốc 0 | Chỉ gắn dấu sao “significant” không giải thích |

**Một headline có thể cần một bảng nhỏ, không cần biểu đồ.** Với bốn con số CVR, bảng hai hàng và một chú thích chính có thể **nhanh hơn và trung thực hơn** một chart lớn.

### 15.1. Tránh chart “đúng số nhưng nói dối bằng hình”

- **Biểu đồ cột:** trục giá trị nên bắt đầu từ **0** khi độ dài cột mã hóa độ lớn; 580→690 trông tăng rõ, nhưng không kéo trục 575 để tạo cảm giác gấp nhiều lần.
- **Biểu đồ tỷ lệ:** hiển thị đơn vị **%/điểm phần trăm**, không để người đọc tự suy từ 0,058.
- **Trục đôi:** sessions và CVR trên hai trục y thường khiến hai đường “giao nhau” tạo mối liên hệ giả. Ưu tiên tách panel hoặc index có giải thích.
- **Màu:** không dùng chỉ đỏ/xanh để mã hóa tăng/giảm; thêm nhãn, biểu tượng hoặc chú thích, đủ tương phản và thân thiện người mù màu.
- **Sắp xếp:** so các kênh trong cùng thứ tự giữa tuần, không đảo thứ tự để tạo kịch tính.
- **Zero/unknown:** phân biệt **0 booking thực** với **chưa có dữ liệu**; missing không được vẽ thành 0.
- **Làm tròn:** giữ đủ chữ số để các phần đối soát cộng đúng; ±0,05 pp không được hiển thị thành 0,0 pp vì làm tròn một chữ số.

### 15.2. Nút thắt “hai điểm chưa tạo thành xu hướng dài hạn”

Cụm “xu hướng bền vững” cần nhiều kỳ và quy trình tính nhất quán. Trong bài chỉ có **hai tuần**, có thể nói “tăng **giữa hai tuần**”, không được nói “đang tăng liên tục sáu tuần”. Nếu người đọc đòi biểu đồ đường sáu tuần, phải có dữ liệu sáu tuần thật; không nội suy hoặc nhân bản để minh họa như dữ liệu quan sát.

## 16. Annotation: viết chữ lên biểu đồ để giảm công đọc

Một đồ thị tốt thường có **ba tầng chữ**:

1. **Headline trên chart:** kết luận số liệu cụ thể.
2. **Nhãn/annotation tại điểm cần chú ý:** mũi tên, `+110`, `−0.55\ pp`, thay đổi cơ cấu.
3. **Caption/phương pháp:** kỳ, timezone, đơn vị, numerator/denominator, nguồn, cutoff, phân rã sử dụng thứ tự gì.

### 16.1. Mẫu trước và sau khi biên tập

**Tiêu đề yếu:** “Conversion rates”.

**Tiêu đề tốt:** “CVR từng kênh tăng 0,5 pp, nhưng CVR tổng giảm 0,05 pp”.

**Subheading:** “Organic/Paid, hai tuần 02–08 và 09–15/11/2026; confirmed bookings / eligible sessions, giờ Việt Nam”.

**Nhãn chính:** “Paid share tăng 40%→58,33%”; “Mix −0,55 pp”; “Within +0,50 pp”.

**Caption bảo vệ suy luận:** “Phân rã số học theo mix-first; không ước lượng tác động nhân quả của quảng cáo.”

Nếu chart bắt buộc bị thu nhỏ và các nhãn không còn đọc được, hãy bỏ đường phụ và chọn một chart đơn giản hơn; **không chuyển thông tin thiết yếu thành tooltip chỉ xuất hiện khi hover**, vì ảnh tĩnh và thiết bị hỗ trợ có thể không truy cập được.

## 17. Dẫn dắt bằng số liệu nhưng vẫn nói điều chưa biết

Thông điệp có độ tin cậy thường chia thành ba phần:

| Phần | Điều có thể nói ở ví dụ | Không được tự khẳng định |
|---|---|---|
| **Biết từ dữ liệu** | Booking +110, sessions +2.000, Paid share +18,33 pp | Paid incremental ROAS dương |
| **Suy từ công thức** | Mix-first −0,55 pp; within +0,50 pp | 66 booking thật đã mất do budget Paid |
| **Chưa biết/cần kiểm** | Causal lift, spend, profit, journey, data drift | “Đã kiểm và xác nhận mọi nguyên nhân” |

Đặt **giới hạn ngay gần claim** có thể làm người đọc tin hơn, vì giảm nguy cơ biến một bảng mô tả thành quyết định vượt bằng chứng.

### 17.1. Độ bất định thống kê có được yêu cầu không?

Không phải mọi dashboard mô tả đều cần p-value. Nhưng nếu câu hỏi là “tỷ lệ 5,80% và 5,75% **thực sự khác nhau hay chỉ nhiễu mẫu?**”, cần xác định:
- Session là đơn vị quan sát **độc lập** hay nhiều session cùng người?
- Booking có thể lặp nhiều lần/session? Exposure window và attribution có phù hợp Bernoulli không?
- Có randomization, group-level clustering, seasonality và historical variability nào?
- Có dùng nhiều nhóm/tuần rồi chỉ chọn điểm cực trị?
- Cần ước lượng interval dưới giả định mô hình nào, mức thiệt hại khi quyết định sai?

Với **chỉ hai tổng theo tuần**, chưa đủ để tuyên bố một khác biệt **có ý nghĩa thống kê** hoặc “checkout tốt hơn nhờ UX”. Trong báo cáo hiện tại, nêu rõ **chênh mô tả −0,05 pp** là phù hợp hơn việc tự thêm sao ý nghĩa.

## 18. Tránh “story first” biến thành bóp méo dữ liệu

“Viết thông điệp trước biểu đồ” **không** có nghĩa quyết headline trước khi phân tích hoặc ép dữ liệu khớp câu chuyện. Thứ tự chuẩn:

```mermaid
flowchart TD
  A["Xác định độc giả và quyết định"] --> B["Định nghĩa KPI, grain, kỳ và baseline"]
  B --> C["Khám phá/kiểm dữ liệu và giả thuyết cạnh tranh"]
  C --> D["Viết headline tạm dựa trên phát hiện"]
  D --> E{"Bằng chứng có chứng minh đầy đủ?"}
  E -->|Chưa| F["Sửa/hạ mức claim hoặc kiểm thêm"]
  F --> C
  E -->|Có| G["Chọn quan hệ cần nhìn và dạng biểu đồ"]
  G --> H["Thêm annotation, giới hạn, nguồn"]
  H --> I["Kiểm phản biện với người đọc"]
  I --> J["Công bố và ghi action/owner"]
```

**Phân tích dữ liệu trước khi chốt claim; viết claim trước khi chốt chart**. Đây là trình tự giúp bớt chạy theo “chart-first storytelling” nhưng không hợp thức hóa **confirmation bias**.

### 18.1. Chủ động tìm số phản chứng

Nếu headline “cả hệ thống cải thiện conversion”, hãy kiểm tổng CVR; nó **giảm −0,05 pp**. Nếu headline “Paid kém đi”, hãy xem Paid CVR **tăng 4→4,5%**. Nếu headline “booking tăng do Paid”, hãy xem Organic bookings **giảm 420→375** và chưa có đối chứng marketing. **Không chọn duy nhất con số hỗ trợ một câu đã định**.

## 19. Viết để hỗ trợ quyết định, không chỉ mô tả “một phát hiện thú vị”

### 19.1. Hành động được hỗ trợ và hành động chưa đủ bằng chứng

Trong ví dụ, có thể đề nghị **kiểm tra**:
- **Capacity:** xác nhận peak daily/hourly booking, backlog/SLA, năng suất hỗ trợ trước khi xếp ca.
- **Growth:** so **chi phí, marginal profit và incremental lift** của Organic/Paid trước thay ngân sách.
- **Product:** kiểm funnel theo thiết bị/app version và tracking nếu nghi ngờ UX dù within-channel CVR tăng.

**Không thể chỉ từ bảng này**:
- chốt tăng headcount 19%;
- công bố chính xác Paid đã tạo thêm 110 booking;
- nói campaign ROI tốt hoặc conversion change “significant”;
- dự báo tuần tiếp theo tăng 19%;
- nói mọi phân khúc khách đã được hưởng lợi như nhau.

### 19.2. Phân biệt “hãy hành động” với “hãy điều tra”

Một báo cáo có thể đề xuất hành động **khi bằng chứng và ngưỡng quyết định đầy đủ**; nếu không, một kết quả chuẩn là **“Chưa đổi ngân sách; giao Growth xác nhận CAC/incrementality và chuẩn bị kết luận tại mốc phê duyệt.”** Hành động **điều tra có owner và deadline** cũng là giá trị của phân tích, không phải né tránh quyết định.

### 19.3. Khi một điểm dữ liệu quan trọng hơn toàn bộ average

Một nhóm nhỏ bị lỗi thanh toán nghiêm trọng có thể không ảnh hưởng nhiều CVR tổng. Nếu KPI sản phẩm có guardrails về lỗi, an toàn hoặc quyền người dùng, phải **thể hiện ngoại lệ trọng yếu** dù trái headline “overall ổn định”. Một thông điệp tốt **không dùng trung bình để che rủi ro đuôi**.

## 20. Python: dựng bảng đúng grain và kiểm câu thông điệp

Dùng **pandas/NumPy** với bộ dữ liệu **tổng hợp** của bài. Một hàng là một **(tuần, kênh)** duy nhất. Không đọc file thật, không suy rằng sessions là users hoặc booking confirmed là doanh thu. `W1` ứng với 02–08/11/2026; `W2` ứng với 09–15/11/2026 theo **Asia/Ho_Chi_Minh**.

```python
import numpy as np
import pandas as pd

rows = [
    ("W1", "Organic", 6000, 420),
    ("W1", "Paid",    4000, 160),
    ("W2", "Organic", 5000, 375),
    ("W2", "Paid",    7000, 315),
]
df = pd.DataFrame(
    rows, columns=["week", "channel", "sessions", "bookings"]
)
df["cvr"] = df["bookings"] / df["sessions"]
df["session_share"] = (
    df["sessions"] /
    df.groupby("week")["sessions"].transform("sum")
)

assert not df[["week", "channel"]].duplicated().any()
assert (df["sessions"] > 0).all()
assert (df["bookings"] >= 0).all()

weekly = df.groupby("week")[["sessions", "bookings"]].sum()
weekly["cvr"] = weekly["bookings"] / weekly["sessions"]

assert weekly.loc["W1", "sessions"] == 10000
assert weekly.loc["W1", "bookings"] == 580
assert weekly.loc["W2", "sessions"] == 12000
assert weekly.loc["W2", "bookings"] == 690
assert np.isclose(weekly.loc["W1", "cvr"], 0.058)
assert np.isclose(weekly.loc["W2", "cvr"], 0.0575)

booking_delta = int(
    weekly.loc["W2", "bookings"] -
    weekly.loc["W1", "bookings"]
)
booking_growth = (
    weekly.loc["W2", "bookings"] /
    weekly.loc["W1", "bookings"] - 1
)
session_growth = (
    weekly.loc["W2", "sessions"] /
    weekly.loc["W1", "sessions"] - 1
)
total_cvr_change_pp = 100 * (
    weekly.loc["W2", "cvr"] - weekly.loc["W1", "cvr"]
)

assert booking_delta == 110
assert np.isclose(booking_growth, 110/580)
assert np.isclose(session_growth, 0.20)
assert np.isclose(total_cvr_change_pp, -0.05)

print(weekly)
print(df)
print("Booking change:", booking_delta)
print("Booking growth (%):", booking_growth * 100)
print("Session growth (%):", session_growth * 100)
print("Aggregate CVR change (pp):", total_cvr_change_pp)
```

**Lưu ý số gộp:** Tuần 1, trung bình đơn giản của hai channel CVR là `(7\%+4\%)/2=5.5\%`, **không phải** CVR tổng 5,8%. Phải dùng **`SUM(bookings)/SUM(sessions)`** vì số sessions của hai kênh không bằng nhau.

Trong hệ thống thật, số booking có thể được ghi nhận trễ, có nhiều session/người, thậm chí nhiều booking/session; khi đó **bookings/sessions không tự là xác suất Bernoulli một booking mỗi phiên**. Phải nêu rõ định nghĩa KPI và nguồn.

## 21. Python: phân rã đúng cơ cấu và within-rate

Quy tắc chính của bài là **mix-first, rate-second**. Code tái tạo **−0,55 pp + 0,50 pp = −0,05 pp** và phân rã booking **+116, −66, +60**.

```python
w1 = df[df["week"] == "W1"].set_index("channel").sort_index()
w2 = df[df["week"] == "W2"].set_index("channel")
w2 = w2.reindex(w1.index)

a = w1["session_share"].to_numpy()
b = w2["session_share"].to_numpy()
r1 = w1["cvr"].to_numpy()
r2 = w2["cvr"].to_numpy()

old_cvr = float(np.dot(a, r1))
mix_cvr = float(np.dot(b, r1))
new_cvr = float(np.dot(b, r2))
mix_effect_pp = 100 * (mix_cvr - old_cvr)
within_effect_pp = 100 * (new_cvr - mix_cvr)

assert np.isclose(old_cvr, 0.058)
assert np.isclose(mix_cvr, 0.0525)
assert np.isclose(new_cvr, 0.0575)
assert np.isclose(mix_effect_pp, -0.55)
assert np.isclose(within_effect_pp, +0.50)
assert np.isclose(
    mix_effect_pp + within_effect_pp, -0.05
)

# Phân rã theo bookings; giữ đơn vị booking.
volume_only = float(weekly.loc["W2", "sessions"] * old_cvr)
mix_only = float(np.dot(w2["sessions"].to_numpy(), r1))
actual = int(weekly.loc["W2", "bookings"])

assert np.isclose(volume_only, 696)
assert np.isclose(mix_only, 630)
assert actual == 690
assert np.isclose(
    580 + (volume_only-580)
    + (mix_only-volume_only)
    + (actual-mix_only), actual
)
print({
    "mix_pp": mix_effect_pp,
    "within_pp": within_effect_pp,
    "total_pp": mix_effect_pp + within_effect_pp,
    "booking_steps": [580, volume_only, mix_only, actual]
})
```

**Phân rã là phép toán xác định với quy tắc đã chọn**, không phải ước lượng tác động nhân quả. Nếu cập nhật within-rate **trước** mix, từng phần đóng góp có thể đổi mặc dù tổng vẫn bằng −0,05 pp. Cần công bố **phiên bản công thức** nếu theo dõi nhiều kỳ.

## 22. Python: tạo ba câu thông điệp từ cùng bộ số

Mã có thể kiểm các giá trị, nhưng **con người phải kiểm** tính đúng của chủ ngữ, giới hạn và mức bằng chứng trước khi phát hành.

```python
paid_share_w1 = float(
    df.loc[
        (df.week == "W1") & (df.channel == "Paid"),
        "session_share"
    ].iloc[0]
)
paid_share_w2 = float(
    df.loc[
        (df.week == "W2") & (df.channel == "Paid"),
        "session_share"
    ].iloc[0]
)
within = (w2["cvr"]-w1["cvr"]) * 100

assert np.isclose(paid_share_w1, 0.4)
assert np.isclose(paid_share_w2, 7/12)
assert np.allclose(within.to_numpy(), [0.5, 0.5])

message_for_ops = (
    f"Booking tăng {booking_delta:+d} "
    f"({booking_growth*100:+.1f}%) giữa hai tuần; "
    "cần kiểm năng lực xử lý trước khi xếp ca."
)
message_for_growth = (
    f"CVR từng kênh tăng {within.iloc[0]:.2f} pp, "
    f"nhưng CVR gộp đổi {total_cvr_change_pp:+.2f} pp; "
    "cơ cấu Paid tăng."
)
message_for_analysis = (
    f"Phân rã mix-first: mix {mix_effect_pp:+.2f} pp, "
    f"within {within_effect_pp:+.2f} pp."
)

print(message_for_ops)
print(message_for_growth)
print(message_for_analysis)
```

`f"{x:.2f}"` trong Python dùng **dấu chấm thập phân**; khi xuất bản tiếng Việt, hãy định dạng `-0.05` thành **−0,05 pp** đúng locale và giữ đủ chữ số quan trọng. Không dùng `replace` bừa trên cả mã/URL/ID.

## 23. Python/matplotlib: có thông điệp rồi mới vẽ

Ba ví dụ dùng **cùng DataFrame**, nhưng trả lời **ba câu hỏi riêng**. Không cần đưa cả ba lên một slide. Chúng là code thực hành **chưa được thực thi khi viết bài**.

### 23.1. Biểu đồ cột: booking cho người lập kế hoạch năng lực

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(7, 4))
labels = ["02–08/11", "09–15/11"]
counts = [
    int(weekly.loc["W1", "bookings"]),
    int(weekly.loc["W2", "bookings"])
]
bars = ax.bar(labels, counts)
ax.set_ylim(0, 760)
ax.set_ylabel("Confirmed bookings")
ax.set_title("Booking tăng 110 (+19%) giữa hai tuần")
for bar, count in zip(bars, counts):
    ax.text(
        bar.get_x() + bar.get_width()/2, count + 10,
        str(count), ha="center"
    )
fig.text(
    0.02, 0.01,
    "Ví dụ tổng hợp; chưa đủ peak hourly/SLA để chốt nhân sự.",
    fontsize=8
)
fig.tight_layout(rect=(0, 0.07, 1, 1))
plt.show()
```

Đường bar bắt đầu từ 0 để độ dài cột không **phóng đại** chênh lệch. Không suy “tăng 19% nhân sự” từ +19% booking khi chưa có phân bố theo giờ, năng suất và tồn đọng.

### 23.2. Dumbbell: hai channel CVR trên cùng trục

```python
fig, ax = plt.subplots(figsize=(8, 4))
for y, channel in enumerate(["Organic", "Paid"]):
    prior = 100 * float(w1.loc[channel, "cvr"])
    current = 100 * float(w2.loc[channel, "cvr"])
    ax.plot([prior, current], [y, y])
    ax.scatter([prior, current], [y, y])
    ax.text(prior - 0.05, y - 0.14, f"{prior:.1f}%", ha="right")
    ax.text(current + 0.05, y - 0.14, f"{current:.1f}%", ha="left")
ax.set_yticks([0, 1], ["Organic", "Paid"])
ax.invert_yaxis()
ax.set_xlim(0, 9)
ax.set_xlabel("Booking / eligible sessions (%)")
ax.set_title("CVR trong mỗi kênh đều tăng 0,5 pp")
fig.text(
    0.02, 0.01,
    "CVR tổng giảm 0,05 pp; tỷ trọng Paid tăng 40→58,33%.",
    fontsize=8
)
fig.tight_layout(rect=(0, 0.07, 1, 1))
plt.show()
```

Một trục x dùng chung cho cả hai nhóm. Câu caption nhắc **tổng gộp đi ngược chiều**; không giấu tín hiệu trái headline.

### 23.3. Waterfall: cộng trừ theo một quy tắc minh bạch

```python
steps = ["W1", "Sessions", "Mix", "Within", "W2"]
heights = [580, +116, -66, +60, 690]
bottoms = [0, 580, 696, 630, 0]

fig, ax = plt.subplots(figsize=(9, 4))
ax.bar(range(5), heights, bottom=bottoms)
ax.set_xticks(range(5), steps)
ax.set_ylim(0, 760)
ax.set_ylabel("Confirmed bookings")
ax.set_title("580 + 116 − 66 + 60 = 690")
for i, v in enumerate(heights):
    upper = bottoms[i] + max(v, 0)
    ax.text(
        i, upper + 10,
        f"{v:+d}" if i in (1, 2, 3) else str(v),
        ha="center"
    )
fig.text(
    0.02, 0.01,
    "Phân rã số học volume→mix→within; không phải causal impact.",
    fontsize=8
)
fig.tight_layout(rect=(0, 0.07, 1, 1))
plt.show()
```

**Quan trọng:** Các bước trong waterfall là **giá trị tính theo quy ước counterfactual arithmetic**, không phải số booking thực quan sát được ở từng tình huống. Trục là **bookings**, khác với phân rã **điểm phần trăm** của CVR.

## 24. SQL PostgreSQL-style: làm bảng chứng cứ có thể tái tạo

Đây là SQL **minh họa trên CTE VALUES**, không chỉ định bảng nội bộ nào. Mỗi `(week_id,channel)` có đúng một row và tất cả số liệu đã được giả định hoàn chỉnh.

```sql
WITH source(week_id,channel,sessions,bookings) AS (
  VALUES
    ('W1','Organic',6000::numeric,420::numeric),
    ('W1','Paid',4000::numeric,160::numeric),
    ('W2','Organic',5000::numeric,375::numeric),
    ('W2','Paid',7000::numeric,315::numeric)
),
weekly AS (
  SELECT
    week_id,
    SUM(sessions) AS sessions,
    SUM(bookings) AS bookings,
    SUM(bookings)/NULLIF(SUM(sessions),0) AS cvr
  FROM source GROUP BY week_id
),
per_channel AS (
  SELECT
    a.channel,
    a.sessions/w1.sessions AS weight1,
    b.sessions/w2.sessions AS weight2,
    a.bookings/a.sessions AS rate1,
    b.bookings/b.sessions AS rate2
  FROM source AS a
  JOIN source AS b ON a.channel=b.channel
                  AND b.week_id='W2'
  JOIN weekly AS w1 ON w1.week_id='W1'
  JOIN weekly AS w2 ON w2.week_id='W2'
  WHERE a.week_id='W1'
),
effects AS (
  SELECT
    SUM((weight2-weight1)*rate1) AS mix,
    SUM(weight2*(rate2-rate1)) AS within
  FROM per_channel
)
SELECT
  w1.sessions AS sessions_w1,
  w2.sessions AS sessions_w2,
  w1.bookings AS bookings_w1,
  w2.bookings AS bookings_w2,
  w2.bookings-w1.bookings AS delta_bookings,
  100*(w2.bookings-w1.bookings)/w1.bookings
    AS booking_growth_pct,
  100*w1.cvr AS cvr_w1_pct,
  100*w2.cvr AS cvr_w2_pct,
  100*(w2.cvr-w1.cvr) AS cvr_delta_pp,
  100*e.mix AS mix_effect_pp,
  100*e.within AS within_effect_pp
FROM weekly AS w1
CROSS JOIN weekly AS w2
CROSS JOIN effects AS e
WHERE w1.week_id='W1' AND w2.week_id='W2';
```

Kỳ vọng theo **phép tính từ VALUES**: sessions **10.000/12.000**, bookings **580/690**, booking delta **110** và tăng **≈18,97%**; CVR **5,80%/5,75%**; thay đổi **−0,05 pp**, mix **−0,55 pp**, within **+0,50 pp**. Chưa chạy query trong bài viết này.

### 24.1. Những điều phải kiểm trong dữ liệu thật trước khi viết headline

- Booking confirmed có **lifecycle đúng**, dedup theo booking ID và không join fanout?
- Sessions đủ điều kiện, timezone, bot/test/consent và quy tắc sessionization?
- Gán Organic/Paid có **exhaustive, mutually exclusive** và cùng version qua hai kỳ?
- Có event trễ, missing partitions, backfill hoặc snapshot chưa final?
- Mẫu số CVR có tương thích numerator qua ngày và attribution window?
- Chỉ số kinh doanh cần quyết định là booking, margin, CPA hay incremental profit?
- Nếu suy causal, có randomization/đối chứng và thiết kế ước lượng phù hợp không?

Nếu data contract khác tình huống tổng hợp, cần **sửa định nghĩa và phép tính trước**, không sửa câu chuyện bằng lựa chọn chart.

## 25. Base R: kiểm lại bằng phép toán độc lập với Python

Sử dụng **base R** để kiểm riêng tổng booking, CVR, tỷ trọng kênh và phân rã. Tập R chỉ là **bốn hàng tổng hợp tương tự bảng ở mục 4**, không phải dữ liệu quan sát thêm. Người học có thể dùng mã kiểm tra chéo sau khi chạy Python hoặc SQL.

```r
d <- data.frame(
  week=c("W1","W1","W2","W2"),
  channel=c("Organic","Paid","Organic","Paid"),
  sessions=c(6000,4000,5000,7000),
  bookings=c(420,160,375,315),
  stringsAsFactors=FALSE
)
d$cvr <- d$bookings/d$sessions

w1 <- d[d$week=="W1",]
w2 <- d[d$week=="W2",]
w1 <- w1[order(w1$channel),]
w2 <- w2[order(w2$channel),]
stopifnot(identical(w1$channel,w2$channel))

s1 <- sum(w1$sessions)
s2 <- sum(w2$sessions)
b1 <- sum(w1$bookings)
b2 <- sum(w2$bookings)
r1 <- b1/s1
r2 <- b2/s2

stopifnot(
  s1==10000, s2==12000,
  b1==580, b2==690,
  isTRUE(all.equal(r1,0.058)),
  isTRUE(all.equal(r2,0.0575))
)

weight1 <- w1$sessions/s1
weight2 <- w2$sessions/s2
old_rate <- w1$cvr
new_rate <- w2$cvr

mix_intermediate <- sum(weight2*old_rate)
mix_pp <- 100*(mix_intermediate-r1)
within_pp <- 100*sum(weight2*(new_rate-old_rate))
total_pp <- 100*(r2-r1)

stopifnot(
  isTRUE(all.equal(mix_intermediate,0.0525)),
  isTRUE(all.equal(mix_pp,-0.55)),
  isTRUE(all.equal(within_pp,0.50)),
  isTRUE(all.equal(total_pp,-0.05)),
  isTRUE(all.equal(mix_pp+within_pp,total_pp))
)

booking_steps <- c(
  baseline=b1,
  volume_only=s2*r1,
  new_mix_old_rates=sum(w2$sessions*old_rate),
  final=b2
)
stopifnot(
  isTRUE(all.equal(
    unname(booking_steps),c(580,696,630,690)
  ))
)

print(list(
  booking_change=b2-b1,
  booking_growth_pct=100*(b2/b1-1),
  paid_share1=w1$sessions[w1$channel=="Paid"]/s1,
  paid_share2=w2$sessions[w2$channel=="Paid"]/s2,
  cvr_change_pp=total_pp,
  mix_effect_pp=mix_pp,
  within_effect_pp=within_pp,
  booking_steps=booking_steps
))
```

**Giới hạn cần ghi rõ:** Kết quả tính theo **sessions**, không theo users. Dữ liệu không có giao dịch từng người hoặc biến ngẫu nhiên hóa; R xác nhận **công thức và dữ kiện** chứ không xác nhận chất lượng đo trên hệ thống thật hay causal lift.

## 26. Quy trình biên tập “message-first” có thể lặp lại

Một nhóm có thể dùng **7 lượt kiểm** trước khi cho phép tiêu đề lên dashboard:

1. **Brief:** Ghi người đọc, quyết định và hạn cần thông tin. Ví dụ Operations hỏi **khối lượng booking**; Growth hỏi **CVR và cơ cấu traffic**.
2. **Evidence audit:** Xác nhận nguồn, grain, kỳ, timezone, numerator/denominator, trạng thái đối soát và mẫu số.
3. **Finding:** Viết các số đo thô, không tính nhân quả: booking `580→690`, CVR tổng `5,80→5,75%`, từng kênh `+0,5 pp`.
4. **Claim:** Soạn **một câu** cho câu hỏi chính, gắn độ lớn, mốc thời gian và giới hạn.
5. **Counterevidence:** Tự kiểm xem có **nhóm/kỳ/metric ngược hướng** hoặc thiếu dữ liệu khiến câu sai.
6. **Visual proof:** Chọn bảng/cột/slope/waterfall dựa trên phép so sánh cần chứng minh; thêm caption và nguồn.
7. **Reader test:** Đưa cho người chưa tham gia phân tích; hỏi họ hiểu câu gì, sẽ quyết định gì và có hiểu sai mức chắc chắn không.

**Thứ tự bắt buộc:** Thông điệp chính được chốt từ bằng chứng **trước** khi chọn dạng biểu đồ.

### 26.1. Ma trận “claim–evidence–action” trên ví dụ hai tuần

| Claim cần công bố | Evidence phải đủ | Action/next check hợp lý | Guardrail |
|---|---|---|---|
| “Booking tăng +110 (+19%).” | Ledger/booking table, dedup, weekly counts | Kiểm tải ngày/giờ và capacity | Không kết luận cần tăng 19% nhân sự |
| “CVR gộp giảm 0,05 pp.” | Bookings/sessions cùng definition/time | So trong kênh và mix trước khi nói UX xuống | Không gọi là giảm “mạnh” |
| “Hai CVR kênh tăng +0,5 pp.” | Organic/Paid theo cùng metric | Kiểm funnel và data quality sâu hơn | Không nói tác động UX đã được chứng minh |
| “Mix-first −0,55 pp, within +0,50 pp.” | Bảng 4 hàng + công thức quy ước | Kiểm mix, chất lượng traffic, ROI | Không biến thành nhân quả |
| “Paid share 40→58,33%.” | Paid/total sessions mỗi kỳ | Kiểm channel spend và incrementality | Không gọi paid ROI tốt nếu không có spend |

### 26.2. Mẫu phản biện khi lãnh đạo yêu cầu kết luận quá nhanh

**Yêu cầu:** “Tổng CVR giảm, viết rằng trải nghiệm sản phẩm xuống cấp.”

**Phản hồi dựa trên dữ liệu:** “Hai tuần này CVR gộp giảm 0,05 pp, nhưng cả Organic và Paid tăng 0,5 pp. Phân rã cho thấy cơ cấu traffic chuyển về Paid chiếm phần âm trên chỉ số gộp. Chưa đủ cơ sở nói UX xuống cấp; nên kiểm funnel theo thiết bị, phiên bản và các chỉ số lỗi.”

**Yêu cầu:** “Booking tăng 19%, đề xuất tăng ngân sách Paid tương ứng.”

**Phản hồi dựa trên dữ liệu:** “Booking toàn hệ thống tăng 110 nhưng chưa có dữ liệu chi phí và phần tăng thêm do Paid. Có thể trình bày sự thay đổi traffic mix và đề xuất kiểm ROI/incrementality trước khi chốt ngân sách.”

**Quy tắc:** Không đối đầu bằng cách “từ chối kể chuyện”. Hãy đưa ra **câu đúng, mức chắc chắn đúng và việc kiểm chứng tiếp theo có chủ sở hữu**, đúng với nhu cầu quyết định.

## 27. Mẫu một trang thông điệp dành cho người ra quyết định

Một báo cáo tốt không nhất thiết cần nhiều hình. Ví dụ khung một trang sau phù hợp **nhóm Growth**, khác khung Operations ở mục 14:

### 27.1. Headline một câu

**“Booking tăng 19% nhưng CVR gộp giảm 0,05 pp; cơ cấu sessions chuyển về Paid che mức cải thiện 0,5 pp của mỗi kênh.”**

### 27.2. Ba bằng chứng

| Bằng chứng | Giá trị | Nơi kiểm |
|---|---|---|
| **Quy mô** | 580→690 booking, **+110 (+18,97%)**; sessions 10.000→12.000, **+20%** | Bảng 4 hàng và tổng tuần |
| **Hiệu suất trong nhóm** | Organic **7→7,5%** và Paid **4→4,5%**, mỗi kênh **+0,5 pp** | Đối chiếu CVR theo channel |
| **Cơ cấu** | Paid share **40→58,33%**; phân rã **−0,55 pp mix +0,50 pp within = −0,05 pp** | Cách tính mix-first mục 7 |

### 27.3. Việc đề nghị làm tiếp, không suy diễn quá mức

**Kiểm trước khi đổi ngân sách:** Thu thập chi phí Paid, contribution margin, kết quả cohort và bằng chứng incremental lift phù hợp; kiểm event tracking/attribution cùng version. Nếu mục tiêu là vận hành, yêu cầu thêm phân phối booking theo giờ và SLA trước khi thay staffing.

### 27.4. Những điều một trang này không nói

- Không kết luận spend Paid hiệu quả hay kém hiệu quả.
- Không tuyên bố chênh CVR −0,05 pp **có ý nghĩa thống kê**.
- Không nói +110 booking do chiến dịch hay UX.
- Không mô tả hai tuần thành **xu hướng dài hạn**.
- Không ngoại suy tỷ lệ **sessions** thành tỷ lệ **khách hàng**.
- Không dự báo **tuần tới** khi chưa có mô hình và chuỗi lịch sử.

### 27.5. Caption và nguồn

“Ví dụ tổng hợp, hai tuần 02–08 và 09–15/11/2026, Asia/Ho_Chi_Minh. Một booking confirmed được quy thuộc một session đủ điều kiện và một kênh theo giả định bài. Tỷ lệ tính bằng bookings/sessions, phân rã mix-first; không phải ước lượng nhân quả. Tập dữ liệu giả định đã final/dedup.”

**Một trang tốt giữ người đọc ở cùng một định nghĩa chỉ số.** Nếu người xem muốn biết thêm về channel cost hoặc uncertainty, cung cấp phụ lục riêng thay vì nhét số chưa kiểm vào headline.

## 28. Checklist nghiệm thu thông điệp chính trước khi chọn biểu đồ

### 28.1. Câu hỏi và quyết định

1. **Người đọc:** Có xác định ai phải đưa ra quyết định hoặc thay đổi cách hiểu?
2. **Câu hỏi:** Đã đổi yêu cầu “làm chart” thành câu hỏi kinh doanh cụ thể?
3. **Đơn vị:** Booking, sessions, users, doanh thu, margin hay tỷ lệ?
4. **Hành động:** Một kết quả khác đi có thể dẫn tới hành động nào khác?
5. **Headline:** Có câu **khẳng định cụ thể** thay vì tên báo cáo hoặc dashboard?
6. **Kỳ/mốc:** Có ngày, timezone, baseline và cùng mùa/khoảng so sánh?
7. **Độ lớn:** Có số tuyệt đối **và** tương đối/điểm phần trăm khi cần?
8. **Thứ tự:** Thông điệp được chốt từ dữ liệu **trước** khi chốt dạng chart?

### 28.2. Hợp đồng metric và số học

9. **Numerator/denominator:** Booking/session đúng tên, không đổi thành users?
10. **Grain:** Có biết một hàng là gì; join có làm nhân sessions/bookings không?
11. **Eligibility:** Trừ bot/test, xác định confirmed, quy thuộc kênh, attribution?
12. **Time window:** Sự kiện đã đủ mature, received lag/backfill được xử lý?
13. **Uniqueness:** Khóa booking/session/channel theo đúng phiên bản định nghĩa?
14. **Weighted average:** Tính total rate bằng tổng numerator/tổng denominator, không lấy trung bình rates không trọng số?
15. **Unit:** Tỷ lệ %, **điểm phần trăm**, count và thay đổi tương đối có bị nhầm?
16. **Arithmetic:** Mọi số headline tái tạo được bằng code/SQL hoặc phép tính?
17. **Mix:** Có kiểm shift trong cấu trúc nhóm làm tổng và từng nhóm đi ngược?
18. **Decomposition:** Có nói thứ tự và công thức; không đặt phần số học thành causal effect?

### 28.3. Cấp độ suy luận và minh bạch

19. **Level of claim:** Câu là mô tả, phân rã, giả thuyết, dự báo hay nhân quả?
20. **Causal evidence:** Có thí nghiệm/đối chứng phù hợp trước khi dùng “do”, “gây”, “nhờ”?
21. **Uncertainty:** Có yêu cầu CI/sai số không; giả định independence/horizon có phù hợp?
22. **Contrast:** Có kiểm số **trái hướng** với headline (ví dụ total vs channel CVR)?
23. **Representativeness:** Có từ session share suy ra customer share sai không?
24. **Unknowns:** Không bịa spend, CAC, NPS, retention hoặc hiệu quả nhân sự khi thiếu cột?
25. **Risk:** Có chỉ số guardrail/nhóm nhỏ quan trọng bị che bởi average?
26. **Source:** Có ngày chốt, nguồn, version, phép loại trừ và hạn dữ liệu?

### 28.4. Thiết kế hình, ngôn từ và hành động

27. **Visual match:** Biểu đồ có thể trả lời đúng một quan hệ cần chứng minh?
28. **Axis and scale:** Bar có zero baseline; %/pp gắn nhãn, không crop để phóng đại?
29. **Accessibility:** Màu có đủ tương phản, có nhãn chữ, caption và alt-text khi cần?
30. **Decision path:** Người đọc biết việc làm/việc kiểm tiếp theo, chủ sở hữu và điều kiện để chốt?

**Chốt checklist:** Nếu 30 điều đều “có”, vẫn cần hỏi **“Một người đọc vô tư có thể hiểu thông điệp này theo cách sai nào?”**. Ví dụ câu “CVR tăng” trên kênh nhưng tổng giảm là điểm cần chủ động giải thích, không phải điều phải giấu vì làm câu chuyện kém đẹp.

## 29. Bài tập thực hành

**Quy ước:** Trừ khi nêu rõ **“ví dụ độc lập”**, mọi câu sử dụng bộ **4 hàng Organic/Paid × hai tuần** tại mục 4. Hai tuần theo 02–08/11 và 09–15/11/2026; dữ liệu là tổng hợp giả định đã chốt, **không có spend, margin hay A/B assignment**. Các số phần trăm dùng dấu phẩy theo cách viết tiếng Việt. Khi tính thay đổi tỷ lệ, phân biệt **phần trăm tương đối** và **điểm phần trăm (pp)**.

**Bài 1 — Đúng câu hỏi.** Vì sao yêu cầu “Làm dashboard kênh” chưa đủ để chọn biểu đồ? Nêu hai câu hỏi ra quyết định khác nhau.

**Bài 2 — Chủ đề hay thông điệp?** “Hiệu quả Organic/Paid” là chủ đề hay phát hiện? Hãy viết một câu phát hiện có số.

**Bài 3 — Tính tổng tuần 1.** Từ hai hàng tuần 1, tính tổng sessions và bookings.

**Bài 4 — Tính tổng tuần 2.** Từ hai hàng tuần 2, tính tổng sessions và bookings.

**Bài 5 — Chênh booking.** Tính thay đổi tuyệt đối và phần trăm tương đối của bookings tuần 1→2.

**Bài 6 — Chênh sessions.** Tính thay đổi tuyệt đối và phần trăm tương đối của sessions.

**Bài 7 — CVR gộp.** Tính CVR hai tuần bằng tổng bookings/tổng sessions và thay đổi theo **điểm phần trăm**.

**Bài 8 — Tăng trưởng tương đối của CVR.** CVR gộp tuần 2 thay đổi bao nhiêu **% tương đối**, khác gì −0,05 pp?

**Bài 9 — CVR Organic.** Tính hai CVR và mức thay đổi **pp** của Organic.

**Bài 10 — CVR Paid.** Tính hai CVR và mức thay đổi **pp** của Paid.

**Bài 11 — Số booking mỗi kênh.** Organic tăng hay giảm bao nhiêu booking? Paid tăng hay giảm bao nhiêu?

**Bài 12 — Session share.** Tính tỷ trọng Paid trong tổng sessions hai tuần và chênh **pp**.

**Bài 13 — Trung bình sai.** Vì sao `(7\%+4\%)/2=5,5\%` không phải CVR tổng tuần 1?

**Bài 14 — Nghịch hướng.** Giải thích vì sao cả hai CVR kênh tăng nhưng CVR tổng giảm.

**Bài 15 — Mốc mix-first.** Giữ CVR từng kênh của tuần 1 nhưng dùng cơ cấu sessions tuần 2: tính CVR gộp trung gian.

**Bài 16 — Mix effect.** Từ kết quả bài 15 và CVR gộp tuần 1, tính mix effect theo **pp**.

**Bài 17 — Within-rate effect.** Tính thay đổi do tỷ lệ từng kênh với trọng số sessions tuần 2 và kiểm tổng.

**Bài 18 — Volume-only booking.** Nếu tăng sessions từ 10.000 lên 12.000 nhưng giữ CVR gộp tuần 1, số booking phản thực là bao nhiêu?

**Bài 19 — Mix-adjusted booking.** Với sessions tuần 2 ở Organic/Paid và CVR kênh tuần 1, tính booking phản thực thứ hai.

**Bài 20 — Phân rã count.** Chỉ ra ba thay đổi `+116,-66,+60` và kiểm chúng cộng đúng +110.

**Bài 21 — Headline sai causal.** Phê bình câu “Paid đã tạo thêm 110 booking nhờ chiến dịch tốt hơn” bằng các dữ liệu đang có và thông tin còn thiếu.

**Bài 22 — Thông điệp cho Operations.** Viết headline một câu có số và việc kiểm trước khi quyết tăng nhân sự.

**Bài 23 — Thông điệp cho Growth.** Viết headline một câu nêu cả thay đổi CVR gộp và trong kênh, không kết luận ROI.

**Bài 24 — Chart capacity.** Chọn chart đầu tiên để chứng minh booking 580→690; trục y nên bắt đầu đâu? Vì sao?

**Bài 25 — Chart conversion.** Nếu mục tiêu so thay đổi CVR trong từng kênh, chọn chart nào và cần chú thích số gộp nào?

**Bài 26 — Chart mix.** Nếu headline là “mix −0,55 pp; within +0,50 pp”, chọn cách thể hiện nào? Vì sao stacked 100% không đúng cho hiệu ứng có dấu?

**Bài 27 — Thiếu dữ liệu.** Có thể kết luận Paid ROI tăng hoặc booking tăng có ý nghĩa thống kê không? Cần thêm loại dữ liệu nào?

**Bài 28 — Từ ngữ chính xác.** Chuyển “Organic giảm mạnh” thành câu cụ thể dùng đồng thời sessions và CVR Organic.

**Bài 29 — Quy trình biên tập.** Xếp theo thứ tự hợp lý các bước: chọn chart, kiểm data contract, xác định quyết định, viết headline có bằng chứng, review phản chứng.

**Bài 30 — Một trang ra quyết định.** Viết 6–8 câu cho nhóm Growth, nêu headline, ba số kiểm chứng, một giới hạn và việc kiểm tiếp theo.

## 30. Đáp án và tự đối chiếu

1. Dashboard chỉ là **hình thức đầu ra**, chưa biết ai ra quyết định và thước đo. Operations cần **booking/capacity**; Growth cần **CVR/mix/chi phí**; sản phẩm cần **funnel/UX**.
2. “Hiệu quả Organic/Paid” là **chủ đề**. Phát hiện có số: “Booking tăng 580→690 (+110), nhưng CVR gộp 5,80→5,75% giữa hai tuần.”
3. Tuần 1: sessions `6000+4000=\boxed{10000}`; bookings `420+160=\boxed{580}`.
4. Tuần 2: sessions `5000+7000=\boxed{12000}`; bookings `375+315=\boxed{690}`.
5. Chênh booking `690-580=\boxed{+110}`; tăng tương đối `110/580×100\%\approx\boxed{+18,97\%}` (có thể nói +19% sau làm tròn).
6. Sessions `12000-10000=\boxed{+2000}`, tăng `2000/10000=\boxed{20\%}`.
7. CVR tuần 1 `580/10000=5,80\%`; tuần 2 `690/12000=5,75\%`; thay đổi `5,75-5,80=\boxed{-0,05\ pp}`.
8. Thay đổi **tương đối** `(5,75-5,80)/5,80×100\%\approx\boxed{-0,8621\%}`, không phải “−0,05% tương đối”. **pp** là hiệu của hai tỷ lệ ghi theo %.
9. Organic `420/6000=7,00\%`, `375/5000=7,50\%`; **+0,50 pp**.
10. Paid `160/4000=4,00\%`, `315/7000=4,50\%`; **+0,50 pp**.
11. Organic `375-420=\boxed{-45}` bookings; Paid `315-160=\boxed{+155}` bookings; tổng `-45+155=+110`.
12. Paid share tuần 1 `4000/10000=40\%`; tuần 2 `7000/12000=58,333\ldots\%`; tăng **≈18,33 pp**.
13. Hai kênh có mẫu số 6.000 và 4.000, nên phải trọng số theo sessions: `(420+160)/(6000+4000)=580/10000=5,80\%`. Trung bình không trọng số **5,5%** là sai.
14. Paid có CVR **thấp hơn Organic** ở cả hai tuần, trong khi share sessions Paid tăng 40→58,33%. Trọng số dịch về kênh thấp kéo CVR gộp giảm nhẹ, dù CVR từng kênh tăng.
15. Giữ rate Organic 7% và Paid 4% với sessions tuần 2: `(5000×0,07+7000×0,04)/12000=(350+280)/12000=\boxed{5,25\%}`.
16. Mix effect `5,25-5,80=\boxed{-0,55\ pp}` theo thứ tự **mix-first**.
17. Within effect `(5000/12000)(0,5\ pp)+(7000/12000)(0,5\ pp)=\boxed{+0,50\ pp}`. Tổng `-0,55+0,50=\boxed{-0,05\ pp}`.
18. Số booking giả định khi chỉ đổi volume: `12000×0,058=\boxed{696}`, tức **+116** so 580.
19. Sau đổi mix với old channel rates: `5000×0,07+7000×0,04=350+280=\boxed{630}`.
20. `580→696=+116` do volume; `696→630=-66` do mix; `630→690=+60` do within-rates. Tổng `+116-66+60=\boxed{+110}`. Đây là **phân rã số học**, không phải quan sát nhân quả.
21. Không có **ad spend, attribution/holdout, marginal profit và counterfactual**; `+110` là **tổng booking**, không có bằng chứng Paid gây ra chúng. Viết “Paid sessions tăng 75% và booked sessions tăng, cần kiểm incremental performance”.
22. Ví dụ: “Booking tăng **110 (+19%)** giữa hai tuần; cần kiểm giờ cao điểm, backlog và SLA trước khi tăng ca trực.” Không chốt tăng 19% nhân sự.
23. Ví dụ: “CVR Organic/Paid đều tăng **0,5 pp**, nhưng CVR gộp giảm **0,05 pp** trong tuần tỷ trọng Paid tăng từ **40 lên 58,33%**; chưa có bằng chứng ROI để đổi ngân sách.”
24. **Hai cột cùng trục bắt đầu 0** hoặc một slope chart minh bạch; cột phải có zero baseline vì độ dài mã hóa mức tuyệt đối, không zoom 575–700 để phóng đại.
25. **Dumbbell/slope** theo kênh cùng trục % và nhãn 7→7,5; 4→4,5. Ghi thêm CVR gộp **5,80→5,75%**, giúp tránh diễn giải “tất cả cùng tăng”.
26. **Waterfall** hoặc bảng chênh có dấu, nêu quy tắc mix-first. **100%-stacked bar** mô tả phần của tổng không âm và sum=100%, không phù hợp hai đóng góp **−0,55 và +0,50 pp**.
27. **Không**. Để đánh giá Paid ROI cần spend, margin, attribution và incremental lift/đối chứng. Để nói “significant” cần đơn vị, dữ liệu raw/cluster, giả định và uncertainty estimate phù hợp, không chỉ hai tỷ lệ gộp.
28. “Organic **sessions giảm từ 6.000 xuống 5.000 (−16,67%)**, nhưng Organic **CVR tăng từ 7,0 lên 7,5% (+0,5 pp)**.” Câu “Organic giảm” trộn các metric.
29. **Xác định quyết định → kiểm data contract → phân tích và review phản chứng → viết headline có bằng chứng → chọn chart**. Sau đó annotate và reader test; không chọn chart rồi tìm số ủng hộ.
30. Báo cáo tốt nêu tuần 02–08/11 vs 09–15/11/2026, booking **580→690 (+110/+18,97%)**, sessions **10.000→12.000 (+20%)**, CVR gộp **5,80→5,75% (−0,05 pp)**. Nó nêu Organic/Paid **+0,5 pp**, tỷ trọng Paid **40→58,33%**, phân rã mix-first **−0,55/+0,50 pp**. Việc tiếp theo: kiểm spend, margin/incremental lift và tracking trước đổi ngân sách; không tuyên bố Paid gây ra +110 booking.

## 31. Ghi nhớ

- **Nội dung trước hình thức:** Xác định người đọc, quyết định và chỉ số; **kiểm dữ liệu trước khi chốt thông điệp; chốt thông điệp trước khi chọn biểu đồ**.
- **Topic không phải message:** “Hiệu quả kênh” là chủ đề, còn “Booking tăng 110 (+19%) giữa hai tuần” là một phát hiện có thể kiểm bằng dữ liệu.
- Một headline tốt cần **chủ ngữ, thước đo, hướng, độ lớn, mốc thời gian, mẫu số và cấp độ suy luận**; nên có hành động/việc kiểm tiếp theo phù hợp người đọc.
- Bộ ví dụ giả định có booking **580→690 (+110; +18,97%)**, sessions **10.000→12.000 (+20%)**, CVR tổng **5,80→5,75% (−0,05 pp)**.
- **Organic CVR 7→7,5%** và **Paid 4→4,5%**, đều **+0,5 pp**, nhưng tỷ trọng sessions Paid tăng **40→58,33%**; đây là hiệu ứng **trung bình có trọng số**, không mâu thuẫn.
- Theo quy tắc **mix-first**, cơ cấu đóng góp **−0,55 pp**, within-rate đóng góp **+0,50 pp**. Phân rã booking theo volume→mix→within là **580+116−66+60=690**. Cả hai là **số học theo quy ước**, không ước lượng tác động nhân quả.
- Chọn biểu đồ theo **quan hệ cần chứng minh**: cột so mức, dumbbell so kênh, waterfall cho phân rã, line cho chuỗi nhiều kỳ; bảng có thể tốt hơn chart khi ít số.
- **Không trộn** booking, sessions, users, conversion rate, margin hay ROI. Phân biệt **% tương đối** với **điểm phần trăm** và thống nhất timezone, attribution, baseline.
- Không đặt headline causal/predictive hoặc “statistically significant” nếu chưa có **thiết kế, mẫu, giả định, uncertainty và bằng chứng** thích hợp.
- Chủ động tìm **số trái chiều, nhóm nhỏ rủi ro cao, missingness và cách đọc sai**; thêm chú thích nguồn, giới hạn và phép kiểm.
- Giá trị của một câu chuyện dữ liệu là giúp người có quyền **ra quyết định tốt hơn hoặc biết phải kiểm gì tiếp**, không chỉ khiến biểu đồ nhìn thuyết phục.





