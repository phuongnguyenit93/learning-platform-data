# So sánh ROAS với biên lợi nhuận để đặt ngưỡng chi tiêu hòa vốn

> **Chương:** Hiệu quả kênh marketing  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. ROAS 12× vẫn có thể lỗ: câu hỏi phải là “còn bao nhiêu sau chi phí?”

Trong một ứng dụng kết nối khách thuê với chủ tài sản, dashboard cho thấy:

- **Search Intent:** 100 đơn được quy gán, tổng giá trị đặt thuê gộp **100 triệu VND**, quảng cáo tốn **9 triệu** → **GBV-ROAS 11,11×**.
- **Social Discovery:** 120 đơn được quy gán, tổng giá trị đặt thuê gộp **120 triệu VND**, quảng cáo tốn **10 triệu** → **GBV-ROAS 12,00×**.

Nếu xếp theo ROAS gộp, Social dường như hiệu quả **hơn** Search. Tuy nhiên, sau phí hoàn, phần tiền của đối tác, hoa hồng và chi phí phục vụ:

- Search còn **10,5 triệu VND đóng góp trước ads** → **+1,5 triệu** sau ads.
- Social còn **9,6 triệu VND đóng góp trước ads** → **−0,4 triệu** sau ads.

Vậy **kênh có ROAS cao hơn lại có kết quả sau quảng cáo kém hơn**. Không có phép tính nào mâu thuẫn: hai kênh có **biên đóng góp khác nhau**, trong khi “ROAS” của dashboard đang dùng **giá trị giao dịch của toàn bộ đơn**, không phải doanh thu nền tảng hoặc lợi nhuận.

Bài này giải quyết ba câu hỏi:

1. **ROAS được tính từ tử số nào?** Gross booking value, net booking, doanh thu nền tảng, hay đóng góp?
2. **Chi tiêu hòa vốn ở đâu?** Với chi phí phục vụ và tỷ lệ doanh thu giữ lại, phải đạt ROAS tối thiểu hoặc được phép chi bao nhiêu?
3. **Dữ liệu attribution có đủ để quyết định tăng ngân sách không?** Một đơn được gán cho quảng cáo chưa chắc do quảng cáo **tạo thêm**.

**Tất cả tên kênh, đơn hàng, tiền, ngày tháng, mức phí và mô phỏng trong bài đều là dữ liệu học tập giả định, không phản ánh số liệu thực của bất kỳ doanh nghiệp nào.**

### Mục tiêu học tập

Sau bài, người học có thể:

- Viết đúng công thức **gross GBV-ROAS**, **revenue-ROAS**, **contribution ROAS** với tử số và mẫu số nhất quán.
- Phân biệt **giá trị giao dịch**, **doanh thu ghi nhận của nền tảng đại lý**, **chi phí biến đổi trước quảng cáo**, **đóng góp trước ads**, **số dư sau ads**.
- Suy ra \(\mathrm{ROAS}_{revenue,BE}=1/m\) và \(\mathrm{ROAS}_{GBV,BE}=1/(t m)\) với các định nghĩa và giả định chính xác.
- Tính **mức chi ads hòa vốn, headroom/overspend** cho từng kênh và toàn bộ danh mục.
- Phân tích trường hợp **ROAS gộp cao nhưng sau ads lỗ** do biên thấp.
- Phân biệt **hòa vốn theo số đơn đã được gán** với **lợi nhuận tăng thêm có tính nhân quả**.
- Xem xét **marginal ROAS**, thị trường bão hòa, chi phí tăng theo quy mô và hạn chế của attribution.
- Kiểm tra độ nhạy theo refund, mức trợ giá, take-rate, đơn trung bình và CAC.
- Tái lập số học bằng **Python/pandas, R, SQL**, kiểm tra grain/order ledger và thời điểm attribution.
- Báo khuyến nghị có bằng chứng, đơn vị, độ bất định, guardrails và điều kiện kiểm chứng.

## 2. Hợp đồng đo lường: ứng dụng cho thuê làm đại lý, không giữ toàn bộ GBV

Mô hình giả định:

- Khách thuê đặt tài sản do **đối tác** cung cấp.
- Nền tảng làm **đại lý (agent)**: ghi nhận **hoa hồng và phí dịch vụ** đủ điều kiện, không mặc định ghi nhận toàn bộ tiền thuê là doanh thu.
- Doanh thu nền tảng được ghi nhận khi đơn **COMPLETED** và nghĩa vụ dịch vụ giả định đã đáp ứng.
- Giá thuê trên mỗi completed order cố định trong ví dụ để có thể tự đối soát; thực tế cần tính theo **từng order** vì giá trị và refunds khác nhau.
- Không có thuế gián thu, chargeback chưa được ghi nhận, thay đổi currency, hay khoản chi ngoài các dòng đã công bố trong phép tính học tập.
- Chi phí khuyến mại/trợ giá của nền tảng được đặt vào **chi phí biến đổi trước ads**, không trừ thêm khỏi doanh thu trừ khi chuẩn mực kế toán/cam kết hợp đồng yêu cầu.

**Nguyên tắc quan trọng:** Chế độ ghi nhận gross/net và việc phân loại phí/ưu đãi trong kế toán phải được xác minh theo hợp đồng thực. Bảng ở đây là **một hợp đồng đo lường giả định** để phân tích hiệu quả marketing, không là hướng dẫn kế toán pháp lý áp dụng chung.

## 3. Cửa sổ thời gian, đơn vị quan sát và quy tắc attribution của ca

| Thành phần | Quy tắc minh họa |
| --- | --- |
| **Chi tiêu** | Ad spend cho bốn kênh trong **01–31/10/2026**, timezone `Asia/Ho_Chi_Minh` |
| **Paid touch** | Click quảng cáo hợp lệ, event-time trong `[01/10 00:00+07, 01/11 00:00+07)` |
| **Attribution** | **Last eligible paid click** trong 7×24 giờ trước `rental_completed`; một order được gán **tối đa một kênh** |
| **Order outcome horizon** | Order COMPLETED **không muộn hơn 7 ngày** sau paid click hợp lệ; một số đơn có thể hoàn tất đầu tháng 11 |
| **Data-as-of** | **22/11/2026 00:00+07**, giả định mọi đơn/hoàn tiền trong cửa sổ và 14 ngày điều chỉnh đã hoàn chỉnh |
| **Grain giao dịch** | Một hàng/`order_id` COMPLETED canonical; có thể nhiều order/`user_id` |
| **Grain spend** | Một hàng/`date × channel × campaign` hoặc ledger spend được xác nhận; một khoản spend chỉ cộng một lần |
| **Unit tiền tệ** | **VND** nguyên; giá trị trong bảng tổng có thể ghi **triệu VND** |
| **Bốn kênh** | Search Intent, Social Discovery, Affiliate Partners, Retargeting |
| **Tập kết quả** | **350 đơn** đã quy gán độc quyền cho các click theo quy tắc trên |
| **Câu hỏi** | Kênh nào hòa vốn theo **attributed contribution**? Bằng chứng nào cần thêm trước khi thay đổi ngân sách? |

**Chi tiêu gồm cả những quảng cáo không tạo click/đơn.** Không chỉ lấy chi phí của những click có order để tính ROAS. Tập đơn được chọn theo attribution tới **click trong tháng 10**, không đơn giản là mọi đơn có `completed_at` trong tháng 10.

Vì cửa sổ kết quả có thể qua 01/11, dashboard dùng **orders theo tháng hoàn tất** mà so với **spend tháng click** sẽ tạo sai lệch. Các bảng được giả định đã có nguồn chi tiêu và attribution **khớp cùng protocol**.

**Không có dữ liệu người dùng thực và không có thí nghiệm đo incrementality ở phần số liệu quan sát.** Mọi kết luận ban đầu chỉ là **hiệu quả được quy gán**, không là tác động nhân quả của kênh.

## 4. Waterfall một order: gross GBV khác doanh thu giữ lại

Tất cả **350 đơn giả định** dùng chung một bộ điều kiện hợp đồng:

| Thành phần order | VND/đơn | Công thức |
| --- | ---: | --- |
| **Gross booking value (GBV)** | **1.000.000** | Giá thuê gộp ban đầu |
| Refund thuộc giá thuê | **−100.000** | Điều chỉnh đã biết theo cutoff |
| **Net booking value** | **900.000** | 1.000.000 − 100.000 |
| Commission nền tảng | **135.000** | 15% × 900.000 |
| Service fee không hoàn | **25.000** | Phí dịch vụ nền tảng theo giả định |
| **Recognized platform revenue** | **160.000** | Commission + service fee |
| Partner payout | **765.000** | 900.000 − 135.000 |
| Net customer cash collected | **925.000** | 1.000.000 + 25.000 − 100.000 |

Kiểm tra:

\[
\boxed{925.000=765.000+160.000}.
\]

Đó là phép đối soát tiền khách sau hoàn = tiền thuộc đối tác + doanh thu nền tảng, **trước** chi phí giao dịch và quảng cáo.

Tỷ lệ nền tảng ghi nhận so với gross GBV:

\[
t_{\mathrm{gross}}
=\frac{160.000}{1.000.000}
=\boxed{16\%}.
\]

Với net booking:

\[
t_{\mathrm{net}}
=\frac{160.000}{900.000}
\approx\boxed{17,78\%}.
\]

**Phân biệt 15% commission trên net booking và 16% doanh thu nền tảng/gross GBV**: tỷ số 16% còn gồm fee, và mẫu số gross chưa trừ refund. Không dùng `15%` để nhân ngưỡng gross-GBV ROAS nếu muốn tính đúng toàn bộ contribution.

## 5. Chi phí phục vụ khác nhau khiến biên lợi nhuận khác nhau

Để làm rõ phép so sánh, giả sử cấu trúc chi phí biến đổi **trước quảng cáo** của mỗi kênh khác nhau do tỷ lệ hỗ trợ, trợ giá và rủi ro đơn hàng quan sát được.

| VND/đơn COMPLETED | Search Intent | Social Discovery | Affiliate Partners | Retargeting |
| --- | ---: | ---: | ---: | ---: |
| Payment processing | **18.000** | **18.000** | **18.000** | **18.000** |
| Customer/partner support | 12.000 | **17.000** | 12.000 | **17.000** |
| Expected fraud/refund risk cost bổ sung | 5.000 | **10.000** | 5.000 | **10.000** |
| Pickup/delivery subsidy do nền tảng chịu | 20.000 | **35.000** | 20.000 | **25.000** |
| **Variable costs trước ads** | **55.000** | **80.000** | **55.000** | **70.000** |
| Platform revenue | **160.000** | **160.000** | **160.000** | **160.000** |
| **Contribution/order trước ads** | **105.000** | **80.000** | **105.000** | **90.000** |

\[
c_j=\underbrace{R_j}_{\text{platform revenue}}
-\underbrace{V_j}_{\text{non-ad variable costs}}.
\]

**Không đặt ad spend vào \(V_j\)** rồi tiếp tục trừ ad spend lần nữa ở metric sau ads. Trong bài, `non-ad variable costs` **chưa chứa chi phí marketing của chính bốn kênh**.

Bốn nhóm khác biệt về chi phí trong ví dụ **không chứng minh kênh gây chi phí tăng**: người dùng, địa bàn giao nhận, nguồn cung, đơn giá và hỗ trợ có thể khác. Nếu marketing thật muốn tối ưu phân khúc, cần hiểu các khác biệt ấy.

## 6. Dữ liệu bốn kênh: một bảng đủ để đối soát mọi phép tính

| Kênh | COMPLETED orders được gán | GBV gộp (triệu VND) | Spend (triệu VND) | Biến phí/đơn (nghìn VND) |
| --- | ---: | ---: | ---: | ---: |
| **Search Intent** | **100** | **100** | **9** | **55** |
| **Social Discovery** | **120** | **120** | **10** | **80** |
| **Affiliate Partners** | **80** | **80** | **6** | **55** |
| **Retargeting** | **50** | **50** | **3** | **70** |
| **Tổng** | **350** | **350** | **28** | **Không cộng unit cost** |

Từ bảng và giả định một order:

- Net booking value/order **0,9 triệu VND**.
- Platform revenue/order **0,16 triệu VND**.
- Partner payout/order **0,765 triệu VND**.
- Non-ad variable costs khác theo channel.
- Contribution/order trước quảng cáo khác theo channel như mục 5.

**Bảng này không chứa số unique users, số clicks, impressions hoặc new customers.** Không tính CAC, CVR click→purchase hay customer LTV từ nó. Cũng không coi 350 orders là 350 người — một khách có thể tạo nhiều đơn và có nhiều paid touches.

### Kiểm tra tính cộng được

\[
100+120+80+50=\boxed{350\ \text{orders}}.
\]

\[
9+10+6+3=\boxed{28\ \text{triệu VND spend}}.
\]

\[
100+120+80+50=\boxed{350\ \text{triệu VND gross GBV}}.
\]

Các tổng chỉ có nghĩa vì order attribution được giả định **một order tối đa một kênh** và spend ledger mỗi chi phí chỉ một lần. Nếu Facebook, Search và Affiliate **cùng nhận công lao cho một order**, không được cộng reported revenue/GBV từ ba nền tảng rồi gọi là doanh thu công ty.

## 7. ROAS có ít nhất ba tử số — phải đặt tên rõ

Với một kênh \(j\), ký hiệu:

- \(G_j\): gross booking value được quy gán.
- \(R_j\): **recognized platform revenue** được quy gán.
- \(V_j\): non-ad variable costs tương ứng.
- \(C_j=R_j-V_j\): **contribution trước ad spend**.
- \(A_j\): ad spend đã ghi nhận, \(A_j>0\).

Ba tỷ số khác nhau:

\[
\boxed{\mathrm{GBV\!-\!ROAS}_j=\frac{G_j}{A_j}}
\]

\[
\boxed{\mathrm{Revenue\!-\!ROAS}_j=\frac{R_j}{A_j}}
\]

\[
\boxed{\mathrm{Contribution\ ROAS}_j=\frac{C_j}{A_j}}.
\]

Ở một số công ty, “ROAS” mặc định lấy **revenue** từ nền tảng quảng cáo; nền tảng ấy có thể báo **gross checkout value** khác revenue kế toán. Do đó bắt buộc hiển thị **tử số bằng tên**. Không dùng từ “ROAS 12×” mà bỏ nhãn giá trị và attribution window.

Một tỷ số nữa là:

\[
\boxed{\mathrm{AfterAdContribution}_j=C_j-A_j}.
\]

Đây là **số tiền VND**, không là ROAS. Nó chưa trừ fixed overhead, các khoản khác chưa đưa vào unit economics và chưa kiểm tra hiệu ứng nhân quả.

### Khi spend bằng 0?

Nếu \(\,A_j=0\,\), ROAS là **không xác định**, không tự gán bằng \(0\) hay \(\infty\) rồi xếp hạng cùng các kênh đã chi tiền. Một kênh Organic thực sự có thể phải đo unit economics theo nguồn acquisition riêng; không hòa với kênh paid chỉ vì mẫu số 0.

## 8. Tính đúng waterfall từng kênh

| Triệu VND | Search | Social | Affiliate | Retargeting | **Tổng** |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gross GBV | 100 | 120 | 80 | 50 | **350** |
| Refund giá thuê | 10 | 12 | 8 | 5 | **35** |
| Net booking | 90 | 108 | 72 | 45 | **315** |
| Partner payout | 76,5 | 91,8 | 61,2 | 38,25 | **267,75** |
| **Platform revenue** | **16,0** | **19,2** | **12,8** | **8,0** | **56,0** |
| Non-ad variable costs | 5,5 | 9,6 | 4,4 | 3,5 | **23,0** |
| **Contribution trước ads** | **10,5** | **9,6** | **8,4** | **4,5** | **33,0** |
| Ad spend | **9,0** | **10,0** | **6,0** | **3,0** | **28,0** |
| **Số dư contribution sau ads** | **+1,5** | **−0,4** | **+2,4** | **+1,5** | **+5,0** |

Kiểm tra toàn bộ:

\[
\mathrm{PlatformRevenue}
=350\times160.000=\boxed{56.000.000\ \text{VND}}.
\]

\[
\mathrm{VariableCosts}=100(55.000)+120(80.000)
+80(55.000)+50(70.000)
=\boxed{23.000.000}.
\]

\[
\mathrm{ContributionBeforeAds}=56.000.000-23.000.000
=\boxed{33.000.000}.
\]

\[
\mathrm{AttributedAfterAdContribution}=33.000.000-28.000.000
=\boxed{5.000.000\ \text{VND}}.
\]

**Không gọi +5 triệu là lợi nhuận ròng hoặc lợi nhuận tăng thêm do ads.** Nó là **số dư đóng góp được quy gán theo mô hình**, trước overhead/thuế và **chưa trừ hành vi sẽ xảy ra ngay cả khi không có quảng cáo**.

## 9. Kết quả ROAS: xếp hạng có thể che kênh đang lỗ

| Kênh | Gross GBV-ROAS | Revenue-ROAS | Contribution ROAS | Số dư sau ads |
| --- | ---: | ---: | ---: | ---: |
| **Search** | **11,11×** | **1,78×** | **1,17×** | **+1,5 triệu** |
| **Social** | **12,00×** | **1,92×** | **0,96×** | **−0,4 triệu** |
| **Affiliate** | **13,33×** | **2,13×** | **1,40×** | **+2,4 triệu** |
| **Retargeting** | **16,67×** | **2,67×** | **1,50×** | **+1,5 triệu** |
| **Tổng** | **12,50×** | **2,00×** | **1,18×** | **+5,0 triệu** |

**Điểm cần thấy rõ:** Social có **GBV-ROAS 12× cao hơn Search 11,11×**, và **revenue-ROAS 1,92× cao hơn Search 1,78×**, nhưng Social có **CM ROAS 0,96×** nên **lỗ 0,4 triệu sau ads** theo số quy gán. Search với ROAS thấp hơn lại còn **+1,5 triệu**.

Vì sao? Social cần **80.000 VND non-ad variable costs/order**, Search chỉ **55.000**. **Tỷ lệ giữ lại sau biến phí thấp hơn**, nên không thể áp cùng một ngưỡng ROAS cho mọi kênh.

**Không kết luận Affiliate hay Retargeting nhất thiết đáng tăng ngân sách hơn** chỉ từ số trên. Chúng có thể có hiệu ứng cannibalization, attribution overlap, đối tượng nhỏ và marginal returns giảm mạnh khi scale.

## 10. “Biên lợi nhuận” nào phù hợp để tính hòa vốn quảng cáo?

Để tránh gọi nhầm margin, bài định nghĩa:

\[
\boxed{
m_j=\frac{C_j}{R_j}
=\frac{\mathrm{PlatformRevenue}_j-\mathrm{NonAdVariableCosts}_j}
{\mathrm{PlatformRevenue}_j}.
}
\]

Đây là **contribution margin rate trước ads trên doanh thu nền tảng**, không phải gross accounting margin, EBITDA margin hoặc net profit margin.

Với một order:

| Kênh | Revenue/order | Non-ad variable/order | Contribution/order | **m = contribution / revenue** |
| --- | ---: | ---: | ---: | ---: |
| Search | 160.000 | 55.000 | 105.000 | **65,625%** |
| Social | 160.000 | 80.000 | 80.000 | **50,00%** |
| Affiliate | 160.000 | 55.000 | 105.000 | **65,625%** |
| Retargeting | 160.000 | 70.000 | 90.000 | **56,25%** |

Với **gross GBV** làm tử số, ta còn cần:

\[
t_j=\frac{R_j}{G_j}
\]

là **doanh thu nền tảng/gross GBV**, bằng **16%** trong ca này.

Do đó:

\[
\frac{C_j}{G_j}
=\frac{C_j}{R_j}\times\frac{R_j}{G_j}
=m_j t_j.
\]

Tỷ lệ contribution/gross GBV:

- Search: \(0,65625\times0,16=\boxed{10,5\%}\).
- Social: \(0,50\times0,16=\boxed{8,0\%}\).
- Affiliate: **10,5%**.
- Retargeting: \(0,5625\times0,16=\boxed{9,0\%}\).

Không được lấy **biên 50% của platform revenue** rồi nhân thẳng vào **gross GBV** của Social: điều đó giả định toàn bộ GBV thuộc nền tảng và sẽ thổi phồng contribution.
## 11. Suy ra ngưỡng revenue-ROAS hòa vốn từ biên đóng góp

Bắt đầu từ số dư đóng góp sau quảng cáo:

\[
P_j=C_j-A_j.
\]

Nếu doanh thu nền tảng là \(R_j\), biên đóng góp trước ads \(m_j=C_j/R_j\), thì:

\[
P_j=R_jm_j-A_j.
\]

Hòa vốn **theo phạm vi chi phí đã định nghĩa** khi \(P_j=0\):

\[
R_jm_j=A_j.
\]

Giả sử \(m_j>0\) và \(A_j>0\), chia cho \(A_jm_j\):

\[
\boxed{
\mathrm{Revenue\!-\!ROAS}_{BE,j}
=\frac{R_j}{A_j}
=\frac{1}{m_j}.
}
\]

Điều kiện không âm:

\[
\boxed{
\mathrm{Revenue\!-\!ROAS}_{observed,j}
\ge\frac{1}{m_j}.
}
\]

**Công thức này chỉ đúng khi ROAS dùng *doanh thu nền tảng* và \(m\) dùng *cùng doanh thu đó* làm mẫu số.** Mẫu số 0 hoặc margin không dương phải được xử lý riêng:

- \(m=0\): không có contribution trước ads để trả ad spend dương → **không có ngưỡng ROAS hữu hạn** cho hòa vốn khi \(A>0\).
- \(m<0\): mỗi đơn làm mất contribution trước ads; tăng doanh thu cùng economics không tạo hòa vốn chỉ bằng ROAS lớn.
- \(A=0\): không định nghĩa ROAS; kiểm \(C\) và chi phí khác trực tiếp.

### Ví dụ Search

\[
m_S=\frac{105.000}{160.000}=0,65625.
\]

\[
\boxed{
ROAS_{revenue,BE,S}=1/0,65625
\approx1,524\times.
}
\]

Search có revenue-ROAS quan sát \(16/9\approx1,778\times\), vượt ngưỡng → số dư sau ads dương **1,5 triệu**.

### Ví dụ Social

\[
m_{Social}=80.000/160.000=0,50.
\]

\[
\boxed{ROAS_{revenue,BE,Social}=1/0,50=2,00\times.}
\]

Social chỉ có revenue-ROAS \(19,2/10=1,92\times\), **dưới 2×**, nên:

\[
19,2(0,50)-10=\boxed{-0,4\ \text{triệu VND}}.
\]

**Không đặt ngưỡng revenue-ROAS 1,5× cho mọi kênh** khi biến phí trên đơn khác nhau.

## 12. Suy ra ngưỡng gross-GBV-ROAS hòa vốn

Dashboard quảng cáo trong ca lại dùng gross GBV làm tử số. Từ:

\[
C_j=G_j\,t_j\,m_j,
\quad t_j=\frac{R_j}{G_j},
\quad m_j=\frac{C_j}{R_j},
\]

số dư sau ads là:

\[
P_j=G_jt_jm_j-A_j.
\]

Hòa vốn khi \(G_jt_jm_j=A_j\). Nếu các tỷ lệ dương:

\[
\boxed{
\mathrm{GrossGBV\!-\!ROAS}_{BE,j}
=\frac{1}{t_jm_j}
=\frac{G_j}{C_j}.
}
\]

Trong ví dụ, \(t=16\%\) cho cả bốn kênh, còn \(m\) khác nhau.

| Kênh | \(t=R/G\) | \(m=C/R\) | \(t\times m=C/G\) | **Ngưỡng gross GBV-ROAS hòa vốn** |
| --- | ---: | ---: | ---: | ---: |
| Search | 16% | 65,625% | **10,5%** | **9,52×** |
| Social | 16% | 50,00% | **8,0%** | **12,50×** |
| Affiliate | 16% | 65,625% | **10,5%** | **9,52×** |
| Retargeting | 16% | 56,25% | **9,0%** | **11,11×** |

Kiểm một dòng:

\[
ROAS_{GBV,BE,Social}
=\frac{1}{0,16\times0,50}
=\boxed{12,50\times}.
\]

Với gross GBV-ROAS **12,00×**, Social vẫn lỗ dù dashboard có thể nhấn mạnh “ROAS hai chữ số”.

### Nếu dashboard dùng *net booking* thì sao?

Lúc ấy \(\mathrm{NetGBV\!-\!ROAS}=N/A\) và margin tương ứng là \(C/N\). Ví dụ Search:

\[
\frac{C}{N}=\frac{105.000}{900.000}
\approx11,667\%.
\]

\[
ROAS_{netGBV,BE}
=\frac{1}{105.000/900.000}
\approx\boxed{8,57\times}.
\]

Đừng lấy ngưỡng **9,52× gross GBV** để so với ROAS lấy **net booking value**. Tử số khác nhau → ngưỡng khác nhau, dù **mức chi hòa vốn bằng VND** không đổi.

## 13. Bảng tổng hợp: ROAS thực tế so với ROAS tối thiểu

| Kênh | Revenue-ROAS thực tế | **Revenue-ROAS BE** | Gross GBV-ROAS thực tế | **Gross GBV-ROAS BE** | Kết luận *theo attribution* |
| --- | ---: | ---: | ---: | ---: | --- |
| Search | **1,78×** | **1,52×** | **11,11×** | **9,52×** | Trên BE |
| Social | **1,92×** | **2,00×** | **12,00×** | **12,50×** | **Dưới BE** |
| Affiliate | **2,13×** | **1,52×** | **13,33×** | **9,52×** | Trên BE |
| Retargeting | **2,67×** | **1,78×** | **16,67×** | **11,11×** | Trên BE |

Chú ý: “Trên BE” ở đây **không có nghĩa chiến dịch làm tăng lợi nhuận thực sự**, mà có nghĩa **contribution của những đơn được quy gán vượt chi phí quảng cáo trong bảng**.

**Một quy tắc quyết định an toàn:** dashboard nên hiển thị đồng thời \(m\), \(ROAS_{revenue}\), \(ROAS_{revenue,BE}\), \(ROAS_{GBV}\), \(ROAS_{GBV,BE}\) **và** \(C-A\), kèm chú thích attribution và trạng thái dữ liệu hoàn chỉnh.

## 14. Ngân sách hòa vốn: từ ngưỡng tỷ số sang số tiền tối đa

Khi giữ nguyên tập đơn và unit economics quan sát:

\[
\boxed{A_{BE,j}=C_j=R_j-V_j.}
\]

\[
\boxed{\mathrm{Headroom}_j=A_{BE,j}-A_j=C_j-A_j.}
\]

Nếu \(\mathrm{Headroom}<0\), gọi là **thiếu hụt đóng góp so với spend**, không phải số tiền có thể tự thu lại bằng cách cứ chạy thêm ads.

| Kênh | Spend hiện tại (triệu) | **Mức spend hòa vốn tại output hiện tại (triệu)** | Headroom/thiếu hụt (triệu) |
| --- | ---: | ---: | ---: |
| Search | 9,0 | **10,5** | **+1,5** |
| Social | 10,0 | **9,6** | **−0,4** |
| Affiliate | 6,0 | **8,4** | **+2,4** |
| Retargeting | 3,0 | **4,5** | **+1,5** |
| **Tổng** | **28,0** | **33,0** | **+5,0** |

**Đây không phải “ngân sách tối ưu cho tháng tới”.** Nếu tăng spend từ 9 lên 10,5 triệu trên Search, output có thể tăng, giảm, đổi mix, đổi CPM/CPC hoặc thay tỷ lệ hoàn; bản thân \(A_{BE}=10,5\) chỉ cho biết **tập đơn hiện tại gánh được bao nhiêu tiền ads với các biên hiện tại**. Không được tự tăng ngân sách lên headroom dựa vào static attribution.

### Social cần bao nhiêu đơn chỉ để hòa vốn nếu giữ spend?

Với contribution/order **80.000**, spend **10.000.000**:

\[
N_{BE}=\frac{10.000.000}{80.000}
=\boxed{125\ \text{orders}}.
\]

Quan sát có 120 đơn, nên thiếu **5 đơn tương đương** trong phép tính tĩnh. Chỉ tiêu toán học này không chứng minh tăng thêm năm đơn được quy gán sẽ là **năm đơn tăng thêm do ads**.

## 15. Vì sao tổng ROAS không phải trung bình số học của ROAS kênh?

Tổng danh mục:

\[
\mathrm{GrossGBV\!-\!ROAS}_{all}
=\frac{\sum_j G_j}{\sum_j A_j}
=\frac{350}{28}
=\boxed{12,50\times}.
\]

\[
\mathrm{Revenue\!-\!ROAS}_{all}
=\frac{\sum_j R_j}{\sum_j A_j}
=\frac{56}{28}
=\boxed{2,00\times}.
\]

\[
\mathrm{CMROAS}_{all}
=\frac{\sum_j C_j}{\sum_j A_j}
=\frac{33}{28}
\approx\boxed{1,179\times}.
\]

**Không tính** \((11,11+12,00+13,33+16,67)/4\) rồi gọi đó là gross ROAS danh mục. Tỷ số tổng là **trung bình ROAS theo trọng số spend**, nếu không có giao dịch/chi tiêu bị nhân và các kênh có chung phạm vi.

\[
\frac{\sum_j G_j}{\sum_j A_j}
=\sum_j\underbrace{\frac{A_j}{\sum_k A_k}}_{\text{trọng số spend}}\,\frac{G_j}{A_j}.
\]

Tổng contribution margin trên **doanh thu nền tảng**:

\[
m_{all}=\frac{33}{56}\approx58,93\%.
\]

Tổng ngưỡng revenue-ROAS hòa vốn:

\[
ROAS_{revenue,BE,all}
=\frac{56}{33}
\approx\boxed{1,697\times}.
\]

Tổng revenue-ROAS **2,00×** vượt ngưỡng **1,697×**, phù hợp tổng contribution sau ads **+5 triệu**.

Với gross GBV:

\[
t_{all}=\frac{56}{350}=16\%;
\quad
ROAS_{GBV,BE,all}
=\frac{350}{33}
\approx\boxed{10,61\times}.
\]

**Cảnh báo:** \(m_{all}=33/56\) là **biên gộp theo doanh thu**, không trung bình không trọng số của các biên kênh; danh mục có thể đổi ngưỡng khi spend đổi mix kênh.

## 16. Tổng dương không làm kênh lỗ “biến mất”

Trong bảng:

- Search **+1,5 triệu**.
- Social **−0,4 triệu**.
- Affiliate **+2,4 triệu**.
- Retargeting **+1,5 triệu**.

Cộng thành **+5 triệu** theo số được quy gán. Nếu chỉ công bố ROAS danh mục **12,5×** và tổng dương, người quản lý có thể không thấy Social đang **dưới ngưỡng contribution**.

Ngược lại, không nên vì Social âm **0,4 triệu tại kỳ quan sát** mà kết luận phải tắt ngay:

- Kênh có thể tiếp cận **khách mới** với giá trị vòng đời dài hơn kỳ đơn đã đo.
- Có thể xuất hiện halo/assisted conversions hoặc tác động lên kênh khác không được attribution ghi nhận.
- Có thể có **phân phối chi phí không đồng nhất**, tracking/refund mới nhất làm số thay đổi.
- Chi phí cố định để duy trì năng lực marketing có thể khác khả năng giảm ngân sách ngay.
- Khi thử nghiệm với holdout, số đơn tăng thêm có thể khác số đơn được quy gán.

Quyết định phải nói rõ đang tối ưu **contribution/order trong một cửa sổ**, **marginal incremental profit**, **CLV** hay một mục tiêu phi tài chính đã được chấp thuận.

## 17. Ngưỡng hòa vốn động nếu biên theo thời gian hoặc giá trị đơn thay đổi

Nếu order \(i\) có GBV \(g_i\), refund \(f_i\), commission \(r_i\), fee \(h_i\) và biến phí \(v_i\):

\[
c_i=(g_i-f_i)r_i+h_i-v_i.
\]

Với mọi order được gán cho kênh \(j\):

\[
\boxed{C_j=\sum_{i\in j}c_i}.
\]

Không nhất thiết có một \(m_j\) cố định khi:

- Giá trị thuê khác nhau theo loại tài sản.
- Tỷ lệ commission khác đối tác.
- Service fee có trần/tầng giá.
- Refund/cancel/chargeback khác nhóm.
- Support cost và delivery subsidy biến đổi theo vùng, mùa.
- Khuyến mại có thể được ghi **contra-revenue** thay vì cost theo hợp đồng.
- Có những user/đơn không được phân bổ toàn bộ cost trong kỳ.

Khi đó, trước tiên tính contribution **ở order grain**, rồi aggregate về channel và dùng:

\[
m_j=\frac{\sum_i c_i}{\sum_i r^{platform}_i}.
\]

**Không lấy một margin bình quân của tháng trước** nhân lên GBV hiện tại khi mix listing/take rate/costs đã đổi; kết quả dễ vượt/thiếu ngưỡng giả.

### Khi dùng giá trị vòng đời (LTV) thay vì một đơn

Nếu mục tiêu là marketing acquisition dài hạn, có thể xây **present value của future incremental contribution per acquired customer** (đã trừ non-ad costs) và CAC; khi ấy numerator/horizon/attribution phải khác. Không được trộn 7-day order-ROAS hiện tại với CLV 12 tháng không đồng bộ rồi tuyên bố cùng ngưỡng.

## 18. Hòa vốn theo kỳ quan sát khác hòa vốn ở phần chi tiêu *tiếp theo*

Giả sử kênh Search đang chi **9 triệu** và đạt **100 đơn được quy gán**, contribution trước ads **10,5 triệu**. Người ra quyết định muốn chi **thêm 2 triệu**.

Để đánh giá phần tăng, phải xem:

\[
\Delta P=\underbrace{\Delta C}_{\text{contribution *tăng thêm*}}
-\underbrace{\Delta A}_{\text{spend thêm}}.
\]

Hòa vốn của phần chi thêm:

\[
\boxed{\Delta C\ge\Delta A.}
\]

Nếu **giả định để minh họa** chi thêm 2 triệu **thực sự gây thêm 20 đơn đủ điều kiện**, contribution/order vẫn 105.000:

\[
\Delta C=20(105.000)=\boxed{2.100.000}.
\]

\[
\Delta P=2.100.000-2.000.000
=\boxed{+100.000\ \text{VND}}.
\]

Marginal revenue-ROAS trong **kịch bản giả định**:

\[
\frac{20(160.000)}{2.000.000}
=\boxed{1,60\times}.
\]

Ngưỡng revenue-ROAS của Search ở contribution/order giữ nguyên là **1,524×**, nên **1,60×** vượt ngưỡng. Marginal GBV-ROAS = \(20\ \mathrm{triệu}/2\ \mathrm{triệu}=\boxed{10,00×}\), cũng vượt ngưỡng gross **9,52×**.

**Không lấy historical average revenue-ROAS 1,78× làm marginal ROAS 1,78×.** Khi tăng spend, đấu giá quảng cáo có thể đắt hơn, chất lượng user giảm, tần suất exposure tăng, tỷ lệ hoàn đổi hoặc nguồn cung chạm giới hạn. Ví dụ 20 đơn **được giả định nhân quả** chứ không được suy ra tự động từ 100 đơn đã quy gán.

### So kịch bản phần tăng

| Spend thêm | Đơn *thực sự tăng thêm* giả định | CM/order | \(\Delta C\) | \(\Delta P\) |
| --- | ---: | ---: | ---: | ---: |
| **2 triệu** | 10 | 105.000 | 1,05 triệu | **−0,95 triệu** |
| **2 triệu** | 20 | 105.000 | 2,10 triệu | **+0,10 triệu** |
| **2 triệu** | 30 | 105.000 | 3,15 triệu | **+1,15 triệu** |

Mốc hòa vốn liên tục: \(2.000.000/105.000\approx\boxed{19,05\ \text{đơn kỳ vọng}}\); nếu đếm đơn nguyên thực tế, cần **ít nhất 20 đơn** với các giả định trên.

## 19. Attribution không phải incrementality: ví dụ Retargeting

Retargeting được dashboard ghi:

- **50 đơn quy gán**.
- **50 triệu GBV**, **8 triệu platform revenue**.
- **4,5 triệu contribution trước ads**.
- **3 triệu spend**.
- **Gross GBV-ROAS 16,67×** và số dư sau ads quy gán **+1,5 triệu**.

Nhưng nhiều khách được retarget **đã có nhu cầu thuê cao**: họ có thể vẫn hoàn tất đơn **nếu quảng cáo không xuất hiện**. Một đơn do nền tảng ads gán công lao không bằng một đơn **causally incremental**.

### Kịch bản đối chứng giả định (không phải kết quả đo)

Giả sử một thí nghiệm holdout đúng thiết kế sau này ước lượng **20 đơn tăng thêm**, thay vì 50 đơn đã quy gán, với cùng contribution/order **90.000 VND**.

\[
\mathrm{IncrementalContribution}
=20(90.000)
=\boxed{1.800.000\ \text{VND}}.
\]

\[
\boxed{
\mathrm{IncrementalAfterAdContribution}
=1.800.000-3.000.000
=-1.200.000\ \text{VND}.
}
\]

Incremental revenue-ROAS theo kịch bản:

\[
iROAS_{revenue}
=\frac{20(160.000)}{3.000.000}
\approx\boxed{1,067×}.
\]

Ngưỡng revenue-ROAS hòa vốn của Retargeting **1,778×**, nên incrementality giả định **thấp hơn ngưỡng** dù attributed ROAS 2,667×.

Để bù 3 triệu spend với 90.000 contribution/đơn:

\[
N_{\mathrm{incremental,BE}}
=\frac{3.000.000}{90.000}
\approx\boxed{33,33\ \text{đơn kỳ vọng}}.
\]

Nếu chỉ có đơn nguyên, ít nhất **34 đơn tăng thêm** dưới giả định contribution không đổi. Tương đương cần tỷ lệ đơn tăng thêm / 50 đơn được gán **trên 66,67%** (trong trường hợp các đơn đồng nhất), **không** phải một thông số đã được nghiên cứu xác nhận.

### Điều gì chưa thể làm từ bảng 4 kênh?

- Không thể tính **incremental profit của toàn bộ 4 kênh** khi mới chỉ giả định incrementality cho Retargeting.
- Không thể cộng số dư quy gán Search/Affiliate/Social với số dư incremental của Retargeting rồi gọi đó là causal total.
- Không thể xem tỷ lệ 20/50 là “40% incrementality” đã quan sát: **đây là kịch bản dạy sự khác biệt**.
- Không thể kết luận tắt Retargeting khi chưa có holdout đủ độ tin cậy và phân tích **interference, cross-channel spillover, creative fatigue**.

## 20. Quy tắc thực hành: ngưỡng báo cáo và ngưỡng quyết định là hai lớp

**Lớp 1 — Attribution profitability screen:**

\[
C_j-A_j\ge0
\]

hoặc \(ROAS_{revenue}\ge1/m_j\). Nó cảnh báo kênh **không trang trải đủ spend từ contribution được gán** theo giả định.

**Lớp 2 — Marginal incremental business decision:**

\[
E[\Delta C_j]-\Delta A_j-\Delta\mathrm{OtherCosts}\ge0,
\]

sau khi xét tăng/giảm ở kênh khác, chi phí triển khai, khả năng phục vụ và rủi ro. \(\Delta C\) cần **thiết kế nhận dạng**: randomized holdout, geo-experiment hoặc phương pháp phù hợp có giả định rõ, không thể đọc trực tiếp từ attributed ROAS.

Nên hiển thị hai nhãn khác nhau:

- **“Attributed contribution after ads”**: số đo kế toán quản trị trên tập order được quy gán.
- **“Estimated incremental contribution after ads”**: ước lượng tác động đối chứng, phải có nguồn causal và khoảng bất định.

**Không dùng chữ “lợi nhuận kênh” mà không ghi rõ lớp nào.**
## 21. Thiết kế holdout để tách hiệu quả quảng cáo khỏi hành vi vốn đã xảy ra

Một thử nghiệm Retargeting có thể:

1. Xác định **eligible audience** theo điều kiện đo **trước khi phân nhóm**, ví dụ người có lần xem listing hợp lệ trong 14 ngày và đủ consent.
2. Randomize theo **user ID ổn định**: Treatment đủ điều kiện nhận ads, Control giữ ngoài quảng cáo retargeting của thử nghiệm; tránh gửi lại bằng campaign khác.
3. Ghi **assignment** ngay t0, các exposure/click và spend phát sinh sau đó; kiểm sample ratio mismatch (SRM).
4. Đo **order COMPLETED**, platform revenue, non-ad variable costs, refunds và contribution trên **mọi người được phân nhóm**, trong outcome window đủ dài và mature.
5. Dùng phân tích **intention-to-treat (ITT)**: cả những người được phân vào treatment nhưng không được hiển thị ad vẫn ở mẫu số.
6. Nếu cần so tổng spend và incremental CM, scale/chuẩn hóa đúng số người và cường độ phân phối quảng cáo giữa treatment/control; tính chi phí thực sự thay đổi do can thiệp.
7. Báo **chênh lệch và khoảng tin cậy**, kiểm chất lượng tracking, khả năng cross-channel cannibalization và saturation.
8. Không chọn chỉ người đã click để ước lượng tác động: **click là biến hậu randomization**, có selection bias.
9. Kiểm **interference**: cùng người nhiều thiết bị, household, partner supply khan hiếm, quảng cáo cho người A ảnh hưởng availability của B.
10. Chốt trước primary outcome, thời gian và quy tắc dừng; không nhìn nhiều mốc p-value rồi tự dừng lúc đẹp.

Khi thiết kế không thể randomize user do auction hoặc market interference, có thể cân nhắc **geo-lift/cluster-randomized experiment**, nhưng cần đủ cụm, cân bằng nền, kiểm spillover và phân tích theo cụm; đơn giản so một vùng có quảng cáo với vùng không có quảng cáo vẫn có confounding.

### iROAS không phải revenue-ROAS trong dashboard

\[
\mathrm{IncrementalRevenueROAS}
=\frac{E[\mathrm{PlatformRevenue}\mid do(ads)]
-E[\mathrm{PlatformRevenue}\mid do(no\ ads)]}
{\mathrm{IncrementalAdSpend}}.
\]

Trong thực hành, giá trị kỳ vọng/hiệu ứng được **ước lượng** qua assignment và phương pháp thống kê, không quan sát hai thế giới `do` của cùng một người. Khi muốn quyết định lợi nhuận, thay doanh thu tăng thêm bằng **contribution tăng thêm** và trừ biến phí/chi phí vận hành thay đổi.

**Rủi ro khi không đủ mẫu:** nếu CI của incremental net contribution bao gồm lỗ lớn và lãi lớn, không nên tuyên bố kênh có tác động dương/âm chỉ từ ước lượng điểm.

## 22. So causal lift, attributed ROAS và *assisted conversions* mà không cộng trùng

Trong các công cụ quảng cáo:

- **Click-through attribution:** order được gán cho paid click trong window.
- **View-through attribution:** có thể gán cho một ad impression mà user không click.
- **Multi-touch attribution:** một order chia credit theo các touchpoints.
- **Platform self-report:** nhiều nền tảng có thể **cùng nhận 100%** giá trị một order.
- **Cross-channel assisted:** một kênh giúp người dùng biết tới sản phẩm nhưng kênh khác chốt.

Các định nghĩa không tương đương. Mô hình ca này cố tình dùng **last eligible paid click** và một order chỉ một kênh để cộng được bảng, nhưng:

1. Không bảo đảm tất cả **brand halo** được ghi.
2. Không bảo đảm đơn thuộc kênh đó là incremental.
3. Có thể chuyển công lao từ Search sang Retargeting chỉ vì một click muộn.
4. Không ghi đủ organic exposure hoặc offline touch.
5. Không giải quyết vấn đề **incremental CAC** của từng new user.

Không cộng doanh thu từ **Google platform report + social platform report** nếu cả hai cùng có view/click attribution cho một order. Khi đối soát, dùng **canonical order ledger** làm tổng nguồn, xây **một bảng phân bổ công lao duy nhất** theo chính sách đã công bố.

### Nếu dùng phân bổ credit một order cho nhiều kênh

Một mô hình *fractional attribution* có thể lưu `attribution_weight` cho từng `order_id × channel`, yêu cầu:

\[
0\le w_{ij}\le1,\quad \sum_j w_{ij}\le1.
\]

Rồi cộng \(w_{ij}\times\mathrm{orderRevenue}_i\). Nhưng **chia credit không tạo ra tác động nhân quả**, và chi phí, margin/attribution weight phải được định nghĩa thống nhất trước khi so ngưỡng.

## 23. Refund, chargeback, thời điểm chi tiêu và thực thu: độ trễ quyết định kết luận

Một order được attributed từ click ngày 30/10 có thể:

- Hoàn tất ngày 04/11.
- Refund một phần vào 11/11.
- Có chargeback hoặc phí hỗ trợ xuất hiện muộn hơn.
- Được ghi vào dashboard quảng cáo khi click (October), nhưng vào báo cáo kế toán khi dịch vụ hoàn tất (November).
- Được đối soát refund/fee theo snapshot ngày 22/11.

**Bốn mốc khác nhau:**

| Mốc | Ý nghĩa |
| --- | --- |
| `paid_click_at` | Quy tắc gán công lao, exposure cohort |
| `order_completed_at` | Kỳ hoàn tất và thời điểm ghi nhận revenue theo policy |
| `refund_effective_at` / ledger posting | Thời điểm điều chỉnh được thực hiện / ghi nhận |
| `ingested_at` / `data_as_of` | Khi phân tích biết đến sự kiện và quyết định snapshot |

Nếu refund của Social được ghi chậm, biên tạm thời 50% có thể **cao hơn thật**, khiến kênh trông qua ngưỡng trong báo cáo chưa mature. Đó không phải thay đổi “ROAS thuần” mà là **thông tin accounting/quality chưa đủ**.

Cần báo tối thiểu:

- `attribution_window` và `outcome_window` rõ.
- `data_as_of`, watermark và ngân sách late adjustment.
- Số order bị excluded/pending/changed theo status.
- Net booking, recognized revenue, biến phí và ads spend **đồng kỳ đo lường**.
- Restatement bridge giữa hai phiên bản khi dữ liệu quá khứ đổi.
- Tỷ lệ cashback/refund, hỗ trợ, partner remittance và đối soát settlement.

**Không áp ROAS cuối tháng ngay sau khi chạy ads** để đánh giá một outcome cần 7 ngày hoàn tất và 14 ngày điều chỉnh.

## 24. Phân biệt *spend*, *CAC*, *CPA* và chi phí biến đổi để không trừ hai lần

| Metric | Mẫu số | Dùng khi nào? |
| --- | --- | --- |
| **Ad spend** | VND spend của campaign/channel | Mẫu số ROAS và chi phí quảng cáo |
| **CPA per attributed order** | Spend / số order được gán | Kiểm unit ads/đơn, nhưng không là incremental CPA |
| **CAC per acquired new customer** | Spend đủ scope / **new acquired users** | Quyết định acquisition cần new-user grain |
| **Non-ad variable cost/order** | Payment, support, risk, subsidy trước ads | Tính contribution trả được ads |
| **Attributed after-ad contribution** | \(\sum \mathrm{contribution}-\mathrm{ad spend}\) | Mức dư chi phí trực tiếp theo attribution |
| **Incremental cost per incremental order** | Incremental ad spend / order tăng thêm do treatment | Cần causal design |

Từ bảng giả định, **CPA trên order được gán**:

- Search: \(9.000.000/100=\boxed{90.000\ \text{VND/order}}\).
- Social: \(10.000.000/120\approx\boxed{83.333\ \text{VND/order}}\).
- Affiliate: \(6.000.000/80=\boxed{75.000\ \text{VND/order}}\).
- Retargeting: \(3.000.000/50=\boxed{60.000\ \text{VND/order}}\).

Mỗi CPA phải so với contribution/order **tương ứng**, không so một lần với 105.000 cho cả bốn:

- Social CPA 83.333 > CM/order **80.000**, thiếu khoảng **3.333 VND/order**.
- Search CPA 90.000 < CM/order **105.000**.
- Affiliate CPA 75.000 < CM/order **105.000**.
- Retargeting CPA 60.000 < CM/order **90.000** theo attributed orders.

**Không gọi CPA là CAC** khi chưa có số **new customer**. Nếu có người mua lặp lại, một người có thể tạo nhiều orders, và Retargeting thường nhắm khách đã biết; chia spend cho orders rồi dùng như chi phí thu hút khách mới sẽ sai.

Affiliate fee hoặc creator commission **có thể đã nằm trong ad spend**. Nếu vậy, không đưa lại khoản ấy vào `non-ad variable costs`; phải đối soát hợp đồng. Tương tự, voucher vừa là giảm doanh thu vừa là subsidy cost sẽ gây **double counting** nếu tính hai lần.

## 25. Độ nhạy biên Social: thay đổi nhỏ đã đảo dấu hòa vốn

Social có:

\[
N=120,\quad R/order=160.000,\quad V/order=80.000,\quad A=10.000.000.
\]

Baseline:

\[
120(160.000-80.000)-10.000.000
=\boxed{-400.000}.
\]

Một số kịch bản **độc lập**, không cộng các hàng với nhau:

| Kịch bản Social | CM/order | CM của 120 đơn | Số dư sau 10 triệu ads | Gross GBV-ROAS BE |
| --- | ---: | ---: | ---: | ---: |
| **Baseline** | **80.000** | **9,6 triệu** | **−0,4 triệu** | **12,50×** |
| Biến phí giảm 5.000/đơn | **85.000** | **10,2 triệu** | **+0,2 triệu** | **11,76×** |
| Biến phí tăng 10.000/đơn | **70.000** | **8,4 triệu** | **−1,6 triệu** | **14,29×** |
| Refund giá thuê tăng thêm 50.000/đơn, commission rate vẫn 15% | **72.500** | **8,7 triệu** | **−1,3 triệu** | **13,79×** |
| Ad spend giảm từ 10 xuống 9,6 triệu, output giả định không đổi | **80.000** | **9,6 triệu** | **0** | **12,50×** |

Phép tính refund tăng:

\[
\begin{aligned}
N_{booking}&=1.000.000-150.000=850.000,\\
Commission'&=0,15(850.000)=127.500,\\
Revenue'&=127.500+25.000=152.500,\\
CM'&=152.500-80.000=\boxed{72.500}.
\end{aligned}
\]

Ngưỡng gross GBV ROAS:

\[
1.000.000/72.500\approx\boxed{13,79\times}.
\]

**Thay đổi refund/biến phí có thể đổi margin trước khi gross ROAS đổi**, vì gross GBV vẫn là 1 triệu/order. Điều này minh họa rủi ro quyết định ngân sách bằng chỉ một chỉ số ROAS.

Kịch bản “giảm spend mà output giữ nguyên” chỉ để **tính số hòa vốn**, không là dự báo: giảm ads có thể giảm đơn, đổi mix hoặc chi phí đấu giá trên mỗi order.

## 26. Đặt ngưỡng có đệm rủi ro thay vì đúng bằng 0

Ngưỡng \(ROAS_{BE}=1/m\) chỉ bảo đảm **zero attributed contribution after ads** dưới các giả định hiện tại. Nó **chưa** bù:

- Fixed overhead/cost of capital.
- Chi phí xây creative, data infrastructure, pháp lý, nhân sự ngoài spend.
- Refund, fraud, fee, return hoặc chi phí bổ sung chưa mature.
- Bất định trong attribution và incrementality.
- Margin giảm khi scale.
- Rủi ro mùa vụ, nguồn cung hoặc thay đổi policy.

Có thể đặt **target buffer** nếu quyết định kinh doanh yêu cầu dư số tiền \(B_j>0\):

\[
C_j-A_j\ge B_j.
\]

Nếu chọn một tỷ lệ đệm \(\beta>0\) trên ad spend:

\[
C_j-A_j\ge\beta A_j
\quad\Longleftrightarrow\quad
\frac{R_j}{A_j}\ge\frac{1+\beta}{m_j}.
\]

Ví dụ Search \(m=0,65625\), nếu cần **đệm 20% spend** (\(\beta=0,20\)):

\[
ROAS_{revenue,target}
=\frac{1,20}{0,65625}
\approx\boxed{1,83\times}.
\]

Search thực tế **1,78×** cao hơn hòa vốn 1,52× nhưng **thấp hơn target đệm 1,83×**. Điều đó không phủ nhận kết quả contribution +1,5 triệu, mà chỉ cho thấy **đệm rủi ro chưa đạt mục tiêu**.

**Không xem 20% là chuẩn chung.** Đây là yêu cầu quản trị được lựa chọn minh họa; đặt đệm cần chi phí vốn, độ bất định, business strategy và phê duyệt.

## 27. Margin theo mix khách và nền tảng: rủi ro khi dùng một mức chung

Nếu mỗi kênh có nhiều loại đơn:

\[
m_j
=\frac{\sum_i(R_i-V_i)}{\sum_i R_i}.
\]

Không nên lấy **trung bình đơn giản margin/order** khi các đơn có doanh thu nền tảng khác nhau:

\[
\frac1n\sum_i\frac{R_i-V_i}{R_i}
\neq
\frac{\sum_i(R_i-V_i)}{\sum_iR_i}
\]

nói chung. Vế phải là **margin theo trọng số revenue**, phù hợp để tính ngưỡng revenue-ROAS của tập đơn.

Để giải thích biến động qua các kỳ, cần kiểm:

- Mix loại tài sản có giá trị khác nhau.
- Tỷ trọng đơn cọc/khuyến mại hoặc hoàn tiền.
- Khu vực chi phí giao nhận cao.
- New/repeat users; hợp đồng take-rate theo đối tác.
- Incentive dùng trước hay sau booking.
- Những đơn bị missing cost mà hệ thống âm thầm coi VND 0.

**Không được dùng denominator của gross ROAS cho margin trên revenue**; việc này đặc biệt nguy hiểm khi một nền tảng trung gian chỉ giữ phần nhỏ của GBV.

## 28. Chiến lược ngân sách: tối ưu tổng contribution tăng thêm, không đơn giản xếp ROAS

Một bài toán phân bổ ngân sách có thể viết:

\[
\max_{\{a_j\}}
\sum_j\left(\mathrm{IncrementalCM}_j(a_j)-a_j\right)
\]

với:

\[
a_j\ge0,\qquad \sum_j a_j\le B.
\]

Các ràng buộc có thể gồm giới hạn inventory/supply, vùng, CAC, minimum traffic cho learning, brand commitments, đo lường và rủi ro.

**Điều cần ước lượng là hàm phản ứng biên \(\mathrm{IncrementalCM}_j(a_j)\)** chứ không phải một ROAS bình quân cố định. Trong thực tế:

- Kênh có ROAS bình quân cao nhưng audience rất nhỏ, tăng spend có thể chủ yếu lặp lại người đã xem.
- Kênh có ROAS bình quân thấp hơn nhưng mở ra tệp khách **mới thật** và margin dài hạn tốt có thể đáng thử.
- Tắt một kênh làm traffic sang kênh khác, khiến attributed ROAS thay đổi dù tổng đơn không đổi.
- Ngân sách thay đổi có thể gây cạnh tranh đấu giá giữa campaign của chính công ty.
- Supply thuê hữu hạn có thể khiến đơn tăng thêm làm người khác **không thể đặt**.

Khi dữ liệu incrementality chưa đủ, quyết định tạm thời có thể là **giữ ngân sách nhỏ có kiểm soát để học**, không dùng attribution làm lời bảo đảm tăng lợi nhuận.

## 29. Độ bất định và mẫu số: không thể suy CI từ bốn tổng

Bảng có **350 attributed orders**, nhưng chưa có:

- Danh sách user/click và số cơ hội mua.
- Độ phân tán order value/refund/cost theo user và campaign.
- Phân phối thời gian chuyển đổi và censoring.
- Variance của đơn tăng thêm trong holdout.
- Cluster dependency theo market, household, partner supply.
- Lịch thay đổi spend, auction pressure, saturation.

Vì vậy không được tự tạo **95% confidence interval cho incremental after-ad profit** chỉ từ bốn tổng.

Nếu có dữ liệu order/user-level, có thể:

1. Ước lượng sai số đo margin/order, tách dữ liệu đủ cutoff.
2. Bootstrap ở **cấp đơn** chỉ cho biến thiên đơn khi orders độc lập hợp lý, hoặc **cấp user/cluster** khi có nhiều orders/user/market.
3. Đo biến thiên giữa campaign/day/season, phân biệt sampling noise với thay đổi cơ cấu.
4. Với **holdout**, phân tích theo đơn vị random (user, geo) và report effect size/CI chứ không chỉ p-value.
5. Không tính ROAS qua \(\mathrm{mean}(G_i/A_i)\) khi \(A_i\) không được gán từng user một cách có nghĩa.
6. Ghi số quan sát thực và phương pháp interval; không trình bày kịch bản stress như CI.

Mục tiêu đầu tiên là **đúng định nghĩa + đủ nguồn**; interval rất hẹp từ mẫu bị selection/attribution sai vẫn có thể dẫn đến kết luận sai.
## 30. Python/pandas: tính từ bốn dòng dữ liệu giả định

Đoạn code dưới **tự chứa**, không tải dữ liệu bên ngoài. Dùng bảng bốn kênh ở mục 6, đặt đơn vị **VND nguyên** để tránh nhầm nghìn/triệu.

~~~python
import numpy as np
import pandas as pd

specs = [
    # channel, attributed completed orders, ad spend,
    # payment cost, support cost, expected risk cost, subsidy / order
    ("Search Intent",       100, 9_000_000, 18_000, 12_000,  5_000, 20_000),
    ("Social Discovery",    120,10_000_000, 18_000, 17_000, 10_000, 35_000),
    ("Affiliate Partners",  80, 6_000_000, 18_000, 12_000,  5_000, 20_000),
    ("Retargeting",         50, 3_000_000, 18_000, 17_000, 10_000, 25_000),
]
cols = [
    "channel", "orders", "ad_spend_vnd",
    "payment_cost_per_order", "support_cost_per_order",
    "expected_risk_cost_per_order", "subsidy_per_order",
]
df = pd.DataFrame(specs, columns=cols)

assert len(df) == 4
assert df["channel"].is_unique
assert (df["orders"] > 0).all()
assert (df["ad_spend_vnd"] > 0).all()
assert df["orders"].sum() == 350
assert df["ad_spend_vnd"].sum() == 28_000_000

# Bảng waterfall giả định áp giống nhau cho mỗi completed order.
GROSS_BOOKING_PER_ORDER = 1_000_000
REFUND_PER_ORDER = 100_000
COMMISSION_RATE = .15
SERVICE_FEE_PER_ORDER = 25_000

NET_BOOKING_PER_ORDER = (
    GROSS_BOOKING_PER_ORDER - REFUND_PER_ORDER
)
COMMISSION_PER_ORDER = int(round(
    NET_BOOKING_PER_ORDER * COMMISSION_RATE
))
PLATFORM_REV_PER_ORDER = (
    COMMISSION_PER_ORDER + SERVICE_FEE_PER_ORDER
)
PARTNER_PAYOUT_PER_ORDER = (
    NET_BOOKING_PER_ORDER - COMMISSION_PER_ORDER
)
NET_CASH_PER_ORDER = (
    GROSS_BOOKING_PER_ORDER
    + SERVICE_FEE_PER_ORDER - REFUND_PER_ORDER
)

assert NET_BOOKING_PER_ORDER == 900_000
assert COMMISSION_PER_ORDER == 135_000
assert PLATFORM_REV_PER_ORDER == 160_000
assert PARTNER_PAYOUT_PER_ORDER == 765_000
assert NET_CASH_PER_ORDER == 925_000
assert NET_CASH_PER_ORDER == (
    PARTNER_PAYOUT_PER_ORDER + PLATFORM_REV_PER_ORDER
)

non_ad_cost_columns = [
    "payment_cost_per_order",
    "support_cost_per_order",
    "expected_risk_cost_per_order",
    "subsidy_per_order",
]
df["non_ad_cost_per_order"] = df[non_ad_cost_columns].sum(axis=1)
df["contribution_per_order"] = (
    PLATFORM_REV_PER_ORDER - df["non_ad_cost_per_order"]
)

df["gross_gbv_vnd"] = df["orders"] * GROSS_BOOKING_PER_ORDER
df["refund_vnd"] = df["orders"] * REFUND_PER_ORDER
df["net_booking_vnd"] = df["orders"] * NET_BOOKING_PER_ORDER
df["partner_payout_vnd"] = df["orders"] * PARTNER_PAYOUT_PER_ORDER
df["platform_revenue_vnd"] = df["orders"] * PLATFORM_REV_PER_ORDER
df["non_ad_variable_cost_vnd"] = (
    df["orders"] * df["non_ad_cost_per_order"]
)
df["contribution_before_ads_vnd"] = (
    df["platform_revenue_vnd"] - df["non_ad_variable_cost_vnd"]
)
df["after_ad_contribution_vnd"] = (
    df["contribution_before_ads_vnd"] - df["ad_spend_vnd"]
)

assert df["non_ad_cost_per_order"].tolist() == [
    55_000, 80_000, 55_000, 70_000
]
assert df["contribution_per_order"].tolist() == [
    105_000, 80_000, 105_000, 90_000
]
assert df["after_ad_contribution_vnd"].tolist() == [
    1_500_000, -400_000, 2_400_000, 1_500_000
]

money_cols = [
    "gross_gbv_vnd", "refund_vnd", "net_booking_vnd",
    "partner_payout_vnd", "platform_revenue_vnd",
    "non_ad_variable_cost_vnd",
    "contribution_before_ads_vnd", "ad_spend_vnd",
    "after_ad_contribution_vnd",
]
totals = df[money_cols].sum()
assert totals["gross_gbv_vnd"] == 350_000_000
assert totals["refund_vnd"] == 35_000_000
assert totals["net_booking_vnd"] == 315_000_000
assert totals["partner_payout_vnd"] == 267_750_000
assert totals["platform_revenue_vnd"] == 56_000_000
assert totals["non_ad_variable_cost_vnd"] == 23_000_000
assert totals["contribution_before_ads_vnd"] == 33_000_000
assert totals["ad_spend_vnd"] == 28_000_000
assert totals["after_ad_contribution_vnd"] == 5_000_000

print("Marketing channel economics:")
print(df)
print("Money reconciled (VND):")
print(totals)
~~~

**Code tính từ số tổng đã cho**, không chứng minh canonical orders/clicks thật tồn tại. Ở production cần kiểm hai nguồn theo grain trước khi tạo bảng `df`: bảng spend độc lập với bảng order, attribution một order tối đa một kênh và refund đủ maturity.

### Tại sao dùng integer VND?

Khi dữ liệu gồm 100.000–1.000.000 VND/đơn, tính theo `int64` giúp tránh sai số float không cần thiết cho phép cộng tiền. Khi commission theo tỷ lệ tạo số lẻ, cần **quy tắc rounding của hợp đồng và hệ thống kế toán**, không tự cho rằng `round` mặc định luôn đúng với mọi currency.

## 31. Python: ngưỡng hòa vốn, tỷ lệ và tính tổng đúng mẫu số

Chạy tiếp từ `df` của mục 30:

~~~python
df["contribution_margin_on_platform_revenue"] = (
    df["contribution_before_ads_vnd"] /
    df["platform_revenue_vnd"]
)
df["platform_revenue_per_gross_gbv"] = (
    df["platform_revenue_vnd"] / df["gross_gbv_vnd"]
)
df["contribution_per_gross_gbv"] = (
    df["contribution_before_ads_vnd"] / df["gross_gbv_vnd"]
)

df["gross_gbv_roas"] = df["gross_gbv_vnd"] / df["ad_spend_vnd"]
df["revenue_roas"] = (
    df["platform_revenue_vnd"] / df["ad_spend_vnd"]
)
df["contribution_roas"] = (
    df["contribution_before_ads_vnd"] / df["ad_spend_vnd"]
)

# Hai công thức break-even đồng nhất về đơn vị.
df["break_even_revenue_roas"] = (
    1 / df["contribution_margin_on_platform_revenue"]
)
df["break_even_gbv_roas"] = (
    1 / df["contribution_per_gross_gbv"]
)
df["break_even_ad_spend_vnd"] = (
    df["contribution_before_ads_vnd"]
)
df["ad_spend_headroom_vnd"] = (
    df["break_even_ad_spend_vnd"] - df["ad_spend_vnd"]
)
df["attributed_break_even_pass"] = (
    df["after_ad_contribution_vnd"] >= 0
)

assert np.allclose(
    df["gross_gbv_roas"], [100/9, 12, 80/6, 50/3]
)
assert np.allclose(
    df["revenue_roas"], [16/9, 19.2/10, 12.8/6, 8/3]
)
assert np.allclose(
    df["contribution_roas"], [10.5/9, .96, 8.4/6, 4.5/3]
)
assert np.allclose(
    df["contribution_margin_on_platform_revenue"],
    [.65625, .50, .65625, .5625]
)
assert np.allclose(
    df["break_even_revenue_roas"],
    [160/105, 2., 160/105, 160/90]
)
assert np.allclose(
    df["break_even_gbv_roas"],
    [1_000_000/105_000, 12.5, 1_000_000/105_000,
     1_000_000/90_000]
)
assert df["break_even_ad_spend_vnd"].tolist() == [
    10_500_000, 9_600_000, 8_400_000, 4_500_000
]
assert df["attributed_break_even_pass"].tolist() == [
    True, False, True, True
]

total_spend = df["ad_spend_vnd"].sum()
total_revenue = df["platform_revenue_vnd"].sum()
total_gbv = df["gross_gbv_vnd"].sum()
total_contribution = df["contribution_before_ads_vnd"].sum()

overall_gbv_roas = total_gbv / total_spend
overall_revenue_roas = total_revenue / total_spend
overall_contribution_roas = total_contribution / total_spend
overall_contribution_margin = total_contribution / total_revenue
overall_break_even_revenue_roas = (
    1 / overall_contribution_margin
)

assert np.isclose(overall_gbv_roas, 12.5)
assert np.isclose(overall_revenue_roas, 2.0)
assert np.isclose(overall_contribution_roas, 33/28)
assert np.isclose(overall_contribution_margin, 33/56)
assert np.isclose(overall_break_even_revenue_roas, 56/33)

# Không dùng trung bình ROAS không trọng số.
spend_weights = df["ad_spend_vnd"] / total_spend
assert np.isclose(
    (spend_weights * df["gross_gbv_roas"]).sum(),
    overall_gbv_roas
)

print(df[[
    "channel", "gross_gbv_roas", "revenue_roas",
    "contribution_roas", "break_even_revenue_roas",
    "break_even_gbv_roas", "ad_spend_headroom_vnd",
    "attributed_break_even_pass"
]])
print("Portfolio gross ROAS:", overall_gbv_roas)
print("Portfolio revenue ROAS:", overall_revenue_roas)
print("Portfolio BE revenue ROAS:", overall_break_even_revenue_roas)
~~~

Khi dùng hàm cho dữ liệu thật, thêm guard: `spend>0`, `platform_revenue>0`, `contribution>0` trước khi lấy nghịch đảo margin. Không tự gán `BE_ROAS=0` ở những trường hợp **không thể hòa vốn** do contribution không dương.

## 32. Python: phân tích độ nhạy Social và phần chi thêm Search

~~~python
social = df.loc[
    df["channel"].eq("Social Discovery")
].iloc[0]
search = df.loc[
    df["channel"].eq("Search Intent")
].iloc[0]

n_social = int(social["orders"])
spend_social = int(social["ad_spend_vnd"])
gross_social = int(social["gross_gbv_vnd"])

def social_case(cm_per_order, ad_spend=10_000_000):
    contribution = n_social * cm_per_order
    return {
        "cm_per_order_vnd": cm_per_order,
        "contribution_vnd": contribution,
        "ad_spend_vnd": ad_spend,
        "after_ad_vnd": contribution - ad_spend,
        "gross_gbv_be_roas": GROSS_BOOKING_PER_ORDER / cm_per_order,
    }

cases = {
    "baseline": social_case(80_000),
    "variable_cost_down_5k": social_case(85_000),
    "variable_cost_up_10k": social_case(70_000),
    "refund_up_50k_commission_down": social_case(72_500),
    "ad_spend_down_same_orders": social_case(80_000, 9_600_000),
}

assert cases["baseline"]["after_ad_vnd"] == -400_000
assert cases["variable_cost_down_5k"]["after_ad_vnd"] == 200_000
assert cases["variable_cost_up_10k"]["after_ad_vnd"] == -1_600_000
assert cases["refund_up_50k_commission_down"]["after_ad_vnd"] == -1_300_000
assert cases["ad_spend_down_same_orders"]["after_ad_vnd"] == 0

for key, row in cases.items():
    print(key, row)

# Search: giả định tác động nhân quả của phần spend 2m tạo 20 đơn.
incremental_orders_search = 20
incremental_spend_search = 2_000_000
incremental_cm_search = (
    incremental_orders_search * search["contribution_per_order"]
)
incremental_net_search = (
    incremental_cm_search - incremental_spend_search
)
incremental_revenue_roas_search = (
    incremental_orders_search * PLATFORM_REV_PER_ORDER
    / incremental_spend_search
)

assert incremental_cm_search == 2_100_000
assert incremental_net_search == 100_000
assert np.isclose(incremental_revenue_roas_search, 1.6)
print("Search marginal illustrative net VND:", incremental_net_search)

# Buffer quản trị giả định: thêm 20% spend trên break-even.
BUFFER_RATE = .20
target_search_revenue_roas = (
    (1 + BUFFER_RATE) /
    search["contribution_margin_on_platform_revenue"]
)
assert np.isclose(target_search_revenue_roas, 1.2/.65625)
assert search["revenue_roas"] < target_search_revenue_roas
print("Search revenue-ROAS with buffer:", target_search_revenue_roas)
~~~

**Kịch bản không phải CI hoặc counterfactual đã quan sát.** Giảm spend từ 10 xuống 9,6 triệu mà vẫn giữ 120 đơn là **giả định phục vụ số học**. Không đổi ngân sách dựa chỉ trên kết quả `cases` khi chưa đo mối liên hệ giữa spend và incremental orders.

## 33. Python: Retargeting có attributed margin dương nhưng incremental margin giả định âm

~~~python
retargeting = df.loc[
    df["channel"].eq("Retargeting")
].iloc[0]

attributed_orders = int(retargeting["orders"])  # 50
incremental_orders_hypothetical = 20            # Giả định, chưa đo
retargeting_ad_spend = int(retargeting["ad_spend_vnd"])  # 3m
retargeting_cm_per_order = int(
    retargeting["contribution_per_order"]
)

attributed_cm = (
    attributed_orders * retargeting_cm_per_order
)
incremental_cm_hypothetical = (
    incremental_orders_hypothetical * retargeting_cm_per_order
)
attributed_net = attributed_cm - retargeting_ad_spend
incremental_net_hypothetical = (
    incremental_cm_hypothetical - retargeting_ad_spend
)

irevenue_roas_hypothetical = (
    incremental_orders_hypothetical * PLATFORM_REV_PER_ORDER
    / retargeting_ad_spend
)

required_incremental_orders_expected = (
    retargeting_ad_spend / retargeting_cm_per_order
)

assert attributed_cm == 4_500_000
assert attributed_net == 1_500_000
assert incremental_cm_hypothetical == 1_800_000
assert incremental_net_hypothetical == -1_200_000
assert np.isclose(irevenue_roas_hypothetical, 3.2/3)
assert np.isclose(required_incremental_orders_expected, 100/3)

print("Attributed net VND:", attributed_net)
print("Hypothetical incremental net VND:", incremental_net_hypothetical)
print("Hypothetical iRevenueROAS:", irevenu_roas_hypothetical)
print("Expected incremental orders for BE:", required_incremental_orders_expected)
~~~

**Tuyệt đối không sửa nhãn `incremental_orders_hypothetical` thành `incremental_orders_observed`.** Bảng bốn kênh ban đầu không có holdout. Mô phỏng này chỉ cho thấy **vì sao không thể dùng ROAS 16,67× để cam kết hiệu quả nhân quả**.

## 34. R: tái lập bảng kênh và các ngưỡng trong cùng đơn vị

Đoạn R dùng **base R**, không cần tệp ngoài:

~~~r
d <- data.frame(
  channel = c(
    "Search Intent", "Social Discovery",
    "Affiliate Partners", "Retargeting"
  ),
  orders = c(100, 120, 80, 50),
  ad_spend_vnd = c(9000000, 10000000, 6000000, 3000000),
  non_ad_variable_cost_per_order = c(55000, 80000, 55000, 70000),
  stringsAsFactors = FALSE
)

gross_per_order <- 1000000
refund_per_order <- 100000
net_booking_per_order <- gross_per_order - refund_per_order
commission_per_order <- net_booking_per_order * .15
platform_revenue_per_order <- commission_per_order + 25000
partner_payout_per_order <- net_booking_per_order - commission_per_order

stopifnot(
  nrow(d) == 4L,
  !anyDuplicated(d$channel),
  sum(d$orders) == 350,
  sum(d$ad_spend_vnd) == 28000000,
  net_booking_per_order == 900000,
  platform_revenue_per_order == 160000,
  partner_payout_per_order == 765000
)

d$gross_gbv_vnd <- d$orders * gross_per_order
d$net_booking_vnd <- d$orders * net_booking_per_order
d$platform_revenue_vnd <- d$orders * platform_revenue_per_order
d$non_ad_variable_cost_vnd <- (
  d$orders * d$non_ad_variable_cost_per_order
)
d$contribution_vnd <- (
  d$platform_revenue_vnd - d$non_ad_variable_cost_vnd
)
d$after_ad_vnd <- d$contribution_vnd - d$ad_spend_vnd

d$gbv_roas <- d$gross_gbv_vnd / d$ad_spend_vnd
d$revenue_roas <- d$platform_revenue_vnd / d$ad_spend_vnd
d$contribution_roas <- d$contribution_vnd / d$ad_spend_vnd
d$margin <- d$contribution_vnd / d$platform_revenue_vnd
d$revenue_roas_be <- 1 / d$margin
d$gbv_roas_be <- d$gross_gbv_vnd / d$contribution_vnd
d$spend_be_vnd <- d$contribution_vnd

stopifnot(
  identical(as.numeric(d$after_ad_vnd),
            c(1500000, -400000, 2400000, 1500000)),
  isTRUE(all.equal(d$margin, c(.65625,.50,.65625,.5625))),
  isTRUE(all.equal(d$revenue_roas_be,
                   c(160/105, 2, 160/105, 160/90))),
  isTRUE(all.equal(d$gbv_roas_be,
                   c(1000/105, 12.5, 1000/105, 1000/90))),
  sum(d$gross_gbv_vnd) == 350000000,
  sum(d$net_booking_vnd) == 315000000,
  sum(d$platform_revenue_vnd) == 56000000,
  sum(d$non_ad_variable_cost_vnd) == 23000000,
  sum(d$contribution_vnd) == 33000000,
  sum(d$after_ad_vnd) == 5000000
)

total_revenue_roas <- (
  sum(d$platform_revenue_vnd) / sum(d$ad_spend_vnd)
)
total_margin <- (
  sum(d$contribution_vnd) / sum(d$platform_revenue_vnd)
)
total_be_revenue_roas <- 1 / total_margin

stopifnot(
  isTRUE(all.equal(total_revenue_roas, 2.0)),
  isTRUE(all.equal(total_margin, 33/56)),
  isTRUE(all.equal(total_be_revenue_roas, 56/33))
)

print(d)
cat("Portfolio revenue ROAS:", total_revenue_roas, "\n")
cat("Portfolio BE revenue ROAS:", total_be_revenue_roas, "\n")
~~~

**Không yêu cầu Kênh A/B phân phối độc lập** để cộng đúng tiền của tập orders đã gán duy nhất. Nhưng muốn **ước lượng tác động ads**, vẫn cần unit randomization, dữ liệu holdout và kiểm interference.
## 35. PostgreSQL: quy gán *một order cho một paid click* rồi mới ghép spend

Để xử lý nguồn thật, giả sử có bốn bảng chuẩn hóa **minh họa**, không khẳng định chúng tồn tại trong hệ thống:

- `canonical_paid_clicks(snapshot_id, click_id, user_id, channel, clicked_at)`: một click logic/ID hợp lệ, event-time, khử retry.
- `canonical_completed_orders(snapshot_id, order_id, user_id, completed_at, gross_booking_vnd, service_fee_vnd, commission_rate, non_ad_variable_cost_vnd)`: **một hàng/order** COMPLETED hợp lệ tại snapshot.
- `canonical_refunds(snapshot_id, refund_id, order_id, refund_vnd, recorded_at)`: refund logical từng dòng; có thể nhiều refund/order.
- `paid_media_spend_daily(snapshot_id, spend_day_local, channel, campaign_id, spend_vnd)`: **một hàng/campaign/day/channel** đã đối soát, tất cả spend bao gồm cả impressions/clicks không chuyển đổi.

**Định nghĩa:** paid click từ tháng 10, order hoàn tất trong **7×24 giờ** kể từ paid click, refund đầy đủ theo snapshot 22/11. Order attribution dùng **last eligible paid click** trên một user. Bảng spend cộng độc lập theo cùng kênh/cửa sổ campaign.

~~~sql
WITH
p AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS touch_start,
        TIMESTAMPTZ '2026-11-01 00:00:00+07' AS touch_end,
        TIMESTAMPTZ '2026-11-08 00:00:00+07' AS last_outcome_bound,
        TIMESTAMPTZ '2026-11-22 00:00:00+07' AS data_as_of,
        '2026-11-22T00:00:00+07'::text AS snapshot_id
),
eligible_clicks AS (
    SELECT
        c.click_id, c.user_id, c.channel, c.clicked_at
    FROM canonical_paid_clicks AS c
    CROSS JOIN p
    WHERE c.snapshot_id = p.snapshot_id
      AND c.clicked_at >= p.touch_start
      AND c.clicked_at < p.touch_end
      AND c.channel IN (
          'Search Intent', 'Social Discovery',
          'Affiliate Partners', 'Retargeting'
      )
),
completed AS (
    SELECT
        o.order_id, o.user_id, o.completed_at,
        o.gross_booking_vnd, o.service_fee_vnd,
        o.commission_rate, o.non_ad_variable_cost_vnd
    FROM canonical_completed_orders AS o
    CROSS JOIN p
    WHERE o.snapshot_id = p.snapshot_id
      AND o.completed_at >= p.touch_start
      AND o.completed_at < p.last_outcome_bound
),
refund_per_order AS (
    SELECT
        r.order_id,
        SUM(r.refund_vnd) AS total_refund_vnd
    FROM canonical_refunds AS r
    CROSS JOIN p
    WHERE r.snapshot_id = p.snapshot_id
      AND r.recorded_at < p.data_as_of
    GROUP BY r.order_id
),
attributed_orders AS (
    SELECT
        o.*,
        c.channel
    FROM completed AS o
    JOIN LATERAL (
        SELECT e.channel
        FROM eligible_clicks AS e
        WHERE e.user_id = o.user_id
          AND e.clicked_at <= o.completed_at
          AND o.completed_at < e.clicked_at + INTERVAL '7 days'
        ORDER BY e.clicked_at DESC, e.click_id DESC
        LIMIT 1
    ) AS c ON TRUE
),
order_financials AS (
    SELECT
        a.order_id,
        a.channel,
        a.gross_booking_vnd,
        COALESCE(r.total_refund_vnd, 0) AS refund_vnd,
        a.gross_booking_vnd
          - COALESCE(r.total_refund_vnd, 0)
          AS net_booking_vnd,
        ROUND(
            (a.gross_booking_vnd - COALESCE(r.total_refund_vnd, 0))
            * a.commission_rate
        ) + a.service_fee_vnd AS platform_revenue_vnd,
        a.non_ad_variable_cost_vnd
    FROM attributed_orders AS a
    LEFT JOIN refund_per_order AS r
      ON r.order_id = a.order_id
),
orders_by_channel AS (
    SELECT
        channel,
        COUNT(*) AS completed_orders,
        SUM(gross_booking_vnd) AS gross_gbv_vnd,
        SUM(refund_vnd) AS refund_vnd,
        SUM(net_booking_vnd) AS net_booking_vnd,
        SUM(platform_revenue_vnd) AS platform_revenue_vnd,
        SUM(non_ad_variable_cost_vnd) AS non_ad_variable_cost_vnd,
        SUM(platform_revenue_vnd - non_ad_variable_cost_vnd)
          AS contribution_vnd
    FROM order_financials
    GROUP BY channel
),
spend_by_channel AS (
    SELECT
        s.channel,
        SUM(s.spend_vnd) AS ad_spend_vnd
    FROM paid_media_spend_daily AS s
    CROSS JOIN p
    WHERE s.snapshot_id = p.snapshot_id
      AND s.spend_day_local >= DATE '2026-10-01'
      AND s.spend_day_local < DATE '2026-11-01'
      AND s.channel IN (
          'Search Intent', 'Social Discovery',
          'Affiliate Partners', 'Retargeting'
      )
    GROUP BY s.channel
)
SELECT
    COALESCE(o.channel, s.channel) AS channel,
    COALESCE(o.completed_orders, 0) AS completed_orders,
    COALESCE(o.gross_gbv_vnd, 0) AS gross_gbv_vnd,
    COALESCE(o.platform_revenue_vnd, 0) AS platform_revenue_vnd,
    COALESCE(o.non_ad_variable_cost_vnd, 0)
        AS non_ad_variable_cost_vnd,
    COALESCE(o.contribution_vnd, 0) AS contribution_vnd,
    COALESCE(s.ad_spend_vnd, 0) AS ad_spend_vnd,
    COALESCE(o.contribution_vnd, 0)
      - COALESCE(s.ad_spend_vnd, 0)
      AS after_ad_contribution_vnd,
    CASE
        WHEN COALESCE(s.ad_spend_vnd, 0) > 0
        THEN ROUND(
            o.gross_gbv_vnd::numeric / s.ad_spend_vnd, 4
        )
        ELSE NULL
    END AS gross_gbv_roas,
    CASE
        WHEN COALESCE(s.ad_spend_vnd, 0) > 0
        THEN ROUND(
            o.platform_revenue_vnd::numeric / s.ad_spend_vnd, 4
        )
        ELSE NULL
    END AS revenue_roas,
    CASE
        WHEN COALESCE(o.contribution_vnd, 0) > 0
        THEN ROUND(
            o.platform_revenue_vnd::numeric / o.contribution_vnd,
            4
        )
        ELSE NULL
    END AS break_even_revenue_roas
FROM orders_by_channel AS o
FULL OUTER JOIN spend_by_channel AS s
  ON o.channel = s.channel
ORDER BY channel;
~~~

### Điều kiện phải kiểm ở nguồn, không chỉ trong SELECT

1. `order_id` là **một dòng COMPLETED** trong `completed`. Retry hoặc nhiều trạng thái cùng order phải được canonicalize trước.
2. `refund_per_order` gom **nhiều refund/order** trước khi join. Nếu refund vượt gross hoặc âm bất thường, **dừng/quarantine và báo riêng**, không âm thầm cho qua.
3. `commission_rate` là **0,15**, không phải 15; `service_fee_vnd` có chính sách hoàn và revenue recognition đúng cutoff.
4. `non_ad_variable_cost_vnd` không chứa ad spend/affiliate fee đã xuất hiện ở bảng spend, và đã xử lý risk/chargeback theo business policy.
5. Click được quy theo `clicked_at`, không `ingested_at`; có quy tắc same-user và xử lý cross-device identity.
6. `LATERAL ... LIMIT 1` chọn **một** last eligible click/order để tránh nhiều kênh cộng cùng một order. Nếu user có nhiều order, mỗi order có thể được gán theo contract riêng.
7. Bảng `paid_media_spend_daily` được cộng độc lập; không join spend theo ngày vào orders rồi `SUM(spend_vnd)` nhiều lần.
8. Ad spend là **toàn bộ chi phí truyền thông phù hợp** trong kỳ, bao gồm click không tạo đơn; không chỉ chi phí click chuyển đổi.
9. Snapshot của spend, click, order, refund phải phản ánh **cùng data-as-of** hoặc có reconciliation; không tự ghép báo cáo platform hiện tại với order ledger lịch sử không version.
10. `FULL OUTER JOIN` làm lộ kênh **chi tiền nhưng không có order**. Nếu spend=0, ROAS là **NULL/N/A**; nếu platform revenue=0, BE-revenue-ROAS không có nghĩa như kênh bình thường.
11. Nếu order được hoàn sau 22/11 hoặc xác nhận hoàn tất muộn, phải **restatement/version**, không lén thay số cũ.
12. Query tính **attributed profitability**, không ước lượng causal incrementality hoặc khách mới duy nhất.

**Không kỳ vọng SQL tự tạo ra đúng bốn dòng 350 orders trừ khi các bảng nguồn thực có dữ liệu và contract giống ca.** Python/R ở trên là bài tính số học theo bảng giả định; SQL trình bày pipeline production có thể dùng để tái tạo bảng ở đúng grain.

## 36. QA và các cổng phê duyệt trước khi công bố ngưỡng ROAS

| Cổng | Câu hỏi kiểm tra | Nếu sai sẽ làm gì? |
| --- | --- | --- |
| **Source of truth** | Đơn COMPLETED thật, order ID duy nhất? | Dừng tính và reconcile order states |
| **Refund maturity** | Refund/chargeback hết độ trễ tại cutoff? | Gắn provisional, đợi/điều chỉnh snapshot |
| **Principal vs agent** | Revenue 160k là hợp đồng đúng? | Đánh giá lại revenue recognition |
| **Currency/tax** | VND, tax gross/net thống nhất? | Chuẩn hóa và công bố unit |
| **Commission base** | 15% trên net 900k? | Sửa waterfall/contract |
| **Variable costs** | Không trùng ad spend, có support/risk/subsidy? | Gỡ double counting/thiếu cost |
| **Spend ledger** | 28m spend đủ mọi paid delivery Oct, không trùng campaign? | Reconcile platform invoices |
| **Attribution** | Một order tối đa một kênh, click cohort Oct? | Dừng cộng totals nếu duplicate credit |
| **Window** | 7d touch→completed, 14d refund lag, as-of 22/11? | Không so cohort chưa mature |
| **Device/identity** | Cross-device mapping và bot/test ổn định? | Khử trùng / đánh dấu nguồn thiếu |
| **Margin** | \(m=C/R\) cùng tử số R của revenue ROAS? | Không dùng \(1/m\) trước khi thống nhất |
| **BE threshold** | Gross ROAS dùng \(C/G\), không dùng \(C/R\)? | Sửa cột mục tiêu |
| **Portfolio** | 350 orders, 350m gross, 56m revenue, 33m CM, 28m spend? | Investigate reconciliation |
| **Causality** | Đã có holdout/incremental estimate? | Gắn nhãn attributed, không causal |
| **Risk** | Margin/spend giảm chất lượng khi scale? | Thêm sensitivity và guardrails |
| **Ownership** | Finance xác nhận costs; Marketing xác nhận spend; Analytics xác nhận model? | Chưa công bố nếu thiếu người duyệt |

**Đặc biệt:** số lượng đơn attribution tăng có thể chỉ do **window dài hơn**, không phải tác động quảng cáo tốt hơn. Nếu hai kênh dùng cửa sổ khác nhau, so ROAS rất dễ sai ngay cả trước khi tính margin.

## 37. Decision memo minh họa cho đội marketing

> **Câu hỏi:** Trong ca học tập bốn kênh quảng cáo cho ứng dụng thuê tài sản, ROAS gộp nào đủ để trang trải chi phí với biên đóng góp hiện tại?  
> **Phạm vi:** Spend chiến dịch tháng 10/2026; 350 order COMPLETED được gán cho last eligible paid click trong 7 ngày; data-as-of 22/11/2026; số liệu và hợp đồng đều giả định.  
> **Định nghĩa:** Một order có gross GBV **1 triệu VND**, net booking **900.000**, platform revenue theo hợp đồng agent **160.000**; non-ad variable costs **55–80 nghìn VND/đơn** tùy kênh.  
> **Kết quả:** 350 triệu GBV, 56 triệu platform revenue, 23 triệu non-ad variable costs, 33 triệu contribution trước ads và 28 triệu spend → **+5 triệu VND đóng góp sau ads theo attribution**, không là lợi nhuận ròng hay hiệu ứng nhân quả.  
> **Ngưỡng:** Search/Affiliate cần gross GBV-ROAS **9,52×**; Social **12,50×**; Retargeting **11,11×** theo economics hiện tại. Social thực **12,00×**, dẫn đến **−0,4 triệu**, dù cao hơn Search thực **11,11×** (Search **+1,5 triệu**).  
> **Rủi ro:** Retargeting có ROAS **16,67×** và +1,5 triệu attributed, nhưng nếu chỉ **20/50 đơn** thực sự incremental, contribution tăng thêm trước ads chỉ 1,8 triệu, ròng sau ads **−1,2 triệu** theo kịch bản. Chưa có bằng chứng nhân quả thực tế.  
> **Đề xuất:** Trước hết đối soát refund/chi phí/tracking và kiểm tính đồng nhất của attribution; đo incremental ROAS bằng holdout khi khả thi, kiểm phần spend biên, supply/cancellation/support; **không tự tăng/tắt kênh chỉ vì ROAS được quy gán**.  
> **Giới hạn:** Giá trị đơn đồng nhất để dễ kiểm toán, số liệu mẫu nhỏ/giả định, chưa có uncertainty từ dữ liệu user, fixed costs hoặc CLV dài hạn.

**Thông điệp quản trị:** ROAS cao không đủ nếu **mỗi đồng doanh thu có ít đóng góp để trả quảng cáo**, và ROAS quy gán không đủ để nói quảng cáo **gây ra** doanh thu.

## 38. Những lỗi phân tích thường gặp

| Phát biểu/thao tác sai | Vì sao có vấn đề? | Cách làm đúng |
| --- | --- | --- |
| “ROAS 12× nghĩa lợi nhuận gấp 12 lần chi phí ads” | ROAS dùng GBV gross, không phải profit | Ghi rõ numerator và công thức contribution |
| “Biên lợi nhuận 50% nên 120 triệu GBV tạo 60 triệu CM” | 50% là margin **trên platform revenue**, không trên GBV | CM Social = 19,2m×50%=9,6m |
| “Tất cả kênh cần ROAS 2× là đủ” | Channel variable costs khác | Dùng \(1/m_j\) cùng numerator |
| “Search ROAS 11,11× thấp hơn Social 12× nên nên cắt Search” | Social lỗ contribution sau ads | So ROAS với ngưỡng kênh và CM−ads |
| “Tổng ROAS là average bốn ROAS” | Bỏ trọng số spend | Total GBV / total spend =12,5× |
| “Chi thêm 1,5m Search chắc vẫn có lời” | Headroom hiện tại không là marginal profitability | Ước lượng response curve và incremental CM |
| “Tất cả 50 đơn Retargeting do ads tạo ra” | Attribution ≠ incrementality | Holdout và CI trên outcome |
| “Có 20 incremental orders thì doanh thu tăng 20 triệu của nền tảng” | 20 triệu chỉ là gross GBV | Platform revenue 3,2m; CM 1,8m |
| “Đã trừ affiliate commission trong spend thì còn phải trừ non-ad cost nữa” | Có thể double count | Khoanh scope chi phí và đối soát |
| “Refund tăng mà gross ROAS không đổi nên profit không đổi” | Refund giảm net booking, commission, CM | Recompute contribution theo order |
| “CPA/đơn là CAC/khách mới” | Grain order khác new user | Cần acquisition cohort IDs |
| “Clicks nhiều hơn nghĩa đơn mới tăng thêm” | Có thể click từ khách vốn định mua | Randomized incrementality/causal design |
| “Đổi window 1d→7d vẫn so ROAS trực tiếp” | Attribution outcome horizon khác | Chuẩn hóa cửa sổ và maturity |
| “Social âm 0,4m nên chắc phải tắt” | Chưa có causal lift và CLV/halo | Đánh giá có kiểm soát |
| “ROAS âm/0 khi spend bằng 0” | Ratio không xác định | N/A; xét CM, scope riêng |
| “Một order gán cả Search và Social rồi cộng doanh thu” | Double counting | Attribution độc quyền hoặc fractional weights tổng≤1 |
| “Khoản thu hộ đối tác là doanh thu nền tảng” | Agent revenue recognition khác | Reconcile partner payout và commission |
| “Margin 0 nên ngưỡng revenue ROAS là 0×” | Không có contribution trả ads | Ghi không thể hòa vốn với spend dương |
| “Chỉ dùng p-value của test holdout” | Chưa xét size/CI/guardrails | Báo effect VND, CI và business threshold |
| “Bỏ chi phí support để làm ROAS tốt hơn” | Che biến phí thật | Đưa đủ cost theo policy, QA |
| “Chỉ lấy ad spend click ra order” | Bỏ spend không chuyển đổi | Tất cả spend liên quan campaign |
| “Số +5m là net income công ty” | Chưa trừ overhead/thuế và chưa incremental | Gọi attributed contribution after ads |
| “Giảm ngân sách vẫn giữ y nguyên 120 đơn” | Giả định không kiểm chứng | Dùng làm sensitivity, không forecast |
| “Margin trung bình của kênh không cần weighted” | Đơn có revenue khác nhau | CM total / platform revenue total |
| “Theo số tổng có thể tính CI causal cho ROAS” | Không có đơn vị thí nghiệm/phân tán | Thiết kế/thu dữ liệu user/geo và holdout |
## 39. Bài tập thực hành — ROAS, biên và ngưỡng chi tiêu hòa vốn

**Dùng duy nhất bộ số liệu bốn kênh ở mục 6**, waterfall ở mục 4 và biến phí ở mục 5. Tất cả đơn đã được gán cho một kênh theo quy tắc đã chốt; không tạo thêm order để cộng vào tổng. Các câu hỏi “nếu” là **kịch bản độc lập**.

### Phần A — phân biệt thước đo

1. Một đơn gross GBV 1.000.000 VND, refund 100.000 VND. Net booking value là bao nhiêu?
2. Với 15% commission trên net booking và 25.000 service fee, doanh thu nền tảng trên đơn là bao nhiêu?
3. Partner payout là bao nhiêu? Kiểm cash collected sau refund bằng payout + platform revenue.
4. `t_{\mathrm{gross}}` = recognized revenue/gross GBV trong bộ số là bao nhiêu?
5. Vì sao 15% commission rate không được coi ngay là tỷ lệ platform revenue/gross GBV?
6. Với Search non-ad variable costs 55.000/đơn, contribution trước ads mỗi đơn bằng bao nhiêu?
7. Với Social non-ad variable costs 80.000/đơn, contribution/order là bao nhiêu?
8. Giải thích khác nhau giữa `gross_gbv_roas`, `revenue_roas`, `contribution_roas`, `after_ad_contribution_vnd`.
9. Có thể tính CAC/new customer từ bảng bốn kênh không? Vì sao?
10. Vì sao spend phải gồm quảng cáo **không tạo order**?

### Phần B — tính số bốn kênh

11. Tính revenue và contribution trước ads của Search và Social từ orders, revenue/order và variable costs.
12. Tính gross GBV-ROAS và revenue-ROAS của Search (100 đơn, 9 triệu spend).
13. Tính gross GBV-ROAS và revenue-ROAS của Social (120 đơn, 10 triệu spend).
14. Tính contribution ROAS của Search/Social và số dư sau ads mỗi kênh.
15. Tính revenue, variable costs, contribution và số dư sau ads của Affiliate.
16. Tính revenue, variable costs, contribution và số dư sau ads của Retargeting.
17. Tính tổng orders, gross GBV, net booking, platform revenue và spend cho bốn kênh.
18. Tính tổng non-ad variable costs, contribution trước ads, và số dư sau ads.
19. Vì sao tổng gross GBV-ROAS phải là **350/28** thay vì trung bình không trọng số ROAS bốn kênh?
20. Tại sao Social gross GBV-ROAS 12× cao hơn Search nhưng Social lại có số dư sau ads âm?

### Phần C — ngưỡng hòa vốn và tối ưu biên

21. Chứng minh từ \(P=Rm-A\) rằng ngưỡng revenue-ROAS hòa vốn là \(1/m\).
22. Tính \(m=C/R\) của Search, Social, Affiliate, Retargeting.
23. Tính ngưỡng revenue-ROAS hòa vốn của bốn kênh.
24. Tính gross-GBV ROAS hòa vốn của Social từ \(t=16\%\), \(m=50\%\).
25. Tính gross-GBV ROAS hòa vốn của Search và Retargeting từ \(C/G\).
26. Nếu dashboard dùng net booking thay gross GBV, ngưỡng net-GBV ROAS hòa vốn của Search là bao nhiêu?
27. Tính mức chi hòa vốn và headroom/shortfall của từng kênh khi giữ nguyên số orders và unit economics.
28. Social cần bao nhiêu order ở CM 80.000/đơn để hòa vốn nếu spend vẫn 10 triệu?
29. Tính contribution margin toàn portfolio và ngưỡng revenue-ROAS hòa vốn toàn portfolio.
30. Nếu muốn đệm 20% trên ad spend, ngưỡng revenue-ROAS mục tiêu của Search là bao nhiêu? Nó có đạt mức đó không?

### Phần D — giới hạn attribution, độ nhạy và quyết định

31. Giả sử Search chi thêm 2 triệu **gây thêm thật 20 đơn**, CM/order 105.000. Tính incremental CM, incremental net và marginal revenue-ROAS.
32. Nếu cùng 2 triệu chỉ gây thêm 10 đơn, incremental net bằng bao nhiêu?
33. Retargeting có 50 attributed orders nhưng một holdout giả định chỉ cho 20 incremental orders: tính incremental contribution, incremental net after ads và iRevenueROAS.
34. Vì sao kết quả câu 33 không phải số liệu quan sát của bốn kênh ban đầu?
35. Với Social, nếu biến phí giảm 5.000/đơn và mọi thứ khác giữ nguyên, số dư sau ads là bao nhiêu?
36. Nếu refund mỗi đơn Social tăng thêm 50.000, còn commission 15% trên net booking, service fee 25.000 và biến phí 80.000, contribution/order và số dư sau ads là bao nhiêu?
37. Nêu hai tình huống có thể khiến attributed ROAS tăng dù incremental contribution không tăng.
38. Đề xuất một thiết kế holdout cho Retargeting, gồm unit randomization, primary metric, ITT và guardrails.
39. Vì sao `COUNT(DISTINCT order_id)` không tự chữa được lỗi `SUM(gross_booking_vnd)` khi join 2 refunds × 3 cost rows?
40. Viết memo **120–180 từ**: giải thích ROAS gộp, biên, Social/Retargeting, ngưỡng hòa vốn, rủi ro và kế hoạch kiểm chứng.

## 40. Tự đối chiếu bài tập

1. \(\boxed{900.000\ \mathrm{VND}}\).
2. Commission \(0,15(900.000)=135.000\); doanh thu nền tảng **160.000 VND**.
3. Payout **765.000 VND**; cash khách sau refund **925.000 VND = 765.000 + 160.000**.
4. \(160.000/1.000.000=\boxed{16\%}\).
5. Commission 15% trên **net 900.000**, còn platform revenue thêm **25.000 phí dịch vụ**; gross GBV chưa trừ refund.
6. \(\boxed{105.000\ \mathrm{VND/order}}\).
7. \(\boxed{80.000\ \mathrm{VND/order}}\).
8. Ba ROAS là gross GBV/spend, platform revenue/spend và contribution trước ads/spend; số dư là **contribution−ad spend**, đơn vị VND.
9. **Không**: chưa có unique new users, chỉ có **attributed completed orders**, có thể nhiều đơn/user.
10. Spend toàn chiến dịch được bỏ ra để tạo cơ hội chuyển đổi; chỉ giữ click/order thành công làm denominator thấp giả.
11. Search revenue **16m**, CM **10,5m**; Social revenue **19,2m**, CM **9,6m**.
12. Search gross \(100/9\approx\boxed{11,11×}\), revenue \(16/9\approx\boxed{1,78×}\).
13. Social gross \(120/10=\boxed{12,00×}\), revenue \(19,2/10=\boxed{1,92×}\).
14. Search CMROAS \(10,5/9\approx1,17×\), net **+1,5m**; Social CMROAS \(9,6/10=0,96×\), net **−0,4m**.
15. Affiliate revenue **12,8m**, variable **4,4m**, CM **8,4m**, net **+2,4m VND**.
16. Retargeting revenue **8,0m**, variable **3,5m**, CM **4,5m**, net **+1,5m VND**.
17. **350 orders**, gross GBV **350m**, net booking **315m**, platform revenue **56m**, spend **28m VND**.
18. Variable **23m**, contribution trước ads **33m**, after ads **+5m VND**.
19. Tổng ROAS = **total gross/total spend =12,50×**, không phải mean bốn tỷ lệ: spend mỗi kênh khác nhau.
20. Social CM/order **80k**, Search **105k**; khác **contribution margin**, nên Social ROAS cao hơn vẫn chưa bù spend.
21. \(P=Rm-A=0\Rightarrow R/A=1/m\) với \(m>0,A>0\).
22. Search **65,625%**, Social **50%**, Affiliate **65,625%**, Retargeting **56,25%**.
23. Search **1,524×**, Social **2,00×**, Affiliate **1,524×**, Retargeting **1,778×**.
24. \(1/(0,16\times0,50)=\boxed{12,50×}\).
25. Search \(1.000.000/105.000\approx\boxed{9,52×}\); Retarget \(1.000.000/90.000\approx\boxed{11,11×}\).
26. \(900.000/105.000\approx\boxed{8,57×}\) net-GBV ROAS.
27. Mức chi BE: Search **10,5m**, Social **9,6m**, Affiliate **8,4m**, Retarget **4,5m**. Headroom: **+1,5m; −0,4m; +2,4m; +1,5m**.
28. \(10.000.000/80.000=\boxed{125\ \text{orders}}\), thêm **5** so 120 hiện có trong phép tính tĩnh.
29. \(m_{all}=33/56\approx\boxed{58,93\%}\), ngưỡng revenue ROAS \(56/33\approx\boxed{1,697×}\).
30. \(1,2/0,65625\approx\boxed{1,83×}\), Search thực **1,78×**, **không** đạt đệm dù trên hòa vốn.
31. \(\Delta C=20(105.000)=\boxed{2,1m}\), \(\Delta P=+0,1m\), marginal revenue ROAS \(20(160.000)/2m=\boxed{1,60×}\).
32. \(10(105.000)-2.000.000=\boxed{-0,95m\ \text{VND}}\).
33. Incremental CM \(20(90.000)=\boxed{1,8m}\); net \(1,8-3=\boxed{-1,2m}\); incremental revenue ROAS \(20(160.000)/3m\approx\boxed{1,067×}\).
34. 20 đơn tăng thêm là **kịch bản giả định holdout**, không có randomized experiment trong bảng quan sát.
35. CM/order 85.000, 120 đơn CM **10,2m**, net **+0,2m**.
36. Refund mới 150.000 → net booking 850.000, commission **127.500**, revenue **152.500**, CM **72.500**; 120 đơn CM **8,7m**, net **−1,3m**.
37. Ví dụ đổi attribution window từ 1d→7d, platform view-through double credit, retarget khách sắp mua, cross-channel cannibalization, spend nguồn thiếu, refund chưa mature.
38. Ví dụ random theo user đủ điều kiện **trước ad exposure**, Control suppression, primary incremental **contribution/user theo ITT**, đo đúng outcome window, guardrails refunds/support/organic cannibalization và cost; báo CI và SRM.
39. `COUNT(DISTINCT order_id)` chỉ bảo vệ **count**, trong khi `SUM(gross_booking_vnd)` sau join nhiều refund/cost vẫn nhân số lần; phải aggregate từng nguồn **theo order** trước.
40. Memo đạt nếu nêu đầy đủ Social **12× gross ROAS nhưng CMROAS0,96×/−0,4m**, Search **11,11×/+1,5m**, ngưỡng Social **12,5×** gross, Retargeting **16,67× attributed** chưa đo incremental, số tổng +5m chỉ là **attributed contribution after ads**, và bước tiếp QA + holdout/marginal analysis.

## 41. Checklist sử dụng trong báo cáo hiệu quả kênh marketing

~~~text
ĐỊNH NGHĨA / CỬA SỔ
[ ] ROAS có nhãn gross GBV / net booking / platform revenue?
[ ] Công ty là agent/principal theo hợp đồng đã xác minh?
[ ] Commission base, service fee, refund, currency và tax rõ?
[ ] Order COMPLETED canonical, không dùng click/booking_start thay order?
[ ] Paid touches trong cohort time window và last-click policy có version?
[ ] Outcome 7d và refund maturation đủ theo data_as_of?
[ ] Spend cùng phạm vi/cửa sổ với tập click attributed, gồm cả zero-conversion?
[ ] Một order tối đa một channel hoặc fractional weights tổng <= 1?
[ ] Không cộng gross reported revenue trùng nhau giữa ad platforms?

KINH TẾ ĐƠN HÀNG
[ ] Gross GBV, net booking, partner payout, revenue đối soát?
[ ] Non-ad variable costs bao gồm payment, support, risk, subsidy?
[ ] Chi phí marketing không bị trừ hai lần trong variable và spend?
[ ] Revenue/order và variable/order đúng đơn vị VND?
[ ] Margin = contribution trước ads / platform revenue?
[ ] Gross ROAS BE = gross GBV / contribution (nếu CM>0)?
[ ] Revenue ROAS BE = platform revenue / contribution (nếu CM>0)?
[ ] Trường hợp spend 0, revenue 0, CM<=0 được hiển thị N/A?
[ ] Bảng tổng dùng sum(values)/sum(spend), không average ROAS?
[ ] Tổng 350 orders, 350m GBV, 56m revenue, 33m CM, 28m spend?
[ ] Contribution after ads không gọi là net profit kế toán?

NGÂN SÁCH VÀ INCREMENTALITY
[ ] BE spend tại output hiện tại không bị dùng như ngân sách tối ưu kỳ tới?
[ ] Marginal contribution và marginal spend được xem riêng bình quân?
[ ] Attributed orders khác incremental orders được nhấn mạnh?
[ ] Có holdout/geo-lift hợp lệ khi đưa ra causal recommendation?
[ ] ITT theo assignment, không lọc theo người click/đã mua?
[ ] Có SRM, overlap, spillover, cannibalization và supply checks?
[ ] Các kịch bản chỉ là sensitivity, không được gọi là CI?
[ ] CI/effect sizes về contribution VND và guardrails được báo?
[ ] Có risk buffer/decision threshold và người phê duyệt?
[ ] Khi mở rộng ngân sách, kiểm CPM/CPC/CPA/CLV/margin drift?

NGUỒN DỮ LIỆU / GOVERNANCE
[ ] Refund và order adjustment ledger được aggregate theo order ID?
[ ] Không nhân spend do join với orders/clicks nhiều hàng?
[ ] Snapshot order/spend/click/refund cùng as-of có thể truy vết?
[ ] Finance xác nhận revenue recognition và cost allocation?
[ ] Marketing xác nhận spend và ad attribution platform/reconciliation?
[ ] Data team xác nhận KPI grain, schema, time windows và completeness?
[ ] Quyền riêng tư/consent cho audience/holdout và báo cáo được duyệt?
[ ] Memo ghi trạng thái dữ liệu, giới hạn và bước kiểm chứng tiếp?
~~~

## 42. Kết luận: ROAS phải vượt *ngưỡng từ biên*, nhưng quyết định thật cần hiệu quả tăng thêm

Trong dữ liệu giả định, bốn kênh tạo **350 order được quy gán**, **350 triệu VND gross GBV**, nhưng nền tảng chỉ ghi nhận **56 triệu VND doanh thu agent**. Sau **23 triệu VND chi phí biến đổi trước quảng cáo**, còn **33 triệu VND contribution** để trả **28 triệu VND ad spend** — số dư theo attribution là **+5 triệu VND**, không là net profit hay causal impact.

So sánh quyết định nhất nằm ở **Social và Search**: Social có **gross ROAS 12,00×** cao hơn Search **11,11×**, nhưng với margin Social **50% trên platform revenue**, ngưỡng gross ROAS hòa vốn phải **12,50×**, nên Social còn **−0,4 triệu VND**. Search có margin **65,625%**, ngưỡng gross ROAS chỉ **9,52×**, nên dù gross ROAS thấp hơn, Search vẫn còn **+1,5 triệu VND** sau ads.

Ngưỡng phải dùng đúng tử số:

\[
\boxed{
ROAS_{revenue,BE}=\frac{1}{CM/\mathrm{PlatformRevenue}}
}
\]

\[
\boxed{
ROAS_{grossGBV,BE}=\frac{1}{CM/\mathrm{GrossGBV}}.
}
\]

**Đừng nhầm hòa vốn số quy gán với lợi nhuận tăng thêm.** Retargeting có **16,67× gross ROAS** theo attribution, nhưng nếu phần lớn đơn sẽ xảy ra ngay cả khi không chạy ads thì ngân sách có thể không tạo giá trị ròng. Vì vậy, khi tăng/giảm ngân sách, hãy so **marginal incremental contribution với marginal spend**, kiểm maturity/refunds, bảo đảm không trừ chi phí hai lần và dùng holdout/thiết kế nhân quả khi quyết định cần bằng chứng hiệu quả thật.

**Ghi nhớ:** Một ROAS “cao” chỉ có nghĩa khi biết **cao hơn ngưỡng nào, dùng margin nào, trên giá trị nào, trong cửa sổ nào và đo theo attribution hay incrementality**.










