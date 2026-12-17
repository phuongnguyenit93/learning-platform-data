# Nhận diện hành vi gắn với giữ chân mà không vội suy ra nhân quả

Giả sử nhóm phân tích của nền tảng cho thuê thiết bị nhận thấy: trong những người đăng ký đã có đủ thời gian theo dõi, **52% người lưu một listing trong tuần đầu** có hoạt động trở lại ở tuần thứ tư, trong khi **30% người không lưu listing** quay lại. Chênh lệch **+22 điểm phần trăm** nghe rất hấp dẫn. Có nên lập tức triển khai pop-up buộc mọi khách lưu listing, rồi dự báo retention tăng thêm 22 điểm?

**Không.** Người có nhu cầu thuê rõ ràng có thể vừa muốn lưu thiết bị để so sánh, vừa có lý do quay lại. Kênh organic/paid và thiết bị mobile/desktop có thể mang những nhóm khách khác nhau. Khách tự chọn dùng một tính năng không giống một nhóm khách được **gán ngẫu nhiên** để dùng tính năng đó.

Bài **“Nhận diện hành vi gắn với giữ chân mà không vội suy ra nhân quả”** thuộc chương **Cohort và giữ chân** của học phần **DATA_ANALYTICS**. Học phần hướng tới việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trong bài này, trọng tâm là **đo liên hệ hành vi–retention đúng cohort, đúng cửa sổ, kiểm confounding và phân biệt kết quả quan sát với tác động của can thiệp**.

**Tất cả ID, sự kiện, ngày, mẫu số, ngưỡng và con số trong bài đều là giả định phục vụ học tập, không phải dữ liệu hay quy tắc sản phẩm thực tế của Rental App.** Ví dụ xuyên suốt sử dụng **600 tài khoản đăng ký mới**, tín hiệu **lưu listing trong ngày 0–6** và kết quả **có tìm kiếm chủ động ở ngày 28–34** tính từ đăng ký.

**Nguyên tắc:** quan sát thấy `P(retained | saved) > P(retained | not_saved)` là một **liên hệ thống kê**, chưa trả lời câu hỏi phản thực tế: “Nếu cùng một khách được tác động để lưu listing, khả năng quay lại có thay đổi không?”

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **cohort retention**, active engagement, signup, activation và hành vi dự báo.
2. Chốt **t0**, cohort entry, exposure window, outcome window, horizon và snapshot trưởng thành.
3. Tạo biến hành vi sớm và biến giữ chân **không bị leakage hoặc đảo chiều thời gian**.
4. Đếm retention đúng **unique user** thay vì cộng số events/sessions.
5. Tính tỷ lệ từng nhóm, **risk difference (điểm phần trăm), risk ratio và odds ratio** mà không gọi chúng là causal effect.
6. Phân tầng theo kênh và thiết bị tại signup; làm **direct standardization** với cùng phân bố mục tiêu.
7. Phác họa DAG, phát hiện **confounding, survivorship, immortal-time, reverse causation, collider, censoring và thiếu overlap**.
8. Dùng pandas để tạo event log mô phỏng có retry/traffic test/event ngoài cửa sổ và tái lập bảng user-level.
9. Viết SQL khung gắn hành vi tuần 1 và outcome tuần 4 vào **cùng signup cohort**.
10. Hiểu CI nhị thức, n nhỏ, kiểm nhiều hành vi và giới hạn của hồi quy/matching/IPW.
11. Phân biệt **association, prediction, mechanism** và **tác động của A/B test**, đặc biệt tác động của lời nhắc so với hành vi tự chọn.
12. Viết memo có số liệu, mẫu số, giới hạn suy luận và kế hoạch kiểm chứng.

## 2. Bốn câu hỏi nghe giống nhau nhưng khác nhau

| Câu hỏi | Loại câu hỏi | Công cụ phù hợp | Mức kết luận |
|---|---|---|---|
| Người lưu listing tuần đầu có quay lại tuần 4 nhiều hơn không? | **Liên hệ quan sát** | Cohort, tỷ lệ, phân tầng, standardization | “Hai nhóm có tỷ lệ khác nhau” |
| Nhóm nào nhiều khả năng quay lại tuần 4? | **Dự báo** | Model chỉ dùng feature trước outcome; temporal validation | “Mô hình dự đoán rủi ro” |
| Tại sao người có nhu cầu mạnh hay lưu listing? | **Cơ chế** | Nghiên cứu người dùng, behavior path, qualitative insights | “Giả thuyết giải thích” |
| Hiển thị lời nhắc lưu listing có làm retention thay đổi? | **Nhân quả của can thiệp** | A/B test ngẫu nhiên hoặc thiết kế nhân quả đáng tin | “Hiệu quả của lời nhắc” |

**Predictive feature quan trọng không nhất thiết là causal lever.** Một hành vi có thể rất hữu ích để phân khúc/dự báo, nhưng không trở thành “nút tăng retention” khi ép khách thực hiện.

Nếu câu hỏi là tác động của việc **khách tự lưu listing** chứ không phải tác động **lời nhắc**, độ khó tăng lên: hành vi tự lưu thường không được randomize. Ngay cả thử nghiệm lời nhắc cũng không tự nhận dạng tác động của riêng việc lưu.

### 2.1. Một ví dụ về cách dùng từ

- **Mô tả đúng:** “Trong cohort đã đủ thời gian, nhóm tự lưu listing có tỷ lệ hoạt động tuần 4 cao hơn nhóm không lưu.”
- **Diễn giải quá mức:** “Lưu listing giúp tăng retention 22 điểm.”
- **Khuyến nghị thận trọng:** “Hành vi lưu listing là một tín hiệu liên hệ với retention; kiểm thêm nhu cầu khách, cơ cấu kênh/thiết bị và thử nghiệm một can thiệp cụ thể.”

## 3. Hợp đồng đo lường retention xuyên suốt bài

Một phép so sánh chỉ đáng tin nếu trước hết định nghĩa đủ **ai, khi nào, hành vi nào và dữ liệu nào**.

| Thành phần | Quy tắc mô phỏng |
|---|---|
| Quần thể | **Tất cả 600 người có `account_created` hợp lệ** trong bốn cohort, production, non-internal, có `user_id` |
| Đơn vị phân tích | **Một người dùng duy nhất**; một hàng/user trong cohort |
| Điểm gốc `t0` | Timestamp của `account_created` hợp lệ |
| Cửa sổ hành vi sớm | **[t0, t0+7 ngày)**: ngày 0–6 |
| Tín hiệu `B=1` | ≥1 `rental_listing_saved` đúng semantic trong cửa sổ hành vi |
| Cửa sổ outcome | **[t0+28 ngày, t0+35 ngày)**: ngày 28–34 |
| Retention `R=1` | ≥1 `rental_search_submitted` chủ động trong outcome window |
| Enrollment | Bốn tuần bắt đầu **05/10, 12/10, 19/10, 26/10/2026** theo giờ Việt Nam |
| Cohort assignment | Tuần thứ Hai–Chủ nhật của signup, không phải tuần saved/returned |
| Timezone | `Asia/Ho_Chi_Minh`; phép so timestamp giữ timezone |
| Source | Account-created từ nguồn server đủ thẩm quyền; saved/search từ tracking có trigger đã duyệt |
| Snapshot | **02/12/2026 cuối ngày**, giả định đủ 35 ngày + **2 ngày ingest buffer** cho mọi signup thực sự có trong bộ mô phỏng |
| Loại trừ | Staging/internal/bot/ID rỗng; event retry không tạo hành động mới |
| Báo cáo | `retained_week4 / eligible_signups` theo tín hiệu và biến nền |

**Retention đang đo là engagement** (có tìm kiếm chủ động tuần 4). Nó **không tự đồng nghĩa** repeat booking, doanh thu quay lại, giữ gói thuê hay “tồn tại tài khoản”. Việc lựa chọn hành vi retained phải phản ánh câu hỏi giá trị sản phẩm.

### 3.1. Ranh giới thời gian nửa mở

Dùng ký hiệu toán học:

\[
\mathrm{saved\_week1}_i
=
1\{\exists e:\ e.user=i,\ e.name=\mathrm{saved},\
t_i\le t_e<t_i+7d\}.
\]

\[
\mathrm{retained\_week4}_i
=
1\{\exists e:\ e.user=i,\ e.name=\mathrm{search},\
t_i+28d\le t_e<t_i+35d\}.
\]

Một sự kiện vào đúng `t0+7d` **không** thuộc tuần đầu. Tương tự, tìm kiếm vào ngày 21 không thuộc tuần 4. Để theo “ngày lịch” thay vì từng khối 24 giờ cần định nghĩa ranh giới theo ngày địa phương và kiểm sự khác biệt timezone/DST; bài sử dụng **7×24 giờ từ t0**.

~~~mermaid
flowchart LR
    A["t0: signup\nkhóa cohort"] --> B["Ngày 0–6\nđo saved_week1"]
    B --> C["Ngày 7–27\nkhông dùng làm outcome"]
    C --> D["Ngày 28–34\nđo retained_week4"]
    D --> E["t0+35 ngày\n+ ingest buffer"]
~~~

### 3.2. Không điều kiện hóa lên việc “sống sót” tuần 1

Quần thể chính của bài là **mọi signup hợp lệ** đã đủ thời gian theo dõi, không phải chỉ khách “có đủ hành vi trong tuần đầu”. Người không lưu listing **vẫn ở mẫu số**; nếu lọc chỉ người đã mở app tuần 1, ta đang thay estimand và có thể tạo selection bias.

Một tài khoản mất consent/được xóa trước khi outcome đo xong không được âm thầm gán retained=0. Cần mô tả censoring và thực hiện chính sách bảo vệ dữ liệu phù hợp.

### 3.3. Cửa sổ trưởng thành

Để đo trọn ngày 28–34 của từng người, cần có dữ liệu ít nhất tới **t0+35 ngày**, rồi chừa độ trễ ingest/backfill đã được xác minh.

Trong bộ mô phỏng, tất cả signup chỉ vào bốn **ngày thứ Hai**. Người cuối đăng ký 26/10 lúc gần 11:00 giờ Việt Nam, nên cửa sổ outcome kết thúc 30/11, thêm buffer hai ngày là đủ trước khi khóa snapshot cuối 02/12.

**Không suy điều này cho người đăng ký ngày 01/11**: user đó cần theo dõi đến **06/12** theo t0+35 ngày rồi thêm lag. Một dashboard chỉ xét “tuần signup đã qua bốn tuần” rất dễ làm cohort cuối thấp giả.

## 4. Những đường dẫn gây nhầm lẫn nhân quả

### 4.1. Confounding vì nhu cầu từ trước

Người đang chuẩn bị thuê thiết bị có thể vừa lưu danh sách sớm, vừa quay lại khi tới ngày thuê. Nhu cầu sẵn có là **nguyên nhân chung tiềm năng**, ngay cả khi thao tác lưu không giúp họ quay lại.

~~~mermaid
flowchart LR
    C["Kênh tại signup"] --> B["B: lưu listing\nngày 0–6"]
    C --> R["R: tìm kiếm\nngày 28–34"]
    D["Thiết bị tại signup"] --> B
    D --> R
    U["Nhu cầu thuê / ý định từ trước\nchưa quan sát"] --> B
    U --> R
    B -. "Tác động cần KIỂM,\nkhông mặc định" .-> R
~~~

DAG này là **giả thuyết cấu trúc**, không phải sơ đồ nguyên nhân đã được chứng minh cho nền tảng thật. Nó yêu cầu hỏi **biến nào đã có trước hành vi**, biến nào là mediator, biến nào là collider và biến nào chưa đo.

### 4.2. Reverse causation và leakage

Sai: tính `ever_saved_35d` rồi dự báo/search retention tuần 4. Người quay lại tuần 4 có thêm cơ hội lưu listing **sau khi họ đã quay lại**. Hướng liên hệ có thể từ **return → save**, không phải save → return.

Giảm rủi ro bằng feature window **ngày 0–6** và outcome **ngày 28–34**. Tuy nhiên, thứ tự thời gian đúng **là điều kiện cần, không đủ** cho suy luận nhân quả.

### 4.3. Immortal-time bias

Sai: xếp nhóm “đã từng lưu trong 30 ngày” ngay từ signup. Khách phải được quan sát đủ lâu mới có cơ hội thuộc nhóm exposed. Nếu gán thời gian trước lần lưu cho exposed, các nhóm có cơ hội khác nhau.

Cách làm trong bài: cùng signup t0, **cửa sổ đo feature cố định**, freeze ở landmark ngày 7, outcome xảy ra sau. Nếu exposure là biến đổi theo thời gian và churn có thể xảy ra trong cửa sổ feature, cần phương pháp time-varying/target trial phù hợp; landmark đơn giản **không sửa mọi loại immortal-time bias**.

### 4.4. Selection và collider bias

Nếu chỉ xem “người đã checkout”, sự hiện diện tại checkout có thể chịu ảnh hưởng của nhu cầu và trải nghiệm UI. Chọn trên checkout (một biến hậu signup/hậu saved) có thể mở đường liên hệ giả giữa các yếu tố, hoặc thay đổi quần thể được hỏi.

**Không đưa tất cả biến sau saved vào hồi quy** chỉ vì chúng có predictive power. Một số có thể là **mediator** (một phần đường tác động), **collider** hoặc phản ánh chính outcome.

### 4.5. Censoring, mất theo dõi và tài khoản không đồng nhất

- User chưa tới ngày 35: outcome **chưa biết**, không phải 0.
- Người hủy consent: cần chính sách xóa và phân tích phù hợp, không đo lén.
- Mất log mobile ở tuần 4: không thể mặc định người dùng “không trở lại”.
- Account merge/split: một con người có thể chuyển ID, hoặc nhiều người dùng một tài khoản.
- Khác nguồn dữ liệu organic/paid: có thể tạo khác biệt **đo lường** thay vì hành vi.

Những vấn đề này phải được QA trước cả kiểm định thống kê.

## 5. Bảng dữ liệu mô phỏng: 8 tổ hợp

Hai biến nền được chốt tại signup:

- `channel_at_signup`: organic / paid.
- `device_at_signup`: desktop / mobile.

Tín hiệu `saved_week1` là hành vi trong tuần đầu, **không được gán ngẫu nhiên**. Outcome `retained_week4` là hành vi tìm kiếm trong ngày 28–34.

| Kênh | Thiết bị | Saved tuần 1 | Signup n | Retained tuần 4 | Retention |
|---|---|---|---:|---:|---:|
| organic | desktop | 1 | 120 | 72 | **60%** |
| organic | desktop | 0 | 60 | 30 | **50%** |
| organic | mobile | 1 | 80 | 40 | **50%** |
| organic | mobile | 0 | 40 | 16 | **40%** |
| paid | desktop | 1 | 30 | 12 | **40%** |
| paid | desktop | 0 | 90 | 27 | **30%** |
| paid | mobile | 1 | 20 | 6 | **30%** |
| paid | mobile | 0 | 160 | 32 | **20%** |
| **Tổng** | — | — | **600** | **235** | **39,17%** |

Bảng cố tình tạo một tín hiệu **+10 điểm phần trăm trong mỗi stratum channel×device**, nhưng **hai nhóm saved/unsaved có cơ cấu người khác nhau rất nhiều**. Đây là một tình huống dạy confounding và chuẩn hóa, **không phải dữ liệu sinh ngẫu nhiên từ một A/B test**.

### 5.1. Các tổng phải khớp

| Phân nhóm | Signup | Retained | Retention |
|---|---:|---:|---:|
| **Organic** | 300 | 158 | **52,67%** |
| **Paid** | 300 | 77 | **25,67%** |
| **Desktop** | 300 | 141 | **47,00%** |
| **Mobile** | 300 | 94 | **31,33%** |
| **Saved tuần 1** | 250 | 130 | **52,00%** |
| **Không saved tuần 1** | 350 | 105 | **30,00%** |
| **Toàn cohort** | **600** | **235** | **39,17%** |

Tổng 300+300 theo kênh, 300+300 theo thiết bị và 250+350 theo tín hiệu đều là **cùng 600 người**, không phải ba quần thể cộng lại.

## 6. Đo mức liên hệ thô đúng đơn vị

Ký hiệu \(B_i\in\{0,1\}\) là có lưu listing tuần 1 và \(R_i\in\{0,1\}\) là có hành vi tuần 4.

\[
\hat p_1=\hat P(R=1\mid B=1)
=\frac{130}{250}=\boxed{52\%}.
\]

\[
\hat p_0=\hat P(R=1\mid B=0)
=\frac{105}{350}=\boxed{30\%}.
\]

**Chênh lệch tuyệt đối quan sát (risk difference):**

\[
RD_{\mathrm{observed}}=\hat p_1-\hat p_0
=0.52-0.30=\boxed{22\ \text{điểm phần trăm}}.
\]

**Tỷ số tỷ lệ quan sát (risk ratio):**

\[
RR_{\mathrm{observed}}=
\frac{0.52}{0.30}
\approx\boxed{1.733}.
\]

**Odds ratio:**

\[
OR_{\mathrm{observed}}=
\frac{130/120}{105/245}
\approx\boxed{2.528}.
\]

| Saved tuần 1 | Week4 retained | Week4 không retained | Tổng |
|---|---:|---:|---:|
| Có | 130 | 120 | 250 |
| Không | 105 | 245 | 350 |
| **Tổng** | **235** | **365** | **600** |

**Đừng nói “tăng 22%” khi nghĩa là 22 điểm phần trăm.** Tăng tương đối từ 30% lên 52% là \((52-30)/30=73,33\%\), nhưng **cả mức tương đối lẫn tuyệt đối đều là liên hệ quan sát**, không phải uplift nếu ép user lưu.

## 7. Phân tầng theo kênh trước khi kể chuyện

Nhóm saved có **200/250=80% organic**, nhóm unsaved chỉ có **100/350≈28,57% organic**. Organic cũng có retention gộp cao hơn paid.

| Kênh | Saved retained / n | Saved retention | Unsaved retained / n | Unsaved retention |
|---|---:|---:|---:|---:|
| Organic | 112/200 | **56,00%** | 46/100 | **46,00%** |
| Paid | 18/50 | **36,00%** | 59/250 | **23,60%** |

**Tín hiệu còn dương trong mỗi kênh**, nhưng mức chênh gộp +22 pp pha trộn cả **sự khác nhau của tỷ lệ trong nhóm** với **cơ cấu traffic organic/paid không tương đương**.

Organic có thể mang người đã chủ động tìm thuê, còn paid gồm nhiều người xem thử. Đây là **cơ chế gây nhiễu khả dĩ**, không khẳng định kênh tự gây retention.

## 8. Phân tầng theo thiết bị và hai biến nền

### 8.1. Thiết bị signup

| Thiết bị | Saved retained/n | Tỷ lệ | Unsaved retained/n | Tỷ lệ |
|---|---:|---:|---:|---:|
| Desktop | 84/150 | **56,00%** | 57/150 | **38,00%** |
| Mobile | 46/100 | **46,00%** | 48/200 | **24,00%** |

Nhóm saved cũng có tỷ trọng desktop cao hơn unsaved. Trải nghiệm trên thiết bị, tốc độ mạng, nhu cầu sản phẩm và thành phần kênh có thể cùng ảnh hưởng hành vi lưu và quay lại.

### 8.2. Bốn stratum channel×device

| Kênh × thiết bị | Saved | Unsaved | Chênh bên trong |
|---|---:|---:|---:|
| Organic × desktop | 72/120=60% | 30/60=50% | **+10 pp** |
| Organic × mobile | 40/80=50% | 16/40=40% | **+10 pp** |
| Paid × desktop | 12/30=40% | 27/90=30% | **+10 pp** |
| Paid × mobile | 6/20=30% | 32/160=20% | **+10 pp** |

Mọi cell đều có **hai mức tín hiệu**, nhưng cell paid/mobile/saved chỉ **20 người**, nên không nên phóng đại độ chính xác. Chênh +10 pp vẫn là association trong nhóm; **nhu cầu thuê chưa đo có thể khác nhau giữa saved và unsaved ngay trong cùng một stratum**.

## 9. Chuẩn hóa cùng một cơ cấu channel×device

Để tách tác động của **khác nhau về mix quan sát được** khỏi sự khác biệt retention bên trong từng stratum, có thể tính tỷ lệ chuẩn hóa trên **cùng bộ trọng số tham chiếu**.

| Stratum | Tổng signup | Trọng số trên 600 |
|---|---:|---:|
| Organic × desktop | 180 | **30%** |
| Organic × mobile | 120 | **20%** |
| Paid × desktop | 120 | **20%** |
| Paid × mobile | 180 | **30%** |
| **Tổng** | **600** | **100%** |

Với \(s\) là stratum, \(w_s=N_s/600\), \(p_{b,s}\) là tỷ lệ trong nhóm signal \(B=b\):

\[
\hat p_b^{std}=\sum_s w_s\hat p_{b,s}.
\]

Nhóm saved:

\[
0.3(0.60)+0.2(0.50)+0.2(0.40)+0.3(0.30)
=\boxed{45\%}.
\]

Nhóm unsaved:

\[
0.3(0.50)+0.2(0.40)+0.2(0.30)+0.3(0.20)
=\boxed{35\%}.
\]

Vì thế:

\[
RD^{std}_{observed}=45\%-35\%
=\boxed{10\ \text{điểm phần trăm}}.
\]

**So sánh:** chênh thô **22 pp**, chênh chuẩn hóa theo **channel×device** **10 pp**. Con số chuẩn hóa mô tả hai nhóm nếu đặt lên cùng cơ cấu nền **đã đo được**; nó **không** chứng minh save gây tăng retention 10 pp. Các confounder chưa đo như nhu cầu, lịch thuê dự kiến, ngân sách và sản phẩm sẵn hàng vẫn có thể tồn tại.

### 9.1. Positivity và điều kiện áp dụng

Muốn chuẩn hóa theo một stratum, cần có **cả saved và unsaved trong stratum**. Nếu không có người saved trong nhóm paid/mobile, \(p_{1,s}\) không quan sát được; **không điền 0**. Cần kiểm positivity, cell nhỏ, các giả định ngoại suy và chính sách gộp nhóm.

Đừng chọn một bộ trọng số sau khi xem tỷ lệ chỉ để tạo kết quả ưa thích; **quần thể mục tiêu và trọng số phải có lý do nghiệp vụ**.

## 10. Cohort signup theo thời gian

Trong bộ mô phỏng, người của mỗi cell được gán lần lượt vào bốn thứ Hai. Mọi outcome là tìm kiếm trong **ngày 28–34 tính từ t0 cá nhân**, không phải “bất kỳ tìm kiếm nào trong cùng tháng”.

| Tuần signup | Signups | Saved tuần 1 | Saved và retained | Retained tuần 4 | Tỷ lệ chung |
|---|---:|---:|---:|---:|---:|
| **05/10/2026** | 151 | 63 | 33 | 60 | **39,74%** |
| **12/10/2026** | 151 | 63 | 33 | 60 | **39,74%** |
| **19/10/2026** | 149 | 62 | 32 | 58 | **38,93%** |
| **26/10/2026** | 149 | 62 | 32 | 57 | **38,26%** |
| **Tổng** | **600** | **250** | **130** | **235** | **39,17%** |

**Không kết luận retention đang giảm thật** chỉ vì bốn con số giả định giảm nhẹ. Phân bổ được thiết kế để đối soát; không có sampling hoặc thí nghiệm và chưa kiểm seasonality.

Một user đăng ký 05/10 rồi tìm kiếm 02/11 có thể được ghi retained tuần 4, còn user đăng ký 26/10 và tìm kiếm 02/11 mới ở ngày 7. **Cùng ngày calendar nhưng tuổi tài khoản khác nhau.** Cohort retention cần theo **age relative to signup**, không lấy tổng search trong một tuần làm tử số cho mọi cohort.

## 11. Thực hành pandas: tạo bảng tổng hợp và xác minh con số

Đoạn mã sử dụng **pandas, NumPy** và dữ liệu tự tạo, không tải CSV, không gọi API và không truy cập số liệu sản phẩm. Các assertion là **kỳ vọng của dữ liệu mô phỏng**, chưa phải báo cáo thực thi code trong môi trường sản xuất.

### 11.1. Khai báo tám cell

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"

plan = pd.DataFrame(
    [
        ("organic", "desktop", 1, 120, 72),
        ("organic", "desktop", 0,  60, 30),
        ("organic", "mobile",  1,  80, 40),
        ("organic", "mobile",  0,  40, 16),
        ("paid",    "desktop", 1,  30, 12),
        ("paid",    "desktop", 0,  90, 27),
        ("paid",    "mobile",  1,  20,  6),
        ("paid",    "mobile",  0, 160, 32),
    ],
    columns=["channel", "device", "saved", "n", "retained"],
)

assert len(plan) == 8
assert (plan["n"] > 0).all()
assert (plan["retained"] <= plan["n"]).all()
assert plan[["n", "retained"]].sum().to_dict() == {
    "n": 600, "retained": 235,
}

saved_summary = (
    plan.groupby("saved")
    .agg(n=("n", "sum"), retained=("retained", "sum"))
)
saved_summary["rate"] = (
    saved_summary["retained"] / saved_summary["n"]
)

assert saved_summary.loc[1, ["n", "retained"]].to_dict() == {
    "n": 250, "retained": 130,
}
assert saved_summary.loc[0, ["n", "retained"]].to_dict() == {
    "n": 350, "retained": 105,
}
assert np.isclose(saved_summary.loc[1, "rate"], .52)
assert np.isclose(saved_summary.loc[0, "rate"], .30)

print(saved_summary)
~~~

**Bảng aggregate chưa chứng minh nguồn event hợp lệ.** Không biết trong từng nhóm có event ngoài cửa sổ, duplicate delivery hoặc ID thiếu hay không. Phần tiếp theo tạo một dòng cho mỗi **logical event** để kiểm tầng đo lường.

## 12. Tạo event log có retry và các trường hợp sai thời gian

### 12.1. Event definitions

- `account_created`: xác định thời điểm signup từ nguồn server có thẩm quyền.
- `rental_listing_saved`: hành vi **lưu thành công**, không phải click nút nhưng API lỗi.
- `rental_search_submitted`: khách **chủ động gửi yêu cầu tìm kiếm**; không phải thông báo server gửi.
- `notification_delivered`: sự kiện marketing có thể hợp lệ nhưng **không đủ điều kiện retained** theo bài.

Tình huống kiểm thử cố ý gồm:

1. **2 retries** cùng `event_id`, khác `received_at` nhưng không tạo hành động mới.
2. Một saved ở **ngày thứ 9** của user không lưu tuần đầu.
3. Một search ở **ngày thứ 21** của user không trở lại tuần 4.
4. Một notification ở ngày 29 không chứng minh active.
5. Một signup staging và một signup internal cần loại khỏi population.

Do đó:

\[
600\text{ signup}+250\text{ saved}+235\text{ W4 search}
=\boxed{1085\text{ logical core events}}.
\]

Thêm 5 logical noise events và 2 duplicate deliveries tạo **1092 raw deliveries**. Sau dedupe còn **1090 logical events**; loại staging/internal còn **1088 logical production non-internal events**. Chỉ **250 saved** và **235 returned** được tính trong đúng windows.

### 12.2. Sinh 600 signup và hành vi

~~~python
records = []
edge_case_users = {}

BASE = pd.Timestamp("2026-10-05T10:00:00+07:00")


def emit(
    uid, name, when, channel=None, device=None,
    environment="production", is_internal=False,
    source="client",
):
    """
    Sinh event cho bài tập.
    ID tăng dần chỉ để đối soát; KHÔNG dùng production.
    """
    row = {
        "event_id": f"event_{len(records)+1:05d}",
        "user_id": uid,
        "event_name": name,
        "occurred_at": when,
        "received_at": when + pd.Timedelta(minutes=2),
        "channel": channel,
        "device": device,
        "environment": environment,
        "is_internal": is_internal,
        "source": source,
    }
    records.append(row)
    return row


next_id = 1

for cell in plan.itertuples(index=False):
    for i in range(cell.n):
        uid = f"user_{next_id:04d}"
        next_id += 1

        t0 = (
            BASE
            + pd.Timedelta(days=7*(i % 4))
            + pd.Timedelta(minutes=i//4)
        )

        emit(
            uid, "account_created", t0,
            cell.channel, cell.device,
            source="server",
        )

        if cell.saved == 1:
            emit(
                uid, "rental_listing_saved",
                t0 + pd.Timedelta(days=2),
                cell.channel, cell.device,
            )

        if i < cell.retained:
            emit(
                uid, "rental_search_submitted",
                t0 + pd.Timedelta(days=29),
                cell.channel, cell.device,
            )

        # Ba user paid/mobile/unsaved không có W4 return.
        if (
            cell.channel == "paid"
            and cell.device == "mobile"
            and cell.saved == 0
            and i in (70, 71, 72)
        ):
            edge_case_users[i] = (uid, t0)

assert next_id == 601
assert len(records) == 1085
assert sorted(edge_case_users) == [70, 71, 72]
~~~

Người dùng được đặt ID `user_0001`…`user_0600` **không mã hóa saved hay retained trong ID**. Đây là điểm quan trọng khi tạo bài tập về leakage: không lấy nhãn outcome từ cấu trúc user ID hoặc thứ tự dữ liệu vào model.

### 12.3. Năm sự kiện ngoài hợp đồng đo chính

~~~python
uid70, t70 = edge_case_users[70]
uid71, t71 = edge_case_users[71]
uid72, t72 = edge_case_users[72]

emit(
    uid70, "rental_listing_saved",
    t70 + pd.Timedelta(days=9),
    "paid", "mobile",
)

emit(
    uid71, "rental_search_submitted",
    t71 + pd.Timedelta(days=21),
    "paid", "mobile",
)

emit(
    uid72, "notification_delivered",
    t72 + pd.Timedelta(days=29),
    "paid", "mobile", source="server",
)

emit(
    "qa_001", "account_created",
    BASE + pd.Timedelta(days=7),
    "paid", "mobile",
    environment="staging", source="server",
)

emit(
    "staff_001", "account_created",
    BASE + pd.Timedelta(days=7),
    "organic", "desktop",
    is_internal=True, source="server",
)

assert len(records) == 1090
~~~

Các event ở ngày 9 và 21 là **hành vi hợp lệ về mặt bản ghi**, nhưng **không nằm trong cửa sổ đo tương ứng**. Không xóa dữ liệu gốc; chỉ không đưa chúng vào feature/outcome cụ thể.

### 12.4. Nhận lại cùng event do retry

~~~python
first_saved = next(
    e for e in records
    if e["event_name"] == "rental_listing_saved"
)

first_return = next(
    e for e in records
    if e["event_name"] == "rental_search_submitted"
)

for original in (first_saved, first_return):
    retry = original.copy()
    retry["received_at"] = (
        original["received_at"]
        + pd.Timedelta(minutes=10)
    )
    records.append(retry)

raw = pd.DataFrame(records)

raw["occurred_at"] = pd.to_datetime(
    raw["occurred_at"], utc=True
)
raw["received_at"] = pd.to_datetime(
    raw["received_at"], utc=True
)

assert len(raw) == 1092
assert raw["event_id"].nunique() == 1090
assert raw["event_id"].duplicated().sum() == 2
~~~

`received_at` trong mô phỏng được gán bằng code; ở nguồn production thực nó cần được ghi bởi collector, không mặc nhiên tin timestamp thiết bị. `event_id` phải ổn định qua retry và duy nhất theo phạm vi hợp đồng.

## 13. Kiểm integrity, dedupe và lọc quần thể

### 13.1. Hai deliveries cùng ID có thật là cùng logical event?

Trước khi giữ bản nhận sớm nhất, kiểm xem có **same event_id với thông tin nghiệp vụ khác nhau** hay không. Nếu có, phải quarantine/điều tra thay vì chọn tùy tiện một payload.

~~~python
business_fields = [
    "user_id", "event_name", "occurred_at",
    "channel", "device",
    "environment", "is_internal", "source",
]

conflicting = (
    raw.groupby("event_id")[business_fields]
    .nunique(dropna=False)
    .gt(1)
    .any(axis=1)
)

assert not conflicting.any()

logical = (
    raw.sort_values(["received_at", "event_id"])
    .drop_duplicates("event_id", keep="first")
    .copy()
)

assert len(logical) == 1090
assert logical["event_id"].is_unique
~~~

### 13.2. Giữ production, non-internal và ID hợp lệ

~~~python
clean = logical.loc[
    logical["environment"].eq("production")
    & ~logical["is_internal"]
    & logical["user_id"].notna()
    & logical["user_id"].ne("")
].copy()

assert len(clean) == 1088

assert (
    clean.loc[
        clean["event_name"].eq("account_created"),
        "source",
    ].eq("server")
).all()
~~~

Nguồn thực tế có thể còn bot, QA account, ID merge, consent, multi-tenant hoặc khác schema version. Phải bổ sung filter theo chính sách thật; **không tự lấy bộ lọc ví dụ làm định nghĩa production**.

### 13.3. Data lineage

Quy trình mẫu:

~~~mermaid
flowchart TD
    A["1092 raw deliveries"] --> B["Kiểm cùng event_id có payload conflict"]
    B --> C["1090 logical events sau retry dedupe"]
    C --> D["1088 production non-internal events"]
    D --> E["600 user signup t0"]
    E --> F["Lưu listing trong 0–6 ngày?"]
    E --> G["Tìm kiếm trong 28–34 ngày?"]
    F --> H["Một hàng/user: B và R"]
    G --> H
    H --> I["Phân tầng/chuẩn hóa và báo giới hạn"]
~~~

**Khử retry khác với khử nhiều hành vi thật cùng người.** Nếu một user lưu hai listing, vẫn có hai logical events và chỉ **một cờ saved_week1=1** cho câu hỏi nhị phân này.

## 14. Tạo user cohort với thời gian gốc đúng

### 14.1. Một signup trên mỗi user

~~~python
signups = (
    clean.loc[
        clean["event_name"].eq("account_created")
    ]
    .sort_values(["occurred_at", "event_id"])
)

assert len(signups) == 600
assert signups["user_id"].is_unique

cohort = signups[[
    "user_id", "occurred_at", "channel", "device"
]].rename(columns={
    "occurred_at": "signed_up_at",
    "channel": "channel_at_signup",
    "device": "device_at_signup",
}).copy()

local_day = (
    cohort["signed_up_at"]
    .dt.tz_convert(TZ)
    .dt.floor("D")
)

cohort["cohort_week"] = (
    local_day
    - pd.to_timedelta(local_day.dt.weekday, unit="D")
)

assert len(cohort) == 600
assert cohort["user_id"].nunique() == 600
assert cohort["cohort_week"].nunique() == 4
~~~

Đối với account bị merge/split hoặc tạo lại, cần chính sách identity riêng. Trong mô phỏng mỗi người có đúng một signup; không suy đó là đúng với mọi kho log.

### 14.2. Maturity theo từng timestamp

~~~python
as_of = pd.Timestamp(
    "2026-12-02T23:59:59+07:00"
).tz_convert("UTC")

cohort["fully_observed"] = (
    cohort["signed_up_at"]
    + pd.Timedelta(days=35)
    + pd.Timedelta(days=2)
    <= as_of
)

assert cohort["fully_observed"].all()
~~~

Kết quả check trên chỉ chứng minh **đã qua đủ thời gian theo giả định**, không tự chứng minh source không mất log hoặc user còn consent; cần **watermark/heartbeat/data completeness** độc lập khi dùng dữ liệu thật.

## 15. Đóng băng feature và outcome ở đúng cửa sổ

### 15.1. Nối event với t0 của chính user

~~~python
joined = clean.merge(
    cohort[["user_id", "signed_up_at"]],
    on="user_id",
    how="inner",
    validate="many_to_one",
)

joined["age"] = (
    joined["occurred_at"] - joined["signed_up_at"]
)

feature_mask = (
    joined["event_name"].eq("rental_listing_saved")
    & joined["age"].ge(pd.Timedelta(0))
    & joined["age"].lt(pd.Timedelta(days=7))
)

outcome_mask = (
    joined["event_name"].eq("rental_search_submitted")
    & joined["age"].ge(pd.Timedelta(days=28))
    & joined["age"].lt(pd.Timedelta(days=35))
)

saved_users = set(
    joined.loc[feature_mask, "user_id"]
)
returned_users = set(
    joined.loc[outcome_mask, "user_id"]
)

cohort["saved_week1"] = (
    cohort["user_id"].isin(saved_users).astype(int)
)
cohort["retained_week4"] = (
    cohort["user_id"].isin(returned_users).astype(int)
)

assert cohort["saved_week1"].sum() == 250
assert cohort["retained_week4"].sum() == 235
assert len(cohort) == 600
assert uid70 not in saved_users
assert uid71 not in returned_users
assert uid72 not in returned_users
~~~

Câu lệnh `EXISTS` hoặc `.isin(set_of_users)` biến nhiều events thành một **cờ 0/1 trên mỗi user**. Không gọi `COUNT(event_id)` là retention, và không dùng hành vi ngoài outcome window.

### 15.2. Vì sao không dùng saved count liên tục ở đây?

Một người lưu ba listing sẽ có saved count =3 nhưng `saved_week1=1`. Nếu muốn phân tích tác động của **cường độ** lưu:

- Cần chốt nhóm 0, 1, 2–3, 4+ trước khi xem outcome.
- Kiểm cơ hội tương tác: người xem nhiều listing có nhiều cơ hội lưu.
- Kiểm thời gian trước outcome và đủ follow-up.
- Không tự coi mỗi lần lưu là một “liều can thiệp” tương đương.
- Vẫn cần xem confounding và những người không có chức năng lưu.

## 16. Đối soát bảng user-level về đúng tám cell

~~~python
observed = (
    cohort.groupby(
        [
            "channel_at_signup",
            "device_at_signup",
            "saved_week1",
        ],
        as_index=False,
    )
    .agg(
        n=("user_id", "size"),
        retained=("retained_week4", "sum"),
    )
)

expected = plan.rename(columns={
    "channel": "channel_at_signup",
    "device": "device_at_signup",
    "saved": "saved_week1",
}).copy()

group_keys = [
    "channel_at_signup",
    "device_at_signup",
    "saved_week1",
]

actual_sorted = (
    observed.sort_values(group_keys).reset_index(drop=True)
)
expected_sorted = (
    expected.sort_values(group_keys).reset_index(drop=True)
)

pd.testing.assert_frame_equal(
    actual_sorted,
    expected_sorted,
    check_dtype=False,
)

assert observed["n"].sum() == 600
assert observed["retained"].sum() == 235

print(observed.to_string(index=False))
~~~

Nếu tổng user theo channel, device hoặc saved **không quy về 600**, có thể các nhóm chồng lấn do lấy device của từng event thay vì device signup, identity bị đổi, hoặc join fanout. Không dùng kết quả phân tích khi còn lỗi grain.

## 17. Tính association thô trên user-level

~~~python
summary = (
    cohort.groupby("saved_week1")
    .agg(
        n=("user_id", "size"),
        retained=("retained_week4", "sum"),
    )
)

summary["rate"] = (
    summary["retained"] / summary["n"]
)

rate_saved = float(summary.loc[1, "rate"])
rate_unsaved = float(summary.loc[0, "rate"])

raw_difference = rate_saved - rate_unsaved
observed_risk_ratio = rate_saved / rate_unsaved
observed_odds_ratio = (
    (130/120) / (105/245)
)

assert np.isclose(rate_saved, .52)
assert np.isclose(rate_unsaved, .30)
assert np.isclose(raw_difference, .22)
assert np.isclose(observed_risk_ratio, 52/30)
assert np.isclose(observed_odds_ratio, 2.5277777777778)

print(summary)
print("Difference (pp):", 100*raw_difference)
print("RR:", observed_risk_ratio)
print("OR:", observed_odds_ratio)
~~~

Trong code, nên đặt tên **`observed_difference`** thay vì `causal_effect`. Từ ngữ kỹ thuật cũng là cách ngăn số liệu được sử dụng quá bằng chứng.

## 18. Standardization tự chứa bằng pandas

### 18.1. Tính rate theo từng stratum

~~~python
rows = []

for (channel, device), group in cohort.groupby(
    ["channel_at_signup", "device_at_signup"]
):
    levels = group.groupby("saved_week1")[
        "retained_week4"
    ].agg(["size", "sum"])

    assert set(levels.index) == {0, 1}

    p0 = levels.loc[0, "sum"] / levels.loc[0, "size"]
    p1 = levels.loc[1, "sum"] / levels.loc[1, "size"]

    rows.append({
        "channel": channel,
        "device": device,
        "n_total": len(group),
        "weight": len(group)/len(cohort),
        "p_saved": p1,
        "p_unsaved": p0,
        "within_pp": 100*(p1-p0),
    })

strata = pd.DataFrame(rows)

std_saved = (
    strata["weight"] * strata["p_saved"]
).sum()

std_unsaved = (
    strata["weight"] * strata["p_unsaved"]
).sum()

std_difference = std_saved - std_unsaved

assert np.isclose(strata["weight"].sum(), 1.0)
assert np.allclose(
    strata["within_pp"].to_numpy(), 10.0
)
assert np.isclose(std_saved, .45)
assert np.isclose(std_unsaved, .35)
assert np.isclose(std_difference, .10)

print(strata.to_string(index=False))
print("Standardized difference (pp):",
      100*std_difference)
~~~

Mức chênh trong từng stratum đều 10 pp do dữ liệu sinh có chủ đích. **Standardization chỉ điều chỉnh được mix channel/device đã đo**; nếu ý định thuê không quan sát được ảnh hưởng cả saving và retention, **10 pp vẫn không được coi là causal effect**.

### 18.2. Không ép cell rỗng thành 0%

Code có `assert set(levels.index)=={0,1}` để đảm bảo **positivity** trong bốn stratum của bài. Trong sản phẩm thật nếu một cell không có saved, `p_saved` là **không ước lượng được**, không phải 0. Cần review overlap và phạm vi quần thể đích, không “điền cho đẹp”.

## 19. Bảng retention theo tuần signup

~~~python
week_agg = (
    cohort.groupby("cohort_week", as_index=False)
    .agg(
        n=("user_id", "size"),
        saved=("saved_week1", "sum"),
        retained=("retained_week4", "sum"),
    )
)

both = (
    cohort.assign(
        saved_and_retained=(
            cohort["saved_week1"]
            * cohort["retained_week4"]
        )
    )
    .groupby("cohort_week")["saved_and_retained"]
    .sum()
    .reset_index()
)

by_week = (
    week_agg.merge(
        both, on="cohort_week",
        validate="one_to_one",
    )
    .sort_values("cohort_week")
)

assert by_week[[
    "n", "saved", "saved_and_retained", "retained",
]].values.tolist() == [
    [151, 63, 33, 60],
    [151, 63, 33, 60],
    [149, 62, 32, 58],
    [149, 62, 32, 57],
]

by_week["retention_rate"] = (
    by_week["retained"] / by_week["n"]
)

print(by_week.to_string(index=False))
~~~

Khi so cohort tuần, đừng dùng ngày signup **trong một tuần** như một mốc giống hệt nhau cho mọi người. Mỗi user có **t0 riêng** và outcome window riêng; nhóm theo tuần chỉ để trình bày sau khi đã tính đúng cờ cho từng user.

## 20. SQL minh họa: landmark và EXISTS

Ví dụ **PostgreSQL** dưới đây giả định bảng `analytics.product_events_clean` đã validate, dedupe `event_id`, chuẩn hóa timestamp UTC và lọc theo quyền dữ liệu. Không chạy trực tiếp trên raw log chưa đủ QA.

~~~sql
WITH eligible AS (
    SELECT
        user_id,
        event_name,
        occurred_at,
        channel,
        device
    FROM analytics.product_events_clean
    WHERE environment = 'production'
      AND is_internal IS FALSE
      AND user_id IS NOT NULL
      AND user_id <> ''
      AND event_name IN (
          'account_created',
          'rental_listing_saved',
          'rental_search_submitted'
      )
),
signups AS (
    SELECT DISTINCT ON (user_id)
        user_id,
        occurred_at AS signed_up_at,
        channel AS channel_at_signup,
        device AS device_at_signup
    FROM eligible
    WHERE event_name = 'account_created'
      AND occurred_at >=
          TIMESTAMPTZ '2026-10-04 17:00:00+00'
      AND occurred_at <
          TIMESTAMPTZ '2026-11-01 17:00:00+00'
    ORDER BY user_id, occurred_at
),
matured AS (
    SELECT *
    FROM signups
    WHERE signed_up_at
              + INTERVAL '35 days'
              + INTERVAL '2 days'
          <= TIMESTAMPTZ '2026-12-02 16:59:59+00'
),
user_flags AS (
    SELECT
        s.user_id,
        s.channel_at_signup,
        s.device_at_signup,
        s.signed_up_at,
        EXISTS (
            SELECT 1
            FROM eligible e
            WHERE e.user_id = s.user_id
              AND e.event_name = 'rental_listing_saved'
              AND e.occurred_at >= s.signed_up_at
              AND e.occurred_at <
                  s.signed_up_at + INTERVAL '7 days'
        ) AS saved_week1,
        EXISTS (
            SELECT 1
            FROM eligible e
            WHERE e.user_id = s.user_id
              AND e.event_name = 'rental_search_submitted'
              AND e.occurred_at >=
                  s.signed_up_at + INTERVAL '28 days'
              AND e.occurred_at <
                  s.signed_up_at + INTERVAL '35 days'
        ) AS retained_week4
    FROM matured s
)
SELECT
    channel_at_signup,
    device_at_signup,
    saved_week1,
    COUNT(*) AS n_signups,
    COUNT(*) FILTER (WHERE retained_week4)
        AS n_retained_week4,
    COUNT(*) FILTER (WHERE retained_week4)::numeric
        / NULLIF(COUNT(*), 0) AS retention_rate
FROM user_flags
GROUP BY
    channel_at_signup,
    device_at_signup,
    saved_week1
ORDER BY
    channel_at_signup,
    device_at_signup,
    saved_week1;
~~~

**Cần hiểu giới hạn:**

- `EXISTS` giúp có 0/1 từng user, không cộng các events lặp.
- `channel_at_signup` và `device_at_signup` là **biến nền trước feature**.
- Khoảng UTC enrollment tương ứng **05/10 00:00 tới trước 02/11 00:00 giờ Việt Nam**. Bộ mô phỏng có signup **chỉ bốn thứ Hai** trong khoảng này.
- Snapshot UTC tương ứng cuối **02/12 giờ Việt Nam**.
- `INTERVAL`, `DISTINCT ON` và `FILTER` đặc trưng PostgreSQL; hệ quản trị khác cần chỉnh.
- Nếu mất log/consent, không có quyền tự gán `retained_week4=false`.
- Không có biến đủ để kết luận **causality**, dù query tính rất chính xác.

## 21. Độ bất định không tự xóa confounding

### 21.1. Wilson interval cho một tỷ lệ retention

Nếu xem người dùng như những quan sát nhị phân trong một mô hình lấy mẫu phù hợp, có thể báo **Wilson 95% CI** cho từng tỷ lệ.

Với \(x\) người retained, \(n\) người đủ điều kiện, \(\hat p=x/n\) và \(z\approx1.96\):

\[
\mathrm{center}=\frac{\hat p+z^2/(2n)}{1+z^2/n},
\]

\[
\mathrm{halfwidth}=
\frac{z\sqrt{\hat p(1-\hat p)/n+z^2/(4n^2)}}
{1+z^2/n}.
\]

CI của saved 130/250 hay unsaved 105/350 chỉ nói về **độ bất định thống kê của tỷ lệ trong mô hình giả định**. Nó **không biến khác biệt 22 pp thành hiệu quả nhân quả**. Nhiễu do motivation, acquisition, measurement/censoring hoặc selection vẫn có thể lớn hơn sai số ngẫu nhiên.

~~~python
from math import sqrt


def wilson_interval(x, n, z=1.95996398454):
    if n <= 0 or not (0 <= x <= n):
        return (np.nan, np.nan)

    p = x/n
    denom = 1 + z*z/n
    center = (p + z*z/(2*n))/denom
    halfwidth = (
        z*sqrt(
            p*(1-p)/n + z*z/(4*n*n)
        ) / denom
    )
    return center-halfwidth, center+halfwidth


for saved, row in summary.iterrows():
    low, high = wilson_interval(
        int(row["retained"]),
        int(row["n"]),
    )
    print(
        "saved_week1:", saved,
        "retained/n:", int(row["retained"]), "/", int(row["n"]),
        "95% Wilson:", round(low, 3), round(high, 3),
    )
~~~

**Giới hạn:** các user trong một chiến dịch, một gia đình thuê chung hoặc cùng thị trường có thể không độc lập; cần phương pháp suy luận phù hợp với sampling/cluster. Không dùng việc hai CI riêng chồng nhau hay không chồng nhau như một phép kiểm chênh lệch hoàn chỉnh.

### 21.2. Chênh lệch cần được kiểm đúng ước lượng

Nếu kiểm khác biệt saved−unsaved, khoảng tin cậy của **chênh lệch tỷ lệ** cần được ước lượng trực tiếp bằng phương pháp phù hợp; không lấy một đầu CI nhóm A trừ một đầu CI nhóm B rồi coi là CI đúng. Với tỷ lệ chuẩn hóa, cần xét thêm bất định từ **từng stratum, trọng số và chọn mô hình**.

Ngay cả khi CI của chênh lệch **không chứa 0**, đây vẫn là **mối liên hệ khác 0 dưới mô hình thống kê**, không đảm bảo causal effect.

### 21.3. Quét hàng trăm hành vi làm xuất hiện “người thắng” giả

Một nhóm phân tích có thể thử 200 event names và chỉ công bố hành vi có chênh retention lớn nhất. Điều này tạo:

- **Multiple comparisons:** có thể thấy khác biệt lớn do tình cờ.
- **Winner's curse:** hiệu ứng của hành vi được chọn dễ bị thổi phồng.
- **Overfitting:** behavior ranking không ổn định ở cohort khác.
- **Data leakage:** một số event có thể xảy ra sau outcome hoặc chính là biểu hiện của retention.

Giải pháp: giả thuyết có cơ chế được đề ra trước, kiểm event window, lưu danh sách phép thử, chọn hướng điều chỉnh multiplicity khi đưa ra claim suy luận, và **xác nhận lại trên cohort tương lai**. Một phân tích khám phá được phép sinh ý tưởng, nhưng phải gắn nhãn **exploratory**.

## 22. Prediction khác interpretation và khác intervention

Một model dự báo có thể hỏi: “Kết thúc ngày 7, từ thông tin có sẵn, xác suất user quay lại ngày 28–34 là bao nhiêu?”

Dữ liệu huấn luyện hợp lệ có thể gồm:

- `channel_at_signup`, `device_at_signup`.
- `saved_week1` nếu feature này quan sát được trước landmark.
- Lịch sử/loại nhu cầu hợp lệ **đo trước landmark**, theo chính sách privacy.
- Số event có chủ đích ngày 0–6; cần tránh encoding chứa outcome.
- Thông tin về supply/giá **có tại thời điểm dự báo**, không “nhìn trộm” giá sau đó.

Không dùng:

- Số lượt search trong ngày 28–34.
- Số lần đăng nhập trong 35 ngày đầu.
- `last_active_at` được cập nhật sau ngày 7.
- Phân loại “returning” được tính sau lần quay lại tuần 4.
- Biến tương lai được backfill rồi giả như đã biết tại ngày 7.

### 22.1. Thẩm định model theo thời gian

- Train trên các cohort đủ trưởng thành trong quá khứ.
- Validation/test trên **cohort tuần mới hơn**, không shuffle ngẫu nhiên khi nguy cơ leakage theo thời gian cao.
- Không trộn cùng user vào cả train và test nếu một user có nhiều cohort/attempt.
- Báo **calibration**, precision/recall hoặc lift theo ngưỡng, chứ không chỉ AUC.
- Kiểm thay đổi behavior/event naming giữa các SDK.
- So performance theo channel/device, những nhóm ít người và drift.
- Nếu dùng model để nhắm tới khách dễ churn, kiểm **tác động của chính sách can thiệp** riêng: một risk score chính xác không đảm bảo chiến dịch giữ chân có ROI.

**Feature importance cao không có nghĩa “driver of retention”.** Đây là đặc trưng mô hình dùng để dự báo, không là kết quả của phép can thiệp.

## 23. Một thử nghiệm thực tế hơn: gán ngẫu nhiên lời nhắc lưu

### 23.1. Đặt câu hỏi A/B có thể can thiệp

Giả thuyết: “Hiển thị lời nhắc lưu listing một cách phù hợp trong tuần đầu giúp khách dễ quay lại, nên tăng tỷ lệ tìm kiếm chủ động ở tuần 4.”

Thiết kế minh họa:

1. **Randomization unit:** `user_id` đủ điều kiện tại signup; variant gán cố định.
2. **Treatment:** lời nhắc lưu listing được định nghĩa rõ, không buộc lưu.
3. **Control:** trải nghiệm hiện tại, không có lời nhắc mới.
4. **Primary outcome:** có `rental_search_submitted` trong ngày 28–34 từ t0, cùng definition cho A/B.
5. **Manipulation check:** tỷ lệ saved_week1 ở treatment có cao hơn control hay không?
6. **Guardrails:** checkout conversion, booking confirmation, app crashes, latency, support tickets, khiếu nại.
7. **Window & maturity:** enrollment, t0, 35 ngày follow-up, ingest lag và ngày khóa phân tích được chốt trước.
8. **Thiết kế thống kê:** alpha, power, MDE, cỡ mẫu, cách xử lý missing/censoring và multiple outcomes nếu có.
9. **Kiểm thử triển khai:** SRM, variant assignment, contamination, client/server event mismatch, across-device identity.
10. **Primary analysis:** **intention-to-treat (ITT)** trên những user được **gán variant**, không chỉ người đã lưu listing.

Khi randomization và các giả định của thí nghiệm được giữ, chênh retention giữa hai **nhóm được gán lời nhắc** có thể ước lượng **tác động của lời nhắc** trong population thí nghiệm.

### 23.2. Cái gì **chưa** được chứng minh từ A/B lời nhắc?

Giả sử treatment khiến saved_week1 tăng 15 pp và retention tăng 2 pp. Thử nghiệm hỗ trợ claim **“được gán lời nhắc làm tăng retention khoảng 2 pp trong điều kiện thí nghiệm”** nếu ước lượng đủ chính xác và không có vấn đề thực thi.

Không tự nói **“mỗi lần lưu listing gây tăng retention 2/15=13,3 pp”**. Lời nhắc có thể ảnh hưởng trực tiếp trải nghiệm, cách nhớ sản phẩm, hoặc mức chú ý; một số khách được gán không lưu và một số control tự lưu.

Nếu muốn dùng **randomized encouragement/IV** để nhận dạng tác động của hành vi thực tế, cần những giả định bổ sung như **relevance, exclusion restriction, monotonicity, no interference** và một mô hình/estimand phù hợp. Những điều đó **không tự đúng** chỉ vì có A/B.

### 23.3. Cấm lọc primary analysis theo hành vi chịu treatment ảnh hưởng

Một phân tích sai:

> “Chỉ giữ những người đã thực sự lưu listing, rồi so retention giữa treatment và control.”

Việc saved listing **có thể bị treatment gây ra**, nên việc lọc như vậy **mất tính cân bằng do randomization**. Primary ITT cần theo **assignment ban đầu**. Nếu muốn phân tích người thực tế tiếp xúc/thực hiện, phải xác định estimand khác với phương pháp chặt chẽ; không dùng một phép lọc tiện tay.

### 23.4. Nếu lời nhắc làm nhiều người lưu nhưng retention không tăng?

Có thể nói:

- Lời nhắc đã thay đổi **hành vi được đo**.
- Chưa thấy bằng chứng retention tăng trong **độ chính xác, mẫu và thời gian** của thử nghiệm.
- Tín hiệu tương quan thô có thể phản ánh nhu cầu sẵn có hơn là tác động riêng của lưu listing.

**Không** kết luận chắc chắn “lưu listing vô dụng đối với mọi user”. Cần xem CI, power, noncompliance, phân khúc đã định trước, guardrails, việc người dùng có thật sự sử dụng danh sách đã lưu không và thời gian dài hơn nếu có cơ sở.

## 24. Không randomize được: công cụ quan sát và giới hạn

### 24.1. Hồi quy có điều chỉnh

Mô hình mô tả có thể dùng:

`retained_week4 ~ saved_week1 + channel_at_signup + device_at_signup + ...`

Nó ước lượng **association có điều kiện** nếu model thích hợp. Không tự xóa nhu cầu thuê chưa quan sát được. Khi dùng logistic regression, **odds ratio** không bằng risk ratio hoặc risk difference, và OR có thể đổi sau điều chỉnh kể cả khi không có confounding vì tính **non-collapsibility**.

Để diễn giải trên thang xác suất, có thể dùng **standardized predicted risk** nhưng vẫn phải nêu giả định.

### 24.2. Matching/propensity weighting

Có thể xây propensity score cho xác suất saved bằng biến **đo trước feature**, rồi matching hoặc IPW. Phải kiểm:

- **Positivity và overlap** giữa hai nhóm.
- Balance của biến nền, ví dụ standardized mean differences.
- Extreme weights, mô hình misspecification, missingness.
- Exposure opportunity và thời gian quan sát.
- Những confounder chưa đo có thể còn.

Matching không làm hai nhóm **tương đương randomization** nếu người có động cơ cao vẫn khác người không lưu trong những yếu tố không ghi nhận.

### 24.3. Natural experiments và DiD

Nếu có một thay đổi UI/khả năng lưu listing diễn ra theo khu vực/nền tảng, Difference-in-Differences có thể được cân nhắc **chỉ khi** giả định parallel trends và các điều kiện liên quan có căn cứ. Cần kiểm:

- Nhóm rollout có được chọn theo retention/intent kỳ vọng không?
- Có campaign, biến động supply, pricing, seasonality hay logging cùng thời điểm không?
- Event definition trước/sau có nhất quán không?
- Có anticipation/spillover giữa nhóm không?
- Có đủ pre-trends và sensitivity checks không?

Một biểu đồ retention tăng sau deploy **không tự chứng minh tác động deploy**.

### 24.4. Negative controls và sensitivity analysis

Các kiểm tra bổ trợ:

- Một “exposure” chỉ xảy ra **sau outcome** nhưng vẫn dự báo mạnh là dấu hiệu nghi ngờ leakage/động cơ nền.
- Một outcome được kỳ vọng **không bị can thiệp ảnh hưởng** mà vẫn thay đổi có thể gợi confounding hay đo lường sai.
- Kiểm độ bền khi thay retention window **theo kế hoạch**, đổi qualifying action, loại bot, giữ những user có source coverage.
- Đánh giá mức độ confounder chưa quan sát phải mạnh tới đâu để giải thích hết chênh lệch.

Negative control **không chứng minh absence of bias** nếu kết quả âm tính. Nó chỉ cung cấp thêm phép kiểm tính hợp lý của giả định.

## 25. Dấu chỉ hành vi vẫn hữu ích dù không có causal claim

Không nên biến “chưa chứng minh tác động” thành “hành vi vô dụng”.

Một tín hiệu liên hệ rõ, bền vững qua cohort có thể giúp:

- Tìm hành trình người dùng đáng làm usability research.
- Nhận diện nhóm có nhu cầu thực sự và nhóm chỉ xem thử.
- Tạo phân khúc cho **dự báo**, với đánh giá privacy/fairness.
- Đặt giả thuyết về thao tác ghi nhớ listing, khả năng tìm lại sản phẩm hoặc lựa chọn so sánh.
- Tìm thời điểm thích hợp cho một lời nhắc **không xâm lấn**.
- Chọn outcome và guardrails cho một thí nghiệm hợp lý.

Tuy vậy, đừng tối ưu số lần save như mục tiêu cuối. Người dùng có thể bấm save nhiều hơn vì UI gợi ép buộc nhưng **không nhận thêm giá trị**. Đây là rủi ro kiểu **Goodhart's law**: một dấu chỉ khi bị biến thành mục tiêu có thể mất tính đại diện.

### 25.1. Phân biệt độ mạnh của tín hiệu và khả năng can thiệp

| Câu hỏi | Điều gì cần có? |
|---|---|
| “Tín hiệu mạnh không?” | Tỷ lệ, mẫu số, holdout cohort, stability và CI |
| “Tín hiệu đáng tin không?” | Event semantics, clock, identity, coverage, leakage audit |
| “Có nguyên nhân chung không?” | DAG, phân tầng, confounder trước exposure, nghiên cứu khách |
| “Có can thiệp được không?” | UX/cơ chế rõ, chi phí, consent và không ép người dùng |
| “Can thiệp có giá trị không?” | A/B ITT hoặc thiết kế nhân quả, guardrails và unit economics |

## 26. Những cách phân tích dễ tạo kết luận sai

### 26.1. Chỉ lấy những user đã retained, rồi “tìm hành vi đặc trưng”

Nếu chọn **chỉ người retained tuần 4** rồi đếm mọi event trong 35 ngày, hành vi phổ biến có thể là **hệ quả của việc họ quay lại**. User retained còn có thêm cơ hội tạo event, nên bảng “top behavior của retained users” rất dễ đảo thời gian và có selection bias.

Cách làm: bắt đầu từ **toàn signup cohort**, chỉ dùng feature từ **trước outcome**, giữ cả user không retained, so với cùng cửa sổ và cùng cơ hội quan sát.

### 26.2. Nhóm theo số lần lưu khi opportunity khác nhau

Một người xem 30 listing có thể lưu nhiều hơn người chỉ xem một listing. Số lần saved cao là dấu chỉ của **lượng tương tác/nhu cầu**, chưa chắc tác động của việc lưu.

Nếu đo cường độ, cần xác định 0/1/2–3/4+, exposure opportunity, thời điểm và confounder. **Không chuẩn hóa bằng một biến hậu treatment** mà không xem nó là mediator/collider.

### 26.3. Chỉ xem user được hiển thị nút lưu

Nếu chỉ các listing còn hàng hoặc app version mới có nút lưu, “người có khả năng dùng tính năng” là một quần thể đã được chọn theo supply và kỹ thuật. Phải ghi rõ `eligible_to_see_save`, thời điểm eligibility và độ phủ; kết quả trong nhóm eligible không mặc nhiên khái quát cho mọi signup.

### 26.4. Loại mọi người mất quan sát

Nếu mất event do hủy consent, lỗi SDK hoặc tài khoản đổi ID, việc loại hết những user đó có thể tạo **survivorship bias**. Báo missing/censoring, lý do, kiểm sức chịu đựng của kết quả và tuân theo quy tắc quyền dữ liệu.

### 26.5. Retention = booking confirmed?

Booking confirmed có thể do backend sau khi người dùng rời app; đơn đã đặt không đồng nghĩa có hoạt động chủ động ở tuần 4. Nếu business cần **repeat booking retention**, phải định nghĩa riêng outcome, nguồn xác nhận, ngày booking, khả năng thuê lặp và horizon hợp lý.

## 27. Data QA và quyền riêng tư

### 27.1. Các chỉ số chất lượng nên giám sát

| Kiểm tra | Vì sao quan trọng |
|---|---|
| Signup-event uniqueness | Không tạo hai cohort entry cho cùng user không có quy tắc |
| `event_id` retry và payload conflict | Dedupe logical events, phát hiện ID bị reuse |
| `user_id` missing/merge | Số unique và phép nối t0–outcome bị sai |
| `rental_listing_saved` semantics | Click không thành công khác save thật |
| `rental_search_submitted` semantics | Prefetch/auto-load không phải active search |
| Schema version/source/platform | Một SDK có thể mất event sau deploy |
| `occurred_at` vs `received_at` | Clock skew/offline làm sai thời gian tương đối |
| Cohort maturity & ingestion lag | User chưa tới tuần 4 không được gán thất bại |
| Missing partitions | Ngày không log có thể là lỗi pipeline, không phải 0 activity |
| Eligibility của tính năng | Một nhóm không có nút save thì không comparable |
| Internal/bot/staging | Không trộn traffic test vào cohort |
| Consent/retention/access | Đo và dùng dữ liệu đúng mục đích, quyền riêng tư |

Một dashboard với n=600 và các tỷ lệ khớp nhau **vẫn có thể sai** nếu toàn bộ saved events trên Android không được gửi hoặc user ID thay đổi sau đăng nhập.

### 27.2. Tối thiểu hóa dữ liệu

- Dùng user ID được phép và chỉ xuất số tổng hợp khi chia sẻ rộng.
- Không thu email, số điện thoại, địa chỉ, payment tokens hoặc free-text có PII để “tăng độ chính xác”.
- Cần chính sách consent, lưu giữ, quyền xóa và phân quyền truy cập hợp lệ.
- Hash email không tự làm dữ liệu hoàn toàn vô danh.
- Phân khúc dự đoán churn có thể ảnh hưởng trải nghiệm/phân biệt đối xử; cần đánh giá fairness và cách sử dụng.

## 28. Dashboard và memo kết quả

### 28.1. Những phần tối thiểu của dashboard

Một dashboard rõ ràng nên hiển thị:

- **Cohort:** 600 signup, bốn cohort tuần, cửa sổ 35 ngày và snapshot đã trưởng thành.
- **Exposure definition:** saved listing ngày 0–6, event đúng semantic.
- **Outcome:** có tìm kiếm chủ động ngày 28–34.
- **Raw association:** 130/250=52% so 105/350=30%, **+22 pp**.
- **Cơ cấu:** organic/paid và mobile/desktop at signup.
- **Standardized association:** 45% so 35%, **+10 pp**, theo trọng số 30/20/20/30.
- **Uncertainty:** CI và n, đặc biệt cell paid/mobile/saved n=20.
- **Data quality:** timestamp, event versions, ID coverage, source lag/consent.
- **Chú thích:** “Kết quả quan sát; không phải hiệu quả can thiệp”.

**Không dùng nhãn `Retention uplift +22%`**. “Uplift” dễ khiến người đọc tưởng có treatment/control randomized; cách ghi phù hợp là “Chênh retention quan sát +22 điểm phần trăm, chưa điều chỉnh”.

### 28.2. Biểu đồ tĩnh đủ n và tỷ lệ

~~~python
import matplotlib.pyplot as plt

plot_data = pd.DataFrame({
    "group": [
        "Lưu listing tuần đầu",
        "Không lưu tuần đầu",
    ],
    "rate": [130/250, 105/350],
    "numerator": [130, 105],
    "denominator": [250, 350],
})

fig, ax = plt.subplots(figsize=(8, 3.6))

bars = ax.barh(
    plot_data["group"],
    100*plot_data["rate"],
    color=["#006D77", "#663399"],
)

ax.set_xlim(0, 70)
ax.set_xlabel(
    "Tìm kiếm chủ động ngày 28–34 / signup (%)"
)
ax.set_title(
    "Mối liên hệ quan sát, KHÔNG phải causal uplift"
)

for bar, row in zip(bars, plot_data.itertuples()):
    ax.text(
        bar.get_width()+0.8,
        bar.get_y()+bar.get_height()/2,
        f"{100*row.rate:.1f}% "
        f"({row.numerator}/{row.denominator})",
        va="center",
    )

plt.tight_layout()
plt.show()
~~~

Biểu đồ vẫn đọc được qua **vị trí, nhãn và tử/mẫu** nếu màu khó phân biệt. Với bảng chuẩn hóa, hiển thị rõ trọng số và không biến nó thành “đã chứng minh causal effect”.

### 28.3. Mẫu memo cho người ra quyết định

> **Câu hỏi:** người đăng ký lưu listing trong tuần đầu có gắn với việc quay lại ở tuần 4 không? Trong **600 signup mô phỏng đã đủ thời gian theo dõi**, **130/250 (52%)** người lưu listing có tìm kiếm chủ động ngày 28–34, so với **105/350 (30%)** người không lưu; chênh thô **+22 điểm phần trăm**. Hai nhóm có khác biệt về cơ cấu kênh/thiết bị signup. Khi dùng **cùng cơ cấu channel×device của 600 người**, tỷ lệ mô tả chuẩn hóa là **45% và 35%**, chênh **+10 điểm phần trăm**. Do saved là hành vi **tự chọn**, nhu cầu thuê từ trước và các yếu tố chưa quan sát được có thể tạo liên hệ; **không suy lưu listing gây tăng retention 10 hay 22 điểm**. Cần kiểm event instrumentation, source coverage và độ ổn định ở cohort khác, sau đó chạy **A/B test lời nhắc lưu** với outcome tuần 4, phân tích ITT và guardrails. Chưa dùng chênh quan sát để dự báo ROI của tính năng.

Memo tốt là memo **nêu đủ số, giả định và giới hạn**, rồi đưa ra **bước kiểm chứng rõ** thay vì chọn một lời giải nhân quả được yêu thích.

## 29. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| “Saved gắn retention cao, vậy saved gây retention” | Nhầm correlation và causation | Dùng ngôn ngữ quan sát, đề xuất kiểm chứng |
| Feature saved tới hết ngày 35 | Leakage, reverse causation | Freeze ở ngày 7 |
| Chỉ giữ retained users để tìm behavior | Outcome selection | Bắt đầu từ toàn signup cohort |
| Chỉ giữ user hoạt động tuần 1 | Survivorship và collider risk | Population chốt trước behavior |
| Ever saved trong 30 ngày, outcome từ signup | Immortal time | Fixed feature window/landmark |
| User mới chưa tới tuần 4 bị gán không retained | Censoring bias | Maturity, watermark, NA |
| Ngày UTC thay cho ngày địa phương | Sai cohort/age | Chuyển timezone trước nhóm |
| Dùng received time vô điều kiện | Offline/retry lệch cửa sổ | Event time QA, có lag |
| Đếm số saved events | Người lưu nhiều bị đếm nhiều | Flag unique user trong window |
| Đếm số search events | Một user tìm nhiều làm retention >100% | At least one eligible return/user |
| Duplicate event ID tạo thêm behavior | Sai raw/logical count | Dedupe theo event_id và kiểm conflict |
| Join one-to-many rồi sum | n phình | User-grain/EXISTS, kiểm fanout |
| Chênh 22 pp được viết là 22% | Hiểu sai đơn vị | Phân biệt pp với relative percent |
| Tỷ lệ cell không trọng số được lấy trung bình | Sai aggregate | Tổng retained / tổng n hoặc standardize |
| Dùng device của tuần 4 làm biến nền | Post-outcome selection | Device_at_signup |
| Adjust cho checkout tuần 2 | Mediator/collider có thể xuất hiện | DAG, chỉ biến điều chỉnh có lý do |
| Coi +10 pp chuẩn hóa là causal | Confounder chưa đo còn tồn tại | Nêu conditional association |
| Cell thiếu exposed được điền 0 | Sai positivity | Nêu NA, xem overlap |
| Chỉ báo behavior mạnh nhất trong 200 thử | Multiplicity/winner's curse | Chốt giả thuyết và validate |
| Chạy logistic p-value nhỏ, gọi là nhân quả | Model không tự loại selection | Causal design và giả định |
| Feature importance là driver | Dự báo không phải can thiệp | Tách prediction và causal estimand |
| A/B chỉ nhìn người thực tế saved | Post-treatment selection | ITT theo assignment |
| Gán tác động prompt cho saving | Noncompliance/exclusion sai | Phân biệt treatment vs mediator |
| Một cohort sau deploy tăng = effect | Seasonality/mix/other changes | Đối chứng và giả định |
| Android thiếu event, coi không saved | Misclassification | QA by platform/schema |
| Không theo dõi consent/identity changes | Retention sai và vi phạm privacy | Policy, source completeness và security |

## 30. Bài tập thực hành

### Đề bài

Dùng **bảng 8 cell của 600 signup** trong mục 5 hoặc tự chạy code pandas mục 11–19. Dữ liệu là **giả định**, không cộng tình huống khác vào 600 người. Mỗi câu tính toán nên nêu **tử số/mẫu số, thời điểm và đơn vị**.

1. Viết định nghĩa đầy đủ của `saved_week1` và `retained_week4`.
2. Vì sao chọn signup làm t0 thay vì ngày lưu listing?
3. Người saved ngày 9 có thuộc nhóm saved_week1=1 không?
4. Người tìm kiếm ngày 21 nhưng không tìm ngày 28–34 có retained tuần 4 không?
5. Notification được gửi vào ngày 29 có đủ để coi user retained không?
6. Vì sao user đăng ký 01/11 chưa đủ cửa sổ outcome vào 02/12?
7. Tính số signup và retained toàn cohort, retention tổng.
8. Tính saved/unsaved n, retained n và retention rates.
9. Tính risk difference theo **điểm phần trăm**.
10. Tính risk ratio và odds ratio quan sát, giải thích **không causal**.
11. Vẽ một đường confounding qua nhu cầu thuê từ trước.
12. Vì sao phân tích chỉ những user đã checkout có thể gây collider/selection bias?
13. Vì sao `ever_saved_after_week4` không là feature hợp lệ dự báo tuần 4?
14. Tính retention gộp organic và paid.
15. Tính retention gộp desktop và mobile.
16. Chênh saved−unsaved trong từng stratum channel×device là bao nhiêu?
17. Tính trọng số tham chiếu của bốn stratum từ 600 signup.
18. Tính standardized saved rate, unsaved rate và difference.
19. Vì sao raw +22 pp khác standardized +10 pp?
20. Tại sao +10 pp chuẩn hóa vẫn **không chứng minh effect** của saved?
21. Cohort 05/10 có n và retained bao nhiêu?
22. Cohort 26/10 có n và retained bao nhiêu? Điều kiện đánh giá đủ cửa sổ?
23. Tính raw deliveries, logical events, production non-internal events của log.
24. Retry và saved ngày 9 có làm tăng saved_week1 của cohort không?
25. Nếu một app version không phát event saved, hậu quả là gì?
26. Mô tả pseudocode SQL/Python dùng `EXISTS` để tạo hai cờ từ t0.
27. Khác nhau giữa association, prediction, randomized ITT và causal effect của hành vi tự lưu?
28. Thiết kế A/B lời nhắc lưu: unit, population, primary outcome, manipulation check, ba guardrails.
29. Nếu A/B tăng saved nhưng chưa thấy tăng retention, được kết luận và không được kết luận điều gì?
30. Nêu hai điều cần kiểm trong một observational matching/IPW trước khi diễn giải.
31. Nêu ví dụ negative control hoặc sensitivity analysis phù hợp bài.
32. Viết memo 6–8 câu với raw association, adjusted-by-mix association, giới hạn và kế hoạch.

### Gợi ý tự đối chiếu và đáp án

1. Saved: ≥1 `rental_listing_saved` trong **[t0,t0+7 ngày)**. Retained: ≥1 `rental_search_submitted` trong **[t0+28,t0+35 ngày)**, cùng user, production, đủ follow-up.
2. Signup là mốc chung **trước exposure/outcome** và giữ cùng cơ hội theo dõi. Nếu neo theo ngày save, nhóm unsaved không có mốc tương đương.
3. **Không**, saved ngày 9 nằm ngoài cửa sổ ngày 0–6.
4. **Không**, ngày 21 không nằm trong 28–34; không kết luận user không bao giờ quay lại.
5. **Không**, delivery do server không chứng minh hành vi chủ động.
6. User signup 01/11 cần tới **06/12** theo t0+35 ngày, chưa tính ingest buffer.
7. **600** signup; **235** retained; \(235/600≈39,17\%\).
8. Saved **130/250=52%**; unsaved **105/350=30%**.
9. \(52\%-30\%=\boxed{22\ pp}\), không phải +22% relative.
10. RR \(0.52/0.30≈1.733\); OR \((130/120)/(105/245)≈2.528\), đều là **observed association**.
11. Nhu cầu mạnh → lưu listing sớm và nhu cầu mạnh → quay lại tuần 4; tạo liên hệ dù lưu không gây retention.
12. Checkout có thể chịu ảnh hưởng của nhu cầu/UX; chọn nhóm checkout là điều kiện lên một biến có thể là collider hoặc mediator.
13. Người đã quay lại tuần 4 có thêm cơ hội saved sau đó: temporal leakage và reverse direction.
14. Organic **158/300≈52,67%**; paid **77/300≈25,67%**.
15. Desktop **141/300=47%**; mobile **94/300≈31,33%**.
16. Mọi stratum **+10 điểm phần trăm**.
17. Organic desktop **30%**, organic mobile **20%**, paid desktop **20%**, paid mobile **30%**.
18. Standardized saved **45%**, unsaved **35%**; chênh **+10 pp**.
19. Saved chủ yếu thuộc organic/desktop baseline cao; unsaved tập trung paid/mobile baseline thấp; weighting khác nhau làm chênh gộp lớn hơn.
20. Chỉ điều chỉnh **hai biến đã đo**, còn nhu cầu/intent và nhiều confounder chưa đo có thể tồn tại.
21. **151 signup, 60 retained**, \(60/151≈39,74\%\).
22. **149 signup, 57 retained**, \(57/149≈38,26\%\); cần mọi user đủ t0+35 ngày + ingest lag và xác minh source.
23. **1092 raw**, **1090 logical**, **1088 production non-internal**.
24. **Không**: retry cùng event ID không tạo logical event mới, save ngày 9 ngoài feature window; saved vẫn **250**.
25. Người saved thật có thể bị gán unsaved; misclassification làm méo kết quả và khác biệt theo device/source.
26. Lấy t0 từ account_created, filter production và dedupe; `EXISTS` saved ở [t0,t0+7), `EXISTS` search ở [t0+28,t0+35), group đúng user.
27. Association đo hai nhóm quan sát; prediction ước lượng nguy cơ bằng feature có trước outcome; ITT là tác động **được gán lời nhắc**; hiệu quả của tự lưu đòi giả định/phương pháp khác.
28. Randomize theo user đủ điều kiện, treatment prompt/control hiện tại; primary week4 active search; manipulation saved_week1; guardrails checkout conversion, crash và support tickets; phân tích ITT.
29. Có thể nói prompt thay đổi saving đo được nhưng chưa thấy tăng retention trong thí nghiệm với độ chính xác hiện có. Không kết luận chắc saving không có tác dụng với mọi user; kiểm power, CI, cỡ mẫu, thực thi.
30. Kiểm **positivity/overlap** và **balance của biến đo trước exposure**; xem extreme weights và unmeasured confounding.
31. Ví dụ xem một “behavior” xảy ra sau week4 nhưng liên hệ rất mạnh với week4 outcome để phát hiện leakage; hoặc kiểm độ bền khi thay định nghĩa retention/horizon theo kế hoạch.
32. Ví dụ: “Trong **600 signup mô phỏng đã đủ follow-up**, nhóm lưu listing tuần đầu có **130/250 (52%)** quay lại tìm kiếm ở ngày 28–34, so với nhóm không lưu **105/350 (30%)**, chênh quan sát **+22 điểm phần trăm**. Cơ cấu channel/device giữa hai nhóm không tương tự nhau. Sau chuẩn hóa cả hai trên cùng cơ cấu channel×device của cohort, tỷ lệ mô tả là **45% so với 35%**, chênh **+10 điểm**. Mức chênh còn lại chưa chứng minh lưu listing gây retention vì nhu cầu từ trước và những yếu tố chưa đo vẫn có thể nhiễu. Cần kiểm event semantics, ID, source completeness và độ ổn định qua các cohort khác. Nên thử A/B một lời nhắc lưu cụ thể với **primary week4 retention, ITT, guardrails**, không báo chênh 10–22 điểm thành uplift kỳ vọng trước khi thử.”

## 31. Checklist kiểm định diễn giải trước khi công bố

- [ ] Đã nêu **câu hỏi association**, không dùng từ “tác động” thiếu bằng chứng.
- [ ] Retention có hành vi đủ điều kiện, đơn vị user và cửa sổ cụ thể.
- [ ] `t0` được chốt **trước feature và outcome**.
- [ ] Feature window không chồng outcome window, mọi feature có thể biết ở landmark.
- [ ] Cohort entry không được chọn từ chính outcome.
- [ ] Không gán user chưa đủ follow-up thành không retained.
- [ ] Snapshot có ingest lag, watermark và coverage theo source.
- [ ] Mọi event được kiểm semantic, schema version, timestamp và environment.
- [ ] Dedupe theo logical `event_id`, kiểm payload collision.
- [ ] Một user chỉ một hàng trong cohort chính, identity được quản trị.
- [ ] Tỷ lệ báo đủ **retained n / eligible n**, không chỉ %.
- [ ] Phân biệt risk difference pp, risk ratio và odds ratio.
- [ ] Biến channel/device là giá trị **tại signup**, không phải giá trị tuần 4.
- [ ] Có xem mix channel/device và chênh trong từng stratum.
- [ ] Direct standardization dùng **cùng bộ trọng số công bố rõ**.
- [ ] Strata phải có overlap; cell không có user được ghi NA, không điền 0.
- [ ] Không tự điều chỉnh post-treatment mediator/collider.
- [ ] Có DAG và danh sách confounders chưa đo.
- [ ] Không dùng CI/p-value/feature importance để kết luận nhân quả.
- [ ] Nếu quét nhiều behaviors, có multiple-testing/temporal validation plan.
- [ ] Có kiểm độ ổn định theo cohort/SDK/device/event version.
- [ ] Không dùng feature chứa hành vi **sau outcome**.
- [ ] Phân biệt việc **tự lưu** với **được gán prompt**.
- [ ] Nếu A/B, primary analysis theo **ITT**, không lọc theo saved hậu randomization.
- [ ] Có MDE/power và guardrails cho thí nghiệm.
- [ ] Với observational methods, ghi overlap, balance, assumptions và sensitivity.
- [ ] Không biến hành vi proxy thành mục tiêu tạo click vô ích.
- [ ] Dashboard tránh nhãn “uplift” cho chênh quan sát.
- [ ] Quyền riêng tư, consent và data minimization được tôn trọng.
- [ ] Báo cáo ghi rõ **tất cả số liệu là mô phỏng**, không phải chỉ số thật.
- [ ] Kết luận tách **số liệu → liên hệ → giới hạn → giả thuyết → kiểm chứng**.

**Ghi nhớ:** một hành vi xuất hiện nhiều ở người quay lại có thể là **dấu hiệu họ vốn có nhu cầu mạnh**, chứ không phải chính hành vi đó làm họ quay lại. Hãy đo từ cohort chung, đóng băng feature **trước outcome**, giữ user đủ thời gian, kiểm event/identity/coverage, đọc tử số và mẫu số, rồi phân tầng/chuẩn hóa theo các biến nền thích hợp. Dù chênh thô **22 pp** giảm thành chênh chuẩn hóa **10 pp** trong ví dụ, đây vẫn chỉ là **liên hệ quan sát**. Muốn khẳng định một thay đổi sản phẩm **gây** cải thiện retention, cần một thiết kế nhân quả đủ tin cậy, thường là A/B test một can thiệp xác định. Phân biệt rõ **mô tả, dự báo và nhân quả** là điều kiện để đưa ra khuyến nghị kinh doanh có căn cứ.
