# Ước lượng tác động của khuyến mại tới biên lợi nhuận và nhu cầu kỳ sau

Một nền tảng cho thuê tung mã giảm giá để khuyến khích khách hoàn tất giao dịch. Trong thời gian khuyến mại, số giao dịch tăng. Báo cáo chiến dịch có thể gọi đó là “thành công”: **nhiều lượt đặt hơn, GMV cao hơn và tỷ lệ mua tốt hơn**. Tuy nhiên, quyết định kinh doanh quan trọng hơn là: **“Nếu không chạy khuyến mại, điều gì sẽ xảy ra với doanh thu thực giữ lại, chi phí phục vụ và nhu cầu ở kỳ tiếp theo?”**

Một mã giảm giá có thể tạo ra **giao dịch thật sự tăng thêm**; cũng có thể chỉ làm khách **mua sớm hơn** một giao dịch họ vốn định thực hiện tháng sau. Khi khuyến mại do nền tảng tài trợ, tăng GMV không bảo đảm **lợi nhuận đóng góp (contribution margin)** tăng: doanh nghiệp có thể đang trả trợ giá cho cả những khách vốn sẽ mua ở giá thường. Ngược lại, một chương trình khiến contribution ngắn hạn giảm nhưng đưa khách mới có giá trị dài hạn vào sản phẩm vẫn có thể phù hợp nếu **bằng chứng về giá trị tương lai, biên lợi nhuận và rủi ro** đủ mạnh. Cả hai kết luận cần được kiểm chứng, không suy từ một biểu đồ “trước–sau”.

Bài **“Ước lượng tác động của khuyến mại tới biên lợi nhuận và nhu cầu kỳ sau”** thuộc chương **Quy gán và đánh giá chiến dịch** của module **DATA_ANALYTICS**. Trong phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài tập trung vào việc xác định **đại lượng nhân quả cần ước lượng**, tách **doanh thu, chi phí và contribution**, đánh giá **hiệu ứng chuyển nhu cầu giữa các kỳ**, rồi trình bày kết luận phù hợp với mức bằng chứng.

*Tất cả tài khoản, đơn giá, doanh thu và kết quả trong bài là **dữ liệu giả định** phục vụ học tập, không phải số liệu thực của sản phẩm hay công ty. Không cộng các bộ dữ liệu độc lập ở các ví dụ khác nhau.*

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **doanh thu/GMV, doanh thu nền tảng, gross margin, contribution margin, lợi nhuận sau chi phí chiến dịch** và xác định chính xác chỉ số cần tối ưu.
2. Xây **metric contract** cho voucher: người được phép nhận, thời hạn, nguồn tài trợ, loại giao dịch, redemption, refund, cửa sổ đo.
3. Phân biệt **tăng giao dịch trong kỳ** với **tác động lên nhu cầu và margin trong toàn bộ thời gian theo dõi**.
4. Định nghĩa **intention-to-treat (ITT)** cho tổng contribution và nhu cầu kỳ sau trên cùng quần thể được gán ngẫu nhiên.
5. Tính tay tác động của khuyến mại trên giao dịch, contribution margin, số người quay lại, tổng hai kỳ và chi phí triển khai.
6. Giải thích **pull-forward, cannibalization, stockpiling, habit formation** và vì sao dữ liệu sau chiến dịch không tự cho biết cơ chế nào đúng.
7. Đánh giá sự khác nhau giữa **attributed redemptions** với **incremental transactions** và **incremental contribution**.
8. Thiết kế A/B test hoặc thử nghiệm theo cụm/địa bàn để xử lý **spillover trong marketplace**.
9. Nhận diện sai lệch khi chỉ xét người dùng voucher, người đã mua hoặc những người còn hoạt động sau khuyến mại.
10. Dùng **khoảng tin cậy, power, multiple outcomes và time-series diagnostics** để diễn giải sự bất định có trách nhiệm.
11. Biết khi nào có thể cân nhắc **difference-in-differences** nếu không thể ngẫu nhiên hóa, cùng những giả định và giới hạn của nó.
12. Viết ví dụ **SQL, Python pandas và R base** tái tạo phân tích, kiểm tra cân bằng và đưa ra khuyến nghị kèm guardrails.

## 1. Bắt đầu từ quyết định, không phải “đã dùng bao nhiêu mã”

Một nhóm sản phẩm muốn quyết định có nên mở rộng khuyến mại cho toàn bộ khách thuê nhà hay không. Ít nhất có bốn câu hỏi khác nhau:

| Câu hỏi | Chỉ số chính | Cạm bẫy |
| --- | --- | --- |
| **Chương trình có được sử dụng không?** | Số mã được phát, tỷ lệ mở, tỷ lệ dùng mã, redemption count | Người vốn sẽ mua vẫn có thể dùng mã |
| **Trong kỳ khuyến mại, giao dịch có tăng không?** | Chênh **completed transactions/user** giữa nhóm có và không có ưu đãi | Không đo contribution hoặc kỳ sau |
| **Trong kỳ, nền tảng kiếm thêm bao nhiêu?** | Chênh **contribution margin/user**, gồm trợ giá và biến phí | GMV tăng có thể đi cùng margin giảm |
| **Qua nhiều kỳ, chiến dịch có tạo giá trị ròng không?** | Tác động cộng dồn lên contribution sau phí cố định, nhu cầu kỳ sau, retention và guardrails | Chuyển giao dịch từ tương lai về hiện tại |

Một báo cáo đáng tin phải thống nhất **phạm vi quyết định**. Nếu nhóm đang cân nhắc voucher cho khách hàng đã có nhu cầu giao dịch, chỉ báo redemption rate không trả lời bài toán có **tạo ra giá trị tăng thêm** hay không.

### 1.1. Câu hỏi nhân quả

Một câu hỏi có thể được chốt như sau:

> “Trong 1.000 người dùng đủ điều kiện được gán vào chương trình giảm giá tại ngày bắt đầu, chương trình làm thay đổi bao nhiêu giao dịch hoàn tất và bao nhiêu contribution margin trong **kỳ khuyến mại và kỳ ngay sau**, so với trường hợp cùng nhóm người dùng đó **không được ưu đãi**?”

Cụm “so với trường hợp không được ưu đãi” là **phản thực (counterfactual)**. Mỗi người dùng không thể đồng thời trải qua cả hai chính sách ở cùng thời điểm, nên cần **đối chứng có căn cứ**.

### 1.2. Điều gì chưa phải câu hỏi nhân quả?

- “Có 300 giao dịch dùng mã” là một **đếm sự kiện**.
- “GMV trong tuần sale tăng 25% so tuần trước” là một **so sánh theo thời gian**.
- “Người dùng mã mua nhiều hơn người không dùng mã” là **so sánh sau lựa chọn hành vi**.
- “Thành viên nhóm được phân khuyến mại có trung bình nhiều hơn 0,06 giao dịch trong kỳ so nhóm random control” là một **ước lượng tác động ITT**, nếu randomization và tracking được bảo đảm.

Phải xác định **mức bằng chứng** trước khi viết “chương trình khiến nhu cầu tăng”.

## 2. Metric contract: chi phí khuyến mại và biên lợi nhuận là gì?

Trong nền tảng cho thuê, **GMV (gross merchandise value)** thường là tổng giá trị giao dịch thuê được hoàn tất, có thể chứa phần tiền thuộc chủ tài sản/đối tác. **Doanh thu của nền tảng** có thể chỉ là take rate/commission hoặc phí dịch vụ mà nền tảng thật sự được hưởng.

Một phép đo contribution cần tránh **coi GMV là toàn bộ doanh thu nền tảng**.

### 2.1. Phương trình cho một giao dịch

Trong ví dụ chính, đơn vị là **triệu VND**:

\[
Contribution_j
=
PlatformRevenue_j
-PlatformFundedDiscount_j
-VariableServiceCost_j.
\]

Với:
- \(PlatformRevenue_j\): doanh thu của nền tảng trước khoản giảm giá do **nền tảng tài trợ**, sau refund/reversal theo contract.
- \(PlatformFundedDiscount_j\): phần ưu đãi thật sự do nền tảng chịu, không phải toàn bộ discount do đối tác cùng tài trợ.
- \(VariableServiceCost_j\): payment fees, fraud/chargeback expected costs, support biến đổi, chi phí giao dịch khác theo metric contract.

Nếu theo kế toán voucher đã được **trừ vào net recognized revenue**, **không trừ thêm voucher lần thứ hai** trong công thức. Cần chọn một revenue convention nhất quán với Finance.

### 2.2. Gross margin và contribution margin không mặc nhiên giống nhau

| Thước đo | Ý nghĩa | Lưu ý khi đánh giá voucher |
| --- | --- | --- |
| **GMV** | Giá trị giao dịch trước/sau điều chỉnh theo contract | Không đồng nghĩa doanh thu nền tảng |
| **Platform revenue** | Phần doanh thu thuộc nền tảng | Cần xác định trước hay sau voucher |
| **Gross profit / gross margin** | Revenue trừ COGS theo chính sách Finance | Có thể chưa bao gồm toàn bộ chi phí phục vụ biến đổi |
| **Contribution** | Revenue sau trợ giá và các biến phí liên quan quyết định | Phù hợp để đánh giá economics của giao dịch |
| **Contribution margin rate** | Contribution / mẫu số doanh thu được chọn | Ghi rõ mẫu số là net revenue hay GMV |
| **Net incremental contribution** | Chênh contribution giữa hai chính sách, trừ thêm chi phí triển khai thích hợp | Dùng so với counterfactual |
| **Net profit** | Có thể bao gồm fixed/corporate costs khác | Không tự gọi contribution là lợi nhuận ròng kế toán |

Trong bài, ta dùng từ **“biên lợi nhuận” theo nghĩa contribution từ giao dịch sau voucher và biến phí**, đồng thời tách **chi phí khởi chạy chiến dịch cố định** ra một dòng riêng. Đây là metric quản trị để quyết định chương trình, **không tự thay thế báo cáo gross profit/net profit theo chuẩn kế toán**.

### 2.3. Metric contract tối thiểu

| Trường | Quy tắc của ví dụ |
| --- | --- |
| **Đơn vị randomize** | Người dùng đủ điều kiện, mỗi người thuộc một arm |
| **Quần thể** | Người dùng hợp lệ có thể giao dịch, chốt trước khuyến mại |
| **Treatment** | Được tiếp cận voucher giảm 60.000 VND cho giao dịch trong kỳ |
| **Control** | Không nhận voucher này; trải nghiệm chuẩn |
| **Kỳ 0** | 01–14/11/2026 UTC, giai đoạn khuyến mại |
| **Kỳ 1** | 15–28/11/2026 UTC, không còn voucher, theo dõi hiệu ứng tiếp diễn |
| **Outcome nhu cầu** | Số completed rental transactions hợp lệ trong kỳ; có thể thêm unique transacting users, requests và search |
| **Giá trị gộp** | GMV 1 triệu VND/giao dịch trong dữ liệu giả định |
| **Doanh thu nền tảng** | 20% GMV, tức 200.000 VND/giao dịch trước voucher platform-funded |
| **Trợ giá** | 60.000 VND/giao dịch kỳ 0 của treatment, do nền tảng tài trợ |
| **Biến phí phục vụ** | 40.000 VND/giao dịch, cả hai arm/kỳ |
| **Voucher ở kỳ 1** | Không có voucher ở bất kỳ arm nào |
| **Chi phí khởi chạy cố định** | 2 triệu VND, chỉ thêm nếu triển khai treatment ở quy mô ví dụ |
| **Loại khỏi kết quả** | Test/bot/fraud/canceled/refunded không còn giao dịch hợp lệ theo contract |
| **As-of** | Đủ dữ liệu cho kỳ 1 và refund-finality trước khi chốt |
| **Mẫu số ITT** | 1.000 người **đã được randomize ở mỗi arm**, kể cả không giao dịch |

Các mốc và giá trị này là **giả định cụ thể**. Trong thực tế, voucher có minimum basket, usage cap, đối tác đồng tài trợ, expiration hoặc đồng thời nhiều mã; cần ghi chúng trong contract.

## 3. Estimand: ITT và tác động kinh tế hai kỳ

Gọi \(Z_i\in\{0,1\}\) là việc người dùng \(i\) được **phân ngẫu nhiên** vào control/treatment, chốt trước giai đoạn khuyến mại. Gọi \(Y_{it}(z)\) là kết quả tiềm năng của user \(i\) ở kỳ \(t\) nếu được gán chính sách \(z\).

Với kỳ \(t=0\) là thời gian sale, \(t=1\) là kỳ sau:

\[
\tau_{orders,t}
=
E[Y^{orders}_{it}(1)-Y^{orders}_{it}(0)]
\]

và

\[
\tau_{CM,t}
=
E[Y^{CM}_{it}(1)-Y^{CM}_{it}(0)].
\]

Đây là **hiệu ứng ITT**, tính trên toàn bộ quần thể đã phân ngẫu nhiên, **không lọc những người dùng mã hoặc mua hàng**.

### 3.1. Tính tác động tổng hai kỳ

Với discount factor \(\delta\) cho kỳ sau (nếu có):

\[
\tau_{CM,\mathrm{2period}}
=
\tau_{CM,0}
+\delta\,\tau_{CM,1}.
\]

Nếu muốn đưa chi phí triển khai cố định \(F\) vào quyết định kinh tế ở quy mô \(N_T\) người treatment:

\[
\widehat{\Delta CM}_{net}
=
N_T\left(\widehat\tau_{CM,0}
+\delta\,\widehat\tau_{CM,1}\right)-F.
\]

Ở ví dụ tính tay, \(\delta=1\) để dễ thấy quan hệ; có thể làm sensitivity với \(\delta<1\) nếu các kỳ cách xa nhau.

### 3.2. Vì sao phải dùng cùng người được phân ngẫu nhiên?

Một người có thể **không nhận/không mở thông báo**, không thấy bất kỳ tin thuê nào phù hợp, hoặc không hoàn tất giao dịch. Họ vẫn thuộc **tập đã được phân treatment**. Nếu chỉ tính người có giao dịch:
- Mẫu số đã bị chọn theo **outcome bị treatment ảnh hưởng**.
- Chi phí từ người không mua bị bỏ qua.
- So với nhóm control theo ý định phân bổ sẽ không còn là ITT.

Trong marketplace, phải thêm rủi ro **cạnh tranh nguồn cung**: hành vi của treatment có thể ảnh hưởng tới control nếu hai nhóm cùng tìm một tài sản. Khi có interference, so sánh user-level randomization có thể không trả lời đúng “lợi ích của việc bật chương trình cho toàn thị trường”.

## 4. Bộ số chính: thử nghiệm giả định trên 2.000 người dùng

Bài dùng một thử nghiệm **giả định** với **1.000 người dùng control** và **1.000 người dùng treatment** được phân ngẫu nhiên trước ngày 01/11. Mỗi user có tối đa **một completed transaction trong mỗi kỳ** trong fixture này; ở hệ thống thật có thể nhiều giao dịch/người và cần aggregate tại user.

Mọi giao dịch hợp lệ:
- GMV trước voucher: **1.000.000 VND**.
- Platform revenue trước platform-funded discount: **200.000 VND**.
- Variable service cost: **40.000 VND**.
- Nếu treatment đặt giao dịch ở kỳ khuyến mại: voucher platform-funded **60.000 VND**.
- Không voucher ở control hoặc ở kỳ 1.

### 4.1. Quan sát theo arm × kỳ

| Arm | Người được gán | Giai đoạn | Giao dịch hợp lệ | Người giao dịch trong kỳ | Voucher/giao dịch |
| --- | ---: | --- | ---: | ---: | ---: |
| **Control** | 1.000 | **Kỳ 0 (sale)** | **240** | **240** | 0 |
| **Treatment** | 1.000 | **Kỳ 0 (sale)** | **300** | **300** | 60.000 VND |
| **Control** | 1.000 | **Kỳ 1 (sau sale)** | **210** | **210** | 0 |
| **Treatment** | 1.000 | **Kỳ 1 (sau sale)** | **180** | **180** | 0 |

Vì mỗi user không quá một giao dịch/kỳ, **transaction counts bằng unique transacting users** trong fixture. Khi dữ liệu có repeat orders trong cùng kỳ, phải báo **hai outcome riêng**; không nhầm tổng orders thành số khách mua.

### 4.2. Cơ cấu người quay lại trong hai kỳ

Để có thể thực hành về **returning users** mà không phải đoán, ví dụ còn quy định:

| Arm | Có giao dịch ở **cả hai kỳ** | Chỉ có kỳ 0 | Chỉ có kỳ 1 | Không giao dịch |
| --- | ---: | ---: | ---: | ---: |
| **Control** | **160** | **80** | **50** | **710** |
| **Treatment** | **150** | **150** | **30** | **670** |

Kiểm tra:
- Control kỳ 0: \(160+80=240\); kỳ 1: \(160+50=210\); tổng user: \(160+80+50+710=1.000\).
- Treatment kỳ 0: \(150+150=300\); kỳ 1: \(150+30=180\); tổng user: \(150+150+30+670=1.000\).

**Không dùng bảng này để kết luận “voucher làm những người đã mua kỳ 0 ít quay lại” chỉ từ 150/300 so 160/240**, vì “đã mua kỳ 0” là biến **sau randomization**. Phần 9 giải thích kỹ.

## 5. Tính tay: giao dịch và contribution trong kỳ khuyến mại

### 5.1. Hiệu ứng giao dịch kỳ 0

Treatment có 300 giao dịch, control có 240 giao dịch từ hai tập 1.000 user:

\[
r_{T,0}=\frac{300}{1.000}=30\%,
\qquad
r_{C,0}=\frac{240}{1.000}=24\%.
\]

\[
\widehat\tau_{orders,0}
=0{,}30-0{,}24
=\boxed{+0{,}06\text{ giao dịch/user}}.
\]

Với quy mô treatment 1.000 người:

\[
\widehat{\Delta Orders}_0
=(0{,}30-0{,}24)\times1.000
=\boxed{+60\text{ giao dịch}}.
\]

Tỷ lệ tăng tương đối so control là \(60/240=25\%\), nhưng cần **tách +6 điểm phần trăm tuyệt đối** khỏi **+25% tương đối**.

### 5.2. Contribution trên một giao dịch

Control và mọi giao dịch kỳ 1:

\[
CM_{regular}
=0{,}20-0{,}04
=\boxed{0{,}16\text{ triệu VND/giao dịch}}.
\]

Treatment kỳ 0:

\[
CM_{voucher}
=0{,}20-0{,}06-0{,}04
=\boxed{0{,}10\text{ triệu VND/giao dịch}}.
\]

**GMV một triệu không đồng nghĩa nền tảng thu một triệu**. Trong dữ liệu giả định, nền tảng giữ 20% trước trợ giá và chịu thêm discount/variable cost.

### 5.3. Contribution tổng của từng arm trong kỳ 0

| Thành phần | Control | Treatment |
| --- | ---: | ---: |
| Completed transactions | 240 | 300 |
| GMV, triệu VND | 240 | 300 |
| Platform revenue trước voucher | 48 | 60 |
| Platform-funded voucher | 0 | 18 |
| Variable service cost | 9,6 | 12 |
| **Contribution kỳ 0** | **38,4** | **30,0** |

Tính trực tiếp:

\[
CM_{C,0}=240(0{,}16)=\boxed{38{,}4\text{ triệu}}.
\]

\[
CM_{T,0}=300(0{,}10)=\boxed{30\text{ triệu}}.
\]

Hiệu ứng contribution tính trên cùng quần thể 1.000:

\[
\widehat{\Delta CM}_0
=30-38{,}4
=\boxed{-8{,}4\text{ triệu VND}}.
\]

**Tăng 60 giao dịch nhưng contribution giảm 8,4 triệu**: đây là sự khác nhau giữa **volume uplift** và **incremental economics**.

### 5.4. Phân rã contribution kỳ 0 để thấy tiền đi đâu

Nếu toàn bộ 300 giao dịch của treatment ở **mức không voucher**, contribution sẽ là:

\[
300(0{,}16)=48.
\]

Do voucher 60.000/giao dịch của treatment:

\[
VoucherCost=300(0{,}06)=18.
\]

\[
CM_{T,0}=48-18=30.
\]

Từ góc nhìn chênh lệch so control:

\[
\widehat{\Delta CM}_0
=\underbrace{(300-240)\times0{,}16}_{\text{margin từ volume tăng: }+9{,}6}
-\underbrace{300\times0{,}06}_{\text{voucher trả cho tất cả giao dịch T: }18}
=\boxed{-8{,}4}.
\]

Đây là **cầu nối số học trên fixture có cùng GMV và biến phí/giao dịch**; không phải bằng chứng rằng mỗi giao dịch “tăng thêm” có đúng 0,16 triệu margin, hay ta biết chính xác ai sẽ mua trong counterfactual. Điểm học thuật chính: nền tảng tài trợ voucher cho **300 giao dịch được ưu đãi**, không chỉ cho **60 giao dịch chênh lệch giữa nhóm**.

## 6. Theo dõi nhu cầu và contribution ở kỳ kế tiếp

### 6.1. Hiệu ứng giao dịch kỳ 1

Trong kỳ không còn voucher:

\[
r_{T,1}=\frac{180}{1.000}=18\%,
\qquad
r_{C,1}=\frac{210}{1.000}=21\%.
\]

\[
\widehat\tau_{orders,1}
=0{,}18-0{,}21
=\boxed{-0{,}03\text{ giao dịch/user}}.
\]

Quy đổi về 1.000 treatment users:

\[
\widehat{\Delta Orders}_1
=(0{,}18-0{,}21)\times1.000
=\boxed{-30\text{ giao dịch}}.
\]

Đây là **ước lượng chênh lệch kỳ sau trên cùng quần thể đã randomize**. Đừng viết “30 người bị lấy khỏi tương lai chắc chắn đã mua sớm”: cơ chế có thể là dịch chuyển nhu cầu, thay đổi stock, trải nghiệm, nguồn cung, hoặc ngẫu nhiên.

### 6.2. Contribution kỳ 1

Không arm nào có voucher trong kỳ 1, nên mỗi completed transaction tạo contribution 0,16 triệu theo giả định:

\[
CM_{C,1}=210(0{,}16)=\boxed{33{,}6}.
\]

\[
CM_{T,1}=180(0{,}16)=\boxed{28{,}8}.
\]

\[
\widehat{\Delta CM}_1
=28{,}8-33{,}6
=\boxed{-4{,}8\text{ triệu VND}}.
\]

Ngay cả khi campaign **không còn chi voucher ở kỳ 1**, đóng góp kỳ sau từ cohort treatment có thể thấp hơn. Nếu chỉ đo kỳ 0, doanh nghiệp có thể bỏ sót phần ảnh hưởng này.

### 6.3. Returning rate: đúng phép chia, sai suy luận có thể xảy ra

Trong số người đã mua **kỳ 0**:
- Treatment: **150/300 = 50%** cũng mua kỳ 1.
- Control: **160/240 ≈ 66,67%** cũng mua kỳ 1.

Hai tỷ lệ này **mô tả** lịch sử người đã mua kỳ 0 trong mỗi arm, nhưng **không phải hiệu ứng nhân quả của voucher lên xác suất quay lại của “những người đã mua”**. Treatment đã làm thay đổi thành phần người mua kỳ 0: một số người mua nhờ voucher vốn không mua ở control. **Conditioning on post-treatment purchase** phá so sánh từ randomization.

Outcome có thể đánh giá ITT tốt hơn là:

\[
P(\text{có giao dịch kỳ 1}\mid Z=1)
-
P(\text{có giao dịch kỳ 1}\mid Z=0)
=18\%-21\%=\boxed{-3\text{ pp}},
\]

vì denominator vẫn là **toàn bộ 1.000 người được gán** mỗi arm.


## 7. Kết quả cộng dồn: nhu cầu tăng nhưng contribution giảm

### 7.1. Tổng số giao dịch trong hai kỳ

| Chỉ số | Control | Treatment | Chênh Treatment − Control |
| --- | ---: | ---: | ---: |
| Giao dịch kỳ 0 | 240 | 300 | **+60** |
| Giao dịch kỳ 1 | 210 | 180 | **−30** |
| **Tổng giao dịch hai kỳ** | **450** | **480** | **+30** |
| **GMV hai kỳ, triệu VND** | **450** | **480** | **+30** |
| Người có giao dịch **ít nhất một kỳ** | **290** | **330** | **+40** |

Số người có ít nhất một giao dịch tính từ bảng phần 4:
- Control: \(160+80+50=\boxed{290}\).
- Treatment: \(150+150+30=\boxed{330}\).

**Tổng orders 480 không phải 480 người mua duy nhất** vì 150 treatment users có giao dịch ở cả hai kỳ. Hai outcome “transaction volume” và “unique purchasing users” không được dùng thay nhau.

Trên mỗi người được gán, hiệu ứng tổng giao dịch hai kỳ:

\[
\widehat\tau_{orders,0+1}
=\frac{480}{1.000}-\frac{450}{1.000}
=\boxed{+0{,}03\text{ giao dịch/user}}.
\]

Đây là **ước lượng điểm** trên cửa sổ hai kỳ; không bảo đảm tác động sẽ còn dương sau ba, sáu hoặc mười hai kỳ.

### 7.2. Cầu nối contribution cộng dồn

| Thành phần, triệu VND | Control | Treatment | Chênh |
| --- | ---: | ---: | ---: |
| Platform revenue trước voucher: 20% GMV | 90,0 | 96,0 | **+6,0** |
| Discount do nền tảng tài trợ | 0 | 18,0 | **−18,0** về contribution |
| Variable service cost | 18,0 | 19,2 | **−1,2** về contribution |
| **Contribution trước fixed campaign cost** | **72,0** | **58,8** | **−13,2** |
| Chi phí triển khai chương trình cố định | 0 | 2,0 | **−2,0** |
| **Contribution sau chi phí triển khai giả định** | **72,0** | **56,8** | **−15,2** |

Tính từ hai kỳ:

\[
CM_{C,\mathrm{2p}}=38{,}4+33{,}6=\boxed{72}.
\]

\[
CM_{T,\mathrm{2p}}=30+28{,}8=\boxed{58{,}8}.
\]

\[
\widehat{\Delta CM}_{\mathrm{2p}}
=58{,}8-72
=\boxed{-13{,}2\text{ triệu VND}}.
\]

Nếu **chi phí triển khai cố định chỉ phát sinh khi bật voucher** là 2 triệu:

\[
\widehat{\Delta CM}_{net}
=-13{,}2-2
=\boxed{-15{,}2\text{ triệu VND}}.
\]

**Bảng này không gọi 56,8 là “lợi nhuận ròng kế toán”**. Nó là contribution sau chi phí triển khai **trong phạm vi chi phí được quy định ở bài**, chưa trừ corporate overhead, depreciation, cost of capital hoặc các khoản ngoài contract.

### 7.3. Cầu nối chênh contribution bằng đơn vị tiền

\[
\underbrace{+30(0{,}20)}_{\text{revenue trên 30 orders tăng thêm}}
-\underbrace{18}_{\text{voucher}}
-\underbrace{30(0{,}04)}_{\text{biến phí cho orders tăng thêm}}
=\underbrace{-13{,}2}_{\text{incremental CM trước fixed cost}}.
\]

Đẳng thức này dựa vào **đơn giá, take rate và variable cost giống nhau ở mọi giao dịch hợp lệ**; nó là một **identity trên aggregate data**, không xác định được 30 giao dịch cụ thể nào là incremental. Nó cũng không chứng minh trong tương lai đơn giá/mix và chi phí sẽ giữ nguyên.

Có thể phân rã theo kỳ để phản ánh kết quả:
- Kỳ 0: **+60 orders**, regular contribution tương ứng +9,6, voucher expense −18 → **−8,4**.
- Kỳ 1: **−30 orders**, không voucher, regular contribution tương ứng −4,8 → **−4,8**.
- Cộng hai kỳ: **−13,2** trước chi phí triển khai, **−15,2** sau chi phí này.

### 7.4. Bình quân trên user được phân ngẫu nhiên

Tác động hai kỳ trước fixed cost:

\[
\frac{-13.200.000}{1.000}
=\boxed{-13.200\text{ VND/eligible treatment user}}.
\]

Sau fixed setup 2 triệu ở quy mô 1.000:

\[
\frac{-15.200.000}{1.000}
=\boxed{-15.200\text{ VND/user}}.
\]

Đây là cách diễn giải thuận tiện cho **quy mô treatment 1.000**. Khi mở rộng toàn thị trường, không được tự nhân lên nếu có saturation, giới hạn kho tài sản, thay đổi voucher uptake, chi phí khác theo quy mô hoặc network effects.

### 7.5. Điều gì xảy ra khi chiết khấu kỳ sau?

Nếu lấy discount factor cho kỳ 1 là \(\delta=0{,}98\), tiền ở kỳ sau có trọng số 0,98 so kỳ 0:

\[
\widehat{\Delta CM}^{discounted}_{net}
=-8{,}4+0{,}98(-4{,}8)-2
=\boxed{-15{,}104\text{ triệu VND}}.
\]

Horizon và discount factor phải được chọn theo bài toán kinh tế, không thay đổi sau khi nhìn kết quả để tạo ROI mong muốn.

## 8. Phân biệt kích cầu mới với chuyển nhu cầu từ tương lai

Khuyến mại có thể ảnh hưởng thời điểm và chất lượng giao dịch qua nhiều cơ chế. Dữ liệu về tổng lượng tăng/giảm **không tự phân rã được tất cả** cơ chế ấy.

### 8.1. Pull-forward: mua sớm hơn thay vì mua nhiều hơn

Một khách vốn định thuê cuối tháng có thể nhận voucher và đặt sớm hơn hai tuần. Khi đó:
- Kỳ 0 treatment có thêm một giao dịch so counterfactual.
- Kỳ 1 có thể giảm một giao dịch tương ứng.
- **Tổng nhu cầu qua cả hai kỳ có thể không đổi**, nhưng doanh nghiệp đã trợ giá cho giao dịch diễn ra sớm.

Trong bộ số chính, kỳ 0 **+60**, kỳ 1 **−30** gợi ý **khả năng có intertemporal substitution**, nhưng **không thể khẳng định 30 giao dịch cụ thể đã “bị kéo về”**. Một số chênh lệch có thể do sự khác biệt ngẫu nhiên, thay đổi available inventory hoặc các hiệu ứng hành vi khác.

### 8.2. Stockpiling và consumption smoothing

Với hàng hóa có thể tích trữ, khách có thể mua nhiều trong kỳ sale rồi giảm kỳ sau. Với nền tảng cho thuê:
- Một người có thể **đặt chuyến/tài sản trước** cho nhu cầu tương lai.
- Một số giao dịch đặt lịch ở kỳ 0 nhưng **được sử dụng** ở kỳ 1.
- Số booking được tạo và số lần **dịch vụ thực hiện** khác nhau.
- Nếu tài sản thuê có thể thay thế, khách có thể chuyển thời điểm đặt, không thay đổi tổng nhu cầu ở horizon dài.

Vì vậy cần định nghĩa outcome theo **booking_created_at**, **rental_start_at**, **completed_at**, hoặc **payment_settled_at** tùy câu hỏi. Trong bài, outcome là **completed rental transactions theo kỳ hoàn tất**; không trộn với ngày tạo mã.

### 8.3. Habit formation và khám phá giá trị

Một chương trình có thể giúp khách mới khám phá sản phẩm và sau đó quay lại nhiều lần dù không còn giảm giá. Khi đó:
- Kỳ 0 tăng.
- Kỳ 1 hoặc các kỳ xa hơn có thể tăng.
- Contribution có thể đủ bù voucher và chi phí thu hút.

Nhưng không thể kết luận **habit formation** chỉ từ một vài người đã dùng mã rồi quay lại. Cần kiểm tra **returning outcome trên toàn bộ nhóm được randomize**, hoặc một thiết kế riêng để xác định cơ chế, và thời gian theo dõi đủ dài.

### 8.4. Cannibalization và price anchoring

Khách vốn sẵn sàng mua giá thường có thể chờ voucher hoặc dùng voucher cho một giao dịch sẽ xảy ra dù không có khuyến mại. Điều này làm **doanh thu trên mỗi giao dịch thực** giảm. Nếu khách học rằng tháng nào cũng có mã, họ có thể trì hoãn giao dịch sang kỳ sale kế tiếp, khiến nhu cầu nền suy yếu.

Cần theo dõi:
- Regular-price bookings sau campaign.
- Người giao dịch mới so người vốn mua thường xuyên.
- Mức độ lặp lại hành vi chờ giảm giá.
- Voucher stacking và khả năng gian lận.
- Support issues, refund và mức hài lòng của người thuê/chủ tài sản.

**Không dùng tỷ lệ khách redeem cao làm bằng chứng voucher đã “mở khóa nhu cầu mới”.**

### 8.5. Phân tích chuỗi thời gian theo ngày tuổi

Thay vì chỉ hai tổng 14 ngày, có thể vẽ chênh lệch treatment−control theo từng ngày kể từ randomization:
- Trong thời hạn voucher.
- Các ngày ngay sau hết hạn.
- Những ngày giữa tháng khi thường có chu kỳ nhu cầu.
- Ngày đến hạn gia hạn/hết hợp đồng.
- Một hoặc hai chu kỳ giao dịch sau.

Chọn trước **primary horizon** để tránh nhìn nhiều mốc rồi chọn kỳ cho kết quả đẹp. Time series là công cụ chẩn đoán cơ chế, không thay thế thiết kế đối chứng.

## 9. Attribution voucher khác incremental impact

Một mã giảm giá thường có báo cáo nội bộ như:
- 300 lần redemption.
- 300 giao dịch có mã.
- GMV từ đơn có mã =300 triệu.
- Số người “đến từ chương trình” =300.

Đây là thông tin **quy gán theo sử dụng khuyến mại**, không phải **tác động tăng thêm**.

### 9.1. Một người dùng mã không phải một khách chỉ mua vì mã

Trong ví dụ, có **300 giao dịch treatment trong kỳ khuyến mại**, nhưng control cũng có **240** giao dịch ở 1.000 người tương đương. Chênh lệch quan sát có đối chứng là **+60**, không phải +300.

Không biết chính xác **trong 300 người treatment nào** là người “chỉ mua vì voucher”, vì với mỗi người, kết quả counterfactual không quan sát được. Một thí nghiệm ngẫu nhiên giúp ước lượng **hiệu ứng trung bình**; nó không gán nhãn người “incremental chắc chắn” ở cấp cá nhân.

### 9.2. Coupon redemptions tạo selection bias

Nếu chỉ so:
- Nhóm **đã redeem mã**.
- Nhóm **không redeem mã**.

hai nhóm khác nhau ở nhu cầu, nhận thông báo, khả năng thanh toán, cơ hội có tài sản phù hợp và ý định mua. Hơn nữa, **redemption chỉ có thể xảy ra sau khi treatment được gán**, vì vậy điều kiện hóa theo redemption có thể gây selection/collider bias.

**ITT** so tất cả những người **được phân mã** với tất cả người **không được phân mã**, kể cả người không mua.

### 9.3. ITT, treatment-on-treated và tác động trên người dùng mã

Nếu một phần treatment users không nhận/thấy/đủ điều kiện redeem vì vấn đề delivery, ITT vẫn đo **tác động của chính sách gửi voucher theo cách triển khai thật**. Nếu muốn ước lượng effect của **thực sự tiếp xúc/nhận ưu đãi**, cần cơ chế compliance và giả định bổ sung (ví dụ instrumental variable/LATE trong điều kiện thích hợp).

Không lấy:

\[
\frac{\text{Orders của redeemers}}
{\text{Số redeemers}}
\]

rồi gọi là tác động treatment-on-treated. Tỷ lệ ấy chỉ mô tả giao dịch của những người đã được chọn theo hành vi sau treatment.

### 9.4. Quy gán đa kênh cũng không phải nhân quả khuyến mại

Một người có thể:
1. Thấy quảng cáo Search.
2. Nhận email voucher.
3. Dùng voucher trong app.
4. Thanh toán.

Hệ thống last-touch có thể gán conversion cho email, marketing attribution có thể gán Search, redemption report gán voucher. Các báo cáo này **chia credit theo những quy tắc khác nhau**; không có cái nào tự trả lời **bao nhiêu giao dịch/margin sẽ không tồn tại nếu bỏ khuyến mại**.

Để đo causal effect của voucher, cần **đối chứng không voucher phù hợp**, trong khi những channel/creative khác được cân bằng hoặc kiểm soát theo thiết kế.

## 10. Thiết kế randomization, đơn vị đo và ITT

### 10.1. Chọn người đủ điều kiện trước khi biết outcome

Ví dụ doanh nghiệp có thể chọn:
- Người dùng có thể đặt tài sản ở một danh sách địa bàn đủ nguồn cung.
- Không phải test/bot, không có đang thực thi chính sách loại trừ, không bị chargeback block.
- Có consent và quyền sử dụng offer theo chính sách.
- Chưa được nhận voucher chồng lấn làm nhiễu.
- Có lịch sử cần thiết để phân tầng theo **biến trước randomization**.

Sau khi lập **eligible population**, randomize họ vào \(Z=0,1\), rồi cố định assignment.

**Không loại** những người không mở email hoặc không bấm mã **sau** khi randomize. Những người ấy góp **0 orders và 0 contribution** nếu không có giao dịch, vẫn phải ở denominator ITT.

### 10.2. Randomization theo user hay theo cụm?

User-level là đơn giản nếu:
- Mỗi user độc lập tương đối trong cơ hội giao dịch.
- Không có mã được chia sẻ rộng.
- Inventory/supply không bị crowding giữa hai arm.
- Không có thuật toán giá hoặc marketplace ranking khiến treatment ảnh hưởng control đáng kể.

Trong marketplace nguồn cung khan hiếm, **hai nhóm cùng tranh tài sản** làm giả định không interference yếu đi. Có thể thử:
- **Cluster randomization theo địa bàn/đối tác** đủ cách ly, khi có nhiều cụm.
- **Geo experiment** với thị trường tương đồng, phân tầng trước randomization.
- **Switchback** theo khung thời gian khi carryover được xử lý và không làm mất cân bằng lịch/mùa vụ.
- Thiết kế **two-sided marketplace experiments** phù hợp nếu cả người thuê và chủ tài sản cùng chịu ảnh hưởng.

**Không tự xem một thử nghiệm user-level là hoàn hảo** nếu voucher làm chủ tài sản phản hồi chậm hơn với control vì quá tải.

### 10.3. Sample ratio mismatch (SRM)

Nếu phân phối 50:50 dự kiến nhưng logs có 1.000 control và 850 treatment vì delivery/identity bugs, cần kiểm tra:
- Assignment population gốc, không dùng “users exposed” làm denominator.
- Logging/experiment joins.
- Loại user hậu kỳ và eligibility thay đổi.
- Randomization có đúng tỷ lệ/quy tắc không.

SRM là **tín hiệu QA cần điều tra**, không phải một loại bias có thể chữa bằng cách scale thủ công 850 lên 1.000 rồi tiếp tục như bình thường.

### 10.4. Clustered standard errors

Một người có nhiều giao dịch và repeated measurements qua hai kỳ. Nếu phân tích ở grain **order-row**, nhiều dòng của cùng user thường **không độc lập**, nên SE naïve có thể bị thu nhỏ giả. Trong user-level randomization:
- Aggregate về **một dòng/user** với total orders, margin mỗi kỳ.
- Tính ITT theo user.
- Với nhiều đơn vị liên quan hoặc randomization theo vùng, phải dùng variance estimator phù hợp **cấp randomize/cấp dependence**.

Không dùng hàng nghìn order lines như hàng nghìn observations độc lập cho kiểm định tác động lên người dùng.

## 11. Độ bất định thống kê: chênh lệch điểm chưa phải bằng chứng chắc chắn

Trong ví dụ, hai arm có 1.000 user và **mỗi user có 0 hoặc 1 giao dịch trong mỗi kỳ**. Có thể minh họa gần đúng standard error của chênh tỷ lệ giữa hai arm ở **một kỳ**:

\[
SE(\hat p_T-\hat p_C)
\approx
\sqrt{\frac{\hat p_T(1-\hat p_T)}{n_T}
+\frac{\hat p_C(1-\hat p_C)}{n_C}}.
\]

### 11.1. Kỳ 0: tăng 6 điểm phần trăm

\[
\hat p_T=0{,}30,\quad
\hat p_C=0{,}24,\quad
n_T=n_C=1.000.
\]

\[
SE_0
=\sqrt{\frac{0{,}3(0{,}7)}{1.000}
+\frac{0{,}24(0{,}76)}{1.000}}
\approx\boxed{0{,}01981}.
\]

Một khoảng 95% Wald **minh họa**, làm tròn:

\[
0{,}06\pm1{,}96(0{,}01981)
\approx
\boxed{[0{,}0212;\ 0{,}0988]}.
\]

Tức khoảng **+2,12 đến +9,88 điểm phần trăm** dưới giả định xấp xỉ hai mẫu user độc lập, randomization hợp lệ và không interference đáng kể. Bài không dùng nó như bảo đảm thống kê production.

### 11.2. Kỳ 1: giảm 3 điểm phần trăm

\[
\hat p_T=0{,}18,\quad
\hat p_C=0{,}21.
\]

\[
SE_1
=\sqrt{\frac{0{,}18(0{,}82)}{1.000}
+\frac{0{,}21(0{,}79)}{1.000}}
\approx\boxed{0{,}01771}.
\]

\[
-0{,}03\pm1{,}96(0{,}01771)
\approx
\boxed{[-0{,}0647;\ 0{,}0047]}.
\]

Khoảng 95% minh họa **bao gồm 0**, vì vậy chưa thể nói chắc nhu cầu kỳ sau giảm ở mức hai phía 5% chỉ từ outcome này. **Chênh lệch điểm −30 transactions** là quan sát của fixture, nhưng hướng hiệu ứng tương lai trong quần thể rộng hơn còn bất định.

### 11.3. Tổng contribution hai kỳ: không lấy hai SE độc lập rồi cộng

Cùng user có thể mua ở cả hai kỳ; outcomes **tương quan trong user**. Muốn ước lượng độ bất định của **tổng CM hai kỳ**, nên:
- Lập **một dòng/user** gồm \(CM_{i,0}+CM_{i,1}\).
- So mean user-level total CM giữa hai arm.
- Dùng randomization inference/robust variance phù hợp hoặc bootstrap **theo user** trong từng arm khi assumptions cho phép.
- Nếu randomize theo geo/cluster, resample/ước lượng variance **theo cluster** thay vì theo người độc lập.

Không lấy standard error của volume kỳ 0 để suy biên độ chắc chắn của contribution kỳ 0, vì **trợ giá, order value, costs và covariance** cũng góp biến thiên. Không cộng hai confidence intervals của từng kỳ như thể các kết quả độc lập hoàn toàn.

### 11.4. Primary outcome và multiple comparisons

Nếu nghiên cứu đồng thời:
- Transactions kỳ 0.
- Transactions kỳ 1.
- GMV.
- Contribution.
- Revenue.
- Unique buyers.
- Churn.
- Supplier response rate.
- Nhiều segments và nhiều horizons.

thì khả năng tìm một outcome “đẹp” ngẫu nhiên tăng. Nên:
- Chốt **primary economic outcome** và **primary horizon** trước experiment.
- Quy định **guardrails**, chẳng hạn supplier SLA, cancellations, fraud, margin.
- Lưu đầy đủ các kết quả, không chỉ báo phần có ý nghĩa.
- Cân nhắc điều chỉnh multiple testing hoặc nhãn exploratory khi phù hợp.

Một chương trình có thể có **transaction lift đáng tin** nhưng vẫn **không đạt economic decision threshold** vì contribution âm; significance về số giao dịch không thay thế magnitude và economics.

## 12. Marketplace interference: tác động với toàn thị trường có thể khác A/B theo user

Một thị trường cho thuê có **nguồn cung hạn chế**:
- Nhiều khách dùng voucher có thể giành cùng một listing.
- Chủ tài sản phản hồi chậm hơn khi lượng requests tăng.
- Control users có thể mất cơ hội thuê vì listing đã được treatment users đặt.
- Giá hoặc ranking algorithm có thể phản ứng với demand surge.
- Một owner phục vụ nhiều địa bàn có thể làm spillover xuyên cụm.

Nếu treatment làm **control outcome giảm**, so sánh treatment−control có thể **phóng đại tác động khi rollout toàn bộ**: một phần “uplift” của treatment đến từ **dịch chuyển cơ hội từ control**. Nếu treatment tạo social spillover tăng nhu cầu cho control, chênh lệch lại có thể **đánh giá thấp** một phần tác động. Hướng bias tùy cơ chế.

### 12.1. Đặt estimand theo mức triển khai

Hai câu hỏi khác:
- **Tác động của việc cấp voucher cho một người trong thị trường đang có 50% người được cấp**.
- **Tác động khi cấp voucher cho 100% thị trường, so với không cấp cho ai**.

Hai estimands có thể khác nhau do supply equilibrium, giá, cạnh tranh và spillover. Cần thiết kế tương ứng với **policy rollout**, không chỉ thuận tiện cho randomize.

### 12.2. Guardrails hai phía marketplace

Với khuyến mại thu hút renters, nên nhìn cả:
- **Renter:** completed rentals, cancellations, refunds, support, repeat demand, giá cuối cùng.
- **Supplier/host:** response time, acceptance, occupancy, revenue, cancellation burden, complaints.
- **Platform:** take rate, contribution, fraud, voucher abuse, payment risk và cost vận hành.
- **Market health:** inventory availability, quality match, cạnh tranh/khan hiếm và geographic spillovers.

Chương trình tăng lượng requests nhưng làm **tỷ lệ hoàn tất và trải nghiệm đối tác suy yếu** có thể không tạo giá trị bền vững. Đừng tối ưu một phía mà quên phía còn lại.


## 13. Đọc heterogeneity mà không chọn nhóm theo kết quả

Một ưu đãi có thể tác động rất khác lên người dùng mới, người đã mua thường xuyên, khách ở vùng thiếu nguồn cung hoặc khách có nhu cầu theo mùa. Tuy nhiên, phân nhóm sai thời điểm có thể phá khả năng so sánh nhân quả của experiment.

### 13.1. Segment phải được xác định trước randomization

Các biến phân nhóm có thể là:
- Khách **chưa từng thuê** so với khách từng thuê trước ngày bắt đầu.
- Số phiên tìm kiếm trong 30 ngày **trước** khuyến mại.
- Địa bàn/quận, nhóm giá hoặc loại tài sản có nhu cầu **trước** exposure.
- Nhóm acquisition channel đã đo trước experiment.
- Account tenure, membership tier đã có trước kỳ.

Không tạo nhóm “người đã sử dụng mã” rồi nói **voucher đặc biệt hiệu quả trong nhóm sử dụng mã**. Đây là biến chọn sau treatment, không phải phân tầng ngẫu nhiên ban đầu.

### 13.2. Đo heterogeneity bằng hiệu ứng trong từng segment

Với segment \(g\) được chốt trước randomization:

\[
\widehat\tau_{CM,g}
=
\overline{CM}_{T,g}
-
\overline{CM}_{C,g}.
\]

Cùng định nghĩa cho nhu cầu kỳ 1:

\[
\widehat\tau_{demand,1,g}
=
\overline{Orders}_{T,1,g}
-
\overline{Orders}_{C,1,g}.
\]

Chênh lệch giữa hai hiệu ứng segment là **interaction** cần kiểm tra; không kết luận “chỉ hiệu quả ở segment A” chỉ vì A có p-value nhỏ hơn 0,05 còn B lớn hơn 0,05. Cần đủ power, giới hạn multiple comparisons và thiết kế trước nếu dùng làm quyết định.

### 13.3. Một nhóm có volume lift cao chưa chắc có uplift margin cao

Giả sử một nhóm rất nhạy giá tạo thêm nhiều giao dịch khi có voucher, nhưng:
- Rất nhiều người trong treatment được trợ giá dù vốn sẽ mua.
- GMV của họ thấp và take rate nhỏ.
- Khách thường hủy hoặc gây tăng support costs.
- Lượng giao dịch mới thay thế giao dịch tương lai.

Khi đó order uplift có thể dương nhưng contribution uplift âm. Với nhóm khác, ít giao dịch mới nhưng giá trị/order cao và retention tăng, contribution hai kỳ có thể dương. **Đơn vị ra quyết định là incremental contribution và customer value, không chỉ redemption rate.**

### 13.4. Tập trung vào opportunity cost và chất lượng

Nếu tài sản có số chỗ/đêm giới hạn, một booking giảm giá có thể **thay thế** một booking giá thường của người khác. Chi phí cơ hội này có thể không được ghi trực tiếp vào biến phí \(40.000\) VND trong fixture. Nên xem:
- Occupancy theo inventory unit/time.
- Tỷ lệ mất giao dịch full-price.
- Giá trị ròng trên một đêm/booking capacity.
- Supplier commission split và chất lượng đối tác.
- Cancellations, dispute, fraud và refund cost.
- Các khu vực/tài sản bị crowding.

Cần tách **khách hàng mới thật** với **chỉ dịch chuyển đơn đặt cùng nguồn cung**. Một thử nghiệm có đối chứng tốt nên đo cả supply-level outcomes khi thị trường có thể bị giới hạn.

## 14. Cửa sổ theo dõi, chi phí và dữ liệu cần tính cùng nhịp

### 14.1. Chọn mốc thời gian theo cơ chế kinh doanh

Trong ví dụ:
- 01–14/11/2026: kỳ 0, voucher còn hiệu lực.
- 15–28/11/2026: kỳ 1, theo dõi ngay sau voucher.
- Kỳ sau nữa có thể cần quan sát thêm nếu chu kỳ thuê dài.

Đây là cửa sổ **theo lịch** có độ dài bằng nhau. Nếu người dùng được randomize ở các ngày khác nhau, cần phân biệt **ngày tuổi từ randomization** với calendar weeks để mỗi người có follow-up tương đương.

Không gọi 14 ngày follow-up là “retention dài hạn” khi một lần thuê nhà có chu kỳ nhu cầu hàng tháng hoặc hàng năm. Kết luận phải giới hạn vào **horizon đã quan sát**.

### 14.2. Transaction finality và order status

Đếm completed transactions khác:
- Click nút “Đặt ngay”.
- Tạo booking request.
- Thanh toán đang chờ.
- Đặt chỗ đã thanh toán nhưng sau đó hủy/hoàn.
- Hoàn tất hợp đồng thuê thật.

Một chương trình có thể tăng requests nhưng không tăng completed rentals do inventory hoặc host acceptance. Bảng outcome nên có:
- `order_id` canonical, `user_id`, `listing_id`, `completed_at`.
- `status_final` và chính sách late cancel/refund.
- `gmv_before_platform_coupon`, take rate và platform revenue thực.
- `platform_coupon_cost` tách khỏi supplier-funded discount.
- `payment_processing_cost`, expected fraud/support variable costs.
- `experiment_assignment` có timestamp và version trước outcome.
- Phân biệt voucher **issued** và **redeemed**.
- Thời điểm cuối kỳ và **as-of** cho data finality.

Nếu rental transaction được hoàn tất 28/11 nhưng refund ngày 05/12, cần policy về **restate đóng góp cuối kỳ**; không coi giao dịch đã hoàn tất là vĩnh viễn không thể reverse.

### 14.3. Multiple vouchers và campaign contamination

Một user có thể nhận mã from acquisition, mã hỗ trợ customer service hoặc mã từ đối tác. Nếu treatment được phép stacking mà control không được, treatment đang đo **chính sách phức hợp**, không chỉ hiệu ứng voucher 60.000 đồng.

Cần ghi:
- Mã nào được ưu tiên.
- Có thể stack không.
- Voucher platform-funded vs partner-funded.
- Cap theo người/đơn.
- Fraud rules.
- Khuyến mại khác đồng thời ảnh hưởng hai arm.
- Có exposure leakage từ treatment sang control không.

Nếu chỉ một kênh/địa bàn có thêm chiến dịch ngoài experiment, so sánh không còn cô lập effect của promotion đang đánh giá.

### 14.4. Quy tắc nhận người và missing outcome

Khi đã randomize 1.000 user mỗi arm:
- Không loại người ít hoạt động vì họ không có events kỳ sau; nếu tracking đã đủ, outcome là **0**.
- Người bị **mất dữ liệu do ingestion** không tự được gán 0 nếu source chưa hoàn chỉnh.
- Những người rời app vẫn có trong ITT; nếu có nguồn trả phí offline/cross-device, cần chính sách identity.
- Nếu user được randomize 28/11 và chỉ quan sát đến 29/11, họ chưa có đủ 14 ngày kỳ sau; không dùng như “không quay lại”.

**Right censoring** và missing data là hai vấn đề khác nhau: một người **chưa đủ thời gian theo dõi** khác một người **đã đủ thời gian nhưng sự kiện không được ghi**.

## 15. Khi không randomize được: Difference-in-Differences có điều kiện

Nếu campaign đã chạy toàn vùng mà không có nhóm random control, một hướng có thể cân nhắc là **Difference-in-Differences (DiD)** với vùng/nhóm không chạy khuyến mại làm đối chứng, **chỉ khi có lý do vững cho giả định xu hướng song song** và các rủi ro khác được xử lý.

### 15.1. Ví dụ DiD độc lập

*Đây là một bài số mới, **không** dùng đơn vị và số liệu từ thử nghiệm 1.000 user mỗi arm. Outcome là **nghìn VND contribution mỗi user đủ điều kiện** theo kỳ.*

| Nhóm | Trước campaign | Sau campaign | Thay đổi |
| --- | ---: | ---: | ---: |
| **Vùng có khuyến mại** | 70 | 90 | **+20** |
| **Vùng không có khuyến mại** | 75 | 80 | **+5** |

DiD:

\[
\widehat\tau_{DiD}
=
(90-70)-(80-75)
=
20-5
=
\boxed{+15\text{ nghìn VND/user}}.
\]

Không phải lấy **90−80=+10** làm tác động: vùng treatment đã có mức baseline khác control. Nhưng cũng **không mặc định +15 là nhân quả** nếu vùng treatment được chọn vì nhu cầu đang tăng nhanh hơn từ trước.

### 15.2. Những giả định và nguy cơ

Một DiD quan sát thường cần:
- **Parallel trends** của outcome tiềm năng nếu không treatment, có điều chỉnh phù hợp theo thiết kế.
- Không có **anticipation** khiến khách đổi hành vi trước khi voucher phát hành.
- Composition/eligibility và cách đo contribution nhất quán qua thời gian.
- Không có treatment spillover từ vùng promotion sang control.
- Không có biến cố đồng thời chỉ ảnh hưởng một vùng, như đợt cung cấp inventory lớn hoặc thay đổi giá.
- Thời điểm đo, refund-finality và currency/cost policy giống nhau.
- Quy tắc xác định treated/control không dựa trên outcome sau khuyến mại.

Kiểm tra **nhiều kỳ trước** để xem pretrends, placebo tests và tác động các biến nền có thể tăng độ tin cậy, nhưng không **chứng minh chắc chắn** parallel trends trong thế giới counterfactual.

### 15.3. Event study để theo dõi kỳ sau

Nếu có nhiều tháng/tuần quan sát trước và sau, một event-study phù hợp có thể trình bày:
- Các hệ số lead trước treatment để kiểm tra dấu hiệu khác biệt trước can thiệp.
- Hiệu ứng quanh kỳ 0 khi voucher đang hiệu lực.
- Hiệu ứng các kỳ 1,2,3... sau kết thúc voucher.
- Độ bất định và possible seasonality.
- Kỳ dài hạn để đánh giá pull-forward/habit formation.

Không **chọn kỳ 2 vì đẹp** rồi bỏ kỳ 1 âm. Nếu có **staggered adoption** theo nhiều vùng, estimator DiD hai chiều cố định (TWFE) đơn giản có thể có vấn đề khi treatment effects khác nhau theo cohort/time; nên dùng thiết kế và estimator phù hợp thay vì tự tin coi một hệ số là hiệu ứng chung.

### 15.4. Interrupted time series không thay đối chứng một cách tự động

Một biểu đồ “trước khuyến mại 100 đơn/ngày, trong khuyến mại 140, sau đó 90” có thể bị nhiễu bởi:
- Chu kỳ cuối tuần, lễ, ngày trả lương hoặc thời tiết.
- Marketing và nguồn cung thay đổi cùng lúc.
- Đơn đặt từ chiến dịch trước tới kỳ này.
- Holiday seasonality.
- Regression to the mean.
- Tạm ngừng tracking trong một phần thời gian.

Interrupted time series có thể hữu ích khi có nhiều kỳ và mô hình hóa xu hướng/seasonality phù hợp, nhưng vẫn phụ thuộc giả định **không có biến cố đồng thời**. Nếu có đối chứng hợp lệ, việc kết hợp comparative ITS/DiD thường mạnh hơn before/after đơn thuần.

## 16. Data contract và cách dựng bảng một dòng/user

### 16.1. Những bảng nguồn cần được hiểu rõ

| Nguồn | Grain chuẩn | Trường trọng yếu | Rủi ro QA |
| --- | --- | --- | --- |
| **Experiment assignment** | Một dòng/user/experiment | `user_id`, `arm`, `assigned_at`, `experiment_version` | Duplicate assignment, SRM |
| **Voucher issuance** | Một dòng/voucher issuance | `coupon_id`, `user_id`, `issued_at` | Issued ≠ seen/redeemed |
| **Voucher redemption** | Một dòng/redemption business event | `coupon_id`, `order_id`, `platform_funded_amount` | Retry/stacking, cost double count |
| **Orders** | Một dòng/canonical completed order | `order_id`, `user_id`, `completed_at`, `final_status` | Refund/duplicates/invalid |
| **Platform revenue** | Một dòng/order/revenue contract | `take_rate_revenue`, `revenue_version` | GMV nhầm revenue, refund |
| **Variable cost** | Một dòng/order/cost category | `payment_fee`, `support_cost`, `fraud_cost` | Missing costs, fanout |
| **Campaign fixed cost** | Một dòng/cost item/campaign | `source_cost_id`, `amount`, `currency` | Ad spend vs voucher duplicate |
| **Inventory/supplier** | Một dòng/listing-slot hoặc partner/time | `availability`, `response_time` | Interference, mất supply |
| **Metric metadata** | Một dòng/definition version | `time_window`, `as_of`, `status_policy` | Drift theo kỳ |

Phải giữ **đúng grain** trước khi JOIN. Một order có ba cost lines và hai voucher events sẽ tạo \(3\times2=6\) dòng nếu JOIN raw events trực tiếp; khi đó **doanh thu và chi phí bị nhân sai**.

### 16.2. Quy trình dựng user-level outcome

1. Chốt danh sách **eligible users** trước campaign.
2. Gán arm ngẫu nhiên và lưu immutable assignment.
3. Chuẩn hóa/dedup orders trên **business order_id**, xác nhận completed và refund-finality.
4. Chuẩn hóa platform revenue và voucher platform-funded **một lần/order**, không trừ ưu đãi hai lần.
5. Aggregate variable costs lên một dòng/order.
6. Gắn ngày completed vào kỳ 0 hay kỳ 1 theo khoảng **nửa mở** và timezone.
7. Aggregate orders, GMV, revenue, voucher và variable cost **một dòng/user/period**.
8. LEFT JOIN vào **tất cả users đã randomize**, gán 0 khi nguồn kỳ đã hoàn chỉnh và thật sự không có hoạt động.
9. Pivot thành **một dòng/user** với \(orders_0, orders_1, CM_0, CM_1\).
10. So mean user-level giữa arms; báo số user, totals, CI và guardrails.
11. Trừ fixed campaign cost **ở mức quyết định** và không lặp nó trong chi phí voucher/order.
12. Lưu `as_of`, query/version và đối soát tổng với Finance trước khi công bố.

### 16.3. Mẫu số phải là assignment, không phải bảng orders

Sai lệch thường gặp:

~~~sql
-- CÁCH SAI CHO ITT: chỉ lấy người có giao dịch kỳ 0.
SELECT arm, AVG(contribution)
FROM campaign_orders
WHERE period = 0
GROUP BY arm;
~~~

Query này loại user không mua và so contribution **trên những người đã mua**, là biến chịu ảnh hưởng của treatment.

Hướng đúng:

~~~sql
-- Khung nguyên tắc, cần có nguồn assignment/outcomes đã QA.
SELECT
  a.arm,
  COUNT(*) AS randomized_users,
  AVG(COALESCE(o.contribution_period0, 0)) AS cm_per_user_p0,
  AVG(COALESCE(o.contribution_period1, 0)) AS cm_per_user_p1
FROM experiment_assignments a
LEFT JOIN user_level_outcomes o
  ON o.user_id = a.user_id
 AND o.experiment_id = a.experiment_id
WHERE a.experiment_id = 'PROMO_EXAMPLE'
GROUP BY a.arm;
~~~

**Chỉ COALESCE 0 sau khi đã xác nhận outcome table hoàn chỉnh**. Không để missing tracking hoặc user có follow-up chưa đủ trở thành false zero. Phần tiếp theo viết một ví dụ SQL **tự chứa** tạo đủ 2.000 rows để người học thực hành không cần bảng production.


## 17. SQL PostgreSQL tự chứa: hai arm, hai kỳ và cầu nối lợi nhuận

Đoạn SQL dưới đây **tạo 2.000 user giả định ngay trong `generate_series`**, sau đó tạo cờ giao dịch kỳ 0/1 và contribution. Các số ID được chọn **để tạo đúng bộ đếm mô phỏng** ở phần 4; **đây không phải thuật toán randomization**, và không được dùng lựa chọn ID như quy trình thực tế để gán voucher.

- Control: ID 1–240 mua kỳ 0; ID 1–160 và 241–290 mua kỳ 1.
- Treatment: ID 1–300 mua kỳ 0; ID 1–150 và 301–330 mua kỳ 1.
- Mọi ID từ 1 đến 1.000 trong mỗi arm vẫn có mặt ở denominator, kể cả người không mua.
- Contribution dùng **triệu VND** theo phí và voucher đã chốt.

~~~sql
-- PostgreSQL; hoàn toàn là dữ liệu giả định.
-- Các user IDs được tạo để khớp bảng đếm, KHÔNG phải
-- thiết kế randomization trên hệ thống thật.
WITH
assigned AS (
    SELECT
        'control'::text AS arm,
        g::integer AS user_number
    FROM generate_series(1, 1000) AS g

    UNION ALL

    SELECT
        'treatment'::text AS arm,
        g::integer AS user_number
    FROM generate_series(1, 1000) AS g
),
outcomes AS (
    SELECT
        arm,
        user_number,
        CASE
          WHEN arm = 'control' AND user_number <= 240
            THEN 1
          WHEN arm = 'treatment' AND user_number <= 300
            THEN 1
          ELSE 0
        END AS orders_promo,
        CASE
          WHEN arm = 'control'
               AND (
                   user_number <= 160
                   OR user_number BETWEEN 241 AND 290
               )
            THEN 1
          WHEN arm = 'treatment'
               AND (
                   user_number <= 150
                   OR user_number BETWEEN 301 AND 330
               )
            THEN 1
          ELSE 0
        END AS orders_next
    FROM assigned
),
per_user AS (
    SELECT
      arm,
      user_number,
      orders_promo,
      orders_next,

      -- 20% take rate trên 1 triệu GMV = 0,20 triệu.
      orders_promo * 0.20::numeric AS revenue_promo,
      orders_next * 0.20::numeric AS revenue_next,

      CASE
        WHEN arm = 'treatment'
          THEN orders_promo * 0.06::numeric
        ELSE 0::numeric
      END AS platform_coupon_cost,

      (orders_promo + orders_next)
        * 0.04::numeric AS variable_cost_total,

      CASE
        WHEN arm = 'treatment'
          THEN orders_promo * 0.10::numeric
        ELSE orders_promo * 0.16::numeric
      END AS cm_promo,

      orders_next * 0.16::numeric AS cm_next,

      CASE
        WHEN orders_promo = 1 AND orders_next = 1
          THEN 1
        ELSE 0
      END AS bought_both,

      CASE
        WHEN orders_promo = 1 OR orders_next = 1
          THEN 1
        ELSE 0
      END AS bought_either
    FROM outcomes
),
by_arm AS (
    SELECT
      arm,
      COUNT(*) AS randomized_users,
      SUM(orders_promo) AS orders_promo,
      SUM(orders_next) AS orders_next,
      SUM(bought_both) AS users_both_periods,
      SUM(bought_either) AS users_either_period,
      SUM(revenue_promo + revenue_next) AS platform_revenue,
      SUM(platform_coupon_cost) AS coupon_cost,
      SUM(variable_cost_total) AS variable_cost,
      SUM(cm_promo) AS cm_promo,
      SUM(cm_next) AS cm_next,
      SUM(cm_promo + cm_next) AS cm_total
    FROM per_user
    GROUP BY arm
)
SELECT
  t.randomized_users AS n_treatment,
  c.randomized_users AS n_control,

  t.orders_promo AS treatment_promo_orders,
  c.orders_promo AS control_promo_orders,
  t.orders_promo - c.orders_promo AS delta_orders_promo,

  t.orders_next AS treatment_next_orders,
  c.orders_next AS control_next_orders,
  t.orders_next - c.orders_next AS delta_orders_next,

  t.users_either_period AS treatment_unique_buyers,
  c.users_either_period AS control_unique_buyers,

  t.coupon_cost AS treatment_coupon_cost,
  t.cm_promo AS treatment_cm_promo,
  c.cm_promo AS control_cm_promo,
  t.cm_next AS treatment_cm_next,
  c.cm_next AS control_cm_next,

  t.cm_total AS treatment_total_cm,
  c.cm_total AS control_total_cm,
  t.cm_total - c.cm_total AS delta_cm_before_fixed,

  t.cm_total - c.cm_total - 2::numeric
    AS delta_cm_after_fixed
FROM by_arm t
CROSS JOIN by_arm c
WHERE t.arm = 'treatment'
  AND c.arm = 'control';
~~~

**Đầu ra dự kiến** (triệu VND đối với chi phí/CM):
- `n_treatment = n_control = 1000`.
- `delta_orders_promo = +60`.
- `delta_orders_next = -30`.
- `treatment_unique_buyers =330`, `control_unique_buyers =290`.
- `treatment_coupon_cost =18`.
- `treatment_cm_promo=30`, `control_cm_promo=38.4`.
- `treatment_cm_next=28.8`, `control_cm_next=33.6`.
- `treatment_total_cm=58.8`, `control_total_cm=72`.
- `delta_cm_before_fixed=-13.2`, `delta_cm_after_fixed=-15.2`.

### 17.1. SQL production khác fixture này thế nào?

Trong production, thay các `CASE` tạo cờ bằng:
- **Experiment assignments thật**, bất biến.
- **Canonical orders** đã dedup, có final status và timestamps.
- **Voucher platform-funded amounts** từ ledger đã tách supplier-funded.
- **Variable cost** tính theo order, không mặc định tất cả bằng 40.000.
- **Một dòng/user** sau khi aggregate để không làm giả số mẫu.

Vẫn giữ cùng logic **LEFT JOIN từ assignment**. Nếu chỉ bắt đầu từ `orders`, mọi user không mua bị mất khỏi ITT denominator.

### 17.2. Một phép QA bắt buộc

Trước khi tính contribution, cần kiểm tra:
- 2.000 unique assigned users, mỗi người chỉ một arm.
- Không có order trước `assigned_at` được tính là outcome experiment.
- Một `order_id` chỉ tính một lần, kể cả retry/refund events.
- Voucher của order đã được áp vào net platform revenue hoặc cost **đúng một lần**.
- Tổng contribution/order khớp Finance ledger theo cùng as-of.
- Tổng completed orders theo kỳ và arm khớp order source sau reconciliation.
- Dữ liệu kỳ 1 mature trước khi gán 0 cho user không có transaction.

**Không chạy query và xuất kết luận** khi còn account reassignment, tracking gap hoặc source missing chưa giải quyết.

## 18. Python pandas: user-level ITT, margin và bootstrap minh họa

Đoạn Python dùng `pandas`, `numpy` và thư viện chuẩn. Nó tái tạo **cùng số đếm** bằng hai cohort giả định. Số thứ tự trong mỗi cohort là **cách xây fixture**, không phải cơ chế randomization thật; trong thí nghiệm production, phải dùng **assignment table** đã được tạo đúng trước khi quan sát outcomes.

~~~python
import math
import numpy as np
import pandas as pd


N_PER_ARM = 1000
rows = []

# Tạo 1000 user/arm; mỗi user có 0/1 order trong một kỳ.
# Các dải ID chỉ tái tạo số liệu ví dụ, KHÔNG randomize.
for arm in ("control", "treatment"):
    for i in range(1, N_PER_ARM + 1):
        if arm == "control":
            bought_promo = int(i <= 240)
            bought_next = int(
                i <= 160 or 241 <= i <= 290
            )
        else:
            bought_promo = int(i <= 300)
            bought_next = int(
                i <= 150 or 301 <= i <= 330
            )
        rows.append((
            f"{arm}-{i:04d}",
            arm,
            bought_promo,
            bought_next,
        ))

users = pd.DataFrame(
    rows,
    columns=[
        "user_id", "arm", "orders_promo", "orders_next"
    ],
)

assert users["user_id"].is_unique
assert users.groupby("arm").size().to_dict() == {
    "control": 1000, "treatment": 1000
}

# Đơn vị tiền: triệu VND.
users["gmv_million"] = (
    users["orders_promo"] + users["orders_next"]
)

users["platform_revenue"] = (
    users["gmv_million"] * 0.20
)

users["platform_coupon_cost"] = np.where(
    users["arm"].eq("treatment"),
    users["orders_promo"] * 0.06,
    0.0,
)

users["variable_cost"] = (
    users["gmv_million"] * 0.04
)

users["cm_promo"] = (
    users["orders_promo"] * 0.20
    - users["orders_promo"] * 0.04
    - users["platform_coupon_cost"]
)

users["cm_next"] = (
    users["orders_next"] * (0.20 - 0.04)
)

users["cm_total"] = (
    users["cm_promo"] + users["cm_next"]
)

users["bought_both"] = (
    users["orders_promo"].eq(1)
    & users["orders_next"].eq(1)
).astype(int)

users["bought_either"] = (
    users["orders_promo"].eq(1)
    | users["orders_next"].eq(1)
).astype(int)

by_arm = users.groupby("arm").agg(
    n_users=("user_id", "size"),
    orders_promo=("orders_promo", "sum"),
    orders_next=("orders_next", "sum"),
    users_both=("bought_both", "sum"),
    unique_buyers=("bought_either", "sum"),
    gmv=("gmv_million", "sum"),
    platform_revenue=("platform_revenue", "sum"),
    coupon_cost=("platform_coupon_cost", "sum"),
    variable_cost=("variable_cost", "sum"),
    cm_promo=("cm_promo", "sum"),
    cm_next=("cm_next", "sum"),
    cm_total=("cm_total", "sum"),
)

print(by_arm.to_string())

t = by_arm.loc["treatment"]
c = by_arm.loc["control"]

delta_orders_promo = int(t["orders_promo"] - c["orders_promo"])
delta_orders_next = int(t["orders_next"] - c["orders_next"])
delta_orders_total = delta_orders_promo + delta_orders_next

delta_cm_promo = t["cm_promo"] - c["cm_promo"]
delta_cm_next = t["cm_next"] - c["cm_next"]
delta_cm_total = t["cm_total"] - c["cm_total"]

launch_fixed_cost = 2.0
delta_net = delta_cm_total - launch_fixed_cost

assert delta_orders_promo == 60
assert delta_orders_next == -30
assert delta_orders_total == 30

assert int(t["users_both"]) == 150
assert int(c["users_both"]) == 160
assert int(t["unique_buyers"]) == 330
assert int(c["unique_buyers"]) == 290

assert math.isclose(t["coupon_cost"], 18.0)
assert math.isclose(t["cm_promo"], 30.0)
assert math.isclose(c["cm_promo"], 38.4)
assert math.isclose(t["cm_next"], 28.8)
assert math.isclose(c["cm_next"], 33.6)
assert math.isclose(t["cm_total"], 58.8)
assert math.isclose(c["cm_total"], 72.0)

assert math.isclose(delta_cm_promo, -8.4)
assert math.isclose(delta_cm_next, -4.8)
assert math.isclose(delta_cm_total, -13.2)
assert math.isclose(delta_net, -15.2)

print("Order lift promo / next / total:",
      delta_orders_promo, delta_orders_next, delta_orders_total)
print("Delta contribution promo / next / two-period:",
      delta_cm_promo, delta_cm_next, delta_cm_total)
print("Delta after campaign launch cost:", delta_net)

# 95% Wald approximation riêng cho 1 kỳ,
# không dùng trực tiếp làm CI cho total contribution.
def diff_prop_wald_ci(y_t, y_c, n_t, n_c):
    p_t = y_t / n_t
    p_c = y_c / n_c
    effect = p_t - p_c
    se = math.sqrt(
        p_t * (1 - p_t) / n_t
        + p_c * (1 - p_c) / n_c
    )
    return (effect, effect - 1.96 * se,
            effect + 1.96 * se)

print("Promo period purchase-rate difference & CI:",
      diff_prop_wald_ci(300, 240, 1000, 1000))
print("Next period purchase-rate difference & CI:",
      diff_prop_wald_ci(180, 210, 1000, 1000))

# Bootstrap minh họa: RESAMPLE NGƯỜI DÙNG trong từng arm,
# giữ nguyên hai kỳ của mỗi user. Chỉ dùng khi các giả định
# về đơn vị độc lập và randomization phù hợp.
rng = np.random.default_rng(2026)
cm_t = users.loc[
    users["arm"].eq("treatment"), "cm_total"
].to_numpy()
cm_c = users.loc[
    users["arm"].eq("control"), "cm_total"
].to_numpy()

bootstrap_delta_total = []
for _ in range(1000):
    t_sample = cm_t[
        rng.integers(0, len(cm_t), size=len(cm_t))
    ]
    c_sample = cm_c[
        rng.integers(0, len(cm_c), size=len(cm_c))
    ]
    # Scale hiệu ứng CM/user lên quy mô 1000 eligible users.
    bootstrap_delta_total.append(
        (t_sample.mean() - c_sample.mean()) * 1000
    )

ci_boot = np.quantile(
    bootstrap_delta_total, [0.025, 0.975]
)
print("Illustrative bootstrap interval for delta CM:",
      ci_boot)

# Chi phí triển khai 2 triệu là hằng số trong fixture,
# có thể trừ 2 khỏi cả hai đầu CI ở quy mô 1000.
print("Illustrative interval after fixed cost:",
      ci_boot - launch_fixed_cost)
~~~

### 18.1. Vì sao resample user thay vì order rows?

Một user có thể mua ở cả hai kỳ. Nếu resample từng order độc lập, cùng user có thể được tính nhiều lần với quan hệ thời gian không đúng, khiến mức bất định **thấp giả**. Để đánh giá CM hai kỳ, resample **một dòng/user** giữ cả `cm_promo` và `cm_next` của người ấy cùng nhau.

Nếu randomize theo **vùng/cụm listing** thay vì user, bootstrap cần xét **số cụm và cấu trúc phụ thuộc**. Resample user độc lập khi có spillover/cluster randomization có thể tạo CI không hợp lệ.

### 18.2. Điều code không thể chứng minh

Code fixture không chứa:
- Assignment randomness thực.
- Inventory capacity và supplier interference.
- Canceled/refunded orders trong production.
- User identity stitching giữa thiết bị.
- Forecast dài hạn.
- Cost accounting ngoài những khoản giả định.

Vì vậy chỉ dùng nó để **thực hành công thức và cấu trúc dữ liệu**. Không tuyên bố một thử nghiệm thực đã cho kết luận nhân quả chỉ vì `assert` chạy.

## 19. R base: tính outcome, ITT và khoảng bất định

Ví dụ R dưới đây cũng **tự tạo hai arm**, mỗi arm 1.000 user với đúng cơ cấu mua hai kỳ. Nó dùng base R, không cần package ngoài.

~~~r
n <- 1000L

users <- rbind(
  data.frame(
    arm = "control",
    id = seq_len(n),
    stringsAsFactors = FALSE
  ),
  data.frame(
    arm = "treatment",
    id = seq_len(n),
    stringsAsFactors = FALSE
  )
)

users$user_id <- paste0(
  users$arm, "-", sprintf("%04d", users$id)
)

# Dữ liệu giả định đã định sẵn để khớp bảng ví dụ,
# KHÔNG phải quy trình randomization production.
users$orders_promo <- as.integer(ifelse(
  users$arm == "control",
  users$id <= 240,
  users$id <= 300
))

users$orders_next <- as.integer(ifelse(
  users$arm == "control",
  users$id <= 160 | (users$id >= 241 & users$id <= 290),
  users$id <= 150 | (users$id >= 301 & users$id <= 330)
))

users$gmv <- (
  users$orders_promo + users$orders_next
)
users$platform_revenue <- users$gmv * 0.20
users$platform_coupon_cost <- ifelse(
  users$arm == "treatment",
  users$orders_promo * 0.06,
  0
)
users$variable_cost <- users$gmv * 0.04
users$cm_promo <- (
  users$orders_promo * 0.20
  - users$orders_promo * 0.04
  - users$platform_coupon_cost
)
users$cm_next <- users$orders_next * 0.16
users$cm_total <- users$cm_promo + users$cm_next

users$bought_both <- as.integer(
  users$orders_promo == 1 & users$orders_next == 1
)
users$bought_either <- as.integer(
  users$orders_promo == 1 | users$orders_next == 1
)
users$assigned <- 1L

stopifnot(
  nrow(users) == 2000L,
  !anyDuplicated(users$user_id),
  all(users$orders_promo %in% 0:1),
  all(users$orders_next %in% 0:1)
)

by_arm <- aggregate(
  cbind(
    assigned, orders_promo, orders_next,
    bought_both, bought_either, gmv,
    platform_revenue, platform_coupon_cost,
    variable_cost, cm_promo, cm_next, cm_total
  ) ~ arm,
  data = users,
  FUN = sum
)
print(by_arm)

t <- by_arm[by_arm$arm == "treatment", ]
c <- by_arm[by_arm$arm == "control", ]

delta_orders_promo <- t$orders_promo - c$orders_promo
delta_orders_next <- t$orders_next - c$orders_next
delta_total_orders <- delta_orders_promo + delta_orders_next
delta_cm_promo <- t$cm_promo - c$cm_promo
delta_cm_next <- t$cm_next - c$cm_next
delta_cm_total <- t$cm_total - c$cm_total
delta_net <- delta_cm_total - 2.0

stopifnot(
  t$assigned == 1000L,
  c$assigned == 1000L,
  delta_orders_promo == 60L,
  delta_orders_next == -30L,
  delta_total_orders == 30L,
  t$bought_both == 150L,
  c$bought_both == 160L,
  t$bought_either == 330L,
  c$bought_either == 290L,
  abs(t$platform_coupon_cost - 18) < 1e-9,
  abs(t$cm_promo - 30) < 1e-9,
  abs(c$cm_promo - 38.4) < 1e-9,
  abs(t$cm_next - 28.8) < 1e-9,
  abs(c$cm_next - 33.6) < 1e-9,
  abs(delta_cm_total + 13.2) < 1e-9,
  abs(delta_net + 15.2) < 1e-9
)

cat(sprintf(
  "Delta orders P0=%d, P1=%d, total=%d\n",
  delta_orders_promo, delta_orders_next, delta_total_orders
))
cat(sprintf(
  "Delta CM P0=%.2f, P1=%.2f, total=%.2f, net=%.2f\n",
  delta_cm_promo, delta_cm_next,
  delta_cm_total, delta_net
))

# Wald approximate CI cho binary purchase outcome một kỳ.
wald_diff_ci <- function(k_t, n_t, k_c, n_c) {
  p_t <- k_t / n_t
  p_c <- k_c / n_c
  delta <- p_t - p_c
  se <- sqrt(
    p_t * (1 - p_t) / n_t
    + p_c * (1 - p_c) / n_c
  )
  c(
    effect = delta,
    lower = delta - 1.96 * se,
    upper = delta + 1.96 * se
  )
}
print(wald_diff_ci(300, 1000, 240, 1000))
print(wald_diff_ci(180, 1000, 210, 1000))

# Bootstrap theo user: giữ cả outcomes hai kỳ cùng nhau.
set.seed(2026)
t_values <- users$cm_total[users$arm == "treatment"]
c_values <- users$cm_total[users$arm == "control"]

delta_boot <- replicate(1000, {
  sample_t <- sample(
    t_values, length(t_values), replace = TRUE
  )
  sample_c <- sample(
    c_values, length(c_values), replace = TRUE
  )
  (mean(sample_t) - mean(sample_c)) * 1000
})
print(quantile(delta_boot, c(0.025, 0.975)))
print(quantile(delta_boot - 2, c(0.025, 0.975)))
~~~

### 19.1. Tại sao không in một p-value duy nhất rồi quyết định?

Một nghiên cứu có nhiều outcomes cần cân nhắc **effect size, uncertainty, business loss threshold và multiple testing**. Nếu mục tiêu là **net contribution hai kỳ**, cần kiểm tra effect và CI của **user-level total contribution**, không chỉ p-value của order lift kỳ 0.

Phép bootstrap trong bài có tính **minh họa với fixture**; không thay kiểm tra randomization, contamination, data QA hoặc cấu trúc phụ thuộc của thử nghiệm thật.

### 19.2. Khi cố định campaign cost và khi nó biến đổi theo quy mô

Ví dụ dùng launch cost 2 triệu như khoản **cố định ở quy mô 1.000 treatment users**. Nếu mở rộng cho 100.000 users:
- Launch cost có thể vẫn là 2 triệu, hoặc phát sinh mức mới.
- Voucher cost tăng cùng redemption.
- Support variable cost có thể tăng phi tuyến.
- Inventory scarcity có thể đổi supply mix và conversion rate.
- Tác động người dùng có thể khác khi coverage tăng.

Không nhân toàn bộ **−15,2 triệu ×100** rồi coi là forecast chính xác. Cần mô hình scenario được nối từ thí nghiệm/cost functions và cơ chế marketplace.


## 20. Phân tích độ nhạy và tiêu chuẩn quyết định kinh tế

Một thử nghiệm có kết quả âm không nên dừng ở câu “khuyến mại thất bại”; nhóm cần hiểu **điều kiện nào sẽ làm chương trình đáng cân nhắc**, và liệu điều kiện ấy có khả thi dựa trên dữ liệu hay không.

### 20.1. Break-even voucher cost với volume đang quan sát

Trong bộ số chính, hãy tạm **giữ nguyên**:
- Treatment orders kỳ 0: 300.
- Control orders kỳ 0: 240.
- Treatment orders kỳ 1: 180.
- Control orders kỳ 1: 210.
- Regular contribution/order: 0,16 triệu.
- Chi phí triển khai cố định: 2 triệu.

Đặt \(d\) là **chi phí voucher mỗi giao dịch treatment kỳ 0** tính theo triệu VND, còn order counts giữ cố định để kiểm tra **độ nhạy kế toán**, không phải dự báo phản ứng người dùng khi thay voucher.

\[
\Delta CM_{net}(d)
=
(300-240)(0{,}16)
+(180-210)(0{,}16)
-300d-2.
\]

\[
=9{,}6-4{,}8-300d-2
=\boxed{2{,}8-300d}.
\]

Điểm hòa vốn trong **tình huống giả định volume không đổi**:

\[
2{,}8-300d=0
\quad\Longrightarrow\quad
d^*=\frac{2{,}8}{300}
\approx\boxed{0{,}00933\text{ triệu VND}}
=\boxed{9.333\text{ VND/giao dịch}}.
\]

Bảng sensitivity:

| Voucher mỗi giao dịch treatment kỳ 0 | Tổng voucher cost, triệu | Incremental CM sau fixed cost, triệu |
| --- | ---: | ---: |
| 0 VND | 0 | **+2,8** |
| 10.000 VND | 3 | **−0,2** |
| 30.000 VND | 9 | **−6,2** |
| **60.000 VND** | **18** | **−15,2** |

**Cảnh báo trọng yếu:** Nếu voucher giảm từ 60.000 còn 10.000 hoặc 0, có thể **không còn 300 đơn** ở treatment! Bảng này là **độ nhạy số học có điều kiện cố định volume**, không phải đường phản ứng nhu cầu theo giá. Muốn tối ưu mức giảm, cần thử **nhiều mức voucher** ngẫu nhiên hóa hoặc mô hình response có kiểm định phù hợp.

### 20.2. Ngưỡng hòa vốn theo tổng giao dịch, không suy tuyến tính vô hạn

Nếu giữ voucher treatment kỳ 0 là 60.000 VND/giao dịch, contribution một đơn kỳ 0 treatment là 0,10 triệu. Giữ control kỳ 0=240, chênh kỳ 1 như ví dụ và fixed cost2, để hòa vốn cần:

\[
0{,}10\,Orders_{T,0}
-38{,}4
-4{,}8
-2
=0.
\]

\[
Orders_{T,0}
=\frac{45{,}2}{0{,}10}
=\boxed{452\text{ đơn}}.
\]

Trong ví dụ quan sát chỉ có **300 đơn treatment** kỳ 0. Nhưng ngưỡng 452 cũng là **phép tính giả định khi mọi thứ khác giữ nguyên**: nếu có 452 đơn, nguồn cung, variable cost, giá/order và nhu cầu kỳ sau có thể thay đổi. Không dùng 452 như “mức đảm bảo lợi nhuận” để hứa KPI mà không có feasibility check.

### 20.3. Nếu mỗi giao dịch khác giá trị

Ở dữ liệu thật, GMV/order và take rate khác nhau. Cần xem:

\[
CM_j
=
GMV_j\times TakeRate_j
-Discount^{platform}_j
-VariableCost_j.
\]

Tác động không chỉ theo số orders. Một voucher có thể làm khách:
- Chọn listing giá rẻ hơn/đắt hơn.
- Đặt thời lượng khác.
- Dùng dịch vụ đi kèm.
- Có tỷ lệ hủy/refund khác.
- Chuyển nguồn cung sang supplier có take-rate khác.

Vì vậy nên phân tích **user-level total CM thật**, không lấy số orders × margin bình quân của control trong mọi tình huống rồi coi là kết quả chính xác. Cầu nối dùng trong bài chỉ đúng nhờ **giả định giá/cost đồng nhất**.

### 20.4. Khi nào có thể cân nhắc rollout dù kết quả ngắn hạn âm?

Có thể xem xét nếu:
- Contribution theo horizon dài hơn đã đo/ước lượng có căn cứ đủ bù phần âm ban đầu.
- Tệp khách thật sự **mới** có future value dương so control.
- Có cơ chế giảm chi phí voucher mà giữ incremental response.
- Khuyến mại hỗ trợ thử nghiệm sản phẩm với **learning value**, nhưng chi phí học tập và risk appetite được phê duyệt rõ.
- Có giới hạn ngân sách và guardrails tránh tổn hại supplier/user.
- Mức bất định được tính vào quyết định, không chọn một điểm estimate lạc quan nhất.

Một chiến dịch **lỗ contribution** vẫn có thể là khoản đầu tư chiến lược có chủ đích, nhưng phải **đặt tên đúng là đầu tư có kiểm soát**; không gọi đó là “ROI dương” nếu kết quả tài chính và horizon hiện tại chưa hỗ trợ.

### 20.5. Mẫu quyết định từ bộ số chính

> “Voucher 60.000 VND làm completed transactions kỳ 0 tăng 60 giao dịch trên 1.000 người được gán, nhưng contribution kỳ 0 thấp hơn control 8,4 triệu. Kỳ sau có ít hơn 30 giao dịch và contribution thấp hơn 4,8 triệu; chênh giao dịch kỳ sau còn bất định theo khoảng 95% minh họa. Cộng hai kỳ, nhóm treatment có nhiều hơn 30 giao dịch nhưng contribution thấp hơn 13,2 triệu; sau 2 triệu chi phí triển khai, chênh là −15,2 triệu. Trước khi mở rộng, nên kiểm tra độ bền thống kê, nguồn cung, variable costs, refund và outcome các kỳ xa hơn, đồng thời thử mức voucher/eligibility khác dưới đối chứng phù hợp.”

Đoạn báo cáo phân biệt **điều đã quan sát**, **ước lượng có bất định** và **việc cần xác minh**.

## 21. Các sai lầm thường gặp khi đánh giá khuyến mại

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| “300 voucher redemptions = 300 giao dịch tăng thêm.” | Redeemers có thể đã mua ở control | So với nhóm không voucher có căn cứ |
| “GMV tăng 60 triệu, nghĩa là lợi nhuận tăng 60 triệu.” | GMV chứa tiền đối tác; còn discount/variable costs | Dùng platform revenue và contribution |
| “Giá trị discount là cost duy nhất.” | Payment/support/fraud, fixed campaign ops cũng có thể tăng | Viết đủ cost contract |
| “Dùng 20% take rate đã trừ voucher rồi trừ 60.000 thêm lần nữa.” | Double-count voucher | Chọn revenue before/after discount nhất quán |
| “Voucher do chủ tài sản tài trợ nhưng ghi toàn bộ là cost nền tảng.” | Sai người chịu chi phí | Tách platform/supplier funded |
| “Chỉ tính người đã nhập mã để đo treatment effect.” | Post-treatment selection | ITT theo toàn bộ assignment |
| “Người không mua bị loại khỏi phép tính contribution/user.” | Làm denominator thay đổi theo outcome | Giữ user không giao dịch với outcome0 khi dữ liệu hoàn chỉnh |
| “150/300 vs 160/240 là causal repeat effect.” | Điều kiện đã mua ở kỳ 0 chịu ảnh hưởng voucher | ITT kỳ sau trên toàn bộ eligible |
| “Tăng kỳ 0 chứng minh tăng nhu cầu trọn đời.” | Có thể pull-forward/cannibalization | Theo dõi kỳ sau và tổng horizon |
| “Kỳ sau có −30 nên chắc 30 đơn bị dời lên.” | Không quan sát cơ chế/counterfactual từng đơn | Gọi là kết quả ITT; cơ chế là giả thuyết |
| “Kỳ sau estimate âm nên chắc chắn có hại.” | Khoảng CI minh họa chứa 0 | Báo uncertainty và follow-up |
| “Tăng orders có ý nghĩa thống kê nên ROI dương.” | Economic impact gồm margin/cost | Primary outcome phải phù hợp quyết định |
| “Tổng 480 transactions = 480 unique buyers.” | Một user có thể mua nhiều kỳ | Phân biệt orders và unique users |
| “Order date = coupon-issued date.” | Thời điểm cấp mã và hoàn tất khác nhau | Chốt event-time/outcome timestamp |
| “Đơn hủy/hoàn vẫn tính completed.” | Tăng giả giao dịch và doanh thu | Finality/refund policy và restatement |
| “Trừ mỗi coupon một lần ở order và một lần trong CRM spend.” | Voucher cost bị đếm đôi | Ledger reconciliation |
| “Một user có năm orders = năm independent observations.” | Cluster dependence | Aggregate user-level hoặc cluster SE |
| “A/B user-level luôn đủ khi inventory có hạn.” | Control bị crowding/spillover | Thiết kế theo cụm/geo/supply |
| “Marketing-attributed conversion là tác động nhân quả.” | Attribution ≠ counterfactual | Randomized holdout/causal design |
| “Before–after tăng chứng minh voucher.” | Mùa vụ, nguồn cung, biến cố đồng thời | Thí nghiệm hoặc causal assumptions rõ |
| “DiD +15 là chắc chắn nhân quả vì đã trừ hai xu hướng.” | Parallel trends không tự được bảo đảm | Pretrends, placebo, robustness |
| “Bootstrap mọi order row để tăng mẫu.” | Một user lặp qua kỳ, phụ thuộc | Resample theo user/cấp randomize |
| “Dùng price sensitivity table để cam kết discount thấp giữ nguyên volume.” | Response thay đổi theo mức voucher | Multilevel randomized dose tests |
| “Dùng user hiện còn hoạt động để lọc dữ liệu các kỳ trước.” | Survivor/selection bias | Cohort chốt trước experiment |
| “Không thấy order trong log chưa trưởng thành nghĩa là zero.” | Censoring/ingestion gap | Maturity và data QA |
| “Voucher tốt với nhóm nhỏ vì p-value trong nhóm đó nhỏ.” | Multiple testing, sample nhỏ | Preregistered interaction, power |
| “Lợi ích của 50% voucher rollout nhân đôi lên 100%.” | Spillover, capacity và saturation | Thử rollout policy/geo ở quy mô thích hợp |
| “Profit tốt nên không cần guardrails.” | Supplier/user harm, chất lượng, fraud | Theo dõi two-sided market outcomes |

### 21.1. Phân biệt hiệu ứng cầu và hiệu ứng cung

Nếu voucher làm nhiều renter gửi yêu cầu nhưng chủ tài sản phản hồi chậm, **booking conversion rate** có thể giảm do nguồn cung. Khi ấy demand intent tăng chưa chắc giao dịch hoàn tất tăng; ngược lại số booking hoàn tất không đo hết sự tăng của nhu cầu không được đáp ứng.

Nên báo **search/qualified requests** như diagnostic; **completed rentals và contribution** là outcomes kinh tế. Cần phân tích cả supplier response/availability để hiểu rào cản.

### 21.2. Giao dịch có giá trị thấp và chương trình lợi nhuận âm

Một chiến dịch có thể làm **số orders tăng** vì người dùng chọn rất nhiều sản phẩm giá thấp. Nếu voucher là khoản cố định/order, discount chiếm tỷ lệ lớn hơn trên đơn nhỏ. Do đó cần xem distribution của:
- GMV/order.
- Platform net revenue/order.
- Voucher cost/order.
- Variable cost/order.
- Net contribution/order.
- Refund/cancel rates.
- Supplier group và category.

Không lấy trung bình contribution trên **những người đã giao dịch** rồi suy effect cho toàn eligible users. Những báo cáo per-order là **diagnostics**, còn impact quyết định thường tính **total/user-level CM ITT**.

### 21.3. Chi phí opportunity cost và phụ thuộc thời gian

Nếu booking được dời từ tuần 3 về tuần 1, tiền đến sớm có thể có giá trị thời gian, nhưng cũng làm đầy inventory và tước suất booking của khách không voucher. Nếu kỳ 1 giảm, cần tiếp tục theo dõi sau kỳ 1 trước khi khẳng định tác động dài hạn.

Một phép đo hai kỳ là bước tiến lớn so với chỉ báo số mã được sử dụng, nhưng vẫn **không đồng nghĩa customer lifetime value**.

**Bài học quyết định:** Khuyến mại không chỉ tác động đến mức giá thanh toán hôm nay; nó có thể tác động đến **thời điểm, thành phần, chất lượng và xác suất giao dịch tương lai**, cũng như chi phí nguồn cung hai phía marketplace.


## 22. Bài tập độc lập: voucher tăng booking nhưng có tăng contribution hai kỳ không?

*Tình huống sau **độc lập hoàn toàn** với bộ số 2.000 user của phần 4–20 và ví dụ DiD ở phần 15. Không cộng doanh thu, chi phí hoặc người dùng giữa những bộ số này.*

Một nền tảng cho thuê thử voucher với **500 user treatment** và **500 user control** được randomize trước campaign, theo dõi cùng hai kỳ có độ dài bằng nhau. Mỗi user có tối đa một **completed rental** trong mỗi kỳ. Mọi user đã đủ thời gian follow-up và order data đã đối soát.

### 22.1. Quy tắc kinh tế

- GMV trước ưu đãi mỗi completed rental: **800.000 VND**.
- Nền tảng nhận **25% GMV** trước voucher do nền tảng tài trợ, tương đương **200.000 VND/đơn**.
- Biến phí payment/support/risk: **50.000 VND/đơn**.
- Treatment kỳ 0 dùng voucher **40.000 VND/đơn**, nền tảng tài trợ 100%; control không có voucher.
- Kỳ 1 không arm nào có voucher.
- Chi phí khởi chạy chương trình cố định: **1 triệu VND**, chỉ phát sinh khi bật treatment ở quy mô bài.
- Không có fraud, refunds, supplier-funded discount, tax hoặc biến động order value trong bài.
- Đơn vị tiền cho bảng tính và lời giải: **triệu VND**.

### 22.2. Dữ liệu quan sát

| Arm | Người được gán | Completed rentals kỳ 0 | Completed rentals kỳ 1 |
| --- | ---: | ---: | ---: |
| **Control** | **500** | **100** | **90** |
| **Treatment** | **500** | **140** | **75** |

Để tính người duy nhất và người lặp lại, bài cho thêm bảng giao nhau:

| Arm | Mua cả hai kỳ | Chỉ kỳ 0 | Chỉ kỳ 1 | Không mua kỳ nào |
| --- | ---: | ---: | ---: | ---: |
| Control | **50** | **50** | **40** | **360** |
| Treatment | **60** | **80** | **15** | **345** |

*Kiểm tra: control \(50+50+40+360=500\), treatment \(60+80+15+345=500\).*

### Phần A — Chỉ số đúng đơn vị

1. Tính **contribution/giao dịch** ở control kỳ 0, treatment kỳ 0 và cả hai arm kỳ 1.
2. Tính tỷ lệ người có giao dịch kỳ 0 và ITT chênh lệch theo **điểm phần trăm**.
3. Tính tỷ lệ người có giao dịch kỳ 1 và ITT chênh lệch theo điểm phần trăm.
4. Tính tổng completed rentals hai kỳ của mỗi arm, chênh số giao dịch và chênh GMV.
5. Tính số **unique transacting users** trong ít nhất một kỳ của mỗi arm.
6. Tính tỷ lệ mua lại trong số người đã mua kỳ 0 của hai arm. Vì sao **không được gọi chênh lệch đó là tác động nhân quả lên repeat retention**?

### Phần B — Contribution và tác động kinh tế

7. Tính contribution tổng **kỳ 0** của control và treatment; hiệu ứng chênh.
8. Tính **platform-funded voucher expense** kỳ 0 của treatment.
9. Tính contribution tổng **kỳ 1** của hai arm và hiệu ứng chênh.
10. Tính **tổng contribution hai kỳ**, chênh treatment−control trước fixed cost.
11. Trừ fixed campaign cost một triệu: chênh net contribution còn bao nhiêu?
12. Tính **platform revenue trước voucher**, **variable service costs** và kiểm tra bridge tổng hai kỳ.
13. Nếu mục tiêu chính là **tăng contribution hai kỳ**, có đủ căn cứ từ **ước lượng điểm giả định** để quyết định rollout toàn bộ ngay không? Nêu ít nhất ba điều cần xác minh.
14. Tính **mức voucher hòa vốn** khi *giả sử giữ nguyên mọi số giao dịch của hai arm ở cả hai kỳ*, contribution/order thường và fixed campaign cost. Giải thích vì sao không dùng ngưỡng ấy như dự báo response thật.
15. Nếu voucher được **chủ tài sản tài trợ** một nửa và nền tảng tài trợ một nửa, không đổi volume và mọi điều khác, contribution chênh sẽ thay đổi ra sao? Nêu giả định cần làm rõ về revenue/take rate.
16. Vì sao một báo cáo “GMV tăng X triệu” không đủ để kết luận công ty có lợi?

### Phần C — Thiết kế và bằng chứng

17. Nếu nhóm chỉ so **140 người mua kỳ 0 treatment** với **100 người mua kỳ 0 control** về giao dịch kỳ 1, vấn đề nhân quả nằm ở đâu?
18. Nếu một khách có hai order và một order bị refund, nguồn dữ liệu cần làm gì trước khi tổng hợp?
19. Nếu treatment và control cùng cạnh tranh một nguồn listing rất hạn chế, có thể có bias gì? Đề xuất một hướng thiết kế khác.
20. Nếu không randomize mà chỉ so GMV tháng sale với tháng trước, những biến nền nào có thể tạo sai lệch?
21. Viết tên ít nhất **ba guardrails** bên cạnh contribution khi đánh giá voucher.
22. Nêu cách chọn **primary horizon**, xử lý cohort chưa mature và tránh cherry-picking nhiều kỳ.
23. Từ bảng count, tính khoảng tin cậy Wald 95% minh họa của **chênh tỷ lệ mua kỳ 1**. Có thể kết luận chắc nhu cầu kỳ sau giảm không?
24. Nếu muốn so hiệu quả theo nhóm **người thuê lần đầu** và **người đã thuê trước đó**, cần chốt segment ở thời điểm nào?
25. Soạn đoạn báo cáo 5–7 câu có ít nhất: tăng giao dịch kỳ 0, chênh kỳ 1, CM hai kỳ, voucher expense, fixed cost, một giới hạn suy luận và bước xác minh tiếp.

**Tự giải trước khi đọc lời giải.** Dữ liệu đầy đủ để tính số học và minh họa ITT, nhưng chưa cung cấp bằng chứng về tính độc lập thật của marketplace, fraud/cancel thực tế hay các kỳ xa hơn. Không sử dụng số tiền của bộ ví dụ chính trong câu trả lời.

## 23. Lời giải tự đối chiếu và diễn giải

### Đáp án phần A — Volume và tập người dùng

**1. Contribution mỗi giao dịch:**

Regular/no voucher:

\[
CM_{regular}
=0{,}8\times25\%-0{,}05
=0{,}20-0{,}05
=\boxed{0{,}15\text{ triệu VND}}.
\]

Treatment promo:

\[
CM_{promo,T}
=0{,}20-0{,}04-0{,}05
=\boxed{0{,}11\text{ triệu VND}}.
\]

Kỳ 1 cả hai arm dùng **0,15 triệu/order**.

**2. Kỳ 0:**

\[
P_T=\frac{140}{500}=28\%,
\qquad
P_C=\frac{100}{500}=20\%.
\]

\[
\widehat\tau_{orders,0}
=28\%-20\%=\boxed{+8\text{ điểm phần trăm}}.
\]

Tương đương **+40 completed rentals** trên 500 user treatment so cùng số control.

**3. Kỳ 1:**

\[
P_T=\frac{75}{500}=15\%,
\qquad
P_C=\frac{90}{500}=18\%.
\]

\[
\widehat\tau_{orders,1}
=15\%-18\%=\boxed{-3\text{ điểm phần trăm}}.
\]

Tương đương **−15 completed rentals** trên 500 user.

**4. Tổng hai kỳ và GMV:**

\[
Orders_C=100+90=\boxed{190},
\quad
Orders_T=140+75=\boxed{215}.
\]

\[
\Delta Orders=215-190=\boxed{+25}.
\]

Với GMV 0,8 triệu/order:

\[
GMV_C=190(0{,}8)=\boxed{152\text{ triệu}},
\]

\[
GMV_T=215(0{,}8)=\boxed{172\text{ triệu}},
\]

\[
\Delta GMV=\boxed{+20\text{ triệu VND}}.
\]

**5. Unique transacting users:**

Control: **50 cả hai kỳ +50 chỉ kỳ 0 +40 chỉ kỳ 1 =140** người.

Treatment: **60 cả hai kỳ +80 chỉ kỳ 0 +15 chỉ kỳ 1 =155** người.

Trên cùng 500 eligible users mỗi arm, chênh **unique any-period purchase rate**:

\[
155/500-140/500
=31\%-28\%
=\boxed{+3\text{ điểm phần trăm}}.
\]

**6. “Repeat rate trong người mua kỳ 0”:**

\[
Repeat_{T\mid bought0}
=\frac{60}{140}\approx\boxed{42{,}86\%},
\]

\[
Repeat_{C\mid bought0}
=\frac{50}{100}=\boxed{50\%}.
\]

Hai mẫu số **được chọn bởi hành vi sau randomization** và treatment có thể ảnh hưởng xác suất mua kỳ 0. Chênh 42,86%−50% **không** là ước lượng ITT của nhu cầu kỳ sau. ITT kỳ 1 dùng **75/500−90/500=−3 pp**.

### Đáp án phần B — Margin, voucher và hòa vốn

**7. Contribution kỳ 0:**

\[
CM_{C,0}=100(0{,}15)
=\boxed{15\text{ triệu}}.
\]

\[
CM_{T,0}=140(0{,}11)
=\boxed{15{,}4\text{ triệu}}.
\]

\[
\widehat{\Delta CM}_0=15{,}4-15
=\boxed{+0{,}4\text{ triệu}}.
\]

Trong case này, **tăng volume đủ bù voucher trong kỳ 0** và margin tăng nhẹ, khác bộ số chính. Nhưng không được bỏ kỳ sau.

**8. Voucher expense kỳ 0:**

\[
CouponCost=140(0{,}04)
=\boxed{5{,}6\text{ triệu VND}}.
\]

Vì voucher do nền tảng tài trợ, chi phí này giảm contribution, dù GMV báo cáo vẫn theo giá trị trước voucher.

**9. Contribution kỳ 1:**

\[
CM_{C,1}=90(0{,}15)
=\boxed{13{,}5\text{ triệu}}.
\]

\[
CM_{T,1}=75(0{,}15)
=\boxed{11{,}25\text{ triệu}}.
\]

\[
\widehat{\Delta CM}_1=11{,}25-13{,}5
=\boxed{-2{,}25\text{ triệu}}.
\]

**10. Contribution hai kỳ:**

\[
CM_{C,2p}=15+13{,}5
=\boxed{28{,}5\text{ triệu}}.
\]

\[
CM_{T,2p}=15{,}4+11{,}25
=\boxed{26{,}65\text{ triệu}}.
\]

\[
\widehat{\Delta CM}_{2p}
=26{,}65-28{,}5
=\boxed{-1{,}85\text{ triệu}}.
\]

**11.** Sau một triệu fixed campaign setup cost:

\[
\widehat{\Delta CM}_{net}
=-1{,}85-1
=\boxed{-2{,}85\text{ triệu}}.
\]

Đây là **contribution ròng tăng thêm theo cost scope của bài**, chưa phải net accounting profit toàn công ty.

**12. Đối soát cầu nối hai kỳ:**

| Thành phần, triệu VND | Control | Treatment | Chênh |
| --- | ---: | ---: | ---: |
| Platform revenue trước discount | **38,0** | **43,0** | **+5,0** |
| Platform voucher | **0** | **5,6** | **−5,6** vào contribution |
| Variable service costs | **9,5** | **10,75** | **−1,25** vào contribution |
| **Contribution trước fixed cost** | **28,5** | **26,65** | **−1,85** |
| Fixed launch cost | 0 | 1,0 | **−1,0** |
| **Contribution sau launch cost** | **28,5** | **25,65** | **−2,85** |

\[
\Delta CM
=+5-5{,}6-1{,}25
=\boxed{-1{,}85}.
\]

**13.** Không nên rollout chỉ từ một điểm estimate. Cần xác nhận **randomization/interference**, CI của **user-level total contribution**, refund/fraud/variable costs, data completeness, mức biến động theo segment, và nhu cầu các kỳ xa hơn. Nếu bài toán có mục tiêu chiến lược, phải ghi rõ ngân sách chấp nhận lỗ và guardrails, không gọi kết quả tài chính âm là dương.

**14. Giữ volumes cố định, discount \(d\) triệu/order:**

\[
\Delta CM_{net}(d)
=
(140-100)(0{,}15)
+(75-90)(0{,}15)
-140d-1.
\]

\[
=6-2{,}25-140d-1
=\boxed{2{,}75-140d}.
\]

Hòa vốn:

\[
2{,}75-140d=0
\Longrightarrow
d^*=\frac{2{,}75}{140}
\approx\boxed{0{,}01964\text{ triệu}}
=\boxed{19.643\text{ VND/order}}.
\]

Mức đang dùng là 40.000 nên ở volumes quan sát \(\Delta CM=-2{,}85\). Nhưng nếu đổi voucher, **volumes có thể thay đổi**; ngưỡng này chỉ là **sensitivity kế toán conditional**, không dự báo khách sẽ phản ứng thế nào.

**15.** Nếu supplier chịu một nửa voucher 40.000, nền tảng chỉ chịu 20.000/order, và **giữ nguyên** GMV, take rate, số orders, biến phí, fixed cost:
- Voucher platform-funded mới: \(140(0{,}02)=2{,}8\) triệu.
- Tiết kiệm cho nền tảng so bài gốc: **2,8 triệu**.
- Incremental contribution trước fixed cost từ **−1,85** lên **+0,95** triệu.
- Sau fixed cost1, chênh còn **−0,05** triệu.

**Nhưng** cần xác minh hợp đồng: supplier-funded discount có thể thay **giá tính commission, phần doanh thu nền tảng và hành vi supplier**, nên không tự coi kết quả trên là effect thật chỉ dựa vào một tỷ lệ đồng tài trợ.

**16.** GMV +20 triệu chỉ là giá trị đặt thuê trước voucher, không phải toàn bộ tiền nền tảng giữ lại. Platform revenue tăng +5 nhưng voucher tốn 5,6, biến phí tăng 1,25; contribution ròng hai kỳ giảm 1,85 trước fixed cost. **Chỉ báo GMV không đủ cho quyết định kinh tế.**

### Đáp án phần C — Điều kiện suy luận

**17.** Lọc những người mua kỳ 0 là **conditioning on a post-treatment outcome**. Voucher có thể tạo thêm người mua kỳ 0, nên tập mua kỳ 0 của hai arm không còn cân bằng như tập randomization. Không so repeat rate theo 140 và 100 rồi gọi là nhân quả.

**18.** Dedup theo canonical `order_id`, gắn trạng thái refund/finality, đối soát voucher platform-funded và biến phí trên từng order, rồi mới aggregate về **một dòng/user**. Không dùng raw webhook count hoặc nhân tiền vì JOIN nhiều bản ghi.

**19.** Nếu control mất inventory do treatment đặt trước, **interference/crowding** có thể phóng đại hiệu ứng khi so hai arm ở coverage 50%. Có thể thử geo/cluster experiments hoặc thiết kế two-sided phù hợp với supply, randomize theo đơn vị có mức spillover chấp nhận được và theo dõi host outcomes.

**20.** Seasonality, kỳ nghỉ, thu nhập, marketing đồng thời, nguồn cung, giá, thay đổi UX, tracking, inventory, refund policy, weather/market shocks có thể làm before/after sai. Có thể dùng randomization, hoặc DiD/comparative ITS khi giả định nhận diện có căn cứ.

**21.** Ví dụ guardrails: cancellation/refund rate, supplier response/acceptance time, support tickets, fraud/abuse, occupancy/availability, net contribution/order, customer satisfaction, khiếu nại đối tác.

**22.** Chốt **primary horizon** (ví dụ kỳ 0+1) và economic outcome trước khi xem kết quả; mỗi arm đủ cùng thời gian quan sát và refund grace; ghi N/A cho cohort chưa trưởng thành; theo dõi kỳ bổ sung như exploratory và báo đầy đủ, không chỉ chọn kỳ có uplift đẹp.

**23. Khoảng tin cậy Wald minh họa của chênh tỷ lệ kỳ 1:**

\[
p_T=75/500=0{,}15,\qquad p_C=90/500=0{,}18.
\]

\[
SE
=
\sqrt{
\frac{0{,}15(0{,}85)}{500}
+
\frac{0{,}18(0{,}82)}{500}}
\approx\boxed{0{,}02346}.
\]

\[
95\%\ CI
\approx
-0{,}03\pm1{,}96(0{,}02346)
\approx\boxed{[-0{,}0760;\ 0{,}0160]}.
\]

Khoảng bao gồm 0. Dữ liệu chỉ cho một **ước lượng điểm −3 pp**, chưa đủ để khẳng định chắc nhu cầu kỳ sau giảm. CI dùng xấp xỉ mẫu nhị phân độc lập theo arm; nếu marketplace interference hoặc randomization theo cụm, cần variance method khác.

**24.** Phải chốt **segment trước randomization** (first-time renter status, prior rental count, region, prior activity...). Không tạo “khách thường xuyên” từ số giao dịch **sau voucher** rồi coi đó là subgroup pre-existing.

**25. Báo cáo mẫu:**

> “Trong thử nghiệm giả định gồm 500 người mỗi arm, voucher làm completed rentals ở kỳ khuyến mại cao hơn control **40 giao dịch** (+8 điểm phần trăm), còn kỳ sau thấp hơn **15 giao dịch** (−3 điểm phần trăm, chưa được khẳng định chắc chắn theo CI 95% minh họa). Tính cả hai kỳ, treatment có thêm **25 giao dịch** và GMV cao hơn **20 triệu VND**. Tuy nhiên, voucher do nền tảng tài trợ tốn **5,6 triệu**, làm contribution cộng dồn của treatment chỉ **26,65 triệu** so với **28,5 triệu** control, chênh **−1,85 triệu**. Sau **1 triệu chi phí triển khai**, chênh là **−2,85 triệu** theo phạm vi chi phí đã chốt. Chưa thể suy 15 giao dịch kỳ sau chắc chắn bị kéo về kỳ sale hoặc dự báo tác động cho mọi thị trường. Nên đối soát refund/variable costs và nguồn cung, kiểm tra độ bất định user-level CM cùng các kỳ xa hơn, và thử voucher mức khác có đối chứng trước rollout.”

### Tự đối chiếu ý nghĩa

Hai phát biểu có thể cùng đúng:
- **“Khuyến mại tạo thêm 25 completed rentals qua hai kỳ.”**
- **“Contribution sau chi phí triển khai thấp hơn control 2,85 triệu VND.”**

Không có mâu thuẫn vì **khối lượng giao dịch** và **đóng góp kinh tế ròng** là hai outcomes khác nhau. Phân tích đúng cần bắt đầu từ quyết định kinh doanh, không tìm một tỷ lệ để gọi chiến dịch “thành công” bằng mọi giá.

## 24. Checklist trước khi kết luận khuyến mại có lợi hay hại

### Xác định câu hỏi, treatment và outcome

- [ ] Đã viết rõ quyết định cần đưa ra: tiếp tục, tăng, giảm mức voucher hay mở rộng đối tượng.
- [ ] Voucher được định nghĩa theo thời hạn, điều kiện dùng, cap, eligibility và funding.
- [ ] Đơn vị randomization và đơn vị phân tích được chốt trước khi có outcome.
- [ ] Có control/counterfactual phù hợp, không chỉ before/after.
- [ ] Có primary **economic outcome** rõ, không chỉ số mã được dùng.
- [ ] Có outcome **kỳ khuyến mại** và **kỳ sau**, theo cùng eligible cohort.
- [ ] Horizon, as-of và refund/finality window được chốt trước.
- [ ] Có chính sách thiếu dữ liệu/late events, không tự gán unknown thành 0.
- [ ] Phân biệt bookings created, paid, completed, canceled và rental start.
- [ ] Không dùng number of redemptions như number of incremental transactions.

### Revenue, margin và chi phí

- [ ] Phân biệt GMV với doanh thu nền tảng theo take rate.
- [ ] Biết platform revenue **trước hay sau voucher**; tránh double count discount.
- [ ] Tách platform-funded khỏi partner/supplier-funded voucher.
- [ ] Đã tính payment, support, fraud/risk và biến phí phù hợp contract.
- [ ] Có chi phí triển khai/creative/communication cố định nếu thuộc quyết định.
- [ ] Biết contribution khác gross profit hoặc net accounting profit.
- [ ] Có bridge theo arm và kỳ từ GMV tới contribution.
- [ ] Kiểm tra numerator/denominator và đơn vị triệu VND/VND không lẫn.
- [ ] Biết margin per order chỉ là diagnostic, không thay ITT total CM/user.
- [ ] Không coi GMV tăng đồng nghĩa contribution tăng.
- [ ] Đã xem order value/take-rate/supplier mix và refund drift.
- [ ] Đã kiểm tra cost/accounting parity với Finance.
- [ ] Với sensitivity voucher, ghi rõ **order response có thể đổi khi discount đổi**.
- [ ] Với forecast rollout, cân nhắc saturation và chi phí không tuyến tính.

### Nhân quả, retention và kỳ sau

- [ ] ITT tính trên toàn bộ người được randomize, kể cả không dùng mã.
- [ ] Không lọc chỉ redeemers, buyers hoặc active users sau treatment.
- [ ] Không suy repeat effect bằng chênh điều kiện trên post-treatment purchase.
- [ ] Kiểm tra randomization, SRM, contamination và identity.
- [ ] Aggregate ở user-level hoặc dùng variance estimator theo cấp randomize.
- [ ] Không suy từng giao dịch cụ thể là incremental từ group-level lift.
- [ ] Không gọi kỳ 1 giảm là pull-forward “được chứng minh” khi chưa nhận diện cơ chế.
- [ ] Có thể đo thêm search, qualified requests và supplier availability để giải thích cơ chế.
- [ ] Các subgroup được chốt theo biến **trước** randomization.
- [ ] Nếu dùng DiD, kiểm tra parallel trends, seasonality, spillover, anticipation và composition.
- [ ] Với nhiều kỳ/segments, có primary outcome, guardrails và quản lý multiple comparisons.
- [ ] Báo point estimate cùng uncertainty, không tự chọn kỳ có kết quả đẹp.
- [ ] Không ngoại suy effect ở coverage 50% thành effect ở rollout 100% khi có interference.

### Marketplace và khuyến nghị

- [ ] Đã kiểm tra nguồn cung, thời gian phản hồi và khả năng bị crowding.
- [ ] Có guardrails về cancellations, refunds, fraud, support và supplier satisfaction.
- [ ] Đã phân biệt demand intent với completed demand bị giới hạn nguồn cung.
- [ ] Có đối soát nguồn voucher, transactions, variable cost và assignment.
- [ ] Đã lưu ngày chốt, metric version, query và tiêu chí loại giao dịch.
- [ ] Khuyến nghị có phương án test tiếp, mức ngân sách/risk guardrail và người phụ trách.
- [ ] Kết luận ghi **điều đã quan sát**, **ước lượng tác động**, **giới hạn** và **việc cần xác minh**.
- [ ] Không coi lỗ contribution ngắn hạn là thắng lợi tài chính khi chưa có bằng chứng về future value.
- [ ] Không coi một kết quả hai kỳ là kết luận lifetime nếu nhu cầu có chu kỳ dài.

**Ghi nhớ:** Một chương trình khuyến mại có thể **tăng giao dịch trong kỳ**, **giảm giao dịch kỳ sau** và **làm contribution ròng giảm** vì phải trợ giá cả những đơn vốn có thể xảy ra. Để đánh giá tác động, cần đối chứng có căn cứ, tính trên **toàn bộ người được gán** theo ITT, tách GMV khỏi doanh thu nền tảng và contribution, đo cùng cohort qua thời gian và kiểm tra interference giữa hai phía marketplace. Trong **DATA_ANALYTICS**, khuyến nghị triển khai không dựa vào số redemption hay một biểu đồ tăng trưởng đẹp, mà dựa trên **tác động kinh tế cộng dồn, độ bất định và các điều kiện giúp kết quả có thể tái lập**.
