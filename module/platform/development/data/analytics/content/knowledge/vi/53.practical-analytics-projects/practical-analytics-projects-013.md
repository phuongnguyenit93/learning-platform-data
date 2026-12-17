# Giải thích biến động MRR từ lịch sử đổi gói và hủy thuê bao

## Mục tiêu học tập và sản phẩm của dự án

Một báo cáo subscription ghi nhận MRR tăng 9% trong tháng. Chỉ nhìn số đầu kỳ và cuối kỳ, người quản lý chưa biết mức tăng đến từ khách hàng mới, nâng gói, khách hàng quay lại hay thay đổi cách ghi nhận. Đồng thời, số hủy đăng ký được tạo vào ngày khách bấm “Hủy” có thể khác ngày dịch vụ thực sự kết thúc. Nếu dùng sai ngày hoặc cộng toàn bộ giá trị hợp đồng thay vì phần thay đổi, báo cáo MRR sẽ sai.

Trong chương **Dự án thực hành**, bài này hướng dẫn một dự án phân tích có thể bàn giao: **giải thích biến động MRR từ lịch sử đổi gói và hủy thuê bao**. Đây là ứng dụng trực tiếp của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng SQL/Python/R để khám phá lịch sử subscription, đối soát số liệu và đưa ra khuyến nghị có căn cứ.

Sau bài học, người học có thể:

1. Định nghĩa Monthly Recurring Revenue (MRR) nhất quán với billing và hợp đồng.
2. Chuẩn hóa chu kỳ thanh toán, số lượng seat, add-on, chiết khấu, thuế và tiền tệ.
3. Phân biệt ngày yêu cầu thay đổi, ngày ghi nhận và ngày thay đổi có hiệu lực.
4. Phân loại new, expansion, contraction, churn và reactivation.
5. Tạo MRR bridge từ snapshot đầu kỳ, event ledger và snapshot cuối kỳ.
6. Đối soát event-level movement với trạng thái subscription tại thời điểm chốt.
7. Tính GRR, NRR, logo churn và net new MRR mà không trộn lẫn denominator.
8. Dùng SQL, Python/pandas hoặc R để truy vết biến động.
9. Phát hiện dữ liệu trùng, late-arriving event, backdated change, hủy tương lai và lỗi mapping.
10. Viết báo cáo giải thích driver và khuyến nghị hành động.

**Toàn bộ tên khách hàng, gói dịch vụ, ngày và số tiền trong bài là dữ liệu giả lập để học tập.** Đơn vị tiền là VND, kỳ minh họa là tháng 10/2026, và các định nghĩa được công bố rõ trong bài. Đây không phải dữ liệu doanh nghiệp thực tế.

## 1. Câu hỏi kinh doanh và phạm vi phân tích

### 1.1. Tình huống

Một dịch vụ subscription muốn biết vì sao MRR tháng 10/2026 thay đổi so với cuối tháng 9. Các nhóm kinh doanh đặt câu hỏi:

- MRR tăng nhờ khách hàng mới hay khách hiện hữu nâng gói?
- Bao nhiêu MRR bị mất do hạ gói và bao nhiêu do hủy có hiệu lực?
- Khách hàng quay lại đóng góp bao nhiêu?
- Bao nhiêu yêu cầu hủy được ghi trong tháng nhưng dịch vụ chỉ kết thúc ở kỳ sau?
- Chênh lệch giữa MRR bridge và snapshot billing đến từ đâu?
- Chỉ số giữ chân doanh thu của cohort khách hàng đầu kỳ có tốt không?

Phân tích cần trả lời được **điều gì đã thay đổi, khi nào thay đổi có hiệu lực, giá trị thay đổi là bao nhiêu, và dữ liệu nào chứng minh điều đó**.

### 1.2. Quyết định cần hỗ trợ

Kết quả sẽ hỗ trợ:

1. Đánh giá chất lượng tăng trưởng subscription.
2. Xác định driver chính của MRR tăng/giảm.
3. Ưu tiên điều tra nhóm churn hoặc contraction.
4. Kiểm tra quy trình ghi nhận hủy và đổi gói.
5. Đề xuất hành động cho retention, pricing, onboarding hoặc billing operations.

MRR bridge là công cụ giải thích biến động, không tự chứng minh nguyên nhân gốc rễ. Ví dụ MRR contraction tăng có thể liên quan tới pricing, giảm seat, seasonal usage hoặc thay đổi chính sách; cần phân tích sâu hơn trước khi kết luận vì sao.

### 1.3. Phạm vi ví dụ

| Thuộc tính | Quy ước trong bài |
|---|---|
| Kỳ báo cáo | 01/10/2026 đến hết 31/10/2026 |
| Opening snapshot | Trạng thái MRR tại hết 30/09/2026 |
| Closing snapshot | Trạng thái MRR tại hết 31/10/2026 |
| Currency | VND, không cần quy đổi FX trong ví dụ |
| Grain chính | Một customer account ở một thời điểm snapshot |
| Grain lịch sử | Một subscription change event |
| MRR | Giá trị recurring đã chuẩn hóa theo tháng, sau recurring discount, trước thuế |
| Hủy | Chỉ ghi churn khi subscription hết hiệu lực trả phí theo ngày hiệu lực |
| Phân tích bridge | Phân loại thay đổi theo opening/closing MRR của customer trong kỳ |

Nếu doanh nghiệp có nhiều currency, nhiều pháp nhân, nhiều sản phẩm hoặc billing model phức tạp, cần mở rộng metric contract. Không trộn các quy tắc của nhiều đơn vị kinh doanh vào cùng một phép tính nếu chưa chuẩn hóa.

## 2. MRR là gì và chuẩn hóa ra sao?

### 2.1. Định nghĩa thực hành

**Monthly Recurring Revenue (MRR)** là giá trị doanh thu định kỳ theo tháng từ các subscription đang có hiệu lực tại thời điểm đo, được chuẩn hóa về đơn vị tháng theo một quy tắc nhất quán.

Với một subscription có phí định kỳ:

\[
MRR_{\text{subscription}}
=\frac{\text{recurring net price per billing period}}
{\text{billing period in months}}.
\]

Ví dụ:

- Gói 1.200.000 VND/tháng → MRR = 1.200.000 VND.
- Gói 12.000.000 VND/năm → MRR = 1.000.000 VND.
- Gói 3.600.000 VND mỗi quý → MRR = 1.200.000 VND.

Nếu subscription có số lượng seat, add-on hoặc recurring discount, MRR phải phản ánh cấu hình có hiệu lực:

\[
MRR=(\text{base recurring price}\times\text{quantity}
+\text{recurring add-ons}
-\text{recurring discounts})\times\text{monthly factor}.
\]

Trong ví dụ, monthly factor là \(1/1\), quarterly factor là \(1/3\), annual factor là \(1/12\). Định nghĩa này cần được thống nhất với Finance/Revenue Operations. Một số doanh nghiệp có quy tắc riêng cho usage-based recurring commitments, annual prepaid contracts, free months hoặc contractual ramp pricing. Ghi rõ chính sách trước khi tính.

### 2.2. MRR không đồng nghĩa với tiền thu trong tháng

| Khái niệm | Ý nghĩa |
|---|---|
| **MRR** | Run-rate recurring tại một thời điểm, chuẩn hóa theo tháng |
| **ARR** | Annualized recurring run-rate, thường là MRR × 12 |
| **Billings** | Giá trị hóa đơn phát hành trong kỳ |
| **Cash collected** | Tiền thực nhận trong kỳ |
| **Recognized revenue** | Doanh thu ghi nhận theo chính sách kế toán và thời gian cung cấp dịch vụ |

Khách hàng trả trước 12 triệu cho một năm có thể tạo billings/cash 12 triệu trong một kỳ, nhưng MRR run-rate có thể chỉ là 1 triệu. MRR bridge không thay thế báo cáo doanh thu kế toán hoặc dòng tiền.

### 2.3. Những khoản thường được tính và không tính

| Khoản mục | Quy tắc gợi ý cho MRR |
|---|---|
| Phí gói recurring | Tính theo tháng |
| Recurring seat/usage commitment | Tính nếu thuộc hợp đồng recurring đã định nghĩa |
| Recurring add-on | Tính theo tháng |
| Recurring discount | Trừ khỏi recurring price |
| One-time setup fee | Loại khỏi MRR |
| Phí triển khai một lần | Loại khỏi MRR |
| Thuế VAT/sales tax | Thường loại khỏi net recurring value |
| Refund/chargeback một lần | Không tự động ghi thành contraction MRR |
| Usage vượt cam kết, biến động theo tiêu thụ | Xử lý theo policy; không tự xem là fixed MRR |
| Phí dịch vụ không recurring | Loại khỏi MRR |

Không có một quy tắc áp dụng tuyệt đối cho mọi mô hình. Điểm quan trọng là viết metric contract, giữ lịch sử thay đổi và áp dụng nhất quán giữa các kỳ.

### 2.4. Annual billing, discount và proration

**Annual billing:** chia phí recurring theo 12 tháng nếu hợp đồng đại diện cho một năm dịch vụ. Không lấy toàn bộ invoice annual làm MRR.

**Recurring discount:** nếu khách hàng được giảm 20% trong suốt thời hạn, MRR thường dựa trên giá recurring sau discount. Nếu discount chỉ áp dụng tháng đầu, phải xác định policy MRR cho promotional/free period và lưu effective dates.

**One-time credit/refund:** không giảm MRR run-rate chỉ vì hoàn tiền một lần, trừ khi refund phản ánh việc sửa giá recurring hoặc hủy dịch vụ có hiệu lực.

**Proration:** khi nâng/hạ gói giữa chu kỳ, invoice có thể có khoản prorated credit/debit. MRR bridge thường ghi phần thay đổi recurring run-rate theo effective date; không cộng tiền prorated invoice vào MRR. Nếu đo MRR tại thời điểm cuối kỳ, chỉ cần trạng thái recurring có hiệu lực tại cutoff.

### 2.5. Nhiều currency

Trong hệ thống đa tiền tệ, MRR gốc theo currency của hợp đồng cần được giữ. Báo cáo quy đổi phải ghi:

- FX rate source và ngày áp dụng.
- Quy đổi tại transaction/effective date hay constant FX.
- FX impact được tách thành movement riêng hay gộp vào change.
- Cách xử lý currency migration.

Không để biến động tỷ giá bị nhầm thành expansion hoặc contraction do khách hàng đổi gói. Ví dụ bài này chỉ dùng VND nên FX impact = 0.

## 3. MRR bridge và nhóm biến động

### 3.1. Công thức bridge

Với quy ước tách reactivation thành nhóm riêng:

\[
\begin{aligned}
Closing\ MRR={}&Opening\ MRR\\
&+New\ MRR\\
&+Reactivation\ MRR\\
&+Expansion\ MRR\\
&-Contraction\ MRR\\
&-Churned\ MRR\\
&+Other/FX\ adjustments.
\end{aligned}
\]

Trong bài này, ledger dùng **signed delta**: expansion/new/reactivation là số dương; contraction/churn là số âm. Khi trình bày tổng losses hoặc tính GRR/NRR, có thể đổi sang magnitude dương rồi trừ một lần. Không vừa giữ dấu âm vừa trừ thêm lần nữa.

### 3.2. Định nghĩa từng movement

| Movement | Điều kiện ở cấp customer trong kỳ | Tác động lên MRR |
|---|---|---:|
| **New** | Customer chưa từng có paid recurring MRR trước kỳ, cuối kỳ có MRR | Tăng |
| **Reactivation** | Customer từng trả phí, đầu kỳ MRR = 0, cuối kỳ MRR > 0 | Tăng |
| **Expansion** | Customer có MRR đầu kỳ > 0 và MRR cuối kỳ cao hơn | Tăng phần chênh |
| **Contraction** | Customer còn MRR cuối kỳ nhưng thấp hơn đầu kỳ | Giảm phần chênh |
| **Churn** | Customer có MRR đầu kỳ > 0 và cuối kỳ = 0 do subscription hết hiệu lực | Giảm toàn bộ MRR đầu kỳ |
| **Unchanged** | MRR đầu kỳ và cuối kỳ bằng nhau | Không đổi |
| **Other/FX** | Điều chỉnh được phê duyệt không thuộc nhóm trên | Tách riêng |

New và reactivation không được trộn nếu doanh nghiệp muốn theo dõi khách hàng mới thật sự so với khách quay lại. Một số công ty gộp reactivation vào new MRR; nếu vậy cần ghi định nghĩa và không so sánh trực tiếp với báo cáo dùng quy ước khác.

### 3.3. Phân loại theo opening/closing state

Một cách tạo bridge nhất quán ở cấp customer:

1. Tính MRR opening cho từng customer.
2. Tính MRR closing cho cùng customer.
3. Nếu opening = 0, closing > 0: phân biệt new hay reactivation bằng lịch sử trước kỳ.
4. Nếu opening > 0, closing = 0: churn.
5. Nếu cả hai > 0: chênh dương là expansion, chênh âm là contraction.
6. Nếu bằng nhau: unchanged.

Cách phân loại theo hai thời điểm tạo bridge không trùng lặp. Nếu khách hàng nâng gói rồi hạ gói trong cùng kỳ, bridge tháng có thể chỉ ghi **net change**. Để xem gross movement trong tháng, cần báo event-level plan changes riêng, không cộng chúng vào bridge endpoint lần thứ hai.

Tương tự, nếu một customer opening > 0, tạm churn rồi quay lại trước closing, endpoint bridge chỉ thấy opening và closing MRR còn dương nên sẽ phân loại theo net expansion/contraction/unchanged. Event ledger vẫn cần ghi nhận churn/reactivation xảy ra bên trong kỳ cho mục đích vận hành; không trộn gross lifecycle events đó vào endpoint bridge.

### 3.4. Cancellation request không phải churn ngay lập tức

Các ngày quan trọng:

- `cancel_requested_at`: thời điểm người dùng gửi yêu cầu hủy.
- `cancel_recorded_at`: thời điểm hệ thống ghi nhận yêu cầu.
- `service_end_at` hoặc `effective_at`: thời điểm quyền sử dụng/recurring entitlement thực sự kết thúc.
- `snapshot_at`: thời điểm chốt trạng thái MRR.

Nếu khách yêu cầu hủy ngày 12/10 nhưng gói đã trả phí đến hết 31/10, MRR vẫn tồn tại trong snapshot 30/10 và chỉ giảm về 0 tại ngày hiệu lực kết thúc theo policy. Không ghi churn vào ngày request nếu hợp đồng còn hiệu lực.

Nếu hủy có hiệu lực ngay lập tức, effective date trùng hoặc gần request date theo quy tắc. Phải dùng event semantics thay vì suy ra từ tên trạng thái `cancelled`.

### 3.5. Hạ gói khác với churn

Khách hàng từ gói 2,5 triệu xuống 2,2 triệu mỗi tháng vẫn là active payer; contraction = 300.000 VND. Chỉ khi recurring MRR của customer về 0 do hết hiệu lực trả phí mới ghi churn trong bridge.

### 3.6. Reactivation khác new

Khách hàng đã churn trước opening snapshot và quay lại trong tháng là reactivation. Customer lần đầu bắt đầu trả phí trong lịch sử là new. Cần có lifecycle history đủ dài để phân biệt; nếu thiếu lịch sử, ghi `unknown_reactivation_status` hoặc quy tắc fallback, không tự đoán là new.

### 3.7. Các trường hợp đặc biệt

- **Pause:** tùy hợp đồng, có thể tạm ngừng recurring charge hoặc giữ quyền truy cập. Cần định nghĩa pause MRR riêng; không tự gán churn.
- **Dunning/failed payment:** hóa đơn thất bại chưa chắc subscription đã kết thúc. Xác định grace period, entitlement và policy ghi nhận delinquent MRR.
- **Trial/free:** thường MRR = 0 cho tới khi bắt đầu paid recurring subscription.
- **Seat reduction:** contraction theo phần recurring run-rate giảm.
- **Plan migration:** nếu giá thay đổi do mapping gói/đổi catalog, tách reclassification/price adjustment khi cần; không giả định mọi thay đổi là khách tự nâng/hạ.
- **Multi-subscription:** tổng MRR customer là tổng các subscription/add-on hợp lệ tại snapshot; churn customer chỉ khi tổng MRR về 0.

## 4. Bộ dữ liệu giả lập và cách đọc lịch sử

### 4.1. Opening snapshot ngày 30/09/2026

Tại thời điểm chốt cuối tháng 9, có năm customer đang trả phí:

| Customer | Plan | Opening MRR (VND) |
|---|---|---:|
| C001 | Pro | 30.000.000 |
| C002 | Team | 25.000.000 |
| C003 | Standard | 20.000.000 |
| C004 | Basic | 15.000.000 |
| C005 | Team | 10.000.000 |
| **Tổng** | | **100.000.000** |

Đây là snapshot đã chuẩn hóa theo tháng, sau recurring discount, trước thuế. Mỗi customer có một subscription trong ví dụ để dễ theo dõi; thực tế một customer có thể có nhiều subscription, seat và add-on.

### 4.2. Lịch sử thay đổi trong tháng 10

| Event ID | Customer | Event | Recorded at | Effective at | MRR before | MRR after | Delta MRR |
|---|---|---|---|---|---:|---:|---:|
| E001 | C001 | Plan upgrade | 05/10 | 05/10 | 30.000.000 | 38.000.000 | +8.000.000 |
| E002 | C002 | Plan downgrade | 08/10 | 08/10 | 25.000.000 | 22.000.000 | −3.000.000 |
| E003 | C005 | Cancel requested | 12/10 | — | 10.000.000 | 10.000.000 | 0 |
| E004 | C006 | First paid subscription | 15/10 | 15/10 | 0 | 5.000.000 | +5.000.000 |
| E005 | C007 | First paid subscription | 20/10 | 20/10 | 0 | 7.000.000 | +7.000.000 |
| E006 | C008 | Reactivation | 25/10 | 25/10 | 0 | 2.000.000 | +2.000.000 |
| E007 | C005 | Cancellation effective | 12/10 | 31/10 | 10.000.000 | 0 | −10.000.000 |

Hai dòng E003 và E007 mô tả cùng một quy trình hủy:

- Ngày 12/10, customer yêu cầu hủy và hệ thống ghi nhận yêu cầu.
- Dịch vụ vẫn còn hiệu lực đến hết 31/10.
- Ngày 31/10, cancellation có hiệu lực; MRR của C005 về 0.

**Không cộng E003 thành churn.** E003 chỉ là request, delta MRR = 0. Chỉ E007 làm recurring entitlement kết thúc và tạo churn 10.000.000 VND.

### 4.3. Closing snapshot ngày 31/10/2026

| Customer | Opening MRR | Closing MRR | Giải thích |
|---|---:|---:|---|
| C001 | 30.000.000 | 38.000.000 | Expansion +8 triệu |
| C002 | 25.000.000 | 22.000.000 | Contraction −3 triệu |
| C003 | 20.000.000 | 20.000.000 | Unchanged |
| C004 | 15.000.000 | 15.000.000 | Unchanged |
| C005 | 10.000.000 | 0 | Churn −10 triệu |
| C006 | 0 | 5.000.000 | New +5 triệu |
| C007 | 0 | 7.000.000 | New +7 triệu |
| C008 | 0 | 2.000.000 | Reactivation +2 triệu |
| **Tổng** | **100.000.000** | **109.000.000** | **Net increase +9 triệu** |

Customer C008 từng có paid subscription trong lịch sử trước tháng 10 nhưng opening MRR bằng 0. Vì vậy đây là reactivation, không phải new. C006 và C007 chưa từng có paid MRR trước đó nên là new.

### 4.4. Quy tắc thời gian của kỳ

Để tránh event sát biên tháng bị đếm sai, định nghĩa kỳ bằng khoảng nửa mở:

\[
[2026\text{-}10\text{-}01\ 00{:}00,\ 
2026\text{-}11\text{-}01\ 00{:}00).
\]

Một cancellation có effective timestamp tại cuối ngày 31/10 theo timezone nghiệp vụ được chuẩn hóa thành trạng thái hết hiệu lực tại cutoff. Trong ví dụ bảng ngày, event E007 được tính vào tháng 10. Khi triển khai, phải xác định rõ timezone và cách chuyển thời điểm cuối ngày sang UTC; không dùng timestamp mơ hồ.

### 4.5. Phân biệt recorded time và effective time

Lịch sử subscription nên giữ tối thiểu hai thời gian:

- **Valid/effective time:** khi thay đổi có hiệu lực trong nghiệp vụ.
- **Transaction/recorded time:** khi hệ thống biết hoặc ghi nhận thay đổi.

Nếu sự kiện được ghi muộn hoặc backdate, báo cáo “điều gì đã có hiệu lực tại 31/10” và báo cáo “hệ thống đã biết điều gì tại 31/10” có thể khác nhau. Với phân tích tài chính, cần quy định snapshot theo effective state và giữ audit trail theo recorded time. Nếu cần tái lập báo cáo đã phát hành tại một ngày trong quá khứ, phải có bitemporal history hoặc snapshot version.

## 5. Tính MRR bridge và các chỉ số giữ chân

### 5.1. Phân rã movement

Từ lịch sử và snapshot:

| Movement | Customer | Số tiền (VND) |
|---|---|---:|
| New MRR | C006 + C007 | +12.000.000 |
| Reactivation MRR | C008 | +2.000.000 |
| Expansion MRR | C001 | +8.000.000 |
| Contraction MRR | C002 | −3.000.000 |
| Churned MRR | C005 | −10.000.000 |
| **Net new MRR** | | **+9.000.000** |

Tổng:

\[
100+12+2+8-3-10=109
\quad(\text{triệu VND}).
\]

### 5.2. MRR bridge dạng bảng

| Thành phần | MRR (triệu VND) | MRR sau movement (triệu VND) |
|---|---:|---:|
| Opening MRR | 100 | 100 |
| New | +12 | 112 |
| Reactivation | +2 | 114 |
| Expansion | +8 | 122 |
| Contraction | −3 | 119 |
| Churn | −10 | **109** |
| Other/FX | 0 | **109 Closing MRR** |

Đối soát:

\[
Closing_{\text{bridge}}-Closing_{\text{snapshot}}
=109.000.000-109.000.000=0.
\]

Nếu chênh lệch không bằng 0, không nên ép một movement vào nhóm “Other” để làm cho bảng cân. Hãy truy nguyên event thiếu/trùng, mapping, snapshot, FX, rounding, cancellation timing hoặc định nghĩa MRR.

### 5.3. Net new MRR và tăng trưởng MRR

Theo quy ước tách reactivation:

\[
\begin{aligned}
Net\ New\ MRR
={}&New+Reactivation+Expansion\\
&-Contraction-Churn\\
={}&12+2+8-3-10\\
={}&9\text{ triệu VND}.
\end{aligned}
\]

Tăng trưởng MRR so với opening:

\[
MRR\ Growth=\frac{109-100}{100}=9\%.
\]

Tỷ lệ này là tăng trưởng **run-rate** trong kỳ, không phải tăng trưởng doanh thu kế toán hay cash collection.

### 5.4. Gross Revenue Retention (GRR)

GRR đo tỷ lệ MRR đầu kỳ còn lại sau contraction và churn trong cohort customer đã có MRR ở opening:

\[
GRR=
\frac{Opening\ MRR-Contraction-Churn}
{Opening\ MRR}.
\]

Với dữ liệu giả lập:

\[
GRR=\frac{100-3-10}{100}=87\%.
\]

GRR không bao gồm new, reactivation hoặc expansion. Nó trả lời câu hỏi: **bao nhiêu phần trăm recurring revenue từ cohort hiện hữu đầu kỳ được giữ lại, trước khi tính tăng trưởng từ upsell?**

### 5.5. Net Revenue Retention (NRR)

NRR đo MRR của cohort opening sau khi cộng expansion và trừ contraction/churn:

\[
NRR=
\frac{Opening\ MRR+Expansion-Contraction-Churn}
{Opening\ MRR}.
\]

Trong ví dụ:

\[
NRR=\frac{100+8-3-10}{100}=95\%.
\]

Theo quy ước của bài, new và reactivation bị loại khỏi NRR vì hai nhóm này không thuộc cohort đang có MRR tại opening. Một số tổ chức có thể quy định reactivation khác; cần ghi rõ trong metric dictionary.

### 5.6. Logo retention và logo churn

Opening cohort có 5 customer trả phí. Cuối kỳ C001–C004 vẫn có MRR; C005 churn:

\[
Logo\ Retention=\frac45=80\%,\qquad
Logo\ Churn=\frac15=20\%.
\]

Đây là customer-level metric, không phải revenue-weighted metric. Churn một customer lớn có thể khiến GRR giảm nhiều hơn so với churn một customer nhỏ.

### 5.7. Tách tăng trưởng từ khách mới và khách hiện hữu

Tổng MRR additions:

\[
New+Reactivation+Expansion=12+2+8=22
\text{ triệu VND}.
\]

Tổng MRR losses:

\[
Contraction+Churn=3+10=13
\text{ triệu VND}.
\]

Net increase = 22 − 13 = **9 triệu VND**. Trong đó, upsell hiện hữu đóng góp +8 triệu, new +12 triệu, reactivation +2 triệu; contraction/churn làm mất 13 triệu.

Phân rã này giúp người quản lý biết tăng trưởng dựa vào acquisition hay expansion, đồng thời không che khuất mức doanh thu mất do churn.

## 6. Thiết kế data model và event ledger

### 6.1. Các bảng tối thiểu

Một mô hình có thể gồm:

| Bảng | Grain | Mục đích |
|---|---|---|
| `customers` | Một customer | First paid date, lifecycle attributes, segment |
| `subscriptions` | Một subscription | Customer, product, billing cadence, currency |
| `subscription_items` | Một recurring item/seat/add-on | Quantity, recurring price, discount, validity |
| `subscription_events` | Một business event | Upgrade, downgrade, cancellation request/effective, reactivation |
| `customer_mrr_snapshots` | Một customer × snapshot date | Opening/closing MRR theo định nghĩa |
| `mrr_movements` | Một customer × kỳ × movement type | Bridge đã phân loại, có thể truy vết event |

Không nhất thiết phải có đúng sáu bảng vật lý. Điều quan trọng là xác định grain và giữ được lịch sử thay đổi. Nếu nguồn là event-sourced, có thể dựng snapshot từ event log; nếu nguồn chỉ có trạng thái hiện tại, cần bổ sung history hoặc CDC để không mất quá khứ.

### 6.2. Event ledger cần có gì?

| Trường | Ý nghĩa | Kiểm tra |
|---|---|---|
| `event_id` | ID sự kiện | Duy nhất, không null |
| `subscription_id` | Subscription bị thay đổi | Có trong master |
| `customer_id` | Chủ thể billing | Không null, mapping hợp lệ |
| `event_type` | Plan change/cancel/reactivation... | Thuộc enum được duyệt |
| `recorded_at` | Hệ thống ghi nhận event | Timestamp hợp lệ |
| `effective_at` | Thời điểm nghiệp vụ có hiệu lực | Dùng cho state tại cutoff |
| `cancel_requested_at` | Thời điểm gửi yêu cầu hủy | Chỉ dùng để đo intent/workflow |
| `service_end_at` | Hết entitlement recurring | Đối chiếu cancellation |
| `mrr_before` | MRR chuẩn hóa trước event | Không âm nếu không có policy đặc biệt |
| `mrr_after` | MRR chuẩn hóa sau event | Không âm |
| `delta_mrr` | `mrr_after - mrr_before` | Đối soát số học |
| `currency` | Tiền tệ gốc | ISO currency code |
| `billing_interval` | Tháng/quý/năm... | Có conversion rule |
| `event_status` | Draft/posted/voided/reversed | Chỉ event có hiệu lực được tính |
| `source_event_id` | Liên kết event sửa/đảo | Audit và idempotency |
| `schema_version` | Phiên bản contract | Theo dõi thay đổi |

### 6.3. Lưu trạng thái lịch sử, không overwrite

Nếu customer nâng gói từ 30 lên 38 triệu, event phải ghi trước/sau hoặc delta +8 triệu cùng effective time. Không sửa giá trị 30 thành 38 trong một bảng hiện trạng rồi mất thông tin trước đó.

Với event bị nhập sai:

- Giữ event gốc để audit.
- Tạo correction/reversal có liên kết source event.
- Xác định cách dựng trạng thái hợp lệ tại cutoff.
- Không tính cả event gốc sai lẫn event đảo nếu chúng triệt tiêu nhưng logic downstream vẫn phân loại sai.

### 6.4. Subscription-level và customer-level MRR

Nếu một customer có nhiều subscription:

\[
MRR_{customer,t}
=\sum_{s\in subscriptions(customer)}
MRR_{s,t}.
\]

Một subscription bị hủy không đồng nghĩa customer churn nếu họ còn subscription hoặc add-on khác. Chỉ khi **tổng customer MRR** về 0 mới tính logo churn theo định nghĩa customer-level của bài.

### 6.5. Bitemporal thinking

Một event có hai trục thời gian:

- **Effective time:** trạng thái có hiệu lực khi nào.
- **Recorded time:** hệ thống biết điều đó khi nào.

Ví dụ yêu cầu hủy có hiệu lực 31/10 nhưng chỉ được nhập ngày 02/11 do xử lý chậm. Báo cáo restated theo effective date có thể điều chỉnh tháng 10; báo cáo “as known on 31/10” chưa thể biết sự kiện đó. Nếu báo cáo tài chính/management đã phát hành, phải có policy restatement, version và audit.

## 7. SQL: tạo MRR bridge từ snapshot và lịch sử

Các query dưới dùng cú pháp PostgreSQL và tên bảng giả định. Chúng minh họa cách phân tích; cần ánh xạ sang schema thật và kiểm tra data contract trước khi chạy.

### 7.1. Kiểm tra opening snapshot

~~~sql
SELECT
    COUNT(*) AS customer_rows,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(mrr_amount) AS opening_mrr,
    COUNT(*) FILTER (WHERE mrr_amount < 0) AS negative_mrr_rows
FROM customer_mrr_snapshots
WHERE snapshot_date = DATE '2026-09-30';
~~~

Trong ví dụ đơn giản, kỳ vọng 5 customer, 5 ID duy nhất, tổng 100.000.000 VND và không có MRR âm. Nếu snapshot lưu cả customer có MRR bằng 0, row count không nhất thiết bằng số paying customers; cần phân biệt số row với số customer MRR > 0.

### 7.2. Tóm tắt event ledger theo effective date

~~~sql
WITH period_events AS (
    SELECT
        event_id,
        customer_id,
        event_type,
        recorded_at,
        effective_at,
        mrr_before,
        mrr_after,
        delta_mrr,
        CASE
            WHEN event_type = 'new_subscription'
                THEN 'subscription_start'
            WHEN event_type = 'reactivation'
                THEN 'subscription_reactivation'
            WHEN event_type = 'plan_change' AND delta_mrr > 0
                THEN 'plan_increase'
            WHEN event_type = 'plan_change' AND delta_mrr < 0
                THEN 'plan_decrease'
            WHEN event_type = 'cancellation_effective'
                AND mrr_after = 0
                THEN 'subscription_cancellation'
            ELSE 'other_or_review'
        END AS movement_type
    FROM subscription_events
    WHERE effective_at >= TIMESTAMP '2026-10-01 00:00:00'
      AND effective_at <  TIMESTAMP '2026-11-01 00:00:00'
      AND event_status = 'posted'
      AND event_type <> 'cancel_requested'
)
SELECT
    movement_type,
    COUNT(*) AS event_count,
    SUM(delta_mrr) AS signed_mrr_delta
FROM period_events
GROUP BY movement_type
ORDER BY movement_type;
~~~

Đây là **event-level activity**, chưa phải customer-level MRR bridge: một subscription có thể bị hủy trong khi customer vẫn còn subscription khác. Delta dương là tăng và delta âm là giảm. Query loại cancellation request vì request chưa làm thay đổi recurring entitlement. Customer churn chỉ được xác định sau khi aggregate toàn bộ subscription của customer và xác nhận closing MRR bằng 0. Nếu cancellation effective timestamp được lưu theo một timezone khác, phải chuẩn hóa trước cutoff.

`other_or_review` cần được điều tra, không được tự động cộng vào new/expansion. Các event reversal, price correction, currency adjustment hoặc migration cần quy tắc riêng.

### 7.3. Phân loại bridge theo opening/closing customer state

Đối với bridge tháng, phân loại endpoint giúp mỗi customer thuộc một movement chính. Giả sử bảng snapshot có một dòng/customer/date và `customers.first_paid_at` là lịch sử paid MRR đầu tiên:

~~~sql
WITH opening AS (
    SELECT customer_id, SUM(mrr_amount) AS opening_mrr
    FROM customer_mrr_snapshots
    WHERE snapshot_date = DATE '2026-09-30'
    GROUP BY customer_id
),
closing AS (
    SELECT customer_id, SUM(mrr_amount) AS closing_mrr
    FROM customer_mrr_snapshots
    WHERE snapshot_date = DATE '2026-10-31'
    GROUP BY customer_id
),
all_customers AS (
    SELECT customer_id FROM opening
    UNION
    SELECT customer_id FROM closing
),
states AS (
    SELECT
        a.customer_id,
        COALESCE(o.opening_mrr, 0) AS opening_mrr,
        COALESCE(c.closing_mrr, 0) AS closing_mrr,
        cu.first_paid_at
    FROM all_customers a
    LEFT JOIN opening o USING (customer_id)
    LEFT JOIN closing c USING (customer_id)
    LEFT JOIN customers cu USING (customer_id)
),
classified AS (
    SELECT
        customer_id,
        opening_mrr,
        closing_mrr,
        CASE
            WHEN opening_mrr = 0 AND closing_mrr > 0
                AND first_paid_at >= TIMESTAMP '2026-10-01'
                THEN 'new'
            WHEN opening_mrr = 0 AND closing_mrr > 0
                AND first_paid_at < TIMESTAMP '2026-10-01'
                THEN 'reactivation'
            WHEN opening_mrr = 0 AND closing_mrr > 0
                THEN 'unknown_lifecycle'
            WHEN opening_mrr > 0 AND closing_mrr = 0
                THEN 'churn'
            WHEN closing_mrr > opening_mrr
                THEN 'expansion'
            WHEN closing_mrr < opening_mrr
                THEN 'contraction'
            ELSE 'unchanged'
        END AS movement_type,
        closing_mrr - opening_mrr AS delta_mrr
    FROM states
)
SELECT
    movement_type,
    COUNT(*) AS customers,
    SUM(delta_mrr) AS signed_mrr_delta
FROM classified
GROUP BY movement_type
ORDER BY movement_type;
~~~

Nếu `first_paid_at` null hoặc không đủ lịch sử, query gán nhãn `unknown_lifecycle`; không được phân loại chắc chắn là new. Dừng phát hành bridge cuối cho tới khi owner xử lý exception này. Query endpoint phân loại monthly net movement; nó không cho biết gross upgrade/downgrade trong cùng kỳ nếu hai thay đổi bù trừ nhau.

### 7.4. Đối soát bridge với closing snapshot

~~~sql
WITH opening AS (
    SELECT SUM(mrr_amount) AS amount
    FROM customer_mrr_snapshots
    WHERE snapshot_date = DATE '2026-09-30'
),
closing AS (
    SELECT SUM(mrr_amount) AS amount
    FROM customer_mrr_snapshots
    WHERE snapshot_date = DATE '2026-10-31'
),
movement AS (
    SELECT
        SUM(CASE WHEN movement_type IN ('new','reactivation','expansion')
            THEN delta_mrr ELSE 0 END) AS additions,
        SUM(CASE WHEN movement_type IN ('contraction','churn')
            THEN delta_mrr ELSE 0 END) AS reductions,
        SUM(CASE WHEN movement_type IN (
            'other_or_review','unknown_lifecycle'
        )
            THEN delta_mrr ELSE 0 END) AS other_delta
    FROM classified_mrr_movements
)
SELECT
    o.amount AS opening_mrr,
    m.additions,
    m.reductions,
    m.other_delta,
    o.amount + m.additions + m.reductions + m.other_delta
        AS bridge_closing_mrr,
    c.amount AS snapshot_closing_mrr,
    (o.amount + m.additions + m.reductions + m.other_delta)
        - c.amount AS reconciliation_difference
FROM opening o
CROSS JOIN closing c
CROSS JOIN movement m;
~~~

Query giả định `classified_mrr_movements` đã được materialize từ bước phân loại endpoint và lưu signed delta: contraction/churn đã âm. Nếu bảng lưu magnitude dương cho reductions, đổi công thức cho đúng một lần. Không dùng cùng lúc signed negative và phép trừ amount dương. `unknown_lifecycle` phải được hiển thị như exception; không được coi là movement đã hiểu rõ để phát hành báo cáo cuối.

Kỳ vọng reconciliation difference = 0. Nếu không bằng 0, hãy xuất danh sách customer chênh lệch và event liên quan; không chỉ báo một con số tổng.

### 7.5. Tìm yêu cầu hủy chưa có hiệu lực

~~~sql
SELECT
    customer_id,
    subscription_id,
    cancel_requested_at,
    service_end_at,
    subscription_status
FROM subscriptions
WHERE cancel_requested_at >= TIMESTAMP '2026-10-01'
  AND cancel_requested_at <  TIMESTAMP '2026-11-01'
  AND (service_end_at IS NULL
       OR service_end_at >= TIMESTAMP '2026-11-01')
ORDER BY cancel_requested_at;
~~~

Danh sách này là **pending/future cancellation review**, không phải churn trong tháng 10. Cần kiểm tra timezone và ý nghĩa inclusive/exclusive của `service_end_at` trong hệ thống thật.

## 8. Python/pandas: dựng bridge và truy nguyên movement

### 8.1. Tạo snapshot và event history giả lập

~~~python
import pandas as pd

opening = pd.DataFrame([
    ("C001", 30_000_000),
    ("C002", 25_000_000),
    ("C003", 20_000_000),
    ("C004", 15_000_000),
    ("C005", 10_000_000),
], columns=["customer_id", "mrr"])

closing = pd.DataFrame([
    ("C001", 38_000_000),
    ("C002", 22_000_000),
    ("C003", 20_000_000),
    ("C004", 15_000_000),
    ("C005", 0),
    ("C006", 5_000_000),
    ("C007", 7_000_000),
    ("C008", 2_000_000),
], columns=["customer_id", "mrr"])

events = pd.DataFrame([
    ("E001","C001","plan_change","2026-10-05","2026-10-05",
     30_000_000,38_000_000,8_000_000),
    ("E002","C002","plan_change","2026-10-08","2026-10-08",
     25_000_000,22_000_000,-3_000_000),
    ("E003","C005","cancel_requested","2026-10-12",None,
     10_000_000,10_000_000,0),
    ("E004","C006","new_subscription","2026-10-15","2026-10-15",
     0,5_000_000,5_000_000),
    ("E005","C007","new_subscription","2026-10-20","2026-10-20",
     0,7_000_000,7_000_000),
    ("E006","C008","reactivation","2026-10-25","2026-10-25",
     0,2_000_000,2_000_000),
    ("E007","C005","cancellation_effective","2026-10-12","2026-10-31",
     10_000_000,0,-10_000_000),
], columns=[
    "event_id","customer_id","event_type","recorded_at","effective_at",
    "mrr_before","mrr_after","delta_mrr"
])

first_paid = pd.DataFrame([
    ("C001","2024-02-01"),
    ("C002","2024-05-10"),
    ("C003","2025-01-15"),
    ("C004","2025-04-01"),
    ("C005","2025-06-01"),
    ("C006","2026-10-15"),
    ("C007","2026-10-20"),
    ("C008","2025-03-01"),
], columns=["customer_id","first_paid_at"])

for frame in (events, first_paid):
    for col in ("recorded_at","effective_at","first_paid_at"):
        if col in frame.columns:
            frame[col] = pd.to_datetime(frame[col], errors="coerce")

assert opening["customer_id"].is_unique
assert closing["customer_id"].is_unique
assert events["event_id"].is_unique
assert (opening["mrr"] >= 0).all()
assert (closing["mrr"] >= 0).all()
assert (events["mrr_before"] >= 0).all()
assert (events["mrr_after"] >= 0).all()
assert (
    events["delta_mrr"]
    == events["mrr_after"] - events["mrr_before"]
).all()
~~~

Event E003 có `effective_at` rỗng vì đó chỉ là cancellation request; E007 có ngày hiệu lực. Trong nguồn thật, nên có event status và source reference để xử lý request, cancel, reversal và correction không bị đếm hai lần.

### 8.2. Kiểm tra event theo thời gian

~~~python
period_start = pd.Timestamp("2026-10-01")
period_end_exclusive = pd.Timestamp("2026-11-01")

effective_events = events.loc[
    events["effective_at"].ge(period_start)
    & events["effective_at"].lt(period_end_exclusive)
    & events["event_type"].ne("cancel_requested")
].copy()

assert len(effective_events) == 6
print(
    effective_events[
        ["event_id","customer_id","event_type","effective_at","delta_mrr"]
    ].sort_values(["effective_at","event_id"])
)
~~~

Có 6 event làm thay đổi recurring state: upgrade, downgrade, hai new subscription, reactivation và cancellation effective. Cancellation request không nằm trong tập event có delta MRR.

### 8.3. Phân loại customer theo opening và closing

~~~python
opening = opening.rename(columns={"mrr":"opening_mrr"})
closing = closing.rename(columns={"mrr":"closing_mrr"})

states = (
    opening.merge(closing, on="customer_id", how="outer")
    .merge(first_paid, on="customer_id", how="left")
)
states[["opening_mrr","closing_mrr"]] = (
    states[["opening_mrr","closing_mrr"]].fillna(0)
)

def classify_movement(row):
    before = row["opening_mrr"]
    after = row["closing_mrr"]
    first_paid_at = row["first_paid_at"]

    if before == 0 and after > 0:
        if pd.isna(first_paid_at):
            return "unknown_lifecycle"
        if first_paid_at >= period_start:
            return "new"
        return "reactivation"
    if before > 0 and after == 0:
        return "churn"
    if after > before:
        return "expansion"
    if after < before:
        return "contraction"
    return "unchanged"

states["movement_type"] = states.apply(classify_movement, axis=1)
states["delta_mrr"] = states["closing_mrr"] - states["opening_mrr"]

assert not states["movement_type"].eq("unknown_lifecycle").any()
~~~

Phân loại theo endpoint bảo đảm một customer chỉ có một net movement chính trong bridge. Nếu customer có nhiều subscription, trước bước này phải aggregate MRR về customer level ở cả hai snapshot.

### 8.4. Tạo bridge và đối soát

~~~python
bridge = (
    states.groupby("movement_type", as_index=False)
    .agg(
        customers=("customer_id","nunique"),
        signed_delta_mrr=("delta_mrr","sum"),
    )
)

opening_total = states["opening_mrr"].sum()
closing_total = states["closing_mrr"].sum()
net_change = states["delta_mrr"].sum()

assert opening_total == 100_000_000
assert closing_total == 109_000_000
assert net_change == 9_000_000
assert opening_total + net_change == closing_total

print(bridge.sort_values("movement_type"))
print({
    "opening_mrr": opening_total,
    "closing_mrr": closing_total,
    "net_new_mrr": net_change,
    "reconciliation_difference": opening_total + net_change - closing_total,
})
~~~

Kết quả cần đối soát:

| Movement | Customer | Signed delta MRR |
|---|---:|---:|
| new | 2 | +12.000.000 |
| reactivation | 1 | +2.000.000 |
| expansion | 1 | +8.000.000 |
| contraction | 1 | −3.000.000 |
| churn | 1 | −10.000.000 |
| unchanged | 2 | 0 |

### 8.5. Tính GRR, NRR, logo retention

~~~python
opening_cohort = states.loc[states["opening_mrr"] > 0].copy()

expansion_mrr = states.loc[
    states["movement_type"].eq("expansion"), "delta_mrr"
].sum()
contraction_mrr = -states.loc[
    states["movement_type"].eq("contraction"), "delta_mrr"
].sum()
churn_mrr = -states.loc[
    states["movement_type"].eq("churn"), "delta_mrr"
].sum()

grr = (
    opening_total - contraction_mrr - churn_mrr
) / opening_total
nrr = (
    opening_total + expansion_mrr - contraction_mrr - churn_mrr
) / opening_total
logo_retention = (
    opening_cohort["closing_mrr"].gt(0).sum()
    / opening_cohort["customer_id"].nunique()
)

print({
    "GRR": grr,
    "NRR": nrr,
    "logo_retention": logo_retention,
})

assert round(grr, 4) == 0.87
assert round(nrr, 4) == 0.95
assert round(logo_retention, 4) == 0.80
~~~

Đoạn code chỉ tính cohort đã có MRR ở opening. New/reactivation không được đưa vào NRR. Nếu báo cáo có định nghĩa khác, hãy đổi metric contract và nêu rõ.

### 8.6. Event gross movements và endpoint bridge

Nếu cần biết có bao nhiêu lần nâng/hạ gói trong tháng, dùng event ledger:

~~~python
gross_by_event = (
    effective_events.groupby("event_type", as_index=False)
    .agg(
        event_count=("event_id","nunique"),
        signed_delta_mrr=("delta_mrr","sum"),
    )
)
print(gross_by_event)
~~~

Không cộng `gross_by_event` vào bridge đã phân loại endpoint một lần nữa. Một customer nâng rồi hạ trong tháng có thể tạo hai gross events nhưng net bridge chỉ phản ánh chênh lệch giữa opening và closing.

### 8.7. Phân tích pending cancellation

~~~python
cancel_requests = events.loc[
    events["event_type"].eq("cancel_requested")
].copy()

effective_cancels = events.loc[
    events["event_type"].eq("cancellation_effective"),
    ["customer_id","effective_at"],
]

pending = cancel_requests.merge(
    effective_cancels,
    on="customer_id",
    how="left",
    suffixes=("_request","_effective"),
)
print(pending)
~~~

Ví dụ này cho thấy request và effective event là hai bước riêng. Trong dữ liệu thật, join theo `subscription_id` và cancellation request ID, không chỉ theo customer ID, vì một customer có thể có nhiều subscription hoặc gửi nhiều yêu cầu hủy.

## 9. R: tính bridge và retention metrics

### 9.1. Tạo snapshot

~~~r
opening <- data.frame(
  customer_id=c("C001","C002","C003","C004","C005"),
  opening_mrr=c(30000000,25000000,20000000,15000000,10000000)
)

closing <- data.frame(
  customer_id=c("C001","C002","C003","C004",
                "C005","C006","C007","C008"),
  closing_mrr=c(38000000,22000000,20000000,15000000,
                0,5000000,7000000,2000000)
)

first_paid <- data.frame(
  customer_id=c("C001","C002","C003","C004",
                "C005","C006","C007","C008"),
  first_paid_at=as.Date(c(
    "2024-02-01","2024-05-10","2025-01-15","2025-04-01",
    "2025-06-01","2026-10-15","2026-10-20","2025-03-01"
  ))
)

stopifnot(
  !anyDuplicated(opening$customer_id),
  !anyDuplicated(closing$customer_id),
  all(opening$opening_mrr >= 0),
  all(closing$closing_mrr >= 0)
)
~~~

### 9.2. Ghép trạng thái và phân loại

~~~r
states <- merge(
  opening,closing,
  by="customer_id",
  all=TRUE
)
states <- merge(
  states,first_paid,
  by="customer_id",
  all.x=TRUE
)
states$opening_mrr[is.na(states$opening_mrr)] <- 0
states$closing_mrr[is.na(states$closing_mrr)] <- 0

period_start <- as.Date("2026-10-01")
before <- states$opening_mrr
after <- states$closing_mrr
first_paid_date <- states$first_paid_at

states$movement_type <- "unchanged"
zero_to_positive <- before==0 & after>0
states$movement_type[zero_to_positive & is.na(first_paid_date)] <-
  "unknown_lifecycle"
states$movement_type[zero_to_positive & !is.na(first_paid_date)
                     & first_paid_date>=period_start] <- "new"
states$movement_type[zero_to_positive & !is.na(first_paid_date)
                     & first_paid_date<period_start] <- "reactivation"
states$movement_type[before>0 & after==0] <- "churn"
states$movement_type[before>0 & after>before] <- "expansion"
states$movement_type[before>0 & after>0 & after<before] <- "contraction"
states$delta_mrr <- states$closing_mrr-states$opening_mrr

stopifnot(!any(states$movement_type=="unknown_lifecycle"))
~~~

### 9.3. Tạo bridge và tính GRR/NRR

~~~r
bridge <- aggregate(
  delta_mrr ~ movement_type,
  data=states,
  FUN=sum
)
customer_counts <- aggregate(
  customer_id ~ movement_type,
  data=states,
  FUN=function(x) length(unique(x))
)
names(customer_counts)[2] <- "customers"
bridge <- merge(bridge,customer_counts,by="movement_type")

opening_total <- sum(states$opening_mrr)
closing_total <- sum(states$closing_mrr)
net_change <- sum(states$delta_mrr)

expansion_mrr <- sum(
  states$delta_mrr[states$movement_type=="expansion"]
)
contraction_mrr <- -sum(
  states$delta_mrr[states$movement_type=="contraction"]
)
churn_mrr <- -sum(
  states$delta_mrr[states$movement_type=="churn"]
)

grr <- (opening_total-contraction_mrr-churn_mrr)/opening_total
nrr <- (
  opening_total+expansion_mrr-contraction_mrr-churn_mrr
)/opening_total

opening_cohort <- states[states$opening_mrr>0,]
logo_retention <- mean(opening_cohort$closing_mrr>0)

print(bridge)
print(c(
  opening_mrr=opening_total,
  closing_mrr=closing_total,
  net_change=net_change,
  grr=grr,
  nrr=nrr,
  logo_retention=logo_retention
))

stopifnot(
  opening_total==100000000,
  closing_total==109000000,
  net_change==9000000,
  abs(grr-0.87)<1e-10,
  abs(nrr-0.95)<1e-10,
  abs(logo_retention-0.80)<1e-10
)
~~~

R và Python cùng dùng customer-level endpoint classification nên phải cho cùng bridge. Nếu hai công cụ khác nhau, kiểm tra null lifecycle date, duplicate snapshot, kiểu số, rounding và rule phân loại trước khi xem chênh lệch là lỗi business.

## 10. Đối soát và kiểm soát chất lượng

### 10.1. Các invariant cần kiểm

| Kiểm tra | Điều kiện |
|---|---|
| Event ID | Unique và không null |
| Customer/subscription key | Mapping tồn tại |
| MRR values | Không âm nếu metric contract không cho phép |
| Delta | `delta_mrr = mrr_after - mrr_before` |
| Event sequence | MRR after của event trước khớp MRR before của event kế tiếp tại cùng effective sequence |
| Snapshot | Opening/closing cùng metric definition và currency basis |
| Bridge | Opening + signed movements = closing |
| Lifecycle | New/reactivation phân biệt được bằng history |
| Cancellation | Request không tự tạo churn; effective event được ghi đúng |
| Event status | Voided/reversed/correction không bị tính hai lần |
| Grain | Không nhân bản customer khi join item, invoice hoặc event |
| Cutoff | Effective timestamp nằm đúng kỳ theo timezone đã chốt |

### 10.2. Kiểm tra chuỗi MRR trước/sau

Với một subscription, sau khi sort event theo effective time và tie-breaker ổn định:

\[
MRR^{(k)}_{\text{before}}
\stackrel{?}{=}MRR^{(k-1)}_{\text{after}}.
\]

Nếu không khớp, có thể thiếu event, event bị nhập trùng, correction chưa áp dụng hoặc có thay đổi ngoài ledger. Đừng sửa delta để ép chuỗi khớp; tìm nguồn sự thật và lưu cách xử lý.

### 10.3. Bridge không khớp snapshot

Các nguyên nhân thường gặp:

- Snapshot opening/closing dùng FX rate khác.
- Cancellation request bị tính như effective churn.
- Event backdated/late-arriving chưa được đưa vào.
- Subscription item/add-on bị bỏ sót.
- Một customer có nhiều subscription nhưng join fan-out.
- Event correction được cộng cả bản gốc và bản sửa.
- Discount hoặc billing interval được chuẩn hóa khác nhau.
- Một thay đổi price catalog bị ghi nhầm thành expansion/contraction.
- Làm tròn từng dòng thay vì sau khi aggregate.

### 10.4. Reconciliation waterfall

Khi difference khác 0, lập bảng:

| Bước | Kiểm tra | Output cần giữ |
|---|---|---|
| 1 | Tổng snapshot opening | Amount, row count, unique customer |
| 2 | Tổng event delta hợp lệ | Count theo event type, amount |
| 3 | Tổng snapshot closing | Amount, row count, unique customer |
| 4 | Chênh bridge vs snapshot | Signed difference |
| 5 | Top customer contribution | Customer, opening, movement, closing |
| 6 | Unmapped/unknown event | Event ID, reason, owner |
| 7 | Late/corrected events | Recorded/effective time, version |
| 8 | Re-run sau xử lý | New run ID và reconciliation |

Không phân bổ difference theo tỷ lệ vào các movement để bảng “đẹp”. Nếu chưa giải thích được, ghi rõ phần MRR chưa đối soát và chặn việc dùng báo cáo như số liệu cuối cùng.

### 10.5. Dùng tolerance có kiểm soát

Nếu nguồn có số thập phân hoặc quy đổi FX, có thể có sai khác do rounding. Đặt tolerance dựa trên currency precision và policy, ví dụ chênh dưới 1 VND sau khi aggregate có thể được xem là rounding. Không đặt tolerance lớn tùy tiện để bỏ qua một nhóm customer chưa mapping.

Nên lưu cả:

- Raw reconciliation difference.
- Difference sau quy tắc rounding được duyệt.
- Số customer/event gây ra difference.
- Người duyệt và lý do chấp nhận nếu không bằng 0 tuyệt đối.

## 11. Phân tích driver sâu hơn

### 11.1. Phân tích churn theo plan và tenure

Sau khi bridge đã đối soát, có thể phân rã churn MRR theo:

- Plan tại opening.
- Tenure tại ngày churn.
- Customer segment.
- Acquisition cohort.
- Số seat hoặc add-on.
- Kênh acquisition nếu được phép và có dữ liệu tin cậy.

Ví dụ, nếu phần lớn churn MRR đến từ nhóm Team có tenure dưới 90 ngày, đây là tín hiệu để điều tra onboarding, expectation mismatch hoặc pricing. Nó chưa chứng minh một yếu tố cụ thể gây churn; cần kiểm tra denominator, cohort size và biến gây nhiễu.

### 11.2. Contraction và expansion

Phân tích:

- Tỷ lệ customer có expansion/contraction.
- MRR trung bình thay đổi trên mỗi customer affected.
- Số seat thay đổi so với plan change.
- Tỷ lệ giảm gói sau promotional period.
- Upgrade/downgrade theo product version hoặc segment.

Đừng chỉ nhìn tổng tiền. Một customer enterprise downgrade lớn có thể chi phối tổng contraction; median movement và distribution giúp hiểu tính phổ biến.

### 11.3. Cancellation request funnel

Tách các bước:

1. Customer mở trang hủy.
2. Customer gửi yêu cầu hủy.
3. Yêu cầu được xác nhận/đưa vào pending.
4. Customer được retention offer hoặc đổi gói.
5. Cancellation có hiệu lực hoặc request bị thu hồi.

Đo conversion từng bước và thời gian xử lý. **Cancel request rate không đồng nghĩa churn rate.** Nếu retention team cứu được một phần customer trước ngày effective, số request sẽ lớn hơn churn thực tế.

### 11.4. Forecast MRR và leading indicators

MRR bridge có thể cung cấp driver cho forecast:

\[
MRR_{t+1}=MRR_t+New+Reactivation+Expansion
-Contraction-Churn+Other.
\]

Có thể dự báo từng movement dựa trên:

- Pipeline/expected new paid subscriptions.
- Upgrade/downgrade propensity.
- Cancellation requests chưa có hiệu lực.
- Dunning/failed-payment queue.
- Contract renewal calendar.
- Seasonal/marketing changes.

Không coi pending cancellations là churn chắc chắn; dùng xác suất hiệu lực dựa trên lịch sử và ghi uncertainty. Forecast cần backtest theo kỳ và tách actual/forecast.

### 11.5. Cohort analysis

Tạo cohort theo tháng paid MRR đầu tiên và theo dõi:

- Customer retention.
- GRR/NRR theo cohort.
- MRR expansion/contraction.
- Thời gian đến lần nâng/hạ gói đầu tiên.
- Thời gian từ cancel request đến effective cancellation.

Không so cohort chưa đủ tuổi với cohort đã quan sát lâu mà không chuẩn hóa thời gian theo dõi. Nếu tháng gần nhất chưa mature, đánh dấu partial cohort.

## 12. Diễn giải kết quả và đề xuất hành động

### 12.1. Đọc bridge theo thứ tự

1. **Reconcile trước:** closing bridge phải khớp snapshot.
2. **Xem additions:** new/reactivation/expansion đóng góp bao nhiêu.
3. **Xem losses:** contraction/churn lấy đi bao nhiêu.
4. **Xem concentration:** movement có tập trung ở vài customer lớn hay phổ biến.
5. **Xem timing:** request và effective cancellation có độ trễ bao lâu.
6. **Xem retention:** GRR/NRR và logo retention có cải thiện không.
7. **Xem data limitations:** FX, late events, history completeness và metric policy.

### 12.2. Kết luận mẫu cho dữ liệu giả lập

> MRR tháng 10 tăng từ **100 triệu lên 109 triệu VND**, tương đương **+9%**. Tổng additions là 22 triệu, gồm new 12 triệu, reactivation 2 triệu và expansion 8 triệu. Tổng losses là 13 triệu, gồm contraction 3 triệu và churn 10 triệu. GRR là **87%**, NRR là **95%**, logo retention của opening cohort là **80%**. Một yêu cầu hủy ghi ngày 12/10 nhưng chỉ có hiệu lực 31/10; vì vậy chỉ ghi churn tại ngày hiệu lực. Bridge khớp closing snapshot với difference bằng 0 trong bộ dữ liệu giả lập. Ưu tiên tiếp theo là xem nguyên nhân churn của C005 và contraction của C002, đồng thời phân tích funnel cancel request để tìm cơ hội retention. Các con số không đại diện dữ liệu doanh nghiệp thật và chưa chứng minh nguyên nhân churn.

### 12.3. Khuyến nghị theo bằng chứng

| Quan sát | Khuyến nghị điều tra/hành động | Bằng chứng cần thêm |
|---|---|---|
| Churn MRR 10 triệu tập trung một customer | Review reason code, support history, renewal conversation | Exit reason có cấu trúc, timeline |
| Contraction 3 triệu | Kiểm seat usage, downgrade reason, discount expiration | Usage trend, plan history |
| Reactivation 2 triệu | Theo dõi cohort quay lại và nguồn win-back | Campaign cost, retained MRR sau 3–6 tháng |
| Cancel request khác effective churn | Báo pending cancellation và save rate riêng | Request-to-effective funnel |
| NRR dưới 100% | Ưu tiên retention/expansion trong opening cohort | Cohort NRR, customer segment |

Không kết luận “giảm giá sẽ giảm churn” chỉ từ việc churn tăng. Để đánh giá causal impact của retention offer, có thể thiết kế experiment/holdout phù hợp và tính cả cost.

## 13. Quy trình thực hiện dự án từ đầu đến cuối

### 13.1. Các bước công việc

| Bước | Việc làm | Output |
|---|---|---|
| 1. Clarify | Xác định câu hỏi, owner, kỳ và currency | Problem brief |
| 2. Metric contract | Chốt MRR, cutoff, discount, tax, annualization, new/reactivation | Metric dictionary |
| 3. Source mapping | Xác định subscription, item, event, customer và snapshot sources | Data map |
| 4. History reconstruction | Chuẩn hóa effective/recorded time, correction và reversal | Valid event ledger |
| 5. Snapshot build | Tính MRR tại opening và closing cho từng customer | Snapshot tables |
| 6. Classification | Phân loại new/reactivation/expansion/contraction/churn | Customer movement table |
| 7. Reconciliation | Đối chiếu bridge và closing snapshot, điều tra difference | Reconciliation report |
| 8. Retention metrics | Tính GRR, NRR, logo retention/churn | KPI table |
| 9. Driver analysis | Phân tích theo plan, segment, tenure, reason và cohort | Driver findings |
| 10. Recommendation | Đề xuất hành động, owner, expected impact và limitation | Decision memo |
| 11. Reproducibility | Lưu query, code, config, snapshot và run ID | Analysis manifest |

### 13.2. Thứ tự ưu tiên

Không bắt đầu bằng biểu đồ churn theo segment khi chưa chắc opening/closing snapshot khớp. Sai MRR definition sẽ lan sang mọi metric phía sau. Thứ tự ưu tiên:

1. Metric definition.
2. Source/history correctness.
3. Snapshot and bridge reconciliation.
4. Retention metric.
5. Segment/driver analysis.
6. Recommendation.

### 13.3. Phân tích theo thời gian và cohort

Để so tháng này với tháng trước, giữ cố định:

- MRR definition và FX basis.
- Cutoff/timezone.
- New/reactivation policy.
- Discount/proration rules.
- Customer/account grain.
- Event correction/restatement policy.

Nếu thay đổi metric contract, tạo restated history hoặc báo song song old/new definition trong thời gian chuyển đổi. Không nối chuỗi KPI cũ và mới như thể hoàn toàn tương đương.

### 13.4. Phân tích theo segment

Các dimension hữu ích:

- Plan/edition.
- Customer size hoặc seat band.
- Industry/market.
- Acquisition cohort.
- Tenure band.
- Renewal month.
- Billing interval.
- Support contact/usage band (nếu được phép và có định nghĩa).

Khi phân đoạn, kiểm tra cả MRR amount và customer count. Một segment có churn MRR lớn vì có một hợp đồng rất lớn không nhất thiết có tỷ lệ churn cao hơn.

## 14. Sai lầm thường gặp khi giải thích MRR

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Coi billings là MRR | Annual invoice làm phình run-rate | Chuẩn hóa phí recurring theo tháng |
| Cộng one-time fee vào MRR | MRR bị thổi phồng | Tách recurring/non-recurring |
| Cộng thuế vào net MRR | Khó so giá trị recurring | Chốt tax treatment |
| Ghi churn tại cancel request | Churn sớm hơn ngày dịch vụ hết hiệu lực | Dùng effective/service end date |
| Coi hạ gói là churn | Churn logo và churn MRR sai | Phân biệt contraction và zero-MRR churn |
| Coi mọi khách quay lại là new | Acquisition bị phóng đại | Dùng first paid history để phân biệt reactivation |
| Đếm churn ở subscription thay vì customer | Customer còn add-on vẫn bị tính churn | Aggregate customer MRR trước |
| Cộng toàn bộ MRR after của upgrade | Expansion bị tính cả base MRR | Dùng delta = after − before |
| Cộng request và effective cancellation | Churn bị đếm hai lần | Event lifecycle và idempotency |
| Chỉ lưu current plan | Không truy nguyên được thay đổi | Giữ event history hoặc snapshots |
| Dùng recorded date thay effective date | Movement vào sai kỳ | Chốt temporal semantics |
| Không giữ recorded time | Không tái lập được “as known at” | Bitemporal audit |
| Join invoice line trực tiếp với event | Fan-out, nhân MRR | Aggregate đúng grain trước join |
| Bỏ event reversal | Movement bị sai | Source event link, correction logic |
| Dùng FX rate thay đổi mà không tách FX | Nhầm FX với expansion/contraction | Constant currency hoặc FX bridge |
| Trừ one-time refund vào MRR | MRR bị sai | Tách cash/refund khỏi recurring run-rate |
| Coi failed payment là churn ngay | Churn tăng giả | Dunning/grace/entitlement policy |
| Coi pending cancellation là churn chắc chắn | Forecast và churn actual bị trộn | Báo pending queue riêng |
| Cộng gross events vào endpoint bridge | Double count upgrade/downgrade | Chọn event gross hoặc endpoint net cho từng mục tiêu |
| Chấp nhận reconciliation difference không giải thích | Không đáng tin cậy | Waterfall và exception owner |
| Đặt tolerance quá lớn | Che lỗi mapping/source | Tolerance theo precision có phê duyệt |
| So GRR/NRR khác định nghĩa | So sánh sai giữa team/công ty | Metric dictionary và version |
| Đưa new MRR vào NRR | Cohort retention bị thổi phồng | Giữ opening cohort denominator |
| Dùng MRR growth thay revenue growth | Sai ngôn ngữ tài chính | Báo riêng MRR, billings, cash, recognized revenue |
| Kết luận nguyên nhân từ bridge | Nhầm mô tả với causal explanation | Điều tra reason, cohort và thử nghiệm |

## 15. Artifact cần bàn giao

Một dự án có thể tái lập nên bàn giao:

1. **Problem brief:** câu hỏi kinh doanh, quyết định, kỳ, owner và scope.
2. **MRR metric dictionary:** recurring/non-recurring, tax, discount, annualization, currency, pause/trial policy.
3. **Temporal policy:** effective time, recorded time, timezone, cutoff và restatement.
4. **Data map:** source tables, grain, key, owner và lineage.
5. **Event ledger extract:** event IDs, before/after/delta, event status và source references.
6. **Opening/closing snapshots:** customer-level MRR và tổng kiểm tra.
7. **Movement classification:** từng customer, movement type, signed delta và lý do.
8. **SQL/Python/R analysis:** query/script, parameters và version.
9. **Reconciliation report:** opening + movements = closing, exception list và sign-off.
10. **Retention dashboard/table:** GRR, NRR, logo retention/churn với definition.
11. **Driver analysis:** plan, tenure, segment, reason và cohort.
12. **Decision memo:** findings, evidence, limitations, recommendation và owner.
13. **Run manifest:** source snapshot, cutoff, code commit, config, run ID và output hash.
14. **Runbook:** late event, correction, failed reconciliation, rerun và escalation.

### 15.1. Mẫu decision brief

~~~text
Question:
Period / currency / cutoff:
MRR definition version:
Opening MRR:
New MRR:
Reactivation MRR:
Expansion MRR:
Contraction MRR:
Churned MRR:
Other / FX:
Closing MRR (bridge):
Closing MRR (snapshot):
Reconciliation difference:
MRR growth:
GRR:
NRR:
Logo retention / churn:
Top positive drivers:
Top negative drivers:
Pending cancellation exposure:
Data quality exceptions:
Recommendation:
Limitations:
Owner / reviewer / run ID:
~~~

Mẫu này là cấu trúc báo cáo, không phải dữ liệu hay metadata của module.

## 16. Bài tập tự luyện

Sử dụng bộ dữ liệu giả lập trong mục 4. Mọi giá trị là VND và mọi customer/event đều giả lập.

### Bài 1 — Chuẩn hóa MRR

Một khách hàng trả 12.000.000 VND cho 12 tháng recurring service, chưa gồm thuế. Tính MRR. Nếu invoice còn có 2.000.000 VND setup fee một lần, khoản này có được đưa vào MRR không?

### Bài 2 — Phân biệt cancellation request và churn

Customer C005 yêu cầu hủy ngày 12/10 nhưng service vẫn hiệu lực đến hết 31/10. Tại snapshot 20/10 và 31/10, MRR của C005 lần lượt là bao nhiêu? Vì sao?

### Bài 3 — Phân loại movement

Xác định movement type và delta MRR cho C001, C002, C005, C006, C007 và C008. Phân biệt new với reactivation.

### Bài 4 — Tính closing MRR

Từ opening 100 triệu và các movement ở Bài 3, tính closing MRR. Đối soát với snapshot customer-level ở mục 4.3.

### Bài 5 — Tính net new MRR

Tính tổng additions, tổng losses và net new MRR. Nêu vì sao cancellation request E003 không được cộng vào churn.

### Bài 6 — Tính MRR growth

Opening MRR 100 triệu, closing MRR 109 triệu. Tính MRR growth. Vì sao không gọi đây là recognized revenue growth?

### Bài 7 — GRR

Tính GRR từ opening MRR, contraction và churn. Vì sao không cộng new và expansion vào tử số?

### Bài 8 — NRR

Tính NRR. Theo quy ước của bài, new và reactivation có được đưa vào không? Giải thích denominator.

### Bài 9 — Logo retention

Opening cohort có 5 customer trả phí; 4 customer còn MRR tại closing. Tính logo retention và logo churn.

### Bài 10 — Gross event và net bridge

Một customer nâng từ 10 lên 15 triệu rồi hạ từ 15 xuống 12 triệu trong cùng kỳ. Event gross expansion/contraction là bao nhiêu? Endpoint bridge ghi movement nào và delta bao nhiêu?

### Bài 11 — Multi-subscription

Customer có hai subscription: gói A 5 triệu bị hủy, gói B 3 triệu vẫn active. Customer có churn không? MRR customer thay đổi thế nào nếu opening là 8 triệu và closing là 3 triệu?

### Bài 12 — Annual billing

Một hợp đồng annual recurring 24 triệu, recurring discount 10% áp dụng suốt năm. Tính MRR theo định nghĩa net recurring sau discount. Thuế và one-time setup fee xử lý thế nào?

### Bài 13 — Late-arriving event

Một downgrade có effective date 30/10 nhưng được ghi nhận vào 03/11. Báo cáo restated theo effective date và báo cáo “as known on 31/10” có khác nhau không? Nêu cách lưu thời gian.

### Bài 14 — Reconciliation

Bridge tính closing MRR 109 triệu nhưng snapshot closing là 111 triệu. Liệt kê ít nhất năm nguyên nhân cần điều tra và output nên lưu.

### Bài 15 — Churn request funnel

Trong tháng có 100 cancellation requests, 65 cancellation có hiệu lực trong tháng, 20 request được thu hồi và 15 còn pending. Tính tỷ lệ request chuyển thành effective trong nhóm 100 và giải thích vì sao không gọi request count là churn.

### Bài 16 — FX

MRR gốc của một subscription không đổi ở 100 USD, nhưng báo cáo VND tăng vì tỷ giá tăng. Movement này có phải expansion do customer nâng gói không? Nêu hai cách trình bày.

### Bài 17 — Failed payment

Một hóa đơn tháng bị từ chối nhưng customer còn trong grace period và entitlement vẫn hoạt động. Có ghi churn ngay không? Cần metric/flag nào để theo dõi?

### Bài 18 — Đề xuất hành động

Với bridge giả lập: new +12m, reactivation +2m, expansion +8m, contraction −3m, churn −10m, hãy viết hai câu hỏi điều tra ưu tiên và dữ liệu bổ sung cần thu thập. Không được khẳng định nguyên nhân chỉ từ bridge.

## 17. Đáp án và cách tự đối chiếu

<details>
<summary>Mở lời giải sau khi tự làm</summary>

**Bài 1 — Chuẩn hóa MRR.**

\[
12.000.000/12=1.000.000\text{ VND/tháng}.
\]

Setup fee 2.000.000 là one-time nên loại khỏi MRR; có thể nằm trong billings/recognized revenue theo policy riêng.

**Bài 2 — Cancellation request.**

- Snapshot 20/10: C005 còn **10.000.000 VND MRR**, vì request chưa có hiệu lực.
- Snapshot cuối 31/10 sau khi service kết thúc: **0 VND**.

Churn chỉ được ghi theo ngày hiệu lực kết thúc recurring entitlement, không phải ngày request.

**Bài 3 — Movement.**

| Customer | Movement | Delta |
|---|---|---:|
| C001 | Expansion | +8.000.000 |
| C002 | Contraction | −3.000.000 |
| C005 | Churn | −10.000.000 |
| C006 | New | +5.000.000 |
| C007 | New | +7.000.000 |
| C008 | Reactivation | +2.000.000 |

C006/C007 chưa từng có paid MRR; C008 đã từng có paid subscription trước kỳ nên là reactivation.

**Bài 4 — Closing MRR.**

\[
100+8-3-10+5+7+2=109
\quad\text{triệu VND}.
\]

Snapshot cuối kỳ cũng là 109.000.000 VND; reconciliation difference = 0.

**Bài 5 — Net new MRR.**

Additions = \(12+2+8=22\) triệu. Losses = \(3+10=13\) triệu. Net new = \(22-13=9\) triệu. E003 chỉ là yêu cầu hủy; delta MRR = 0, không phải churn. E007 mới là cancellation có hiệu lực.

**Bài 6 — MRR growth.**

\[
(109-100)/100=9\%.
\]

Đây là tăng trưởng recurring run-rate tại hai snapshot. Recognized revenue phụ thuộc thời gian cung cấp dịch vụ và chuẩn mực kế toán, không bằng MRR growth.

**Bài 7 — GRR.**

\[
GRR=(100-3-10)/100=87\%.
\]

GRR đo mức giữ lại MRR của cohort opening sau contraction/churn. New là khách chưa thuộc cohort opening; expansion được cố ý loại để đo gross retention trước upsell.

**Bài 8 — NRR.**

\[
NRR=(100+8-3-10)/100=95\%.
\]

Theo quy ước bài, new và reactivation không được đưa vào vì không thuộc cohort có MRR tại opening. NRR dùng opening MRR làm denominator cố định của cohort.

**Bài 9 — Logo retention.**

\[
Logo\ retention=4/5=80\%,\quad logo\ churn=1/5=20\%.
\]

Đây là customer count, không trọng số theo MRR.

**Bài 10 — Gross vs net.**

- Event gross expansion = \(15-10=+5\) triệu.
- Event gross contraction = \(12-15=-3\) triệu.
- Net endpoint delta = \(12-10=+2\) triệu, phân loại **expansion**.

Không cộng +5 và −3 vào endpoint bridge thêm lần nữa nếu bridge đã ghi +2.

**Bài 11 — Multi-subscription.**

Customer **không churn** vì subscription B vẫn active. Customer MRR giảm từ 8 xuống 3 triệu, nên contraction = −5 triệu. Churn customer chỉ khi tổng customer MRR về 0 theo policy.

**Bài 12 — Annual billing.**

Giá sau recurring discount = \(24m\times(1-10\%)=21,6m\) mỗi năm.

\[
MRR=21.600.000/12=1.800.000\text{ VND}.
\]

Thuế thường được loại khỏi net recurring MRR; setup fee one-time cũng bị loại. Chốt quy tắc theo Finance/Revenue Operations.

**Bài 13 — Late-arriving event.**

Có thể khác. Restated report dùng effective date sẽ đưa downgrade vào tháng 10; “as known on 31/10” chưa thể chứa event được ghi ngày 03/11. Lưu cả effective/valid time và recorded/transaction time, snapshot version và policy restatement.

**Bài 14 — Reconciliation.**

Các nguyên nhân có thể:

1. Event late/backdated bị thiếu.
2. Cancellation request/effective bị phân loại sai.
3. Subscription/add-on không được đưa vào snapshot.
4. Event duplicate hoặc reversal/correction xử lý sai.
5. Join fan-out nhân customer.
6. Discount/billing interval hoặc FX policy khác.
7. Cutoff/timezone không thống nhất.

Output cần lưu: opening/closing totals, movement totals, signed difference, exception customer/event list, source snapshot/watermark, owner và kết quả re-run.

**Bài 15 — Cancellation funnel.**

\[
Effective\ rate=65/100=65\%.
\]

20% request bị thu hồi và 15% còn pending tại thời điểm đo. Request count phản ánh ý định/workflow; chỉ 65 request có effective cancellation trong kỳ theo dữ kiện. Không gọi cả 100 là churn.

**Bài 16 — FX.**

Không. Customer vẫn trả 100 USD và không đổi gói; MRR gốc không đổi. Có thể:

- Báo cáo constant-currency để so commercial movement.
- Tách FX impact thành dòng riêng trong bridge quy đổi VND.

Không gắn FX gain vào expansion do khách hàng.

**Bài 17 — Failed payment.**

Không ghi churn ngay nếu grace period và entitlement còn hiệu lực theo policy. Theo dõi delinquent MRR, failed payment rate, dunning status, recovery rate và service termination effective date. Phải ghi rõ cách MRR được xử lý trong grace period.

**Bài 18 — Điều tra.**

Ví dụ:

1. Churn 10 triệu tập trung ở customer/plan nào? Thu thập cancellation reason, tenure, renewal date, support tickets, usage và lịch sử giá.
2. Contraction 3 triệu do giảm seat, đổi plan hay hết discount? Thu thập item/seat history, quote/discount, usage trend và account owner notes.

Bridge chỉ mô tả đóng góp số học; dữ liệu bổ sung cần thiết để kiểm tra nguyên nhân.

</details>

## 18. Checklist nghiệm thu phân tích MRR

### A. Metric contract

- [ ] MRR được định nghĩa là recurring run-rate chuẩn hóa theo tháng.
- [ ] Annual/quarterly billing có conversion rule.
- [ ] Recurring discount, seat, add-on và usage commitment được quy định.
- [ ] One-time fee, refund, tax và recognized revenue được xử lý riêng.
- [ ] Currency/FX policy và rounding rule được ghi.
- [ ] New, reactivation, expansion, contraction và churn có định nghĩa.
- [ ] GRR/NRR/logo retention dùng denominator và cohort rõ.

### B. Temporal correctness

- [ ] Opening/closing cutoff và timezone được xác định.
- [ ] Effective time tách khỏi recorded/request time.
- [ ] Cancellation chỉ churn tại effective/service end date.
- [ ] Late-arriving/backdated event có policy restatement.
- [ ] Snapshot có version/source watermark.
- [ ] Event correction/reversal có audit trail.

### C. Data quality

- [ ] Event ID unique, customer/subscription key mapping hợp lệ.
- [ ] Before/after/delta MRR reconcile.
- [ ] Event sequence không bị gap hoặc duplicate chưa xử lý.
- [ ] Customer MRR aggregate đúng khi có nhiều subscription.
- [ ] Pending cancellation không bị tính thành churn.
- [ ] Lifecycle history đủ phân biệt new/reactivation.
- [ ] Không có join fan-out giữa item/invoice/event.
- [ ] Opening + signed movements = closing trong tolerance đã duyệt.

### D. Analysis và communication

- [ ] MRR bridge trình bày từng movement và net change.
- [ ] GRR/NRR/logo metrics có definition.
- [ ] Gross event activity tách khỏi endpoint bridge.
- [ ] Driver analysis có amount, customer count và denominator.
- [ ] Kết luận phân biệt mô tả và causal explanation.
- [ ] Recommendation gắn với evidence, owner và next step.
- [ ] Limitations, unknowns và unresolved difference được nêu.

### E. Reproducibility và governance

- [ ] SQL/Python/R code và config được version hóa.
- [ ] Snapshot, cutoff, metric version và run ID được lưu.
- [ ] Customer identifier được bảo vệ theo quyền truy cập.
- [ ] Có reviewer/owner cho metric và reconciliation.
- [ ] Có runbook cho late event, correction và rerun.
- [ ] **STEP 4 chỉ hoàn thành phần viết Knowledge; chưa thực hiện Content QA STEP 6.**

## Ghi nhớ

MRR bridge giải thích tăng trưởng subscription bằng cách tách **new, reactivation, expansion, contraction và churn**; mỗi movement phải có metric definition, grain và ngày hiệu lực rõ ràng. Trong bộ dữ liệu giả lập tháng 10/2026, opening MRR là **100 triệu VND**, additions 22 triệu, losses 13 triệu và closing MRR **109 triệu VND**; net increase là **9 triệu**. GRR đạt **87%**, NRR **95%** và logo retention của opening cohort **80%** theo quy ước bài. Yêu cầu hủy ngày 12/10 không tự tạo churn; MRR chỉ giảm khi cancellation có hiệu lực ngày 31/10. Đối soát bridge với snapshot phải bằng 0 hoặc mọi difference phải có exception và owner giải thích. Trong **DATA_ANALYTICS**, một báo cáo tốt không chỉ nói MRR tăng/giảm bao nhiêu; nó chỉ ra movement nào tạo ra thay đổi, nguồn và thời gian nào xác nhận, chỉ số giữ chân đang phản ánh cohort nào, và hành động tiếp theo cần bằng chứng gì.
