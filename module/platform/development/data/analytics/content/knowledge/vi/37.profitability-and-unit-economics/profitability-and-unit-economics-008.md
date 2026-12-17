# Đối chiếu thực tế với ngân sách trên cùng kỳ, đơn vị tiền và danh mục

Một báo cáo tài chính nội bộ cho nền tảng cho thuê ghi **lợi nhuận đóng góp thực tế 739,525 triệu VND**, cao hơn **ngân sách 712,500 triệu VND** trong ba tháng 9–11/2026. Người quản lý có thể vội kết luận hoạt động đang vượt kế hoạch. Nhưng trước khi giải thích chênh lệch, cần kiểm một câu hỏi nền tảng: **hai con số có thực sự cùng kỳ, cùng currency, cùng định nghĩa danh mục chi phí và cùng phiên bản kế hoạch không?**

Giả sử ngân sách marketing được duyệt bằng **USD**, còn báo cáo sổ cái thực tế bằng **VND**. Nếu lấy **4.700 USD chi quảng cáo thực tế** trừ **112,5 triệu VND ngân sách**, phép so sánh không có ý nghĩa. Nếu một chi phí cloud tháng 10 được hạch toán vào tháng 11, phân tích theo tháng sẽ cho tín hiệu biến động sai. Nếu ngân sách gồm “chi phí chăm sóc khách hàng” nhưng thực tế đưa một phần vào “chi phí vận hành nền tảng”, thì tổng có thể khớp trong khi từng danh mục lệch. Và nếu một bảng dùng “doanh thu đã ghi nhận” còn bảng kia dùng “giá trị đặt thuê”, việc tính lợi nhuận đơn vị sẽ không còn đối tượng so sánh thống nhất.

Bài **“Đối chiếu thực tế với ngân sách trên cùng kỳ, đơn vị tiền và danh mục”** thuộc chương **Lợi nhuận và hiệu quả đơn vị**, học phần **DATA_ANALYTICS**. Học phần hướng tới việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này xây dựng một quy trình **actual-versus-budget** (A/Bu, không phải A/B testing) có thể đối soát từ dữ liệu gốc, diễn giải mức chênh đúng dấu và tách phần biến động do **số lượng giao dịch, doanh thu trên giao dịch, chi tiêu bằng ngoại tệ và tỷ giá**.

**Tất cả số liệu, danh mục, ID và tỷ giá trong bài là ví dụ mô phỏng để học; không phải số liệu, cơ cấu tài khoản hoặc chính sách kế toán thực tế của Rental App.** Dữ liệu chính gồm **ba tháng đã hoàn tất (9, 10, 11/2026), năm danh mục và hai kịch bản budget/actual**. Mọi khoản trong báo cáo kết quả được đưa về **triệu VND**, nhưng giữ lượng USD gốc và bảng tỷ giá để kiểm toán. “Lợi nhuận đóng góp” của bài chỉ là doanh thu ròng trừ **bốn loại chi phí được liệt kê**, **không mặc nhiên là lãi ròng, EBITDA, gross profit kế toán hoặc lợi nhuận trước thuế**.

**Nguyên tắc quyết định:** so sánh actual với budget chỉ đáng tin khi hai vế đã được đưa về cùng **population, reporting period, recognition basis, currency, category mapping, consolidation scope và budget version**. Sau đó mới tính variance, phân loại thuận lợi/bất lợi (*favorable/unfavorable*), lập cầu nối và đưa ra giả thuyết hành động. Việc variance xuất hiện **không tự chứng minh nguyên nhân nhân quả**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **actual**, **approved budget**, **revised budget**, **rolling forecast** và **prior year actual**.
2. Chốt rõ **kỳ báo cáo** (calendar month hoặc fiscal period), trạng thái đóng sổ, timezone và nguyên tắc ghi nhận.
3. Thực hiện phép so sánh theo **cùng tháng, đơn vị kinh doanh, pháp nhân, currency và danh mục tài khoản**.
4. Phân biệt **VND**, **USD**, **triệu VND**, **VND/booking** và **điểm phần trăm**.
5. Quy đổi chi phí USD về VND theo **bảng tỷ giá và chính sách đã khai báo**, không lấy rate ngẫu nhiên trên web.
6. Xây dựng một **mapping tài khoản→danh mục chuẩn**, kiểm phiên bản mapping và dòng chưa phân loại.
7. Tính variance **số tuyệt đối, % so với budget** và **đóng góp vào chênh lợi nhuận** theo dấu đúng.
8. Nhận ra vì sao **cost over-budget** là bất lợi nhưng **revenue over-budget** thường thuận lợi theo mục tiêu lợi nhuận.
9. Đối soát tổng **revenue − cost = contribution** ở từng tháng và toàn giai đoạn.
10. Phân rã biến động doanh thu thành **volume effect** và **realized revenue-per-booking effect** khi dữ liệu phù hợp.
11. Phân rã chênh chi phí USD thành **chi tiêu theo lượng USD ở tỷ giá ngân sách** và **chênh dịch tỷ giá**.
12. Đọc **tỷ suất đóng góp** và **đóng góp/booking**, tránh suy diễn chỉ từ một chỉ số tổng.
13. Xử lý **missing vs zero**, dữ liệu một phần tháng, duplicate posting, accrual, FX revaluation và thay danh mục.
14. Tạo báo cáo pandas/SQL có tính tái lập và assertions bảo vệ tính toàn vẹn.
15. Viết memo cho người ra quyết định gồm **mức độ, nơi phát sinh, giải thích số học, giả thuyết và giới hạn**.
16. Biết khi nào cần thêm dữ liệu, kiểm soát nguyên nhân hoặc thí nghiệm trước khi khẳng định biện pháp vận hành.

## 2. Actual và budget là hai phiên bản của cùng một câu hỏi

### 2.1. Những khái niệm cần tách biệt

| Thuật ngữ | Định nghĩa sử dụng | Không nên lẫn với |
|---|---|---|
| **Actual** | Giá trị phát sinh được chốt theo kỳ, nguồn sổ cái hoặc nguồn nghiệp vụ đã đối soát | Số real-time chưa đóng sổ |
| **Approved budget** | Kế hoạch được phê duyệt với scope, tài khoản, giả định và phiên bản cố định | Forecast cập nhật theo kết quả mới |
| **Revised budget** | Ngân sách được phê duyệt sửa đổi theo quy trình kiểm soát | “Bản mới nhất” thay âm thầm bản gốc |
| **Rolling forecast** | Dự báo nhìn tới tương lai được cập nhật theo quan sát | Cam kết mục tiêu budget gốc |
| **Prior-year actual** | Thực tế kỳ tương ứng năm trước, cùng định nghĩa sau điều chỉnh | Ngân sách hiện tại |
| **Variance** | Chênh giữa hai số đã chuẩn hóa và cùng scope | Tác động nhân quả của một can thiệp |

Với câu hỏi “đội có đang tốt hơn ngân sách đã cam kết?”, baseline nên là **approved/frozen budget**. Với câu hỏi “cuối năm có đạt mục tiêu mới không?”, rolling forecast có thể phù hợp hơn. Nếu thay baseline giữa chừng, phải giữ **budget_version**, ngày hiệu lực và nêu rõ câu hỏi đã đổi.

### 2.2. Quyết định phải đi trước metric

Một báo cáo variance có thể phục vụ:

- Kiểm soát chi tiêu để điều tra các khoản vượt hạn mức.
- Xác định kênh/dịch vụ có cost per unit tăng.
- Phân tích thay đổi lợi nhuận đóng góp và rủi ro với kế hoạch.
- Cập nhật forecast dựa trên dữ liệu đã chốt.
- Phân biệt biến động do FX với biến động lượng hàng hóa/dịch vụ mua.
- Xác định khoản nào cần chủ sở hữu giải thích và hành động.

Không được dùng một phép variance cộng trừ để kết luận **có gian lận, năng lực quản lý kém hoặc chiến dịch gây ra tăng doanh thu**, nếu chưa có chứng cứ thích hợp.

## 3. “Cùng kỳ” bao gồm những điều kiện nào?

### 3.1. Chọn ba tháng đã hoàn tất

Ví dụ chính dùng:

| Kỳ | Thời gian theo lịch Việt Nam | Trạng thái giả định |
|---|---|---|
| **2026-09** | 01/09/2026 00:00 → 01/10/2026 00:00 (exclusive) | Đã đóng sổ |
| **2026-10** | 01/10/2026 00:00 → 01/11/2026 00:00 (exclusive) | Đã đóng sổ |
| **2026-11** | 01/11/2026 00:00 → 01/12/2026 00:00 (exclusive) | Đã đóng sổ |

Timezone báo cáo là `Asia/Ho_Chi_Minh`. Dùng khoảng **đầu kỳ bao gồm, cuối kỳ không bao gồm** giúp tránh hai kỳ cùng tính một sự kiện đúng 00:00 ở ranh giới.

Bản actual được giả định đã chốt ngày **05/12/2026**, trước ngày đọc báo cáo **15/12/2026**. Ngân sách được duyệt và đóng băng ngày **25/08/2026**, mã `FY26_H2_APPROVED_V1`. Những ngày này là **giả định trong case**, không phải lịch đóng sổ thật.

### 3.2. Phân biệt transaction date, accounting date và service period

Một booking có thể:

1. Được xác nhận vào 31/10.
2. Dịch vụ thuê bắt đầu 02/11.
3. Tiền được thu 31/10.
4. Phí/chi phí liên quan được hạch toán 05/11.
5. Hoàn một phần xảy ra 12/11.

Nếu budget là **recognized revenue theo kỳ cung ứng dịch vụ**, nhưng actual là **cash received theo ngày thu**, phép so sánh sẽ lệch dù cùng ghi “tháng 10”. Cần xác định:

- **Recognition basis**: cash/accrual/booking/settlement.
- **Posting period**: tháng sổ cái.
- **Service/delivery period**: kỳ nghĩa vụ đã thực hiện.
- **Cutoff và accrual**: chi phí thuộc tháng nhưng hóa đơn tới muộn.
- **Reversal/return**: ghi giảm ở kỳ nào theo policy.

Bộ mô phỏng giả định **actual và budget đều theo kỳ ghi nhận tương đương**. Không có phương pháp nào biến cash-vs-accrual thành comparable chỉ bằng thay nhãn tháng.

### 3.3. Partial month không được so trực tiếp với full-month budget

Giả sử budget tháng 12 là 1.200 triệu VND, còn actual đến **15/12** mới có 550 triệu:

- Chênh **−650 triệu** không tự chứng minh hụt kế hoạch tháng.
- So **month-to-date actual** với **month-to-date phasing budget** đã duyệt, hoặc chờ tháng đủ trưởng thành.
- Không mặc định lấy \(1.200\times15/31\) là budget MTD đúng vì ngày làm việc, mùa vụ, ngày lễ và chiến dịch có thể không phân bổ đều.
- Nếu cần run-rate forecast, trình bày đó là **dự báo có giả định**, không phải actual đầy đủ.

**Bài dùng đúng 9–11/2026 đã hoàn tất để tránh vấn đề này.**

## 4. “Cùng đơn vị tiền” không chỉ là đổi ký hiệu

### 4.1. Đơn vị đo phải có metadata

Với hai khoản:

- Ngân sách marketing tháng 10 = **4.500 USD**.
- Chi phí marketing thực tế tháng 10 = **4.700 USD**.

Không thể so trừ với một số VND nếu chưa quy đổi. Trong ví dụ:

- Tỷ giá ngân sách = **25.000 VND/USD**.
- Tỷ giá actual tháng 10 = **25.700 VND/USD**.

Do đó:

\[
Budget_{MKT,Oct}=4.500\times25.000
=\boxed{112.500.000\text{ VND}}
=\boxed{112,5\text{ triệu VND}},
\]

\[
Actual_{MKT,Oct}=4.700\times25.700
=\boxed{120.790.000\text{ VND}}
=\boxed{120,79\text{ triệu VND}}.
\]

Chênh actual−budget = **+8,29 triệu VND chi phí**, bất lợi cho lợi nhuận theo quy ước của bài.

**Không lấy tỷ giá ngân sách 25.000 làm “tỷ giá thị trường chính thức”**; nó chỉ là rate giả định đã chốt trong bản ngân sách. Với actual, cách chọn tỷ giá theo transaction date, average rate, settlement date, functional currency và FX revaluation cần do chính sách tài chính xác định.

### 4.2. VND, triệu VND và VND/booking

| Cách ghi | Giá trị tương đương |
|---|---:|
| 120.790.000 VND | **120,79 triệu VND** |
| 25.700 VND/USD | **25.700 đồng cho 1 USD** |
| 120,79 triệu VND / 11.700 booking | ≈ **10.323,93 VND/booking** |

**Sai:** lấy “120,79” trong đơn vị triệu VND chia cho 11.700 rồi ghi “0,0103 VND/booking”. Cần nhân lại \(10^6\) khi chuyển từ triệu VND sang VND.

Không tính aggregate bằng các số đã **làm tròn để hiển thị**; giữ số VND (minor units) hoặc Decimal trong phép toán, chỉ định dạng triệu VND ở bảng cuối.

### 4.3. Không quy đổi hai lần

Một bản ghi sổ cái actual có thể đã là **VND functional currency**, dù hóa đơn gốc bằng USD. Nếu tiếp tục nhân với tỷ giá lần nữa, chi phí bị phóng đại khoảng 25.000 lần. Cần có:

- `amount_native`.
- `currency_native`.
- `amount_functional_vnd` (nếu có).
- `fx_rate_used`, `fx_policy_version`.
- Quy tắc **một nguồn được chọn**: nếu dùng native×rate thì không đồng thời lấy functional amount từ ledger để quy đổi lại.

Ví dụ học tập giữ số **USD nguyên gốc** để minh họa translation; dữ liệu thực cần đối soát số VND trong ledger theo chính sách kế toán.

## 5. “Cùng danh mục” là bài toán chuẩn hóa taxonomy

### 5.1. Danh mục chuẩn trong case

Ví dụ có đúng năm danh mục:

| `category_id` | Tên hiển thị | Loại | Đóng góp vào chỉ tiêu đang tính |
|---|---|---|---|
| `net_revenue` | Doanh thu ròng theo phạm vi | **Revenue** | Cộng |
| `direct_cost` | Chi phí trực tiếp phục vụ đơn | **Cost** | Trừ |
| `paid_marketing` | Quảng cáo trả phí | **Cost** | Trừ |
| `customer_support` | Hỗ trợ khách hàng | **Cost** | Trừ |
| `cloud_services` | Hạ tầng/cloud | **Cost** | Trừ |

**Đây là phân loại nội bộ phục vụ bài học**, không phải hệ thống tài khoản bắt buộc hay sơ đồ tài khoản thật. Một khoản marketing do platform thanh toán thay chủ hàng, một khoản chuyển đối tác hay tiền cọc có thể cần classification khác theo hợp đồng.

### 5.2. Tên nguồn và tên báo cáo không phải khóa đáng tin

| Nguồn budget | Nguồn actual | Category chuẩn |
|---|---|---|
| `B_REV` | `4000_NET` | `net_revenue` |
| `B_FUL` | `5100_DIRECT` | `direct_cost` |
| `B_ADS` | `6200_MKT` | `paid_marketing` |
| `B_SUP` | `6300_SUPPORT` | `customer_support` |
| `B_INF` | `6400_CLOUD` | `cloud_services` |

Nếu join trực tiếp `budget.account_code=actual.account_code`, kết quả sẽ **không match**, dù hai bên nói về cùng danh mục. Phải dùng mapping có phiên bản, các trường category chuẩn và kiểm **unmapped codes**.

### 5.3. Phí cloud bị đổi tên không đồng nghĩa chi phí cloud biến mất

Giả sử từ tháng 11, actual chuyển `6400_CLOUD` sang một mã mới `6410_PLATFORM_INFRA`. Nếu mapping không cập nhật, báo cáo có thể kết luận cloud giảm về 0, trong khi tổng chi phí chưa chắc đổi. Cần:

1. Quản lý mapping theo **effective date** và `mapping_version`.
2. Lưu source account code để truy vết.
3. Kiểm unmapped records/amount, không tự gán “other” rồi bỏ đi.
4. Nếu một mã thực tế phải chia nhiều reporting categories, cần **allocation rule có căn cứ**, không join many-to-many làm nhân tiền.
5. Restate lịch sử khi taxonomy đổi, hoặc ghi rõ structural break không so được.

## 6. Chốt hợp đồng báo cáo actual-versus-budget

| Trường | Quy tắc case |
|---|---|
| **Report name** | `Actual_vs_Budget_2026SepNov_v1` |
| **Entity/business scope** | Một pháp nhân/đơn vị giả định, không hợp nhất công ty con |
| **Time** | Tháng kế toán 2026-09,10,11; timezone Việt Nam; cả ba đã đóng sổ |
| **Recognized basis** | Actual/budget cùng quy tắc ghi nhận kỳ, không trộn cash/GMV |
| **Budget version** | `FY26_H2_APPROVED_V1`, đóng băng 25/08/2026 |
| **Actual snapshot** | Đã chốt dữ liệu 05/12/2026 |
| **Original currencies** | VND cho revenue, direct cost, support; USD cho marketing, cloud |
| **Reporting currency** | VND; bảng minh họa hiển thị **triệu VND** |
| **Budget USD FX** | 25.000 VND/USD cho cả ba tháng |
| **Actual USD FX** | Tháng 9: 25.400; tháng 10: 25.700; tháng 11: 25.500 VND/USD |
| **Category taxonomy** | Năm `category_id` ở mục 5, mapping v1 |
| **Positive values** | Revenue và cost source đều lưu số dương, dùng `sign` để tính contribution |
| **Objective metric** | Doanh thu ròng trừ bốn danh mục chi phí mô phỏng |
| **Unit denominator** | Booking đủ điều kiện có revenue được ghi nhận tương ứng trong tháng |
| **Limitations** | Không gồm mọi khoản chi phí, thuế, khấu hao, lãi vay, điều chỉnh ngoài phạm vi |
| **Privacy/scope** | Chỉ số tổng, không dùng thông tin cá nhân trong minh họa |

**Phải có một budget_version “đóng băng”.** Nếu ghi đè ngân sách ngày 25/08 bằng forecast sau khi đã thấy actual tháng 9, variance tháng 9 bị làm nhỏ đi; báo cáo không còn trả lời “lệch so với kế hoạch đã duyệt bao nhiêu”.

## 7. Dữ liệu mô phỏng: ba tháng, năm danh mục

### 7.1. Số gốc theo currency native

| Kỳ | Danh mục | Currency | Budget native | Actual native |
|---|---|---|---:|---:|
| 2026-09 | net_revenue | VND | 1.000.000.000 | 980.000.000 |
| 2026-09 | direct_cost | VND | 600.000.000 | 610.000.000 |
| 2026-09 | paid_marketing | USD | 4.000 | 4.300 |
| 2026-09 | customer_support | VND | 55.000.000 | 58.000.000 |
| 2026-09 | cloud_services | USD | 1.500 | 1.400 |
| 2026-10 | net_revenue | VND | 1.100.000.000 | 1.200.000.000 |
| 2026-10 | direct_cost | VND | 650.000.000 | 690.000.000 |
| 2026-10 | paid_marketing | USD | 4.500 | 4.700 |
| 2026-10 | customer_support | VND | 60.000.000 | 62.000.000 |
| 2026-10 | cloud_services | USD | 1.600 | 1.650 |
| 2026-11 | net_revenue | VND | 1.200.000.000 | 1.250.000.000 |
| 2026-11 | direct_cost | VND | 700.000.000 | 720.000.000 |
| 2026-11 | paid_marketing | USD | 5.000 | 5.200 |
| 2026-11 | customer_support | VND | 65.000.000 | 64.000.000 |
| 2026-11 | cloud_services | USD | 1.700 | 1.800 |

Bảng có **15 tổ hợp kỳ×danh mục**; vì mỗi tổ hợp có một budget và một actual, tương ứng **30 bản ghi native** khi lưu ở fact grain `(scenario,month,account_code,currency)`.

### 7.2. Tỷ giá tương ứng

| Kỳ | Budget rate VND/USD | Actual rate VND/USD |
|---|---:|---:|
| 2026-09 | 25.000 | 25.400 |
| 2026-10 | 25.000 | 25.700 |
| 2026-11 | 25.000 | 25.500 |

Các khoản đã mang `currency=VND` dùng hệ số quy đổi **1**, không nhân tỷ giá USD. Tỷ giá là **giả định học tập**, không phải diễn biến thị trường được kiểm chứng. Các con số VND gốc đã ở kỳ/đơn vị reporting.

### 7.3. Booking volume giả định, dùng riêng cho unit economics

| Kỳ | Booking budget | Booking actual |
|---|---:|---:|
| 2026-09 | 10.000 | 9.800 |
| 2026-10 | 11.000 | 11.700 |
| 2026-11 | 12.000 | 12.200 |
| **Tổng** | **33.000** | **33.700** |

Giả định **booking đủ điều kiện đo** khớp với phạm vi revenue được nhận trong cùng tháng và không có thiếu quan sát, duplicate hoặc conversion lag chưa xử lý. Đây là giả định mạnh của mô phỏng; khi doanh thu ghi nhận trải qua nhiều kỳ thuê, không dùng `confirmed bookings mới trong tháng` làm mẫu số nếu không phù hợp với numerator.

## 8. Quy đổi toàn bộ về triệu VND

### 8.1. Bảng đối chiếu theo từng danh mục và tháng

*Đơn vị toàn bảng: triệu VND, trừ tên kỳ và category.*

| Kỳ | Danh mục | Budget | Actual | Actual−Budget |
|---|---|---:|---:|---:|
| 2026-09 | net_revenue | 1.000,000 | 980,000 | **−20,000** |
| 2026-09 | direct_cost | 600,000 | 610,000 | **+10,000** |
| 2026-09 | paid_marketing | 100,000 | 109,220 | **+9,220** |
| 2026-09 | customer_support | 55,000 | 58,000 | **+3,000** |
| 2026-09 | cloud_services | 37,500 | 35,560 | **−1,940** |
| 2026-10 | net_revenue | 1.100,000 | 1.200,000 | **+100,000** |
| 2026-10 | direct_cost | 650,000 | 690,000 | **+40,000** |
| 2026-10 | paid_marketing | 112,500 | 120,790 | **+8,290** |
| 2026-10 | customer_support | 60,000 | 62,000 | **+2,000** |
| 2026-10 | cloud_services | 40,000 | 42,405 | **+2,405** |
| 2026-11 | net_revenue | 1.200,000 | 1.250,000 | **+50,000** |
| 2026-11 | direct_cost | 700,000 | 720,000 | **+20,000** |
| 2026-11 | paid_marketing | 125,000 | 132,600 | **+7,600** |
| 2026-11 | customer_support | 65,000 | 64,000 | **−1,000** |
| 2026-11 | cloud_services | 42,500 | 45,900 | **+3,400** |

Ví dụ `42,405` triệu VND nghĩa là **42.405.000 VND**, không phải **42.405 triệu tỷ**. Các số này giữ tối đa ba chữ số sau dấu phẩy để thể hiện chính xác nghìn VND theo tập giả định.

### 8.2. Tính thử một cell USD

Cloud tháng 10:

\[
Budget=1.600\times25.000
=40.000.000\text{ VND}=40,000\text{ triệu},
\]

\[
Actual=1.650\times25.700
=42.405.000\text{ VND}=42,405\text{ triệu}.
\]

Actual−Budget = **+2,405 triệu VND chi phí**. Chênh này chứa **tăng lượng USD sử dụng** và **dịch tỷ giá**, sẽ được phân rã ở phần sau.

## 9. Tổng hợp thành báo cáo theo tháng

Giả định chỉ số kết quả được định nghĩa:

\[
\boxed{
\mathrm{Contribution}
= \mathrm{NetRevenue}
-\mathrm{DirectCost}
-\mathrm{PaidMarketing}
-\mathrm{CustomerSupport}
-\mathrm{CloudServices}
}.
\]

**Không đặt tên đơn giản là “lãi ròng”**: thiếu các danh mục khác như phí tài chính, chi phí cố định ngoài scope, thuế, khấu hao và có thể cả khoản phân bổ doanh thu thực tế theo chuẩn kế toán.

| Kỳ | Revenue budget | Revenue actual | Costs budget | Costs actual | Contribution budget | Contribution actual | Chênh contribution |
|---|---:|---:|---:|---:|---:|---:|---:|
| **2026-09** | 1.000,000 | 980,000 | 792,500 | 812,780 | **207,500** | **167,220** | **−40,280** |
| **2026-10** | 1.100,000 | 1.200,000 | 862,500 | 915,195 | **237,500** | **284,805** | **+47,305** |
| **2026-11** | 1.200,000 | 1.250,000 | 932,500 | 962,500 | **267,500** | **287,500** | **+20,000** |
| **Tổng** | **3.300,000** | **3.430,000** | **2.587,500** | **2.690,475** | **712,500** | **739,525** | **+27,025** |

*Đơn vị: triệu VND. Chi phí được hiển thị số dương rồi trừ khi tính contribution.*

Đối soát giai đoạn:

\[
BudgetContribution=3.300,000-2.587,500
=\boxed{712,500\text{ triệu VND}},
\]

\[
ActualContribution=3.430,000-2.690,475
=\boxed{739,525\text{ triệu VND}},
\]

\[
\Delta Contribution
=739,525-712,500
=\boxed{+27,025\text{ triệu VND}}.
\]

Điểm đáng chú ý: **tháng 9 bất lợi 40,280 triệu**, nhưng tháng 10 thuận lợi 47,305 và tháng 11 thuận lợi 20,000, nên tổng ba tháng thuận lợi. Một số tổng tốt **không xóa nhu cầu điều tra** biến động xấu ở một tháng hoặc một danh mục.

## 10. Chênh thực tế–ngân sách: hai khái niệm dấu

Với mọi danh mục, định nghĩa **raw variance**:

\[
\Delta^{raw}_c=A_c-B_c.
\]

Nhưng tác động lên contribution cần tính **dấu kinh tế**:

\[
\mathrm{ProfitImpact}_c=
\begin{cases}
A_c-B_c,&\text{nếu danh mục revenue},\\
B_c-A_c,&\text{nếu danh mục cost}.
\end{cases}
\]

Ta có thể đặt `sign_c=+1` cho revenue và `sign_c=-1` cho cost:

\[
\boxed{\mathrm{ProfitImpact}_c=sign_c(A_c-B_c)}.
\]

**Favorable (F)** trong mục tiêu contribution nghĩa là `ProfitImpact > 0`; **Unfavorable (U)** nghĩa là `ProfitImpact < 0`. Tuy nhiên “favorable” ở bảng variance **không bảo đảm tốt cho sản phẩm dài hạn**: cắt ngân sách bảo trì có thể cải thiện số liệu tháng nhưng gây gián đoạn dịch vụ sau đó.

### 10.1. Tổng theo category

| Danh mục | Budget | Actual | Raw A−B | Profit impact | Đánh giá theo mục tiêu |
|---|---:|---:|---:|---:|---|
| Net revenue | 3.300,000 | 3.430,000 | **+130,000** | **+130,000** | F |
| Direct cost | 1.950,000 | 2.020,000 | **+70,000** | **−70,000** | U |
| Paid marketing | 337,500 | 362,610 | **+25,110** | **−25,110** | U |
| Customer support | 180,000 | 184,000 | **+4,000** | **−4,000** | U |
| Cloud services | 120,000 | 123,865 | **+3,865** | **−3,865** | U |
| **Tổng đóng góp** | **712,500** | **739,525** | — | **+27,025** | **F** |

*Đơn vị: triệu VND. “F/U” chỉ hướng tác động lên contribution theo phạm vi này.*

Cộng cột `ProfitImpact`:

\[
+130,000-70,000-25,110-4,000-3,865
=\boxed{+27,025}.
\]

Đây là một **đồng nhất thức bridge** rất hữu ích để kiểm dữ liệu và giao tiếp với chủ sở hữu chi phí.

### 10.2. Variance % có mẫu số nào?

Với budget khác 0:

\[
\mathrm{VariancePct}_c
=\frac{A_c-B_c}{|B_c|}\times100\%.
\]

Theo **raw A−B**, cost +10% nghĩa là **chi phí vượt budget**, không phải F. Theo **profit impact**, cost 10% giảm mới là F. Phải ghi quy tắc dấu cạnh bảng.

Nếu \(B_c=0\), **variance % không xác định**; không tự ghi vô cực, 100% hoặc 0%. Hãy báo **chênh tuyệt đối** và giải thích khoản mới xuất hiện. Nếu budget âm theo credit/rebate category, quy tắc trên cần điều chỉnh theo account sign và hợp đồng báo cáo.

### 10.3. Tổng variance % theo metric phù hợp

- Revenue: \((3.430-3.300)/3.300≈\boxed{+3,94\%}\).
- Costs: \((2.690,475-2.587,5)/2.587,5≈\boxed{+3,98\%}\).
- Contribution: \((739,525-712,5)/712,5≈\boxed{+3,79\%}\).

Không tính “tổng % variance” bằng trung bình năm tỷ lệ category, bởi mỗi category có **mẫu số và dấu** khác nhau. Chênh contribution là **+27,025 triệu**, tương đương **+3,79% so với ngân sách contribution**, không thể lấy +3,94% revenue trừ +3,98% cost rồi ra −0,04% contribution.

## 11. Cầu nối lợi nhuận đóng góp từ ngân sách sang thực tế

~~~mermaid
flowchart TD
    A["Budget contribution\n712,500 triệu VND"] --> B["+130,000 revenue vượt kế hoạch"]
    B --> C["-70,000 direct cost vượt kế hoạch"]
    C --> D["-25,110 paid marketing vượt kế hoạch"]
    D --> E["-4,000 customer support vượt kế hoạch"]
    E --> F["-3,865 cloud cost vượt kế hoạch"]
    F --> G["Actual contribution\n739,525 triệu VND"]
~~~

Cầu nối theo số học:

\[
712,500+130,000-70,000-25,110-4,000-3,865
=\boxed{739,525}.
\]

**Không đảo dấu khoản giảm chi phí:** nếu cost actual thấp hơn budget, profit impact **dương**. Trong case, riêng cloud tháng 9 là **35,560 so với 37,500** nên cloud có tác động **+1,940 triệu** tháng đó; nhưng cả ba tháng cloud vẫn **−3,865 triệu** do tháng 10/11 vượt kế hoạch.

### 11.1. Cầu nối theo tháng

| Kỳ | Revenue impact | Direct cost impact | Marketing impact | Support impact | Cloud impact | Tổng profit impact |
|---|---:|---:|---:|---:|---:|---:|
| Sep | −20,000 | −10,000 | −9,220 | −3,000 | **+1,940** | **−40,280** |
| Oct | +100,000 | −40,000 | −8,290 | −2,000 | −2,405 | **+47,305** |
| Nov | +50,000 | −20,000 | −7,600 | **+1,000** | −3,400 | **+20,000** |

*Đơn vị: triệu VND. Cộng từng hàng phải bằng chênh contribution cùng tháng.*

Chỉ nhìn tổng ba tháng có thể che một **tháng 9 dưới kế hoạch**. Để điều tra, hãy xem lần lượt month, category, unit metric và cost driver, nhưng không thay đổi kỳ/taxonomy tùy theo kết quả mong muốn.

## 12. Biên lợi nhuận và lợi nhuận mỗi booking không đồng nghĩa

### 12.1. Contribution margin

\[
\mathrm{ContributionMargin}
=\frac{\mathrm{Contribution}}{\mathrm{NetRevenue}},
\qquad \mathrm{NetRevenue}>0.
\]

Trong ba tháng:

\[
\mathrm{Margin}_{budget}
=\frac{712,5}{3300}\times100\%
\approx\boxed{21,5909\%},
\]

\[
\mathrm{Margin}_{actual}
=\frac{739,525}{3430}\times100\%
\approx\boxed{21,5605\%}.
\]

Thay đổi tỷ suất = **−0,0304 điểm phần trăm (pp)**, trong khi **số tuyệt đối contribution tăng +27,025 triệu**. Hai phát biểu **đều đúng**: tổng đóng góp tăng, nhưng tỷ suất nhích xuống nhẹ.

**Đừng viết “biên giảm 0,0304% tương đối”** nếu định nói **điểm phần trăm**. Chênh điểm phần trăm và % relative là hai thước đo khác.

### 12.2. Contribution per recognized booking

\[
\mathrm{ContributionPerBooking}
=\frac{\mathrm{Contribution\ in\ VND}}
{\mathrm{EligibleRecognizedBookings}}.
\]

Ngân sách:

\[
\frac{712.500.000}{33.000}
\approx\boxed{21.590,91\text{ VND/booking}}.
\]

Actual:

\[
\frac{739.525.000}{33.700}
\approx\boxed{21.944,36\text{ VND/booking}}.
\]

Chênh khoảng **+353,45 VND/booking**. Nhưng metric này chứa một số cost có thể không biến thiên tuyến tính theo booking; khi khối lượng lớn hơn, chi phí cố định được phân bổ trên nhiều booking. Không khẳng định biên lợi nhuận **cận biên** của một booking mới là 21.944 VND chỉ từ phép chia tổng.

### 12.3. Revenue per booking

\[
\frac{3.300.000.000}{33.000}
=100.000\text{ VND/booking (budget)},
\]

\[
\frac{3.430.000.000}{33.700}
\approx101.780,42\text{ VND/booking (actual)}.
\]

Đơn vị phải đúng và population phải cùng định nghĩa. Nếu một booking tạo recognized revenue trong hai tháng, hoặc booking được xác nhận rồi hủy ở kỳ khác, cần mô hình cohort/recognized-unit khác; đừng ép một ratio thuận tiện rồi gọi unit economics thật.

## 13. Phân rã chênh doanh thu: booking volume và realized yield

### 13.1. Điều kiện nhận dạng theo số học

Đặt:

\[
R_t=N_t\times y_t,
\]

với \(N_t\) là booking đủ điều kiện và \(y_t\) là revenue ghi nhận trung bình trên booking **cùng population**.

Trong budget mỗi tháng của ví dụ:

\[
y^B_t=\frac{R^B_t}{N^B_t}
=100.000\text{ VND/booking}.
\]

Với actual, \(y^A_t=R^A_t/N^A_t\) có thể khác. Dùng quy ước “volume ở yield ngân sách, sau đó yield ở actual volume”:

\[
\Delta R_t
=\underbrace{(N^A_t-N^B_t)y^B_t}_{\text{volume}}
+
\underbrace{N^A_t(y^A_t-y^B_t)}_{\text{yield}},
\]

một phân rã **chính xác** về số học nếu revenue và bookings khớp grain.

### 13.2. Tính từng tháng

| Kỳ | Bookings B→A | Revenue B→A (triệu) | Volume effect (triệu) | Yield effect (triệu) | Tổng revenue variance |
|---|---|---|---:|---:|---:|
| Sep | 10.000→9.800 | 1.000→980 | **−20** | **0** | **−20** |
| Oct | 11.000→11.700 | 1.100→1.200 | **+70** | **+30** | **+100** |
| Nov | 12.000→12.200 | 1.200→1.250 | **+20** | **+30** | **+50** |
| **Tổng** | **33.000→33.700** | **3.300→3.430** | **+70** | **+60** | **+130** |

Theo tổng ba tháng:

\[
(33.700-33.000)\times100.000
=\boxed{+70.000.000\text{ VND}}
\]

là volume effect; phần còn lại **+60.000.000 VND** là yield effect theo quy ước decomposition.

**Không gọi +60 triệu là “tăng giá gây thêm doanh thu”**: realized yield có thể thay đổi do loại booking, danh mục tài sản, khuyến mãi, số ngày thuê, refunds hoặc mix khách. Muốn phân rã sâu hơn cần dữ liệu **giá × số lượng × mix** theo phân khúc phù hợp; muốn nói nguyên nhân nhân quả cần giả định hoặc thí nghiệm.

## 14. Phân rã chênh chi phí USD: spend và FX translation

Với khoản cost bằng USD:

- \(Q^B_t\): số USD ngân sách.
- \(Q^A_t\): số USD thực tế.
- \(F^B_t\): tỷ giá VND/USD ngân sách.
- \(F^A_t\): tỷ giá actual.

\[
C^B_t=Q^B_tF^B_t,\qquad C^A_t=Q^A_tF^A_t.
\]

Quy ước **spend effect tại budget FX**, sau đó **FX effect tại actual USD spend**:

\[
\boxed{
C^A_t-C^B_t
=
\underbrace{(Q^A_t-Q^B_t)F^B_t}_{\mathrm{USD\ spend\ effect}}
+
\underbrace{Q^A_t(F^A_t-F^B_t)}_{\mathrm{FX\ translation\ effect}}
}.
\]

Đây là một phân rã **chính xác**; phần interaction được gán cho FX theo quy ước. Chọn thứ tự khác có thể đổi giá trị hai thành phần nhưng **tổng chênh cost không đổi**. Không xem hai phần là tác động nhân quả của chính sách đặt hàng hoặc tỷ giá.

### 14.1. Paid marketing: USD spend tăng và FX tăng

| Tháng | Budget USD | Actual USD | Spend effect @ 25.000 | FX translation effect | Tổng chênh VND |
|---|---:|---:|---:|---:|---:|
| Sep | 4.000 | 4.300 | +7,500 triệu | +1,720 triệu | **+9,220 triệu** |
| Oct | 4.500 | 4.700 | +5,000 triệu | +3,290 triệu | **+8,290 triệu** |
| Nov | 5.000 | 5.200 | +5,000 triệu | +2,600 triệu | **+7,600 triệu** |
| **Tổng** | **13.500** | **14.200** | **+17,500 triệu** | **+7,610 triệu** | **+25,110 triệu** |

Ví dụ Oct:

\[
(4.700-4.500)\times25.000
=5.000.000\text{ VND},
\]

\[
4.700\times(25.700-25.000)
=3.290.000\text{ VND}.
\]

Tổng **8.290.000 VND**, đúng chênh actual 120.790.000 trừ budget 112.500.000.

### 14.2. Cloud services: USD lượng mua và tỷ giá diễn biến khác

| Tháng | Budget USD | Actual USD | Spend effect @ 25.000 | FX translation effect | Tổng chênh VND |
|---|---:|---:|---:|---:|---:|
| Sep | 1.500 | 1.400 | **−2,500 triệu** | +0,560 triệu | **−1,940 triệu** |
| Oct | 1.600 | 1.650 | +1,250 triệu | +1,155 triệu | **+2,405 triệu** |
| Nov | 1.700 | 1.800 | +2,500 triệu | +0,900 triệu | **+3,400 triệu** |
| **Tổng** | **4.800** | **4.850** | **+1,250 triệu** | **+2,615 triệu** | **+3,865 triệu** |

Tháng 9 cloud thực tế dùng **ít USD hơn** và chi phí VND thấp hơn budget dù FX actual cao hơn budget. Chênh −1,940 triệu là **cost saving theo kế hoạch**; không có nghĩa chất lượng hệ thống tốt hơn, vì có thể là giảm sử dụng tài nguyên hoặc giảm dịch vụ.

### 14.3. USD cost bridge và constant-currency view

Cộng marketing + cloud:

- Chênh chi phí USD quy về VND ở **budget FX**: \(17,500+1,250=\boxed{+18,750\text{ triệu}}\).
- Chênh do **FX translation**: \(7,610+2,615=\boxed{+10,225\text{ triệu}}\).
- Chênh toàn bộ hai khoản chi USD sau quy đổi: **+28,975 triệu VND**.
- Chi phí nguyên VND (direct + support) vượt budget: **+74,000 triệu**.
- Tổng cost variance: \(28,975+74,000=\boxed{+102,975\text{ triệu}}\).

**Constant-currency comparison** giúp nhìn phần biến động lượng mua/chi tiêu USD mà không lẫn dịch tỷ giá theo quy ước. Nhưng “spend effect” ở đây vẫn bao gồm thay đổi giá dịch vụ theo USD, volume tài nguyên, mix và hợp đồng; không tự chỉ ra tăng lượng ads hoặc cloud instances cụ thể.

## 15. Chuyển từ variance thành kế hoạch điều tra

Một bảng actual-versus-budget có ý nghĩa khi nó cho biết **chênh ở đâu** và **cần kiểm yếu tố nào**, không chỉ tô đỏ/đỏ theo dấu.

| Tín hiệu | Kết quả mô phỏng | Các câu hỏi cần kiểm tiếp |
|---|---|---|
| Sep contribution dưới budget | −40,280 triệu VND | Doanh thu hụt, chi phí trực tiếp/campaign, cut-off có đúng? |
| Oct revenue trên budget | +100,000 triệu | Booking tăng hay yield tăng? Kênh/sản phẩm nào? |
| Nov support dưới budget | −1,000 triệu chi phí | Tiết kiệm thật, hoãn chi phí hay understaff? |
| Marketing vượt budget cả ba tháng | Tổng +25,110 triệu cost | USD quantity, FX, campaign mix, CPA và marginal value? |
| Cloud thấp hơn budget Sep | −1,940 triệu cost | Sử dụng ít hơn, free credits, chi phí bị ghi nhầm tháng? |
| Profit margin giảm rất nhẹ | −0,0304 pp | Cơ cấu revenue/cost đổi hay số liệu nhận diện khác? |
| Contribution/booking cao hơn budget | +353,45 VND/booking | Booking cohort tương đồng, chi phí cố định, hiệu quả biên? |

**Triage không phải kết luận nguyên nhân.** Ví dụ “Cloud September tiết kiệm 1,940 triệu” chỉ nói actual cost thấp hơn budget sau FX; có thể do thương lượng tốt hơn, sử dụng ít hơn, invoice chưa đến hoặc mapping sai. Phải kiểm source và chỉ số vận hành.

### 15.1. Drill-down theo dimension không làm lệch mẫu số

Có thể đi từ:

1. Tháng → danh mục.
2. Danh mục → account code/vendor/project.
3. Marketing → campaign, geo, device và conversion objective.
4. Direct cost → product/service type, booking cohort, supplier.
5. Cloud → service, region, resource usage, reservation plan.
6. Support → tickets, hours, staffing, SLA.
7. Revenue → product, city, customer cohort, booking volume/yield.
8. Ledger/accounting → invoice, journal entry, accrual/reversal.

Tuy nhiên, nếu budget chỉ có **tổng tháng × category** mà actual có chi tiết campaign/region, **không thể tùy tiện gán budget chi tiết cho từng campaign** rồi gọi đó là variance thật. Cần ngân sách có cùng detail hoặc một **phân bổ ngân sách đã phê duyệt** với assumptions và mức độ tin cậy riêng.

### 15.2. Cost rate vs volume

Một danh mục cost có thể tăng vì:

- Nhiều booking được phục vụ hơn.
- **Chi phí/booking** tăng.
- Cấu trúc sản phẩm/địa lý thay đổi.
- Nhà cung cấp tăng đơn giá.
- FX tăng.
- Chi phí cố định được khấu hao/phân bổ khác.
- Chi phí của tháng khác được ghi sang tháng này.

Không được kết luận “direct cost tăng 70 triệu, nhân viên làm kém hiệu quả”. Cần so **cost per comparable unit** và vận hành thực tế. Đối với marketing, **spend per booking** là một chỉ số phân bổ tổng, không tự là **customer acquisition cost** và không đo incremental growth.

## 16. Python/pandas: khai báo hai nguồn ngân sách và thực tế

Phần thực hành là **notebook tự chứa**; chỉ cần Python 3 với pandas và NumPy. Các mã tài khoản và ngày là dữ liệu giả định; không cần truy cập bất kỳ hệ thống công ty nào. Chạy các khối theo đúng thứ tự để những biến `budget`, `actual`, `aligned`, `period_report` được tạo đúng.

### 16.1. Khóa tập tháng và taxonomy

~~~python
import numpy as np
import pandas as pd

MONTHS = ["2026-09", "2026-10", "2026-11"]

CATEGORIES = [
    "net_revenue",
    "direct_cost",
    "paid_marketing",
    "customer_support",
    "cloud_services",
]

# sign +1 cho revenue, -1 cho cost trong
# chỉ số contribution của ví dụ.
CATEGORY_SIGN = {
    "net_revenue": +1,
    "direct_cost": -1,
    "paid_marketing": -1,
    "customer_support": -1,
    "cloud_services": -1,
}

CATEGORY_CURRENCY = {
    "net_revenue": "VND",
    "direct_cost": "VND",
    "paid_marketing": "USD",
    "customer_support": "VND",
    "cloud_services": "USD",
}

BUDGET_VERSION = "FY26_H2_APPROVED_V1"
MAPPING_VERSION = "CATMAP_V1"

# Hai nguồn có account codes khác nhau,
# phải chuẩn hóa trước khi join.
BUDGET_ACCOUNT_MAP = {
    "B_REV": "net_revenue",
    "B_FUL": "direct_cost",
    "B_ADS": "paid_marketing",
    "B_SUP": "customer_support",
    "B_INF": "cloud_services",
}

ACTUAL_ACCOUNT_MAP = {
    "4000_NET": "net_revenue",
    "5100_DIRECT": "direct_cost",
    "6200_MKT": "paid_marketing",
    "6300_SUPPORT": "customer_support",
    "6400_CLOUD": "cloud_services",
}

assert len(CATEGORIES) == 5
assert set(CATEGORY_SIGN) == set(CATEGORIES)
assert set(CATEGORY_CURRENCY) == set(CATEGORIES)
~~~

**Không dùng tên danh mục của bên budget làm khóa nối thẳng với mã tài khoản actual.** Hai bên có schema khác nhau, nhưng phải quy về cùng business definition trước khi so.

### 16.2. Ngân sách native đã approved

~~~python
budget_records = [
    ("2026-09", "B_REV", "VND", 1000000000),
    ("2026-09", "B_FUL", "VND",  600000000),
    ("2026-09", "B_ADS", "USD",       4000),
    ("2026-09", "B_SUP", "VND",   55000000),
    ("2026-09", "B_INF", "USD",       1500),

    ("2026-10", "B_REV", "VND", 1100000000),
    ("2026-10", "B_FUL", "VND",  650000000),
    ("2026-10", "B_ADS", "USD",       4500),
    ("2026-10", "B_SUP", "VND",   60000000),
    ("2026-10", "B_INF", "USD",       1600),

    ("2026-11", "B_REV", "VND", 1200000000),
    ("2026-11", "B_FUL", "VND",  700000000),
    ("2026-11", "B_ADS", "USD",       5000),
    ("2026-11", "B_SUP", "VND",   65000000),
    ("2026-11", "B_INF", "USD",       1700),
]

budget = pd.DataFrame(
    budget_records,
    columns=[
        "period", "account_code", "currency",
        "amount_native",
    ],
)

budget["scenario"] = "budget"
budget["source_version"] = BUDGET_VERSION

assert len(budget) == 15
assert not budget.duplicated(
    ["period", "account_code"]
).any()
~~~

Ngân sách gốc đã được duyệt cho cả ba tháng; không “thay budget” khi thấy tháng 9 chưa đạt. Bảng chứa đúng 15 rows cho 3×5 tổ hợp, mỗi amount là **native amount** trong đồng tiền đã khai báo.

### 16.3. Actual native đã đóng sổ

~~~python
actual_records = [
    ("2026-09", "4000_NET",      "VND",  980000000),
    ("2026-09", "5100_DIRECT",   "VND",  610000000),
    ("2026-09", "6200_MKT",      "USD",       4300),
    ("2026-09", "6300_SUPPORT",  "VND",   58000000),
    ("2026-09", "6400_CLOUD",    "USD",       1400),

    ("2026-10", "4000_NET",      "VND", 1200000000),
    ("2026-10", "5100_DIRECT",   "VND",  690000000),
    ("2026-10", "6200_MKT",      "USD",       4700),
    ("2026-10", "6300_SUPPORT",  "VND",   62000000),
    ("2026-10", "6400_CLOUD",    "USD",       1650),

    ("2026-11", "4000_NET",      "VND", 1250000000),
    ("2026-11", "5100_DIRECT",   "VND",  720000000),
    ("2026-11", "6200_MKT",      "USD",       5200),
    ("2026-11", "6300_SUPPORT",  "VND",   64000000),
    ("2026-11", "6400_CLOUD",    "USD",       1800),
]

actual = pd.DataFrame(
    actual_records,
    columns=[
        "period", "account_code", "currency",
        "amount_native",
    ],
)

actual["scenario"] = "actual"
actual["source_version"] = "CLOSE_2026_12_05"

assert len(actual) == 15
assert not actual.duplicated(
    ["period", "account_code"]
).any()
~~~

Các bảng trên **không phải export thật**. Trong hệ thống kế toán, mỗi category có thể gồm nhiều journal lines/vendor invoices; khi đó phải kiểm **journal ID/reversal/consolidation** trước khi SUM và giữ audit trail, không chỉ dựa vào một hàng ví dụ.

## 17. Chuẩn hóa category và currency trước khi merge

### 17.1. Gán category bằng bảng mapping có phiên bản

~~~python
budget["category"] = budget[
    "account_code"
].map(BUDGET_ACCOUNT_MAP)

actual["category"] = actual[
    "account_code"
].map(ACTUAL_ACCOUNT_MAP)

for name, frame in (
    ("budget", budget),
    ("actual", actual),
):
    if frame["category"].isna().any():
        raise ValueError(
            f"Unmapped account codes in {name}"
        )
    if not frame["category"].isin(CATEGORIES).all():
        raise ValueError(
            f"Unknown categories in {name}"
        )
    if not frame["period"].isin(MONTHS).all():
        raise ValueError(
            f"Out-of-scope periods in {name}"
        )

    expected_ccy = frame["category"].map(
        CATEGORY_CURRENCY
    )

    if not expected_ccy.eq(frame["currency"]).all():
        raise ValueError(
            f"Currency contract mismatch in {name}"
        )

    assert frame["amount_native"].notna().all()
    assert frame["amount_native"].ge(0).all()
    assert frame["amount_native"].map(
        lambda v: isinstance(v, (int, np.integer))
    ).all()

print(budget[[
    "period", "account_code", "category",
    "currency", "amount_native",
]].head().to_string(index=False))
~~~

**Mức đơn giản hóa:** mỗi category trong ví dụ có đúng một currency native cho cả ba tháng. Trong hệ thống thật, một category có thể gồm **nhiều vendor currencies** và phải quy đổi **từng dòng** trước khi gộp theo category. Việc kiểm currency ở đây giúp phát hiện lẫn VND/USD trong dữ liệu mô phỏng, không phải quy tắc cấm account nhiều currency ngoài đời.

### 17.2. Khai báo tỷ giá cố định theo kịch bản và kỳ

~~~python
FX_BUDGET = {
    "2026-09": 25000,
    "2026-10": 25000,
    "2026-11": 25000,
}

FX_ACTUAL = {
    "2026-09": 25400,
    "2026-10": 25700,
    "2026-11": 25500,
}


def fx_rate(row):
    if row.currency == "VND":
        return 1

    if row.currency != "USD":
        raise ValueError(
            f"Unsupported currency: {row.currency}"
        )

    if row.scenario == "budget":
        return FX_BUDGET[row.period]

    if row.scenario == "actual":
        return FX_ACTUAL[row.period]

    raise ValueError(
        f"Unsupported scenario: {row.scenario}"
    )


for frame in (budget, actual):
    frame["fx_vnd_per_native"] = [
        fx_rate(row)
        for row in frame.itertuples(index=False)
    ]

    frame["amount_vnd"] = (
        frame["amount_native"]
        * frame["fx_vnd_per_native"]
    )

    assert frame["amount_vnd"].ge(0).all()
    assert frame["amount_vnd"].notna().all()
    assert frame["amount_vnd"].map(
        lambda v: isinstance(v, (int, np.integer))
    ).all()

print(
    "Actual October USD examples:"
)
print(
    actual.loc[
        actual["period"].eq("2026-10")
        & actual["currency"].eq("USD"),
        [
            "category", "amount_native",
            "fx_vnd_per_native", "amount_vnd",
        ],
    ].to_string(index=False)
)
~~~

Bộ số liệu hiện dùng **integer USD × integer VND/USD**, vì vậy phép quy đổi vẫn là **VND nguyên**, không có rounding ở bước FX. Nếu tỷ giá thực có nhiều chữ số thập phân, dùng Decimal/NUMERIC với chính sách **rounding theo transaction/period** được duyệt; không tự dùng float làm sổ cái. Khi đưa báo cáo bằng **triệu VND**, chia số nguyên VND cho 1.000.000 **chỉ để hiển thị**.

### 17.3. Kiểm một vài conversion points

~~~python
oct_mkt_actual = actual.loc[
    actual["period"].eq("2026-10")
    & actual["category"].eq("paid_marketing"),
    "amount_vnd",
].iloc[0]

sep_cloud_actual = actual.loc[
    actual["period"].eq("2026-09")
    & actual["category"].eq("cloud_services"),
    "amount_vnd",
].iloc[0]

assert oct_mkt_actual == 120790000
assert sep_cloud_actual == 35560000

assert int(
    budget.loc[
        budget["category"].eq("paid_marketing"),
        "amount_vnd",
    ].sum()
) == 337500000

assert int(
    actual.loc[
        actual["category"].eq("paid_marketing"),
        "amount_vnd",
    ].sum()
) == 362610000
~~~

Một **hàm quy đổi đúng số học** không chứng minh đã chọn **tỷ giá theo chuẩn accounting phù hợp**. Phần chọn nguồn FX, cách đối soát ledger functional currency và kỳ hạch toán cần được tài chính phê duyệt.

## 18. Dựng cùng lưới tháng×danh mục, kiểm missing trước khi so

### 18.1. Vì sao FULL OUTER JOIN hoặc coverage grid quan trọng?

Có thể:

- Budget có cloud tháng 11 nhưng actual thiếu vì job ETL chưa cập nhật.
- Actual có một tài khoản mới không nằm trong kế hoạch.
- Một category được đổi tên, dẫn tới unmatched record.
- Tháng đã close nhưng một vendor chưa invoice; cần accrual adjustment.
- Không có chi phí thật sự trong tháng (số 0 hợp lệ), **khác với thiếu bản ghi**.

Nếu dùng `INNER JOIN`, dòng có ở một bên nhưng thiếu ở bên kia **biến mất**, làm variance đẹp giả. Nếu dùng `fillna(0)` ngay khi chưa kiểm completeness, thiếu dữ liệu có thể bị hiểu nhầm là tiết kiệm chi phí.

### 18.2. Mở ra đúng 15 tổ hợp được mong đợi

~~~python
expected_grid = pd.MultiIndex.from_product(
    [MONTHS, CATEGORIES],
    names=["period", "category"],
).to_frame(index=False)

budget_by_cell = (
    budget.groupby(
        ["period", "category"],
        as_index=False,
    )[
        ["amount_vnd", "amount_native"]
    ]
    .sum()
    .rename(columns={
        "amount_vnd": "budget_vnd",
        "amount_native": "budget_native",
    })
)

actual_by_cell = (
    actual.groupby(
        ["period", "category"],
        as_index=False,
    )[
        ["amount_vnd", "amount_native"]
    ]
    .sum()
    .rename(columns={
        "amount_vnd": "actual_vnd",
        "amount_native": "actual_native",
    })
)

aligned = expected_grid.merge(
    budget_by_cell,
    on=["period", "category"],
    how="left",
    validate="one_to_one",
    indicator="budget_join",
)

aligned = aligned.merge(
    actual_by_cell,
    on=["period", "category"],
    how="left",
    validate="one_to_one",
    indicator="actual_join",
)

assert len(aligned) == 15

assert aligned["budget_join"].eq("both").all()
assert aligned["actual_join"].eq("both").all()

assert aligned[[
    "budget_vnd", "actual_vnd",
    "budget_native", "actual_native",
]].notna().all().all()

print(aligned.head(10).to_string(index=False))
~~~

Nếu một cell thiếu, **dừng ở validation** thay vì tự điền số 0. Chỉ sau khi nguồn chịu trách nhiệm xác nhận **không phát sinh hợp lệ** mới được ghi zero đúng nghĩa. Trong production, cần thêm các dimensions như legal entity/cost center/product và kiểm **tập khóa kỳ vọng** tương ứng.

### 18.3. Tính delta raw và profit impact theo danh mục

~~~python
aligned["sign"] = aligned[
    "category"
].map(CATEGORY_SIGN)

aligned["raw_variance_vnd"] = (
    aligned["actual_vnd"]
    - aligned["budget_vnd"]
)

aligned["profit_impact_vnd"] = (
    aligned["sign"]
    * aligned["raw_variance_vnd"]
)

aligned["variance_pct"] = (
    100 * aligned["raw_variance_vnd"]
    / aligned["budget_vnd"].replace(
        {0: np.nan}
    )
)

aligned["status"] = np.select(
    [
        aligned["profit_impact_vnd"].gt(0),
        aligned["profit_impact_vnd"].lt(0),
    ],
    ["F", "U"],
    default="On budget",
)

assert int(
    aligned["profit_impact_vnd"].sum()
) == 27025000

print(aligned[[
    "period", "category",
    "budget_vnd", "actual_vnd",
    "raw_variance_vnd",
    "profit_impact_vnd", "status",
]].to_string(index=False))
~~~

**Chú ý đơn vị của `variance_pct`:** code trả **số phần trăm đã nhân 100**, ví dụ 3,94, không phải tỷ lệ 0,0394. Khi budget bằng 0, `replace(0, NaN)` giúp tránh phép chia không định nghĩa; dashboard nên ghi “N/A, budget=0”, không làm tròn thành 0%.

## 19. Kết quả tổng hợp theo tháng và toàn giai đoạn bằng số nguyên

### 19.1. Phân nhóm revenue vs costs

~~~python
aligned["budget_signed_vnd"] = (
    aligned["sign"] * aligned["budget_vnd"]
)

aligned["actual_signed_vnd"] = (
    aligned["sign"] * aligned["actual_vnd"]
)

aligned["budget_revenue_vnd"] = np.where(
    aligned["sign"].eq(1),
    aligned["budget_vnd"], 0,
)

aligned["actual_revenue_vnd"] = np.where(
    aligned["sign"].eq(1),
    aligned["actual_vnd"], 0,
)

aligned["budget_cost_vnd"] = np.where(
    aligned["sign"].eq(-1),
    aligned["budget_vnd"], 0,
)

aligned["actual_cost_vnd"] = np.where(
    aligned["sign"].eq(-1),
    aligned["actual_vnd"], 0,
)

period_report = (
    aligned.groupby("period", as_index=False)
    .agg(
        revenue_budget_vnd=(
            "budget_revenue_vnd", "sum"
        ),
        revenue_actual_vnd=(
            "actual_revenue_vnd", "sum"
        ),
        costs_budget_vnd=(
            "budget_cost_vnd", "sum"
        ),
        costs_actual_vnd=(
            "actual_cost_vnd", "sum"
        ),
        contribution_budget_vnd=(
            "budget_signed_vnd", "sum"
        ),
        contribution_actual_vnd=(
            "actual_signed_vnd", "sum"
        ),
        contribution_impact_vnd=(
            "profit_impact_vnd", "sum"
        ),
    )
    .sort_values("period")
    .reset_index(drop=True)
)

assert period_report[
    "contribution_budget_vnd"
].tolist() == [
    207500000, 237500000, 267500000
]

assert period_report[
    "contribution_actual_vnd"
].tolist() == [
    167220000, 284805000, 287500000
]

assert period_report[
    "contribution_impact_vnd"
].tolist() == [
    -40280000, 47305000, 20000000
]

print(period_report.to_string(index=False))
~~~

### 19.2. Golden totals không phụ thuộc trình bày

~~~python
totals = (
    period_report.drop(columns=["period"])
    .sum()
)

EXPECTED_TOTALS = {
    "revenue_budget_vnd": 3300000000,
    "revenue_actual_vnd": 3430000000,
    "costs_budget_vnd": 2587500000,
    "costs_actual_vnd": 2690475000,
    "contribution_budget_vnd": 712500000,
    "contribution_actual_vnd": 739525000,
    "contribution_impact_vnd": 27025000,
}

for key, expected_value in EXPECTED_TOTALS.items():
    assert int(totals[key]) == expected_value

assert (
    period_report["contribution_actual_vnd"]
    == period_report["revenue_actual_vnd"]
       - period_report["costs_actual_vnd"]
).all()

assert (
    period_report["contribution_budget_vnd"]
    == period_report["revenue_budget_vnd"]
       - period_report["costs_budget_vnd"]
).all()

assert (
    period_report["contribution_impact_vnd"]
    == period_report["contribution_actual_vnd"]
       - period_report["contribution_budget_vnd"]
).all()

print("Reconciliation by period: PASS")
~~~

Trong bài dùng integer VND nên **các assertion về tổng tiền là so sánh chính xác**, không cần độ dung sai float. Chỉ dùng `np.isclose` ở phần **tỷ lệ** hoặc giá trị có chia số thực.

### 19.3. Đối soát từng danh mục giai đoạn

~~~python
category_report = (
    aligned.groupby(
        "category", as_index=False
    )
    .agg(
        budget_vnd=("budget_vnd", "sum"),
        actual_vnd=("actual_vnd", "sum"),
        raw_variance_vnd=(
            "raw_variance_vnd", "sum"
        ),
        profit_impact_vnd=(
            "profit_impact_vnd", "sum"
        ),
    )
)

cat_impact = dict(zip(
    category_report["category"],
    category_report["profit_impact_vnd"],
))

assert cat_impact == {
    "net_revenue": 130000000,
    "direct_cost": -70000000,
    "paid_marketing": -25110000,
    "customer_support": -4000000,
    "cloud_services": -3865000,
}

assert int(
    category_report["profit_impact_vnd"].sum()
) == 27025000
~~~

Nếu tổng tháng, tổng category hoặc tổng profit bridge **không khớp**, phải điều tra dữ liệu và phép join trước khi viết memo. Không điều chỉnh một dòng `other` để buộc tổng đẹp mà không có chứng từ hoặc account mapping hợp lệ.

## 20. Kết nối volume thực tế để làm unit economics

### 20.1. Tạo booking counts đúng kỳ và population

~~~python
booking_counts = pd.DataFrame(
    [
        ("2026-09", 10000, 9800),
        ("2026-10", 11000, 11700),
        ("2026-11", 12000, 12200),
    ],
    columns=[
        "period",
        "bookings_budget",
        "bookings_actual",
    ],
)

assert booking_counts["period"].is_unique
assert booking_counts[[
    "bookings_budget", "bookings_actual"
]].gt(0).all().all()

report_with_units = period_report.merge(
    booking_counts,
    on="period",
    how="inner",
    validate="one_to_one",
)

assert len(report_with_units) == len(MONTHS) == 3

for scenario in ("budget", "actual"):
    report_with_units[
        f"revenue_per_booking_{scenario}_vnd"
    ] = (
        report_with_units[
            f"revenue_{scenario}_vnd"
        ]
        / report_with_units[
            f"bookings_{scenario}"
        ]
    )

    report_with_units[
        f"contribution_per_booking_{scenario}_vnd"
    ] = (
        report_with_units[
            f"contribution_{scenario}_vnd"
        ]
        / report_with_units[
            f"bookings_{scenario}"
        ]
    )

    report_with_units[
        f"contribution_margin_{scenario}"
    ] = (
        report_with_units[
            f"contribution_{scenario}_vnd"
        ]
        / report_with_units[
            f"revenue_{scenario}_vnd"
        ]
    )

assert report_with_units[
    "revenue_per_booking_budget_vnd"
].eq(100000).all()
~~~

Nếu bookings không match revenue recognition cohort, code vẫn chạy nhưng **metric không còn có nghĩa**. Cần kiểm denominator contract tại nguồn, không coi một assertion về số nguyên thay cho kiểm nghiệp vụ.

### 20.2. Không lấy trung bình tỷ lệ của các tháng

Đóng góp/booking giai đoạn phải là:

\[
\frac{\sum_t Contribution_t}{\sum_t Bookings_t},
\]

**không** đơn giản là trung bình ba tỷ lệ `Contribution_t/Bookings_t`, trừ khi mỗi tháng có cùng số booking.

~~~python
budget_bookings = int(
    report_with_units["bookings_budget"].sum()
)

actual_bookings = int(
    report_with_units["bookings_actual"].sum()
)

budget_contrib_per_booking = (
    totals["contribution_budget_vnd"]
    / budget_bookings
)

actual_contrib_per_booking = (
    totals["contribution_actual_vnd"]
    / actual_bookings
)

assert budget_bookings == 33000
assert actual_bookings == 33700

assert np.isclose(
    budget_contrib_per_booking, 21590.909090909
)

assert np.isclose(
    actual_contrib_per_booking, 21944.362017804
)

print(
    "Budget/actual contribution per booking:",
    budget_contrib_per_booking,
    actual_contrib_per_booking,
)
~~~

### 20.3. Phân rã revenue variance

~~~python
report_with_units[
    "volume_effect_vnd"
] = (
    report_with_units[
        "bookings_actual"
    ]
    - report_with_units[
        "bookings_budget"
    ]
) * report_with_units[
    "revenue_per_booking_budget_vnd"
]

report_with_units[
    "yield_effect_vnd"
] = (
    report_with_units[
        "revenue_actual_vnd"
    ]
    - (
        report_with_units["bookings_actual"]
        * report_with_units[
            "revenue_per_booking_budget_vnd"
        ]
    )
)

report_with_units[
    "revenue_variance_vnd"
] = (
    report_with_units["revenue_actual_vnd"]
    - report_with_units["revenue_budget_vnd"]
)

assert np.allclose(
    report_with_units["volume_effect_vnd"]
    + report_with_units["yield_effect_vnd"],
    report_with_units["revenue_variance_vnd"],
)

assert np.isclose(
    report_with_units["volume_effect_vnd"].sum(),
    70000000,
)

assert np.isclose(
    report_with_units["yield_effect_vnd"].sum(),
    60000000,
)

assert np.isclose(
    report_with_units["revenue_variance_vnd"].sum(),
    130000000,
)

print(report_with_units[[
    "period",
    "bookings_budget", "bookings_actual",
    "volume_effect_vnd", "yield_effect_vnd",
    "revenue_variance_vnd",
]].to_string(index=False))
~~~

Trong dữ liệu học tập, budget yield =100.000 VND/booking ở mọi tháng nên tổng hiệu ứng cũng khớp phép phân rã ở cấp ba tháng. Nếu budget yield thay đổi theo tháng, **dùng công thức từng tháng rồi cộng**; một phép phân rã trên average toàn giai đoạn có thể phân bổ mix theo tháng khác.

## 21. Phân rã chi phí USD theo FX trong pandas

### 21.1. Dùng native amount từ cùng hàng category/period

~~~python
USD_CATEGORIES = [
    "paid_marketing", "cloud_services"
]

usd_cells = aligned.loc[
    aligned["category"].isin(USD_CATEGORIES)
].copy()

assert len(usd_cells) == 6

usd_cells["budget_fx"] = (
    usd_cells["period"].map(FX_BUDGET)
)

usd_cells["actual_fx"] = (
    usd_cells["period"].map(FX_ACTUAL)
)

usd_cells["spend_effect_vnd"] = (
    (usd_cells["actual_native"]
     - usd_cells["budget_native"])
    * usd_cells["budget_fx"]
)

usd_cells["fx_translation_effect_vnd"] = (
    usd_cells["actual_native"]
    * (
        usd_cells["actual_fx"]
        - usd_cells["budget_fx"]
    )
)

usd_cells["cost_variance_vnd"] = (
    usd_cells["actual_vnd"]
    - usd_cells["budget_vnd"]
)

assert (
    usd_cells["spend_effect_vnd"]
    + usd_cells["fx_translation_effect_vnd"]
    == usd_cells["cost_variance_vnd"]
).all()

print(usd_cells[[
    "period", "category",
    "spend_effect_vnd",
    "fx_translation_effect_vnd",
    "cost_variance_vnd",
]].to_string(index=False))
~~~

Vì `budget_native` và `actual_native` của hai categories đều là **USD cùng source currency**, phép trừ USD có nghĩa. Nếu actual một vendor được ghi bằng EUR còn budget USD, cần quy đổi cả hai theo chính sách được chọn **trước** khi dùng khái niệm “USD spend effect”; không lấy EUR−USD như hai số đồng đơn vị.

### 21.2. Kiểm bridge theo từng loại chi phí

~~~python
fx_by_category = (
    usd_cells.groupby("category", as_index=False)
    .agg(
        spend_effect_vnd=(
            "spend_effect_vnd", "sum"
        ),
        fx_translation_effect_vnd=(
            "fx_translation_effect_vnd", "sum"
        ),
        cost_variance_vnd=(
            "cost_variance_vnd", "sum"
        ),
    )
)

fx_map = (
    fx_by_category.set_index("category")
)

assert int(fx_map.loc[
    "paid_marketing", "spend_effect_vnd"
]) == 17500000

assert int(fx_map.loc[
    "paid_marketing", "fx_translation_effect_vnd"
]) == 7610000

assert int(fx_map.loc[
    "cloud_services", "spend_effect_vnd"
]) == 1250000

assert int(fx_map.loc[
    "cloud_services", "fx_translation_effect_vnd"
]) == 2615000

assert int(
    fx_by_category["spend_effect_vnd"].sum()
) == 18750000

assert int(
    fx_by_category["fx_translation_effect_vnd"].sum()
) == 10225000

assert int(
    fx_by_category["cost_variance_vnd"].sum()
) == 28975000

print(fx_by_category.to_string(index=False))
~~~

### 21.3. Constant-currency view kiểm tay

Ở tỷ giá budget cố định:

- Marketing actual USD 14.200 ×25.000 = **355,000 triệu VND**, so budget **337,500 triệu** → **+17,500 triệu**.
- Cloud actual USD 4.850 ×25.000 = **121,250 triệu VND**, so budget **120,000 triệu** → **+1,250 triệu**.
- **Actual USD-cost quy cùng budget FX** = **476,250 triệu VND**.
- **Budget USD-cost** = **457,500 triệu VND**.
- **Spend effect** = **+18,750 triệu VND**.

Nhưng actual USD-cost khi dùng rates actual của từng tháng là **486,475 triệu VND**, cao hơn constant-currency 476,250 triệu đúng **10,225 triệu VND** theo quy ước FX effect.

**Đừng gọi 10,225 triệu là “FX loss realized trong báo cáo tài chính”** nếu chưa biết treatment của hedges, payables và revaluation. Đây là **translation decomposition của chi phí dùng trong báo cáo so budget**, không mặc định là dòng gain/loss riêng của sổ cái.

## 22. Những bài kiểm sai dữ liệu nên thử có chủ đích

### 22.1. Thiếu một tháng cloud là lỗi completeness, không phải tiết kiệm

~~~python
actual_missing = actual.loc[
    ~(
        actual["period"].eq("2026-11")
        & actual["category"].eq("cloud_services")
    )
].copy()

test_actual_cell = (
    actual_missing.groupby(
        ["period", "category"],
        as_index=False
    )["amount_vnd"].sum()
)

coverage = expected_grid.merge(
    test_actual_cell,
    on=["period", "category"],
    how="left",
    indicator=True,
)

assert len(coverage) == 15

missing_cells = coverage.loc[
    coverage["_merge"].ne("both"),
    ["period", "category"]
]

assert missing_cells.to_dict("records") == [
    {
        "period": "2026-11",
        "category": "cloud_services",
    }
]

print("Missing cells need investigation:")
print(missing_cells.to_string(index=False))
~~~

Nếu lặng lẽ `fillna(0)`, cloud actual tháng 11 từ **45,900 triệu VND** thành 0, khiến báo cáo giả tạo **tiết kiệm 45,900 triệu** so với raw actual và làm contribution kỳ đó sai. Dữ liệu đầy đủ được xác định bởi **presence + close/source QA**, không phải chỉ vì một bảng `groupby` trả về một số.

### 22.2. Unmapped account code phải được báo lỗi

~~~python
bad_actual = actual.copy()

bad_actual.loc[
    bad_actual.index[0],
    "account_code",
] = "NEW_UNKNOWN_CODE"

bad_actual["category_test"] = (
    bad_actual["account_code"].map(
        ACTUAL_ACCOUNT_MAP
    )
)

assert bad_actual[
    "category_test"
].isna().sum() == 1

# Không tự mặc định "other" rồi bỏ số tiền.
print(
    "Unmapped codes:",
    bad_actual.loc[
        bad_actual["category_test"].isna(),
        "account_code",
    ].tolist()
)
~~~

Trong production, có thể có account code mới **hợp lệ**. Giải pháp là bổ sung mapping có phê duyệt và hiệu lực thời gian; không sửa amount hoặc gán vào category thuận tiện để cải thiện variance.

### 22.3. Sai đơn vị triệu VND/VND

Một bản ghi budget cost 112.500.000 VND nhưng trong file được ghi `112.5` với cột `amount_vnd` là lỗi **gấp 1.000.000 lần**. Kiểm:

- Data dictionary định nghĩa currency/unit bắt buộc.
- Order of magnitude theo lịch sử/range hợp lý.
- Tính consistent tổng source-to-target và vendor invoices.
- Không chỉ `amount>=0`, vì 112.5 cũng không âm nhưng sai đơn vị.
- Khi có số thập phân, dtype/Decimal conversion cùng metadata.

### 22.4. Currency mapping sai có thể tạo “FX variance” giả

Nếu actual cost marketing đã được ledger lưu bằng VND **120.790.000**, nhưng `currency` vẫn bị gắn nhãn USD, code sẽ nhân thêm **25.700** và tạo giá trị vô lý. Một FX bridge đẹp về mặt số học cũng có thể sai nếu currency/source contract sai. Cần đối soát **native amount, functional amount, fx rate và accounting treatment** với nguồn được phê duyệt.

## 23. SQL PostgreSQL: cùng kỳ, danh mục và tỷ giá

Các tên bảng dưới đây hoàn toàn **giả định để hướng dẫn**:

- `finance.budget_lines`: `period, account_code, currency, amount_native, budget_version`.
- `finance.actual_lines`: `period, account_code, currency, amount_native, close_version, is_closed`.
- `finance.account_category_map`: `source_type, account_code, category_id, mapping_version`.
- `finance.fx_rates`: `period, scenario, currency, vnd_per_currency, rate_version`.

Nguyên tắc: **map account codes trước**, **FX từng native row trước**, rồi **group period/category**, sau đó dùng **grid** kiểm coverage. Query minh họa không thay thế finance close/reconciliation, tax accounting hay source governance.

### 23.1. Truy vấn chuẩn hóa

~~~sql
WITH month_dim(period) AS (
    VALUES
      ('2026-09'),
      ('2026-10'),
      ('2026-11')
),
category_dim(category_id, contribution_sign) AS (
    VALUES
      ('net_revenue',       1),
      ('direct_cost',      -1),
      ('paid_marketing',   -1),
      ('customer_support', -1),
      ('cloud_services',   -1)
),
grid AS (
    SELECT m.period, c.category_id,
           c.contribution_sign
    FROM month_dim m
    CROSS JOIN category_dim c
),
native_rows AS (
    SELECT
        'budget'::text AS scenario,
        b.period,
        b.account_code,
        b.currency,
        b.amount_native
    FROM finance.budget_lines b
    WHERE b.budget_version = 'FY26_H2_APPROVED_V1'
      AND b.period IN ('2026-09','2026-10','2026-11')

    UNION ALL

    SELECT
        'actual'::text AS scenario,
        a.period,
        a.account_code,
        a.currency,
        a.amount_native
    FROM finance.actual_lines a
    WHERE a.close_version = 'CLOSE_2026_12_05'
      AND a.is_closed IS TRUE
      AND a.period IN ('2026-09','2026-10','2026-11')
),
mapped AS (
    SELECT
        n.*,
        mp.category_id
    FROM native_rows n
    LEFT JOIN finance.account_category_map mp
      ON mp.source_type = n.scenario
     AND mp.account_code = n.account_code
     AND mp.mapping_version = 'CATMAP_V1'
),
translated AS (
    SELECT
        m.*,
        CASE
          WHEN m.currency = 'VND' THEN
            m.amount_native::numeric
          WHEN m.currency = 'USD'
           AND fx.vnd_per_currency IS NOT NULL THEN
            m.amount_native::numeric
            * fx.vnd_per_currency::numeric
          ELSE NULL::numeric
        END AS amount_vnd
    FROM mapped m
    LEFT JOIN finance.fx_rates fx
      ON fx.period = m.period
     AND fx.scenario = m.scenario
     AND fx.currency = m.currency
     AND fx.rate_version = 'FX_POLICY_V1'
),
by_cell AS (
    SELECT
        scenario,
        period,
        category_id,
        SUM(amount_vnd) AS amount_vnd,
        COUNT(*) AS source_rows,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NULL
        ) AS missing_translation_rows
    FROM translated
    GROUP BY scenario, period, category_id
),
budget_cell AS (
    SELECT *
    FROM by_cell
    WHERE scenario = 'budget'
),
actual_cell AS (
    SELECT *
    FROM by_cell
    WHERE scenario = 'actual'
),
aligned AS (
    SELECT
        g.period,
        g.category_id,
        g.contribution_sign,
        b.amount_vnd AS budget_vnd,
        a.amount_vnd AS actual_vnd,
        b.source_rows AS budget_source_rows,
        a.source_rows AS actual_source_rows,
        b.missing_translation_rows AS budget_fx_missing,
        a.missing_translation_rows AS actual_fx_missing
    FROM grid g
    LEFT JOIN budget_cell b
      ON b.period = g.period
     AND b.category_id = g.category_id
    LEFT JOIN actual_cell a
      ON a.period = g.period
     AND a.category_id = g.category_id
)
SELECT
    period,
    category_id,
    budget_vnd,
    actual_vnd,
    actual_vnd-budget_vnd AS raw_variance_vnd,
    contribution_sign*(actual_vnd-budget_vnd)
        AS profit_impact_vnd,
    100*(actual_vnd-budget_vnd)
        / NULLIF(ABS(budget_vnd),0)
        AS raw_variance_pct,
    budget_source_rows,
    actual_source_rows,
    budget_fx_missing,
    actual_fx_missing
FROM aligned
ORDER BY period, category_id;
~~~

Để dùng query an toàn trong production, cần **hai bước QA ngoài truy vấn cuối**:

1. Trong `mapped`, phải xác minh **mọi native row** có `category_id`, mapping **không tạo duplicate**. Một account trùng mapping có thể nhân đôi amount ngay cả khi `SUM` chạy không báo lỗi.
2. Trong `translated`, kiểm **mọi row** có `amount_vnd` không NULL; nếu thiếu FX rate, `SUM` có thể bỏ qua NULL và **vẫn trả số** trông hợp lệ. Không được bỏ qua `missing_translation_rows>0`.

**Quan trọng với category mới:** bảng `grid` chỉ chứa **năm category dự kiến**. Nếu source có category ngoài danh sách, query hiển thị có thể **không hiện** mà không báo lỗi. Phải kiểm set difference giữa `by_cell` và `grid` trước khi xem bảng final; nếu phát sinh dòng mới, cần mapping và policy đưa nó vào phạm vi đúng.

### 23.2. Bảng totals để đối soát bằng SQL

Khi đã có một view/materialization hợp lệ từ SELECT trên, giả định tên `finance.actual_budget_aligned_v1`:

~~~sql
SELECT
    period,
    SUM(
        contribution_sign*budget_vnd
    ) AS contribution_budget_vnd,
    SUM(
        contribution_sign*actual_vnd
    ) AS contribution_actual_vnd,
    SUM(profit_impact_vnd) AS impact_sum_vnd
FROM finance.actual_budget_aligned_v1
GROUP BY period
ORDER BY period;
~~~

Tổng kỳ phải đối soát với **bảng sổ cái/budget header có cùng scope**. Chú ý view ở đây chỉ gồm năm danh mục của case; nếu sổ cái có khoản khác ngoài phạm vi thì **không được kết luận là total company P&L**.

### 23.3. Kiểm duplicate mapping trong SQL

~~~sql
SELECT
    source_type,
    account_code,
    mapping_version,
    COUNT(*) AS n
FROM finance.account_category_map
WHERE mapping_version = 'CATMAP_V1'
GROUP BY 1,2,3
HAVING COUNT(*) <> 1;
~~~

Truy vấn kiểm duplicate là một phần của validation, nhưng không đủ kiểm **account mới chưa được map**; cần truy vấn riêng lấy mọi `native_rows` không có mapping, và xác minh **effective dates** nếu mapping được dùng theo thời gian.

## 24. Thực hành với missing và zero đúng nghĩa

Để hiểu vì sao sự hiện diện của cell quan trọng, tưởng tượng cùng một tháng, cùng category:

| Trạng thái nguồn | Budget | Actual | Diễn giải |
|---|---:|---:|---|
| Có row actual đúng giá trị 0 | 10 triệu | 0 | **Không có phát sinh đã được xác nhận**, variance cost F +10 triệu |
| Không có row actual, chưa chốt nguồn | 10 triệu | NULL | **Chưa biết**, không thể gọi tiết kiệm |
| Có row actual nhưng currency/FX thiếu | 10 triệu | NULL | **Lỗi quy đổi**, chưa đủ so |
| Có row actual nhưng taxonomy chưa map | 10 triệu | Unknown category | **Lỗi mapping**, không bỏ dòng |
| Có row actual với cost điều chỉnh âm | 10 triệu | −1 triệu (net) | Cần policy reversal/credit; không ép thành 0 |

Bộ dữ liệu chính chỉ có số dương để minh họa. Trong ledger thật, actual có **credit notes, reversals, reclassification và net negative costs** hợp lệ. Không áp `amount >=0` lên sổ cái production rồi xóa các dòng âm; phải chuẩn hóa **debit/credit signs, natural balances** và transaction types. Bài dùng `positive costs, positive revenue` và `CATEGORY_SIGN` là **schema contract riêng của ví dụ**, không phải quy tắc accounting chung.

## 25. Data QA: những điều kiện phải PASS trước khi đánh giá variance

| Tầng | Quy tắc kiểm | Nếu không đạt |
|---|---|---|
| Period | Calendar/fiscal period giống nhau, closed status | Chưa so variance |
| Snapshot | Actual cutoff đủ và budget approved version cố định | Không so bản chưa trưởng thành |
| Entity | Cùng pháp nhân, cost center, region và consolidation scope | So khác population |
| Basis | Revenue recognition và expense accrual nhất quán | Lệch timing giả |
| Currency | Currency code, native vs functional, FX rate theo policy | Trộn USD/VND |
| Unit | VND vs triệu VND không nhầm | Sai gấp 1 triệu lần |
| FX | Rate đúng scenario/period, không missing, không double-convert | FX bridge không tin cậy |
| Account map | Mọi mã được map đúng một category theo version | Mất hoặc nhân amount |
| Category scope | Revenue/cost scope có chủ sở hữu phê duyệt | Contribution không có nghĩa |
| ID granularity | Không duplicated ledger transaction/journal | Double count |
| Adjustments | Credits, accruals, reversals và backfills đúng kỳ | Chênh giả |
| Zero vs missing | Source xác nhận 0 khác NULL | “Savings” giả |
| Numerator | Revenue net of refunds/discounts đúng contract | Margin sai |
| Denominator | Bookings cùng cohort/recognition scope | Per-booking sai |
| Reconciliation | Tổng category bằng source, tổng monthly profit bridge khớp | Không công bố |
| Audit | Có source ID, budget version, mapping/FX versions | Không tái lập |
| Data privacy | Truy cập theo quyền, aggregate có minimum cell size | Rò thông tin |

### 25.1. Golden reconciliations cần ghi vào pipeline

Trong ví dụ, các **assertion số nguyên VND** là:

\[
\sum_t R^B_t=3.300.000.000,\quad
\sum_t R^A_t=3.430.000.000.
\]

\[
\sum_t C^B_t=2.587.500.000,\quad
\sum_t C^A_t=2.690.475.000.
\]

\[
\sum_t P^B_t=712.500.000,\quad
\sum_t P^A_t=739.525.000.
\]

\[
\sum_c impact_c=P^A-P^B=\boxed{27.025.000}.
\]

Với USD costs:

\[
\sum (\mathrm{spendEffect}+\mathrm{FXEffect})
=\boxed{28.975.000}.
\]

Với revenue:

\[
\sum (\mathrm{volumeEffect}+\mathrm{yieldEffect})
=\boxed{130.000.000}.
\]

Tổng các bridge đúng **không thay được** việc kiểm source completeness, nhưng giúp nhanh chóng phát hiện lỗi công thức/join/đơn vị.

### 25.2. Ngưỡng materiality không phải phép sửa số

Một công ty có thể đặt rule “cần điều tra nếu cost variance >10 triệu hoặc >5%” để **ưu tiên thời gian**. Nhưng:

- Khoản 9,9 triệu có thể là trọng yếu nếu liên quan policy hoặc gian lận.
- Một khoản 0,5% có thể ảnh hưởng lớn nếu base hàng tỷ.
- Dấu F/U là logic toán, không phải severity.
- Không được sửa/loại trừ variance nhỏ để ép tổng về 0.
- Chọn threshold sau khi thấy data có thể làm báo cáo thiên lệch.
- Nên có rule riêng cho source errors, missing FX/mapping, ledger close và bất biến; **lỗi data contract cần được xử lý dù amount nhỏ**.

## 26. Cùng kỳ kế toán nhưng khác recognition basis vẫn sai

Một báo cáo có thể **cùng nhãn “tháng 10”** nhưng không cùng nội dung:

| Nguồn | Sự kiện ghi vào tháng 10 | Có so trực tiếp không? |
|---|---|---|
| Budget theo ngày đặt thuê | Booking xác nhận trong tháng | Chỉ nếu actual có cùng event definition |
| Actual theo kỳ cung cấp dịch vụ | Giá trị dịch vụ đã thực hiện trong tháng | **Không** so trực tiếp với budget booking nếu thuê qua nhiều tháng |
| Actual theo ngày thanh toán | Cash/settlement trong tháng | **Không** tự bằng recognized revenue |
| Actual theo ngày hóa đơn nhà cung cấp | Invoice nhận trong tháng | Cần kiểm accrual/consumption period |
| Budget calendar month | 01/10→01/11 | Không tự tương đương fiscal 4-4-5 |
| Actual fiscal period | Một kỳ 4 hoặc 5 tuần | Cần period mapping/normalization |

### 26.1. Ví dụ dịch chi phí sang kỳ khác

Giả sử một khoản cloud **15 triệu VND** thực sự phục vụ tháng 10, nhưng nhà cung cấp gửi invoice vào tháng 11. Nếu budget/actual theo **accrual basis**, có thể cần:

- Ghi ước tính chi phí tháng 10 theo policy.
- Khi hóa đơn đến, ghi reversal/adjustment phù hợp.
- Đảm bảo số tiền **không được ghi đủ cả tháng 10 và tháng 11**.
- Lưu journal IDs, service period, period posted và reconciliation version.

Nếu không làm, tháng 10 báo **tiết kiệm 15 triệu giả**, tháng 11 báo **vượt 15 triệu giả**, trong khi **tổng hai tháng không đổi**. Khi đánh giá chủ sở hữu chi phí theo tháng, lỗi timing có thể quan trọng dù tổng quý cân.

Đây là **tình huống độc lập** với bộ 3 tháng chính, không thêm 15 triệu vào bất cứ tổng ở mục 9.

### 26.2. 4-4-5 calendar và năm tài chính

Một công ty có thể dùng kỳ “tháng tài chính” gồm 4 tuần, 4 tuần, 5 tuần. Khi đó:

- Tên `2026-10` trong data warehouse chưa chắc là calendar October.
- Phải join qua **fiscal_period_key** và version của fiscal calendar.
- Nếu có 53rd week, kỳ năm trước cần quy tắc so sánh.
- Doanh thu theo ngày nên được gán bằng **date dimension**, không so tháng calendar với fiscal month cùng tên.

Bài minh họa dùng calendar months, nhưng điều kiện “cùng kỳ” là **cùng tập ngày/kỳ kế toán**, không chỉ cùng chuỗi YYYY-MM.

## 27. Giữ ngân sách gốc và forecast mới song song

### 27.1. Một tình huống độc lập về forecast revision

Giả sử khi nhìn giữa tháng 9, finance cập nhật forecast chi marketing tháng 10 thành **4.700 USD** tại tỷ giá forecast giả định **25.000 VND/USD**, tương ứng **117,500 triệu VND**. Ngân sách đã duyệt ban đầu vẫn là **4.500 USD =112,500 triệu VND**. Actual tháng 10 là **120,790 triệu**.

| Baseline cho October marketing | Budget/forecast | Actual | Raw variance cost |
|---|---:|---:|---:|
| **Approved budget gốc** | **112,500 triệu** | 120,790 triệu | **+8,290 triệu** |
| **Revised forecast giả định** | **117,500 triệu** | 120,790 triệu | **+3,290 triệu** |

Hai variance đều có nghĩa nhưng trả lời **hai câu hỏi khác nhau**:

- **+8,290** là mức vượt **kế hoạch đã duyệt**.
- **+3,290** là mức vượt **forecast đã cập nhật**.

Trong tình huống này, revised forecast đã dự kiến đúng **lượng USD 4.700**, nên chên +3,290 chỉ còn là FX translation theo giả định rate forecast. Nhưng không nói FX thực sự “gây +3,290” nếu có hedge, invoice timing, thực tế giá USD thay đổi hoặc accounting treatment khác. Đây là **phân rã được quy ước**, không là tác động nhân quả.

**Không đưa revised forecast này vào bảng tổng case chính**; bảng 9–11/2026 vẫn dùng `FY26_H2_APPROVED_V1`.

### 27.2. Versioning phải trả lời được

- Ai phê duyệt budget, phiên bản nào?
- Được freeze vào ngày nào? Có thay đổi scope vào tháng mấy?
- Actual đóng sổ ngày nào, có backfill/reopen không?
- Forecast dùng thông tin thực tế đến cutoff nào?
- Mapping và FX assumptions có thay đổi giữa bản?
- Khi đổi accounting policy, có restatement cả hai bên không?
- Dashboard đang so actual với **approved budget**, **latest forecast** hay **prior year**?

Nếu chỉ có cột `budget_amount` bị overwrite, không thể tái lập variance lịch sử.

## 28. Unit economics: tổng tăng nhưng chi phí trên đơn cũng có thể tăng

### 28.1. Kết quả theo một booking đủ điều kiện

Trong bộ chính, dùng các tổng đã đối soát:

| Khoản theo booking | Budget (VND/booking) | Actual (VND/booking) | Actual−Budget |
|---|---:|---:|---:|
| Revenue ròng | 100.000,00 | **101.780,42** | **+1.780,42** |
| Direct cost | 59.090,91 | **59.940,65** | **+849,74** |
| Paid marketing | 10.227,27 | **10.759,94** | **+532,67** |
| Support | 5.454,55 | **5.459,94** | **+5,40** |
| Cloud | 3.636,36 | **3.675,52** | **+39,16** |
| **Contribution** | **21.590,91** | **21.944,36** | **+353,45** |

**Đơn vị các dòng là VND trên 1 booking**. Các tỷ lệ này lấy **tổng 3 tháng chia tổng bookings**, không dùng trung bình tháng không trọng số. Do hiện thị 2 chữ số thập phân, các chênh sau làm tròn có thể lệch 0,01 VND; sổ tính toán vẫn phải dùng số nguyên ở mức tổng.

Một câu diễn giải đủ điều kiện:

> “Trong phạm vi mô phỏng đã khóa, revenue ròng/booking tăng khoảng 1.780 VND; tổng chi phí liệt kê/booking cũng tăng, nên contribution/booking chỉ tăng khoảng 353 VND. Không có cơ sở để nói CAC, LTV hay lợi nhuận biên của mỗi booking tăng đúng mức này.”

### 28.2. Không gọi chi phí marketing/booking là CAC

Chi phí marketing 362,610 triệu VND / 33.700 bookings ≈ **10.759,94 VND/booking** trong phạm vi case. Nhưng:

- Bookings có thể đến từ khách cũ, organic, referral hoặc paid.
- Marketing spend có thể tạo tác động dài hơn một tháng.
- Một khách có thể đặt nhiều booking.
- Khoản chi có thể là brand/retention, không chỉ acquisition.
- Không có dữ liệu số **khách hàng mới được thu hút gia tăng**.

Vậy chỉ được gọi **paid marketing allocated per eligible booking theo phạm vi tổng**, không tự gọi là “CAC thực tế”. CAC cần denominator và cost scope phù hợp; **incremental CAC** cần thiết kế đo causal lift.

### 28.3. Margin và tiền tuyệt đối có thể chuyển động trái chiều

Budget contribution margin ≈21,5909%; actual ≈21,5605% (**−0,0304 pp**). Trong khi đó:

- Booking count tăng **700** (**+2,12% tương đối**).
- Revenue tăng **130 triệu**.
- Contribution tuyệt đối tăng **27,025 triệu**.
- Contribution/booking tăng **353,45 VND**.

Bốn phát biểu này **không mâu thuẫn**; chúng dùng **mẫu số khác nhau**. Không chọn một chỉ số thuận lợi rồi tuyên bố toàn bộ unit economics tốt hơn mà bỏ các ràng buộc khác.

## 29. Một dashboard actual-versus-budget có thể điều tra tới nguồn

### 29.1. Khối KPI phải hiển thị

| KPI | Approved budget | Actual | Variance và trạng thái |
|---|---:|---:|---|
| Net revenue | 3.300,000 | 3.430,000 | **+130,000 F** |
| Direct cost | 1.950,000 | 2.020,000 | **−70,000 U** về profit |
| Paid marketing | 337,500 | 362,610 | **−25,110 U** về profit |
| Customer support | 180,000 | 184,000 | **−4,000 U** |
| Cloud services | 120,000 | 123,865 | **−3,865 U** |
| Contribution | **712,500** | **739,525** | **+27,025 F** |
| Contribution margin | **21,5909%** | **21,5605%** | **−0,0304 pp** |
| Booking volume | 33.000 | 33.700 | **+700**, không tự F nếu quality khác |
| Contribution/booking | 21.590,91 VND | 21.944,36 VND | **+353,45 VND** |

*Các khoản tiền không ghi đơn vị riêng ở bảng là triệu VND; F/U đánh giá theo dấu contribution, không phải phán xét toàn bộ hoạt động.*

### 29.2. Bộ lọc dashboard không được phá dữ liệu gốc

Filter có thể gồm:

- Kỳ/tháng và fiscal calendar.
- Scenario: actual/budget/forecast và version.
- Entity/cost center/business line nếu cùng source scope.
- Category/account/vendor.
- Currency native và reporting currency.
- FX policy, actual close status và mapping version.
- Region/sản phẩm nếu plan có grain tương ứng.

**Bẫy:** người dùng chọn một region chỉ có actual mà budget chỉ có mức toàn công ty; nếu dashboard vẫn hiện “region budget 0”, sẽ tạo variance cực lớn giả. Cần hiển thị **“budget chưa được phân bổ theo region”** hoặc sử dụng allocation rule được phê duyệt, không tự gán zero.

### 29.3. Biểu đồ kết quả theo tháng, dữ liệu mô phỏng

~~~python
import matplotlib.pyplot as plt

m_vnd = 1_000_000

fig, ax = plt.subplots(figsize=(9, 5.2))

plot_months = period_report["period"].tolist()

x = np.arange(len(plot_months))
width = .35

ax.bar(
    x-width/2,
    period_report[
        "contribution_budget_vnd"
    ]/m_vnd,
    width=width,
    label="Approved budget",
)

ax.bar(
    x+width/2,
    period_report[
        "contribution_actual_vnd"
    ]/m_vnd,
    width=width,
    label="Actual closed",
)

ax.set_xticks(x, plot_months)
ax.set_ylabel("Contribution (triệu VND)")
ax.set_xlabel("Kỳ kế toán")
ax.set_title(
    "Contribution actual vs approved budget — mô phỏng"
)
ax.legend()
ax.grid(axis="y", alpha=.25)

plt.tight_layout()
plt.show()
~~~

Chú ý: biểu đồ này **để nhìn mức tiền theo tháng**, không chứng minh nguyên nhân. Trục Y cần ghi **triệu VND**, không gắn giá trị 739,525 triệu với dấu "$". Bảng variance/bridge cần nằm cạnh chart, để nhận biết contribution tăng do **revenue vượt budget** nhưng **chi phí cũng vượt**.

### 29.4. Biểu đồ đóng góp category vào variance

~~~python
bridge = category_report.sort_values(
    "profit_impact_vnd",
    ascending=False,
)

fig, ax = plt.subplots(figsize=(9, 5.2))

ax.barh(
    bridge["category"],
    bridge["profit_impact_vnd"]/m_vnd,
)

ax.axvline(0, linestyle="--")
ax.set_xlabel(
    "Profit impact actual−budget (triệu VND)"
)
ax.set_title(
    "Các khoản giải thích chênh contribution — mô phỏng"
)
ax.grid(axis="x", alpha=.25)

plt.tight_layout()
plt.show()
~~~

Đây là **cầu nối số học** từ số hạch toán sang chênh contribution, không phải đồ thị “tác động nhân quả” của từng khoản chi đến booking. Nó chỉ đúng cho **năm category theo scope**; không ngầm suy lợi nhuận toàn doanh nghiệp.

## 30. Đọc điều gì trước khi đưa ra quyết định cắt hoặc tăng ngân sách?

### 30.1. Quy trình gợi ý

1. **Xác thực báo cáo**: kỳ, recognition basis, rate, category mapping, closed status và nguồn dữ liệu.
2. **Xác định magnitude**: actual−budget theo VND và % trên budget, không nhìn mỗi màu F/U.
3. **Chia theo thời gian**: tháng nào kéo tổng, có khoản bị ghi lệch kỳ không?
4. **Tách giả thuyết số học**: revenue volume/yield; USD spend/FX; cost/unit.
5. **Tìm driver trong source**: transaction/vendor/campaign/booking category; dữ liệu plan có đủ chi tiết tương ứng không?
6. **Đánh giá business outcome**: confirmed bookings, margin, refund/cancellation, service quality, long-term value.
7. **Xem controllability**: đội có kiểm soát USD quantity/bid không, FX có hedge, invoice timing nằm ở finance policy?
8. **Đề xuất hành động**: kiểm hợp đồng, tối ưu tiêu thụ cloud, cải thiện paid targeting hoặc sửa accrual nếu có bằng chứng.
9. **Định nghĩa tiêu chí thành công**: cost/booking, quality, contribution, guardrails và review date.
10. **Ghi uncertainty**: kết luận nào đã kiểm, giả thuyết nào cần thí nghiệm, giới hạn số liệu.

### 30.2. Không cắt chi phí chỉ vì cột U

Paid marketing có profit impact **−25,110 triệu**; câu hỏi đúng không phải “cắt ngay 25,110 triệu”, mà là:

- Bao nhiêu do lượng USD spend tăng (**17,500 triệu**) và bao nhiêu do FX (**7,610 triệu**)?
- Quảng cáo có tạo **booking tăng thêm** hay đang mua những bookings sẵn sẽ có?
- Biên lợi nhuận của booking nhờ quảng cáo là bao nhiêu, có churn/refund?
- Có thể điều chỉnh bidding/targeting mà không làm mất contribution từ conversion?
- Một đồng ngân sách biên có mang lại lợi nhuận lớn hơn chi phí biên không?

**Cost over-budget là tín hiệu cần điều tra**, không phải một khuyến nghị cắt tự động. Tương tự, direct cost tăng 70 triệu có thể đi kèm **700 bookings thực tế nhiều hơn budget**, nhưng cần xem đơn giá, product mix và cost intensity trước khi kết luận tốt/xấu.

### 30.3. Một bảng owners/action log đơn giản

| Driver | Mức biến động | Owner giả định | Cần xác minh | Kết luận hiện tại |
|---|---:|---|---|---|
| Revenue vượt budget | +130 triệu F | Product/Finance | Booking cohort, revenue yield, refunds | Phân rã +70 volume/+60 yield |
| Direct cost vượt budget | −70 triệu U | Operations/Finance | Cost per comparable booking, vendors | Chưa biết nguyên nhân |
| Marketing vượt budget | −25,110 triệu U | Marketing/Finance | Spend USD/FX, incremental booking | Đã tách số học 17,500/7,610 |
| Support vượt budget | −4 triệu U | Support/Finance | Tickets, SLA, staffing, accrual | Cần kiểm |
| Cloud vượt budget | −3,865 triệu U | Engineering/Finance | Resource usage, FX, reserved capacity | Đã tách số học 1,250/2,615 |

Một owner nên được phân công để **giải thích và xử lý**, không tự bị coi là gây lỗi chỉ vì danh mục có U.

## 31. Sai lầm suy luận nhân quả từ variance

### 31.1. Phép đối chiếu không có counterfactual

Actual khác budget có thể do nhu cầu thị trường, giá và danh mục, mùa vụ, đối thủ, chất lượng nguồn cung, chiến dịch/bid, FX, vendor invoices, cash/accrual timing hoặc một giả định kế hoạch ban đầu quá lạc quan. **Variance là khoảng cách giữa hai con số mô tả, không tự là tác động của một quyết định.** Ngân sách không phải nhóm đối chứng ngẫu nhiên.

Sai:

> “Do nhóm marketing chi vượt 25,110 triệu nên revenue tăng 130 triệu và contribution tăng 27,025 triệu.”

Không có dữ liệu để suy **marketing gây ra tăng revenue**. Mức revenue vượt kế hoạch có thể đến từ booking organic hoặc chương trình cũ, trong khi paid marketing tăng không hiệu quả.

Phiên bản đúng:

> “Theo phạm vi báo cáo mô phỏng, paid marketing vượt ngân sách 25,110 triệu VND sau quy đổi và revenue vượt 130 triệu VND. Đây là hai biến động đồng thời; cần phân tích incrementality/attribution và kiểm revenue recognition trước khi khẳng định quan hệ nhân quả.”

### 31.2. Nếu muốn đo tác động một thay đổi chi tiêu

Một A/B hoặc geo-lift study thích hợp có thể:

- Xác định **đối tượng/khu vực eligibility** trước khi can thiệp.
- Randomize mức chi hoặc khả năng exposure nếu hạ tầng và policy cho phép.
- Đo **confirmed bookings, contribution margin, contribution per eligible unit** trong kỳ trưởng thành.
- Theo dõi guardrails như support quality, cancellation, refunds, host/supplier fairness.
- Phân tích ITT theo assignment, quản trị interference/cross-geo spillover.
- Không dùng “budget forecast” làm control trong A/B nếu control thật chưa được đo.
- Báo uncertainty và cost per incremental conversion theo scope.

Nếu không randomize, có thể cân nhắc matched controls, DiD, interrupted time series hoặc synthetic control **chỉ khi giả định nhận dạng và dữ liệu đủ mạnh**. Thay đổi actual-vs-budget đơn thuần không đáp ứng điều kiện nhân quả.

## 32. Mô tả chênh lệch có trách nhiệm: từ dữ kiện tới hành động

Một báo cáo nên tách bốn tầng:

**Tầng 1 — Dữ kiện:** nguồn actual đã chốt, approved budget version, reporting period, reporting currency, category map và scope.

**Tầng 2 — Tính toán:** absolute và percent variance, revenue/cost signs, profit bridge, revenue volume/yield, USD spend/FX effect; tất cả đối soát đúng.

**Tầng 3 — Giả thuyết:** demand, pricing, marketing, FX, vendor invoices, volume/mix, recognition timing.

**Tầng 4 — Hành động:** owner, dữ liệu cần xác minh, ưu tiên kiểm, thử nghiệm có guardrails, tiêu chí đánh giá sau thay đổi.

### 32.1. Memo mẫu

> Trong ba tháng **9–11/2026** của bộ dữ liệu **mô phỏng**, chúng tôi đối chiếu actual đã đóng sổ với ngân sách **FY26_H2_APPROVED_V1** trên cùng kỳ và năm danh mục chuẩn, quy về **triệu VND**. Net revenue actual là **3.430,000 triệu** so với ngân sách **3.300,000 triệu** (**+130,000 triệu**), còn tổng chi phí liệt kê là **2.690,475 triệu** so với **2.587,500 triệu** (**+102,975 triệu**). Vì vậy, contribution actual **739,525 triệu**, cao hơn budget **712,500 triệu** đúng **27,025 triệu VND**. Revenue vượt ngân sách được phân rã thành **+70 triệu** do booking volume và **+60 triệu** do realized revenue/booking theo quy ước của case. Hai khoản marketing/cloud bằng USD vượt **28,975 triệu VND**, trong đó **18,750 triệu** theo lượng USD ở FX budget và **10,225 triệu** theo FX translation. Tháng 9 contribution dưới budget **40,280 triệu**, cần kiểm source/cutoff và driver vận hành dù tổng ba tháng thuận lợi. Các phép phân rã không chứng minh quan hệ nhân quả; cần kiểm vendor/campaign/booking quality và không gọi contribution trong scope là **lãi ròng toàn công ty**.

## 33. Những sai lầm thường gặp

| Sai lầm | Vì sao sai/rủi ro | Cách sửa |
|---|---|---|
| Actual tới 15/12 so budget cả tháng | Partial ≠ full | MTD phasing hoặc đợi close |
| Fiscal month so calendar month | Khác tập ngày | Fiscal calendar key |
| Revenue cash so budget accrual | Khác recognition basis | Restate cùng basis |
| Dùng created_at thay posting period | Sai timing | Accounting date contract |
| Invoice tháng 11 thuộc dịch vụ tháng 10 | Chênh giả giữa kỳ | Accrual/reversal |
| Actual chưa close | Backfill thay số | Snapshot/settlement |
| Forecast mới thay approved budget | Xóa baseline | Version/effective date |
| Cộng USD với VND | Không cùng currency | Convert theo rate đã duyệt |
| 120,79 triệu coi như 120,79 VND | Sai ×1.000.000 | Unit metadata |
| Functional VND bị nhân FX lần nữa | Double conversion | Xác định authoritative amount |
| Lấy FX spot tùy ý cho accounting | Policy không nhất quán | Approved FX rate/rule |
| Nhập FX rate tháng khác | Bridge sai | Join month+scenario+currency |
| Gọi FX translation là realized FX loss | Khác accounting treatment | Đặt đúng tên |
| Join hai bên bằng source account_code | Không match | Canonical category map |
| Account mới tự gán "other" rồi loại | Mất chi phí | Alert unmapped |
| Mapping một-nhiều ngoài ý muốn | Fanout amount | Unique/effective-date QA |
| INNER JOIN budget với actual | Mất missing cells | Expected grid + coverage QA |
| Fill missing actual=0 | Savings giả | Xác minh zero |
| SUM bỏ NULL FX | Tổng nhìn có vẻ hợp lệ | Count missing translations |
| Category mới ngoài grid bị bỏ | Scope rò | Set-difference check |
| Cost A−B dương gọi F | Ngược dấu kinh tế | sign×(A−B) |
| Budget=0 ghi variance 100% | Undefined | N/A, absolute variance |
| Trung bình % variance category | Mẫu số khác | Tổng từ số gốc |
| Tổng kỳ F che một tháng U | Bù trừ | Drill down by period |
| Line-level SUM header amount | Double count | Grain contract |
| Tổng khớp nên bỏ mapping QA | Category có thể bù trừ | Per-key reconciliation |
| Contribution gọi lãi ròng | Chưa đủ scope | Định nghĩa thành phần |
| Gộp mọi cost vào COGS | Gross margin sai | Classification rule |
| Contribution/booking gọi marginal profit | Average ≠ marginal | Incremental cost analysis |
| Marketing/bookings gọi CAC | Không phải new customers | Denominator phù hợp |
| Bookings không khớp revenue cohort | Unit metric vô nghĩa | Recognition matching |
| AVG monthly margin% | Trọng số revenue khác | SUM(contribution)/SUM(revenue) |
| Yield effect gọi price effect | Có mix/coupon/tenure | Kiểm driver |
| Cost vượt budget quy cho người vận hành | Có volume/FX/timing | Review drivers |
| Revenue vượt budget được quy cho marketing | Không có control | Lift/experiment |
| Cắt mọi khoản U tự động | Có thể hại chất lượng | Marginal value & guardrails |
| Không lưu FX/mapping/budget versions | Không reproducible | Audit metadata |
| Dashboard lọc region budget không có | Budget region bị giả 0 | N/A hoặc allocation approved |

## 34. Bài tập thực hành

### Đề bài

Dùng **đúng bộ mô phỏng ba tháng 9–11/2026, năm danh mục** ở mục 7. Nếu câu hỏi nêu tình huống độc lập (partial month, revised forecast, missing cloud), **không cộng số đó vào bộ dữ liệu chính**. Với bài toán số, ghi rõ **đơn vị, kỳ, scenario và numerator/denominator**.

1. Nêu sáu yếu tố cần khớp trước khi so actual với budget.
2. Phân biệt approved budget, rolling forecast và actual closed.
3. Vì sao actual 01–15/12 không được so trực tiếp với budget 01–31/12?
4. Thế nào là cùng recognition basis? Cho ví dụ cash và accrual.
5. Actual fiscal 4-4-5 còn budget calendar month, cần khóa mapping nào?
6. Trong case, các tháng và ngày chốt actual/budget là gì?
7. Nêu năm category chuẩn và cách chúng tham gia contribution.
8. Vì sao `B_ADS` không thể join trực tiếp `6200_MKT` bằng account_code?
9. Nếu một actual account mới không có mapping, có nên tự coi amount=0 không?
10. Marketing actual tháng 10 **4.700 USD** ở rate **25.700** là bao nhiêu VND?
11. Marketing budget tháng 10 **4.500 USD** ở rate **25.000** là bao nhiêu VND?
12. Tính chênh chi phí marketing tháng 10 bằng VND và triệu VND.
13. Cloud budget/actual tháng 9 quy VND bao nhiêu và raw cost variance?
14. Nêu budget/actual net revenue của 9, 10 và 11.
15. Tính tổng revenue ba tháng và raw revenue variance.
16. Tính tổng direct cost budget/actual và profit impact.
17. Tính tổng marketing và cloud actual/budget sau quy đổi.
18. Tính tổng support budget/actual và profit impact.
19. Tính total costs budget/actual gồm bốn cost categories.
20. Tính contribution budget và contribution actual toàn giai đoạn.
21. Đối soát profit bridge theo năm categories.
22. Vì sao cost actual−budget dương thường bất lợi cho contribution?
23. Với budget cost=0 và actual dương, variance % tính thế nào?
24. Tính revenue variance % và costs variance % của ba tháng.
25. Tính contribution variance % so với budget.
26. Tính monthly contribution budget/actual và variance tháng 9.
27. Tính monthly contribution budget/actual và variance tháng 10.
28. Tính monthly contribution budget/actual và variance tháng 11.
29. Vì sao tổng ba tháng F vẫn có thể có tháng 9 U?
30. Tính contribution margin budget/actual và chênh theo pp.
31. Tính revenue/booking budget/actual ở cấp ba tháng.
32. Tính contribution/booking budget/actual và chênh VND.
33. Vì sao không AVG ba monthly margins thành margin tổng?
34. Dùng budget yield 100.000 VND/booking, phân rã revenue variance volume/yield.
35. Tính volume effect và yield effect riêng cho tháng 10.
36. Vì sao yield effect không đồng nghĩa tăng giá gây doanh thu?
37. Viết công thức phân rã USD cost thành spend và FX effects.
38. Tính marketing spend effect và FX effect tháng 10.
39. Tính marketing spend effect và FX effect cả ba tháng.
40. Tính cloud spend effect và FX effect cả ba tháng.
41. Tính tổng FX effect của hai USD categories.
42. Ở budget FX, actual USD cost tương ứng bao nhiêu triệu VND?
43. Vì sao FX translation effect không tự là realized FX gain/loss?
44. Nếu thiếu actual cloud tháng 11, tại sao không điền zero? Sai bao nhiêu triệu VND?
45. Nếu actual đã VND nhưng lại nhân thêm 25.700, đây là lỗi gì?
46. Trong SQL, tại sao INNER JOIN có thể che missing category?
47. Vì sao SUM(amount_vnd) có thể che thiếu FX rate khi một vài rows NULL?
48. Với revised forecast tháng 10 riêng, variance marketing so approved và forecast khác nhau thế nào?
49. Vì sao cost/booking hoặc marketing/booking không tự là marginal cost/CAC?
50. Viết memo 6–8 câu nêu tổng, profit bridge, FX, giới hạn và hành động.

## 35. Gợi ý tự đối chiếu và đáp án

Phần này tách khỏi đề bài để người học **tự tính trước khi đối chiếu**. Mọi giá trị tiền theo bảng tổng chính là **triệu VND**, trừ khi ghi cụ thể VND. Khi hiển thị số có dấu phẩy thập phân, không được hiểu dấu phẩy là phân cách ba chữ số kiểu Anh.

1. **Cùng kỳ kế toán, cùng recognition basis, cùng entity/scope, cùng reporting currency/rate policy, cùng category taxonomy/mapping, cùng budget version và actual snapshot/close status.** Nếu một trường không khớp, việc trừ hai số có thể không có nghĩa.
2. **Approved budget** là kế hoạch được phê duyệt và đóng băng; **rolling forecast** cập nhật dự báo khi có thông tin mới; **actual closed** là phát sinh đã được đối soát và chốt theo policy kỳ. Không dùng forecast mới để bí mật thay baseline approved budget.
3. Actual mới đo **nửa tháng** trong khi budget bao gồm cả tháng; chênh có thể chỉ vì **chưa đủ ngày**. So actual MTD với budget đã phase tới cùng cutoff hoặc chờ full-period close; không tự cho budget tuyến tính theo ngày nếu seasonality khác.
4. Recognition basis là cách xác định **khi nào một giá trị trở thành doanh thu/chi phí của kỳ**. Ví dụ tiền khách thanh toán tháng 10 có thể ghi cash tháng 10, nhưng dịch vụ cung cấp tháng 11 mới được ghi revenue tháng 11 theo policy.
5. Dùng **fiscal_period_key** hoặc date dimension thống nhất, không join chỉ dựa vào nhãn `2026-10`. Kiểm 4-4-5, năm 53 tuần và ranh giới kỳ.
6. Kỳ: **2026-09, 2026-10, 2026-11**, calendar month giờ Việt Nam; approved budget được giả định freeze **25/08/2026**, actual closed **05/12/2026**, report đọc **15/12/2026**.
7. `net_revenue` cộng vào contribution; bốn costs **direct_cost, paid_marketing, customer_support, cloud_services** bị trừ. Contribution không mặc nhiên là lãi ròng.
8. Bởi source code khác nhau dù cùng category: `B_ADS` và `6200_MKT` đều phải map về `paid_marketing` trước khi so.
9. **Không.** Unmapped account là **lỗi coverage/taxonomy**; phải kiểm account và mapping version/effective date. Không thể tự coi số tiền thật bằng zero hoặc tùy tiện đẩy sang “other” rồi bỏ.
10. \(4.700\times25.700=\boxed{120.790.000\text{ VND}}\) = **120,790 triệu VND**.
11. \(4.500\times25.000=\boxed{112.500.000\text{ VND}}\) = **112,500 triệu VND**.
12. \(120.790.000-112.500.000=\boxed{+8.290.000\text{ VND}}\) = **+8,290 triệu VND chi phí**, là **−8,290 triệu profit impact**.
13. Cloud tháng 9 budget \(1.500×25.000=37.500.000\) VND; actual \(1.400×25.400=35.560.000\) VND. Raw cost A−B = **−1.940.000 VND =−1,940 triệu**; profit impact **+1,940 triệu F**.
14. Net revenue theo triệu VND: Sep **1.000,000→980,000**; Oct **1.100,000→1.200,000**; Nov **1.200,000→1.250,000** (budget→actual).
15. Budget revenue **3.300,000 triệu**, actual **3.430,000 triệu**, raw revenue variance **+130,000 triệu VND**.
16. Direct cost budget **1.950,000 triệu**, actual **2.020,000 triệu**; raw cost variance +70,000, **profit impact −70,000 triệu U**.
17. Marketing **337,500→362,610 triệu** (budget→actual); Cloud **120,000→123,865 triệu**. Mỗi số đã quy đổi USD tại rates theo scenario/kỳ.
18. Support **180,000→184,000 triệu**; raw +4,000, profit impact **−4,000 triệu U**.
19. Tổng bốn costs budget \(1.950+337,5+180+120=\boxed{2.587,500\text{ triệu}}\); actual \(2.020+362,61+184+123,865=\boxed{2.690,475\text{ triệu}}\).
20. Budget contribution \(3.300-2.587,5=\boxed{712,500\text{ triệu}}\); actual \(3.430-2.690,475=\boxed{739,525\text{ triệu}}\).
21. Profit bridge \(+130,000-70,000-25,110-4,000-3,865=\boxed{+27,025\text{ triệu}}\); \(712,500+27,025=739,525\).
22. Nếu cost là số dương và contribution tính `revenue−cost`, cost actual vượt budget làm contribution **giảm** so với kỳ vọng: profit impact = **B−A**, nên raw A−B dương là **U**, dù việc chi thêm chưa chắc là quyết định tệ về dài hạn.
23. Khi B=0, \((A-B)/B\) **không định nghĩa**, ghi **N/A** và báo chênh tuyệt đối; không ghi 100%, ∞ hay 0% tùy ý.
24. Revenue variance % \(130/3300×100≈\boxed{+3,94\%}\). Costs variance % \(102,975/2587,5×100≈\boxed{+3,98\%}\).
25. Contribution variance % \(27,025/712,5×100≈\boxed{+3,79\%}\) so approved budget.
26. Sep budget **207,500**, actual **167,220 triệu**, impact **−40,280 triệu U**.
27. Oct budget **237,500**, actual **284,805 triệu**, impact **+47,305 triệu F**.
28. Nov budget **267,500**, actual **287,500 triệu**, impact **+20,000 triệu F**.
29. Tổng ba tháng là \(-40,280+47,305+20,000=\boxed{+27,025}\). Hai tháng F lớn hơn một tháng U; phải điều tra cả biến động bên trong, không chỉ tổng.
30. Margin budget \(712,5/3300≈\boxed{21,5909\%}\); actual \(739,525/3430≈\boxed{21,5605\%}\). Thay đổi **−0,0304 điểm phần trăm**, không phải −0,0304% tương đối.
31. Revenue/booking budget \(3.300.000.000/33.000=\boxed{100.000\text{ VND}}\); actual \(3.430.000.000/33.700≈\boxed{101.780,42\text{ VND}}\).
32. Contribution/booking budget \(712.500.000/33.000≈\boxed{21.590,91}\); actual \(739.525.000/33.700≈\boxed{21.944,36}\); chênh khoảng **+353,45 VND/booking**.
33. Margin tổng là \(\sum contribution/\sum revenue\), tương đương **weighted average theo revenue**, không phải average không trọng số của ba tỷ lệ tháng có revenue khác nhau.
34. Tổng booking actual 33.700 vs budget 33.000, budget yield 100.000 VND/booking: **volume effect \(700×100.000=+70.000.000\) VND**; **yield effect +60.000.000 VND**; cộng **+130 triệu** revenue.
35. Oct booking 11.000→11.700, volume effect \(700×100.000=\boxed{+70\text{ triệu}}\). Doanh thu actual 1.200 triệu so với \(11.700×100.000=1.170\) triệu, yield effect **+30 triệu**. Tổng **+100 triệu**.
36. Yield còn chịu ảnh hưởng mix danh mục, số ngày thuê, ưu đãi, refunds, khối lượng các phân khúc và recognition; không xác định riêng **tác động của giá** hoặc một can thiệp.
37. \(C_A-C_B=(Q_A-Q_B)F_B+Q_A(F_A-F_B)\), với \(Q\) USD spending và \(F\) VND/USD. Hai thành phần là **spend effect @ budget FX** và **FX translation effect @ actual USD**.
38. Oct marketing: spend effect \((4700-4500)×25.000=\boxed{+5.000.000\text{ VND}}\); FX effect \(4700×(25.700-25.000)=\boxed{+3.290.000\text{ VND}}\). Tổng +8,290 triệu chi phí.
39. Marketing ba tháng: spend effect **+17,500 triệu**, FX effect **+7,610 triệu**, total cost variance **+25,110 triệu**.
40. Cloud ba tháng: spend effect **+1,250 triệu**, FX effect **+2,615 triệu**, total cost variance **+3,865 triệu**.
41. Tổng FX effect \(7,610+2,615=\boxed{+10,225\text{ triệu VND}}\) chi phí theo quy ước FX translation.
42. Marketing actual \(14.200×25.000=355,000\) triệu; cloud actual \(4.850×25.000=121,250\) triệu. Cộng **476,250 triệu VND** ở budget FX; budget của hai khoản là 457,500 triệu nên constant-currency cost variance **+18,750 triệu**.
43. FX translation bridge chỉ so số ngân sách và thực tế **theo quy ước nhân native spend với rates**; realized FX gains/losses còn phụ thuộc thời điểm thanh toán, hedges, khoản phải trả và accounting revaluation.
44. Missing actual cloud tháng 11 là **NULL/unknown**, không phải zero delivery. Nếu ép thành zero, bỏ chi phí thật **45,900 triệu VND**, khiến contribution actual bị **đội giả +45,900 triệu** (739,525→**785,425 triệu** trong phép tính sai).
45. **Double FX conversion** hoặc sai currency metadata: actual VND bị coi là USD, làm amount phình khoảng 25.700 lần.
46. INNER JOIN chỉ giữ các tổ hợp có mặt cả hai bên; category thiếu actual hoặc chỉ có actual sẽ **biến mất**, khiến variance bị che. Dựng expected grid/full join và kiểm coverage.
47. Trong nhiều SQL dialect, `SUM` bỏ qua NULL; nếu một vài dòng FX thiếu nhưng các dòng khác còn số, tổng có thể **vẫn dương và trông hợp lệ**. Kiểm `COUNT(*) FILTER(amount_vnd IS NULL)` và chặn báo cáo.
48. Với revised forecast **117,500 triệu** và original approved **112,500 triệu**, actual **120,790 triệu**, raw cost variance lần lượt **+3,290 triệu vs forecast** và **+8,290 triệu vs approved**. Đây là hai câu hỏi khác nhau, không gộp.
49. Average total cost/booking có thể gồm chi phí cố định hoặc hoạt động không tỷ lệ với booking; **marginal cost** cần quan sát chi phí tăng khi thêm booking. Marketing spend/booking không phải **CAC** khi denominator gồm khách cũ/organic hoặc nhiều booking một khách; cần scope acquisition và customer metric.
50. Ví dụ: “Trong ba tháng **9–11/2026**, chúng tôi so actual đã chốt với **FY26_H2_APPROVED_V1** trên cùng reporting currency VND và cùng năm category. Net revenue actual **3.430,000 triệu** vượt ngân sách **130 triệu**, trong khi tổng chi phí actual **2.690,475 triệu** vượt ngân sách **102,975 triệu**. Vì vậy contribution actual **739,525 triệu**, cao hơn budget **712,500 triệu** đúng **27,025 triệu**. Chênh revenue gồm **+70 triệu volume** và **+60 triệu realized yield** theo quy ước phân rã. Chênh marketing/cloud có yếu tố USD spending **+18,750 triệu** và FX translation **+10,225 triệu**; không gộp hai khoản này thành tác động nhân quả. Tháng 9 thấp hơn budget **40,280 triệu**, nên cần kiểm source/cutoff và vận hành theo category dù tổng giai đoạn thuận lợi. Nên đối soát ledger, FX/mapping versions và booking quality trước khi quyết định ngân sách; chỉ tiêu contribution đang xét không phải lãi ròng toàn công ty.”

## 36. Checklist trước khi công bố báo cáo thực tế–ngân sách

### 36.1. Hợp đồng dữ liệu

- [ ] Câu hỏi được xác định: so **approved budget**, revised plan hay forecast?
- [ ] Approved budget có version, approval date, effective period và không bị overwrite.
- [ ] Actual có close/snapshot version, đủ settlement/reversal và đã qua đối soát.
- [ ] Kỳ báo cáo **cùng tập ngày** và cùng fiscal/calendar definition.
- [ ] Không so partial-month actual với full-month budget mà thiếu phasing.
- [ ] Recognition basis của revenue và cost khớp giữa hai scenario.
- [ ] Legal entity, business line, consolidation scope và exclusions thống nhất.
- [ ] Đã chốt mọi amount đo bằng **currency native** hay **functional currency**.
- [ ] Có reporting currency cùng unit, không nhầm **VND** với **triệu VND**.
- [ ] FX source, rate type, period, currency và policy version rõ.
- [ ] Không quy đổi lại số đã là VND functional ledger.
- [ ] Mọi raw amount được map vào category chuẩn theo version/effective dates.
- [ ] Không có account codes mới bị bỏ ngoài scope một cách âm thầm.
- [ ] Mapping uniqueness, source account coverage, status và owner đã kiểm.
- [ ] Có data dictionary cho cost/revenue, không trộn doanh thu với GMV hoặc cash.
- [ ] Đã xác định revenue positive/cost positive và contribution sign convention.

### 36.2. Thao tác tính toán

- [ ] Budget/actual native values đã được kiểm currency và làm tròn tiền đúng policy.
- [ ] Mỗi khoản USD được quy đổi theo đúng rate của scenario/tháng.
- [ ] Có expected grid/full join cho tháng×category và kiểm unmatched rows.
- [ ] Missing cell/FX/account map không được tự lấp bằng zero.
- [ ] Zero được chứng minh là không có phát sinh hợp lệ, không phải ETL outage.
- [ ] Không có duplicate journal/postings hoặc double counted header.
- [ ] Các khoản có debit/credit signs, refunds và reversals được chuẩn hóa đúng.
- [ ] Tất cả reportable categories sau mapping có mặt trong scope.
- [ ] Tính **raw A−B** và **profit impact = sign×(A−B)** ở hai cột riêng.
- [ ] Revenue actual vượt budget được đánh dấu F theo objective đã chọn.
- [ ] Cost actual vượt budget được đánh dấu U theo objective đã chọn.
- [ ] Budget 0 dẫn tới variance % N/A, có ghi chênh tuyệt đối.
- [ ] Không trung bình % của category hoặc tỷ lệ tháng khi trọng số khác.
- [ ] Tổng các category khớp period report, đồng thời khớp source scope.
- [ ] Mỗi kỳ thỏa contribution = revenue−cost của những khoản đã định nghĩa.
- [ ] Tổng profit impacts khớp actual contribution−budget contribution.
- [ ] Revenue volume/yield decomposition khớp tổng revenue variance.
- [ ] USD spend/FX decomposition khớp cost variance của các khoản USD.
- [ ] Constant-currency view được gắn nhãn theo budget FX convention.
- [ ] Các con số đã được kiểm ở VND gốc trước khi làm tròn để hiển thị triệu.

### 36.3. Giải thích và quản trị

- [ ] Đã chỉ ra tháng nào có biến động đặc biệt, không chỉ tổng kỳ.
- [ ] Phân biệt magnitude, percent, pp và sample size.
- [ ] Unit denominator booking phù hợp recognition/cost scope.
- [ ] Không gọi marketing/bookings là CAC khi không có new-customer denominator.
- [ ] Không gọi average contribution/booking là marginal profit.
- [ ] Không gọi contribution của năm category là lãi ròng toàn công ty.
- [ ] FX translation không được gọi mặc định realized FX gain/loss accounting.
- [ ] Chưa quy mọi cost variance cho một owner hoặc một quyết định khi thiếu bằng chứng.
- [ ] Bảng drill-down có account/vendor/campaign IDs nếu được phép truy cập.
- [ ] Có QA cho missing invoices, accruals, posting date và fiscal calendar.
- [ ] Nếu baseline là revised forecast, phân biệt với approved budget.
- [ ] Mọi dashboard filter dùng population/plan scope tương thích.
- [ ] Không lấy ngân sách gốc như counterfactual causal khi đánh giá marketing.
- [ ] Nếu đề xuất tăng/cắt chi phí, có kiểm service quality, margin và cost biên.
- [ ] Có owner, next check, decision threshold và ngày đánh giá lại khi cần.
- [ ] Nội dung mô phỏng được ghi rõ, không phát biểu như KPI thật.
- [ ] Báo cáo tách **dữ kiện → đối chiếu số học → giả thuyết → xác minh → hành động**.

**Ghi nhớ:** actual-versus-budget chỉ có ý nghĩa khi hai vế so đúng **cùng kỳ kế toán, cùng phạm vi ghi nhận, cùng currency/unit, cùng taxonomy và phiên bản ngân sách cố định**. Trong bộ ví dụ, contribution actual cao hơn ngân sách **27,025 triệu VND** không phải vì mọi danh mục đều tốt hơn: revenue vượt **130 triệu**, trong khi costs vượt **102,975 triệu**. Phân rã volume/yield và USD spend/FX cho thấy **những thành phần số học làm ra variance**, nhưng **không tự chứng minh nguyên nhân nhân quả**. Chỉ sau khi đã kiểm dữ liệu, đối soát ledger và hiểu giới hạn chỉ tiêu, phân tích mới có thể dẫn tới khuyến nghị doanh thu, chi phí và hiệu quả đơn vị đáng tin.
