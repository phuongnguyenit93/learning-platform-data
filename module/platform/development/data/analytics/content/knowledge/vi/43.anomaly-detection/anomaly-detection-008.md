# Phân tích nguyên nhân bằng đóng góp từ nhóm và thành phần chỉ số

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuyển một **cảnh báo bất thường** thành câu hỏi phân tích có đối tượng, metric, kỳ gốc, kỳ phát hiện, grain, nguồn dữ liệu và mức độ tin cậy rõ ràng.
2. Phân biệt **phát hiện bất thường** (what), **phân rã đóng góp** (where/how much) và **xác định nguyên nhân** (why/causal mechanism).
3. Tính đóng góp của nhóm đối với biến động **metric cộng được**, như số đơn, doanh thu đã được chuẩn hóa và chi phí: \(\Delta Y=\sum_g(Y_{1,g}-Y_{0,g})\).
4. Phân tích metric **tỷ lệ** bằng đúng tử số/mẫu số tổng; tách biến động tỷ lệ thành **thay đổi cơ cấu nhóm (mix/share)** và **thay đổi hiệu suất trong nhóm (within-group rate)** mà không tự lấy trung bình các tỷ lệ.
5. Sử dụng một phương pháp decomposition **exact**, ghi rõ kỳ tham chiếu, thứ tự tính và cách phân bổ phần tương tác; hiểu vì sao các attribution conventions khác nhau có thể cho các thành phần khác nhau nhưng phải cùng khớp tổng.
6. Tách các driver của metric dạng tích/số hạng: **orders × AOV**, **revenue − variable cost**, **sessions × conversion rate**; không cộng các đại lượng khác đơn vị.
7. Dùng **Python/pandas/NumPy** và **base R** để tái dựng một ví dụ giả định, kiểm tra uniqueness, segmentation, contribution reconciliation và trực quan hóa waterfall/driver tables.
8. Ưu tiên kiểm tra **đứt dữ liệu, sự kiện tracking, calendar, mix, denominator, segment definitions, overlap, outliers** trước khi quy trách nhiệm cho đội ngũ hoặc khuyến nghị thay đổi chiến dịch.
9. Phát biểu kết luận có kiểm soát về **attribution theo số học**, bằng chứng supporting mechanism và các giả thuyết **chưa được xác định nhân quả**; lập danh sách kiểm định tiếp theo.

Bài này thuộc chương **Phát hiện bất thường** trong dịch vụ **DATA_ANALYTICS**. Dịch vụ hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Khi dashboard phát cảnh báo, một nhà phân tích không dừng ở việc đọc “giảm 4,5 điểm phần trăm”, mà cần tìm **phần nào của thay đổi được giải thích bằng phép cộng chính xác**, xác thực dữ liệu và kiểm tra các cơ chế có thể khiến phần đó xảy ra.

> **Câu hỏi kinh doanh:** “Tỷ lệ chuyển đổi đặt chỗ của nền tảng giảm từ 25% xuống 20,5%. Có phải đội Product làm trải nghiệm tệ hơn, hay cơ cấu traffic chuyển mạnh sang nhóm có tỷ lệ vốn thấp? Nhóm nào cần được điều tra trước, và phép tính nào cho thấy điều đó?”

**Giới hạn ví dụ:** Mọi kỳ, kênh Organic/Paid, nhóm New/Returning, session, booking và đồng tiền trong bài là **dữ liệu giả định thực hành**; không liên quan dữ liệu khách hàng hay kết quả của một doanh nghiệp cụ thể. Không có PRACTICE_CONTEXT ngoài metadata do prime cung cấp. Những tình huống phụ độc lập luôn được đánh dấu riêng, **không cộng dữ liệu giữa các tình huống**.

## 1. Ba tầng của một cuộc điều tra bất thường

### 1.1. Phát hiện: metric nào lệch so với đâu?

Một cảnh báo có thể dựa vào:

- Ngưỡng cố định: conversion rate giảm trên 3 điểm phần trăm.
- Kỳ so sánh: tuần này so với tuần trước, cùng thứ, cùng chiến dịch hoặc cùng số ngày mở.
- Baseline thống kê: rolling median/MAD, prediction interval, model dự báo có yếu tố mùa vụ.
- Ngưỡng kinh doanh: bookings giảm và vượt ngân sách rủi ro SLA/doanh thu.

**Nhận diện anomaly không đồng nghĩa biết root cause.** Điều kiện alert đã được thiết kế/kiểm định trước? Chọn đúng baseline khi có ngày nghỉ, chiến dịch lớn, store closures, trễ nguồn và weekly seasonality.

### 1.2. Quy nguyên đóng góp: phần nào của biến động tổng đến từ đâu?

Hỏi: tổng bookings giảm bao nhiêu; nhóm nào giảm/gia tăng bookings; tổng conversion giảm do **share** hay do **rate**; doanh thu biến động do volume hay AOV?

Đây là bài toán **đồng nhất thức số học** và cách phân rã. Một waterfall khớp tổng giúp **định vị điểm điều tra**, nhưng chưa biết cơ chế thực sự làm share/rate thay đổi.

### 1.3. Giải thích nguyên nhân: thay đổi đó vì sao xảy ra?

Một tỷ trọng Paid New tăng có thể do:

- Chiến dịch marketing được phân bổ thêm ngân sách.
- Organic traffic thật giảm.
- Quy tắc gán channel/attribution bị đổi.
- Bot hoặc duplicate sessions làm Paid New tăng giả.
- Định nghĩa “new” reset do lỗi ID.
- Promotion, thị trường, thiết bị hoặc cohort khác nhau.

Để kết luận **campaign gây conversion giảm**, cần evidence về cơ chế và thiết kế causal phù hợp, ví dụ thực nghiệm hoặc giả định nhận dạng đã nêu rõ. **Decomposition là bước xác định đóng góp quan sát, không thay thế causal identification.**

### 1.4. Quy trình chuẩn

~~~text
Phát hiện cảnh báo
    ↓
Xác nhận metric/nguồn/kỳ thời gian/denominator
    ↓
Đối soát kỳ gốc – kỳ cảnh báo (apples-to-apples)
    ↓
Phân rã tuyệt đối theo nhóm và driver theo công thức
    ↓
Kiểm tra mix vs within, phân khúc nhỏ, outliers
    ↓
Lập giả thuyết + kiểm tra chứng cứ (tracking/ops/campaign)
    ↓
Ưu tiên kiểm định/thiết kế can thiệp và monitor
    ↓
Kết luận có giới hạn rõ: attribution ≠ causation
~~~

## 2. Đóng băng metric contract trước khi phân rã

### 2.1. Tử số/mẫu số và grain

Ta định nghĩa:

\[
r=\frac{B}{S},
\]

trong đó:

- \(S\): **eligible sessions** trong kỳ (theo rule sự kiện/session ID hợp lệ).
- \(B\): số sessions trong đó hoàn tất **ít nhất một booking hợp lệ** theo cùng cửa sổ attribution.
- \(r\): **session-to-booking conversion rate**.

**Một booking count theo đơn thực tế và một số converting sessions không nhất thiết bằng nhau** nếu có session đặt nhiều đơn. Trong **fixture này**, giả định mỗi converting session chỉ có một booking; vì vậy hai số trùng nhau. Trên dữ liệu thật, cần chốt một định nghĩa, không tùy tiện trộn booking events với converting sessions.

| Thuộc tính | Quy tắc fixture |
| --- | --- |
| **Đơn vị độc lập báo metric** | Một eligible session (không khẳng định độc lập thống kê) |
| **Entity/eligibility** | Chỉ sessions được gắn channel và customer type hợp lệ |
| **Channel** | Organic, Paid |
| **Customer type** | New, Returning |
| **Một group** | Cặp **channel × customer_type** |
| **Group partition** | Mỗi session thuộc đúng **một** trong bốn nhóm |
| **Kỳ** | P0 trước cảnh báo và P1 kỳ cảnh báo; độ dài, timezone và data maturity được giả định tương đương |
| **Tử số** | Converting sessions có booking hợp lệ |
| **Mẫu số** | Eligible sessions của cùng kỳ, channel, nhóm khách |
| **Tỷ lệ nhóm** | \(r_{t,g}=B_{t,g}/S_{t,g}\) |
| **Tỷ trọng nhóm** | \(w_{t,g}=S_{t,g}/\sum_hS_{t,h}\) |
| **Tỷ lệ tổng** | \(r_t=\sum_gw_{t,g}r_{t,g}=B_t/S_t\) |

Nếu channel attribution thay đổi giữa kỳ, hay new/returning được tính theo định nghĩa khác, hai kỳ **không còn cùng quần thể so sánh**. Khi đó phân rã có thể chính xác số học nhưng sai để suy luận nghiệp vụ.

### 2.2. Đừng dùng trung bình giản đơn của các tỷ lệ nhóm

Cho bốn nhóm có rates 20%, 40%, 15%, 30%, trung bình không trọng số =26,25%. Tuy nhiên tỷ lệ toàn nền tảng **không phải 26,25%** nếu số sessions mỗi nhóm khác nhau. Tỷ lệ tổng phải dùng:

\[
r_t=\frac{\sum_g B_{t,g}}{\sum_g S_{t,g}}
=\sum_g\frac{S_{t,g}}{S_t}\frac{B_{t,g}}{S_{t,g}}.
\]

Các weights \(w_{t,g}\) **cộng bằng 1** và phản ánh cơ cấu eligible sessions; không được dùng bookings shares làm trọng số của conversion rate.

## 3. Bộ dữ liệu chính: tỷ lệ giảm, nhưng hiệu suất đa số nhóm không giảm

### 3.1. Hai kỳ và bốn nhóm không chồng nhau

| Nhóm g | Sessions P0 \(S_{0,g}\) | Booking P0 \(B_{0,g}\) | Rate P0 | Sessions P1 \(S_{1,g}\) | Booking P1 \(B_{1,g}\) | Rate P1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Organic × New** | **400** | **80** | **20%** | **200** | **44** | **22%** |
| **Organic × Returning** | **200** | **80** | **40%** | **100** | **42** | **42%** |
| **Paid × New** | **200** | **30** | **15%** | **600** | **90** | **15%** |
| **Paid × Returning** | **200** | **60** | **30%** | **100** | **29** | **29%** |
| **TỔNG** | **1.000** | **250** | **25%** | **1.000** | **205** | **20,5%** |

Mỗi kỳ có **1.000 sessions hợp lệ**; tổng booking giảm **250→205, tức −45 sessions chuyển đổi**, trong khi tổng sessions không đổi.

### 3.2. Cảnh báo cấp nền tảng

\[
r_0=\frac{250}{1000}=\boxed{25\%},\quad
r_1=\frac{205}{1000}=\boxed{20{,}5\%}.
\]

\[
\Delta r=r_1-r_0
=0{,}205-0{,}250
=\boxed{-0{,}045=-4{,}5\text{ điểm phần trăm}}.
\]

Relative change của tỷ lệ:

\[
\frac{r_1-r_0}{r_0}
=\frac{-0{,}045}{0{,}25}
=\boxed{-18\%}.
\]

**−4,5 điểm phần trăm khác −18% tương đối.** Dashboard phải ghi đơn vị pp cho chênh tuyệt đối của rate, không viết “giảm 4,5%” khi muốn nói 4,5 pp.

### 3.3. Kết quả dễ khiến người đọc bất ngờ

Rates trong từng nhóm:

- **Organic New:** 20%→22% (**+2 pp**).
- **Organic Returning:** 40%→42% (**+2 pp**).
- **Paid New:** 15%→15% (**0 pp**).
- **Paid Returning:** 30%→29% (**−1 pp**).

**Ba trong bốn nhóm không giảm conversion rate.** Tuy vậy tổng nền tảng giảm vì cơ cấu traffic dịch mạnh từ nhóm có rate cao sang nhóm có rate thấp, đặc biệt tỷ trọng **Paid New từ 20% lên 60%**. Đây là một ví dụ dạng **compositional effect/Simpson-style reversal**: xu hướng ở cấp tổng có thể khác xu hướng của phần lớn nhóm.

**Chưa xác định nguyên nhân:** Tỷ trọng Paid New cao hơn có thể phản ánh quyết định marketing thật, thay đổi tracking hoặc phân loại, hoặc phân phối khách hàng thay đổi ngoài ý muốn. Phân tích phía sau chỉ quy đổi ảnh hưởng **theo đồng nhất thức số học**.

## 4. Phân rã theo nhóm khi metric có thể cộng được

### 4.1. Đẳng thức đóng góp tuyệt đối

Nếu các nhóm **phân hoạch đầy đủ và không chồng nhau**, tổng booking của kỳ \(t\) bằng:

\[
B_t=\sum_g B_{t,g}.
\]

Do đó:

\[
\Delta B=B_1-B_0
=\sum_g(B_{1,g}-B_{0,g})
=\sum_g\Delta B_g.
\]

Đây là **đẳng thức chính xác**; không phụ thuộc một mô hình thống kê hay giả định nguyên nhân. Đơn vị của contribution là **converting sessions/bookings**, cùng đơn vị với \(\Delta B\).

### 4.2. Bảng đóng góp vào thay đổi số booking

| Nhóm | P0 | P1 | \(\Delta B_g=B_{1,g}-B_{0,g}\) | Đọc kết quả |
| --- | ---: | ---: | ---: | --- |
| Organic × New | 80 | 44 | **−36** | Tổng booking nhóm giảm |
| Organic × Returning | 80 | 42 | **−38** | Tổng booking nhóm giảm |
| Paid × New | 30 | 90 | **+60** | Booking nhóm tăng mạnh |
| Paid × Returning | 60 | 29 | **−31** | Tổng booking nhóm giảm |
| **TỔNG** | **250** | **205** | **−45** | Đối soát khớp |

\[
\boxed{(-36)+(-38)+60+(-31)=-45}.
\]

**Đóng góp số booking không tương đương đóng góp vào hiệu suất conversion.** Organic Returning giảm 38 bookings vì có ít sessions hơn, dù tỷ lệ conversion **tăng từ 40% lên 42%**. Ngược lại Paid New tăng 60 bookings vì nhận nhiều sessions hơn, nhưng rate chỉ 15% và khiến cơ cấu nền tảng nghiêng về nhóm có hiệu suất thấp.

### 4.3. Vì sao “nhóm giảm nhiều nhất” dễ bị diễn giải sai?

Trong bảng trên, Organic Returning có \(\Delta B=-38\), là mức giảm booking lớn nhất từng nhóm. Nhưng nếu câu hỏi là:

> “Vì sao **conversion rate tổng** giảm?”

thì “Organic Returning giảm 38 booking” **không đủ**, vì rate tổng là ratio có mẫu số và weights thay đổi. Phải phân rã theo **tỷ trọng sessions và rate từng nhóm**, không chỉ xếp hạng delta của numerator.

Nếu cùng lúc denominator \(S_t\) tăng/giảm, số bookings có thể tăng trong khi rate giảm, hoặc ngược lại.

### 4.4. Gross negative, gross positive và net

Các nhóm giảm booking tổng cộng:

\[
-36-38-31=\boxed{-105}.
\]

Nhóm tăng booking bù:

\[
+60.
\]

Net:

\[
\boxed{-105+60=-45}.
\]

**Không cộng tuyệt đối 105 và 60 thành mức giảm 165.** Nếu xếp hạng “share of total decline” theo \(|\Delta B_g|/45\), có thể cho giá trị trên 100% vì có offset. Khi đó phải ghi rõ **gross contribution, offset, net effect**; không trình bày các tỷ trọng đó như một partition luôn cộng 100%.

### 4.5. Lưu ý nhóm phân hoạch

Trong dữ liệu thực, một session có thể có nhiều tags: Organic rồi Paid retargeting, New lúc đầu rồi Returning ở sự kiện sau, nhiều device hoặc attribution touchpoints. Trước decomposition cần có **một quy tắc phân nhóm tại cùng thời điểm**:

- Mỗi eligible session có **một channel attribution** chính theo policy version.
- New/Returning dựa trên trạng thái đã biết **trước session**, không dùng dữ liệu tương lai để định nghĩa.
- Có nhóm **Unknown/Unattributed** nếu dữ liệu không đủ; không xóa im lặng.
- Session IDs duy nhất và không đếm lặp sau JOIN.
- Nếu muốn phân tích **multi-touch attribution** khác, phải nêu cách chia tín dụng hoặc weights để tổng vẫn khớp và không double count.

Nếu groups overlap hoặc thiếu nhóm, đẳng thức tổng không khớp; cách đúng là sửa partition hoặc định nghĩa attribution weighting, **không thêm một dòng residual plug để che lỗi dữ liệu**.

## 5. Phân rã conversion rate thành mix effect và within-group effect

### 5.1. Tỷ lệ tổng là trung bình có trọng số

Đặt:

\[
w_{t,g}=\frac{S_{t,g}}{S_t},
\qquad
r_{t,g}=\frac{B_{t,g}}{S_{t,g}},
\qquad
\sum_g w_{t,g}=1.
\]

Khi các nhóm loại trừ nhau và \(S_{t,g}>0\):

\[
r_t=\sum_g w_{t,g}r_{t,g}.
\]

Do đó:

\[
\Delta r
=\sum_g(w_{1,g}r_{1,g}-w_{0,g}r_{0,g}).
\]

Ta không thể lấy \(\sum_g(r_{1,g}-r_{0,g})\) để giải thích tỷ lệ tổng. Rate 2% trong nhóm 10 sessions và rate 2% trong nhóm 100.000 sessions có tầm ảnh hưởng khác nhau lên aggregate.

### 5.2. Baseline-mix rồi endpoint-rate: phân rã exact

Một cách phân rã chính xác theo thứ tự:

\[
\begin{aligned}
\Delta r
&=\sum_g(w_{1,g}-w_{0,g})r_{0,g}\\
&\quad+\sum_gw_{1,g}(r_{1,g}-r_{0,g})\\
&=\underbrace{\Delta r_{\mathrm{mix}}}_{\text{đổi tỷ trọng, cố định rate P0}}
+\underbrace{\Delta r_{\mathrm{within}}}_{\text{đổi rate với tỷ trọng P1}}.
\end{aligned}
\]

Đây là cách **thay cơ cấu P0 bằng cơ cấu P1 nhưng giữ nguyên rate P0**, sau đó thay rates P0 bằng rates P1 ở cơ cấu mới. Nó phân bổ **tương tác giữa thay đổi share và rate** vào bước within; đổi thứ tự cập nhật sẽ cho các phần mix/within khác, nhưng tổng vẫn khớp.

Counterfactual trung gian:

\[
r_{\mathrm{mix-only}}
=\sum_gw_{1,g}r_{0,g}.
\]

### 5.3. Tỷ trọng sessions và rates

| Nhóm | \(w_0\) | \(w_1\) | \(\Delta w\) | \(r_0\) | \(r_1\) | \(\Delta r_g\) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Organic New | **40%** | **20%** | −20 pp | **20%** | **22%** | **+2 pp** |
| Organic Returning | **20%** | **10%** | −10 pp | **40%** | **42%** | **+2 pp** |
| Paid New | **20%** | **60%** | +40 pp | **15%** | **15%** | **0 pp** |
| Paid Returning | **20%** | **10%** | −10 pp | **30%** | **29%** | **−1 pp** |
| **TỔNG** | **100%** | **100%** | 0 pp | — | — | — |

### 5.4. Counterfactual giữ nguyên rates P0

\[
\begin{aligned}
r_{\mathrm{mix-only}}
&=0{,}20(0{,}20)+0{,}10(0{,}40)\\
&\quad+0{,}60(0{,}15)+0{,}10(0{,}30)\\
&=0{,}04+0{,}04+0{,}09+0{,}03\\
&=\boxed{0{,}20=20\%}.
\end{aligned}
\]

Với rates từng nhóm **không đổi so với P0**, chỉ đổi traffic shares, tỷ lệ tổng đã đi từ **25% xuống 20%**. Do đó:

\[
\Delta r_{\mathrm{mix}}=0{,}20-0{,}25
=\boxed{-0{,}05=-5{,}0\text{ pp}}.
\]

Sau đó cập nhật rates P1, tỷ lệ thực tế đạt 20,5%:

\[
\Delta r_{\mathrm{within}}
=0{,}205-0{,}200
=\boxed{+0{,}005=+0{,}5\text{ pp}}.
\]

Đối soát:

\[
\boxed{-5{,}0\text{ pp}+0{,}5\text{ pp}
=-4{,}5\text{ pp}}.
\]

**Cách đọc:** Trong decomposition đã chọn, biến động cơ cấu là thành phần âm lớn; thay đổi tỷ lệ nội bộ của các nhóm **bù nhẹ** +0,5 pp. Không được nói “nhóm hoạt động tốt hơn 0,5%” nếu đó là **0,5 điểm phần trăm đóng góp vào tỷ lệ tổng**.

### 5.5. Bảng chi tiết decomposition theo nhóm

| Nhóm | Mix \((w_1-w_0)r_0\) | Within \(w_1(r_1-r_0)\) | Tổng đóng góp vào \(\Delta r\) |
| --- | ---: | ---: | ---: |
| Organic New | **−4,0 pp** | **+0,4 pp** | **−3,6 pp** |
| Organic Returning | **−4,0 pp** | **+0,2 pp** | **−3,8 pp** |
| Paid New | **+6,0 pp** | **0,0 pp** | **+6,0 pp** |
| Paid Returning | **−3,0 pp** | **−0,1 pp** | **−3,1 pp** |
| **TỔNG** | **−5,0 pp** | **+0,5 pp** | **−4,5 pp** |

Tại sao Paid New có **mix contribution +6 pp** ở bảng này trong khi ta nói share Paid New là nguyên nhân lớn làm aggregate giảm? Vì **contribution trực tiếp của riêng một nhóm** ở cơ sở 0 không thể đọc như **tác động thay thế giữa các nhóm**. Paid New có thêm sessions, nên **riêng tỷ phần \((w r)\) của nó** đóng góp +6 pp. Nhưng để tỷ trọng Paid New tăng 40 pp, **tổng tỷ trọng các nhóm khác phải giảm 40 pp**, trong đó có những nhóm rate cao hơn Paid New.

Muốn trả lời “dịch chuyển share về nhóm dưới rate trung bình kéo aggregate thế nào?”, hãy dùng một quy tắc **đóng góp mix có tâm hóa** dưới đây.

## 6. Tâm hóa mix contribution để đọc đúng kênh gây áp lực

### 6.1. Đổi cơ sở quy chiếu mà không đổi tổng mix

Vì \(\sum_g(w_{1,g}-w_{0,g})=0\), với bất kỳ tỷ lệ tham chiếu \(r_*\):

\[
\sum_g\Delta w_g r_{0,g}
=\sum_g\Delta w_g(r_{0,g}-r_*).
\]

Chọn \(r_*=r_0=25\%\). Khi đó:

\[
\mathrm{MixCentered}_g
=(w_{1,g}-w_{0,g})(r_{0,g}-r_0).
\]

Đây là một **phân bổ đóng góp theo baseline aggregate**, có tổng bằng mix effect −5 pp; nó giúp nhìn rõ chuyển tỷ trọng **vào/ra các nhóm dưới hoặc trên mức trung bình gốc**. Cách tâm hóa là **quy ước trình bày**, không là bằng chứng nhân quả.

### 6.2. Bảng đóng góp mix có tâm hóa

| Nhóm | \(\Delta w\) | \(r_{0,g}-r_0\) | Mix centered contribution |
| --- | ---: | ---: | ---: |
| Organic New | −20 pp | −5 pp | **+1,0 pp** |
| Organic Returning | −10 pp | +15 pp | **−1,5 pp** |
| Paid New | +40 pp | −10 pp | **−4,0 pp** |
| Paid Returning | −10 pp | +5 pp | **−0,5 pp** |
| **TỔNG** | 0 pp | — | **−5,0 pp** |

Chẳng hạn Paid New:

\[
\mathrm{MixCentered}_{PN}
=0{,}40(0{,}15-0{,}25)
=\boxed{-0{,}04=-4{,}0\text{ pp}}.
\]

Đây là **nhóm có mức gây áp lực âm lớn nhất trong decomposition mix đã tâm hóa**, vì share tăng mạnh vào nhóm có rate thấp hơn aggregate gốc. Trái lại Organic New có rate 20% dưới mean gốc 25%, nhưng share của nó giảm → **giúp cơ cấu chung +1 pp** so với baseline (dù **bookings Organic New giảm 36**).

### 6.3. Đừng quên phần rate nội bộ

Vẫn dùng within contribution đã định nghĩa với shares P1:

| Nhóm | Within effect |
| --- | ---: |
| Organic New | +0,4 pp |
| Organic Returning | +0,2 pp |
| Paid New | 0,0 pp |
| Paid Returning | −0,1 pp |
| **TỔNG** | **+0,5 pp** |

Tổng:

\[
\sum_g \mathrm{MixCentered}_g
+\sum_g \mathrm{Within}_g
=-5{,}0+0{,}5
=\boxed{-4{,}5\text{ pp}}.
\]

Không cộng **bảng mix không tâm hóa** và **bảng mix có tâm hóa** với nhau: chúng là **hai cách gắn nhãn cho cùng một mix effect −5 pp**, không phải hai nguồn biến động khác nhau.

## 7. Tính tương tác và vì sao hai cách decomposition có thể khác nhau

### 7.1. Tích share × rate có interaction

Với một nhóm:

\[
w_1r_1-w_0r_0
=w_0\Delta r+r_0\Delta w+\Delta w\Delta r.
\]

Ba số hạng:

- \(w_0\Delta r\): thay đổi rate ở share baseline.
- \(r_0\Delta w\): thay đổi share ở rate baseline.
- \(\Delta w\Delta r\): interaction khi **cả share và rate cùng đổi**.

**Không bỏ interaction** nếu muốn decomposition **exact**. Có thể gán interaction vào mix, within, chia đều hoặc giữ thành dòng riêng. Phải khai báo quy ước trước khi xếp hạng “driver lớn nhất”.

### 7.2. Tính theo thứ tự ngược: within trước rồi mix

Nếu đầu tiên đổi rates P0→P1 ở shares P0, sau đó đổi shares P0→P1 ở rates P1:

\[
\Delta r
=\underbrace{\sum_gw_{0,g}(r_{1,g}-r_{0,g})}
_{\mathrm{within\ at\ baseline\ shares}}
+\underbrace{\sum_g(w_{1,g}-w_{0,g})r_{1,g}}
_{\mathrm{mix\ at\ final\ rates}}.
\]

Trong fixture:

\[
\mathrm{Within}_{w_0}
=0{,}4(0{,}02)+0{,}2(0{,}02)
+0{,}2(0)+0{,}2(-0{,}01)
=\boxed{+0{,}01=+1{,}0\text{ pp}}.
\]

\[
\begin{aligned}
\mathrm{Mix}_{r_1}
&=(-0{,}2)(0{,}22)+(-0{,}1)(0{,}42)\\
&\quad+(0{,}4)(0{,}15)+(-0{,}1)(0{,}29)\\
&=\boxed{-0{,}055=-5{,}5\text{ pp}}.
\end{aligned}
\]

Tổng vẫn:

\[
\boxed{+1{,}0-5{,}5=-4{,}5\text{ pp}}.
\]

**Hai decomposition đều đúng số học**. Mỗi cách trả lời câu hỏi counterfactual với **đường đi khác nhau**; không được báo -5,0 pp từ cách A và +1,0 pp từ cách B rồi cộng thành -4,0 pp như thể chúng là một phương pháp thống nhất.

### 7.3. Đối xứng kiểu midpoint/Kitagawa

Một lựa chọn giảm phụ thuộc thứ tự là **chia interaction làm hai**:

\[
\begin{aligned}
\Delta r_{\mathrm{mix,sym}}
&=\sum_g(w_{1,g}-w_{0,g})
\frac{r_{0,g}+r_{1,g}}2,\\
\Delta r_{\mathrm{rate,sym}}
&=\sum_g(r_{1,g}-r_{0,g})
\frac{w_{0,g}+w_{1,g}}2.
\end{aligned}
\]

Đây là đồng nhất thức:

\[
\Delta r=\Delta r_{\mathrm{mix,sym}}
+\Delta r_{\mathrm{rate,sym}}.
\]

Trong fixture:

| Nhóm | Symmetric mix | Symmetric within-rate |
| --- | ---: | ---: |
| Organic New | −4,20 pp | +0,60 pp |
| Organic Returning | −4,10 pp | +0,30 pp |
| Paid New | +6,00 pp | 0,00 pp |
| Paid Returning | −2,95 pp | −0,15 pp |
| **TỔNG** | **−5,25 pp** | **+0,75 pp** |

\[
\boxed{-5{,}25+0{,}75=-4{,}5\text{ pp}}.
\]

**Đối xứng không đồng nghĩa đã nhận dạng causal effect.** Nó chỉ định nghĩa cách chia interaction; nếu business muốn so sánh nhiều kỳ, giữ **cùng một quy ước decomposition** để tránh đổi diễn giải do thuật toán.

### 7.4. Khi nào dùng cách nào?

| Mục đích | Cách thường thuận tiện | Cần công khai |
| --- | --- | --- |
| Hỏi “nếu mix đổi nhưng rates cũ giữ nguyên” | Mix trước, rates sau | Rate tham chiếu P0, weights cuối P1 |
| Hỏi “nếu rates đổi trước với mix cũ” | Within trước, mix sau | Share tham chiếu P0, rates cuối P1 |
| Muốn chia interaction tương đối cân đối | Symmetric midpoint | Trung bình hai kỳ, vẫn không nhân quả |
| Muốn xem nhóm nào thấp/cao so baseline aggregate | Center mix tại \(r_0\) | Reference rate r0, không cộng lại với mix chưa center |
| Nhiều driver và cần fairness trong attribution | Có thể dùng Shapley decomposition | Thứ tự/permutation, assumptions, chi phí tính, cách nhóm drivers |

**Không có một attribution convention duy nhất phù hợp mọi mục đích.** Điều bất biến phải được bảo đảm là **đẳng thức tổng và định nghĩa metric**, còn từng phần có thể phụ thuộc quy ước.

## 8. Khi số sessions cũng đổi: đếm và tỷ lệ nói hai câu chuyện

### 8.1. Công thức hai thành phần của booking count

Khi:

\[
B_t=S_t\times r_t,
\]

thay đổi booking count:

\[
\begin{aligned}
\Delta B
&=S_1r_1-S_0r_0\\
&=(S_1-S_0)r_0
+S_1(r_1-r_0).
\end{aligned}
\]

Hai phần:

- **Volume effect:** \((S_1-S_0)r_0\) converting sessions ở tỷ lệ baseline.
- **Rate effect:** \(S_1(r_1-r_0)\) ở quy mô sessions mới.

Đây là decomposition **volume trước, rate sau**. Có thể đổi thứ tự hoặc chia interaction như phần trước.

### 8.2. Ví dụ độc lập: bookings tăng dù conversion giảm

**Tình huống phụ độc lập — không cộng vào fixture 1.000 sessions mỗi kỳ.**

| Chỉ số | P0 | P1 |
| --- | ---: | ---: |
| Eligible sessions | **1.000** | **1.200** |
| Converting sessions | **250** | **264** |
| Conversion rate | **25%** | **22%** |

\[
\Delta B=264-250=\boxed{+14\text{ booking}},
\]

\[
\Delta r=22\%-25\%=\boxed{-3\text{ pp}}.
\]

Phân rã booking change:

\[
\mathrm{Volume}
=(1200-1000)(0{,}25)=\boxed{+50},
\]

\[
\mathrm{Rate}
=1200(0{,}22-0{,}25)=\boxed{-36}.
\]

\[
\boxed{+50-36=+14}.
\]

**Kết luận:** Một nhà phân tích chỉ nhìn số booking sẽ nói tăng 14; chỉ nhìn conversion rate sẽ nói giảm 3 pp. Cả hai đúng, nhưng nói về **đơn vị khác nhau**. Cần xác định mục tiêu kinh doanh (demand/efficiency/quality) để ưu tiên driver thích hợp.

### 8.3. Trong fixture chính S0=S1, không phải volume effect

Vì hai kỳ chính cùng 1.000 sessions:

\[
\Delta B=1000(r_1-r_0)
=1000(-0{,}045)=\boxed{-45}.
\]

Đó là lý do chênh booking count và conversion rate có thể quy đổi trực tiếp bằng 1.000 trong **fixture riêng này**. Trên dữ liệu production, **không thể mặc định denominator không đổi**.

## 9. Phân rã chỉ số doanh thu và biên lợi nhuận

### 9.1. Doanh thu = số đơn × AOV

**Tình huống độc lập:** Doanh nghiệp báo số completed orders và Average Order Value (AOV); mọi giá trị được giả định **cùng currency VND, cùng thời điểm ghi nhận và cùng chính sách refund**, không lấy trực tiếp từ 4 nhóm của fixture chính.

| Metric | Kỳ P0 | Kỳ P1 | Chênh lệch |
| --- | ---: | ---: | ---: |
| Orders | **250** | **205** | **−45** |
| AOV | **400.000 VND/đơn** | **500.000 VND/đơn** | **+100.000 VND/đơn** |
| Revenue | **100.000.000 VND** | **102.500.000 VND** | **+2.500.000 VND** |

Với \(V=O\times AOV\):

\[
\Delta V
=(O_1-O_0)AOV_0
+O_1(AOV_1-AOV_0).
\]

Volume/orders effect:

\[
(-45)\times400.000
=\boxed{-18.000.000\text{ VND}}.
\]

AOV effect:

\[
205\times100.000
=\boxed{+20.500.000\text{ VND}}.
\]

Đối soát:

\[
\boxed{-18.000.000+20.500.000
=+2.500.000\text{ VND}}.
\]

**Không gọi AOV effect là price effect thuần túy** nếu AOV thay đổi bởi basket mix, coupons, taxes, currency, cancellations, discounts hoặc upsell. “AOV component” là tên chính xác hơn trừ khi đã tách giá, mix sản phẩm và discounts.

### 9.2. Symmetric decomposition của revenue

Cũng ví dụ trên, chia interaction đều:

\[
\mathrm{OrdersEffect}_{sym}
=(O_1-O_0)\frac{AOV_0+AOV_1}{2}
=(-45)(450.000)
=\boxed{-20.250.000\text{ VND}},
\]

\[
\mathrm{AOVEffect}_{sym}
=(AOV_1-AOV_0)\frac{O_0+O_1}{2}
=(100.000)(227{,}5)
=\boxed{+22.750.000\text{ VND}}.
\]

Tổng:

\[
\boxed{-20.250.000+22.750.000
=+2.500.000\text{ VND}}.
\]

Kết quả từng thành phần khác phương pháp “volume trước” ở mục 9.1, **nhưng cả hai cùng khớp tổng**. Người báo cáo phải ghi phương pháp để kỳ sau không so lệch convention.

### 9.3. Khi revenue tăng nhưng gross profit giảm

**Mở rộng cùng tình huống doanh thu độc lập:** Giả sử variable cost:

- P0 = **60 triệu VND**.
- P1 = **70 triệu VND**.

Gross/contribution profit theo định nghĩa giả định \(G=V-C\):

| Metric | P0 | P1 | Chênh lệch |
| --- | ---: | ---: | ---: |
| Revenue | 100 triệu | 102,5 triệu | **+2,5 triệu** |
| Variable cost | 60 triệu | 70 triệu | **+10 triệu** |
| **Profit \(V-C\)** | **40 triệu** | **32,5 triệu** | **−7,5 triệu** |

\[
\boxed{\Delta G=\Delta V-\Delta C
=2{,}5-10=-7{,}5\text{ triệu VND}}.
\]

Profit margin theo định nghĩa này:

\[
\mathrm{Margin}_0=40/100=\boxed{40\%},
\]

\[
\mathrm{Margin}_1=32{,}5/102{,}5
\approx\boxed{31{,}71\%}.
\]

**Revenue +2,5% không đồng nghĩa lợi nhuận tăng**. Còn phải phân tích cost/unit, refunds, channel acquisition, fulfillment và accounting definitions. Không tự cộng booking-count drivers (đơn vị đơn), revenue drivers (VND) và margin contributions (pp) trong cùng một waterfall.

### 9.4. Stock metrics và ratio-of-sums

- **Count/flow additive:** orders, revenue trong cùng currency và recognition scope → cộng nhóm/period đúng grain.
- **Ratio:** conversion, take rate, failure rate, refund rate → recompute từ **tổng numerator/tổng denominator**, không cộng từng rates.
- **Stock:** active subscriptions cuối ngày, MRR snapshot, ending inventory → chụp as-of; không cộng 30 snapshots để gọi đó là closing stock.
- **Average:** AOV=\(\mathrm{Revenue}/\mathrm{Orders}\), time-to-convert mean=\(\sum time/\#events\) → tổng numerator/denominator, không simple mean từ nhóm có sizes khác nhau.
- **Quantile/median:** không additive; group medians không thể weighted-average đơn giản thành global median, cần distribution/microdata hoặc phác đồ khác.

Trước khi làm contribution waterfall, hãy ghi **phép cộng hợp lệ của metric**; nếu không, một bảng biểu đẹp có thể dựa trên đại số sai.

## 10. Độ sâu phân khúc làm thay đổi cách gắn nhãn “driver”

### 10.1. Nhìn hai kênh mà chưa tách New/Returning

Gộp bốn nhóm fixture thành hai nhóm Organic và Paid:

| Channel | Sessions P0 | Bookings P0 | CR P0 | Sessions P1 | Bookings P1 | CR P1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Organic | **600** | **160** | **26,67%** | **300** | **86** | **28,67%** |
| Paid | **400** | **90** | **22,50%** | **700** | **119** | **17,00%** |
| **TỔNG** | **1.000** | **250** | **25,00%** | **1.000** | **205** | **20,50%** |

Nếu chỉ nhìn channel, kết luận có vẻ là: **Organic tốt hơn ~2 pp, Paid tệ hơn −5,5 pp**. Nhưng tại tầng channel × customer_type:

- Paid New: rate **15%→15%** (không giảm).
- Paid Returning: **30%→29%** (chỉ −1 pp).
- Trong Paid, tỷ trọng New tăng từ **200/400=50%** lên **600/700≈85,71%**.

Vậy giảm rate Paid channel từ 22,5% xuống 17% chủ yếu đi kèm **mix của customer_type bên trong Paid**, chứ không phải mọi Paid traffic chuyển đổi kém hơn.

### 10.2. Phân rã cùng aggregate theo độ sâu khác nhau

Ở tầng channel (chỉ hai nhóm), dùng mix-before-within:

\[
\begin{aligned}
\mathrm{Mix}_{channel}
&=(0{,}3-0{,}6)\frac{160}{600}
+(0{,}7-0{,}4)\frac{90}{400}\\
&=-0{,}08+0{,}0675\\
&=\boxed{-1{,}25\text{ pp}}.
\end{aligned}
\]

Within-channel:

\[
\begin{aligned}
\mathrm{Within}_{channel}
&=0{,}3\left(\frac{86}{300}-\frac{160}{600}\right)\\
&\quad+0{,}7\left(\frac{119}{700}-\frac{90}{400}\right)\\
&=0{,}006-0{,}0385\\
&=\boxed{-3{,}25\text{ pp}}.
\end{aligned}
\]

\[
\boxed{-1{,}25-3{,}25=-4{,}5\text{ pp}}.
\]

Ở tầng **bốn nhóm chi tiết**, mix=−5,0 pp, within=+0,5 pp. **Không có mâu thuẫn**: khái niệm within **phụ thuộc cách định nghĩa group**. Ở tầng channel, thay đổi cơ cấu New/Returning **nằm bên trong channel** nên hiện lên như một phần của “within-channel change”. Ở tầng channel × customer_type, chính thay đổi này được ghi vào **mix**.

### 10.3. Hierarchical decomposition và double counting

Một báo cáo drill-down có thể đi:

~~~text
Aggregate conversion giảm −4,5 pp
   ↓ 2 groups (Channel)
   Channel-level mix −1,25 pp
   Channel-level within −3,25 pp
   ↓ drill Paid channel's within
   New/Returning composition within Paid
   + within-New/Returning rates
~~~

Các nhánh ở tầng sâu giải thích **một phần của nhánh tầng trên**. **Không cộng toàn bộ level-2 contributions vào level-1 contributions**; làm vậy double count biến động. Dashboard nên cho người dùng **chọn cấp drill-down**, hiển thị ràng buộc phân rã và một total reconciliation tại mỗi cấp.

### 10.4. Một ứng dụng Simpson's paradox

Simpson's paradox mô tả tình huống quan hệ/tỷ lệ tổng thể có thể khác hoặc đảo chiều so với các phân nhóm do **composition weights khác nhau**. Fixture này cho thấy **aggregate giảm −4,5 pp** trong khi **hai nhóm Organic tăng +2 pp, Paid New giữ nguyên, Paid Returning chỉ giảm −1 pp**. Không bắt buộc mọi nhóm đều tăng mới được gọi là compositional reversal; nên nói chính xác “**Simpson-style compositional effect**”, thay vì dùng tên nghịch lý để thay tính toán.

### 10.5. Drill-down có kế hoạch, tránh săn “nhóm tệ nhất”

Một cây phân tích có thể chứa:

- Channel → customer_type → device → geography → campaign → landing page.
- Segment → eligibility → data completeness → funnel step.
- Đội vận hành → market → holiday/calendar → shift.

Nếu chia hàng trăm nhóm rồi chọn nhóm có delta cực đoan nhất, rất dễ gặp **multiple comparisons**, cỡ mẫu nhỏ, ngẫu nhiên hoặc selection sau nhìn dữ liệu. Nên:

1. Định nghĩa cây segmentation trước hoặc ghi rõ explorative.
2. Xem \(n\), numerator, exposure và coverage ở mọi node.
3. Đặt ngưỡng tối thiểu về quy mô/độ trưởng thành.
4. Tránh lấy tỷ lệ 0/1 sessions làm root cause.
5. Chỉ dùng drill-down như **đầu mối giả thuyết**, xác nhận ở dữ liệu/kỳ độc lập hoặc experiment.

## 11. Xác thực anomaly và data-quality trước khi nói “nguyên nhân”

### 11.1. Năm phép đối soát cần có

1. **Metric consistency:** cùng event type, unique session definition, conversion window, exclusions, timezone.
2. **Population consistency:** cả bốn nhóm phân hoạch đầy đủ, không mất Unknown traffic, không chuyển taxonomy giữa hai kỳ.
3. **Data completeness:** watermark đã qua hết conversion window, booking events và sessions sync đầy đủ cho cả hai kỳ.
4. **Arithmetic reconciliation:** \(\sum S_{t,g}=S_t\), \(\sum B_{t,g}=B_t\), \(\sum\Delta B_g=\Delta B\), mix+within=\(\Delta r\).
5. **Comparability:** cùng ngày trong tuần, chiến dịch, seasonality, lễ/giờ mở và products được xem, hoặc dùng baseline điều chỉnh hợp lý.

Nếu một trong các điều kiện này sai, **trước tiên đánh dấu DATA QUALITY / DEFINITION CHANGE**, không lập tức đưa ra “marketing làm giảm conversion”.

### 11.2. Một lỗi tracking có thể làm mix đổi giả

**Tình huống chẩn đoán, không thay số fixture:** Giả sử một bản phát hành mới làm sessions vốn Organic bị gán Paid; tổng sessions không đổi. Khi đó bảng mix có thể cho Paid tăng và Organic giảm mà **nguồn gốc acquisition thực không đổi**.

Kiểm tra:

- Event instrumentation/deployment logs.
- UTM mapping và attribution default khi missing.
- Tỷ lệ Unknown/Unattributed, device/session identifier resets.
- Raw referral/channel labels trước và sau release.
- So song song một version tracking cũ/mới nếu có thể.
- Các số đối soát độc lập từ web analytics/marketing platform, hiểu khác biệt định nghĩa.

Nếu đúng là reclassification, decomposition vẫn khớp bảng, nhưng **đó là nguyên nhân đo lường**, không phải thay đổi demand. Nên restate lịch sử cùng taxonomy nếu policy cho phép.

### 11.3. Kỳ chưa đủ conversion window tạo drop giả

Một session ngày cuối kỳ có thể hoàn tất booking sau 48 giờ. Nếu P1 chưa mature nhưng P0 đã mature, numerator P1 thấp giả:

- **Sessions denominator** có thể cập nhật realtime.
- **Converting sessions numerator** cần thời gian chờ.

Giải pháp: khóa cùng **as-of cutoff và maturity rule**, hoặc báo *preliminary*; không dùng early P1 để kết luận rate drop khi event outcomes chưa chốt.

### 11.4. Một nhóm mất denominator không đơn giản có rate=0

Nếu nhóm mới xuất hiện ở P1 có \(S_{0,g}=0\), thì \(r_{0,g}=B_{0,g}/0\) **không xác định**. Công thức mix-before-within ở nhóm đó **không thể dùng trực tiếp** nếu tự bịa baseline rate 0.

Các cách có thể xem xét:

- Chọn một **taxonomy chung** gom nhóm đủ overlap.
- Báo **new/vanished group** riêng và dùng attribution method có convention được duyệt.
- Dùng mô hình có regularization/hierarchical pooling **với uncertainty** để ước tính rate baseline giả định, nhưng không coi estimate là observed.
- Thử decomposition ở tầng group rộng hơn để có support.

Một nhóm có **S0=0, B0=0** là hợp lệ về bookkeeping nhưng **conversion rate 0/0 không được báo bằng 0**.

### 11.5. Khi numerator/denominator đến từ bảng khác nhau

Nếu booking events là đơn hàng còn sessions là web events, cần thống nhất:

- Deduplicate order_id và session_id, session re-entry.
- Join on correct identity/time windows, không nhân rows.
- Attribution window (booking trong 24h/7 ngày?) giống nhau hai kỳ.
- Internal/test traffic, bots, refunds/cancellations.
- Người dùng dùng nhiều thiết bị và các session không độc lập.
- Snapshot date as-of và correction/restatement policy.

Một count có vẻ chính xác đến từng đơn **vẫn có thể sai** nếu JOIN fanout hoặc misaligned attribution windows.

## 12. Từ contribution đến giả thuyết cần điều tra

### 12.1. Hypothesis tree dựa trên số học

**Phát hiện đã xác minh về mặt bảng**: \(\Delta r=-4{,}5\) pp; mix −5,0 pp; within +0,5 pp. Trong mix có tâm hóa, Paid New −4,0 pp là driver lớn nhất theo convention đã chọn.

Các nhánh cần phân biệt:

| Giả thuyết | Dữ liệu hỗ trợ hiện có | Cần bằng chứng gì thêm? |
| --- | --- | --- |
| **H1: phân bổ thêm traffic sang Paid New thực** | Share Paid New 20%→60% | Campaign budgets **as-of**, impressions/clicks, attribution consistency |
| **H2: Organic Returning traffic mất thực** | Sessions OR 200→100 | SEO/referrals, retention/CRM, downtime, cohort eligibility |
| **H3: Tracking đổi nguồn gốc sessions** | Share shifts lớn, tổng sessions bằng nhau | Deployment logs, raw UTM/referrer, alternate instrumentation |
| **H4: Quality kém ở Paid New subsegment** | CR Paid New =15% ở cả hai kỳ | Landing pages, device/geography mix, bot rate, within-Paid New drill |
| **H5: Sản phẩm làm conversion giảm** | Aggregate drop, PR giảm1 pp | Phân tích trước/sau có controls, experiment, funnel step, errors |
| **H6: Data latency/missing conversions** | Chưa có bằng chứng về nguồn trong fixture | Watermark, delayed booking counts, event ingestion |

**H1 chưa được xác nhận chỉ vì share Paid New tăng**; share là **kết quả** cần giải thích, không phải chứng cứ tự động rằng ngân sách đã tăng.

### 12.2. Evidence ladder

| Mức độ chứng cứ | Có thể nói | Chưa thể nói |
| --- | --- | --- |
| **Tầng 1: đối soát bảng** | Rate tổng −4,5 pp, mix −5 pp theo convention | “Marketing gây drop” |
| **Tầng 2: audit instrumentation** | Không có data gap/taxonomy change đã tìm thấy | “Đã loại mọi bias” |
| **Tầng 3: vận hành/campaign logs** | Share Paid New đổi cùng lịch chiến dịch | “Chính campaign gây thay đổi” nếu targeting đồng biến |
| **Tầng 4: replicated patterns/sensitivity** | Mix effect ổn định qua kỳ, segment khác | “Nguyên nhân đã chắc chắn” |
| **Tầng 5: causal identification** | Thử nghiệm/thiết kế với assumptions rõ hỗ trợ effect | Ngoại suy vượt population/exposure được kiểm tra |

Trong báo cáo, ghi riêng **observation**, **hypothesis**, **test planned**, **owner** và **decision status**. Cách này tránh trình bày attribution arithmetic thành causal claim.

### 12.3. Một kế hoạch kiểm chứng trong thực tế

1. **Data Engineering:** xác nhận session schema, unique IDs, source freshness và conversion attribution window.
2. **Marketing Ops:** lấy campaign-plan history, ngân sách/targeting, thay đổi paid acquisition trước–sau.
3. **Product Analytics:** drill Paid New theo device, landing page, market và funnel step, kiểm tra sample sizes.
4. **CRM/Retention:** phân tích lý do returning share giảm, thay đổi cohort definitions.
5. **Experimentation:** nếu muốn thay targeting hoặc campaign allocation, dùng randomized holdout hoặc rollout kiểm soát khi khả thi.
6. **Decision makers:** xem tác động trên **bookings, gross profit, CAC, LTV, retention** và guardrails, không tối ưu conversion tổng bằng cách loại bỏ traffic thấp nhưng có thể mang thêm doanh thu dài hạn.

### 12.4. Phân biệt “làm CR tăng” và “làm business tốt hơn”

Giả sử Paid New có CR 15% nhưng nhiều sessions mới. Nếu cắt toàn bộ Paid New, tổng conversion rate **có thể tăng cơ học** vì mẫu số toàn nền tảng bớt nhóm có rate thấp, **dù số booking tuyệt đối giảm** và doanh thu/khách mới sụt. Đây là hiện tượng tối ưu **ratio thay vì mục tiêu kinh doanh**, dễ tạo metric gaming.

Luôn báo song song: eligible sessions, booking counts, conversion, revenue/contribution profit, customer quality và long-term outcomes. **Mục tiêu cuối có thể không phải CR cao nhất.**

## 13. Thực hành Python: tái dựng bảng và đối soát data contract

Đoạn mã dưới dùng **Python 3, pandas, NumPy và Matplotlib**. Không cần dữ liệu hoặc file bên ngoài. Các blocks chạy **theo thứ tự trong cùng một Python session**; dữ liệu được khai báo ngay tại bài. Bài không thực thi mã trong quy trình viết nội dung; các assertions cho phép người học kiểm tra khi thực hành.

### 13.1. Tạo bảng long với 8 hàng

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

records = [
    # period, channel, customer_type, eligible sessions, converters
    ("P0", "Organic", "New", 400, 80),
    ("P0", "Organic", "Returning", 200, 80),
    ("P0", "Paid", "New", 200, 30),
    ("P0", "Paid", "Returning", 200, 60),
    ("P1", "Organic", "New", 200, 44),
    ("P1", "Organic", "Returning", 100, 42),
    ("P1", "Paid", "New", 600, 90),
    ("P1", "Paid", "Returning", 100, 29),
]
raw = pd.DataFrame(
    records,
    columns=[
        "period", "channel", "customer_type",
        "sessions", "conversions"
    ]
)
raw["group"] = (
    raw["channel"] + " / " + raw["customer_type"]
)
raw["rate"] = raw["conversions"] / raw["sessions"]

assert len(raw) == 8
assert not raw.duplicated([
    "period", "channel", "customer_type"
]).any()
assert set(raw["period"]) == {"P0", "P1"}
assert set(raw["channel"]) == {"Organic", "Paid"}
assert set(raw["customer_type"]) == {"New", "Returning"}
assert raw["sessions"].gt(0).all()
assert raw["conversions"].ge(0).all()
assert raw["conversions"].le(raw["sessions"]).all()
assert raw.groupby("period").size().to_dict() == {
    "P0": 4, "P1": 4
}
print(raw.to_string(index=False))
~~~

**Vì sao kiểm tra uniqueness ở grain period×channel×customer_type?** Bảng này **đã tổng hợp**: mỗi kỳ và nhóm chỉ có một dòng. Nếu nguồn thực là session-level, phải deduplicate session IDs và map group trước khi aggregate. Một JOIN raw conversions × marketing touches có thể nhân dòng và làm lệch cả tử số/mẫu số.

### 13.2. Đối soát tổng theo kỳ

~~~python
totals = (
    raw.groupby("period")[["sessions", "conversions"]]
    .sum()
    .sort_index()
)
totals["conversion_rate"] = (
    totals["conversions"] / totals["sessions"]
)

assert totals.loc["P0", "sessions"] == 1000
assert totals.loc["P1", "sessions"] == 1000
assert totals.loc["P0", "conversions"] == 250
assert totals.loc["P1", "conversions"] == 205
assert np.isclose(
    totals.loc["P0", "conversion_rate"], 0.25
)
assert np.isclose(
    totals.loc["P1", "conversion_rate"], 0.205
)

delta_booking = int(
    totals.loc["P1", "conversions"] -
    totals.loc["P0", "conversions"]
)
delta_rate = float(
    totals.loc["P1", "conversion_rate"] -
    totals.loc["P0", "conversion_rate"]
)
assert delta_booking == -45
assert np.isclose(delta_rate, -0.045)

print(totals.to_string())
print("Bookings delta:", delta_booking)
print("CR delta (percentage points):", 100*delta_rate)
~~~

**Trong production:** Hai kỳ cần cùng data maturity và attribution window; câu lệnh SUM có thể chạy đúng dù P1 còn thiếu delayed conversions. Chỉ khi chất lượng đầu vào đạt, mới công bố delta làm business anomaly.

## 14. Thực hành Python: group contributions và mix/within

### 14.1. Chuyển bảng long sang hai cột kỳ

~~~python
wide = raw.pivot(
    index=["channel", "customer_type"],
    columns="period",
    values=["sessions", "conversions"]
)
wide = wide.sort_index()

group = pd.DataFrame({
    "channel": wide.index.get_level_values(0),
    "customer_type": wide.index.get_level_values(1),
    "S0": wide[("sessions", "P0")].to_numpy(),
    "S1": wide[("sessions", "P1")].to_numpy(),
    "B0": wide[("conversions", "P0")].to_numpy(),
    "B1": wide[("conversions", "P1")].to_numpy(),
})
group["group"] = (
    group["channel"] + " / " + group["customer_type"]
)

assert len(group) == 4
assert group["group"].is_unique
assert group["S0"].sum() == group["S1"].sum() == 1000
assert group["B0"].sum() == 250
assert group["B1"].sum() == 205

group["delta_B"] = group["B1"] - group["B0"]
group["r0"] = group["B0"] / group["S0"]
group["r1"] = group["B1"] / group["S1"]
group["w0"] = group["S0"] / group["S0"].sum()
group["w1"] = group["S1"] / group["S1"].sum()
group["delta_r"] = group["r1"] - group["r0"]
group["delta_w"] = group["w1"] - group["w0"]

assert group["delta_B"].tolist() == [-36, -38, 60, -31]
assert np.allclose(
    group["r0"].to_numpy(), [.20, .40, .15, .30]
)
assert np.allclose(
    group["r1"].to_numpy(), [.22, .42, .15, .29]
)
assert np.allclose(
    group["w0"].to_numpy(), [.40, .20, .20, .20]
)
assert np.allclose(
    group["w1"].to_numpy(), [.20, .10, .60, .10]
)
assert group["delta_B"].sum() == -45
print(group.round(5).to_string(index=False))
~~~

### 14.2. Baseline-mix, endpoint-within, direct group rate contribution

~~~python
R0 = float(totals.loc["P0", "conversion_rate"])
R1 = float(totals.loc["P1", "conversion_rate"])

group["mix_raw"] = (
    group["delta_w"] * group["r0"]
)
group["within_end"] = (
    group["w1"] * group["delta_r"]
)
group["delta_global_rate_by_group"] = (
    group["w1"] * group["r1"] -
    group["w0"] * group["r0"]
)
group["mix_centered"] = (
    group["delta_w"] * (group["r0"] - R0)
)

mix_effect = float(group["mix_raw"].sum())
within_effect = float(group["within_end"].sum())
mix_only_rate = float((group["w1"]*group["r0"]).sum())

assert np.isclose(R0, 0.25)
assert np.isclose(R1, 0.205)
assert np.isclose(mix_only_rate, 0.20)
assert np.isclose(mix_effect, -0.05)
assert np.isclose(within_effect, 0.005)
assert np.isclose(mix_effect + within_effect, R1-R0)
assert np.isclose(group["mix_centered"].sum(), mix_effect)
assert np.isclose(
    group["delta_global_rate_by_group"].sum(), R1-R0
)
assert np.allclose(
    group["mix_raw"]+group["within_end"],
    group["delta_global_rate_by_group"]
)

assert np.allclose(
    100*group["mix_centered"].to_numpy(),
    [1.0, -1.5, -4.0, -0.5]
)
assert np.allclose(
    100*group["within_end"].to_numpy(),
    [0.4, 0.2, 0.0, -0.1]
)

report = group[[
    "group", "S0", "B0", "S1", "B1", "delta_B"
]].copy()
report["mix_centered_pp"] = 100*group["mix_centered"]
report["within_pp"] = 100*group["within_end"]
report["direct_rate_contrib_pp"] = (
    100*group["delta_global_rate_by_group"]
)
print(report.round(3).to_string(index=False))
print({
    "mix_only_rate_pct": mix_only_rate*100,
    "mix_effect_pp": mix_effect*100,
    "within_effect_pp": within_effect*100,
    "total_delta_pp": (R1-R0)*100,
})
~~~

**Đọc đúng bảng output:** Cột delta_B có đơn vị **converting sessions**. Các cột *_pp là **điểm phần trăm đóng góp vào CR tổng**. Không cộng delta_B (đơn) với mix_centered_pp (pp). Khi kể “top driver”, nêu **phương pháp centered-at-R0** để tránh nhầm dấu Paid New với direct raw contribution của nhóm.

### 14.3. Symmetric decomposition và phép đối soát thứ tự

~~~python
group["mix_sym"] = (
    group["delta_w"] * (group["r0"]+group["r1"])/2
)
group["within_sym"] = (
    group["delta_r"] * (group["w0"]+group["w1"])/2
)
group["mix_end_rate"] = (
    group["delta_w"] * group["r1"]
)
group["within_baseline_share"] = (
    group["w0"] * group["delta_r"]
)

assert np.isclose(group["mix_sym"].sum(), -0.0525)
assert np.isclose(group["within_sym"].sum(), 0.0075)
assert np.isclose(group["mix_end_rate"].sum(), -0.055)
assert np.isclose(group["within_baseline_share"].sum(), 0.01)

for method in [
    ("mix_raw", "within_end"),
    ("mix_end_rate", "within_baseline_share"),
    ("mix_sym", "within_sym"),
]:
    left, right = method
    assert np.allclose(
        group[left]+group[right],
        group["delta_global_rate_by_group"]
    )
    assert np.isclose(
        group[left].sum()+group[right].sum(),
        R1-R0
    )
print("All three decomposition conventions reconcile exactly.")
~~~

**Quan trọng:** Kiểm định một phương pháp ở cấp nhóm **và** cấp tổng. Nếu chỉ kiểm tra global sum, một sai sót dấu trong nhóm A có thể bị nhóm B bù ngẫu nhiên. Nếu không có overlap giữa hai kỳ, rate division cần quy tắc riêng; code này cố ý yêu cầu **S0,S1>0 ở mọi nhóm**.

## 15. Trực quan hóa contribution và waterfall

### 15.1. Waterfall biến động số booking

~~~python
changes = group["delta_B"].tolist()
labels = group["group"].tolist()

current = float(group["B0"].sum())
floors, heights, ends = [], [], []
for step in changes:
    new_value = current + float(step)
    floors.append(min(current, new_value))
    heights.append(abs(float(step)))
    ends.append(new_value)
    current = new_value

assert np.isclose(current, group["B1"].sum())
assert np.isclose(current, 205)

fig, ax = plt.subplots(figsize=(11, 5))
ax.bar(0, 250, label="P0 total")
for i, (bottom, height, step) in enumerate(
    zip(floors, heights, changes), start=1
):
    ax.bar(i, height, bottom=bottom)
    ax.text(
        i, bottom+height+3, f"{step:+d}",
        ha="center", fontsize=9
    )
ax.bar(len(changes)+1, 205, label="P1 total")
ax.set_xticks(range(len(changes)+2))
ax.set_xticklabels(
    ["P0"] + labels + ["P1"], rotation=30, ha="right"
)
ax.set_ylabel("Converting sessions (số lượng)")
ax.set_title("Waterfall đóng góp số booking: 250 → 205")
ax.grid(axis="y", alpha=0.25)
ax.legend()
plt.tight_layout()
plt.show()
~~~

Đây là waterfall **số booking**. Thanh Paid New +60 là một offset lớn, **không chứng minh Paid New cải thiện conversion**. Để phân tích rate tổng, cần một biểu đồ khác với đơn vị **pp**.

### 15.2. Biểu đồ mix-centered và within-rate contributions

~~~python
x = np.arange(len(group))
width = 0.37
fig, ax = plt.subplots(figsize=(11, 5))

ax.bar(
    x-width/2,
    100*group["mix_centered"],
    width=width,
    label="Mix centered @ global P0 rate (pp)"
)
ax.bar(
    x+width/2,
    100*group["within_end"],
    width=width,
    label="Within @ final shares (pp)"
)
ax.axhline(0, linestyle="--")
ax.set_xticks(x)
ax.set_xticklabels(group["group"], rotation=25, ha="right")
ax.set_ylabel("Đóng góp vào thay đổi CR (điểm phần trăm)")
ax.set_title(
    "Phân rã CR tổng −4,5 pp: mix −5,0 pp, within +0,5 pp"
)
ax.legend()
ax.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.show()
~~~

**Không so chiều cao thanh booking-count với thanh mix pp**. Chúng có **metric và mẫu số khác nhau**, dù đều liên quan đến cùng chuỗi sự kiện. Nên luôn đặt unit ở trục y và trong label.

### 15.3. Drill-down ở channel level

~~~python
channel = (
    raw.groupby(["period", "channel"], as_index=False)[
        ["sessions", "conversions"]
    ].sum()
)
channel["rate"] = (
    channel["conversions"] / channel["sessions"]
)
p_ch = channel.pivot(
    index="channel",
    columns="period",
    values=["sessions", "conversions"]
)
ch = pd.DataFrame({
    "channel": p_ch.index,
    "S0": p_ch[("sessions", "P0")].to_numpy(),
    "S1": p_ch[("sessions", "P1")].to_numpy(),
    "B0": p_ch[("conversions", "P0")].to_numpy(),
    "B1": p_ch[("conversions", "P1")].to_numpy(),
})
ch["w0"] = ch["S0"]/ch["S0"].sum()
ch["w1"] = ch["S1"]/ch["S1"].sum()
ch["r0"] = ch["B0"]/ch["S0"]
ch["r1"] = ch["B1"]/ch["S1"]
ch["mix"] = (ch["w1"]-ch["w0"])*ch["r0"]
ch["within"] = ch["w1"]*(ch["r1"]-ch["r0"])

assert np.isclose(ch["mix"].sum(), -0.0125)
assert np.isclose(ch["within"].sum(), -0.0325)
assert np.isclose(
    ch["mix"].sum()+ch["within"].sum(),
    R1-R0
)
print(ch.round(5).to_string(index=False))
~~~

**Độ sâu phân nhóm thay đổi cách gắn nhãn mix/within**: channel-level mix −1,25 pp khác 4-group mix −5,0 pp, do phần mix của New/Returning nằm **bên trong channel** nếu chỉ quan sát hai channel. Đừng cộng hai cấp với nhau.

## 16. Thực hành Python: volume, rate, AOV và profit bridges

### 16.1. Helper để không nhầm percentage với percentage point

~~~python
def ratio_change_report(n0, d0, n1, d1):
    """Numerator, denominator; d0/d1 strictly positive."""
    if d0 <= 0 or d1 <= 0:
        raise ValueError("Denominators must be positive")
    old = n0/d0
    new = n1/d1
    return {
        "rate0": old,
        "rate1": new,
        "delta_percentage_points": 100*(new-old),
        "relative_change_pct": (
            100*(new-old)/old
            if old != 0 else np.nan
        ),
    }

main_ratio = ratio_change_report(250, 1000, 205, 1000)
assert np.isclose(
    main_ratio["delta_percentage_points"], -4.5
)
assert np.isclose(
    main_ratio["relative_change_pct"], -18
)
print(main_ratio)
~~~

**Hai kết quả có mẫu số khác nhau**: delta pp lấy hiệu hai rates, relative % lấy delta chia baseline rate. Một alert “CR giảm 18%” có thể đúng theo biến động tương đối, nhưng khác câu “CR giảm 18 pp”.

### 16.2. Tình huống sessions tăng từ 1.000 lên 1.200

~~~python
# Separate hypothetical scenario, NOT the four-group fixture.
S0_alt, B0_alt = 1000, 250
S1_alt, B1_alt = 1200, 264

r0_alt = B0_alt/S0_alt
r1_alt = B1_alt/S1_alt
volume_effect = (S1_alt-S0_alt)*r0_alt
rate_effect = S1_alt*(r1_alt-r0_alt)

assert np.isclose(r0_alt, 0.25)
assert np.isclose(r1_alt, 0.22)
assert np.isclose(volume_effect, 50.0)
assert np.isclose(rate_effect, -36.0)
assert np.isclose(
    volume_effect+rate_effect, B1_alt-B0_alt
)
print({
    "booking_change": B1_alt-B0_alt,
    "volume_effect_bookings": volume_effect,
    "rate_effect_bookings": rate_effect,
})
~~~

**Đơn vị:** volume effect và rate effect đều tính bằng **converting sessions**. Nếu đổi sang **điểm phần trăm**, phải thay công thức/estimand; không dùng cùng số +50 và −36 để giải thích trực tiếp chênh tỷ lệ −3 pp.

### 16.3. Tình huống AOV độc lập

~~~python
# Separate hypothetical scenario: same units/currency within periods.
orders0, aov0 = 250, 400_000
orders1, aov1 = 205, 500_000
revenue0 = orders0*aov0
revenue1 = orders1*aov1

orders_component = (orders1-orders0)*aov0
aov_component = orders1*(aov1-aov0)

orders_sym = (
    (orders1-orders0)*(aov0+aov1)/2
)
aov_sym = (
    (aov1-aov0)*(orders0+orders1)/2
)

assert revenue0 == 100_000_000
assert revenue1 == 102_500_000
assert orders_component == -18_000_000
assert aov_component == 20_500_000
assert np.isclose(
    orders_component+aov_component,
    revenue1-revenue0
)
assert np.isclose(orders_sym, -20_250_000)
assert np.isclose(aov_sym, 22_750_000)
assert np.isclose(
    orders_sym+aov_sym, revenue1-revenue0
)

cost0, cost1 = 60_000_000, 70_000_000
profit0 = revenue0-cost0
profit1 = revenue1-cost1
assert profit0 == 40_000_000
assert profit1 == 32_500_000
assert profit1-profit0 == -7_500_000
assert np.isclose(profit0/revenue0, 0.40)
assert np.isclose(
    profit1/revenue1, 32.5/102.5
)

print({
    "revenue_change_VND": revenue1-revenue0,
    "orders_effect_VND": orders_component,
    "AOV_effect_VND": aov_component,
    "profit_change_VND": profit1-profit0,
})
~~~

**Các con số 250/205 orders ở tình huống doanh thu chỉ để minh họa phép nhân**, không phải phép chứng minh AOV thực của 4 nhóm conversion fixture. Không suy từ 205 converting sessions rằng tất cả có đúng một order và revenue thực tế đã được ghi nhận nếu không có định nghĩa nguồn phù hợp.

## 17. Thực hành Python: quality checks, driver priority và export

### 17.1. Mẫu checklist tự động

~~~python
def validate_segmented_table(source):
    required = [
        "period", "channel", "customer_type",
        "sessions", "conversions"
    ]
    if not set(required).issubset(source.columns):
        raise ValueError("Missing required columns")
    if source[required].isna().any().any():
        raise ValueError("Missing grain/metric fields")
    if source.duplicated([
        "period", "channel", "customer_type"
    ]).any():
        raise ValueError("Duplicate aggregate group keys")
    if not source["sessions"].gt(0).all():
        raise ValueError("Cannot compute group rate with S<=0")
    if (
        source["conversions"].lt(0).any() or
        source["conversions"].gt(source["sessions"]).any()
    ):
        raise ValueError("Invalid numerator/denominator")
    sets = [
        set(map(tuple, part[["channel", "customer_type"]]
                .to_numpy()))
        for _, part in source.groupby("period")
    ]
    if len(sets) != 2 or sets[0] != sets[1]:
        raise ValueError(
            "Group support differs; decomposition needs a policy"
        )
    return True

assert validate_segmented_table(raw)

# Controlled quality-test scenario: a duplicate is rejected.
with_duplicate = pd.concat(
    [raw, raw.iloc[[0]]], ignore_index=True
)
try:
    validate_segmented_table(with_duplicate)
except ValueError as err:
    assert "Duplicate" in str(err)
else:
    raise AssertionError("Duplicate was not rejected")
~~~

**Đây là technical validation, chưa đủ business validation.** Với dữ liệu thật, cần thêm source reconciliation, Unknown groups, late conversion window, schema version, privacy, bot filtering và time-zone/calendar quality.

### 17.2. Bảng ưu tiên điều tra, không phải bảng kết luận nhân quả

~~~python
priority = report[[
    "group", "S0", "S1", "B0", "B1",
    "delta_B", "mix_centered_pp", "within_pp"
]].copy()
priority["abs_mix_pressure_pp"] = (
    priority["mix_centered_pp"].abs()
)
priority = priority.sort_values(
    "mix_centered_pp",
    ascending=True
).reset_index(drop=True)

assert priority.iloc[0]["group"] == "Paid / New"
assert np.isclose(
    priority.iloc[0]["mix_centered_pp"], -4.0
)
print(priority.round(3).to_string(index=False))
~~~

**Dòng Paid New ở vị trí đầu là “điểm kiểm tra trước” theo quy ước mix-centered**, không phải nhóm gây thiệt hại và không phải xác nhận có lỗi chiến dịch. Nếu kiểm định instrumentation cho thấy gán channel sai, thứ tự ưu tiên sẽ chuyển sang kiểm tra data pipeline. Nếu phân nhóm Paid New là traffic thực tăng đúng kế hoạch và tạo contribution profit tốt, quyết định kinh doanh có thể khác việc tối đa hóa CR.

### 17.3. Format một output máy đọc có metadata

~~~python
attribution_summary = pd.DataFrame([{
    "metric": "session_to_booking_conversion",
    "unit": "fraction",
    "period_base": "P0",
    "period_alert": "P1",
    "group_grain": "channel x customer_type",
    "convention": "mix_base_rates_then_within_end_shares",
    "center_reference_rate": R0,
    "base_rate": R0,
    "alert_rate": R1,
    "delta_rate_pp": 100*(R1-R0),
    "mix_effect_pp": 100*mix_effect,
    "within_effect_pp": 100*within_effect,
    "base_sessions": int(group["S0"].sum()),
    "alert_sessions": int(group["S1"].sum()),
    "base_conversions": int(group["B0"].sum()),
    "alert_conversions": int(group["B1"].sum()),
    "arithmetic_reconciliation": bool(
        np.isclose(mix_effect+within_effect, R1-R0)
    ),
    "causal_conclusion": "NOT_IDENTIFIED",
    "data_quality": "ASSUMED_COMPLETE_FOR_DEMO",
}])
assert attribution_summary.iloc[0][
    "arithmetic_reconciliation"
]
print(attribution_summary.T.to_string(header=False))
~~~

Một báo cáo production nên còn có **metric definition/version, data-source snapshots, period start/end local timezone, campaign plan vintage, source completeness, analysis owner, detection threshold, freshness và caveats**. Không lưu file xuất mới trong workflow worker hiện tại; code chỉ in bảng để người học quan sát.

## 18. Thống kê bất định: arithmetic contribution không phải kiểm định

### 18.1. “Khớp tổng” không chứng minh thay đổi đáng tin cậy

Decomposition là **identity của bảng đã ghi nhận**. Nếu bảng có sampling variability, tracking errors hoặc user/session dependence, các khoản mix/within vẫn tính được nhưng **không tự có độ tin cậy**. Cần hỏi:

- Population của eligible sessions là toàn bộ traffic hay sample?
- Một user có nhiều sessions, cần cluster theo user/account không?
- Hai kỳ có overlap người dùng, cần matched/clustered methods không?
- Group labels có measurement error, seasonality hay changed taxonomy?
- Chọn kỳ so sánh có phải vì thấy chênh lớn nhất trong rất nhiều kỳ?
- Alert được kích hoạt sau khi kiểm tra nhiều metrics và segments hay đã pre-register?

### 18.2. Approximate CI cho chênh tỷ lệ tổng — điều kiện mạnh

**Ví dụ tính điều kiện:** Nếu mỗi eligible session là một Bernoulli trial độc lập, hai kỳ không chồng người dùng, sample ngẫu nhiên và conversion definition ổn định:

\[
\operatorname{SE}(\widehat r_1-\widehat r_0)
\approx\sqrt{
\frac{\widehat r_0(1-\widehat r_0)}{S_0}
+\frac{\widehat r_1(1-\widehat r_1)}{S_1}
}.
\]

Với \(r_0=0{,}25, r_1=0{,}205, S_0=S_1=1000\):

\[
\operatorname{SE}\approx
\sqrt{0{,}25(0{,}75)/1000+0{,}205(0{,}795)/1000}
\approx\boxed{0{,}01872=1{,}872\text{ pp}}.
\]

Wald-style 95% interval minh họa:

\[
-0{,}045\pm1{,}96(0{,}01872)
\approx\boxed{[-0{,}0817;\,-0{,}0083]}
\]

hay **[−8,17;−0,83] pp**. Đây **không phải interval đã kiểm chứng cho production**: người dùng có nhiều sessions, groups không ngẫu nhiên, hai kỳ có thể phụ thuộc, measurement bias, post-alert selection và nhiều phép thử có thể khiến SE trên sai.

~~~python
se_independent_sessions = np.sqrt(
    R0*(1-R0)/1000 + R1*(1-R1)/1000
)
low = R1-R0-1.96*se_independent_sessions
high = R1-R0+1.96*se_independent_sessions

assert np.isclose(
    se_independent_sessions, 0.018721, atol=1e-5
)
assert -0.083 < low < -0.08
assert -0.01 < high < -0.007
print({
    "illustrative_SE_pp": 100*se_independent_sessions,
    "illustrative_95CI_pp": (100*low, 100*high),
    "assumption": "independent session-level Bernoulli trials"
})
~~~

### 18.3. Bootstrap contribution uncertainty cần đúng cấp lấy mẫu

Nếu có dữ liệu **session-level** có user_id, một cách kiểm tra là bootstrap **user clusters** (resample users chứ không tách sessions của một user ra độc lập), xây lại:

1. Tử số/mẫu số và group shares ở từng kỳ.
2. Tổng \(\Delta r\) và các khoản mix/within theo đúng convention.
3. Empirical distribution và bootstrap quantiles mỗi khoản.

Nếu cần so cùng user qua hai kỳ, cân nhắc resample **cùng user across periods** để giữ dependence. Với marketing cohorts nhiều stores/time blocks, cần bootstrap theo đúng unit/study design. Một bảng **8 dòng aggregate** trong bài không chứa user-level clusters, nên **không thể tự giả vờ có cluster bootstrap hợp lệ chỉ từ 8 dòng này**.

### 18.4. Nhiều phân khúc làm rủi ro cherry-picking tăng

Nếu tự động tìm nhóm có delta cực đoan nhất trong 500 cặp phân khúc và 30 metrics, số false alerts/nghiệm thu giả có thể cao. Có thể:

- Chốt KPI/alert threshold trước, dùng multiple-testing controls khi appropriate.
- Tách discovery và confirmation periods.
- Dùng hierarchical models/partial pooling nếu nhiều nhóm nhỏ.
- Đặt ngưỡng volume, uniqueness, freshness và hiệu quả kinh doanh.
- Báo confidence/uncertainty nhưng không đồng nhất “p<0,05” với nguyên nhân.

**Root-cause narrative cần evidence trực tiếp về cơ chế**, không chỉ significant contribution.

## 19. Thực hành base R: tái dựng bảng và phân rã nhóm

Phần R sau **độc lập với Python** và chỉ dùng **base R**. Tất cả số liệu được khai báo lại chính xác, không cần file ngoài. Chạy các khối R theo thứ tự trong cùng R session.

### 19.1. Tạo bảng 8 nhóm×kỳ và kiểm tra dữ liệu

~~~r
raw <- data.frame(
  period = rep(c("P0", "P1"), each=4),
  channel = rep(
    c("Organic", "Organic", "Paid", "Paid"),
    times=2
  ),
  customer_type = rep(
    c("New", "Returning", "New", "Returning"),
    times=2
  ),
  sessions = c(
    400, 200, 200, 200,
    200, 100, 600, 100
  ),
  conversions = c(
    80, 80, 30, 60,
    44, 42, 90, 29
  ),
  stringsAsFactors=FALSE
)
raw$group <- paste(
  raw$channel, raw$customer_type, sep=" / "
)
raw$rate <- raw$conversions/raw$sessions

keys <- paste(raw$period, raw$group, sep="|")
stopifnot(
  nrow(raw)==8L,
  !anyDuplicated(keys),
  all(raw$sessions>0),
  all(raw$conversions>=0),
  all(raw$conversions<=raw$sessions),
  sum(raw$sessions[raw$period=="P0"])==1000,
  sum(raw$sessions[raw$period=="P1"])==1000,
  sum(raw$conversions[raw$period=="P0"])==250,
  sum(raw$conversions[raw$period=="P1"])==205
)
print(raw)
~~~

### 19.2. Ghép dữ liệu cùng nhóm của hai kỳ

~~~r
p0 <- raw[
  raw$period=="P0",
  c("group", "channel", "customer_type",
    "sessions", "conversions")
]
p1 <- raw[
  raw$period=="P1",
  c("group", "channel", "customer_type",
    "sessions", "conversions")
]
p0 <- p0[order(p0$channel,p0$customer_type), ]
p1 <- p1[order(p1$channel,p1$customer_type), ]
rownames(p0) <- NULL
rownames(p1) <- NULL
stopifnot(identical(p0$group,p1$group))

seg <- data.frame(
  group=p0$group,
  S0=p0$sessions, S1=p1$sessions,
  B0=p0$conversions, B1=p1$conversions,
  stringsAsFactors=FALSE
)
seg$delta_B <- seg$B1-seg$B0
seg$r0 <- seg$B0/seg$S0
seg$r1 <- seg$B1/seg$S1
seg$w0 <- seg$S0/sum(seg$S0)
seg$w1 <- seg$S1/sum(seg$S1)
seg$delta_r <- seg$r1-seg$r0
seg$delta_w <- seg$w1-seg$w0

stopifnot(
  identical(
    seg$group,
    c(
      "Organic / New", "Organic / Returning",
      "Paid / New", "Paid / Returning"
    )
  ),
  all(seg$delta_B==c(-36,-38,60,-31)),
  all(abs(seg$r0-c(.20,.40,.15,.30))<1e-12),
  all(abs(seg$r1-c(.22,.42,.15,.29))<1e-12),
  all(abs(seg$w0-c(.40,.20,.20,.20))<1e-12),
  all(abs(seg$w1-c(.20,.10,.60,.10))<1e-12),
  sum(seg$delta_B)==-45
)
print(seg)
~~~

### 19.3. Mix-before-within và tâm hóa tại CR baseline

~~~r
R0 <- sum(seg$B0)/sum(seg$S0)
R1 <- sum(seg$B1)/sum(seg$S1)

seg$mix_raw <- seg$delta_w*seg$r0
seg$within_end <- seg$w1*seg$delta_r
seg$delta_global_rate_by_group <- (
  seg$w1*seg$r1-seg$w0*seg$r0
)
seg$mix_centered <- seg$delta_w*(seg$r0-R0)

mix_effect <- sum(seg$mix_raw)
within_effect <- sum(seg$within_end)
mix_only_rate <- sum(seg$w1*seg$r0)

stopifnot(
  abs(R0-.25)<1e-12,
  abs(R1-.205)<1e-12,
  abs(mix_only_rate-.20)<1e-12,
  abs(mix_effect-(-.05))<1e-12,
  abs(within_effect-.005)<1e-12,
  abs(mix_effect+within_effect-(R1-R0))<1e-12,
  abs(sum(seg$mix_centered)-mix_effect)<1e-12,
  all(abs(seg$mix_raw+seg$within_end -
          seg$delta_global_rate_by_group)<1e-12),
  all(abs(100*seg$mix_centered -
          c(1,-1.5,-4,-.5))<1e-12),
  all(abs(100*seg$within_end -
          c(.4,.2,0,-.1))<1e-12)
)

report <- data.frame(
  group=seg$group,
  delta_bookings=seg$delta_B,
  mix_centered_pp=100*seg$mix_centered,
  within_pp=100*seg$within_end,
  group_rate_contribution_pp=
    100*seg$delta_global_rate_by_group
)
print(report)
print(c(
  original_rate=R0,
  mix_only_rate=mix_only_rate,
  final_rate=R1,
  mix_effect_pp=100*mix_effect,
  within_effect_pp=100*within_effect,
  total_delta_pp=100*(R1-R0)
))
~~~

Nhận xét tương tự Python: trong decomposition mix-centered, **Paid / New −4 pp** là tác nhân cơ cấu lớn nhất; within toàn bộ bù **+0,5 pp**, tổng **−4,5 pp**. Đây là **nhãn đóng góp số học**, không phải ước lượng incremental campaign effect.

### 19.4. Symmetric và reverse-order decomposition trong R

~~~r
seg$mix_sym <- (
  seg$delta_w*(seg$r0+seg$r1)/2
)
seg$within_sym <- (
  seg$delta_r*(seg$w0+seg$w1)/2
)
seg$mix_at_final_rates <- seg$delta_w*seg$r1
seg$within_at_base_shares <- seg$w0*seg$delta_r

stopifnot(
  abs(sum(seg$mix_sym)+.0525)<1e-12,
  abs(sum(seg$within_sym)-.0075)<1e-12,
  abs(sum(seg$mix_at_final_rates)+.055)<1e-12,
  abs(sum(seg$within_at_base_shares)-.01)<1e-12,
  all(abs(seg$mix_sym+seg$within_sym -
          seg$delta_global_rate_by_group)<1e-12),
  all(abs(
    seg$mix_at_final_rates+seg$within_at_base_shares -
      seg$delta_global_rate_by_group
  )<1e-12)
)
print(data.frame(
  convention=c(
    "base-mix_then_end-within",
    "end-mix_then_base-within",
    "symmetric_midpoint"
  ),
  mix_pp=c(
    100*sum(seg$mix_raw),
    100*sum(seg$mix_at_final_rates),
    100*sum(seg$mix_sym)
  ),
  within_pp=c(
    100*sum(seg$within_end),
    100*sum(seg$within_at_base_shares),
    100*sum(seg$within_sym)
  )
))
~~~

### 19.5. Biểu đồ so mix-centered và within

~~~r
oldpar <- par(mar=c(10,5,4,2))
barplot(
  rbind(
    mix_centered=100*seg$mix_centered,
    within_rate=100*seg$within_end
  ),
  beside=TRUE,
  names.arg=seg$group,
  las=2,
  ylab="Đóng góp vào CR (điểm phần trăm)",
  main="Mix centered −5,0 pp; within +0,5 pp",
  legend.text=c("Mix centered", "Within rate"),
  args.legend=list(x="topright", bty="n")
)
abline(h=0,lty=2)
par(oldpar)
~~~

**Đơn vị biểu đồ là pp**, không phải số booking. Nếu dashboard có cả hai metric, cần hai axes/biểu đồ riêng hoặc ghi rõ các đơn vị trong bảng.

## 20. Thực hành base R: chỉ số dạng tích và drill-down channel

### 20.1. Sessions × conversion rate

~~~r
# Independent scenario, NOT appended to main seg table.
S0_alt <- 1000
B0_alt <- 250
S1_alt <- 1200
B1_alt <- 264
r0_alt <- B0_alt/S0_alt
r1_alt <- B1_alt/S1_alt

volume_effect <- (S1_alt-S0_alt)*r0_alt
rate_effect <- S1_alt*(r1_alt-r0_alt)

stopifnot(
  abs(r0_alt-.25)<1e-12,
  abs(r1_alt-.22)<1e-12,
  abs(volume_effect-50)<1e-12,
  abs(rate_effect-(-36))<1e-12,
  abs(volume_effect+rate_effect-14)<1e-12
)
print(c(
  booking_delta=B1_alt-B0_alt,
  volume_component=volume_effect,
  rate_component=rate_effect
))
~~~

### 20.2. Orders × AOV, sau đó trừ variable cost

~~~r
# Independent revenue/cost scenario, currency is VND.
orders0 <- 250
orders1 <- 205
aov0 <- 400000
aov1 <- 500000
revenue0 <- orders0*aov0
revenue1 <- orders1*aov1

orders_effect <- (orders1-orders0)*aov0
aov_effect <- orders1*(aov1-aov0)

cost0 <- 60000000
cost1 <- 70000000
profit0 <- revenue0-cost0
profit1 <- revenue1-cost1

stopifnot(
  revenue0==100000000,
  revenue1==102500000,
  orders_effect== -18000000,
  aov_effect==20500000,
  orders_effect+aov_effect==2500000,
  profit0==40000000,
  profit1==32500000,
  profit1-profit0== -7500000,
  abs(profit1/revenue1-32.5/102.5)<1e-12
)
print(c(
  revenue_delta=revenue1-revenue0,
  orders_effect_VND=orders_effect,
  AOV_effect_VND=aov_effect,
  profit_delta=profit1-profit0
))
~~~

### 20.3. Khi gộp còn hai channels

~~~r
ch <- aggregate(
  cbind(sessions,conversions) ~ period + channel,
  data=raw,
  FUN=sum
)
ch0 <- ch[ch$period=="P0", ]
ch1 <- ch[ch$period=="P1", ]
ch0 <- ch0[order(ch0$channel), ]
ch1 <- ch1[order(ch1$channel), ]
stopifnot(identical(ch0$channel,ch1$channel))

ch_w0 <- ch0$sessions/sum(ch0$sessions)
ch_w1 <- ch1$sessions/sum(ch1$sessions)
ch_r0 <- ch0$conversions/ch0$sessions
ch_r1 <- ch1$conversions/ch1$sessions

ch_mix <- sum((ch_w1-ch_w0)*ch_r0)
ch_within <- sum(ch_w1*(ch_r1-ch_r0))

stopifnot(
  abs(ch_mix-(-.0125))<1e-12,
  abs(ch_within-(-.0325))<1e-12,
  abs(ch_mix+ch_within-(R1-R0))<1e-12
)
print(data.frame(
  channel=ch0$channel,
  sessions_P0=ch0$sessions,
  sessions_P1=ch1$sessions,
  rate_P0=ch_r0,
  rate_P1=ch_r1
))
print(c(
  channel_mix_pp=100*ch_mix,
  channel_within_pp=100*ch_within
))
~~~

Trong hai nhóm channels, mix ≈**−1,25 pp** và within ≈**−3,25 pp**. Khi drill thành bốn groups channel×customer_type, mix=**−5,0 pp**, within=**+0,5 pp**. **Không chồng các cấp đóng góp**: đây là hai lăng kính của cùng −4,5 pp.

## 21. Mẫu báo cáo điều tra bất thường có trách nhiệm

### 21.1. Scorecard cho fixture đã đối soát số học

| Nhóm thông tin | Kết quả |
| --- | --- |
| **Alert metric** | Session-to-booking conversion rate |
| **Kỳ so sánh** | P0→P1, giả định cùng scope, timezone và maturity |
| **Grain báo cáo** | Một group=channel×customer_type×period |
| **Eligible sessions** | 1.000→1.000 (**0%**) |
| **Converting sessions** | 250→205 (**−45; −18%**) |
| **Conversion rate** | **25,0%→20,5%** |
| **CR absolute change** | **−4,5 pp** |
| **CR relative change** | **−18%** |
| **Mix-only counterfactual** | **20,0%** |
| **Mix contribution** | **−5,0 pp** (rates P0) |
| **Within-rate contribution** | **+0,5 pp** (shares P1) |
| **Largest negative centered-mix group** | **Paid New −4,0 pp** |
| **Paid New sessions share** | **20%→60%** |
| **Group-level rate changes** | ON +2 pp, OR +2 pp, PN 0 pp, PR −1 pp |
| **Validation of arithmetic** | PASS by construction |
| **Data source audit** | **Chưa có dữ liệu thực để xác minh** |
| **Causal conclusion** | **NOT IDENTIFIED** |
| **Next question** | Tại sao share Paid New thay đổi mạnh? |

**Không ghi “DATA QUALITY=PASS” chỉ vì các phép cộng khớp.** Fixture chỉ chứng minh số học của dữ liệu giả định. Trên production, data-quality status phải dựa vào nguồn, migration/taxonomy, watermark và đối soát độc lập.

### 21.2. Mẫu kết luận ngắn cho lãnh đạo

> “Trong bảng minh họa đã đối soát, conversion rate tổng giảm từ **25% xuống 20,5% (−4,5 điểm phần trăm)**, trong khi tổng eligible sessions giữ nguyên 1.000 và converting sessions giảm 45. Phân rã theo **channel × New/Returning**, dùng quy tắc **giữ rate P0 khi đổi tỷ trọng, rồi cập nhật rate P1**, cho thấy **mix contribution −5,0 pp** được **within-group rate contribution +0,5 pp** bù một phần. Trong cách phân bổ mix đã tâm hóa tại rate P0 của toàn nền tảng, **Paid New có contribution −4,0 pp**, đi kèm share sessions tăng từ 20% lên 60% và rate nhóm giữ ở 15%. Kết quả **chỉ xác định vị trí và mức đóng góp số học**; chưa có bằng chứng rằng một chiến dịch hay thay đổi sản phẩm gây ra kết quả. Việc tiếp theo là đối soát tracking/channel mapping và data completeness, sau đó kiểm tra thay đổi campaign/targeting và phân bổ khách mới trước khi đề xuất thay ngân sách.”

Một bản báo cáo tốt có **metric definition, phương pháp decomposition, unit, kỳ, assumptions, reconciliation và action owner**. Tránh một câu kết luận kiểu “Paid New làm mất 4% chuyển đổi nên cắt chiến dịch” — vì −4 pp là **mix-centered attribution**, không phải mất 4% khách hay causal effect, và việc cắt Paid New có thể làm mất bookings tuyệt đối.

### 21.3. Template follow-up hypotheses theo ưu tiên

| Ưu tiên | Giả thuyết | Kiểm tra đầu tiên | Owner đề xuất | Quyết định sau kiểm tra |
| --- | --- | --- | --- | --- |
| **P0** | Tracking làm lệch Organic/Paid | Raw referrers, UTM mapping, deployment timeline | Data Engineering | Restate/hold dashboard nếu lỗi |
| **P0** | P1 conversion chưa mature | Event watermark, attribution window | Analytics/Data Engineering | Gắn preliminary, lùi cutoff |
| **P1** | Paid New traffic thực tăng theo plan | Campaign plans as-of, budget allocation | Marketing Ops | Đánh giá chất lượng/incrementality |
| **P1** | Organic Returning traffic mất | SEO/CRM, retained cohorts, traffic sources | Growth/CRM | Audit chương trình giữ chân |
| **P1** | Mix trong Paid New đổi theo device/region | Segment drill-down và sample sizes | Product Analytics | Kiểm tra landing/funnel |
| **P2** | Paid Returning rate giảm thật | Error logs, funnel step, holdout | Product/QA | Experiment có controls |

Những nhãn **P0/P1/P2** ở đây là ví dụ **thứ tự ưu tiên kiểm tra**, không phải mã kỳ P0/P1 của dữ liệu. Khi ghi vào hệ thống công việc, nên đổi sang **Urgent/High/Medium** để tránh hiểu nhầm.

## 22. Quy trình production: tránh chốt giả thuyết sớm

### 22.1. Sự kiện nào tạo thành chuỗi evidence?

1. **Alert record:** metric_id, rule/version, baseline logic, anomaly timestamp, current/expected, severity.
2. **Data snapshot:** query/source tables, metric version, cohort definition, timezone, P0/P1 boundaries, maturity cutoff.
3. **Segmentation contract:** nhóm có overlap không, “New” tính theo profile hay lần mua đầu tiên, channel attribution window.
4. **Contributor table:** S0/B0/r0/w0, S1/B1/r1/w1, group deltas, mix/within, total reconciliation.
5. **Driver tree:** metric components (volume×rate, revenue=orders×AOV, profit=revenue−cost), chọn đúng đơn vị.
6. **Hypothesis/evidence:** tracking, campaign, seasonality, data latency, product incident.
7. **Statistical/causal follow-up:** uncertainty hoặc experiment phù hợp; không giả danh accounting decomposition là counterfactual.
8. **Decision & monitoring:** owner, action, business guardrails, điều kiện rollback, thời gian tái kiểm tra.

### 22.2. Hệ thống metadata cần lưu

| Field | Ví dụ/ý nghĩa |
| --- | --- |
| **metric_id** | session_to_booking_conversion |
| **numerator_definition** | Unique eligible sessions with qualified booking |
| **denominator_definition** | Unique eligible sessions |
| **period_base/alert** | Same local time windows with mature data |
| **timezone** | Explicit IANA timezone of business metric |
| **segment_dimensions** | channel×customer_type |
| **taxonomy_version** | Attribution and new/returning logic |
| **source_version / watermark** | Ingestion maturity |
| **method** | Baseline-rate mix then final-weight within |
| **mix_reference** | r0=25% for centered contributions |
| **alert_rule_version** | Threshold/model, seasonality policy |
| **business_guards** | Orders, revenue/profit, quality, retention |
| **reconciliation_status** | Delta booking, delta rate, components |
| **causal_identification_status** | Not identified / experiment planned / identified under assumptions |
| **analysis_owner / reviewed_at** | Accountability |

Không nên để dashboard có một cột “reason=Paid New” mà không lưu **attribution convention, taxonomy version và data-quality status**; người xem sẽ nhầm “đóng góp” với “chứng minh nguyên nhân”.

### 22.3. Phân tích root cause có thể thất bại theo ba cách

**Loại 1 — Sai đầu vào:** một số conversions chưa được sync; campaign taxonomy đổi; dữ liệu P0/P1 không có cùng definition. Cách xử lý: khôi phục và version nguồn, tính lại attribution.

**Loại 2 — Đúng đại số nhưng sai câu hỏi:** dùng \(\Delta B_g\) để giải thích drop của CR, lấy rates trung bình không trọng số, dùng nhóm overlap, hoặc trộn đơn vị VND/đơn/pp. Cách xử lý: metric algebra và denominator phải rõ.

**Loại 3 — Đúng đóng góp nhưng kết luận nguyên nhân vượt dữ liệu:** thấy Paid New share tăng nên kết luận campaign đã gây thất bại và đề nghị cắt ngân sách. Cách xử lý: hypothesis testing, business guardrails và causal design khi cần.

Một quy trình trưởng thành phải phân biệt cả ba, không chỉ tô màu bảng đóng góp.

### 22.4. Khi nào cần tạm hoãn hành động?

Tạm hoãn hành động lớn nếu:

- Alert P1 đang **incomplete** hoặc còn trong conversion window.
- Attribution taxonomy hoặc session ID system vừa thay đổi.
- Một contributor phụ thuộc 5 sessions nhưng bị xếp lớn theo tỷ lệ cực đoan.
- Số nhóm kiểm tra quá nhiều nhưng không có confirmation.
- Đề xuất chỉ làm tăng CR bằng cách cắt traffic, chưa đo revenue, profit, retention hoặc CAC.
- Có dấu hiệu bot traffic, migration, outage hoặc tracking mismatch.

**Không cần chờ một causal experiment cho mọi bug rõ ràng:** nếu log cho thấy booking events bị drop do pipeline, việc sửa pipeline là hành động kỹ thuật phù hợp. Nhưng nếu quyết định phân bổ lại marketing budget dựa trên “campaign gây giảm CR”, cần bằng chứng phù hợp với rủi ro và quy mô quyết định.

## 23. Các sai lầm phổ biến trong contribution analysis

| Sai lầm | Vì sao sai? | Cách làm |
| --- | --- | --- |
| **Average bốn rates rồi gọi global CR** | Nhóm có sessions khác nhau | Weighted average theo denominator |
| **Cộng group booking delta rồi coi là driver của rate** | Count vs ratio khác đơn vị | Decompose rate theo shares × rates |
| **Đọc −4,5 pp thành −4,5% tương đối** | Khác phép tính | Báo cả pp và relative % |
| **Cộng relative changes từng nhóm** | Không có algebra cộng tương ứng | Dùng total numerator/denominator |
| **Coi Paid New +60 bookings là tăng efficiency** | Rate Paid New giữ nguyên 15% | Báo counts và rates riêng |
| **Coi Organic Returning giảm38 bookings là conversion kém** | Rate nhóm tăng 40→42% | Tách volume/share khỏi rate |
| **Đọc mix raw +6pp của Paid New như lợi ích cơ cấu** | Chỉ là contribution của own share×rate | Center mix quanh global reference |
| **Cộng mix raw và mix centered** | Hai cách phân bổ cùng mix effect | Chọn một presentation convention |
| **Dùng mix−5pp của cách A + within+1pp cách B** | Trộn đường đi counterfactual | Giữ cùng một decomposition |
| **Bỏ interaction \(\Delta w\Delta r\)** | Không khớp tổng | Explicit allocation hoặc three-factor |
| **Tự gọi symmetric decomposition là causal** | Symmetry chỉ là convention | Có causal identification riêng |
| **Cộng channel-level + 4-group decompositions** | Double count nested contributions | Drill down từng cấp, không sum cross-level |
| **Groups overlap/Unknown bị loại** | Total không đối soát | Partition/crosswalk, unknown group |
| **Cho group S0=0 có r0=0** | 0/0 không xác định | New-group handling policy |
| **JOIN raw events làm nhân sessions** | Numerator/denominator sai | Dedup và aggregate đúng grain |
| **P1 chưa đủ conversion window** | Numerator bị censoring | Mature cutoff, preliminary flag |
| **Tracking change xem như demand change** | Mix có thể chuyển vì taxonomy | Instrumentation audit, restatement |
| **Không so cùng calendar/holiday** | Seasonality làm false alert | Matched baseline/time adjustment |
| **Dùng revenue=orders×AOV rồi gọi AOV là giá thuần** | AOV bị mix/discount ảnh hưởng | Tách basket mix, discount nếu cần |
| **Cộng stock snapshots như flow** | Stock không cộng thời gian | As-of snapshot |
| **Lấy group median weighted mean** | Median không additive | Distribution-aware method |
| **Dùng chart volume/VND/pp chung một axis** | Đơn vị không tương thích | Biểu đồ riêng |
| **Chỉ hiển thị top negative và giấu offsets** | Net không giải thích được | Gross negative, offsets, net |
| **Lấy \(|\Delta_g|/|\Delta|\) như shares luôn cộng100%** | Offsets có thể gây >100% | Ghi gross/net contributions |
| **Coi rate change statistical significant vì identity khớp** | Algebra không đo sampling uncertainty | SE/cluster/bootstrap theo design |
| **Báo p nhỏ là “root cause xác nhận”** | Significance không bằng causality | Mechanism/experiment |
| **Tìm trong hàng trăm segments rồi chọn worst** | Multiple testing/cherry-picking | Confirmation, sample thresholds |
| **Cắt nhóm thấp CR để tối ưu dashboard** | Có thể mất orders/profit/LTV | Business guardrails/ROI |
| **Không lưu metric/method/source version** | Không audit được | Snapshot/version/owner |

## 24. Checklist trước khi chốt root-cause memo

### 24.1. Data quality và contract

- [ ] Metric target xác định rõ: booking count, converting sessions, conversion rate hay revenue?
- [ ] Numerator và denominator cùng eligibility, attribution window và local timezone.
- [ ] Source đầy đủ và P1 không bị right-censoring do conversion delay.
- [ ] Cùng định nghĩa New/Returning, Organic/Paid và mapping version giữa P0/P1.
- [ ] Mỗi session thuộc **một** group leaf; Unknown/Unattributed không bị xóa.
- [ ] Không double-count session/order events từ JOIN hoặc retries.
- [ ] Nếu count khác population, phân biệt unique sessions vs unique orders.
- [ ] Kiểm tra lịch, campaigns, holidays, downtime và đồng thời effects.

### 24.2. Reconciliation và decomposition

- [ ] P0: S=1000, B=250, CR=25%.
- [ ] P1: S=1000, B=205, CR=20,5%.
- [ ] \(\Delta B=-45\), \(\Delta CR=-4,5\) pp, relative CR change −18%.
- [ ] Group deltas: **−36, −38, +60, −31**; tổng −45.
- [ ] Shares P0: 40/20/20/20%; P1: 20/10/60/10%.
- [ ] Rates P0: 20/40/15/30%; P1: 22/42/15/29%.
- [ ] Mix-only counterfactual =20%, mix effect **−5 pp**.
- [ ] Within effect **+0,5 pp**, tổng **−4,5 pp**.
- [ ] Centered-mix Paid New =**−4 pp**; tổng centered mix=−5 pp.
- [ ] Không cộng mix-centered và mix-raw như hai yếu tố riêng.
- [ ] Nếu dùng symmetric: mix **−5,25 pp**, within **+0,75 pp**.
- [ ] Channel-level decomposition riêng: mix **−1,25 pp**, within **−3,25 pp**; không cộng với four-group decomposition.
- [ ] Mọi dòng contribution ghi **đơn vị pp, count hoặc VND** và phương pháp.

### 24.3. Từ giả thuyết tới quyết định

- [ ] Đã tách **data-quality incident**, **composition shift** và **within-group performance**.
- [ ] Có hypothesis tree cho campaign, tracking, organic loss, cohort/market/device và funnel.
- [ ] Có evidence source, owner và next test cho từng giả thuyết.
- [ ] Có quy trình significance/uncertainty phù hợp với sample dependence/multiple comparisons.
- [ ] Không đọc decomposition là causal effect mà chưa có identification.
- [ ] Có guardrails volume bookings, revenue, profit, CAC/LTV, churn và customer quality.
- [ ] Báo rõ preliminary vs verified, sample-size limitations và metric version.
- [ ] Có cơ chế monitor sau khi điều chỉnh chiến dịch hoặc tracking.

## 25. Bài tập thực hành

**Bài A–E** sử dụng đúng fixture chính bốn nhóm ở mục 3. **Bài F** gồm hai tình huống phụ độc lập được ghi rõ; **Bài G–H** là câu hỏi kiểm soát quy trình và ra quyết định, không thêm dữ liệu vào fixture. Đừng đọc phần đáp án trước khi tự giải.

### Bài A — Xác định anomaly và weighted conversion

Một nền tảng có bốn nhóm:

| Nhóm | S0 | B0 | S1 | B1 |
| --- | ---: | ---: | ---: | ---: |
| Organic New | 400 | 80 | 200 | 44 |
| Organic Returning | 200 | 80 | 100 | 42 |
| Paid New | 200 | 30 | 600 | 90 |
| Paid Returning | 200 | 60 | 100 | 29 |

1. Tính tổng eligible sessions và converting sessions của từng kỳ.
2. Tính conversion rate toàn nền tảng từng kỳ.
3. Tính chênh lệch CR bằng **điểm phần trăm** và **% tương đối**.
4. Tính tỷ lệ của mỗi nhóm hai kỳ và so hai nhóm tăng, một nhóm không đổi, một nhóm giảm.
5. Tính trung bình không trọng số của bốn rates P0 và giải thích vì sao nó **không phải** conversion rate toàn nền tảng P0.
6. Tỷ trọng Paid New theo denominator là bao nhiêu ở mỗi kỳ?
7. Nếu P1 chỉ mới thu thập 1 ngày trong cửa sổ booking chuyển đổi 48 giờ, số 205 có được gọi là final không? Vì sao?

### Bài B — Phân tích đóng góp số booking

Giữ nguyên bốn nhóm của bài A.

1. Tính \(\Delta B_g=B_{1,g}-B_{0,g}\) của từng nhóm.
2. Tính tổng bốn contributions và đối soát với net booking change.
3. Tính tổng **gross negative** và **positive offset**.
4. Nhóm nào giảm bookings nhiều nhất về số tuyệt đối?
5. Nhóm đó có conversion rate giảm không?
6. Tại sao Paid New +60 bookings không chứng minh hiệu suất Paid New đã cải thiện?
7. Có được xếp \(|\Delta B_g|/45\) thành “tỷ trọng đóng góp vào giảm CR” cộng lại 100% không?

### Bài C — Mix-before-within: viết công thức và tính tay

Dùng:

\[
\Delta r=\sum_g(w_{1,g}-w_{0,g})r_{0,g}
+\sum_gw_{1,g}(r_{1,g}-r_{0,g}).
\]

1. Liệt kê \(w_0,w_1,r_0,r_1\) của bốn nhóm.
2. Tính **mix-only counterfactual** \(\sum_gw_{1,g}r_{0,g}\).
3. Tính mix contribution và within-rate contribution cho từng nhóm, đơn vị pp.
4. Tính tổng mix, tổng within và net CR change.
5. Tính trực tiếp \(\Delta(wr)_g=w_{1,g}r_{1,g}-w_{0,g}r_{0,g}\) cho từng nhóm.
6. Vì sao direct contribution của Paid New là **+6 pp** nhưng tổng CR lại giảm?
7. Trong công thức trên, interaction \(\Delta w\Delta r\) được phân bổ vào phần nào?
8. Có được nói mix −5 pp là causal impact của campaign trên conversion không?

### Bài D — Mix có tâm hóa: thay đổi cơ sở cho trực giác đúng

Lấy \(r_*=r_0=25\%\):

\[
\mathrm{MixCentered}_g=(w_{1,g}-w_{0,g})(r_{0,g}-r_0).
\]

1. Tính mix-centered contribution của cả bốn nhóm, đơn vị pp.
2. Nhóm nào có mức âm lớn nhất?
3. Giải thích vì sao Organic New giảm tỷ trọng nhưng có **mix-centered contribution dương**.
4. Tổng centered mix có bằng mix raw không? Tại sao?
5. Vì sao không được cộng mix raw và mix centered?
6. Nếu chọn mức reference khác 25%, tổng mix có thay đổi không?
7. Vì sao centered mix contribution **không phải** câu trả lời “mỗi nhóm gây ra bao nhiêu mất mát nhân quả”?

### Bài E — Cách phân rã khác và phân cấp Channel

1. Dùng thứ tự **within trước, mix sau**, tính tổng within tại shares P0 và mix tại rates P1.
2. Dùng symmetric midpoint để tính tổng mix và within.
3. So với cách mix-before-within, những khoản nào thay đổi, khoản nào không đổi?
4. Gộp Organic New/Returning thành một channel; tính S/B/CR của Organic trong hai kỳ.
5. Gộp Paid New/Returning; tính S/B/CR của Paid trong hai kỳ.
6. Phân rã ở tầng hai channel, dùng mix P0 rate và within P1 shares; cho biết hai khoản.
7. Vì sao channel-level within −3,25 pp **không** nghĩa hai nhóm Paid ở tầng chi tiết đều giảm rates mạnh?
8. Có được cộng channel-level mix/within với four-group mix/within để có tổng “−9 pp” không?

### Bài F — Một KPI khác cần decomposition khác

**Tình huống F1 độc lập — volume×rate:**

- P0: S0=1.000 sessions, B0=250 bookings.
- P1: S1=1.200 sessions, B1=264 bookings.

1. Tính CR P0/P1 và chênh pp.
2. Tính \(\Delta B\).
3. Phân rã volume trước, rate sau: \((S_1-S_0)r_0\) và \(S_1(r_1-r_0)\).
4. Vì sao booking tăng nhưng conversion giảm không mâu thuẫn?

**Tình huống F2 độc lập — revenue×profit:**

- P0: Orders250, AOV400.000 VND, variable cost60 triệu VND.
- P1: Orders205, AOV500.000 VND, variable cost70 triệu VND.

5. Tính revenue của hai kỳ và \(\Delta V\).
6. Tách orders component và AOV component theo cách **orders trước, AOV sau**.
7. Tách lại theo **symmetric midpoint** và đối soát.
8. Tính profit theo \(V-C\) và thay đổi giữa hai kỳ.
9. Tính profit margin từng kỳ.
10. Vì sao không được gọi AOV component là price-effect thuần túy?

### Bài G — QA, bất định và nguyên nhân

1. Đặt ít nhất **sáu điều kiện cần xác minh** trước khi tin rằng traffic Paid New tăng thực sự.
2. Giả sử một user có nhiều sessions; điều kiện “1.000 session Bernoulli độc lập” có tự đúng không?
3. Trong ví dụ mẫu độc lập thuần túy, SE của \(\Delta r\) xấp xỉ bao nhiêu pp? Khoảng Wald 95% xấp xỉ ở đâu?
4. Vì sao CI đó chưa chắc hợp lệ với dữ liệu thật?
5. Nếu nhóm Paid New P0 có \(S_{0,g}=0\), công thức rate baseline gặp vấn đề gì?
6. Nếu nhóm customer_type “New” dựa trên trạng thái **sau** khi người dùng đặt booking, lỗi gì có thể xảy ra?
7. Tại sao nhiều phân khúc nhỏ và việc chỉ công bố nhóm tệ nhất khiến kết luận thiếu chắc chắn?
8. Cần evidence gì để nói chiến dịch cụ thể **gây** thay đổi booking/CR?

### Bài H — Phản biện một memo kết luận quá nhanh

Memo giả định viết:

> “Conversion giảm 4,5%, nguyên nhân chắc chắn là Paid New vì nhóm này tăng thêm 60 booking và chiếm 60% traffic. Tất cả nhóm Product đều hoạt động kém. Chúng tôi cộng bốn tỷ lệ chuyển đổi rồi chia cho 4 để tính CR tổng; waterfall dùng đơn, điểm phần trăm và VND cùng một trục. Kênh Paid giảm CR nên cần cắt ngay paid traffic; điều này sẽ tăng tổng booking. Phân rã có tổng −4,5 nên chứng minh nguyên nhân và độ tin cậy 95%. Không cần xem tracking vì số liệu cộng khớp. Chúng tôi đã cộng mix cấp Channel với mix cấp New/Returning để thấy tổng tác động lớn gấp đôi.”

1. Tìm ít nhất **mười lỗi hoặc kết luận vượt chứng cứ**.
2. Viết lại hai câu mô tả chính xác anomaly ở cấp tổng.
3. Viết lại hai câu mô tả contribution mix/within và Paid New theo đúng convention.
4. Kể sáu kiểm tra data-quality/measurement cần làm đầu tiên.
5. Đề xuất tối thiểu bốn **giả thuyết cơ chế** phân biệt nhau và nguồn dữ liệu xác minh.
6. Nếu quyết định phải đưa ra trước khi điều tra xong, cần bảo vệ business guardrails nào?
7. Viết một thông điệp điều hành 4–6 câu **không gán nhân quả và không khuyến nghị cắt ngân sách khi chưa có chứng cứ**.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** P0 \(S_0=400+200+200+200=\boxed{1000}\), \(B_0=80+80+30+60=\boxed{250}\); P1 \(S_1=200+100+600+100=\boxed{1000}\), \(B_1=44+42+90+29=\boxed{205}\). Rates P0 \(250/1000=\boxed{25\%}\), P1 \(205/1000=\boxed{20{,}5\%}\). Chênh tuyệt đối \(\boxed{-4{,}5\text{ pp}}\), tương đối \(-4{,}5/25=\boxed{-18\%}\). Rates nhóm ON **20→22%**, OR **40→42%**, PN **15→15%**, PR **30→29%**. Trung bình không trọng số P0 \( (20+40+15+30)/4=\boxed{26{,}25\%}\), khác 25% vì denominators S khác nhau; aggregate rate phải tính \(\sum B/\sum S\). Share Paid New P0 **200/1000=20%**, P1 **600/1000=60%**. Nếu P1 mới thu một phần cửa sổ conversion 48h, 205 chỉ là **preliminary**, không được báo final mà chưa kiểm tra maturity/watermark.

**Bài B.** Group booking changes lần lượt \(\boxed{-36,-38,+60,-31}\), tổng \(\boxed{-45}\). Gross negative \(-36-38-31=\boxed{-105}\), positive offset \(\boxed{+60}\), net **−45**. Organic Returning giảm booking lớn nhất **−38**, nhưng rate **tăng 40→42%**: giảm count chủ yếu đi cùng sessions share/volume giảm, không chứng minh hiệu suất xấu hơn. Paid New +60 booking vì sessions tăng **200→600**, trong khi rate giữ **15%**. Các tỷ lệ \(|\Delta B_g|/45\) có thể tổng >100% do offsets, không phải share của CR drop; cần phân rã ratio với denominator weights.

**Bài C.** Shares P0 ON/OR/PN/PR = \((0{,}4,0{,}2,0{,}2,0{,}2)\); P1 = \((0{,}2,0{,}1,0{,}6,0{,}1)\). Rates P0 \((0{,}20,0{,}40,0{,}15,0{,}30)\); P1 \((0{,}22,0{,}42,0{,}15,0{,}29)\). Mix-only rate \(0{,}2(0{,}20)+0{,}1(0{,}40)+0{,}6(0{,}15)+0{,}1(0{,}30)=\boxed{0{,}20=20\%}\). Mix contributions raw: **[−4,0;−4,0;+6,0;−3,0] pp**, tổng **−5,0 pp**. Within endpoint: **[+0,4;+0,2;0;−0,1] pp**, tổng **+0,5 pp**. Net **−4,5 pp**. Direct group contributions \(\Delta(wr)\): **[−3,6;−3,8;+6,0;−3,1] pp**, tổng −4,5 pp. PN direct +6 pp vì own weighted term tăng; phần sụt giảm của các nhóm khác nhiều hơn bù lại. Trong decomposition này, interaction \(\Delta w\Delta r\) được gán vào phần **within tại shares P1**. Tất cả là accounting/mix decomposition, **không phải causal campaign effect**.

**Bài D.** Với reference \(r_0=25\%\), mix-centered ON \( (-0{,}2)(0{,}20-0{,}25)=\boxed{+1{,}0\text{ pp}}\); OR \( (-0{,}1)(0{,}40-0{,}25)=\boxed{-1{,}5\text{ pp}}\); PN \( (+0{,}4)(0{,}15-0{,}25)=\boxed{-4{,}0\text{ pp}}\); PR \( (-0{,}1)(0{,}30-0{,}25)=\boxed{-0{,}5\text{ pp}}\). Tổng **−5,0 pp**, bằng raw mix vì \(\sum\Delta w=0\). PN âm lớn nhất trong convention này. ON share của một nhóm rate thấp hơn global trung bình giảm, làm **aggregate mix được cải thiện +1 pp** tương đối. Không cộng hai biểu diễn raw/centered cùng một effect. Với bất kỳ reference chung \(r_*\), tổng \(\sum\Delta w(r_{0,g}-r_*)\) không đổi; **phân bổ từng nhóm** có thể khác. “Causal losses” không được xác định bởi phép chọn reference.

**Bài E.** Reverse-order within \( \sum w_0\Delta r=\boxed{+1{,}0\text{ pp}}\); mix at final rates \( \sum\Delta w\,r_1=\boxed{-5{,}5\text{ pp}}\). Midpoint symmetric mix \( \boxed{-5{,}25\text{ pp}}\), within \(\boxed{+0{,}75\text{ pp}}\). Mọi phương pháp khớp **−4,5 pp** nhưng cách phân interaction khác. Organic channel P0 **600 sessions/160 conversions/26,67%**, P1 **300/86/28,67%**. Paid P0 **400/90/22,50%**, P1 **700/119/17,0%**. Channel-level mix \( \boxed{-1{,}25\text{ pp}}\), within \( \boxed{-3{,}25\text{ pp}}\). Trong Paid, New share tăng từ **50% lên 600/700≈85,71%**, có rate 15%, nên aggregate Paid rate giảm dù PN giữ rate15% và PR chỉ giảm1 pp. Channel-level và four-group decomposition là **hai cấp nhìn cùng một tổng**, không cộng cross-level để tạo tác động kép.

**Bài F.** F1: CR P0 \(250/1000=25\%\), P1 \(264/1200=22\%\), chênh **−3 pp**; \(\Delta B=264-250=\boxed{+14}\). Volume component \((1200-1000)0{,}25=\boxed{+50}\); rate component \(1200(0{,}22-0{,}25)=\boxed{-36}\); sum **+14**. Booking count tăng nhờ thêm sessions dù efficiency giảm; không mâu thuẫn. F2: revenue P0 \(250\times400.000=\boxed{100\text{ triệu VND}}\), P1 \(205\times500.000=\boxed{102{,}5\text{ triệu VND}}\), \(\Delta V=\boxed{+2{,}5\text{ triệu}}\). Orders-first component \((-45)\times400.000=\boxed{-18\text{ triệu}}\); AOV component \(205\times100.000=\boxed{+20{,}5\text{ triệu}}\). Symmetric orders effect \((-45)\times450.000=\boxed{-20{,}25\text{ triệu}}\), symmetric AOV effect \(100.000\times227{,}5=\boxed{+22{,}75\text{ triệu}}\); tổng +2,5 triệu. Profit P0 \(100-60=\boxed{40\text{ triệu}}\); P1 \(102{,}5-70=\boxed{32{,}5\text{ triệu}}\); delta **−7,5 triệu VND**. Margin P0 **40%**, P1 \(32{,}5/102{,}5\approx\boxed{31{,}71\%}\). AOV effect chứa giá, product/basket mix, discounts và scope; không tự là hiệu ứng thay đổi niêm yết giá.

**Bài G.** Các kiểm tra cần: (1) session IDs không duplicate; (2) channel attribution mapping/version; (3) customer_type được xác định tại session time, không dùng outcome tương lai; (4) booking conversion window mature và watermark; (5) không mất Unknown/Unattributed; (6) marketing spend/campaign plan history và actual attribution; (7) timezone/calendar comparability; (8) bots/devices và event retries; (9) count numerator/denominator không bị JOIN fanout. Nhiều sessions/user làm Bernoulli independence **không chắc đúng**; CI cần cluster/time dependence. Trong ví dụ **chỉ khi** giả định độc lập và hai kỳ không overlap, SE chênh ≈**1,872 pp**, Wald 95% khoảng **[−8,17;−0,83] pp**; không coi đây là interval đã xác minh cho dữ liệu sản phẩm thật. Nếu S0 group=0, \(B_0/S_0=0/0\) không xác định, phải có new-group convention hoặc chọn taxonomy có support. “New” dùng thông tin **sau booking** có thể là look-ahead leakage/selection do outcome quyết định segment. Tìm nhóm tệ nhất trong hàng trăm tests cần correction/confirmation; causal effect campaign cần experiment/holdout hoặc identification strategy kèm assumptions, không chỉ decomposition.

**Bài H.** Những lỗi: (1) −4,5 **pp**, không phải mặc nhiên −4,5% tương đối; (2) Paid New **+60 booking** không nghĩa nó làm CR tăng hay là root cause; (3) không phải mọi nhóm xấu đi; (4) average bốn tỷ lệ không trọng số sai; (5) waterfall trộn đơn/pp/VND sai đơn vị; (6) không kiểm tra denominator; (7) “cắt Paid” có thể giảm total bookings/profit; (8) decomposition khớp tổng không chứng minh causality; (9) decomposition không cung cấp tự động 95% confidence; (10) tracking có thể đổi mix giả; (11) chưa kiểm tra P1 watermark; (12) nested contributions bị double count; (13) chưa kiểm tra campaign plan thực; (14) New/Returning có thể bị phân loại sai. Mô tả tổng đúng: “Eligible sessions đều là **1.000** ở hai kỳ, conversions giảm **250→205**; CR tổng giảm **25%→20,5%**, tức **−4,5 pp** hay **−18% tương đối**.” Mô tả decomposition: “Theo quy tắc rates P0 rồi shares P1, **mix −5 pp, within +0,5 pp**; mix-centered Paid New **−4 pp** vì share **20→60%** vào nhóm baseline rate15% dưới mức toàn nền tảng25%.” Các kiểm tra: taxonomy/version, unique sessions/orders, attribution window, watermark, Unknown groups, holidays/calendar, raw UTM/referrers, bot flags. Giả thuyết riêng: campaign targeting làm tăng Paid New thực; organic returning giảm; tracking gán Organic sang Paid; source conversions trễ; device/landing mix thay. Guardrails: absolute bookings, revenue, profit, CAC, retention/long-term value, user experience. Memo đề xuất: “Tỷ lệ chuyển đổi của kỳ cảnh báo giảm **−4,5 pp** trên cùng 1.000 sessions mỗi kỳ. Phân rã cho thấy **cơ cấu traffic** là thành phần âm lớn nhất theo convention đã nêu và hiệu suất trong nhóm bù nhẹ. Share Paid New tăng lên 60% là một đầu mối điều tra, **chưa phải bằng chứng campaign gây giảm CR**. Chúng tôi sẽ kiểm tra tracking và data maturity, đối chiếu kế hoạch phân bổ marketing, rồi phân tích funnel/chi phí ở từng segment. Không nên cắt ngân sách chỉ dựa trên tỷ lệ tổng khi chưa hiểu thay đổi số booking, lợi nhuận và chất lượng khách.”

</details>

## 26. Ghi nhớ

- **Phát hiện bất thường ≠ phân rã đóng góp ≠ xác định nguyên nhân nhân quả.** Mỗi tầng đòi bằng chứng khác nhau.
- Với một **flow/additive metric**, contribution của nhóm là \(Y_{1,g}-Y_{0,g}\), tổng các nhóm phải bằng \(\Delta Y\).
- Với **ratio**, luôn dùng **tổng numerator/tổng denominator**, hay \(r_t=\sum_g w_{t,g}r_{t,g}\); không lấy trung bình giản đơn rates khi denominators khác nhau.
- Fixture: sessions **1.000→1.000**, converting sessions **250→205**, CR **25%→20,5%**, chênh **−4,5 pp** (**−18% tương đối**).
- Group booking deltas **−36, −38, +60, −31**, tổng −45; không dùng bảng này một mình để giải thích hiệu suất conversion.
- **Mix-before-within exact:** counterfactual mix-only 20%, **mix −5,0 pp**, **within +0,5 pp**, tổng −4,5 pp.
- **Centered-mix tại CR gốc25%:** Organic New **+1 pp**, Organic Returning **−1,5 pp**, Paid New **−4 pp**, Paid Returning **−0,5 pp**. Paid New là điểm điều tra mix ưu tiên, không phải kết luận causal.
- **Cách khác cũng đúng:** reverse-order mix −5,5 pp/within +1 pp; symmetric mix −5,25 pp/within +0,75 pp. Phải **công bố convention** và không trộn thành phần các phương pháp.
- Phân rã ở tầng Channel có mix −1,25 pp/within −3,25 pp, còn ở tầng Channel×Customer Type có mix −5 pp/within +0,5 pp. **Không double count các tầng drill-down**.
- Với **bookings = sessions × CR**, thay đổi numerator có thể tách volume effect và rate effect; **booking counts tăng trong khi CR giảm** là khả thi.
- Với **revenue = orders × AOV** và **profit = revenue − cost**, phải dùng đúng đơn vị VND, bookings/đơn hoặc pp; không gọi AOV change là price effect thuần.
- **Data quality trước root cause:** source completeness, conversion window, taxonomy/version, timezone, uniqueness, bot/Unknown group và reconciliation.
- **Attribution arithmetic không tự có CI hay causal identification.** Statistical uncertainty, group dependence và experiments cần được xử lý theo design riêng.
- Đừng tối ưu dashboard CR bằng cách xóa traffic có rate thấp nếu làm mất booking, revenue, contribution profit hoặc khách hàng dài hạn.

Trước khi kết luận nguyên nhân của một cảnh báo, hãy hỏi: **“Tôi đang giải thích biến động của tổng đếm hay tỷ lệ, nhóm có tạo thành một partition đúng không, các thành phần có khớp tổng cùng đơn vị không, và tôi có chứng cứ độc lập nào cho cơ chế gây ra thay đổi đó?”**








