# Đối chiếu doanh số đặt hàng, doanh thu theo quy ước kế toán và dòng tiền

Trong tháng 11, một ứng dụng kết nối khách thuê chỗ ở với chủ nhà có **11.500.000 VND giá trị booking mới được xác nhận**, nhưng có **2.500.000 VND booking bị hủy**, chỉ ghi nhận **770.000 VND phí dịch vụ đã hoàn thành**, trong khi **tiền thuần qua tài khoản thanh toán tăng 2.955.000 VND**. Có phải ba bộ phận đang tính sai?

**Không nhất thiết.** Ba số đo ba sự kiện khác nhau:

- **Doanh số đặt hàng** đo giao dịch mới và điều chỉnh hủy theo **thời điểm đặt/hủy**.
- **Doanh thu được ghi nhận** đo phần công ty có quyền hưởng khi **nghĩa vụ thực hiện theo quy ước kế toán minh họa đã hoàn tất**.
- **Dòng tiền** đo **tiền thực vào/ra** theo thời điểm thu khách, hoàn tiền, thanh toán chủ nhà và phí xử lý.

Một khoản khách trả trước tháng 11 cho kỳ lưu trú tháng 12 có thể **tăng số dư tiền tháng 11** nhưng **chưa tạo doanh thu tháng 11** theo giả định bài. Ngược lại, booking được đặt tháng 10, khách lưu trú tháng 11 và thanh toán cho chủ nhà tháng 11 sẽ **tạo doanh thu tháng 11** dù **không tạo booking mới hoặc thu tiền từ khách trong tháng 11**.

Bài **“Đối chiếu doanh số đặt hàng, doanh thu theo quy ước kế toán và dòng tiền”** thuộc chương **Bán hàng và doanh thu**, module **DATA_ANALYTICS**. Bài minh họa cách chuyển câu hỏi kinh doanh thành hợp đồng số liệu, dùng Python/pandas dựng ledger, đối soát ba đồng hồ, xác định chênh lệch thời điểm và đưa ra khuyến nghị có căn cứ thay vì lấy một cột “total amount” dùng cho mọi báo cáo.

> **Giới hạn quan trọng:** Đây là **ví dụ giả định về một nền tảng đóng vai trò đại lý (*agent*)**, thu tiền khách và hưởng **phí 10% trên booking được thực hiện xong**. Bài **không thay thế chuẩn mực kế toán VAS/IFRS, chính sách ghi nhận doanh thu được kiểm toán hay tư vấn kế toán/thuế**. Nghĩa vụ thực hiện, điều kiện principal/agent, thuế VAT, thời điểm chuyển giao dịch vụ, tiền nhận giữ hộ và phân loại dòng tiền phải được bộ phận Finance/Accounting chấp thuận cho hợp đồng thực tế. Mọi dữ kiện và con số dưới đây là **dữ liệu học tập tự dựng**, không phải tình hình một doanh nghiệp thật.

Các ô Python được soạn cho thực hành, không thực thi tại lượt ghi Markdown này; **STEP 6** sẽ thực hiện vòng kiểm tra nội dung chuyên môn sau đó.

## 1. Mục tiêu học tập

Sau khi học, người đọc có thể:

1. Giải thích **gross bookings** và **net booking movement** khác **revenue** và **cash flow**.
2. Chốt *grain* là **booking**, **lifecycle event**, **service fulfillment**, **cash transaction** hoặc **tháng báo cáo**.
3. Phân biệt **đơn đã xác nhận**, **đơn hủy**, **pending**, **hoàn tiền** và **đơn đã hoàn tất dịch vụ**.
4. Phân biệt **booked-at**, **cancelled-at**, **fulfilled-at**, **cash-at**, **received-at** và **as-of snapshot**.
5. Xác định doanh nghiệp là **principal hay agent** theo bản chất nghĩa vụ; không tự lấy tổng giá trị booking làm doanh thu nếu chỉ được hưởng phí.
6. Tính **giá trị đặt mới**, **cancellation adjustment** và **net booking movement** theo tháng phát sinh nghiệp vụ.
7. Tính **phí nền tảng được ghi nhận** từ booking hoàn tất dịch vụ theo giả định 10%.
8. Tính dòng tiền từ **thu khách − hoàn khách − chi chủ nhà − phí xử lý**.
9. Giải thích vì sao **cash receipts** tháng 11 khác **booking value tháng 11** dù tổng ví dụ tình cờ bằng nhau.
10. Xây **month bridge** giữa booking, recognized revenue và net cash movement.
11. Lập **cumulative cash roll-forward** và đối soát một số khoản tiền **chưa được hưởng** hoặc **chưa thanh toán**.
12. Phân biệt **cash collected on behalf of others**, **refund obligation**, **host payable** và **earned fee**, tránh gọi toàn bộ balance là tiền khả dụng.
13. Tính **độ trễ thu/hoàn/chuyển tiền** và phân tích trường hợp hủy tháng này, hoàn tiền tháng sau.
14. Dedupe retry và kiểm tra khóa giao dịch, thời điểm, các khoản tiền âm/chi phí bất thường.
15. Nhận biết **late arrival**, snapshot revision, refund/chargeback sau ngày khóa và tình huống báo cáo *as-of*.
16. Trình bày **metric contract**, owner và những giả định chưa được xác nhận với Finance.
17. Phân biệt **phí dịch vụ được ghi nhận** với **lợi nhuận**, **GMV**, **giá trị giao dịch** và **số dư tiền**.
18. Đề xuất một dashboard và kiểm soát QA có thể dùng để điều tra chênh lệch, thay vì “ép” ba con số bằng nhau.

## 2. Ba đồng hồ của một giao dịch

### 2.1. Đồng hồ A — đặt hàng và điều chỉnh booking

Khi một khách xác nhận đặt chỗ:

\[
\boxed{
\text{Gross new bookings}_m
=\sum_{i:\,booked\_month_i=m}B_i.
}
\]

Trong đó \(B_i\) là **giá trị booking được xác nhận lúc đặt**, trước các hủy sau đó. Đây là **chỉ số vận hành nhu cầu/đặt hàng**, không tự là một bút toán doanh thu.

Nếu muốn theo dõi **movement theo thời điểm thay đổi**:

\[
\boxed{
\text{Net booking movement}_m
=\text{Gross new bookings}_m
-\text{Value cancelled in month}_m.
}
\]

**Điểm quan trọng:** Một booking đặt **tháng 10** nhưng hủy **tháng 11** tạo **+value tháng 10 và −value tháng 11** trong movement report. Nếu đang báo **“net booked value của cohort booking tháng 10 tính đến một snapshot”**, ta sẽ trừ hủy quay lại **cohort tháng 10**, đó là metric **khác**. Đừng gắn cả hai bảng cùng nhãn “net sales”.

### 2.2. Đồng hồ B — ghi nhận doanh thu theo chính sách minh họa

Giả sử nền tảng đóng vai trò **agent** và nghĩa vụ có quyền hưởng phí 10% **chỉ hoàn thành khi dịch vụ lưu trú đã được thực hiện**. Với booking không bị hủy, đã `fulfilled`:

\[
\boxed{
Revenue_i^{platform}
=10\%\times B_i
\quad\text{tại }fulfilled\_at_i.
}
\]

Chỉ ghi vào tháng dịch vụ **hoàn tất**, không phải tháng khách đặt hoặc trả trước. Khoản còn lại **90%** là nghĩa vụ chuyển cho chủ nhà theo **quy ước vận hành ví dụ**, không phải doanh thu của nền tảng.

Giả định này được dùng để **học cách phân kỳ**. Trong thực tế:

- Việc là **agent/principal** cần đánh giá từ hợp đồng và trách nhiệm kiểm soát dịch vụ, không phải chỉ vì gọi sản phẩm là “marketplace”.
- Nghĩa vụ dịch vụ có thể hoàn thành **tại booking, trong thời gian lưu trú, khi check-in/check-out, hoặc thời điểm khác** tùy hợp đồng/chuẩn mực.
- Phí hủy/đền bù, thuế, vouchers, khuyến mãi, tiền thu hộ và khoản hoàn theo tranh chấp có thể phải ghi nhận riêng.
- **Không mặc định 10% × mọi booking confirmed = revenue**.

### 2.3. Đồng hồ C — tiền mặt và ngân hàng

Trong mô hình clearing tiền thực qua tài khoản của ví dụ:

\[
\boxed{
NetCashFlow_m
=CashReceipts_m
-CustomerRefunds_m
-HostPayouts_m
-ProcessorFeesPaid_m.
}
\]

Nó đo **biến động tiền thực của luồng thanh toán mô phỏng**. Không nên gọi công thức này **cash flow from operations trên báo cáo tài chính chính thức** khi chưa xử lý phân loại tiền giữ hộ, tài khoản restricted, settlement receivables, tài sản/nợ và chuẩn mực kế toán.

**Tiền vào ngân hàng ≠ doanh thu:** Một khoản **5.000.000 VND** khách trả tháng 11 cho kỳ ở tháng 12 làm cash receipts tăng ngay, trong khi theo giả định chưa có phần **500.000 VND phí nền tảng** được ghi nhận cho tới khi dịch vụ hoàn thành.

### 2.4. Sơ đồ một booking có ba dòng thời gian

~~~text
KHÁCH CHỌN CHỖ                 DỊCH VỤ                     TIỀN / NGÂN HÀNG
-------------------           ------------------          -------------------------
Booking confirmed (B)         Stay fulfilled              Customer receipt (+B)
    |                              |                      Processor fee (−1%B)
    |                              |                      Host payout (−90%B)
    v                              v                            |
Gross booked value            Earned platform fee              v
theo booked_at               10% × eligible value        Net cash movement
    |
    +--> Hủy trước stay?  ----> Không có earned fee     Refund (−B, ngày hoàn)
         cancellation movement theo ngày hủy            có thể khác ngày hủy
~~~

Ba mũi tên không buộc cùng ngày. **Một booking có thể có doanh số trước, tiền trước, doanh thu sau**; hoặc doanh số giảm tháng này và tiền hoàn đi tháng kế tiếp.

## 3. Hợp đồng metric, phạm vi và dữ liệu nguồn

### 3.1. Thời điểm và điều kiện của ví dụ

| Thành phần | Quy ước | Hệ quả |
| --- | --- | --- |
| **Ngày chốt dữ liệu** | **10/12/2026 00:00 UTC** | Chỉ event xảy ra trước ngày chốt |
| **Tháng trọng tâm** | **10/2026, 11/2026** | So ba thước đo cùng từng tháng lịch |
| **Điểm bắt đầu ledger giả định** | 01/09/2026 | Không có số dư tiền mở đầu trước 01/09 |
| **Booking mới** | Xác nhận đặt và gán `booking_id` | Đếm một lần cho mỗi order logic |
| **Hủy** | `cancelled_at_utc` hợp lệ trước fulfillment | Giảm booking movement tại tháng hủy |
| **Fulfillment** | `fulfilled_at_utc` thực tế và không hủy | Trigger revenue theo policy demo |
| **Refund** | Tiền hoàn thực tế khỏi tài khoản | Giảm cash theo **ngày thực hoàn** |
| **Payout** | Tiền thực chuyển chủ nhà | Giảm cash tại ngày payout |
| **Processor fee** | 1% trên **mọi customer receipt** đã ghi | Expense/cash out ngay ngày thu trong demo |
| **Refund policy** | Hủy hoàn toàn bộ; phí xử lý **không được hoàn lại** | Thu phí cả booking hủy |
| **Fee platform** | 10% trên giá trị stay đã hoàn thành | Không nhận commission trên booking hủy |
| **Currency** | VND, số tiền integer | Không tự quy đổi FX |
| **Tax/VAT** | **Bỏ qua trong ví dụ** | Không dùng trực tiếp làm financial statements |

Thời điểm booking, sự kiện dịch vụ và cash entry dùng **ngày UTC**; code chuẩn hóa thành timezone-aware timestamp. Với dữ liệu thật phải phân biệt chính xác **event time** và **ingestion time**, các bút toán đảo, khoản trả góp, chargeback, partial refund và cut-off timezone địa phương.

### 3.2. Bảng dữ liệu và grain

| Tầng | Một hàng (*grain*) | Khóa | Nguồn chuẩn nên dùng |
| --- | --- | --- | --- |
| `bookings` | Một booking logic | `booking_id` | Booking backend, lifecycle đã chuẩn hóa |
| `booking_movements` | Một lần **đặt** hoặc **hủy** | `movement_id` | Booking lifecycle events |
| `fulfilled_fees` | Một booking fulfilled đủ điều kiện | `booking_id` | Fulfillment/service ledger + hợp đồng |
| `raw_cash_events` | Một log tiền vào/ra, có thể retry | `event_id` | Payment/processor/bank source |
| `canonical_cash_events` | Một cash transaction logic | `event_id` | Dedupe và đối soát thực trả/thu |
| `month_bridge` | Một tháng UTC | `month_utc` | Các nguồn đã aggregate độc lập |
| `close_reconciliation` | Một ngày khóa sổ | `as_of_utc` | Tổng tồn, nghĩa vụ thanh toán và phần phí đã kiếm |

**Không join `bookings` trực tiếp vào mọi cash event rồi SUM booking value.** Một booking có thể có **thu khách, phí processor, refund, payout**, khiến cùng booking amount bị nhân theo số cash rows. Tương tự, join từ booking sang nhiều dòng service fulfillment có thể double-count revenue nếu không kiểm tra uniqueness/policy.

### 3.3. Các chỉ số không được đồng nhất

| Tên hiển thị đề xuất | Tử số | Tính theo ngày | Không phải |
| --- | --- | --- | --- |
| **Gross newly confirmed booking value** | Tổng face value đơn mới | `booked_at` | Revenue hoặc cash |
| **Cancellation adjustment** | Giá trị đơn hủy (âm) | `cancelled_at` | Refund thực chuyển |
| **Net booking movement** | Đặt mới trừ hủy theo thời điểm | booking/cancellation event | Net bookings của một cohort tại as-of |
| **Recognized platform commission** | 10% giá trị booking fulfilled | `fulfilled_at` | Gross booking amount |
| **Customer cash receipts** | Tiền khách thực thanh toán | `cash_at` của receipt | Doanh thu đã kiếm |
| **Refund cash outflow** | Tiền thực hoàn khách | `cash_at` của refund | Cancellation movement theo tháng |
| **Host cash payouts** | Tiền đã chuyển chủ nhà | `cash_at` của payout | Chi phí bán hàng thuộc nền tảng trong mọi mô hình |
| **Net cash clearing flow** | Receipt−refund−payout−processor fee | cash event date | Free cash flow, lợi nhuận |
| **Outstanding host obligation** | Khoản phải chuyển chủ nhà còn giữ | snapshot + policy | Số dư khả dụng |
| **Processor fee expense** | 1% receipt trong demo | receipt event date | Chi phí đầy đủ của nền tảng |

## 4. Dữ liệu booking giả định: chín đơn, hai đơn hủy

### 4.1. Booking đã xác nhận ban đầu

Tất cả chín booking B01–B09 đều **được chấp nhận/xác nhận tại ngày booked**. B04 và B09 **sau đó bị hủy trước ngày dịch vụ**, nên không có platform commission theo contract.

| Booking | Booked (UTC) | Dự kiến lưu trú / hoàn thành | Giá trị lúc đặt (VND) | Trạng thái đến 10/12 |
| --- | --- | --- | ---: | --- |
| **B01** | 28/09 | **08/10** | **2.000.000** | Fulfilled |
| **B02** | 03/10 | **10/10** | **3.000.000** | Fulfilled |
| **B03** | 20/10 | **05/11** | **4.000.000** | Fulfilled |
| **B04** | 25/10 | 14/11 | **1.500.000** | **Cancelled 02/11** |
| **B05** | 04/11 | **18/11** | **2.500.000** | Fulfilled |
| **B06** | 12/11 | **05/12** | **5.000.000** | Fulfilled |
| **B07** | 20/11 | **24/11** | **1.200.000** | Fulfilled |
| **B08** | 29/11 | **09/12** | **1.800.000** | Fulfilled, **chưa payout tới 10/12** |
| **B09** | 28/11 | 15/12 | **1.000.000** | **Cancelled 29/11** |
| **Tổng đặt mới** | | | **22.000.000** | **9 bookings** |

Tổng giá trị hai booking bị hủy:

\[
B04+B09=1.500.000+1.000.000
=\boxed{2.500.000\text{ VND}}.
\]

Bảy booking fulfilled hợp lệ có tổng face value:

\[
\boxed{
22.000.000-2.500.000
=19.500.000\text{ VND}.
}
\]

**Không có nghĩa “doanh thu 19,5 triệu”.** Trong mô hình agent của bài, nền tảng chỉ hưởng phí 10%, tức **1,95 triệu VND** sau khi tất cả bảy kỳ lưu trú được hoàn tất. Phần **17,55 triệu VND** theo giả định là giá trị phải chuyển cho các chủ nhà.

### 4.2. Tiền của từng booking: ngày khách trả, ngày hoàn, ngày payout

| Booking | Khách trả tiền | Tiền nhận | Refund thực chi | Tiền trả chủ nhà |
| --- | --- | ---: | --- | --- |
| B01 | **28/09** | 2.000.000 | — | **1.800.000 ngày 12/10** |
| B02 | **03/10** | 3.000.000 | — | **2.700.000 ngày 15/10** |
| B03 | **20/10** | 4.000.000 | — | **3.600.000 ngày 10/11** |
| B04 | **25/10** | 1.500.000 | **1.500.000 ngày 04/11** | Không |
| B05 | **04/11** | 2.500.000 | — | **2.250.000 ngày 20/11** |
| B06 | **12/11** | 5.000.000 | — | **4.500.000 ngày 08/12** |
| B07 | **21/11** | 1.200.000 | — | **1.080.000 ngày 29/11** |
| B08 | **29/11** | 1.800.000 | — | **Chưa chuyển trước cutoff** |
| B09 | **28/11** | 1.000.000 | **1.000.000 ngày 01/12** | Không |
| **Tổng trước cutoff** | | **22.000.000** | **2.500.000** | **15.930.000** |

Phí processor giả định **1%** của từng receipt đã thu: tổng \(\boxed{220.000\text{ VND}}\), kể cả hai booking sau hủy (phí không được hoàn lại). Do đó số dư tiền qua luồng clearing, giả sử **mở đầu bằng 0** và không có giao dịch khác:

\[
22.000.000
-2.500.000
-15.930.000
-220.000
=\boxed{3.350.000\text{ VND}}.
\]

Đến 10/12, B08 đã hoàn tất dịch vụ 09/12 nhưng host payout **1.620.000 VND** chưa thực chuyển. **Số dư 3,35 triệu VND không phải toàn bộ tiền có thể sử dụng**, vì trong đó còn nghĩa vụ chuyển cho chủ nhà.

## 5. Đối chiếu doanh số booking theo tháng

### 5.1. Mỗi booking mới tạo một movement dương

| Tháng booked UTC | Booking mới | Gross new bookings |
| --- | --- | ---: |
| **09/2026** | B01 | **2.000.000** |
| **10/2026** | B02, B03, B04 | **8.500.000** |
| **11/2026** | B05, B06, B07, B08, B09 | **11.500.000** |
| **Tổng** | **9** | **22.000.000** |

**Không loại B04/B09 ra khỏi gross new bookings ở tháng đặt**, vì yêu cầu metric là **giá trị đã được xác nhận ban đầu tại booked-at**. Nếu muốn *gross accepted after screening* với trạng thái tại as-of, đó là một contract khác và phải được đặt tên khác.

### 5.2. Cancellation adjustment theo tháng hủy

| Tháng cancellation UTC | Booking hủy | Giá trị điều chỉnh |
| --- | --- | ---: |
| **10/2026** | — | **0** |
| **11/2026** | B04 và B09 | **−2.500.000** |
| **12/2026** | — | **0** |

Vì B04 đặt tháng 10 và hủy tháng 11, nên:

\[
\begin{aligned}
NetBookingMovement_{Oct}
&=8.500.000-0\\
&=\boxed{8.500.000},\\
NetBookingMovement_{Nov}
&=11.500.000-2.500.000\\
&=\boxed{9.000.000}\ \text{VND}.
\end{aligned}
\]

Tổng movement tháng 9–11:

\[
2.000.000+8.500.000+9.000.000
=\boxed{19.500.000\text{ VND}},
\]

bằng giá trị bảy booking không hủy ở snapshot. Đây là phép kiểm tra đối soát của **cả giai đoạn**, không có nghĩa net movement từng tháng sẽ bằng service value hay cash trong tháng.

### 5.3. Cách nhìn theo cohort booking khác bảng movement

Nếu lấy **cohort đặt tháng 10** tại snapshot 10/12:

- Gross cohort Oct = **8,5m** (B02/B03/B04).
- Hủy phát sinh sau đó của cohort Oct = **1,5m** (B04).
- **Net booked value của cohort Oct tại snapshot = 7,0m**, không phải **8,5m Oct net movement**.

Với cohort đặt tháng 11:

- Gross cohort Nov = **11,5m**.
- Hủy B09 thuộc cùng cohort = **1,0m**.
- **Net booked value cohort Nov tại snapshot = 10,5m**, không phải **9,0m Nov net movement**.

**Hai bảng đều hợp lý** nếu tên metric, trục thời gian và mục đích rõ. Đừng lấy 7,0m cohort Oct và 9,0m movement Nov rồi cộng như cùng một loại chỉ số.

## 6. Ghi nhận doanh thu minh họa theo ngày hoàn thành dịch vụ

### 6.1. Booking đã hoàn thành và phần nền tảng hưởng

Với mỗi booking **không hủy và fulfilled**, giả định phí nền tảng 10%:

| Booking | Fulfilled UTC | Face value VND | Platform commission 10% | Host share 90% |
| --- | --- | ---: | ---: | ---: |
| B01 | **08/10** | 2.000.000 | **200.000** | 1.800.000 |
| B02 | **10/10** | 3.000.000 | **300.000** | 2.700.000 |
| B03 | **05/11** | 4.000.000 | **400.000** | 3.600.000 |
| B05 | **18/11** | 2.500.000 | **250.000** | 2.250.000 |
| B07 | **24/11** | 1.200.000 | **120.000** | 1.080.000 |
| B06 | **05/12** | 5.000.000 | **500.000** | 4.500.000 |
| B08 | **09/12** | 1.800.000 | **180.000** | 1.620.000 |
| **Tổng** | | **19.500.000** | **1.950.000** | **17.550.000** |

B04/B09 không hoàn tất dịch vụ, không nhận platform commission trong giả định. Trong kế toán thật, **cancellation fees, partial fulfillment, variable consideration hay refund penalties** có thể cần xử lý khác, nhưng không được tự bịa ở ví dụ.

### 6.2. Revenue theo tháng hoàn thành

| Tháng fulfillment | Booking | Recognized platform fee |
| --- | --- | ---: |
| **10/2026** | B01, B02 | **500.000 VND** |
| **11/2026** | B03, B05, B07 | **770.000 VND** |
| **12/2026 tới 10/12** | B06, B08 | **680.000 VND** |
| **Tổng tới cutoff** | **7 bookings** | **1.950.000 VND** |

Trong tháng 10, doanh thu có B01 **đặt từ tháng 9**. Trong tháng 11, doanh thu có B03 **đặt từ tháng 10**. Trong tháng 12, doanh thu có B06/B08 **đặt tháng 11**.

**Sai lầm phổ biến:** lấy **10% × net booking movement tháng 11 = 900.000 VND** rồi gọi là “doanh thu theo kế toán tháng 11”. Nó không bằng **770.000 VND** vì movement được neo theo booking/cancellation, còn revenue neo theo **fulfillment** và **performance obligation**. Chênh 130.000 VND **không phải lỗi tính toán**; hai đại lượng khác hợp đồng.

### 6.3. Principal vs agent: tại sao không nhân bừa?

Trong ví dụ, nền tảng **không phải người cung cấp dịch vụ thuê chỗ ở chính theo hợp đồng giả định**, chỉ nhận **phí điều phối** 10%. Nếu ở một sản phẩm khác doanh nghiệp là **principal**, doanh thu có thể được đánh giá trên **gross consideration** phù hợp, nhưng vẫn phải xét nghĩa vụ, refunds, taxes, discounts và revenue recognition timing. **Không đơn giản “đổi agent thành principal → doanh thu = mọi tiền khách trả ngay”**.

Các câu hỏi bắt buộc có xác nhận của Finance:

- Ai chịu trách nhiệm chính với khách về việc cung cấp chỗ ở?
- Ai kiểm soát dịch vụ **trước khi chuyển giao**?
- Ai chịu rủi ro tồn kho/cung ứng/chất lượng và quyền định giá?
- Hợp đồng quy định khoản phí của nền tảng và chủ nhà như thế nào?
- Nghĩa vụ hoàn thành tại booking, check-in, từng ngày ở, checkout hay lúc khác?
- VAT, phí môi giới, tiền đặt cọc, phí hủy và refund dự kiến được phân loại ra sao?

Bài học không quyết định những câu hỏi này thay bộ phận phụ trách chuẩn mực và hợp đồng.

## 7. Đối chiếu dòng tiền theo ngày thực thu/chi

### 7.1. Thu khách, hoàn tiền, chuyển chủ nhà và phí processor

Theo hợp đồng tiền của ví dụ:

| Tháng cash event | Customer receipts | Refunds paid | Host payouts paid | Processor fees paid | **Net cash movement** |
| --- | ---: | ---: | ---: | ---: | ---: |
| **09/2026** | **2.000.000** | 0 | 0 | **20.000** | **+1.980.000** |
| **10/2026** | **8.500.000** | 0 | **4.500.000** | **85.000** | **+3.915.000** |
| **11/2026** | **11.500.000** | **1.500.000** | **6.930.000** | **115.000** | **+2.955.000** |
| **12/2026 tới cutoff** | 0 | **1.000.000** | **4.500.000** | 0 | **−5.500.000** |
| **Tổng từ 01/09** | **22.000.000** | **2.500.000** | **15.930.000** | **220.000** | **+3.350.000** |

**Đừng nhầm “November receipts = November new bookings = 11,5m” là quy luật.** Đây là sự trùng tình cờ do lịch thanh toán ví dụ: mọi booking tháng 11 được trả trong tháng 11 (dù B07 trả sau ngày đặt một ngày). Trong thực tế, có prepayment, split payments, BNPL, cash settlement delays và nhiều khoản trả sau.

### 7.2. Tại sao tháng 11 hủy 2,5m nhưng refund thực chi chỉ 1,5m?

- **B04:** đặt 25/10, **hủy 02/11**, **hoàn khách 04/11** ⇒ cancellation −1,5m và cash refund −1,5m cùng tháng 11.
- **B09:** đặt 28/11, **hủy 29/11**, **hoàn khách 01/12** ⇒ cancellation −1m **tháng 11**, nhưng cash refund −1m **tháng 12**.

Vì vậy:

\[
\text{Nov cancellation adjustment}=\boxed{-2{,}5m},
\qquad
\text{Nov cash refunds}=\boxed{-1{,}5m}.
\]

Phần còn lại **1m** tạo **nghĩa vụ hoàn trả** ở ngày 30/11 trong bảng đối soát vận hành. Nếu chỉ nhìn cash ledger để tính cancellation tháng 11, analyst sẽ **bỏ sót B09** cho đến tháng sau.

### 7.3. Tại sao tiền payout tháng 11 không bằng 90% doanh thu hay booking mới tháng 11?

Host payouts tháng 11 gồm:

- B03 **3,6m**: booking **tháng 10**, fulfilled 05/11, trả chủ nhà 10/11.
- B05 **2,25m**: booking tháng 11, fulfilled 18/11, payout 20/11.
- B07 **1,08m**: booking tháng 11, fulfilled 24/11, payout 29/11.

Tổng:

\[
3.600.000+2.250.000+1.080.000
=\boxed{6.930.000\text{ VND}}.
\]

B06 và B08 được khách trả tiền tháng 11 nhưng thuộc **dịch vụ tháng 12**; chủ nhà nhận sau hoặc còn pending theo chính sách. Do đó **host payout tháng 11** không thể tính bằng **90% × gross bookings tháng 11**.

## 8. Bảng bridge tháng 10 và tháng 11

| Metric (VND, dữ liệu giả định) | Tháng 10 | Tháng 11 |
| --- | ---: | ---: |
| **Booking mới được xác nhận** | **8.500.000** | **11.500.000** |
| **Giảm do hủy theo tháng hủy** | **0** | **−2.500.000** |
| **Net booking movement** | **8.500.000** | **9.000.000** |
| **Phí nền tảng đã earned theo fulfilled date** | **500.000** | **770.000** |
| **Tiền khách thực nộp** | **8.500.000** | **11.500.000** |
| **Tiền hoàn thực chuyển** | **0** | **1.500.000** |
| **Tiền trả chủ nhà** | **4.500.000** | **6.930.000** |
| **Phí xử lý đã trả** | **85.000** | **115.000** |
| **Net cash movement** | **+3.915.000** | **+2.955.000** |

Dùng bảng này để trả lời:

- **Tháng 11 có booking mới tăng không?** Có trong dữ liệu dựng: 11,5m so với 8,5m. Nhưng với 2 tháng rất nhỏ và mùa vụ khác nhau, không suy tăng trưởng bền vững.
- **Net booking movement có tăng không?** 9,0m so với 8,5m, mức tăng nhỏ hơn gross new bookings do các hủy tháng 11.
- **Phí được ghi nhận có tăng không?** 770k so với 500k, nhưng tháng revenue dựa trên dịch vụ hoàn thành, không cùng cohort booking mới.
- **Dòng tiền thuần có tăng không?** Không: **2,955m thấp hơn 3,915m** vì host payouts và refunds theo lịch khác.
- **Profit có tăng không?** **Không thể trả lời** từ ba metric này nếu chưa có đầy đủ chi phí vận hành, taxes, personnel, dự phòng, thuế và chính sách kế toán.

## 9. Đối soát số dư và tiền chưa phải phần được hưởng

### 9.1. Số dư clearing giả định từ mức mở đầu bằng 0

Từ các cash events đã ghi:

\[
\begin{aligned}
Cash_{Sep30}&=1{,}980m,\\
Cash_{Oct31}&=1{,}980+3{,}915
=\boxed{5{,}895m},\\
Cash_{Nov30}&=5{,}895+2{,}955
=\boxed{8{,}850m},\\
Cash_{Dec09}&=8{,}850-5{,}500
=\boxed{3{,}350m}.
\end{aligned}
\]

Đây là **rolling clearing cash** trong mô hình đóng kín giả định; **không phải số dư tài khoản ngân hàng đã đối chiếu sao kê thực** và chưa xét clearing pending, escrow/restricted cash hoặc phí/tax khác.

### 9.2. Đối soát tồn cuối tháng 10

Tại **31/10**:

- Tiền đã nhận cho B03 **4,0m** nhưng stay dự kiến 05/11 ⇒ **chưa earned** theo policy.
- Tiền đã nhận cho B04 **1,5m**, chưa hủy ở 31/10 ⇒ tiền gắn với nghĩa vụ dịch vụ/khả năng refund.
- Tổng tiền chờ xử lý dịch vụ **5,5m**.
- Phí nền tảng đã earned từ B01/B02 **0,5m**.
- Phí processor đã trả từ 09–10/2026 là **0,105m**.

Kiểm tra:

\[
\boxed{
5{,}895m
=5{,}500m
+\bigl(0{,}500m-0{,}105m\bigr).
}
\]

**Không gọi toàn bộ 5,895m là lợi nhuận hoặc tiền công ty được tự do sử dụng.**

### 9.3. Đối soát tồn cuối tháng 11

Tại **30/11**:

- B06: **5,0m** khách trả, stay tháng 12; chưa earned trong tháng 11.
- B08: **1,8m** khách trả, stay tháng 12; chưa earned trong tháng 11.
- B09: hủy 29/11 nhưng **1,0m chưa hoàn** cho khách tới 01/12.
- Tổng tiền gắn với nghĩa vụ **chưa phục vụ hoặc phải hoàn**: \(5+1{,}8+1=\boxed{7{,}8m}\).
- Commission đã earned từ B01, B02, B03, B05, B07: \(0{,}5+0{,}77=\boxed{1{,}27m}\).
- Processor fees đã chi từ tháng 9–11: \(0{,}02+0{,}085+0{,}115=\boxed{0{,}22m}\).
- Phần earned sau phí processor minh họa: \(1{,}27-0{,}22=\boxed{1{,}05m}\).

Do đó:

\[
\boxed{
Cash_{Nov30}=7{,}8m+1{,}05m
=\boxed{8{,}85m}.
}
\]

**Đây là phân rã dòng tiền vận hành minh họa, KHÔNG phải bút toán kế toán hay danh sách liability theo IFRS/VAS.** Việc phân loại tiền khách nộp, nghĩa vụ đối với chủ nhà/khách, platform deferred fees, cash held on behalf of others phải do Finance xác định theo hợp đồng và chuẩn mực.

### 9.4. Đối soát tại cutoff 10/12

Đến **09/12**:

- B09 đã được hoàn **1,0m** cho khách (01/12).
- B06 đã payout cho chủ nhà **4,5m** (08/12).
- B06 và B08 **đã hoàn tất dịch vụ** ngày 05/12 và 09/12, nên commission của cả hai **0,68m** được earned trong tháng 12.
- B08 **vẫn chưa payout 1,62m** cho chủ nhà.

Vì vậy:

\[
\boxed{
Cash_{Dec09}=3{,}35m
=1{,}62m\ (\text{host payout B08 chưa chuyển})
+1{,}73m.
}
\]

Trong đó:

\[
1{,}73m
=1{,}95m\ (\text{tổng commission đã earned})
-0{,}22m\ (\text{processor fees đã chi}).
\]

**1,73m chỉ là chênh lệch sau một loại chi phí trong mô hình**, không phải lợi nhuận cuối cùng và không xét thuế/overhead/chi phí marketing/điều chỉnh sau cutoff.

## 10. Các cách diễn giải sai thường dẫn đến quyết định sai

| Phát biểu sai | Lý do | Cách nói đúng |
| --- | --- | --- |
| “Booking tháng 11 11,5m nên doanh thu công ty 11,5m” | Công ty là agent trong ví dụ; có hủy/fulfillment | Gross new booking value 11,5m; phí earned 0,77m |
| “10% × net booking movement tháng 11 là revenue” | Hai đồng hồ khác nhau | 0,9m fee proxy theo movement ≠ 0,77m fee earned |
| “Khách trả 5m cho B06 thì revenue 5m” | Khách thanh toán trước dịch vụ | Revenue demo chỉ 0,5m khi stay Dec05 completed |
| “Cash tháng 11 2,955m là lợi nhuận” | Bao gồm tiền khách trả trước và payout/refund timing | Net clearing cash movement, không phải profit |
| “Công ty có 8,85m cuối tháng 11 để dùng tùy ý” | 7,8m gắn với nghĩa vụ chưa phục vụ/hoàn | Đối soát obligations và quyền sử dụng tiền |
| “Hủy booking 1m tháng 11 nên refund 1m tháng 11” | B09 hoàn thực ngày 01/12 | Hủy November, refund cash December |
| “B04 hủy tháng 11 thì phải xóa booking tháng 10” | Metric gross new bookings là event tại ngày đặt | Giữ +1,5m Oct, −1,5m Nov ở movement view |
| “Net booked cohort October = 8,5m” | B04 sau đó hủy | Tại 10/12 cohort Oct net còn 7m |
| “Payout tháng 11 = 90% × booking tháng 11” | Booking và payout chéo tháng | Dùng payout ledger theo cash date |
| “Cùng booking có bốn cash events nên bốn đơn hàng” | Sai grain/many-to-many | Count unique booking ID |
| “Refund processor fee chắc được trả lại khi hủy” | Fee policy có thể không hoàn | Ví dụ phí 1% không được hoàn, cần contract thực |
| “Processor fee 1% đủ để tính margin” | Thiếu nhiều loại chi phí | Chỉ phần earned sau phí xử lý |
| “Principal hay agent chỉ khác take-rate” | Là đánh giá nghĩa vụ và kiểm soát | Finance cần phê duyệt revenue recognition |
| “Gộp VAT vào commission doanh thu” | Thuế có phân loại riêng | Chốt policy VAT/tax |
| “Tiền khách vào processor là tiền đã vào ngân hàng” | Settlement delay, reserves | Cash source-of-truth phải đúng loại tiền |
| “Event được nhận ngày 01/12 thì là doanh thu tháng 12” | Ingestion ≠ service fulfilled | Recognition theo effective event/policy |
| “Một bảng là đúng, hai bảng khác phải chỉnh cho bằng” | Booking, revenue, cash đo khác đại lượng | Bridge và reconciliation, không ép bằng |
| “Nhóm đã paid nhưng chưa fulfilled được ghi earned” | Sai contract ở ví dụ | Giữ unearned obligation tới fulfillment |
| “Lấy gross price cho người bán hàng làm revenue P&L” | Sales performance và revenue kế toán khác | Tách metric name, owner, source, accounting policy |
| “Tổng bank 3,35m = free cash” | Còn payout B08 1,62m | Trình bày nghĩa vụ và bank balance riêng |

## 11. Thực hành Python: ba đồng hồ từ ledger dữ liệu giả định

Các ô sau dùng **Python 3, pandas và NumPy**, tự tạo toàn bộ dữ liệu. Không có input ngoài. Mỗi assertion minh họa một điều kiện QA để người học **chạy và đối soát ở bước thực hành**; tại lượt soạn tài liệu này **không thực thi Python**.

### Ô 1 — Chốt as-of, tỷ lệ và đơn vị VND

~~~python
import numpy as np
import pandas as pd

AS_OF = pd.Timestamp("2026-12-10T00:00:00Z")
START_AT = pd.Timestamp("2026-09-01T00:00:00Z")
AGENT_FEE_BPS = 1_000  # 10%, trên 10_000 basis points.
PROCESSOR_FEE_BPS = 100  # 1%.
METRIC_VERSION = "booking_vs_fulfilled_fee_vs_cash_v1"

assert AGENT_FEE_BPS == 1_000
assert PROCESSOR_FEE_BPS == 100
assert START_AT < AS_OF
assert AS_OF.tzinfo is not None

def utc_date(text):
    return pd.Timestamp(text, tz="UTC") if text else pd.NaT

def pct_amount(amount_vnd, basis_points):
    """Dữ liệu dựng chia hết để kết quả chính xác là số VND."""
    result = int(amount_vnd) * int(basis_points)
    if result % 10_000 != 0:
        raise ValueError("Demo cần phần tiền chia hết VND")
    return result // 10_000

print("Metric:", METRIC_VERSION)
print("AS_OF exclusive:", AS_OF)
~~~

Cần dùng integer VND hoặc `Decimal` phù hợp khi làm financial ledger thực, **không lưu tiền ghi sổ dạng float**. Trong ví dụ, tất cả giá trị chia hết cho 1% và 10%, giúp đối soát không cần xử lý residual/rounding.

### Ô 2 — Dựng 9 booking theo lifecycle, giữ cả 2 hủy

~~~python
booking_specs = [
    # booking, user, booked, planned stay, gross, cancelled, fulfilled
    ("B01", "u01", "2026-09-28", "2026-10-08",
     2_000_000, None, "2026-10-08"),
    ("B02", "u02", "2026-10-03", "2026-10-10",
     3_000_000, None, "2026-10-10"),
    ("B03", "u03", "2026-10-20", "2026-11-05",
     4_000_000, None, "2026-11-05"),
    ("B04", "u04", "2026-10-25", "2026-11-14",
     1_500_000, "2026-11-02", None),
    ("B05", "u05", "2026-11-04", "2026-11-18",
     2_500_000, None, "2026-11-18"),
    ("B06", "u06", "2026-11-12", "2026-12-05",
     5_000_000, None, "2026-12-05"),
    ("B07", "u07", "2026-11-20", "2026-11-24",
     1_200_000, None, "2026-11-24"),
    ("B08", "u08", "2026-11-29", "2026-12-09",
     1_800_000, None, "2026-12-09"),
    ("B09", "u09", "2026-11-28", "2026-12-15",
     1_000_000, "2026-11-29", None),
]

bookings = pd.DataFrame(booking_specs, columns=[
    "booking_id", "user_id", "booked_date",
    "planned_stay_date", "gross_booking_vnd",
    "cancelled_date", "fulfilled_date",
])

for src, dest in [
    ("booked_date", "booked_at_utc"),
    ("planned_stay_date", "planned_stay_at_utc"),
    ("cancelled_date", "cancelled_at_utc"),
    ("fulfilled_date", "fulfilled_at_utc"),
]:
    bookings[dest] = pd.to_datetime(
        bookings[src], utc=True
    )

bookings["is_cancelled"] = (
    bookings["cancelled_at_utc"].notna()
)
bookings["is_fulfilled"] = (
    bookings["fulfilled_at_utc"].notna()
)
bookings["platform_fee_vnd"] = bookings[
    "gross_booking_vnd"
].map(lambda value: pct_amount(value, AGENT_FEE_BPS))
bookings["host_share_vnd"] = (
    bookings["gross_booking_vnd"]
    - bookings["platform_fee_vnd"]
)

assert len(bookings) == 9
assert bookings["booking_id"].is_unique
assert bookings["user_id"].is_unique  # chỉ đúng trong demo.
assert bookings["gross_booking_vnd"].sum() == 22_000_000
assert int(bookings["is_cancelled"].sum()) == 2
assert int(bookings["is_fulfilled"].sum()) == 7

print(bookings[[
    "booking_id", "booked_at_utc", "cancelled_at_utc",
    "fulfilled_at_utc", "gross_booking_vnd",
]].to_string(index=False))
~~~

**Một user có thể có nhiều booking** trong hệ thống thực: `bookings.user_id` chỉ unique vì bộ dữ liệu dựng, không bao giờ dùng nó thay khóa `booking_id` khi dựng source-of-truth.

### Ô 3 — Kiểm tra lifecycle, không cho hủy rồi lại earned

~~~python
cancelled = bookings.loc[
    bookings["is_cancelled"]
].copy()
active_fulfilled = bookings.loc[
    bookings["is_fulfilled"]
    & ~bookings["is_cancelled"]
    & bookings["fulfilled_at_utc"].lt(AS_OF)
].copy()

assert not bookings.loc[
    bookings["is_cancelled"], "is_fulfilled"
].any()
assert bookings["booked_at_utc"].lt(AS_OF).all()
assert bookings["booked_at_utc"].lt(
    bookings["planned_stay_at_utc"]
).all()
assert (
    cancelled["cancelled_at_utc"]
    > cancelled["booked_at_utc"]
).all()
assert (
    cancelled["cancelled_at_utc"]
    < cancelled["planned_stay_at_utc"]
).all()
assert (
    active_fulfilled["fulfilled_at_utc"]
    >= active_fulfilled["booked_at_utc"]
).all()

assert len(cancelled) == 2
assert len(active_fulfilled) == 7
assert int(cancelled["gross_booking_vnd"].sum()) == (
    2_500_000
)
assert int(
    active_fulfilled["gross_booking_vnd"].sum()
) == 19_500_000
assert (
    active_fulfilled["booking_id"].nunique()
    + cancelled["booking_id"].nunique()
) == 9

print("Cancelled:", cancelled["booking_id"].tolist())
print("Fulfilled:", active_fulfilled["booking_id"].tolist())
~~~

Trong production, `status` không nên chỉ là một cột text cuối cùng nếu có **nhiều thay đổi lifecycle**. Cần event history, hiệu lực trạng thái và logic kiểm soát double-reversal.

### Ô 4 — Tạo booking movement events dương và âm

~~~python
movement_rows = []

for booking in bookings.itertuples(index=False):
    movement_rows.append({
        "movement_id": f"NEW-{booking.booking_id}",
        "booking_id": booking.booking_id,
        "movement_at_utc": booking.booked_at_utc,
        "movement_type": "NEW_CONFIRMED",
        "signed_booking_vnd": int(booking.gross_booking_vnd),
    })

    if bool(booking.is_cancelled):
        movement_rows.append({
            "movement_id": f"CANCEL-{booking.booking_id}",
            "booking_id": booking.booking_id,
            "movement_at_utc": booking.cancelled_at_utc,
            "movement_type": "CANCEL",
            "signed_booking_vnd": -int(
                booking.gross_booking_vnd
            ),
        })

movements = pd.DataFrame(movement_rows)
movements["month_utc"] = (
    movements["movement_at_utc"].dt.strftime("%Y-%m")
)

assert len(movements) == 11  # 9 new + 2 cancel.
assert movements["movement_id"].is_unique
assert int(movements["signed_booking_vnd"].sum()) == (
    19_500_000
)
assert movements["movement_at_utc"].lt(AS_OF).all()

print(movements.sort_values(
    ["movement_at_utc", "movement_id"]
).to_string(index=False))
~~~

**Đơn hủy được ghi vào tháng có cancellation event**, không phải tự động sửa sự kiện `NEW_CONFIRMED` nguyên thủy. Khi cần phân tích **cohort theo booked month tại snapshot**, dùng bảng riêng theo booking ID và trạng thái as-of.

### Ô 5 — Tính gross booked, cancellations và net movement

~~~python
booked_monthly = (
    movements.groupby(
        ["month_utc", "movement_type"]
    )["signed_booking_vnd"]
    .sum()
    .unstack("movement_type", fill_value=0)
    .rename(columns={
        "NEW_CONFIRMED": "gross_new_bookings_vnd",
        "CANCEL": "cancel_adjustment_vnd",
    })
)

booked_monthly = booked_monthly.reindex(
    ["2026-09", "2026-10", "2026-11"],
    fill_value=0,
)
booked_monthly["net_booking_movement_vnd"] = (
    booked_monthly["gross_new_bookings_vnd"]
    + booked_monthly["cancel_adjustment_vnd"]
)

assert booked_monthly["gross_new_bookings_vnd"].tolist() == [
    2_000_000, 8_500_000, 11_500_000
]
assert booked_monthly["cancel_adjustment_vnd"].tolist() == [
    0, 0, -2_500_000
]
assert booked_monthly["net_booking_movement_vnd"].tolist() == [
    2_000_000, 8_500_000, 9_000_000
]
assert int(
    booked_monthly["net_booking_movement_vnd"].sum()
) == 19_500_000

print(booked_monthly.to_string())
~~~

Đây là bảng **movement by effective month**. Nếu báo cáo cohort tháng 10 **net đến 10/12**, phải lấy B02/B03/B04 và trừ B04, kết quả **7,0m**, không dùng 8,5m của Oct movement.

### Ô 6 — Revenue theo fulfillment của mô hình agent minh họa

~~~python
fulfilled_fees = active_fulfilled[[
    "booking_id", "user_id", "fulfilled_at_utc",
    "gross_booking_vnd", "platform_fee_vnd",
    "host_share_vnd",
]].copy()
fulfilled_fees["revenue_month"] = (
    fulfilled_fees["fulfilled_at_utc"]
    .dt.strftime("%Y-%m")
)

recognized_revenue = (
    fulfilled_fees.groupby("revenue_month")[
        "platform_fee_vnd"
    ]
    .sum()
    .reindex(
        ["2026-09", "2026-10",
         "2026-11", "2026-12"],
        fill_value=0,
    )
)

assert fulfilled_fees["booking_id"].is_unique
assert len(fulfilled_fees) == 7
assert recognized_revenue.tolist() == [
    0, 500_000, 770_000, 680_000
]
assert int(fulfilled_fees["platform_fee_vnd"].sum()) == (
    1_950_000
)
assert int(fulfilled_fees["host_share_vnd"].sum()) == (
    17_550_000
)
assert int(
    fulfilled_fees["platform_fee_vnd"].sum()
    + fulfilled_fees["host_share_vnd"].sum()
) == 19_500_000

print("Revenue by fulfillment month:")
print(recognized_revenue.to_string())
~~~

**Đây là giả định chuyên biệt của ví dụ agent**, không phải lời khẳng định chuẩn mực ghi nhận doanh thu cho mọi loại booking platform. Với dịch vụ thực có fulfillment kéo dài nhiều đêm, cách ghi nhận theo tiến độ có thể khác.

### Ô 7 — Tạo clearing cash ledger từ sự kiện thực thu/chi

~~~python
# Ngày thu khác booked date ở B07 (thu sau một ngày).
payment_dates = {
    row.booking_id: row.booked_date
    for row in bookings.itertuples(index=False)
}
payment_dates["B07"] = "2026-11-21"

# Hoàn tiền toàn phần khi hủy; payout 90% khi chi chủ nhà.
refund_dates = {
    "B04": "2026-11-04",
    "B09": "2026-12-01",
}
payout_dates = {
    "B01": "2026-10-12",
    "B02": "2026-10-15",
    "B03": "2026-11-10",
    "B05": "2026-11-20",
    "B06": "2026-12-08",
    "B07": "2026-11-29",
}

cash_rows = []

def add_cash(booking_id, kind, date_text, signed_amount):
    cash_rows.append({
        "event_id": f"C{len(cash_rows)+1:03d}",
        "booking_id": booking_id,
        "event_type": kind,
        "cash_at_utc": utc_date(date_text),
        "cash_amount_vnd": int(signed_amount),
    })

for order in bookings.itertuples(index=False):
    payment_date = payment_dates[order.booking_id]
    add_cash(
        order.booking_id, "customer_receipt",
        payment_date, order.gross_booking_vnd,
    )
    add_cash(
        order.booking_id, "processor_fee",
        payment_date,
        -pct_amount(
            order.gross_booking_vnd, PROCESSOR_FEE_BPS
        ),
    )

for booking_id, refund_date in refund_dates.items():
    amount = int(
        bookings.set_index("booking_id")
        .loc[booking_id, "gross_booking_vnd"]
    )
    add_cash(
        booking_id, "customer_refund",
        refund_date, -amount,
    )

for booking_id, payout_date in payout_dates.items():
    amount = int(
        bookings.set_index("booking_id")
        .loc[booking_id, "host_share_vnd"]
    )
    add_cash(
        booking_id, "host_payout",
        payout_date, -amount,
    )

cash_events = pd.DataFrame(cash_rows)
cash_events["received_at_utc"] = (
    cash_events["cash_at_utc"]
    + pd.Timedelta(minutes=5)
)

assert len(cash_events) == 26  # 9+9+2+6.
assert cash_events["event_id"].is_unique
assert cash_events["cash_at_utc"].ge(START_AT).all()
assert cash_events["cash_at_utc"].lt(AS_OF).all()
assert int(cash_events["cash_amount_vnd"].sum()) == (
    3_350_000
)

print(cash_events.sort_values(
    ["cash_at_utc", "event_id"]
).to_string(index=False))
~~~

Trong production, ghi `cash_at_utc` từ **bank/processor settlement source**, không đơn giản tự sinh bằng `booked_at`. Ví dụ giả định payment/processor fee/host payout đều đã **thực chi/thu** vào ngày ghi ở bảng; không cần phân loại cash-on-hand, processor receivable hay restricted account trong notebook.

### Ô 8 — Hai log retry: 28 raw rows nhưng 26 cash transactions

~~~python
retry_receipt = cash_events.loc[
    (cash_events["booking_id"] == "B03")
    & (cash_events["event_type"] == "customer_receipt")
].copy()
retry_refund = cash_events.loc[
    (cash_events["booking_id"] == "B04")
    & (cash_events["event_type"] == "customer_refund")
].copy()

assert len(retry_receipt) == 1
assert len(retry_refund) == 1

retry_receipt["received_at_utc"] += (
    pd.Timedelta(hours=1)
)
retry_refund["received_at_utc"] += (
    pd.Timedelta(hours=3)
)

raw_cash_events = (
    pd.concat(
        [cash_events, retry_receipt, retry_refund],
        ignore_index=True,
    )
    .sample(frac=1, random_state=36)
    .reset_index(drop=True)
)

payload_cols = [
    "booking_id", "event_type",
    "cash_at_utc", "cash_amount_vnd",
]
conflicts = (
    raw_cash_events.groupby("event_id")[payload_cols]
    .nunique(dropna=False)
)
assert conflicts.le(1).all().all()

canonical_cash = (
    raw_cash_events.sort_values(
        ["received_at_utc", "event_id"],
        kind="mergesort",
    )
    .drop_duplicates("event_id", keep="first")
    .reset_index(drop=True)
)

assert len(raw_cash_events) == 28
assert raw_cash_events["event_id"].duplicated().sum() == 2
assert len(canonical_cash) == 26
assert canonical_cash["event_id"].is_unique
assert canonical_cash["cash_amount_vnd"].sum() == 3_350_000

print("Raw:", len(raw_cash_events))
print("Canonical cash transactions:", len(canonical_cash))
~~~

**Đếm hai log retry như giao dịch tiền thật** sẽ làm cash flow sai rất lớn. Dedupe theo **business/processor transaction ID** trước khi cộng; nếu cùng ID có payload khác nhau, cần quarantine và điều tra, không tùy tiện chọn bản cuối để ép số cân.

### Ô 9 — Tổng hợp dòng tiền theo tháng và loại luồng

~~~python
canonical_cash["cash_month"] = (
    canonical_cash["cash_at_utc"].dt.strftime("%Y-%m")
)

cash_by_month_type = (
    canonical_cash.groupby(
        ["cash_month", "event_type"]
    )["cash_amount_vnd"]
    .sum()
    .unstack("event_type", fill_value=0)
    .reindex(
        ["2026-09", "2026-10",
         "2026-11", "2026-12"],
        fill_value=0,
    )
)

cash_flow = pd.DataFrame(
    index=cash_by_month_type.index
)
cash_flow["customer_receipts_vnd"] = (
    cash_by_month_type["customer_receipt"]
)
cash_flow["customer_refunds_paid_vnd"] = (
    -cash_by_month_type["customer_refund"]
)
cash_flow["host_payouts_paid_vnd"] = (
    -cash_by_month_type["host_payout"]
)
cash_flow["processor_fees_paid_vnd"] = (
    -cash_by_month_type["processor_fee"]
)
cash_flow["net_cash_flow_vnd"] = (
    cash_flow["customer_receipts_vnd"]
    - cash_flow["customer_refunds_paid_vnd"]
    - cash_flow["host_payouts_paid_vnd"]
    - cash_flow["processor_fees_paid_vnd"]
)

assert cash_flow["customer_receipts_vnd"].tolist() == [
    2_000_000, 8_500_000, 11_500_000, 0
]
assert cash_flow["customer_refunds_paid_vnd"].tolist() == [
    0, 0, 1_500_000, 1_000_000
]
assert cash_flow["host_payouts_paid_vnd"].tolist() == [
    0, 4_500_000, 6_930_000, 4_500_000
]
assert cash_flow["processor_fees_paid_vnd"].tolist() == [
    20_000, 85_000, 115_000, 0
]
assert cash_flow["net_cash_flow_vnd"].tolist() == [
    1_980_000, 3_915_000, 2_955_000, -5_500_000
]
assert int(cash_flow["net_cash_flow_vnd"].sum()) == (
    3_350_000
)

print(cash_flow.to_string())
~~~

Lưu ý **December chỉ tính tới snapshot 10/12, chưa phải đủ tháng 12**. Tránh so full-month November với December-to-date như hai tháng có cùng độ trưởng thành; các số December ở bài chỉ để kiểm tra nghĩa vụ tồn và cash movement đến ngày chốt.
### Ô 10 — Ghép bảng bridge tháng 10/11 sau khi đã tổng hợp độc lập

~~~python
focus_months = ["2026-10", "2026-11"]
bridge = pd.DataFrame(index=focus_months)
bridge.index.name = "month_utc"

bridge["gross_new_bookings_vnd"] = (
    booked_monthly["gross_new_bookings_vnd"]
    .reindex(focus_months)
)
bridge["cancellation_adjustment_vnd"] = (
    booked_monthly["cancel_adjustment_vnd"]
    .reindex(focus_months)
)
bridge["net_booking_movement_vnd"] = (
    booked_monthly["net_booking_movement_vnd"]
    .reindex(focus_months)
)
bridge["recognized_platform_fee_vnd"] = (
    recognized_revenue.reindex(focus_months)
)

for column in cash_flow.columns:
    bridge[column] = (
        cash_flow[column].reindex(focus_months)
    )

assert bridge.index.tolist() == focus_months
assert bridge["gross_new_bookings_vnd"].tolist() == [
    8_500_000, 11_500_000
]
assert bridge["net_booking_movement_vnd"].tolist() == [
    8_500_000, 9_000_000
]
assert bridge["recognized_platform_fee_vnd"].tolist() == [
    500_000, 770_000
]
assert bridge["net_cash_flow_vnd"].tolist() == [
    3_915_000, 2_955_000
]

# Không join spend/service/cash ở booking event-level
# rồi cộng trùng. Mỗi cột có grain riêng, nay về 1 row/month.
print(bridge.to_string())
~~~

Tháng 10 và 11 đều có **nhiều booking và cash event**, nhưng bảng bridge chỉ có **một hàng/tháng**. Điều này giúp tránh nhân bản doanh số khi nối một booking tới nhiều payment/refund/payout records.

### Ô 11 — Phân biệt cohort booking và movement theo tháng hủy

~~~python
snapshot_cohort = bookings.copy()
snapshot_cohort["booked_month"] = (
    snapshot_cohort["booked_at_utc"].dt.strftime("%Y-%m")
)

cohort_view = (
    snapshot_cohort.groupby("booked_month")
    .agg(
        n_original_bookings=("booking_id", "nunique"),
        original_gross_vnd=("gross_booking_vnd", "sum"),
    )
)
cancelled_by_cohort = (
    snapshot_cohort.loc[
        snapshot_cohort["is_cancelled"]
    ]
    .groupby("booked_month")["gross_booking_vnd"]
    .sum()
)

cohort_view["cancelled_value_by_asof_vnd"] = (
    cancelled_by_cohort
    .reindex(cohort_view.index, fill_value=0)
)
cohort_view["net_original_cohort_asof_vnd"] = (
    cohort_view["original_gross_vnd"]
    - cohort_view["cancelled_value_by_asof_vnd"]
)

assert int(
    cohort_view.loc[
        "2026-10", "original_gross_vnd"
    ]
) == 8_500_000
assert int(
    cohort_view.loc[
        "2026-10", "net_original_cohort_asof_vnd"
    ]
) == 7_000_000
assert int(
    cohort_view.loc[
        "2026-11", "original_gross_vnd"
    ]
) == 11_500_000
assert int(
    cohort_view.loc[
        "2026-11", "net_original_cohort_asof_vnd"
    ]
) == 10_500_000
assert int(
    cohort_view["net_original_cohort_asof_vnd"].sum()
) == 19_500_000

print("As-of booking cohort view:")
print(cohort_view.to_string())
print("Nov movement:", int(
    booked_monthly.loc[
        "2026-11", "net_booking_movement_vnd"
    ]
))
~~~

Tại snapshot này, **cohort tháng 10 net 7m** còn **movement tháng 10 net 8,5m**. Không có mâu thuẫn: một bảng gán cancellation quay về booking cohort, bảng kia ghi cancellation tại **tháng hiệu lực của sự kiện hủy**.

### Ô 12 — Cash roll-forward theo tháng từ số dư mở đầu bằng 0

~~~python
cash_flow["opening_balance_vnd"] = (
    cash_flow["net_cash_flow_vnd"]
    .cumsum()
    .shift(1)
    .fillna(0)
    .astype(int)
)
cash_flow["closing_balance_vnd"] = (
    cash_flow["opening_balance_vnd"]
    + cash_flow["net_cash_flow_vnd"]
)

assert cash_flow["opening_balance_vnd"].tolist() == [
    0, 1_980_000, 5_895_000, 8_850_000
]
assert cash_flow["closing_balance_vnd"].tolist() == [
    1_980_000, 5_895_000, 8_850_000, 3_350_000
]
assert int(
    cash_flow.loc["2026-11", "closing_balance_vnd"]
) == 8_850_000
assert int(
    cash_flow.loc["2026-12", "closing_balance_vnd"]
) == 3_350_000

print(cash_flow[[
    "opening_balance_vnd", "net_cash_flow_vnd",
    "closing_balance_vnd",
]].to_string())
~~~

**Đây là số dư clearing của dữ liệu dựng với opening balance 0**, không phải bank statement thực. Nếu có tiền mở đầu, settlement lag, restricted cash, reserves hay giao dịch ngoài phạm vi, công thức đóng sổ phải cộng/trừ các khoản đó. Không ép số về 0 bằng một “other adjustment” không giải trình.

### Ô 13 — Close ngày 31/10: tiền chưa phục vụ và phí đã earned

~~~python
OCT_END_EXCLUSIVE = pd.Timestamp(
    "2026-11-01T00:00:00Z"
)

oct_unfulfilled = bookings.loc[
    bookings["booked_at_utc"].lt(OCT_END_EXCLUSIVE)
    & (
        bookings["fulfilled_at_utc"].isna()
        | bookings["fulfilled_at_utc"].ge(
            OCT_END_EXCLUSIVE
        )
    )
    & (
        bookings["cancelled_at_utc"].isna()
        | bookings["cancelled_at_utc"].ge(
            OCT_END_EXCLUSIVE
        )
    )
].copy()

oct_unfulfilled_funds = int(
    oct_unfulfilled["gross_booking_vnd"].sum()
)
oct_earned_fee = int(
    fulfilled_fees.loc[
        fulfilled_fees["fulfilled_at_utc"].lt(
            OCT_END_EXCLUSIVE
        ), "platform_fee_vnd",
    ].sum()
)
oct_processor_fees = -int(
    canonical_cash.loc[
        canonical_cash["event_type"].eq(
            "processor_fee"
        )
        & canonical_cash["cash_at_utc"].lt(
            OCT_END_EXCLUSIVE
        ), "cash_amount_vnd",
    ].sum()
)
oct_cash_balance = int(
    canonical_cash.loc[
        canonical_cash["cash_at_utc"].lt(
            OCT_END_EXCLUSIVE
        ), "cash_amount_vnd",
    ].sum()
)

assert sorted(
    oct_unfulfilled["booking_id"].tolist()
) == ["B03", "B04"]
assert oct_unfulfilled_funds == 5_500_000
assert oct_earned_fee == 500_000
assert oct_processor_fees == 105_000
assert oct_cash_balance == 5_895_000
assert oct_cash_balance == (
    oct_unfulfilled_funds
    + oct_earned_fee
    - oct_processor_fees
)

print({
    "unfulfilled_funds_oct31": oct_unfulfilled_funds,
    "earned_platform_fee": oct_earned_fee,
    "processor_fees_paid_to_date": oct_processor_fees,
    "clearing_cash_balance": oct_cash_balance,
})
~~~

B03 và B04 đã được khách thanh toán trong tháng 10 nhưng **chưa completed/cancelled tại 31/10**. **5,5m không thể được gọi là doanh thu nền tảng**, dù đã vào tài khoản thanh toán. Việc tách khoản này thành nghĩa vụ phải trả chủ nhà và phí chưa được hưởng cần kế toán thực xác nhận.

### Ô 14 — Close ngày 30/11: booking chưa phục vụ và refund chưa chi

~~~python
NOV_END_EXCLUSIVE = pd.Timestamp(
    "2026-12-01T00:00:00Z"
)

nov_unfulfilled = bookings.loc[
    bookings["booked_at_utc"].lt(NOV_END_EXCLUSIVE)
    & (
        bookings["fulfilled_at_utc"].isna()
        | bookings["fulfilled_at_utc"].ge(
            NOV_END_EXCLUSIVE
        )
    )
    & (
        bookings["cancelled_at_utc"].isna()
        | bookings["cancelled_at_utc"].ge(
            NOV_END_EXCLUSIVE
        )
    )
].copy()

funds_for_unfulfilled_stays = int(
    nov_unfulfilled["gross_booking_vnd"].sum()
)

cancelled_by_nov_end = bookings.loc[
    bookings["cancelled_at_utc"].notna()
    & bookings["cancelled_at_utc"].lt(
        NOV_END_EXCLUSIVE
    )
]
cancelled_face_to_date = int(
    cancelled_by_nov_end["gross_booking_vnd"].sum()
)
refund_paid_before_dec = -int(
    canonical_cash.loc[
        canonical_cash["event_type"].eq(
            "customer_refund"
        )
        & canonical_cash["cash_at_utc"].lt(
            NOV_END_EXCLUSIVE
        ), "cash_amount_vnd",
    ].sum()
)
pending_customer_refund = (
    cancelled_face_to_date - refund_paid_before_dec
)

nov_earned_cumulative = int(
    fulfilled_fees.loc[
        fulfilled_fees["fulfilled_at_utc"].lt(
            NOV_END_EXCLUSIVE
        ), "platform_fee_vnd",
    ].sum()
)
fees_paid_through_nov = -int(
    canonical_cash.loc[
        canonical_cash["event_type"].eq(
            "processor_fee"
        )
        & canonical_cash["cash_at_utc"].lt(
            NOV_END_EXCLUSIVE
        ), "cash_amount_vnd",
    ].sum()
)
nov_cash_balance = int(
    canonical_cash.loc[
        canonical_cash["cash_at_utc"].lt(
            NOV_END_EXCLUSIVE
        ), "cash_amount_vnd",
    ].sum()
)

assert sorted(
    nov_unfulfilled["booking_id"].tolist()
) == ["B06", "B08"]
assert funds_for_unfulfilled_stays == 6_800_000
assert pending_customer_refund == 1_000_000
assert nov_earned_cumulative == 1_270_000
assert fees_paid_through_nov == 220_000
assert nov_cash_balance == 8_850_000
assert nov_cash_balance == (
    funds_for_unfulfilled_stays
    + pending_customer_refund
    + nov_earned_cumulative
    - fees_paid_through_nov
)

print({
    "unfulfilled_funds": funds_for_unfulfilled_stays,
    "refund_payable_operational": pending_customer_refund,
    "earned_fee_cumulative": nov_earned_cumulative,
    "processor_fees_paid": fees_paid_through_nov,
    "cash_balance": nov_cash_balance,
})
~~~

**Đối soát vận hành tại 30/11:**

\[
8{,}85m
=\underbrace{6{,}80m}_{B06+B08\ chưa\ fulfilled}
+\underbrace{1{,}00m}_{B09\ refund\ pending}
+\underbrace{(1{,}27-0{,}22)m}_{earned\ fee\ less\ processor}.
\]

Đây **không phải bảng cân đối kế toán** và không phân loại chính thức nợ phải trả. Nó là công cụ analytics để giải thích **vì sao tiền đang giữ không tự động là tiền kiếm được**. Accounting phải xác nhận clearing structure, host obligations, tax và restricted cash.

### Ô 15 — Close tại 10/12: khoản chủ nhà B08 chưa chuyển

~~~python
total_host_share = int(
    fulfilled_fees["host_share_vnd"].sum()
)
paid_host_cash = -int(
    canonical_cash.loc[
        canonical_cash["event_type"].eq(
            "host_payout"
        ), "cash_amount_vnd",
    ].sum()
)
outstanding_host_payout = (
    total_host_share - paid_host_cash
)

earned_platform_fee = int(
    fulfilled_fees["platform_fee_vnd"].sum()
)
total_processor_fee_paid = -int(
    canonical_cash.loc[
        canonical_cash["event_type"].eq(
            "processor_fee"
        ), "cash_amount_vnd",
    ].sum()
)
earned_less_processor = (
    earned_platform_fee - total_processor_fee_paid
)
clearing_cash_at_cutoff = int(
    canonical_cash["cash_amount_vnd"].sum()
)

assert total_host_share == 17_550_000
assert paid_host_cash == 15_930_000
assert outstanding_host_payout == 1_620_000
assert earned_platform_fee == 1_950_000
assert total_processor_fee_paid == 220_000
assert earned_less_processor == 1_730_000
assert clearing_cash_at_cutoff == 3_350_000
assert clearing_cash_at_cutoff == (
    outstanding_host_payout + earned_less_processor
)

print({
    "host_share_all_fulfilled": total_host_share,
    "host_payouts_paid": paid_host_cash,
    "outstanding_host_payout": outstanding_host_payout,
    "earned_fee_after_processor_only": earned_less_processor,
    "cash_at_cutoff": clearing_cash_at_cutoff,
})
~~~

Đến cutoff, B08 đã fulfilled **09/12**, nhưng payout **chưa thực chuyển**. Phần 1,62m cần tách khỏi cash đang giữ. Số **1,73m còn lại chưa trừ marketing, hoàn tất dịch vụ, nhân sự, thuế và nhiều chi phí khác**, nên không thể gọi là **profit** hay **cash available** đã phê duyệt.

### Ô 16 — Timeline từng booking để giải thích chênh ngày

~~~python
payment_time_by_booking = (
    canonical_cash.loc[
        canonical_cash["event_type"].eq(
            "customer_receipt"
        )
    ]
    .set_index("booking_id")["cash_at_utc"]
)
refund_time_by_booking = (
    canonical_cash.loc[
        canonical_cash["event_type"].eq(
            "customer_refund"
        )
    ]
    .set_index("booking_id")["cash_at_utc"]
)
payout_time_by_booking = (
    canonical_cash.loc[
        canonical_cash["event_type"].eq(
            "host_payout"
        )
    ]
    .set_index("booking_id")["cash_at_utc"]
)

timeline = bookings[[
    "booking_id", "booked_at_utc",
    "cancelled_at_utc", "fulfilled_at_utc",
    "gross_booking_vnd",
]].copy()

timeline["paid_at_utc"] = (
    timeline["booking_id"].map(payment_time_by_booking)
)
timeline["refunded_at_utc"] = (
    timeline["booking_id"].map(refund_time_by_booking)
)
timeline["host_paid_at_utc"] = (
    timeline["booking_id"].map(payout_time_by_booking)
)

assert len(timeline) == 9
assert timeline["booking_id"].is_unique
assert timeline["paid_at_utc"].notna().all()
assert timeline["refunded_at_utc"].notna().sum() == 2
assert timeline["host_paid_at_utc"].notna().sum() == 6

idx = timeline.set_index("booking_id")
assert idx.loc["B09", "cancelled_at_utc"].month == 11
assert idx.loc["B09", "refunded_at_utc"].month == 12
assert pd.isna(idx.loc["B08", "host_paid_at_utc"])
assert idx.loc["B08", "fulfilled_at_utc"].month == 12

print(timeline.to_string(index=False))
~~~

Bảng này là **công cụ giải thích ba đồng hồ**: cùng một booking có thể đi qua **booked September → fulfilled October → host payout October**, hay **booked October → canceled November → refunded November**, hay **booked November → canceled November → refunded December**.

### Ô 17 — Bẫy lấy 10% booking movement làm revenue và refund thay hủy

~~~python
nov_new = int(
    booked_monthly.loc[
        "2026-11", "gross_new_bookings_vnd"
    ]
)
nov_net_movement = int(
    booked_monthly.loc[
        "2026-11", "net_booking_movement_vnd"
    ]
)
nov_earned = int(
    recognized_revenue.loc["2026-11"]
)
nov_cash_refunds = int(
    cash_flow.loc[
        "2026-11", "customer_refunds_paid_vnd"
    ]
)

# SAI nếu gọi đây là revenue theo contract fulfillment.
nov_fee_on_movement_proxy = pct_amount(
    nov_net_movement, AGENT_FEE_BPS
)

# SAI nếu lấy cash refund thay cancellation movement tháng.
nov_wrong_net_movement = nov_new - nov_cash_refunds

assert nov_new == 11_500_000
assert nov_net_movement == 9_000_000
assert nov_fee_on_movement_proxy == 900_000
assert nov_earned == 770_000
assert nov_wrong_net_movement == 10_000_000
assert nov_wrong_net_movement != nov_net_movement

# Mô phỏng thiếu refund B09 đã thực trả 01/12
# trong cash pipeline ở snapshot 10/12.
incomplete_cash = canonical_cash.loc[
    ~(
        canonical_cash["booking_id"].eq("B09")
        & canonical_cash["event_type"].eq(
            "customer_refund"
        )
    )
].copy()

cash_balance_with_missing_refund = int(
    incomplete_cash["cash_amount_vnd"].sum()
)
assert cash_balance_with_missing_refund == 4_350_000
assert cash_balance_with_missing_refund == (
    clearing_cash_at_cutoff + 1_000_000
)

print({
    "wrong_nov_fee_proxy": nov_fee_on_movement_proxy,
    "correct_nov_recognized_fee": nov_earned,
    "wrong_nov_net_if_use_cash_refunds":
        nov_wrong_net_movement,
    "correct_nov_net_booking_movement": nov_net_movement,
    "incomplete_cash_balance": cash_balance_with_missing_refund,
})
~~~

Chênh **900k vs 770k** là **khác cách định nghĩa và thời gian**, không tự là sai số kế toán. Chênh **10m vs 9m** là **lỗi dùng dòng tiền hoàn thay cancellation event**. Còn bank balance nhìn thấy **4,35m thay vì 3,35m** vì thiếu event refund thực tế là **lỗi completeness**, phải có watermark và đối chiếu sao kê.

### Ô 18 — Trực quan hóa ba đồng hồ và bảng bàn giao

~~~python
import matplotlib.pyplot as plt

plot_data = bridge[[
    "net_booking_movement_vnd",
    "recognized_platform_fee_vnd",
    "net_cash_flow_vnd",
]].copy() / 1_000_000

ax = plot_data.plot.bar(
    figsize=(10, 5),
    rot=0,
)
ax.set(
    xlabel="Tháng UTC",
    ylabel="Triệu VND",
    title=(
        "Booking movement, fee earned và clearing cash "
        "(dữ liệu giả định)"
    ),
)
ax.legend([
    "Net booking movement",
    "Recognized platform fee",
    "Net clearing cash movement",
])
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "metric_version": METRIC_VERSION,
    "snapshot_as_of_utc": str(AS_OF),
    "platform_policy": "illustrative agent: 10% at fulfillment",
    "agent_fee_bps": AGENT_FEE_BPS,
    "processor_fee_bps": PROCESSOR_FEE_BPS,
    "currency": "VND",
    "n_original_bookings": len(bookings),
    "n_cancelled_bookings": len(cancelled),
    "n_fulfilled_bookings": len(fulfilled_fees),
    "gross_booked_total_vnd": int(
        bookings["gross_booking_vnd"].sum()
    ),
    "cancelled_total_vnd": int(
        cancelled["gross_booking_vnd"].sum()
    ),
    "net_booking_movement_total_vnd": int(
        booked_monthly["net_booking_movement_vnd"].sum()
    ),
    "customer_receipts_total_vnd": int(
        cash_flow["customer_receipts_vnd"].sum()
    ),
    "customer_refunds_paid_total_vnd": int(
        cash_flow["customer_refunds_paid_vnd"].sum()
    ),
    "host_payouts_paid_total_vnd": int(
        cash_flow["host_payouts_paid_vnd"].sum()
    ),
    "processor_fees_paid_total_vnd": int(
        cash_flow["processor_fees_paid_vnd"].sum()
    ),
    "clearing_cash_balance_vnd": clearing_cash_at_cutoff,
    "platform_earned_fee_total_vnd": earned_platform_fee,
    "host_share_total_vnd": total_host_share,
    "host_payout_outstanding_vnd": outstanding_host_payout,
    "nov_gross_new_bookings_vnd": nov_new,
    "nov_net_booking_movement_vnd": nov_net_movement,
    "nov_recognized_platform_fee_vnd": nov_earned,
    "nov_net_cash_flow_vnd": int(
        cash_flow.loc[
            "2026-11", "net_cash_flow_vnd"
        ]
    ),
    "raw_cash_log_rows": len(raw_cash_events),
    "canonical_cash_events": len(canonical_cash),
    "limitations": (
        "synthetic; not statutory statements; "
        "VAT/FX/escrow/other costs omitted"
    ),
}])

assert handoff.shape == (1, 27)
assert handoff.loc[0, "n_original_bookings"] == 9
assert handoff.loc[0, "n_cancelled_bookings"] == 2
assert handoff.loc[0, "n_fulfilled_bookings"] == 7
assert handoff.loc[
    0, "net_booking_movement_total_vnd"
] == 19_500_000
assert handoff.loc[
    0, "nov_recognized_platform_fee_vnd"
] == 770_000
assert handoff.loc[
    0, "nov_net_cash_flow_vnd"
] == 2_955_000
assert handoff.loc[0, "raw_cash_log_rows"] == 28
assert handoff.loc[0, "canonical_cash_events"] == 26

print(handoff.to_string(index=False))
~~~

**Bảng bàn giao dành cho bài học**, không phải chứng từ kế toán. Trước khi đưa vào hoạt động thực, cần bổ sung hợp đồng áp dụng, principal/agent assessment, revenue recognition policy do Finance phê duyệt, tax/VAT, refund/chargeback rules, settlement reconciliation, account/currency, opening balances, processor reserves, dimension calendar/timezone, data SLA, code version và người ký xác nhận.

## 12. Các bất biến đối soát quan trọng

### 12.1. Đối soát theo nghiệp vụ đặt/hủy

Một booking mới chỉ được cộng **một lần** trong gross booked value. Một booking hủy hoàn toàn được tạo **một negative movement** bằng face value đã đặt theo contract; nếu có partial cancellation hoặc sửa giá, cần ghi **đúng delta**, không giả định toàn bộ đơn luôn hủy 100%.

Với dữ liệu dựng:

\[
\boxed{
22m\ gross\ new
-2{,}5m\ cancelled
=19{,}5m\ active/fulfilled\ value.
}
\]

Không nhầm equality **toàn bộ vòng đời** này với equality theo từng tháng.

### 12.2. Đối soát theo fulfillment

\[
\boxed{
\sum_{\mathrm{fulfilled}}\text{platform fee}
+\sum_{\mathrm{fulfilled}}\text{host share}
=\sum_{\mathrm{fulfilled}}\text{face value}.
}
\]

Trong ví dụ:

\[
1{,}95m+17{,}55m=\boxed{19{,}5m}.
\]

Kiểm tra **booking_id uniqueness** trong fulfilled ledger và booking-to-service mapping. Nếu một kỳ thuê chia làm nhiều đêm, code production cần đánh giá **cách nhận doanh thu theo tiến độ** và tránh lấy cùng booking face value lặp cho từng đêm.

### 12.3. Đối soát cash events

\[
\boxed{
Receipts=Refunds+HostPayouts+ProcessorFees
+ClosingCash-OpeningCash.
}
\]

Trong dữ liệu này, mở đầu bằng 0:

\[
22m=2{,}5m+15{,}93m+0{,}22m+3{,}35m.
\]

Kiểm tra dòng tiền phải dựa trên **transaction IDs** của processor/bank, không phải chỉ booking IDs. Cùng booking có thể có nhiều receipt/partial refunds; một refund không phải một booking mới. Nếu processor thanh toán net sau khi giữ phí, tránh **trừ phí hai lần**.

### 12.4. Đối soát cuối kỳ

- Tại **Oct31**, tiền **5,895m** gồm **5,5m** gắn booking chưa thực hiện + **0,395m** phần earned sau phí xử lý tính từ đầu kỳ.
- Tại **Nov30**, tiền **8,85m** gồm **6,8m** booking chưa thực hiện + **1m** refund chưa trả + **1,05m** earned fee sau phí processor.
- Tại **Dec09**, tiền **3,35m** gồm **1,62m** host payout chưa chuyển + **1,73m** earned fee sau phí processor.

Bộ ví dụ tạo được ba equality đẹp vì **đã bỏ qua** thuế, phí khác, restricted cash, thời gian settlement của processor, khoản giữ lại và số dư mở đầu. Dashboard thật hiếm khi có các equality như vậy nếu chưa có đủ reconciliation buckets.

## 13. Các kiểm soát dữ liệu cần có trong sản phẩm thực

### 13.1. Chống count sai và join fanout

| Kiểm tra | Rủi ro nếu không làm | Cách thực hiện |
| --- | --- | --- |
| **Booking ID unique** | Gross booking bị cộng trùng khi status update | Dùng canonical booking state theo as-of |
| **Cash transaction ID unique** | Receipt/refund/payout bị tính hai lần do retry | Dedupe, kiểm tra conflict |
| **Booking lifecycle** | Booking hủy rồi vẫn earned fee | Validate transitions và timestamps |
| **Fulfillment source** | Tính revenue theo kế hoạch thay vì thực hiện | Nguồn service completion đáng tin |
| **Monetary sign** | Refund/payout bị ghi cộng tiền | Kiểm tra loại event và dấu âm/dương |
| **Currency** | Cộng USD với VND | FX theo policy, không gộp trực tiếp |
| **Calendar/timezone** | Biên tháng bị lệch | UTC canon + local policy mapping |
| **As-of cutoff** | Dùng refund/booking tương lai | Event time trước snapshot + data watermark |
| **Partial refund** | Trừ toàn bộ booking khi chỉ hoàn một phần | Ledger delta theo chính sách |
| **Payout split** | Một payout chứa nhiều booking hoặc nhiều payout/booking | Mapping transaction↔booking có audit |
| **Processor settlement net** | Phí bị trừ lại lần hai | Reconcile bank/processor gross-vs-net |
| **Missing link** | Payout không có booking_id | Bucket unmatched, kiểm tra batch payouts |
| **Late-arriving event** | Sửa lịch sử làm “tháng trước tự tăng/giảm” | Watermark, version, backfill report |
| **Tax/invoice** | Revenue P&L sai | Finance-approved VAT/tax policies |
| **Refund reserve** | Free cash bị thổi phồng | Outstanding obligations theo snapshot |

### 13.2. Những thước đo thường phải version riêng

Trong thực tế nên tách các metric thay vì gắn nhãn “Revenue” cho mọi bảng:

- `gross_confirmed_bookings_value_v1`;
- `net_booking_movement_by_event_month_v1`;
- `net_booking_value_by_original_cohort_asof_v1`;
- `recognized_platform_commission_by_service_month_v1`;
- `customer_cash_receipts_by_settlement_month_v1`;
- `customer_cash_refunds_by_paid_month_v1`;
- `host_cash_payouts_by_paid_month_v1`;
- `clearing_net_cash_flow_by_paid_month_v1`;
- `outstanding_customer_refund_and_host_obligations_v1`.

Mỗi metric cần owner, công thức, grain, ngày giờ, source, điều kiện inclusion/exclusion, late data policy và trường hợp ngoại lệ. Đổi **status policy** hoặc **recognition trigger** phải tăng version và backtest, không làm dữ liệu cũ tự bị hiểu sang nghĩa mới.

### 13.3. Những ngoại lệ tài chính phải hỏi rõ

- Booking được **thanh toán làm nhiều đợt**, thu trước sau khác ngày booked.
- Khách **mua voucher, trả bằng ví, điểm thưởng, coupon** hoặc gift card; không phải mọi phương thức đều tạo cash receipt khi booking.
- Booking bị **no-show**, partial stay, change dates, partial cancellation hoặc chuyển kỳ lưu trú.
- Khách được hoàn một phần sau khi dịch vụ đã hoàn thành.
- Processor giữ **reserve**, thanh toán **T+N** hoặc payout net of fees.
- Host được ứng tiền trước, payout khi check-in thay vì hoàn thành stay.
- Hoàn tiền/chargeback sau khi sổ tháng đóng; accrual and adjustments cần chính sách.
- Chuyển tiền giữa **bank accounts** có thể là internal transfer, không phải cash flow hoạt động mới.
- Thời điểm phát hành hóa đơn và thời điểm doanh thu theo chuẩn mực có thể khác.
- Nền tảng có thể là **principal cho một phần dịch vụ** nhưng agent cho phần khác; cần đánh giá ở cấp performance obligation.

Trong các tình huống đó, **không copy công thức 10% + 1%** từ bài học rồi coi là chính sách kế toán.

## 14. Phân tích chênh lệch để ra quyết định, không chỉ đối soát

### 14.1. Tháng 11 “gross bookings tăng nhưng dòng tiền giảm” nghĩa gì?

Trong dữ liệu minh họa:

- Gross new booking tăng từ **8,5m** (Oct) lên **11,5m** (Nov), tức **+35,29%**.
- Net booking movement tăng từ **8,5m** lên **9,0m**, tức **+5,88%**.
- Platform fee recognized tăng từ **0,50m** lên **0,77m**, tức **+54,00%**.
- Net clearing cash flow giảm từ **+3,915m** xuống **+2,955m**, tức khoảng **−24,52%**.

Bốn tỷ lệ trên có thể cùng đúng mà không mâu thuẫn. Tuy nhiên, **không nên lập tức nói marketing tốt, kế toán tốt, tài chính xấu**: có thể chỉ là khác **thời điểm booking, completion, payout và refunds**. Cần xem số tuyệt đối và booking-level bridge trước khi giải thích.

**Ví dụ điều tra hợp lý:** payout B03 **3,6m** và refund B04 **1,5m** đều ra tiền tháng 11, mặc dù hai booking được tạo tháng 10. Đây là nguyên nhân cụ thể khiến dòng tiền tháng 11 không bám theo new bookings. Tháng 11 đồng thời nhận tiền cho B06/B08 (**6,8m**) nhưng chưa earned theo policy, nên số dư tăng không chứng minh profit tăng.

### 14.2. Chỉ số nào phù hợp cho nhóm nào?

| Nhóm sử dụng | Câu hỏi | Metric khuyến nghị |
| --- | --- | --- |
| **Sales/Product** | Đặt phòng mới tăng không? Hủy nhiều ở đâu? | Gross new bookings, cancellation movement, cancellations by original cohort |
| **Finance/Accounting** | Công ty thực sự đã kiếm được phí khi nào? | Recognized commission theo policy đã duyệt, P&L recon |
| **Treasury/Payments** | Khi nào tiền vào/ra? Còn nghĩa vụ gì? | Cash receipts, refunds, host payouts, processor settlements, outstanding obligations |
| **Customer Success** | Khách nào hoàn, hủy, đổi lịch? | Booking status timeline, refund lags |
| **Analytics/Growth** | Booking funnel có tạo giá trị kinh tế bền vững? | Booked conversion, fulfilled fee, refund/chargeback, contribution margin khi có |
| **Leadership** | Vì sao ba báo cáo khác nhau? | Monthly bridge + causal explanations of timing, QA and unresolved differences |

**Một dashboard tốt không cố làm ba metric bằng nhau**; nó cho thấy lý do chênh lệch có thể đối soát, rủi ro số liệu và các quyết định phù hợp.

### 14.3. Dự báo khác với ghi nhận

Đội Growth có thể dự báo **platform fee kỳ vọng** từ những booking chưa ở xong:

\[
ExpectedFutureFees
=\sum_{\mathrm{open}\ i}p_i(\mathrm{fulfill})\times fee_i,
\]

với xác suất fulfillment \(p_i\) có căn cứ từ lịch sử. Nhưng đó là **forecast**, không phải revenue earned. Không đưa kỳ vọng tương lai vào bảng P&L realized chỉ vì mô hình có confidence cao. Tương tự, **cash forecast** cho payout dự kiến khác **cash paid** đã xảy ra.

## 15. Bài tập tự thực hành

**Bài 1 — Ba đồng hồ.** Một khách đặt ngày 20/10, trả tiền 20/10, ở xong 05/11 và chủ nhà được trả 10/11. Với booking B03, metric nào nhận value trong tháng 10? Metric nào có commission trong tháng 11? Metric nào nhận payout tháng 11?

**Bài 2 — Đếm booking.** Có bao nhiêu booking confirmed ban đầu? Bao nhiêu booking bị hủy? Bao nhiêu booking completed tới cutoff? Tổng face value của mỗi tập là bao nhiêu?

**Bài 3 — Gross new bookings.** Liệt kê booking tháng 10 và tháng 11, tính gross new booking value hai tháng.

**Bài 4 — Cancellation movement.** Vì sao cancellation adjustment tháng 11 là −2,5m dù một booking hủy thuộc cohort October? Net booking movement Oct/Nov là bao nhiêu?

**Bài 5 — Cohort booking.** Tính net booking value của **cohort October** và **cohort November** tại snapshot Dec10. So với movement của từng tháng; chúng có nhất thiết bằng nhau không?

**Bài 6 — Policy agent.** Nếu nền tảng chỉ được hưởng 10% sau khi stay hoàn thành, tính earned platform commission theo tháng Oct/Nov/Dec tới cutoff. Vì sao không lấy 10% net booking movement hàng tháng thay?

**Bài 7 — Host share.** Với bảy booking fulfilled tổng 19,5m, phí nền tảng và host share lần lượt là bao nhiêu? Tại sao host share không phải chi phí mua dịch vụ của công ty trong mọi cấu trúc hợp đồng?

**Bài 8 — Refund timing.** B04 hủy Nov02, hoàn Nov04; B09 hủy Nov29, hoàn Dec01. Tính cancellation value November, cash refund November và December. Nếu dùng refund cash thay cancellation event, net booking November bị sai bao nhiêu?

**Bài 9 — Phí processor.** Tính phí 1% trên 22m tiền khách thu, giả định không được hoàn khi hủy. Phân bổ phí theo Sep/Oct/Nov.

**Bài 10 — Dòng tiền.** Tính net cash movement tháng Oct, Nov và Dec-to-date từ receipts, refund, payout, fees. Chúng bằng recognized commission không?

**Bài 11 — Cash roll-forward.** Với opening balance 01/09 là 0, tính closing clearing balance Sep/Oct/Nov/Dec09.

**Bài 12 — Close October.** Tại Oct31, booking nào đã thu tiền nhưng chưa fulfilled/hủy? Đối soát 5,895m tiền với funds awaiting service và earned fee sau processor fees.

**Bài 13 — Close November.** Tại Nov30, những khoản nào giải thích 8,85m clearing cash? Liệt kê booking chưa completed, refund chưa chi, platform commission đã earned và processor fee đã trả.

**Bài 14 — Cutoff December.** Đến Dec10, B06 và B08 completed, nhưng B08 chưa payout. Tính host payout outstanding, earned commission minus processor fees và cash balance.

**Bài 15 — Retry và dữ liệu đến muộn.** Bộ cash ledger có 26 logical events, thêm hai retry; raw count bao nhiêu? Nếu hoàn tiền B09 ngày 01/12 xảy ra thật nhưng warehouse chưa nhận, cash balance warehouse bị thổi lên bao nhiêu? Có nên gọi đây là doanh thu tăng?

**Bài 16 — Viết báo cáo quản trị.** Viết 7–9 câu so sánh ba đồng hồ tháng 11, giải thích B03/B04/B06/B08/B09, cảnh báo principal/agent/thuế, và đề xuất hai bước QA trước khi công bố dashboard.

### Đáp án tự đối chiếu

1. **Bài 1:** B03 tạo **+4,0m gross booking** và **+4,0m cash receipt** trong tháng 10. Theo policy demo, platform fee **0,4m** earned ngày 05/11; host payout **3,6m** ra tiền 10/11.
2. **Bài 2:** **9 booking confirmed ban đầu, 22m VND**; **2 bị hủy, 2,5m**; **7 fulfilled, 19,5m** tới Dec10.
3. **Bài 3:** Oct B02 3m+B03 4m+B04 1,5m ⇒ **8,5m**. Nov B05 2,5m+B06 5m+B07 1,2m+B08 1,8m+B09 1m ⇒ **11,5m**.
4. **Bài 4:** B04 (đặt Oct) bị hủy Nov02 **−1,5m**, B09 hủy Nov29 **−1m**; tổng −2,5m ở Nov. Oct net movement **8,5m**, Nov net movement **9,0m**. Movement dùng **tháng phát sinh điều chỉnh**, không theo tháng của original cohort.
5. **Bài 5:** Cohort October gross8,5−B04 cancel1,5=**7m**; cohort November gross11,5−B09 cancel1=**10,5m**. Khác October movement **8,5m** và November movement **9m**, vì B04 hủy chéo tháng.
6. **Bài 6:** Earned fee Oct **0,5m** (B01+B02), Nov **0,77m** (B03+B05+B07), Dec-to-date **0,68m** (B06+B08); tổng **1,95m**. 10% movement sẽ cho Oct0,85m/Nov0,9m nhưng không theo ngày fulfilled.
7. **Bài 7:** Fee nền tảng **1,95m** và host share **17,55m** trên bảy dịch vụ completed. Nếu nền tảng chỉ là agent, host share là tiền chuyển theo thỏa thuận, không tự là cost of sales của principal; phân loại cần hợp đồng/chuẩn mực.
8. **Bài 8:** Cancellation November **2,5m**; refund cash November **1,5m**, December **1m**. Nếu lấy new bookings November11,5m trừ refund cash1,5m sẽ ra **10m** thay vì net movement đúng **9m**, sai **+1m**.
9. **Bài 9:** Tổng processor fee **220.000 VND**; Sep **20.000**, Oct **85.000**, Nov **115.000**, Dec-to-date **0**. Theo rule ví dụ phí không hoàn.
10. **Bài 10:** Oct \(8,5m-4,5m-0,085m=\boxed{+3,915m}\); Nov \(11,5m-1,5m-6,93m-0,115m=\boxed{+2,955m}\); Dec-to-date \(0-1m-4,5m=\boxed{-5,5m}\). Không bằng recognized fee Oct **0,5m**, Nov **0,77m**, Dec-to-date **0,68m**.
11. **Bài 11:** Closing Sep **1,98m**; Oct **5,895m**; Nov **8,85m**; Dec09 **3,35m**.
12. **Bài 12:** B03 **4m** và B04 **1,5m** chưa completed/cancelled tại Oct31 ⇒ **5,5m** funds awaiting service. Earned fee tới Oct31 **0,5m**; processor fees Sep+Oct **0,105m**; \(5,5+0,5-0,105=\boxed{5,895m}\).
13. **Bài 13:** B06 **5m** + B08 **1,8m** chưa serviced = **6,8m**; B09 **1m** chưa refund; earned fee Oct+Nov **1,27m**; fees đã chi **0,22m**. \(6,8+1+1,27-0,22=\boxed{8,85m}\). Đây là operational cash buckets, không phải formal balance sheet.
14. **Bài 14:** Host share đã thuộc bảy fulfilled bookings **17,55m**, thực payout **15,93m**, còn B08 **1,62m**. Platform fee earned **1,95m** minus processor fees **0,22m** = **1,73m**. Cash balance \(1,62+1,73=\boxed{3,35m}\); 1,73m chưa là lợi nhuận cuối cùng.
15. **Bài 15:** **28 raw logs → 26 canonical cash transactions**. Nếu thiếu refund B09 **1m**, báo cáo pipeline sai **4,35m** thay vì **3,35m**, tăng giả **1m**. Đây là data completeness issue, không phải doanh thu.
16. **Bài 16:** Ví dụ: “Trong dữ liệu giả định, gross booking mới tháng 11 là **11,5 triệu VND**, hủy 2,5 triệu nên net booking movement còn **9,0 triệu**. Phí nền tảng được ghi nhận theo dịch vụ completed chỉ **770.000 VND**, bởi B03 được đặt từ tháng 10 nhưng completed tháng 11, trong khi B06 và B08 đặt tháng 11 lại completed tháng 12. Dòng tiền thuần tháng 11 tăng **2,955 triệu** vì thu khách 11,5 triệu nhưng đã hoàn B04 1,5 triệu, payout chủ nhà 6,93 triệu và trả phí xử lý 115 nghìn. B09 hủy cuối tháng 11 nhưng khoản hoàn 1 triệu chỉ thực chuyển ngày 01/12, nên cancellation và refund cash không cùng kỳ. Đến cuối tháng 11, clearing cash 8,85 triệu vẫn bao gồm 6,8 triệu tiền cho booking chưa phục vụ và 1 triệu chờ hoàn, không phải tiền tự do sử dụng. Bài đang giả định nền tảng là agent hưởng fee 10% khi fulfillment; Finance cần xác nhận principal/agent, performance obligations, VAT và reserve thực tế. Trước khi công bố, nên đối soát từng booking với ledger thanh toán và kiểm tra event timestamp, dedupe, backfill, status/tax policy.”

## 16. Checklist trước khi bàn giao dashboard bán hàng–doanh thu–dòng tiền

### Dữ liệu booking và trạng thái

- [ ] Có nguồn booking ID duy nhất và lịch sử trạng thái đầy đủ theo effective time.
- [ ] Phân biệt gross new bookings, cancellation movement và net booked cohort as-of.
- [ ] Xác định đơn confirmed, pending, cancelled, partial cancel, rescheduled.
- [ ] Không tự xóa booking đã xác nhận khỏi lịch sử gross booked sau cancellation.
- [ ] Có quy tắc refund và chargeback sau khi booking fulfilled.
- [ ] Dùng giá trị tiền nhất quán: face amount, paid amount, discounts, currency, VAT.
- [ ] Không join event 1:N rồi SUM cùng booking face value.

### Doanh thu và giả định kế toán

- [ ] Xác định principal/agent theo **hợp đồng và chuẩn mực được Finance phê duyệt**.
- [ ] Chốt performance obligations, recognition trigger và thời điểm fulfilled.
- [ ] Chốt earned platform fees, refunds/variable consideration và taxes.
- [ ] Không lấy tất cả tiền khách nộp hoặc gross booking value làm platform revenue mặc định.
- [ ] Có policy deferred/unearned amounts và bút toán reversing/correction khi cần.
- [ ] Có đường dẫn audit từ metric tới booking/service documents.
- [ ] Không gọi earned fee sau một loại phí là profit/contribution đầy đủ.

### Dòng tiền và close

- [ ] Có transaction IDs và kiểm tra retry, status, sign của cash events.
- [ ] Phân biệt receipt, processor settlement, refunds, payout, processor fees, internal transfer.
- [ ] Có daily/monthly roll-forward từ opening balance tới closing balance.
- [ ] Cùng scope bank account/currency, không cộng lặp giữa processor và ngân hàng.
- [ ] Theo dõi khoản host chưa payout, refund pending, booking chưa phục vụ, reserve.
- [ ] Đối soát bank statement, processor ledger và settlement reports thực.
- [ ] Nêu restricted/held cash, escrow hoặc thay đổi pháp lý liên quan khi có.
- [ ] Gắn nhãn partial month như **December-to-date**, không so thành full month.
- [ ] Có as-of snapshot, ingestion watermark, backfill và ngày khóa sổ được chấp thuận.

### Quyết định và báo cáo

- [ ] Một hàng/tháng ở bridge, nguồn từng metric độc lập trước join.
- [ ] Tên metric có đơn vị, mẫu số (nếu là tỷ lệ) và ngày effective.
- [ ] Có giải thích rõ các booking chéo tháng như B03/B04/B06/B08/B09.
- [ ] Tách dấu hiệu booking growth khỏi cash timing và income recognition.
- [ ] Không xem số dư clearing như tiền khả dụng nếu còn nghĩa vụ payout/refund.
- [ ] Có Finance owner cho revenue accounting và Treasury owner cho cash clearing.
- [ ] Có dữ liệu chi phí đầy đủ trước khi đánh giá lợi nhuận.
- [ ] Có kênh báo lỗi khi ba báo cáo chênh do dữ liệu, không cố làm bằng nhau.
- [ ] Mọi giả định demo khác thực tế phải được thay thế bằng policy đã phê duyệt.

## Ghi nhớ

- **Gross new bookings** đo giá trị đơn xác nhận tại **ngày đặt**; **net booking movement** trừ điều chỉnh hủy tại **ngày hủy**.
- **Doanh thu theo quy ước kế toán minh họa** của bài chỉ là **10% của booking đã hoàn tất dịch vụ** khi nền tảng đóng vai trò agent, không phải gross booking value.
- **Dòng tiền** là **thu khách − hoàn khách − payout chủ nhà − phí processor**, ghi theo ngày thực thu/chi.
- **9 booking ban đầu tổng 22m**, hai hủy **2,5m**, bảy fulfilled tổng **19,5m** và fee earned tổng **1,95m** tính đến cutoff.
- **Tháng 11:** **11,5m gross new bookings**, **−2,5m cancellation**, **9m net booking movement**, **0,77m platform fee earned**, **+2,955m net clearing cash**.
- **Cancellation 2,5m November** không bằng **cash refund 1,5m November** vì B09 chỉ hoàn tiền ngày 01/12.
- **Cash closing 30/11 = 8,85m**, trong đó **6,8m** liên quan booking chưa fulfilled, **1m** chờ refund và **1,05m** là phần earned fee sau processor fees theo mô hình.
- **Tới 10/12 cash balance = 3,35m**, gồm **1,62m host payout B08 chưa trả** và **1,73m fee earned trừ processor fees**, trước các chi phí/thuế khác.
- **Coherence không có nghĩa equality theo tháng**: ba metric khác trục thời gian và scope, cần bridge minh bạch thay vì ép số giống nhau.
- **Chuẩn mực thực tế, VAT/thuế, principal–agent và chính sách revenue recognition phải do Finance xác nhận**, không suy từ ví dụ analytics.

Tư duy **“khóa grain và metric contract → ghi riêng booking/cancellation, fulfillment/revenue và cash settlement → chuẩn hóa timestamp và transaction IDs → tổng hợp theo tháng ở từng nguồn → dựng bridge và closing reconciliation → giải thích tiền chưa earned/chưa trả → kiểm tra watermark và các trường hợp hủy/hoàn xuyên tháng → xác nhận accounting policy với Finance”** giúp người làm DATA_ANALYTICS đối chiếu doanh số đặt hàng, doanh thu và dòng tiền một cách có căn cứ, có thể kiểm toán mà không đánh đồng nhu cầu đặt chỗ, quyền hưởng doanh thu và số tiền đang nắm giữ.
