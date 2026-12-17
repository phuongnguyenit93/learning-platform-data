# Tính ROAS sau hủy đơn, hoàn tiền và điều chỉnh doanh thu ghi nhận muộn

Một báo cáo quảng cáo cuối tháng cho thấy **ROAS = 3,50x**. Hai tuần sau, khách hủy đơn, hoàn tiền một phần và bộ phận thanh toán đối soát thêm các giao dịch đến muộn. Doanh thu còn lại đã khác, trong khi **chi phí quảng cáo không tự biến mất khi đơn bị hủy**. Nếu vẫn dùng ROAS ban đầu để quyết định tăng ngân sách, đội marketing có thể đánh giá quá cao hiệu quả kênh; nếu trừ cùng một đơn hủy rồi lại trừ khoản hoàn tiền chi trả cho đơn ấy, họ lại đánh giá quá thấp.

Trong chương **Hiệu quả kênh marketing** của module **DATA_ANALYTICS**, bài học này hướng dẫn chuyển câu hỏi kinh doanh thành một quy trình phân tích có thể đối soát: **chốt kỳ và chính sách ghi nhận → xác định doanh thu được quy thuộc → phân loại các điều chỉnh có tác động kinh tế → áp dụng theo thời điểm chốt → tính ROAS đã hiệu chỉnh → đánh giá giới hạn và ra quyết định có căn cứ**. Ví dụ chính dùng hai kênh trả phí, cùng số liệu chi tiêu, doanh thu sơ bộ và một sổ điều chỉnh tài chính giả định. Người học sẽ thực hành bằng **Python/pandas và SQL**, kiểm tra tính nhất quán giữa các snapshot và viết báo cáo đúng mức độ chắc chắn.

> **Phạm vi và nguồn số liệu:** mọi chiến dịch, đơn hàng, mốc ngày, chi phí và doanh thu trong bài đều **giả định để học tập**, không phải dữ liệu thật của doanh nghiệp. Từ “ghi nhận muộn” trong ví dụ chính là **dữ liệu giao dịch hợp lệ thuộc kỳ gốc nhưng được nạp/đối soát vào hệ thống phân tích sau ngày báo cáo sơ bộ**. Trường hợp **kế toán chỉ được phép ghi nhận doanh thu ở kỳ sau vì nghĩa vụ thực hiện chưa hoàn thành** phải được xử lý theo chính sách kế toán, **không tự backdate thành doanh thu kế toán của kỳ cũ**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **ROAS** với tử số, mẫu số, kỳ, đơn vị tiền tệ và quy tắc quy thuộc rõ ràng.
2. Phân biệt **ROAS sơ bộ**, **ROAS sau hủy/hoàn**, **ROAS đã đối soát dữ liệu ghi nhận muộn** và **ROAS theo sổ kế toán**.
3. Chọn thời điểm phù hợp giữa **ngày đặt đơn/ngày phát sinh kinh tế**, **ngày ghi sổ kế toán**, **ngày dữ liệu được nạp** và **ngày chốt báo cáo**.
4. Phân loại hủy đơn, hoàn tiền toàn phần/một phần, chargeback, giảm giá bổ sung, sự kiện trùng và điều chỉnh ghi nhận muộn.
5. Ngăn trừ hai lần **hủy đơn và chi hoàn tiền** của cùng một khoản doanh thu.
6. Áp dụng một **signed adjustment ledger** và kiểm tra bất biến từ doanh thu ban đầu tới doanh thu đã hiệu chỉnh.
7. Tính ROAS của từng kênh, ROAS gộp **có trọng số chi tiêu**, chênh lệch tuyệt đối và độ nhạy với dữ liệu về muộn.
8. Giải thích vì sao **ROAS kênh cao không tự chứng minh hiệu ứng nhân quả** hoặc lợi nhuận cao.
9. Đặt quy tắc **maturity, watermark, ngày chốt, restatement và version** để so các kỳ công bằng.
10. Dùng **pandas** dựng chuỗi snapshot theo thời gian và tạo bảng đối soát.
11. Dùng **SQL** tính doanh thu có điều chỉnh bằng `order_cohort`, `posted_at`, `adjustment_id` và `channel_attribution`.
12. Thiết kế checklist QA và quyết định ngân sách có tính đến **margin, refund/cancel, attribution và độ bất định**.

## 2. ROAS đo điều gì, và không đo điều gì?

**ROAS — Return on Advertising Spend** theo quy ước bài này:

\[
\boxed{
\mathrm{ROAS}_{c,t}^{(s)}
=\frac{\mathrm{AttributedNetRevenue}_{c,t}^{(s)}}{\mathrm{AdSpend}_{c,t}^{(s)}}.
}
\]

Trong đó:

- \(c\): kênh/campaign được chọn, ví dụ **Paid Search** hoặc **Paid Social**.
- \(t\): **kỳ đơn hàng/chi tiêu đang phân tích** được định nghĩa nhất quán.
- \(s\): **snapshot báo cáo**, tức dữ liệu đã ghi nhận tới thời điểm nào.
- Tử số: doanh thu **quy thuộc cho kênh theo cùng mô hình attribution** và đã điều chỉnh theo chính sách hủy/hoàn và correction.
- Mẫu số: chi tiêu quảng cáo **hợp lệ, đối soát được**, gắn đúng campaign và kỳ, cùng tiền tệ.

Nếu revenue **350 triệu VND**, ad spend **100 triệu VND**:

\[
\mathrm{ROAS}=\frac{350}{100}=\boxed{3{,}50x}.
\]

ROAS không phải tỷ lệ phần trăm lợi nhuận. **3,50x** nghĩa là cứ **1 VND chi quảng cáo** có **3,50 VND doanh thu được quy thuộc** theo định nghĩa; chưa trừ chi phí hàng hóa, fulfilment, nhân sự, khuyến mại, phí thanh toán, vận hành, hoàn tiền chưa đến hoặc chi phí tăng thêm khác.

### 2.1. Phân biệt những thước đo dễ nhầm

| Chỉ số | Công thức cơ bản | Câu hỏi trả lời |
| --- | --- | --- |
| **ROAS** | Doanh thu được quy thuộc / chi tiêu quảng cáo | Kênh tạo bao nhiêu doanh thu được quy thuộc trên một đơn vị media spend? |
| **MER / blended marketing efficiency** | Tổng doanh thu kinh doanh / tổng marketing spend được định nghĩa | Hiệu quả tổng thể, tránh quy thuộc từng đơn sai? |
| **Contribution after ad spend** | Doanh thu thuần × contribution margin phù hợp − ad spend | Còn đóng góp gì sau chi phí biến đổi và chi quảng cáo? |
| **Incremental ROAS (iROAS)** | Doanh thu **tăng thêm do can thiệp** / chi phí quảng cáo **tăng thêm** | Chi quảng cáo gây ra doanh thu bổ sung bao nhiêu? |
| **ROI** | Lợi ích ròng / chi phí đầu tư theo phạm vi xác định | Đầu tư có sinh lợi ròng không? |

**Không dùng ROAS = 3x để khẳng định lợi nhuận gấp ba**, và **không coi ROAS theo attribution là iROAS** nếu chưa có đối chứng hoặc thiết kế nhận diện phù hợp.

## 3. Trước khi tính: khóa hợp đồng dữ liệu

Một báo cáo nên nêu ít nhất:

| Thành phần | Quy ước ví dụ xuyên suốt |
| --- | --- |
| Kỳ chính | **01/09/2026 00:00 UTC – 01/10/2026 00:00 UTC**, khoảng nửa mở; gọi là **cohort đơn tháng 09/2026**. |
| Kênh | `paid_search`, `paid_social`; mỗi đơn đủ điều kiện nhận **một nhãn kênh** theo quy tắc quy thuộc cố định. |
| Attribution | **Last eligible paid touch trong 7 ngày trước đặt đơn**, phiên bản `last_paid_touch_v1`; fixture giả định không có credit phân mảnh. |
| Spend | Chi quảng cáo **tháng 09/2026** đã đối soát tại cùng cấp campaign/kênh, VND, không bao gồm VAT theo hợp đồng đo. |
| Doanh thu sơ bộ | Tổng thành phần doanh thu đơn được hệ thống analytics ghi nhận tại snapshot ban đầu, **chưa giảm bởi các điều chỉnh đến sau**. |
| Hủy đơn | Phần doanh thu đã có trong cơ sở tính nhưng **bị hủy, không còn hợp lệ**; ghi một lần với số âm. |
| Hoàn tiền | **Phần giá trị giao dịch không bị hủy trước đó** được hoàn trả toàn phần/một phần; không đếm trùng khoản hủy. |
| Ghi nhận muộn dương | Khoản doanh thu hợp lệ thuộc **cohort đơn 09/2026**, nhưng **chưa có trong doanh thu sơ bộ** vì nạp/đối soát sau ngày chốt. |
| Điều chỉnh muộn âm | Khoản giảm khác có chứng từ, ví dụ sửa **trùng ghi nhận hoặc chiết khấu bị bỏ sót**, **không** trùng hủy/hoàn. |
| Snapshot sơ bộ | **03/10/2026 00:00 UTC**. |
| Snapshot trung gian | **15/11/2026 00:00 UTC**. |
| Snapshot hoàn chỉnh của fixture | **15/12/2026 00:00 UTC**, sau khi các điều chỉnh trong ví dụ đã vào đủ và qua cửa sổ hậu kiểm định trước. |
| Currency / metric basis | **Triệu VND**, doanh thu không VAT, chưa tính shipping do đơn vị không đưa vào doanh thu sản phẩm; cost cùng VND. |

Quy tắc **ngày đặt đơn, attribution và campaign spend** được cố tình đơn giản: mọi đơn của fixture có **touch được quy thuộc cho ngân sách tháng 09** và đặt trong tháng 09. Trong sản phẩm thật, quảng cáo ở tháng 09 có thể sinh đơn tháng 10; khi đó cần chọn **cohort theo campaign/touch** hoặc **report theo ngày đơn**, ghi rõ conversion window và dùng đúng cách phân bổ spend. Không mặc định hai cách đo cho kết quả bằng nhau.

### 3.1. Quy tắc as-of

\[
\mathrm{KnownAt}(s)=\{\text{bản ghi có }posted\_at<s\}.
\]

Snapshot tại `2026-12-15T00:00:00Z` gồm sự kiện đã được nạp và xác thực **trước** mốc ấy. Sự kiện nạp đúng `00:00:00Z` thuộc snapshot sau theo quy ước `< s`. Điều này cho phép chạy lại báo cáo đúng “những gì ta biết tại thời điểm đó”.

## 4. Ba đồng hồ khác nhau: phát sinh, ghi sổ, nạp dữ liệu

Một giao dịch cần tách ít nhất ba mốc:

1. **`order_placed_at` hoặc `economic_effective_at`:** lúc đơn/cam kết phát sinh; giúp xác định cohort nghiệp vụ hoặc chiến dịch quy thuộc.
2. **`accounting_recognized_at` / `accounting_period`:** kỳ doanh thu **được phép ghi nhận theo chính sách kế toán**. Với giao hàng/dịch vụ chưa thực hiện, kỳ này có thể khác ngày đặt đơn.
3. **`posted_at` / `ingested_at`:** lúc bản ghi có mặt trong kho phân tích và có thể xuất hiện trên dashboard.

~~~text
09/2026: quảng cáo + đặt đơn
              │
              ├── 03/10: dashboard sơ bộ
              │
              ├── 15/11: hủy/hoàn đã được đối soát trong fixture
              │
              ├── 20–23/11: bổ sung doanh thu đơn 09 đến muộn
              │
              ├── 05–06/12: sửa lỗi ghi nhận đơn 09
              │
              ▼
          15/12: dashboard final as-of cho fixture
~~~

### 4.1. Trường hợp “đến muộn” có hai nghĩa

**A. Late-arriving data / backfill:** một đơn có tác động kinh tế hợp lệ **thuộc kỳ phân tích 09/2026**, nhưng hệ thống nhận giao dịch muộn. Nếu chính sách đo ROAS theo **cohort đơn**, bản ghi được **gắn trở lại cohort 09** để tính lại báo cáo; `posted_at` vẫn giữ ngày nạp thực.

**B. Deferred accounting recognition:** một đơn đặt tháng 09 nhưng **nghĩa vụ cung cấp hàng/dịch vụ hoàn tất tháng 10**, nên kế toán ghi nhận doanh thu tháng 10. Không được tự ghi ngược **doanh thu sổ cái tháng 09** chỉ để ROAS đẹp hoặc nhất quán với đơn đặt. Muốn ROAS theo đơn đặt thì phải đặt tên **order-cohort net revenue** và có bảng cầu nối sang accounting-revenue report.

Hai thước đo này có thể cùng cần thiết; không trộn chúng vào một `revenue` mà không có chính sách và nhãn rõ.

## 5. Ví dụ chính: dữ liệu sơ bộ của hai kênh

Tất cả số tiền ở các bảng chính tính bằng **triệu VND**.

| Kênh | Ad spend tháng 09 | Doanh thu đã ghi nhận sơ bộ | ROAS sơ bộ |
| --- | ---: | ---: | ---: |
| **Paid Search** | **120** | **400** | **3,33x** |
| **Paid Social** | **80** | **300** | **3,75x** |
| **Tổng** | **200** | **700** | **3,50x** |

\[
\mathrm{ROAS}_{\mathrm{Search,prelim}}
=400/120\approx\boxed{3{,}33x},
\]

\[
\mathrm{ROAS}_{\mathrm{Social,prelim}}
=300/80=\boxed{3{,}75x},
\]

\[
\mathrm{ROAS}_{\mathrm{All,prelim}}
=(400+300)/(120+80)=700/200=\boxed{3{,}50x}.
\]

**Dữ liệu sơ bộ chưa cho biết** bao nhiêu doanh thu sẽ được giữ lại sau hủy đơn, hoàn tiền và các bản ghi đến muộn. Vì thế nó hữu ích như **tín hiệu tạm thời**, không nên được trình bày như kết quả cuối kỳ đã trưởng thành.

## 6. Sổ điều chỉnh của ví dụ: khoản cộng và khoản trừ

Những số sau là **các tác động kinh tế không chồng lấn** và đều quy thuộc về **cohort đơn 09/2026**. Chúng đã được đối soát với đơn gốc theo giả định fixture.

| Loại điều chỉnh | Paid Search | Paid Social | Tổng | Cách ghi dấu |
| --- | ---: | ---: | ---: | --- |
| **Hủy phần doanh thu đã tính** | **−45** | **−30** | **−75** | Giá trị không còn đủ điều kiện doanh thu. |
| **Hoàn tiền cho phần chưa bị loại ở hủy** | **−25** | **−40** | **−65** | Hoàn một phần/toàn phần có tác động đến doanh thu thuần. |
| **Doanh thu hợp lệ nạp/đối soát muộn** | **+15** | **+20** | **+35** | Khoản **không nằm trong số sơ bộ**. |
| **Sửa trùng/chiết khấu bỏ sót ghi nhận muộn** | **−5** | **−10** | **−15** | Sửa sai khác **chưa có ở dòng hủy/hoàn**. |
| **Điều chỉnh ròng** | **−60** | **−60** | **−120** | Tổng theo từng channel. |

Tổng sơ bộ **700**, sau điều chỉnh ròng **−120**, còn **580 triệu VND**. Đây là **giá trị sau điều chỉnh theo mô hình doanh thu cohort** của bài; không tự xem là doanh thu sổ cái đã kiểm toán.

### 6.1. Dấu của mỗi điều chỉnh

Đặt:

\[
\begin{aligned}
G_c&=\text{doanh thu sơ bộ của kênh }c,\\
C_c&=\text{giá trị hủy cần trừ, lưu số dương},\\
F_c&=\text{giá trị hoàn cần trừ, lưu số dương},\\
L_c^+&=\text{doanh thu đến muộn hợp lệ cần cộng},\\
L_c^-&=\text{correction khác cần trừ, lưu số dương}.
\end{aligned}
\]

\[
\boxed{
R_{c,\mathrm{final}}
=G_c-C_c-F_c+L_c^+-L_c^-.
}
\]

Nếu dùng ledger **signed amount** (`cancellation = -45` thay vì magnitude `45`), thì chỉ cần **cộng tất cả signed adjustments đúng một lần**; không trừ thêm dấu âm lần nữa.

## 7. Tính ROAS cuối kỳ của Paid Search

\[
\begin{aligned}
R_{\mathrm{Search,final}}
&=400-45-25+15-5\\
&=\boxed{340\text{ triệu VND}}.
\end{aligned}
\]

Với chi quảng cáo **120 triệu VND**:

\[
\mathrm{ROAS}_{\mathrm{Search,final}}
=340/120
\approx\boxed{2{,}83x}.
\]

Giảm so với ROAS sơ bộ:

\[
\frac{340-400}{120}
=-60/120
=\boxed{-0{,}50x}.
\]

**Không** diễn giải “Paid Search thua lỗ vì ROAS giảm 0,50x”. ROAS sau điều chỉnh vẫn có thể cao hơn một, nhưng lợi nhuận còn phụ thuộc margin và chi phí khác.

### 7.1. Có bao nhiêu thay đổi do “đến muộn”?

Nếu chỉ hủy và hoàn:

\[
400-45-25=\boxed{330\text{ triệu}}.
\]

Late additions +15 và correction −5 làm doanh thu **tăng ròng 10 triệu** từ 330 thành 340. Nếu dashboard chỉ trừ hủy/hoàn mà bỏ đối soát muộn, nó sẽ báo **2,75x** thay vì khoảng **2,83x** cho Search.

## 8. Tính ROAS cuối kỳ của Paid Social

\[
R_{\mathrm{Social,final}}
=300-30-40+20-10
=\boxed{240\text{ triệu VND}}.
\]

\[
\mathrm{ROAS}_{\mathrm{Social,final}}
=240/80
=\boxed{3{,}00x}.
\]

Chênh so với sơ bộ:

\[
(240-300)/80
=\boxed{-0{,}75x}.
\]

Nếu chỉ trừ hủy và hoàn:

\[
300-30-40=\boxed{230\text{ triệu}},
\quad
230/80=\boxed{2{,}875x}.
\]

Hai khoản muộn của Social có tác động ròng **+20−10=+10 triệu**, đưa doanh thu lên 240 và ROAS lên 3,00x. **Tác động của khoản muộn** khác với **tác động của hủy và hoàn**, nên nên có từng cột cầu nối.

## 9. ROAS gộp: lấy tổng doanh thu chia tổng chi

Tổng cuối kỳ:

\[
\begin{aligned}
R_{\mathrm{All,final}}
&=700-75-65+35-15\\
&=\boxed{580\text{ triệu VND}}.
\end{aligned}
\]

\[
\boxed{
\mathrm{ROAS}_{\mathrm{All,final}}
=580/200=\boxed{2{,}90x}.
}
\]

**Không** lấy trung bình không trọng số ROAS hai kênh:

\[
(2{,}8333+3{,}00)/2
\approx2{,}92x.
\]

Con số **2,92x** là trung bình của **hai tỷ số kênh có chi phí khác nhau**, không phải ROAS trên **200 triệu VND thực chi**.

ROAS gộp chính là trung bình kênh **theo tỷ trọng chi quảng cáo**:

\[
\frac{120}{200}\times\frac{340}{120}
+
\frac{80}{200}\times\frac{240}{80}
=\boxed{2{,}90x}.
\]

### 9.1. Waterfall tổng hợp

| Thành phần | Doanh thu lũy kế, triệu VND | ROAS trên 200 triệu |
| --- | ---: | ---: |
| Sơ bộ | **700** | **3,50x** |
| Trừ hủy 75 | **625** | **3,125x** |
| Trừ hoàn 65 | **560** | **2,80x** |
| Cộng giao dịch ghi nhận muộn 35 | **595** | **2,975x** |
| Trừ correction muộn 15 | **580** | **2,90x** |

Giảm từ **3,50x → 2,90x**, tức **−0,60x** (không phải giảm 0,60 điểm phần trăm). Tỷ lệ giảm ROAS tương đối:

\[
\frac{3{,}50-2{,}90}{3{,}50}
\approx\boxed{17{,}14\%}.
\]

Tỷ lệ này cho biết **số ROAS cuối thấp hơn sơ bộ bao nhiêu phần trăm**, không phải tỷ lệ đơn bị hoàn hay tỷ lệ khách hủy.

## 10. Hủy đơn và hoàn tiền: nguy cơ trừ hai lần

Giả sử **một đơn riêng biệt** có doanh thu sơ bộ **1.000.000 VND**:

1. Khách hủy trước khi giao hàng; hệ thống phát sinh **cancellation** ghi doanh thu **−1.000.000 VND**.
2. Bộ phận thanh toán chuyển trả lại tiền, nên hệ thống phát sinh **cash refund** **1.000.000 VND**.

Nếu tính:

\[
1.000.000-1.000.000-1.000.000=-1.000.000,
\]

ta đã trừ hai lần **cùng một tác động doanh thu**, tạo doanh thu âm vô lý cho giao dịch. Kết quả doanh thu thuần của đơn này là:

\[
\boxed{1.000.000-1.000.000=0\text{ VND}}.
\]

Khoản chuyển tiền hoàn lại là **luồng tiền thực hiện nghĩa vụ hoàn trả**, không tự là **một khoản giảm doanh thu thứ hai** nếu doanh thu đã được đảo khi hủy.

### 10.1. Quy tắc kinh tế cần chọn rõ

Có hai cách triển khai hợp lệ tùy data contract:

**Cách A — Financial revenue adjustment ledger chuẩn hóa:** tạo một sự kiện **revenue reversal** duy nhất theo `economic_impact_key`; cancellation và refund cash có thể tồn tại ở nguồn khác nhau nhưng chỉ **một** khoản âm tác động vào net revenue.

**Cách B — Phân loại khoản khác nhau trên phần giá trị không chồng lấn:** `cancellation` âm trên doanh thu chưa đủ điều kiện, `refund` âm trên **phần doanh thu còn lại** đã được ghi nhận; chứng minh các khoản không trùng nhau ở cấp `order_line_id`/`economic_component_id`.

Trong ví dụ 700 → 580 triệu, **−75 triệu hủy** và **−65 triệu hoàn** được giả định đã qua quy tắc **B** (các khoản kinh tế không chồng lấn). Nếu nguồn thực tế cho biết `refund` chứa luôn số đã hủy, **không được áp dụng công thức mà không chuẩn hóa trước**.

### 10.2. Hoàn một phần có thể hợp lệ

Một đơn độc lập được ghi nhận **1.200.000 VND**, đã giao hàng, khách trả lại một phần trị giá **300.000 VND**. Giả sử chính sách xác nhận đây là khoản giảm doanh thu, net revenue của đơn:

\[
1.200.000-300.000=\boxed{900.000\text{ VND}}.
\]

Không loại **toàn bộ 1,2 triệu** chỉ vì `order_status = partially_refunded`. Muốn tính đúng phải biết **số tiền được hoàn**, **loại thuế/phí**, và phần còn được giữ lại, không chỉ một nhãn trạng thái.

### 10.3. Chargeback và phí xử lý

Một chargeback có thể làm mất doanh thu và tạo **phí chargeback**. Khoản hoàn/đảo doanh thu nên tác động một lần vào tử số; **phí xử lý** thường thuộc chi phí và cần phản ánh ở **contribution/ROI** chứ không tự trừ thêm vào doanh thu nếu metric ROAS được định nghĩa là net revenue. Không trộn **revenue reversal** với **cash movement** và **fees**.

## 11. Ghi nhận muộn dương và âm cần có chứng cứ

Ví dụ thực tế có thể gặp:

- **Late positive:** kết nối thanh toán gửi thành công chậm; giao dịch tháng 09 hợp lệ nhưng đến **20/11**, không nằm trong bản sơ bộ ngày 03/10.
- **Late positive:** nền tảng affiliate gửi đối soát conversion muộn, nhưng cần kiểm tra đơn đó **chưa được nguồn khác ghi nhận**.
- **Late negative:** hệ thống phát hiện **hai bản ghi cho một khoản doanh thu**; một bản phải được loại.
- **Late negative:** chiết khấu vốn có hiệu lực ở thời điểm giao dịch nhưng không được tính trong bản sơ bộ.
- **Không tự coi late positive:** giao dịch đặt ở tháng 10 chỉ vì có touch quảng cáo tháng 09, nếu metric đang tuyên bố đo **order cohort tháng 09**.
- **Không tự backdate accounting:** phần dịch vụ hoàn thành tháng 10 nhưng được kế toán ghi nhận tháng 10.

### 11.1. Ba điều kiện cần để cộng late revenue vào tháng gốc

1. **Nguồn gốc kinh tế:** bản ghi có `order_id` và `economic_event_at` thuộc quần thể tháng 09 theo quy ước đang báo.
2. **Không đếm trùng:** `economic_component_id` chưa nằm trong doanh thu sơ bộ hoặc đã có **signed correction tương ứng**.
3. **Phù hợp chính sách:** khoản này đủ điều kiện **order-cohort attributed revenue**; nếu là kỳ ghi sổ tài chính khác thì thể hiện ở một **cột/metric cầu nối** chứ không ngụy tạo doanh thu kế toán tháng 09.

`posted_at` giúp quyết định **snapshot nào nhìn thấy bản ghi**; `economic_effective_at`/`order_placed_at` giúp quyết định **cohort nào sở hữu tác động**. Không thay thế hai mốc thời gian cho nhau.

## 12. Ledger chuẩn hóa: mỗi tác động kinh tế được đếm một lần

Thiết kế ở cấp giao dịch nên có:

| Trường | Vai trò |
| --- | --- |
| `adjustment_id` | ID duy nhất cho bản ghi điều chỉnh logic, dùng chống retry. |
| `order_id` và `order_line_id` | Đường dẫn tới đơn và **phần giá trị bị ảnh hưởng**. |
| `economic_impact_key` | Khóa chống tính hai lần **cùng một revenue reversal**, dù nguồn cancellation/refund gửi nhiều sự kiện. |
| `adjustment_type` | `cancellation`, `refund_revenue`, `late_addition`, `late_correction`, v.v. |
| `signed_revenue_vnd` | **Số dương** nếu tăng doanh thu cohort; **số âm** nếu giảm. |
| `order_placed_at` / `effective_cohort` | Gắn về cohort gốc theo policy. |
| `posted_at` | Thời điểm warehouse có điều chỉnh, để truy vấn as-of. |
| `channel_credit` / `attribution_version` | Nhãn quy thuộc **từ đơn gốc**, không gắn lại kênh tùy tiện vào ngày hoàn. |
| `reason`, `reference_id`, `source_system` | Dùng đối soát và điều tra. |
| `quality_status`, `accounting_period` | Kiểm tra chênh analytics và sổ kế toán. |

### 12.1. Bất biến ở cấp order

Nếu số dư doanh thu ban đầu của đơn/lô là \(G\), sau mọi điều chỉnh hợp lệ:

\[
R_{\mathrm{net}}=G+\sum_j a_j,
\]

với \(a_j\) là những signed adjustments **độc nhất về tác động kinh tế**.

Kiểm tra quan trọng:

- Một `adjustment_id` trùng nhưng payload khác → **quarantine**, không giữ bản ngẫu nhiên.
- Một `refund_cash_id` có thể tham chiếu reversal đã tồn tại → **không phát sinh revenue adjustment mới** nếu không có tác động bổ sung.
- Nhiều partial refunds trên cùng đơn → cộng **đúng giá trị** thực tế được hoàn của từng phần, tránh vượt phần doanh thu đã ghi nhận nếu không có lý do nghiệp vụ hợp lệ.
- Khoản được phân bổ cho nhiều kênh chỉ theo **credit weights đã khóa**; tổng credit của **một khoản kinh tế** không được vượt 100% trong attribution tổng thể.
- Nếu doanh thu thuần âm ở đơn, cần kiểm tra chargeback/fee, refund nhiều lần, correction chéo kỳ; không tự clip về 0 để che lỗi.

## 13. Snapshot ROAS thay đổi khi dữ liệu trưởng thành

Trong fixture, thứ tự nhận các khoản:

- Đến **03/10 00:00 UTC**: đã ghi nhận doanh thu sơ bộ **700 triệu**, chưa có các adjustment trong bảng.
- Đến **15/11 00:00 UTC**: toàn bộ hủy **−75** và hoàn **−65** đã được đối soát, còn **560 triệu**; chưa cộng/điều chỉnh các khoản ghi nhận muộn của fixture.
- Đến **15/12 00:00 UTC**: ghi nhận thêm **+35** và sửa **−15**, còn **580 triệu**.

| Snapshot as-of | Gross sơ bộ | Hủy đến lúc đó | Hoàn đến lúc đó | Late add | Late correction | Revenue as-of | ROAS as-of |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **03/10/2026** | 700 | 0 | 0 | 0 | 0 | **700** | **3,50x** |
| **15/11/2026** | 700 | −75 | −65 | 0 | 0 | **560** | **2,80x** |
| **15/12/2026** | 700 | −75 | −65 | +35 | −15 | **580** | **2,90x** |

**Tất cả đều là báo cáo đúng tại snapshot tương ứng** nếu data contract như nhau và bản ghi thực sự chưa xuất hiện trước đó. Nhưng **2,80x không “sai số học”**; nó là ROAS **chưa nhận đủ dữ liệu muộn** của cùng cohort.

### 13.1. Vintage analysis là gì?

**Data vintage** là trạng thái số liệu tính theo **thời điểm dữ liệu đã đến và được chốt**. Ta có thể lập:

\[
R(\text{cohort 09}, \text{as-of 03/10}),
\quad R(\text{cohort 09}, \text{as-of 15/11}),
\quad R(\text{cohort 09}, \text{as-of 15/12}).
\]

Không trộn con số chốt tháng 09 sau 75 ngày với con số tháng 11 mới 3 ngày tuổi rồi so “kênh tháng 11 xấu hơn tháng 09”. Cần so cùng **mức trưởng thành** (ví dụ D+30 sau kết thúc tháng), hoặc dùng phiên bản final đã qua SLA để ra quyết định.

## 14. Khi nào được gọi “final”?

**Final** là trạng thái theo **quy tắc chốt đã công bố**, không có nghĩa không thể xuất hiện điều chỉnh trong mọi tương lai.

Một SLA gợi ý:

1. Đơn và doanh thu ban đầu đủ qua watermark.
2. Khoảng cho phép **hủy/hoàn theo chính sách** đã hết hoặc phần chưa trưởng thành được thể hiện là ước tính.
3. Nguồn thanh toán/affiliate đã gửi đối soát kỳ đó.
4. Danh sách chargeback và correction đã được đối soát theo cutoff.
5. Chi tiêu quảng cáo được xác nhận cùng kênh, currency và khoản fees đã thống nhất.
6. Có `snapshot_version` và `finalized_at`.
7. Nếu có backfill sau final, tạo **restatement** có audit trail thay vì sửa lịch sử im lặng.

### 14.1. Maturity khác nhau theo loại sản phẩm

Sản phẩm có thời hạn đổi trả **7 ngày** và sản phẩm **60 ngày** không thể dùng cùng ngưỡng trưởng thành mà không xem quy tắc. Sản phẩm đặt trước, dịch vụ theo kỳ hoặc hợp đồng nhiều tháng có thể cần **recognition schedules**. Phải xác định mục đích báo cáo: **order-cohort performance**, **net cash collection**, hay **recognized accounting revenue**.

Trong fixture, ngày **15/12/2026** đủ để tất cả adjustment được nêu đã vào, nhưng khi triển khai thật phải **xác minh** SLA chứ không suy từ một ngày trên lịch.

## 15. ROAS theo kênh phụ thuộc chính sách attribution

Hủy đơn, hoàn tiền hay late adjustment của một đơn đã quy thuộc cho `paid_social` phải **đi theo attribution credit của đơn gốc**. Nếu ngày hoàn tiền hệ thống nhìn thấy một lần quảng cáo `paid_search` gần nhất và gán khoản âm sang Search, ROAS của cả hai kênh bị bóp méo.

Trong ví dụ dùng **last eligible paid touch, cửa sổ 7 ngày**, mỗi đơn có **một kênh duy nhất**. Với multi-touch attribution, mỗi order có thể có:

\[
w_{o,\mathrm{Search}}+w_{o,\mathrm{Social}}\le1.
\]

Nếu chỉ xét hai kênh trả phí và không quy thuộc 100% doanh thu vào paid, tổng có thể **nhỏ hơn 1**. Với mọi khoản hoàn/điều chỉnh thuộc order o, áp dụng **cùng credit weights đã khóa** cho số tiền có dấu để không sinh “doanh thu điều chỉnh” quá mức.

### 15.1. Khi cần xây bảng cầu nối riêng

Số trên nền tảng quảng cáo có thể khác kho giao dịch vì:

- Platform dùng **view-through**, kho dùng last-click.
- Thời hạn quy thuộc khác nhau: 1 ngày, 7 ngày, 30 ngày.
- Platform báo **gross purchase value**, kho báo sau hoàn/hủy.
- Currency, timezone và ngày giao dịch khác nhau.
- Tracking consent làm thiếu một phần conversion.
- Một đơn được **nhiều nền tảng nhận credit**; nếu cộng hai dashboard sẽ đếm hai lần.

Không tự coi tổng “revenue” từ hai nền tảng quảng cáo là doanh thu duy nhất của doanh nghiệp. Cần định nghĩa một **nguồn chân lý và bridge** để giải thích chênh.

## 16. Spend cũng cần đối soát

Tử số chính xác nhưng mẫu số sai vẫn tạo ROAS sai:

- Chi tiêu theo **ngày ghi nhận bởi ad platform** có thể bị điều chỉnh sau (invalid traffic, credit, phí).
- Ad spend có thể khác **marketing fully loaded cost** (agency fee, production, promo). Hãy nói rõ ROAS chỉ dùng phần nào.
- Phân bổ campaign vào channel có thể thay đổi khi mapping taxonomy được sửa.
- VAT, FX, timezone cần quy tắc nhất quán.
- Một invoice gộp nhiều campaign cần **allocation key** có chứng từ, tránh phân bổ hai lần.
- Tháng có chi tiêu nhưng chưa có đủ conversion window cần flag **immature**, không gọi ROAS 0 do không có kết quả ngay.

Trong ví dụ, **120 và 80 triệu VND** là số spend đã đối soát, **không đổi giữa ba snapshot**. Nếu spend cũng thay đổi, cần **hai waterfall riêng**: tử số và mẫu số, hoặc biểu đồ biến động ratio, không quy toàn bộ thay đổi ROAS cho doanh thu.

### 16.1. Trường hợp spend bằng 0

\[
\mathrm{ROAS}=\frac{R}{0}
\]

**không được định nghĩa**, không phải ROAS “vô cùng tốt”. Nếu channel không có spend nhưng có attributed revenue do conversion lag, cần ghi `NA` và kiểm tra định nghĩa kỳ attribution/spend. Không fill bằng 0 hay một con số cực lớn để xếp hạng.

## 17. Revenue basis: không nhầm gross booking, net sales và cash

| Basis | Có thể gồm gì? | Cần ghi rõ |
| --- | --- | --- |
| **Gross order value** | Giá trị đơn đặt ban đầu, trước hủy/hoàn | Không phản ánh doanh thu giữ lại. |
| **Net order-cohort attributed revenue** | Đơn hợp lệ trừ hủy/hoàn và cộng/trừ correction theo cohort | Basis ROAS học tập của bài. |
| **Recognized accounting revenue** | Doanh thu được phép ghi nhận theo kỳ kế toán | Có thể khác tháng đặt đơn. |
| **Net cash collected** | Tiền thực nhận trừ hoàn/đảo/chargeback theo ngày tiền | Có thể khác doanh thu và attribution period. |
| **Contribution profit** | Doanh thu thuần trừ chi phí biến đổi phù hợp | Không phải chỉ số ROAS nguyên gốc. |

**Không gom** các basis vào một cột `revenue` vô định nghĩa. Chênh giữa order-cohort net revenue và accounting recognized revenue có thể **hợp lệ**, đặc biệt với đặt trước, hàng đang vận chuyển và dịch vụ trả trước.

### 17.1. Taxes, discounts, shipping

Một data contract nên nêu:

- VAT/taxes có được loại khỏi doanh thu hay không.
- Discount ở line hay order level được phân bổ thế nào.
- Shipping thu từ khách thuộc revenue hay pass-through.
- Exchange/refund có làm thay đổi quantity hoặc sale amount không.
- Coupon/loyalty points ghi như giảm doanh thu hay chi phí khuyến mại theo chuẩn kế toán áp dụng.

Không có câu trả lời mặc định đúng cho mọi doanh nghiệp. Quan trọng nhất là **cùng chính sách giữa các kênh và kỳ**, cùng đủ giải thích khi chính sách thay đổi.

## 18. Python: tạo số liệu hai kênh và phép đối soát cơ sở

Các khối Python dưới đây dùng **pandas/NumPy**, được thiết kế để chạy **tuần tự trong cùng một phiên Python** khi người học thực hành. Chúng sinh **dữ liệu giả định trong bộ nhớ**, không cần kết nối production hoặc tải file.

### 18.1. Tạo bảng chi tiêu và revenue sơ bộ

~~~python
import numpy as np
import pandas as pd

M = 1_000_000  # Quy đổi "triệu VND" sang VND.

base = pd.DataFrame({
    "channel": ["paid_search", "paid_social"],
    "spend_vnd": [120 * M, 80 * M],
    "initial_revenue_vnd": [400 * M, 300 * M],
}).set_index("channel")

assert base.index.is_unique
assert (base["spend_vnd"] > 0).all()
assert int(base["spend_vnd"].sum()) == 200 * M
assert int(base["initial_revenue_vnd"].sum()) == 700 * M

base["prelim_roas"] = (
    base["initial_revenue_vnd"] / base["spend_vnd"]
)
assert np.isclose(base.loc["paid_search", "prelim_roas"], 400 / 120)
assert np.isclose(base.loc["paid_social", "prelim_roas"], 300 / 80)
print(base)
~~~

Trong dữ liệu thật, **spend** và **revenue** nên là số tiền có kiểu dữ liệu chính xác (`integer` đơn vị đồng hoặc `DECIMAL` ở SQL). Float phù hợp làm **tỷ số** minh họa, không phù hợp làm nguồn chuẩn đối soát tiền.

## 19. Python: signed adjustments có posted_at và loại tác động

### 19.1. Ledger rút gọn gồm tám dòng tổng hợp

Để bài toán rõ, mỗi dòng là **một nhóm tác động kinh tế đã đối soát và không chồng lấn**. `adjustment_id` trong fixture có ý nghĩa chống retry của **chính dòng tổng hợp**; production cần ID cho **từng correction/refund/order component**.

~~~python
adjustment_rows = [
    # ID, channel, type, signed amount (VND), posted_at (UTC)
    ("s_cancel", "paid_search", "cancellation", -45 * M,
     "2026-10-15T10:00:00Z"),
    ("p_cancel", "paid_social", "cancellation", -30 * M,
     "2026-10-18T10:00:00Z"),
    ("s_refund", "paid_search", "refund_revenue", -25 * M,
     "2026-11-10T10:00:00Z"),
    ("p_refund", "paid_social", "refund_revenue", -40 * M,
     "2026-11-12T10:00:00Z"),
    ("s_late", "paid_search", "late_addition", +15 * M,
     "2026-11-20T10:00:00Z"),
    ("p_late", "paid_social", "late_addition", +20 * M,
     "2026-11-23T10:00:00Z"),
    ("s_fix", "paid_search", "late_correction", -5 * M,
     "2026-12-05T10:00:00Z"),
    ("p_fix", "paid_social", "late_correction", -10 * M,
     "2026-12-06T10:00:00Z"),
]

ledger = pd.DataFrame(
    adjustment_rows,
    columns=[
        "adjustment_id", "channel", "adjustment_type",
        "signed_vnd", "posted_at",
    ],
)
ledger["posted_at"] = pd.to_datetime(
    ledger["posted_at"], utc=True
)
ledger["order_cohort"] = "2026-09"
ledger["attribution_version"] = "last_paid_touch_v1"

assert len(ledger) == 8
assert ledger["adjustment_id"].is_unique
assert ledger["channel"].isin(base.index).all()
assert ledger["order_cohort"].eq("2026-09").all()
assert ledger.loc[
    ledger["adjustment_type"] == "cancellation",
    "signed_vnd",
].sum() == -75 * M
assert ledger.loc[
    ledger["adjustment_type"] == "refund_revenue",
    "signed_vnd",
].sum() == -65 * M
assert ledger.loc[
    ledger["adjustment_type"] == "late_addition",
    "signed_vnd",
].sum() == +35 * M
assert ledger.loc[
    ledger["adjustment_type"] == "late_correction",
    "signed_vnd",
].sum() == -15 * M
~~~

**Cần phân biệt:** `posted_at` là lúc bộ phận phân tích biết điều chỉnh; `order_cohort` là tháng đơn gốc được gán theo hợp đồng đo. Chỉ dùng `posted_at` để nhóm theo tháng sẽ chuyển các khoản giảm sang tháng 10–12 và làm **ROAS đơn tháng 09 bị phóng đại** nếu mục tiêu đo cohort đơn.

### 19.2. Tạo bảng đối soát cuối

~~~python
adjustment_total = (
    ledger.groupby("channel")["signed_vnd"]
          .sum()
          .reindex(base.index, fill_value=0)
)
final = base.copy()
final["adjustments_vnd"] = adjustment_total
final["final_revenue_vnd"] = (
    final["initial_revenue_vnd"] + final["adjustments_vnd"]
)
final["final_roas"] = (
    final["final_revenue_vnd"] / final["spend_vnd"]
)

assert int(final.loc["paid_search", "adjustments_vnd"]) == -60 * M
assert int(final.loc["paid_social", "adjustments_vnd"]) == -60 * M
assert int(final.loc["paid_search", "final_revenue_vnd"]) == 340 * M
assert int(final.loc["paid_social", "final_revenue_vnd"]) == 240 * M
assert int(final["final_revenue_vnd"].sum()) == 580 * M
assert np.isclose(final.loc["paid_search", "final_roas"], 340 / 120)
assert np.isclose(final.loc["paid_social", "final_roas"], 3.0)

overall_prelim_roas = (
    base["initial_revenue_vnd"].sum() / base["spend_vnd"].sum()
)
overall_final_roas = (
    final["final_revenue_vnd"].sum() / final["spend_vnd"].sum()
)
assert np.isclose(overall_prelim_roas, 3.5)
assert np.isclose(overall_final_roas, 2.9)
print(final)
~~~

Không tính trung bình không trọng số hai giá trị `final_roas`. **ROAS tổng** là tổng numerator chia tổng denominator; cũng tương đương trung bình ROAS theo tỷ trọng chi tiêu nếu không có denominator bất thường.

## 20. Python: dựng ba snapshot as-of không làm mất lịch sử

~~~python
snapshots = [
    "2026-10-03T00:00:00Z",
    "2026-11-15T00:00:00Z",
    "2026-12-15T00:00:00Z",
]

def revenue_as_of(snapshot_at):
    """Doanh thu được biết trước snapshot_at của cohort 09/2026."""
    cutoff = pd.Timestamp(snapshot_at)
    known = ledger.loc[ledger["posted_at"].lt(cutoff)]
    adjustments = (
        known.groupby("channel")["signed_vnd"]
             .sum()
             .reindex(base.index, fill_value=0)
    )
    amount = base["initial_revenue_vnd"] + adjustments
    roas = amount / base["spend_vnd"]
    return {
        "snapshot_at": snapshot_at,
        "revenue_vnd": int(amount.sum()),
        "spend_vnd": int(base["spend_vnd"].sum()),
        "roas": float(amount.sum() / base["spend_vnd"].sum()),
        "search_revenue_vnd": int(amount["paid_search"]),
        "social_revenue_vnd": int(amount["paid_social"]),
        "search_roas": float(roas["paid_search"]),
        "social_roas": float(roas["paid_social"]),
    }

vintages = pd.DataFrame([revenue_as_of(s) for s in snapshots])
np.testing.assert_array_equal(
    vintages["revenue_vnd"].to_numpy(),
    [700 * M, 560 * M, 580 * M],
)
np.testing.assert_allclose(
    vintages["roas"].to_numpy(),
    [3.5, 2.8, 2.9],
)
np.testing.assert_array_equal(
    vintages["search_revenue_vnd"].to_numpy(),
    [400 * M, 330 * M, 340 * M],
)
np.testing.assert_array_equal(
    vintages["social_revenue_vnd"].to_numpy(),
    [300 * M, 230 * M, 240 * M],
)
print(vintages)
~~~

Nếu các snapshot về sau có thêm adjustments mới, **vintage tháng 09 có thể thay đổi**, nhưng vẫn phải giữ `snapshot_at` để biết số nào được dùng vào quyết định lịch sử. Không ghi đè một ô duy nhất `September_ROAS` mà không lưu **phiên bản số liệu**.

## 21. Python: cầu nối theo loại adjustment

~~~python
by_kind = (
    ledger.pivot_table(
        index="channel",
        columns="adjustment_type",
        values="signed_vnd",
        aggfunc="sum",
        fill_value=0,
    )
    .reindex(base.index, fill_value=0)
)

for kind in [
    "cancellation",
    "refund_revenue",
    "late_addition",
    "late_correction",
]:
    assert kind in by_kind.columns

by_kind["initial_vnd"] = base["initial_revenue_vnd"]
by_kind["recomputed_final_vnd"] = (
    by_kind["initial_vnd"]
    + by_kind["cancellation"]
    + by_kind["refund_revenue"]
    + by_kind["late_addition"]
    + by_kind["late_correction"]
)
pd.testing.assert_series_equal(
    by_kind["recomputed_final_vnd"].rename("final_revenue_vnd"),
    final["final_revenue_vnd"],
)

assert int(by_kind["recomputed_final_vnd"].sum()) == 580 * M
assert int(
    by_kind["late_addition"].sum()
    + by_kind["late_correction"].sum()
) == 20 * M
print(by_kind)
~~~

Ở sản xuất, bảng này nên có thêm `order_cohort`, `attribution_version`, `revenue_basis`, `currency`, `snapshot_at` và `quality_status`; không chỉ là `channel` và tổng tiền.

## 22. SQL: lấy doanh thu theo cohort và cutoff

Khung sau gần cú pháp **PostgreSQL**; tên bảng là giả định:

- `ad_spend_daily`: chi quảng cáo theo ngày, `spend_date`, `channel`, `spend_vnd`, đã có bản final.
- `attributed_initial_revenue`: **mỗi thành phần doanh thu gốc một dòng**, có `component_id` duy nhất, ngày đơn, kênh quy thuộc đã khóa và `recorded_at` trước snapshot sơ bộ.
- `revenue_adjustments`: tác động doanh thu đã chuẩn hóa, **một dòng trên economic impact**, có `adjustment_id` duy nhất, `signed_revenue_vnd`, `order_cohort_date`, `posted_at`, kênh theo đơn gốc và loại điều chỉnh.

~~~sql
-- Pseudocode gần PostgreSQL: September order-cohort ROAS as-of.
WITH params AS (
    SELECT
        DATE '2026-09-01' AS cohort_start,
        DATE '2026-10-01' AS cohort_end,
        TIMESTAMPTZ '2026-12-15 00:00:00+00' AS as_of,
        TIMESTAMPTZ '2026-10-03 00:00:00+00' AS base_cutoff
),
spend AS (
    SELECT s.channel, SUM(s.spend_vnd) AS spend_vnd
    FROM ad_spend_daily s
    CROSS JOIN params p
    WHERE s.spend_date >= p.cohort_start
      AND s.spend_date < p.cohort_end
      AND s.spend_status = 'final'
    GROUP BY s.channel
),
initial_revenue AS (
    SELECT r.channel, SUM(r.revenue_vnd) AS initial_vnd
    FROM attributed_initial_revenue r
    CROSS JOIN params p
    WHERE r.order_cohort_date >= p.cohort_start
      AND r.order_cohort_date < p.cohort_end
      -- Giữ nguyên doanh thu sơ bộ tại 03/10;
      -- các thành phần nhận muộn chỉ đi vào adjustment_ledger.
      AND r.recorded_at < p.base_cutoff
      AND r.attribution_version = 'last_paid_touch_v1'
      AND r.quality_status = 'PASS'
    GROUP BY r.channel
),
adjustment_ledger AS (
    SELECT
        a.channel,
        SUM(a.signed_revenue_vnd) AS adjustment_vnd
    FROM revenue_adjustments a
    CROSS JOIN params p
    WHERE a.order_cohort_date >= p.cohort_start
      AND a.order_cohort_date < p.cohort_end
      AND a.posted_at < p.as_of
      AND a.attribution_version = 'last_paid_touch_v1'
      AND a.quality_status = 'PASS'
    GROUP BY a.channel
)
SELECT
    s.channel,
    s.spend_vnd,
    COALESCE(r.initial_vnd, 0) AS initial_revenue_vnd,
    COALESCE(a.adjustment_vnd, 0) AS adjustment_vnd,
    COALESCE(r.initial_vnd, 0)
       + COALESCE(a.adjustment_vnd, 0) AS net_revenue_vnd,
    (
        COALESCE(r.initial_vnd, 0)
       + COALESCE(a.adjustment_vnd, 0)
    )::numeric / NULLIF(s.spend_vnd, 0) AS roas
FROM spend s
LEFT JOIN initial_revenue r USING (channel)
LEFT JOIN adjustment_ledger a USING (channel)
ORDER BY s.channel;
~~~

**Cảnh báo quan trọng:** `attributed_initial_revenue` được xem như phần **cơ sở đóng băng tại 03/10**; các khoản nhận sau mốc đó phải đi vào **một ledger điều chỉnh chuẩn hóa duy nhất**, không xuất hiện đồng thời ở phần base và `late_addition`. Nếu dữ liệu gốc được phép backfill trực tiếp vào bảng base, cần lưu **version của snapshot gốc** hoặc dùng quy tắc chống trùng ở cấp `component_id` trước khi cộng hai nguồn. `COALESCE(...,0)` chỉ phù hợp khi **đã có dữ liệu đầy đủ và quy tắc “không có hàng = 0” được xác nhận**. Nếu nguồn revenue/adjustments đang lỗi, không được biến thiếu dữ liệu thành 0 và gọi kết quả là ROAS final. Cần đối soát số đơn, watermark và trạng thái completeness trước khi dùng.

### 22.1. Tránh JOIN nhiều–nhiều

Nếu một đơn có ba dòng `order_lines` và hai dòng refund, JOIN thẳng hai bảng trước khi cộng doanh thu có thể tạo **sáu dòng** và nhân cả gross lẫn refund. Phải:

1. Chuẩn hóa `order_line_id` và `adjustment_id`.
2. **Dedup** từng nguồn theo business key.
3. **Aggregate về đúng grain** hoặc dùng ledger tác động kinh tế đã chuẩn hóa.
4. JOIN các tổng kênh **sau** khi kiểm tra uniqueness.

Truy vấn ở trên tổng hợp độc lập ba nguồn **trước JOIN**, giảm nguy cơ nhân dòng; nhưng nó vẫn phụ thuộc vào dữ liệu nguồn đã được chuẩn hóa.

## 23. SQL: kiểm tra trùng adjustment và lý do đối soát

~~~sql
-- Nếu có dòng trả về, phải xử lý trước khi tổng doanh thu.
SELECT
    adjustment_id,
    COUNT(*) AS copies,
    COUNT(DISTINCT signed_revenue_vnd) AS distinct_amounts
FROM revenue_adjustments
WHERE order_cohort_date >= DATE '2026-09-01'
  AND order_cohort_date <  DATE '2026-10-01'
GROUP BY adjustment_id
HAVING COUNT(*) > 1;
~~~

Và phép đối soát theo loại:

~~~sql
SELECT
    channel,
    adjustment_type,
    COUNT(*) AS adjustment_rows,
    SUM(signed_revenue_vnd) AS signed_impact_vnd
FROM revenue_adjustments
WHERE order_cohort_date >= DATE '2026-09-01'
  AND order_cohort_date <  DATE '2026-10-01'
  AND posted_at < TIMESTAMPTZ '2026-12-15 00:00:00+00'
  AND attribution_version = 'last_paid_touch_v1'
  AND quality_status = 'PASS'
GROUP BY channel, adjustment_type
ORDER BY channel, adjustment_type;
~~~

**Kiểm tra thêm ngoài SQL:** một `adjustment_id` không trùng vẫn có thể trùng **tác động kinh tế** nếu hệ thống cancellation và refund dùng **hai ID khác nhau**. Cần đối chiếu `economic_impact_key`/`order_line_id` và chứng từ để tránh tính hai lần; `DISTINCT adjustment_id` không đủ.

## 24. Thiết kế bảng `as-of` và restatement

Nên lưu ít nhất:

~~~text
roas_snapshots
  order_cohort, snapshot_at, report_version
  channel, attribution_version, revenue_basis, currency
  initial_revenue, canceled_revenue, refunded_revenue
  late_positive, late_negative, net_attributed_revenue
  ad_spend, roas, maturity_status, quality_status

revenue_adjustment_audit
  adjustment_id, economic_impact_key, order_line_id
  signed_revenue, reason, effective_order_cohort
  accounting_period, posted_at, source_system
  attribution_version, quality_status
~~~

Người xem báo cáo cần trả lời được:

- **Tháng 09 ở D+2 đang báo gì?**
- **Tháng 09 sau khi hoàn tiền đã cập nhật gì?**
- **Dòng chênh lệch tới bản cuối đến từ loại adjustment nào?**
- **Ngày/phiên bản nào đã dùng để quyết định ngân sách?**
- **Có restatement sau final hay không? Nếu có, do sự kiện nào và đã phê duyệt chưa?**

### 24.1. Không xóa lịch sử bằng thao tác cập nhật một ô

Nếu hệ thống chỉ giữ:

~~~text
month = 2026-09, channel = paid_search, roas = 2.83
~~~

ta không biết báo cáo trước đó 3,33x được tính khi nào và vì sao khác. Một snapshot có version giúp **truy nguyên và so sánh ở cùng mức maturity**, đặc biệt khi dùng kết quả để phê duyệt ngân sách hoặc giải thích thay đổi KPI.

## 25. Độ trễ ghi nhận làm phép so kênh bị thiên lệch

Giả sử Paid Search có lượng giao dịch được đối soát sau 10 ngày, còn Paid Social thường mất 40 ngày. Ở cùng **D+7**, Search sẽ “đầy dữ liệu” hơn Social. Việc kết luận Social kém chỉ từ snapshot D+7 có thể là **chênh latency**, không phải chênh hiệu quả thật.

Các bước kiểm tra:

1. Tạo phân phối **lag = posted_at − economic_effective_at** theo channel/payment/source.
2. Xem **p50, p90, p95, p99 lag** và tỷ lệ giao dịch còn pending.
3. So hai kênh ở **cùng maturity** hoặc dùng số đã chốt theo cutoff có nhất quán.
4. Theo dõi riêng **refund lag** và **late positive lag**, vì dấu của tác động khác nhau.
5. Không tự ước lượng missing revenue là 0; nếu phải forecast, tách **observed** và **estimated** kèm giả định/CI.
6. Kiểm tra lag thay đổi khi tích hợp nguồn mới hoặc sản phẩm khác.

### 25.1. Đối chiếu cohort theo tuổi

Một heatmap nên có:

| Cohort đơn | D+2 | D+30 | D+75 | Trạng thái |
| --- | --- | --- | --- | --- |
| **09/2026 fixture** | 3,50x | Cần snapshot đúng D+30 | **2,90x theo cutoff minh họa** | Final theo SLA giả định. |
| **10/2026** | Có thể mới sơ bộ | Có thể còn pending | Chưa đủ tại ngày phân tích | Không kết luận final. |

D+75 ở đây là cách nói gần đúng theo thời gian từ lúc hết tháng 09; để triển khai cần dùng **mốc cutoff chính xác** và tránh nhập nhằng ngày lịch với số ngày tuyệt đối. Không tự điền kết quả D+30 nếu chưa lưu snapshot thật.

## 26. ROAS cuối kỳ có phải chỉ số ra ngân sách?

ROAS cuối kỳ hữu ích hơn ROAS chưa trừ hoàn/hủy, nhưng **vẫn chỉ là tỷ số doanh thu quy thuộc trên spend**. Trước khi tăng ngân sách, cần hỏi:

- Cùng kênh, **marginal ROAS** của chi phí tăng thêm có còn tốt như trung bình không?
- Phân khúc khách mới/cũ và cơ cấu sản phẩm có thay đổi?
- Hủy/hoàn có tăng nếu mở rộng reach tới khách ít phù hợp hơn?
- Chi phí cung cấp sản phẩm khác nhau giữa Search và Social?
- Có hiện tượng **cannibalization**: doanh thu được gán cho quảng cáo nhưng khách vốn sẽ mua tự nhiên?
- Có tăng doanh thu quy thuộc nhờ attribution lookback khác mà không tăng doanh thu thật?
- Có thiếu tác động tiêu cực dài hạn như complaint, churn, refund ngoài cửa sổ?

**ROAS lớn không đảm bảo incremental profit lớn.** Nếu muốn ra quyết định nhân quả về mở ngân sách, nên thử **holdout, geo experiment, incrementality test** hoặc thiết kế phù hợp, có kiểm tra giả định và tác động dài hạn.

## 27. Ví dụ margin: kênh nào còn đóng góp sau quảng cáo?

Một ví dụ **giả định độc lập về giả định tài chính**, dùng **chính số doanh thu final 340/240 triệu** của fixture nhưng bổ sung **tỷ lệ contribution margin trước media spend = 40% cho cả hai kênh**.

| Kênh | Net revenue, triệu | Contribution trước ads (40%) | Spend, triệu | Contribution sau ads |
| --- | ---: | ---: | ---: | ---: |
| **Paid Search** | 340 | 136 | 120 | **16** |
| **Paid Social** | 240 | 96 | 80 | **16** |
| **Tổng** | 580 | 232 | 200 | **32** |

Ở cùng margin 40%, ngưỡng ROAS hòa vốn **trên contribution sau media spend** trong mô hình đơn giản:

\[
\mathrm{BreakEvenROAS}
=1/0{,}40
=\boxed{2{,}50x}.
\]

Search final **2,83x**, Social final **3,00x**, cả hai vượt 2,50x trong mô hình. Nhưng doanh thu và margin của kênh trong thực tế không nhất thiết giống nhau; chi phí chung, thuế, vận hành và lợi nhuận dài hạn chưa tự được tính.

### 27.1. ROAS cao hơn không có nghĩa đóng góp tuyệt đối cao hơn

Trong ví dụ, Social có ROAS cao hơn Search (**3,00x > 2,83x**), nhưng **cả hai có cùng 16 triệu VND contribution sau ads** do Search có doanh thu và spend lớn hơn. Vì vậy xếp hạng theo ROAS không thay thế kế hoạch phân bổ ngân sách dựa trên **đóng góp tăng thêm và độ co giãn**.

## 28. Thiết kế dashboard ROAS đã đối soát

Một dashboard vận hành tốt nên có ba tầng:

### 28.1. Tầng KPI

- `gross_attributed_revenue`, `net_order_cohort_revenue`, `spend`, `ROAS_prelim`, `ROAS_net_asof`, `ROAS_final`.
- Hiển thị **VND**, x hoặc % đúng loại; `as_of` và tuổi dữ liệu.
- Phân biệt `PROVISIONAL`, `MATURE`, `RESTATED`, `QUALITY_HOLD`.

### 28.2. Tầng đối soát

- Waterfall: **initial → cancel → refund → late positive → late negative → final**.
- Chi tiết theo kênh/campaign/sản phẩm với `order_cohort` và `attribution_version`.
- Bảng số adjustment, số đơn bị hủy/hoàn, tổng tác động tiền.
- Cảnh báo khi hủy/hoàn trùng `economic_impact_key`, thiếu `order_line_id`, FX sai hoặc negative abnormal.

### 28.3. Tầng quyết định

- So kênh **ở cùng maturity** và revenue basis.
- Hiển thị margin, chi phí khác và guardrail; ghi rõ **attributed ROAS ≠ incremental ROAS**.
- Lưu lịch sử snapshot và nguyên nhân restatement.
- Hạn chế công bố ô nhóm nhỏ có nguy cơ lộ danh tính hoặc nhầm thành báo cáo kế toán chính thức.

Đừng dùng cùng màu xanh “thành công” cho ROAS 3,5x vừa chốt D+2 và ROAS 2,9x đã chốt cuối kỳ nếu thiếu nhãn maturity.

## 29. Checklist QA trước khi công bố

| Câu hỏi | Điều kiện PASS | Nếu không đạt |
| --- | --- | --- |
| **Quần thể đơn đúng?** | Cùng `order_cohort`, khoảng nửa mở và loại test/order sai. | Không so được kỳ. |
| **Kênh gắn đúng?** | Attribution khóa tại đơn, version thống nhất. | Dòng refund/late gán nhầm kênh. |
| **Một khoản kinh tế một lần?** | Uniqueness `economic_impact_key` hoặc rule chuẩn hóa tương đương. | Hủy + cash refund bị trừ đôi. |
| **Partial refunds đúng tiền?** | Tổng giảm bằng giá trị thực trả, chưa được đảo trước. | Trừ toàn đơn dù hoàn một phần. |
| **Late revenue có thuộc kỳ?** | Có order/effective date và bằng chứng chưa nằm trong base. | Cộng doanh thu tháng khác hoặc đếm trùng. |
| **Kế toán và analytics tách basis?** | Chính sách recognized revenue và order-cohort rõ ràng. | Backdate doanh thu kế toán sai. |
| **Currency/taxes/discounts?** | Cùng VND, VAT/chiết khấu/shipping thống nhất. | Phóng đại tử số. |
| **Spend đã đối soát?** | Platform invoice/credit, mapping channel, đơn vị tiền tệ. | ROAS sai mẫu số. |
| **Snapshot đủ trưởng thành?** | Hết refund/return window phù hợp, watermark PASS. | So cohort trẻ với cohort già. |
| **Không lọc missing thành 0?** | Pending/quality hold có nhãn riêng. | ROAS giảm giả. |
| **Đối soát waterfall?** | Initial + signed adjustments = net mỗi kênh và tổng. | Sai nhóm hoặc trùng dòng. |
| **Nhãn quyết định đúng?** | Attributed ROAS không bị gọi causal incremental ROAS. | Quyết định ngân sách quá mức. |
| **Bảo mật?** | Có phân quyền financial data, hạn chế chi tiết đơn nhỏ. | Rò rỉ thông tin giao dịch. |

### 29.1. Những bất biến nên tự kiểm thử

Tại fixture:

\[
700-75-65+35-15=580,
\quad
340+240=580,
\]

\[
120+80=200,
\quad
580/200=2{,}90.
\]

Ngoài cân số, cần kiểm tra **event semantics, effective date, attribution và chất lượng nguồn**. Một phép cộng đúng có thể vẫn phản ánh **một lần hoàn tiền trùng** nếu các dữ liệu gốc bị ghi sai.

## 30. Những sai lầm thường gặp

1. **Dùng ROAS gross 3,50x để gọi là kết quả cuối**, bỏ qua hủy/hoàn muộn.
2. **Trừ cancellation rồi lại trừ cash refund cùng khoản doanh thu**, tạo net âm giả.
3. **Chỉ lọc `status='cancelled'` mà loại toàn bộ đơn có partial refund**, đánh mất phần doanh thu còn lại.
4. **Cộng late additions vốn đã nằm trong gross**, đếm trùng doanh thu.
5. **Gán late adjustment vào tháng `posted_at`** khi muốn ROAS theo cohort đơn gốc, làm sai hai kỳ.
6. **Backdate doanh thu kế toán** khi nghĩa vụ thực hiện thực tế thuộc kỳ sau.
7. **Gán refund theo kênh chạm gần ngày refund**, không đi theo attribution của đơn gốc.
8. **Cộng dashboard revenue của hai ad platforms** mà không giải quyết multi-attribution.
9. **Dùng VND spend và USD revenue** hoặc trộn giá trị gồm/chưa gồm VAT.
10. **Lấy trung bình ROAS kênh không trọng số** thay cho tổng revenue/tổng spend.
11. **Gọi spend=0 và revenue>0 là ROAS vô hạn**, thay vì `NA` và điều tra kỳ/cost.
12. **Coi không có dòng late revenue = 0** trong lúc pipeline lỗi hoặc chưa hết watermark.
13. **So D+2 tháng mới với final tháng cũ** và diễn giải chênh như hiệu quả thật.
14. **Ghi đè historical snapshot** mà không có version/restatement, mất audit trail.
15. **JOIN trực tiếp order_lines × refund_lines** gây nhân dòng.
16. **Chỉ dedup theo `adjustment_id`** mà bỏ qua hai nguồn phát **cùng tác động kinh tế** với ID khác.
17. **Chỉ nhìn ROAS mà bỏ contribution margin**, tăng ngân sách vào kênh lỗ.
18. **Coi ROAS quy thuộc là hiệu ứng nhân quả**, bỏ qua khách sẽ tự mua và selection bias.
19. **Không xem refund lag/chargeback lag theo kênh**, khiến kênh về chậm bị đánh giá sai.
20. **Gọi “final” không có cutoff/SLA**, rồi âm thầm sửa số trong báo cáo tháng trước.
21. **Đếm tiền phí chargeback như refund revenue lần hai**, trộn phí vận hành vào doanh thu thuần.
22. **Tô màu/đưa khuyến nghị tăng ngân sách từ ROAS provisional**, không nhãn maturity và guardrail.

## 31. Bài tập vận dụng

**Bài 1–16** dùng đúng bảng ví dụ hai kênh tháng 09/2026. **Bài 17–20** là tình huống độc lập/thiết kế và không cộng thêm số tiền vào 700 triệu của ví dụ chính.

1. Nêu tử số và mẫu số của ROAS theo quy ước bài; ý nghĩa của snapshot `as_of` là gì?
2. Tính ROAS sơ bộ Paid Search, Paid Social và toàn kênh.
3. Tính doanh thu Search sau khi chỉ trừ hủy **45** và hoàn **25**, trước điều chỉnh muộn.
4. Tính doanh thu Social sau khi chỉ trừ hủy **30** và hoàn **40**, trước điều chỉnh muộn.
5. Tính tác động ròng của hai khoản late của Search (**+15**, **−5**) và Social (**+20**, **−10**).
6. Tính doanh thu cuối của từng kênh và tổng, xác nhận công thức **700 − 75 − 65 + 35 − 15**.
7. Tính final ROAS của Search, Social và tất cả kênh.
8. ROAS toàn kênh giảm từ 3,50x xuống 2,90x bao nhiêu **x**, và bao nhiêu **% tương đối so số sơ bộ**?
9. Vì sao trung bình không trọng số giữa final ROAS Search và Social không bằng final ROAS toàn kênh?
10. Ở snapshot 03/10, 15/11 và 15/12, doanh thu tổng và ROAS theo giả định fixture lần lượt là bao nhiêu?
11. Tính chênh ROAS Social từ sau hủy/hoàn **2,875x** tới bản final; điều chỉnh muộn ròng đóng góp bao nhiêu triệu?
12. Nếu **spend Social tăng từ 80 lên 100 triệu** nhưng net revenue Social vẫn 240 triệu, ROAS Social mới là bao nhiêu? Đây là ví dụ giả định thay spend, không sửa fixture gốc.
13. Vì sao cần giữ `order_placed_at`/`economic_effective_at` riêng với `posted_at` và `accounting_period`?
14. Vì sao cancellation −75 và refund −65 trong ví dụ được phép cộng cả hai khoản? Điều kiện nào khiến phép đó sai?
15. Tính tỷ lệ giảm ROAS sơ bộ→final của riêng Search theo đơn vị **x** và Social theo **x**.
16. Nếu contribution margin trước quảng cáo = 40% ở cả hai kênh, tính contribution sau ads của Search, Social, tổng và ROAS hòa vốn của mô hình đơn giản.
17. **Tình huống độc lập:** một đơn doanh thu sơ bộ 1.000.000 VND bị hủy toàn bộ; nguồn ghi revenue reversal −1.000.000 và chi hoàn cash −1.000.000. Doanh thu thuần đúng là bao nhiêu và tại sao?
18. **Tình huống độc lập:** một đơn doanh thu sơ bộ 1.200.000 VND, chỉ hoàn một phần 300.000 VND và chưa hủy phần khác. Net revenue còn bao nhiêu?
19. Thiết kế **tối thiểu năm trường** trong adjustment ledger để tính đúng ROAS as-of, chống đếm đôi và giữ attribution. Viết hai invariant QA.
20. Viết báo cáo 4–6 câu nêu **ROAS sơ bộ, ROAS đã điều chỉnh, tác động hủy/hoàn/late**, giới hạn accounting và attribution, và khuyến nghị kiểm chứng trước khi tăng ngân sách.

### Tự đối chiếu

1. Tử số là **net attributed revenue theo cohort và snapshot**, mẫu số là **ad spend cùng kênh/kỳ, cùng currency**. `as_of` chỉ dữ liệu đã được nạp/đối soát **trước thời điểm chốt**.
2. Search \(400/120=\boxed{3,33x}\); Social \(300/80=\boxed{3,75x}\); tổng \(700/200=\boxed{3,50x}\).
3. Search \(400-45-25=\boxed{330\text{ triệu}}\), ROAS tạm \(330/120=\boxed{2,75x}\).
4. Social \(300-30-40=\boxed{230\text{ triệu}}\), ROAS tạm \(230/80=\boxed{2,875x}\).
5. Search \(+15-5=\boxed{+10\text{ triệu}}\); Social \(+20-10=\boxed{+10\text{ triệu}}\); tổng late ròng **+20 triệu**.
6. Search \(400-45-25+15-5=\boxed{340\text{ triệu}}\). Social \(300-30-40+20-10=\boxed{240\text{ triệu}}\). Tổng \(340+240=\boxed{580\text{ triệu}}\), bằng \(700-75-65+35-15\).
7. Search \(340/120\approx\boxed{2,83x}\); Social \(240/80=\boxed{3,00x}\); tổng \(580/200=\boxed{2,90x}\).
8. Chênh tuyệt đối \(3,50-2,90=\boxed{0,60x}\); giảm tương đối \(0,60/3,50\approx\boxed{17,14\%}\). Không gọi là 0,60 điểm phần trăm.
9. Spend Search **120**, Social **80**, nên ROAS gộp cần \((340+240)/(120+80)=2,90x\), không phải trung bình tỷ số xấp xỉ **2,92x**.
10. **03/10:** revenue **700**, ROAS **3,50x**. **15/11:** revenue **560**, ROAS **2,80x**. **15/12:** revenue **580**, ROAS **2,90x**; đơn vị triệu VND, theo ledger và cutoff giả định.
11. Late Social \(+20-10=\boxed{+10\text{ triệu}}\). Chênh ROAS \(240/80-230/80=10/80=\boxed{+0,125x}\).
12. Nếu chỉ thay spend Social: \(240/100=\boxed{2,40x}\). Kết quả giả định độc lập với fixture Spend=80, không cộng thêm chi phí vào bảng đã chốt.
13. `effective_at/order_placed_at` xác định **kỳ kinh tế/cohort**, `posted_at` xác định **snapshot nào biết dữ liệu**, `accounting_period` xác định **kỳ ghi nhận theo chính sách kế toán**. Chúng có thể khác nhau hợp lệ.
14. Trong fixture, các khoản hủy và hoàn **không chồng lấn tác động kinh tế**. Nếu refund cash đã là bước hoàn tiền của đơn được cancellation reversal đầy đủ, trừ thêm sẽ **double count**.
15. Search sơ bộ \(400/120\approx3,333x\) trừ final \(340/120\approx2,833x\) ⇒ giảm **0,50x**. Social \(3,75x-3,00x=\boxed{0,75x}\).
16. Search \(0,4(340)-120=\boxed{16\text{ triệu}}\), Social \(0,4(240)-80=\boxed{16\text{ triệu}}\), tổng **32 triệu**. Hòa vốn \(1/0,4=\boxed{2,50x}\) với cùng giả định margin và không có chi phí khác.
17. Net revenue \(\boxed{0\text{ VND}}\). Cancellation đã đảo **1.000.000 VND doanh thu**; cash refund là **dòng tiền của cùng nghĩa vụ**, không phải revenue reversal thứ hai.
18. \(1.200.000-300.000=\boxed{900.000\text{ VND}}\). Không giảm toàn bộ doanh thu chỉ vì nhãn partially refunded.
19. Ví dụ: `adjustment_id`, `economic_impact_key`, `order_line_id`, `signed_revenue_vnd`, `effective_order_cohort`, `posted_at`, `channel_attribution`, `attribution_version`, `reason`, `quality_status`. Hai invariant: **một economic impact chỉ tạo revenue adjustment một lần**; **initial + sum(signed adjustments) = final per channel/cohort**, cộng tất cả kênh bằng tổng đã đối soát. Có thể thêm yêu cầu **refund không vượt phần doanh thu đủ điều kiện** nếu không có lý do kế toán đặc biệt.
20. Ví dụ: “Với cohort đơn 09/2026 giả định, **chi quảng cáo 200 triệu VND** và **doanh thu quy thuộc sơ bộ 700 triệu** cho ROAS **3,50x**. Các khoản hủy **−75 triệu** và hoàn **−65 triệu** đưa doanh thu về **560 triệu**, sau đó ghi nhận muộn dương **+35** và correction âm **−15** làm doanh thu đã đối soát **580 triệu**, ROAS final **2,90x**. Search final đạt khoảng **2,83x**, Social **3,00x** dưới cùng attribution và revenue basis. Đây là **order-cohort net attributed revenue**, không tự đồng nhất với doanh thu sổ cái theo kỳ ghi nhận, cũng không chứng minh quảng cáo tạo toàn bộ doanh thu quy thuộc. Trước khi tăng ngân sách, cần đối soát chống trùng hủy/hoàn, chốt watermark/spend, kiểm tra margin và ước lượng incrementality bằng thiết kế phù hợp.”

## Ghi nhớ

**ROAS sau hủy đơn, hoàn tiền và ghi nhận muộn phải được tính từ một sổ tác động doanh thu có dấu, không chồng lấn, đúng cohort và đúng snapshot.** Công thức thực hành là **revenue sơ bộ − hủy − hoàn (không trùng nhau) + late additions − late corrections**, rồi chia **ad spend đã đối soát** ở cùng kỳ, kênh, currency và attribution version. Trong ví dụ, doanh thu **700 → 580 triệu VND**, chi quảng cáo **200 triệu**, nên ROAS **3,50x sơ bộ → 2,90x đã đối soát**; Search **2,83x**, Social **3,00x**. Hãy phân biệt **ngày phát sinh kinh tế, ngày nạp dữ liệu và kỳ ghi nhận kế toán**; không trừ hai lần cancellation và cash refund, không tự backdate sổ cái, không so cohort khác maturity và không coi **attributed ROAS** là **lợi nhuận hoặc causal incremental ROAS**. Kết luận có giá trị là kết luận **đối soát được, ghi rõ giả định và dẫn tới bước kiểm chứng phù hợp**.
