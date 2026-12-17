# Kiểm tra tổng hợp đúng cấp và bảo toàn mẫu số khi lọc

## Mục tiêu học tập

Trong chương **Dashboard phân tích** của module **DATA_ANALYTICS**, một dashboard có thể vẽ đúng kỹ thuật nhưng đưa ra quyết định sai nếu **tổng hợp không đúng cấp (grain)** hoặc **thay đổi mẫu số mà người dùng không nhận ra khi lọc**. Đặc biệt, tỷ lệ chuyển đổi, tỷ lệ huỷ, tỷ lệ giữ chân, CAC, AOV và số lượng người dùng duy nhất đều có những giới hạn cộng gộp khác nhau.

Câu hỏi trọng tâm của bài:

> **Làm thế nào xác định cấp quan sát và công thức KPI, tổng hợp đúng từ các nhóm nhỏ, giữ đúng quần thể làm mẫu số khi người xem thay bộ lọc, rồi kiểm nghiệm dashboard bằng các phép đối soát có thể tái lập?**

Sau bài, người học có thể:

1. Định nghĩa **grain**, khóa entity, nhóm phân tổ và nguồn chân trị cho numerator/denominator.
2. Viết **metric contract** có cửa sổ thời gian, cohort, eligibility, as-of và quy tắc filter.
3. Phân biệt **additive, semi-additive, non-additive** metrics; biết vì sao không cộng tỷ lệ, không cộng người dùng duy nhất qua thời gian và không cộng snapshot balances.
4. Tính đúng **ratio of sums** thay vì lấy trung bình đơn giản của các tỷ lệ nhóm.
5. Phân biệt **filter quần thể hợp lệ** với **filter chỉ chọn kết quả numerator**, và **filter được cố ý bỏ qua** trong một denominator tham chiếu.
6. Xử lý **zero denominator**, ô trống/missing và mẫu chưa đủ trưởng thành; không tự biến NULL thành 0%.
7. Phát hiện lỗi **JOIN fanout** khi kết hợp bảng tài khoản, booking, event và payment.
8. Biết khi nào phải **pre-aggregate**, sử dụng `COUNT(DISTINCT ...)` hoặc một bảng fact ở đúng grain.
9. Thiết kế semantic measures cho **filter context**, drill-down, cross-filter, slicer, ALL/REMOVEFILTERS và chia sẻ theo kênh.
10. Phân biệt **tỷ lệ trong nhóm** với **tỷ trọng đóng góp của nhóm vào tổng**.
11. Tách thay đổi do **mix/Simpson’s paradox** khỏi thay đổi thực trong từng phân khúc.
12. Kiểm soát thời điểm ghi nhận, **maturity/watermark**, snapshot và late-arriving events để denominator không đổi âm thầm.
13. Viết các kiểm thử **conservation of totals**, invariance, parent-child consistency, numerator bounds, filter completeness và query reconciliation.
14. Chạy lại ví dụ bằng **Python/pandas**, **PostgreSQL SQL** và **base R** với số liệu giả lập.
15. Viết **khuyến nghị nghiệp vụ có căn cứ**, công bố định nghĩa, cảnh báo diễn giải và ownership của metric.
16. Tự giải **24 bài tập có đáp án** dựa trên những số liệu trình bày đầy đủ trong bài.

> **Toàn bộ số liệu đều giả lập**, không phải dữ liệu khách hàng hay kết quả kinh doanh thật. Ví dụ phục vụ việc kiểm chứng logic tính KPI và filter dashboard, không tự chứng minh tác động nhân quả. Phạm vi module DATA_ANALYTICS là chuyển câu hỏi kinh doanh thành kế hoạch phân tích, sử dụng Python hoặc R để khám phá/kiểm định/phân khúc/dự báo và đưa ra khuyến nghị có căn cứ; bài này tập trung vào tính đúng đắn của các phép tính hiển thị trên dashboard. Không có ghi chú đặc biệt được giao.

## 1. Tại sao dashboard sai dù từng hàng dữ liệu đều đúng?

Một bảng theo kênh có thể ghi:

| Kênh | Eligible | Activated | Activation rate |
| --- | ---: | ---: | ---: |
| Organic | 100 | 40 | 40% |
| Paid | 200 | 50 | 25% |

Nếu dashboard lấy **trung bình cộng hai phần trăm**:

\[
(40\%+25\%)/2=\boxed{32,5\%},
\]

trong khi tỷ lệ đúng của **toàn bộ 300 tài khoản hợp lệ** là:

\[
\frac{40+50}{100+200}
=\frac{90}{300}
=\boxed{30\%}.
\]

Không có dòng nguồn nào sai. Lỗi ở **quy tắc tổng hợp**: hai nhóm có mẫu số khác nhau nhưng bị cho trọng số bằng nhau.

Một sai lầm khác: muốn tính tỷ lệ kích hoạt, analyst nối bảng tài khoản vào bảng sự kiện rồi lọc `event_type='activation'` **trước khi đếm mẫu số**. Các tài khoản chưa kích hoạt bị loại khỏi tập; dashboard có thể hiện **100%** dù conversion thực chỉ 30%.

Hai lỗi thường không bị phát hiện bằng việc “đã kết nối dữ liệu, biểu đồ chạy được”. Cần **metric contract** và kiểm thử ngay tại ranh giới tổng hợp/filter.

### 1.1. Bốn lớp cần phân biệt

| Lớp | Ví dụ | Câu hỏi kiểm tra |
| --- | --- | --- |
| Dữ liệu nguồn | `accounts`, `bookings`, `events` | Mỗi dòng đại diện điều gì? |
| Metric/semantic layer | `Activated Accounts` / `Eligible Accounts` | Công thức, population và cửa sổ là gì? |
| Filter context | Tháng 2026-01, kênh Organic, vùng Bắc | Bộ lọc nào tác động numerator/denominator? |
| Presentation | KPI card, trend, funnel, table | Tổng khi drill-up có khớp parent không? |

Không có lớp nào được tùy ý thay định nghĩa metric theo ngữ cảnh hiển thị.

## 2. Grain: đơn vị cơ bản của một dòng

**Grain** trả lời: “Một dòng trong bảng tương ứng với một đối tượng, sự kiện hoặc tổ hợp chiều nào?”

Ví dụ:

- `fact_account_eligibility`: một **account × tháng đủ điều kiện**.
- `fact_booking`: một **booking ID duy nhất**.
- `fact_event`: một **event ID**; một booking có thể có nhiều events.
- `fact_payment_attempt`: một **lần thử thanh toán**, có thể nhiều attempts/booking.
- `monthly_region_channel_aggregate`: một **tháng × vùng × kênh**, mỗi ô có nhiều account/booking.
- `daily_balance_snapshot`: một **ngày × tài khoản**, khác grain của giao dịch biến động số dư.

### 2.1. Một tài khoản trong nhiều tháng

Account `A123` có thể đủ điều kiện trong cả tháng 1 và tháng 2:

\[
(A123,2026\text{-}01),\quad (A123,2026\text{-}02).
\]

Nếu dashboard cộng `eligible_accounts` của hai tháng, nó đếm **hai lượt account-tháng**, không phải hai người khác nhau. Vẫn hợp lệ nếu KPI ghi rõ **tỷ lệ kích hoạt trên account-tháng**, nhưng sai nếu đặt nhãn **“số tài khoản duy nhất cả hai tháng”**.

### 2.2. Khóa phù hợp với từng metric

| Metric | Grain gốc phù hợp | Cách đếm |
| --- | --- | --- |
| Eligible accounts/tháng | `account_id × eligible_month` | Unique trong tháng |
| Activated accounts/tháng | Cùng eligible cohort, activation trong window | Unique accounts đã đủ điều kiện |
| Created bookings | `booking_id`, cohort theo `created_at` | Unique booking |
| Cancelled bookings | Unique booking với trạng thái cancelled theo as-of | Unique booking |
| DAU | `calendar_day × account_id` | Unique active trong ngày |
| MAU | `calendar_month × account_id` | Unique active trong tháng |
| Revenue | `recognized_transaction_id` hoặc ledger grain | Tổng số tiền theo policy |
| Inventory cuối ngày | `day × SKU/warehouse` | Snapshot, không cộng qua ngày |

**Một KPI không được tự chọn grain thuận tiện nhất cho query.** Grain phải xuất phát từ đại lượng kinh doanh.

### 2.3. Một biểu đồ có thể chứa nhiều grains

Dashboard có thể hiển thị activation rate (account-tháng), cancellation rate (booking), GMV (booking amount) và DAU (account-ngày). Chúng **không cùng mẫu số** và không thể dùng chung một filter outcome-level theo cách cơ học.

Ví dụ filter `booking_status='cancelled'` có thể hợp với cancellation report nhưng **không** thể dùng để giới hạn mẫu số **eligible accounts** của activation rate nếu eligibility không phụ thuộc booking status.

## 3. Metric contract: khóa trước khi dựng biểu đồ

Một contract tốt cần ghi:

| Thành phần | Ví dụ |
| --- | --- |
| Tên | **Activation rate của eligible account-tháng** |
| Entity/grain | `account_id × eligible_month` |
| Denominator | Số account-tháng đủ điều kiện trong quần thể đã chốt |
| Numerator | Số account-tháng có activation trong vòng 7 ngày |
| Inclusion/exclusion | Eligible theo định nghĩa chính thức, dedup account trong tháng |
| Time anchor | `eligible_at`, tháng theo múi giờ báo cáo |
| Observation window | Activation trong 7 ngày kể từ eligible |
| As-of | Chỉ dùng source records sẵn có tại cutoff; cohort đã đủ maturity |
| Dimensions | Month, acquisition channel, region gán tại eligibility |
| Filters | Month/region/channel lọc **cùng population** cho cả hai vế |
| Numerator-only criteria | Activation event và deadline chỉ áp dụng khi tính numerator |
| Zero denominator | Trả `NULL`/không đủ dữ liệu, không tự hiển thị 0% |
| Ownership | Product Analytics + Data Platform đã phê duyệt |
| Revisions | Version, late-data restatements và thời điểm refresh |

Công thức:

\[
\boxed{
ActivationRate(F)=
\frac{|\{(a,m)\in E(F):activated_{7d}(a,m)\}|}
{|E(F)|}
}
\]

Trong đó \(E(F)\) là **quần thể eligible account-tháng sau các filter chiều hợp lệ \(F\)**. Điều kiện `activated_7d` là một **thuộc tính trong quần thể ấy**, không phải một filter có quyền xóa các phần tử chưa activated khỏi mẫu số.

### 3.1. Hai mẫu số “đúng” cho hai câu hỏi khác nhau

- **Trong nhóm:** “Trong Organic tháng 1, bao nhiêu eligible accounts activated?” → \(Activated_{Organic,Jan}/Eligible_{Organic,Jan}\).
- **Đóng góp vào tổng:** “Organic chiếm bao nhiêu trong tổng số activated accounts tháng 1?” → \(Activated_{Organic,Jan}/Activated_{AllChannels,Jan}\).

Cả hai có thể đúng, nhưng **tên metric và policy filter** phải khác nhau.

### 3.2. Dữ liệu snapshot và tuổi cohort

Nếu activation window là 7 ngày, cohort eligible ngày 27/02 chưa đủ window tại as-of 28/02. Không nên đếm ngay nó là “không activated” rồi làm thấp tỷ lệ tháng 2.

Trong bộ dữ liệu chính bên dưới, giả sử **as-of 2026-03-10** và tất cả cohorts tháng 1/2 đã qua cửa sổ activation bảy ngày; nguồn đã được đối soát theo snapshot này. Nếu sau đó có backfill, dashboard phải có **restatement policy** và version/cutoff rõ.

## 4. Bộ dữ liệu giả lập xuyên suốt: tám ô tháng × vùng × kênh

Chúng ta có 2 tháng (**2026-01, 2026-02**) × 2 vùng (**Bắc, Nam**) × 2 kênh (**Organic, Paid**) = **8 ô**. Mỗi account trong **một tháng** thuộc đúng **một vùng và một kênh acquisition** tại thời điểm eligible. Một account có thể xuất hiện lại tháng khác.

**Giả định có kiểm soát cho ví dụ:**

- `eligible_accounts` và `activated_accounts` đều đếm **unique account-tháng**, cùng cohort và 7-day window.
- `created_bookings` đếm **unique bookings được tạo trong tháng**, gắn vào vùng/kênh của account; booking có thể nhiều hơn activated accounts và không có ràng buộc một account chỉ tạo một booking.
- `cancelled_bookings`, `paid_bookings`, `pending_bookings` là **ba trạng thái cuối as-of 2026-03-10**, loại trừ nhau và cộng bằng created bookings trong từng ô.
- Booking status là **as-of status**, không có nghĩa kết quả đã final vĩnh viễn; pending có thể chuyển trạng thái trong snapshot sau.
- Các ô là rời nhau theo bộ chiều dùng để tổng hợp account-tháng và booking, không có booking ID nhân đôi giữa ô.
- Đây là **bảng aggregate đã đối soát** để dạy phép tính; chưa phải chứng cứ người dùng thật hay một tập dữ liệu có thể suy inference.

### 4.1. Toàn bộ tám ô dữ liệu

| Tháng | Vùng | Kênh | Eligible \(E\) | Activated \(A\) | Created bookings \(B\) | Cancelled \(C\) | Paid \(P\) | Pending \(Q=B-C-P\) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-01 | Bắc | Organic | 100 | 40 | 80 | 8 | 60 | 12 |
| 2026-01 | Bắc | Paid | 200 | 50 | 100 | 20 | 70 | 10 |
| 2026-01 | Nam | Organic | 80 | 32 | 70 | 7 | 55 | 8 |
| 2026-01 | Nam | Paid | 120 | 24 | 60 | 18 | 35 | 7 |
| 2026-02 | Bắc | Organic | 120 | 54 | 100 | 10 | 75 | 15 |
| 2026-02 | Bắc | Paid | 180 | 54 | 120 | 24 | 80 | 16 |
| 2026-02 | Nam | Organic | 100 | 40 | 80 | 8 | 60 | 12 |
| 2026-02 | Nam | Paid | 100 | 30 | 50 | 15 | 30 | 5 |
| **Tổng account-tháng / booking** | — | — | **1.000** | **324** | **660** | **110** | **465** | **85** |

### 4.2. Metric definitions dùng xuyên bài

\[
\boxed{
ActivationRate=
\frac{\sum A}{\sum E}
}
\quad\text{(account-tháng / account-tháng).}
\]

\[
\boxed{
CancellationRate_{asof}=
\frac{\sum C}{\sum B}
}
\quad\text{(booking / booking).}
\]

\[
\boxed{
PaidShare_{asof}=
\frac{\sum P}{\sum B}
}
\quad\text{(booking / booking).}
\]

\[
\boxed{
PendingShare_{asof}=
\frac{\sum Q}{\sum B}.
}
\]

Đây là **ba tỷ trọng trạng thái booking** khi cùng denominator B; theo design, cancellation + paid + pending = 100%. Đây **không** phải eventual conversion/retention hay giá trị doanh thu.

### 4.3. Kiểm toán bất biến tại từng ô

Bắt buộc:

\[
0\le A\le E,\qquad E>0,
\]

\[
B=C+P+Q,\qquad B\ge0,\quad C,P,Q\ge0.
\]

Đối với aggregate này, còn cần **khóa duy nhất (month, region, channel)**. Tám ô không được nhân lên vì nguồn ETL append snapshot hai lần.

### 4.4. Đọc mục tiêu trước khi nhìn chart

Nếu dashboard hiển thị activation rate, mẫu số là **E**. Nếu dashboard hiển thị tỷ lệ hủy booking, mẫu số là **B**, **không phải E** và cũng không phải tổng canceled+paid (vì bỏ pending). Nếu filter “status=paid” được áp trực tiếp vào raw booking rows trước khi đếm created bookings, mẫu số sẽ chỉ còn paid; tính paid share sẽ thành **100%** và rất dễ gây sai quyết định.

## 5. Tính đúng theo tháng: tỷ lệ của tổng

### 5.1. Tháng 2026-01

Tổng bốn ô tháng 1:

\[
E_{Jan}=100+200+80+120=\boxed{500}.
\]

\[
A_{Jan}=40+50+32+24=\boxed{146}.
\]

\[
B_{Jan}=80+100+70+60=\boxed{310}.
\]

\[
C_{Jan}=8+20+7+18=\boxed{53},
\quad P_{Jan}=\boxed{220},
\quad Q_{Jan}=\boxed{37}.
\]

\[
\boxed{ActivationRate_{Jan}=146/500=29,2\%.}
\]

\[
\boxed{CancellationRate_{Jan}=53/310\approx17,10\%.}
\]

### 5.2. Tháng 2026-02

\[
E_{Feb}=120+180+100+100=\boxed{500}.
\]

\[
A_{Feb}=54+54+40+30=\boxed{178}.
\]

\[
B_{Feb}=100+120+80+50=\boxed{350}.
\]

\[
C_{Feb}=10+24+8+15=\boxed{57},
\quad P_{Feb}=\boxed{245},
\quad Q_{Feb}=\boxed{48}.
\]

\[
\boxed{ActivationRate_{Feb}=178/500=35,6\%.}
\]

\[
\boxed{CancellationRate_{Feb}=57/350\approx16,29\%.}
\]

### 5.3. Hai tháng gộp theo grain account-tháng

\[
E_{all}=500+500=\boxed{1000},\qquad
A_{all}=146+178=\boxed{324}.
\]

\[
\boxed{ActivationRate_{account-month}=324/1000=32,4\%.}
\]

Tương tự:

\[
\boxed{CancellationRate_{all}=110/660=16,67\%.}
\]

\[
\boxed{PaidShare_{all}=465/660\approx70,45\%.}
\]

\[
PendingShare_{all}=85/660\approx12,88\%.
\]

Ba tỷ trọng booking dùng cùng denominator nên cộng:

\[
110/660+465/660+85/660=1.
\]

**Giới hạn:** con số 1.000 là **account-month eligible opportunities**, không phải unique accounts trong cả hai tháng. Nếu một người đủ điều kiện hai lần thì được tính hai account-months.

## 6. Vì sao AVG của tỷ lệ nhóm sai?

### 6.1. Một cách làm dễ nhầm

Tỷ lệ activation của bốn ô tháng 1:

- Bắc Organic: \(40/100=40\%\).
- Bắc Paid: \(50/200=25\%\).
- Nam Organic: \(32/80=40\%\).
- Nam Paid: \(24/120=20\%\).

Trung bình thường:

\[
\frac{40\%+25\%+40\%+20\%}{4}
=\boxed{31,25\%}.
\]

Trong khi kết quả đúng là **29,2%**. Tương tự, tháng 2:

\[
(45\%+30\%+40\%+30\%)/4
=\boxed{36,25\%},
\]

trong khi tỷ lệ đúng **35,6%**.

### 6.2. Chứng minh công thức trọng số

Đặt \(r_i=a_i/e_i\) cho ô i. Nếu các ô **rời nhau, không bị trùng account-tháng** và \(\sum e_i>0\):

\[
\frac{\sum_i a_i}{\sum_i e_i}
=\frac{\sum_i e_i r_i}{\sum_i e_i}
=\sum_i w_i r_i,
\]

với:

\[
w_i=\frac{e_i}{\sum_j e_j},\qquad
\sum_i w_i=1.
\]

Đó là **weighted average của rates với trọng số denominator**, không phải average với trọng số bằng nhau.

**Chỉ khi mẫu số từng ô bằng nhau** (hoặc tỷ lệ các ô tình cờ giống nhau), trung bình thường mới trùng kết quả đúng.

### 6.3. Không cộng các tỷ lệ qua thời gian

Không viết:

\[
29,2\%+35,6\%=64,8\%.
\]

Nếu muốn tỷ lệ trên **account-month opportunities** hai tháng: \(324/1000=32,4\%\). Nếu muốn **unique accounts active ít nhất một lần qua hai tháng**: cần account-level IDs và logic `COUNT(DISTINCT account_id)` trên toàn kỳ; bảng aggregate này **không đủ** để biết con số đó.

### 6.4. Khi numerator/denominator không thể cộng?

Mọi công thức ratio-of-sums phía trên chỉ đúng nếu:

- Counts đại diện đến đúng tập đơn vị và cùng định nghĩa.
- Các partitions rời nhau theo unit cần tính.
- Mỗi account-month/booking chỉ thuộc một ô trong partition đang cộng.
- Các phần tử chưa đủ điều kiện hoặc chưa đủ maturity được xử lý nhất quán.
- Status snapshot và filters cùng một phiên bản.

**Không** lấy ratio-of-sums trên counts đã nhân bản hoặc counts của các tập chồng lấn rồi coi kết quả đúng.

## 7. Filter context: một filter thay đổi cái gì?

Dashboard thường có slicers cho **tháng, vùng, kênh, trạng thái booking, phân loại user, chiến dịch** và nhiều chart tương tác chéo. Cần phân mỗi filter vào một **loại hợp đồng**.

| Loại filter | Ví dụ | Numerator | Denominator | Giải thích |
| --- | --- | --- | --- | --- |
| **Population filter** | Month=Jan, region=Bắc | Chỉ nhóm hợp lệ đó | Chỉ nhóm hợp lệ đó | Tỷ lệ trong quần thể đang xem |
| **Outcome criterion** | Activated within 7 days | Chỉ activated | **Giữ toàn bộ eligible** | Điều kiện tạo numerator, không phải loại quần thể |
| **Reference-denominator filter** | Channel=Organic khi tính share all activations | Chỉ Organic | Có thể giữ **all channels** | Metric là tỷ trọng đóng góp, không phải rate trong nhóm |
| **Display-only filter** | Top 5 channels hiển thị | Có thể chỉ hiện 5 nhóm | Theo policy metric, không tự co theo 5 | UI ẩn không bằng thay denominator |
| **Security filter** | Row-level security | Phần người xem được phép | Phần người xem được phép | Không có công thức BI nào được bỏ qua chính sách truy cập |
| **Maturity/data quality gate** | Chỉ cohorts đủ 7 ngày | Eligible đã chốt | Cùng eligible đã chốt | Tránh counted failure sớm |

Không có quy tắc “mẫu số luôn giữ nguyên mọi filter”. **Filter vào một quần thể khác làm denominator thay đổi là đúng** nếu đó là câu hỏi. Sai là **mẫu số thay đổi ngoài contract hoặc chỉ vì sự kiện numerator bị filter trước khi đếm**.

### 7.1. Ví dụ chọn kênh Organic trong tháng 1

Trong tháng 1, Organic gồm Bắc và Nam:

\[
E=100+80=\boxed{180},\quad
A=40+32=\boxed{72}.
\]

Tỷ lệ trong Organic:

\[
\boxed{72/180=40\%.}
\]

Đây là ý nghĩa đúng của KPI **“Activation rate — selected channel”**.

### 7.2. Hai mẫu số khác, hai câu hỏi khác

Nếu lấy:

\[
72/500=\boxed{14,4\%},
\]

đó là **số account-tháng được kích hoạt từ Organic chia cho tất cả account-tháng eligible**, không phải conversion rate trong Organic.

Nếu lấy:

\[
72/146\approx\boxed{49,32\%},
\]

đó là **tỷ trọng Organic trong tổng activated account-tháng của tháng 1**, không phải activation rate của Organic.

**Cả ba đều là phép chia hợp lệ**, nhưng có mẫu số, ý nghĩa và hành động khác nhau. Dashboard phải ghi metric label như:

- “Activation rate (Organic, Jan): **40%**”.
- “Organic activated / all eligible (Jan): **14,4%**”.
- “Organic share of activated (Jan): **49,32%**”.

Không thể để một nhãn “Conversion %” rồi cho cross-filter tự quyết mẫu số.

## 8. Bộ lọc theo kết quả có thể làm mẫu số sụp đổ

### 8.1. Sai lầm khi lọc event trước khi count

Giả sử bảng raw gồm **tất cả** eligible account-tháng và bảng activation events chỉ chứa các trường hợp kích hoạt. Query sai:

~~~sql
-- SAI: WHERE loại hết non-activated accounts.
SELECT
    COUNT(DISTINCT e.account_month_id) AS denominator,
    COUNT(DISTINCT a.account_month_id) AS numerator
FROM eligible_accounts_by_month AS e
LEFT JOIN activation_events AS a
  ON e.account_month_id=a.account_month_id
WHERE a.event_type='activation';
~~~

Predicate `a.event_type='activation'` trong `WHERE` loại các dòng unmatched, khiến `LEFT JOIN` về mặt quần thể giống inner join. `denominator` trở thành **chỉ những account có activation**, và ratio numerator/denominator rất dễ thành 100%.

Không khắc phục bằng việc đặt biểu đồ dạng phần trăm đẹp hơn.

### 8.2. Cách đúng: giữ eligible population trước, đo outcome sau

~~~sql
-- SCHEMA MINH HỌA, không khẳng định tồn tại trong workspace.
-- Khóa account-month theo đúng cohort và snapshot.
WITH activated_accounts AS (
    SELECT DISTINCT
        e.account_month_id
    FROM eligible_accounts_by_month AS e
    JOIN activation_events AS a
      ON e.account_month_id=a.account_month_id
     AND a.event_type='activation'
     AND a.event_at>=e.eligible_at
     AND a.event_at<e.eligible_at+INTERVAL '7 days'
),
facts AS (
    SELECT
        e.account_month_id,
        e.eligible_month,
        e.region,
        e.channel,
        CASE WHEN a.account_month_id IS NOT NULL
             THEN 1 ELSE 0 END AS activated
    FROM eligible_accounts_by_month AS e
    LEFT JOIN activated_accounts AS a
      USING (account_month_id)
    WHERE e.is_mature=TRUE
)
SELECT
    eligible_month,
    channel,
    COUNT(*) AS eligible,
    SUM(activated) AS activated,
    SUM(activated)::numeric/NULLIF(COUNT(*),0)
      AS activation_rate
FROM facts
WHERE region='Bắc'
GROUP BY eligible_month,channel;
~~~

Để tránh row multiplication, `activated_accounts` được dedup về **một row/account-month**. Chỉ sau đó nối về eligibility facts. Query vẫn cần **tính duy nhất và sạch của `eligible_accounts_by_month`** được bảo đảm upstream.

### 8.3. Cách tương đương khi chỉ cần numerator flag

Nếu ở grain `account_id × eligible_month` có cột `activated_7d` dạng Boolean/null, có thể:

~~~sql
SELECT
    eligible_month,
    channel,
    COUNT(*) AS eligible,
    COUNT(*) FILTER (
        WHERE activated_7d IS TRUE
    ) AS activated,
    COUNT(*) FILTER (
        WHERE activated_7d IS TRUE
    )::numeric/NULLIF(COUNT(*),0) AS activation_rate
FROM account_month_facts
WHERE is_mature IS TRUE
GROUP BY eligible_month,channel;
~~~

`FILTER (WHERE activated_7d IS TRUE)` chỉ tác động **aggregate numerator**, không tác động quần thể input cho `COUNT(*)`. Nếu `activated_7d IS NULL` mang nghĩa **outcome unknown** chứ không phải false, phải áp QA/maturity gate trước; không tự gọi null là thất bại.

### 8.4. Booking status filter cũng có lỗi tương tự

Câu sai:

~~~sql
-- SAI nếu muốn cancellation rate = cancelled/all created.
SELECT
    COUNT(*) FILTER (WHERE status='cancelled')::numeric
    /NULLIF(COUNT(*),0) AS cancellation_rate
FROM booking_facts
WHERE status='cancelled';
~~~

Khi `WHERE status='cancelled'` đã loại paid/pending, tỷ lệ gần như **100%** ở mọi nhóm có ít nhất một cancellation. Cách đúng: lọc theo tháng/vùng/kênh/cohort và dùng status chỉ để đánh dấu numerator:

~~~sql
SELECT
    created_month,
    region,
    channel,
    COUNT(*) FILTER (WHERE status='cancelled')::numeric
      /NULLIF(COUNT(*),0) AS cancellation_rate
FROM booking_facts
WHERE created_month=DATE '2026-01-01'
GROUP BY created_month,region,channel;
~~~

**Điều kiện:** mỗi booking đúng **một dòng as-of snapshot**; nếu bảng chứa nhiều status history events thì query trên không phù hợp cho denominator và phải lấy một row/booking trước.


## 9. Lỗi JOIN fanout: hai grain nhân số dòng

Trong thực tế, để tạo dashboard, người phân tích hay nối bảng `accounts` với `bookings` và `payment_attempts`. Một account có nhiều bookings, một booking có nhiều payment attempts; nếu join cả hai bảng chi tiết mà chưa pre-aggregate, số rows tăng lên theo tích các mối quan hệ.

### 9.1. Fixture nhỏ **độc lập** với bảng tám ô

Sáu tài khoản đủ điều kiện trong cùng một cohort, chỉ ba tài khoản kích hoạt:

| Account | Eligible | Activated |
| --- | --- | --- |
| A1 | 1 | 1 |
| A2 | 1 | 0 |
| A3 | 1 | 1 |
| A4 | 1 | 0 |
| A5 | 1 | 0 |
| A6 | 1 | 1 |
| **Tổng** | **6** | **3** |

Activation rate ở đúng grain **account**:

\[
\boxed{3/6=50\%.}
\]

Có **bảy booking**:

| Booking | Account | Status |
| --- | --- | --- |
| B01 | A1 | paid |
| B02 | A1 | cancelled |
| B03 | A1 | paid |
| B04 | A3 | paid |
| B05 | A3 | pending |
| B06 | A4 | cancelled |
| B07 | A6 | paid |

Bookings: **7 created**, **4 paid**, **2 cancelled**, **1 pending**. A2/A5 không có booking.

Sau khi `LEFT JOIN accounts → bookings`, số dòng:

| Account | Số joined rows | Activated flag được lặp |
| --- | ---: | ---: |
| A1 | 3 | 3 lần 1 |
| A2 | 1 (booking NULL) | 1 lần 0 |
| A3 | 2 | 2 lần 1 |
| A4 | 1 | 1 lần 0 |
| A5 | 1 (booking NULL) | 1 lần 0 |
| A6 | 1 | 1 lần 1 |
| **Tổng** | **9 rows** | **6 activated-flags** |

Nếu tính `SUM(activated_flag)/COUNT(*)` sau join:

\[
6/9=\boxed{66,67\%},
\]

**sai** so với \(3/6=50\%\). Nếu dùng `INNER JOIN`, A2/A5 biến mất hoàn toàn, numerator unique=3, denominator unique=4 nên ra \(3/4=75\%\), cũng sai.

### 9.2. SQL tự chứa: chỉ ra fanout

~~~sql
WITH accounts(account_id,activated) AS (
    VALUES
      ('A1',TRUE),('A2',FALSE),('A3',TRUE),
      ('A4',FALSE),('A5',FALSE),('A6',TRUE)
),
bookings(booking_id,account_id,status) AS (
    VALUES
      ('B01','A1','paid'),
      ('B02','A1','cancelled'),
      ('B03','A1','paid'),
      ('B04','A3','paid'),
      ('B05','A3','pending'),
      ('B06','A4','cancelled'),
      ('B07','A6','paid')
),
joined AS (
    SELECT
        a.account_id,a.activated,
        b.booking_id,b.status
    FROM accounts AS a
    LEFT JOIN bookings AS b USING(account_id)
)
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT account_id) AS unique_accounts,
    COUNT(*) FILTER (WHERE activated) AS duplicated_true_flags,
    COUNT(DISTINCT account_id) FILTER (
        WHERE activated
    ) AS unique_activated_accounts,
    COUNT(DISTINCT booking_id) AS unique_bookings,
    COUNT(DISTINCT booking_id) FILTER (
        WHERE status='cancelled'
    ) AS cancelled_bookings,
    COUNT(*) FILTER (WHERE activated)::numeric
        /NULLIF(COUNT(*),0) AS wrong_activation_rate,
    COUNT(DISTINCT account_id) FILTER (
        WHERE activated
    )::numeric
        /NULLIF(COUNT(DISTINCT account_id),0)
      AS corrected_activation_rate
FROM joined;
~~~

Expected:

- `joined_rows=9`.
- `unique_accounts=6`.
- `duplicated_true_flags=6`.
- `unique_activated_accounts=3`.
- `unique_bookings=7`.
- `cancelled_bookings=2`.
- `wrong_activation_rate=6/9≈66,67%`.
- `corrected_activation_rate=3/6=50%`.

### 9.3. Cách tốt hơn: tính riêng từng grain rồi mới phối hợp

Không phải mọi query đều cần `COUNT(DISTINCT ...)` trong một bảng join khổng lồ. Một mô hình semantic layer tốt có:

- `fact_eligible_account_month`: **một row/account-tháng**, flag activated.
- `fact_booking`: **một row/booking_id`, trạng thái as-of.
- Dimensions có khóa **1-to-many** rõ ràng và join paths cố định.
- Measures riêng của mỗi fact; phối hợp qua dimensions đã được **conformed**.
- Nếu cần tính booking per eligible account, có thể aggregate booking counts **về account-tháng trước khi join**.

~~~sql
-- Independent toy fixture, conceptual pattern.
WITH accounts(account_id,activated) AS (
    VALUES
      ('A1',TRUE),('A2',FALSE),('A3',TRUE),
      ('A4',FALSE),('A5',FALSE),('A6',TRUE)
),
bookings(booking_id,account_id) AS (
    VALUES
      ('B01','A1'),('B02','A1'),('B03','A1'),
      ('B04','A3'),('B05','A3'),('B06','A4'),
      ('B07','A6')
),
booking_per_account AS (
    SELECT
        account_id,
        COUNT(*) AS n_bookings
    FROM bookings
    GROUP BY account_id
),
one_row_per_account AS (
    SELECT
        a.account_id,a.activated,
        COALESCE(b.n_bookings,0) AS n_bookings
    FROM accounts AS a
    LEFT JOIN booking_per_account AS b
       USING(account_id)
)
SELECT
    COUNT(*) AS eligible_accounts,
    COUNT(*) FILTER (WHERE activated)
      AS activated_accounts,
    SUM(n_bookings) AS created_bookings,
    COUNT(*) FILTER (WHERE activated)::numeric
      /NULLIF(COUNT(*),0) AS activation_rate
FROM one_row_per_account;
~~~

Kết quả: **6**, **3**, **7**, **50%**. Tuy nhiên pre-aggregation chỉ đúng nếu booking join key đã được map về account-tháng tương ứng, chưa lẫn nhiều tháng/người/tài khoản. Mô hình nhiều-to-nhiều không thể được “chữa” chỉ bằng một `GROUP BY` tùy ý.

### 9.4. Fanout cả khi source có DISTINCT

`SELECT DISTINCT booking_id` trước join không ngăn fanout nếu phía account/eligibility có **nhiều dòng cùng account_id** vì nằm ở các tháng khác nhau. Join phải dùng **composite key hợp lệ** như `(account_id,eligible_month)` và business attribution rule; không join chỉ theo account_id rồi thừa nhận các booking của tháng khác là của cohort hiện tại.

## 10. Additive, semi-additive và non-additive metrics

Để thiết kế roll-up đúng, phân loại đại lượng trước.

| Metric | Dạng | Có cộng qua region/channel? | Có cộng qua thời gian? |
| --- | --- | --- | --- |
| Số eligible account-tháng | **Additive count of account-month units** | Có nếu partitions rời nhau | Có nếu đặt nhãn **account-tháng** |
| Số activated account-tháng | Additive count trên cùng units | Có nếu rời nhau | Có nếu là account-tháng |
| Created bookings | Additive count booking IDs | Có nếu booking chỉ gán một ô | Có theo booking event time, nếu rời |
| Cancellation count as-of | Count booking statuses | Có trong cùng snapshot | Có theo booking cohort, snapshot nhất quán |
| GMV / revenue additive ledger | Additive theo transaction grain | Có theo accounting rule | Có nếu cùng time basis |
| Số người dùng duy nhất | **Non-additive distinct count** | Không khi user thuộc nhiều nhóm | Không khi user lặp lại nhiều kỳ |
| Activation/cancellation rate | **Non-additive ratio** | Không cộng/AVG rates | Phải tính lại từ counts |
| Median, p95 latency | Non-additive distribution statistic | Không average medians/p95 | Cần raw data/sketch hợp lệ |
| Số dư cuối ngày, tồn kho | **Semi-additive snapshot** | Có theo SKU/warehouse nếu rời | Không cộng across dates |
| CAC = spend / acquired | Ratio | Sum spend / sum acquired | Không average CAC |
| AOV = GMV / orders | Ratio | Sum GMV / sum orders | Không average AOV |

### 10.1. Distinct users không có tính cộng

Nếu:

- Tháng 1 có 120 unique users.
- Tháng 2 có 140 unique users.
- Có 50 users xuất hiện ở **cả hai tháng**.

Thì unique users hai tháng:

\[
|U_{Jan}\cup U_{Feb}|
=120+140-50=\boxed{210},
\]

không phải 260.

Nhưng với **số lượt user-tháng**, 120+140=260 vẫn đúng. Hai đại lượng có mục đích khác; không được đặt chung tên “Total Users”.

Tương tự, DAU cả tháng **không thể cộng thành MAU** vì cùng user có thể active nhiều ngày. Tính MAU phải dựa trên user IDs hoặc cấu trúc unique-count đã thiết kế cho union, chẳng hạn sketch có hỗ trợ **union** và sai số được công bố.

### 10.2. Semi-additive snapshots

Một cửa hàng có tồn kho cuối ngày 1 là 100 sản phẩm, cuối ngày 2 là 90. Cộng 100+90=190 **không phải tồn kho hai ngày**; nếu câu hỏi là tồn kho cuối kỳ, chọn 90; nếu cần average daily inventory, tính trung bình có ý nghĩa trên các snapshot hợp lệ.

Cần phân biệt **flow** (bookings created, revenue in period) và **stock** (balance as-of), dù cả hai đều có cột số để biểu đồ SUM.

### 10.3. Median và p95 không có luật trọng số đơn giản

P95 thời gian xử lý của Bắc =20 phút, Nam=60 phút không đủ để tính P95 của toàn bộ hai vùng, dù biết số lượng từng vùng. Cần phân phối/observations hoặc quantile sketch cho phép merge **đúng phương pháp**, không lấy weighted average của hai P95.

## 11. Drill-down, roll-up và cấp cha–con

Một dashboard hiển thị tháng → vùng → kênh. Nếu dữ liệu có các partitions đúng và cùng snapshot, phép cộng counts phải bảo toàn.

### 11.1. Parent tổng theo tháng

| Tháng | Eligible | Activated | Activation rate | Created bookings | Cancelled | Cancellation rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jan | 500 | 146 | **29,20%** | 310 | 53 | **17,10%** |
| Feb | 500 | 178 | **35,60%** | 350 | 57 | **16,29%** |
| **Tổng account-tháng / booking** | **1000** | **324** | **32,40%** | **660** | **110** | **16,67%** |

Mỗi tổng numerator/denominator phải bằng **tổng các ô con**. Nhưng tỷ lệ parent **không** bằng SUM hoặc mean đơn giản của các child rates.

### 11.2. Parent vùng/tháng

| Tháng | Vùng | E | A | Activation rate | B | C | Cancellation rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jan | Bắc | 300 | 90 | 30,00% | 180 | 28 | 15,56% |
| Jan | Nam | 200 | 56 | 28,00% | 130 | 25 | 19,23% |
| Feb | Bắc | 300 | 108 | 36,00% | 220 | 34 | 15,45% |
| Feb | Nam | 200 | 70 | 35,00% | 130 | 23 | 17,69% |

Ví dụ Jan:

\[
E_{Bắc}+E_{Nam}=300+200=500,
\]

\[
A_{Bắc}+A_{Nam}=90+56=146.
\]

Nếu parent trên dashboard hiển thị **150** activated thay vì 146, phải kiểm fanout, duplicate, grouping/filters hoặc mismatch snapshot trước khi gửi báo cáo.

### 11.3. Khi parent không bằng tổng con là đúng?

Nếu children **không phải một partition rời nhau**, cộng distinct users của hai kênh có thể lớn hơn distinct users ở tổng nếu người dùng chạm cả hai kênh. Khi đó:

- Không áp conservation cho distinct users theo hai kênh chồng lấn.
- Giải thích attribution: **first touch, last touch, fractional, multi-touch**.
- Hoặc chuyển sang metric cộng được như **number of touches**, với đơn vị khác.
- Dùng raw IDs hoặc mergeable sketches để tính distinct union.

**Đừng chữa mismatch bằng cách ép parent = SUM(children)** nếu định nghĩa parent là union của các tập chồng lấn.

### 11.4. Một chiều filter phải được công bố

Nếu slicer trên một chart lọc các chart khác, có thể tạo chênh lệch dù metric formulas riêng đúng. Kiểm:

- Slicer có áp dụng cùng tập chiều dự kiến?
- Chart có bidirectional many-to-many filter propagation không?
- Tooltip/hover cross-highlighting có chỉ highlight hay thay tổng?
- Parent card chịu bộ lọc channel hay giữ tham chiếu all-channel?
- Hidden legend items có **ẩn giao diện** hay **xóa khỏi phép tính**?

Bản thiết kế dashboard nên có **filter-interaction matrix** để người kiểm thử xác nhận hành vi không đổi tùy biểu đồ.

## 12. SQL PostgreSQL: tổng hợp trực tiếp từ tám ô

Không kết nối bất kỳ dữ liệu bên ngoài: `VALUES` tự tạo 8 hàng **đúng bộ dữ liệu ở mục 4**. Mã kiểm hoạt động ở grain (month, region, channel).

### 12.1. Tổng hợp theo tháng từ số đếm, không từ rate

~~~sql
-- PostgreSQL; entirely synthetic; month is a date anchor.
WITH kpi(month_key,region,channel,eligible,activated,
         created,cancelled,paid) AS (
    VALUES
      (DATE '2026-01-01','Bắc','Organic',100,40,80,8,60),
      (DATE '2026-01-01','Bắc','Paid',200,50,100,20,70),
      (DATE '2026-01-01','Nam','Organic',80,32,70,7,55),
      (DATE '2026-01-01','Nam','Paid',120,24,60,18,35),
      (DATE '2026-02-01','Bắc','Organic',120,54,100,10,75),
      (DATE '2026-02-01','Bắc','Paid',180,54,120,24,80),
      (DATE '2026-02-01','Nam','Organic',100,40,80,8,60),
      (DATE '2026-02-01','Nam','Paid',100,30,50,15,30)
)
SELECT
    month_key,
    SUM(eligible) AS eligible_account_months,
    SUM(activated) AS activated_account_months,
    SUM(activated)::numeric
      /NULLIF(SUM(eligible),0) AS activation_rate,
    SUM(created) AS created_bookings,
    SUM(cancelled) AS cancelled_bookings,
    SUM(cancelled)::numeric
      /NULLIF(SUM(created),0) AS cancellation_rate,
    SUM(paid) AS paid_bookings,
    SUM(created-cancelled-paid) AS pending_bookings,
    SUM(paid)::numeric
      /NULLIF(SUM(created),0) AS paid_share
FROM kpi
GROUP BY month_key
ORDER BY month_key;
~~~

Kỳ vọng Jan: **500, 146, 29,2%, 310, 53, 17,10%, 220, 37**. Feb: **500, 178, 35,6%, 350, 57, 16,29%, 245, 48**.

### 12.2. Filter Organic tháng 1: đúng mẫu số trong nhóm

~~~sql
WITH kpi(month_key,region,channel,eligible,activated) AS (
    VALUES
      (DATE '2026-01-01','Bắc','Organic',100,40),
      (DATE '2026-01-01','Bắc','Paid',200,50),
      (DATE '2026-01-01','Nam','Organic',80,32),
      (DATE '2026-01-01','Nam','Paid',120,24),
      (DATE '2026-02-01','Bắc','Organic',120,54),
      (DATE '2026-02-01','Bắc','Paid',180,54),
      (DATE '2026-02-01','Nam','Organic',100,40),
      (DATE '2026-02-01','Nam','Paid',100,30)
)
SELECT
    SUM(eligible) AS eligible_in_selected_population,
    SUM(activated) AS activated_in_selected_population,
    SUM(activated)::numeric
      /NULLIF(SUM(eligible),0) AS activation_rate
FROM kpi
WHERE month_key=DATE '2026-01-01'
  AND channel='Organic';
~~~

Kỳ vọng **180 eligible**, **72 activated**, **40% activation rate**.

### 12.3. Metric khác: tỷ trọng Organic trong tất cả activated tháng 1

Giả sử muốn trả lời “**Organic chiếm bao nhiêu trong tất cả activated của tháng 1?**” Bảng cần giữ denominator sau khi nhóm tất cả channels **trước khi filter channel để hiển thị**:

~~~sql
WITH kpi(month_key,region,channel,activated) AS (
    VALUES
      (DATE '2026-01-01','Bắc','Organic',40),
      (DATE '2026-01-01','Bắc','Paid',50),
      (DATE '2026-01-01','Nam','Organic',32),
      (DATE '2026-01-01','Nam','Paid',24),
      (DATE '2026-02-01','Bắc','Organic',54),
      (DATE '2026-02-01','Bắc','Paid',54),
      (DATE '2026-02-01','Nam','Organic',40),
      (DATE '2026-02-01','Nam','Paid',30)
),
by_channel AS (
    SELECT
       month_key,channel,
       SUM(activated) AS activated_in_channel
    FROM kpi
    GROUP BY month_key,channel
),
with_reference AS (
    SELECT
       month_key,channel,activated_in_channel,
       SUM(activated_in_channel) OVER (
           PARTITION BY month_key
       ) AS activated_all_channels_month
    FROM by_channel
)
SELECT
    month_key,channel,
    activated_in_channel,
    activated_all_channels_month,
    activated_in_channel::numeric
      /NULLIF(activated_all_channels_month,0)
      AS share_of_activated
FROM with_reference
WHERE month_key=DATE '2026-01-01'
  AND channel='Organic';
~~~

Kỳ vọng numerator **72**, denominator **146**, share≈**49,315%**.

**Bẫy:** Nếu chuyển `WHERE channel='Organic'` vào `by_channel` hoặc vào raw `kpi` **trước khi chạy window SUM**, denominator sẽ chỉ còn 72 và share thành **100%**. Nó có thể là tỷ lệ trong một partition đã lọc, nhưng không còn là **share of all channels** mà metric đã hứa.

### 12.4. SQL đối soát các invariant cơ bản

~~~sql
WITH kpi(month_key,region,channel,eligible,activated,
         created,cancelled,paid) AS (
    VALUES
      ('2026-01','Bắc','Organic',100,40,80,8,60),
      ('2026-01','Bắc','Paid',200,50,100,20,70),
      ('2026-01','Nam','Organic',80,32,70,7,55),
      ('2026-01','Nam','Paid',120,24,60,18,35),
      ('2026-02','Bắc','Organic',120,54,100,10,75),
      ('2026-02','Bắc','Paid',180,54,120,24,80),
      ('2026-02','Nam','Organic',100,40,80,8,60),
      ('2026-02','Nam','Paid',100,30,50,15,30)
)
SELECT
    COUNT(*) AS n_cells,
    COUNT(DISTINCT (month_key,region,channel)) AS unique_cells,
    COUNT(*) FILTER (
      WHERE eligible<=0
         OR activated<0
         OR activated>eligible
         OR created<0
         OR cancelled<0
         OR paid<0
         OR cancelled+paid>created
    ) AS invalid_cells,
    SUM(eligible) AS eligible,
    SUM(activated) AS activated,
    SUM(created) AS created,
    SUM(cancelled) AS cancelled,
    SUM(paid) AS paid,
    SUM(created-cancelled-paid) AS pending
FROM kpi;
~~~

Expected: `n_cells=8`, `unique_cells=8`, `invalid_cells=0`, tổng lần lượt **1000, 324, 660, 110, 465, 85**. Việc mọi row vượt qua range checks **không** thay thế source-level unique ID/maturity validation.

## 13. Python/pandas: xác minh tổng hợp và filter semantics

Các khối Python dùng **NumPy/pandas** và dữ liệu tổng hợp giả lập tự tạo. Chạy theo thứ tự. Không truy cập dữ liệu nội bộ hay cần file.

### 13.1. Tạo chính xác tám ô

~~~python
import numpy as np
import pandas as pd

rows=[
    ("2026-01","Bắc","Organic",100,40,80,8,60),
    ("2026-01","Bắc","Paid",200,50,100,20,70),
    ("2026-01","Nam","Organic",80,32,70,7,55),
    ("2026-01","Nam","Paid",120,24,60,18,35),
    ("2026-02","Bắc","Organic",120,54,100,10,75),
    ("2026-02","Bắc","Paid",180,54,120,24,80),
    ("2026-02","Nam","Organic",100,40,80,8,60),
    ("2026-02","Nam","Paid",100,30,50,15,30)
]

df=pd.DataFrame(
    rows,
    columns=[
        "month","region","channel",
        "eligible","activated","created",
        "cancelled","paid"
    ]
)

df["pending"] = (
    df["created"]-df["cancelled"]-df["paid"]
)

assert len(df)==8
assert not df.duplicated(
    ["month","region","channel"]
).any()
assert df["month"].nunique()==2
assert df["region"].nunique()==2
assert df["channel"].nunique()==2

assert (df["eligible"]>0).all()
assert (df["activated"]>=0).all()
assert (df["activated"]<=df["eligible"]).all()
assert (df["pending"]>=0).all()

assert (
    df["created"] ==
    df["cancelled"]+df["paid"]+df["pending"]
).all()

assert df["eligible"].sum()==1000
assert df["activated"].sum()==324
assert df["created"].sum()==660
assert df["cancelled"].sum()==110
assert df["paid"].sum()==465
assert df["pending"].sum()==85

print("SYNTHETIC_SOURCE_GRAIN_QA=PASS")
~~~

### 13.2. Hàm tổng hợp: sum counts rồi mới chia

~~~python
count_cols=[
    "eligible","activated","created",
    "cancelled","paid","pending"
]

def aggregate_metrics(frame,group_cols):
    group_cols=list(group_cols)
    if group_cols:
        out=(
            frame.groupby(group_cols,dropna=False)[count_cols]
                 .sum()
                 .reset_index()
        )
    else:
        out=pd.DataFrame([frame[count_cols].sum()])

    # Zero denominator -> NaN (not 0%).
    out["activation_rate"]=(
        out["activated"]/
        out["eligible"].replace(0,np.nan)
    )
    out["cancellation_rate"]=(
        out["cancelled"]/
        out["created"].replace(0,np.nan)
    )
    out["paid_share"]=(
        out["paid"]/
        out["created"].replace(0,np.nan)
    )
    out["pending_share"]=(
        out["pending"]/
        out["created"].replace(0,np.nan)
    )
    return out

monthly=aggregate_metrics(df,["month"])
overall=aggregate_metrics(df,[])
by_channel=aggregate_metrics(df,["channel"])
by_month_region=aggregate_metrics(df,["month","region"])

assert monthly["eligible"].tolist()==[500,500]
assert monthly["activated"].tolist()==[146,178]
assert monthly["created"].tolist()==[310,350]
assert monthly["cancelled"].tolist()==[53,57]
assert np.allclose(
    monthly["activation_rate"].to_numpy(),
    [.292,.356]
)
assert np.isclose(
    overall.loc[0,"activation_rate"],.324
)
assert np.isclose(
    overall.loc[0,"cancellation_rate"],110/660
)

print(monthly)
print(overall)
~~~

Hàm này chỉ hợp lệ khi đã có **additive numerators/denominators từ những ô rời nhau**. Nếu bảng đầu vào chứa unique-user counts tính từ các nhóm chồng lấn, không được dùng hàm SUM này để suy toàn kỳ.

### 13.3. Dùng filter population đúng cách

~~~python
selected = df.loc[
    (df["month"]=="2026-01")
    & (df["channel"]=="Organic")
]

kpi_selected=aggregate_metrics(selected,[])

assert kpi_selected.loc[0,"eligible"]==180
assert kpi_selected.loc[0,"activated"]==72
assert np.isclose(
    kpi_selected.loc[0,"activation_rate"],.40
)

# The numerator condition never removes eligible rows.
organic_share_all_eligible = (
    kpi_selected.loc[0,"activated"]/
    monthly.loc[monthly["month"]=="2026-01","eligible"].iloc[0]
)

organic_share_all_activated=(
    kpi_selected.loc[0,"activated"]/
    monthly.loc[monthly["month"]=="2026-01","activated"].iloc[0]
)

assert np.isclose(organic_share_all_eligible,.144)
assert np.isclose(
    organic_share_all_activated,72/146
)

print({
    "organic_activation_rate":.40,
    "organic_activated_over_all_eligible":
      organic_share_all_eligible,
    "organic_share_of_all_activations":
      organic_share_all_activated
})
~~~

Lưu ý cả ba phép chia đều dùng cùng numerator 72, nhưng khác **population context** và khác câu hỏi. Tên báo cáo phải nói rõ đâu là tỷ lệ trong Organic, đâu là tỷ trọng Organic trong toàn bộ activated.


### 13.4. Chứng minh sai số khi average các cell rates

~~~python
cell_rates = df.loc[
    df["month"]=="2026-01"
].assign(
    activation_rate=lambda x:x["activated"]/x["eligible"]
)["activation_rate"]

wrong_average=float(cell_rates.mean())
correct=float(
    monthly.loc[
        monthly["month"]=="2026-01",
        "activation_rate"
    ].iloc[0]
)

assert np.isclose(wrong_average,.3125)
assert np.isclose(correct,.292)
assert not np.isclose(wrong_average,correct)

# Correct denominator-weighted calculation:
jan=df[df["month"]=="2026-01"].copy()
weights=jan["eligible"]/jan["eligible"].sum()
weighted_rate=float(np.sum(
    weights*jan["activated"]/jan["eligible"]
))
assert np.isclose(weighted_rate,correct)

print({
    "wrong_mean_of_rates":wrong_average,
    "correct_ratio_of_sums":correct,
    "equivalent_denominator_weighted_mean":weighted_rate
})
~~~

Một weighted average có thể đúng khi **weights là đúng denominator của metric**. Dùng số bookings để weight activation rates (denominator là eligible accounts) cũng sai; mỗi ratio cần bộ trọng số của chính mình.

### 13.5. Fanout bằng pandas: cùng bảng nhỏ ở mục 9

~~~python
accounts=pd.DataFrame({
    "account_id":["A1","A2","A3","A4","A5","A6"],
    "activated_flag":[1,0,1,0,0,1]
})
bookings=pd.DataFrame({
    "booking_id":[
        "B01","B02","B03","B04","B05","B06","B07"
    ],
    "account_id":[
        "A1","A1","A1","A3","A3","A4","A6"
    ],
    "status":[
        "paid","cancelled","paid","paid",
        "pending","cancelled","paid"
    ]
})

assert accounts["account_id"].is_unique
assert bookings["booking_id"].is_unique

joined=accounts.merge(
    bookings,
    on="account_id",
    how="left",
    validate="one_to_many"
)

assert len(accounts)==6
assert len(bookings)==7
assert len(joined)==9

naive_activation=(
    joined["activated_flag"].sum()/len(joined)
)
correct_activation=(
    accounts["activated_flag"].sum()/len(accounts)
)

assert np.isclose(naive_activation,6/9)
assert np.isclose(correct_activation,3/6)

# Two different denominators; joined rows include
# accounts without bookings as rows with booking_id NaN.
wrong_cancellation=(
    joined["status"].eq("cancelled").sum()/len(joined)
)
correct_cancellation=(
    bookings["status"].eq("cancelled").sum()/len(bookings)
)

assert np.isclose(wrong_cancellation,2/9)
assert np.isclose(correct_cancellation,2/7)

print({
    "wrong_activation_after_join":naive_activation,
    "correct_activation_on_accounts":correct_activation,
    "wrong_cancelled_per_joined_row":wrong_cancellation,
    "correct_cancelled_per_booking":correct_cancellation
})
~~~

Ví dụ này **độc lập** với bảng tám ô theo tháng, vì số 6 accounts/7 bookings không phải một subset được trích từ dữ liệu aggregate. Không được cộng chung để tạo “tổng toàn bộ dữ liệu”.

### 13.6. Invariance/roll-up tests với filter chọn vùng hoặc kênh

Một nguyên tắc:

> **Tổng counts của parent phải bằng tổng counts của các partitions rời nhau**, khi chúng dùng cùng cohort/snapshot và filter semantics.

~~~python
def sums_of(frame):
    return frame[count_cols].sum().astype(int)

all_counts=sums_of(df)

# Regions form an exclusive partition in this toy model.
by_region=(
    df.groupby("region")[count_cols]
      .sum()
)
assert (by_region.sum().astype(int)==all_counts).all()

# Channels also form an exclusive partition.
by_channel_counts=(
    df.groupby("channel")[count_cols]
      .sum()
)
assert (
    by_channel_counts.sum().astype(int)==all_counts
).all()

# Month drill-down -> parent:
by_month_channel=aggregate_metrics(
    df,["month","channel"]
)

for month in ["2026-01","2026-02"]:
    parent=monthly.loc[
        monthly["month"]==month,count_cols
    ].iloc[0].astype(int)

    children=by_month_channel.loc[
        by_month_channel["month"]==month,count_cols
    ].sum().astype(int)

    assert (parent==children).all()

print("PARENT_CHILD_COUNTS_QA=PASS")
~~~

**Không** test `SUM(child activation_rate)==parent activation_rate`; đó chính là hành vi sai. Test **count conservation**, rồi recompute ratio từ parent counts.

### 13.7. Không biến quần thể rỗng thành 0%

~~~python
empty=df.loc[df["month"]=="2099-01"]
zero_result=aggregate_metrics(empty,[])

assert zero_result.loc[0,"eligible"]==0
assert zero_result.loc[0,"activated"]==0
assert pd.isna(
    zero_result.loc[0,"activation_rate"]
)

print({
    "eligible":0,
    "activation_rate":"N/A - no eligible population"
})
~~~

N/A vì denominator bằng 0 khác **0% khi có 100 eligible nhưng 0 activated**. Dashboard có thể dùng ký hiệu “—” và tooltip “Không có quần thể đủ điều kiện” để tránh nhầm.

### 13.8. Kiểm filter monotonicity ở đúng metric

Với một **subpopulation filter**:

- Eligible trong subset ≤ eligible toàn bộ.
- Activated trong subset ≤ activated toàn bộ.
- Activation **rate có thể tăng hoặc giảm**; nó **không** có quy luật monotonic dưới lọc.

~~~python
base=aggregate_metrics(
    df.loc[df["month"]=="2026-01"],[]
)
selected=aggregate_metrics(
    df.loc[
        (df["month"]=="2026-01")&
        (df["channel"]=="Organic")
    ],[]
)

assert selected.loc[0,"eligible"]<=base.loc[0,"eligible"]
assert selected.loc[0,"activated"]<=base.loc[0,"activated"]

# Rates need NOT obey monotonicity:
assert selected.loc[0,"activation_rate"] > (
    base.loc[0,"activation_rate"]
)

print("FILTER_SUBPOPULATION_BOUNDS=PASS")
~~~

Đây là kiểm tra **counts không tạo thêm units** chứ không phải yêu cầu tỷ lệ trong subset ≤ tỷ lệ tổng. Một dashboard có Organic activation cao hơn all-channel là hoàn toàn có thể đúng.

## 14. Base R: tự đối soát count và filter

Các khối chạy bằng **base R**; không cần kết nối cơ sở dữ liệu. Chúng tái tạo 8 rows từ đầu, độc lập với Python.

### 14.1. Tạo dữ liệu và pending

~~~r
kpi <- data.frame(
  month=c(
    rep("2026-01",4),
    rep("2026-02",4)
  ),
  region=rep(c("Bắc","Bắc","Nam","Nam"),2),
  channel=rep(c("Organic","Paid"),4),
  eligible=c(100,200,80,120,120,180,100,100),
  activated=c(40,50,32,24,54,54,40,30),
  created=c(80,100,70,60,100,120,80,50),
  cancelled=c(8,20,7,18,10,24,8,15),
  paid=c(60,70,55,35,75,80,60,30),
  stringsAsFactors=FALSE
)

kpi$pending <- with(
  kpi,created-cancelled-paid
)

stopifnot(
  nrow(kpi)==8,
  length(unique(
    paste(kpi$month,kpi$region,kpi$channel,sep="|")
  ))==8,
  all(kpi$eligible>0),
  all(kpi$activated>=0),
  all(kpi$activated<=kpi$eligible),
  all(kpi$pending>=0),
  all(kpi$created==
      kpi$cancelled+kpi$paid+kpi$pending),
  sum(kpi$eligible)==1000,
  sum(kpi$activated)==324,
  sum(kpi$created)==660,
  sum(kpi$cancelled)==110,
  sum(kpi$paid)==465,
  sum(kpi$pending)==85
)

cat("R SOURCE GRAIN QA = PASS\n")
~~~

### 14.2. Tổng hợp month và tính lại rates

~~~r
count_cols <- c(
  "eligible","activated","created",
  "cancelled","paid","pending"
)

monthly_r <- aggregate(
  kpi[count_cols],
  by=list(month=kpi$month),
  FUN=sum
)

monthly_r$activation_rate <- with(
  monthly_r,activated/eligible
)
monthly_r$cancellation_rate <- with(
  monthly_r,cancelled/created
)

stopifnot(
  all(monthly_r$eligible==c(500,500)),
  all(monthly_r$activated==c(146,178)),
  all(monthly_r$created==c(310,350)),
  all(monthly_r$cancelled==c(53,57)),
  isTRUE(all.equal(
    monthly_r$activation_rate,c(.292,.356)
  ))
)

overall_activation <- sum(kpi$activated)/sum(kpi$eligible)
overall_cancel <- sum(kpi$cancelled)/sum(kpi$created)

stopifnot(
  isTRUE(all.equal(overall_activation,.324)),
  isTRUE(all.equal(overall_cancel,110/660))
)

print(monthly_r)
~~~

### 14.3. Filter tháng 1 + Organic và hai mẫu số khác

~~~r
jan <- subset(kpi,month=="2026-01")
jan_organic <- subset(jan,channel=="Organic")

e <- sum(jan_organic$eligible)
a <- sum(jan_organic$activated)

rate_organic <- a/e
share_eligible_all <- a/sum(jan$eligible)
share_of_all_activated <- a/sum(jan$activated)

stopifnot(
  e==180,a==72,
  isTRUE(all.equal(rate_organic,.4)),
  isTRUE(all.equal(share_eligible_all,.144)),
  isTRUE(all.equal(
    share_of_all_activated,72/146
  ))
)

print(c(
  rate_in_organic=rate_organic,
  organic_activated_over_all_eligible=share_eligible_all,
  organic_share_of_all_activated=share_of_all_activated
))
~~~

### 14.4. Mean of rates vs ratio of sums

~~~r
jan$cell_rate <- jan$activated/jan$eligible

wrong_avg <- mean(jan$cell_rate)
right_rate <- sum(jan$activated)/sum(jan$eligible)
weighted <- weighted.mean(
  jan$cell_rate,w=jan$eligible
)

stopifnot(
  isTRUE(all.equal(wrong_avg,.3125)),
  isTRUE(all.equal(right_rate,.292)),
  isTRUE(all.equal(weighted,right_rate))
)

print(c(
  unweighted_mean_of_rates=wrong_avg,
  ratio_of_sums=right_rate,
  denominator_weighted_rate=weighted
))
~~~

Trong R cũng phải phân biệt `sum(unique users of rows)` và `length(unique(user_id))`. `aggregate` trên counts chỉ đúng với **các partitions đã chứng minh rời nhau ở grain đó**.

## 15. Semantic layer và DAX: số liệu đúng dù slicer thay đổi

Trong Power BI, Tableau, Looker hoặc một BI tool khác, vấn đề không nằm ở tên hàm mà ở **cấp thực thi và phạm vi filter**. Một semantic layer nên cung cấp **base count measures và derived ratio measures**, không lưu một cột rate rồi kéo thả `AVERAGE(rate)`.

### 15.1. Ví dụ DAX với bảng aggregate cùng grain

Giả sử một bảng Power BI tên `kpi` chứa **đúng tám ô** với các cột `month`, `region`, `channel`, `eligible`, `activated`, `created`, `cancelled`.

~~~dax
Eligible Account-Months =
SUM('kpi'[eligible])

Activated Account-Months =
SUM('kpi'[activated])

Activation Rate =
DIVIDE(
    [Activated Account-Months],
    [Eligible Account-Months]
)

Created Bookings =
SUM('kpi'[created])

Cancelled Bookings =
SUM('kpi'[cancelled])

Cancellation Rate =
DIVIDE(
    [Cancelled Bookings],
    [Created Bookings]
)
~~~

`DIVIDE` trả BLANK khi denominator bằng 0 theo cách dùng mặc định, phù hợp hơn việc tự hiển thị 0% khi không có tập đủ điều kiện.

**Đây là measures**, không phải calculated columns chứa cell rates rồi lấy trung bình. Khi slicer chọn tháng/vùng/kênh, cùng filter context tác động lên cả hai base counts.

### 15.2. Tham chiếu all-channel nhưng giữ month/region

Nếu metric **được định nghĩa** là “tỷ trọng activated trong kênh đang chọn so với **all channels** trong cùng tháng/vùng”, cần cố ý bỏ filter channel **ở denominator**:

~~~dax
Selected Channel Share of Activated =
DIVIDE(
    [Activated Account-Months],
    CALCULATE(
        [Activated Account-Months],
        REMOVEFILTERS('kpi'[channel])
    )
)
~~~

Khi tháng 1 và Organic được chọn, numerator=72, denominator=146, share≈49,32%. Nhưng measure trên chỉ bỏ filter cột `'kpi'[channel]`. Nếu model có slicer/filter trên **bảng chiều channel riêng** `dim_channel`, có thể phải bỏ filter trên **dimension phù hợp** thay vì chỉ fact column. Điều này phụ thuộc data model/relationships; không sao chép công thức vào production mà chưa kiểm filter lineage.

Không dùng `REMOVEFILTERS('kpi')` một cách rộng rãi: thao tác đó có thể loại cả month/region filters, khiến mẫu số thành 324 activated toàn bộ hai tháng — **sai đối với share within Jan**.

### 15.3. Semantic measures còn cần business approval

Ngay cả khi DAX `DIVIDE(SUM(...),SUM(...))` đúng số học, metric vẫn có thể sai nếu:

- Một nguồn đếm unique accounts theo timezone khác.
- Một người gắn hai channels trong cùng tháng.
- Số booking canceled là events, không phải unique bookings.
- Eligibility chưa đủ maturity hoặc dùng snapshot khác.
- Người xem có row-level security khác với dataset source.
- Fact đã bị nhân bản do relationship many-to-many.

**Một công thức BI không thay thế data model và metric contract.**

## 16. Interaction matrix: dashboard lọc những chart nào?

Một dashboard thực tế có thể có:

- KPI activation rate.
- KPI cancellation rate.
- Biểu đồ số activated theo channel.
- Biểu đồ tỷ trọng activated theo channel.
- Bảng drill-down month → region → channel.
- Slicer month/region/channel và chart filter theo booking status.

Ma trận hành vi minh họa:

| Control | Activation rate | Cancellation rate | Share of activations | Total eligible reference |
| --- | --- | --- | --- | --- |
| **Month** | Lọc cùng cohort | Lọc booking created month | Giữ month trong tham chiếu | Lọc month |
| **Region** | Lọc cùng population | Lọc booking region | Giữ region trong tham chiếu | Lọc region |
| **Channel** | Lọc E và A | Lọc B và C | Lọc numerator; bỏ channel ở denominator | Tuỳ metric: selected vs all |
| **Booking status** | **Không áp vào eligible population** | Status là tiêu chí numerator, không làm co created B | Không liên quan | Không liên quan |
| **Top N visual** | Có thể chỉ ẩn các hàng | Không tự thay nguồn denominator | Phải công bố total policy | Không tự thay total |
| **Maturity gate** | Chỉ cohorts đủ 7-day window | Chỉ dùng booking states tại as-of | Cùng nguồn đo eligible/activated | Tuân thủ coverage |
| **RLS/permissions** | Tuân thủ dữ liệu được cấp quyền | Tuân thủ | Tuân thủ | Tuân thủ |

### 16.1. “Khóa mẫu số” có hai nghĩa khác nhau

1. **Không làm mất eligible cases khi numerator event bị filter**: cần giữ **base eligible population**. Đây là quy tắc để activation rate đúng.
2. **Cố tình giữ denominator all-channel khi user chọn một channel**: chỉ có ý nghĩa cho metric **share of all-channel**. Không áp máy móc cho conversion rate within selected channel.

Người thiết kế cần quyết định cái nào trước khi cấu hình cross-filter.

### 16.2. Cross-highlighting không nhất thiết là cross-filtering

Một biểu đồ có thể tô sáng Organic nhưng vẫn hiển thị tổng toàn bộ, hoặc thực sự chỉ giữ Organic rows. Tùy công cụ, tương tác “highlight” và “filter” khác nhau. Khi kiểm thử cần:

- So **giá trị numerator/denominator** sau tương tác.
- Không chỉ xem màu/chiều cao thanh.
- Kiểm tooltip có công bố mẫu số đang dùng.
- Kiểm nhấn “clear selections” trả đúng baseline.
- Kiểm mobile/tablet view không thay context.
- Kiểm drill-through được chuyển các chiều nào.

### 16.3. Một quyết định UX tốt: đưa denominator vào tooltip

Ví dụ tooltip của biểu đồ activation:

> “Organic, Jan: **72 activated / 180 eligible account-tháng = 40,0%**. Cohort 7 ngày đã đủ maturity. Snapshot as-of 2026-03-10.”

Tooltip của **share**:

> “Organic, Jan: **72 activated / 146 activated tất cả kênh = 49,3%**. Tháng/vùng được giữ, channel được bỏ ở denominator.”

Hai tooltip này ngăn rất nhiều tranh luận khi người xem thấy cùng một nhóm nhưng hai tỷ lệ khác nhau.

## 17. Thời gian, maturity và snapshot: denominator còn có chiều thời gian

### 17.1. Tháng được gán ở đâu?

Nếu activation rate thuộc **eligible cohort tháng 1**, tính:

\[
\frac{\text{Accounts eligible Jan và activated trong 7 ngày}}
{\text{Accounts eligible Jan đủ maturity}}.
\]

Không lấy “activation events xảy ra trong Jan” chia “accounts eligible trong Jan” nếu có activation của cohort Dec rơi vào Jan và activation của cohort Jan rơi sang Feb. Đó là phép chia **không cùng cohort**.

### 17.2. Dữ liệu đang pending khác thất bại

Giả sử tại as-of 2026-02-28, một account mới eligible 2026-02-27 chưa đi hết 7 ngày. Nó có thể:

- Đã activated trong 1 ngày.
- Chưa activated nhưng vẫn có 6 ngày để chuyển đổi.
- Event nguồn chưa được đồng bộ.

Đếm nó là failure sẽ làm denominator và tỷ lệ có **censoring bias**. Chọn metric rõ:

- **Matured D7 activation rate** chỉ dùng cohort có đủ 7 ngày và ingestion buffer.
- Hoặc một **provisional rate** nêu denominator/risk set/status khác, không so như nhau với finalized rate.
- Nếu muốn xử lý right-censoring có mô hình, cần survival/hazard/at-risk estimands khác, không coi đó là cùng simple proportion.

### 17.3. Snapshot as-of phải cùng lúc cho các vế

Ví dụ numerator cập nhật tới 2026-03-10 nhưng denominator là bản extract 2026-03-01 có thể tạo \(A>E\) hoặc ngược lại. Cần:

- Source watermark và `available_at`.
- Event-time vs processing-time phân biệt.
- Snapshot ID áp dụng đồng bộ cho eligibility, activation và booking status.
- Late-arrival/backfill policy.
- Restatement ledger: bản nào bị thay, vì sao, ảnh hưởng KPI nào.
- Không trộn trạng thái booking mới với created booking count của extract cũ mà không có quyết định công bố phiên bản.

### 17.4. Tự sửa numerator sau khi filter?

Khi nhấn lọc chỉ “activated=true”, một dashboard có thể giữ card eligible count từ snapshot gốc ở trang khác nhưng numerator từ bản cập nhật mới. Tỷ lệ có thể trông hợp lý trong biên 0–100% mà vẫn sai. **Hệ thống phải có kiểm thử snapshot alignment**, không chỉ giới hạn toán học \(A\le E\).


## 18. Simpson’s paradox: mỗi nhóm tốt hơn, tổng lại kém hơn

Khi KPI tổng hợp thay đổi, cần hỏi bao nhiêu phần do **tỷ lệ trong từng nhóm** và bao nhiêu phần do **trọng số các nhóm**. Simpson’s paradox có thể làm tỷ lệ toàn cục biến động trái hướng với tất cả tỷ lệ thành phần.

### 18.1. Ví dụ độc lập, không cộng vào tám ô của case chính

| Kỳ | Segment | Eligible | Activated | Activation rate |
| --- | --- | ---: | ---: | ---: |
| P1 | High-fit | 100 | 90 | 90% |
| P1 | Low-fit | 100 | 10 | 10% |
| P2 | High-fit | 20 | 19 | 95% |
| P2 | Low-fit | 180 | 36 | 20% |

Từ P1 sang P2, **High-fit tăng 90% → 95%**, **Low-fit tăng 10% → 20%**. Nhưng tỷ lệ toàn bộ:

\[
Rate_{P1}=(90+10)/(100+100)=\boxed{50\%},
\]

\[
Rate_{P2}=(19+36)/(20+180)=\boxed{27,5\%}.
\]

Tổng **giảm 22,5 điểm phần trăm** dù cả hai nhóm tăng rate, vì High-fit giảm tỷ trọng mẫu số từ 50% xuống 10%.

Nếu chuẩn hóa cả hai kỳ về cùng trọng số 50% High-fit, 50% Low-fit:

\[
Standardized_{P1}=0,5(90\%)+0,5(10\%)=\boxed{50\%},
\]

\[
Standardized_{P2}=0,5(95\%)+0,5(20\%)=\boxed{57,5\%}.
\]

**Không kết luận nhân quả:** các rates chỉ là dữ liệu giả lập mô tả; không có thiết kế thử nghiệm hay uncertainty inference. Sự dịch chuyển cơ cấu có thể do selection hoặc chiến lược phân phối leads.

### 18.2. Python kiểm Simpson

~~~python
simpson=pd.DataFrame([
    ("P1","High-fit",100,90),
    ("P1","Low-fit",100,10),
    ("P2","High-fit",20,19),
    ("P2","Low-fit",180,36)
],columns=["period","segment","eligible","activated"])

simpson["rate"]=simpson["activated"]/simpson["eligible"]

totals=simpson.groupby("period")[["eligible","activated"]].sum()
totals["rate"]=totals["activated"]/totals["eligible"]

within=simpson.pivot(
    index="segment",columns="period",values="rate"
)

assert np.isclose(totals.loc["P1","rate"],.50)
assert np.isclose(totals.loc["P2","rate"],.275)
assert (within["P2"]>within["P1"]).all()

std_p1=.5*within.loc["High-fit","P1"]+.5*within.loc["Low-fit","P1"]
std_p2=.5*within.loc["High-fit","P2"]+.5*within.loc["Low-fit","P2"]

assert np.isclose(std_p1,.50)
assert np.isclose(std_p2,.575)

print(totals)
print({"standardized_P1":std_p1,"standardized_P2":std_p2})
~~~

### 18.3. Phân rã chính xác thay đổi activation trong tám ô

Trong bộ số liệu chính:

| Kênh | Jan: E, A, rate | Feb: E, A, rate |
| --- | --- | --- |
| Organic | 180, 72, **40%** | 220, 94, **42,727%** |
| Paid | 320, 74, **23,125%** | 280, 84, **30%** |
| All | 500, 146, **29,2%** | 500, 178, **35,6%** |

Đặt \(w_{t,c}=E_{t,c}/\sum_c E_{t,c}\), \(r_{t,c}=A_{t,c}/E_{t,c}\). Chọn quy tắc phân rã **giữ trọng số kỳ 2 ở thành phần within**:

\[
\Delta R=
\underbrace{\sum_c(w_{2,c}-w_{1,c})r_{1,c}}_{\text{mix}}
+\underbrace{\sum_c w_{2,c}(r_{2,c}-r_{1,c})}_{\text{within}}.
\]

Với Organic \(w_1=0,36,w_2=0,44\) và Paid \(w_1=0,64,w_2=0,56\):

\[
Mix=(0,44-0,36)0,4
+(0,56-0,64)0,23125
=\boxed{+0,0135=+1,35\text{ pp}}.
\]

\[
Within=0,44(94/220-72/180)
+0,56(84/280-74/320)
=\boxed{+0,0505=+5,05\text{ pp}}.
\]

\[
\boxed{\Delta R=1,35+5,05=6,40\text{ pp}}.
\]

Nếu dùng reference weights khác, phân rã thành phần có thể khác nhưng **tổng chênh** không đổi. Cần ghi rõ phương pháp chọn; không gọi “+5,05 pp” là uplift do một chiến dịch nếu không có nhận diện nhân quả.

### 18.4. Python đối soát mix/within

~~~python
channel_month=aggregate_metrics(df,["month","channel"])
rates=channel_month.pivot(
    index="channel",columns="month",
    values="activation_rate"
)
exposures=channel_month.pivot(
    index="channel",columns="month",
    values="eligible"
)

w1=exposures["2026-01"]/exposures["2026-01"].sum()
w2=exposures["2026-02"]/exposures["2026-02"].sum()

r1=rates["2026-01"]
r2=rates["2026-02"]

mix_component=float(((w2-w1)*r1).sum())
within_component=float((w2*(r2-r1)).sum())

assert np.isclose(mix_component,.0135)
assert np.isclose(within_component,.0505)
assert np.isclose(mix_component+within_component,.356-.292)

print({
    "mix_pp":100*mix_component,
    "within_pp":100*within_component,
    "overall_delta_pp":100*(mix_component+within_component)
})
~~~

## 19. Trường hợp biên: zero, NULL, multi-select và Top N

### 19.1. Tỷ lệ 0% khác không có denominator

| Denominator | Numerator | Trạng thái hợp lệ |
| ---: | ---: | --- |
| 100 | 0 | **0%** |
| 0 | 0 | **N/A**, không có population |
| 0 | 1 | **DATA ERROR**, vượt mẫu số |
| NULL | 0 | **UNKNOWN**, denominator chưa biết |
| 100 | NULL | **PENDING / DATA QUALITY BLOCKED**, tùy policy |
| 100 | 5 | **5%** |

Không dùng `COALESCE(ratio,0)` để biến một vấn đề source coverage thành “hiệu suất 0%”.

### 19.2. Multiple channel selections

Ở Jan:

- Organic được chọn → **72/180=40%**.
- Paid được chọn → **74/320=23,125%**.
- Cả hai kênh → **146/500=29,2%**.
- Không chọn kênh: nếu UI quy định “reset/all”, trả 29,2%; nếu “none selected”, trả N/A. Phải khóa UX semantics và kiểm.
- Nếu hiển thị share of all activations, Organic **72/146≈49,32%** và Paid **74/146≈50,68%**, cộng đúng 100%.

### 19.3. Top N không đồng nghĩa denominator chỉ có Top N

Một biểu đồ Top 3/10 channels có thể chỉ **ẩn bảy dòng nhỏ**. Nếu KPI là “share of all channels”, denominator vẫn tính trên **cả 10 channels được phép**, trừ khi metric được đặt tên “share within shown Top 3”.

Có thể bị rò rỉ dữ liệu khi các nhóm quá nhỏ; quyền xem dữ liệu và suppression có thể yêu cầu xử lý thêm. **Reference denominator không được dùng để vượt RLS hoặc tiết lộ nhóm không được phép.**

### 19.4. Tỷ lệ khác nhau có mẫu số khác nhau

| KPI | Numerator | Denominator |
| --- | --- | --- |
| Activation rate | Activated eligible account-tháng | Eligible account-tháng |
| Cancellation rate | Cancelled unique bookings as-of | Created unique bookings |
| Refund rate | Refunded bookings | Eligible paid bookings theo policy |
| CAC | Acquisition spend | Acquired customers |
| AOV | Qualifying GMV | Qualifying orders |
| Resolution rate | Resolved tickets | Tickets trong cohort đã đủ maturity |

Đừng lấy mẫu số mặc định là `COUNT(booking_id)` cho mọi KPI.

### 19.5. CAC cũng là ratio of sums

Tình huống **độc lập**:

- Organic: spend 1.000 đơn vị, acquired 100 → CAC=10.
- Paid: spend 900 đơn vị, acquired 30 → CAC=30.

Unweighted mean of CAC:

\[
(10+30)/2=\boxed{20}.
\]

CAC tổng:

\[
\boxed{(1000+900)/(100+30)=1900/130\approx14,62}.
\]

Muốn weighted average của CAC phải weight theo **acquired count**, không phải theo sessions hay số hàng đã join.

### 19.6. Đừng lọc theo thuộc tính phát sinh sau outcome

Nếu `premium_segment` chỉ được gán cho người **đã đặt booking**, dùng segment đó để so activation eligible accounts có thể tạo selection bias. Phân loại theo thông tin **biết trước outcome** hoặc thay metric contract để phản ánh quần thể có ý nghĩa; không gọi phân khúc hậu nghiệm là nguyên nhân hiệu suất.

## 20. Kiểm thử tự động từ source tới filter của dashboard

### 20.1. Các lớp QA

| Lớp | Kiểm tra | Lỗi bị bắt |
| --- | --- | --- |
| Source | ID uniqueness, missing, status enumeration | Booking duplicate |
| Grain | Một row/account-tháng hay booking | JOIN fanout |
| Domain | \(0\le A\le E,\ 0\le C\le B\) | Numerator sai |
| Balance | Created = cancelled + paid + pending | Thiếu trạng thái |
| Aggregation | Parent counts = sum children counts | Sai GROUP BY |
| Filter | Outcome selection không co eligibility | 100% giả |
| Reference | Share giữ đúng all-channel denominator | Organic share thành 100% |
| Time | Maturity, watermark, snapshot alignment | Pending thành failure |
| UI | Tooltip, Top N, drill, reset, multi-select | Sai filter context |
| Security | RLS và quyền đọc dữ liệu | Vượt scope |
| Change | Metric contract và version history | Lặng lẽ đổi công thức |

### 20.2. Golden values cho regression tests

- No filter: **324/1000=32,4%** activation; **110/660≈16,67%** cancellation.
- Jan: **146/500=29,2%**; cancellation **53/310≈17,10%**.
- Feb: **178/500=35,6%**; cancellation **57/350≈16,29%**.
- Jan Organic: **72/180=40%**.
- Jan Paid: **74/320=23,125%**.
- Jan North: **90/300=30%**.
- Jan Organic share of all activated: **72/146≈49,315%**.
- Empty eligible: **N/A**, không phải 0%.
- JOIN fixture: naive **6/9≈66,67%**, correct **3/6=50%**.
- Feb by regions: **108+70=178** activated.
- Booking states: **110+465+85=660** created.

Không chỉ snapshot số hiển thị. Lưu **định nghĩa, filter semantics, source cutoff và snapshot ID** cùng expected values.

### 20.3. Python: kiểm mọi ô tháng × vùng × kênh

~~~python
from itertools import product

months=["2026-01","2026-02"]
regions=["Bắc","Nam"]
channels=["Organic","Paid"]

for month,region,channel in product(months,regions,channels):
    leaf=df.loc[
        (df["month"]==month)&
        (df["region"]==region)&
        (df["channel"]==channel)
    ]
    assert len(leaf)==1
    row=aggregate_metrics(leaf,[]).iloc[0]
    assert 0<=row["activated"]<=row["eligible"]
    assert np.isclose(
        row["activation_rate"],
        row["activated"]/row["eligible"]
    )

for month in months:
    parent=aggregate_metrics(
        df.loc[df["month"]==month],[]
    ).iloc[0]
    children=df.loc[df["month"]==month,count_cols].sum()

    for col in count_cols:
        assert np.isclose(
            float(parent[col]),float(children[col])
        )

print("ALL_8_LEAVES_AND_MONTH_ROLLUPS=PASS")
~~~

### 20.4. Python: reference denominator còn nguyên khi channel được chọn

~~~python
jan=df.loc[df["month"]=="2026-01"]
org=jan.loc[jan["channel"]=="Organic"]
paid=jan.loc[jan["channel"]=="Paid"]

all_activated=int(jan["activated"].sum())
n_org=int(org["activated"].sum())
n_paid=int(paid["activated"].sum())

assert all_activated==146
assert (n_org,n_paid)==(72,74)

share_org=n_org/all_activated
share_paid=n_paid/all_activated

assert np.isclose(share_org,72/146)
assert np.isclose(share_paid,74/146)
assert np.isclose(share_org+share_paid,1)
assert not np.isclose(share_org,1)

print("ALL_CHANNEL_REFERENCE_DENOMINATOR=PASS")
~~~

### 20.5. Mutation tests: cố tình phá công thức

Một bộ test tốt phải báo **FAIL** nếu người phát triển:

1. Đổi `SUM(A)/SUM(E)` thành `AVG(A/E)`.
2. Lọc `activated=true` trước `COUNT(eligible)`.
3. SUM flag account sau join booking.
4. Bỏ Paid khỏi denominator của all-channel activated share.
5. Cộng distinct users theo tháng rồi gọi unique users toàn kỳ.
6. Đếm booking status events thay vì one-row/booking as-of.
7. Biến zero denominator/unknown thành 0%.

Việc ratio đúng số học **khác** đánh giá uncertainty thống kê: muốn thêm confidence intervals theo cỡ mẫu phải bảo đảm metric/grain đã đúng **trước**. Không dùng CI để “chữa” một mẫu số sai.

## 21. Diễn giải KPI và ra quyết định có căn cứ

Dashboard giả lập sau QA:

| KPI | Tháng 1 | Tháng 2 | Chênh |
| --- | ---: | ---: | ---: |
| Eligible account-tháng | 500 | 500 | 0 |
| Activated account-tháng | 146 | 178 | +32 |
| **Activation rate** | **29,20%** | **35,60%** | **+6,40 pp** |
| Created bookings | 310 | 350 | +40 |
| Cancelled as-of bookings | 53 | 57 | +4 |
| **Cancellation rate** | **17,10%** | **16,29%** | **−0,81 pp** |

Sự thay đổi KPI là **mô tả**, không chứng minh một quyết định marketing hay giao diện gây tác động. Trước khi khuyến nghị, phải kiểm metric correctness, mix shift, campaign assignment, business calendar, sampling, maturity và model/experiment design phù hợp.

### 21.1. Ví dụ hai tooltip không thể hoán đổi

**Activation rate (Organic, Jan)**

> “72 activated / 180 eligible account-tháng = **40,0%**. Cửa sổ D7 đủ maturity, as-of 2026-03-10. Month và channel cùng áp vào numerator/denominator.”

**Organic share of activated (Jan)**

> “72 activated Organic / 146 activated tất cả kênh = **49,32%**. Filter channel cố ý không tác động reference denominator.”

### 21.2. Khi filter làm KPI thay đổi đáng ngờ

1. Ghi lại **filter context**, metric name và screenshot/metadata **không chứa PII**.
2. Hiển thị base numerator, denominator và as-of snapshot.
3. So query ở grain nguồn; kiểm unique IDs, fanout, many-to-many.
4. Kiểm eligibility, 7-day maturity, booking states và as-of alignment.
5. Reaggregate from counts, kiểm parent-child consistency.
6. So filter behavior với interaction matrix.
7. Kiểm NULL/zero, Top N, multiple selections và RLS.
8. Nếu còn mismatch, gắn **DATA_QUALITY_BLOCKED**, không trình bày như business trend.
9. Sau khi qua QA, mới nghiên cứu statistical uncertainty, segmentation và giả thuyết nguyên nhân.
10. Nếu cần kết luận nhân quả, xác định estimand và thiết kế causal/experiment riêng.

### 21.3. Một đoạn trình bày có căn cứ

> “Activation rate account-tháng tăng từ **29,2% lên 35,6%** (+6,4 điểm phần trăm) trong bộ dữ liệu giả lập. KPI được tính từ **tổng activated chia tổng eligible**, cùng cohort, cửa sổ 7 ngày đã đủ maturity; không lấy trung bình rate theo ô. Theo phân rã mô tả với trọng số kỳ 2, +1,35 pp liên quan thay đổi tỷ trọng Organic/Paid và +5,05 pp liên quan các rate trong kênh. Organic Jan có activation rate **72/180=40%**, không phải tỷ trọng trong tổng activated là **72/146≈49,32%**. Những số này chưa đủ chứng minh causal uplift; cần kiểm source, snapshot, mix và thiết kế phân tích riêng trước khi quy nguyên nhân.”

## 22. Checklist triển khai và bàn giao dashboard

### 22.1. Trước khi dựng

- [ ] Câu hỏi và metric contract có owner phê duyệt.
- [ ] Grain, khóa và attribution mỗi fact rõ.
- [ ] Eligibility, denominator, numerator windows được xác định.
- [ ] Phân biệt additive, semi-additive, non-additive metrics.
- [ ] Timezone, as-of, watermark, maturity và restatement.
- [ ] Filter scopes và reference denominators được định nghĩa.
- [ ] Access/RLS và chính sách hiển thị nhóm nhỏ được chốt.

### 22.2. Khi viết SQL/semantic measures

- [ ] Base counts tách khỏi derived ratios.
- [ ] `SUM(num)/SUM(denom)`, không `AVG(stored_rate)`.
- [ ] Không SUM unique users chồng lấn qua kỳ.
- [ ] Preaggregate quan hệ many-to-many; kiểm cardinality.
- [ ] Outcome predicate không loại đối tượng chưa có outcome.
- [ ] Zero denominator là N/A, missing source là blocked/unknown.
- [ ] Reference filters chỉ được bỏ theo contract, không vô hiệu hóa security.
- [ ] Metric labels và tooltip có counts/units.

### 22.3. Khi QA

- [ ] Golden cases: toàn bộ, Jan, Feb, channel, region.
- [ ] Parent-child conservation và duplicate cells.
- [ ] Numerator bounds và booking status balance.
- [ ] Cross-filter, Top N, multi-select, reset, drill-through.
- [ ] Snapshot consistency và mature/immature cohorts.
- [ ] Negative/mutation tests phát hiện intentionally broken metrics.
- [ ] SQL, Python/R và BI result đối soát cùng snapshot.
- [ ] Rate changes được xem kèm mẫu số, uncertainty, mix.

### 22.4. Khi vận hành

- [ ] Metric owners, alerting và rollback policy.
- [ ] Documented restatements/source changes.
- [ ] Không để người xem nhầm “share of all” với “within group rate”.
- [ ] N/A không bị hiển thị như 0%.
- [ ] Tách mix/Simpson khỏi thay đổi trong nhóm.
- [ ] Không kết luận nhân quả khi chưa có thiết kế phù hợp.

### 22.5. Quy trình QA tổng thể

~~~mermaid
flowchart TD
    A["Raw account / booking / event grains"] --> B["Source and snapshot QA"]
    B --> C["Eligible account-month fact"]
    B --> D["Unique booking status-as-of fact"]
    C --> E["Base numerator and denominator counts"]
    D --> E
    E --> F["Approved filter and reference scope"]
    F --> G["Ratio-of-sums / distinct union / snapshot logic"]
    G --> H["Golden values, roll-up and filter invariants"]
    H --> I{"QA PASS?"}
    I -- "Không" --> J["Block publishing and investigate"]
    I -- "Có" --> K["Dashboard with counts, units and as-of"]
    K --> L["Monitor restatements and metric drift"]
~~~

Sơ đồ không có bước “lấy trung bình các tỷ lệ từ chart con” vì **mẫu số phải được giữ nhất quán tới điểm cuối của phép tính**, hoặc metric phải dùng toán tử union/quantile/snapshot riêng nếu bản chất không additive.


## 23. Bài tập thực hành

**Bài 1–24** sử dụng **bảng tám ô tháng × vùng × kênh ở mục 4**, ngoại trừ những bài ghi rõ **fixture JOIN độc lập**, **Simpson độc lập** hoặc **CAC độc lập**. Không cộng những bộ dữ liệu khác nhau. Các số đếm đều thuộc snapshot as-of 2026-03-10 theo hợp đồng giả lập, có duy nhất một channel/region cho mỗi account-tháng và booking, trừ khi đề bài yêu cầu đánh giá tình huống bất thường.

### Bài 1 — Grain

Một bảng có `account_id`, `eligible_month`, `activated_7d`; một bảng khác có `booking_id`, `account_id`, `status_asof`. Hãy nêu grain/khóa của từng bảng và vì sao nối bằng account_id rồi SUM activated flag có thể sai.

### Bài 2 — Định nghĩa mẫu số

Viết numerator, denominator, time anchor, maturity và filter rule của **activation rate D7 trên eligible account-tháng**. Điều kiện “activated within 7 days” phải là filter population hay thuộc tính numerator?

### Bài 3 — Tỷ lệ tháng 1

Từ bốn ô tháng 1, tính eligible, activated, activation rate, created bookings, canceled và cancellation rate. Không lấy trung bình các tỷ lệ ô.

### Bài 4 — Tỷ lệ tháng 2

Tính các giá trị tương ứng của tháng 2 và xác định chênh activation rate theo điểm phần trăm từ tháng 1.

### Bài 5 — Tổng hai tháng

Tính tổng eligible account-tháng, activated account-tháng và tỷ lệ activation trên **account-month opportunities**, sau đó giải thích vì sao không được gọi tổng eligible là “unique accounts hai tháng”.

### Bài 6 — Trung bình tỷ lệ nhóm

Tháng 1 có bốn tỷ lệ activation: 40%, 25%, 40%, 20%. Tính trung bình thường và so với tỷ lệ tháng 1 đúng. Viết công thức weighted average hợp lệ.

### Bài 7 — Organic ở tháng 1

Chọn tháng 1 + Organic. Tính mẫu số đủ điều kiện, tử số kích hoạt và activation rate trong kênh. Nếu card hiển thị 72/500 thì nó đang đo gì?

### Bài 8 — Paid ở tháng 1

Chọn tháng 1 + Paid. Tính activation rate và so với Organic. Có thể suy Paid **gây** conversion thấp hơn chỉ từ chênh rate không?

### Bài 9 — Tỷ trọng Organic trong tổng activated

Tính `Organic share of all activated` tháng 1 và tháng 2. Mẫu số trong metric này cần giữ filter nào và bỏ filter nào?

### Bài 10 — So ba mẫu số cùng numerator

Với 72 activated Organic tháng 1, nêu ý nghĩa riêng của \(72/180\), \(72/500\), \(72/146\). Có được gắn chung nhãn “Conversion rate” không?

### Bài 11 — Trạng thái booking

Tính tổng cancelled, paid, pending trong 2 tháng; chứng minh tổng ba trạng thái đúng bằng created bookings. Tính cancellation rate và paid share as-of.

### Bài 12 — Cancellation rate theo kênh

Trong hai tháng gộp, tính cancellation rate của Organic và Paid. Mẫu số booking của mỗi kênh bằng bao nhiêu?

### Bài 13 — Tỷ lệ huỷ khi lọc sai

Một developer viết `WHERE status='cancelled'` trước khi đếm created bookings, rồi tính `COUNT(cancelled)/COUNT(*)`. Kết quả dễ thành bao nhiêu và vì sao? Đề xuất logic đúng.

### Bài 14 — Fanout fixture

Với sáu tài khoản A1–A6 và bảy booking B01–B07 **độc lập** ở mục 9, tính activation rate account-level và tỷ lệ sai khi SUM flag trên LEFT JOIN rows.

### Bài 15 — INNER JOIN cũng sai

Nếu đổi sang INNER JOIN với bảng booking trong fixture, bao nhiêu accounts đủ điều kiện còn xuất hiện? Unique activated/unique account rate bị biến thành bao nhiêu?

### Bài 16 — Distinct users qua thời gian

Một tình huống độc lập có 120 unique users tháng 1, 140 tháng 2 và 50 users chung. Tính unique users của toàn hai tháng và tổng lượt user-tháng. Vì sao hai số khác nhau?

### Bài 17 — Drill-up Bắc/Nam

Tính activated và eligible theo vùng ở tháng 1; đối soát tổng vùng bằng total tháng. Parent activation rate có được lấy trung bình hai region rates không?

### Bài 18 — Không có denominator

Dashboard lọc một kênh/tháng không có account đủ điều kiện và cũng không có activated. Hãy nêu giá trị cần hiển thị và phân biệt với trường hợp 100 eligible nhưng 0 activated.

### Bài 19 — Maturity và snapshot

Một user eligible ngày 27/02, window activation D7. Dashboard refresh 28/02 và chưa thấy activation. Có được tính user đó là failure không? Nếu as-of 10/03 đủ dữ liệu, có khác gì?

### Bài 20 — Simpson case độc lập

Ở P1: High-fit 90/100, Low-fit 10/100. Ở P2: High-fit 19/20, Low-fit 36/180. Tính rates từng nhóm, toàn kỳ và standardized rate ở P2 với target weights 50/50. Giải thích nghịch lý.

### Bài 21 — Phân rã thay đổi theo channel

Dùng tổng tám ô. Jan Organic E180 A72, Paid E320 A74; Feb Organic E220 A94, Paid E280 A84. Với công thức decomposition **mix theo Jan rates và within theo Feb weights**, tính hai thành phần và tổng thay đổi theo điểm phần trăm.

### Bài 22 — BI semantic measure

Viết công thức dạng ratio of sums cho activation rate và nêu lý do cần `REMOVEFILTERS(channel)` ở **denominator** của share of all activated, nhưng không nên REMOVEFILTERS toàn bảng hoặc bỏ cả month/region.

### Bài 23 — QA và mutation tests

Liệt kê ít nhất sáu kiểm thử có thể phát hiện grain/fanout/mẫu số/snapshot/filter sai; nêu một test cố ý làm fail bằng cách thay `SUM(A)/SUM(E)` thành `AVG(A/E)`.

### Bài 24 — Memo quyết định

Viết 8–10 câu giải thích số liệu activation/cancellation Jan–Feb, ý nghĩa của numerator/denominator, Organic rate vs share of all, kết quả phân rã channel mix, giới hạn nhân quả, data QA cần kiểm và khuyến nghị cho dashboard owner. Không sử dụng dữ liệu giả lập như dữ liệu thật.

### Gợi ý tự đối chiếu

1. **Bài 1:** Eligibility fact có grain **account_id × eligible_month**, khóa composite; booking fact **booking_id** và mỗi booking thuộc account/tháng theo attribution hợp lệ. Nối account–booking one-to-many làm **flag activation lặp theo số bookings**, nên SUM trên joined rows không còn đếm unique account-tháng. Cần pre-aggregate/khóa đúng grain hoặc dùng distinct và bảo toàn eligible population.
2. **Bài 2:** Denominator là **unique eligible account-tháng đủ maturity**, numerator là subset **activated trong 7 ngày kể từ eligible**, time anchor `eligible_at`; cùng month/region/channel filter áp vào E và A. `activated_7d` là **numerator criterion**, không được loại chưa activated trước khi đếm eligible; chỉ cohorts đã đủ cửa sổ/as-of hợp lệ được tính.
3. **Bài 3:** Jan \(E=100+200+80+120=\boxed{500}\); \(A=40+50+32+24=\boxed{146}\); rate \(146/500=\boxed{29,2\%}\). Created \(B=80+100+70+60=\boxed{310}\), cancelled \(C=8+20+7+18=\boxed{53}\); rate \(53/310\approx\boxed{17,10\%}\).
4. **Bài 4:** Feb \(E=500\), \(A=178\), rate \(\boxed{35,6\%}\); created \(B=350\), cancelled \(C=57\), rate \(57/350\approx\boxed{16,29\%}\). Activation tăng **35,6−29,2 = 6,4 điểm phần trăm**, không phải 6,4% relative.
5. **Bài 5:** Tổng **1.000 eligible account-tháng** và **324 activated account-tháng**, tỷ lệ **32,4%**. Một account có thể đủ điều kiện cả hai tháng; không đủ dữ liệu để xác định **unique account IDs toàn hai tháng** từ bảng aggregate.
6. **Bài 6:** Mean thường \( (40+25+40+20)/4=\boxed{31,25\%}\) **sai** với rate parent 29,2%. Weighted formula \( \sum_i E_i(A_i/E_i)/\sum_i E_i=\sum_i A_i/\sum_i E_i\); trọng số phải theo **eligible**, không theo số hàng/booking.
7. **Bài 7:** Jan Organic \(E=100+80=\boxed{180}\), \(A=40+32=\boxed{72}\), rate \(72/180=\boxed{40\%}\). \(72/500=14,4\%\) là **activated Organic/all eligible** của Jan, không phải rate trong Organic.
8. **Bài 8:** Jan Paid \(E=200+120=\boxed{320}\), \(A=50+24=\boxed{74}\), rate \(74/320=\boxed{23,125\%}\), thấp hơn Organic 40%. Chênh có thể do mix/selection/confounding; **không đủ chứng minh Paid gây giảm conversion**.
9. **Bài 9:** Jan Organic share \(72/146\approx\boxed{49,315\%}\). Feb \(94/178\approx\boxed{52,809\%}\). Giữ **month/region** context, bỏ **channel restriction** ở denominator của metric tham chiếu all-channel; numerator vẫn áp kênh cần báo cáo. Không bỏ RLS.
10. **Bài 10:** \(72/180=\boxed{40\%}\): activation rate within Organic. \(72/500=\boxed{14,4\%}\): activated Organic trên mọi eligible tháng 1. \(72/146\approx\boxed{49,32\%}\): Organic share of all Jan activated. **Không** đặt chung tên “Conversion rate”.
11. **Bài 11:** Cancelled **110**, paid **465**, pending **85**, created **660**, vì \(110+465+85=\boxed{660}\). Cancellation rate \(110/660=\boxed{16,67\%}\), paid share \(465/660\approx\boxed{70,45\%}\), pending share \(85/660\approx12,88\%\), tổng ba tỷ trọng **100%**.
12. **Bài 12:** Organic created \(80+70+100+80=\boxed{330}\), cancelled \(8+7+10+8=\boxed{33}\), rate \(\boxed{33/330=10\%}\). Paid created \(100+60+120+50=\boxed{330}\), cancelled \(20+18+24+15=\boxed{77}\), rate \(\boxed{77/330\approx23,33\%}\).
13. **Bài 13:** `WHERE status='cancelled'` loại paid/pending khỏi cả tử/mẫu → nếu có cancelled, \(cancelled/cancelled=\boxed{100\%}\) giả. Đếm một row/booking cohort trong denominator, dùng conditional numerator `COUNT(*) FILTER(WHERE status='cancelled')`; chỉ population dimension/time filters tác động cả hai.
14. **Bài 14:** Fixture A1–A6: đúng \(3/6=\boxed{50\%}\). LEFT JOIN tạo 9 rows do A1 có 3 bookings, A3 có 2, A4/A6 có một, A2/A5 một NULL row; 6 lần activated flag trên 9 rows → **66,67% sai**.
15. **Bài 15:** INNER JOIN chỉ giữ **A1,A3,A4,A6 = 4 accounts**; 3 activated/4 = **75%** sai so với 50% của tất cả eligible. A2/A5 không có booking bị loại khỏi denominator.
16. **Bài 16:** Unique union \(120+140-50=\boxed{210}\) users. Tổng user-tháng \(120+140=\boxed{260}\) lượt. Một user có thể đóng góp cả hai tháng nhưng vẫn là một user duy nhất trong union.
17. **Bài 17:** Jan Bắc \(E=100+200=\boxed{300}\), \(A=40+50=\boxed{90}\), rate **30%**. Nam \(E=80+120=\boxed{200}\), \(A=32+24=\boxed{56}\), rate **28%**. Parent \(E=500,A=146\), rate **29,2%**; mean vùng (30%+28%)/2=29% **khác** 29,2%.
18. **Bài 18:** \(0/0\) phải là **N/A / không có quần thể**, không 0%. \(0/100=\boxed{0\%}\) là có quần thể nhưng chưa ai activated. Nếu source unknown, dùng **DATA_QUALITY_BLOCKED** thay vì điền số 0.
19. **Bài 19:** As-of 28/02 user eligible 27/02 chưa đủ D7, **không** tự tính failure; để pending hoặc loại khỏi denominator của metric D7 matured. As-of 10/03 đã đủ 7 ngày **nếu** ingestion buffer/source complete thì có thể xác nhận activated hay nonactivated theo snapshot; không trộn dữ liệu của hai as-of.
20. **Bài 20:** P1 High 90%, Low 10%, tổng \(100/200=\boxed{50\%}\). P2 High 95%, Low 20%, tổng \(55/200=\boxed{27,5\%}\). Standardized P2 với 50/50 \(=0,5(95\%)+0,5(20\%)=\boxed{57,5\%}\). Total giảm vì High-fit giảm tỷ trọng mẫu số **50%→10%** dù mỗi nhóm tăng.
21. **Bài 21:** Jan channel weights Organic/Paid **0,36/0,64**, Feb **0,44/0,56**. Mix \((0,44-0,36)0,4+(0,56-0,64)0,23125=\boxed{0,0135=+1,35\text{ pp}}\). Within \(0,44(94/220-0,4)+0,56(0,3-74/320)=\boxed{0,0505=+5,05\text{ pp}}\). Tổng \(\boxed{+6,40\text{ pp}}\). Đây là decomposition **mô tả**, không causal.
22. **Bài 22:** Activation rate phải là `DIVIDE(SUM(activated),SUM(eligible))` trong cùng filter context. Share all activated lấy `SUM(activated selected channel) / CALCULATE(SUM(activated), REMOVEFILTERS(channel))`, **giữ month/region**; bỏ toàn bảng có thể biến denominator Jan 146 thành cả hai tháng 324. Nếu filter từ dimension riêng, điều chỉnh REMOVEFILTERS đúng bảng chiều và tuân thủ RLS.
23. **Bài 23:** Ví dụ kiểm **unique grain keys; activated≤eligible; cancelled+paid+pending=created; parent counts=sum children; month/channel filter golden cases; all-channel reference denominator; snapshot/7-day maturity; null-vs-zero; join fanout; Top N/clear selection**. Mutation test Jan: đổi ratio \(146/500=29,2\%\) thành mean bốn ô \(31,25\%\) phải bị golden assertion đánh **FAIL**.
24. **Bài 24:** Ví dụ: “Dashboard giả lập ghi nhận activation rate account-tháng tăng từ **29,2% (146/500)** tháng 1 lên **35,6% (178/500)** tháng 2, tăng **6,4 điểm phần trăm**. Created bookings tăng 310→350, còn cancellation rate as-of thay từ **53/310≈17,10%** sang **57/350≈16,29%**. Mẫu số activation là các account-tháng eligible đủ cửa sổ 7 ngày, còn mẫu số cancellation là unique bookings created, không được thay bằng số paid/cancelled sau filter. Khi chọn Organic tháng 1, activation rate là **72/180=40%**, khác với tỷ trọng trong tổng activated là **72/146≈49,32%**. Phân rã mô tả cho thấy **+1,35 pp** gắn với mix channel, **+5,05 pp** gắn với rates trong kênh; chưa có bằng chứng nhân quả. Trước công bố cần kiểm snapshot as-of, nguồn/maturity, unique IDs, join fanout và parent-child roll-up. Semantic layer phải tính **ratio of sums**, không average cell rates, và đưa numerator/denominator vào tooltip. Các số liệu trên chỉ là tình huống minh họa, không đại diện kết quả thực tế; cần phân tích sâu hoặc thử nghiệm nếu muốn kết luận nguyên nhân.”

## 24. Kết luận

**Kiểm tra tổng hợp đúng cấp và bảo toàn mẫu số khi lọc** không đơn thuần là viết một hàm chia. Một dashboard đáng tin cần có **định nghĩa grain của từng fact, mẫu số/quần thể hợp lệ của từng KPI, thời điểm và cohort rõ ràng, quy tắc filter context, mô hình join không nhân dòng, phép roll-up phù hợp loại đại lượng và nguồn snapshot có thể đối soát**. Tỷ lệ thông thường phải được tính bằng **tổng numerator trên tổng denominator**, không lấy trung bình phần trăm của các nhóm có quy mô khác nhau.

Trong tám ô dữ liệu DATA_ANALYTICS giả lập, tháng 1 có **146 activated trên 500 eligible =29,2%**, tháng 2 có **178/500=35,6%**, toàn kỳ là **324/1000=32,4% account-tháng**, không phải unique accounts hai tháng. Với Organic tháng 1, **72/180=40%** là rate trong kênh, còn **72/146≈49,32%** là tỷ trọng Organic trong tất cả activated. JOIN 6 accounts với 7 bookings có thể làm activation sai từ **50% thành 66,67%** nếu SUM cờ account trên 9 joined rows. Parent totals phải được đối soát từ các counts đúng grain; khi dimensions chồng lấn hoặc metric non-additive, cần phương pháp union/snapshot/quantile riêng.

Một quy trình đủ trách nhiệm còn phải kiểm **zero/NULL denominators, maturity, source freshness, funnel/outcome filters, Top N, cross-filter interactions, security, Simpson/mix effects và các test cố ý làm công thức sai**. Mọi thay đổi KPI phải được trình bày cùng **numerator, denominator, unit, as-of và định nghĩa rõ**, rồi mới đưa ra nhận xét về hành vi khách hàng. Tính đúng dashboard là nền tảng để biến dữ liệu thành **khuyến nghị kinh doanh có căn cứ**.
