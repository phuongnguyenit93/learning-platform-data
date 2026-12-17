# Xây dựng RFM từ recency, frequency và monetary value

> **Nguyên tắc:** RFM mô tả lịch sử giao dịch của khách hàng theo ba chiều: **Recency (R)** — lần mua gần nhất cách ngày tham chiếu bao lâu; **Frequency (F)** — số giao dịch hợp lệ trong một khoảng thời gian; **Monetary value (M)** — giá trị tiền tệ được ghi nhận theo một hợp đồng nhất quán. **RFM không tự là CLV, không tự dự đoán churn chắc chắn và không chứng minh can thiệp marketing gây ra tăng trưởng.**

Đây là bài thuộc chương **Giá trị khách hàng** của module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Xây dựng RFM là một ứng dụng của tư duy đó: bắt đầu từ **câu hỏi và định nghĩa dữ liệu**, rồi mới tính chỉ số và đưa ra đề xuất.

**Mục tiêu học tập:**

1. Chốt được đơn vị customer, snapshot `as_of`, lookback window, booking hợp lệ, thời gian nghiệp vụ và monetary policy.
2. Tính R, F, M trên dữ liệu có **retry, booking bị hủy và hoàn tiền một phần**.
3. Đối soát bộ dữ liệu giả định **22 raw receipts → 21 booking IDs → 20 booking hoàn tất duy nhất**, có **9 buyers/10 eligible customers** và **8.750 nghìn VND chi tiêu thuần**.
4. Chuyển ba chỉ số về **R/F/M scores**, xử lý ngưỡng, ties và lập phân khúc theo thứ tự ưu tiên.
5. Phân biệt RFM score với doanh thu nền tảng, lợi nhuận và Customer Lifetime Value (CLV).
6. Tái tạo phép tính bằng Python/pandas, R, SQL; làm bài tập và diễn giải đúng giới hạn.

**Tất cả khách hàng, booking, tiền và thời điểm trong bài đều là dữ liệu giả định phục vụ học tập**, không đại diện cho dữ liệu sản phẩm thực tế. Trong ví dụ, tất cả giá trị tiền đều theo **nghìn đồng Việt Nam (nghìn VND)**, trừ nơi ghi khác.

## 1. Vì sao cần tách ba chiều thay vì chỉ xếp theo số tiền?

Giả sử một nền tảng cho thuê muốn biết:

> “Ai vừa đặt chỗ gần đây? Ai đặt nhiều lần? Ai đã chi tiêu nhiều? Nhóm nào cần thêm hỗ trợ hoặc có thể phù hợp với một ưu đãi đặt chỗ tiếp theo?”

Một khách có **một booking rất lớn** nhưng đã không mua lại từ lâu. Người khác có **nhiều booking gần đây**, mỗi booking giá trị vừa phải. Người thứ ba **mới mua lần đầu hôm qua**. Nếu chỉ dùng tổng chi tiêu, không thấy được những khác biệt này.

RFM giữ **ba chỉ số riêng**:

- **R — Recency:** thời gian từ lần giao dịch hợp lệ gần nhất. **Số ngày thấp hơn nghĩa là gần đây hơn**.
- **F — Frequency:** số giao dịch hợp lệ riêng biệt trong cửa sổ quan sát. **Số cao hơn nghĩa là nhiều lần giao dịch hơn**.
- **M — Monetary:** tổng giá trị tiền tệ theo policy, ví dụ tiền khách chi **sau khoản hoàn**. **Số cao hơn nghĩa là chi tiêu quan sát cao hơn**, không nhất thiết lợi nhuận cao hơn.

Điều này giúp mô tả hành vi, phân khúc và đặt giả thuyết. Nhưng **một khách ít quay lại có thể đã hoàn thành nhu cầu thuê nhà**, nên không tự gọi đó là churn hoặc khách không có giá trị.

### 1.1. RFM không đo đầy đủ giá trị kinh tế

Một marketplace có thể chỉ thu **phí dịch vụ** trên tiền thuê. Do vậy:

- **Giá trị booking** không phải **doanh thu nền tảng**.
- **Doanh thu nền tảng** không phải **lợi nhuận đóng góp**.
- **Monetary quan sát trong 105 ngày** không phải **dự báo CLV cả vòng đời**.

Các khái niệm phải đặt tên chính xác để người ra quyết định không lấy GMV hay chi tiêu khách hàng làm lợi nhuận.

## 2. Metric contract: chọn một snapshot và một cửa sổ trước khi tính

**Thời điểm tham chiếu:**

\[
t_{\mathrm{asof}}
=\text{15/12/2026 00:00 (Asia/Ho\_Chi\_Minh)}.
\]

**Khoảng thời gian giao dịch:**

\[
W=[\text{01/09/2026 00:00},\ \text{15/12/2026 00:00}),
\]

theo giờ Việt Nam, dài **105 ngày**. Dấu ngoặc phải mở nghĩa là booking ở đúng thời điểm **15/12 00:00** không thuộc kỳ.

| Thành phần | Quy ước minh họa | Vì sao |
|---|---|---|
| **Population** | 10 `customer_id` đủ điều kiện theo dõi đủ kỳ | Giữ cả khách chưa mua |
| **Giao dịch** | `booking_id` đã `completed`, riêng biệt, backend xác nhận | Không tính retry hoặc booking bị hủy |
| **Ngày giao dịch** | `booked_at` theo thời điểm hiệu lực nghiệp vụ | Không phải `received_at` hoặc giờ refund |
| **R** | Ngày local as-of trừ ngày local booking hợp lệ cuối | Số ngày nguyên, R thấp tốt hơn về độ gần |
| **F** | Số `booking_id` completed duy nhất trong `W` | Đơn vị booking, không phải session |
| **M** | Tổng `gross_amount − refund_amount` cho booking hợp lệ | Nghìn VND theo trạng thái tài chính as-of |
| **Chưa mua trong kỳ** | `F=0`, `M=0`, `R=NA` khi nguồn đầy đủ | Không giả tạo last purchase |
| **Tái lập** | Lưu as-of, timezone, currency, refund/status policy | Tránh dùng dữ liệu tương lai |

Gọi `\mathcal B_u(W)` là tập booking completed logic trong cửa sổ của customer `u`:

\[
\boxed{F_u=\left|\mathcal B_u(W)\right|}
\]

\[
\boxed{
M_u=\sum_{b\in\mathcal B_u(W)}
(\mathrm{gross}_b-\mathrm{refund}_b)
}
\]

và với `F_u>0`:

\[
\boxed{
R_u=\operatorname{localdate}(t_{\mathrm{asof}})
-\max_{b\in\mathcal B_u(W)}
\operatorname{localdate}(t_b).
}
\]

Phép trừ hai `localdate` tính **số ngày lịch**. Nếu định nghĩa thay bằng số giờ kể từ booking rồi chia 24, kết quả có thể khác ở gần nửa đêm. Phải chọn trước và áp thống nhất.

### 2.1. Vì sao snapshot khác ngày chạy ETL?

Ngày 16/12, R của một customer không có booking mới sẽ tự tăng **một ngày**. Nếu sau snapshot có thêm refund, M lịch sử cũng thay đổi khi dùng ledger hiện tại. Để reproducible, lưu:

```text
as_of_timestamp
business_timezone
window_start
window_end_exclusive
eligible_population_version
identity_resolution_version
booking_status_as_of
refund_ledger_as_of
currency_and_fx_policy
scoring_threshold_version
```

Nếu muốn kiểm tra bản báo cáo “hệ thống đã biết gì vào 15/12”, phải xét cả **event time** và **data availability/received time**; backfill sau cutoff có thể làm bản restated khác snapshot ban đầu.

## 3. Đơn vị dữ liệu: receipt, booking và customer

Một booking thành công có thể tạo nhiều sự kiện: click, backend confirmation, retry khi timeout, receipt từ webhook. Nếu đếm mọi dòng `event_name=booking_confirmed` thì F có thể bị tăng giả.

| Grain | Một dòng mô tả | Khóa / mục đích |
|---|---|---|
| **Raw receipt** | Một thông điệp được tiếp nhận | `receipt_id`, kiểm toán retry |
| **Canonical booking** | Một booking nghiệp vụ | `booking_id`, trạng thái và net amount as-of |
| **Customer RFM** | Một khách trong snapshot | `customer_id`, R, F, M, scores |

**Cần chốt customer identity:** khách đặt qua guest account có thể đăng ký sau, một người dùng nhiều thiết bị, một tài khoản có nhiều người trả tiền. RFM theo **payer**, **account** hay **household** là những bài toán khác nhau, không tùy tiện gộp người hoặc giao dịch.

### 3.1. Cửa sổ và giá trị không thể thay đổi ngầm

- `F=3` có nghĩa **3 booking hợp lệ**, không phải 3 lần mở ứng dụng.
- `M/F` có thể đo trung bình tiền/booking, **không phải F**.
- Một booking nhiều đêm vẫn `F=1` nếu contract đếm booking IDs.
- Không đổi chính sách hủy/hoàn tiền giữa hai kỳ rồi so RFM như cùng một metric.

## 4. Bộ dữ liệu minh họa: 22 lần tiếp nhận

Cột `gross` là **giá trị booking trước hoàn** (nghìn VND); `refund` là số hoàn được biết tại as-of. Chỉ ghi `net=gross−refund` vào M nếu booking **completed** và đã **dedup**.

| Receipt | Booking | Customer | Ngày 2026 | Trạng thái | Gross | Refund | Net hợp lệ |
|---|---|---|---|---|---:|---:|---:|
| r01 | b01 | u01 | 10/10 | completed | 400 | 0 | 400 |
| r02 | b02 | u01 | 20/11 | completed | 600 | 0 | 600 |
| r03 | b03 | u01 | 12/12 | completed | 500 | 0 | 500 |
| r04 | b04 | u02 | 14/12 | completed | 200 | 0 | 200 |
| r05 | b05 | u03 | 05/09 | completed | 150 | 0 | 150 |
| r06 | b06 | u03 | 05/10 | completed | 200 | 0 | 200 |
| r07 | b07 | u03 | 05/11 | completed | 250 | 0 | 250 |
| r08 | b08 | u03 | 05/12 | completed | 300 | 0 | 300 |
| r09 | b09 | u04 | 20/09 | completed | 1.000 | 0 | 1.000 |
| r10 | b10 | u04 | 20/10 | completed | 1.500 | 0 | 1.500 |
| r11 | b11 | u05 | 01/12 | completed | 100 | 0 | 100 |
| r12 | b12 | u06 | 01/09 | completed | 800 | 0 | 800 |
| r13 | b13 | u07 | 01/10 | completed | 300 | 0 | 300 |
| r14 | b14 | u07 | 01/11 | completed | 300 | 0 | 300 |
| **r15** | **b15** | **u07** | **13/12** | completed | **500** | **100** | **400** |
| r16 | b16 | u08 | 30/11 | completed | 700 | 0 | 700 |
| r17 | b17 | u08 | 10/12 | completed | 300 | 0 | 300 |
| r18 | b18 | u09 | 15/09 | completed | 250 | 0 | 250 |
| r19 | b19 | u09 | 15/10 | completed | 250 | 0 | 250 |
| r20 | b20 | u09 | 15/11 | completed | 250 | 0 | 250 |
| **r21** | **b21** | **u10** | **09/12** | **cancelled** | **600** | 0 | **Không ghi nhận** |
| **r22** | **b15** | **u07** | **13/12** | **completed (retry)** | **500** | **100** | **Không cộng lần hai** |

**Hai bất thường thiết kế có chủ đích:**

- `r15` và `r22` là **hai receipt cùng `booking_id=b15` và payload nghiệp vụ giống nhau**. Chỉ một booking logic. Nếu payload cùng ID khác tiền/trạng thái, phải xử lý **conflict hoặc version/correction**, không tùy tiện giữ bản đầu.
- `r21` là booking **cancelled** có giá trị đề nghị 600, nhưng **không phải giao dịch completed**; không tính vào F/M của u10.

### 4.1. Đối soát từ raw tới canonical

```text
22 raw receipts
  − 1 receipt trùng booking_id=b15
= 21 booking IDs duy nhất
  − 1 cancelled booking b21
= 20 completed booking IDs
= 9 người mua trong 10 eligible customers
```

Đối soát tiền:

\[
\begin{aligned}
\text{Gross completed sau dedup}&=8.850,\\
\text{Refund completed sau dedup}&=100,\\
\text{Net monetary}&=8.850-100\\
&=\boxed{8.750\text{ nghìn VND}}.
\end{aligned}
\]

Tức **8.750.000 VND**, là **tiền giao dịch thuần của khách** theo policy, **không** tự là doanh thu nền tảng.

Nếu cộng `gross-refund` từ tất cả **22 receipts**:

\[
8.750+\underbrace{600}_{\text{cancelled}}
+\underbrace{400}_{\text{duplicate b15}}
=\boxed{9.750\text{ nghìn VND}},
\]

sai **1.000 nghìn VND**. Nếu chỉ lọc `completed` nhưng **chưa dedup**, vẫn sai thành **9.150** vì receipt b15 trùng làm tăng 400.

### 4.2. Hoàn tiền một phần không tự xóa booking khỏi F

Booking `b15` có `gross=500`, `refund=100` nên đóng góp **M=400**. Theo contract nó vẫn completed và được tính **1 booking** trong F. Nếu có full refund hoặc chargeback, doanh nghiệp phải chốt trước liệu frequency còn tính booking đó không; không đổi quy tắc giữa kỳ rồi giữ cùng tên metric.

## 5. Recency: thời gian từ booking gần nhất

Với mỗi người đã completed ít nhất một booking:

\[
R_u=\mathrm{localdate}(15/12)
-\mathrm{localdate}(\text{booking completed cuối cùng}).
\]

Ví dụ:

| Customer | Booking cuối | Recency |
|---|---|---:|
| u02 | 14/12 | **1 ngày** |
| u07 | 13/12 | **2 ngày** |
| u01 | 12/12 | **3 ngày** |
| u08 | 10/12 | **5 ngày** |
| u03 | 05/12 | **10 ngày** |
| u05 | 01/12 | **14 ngày** |
| u09 | 15/11 | **30 ngày** |
| u04 | 20/10 | **56 ngày** |
| u06 | 01/09 | **105 ngày** |

**R thấp nghĩa là gần đây**, không nghĩa là Monetary cao. Một khách booking lớn 56 ngày trước vẫn có R cao dù M cao.

### 5.1. Người chưa mua có R bằng bao nhiêu?

`u10` có booking `cancelled`, không có booking completed trong kỳ:

\[
\boxed{F_{u10}=0,\quad M_{u10}=0,\quad R_{u10}=\mathrm{NA}.}
\]

**Không dùng R=0** vì điều đó làm người chưa mua trông như mua hôm nay. **Không tự điền R=9999** vì tạo khoảng thời gian giả. Hãy để R null/NA và lập phân khúc riêng.

Trong production, **chưa mua trong 105 ngày** không nhất thiết đồng nghĩa **chưa từng mua**. Muốn gọi người này là never-purchased cần bằng chứng từ **toàn bộ lịch sử hoặc first-purchase ledger**. Dữ liệu minh họa giả định u10 chưa từng có completed booking.

### 5.2. RFM không tự chứng minh churn

Khách thuê căn hộ dài hạn không đặt lần hai ngay có thể đã hoàn tất nhu cầu. R=105 ngày không đủ kết luận họ rời bỏ. Muốn nghiên cứu churn, cần **định nghĩa biến cố, thời gian theo dõi và dữ liệu outcome** thích hợp.

## 6. Frequency: số booking hợp lệ duy nhất trong cửa sổ

\[
F_u=\operatorname{COUNT\,DISTINCT}
(\text{completed booking IDs của customer }u\text{ trong }W).
\]

- `u03`: b05, b06, b07, b08 ⇒ **F=4**.
- `u01`: b01, b02, b03 ⇒ **F=3**.
- `u07`: b13, b14, b15 ⇒ **F=3**, **không phải 4** vì retry b15.
- `u04`: b09, b10 ⇒ **F=2**.
- `u10`: không có completed booking ⇒ **F=0**.

**Không thay F bằng session count, page views hoặc số đêm thuê**. Nếu muốn đo nights, hãy tạo thêm cột `nights_booked`; đó là một chỉ số khác.

Frequency có tính thời gian: khách mới có 5 ngày exposure và khách cũ có 105 ngày **không có cùng cơ hội tích lũy booking**. Bộ ví dụ giả định cả 10 eligible customers đều được theo dõi đầy đủ trong kỳ, để tập trung vào phép tính RFM.

## 7. Monetary: giá trị giao dịch thuần theo hợp đồng

Trong bài:

\[
M_u=\sum_{\text{completed bookings duy nhất}}
(\mathrm{gross}-\mathrm{refund}).
\]

Ví dụ:

\[
M_{u07}=300+300+(500-100)
=\boxed{1.000\text{ nghìn VND}},
\]

\[
M_{u04}=1.000+1.500=\boxed{2.500},
\qquad M_{u02}=200,\quad M_{u10}=0.
\]

### 7.1. Monetary là đại lượng nào?

| Monetary định nghĩa | Hữu ích để hiểu | Không nên gọi là |
|---|---|---|
| Giá trị booking/GMV | Quy mô giao dịch | Platform profit |
| **Net customer spend** | Tiền khách chi sau refunds | Platform revenue nếu chỉ hưởng commission |
| Phí dịch vụ nền tảng | Platform fee revenue | Tổng tiền khách chi |
| Contribution margin | Đóng góp sau biến phí phù hợp | Tiền thuê khách đã trả |
| Predicted CLV | Dự báo giá trị kinh tế tương lai | M quan sát trong RFM |

Đối với thị trường có nhiều ngoại tệ, phải chọn FX rate, thời điểm quy đổi và đơn vị trước khi cộng. Voucher, refund sau kỳ, chargeback và thuế cũng cần chính sách riêng. **Không tự ép M âm thành 0** nếu hoàn tiền từ booking kỳ trước tạo số âm; hãy thiết kế accounting policy và scoring cho trường hợp đó.

## 8. Bảng RFM: một hàng trên mỗi eligible customer

| Customer | Booking cuối | **R (ngày)** | **F (booking)** | **M (nghìn VND)** | M/F |
|---|---|---:|---:|---:|---:|
| **u01** | 12/12 | **3** | **3** | **1.500** | 500 |
| **u02** | 14/12 | **1** | **1** | **200** | 200 |
| **u03** | 05/12 | **10** | **4** | **900** | 225 |
| **u04** | 20/10 | **56** | **2** | **2.500** | 1.250 |
| **u05** | 01/12 | **14** | **1** | **100** | 100 |
| **u06** | 01/09 | **105** | **1** | **800** | 800 |
| **u07** | 13/12 | **2** | **3** | **1.000** | 333,33 |
| **u08** | 10/12 | **5** | **2** | **1.000** | 500 |
| **u09** | 15/11 | **30** | **3** | **750** | 250 |
| **u10** | — | **NA** | **0** | **0** | **NA** |
| **Tổng** | — | **Không cộng R** | **20** | **8.750** | **8.750/20=437,5** |

**Không cộng R giữa customers.** R là thời gian của một người; `SUM(R)` không có nghĩa kinh doanh rõ. Và M/F của u10 là **0/0**, phải để **NA**, không điền 0.

### 8.1. Mẫu số khác nhau, câu hỏi khác nhau

- Trên **10 eligible customers**: `20/10=2` booking/customer, `8.750/10=875` nghìn VND/customer.
- Trên **9 buyers**: `20/9\approx2{,}22` booking/buyer, `8.750/9\approx972{,}22` nghìn VND/buyer.
- Trên **20 completed bookings**: `8.750/20=437{,}5` nghìn VND/booking.

Không ghi chung “average customer value” mà bỏ **đơn vị và mẫu số**. Khi chọn chỉ người có giao dịch, ta đang loại u10 khỏi denominator, khác với metrics trên toàn bộ eligible customers.

## 9. Chuẩn hóa thành ba score trước khi phân khúc

R tính bằng **ngày**, F bằng **số booking**, M bằng **nghìn VND**. Cộng `R+F+M` trực tiếp không có ý nghĩa vì các đơn vị khác nhau. Một cách đơn giản là dùng mỗi chiều một score **1, 2 hoặc 3**, với **3 biểu thị mức cao theo chiều có ý nghĩa phân khúc**.

**Quy tắc đảo chiều quan trọng:** R gốc **nhỏ** là giao dịch gần, nên **R score cao** khi R nhỏ. Với F và M, giá trị gốc cao thường nhận score cao hơn trong bộ ví dụ. Những ngưỡng sau là **minh họa**, không phải chuẩn ngành thuê nhà.

| Score | **R score** theo ngày | **F score** theo booking | **M score** theo nghìn VND |
|---:|---|---|---|
| **3** | `R\le3` | `F\ge3` | `M\ge1.000` |
| **2** | `4\le R\le14` | `F=2` | `500\le M<1.000` |
| **1** | `R\ge15` | `F=1` | `0<M<500` |
| **Chưa mua** | `R=NA` | `F=0` | `M=0`; **không gán buyer scores** |

Các ranh giới rõ ràng và không chồng lấn: R đúng **3 ngày** → điểm 3, R đúng **14 ngày** → điểm 2; M đúng **1.000** → điểm 3, M đúng **500** → điểm 2. Nếu dữ liệu có Monetary âm hoặc khách F>0 nhưng M=0 do hoàn toàn bộ, phải định nghĩa policy riêng trước khi chấm.

### 9.1. RFM code là chuỗi ba thành phần

Sau khi tính điểm, tạo `RFM\_code` bằng cách nối ký tự **R score, F score, M score** theo thứ tự. Ví dụ:

```text
R_score = 3
F_score = 1
M_score = 1
RFM_code = "311"
```

**Không coi "311" là một lượng tiền hoặc một số đo liên tục**. Giá trị code được dùng như nhãn tổ hợp ba chiều. Không sắp xếp người dùng theo giá trị số học 311, 232, 123 rồi khẳng định đó là thứ tự CLV.

## 10. Bảng điểm RFM đã kiểm tra

| Customer | R | F | M | R score | F score | M score | **RFM code** |
|---|---:|---:|---:|---:|---:|---:|---|
| **u01** | 3 | 3 | 1.500 | **3** | **3** | **3** | **333** |
| **u02** | 1 | 1 | 200 | **3** | **1** | **1** | **311** |
| **u03** | 10 | 4 | 900 | **2** | **3** | **2** | **232** |
| **u04** | 56 | 2 | 2.500 | **1** | **2** | **3** | **123** |
| **u05** | 14 | 1 | 100 | **2** | **1** | **1** | **211** |
| **u06** | 105 | 1 | 800 | **1** | **1** | **2** | **112** |
| **u07** | 2 | 3 | 1.000 | **3** | **3** | **3** | **333** |
| **u08** | 5 | 2 | 1.000 | **2** | **2** | **3** | **223** |
| **u09** | 30 | 3 | 750 | **1** | **3** | **2** | **132** |
| **u10** | NA | 0 | 0 | — | — | — | **Chưa mua** |

**Bài học từ các cặp khách:**

- `u01` và `u07` đều **333** nhưng M lần lượt **1.500** và **1.000**; điểm chỉ giữ **bucket**, không giữ giá trị tuyệt đối.
- `u03` có F=4 cao nhất nhưng M=900, thành **232**, còn u08 có F=2, M=1.000 thành **223**.
- `u04` có M=2.500 lớn nhất, nhưng booking cuối cách as-of **56 ngày**, thành **123**.
- `u02` mới đặt **một ngày trước** nhưng có một booking, thành **311**. Không gọi khách này là “trung thành nhiều năm” từ điểm recency.

### 10.1. Tổng ba score chỉ là một giả định trọng số

Nếu tạo score cộng `R_s+F_s+M_s`, thì:

- `u03`: `2+3+2=7`.
- `u08`: `2+2+3=7`.

Cùng **7 điểm** nhưng u03 có **4 booking tổng 900**, u08 có **2 booking tổng 1.000**. Bậc điểm 1→2→3 là **ordinal buckets**, không chứng minh mức tăng từ 1 lên 2 về kinh tế bằng từ 2 lên 3; gán trọng số bằng nhau cũng chưa được validation. Giữ **R/F/M nguyên thủy** và **RFM code** bên cạnh mọi composite.

## 11. Xây phân khúc theo thứ tự ưu tiên

Một hệ thống CRM có thể muốn một nhãn mô tả **duy nhất cho mỗi khách**. Có thể áp các quy tắc **theo thứ tự**, dừng ở quy tắc đầu tiên khớp.

| Ưu tiên | Điều kiện trên scores | Segment mô tả | Khách |
|---:|---|---|---|
| 1 | `R=3,F=3,M=3` | **Gần đây, mua lặp và chi tiêu cao** | u01, u07 |
| 2 | `R\ge2,F\ge2`, chưa vào nhóm 1 | **Mua lặp còn hiện diện** | u03, u08 |
| 3 | `R\ge2,F=1` | **Gần đây, mới một booking** | u02, u05 |
| 4 | `R=1` và (`M=3` hoặc `F=3`) | **Lâu chưa mua, lịch sử đáng chú ý** | u04, u09 |
| 5 | `R=1`, chưa vào nhóm 4 | **Lâu chưa mua, ít lịch sử lặp** | u06 |
| 6 | Không có completed booking | **Chưa mua** | u10 |

Đối soát số khách theo nhóm:

\[
2+2+2+2+1+1=\boxed{10}.
\]

Mỗi khách được xếp **đúng một nhóm**, không cộng lặp. Tên nhóm chỉ nói về **hành vi đã quan sát**. Không suy “lâu chưa mua = chắc chắn bỏ ứng dụng” hoặc “M cao = chắc chắn tạo margin lớn”.

### 11.1. Quy tắc phân khúc dùng để đặt giả thuyết, không tự là hành động

- **Gần đây, mua lặp và chi tiêu cao:** tập trung giữ trải nghiệm tốt và phù hợp; không tự động giảm giá.
- **Mua lặp còn hiện diện:** tìm hiểu nhu cầu booking kế tiếp, đề xuất listing hay bộ lọc phù hợp.
- **Gần đây, mới một booking:** kiểm tra trải nghiệm sau booking đầu và chu kỳ cần mua lại thực tế.
- **Lâu chưa mua, lịch sử đáng chú ý:** xem người đó đã hoàn tất nhu cầu thuê hay cần gợi ý mới, tránh gọi là churn.
- **Lâu chưa mua, ít lịch sử lặp:** điều tra mức phù hợp sản phẩm, không áp nhãn tiêu cực.
- **Chưa mua:** đo activation và first-booking, **không** đánh đồng với win-back khách từng mua.

Một chiến dịch gửi ưu đãi chỉ nên triển khai sau khi xem **đồng thuận liên lạc, thời điểm phù hợp, chi phí và lợi ích tăng thêm**.

## 12. Chia theo phân vị: vì sao quintiles dễ có vấn đề?

Trong những quần thể lớn, một cách phổ biến là chấm `R_s,F_s,M_s\in\{1,2,3,4,5\}` theo quintiles:

- R nhỏ nhất nhận **5**; R lớn nhất nhận **1**.
- F và M cao nhất nhận **5**; thấp nhất nhận **1**.

Nhưng **quintiles không luôn tạo được năm mức phân biệt**. Trong bộ 9 buyers, F chỉ có bốn giá trị: **1, 2, 3, 4**; rất nhiều customers có F=1 hoặc F=3.

Nếu dùng một lệnh như `pandas.qcut`, có thể gặp **bin edges trùng** hoặc phải `duplicates="drop"` tạo ít bucket hơn. Nếu ép `rank(method="first")` để chia người cùng F vào hai score khác nhau chỉ do thứ tự hàng, kết quả không công bằng và không ổn định.

**Các hướng xử lý:**

1. Dùng **business cutoffs cố định** theo chu kỳ booking, như bài này.
2. Nếu dùng quantiles, chốt rõ **tie policy** (người cùng giá trị nhận cùng score) và có thể chấp nhận ít nhóm.
3. Kiểm tra kích thước từng bucket, độ ổn định theo cohort/thời gian.
4. Lưu **ngưỡng và scoring_version**. Không dùng quantiles tính lại mỗi ngày rồi so điểm 5 của hôm nay với điểm 5 tuần trước như cùng một ngưỡng tuyệt đối.

### 12.1. Cẩn trọng khi so thị trường

F=3 có thể là nhóm mua nhiều ở thị trường thuê dài hạn nhưng thấp ở thị trường du lịch ngắn ngày. Chấm quantile **riêng từng thị trường** giúp phân loại tương đối trong thị trường, nhưng score không còn so sánh được trực tiếp về số booking/tiền giữa thị trường. Nếu cần so chung, giữ các chỉ số raw và cutoffs chung hoặc báo rõ phân tầng.

### 12.2. Tránh target leakage

Nếu dùng RFM để **dự báo** booking trong 30 ngày tới, chỉ sử dụng giao dịch và các ngưỡng **đã biết tại thời điểm dự báo**. Không học quantile hoặc lấy refunds/sự kiện từ **tương lai** để tính đặc trưng quá khứ.

## 13. RFM khác với Customer Lifetime Value

RFM là **mô tả lịch sử giao dịch**, còn CLV là **giá trị khách hàng kỳ vọng trong một chân trời/vòng đời**, thường dựa trên mô hình tương lai.

| RFM | CLV và phân tích giá trị tương lai |
|---|---|
| Đếm booking, tiền và recency đã quan sát | Dự báo purchases/retention, margin và chi phí |
| Monetary có thể là **net customer spend** | CLV thường có đơn vị **lợi nhuận/giá trị kinh tế kỳ vọng** |
| Không đòi mô hình thống kê để tổng hợp | Cần fit, validation, uncertainty/calibration |
| Score ordinal, phụ thuộc cutoffs | Ước lượng theo currency và horizon rõ |
| Tốt cho mô tả và segmentation | Có thể phục vụ budget allocation nếu đủ tin cậy |

**Không kết luận u04 có CLV tương lai cao nhất chỉ vì M=2.500**. Có thể u04 đã thuê xong kỳ dài, trong khi u07 có nhu cầu quay lại gần đây. Cũng có thể booking đắt mang margin thấp vì nhiều refund và phí hỗ trợ.

### 13.1. Những đặc điểm RFM bỏ sót

- Thời gian làm khách và **exposure** trong lookback.
- Chu kỳ nhu cầu: công tác, du lịch, tìm nhà ở dài hạn.
- Số đêm thuê, giá trị margin hoặc nhu cầu của chủ nhà.
- Cancellations, refunds, complaints, chi phí chăm sóc.
- Booking thành công có thể làm người dùng **ít cần đặt tiếp**.
- Sự khác biệt acquisition, thị trường, thiết bị, seasonality và inventory.

RFM là một **lớp phân khúc**, không tự là định nghĩa đầy đủ của “giá trị khách hàng”.

## 14. Cửa sổ, cohort và thay đổi theo thời gian

### 14.1. 105 ngày khác “cả đời”

RFM chính chỉ tính booking **từ 01/09 tới trước 15/12**. Nếu một khách từng completed booking tháng 6 nhưng không booking trong 105 ngày này, `F=0,M=0,R=NA` trong **window-based RFM** — tuy nhiên đó **không phải never purchased**. Phải có lịch sử dài hơn/first-purchase ledger để phân biệt.

### 14.2. Người mới có ít cơ hội tích lũy F/M

**Kịch bản độc lập:** Khách X mới đủ điều kiện ngày 10/12 có 5 ngày cơ hội mua, khách Y từ tháng 9 có 105 ngày. Nếu cả hai F=1, không thể kết luận X trung thành ít hơn.

Có thể:
- Chỉ phân tích cohort **đủ 105 ngày** nếu mục tiêu cố định window.
- Phân tầng theo **tuổi khách** hoặc cohort signup/activation.
- Tính trên **cùng số ngày từ first eligibility**.
- Nếu cần dùng rate `bookings/eligible_day`, gọi đó là rate mới, không còn F gốc.

### 14.3. Điểm thay đổi khi đồng hồ chạy, dù không mua thêm

Giả sử u01 không mua ngày 15/12. Chuyển as-of từ 15/12 sang 16/12, R từ **3 lên 4**, R_score từ **3 xuống 2** theo policy, mặc dù không xảy ra event xấu mới. Cần dashboard có **scoring cadence**, theo dõi raw R, tránh coi mọi lần vượt ngưỡng là biến cố lớn.

### 14.4. Monetary có thể bị sửa sau khi ghi nhận

Nếu một refund mới xảy ra sau as-of và người phân tích mở current ledger, M snapshot cũ thay đổi. Muốn tái lập chính xác, dùng **financial state as-of**, hoặc tạo báo cáo **restated** có version, chứ không lặng lẽ thay nội dung mà giữ nguyên nhãn ngày.

## 15. Python: dựng raw receipts, dedup và lọc giao dịch hợp lệ

Ví dụ dùng **Python 3, pandas và NumPy**. Dữ liệu tự chứa; không tải file/API. `gross` và `refund` đều tính bằng **nghìn VND**. Các dòng 1–20 đã completed, dòng 21 cancelled, dòng 22 là bản gửi lại của b15.

```python
import pandas as pd
import numpy as np

rows = [
    # booking, customer, date, status, gross, refund
    ("b01","u01","2026-10-10","completed",400,0),
    ("b02","u01","2026-11-20","completed",600,0),
    ("b03","u01","2026-12-12","completed",500,0),
    ("b04","u02","2026-12-14","completed",200,0),
    ("b05","u03","2026-09-05","completed",150,0),
    ("b06","u03","2026-10-05","completed",200,0),
    ("b07","u03","2026-11-05","completed",250,0),
    ("b08","u03","2026-12-05","completed",300,0),
    ("b09","u04","2026-09-20","completed",1000,0),
    ("b10","u04","2026-10-20","completed",1500,0),
    ("b11","u05","2026-12-01","completed",100,0),
    ("b12","u06","2026-09-01","completed",800,0),
    ("b13","u07","2026-10-01","completed",300,0),
    ("b14","u07","2026-11-01","completed",300,0),
    ("b15","u07","2026-12-13","completed",500,100),
    ("b16","u08","2026-11-30","completed",700,0),
    ("b17","u08","2026-12-10","completed",300,0),
    ("b18","u09","2026-09-15","completed",250,0),
    ("b19","u09","2026-10-15","completed",250,0),
    ("b20","u09","2026-11-15","completed",250,0),
    ("b21","u10","2026-12-09","cancelled",600,0),
    ("b15","u07","2026-12-13","completed",500,100),
]
raw = pd.DataFrame(rows, columns=[
    "booking_id","customer_id","booked_date",
    "status","gross","refund"
])
raw.insert(
    0, "receipt_id",
    [f"r{i:02d}" for i in range(1, len(raw)+1)]
)

assert len(raw) == 22
assert raw["receipt_id"].is_unique
assert raw["booking_id"].nunique() == 21

# Cùng ID nhưng payload khác = conflict/correction, phải xử lý riêng.
payload_cols = [
    "customer_id","booked_date","status","gross","refund"
]
max_distinct = (
    raw.groupby("booking_id")[payload_cols]
       .nunique(dropna=False).max(axis=1)
)
assert (max_distinct == 1).all()

canonical = (
    raw.sort_values("receipt_id")
       .drop_duplicates("booking_id", keep="first")
       .copy()
)
completed = canonical.loc[
    canonical["status"] == "completed"
].copy()
completed["net"] = completed["gross"] - completed["refund"]

assert len(canonical) == 21
assert len(completed) == 20
assert completed["booking_id"].is_unique
assert completed["gross"].sum() == 8850
assert completed["refund"].sum() == 100
assert completed["net"].sum() == 8750

naive_net = (raw["gross"] - raw["refund"]).sum()
completed_not_deduped = raw.loc[
    raw["status"] == "completed"
]
wrong_net = (
    completed_not_deduped["gross"]
    - completed_not_deduped["refund"]
).sum()

assert naive_net == 9750
assert wrong_net == 9150
print("Raw:", len(raw), "Canonical:", len(canonical))
print("Valid bookings:", len(completed))
print("Net spend (thousand VND):", completed["net"].sum())
```

**Đối soát:** **22 raw → 21 canonical → 20 completed**. Cộng naïve được **9.750**, lọc completed nhưng chưa dedup được **9.150**, đầy đủ status/dedup/refund cho **8.750**.

**Giới hạn:** Quy tắc giữ receipt đầu tiên chỉ hợp lý vì retry **trùng payload**. Trong hệ thống có nhiều trạng thái/hàng refund cập nhật, cần dựng **ledger state as-of**, không lờ bản correction.

## 16. Python: tổng hợp RFM trên eligible customer spine

Mã tiếp tục dùng `completed`. Mỗi ngày booking trong ví dụ được hiểu ở **00:00 giờ Việt Nam**; với timestamp có giờ/phút, nếu R là ngày lịch, phải chuyển sang local date trước khi lấy hiệu.

```python
tz = "Asia/Ho_Chi_Minh"
as_of = pd.Timestamp("2026-12-15", tz=tz)
start = pd.Timestamp("2026-09-01", tz=tz)

completed["booked_at"] = (
    pd.to_datetime(completed["booked_date"])
      .dt.tz_localize(tz)
)
completed = completed.loc[
    (completed["booked_at"] >= start)
    & (completed["booked_at"] < as_of)
].copy()
assert len(completed) == 20

by_buyer = completed.groupby(
    "customer_id", as_index=False
).agg(
    last_purchase=("booked_at","max"),
    frequency=("booking_id","nunique"),
    monetary=("net","sum"),
)

eligible = pd.DataFrame({
    "customer_id": [f"u{i:02d}" for i in range(1,11)]
})
rfm = eligible.merge(
    by_buyer, on="customer_id",
    how="left", validate="one_to_one"
)
rfm["frequency"] = rfm["frequency"].fillna(0).astype(int)
rfm["monetary"] = rfm["monetary"].fillna(0).astype(int)

# Các mốc đều ở nửa đêm địa phương trong ví dụ.
rfm["recency_days"] = (
    (as_of - rfm["last_purchase"])
    .dt.days.astype("Int64")
)

expected = {
    "u01":(3,3,1500), "u02":(1,1,200),
    "u03":(10,4,900), "u04":(56,2,2500),
    "u05":(14,1,100), "u06":(105,1,800),
    "u07":(2,3,1000), "u08":(5,2,1000),
    "u09":(30,3,750),
}
idx = rfm.set_index("customer_id")
for user_id, (r, f, m) in expected.items():
    row = idx.loc[user_id]
    assert int(row["recency_days"]) == r
    assert int(row["frequency"]) == f
    assert int(row["monetary"]) == m

assert len(rfm) == 10
assert rfm["frequency"].sum() == 20
assert rfm["monetary"].sum() == 8750
assert pd.isna(idx.loc["u10","recency_days"])
assert int(idx.loc["u10","frequency"]) == 0
assert int(idx.loc["u10","monetary"]) == 0
print(rfm.to_string(index=False))
```

**Tại sao LEFT JOIN?** Nếu chỉ lấy users từ completed bookings, `u10` biến mất. M/eligible sẽ bị hiểu nhầm thành `8.750/9` thay vì `8.750/10`. `R=NA` của u10 có ý nghĩa **không có booking trong cửa sổ**, không được tự lấp bằng 0.

## 17. Python: chấm điểm, code và segmentation

```python
buyers = rfm.loc[rfm["frequency"] > 0].copy()
buyers["recency_days"] = buyers["recency_days"].astype(int)

buyers["R_score"] = np.select(
    [buyers["recency_days"] <= 3, buyers["recency_days"] <= 14],
    [3, 2], default=1
)
buyers["F_score"] = np.select(
    [buyers["frequency"] >= 3, buyers["frequency"] == 2],
    [3, 2], default=1
)
buyers["M_score"] = np.select(
    [buyers["monetary"] >= 1000, buyers["monetary"] >= 500],
    [3, 2], default=1
)

buyers["RFM_code"] = (
    buyers["R_score"].astype(str)
    + buyers["F_score"].astype(str)
    + buyers["M_score"].astype(str)
)

expected_codes = {
    "u01":"333","u02":"311","u03":"232",
    "u04":"123","u05":"211","u06":"112",
    "u07":"333","u08":"223","u09":"132"
}
assert (
    buyers.set_index("customer_id")["RFM_code"].to_dict()
    == expected_codes
)

def choose_segment(row):
    r, f, m = (
        int(row["R_score"]),
        int(row["F_score"]),
        int(row["M_score"]),
    )
    if (r,f,m) == (3,3,3):
        return "Gần đây, mua lặp và chi tiêu cao"
    if r >= 2 and f >= 2:
        return "Mua lặp còn hiện diện"
    if r >= 2 and f == 1:
        return "Gần đây, mới một booking"
    if r == 1 and (m == 3 or f == 3):
        return "Lâu chưa mua, lịch sử đáng chú ý"
    return "Lâu chưa mua, ít lịch sử lặp"

buyers["segment"] = buyers.apply(
    choose_segment, axis=1
)
rfm = rfm.merge(
    buyers[[
        "customer_id","R_score","F_score","M_score",
        "RFM_code","segment"
    ]],
    on="customer_id", how="left", validate="one_to_one"
)
rfm["segment"] = rfm["segment"].fillna("Chưa mua")

counts = rfm["segment"].value_counts()
assert counts.sum() == 10
assert sorted(counts.tolist()) == [1,1,2,2,2,2]
assert rfm.loc[
    rfm["customer_id"] == "u10","RFM_code"
].isna().all()
print(rfm[[
    "customer_id","recency_days","frequency",
    "monetary","RFM_code","segment"
]].to_string(index=False))
```

**Điểm cần giữ nguyên:** Score được áp **chỉ cho buyers**; người không có completed booking vẫn có `F=0`, `M=0` và `RFM_code=NA`, không gán code giả `000` hay `300`.

## 18. Python: biểu đồ ba chiều với đơn vị rõ ràng

Một biểu đồ scatter có thể biểu diễn **R trên trục x**, **M trên trục y**, **F bằng kích thước điểm**. Không đặt u10 tại R=0 vì đó là ngày mua gần nhất **không tồn tại**, không phải mua hôm nay.

```python
import matplotlib.pyplot as plt

view = rfm.loc[rfm["frequency"] > 0].copy()

fig, ax = plt.subplots(figsize=(8, 5))
ax.scatter(
    view["recency_days"], view["monetary"],
    s=35 + 28 * view["frequency"], alpha=0.8
)
for _, row in view.iterrows():
    ax.annotate(
        row["customer_id"],
        (row["recency_days"], row["monetary"]),
        xytext=(4, 4), textcoords="offset points",
        fontsize=8
    )
ax.set_xlabel("Recency (ngày, nhỏ = gần đây)")
ax.set_ylabel("Monetary (nghìn VND thuần)")
ax.set_title("RFM: kích thước điểm biểu diễn F")
ax.grid(alpha=0.2)
plt.show()
```

Đối với dữ liệu lớn nên dùng density/hexbin hoặc phân vị, không ghi user IDs trên biểu đồ công khai. Đừng chỉ xem mean Monetary khi phân phối lệch; kèm median, percentiles, tỷ lệ khách F=0 và top concentration. Nếu dùng log scale để trình bày, ghi rõ đó là **thang hiển thị**, không thay dữ liệu Monetary gốc.

## 19. R: dựng lại RFM bằng base R

Đoạn code tự chứa **22 raw receipts** và dùng `Date` theo local date. Dữ liệu đúng với bảng ví dụ, không đọc file hay API. Cần kiểm tra số dòng/trường sau mỗi bước trước khi dùng cho cohort thực.

```r
raw <- data.frame(
  booking_id = c(sprintf("b%02d", 1:21), "b15"),
  customer_id = c(
    rep("u01", 3), "u02", rep("u03", 4),
    rep("u04", 2), "u05", "u06",
    rep("u07", 3), rep("u08", 2),
    rep("u09", 3), "u10", "u07"
  ),
  booked_date = as.Date(c(
    "2026-10-10","2026-11-20","2026-12-12",
    "2026-12-14",
    "2026-09-05","2026-10-05","2026-11-05","2026-12-05",
    "2026-09-20","2026-10-20",
    "2026-12-01","2026-09-01",
    "2026-10-01","2026-11-01","2026-12-13",
    "2026-11-30","2026-12-10",
    "2026-09-15","2026-10-15","2026-11-15",
    "2026-12-09","2026-12-13"
  )),
  status = c(rep("completed", 20), "cancelled", "completed"),
  gross = c(
    400,600,500,200,150,200,250,300,
    1000,1500,100,800,300,300,500,700,300,
    250,250,250,600,500
  ),
  stringsAsFactors = FALSE
)
raw$refund <- rep(0, nrow(raw))
raw$refund[c(15, 22)] <- 100
raw$receipt_id <- sprintf("r%02d", seq_len(nrow(raw)))

stopifnot(
  nrow(raw) == 22L,
  !anyDuplicated(raw$receipt_id),
  length(unique(raw$booking_id)) == 21L,
  raw$booking_id[15] == "b15",
  raw$booking_id[22] == "b15",
  raw$customer_id[15] == raw$customer_id[22],
  raw$booked_date[15] == raw$booked_date[22],
  raw$status[15] == raw$status[22],
  raw$gross[15] == raw$gross[22],
  raw$refund[15] == raw$refund[22]
)

canonical <- raw[!duplicated(raw$booking_id), ]
completed <- canonical[
  canonical$status == "completed" &
    canonical$booked_date >= as.Date("2026-09-01") &
    canonical$booked_date <  as.Date("2026-12-15"), ,
  drop = FALSE
]
completed$net <- completed$gross - completed$refund

stopifnot(
  nrow(canonical) == 21L,
  nrow(completed) == 20L,
  sum(completed$gross) == 8850,
  sum(completed$refund) == 100,
  sum(completed$net) == 8750
)

freq <- aggregate(
  booking_id ~ customer_id,
  data = completed, FUN = function(x) length(unique(x))
)
names(freq)[2] <- "frequency"

money <- aggregate(
  net ~ customer_id,
  data = completed, FUN = sum
)
names(money)[2] <- "monetary"

last <- aggregate(
  booked_date ~ customer_id,
  data = completed, FUN = max
)
names(last)[2] <- "last_purchase"

eligible <- data.frame(
  customer_id = sprintf("u%02d", 1:10)
)
rfm <- merge(eligible, freq, by="customer_id", all.x=TRUE)
rfm <- merge(rfm, money, by="customer_id", all.x=TRUE)
rfm <- merge(rfm, last, by="customer_id", all.x=TRUE)
rfm$frequency[is.na(rfm$frequency)] <- 0
rfm$monetary[is.na(rfm$monetary)] <- 0
rfm$recency_days <- as.integer(
  as.Date("2026-12-15") - rfm$last_purchase
)

stopifnot(
  nrow(rfm) == 10L,
  !anyDuplicated(rfm$customer_id),
  sum(rfm$frequency) == 20,
  sum(rfm$monetary) == 8750,
  rfm$recency_days[rfm$customer_id == "u04"] == 56,
  rfm$recency_days[rfm$customer_id == "u06"] == 105,
  is.na(rfm$recency_days[rfm$customer_id == "u10"])
)

rfm$R_score <- ifelse(
  is.na(rfm$recency_days), NA_integer_,
  ifelse(rfm$recency_days <= 3, 3L,
    ifelse(rfm$recency_days <= 14, 2L, 1L))
)
rfm$F_score <- ifelse(
  rfm$frequency == 0, NA_integer_,
  ifelse(rfm$frequency >= 3, 3L,
    ifelse(rfm$frequency == 2, 2L, 1L))
)
rfm$M_score <- ifelse(
  rfm$frequency == 0, NA_integer_,
  ifelse(rfm$monetary >= 1000, 3L,
    ifelse(rfm$monetary >= 500, 2L, 1L))
)
rfm$RFM_code <- ifelse(
  rfm$frequency == 0, NA_character_,
  paste0(rfm$R_score, rfm$F_score, rfm$M_score)
)

expected_codes <- c(
  "333","311","232","123","211",
  "112","333","223","132",NA_character_
)
stopifnot(identical(
  unname(rfm$RFM_code), expected_codes
))
print(rfm)
```

**Cách đọc:** `Date` trong R biểu diễn ngày, nên trừ hai `Date` cho số ngày nguyên. Với timestamps `POSIXct` có offset từ nhiều nước, phải chốt timezone, chuyển sang ngày địa phương và kiểm tra daylight-saving khi cần.

### 19.1. Dựng segment tương tự trong R

```r
classify <- function(r, f, m) {
  if (is.na(r)) {
    return("Chưa mua")
  }
  if (r == 3 && f == 3 && m == 3) {
    return("Gần đây, mua lặp và chi tiêu cao")
  }
  if (r >= 2 && f >= 2) {
    return("Mua lặp còn hiện diện")
  }
  if (r >= 2 && f == 1) {
    return("Gần đây, mới một booking")
  }
  if (r == 1 && (m == 3 || f == 3)) {
    return("Lâu chưa mua, lịch sử đáng chú ý")
  }
  "Lâu chưa mua, ít lịch sử lặp"
}

rfm$segment <- mapply(
  classify, rfm$R_score, rfm$F_score, rfm$M_score,
  USE.NAMES = FALSE
)
stopifnot(
  nrow(rfm) == 10L,
  length(unique(rfm$segment)) == 6L
)
print(table(rfm$segment))
```

Các ngưỡng/nhãn này là **policy của bộ ví dụ**. Trong production nên version hóa scoring rules và kiểm tra segment size/độ ổn định theo thời gian.

## 20. SQL: xây một bảng RFM trên mỗi eligible customer

**Giả định mô hình dữ liệu:**

- `eligible_customers(customer_id)`: một dòng/khách, bao gồm cả khách không completed booking.
- `raw_booking_receipts(receipt_id,booking_id,customer_id,booked_at,status,gross_amount,refund_amount)`.
- `booking_id` có unique namespace; nếu một tenant có thể trùng booking ID với tenant khác, dùng composite key.
- `:start_ts` và `:as_of_ts` là hai mốc **timestamp có timezone**, định nghĩa từ cửa sổ giờ Việt Nam.
- Trạng thái và refund phải được tái dựng **as-of**; SQL dưới chỉ dành cho **retry payload bất biến**, không phải correction event.

Đây là SQL **kiểu PostgreSQL** minh họa logic, cần chuyển theo dialect thực tế.

```sql
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY booking_id
            ORDER BY receipt_id
        ) AS rn
    FROM raw_booking_receipts AS r
),
canonical AS (
    SELECT
        booking_id, customer_id, booked_at,
        status, gross_amount, refund_amount
    FROM ranked
    WHERE rn = 1
),
completed AS (
    SELECT
        booking_id,
        customer_id,
        booked_at,
        gross_amount - refund_amount AS net_spend
    FROM canonical
    WHERE status = 'completed'
      AND booked_at >= :start_ts
      AND booked_at <  :as_of_ts
),
by_customer AS (
    SELECT
        customer_id,
        MAX(booked_at) AS last_completed_at,
        COUNT(DISTINCT booking_id) AS frequency,
        SUM(net_spend) AS monetary
    FROM completed
    GROUP BY customer_id
)
SELECT
    e.customer_id,
    CASE
      WHEN b.last_completed_at IS NULL THEN NULL
      ELSE
        (:as_of_ts AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        - (b.last_completed_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
    END AS recency_days,
    COALESCE(b.frequency, 0) AS frequency,
    COALESCE(b.monetary, 0) AS monetary
FROM eligible_customers AS e
LEFT JOIN by_customer AS b
  ON e.customer_id = b.customer_id;
```

**Các điều kiện quan trọng:**

1. **Không dùng `COUNT(*)` trên raw receipts** để đo F; booking retry có thể lặp. Đếm booking ID đã chuẩn hóa.
2. **Lọc trạng thái `completed`** theo định nghĩa trước; `cancelled` không tạo F hoặc M.
3. **Giữ LEFT JOIN** từ eligible customers để người `u10` còn nằm trong quần thể và có R=NULL.
4. **M tiền tệ** phải dùng net/spend và currency thống nhất, không lấy quote cancelled hoặc giá trị trước refund nếu policy yêu cầu sau refund.
5. `MAX(booked_at)` là **business booking timestamp**, không phải collector received timestamp.
6. `ROW_NUMBER` chọn receipt đầu **chỉ khi đã kiểm tra payload trùng ID nhất quán**. Với correction, dùng as-of ledger/versioning thay vì cách này.
7. `:start_ts`/`:as_of_ts` phải có cùng semantics timezone/cửa sổ nửa mở trong mọi job.
8. Nếu có booking ngoài window hoặc user chưa đủ cơ hội quan sát, xử lý và gắn trạng thái cohort riêng.

### 20.1. Hai truy vấn đối soát trước khi chấm điểm

```sql
-- Booking ID có nhiều lần nhận; phân loại retry/conflict.
SELECT booking_id, COUNT(*) AS raw_receipts
FROM raw_booking_receipts
GROUP BY booking_id
HAVING COUNT(*) > 1;

-- Không được có hai customer rows cùng ID trong eligible spine.
SELECT customer_id, COUNT(*) AS n
FROM eligible_customers
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

Với bộ dữ liệu chính, bảng cuối phải có:

```text
customers = 10
buyers = 9
nonbuyers = 1
SUM(frequency) = 20 completed booking IDs
SUM(monetary) = 8750 nghìn VND
R(u10) = NULL; F(u10)=0; M(u10)=0
```

Nếu đầu ra không khớp, **không** đánh dấu đã nghiệm thu chỉ vì các câu SQL chạy không báo lỗi.

## 21. Các sai lầm làm thay đổi RFM dù hành vi không đổi

| Vấn đề | Biểu hiện hoặc tác hại | Cách xử lý |
|---|---|---|
| **Retry booking event** | Frequency của u07 tăng từ 3 lên 4 | Khử trùng theo booking ID, xác minh payload |
| **Booking bị hủy** | u10 bị tính F=1, M=600 | Chỉ tính completed theo state policy |
| **Hoàn tiền một phần** | M của u07 bị cộng dư 100 | Dùng net monetary as-of |
| **Nhầm receipt time** | Retry làm R trông mới hơn | Dùng thời gian booking nghiệp vụ |
| **Tự gán R=0 khi không mua** | Người chưa mua nhận R score cao | Để R=NA và phân khúc riêng |
| **Chỉ INNER JOIN người mua** | Per eligible bị thổi lên | Eligible spine và LEFT JOIN |
| **Join booking với event line-item** | Nhân booking, tiền và tần suất | Đúng grain trước join, QA uniqueness |
| **Đổi inactivity timeout/sessionization** | Nếu F đếm session, hành vi bị đổi đơn vị | Định nghĩa F là completed booking |
| **Đổi as-of tự động** | R tăng mỗi ngày dù không có booking | Snapshot cố định, version/ghi thời điểm |
| **Refund xử lý sau cutoff** | M lịch sử sai khi dùng ledger hiện tại | As-of ledger hoặc restated snapshot |
| **Đổi scoring cutoffs** | Score đổi dù raw R/F/M không đổi | Lưu version và giữ threshold khi so |
| **Ties bị xé bằng thứ tự dòng** | Hai người cùng F có điểm khác vô cớ | Tie policy ổn định, chấp nhận ít buckets |
| **Mixed currency** | M cộng VND với USD | Quy đổi thống nhất theo FX policy |
| **M là GMV bị gọi CLV** | Đánh giá sai profitability | Phân biệt spend, revenue, margin, CLV |
| **Khách mới thiếu thời gian theo dõi** | F/M thấp do exposure, không do ít nhu cầu | Cohort cùng tuổi hoặc matured window |
| **Chỉ có 105 ngày nhưng gọi never buyer** | Xóa lịch sử mua trước kỳ | Tra first-purchase ledger đầy đủ |
| **Tính score bằng dữ liệu tương lai** | Data leakage trong dự báo/đánh giá | Point-in-time cutoff và training cutoffs |
| **Kết luận “chắc chắn churn” từ R** | Sai do chu kỳ thuê dài/mùa vụ | Giữ nhãn mô tả, kiểm định outcome tương lai |
| **Dùng RFM score để loại người khỏi quyền lợi** | Phân loại thiếu minh bạch, có thể gây bất lợi | Quản trị truy cập và quyết định có trách nhiệm |
| **Gửi discount cho khách M cao, không có đối chứng** | Không biết incremental margin | Randomized holdout/experiment |

### 21.1. RFM chỉ tốt bằng đầu vào

Ngay cả khi `R,F,M` được tính đúng từ dữ liệu hiện có, dữ liệu có thể **không hoàn chỉnh** vì nguồn backend chưa đồng bộ, chậm xử lý booking, mất event của app version, hoặc identity mapping sai. Phải phân biệt **zero thật** với **missing** và **unmatured** trước khi gọi RFM là hành vi của khách hàng.

### 21.2. Thận trọng khi dùng số liệu sau chiến dịch

Một chiến dịch có thể khiến một số người phát sinh booking mới, từ đó R score và F score tăng. Nếu sau đó chỉ chọn người có score cao để đánh giá hiệu quả chiến dịch, đó là **selection sau can thiệp**. Phải chấm điểm **tại thời điểm ra quyết định**, lưu nhãn baseline và dùng outcome tương lai đúng quần thể.

## 22. Từ phân khúc RFM đến câu hỏi có thể thử nghiệm

RFM có ích vì giúp đặt **giả thuyết cụ thể**, nhưng không tự trả lời “gửi ưu đãi có tăng lợi nhuận không?”.

**Kịch bản áp dụng:** Nhóm `u04,u09` thuộc phân khúc **“Lâu chưa mua, lịch sử đáng chú ý”**. Có thể kiểm tra giả thuyết rằng **gợi ý listing liên quan nhu cầu hiện tại** giúp họ tìm lựa chọn phù hợp và hoàn tất booking mới.

Tuy nhiên:
- Một khách có thể đã hoàn tất nhu cầu thuê, không cần giao dịch thêm.
- Một chương trình nhắc nhở có thể gây phiền, tăng opt-out.
- Không phải tất cả booking tăng đều tạo **incremental profit** sau giảm giá và phí vận hành.
- Khách có R thấp chưa chắc là người sắp churn; có thể chu kỳ mua tự nhiên dài.

### 22.1. Thiết kế kiểm thử đơn giản

1. **Đóng băng RFM tại baseline** và tạo eligible treatment population trước khi gán.
2. Randomize **theo customer ID** (hoặc account/cụm theo thiết kế thật) thành **treatment** và **holdout**.
3. Dùng kết quả chính như **completed bookings/assigned customer** hoặc **contribution margin/assigned customer** trong chân trời đủ ngày quan sát.
4. Theo dõi guardrails: **unsubscribe/opt-out, complaints, refund/cancellation, support load và số lần liên lạc**.
5. Giữ intent-to-treat theo assignment ban đầu, kể cả người không mở thông báo.
6. Kiểm tra sample ratio mismatch, data maturity, logging và CI/test theo **đơn vị ngẫu nhiên hóa**.
7. Nếu thử nhiều phân khúc/metrics/nhìn kết quả nhiều lần, định trước kế hoạch multiplicity và sequential testing.

Không so **“người được gửi ưu đãi và có mở app”** với người không mở app rồi gọi đó là causal lift: việc mở app xảy ra **sau treatment** và có thể chịu ảnh hưởng của chính chiến dịch.

### 22.2. Không đánh đồng chi tiêu với lợi ích thực

Ví dụ độc lập: hai khách có cùng Monetary **2.000 nghìn VND**, nhưng một khách được hỗ trợ nhiều lần, booking biên lợi nhuận thấp hoặc refund cao. Cùng M chưa chắc cùng giá trị kinh tế. Khi chọn can thiệp, cần xem **net platform fee, biến phí, contribution margin và mức tăng thêm**, không chỉ tổng net spend.

### 22.3. Quản trị và bảo vệ dữ liệu

RFM là hành vi giao dịch có thể mang thông tin riêng tư. Hãy giới hạn truy cập, dùng định danh giả, giữ mục đích phân tích rõ, tôn trọng lựa chọn liên lạc và không suy diễn đặc tính nhạy cảm không cần thiết từ phân khúc. Segment nên hỗ trợ dịch vụ phù hợp thay vì tự động trở thành một nhãn phán xét cá nhân.

## 23. Checklist QA trước khi đưa RFM vào dashboard/CRM

1. **Eligible spine** có một dòng/customer, gồm người chưa mua? Có phân biệt missing với zero thật?
2. **Customer identity** theo payer/account/organization nào, mapping version nào?
3. **As-of** được ghi rõ, là thời điểm business snapshot hay thời điểm job chạy?
4. **Lookback** là 105 ngày hay kỳ khác? Có đúng khoảng nửa mở và timezone?
5. **Booking** là ID nghiệp vụ duy nhất; liệu b15 retry đã được gộp?
6. **State** completed/cancelled/refunded/chargeback có chính sách thống nhất?
7. **Monetary** là net spend, GMV, platform revenue hay margin? Đã quy đổi currency?
8. **Refunds** tại as-of có đầy đủ và ledger đối soát được?
9. **Recency** lấy last booking business date, không dùng event receipt/processing date?
10. **Never purchased** có dựa trên lifetime ledger, không chỉ absence trong window?
11. **Frequency** đếm booking ID, không đếm sessions/raw receipts?
12. **Zero/NA:** F=0, M=0 và R=NA khi không mua nhưng dữ liệu đầy đủ; không dùng 0/0 như tỷ lệ bằng zero?
13. **Totals:** 22 raw → 21 IDs → 20 completed; gross=8.850, refund=100, net=8.750; tổng F=20?
14. **Scores:** R đảo chiều đúng, các biên 3/14/500/1000 rõ ràng, score version có lưu?
15. **Ties:** Quantile có chính sách xử lý giá trị bằng nhau không?
16. **Segments:** Điều kiện ưu tiên, khách không bị xếp trùng; tổng phân khúc bằng 10?
17. **Cohort maturity:** Khách mới có đủ thời gian mua để so không, hoặc đã điều chỉnh cách diễn giải?
18. **Validation:** Phân khúc có ổn định, có liên hệ hữu ích với booking tương lai/margin không?
19. **Causality:** Các đề xuất chiến dịch có random holdout trước khi tuyên bố incremental lift?
20. **Governance:** Phân quyền, consent, opt-out và hạn chế PII đã được xem xét?

### 23.1. Cách trình bày với người ra quyết định

Nên báo cùng lúc: **RFM raw values**, **scores/version**, **segment counts**, **buyer rate**, **tổng booking**, **net monetary**, cohort exposure và **tình trạng completeness**. Không chỉ báo “số khách 333 tăng” vì thay đổi cutoff/scoring hoặc tuổi khách cũng có thể làm số ấy đổi.

## 24. Bài tập thực hành

Các bài **1–19** dùng **bộ 22 receipts/10 customers** ở mục 4 và snapshot **15/12/2026 00:00+07**, trừ khi nêu khác. Bài 20–21 là tình huống **độc lập**, không cộng số vào bộ ví dụ.

**Bài 1 — Định nghĩa.** Viết công thức của R, F và M theo customer. Nêu rõ chiều tốt/xấu của R score.

**Bài 2 — Cửa sổ.** Từ 01/09/2026 tới trước 15/12/2026 là bao nhiêu ngày? Booking lúc đúng 15/12 00:00 có thuộc cửa sổ không?

**Bài 3 — Grain.** Có bao nhiêu raw receipts, booking IDs duy nhất và completed bookings duy nhất? Vì sao khác nhau?

**Bài 4 — Retry.** `r15` và `r22` đều có b15. Nếu không dedup, F của u07 bị tính thành bao nhiêu? Cách sửa?

**Bài 5 — Cancelled.** Vì sao b21 của u10 có giá trị đề nghị 600 nhưng không làm tăng F hoặc M?

**Bài 6 — Net spend.** Tính tổng gross/refund/net của 20 booking completed. Cộng cả 22 receipts sẽ được bao nhiêu và sai vì gì?

**Bài 7 — Recency.** Tính R của u01, u02, u04 và u06 theo ngày tham chiếu.

**Bài 8 — Frequency.** Tính F của u03, u07 và u10; tại sao không lấy số phiên làm frequency mặc định?

**Bài 9 — Monetary.** Tính M của u07 và u04, giải thích vai trò refund 100 của b15.

**Bài 10 — Bảng khách.** Tính `SUM(F)`, `SUM(M)` trên eligible, monetary/eligible, monetary/buyer và monetary/booking.

**Bài 11 — R=NA.** Với u10, vì sao không điền R=0 hoặc R=9999? Để gọi “never purchased” trong production còn cần gì?

**Bài 12 — Score.** Dùng ngưỡng ở mục 9 tạo RFM codes cho u01, u02, u03, u04, u07 và u09.

**Bài 13 — Cùng tổng score.** Vì sao u03 và u08 có thể cùng 7 điểm cộng nhưng không đồng nghĩa về nhu cầu hoặc lợi nhuận?

**Bài 14 — Segment.** Phân nhóm u04, u09 và u10 theo quy tắc mục 11. Tại sao cần thứ tự ưu tiên?

**Bài 15 — Churn.** Có thể gọi u06 “chắc chắn churned” chỉ vì R=105 không? Tại sao?

**Bài 16 — Quintile ties.** Vì sao frequency ở bộ chín buyers không chia được năm nhóm giá trị tách biệt một cách tự nhiên?

**Bài 17 — Ngày as-of thay đổi.** Nếu không có booking mới, R của u01 vào ngày 16/12 bằng bao nhiêu, score R có đổi không?

**Bài 18 — Cohort.** Khách mới đủ điều kiện 5 ngày so với khách đủ 105 ngày thì F=1 có cùng ý nghĩa trung thành không?

**Bài 19 — QA.** Nêu ít nhất năm kiểm tra phải PASS trước khi gửi RFM cho CRM.

**Bài 20 — Marketplace margin (độc lập).** Người dùng chi 2.000 nghìn VND cho booking, nền tảng hưởng phí 10% chưa trừ chi phí. Có thể gọi 2.000 là doanh thu hoặc lợi nhuận nền tảng không?

**Bài 21 — Can thiệp (độc lập).** Thiết kế randomized holdout cho khách “lâu chưa mua”, nêu đơn vị gán, outcome, mẫu số và hai guardrails.

**Bài 22 — Báo cáo.** Viết 5–6 câu với đầy đủ population, window, số booking, net monetary, u10 không mua và ví dụ u04/u07, cùng giới hạn về CLV/nhân quả.

## 25. Đáp án và gợi ý tự đối chiếu

1. R là số ngày từ booking hợp lệ cuối tới as-of; F là số distinct completed booking IDs trong window; M là tổng `gross-refund`. **R nhỏ hơn là gần hơn**, nên R score cao hơn.
2. **105 ngày**; booking đúng **15/12 00:00** bị loại vì cận trên nửa mở.
3. **22 raw receipts, 21 booking IDs, 20 completed booking IDs**. b15 retry tạo một receipt trùng; b21 cancelled không tính completed.
4. Không dedup, u07 bị tính F=**4** thay vì **3**. Khử trùng theo booking ID sau khi kiểm tra payload/correction.
5. b21 `status=cancelled`, nên không đáp ứng policy completed, u10 vẫn `F=0,M=0,R=NA`.
6. Gross **8.850**, refund **100**, net **8.750 nghìn VND**. Cộng naïve 22 rows được **9.750** (dư 600 cancelled và 400 retry); lọc completed nhưng chưa dedup vẫn **9.150**.
7. u01 **3**, u02 **1**, u04 **56**, u06 **105 ngày**.
8. u03 F=**4**, u07 F=**3**, u10 F=**0**. Session không phải booking.
9. u07 M=`300+300+500-100=1.000`; u04 M=`1.000+1.500=2.500` nghìn VND.
10. `SUM(F)=20`, `SUM(M)=8.750`; `M/eligible=8.750/10=875`, `M/buyer=8.750/9≈972,22` và `M/booking=8.750/20=437,5` nghìn VND.
11. R=**NA** vì không có completed booking; R=0 nói vừa mua, R=9999 là ngày giả. Muốn “never purchased” cần lịch sử toàn vòng đời hoặc first-purchase ledger.
12. u01 **333**, u02 **311**, u03 **232**, u04 **123**, u07 **333**, u09 **132**.
13. u03 có R=10/F=4/M=900; u08 R=5/F=2/M=1.000. Tổng score bằng nhau chỉ do bucket/trọng số giả định.
14. u04/u09: **Lâu chưa mua, lịch sử đáng chú ý**; u10: **Chưa mua**. Thứ tự ưu tiên bảo đảm một người chỉ vào một segment.
15. **Không.** Nhu cầu thuê có thể theo mùa hoặc đã hoàn tất, R chỉ mô tả ngày mua cuối, không xác định churn.
16. F chỉ có **4 mức phân biệt**: 1, 2, 3, 4; nhiều ties, nên cần tie-aware rule hoặc ít hơn năm bins.
17. R của u01 tăng **3→4**, R_score theo ngưỡng giảm **3→2** dù không có giao dịch mới.
18. **Không.** Người mới chỉ có 5 ngày cơ hội mua, nên phải so theo tuổi/cohort hoặc kỳ đủ điều kiện phù hợp.
19. Ví dụ: eligibility + one row/customer, booking IDs canonical, completed status, refund as-of, currency, local dates, window nửa mở, R null khi không mua, sums(F/M), segment counts và scoring version.
20. **Không.** 2.000 là giá trị giao dịch của khách. Phí nền tảng gộp giả định là **200 nghìn VND**, nhưng lợi nhuận còn trừ các chi phí liên quan.
21. Randomize theo **eligible customer ID**, giữ ITT; outcome **completed bookings/assigned customer** hoặc **net margin/assigned customer** trong 30 ngày đủ kỳ. Guardrails: refund/cancellation, opt-out/complaints, contact rate/support.
22. Đáp án đủ gồm **10 eligible, 9 buyers, 20 completed booking IDs, M=8.750 nghìn VND** trong `[01/09,15/12)`, u10 chưa completed booking. Ví dụ u04 có M=2.500 nhưng R=56, u07 M=1.000/R=2/F=3. Nhắc RFM là **mô tả lịch sử**, không tự dự báo CLV hoặc chứng minh hiệu quả chiến dịch.

## 26. Ghi nhớ

- RFM kết hợp **Recency** (ngày kể từ giao dịch cuối), **Frequency** (số booking hợp lệ duy nhất trong kỳ) và **Monetary** (giá trị tiền tệ đã định nghĩa). **R thấp là gần đây hơn**, nên R score phải **đảo chiều**.
- Xây dựng RFM bắt đầu từ **customer grain, snapshot as-of, timezone, lookback window, booking status, retry dedup, refunds và tiền tệ**. Một công thức đúng trên dữ liệu sai vẫn tạo kết quả sai.
- Trong ví dụ: **22 receipts → 21 booking IDs → 20 completed booking IDs**, **9 buyers/10 eligible**, `gross=8.850`, `refund=100`, `net=8.750` nghìn VND. Booking cancelled và retry **không** được nhân vào F/M.
- Người chưa mua trong kỳ có **F=0, M=0, R=NA** nếu dữ liệu đầy đủ; không gán R=0. Cần phân biệt **never purchased**, **zero-in-window** và **missing**.
- Điểm RFM như **333, 232, 123** là **code ba chiều**, không phải lợi nhuận, CLV hoặc thứ tự chắc chắn. Luôn giữ raw R/F/M, cutoffs, tie policy, scoring version và segment priority.
- RFM là mô tả lịch sử, **không tự chứng minh churn, loyalty hay tác động nhân quả của chiến dịch**. Nên dùng cùng cohort age, đối soát booking/margin, kiểm tra data quality và randomized holdout khi muốn quyết định can thiệp.





