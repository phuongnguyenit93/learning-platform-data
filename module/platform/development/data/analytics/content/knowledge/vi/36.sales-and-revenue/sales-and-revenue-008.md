# So sánh kết quả theo ngày đặt, ngày giao và ngày hoàn tiền

> **Điểm cần nhớ:** Một booking có thể được **đặt tháng 11**, **hoàn thành dịch vụ tháng 12** và **hoàn tiền vào ngày khác**. Kết quả phân nhóm theo **ngày đặt**, **ngày giao** hay **ngày hoàn tiền** trả lời ba câu hỏi khác nhau. Không gọi tất cả các số này là “doanh thu” nếu chưa chốt quy tắc ghi nhận, trạng thái thanh toán, hoàn tiền và nghĩa vụ thực hiện dịch vụ.

Đây là bài thuộc chương **Bán hàng và doanh thu** của module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trọng tâm của bài là xây **hợp đồng chỉ số**, xác minh **ba trục thời gian**, đối soát cùng một bộ booking/refund và phát biểu đúng điều số liệu chứng minh.

**Mục tiêu học tập**

1. Định nghĩa rõ `booked_at`, `delivered_at`, `refunded_at` và các đại lượng **gross booked**, **gross fulfilled**, **refund outflow**, **net payment flow**, **cohort net**.
2. Chọn đơn vị một booking, một refund logic, timezone, khoảng thời gian nửa mở, snapshot as-of và nguồn dữ liệu backend.
3. Tính tay bộ giả định **12 booking IDs**, gồm 11 đã paid, 10 đã fulfilled, một paid pending và một hủy trước capture; xử lý năm refund IDs cùng một webhook retry.
4. Đối soát **gross booked 9.850**, **gross fulfilled 8.750**, **refund success 1.450**, **net paid 8.400**, và **net gắn với đã fulfilled 7.300 nghìn VND**.
5. Chỉ ra sự khác biệt giữa phân loại refund theo **ngày refund** và gắn ngược về **booking-date/fulfillment-date cohort**.
6. Viết lại phép tính bằng **Python/pandas, R và SQL**, có kiểm tra trùng, ranh giới ngày, late event và nhiều refunds/booking.
7. Phân biệt số liệu vận hành với **doanh thu kế toán**, phân tích nguyên nhân chênh lệch và đề xuất báo cáo có căn cứ.

**Mọi booking, refund, ngày và số tiền trong bài đều là dữ liệu giả định, không phải dữ liệu hoạt động thực.** Trong tất cả các bảng số tiền, đơn vị là **nghìn đồng Việt Nam (nghìn VND)**; `1.000` trên bảng là **1.000.000 VND**.

## 1. Ba câu hỏi ứng với ba thời điểm

Xét một booking của khách:

- Khách **đặt và thanh toán 20/11**.
- Kỳ lưu trú được xác nhận **hoàn thành 29/11**.
- Khách nhận khoản **hoàn tiền một phần 04/12**.

| Câu hỏi | Ngày phân nhóm | Ý nghĩa |
|---|---|---|
| Khi nào có booking mới? | `booked_at` → **20/11** | Nhu cầu / đơn đặt được xác nhận |
| Khi nào hoàn thành cung cấp dịch vụ? | `delivered_at` → **29/11** | Giá trị gross của dịch vụ đã hoàn thành |
| Khi nào hoàn tiền? | `refunded_at` → **04/12** | Dòng hoàn tiền/adjustment phát sinh |
| Booking tháng 11 sau cùng còn net bao nhiêu? | `booked_at` của booking, gắn **mọi refund đã biết tính tới as-of** | Phân tích **cohort** ngược về kỳ đặt |
| Giá trị của dịch vụ giao tháng 11 sau refund? | `delivered_at` của booking, gắn refund theo booking | Phân tích **fulfillment cohort** |

**Không lấy tổng của ba góc nhìn để ra một tổng doanh thu mới.** Cùng một khoản refund có thể hiện trong bảng sự kiện ngày hoàn, và cũng được gắn ngược về cohort đặt/giao, nhưng nó vẫn **chỉ là một refund logic**.

### 1.1. Ngày giao của dịch vụ lưu trú phải quy ước rõ

Trong bài, **“giao” là thời điểm backend xác nhận kỳ dịch vụ đã hoàn thành**, một lần trên mỗi booking. Với phòng thuê nhiều đêm, các cách hiểu **check-in**, **check-out**, **từng đêm dịch vụ được cung cấp** khác nhau.

Nếu câu hỏi là **ghi nhận doanh thu kế toán**, cần đánh giá nghĩa vụ thực hiện theo hợp đồng, thời điểm cung cấp các đêm và vai trò của nền tảng là **principal hay agent**, thay vì tự ghi toàn bộ gross booking tại ngày check-out. Bảng của bài là **bảng quản trị giao dịch**, không phải báo cáo doanh thu theo chuẩn kế toán.

## 2. Metric contract và phạm vi snapshot

Snapshot chốt dữ liệu:

\[
t_{\mathrm{asof}}=\text{15/12/2026 00:00, Asia/Ho\_Chi\_Minh}.
\]

Cửa sổ `[01/11/2026,15/12/2026)` theo giờ Việt Nam, chia thành:

- **Tháng 11:** `[01/11,01/12)` — đủ tháng.
- **01–14/12:** `[01/12,15/12)` — chỉ 14 ngày đầu tháng, **không phải tháng 12 đầy đủ**.

| Thuộc tính | Định nghĩa nhất quán trong ví dụ |
|---|---|
| **Booking grain** | Một dòng trên mỗi `booking_id` canonical |
| **Booking hợp lệ** | Paid/confirmed; gồm fulfilled lẫn pending |
| **Booked time** | `booked_at` theo thời điểm capture thành công |
| **Delivered time** | `delivered_at` khi đã hoàn thành dịch vụ; null nếu pending |
| **Refund grain** | `refund_id` duy nhất; một booking có thể có nhiều refund IDs |
| **Refund time** | `refunded_at` hiệu lực ledger success, khác `received_at` của webhook |
| **Booked gross** | Tổng gross các booking đã capture, nhóm theo ngày đặt |
| **Fulfilled gross** | Tổng gross các booking đã delivered, nhóm theo ngày giao |
| **Refund activity** | Tổng refund success đã dedup, nhóm theo ngày hoàn |
| **Net payment flow** | Gross capture theo ngày đặt trừ refund theo ngày refund |
| **Cohort net (booking)** | Gross đơn đặt của cohort trừ refund gắn với các đơn đó **as-of** |
| **Cohort net (delivery)** | Gross delivered của cohort trừ refund gắn với booking đã delivered **as-of** |

**Các giả định số học minh họa:** Mọi booking paid capture **100% gross tại lúc đặt**; không có phí gateway, thuế, credit note đặc biệt, khoản thanh toán từng đợt, ngoại tệ hay chargeback. Booking hủy trước capture không có dòng tiền. Cả năm refund success thuộc booking đã fulfilled và có hiệu lực trước cutoff. Booking pending không có refund. Những giả định này **không được mặc định áp dụng cho hệ thống thực**.

Cần lưu `event_at`, `ingested_at`, `snapshot_as_of`, timezone, phiên bản policy và trạng thái effective tại snapshot để tái lập đúng số lịch sử.

## 3. Bộ 12 booking giả định và ledger refund riêng

**Bảng A — booking canonical**. Gross của b11 là giá trị đề nghị, **không được capture**.

| Booking | Ngày đặt 2026 | Ngày giao/hoàn thành 2026 | Trạng thái as-of | Gross (nghìn VND) |
|---|---|---|---|---:|
| **b01** | **20/11** | **29/11** | paid, fulfilled | **1.000** |
| **b02** | **26/11** | **02/12** | paid, fulfilled | **1.200** |
| **b03** | **28/11** | **04/12** | paid, fulfilled; later full refund | **800** |
| **b04** | **30/11** | **30/11** | paid, fulfilled; partial refund | **600** |
| **b05** | **01/12** | **05/12** | paid, fulfilled; partial refund | **1.500** |
| **b06** | **03/12** | **11/12** | paid, fulfilled | **900** |
| **b07** | **05/12** | **—** | **paid, pending delivery** | **1.100** |
| **b08** | **25/11** | **27/11** | paid, fulfilled | **700** |
| **b09** | **08/12** | **09/12** | paid, fulfilled; partial refund | **400** |
| **b10** | **09/12** | **12/12** | paid, fulfilled | **1.000** |
| **b11** | **29/11** | **—** | **cancelled before capture** | **500 quote only** |
| **b12** | **12/12** | **14/12** | paid, fulfilled | **650** |

**Bảng B — raw refund receipts**, gồm một webhook retry. Trong production, nhiều refund IDs trên **cùng booking** có thể đều hợp lệ; chỉ `refund_id` trùng mới là bản gửi lại trong ví dụ.

| Raw receipt | Refund ID | Booking | Ngày refund 2026 | Amount | Ghi chú |
|---|---|---|---|---:|---|
| r01 | **f01** | **b01** | **04/12** | **200** | success |
| r02 | **f02** | **b03** | **06/12** | **800** | success; full refund |
| r03 | **f03** | **b04** | **30/11** | **100** | success |
| r04 | **f04** | **b05** | **10/12** | **300** | success |
| r05 | **f05** | **b09** | **14/12** | **50** | success |
| **r06** | **f02** | **b03** | **06/12** | **800** | **retry, không cộng lần hai** |

### 3.1. Đối soát đúng đơn vị

- **12 booking IDs**: 11 paid/confirmed, trong đó 10 delivered và **1 paid pending b07**; 1 cancelled-before-capture **b11**.
- **6 raw refund receipts** nhưng chỉ **5 refund IDs duy nhất**, tất cả success.
- Giá trị refund sau dedup:

\[
R=200+800+100+300+50
=\boxed{1.450\ \text{nghìn VND}}.
\]

Nếu cộng r06 lần hai, refund thành **2.250** — sai **800**.

Gross của 11 booking paid:

\[
\begin{aligned}
G_B
&=1.000+1.200+800+600+1.500+900\\
&\quad+1.100+700+400+1.000+650\\
&=\boxed{9.850\ \text{nghìn VND}}.
\end{aligned}
\]

Gross của 10 booking fulfilled:

\[
G_D=G_B-1.100\text{ (b07 pending)}
=\boxed{8.750\ \text{nghìn VND}}.
\]

Net theo mọi booking paid đã biết tại as-of:

\[
N_B=9.850-1.450=\boxed{8.400}.
\]

Net theo booking đã delivered:

\[
N_D=8.750-1.450=\boxed{7.300}.
\]

Chênh lệch `N_B-N_D=\boxed{1.100}` đúng bằng **b07 paid nhưng chưa giao**. Đây là **bridge quản trị** dưới giả định refund đều thuộc delivered bookings, **không tự là deferred revenue phải hạch toán**.

## 4. Nhóm theo ngày đặt: booked gross

Lọc **booking paid**, phân nhóm `booked_at` và **không** đếm b11:

| Booking cohort | Booking IDs | Số đơn paid | Booked gross (nghìn VND) |
|---|---|---:|---:|
| **Tháng 11** | b01, b02, b03, b04, b08 | **5** | **4.300** |
| **01–14/12** | b05, b06, b07, b09, b10, b12 | **6** | **5.550** |
| **Tổng** | — | **11** | **9.850** |

\[
G_{B,Nov}=1.000+1.200+800+600+700=\boxed{4.300},
\]

\[
G_{B,Dec}=1.500+900+1.100+400+1.000+650=\boxed{5.550}.
\]

Giá trị booked tháng 12 **có b07 (1.100) chưa fulfilled**. Booked gross hữu ích cho **nhu cầu/đơn mới đã capture**, không tự tương đương giá trị dịch vụ thực hiện.

## 5. Nhóm theo ngày giao: fulfilled gross

Lọc **booking đã hoàn thành dịch vụ** rồi nhóm `delivered_at`:

| Fulfillment cohort | Booking IDs | Số delivered | Fulfilled gross (nghìn VND) |
|---|---|---:|---:|
| **Tháng 11** | b01, b04, b08 | **3** | **2.300** |
| **01–14/12** | b02, b03, b05, b06, b09, b10, b12 | **7** | **6.450** |
| **Tổng** | — | **10** | **8.750** |

\[
G_{D,Nov}=1.000+600+700=\boxed{2.300},
\]

\[
G_{D,Dec}=1.200+800+1.500+900+400+1.000+650
=\boxed{6.450}.
\]

**b02 và b03** đặt tháng 11 nhưng giao tháng 12 (tổng **2.000**). Vì vậy booked gross theo tháng và fulfilled gross theo tháng khác nhau là **đúng tính chất thời gian**.

Booking b03 có full refund nhưng **đã đánh dấu dịch vụ completed** tại ngày giao theo metric contract. Gross fulfilled vẫn ghi **800** ở December fulfillment cohort; khoản refund b03 được phản ánh **ở phần net**. Không xóa event hoàn thành khỏi lịch sử chỉ vì có refund.

## 6. Nhóm theo ngày hoàn tiền: refund activity

Khử trùng theo `refund_id`, chỉ dùng success, nhóm `refunded_at`:

| Refund period | Refund IDs | Số refund logic | Refund amount (nghìn VND) |
|---|---|---:|---:|
| **Tháng 11** | f03 | **1** | **100** |
| **01–14/12** | f01, f02, f04, f05 | **4** | **1.350** |
| **Tổng** | — | **5** | **1.450** |

\[
R_{Nov}=\boxed{100},\qquad
R_{Dec}=200+800+300+50=\boxed{1.350}.
\]

**Không kết luận:** “Tháng 12 chất lượng dịch vụ thấp hơn vì refund amount cao hơn.” Tháng 12 chỉ có 14 ngày; refund tháng 12 **bao gồm booking và fulfillment tháng 11**. Muốn so chất lượng phải dùng refund rate theo **matured cohort**, cùng thời gian sau đặt/giao, và xem refund reasons.

### 6.1. Một refund, ba lăng kính

Refund **f01 200 nghìn** của booking b01:
- Ngày đặt: **20/11**.
- Ngày giao: **29/11**.
- Ngày refund: **04/12**.

Khi hỏi **refund được xử lý tháng nào?** f01 thuộc December refund events. Khi hỏi **net của booking đặt tháng 11**, f01 được **gắn ngược** tháng 11. Khi hỏi **net của dịch vụ giao tháng 11**, f01 cũng được gắn ngược tháng 11. Đây vẫn chỉ là **một khoản refund**, không phải ba lần chi tiền.

## 7. Ba cách nhìn net: dòng thanh toán và hai cohort

Dùng cùng một phép trừ `gross - refund` nhưng **gắn refund vào các bucket khác nhau** sẽ cho các bảng tháng khác nhau. Không gọi cả ba là một metric “net revenue”.

### 7.1. Net payment activity theo ngày giao dịch thực tế

Trong bộ số, mọi booking paid được **capture đủ gross tại `booked_at`**, nên một proxy cho dòng thanh toán theo ngày hiệu lực là:

\[
\mathrm{NetPaymentActivity}_m
=\sum_{b:\operatorname{period}(booked\_at_b)=m}G_b
-\sum_{r:\operatorname{period}(refunded\_at_r)=m}R_r.
\]

| Kỳ sự kiện | Gross capture theo ngày đặt | Refund theo ngày hoàn | **Net payment activity** |
|---|---:|---:|---:|
| **11/2026** | **4.300** | **100** | **4.200** |
| **01–14/12** | **5.550** | **1.350** | **4.200** |
| **Tổng** | **9.850** | **1.450** | **8.400** |

Đơn vị **nghìn VND**. Con số này **không tự bằng dòng tiền settlement ở ngân hàng**, vì thực tế có thể có payout, phí gateway, deposit, tiền giữ hộ và chênh lệch ngày đối soát. Một ngày chỉ có refund, không có capture mới, có thể có net payment âm; **không tự clip về zero**.

### 7.2. Net theo **booking-date cohort**, refund gắn về booking gốc

Booking đặt **tháng 11** bị refund b01=200, b03=800, b04=100, tổng **1.100**. Trong đó **1.000** phát sinh **tháng 12**, nhưng vẫn thuộc cohort **đặt tháng 11**. Booking đặt tháng 12 bị refund b05=300 và b09=50, tổng **350**.

| Booking cohort | Gross booked | Refund gắn booking đến as-of | **Net booked cohort** |
|---|---:|---:|---:|
| **11/2026** | **4.300** | **1.100** | **3.200** |
| **01–14/12** | **5.550** | **350** | **5.200** |
| **Tổng** | **9.850** | **1.450** | **8.400** |

Đây là giá trị thuần **đã biết tại snapshot** theo cohort đặt; hoàn tiền tương lai có thể khiến số được **restate**. Không coi đây là giá trị cuối đời của cohort mới tháng 12.

### 7.3. Net theo **fulfillment-date cohort**, refund gắn về dịch vụ đã giao

Dịch vụ hoàn thành **tháng 11** gồm b01 (refund200), b04 (refund100), b08 (không refund): total refund **300**. Dịch vụ hoàn thành tháng 12 gồm b03 refund800, b05 refund300 và b09 refund50: total refund **1.150**.

| Fulfillment cohort | Gross fulfilled | Refund gắn delivered booking | **Net fulfilled cohort** |
|---|---:|---:|---:|
| **11/2026** | **2.300** | **300** | **2.000** |
| **01–14/12** | **6.450** | **1.150** | **5.300** |
| **Tổng** | **8.750** | **1.450** | **7.300** |

Đây là một **management proxy**. Nó chưa phải doanh thu kế toán khi chưa xác định hợp đồng dịch vụ nhiều đêm, nghĩa vụ thực hiện, principal/agent, phí nền tảng, voucher, thuế và refund recognition rules.

## 8. Một bảng so sánh ba trục thời gian

| Metric (khóa ngày) | 11/2026 | 01–14/12 | Tổng | Đơn vị |
|---|---:|---:|---:|---|
| **Booked gross (`booked_at`)** | **4.300** | **5.550** | **9.850** | nghìn VND |
| **Paid booking count (`booked_at`)** | **5** | **6** | **11** | booking |
| **Fulfilled gross (`delivered_at`)** | **2.300** | **6.450** | **8.750** | nghìn VND |
| **Fulfilled booking count (`delivered_at`)** | **3** | **7** | **10** | booking |
| **Refund amount (`refunded_at`)** | **100** | **1.350** | **1.450** | nghìn VND |
| **Refund count (`refunded_at`)** | **1** | **4** | **5** | refund |
| **Net payment activity (hai event clocks)** | **4.200** | **4.200** | **8.400** | nghìn VND |
| **Net booked cohort (refund gắn booking)** | **3.200** | **5.200** | **8.400** | nghìn VND |
| **Net fulfilled cohort (refund gắn delivery)** | **2.000** | **5.300** | **7.300** | nghìn VND |

**Không báo tăng trưởng tháng 12 so tháng 11 chỉ từ bảng:** Tháng 11 gồm 30 ngày, tháng 12 chỉ gồm 14 ngày đã quan sát.

### 8.1. Một refund ledger, ba cách phân bổ

Tổng refund `1.450` được chia thành:

- **Theo refund effective month:** `100/1.350`.
- **Theo booking cohort month:** `1.100/350`.
- **Theo delivered cohort month:** `300/1.150`.

Cả ba **tổng = 1.450** vì từng refund ID được ghi **một lần trong từng góc nhìn**. Không được cộng ba tổng như ba khoản chi.

### 8.2. Ma trận để thấy refund xuyên kỳ

| Booking tháng | Refund phát sinh 11/2026 | Refund phát sinh 01–14/12 | Tổng gắn booking |
|---|---:|---:|---:|
| **11/2026** | **100** (b04) | **1.000** (b01+b03) | **1.100** |
| **01–14/12** | **0** | **350** (b05+b09) | **350** |
| **Tổng event** | **100** | **1.350** | **1.450** |

| Delivery tháng | Refund phát sinh 11/2026 | Refund phát sinh 01–14/12 | Tổng gắn delivery |
|---|---:|---:|---:|
| **11/2026** | **100** (b04) | **200** (b01) | **300** |
| **01–14/12** | **0** | **1.150** (b03+b05+b09) | **1.150** |
| **Tổng event** | **100** | **1.350** | **1.450** |

Nếu dùng refund event tháng 12 là 1.350 làm numerator rồi chia booked gross tháng 12 5.550, bạn đang trộn **refund của booking đặt tháng 11** vào một denominator tháng 12. Đó là **cross-period ratio**, không phải refund rate đúng booking cohort.

## 9. Phân tích theo ngày: có thể âm, bằng 0 hoặc lệch giao dịch vụ

Một calendar spine mỗi ngày có các cột **được tổng hợp độc lập** theo từng event clock:

| Ngày 2026 | Booked gross | Fulfilled gross | Refund | **Net payment activity** |
|---|---:|---:|---:|---:|
| **30/11** | **600** | **600** | **100** | **500** |
| **02/12** | **0** | **1.200** | **0** | **0** |
| **04/12** | **0** | **800** | **200** | **−200** |
| **06/12** | **0** | **0** | **800** | **−800** |
| **09/12** | **1.000** | **400** | **0** | **1.000** |
| **10/12** | **0** | **0** | **300** | **−300** |
| **12/12** | **650** | **1.000** | **0** | **650** |
| **14/12** | **0** | **650** | **50** | **−50** |

Đây chỉ là **8 ngày được chọn để minh họa**, không phải bảng đủ 44 ngày. **Không cộng tám dòng để thay tổng tháng**.

Ngày 06/12 không có booking capture nhưng hoàn tiền b03 **800**, nên net payment flow **−800**. Ngày 02/12 giao b02 gross **1.200** nhưng capture xảy ra tháng 11, nên không có thanh toán mới trong ngày. Đây là các kết quả **hợp lý**, không phải lỗi.

## 10. Reconciliation bridge: vì sao gross booked lớn hơn gross fulfilled?

Cùng **11 booking paid** tại snapshot:

```text
Gross booked, 11 paid booking IDs:       9.850
  − booking b07 đã thu nhưng chưa giao:  1.100
= Gross fulfilled, 10 booking IDs:       8.750
  − 5 refunds success, dedup:           1.450
= Fulfilled net quản trị:                7.300
```

Một bridge tương đương trên net:

```text
Paid-booking gross:                      9.850
  − refunds known as-of:                 1.450
= Paid-booking net:                      8.400
  − b07 pending (không refund):          1.100
= Fulfilled net:                         7.300
```

Sở dĩ công thức đúng ở đây vì **mọi booking trả tiền đều được đặt trong cửa sổ**, mọi booking delivered là tập con của paid bookings, refund chỉ gắn với delivered và không có refund ngoài kỳ. Trong hệ thống thật, có thể có **opening backlog từ tháng trước**, giao từng phần, hủy sau thu tiền hoặc refund trước giao. Khi đó phải dựng **state-transition reconciliation** đầy đủ, không ép mọi khác biệt thành “đơn thất lạc”.

### 10.1. Trạng thái gắn với ngày, không gắn với câu phán xét

- `paid_pending`: có capture nhưng chưa giao, có thể do ngày sử dụng ở tương lai.
- `fulfilled_full_refund`: dịch vụ từng được xác nhận hoàn thành nhưng bị hoàn toàn bộ tiền.
- `cancelled_before_capture`: không có tiền thu, quote amount không phải gross paid.
- `partially_refunded`: booking vẫn có net dương.

Không đánh đồng **không có delivery** với **refund**, hay **refund** với **cancelled** nếu state machine sản phẩm không định nghĩa như vậy.

## 11. Độ trễ chuyển kỳ

Với một booking `b` và refund `r` gắn với booking đó:

\[
L_{B\to D}=\mathrm{date}(delivered_b)-\mathrm{date}(booked_b),
\]

\[
L_{B\to R}=\mathrm{date}(refunded_r)-\mathrm{date}(booked_b),
\qquad
L_{D\to R}=\mathrm{date}(refunded_r)-\mathrm{date}(delivered_b).
\]

| Booking có refund | Đặt→giao (ngày) | Đặt→refund | Giao→refund |
|---|---:|---:|---:|
| **b01** | **9** | **14** | **5** |
| **b03** | **6** | **8** | **2** |
| **b04** | **0** | **0** | **0** |
| **b05** | **4** | **9** | **5** |
| **b09** | **1** | **6** | **5** |

Đây là **những booking đã refund**, không phải phân phối thời gian hoàn tiền của mọi booking. Những đơn chưa refund đến cutoff còn có thể được refund tương lai (**right-censoring** nếu mô hình time-to-refund). Không suy diễn rằng “refund luôn xảy ra trong 14 ngày”.

### 11.1. Khi refund xảy ra trước fulfillment

Bộ ví dụ thiết kế refunds sau hoặc cùng ngày hoàn thành. Thực tế booking có thể bị hủy trước ngày sử dụng và được hoàn tiền trước delivery. Khi đó cả **bookings chưa giao nhưng đã refund** và **bookings đặt từ kỳ trước** phá vỡ bridge rút gọn. Phải dùng state machine đầy đủ, đặc biệt với **cancelled_after_capture**, **partial delivery**, **full reversal**.

## 12. Refund rate theo cohort và maturity

Ở snapshot:

- Booking **tháng 11**: 5 paid, **3 booking có refund** (b01,b03,b04) ⇒ **3/5=60%**.
- Booking **01–14/12**: 6 paid, **2 booking có refund** (b05,b09) ⇒ **2/6≈33,33%**.

**Không kết luận chất lượng December tốt hơn.** Cohort December có ít ngày để refund phát sinh hơn November; b12 được đặt 12/12 và chỉ có vài ngày exposure tại cutoff.

Muốn so hợp lý: xác định **cohort** (booking hay delivered), **outcome** (refund booking count/amount/full refund), **chân trời** (ví dụ 14 ngày sau giao), chốt **matured users/bookings** hoặc mô hình survival đúng khi censoring, và báo refund reasons. Khi denominator=0, dùng **N/A**, không tạo tỷ lệ 0.

### 12.1. Tỷ lệ cùng tháng không phải tỷ lệ cùng cohort

Lấy refund December **1.350** chia booked gross December **5.550** được **24,32%**, nhưng refund December chứa b01 và b03 **đặt tháng 11** với tổng 1.000.

Nếu muốn tỷ lệ refund amount đã biết **của cohort đặt tháng 12**, phải dùng **350/5.550≈6,31%**, nhưng đây vẫn là **số tạm thời** vì chưa có đủ follow-up.

## 13. Snapshot, dữ liệu đến muộn và restatement

Một refund có `refunded_at=14/12` nhưng webhook chỉ được ingest `16/12` sẽ **không tồn tại trong ảnh chụp “hệ thống biết gì tại 15/12”**. Có thể phân biệt:

- **As-known-at-cutoff:** chỉ event đã ingest/validated trước `t_asof`.
- **Restated-by-event-time:** sau backfill, bổ sung event vào đúng ngày hiệu lực 14/12 rồi **phát hành bản số liệu sửa đổi có version**.

Bộ ví dụ giả định **cả năm refund IDs success đã có trong ledger trước cutoff**. Không dùng current ledger từ tháng sau để tạo dữ liệu đầu vào snapshot cũ mà không gắn nhãn restatement: đó là **look-ahead leakage**.

**Checklist nguồn:** khóa nghiệp vụ unique; `booked_at` và `delivered_at` hợp lệ; `refunded_at`/`ingested_at` đúng timezone và snapshot; refund status success; partial-refund amounts cộng không vượt gross nếu không có adjustment đặc biệt; currency thống nhất; event retry được khử; cancellation pre-capture không sinh gross thu.

**Không tự coi missing refund bằng zero** khi không có bằng chứng nguồn đã hoàn chỉnh.

## 14. Python: tạo hai bảng đúng grain và kiểm tra dữ liệu

Đoạn Python 3 sử dụng **pandas** và **NumPy**; không tải file và không gọi API. Đây là dữ liệu học tập dựng lại từ đúng hai bảng ở mục 3. Các timestamp date-only được hiểu là **00:00 tại Asia/Ho_Chi_Minh**.

```python
import pandas as pd
import numpy as np

# Một dòng/booking ID; status='cancelled' là hủy trước capture.
order_rows = [
    ("b01", "2026-11-20", "2026-11-29", "paid", 1000),
    ("b02", "2026-11-26", "2026-12-02", "paid", 1200),
    ("b03", "2026-11-28", "2026-12-04", "paid", 800),
    ("b04", "2026-11-30", "2026-11-30", "paid", 600),
    ("b05", "2026-12-01", "2026-12-05", "paid", 1500),
    ("b06", "2026-12-03", "2026-12-11", "paid", 900),
    ("b07", "2026-12-05", None, "paid", 1100),
    ("b08", "2026-11-25", "2026-11-27", "paid", 700),
    ("b09", "2026-12-08", "2026-12-09", "paid", 400),
    ("b10", "2026-12-09", "2026-12-12", "paid", 1000),
    ("b11", "2026-11-29", None, "cancelled", 500),
    ("b12", "2026-12-12", "2026-12-14", "paid", 650),
]
orders = pd.DataFrame(
    order_rows,
    columns=[
        "booking_id", "booked_date", "delivered_date",
        "status", "gross_k_vnd"
    ],
)

# Sáu raw refund receipts, một trong số đó là retry f02.
refund_rows = [
    ("r01", "f01", "b01", "2026-12-04", "success", 200),
    ("r02", "f02", "b03", "2026-12-06", "success", 800),
    ("r03", "f03", "b04", "2026-11-30", "success", 100),
    ("r04", "f04", "b05", "2026-12-10", "success", 300),
    ("r05", "f05", "b09", "2026-12-14", "success", 50),
    ("r06", "f02", "b03", "2026-12-06", "success", 800),
]
raw_refunds = pd.DataFrame(
    refund_rows,
    columns=[
        "raw_receipt_id", "refund_id", "booking_id",
        "refunded_date", "status", "amount_k_vnd"
    ],
)

tz = "Asia/Ho_Chi_Minh"
start = pd.Timestamp("2026-11-01", tz=tz)
as_of = pd.Timestamp("2026-12-15", tz=tz)

for col in ["booked_date", "delivered_date"]:
    orders[col.replace("_date", "_at")] = (
        pd.to_datetime(orders[col], errors="coerce")
          .dt.tz_localize(tz)
    )
raw_refunds["refunded_at"] = (
    pd.to_datetime(raw_refunds["refunded_date"])
      .dt.tz_localize(tz)
)

assert len(orders) == 12
assert orders["booking_id"].is_unique
assert len(raw_refunds) == 6
assert raw_refunds["raw_receipt_id"].is_unique
assert raw_refunds["refund_id"].nunique() == 5

# Vì ví dụ retry có cùng payload, có thể dedup theo refund ID.
# Không bỏ các refund ID khác nhau chỉ vì cùng booking ID.
refund_fields = [
    "booking_id", "refunded_date", "status", "amount_k_vnd"
]
payload_variants = (
    raw_refunds.groupby("refund_id")[refund_fields]
    .nunique(dropna=False).max(axis=1)
)
assert (payload_variants == 1).all(), "Correction/conflicting refund!"

refunds = (
    raw_refunds.sort_values("raw_receipt_id")
      .drop_duplicates("refund_id", keep="first")
      .copy()
)
refunds = refunds.loc[
    (refunds["status"] == "success")
    & (refunds["refunded_at"] >= start)
    & (refunds["refunded_at"] < as_of)
].copy()

paid = orders.loc[
    (orders["status"] == "paid")
    & (orders["booked_at"] >= start)
    & (orders["booked_at"] < as_of)
].copy()
delivered = paid.loc[
    paid["delivered_at"].notna()
    & (paid["delivered_at"] < as_of)
].copy()

assert len(paid) == 11
assert len(delivered) == 10
assert len(refunds) == 5
assert int(paid["gross_k_vnd"].sum()) == 9850
assert int(delivered["gross_k_vnd"].sum()) == 8750
assert int(refunds["amount_k_vnd"].sum()) == 1450
assert int(raw_refunds["amount_k_vnd"].sum()) == 2250

# B07 pending, B11 cancelled-before-capture.
assert paid.loc[
    paid["booking_id"] == "b07", "delivered_at"
].isna().all()
assert "b11" not in paid["booking_id"].tolist()
assert (delivered["delivered_at"] >= delivered["booked_at"]).all()
assert (refunds["amount_k_vnd"] > 0).all()
assert set(refunds["booking_id"]).issubset(
    set(delivered["booking_id"])
)

print("Paid bookings:", len(paid))
print("Delivered bookings:", len(delivered))
print("Unique refund events:", len(refunds))
print("Booked gross (nghìn VND):", paid["gross_k_vnd"].sum())
print("Fulfilled gross (nghìn VND):", delivered["gross_k_vnd"].sum())
print("Refund gross (nghìn VND):", refunds["amount_k_vnd"].sum())
```

**Giới hạn trong production:** `drop_duplicates("refund_id")` chỉ hợp lệ ở đây vì f02 retry bất biến. Nếu cùng refund ID có **state transition** (pending→success) hoặc correction payload, phải dựng **refund state as-of** từ ledger, không lấy hàng đầu tiên một cách máy móc.

## 15. Python: ba nhóm tháng và ba số net

Tiếp tục trên `paid`, `delivered`, `refunds`. Dùng một helper nhóm theo **calendar month tại giờ Việt Nam**.

```python
months = ["2026-11", "2026-12"]

def sum_by_month(frame, timestamp_col, value_col):
    labels = frame[timestamp_col].dt.strftime("%Y-%m")
    return (
        frame.groupby(labels)[value_col].sum()
        .reindex(months, fill_value=0).astype(int)
    )

def count_by_month(frame, timestamp_col, id_col):
    labels = frame[timestamp_col].dt.strftime("%Y-%m")
    return (
        frame.groupby(labels)[id_col].nunique()
        .reindex(months, fill_value=0).astype(int)
    )

booked_gross = sum_by_month(paid, "booked_at", "gross_k_vnd")
delivered_gross = sum_by_month(
    delivered, "delivered_at", "gross_k_vnd"
)
refund_events = sum_by_month(
    refunds, "refunded_at", "amount_k_vnd"
)

assert booked_gross.tolist() == [4300, 5550]
assert delivered_gross.tolist() == [2300, 6450]
assert refund_events.tolist() == [100, 1350]

assert count_by_month(
    paid, "booked_at", "booking_id"
).tolist() == [5, 6]
assert count_by_month(
    delivered, "delivered_at", "booking_id"
).tolist() == [3, 7]
assert count_by_month(
    refunds, "refunded_at", "refund_id"
).tolist() == [1, 4]

# Refund liên kết booking qua khóa nghiệp vụ many-to-one.
refund_with_booking = refunds.merge(
    paid[["booking_id", "booked_at", "delivered_at", "gross_k_vnd"]],
    on="booking_id", how="left", validate="many_to_one"
)
assert refund_with_booking["booked_at"].notna().all()
assert refund_with_booking["delivered_at"].notna().all()

# Không group refund vào tháng hiện tại khi muốn cohort net.
refund_by_booking_month = sum_by_month(
    refund_with_booking, "booked_at", "amount_k_vnd"
)
refund_by_delivery_month = sum_by_month(
    refund_with_booking, "delivered_at", "amount_k_vnd"
)

assert refund_by_booking_month.tolist() == [1100, 350]
assert refund_by_delivery_month.tolist() == [300, 1150]

net_payment_activity = booked_gross - refund_events
net_booked_cohort = booked_gross - refund_by_booking_month
net_delivered_cohort = delivered_gross - refund_by_delivery_month

assert net_payment_activity.tolist() == [4200, 4200]
assert net_booked_cohort.tolist() == [3200, 5200]
assert net_delivered_cohort.tolist() == [2000, 5300]
assert int(net_payment_activity.sum()) == 8400
assert int(net_booked_cohort.sum()) == 8400
assert int(net_delivered_cohort.sum()) == 7300

report = pd.DataFrame({
    "booked_gross": booked_gross,
    "delivered_gross": delivered_gross,
    "refund_by_refund_date": refund_events,
    "refund_by_booking_cohort": refund_by_booking_month,
    "refund_by_delivery_cohort": refund_by_delivery_month,
    "net_payment_activity": net_payment_activity,
    "net_booked_cohort": net_booked_cohort,
    "net_delivered_cohort": net_delivered_cohort,
})
print(report)
```

**Vì sao ba net tổng không giống nhau?** Net payment activity và net booked cohort đều gồm **11 booking paid** nên tổng **8.400**. Net delivered cohort chỉ gồm **10 booking giao** nên tổng **7.300**. Chênh **1.100** là b07 **paid pending**. Số theo từng tháng có thể khác nhau dù tổng cuối cùng bằng nhau.

### 15.1. Kiểm tra refund không vượt gross theo booking

```python
refund_per_booking = (
    refunds.groupby("booking_id")["amount_k_vnd"].sum()
)
paid_gross_by_booking = paid.set_index(
    "booking_id"
)["gross_k_vnd"]

assert (
    refund_per_booking
    <= paid_gross_by_booking.loc[refund_per_booking.index]
).all()

# Gross capture - refund = net trên toàn bộ paid bookings.
assert (
    paid["gross_k_vnd"].sum() - refunds["amount_k_vnd"].sum()
    == 8400
)
assert (
    delivered["gross_k_vnd"].sum()
    - refunds["amount_k_vnd"].sum()
    == 7300
)
```

Trong thực tế, **refund exceeds gross** đôi khi có thể hợp lệ do goodwill/compensation, phí hoặc currency adjustment. Khi đó không tự xóa để `assert` PASS; phải điều chỉnh accounting policy và tách dòng compensation.

## 16. Python: calendar spine hằng ngày và biểu đồ ba đồng hồ

Calendar spine cho phép thấy ngày `booked gross` bằng 0 nhưng `fulfilled` hoặc `refund` khác 0; **không join raw events với nhau trước khi aggregate**.

```python
days = pd.date_range(
    start="2026-11-01", end="2026-12-14",
    freq="D", tz=tz
)
calendar = pd.DataFrame(index=days.strftime("%Y-%m-%d"))
calendar.index.name = "local_day"

def daily_sum(frame, timestamp_col, amount_col):
    labels = frame[timestamp_col].dt.strftime("%Y-%m-%d")
    return frame.groupby(labels)[amount_col].sum()

calendar["booked_gross"] = daily_sum(
    paid, "booked_at", "gross_k_vnd"
)
calendar["fulfilled_gross"] = daily_sum(
    delivered, "delivered_at", "gross_k_vnd"
)
calendar["refund_amount"] = daily_sum(
    refunds, "refunded_at", "amount_k_vnd"
)

calendar = calendar.fillna(0).astype(int)
calendar["net_payment_activity"] = (
    calendar["booked_gross"] - calendar["refund_amount"]
)

assert len(calendar) == 44
assert calendar["booked_gross"].sum() == 9850
assert calendar["fulfilled_gross"].sum() == 8750
assert calendar["refund_amount"].sum() == 1450
assert calendar["net_payment_activity"].sum() == 8400
assert calendar.loc["2026-12-06", "net_payment_activity"] == -800
assert calendar.loc["2026-12-02", "fulfilled_gross"] == 1200
assert calendar.loc["2026-12-02", "booked_gross"] == 0

print(calendar.loc[
    ["2026-11-30", "2026-12-02", "2026-12-04",
     "2026-12-06", "2026-12-09", "2026-12-10",
     "2026-12-12", "2026-12-14"]
])
```

Vẽ theo **ba panel riêng** hoặc ba đường riêng có chú thích đơn vị. Ở đây dùng ba hình độc lập để không che refund events nhỏ hơn gross.

```python
import matplotlib.pyplot as plt

for field, title in [
    ("booked_gross", "Gross theo ngày đặt"),
    ("fulfilled_gross", "Gross theo ngày hoàn thành dịch vụ"),
    ("refund_amount", "Refund theo ngày success"),
]:
    fig, ax = plt.subplots(figsize=(9, 3))
    ax.plot(
        pd.to_datetime(calendar.index),
        calendar[field].to_numpy(), marker="o"
    )
    ax.set_title(title + " — dữ liệu giả định")
    ax.set_xlabel("Ngày local, Asia/Ho_Chi_Minh")
    ax.set_ylabel("Nghìn VND")
    ax.grid(alpha=0.2)
    fig.autofmt_xdate()
    plt.show()
```

**Không dùng ba series trên làm ba loại revenue cùng ý nghĩa.** Gross booked, gross fulfilled và refund activity nên được **đặt nhãn riêng**; khi đọc theo ngày, một booking có thể dịch từ series này sang series khác theo những event clocks khác nhau.

## 17. Python: lag và maturity để kiểm tra cohort

```python
refunds_lag = refund_with_booking.copy()
refunds_lag["book_to_refund_days"] = (
    refunds_lag["refunded_at"] - refunds_lag["booked_at"]
).dt.days
refunds_lag["delivery_to_refund_days"] = (
    refunds_lag["refunded_at"] - refunds_lag["delivered_at"]
).dt.days

assert refunds_lag.set_index("booking_id")[
    "book_to_refund_days"
].to_dict() == {
    "b01": 14, "b03": 8, "b04": 0,
    "b05": 9, "b09": 6
}
assert refunds_lag.set_index("booking_id")[
    "delivery_to_refund_days"
].to_dict() == {
    "b01": 5, "b03": 2, "b04": 0,
    "b05": 5, "b09": 5
}

# Đây là refund BOOKING counts theo booking-month, chưa hiệu chỉnh maturity.
booked_with_refund = paid.assign(
    ever_refunded=paid["booking_id"].isin(refunds["booking_id"])
)
booked_with_refund["month"] = (
    booked_with_refund["booked_at"].dt.strftime("%Y-%m")
)

refund_booking_counts = (
    booked_with_refund.groupby("month")["ever_refunded"]
    .agg(["sum", "count"])
)
assert refund_booking_counts.loc["2026-11", "sum"] == 3
assert refund_booking_counts.loc["2026-11", "count"] == 5
assert refund_booking_counts.loc["2026-12", "sum"] == 2
assert refund_booking_counts.loc["2026-12", "count"] == 6

print(refunds_lag[[
    "refund_id", "booking_id",
    "book_to_refund_days", "delivery_to_refund_days"
]])
print(refund_booking_counts)
```

**Không lấy 3/5 so 2/6 rồi khẳng định chất lượng đã cải thiện** vì follow-up không bằng nhau. Nếu muốn outcome `refund trong 14 ngày sau delivery`, các booking được giao sát cutoff cần đủ 14 ngày quan sát hoặc xử lý right-censoring theo thiết kế phù hợp.

## 18. R: tái dựng độc lập ba trục ngày

Ví dụ dùng **base R**, không cần thư viện ngoài. Các ngày là `Date` theo lịch địa phương trong ví dụ. Khi triển khai timestamps `POSIXct` đa timezone, phải xác định thời gian chuẩn và chuyển về `Asia/Ho_Chi_Minh` trước khi tạo cột ngày.

```r
orders <- data.frame(
  booking_id = sprintf("b%02d", 1:12),
  booked_date = as.Date(c(
    "2026-11-20","2026-11-26","2026-11-28","2026-11-30",
    "2026-12-01","2026-12-03","2026-12-05","2026-11-25",
    "2026-12-08","2026-12-09","2026-11-29","2026-12-12"
  )),
  delivered_date = as.Date(c(
    "2026-11-29","2026-12-02","2026-12-04","2026-11-30",
    "2026-12-05","2026-12-11",NA_character_,"2026-11-27",
    "2026-12-09","2026-12-12",NA_character_,"2026-12-14"
  )),
  status = c(rep("paid", 10), "cancelled", "paid"),
  gross_k_vnd = c(
    1000, 1200, 800, 600, 1500, 900,
    1100, 700, 400, 1000, 500, 650
  ),
  stringsAsFactors = FALSE
)

refund_receipts <- data.frame(
  receipt_id = sprintf("r%02d", 1:6),
  refund_id = c("f01", "f02", "f03", "f04", "f05", "f02"),
  booking_id = c("b01", "b03", "b04", "b05", "b09", "b03"),
  refunded_date = as.Date(c(
    "2026-12-04","2026-12-06","2026-11-30",
    "2026-12-10","2026-12-14","2026-12-06"
  )),
  status = rep("success", 6),
  amount_k_vnd = c(200, 800, 100, 300, 50, 800),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(orders) == 12L,
  !anyDuplicated(orders$booking_id),
  nrow(refund_receipts) == 6L,
  !anyDuplicated(refund_receipts$receipt_id),
  length(unique(refund_receipts$refund_id)) == 5L
)

# Ví dụ một bản retry trùng hoàn toàn; cần ledger/version nếu correction.
stopifnot(
  refund_receipts$refund_id[2] == refund_receipts$refund_id[6],
  refund_receipts$booking_id[2] == refund_receipts$booking_id[6],
  refund_receipts$refunded_date[2] == refund_receipts$refunded_date[6],
  refund_receipts$amount_k_vnd[2] == refund_receipts$amount_k_vnd[6]
)

refunds <- refund_receipts[
  !duplicated(refund_receipts$refund_id) &
    refund_receipts$status == "success", ,
  drop = FALSE
]
paid <- orders[
  orders$status == "paid" &
    orders$booked_date >= as.Date("2026-11-01") &
    orders$booked_date < as.Date("2026-12-15"), ,
  drop = FALSE
]
delivered <- paid[
  !is.na(paid$delivered_date) &
    paid$delivered_date < as.Date("2026-12-15"), ,
  drop = FALSE
]

stopifnot(
  nrow(paid) == 11L,
  nrow(delivered) == 10L,
  nrow(refunds) == 5L,
  sum(paid$gross_k_vnd) == 9850,
  sum(delivered$gross_k_vnd) == 8750,
  sum(refunds$amount_k_vnd) == 1450
)

# Một hàm nhóm bằng monthly local date, giữ đúng thứ tự tháng.
months <- c("2026-11", "2026-12")
month_sum <- function(amounts, dates) {
  x <- tapply(amounts, format(dates, "%Y-%m"), sum)
  as.numeric(x[months])
}

booked_gross <- month_sum(
  paid$gross_k_vnd, paid$booked_date
)
fulfilled_gross <- month_sum(
  delivered$gross_k_vnd, delivered$delivered_date
)
refund_event_amount <- month_sum(
  refunds$amount_k_vnd, refunds$refunded_date
)

# Many refund events can belong to a single booking.
ref_join <- merge(
  refunds,
  paid[, c("booking_id", "booked_date", "delivered_date")],
  by="booking_id", all.x=TRUE, sort=FALSE
)
stopifnot(
  nrow(ref_join) == 5L,
  !anyNA(ref_join$booked_date),
  !anyNA(ref_join$delivered_date)
)

refund_booked_cohort <- month_sum(
  ref_join$amount_k_vnd, ref_join$booked_date
)
refund_delivered_cohort <- month_sum(
  ref_join$amount_k_vnd, ref_join$delivered_date
)

net_payment <- booked_gross - refund_event_amount
net_booked_cohort <- booked_gross - refund_booked_cohort
net_delivered_cohort <- fulfilled_gross - refund_delivered_cohort

stopifnot(
  identical(booked_gross, c(4300, 5550)),
  identical(fulfilled_gross, c(2300, 6450)),
  identical(refund_event_amount, c(100, 1350)),
  identical(refund_booked_cohort, c(1100, 350)),
  identical(refund_delivered_cohort, c(300, 1150)),
  identical(net_payment, c(4200, 4200)),
  identical(net_booked_cohort, c(3200, 5200)),
  identical(net_delivered_cohort, c(2000, 5300))
)

print(data.frame(
  month = months,
  booked_gross,
  fulfilled_gross,
  refund_event_amount,
  refund_booked_cohort,
  refund_delivered_cohort,
  net_payment,
  net_booked_cohort,
  net_delivered_cohort
))
```

**Giải thích `month_sum`:** Bảng này có giao dịch trong **cả hai tháng** ở mọi nhóm nên không phát sinh tháng thiếu. Trong hệ thống thật, một tháng có thể không có refund hoặc booking; phải tạo **calendar spine** rồi thay `NA` có xác nhận là zero. Không tự đổi **missing ETL** thành zero.

### 18.1. Đối chiếu tỷ lệ hoàn tiền của hai booking cohorts

```r
refund_bookings <- unique(refunds$booking_id)
paid$has_refund_asof <- paid$booking_id %in% refund_bookings
paid$book_month <- format(paid$booked_date, "%Y-%m")

refund_booking_counts <- tapply(
  paid$has_refund_asof, paid$book_month, sum
)
paid_booking_counts <- table(paid$book_month)

stopifnot(
  refund_booking_counts[["2026-11"]] == 3,
  refund_booking_counts[["2026-12"]] == 2,
  paid_booking_counts[["2026-11"]] == 5,
  paid_booking_counts[["2026-12"]] == 6
)

print(refund_booking_counts / paid_booking_counts)
```

Kết quả `60\%` so `33{,}33\%` chỉ mô tả **refund đã biết tới cùng as-of**, không chứng minh chất lượng cải thiện, vì thời gian quan sát từ booking tới cutoff không bằng nhau.

## 19. SQL: không join raw booking và refund event trước khi aggregate

Nguy cơ thường gặp là query dạng:

```sql
-- KHÔNG DÙNG để tính booked gross: join raw rows dễ nhân booking.
SELECT SUM(b.gross_amount_vnd)
FROM bookings AS b
JOIN refund_receipts AS r
  ON r.booking_id = b.booking_id;
```

Nếu một booking có **hai refund IDs hợp lệ** hoặc webhook retry, booking gross sẽ bị lặp tương ứng theo số dòng refund. Cần giữ:
- Một dòng trên **booking canonical**.
- Một dòng trên **refund ID logic thành công**.
- Cộng tiền ở **mỗi grain riêng** trước khi ghép theo ngày/cohort.
- Dùng join vào booking chỉ để lấy **booking date/delivery date làm khóa gắn refund**, sau khi refund dedup.

### 19.1. Data contract SQL

Giả định các view đã chuẩn hóa:

- `booking_state_asof(booking_id,booked_at,delivered_at,status_asof,gross_amount_vnd)` — một booking ID duy nhất, với snapshot 15/12, `status_asof IN ('paid','cancelled_before_capture')`; `paid` có thể là delivered hoặc pending.
- `raw_refund_receipts(receipt_id,refund_id,booking_id,refunded_at,ingested_at,status,refund_amount_vnd)` — có thể nhiều receipts/ID; status success được tái dựng as-of.
- Tham số `:as_of_ts` và `:window_start_ts` là `timestamptz` theo **Asia/Ho_Chi_Minh**.

Trong SQL, tiền được lưu **VND**, nên gross ở bảng học `9.850 nghìn` phải tương ứng **9.850.000 VND** trong ledger. Không nhân/ chia 1.000 lẫn lộn.

### 19.2. Hai CTE sự kiện độc lập và một khóa tháng chuẩn

```sql
-- PostgreSQL-style pseudocode; cần thay theo warehouse và as-of ledger.
WITH paid AS (
    SELECT booking_id, booked_at, delivered_at, gross_amount_vnd
    FROM booking_state_asof
    WHERE status_asof = 'paid'
      AND booked_at >= :window_start_ts
      AND booked_at < :as_of_ts
),
refund_ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY refund_id
            ORDER BY ingested_at, receipt_id
        ) AS rn
    FROM raw_refund_receipts AS r
),
refunds AS (
    SELECT refund_id, booking_id, refunded_at, refund_amount_vnd
    FROM refund_ranked
    WHERE rn = 1
      AND status = 'success'
      AND refunded_at >= :window_start_ts
      AND refunded_at < :as_of_ts
      AND ingested_at < :as_of_ts
),
month_spine AS (
    SELECT DATE '2026-11-01' AS month_key
    UNION ALL
    SELECT DATE '2026-12-01'
),
booked AS (
    SELECT
        date_trunc(
            'month', booked_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_key,
        COUNT(DISTINCT booking_id) AS paid_bookings,
        SUM(gross_amount_vnd) AS booked_gross_vnd
    FROM paid
    GROUP BY 1
),
delivered AS (
    SELECT
        date_trunc(
            'month', delivered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_key,
        COUNT(DISTINCT booking_id) AS delivered_bookings,
        SUM(gross_amount_vnd) AS delivered_gross_vnd
    FROM paid
    WHERE delivered_at IS NOT NULL
      AND delivered_at < :as_of_ts
    GROUP BY 1
),
refund_linked AS (
    SELECT
        r.refund_id, r.refunded_at, r.refund_amount_vnd,
        p.booked_at, p.delivered_at
    FROM refunds AS r
    JOIN paid AS p
      ON p.booking_id = r.booking_id
),
refund_by_event AS (
    SELECT
        date_trunc(
            'month', refunded_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_key,
        COUNT(DISTINCT refund_id) AS refund_events,
        SUM(refund_amount_vnd) AS refund_event_vnd
    FROM refund_linked
    GROUP BY 1
),
refund_by_booking AS (
    SELECT
        date_trunc(
            'month', booked_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_key,
        SUM(refund_amount_vnd) AS refund_on_booked_cohort_vnd
    FROM refund_linked
    GROUP BY 1
),
refund_by_delivery AS (
    SELECT
        date_trunc(
            'month', delivered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_key,
        SUM(refund_amount_vnd) AS refund_on_delivered_cohort_vnd
    FROM refund_linked
    WHERE delivered_at IS NOT NULL
    GROUP BY 1
)
SELECT
    m.month_key,
    COALESCE(b.paid_bookings, 0) AS paid_bookings,
    COALESCE(d.delivered_bookings, 0) AS delivered_bookings,
    COALESCE(r.refund_events, 0) AS refund_events,
    COALESCE(b.booked_gross_vnd, 0) AS booked_gross_vnd,
    COALESCE(d.delivered_gross_vnd, 0) AS fulfilled_gross_vnd,
    COALESCE(r.refund_event_vnd, 0) AS refund_event_vnd,
    COALESCE(b.booked_gross_vnd, 0)
      - COALESCE(r.refund_event_vnd, 0)
      AS net_payment_activity_vnd,
    COALESCE(b.booked_gross_vnd, 0)
      - COALESCE(rb.refund_on_booked_cohort_vnd, 0)
      AS net_booked_cohort_vnd,
    COALESCE(d.delivered_gross_vnd, 0)
      - COALESCE(rd.refund_on_delivered_cohort_vnd, 0)
      AS net_delivered_cohort_vnd
FROM month_spine AS m
LEFT JOIN booked AS b ON b.month_key = m.month_key
LEFT JOIN delivered AS d ON d.month_key = m.month_key
LEFT JOIN refund_by_event AS r ON r.month_key = m.month_key
LEFT JOIN refund_by_booking AS rb ON rb.month_key = m.month_key
LEFT JOIN refund_by_delivery AS rd ON rd.month_key = m.month_key
ORDER BY m.month_key;
```

**Giới hạn rất quan trọng:** SQL trên dùng `paid` làm tập booking nền **bắt đầu trong kỳ báo cáo**. Với dữ liệu thật, refunded events hoặc fulfilled bookings tháng hiện tại có thể thuộc **booking đặt từ các tháng trước**, nên nếu chỉ join với `paid` lọc current window thì sẽ **bỏ mất các khoản đó**. Muốn báo hoạt động toàn hệ thống theo ngày refund và ngày giao, phải dùng **full booking history as-of** cho các CTE riêng, lọc đúng **event dates** cho từng metric, rồi gắn đúng booking date cho cohort, không bắt đầu từ only-current-period orders.

### 19.3. Vì sao `ROW_NUMBER` chưa đủ nếu refund state thay đổi?

Trong bộ học, refund ID f02 chỉ là **webhook retry cùng payload**. Khi production có `pending→success` hay điều chỉnh số tiền, lựa chọn receipt đầu có thể giữ **pending** và bỏ success, làm refund thấp giả. Cần canonical refund-state snapshot, version và phương thức hợp lệ theo ledger. Cũng cần xác nhận mọi refund thuộc booking hiện hữu, tránh silent drop của refund orphan ở `JOIN paid`.

## 20. SQL QA và đối soát trước khi công bố

```sql
-- Booking grain phải là một dòng/ID.
SELECT booking_id, COUNT(*) AS n
FROM booking_state_asof
GROUP BY booking_id
HAVING COUNT(*) > 1;

-- Phát hiện retry/receipt trùng trên refund ID.
SELECT refund_id, COUNT(*) AS raw_receipts
FROM raw_refund_receipts
GROUP BY refund_id
HAVING COUNT(*) > 1;

-- Tìm refund không có booking canonical.
SELECT r.refund_id, r.booking_id
FROM raw_refund_receipts AS r
LEFT JOIN booking_state_asof AS b
  ON b.booking_id = r.booking_id
WHERE b.booking_id IS NULL;

-- Ngày giao trước ngày đặt cần kiểm tra state/log.
SELECT booking_id, booked_at, delivered_at
FROM booking_state_asof
WHERE delivered_at < booked_at;
```

**Đối soát kỳ vọng của bộ ví dụ:**

```text
booking IDs = 12
paid bookings = 11; cancelled-before-capture = 1
delivered bookings = 10; paid pending = 1
raw refund receipts = 6; unique success refund IDs = 5

booked gross (VND) = 9,850,000
fulfilled gross (VND) = 8,750,000
refund success (VND) = 1,450,000
net payment activity total (VND) = 8,400,000
net fulfilled cohort total (VND) = 7,300,000

Nov booked gross / fulfilled gross / refund = 4,300,000 / 2,300,000 / 100,000
Dec-to-14 booked gross / fulfilled gross / refund = 5,550,000 / 6,450,000 / 1,350,000
```

**Nếu QA không khớp, không ép số bằng cách loại ngày hoặc xóa refund.** Phải tìm nguyên nhân: event retry, booking trước window, correction, missing warehouse partitions, timezone, as-of mismatch, canceled/prepaid rule, multiple refunds per booking hoặc conversion/currency.

## 21. Phân biệt giá trị booking, dòng tiền và doanh thu kế toán

Các thuật ngữ thường bị trộn lẫn:

| Khái niệm | Được đo bằng gì trong ví dụ | Không được suy ngay |
|---|---|---|
| **Gross booked value** | Paid booking gross theo `booked_at` | Dịch vụ đã cung cấp |
| **Gross fulfilled value** | Gross booking đã giao theo `delivered_at` | Doanh thu kế toán của nền tảng |
| **Refund amount** | Refund success theo `refunded_at` | Tất cả các khoản giảm trừ doanh thu cùng tháng |
| **Net payment activity** | Capture − refund theo ngày effective | Bank cash flow nếu có settlement delay |
| **Net booked cohort** | Booked gross − refund gắn booking tới snapshot | Giá trị cuối đời/CLV |
| **Net fulfilled cohort** | Fulfilled gross − refund gắn booking tới snapshot | Accounting recognized revenue |
| **Platform revenue** | Phí/hoa hồng hoặc consideration theo hợp đồng và vai trò | Tổng tiền khách thuê đã thanh toán |
| **Contribution margin** | Platform revenue trừ biến phí phù hợp | Gross bookings |

### 21.1. Tình huống marketplace thuê nhà

Một booking **1.000 nghìn VND** có thể là tổng giá trị tiền thuê. Nếu nền tảng chỉ có quyền nhận **phí dịch vụ 10%**, khoản gross booking **không tự trở thành 1.000 nghìn doanh thu nền tảng**. Trong một kịch bản số học độc lập, nếu phí được xác định là 10%, gross fee có thể là **100 nghìn**, còn **revenue recognition** thực tế vẫn phụ thuộc hợp đồng, vai trò trung gian, hủy/hoàn tiền, thuế và điều kiện ghi nhận.

**Không sử dụng phép nhân 10% như một hướng dẫn hạch toán**. Cần tài liệu chính sách tài chính/kế toán của doanh nghiệp nếu mục tiêu là báo cáo tài chính thay vì dashboard quản trị.

### 21.2. Hàng hóa vật lý và dịch vụ nhiều kỳ

Với giao hàng vật lý, ngày **shipping** và **delivery confirmation** có thể khác nhau. Với sản phẩm SaaS hoặc dịch vụ lưu trú dài kỳ, giá trị có thể được ghi nhận **theo ngày sử dụng**; khi khách trả trước, doanh nghiệp có thể có nghĩa vụ phải cung cấp dịch vụ trong tương lai.

Do vậy, dashboard nên hiển thị tên rõ:
- `gross_paid_booking_intake_by_booked_date`;
- `gross_completed_booking_value_by_fulfillment_date`;
- `successful_refund_outflow_by_effective_date`;
- `net_payment_activity_by_event_date`.

Đừng đổi tên cột tổng hợp thành `revenue` khi chưa chốt **recognition policy**.

## 22. Những lỗi thường gặp khi so ba trục ngày

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Đếm booking webhook thay booking ID | Gross/F count bị nhân | Canonical booking ID và retry QA |
| Đếm refund raw receipts | f02 bị nhân 800, refund thành 2.250 | Dedup theo refund ID, kiểm tra state |
| Dedup refund chỉ theo booking ID | Mất refund thứ hai hợp lệ của cùng booking | Refund event ID là grain |
| Cộng quote cancelled b11 | Booked gross tăng giả 500 | Chỉ capture hợp lệ |
| Gọi b07 paid là đã fulfilled | Giá trị giao tăng giả 1.100 | Delivered timestamp và state |
| Xóa b03 vì full refund | Gross fulfilled mất lịch sử event 800 | Giữ gross và trừ refund ở net |
| Dùng refunded_at thay booked_at | Booking cohort bị chuyển sang kỳ refund | Khóa metric theo đúng event clock |
| Lấy refund December / booking December gross | Tử số chứa refund của booking November | Matched booking cohort |
| Lấy 8 dòng ngày minh họa để tính tháng | Thiếu ngày có sự kiện | Full calendar spine |
| So November 30 ngày với December 14 ngày | Growth rate không tương đồng | Cửa sổ tương đương, maturity và seasonality |
| Gộp checkout và thanh toán thành một event | Có thể đếm thanh toán fail/không capture | Backend captured payment contract |
| Xem net payment activity như doanh thu | Lẫn cash event và service recognition | Phân biệt accounting vs operational |
| Query chỉ booking trong tháng mà join refunds trong tháng | Bỏ refund của booking tháng trước | Full history cho event-date report |
| Mất timezone | Refund gần midnight sang nhầm ngày | Business timezone và offset-aware timestamps |
| Lấy current status cho snapshot cũ | Look-ahead leakage | Historical as-of hoặc restatement |
| COALESCE missing với zero | Lỗi ingestion bị che thành doanh thu 0 | Completeness SLA trước khi fill |
| Join booking với từng refund rồi SUM(gross) | Một booking có nhiều refund sẽ nhân gross | Aggregate từng grain trước khi join |
| Group theo `received_at` của retry | Ngày kinh doanh bị dịch | Effective time và ingestion time riêng |
| Hiểu refunds partial như bookings cancelled | Sai funnel vận hành | State machine riêng booking/refund |
| Lấy tỷ lệ refunded bookings 3/5 so 2/6 | So thời gian follow-up lệch | Matured cohort hoặc survival |
| Gọi GMV là platform revenue | Thổi giá trị doanh thu/lợi nhuận | Principal-agent và fee policy |
| Cố làm net daily không âm | Xóa ngày refund lớn hơn capture | Cho phép âm khi hợp đồng flow phù hợp |

## 23. Quy trình QA trước khi công bố dashboard

```mermaid
flowchart TD
    A["Câu hỏi: đặt, giao hay hoàn tiền?"] --> B["Chốt grain, business timezone, as-of"]
    B --> C["Canonical paid booking ledger"]
    C --> D["Refund ledger: ID logic và success state"]
    D --> E["Fulfillment timestamp từ backend"]
    E --> F["Aggregate ba event clocks độc lập"]
    F --> G["Join refunds với booking để tính cohort net"]
    G --> H["Reconcile counts, amounts, pending/cancelled"]
    H --> I["Kiểm tra maturity, late data và prior-window orders"]
    I --> J["Report metric names và giới hạn kế toán"]
```

**Danh sách nghiệm thu**

1. **Grain:** `booking_id` unique, `refund_id` unique sau canonicalization, không duplicate qua join?
2. **State:** Chỉ booking captured/paid hợp lệ vào booked gross; cancelled-before-capture loại?
3. **Delivery:** `delivered_at≥booked_at` khi có delivery; b07 chưa delivered?
4. **Refund:** Chỉ refund success; partial/full phân biệt; nhiều refunds hợp lệ cùng booking không bị xóa?
5. **Temporal:** Ba timestamp là effective business event time, không phải receipt/processing time?
6. **Timezone:** Cùng `Asia/Ho_Chi_Minh`, timestamp có offset; cửa sổ `[start,end)`?
7. **Snapshot:** Có `as_of`, status as-of và xử lý late events/restatements?
8. **Completeness:** Zero events được xác minh, không tự thay missing partition thành 0?
9. **Amounts:** Gross và refund cùng currency; tax, fees và FX có policy?
10. **Count checks:** 12 booking IDs, 11 paid, 10 delivered, 1 pending, 1 cancelled?
11. **Refund checks:** 6 raw refund receipts, 5 IDs; `SUM(refund)=1.450`?
12. **Gross checks:** `SUM(booked)=9.850`, `SUM(fulfilled)=8.750`?
13. **Bridge:** `9.850−1.100=8.750` và `8.400−1.100=7.300`?
14. **Monthly event checks:** booked 4.300/5.550; fulfilled 2.300/6.450; refunded 100/1.350?
15. **Cohort checks:** refund by booked month 1.100/350, by delivered month 300/1.150?
16. **Report naming:** Chỉ số mang nhãn date key, unit, scope, as-of, stage và refund version?
17. **Maturity:** Refund rate cohort có cùng follow-up không, hay phải gắn cờ immature?
18. **Prior history:** Có bookings trước window nhưng giao/refund trong window không?
19. **Accounting:** Không gọi GMV/fulfilled gross là recognized platform revenue khi thiếu policy?
20. **Decision:** Có tách giả thuyết vận hành, tính bất định và kế hoạch xác minh trước can thiệp?

### 23.1. Mẫu báo cáo cho đội vận hành

> “Trong snapshot **15/12/2026 00:00+07** của bộ dữ liệu minh họa, có **11 booking đã paid** tổng gross **9.850 nghìn VND**, trong đó **10 booking đã fulfilled** với gross **8.750 nghìn** và **1 booking pending b07** gross **1.100 nghìn**. Có **5 khoản refund success** tổng **1.450 nghìn**, sau khi loại một webhook retry. Theo **ngày đặt**, gross tháng 11 là **4.300**, 01–14/12 là **5.550**; theo **ngày giao**, tương ứng **2.300/6.450**; theo **ngày hoàn tiền**, tương ứng **100/1.350**. Nếu gắn refund về cohort đặt, net tháng 11/12 là **3.200/5.200**, trong khi gắn về cohort giao là **2.000/5.300**; vì vậy không dùng một tên ‘doanh thu tháng’ cho cả ba bảng. Đây là các metric quản trị, không phải doanh thu kế toán, và giai đoạn 01–14/12 chưa đủ tháng hoặc cùng maturity để kết luận tăng trưởng hay tỷ lệ hoàn tiền đã cải thiện.”

## 24. Bài tập thực hành

Trừ nơi ghi rõ “**kịch bản độc lập**”, các bài dùng đúng **12 booking IDs và 6 refund receipts** ở mục 3, snapshot **15/12/2026 00:00+07**. Đơn vị số tiền là **nghìn VND**; mọi phép cộng trừ phải công bố **trục thời gian và đối tượng đếm**.

**Bài 1 — Định nghĩa.** Trong ứng dụng thuê chỗ ở, ba mốc `booked_at`, `delivered_at` và `refunded_at` trả lời ba câu hỏi nào?

**Bài 2 — Grain.** Có bao nhiêu booking IDs, booking paid, booking fulfilled, booking pending và booking cancelled-before-capture trong bảng A?

**Bài 3 — Refund retry.** Bảng B có bao nhiêu raw receipts và refund IDs logic? Vì sao không đếm r06 lần nữa?

**Bài 4 — Dedup sai.** Vì sao không được dedup refunds chỉ theo `booking_id` trong hệ thống cho phép nhiều refund thành công một đơn?

**Bài 5 — Tổng gross.** Tính gross booked và gross fulfilled; chênh lệch bao nhiêu và thuộc booking nào?

**Bài 6 — Refund tổng.** Tính refund amount sau dedup; nếu cộng raw receipts sẽ sai bao nhiêu?

**Bài 7 — Booked theo tháng.** Liệt kê các booking paid được đặt tháng 11/01–14/12 và tính tổng gross mỗi nhóm.

**Bài 8 — Fulfilled theo tháng.** Liệt kê các booking hoàn thành tháng 11/01–14/12 và tính gross mỗi nhóm.

**Bài 9 — Refund event.** Tính refund amount theo ngày success ở tháng 11 và 01–14/12.

**Bài 10 — Net payment.** Tính net payment activity tháng 11 và 01–14/12, giải thích vì sao đây không tự là doanh thu kế toán.

**Bài 11 — Net booking cohort.** Phân bổ năm refund về tháng `booked_at` của booking gốc; tính net booked cohort hai kỳ.

**Bài 12 — Net delivery cohort.** Phân bổ năm refund về tháng `delivered_at`; tính net fulfilled cohort hai kỳ.

**Bài 13 — Cross-period matrix.** Có bao nhiêu refund **phát sinh tháng 12** nhưng **thuộc booking đặt tháng 11**? Giá trị bao nhiêu?

**Bài 14 — Ngày 06/12.** Gross booking, gross fulfilled và refund là bao nhiêu; net payment activity bằng mấy? Có nên clip giá trị âm không?

**Bài 15 — Ngày 02/12.** Vì sao giá trị giao dịch vụ là 1.200 nhưng gross capture cùng ngày bằng 0?

**Bài 16 — Refunded booking counts.** Số booking được refund tại as-of của hai booking cohorts? Có thể dùng 60%/33,33% để kết luận chất lượng không?

**Bài 17 — Lag.** Tính số ngày từ booking tới fulfillment và từ fulfillment tới refund của b01 và b03.

**Bài 18 — Cửa sổ.** Vì sao không so trực tiếp 01–14/12 với toàn tháng 11 để báo tăng trưởng?

**Bài 19 — Đối soát.** Chứng minh `Net paid-booking 8.400−Net fulfilled 7.300=1.100` trong bộ dữ liệu, và nêu khi nào bridge này không còn đúng.

**Bài 20 — Event time vs ingestion time (kịch bản độc lập).** Một refund effective 14/12 chỉ ingest 16/12. Snapshot as-known 15/12 và bản restated khác nhau thế nào?

**Bài 21 — Marketplace fees (kịch bản độc lập).** Nếu giá trị booking gross 1.000 nhưng nền tảng chỉ có quyền nhận phí 10%, có được gọi 1.000 là revenue của nền tảng không?

**Bài 22 — SQL QA.** Nêu ít nhất sáu kiểm tra giúp phát hiện duplicate, status conflict, timezone, missing bookings, refund orphan và cost/money mismatch.

**Bài 23 — Báo cáo.** Viết 5–7 câu cho PM giải thích booked gross, fulfilled gross, refund event, pending booking và cách phân bổ refund qua ba trục ngày.

**Bài 24 — Thiết kế sản phẩm dữ liệu.** Đề xuất tên cột và metadata tối thiểu cho dashboard có cả `booked_at`, `delivered_at`, `refunded_at`, kèm cảnh báo maturity/accounting.

## 25. Đáp án và gợi ý tự đối chiếu

1. Ngày đặt đo **đơn paid mới**, ngày giao đo **dịch vụ hoàn thành**, ngày refund đo **hoàn tiền success**. Cùng booking có thể trải qua cả ba thời điểm.
2. **12 IDs**, **11 paid**, **10 fulfilled**, **1 paid pending b07**, **1 cancelled-before-capture b11**.
3. **6 raw receipts, 5 refund IDs**. r02 và r06 cùng `f02` và payload, nên chỉ một refund success logic.
4. Một booking có thể có **hai refund_ids khác nhau** hợp lệ; dedup theo booking ID sẽ **bỏ sót tiền hoàn**.
5. Gross booked **9.850**, fulfilled **8.750**; chênh **1.100** của **b07 pending**.
6. Refund success sau dedup `200+800+100+300+50=\boxed{1.450}`. Cộng raw thành **2.250**, sai **+800**.
7. Tháng 11: b01,b02,b03,b04,b08 → **4.300**; 01–14/12: b05,b06,b07,b09,b10,b12 → **5.550**.
8. Tháng 11: b01,b04,b08 → **2.300**; 01–14/12: b02,b03,b05,b06,b09,b10,b12 → **6.450**.
9. Refund event tháng 11 **100** (f03); tháng 12 **1.350** (f01,f02,f04,f05).
10. Tháng 11 `4.300−100=\boxed{4.200}`; tháng 12 `5.550−1.350=\boxed{4.200}`. Đây là **net payment activity proxy**, không đánh giá nghĩa vụ thực hiện hoặc settlement/fee accounting.
11. Refund gắn booking tháng 11: b01 200 + b03 800 + b04 100 = **1.100**, net `4.300−1.100=\boxed{3.200}`. Booking tháng 12 refund b05 300+b09 50 = **350**, net `5.550−350=\boxed{5.200}`.
12. Refund gắn delivery tháng 11: b01 200+b04 100 = **300**, net `2.300−300=\boxed{2.000}`. Delivery tháng 12: b03 800+b05 300+b09 50 = **1.150**, net `6.450−1.150=\boxed{5.300}`.
13. **Hai refund IDs f01 và f02** phát sinh tháng 12 cho booking đặt tháng 11, tổng **1.000**. (f03 của cùng booking cohort refund tháng 11 thêm 100.)
14. Ngày 06/12 booked gross **0**, fulfilled gross **0**, refund **800** của f02, net payment **−800**. Không clip về 0 nếu contract cho dòng âm.
15. b02 được booked/capture **26/11**, giao **02/12**; ngày 02/12 không phát sinh capture mới. Ba đồng hồ khác nhau.
16. Booking tháng 11 **3/5=60%** có refund tại cutoff, tháng 12 **2/6≈33,33%**. **Không** kết luận chất lượng vì cohort có tuổi theo dõi khác.
17. b01 đặt→giao **9 ngày**, giao→refund **5 ngày**; b03 đặt→giao **6 ngày**, giao→refund **2 ngày**.
18. November đủ 30 ngày, December chỉ có 14 ngày; khác weekday mix, seasonality và maturity. Cần windows cùng thời lượng/định nghĩa.
19. `8.400−7.300=\boxed{1.100}` của b07 captured chưa giao. Nếu có opening backlog, booking giao từ tháng trước, refund trước giao, delivery một phần hay hủy sau capture, bridge cần thêm dòng trạng thái.
20. **As-known 15/12** chưa thấy refund ingest 16/12; bản **restated** được phép gắn về event date 14/12 nhưng phải ghi version/time và không giả đây là số đã biết 15/12.
21. **Không.** Gross booking là tiền thuê; phí nền tảng theo giả định là **100 nghìn**, còn ghi nhận doanh thu thực phụ thuộc hợp đồng, principal/agent, tax, refund và delivery.
22. Ví dụ: booking_id unique, refund_id unique theo ledger, refund status success as-of, booking exists, `delivered_at≥booked_at`, timestamps timezone đúng, refund amount/money currency hợp lệ, không missing ingestion, cancellation pre-capture không cộng, prior-history completeness.
23. Bản đạt phải nêu **11 paid gross9.850**, **10 fulfilled gross8.750**, b07 pending1.100, **5 refund1.450**, monthly booked **4.300/5.550**, delivered **2.300/6.450**, refund events **100/1.350**, và gắn refund về booking/delivery cho cohort net khác nhau; không tự gọi là revenue.
24. Đề xuất các trường `event_clock_type`, `booking_id`, `refund_id`, `local_date`, `value_k_vnd`, `status_asof`, `data_snapshot_asof`, `refund_policy_version`, `cohort_month`, `is_mature` và nhãn **management value ≠ recognized revenue**.

## 26. Ghi nhớ

- **Ngày đặt, ngày giao và ngày hoàn tiền là ba trục thời gian khác nhau**. Hãy ghi rõ `booked_at`, `delivered_at`, `refunded_at`, timezone, status policy, snapshot và grain trước khi tính.
- Trong bộ giả định có **12 bookings**, **11 paid**, **10 fulfilled**, **1 paid pending**, **1 cancelled before capture** và **5 refund IDs success** sau khi loại một retry.
- **Booked gross = 9.850 nghìn VND**, **fulfilled gross = 8.750**, **refund = 1.450**. Net paid-booking as-of **8.400**, net fulfilled-booking **7.300**; chênh **1.100** là b07 chưa giao.
- Theo **ngày đặt**, gross 11/12 lần lượt **4.300/5.550**; theo **ngày giao** **2.300/6.450**; theo **ngày hoàn tiền** **100/1.350**. Tháng 12 chỉ có 14 ngày, **không** so trực tiếp với tháng 11 trọn tháng để gọi tăng trưởng.
- Refund có thể phân kỳ theo ngày event **100/1.350**, gắn về booking month **1.100/350**, hoặc delivery month **300/1.150**. **Cùng một refund được tính đúng một lần trong từng góc nhìn**, không cộng các tổng lại.
- **Net payment activity** và **cohort net** là những phân tích vận hành riêng; **không tự là doanh thu kế toán** hoặc cash settlement thực tế. Đặc biệt trong marketplace, GMV không tự bằng platform revenue.
- **Dữ liệu đến muộn, booking trước window, refund trước giao, nhiều refunds/booking và cohort maturity** có thể khiến các bridge đơn giản không còn đúng. Dùng full history, event effective time, as-of ledger, date spine, dedup và QA trước khi kết luận.
- Khi trình bày kết quả, giữ **tên metric rõ, đơn vị tiền, event clock, mẫu số, độ trưởng thành và giới hạn diễn giải** — như vậy phân tích mới hỗ trợ quyết định có căn cứ.





