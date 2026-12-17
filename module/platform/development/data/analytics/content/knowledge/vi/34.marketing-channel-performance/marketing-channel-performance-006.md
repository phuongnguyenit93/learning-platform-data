# Phân biệt CAC theo kênh với CAC tính trên tổng chi phí thu hút

Một ứng dụng cho thuê đang thảo luận ngân sách marketing. Báo cáo cho thấy **Search Ads có CAC 1,5 triệu đồng/khách hàng**, **Paid Social 3 triệu đồng/khách hàng**, còn báo cáo tài chính nói **CAC toàn doanh nghiệp khoảng 2,18 triệu đồng/khách hàng mới**. Ba con số này có mâu thuẫn không? **Không nhất thiết.** Search và Social có thể đang lấy **chi phí trực tiếp của riêng kênh** chia cho **khách hàng mới được ghi nhận cho kênh đó**; còn CAC toàn doanh nghiệp dùng **toàn bộ chi phí thu hút hợp lệ**, gồm cả nhân sự, công cụ, vận hành và các khoản chi chung, chia cho **toàn bộ khách hàng mới đủ điều kiện**.

Nếu không nói rõ hai mẫu số và phạm vi chi phí, một kênh trông rẻ có thể chỉ vì một phần chi phí đã nằm ở đội khác, hoặc vì hệ thống attribution nhận toàn bộ công lao cho lần nhấp cuối. Một chỉ số **CAC theo kênh** có thể hữu ích để vận hành và phân bổ ngân sách; một chỉ số **fully-loaded/blended CAC** hữu ích để kiểm tra kinh tế thu hút khách hàng của toàn bộ tổ chức. Cả hai đều cần định nghĩa rõ, nhưng **không thay thế nhau**, và **không chỉ riêng CAC quan sát được chứng minh kênh nào tạo ra khách hàng tăng thêm**.

Bài **“Phân biệt CAC theo kênh với CAC tính trên tổng chi phí thu hút”** thuộc chương **Hiệu quả kênh marketing** của module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích, sử dụng Python hoặc R để khám phá dữ liệu, đánh giá giả thuyết, phân khúc và thử nghiệm, rồi đưa ra khuyến nghị dựa trên bằng chứng. Bài vì vậy kết hợp **metric contract, đối soát chi phí–khách hàng, attribution, độ trễ chuyển đổi, tính tăng thêm (incrementality), SQL/Python/R**, bài tập có lời giải và cách báo cáo phù hợp với một nền tảng cho thuê.

*Tất cả số tiền, tên kênh, số khách hàng và mốc thời gian trong các ví dụ đều là giả định phục vụ học tập; không phải kết quả thực tế của công ty. Đơn vị triệu VND và quy tắc “khách hàng mới” được ghi rõ ở từng ví dụ.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **CAC theo kênh trên chi phí trực tiếp**, **CAC theo kênh có phân bổ chi phí chung**, **blended/fully-loaded CAC**, **paid CAC** và **incremental CAC**.
2. Viết một **CAC metric contract** nêu rõ đối tượng mới được thu hút, đơn vị tính, mốc bắt đầu, cửa sổ chuyển đổi, quy tắc attribution và các nhóm chi phí.
3. Phân biệt **khách hàng mới trả phí**, **tài khoản đăng ký**, **lead**, **người dùng kích hoạt** và **khách mua lại** để không đổi mẫu số giữa báo cáo.
4. Xây cầu nối từ **chi phí trực tiếp từng kênh** qua **shared acquisition costs** tới **tổng chi phí thu hút**, và từ khách hàng được attribution qua **unattributed** tới **tổng khách hàng mới**.
5. Tính CAC cho bốn kênh, CAC gộp có trọng số và fully-loaded CAC từ một dữ liệu giả định thống nhất.
6. Giải thích vì sao **trung bình số học các CAC theo kênh** thường không bằng CAC tổng.
7. Nhận diện **double counting, missing attribution, chi phí sai kỳ, chuyển đổi chưa trưởng thành và bias do người dùng giao thoa nhiều kênh**.
8. So sánh **last-touch, first-touch, multi-touch, self-reported attribution** và **incrementality**, biết kết quả attribution chỉ là phân bổ credit, không tự là causal effect.
9. Phân biệt việc **tăng ngân sách** với **mua được khách hàng tăng thêm ở CAC biên phù hợp**; biết vai trò của holdout/geo experiments.
10. Liên hệ CAC với **chất lượng khách hàng, gross margin, payback, LTV** mà không trộn lẫn đo lường với giả định.
11. Viết SQL, Python pandas và R để tính CAC và đối soát doanh thu chi phí trên dữ liệu tự chứa.
12. Ra khuyến nghị phân bổ ngân sách với nguồn dữ liệu, giới hạn suy luận và guardrails được công bố.

## 1. Bắt đầu từ câu hỏi kinh doanh, không bắt đầu từ phép chia

Câu hỏi **“Kênh nào có CAC thấp nhất?”** thường thiếu nhiều thông tin: thấp theo **định nghĩa khách hàng nào**, trong **bao nhiêu ngày**, với **chi phí gì**, theo **quy tắc phân bổ credit nào**, và kết quả có phản ánh những khách **sẽ không đến nếu thiếu quảng cáo** hay không?

Ba quyết định minh họa có yêu cầu khác nhau:

| Câu hỏi quyết định | Thước đo nên xem trước | Điều phải kiểm tra thêm |
| --- | --- | --- |
| **Nên tối ưu quảng cáo Search hay Paid Social?** | CAC theo kênh trên ngân sách trực tiếp, funnel và chất lượng cohort | Attribution overlap, hiệu ứng ngân sách biên, conversion lag, incrementality |
| **Công ty có đang thu hút khách hàng với chi phí bền vững?** | CAC toàn bộ chi phí thu hút / khách mới, payback và LTV | Payroll, sales acquisition, agency, brand, overhead, margin |
| **Tăng thêm 100 triệu đồng vào kênh X sẽ tạo bao nhiêu khách mới thực?** | **Incremental CAC** hoặc marginal CAC từ thiết kế đánh giá phù hợp | Holdout, geo test, saturation, đối chứng, spillover và power |

Các chỉ số có thể cùng xuất hiện trên dashboard, nhưng cần **tên đầy đủ** và **cách dùng cụ thể**.

### 1.1. CAC không phải CPL, CPA hoặc CPM

- **CPL (Cost per Lead):** Chi phí chia số lead hợp lệ theo định nghĩa.
- **CPA (Cost per Action/Acquisition):** Một loại hành động đã chọn; có thể là signup, cài ứng dụng hoặc first booking, **không nhất thiết là khách hàng trả phí mới**.
- **CAC (Customer Acquisition Cost):** Chi phí để thu hút **đơn vị khách hàng mới** theo hợp đồng chỉ số.
- **CPM/CPC:** Chi phí hiển thị/nhấp, không phải chi phí có khách trả phí mới.
- **CAC payback:** Thời gian cần để contribution/gross margin từ khách mới bù lại CAC, cần nhiều giả định ngoài phép chia CAC.

Ví dụ, 1.000 lượt đăng ký từ quảng cáo không phải 1.000 khách hàng mới trả phí nếu chỉ 100 tài khoản lần đầu mua gói có doanh thu hợp lệ. Nếu chi 100 triệu VND, **cost per signup =0,1 triệu**, nhưng **CAC theo khách trả phí =1 triệu**; dùng cùng tên “CAC” sẽ làm quyết định ngân sách sai.

## 2. Bốn khái niệm CAC phải được ghi tên khác nhau

### 2.1. CAC trực tiếp theo kênh (channel direct-spend CAC)

Với kênh \(c\):

\[
CAC^{direct}_c
=
\frac{DirectAcquisitionCost_c}
{NewCustomersAttributed_c}.
\]

Điều kiện:
- Chi phí trực tiếp có thể gắn cho kênh theo cùng policy.
- Mẫu số là **khách hàng mới đủ điều kiện** được attribution cho kênh, thường dedup ở cấp account.
- Attribution model được nêu: last non-direct, first touch, fractional...
- Cửa sổ cost/cohort/conversion đủ đồng bộ.
- Không cộng payroll/shared overhead vào tử số trừ khi đã gọi đây là **loaded channel CAC**.

Đây là một **efficiency ratio theo credit được phân bổ**, không tự là chi phí **tăng thêm** để tạo khách.

### 2.2. CAC theo kênh có phân bổ shared costs

\[
CAC^{loaded}_c
=
\frac{DirectCost_c+AllocatedSharedAcquisitionCost_c}
{AttributedNewCustomers_c}.
\]

Phần phân bổ cần có phương pháp nhất quán, chẳng hạn effort/time tracking, chiến dịch được hỗ trợ, hoặc cost center. **Không có một đáp án tự nhiên duy nhất** cho chi phí nhân sự/brand chung. Hai quy tắc allocation hợp lệ phục vụ các mục đích quản trị khác nhau có thể tạo CAC theo kênh khác nhau dù **tổng chi của công ty không đổi**.

### 2.3. Blended hoặc fully-loaded CAC toàn bộ chi phí thu hút

\[
CAC^{fully\ loaded}_{all}
=
\frac{
\sum_c DirectAcquisitionCost_c
+SharedAcquisitionCost
+OtherEligibleAcquisitionCost
}{
TotalNewEligibleCustomers
}.
\]

Mẫu số gồm **toàn bộ khách hàng mới** theo metric contract, kể cả những người không có kênh attribution hợp lệ nếu họ thật sự mới. Tử số gồm **mọi chi phí acquisition thuộc phạm vi**, không chỉ media. Đây thường là thước đo **unit economics tổ chức**, nhưng phải thống nhất việc có tính sales acquisition, brand, referral incentive, agency, nội dung và nhân sự.

**“Blended” và “fully-loaded” không phải hai từ đồng nghĩa tuyệt đối giữa mọi công ty**: có nơi blended là tổng media spend / khách hàng mới, còn fully-loaded bao gồm cả overhead. Vì vậy bài dùng tên rõ **fully-loaded total acquisition CAC**; khi nói “blended direct-spend CAC”, sẽ ghi đúng tử số của nó.

### 2.4. Incremental CAC

Nếu một can thiệp chi thêm \(\Delta Cost\) và thiết kế đối chứng có căn cứ ước lượng được **\(\Delta Customers_{incremental}\)**:

\[
CAC^{incremental}
=
\frac{\Delta Cost}
{\Delta Customers_{incremental}}.
\]

Nếu \(\Delta Customers_{incremental}=0\), phép chia không xác định; không được báo CAC=0. Nếu kết quả ước lượng âm hoặc có bất định lớn, cần báo rõ thay vì ép thành một CAC dương có vẻ chính xác.

Đây là một **estimand nhân quả** (dựa trên counterfactual) khác với **attributed CAC** từ dấu vết marketing. Một người click quảng cáo không chứng minh rằng **không có quảng cáo họ sẽ không đăng ký**.

## 3. Cohort khách hàng và mẫu số: “mới” phải được định nghĩa

Đối với ví dụ xuyên suốt, **customer** là một **billing account** lần đầu chuyển từ không trả phí sang **hợp đồng đầu tiên trả phí hợp lệ**, sau khi xác minh không phải test/bot/refund giả và chưa từng là paying account trước đó. Một account có 30 user seats vẫn là **một khách hàng**, không phải 30 customers.

### 3.1. Vì sao không dùng tổng signups?

Hành trình có thể là:

~~~text
Ad exposure / referral / content discovery
                 ↓
         Visit / signup
                 ↓
        Qualified account
                 ↓
        First valid paid plan
                 ↓
           Retention / LTV
~~~

Nếu doanh nghiệp cần CAC trên **first-paying account**, denominator phải xuất phát từ bảng **first valid paid conversion**, không từ số visit, lead hoặc install. Nếu câu hỏi là **cost per qualified signup**, hãy dùng tên đó thay vì gọi CAC trả phí.

### 3.2. Khách mới khác khách kích hoạt lại hoặc mua thêm

| Tình huống | Có vào denominator first-paying CAC không? | Giải thích |
| --- | --- | --- |
| Account lần đầu trả phí, source hợp lệ | **Có** | New paying acquisition |
| User cũ tạo seat mới trong billing account đang trả phí | **Không** | Expansion/seat adoption |
| Account churn rồi quay lại trả phí | **Không**, theo first-ever contract | Reactivation, phân tích riêng |
| Đăng ký miễn phí nhưng chưa trả phí | **Không** | Signup chưa thành new paying customer |
| Tài khoản khác tên nhưng cùng doanh nghiệp đã trả phí | **Tùy customer hierarchy**, thường không | Cần canonical entity mapping |
| Trial trả phí 0 VND | **Chưa**, nếu metric yêu cầu paid conversion có doanh thu thực | Tránh trial-only count |
| Dùng voucher 100% tạo invoice 0 | **Tùy contract**, không tự gọi paying | Phải phân loại incentive và genuine payment |
| Một người mua qua hai nền tảng/app IDs | **Chỉ một**, nếu cùng canonical paying entity | Dedup identity |
| Fake/test/fraud bị hoàn nguyên | **Không** | Không phải qualified acquisition |

Không thay đổi định nghĩa người mới giữa các kênh. Nếu Social đếm app installations còn Search đếm first-payment accounts, hai CAC không thể so.

### 3.3. Time zero, attribution window và maturity

Ví dụ chính chốt:
- **Registration cohort:** Các account đăng ký trong **01/09/2026–30/09/2026**, theo UTC.
- **Outcome:** First valid payment xảy ra trong **14 ngày từ signup**, khoảng nửa mở \([signup\_at,signup\_at+14d)\).
- **As-of dữ liệu:** **20/10/2026 00:00 UTC**, đủ 14 ngày kể từ signup cuối tháng cộng tối thiểu một khoảng grace theo giả định dữ liệu chốt.
- **Attribution:** Một **primary last eligible non-direct touch** trong 14 ngày trước signup, với deterministic tie-breaking và dedup để mỗi new paying account có đúng một primary channel hoặc là **unattributed**.
- **Cost:** Chi phí thu hút cho chương trình nhắm đến September registration cohort, đã được Finance xác minh và phân bổ cho cùng chương trình/kỳ. Giả định bài không có carryover cost từ các kỳ khác hoặc chi phí kỳ này phục vụ cohort khác.

Đây là một **acquisition program/cohort CAC**, không phải tổng spend của mọi chiến dịch trong tháng chia cho mọi conversion thanh toán trong tháng. Trong production, cost và conversions có độ trễ; nếu không có mapping campaign/cohort, **monthly spend / monthly first-paying** chỉ là phép đo period ratio có giới hạn, cần gắn nhãn và xem lag.

### 3.4. Lỗi do chưa đủ cửa sổ quan sát

Một account signup ngày 29/09 không trả phí đến 30/09 **chưa phải thất bại trong 14-day paid conversion**. Nếu dùng báo cáo chốt 30/09, có thể đang **right censoring** account mới, làm denominator conversions thấp giả và CAC tăng giả.

Nếu có grace 3 ngày cho payment ingestion, điều kiện trưởng thành ví dụ:

\[
signup\_at+14d+3d\le as\_of.
\]

Trong ví dụ, ngày chốt 20/10 đủ cho account signup cuối 30/09 với 17 ngày follow-up; dữ liệu giả định đã trưởng thành. Trong dữ liệu thật cần kiểm tra timestamp chính xác, timezone, late payment adjustments và refund policy.

## 4. Phân loại chi phí thu hút: direct, shared, excluded

Một **cost taxonomy** tốt phải đảm bảo mỗi khoản tiền có **một vị trí**, tránh vừa nằm trong agency invoice vừa nằm trong media platform spend.

### 4.1. Direct acquisition costs theo kênh

| Chi phí | Ví dụ | Điều kiện vào channel numerator |
| --- | --- | --- |
| **Paid Search media** | Spend Google/Bing search ads | Đúng campaign, net of invalid traffic refunds, kỳ/currency |
| **Paid Social media** | Spend trên social ads | Đúng acquisition objective/campaign |
| **Partner/referral acquisition** | Bounty cho đối tác khi có new paying account | Được tính một lần/account, không trùng sales commissions |
| **Owned content/SEO acquisition** | Hợp đồng content freelancers phục vụ thu hút cohort | Phân bổ thời gian tạo giá trị nếu tài sản nội dung dùng dài kỳ |
| **Channel-specific creative/production** | Creative thuê ngoài riêng Paid Social | Chỉ đưa vào nếu **không nằm trong spend/agency pool** và policy yêu cầu |
| **Channel-specific acquisition incentive** | Voucher có chi phí kinh tế hợp lệ | Phân loại theo Finance; tránh vừa trừ doanh thu vừa cộng chi phí không giải thích |

**Organic không nhất thiết có CAC=0.** Một kênh SEO có thể không mua media impressions nhưng vẫn có chi phí người viết, công cụ, biên tập, kỹ thuật và phân phối. Tuy nhiên nếu phần chi đã được tính trong payroll/shared pool, không cộng lần nữa vào direct SEO.

### 4.2. Shared acquisition costs

- Lương/chi phí nhân sự của đội **thu hút khách hàng** phục vụ nhiều kênh.
- Sales development và **commission cho new-logo acquisition** nếu doanh nghiệp định nghĩa fully-loaded gồm sales.
- Agency chiến lược/vận hành **không gắn riêng một kênh**, và **chưa nằm trong media invoices**.
- Licenses CRM, attribution, analytics hoặc martech được sử dụng cho acquisition.
- Brand-awareness campaign hỗ trợ nhiều kênh, nhưng **được phân loại rõ**.
- Research, landing-page infrastructure hoặc agency services dùng chung, khi thực sự thuộc acquisition.

Chỉ tính phần **thu hút khách mới** của các vai trò/công cụ kiêm phục vụ retention, customer success, support hoặc account expansion. Cần có allocation policy, time tracking hoặc financial allocation; không đưa **toàn bộ ngân sách công ty** vào numerator CAC.

### 4.3. Các khoản không tự coi là acquisition cost

- Chi phí sản phẩm lõi không liên quan chương trình thu hút.
- Support phục vụ khách **hiện hữu sau acquisition**, nếu metric chỉ tính acquisition.
- Chương trình **retention, upsell hoặc reactivation** nằm ngoài new-logo scope.
- Chi phí vận hành marketplace như pass-through payment amounts, tiền đặt cọc khách thuê hoặc GMV.
- Corporate overhead không liên quan acquisition, trừ khi policy Finance có cách phân bổ được công bố.
- Media/spend bị hoàn tiền hoặc giao dịch fraud nếu đã loại trên nguồn chi chuẩn.
- Chi phí sale phục vụ hợp đồng đã có, nếu đó là expansion chứ không phải new-logo closing.

Một khoản có thể là acquisition trong doanh nghiệp này và retention trong doanh nghiệp khác; **mục đích thực tế và metric contract** quyết định. Không dùng cùng nhãn fully-loaded để so hai công ty có phạm vi cost khác nhau.

## 5. Bộ số xuyên suốt: bốn kênh và 20 khách không được attribution

*Tất cả chi phí tính bằng **triệu VND** cho cùng chương trình thu hút cohort đăng ký tháng 09/2026. Một billing account là một new paying customer nếu hoàn tất first valid payment trong 14 ngày từ signup. Tại as-of 20/10/2026, số liệu đã đủ độ trễ và đã dedup. Một account được gán duy nhất một primary channel; khách không đủ chứng cứ gán vào `unattributed`.*

### 5.1. Kênh có chi phí trực tiếp

| Kênh chính | Chi phí trực tiếp (triệu VND) | New paying accounts được gán kênh | Direct channel CAC (triệu/account) |
| --- | ---: | ---: | ---: |
| **Search Ads** | **120** | **80** | **1,5000** |
| **Paid Social** | **90** | **30** | **3,0000** |
| **Partner Referral** | **60** | **20** | **3,0000** |
| **Owned Content / SEO** | **30** | **70** | **0,4286** |
| **Tổng có kênh attribution** | **300** | **200** | **1,5000** (ratio of sums) |
| **Unattributed** | *Không có direct-spend bucket gắn riêng* | **20** | **N/A**, không phải 0 |
| **Tổng khách hàng mới** | — | **220** | — |

**Lưu ý:** 20 account unattributed không đồng nghĩa chúng “miễn phí để có”. Chúng vẫn hưởng ảnh hưởng từ thương hiệu, word of mouth, nhân sự hoặc các nguồn tracking chưa biết. Không gán CAC=0 cho nhóm này khi chưa có bằng chứng chi phí bằng 0.

### 5.2. Shared acquisition costs của cùng chương trình

| Khoản chia sẻ | Chi phí (triệu VND) | Giả định rõ |
| --- | ---: | --- |
| **Đội marketing acquisition: lương và phụ phí** | **90** | Chỉ phần effort dành cho acquisition, chưa nằm direct channels |
| **Sales new-logo commissions** | **30** | Không trùng khoản referral bounty ở Partner |
| **Agency strategy/operations dùng chung** | **25** | Không bao gồm media spend ở các channel |
| **Martech/CRM/attribution tools dùng cho acquisition** | **15** | Đã phân bổ phần dùng cho acquisition |
| **Brand spend hỗ trợ toàn chương trình** | **20** | Không gắn riêng vào kênh direct |
| **Tổng shared** | **180** | Một dòng chi chỉ được tính một lần |

Tổng chi phí thu hút:

\[
DirectCost=120+90+60+30=\boxed{300}.
\]

\[
SharedCost=90+30+25+15+20=\boxed{180}.
\]

\[
FullyLoadedCost=300+180=\boxed{480\text{ triệu VND}}.
\]

Và tổng số tài khoản mới:

\[
NewCustomers=80+30+20+70+20=\boxed{220}.
\]

Từng con số đã có **nguồn và bộ phận chi phí giả định**. Trong dữ liệu thật cần finance invoice/cost center, campaign mapping và first-paid source-of-truth tương ứng.

## 6. Tính CAC theo từng kênh: lợi ích và giới hạn

### 6.1. Bốn channel direct CAC

\[
CAC^{direct}_{Search}
=\frac{120}{80}
=\boxed{1{,}5\text{ triệu/account}}.
\]

\[
CAC^{direct}_{Social}
=\frac{90}{30}
=\boxed{3\text{ triệu/account}}.
\]

\[
CAC^{direct}_{Partner}
=\frac{60}{20}
=\boxed{3\text{ triệu/account}}.
\]

\[
CAC^{direct}_{Content}
=\frac{30}{70}
\approx\boxed{0{,}4286\text{ triệu/account}}.
\]

Báo cáo này hỗ trợ tìm **các kênh cần kiểm tra hiệu quả chi trực tiếp**. Nhưng không chứng minh:
- Search tạo khách tăng thêm gấp đôi Social.
- SEO là miễn phí hoặc có ROI tốt nhất.
- Paid Social không nên được cấp thêm ngân sách.
- Các khách từ các kênh có **LTV hoặc margin bằng nhau**.
- Mỗi paid conversion mang cùng mức lợi nhuận cho nền tảng.

### 6.2. CAC theo kênh là tỷ lệ, không phải “giá thành một khách cố định”

Search tổng spend 120 với 80 new customers tạo trung bình 1,5. Tăng spend từ 120 lên 160 có thể không mang về \(40/1,5\) khách mới, vì:
- Từ khóa có nhu cầu cao đã được khai thác hết.
- CPC tăng khi ngân sách tăng.
- Thị trường bão hòa.
- Bản chất người tiếp cận tiếp theo khác nhóm trước.
- Những khách attribution cho Search có thể vẫn đến qua thương hiệu hoặc kênh khác.

Dùng **historical average direct CAC** để tính **marginal CAC** mà không kiểm chứng là một dạng ngoại suy thiếu căn cứ.

### 6.3. Khi denominator bằng 0

Một kênh có spend nhưng **0 new paying customers** trong kỳ chưa trưởng thành thì **CAC không xác định**, không gán 0. Nếu kỳ đã trưởng thành mà thực sự có 0 conversions, phép chia vẫn không xác định; nên báo **cost = X, customers =0**, theo dõi thêm funnel và giới hạn dữ liệu.

Một kênh có **0 direct spend** nhưng 20 attributed conversions cũng không tự tạo ra CAC=0 theo nghĩa chi phí toàn bộ bằng 0; có thể đó là nguồn referral không trả thưởng, brand effect hoặc tracking thiếu. Khi cần, dùng tên “zero recorded direct spend” và báo scope, không quảng cáo là **free acquisition**.


## 7. Vì sao trung bình CAC theo kênh không bằng CAC gộp?

Một lỗi phổ biến là lấy CAC của Search, Social, Partner và Content rồi tính **trung bình số học**:

\[
\overline{CAC}^{unweighted}_{channels}
=
\frac{1{,}5+3+3+0{,}428571}{4}
\approx\boxed{1{,}9821\text{ triệu/account}}.
\]

Con số này trả lời câu hỏi **“Bình quân bốn tỷ lệ CAC được báo, mỗi kênh trọng số bằng nhau là bao nhiêu?”**, chứ **không** phải CAC của toàn bộ 200 khách có attribution. Một kênh mang 20 khách và một kênh mang 80 khách được cân ngang nhau.

### 7.1. CAC gộp trên phần có attribution

Nếu **cùng cost scope direct**, bốn kênh được phân attribution **độc quyền** và dữ liệu đã dedup, CAC gộp chính xác là **tỷ lệ tổng**:

\[
CAC^{direct}_{attributed}
=
\frac{120+90+60+30}{80+30+20+70}
=
\frac{300}{200}
=\boxed{1{,}5\text{ triệu/account}}.
\]

Có thể viết dưới dạng **trung bình CAC theo số khách có attribution**:

\[
\frac{\sum_c N_c CAC^{direct}_c}{\sum_c N_c}
=
\frac{
80(1{,}5)+30(3)+20(3)+70(30/70)
}{200}
=\boxed{1{,}5}.
\]

Đây là trung bình **có trọng số theo denominator của từng channel**. Không gộp tỷ lệ bằng trung bình số học khi các mẫu số khác nhau.

### 7.2. Chỉ xét paid channels lại có mẫu số khác

Giả sử “paid acquisition channels” trong bài chỉ bao gồm Search Ads, Paid Social và Partner Referral — **không bao gồm Owned Content**. Khi đó:

\[
PaidDirectCost=120+90+60=270,
\]

\[
PaidAttributedCustomers=80+30+20=130.
\]

\[
CAC^{direct}_{paid,attributed}
=\frac{270}{130}
\approx\boxed{2{,}0769\text{ triệu/account}}.
\]

Đây là **paid-channel direct CAC** của phần được attribution, không phải fully-loaded CAC doanh nghiệp, và khác cách gọi “paid CAC” ở tổ chức chỉ coi paid media là Search+Social mà loại referral bounty.

**Cần đặt tên nhóm chi phí/kênh chính xác.** Thay một định nghĩa trong numerator có thể đổi kết quả dù không có khách hàng hay hiệu quả nào thay đổi.

### 7.3. Thêm 20 người chưa có attribution làm mẫu số thay đổi

Nếu lấy **chỉ direct spend 300** chia cho **tất cả 220 khách mới**, ta được:

\[
\frac{300}{220}
\approx\boxed{1{,}3636\text{ triệu/account}}.
\]

Đây có thể được gọi **blended direct-cost per all new paying accounts** nếu doanh nghiệp cố ý dùng metric đó. Nhưng nó:
- **Không** phải CAC gộp trên 200 customers có channel attribution (1,5).
- **Không** phải fully-loaded CAC vì thiếu 180 chi phí thu hút dùng chung.
- **Không** khẳng định 20 unattributed customers không tốn chi phí.
- Không trực tiếp so với direct channel CAC, vì mẫu số đã mở rộng.

Sự chênh lệch **1,5 → 1,3636** chỉ đến từ cách chọn denominator, không chứng minh marketing đã rẻ hơn.

## 8. Tính fully-loaded CAC trên tổng chi phí thu hút

Dựa trên cùng bộ số:

\[
CAC^{fully\ loaded}_{all}
=
\frac{DirectCost+SharedAcquisitionCost}
{TotalNewCustomers}.
\]

\[
=
\frac{300+180}{200+20}
=
\frac{480}{220}
\approx\boxed{2{,}1818\text{ triệu/account}}.
\]

Kết quả có thể được làm tròn thành **2,18 triệu VND mỗi tài khoản trả phí mới**, nhưng cần báo cả **480 triệu cost** và **220 new accounts**. Đây là **tỷ lệ tổng chi phí thu hút trên cùng cohort**, không phải mức phí trung bình có thể suy ra bằng việc chia đều hóa đơn cho từng khách.

### 8.1. Hai cầu nối phải khớp

**Cầu nối chi phí:**

~~~text
Direct Search Ads                    120
Direct Paid Social                    90
Direct Partner                        60
Direct Owned Content                  30
                                     ---
Tổng direct                         300
Shared marketing acquisition team    90
Shared sales new-logo commissions    30
Shared agency operations             25
Shared tools                          15
Shared brand                          20
                                     ---
Tổng shared                         180
TỔNG ACQUISITION COST               480
~~~

**Cầu nối khách hàng:**

~~~text
New paid accounts — Search Ads       80
New paid accounts — Paid Social      30
New paid accounts — Partner          20
New paid accounts — Content          70
                                    ---
Có primary attribution              200
Không có attribution hợp lệ          20
                                    ---
TỔNG NEW PAYING ACCOUNTS            220
~~~

Nếu dashboard chi phí nói **480** nhưng Finance expense pool sau filter nói **530**, phải tìm hiểu 50 chênh lệch là acquisition hợp lệ, retention expense, tax, khoản tính trùng hay lệch kỳ. Không thêm 50 vào shared chỉ để khớp tỷ lệ trước khi có nguồn.

Nếu CRM nói **240 first-paying accounts** trong khi acquisition cohort chỉ có 220, cần kiểm tra account paid ngoài cohort, window chưa cùng, refund/reversal, identity stitching và người trả phí đã từng mua trước.

### 8.2. Bảng đặt cạnh nhau theo đúng tên

| Metric | Tử số (triệu VND) | Mẫu số | CAC (triệu/account) |
| --- | ---: | ---: | ---: |
| **Search direct CAC** | 120 | 80 attributed | **1,5000** |
| **Social direct CAC** | 90 | 30 attributed | **3,0000** |
| **Partner direct CAC** | 60 | 20 attributed | **3,0000** |
| **Content direct CAC** | 30 | 70 attributed | **0,4286** |
| **Attributed channels direct CAC, ratio of sums** | 300 | 200 attributed | **1,5000** |
| **Paid-defined direct CAC (Search+Social+Partner)** | 270 | 130 attributed | **2,0769** |
| **Direct cost / all new paying** | 300 | 220 total | **1,3636** |
| **Fully-loaded total CAC** | 480 | 220 total | **2,1818** |

**Không chọn số nhỏ nhất trong bảng rồi gọi đó là “CAC thực của công ty”.** Các hàng khác mẫu số và cost scope.

### 8.3. Khi fully-loaded CAC tăng, phải xem numerator lẫn denominator

Tỷ lệ có thể tăng vì:
- Tổng chi media/nhân sự tăng.
- Có thêm **chi phí thu hút được đưa vào scope** sau lần rà soát Finance.
- New paying accounts giảm vì chuyển đổi thấp.
- Attribution window/cohort policy đổi, nhưng tổng customers được đếm thay đổi.
- Nguồn first-payment trễ hoặc thiếu.
- Chương trình mới phục vụ vòng đời dài hơn kỳ đo.

Không kết luận “quảng cáo kém hiệu quả” chỉ vì fully-loaded CAC tăng. Sự tăng do **thay đổi cost accounting policy** là vấn đề đo lường, không nhất thiết là vấn đề vận hành.

## 9. Có nên phân bổ shared costs về từng kênh?

Để có **loaded channel CAC**, doanh nghiệp có thể phân bổ phần shared acquisition cost 180 về các channel. Việc này cần **mục đích sử dụng rõ** và **quy tắc phân bổ có thể tái lập**.

Ví dụ minh họa **độc lập với việc đánh giá nhân quả**, giả sử 180 được phân bổ tỷ lệ thuận với **200 khách có attribution**:

\[
AllocatedSharedCost_c=180\times\frac{N_c}{200}.
\]

Khoản cộng thêm trên mỗi khách có attribution là:

\[
\frac{180}{200}=\boxed{0{,}9\text{ triệu/account}}.
\]

| Kênh | Direct | Allocated shared | Loaded cost | Attributed customers | Loaded channel CAC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Search | 120 | **72** | **192** | 80 | **2,4000** |
| Social | 90 | **27** | **117** | 30 | **3,9000** |
| Partner | 60 | **18** | **78** | 20 | **3,9000** |
| Content | 30 | **63** | **93** | 70 | **1,3286** |
| **Tổng** | **300** | **180** | **480** | **200** | **2,4000** |

### 9.1. Vì sao 2,4 khác 2,1818?

Tất cả 480 chi phí shared + direct đã được phân cho **bốn kênh có attribution**, nhưng chỉ chia cho **200 customers có attribution**:

\[
CAC^{loaded}_{attributed}
=\frac{480}{200}=\boxed{2{,}4}.
\]

Fully-loaded toàn doanh nghiệp chia 480 cho **220 customers thật**, gồm 20 người **unattributed**:

\[
CAC^{fully\ loaded}_{all}
=\frac{480}{220}\approx\boxed{2{,}1818}.
\]

Hai số khác **mẫu số**; không có doanh thu hay chi phí nào “biến mất”. Phân bổ shared toàn bộ cho kênh đã biết không chứng minh **unattributed 20 account có chi phí 0**. Đó chỉ là một **cost allocation exercise**.

### 9.2. Phân bổ theo số khách có tính hợp lý không?

Có thể hữu ích nếu muốn **phân bổ kế toán đơn giản**, nhưng **không tự chứng minh** các channel thực sự tiêu thụ nhân sự, công cụ và brand theo tỷ lệ chuyển đổi. Có những thay thế như:
- **Time allocation:** Giờ của marketing operations/sales team dành cho từng kênh.
- **Workload:** Số accounts/leads đủ điều kiện cần hỗ trợ, khi có bằng chứng effort.
- **Contract/creative budget:** Agency và creative phân theo chiến dịch được phục vụ.
- **Revenue/cost center policy:** Finance phân theo mục đích cost accounting.

Không có cách chia tự động nào là **“true causal cost per channel”**. Nếu đổi allocation key mà CAC channel đảo thứ hạng, quyết định phải xem độ nhạy, không chỉ một bảng.

### 9.3. Không phân bổ chung cho kênh nếu đang hỏi quyết định ngân sách biên

Nếu payroll đội acquisition đã cố định, tăng ngân sách Search thêm 20 triệu có thể **không làm payroll tăng ngay**. Khi hỏi **marginal budget decision**, phần shared fixed có thể không phải incremental cost của quyết định ngắn hạn.

Ngược lại, khi hỏi **unit economics toàn doanh nghiệp**, vẫn cần nhìn payroll/overhead có liên quan acquisition. Một quyết định tốt thường xem **cả hai góc** thay vì chọn loại cost giúp kênh trông đẹp.

## 10. Attribution là phân bổ công lao, không chứng minh tính tăng thêm

Người dùng có thể gặp thương hiệu qua video, đọc bài SEO, thấy Search Ads, rồi vào trực tiếp và thanh toán. Đếm họ cho kênh nào?

### 10.1. Những quy tắc thường gặp

| Mô hình | Cách phân credit | Hạn chế chính |
| --- | --- | --- |
| **First-touch** | Toàn credit cho tương tác được ghi đầu tiên | Có thể bỏ vai trò của kênh chốt chuyển đổi |
| **Last-touch** | Toàn credit cho tương tác cuối cùng | Có thể ưu ái brand search, remarketing hoặc direct |
| **Last non-direct** | Credit cho touch gần nhất nhưng không tính direct navigation | Cần quy tắc khi không có eligible touch |
| **Multi-touch fractional** | Chia 1 đơn vị credit qua nhiều kênh | Trọng số thường là giả định attribution |
| **Data-driven attribution** | Hệ thống ước lượng credit từ đường đi quan sát | Không tự giải quyết confounding, missing touches hoặc causal incrementality |
| **Self-reported source** | Khách khai “biết đến từ đâu” | Recall bias, chọn một nguồn dù gặp nhiều |
| **Experiment-based incrementality** | Chênh outcome so với một counterfactual phù hợp | Phải thiết kế, đủ power, đo spillover và compliance |

### 10.2. Vấn đề double counting

Giả sử account **x17**:
1. Click Paid Social.
2. Ngày sau tìm thương hiệu bằng Search Ads.
3. Đọc bài Content.
4. Trả phí lần đầu.

Nếu mỗi kênh dùng `COUNT(DISTINCT account_id)` trên tập **mọi touch trước chuyển đổi**, x17 có thể bị đếm **ba lần** trong tổng channel customers. Tổng denominators của các kênh sẽ **vượt số account mới thực**, làm mỗi channel CAC trông thấp hơn và khiến việc tổng hợp sai.

Với **single-primary attribution**, chỉ một kênh nhận **1 full customer**, hoặc account thuộc nhóm `unattributed` nếu không có touch đủ điều kiện. Với **fractional multi-touch**, các credit weights của **một account** phải **cộng bằng 1** (hoặc một quy tắc missing được công bố); tổng fractional customers trên các kênh phải đối chiếu với số account có attribution, không được xem mỗi credit là một customer độc lập.

### 10.3. Organic/brand và paid search giao thoa

Một người đã biết công ty từ bạn bè rồi search tên thương hiệu, click paid branded keyword và trả phí. Last-click Search sẽ nhận công lao, nhưng **không chứng minh quảng cáo branded đã tạo ra thêm một khách hàng** so với việc họ click organic result.

Ngược lại, một video Social có thể làm người dùng tìm thương hiệu sau đó một tuần; nếu last-touch luôn gán Search, Social trông CAC cao giả so với ảnh hưởng thực. Các channel reports đều **phụ thuộc mô hình credit**, không phải causal facts độc lập.

### 10.4. Unattributed không bằng organic

20 khách mới không có eligible touch record có thể do:
- User chủ động truy cập trực tiếp sau giới thiệu.
- Offline word of mouth hoặc đối tác không tracking.
- Cross-device/cross-app identity không nối được.
- Người dùng hạn chế consent hoặc tracking cookies.
- Campaign tagging thiếu `utm_source`.
- Touch hết attribution lookback window.
- Data ingestion/ETL lỗi.

Một số người có thể đến từ organic, nhưng **không nên tự gán toàn bộ 20 thành “organic free”**. Cần nhóm `unknown/unattributed`, nguồn first-party hợp pháp, QA và hạn chế suy luận.

### 10.5. Sự khác nhau giữa attributed CAC và incremental CAC

Một kênh có **attributed CAC thấp** có thể đang bắt phần lớn **khách vốn sẽ chuyển đổi**. Một kênh có attributed CAC cao có thể giúp **tạo nhu cầu mới** mà conversion sau cùng được gán cho kênh khác. Vì vậy:
- Dùng attribution để **chẩn đoán hành trình và vận hành**.
- Dùng **đối chứng hoặc thiết kế causal** để hỏi spend tạo thêm bao nhiêu khách.
- Dùng **fully-loaded CAC** để kiểm tra năng lực chi trả ở cấp tổ chức.
- Không trao một nhiệm vụ cho cả ba chỉ số.

## 11. Đo incremental CAC qua thử nghiệm có đối chứng

*Ví dụ sau là bộ giả định **độc lập** với 480 triệu/220 accounts. Không cộng số liệu vào dataset chính.*

Một chiến dịch quảng cáo được thử trên các đối tượng/địa bàn đủ điều kiện theo thiết kế ngẫu nhiên, với hai nhóm được cân bằng:
- **Treatment:** 1.000 đơn vị hợp lệ được bật quảng cáo, có **120** first-paying conversions trong cùng horizon.
- **Control:** 1.000 đơn vị hợp lệ không được bật quảng cáo, có **100** first-paying conversions trong cùng horizon.
- Chi phí quảng cáo tăng thêm để chạy treatment **40 triệu VND**, giả sử không có spillover và không phát sinh cost khác trong scope incremental của ví dụ.

Chênh tỷ lệ chuyển đổi:

\[
\widehat p_T-\widehat p_C
=\frac{120}{1.000}-\frac{100}{1.000}
=0{,}12-0{,}10
=\boxed{0{,}02=2\text{ điểm phần trăm}}.
\]

Số conversions tăng thêm ước lượng trong 1.000 đơn vị treatment:

\[
\widehat{\Delta Customers}
=(0{,}12-0{,}10)\times1.000
=\boxed{20}.
\]

Incremental CAC ước lượng:

\[
\widehat{CAC}_{incremental}
=\frac{40}{20}
=\boxed{2\text{ triệu VND/customer tăng thêm}}.
\]

Nếu chia 40 cho **toàn bộ 120 conversions ở treatment**, được **0,3333 triệu/conversion quan sát**, không phải incremental CAC. Hai tỷ lệ phản ánh hai denominator khác nhau.

### 11.1. Điều kiện để ví dụ có ý nghĩa nhân quả

Thí nghiệm cần:
- Randomization và eligibility chốt **trước treatment**.
- Cùng outcome first-paying, cùng maturity/horizon và identity.
- Không có traffic contamination từ control sang treatment hoặc spillover đáng kể.
- Không có marketing khác **khác biệt có hệ thống** giữa hai nhóm.
- Chi phí incremental 40 thực sự là chi phí thêm trong phạm vi quyết định.
- Đủ sample size/power; phân tích uncertainty của **chênh số customers** và **ratio CAC**.

**2 điểm phần trăm từ mẫu 1.000 mỗi nhóm có thể có bất định đáng kể.** Ví dụ chỉ minh họa công thức, không khẳng định lift “có ý nghĩa thống kê”. Nếu chênh lệch ước lượng không khác đáng tin cậy khỏi 0, ratio \(\Delta Cost/\Delta Customers\) có thể không ổn định, không nên chỉ công bố điểm 2 triệu.

### 11.2. Geo tests và marketplace interference

Trong một nền tảng cho thuê, người dùng ở nhóm treatment có thể tạo thêm yêu cầu đối với cùng nguồn cung, ảnh hưởng trải nghiệm của đối tượng control. Quảng cáo ở một địa bàn cũng có thể xuất hiện với khách ở địa bàn bên cạnh; word of mouth và remarketing có thể lan qua ranh nhóm.

Khi đó cân nhắc **geo holdout/cluster randomization, phân tầng theo baseline, theo dõi nguồn cung và đối tác**, cùng thiết kế bảo vệ tính độc lập của phép so. Không bảo đảm randomizing từng user sẽ loại được mọi interference trong marketplace.

### 11.3. Incremental CAC cũng khác marginal CAC từ tối ưu liên tục

**Marginal CAC** thường là chi phí thay đổi khi tăng/giảm ngân sách thêm một lượng nhỏ, tùy điểm hoạt động và ràng buộc thực tế. Một thử nghiệm tăng spend 40 triệu cho iCAC 2 triệu là **ước lượng trung bình trên khoảng tăng spend đó**, không nhất thiết là đạo hàm chi phí tại mọi mức ngân sách.

Nếu có saturation, **iCAC thay đổi theo mức spend**, đối tượng, thời gian và creative. Nên kiểm chứng khi định tăng ngân sách lớn thay vì nhân tỷ lệ lịch sử với số tiền mới.

## 12. Căn chỉnh kỳ chi phí, cohort và thời gian chuyển đổi

Sai lệch thời gian là nguyên nhân lớn khiến CAC theo kênh và CAC total không so được.

### 12.1. Monthly period ratio và acquisition-cohort CAC

**Monthly period ratio:**

\[
CAC_{period}
=
\frac{\text{Acquisition spend ghi nhận trong tháng}}
{\text{First paying accounts ghi nhận trong tháng}}.
\]

Chỉ số có thể hữu ích cho **monitoring** nếu chu kỳ conversion ổn định, nhưng người thanh toán tháng này có thể chịu chi phí marketing từ tháng trước; còn spend tháng này có thể tạo paid conversions tháng sau.

**Acquisition-cohort CAC:**

\[
CAC_{cohort}
=
\frac{\text{Chi phí gắn cho acquisition cohort}}
{\text{New paying accounts từ cohort trong outcome window}}.
\]

Cohort metric đòi hỏi mapping cost/campaign với nhóm đăng ký hoặc tiếp xúc đầu kỳ; không phải luôn có thể suy ra chính xác. Hai cách **không tương đương** nếu lag dài và biến động theo chiến dịch.

### 12.2. Một ví dụ sai lệch do chuyển đổi chậm

Một chiến dịch chi 60 triệu vào tháng 9. Đến 30/09 chỉ có 10 khách trả phí đầu tiên; đến 20/10 có thêm 20 người từ **cùng chiến dịch September** trả phí trong cửa sổ đã định nghĩa:
- **Period close 30/09:** 60/10 = **6 triệu/account**, nhưng outcome còn chưa trưởng thành.
- **Matured campaign cohort:** 60/(10+20) = **2 triệu/account** nếu toàn bộ 30 conversions hợp lệ và không có chi phí bổ sung.
- **Không được** dùng 2 triệu cho một ngày chốt trước 20/10 và giả vờ đã biết trước.

Nếu chiến dịch kéo dài qua nhiều tháng, cần phân bổ chi phí theo user exposure/ad touch hoặc campaign cohorts với policy có thể audit, không tự chuyển cost tới tháng tạo tỷ lệ đẹp nhất.

### 12.3. Late events, refunds và paid conversion reversals

Một account thanh toán trong cửa sổ 14 ngày nhưng giao dịch bị reversed/fraud ở ngày 17; metric contract phải nói:
- Có cần **first successful payment net of reversal** tới as-of nào?
- Có loại full refunds trong \(X\) ngày không?
- Có tách chargebacks theo ngày phát sinh hay restate cohort gốc?
- Nếu finality của payment quá trễ, có báo preliminary và finalized CAC không?

Không thay customer denominator sau kỳ chốt mà không lưu **as-of/version**, vì báo cáo giữa các tháng có thể bị “đổi lịch sử” mà người đọc không biết.

### 12.4. Khi nào không nên cắt theo 14 ngày?

Nếu chu kỳ sales B2B có thể kéo dài **60–180 ngày**, 14-day first paid có thể đánh rớt phần lớn khách hợp lệ. Khi đó:
- Đo **cost per qualified lead/opportunity** ở những giai đoạn sớm với tên rõ.
- Xây opportunity/signup cohorts và conversion horizons phù hợp.
- Báo performance đến khi mature hoặc dùng survival/time-to-conversion có xử lý censoring.
- Dùng CRM stage history, không chỉ last-payment timestamp.
- Thực hiện **sensitivity theo cửa sổ** 30/60/90 ngày để thấy kết luận đổi thế nào.
- Không so paid channels có chu kỳ bán dài với self-serve channels có chu kỳ ngắn bằng một kỳ 14 ngày mà không cảnh báo.

Tóm lại: **Cùng nhãn CAC nhưng không cùng cửa sổ chuyển đổi là không so sánh hợp lệ.**


## 13. Phân tích funnel để hiểu nguyên nhân CAC cao hoặc thấp

Channel CAC là kết quả cuối của cả một hành trình. Khi CAC cao, không biết nguyên nhân chỉ từ tỷ số: có thể **CPC cao**, lưu lượng ít phù hợp, signup form lỗi, activation khó hoặc paid conversion chưa trưởng thành.

Một cây chỉ số đơn giản:

\[
CAC^{direct}_c
=
\frac{Cost_c}{Visits_c}
\times
\frac{Visits_c}{Leads_c}
\times
\frac{Leads_c}{NewPaying_c},
\]

với điều kiện `Visits`, `Leads` và `NewPaying` là các số đếm **cùng quần thể/funnel**, mẫu số dương và không đổi grain ngầm giữa các bước. Tích rút gọn thành `Cost/NewPaying`, nhưng giúp chẩn đoán **điểm nào làm chi phí mỗi khách tăng**.

Một cách viết theo conversion rates:

\[
CAC_c
=
\frac{\text{cost per qualified visit}}
{\text{qualified-visit-to-new-paying conversion rate}}.
\]

Nếu click/visit không nối được vào account, hai phép biến đổi chỉ là mô tả sơ bộ, **không tự đảm bảo attribution identity-level đúng**.

### 13.1. Một bộ funnel minh họa phù hợp mẫu số 200 có attribution

*Các lượng ở bảng dưới được giả định là **unique eligible acquisition journeys** quy về primary channel của cohort; không phải raw ad impressions hay những lượt click có thể đếm trùng qua kênh.*

| Channel | Journeys đủ điều kiện | Qualified leads | New paying accounts | Lead-to-paid rate |
| --- | ---: | ---: | ---: | ---: |
| Search Ads | 800 | 200 | 80 | **40%** |
| Paid Social | 1.200 | 150 | 30 | **20%** |
| Partner | 200 | 50 | 20 | **40%** |
| Content | 1.400 | 175 | 70 | **40%** |

Cùng Spend/Customers ở phần 5:
- Search có direct CAC 1,5.
- Social có direct CAC 3 vì cùng một khoản spend phục vụ **ít new-paying accounts hơn** trong dữ liệu giả định.
- Có thể tìm hiểu Social ở **quality of traffic**, landing page, creative match, lead qualification hoặc activation.
- Nhưng không kết luận Social cần cắt ngân sách trước khi xét **customer value, conversion lag, acquisition intent và incrementality**.

### 13.2. Cost per lead và conversion rate phải cùng denominator

Với Search:

\[
CPL_{Search}=\frac{120}{200}
=\boxed{0{,}6\text{ triệu/qualified lead}}.
\]

\[
LeadToPaid_{Search}=\frac{80}{200}=\boxed{40\%}.
\]

\[
CAC_{Search}=\frac{0{,}6}{0{,}4}=\boxed{1{,}5}.
\]

Với Social:

\[
CPL_{Social}=\frac{90}{150}=\boxed{0{,}6}.
\]

\[
LeadToPaid_{Social}=\frac{30}{150}
=\boxed{20\%}.
\]

\[
CAC_{Social}=\frac{0{,}6}{0{,}2}=\boxed{3}.
\]

Ở bộ số này, **CPL bằng nhau** nhưng **lead-to-paying conversion khác nhau**. Nếu chỉ tối ưu CPL, nhóm có thể bỏ sót khác biệt chất lượng hoặc hành trình paid conversion.

### 13.3. Quan sát funnel không phải chứng minh nguyên nhân

Paid Social có lead-to-paid thấp hơn chưa nói vì:
- Lead có nhu cầu kém hơn.
- Sales follow-up chậm hơn.
- Người Social ở giai đoạn khám phá sớm hơn.
- Thiếu paid events do identity mismatch.
- Channel attribution đang ưu ái last-touch Search.
- Nhóm Social nhận incentive/plan khác, hoặc chu kỳ sales dài hơn.

Cần đối chiếu khách có **cùng eligibility/horizon**, tracking parity và các biến trước hành vi; nếu cần khẳng định can thiệp làm cải thiện conversion, dùng thiết kế thử nghiệm phù hợp.

## 14. CAC phải được đọc cùng giá trị khách hàng và khả năng hoàn vốn

Một channel có direct CAC thấp có thể thu hút những người chỉ thử mua gói một tháng rồi hủy; một channel CAC cao có thể thu hút doanh nghiệp duy trì nhiều năm. Quyết định ngân sách cần xem **giá trị ròng sau chi phí phục vụ**, không chỉ số tài khoản mới.

### 14.1. CAC payback đơn giản

Giả sử bộ số **480 triệu cost / 220 accounts** có **contribution margin bình quân kỳ vọng 0,4 triệu VND/account/tháng**, ổn định, không churn và không tăng/giảm contribution trong kỳ. Khi đó:

\[
CAC^{fully\ loaded}=\frac{480}{220}
\approx2{,}1818\text{ triệu/account}.
\]

\[
SimplePaybackMonths
=
\frac{2{,}1818}{0{,}4}
\approx\boxed{5{,}45\text{ tháng}}.
\]

**5,45 tháng chỉ là phép chia minh họa có giả định mạnh**, không phải kỳ hoàn vốn đã được quan sát:
- Contribution có thể thay đổi theo tháng.
- Churn khiến nhiều account ngừng tạo margin trước khi hoàn vốn.
- Giá trị có thể đến không đều theo mùa hoặc hợp đồng.
- Một số account mới phải được onboarding/custody costing, điều chỉnh vào contribution hoặc CAC theo policy nhất quán.
- Các chiết khấu/acquisition incentives có thể làm margin thấp hơn và cần được ghi rõ để tránh double count.

Một cách tính thực tế hơn là **cumulative contribution cohort**: theo dõi tổng contribution margin ròng từ account mới theo tháng tuổi, tìm tháng đầu tích lũy bù được chi phí acquisition được phân bổ.

### 14.2. LTV/CAC phải có cùng phạm vi và mô hình tiền tệ

Giả sử người dùng báo “LTV = 10 triệu, CAC Search =1,5 triệu, nên LTV/CAC =6,67”. Hãy kiểm tra:
- **LTV** là revenue, gross profit hay contribution margin? Có tính refunds/taxes/service costs không?
- LTV dự báo theo **bao nhiêu tháng**, có discount và churn hay không?
- LTV dùng khách first-paying từ cùng thời kỳ/segment với CAC?
- CAC chỉ là direct media hay fully-loaded?
- Kênh có chi phí sales/onboarding cố định chưa đưa vào?
- LTV dự báo có bị **survivorship bias** khi chỉ lấy khách còn hoạt động?

Một tỷ lệ LTV/CAC có vẻ cao không đủ khi không biết cách ước lượng hai thành phần.

### 14.3. Marketplace khác subscription

Trong marketplace cho thuê, một khách có thể có **giá trị giao dịch lớn nhưng đóng góp lợi nhuận nhỏ**, vì GMV phần lớn thuộc chủ tài sản. Nếu dùng GMV làm LTV rồi chia CAC, tỷ lệ có thể phóng đại unit economics. Nên dùng **net take-rate revenue, contribution margin, refunds, fraud/chargebacks, servicing costs** và frequency dựa trên kỳ vọng nhu cầu.

Nếu doanh nghiệp vừa có **B2B subscription accounts** vừa có **người thuê giao dịch lẻ**, nên có **hai metric contracts** cho đơn vị khách và value; không cộng 1 B2B account với 1 renter thành hai “customers” đồng nhất khi tính fully-loaded CAC nếu cost và economics rất khác.

## 15. Khi so CAC giữa phân khúc, kênh và thời gian

### 15.1. Mix shift có thể tạo ảo giác hiệu suất

Giả sử Social chủ yếu chạy quảng cáo cho người **chưa biết thương hiệu**, còn Search thu hút người **đã có nhu cầu cấp bách**, thì Social có thể có attributed CAC cao hơn. Nếu team đổi mix để Search chiếm tỷ trọng lớn hơn, blended direct CAC có thể giảm, nhưng **nhu cầu mới trong thị trường** chưa chắc tăng.

Muốn so:
- Cùng loại first-paying account, subscription tier hoặc service scope.
- Cùng geography, seasonality, cohort maturity và attribution.
- Cùng cost scope (media-only, direct, loaded).
- Cùng privacy/tracking conditions.
- Cùng discount/acquisition incentive policy.
- Cùng time window và sales-cycle distribution.
- Cùng nguồn paid conversion canonical.

### 15.2. Simpson's paradox trong channel CAC

Tỷ lệ gộp có thể đổi vì tỷ trọng những nhóm có CAC khác nhau đổi, **dù CAC trong từng nhóm không cải thiện**. Ví dụ một channel có khách self-serve rẻ và khách enterprise đắt; tháng sau có nhiều self-serve hơn, CAC chung giảm. Không được quy toàn bộ việc giảm CAC cho hiệu quả marketing mà bỏ qua **customer mix**.

Có thể phân tích CAC:
- Theo **pre-acquisition plan intent**/segment nếu có.
- Theo country/region, nguồn traffic, thiết bị và campaign type.
- Theo sales-assisted vs product-led acquisition.
- Theo cohort tháng/tuần, đủ outcome window.
- Theo new paying account size và expected contribution.

Nếu phân nhóm bằng biến **sau conversion** bị ảnh hưởng bởi kênh hoặc treatment, cần nói rõ mục tiêu mô tả; không diễn giải như một phép so nhân quả sạch.

### 15.3. Attribution model change là một loại metric change

Đổi từ last non-direct sang data-driven attribution có thể chuyển nhiều conversions từ Search sang Social hoặc Content, làm channel CAC thay đổi ngay khi **không có chi phí hay khách hàng mới nào đổi**. Khi theo dõi trend:
- Lưu `attribution_model_version`.
- Nếu khả thi, **restate** lịch sử cùng model cho so sánh công bằng.
- Không nói “kênh được tối ưu tốt hơn” nếu nguồn cải thiện chỉ là đổi cách phân credit.
- Giữ một **fully-loaded total CAC** ổn định về denominator khách thật để đối chiếu.

### 15.4. Khác biệt về tính linh hoạt ngân sách

Chi phí nhân sự acquisition cố định trong quý có thể không giảm nếu cắt media tuần này. Ngược lại, sau nhiều quý quy mô thu hút thay đổi có thể buộc tăng/giảm headcount và tooling. Nên tách:
- **Short-run variable spend**: Media và bounties có thể điều chỉnh.
- **Semi-fixed acquisition costs**: Agency retainers, tools, bộ phận sales.
- **Long-run fully-loaded economics**: Tất cả acquisition costs sẽ biến đổi theo quy mô dài hạn.

Với **quyết định ngân sách ngắn hạn**, xem hiệu quả tăng thêm của **biến phí**. Với **bền vững dài hạn**, xem fully-loaded CAC và payback. Không dùng ratio ở một scope để biện hộ cho quyết định thuộc scope khác.

### 15.5. So với mục tiêu cần xem uncertainty và độ lớn mẫu

Nếu Partner có 20 attributed customers, một đợt mất vài khách hoặc data correction làm CAC thay đổi mạnh. Khi so các kênh có quy mô không đồng đều:
- Hiển thị **spend và new customer count**, không chỉ phần trăm/ratio.
- Kiểm tra data lag và độ ổn định nhiều kỳ.
- Với suy luận về hiệu quả mới, xem các thử nghiệm và interval của incremental lift.
- Không ngộ nhận **CI hẹp của conversion rate** đồng nghĩa attribution và cost allocation đúng.
- Nếu dùng CAC từ nhiều accounts có correlated behavior, cân nhắc cluster/geo dependence khi đưa ra suy luận ngoài mẫu.

**Kết luận của ba phần này:** Direct CAC giúp đặt giả thuyết nơi cần tối ưu funnel; fully-loaded CAC giúp kiểm tra unit economics; contribution và incremental lift giúp quyết định mở rộng ngân sách. Không có một phép chia đơn lẻ thay được tất cả.


## 16. SQL PostgreSQL: tính direct CAC, fully-loaded CAC và đối soát

Để thực hành, ta dùng bảng tổng hợp **đã được QA và dedup** từ các nguồn marketing, CRM, Finance. SQL sau **tự chứa** số liệu trong `VALUES`; không cần truy cập cơ sở dữ liệu bên ngoài. Đơn vị chi phí vẫn là **triệu VND**, denominator là **new first-paying accounts** trong cohort 14 ngày đã trưởng thành.

### 16.1. Bảng chi phí/khách hàng và tổng CAC

~~~sql
-- PostgreSQL: dữ liệu giả định, cohort đã trưởng thành.
WITH
channels(channel, direct_cost, new_accounts) AS (
    VALUES
      ('Search Ads',       120::numeric, 80::numeric),
      ('Paid Social',       90::numeric, 30::numeric),
      ('Partner Referral',  60::numeric, 20::numeric),
      ('Owned Content',     30::numeric, 70::numeric),
      ('Unattributed',       0::numeric, 20::numeric)
),
shared_costs(cost_bucket, acquisition_cost) AS (
    VALUES
      ('Acquisition payroll',      90::numeric),
      ('New-logo sales commission',30::numeric),
      ('Shared agency operations', 25::numeric),
      ('Acquisition tools',        15::numeric),
      ('Shared brand',             20::numeric)
),
summary AS (
    SELECT
      SUM(direct_cost) AS total_direct_cost,
      SUM(new_accounts) AS total_new_accounts,
      SUM(new_accounts) FILTER (
        WHERE channel <> 'Unattributed'
      ) AS attributed_new_accounts,
      SUM(direct_cost) FILTER (
        WHERE channel IN (
          'Search Ads', 'Paid Social', 'Partner Referral'
        )
      ) AS paid_direct_cost,
      SUM(new_accounts) FILTER (
        WHERE channel IN (
          'Search Ads', 'Paid Social', 'Partner Referral'
        )
      ) AS paid_attributed_accounts
    FROM channels
),
shared AS (
    SELECT SUM(acquisition_cost) AS total_shared_cost
    FROM shared_costs
),
report AS (
    SELECT
      c.channel,
      c.direct_cost,
      c.new_accounts,
      CASE
        WHEN c.channel = 'Unattributed'
          THEN NULL::numeric
        ELSE ROUND(
          c.direct_cost / NULLIF(c.new_accounts, 0), 4
        )
      END AS direct_channel_cac,
      NULL::numeric AS attributed_direct_cac,
      NULL::numeric AS fully_loaded_total_cac,
      NULL::numeric AS fully_loaded_cost
    FROM channels c

    UNION ALL

    SELECT
      'TOTAL'::text AS channel,
      s.total_direct_cost,
      s.total_new_accounts,
      NULL::numeric AS direct_channel_cac,
      ROUND(
        s.total_direct_cost
        / NULLIF(s.attributed_new_accounts, 0), 4
      ) AS attributed_direct_cac,
      ROUND(
        (s.total_direct_cost + h.total_shared_cost)
        / NULLIF(s.total_new_accounts, 0), 4
      ) AS fully_loaded_total_cac,
      s.total_direct_cost + h.total_shared_cost
        AS fully_loaded_cost
    FROM summary s
    CROSS JOIN shared h
)
SELECT *
FROM report
ORDER BY CASE WHEN channel = 'TOTAL' THEN 1 ELSE 0 END,
         channel;
~~~

Kết quả mong đợi ở dòng **TOTAL**:
- `direct_cost =300`.
- `new_accounts =220`.
- `attributed_direct_cac =1.5000` vì tổng khách có attribution là 200.
- `fully_loaded_total_cac =2.1818`.
- `fully_loaded_cost =480`.

Các dòng kênh riêng có direct CAC Search 1,5000; Social 3,0000; Partner 3,0000; Content 0,4286. **Unattributed có direct_channel_cac = NULL**, không phải 0.

### 16.2. Khi dữ liệu thật có nhiều touch: chỉ lấy một kênh chính

Một mẫu xây customer denominator từ dữ liệu thật **cần hai nhiệm vụ tách biệt**:
1. Xác định **first valid paying event** trên toàn bộ lịch sử account.
2. Sau đó tìm **primary eligible marketing touch** theo model và attribution lookback đã chốt.

Khung SQL dưới dùng **tên bảng minh họa**, không tự chạy khi chưa thay bằng nguồn phù hợp. Một số cột/vấn đề production cần được thay bằng canonical account hierarchy và payment finality policy.

~~~sql
-- Template PostgreSQL, không phải bảng thật.
WITH
first_paying AS (
    SELECT
      p.canonical_account_id AS account_id,
      MIN(p.paid_at) AS first_paid_at
    FROM canonical_paid_events p
    WHERE p.is_valid_paid = TRUE
      AND p.is_test = FALSE
      AND p.is_reversed = FALSE
    GROUP BY p.canonical_account_id
),
signup_cohort AS (
    SELECT
      s.canonical_account_id AS account_id,
      MIN(s.signup_at) AS signup_at
    FROM canonical_signups s
    WHERE s.signup_at >= TIMESTAMPTZ '2026-09-01 00:00:00+00'
      AND s.signup_at <  TIMESTAMPTZ '2026-10-01 00:00:00+00'
      AND s.is_test = FALSE
    GROUP BY s.canonical_account_id
),
new_paying AS (
    SELECT
      s.account_id, s.signup_at, f.first_paid_at
    FROM signup_cohort s
    JOIN first_paying f ON f.account_id = s.account_id
    WHERE f.first_paid_at >= s.signup_at
      AND f.first_paid_at < s.signup_at + INTERVAL '14 days'
      -- As-of đã cho phép full window + ingestion grace.
),
primary_channel AS (
    SELECT
      p.account_id, p.first_paid_at,
      COALESCE(a.channel, 'Unattributed') AS channel
    FROM new_paying p
    LEFT JOIN LATERAL (
      SELECT t.channel
      FROM canonical_marketing_touches t
      WHERE t.canonical_account_id = p.account_id
        AND t.is_eligible_touch = TRUE
        AND t.is_direct_navigation = FALSE
        AND t.occurred_at >= p.signup_at - INTERVAL '14 days'
        AND t.occurred_at < p.signup_at
      ORDER BY t.occurred_at DESC, t.touch_id DESC
      LIMIT 1
    ) a ON TRUE
)
SELECT
  channel,
  COUNT(*) AS first_paying_accounts
FROM primary_channel
GROUP BY channel
ORDER BY channel;
~~~

**Ranh giới quan trọng:**
- CTE `first_paying` phải dựa trên **full relevant history**; lọc chỉ vào tháng September trước khi tìm MIN có thể coi returning account thành first-ever.
- `signup_cohort` cần một đăng ký đầu tiên thật sự, không thể chỉ MIN trong September nếu khách đã đăng ký từ tháng trước. Với một quy định “new signup in September”, cần nguồn **first-ever signup** hoặc kiểm tra lịch sử trước window. SQL khung ở trên giả định nguồn `canonical_signups` và việc lọc đó đã được xác minh; không thay thế bước kiểm tra này.
- `t.touch_id` phải là khóa deterministic tie-breaker hợp lệ, và model chỉ gán credit cho touch **trước signup**. Nếu attribution cho touch sau signup tới first payment, cần **định nghĩa model khác**.
- Tập khách đầu ra mỗi account **một dòng**, vì `LATERAL ... LIMIT 1` và `first_paying` theo account.
- Không filter `channel IS NOT NULL` ở cuối nếu mục tiêu cần đối soát tổng. Unknown vẫn là khách trả phí mới.
- Một account có nhiều touch ở Search/Social không bị đếm hai lần.
- Chỉ gắn chi phí campaign với cohort nếu source hỗ trợ mapping; query customer attribution không tự tạo ra cost matching.

### 16.3. Vì sao không trực tiếp JOIN mọi touch rồi COUNT DISTINCT?

Một phép JOIN account với tất cả `marketing_touches`, sau đó nhóm theo channel và `COUNT(DISTINCT account_id)`, tuy đã dedup **bên trong mỗi channel**, vẫn có thể đếm **cùng account nhiều lần ở nhiều channel**. Tổng các channel unique accounts sẽ lớn hơn số new-paying accounts, trong khi channel CAC trông thấp giả.

Một kiểm tra bắt buộc:

\[
\sum_c AttributedAccounts_c+UnattributedAccounts
=
CountDistinctNewPayingAccounts.
\]

Chỉ đẳng thức này chưa chứng minh **mô hình attribution đúng causal**, nhưng ít nhất chứng minh **không double count theo primary-channel policy**.

### 16.4. Khung đối soát chi phí từ ledger

Trong dữ liệu thật, một dòng `source_spend_id` hoặc `invoice_line_id` nên vào **đúng một cost bucket**, có amount/currency/date và linkage campaign/cohort. Một query QA cần đối soát:

~~~sql
-- Khung cấu trúc; thay acquisition_cost_ledger bằng source đã QA.
SELECT
  cost_scope,
  SUM(cost_million_vnd) AS acquisition_cost_million_vnd,
  COUNT(DISTINCT source_cost_id) AS unique_cost_lines
FROM acquisition_cost_ledger
WHERE program_id = 'COHORT_2026_09'
  AND is_eligible_acquisition_cost = TRUE
GROUP BY cost_scope;
~~~

Trong ví dụ, kỳ vọng **Direct =300** và **Shared =180**, tổng **480**. Không dùng `COUNT(DISTINCT source_cost_id)` để tự khắc phục số tiền duplicate nếu một source line lặp nhiều lần trong JOIN; phải dedup/aggregate **trước** theo khóa nguồn, xác minh liệu duplicate record có cùng amount hay bản điều chỉnh khác.

## 17. Python pandas: tính CAC và kiểm tra những phép gộp sai

Ví dụ Python sau **tự chứa** bộ số từ phần 5, sử dụng Python 3, `pandas` và `math`; không đọc file hay gọi API. Không cần dữ liệu khách hàng thật.

~~~python
import math
import pandas as pd


# 1) Direct costs và new-paying accounts đã dedup,
#    một account có đúng một primary attribution hoặc Unknown.
channels = pd.DataFrame([
    ("Search Ads",       120.0, 80),
    ("Paid Social",       90.0, 30),
    ("Partner Referral",  60.0, 20),
    ("Owned Content",     30.0, 70),
    ("Unattributed",       0.0, 20),
], columns=["channel", "direct_cost", "new_accounts"])

shared = pd.DataFrame([
    ("acquisition_payroll",       90.0),
    ("new_logo_sales_commission", 30.0),
    ("shared_agency",             25.0),
    ("acquisition_tools",        15.0),
    ("shared_brand",             20.0),
], columns=["cost_bucket", "shared_cost"])

assert channels["channel"].is_unique
assert shared["cost_bucket"].is_unique
assert (channels["direct_cost"] >= 0).all()
assert (channels["new_accounts"] >= 0).all()
assert (shared["shared_cost"] >= 0).all()

# 2) Kênh có attribution, không coi unknown như free acquisition.
known = channels.loc[
    channels["channel"] != "Unattributed"
].copy()

known["direct_channel_cac"] = (
    known["direct_cost"]
    / known["new_accounts"].replace(0, float("nan"))
)

direct = channels["direct_cost"].sum()
shared_cost = shared["shared_cost"].sum()
fully_loaded_cost = direct + shared_cost

attributed_customers = int(known["new_accounts"].sum())
unknown_customers = int(channels.loc[
    channels["channel"] == "Unattributed", "new_accounts"
].sum())
total_new_customers = int(channels["new_accounts"].sum())

# 3) Những tỷ lệ khác scope.
direct_attributed_cac = direct / attributed_customers
direct_all_cac = direct / total_new_customers
fully_loaded_cac = fully_loaded_cost / total_new_customers
unweighted_channel_cac = known["direct_channel_cac"].mean()

weighted_channel_cac = (
    (known["direct_channel_cac"]
     * known["new_accounts"]).sum()
    / attributed_customers
)

paid_names = [
    "Search Ads", "Paid Social", "Partner Referral"
]
paid = known.loc[known["channel"].isin(paid_names)]
paid_cac = (
    paid["direct_cost"].sum()
    / paid["new_accounts"].sum()
)

print("Direct channel CAC:")
print(known[[
    "channel", "direct_cost",
    "new_accounts", "direct_channel_cac"
]].to_string(index=False))

print("Direct cost:", direct)
print("Shared cost:", shared_cost)
print("Fully loaded cost:", fully_loaded_cost)
print("Attributed customers:", attributed_customers)
print("Unattributed customers:", unknown_customers)
print("Total new customers:", total_new_customers)
print("Direct CAC attributed:", direct_attributed_cac)
print("Direct CAC all:", direct_all_cac)
print("Unweighted channel mean:", unweighted_channel_cac)
print("Weighted channel CAC:", weighted_channel_cac)
print("Paid-channel direct CAC:", paid_cac)
print("Fully-loaded CAC:", fully_loaded_cac)

# 4) Những bất biến cần khớp bộ số giả định.
assert math.isclose(direct, 300.0)
assert math.isclose(shared_cost, 180.0)
assert math.isclose(fully_loaded_cost, 480.0)
assert attributed_customers == 200
assert unknown_customers == 20
assert total_new_customers == 220
assert math.isclose(direct_attributed_cac, 1.5)
assert math.isclose(fully_loaded_cac, 480 / 220)
assert math.isclose(weighted_channel_cac, direct_attributed_cac)
assert math.isclose(paid_cac, 270 / 130)
assert not math.isclose(
    unweighted_channel_cac, direct_attributed_cac
)

# 5) Allocation chỉ mang ý nghĩa quản trị minh họa,
#    shared=180 phân theo attributed account counts.
known["allocated_shared"] = (
    shared_cost
    * known["new_accounts"] / attributed_customers
)
known["loaded_channel_cost"] = (
    known["direct_cost"] + known["allocated_shared"]
)
known["loaded_channel_cac"] = (
    known["loaded_channel_cost"] / known["new_accounts"]
)

assert math.isclose(known["allocated_shared"].sum(), 180.0)
assert math.isclose(known["loaded_channel_cost"].sum(), 480.0)
assert math.isclose(
    known["loaded_channel_cost"].sum()
    / known["new_accounts"].sum(),
    2.4
)
print("Allocated channel cost (not causal):")
print(known[[
    "channel", "allocated_shared",
    "loaded_channel_cac"
]].to_string(index=False))

# 6) Chẩn đoán duplicate primary attribution:
#    fixture RIÊNG để chỉ ra count records != count accounts.
touches = pd.DataFrame([
    ("x1", "Paid Social"),
    ("x1", "Search Ads"),
    ("x2", "Search Ads"),
    ("x3", "Owned Content"),
], columns=["account_id", "touch_channel"])

naive_per_channel_count = int(
    touches.groupby("touch_channel")["account_id"]
    .nunique().sum()
)
actual_unique_accounts = int(touches["account_id"].nunique())

assert naive_per_channel_count == 4
assert actual_unique_accounts == 3
print("Overcount from multi-touch:",
      naive_per_channel_count - actual_unique_accounts)
~~~

### 17.1. Một kiểm tra mang tính chất số học không thay data QA

Các `assert` chứng minh **các phép tính với bộ số giả định** khớp nhau; chúng không chứng minh số account được attribution là new-paying thật hoặc Finance đã gửi đủ invoices. Với dữ liệu thực phải kiểm tra:
- Canonical customer IDs và first-paid history.
- Chi phí không trùng invoice lines.
- Currency, campaign, attribution và window versions.
- Null/unknown source thay vì silent fill0.
- Refund/chargeback và invalid traffic.
- Số account attributed + unattributed khớp toàn bộ new-paying cohort.
- Có audit trail cho cả hai nguồn.

### 17.2. Điều kiện khi dùng R/Python phân tích customer-level

Nếu mỗi account có nhiều touch và không có primary channel sẵn:
- Chọn **một** row theo rule/ordering đã chốt; không chỉ dùng `drop_duplicates(account_id)` trên thứ tự ngẫu nhiên.
- Với fractional attribution, giữ **credit weights** và kiểm tra mỗi account tổng weight=1.
- Không coi các fractional credits là số **khách nguyên** khi báo kết quả.
- Ghi model version và consent/tracking constraints.
- Không phân bổ unobservable/unknown bằng suy đoán thiếu chứng cứ chỉ để loại category “Unattributed”.


## 18. R base: tính CAC và kiểm chứng cost allocation

Mã R sau dùng **base R** và cùng dữ liệu giả định từ phần 5, không cần đọc file hay cài package. Nó phân biệt direct CAC của các kênh, CAC weighted theo khách attribution, fully-loaded CAC của toàn bộ 220 customers và loaded channel CAC theo một cách phân bổ shared costs minh họa.

~~~r
channels <- data.frame(
  channel = c(
    "Search Ads", "Paid Social", "Partner Referral",
    "Owned Content", "Unattributed"
  ),
  direct_cost = c(120, 90, 60, 30, 0),
  new_accounts = c(80, 30, 20, 70, 20),
  stringsAsFactors = FALSE
)
shared <- data.frame(
  bucket = c(
    "Acquisition payroll", "New-logo sales commission",
    "Shared agency", "Acquisition tools", "Shared brand"
  ),
  acquisition_cost = c(90, 30, 25, 15, 20),
  stringsAsFactors = FALSE
)

stopifnot(
  !anyDuplicated(channels$channel),
  !anyDuplicated(shared$bucket),
  all(channels$direct_cost >= 0),
  all(channels$new_accounts >= 0),
  all(shared$acquisition_cost >= 0)
)

known <- subset(channels, channel != "Unattributed")
stopifnot(all(known$new_accounts > 0))
known$direct_cac <- known$direct_cost / known$new_accounts

direct <- sum(channels$direct_cost)
shared_cost <- sum(shared$acquisition_cost)
fully_loaded_cost <- direct + shared_cost
attributed <- sum(known$new_accounts)
unknown <- sum(channels$new_accounts[
  channels$channel == "Unattributed"
])
total_new <- sum(channels$new_accounts)

channel_direct_cac <- direct / attributed
direct_all_cac <- direct / total_new
fully_loaded_cac <- fully_loaded_cost / total_new
unweighted_cac <- mean(known$direct_cac)
weighted_cac <- (
  sum(known$direct_cac * known$new_accounts) / attributed
)

paid_names <- c(
  "Search Ads", "Paid Social", "Partner Referral"
)
paid <- subset(known, channel %in% paid_names)
paid_direct_cac <- sum(paid$direct_cost) / sum(paid$new_accounts)

print(known[, c(
  "channel", "direct_cost", "new_accounts", "direct_cac"
)])
cat(sprintf(
  "Direct %.0f; Shared %.0f; Full %.0f\n",
  direct, shared_cost, fully_loaded_cost
))
cat(sprintf(
  "Attributed %.0f; Unknown %.0f; Total %.0f\n",
  attributed, unknown, total_new
))
cat(sprintf(
  "Direct attributed CAC %.4f; Full CAC %.4f\n",
  channel_direct_cac, fully_loaded_cac
))
cat(sprintf(
  "Unweighted %.4f; Weighted %.4f\n",
  unweighted_cac, weighted_cac
))

stopifnot(
  direct == 300,
  shared_cost == 180,
  fully_loaded_cost == 480,
  attributed == 200,
  unknown == 20,
  total_new == 220,
  abs(channel_direct_cac - 1.5) < 1e-9,
  abs(fully_loaded_cac - 480/220) < 1e-9,
  abs(direct_all_cac - 300/220) < 1e-9,
  abs(paid_direct_cac - 270/130) < 1e-9,
  abs(weighted_cac - channel_direct_cac) < 1e-9,
  abs(unweighted_cac - channel_direct_cac) > 0.01
)

# Chỉ là một chính sách allocation: phân shared theo
# customer counts có attribution, không là causal allocation.
known$allocated_shared <- (
  shared_cost * known$new_accounts / attributed
)
known$loaded_cost <- (
  known$direct_cost + known$allocated_shared
)
known$loaded_channel_cac <- (
  known$loaded_cost / known$new_accounts
)

print(known[, c(
  "channel", "allocated_shared",
  "loaded_cost", "loaded_channel_cac"
)])
stopifnot(
  abs(sum(known$allocated_shared) - 180) < 1e-9,
  abs(sum(known$loaded_cost) - 480) < 1e-9,
  abs(sum(known$loaded_cost) / attributed - 2.4) < 1e-9
)
~~~

### 18.1. Cách đọc kết quả

- Direct CAC của Search là **1,5**, Social **3**, Partner **3**, Content **0,4286** triệu/account.
- CAC gộp direct theo **200 attributed accounts** là **1,5**.
- CAC toàn bộ direct spend chia 220 accounts là **1,3636** — chưa fully loaded.
- Fully-loaded CAC là **480/220 =2,1818**.
- Nếu phân toàn bộ shared vào bốn kênh đã biết, **loaded attributed CAC =480/200 =2,4**. Đây là một scope khác, không phải sai số.
- Trường `Unattributed` có **20 paying accounts**, không phải một kênh “CAC bằng 0”.

### 18.2. Về mã học tập và dữ liệu production

Ví dụ `stopifnot` chỉ kiểm tra tính nhất quán **trên số liệu giả định**. Trước khi dùng sản xuất phải đối soát Finance ledger, canonical first-paid account, nguyên tắc refund, phân bổ thời gian/tiền tệ, và identity/attribution. Không kết luận dữ liệu thật đúng chỉ vì công thức chạy không lỗi.

## 19. QA: cả numerator lẫn denominator phải có nguồn

### 19.1. Kiểm tra new-paying customer denominator

| Kiểm tra | Dấu hiệu sai | Cách sửa |
| --- | --- | --- |
| **Canonical account** | Một công ty có nhiều user IDs được tính nhiều customers | Dùng billing/customer hierarchy |
| **First-ever paid** | Returning account thành new paying | Đối chiếu lịch sử trả phí |
| **Valid/final payment** | Trial, invalid/reversed, fraud bị tính | Source-of-truth với finality policy |
| **Dedupe** | Payment webhook retry tạo nhiều conversions | Business payment/account keys |
| **Cohort membership** | Signup tháng khác lọt vào cohort | Chốt `signup_at` và lịch sử |
| **Window & maturity** | Social dùng 30d, Search dùng 7d | Cùng horizon; N/A nếu chưa trưởng thành |
| **Single channel credit** | Một account có hai primary channels | Duy nhất một hoặc fractional sum=1 |
| **Unknown attribution** | Khách thiếu UTM bị xóa | Giữ category unknown và đối soát |
| **Cross-device identity** | Touch ở mobile không nối paid trên web | Đánh giá missingness theo quyền |
| **CRM lead/account fanout** | Nhiều deals tạo account rows trùng | Xác minh grain account |
| **Invalid traffic** | Bot/fake signup được tính CAC customer | Loại theo policy nhất quán |
| **Conversion lag** | Cửa sổ chưa đủ, CAC tăng giả | Wait grace hoặc cohort censoring |

### 19.2. Kiểm tra acquisition cost numerator

| Kiểm tra | Lỗi có thể xuất hiện | Phương án |
| --- | --- | --- |
| **Ad-platform vs agency invoice** | Media được tính hai lần | Invoice-line reconciliation |
| **Acquisition vs retention** | Chi upsell được đưa vào new CAC | Cost purpose classification |
| **Payroll effort** | Toàn CS/marketing salaries được tính acquisition | Allocate chỉ effort acquisition |
| **Partner commission overlap** | Referral bounty bị tính cả ở direct và shared | Dedup theo source ID |
| **Brand/creative/tools** | Một chi phí dùng chung bị phân cho nhiều kênh quá tổng | Allocation conservation |
| **Currency / VAT** | USD và VND cộng trực tiếp hoặc tax không nhất quán | FX/Finance policy |
| **Time/cohort mapping** | Spend phục vụ cohort trước bị ghép vào cohort sau | Campaign/cost cohort mapping |
| **Annual license/content** | Chi phí tài sản dùng dài kỳ bị ghi một tháng | Allocation/amortization policy |
| **Negative credits/refunds** | Spend gross khác net sau invalid-traffic refund | Audit platform adjustments |
| **Missing invoices** | CAC kênh =0 vì bill chưa đến | Mark unknown, không impute0 |
| **Shared headcount** | Hỗ trợ existing customers bị tính thu hút khách mới | Cost center/effort audit |

### 19.3. Các bất biến bắt buộc

\[
TotalNewPaying
=
\sum_c AttributedNewPaying_c
+UnattributedNewPaying.
\]

\[
TotalAcquisitionCost
=
\sum_c DirectCost_c
+SharedAcquisitionCost
+OtherEligibleCost.
\]

Nếu phân toàn bộ shared:

\[
\sum_c AllocatedSharedCost_c
=
SharedAcquisitionCost.
\]

Với ví dụ:

\[
200+20=\boxed{220},\qquad
300+180=\boxed{480}.
\]

Tại grain customer, mỗi account phải có **một primary channel hoặc Unknown**. Tại grain cost, mỗi source cost line vào đúng một bucket hoặc một allocation có tổng weight bằng 1. Một bất biến khớp **chưa đảm bảo attribution đúng về nhân quả**, nhưng khi không khớp thì báo cáo CAC ít nhất đã sai về aggregation.

### 19.4. Theo dõi unattributed share như một chỉ số chất lượng

\[
UnattributedShare
=\frac{20}{220}
\approx\boxed{9{,}09\%}.
\]

Nếu tỷ lệ này nhảy lên 40% khi source event hoặc consent policy đổi, channel CAC có thể dịch chuyển mạnh **mà không có thay đổi kinh tế thực**. Không cố loại Unknown bằng cách gán hết cho Organic. Nên kiểm tra tagging, attribution coverage, cross-device identity và funnel parity theo đúng quyền truy cập dữ liệu.

### 19.5. Một alert về kỳ tài chính

Nếu tổng direct spend trên ad-platform là 300 nhưng Finance chỉ ghi 270 ở kỳ đang xem, chênh 30 có thể là refund, accrual, khoản ngoài scope hoặc invoice timing. **Không tự cộng 30 vào shared cho tròn 480**. Phải điều tra nguồn, ngày ghi nhận, currency và metric definition.

Nếu khách mới CRM=240 còn bảng first-valid-paid cohort=220, không tự lấy trung bình hai số; cần đối soát **new-paying policy, refund/chargeback, reactivation và cohort windows**.

## 20. Dashboard và đề xuất có căn cứ

### 20.1. Thẻ KPI mẫu

~~~text
CUSTOMER ACQUISITION — COHORT ĐĂNG KÝ 09/2026
Unit: triệu VND / canonical new first-paying account
Window: 14 ngày từ signup; as-of 2026-10-20 00:00 UTC
Attribution: primary last eligible non-direct pre-signup

Direct acquisition costs (4 channels)         300
Shared acquisition costs                     180
FULLY-LOADED ACQUISITION COST                480

Attributed new paying accounts               200
Unattributed new paying accounts              20
TOTAL NEW PAYING ACCOUNTS                    220

Direct CAC / attributed customers          1,5000
Fully-loaded CAC / all new customers       2,1818
Unattributed customer share                 9,09%

Mandatory metadata: owner, metric version,
Finance cost reconciliation, identity QA,
attribution version, data maturity, currency
~~~

Đây là **mẫu dữ liệu giả định**; khi báo production cần điền giá trị nguồn/owner/Finance-as-of cụ thể, không công bố metadata thiếu.

### 20.2. Khi nhìn bảng kênh cần hỏi gì?

| Channel | Direct CAC | Gợi ý kiểm tra | Chưa thể kết luận |
| --- | ---: | --- | --- |
| Search | **1,50** | Brand vs non-brand keywords, high-intent overlap | Search tăng thêm mọi khách được gán |
| Paid Social | **3,00** | Lead quality, creative, delayed conversions | Nên cắt kênh ngay |
| Partner | **3,00** | Bounty policy, duplicate partner credit | Referral có incremental CAC=3 |
| Owned Content | **0,43** | Content cost amortization, upper-funnel effect | SEO là miễn phí |
| Unattributed | **N/A** | Consent, cross-device, offline, missing tags | Khách không tốn acquisition cost |
| **Total fully loaded** | **2,18** | Unit economics, payback, source parity | Chi phí tăng thêm ở mọi kênh là 2,18 |

### 20.3. Một báo cáo cho người ra quyết định

> “Trong cohort đăng ký tháng 9 đã trưởng thành 14 ngày, bốn kênh có 300 triệu VND chi phí trực tiếp và 200 khách trả phí mới được gán nguồn, tương ứng **direct attributed CAC 1,5 triệu/account**. Có thêm 20 khách mới chưa có primary attribution và **180 triệu** chi phí thu hút dùng chung. Tính trên toàn bộ **480 triệu** chi phí thu hút và **220 khách mới**, **fully-loaded CAC là 2,18 triệu/account**. Search có direct CAC thấp hơn Paid Social (1,5 so với 3,0), nhưng attribution và chênh lệch giá trị khách hàng khiến chưa thể kết luận Search có hiệu quả tăng thêm cao hơn. Nên đối soát cost/identity, theo dõi contribution và retention theo cohort, đồng thời thử ngân sách có đối chứng trước khi chuyển phần lớn ngân sách.”

### 20.4. Đề xuất không nên đưa ra chỉ từ CAC quan sát

Không nên:
- Cắt hết Social chỉ vì direct CAC cao hơn Search.
- Nhân ngân sách Search lên gấp ba rồi suy khách mới tăng tương ứng.
- Gọi Content/SEO “miễn phí” mà bỏ staff/content production.
- Chia 300/220 rồi gọi fully-loaded CAC, bỏ 180 shared costs.
- Gán toàn bộ 20 Unknown cho Search để làm CAC một kênh “tốt” hơn.
- So media-only CAC của kênh với fully-loaded CAC của tổ chức mà không ghi scope.
- Tính LTV bằng gross booking GMV khi nền tảng chỉ nhận commission.
- Khẳng định hiệu quả nhân quả từ last-touch attribution.

### 20.5. Quy trình đề xuất ngân sách

1. **Định nghĩa và đối soát:** Cost scope, new paying, primary channel, windows, as-of, currency, refunds và consent.
2. **Tách bridge:** Direct/shared/unallocated và attributed/unattributed.
3. **Chẩn đoán:** Funnel, lead quality, channel CAC, conversion lag, cohort value, margin.
4. **Ước lượng incremental response:** Holdout/geo test khi khả thi, xem power, saturation và spillover.
5. **Thử thay đổi có guardrails:** Retention, contribution, fraud, support load, inventory balance và trải nghiệm đối tác.

Với marketplace cho thuê, một chiến dịch thành công trong việc kéo khách mới vẫn có thể tạo **quá nhiều yêu cầu cho nguồn cung hiện tại**, làm thời gian phản hồi hoặc chất lượng giao dịch giảm. Bài toán marketing cần kết nối với vận hành sản phẩm, không chỉ tối ưu một ratio.


## 21. Bài tập thực hành độc lập: phân biệt channel CAC và fully-loaded CAC

*Toàn bộ dữ liệu sau là **một tình huống giả định mới**, độc lập với bộ số 480 triệu/220 account và thử nghiệm incremental ở các phần trước. **Không cộng các bộ số với nhau.***

Một doanh nghiệp phần mềm cho quản lý tài sản đang phân tích chương trình acquisition cho **first-paying billing accounts**. Chỉ tính account lần đầu có payment hợp lệ, đã trừ test/fraud/duplicate, có đủ **14 ngày** từ đăng ký tới paid conversion và được Finance chốt. Một account chỉ có một primary attribution channel hoặc **Unattributed**. Chi phí dưới đây đều là **triệu VND** và đã được gắn theo cohort acquisition hợp lệ.

### Dữ liệu trực tiếp theo kênh

| Kênh | Direct acquisition cost | First-paying accounts được gán |
| --- | ---: | ---: |
| **Search Ads** | **84** | **56** |
| **Paid Social** | **72** | **24** |
| **Partner Referral** | **24** | **12** |
| **Owned Content** | **12** | **48** |
| **Unattributed** | *Không có direct channel cost riêng* | **20** |

Các khoản direct đều **khác với** shared, không có dòng chi trùng. Trong bài này, tập **paid channels** dùng cho câu hỏi riêng là Search Ads, Paid Social và Partner Referral, **không gồm Content**.

### Dữ liệu acquisition chi chung

| Shared acquisition cost | Triệu VND |
| --- | ---: |
| **Lương đội acquisition** | **64** |
| **Agency vận hành chung** | **16** |
| **Attribution/CRM tools** | **8** |
| **Brand acquisition campaign** | **16** |

Đây là toàn bộ chi phí acquisition hợp lệ của chương trình giả định. Không có khoản other expense hoặc reactivation ngoài phạm vi.

### Phần A — Đọc metric và tính toán

1. Viết công thức **direct channel CAC**, nói rõ numerator và denominator.
2. Tính direct CAC riêng cho Search, Social, Partner và Content; ghi đơn vị.
3. Tổng direct cost là bao nhiêu? Tổng account có attribution là bao nhiêu?
4. Có bao nhiêu new-paying accounts **trong toàn chương trình**, kể cả unattributed?
5. Tính **attributed channels direct CAC** bằng tỷ lệ tổng.
6. Tính **trung bình số học không trọng số** của bốn channel CAC; vì sao khác câu 5?
7. Tính **paid-channel direct CAC** chỉ trên Search+Social+Partner.
8. Tính **shared acquisition costs** và **fully-loaded total acquisition costs**.
9. Tính **fully-loaded CAC** trên toàn bộ new-paying accounts.
10. Tính **direct cost / all new paying accounts**. Có được gọi đó là fully-loaded CAC không?
11. Tính tỷ lệ **unattributed customers**. Có được gọi CAC nhóm Unattributed =0 không?
12. Tính chênh lệch giữa fully-loaded CAC và direct cost/all CAC. Chênh đó có nói overhead thực sự cho mỗi kênh bằng một số cố định không?
13. Nếu phân **toàn bộ shared costs** về bốn channel theo số account được attribution, mỗi attributed account “nhận” bao nhiêu shared cost?
14. Theo policy câu 13, **loaded attributed channel CAC gộp** bằng bao nhiêu? Vì sao khác fully-loaded toàn bộ ở câu 9?

### Phần B — Chất lượng nguồn và attribution

15. Một account click Social và Search rồi trả phí. Nếu mỗi channel đều `COUNT(DISTINCT account_id)` trong tập touch riêng, điều gì xảy ra khi cộng các channel customers?
16. Nếu Content do freelancer tạo với direct cost 12, nhưng Finance cũng ghi chính khoản ấy trong payroll shared cost 64, cần xử lý gì?
17. Một nhóm chi phí agency tháng trước bị đưa vào channel spend tháng này. Khi nào ghép chúng được với conversions tháng này và khi nào không?
18. Khách signup ngày 29/09 nhưng báo cáo chốt ngày 30/09 trong metric 14d: chưa có payment có được xem là thất bại 14d không?
19. Nếu Partner có 12 accounts nhưng 2 là returning paying customers, denominator new-paying hợp lệ là bao nhiêu (nếu không có thay đổi attribution khác)? Cần điều chỉnh chỉ số nào trước khi so?
20. Nếu công ty thuần marketplace thu commission từ booking, không có paying subscription accounts, có được lấy signup mới làm denominator và gọi đó là new-paying CAC không?

### Phần C — Incrementality, value và quyết định

*Một thử nghiệm giả định riêng, không dùng chi phí của bảng ở trên:* hai nhóm ngẫu nhiên có 1.000 đơn vị hợp lệ mỗi nhóm, cùng kỳ quan sát và outcome. Treatment có **90** first-paying conversions, control có **75**; incremental spend cho treatment là **30 triệu VND**. Giả định không có spillover và điều kiện randomization được bảo toàn, nhưng chưa có phân tích uncertainty.

21. Ước lượng conversion-rate lift (điểm phần trăm), số conversions tăng thêm ở 1.000 treatment units và **incremental CAC** điểm.
22. Vì sao lấy `30/90` không phải incremental CAC?
23. Có thể kết luận chắc rằng chiến dịch tạo hiệu quả thống kê tốt chỉ từ 90 so với 75 không?
24. Nếu fully-loaded CAC từ câu 9 là một khoản chi đầu kỳ, mỗi account tạo **0,37 triệu VND contribution margin mỗi tháng** không đổi, không churn, kỳ payback đơn giản bao nhiêu tháng? Cần nêu giới hạn.
25. Viết đoạn báo cáo 4–6 câu gồm direct channels CAC, fully-loaded CAC, unattributed, khác biệt attribution/incrementality và đề xuất kiểm tra tiếp theo.

**Tự giải trước khi xem lời giải.** Số liệu phần A và thử nghiệm phần C là hai ví dụ **độc lập**, không được cộng chi phí thử nghiệm vào ngân sách acquisition đã chốt của phần A.

## 22. Lời giải bài tập và diễn giải

### Đáp án phần A — Tử số, mẫu số và cầu nối

**1.** Direct channel CAC của kênh \(c\) bằng:

\[
CAC^{direct}_c
=\frac{DirectAcquisitionCost_c}
{AttributedNewPayingAccounts_c}.
\]

Tử số là chi phí acquisition trực tiếp của kênh; mẫu số là **first-paying account mới**, không phải click, lead hay người mua lại.

**2. Direct CAC theo kênh:**

\[
CAC_{Search}=\frac{84}{56}
=\boxed{1{,}5\text{ triệu/account}}.
\]

\[
CAC_{Social}=\frac{72}{24}
=\boxed{3\text{ triệu/account}}.
\]

\[
CAC_{Partner}=\frac{24}{12}
=\boxed{2\text{ triệu/account}}.
\]

\[
CAC_{Content}=\frac{12}{48}
=\boxed{0{,}25\text{ triệu/account}}.
\]

**3. Tổng direct spend và attributed accounts:**

\[
DirectCost=84+72+24+12
=\boxed{192}.
\]

\[
Attributed=56+24+12+48
=\boxed{140}.
\]

**4. Tổng new-paying accounts** gồm 20 unattributed:

\[
TotalNew=140+20=\boxed{160}.
\]

**5. Direct CAC trên phần có attribution:**

\[
\frac{192}{140}
=\boxed{1{,}3714\text{ triệu/account}}.
\]

Đây là tỷ lệ tổng, tương đương trung bình channel CAC theo trọng số số khách attributed.

**6. Trung bình số học không trọng số:**

\[
\frac{1{,}5+3+2+0{,}25}{4}
=\frac{6{,}75}{4}
=\boxed{1{,}6875}.
\]

Hai tỷ lệ khác nhau vì bốn kênh có **56, 24, 12 và 48** khách, không cùng mẫu số. Trung bình không trọng số cho kênh có 12 khách cùng quyền số với kênh có 56 khách.

**7. Paid channels theo định nghĩa bài:**

\[
PaidDirectCost=84+72+24=\boxed{180},
\]

\[
PaidAttributed=56+24+12=\boxed{92},
\]

\[
PaidDirectCAC=\frac{180}{92}
\approx\boxed{1{,}9565\text{ triệu/account}}.
\]

**8. Shared và full cost:**

\[
Shared=64+16+8+16
=\boxed{104}.
\]

\[
FullyLoadedCost=192+104
=\boxed{296}.
\]

**9. Fully-loaded CAC trên toàn bộ khách mới:**

\[
CAC^{fully\ loaded}
=\frac{296}{160}
=\boxed{1{,}85\text{ triệu/account}}.
\]

**10. Chỉ direct cost trên all accounts:**

\[
CAC^{direct}_{all}
=\frac{192}{160}
=\boxed{1{,}2\text{ triệu/account}}.
\]

**Không** gọi là fully-loaded vì 104 shared acquisition costs vẫn chưa vào numerator.

**11. Unattributed share:**

\[
\frac{20}{160}
=\boxed{12{,}5\%}.
\]

Không gọi 20 account này “CAC=0”: họ **không có kênh primary được gán**, không có nghĩa không có chi phí để thu hút.

**12. Chênh fully-loaded và direct/all:**

\[
1{,}85-1{,}2
=\boxed{0{,}65\text{ triệu/account}}.
\]

Đúng bằng \(104/160=0{,}65\) **ở cấp tổng theo policy**. Nhưng không chứng minh mỗi khách ở từng kênh thật sự tiêu tốn 0,65 triệu shared costs hoặc mỗi spend increment có overhead tương ứng; đó là một phép phân bổ bình quân.

**13.** Nếu phân toàn bộ shared 104 cho **140 attributed accounts**:

\[
\frac{104}{140}
\approx\boxed{0{,}7429\text{ triệu/account attributed}}.
\]

Điều này chỉ là một **allocation rule**; không là attribution causal của overhead.

**14.** Tổng loaded cost vẫn 296, denominator chỉ 140 attributed:

\[
CAC^{loaded}_{attributed}
=\frac{296}{140}
\approx\boxed{2{,}1143}.
\]

Khác fully-loaded toàn bộ **1,85** vì mẫu số toàn bộ có **thêm 20 unattributed accounts**. Khi so phải ghi scope.

### Đáp án phần B — Chất lượng và giới hạn

**15.** Một account có thể bị đếm **một lần ở Social và một lần ở Search**, nên tổng `COUNT(DISTINCT account_id)` theo kênh **lớn hơn** số distinct accounts toàn doanh nghiệp. Chỉ định primary channel hoặc fractional credit weights tổng bằng 1 cho mỗi account.

**16.** Khoản chi 12 đã được tính ở direct Content **không được cộng lại vào shared payroll**; điều chỉnh Finance cost classification và đối soát source invoice/payroll trước khi tính. Không âm thầm đưa spend ra/ vào để đạt CAC mục tiêu.

**17.** Ghép chi phí tháng trước với conversions tháng này chỉ phù hợp khi **có linkage campaign/acquisition cohort và sales-cycle lag** được định nghĩa. Không được dịch chuyển chi phí giữa tháng tùy tiện chỉ để làm số tháng này thấp.

**18.** Không. Signup 29/09 chưa đủ 14 ngày tại 30/09. Kết quả paid conversion chưa trưởng thành, nên không tính họ như **đã thất bại trong 14 ngày**. Cần as-of phù hợp hoặc phương pháp xử lý censoring.

**19.** Nếu 2/12 Partner accounts là returning customers, **new-paying hợp lệ =10**, nếu không có bổ sung hợp lệ. Direct CAC Partner tạm tính lại thành \(24/10=\boxed{2{,}4}\). Đồng thời phải cập nhật tổng attributed, tổng new và mọi blended ratio từ **nguồn customer-level**, không chỉ sửa một ô denominator mà để tổng portfolio 160 không đổi sai.

**20.** Không. Nếu mọi khách hàng chỉ là người giao dịch một lần trong marketplace, cần định nghĩa đúng **first completed paid transaction / first commission-generating customer** hoặc qualified renter acquisition theo economics, và gọi đúng tên. Không gọi signup miễn phí thành first-paying subscription customer nếu họ chưa trả phí/giao dịch. CAC có thể được định nghĩa theo new transacting customer nếu có cơ sở, nhưng scope khác subscription CAC.

### Đáp án phần C — Incrementality và ra quyết định

**21.** Hai tỷ lệ first-paying:

\[
p_T=\frac{90}{1.000}=9\%,
\qquad
p_C=\frac{75}{1.000}=7{,}5\%.
\]

\[
Lift=9\%-7{,}5\%
=\boxed{1{,}5\text{ điểm phần trăm}}.
\]

\[
\widehat{\Delta Customers}
=1.000(0{,}09-0{,}075)
=\boxed{15}.
\]

\[
\widehat{CAC}_{incremental}
=\frac{30}{15}
=\boxed{2\text{ triệu/incremental customer}}.
\]

Đây là **ước lượng điểm minh họa**, chưa kiểm định uncertainty hoặc power.

**22.** \(30/90=\boxed{0{,}3333}\) chia cho **mọi conversions treatment**, gồm cả phần nền có thể vẫn xuất hiện khi không quảng cáo. Incremental CAC cần chia cho **số conversions tăng thêm so control**.

**23.** Không. Chênh 90/1.000 so 75/1.000 có thể dao động do sampling; cần interval/test được xác định, kiểm tra randomization, power, spillover và outcome maturity. Ratio iCAC đặc biệt nhạy khi lift nhỏ hoặc không phân biệt được với 0.

**24.** Với fully-loaded CAC 1,85 và contribution 0,37/tháng:

\[
SimplePayback
=\frac{1{,}85}{0{,}37}
=\boxed{5\text{ tháng}}.
\]

Đây là **kỳ hoàn vốn đơn giản trong giả định contribution không đổi và không churn**; không thay thế quan sát cumulative cohort contribution, hoàn tiền hoặc discounting.

**25. Báo cáo mẫu:**

> “Ở cohort first-paying accounts đã đủ cửa sổ, các kênh có 192 triệu chi phí trực tiếp trên 140 khách được attribution, tương ứng direct attributed CAC **1,37 triệu/account**; Search **1,5**, Social **3**, Partner **2** và Content **0,25** triệu. Có **20/160 khách (12,5%)** chưa có nguồn kênh hợp lệ và **104 triệu** chi phí acquisition dùng chung. Fully-loaded CAC trên toàn bộ chương trình là **296/160 =1,85 triệu/account**, không phải trung bình bốn channel CAC. Attributed CAC mô tả cách phân credit, chưa chứng minh hiệu quả tăng thêm của chi tiêu; thử nghiệm riêng cho ước lượng điểm iCAC 2 triệu nhưng còn cần đánh giá bất định. Đề nghị đối soát nguồn khách và cost ledger, phân tích contribution/retention theo cohort, rồi thử thay đổi ngân sách có đối chứng trước khi tăng hoặc cắt kênh lớn.”

### Tự đối chiếu hai kết luận không mâu thuẫn

**Search direct CAC =1,5 triệu/account** và **fully-loaded CAC chương trình =1,85 triệu/account** có thể đồng thời đúng. Con số đầu phản ánh **chi phí trực tiếp và những khách được gán cho một kênh**; con số thứ hai phản ánh **tất cả chi phí acquisition và tất cả khách hàng mới** theo một định nghĩa khác. Khi bổ sung shared costs hoặc unknown customers, phải **thay tên metric/mẫu số** chứ không phán số cũ sai chỉ vì hai tỷ lệ khác nhau.

## 23. Checklist trước khi dùng CAC ra quyết định marketing

### Câu hỏi và metric contract

- [ ] Đã ghi rõ quyết định: tối ưu funnel, đánh giá unit economics hay tăng ngân sách.
- [ ] CAC được đặt tên là **direct channel**, **loaded channel**, **blended direct**, **fully-loaded total** hay **incremental**.
- [ ] Customer entity đúng grain: billing account, buyer, supplier hoặc new transacting customer.
- [ ] First-ever new paying khác signup, lead, trial, reactivation và expansion.
- [ ] Cohort start và paid conversion outcome được định nghĩa cùng mốc.
- [ ] Cửa sổ first-paid 14/30/60/90 ngày phù hợp sales cycle.
- [ ] Có as-of, ingestion grace và quy tắc maturity; không coi chưa mature là 0.
- [ ] Có chính sách refund/reversal, test, fraud, duplicate và identity.
- [ ] Attribution model, lookback, tie-break, consent và model version được ghi rõ.
- [ ] Không gọi last-touch credit là causal incrementality.

### Chi phí và mẫu số

- [ ] Direct cost theo kênh có nguồn campaign/invoice đủ tin cậy.
- [ ] Shared acquisition costs gồm đúng phần payroll, sales new-logo, agency, tooling/brand theo policy.
- [ ] Không double count media, agency, sales commissions hoặc content production.
- [ ] Không lẫn retention, upsell, customer support hiện hữu trong new acquisition cost.
- [ ] Không cộng GMV, pass-through hoặc refundable deposit như acquisition spend.
- [ ] Currency, VAT/tax, refund và FX quy đổi đồng nhất.
- [ ] Chi phí annual tools và content dài hạn có allocation/amortization policy.
- [ ] Các chi phí đã được liên kết cohort/kỳ phù hợp với conversion lag.
- [ ] Dữ liệu customer đã dedup theo canonical ID.
- [ ] Một account có đúng một primary channel hoặc tổng fractional credits bằng 1.
- [ ] Khách không có attribution được giữ trong **total new customer denominator**.
- [ ] Unknown không bị gán CAC=0 hoặc chuyển hết sang Organic.
- [ ] `SUM(channel attributed customers)+unknown = total new paying`.
- [ ] `SUM(direct costs)+shared costs+other eligible = fully loaded cost`.
- [ ] Nếu phân shared về kênh, tổng allocation phải đúng shared pool.
- [ ] Báo numerator và denominator cùng tỷ lệ, không chỉ con số CAC làm tròn.
- [ ] Nếu denominator 0, báo N/A và số cost thay vì gán CAC=0.

### Phân tích, khuyến nghị và QA

- [ ] Không lấy trung bình số học các channel CAC thay cho ratio of sums khi n khác nhau.
- [ ] Không so paid-only CAC với toàn bộ CAC mà thiếu nhãn scope.
- [ ] Có phân tích kênh theo spend, qualified leads, paid conversion và funnel.
- [ ] Kiểm tra channel mix, brand search/remarketing và overlapping customer journeys.
- [ ] Có kiểm tra attribution change, UTM/tagging drift và unattributed share.
- [ ] Có phân tích cohort value, margin, retention và payback theo cùng customer definition.
- [ ] Không dùng gross booking GMV làm LTV nếu nền tảng chỉ thu commission.
- [ ] Hiểu historical average CAC khác incremental/marginal CAC khi tăng spend.
- [ ] Nếu thử nghiệm, đã chốt eligibility trước randomization, outcome và horizon.
- [ ] Có cân nhắc spillover/geo interference, power và bất định lift.
- [ ] Không dùng ratio iCAC như kết luận chắc chắn nếu incremental customers không ổn định.
- [ ] Có kiểm tra quality source, Finance parity và fraud/refund events.
- [ ] Không tự suy nguyên nhân channel CAC cao từ một tỷ lệ duy nhất.
- [ ] Có guardrails về spam, support, chất lượng request và nguồn cung đối tác.
- [ ] Nếu missing spend/customer mapping chưa giải quyết, hoãn kết luận thay vì gán giả 0.
- [ ] Báo kết quả mô tả, giới hạn suy luận và thử nghiệm/xác minh tiếp theo.
- [ ] Lưu cost definition, attribution model, query, data snapshot và metric owner để tái lập.

**Ghi nhớ:** **CAC theo kênh** thường lấy **chi phí trực tiếp của một nguồn** chia cho **khách mới được attribution cho nguồn đó**. **Fully-loaded CAC** lấy **toàn bộ chi phí thu hút hợp lệ** chia cho **toàn bộ khách mới đủ điều kiện**; hai tỷ lệ khác nhau là bình thường khi cost scope và denominator khác nhau. **Attribution** chỉ phân credit cho hành trình được quan sát, chưa chứng minh số khách tăng thêm do quảng cáo. Trong **DATA_ANALYTICS**, hãy bảo vệ định nghĩa customer, cohort, cost bridge và attribution trước khi so CAC; dùng customer value, margin và phép kiểm tra incrementality phù hợp để đưa ra quyết định ngân sách có căn cứ.
