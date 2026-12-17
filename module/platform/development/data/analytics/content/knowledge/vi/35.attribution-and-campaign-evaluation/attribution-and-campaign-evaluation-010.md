# Đề xuất phân bổ lại ngân sách kèm điều kiện dừng và kế hoạch kiểm chứng

> **Chương:** Quy gán và đánh giá chiến dịch  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Bài toán kinh doanh: chuyển 4 triệu ngân sách có làm tăng giá trị thật?

Một nền tảng kết nối người thuê tài sản và chủ tài sản có **40 triệu VND** ngân sách quảng cáo cho một kỳ. Báo cáo theo quy gán click cho thấy kênh **Retargeting** có ROAS tổng giá trị giao dịch cao nhất. Nhóm tăng trưởng muốn giữ nguyên kênh này; nhóm tài chính cho rằng nên bớt ngân sách Retargeting để chuyển sang tìm kiếm có ý định rõ và đối tác tiếp thị.

Nếu chỉ xếp hạng ROAS thì không thể quyết định:

- Một đơn được *quy gán* cho Retargeting có thể vẫn xảy ra ngay cả khi không thấy quảng cáo.
- Tăng chi tiêu Search có thể đưa tới người dùng mới nhưng giá mua quảng cáo có thể đắt lên; hiệu quả **biên** không nhất thiết bằng hiệu quả **bình quân**.
- Chuyển tiền sang Affiliate có thể làm tăng số đơn nhưng cũng tăng đơn có refund, chi phí hỗ trợ hoặc trùng attribution.
- Tăng đơn ở vùng thiếu nguồn cung có thể chỉ **thay thế** đơn của người dùng khác.
- Báo cáo 7 ngày có thể chưa đủ để ghi nhận đơn hoàn tất và điều chỉnh hoàn tiền.

Vì vậy, câu hỏi chính là:

> **“Nếu giữ tổng ad spend ở 40 triệu VND, chuyển có kiểm soát 4 triệu từ Retargeting sang Search và Affiliate có làm tăng lợi nhuận đóng góp *tăng thêm* sau quảng cáo, so với tiếp tục phân bổ hiện tại không? Ta phải dừng ở dấu hiệu nào và kiểm chứng ra sao?”**

Bài này đi từ dữ liệu theo quy gán đến một **đề xuất thử nghiệm có điều kiện**, không nhảy thẳng sang mở rộng toàn bộ ngân sách.

**Toàn bộ số liệu, kênh, ngày tháng, ngưỡng và giả định là dữ liệu đào tạo hư cấu. Không có kết quả thử nghiệm thực tế hay khuyến nghị chi tiền thật được đưa ra.**

## 2. Kết quả người học cần tạo được

Sau bài học, bạn có thể:

1. Chốt **mẫu số, thời gian, unit economics, nguồn quy gán và mục tiêu quyết định** trước khi nhìn ROAS.
2. Phân biệt **attributed orders**, **recognized platform revenue**, **contribution trước ads**, **incremental contribution** và **net effect của tái phân bổ**.
3. Đối soát ngân sách theo kênh sao cho \(\sum\Delta A_j=0\).
4. Tạo **bảng nguồn → đích**, không gọi tỷ lệ ROAS bình quân là hiệu quả của một đồng chi thêm.
5. Tính ba kịch bản thận trọng/cơ sở/thuận lợi và **chi phí triển khai một lần**.
6. Chọn một **estimand** về contribution *tăng thêm trên người dùng đủ điều kiện*, thay vì chỉ đo attributed ROAS.
7. Thiết kế **geo-randomized holdout hoặc thử nghiệm phù hợp** nhằm nhận dạng hiệu quả của chính sách chuyển ngân sách.
8. Đặt **hard stop về vận hành**, **pause do lỗi dữ liệu**, và **decision rule thống kê** khác nhau.
9. Tránh p-hacking, repeated peeking, SRM sai đơn vị randomization, immature outcomes và sai lệch spillover.
10. Lập dashboard với owner, cutoff, guardrails, lịch đánh giá, điều kiện mở rộng/hoàn nguyên.
11. Tái lập phép tính bằng **Python/pandas**, **R**, và phác thảo SQL tạo nguồn ở đúng grain.
12. Viết memo khuyến nghị nêu rõ **mức chắc chắn và điều chưa được chứng minh**.

## 3. Ba câu hỏi khác nhau cần ba loại bằng chứng

| Câu hỏi | Metric phù hợp | Có thể trả lời từ báo cáo attribution? |
| --- | --- | --- |
| **Kênh hiện tại được gán bao nhiêu giá trị?** | Order, GBV, platform revenue, contribution được quy gán | **Có**, nếu ledger và attribution đúng |
| **Một đồng ngân sách thêm/bớt sẽ làm thay đổi giá trị bao nhiêu?** | \(\Delta CM/\Delta Spend\), response curve, marginal iROAS | **Không đủ** nếu chỉ có tỷ số bình quân |
| **Thực hiện chính sách mới thay vì cũ có tăng giá trị ròng không?** | Chênh lệch **incremental** contribution sau ad spend và cost thay đổi giữa treatment–control | **Cần** thử nghiệm/thiết kế nhân quả với giả định được kiểm tra |

**Attribution** là quy tắc phân bổ công lao đo lường: ví dụ đơn được tính cho *last eligible paid click*. **Incrementality** là kết quả phản thực tế: điều gì thay đổi nếu chính sách quảng cáo mới được áp dụng thay vì cũ? Cả hai cần thiết cho các mục tiêu khác nhau, nhưng **không thể hoán đổi**.

Một bảng attributed ROAS rất đẹp **không** chứng minh quảng cáo đã tạo ra toàn bộ số đơn được gán. Ngược lại, một kênh có attributed ROAS thấp vẫn có thể tiếp cận khách thực sự mới và mang lại lợi ích dài hạn; cần đo cùng horizon, contribution và chi phí tương ứng.

## 4. Chốt đơn vị, thời gian và định nghĩa giá trị trước khi tính

Quy ước cho ca minh họa:

| Thành phần | Định nghĩa |
| --- | --- |
| **Doanh nghiệp giả định** | Nền tảng **đại lý (agent)** kết nối thuê tài sản; không ghi toàn bộ tiền thuê là doanh thu nền tảng |
| **Kỳ dữ liệu nền** | Paid touch trong **01–30/11/2026**, theo `Asia/Ho_Chi_Minh` |
| **Thời gian đủ điều kiện hoàn tất** | Một đơn được tính nếu hoàn tất trong **7×24 giờ** sau paid click đủ điều kiện |
| **Quy tắc attribution** | **Last eligible paid click**, tối đa **1 kênh/order**; khóa `order_id` canonical |
| **Cutoff hoàn tiền** | Giả định cho phép thêm **7×24 giờ** từ lúc hoàn tất để tất toán adjustments |
| **Data-as-of dữ liệu nền** | **15/12/2026 00:00+07** (toàn bộ kỳ được giả định mature) |
| **Grain số đơn** | Một dòng/`order_id` COMPLETED hợp lệ; một user có thể nhiều order |
| **Grain spend** | Một dòng/`date × channel × campaign` đã đối soát, tiền VND |
| **Bốn kênh** | Search Intent, Social Prospecting, Affiliate Partnerships, Retargeting |
| **Tổng ngân sách** | **40.000.000 VND** trong một kỳ so sánh |
| **Kỳ thử nghiệm đề xuất** | **01–28/02/2027**, cửa sổ kết quả 7 ngày và refund lag 7 ngày |
| **Final data-as-of dự kiến** | **15/03/2027 00:00+07**, theo giả định nguồn hoàn chỉnh và không còn adjustment quan trọng |
| **Mục tiêu tài chính** | **Contribution của nền tảng** sau non-ad variable costs, trừ ads và chi phí triển khai thay đổi |
| **Không nằm trong kết quả nền** | Lợi nhuận ròng, giá trị vòng đời chưa được đo, hiệu ứng nhân quả, fixed overhead chưa phân bổ |

Lưu ý mốc: dữ liệu tháng 11 là **số liệu được dựng cho bài học**, còn thử nghiệm tháng 2 là **kế hoạch giả định chưa triển khai**. Không gọi các kết quả dự kiến tháng 2 là “đã thực hiện” hoặc “đã đo”.

## 5. Waterfall một đơn: ROAS theo GBV khác đóng góp cho nền tảng

Giả định mỗi order hoàn tất đều có cùng cấu trúc, giúp tính tay:

| Khoản mục | VND/đơn | Định nghĩa |
| --- | ---: | --- |
| Gross booking value | **1.000.000** | Giá trị thuê gộp |
| Hoàn giá thuê | **−100.000** | Giảm phần giá thuê theo policy |
| Net booking | **900.000** | 1.000.000 − 100.000 |
| Hoa hồng nền tảng | **135.000** | 15% net booking |
| Phí dịch vụ nền tảng | **25.000** | Phí không hoàn trong ca giả định |
| **Platform revenue** | **160.000** | 135.000 + 25.000 |
| Chi trả cho đối tác | **765.000** | 900.000 − 135.000 |
| Tiền thu khách sau hoàn | **925.000** | 1.000.000 + 25.000 − 100.000 |

\[
\boxed{925.000=765.000+160.000}.
\]

Cần xác minh principal/agent và revenue recognition trong hệ thống thật; **không tự mặc định mọi ứng dụng cho thuê được ghi doanh thu theo hoa hồng**. Trong ca này, việc tính margin và quyết định ngân sách dựa vào **160.000 VND doanh thu của nền tảng**, không phải 1 triệu gross booking.

Chi phí biến đổi **ngoài quảng cáo** có thể khác kênh do hồ sơ đơn, vùng, hỗ trợ, rủi ro và trợ giá. Các chi phí đó không trùng với 40 triệu ad spend:

| Kênh | Non-ad variable cost/order | Contribution/order trước ads |
| --- | ---: | ---: |
| **Search Intent** | 55.000 | **105.000** |
| **Social Prospecting** | 75.000 | **85.000** |
| **Affiliate Partnerships** | 60.000 | **100.000** |
| **Retargeting** | 70.000 | **90.000** |

\[
\boxed{CM_{order,j}=160.000-V_{order,j}}.
\]

Đây là **đóng góp phục vụ đơn** sau non-ad variable costs, **chưa** trừ advertising spend, fixed cost, thuế hoặc phần thay đổi do chuyển ngân sách.

## 6. Bốn kênh ở kỳ nền: ad spend, đơn được quy gán và ROAS

| Kênh | Ad spend (triệu VND) | Completed orders được gán | Gross GBV (triệu VND) | **GBV-ROAS** |
| --- | ---: | ---: | ---: | ---: |
| Search Intent | **12** | **150** | **150** | **12,50×** |
| Social Prospecting | **10** | **140** | **140** | **14,00×** |
| Affiliate Partnerships | **8** | **110** | **110** | **13,75×** |
| Retargeting | **10** | **160** | **160** | **16,00×** |
| **Tổng** | **40** | **560** | **560** | **14,00×** |

Các giá trị này là **attributed completed orders**. Không có thông tin click, unique users hoặc đơn thực sự tăng thêm do ads; không được tính CAC/new user từ bảng.

**Điều kiện cộng được:** Một `order_id` được quy gán tối đa một kênh; mọi khoản spend chỉ nằm ở một nơi trong ledger. Nếu các nền tảng quảng cáo tự báo mỗi nền tảng 100% giá trị cùng một đơn, tổng 560 đơn có thể bị **double count**.

**ROAS tổng** \(560/40=14×\) là **tổng giá trị chia tổng spend**, không phải trung bình không trọng số của bốn ROAS kênh.

## 7. Đối soát economics và kết quả sau ads của kỳ nền

| Triệu VND | Search | Social | Affiliate | Retargeting | **Tổng** |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gross GBV | 150 | 140 | 110 | 160 | **560** |
| Net booking | 135 | 126 | 99 | 144 | **504** |
| Platform revenue | **24,00** | **22,40** | **17,60** | **25,60** | **89,60** |
| Non-ad variable costs | 8,25 | 10,50 | 6,60 | 11,20 | **36,55** |
| **Attributed CM trước ads** | **15,75** | **11,90** | **11,00** | **14,40** | **53,05** |
| Ad spend | 12,00 | 10,00 | 8,00 | 10,00 | **40,00** |
| **Attributed CM sau ads** | **+3,75** | **+1,90** | **+3,00** | **+4,40** | **+13,05** |

Kiểm tra:

\[
\begin{aligned}
R &=560\times160.000=\boxed{89.600.000},\\
V &=150(55.000)+140(75.000)+110(60.000)+160(70.000)
=\boxed{36.550.000},\\
CM &=89.600.000-36.550.000=\boxed{53.050.000},\\
CM-A &=53.050.000-40.000.000
=\boxed{13.050.000\ \mathrm{VND}}.
\end{aligned}
\]

**+13,05 triệu chỉ là số dư theo tập order được quy gán**, không phải lợi nhuận ròng công ty và cũng **không chứng minh** 13,05 triệu được tạo thêm do quảng cáo. Doanh nghiệp có thể có nhiều giao dịch organic hoặc order sẽ xảy ra dù không có quảng cáo.

## 8. Tại sao Retargeting ROAS 16× không đồng nghĩa đáng tăng thêm chi tiêu?

Kênh Retargeting có:

- **160 order được gán**, gross GBV **160 triệu**.
- Platform revenue **25,6 triệu**.
- CM trước ads **14,4 triệu**.
- Spend **10 triệu**, attributed dư **4,4 triệu**.
- Gross GBV-ROAS **16×**, cao nhất kỳ nền.

Song tập đối tượng Retargeting thường gồm những người **đã tìm kiếm hoặc xem tài sản**. Họ có xác suất đặt thuê cao ngay cả khi không thấy quảng cáo tiếp. **Hiệu quả bình quân theo quy gán** không cung cấp tỷ lệ đơn thật sự tăng thêm (*incrementality*).

Vì vậy, trong kế hoạch minh họa, ta **không cắt Retargeting vì ROAS thấp**. Ngược lại, chính vì **ROAS cao mà vẫn chưa biết giá trị biên**, ta xem một thử nghiệm giảm chi có kiểm soát để kiểm chứng có thể tiết kiệm ngân sách mà không mất quá nhiều đóng góp thật hay không.

**Giữ nguyên sự phân biệt:**

\[
\mathrm{AttributedCM}_j
=\sum_{\mathrm{order\ attributed\ to}\ j}CM_i;
\]

\[
\mathrm{IncrementalCM}
=E[CM\mid \mathrm{policy\ new}]
-E[CM\mid \mathrm{policy\ old}],
\]

sau khi dùng thiết kế phù hợp để loại các diễn giải thay thế. Công thức thứ hai **không thể suy trực tiếp** từ công thức thứ nhất.

## 9. “Hiệu quả biên” không được thay bằng ROAS bình quân

Giả sử đội muốn chuyển tiền giữa các kênh, mối quan tâm là:

\[
\boxed{
\Delta NetCM
=
\underbrace{CM(\text{phân bổ mới})-
CM(\text{phân bổ cũ})}_{\Delta CM\ \text{được gây ra bởi chính sách}}
-
\underbrace{(A_{\text{new}}-A_{\text{old}})}_{\Delta A}
-\underbrace{\Delta K}_{\text{chi phí triển khai tăng thêm}}.
}
\]

Trong bài, \(\Delta A=0\) vì **tổng ad spend giữ nguyên**; vẫn có thể xuất hiện \(\Delta K>0\) do creative, setup và kiểm chứng.

Nếu xét một kênh riêng:

\[
\mathrm{MarginalCMROAS}
=\frac{\Delta CM_j}{\Delta A_j}
\]

cho \(\Delta A_j>0\) và hiệu ứng có thể nhận dạng. **Đừng chia contribution được gán hiện tại cho spend hiện tại rồi gọi là marginal**.

Đối với kênh bị **giảm** chi tiêu, tỷ lệ hữu ích là **contribution thật bị mất / spend được tiết kiệm**. Nếu tiết kiệm 1 triệu ở Retargeting làm mất chỉ 700.000 contribution, đây là một tín hiệu tiềm năng để chuyển tiền sang kênh có tác động biên tốt hơn. Nhưng **phải đo**, không thể khẳng định từ attributed ROAS.

## 10. Bảng phân bổ trước/sau: chuyển 4 triệu, tổng vẫn 40 triệu

Đề xuất thử nghiệm trong một kỳ tương đương:

| Kênh | Spend kỳ nền (triệu) | Spend nếu áp mới toàn bộ (triệu) | \(\Delta Spend\) (triệu) | Tỷ trọng cũ → mới |
| --- | ---: | ---: | ---: | --- |
| Search Intent | **12** | **14** | **+2** | 30% → 35% |
| Social Prospecting | **10** | **10** | **0** | 25% → 25% |
| Affiliate Partnerships | **8** | **10** | **+2** | 20% → 25% |
| Retargeting | **10** | **6** | **−4** | 25% → 15% |
| **Tổng** | **40** | **40** | **0** | 100% → 100% |

\[
\boxed{\sum_j\Delta A_j=2+0+2-4=0.}
\]

**Số tiền chuyển là 4 triệu, tức 10% tổng 40 triệu**, không phải 8 triệu: phần **+4 triệu** và **−4 triệu** là hai mặt của cùng một khoản tiền.

Tuy nhiên, Retargeting bị giảm **40% so với ngân sách riêng của kênh**, có thể ảnh hưởng learning phase và auction delivery. Đây là lý do cần **cap/ramp và quy tắc hoàn nguyên**, không áp ngay lên toàn bộ tập người dùng mà không kiểm chứng.

Không tính “đơn mới dự báo” bằng cách nhân số order cũ với tỷ lệ tăng spend. Phần tiếp theo sử dụng **các giả định phản ứng biên riêng** và công bố rõ chúng chưa được chứng minh.

## 11. Bảng giả định phản ứng biên — dự kiến, không phải dữ liệu holdout

Một bản phân tích kinh doanh có thể đưa ra **giả định để thiết kế thử nghiệm**, tách khỏi số đã ghi nhận:

| Dịch chuyển | Thay đổi ad spend | **Thay đổi contribution thật** giả định | Tỷ lệ \(\lvert\Delta CM\rvert/\lvert\Delta Spend\rvert\) | Vai trò |
| --- | ---: | ---: | ---: | --- |
| **Search tăng** | **+2,0 triệu** | **+3,0 triệu** | **1,50×** | Giả định người mua mới có ý định thuê |
| **Social giữ** | **0** | **0** | N/A | Không đổi policy của kênh |
| **Affiliate tăng** | **+2,0 triệu** | **+2,6 triệu** | **1,30×** | Giả định thêm khách từ đối tác phù hợp |
| **Retargeting giảm** | **−4,0 triệu** | **−2,8 triệu** | **0,70×** *CM mất / tiền tiết kiệm* | Giả định nhiều đơn sẽ mua dù không retarget |
| **Tổng** | **0** | **+2,8 triệu** | Không cộng tỷ số | **Kỳ vọng điều kiện theo mô hình** |

\[
\Delta CM_{\mathrm{base}}=
3,0+2,6-2,8
=\boxed{+2,8\ \text{triệu VND}}.
\]

Giả sử có chi phí thiết lập/đo lường **tăng thêm đúng một lần là 0,4 triệu VND** cho phương án mới:

\[
\boxed{
\Delta NetCM_{\mathrm{base}}
=2,8-0-0,4
=\boxed{+2,4\ \text{triệu VND}}.
}
\]

**2,4 triệu là kịch bản dự phóng, không phải causal lift đã đo.** Không được lấy baseline **+13,05 triệu attributed** cộng thẳng **+2,4 triệu modeled incremental** rồi trình bày thành “lợi nhuận mới chắc chắn 15,45 triệu”: hai số thuộc **hai hệ đo khác nhau**.

### Lưu ý unit costs và đối tượng tăng thêm

Những contribution tăng/thất thoát ở bảng trên là **tiền sau non-ad variable costs**, không phải doanh thu gộp hay order count. Trong thực tế cần có **phân phối giá trị đơn, refunds, trợ giá và hỗ trợ** cho từng kênh. Không suy ngược \(\Delta CM\) thành số đơn tăng nếu chưa giả định unit contribution của các đơn biên.

## 12. Thận trọng–cơ sở–thuận lợi: trình bày rủi ro thay vì chỉ một số dương

Các kịch bản sau đều thuộc **cùng đề xuất chuyển 4 triệu**; mọi con số là giả định độc lập, **không** phải ba lần chạy thử nghiệm và không phải khoảng tin cậy thống kê.

| Triệu VND | **Thận trọng** | **Cơ sở** | **Thuận lợi** |
| --- | ---: | ---: | ---: |
| CM tăng ở Search khi +2m | **+2,0** | **+3,0** | **+3,4** |
| CM tăng ở Affiliate khi +2m | **+1,6** | **+2,6** | **+3,0** |
| CM mất ở Retargeting khi −4m | **−4,8** | **−2,8** | **−1,6** |
| **Tổng \(\Delta CM\)** | **−1,2** | **+2,8** | **+4,8** |
| \(\Delta AdSpend\) | 0 | 0 | 0 |
| Chi phí setup tăng thêm | **−0,4** | **−0,4** | **−0,4** |
| **\(\Delta NetCM\) sau setup** | **−1,6** | **+2,4** | **+4,4** |

**Kịch bản thận trọng âm**, nên chưa có căn cứ để triển khai vô điều kiện. Cần thử nghiệm được thiết kế để nhận dạng thay đổi **total incremental contribution** của chính sách, đồng thời giám sát ngân sách, refund, chất lượng thuê và nguồn cung.

**Không gọi \([-1,6;\,+4,4]\) triệu là CI 95%.** Đây là **miền nhạy cảm do người phân tích chọn**, không có xác suất bao phủ thống kê và không chứng minh giá trị thực nằm trong khoảng này.
## 13. Viết giả thuyết có thể bác bỏ, không chỉ kể câu chuyện hợp lý

**Giả thuyết kinh doanh H1:** ở vùng/đối tượng đủ điều kiện và ngân sách ngang nhau, **chính sách phân bổ mới** làm tăng contribution sau quảng cáo trong cửa sổ đánh giá so với chính sách hiện tại.

\[
H_0:\Delta NetCM_{\mathrm{policy}}\le0,\qquad
H_1:\Delta NetCM_{\mathrm{policy}}>0
\]

để diễn giải mục tiêu ưu thế một phía. Nếu báo **95% CI hai phía**, quy tắc triển khai có thể dùng **cận dưới lớn hơn 0** để yêu cầu bằng chứng bảo thủ cho cải thiện. Cần chốt rõ phương pháp kiểm định/CI trước khi xem kết quả; không chuyển giữa kiểm định một phía/hai phía sau khi có dữ liệu.

**Giả thuyết cơ chế H2:** Retargeting hiện nhận công lao cho nhiều đơn mà khách sẽ hoàn tất dù không tăng hiển thị; giảm chi có thể ít làm giảm **total orders** hơn số order bị mất nhãn attribution.

**Giả thuyết cơ chế H3:** Search và Affiliate có khả năng tiếp cận nhu cầu thuê tăng thêm với contribution trên spend cao hơn phần Retargeting bị cắt.

**Giả thuyết rủi ro H4:** tăng Search/Affiliate có thể đẩy quá nhiều khách vào listing/market thiếu nguồn cung, làm tăng cancellation, refund hoặc support costs và làm mất lợi ích.

Đề xuất phải bao gồm **bằng chứng có thể bác bỏ** từng giả thuyết:

| Giả thuyết | Dữ liệu cần | Điều làm yếu giả thuyết |
| --- | --- | --- |
| H1: cải thiện net CM | Randomized control/treatment, contribution+spend đúng grain | Hiệu ứng thấp/âm, CI không hỗ trợ lợi ích |
| H2: Retargeting mang nhiều credit không incremental | Holdout hoặc policy experiment, total order/eligible | Cắt retarget làm mất nhiều order thật hơn dự kiến |
| H3: Search/Affiliate có response biên cao | Incremental outcomes khi tăng spend, chi phí auction, quality | ΔCM của 2 kênh không bù CM mất ở Retargeting |
| H4: nghẽn nguồn cung | Availability, cancellations, refunds, fill rate, support | Guardrails xấu đi khi policy mới |

**Không sửa giả thuyết sau khi thấy kết quả** để giải thích ngược con số. Ghi sẵn câu hỏi phản ví dụ trong protocol.

## 14. Chọn estimand: tác động của **toàn chính sách**, không từng attributed channel

Chính sách mới cùng lúc thay spend của ba kênh; các kênh cạnh tranh và hỗ trợ nhau. Do đó metric quyết định cần đo **total outcome** chứ không đo riêng số order được gán cho Search.

Xét một thị trường/đơn vị đủ điều kiện \(g\), gọi:

\[
CM_g=\sum_{\text{valid completed orders of eligible users in }g}
(\mathrm{PlatformRevenue}_i-\mathrm{NonAdVariableCosts}_i).
\]

Lấy tất cả order đủ điều kiện — bao gồm order cuối cùng được gán Organic hoặc kênh khác — theo quy tắc **nhất quán giữa hai nhóm**. Như vậy, nếu ngân sách Retarget giảm và cùng đơn chuyển nhãn attribution sang Search/Organic, tổng CM không bị đếm thành “mất đơn”.

Gọi \(A_g\) là **ad spend thực** cho đơn vị thí nghiệm, \(N_g\) là số **eligible users** được xác định trước treatment. Kết quả chính theo người đủ điều kiện:

\[
\boxed{
Y_g=\frac{CM_g-A_g}{N_g}
}
\quad\text{(VND/eligible user)}.
\]

**Estimand thử nghiệm:** tác động của gán chính sách budget mix **mới so với cũ** lên giá trị \(Y\) trong outcome window được chốt, với ngân sách tương đương. Tính ITT theo đơn vị ngẫu nhiên và toàn bộ eligible users, không chỉ người đã click/đặt đơn.

Một bản báo cáo có thể chuyển kết quả này thành **VND tăng thêm ở mức ngân sách 40 triệu** nếu thị trường thử nghiệm bao phủ quần thể mục tiêu và phép chuẩn hóa/mở rộng được biện minh. Nhưng tỷ lệ \(\Delta Y\) trên user không tự là lợi nhuận tăng thêm ở scale nếu chưa tính sự khác biệt về size, supply và response curve.

### Tại sao không lấy “CM/order trong những người đã mua” làm primary?

Vì **đã mua** là kết quả sau can thiệp. Nếu nhóm treatment thu hút thêm người có nhu cầu thấp hơn, CM/order có thể giảm dù **CM trên toàn quần thể** tăng. Lọc chỉ transactors tạo post-treatment selection, không đo hiệu ứng toàn chính sách.

**Diagnostic:** contributed orders per channel, GBV ROAS, channel share, click/CTR, CPA, last-click mix. **Primary:** net CM trên eligible unit/market đã randomize. **Guardrails:** supply, refund/cancel, payment failure, support và chất lượng khách/đối tác.

## 15. Vì sao thử nghiệm theo địa lý phù hợp hơn A/B click đơn giản trong ca này?

Việc chuyển **ngân sách đấu giá** giữa Search, Affiliate, Retargeting có thể ảnh hưởng:

- Ai nhìn thấy quảng cáo, chi phí mỗi lượt quảng cáo và cách thuật toán phân phối.
- Các phiên người dùng ở nhiều thiết bị hoặc tài khoản khác nhau.
- Khả năng một user được exposure nhiều kênh.
- Sản phẩm thuê có **nguồn cung theo khu vực**, một người đặt tài sản có thể làm người khác mất slot.

Randomize từng click hoặc từng người riêng cho mỗi nền tảng có thể gây **interference/cross-arm delivery**, không giữ được hai *policy budget mix* độc lập.

**Phương án kiểm chứng minh họa:** phân chia theo **cụm thị trường/địa lý (geo clusters)** đủ tách biệt; match theo đặc trưng trước thử nghiệm rồi randomize một cụm trong mỗi cặp vào **policy mới**, cụm kia giữ **policy cũ**.

Đây là **đề xuất thiết kế, không khẳng định thị trường thật có đủ cụm độc lập hoặc thuật toán quảng cáo hỗ trợ geo exclusion**. Nếu geos có cross-border rentals, ad delivery khó chặn, hoặc số cụm quá ít, phải điều chỉnh thiết kế trước khi chạy.

## 16. Phân nhóm thử nghiệm: 20 cặp thị trường chỉ là sơ đồ minh họa

Giả sử có **40 thị trường đủ điều kiện**, được ghép **20 cặp** trên:

- Quy mô người đủ điều kiện, order/eligible và CM/eligible giai đoạn trước.
- Mix Search/Social/Affiliate/Retargeting, average order value và refund.
- Nguồn cung tài sản, mức đầy listing, thành thị/nông thôn, mùa vụ.
- Trạng thái tracking và mức độ cross-geo leakage.

Trong từng cặp, dùng randomization có seed được lưu, phân một thị trường vào **Control**, một vào **Treatment**:

| Nhóm | Số thị trường minh họa | Policy | Media spend kỳ thử giả định |
| --- | ---: | --- | ---: |
| **Control** | 20 | Giữ mix **12/10/8/10** khi quy về quy mô 40m | **20 triệu VND** cho một nửa exposure |
| **Treatment** | 20 | Dùng mix **14/10/10/6** khi quy về quy mô 40m | **20 triệu VND** cho một nửa exposure |
| **Tổng** | 40 | Đối chiếu hai chính sách | **40 triệu VND media spend** |

Chi tiết phân bổ cho **hai nửa exposure tương đương**:

| Kênh | Control (triệu) | Treatment (triệu) | Chênh của treatment vs budget nửa cũ |
| --- | ---: | ---: | ---: |
| Search | **6** | **7** | **+1** |
| Social | **5** | **5** | 0 |
| Affiliate | **4** | **5** | **+1** |
| Retargeting | **5** | **3** | **−2** |
| **Tổng mỗi arm** | **20** | **20** | **0** |

**Mấu chốt:** không chi **40 triệu cho Control và thêm 40 triệu cho Treatment**. Trong ca này, **40 triệu là tổng media của cả thử nghiệm**, hai arm nhận 20 triệu mỗi arm theo giả định exposure tương đương. Nếu lưu lượng giữa arm không cân, ngân sách phải được chuẩn hóa theo forecast eligibility đã chốt và so bằng **net CM/eligible user** hoặc weighting phù hợp.

Số **20 cặp** là cấu trúc dạy phương pháp, **không được mặc định đủ power**. Trước khi triển khai thật phải dùng biến thiên giai đoạn trước, ICC và MDE để quyết định **bao nhiêu cụm**; có thể cần nhiều hơn, lâu hơn hoặc một phương pháp khác.

## 17. Quy tắc tránh contamination và nhận dạng sai

Trong thử nghiệm geo, phải:

1. Gắn địa lý theo **quy tắc tiền điều trị** (ví dụ home-service market đã xác định), không theo nơi hoàn tất đơn sau khi thấy quảng cáo.
2. Giữ policy của từng arm cố định qua kỳ test; không chuyển người đang ở Control sang Treatment do click của họ.
3. Chặn cross-geo placements nếu nền tảng quảng cáo hỗ trợ, ghi lại **actual exposure leakage**.
4. Kiểm listing có phục vụ khách nhiều vùng, tránh treatment làm cạn supply của control qua cùng kho tài sản.
5. Không chạy campaign retarget ngoài thử nghiệm nhắm lại control users khiến control thực nhận treatment.
6. Dùng **ad account/campaign ledger tách arm**, nhưng giữ cùng chuẩn đo cost và auction fees.
7. Giữ những chiến dịch ngoài phạm vi test **càng ổn định và cân bằng càng tốt**.
8. Không tính thay đổi organic attribution share là incremental profit nếu **total eligible CM** không đổi.
9. Theo dõi spillovers và auction changes ở nhóm Control; mô hình hóa nếu cần.
10. Nếu không bảo đảm cách ly, gắn **EXPERIMENT_INVALID** và không dùng kết quả làm causal estimate chắc chắn.

**Không có ngưỡng contamination phổ quát.** Trong protocol học tập, có thể chốt **trên 5% order đủ điều kiện có source geo/assignment không nhất quán** là cờ tạm dừng phân tích và điều tra; đây là ngưỡng vận hành giả định, không phải tiêu chuẩn thống kê quốc tế.

## 18. Tính power trước khi chạy: MDE và số cụm quan trọng hơn “chạy 4 tuần”

Một thử nghiệm theo địa lý phải xem biến thiên **theo địa lý/cặp**, không coi hàng nghìn clicks là hàng nghìn đơn vị random độc lập.

Trước khi bắt đầu:

- Thu số **20–30 ngày trước** hoặc nhiều kỳ tương đồng cho từng geo: eligible count, CM, spend, refund/cancellation.
- Tính phương sai của **pairwise differences** theo pre-period, kiểm outlier geo và supply shock.
- Chọn **MDE có ý nghĩa kinh doanh**, ví dụ cần lãi tăng thêm ít nhất **1 triệu VND sau setup trên toàn phạm vi 40m**.
- Mô phỏng randomization theo cặp và nhiều kịch bản spillover/seasonality để ước lượng **power** cho CI/decision rule.
- Kiểm có đủ user/order maturity trong từng geo; 40 địa lý không bảo đảm đủ signal.
- Chốt duration, alpha, số lần nhìn, missing-data policy, primary outcome và guardrails **trước** khi bắt đầu.

**Không thể suy cỡ mẫu từ bốn dòng tổng attributed ROAS**, vì thiếu phương sai across geos, ICC, covariance và response heterogeneity.

Nếu power không đủ với 40m và 4 tuần, quyết định đúng là **đánh dấu thử nghiệm exploratory/inconclusive**, tăng nguồn lực khi được duyệt, mở rộng phạm vi/cụm hoặc dùng thiết kế khác; không “hạ ngưỡng ý nghĩa” sau khi thấy kết quả.

## 19. Quy trình rollout có các cổng, không nhầm với phép kiểm định liên tục

Lịch minh họa (các ngày là **dự kiến**, chưa có hoạt động nào thực hiện):

| Giai đoạn | Ngày | Việc phải hoàn tất | Điều kiện vào giai đoạn sau |
| --- | --- | --- | --- |
| **G0 — chốt protocol** | Trước **25/01/2027** | Finance xác nhận CM, Marketing xác nhận budget/geo, Data xác nhận grain/cutoff, thống kê power | Danh sách geo và quy tắc quyết định được phê duyệt |
| **G1 — QA dry-run** | **25–31/01/2027** | Kiểm setup, exclusion, tracking, budget pacing, ledger; không dùng làm primary data | Các nguồn và geo isolation PASS |
| **G2 — thử nghiệm cố định** | **01–28/02/2027** | Control và Treatment chạy chính sách đã randomize, **tổng media 40m** | Theo dõi an toàn, không tự đổi giả thuyết |
| **G3 — maturity** | **01–14/03/2027** | Chờ outcome 7d + refund/adjustment 7d, reconcile spend và order | Đúng snapshot, đủ completeness |
| **G4 — final readout** | **15/03/2027** | Phân tích theo pair/geo, CI, guardrails và cost, ký quyết định | Ship/hold/revert theo quy tắc đã chốt |
| **G5 — giám sát nếu mở rộng** | Sau duyệt | Theo dõi biên, supply, saturation, CAC/retention, báo thay đổi | Không dùng một lần test để cam kết vĩnh viễn |

Ở **G1**, có thể dùng cấu hình thử rất nhỏ để phát hiện lỗi kỹ thuật, nhưng **không gộp dữ liệu dry-run** vào 4 tuần kiểm chứng. Không thay chỉ số chính, quy tắc dừng hay ngày phân tích sau khi thấy kết quả G2 nếu không version lại protocol và coi đó là exploratory.

Nếu dữ liệu late refund chưa hoàn chỉnh vào 15/03, **không ép quyết định cuối** từ số chưa đủ; báo data blocker và xử lý theo quy trình an toàn đã duyệt.

## 20. Dashboard cần tách ba lớp metric theo chức năng

| Lớp | Metric | Đơn vị/grain | Dùng để |
| --- | --- | --- | --- |
| **Primary causal** | Net contribution \(CM-A\) trên **eligible user**, so Treatment–Control theo địa lý | VND/user, random unit = geo | Ra quyết định policy |
| **Financial validation** | Total CM, total ads, setup cost tăng thêm, net uplift quy đổi toàn phạm vi | VND, có CI và giả định scale | Kiểm giá trị kinh tế |
| **Attribution diagnostics** | Attributed orders, gross GBV ROAS, revenue ROAS, share last-click | Kênh × ngày/campaign | Hiểu channel mix, **không** thay primary |
| **Funnel diagnostics** | Search→listing→booking→completed, payment submit | User/order theo cohort | Xem cơ chế thay đổi |
| **Service guardrails** | Refund/cancel, payment failures, support load, partner fulfilment | Rate với mẫu số đúng | Ngăn tổn hại |
| **Supply guardrails** | Listing availability, fill rate, out-of-stock, cross-market substitution | Market/listing | Kiểm cannibalization/saturation |
| **Data quality** | Spend ledger freshness, order dedup, cross-geo leakage, null margin | Ngày × nguồn | Biết có nên tin kết quả |
| **Privacy/compliance** | Consent, suppression, audience overlaps | User/geo | Ngăn vi phạm quy định và mục đích sử dụng |

**Không để ROI dashboard tự động chọn winner** từ raw ROAS. Các biến sau treatment như `exposed_users`, `clickers` và `completed_orders` chỉ dùng cho **diagnostics** khi xét tác động ITT.

## 21. Hard stop vận hành: điều gì phải **dừng/khôi phục** ngay?

Các điều kiện dưới đây là **ngưỡng minh họa được đề xuất để pre-register**, không phải chuẩn ngành. Một trigger là **hành động vận hành/phòng ngừa**, không tương đương kết luận p-value của primary metric.

| Nhóm rủi ro | Cách đo / trigger minh họa | Hành động |
| --- | --- | --- |
| **Vượt ngân sách** | Media spend thực tế vượt **105% pacing cap tích lũy** đã phê duyệt cho arm/campaign | **Tạm dừng** phần tăng spend và khoá auto-budget; Finance+Marketing đối soát |
| **Mất kiểm soát địa lý** | Control nhận treatment retarget/suppression bị sai; **trên 5%** order có geo assignment không chắc | **Tạm dừng diễn giải causal**, sửa delivery/routing trước khi tiếp tục |
| **Sự cố an toàn nghiêm trọng** | Lộ thông tin, gian lận quy mô lớn hoặc lỗi thanh toán nghiêm trọng được xác minh | **Dừng ngay chiến dịch liên quan**, báo owner, khắc phục; không đợi đủ mẫu |
| **Lỗi hệ thống ghi nhận** | Ledger order/CM thiếu trên **2%** giao dịch đủ điều kiện trong **48 giờ liên tiếp** hoặc reconciliation sai có hệ thống | **Pause quyết định dựa trên dữ liệu**; điều tra missingness/backfill |
| **Khả năng phục vụ** | Availability/fill rate giảm **≥5 điểm phần trăm** ở Treatment so control trong **2 ngày liên tiếp**, với traffic đủ đối soát | Escalate, giảm/pause phần tăng nơi nghẽn, kiểm supply substitution |
| **Chất lượng đơn** | Tỷ lệ cancel/refund của **đơn đã đủ maturity** tăng **≥3 pp** ở Treatment so Control, mỗi arm có **≥100 đơn matured**, kéo dài qua hai lần daily review | **Pause + human safety review**, không tuyên bố tác động thống kê từ ngưỡng cứng |

**Không biến 3 pp với 100 đơn/arm thành “có ý nghĩa thống kê”.** Những trigger chỉ là cờ an toàn hoạt động, có thể báo động giả; chuyên gia phải đánh giá mức độ nghiêm trọng và chất lượng nguồn. Nếu sự cố cấp độ nghiêm trọng, dừng ngay **không cần đợi n=100**.

### Ai có quyền dừng?

- **Marketing operations:** tắt placement, hoàn nguyên allocation/cap, ghi audit.
- **Finance:** xác minh spend, costs, overrun và số dư economic.
- **Data/Experiment owner:** đánh dấu data invalid, kiểm contamination, thống kê.
- **Product/Support/Trust:** đánh giá tác động khách hàng, đối tác, an toàn.
- **DPO/Privacy hoặc chức năng tương đương:** xử lý phạm vi consent/suppression khi có sự cố.

Phải chỉ định **một incident commander** và quyền phê duyệt rollback trước ngày G2, không chờ khi trigger xảy ra mới hỏi ai chịu trách nhiệm.

## 22. Pause do dữ liệu khác với “thua thử nghiệm”

Một trong các trường hợp sau khiến **kết quả chưa thể diễn giải**:

- Mất một phần order ledger của Treatment.
- Tỷ lệ mapping channel/user/geo khác giữa hai arm.
- Refund cohort chưa đủ maturity, một arm có backlog.
- Spend ledger chưa reconcile với invoice hoặc bị ghi hai lần.
- Nhiều đơn được gán vào cả Control và Treatment do cross-geo identity.
- CMS/taxonomy đổi mid-test khiến `completed_order` khác nghĩa.
- Một nhóm được điều chỉnh tự động vì hệ thống tối ưu ad platform vượt protocol.

Khi xảy ra: **đánh dấu DATA_INVALID hoặc PROTOCOL_DEVIATION**, bảo toàn log, ngừng ra quyết định rollout, xử lý sai lệch, cân nhắc **restart** với protocol mới nếu không còn tính ngẫu nhiên. Không tự xóa các ngày xấu và công bố “KPI đẹp hơn”.

Ngược lại, một con số âm của primary outcome **không có nghĩa dữ liệu sai**. Nếu nguồn đúng và tác động âm, đó là bằng chứng cần dùng khi ra quyết định.

## 23. Điều kiện dừng thống kê: không peeking rồi tuyên bố thắng

Một thử nghiệm có thể monitor **safety metrics** thường xuyên, nhưng không được kiểm p-value primary tùy ý mỗi ngày rồi dừng khi \(p<0,05\). Cách làm đó làm tăng nguy cơ false positive.

Protocol minh họa:

1. **Phân tích chính một lần** ở G4 khi dữ liệu đã mature, dùng **95% CI hai phía** cho tác động primary ở đúng đơn vị random geo.
2. Nếu thật sự cần một interim efficacy analysis, phải đăng ký trước **group-sequential alpha spending** hoặc phương pháp always-valid tương ứng, và áp ngưỡng đã hiệu chỉnh; không tự dùng 0,05 tại mọi lần nhìn.
3. Cho phép **hard stop vì rủi ro vận hành**, nhưng ghi sự kiện, phạm vi dừng và không biến stop vì an toàn thành kết luận efficacy.
4. Nếu số liệu thiếu, không ép hoàn tất thống kê; báo **inconclusive/data blocker**.
5. Phân tích exploratory nhiều segment/channel phải ghi multiplicity và không dùng làm primary quyết định nếu không pre-register.

**Không cần có kiểm định để dừng một chiến dịch đang gây sự cố nghiêm trọng.** Nhưng cũng không được lạm dụng một dao động KPI sớm để gọi “thành công nhân quả”.

## 24. Quy tắc quyết định sau final readout

Trong ca giả định, chốt **ngưỡng kinh doanh**: kỳ vọng lợi ích ròng đủ ý nghĩa khi **ít nhất +1 triệu VND** trên phạm vi tương đương media spend 40 triệu, sau tính setup 0,4 triệu. Đây là policy quản trị **minh họa**, không là quy định áp dụng chung.

| Trường hợp ở G4 | Điều kiện trước khi quyết định | Hành động |
| --- | --- | --- |
| **Mở rộng có kiểm soát** | QA/guardrails PASS; point estimate lợi ích ròng **≥+1m** và **cận dưới CI 95% >0** trên cùng phạm vi sau cost; power/design hợp lệ | Duyệt rollout từng nấc, theo dõi marginal response và quality |
| **Không đủ bằng chứng** | Point estimate dương nhưng CI gồm 0 hoặc power yếu | **Giữ/hoàn nguyên theo ngân sách an toàn**, lên kế hoạch kiểm chứng bổ sung; không tuyên bố thắng |
| **Bất lợi có bằng chứng** | Kết quả ròng âm đáng kể và CI/độ lớn phù hợp | **Hoàn nguyên**, tìm nguyên nhân, không tự chạy tiếp vì sunk cost |
| **Sự cố an toàn/chất lượng** | Hard stop hoặc source invalid | **Pause/rollback**, xử lý sự cố; không dùng để kết luận primary |
| **Bị giới hạn supply/contamination** | Kết quả treatment–control không nhận dạng được policy effect | Gắn **INCONCLUSIVE**, thiết kế lại unit/exclusion |

**Hai điều kiện ở dòng mở rộng đều quan trọng:** ước lượng điểm ≥1 triệu là **mức đáng làm theo kinh doanh**, còn cận dưới CI >0 là **yêu cầu bằng chứng cải thiện**. Không được tự đổi ngưỡng sau khi xem kết quả.

Nếu setup cost 0,4 triệu đã được trả cho **chỉ test**, cần nêu rõ nó là **chi phí một lần** khi quy đổi hiệu quả toàn phạm vi; nếu rollout thêm có creative cost khác, phải trừ thêm. Tránh nhầm \(\Delta CM\) trên nửa thị trường treatment với uplift của cả 40 triệu.
## 25. Phân tích cặp địa lý: đúng đơn vị randomization mới đúng bất định

Giả sử cặp \(k\) có một thị trường Treatment \(T_k\), một thị trường Control \(C_k\). Tính kết quả theo người đủ điều kiện:

\[
Y_g=\frac{CM_g-A_g}{N_g}.
\]

Một phép ước lượng đơn giản theo cặp:

\[
D_k=Y_{T_k}-Y_{C_k}.
\]

\[
\widehat{\Delta Y}
=\frac{1}{K}\sum_{k=1}^K D_k
\]

với **\(K=20\) cặp minh họa**, nếu quyết định sử dụng estimand **cặp có trọng số bằng nhau**. Công thức này **không tương đương** với tổng số tiền trên toàn bộ thị trường khi các geo có size khác nhau.

Nếu quyết định cần giá trị **trên eligible user ở toàn bộ quy mô**, có thể pre-register **trọng số theo quy mô dự kiến tiền điều trị** rồi tính \(\sum w_kD_k\), hoặc dùng mô hình có offset/user size và phân tích cụm phù hợp. **Không chọn trọng số sau khi biết cặp nào có lift lớn**.

Một ước lượng sai số chuẩn minh họa cho **mean paired difference** khi các cặp độc lập, giả định phù hợp:

\[
\widehat{SE}(\bar D)=\frac{s_D}{\sqrt{K}},
\quad
s_D^2=\frac{1}{K-1}\sum_k(D_k-\bar D)^2.
\]

Với \(K\) không lớn, CI có thể dùng phân phối t ở bậc tự do \(K-1\) trong điều kiện các cặp độc lập và cách xây dựng estimator thích hợp, hoặc **randomization/permutation inference** tôn trọng ghép cặp. **Không dùng hàng triệu event clicks làm số quan sát độc lập** vì treatment randomize theo geo.

### Tận dụng pre-period

Dùng model/ANCOVA hoặc CUPED ở **geo level** có covariate được đo **trước** randomization:

\[
Y_{g,\mathrm{post}}
=\beta_0+\tau T_g+\beta_1Y_{g,\mathrm{pre}}
+\text{pair effects}+\varepsilon_g.
\]

Phải phân tích phù hợp số cụm, matching, heteroskedasticity, spillover và lựa chọn trọng số. Nếu dùng robust/cluster standard errors, cluster theo đơn vị ngẫu nhiên **geo** hoặc phép suy luận ngẫu nhiên hóa được thiết kế tương ứng.

**Quan trọng:** Không fit uplift model bằng outcomes tương lai của cùng trial rồi tùy ý chọn phân khúc đẹp nhất để đổi primary; đó là exploratory. Bất kỳ khác biệt có giá trị kinh doanh nào cũng cần được xác thực ở dữ liệu tiếp theo.

## 26. Khi cần quy đổi lift về toàn phạm vi 40 triệu VND

Trong thử nghiệm minh họa:

- Control policy chạy trên một nửa exposure, media spend **20 triệu**.
- Treatment policy chạy trên nửa exposure tương đương, media spend **20 triệu**.
- Chính sách muốn xét để mở rộng là nếu **toàn bộ** exposure ở cùng quy mô được chạy với mix mới thay vì cũ dưới **tổng media 40 triệu**.

Nếu dữ liệu thực cho phép giả định **độ tuyến tính tại quy mô đang xét**, tác động trên nửa exposure có thể được nhân hệ số gần 2 để biểu diễn cả phạm vi. Nhưng không được lấy **chênh tổng CM không chuẩn hóa** khi hai arm có N eligible khác nhau hoặc booking supply hạn chế.

Ví dụ tư duy thuần số học của kịch bản cơ sở, **chưa phải kết quả test**:

\[
\Delta CM_{\mathrm{full,\ modeled}}=\boxed{+2,8\ \mathrm{triệu}};
\]

\[
\Delta CM_{\mathrm{half,\ modeled}}\approx
\boxed{+1,4\ \mathrm{triệu}}
\]

nếu mọi response curve tuyến tính theo exposure và không spillover. Chi phí setup **0,4 triệu cho test** là một lần, **không tự chia đôi** theo thị trường. Khi quy mô rộng hơn, phải xác định creative/setup có phát sinh thêm không.

Trong báo cáo cuối cùng, quy đổi lift phải đi kèm:

- Mẫu số eligible, tỷ lệ traffic theo market.
- Trọng số thiết kế và precision của estimator.
- Giới hạn exposure/auction khác nhau khi toàn bộ thị trường đổi chính sách.
- Tác động lên supply, giá ad, tần suất exposure và cannibalization.
- Phạm vi con số là **total policy effect**, không tổng các attributed channel effects.

**Không có dữ liệu test trong bài**, nên không có ước lượng thực hay CI cho tác động toàn phạm vi.

## 27. Đừng bỏ qua *externalities*: một đơn mới có thể lấy chỗ của đơn khác

Trong thị trường cho thuê, khả năng cung cấp tài sản có giới hạn:

- Một listing chỉ có một chiếc xe/máy/công cụ trong cùng khung ngày.
- Khách ở Treatment có thể đặt trước, khiến người dùng Control hoặc Organic không còn availability.
- Tăng số request có thể làm giá thuê tăng, phí cọc và chất lượng hoàn tất đổi.
- Đối tác có thể đổi số lượng listing hoặc chính sách hủy khi cầu tăng.

Nếu chỉ đo **đơn được quy gán cho campaign**, effect có thể được phóng đại do **thay thế**, không phải tạo thêm số đơn toàn hệ thống.

Vì vậy:

1. Xác định inventory/market nơi interference đáng kể trước khi chọn geo randomization.
2. Theo dõi **all completed orders/eligible user** và contribution của cả organic cùng kênh không thay đổi.
3. Kiểm cancellation, order fulfillment, listing availability và support.
4. Có thể cần **cluster theo supply market** thay vì vị trí cư trú khi tài sản được thuê qua nhiều vùng.
5. Không vội tuyên bố incremental profit nếu growth của một kênh chỉ làm giảm profit kênh khác.

**Nếu 40 thị trường chia sẻ cùng kho listing quan trọng**, thiết kế geo có thể không nhận dạng policy effect tốt. Khi đó cần thiết kế khác hoặc thu hẹp phạm vi điều kiện đủ.

## 28. Python/pandas: tái lập economics và tổng ngân sách nền

Đoạn code dưới đây **tự chứa** (cần `pandas`, `numpy`) và dùng đúng 4 kênh của bài. Nó kiểm toán số tiền trên **bảng giả định**, không truy cập dữ liệu marketing thật.

~~~python
import numpy as np
import pandas as pd

rows = [
    # channel, attributed completed orders, old media spend,
    # proposed full-market media spend, non-ad variable cost/order
    ("Search Intent",          150, 12_000_000, 14_000_000, 55_000),
    ("Social Prospecting",     140, 10_000_000, 10_000_000, 75_000),
    ("Affiliate Partnerships", 110,  8_000_000, 10_000_000, 60_000),
    ("Retargeting",            160, 10_000_000,  6_000_000, 70_000),
]
cols = [
    "channel", "attributed_orders",
    "baseline_ad_spend_vnd", "proposed_ad_spend_vnd",
    "non_ad_variable_cost_per_order_vnd",
]
df = pd.DataFrame(rows, columns=cols)

assert len(df) == 4
assert df["channel"].is_unique
assert (df["attributed_orders"] > 0).all()
assert df["baseline_ad_spend_vnd"].sum() == 40_000_000
assert df["proposed_ad_spend_vnd"].sum() == 40_000_000

GBV_PER_ORDER = 1_000_000
REFUND_PER_ORDER = 100_000
NET_BOOKING_PER_ORDER = 900_000
COMMISSION_PER_ORDER = 135_000
FEE_PER_ORDER = 25_000
REVENUE_PER_ORDER = 160_000
PARTNER_PAYOUT_PER_ORDER = 765_000

assert GBV_PER_ORDER - REFUND_PER_ORDER == NET_BOOKING_PER_ORDER
assert COMMISSION_PER_ORDER == NET_BOOKING_PER_ORDER * .15
assert COMMISSION_PER_ORDER + FEE_PER_ORDER == REVENUE_PER_ORDER
assert NET_BOOKING_PER_ORDER - COMMISSION_PER_ORDER == PARTNER_PAYOUT_PER_ORDER
assert 925_000 == PARTNER_PAYOUT_PER_ORDER + REVENUE_PER_ORDER

df["gross_gbv_vnd"] = df["attributed_orders"] * GBV_PER_ORDER
df["net_booking_vnd"] = df["attributed_orders"] * NET_BOOKING_PER_ORDER
df["platform_revenue_vnd"] = df["attributed_orders"] * REVENUE_PER_ORDER
df["non_ad_cost_vnd"] = (
    df["attributed_orders"] *
    df["non_ad_variable_cost_per_order_vnd"]
)
df["contribution_before_ads_vnd"] = (
    df["platform_revenue_vnd"] - df["non_ad_cost_vnd"]
)
df["attributed_after_ads_vnd"] = (
    df["contribution_before_ads_vnd"] - df["baseline_ad_spend_vnd"]
)
df["gbv_roas"] = (
    df["gross_gbv_vnd"] / df["baseline_ad_spend_vnd"]
)
df["revenue_roas"] = (
    df["platform_revenue_vnd"] / df["baseline_ad_spend_vnd"]
)

assert df["attributed_orders"].sum() == 560
assert df["gross_gbv_vnd"].sum() == 560_000_000
assert df["net_booking_vnd"].sum() == 504_000_000
assert df["platform_revenue_vnd"].sum() == 89_600_000
assert df["non_ad_cost_vnd"].sum() == 36_550_000
assert df["contribution_before_ads_vnd"].sum() == 53_050_000
assert df["attributed_after_ads_vnd"].sum() == 13_050_000
assert df["attributed_after_ads_vnd"].tolist() == [
    3_750_000, 1_900_000, 3_000_000, 4_400_000
]
assert np.allclose(
    df["gbv_roas"], [12.5, 14, 13.75, 16]
)

print("Baseline attributed economics; NOT causal:")
print(df[[
    "channel", "attributed_orders",
    "baseline_ad_spend_vnd", "gross_gbv_vnd",
    "platform_revenue_vnd", "contribution_before_ads_vnd",
    "attributed_after_ads_vnd", "gbv_roas"
]])
~~~

**Không lấy `attributed_after_ads_vnd` ở kết quả trên để ước lượng các \(\Delta CM\) của bảng ở mục 11.** Chúng không có cùng diễn giải: một bên là attribution trên các đơn hiện tại; bên kia là phản ứng biên **cần xác nhận bằng thử nghiệm**.

## 29. Python: xác minh chuyển ngân sách là budget-neutral

~~~python
MAX_MEDIA_BUDGET_VND = 40_000_000
ONE_OFF_SETUP_COST_VND = 400_000

df["delta_ad_spend_vnd"] = (
    df["proposed_ad_spend_vnd"] -
    df["baseline_ad_spend_vnd"]
)
df["baseline_share"] = (
    df["baseline_ad_spend_vnd"] / MAX_MEDIA_BUDGET_VND
)
df["proposed_share"] = (
    df["proposed_ad_spend_vnd"] / MAX_MEDIA_BUDGET_VND
)

assert df["delta_ad_spend_vnd"].tolist() == [
    2_000_000, 0, 2_000_000, -4_000_000
]
assert df["delta_ad_spend_vnd"].sum() == 0
assert df["proposed_ad_spend_vnd"].sum() == MAX_MEDIA_BUDGET_VND
assert np.isclose(df["baseline_share"].sum(), 1.)
assert np.isclose(df["proposed_share"].sum(), 1.)
assert np.allclose(
    df["baseline_share"], [.30, .25, .20, .25]
)
assert np.allclose(
    df["proposed_share"], [.35, .25, .25, .15]
)

# Media 40m là cap riêng; chi phí setup 0.4m không giấu trong media.
assert MAX_MEDIA_BUDGET_VND + ONE_OFF_SETUP_COST_VND == 40_400_000

# Sơ đồ test 2 arm 20m/arm, nếu exposure hai arm cân bằng.
half_control = df["baseline_ad_spend_vnd"] / 2
half_treatment = df["proposed_ad_spend_vnd"] / 2
assert half_control.sum() == 20_000_000
assert half_treatment.sum() == 20_000_000
assert np.allclose(half_control, [6e6, 5e6, 4e6, 5e6])
assert np.allclose(half_treatment, [7e6, 5e6, 5e6, 3e6])

print(df[[
    "channel", "baseline_ad_spend_vnd",
    "proposed_ad_spend_vnd", "delta_ad_spend_vnd",
    "baseline_share", "proposed_share"
]])
~~~

**Chi phí setup 0,4 triệu là cost ngoài media**: nếu Finance phê duyệt cap **tổng cash spend 40 triệu bao gồm cả setup**, phải giảm media xuống **39,6 triệu** hoặc xin duyệt thêm; không thể vừa giữ media 40 vừa nói total spend chỉ 40,0.

**Budget-neutral ≠ profitability-neutral.** Ngân sách chuyển \(+2,+2,-4\) cân bằng, nhưng \(\Delta CM\) còn phụ thuộc response/cannibalization và có thể âm.

## 30. Python: tính đúng ba kịch bản, ngưỡng và giới hạn của chúng

~~~python
# Delta CM là giả định kinh doanh, KHÔNG PHẢI causal evidence.
scenario_rows = [
    # scenario, Search +2m, Affiliate +2m, Retarget -4m
    ("cautious",  2_000_000, 1_600_000, -4_800_000),
    ("base",      3_000_000, 2_600_000, -2_800_000),
    ("optimistic",3_400_000, 3_000_000, -1_600_000),
]
s = pd.DataFrame(scenario_rows, columns=[
    "scenario",
    "delta_cm_search_vnd",
    "delta_cm_affiliate_vnd",
    "delta_cm_retarget_vnd",
])

s["delta_ad_spend_vnd"] = int(df["delta_ad_spend_vnd"].sum())
s["delta_cm_vnd"] = s[[
    "delta_cm_search_vnd", "delta_cm_affiliate_vnd",
    "delta_cm_retarget_vnd"
]].sum(axis=1)
s["incremental_setup_cost_vnd"] = ONE_OFF_SETUP_COST_VND
s["delta_net_cm_vnd"] = (
    s["delta_cm_vnd"] -
    s["delta_ad_spend_vnd"] -
    s["incremental_setup_cost_vnd"]
)

assert s["delta_cm_vnd"].tolist() == [
    -1_200_000, 2_800_000, 4_800_000
]
assert s["delta_net_cm_vnd"].tolist() == [
    -1_600_000, 2_400_000, 4_400_000
]

base = s.loc[s["scenario"].eq("base")].iloc[0]
assert int(base["delta_ad_spend_vnd"]) == 0
assert int(base["delta_net_cm_vnd"]) == 2_400_000
assert s["delta_net_cm_vnd"].min() < 0

# Không dùng bảng kịch bản để tự dựng CI/p-value.
print(s.to_string(index=False))
print("No observed incremental outcome or confidence interval.")
~~~

### Ví dụ phản ứng thấp hơn kỳ vọng

Nếu không có dữ liệu incrementality và ta chỉ biết **Retargeting attributed +4,4m**, không thể tự gán \(-2,8m\) CM khi giảm 4m spend. Bảng kịch bản **đặt giá trị đó làm giả định để thiết kế phép đo**, không phải ước lượng được suy ra từ 160 attributed orders.

**Độ nhạy phải đi với hướng kiểm tra:** phần Retargeting mất CM nhiều hơn giả định sẽ có thể làm toàn chính sách không đáng triển khai, ngay cả khi Search và Affiliate tăng về attributed orders.

## 31. Python: biểu diễn protocol dừng mà không trộn safety với p-value

Đoạn code **minh họa kiểm tra logic ngưỡng**, không kết nối ad account và **không tự động dừng chiến dịch thật**. `signals` là các số thử nghiệm kỹ thuật do tác giả đặt ra để kiểm code, **không là quan sát của ca 4 kênh**.

~~~python
HARD_RULES = {
    "pacing_ratio_max": 1.05,
    "unknown_geo_assignment_share_max": .05,
    "missing_cm_share_max": .02,
    "missing_cm_persistent_hours": 48,
    "fill_rate_drop_pp_max": 5.0,
    "refund_rate_increase_pp_max": 3.0,
    "min_matured_orders_per_arm": 100,
}

def evaluate_safety(signals):
    """
    Trả về flags; KHÔNG thực thi host actions.
    So sánh rate ở cùng outcome window/maturity.
    """
    out = []

    if signals["pacing_ratio"] > HARD_RULES["pacing_ratio_max"]:
        out.append("STOP_OVERRUN")

    if (signals["unknown_geo_share"] >
            HARD_RULES["unknown_geo_assignment_share_max"]):
        out.append("PAUSE_CAUSAL_CONTAMINATION")

    if (
        signals["missing_cm_share"] >
            HARD_RULES["missing_cm_share_max"]
        and signals["missing_cm_hours"] >=
            HARD_RULES["missing_cm_persistent_hours"]
    ):
        out.append("PAUSE_DATA_QUALITY")

    if (
        signals["fill_rate_drop_pp"] >=
            HARD_RULES["fill_rate_drop_pp_max"]
        and signals["fill_rate_persistent_days"] >= 2
    ):
        out.append("REVIEW_SUPPLY_AND_PAUSE_IF_NEEDED")

    enough_matured = min(
        signals["matured_orders_control"],
        signals["matured_orders_treatment"]
    ) >= HARD_RULES["min_matured_orders_per_arm"]

    if (
        enough_matured and
        signals["refund_rate_increase_pp"] >=
            HARD_RULES["refund_rate_increase_pp_max"] and
        signals["refund_alerts_persistent"] >= 2
    ):
        out.append("REVIEW_REFUND_AND_PAUSE")

    if signals.get("critical_security_or_payment_incident", False):
        out.append("IMMEDIATE_SAFETY_STOP")

    return out

# Chỉ kiểm các ngưỡng logic bằng input TẠO RA, không đánh giá chiến dịch.
fake_signals = {
    "pacing_ratio": 1.06,
    "unknown_geo_share": .01,
    "missing_cm_share": .005,
    "missing_cm_hours": 0,
    "fill_rate_drop_pp": 0.5,
    "fill_rate_persistent_days": 0,
    "matured_orders_control": 140,
    "matured_orders_treatment": 130,
    "refund_rate_increase_pp": 1.0,
    "refund_alerts_persistent": 0,
    "critical_security_or_payment_incident": False,
}
assert evaluate_safety(fake_signals) == ["STOP_OVERRUN"]
print("QA of safety rule only:", evaluate_safety(fake_signals))
~~~

**Các ngưỡng cố ý chỉ minh họa.** Việc dùng một chỉ số ít quan sát để tự động tắt budget có thể gây biến động không cần thiết; ngoại trừ sự cố nghiêm trọng, cần human review theo owner đã định. **Safety monitoring không phải kiểm định tác động thống kê**.

### Cổng quyết định sau dữ liệu mature

~~~python
def final_policy_decision(
    qa_pass, guardrails_pass, valid_experiment,
    effect_point_full_vnd, ci_lower_full_vnd,
    one_off_extra_cost_vnd=400_000
):
    if not qa_pass or not valid_experiment:
        return "INCONCLUSIVE_DATA_OR_DESIGN"
    if not guardrails_pass:
        return "PAUSE_AND_REVIEW_SAFETY"

    # effect point và CI lower là chênh NET CM đã trừ media,
    # nhưng CHƯA trừ extra setup cost tại t0.
    net_point = effect_point_full_vnd - one_off_extra_cost_vnd
    net_lower = ci_lower_full_vnd - one_off_extra_cost_vnd

    if net_point >= 1_000_000 and net_lower > 0:
        return "ELIGIBLE_FOR_STAGED_ROLLOUT"
    if net_point <= -1_000_000 and net_lower < 0:
        return "REVERT_WITH_NEGATIVE_POINT_ESTIMATE"
    return "INCONCLUSIVE_MAINTAIN_SAFE_POLICY"

# Không gọi hàm bằng số giả định base scenario để giả làm trial result.
~~~

**Tránh một lỗ hổng diễn giải:** hai tham số `effect_point_full_vnd` và `ci_lower_full_vnd` ở đây **phải** là output của phân tích thí nghiệm hợp lệ quy đổi về cùng phạm vi 40m, **không** là `s["delta_cm_vnd"]` được tác giả giả định. Nếu CI không có hoặc phản ứng không nhận dạng được, **không gọi hàm để tự quyết định rollout**.
## 32. Python: khung phân tích thí nghiệm địa lý theo cặp, không giả kết quả đã đo

Hàm dưới đây là **template** cho dữ liệu **sau khi test được chạy thật**. Nó không tạo bảng kết quả giả định rồi tuyên bố thắng. Mỗi geo phải có một hàng **đã tổng hợp từ eligible user frame và canonical order/spend ledger**. Dùng `scipy` để tạo CI t minh họa cho mean pair difference; trước khi áp dụng trên dữ liệu thật cần xác minh giả định cặp độc lập và quy tắc suy luận đã pre-register.

~~~python
from scipy import stats

def paired_geo_itt(geo_outcomes):
    """
    Một hàng/geo.
    Bắt buộc có pair_id, arm ('Control'/'Treatment'),
    eligible_users, total_contribution_vnd, total_ad_spend_vnd.

    Estimand: mean của chênh net contribution per eligible user
    giữa 2 geo trong cùng cặp, TRỌNG SỐ CẶP BẰNG NHAU.
    Không phải tự động là total VND uplift toàn 40m.
    """
    required = {
        "pair_id", "arm", "eligible_users",
        "total_contribution_vnd", "total_ad_spend_vnd"
    }
    assert required.issubset(geo_outcomes.columns)
    x = geo_outcomes.copy()

    assert x[["pair_id", "arm"]].notna().all().all()
    assert not x.duplicated(["pair_id", "arm"]).any()
    assert set(x["arm"]) == {"Control", "Treatment"}
    assert (x["eligible_users"] > 0).all()
    assert np.isfinite(x[
        ["eligible_users", "total_contribution_vnd", "total_ad_spend_vnd"]
    ].to_numpy(dtype=float)).all()

    arms_per_pair = x.groupby("pair_id")["arm"].nunique()
    assert arms_per_pair.eq(2).all()
    assert len(x) == 2 * len(arms_per_pair)

    x["net_cm_per_eligible_vnd"] = (
        x["total_contribution_vnd"] - x["total_ad_spend_vnd"]
    ) / x["eligible_users"]

    pairs = x.pivot(
        index="pair_id",
        columns="arm",
        values="net_cm_per_eligible_vnd"
    )
    diff = pairs["Treatment"] - pairs["Control"]
    n_pairs = len(diff)
    assert n_pairs >= 3

    effect = float(diff.mean())
    se = float(diff.std(ddof=1) / np.sqrt(n_pairs))
    t_critical = float(stats.t.ppf(.975, df=n_pairs - 1))
    ci_low = effect - t_critical * se
    ci_high = effect + t_critical * se

    return {
        "n_pairs": n_pairs,
        "estimated_delta_vnd_per_eligible": effect,
        "ci_low_vnd_per_eligible": ci_low,
        "ci_high_vnd_per_eligible": ci_high,
        "pair_differences": diff.sort_index(),
    }

# Không gọi paired_geo_itt(df) vì df ở mục 28 là bảng 4 kênh,
# KHÔNG PHẢI randomization geo outcomes.
# Sau test thật, chỉ dùng đầu ra khi QA, unit independence,
# protocol/weighting và maturity đã được xác minh.
~~~

**Giới hạn của CI t trên paired differences:** không tự giải quyết trọng số user, spillover, finite-population randomization uncertainty, số cụm nhỏ hoặc ước lượng khác pair-weighted. Nếu các điều kiện không phù hợp, dùng randomization inference theo ghép cặp hoặc phân tích đã được thống kê viên phê duyệt. **Không dùng hàm này để suy “95% chắc chắn đạt +2,4m” từ bảng kịch bản.**

### Kiểm trước khi tính CI

- Mỗi pair có **đúng một** Treatment và **đúng một** Control.
- Không trùng geo hoặc user, không lấy nhiều campaign rows như đơn vị random.
- Eligible users được chốt trước exposure, không là số clickers hoặc số đã đặt.
- Cùng window, cùng `data_as_of`, cùng định nghĩa contribution của hai arm.
- Media spend và margin/fulfillment được ghi đầy đủ trên cùng phạm vi.
- Không làm mất những geo có kết quả xấu; missing geo phải được điều tra.
- Trọng số cặp đã chốt từ trước; nếu target là user-weighted, không lấy pair mean không trọng số để diễn giải sai.

## 33. R: đối soát budget-neutral và kịch bản từ cùng một ca

Đoạn **base R** dưới đây tự chứa:

~~~r
channels <- data.frame(
  channel = c(
    "Search Intent", "Social Prospecting",
    "Affiliate Partnerships", "Retargeting"
  ),
  attributed_orders = c(150, 140, 110, 160),
  baseline_spend_vnd = c(12000000, 10000000, 8000000, 10000000),
  proposed_spend_vnd = c(14000000, 10000000, 10000000, 6000000),
  variable_per_order_vnd = c(55000, 75000, 60000, 70000),
  stringsAsFactors = FALSE
)
revenue_per_order_vnd <- 160000
gross_per_order_vnd <- 1000000

channels$platform_revenue_vnd <- (
  channels$attributed_orders * revenue_per_order_vnd
)
channels$gross_gbv_vnd <- (
  channels$attributed_orders * gross_per_order_vnd
)
channels$non_ad_cost_vnd <- (
  channels$attributed_orders * channels$variable_per_order_vnd
)
channels$cm_before_ads_vnd <- (
  channels$platform_revenue_vnd - channels$non_ad_cost_vnd
)
channels$attributed_after_ads_vnd <- (
  channels$cm_before_ads_vnd - channels$baseline_spend_vnd
)
channels$delta_spend_vnd <- (
  channels$proposed_spend_vnd - channels$baseline_spend_vnd
)
channels$gbv_roas <- (
  channels$gross_gbv_vnd / channels$baseline_spend_vnd
)

stopifnot(
  nrow(channels) == 4L,
  !anyDuplicated(channels$channel),
  sum(channels$attributed_orders) == 560,
  sum(channels$baseline_spend_vnd) == 40000000,
  sum(channels$proposed_spend_vnd) == 40000000,
  sum(channels$delta_spend_vnd) == 0,
  sum(channels$gross_gbv_vnd) == 560000000,
  sum(channels$platform_revenue_vnd) == 89600000,
  sum(channels$non_ad_cost_vnd) == 36550000,
  sum(channels$cm_before_ads_vnd) == 53050000,
  sum(channels$attributed_after_ads_vnd) == 13050000,
  identical(as.numeric(channels$delta_spend_vnd),
            c(2000000,0,2000000,-4000000)),
  isTRUE(all.equal(channels$gbv_roas,
                   c(12.5,14,13.75,16)))
)

s <- data.frame(
  scenario = c("cautious", "base", "optimistic"),
  search_delta_cm = c(2000000,3000000,3400000),
  affiliate_delta_cm = c(1600000,2600000,3000000),
  retarget_delta_cm = c(-4800000,-2800000,-1600000)
)
s$delta_cm <- with(
  s, search_delta_cm + affiliate_delta_cm + retarget_delta_cm
)
one_off_cost <- 400000
s$delta_net_cm <- s$delta_cm - one_off_cost

stopifnot(
  identical(as.numeric(s$delta_cm),
            c(-1200000,2800000,4800000)),
  identical(as.numeric(s$delta_net_cm),
            c(-1600000,2400000,4400000))
)

cat("Attributed total ROAS (not incrementality):",
    sum(channels$gross_gbv_vnd) /
      sum(channels$baseline_spend_vnd), "\n")
print(channels)
cat("Scenario sensitivity, NOT experimental CI:\n")
print(s)
~~~

**R không chứng minh chính sách tạo +2,4 triệu thật.** Nó chỉ kiểm toán một phép tính được định nghĩa bằng giả định. Muốn có bằng chứng, cần chạy thí nghiệm hợp lệ và đọc các kết quả đo được sau maturity.

## 34. PostgreSQL: tạo outcome theo geo từ user frame, order ledger và spend ledger

Một schema minh họa gồm:

- `experiment_geo_assignment(experiment_id, geo_id, pair_id, arm, assignment_version)` — **một dòng/geo**, randomize trước 01/02.
- `eligible_user_frame(experiment_id, user_id, geo_id, eligible_at)` — **một dòng/user** đã xác định geo **trước treatment**.
- `canonical_completed_order_economics(snapshot_id, order_id, user_id, completed_at, platform_revenue_vnd, non_ad_variable_cost_vnd)` — **một dòng/order**, refund/adjustments đã giải quyết, không nhân phí.
- `geo_campaign_spend_ledger(snapshot_id, geo_id, channel, spend_day_local, spend_vnd)` — bảng spend theo geo/kênh/ngày, đã dedup invoice/campaign.

Đây là schema **mang tính thiết kế**, không khẳng định tồn tại ở một cơ sở dữ liệu cụ thể. Query PostgreSQL sau xây **một hàng/geo** để phân tích **all eligible-user outcomes**, không yêu cầu order có paid attribution:

~~~sql
WITH
p AS (
    SELECT
        'BUDGET_MIX_2027_02'::text AS experiment_id,
        '2027-03-15T00:00:00+07'::text AS snapshot_id,
        TIMESTAMPTZ '2027-02-01 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2027-03-08 00:00:00+07' AS end_outcome_at,
        DATE '2027-02-01' AS start_spend_day,
        DATE '2027-03-01' AS end_spend_day
),
assignment AS (
    SELECT
        a.geo_id, a.pair_id, a.arm
    FROM experiment_geo_assignment AS a
    CROSS JOIN p
    WHERE a.experiment_id = p.experiment_id
      AND a.arm IN ('Control', 'Treatment')
),
eligible AS (
    SELECT u.user_id, u.geo_id
    FROM eligible_user_frame AS u
    CROSS JOIN p
    WHERE u.experiment_id = p.experiment_id
      AND u.eligible_at < p.start_at
),
orders_by_user AS (
    SELECT
        o.user_id,
        COUNT(*) AS completed_orders,
        SUM(o.platform_revenue_vnd) AS revenue_vnd,
        SUM(o.non_ad_variable_cost_vnd) AS variable_cost_vnd,
        SUM(o.platform_revenue_vnd
            - o.non_ad_variable_cost_vnd) AS contribution_vnd
    FROM canonical_completed_order_economics AS o
    CROSS JOIN p
    WHERE o.snapshot_id = p.snapshot_id
      AND o.completed_at >= p.start_at
      AND o.completed_at < p.end_outcome_at
    GROUP BY o.user_id
),
users_by_geo AS (
    SELECT
        e.geo_id,
        COUNT(*) AS eligible_users,
        COALESCE(SUM(o.completed_orders), 0) AS completed_orders,
        COALESCE(SUM(o.revenue_vnd), 0) AS platform_revenue_vnd,
        COALESCE(SUM(o.variable_cost_vnd), 0) AS non_ad_cost_vnd,
        COALESCE(SUM(o.contribution_vnd), 0) AS cm_vnd
    FROM eligible AS e
    LEFT JOIN orders_by_user AS o
        ON o.user_id = e.user_id
    GROUP BY e.geo_id
),
spend_by_geo AS (
    SELECT
        s.geo_id,
        SUM(s.spend_vnd) AS ad_spend_vnd
    FROM geo_campaign_spend_ledger AS s
    CROSS JOIN p
    WHERE s.snapshot_id = p.snapshot_id
      AND s.spend_day_local >= p.start_spend_day
      AND s.spend_day_local < p.end_spend_day
    GROUP BY s.geo_id
)
SELECT
    a.pair_id,
    a.geo_id,
    a.arm,
    COALESCE(u.eligible_users, 0) AS eligible_users,
    COALESCE(u.completed_orders, 0) AS completed_orders,
    COALESCE(u.platform_revenue_vnd, 0) AS platform_revenue_vnd,
    COALESCE(u.non_ad_cost_vnd, 0) AS non_ad_cost_vnd,
    COALESCE(u.cm_vnd, 0) AS total_contribution_vnd,
    COALESCE(s.ad_spend_vnd, 0) AS total_ad_spend_vnd,
    CASE
      WHEN COALESCE(u.eligible_users, 0) > 0
      THEN (
        COALESCE(u.cm_vnd, 0) - COALESCE(s.ad_spend_vnd, 0)
      )::numeric / u.eligible_users
      ELSE NULL
    END AS net_cm_per_eligible_vnd
FROM assignment AS a
LEFT JOIN users_by_geo AS u
    ON u.geo_id = a.geo_id
LEFT JOIN spend_by_geo AS s
    ON s.geo_id = a.geo_id
ORDER BY a.pair_id, a.arm;
~~~

### Điểm đặc biệt của SQL này

- **Bắt đầu từ assignment**, không bắt đầu từ orders, để vẫn giữ geo có **0 đơn**.
- **Eligible frame** có những người không hề click/đặt; phục vụ ITT theo chính sách geo.
- `orders_by_user` aggregate mỗi user trước khi join frame → nếu mỗi order có nhiều event, canonical source phải xử lý trước.
- **Ad spend** tổng hợp độc lập về geo → không bị nhân lên khi join một spend row với hàng trăm orders.
- Không có bộ lọc `order_paid_attributed_channel` trong outcome: nếu một đơn chuyển nhãn sang Organic nhưng thực sự xảy ra, **total CM vẫn được tính**.
- Đo outcome đến **08/03 00:00+07** để giả định cửa sổ 7 ngày sau cuối kỳ ngân sách, nhưng **không cộng spend tháng 3** nếu policy chỉ chạy tháng 2.
- `snapshot_id` phải biểu diễn nguồn đã biết đến **15/03 00:00+07**; phải đối soát các khoản refund/chargeback và chi phí đã trưởng thành.
- Nếu bảng `eligible_user_frame` có **nhiều dòng/user**, `SUM(CM)` bị nhân. Phải kiểm uniqueness **trước** SQL hoặc có constraint ở nguồn, không dùng `COUNT(DISTINCT user_id)` như cách chữa mọi phép SUM.
- `eligible_users=0` cần công bố **N/A**, không cố tính \(0/0\).

**Đặc biệt về phạm vi:** nếu đơn đủ điều kiện hoàn tất sau policy exposure 7 ngày nhưng nguồn không ghi được mốc qualifying touch, query trên dùng fixed outcome calendar window. Đó là một **estimand đo tổng kết quả theo thời gian**, không tương đương last-click attribution cohort. Nếu muốn gắn chính xác từng exposure horizon, phải chốt eligible cohort/time và exposure rules trước, tránh chọn hành vi đã xảy ra sau randomization làm điều kiện mẫu.

## 35. Bộ QA cần có trước khi coi dữ liệu thí nghiệm là đủ tin cậy

| Lớp kiểm | Yêu cầu | Hành động khi không đạt |
| --- | --- | --- |
| **Assignment** | Chính xác một arm/geo, một geo/cặp, đúng version | Không phân tích; sửa assignment |
| **Frame** | Một `user_id` duy nhất trong experiment, geo từ trước t0 | Dừng join nếu duplicate/cross-arm |
| **Order ledger** | `order_id` canonical unique, COMPLETED hợp lệ | Reconcile state, retry và order rollback |
| **Contribution** | Hoa hồng, fee, refunds, payment/support/risk/subsidy đúng policy | Quarantine và đối chiếu finance |
| **Order/cost completeness** | Không thiếu cost ở một arm có hệ thống | Đánh dấu DATA_INVALID |
| **Spend** | Tất cả media spend đúng geo/arm, kể cả quảng cáo không tạo đơn | Dừng ROI nếu invoice chưa reconcile |
| **Time/maturity** | Click/assignment, order và refund đúng cửa sổ đã chốt | Giữ provisional, không quyết định final |
| **Geo leakage** | Cross-exposure và cross-market orders được audit | Pause nếu nhận dạng bị phá |
| **Supply** | Không có thay đổi listing/giá tạo spillover không đo | Xem interference, có thể đổi thiết kế |
| **Privacy** | Audience/suppression theo consent và quy tắc lưu dữ liệu | Dừng xử lý khi có vi phạm |
| **Version** | Snapshot + metric definitions + experiment analysis plan | Không trộn nguồn khác version |

**Nguồn server financial ledger ưu tiên để tính contribution**, còn SDK/click logs giúp giải thích đường chuyển đổi. Không lấy số gross purchase từ platform ad report làm proxy cho platform revenue đã được Finance đối soát.

## 36. Nếu geo-randomization không khả thi, lựa chọn thay thế có giới hạn

Có thể cân nhắc, tùy điều kiện kỹ thuật:

1. **User-level randomized suppression** riêng cho Retargeting, với ngân sách và frequency cap được kiểm soát. Tốt để ước lượng lift của retargeting **trong audience đủ điều kiện**, nhưng **chưa trực tiếp đo hiệu ứng toàn chính sách chuyển ngân sách giữa ba kênh**.
2. **Geo switchback** luân phiên chính sách theo thị trường và kỳ, cân bằng theo chu kỳ/seasonality, pre-register carryover và washout. Có nguy cơ learning phase, spillover và chiến dịch ảnh hưởng quá thời gian switch.
3. **Cluster-randomized market-level holdout** theo supply market lớn hơn địa lý hành chính, để giảm interference.
4. **Synthetic control / DiD** nếu thực sự không randomize được, nhưng cần parallel trends hoặc các giả định nhận dạng khác; đối chiếu pretrend, placebo và sensitivity. Không tự gọi correlation là causal.
5. **Marketing mix model (MMM)** cho phản ứng spending theo thời gian/kênh, kiểm seasonality/adstock/saturation; kết quả phụ thuộc giả định, độ phân giải và biến thiếu. MMM không thay thế thử nghiệm tốt khi cần xác minh một thay đổi nhỏ.
6. **Staged experiment** ở vài thị trường đủ tách biệt để kiểm setup và ước lượng variance, rồi thiết kế lại khi biết feasibility.

**Tuyệt đối không kết luận “chuyển 4 triệu tạo thêm 2,4 triệu lợi nhuận” chỉ từ việc comparing tháng trước với tháng sau**, vì có thể khác mùa vụ, giá thuê, supply, chiến dịch, nền tảng auction và người dùng.

## 37. Mẫu memo cho đội tăng trưởng, tài chính và sản phẩm

> **Đề xuất:** Thử nghiệm chuyển ngân sách **4/40 triệu VND** từ Retargeting sang Search (+2m) và Affiliate (+2m), giữ Social, **không** triển khai toàn bộ vô điều kiện.  
> **Cơ sở quan sát giả định:** Kỳ nền có **560 order được gán**, gross GBV **560m**, platform revenue **89,6m**, non-ad costs **36,55m**, contribution trước ads **53,05m**, ads spend **40m**, attributed contribution sau ads **+13,05m**. Retargeting có gross ROAS cao nhất (**16×**) nhưng mức incrementality chưa được đo.  
> **Giả định phản ứng:** Search +3,0m CM, Affiliate +2,6m, Retarget giảm −2,8m khi chuyển tiền, tức **+2,8m ΔCM**; trừ **0,4m setup** còn **+2,4m modeled net uplift**. Kịch bản thận trọng **−1,6m** cho thấy rủi ro thực sự. Các con số này **không là kết quả holdout**.  
> **Kiểm chứng:** Geo holdout ghép cặp, Control giữ mix cũ, Treatment dùng mix mới, tổng spend thử **40m** cho hai arm; đo **net contribution/eligible user ITT** và chuẩn hóa ra toàn thị trường khi đủ giả định. Chốt power, 95% CI, dữ liệu refunds/chi phí và ảnh hưởng supply trước khi chạy.  
> **Điều kiện dừng:** dừng/pause khi vượt pacing cap, lỗi suppression/geo, cost ledger không hoàn chỉnh, sự cố nghiêm trọng, refund/cancellation hoặc supply quality xấu đi theo trigger đăng ký trước.  
> **Điều kiện mở rộng:** sau final data-as-of **15/03/2027**, QA+guardrails PASS, point estimate net uplift toàn phạm vi **≥1m**, **cận dưới CI 95% >0** sau setup; nếu không thì giữ/hoàn nguyên và xem xét phép đo khác.  
> **Owner:** Growth vận hành, Finance đối soát, Data phân tích, Product/Support kiểm guardrails, Privacy giám sát consent.  
> **Giới hạn:** số liệu học tập giả định; 20 cặp thị trường chưa được chứng minh đủ power; có rủi ro spillover, mùa vụ, saturation và sai khác marginal value.

**Mẫu memo tránh chữ “phải chuyển ngân sách”** khi chưa có đo causal. Đề xuất phù hợp hiện tại là **một test có điều kiện**, với quyền dừng và kế hoạch kiểm chứng đủ cụ thể để phê duyệt hoặc bác bỏ.

## 38. Những lỗi phổ biến khi biến attribution thành quyết định chi tiền

| Kết luận hoặc thao tác sai | Vấn đề | Cách sửa |
| --- | --- | --- |
| “Retargeting ROAS cao nhất nên tăng ngân sách ngay” | Average attributed ≠ marginal incremental | Thử chính sách/holdout, đo total CM |
| “Kênh có ROAS thấp chắc không có ích” | Có thể tạo khách mới thật hoặc halo | Xem contribution, iROAS, CLV cùng horizon |
| “Chuyển 4m tức tăng tổng ngân sách 4m” | Chỉ là reallocation +2+2−4=0 | Đối soát tổng old/new đều 40m |
| “+13,05m attributed +2,4m giả định = 15,45m chắc chắn” | Trộn trạng thái dữ liệu và hệ đo | Tách baseline attributed, scenario và test causal |
| “Chỉ cần so số đơn last-click trước/sau” | Attribution label shift và seasonality | Randomize policy và đo total eligible CM |
| “Tăng Search 2m cho ra số đơn +16,7% vì spend tăng 16,7%” | Response curve không tuyến tính | Đo/ước lượng marginal return |
| “Cắt Retarget mất đúng 40% số order Retarget” | Attribution và behavior khác nhau | Holdout, policy response estimates |
| “Tất cả chi phí quảng cáo là CM variable/order” | Dễ trừ ad spend hai lần | Tách non-ad variable costs và media spend |
| “Gộp setup 0,4m trong media 40m nhưng vẫn giữ spend 40m” | Vượt cap tổng tiền thực | Có hai cap rõ hoặc giảm media/duyệt thêm |
| “40m cho mỗi arm” | Thực nghiệm vượt tổng 40m | Split 20m/arm trong case |
| “Chọn người đã click/đặt đơn để so treatment-control” | Post-treatment selection | ITT trên eligible audience định nghĩa từ trước |
| “40 thị trường = 40 nghìn user random độc lập” | Cluster randomization | Suy luận theo geo/pair, không click |
| “Đo CM từ order được attribution cho kênh mới” | Organic/channel cannibalization | Total CM all eligible |
| “Dùng pair mean khi báo total user impact không xem size” | Sai estimand/weighting | Chốt eligible-user weighting từ trước |
| “Nếu refund tăng 3pp thì p-value chắc <0,05” | Ngưỡng safety ≠ statistical significance | Pause review và CI riêng |
| “Một ngày p<0,05 nên ngừng test để công bố thắng” | Repeated peeking, inflated false positives | Fixed final hoặc alpha spending pre-registered |
| “Đơn hoàn tất đầu tháng 3 phải bỏ” | Cần outcome 7d sau click cuối tháng 2 | Maturity window theo contract |
| “Đơn được quy gán mới = incremental orders” | Credit không là causal lift | Đo holdout/geo policy effect |
| “Chỉ giữ geo có spend và orders để tính hiệu ứng” | Loại outcome thấp và zero-order geos | Frame từ assignment, LEFT JOIN outcomes |
| “Nếu data lỗi thì xóa ngày xấu để cứu test” | Cherry-pick, phá randomization | Incident, invalidation và protocol version |
| “Geo spillover chỉ ảnh hưởng attribution” | Có thể phá causal comparison | Audit cross market supply và exposure |
| “Kịch bản thấp/cao là khoảng CI” | Không có mô hình xác suất hoặc sampling | Gọi sensitivity, CI cần dữ liệu thử |
| “Cận dưới CI dương nhưng guardrail nghiêm trọng xấu đi vẫn rollout” | Tối ưu metric bỏ qua an toàn | Guardrails là điều kiện bắt buộc |
| “Thử nghiệm thắng một lần nên scale vô hạn không giảm hiệu quả” | Saturation, auction, supply | Staged ramp và đo marginal CM liên tục |
| “Một metric +VND đủ để mở rộng” | Có thể costs/quality chưa ghi đủ | QA, economics, uncertainty, owner sign-off |
## 39. Bài tập: lập kế hoạch tái phân bổ và phê duyệt thử nghiệm

**Quy tắc làm bài:** chỉ dùng dữ liệu bốn kênh ở các mục 5–12; số tháng 2/2027 và phản ứng biên là **kịch bản chưa được đo**. Không lấy kết quả attributed tháng 11 cộng thẳng vào modeled lift để báo thực hiện.

### A. Phân biệt attributed economics và hiệu quả tăng thêm

1. Phân biệt **attributed gross GBV-ROAS**, **attributed CM after ads**, **incremental CM** và **incremental net CM after setup**.
2. Vì sao Retargeting ROAS **16×** chưa đủ để quyết định tăng hay giữ nguyên ngân sách?
3. Với một order GBV 1 triệu, hoàn 100 nghìn, commission 15% trên net, fee 25 nghìn, tính platform revenue.
4. Với Search variable cost/order 55 nghìn, contribution/order bằng bao nhiêu?
5. Tính contribution/order của Social, Affiliate và Retargeting.
6. Tính tổng 560 đơn được gán, gross GBV và total platform revenue của kỳ nền.
7. Tính non-ad costs kỳ nền của từng kênh và tổng.
8. Tính CM trước ads và sau ads kỳ nền toàn portfolio.
9. Vì sao **+13,05 triệu** số dư attributed không thể gọi là incremental profit?
10. Vì sao một đơn đổi nhãn từ Retargeting sang Organic sau thay ngân sách không tự chứng minh mất đơn?

### B. Chốt budget-neutral và kịch bản

11. Ghi lại ngân sách cũ/mới của bốn kênh và tổng mỗi phương án.
12. Tính \(\sum\Delta Spend\). Có tăng tổng media spend không?
13. Số tiền thực sự **chuyển giữa các kênh** là bao nhiêu? Chiếm bao nhiêu phần trăm tổng media?
14. Retargeting giảm bao nhiêu phần trăm so với **ngân sách riêng** ban đầu?
15. Nếu chỉ chuyển +2m Search, +2m Affiliate, −4m Retarget, mô hình dự kiến thay CM cơ sở thế nào?
16. Trừ setup cost 0,4m đúng một lần, số dư tăng thêm cơ sở bằng bao nhiêu?
17. Tính \(\Delta NetCM\) của kịch bản thận trọng và thuận lợi.
18. Vì sao khoảng từ −1,6m tới +4,4m **không** là confidence interval?
19. Với Affiliate +2,6m CM, Retargeting mất 2,8m CM và setup 0,4m, Search cần thêm ít nhất bao nhiêu CM để **hòa vốn ròng**?
20. Cùng giả định câu 19, Search cần thêm bao nhiêu CM để đạt **mức đáng làm +1,0m ròng** (chưa xét CI)?
21. Nếu chỉ **cắt 4m Retarget** và không tái đầu tư, theo giả định mất 2,8m CM, \(\Delta(CM-AdSpend)\) trước setup là bao nhiêu? Có được gọi đó là tác động đã chứng minh không?

### C. Thiết kế thí nghiệm và kiểm chứng

22. Chọn **primary outcome** phản ánh chính sách chuyển budget, nêu đúng grain.
23. Vì sao chỉ phân tích `last_click_attributed_orders` có thể bỏ sót cannibalization?
24. Với 20 cặp thị trường, mỗi cặp có một Treatment và một Control, có bao nhiêu geo trong mỗi arm? **Đơn vị random là gì?**
25. Với tổng media spend 40m chia đều exposure hai arm, budget **Control** từng kênh là bao nhiêu?
26. Với cùng giả định, budget **Treatment** từng kênh là bao nhiêu?
27. Vì sao không được tính 40m **cho mỗi arm** trong ca này?
28. Cần những dữ liệu gì để xác định 20 cặp đã đủ power? Có thể tính power chỉ từ bảng 4 kênh không?
29. Phân biệt **safety hard stop** với quyết định **efficacy statistical stop**.
30. Nêu ba dấu hiệu buộc tạm dừng vì **dữ liệu/tracking** mà chưa kết luận phương án mới thua.
31. Có thể đánh giá cuối vào ngày 01/03/2027 khi outcome window và refund lag chưa đủ không? Nêu mốc final as-of đã chốt.
32. Vì sao geo assignment phải dựa trên trạng thái **trước treatment**, không theo market người dùng giao dịch cuối cùng sau khi thấy quảng cáo?
33. Nêu một rủi ro **interference giữa geos** và một cách kiểm.
34. Vì sao dùng p-value nhỏ hơn 0,05 của primary KPI vào bất kỳ ngày nào trong 28 ngày rồi dừng là sai?
35. Nếu point estimate net uplift toàn phạm vi **+1,5m** nhưng cận dưới CI 95% sau setup **−0,2m**, guardrails PASS, có đủ điều kiện rollout theo protocol không?
36. Nếu nguồn refund của Treatment thiếu trên 2% order trong 48h liên tiếp, nên ghi trạng thái gì? Có thể tuyên bố treatment tốt vì số CM tạm cao không?
37. Nêu sự khác nhau giữa **marginal CMROAS** và **attributed gross GBV ROAS** khi tăng chi cho Search.
38. Đề xuất hai guardrails giúp bảo vệ khách/đối tác khi chiến dịch đẩy thêm nhu cầu vào vùng nguồn cung ít.
39. Tại sao một đối chiếu “trước–sau” giữa tháng 11 và tháng 2 không đủ để suy tác động chính sách?
40. Viết **memo 120–180 từ** gồm: phân bổ mới, số liệu nền, kịch bản thận trọng/cơ sở, kế hoạch geo test, hard stops, tiêu chí mở rộng và giới hạn.

## 40. Tự đối chiếu bài tập

1. **Attributed ROAS** chia **gross GBV được gán** cho spend; **attributed CM after ads** = CM trên đơn được gán − spend; **incremental CM** là chênh CM phản thực tế giữa chính sách mới/cũ; **incremental net CM after setup** còn trừ \(\Delta AdSpend\) và chi phí triển khai thêm.
2. Retarget có thể gán công lao cho khách vốn đã có ý định thuê; ROAS 16× **không ước lượng CM mất khi cắt 4m hoặc CM có thêm khi tăng tiền**.
3. Net booking \(1.000.000-100.000=900.000\); commission **135.000**, fee **25.000**, platform revenue **160.000 VND**.
4. \(160.000-55.000=\boxed{105.000\ \mathrm{VND/order}}\).
5. Social **85.000**, Affiliate **100.000**, Retargeting **90.000 VND/order**.
6. **560 orders**, gross GBV **560 triệu**, platform revenue \(560\times160.000=\boxed{89,6\ \mathrm{triệu\ VND}}\).
7. Search \(150\times55.000=\boxed{8,25m}\); Social \(140\times75.000=\boxed{10,50m}\); Affiliate \(110\times60.000=\boxed{6,60m}\); Retarget \(160\times70.000=\boxed{11,20m}\). Tổng **36,55 triệu VND**.
8. \(89,60-36,55=\boxed{53,05m}\) trước ads; \(53,05-40=\boxed{+13,05m}\) sau ads **theo attribution**.
9. Attributed orders có thể đã mua nếu không chạy ads; không có randomization/counterfactual hoặc total incremental effect. Fixed costs cũng chưa đủ.
10. Kênh nhận công lao thay đổi, nhưng **total valid completed orders và CM trên eligible population** có thể không đổi.
11. Old **(12,10,8,10)m**; new **(14,10,10,6)m**, theo Search/Social/Affiliate/Retarget. Tổng đều **40m**.
12. \(+2+0+2-4=\boxed{0m}\); media spend **không tăng**.
13. **4 triệu** được chuyển, bằng \(4/40=\boxed{10\%}\) media; không nói chuyển 8 triệu do cộng dấu tuyệt đối hai lần.
14. \(4/10=\boxed{40\%}\) ngân sách Retargeting ban đầu.
15. \(\Delta CM=+3,0+2,6-2,8=\boxed{+2,8m}\) **theo giả định**.
16. \(\Delta NetCM=2,8-0,4=\boxed{+2,4m}\), chưa được kiểm chứng.
17. Thận trọng \(+2,0+1,6-4,8-0,4=\boxed{-1,6m}\); thuận lợi \(+3,4+3,0-1,6-0,4=\boxed{+4,4m}\).
18. Vì các cận do người phân tích **đặt giả định**, chưa có sampling/randomization distribution, không có coverage 95%.
19. Gọi Search \(x\): \(x+2,6-2,8-0,4\ge0\Rightarrow \boxed{x\ge0,6m}\) CM tăng.
20. \(x+2,6-2,8-0,4\ge1,0\Rightarrow\boxed{x\ge1,6m}\); đây **chưa** là ngưỡng CI.
21. Retarget giảm spend **−4m**, CM giảm **−2,8m** → \(\Delta(CM-Ads)=(-2,8)-(-4)=\boxed{+1,2m}\) theo giả định, **không** phải causal estimate đã đo.
22. **Net contribution (platform revenue−non-ad variable costs−media) trên mỗi eligible user**, theo geo được randomize, hoặc estimand trọng số tương đương được pre-register.
23. Order có thể chuyển nhãn sang Organic/kênh khác khi thay budget; chỉ nhìn order attributed làm mất/cộng công lao mà **total CM** có thể không đổi.
24. **20 geo/arm**, tổng 40; đơn vị random là **geo trong cặp**, không click, order hay user.
25. Control nửa exposure: Search **6m**, Social **5m**, Affiliate **4m**, Retarget **5m**, tổng **20m**.
26. Treatment: Search **7m**, Social **5m**, Affiliate **5m**, Retarget **3m**, tổng **20m**.
27. Vì 40m là media cap **cho toàn thử nghiệm**; 40m/arm thành 80m, phá budget-neutral.
28. Cần variance/covariance của paired geo outcomes, eligible/user counts, ICC/cross-geo leakage, MDE, α/power và thời gian; bảng attributed **4 kênh không đủ**.
29. Hard stop là **ngưỡng vận hành/đạo đức** để ngăn rủi ro, có thể dừng bất kỳ lúc nào; efficacy stop phải pre-register và điều chỉnh repeated looks hoặc fixed final.
30. Ví dụ spend ledger trùng/thiếu, order/CM missing 2% nhiều ngày, geo assignment contamination, refund chưa mature hoặc tracking taxonomy đổi.
31. **Không**; outcome hoàn tất sau cuối tháng 2 và refund có thể đến tới **14/03**; final as-of theo giả định **15/03/2027 00:00+07**.
32. Geo sau quảng cáo có thể là biến **hậu can thiệp**, làm lệch selection và phá randomization.
33. Ví dụ listing dùng chung hai geo; kiểm khách từ treatment đặt mất slot của control, cross-geo supply graph, marketplace out-of-stock/fill rate và delivered ads ngoài geo.
34. Nhìn p mỗi ngày và dừng ở lần nhỏ nhất làm tăng false positive; cần fixed final hoặc group sequential/always-valid pre-registered.
35. **Không**: cận dưới sau setup **−0,2m** không lớn hơn 0; đánh dấu **INCONCLUSIVE**, mặc dù point +1,5m vượt ngưỡng kinh doanh.
36. **PAUSE_DATA_QUALITY** và review/backfill; không gọi treatment tốt nếu contribution tạm cao do thiếu refund.
37. Marginal CMROAS \(=\Delta CM/\Delta Spend\) của đơn **tăng thêm do chính sách**; gross GBV ROAS dùng **giá trị được quy gán/spend hiện tại**, không causal.
38. Ví dụ **availability/fill rate**, **cancellation/refund**, support burden, payment failure, partner complaint; guardrails có mẫu số/window và owner.
39. Do seasonality (ví dụ kỳ lễ), đấu giá, listing supply, competitor campaigns, giá thuê, channel mix có thể đổi; cần đối chứng cùng kỳ hoặc giả định nhận dạng mạnh.
40. Memo đạt khi nêu old (12,10,8,10)→new (14,10,10,6), media **40m**, baseline 560 orders/CM **53,05m**/attributed after ads **13,05m**, modeled base **+2,4m sau setup** vs cautious **−1,6m**, đây **không** là measured causal; geo matched holdout/ITT, budget and quality stops, 95% CI lower >0 + point ≥1m sau setup, nguồn mature và không mở rộng nếu chưa đủ chứng cứ.

## 41. Checklist: đủ điều kiện gửi đề xuất phân bổ ngân sách cho lãnh đạo?

~~~text
CÂU HỎI / NGỮ NGHĨA
[ ] Mục tiêu là attributed ROI, incremental net contribution hay CLV?
[ ] Doanh thu nền tảng agent khác gross GBV và tiền thu hộ được nêu rõ.
[ ] Chi phí đã trừ: non-ad variable, ads, setup, fixed, tax được phân biệt.
[ ] Không gọi attributed after-ad CM là causal incremental profit.
[ ] Nêu cohort/time window, 7d outcome, 7d refund lag và data_as_of.
[ ] Không dùng clickers/transactors làm mẫu số primary hậu treatment.
[ ] Câu hỏi kinh doanh có MDE và decision threshold trước experiment.

BẢNG NGÂN SÁCH / UNIT ECONOMICS
[ ] Có đủ cả 4 kênh, spend old/new, share, delta và owner.
[ ] Old media spend 40m, new media spend 40m, sum(delta)=0.
[ ] 4m là khoản chuyển thực sự, không cộng hai chiều thành 8m.
[ ] Search +2m, Affiliate +2m, Social 0, Retarget -4m.
[ ] Retarget giảm 40% budget riêng, rủi ro learning/supply đã nêu.
[ ] Chi phí setup 0,4m ở ngoài media cap hoặc được phê duyệt riêng.
[ ] Attribution ledger một order không bị nhận credit 100% ở nhiều kênh.
[ ] Unit economics theo order, không nhân phí/GBV qua join.
[ ] Baseline attributed 560 orders, 560m GBV, 89,6m revenue.
[ ] Baseline CM 53,05m, ads 40m, attributed after ads +13,05m.

KỊCH BẢN / TÍNH NHẠY
[ ] Tất cả delta CM được gắn nhãn ASSUMPTION, không OBSERVED.
[ ] Base +2,8m CM, trừ setup 0,4m còn +2,4m modeled net.
[ ] Cautious -1,6m, optimistic +4,4m đều được trình bày.
[ ] Không gọi khoảng kịch bản là CI hoặc causal evidence.
[ ] Đã xem marginal response, cannibalization, auction/supply saturation.
[ ] Không cộng thêm modeled uplift vào attributed baseline để báo realized.

THIẾT KẾ KIỂM CHỨNG
[ ] Experimental unit (geo), assignment, paired matching pre-period rõ.
[ ] Nếu dùng 20 cặp thì phải tính lại power, không mặc định đủ.
[ ] Control/Treatment 20m media mỗi arm, tổng test chỉ 40m.
[ ] Geo/user thuộc arm từ pre-treatment, không lọc theo click/order.
[ ] Primary total net CM/eligible và trọng số được pre-register.
[ ] Không chỉ đo attributed channel orders; organic/other orders vẫn tính.
[ ] Cross-geo exposure, supply spillover và ad-platform interference được audit.
[ ] Outcome và refund mature tới data_as_of, metric snapshot có version.
[ ] Suy luận CI/p-value theo randomization unit geo/pair, không raw clicks.
[ ] Fixed final, alpha spending nếu interim, không repeated peeking.

ĐIỀU KIỆN DỪNG / RA QUYẾT ĐỊNH
[ ] Có hard stop về budget pacing và sự cố an toàn/chi trả.
[ ] Có pause nếu mất geo isolation, tracking hoặc chi phí nguồn.
[ ] Có guardrails quality: refund, cancellation, fill rate, support.
[ ] Safety trigger khác efficacy statistical stop được giải thích.
[ ] Incident commander, quyền rollback và change log được chỉ định.
[ ] Final readout theo maturity, không lấy quyết định từ provisional data.
[ ] Point estimate full net uplift >= 1m và CI 95% lower >0 sau setup.
[ ] Guardrails và QA PASS là điều kiện BẮT BUỘC trước staged rollout.
[ ] Thiếu power/contamination -> INCONCLUSIVE, không tự gán winner.
[ ] Rollout chia giai đoạn, monitor marginal value và refund/supply.
[ ] Có kế hoạch hoàn nguyên nếu giảm hiệu quả hoặc guardrail vi phạm.

BÁO CÁO / QUẢN TRỊ
[ ] Nêu rõ mọi số trong bài là tình huống học tập giả định.
[ ] Báo cả trường hợp âm và độ bất định, không chỉ kịch bản đẹp.
[ ] Đối soát Finance (costs), Growth (spend), Data (causal analysis).
[ ] Product/Support bảo vệ khách/đối tác; Privacy kiểm consent.
[ ] Owner, deadline, protocol version và data-as-of được ghi.
[ ] Phân biệt technical write/readback với QA nội dung học thuật/publish.
~~~

## 42. Kết luận: chỉ đổi ngân sách khi đã biết điều kiện thắng, điều kiện dừng và cách đo

Trong ca hư cấu, bốn kênh đang chi tổng **40 triệu VND**, ghi nhận **560 order được quy gán** và **53,05 triệu contribution trước ads**. Số dư theo attribution là **+13,05 triệu**, nhưng **không phải** lợi ích nhân quả do marketing. Retargeting có **gross GBV ROAS 16×**, cao nhất, nhưng điều đó không đủ để kết luận đồng chi tiếp theo ở kênh này tạo thêm nhiều giá trị nhất.

Đề xuất có điều kiện là **giảm Retargeting 4 triệu**, tăng **Search 2 triệu** và **Affiliate 2 triệu**, giữ Social. Tổng ad spend vẫn **40 triệu**. Nếu các phản ứng biên giả định đúng, contribution tăng **2,8 triệu**, trừ setup một lần **0,4 triệu** còn **+2,4 triệu** ròng; nhưng kịch bản thận trọng cho **−1,6 triệu**, nên **không có đủ bằng chứng để lập tức triển khai toàn bộ**.

Quy trình ra quyết định phải đi cùng một protocol đo: **thị trường ghép cặp, Treatment–Control, total net contribution trên eligible users theo ITT, data maturity, suy luận ở geo level, guardrails và cap ngân sách**. Sự cố bảo mật/chi trả hay mất dữ liệu phải được dừng hoặc tạm dừng theo quy tắc vận hành. Thành công kinh doanh chỉ được xem xét sau khi có **ước lượng và CI từ thí nghiệm hợp lệ**, không phải từ một kịch bản hoặc ROAS quy gán.

**Ghi nhớ:** Một đề xuất phân bổ ngân sách tốt luôn trả lời đồng thời **“chuyển bao nhiêu, từ đâu sang đâu?”, “kỳ vọng lợi ích thật dựa trên giả định nào?”, “khi nào phải dừng hoặc hoàn nguyên?” và “đo bằng đối chứng nào trước khi mở rộng?”**








