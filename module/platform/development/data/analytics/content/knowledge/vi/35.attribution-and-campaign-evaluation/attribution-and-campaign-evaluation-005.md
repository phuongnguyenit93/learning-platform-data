# Giải thích chênh lệch giữa báo cáo quảng cáo, dữ liệu web và CRM

Một chiến dịch báo cáo **320 chuyển đổi** trên nền tảng quảng cáo. Kho dữ liệu web chỉ thấy **260 lượt mua**, còn CRM có **225 đơn đã xác nhận**. Phải chăng 95 đơn đã “biến mất” vì website hỏng, nhân viên bán hàng xử lý chậm hoặc quảng cáo tự khai khống? **Chưa thể kết luận.** Ba con số có thể khác nhau vì **đơn vị đếm, mô hình quy gán, cửa sổ thời gian, cơ chế đo lường, khả năng ghép định danh, tình trạng thanh toán và thời điểm dữ liệu được cập nhật** khác nhau. Cộng thêm một vấn đề quan trọng: **một conversion credit của ad platform không nhất thiết tương ứng với một đơn hàng có mã định danh**, còn một cơ hội bán hàng trong CRM chưa chắc là doanh thu thực nhận.

Trong chương **Quy gán và đánh giá chiến dịch** thuộc module **DATA_ANALYTICS**, bài này hướng dẫn quy trình phân tích: **định nghĩa câu hỏi kinh doanh → khóa grain và thời gian → lập data contract cho từng nguồn → chuẩn hóa và ghép trên định danh hợp lệ → đối soát chênh lệch bằng các bucket có ý nghĩa → kiểm tra doanh thu và trạng thái → đánh giá nguyên nhân có thể kiểm chứng → đề xuất hành động**. Phương pháp dùng tư duy thống kê và kỹ thuật dữ liệu có thể triển khai bằng Python/pandas hoặc SQL, đồng thời tách **attributed conversion** khỏi **incremental effect**.

Ví dụ chính là một chiến dịch trả phí **giả định trong tháng 10/2026**. Nền tảng quảng cáo có **320 conversion credits**, dữ liệu web có **260 `order_id` phát sự kiện purchase**, CRM có **225 `order_id` đã được xác nhận trả phí tại snapshot**. Bài dựng chi tiết tập giao nhau, nguyên nhân các bucket không khớp và một cầu nối giá trị tiền giả định. **Tất cả số liệu chỉ phục vụ học tập, không phải báo cáo thật của Rental App hay một chiến dịch đang chạy.** Không coi mỗi chênh lệch là lỗi hoặc doanh thu bị mất nếu chưa chứng minh.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt ba hệ thống: **ad platform**, **web analytics** và **CRM/billing**, cùng ý nghĩa chuyển đổi của từng nguồn.
2. Xác định đúng **grain**: conversion credit, event, session, user, order, opportunity hay confirmed order.
3. Chốt **định nghĩa conversion, attribution, ngày phân tích, lookback, timezone, currency, snapshot và maturity** trước khi so số.
4. Dựng bảng đối soát count theo **tập hợp `order_id`**, có các hàng trùng, modeled, platform-only, web-only và CRM-only.
5. Giải thích các chênh lệch do **view-through, attribution model, modeled conversions, missing ad IDs, consent, cookie, cross-device, offline, payment state và sync lag**.
6. Phân biệt **sự kiện web purchase** với **đơn đã thanh toán thành công và không bị hủy** trong CRM.
7. Tính được cả tỷ lệ **match theo nguồn A** và **match theo nguồn B** mà không hoán đổi mẫu số.
8. Đối soát **giá trị gross, doanh thu được xác nhận và doanh thu sau hoàn tiền**, không trộn với ngân sách khi attribution chưa tương thích.
9. Viết các kiểm tra QA cho **khóa định danh, trùng event, event time, late arrival, order status và dữ liệu không nhận diện được**.
10. Dùng **Python/pandas** tạo bảng giả định, tách các tập, ghép có kiểm tra và kiểm chứng đẳng thức tập hợp.
11. Dùng **SQL** để so các nguồn sau khi đưa về đúng grain, chống nhân dòng khi JOIN.
12. Viết báo cáo nguyên nhân với **mức độ bằng chứng**, owner, ngưỡng điều tra và cách theo dõi sau sửa.
13. Nhận biết rằng **attribution không tự chứng minh quảng cáo đã tạo ra đơn**, và xác định khi nào cần holdout/incrementality test.
14. Bảo vệ **quyền riêng tư, consent và giới hạn nhận dạng**, không cố ghép người dùng bằng dữ liệu nhạy cảm.

## 2. Một từ “conversion” có thể chỉ nhiều đối tượng

| Nguồn | Metric thường thấy | Grain thực tế có thể là | Điều chưa được đảm bảo |
| --- | --- | --- | --- |
| **Nền tảng quảng cáo** | `conversions`, `conversion_value`, attributed purchases | **Conversion credit**, một phần có thể modeled hoặc được quy cho impression/click | Không bảo đảm một credit = một `order_id` hợp lệ, cũng không bảo đảm chỉ một nền tảng nhận credit. |
| **Web analytics** | `purchase` event, `transactions`, purchase revenue | Event hoặc **`transaction_id`/`order_id`** sau dedup | Event có thể phát trước thanh toán, bị lặp, thiếu consent hoặc thiếu ở web/app/offline. |
| **CRM** | `deals_won`, `orders`, `closed_revenue` | **Opportunity**, customer hoặc paid order tùy data contract | `closed_won` có thể chưa tạo đơn, chưa thu tiền hoặc chưa trừ hoàn tiền. |
| **Billing/payment** | Paid transactions, refunds, chargebacks | Payment attempt, capture, refund hoặc ledger entry | Một order có nhiều lần thanh toán, hoàn một phần và phí khác doanh thu. |
| **Financial ledger** | Recognized net revenue | Accounting entry/period | Có thể ghi nhận theo kỳ khác ngày click, ngày đặt đơn hoặc ngày CRM đóng deal. |

Ví dụ: một khách click quảng cáo, mở website, đặt một đơn, payment gateway thử thanh toán hai lần, CRM tạo một opportunity và hai nền tảng quảng cáo đều có thể nhận conversion credit. Không thể lấy tất cả những con số này làm **số khách mua hàng** nếu chưa xác định grain.

**Quy tắc:** trước khi nói “Ads nhiều hơn Web 60”, phải xác định **60 là chênh gì với gì**. Nếu một bên là credit modeled và bên kia là order ID thật, đây **không phải** phương trình stock-flow đơn giản.

## 3. Ba câu hỏi cần tách trước khi điều tra

### 3.1. Câu hỏi về đo lường

“Vì sao nền tảng quảng cáo thấy 320 credited conversions trong khi web có 260 order IDs?” Đây là câu hỏi về **định nghĩa, dữ liệu có thể ghép, tracking, date basis và attribution**.

### 3.2. Câu hỏi về vận hành

“Trong 260 web purchase order IDs, vì sao chỉ một phần được CRM xác nhận đã trả phí tại cùng snapshot?” Đây là câu hỏi về **giao dịch thật, payment status, CRM synchronization, test orders và đơn hàng từ kênh khác**.

### 3.3. Câu hỏi về tác động kinh doanh

“Quảng cáo có tạo thêm đơn và đóng góp ròng so với không chạy quảng cáo?” Đây là câu hỏi **nhân quả**, cần counterfactual. Việc đưa ba dashboard về cùng một con số **không tự trả lời câu hỏi này**.

Nếu mục tiêu là chẩn đoán lỗi tracking, hãy ưu tiên **tính toàn vẹn đo lường**. Nếu mục tiêu là quyết định tăng ngân sách, cần thêm **margin, chi phí, cancel/refund và incrementality**.

## 4. Khóa data contract của ví dụ chính

Tất cả dữ liệu bên dưới đều là **fixture giả định**.

| Thuộc tính | Quy ước |
| --- | --- |
| Kỳ hiển thị | **[01/10/2026 00:00 UTC, 01/11/2026 00:00 UTC)**, ký hiệu tháng 10/2026. |
| Kênh quảng cáo | Một nhóm chiến dịch paid giả định, tổng media spend **200 triệu VND**. |
| Ads date basis | Nền tảng phân bổ conversion theo **ngày click/impression đủ điều kiện** trong tháng 10, với attribution window riêng. |
| Web date basis | Kho web tính **`purchase_event_at` trong tháng 10 UTC**. |
| CRM date basis | Đơn có `order_placed_at` trong tháng 10 và trạng thái **`confirmed_paid` tại snapshot 15/11/2026 00:00 UTC**. |
| Snapshot dữ liệu | **`2026-11-15T00:00:00Z`**, chỉ dùng thông tin đã nạp **trước cutoff**; chưa mặc định tất cả nguồn đều final. |
| Mã đối chiếu | `order_id` đã chuẩn hóa, có thể ghép theo hợp đồng hệ thống. Không cố ép modeled conversion có `order_id` giả. |
| Định nghĩa CRM trong fixture | **Đơn đã xác nhận thanh toán**; không dùng deal `closed_won` làm thay thế. |
| Giá trị giả định | Mỗi **order ID hợp lệ trong phép minh họa giá trị ban đầu 2 triệu VND**; `modeled conversion credit` cũng được platform gán **2 triệu VND** theo mô hình, không phải đơn có ID. |
| Hoàn một phần | **25 CRM orders**, mỗi đơn hoàn **400.000 VND**, tổng giảm **10 triệu VND**; các order vẫn thuộc **225 confirmed orders**. |
| Tracking | Có các case thiếu web/ad identifier, offline/cross-device và nguồn có độ trễ; không suy người không thấy event là không mua. |

### 4.1. Có một điểm không thể “chuẩn hóa cho bằng nhau”

Ads date basis là **ngày tương tác quảng cáo**, Web là **ngày phát sự kiện mua**, CRM là **ngày đặt đơn kèm trạng thái chốt**. Đây **cố ý không phải cùng một date basis** để người học thấy vấn đề. Bảng cầu nối dùng `order_id` và các bucket nguyên nhân để hiểu chênh; báo cáo KPI dùng cho quyết định phải **chạy lại với cùng định nghĩa kỳ và attribution** khi có thể.

## 5. Quy trình đối soát tổng quan

~~~text
Bước 1 — Khóa kỳ / mốc as-of / currency / attribution
     │
     ▼
Ads report: conversion credits, modeled, click/view attribution
     │  kiểm tra duplicate và phần có thể link tới order ID
     ▼
Ads observed unique order IDs ───┐
                                 ├── FULL OUTER JOIN trên order_id
Web purchase unique order IDs ───┘       │
                                       ▼
                           Matched / Ads-only / Web-only
                                       │
                                       ▼
CRM confirmed paid order IDs ──── JOIN theo order ID
                                       │
                                       ▼
                       Web∩CRM / Web-only / CRM-only
                                       │
                                       ▼
                 Status, late sync, partial refund, margin
                                       │
                                       ▼
          Báo nguyên nhân + mức tin cậy + owner + thử lại
~~~

Không lấy **giá trị tổng** ở ba dashboard rồi tự suy nguyên nhân theo phần trăm chênh. Cần xem **những đơn nào nằm trong giao điểm, những đơn nào chỉ xuất hiện ở một nguồn và vì sao**.

## 6. Bảng số tổng hợp: ba nguồn, ba cách đếm

Trong tình huống giả định:

| Nguồn tại snapshot | Số lượng hiển thị | Giá trị ban đầu theo nguồn | Ý nghĩa |
| --- | ---: | ---: | --- |
| **Ads platform report** | **320 conversion credits** | **640 triệu VND** | Credit quy thuộc, gồm duplicates và modeled theo giả định. |
| **Ads observable, deduped** | **280 order IDs** | **560 triệu VND** | Tập có `order_id` quan sát, không bao gồm modeled và credit lặp. |
| **Web analytics** | **260 order IDs** | **520 triệu VND** | Web `purchase` events sau dedup theo `order_id`. |
| **CRM confirmed** | **225 orders** | **450 triệu VND gross** | Có `confirmed_paid` tại cutoff; 15 đơn không có web event. |
| **CRM net sau hoàn một phần** | **225 orders** | **440 triệu VND net** | Trừ **10 triệu** hoàn một phần, **không trừ 25 order khỏi count**. |

Nếu nhân viên đọc **320 → 260 → 225** như một phễu khách:

> “Có 60 khách rơi ở website và 35 khách rơi ở CRM.”

đó là **sai grain và sai cách ghép**. Ads 320 không phải 320 khách duy nhất, 260 là order IDs có event, và CRM còn có **đơn chỉ được ghi nhận ngoài luồng web**. Ta sẽ chứng minh bằng bảng giao điểm và các bước chuyển đã có mẫu số rõ ràng.

## 7. Từ 320 conversion credits tới 280 order IDs có thể quan sát

Trong báo cáo quảng cáo:

- **320 conversion credits** (640 triệu credit value theo fixture).
- **30 credit lặp cho cùng 30 `order_id`** đã ghi một lần: số event credit giảm 30 khi chuyển về unique order.
- **10 modeled credits** không có `order_id` để đối chiếu từng đơn: tách riêng 10 khi lập tập **observable order IDs**.
- Còn **280 `order_id` quan sát duy nhất**.

\[
\boxed{320-30-10=280}.
\]

Theo giá trị giả định 2 triệu/credit:

\[
\boxed{640-60-20=560\text{ triệu VND}}.
\]

### 7.1. Không gọi modeled conversion là “đơn giả”

Một nền tảng có thể ước lượng conversion khi thiếu tín hiệu do privacy/consent, dựa trên mô hình thống kê. **Modeled credits có thể là phần ước lượng hợp lệ theo định nghĩa platform**; ta **tách khỏi phép JOIN từng order** vì không có định danh tương ứng, chứ không mặc định cho rằng 10 credits đó đều sai.

Nếu dùng báo cáo hiệu suất theo định nghĩa của platform, modeled phần nào có thể được giữ theo chính sách. Nếu muốn xác thực **đơn thực đã trả phí**, không được chế tạo `order_id` để ép mỗi modeled credit khớp với CRM.

### 7.2. Duplicates cũng cần xác định loại

Một `order_id` có thể phát **purchase event hai lần** do retry, reload trang “thank you” hoặc server-side + client-side cùng gửi mà thiếu dedup. Nhưng một order có **nhiều conversion actions hợp lệ** theo định nghĩa quảng cáo (ví dụ signup và purchase) thì không thể chỉ `drop_duplicates(order_id)` nếu đang báo tổng tất cả loại conversions. **Trong fixture này, 30 credits là lặp của cùng hành động mua hàng**, do đó loại khỏi đếm order-grain.

## 8. Ghép Ads observable với Web: giao điểm 230

Hai tập đã chuẩn hóa:

- \(P\): **280 `order_id` quan sát** từ ads.
- \(W\): **260 `order_id` duy nhất** có web purchase event.
- \(|P\cap W|=\boxed{230}\).

| Trạng thái so giữa P và W | Số `order_id` |
| --- | ---: |
| **P ∩ W** — có cả Ads observable lẫn Web | **230** |
| **P \ W** — có Ads nhưng không có Web kỳ đang xem | **50** |
| **W \ P** — có Web nhưng không có Ads observable | **30** |
| **P** | **280** |
| **W** | **260** |

\[
280-50+30=\boxed{260}.
\]

Đây là phép đối soát **tập hợp có bù phần riêng mỗi bên**, không phải “mất 20 đơn” vì 280−260=20.

### 8.1. Tỷ lệ match theo hai mẫu số

\[
P(\text{có Web}\mid\text{P})
=230/280
\approx\boxed{82{,}14\%}.
\]

\[
P(\text{có P}\mid\text{Web})
=230/260
\approx\boxed{88{,}46\%}.
\]

**82,14% và 88,46% đều đúng** vì chúng trả lời **hai câu hỏi khác nhau**. Không ghi một số “tracking match rate 85%” mà bỏ mẫu số.

## 9. Phân loại 50 Ads-only (P \ W)

Trong fixture, 50 ID nằm trong Ads observable nhưng không nằm trong Web tháng 10 được chia **không chồng lấn**:

| Bucket P-only | Order IDs | Diễn giải cần xác minh |
| --- | ---: | --- |
| **View-through / không có web event phù hợp** | **20** | Platform cho credit impression; web không có event gắn đơn trong phạm vi hiện tại. |
| **Khác date basis / conversion nằm ngoài kỳ Web** | **15** | Platform quy vào click tháng 10, purchase event nằm kỳ khác. |
| **Thiếu web tracking** | **10** | Có dấu hiệu đơn ở hệ thống khác nhưng web client event không được ghi nhận; cần đối soát nguồn server. |
| **Bản ghi sai/test/chưa đủ điều kiện** | **5** | Vấn đề chất lượng platform import hoặc cấu hình; cần kiểm tra trước kết luận. |
| **Tổng** | **50** | 20 + 15 + 10 + 5 = **50**. |

**Đừng tự cộng 20 view-through vào số “gian lận”**. Một lượt mua sau khi thấy quảng cáo có thể là sự kiện thật nhưng web không có định danh chung, hoặc mô hình attribution khác nhau. **Không** gọi 15 khác date basis là thất thoát nếu chỉ đổi cách phân kỳ là chúng xuất hiện.

### 9.1. “Thiếu web tracking” không đồng nghĩa “mất đơn”

Một khách có thể chặn cookie hoặc không cho phép analytics nhưng vẫn thanh toán thành công. Vì vậy, dùng **web event** làm chuẩn duy nhất của doanh thu sẽ đánh giá thấp đơn thực, đặc biệt ở thiết bị/kênh có mức consent khác nhau.

## 10. Phân loại 30 Web-only (W \ P)

| Bucket W-only | Order IDs | Diễn giải |
| --- | ---: | --- |
| **Web quy là organic/direct theo rule hiện tại** | **12** | Có đơn Web nhưng không đủ eligible paid touch trong cửa sổ quảng cáo. |
| **Thiếu ad identifier / hạn chế consent** | **8** | Web thấy purchase nhưng không nối được click/campaign ID để có order-level platform match. |
| **Import/upload sang platform đến muộn** | **10** | Web đã thấy đơn; conversion upload chưa có ở platform tại cutoff, có thể xuất hiện ở snapshot sau. |
| **Tổng** | **30** | 12 + 8 + 10 = **30**. |

Một đơn **Web-only không tự là “organic chắc chắn”**. Thiếu ad click ID vì consent có thể khiến web gán `direct` trong khi một kênh paid đã góp phần; ngược lại, khách thật sự truy cập trực tiếp cũng có thể bị ad platform nhận credit qua view-through. Muốn kết luận phải có mô hình attribution, thời gian tương tác và quyền sử dụng định danh hợp lệ.

### 10.1. Tách “không có eligible touch” khỏi “không thể join”

- **Attribution-ineligible:** có log đủ và biết không có touch đủ điều kiện theo chính sách.
- **Join-unobserved:** thiếu ad ID/cross-device hoặc data gap; **không đủ bằng chứng** để gắn organic.

Hai trường hợp có thể đều xuất hiện là `unattributed` trong dashboard, nhưng yêu cầu sửa khác nhau: một bên là **định nghĩa**, một bên là **khả năng đo lường**.

## 11. Ghép Web với CRM: 210 đơn chung

Đặt:

- \(W\): 260 Web purchase `order_id` duy nhất.
- \(C\): 225 CRM `order_id` có trạng thái `confirmed_paid` tại cutoff.
- \(|W\cap C|=\boxed{210}\).

| Trạng thái | Số đơn |
| --- | ---: |
| **W ∩ C** — có Web và CRM confirmed | **210** |
| **W \ C** — Web purchase event nhưng không thấy CRM confirmed | **50** |
| **C \ W** — CRM confirmed không có Web event trong tập | **15** |
| **Web** | **260** |
| **CRM confirmed** | **225** |

\[
260-50+15=\boxed{225}.
\]

Đây cũng không phải phễu “260 thanh toán rồi thất bại 35”. Một số Web-only chưa hoàn tất thanh toán, một số bị hủy, một số chưa sync và CRM có thêm đơn từ kênh khác.

### 11.1. Hai tỷ lệ match theo mẫu số

\[
\frac{210}{260}\approx\boxed{80{,}77\%}
\quad\text{Web orders tìm thấy CRM confirmed},
\]

\[
\frac{210}{225}\approx\boxed{93{,}33\%}
\quad\text{CRM confirmed orders có web event}.
\]

Nếu nêu “CRM chỉ match 80,77%” trong khi mục tiêu là “bao nhiêu đơn CRM có web event”, báo cáo đã dùng **sai mẫu số**.

## 12. Tại sao 50 Web-only không có CRM confirmed?

| Bucket W \ C tại snapshot | Số đơn | Hành động điều tra |
| --- | ---: | --- |
| **Đơn hủy** | **20** | Kiểm tra order status, event fired sớm, thời điểm cancel, hoàn tiền. |
| **Thanh toán chưa hoàn tất** | **10** | Xem payment state/capture; không gọi đã bán thành công. |
| **Order test/không hợp lệ** | **8** | Kiểm tra filter production và cờ test, loại từ metric hợp lệ nếu policy yêu cầu. |
| **Chưa ghép được do CRM sync/ID delay** | **12** | Quarantine/triage và theo dõi các đợt sync sau; không tự coi là hủy. |
| **Tổng** | **50** | 20 + 10 + 8 + 12 = **50**. |

**Quan trọng:** 12 đơn chưa sync là **trạng thái chưa xác định tại cutoff**. Không được biến thành 12 đơn “không thanh toán” rồi suy tỷ lệ drop-off. Nếu có nguồn payment gateway đáng tin, có thể xác định thực trạng ở đó trước khi chờ CRM.

### 12.1. Purchase event có thể phát quá sớm

Website có thể gắn `purchase` vào lúc khách nhấn “Place order” hoặc đến trang redirect, trước khi cổng thanh toán xác nhận. Khi đó Web có nhiều purchase events hơn CRM confirmed **là điều có thể dự đoán**, nhưng metric Web phải đặt tên chính xác là `order_submitted` hay `purchase_attempt`, hoặc chỉ phát `purchase` sau xác nhận theo data contract.

Một **mismatch do instrumentation** khác với **khách cố gắng mua nhưng thanh toán thất bại**. Cách sửa cũng khác: một bên sửa event semantics, bên kia cải thiện luồng thanh toán.

## 13. Tại sao có 15 đơn CRM-only?

Trong ví dụ:

- **9 đơn** do bán hàng hỗ trợ/nhập tay, không có web purchase event.
- **6 đơn** hoàn tất qua thiết bị, ứng dụng hoặc luồng ngoại tuyến chưa được web analytics đo.

Tổng:

\[
9+6=\boxed{15}.
\]

CRM-only **không đồng nghĩa giao dịch gian lận** và **không mặc định đến từ quảng cáo trả phí**. Để ghi nhận paid attribution, phải có **chuỗi tương tác đủ điều kiện** và quy tắc nối user/account/order hợp lệ trước khi giao credit.

Nếu CRM có `opportunity` thay vì confirmed orders, cần một cầu nối **deal → order → payment** và kiểm soát **một deal nhiều orders / một order nhiều payment attempts**. Không đưa `closed_won` vào tử số paid revenue chỉ vì nó được sales chuyển trạng thái “thành công”.

## 14. Đối soát tổng đếm: không phải một phễu nối tiếp

Tất cả bucket trong fixture được xác định **không chồng lấn trong từng bước**:

\[
\underbrace{320}_{\text{platform credits}}
-\underbrace{30}_{\text{repeat credits}}
-\underbrace{10}_{\text{modeled không có ID}}
=\boxed{280\text{ observed P IDs}}.
\]

\[
\underbrace{280}_{P}
-\underbrace{50}_{P\setminus W}
+\underbrace{30}_{W\setminus P}
=\boxed{260\text{ Web IDs}}.
\]

\[
\underbrace{260}_{W}
-\underbrace{50}_{W\setminus C}
+\underbrace{15}_{C\setminus W}
=\boxed{225\text{ CRM IDs}}.
\]

Viết thành một cầu nối số học:

\[
\boxed{320-30-10-50+30-50+15=225}.
\]

**Cảnh báo diễn giải:** phép tính này là **thay đổi định nghĩa/tập dữ liệu qua các phép đối soát**, **không phải** 95 khách đã thất thoát trong một funnel. Phần Web-only được **cộng vào** khi đổi tập đích, CRM-only cũng được **cộng vào**. Modeled credits không có order ID nhưng có thể chứa thông tin ước lượng hữu ích ở cấp aggregate.

### 14.1. Một bất biến tập hợp

Với hai tập ID bất kỳ \(A,B\):

\[
|B|=|A|-|A\setminus B|+|B\setminus A|.
\]

Đây là **đẳng thức tập hợp**, không cần giả định A là giai đoạn trước B hay mọi phần của A đều phải xuất hiện trong B. Từ nguyên tắc này, một bảng mismatch phải hiển thị **hai chiều**; chỉ có cột “mất khỏi nguồn sau” là không đủ.

## 15. Ba tập cùng lúc: vì sao cộng giao điểm dễ trùng?

Một bản phân rã ba nguồn hoàn toàn nhất quán với số chính:

| Có ở nguồn nào tại cutoff? | Order IDs |
| --- | ---: |
| **P ∩ W ∩ C** | **190** |
| **P ∩ W, không C** | **40** |
| **W ∩ C, không P** | **20** |
| **P-only trong cả ba** | **50** |
| **W-only trong cả ba** | **10** |
| **C-only trong cả ba** | **15** |
| **P ∩ C, không W** | **0** trong fixture |
| **Tổng hợp ba nguồn** | **325 unique IDs** |

Đối soát:

\[
\begin{aligned}
|P|&=190+40+50=\boxed{280},\\
|W|&=190+40+20+10=\boxed{260},\\
|C|&=190+20+15=\boxed{225}.
\end{aligned}
\]

Như vậy **giao P∩W là 230** (190+40), **W∩C là 210** (190+20), và **P∩C là 190**.

**Không cộng 230 P∩W với 210 W∩C** rồi tuyên bố có 440 đơn đã match: **190 đơn có trong cả ba bị đếm hai lần**. Tổng unique IDs trong hợp ba nguồn là **325**, nhưng đó **không phải số confirmed orders**.

Trong sản phẩm thật, **P∩C nhưng không W** có thể lớn hơn 0 (ví dụ web tracking bị chặn nhưng order được CRM ghi nhận). Dòng 0 ở đây chỉ là lựa chọn **dữ liệu giả định**, không phải một quy luật.

## 16. Đối soát giá trị tiền: gross credit khác net revenue

Để phép tính minh họa minh bạch, **mọi credit/order có giá trị gốc giả định 2 triệu VND**. Ngoài ra, 25 đơn CRM được hoàn **400.000 VND mỗi đơn**, nhưng vẫn là **confirmed orders**:

\[
25\times400.000=\boxed{10.000.000\text{ VND hoàn một phần}}.
\]

| Bước đổi tập / chính sách | Count | Giá trị, triệu VND | Ghi chú |
| --- | ---: | ---: | --- |
| Ads conversion credits | **320** | **640** | Chưa phải gross doanh thu đơn duy nhất. |
| Trừ 30 credit lặp | **290** | **580** | Loại trùng **credit** cùng hành động mua. |
| Tách 10 modeled không có order ID | **280** | **560** | Chỉ giữ tập observable P để join, không kết luận modeled sai. |
| Trừ 50 P-only | **230** | **460** | Đổi về giao P∩W. |
| Cộng 30 W-only | **260** | **520** | Đến tập W. |
| Trừ 50 W không có CRM confirmed | **210** | **420** | Đến giao W∩C. |
| Cộng 15 CRM-only | **225** | **450** | Đến tập CRM confirmed **gross**. |
| Trừ hoàn một phần trên 25 CRM orders | **225** | **440** | **Giá trị đổi, count không đổi**. |

Ở đây chỉ các khoản **hoàn tiền được xác nhận** là điều chỉnh doanh thu thật theo giả định; các bước trừ/cộng P-only, W-only, modeled là **phép đổi quần thể đo lường**. Không đưa chúng vào kế toán như chi phí hoặc doanh thu “mất đi”.

### 16.1. Bốn số revenue không có cùng ý nghĩa

\[
\begin{aligned}
\mathrm{PlatformCreditValue}&=\boxed{640\text{ triệu}},\\
\mathrm{WebPurchaseEventValue}&=\boxed{520\text{ triệu}},\\
\mathrm{CRMGrossConfirmed}&=\boxed{450\text{ triệu}},\\
\mathrm{CRMNetAfterRefund}&=\boxed{440\text{ triệu}}.
\end{aligned}
\]

Với **spend quảng cáo 200 triệu VND**, nếu ai đó chia từng số cho cùng spend thì ra **3,20x; 2,60x; 2,25x; 2,20x**. **Không được trình bày cả bốn như “cùng một ROAS”**: Platform là conversion credit, Web còn organic/direct và test events, CRM có **15 đơn không thuộc Web**, trong đó có thể không phải paid-attributed, và có trạng thái sync chưa trưởng thành.

Muốn ROAS trả phí trên doanh thu thực, cần khóa **credit policy** cho mỗi `order_id`, đối soát hoàn/hủy và chi phí, rồi tạo **một doanh thu thuần quy thuộc paid với cùng cửa sổ**. Nếu thiếu join ID, có thể báo **vùng không chắc chắn** thay vì tự phân 100% doanh thu cho paid.

## 17. Thời gian và attribution window gây mismatch như thế nào?

Giả sử:

- Người dùng click quảng cáo lúc **31/10/2026 23:00 UTC**.
- Đặt đơn thành công lúc **01/11/2026 01:00 UTC**.
- Ad platform quy conversion về **ngày click** trong kỳ tháng 10.
- Web báo event theo **ngày purchase** thuộc tháng 11.
- CRM xác nhận thanh toán vào **02/11** và ghi nhận đơn có `order_placed_at` tháng 11.

Nếu chỉ so các tổng tháng 10, conversion của cùng một giao dịch có thể nằm **Ads tháng 10** nhưng **Web/CRM tháng 11**. Đây là khác biệt do **date basis**, không chứng minh tracking mất đơn.

### 17.1. Bốn khoảng thời gian cần ghi

1. **Impression/click time:** để xét tương tác quảng cáo.
2. **Conversion event time:** lúc khách làm hành động nghiệp vụ.
3. **Attribution lookback window:** ví dụ 7 ngày sau click, 1 ngày sau view; phải theo cấu hình thực tế, không mặc định.
4. **Data ingestion/as-of cutoff:** khi platform/web/CRM đã nhận bản ghi.

Quy ước chuẩn để so đơn cùng kỳ nên dùng khoảng nửa mở:

\[
[2026\text{-}10\text{-}01T00{:}00Z,\ 2026\text{-}11\text{-}01T00{:}00Z).
\]

Không so ngày trên ad account timezone địa phương với UTC web nếu chưa quy đổi đúng, đặc biệt tại biên 00:00.

### 17.2. Ví dụ khác về window

Nếu nền tảng chỉ quy click **7 ngày**, còn kho dữ liệu web dùng **30 ngày**, cùng một khách mua ở ngày thứ 14 có thể được web quy về paid nhưng platform không credit. Ngược lại, ad platform có thể credit view-through mà web chỉ dùng last non-direct click.

Đó là **khác biệt mô hình quy gán**, không nhất thiết có nguồn sai. Khi giao KPI giữa các bộ phận, hãy chọn **một metric chính** và giữ các metrics khác như **bảng đối chiếu cách đo**.

## 18. User/session/cookie khác CRM customer và order

Một khách có thể:

- Truy cập lần đầu không đăng nhập trên mobile.
- Click quảng cáo ở trình duyệt A rồi mua trên laptop B.
- Đổi thiết bị, xóa cookie hoặc từ chối consent.
- Tạo nhiều tài khoản, hoặc nhiều nhân viên cùng dùng một account.
- Có một CRM opportunity liên quan nhiều đơn/hóa đơn.
- Trả một đơn bằng hai payment captures hoặc retry.

### 18.1. Identity graph không tự đầy đủ

Một số quan hệ có thể ghép đáng tin:

| Định danh | Grain | Lưu ý |
| --- | --- | --- |
| `order_id` | Đơn | Tốt cho bridge giao dịch khi tất cả hệ thống chia sẻ và định dạng thống nhất. |
| `transaction_id` web | Event/order tùy tracking | Nếu bị random mỗi lần retry, không phải order ID ổn định. |
| `click_id` / `gclid`-like | Tương tác quảng cáo | Có thể thiếu do consent/redirect, không phải customer ID. |
| `anonymous_id` | Trình duyệt/thiết bị | Không bao trùm mọi thiết bị, có thể reset. |
| `user_id` | User sản phẩm | Một account có nhiều user; không tự suy một user = một khách mua. |
| `account_id` | Tổ chức/tài khoản | Thường dùng khi khách hàng là doanh nghiệp. |
| `crm_contact_id` | Contact | Không đồng nghĩa với `order_id` hoặc opportunity. |
| `opportunity_id` | Cơ hội bán hàng | Có thể liên quan nhiều đơn; chưa đủ để xác nhận thanh toán. |

**Không** ép mọi event phải match bằng email, số điện thoại hoặc fingerprint nhằm tăng “match rate” bằng mọi giá. Phải tuân thủ consent, giới hạn mục đích, quyền riêng tư, chính sách nền tảng và an toàn dữ liệu.

## 19. Consent và browser restrictions: một mẫu thiếu có hệ thống

Thiếu event không nhất thiết ngẫu nhiên. Người dùng ở một trình duyệt, khu vực, phiên bản ứng dụng hoặc chế độ consent có thể bị thiếu tracking nhiều hơn nhóm khác. Nếu những nhóm đó có tỷ lệ mua hoặc giá trị đơn khác, chênh lệch có thể **thiên lệch**.

Nên phân tích **theo các thuộc tính được phép sử dụng**:

- `device_type`, `browser_family`, app/web, nhưng không công bố ô quá nhỏ.
- Platform/kênh và nguồn callback thanh toán.
- Trạng thái consent khi được phép lưu và xử lý.
- Thời điểm cập nhật SDK/tag manager hoặc server-side conversion upload.
- Khả năng có click ID sau redirect, URL stripping hoặc trình duyệt riêng tư.
- Tỷ lệ web events **có order_id** và tỷ lệ ID thực sự match CRM.

### 19.1. Không dùng modeled data để tái nhận dạng

Modeled conversions thường dùng thông tin ở cấp thống kê theo chính sách đo lường. Không thể “đòi order IDs” từ một số modeled aggregate; nếu không có định danh, hãy đối soát ở cấp **aggregate với mức bất định và coverage** thay vì xây dữ liệu khách hàng giả.

### 19.2. Sai lệch giữa hai loại mẫu

- **Observed matched sample**: các order có đủ ID ở các nguồn.
- **Unmatched sample**: có thể nhiều khách bị thiếu cookie/cross-device hoặc offline.

Nếu chỉ tính revenue/margin trên nhóm matched, kết quả có thể **không đại diện** cho toàn bộ người mua. Phải báo **coverage và hạn chế ngoại suy**.

## 20. Late arrivals, CRM status và thời điểm chốt

Snapshot trong ví dụ là **15/11/2026 00:00 UTC**. Trong **50 web-only so với CRM**, có **12 đơn chưa ghép được do sync/ID delay**. Đây là **tồn chờ điều tra**, không phải thất bại thanh toán được xác nhận.

Tại snapshot sau, một phần có thể:

- Vào CRM với cùng `order_id`.
- Chuyển thành failed/canceled có chứng từ.
- Được ghép qua bảng `external_order_reference`.
- Vẫn chưa được nhận vì thiếu dữ liệu hoặc hệ thống khác.

### 20.1. Bản báo cáo phải có `as_of` và trạng thái maturity

| Trạng thái | Ý nghĩa | Cách hành động |
| --- | --- | --- |
| **PROVISIONAL** | CRM/web có đơn pending hoặc chưa qua watermark. | Báo số as-of, không coi gap cuối kỳ. |
| **MATURE** | Qua cửa sổ quan sát và đối soát theo SLA. | Được dùng báo cáo hiệu suất theo contract đã khóa. |
| **QUALITY_HOLD** | Có trùng nghiêm trọng, mất event, lệch mapping. | Không xuất bản kết luận quyết định. |
| **RESTATED** | Dữ liệu kỳ cũ được sửa có audit trail. | So version trước/sau và giải thích thay đổi. |

Không sửa lặng lẽ bảng tháng 10 sau ngày 15/11 rồi tiếp tục gọi nó là **cùng snapshot**. Hãy lưu `report_version`, `ingestion_watermark`, `as_of` và bảng nguyên nhân restatement.

### 20.2. Dùng cohort theo giao dịch, không trộn deal close time

CRM có thể đóng opportunity vào tháng 11 cho khách đặt đơn tháng 10. Nếu so tháng 10 theo `closed_at` mà Ads/Web theo ngày click/purchase, số CRM sẽ thấp hơn mà không nói về conversion loss. Phải chọn **order date** hoặc **financial recognition period** theo mục tiêu rồi tạo bridge nếu cần.

## 21. Python: tạo fixture gồm đúng ba tập order IDs

Các khối mã dùng **pandas/NumPy**, được thiết kế để chạy **liên tiếp trong cùng một notebook** nếu các thư viện đã được cài đặt. Đây là dữ liệu học tập giả định trong bộ nhớ, không truy vấn hệ thống thật.

### 21.1. Tạo tập quan sát P, tập W và tập C

~~~python
import pandas as pd
import numpy as np

UNIT_VND = 2_000_000
REFUND_VND_PER_ORDER = 400_000

def order_ids(start, stop):
    return [f"ord_{i:04d}" for i in range(start, stop + 1)]

# P: Ads observable unique orders (1..280).
p_ids = order_ids(1, 280)

# W: có 230 ID chung với P, thêm 30 web-only.
w_ids = order_ids(1, 230) + order_ids(281, 310)

# C: 190 trong P∩W + 20 trong W-only + 15 CRM-only.
c_ids = order_ids(1, 190) + order_ids(281, 300) + order_ids(311, 325)

assert len(p_ids) == 280 and len(set(p_ids)) == 280
assert len(w_ids) == 260 and len(set(w_ids)) == 260
assert len(c_ids) == 225 and len(set(c_ids)) == 225

P, W, C = set(p_ids), set(w_ids), set(c_ids)
assert len(P & W) == 230
assert len(P - W) == 50
assert len(W - P) == 30
assert len(W & C) == 210
assert len(W - C) == 50
assert len(C - W) == 15
assert len(P & W & C) == 190
assert len((P & C) - W) == 0
assert len(P | W | C) == 325
~~~

Viết dấu ngoặc trong `(P & C) - W` để chỉ **đơn có cả Ads observable và CRM nhưng không xuất hiện trên Web**. Số kỳ vọng trong fixture là **0**; không suy điều này luôn đúng ở dữ liệu thật.

### 21.2. Định nghĩa lần nữa bằng điều kiện có ngoặc

~~~python
pieces = {
    "P_W_C": P & W & C,
    "P_W_only": (P & W) - C,
    "W_C_only": (W & C) - P,
    "P_C_only": (P & C) - W,
    "P_only": P - (W | C),
    "W_only": W - (P | C),
    "C_only": C - (P | W),
}
expected = {
    "P_W_C": 190,
    "P_W_only": 40,
    "W_C_only": 20,
    "P_C_only": 0,
    "P_only": 50,
    "W_only": 10,
    "C_only": 15,
}
assert {k: len(v) for k, v in pieces.items()} == expected
assert sum(map(len, pieces.values())) == 325

all_ids = set().union(*pieces.values())
assert all_ids == (P | W | C)
~~~

Thực hành này phân biệt **giao hai nguồn** với **phần chỉ thuộc đúng hai nguồn và vắng nguồn thứ ba**. Khi vẽ Venn hoặc Sankey, phải chú ý cùng một order có thể xuất hiện ở nhiều giao điểm cặp nếu không phân rã thành các ô rời nhau.

## 22. Python: từ credit thô tới unique observable platform orders

Fixture có **280 order IDs hợp lệ để quan sát**, cộng **30 conversion credits lặp** và **10 modeled credits không có ID**:

~~~python
platform_observed = pd.DataFrame({
    "conversion_id": [f"credit_{i:04d}" for i in range(1, 281)],
    "order_id": p_ids,
    "credit_type": ["observed"] * 280,
    "credited_value_vnd": [UNIT_VND] * 280,
})

repeated = platform_observed.iloc[:30].copy()
repeated["conversion_id"] = [
    f"repeat_{i:04d}" for i in range(1, 31)
]

modeled = pd.DataFrame({
    "conversion_id": [
        f"modeled_{i:04d}" for i in range(1, 11)
    ],
    "order_id": [None] * 10,
    "credit_type": ["modeled"] * 10,
    "credited_value_vnd": [UNIT_VND] * 10,
})

platform_raw = pd.concat(
    [platform_observed, repeated, modeled],
    ignore_index=True,
)
assert len(platform_raw) == 320
assert int(platform_raw["credited_value_vnd"].sum()) == 640_000_000
assert platform_raw["conversion_id"].is_unique

non_modeled = platform_raw.loc[
    platform_raw["credit_type"].eq("observed")
].copy()
assert len(non_modeled) == 310
assert non_modeled["order_id"].duplicated().sum() == 30

platform_unique = non_modeled.drop_duplicates(
    "order_id", keep="first"
)
assert len(platform_unique) == 280
assert platform_unique["order_id"].is_unique
assert int(platform_unique["credited_value_vnd"].sum()) == 560_000_000
~~~

**Không thực thi `drop_duplicates` mù quáng trong production**: phải đối chiếu `conversion_action`, `order_id`, nguồn nhập và giá trị các bản ghi trùng. Hai credits khác nhau trên cùng order có thể là hai loại hành động hợp lệ. Fixture này nói rõ chúng đều là **lặp của hành động mua B giống nhau** nên khi chuẩn hóa về order grain cần đếm một.

## 23. Python: dựng hai bảng cầu nối, kiểm soát one-to-one

~~~python
web = pd.DataFrame({
    "order_id": w_ids,
    "web_purchase_value_vnd": [UNIT_VND] * len(w_ids),
})
crm = pd.DataFrame({
    "order_id": c_ids,
    "confirmed_gross_vnd": [UNIT_VND] * len(c_ids),
})

assert web["order_id"].is_unique
assert crm["order_id"].is_unique

bridge_pw = platform_unique[["order_id"]].merge(
    web[["order_id"]],
    on="order_id", how="outer", validate="one_to_one",
    indicator=True,
)
pw_counts = bridge_pw["_merge"].value_counts()
assert pw_counts["both"] == 230
assert pw_counts["left_only"] == 50
assert pw_counts["right_only"] == 30
assert len(bridge_pw) == 310

bridge_wc = web[["order_id"]].merge(
    crm[["order_id"]],
    on="order_id", how="outer", validate="one_to_one",
    indicator=True,
)
wc_counts = bridge_wc["_merge"].value_counts()
assert wc_counts["both"] == 210
assert wc_counts["left_only"] == 50
assert wc_counts["right_only"] == 15
assert len(bridge_wc) == 275
~~~

Ở phép JOIN **P↔W**, 310 là \(|P\cup W|=280+30\). Ở phép JOIN **W↔C**, 275 là \(|W\cup C|=260+15\). **Không** lấy 310 hay 275 làm số orders đã paid. `validate="one_to_one"` ngăn nhiều dòng cùng ID nhân số khi JOIN.

### 23.1. Ba nguồn trong một bảng cờ

~~~python
union_ids = sorted(P | W | C)
flags = pd.DataFrame({"order_id": union_ids})
flags["in_platform"] = flags["order_id"].isin(P)
flags["in_web"] = flags["order_id"].isin(W)
flags["in_crm"] = flags["order_id"].isin(C)

pattern_counts = (
    flags.groupby(
        ["in_platform", "in_web", "in_crm"]
    ).size()
)

assert len(flags) == 325
assert int(flags["in_platform"].sum()) == 280
assert int(flags["in_web"].sum()) == 260
assert int(flags["in_crm"].sum()) == 225
assert pattern_counts.loc[(True, True, True)] == 190
assert pattern_counts.loc[(True, True, False)] == 40
assert pattern_counts.loc[(False, True, True)] == 20
assert pattern_counts.loc[(True, False, False)] == 50
assert pattern_counts.loc[(False, True, False)] == 10
assert pattern_counts.loc[(False, False, True)] == 15
~~~

**Lợi ích của bảng cờ** là mỗi order nằm trên **đúng một dòng**; có thể phân tích mẫu không khớp theo reason codes mà không cộng chồng các giao điểm.

## 24. Python: reason buckets và cầu nối số tiền

### 24.1. Lưu phân loại nguyên nhân trên mismatch thật sự

Trong fixture, các order IDs được phân bổ có chủ đích để có thể kiểm tra lại:

~~~python
platform_only_ids = sorted(P - W)
web_only_ids = sorted(W - P)
web_missing_crm_ids = sorted(W - C)
crm_only_ids = sorted(C - W)

assert len(platform_only_ids) == 50
assert len(web_only_ids) == 30
assert len(web_missing_crm_ids) == 50
assert len(crm_only_ids) == 15

reason_counts = {
    "platform_only": {
        "view_through_or_unmatched_web": 20,
        "date_basis_mismatch": 15,
        "web_tracking_missing": 10,
        "invalid_or_test": 5,
    },
    "web_only": {
        "organic_or_direct_rule": 12,
        "missing_ad_id": 8,
        "platform_upload_lag": 10,
    },
    "web_not_crm": {
        "canceled": 20,
        "payment_pending": 10,
        "test_order": 8,
        "crm_sync_unknown": 12,
    },
    "crm_only": {
        "sales_assisted": 9,
        "other_device_or_offline": 6,
    },
}

assert sum(reason_counts["platform_only"].values()) == 50
assert sum(reason_counts["web_only"].values()) == 30
assert sum(reason_counts["web_not_crm"].values()) == 50
assert sum(reason_counts["crm_only"].values()) == 15
~~~

`reason_counts` chỉ là **bảng phân loại sau kiểm tra giả định**; thực tế phải nối evidence từ log, order status, payload và incident. Không suy nguyên nhân chỉ vì một `order_id` nằm trong tập riêng.

### 24.2. Doanh thu CRM sau hoàn một phần

~~~python
crm["refund_revenue_vnd"] = 0

# Giả định 25 CRM orders đầu bị hoàn một phần 400.000 VND.
refund_ids = set(c_ids[:25])
crm.loc[
    crm["order_id"].isin(refund_ids),
    "refund_revenue_vnd"
] = REFUND_VND_PER_ORDER

crm["net_revenue_vnd"] = (
    crm["confirmed_gross_vnd"] - crm["refund_revenue_vnd"]
)

assert (crm["refund_revenue_vnd"] > 0).sum() == 25
assert int(crm["confirmed_gross_vnd"].sum()) == 450_000_000
assert int(crm["refund_revenue_vnd"].sum()) == 10_000_000
assert int(crm["net_revenue_vnd"].sum()) == 440_000_000
assert len(crm) == 225  # Partial refund không xóa order khỏi count.
~~~

Nếu cả một đơn bị hủy/hoàn toàn bộ, cần có **quy tắc status và revenue reversal** rõ ràng; không trừ cash refund lần nữa khi revenue đã đảo. Đối với partial refund, phân biệt **số orders confirmed** với **giá trị net sau hoàn**.

### 24.3. Bảng đối soát tổng thể theo từng bước

~~~python
steps = pd.DataFrame([
    ("ads_credits", 320, 640_000_000),
    ("remove_repeat_credit", -30, -60_000_000),
    ("separate_modeled_no_id", -10, -20_000_000),
    ("remove_platform_only", -50, -100_000_000),
    ("add_web_only", 30, 60_000_000),
    ("remove_web_not_confirmed_crm", -50, -100_000_000),
    ("add_crm_only", 15, 30_000_000),
    ("subtract_partial_refunds", 0, -10_000_000),
], columns=["step", "delta_count", "delta_vnd"])

assert int(steps["delta_count"].sum()) == 225
assert int(steps["delta_vnd"].sum()) == 440_000_000
assert 320 - 30 - 10 - 50 + 30 - 50 + 15 == 225
assert 640 - 60 - 20 - 100 + 60 - 100 + 30 - 10 == 440
print(steps)
~~~

Trong phép cầu nối **giá trị**, phần `remove_platform_only` và `add_web_only` là **đổi quần thể/đơn vị**, không phải khoản lỗ/lãi kế toán. Cần ghi điều này ngay trên dashboard để tránh đọc sai.

## 25. SQL: so nguồn theo order-grain và as-of

Ví dụ cú pháp gần **PostgreSQL**. Các bảng là tên giả định:

- `platform_conversion_credits`: một hàng/credit, có `credit_type`, `order_id`, `conversion_action`, `attribution_interaction_at`, `posted_at`, `credited_value_vnd`.
- `web_purchase_events`: một hàng/event, có `event_id`, `order_id`, `purchase_event_at`, `posted_at`, `event_name`.
- `crm_order_status_asof`: snapshot đã chuẩn hóa, **một hàng/order**, có `order_id`, `order_placed_at`, `as_of_at`, `status`, `gross_amount_vnd` và refund.

~~~sql
WITH p AS (
    SELECT DISTINCT order_id
    FROM platform_conversion_credits
    WHERE attribution_interaction_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+00'
      AND attribution_interaction_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND posted_at <
          TIMESTAMPTZ '2026-11-15 00:00:00+00'
      AND credit_type = 'observed'
      AND conversion_action = 'purchase'
      AND order_id IS NOT NULL
),
w AS (
    SELECT DISTINCT order_id
    FROM web_purchase_events
    WHERE purchase_event_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+00'
      AND purchase_event_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND posted_at <
          TIMESTAMPTZ '2026-11-15 00:00:00+00'
      AND event_name = 'purchase'
      AND order_id IS NOT NULL
),
c AS (
    SELECT DISTINCT order_id
    FROM crm_order_status_asof
    WHERE order_placed_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+00'
      AND order_placed_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND as_of_at = TIMESTAMPTZ '2026-11-15 00:00:00+00'
      AND status = 'confirmed_paid'
),
all_ids AS (
    SELECT order_id FROM p
    UNION
    SELECT order_id FROM w
    UNION
    SELECT order_id FROM c
),
flags AS (
    SELECT
        x.order_id,
        p.order_id IS NOT NULL AS in_p,
        w.order_id IS NOT NULL AS in_w,
        c.order_id IS NOT NULL AS in_c
    FROM all_ids x
    LEFT JOIN p ON x.order_id = p.order_id
    LEFT JOIN w ON x.order_id = w.order_id
    LEFT JOIN c ON x.order_id = c.order_id
)
SELECT
    COUNT(*) FILTER (WHERE in_p) AS platform_unique_orders,
    COUNT(*) FILTER (WHERE in_w) AS web_unique_orders,
    COUNT(*) FILTER (WHERE in_c) AS crm_confirmed_orders,
    COUNT(*) FILTER (WHERE in_p AND in_w) AS matched_p_w,
    COUNT(*) FILTER (WHERE in_w AND in_c) AS matched_w_c,
    COUNT(*) FILTER (WHERE in_p AND in_c) AS matched_p_c,
    COUNT(*) FILTER (WHERE in_p AND NOT in_w) AS platform_only_w,
    COUNT(*) FILTER (WHERE in_w AND NOT in_p) AS web_only_p,
    COUNT(*) FILTER (WHERE in_w AND NOT in_c) AS web_not_crm,
    COUNT(*) FILTER (WHERE in_c AND NOT in_w) AS crm_not_web,
    COUNT(*) AS union_unique_orders
FROM flags;
~~~

**Đây là khung SQL minh họa, không phải query sản xuất đã xác thực.** Nó giả định:

- Bảng `crm_order_status_asof` thật sự đã được tạo từ lịch sử status và có đúng snapshot 15/11, không dùng `status` hiện tại của tháng sau.
- `DISTINCT order_id` chỉ dùng để so **khả năng xuất hiện trong tập**; kiểm tra duplicates và type của credits/events phải làm **riêng**, không xóa lỗi bằng một `DISTINCT` rồi coi dữ liệu sạch.
- Mỗi nguồn đã có version định nghĩa và đầy đủ ingest tại cutoff, hoặc được đánh dấu PROVISIONAL.
- `order_id` có thể dùng chung giữa các nguồn sau chuẩn hóa; không có collision do nhiều tenant/store cùng dùng số đơn. Nếu cần, dùng **composite key** `(tenant_id, order_id)`.
- Kết quả 280/260/225 và các giao điểm chỉ đúng nếu nguồn được nạp đúng theo fixture; không lấy đó làm kết quả từ bảng thật.

### 25.1. Chi tiết nguyên nhân cần thêm cột

Sau khi có `flags`, nối **trạng thái payment/cancel**, `order_created_at`, last click ID, consent và upload status từ **nguồn đã qua QA** để phân loại mismatch. Không thể chỉ dựa vào `CASE WHEN in_p AND NOT in_w THEN 'view-through'`: một P-only có thể do **date basis**, **missing web tracking** hoặc **test**. Mọi `reason_code` phải có dấu vết nguồn và quy tắc ưu tiên.

## 26. SQL: phát hiện duplicate, null identity và CRM status history

### 26.1. Các credits không join được cần được đếm riêng

~~~sql
SELECT
    credit_type,
    COUNT(*) AS credit_rows,
    COUNT(*) FILTER (WHERE order_id IS NULL) AS without_order_id,
    COUNT(DISTINCT order_id) AS distinct_observed_order_ids
FROM platform_conversion_credits
WHERE attribution_interaction_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+00'
  AND attribution_interaction_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND posted_at < TIMESTAMPTZ '2026-11-15 00:00:00+00'
  AND conversion_action = 'purchase'
GROUP BY credit_type;
~~~

Một modeled credit thiếu order ID **không phải lỗi null dữ liệu theo cùng nghĩa với observed conversion mất ID**. Cần chia theo `credit_type` trước khi đặt ngưỡng cảnh báo.

### 26.2. Một mã đơn không được trở thành nhiều đơn do retry

~~~sql
SELECT
    order_id,
    COUNT(*) AS purchase_events,
    COUNT(DISTINCT event_id) AS distinct_event_ids
FROM web_purchase_events
WHERE purchase_event_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+00'
  AND purchase_event_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND event_name = 'purchase'
  AND order_id IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Kết quả không rỗng phải điều tra: một order có thể phát cả client/server success events, hoặc `event_id` được tạo mới mỗi lần retry. Cần đối chiếu `payment_capture_id` và business state; **không xóa giao dịch trả phí thật** khi thấy event lặp.

### 26.3. CRM status phải được lấy as-of, không dùng trạng thái mới nhất sau cutoff

Nếu CRM chỉ có **lịch sử thay đổi status**, cần chọn bản có hiệu lực ở snapshot:

~~~sql
-- Ví dụ gần PostgreSQL, chỉ minh họa cách chọn status as-of.
WITH ranked AS (
    SELECT
        order_id,
        status,
        effective_at,
        ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY effective_at DESC, ingested_at DESC
        ) AS rn
    FROM crm_order_status_history
    WHERE effective_at < TIMESTAMPTZ '2026-11-15 00:00:00+00'
      AND ingested_at < TIMESTAMPTZ '2026-11-15 00:00:00+00'
)
SELECT order_id, status, effective_at
FROM ranked
WHERE rn = 1;
~~~

Lưu ý **mốc hiệu lực** và **mốc nạp dữ liệu** đều cần chặn ở `as_of`. Nếu chỉ lọc `effective_at` nhưng dùng bản backfill được nạp vào tháng sau, báo cáo tái tạo “as-of 15/11” có thể sử dụng **thông tin chưa được biết tại 15/11**. Cũng cần giải quyết thứ tự các thay đổi status cùng timestamp bằng một **version/tie-breaker** có contract.

## 27. Thiết kế bảng QA và ngưỡng điều tra

| Kiểm tra | Điều kiện PASS / cảnh báo | Điều tra khi sai |
| --- | --- | --- |
| **Grain** | Ad credit/event/order/CRM deal khác nhau, conversion action cố định | Không so count trực tiếp khi chưa chuẩn hóa. |
| **Order ID** | Unique sau chuẩn hóa, không null bất thường trong observed | Redirect/mapping, tenant ID collision, retry. |
| **Modeled** | Báo tách counts/value không có ID | Không tạo order IDs giả. |
| **Date basis** | Click vs event vs CRM order date ghi rõ, UTC thống nhất | Mismatch ở biên kỳ. |
| **Attribution** | Lookback, click/view, last touch vs multi-touch có version | Credit ở nhiều nền tảng hoặc model khác. |
| **Consent** | Coverage theo kênh/trình duyệt được phép đánh giá | Không suy khách thiếu event không mua. |
| **Web event semantics** | `purchase` không phát trước thành công nếu contract quy định | Pending/cancel tăng giả. |
| **CRM history** | Confirmed tại đúng cutoff, không dùng current status | Nhóm được gán hậu kỳ. |
| **Sync/watermark** | 12 unmatched có owner và deadline xử lý | Không kết luận lost sales. |
| **Value** | Gross/net/currency/refund/tax đã định nghĩa | Không trừ hoàn hai lần. |
| **Cross-channel** | Một order không vượt tổng credit 100% theo source-of-truth đa kênh | Double attribution. |
| **PII/permissions** | Join trên ID được cấp quyền, không lộ data nhạy cảm | Rủi ro privacy. |

### 27.1. Chọn ngưỡng theo baseline, không theo cảm giác

Không có “match rate 90%” là chuẩn bất biến cho mọi sản phẩm. Với một thị trường có consent thấp, tỷ lệ match có thể luôn thấp; với server-side confirmed orders, tỷ lệ match đột ngột giảm 20 pp sau một release có thể là incident.

Nên xác định:

- Baseline **P→W** và **W→CRM** của 4–8 kỳ cùng định nghĩa.
- Ngưỡng điều tra khi tỷ lệ giảm vượt **X điểm phần trăm**, có cân nhắc cỡ mẫu và mùa vụ.
- Cảnh báo riêng cho **null IDs, duplicate credits, pending payment, late sync**.
- Một **data owner** chịu trách nhiệm mỗi bucket; không đẩy toàn bộ gap về đội quảng cáo.

Ngưỡng minh họa như “giảm 5 pp thì điều tra” chỉ là quy tắc vận hành cần thử nghiệm, không phải ngưỡng thống kê mặc định. Với mẫu nhỏ, khoảng bất định và biến động tự nhiên có thể lớn hơn.

## 28. Phân biệt attributed conversion với incremental conversion

Giả sử Ads report có **320 credits** và CRM có 225 confirmed orders. **Không số nào cho biết bao nhiêu đơn sẽ không xảy ra nếu tắt quảng cáo.**

Một đơn CRM khớp ad click có thể:

- Bắt nguồn từ quảng cáo thật sự.
- Được quảng cáo hỗ trợ nhưng khách vẫn sẽ mua nếu không thấy.
- Vốn là khách có nhu cầu cao, đang quay lại mua tự nhiên.
- Được credit do mô hình last-touch dù trước đó đã có tác động của email/SEO/sales.

**Attribution** phân bổ credit theo một quy tắc trên hành vi quan sát; **incrementality** ước lượng hiệu ứng do thay đổi chính sách quảng cáo gây ra.

\[
\mathrm{AttributedConversions}
\neq
\mathrm{IncrementalConversions}.
\]

Một đánh giá thực nghiệm có thể dùng:

- **Geo holdout** nếu quảng cáo tác động rộng và không thể randomize user sạch.
- **Randomized holdout** theo user/account khi có cơ chế và consent phù hợp.
- **Conversion lift test** của nền tảng nếu hiểu rõ quần thể, cách đo, giới hạn và có thể xác minh.
- **Difference-in-differences** hoặc thiết kế quasi-experimental khi không thể randomize, nhưng phải kiểm tra giả định nhận diện.

### 28.1. Primary KPI nên lấy nguồn nào?

Nếu mục tiêu là **đơn trả phí tăng thêm**, primary nên là **confirmed paid orders hoặc net contribution** từ hệ thống nghiệp vụ đủ tin cậy theo **đơn vị randomization**. Có thể dùng Web và Ad report làm **metrics cơ chế/chẩn đoán**, nhưng không thay thế primary nếu các hệ thống đó đang đếm credits, pending hay modeled conversions khác nhau.

### 28.2. Một thiết kế ngẫu nhiên cần giữ gán ban đầu

Nếu gán 10.000 account đủ điều kiện vào treatment/control, hãy phân tích theo **mọi account được gán**, không chỉ những account có cookie được quan sát, click được quảng cáo hoặc phát sự kiện `purchase`. Lọc theo exposure/click sau randomization có thể tạo selection bias.

## 29. Khuyến nghị phối hợp giữa các đội

| Bucket | Owner đề xuất | Hành động trước mắt | Cách biết đã khắc phục |
| --- | --- | --- | --- |
| **30 credits lặp** | Tracking engineering / paid media | Xác nhận conversion action, event dedup key, tag firing | Duplicate-credit count giảm trong test và production theo baseline. |
| **10 modeled credits** | Paid media measurement | Báo tách modeled/observed; hiểu scope platform | Có hai chỉ số rõ, không cố join order IDs. |
| **15 lệch date basis** | Analytics + media | Đồng bộ conversion window/timezone và bảng kỳ | Một mẫu order chuyển sang kỳ đúng, count bridge khớp theo contract. |
| **10 thiếu web tracking** | Web engineering | Kiểm tra server callback, consent, purchase event | Coverage khi payment thành công tăng mà không phá consent. |
| **10 upload platform chậm** | Measurement engineering | Kiểm tra upload queue, API errors, dedup | Tỷ lệ late upload giảm, có SLA. |
| **20 web canceled** | Checkout/product | Đối chiếu cancel reason và timestamp | `purchase` không bị hiểu là đơn giữ lại khi đã cancel. |
| **10 pending payment** | Payment/checkout | Sửa flow/callback, phân tách event submit và confirmed | Pending có resolution rõ, tỷ lệ confirmed đúng cohort. |
| **8 test orders** | QA/data engineering | Loại test theo source flag, không xóa âm thầm | Cả Web và CRM áp cùng policy. |
| **12 CRM sync unknown** | CRM integration | Kiểm tra ID mapping, replay và watermark | Bucket unknown được kết luận có chứng cứ, không tự gắn thất bại. |
| **15 CRM-only** | Sales ops/CRM | Xác nhận offline, manual và ứng dụng không tracking | Có nguồn hợp lệ và attribution policy, không ép paid. |

**Không chọn một đội để “sửa tất cả số cho giống nhau”.** Một số chênh lệch là **đúng theo định nghĩa**; điều cần sửa là thiếu hợp đồng đo, thiếu dữ liệu hoặc nhãn báo cáo sai.

## 30. Mẫu báo cáo quản lý và những điều không được khẳng định

Một báo cáo cô đọng có thể viết:

> “Trong dữ liệu giả định tháng 10/2026 tại cutoff 15/11, nền tảng quảng cáo báo **320 conversion credits** (640 triệu VND credit value), nhưng chỉ **280 unique order IDs quan sát được** sau khi tách 30 credits lặp và 10 modeled credits không có order ID. Dữ liệu web có **260 unique purchase order IDs**, trong đó **230 khớp với ads observable**; **50 ads-only** và **30 web-only** đang được phân loại theo view-through, date basis, tracking, consent và upload lag. CRM có **225 orders confirmed paid tại cutoff**, trong đó **210 khớp Web**, **50 Web-only chưa có confirmed** (gồm 12 sync unknown) và **15 CRM-only**. Doanh thu CRM gross giả định là **450 triệu**, sau **10 triệu hoàn một phần** còn **440 triệu**, nhưng không được gọi chênh với platform value là doanh thu quảng cáo bị mất vì credit, grain, eligibility và attribution khác nhau. Đề xuất xử lý các bucket tracking/status có chứng cứ, chuẩn hóa KPI theo cùng cohort/timezone/attribution và dùng đối chứng nếu cần kết luận quảng cáo thực sự tạo thêm đơn.”

Một báo cáo sai sẽ viết:

> “Quảng cáo có 320 chuyển đổi, CRM chỉ có 225, vậy hệ thống đã mất 95 đơn và doanh nghiệp thất thu 190 triệu; phải sửa website ngay.”

Lỗi của câu này: **320 không phải unique orders; các tập có phần riêng; có modeled/view-through/date mismatch; CRM có đơn ngoài Web; một số Web orders pending/unknown; giá trị 2 triệu/credit không phải doanh thu mất**.

### 30.1. Thêm cột mức độ bằng chứng

| Nhận định | Bằng chứng cần có | Mức chắc chắn trong fixture |
| --- | --- | --- |
| 30 conversion credits lặp cùng order | ID và action duplicate có thể xem | **Đã quy định rõ trong fixture**. |
| 10 credits modeled không có order ID | `credit_type` và null ID | **Đã quy định rõ**, không chứng minh modeled sai. |
| 50 P-only và 30 W-only | Full outer join theo order ID | **Đối soát số học**; nguyên nhân là giả định đã phân loại. |
| 12 Web orders chưa thấy CRM confirmed | ID + cutoff status | **Chưa biết outcome cuối**, phải theo dõi. |
| 15 CRM-only là đơn có thật | Confirmed paid tại cutoff | **Theo fixture**, chưa chứng minh xuất phát từ paid media. |
| Ads gây ra 225 orders | Cần counterfactual/experiment | **Không thể kết luận** từ bảng đối chiếu. |

## 31. Những lỗi diễn giải thường gặp

1. **Coi “conversions” của ads là unique orders**, không xét credit modeled hay lặp.
2. **So platform theo ngày click với Web theo ngày purchase** rồi gọi chênh là lỗi tracking.
3. **Dùng `COUNT(*)` event thay vì `COUNT(DISTINCT order_id)`** để đo số đơn.
4. **Dùng một mẫu số cho match rate hai chiều**, làm số 82,14% và 88,46% bị hiểu sai.
5. **Chỉ xem P-only mà không xem W-only**, nên kết luận thiếu phần bù.
6. **Đếm `P∩W` và `W∩C` như hai nhóm khác nhau**, đếm lặp triple intersection.
7. **Coi modeled credits là gian lận** hoặc tạo order ID giả để join.
8. **Gắn Web-only thành organic chắc chắn** dù ad ID bị thiếu/cross-device/consent.
9. **Gọi Web `purchase` là đơn đã thanh toán** dù event phát trước payment confirmation.
10. **Gọi 50 Web-not-CRM là 50 đơn hủy**, dù có pending, test và sync unknown.
11. **Coi CRM-only là lỗi** hoặc gán mặc định toàn bộ cho paid media.
12. **Lấy status CRM hiện tại để dựng lại báo cáo lịch sử**, gây look-ahead.
13. **Loại mọi order thiếu join khỏi doanh thu**, thiên lệch do thiếu ID không ngẫu nhiên.
14. **Nhân 95 credit chênh với giá đơn bình quân** rồi gọi “doanh thu bị mất”.
15. **So gross platform value với CRM net refund** như cùng revenue basis.
16. **Dùng CRM deals won thay cho paid orders**, không nối deal→order→payment.
17. **JOIN order lines × payment attempts × CRM contacts**, nhân hàng và số tiền.
18. **Cố tái nhận dạng người dùng trái consent** chỉ để tăng match rate.
19. **Không lưu `as_of`/watermark và version**, số tháng cũ thay âm thầm.
20. **Chỉ kiểm tra tổng chênh 60/35**, bỏ qua nguồn nào là lỗi, nguồn nào là khác định nghĩa hợp lệ.
21. **Gọi attributed conversions là incremental conversions**, không có nhóm đối chứng.
22. **Tăng ngân sách chỉ vì platform report có giá trị cao**, không đối soát net revenue, margin, chi phí và incrementality.

## 32. Bài tập vận dụng

**Bài 1–16** dùng đúng fixture tháng 10/2026 trong bài. **Bài 17–20** là câu hỏi thiết kế hoặc tình huống độc lập, không cộng thêm vào các tập P/W/C.

1. Giải thích vì sao **320 ads conversion credits**, **260 web order IDs** và **225 CRM confirmed orders** không tự tạo thành một funnel khách hàng.
2. Trong ads raw, có 30 repeat credits và 10 modeled credits không có order ID. Tính số `order_id` quan sát duy nhất để bridge.
3. Với 2 triệu VND/credit, tính platform conversion value raw và giá trị observable sau tách repeat/modeled.
4. Từ P=280, giao P∩W=230, W=260: tính P-only và W-only.
5. Tính tỷ lệ match **có Web trong P** và **có P trong Web**. Mẫu số của mỗi tỷ lệ là gì?
6. Nêu bốn bucket của 50 P-only cùng số lượng từng bucket.
7. Nêu ba bucket của 30 W-only. Vì sao “Web-only” không nhất thiết nghĩa là organic chắc chắn?
8. Từ Web=260, W∩C=210, CRM=225: tính Web-not-CRM và CRM-only.
9. Tính tỷ lệ match W→C và C→W; tại sao số khác nhau?
10. Phân rã 50 Web-not-CRM thành **canceled, pending, test và sync unknown**. Loại nào chưa thể kết luận mua thành công hay thất bại?
11. Tính 15 CRM-only theo hai nguồn manual và cross-device/offline. Có được tự gán chúng vào paid conversions không?
12. Dùng bảng ba tập để tính số order IDs thuộc **cả ba nguồn**, thuộc **P∩W nhưng không C**, thuộc **W∩C nhưng không P** và số IDs trong hợp ba tập.
13. Đối soát hai đẳng thức: \(280-50+30=260\) và \(260-50+15=225\). Vì sao đây là đổi quần thể chứ không phải funnel thất thoát?
14. Nếu 225 CRM orders mỗi đơn 2 triệu VND gross và 25 đơn hoàn 400.000 VND/đơn, tính CRM gross, tổng hoàn và CRM net; số confirmed orders thay đổi không?
15. Nếu chia các số revenue **640/520/450/440 triệu** cho cùng **200 triệu ad spend**, được bốn tỷ số nào? Có được gọi cả bốn là paid ROAS không?
16. Một click ngày 31/10, purchase ngày 01/11, CRM xác nhận ngày 02/11. Tại sao ads tháng 10 nhưng Web/CRM tháng 11 có thể đều đúng?
17. **Tình huống độc lập:** CRM bảng trạng thái hiện tại ngày 01/12 có đơn `confirmed_paid`, nhưng tại cutoff 15/11 mới `pending`. Muốn tái hiện báo cáo 15/11 nên chọn trạng thái nào?
18. **Tình huống độc lập:** một order có hai payment attempts và một `purchase` event client + một server. Nếu chỉ có **một payment capture thành công** và cùng order ID, đếm bao nhiêu đơn confirmed? Có cần lưu sự kiện retry không?
19. Viết ít nhất **sáu kiểm tra QA** và xác định owner để điều tra gap; phân biệt lý do có chứng cứ với `unknown`.
20. Viết báo cáo 5–7 câu cho quản lý gồm **count bridge, revenue bridge, ba nguyên nhân lớn, trạng thái maturity và giới hạn về nhân quả**.

### Tự đối chiếu

1. Ads đếm **conversion credits**, có modeled và lặp; Web đếm **order IDs xuất hiện trên sự kiện purchase**; CRM đếm **order IDs confirmed paid tại cutoff**. Date basis, attribution và tập order cũng khác nhau, nên không suy 95 khách thất thoát.
2. \(320-30-10=\boxed{280\text{ observable unique order IDs}}\).
3. Raw \(320\times2=\boxed{640\text{ triệu VND}}\). Observable \(280\times2=\boxed{560\text{ triệu VND}}\). Modeled được tách để join, không mặc định sai.
4. P-only \(280-230=\boxed{50}\). W-only \(260-230=\boxed{30}\).
5. P→W \(230/280\approx\boxed{82,14\%}\). W→P \(230/260\approx\boxed{88,46\%}\). Mẫu số là toàn bộ tập nguồn của từng tỷ lệ.
6. **20** view-through/unmatched Web, **15** khác date basis, **10** thiếu Web tracking, **5** bản ghi không hợp lệ/test: tổng **50**.
7. **12** organic/direct theo attribution hiện tại, **8** thiếu ad ID/consent, **10** upload platform chậm: tổng **30**. Thiếu join có thể do tracking/identity chứ không chứng minh khách organic.
8. W-not-C \(260-210=\boxed{50}\). C-not-W \(225-210=\boxed{15}\).
9. W→C \(210/260\approx\boxed{80,77\%}\). C→W \(210/225\approx\boxed{93,33\%}\). Chúng khác mẫu số.
10. **20 canceled**, **10 payment pending**, **8 test**, **12 CRM sync unknown**. Đặc biệt **12 sync unknown** chưa được kết luận từ CRM tại cutoff.
11. **9 sales-assisted/manual** và **6 other device/offline**. Không: CRM-only không có đủ bằng chứng eligible paid attribution.
12. Triple P∩W∩C = **190**. P∩W không C = **40**. W∩C không P = **20**. Hợp ba tập **325 unique IDs**.
13. Cả hai đẳng thức **đúng** theo công thức \(|B|=|A|-|A\setminus B|+|B\setminus A|\). Do P/W/C không phải các tập lồng nhau, phần mới xuất hiện ở nguồn sau phải cộng vào, không coi tất cả hiệu là lost customers.
14. Gross \(225\times2=\boxed{450\text{ triệu}}\). Hoàn \(25\times0,4=\boxed{10\text{ triệu}}\). Net \(\boxed{440\text{ triệu}}\). Số **225 confirmed orders** không đổi vì đây là partial refunds.
15. Raw platform \(640/200=\boxed{3,20x}\). Web \(520/200=\boxed{2,60x}\). CRM gross \(450/200=\boxed{2,25x}\). CRM net \(440/200=\boxed{2,20x}\). **Không** được gọi cả bốn là ROAS cùng basis: conversion credits, web orders và CRM net không có cùng attribution/eligibility, CRM có đơn ngoài paid.
16. Ads gắn **ngày click tháng 10**, Web gắn **purchase event tháng 11**, CRM gắn **order/confirmation tháng 11**. Cần thống nhất date basis khi muốn so cùng KPI.
17. Chọn **pending tại 15/11**, nếu muốn tái tạo số được biết ở cutoff ấy; không dùng trạng thái confirmed xuất hiện sau đó, trừ khi lập báo cáo restated riêng có version.
18. Có **một confirmed order** nếu một order/capture thành công, không đếm hai payment attempts hoặc hai event thành hai đơn. **Có**, giữ retry và event log để QA nhưng tổng hợp tại `order_id`.
19. Ví dụ: (a) credit duplicates — tracking/paid media; (b) modeled vs observed — media measurement; (c) click/event date mismatch — analytics; (d) null/missing order IDs — web engineering; (e) consent coverage — privacy/measurement; (f) payment pending/cancel — checkout/billing; (g) CRM sync lag — integration; (h) status as-of — CRM ops; (i) currency/gross/net — finance. Mọi bucket unknown phải có cutoff và owner.
20. Ví dụ: “Trong fixture tháng 10/2026 tại cutoff 15/11, nền tảng quảng cáo ghi **320 conversion credits**, trong đó **30 credit lặp** và **10 modeled không có order ID**, còn **280 observable unique IDs**. Web có **260 order IDs**, trong đó **230 khớp Ads**, **50 Ads-only** và **30 Web-only**, phản ánh các khác biệt date basis, view-through, tracking và upload. CRM có **225 confirmed paid orders**, trong đó **210 khớp Web**, **50 Web-not-CRM** và **15 CRM-only**; riêng **12 Web-not-CRM** vẫn chưa xác định do đồng bộ. Platform value giả định **640 triệu**, Web purchase-event value **520 triệu**, CRM **450 triệu gross**, **440 triệu net** sau hoàn một phần, nhưng các giá trị không cùng revenue/attribution basis nên không được gọi phần chênh là thất thu. Báo cáo đang **PROVISIONAL** theo các bucket chưa chốt, cần kiểm tra mapping, payment và watermark trước khi ra quyết định. Dù đối soát chính xác, **attributed conversions vẫn không chứng minh causal incremental conversions**; đánh giá hiệu ứng quảng cáo cần holdout hoặc thiết kế phù hợp.”

## Ghi nhớ

**Chênh lệch giữa Ads, Web và CRM trước hết là vấn đề định nghĩa và khả năng đối soát, không mặc định là thất thoát khách hàng.** Ads có thể đếm **conversion credits/modeled/view-through**, Web đếm **purchase events hoặc order IDs**, còn CRM đếm **confirmed orders, deals hay revenue** theo data contract. Hãy khóa **grain, cohort, date basis, attribution window, consent, identity, snapshot và revenue basis**; tạo tập `order_id` hợp lệ, đối soát **hai chiều** bằng `FULL OUTER JOIN`, giữ bucket **unknown/late** và đưa hoàn tiền vào **giá trị ròng đúng một lần**. Trong fixture, **320 ads credits → 280 observed P IDs**, **P 280 ↔ Web 260** với giao **230**, và **Web 260 ↔ CRM 225** với giao **210**; đó là **cầu nối giữa ba phép đo**, không phải funnel 95 khách đã biến mất. Quy gán giúp phân chia **credit**, nhưng muốn khẳng định quảng cáo **gây ra chuyển đổi tăng thêm**, phải có đối chứng và một outcome kinh doanh đáng tin.
