# Tính retention theo ngày, tuần hoặc tháng

Một báo cáo sản phẩm cho biết “**D1 retention 50%**”, “**D7 retention 58,33%**” và “**W1 retention 83,33%**”. Có phải chỉ số giữ chân tự tăng từ ngày 1 tới ngày 7, hoặc báo cáo tuần mâu thuẫn với báo cáo ngày? **Không nhất thiết**. D1 là hoạt động trong **một ngày cụ thể** sau đăng ký; D7 đo **đúng ngày thứ bảy**; còn W1 có thể đo **bất kỳ hoạt động nào trong cả tuần lịch tiếp theo**. Các chỉ số có cửa sổ và tập khách đủ điều kiện khác nhau.

Một lỗi khác khó nhận ra hơn: khi vừa ra mắt tính năng, các khách đăng ký tuần gần nhất **chưa có đủ bảy ngày** để được đánh giá D7. Nếu vẫn đưa họ vào mẫu số và coi không có event là không quay lại, chỉ số retention sẽ **thấp giả tạo**. Với retention theo tháng, tình huống tương tự xảy ra khi **tháng kế tiếp còn chưa kết thúc**.

Bài này thuộc chương **Cohort và giữ chân** trong module **DATA_ANALYTICS**, nơi câu hỏi kinh doanh được chuyển thành kế hoạch phân tích, khám phá dữ liệu bằng Python/R, đánh giá bằng chứng và đưa ra khuyến nghị có căn cứ. Trọng tâm là đo **retention theo ngày (Dk), tuần lịch (Wk) và tháng lịch (Mk)** với cohort được chốt rõ, đúng đơn vị người dùng, đúng sự kiện hoạt động, xử lý cửa sổ chưa trưởng thành và bảng kết quả có thể đối soát.

**Mọi khách hàng, sự kiện và ngày tháng trong bài là dữ liệu giả định để học tập**, không phải báo cáo sản phẩm thực. Mã Python có các phép kiểm tra để người học tự chạy; ở lượt biên soạn này **không thực thi Python và không chạy vòng Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Viết đúng câu hỏi “người dùng có quay lại hay không” thành **retention estimand** và xác định population.
2. Phân biệt **cohort theo ngày, tuần, tháng** và ngày hoạt động (*activity day*).
3. Chốt một hoạt động đủ điều kiện (**qualified activity**) thay vì dùng mọi log, push notification hay heartbeat.
4. Chọn **một hàng/khách/ngày** khi tính retention theo người dùng, dù khách có nhiều event hoặc thiết bị.
5. Tính **D0, D1, D7** theo ngày lịch đã chọn và giải thích vì sao D7 có thể cao hơn D1.
6. Tính **W0, W1** theo tuần lịch có mốc bắt đầu cố định; phân biệt W1 với khoảng thời gian “bảy ngày đầu”.
7. Tính **M0, M1** theo tháng lịch, kể cả khi các tháng có 28/29/30/31 ngày.
8. Xử lý **cửa sổ chưa đủ trưởng thành (maturity)** bằng **NA/không công bố số final**, không tự gán 0%.
9. Phân biệt **exact-period retention**, **rolling/return-by-horizon**, **unbounded return/on-or-after** và **continuous retention**.
10. Kiểm tra **time zone, timestamp, event deduplication, identity mapping, lateness và backfill** trước khi kết luận.
11. Tính đúng **mẫu số từng cohort**, không lấy user hoạt động làm mẫu số thay cho số user đăng ký đủ điều kiện.
12. Tạo bảng **cohort × tuổi cohort** và heatmap có ô NA rõ ràng.
13. Hiểu vì sao thay đổi cơ cấu cohort, acquisition channel hoặc mùa vụ có thể làm retention gộp thay đổi.
14. Tính một khoảng bất định minh họa và phân biệt phân tích mô tả với tác động nhân quả trong A/B.
15. Xây checklist quality assurance và phiên bản hóa metric contract để các báo cáo tái lập được.
16. Viết kết luận kinh doanh nêu **đúng định nghĩa, cửa sổ, maturity, giới hạn và bước điều tra tiếp theo**.

## 2. Trước tiên phải chốt: giữ chân ai, giữ chân bằng hành vi nào?

### 2.1. Đơn vị của cohort

Trong bài, **một khách** được nhận diện bằng `user_id` đã xác thực, có đúng một thời điểm đủ điều kiện `signup_at_utc`. Cohort được định nghĩa từ **ngày đăng ký đầu tiên**, không từ ngày booking đầu tiên, vì câu hỏi đang là **khách có quay lại tương tác sau đăng ký hay không**.

- **Population:** mọi tài khoản đủ điều kiện có `signup_at_utc` trong các tuần minh họa.
- **Cohort date:** ngày lịch của `signup_at_utc` theo chuẩn **UTC**.
- **Cohort week:** tuần từ **thứ Hai 00:00 UTC** đến trước thứ Hai tuần sau.
- **Cohort month:** tháng lịch UTC, từ ngày 1 00:00 tới trước ngày 1 của tháng sau.
- **Activity event:** `search_results_viewed` hoặc `listing_viewed` hợp lệ; event được ghi khi người dùng thực sự xem nội dung.
- **Không tính là activity:** `push_delivered`, `background_sync`, retry network và các log thụ động.
- **Một khách chỉ đóng góp một cờ active 0/1 trong một ngày/tuần/tháng**, dù nhiều event.

Đây là **retention theo hoạt động quay lại** (*activity retention*), không phải **retention doanh thu, booking repeat rate** hoặc tỷ lệ khách còn trả phí. Nếu business cần giá trị thực như booking lần hai, phải chọn một event và time zero khác, rồi đặt tên chỉ số riêng.

### 2.2. Một account không nhất thiết là một người thật

Nếu cùng account dùng Web và App, event cần được nối qua `user_id` đáng tin và được phép sử dụng. Với anonymous users, chỉ được nối theo identity mapping deterministic và chính sách quyền riêng tư phù hợp; **không tự ghép thiết bị bằng IP/fingerprint** để tăng retention.

Nếu một khách có hai tài khoản, tính theo account sẽ khác tính theo người thật. Vì thế hãy gọi metric là **account/user-ID retention** theo contract, tránh khẳng định đã biết đầy đủ danh tính con người.

### 2.3. Công thức chung

Gọi \(C_c\) là tập user thuộc cohort \(c\), \(A_p\) là tập user có ít nhất một qualified activity trong khoảng thời gian \(p\).

Khi **toàn bộ cohort đã đủ thời gian quan sát** cho khoảng \(p\), retention là:

\[
\boxed{
R(c,p)=\frac{|C_c\cap A_p|}{|C_c|}.
}
\]

Nếu khoảng chưa khép lại ở data cutoff, **không điền tỷ lệ final** theo công thức này bằng cách đếm thiếu activity rồi chia toàn bộ cohort. Bài dùng **NA** cho ô chưa đủ maturity; một bảng phụ có thể báo con số **provisional/partial** nếu được gắn nhãn rõ.

## 3. Phân biệt D1, D7, W1 và M1 bằng thời gian thực

### 3.1. Ngày (Dk): đúng một ngày lịch

Một người đăng ký ngày `2026-09-07 00:00 UTC`. Định nghĩa:

- **D0:** ít nhất một qualified activity trong **ngày 07/09**.
- **D1:** ít nhất một qualified activity trong **ngày 08/09**.
- **D7:** ít nhất một qualified activity trong **ngày 14/09**.

Ở bài, `Dk` là **đúng ngày lịch thứ k kể từ ngày signup UTC**, không phải “bất kỳ lúc nào trong k ngày đầu”.

Với timestamp tổng quát:

\[
D_k(u)=
\mathbf{1}\{
\exists\,a:\;
\operatorname{date}_{UTC}(a)
=\operatorname{date}_{UTC}(signup_u)+k
\}.
\]

Trong D7, khách hoạt động ở **ngày 6 nhưng không ngày 7** không được coi retained D7. Khách **không hoạt động ở D1 nhưng quay lại D7** vẫn retained D7. Do đó:

\[
\boxed{R(D7)\text{ có thể lớn hơn }R(D1).}
\]

Điều này **không mâu thuẫn toán học** vì hai tập active theo ngày **không lồng nhau**. Chỉ các chỉ số tích lũy “đã có hoạt động **bất kỳ lúc nào đến ngày k**” mới có cấu trúc không giảm theo k, nếu định nghĩa và quan sát nhất quán.

### 3.2. Tuần (Wk): tuần lịch, không phải ngày thứ 7

Bài chọn tuần bắt đầu **thứ Hai**:

- Người đăng ký **thứ Hai 07/09/2026** có **W0** từ 07/09 đến hết 13/09 UTC.
- **W1** từ **14/09 00:00** đến trước **21/09 00:00 UTC**.
- **W2** từ 21/09 đến trước 28/09.

\[
W_k(u)
=\mathbf{1}\{\exists a:
a\in[\operatorname{startWeek}(signup_u)+7k,\;
\operatorname{startWeek}(signup_u)+7(k+1))\}.
\]

Nếu khách không hoạt động đúng D7 (thứ Hai 14/09), nhưng hoạt động D8 (thứ Ba 15/09), họ **không retained D7** nhưng **retained W1**.

**W1 ≠ D7**, và W1 cũng **khác** “hoạt động ít nhất một lần trong các ngày D1–D7”. Đó là hai khoảng bảy ngày **lệch nhau**:

| Khoảng | Với signup 07/09/2026 | Ngày tương đối được tính |
| --- | --- | --- |
| **D7** | Chỉ ngày 14/09 | D7 |
| **W1 theo tuần lịch** | 14/09–20/09 | D7–D13 |
| **Return during days 1–7** | 08/09–14/09 | D1–D7 |
| **D7 rolling/on-or-after** | Một hoạt động ở D7 hoặc muộn hơn theo horizon khác | Không phải W1 hoặc D7 exact |

Với signup giữa tuần, **W1 calendar** không nhất thiết bắt đầu đúng bảy ngày sau signup. Trong ví dụ mọi người đăng ký **thứ Hai 00:00 UTC** để dễ đối chiếu; dữ liệu thật phải dùng mốc thứ Hai của tuần signup chứ không chỉ cộng bảy ngày vào thời điểm signup.

### 3.3. Tháng (Mk): tháng lịch, không mặc định là 30 ngày

Với khách đăng ký tháng **09/2026**:

- **M0:** tháng **09/2026**.
- **M1:** tháng **10/2026**, từ 01/10 00:00 đến trước 01/11 00:00 UTC.
- **M2:** tháng **11/2026**.

Một khách đăng ký 07/09 và hoạt động 07/10 có M1; một khách đăng ký 14/09 và hoạt động 20/10 cũng có M1, dù số ngày kể từ signup **khác nhau**.

Tháng 9 có 30 ngày, tháng 10 có 31 ngày, tháng 2 có thể có 28/29 ngày. Vì vậy:

\[
\boxed{M1\text{ theo tháng lịch không đồng nghĩa D30}.}
\]

Nếu sản phẩm cần “retained trong khoảng 30–59 ngày sau signup”, hãy định nghĩa **rolling 30-day window** riêng, không đặt tên là M1 calendar.

## 4. Độ trưởng thành của cohort: tại sao ô trống không phải 0%

### 4.1. Cutoff của bộ dữ liệu

Bài dùng một snapshot được khóa tại:

\[
\boxed{t_{\mathrm{cutoff}}=\text{16/11/2026 00:00 UTC}.}
\]

Quy tắc: chỉ event với `event_at_utc < cutoff` xuất hiện trong snapshot; các khoảng có **điểm cuối ≤ cutoff** mới được coi là **fully matured**, giả sử nguồn event đã đầy đủ sau watermark.

### 4.2. Maturity theo một ngày Dk

Để chốt D7 theo ngày lịch UTC, phải quan sát trọn ngày thứ bảy. Với khách đăng ký 09/11 00:00:

- D7 diễn ra **16/11 00:00–17/11 00:00**.
- Snapshot khóa **16/11 00:00**, tức **vừa bắt đầu** ngày D7, chưa có đủ D7.
- Gán `retained_D7=False` rồi chia toàn bộ 16 người là **sai**.

Điều kiện đủ theo thời gian:

\[
\operatorname{signupDay}(u)+(k+1)\text{ ngày}
\le t_{\mathrm{cutoff}}.
\]

Ví dụ, hoàn tất D1 cần qua **hết ngày D1**, tức cutoff phải ≥ đầu ngày D2. Với tất cả user của ví dụ, D1 đã mature; D7 của cohort đăng ký 09/11 thì chưa.

### 4.3. Maturity theo W1 và M1

- **W1 final:** cutoff phải ≥ **đầu tuần W2** của cohort.
- **M1 final:** cutoff phải ≥ **đầu tháng M2** của cohort.

Trong snapshot 16/11:

| Cohort | D1 | D7 | W1 | M1 |
| --- | --- | --- | --- | --- |
| 07/09/2026 | **Đủ** | **Đủ** | **Đủ** | **Đủ** (tháng 10 đã hết) |
| 14/09/2026 | **Đủ** | **Đủ** | **Đủ** | **Đủ** (tháng 10 đã hết) |
| 05/10/2026 | **Đủ** | **Đủ** | **Đủ** | **Chưa đủ** (tháng 11 đang diễn ra) |
| 09/11/2026 | **Đủ** | **Chưa đủ** | **Chưa đủ** | **Chưa bắt đầu** (tháng 12) |

Nếu dùng lịch tuần địa phương hoặc cutoff theo thời gian báo cáo khác UTC, những ngày biên phải được chuyển và định nghĩa lại **trước khi tính cohort**.

### 4.4. Chưa trưởng thành khác “thực sự không hoạt động”

Trong một cohort đủ quan sát, nếu **không ai hoạt động ở D7**, retention final có thể là **0%**. Trong một cohort D7 chưa bắt đầu hoặc chưa kết thúc, phải hiển thị **NA / chưa đủ cửa sổ**, không phải 0%.

Điều này đặc biệt quan trọng với **heatmap retention**: màu tương ứng 0% phải khác ô bị mask vì chưa đủ dữ liệu.

## 5. Dữ liệu giả định: 16 user thuộc bốn cohort tuần

Mỗi cohort có **4 khách**, đăng ký vào **thứ Hai 00:00 UTC**. Bảng ghi các ngày có qualified activity tính từ ngày đăng ký:

- `D0` là ngày signup (cả 16 khách đều có ít nhất một activity thật ở D0).
- `D1`, `D2`, `D7`... là ngày lịch tương đối.
- Một khách có thể hoạt động nhiều lần trong một ngày, nhưng chỉ được đếm **một lần** cho retention ngày/tuần/tháng.

| User | Ngày signup | Kênh | Các ngày có qualified activity |
| --- | --- | --- | --- |
| **u01** | 07/09 | organic | D0, D1, D2, D7, D8, D30, D37 |
| **u02** | 07/09 | paid | D0, D1, D7, D35 |
| **u03** | 07/09 | organic | D0, D2, D8, D30 |
| **u04** | 07/09 | paid | D0, D7 |
| **u05** | 14/09 | organic | D0, D1, D7, D9, D30 |
| **u06** | 14/09 | paid | D0, D1, D2, D14 |
| **u07** | 14/09 | organic | D0, D8, D32 |
| **u08** | 14/09 | paid | D0, D7, D36 |
| **u09** | 05/10 | organic | D0, D1, D7, D8, D32 |
| **u10** | 05/10 | paid | D0, D1, D2 |
| **u11** | 05/10 | organic | D0, D8, D15, D34 |
| **u12** | 05/10 | paid | D0, D7, D32 |
| **u13** | 09/11 | organic | D0, D1, D2 |
| **u14** | 09/11 | paid | D0, D1 |
| **u15** | 09/11 | organic | D0, D2 |
| **u16** | 09/11 | paid | D0 |

**Tổng số user-day có hoạt động là 55**. Trong notebook, ta thêm một activity hợp lệ thứ hai của u01 vào cùng D1 (không tăng số user-day), một **retry** của event u01 D7 và một event `push_delivered` của u16 D1 để luyện lọc sự kiện. Khi đó có **58 bản ghi raw**, **57 event logic sau dedupe**, **56 qualified activity events**, nhưng vẫn **55 user-day active duy nhất**.

### 5.1. Cấu trúc cohort

| Cohort tuần (thứ Hai) | User | N cohort |
| --- | --- | ---: |
| **07/09/2026** | u01–u04 | **4** |
| **14/09/2026** | u05–u08 | **4** |
| **05/10/2026** | u09–u12 | **4** |
| **09/11/2026** | u13–u16 | **4** |
| **Tổng** | | **16** |

Theo tháng signup:

- **09/2026:** 8 user (hai cohort tuần 07/09 và 14/09).
- **10/2026:** 4 user.
- **11/2026:** 4 user.

**Không cộng 4 cohort tuần lại thành 4 cohort tháng.** Grain cohort tháng khác cohort tuần, dù cùng tập user.

## 6. Tính retention theo ngày D1 và D7 bằng tay

### 6.1. D1 ở bốn cohort

Trong mỗi cohort, hai user có activity D1:

| Cohort | N đủ D1 | Active D1 | D1 retention |
| --- | ---: | ---: | ---: |
| 07/09 | 4 | u01, u02 = **2** | **50,00%** |
| 14/09 | 4 | u05, u06 = **2** | **50,00%** |
| 05/10 | 4 | u09, u10 = **2** | **50,00%** |
| 09/11 | 4 | u13, u14 = **2** | **50,00%** |
| **Gộp cohort D1 đã mature** | **16** | **8** | **50,00%** |

\[
\boxed{R_{D1}=\frac{2+2+2+2}{4+4+4+4}
=\frac{8}{16}=50\%.}
\]

Đây là **weighted retention theo kích thước cohort**, không đơn thuần là trung bình các tỷ lệ của bốn cohort. Trong ví dụ mỗi cohort cùng n=4 nên hai cách cho cùng số; với cohort thật có kích thước khác nhau, cần phân biệt hai estimand.

### 6.2. D7 chỉ tính ba cohort đã mature

D7 active ở:

- Cohort 07/09: **u01, u02, u04** ⇒ 3/4 = **75%**.
- Cohort 14/09: **u05, u08** ⇒ 2/4 = **50%**.
- Cohort 05/10: **u09, u12** ⇒ 2/4 = **50%**.
- Cohort 09/11: **chưa đủ cửa sổ D7** ⇒ **NA**, không phải 0/4.

| Cohort | User D7 | Mẫu số được phép công bố D7 | D7 |
| --- | ---: | ---: | ---: |
| 07/09 | 3 | 4 | 75,00% |
| 14/09 | 2 | 4 | 50,00% |
| 05/10 | 2 | 4 | 50,00% |
| **09/11** | Chưa chốt | **Không đủ** | **NA** |
| **Gộp ba cohort đã mature** | **7** | **12** | **58,33%** |

\[
\boxed{
R_{D7,\mathrm{mature}}
=\frac{3+2+2}{4+4+4}
=\frac{7}{12}
\approx58{,}33\%.
}
\]

Nếu sai lầm dùng cả cohort mới trong mẫu số:

\[
\frac{7}{16}
=\boxed{43{,}75\%}
\]

thì 43,75% **không phải D7 final retention** của population được quan sát đầy đủ: bốn khách mới chưa có cơ hội hoàn tất cửa sổ D7.

### 6.3. Tại sao D7 gộp cao hơn D1?

D1=8/16=50% còn D7=7/12≈58,33%. Có hai yếu tố:

1. **Tập cohort trưởng thành khác nhau**: D1 dùng bốn cohort, D7 chỉ dùng ba.
2. **Exact-day activity không lồng nhau**: một khách có thể không hoạt động D1 nhưng hoạt động D7 (ví dụ u04, u08, u12).

**Không kết luận retention “đang cải thiện theo thời gian”** từ hai con số này. Muốn so sự thay đổi hành vi theo tuổi cohort, hãy nhìn **cùng các cohort đã mature cho cả D1 lẫn D7** và nhớ rằng hai ngày đo hai tập event khác nhau.

Với ba cohort cũ, D1 = 6/12=50%, còn D7 = 7/12≈58,33%; điều đó vẫn có thể xảy ra vì những khách quay lại D7 không nhất thiết quay lại D1.

## 7. Tính W1 theo tuần lịch

Tất cả user ví dụ đăng ký thứ Hai, nên W1 bắt đầu **7 ngày sau signup** và gồm D7–D13. Với dữ liệu thật, người đăng ký giữa tuần phải dùng **week start**, không cộng một tuần từ timestamp cá nhân rồi gọi là calendar W1.

| Cohort tuần | Ai active ở W1 (D7–D13) | N active W1 | W1 retention |
| --- | --- | ---: | ---: |
| 07/09 | u01 (D7/D8), u02 (D7), u03 (D8), u04 (D7) | **4/4** | **100,00%** |
| 14/09 | u05 (D7/D9), u07 (D8), u08 (D7) | **3/4** | **75,00%** |
| 05/10 | u09 (D7/D8), u11 (D8), u12 (D7) | **3/4** | **75,00%** |
| **09/11** | W1 bắt đầu đúng tại cutoff 16/11 | **NA** | **NA** |
| **Gộp W1 đã mature** | | **10/12** | **83,33%** |

\[
\boxed{
R_{W1,\mathrm{mature}}
=\frac{4+3+3}{4+4+4}
=\frac{10}{12}
=83{,}33\%.
}
\]

**Vì sao W1 83,33% cao hơn D7 58,33%?** W1 chấp nhận activity ở **bảy ngày khác nhau** trong tuần kế; D7 chỉ chấp nhận activity **một ngày duy nhất**.

### 7.1. W1 khác “quay lại ít nhất một lần từ D1 tới D7”

Với **ba cohort đã mature D7**, hoạt động trong **[D1,D7]** cũng xảy ra ở 10/12 user trong ví dụ, nhưng **không cùng người**:

- u06 có activity D1/D2, **thuộc [D1,D7]**, nhưng **không thuộc W1** vì D14 nằm ở W2.
- u07 hoạt động D8, **thuộc W1**, nhưng không thuộc **[D1,D7]**.
- u10 có D1/D2, thuộc [D1,D7] nhưng không W1.
- u11 có D8, thuộc W1 nhưng không [D1,D7].

Vì vậy **cùng 83,33% không chứng minh hai định nghĩa tương đương**. Khi phân tích người dùng cụ thể, cohort mix và hướng sản phẩm, tập người có thể khác hoàn toàn dù tổng bằng nhau.

### 7.2. W1 không phải “tuần của phiên đầu tiên”

Một user có thể tạo account ngày thứ Sáu và vào W1 calendar chỉ sau hai ngày. Một định nghĩa rolling “ngày 7 đến trước ngày 14 kể từ signup” sẽ khác. Cần thống nhất mục đích:

- **Calendar W1:** so cohort trên cùng lịch tuần, thuận tiện báo cáo vận hành.
- **Rolling days 7–13:** so các khách ở cùng tuổi từ signup, thuận tiện lifecycle.

Không trộn hai loại mà vẫn dùng tên đơn giản `W1_retention`.

## 8. Tính M1 theo tháng lịch và xử lý tháng chưa khép lại

### 8.1. Cohort tháng 09/2026 — đã mature M1

Tám user u01–u08 đăng ký **tháng 9**, nên M1 là **tháng 10/2026**. Người có qualified activity trong tháng 10:

- u01: D30, D37 tính từ 07/09 → tháng 10.
- u02: D35 tính từ 07/09 → tháng 10.
- u03: D30 tính từ 07/09 → tháng 10.
- u05: D30 tính từ 14/09 → tháng 10.
- u07: D32 tính từ 14/09 → tháng 10.
- u08: D36 tính từ 14/09 → tháng 10.

u04, u06 không có qualified activity trong tháng 10.

\[
\boxed{
R_{M1,\mathrm{Sep2026}}
=\frac{6}{8}
=75{,}00\%.
}
\]

Tháng 10 kết thúc trước cutoff 16/11, nên ô này **đã đủ thời gian** theo contract.

### 8.2. Cohort tháng 10/2026 — M1 mới một phần

Bốn user u09–u12 đăng ký **tháng 10**, nên M1 là **tháng 11/2026**. Tới cutoff 16/11, đã thấy activity tháng 11 ở u09, u11, u12:

\[
\frac{3}{4}=75\%\quad\text{(provisional tháng 11 đến 16/11)}.
\]

**Không công bố đây là “M1 retention final = 75%”.** Tháng 11 còn phần **16/11–30/11** chưa quan sát; u10 vẫn có thể quay lại trước tháng 12. Ô M1 của cohort tháng 10 phải là **NA trong bảng final**, hoặc ghi **3/4 tạm thời, chưa đủ cửa sổ** ở bảng realtime riêng.

### 8.3. Cohort tháng 11/2026 — M1 chưa bắt đầu

M1 của user signup tháng 11 là **tháng 12/2026**; tại cutoff 16/11, M1 **chưa diễn ra**. Không gán 0/4 và không vẽ một ô 0% trên heatmap.

### 8.4. Bảng M1 đúng maturity

| Cohort tháng | N user | Tháng M1 | Active M1 đã thấy đến cutoff | M1 final |
| --- | ---: | --- | ---: | --- |
| **09/2026** | 8 | **10/2026** (đã đủ) | **6** | **75,00%** |
| **10/2026** | 4 | 11/2026 (đang diễn ra) | **3** | **NA — partial** |
| **11/2026** | 4 | 12/2026 (chưa bắt đầu) | **0 đã thấy** | **NA — not started** |

M1 theo cohort tháng có thể thay đổi do mùa vụ hoặc tính chất cohort. Dữ liệu ba tháng với cỡ mẫu 8/4/4 **không đủ** để khẳng định một chiến lược giữ chân đang cải thiện.

## 9. Cohort matrix và heatmap retention

### 9.1. Bảng retention theo cohort tuần

| Cohort tuần | N user | D0 | D1 | D7 | W1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 07/09 | 4 | 100% | 50% | 75% | 100% |
| 14/09 | 4 | 100% | 50% | 50% | 75% |
| 05/10 | 4 | 100% | 50% | 50% | 75% |
| 09/11 | 4 | 100% | 50% | **NA** | **NA** |

Ở heatmap:

- **Hàng** là cohort (ngày/tuần bắt đầu).
- **Cột** là tuổi cohort hoặc khoảng retention được định nghĩa rõ.
- **Màu** là retention có mẫu số hợp lệ.
- **NA** là ô chưa đủ quan sát, **không phải 0%**.
- Chú thích nên nêu **số user trong cohort**, số retained nếu có thể và ngày chốt.

### 9.2. Nên tách biểu đồ Dk và Wk

D1 và D7 là **exact calendar day**; W1 là **any day in next calendar week**. Nếu trộn trong cùng một ma trận mà không ghi chữ D/W rõ, người xem dễ coi các cột là một chuỗi ngày tuần tự rồi suy ra “retention bật tăng”.

Khi trình bày cho quản lý, nên dùng:

- một matrix **D0, D1, D7** với cùng định nghĩa exact day;
- một matrix riêng **W0, W1, W2...**;
- một matrix **M0, M1, M2...** theo tháng lịch;
- chú thích khác biệt định nghĩa và maturity nếu cần đối chiếu.

### 9.3. Có nên cố định màu từ 0 đến 100%?

Nếu so nhiều cohort, nên khóa `vmin=0, vmax=1` với cùng palette sequential. Nếu mỗi biểu đồ auto-scale theo khoảng 50–75%, ô 75% có thể trông “tối đa” hệt một biểu đồ 90–100%, gây hiểu sai. **Ô thiếu dữ liệu cần mask/màu nền riêng** và legend “chưa đủ thời gian quan sát”.

## 10. Phân biệt các kiểu retention thường dùng

| Chỉ số | Một user được coi retained khi nào? | Monotonic theo tuổi cohort? |
| --- | --- | --- |
| **Exact Dk retention** | Active **đúng ngày Dk** | **Không**; D7 có thể cao hơn D1 |
| **Calendar Wk retention** | Active **bất kỳ ngày nào trong tuần lịch Wk** | **Không**; W2 có thể cao hơn W1 |
| **Calendar Mk retention** | Active **bất kỳ ngày nào trong tháng lịch Mk** | **Không** |
| **Return by day k** | Có ít nhất một activity trong **cửa sổ [D1,Dk]** | **Có** trên cùng cohort/quan sát đầy đủ vì cửa sổ mở rộng |
| **Rolling/on-or-after Dk** | Có ít nhất một activity **ở hoặc sau Dk** trong horizon đã chốt | Thường **không tăng** khi k tăng, nếu cùng horizon và dữ liệu đủ |
| **Continuous retention** | Active trong **mọi** khoảng D1,...,Dk hoặc W1,...,Wk theo quy tắc | **Không tăng** khi k tăng |
| **Revenue/booking retention** | Có booking/doanh thu trong kỳ | Không hoán đổi với active-event retention |

**Return by day 7** có thể bằng 83,33% trong dữ liệu mẫu dù **D7 exact** chỉ 58,33%. Đừng gọi return-by-day-7 là D7 mà không giải thích.

**Rolling retention on-or-after** cần horizon hữu hạn và cohort đủ theo dõi tương đương, nếu không user cũ có nhiều cơ hội trở lại hơn user mới. Một giá trị rolling trông cao có thể là vì cửa sổ dài, không vì khách thường xuyên tương tác.

### 10.1. Retention khác resurrection và churn

Một khách không hoạt động D1 nhưng quay lại D7 được coi retained D7 theo exact-day metric, nhưng tùy product, business có thể gọi đó là **resurrection/reactivation** sau một chuỗi ngày vắng mặt. Để định nghĩa churn cần **khoảng bất hoạt tối thiểu**, quyền trở lại và dữ liệu theo dõi đủ lâu.

Do đó:

\[
1-R_{D7}
\]

**không tự là “churn rate đến ngày thứ 7”**. Một người vắng mặt D7 có thể quay lại D8.

## 11. Thực hành Python: từ 16 user đến bảng D/W/M retention

Các ô dùng **pandas, NumPy, matplotlib, seaborn** và **SciPy** để tính CI minh họa. Dữ liệu tự tạo trong notebook, không cần file ngoài. Các khoảng đều dùng **UTC calendar days**, tuần bắt đầu thứ Hai và tháng bắt đầu ngày 1.

**Các ô chưa được chạy trong lượt biên soạn này**. Assertion mô tả kết quả kỳ vọng để người học/bước QA kiểm tra khi thực hành.

### Ô 1 — Cấu hình định nghĩa retention

~~~python
import numpy as np
import pandas as pd

CUTOFF_UTC = pd.Timestamp("2026-11-16T00:00:00Z")
METRIC_VERSION = "verified_user_calendar_retention_utc_v1"

QUALIFIED_EVENTS = {
    "search_results_viewed",
    "listing_viewed",
}
NON_ACTIVITY_EVENTS = {
    "push_delivered",
    "background_sync",
}

assert CUTOFF_UTC.tzinfo is not None
assert QUALIFIED_EVENTS.isdisjoint(NON_ACTIVITY_EVENTS)

print("Metric:", METRIC_VERSION)
print("Cutoff (exclusive):", CUTOFF_UTC)
print("Week starts Monday, month starts on calendar day 1.")
~~~

**Chú ý:** `signup_at_utc` và `event_at_utc` phải timezone-aware; không coi timestamp thiếu múi giờ là UTC nếu không có chứng cứ. Các cột ngày là **calendar dates theo UTC**, chứ không phải rolling 24 giờ cho mọi user.

### Ô 2 — Tạo cohort 16 user và lịch hoạt động

~~~python
specs = [
    ("u01", "2026-09-07", "organic", [0, 1, 2, 7, 8, 30, 37]),
    ("u02", "2026-09-07", "paid",    [0, 1, 7, 35]),
    ("u03", "2026-09-07", "organic", [0, 2, 8, 30]),
    ("u04", "2026-09-07", "paid",    [0, 7]),

    ("u05", "2026-09-14", "organic", [0, 1, 7, 9, 30]),
    ("u06", "2026-09-14", "paid",    [0, 1, 2, 14]),
    ("u07", "2026-09-14", "organic", [0, 8, 32]),
    ("u08", "2026-09-14", "paid",    [0, 7, 36]),

    ("u09", "2026-10-05", "organic", [0, 1, 7, 8, 32]),
    ("u10", "2026-10-05", "paid",    [0, 1, 2]),
    ("u11", "2026-10-05", "organic", [0, 8, 15, 34]),
    ("u12", "2026-10-05", "paid",    [0, 7, 32]),

    ("u13", "2026-11-09", "organic", [0, 1, 2]),
    ("u14", "2026-11-09", "paid",    [0, 1]),
    ("u15", "2026-11-09", "organic", [0, 2]),
    ("u16", "2026-11-09", "paid",    [0]),
]

users = pd.DataFrame(
    specs,
    columns=[
        "user_id", "signup_date_text",
        "channel_at_signup", "days_active",
    ],
)
users["signup_at_utc"] = pd.to_datetime(
    users["signup_date_text"], utc=True,
)
users["signup_day"] = (
    users["signup_at_utc"].dt.floor("D")
)
users["cohort_week_start"] = (
    users["signup_day"]
    - pd.to_timedelta(
        users["signup_day"].dt.dayofweek, unit="D"
    )
)
users["cohort_month_start"] = pd.to_datetime(
    users["signup_at_utc"].dt.strftime("%Y-%m-01"),
    utc=True,
)

assert len(users) == 16
assert users["user_id"].is_unique
assert users.groupby("cohort_week_start").size().tolist() == [
    4, 4, 4, 4
]
assert users.groupby("cohort_month_start").size().tolist() == [
    8, 4, 4
]
assert users["signup_day"].lt(CUTOFF_UTC).all()
assert users["signup_day"].dt.dayofweek.eq(0).all()

print(users[[
    "user_id", "signup_day", "cohort_week_start",
    "cohort_month_start",
]].to_string(index=False))
~~~

**D0 hoạt động được ghi có chủ đích** trong `days_active` của mỗi user để dễ xây cohort. Ở production, cohort phải đến từ bảng eligible signup độc lập, **không lấy từ bảng active users** vì sẽ loại ngay khách chưa bao giờ tương tác.

### Ô 3 — Sinh các event hợp lệ từ lịch hoạt động

~~~python
rows = []

for user in users.itertuples(index=False):
    for offset in user.days_active:
        event_at = user.signup_at_utc + pd.Timedelta(
            days=int(offset)
        )
        rows.append({
            "event_id": f"{user.user_id}-d{int(offset):02d}",
            "user_id": user.user_id,
            "event_name": (
                "search_results_viewed"
                if offset == 0 else "listing_viewed"
            ),
            "event_at_utc": event_at,
            "received_at_utc": (
                event_at + pd.Timedelta(minutes=5)
            ),
        })

base_events = pd.DataFrame(rows)

assert len(base_events) == 55
assert base_events["event_id"].is_unique
assert base_events["user_id"].nunique() == 16
assert base_events["event_at_utc"].lt(CUTOFF_UTC).all()
assert base_events["event_name"].isin(
    QUALIFIED_EVENTS
).all()

print("Base qualified user-day events:", len(base_events))
~~~

Mỗi user có một event cho mỗi ngày liệt kê, chưa có nhiều event cùng ngày hoặc retry; hai hiện tượng đó được thêm ở ô sau để kiểm tra **đếm distinct user-day**, không đếm log rows.

### Ô 4 — Thêm một activity lặp, một retry và một push thụ động

~~~python
# Activity THẬT thứ hai ở D1 của u01:
repeat_activity = base_events.loc[
    base_events["event_id"].eq("u01-d01")
].copy()
repeat_activity["event_id"] = "u01-d01-second"
repeat_activity["event_at_utc"] += pd.Timedelta(hours=10)
repeat_activity["received_at_utc"] += pd.Timedelta(hours=10)

# Retry LOG của đúng event u01 D7, giữ event ID:
retry = base_events.loc[
    base_events["event_id"].eq("u01-d07")
].copy()
retry["received_at_utc"] += pd.Timedelta(hours=1)

# Push được giao nhưng KHÔNG phải user activity:
push = base_events.loc[
    base_events["event_id"].eq("u16-d00")
].copy()
push["event_id"] = "u16-push-d01"
push["event_name"] = "push_delivered"
push["event_at_utc"] += (
    pd.Timedelta(days=1) + pd.Timedelta(minutes=10)
)
push["received_at_utc"] = (
    push["event_at_utc"] + pd.Timedelta(minutes=5)
)

raw = pd.concat([
    base_events, repeat_activity, retry, push
], ignore_index=True).sample(
    frac=1, random_state=31
).reset_index(drop=True)

assert len(raw) == 58
assert raw["event_id"].duplicated().sum() == 1
assert raw["event_name"].eq("push_delivered").sum() == 1

print("Raw rows, including retry and passive push:", len(raw))
~~~

Nếu một push SDK gửi nhiều notification trong ngày, **không tự tính là khách quay lại**. Một event `app_opened` cũng chỉ được dùng làm activity nếu tracking chứng minh người dùng chủ động mở sản phẩm theo rule đã chốt.

### Ô 5 — Dedupe theo event ID, phát hiện payload xung đột

~~~python
identity_fields = [
    "user_id", "event_name", "event_at_utc"
]
payload_variants = raw.groupby(
    "event_id"
)[identity_fields].nunique(dropna=False)

assert payload_variants.le(1).all().all()

canonical = (
    raw.sort_values(
        ["received_at_utc", "event_id"],
        kind="mergesort",
    )
    .drop_duplicates("event_id", keep="first")
    .reset_index(drop=True)
)

assert len(canonical) == 57
assert canonical["event_id"].is_unique

joined = canonical.merge(
    users[[
        "user_id", "signup_at_utc", "signup_day",
        "cohort_week_start", "cohort_month_start",
    ]],
    on="user_id",
    how="left",
    validate="many_to_one",
)

assert len(joined) == 57
assert joined["signup_at_utc"].notna().all()
assert joined["event_at_utc"].ge(
    joined["signup_at_utc"]
).all()
assert joined["event_at_utc"].lt(CUTOFF_UTC).all()

qualified = joined.loc[
    joined["event_name"].isin(QUALIFIED_EVENTS)
].copy()

assert len(qualified) == 56
assert qualified["user_id"].nunique() == 16

print("Canonical events:", len(canonical))
print("Qualified activity events:", len(qualified))
~~~

Ở production, một booking, view hoặc signup có thể có nhiều event IDs cho cùng một hành vi nghiệp vụ; **dedupe event_id chỉ xử lý retry cùng ID**, không tự giải quyết mọi trường hợp double counting. Cần thêm khóa business và event taxonomy phù hợp.

### Ô 6 — Chốt grain một user × một activity day

~~~python
qualified["activity_day"] = (
    qualified["event_at_utc"].dt.floor("D")
)
qualified["day_index"] = (
    qualified["activity_day"] - qualified["signup_day"]
).dt.days.astype(int)

user_day = (
    qualified.groupby(
        [
            "user_id", "signup_day",
            "cohort_week_start", "cohort_month_start",
            "activity_day", "day_index",
        ],
        as_index=False,
    )
    .agg(
        n_qualified_events=("event_id", "nunique"),
    )
)

assert len(qualified) == 56
assert len(user_day) == 55
assert int(user_day["n_qualified_events"].sum()) == 56
assert not user_day.duplicated(
    ["user_id", "activity_day"]
).any()
assert user_day["day_index"].ge(0).all()

u01_day1 = user_day.loc[
    user_day["user_id"].eq("u01")
    & user_day["day_index"].eq(1)
]
assert len(u01_day1) == 1
assert int(u01_day1["n_qualified_events"].iloc[0]) == 2

u16_day1 = user_day.loc[
    user_day["user_id"].eq("u16")
    & user_day["day_index"].eq(1)
]
assert u16_day1.empty

print("Distinct qualified user-days:", len(user_day))
~~~

**Một user có hai qualified events ở D1 vẫn chỉ là một retained user D1.** Đây là khác biệt cốt lõi giữa **engagement volume** (số event) và **retention** (cờ quay lại theo user).

### Ô 7 — Tính D0/D1/D7 cho từng cohort, mask ô chưa mature

~~~python
def make_daily_cohort_table(
    cohort_users, observed_user_days,
    day_indices=(0, 1, 7), cutoff=CUTOFF_UTC,
):
    rows_out = []

    for cohort_week, subgroup in cohort_users.groupby(
        "cohort_week_start"
    ):
        user_ids = set(subgroup["user_id"])
        n_cohort = len(subgroup)

        for d in day_indices:
            # Final chỉ khi mọi thành viên của cohort
            # đã có toàn bộ ngày Dd trước cutoff.
            end_of_day_d = (
                subgroup["signup_day"]
                + pd.Timedelta(days=int(d) + 1)
            )
            mature = bool((end_of_day_d <= cutoff).all())

            matched_ids = set(
                observed_user_days.loc[
                    observed_user_days["day_index"].eq(d),
                    "user_id",
                ]
            )
            n_retained = (
                len(user_ids & matched_ids)
                if mature else np.nan
            )
            retention = (
                n_retained / n_cohort
                if mature else np.nan
            )

            rows_out.append({
                "cohort_week_start": cohort_week,
                "day_index": int(d),
                "n_cohort": n_cohort,
                "mature": mature,
                "n_retained": n_retained,
                "retention": retention,
            })

    return pd.DataFrame(rows_out)

daily = make_daily_cohort_table(
    users, user_day, day_indices=(0, 1, 7)
)

assert len(daily) == 12
assert daily["mature"].sum() == 11
assert daily["retention"].isna().sum() == 1

d0 = daily.loc[daily["day_index"].eq(0)]
assert d0["n_retained"].eq(4).all()

d1 = daily.loc[daily["day_index"].eq(1)]
assert d1["n_retained"].tolist() == [2, 2, 2, 2]

d7 = daily.loc[daily["day_index"].eq(7)]
np.testing.assert_allclose(
    d7["n_retained"].to_numpy()[:3],
    [3, 2, 2],
)
assert pd.isna(d7["retention"].iloc[-1])

print(daily.round(4).to_string(index=False))
~~~

Trong dữ liệu ví dụ, mỗi cohort tuần có bốn user đăng ký cùng ngày. Với một cohort thực trải dài bảy ngày, maturity ở **một thời điểm đánh giá chung** có thể khác giữa user đầu và cuối tuần; quy tắc trên chỉ gọi **final** khi **toàn bộ thành viên cohort** đã hoàn tất ngày được hỏi.

### Ô 8 — Gộp D1/D7 chỉ qua các cohort mature

~~~python
def aggregate_final_retention(cohort_table, day_index):
    valid = cohort_table.loc[
        cohort_table["day_index"].eq(day_index)
        & cohort_table["mature"]
    ]
    numerator = int(valid["n_retained"].sum())
    denominator = int(valid["n_cohort"].sum())

    if denominator == 0:
        return np.nan, numerator, denominator

    return numerator / denominator, numerator, denominator

d1_rate, d1_numerator, d1_denominator = (
    aggregate_final_retention(daily, 1)
)
d7_rate, d7_numerator, d7_denominator = (
    aggregate_final_retention(daily, 7)
)

assert (d1_numerator, d1_denominator) == (8, 16)
assert (d7_numerator, d7_denominator) == (7, 12)
assert np.isclose(d1_rate, 0.5)
assert np.isclose(d7_rate, 7 / 12)

wrong_d7 = d7_numerator / len(users)
assert np.isclose(wrong_d7, 7 / 16)
assert wrong_d7 < d7_rate

print("D1 final:", f"{d1_numerator}/{d1_denominator}",
      f"= {d1_rate:.2%}")
print("D7 final:", f"{d7_numerator}/{d7_denominator}",
      f"= {d7_rate:.2%}")
print("Wrong D7 using immature cohort:", f"{wrong_d7:.2%}")
~~~

**Tỷ lệ gộp đúng dùng tổng tử số trên tổng mẫu số đủ điều kiện**, không lấy trung bình không trọng số của mọi hàng cohort nếu n khác nhau. Cũng không dùng tổng 16 user cho D7 khi cohort mới chưa mature.

### Ô 9 — W1 theo tuần lịch, không tự coi là D7

~~~python
user_day["activity_week_start"] = (
    user_day["activity_day"]
    - pd.to_timedelta(
        user_day["activity_day"].dt.dayofweek,
        unit="D",
    )
)

weekly_rows = []

for cohort_week, subgroup in users.groupby(
    "cohort_week_start"
):
    week1_start = cohort_week + pd.Timedelta(days=7)
    week1_end = week1_start + pd.Timedelta(days=7)
    mature = bool(week1_end <= CUTOFF_UTC)

    matched_ids = set(
        user_day.loc[
            user_day["activity_week_start"].eq(week1_start),
            "user_id",
        ]
    ) & set(subgroup["user_id"])

    n_retained = len(matched_ids) if mature else np.nan

    weekly_rows.append({
        "cohort_week_start": cohort_week,
        "week_index": 1,
        "n_cohort": len(subgroup),
        "week_start": week1_start,
        "week_end_exclusive": week1_end,
        "mature": mature,
        "n_retained": n_retained,
        "retention": (
            n_retained / len(subgroup)
            if mature else np.nan
        ),
    })

weekly = pd.DataFrame(weekly_rows)

np.testing.assert_allclose(
    weekly["n_retained"].to_numpy()[:3],
    [4, 3, 3],
)
assert pd.isna(weekly["retention"].iloc[-1])
assert weekly["mature"].tolist() == [
    True, True, True, False
]

w1_valid = weekly.loc[weekly["mature"]]
w1_n = int(w1_valid["n_retained"].sum())
w1_denom = int(w1_valid["n_cohort"].sum())
w1_rate = w1_n / w1_denom

assert (w1_n, w1_denom) == (10, 12)
assert np.isclose(w1_rate, 10 / 12)

print(weekly.to_string(index=False))
print("W1 final aggregate:", f"{w1_rate:.2%}")
~~~

**W1 = 10/12** và **D7 = 7/12** vì W1 cho hoạt động vào bất kỳ ngày nào trong cả tuần. Trong dữ liệu này các signup trùng thứ Hai; ngoài đời, quy tắc calendar-week phải tính từ **đầu tuần lịch** của signup.

### Ô 10 — M1 theo tháng lịch, không phải 30 ngày

~~~python
user_day["activity_month_start"] = pd.to_datetime(
    user_day["activity_day"].dt.strftime("%Y-%m-01"),
    utc=True,
)

monthly_rows = []

for cohort_month, subgroup in users.groupby(
    "cohort_month_start"
):
    m1_start = cohort_month + pd.DateOffset(months=1)
    m1_end = cohort_month + pd.DateOffset(months=2)

    if CUTOFF_UTC <= m1_start:
        state = "NOT_STARTED"
    elif CUTOFF_UTC < m1_end:
        state = "PARTIAL"
    else:
        state = "FINAL"

    observed_ids = set(
        user_day.loc[
            user_day["activity_month_start"].eq(m1_start),
            "user_id",
        ]
    ) & set(subgroup["user_id"])

    n_observed_to_date = len(observed_ids)
    n_cohort = len(subgroup)
    final_rate = (
        n_observed_to_date / n_cohort
        if state == "FINAL" else np.nan
    )

    monthly_rows.append({
        "cohort_month": cohort_month,
        "m1_start": m1_start,
        "m1_end_exclusive": m1_end,
        "n_cohort": n_cohort,
        "observed_m1_users_so_far": n_observed_to_date,
        "maturity_state": state,
        "m1_final_retention": final_rate,
    })

monthly = pd.DataFrame(monthly_rows)

assert monthly["n_cohort"].tolist() == [8, 4, 4]
assert monthly["observed_m1_users_so_far"].tolist() == [
    6, 3, 0
]
assert monthly["maturity_state"].tolist() == [
    "FINAL", "PARTIAL", "NOT_STARTED"
]
assert np.isclose(
    monthly["m1_final_retention"].iloc[0], 6 / 8
)
assert monthly["m1_final_retention"].isna().sum() == 2

print(monthly.to_string(index=False))
~~~

Tháng 10 là **M1 của cohort tháng 9** và đã đủ. Tháng 11 mới đi được tới 16/11 nên **M1 cohort tháng 10 chưa final** dù đã thấy ba user quay lại. Tháng 12 còn chưa bắt đầu nên **M1 cohort tháng 11 chưa thể được đánh giá**.

### Ô 11 — Vẽ heatmap D0/D1/D7, giữ NA đúng nghĩa

~~~python
import matplotlib.pyplot as plt
import seaborn as sns

daily_matrix = (
    daily.pivot(
        index="cohort_week_start",
        columns="day_index",
        values="retention",
    )
    .reindex(columns=[0, 1, 7])
)
daily_matrix.index = daily_matrix.index.strftime("%Y-%m-%d")
daily_matrix.columns = ["D0", "D1", "D7"]

assert daily_matrix.shape == (4, 3)
assert daily_matrix.loc["2026-11-09", "D7"] != 0 or (
    pd.isna(daily_matrix.loc["2026-11-09", "D7"])
)
assert pd.isna(daily_matrix.loc["2026-11-09", "D7"])

annotations = daily_matrix.copy().astype(object)
for r in daily_matrix.index:
    for col in daily_matrix.columns:
        value = daily_matrix.loc[r, col]
        annotations.loc[r, col] = (
            f"{value:.0%}" if pd.notna(value) else "NA"
        )

fig, ax = plt.subplots(figsize=(7, 4))
sns.heatmap(
    daily_matrix,
    mask=daily_matrix.isna(),
    annot=annotations,
    fmt="",
    cmap="YlGnBu",
    vmin=0,
    vmax=1,
    cbar_kws={"label": "Qualified user retention"},
    ax=ax,
)

ax.set(
    xlabel="Tuổi cohort theo ngày lịch UTC",
    ylabel="Cohort tuần (thứ Hai)",
    title="D0/D1/D7 — ô NA chưa đủ theo dõi",
)
plt.tight_layout()
plt.show()
~~~

Trong dashboard production, **ô NA có thể được chú thích riêng ngoài heatmap** để tránh biến mất hoàn toàn khi dùng `mask`; bảng text đi kèm phải nêu rằng **không đủ maturity**. Màu 0% và NA không được vẽ giống nhau.

### Ô 12 — “Return within D1–D7” không phải D7 hoặc W1

~~~python
# Chỉ lấy ba cohort đã mature D7:
mature_d7_cohorts = set(
    daily.loc[
        daily["day_index"].eq(7)
        & daily["mature"],
        "cohort_week_start",
    ]
)
mature_users = users.loc[
    users["cohort_week_start"].isin(
        mature_d7_cohorts
    )
]
mature_user_ids = set(mature_users["user_id"])
mature_w1_starts = {
    week + pd.Timedelta(days=7)
    for week in mature_d7_cohorts
}

# Return trong CẢ khoảng D1–D7, gồm cả D1 và D7.
within_days_1_to_7 = set(
    user_day.loc[
        user_day["day_index"].between(1, 7),
        "user_id",
    ]
) & mature_user_ids

# Calendar W1 là D7–D13 cho các signup thứ Hai.
calendar_week_1 = set(
    user_day.loc[
        user_day["activity_week_start"].isin(
            mature_w1_starts
        ),
        "user_id",
    ]
) & mature_user_ids

assert len(mature_users) == 12
assert len(within_days_1_to_7) == 10
assert len(calendar_week_1) == 10
assert within_days_1_to_7 != calendar_week_1

print("Return within D1-D7:",
      len(within_days_1_to_7), "/12")
print("Calendar W1:", len(calendar_week_1), "/12")
print("In D1-D7 but not W1:",
      sorted(within_days_1_to_7 - calendar_week_1))
print("In W1 but not D1-D7:",
      sorted(calendar_week_1 - within_days_1_to_7))
~~~

Hai tỷ lệ cùng là **10/12** trong ví dụ này nhưng khác tập user. Đó là một lời nhắc rằng **tương đương về tỷ lệ không đồng nghĩa tương đương về metric definition**.

### Ô 13 — Kiểm tra ngày UTC và ngày địa phương khi signup sát nửa đêm

~~~python
signup = pd.Timestamp("2026-11-09T23:50:00Z")
activity = pd.Timestamp("2026-11-10T00:05:00Z")

# Theo UTC, activity nằm ở ngày lịch kế tiếp:
utc_calendar_day_index = (
    activity.floor("D") - signup.floor("D")
).days

# Theo Việt Nam UTC+7, cả hai vẫn trong ngày 10/11:
signup_local = signup.tz_convert("Asia/Ho_Chi_Minh")
activity_local = activity.tz_convert("Asia/Ho_Chi_Minh")
local_calendar_day_index = (
    activity_local.floor("D")
    - signup_local.floor("D")
).days

elapsed_minutes = (
    (activity - signup).total_seconds() / 60
)

assert utc_calendar_day_index == 1
assert local_calendar_day_index == 0
assert np.isclose(elapsed_minutes, 15)

print("D index UTC:", utc_calendar_day_index)
print("D index local:", local_calendar_day_index)
print("Elapsed minutes:", elapsed_minutes)
~~~

Một event **15 phút sau signup** có thể là D1 theo ngày UTC nhưng D0 theo ngày địa phương nếu signup gần nửa đêm UTC. Không nên giải thích D1 calendar như “khách đã quay lại sau 24 giờ” nếu metric dùng ngày lịch. **Chốt timezone một lần** và lưu trong tên/contract.

### Ô 14 — Đối soát D7 theo kênh ở những cohort đã mature

~~~python
mature_user_table = mature_users[[
    "user_id", "channel_at_signup"
]].copy()

d7_active_users = set(
    user_day.loc[
        user_day["day_index"].eq(7),
        "user_id",
    ]
)
mature_user_table["retained_d7"] = (
    mature_user_table["user_id"].isin(
        d7_active_users
    )
)

channel_d7 = (
    mature_user_table.groupby("channel_at_signup")
    .agg(
        n_users=("user_id", "nunique"),
        n_retained_d7=("retained_d7", "sum"),
    )
    .reset_index()
)
channel_d7["retention_d7"] = (
    channel_d7["n_retained_d7"]
    / channel_d7["n_users"]
)

assert int(channel_d7["n_users"].sum()) == 12
assert int(channel_d7["n_retained_d7"].sum()) == 7
assert channel_d7["retention_d7"].between(0, 1).all()

print(channel_d7.round(4).to_string(index=False))
~~~

Kênh organic/paid là một **phân khúc quan sát**, không được randomize trong bộ ví dụ. Khác retention giữa kênh có thể do chất lượng acquisition, định nghĩa eligible, thị trường, lịch onboarding hoặc lỗi tracking; không kết luận kênh nào **gây** giữ chân cao hơn từ bảng này.

### Ô 15 — Minh họa event đến muộn làm thay đổi D7

Giả sử activity D7 của u05 **đã xảy ra**, nhưng log nhận được sau snapshot do một lỗi ingestion. Nếu mất event đó, D7 của cohort 14/09 giảm 2/4 xuống 1/4, D7 gộp giảm từ 7/12 xuống 6/12.

~~~python
# Không thay dữ liệu gốc; tạo snapshot thiếu một event logic.
missing_event_id = "u05-d07"
assert canonical["event_id"].eq(missing_event_id).sum() == 1

snapshot_missing = canonical.loc[
    ~canonical["event_id"].eq(missing_event_id)
].copy()

missing_qualified = snapshot_missing.loc[
    snapshot_missing["event_name"].isin(
        QUALIFIED_EVENTS
    )
].merge(
    users[["user_id", "signup_day"]],
    on="user_id",
    how="inner",
    validate="many_to_one",
)

missing_qualified["day_index"] = (
    missing_qualified["event_at_utc"].dt.floor("D")
    - missing_qualified["signup_day"]
).dt.days

d7_missing_user_ids = set(
    missing_qualified.loc[
        missing_qualified["day_index"].eq(7),
        "user_id",
    ]
)
missing_d7_numerator = len(
    d7_missing_user_ids & mature_user_ids
)

assert missing_d7_numerator == 6
assert np.isclose(missing_d7_numerator / 12, 0.5)
assert np.isclose(d7_rate, 7 / 12)

print("D7 before backfill:", f"{missing_d7_numerator}/12")
print("D7 after restoring event:", f"{d7_numerator}/12")
~~~

Đây là **data-quality correction**, không phải người dùng mới quay lại quá khứ. Khi backfill, cần cập nhật metric/snapshot version và bảng retention downstream, cùng theo dõi **late-event rate** theo app version/kênh.

### Ô 16 — Khoảng tin cậy Wilson 95% cho D7 của cohort đã mature

~~~python
from scipy.stats import norm

n = d7_denominator      # 12 users
k = d7_numerator        # 7 retained
p = k / n

z = float(norm.ppf(0.975))
den = 1 + z**2 / n

wilson_center = (
    p + z**2 / (2*n)
) / den
wilson_half = (
    z / den
    * np.sqrt(
        p * (1-p) / n
        + z**2 / (4*n**2)
    )
)
wilson_lower = wilson_center - wilson_half
wilson_upper = wilson_center + wilson_half

assert n == 12 and k == 7
assert 0.31 < wilson_lower < 0.33
assert 0.80 < wilson_upper < 0.82
assert wilson_lower < p < wilson_upper

print("D7 observed:", f"{p:.2%}")
print("Illustrative Wilson 95%:",
      f"[{wilson_lower:.2%}, {wilson_upper:.2%}]")
~~~

**Khoảng minh họa xấp xỉ [31,9%; 80,7%]**, rất rộng vì chỉ có 12 user mature. Nó chỉ có ý nghĩa suy luận dưới giả định về cách lấy mẫu và các quan sát độc lập phù hợp. Dữ liệu được dựng sẵn nên **không thể dùng CI này để khẳng định hiệu quả thực tế của sản phẩm**.

### Ô 17 — Bảng bàn giao định nghĩa và số đối soát

~~~python
handoff = pd.DataFrame([{
    "metric_version": METRIC_VERSION,
    "population": "verified eligible signed-up accounts",
    "cohort_grain": "UTC signup week/month",
    "retention_grain": "distinct user per calendar interval",
    "qualified_activity": "search_results_viewed/listing_viewed",
    "timezone": "UTC",
    "cutoff_exclusive": str(CUTOFF_UTC),
    "raw_rows": len(raw),
    "canonical_events": len(canonical),
    "qualified_events": len(qualified),
    "distinct_user_days": len(user_day),
    "n_signup_users": len(users),
    "d1_retained_users": d1_numerator,
    "d1_mature_users": d1_denominator,
    "d7_retained_users": d7_numerator,
    "d7_mature_users": d7_denominator,
    "w1_retained_users": w1_n,
    "w1_mature_users": w1_denom,
    "sep_m1_final": float(
        monthly["m1_final_retention"].iloc[0]
    ),
    "oct_m1_state": (
        monthly["maturity_state"].iloc[1]
    ),
}])

assert handoff.shape == (1, 20)
assert handoff.loc[0, "raw_rows"] == 58
assert handoff.loc[0, "canonical_events"] == 57
assert handoff.loc[0, "qualified_events"] == 56
assert handoff.loc[0, "distinct_user_days"] == 55
assert handoff.loc[0, "d7_mature_users"] == 12
assert handoff.loc[0, "w1_mature_users"] == 12
assert handoff.loc[0, "oct_m1_state"] == "PARTIAL"

print(handoff.to_string(index=False))
~~~

Bảng bàn giao production cần thêm **owner, công cụ/query version, nguồn signup, identity policy, event taxonomy version, data watermark, cohort eligibility, số account bị loại/quarantine, kỳ chốt và chính sách backfill**. Một cột retention không thể tự giải thích đầy đủ ý nghĩa khi tách khỏi contract.

## 12. Những vấn đề thống kê khi so retention các cohort

### 12.1. So cohort cũ và mới: coi chừng khác thời gian quan sát

Nếu cohort tháng 9 có thể quan sát M1 đủ, còn cohort tháng 10 mới có 15 ngày tháng 11, so 75% final tháng 9 với 75% provisional tháng 10 **không phải so cùng điều kiện**. User tháng 10 vẫn có thêm cơ hội activity trước khi hết tháng.

Ngay cả khi hai ô đã mature, cohort có thể khác:

- thời điểm signup và mùa vụ;
- nguồn traffic/ad campaigns;
- thị trường, thiết bị, phiên bản sản phẩm;
- chất lượng onboarding, chính sách incentive;
- mức độ nghiêm ngặt của bộ lọc qualified activity;
- completeness logging và identity resolution.

Vì vậy, một heatmap có màu ngày càng sáng **không tự chứng minh đội sản phẩm đã cải thiện retention**.

### 12.2. Tổng hợp cohort nhỏ và lớn

Giả sử có hai cohort hoàn toàn khác kích thước:

- Cohort A: 10 user, 8 quay lại D7 ⇒ 80%.
- Cohort B: 1.000 user, 200 quay lại D7 ⇒ 20%.

**Trung bình không trọng số của hai tỷ lệ**:

\[
\frac{80\%+20\%}{2}=50\%.
\]

**Retention theo user gộp**:

\[
\frac{8+200}{10+1000}
=\frac{208}{1010}
\approx\boxed{20{,}59\%}.
\]

Hai phép tính trả lời hai câu hỏi khác nhau: “cohort trung bình” vs “user trung bình”. Khi báo **overall retention**, thường dùng tổng tử số / tổng mẫu số eligible nếu muốn tỷ lệ theo user, và luôn công bố n của từng cohort.

### 12.3. Aggregation và Simpson's paradox

Cohort mới có thể tăng tỷ trọng paid traffic, một nhóm thường ít quay lại, khiến retention gộp giảm dù retention **trong từng kênh** cải thiện. Ngược lại, việc loại traffic ít tương tác cũng có thể làm retention đẹp lên mà không thay đổi UX.

Nếu business yêu cầu đánh giá “onboarding mới có hiệu quả hơn không?”, hãy phân tích theo nhóm/standardize mix và ưu tiên **A/B randomization** hoặc thiết kế nhân quả phù hợp, không chỉ so hai heatmap trước/sau.

### 12.4. Độ bất định và phụ thuộc dữ liệu

Các kỳ D1/D7/W1 của **cùng user** có tương quan; không coi ba cờ đó là ba khách độc lập để tính một CI tổng. Nếu randomization theo user nhưng phân tích mỗi phiên như một điểm độc lập, phương sai có thể bị đánh giá thấp.

Khoảng Wilson ở bài chỉ là minh họa cho một tỷ lệ D7 của **12 tài khoản**, không bao gồm bất định khi:

- đo sai sự kiện hoạt động;
- mất user qua đổi tài khoản;
- event đến muộn hoặc cohort eligibility sai;
- có clustering như nhiều account của cùng hộ/tổ chức;
- phân tích nhiều nhóm và chọn cohort có retention cao nhất.

### 12.5. Retention và survival analysis

Exact D7 retention = “active **đúng ngày 7**”; nó khác survival function của thời gian đến **lần đầu quay lại**. Nếu muốn biết **bao lâu tới lần quay lại đầu tiên** với khách chưa có đủ thời gian theo dõi, có thể dùng time-to-event/retention survival dưới giả định censoring phù hợp.

**Không dùng Kaplan–Meier trực tiếp để tự thay exact D7 của hoạt động lặp lại** mà không định nghĩa lại event: quay lại nhiều lần là một quá trình recurrent activity, khác first-return event.

## 13. Ứng dụng vào A/B test và quyết định sản phẩm

### 13.1. Giữ đúng primary ITT

Nếu A/B randomize theo user ở ngày đăng ký:

- cohort có thể gồm **toàn bộ user đủ điều kiện được assigned**, không chỉ người đã `listing_viewed`;
- định nghĩa activity phải giống nhau giữa hai nhánh;
- chọn primary retention **D7, W1 hay M1** trước khi xem kết quả;
- chỉ đo khi **cả hai nhánh** đã mature cho khoảng tương ứng;
- nếu treatment thay đổi identity/event logging, cần QA trước khi so retention;
- tính khoảng bất định theo **đơn vị randomization user/cluster**, không coi mỗi ngày active là một quan sát độc lập.

### 13.2. Không tối ưu riêng một mốc đẹp

Tăng D1 có thể do push kích thích mở lại app, nhưng không nhất thiết tăng booking, tần suất dùng bền vững hoặc lợi nhuận. Ngược lại, giảm số lần mở app có thể xảy ra vì khách tìm được chỗ ở nhanh hơn.

Cần xem **guardrails và outcome kinh doanh**:

- first booking/booking confirmed, không chỉ view;
- cancelled bookings, complaint, lỗi tìm kiếm và payment;
- số user active, tần suất và giá trị booking;
- trải nghiệm nhóm khách mới/quay lại;
- chất lượng traffic và chi phí retention campaign.

### 13.3. Decision framework

| Bằng chứng | Điều nên làm | Điều chưa được kết luận |
| --- | --- | --- |
| D1 thấp, D7 có nhiều người quay lại | Phân tích thời điểm quay lại, notification, use case | Onboarding “thất bại” |
| W1 cao hơn D7 | Giải thích cửa sổ tuần rộng hơn | Người dùng giữ chân tăng dần |
| Cohort gần nhất có M1 rất thấp | Kiểm tra maturity, chưa đủ tháng | Retention đã sụp |
| Retention khác giữa paid và organic | Kiểm tra mix, eligibility, sản phẩm, QA | Kênh quảng cáo gây churn |
| Cohort sau feature launch có retention cao hơn | Kiểm soát thời gian/mix hoặc A/B | Feature là nguyên nhân |
| Data backfill làm D7 tăng | Cập nhật snapshot, audit event lateness | Khách đột nhiên quay lại quá khứ |

## 14. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Đếm event thay vì distinct user | Một khách mở 10 lần thành 10 retained users | Một cờ user/period |
| Cohort lấy từ active events | Loại người đăng ký nhưng không hoạt động | Cohort độc lập từ eligible signup |
| D7 coi như “bất kỳ ngày nào trong tuần tiếp theo” | D7 bị phóng đại và nhầm với W1 | Exact day D7, calendar W1 tách riêng |
| W1 dùng 7 ngày kể từ signup nhưng đặt tên calendar W1 | User giữa tuần bị định nghĩa khác | Chốt week start / rolling |
| M1 gán đúng D30 | Tháng 28–31 ngày sai | Month offset theo lịch |
| Coi người mới signup là không retained D7 | Denominator có người chưa mature | Mask NA hoặc chọn cohort mature |
| Tháng M1 đang dở đã gọi final | Không đủ cơ hội quay lại | Ghi partial, chỉ final sau M1 end |
| Ô NA trên heatmap được tô như 0% | Hiểu sai cohort mới churn | Mask và chú thích |
| Gộp numerator mature / denominator tất cả user | D7 thấp giả | Same eligible denominator |
| Trung bình cohort rates mà không xét n | Cohort nhỏ ảnh hưởng ngang cohort lớn | Weighted theo user nếu overall |
| Số D7 cao hơn D1 bị coi là lỗi | Exact-day không lồng nhau | So user lists và cohort maturity |
| Dùng push delivery làm user activity | Retention tăng giả theo SDK | Qualified activity whitelist |
| Dedupe chỉ bằng timestamp | Hai event thật cùng lúc bị mất hoặc retry vẫn còn | Event ID/business key |
| Xem log theo ingestion date | Late events rơi sai Dk | Event time và watermark |
| Đếm cùng user trên App và Web là hai user | Identity fragmentation | Verified ID mapping có quyền |
| Thay timezone khi so hai kỳ | Biên ngày đổi, D1/D7 đổi | Timezone contract cố định |
| Gọi exact D7 inactivity là churn vĩnh viễn | User có thể quay lại D8 | Định nghĩa churn/resurrection riêng |
| Coi M1 tháng lịch là 30-day rolling | Hai cửa sổ khác nhau | Metric names riêng |
| So channel và kết luận causal effect | Confounding/selection | Phân tầng, model hoặc A/B |
| Chỉ báo retention mà không đo booking/guardrail | Không phản ánh giá trị kinh tế | Outcome đa chiều |
| Đổi event taxonomy mà không version | Break in series | Version và recompute lịch sử |

## 15. Bài tập tự thực hành

**Bài 1 — Metric contract.** Viết định nghĩa D1 retention theo user, gồm cohort entry, qualified event, timezone, đơn vị đếm, mốc cutoff và chính sách late data.

**Bài 2 — Exact vs rolling.** Một khách signup 07/09, hoạt động D2 và D8 nhưng không D1/D7. Khách đó có retained D7 không? Có retained W1 calendar không? Có “return within D1–D7” không?

**Bài 3 — D1 theo cohort.** Từ bảng 16 user, tính D1 của từng cohort tuần và D1 gộp. Mẫu số nào được dùng?

**Bài 4 — D7 và maturity.** Tính D7 cho ba cohort 07/09, 14/09, 05/10. Tại sao cohort 09/11 có D7=NA vào cutoff 16/11? Tính D7 gộp đúng và con số sai nếu chia cho 16.

**Bài 5 — W1.** Liệt kê user retained W1 ở từng cohort mature. Vì sao u03 có W1=1 nhưng D7=0?

**Bài 6 — M1 tháng lịch.** Với cohort signup tháng 9, ai hoạt động trong tháng 10? Tính M1 final. Vì sao M1 của cohort tháng 10 chưa final vào cutoff 16/11?

**Bài 7 — D7 so W1.** Hai chỉ số D7=7/12 và W1=10/12 có mâu thuẫn không? Giải thích bằng định nghĩa cửa sổ.

**Bài 8 — Return within D1–D7.** Với ba cohort mature D7, tìm tập user có ít nhất một activity trong ngày 1–7. So với tập W1 (ngày 7–13). Hai tập có bằng nhau không, dù tỷ lệ cùng là 10/12?

**Bài 9 — Nhiều event cùng ngày.** u01 có hai activity hợp lệ vào D1, một retry cho D7 và u16 có push ngày D1. Các event này thay đổi user-day retention như thế nào?

**Bài 10 — Maturity ngày/tuần.** Một user signup thứ Hai 09/11/2026 00:00 UTC, cutoff 16/11/2026 00:00 UTC. D1 đã đủ chưa? D7 đã đủ chưa? W1 đã đủ chưa?

**Bài 11 — Timezone.** Signup 09/11 23:50 UTC, user active 10/11 00:05 UTC. Theo UTC calendar, activity là D mấy? Theo múi giờ Asia/Ho_Chi_Minh calendar là D mấy? Thời gian thực đã trôi qua bao lâu?

**Bài 12 — Binning theo tháng.** Vì sao M1 calendar của người signup 07/09 và 14/09 đều là tháng 10, dù ngày hoạt động M1 của họ có thể lệch 7 ngày? M1 có đồng nghĩa rolling 30 ngày không?

**Bài 13 — Weighted aggregation.** Cohort A 10 người, retained D7 8; cohort B 1.000 người, retained 200. Tính (a) trung bình tỷ lệ cohort, (b) tỷ lệ user-level gộp. Chúng khác vì sao?

**Bài 14 — Data lateness.** Event D7 của u05 có thật nhưng log chưa về snapshot. D7 gộp thay đổi từ bao nhiêu sang bao nhiêu? Có nên gọi đó là thay đổi hành vi người dùng không?

**Bài 15 — A/B và confounding.** Một giao diện mới được triển khai cùng ngày chiến dịch paid traffic mở rộng. Retention gộp D7 giảm 5 pp. Có thể kết luận giao diện làm retention giảm không? Đề xuất cách kiểm tra.

**Bài 16 — Bàn giao kết quả.** Soạn đoạn 5–7 câu cho stakeholder, nêu D1=50%, D7=58,33% (7/12), W1=83,33% (10/12), M1 cohort tháng 9=75%, cohort tháng 10 M1 còn partial và giới hạn kết luận.

### Đáp án tự đối chiếu

1. **Bài 1:** Một verified user được đưa vào cohort bởi signup/eligibility timestamp; D1 là **ít nhất một qualified activity** vào ngày UTC kế tiếp, distinct user, theo cửa sổ [đầu D1, đầu D2); cohort chỉ final khi cửa sổ khép, event-time và watermark đầy đủ, metric có version.
2. **Bài 2:** Không D7 exact vì không activity ở D7; **có W1** vì D8 thuộc D7–D13; **có return trong D1–D7** vì D2. Ba metric khác nhau.
3. **Bài 3:** Mỗi cohort D1 **2/4=50%**, gộp **8/16=50%**. Mẫu số là mọi user đủ điều kiện trong từng cohort đã mature, không chỉ active users.
4. **Bài 4:** D7 lần lượt **3/4=75%; 2/4=50%; 2/4=50%**. Cohort 09/11 mới bắt đầu ngày D7 lúc cutoff và chưa hoàn tất, nên NA. Gộp đúng **7/12≈58,33%**; gộp sai **7/16=43,75%**.
5. **Bài 5:** Cohort 07/09: u01–u04 (**4/4**). Cohort 14/09: u05,u07,u08 (**3/4**). Cohort 05/10: u09,u11,u12 (**3/4**). u03 hoạt động **D8** (nằm trong W1) nhưng không ở D7.
6. **Bài 6:** Tháng 9 M1 là tháng 10; u01,u02,u03,u05,u07,u08 quay lại ⇒ **6/8=75%** final. M1 của cohort tháng 10 là toàn tháng 11; cutoff 16/11 nên chưa đủ để final, dù đã thấy 3/4 user.
7. **Bài 7:** **Không.** D7 chỉ một ngày, W1 gồm bảy ngày trong tuần kế, nên W1 thường có nhiều cơ hội hoạt động hơn.
8. **Bài 8:** [D1,D7] có **u01,u02,u03,u04,u05,u06,u08,u09,u10,u12** = 10 user. W1 có **u01,u02,u03,u04,u05,u07,u08,u09,u11,u12** = 10 user. Hai tập khác: u06/u10 chỉ thuộc cửa sổ đầu, u07/u11 chỉ thuộc W1.
9. **Bài 9:** u01 vẫn chỉ **một user active D1** dù hai event. Retry D7 cùng event_id được dedupe. Push u16 ở D1 không nằm activity whitelist nên u16 **không retained D1**. User-day unique vẫn 55.
10. **Bài 10:** D1 diễn ra 10/11, kết thúc 11/11, đã đủ. D7 bắt đầu 16/11, chưa đủ. W1 từ 16/11 tới trước 23/11, chưa đủ.
11. **Bài 11:** Theo UTC calendar là **D1**; theo Asia/Ho_Chi_Minh cả hai rơi ngày 10/11 địa phương nên **D0**. Thời lượng thực là **15 phút**.
12. **Bài 12:** Cả hai đều signup tháng 09 nên M1 là **tháng 10**; ngày tương đối của hoạt động có thể khác vì signup không cùng ngày. **Không**, M1 calendar không bằng 30-day rolling.
13. **Bài 13:** Trung bình hai tỷ lệ \((80\%+20\%)/2=50\%\). Gộp theo user \((8+200)/(10+1000)=208/1010\approx20,59\%\). Cohort B lớn hơn nhiều nên weighted result gần B.
14. **Bài 14:** Thiếu u05 D7 → **6/12=50%**; khi backfill thành **7/12≈58,33%**. Đây là thay đổi completeness/snapshot, **không phải** hành vi mới.
15. **Bài 15:** **Không thể** kết luận giao diện gây giảm retention từ before/after gộp; paid mix, mùa vụ, eligibility, app version, tracking và thời gian theo dõi đều có thể đổi. Kiểm tra segment/standardized mix, maturity, logs và nếu khả thi dùng **A/B randomize theo user**, primary ITT và guardrails.
16. **Bài 16:** Ví dụ: “Theo định nghĩa activity retention của verified users và ngày lịch UTC, cohort giả định có 16 khách đăng ký ở bốn tuần. D1 đã đủ cửa sổ ở cả bốn cohort, có 8/16 khách quay lại, tương đương 50%. D7 chỉ mới đủ cửa sổ ở ba cohort cũ: 7/12=58,33%, không được dùng 16 làm mẫu số. W1 theo tuần lịch có 10/12=83,33%, cao hơn D7 vì chấp nhận hoạt động vào bất kỳ ngày nào trong cả tuần. M1 của cohort tháng 9 đạt 6/8=75% và đã final; M1 của cohort tháng 10 còn partial vào cutoff 16/11. Đây là dữ liệu giả định rất nhỏ, chưa cho phép suy luận nhân quả hay kết luận xu hướng thị trường; cần đối soát event completeness, mix cohort và guardrails trước quyết định.”

## 16. Checklist trước khi công bố retention D/W/M

### Cohort và activity

- [ ] Có **eligible cohort** độc lập với bảng event activity; không lọc bỏ người không quay lại.
- [ ] User ID/identity scope được chốt, cross-device policy và quyền riêng tư hợp lệ.
- [ ] Signup time zero lấy từ nguồn đáng tin; một user không bị duplicate cohort.
- [ ] Qualified activity whitelist có ý nghĩa sản phẩm, loại push/heartbeat/backend thụ động.
- [ ] One user × one calendar period được dedupe; các retry/event lặp không tăng retained users.
- [ ] Event-time, received-time, time zone và schema version rõ ràng.

### Định nghĩa kỳ thời gian

- [ ] Dk là **exact calendar day**, hay return-by-day/rolling? Tên metric nêu rõ.
- [ ] Wk là **calendar week** với week start chốt, hay rolling 7-day blocks?
- [ ] Mk là **calendar month** hay rolling 30 ngày? Không nhầm M1 với D30.
- [ ] Cửa sổ có biên trái/phải nhất quán; dùng khoảng nửa mở [start,end) khi phù hợp.
- [ ] Thời gian địa phương được chuyển đúng trước khi lấy ngày/tuần/tháng.
- [ ] Khi nhìn D1 và D7, biết chúng không nhất thiết lồng nhau.

### Maturity và QA

- [ ] Chỉ công bố ô final khi toàn bộ khoảng cần đo đã được theo dõi đủ.
- [ ] Phân biệt NA chưa đủ quan sát với **0% retention thật**.
- [ ] Số eligible user và n retained được lưu kèm từng cohort/horizon.
- [ ] Tổng cohort không bị thay đổi bởi JOIN activity; giữ người không active.
- [ ] Có đối soát event duplicate, cross-device, missing identity, clock skew.
- [ ] Có ingestion watermark và correction/backfill khi event đến muộn.
- [ ] Cửa sổ đã mature nhưng pipeline thiếu event không bị gọi là kết quả final.
- [ ] Heatmap có mask NA, thang màu cố định và chú thích cỡ mẫu.

### Diễn giải và ra quyết định

- [ ] Retention gộp dùng **tổng retained / tổng mature eligible**, không mặc định mean cohort rates.
- [ ] Không đọc cohort partial như cohort đã mature.
- [ ] Không gọi vắng D7 là churn vĩnh viễn.
- [ ] Không đọc activity retention như repeat booking/revenue retention.
- [ ] Khi so cohort/kênh, kiểm tra seasonality, acquisition mix và instrumentation.
- [ ] Với A/B, primary metric giữ randomization unit/ITT và pre-specified horizon.
- [ ] Có khoảng bất định, guardrails và kết luận có điều kiện.
- [ ] Bàn giao metric version, cutoff, thời gian, query/code và owner.

## Ghi nhớ

- **D1/D7** là hoạt động trong **ngày lịch cụ thể**; **W1** là hoạt động trong **tuần lịch tiếp theo**; **M1** là hoạt động trong **tháng lịch tiếp theo**. Đừng suy chúng cùng một cửa sổ.
- **Một user nhiều event vẫn chỉ là một retained user trong một kỳ.** Retention user-level khác số event, session hoặc booking.
- **D7 có thể cao hơn D1** vì các tập active exact-day không lồng nhau, và các cohort mature có thể khác nhau.
- **Maturity là điều kiện của mẫu số:** D7 cohort mới, W1 chưa khép và M1 tháng đang diễn ra phải hiển thị **NA**, không phải 0%.
- Trong ví dụ 16 user, **D1=8/16=50%**, **D7=7/12=58,33%** và **W1=10/12=83,33%** trên các cohort tương ứng đã mature.
- **M1 tháng 9=6/8=75% final**; cohort tháng 10 mới thấy **3/4 trong tháng 11** nhưng vẫn **partial**, không thể coi final.
- **Calendar W1 khác return within D1–D7**, kể cả khi hai tỷ lệ tình cờ bằng nhau.
- **Tổng retained / tổng eligible** là overall theo user; trung bình không trọng số các tỷ lệ cohort trả lời câu hỏi khác.
- **Timezone, event completeness, identity và activity whitelist** có thể thay đổi retention mà không có hành vi người dùng nào đổi.
- **Heatmap và correlation cohort chỉ mô tả**, không chứng minh tác động của một tính năng; cần A/B/quasi-experiment khi câu hỏi là causal impact.

Tư duy **“chốt cohort và qualified activity → chọn đơn vị/ngày-tuần-tháng đúng lịch → dedupe user-period → đánh dấu maturity theo từng cửa sổ → tính numerator/denominator đủ điều kiện → đối soát số liệu và heatmap → kiểm tra mix, late event và guardrails → diễn giải có giới hạn”** giúp người làm DATA_ANALYTICS đo giữ chân chính xác, thay vì biến người mới chưa đủ thời gian theo dõi thành khách bị mất.
