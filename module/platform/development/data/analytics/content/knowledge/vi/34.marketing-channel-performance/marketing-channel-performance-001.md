# Nối dữ liệu quảng cáo, lượt truy cập, khách tiềm năng và giao dịch

Một báo cáo quảng cáo hiển thị **1.900.000 VND chi tiêu**, **48 lượt nhấp** và **8.500 lần hiển thị**. Một báo cáo web ghi **47 phiên truy cập**, CRM có **14 khách tiềm năng (lead)**, còn hệ thống giao dịch cho biết có **9 đơn đã xác nhận**. Có thể chia tổng chi phí cho 9 đơn và công bố ngay “chi phí có được giao dịch là 211.111 VND” không?

**Không.** Hai đơn trong chín đơn không đủ điều kiện ghi nhận cho tập lead của chiến dịch trong cửa sổ 30 ngày: một đơn xảy ra **33 ngày sau lead**, đơn kia **không có liên kết lead đáng tin**. Sau khi nối đúng dữ liệu và chốt quy tắc phân bổ, ví dụ chỉ có **7 đơn được quy về lead trong 30 ngày**, trong đó **6 đơn thuộc kênh quảng cáo trả phí** và **1 đơn thuộc direct**. Chi phí quảng cáo **1,9 triệu VND** chỉ nên chia cho **sáu đơn được gắn với ba kênh trả phí** nếu đang tính *cost per attributed paid booking*; kết quả là khoảng **316.667 VND/đơn**, không phải chi phí có thêm khách hàng mới do quảng cáo.

Bài thuộc chương **Hiệu quả kênh marketing**, module **DATA_ANALYTICS**. Ta sẽ chuyển một câu hỏi kinh doanh thành kế hoạch nối nguồn quảng cáo, website/app, CRM và booking ledger bằng Python/pandas, bảo toàn **đơn vị từng bảng (*grain*)**, thiết kế **attribution contract**, kiểm tra đối soát và trình bày chỉ số mà không nhầm **tương quan/attribution** với **tác động nhân quả**.

**Tất cả campaign, khách, lead, giao dịch, chi phí và ngày giờ là số liệu giả định phục vụ học tập**, không phải dữ liệu thực của doanh nghiệp. Mã Python để người học thực hành; ở lượt biên soạn Markdown này **không thực thi Python, không chạy Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện bốn cấp dữ liệu: **campaign-day**, **session**, **lead** và **booking/order**.
2. Xác định **source of truth** cho spend/click, web visit, lead và trạng thái giao dịch.
3. Viết sơ đồ khóa nối: `campaign_id + date`, `session_id`, `lead_id`, `order_id` và `user_id`.
4. Hiểu vì sao **user ID không tự là khóa đúng** để nối một lead với một booking.
5. Thiết lập bộ quy tắc **UTM, campaign canonical mapping, timezone và consent/identity**.
6. Chọn **mốc tạo lead**, cửa sổ chuyển đổi **30 ngày**, trạng thái booking và biên thời gian.
7. Xử lý **many-to-many joins**, chống nhân bản spend hoặc booking khi ghép dữ liệu.
8. Dedupe retry và phân biệt event log với **lead/order nghiệp vụ duy nhất**.
9. Nối lead với **landing session** rồi nối booking với lead bằng business key đáng tin.
10. Báo những booking **unattributed**, ngoài cửa sổ và không đủ điều kiện; không âm thầm loại khỏi bảng QA.
11. Đánh giá chất lượng luồng **impression → click → session → lead → converted lead/booking** với mẫu số riêng.
12. Tính **CTR, CPC, CPM, sessions/clicks, lead/session, CPL, booking CPA proxy, net booked value / ad spend**.
13. Biết khi nào **ROAS không xác định** (không có chi tiêu được ghi) và vì sao **net booking value không phải revenue/profit của nền tảng**.
14. So **số booking**, **số lead có chuyển đổi**, **số session chuyển đổi** và **số user mua**.
15. Kiểm tra **lead maturity**, ingestion watermark, UTM bị mất, hủy/hoàn tiền và trễ booking.
16. Phân tích độ nhạy với các cửa sổ **7/30/35 ngày** và mô hình attribution khác.
17. Hiểu **last-touch, first-touch, direct lead-link và multi-touch** trả lời những estimand khác nhau.
18. Đưa khuyến nghị có căn cứ về **theo dõi dữ liệu hoặc kiểm định incrementality**, không coi dashboard phân bổ là bằng chứng quảng cáo gây ra đơn hàng.

## 2. Chuyển câu hỏi marketing thành hợp đồng phân tích

**Câu hỏi minh họa:** “Trong hai ngày chạy ba campaign trả phí, kênh nào tạo nhiều phiên, lead và booking hợp lệ **trong 30 ngày từ lúc tạo lead**, chi phí và giá trị giao dịch gắn với từng kênh là bao nhiêu?”

### 2.1. Phạm vi và mốc thời gian

| Thuộc tính | Quy định bài học | Diễn giải |
| --- | --- | --- |
| **Campaign cohort** | 01/11 và 02/11/2026 theo **UTC** | Hai ngày nguồn media và session |
| **Snapshot đối soát** | **15/12/2026 00:00 UTC** | Chỉ giao dịch/sự kiện trước mốc này |
| **Lead anchor** | `lead_created_at_utc` | Bắt đầu cửa sổ booking |
| **Conversion window chính** | \(0<t_{booking}-t_{lead}\le30\) ngày | Booking sau lead, gồm đúng biên +30d |
| **Độ trưởng thành lead** | `lead_created_at + 30d <= as_of` | Mọi lead trong ví dụ đều đủ |
| **Nguồn booking** | Backend `status="confirmed"` | Loại pending/cancelled |
| **Giá trị giao dịch** | `paid_vnd - refunded_vnd` | Net booked value sau hoàn đã biết |
| **Attribution contract** | **Booking → lead_id → session_id → touch_key** | *Lead-origin single touch*, không phải multi-touch |
| **Kênh có chi phí media** | paid_search, paid_social, display | Ba campaign có spend từ ad platform |
| **Kênh không có chi phí media tại bảng ads** | direct | Chi phí/ROAS **NA**, không coi chi phí kinh tế bằng 0 |
| **Đơn vị bảng kết quả** | Một hàng **touch_key/campaign** | Tổng hợp sau khi khóa mọi quan hệ |

Bài cố ý dùng **lead-origin attribution**: booking được ghi về **session tạo ra lead**, không tự về click cuối cùng trước khi đặt, không nhất thiết là kênh tạo khách hàng mới. Nếu business muốn *last paid click*, *first acquisition touch*, *multi-touch credits* hoặc *incremental lift*, cần một estimand và dữ liệu khác.

### 2.2. Các bảng có grain khác nhau

| Bảng | Một hàng gốc | Khóa duy nhất | Khóa/đặc trưng cần nối |
| --- | --- | --- | --- |
| `ad_daily` | **Campaign × ngày × nền tảng** | `platform, campaign_id, day_utc` | spend, impressions, ad_clicks |
| `sessions` | **Một web/app session** | `session_id` | `touch_key, campaign_id, day_utc, session_at` |
| `leads` | **Một lead hợp lệ** | `lead_id` | `session_id, user_id, lead_created_at` |
| `booking_ledger` | **Một booking/order logic** | `order_id` | `lead_id, user_id, confirmed_at, status, money` |
| `channel_report` | **Một touch_key** | `touch_key` | Chỉ số đã **tổng hợp ở đúng grain** |

Một campaign trong một ngày có **nhiều session**; một session có thể có **nhiều sự kiện** và thậm chí nhiều lead; một user có thể tạo **nhiều lead** ở những session khác nhau và nhiều booking. Vì vậy **không thể dùng `user_id` làm khóa nối duy nhất của mọi bảng**, cũng không thể tùy ý nhân các hàng với nhau.

### 2.3. Sơ đồ luồng dữ liệu

~~~text
AD PLATFORM                                 WEB / APP
ad_daily                                    sessions
(platform, campaign_id, date)               (session_id, touch_key, date)
     | spend / impression / click                 |
     |                                            | 1 session -> 0..N leads
     |                                            v
     |                                        CRM / LEAD SERVICE
     |                                        leads (lead_id, session_id)
     |                                            |
     |                                            | 1 lead -> 0..N bookings
     |                                            v
     |                                        BOOKING BACKEND
     |                                        orders (order_id, lead_id)
     |                                            |
     +----> GROUP BY campaign/date or touch <-----+ (đã attribution)
                         |
                         v
                  CHANNEL REPORT
          metrics / quality / exclusions
~~~

**Quy tắc sống còn:** tổng hợp chi phí media **trước** khi nối với bảng có nhiều session/lead/booking. Chi phí một campaign-day được báo **một lần**, không được lặp lại cho từng session rồi cộng ngược.

## 3. Bản chất của năm loại con số trong phễu marketing

| Lớp | Chỉ số | Nguồn | Ý nghĩa và cảnh báo |
| --- | --- | --- | --- |
| Quảng cáo | **Impressions** | Ad platform | Số lần quảng cáo được ghi nhận hiển thị, không bằng số người duy nhất |
| Quảng cáo | **Clicks** | Ad platform | Số click theo quy tắc nền tảng, không nhất thiết bằng session |
| Truy cập | **Sessions** | Web analytics | Phiên theo sessionization, consent và SDK; click có thể không tạo session |
| Khách tiềm năng | **Leads** | CRM | Lead logic độc nhất, có thể một user tạo nhiều lead |
| Chuyển đổi | **Converted leads / booked sessions / bookings** | Join CRM + booking ledger | Ba đơn vị khác nhau, cần đặt tên chính xác |
| Giá trị | **Net booked value** | Booking ledger | Giá trị giao dịch sau hoàn; không phải lợi nhuận hoặc phần phí thuộc về nền tảng |

Ví dụ một user nhấp quảng cáo hai lần, tạo một session và điền hai form lead có thể được đếm **2 clicks, 1 session, 2 leads, 0–n booking**. Trong thực tế, tỷ lệ **sessions/clicks** không luôn ≤100% vì một click có thể tạo nhiều session theo quy tắc, click và session có phạm vi tracking khác nhau, hoặc nền tảng ghi click không khớp click ID. Nó là **tỷ số đối soát**, không mặc nhiên là một *conversion probability*.

## 4. Dữ liệu giả định: ba campaign trả phí và direct

### 4.1. Media spend trong hai ngày

| Campaign / kênh | Ngày UTC | Spend (VND) | Impressions | Ad clicks |
| --- | --- | ---: | ---: | ---: |
| **PS-A / paid_search** | 01/11 | 600.000 | 1.200 | 12 |
| PS-A | 02/11 | 400.000 | 800 | 8 |
| **SO-B / paid_social** | 01/11 | 400.000 | 2.400 | 10 |
| SO-B | 02/11 | 300.000 | 1.600 | 8 |
| **DI-C / display** | 01/11 | 120.000 | 1.500 | 6 |
| DI-C | 02/11 | 80.000 | 1.000 | 4 |
| **Tổng trả phí** | | **1.900.000** | **8.500** | **48** |

Bảng ads **không có hàng direct**, nhưng điều đó chỉ nghĩa **không có chi tiêu media tương ứng trong bảng này**. Không tự kết luận direct thật sự có **zero total marketing cost**.

### 4.2. Số session đo được theo campaign

| Touch | Session ngày 01/11 | Session ngày 02/11 | Tổng session |
| --- | ---: | ---: | ---: |
| **PS-A** | 11 | 7 | **18** |
| **SO-B** | 9 | 7 | **16** |
| **DI-C** | 5 | 4 | **9** |
| **DIRECT** | 2 | 2 | **4** |
| **Tổng** | **27** | **20** | **47** |

Có **43 paid sessions** so với **48 ad clicks**. Tỷ số 43/48≈**89,58%** chỉ là kiểm tra độ phù hợp giữa hai **hệ đếm khác nhau**; không đủ để khẳng định chính xác “5 clicks thất lạc”. Muốn đối soát click→session từng sự kiện cần **click_id/link token, consent, bot filters, redirect tracking và đồng bộ timezone**.

### 4.3. Các lead logic và khóa session

| Lead | Session nguồn | User | Touch |
| --- | --- | --- | --- |
| L01 | P001 | u01 | PS-A |
| L02 | P002 | u02 | PS-A |
| L03 | P003 | u03 | PS-A |
| L04 | P012 | u04 | PS-A |
| L05 | P013 | u05 | PS-A |
| L06 | S001 | **u01** | SO-B |
| L07 | S002 | u06 | SO-B |
| L08 | S010 | u07 | SO-B |
| L09 | S011 | u08 | SO-B |
| L10 | D001 | u09 | DI-C |
| L11 | D002 | u10 | DI-C |
| L12 | D006 | u11 | DI-C |
| L13 | O001 | **u02** | DIRECT |
| L14 | O003 | u12 | DIRECT |
| **Tổng** | **14 session có lead** | **12 user duy nhất** | **14 leads** |

**u01** tạo hai lead khác nhau ở PS-A và SO-B; **u02** tạo một lead paid search và một lead direct. Đây là lý do **14 leads không phải 14 khách mới duy nhất**. Trong ví dụ, lead được ghi **15 phút sau session** đã liên kết, cùng verified user ID; lead ID là business key dùng nối booking.

Ngoài 14 lead, raw CRM có **một log retry của L03** cùng `lead_id`. Vì vậy **15 raw lead rows → 14 canonical leads**. Không dùng số row CRM thô làm mẫu số CPL.

### 4.4. Booking ledger và điều kiện phân bổ

| Booking | Lead ID | User | Ngày confirmed | Paid VND | Refund VND | Có tính trong 30d lead-origin? |
| --- | --- | --- | --- | ---: | ---: | --- |
| **B01** | L01 | u01 | 03/11 | 3.000.000 | 0 | **Có — PS-A** |
| **B02** | L03 | u03 | 05/11 | 2.000.000 | 0 | **Có — PS-A** |
| **B03** | L05 | u05 | 20/11 | 4.000.000 | 0 | **Có — PS-A** |
| **B04** | L08 | u07 | 07/11 | 2.500.000 | **500.000** | **Có — SO-B; net 2m** |
| **B05** | L11 | u10 | 16/11 | 1.500.000 | 0 | **Có — DI-C** |
| **B06** | L14 | u12 | 11/11 | 1.000.000 | 0 | **Có — DIRECT** |
| **B07** | L06 | **u01** | 26/11 | 1.500.000 | 0 | **Có — SO-B** |
| **B08** | L04 | u04 | 05/12 | 2.000.000 | 0 | **Không — sau lead ~33 ngày** |
| **B09** | L09 | u08 | 10/11 | 900.000 | 900.000 | **Không — cancelled** |
| **B10** | L10 | u09 | 08/11 | 0 | 0 | **Không — pending** |
| **B11** | **Thiếu lead ID** | u04 | 08/11 | 700.000 | 0 | **Không — unattributed** |

Trong bảng này có **11 order nghiệp vụ**; raw có thêm **một retry của B02** ⇒ **12 raw order rows → 11 canonical orders**. Trong 11 có **9 confirmed**, 1 cancelled, 1 pending. Trong 9 confirmed:

- **7 booking** có **lead_id hợp lệ, user trùng khớp và trong 30 ngày**.
- **B08** có lead liên kết nhưng **vượt 30 ngày**.
- **B11** là confirmed nhưng **không có lead_id**, nên **không được đoán nguồn từ user_id**.

u01 có **hai booking thuộc hai lead khác nhau**; sau attribution là **hai booking** ở hai kênh nhưng chỉ **một buyer duy nhất**.

### 4.5. Tổng booking value và giới hạn thuật ngữ

Bảy booking trong cửa sổ có tổng:

\[
\sum \text{paid}=15.500.000\ \text{VND},
\quad
\sum \text{refund}=500.000\ \text{VND},
\]

\[
\boxed{
\text{Net booked value 30d}
=15.000.000\ \text{VND}.
}
\]

Trong đó **14.000.000 VND** gắn với kênh trả phí và **1.000.000 VND** gắn với direct. Đây là **giá trị giao dịch được phân bổ theo contract**, không phải doanh thu thuần mà nền tảng được hưởng hoặc lợi nhuận. Thiếu dữ liệu **commission/take rate, phí giao dịch, chi phí vận hành, thuế, hủy/chargeback phát sinh sau ngày chốt** nên không suy ROAS dựa trên *platform revenue* hoặc incremental profit.

## 5. Lỗi join dễ gây thiệt hại nhất: nhân chi phí theo số session

Giả sử bảng ads có một dòng **PS-A ngày 01/11** với spend **600.000 VND** và bảng session có **11 phiên PS-A cùng ngày**. Nếu thực hiện join trực tiếp:

~~~sql
-- SAI CHO MỤC ĐÍCH CỘNG SPEND!
SELECT a.campaign_id, SUM(a.spend_vnd) AS wrong_spend
FROM ad_daily a
JOIN sessions s
  ON a.campaign_id = s.campaign_id
 AND a.day_utc = s.day_utc
GROUP BY a.campaign_id;
~~~

Một dòng spend 600.000 được lặp **11 lần**. Ngày 02/11 lặp 400.000 **7 lần**.

\[
\text{PS-A spend sai}
=600.000\times11+400.000\times7
=\boxed{9.400.000\text{ VND}},
\]

trong khi spend đúng PS-A chỉ **1.000.000 VND**.

Tương tự, join trực tiếp tạo:

- SO-B sai: \(400.000\times9+300.000\times7=\boxed{5.700.000}\).
- DI-C sai: \(120.000\times5+80.000\times4=\boxed{920.000}\).
- **Tổng spend sai: 16.020.000 VND**, thay vì đúng **1.900.000 VND**.

**Nguyên nhân:** *fanout* từ quan hệ campaign-day (1) → session (N). Nếu bảng tiếp tục join lead rồi booking, số nhân có thể phình thêm.

### 5.1. Cách đúng: aggregate từng bảng rồi join

~~~sql
-- SQL minh họa; tên bảng/cột giống contract bài.
WITH ad_by_campaign AS (
    SELECT campaign_id AS touch_key,
           SUM(spend_vnd) AS spend_vnd,
           SUM(impressions) AS impressions,
           SUM(ad_clicks) AS ad_clicks
    FROM ad_daily
    GROUP BY campaign_id
),
sessions_by_touch AS (
    SELECT touch_key,
           COUNT(DISTINCT session_id) AS sessions
    FROM sessions
    GROUP BY touch_key
),
leads_by_touch AS (
    SELECT s.touch_key,
           COUNT(DISTINCT l.lead_id) AS leads
    FROM canonical_leads l
    JOIN sessions s ON l.session_id = s.session_id
    GROUP BY s.touch_key
)
SELECT s.touch_key, a.spend_vnd, a.impressions,
       a.ad_clicks, s.sessions, COALESCE(l.leads,0) AS leads
FROM sessions_by_touch s
LEFT JOIN ad_by_campaign a ON s.touch_key=a.touch_key
LEFT JOIN leads_by_touch l ON s.touch_key=l.touch_key;
~~~

Booking attribution phải được tính **ở một nhánh riêng**, chọn đúng booking/order hợp lệ trong cửa sổ, rồi **aggregate** theo touch trước khi nhập vào báo cáo. Không sum một metric đã được nhân theo row-level join.

### 5.2. Khóa user không đủ để gán booking về campaign

Với u01:

| Lead | Touch | Booking liên kết |
| --- | --- | --- |
| **L01** | PS-A | **B01** |
| **L06** | SO-B | **B07** |

Nếu join `leads.user_id = bookings.user_id`, mỗi lead sẽ khớp với **cả B01 và B07**, tạo **4 cặp** thay vì hai liên kết đúng. Kết quả booking và value theo kênh đều có thể bị nhân đôi hoặc gán sai.

Tương tự, B11 thuộc u04 nhưng **không có lead ID**. Nếu gán B11 về L04 chỉ vì cùng user, dashboard sẽ biến **“chưa biết nguồn” thành “PS-A”** mà không có bằng chứng.

**Ưu tiên:** dùng quan hệ nghiệp vụ `order.lead_id` (hoặc `checkout_attempt_id` liên kết tới lead) nếu đã được xác minh; các phương pháp attribution thời gian/click path khác phải có **quy tắc riêng và chất lượng identity**.

## 6. Định nghĩa chỉ số kênh và mẫu số

### 6.1. Từ ad platform

Với \(I\) impressions, \(K\) ad clicks và \(S\) media spend:

\[
\boxed{
CTR=\frac{K}{I},\qquad
CPC=\frac{S}{K},\qquad
CPM=\frac{1000S}{I}.
}
\]

- CTR là tỷ lệ nhấp **trên impression**, không phải tỷ lệ user nhấp.
- CPC chỉ xác định khi \(K>0\).
- CPM chỉ xác định khi \(I>0\).
- Khi nền tảng thiếu impression/click, nên dùng **NA/undefined**, không ngầm điền 0 rồi công bố CTR=0%.

### 6.2. Từ sessions và leads

Gọi \(V\) là sessions đo được, \(L\) là leads logic, \(Q\) là **số lead có ≥1 booking hợp lệ trong cửa sổ**, \(B\) là **số booking hợp lệ gắn lead**, \(W\) là giá trị net booked đã attributed.

\[
\text{Lead per session}=\frac{L}{V};
\quad
\text{Lead-to-booked-lead rate}=\frac{Q}{L}.
\]

**Vì nhiều lead có thể phát sinh trong một session**, \(L/V\) là tỷ số *leads per session*, có thể >100% trong hệ thống thật, **không tự là tỷ lệ session chuyển đổi**. Nếu cần session conversion thực sự:

\[
\boxed{
\text{Session→lead rate}
=\frac{\#\{\text{session có ≥1 lead}\}}{\#\{\text{session}\}}.
}
\]

Tương tự:

\[
\boxed{
\text{Session→booking rate}
=\frac{\#\{\text{session có ≥1 lead được gắn booking hợp lệ}\}}{V}.
}
\]

Trong dữ liệu minh họa mỗi session có **tối đa một lead** và mỗi lead gắn **tối đa một booking trong 30 ngày**, nên một số tỷ lệ trùng nhau. Đây là tính chất **của ví dụ**, không phải chân lý chung.

### 6.3. Chi phí và giá trị giao dịch theo kênh

Với paid spend \(S>0\):

\[
\boxed{
CPL=\frac{S}{L},\qquad
\text{Cost per attributed booking}=\frac{S}{B},
\qquad
\text{Attributed net booking value/spend}=\frac{W}{S}.
}
\]

Trong dashboard, cột cuối có thể được đặt tên **“ROAS proxy trên net booked value”**, nhưng phải chú thích:

- Đây là **booking value được phân bổ**, không phải **revenue của nền tảng**.
- **Attribution không cho biết incrementality**: có khách có thể vẫn đặt không cần quảng cáo.
- Người mua có **nhiều booking** và khác campaign, nên spend/booking **không đồng nghĩa CAC**.
- Direct không có media spend ghi trong bảng ads: **CPL, CPA, ROAS=NA**, không phải 0 hay vô hạn.

**CAC đúng nghĩa** cần định nghĩa khách hàng mới, chi phí liên quan và phạm vi phân bổ; **cost per attributed booking** đo một đối tượng khác.

## 7. Tính tay kết quả theo campaign

Sau khi nối campaign→session→lead→booking bằng business keys, bảng tổng hợp chính:

| Touch | Spend VND | Clicks | Sessions | Leads | Converted leads | Bookings 30d | Net booked VND |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **PS-A / search** | **1.000.000** | 20 | **18** | **5** | **3** | **3** | **9.000.000** |
| **SO-B / social** | **700.000** | 18 | **16** | **4** | **2** | **2** | **3.500.000** |
| **DI-C / display** | **200.000** | 10 | **9** | **3** | **1** | **1** | **1.500.000** |
| **DIRECT** | **NA** | NA | **4** | **2** | **1** | **1** | **1.000.000** |
| **Tổng paid** | **1.900.000** | **48** | **43** | **12** | **6** | **6** | **14.000.000** |
| **Tổng các touch** | **Không gộp spend direct là 0** | 48 paid | **47** | **14** | **7** | **7** | **15.000.000** |

**Không cộng trực tiếp hàng “Tổng paid” với hàng “Tổng các touch”**; đó là hai scope khác nhau. Tỷ lệ giữa paid clicks và tất cả sessions cũng sai phạm vi; muốn ratio đối soát phải lấy **paid sessions / paid clicks**.

### 7.1. Phân tích hiệu suất trả phí

| Chỉ số | PS-A | SO-B | DI-C |
| --- | ---: | ---: | ---: |
| Impressions | 2.000 | 4.000 | 2.500 |
| Clicks | 20 | 18 | 10 |
| **CTR** | **1,00%** | **0,45%** | **0,40%** |
| **CPC** | **50.000** | **38.889** | **20.000** |
| Sessions / clicks | **90,00%** | **88,89%** | **90,00%** |
| Sessions có lead / sessions | **5/18=27,78%** | **4/16=25,00%** | **3/9=33,33%** |
| **CPL** | **200.000** | **175.000** | **66.667** |
| Lead→converted lead | **3/5=60,00%** | **2/4=50,00%** | **1/3=33,33%** |
| **Cost/attributed booking** | **333.333** | **350.000** | **200.000** |
| **Net booking value / ad spend** | **9,00×** | **5,00×** | **7,50×** |

Giá trị tiền/cost làm tròn đến VND. SO-B có CPL thấp hơn PS-A nhưng cost per attributed booking **cao hơn PS-A**, do lead-to-booked-lead rate khác nhau. DI-C có CPL thấp nhất trong ba paid channels, nhưng chỉ **3 leads và 1 booking**, nên tỷ lệ cực kỳ bất định.

ROAS proxy toàn paid:

\[
\boxed{
\frac{14.000.000}{1.900.000}
\approx7{,}37\times.
}
\]

Đây là **ratio giá trị giao dịch đã gán**, không phải lãi 7,37 lần vốn quảng cáo. Nếu phần doanh thu thực mà nền tảng hưởng chỉ là một tỷ lệ nhỏ của booking value, ROAS trên platform revenue sẽ hoàn toàn khác.

### 7.2. Đừng nhầm bookings với new buyers

Trong 30 ngày có **7 bookings** nhưng chỉ **6 user mua duy nhất**:

\[
\{u01,u03,u05,u07,u10,u12\}.
\]

Trong paid touch có **6 bookings** nhưng chỉ **5 user duy nhất**:

\[
\{u01,u03,u05,u07,u10\}.
\]

u01 đóng góp **hai paid bookings** ở hai campaign. Do đó:

\[
\frac{1.900.000}{6}\approx316.667
\quad\text{VND/paid attributed booking},
\]

\[
\frac{1.900.000}{5}=380.000
\quad\text{VND/unique paid attributed buyer}.
\]

Ngay cả con số thứ hai **không tự là CAC**, vì chưa biết năm buyer đã từng mua trước đó hay các chi phí acquiring customer khác. Cần phân biệt **conversion attribution** với **customer acquisition**.

## 8. Quy tắc gán nguồn và các lựa chọn thay thế

### 8.1. Contract bài: lead-origin single touch

Quy tắc của bài:

1. Booking đã confirmed, có `order_id` duy nhất.
2. Booking có `lead_id` ánh xạ tới **đúng một lead**.
3. `user_id` trên booking và lead **khớp**.
4. Booking xảy ra **sau lead**, không muộn hơn **30 ngày**.
5. Lead nối tới đúng một session bằng `session_id`.
6. Session có `touch_key` đã chuẩn hóa theo campaign mapping / direct.
7. Booking và giá trị net được ghi **về touch của session tạo lead**.

Đây là mô hình **single-touch theo nguồn lead**, không khẳng định người dùng chỉ có một tương tác quảng cáo. Nó thường dễ audit hơn một heuristic ghép theo user gần thời điểm booking.

### 8.2. First-touch, last-touch, multi-touch và incrementality

| Cách tiếp cận | Booking được ghi về đâu? | Khi phù hợp và giới hạn |
| --- | --- | --- |
| **Lead-origin (bài này)** | Session đã tạo lead được booking tham chiếu | Có business linkage; không biết các lần chạm khác |
| **First-touch** | Touch đầu theo identity/lookback đã chốt | Phân tích nguồn khám phá; phụ thuộc lịch sử tracking |
| **Last-touch** | Touch gần booking nhất trong rule | Thường thiên về kênh cuối phễu, kể cả brand/direct |
| **Last non-direct touch** | Bỏ qua direct theo quy tắc cụ thể | Cần nói rõ thứ tự/TTL; không mặc định chính xác |
| **Multi-touch** | Một booking chia phần credit giữa nhiều touch | Trọng số phụ thuộc mô hình; tổng credit nên bảo toàn |
| **Incrementality / holdout** | Chênh outcome khi có vs không có can thiệp | Hướng tới **causal lift**, khác attribution report |

**Không cộng full booking value cho mọi touch** trên user journey rồi gọi là tổng đóng góp, vì một booking sẽ bị nhân. Nếu multi-touch phân bổ fractional credit:

\[
\boxed{
\sum_{\text{eligible touches }j}w_{ij}=1
\quad\text{cho mỗi booking }i
}
\]

và giá trị được phân là \(w_{ij}V_i\). Những booking **không có touch hợp lệ** vẫn cần hàng unattributed hoặc policy loại trừ có audit.

### 8.3. Vì sao “click ID” hữu ích nhưng không đủ?

UTM giúp nhận diện kênh/campaign ở **session level**, còn click ID khi được ghi nhận và sử dụng hợp lệ có thể đối soát **ad click→landing session**. Tuy nhiên:

- redirect/trình duyệt có thể xóa tham số;
- consent và chính sách privacy hạn chế lưu/nối identifier;
- iOS/Android/Web có cơ chế đo lường khác nhau;
- click, session, lead, booking có thể nằm trên nhiều thiết bị/account;
- attribution của ad platform có thể **view-through**, modeled conversions và reporting windows khác CRM.

Vì vậy số chuyển đổi **do ad platform tự báo** không mặc định bằng **booking ledger confirmed** của doanh nghiệp. Phải đặt hai số cạnh nhau với nguồn và định nghĩa riêng, không “điều chỉnh” một bảng cho khớp tùy ý.

## 9. Thời gian: cohort cost, lead maturity và dữ liệu đến muộn

### 9.1. Chi phí xảy ra trước booking

Media cost phát sinh **01–02/11**, trong khi B03 booked **20/11**, B07 **26/11**, B08 **05/12**. Nếu dashboard tháng 11 chia **chi phí media tháng 11** cho **mọi booking tháng 11** mà không liên kết lead/campaign, nó đo một **calendar-period ratio**, khác với **cohort-attributed bookings** của hai ngày campaign.

Để so cohort marketing một cách nhất quán:

- neo cohort **ngày chi tiêu/campaign hoặc ngày lead**;
- chốt conversion horizon;
- đợi cohort **đủ thời gian chuyển đổi**;
- tách backlog booking từ cohort cũ;
- biết cost và booked value có thể thuộc **hai tháng lịch khác nhau**.

### 9.2. Maturity 30 ngày của 14 leads

Tất cả lead tạo ngày **01–02/11/2026**. Ngày chốt **15/12** vượt xa **01–02/12**, nên cohort đã có đủ cơ hội 30 ngày. Với cửa sổ 35 ngày cũng đã đủ tới **06–07/12**.

Ngược lại, nếu báo cáo được chạy ngày 10/11, lead ngày 02/11 mới có tám ngày theo dõi. Gọi tỷ lệ booked đến 10/11 là “30-day conversion” **không đúng**; phải gắn nhãn provisional hoặc dùng time-to-event theo giả định phù hợp.

### 9.3. Late events và hai đồng hồ

- **Event clock:** booking thật xảy ra ngày nào?
- **Ingestion clock:** booking đó đến warehouse ngày nào?

Ví dụ nếu B05 (event 16/11) chưa được nhập vào snapshot, **DI-C tạm thời có 0 booking** thay vì 1, khiến CPA bị ghi **NA** (mẫu số 0), ROAS proxy 0 và báo cáo paid chỉ còn 5 booking. Khi backfill B05, đây là **sửa dữ liệu**, không phải hiệu quả quảng cáo tăng đột biến.

Maturity về event time là **điều kiện cần** nhưng chưa đủ: phải có **watermark và data completeness** của CRM/booking ledger. Các chỉnh sửa sau cutoff (refund/chargeback, identity merge) cần snapshot policy và version.

### 9.4. Đổi cửa sổ là đổi kết quả

| Cửa sổ lead→booking | Booking có liên kết hợp lệ | Ghi chú |
| --- | ---: | --- |
| **7 ngày** | **3** | B01, B02, B04 |
| **30 ngày (chính)** | **7** | Thêm B03, B05, B06, B07 |
| **35 ngày** | **8** | Thêm B08 (ngoài 30, trong 35) |

Tất cả là **confirmed orders**, cùng policy user/lead/status, và **đã mature tại ngày chốt**. Sự khác biệt giữa 7/30/35 ngày không chứng minh sản phẩm thay đổi; nó đến từ **mở rộng horizon**. Không chọn 35 ngày chỉ vì hiệu suất ROAS trông đẹp hơn rồi giữ tên KPI “30-day conversion”.

## 10. Thực hành Python: nối bốn nguồn mà không nhân bản chi phí

Các ô sau dùng **pandas và NumPy** (thêm matplotlib ở phần trực quan), tự dựng dữ liệu ví dụ. Chạy **theo thứ tự** khi thực hành. Mã được soạn cho bài học và có assertion kỳ vọng; **chưa được thực thi trong lượt viết Markdown**.

### Ô 1 — Khai báo contract, ngày chốt và campaign mapping

~~~python
import numpy as np
import pandas as pd

AS_OF = pd.Timestamp("2026-12-15T00:00:00Z")
WINDOW_DAYS = 30
VERSION = "lead_origin_30d_2026_11_v1"

campaign_meta = {
    "PS-A": "paid_search",
    "SO-B": "paid_social",
    "DI-C": "display",
    "DIRECT": "direct",
}
paid_keys = ["PS-A", "SO-B", "DI-C"]
all_keys = paid_keys + ["DIRECT"]

assert len(set(all_keys)) == 4
assert WINDOW_DAYS == 30
assert AS_OF.tzinfo is not None

print("Snapshot:", AS_OF)
print("Contract:", VERSION)
print("Attribution: booking -> lead -> source session.")
~~~

**Mọi timestamp ở ví dụ đều UTC**. Ở production, cần kiểm tra campaign timezone của ad platform, đặc biệt khi tài khoản quảng cáo báo theo **timezone địa phương** thay vì UTC.

### Ô 2 — Dựng bảng quảng cáo ở grain campaign-day

~~~python
ad_specs = [
    # campaign, UTC day, spend, impressions, clicks
    ("PS-A", "2026-11-01", 600_000, 1_200, 12),
    ("PS-A", "2026-11-02", 400_000,   800,  8),
    ("SO-B", "2026-11-01", 400_000, 2_400, 10),
    ("SO-B", "2026-11-02", 300_000, 1_600,  8),
    ("DI-C", "2026-11-01", 120_000, 1_500,  6),
    ("DI-C", "2026-11-02",  80_000, 1_000,  4),
]

ads = pd.DataFrame(
    ad_specs,
    columns=[
        "touch_key", "day_text", "spend_vnd",
        "impressions", "ad_clicks",
    ],
)
ads["day_utc"] = pd.to_datetime(
    ads["day_text"], utc=True
)
ads["channel"] = ads["touch_key"].map(campaign_meta)

assert len(ads) == 6
assert not ads.duplicated(["touch_key", "day_utc"]).any()
assert int(ads["spend_vnd"].sum()) == 1_900_000
assert int(ads["impressions"].sum()) == 8_500
assert int(ads["ad_clicks"].sum()) == 48
assert ads["touch_key"].isin(paid_keys).all()

print(ads.to_string(index=False))
~~~

Trong hệ thống quảng cáo nhiều platform, khóa thực tế có thể là **`platform_id, account_id, campaign_id, day`**. Cùng chuỗi `campaign_id` trên hai hệ thống không nhất thiết chỉ cùng campaign; ví dụ gom một platform vì mục tiêu bài học.

### Ô 3 — Sinh session theo hai ngày, có direct

~~~python
session_plan = [
    # touch_key, ID prefix, number day1, number day2
    ("PS-A",   "P", 11, 7),
    ("SO-B",   "S",  9, 7),
    ("DI-C",   "D",  5, 4),
    ("DIRECT", "O",  2, 2),
]

session_rows = []
for touch_key, prefix, n_day1, n_day2 in session_plan:
    running = 0
    for day_text, n_session in [
        ("2026-11-01", n_day1),
        ("2026-11-02", n_day2),
    ]:
        day = pd.Timestamp(day_text, tz="UTC")
        for local_index in range(n_session):
            running += 1
            session_rows.append({
                "session_id": f"{prefix}{running:03d}",
                "touch_key": touch_key,
                "channel": campaign_meta[touch_key],
                "utm_campaign_id": (
                    touch_key if touch_key != "DIRECT" else None
                ),
                "day_utc": day,
                "session_at_utc": (
                    day + pd.Timedelta(
                        hours=10, minutes=local_index
                    )
                ),
            })

sessions = pd.DataFrame(session_rows)

assert len(sessions) == 47
assert sessions["session_id"].is_unique
assert sessions["touch_key"].value_counts().reindex(
    all_keys
).tolist() == [18, 16, 9, 4]

paid_sessions = sessions.loc[
    sessions["touch_key"].isin(paid_keys)
]
assert len(paid_sessions) == 43
assert sessions["session_at_utc"].lt(AS_OF).all()

print(sessions.groupby(["touch_key", "day_utc"]).size())
~~~

`DIRECT` là **touch label để group**, không phải campaign ID quảng cáo. Trong dữ liệu thật, không có UTM không tự chứng minh direct: có thể bị mất UTM do redirect, consent hoặc SDK, cần đặt nhóm **unknown/unattributed** riêng nếu không xác định được nguồn.

### Ô 4 — Tạo 14 lead và một retry trong CRM

~~~python
lead_specs = [
    ("L01", "P001", "u01"),
    ("L02", "P002", "u02"),
    ("L03", "P003", "u03"),
    ("L04", "P012", "u04"),
    ("L05", "P013", "u05"),
    ("L06", "S001", "u01"),
    ("L07", "S002", "u06"),
    ("L08", "S010", "u07"),
    ("L09", "S011", "u08"),
    ("L10", "D001", "u09"),
    ("L11", "D002", "u10"),
    ("L12", "D006", "u11"),
    ("L13", "O001", "u02"),
    ("L14", "O003", "u12"),
]

lead_frame = pd.DataFrame(
    lead_specs,
    columns=["lead_id", "session_id", "user_id"],
)
lead_frame = lead_frame.merge(
    sessions[[
        "session_id", "session_at_utc",
        "touch_key", "channel",
    ]],
    on="session_id",
    how="left",
    validate="many_to_one",
)
lead_frame["lead_created_at_utc"] = (
    lead_frame["session_at_utc"]
    + pd.Timedelta(minutes=15)
)
lead_frame["received_at_utc"] = (
    lead_frame["lead_created_at_utc"]
    + pd.Timedelta(minutes=1)
)

assert len(lead_frame) == 14
assert lead_frame["lead_id"].is_unique
assert lead_frame["session_at_utc"].notna().all()
assert lead_frame["user_id"].nunique() == 12

retry_lead = lead_frame.loc[
    lead_frame["lead_id"].eq("L03")
].copy()
retry_lead["received_at_utc"] += pd.Timedelta(
    minutes=30
)
raw_leads = pd.concat(
    [lead_frame, retry_lead], ignore_index=True
).sample(frac=1, random_state=34).reset_index(drop=True)

assert len(raw_leads) == 15
assert raw_leads["lead_id"].duplicated().sum() == 1

print("Raw lead events:", len(raw_leads))
~~~

**Trong ví dụ**, một lead được nối với **đúng một session nguồn** và có verified user ID. Sản phẩm thật có thể có lead đăng ký từ call center, offline hoặc app-to-web, cần mapping nguồn khác thay vì ép mọi lead vào session web giả định.

### Ô 5 — Dedupe leads, kiểm tra quan hệ và thời gian

~~~python
lead_payload_cols = [
    "session_id", "user_id", "lead_created_at_utc",
    "touch_key",
]
lead_variants = (
    raw_leads.groupby("lead_id")[lead_payload_cols]
    .nunique(dropna=False)
)
assert lead_variants.le(1).all().all()

leads = (
    raw_leads.sort_values(
        ["received_at_utc", "lead_id"],
        kind="mergesort",
    )
    .drop_duplicates("lead_id", keep="first")
    .reset_index(drop=True)
)

assert len(leads) == 14
assert leads["lead_id"].is_unique
assert leads["session_id"].isin(
    sessions["session_id"]
).all()
assert leads["lead_created_at_utc"].gt(
    leads["session_at_utc"]
).all()
assert leads["lead_created_at_utc"].lt(AS_OF).all()

lead_counts = (
    leads.groupby("touch_key")["lead_id"]
    .nunique().reindex(all_keys, fill_value=0)
)
assert lead_counts.tolist() == [5, 4, 3, 2]

print("Canonical lead count:", len(leads))
print("Distinct lead users:", leads["user_id"].nunique())
~~~

Một user tạo hai lead hợp lệ ở hai session **vẫn có thể là hai lead logic**, nhưng nếu CRM quy định “một prospect duy nhất trong 90 ngày” thì đây là **đơn vị khác**. Không tự dedupe `user_id` mà không hỏi business muốn **unique users** hay **lead submissions**.

### Ô 6 — Dựng booking ledger với confirmed/cancelled/pending

~~~python
booking_specs = [
    # order, lead, user, confirmed/date, status, paid, refund
    ("B01", "L01", "u01", "2026-11-03", "confirmed", 3_000_000,       0),
    ("B02", "L03", "u03", "2026-11-05", "confirmed", 2_000_000,       0),
    ("B03", "L05", "u05", "2026-11-20", "confirmed", 4_000_000,       0),
    ("B04", "L08", "u07", "2026-11-07", "confirmed", 2_500_000, 500_000),
    ("B05", "L11", "u10", "2026-11-16", "confirmed", 1_500_000,       0),
    ("B06", "L14", "u12", "2026-11-11", "confirmed", 1_000_000,       0),
    ("B07", "L06", "u01", "2026-11-26", "confirmed", 1_500_000,       0),
    ("B08", "L04", "u04", "2026-12-05", "confirmed", 2_000_000,       0),
    ("B09", "L09", "u08", "2026-11-10", "cancelled",   900_000, 900_000),
    ("B10", "L10", "u09", "2026-11-08", "pending",           0,       0),
    ("B11", None,  "u04", "2026-11-08", "confirmed",   700_000,       0),
]

orders = pd.DataFrame(
    booking_specs,
    columns=[
        "order_id", "lead_id", "user_id", "booking_date",
        "status", "paid_vnd", "refunded_vnd",
    ],
)
orders["booking_at_utc"] = (
    pd.to_datetime(orders["booking_date"], utc=True)
    + pd.Timedelta(hours=12)
)
orders["received_at_utc"] = (
    orders["booking_at_utc"] + pd.Timedelta(
        minutes=15
    )
)

assert len(orders) == 11
assert orders["order_id"].is_unique
assert orders["status"].value_counts().to_dict() == {
    "confirmed": 9, "cancelled": 1, "pending": 1
}
assert orders["booking_at_utc"].lt(AS_OF).all()
assert orders["refunded_vnd"].le(
    orders["paid_vnd"]
).all()

print(orders.to_string(index=False))
~~~

**Paid value là giá trị giao dịch khách trả**, không phải phí thuần của nền tảng. B04 hoàn một phần nhưng vẫn là confirmed order trong contract; B09 cancelled và B10 pending không thuộc converted bookings.

### Ô 7 — Dedupe booking và giữ cả trường hợp unattributed

~~~python
retry_order = orders.loc[
    orders["order_id"].eq("B02")
].copy()
retry_order["received_at_utc"] += pd.Timedelta(
    hours=1
)
raw_orders = pd.concat(
    [orders, retry_order], ignore_index=True
).sample(frac=1, random_state=35).reset_index(drop=True)

order_payload_cols = [
    "lead_id", "user_id", "booking_at_utc",
    "status", "paid_vnd", "refunded_vnd",
]
order_variants = (
    raw_orders.groupby("order_id")[order_payload_cols]
    .nunique(dropna=False)
)
assert order_variants.le(1).all().all()

canonical_orders = (
    raw_orders.sort_values(
        ["received_at_utc", "order_id"],
        kind="mergesort",
    )
    .drop_duplicates("order_id", keep="first")
    .reset_index(drop=True)
)

confirmed = canonical_orders.loc[
    canonical_orders["status"].eq("confirmed")
].copy()
confirmed["net_booking_vnd"] = (
    confirmed["paid_vnd"] - confirmed["refunded_vnd"]
)

assert len(raw_orders) == 12
assert len(canonical_orders) == 11
assert len(confirmed) == 9
assert confirmed["order_id"].is_unique
assert int(confirmed["lead_id"].isna().sum()) == 1

print("Confirmed orders before attribution:", len(confirmed))
~~~

Nếu booking ledger là **event stream có nhiều status transitions**, không được giữ tùy tiện bản có earliest received timestamp như demo. Cần dựng trạng thái **as-of** theo order ID, status và hiệu lực nghiệp vụ để biết đơn đã confirmed/hủy/hoàn ở cutoff.

### Ô 8 — Nối booking→lead theo business key và kiểm tra user

~~~python
attribution = confirmed.merge(
    leads[[
        "lead_id", "user_id", "session_id",
        "lead_created_at_utc", "touch_key", "channel",
    ]],
    on="lead_id",
    how="left",
    suffixes=("_order", "_lead"),
    indicator=True,
    validate="many_to_one",
)

attribution["has_known_lead"] = (
    attribution["_merge"].eq("both")
)
attribution["same_verified_user"] = (
    attribution["user_id_order"].eq(
        attribution["user_id_lead"]
    )
)
attribution["lead_to_booking_lag"] = (
    attribution["booking_at_utc"]
    - attribution["lead_created_at_utc"]
)

assert len(attribution) == 9
assert attribution["order_id"].is_unique
assert int(attribution["has_known_lead"].sum()) == 8
assert attribution.loc[
    attribution["order_id"].eq("B11"),
    "has_known_lead",
].eq(False).all()
assert attribution.loc[
    attribution["has_known_lead"],
    "same_verified_user",
].all()

print(attribution[[
    "order_id", "lead_id", "touch_key",
    "has_known_lead", "same_verified_user",
    "lead_to_booking_lag",
]].to_string(index=False))
~~~

Nếu booking và lead **cùng user nhưng khác lead_id**, đó **không phải bằng chứng** để gắn vào kênh đang có conversion cao nhất. `B11` vẫn phải xuất hiện ở bảng audit với lý do **MISSING_LEAD_LINK**.

### Ô 9 — Phân loại lý do booking không được ghi nhận 30 ngày

~~~python
window_30 = pd.Timedelta(days=30)

attribution["within_30d"] = (
    attribution["lead_to_booking_lag"].gt(
        pd.Timedelta(0)
    )
    & attribution["lead_to_booking_lag"].le(
        window_30
    )
)

attribution["attribution_status"] = np.select(
    [
        ~attribution["has_known_lead"],
        ~attribution["same_verified_user"],
        ~attribution["within_30d"],
    ],
    [
        "MISSING_LEAD_LINK",
        "USER_ID_MISMATCH",
        "OUTSIDE_30D",
    ],
    default="ATTRIBUTED_30D",
)

attributed_30d = attribution.loc[
    attribution["attribution_status"].eq(
        "ATTRIBUTED_30D"
    )
].copy()

assert len(attributed_30d) == 7
assert int(
    attributed_30d["net_booking_vnd"].sum()
) == 15_000_000
assert attribution["attribution_status"].value_counts().to_dict() == {
    "ATTRIBUTED_30D": 7,
    "OUTSIDE_30D": 1,
    "MISSING_LEAD_LINK": 1,
}
assert attributed_30d["order_id"].nunique() == 7

print(attribution[[
    "order_id", "attribution_status"
]].to_string(index=False))
~~~

Đừng **xóa B08/B11 trước khi QA**: nếu không, báo cáo sẽ che mất vì sao 9 confirmed orders chỉ có 7 attributed bookings. Hai trường hợp excluded là **khác loại**: B08 có lead hợp lệ nhưng vượt window; B11 chưa biết liên kết.

### Ô 10 — Đếm converted lead, session và unique buyer

~~~python
n_attributed_orders = len(attributed_30d)
n_converted_leads = attributed_30d["lead_id"].nunique()
n_converted_sessions = (
    attributed_30d["session_id"].nunique()
)
n_converted_users = (
    attributed_30d["user_id_order"].nunique()
)

paid_attributed = attributed_30d.loc[
    attributed_30d["touch_key"].isin(paid_keys)
]

assert n_attributed_orders == 7
assert n_converted_leads == 7
assert n_converted_sessions == 7
assert n_converted_users == 6
assert len(paid_attributed) == 6
assert paid_attributed["user_id_order"].nunique() == 5

assert sorted(
    attributed_30d["user_id_order"].unique().tolist()
) == ["u01", "u03", "u05", "u07", "u10", "u12"]

print({
    "bookings": n_attributed_orders,
    "converted_leads": n_converted_leads,
    "sessions_with_booking": n_converted_sessions,
    "distinct_booked_users": n_converted_users,
    "paid_bookings": len(paid_attributed),
    "distinct_paid_booked_users":
        paid_attributed["user_id_order"].nunique(),
})
~~~

**Bảy booking / sáu buyers** phát sinh do u01 có hai bookings với hai lead. Nếu chỉ groupby user để chia credit, hai booking có thể bị gán sai và kênh nào phát sinh lead bị mất.

### Ô 11 — Tổng hợp từng grain trước khi ghép thành báo cáo

~~~python
ad_agg = (
    ads.groupby("touch_key", as_index=False)
    .agg(
        spend_vnd=("spend_vnd", "sum"),
        impressions=("impressions", "sum"),
        ad_clicks=("ad_clicks", "sum"),
    )
)

session_agg = (
    sessions.groupby("touch_key", as_index=False)
    .agg(n_sessions=("session_id", "nunique"))
)

lead_agg = (
    leads.groupby("touch_key", as_index=False)
    .agg(
        n_leads=("lead_id", "nunique"),
        n_sessions_with_lead=("session_id", "nunique"),
    )
)

booking_agg = (
    attributed_30d.groupby("touch_key", as_index=False)
    .agg(
        n_bookings=("order_id", "nunique"),
        n_converted_leads=("lead_id", "nunique"),
        n_sessions_with_booking=("session_id", "nunique"),
        net_booked_vnd=("net_booking_vnd", "sum"),
    )
)

report = (
    session_agg
    .merge(lead_agg, on="touch_key",
           how="left", validate="one_to_one")
    .merge(booking_agg, on="touch_key",
           how="left", validate="one_to_one")
    .merge(ad_agg, on="touch_key",
           how="left", validate="one_to_one")
)

count_cols = [
    "n_leads", "n_sessions_with_lead",
    "n_bookings", "n_converted_leads",
    "n_sessions_with_booking", "net_booked_vnd",
]
report[count_cols] = (
    report[count_cols].fillna(0).astype(int)
)

report = (
    report.set_index("touch_key")
    .reindex(all_keys)
    .reset_index()
)

assert len(report) == 4
assert report["touch_key"].tolist() == all_keys
assert report["n_sessions"].tolist() == [18, 16, 9, 4]
assert report["n_leads"].tolist() == [5, 4, 3, 2]
assert report["n_bookings"].tolist() == [3, 2, 1, 1]
assert report["net_booked_vnd"].tolist() == [
    9_000_000, 3_500_000, 1_500_000, 1_000_000
]

print(report.to_string(index=False))
~~~

Bảng **direct giữ spend/impressions/clicks là NA** từ ad platform. Không `fillna(0)` lên ba cột này nếu chưa có cơ sở xem direct bằng 0 chi phí hoặc đo đầy đủ impressions/clicks.

### Ô 12 — Tính CTR, CPC, CPL, session và booking metrics

~~~python
report["ctr"] = (
    report["ad_clicks"] / report["impressions"]
)
report["cpc_vnd"] = (
    report["spend_vnd"] / report["ad_clicks"]
)
report["sessions_per_ad_click"] = (
    report["n_sessions"] / report["ad_clicks"]
)

report["session_to_lead_rate"] = (
    report["n_sessions_with_lead"] / report["n_sessions"]
)
report["leads_per_session"] = (
    report["n_leads"] / report["n_sessions"]
)
report["lead_to_booked_lead_rate"] = (
    report["n_converted_leads"] / report["n_leads"]
)
report["session_to_booking_rate"] = (
    report["n_sessions_with_booking"] / report["n_sessions"]
)

report["cpl_vnd"] = (
    report["spend_vnd"] / report["n_leads"]
)
report["cost_per_attributed_booking_vnd"] = (
    report["spend_vnd"]
    / report["n_bookings"].replace(0, np.nan)
)
report["net_booking_value_per_spend"] = (
    report["net_booked_vnd"]
    / report["spend_vnd"].replace(0, np.nan)
)

assert np.isclose(report.loc[0, "ctr"], 20 / 2_000)
assert np.isclose(report.loc[1, "ctr"], 18 / 4_000)
assert np.isclose(report.loc[2, "ctr"], 10 / 2_500)
assert np.isclose(report.loc[0, "cpl_vnd"], 200_000)
assert np.isclose(report.loc[1, "cpl_vnd"], 175_000)
assert np.isclose(report.loc[2, "cpl_vnd"], 200_000 / 3)
assert np.isclose(report.loc[0, "net_booking_value_per_spend"], 9)
assert np.isclose(report.loc[1, "net_booking_value_per_spend"], 5)
assert np.isclose(report.loc[2, "net_booking_value_per_spend"], 7.5)
assert pd.isna(report.loc[3, "cpl_vnd"])
assert pd.isna(report.loc[3, "net_booking_value_per_spend"])

print(report.round(4).to_string(index=False))
~~~

Nếu channel có **chi phí media>0 nhưng không có booking**, cost/booking là **undefined/NA** (mẫu số 0), không phải “0 VND/booking”. Nếu direct không có spend recorded, ROAS cũng **NA**. Chỉ số giá trị booking/spend vẫn là **attribution ROAS proxy**, không phải doanh thu hoặc incremental profitability.

### Ô 13 — Đối soát tổng và phân biệt booked users với booked leads

~~~python
paid_report = report.loc[
    report["touch_key"].isin(paid_keys)
]
direct_report = report.loc[
    report["touch_key"].eq("DIRECT")
]

assert int(paid_report["spend_vnd"].sum()) == 1_900_000
assert int(paid_report["ad_clicks"].sum()) == 48
assert int(paid_report["impressions"].sum()) == 8_500
assert int(paid_report["n_sessions"].sum()) == 43
assert int(paid_report["n_leads"].sum()) == 12
assert int(paid_report["n_bookings"].sum()) == 6
assert int(paid_report["net_booked_vnd"].sum()) == 14_000_000
assert int(direct_report["n_bookings"].iloc[0]) == 1

assert int(report["n_sessions"].sum()) == 47
assert int(report["n_leads"].sum()) == 14
assert int(report["n_bookings"].sum()) == 7
assert int(report["net_booked_vnd"].sum()) == 15_000_000

paid_value_roas_proxy = (
    paid_report["net_booked_vnd"].sum()
    / paid_report["spend_vnd"].sum()
)
paid_cost_per_booking = (
    paid_report["spend_vnd"].sum()
    / paid_report["n_bookings"].sum()
)

assert np.isclose(paid_value_roas_proxy, 14 / 1.9)
assert np.isclose(
    paid_cost_per_booking, 1_900_000 / 6
)

print("Paid net booked value/spend:",
      paid_value_roas_proxy)
print("Paid cost per attributed booking:",
      paid_cost_per_booking)
print("Distinct converted users (all):",
      n_converted_users)
~~~

**Không lấy 14.000.000 + 15.000.000 làm tổng** vì 14 triệu đã nằm trong 15 triệu. Tương tự 43 paid sessions đã nằm trong 47 sessions toàn bộ.

### Ô 14 — Chứng minh spend inflation khi join sai grain

~~~python
wrong_join = ads.merge(
    paid_sessions,
    on=["touch_key", "day_utc"],
    how="inner",
    validate="one_to_many",
    suffixes=("_ad", "_session"),
)

wrong_spend = (
    wrong_join.groupby("touch_key")["spend_vnd"]
    .sum().reindex(paid_keys)
)
correct_spend = (
    ad_agg.set_index("touch_key")["spend_vnd"]
    .reindex(paid_keys)
)

assert wrong_spend.tolist() == [
    9_400_000, 5_700_000, 920_000
]
assert correct_spend.tolist() == [
    1_000_000, 700_000, 200_000
]
assert int(wrong_spend.sum()) == 16_020_000
assert int(correct_spend.sum()) == 1_900_000

print(pd.DataFrame({
    "correct_spend_vnd": correct_spend,
    "WRONG_row_join_spend_vnd": wrong_spend,
    "inflation_factor": wrong_spend / correct_spend,
}).to_string())
~~~

**Không phải sửa bằng `SUM(DISTINCT spend_vnd)`**: hai campaign-day thật có thể trùng số tiền, khi đó `DISTINCT` sẽ làm mất chi phí hợp lệ. Sửa đúng là **đổi kế hoạch join/tổng hợp ở grain chuẩn**.

### Ô 15 — Chứng minh lead–booking join chỉ theo user gây fanout

~~~python
# Chỉ dùng confirmed orders có lead; vẫn sai nếu join theo user.
bookings_with_lead = confirmed.loc[
    confirmed["lead_id"].notna()
]

wrong_by_user = leads.merge(
    bookings_with_lead[[
        "order_id", "lead_id", "user_id",
    ]],
    on="user_id",
    how="inner",
    suffixes=("_lead", "_order"),
)

u01_wrong = wrong_by_user.loc[
    wrong_by_user["user_id"].eq("u01")
]
u01_correct = attributed_30d.loc[
    attributed_30d["user_id_order"].eq("u01")
]

assert len(u01_wrong) == 4
assert len(u01_correct) == 2
assert sorted(u01_correct["order_id"]) == ["B01", "B07"]

# B11 không có lead_id nên không được 'cứu' bằng join user.
assert "B11" not in attributed_30d["order_id"].tolist()

print(u01_wrong[[
    "lead_id_lead", "lead_id_order", "order_id"
]].to_string(index=False))
~~~

Một số hệ thống cần attribution theo **last eligible touch** khi không có lead ID, nhưng đó là một mô hình **khác** và cần công bố assumptions. Không gán B11 về PS-A chỉ vì user u04 từng có PS lead.

### Ô 16 — Window sensitivity 7/30/35 ngày, cùng snapshot

~~~python
window_results = []

for horizon_days in [7, 30, 35]:
    horizon = pd.Timedelta(days=horizon_days)

    valid = attribution.loc[
        attribution["has_known_lead"]
        & attribution["same_verified_user"]
        & attribution["lead_to_booking_lag"].gt(
            pd.Timedelta(0)
        )
        & attribution["lead_to_booking_lag"].le(horizon)
    ]

    # Kiểm tra mọi lead đủ horizon tại snapshot.
    all_mature = bool((
        leads["lead_created_at_utc"] + horizon <= AS_OF
    ).all())

    window_results.append({
        "horizon_days": horizon_days,
        "all_leads_mature": all_mature,
        "n_bookings": valid["order_id"].nunique(),
        "n_converted_leads": valid["lead_id"].nunique(),
        "net_booked_vnd": valid["net_booking_vnd"].sum(),
    })

sensitivity = pd.DataFrame(window_results)

assert sensitivity["all_leads_mature"].all()
assert sensitivity["n_bookings"].tolist() == [3, 7, 8]
assert sensitivity["n_converted_leads"].tolist() == [
    3, 7, 8
]
assert sensitivity["net_booked_vnd"].tolist() == [
    7_000_000, 15_000_000, 17_000_000
]

print(sensitivity.to_string(index=False))
~~~

Ở 7 ngày: B01=3 triệu, B02=2 triệu, B04 net=2 triệu, tổng **7 triệu VND**. Ở 30 ngày tổng net là **15 triệu**, và ở 35 ngày tăng thành **17 triệu** khi tính thêm B08. Mọi phép đối soát phải xuất phát từ ledger đã lọc đúng trạng thái và thời gian, không chỉ từ một bảng tổng hợp.

### Ô 17 — Snapshot thiếu booking đến muộn

~~~python
# Giả sử B05 có event-time hợp lệ nhưng chưa tới warehouse.
confirmed_missing_b05 = confirmed.loc[
    ~confirmed["order_id"].eq("B05")
].copy()

missing_attribution = confirmed_missing_b05.merge(
    leads[[
        "lead_id", "user_id", "lead_created_at_utc",
        "session_id", "touch_key",
    ]],
    on="lead_id",
    how="left",
    suffixes=("_order", "_lead"),
    validate="many_to_one",
)

missing_lag = (
    missing_attribution["booking_at_utc"]
    - missing_attribution["lead_created_at_utc"]
)

missing_valid = missing_attribution.loc[
    missing_attribution["lead_id"].notna()
    & missing_attribution["user_id_order"].eq(
        missing_attribution["user_id_lead"]
    )
    & missing_lag.gt(pd.Timedelta(0))
    & missing_lag.le(pd.Timedelta(days=30))
]

assert len(missing_valid) == 6
assert not missing_valid["order_id"].eq("B05").any()
assert int(
    missing_valid["touch_key"].eq("DI-C").sum()
) == 0

print("Final attributed bookings:", len(attributed_30d))
print("Premature snapshot:", len(missing_valid))
print("Display bookings temporarily missing:", 1)
~~~

Nếu event xảy ra đúng hạn nhưng chưa được warehouse nhận, đó là **data incompleteness**; khác với lead chưa đủ 30 ngày để chuyển đổi. Đừng công bố “display không có booking” như kết luận cuối khi source ledger chưa đạt watermark.

### Ô 18 — Bảng bàn giao, biểu đồ và audit checks

~~~python
import matplotlib.pyplot as plt

plot_df = report.loc[
    report["touch_key"].isin(paid_keys)
]

fig, ax = plt.subplots(figsize=(8, 4))
bars = ax.bar(
    plot_df["touch_key"],
    plot_df["n_bookings"],
)
for bar, n in zip(bars, plot_df["n_bookings"]):
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height(),
        f"{int(n)} bookings",
        ha="center", va="bottom",
    )

ax.set(
    ylabel="Attributed confirmed bookings trong 30 ngày",
    xlabel="Campaign",
    title="Booking phân bổ theo lead-origin — dữ liệu giả định",
)
ax.set_ylim(0, 4)
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "version": VERSION,
    "snapshot_as_of_utc": str(AS_OF),
    "campaign_dates_utc": "2026-11-01/2026-11-02",
    "attribution_contract": "booking->lead->session->touch",
    "conversion_window_days": WINDOW_DAYS,
    "paid_spend_vnd": int(ads["spend_vnd"].sum()),
    "ad_clicks": int(ads["ad_clicks"].sum()),
    "paid_sessions": len(paid_sessions),
    "all_sessions": len(sessions),
    "raw_leads": len(raw_leads),
    "canonical_leads": len(leads),
    "raw_booking_rows": len(raw_orders),
    "canonical_orders": len(canonical_orders),
    "confirmed_orders": len(confirmed),
    "attributed_bookings_30d": n_attributed_orders,
    "paid_attributed_bookings": len(paid_attributed),
    "converted_leads_30d": n_converted_leads,
    "distinct_booked_users_30d": n_converted_users,
    "attributed_net_booked_vnd": int(
        attributed_30d["net_booking_vnd"].sum()
    ),
    "paid_value_to_spend_proxy": paid_value_roas_proxy,
}])

assert handoff.shape == (1, 20)
assert handoff.loc[0, "paid_spend_vnd"] == 1_900_000
assert handoff.loc[0, "ad_clicks"] == 48
assert handoff.loc[0, "all_sessions"] == 47
assert handoff.loc[0, "canonical_leads"] == 14
assert handoff.loc[0, "confirmed_orders"] == 9
assert handoff.loc[0, "attributed_bookings_30d"] == 7
assert handoff.loc[0, "distinct_booked_users_30d"] == 6
assert handoff.loc[0, "attributed_net_booked_vnd"] == 15_000_000

print(handoff.round(4).to_string(index=False))
~~~

Trong production cần bổ sung **campaign account/platform ID, event taxonomy/UTM mapping version, consent, timezone, click-ID coverage, excluded leads, join coverage, refund/booking status policy, data watermark, lookback/attribution model, campaign pacing, nguồn fee/take rate, owner và ngày cuối cùng được đối soát**.

## 11. Thiết kế QA cho chuỗi nguồn

### 11.1. Kiểm tra số lượng và uniqueness

| Tầng | Kỳ vọng dữ liệu giả định | Điều cần audit khi sai |
| --- | --- | --- |
| Ad daily | 6 campaign-day rows | Trùng account/platform/date, spend tiền tệ |
| Spend paid | 1.900.000 VND | Refund quảng cáo, nguồn media spend, timezone |
| Sessions | 47 unique sessions | Dedupe session, bot filters, consent, UTM |
| Paid sessions | 43 | Khớp campaign canonical và scope ngày |
| Lead raw → canonical | 15 → **14** | Retry, CRM lead ID/status |
| User có lead | **12** | Lead trùng user, identity policy |
| Booking raw → canonical | 12 → **11** | Order ID/status transitions |
| Confirmed orders | **9** | Ledger confirmed/cancelled/pending |
| Attributed 30d | **7** | Lead ID, user ID, event time, window |
| Outside 30d | **1** (B08) | Có thay rule/window không? |
| Missing lead link | **1** (B11) | Thiếu attribution token hay offline flow? |
| Paid attributed bookings | **6** | Không gộp direct vào paid CPA |
| Net booked 30d | **15.000.000 VND** | Refund, giá trị đơn, currency |
| Distinct booked users | **6** | Một user nhiều bookings/campaign |

Đối soát tốt bắt đầu bằng các **đẳng thức bất biến**:

\[
\boxed{
9\text{ confirmed}
=7\text{ attributed 30d}
+1\text{ outside window}
+1\text{ missing link}.
}
\]

\[
\boxed{
14\text{ leads}
=5+4+3+2,
\quad
47\text{ sessions}
=18+16+9+4.
}
\]

\[
\boxed{
15\text{ triệu net booked}
=9+3{,}5+1{,}5+1\text{ triệu theo touch}.
}
\]

### 11.2. Những trường bắt buộc để đối soát thật

- **Ad platform:** platform, account ID, campaign ID, campaign date/timezone, spend, currency, impressions, clicks, click type, reporting window.
- **Sessions:** session ID, event-time UTC, entry UTM/campaign/click identifier nếu được phép, device ID/consent state, bot/quality flags.
- **Leads:** lead ID, creation event-time, session ID hoặc source provenance, verified user ID, lead status, dedup/version.
- **Bookings:** order/booking ID, linked lead/checkout ID, user ID, confirmed event-time, status as-of, paid/refund/currency, cancellation lifecycle.
- **Joins:** match/unmatch reason, duplicate key rate, percentage missing lead_id, conflicting identities, late-arriving links.
- **Reporting:** cohort days, window, attribution model, snapshot watermark, owner, thresholds, query version.

### 11.3. Tại sao “source = direct” và “source = unknown” khác nhau?

**DIRECT** nên được dùng khi thực sự có cơ sở theo contract: phiên vào trực tiếp hoặc từ nguồn không có referrer/campaign *sau xử lý và kiểm tra hợp lệ*. Nếu UTM bị thiếu do redirect/trình duyệt hạn chế, đó có thể là **unknown/unattributed**, không tự là direct.

Ví dụ bài cho **4 session direct đã được quy định là direct đáng tin** để học cách tổng hợp. Ở hệ thống thật, nên có **unknown bucket**, theo dõi tỷ lệ của nó và không đưa unknown vào một kênh trả phí chỉ để đạt đủ 100% attribution.

### 11.4. Nối theo ngày lịch còn có rủi ro timezone

Campaign có thể báo “ngày 01/11” theo timezone tài khoản quảng cáo, trong khi website ghi UTC. Một click lúc 23:55 ở múi giờ A có thể tạo session 00:05 ở múi giờ B vào ngày kế. Nếu join `campaign_id + DATE(timestamp)` mà chưa chuẩn hóa hoặc đối soát click-level, sẽ có các hàng unmatched giả.

Bài dùng cùng **UTC day** ở hai bảng để đơn giản hóa. Trong production cần lưu cả **platform-local day** và **canonical UTC timing**, không tùy tiện shift spend giữa ngày chỉ để làm row count khớp.

### 11.5. Consent và dữ liệu cá nhân

Không tự dùng email, số điện thoại, IP hay fingerprint để nối khách giữa ad platform và CRM nếu chưa có **quyền/chính sách hợp lệ**. Ngay cả khi hash email, dữ liệu vẫn có thể là định danh cá nhân tùy ngữ cảnh. Đối với báo cáo aggregate:

- hạn chế lưu/truy cập identifier ở tầng tổng hợp;
- áp dụng quy tắc masking/anonymization và phân quyền;
- tôn trọng consent và lựa chọn opt-out đúng phạm vi;
- dùng dữ liệu hợp lệ cho mục đích đã công bố;
- thận trọng khi kết hợp dữ liệu offline với dữ liệu online.

Nếu thiếu nhận diện cá nhân, chấp nhận **attribution coverage thấp hơn** thay vì tự xây phép nối không đáng tin.

## 12. Giới hạn của việc so kênh bằng ROAS và CPA

### 12.1. ROAS attribution không phải incremental ROI

PS-A có **9,00× net booked value / spend**; SO-B **5,00×** và DI-C **7,50×**. Không vì vậy kết luận chuyển 100% ngân sách từ SO-B sang PS-A sẽ tăng lợi nhuận.

Các khác biệt có thể do:

- intent khác nhau giữa **search** và **social**;
- remarketing khiến một số người **đã định mua** nhìn thấy quảng cáo;
- campaign scale và bão hòa (diminishing returns);
- hạn chế inventory/auction và CPC thay đổi khi tăng ngân sách;
- tracking/UTM/consent coverage;
- thời gian lead-to-booking và độ trưởng thành không đồng đều;
- refund, giá trị đơn, margin và khách hàng mới/cũ khác nhau;
- attribution **lead-origin** bỏ qua những touch khác trước/sau lead.

### 12.2. Cách nghiên cứu incrementality

Nếu business hỏi “chi thêm 100 triệu cho paid social có tạo booking mới không?”, phải thiết kế phân tích nhân quả:

1. Xác định population, campaign eligibility và outcome.
2. Chọn thử nghiệm **geo holdout**, user-level randomization phù hợp, hoặc conversion lift test có giới hạn triển khai rõ ràng.
3. Chốt primary outcome booking confirmed **theo source-of-truth**, thêm margin/guardrail nếu có.
4. Giữ cùng horizon sau exposure, tránh so cohort chưa mature.
5. Kiểm tra spillover/cross-market contamination, budget pacing và seasonal trends.
6. Báo **incremental bookings, cost per incremental booking** và uncertainty, không thay bằng attributed bookings.
7. Nếu randomize không khả thi, đánh giá assumptions của quasi-experimental design thay vì gọi before/after là causal.

**Không chạy A/B chỉ trên những người đã click quảng cáo** nếu treatment ảnh hưởng chính khả năng click: đó có thể là **post-treatment selection**. Đơn vị randomization và mẫu phân tích phải bám câu hỏi gốc.

### 12.3. Khi thiếu phí/biên lợi nhuận, nên ra quyết định nào?

Với dữ liệu chỉ có paid spend và net booked value, có thể **ưu tiên kiểm tra tracking và chuẩn hóa báo cáo**. Không đủ cơ sở để khuyến nghị tối ưu **lợi nhuận**. Nếu được cung cấp commission/take rate, cost to serve, discount, refund lifecycle và incremental lift, có thể mở rộng sang **contribution per incremental booking**.

## 13. Các sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách đúng |
| --- | --- | --- |
| Join ad daily trực tiếp với sessions rồi SUM spend | Spend nhân theo số sessions | Aggregate spend ở campaign-day/campaign trước join |
| Sửa fanout bằng SUM(DISTINCT spend) | Hai ngày hợp lệ có thể cùng giá trị spend | Sửa grain/key, không dedup số tiền |
| Nối booking và lead chỉ theo user_id | User nhiều lead/booking, cross attribution | Ưu tiên booking.lead_id hoặc transaction linkage |
| Gán order thiếu lead về kênh cuối từng chạm user | Không có chứng cứ attribution | Giữ unattributed, ghi model alternative riêng |
| Coi 48 ad clicks bằng 48 web sessions | Tracking và quy tắc sessionization khác | Báo tỷ số đối soát, click ID matching khi hợp lệ |
| Nhầm UTM missing là direct chắc chắn | Referrer/campaign params có thể mất | Unknown bucket và QA |
| Dùng COUNT(*) raw leads | Retry làm lead count tăng | Canonical lead_id và status |
| Đếm pending/cancelled là confirmed | Chưa mua hoặc đã hủy | Booking source-of-truth và as-of status |
| Đếm order 33 ngày vào cửa sổ 30d | Sai horizon | Test biên ngày và maturity |
| Booking đúng user nhưng lead ID khác vẫn tự nối | Một user nhiều journeys | Business linkage ưu tiên |
| Lấy spend paid / tất cả organic+paid bookings | Trộn numerator/denominator khác scope | Scope paid và direct riêng |
| Ghi spend direct=0 rồi ROAS vô cực | Thiếu data cost ≠ miễn phí thực | NA cho ROAS/CPL direct |
| Gọi cost/booking là CAC | Một buyer có thể repeat và nhiều booking | Định nghĩa new customer/cost separately |
| Gọi net booking value là doanh thu công ty | Booking value có thể thuộc chủ nhà/đối tác | Nêu rõ proxy, bổ sung take rate |
| Dùng paid ROAS kết luận profit | Thiếu incrementality/margin | Holdout + economics |
| Gộp user với lead và booking | Đơn vị khác nhau | Distinct từng business entity |
| Bỏ booking unmatched khỏi QA | Che mất coverage lỗi | Bucket unlinked/out-of-window |
| Dùng booking trong tháng để đánh giá spend cùng tháng | Chi phí và outcome lệch thời gian | Lead/campaign cohort + horizon |
| Đưa lead chưa mature vào final 30d rate | Người mới có ít cơ hội | Maturity NA/provisional |
| Dùng received_at thay booking_at | Ingestion delay đổi attribution window | Event time + watermark |
| Đổi attribution window để ROAS đẹp | Metric shopping | Version và công bố sensitivity |
| So khác channel rồi suy nhân quả | Selection/intent/targeting khác | Incrementality experiment |
| Báo quá chính xác trên 1 booking display | Độ bất định lớn | Báo absolute n và context |
| Hash email rồi mặc định dùng không cần quyền | Rủi ro riêng tư và policy | Có cơ sở/quyền sử dụng hợp lệ |

## 14. Bài tập tự thực hành

**Bài 1 — Sơ đồ grain.** Nêu grain, unique key và khóa nối của ad_daily, sessions, canonical leads và booking ledger. Vì sao không nối tất cả bằng `user_id`?

**Bài 2 — Fanout spend.** PS-A có spend 600.000 cho 11 sessions ngày 01/11 và 400.000 cho 7 sessions ngày 02/11. Join trực tiếp rồi SUM spend cho số nào, còn tổng spend đúng là bao nhiêu? Vì sao `SUM(DISTINCT spend)` không sửa đúng về mặt tổng quát?

**Bài 3 — Dedupe.** Có 15 raw lead rows với một retry L03 và 12 raw booking rows với một retry B02. Sau canonicalization có bao nhiêu leads và order records? Có bao nhiêu confirmed orders?

**Bài 4 — Gán theo khóa.** u01 có hai leads ở PS-A và SO-B, hai bookings B01 và B07. Join chỉ theo user tạo bao nhiêu cặp? Nối theo lead ID tạo bao nhiêu cặp đúng?

**Bài 5 — Các trường hợp không attributed.** Tại sao B08 không tính 30 ngày dù có lead L04? Tại sao B11 không được gán tự động cho PS-A dù user u04 từng đến PS-A?

**Bài 6 — Tỷ lệ theo tầng.** Từ 48 paid clicks, 43 paid sessions, 12 paid leads, 6 paid booked leads và 6 paid bookings, hãy tính sessions/click, lead/session và lead→booked lead. Chỉ ra chỉ số nào không phải conversion probability đã match từng click.

**Bài 7 — CTR/CPC/CPM.** PS-A có 2.000 impressions, 20 clicks, 1.000.000 VND spend. Tính CTR, CPC và CPM theo đơn vị VND.

**Bài 8 — Paid channel CPL và CPA.** Tính CPL và cost per attributed booking của PS-A, SO-B, DI-C. Vì sao campaign có CPL thấp nhất chưa chắc phù hợp để tăng ngân sách?

**Bài 9 — ROAS proxy.** Tính net booked/spend của ba paid campaigns và tổng paid. Giải thích hai giới hạn của việc gọi tỷ số đó là “ROAS”.

**Bài 10 — Bookings vs buyers.** Tại sao 7 bookings tương ứng 6 unique buyers? Paid riêng có bao nhiêu bookings, bao nhiêu buyer và hai phép chia spend tương ứng? Phép nào là CAC thật?

**Bài 11 — Window sensitivity.** Trong cửa sổ 7/30/35 ngày, có bao nhiêu confirmed bookings linked hợp lệ? Tính net booked value 7 ngày từ B01/B02/B04, và giải thích vì sao B08 chỉ vào 35 ngày.

**Bài 12 — Lead maturity.** Với lead 02/11 và cutoff 15/12, cửa sổ 30/35 ngày đã mature chưa? Nếu cutoff là 10/11, có nên công bố “30-day conversion final” không?

**Bài 13 — Late booking.** Nếu B05 chưa tới warehouse, tổng 30d attributed bookings sẽ giảm từ 7 xuống bao nhiêu? Display sẽ thấy bao nhiêu booking? Đây là biến động thật hay data correction?

**Bài 14 — Paid vs direct.** Vì sao không lấy toàn bộ 15 triệu net booked chia 1,9 triệu paid spend rồi gọi ROAS toàn bộ marketing? ROAS của direct trong bảng này nên là bao nhiêu?

**Bài 15 — Attribution vs causality.** PS-A có net booked/spend cao hơn SO-B; có nên chuyển hết ngân sách sang PS-A không? Hãy đề xuất một thử nghiệm để tìm incremental booking của paid social.

**Bài 16 — Viết báo cáo.** Viết 6–8 câu cho stakeholder gồm paid spend, clicks, sessions, lead count, confirmed vs attributed bookings, net booked value, ROAS proxy, chất lượng link và ít nhất hai giới hạn khi suy quyết định.

### Đáp án tự đối chiếu

1. **Bài 1:** Ad one campaign/day/platform → key campaign+day+platform; session one ID; lead one `lead_id`→session; booking one `order_id`→lead. `user_id` có nhiều lead/session/booking, gây fanout và sai attribution.
2. **Bài 2:** Sai \(600.000\times11+400.000\times7=9.400.000\) VND; đúng **1.000.000**. `SUM(DISTINCT spend)` có thể mất hai chi phí hợp lệ nếu chúng bằng nhau; cần aggregate đúng grain.
3. **Bài 3:** **14 canonical leads**, **11 canonical orders**, trong đó **9 confirmed**, 1 cancelled và 1 pending.
4. **Bài 4:** User join cho u01 có **2×2=4 cặp**; lead ID join có **2 cặp đúng**: L01→B01, L06→B07.
5. **Bài 5:** B08 confirmed nhưng ngày 05/12 là khoảng **33 ngày** sau lead 02/11 nên ngoài 30. B11 thiếu lead ID; user u04 cũng có lead PS-A nhưng không có bằng chứng B11 thuộc lead đó.
6. **Bài 6:** Paid sessions/clicks **43/48≈89,58%**; paid leads/session **12/43≈27,91%**; booked leads/lead **6/12=50%**. 43/48 là tỷ số hai nguồn chưa match click-ID, **không tự là conversion probability**.
7. **Bài 7:** CTR \(20/2000=1,00\%\); CPC \(1.000.000/20=50.000\) VND/click; CPM \(1.000.000\times1000/2000=500.000\) VND/1.000 impressions.
8. **Bài 8:** CPL PS-A **200.000**, SO-B **175.000**, DI-C **≈66.667 VND/lead**. Cost/book PS-A **≈333.333**, SO-B **350.000**, DI-C **200.000 VND/booking**. DI-C chỉ có 1 booking, quá ít để kết luận scale sẽ hiệu quả, còn cần quality/margin/incrementality.
9. **Bài 9:** PS-A \(9/1=9,00×\); SO-B \(3,5/0,7=5,00×\); DI-C \(1,5/0,2=7,50×\); paid tổng \(14/1,9\approx7,37×\). Đây là **net booking value proxy**, không phải platform revenue hoặc incremental ROI.
10. **Bài 10:** u01 có hai bookings; toàn bộ **7 bookings/6 distinct buyers**. Paid có **6 bookings/5 buyers**; spend/booking **1,9m/6≈316.667**, spend/distinct paid buyer **1,9m/5=380.000 VND**. Không phép nào tự là CAC thật khi chưa xác định new customer và tổng cost.
11. **Bài 11:** Linked valid **3/7/8 bookings** cho 7/30/35 ngày. Net value 7 ngày: B01 **3m**, B02 **2m**, B04 net **2m** ⇒ **7m VND**; B08 ngày 33 ở ngoài 30 nhưng trong 35 ngày.
12. **Bài 12:** Cutoff 15/12 đủ cho 30/35 ngày của lead 02/11. Cutoff 10/11 mới có khoảng 8 ngày, chỉ được báo **provisional** hoặc time-to-event theo design phù hợp, không final 30d.
13. **Bài 13:** Tổng attributed giảm **7→6**; DI-C giảm **1→0**. Nếu B05 thật sự tồn tại nhưng tới kho muộn, đây là **data correction**, không phải giảm hiệu quả thật.
14. **Bài 14:** **15m net booked** gồm 1m direct, còn numerator paid phù hợp chỉ **14m**. Direct thiếu spend từ nguồn quảng cáo, nên ROAS **NA**, không tự 0 hoặc vô hạn.
15. **Bài 15:** Chưa đủ cơ sở. Search/social khác intent, scale, refund, tracking và baseline; attribution không phải incrementality. Có thể làm **geo holdout/user randomization** phù hợp, đo incremental confirmed bookings, chi phí/booking tăng thêm, uncertainty và guardrails.
16. **Bài 16:** Ví dụ: “Ba campaign trả phí trong hai ngày đầu tháng 11 ghi nhận **1,9 triệu VND spend, 8.500 impressions và 48 ad clicks**. Website có **43 paid sessions** và thêm bốn session direct, CRM tạo **14 lead logic** từ 12 user duy nhất. Hệ thống booking có 9 confirmed orders nhưng chỉ **7** thỏa liên kết lead và cửa sổ 30 ngày: B08 ở ngày 33 và B11 thiếu lead ID. Trong bảy đơn được phân bổ có sáu paid bookings với **14 triệu VND net booked value**, cộng một direct booking 1 triệu. Net booking value trên paid spend là **7,37×**, đây chỉ là attribution proxy, không phải phần doanh thu hay lợi nhuận của nền tảng. Vì một user có thể có nhiều lead/booking và event đến muộn, cần chống fanout, quản lý window/watermark và audit missing links. Trước khi tối ưu ngân sách lớn, nên bổ sung margin và dùng thử nghiệm incrementality có holdout.”

## 15. Checklist triển khai báo cáo hiệu quả kênh

### Hợp đồng dữ liệu

- [ ] Câu hỏi cần đo **campaign cohort**, **calendar period**, **first-touch**, **last-touch** hay **lead-origin**?
- [ ] Có sơ đồ grain/key cho media, session, lead, booking.
- [ ] Nguồn chuẩn spend/click và nguồn chuẩn confirmed booking đã thống nhất.
- [ ] Ad account/platform/campaign ID mapping có version; UTM/unknown/direct policy rõ.
- [ ] Event time và timezone của mọi nguồn được đồng nhất hoặc có mapping.
- [ ] Currency, paid/refund/cancellation status và ngày effective chuẩn.
- [ ] Quy định privacy/consent/identity phù hợp; không tự ghép qua fingerprint.
- [ ] Conversion window, anchor, biên và maturation chính xác.
- [ ] Booking chưa biết lead được lưu **unattributed** với lý do.

### Trước và sau khi join

- [ ] Dedupe raw clicks/leads/bookings theo business identity được chốt.
- [ ] Xác minh `session_id` unique và lead→session join many-to-one (hoặc policy khác).
- [ ] Xác minh booking→lead join đúng khóa và user IDs khớp.
- [ ] Có thống kê missing lead_id, missing session_id, conflicting user IDs.
- [ ] Không dùng join theo user rồi cấp credit mặc định nếu không có business mapping.
- [ ] Không join campaign-day spend vào mỗi session rồi SUM cost.
- [ ] Tổng hợp ở từng grain/touch trước khi join metrics.
- [ ] Có kiểm tra spend trước/sau join **không đổi**.
- [ ] Có kiểm tra số attributed + excluded = confirmed theo scope.
- [ ] Đơn bị hủy/pending không bị gộp vào confirmed conversion.
- [ ] Có test boundary của conversion window và dữ liệu đến muộn.
- [ ] Có phân biệt **converted leads vs bookings vs unique booked users**.

### Khi tính KPI và diễn giải

- [ ] CTR có denominator impressions, CPC có denominator clicks.
- [ ] CPL chỉ dùng **paid media spend / paid lead count** cùng scope.
- [ ] Booking CPA proxy tính paid spend / paid attributed bookings, không gọi bừa CAC.
- [ ] ROAS được gắn tên “net booked value/spend proxy” nếu chưa có platform revenue.
- [ ] Direct/unknown không có ad spend được báo **NA**, không gán 0.
- [ ] Session/click là tỷ số cross-system, không tự là verified click conversion.
- [ ] Có net booked vs refunds và caveat hủy/chargeback phát sinh muộn.
- [ ] Có lead maturity và watermark khi gọi 30d metric là finalized.
- [ ] Không so ROAS khác window/model mà không version.
- [ ] Nêu **n tuyệt đối**, đặc biệt với channel chỉ 1–2 bookings.
- [ ] Khi quyết định ngân sách, phân biệt attribution với incremental causal lift.
- [ ] Có source/owner/query version, snapshot date, schema và data SLA.

## Ghi nhớ

- **Đường nối đúng của ví dụ:** ad spend được aggregate theo campaign/day; booking→lead→session→touch được gắn ở khóa nghiệp vụ, rồi mới tổng hợp.
- **Không nối spend campaign-day trực tiếp với session rồi SUM**: ví dụ làm **1,9m** spend bị thổi lên **16,02m VND**.
- **Không gán booking theo user ID đơn thuần**: u01 có hai leads và hai bookings, join user tạo 4 cặp thay vì hai cặp đúng.
- **Hai source khác nhau có hai định nghĩa khác nhau:** 48 ad clicks và 43 paid sessions không phải “mất đúng 5 clicks”.
- **Dữ liệu minh họa:** 47 sessions, 14 canonical leads, 11 canonical orders, 9 confirmed orders, **7 attributed 30-day bookings**.
- **Kênh trả phí:** **1,9m VND spend** gắn **6 bookings**, **14m VND net booked**, tỷ số **7,37× net booking value/spend**; direct có một booking và **ROAS NA**.
- **B08 ngoài 30 ngày, B11 thiếu lead ID** vẫn cần xuất hiện ở bảng đối soát, không biến mất.
- **Bookings, converted leads và distinct buyers là đơn vị khác nhau**; bảy bookings có sáu buyers, không được gọi cost/booking là CAC.
- **Cửa sổ 7/30/35 ngày lần lượt có 3/7/8 bookings**, nên horizon là thành phần của metric contract.
- **Attribution không chứng minh tác động nhân quả**. Tối ưu ngân sách đáng tin cần kiểm tra revenue/margin thực và thử nghiệm incrementality.

Tư duy **“xác định câu hỏi và grain → chuẩn hóa campaign/UTM và timestamp → chống trùng ID → nối booking→lead→session bằng business key → giữ bucket ngoài cửa sổ/unattributed → aggregate spend riêng → tính KPI đúng denominator → kiểm tra maturity, refund và fanout → diễn giải với giới hạn attribution/causality”** giúp người làm DATA_ANALYTICS nối dữ liệu quảng cáo, lượt truy cập, khách tiềm năng và giao dịch có thể kiểm toán, thay vì tạo ra hiệu suất ảo chỉ vì một câu lệnh join.
