# Tính chi phí cho một khách tiềm năng đủ điều kiện và một khách hàng mới

> **Kết luận cần nhớ:** Một kênh có nhiều lead giá rẻ chưa chắc tạo ra nhiều **lead đủ điều kiện** hay **khách hàng mới**. Để đánh giá hiệu quả marketing, hãy xác định cùng một **cohort acquisition**, cùng phạm vi **chi phí**, cùng hợp đồng phân loại **qualified lead** và **new customer**, rồi tính **CPQL = chi phí thu hút / số qualified leads** và **CAC = chi phí thu hút / số khách hàng mới**. Mẫu số sai, attribution chồng lấn hoặc conversion chưa đủ thời gian trưởng thành có thể đảo ngược thứ hạng kênh.

Bài thuộc chương **Hiệu quả kênh marketing** của module **DATA_ANALYTICS**. Trong phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đề xuất hành động có căn cứ. Bài này thực hành cách biến câu hỏi “Kênh nào thu hút được khách hàng với chi phí tốt?” thành phép tính minh bạch, có thể kiểm toán và có giới hạn diễn giải rõ ràng.

**Sau bài học, bạn có thể:**

1. Phân biệt **CPL thô**, **cost per valid lead**, **CPQL (cost per qualified lead)** và **CAC (customer acquisition cost)**.
2. Xác định đơn vị lead, **lead đủ điều kiện**, **khách hàng mới**, cửa sổ cohort, thời hạn qualification/conversion, attribution và scope chi phí.
3. Từ ví dụ bốn kênh, đối soát **2.150 lead records → 1.700 leads hợp lệ → 575 qualified leads → 140 khách hàng mới**, với **88 triệu VND chi phí acquisition**.
4. Tính **CPQL và CAC theo kênh**, rates từng tầng funnel, tổng theo **tổng tử số / tổng mẫu số** thay vì trung bình không trọng số.
5. Nhận diện bẫy: event lặp, thiếu xác thực chất lượng, returning customers, cross-channel double count, thời gian chuyển đổi chưa trưởng thành, lead mix và thiếu chi phí.
6. Tái hiện bảng bằng **Python/pandas**, **R** và SQL; kiểm tra sự nhất quán số học và độ nhạy theo định nghĩa.
7. Chuyển kết quả mô tả thành **khuyến nghị kiểm chứng được**, không nhầm CAC quan sát với **incremental CAC** hay lợi nhuận.

**Tất cả kênh, khoản tiền, số lượng lead và kết quả trong bài đều là ví dụ giả định để học tập**, không phải số liệu hoạt động thật. Trong bảng chi phí, đơn vị là **triệu VND**; trong bảng chi phí trên một đối tượng (CPQL/CAC), đơn vị là **nghìn VND/đối tượng**, trừ khi ghi rõ.

## 1. Câu hỏi kinh doanh: nhiều lead hay nhiều khách thật?

Một ứng dụng cho thuê chỗ ở chạy bốn nguồn acquisition trong tháng 9:

- **Paid Search:** người dùng có nhu cầu tìm nhà qua tìm kiếm trả phí.
- **Paid Social:** quảng cáo trên mạng xã hội.
- **Partnerships:** referral từ đối tác; có phí giới thiệu và kích hoạt.
- **Organic Content:** SEO/nội dung hữu ích; không mua media nhưng vẫn có chi phí sản xuất và vận hành.

Nhà quản lý hỏi:

> “Với mỗi một triệu đồng chi cho từng kênh, chúng ta tạo được bao nhiêu khách hàng tiềm năng đủ điều kiện và bao nhiêu khách hàng thực sự hoàn tất booking đầu tiên?”

Nếu chỉ báo `cost / form_submissions`:

- Người nhấn nhiều form có thể nhập dữ liệu rác hoặc gửi lặp.
- Một lead có thể không thuộc thị trường/năng lực phục vụ.
- Một khách có thể đã từng booking, không phải **new customer**.
- Booking được hoàn tất muộn hơn lead creation; cohort cuối tháng cần **thời gian để chuyển đổi**.
- Một người có thể đi qua nhiều kênh. Cộng conversion của từng dashboard quảng cáo có thể tạo **nhiều lần ghi nhận cho một khách hàng**.

Chúng ta cần một **funnel có khóa, thời gian và định nghĩa rõ**, sau đó mới so sánh chi phí.

## 2. Bốn đại lượng dễ bị gọi nhầm là “CPL”

Giả sử `C` là chi phí marketing đã quy về một kênh/cohort:

| Chỉ số | Công thức | Mẫu số và câu hỏi |
|---|---|---|
| **Cost per raw lead record** | `C/N_{\mathrm{raw}}` | Giá trên mỗi **record** tiếp nhận; nhạy với retry/spam |
| **Cost per valid unique lead** | `C/N_{\mathrm{valid}}` | Giá trên một **người/lead hợp lệ** sau dedup và kiểm tra |
| **CPQL (cost per qualified lead)** | `C/N_{\mathrm{qualified}}` | Giá trên một lead **đạt chuẩn nghiệp vụ** trong cửa sổ |
| **CAC (cost per new customer)** | `C/N_{\mathrm{new}}` | Giá trên một **khách hàng mới thật sự** theo event contract |

Dùng ký hiệu:

\[
\boxed{\mathrm{CPQL}_c=
\frac{C_c}{Q_c}},
\qquad
\boxed{\mathrm{CAC}_c=
\frac{C_c}{A_c}},
\]

trong đó `c` là kênh; `Q_c` là số lead **đủ điều kiện duy nhất**; `A_c` là số **khách hàng mới duy nhất**, được attribution cho kênh `c`.

Nên ghi rõ **CPQL** thay vì chỉ nói “CPL”, vì **CPL** trong nhiều hệ thống chỉ có nghĩa **cost per lead**, không nói lead đã qualified hay chưa.

### 2.1. Quan hệ giữa CPQL, CAC và funnel

Khi toàn bộ new customers trong bài được sinh từ đúng tập qualified leads và mỗi người chỉ đếm một lần:

\[
p_{Q\to A,c}=\frac{A_c}{Q_c}.
\]

Khi `Q_c>0,A_c>0`:

\[
\boxed{\mathrm{CAC}_c=
\frac{\mathrm{CPQL}_c}{p_{Q\to A,c}}}.
\]

Ví dụ: CPQL = 150 nghìn và 25% qualified leads thành khách hàng mới:

\[
\mathrm{CAC}=150/0{,}25=600
\text{ nghìn VND/new customer}.
\]

Quan hệ đại số này chỉ giữ đúng khi **phạm vi chi phí, population, attribution và cửa sổ** của hai metrics đồng nhất. Nếu CAC gồm khách không từng đi qua trạng thái qualified, hoặc CPQL tính trên tập lead của một kỳ khác, không được dùng `Q/A` như tỉ lệ chuyển đổi phễu đơn giản.

### 2.2. Khi mẫu số bằng zero

Nếu `Q_c=0`, **CPQL không xác định**; không hiển thị `0` để ngụ ý “miễn phí”. Tương tự, `A_c=0` thì **CAC không xác định**, dù có chi tiền. Dashboard nên hiển thị **N/A**, kèm `C_c`, counts và cảnh báo cỡ mẫu, thay vì bỏ dòng kênh.

## 3. Hợp đồng đo lường: một cohort acquisition đã trưởng thành

Chúng ta chốt **cohort lead creation trong tháng 9/2026** (giờ Việt Nam):

\[
W_{\mathrm{lead}}=
[\text{01/09/2026 00:00},\ \text{01/10/2026 00:00}).
\]

**Ngày snapshot để chốt kết quả:** **01/11/2026 00:00, Asia/Ho_Chi_Minh**. Khoảng này đủ để theo dõi những lead cuối ngày 30/09 thêm 30 ngày.

| Thành phần | Định nghĩa trong bài | Cần giữ nhất quán |
|---|---|---|
| **Population** | Người/đầu mối tiềm năng **duy nhất**, chưa có booking completed trước lead creation, gia nhập cohort tháng 9 | Mỗi người có một `person_id` logic; first-purchase history được kiểm tra |
| **Raw record** | Một form/webhook/referral record ban đầu | Có thể lặp cùng người |
| **Valid lead** | Một người còn lại sau identity dedup và kiểm tra dữ liệu hợp lệ | Không cộng người bị spam/không liên lạc được |
| **Qualified lead** | Valid lead đạt quy tắc `quality_v1` **trong 7 ngày kể từ lead creation** | Một người **qualified tối đa một lần** |
| **New customer** | Người chưa từng có booking completed trước đó, có **first-ever completed paid booking** trong **30 ngày từ lead creation**, và **sau khi đạt qualified** | Một người **new tối đa một lần** |
| **Primary channel** | Kênh acquisition gắn lúc first eligible lead touch theo quy tắc mô phỏng | Một người chỉ thuộc **một kênh** |
| **Cost** | Acquisition costs tháng 9 **được phân bổ cho cohort tháng 9** theo policy ở mục 4 | Không đưa chi phí unrelated retargeting vào mà không phân bổ |
| **Reporting cutoff** | 01/11/2026 00:00 +07, với dữ liệu backend được chốt nhất quán | Đã qua 7 ngày qualification + 30 ngày conversion |
| **Numerator events** | Trạng thái có thẩm quyền trong CRM và booking backend | Không dùng click/lead_status thiếu xác nhận |

**Chính sách giả định để làm số học:** Tất cả khách hàng mới được tính đều **đã qualified trong tối đa 7 ngày**, rồi hoàn tất first booking trong tối đa 30 ngày **kể từ lead creation**. Một khách đặt trước khi được qualified **không** được tính vào chuỗi `Q\to A` của ví dụ; hệ thống thực tế có thể có hành trình khác và cần định nghĩa riêng.

**Giả định bổ sung về population:** Toàn bộ valid leads trong ví dụ là **prospects chưa từng có completed booking trước lead entry**, được đối chiếu với lịch sử backend. Nếu chiến dịch có cả khách quay lại, phải tách returning customers khỏi new-customer acquisition cohort hoặc đổi tên estimand; không gọi repeat bookings của khách cũ là khách hàng mới.

### 3.1. Qualified lead là tiêu chí trước kết quả bán hàng

Trong tình huống thuê nhà, một `quality_v1` minh họa có thể yêu cầu:

1. Định danh/liên hệ hợp lệ và không bị đánh dấu spam.
2. Có nhu cầu tìm thuê xác nhận được, không phải gửi form nhầm.
3. Khu vực cần thuê nằm trong thị trường sản phẩm có khả năng phục vụ.
4. Ngân sách và thời gian tìm thuê đủ cụ thể để tư vấn/gợi ý.
5. Đủ điều kiện liên hệ theo consent/contact policy.

Tiêu chí và mốc đánh giá **được cố định trước khi xem first booking**. Không định nghĩa “qualified = đã booking”, vì khi đó `Q=A` theo cấu trúc và CPQL mất vai trò đo chất lượng đầu vào.

Một lead đủ điều kiện có thể **chưa booking** vì chưa thấy nhà phù hợp hoặc nhu cầu còn đang cân nhắc. Và một người booking không nhất thiết đã được CRM gắn qualified đúng hạn; không đồng nhất hai nhãn.

### 3.2. Khách hàng mới khác tài khoản mới

Một người tạo tài khoản hôm nay nhưng từng đặt booking qua guest checkout trước đó **không phải first-ever customer** theo định nghĩa bài này. Cần identity resolution/history từ nguồn booking đáng tin.

Nếu KPI khác là **first signup**, hãy đổi tên thành `cost per new registered account`, không gọi là CAC first booking.

## 4. Phạm vi chi phí: không chỉ là tiền quảng cáo

Ta quy chi phí **hạch toán/đã phân bổ tới lead cohort tháng 9** theo kênh, đơn vị **triệu VND**:

| Kênh | Paid media | Referral/partner fee | Creative/activation | Tools/ops/agency | **Total C** |
|---|---:|---:|---:|---:|---:|
| **Paid Search** | **24** | 0 | 3 | 3 | **30** |
| **Paid Social** | **18** | 0 | 4 | 2 | **24** |
| **Partnerships** | 0 | **12** | 3 | 3 | **18** |
| **Organic Content** | 0 | 0 | **10** | 6 | **16** |
| **Tổng** | **42** | **12** | **20** | **14** | **88** |

Đây là **acquisition spend** theo một policy chung, không phải toàn bộ chi phí doanh nghiệp. Chẳng hạn chi phí onboarding sau booking, chi phí hỗ trợ thường kỳ và fulfillment chưa chắc thuộc marketing CAC theo hợp đồng này.

**Những điều phải hỏi trước khi đem CAC vào tài chính:**

- Phí agency, creative, SaaS, hoa hồng referral, nhân sự marketing được tính hay chỉ media spend?
- Một tài sản nội dung dùng cho nhiều tháng được **phân bổ** thế nào? Đừng đẩy toàn bộ chi phí một lần vào tháng có ít conversion mà không giải thích.
- Chi phí retargeting **khách cũ** có bị trộn vào acquisition cohort không?
- Chi phí theo lead cohort có thực sự được quy về tháng 9 hay chỉ là chi phí thanh toán trong tháng?
- Khoản credit, thuế, hoàn phí quảng cáo, chi phí chung của nhiều kênh được phân bổ ra sao để **không đếm hai lần**?
- Organic Content có paid media = 0 nhưng vẫn **16 triệu** nội dung/vận hành: **organic không đồng nghĩa free**.

### 4.1. Scope báo cáo phải xuất hiện ngay cạnh con số

Một con số `CAC=600.000 VND` chưa đầy đủ nếu không có nhãn:

> “**Cohort-attributed acquisition CAC (blended media + allocated acquisition operations)**; kênh Paid Search; lead cohort 01–30/09/2026; first completed booking trong 30 ngày; cutoff 01/11/2026; chi phí phân bổ 30 triệu VND.”

Nếu chỉ muốn theo dõi **media-only CAC** cho vận hành quảng cáo, được, nhưng phải đặt tên khác và không so trực tiếp với **fully loaded acquisition CAC**.

## 5. Từ lead records tới qualified lead và khách hàng mới

Bộ dữ liệu giả định đầu vào của một pipeline đã có trạng thái đối soát:

| Kênh | Raw lead records | Trùng người/record | Invalid/spam sau dedup | **Valid unique leads V** | **Qualified Q** | **New customers A** |
|---|---:|---:|---:|---:|---:|---:|
| **Paid Search** | **600** | **40** | **60** | **500** | **200** | **50** |
| **Paid Social** | **800** | **100** | **100** | **600** | **120** | **24** |
| **Partnerships** | **300** | **20** | **30** | **250** | **150** | **45** |
| **Organic Content** | **450** | **50** | **50** | **350** | **105** | **21** |
| **Tổng** | **2.150** | **210** | **240** | **1.700** | **575** | **140** |

**Cách đọc các cột:**

- `Raw` là **records**, không nhất thiết là số người.
- `Duplicate` loại bản tiếp nhận lặp, sau khi đã xác minh identity; mỗi người chỉ thuộc một kênh acquisition primary.
- `Invalid` là người/lead không hợp lệ còn lại **sau dedup**, nên `V=Raw-Duplicate-Invalid`.
- `Q` là tập con của `V`, được xác nhận **trong 7 ngày**.
- `A` là tập con của `Q`, những người **first-ever completed booking trong 30 ngày**.
- Không dùng con số `A` từ dashboard quảng cáo nếu có thể một booking được multiple attribution ghi công ở nhiều kênh.

### 5.1. Đối soát hai tầng cần PASS

\[
\begin{aligned}
\sum \mathrm{Raw}
&=600+800+300+450=\boxed{2.150},\\
\sum \mathrm{Duplicate}
&=40+100+20+50=\boxed{210},\\
\sum \mathrm{Invalid}
&=60+100+30+50=\boxed{240},\\
\sum V
&=2.150-210-240=\boxed{1.700}.
\end{aligned}
\]

\[
\sum Q=200+120+150+105=\boxed{575},
\qquad
\sum A=50+24+45+21=\boxed{140}.
\]

Với bộ số này: `0\le A_c\le Q_c\le V_c\le Raw_c` và `V_c=Raw_c-Duplicate_c-Invalid_c` ở mọi kênh. Nếu kiểm tra không khớp, chưa được tính tỷ lệ như số liệu đã nghiệm thu.

### 5.2. Một khách đi qua hai kênh xử lý ra sao?

Ví dụ độc lập: khách X xem Paid Search vào ngày 5, nhấp Paid Social ngày 7, và đặt booking ngày 10. Nếu cả hai kênh được ghi `A=1` thì **tổng theo channel vượt số người mua duy nhất**.

Trong ví dụ chính dùng **single-touch acquisition attribution**: khóa `primary_channel` cho người **một lần** theo **first eligible lead touch** (sau khi xử lý trùng/identity) và dùng cùng khóa đó cho Q và A. Các báo cáo multi-touch có thể chia **tín dụng phân số** nhưng phải thay đổi định nghĩa đếm; không cộng full credit thành “số khách hàng mới duy nhất”.

## 6. Công thức tính cost per valid lead, CPQL và CAC

Với `C_c` tính bằng **triệu VND**, còn `V,Q,A` là số người:

\[
\boxed{
\mathrm{CostPerValidLead}_c\;(\text{nghìn VND})
=\frac{1000\,C_c}{V_c}
}
\]

\[
\boxed{
\mathrm{CPQL}_c\;(\text{nghìn VND})
=\frac{1000\,C_c}{Q_c},
\qquad
\mathrm{CAC}_c\;(\text{nghìn VND})
=\frac{1000\,C_c}{A_c}.
}
\]

**Đơn vị:** `1` triệu VND = `1.000` nghìn VND. Không quên nhân 1.000 khi bảng chi phí có đơn vị triệu còn kết quả muốn là nghìn.

### 6.1. Worked example — Paid Search

Paid Search có `C=30` triệu, `Raw=600`, `V=500`, `Q=200`, `A=50`.

- Cost per raw record: `30.000/600=50` nghìn VND/record.
- Cost per valid lead: `30.000/500=60` nghìn VND/valid lead.
- **CPQL:** `30.000/200=\boxed{150}` nghìn VND/qualified lead.
- **CAC:** `30.000/50=\boxed{600}` nghìn VND/new customer.

Funnel conversion:

\[
p_{V\to Q}=\frac{200}{500}=\boxed{40\%},
\qquad
p_{Q\to A}=\frac{50}{200}=\boxed{25\%}.
\]

\[
p_{V\to A}=\frac{50}{500}=\boxed{10\%}.
\]

Đối soát:

\[
\mathrm{CAC}=\frac{150}{25\%}
=\boxed{600\text{ nghìn VND}}.
\]

### 6.2. Worked example — Paid Social

Paid Social có `C=24` triệu, `Raw=800`, `V=600`, `Q=120`, `A=24`:

- Cost per raw record: `24.000/800=30` nghìn.
- Cost per valid lead: `24.000/600=40` nghìn.
- **CPQL:** `24.000/120=\boxed{200}` nghìn.
- **CAC:** `24.000/24=\boxed{1.000}` nghìn (tức **1 triệu VND/customer**).
- Valid→Qualified = `120/600=\boxed{20\%}`.
- Qualified→Customer = `24/120=\boxed{20\%}`.
- Valid→Customer = `24/600=\boxed{4\%}`.

**Bẫy kinh doanh:** Paid Social có raw-lead cost **30 nghìn**, thấp hơn Search **50 nghìn**, nhưng CAC thực tế theo định nghĩa lại **1.000 nghìn** so với Search **600 nghìn**. Kết luận “Social hiệu quả hơn vì CPL rẻ” là sai với mục tiêu **khách hàng mới**.

## 7. Kết quả đầy đủ theo bốn kênh

Tất cả các ô sau tính từ cùng hai bảng ở mục 4–5. Làm tròn **hai chữ số thập phân** khi cần; phép kiểm toán dùng số chưa làm tròn.

| Kênh | C (triệu VND) | V | Q | A | **Cost/valid (nghìn)** | **CPQL (nghìn)** | **CAC (nghìn)** |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Paid Search** | **30** | 500 | 200 | 50 | **60,00** | **150,00** | **600,00** |
| **Paid Social** | **24** | 600 | 120 | 24 | **40,00** | **200,00** | **1.000,00** |
| **Partnerships** | **18** | 250 | 150 | 45 | **72,00** | **120,00** | **400,00** |
| **Organic Content** | **16** | 350 | 105 | 21 | **45,71** | **152,38** | **761,90** |
| **Tổng / blended** | **88** | **1.700** | **575** | **140** | **51,76** | **153,04** | **628,57** |

**Chuyển đổi theo tầng:**

| Kênh | Valid → Q | Q → New | Valid → New |
|---|---:|---:|---:|
| **Paid Search** | **40%** | **25%** | **10%** |
| **Paid Social** | **20%** | **20%** | **4%** |
| **Partnerships** | **60%** | **30%** | **18%** |
| **Organic Content** | **30%** | **20%** | **6%** |
| **Tổng / blended** | **33,82%** | **24,35%** | **8,24%** |

### 7.1. Partnerships rẻ nhất theo CAC, nhưng chưa đủ để chuyển toàn bộ ngân sách

`CAC_{\mathrm{Partners}}=18.000/45=400` nghìn VND, thấp hơn Search 600, Organic 761,90 và Social 1.000. Tuy vậy, kênh đối tác có thể có **năng lực mở rộng hạn chế**, phụ thuộc chất lượng đối tác, mức hoa hồng thay đổi theo volume và tỷ lệ hủy/hoàn sau booking.

**CAC bình quân thấp ở volume hiện tại không đảm bảo marginal CAC thấp khi tăng ngân sách.** Phải phân biệt average observed CAC với incremental response khi scale.

### 7.2. Organic Content không phải “CAC bằng 0”

Organic Content không có paid media, nhưng đã được phân bổ **16 triệu VND** cho nội dung, công cụ và vận hành. Do đó:

\[
\mathrm{CPQL}_{\mathrm{Organic}}
=\frac{16.000}{105}\approx\boxed{152{,}38},
\quad
\mathrm{CAC}_{\mathrm{Organic}}
=\frac{16.000}{21}\approx\boxed{761{,}90}
\]

nghìn VND. Nếu không thể phân bổ chi phí content một cách đáng tin, cần nêu **công thức và giới hạn cost scope**, không tự báo CAC = 0.

## 8. Tổng theo **tử số/tổng mẫu số**, không phải trung bình CAC của các kênh

Với bốn kênh không trùng attribution và chi phí không bị đếm lặp:

\[
\boxed{
\mathrm{CPQL}_{\mathrm{blended}}
=\frac{\sum_c C_c}{\sum_c Q_c}
=\frac{88.000}{575}
\approx153{,}04\text{ nghìn VND}
}
\]

\[
\boxed{
\mathrm{CAC}_{\mathrm{blended}}
=\frac{\sum_c C_c}{\sum_c A_c}
=\frac{88.000}{140}
\approx628{,}57\text{ nghìn VND}
}
\]

Không lấy trung bình cộng **không trọng số** của bốn CAC:

\[
\frac{600+1.000+400+761{,}90}{4}
\approx690{,}48\text{ nghìn VND}.
\]

`690,48` là **trung bình bốn kênh**, không phải chi phí tổng trên một khách hàng mới. Muốn tính blended CAC, phải dùng **tổng chi phí chia tổng unique attributed new customers**.

Tương tự, trung bình cộng bốn CPQL `(150+200+120+152{,}38)/4≈155{,}60` không phải CPQL blended `153{,}04`.

### 8.1. Sự khác biệt do trọng số và cơ cấu kênh

Với `\mathrm{CAC}_c=C_c/A_c`, blended CAC tương đương trung bình **có trọng số theo số khách hàng mới**:

\[
\mathrm{CAC}_{\mathrm{blended}}
=\sum_c
\frac{A_c}{\sum_j A_j}
\mathrm{CAC}_c.
\]

Điều kiện là `A_c>0` cho các hạng có công thức này. Kênh tạo nhiều khách mới có trọng số lớn, không phải mỗi kênh đúng 25%. Nếu kênh tăng/giảm tỷ trọng, blended CAC có thể thay đổi **mặc dù CAC của từng kênh giữ nguyên**. Muốn giải thích biến động theo thời gian, hãy phân rã **within-channel** và **channel-mix**, tránh gán mọi thay đổi cho chất lượng chiến dịch.

## 9. Tính nhẩm và kiểm tra chéo bằng conversion rates

Trong funnel lồng nhau, từ định nghĩa:

\[
\mathrm{CAC}
=\frac{C}{A}
=\underbrace{\frac{C}{V}}_{\mathrm{cost/valid}}
\times
\underbrace{\frac{V}{Q}}_{1/p_{V\to Q}}
\times
\underbrace{\frac{Q}{A}}_{1/p_{Q\to A}}.
\]

Với Paid Search:

\[
60\times\frac{1}{0{,}4}\times\frac{1}{0{,}25}
=60\times2{,}5\times4
=\boxed{600}.
\]

Với Paid Social:

\[
40\times\frac{1}{0{,}2}\times\frac{1}{0{,}2}
=40\times5\times5
=\boxed{1.000}.
\]

**Ứng dụng:** Nếu CAC cao, phải phân biệt do `C/V` cao, do **valid→qualified conversion** thấp, hay do **qualified→customer conversion** thấp. Giảm media bid chưa chắc hiệu quả nếu vấn đề thực là lead không đủ điều kiện hoặc booking flow gây rơi rụng.

### 9.1. Lưu ý quan trọng về diễn giải nhân quả

Các identity ở trên là **đẳng thức đại số của một bảng cohort**, không phải bằng chứng rằng “tăng Q rate thêm 10% sẽ làm CAC giảm đúng 10%”. Thay đổi targeting có thể đổi giá media, volume, chất lượng lead và cả conversion; một can thiệp ảnh hưởng nhiều thành phần đồng thời.

**Không dùng CAC thấp nhất làm lý do đủ để tăng gấp đôi ngân sách**, nếu chưa xét năng lực scale, hiệu ứng nhân quả, lợi nhuận và uncertainty.

## 10. Kênh nào “tốt” tùy mục tiêu và tầng phễu

Từ số đã tính, những thứ hạng khác nhau đều có thể đúng:

| Nếu câu hỏi là… | Chỉ số ưu tiên | Tín hiệu từ bộ dữ liệu |
|---|---|---|
| Có lead record rẻ nhất? | Cost/raw record | **Paid Social: 30 nghìn/record** |
| Có valid lead rẻ nhất? | Cost/valid | **Paid Social: 40 nghìn/valid lead** |
| Có qualified lead rẻ nhất? | **CPQL** | **Partnerships: 120 nghìn/qualified lead** |
| Có new customer rẻ nhất? | **CAC** | **Partnerships: 400 nghìn/new customer** |
| Có nhiều qualified leads nhất? | `Q` tuyệt đối | **Paid Search: 200 qualified leads** |
| Có nhiều new customers nhất? | `A` tuyệt đối | **Paid Search: 50 new customers** |
| Tổng chi phí trên một khách mới? | **Blended CAC** | **628,57 nghìn/new customer** |

Câu “kênh nào hiệu quả nhất?” chỉ có nghĩa sau khi nói rõ:

1. **Mục tiêu**: qualified leads, new customers, contribution margin hay tăng trưởng thị trường.
2. **Phạm vi chi phí**: media-only, acquisition cost phân bổ hay chi phí đầy đủ.
3. **Tập khách hàng và thời gian**: cohort nào, đã qua 7/30 ngày trưởng thành chưa.
4. **Điểm ghi công**: primary acquisition, last-touch hay multi-touch.
5. **Giới hạn**: năng lực mở rộng, quality drift, channel supply và uncertainty.

### 10.1. CPQL thấp không luôn kéo theo CAC thấp

Khi `p_{Q\to A}` thấp, CPQL tốt vẫn có thể tạo CAC cao. Trong bảng:

- Partnerships: CPQL **120**, Q→New **30%**, nên CAC **400**.
- Organic: CPQL **152,38**, Q→New **20%**, nên CAC **761,90**.
- Paid Social: CPQL **200**, Q→New **20%**, nên CAC **1.000**.

Không được đánh giá đội marketing **chỉ theo CPQL** nếu mục tiêu cuối là khách mới. Ngược lại, khi volume rất nhỏ và conversion chưa trưởng thành, CAC có thể chưa ổn định; lúc đó CPQL có thể là **chỉ số dẫn dắt**, với giới hạn được nêu rõ.

### 10.2. Khối lượng khác hiệu suất trên mỗi người

Paid Search có **50 khách mới**, nhiều nhất; Partnerships chỉ có **45**, nhưng CAC thấp hơn. Không thể nói Partnerships “tốt hơn mọi phương diện”: một kênh có thể hiệu quả với quy mô nhỏ nhưng **không đủ inventory hoặc đối tác** để mang thêm 100 khách mới ở cùng mức giá.

## 11. Định nghĩa qualified lead phải gắn với năng lực phục vụ, không phải tỷ lệ đẹp

Trong sản phẩm thuê nhà, “lead đủ điều kiện” cần là **đầu mối có thể phục vụ và có ý định thuê có thể xác minh**, không chỉ là người để lại số điện thoại hoặc đã click quảng cáo.

Ví dụ `quality_v1` có thể gồm các cột:

| Thuộc tính | Kiểm tra | Lý do |
|---|---|---|
| `identity_valid` | Liên hệ/định danh hợp lệ; chống spam | Loại bot và dữ liệu rác |
| `market_supported` | Khu vực cần thuê nằm trong thị trường phục vụ | Không đếm cầu ngoài năng lực |
| `intent_confirmed` | Có mục tiêu thuê thực, không phải yêu cầu thử | Phù hợp sales engagement |
| `budget_range_known` | Khoảng ngân sách/nhu cầu đủ rõ | Hỗ trợ match inventory |
| `contact_allowed` | Contact permission hợp lệ | Không biến lead không thể chăm sóc thành QL |
| `qualified_at` | Đạt criteria trong **7 ngày từ lead time** | So cohort cùng cơ hội đánh giá |

**Quality rubric là một phần của metric contract.** Nếu tháng 10 đội sales đổi ngưỡng ngân sách hoặc ngừng xác minh nhu cầu thuê, Q count có thể tăng nhưng không phải chất lượng thật tăng. Chỉ so CPQL giữa các kỳ khi **rule version** và tỷ lệ thiếu dữ liệu tương thích.

### 11.1. Tránh qualification leakage

Không dùng **“đã booking”** hoặc “đã phát sinh revenue” làm tiêu chí xác định qualified lead **tại baseline**. Nếu làm vậy, CPQL trở thành một biến đổi của CAC, mất khả năng đo bước giữa funnel và gây **target leakage** khi xây mô hình dự báo.

Nếu qualification được thực hiện bởi nhân viên sales, cần đối soát:
- `qualified_at` trước first booking;
- người chưa được review khác người đã review nhưng không qualified;
- thời gian xử lý của từng channel có nhất quán;
- dữ liệu missing vì thiếu nhân sự không bị mặc định là “kém chất lượng”.

### 11.2. Một chỉ số dẫn dắt cần có guardrails

Thúc đẩy team giảm CPQL bằng mọi giá có thể dẫn tới tiêu chí QL lỏng hơn hoặc tăng chi ngân sách để săn lead dễ đủ điều kiện nhưng không booking. Nên đặt cạnh:

- Q→New conversion, CAC và số new customers;
- cancellation/refund rate của first bookings;
- CRM response time và tỷ lệ lead không được liên hệ;
- contribution margin/new customer;
- cost volume và độ bền của acquisition source.

## 12. Cohort maturity: không chia chi phí trưởng thành cho kết quả chưa đủ 30 ngày

**Trong bộ chính:** Lead được tạo trong tháng **09/2026**, qualification tối đa **7 ngày** và conversion thành new customer tối đa **30 ngày** từ lead creation. Snapshot **01/11/2026 00:00 +07** cho phép cả lead cuối ngày 30/09 có đủ hơn 30 ngày trước cutoff.

Nếu dashboard được xem ngày **01/10**, những lead tạo ngày 30/09 mới có **chưa đầy một ngày** để đặt booking; gọi người chưa booking là “không chuyển đổi trong 30 ngày” là sai.

### 12.1. Ví dụ độc lập về sai lệch maturity

Đây là **kịch bản khác**, không cộng vào bảng bốn kênh:

| Khoản mục | Snapshot 01/10 | Snapshot 01/11 |
|---|---:|---:|
| Cohort nguồn tháng 9 | Cùng một cohort | Cùng một cohort |
| Chi phí đã phân bổ cohort | **10 triệu VND** | **10 triệu VND** |
| Qualified leads đã xác nhận đủ kỳ | 50 (giả sử) | 50 |
| New customers đã thấy | **10** | **20** |
| “CAC nhìn thấy lúc này” | **1.000 nghìn** | **500 nghìn** |

Ở snapshot đầu, `10.000/10=1.000` nghìn chỉ là **cost per observed new customer so far**, không phải **final 30-day cohort CAC**. Khi conversion window trưởng thành, `10.000/20=500` nghìn. Mẫu khác nhau do **thời gian quan sát**, không nhất thiết do campaign tối ưu thêm.

**Đừng tăng ngân sách chỉ vì CAC kỳ trước đã trưởng thành thấp hơn CAC kỳ hiện tại chưa trưởng thành.**

### 12.2. Ba cách báo tiến độ nhất quán

1. **Matured cohort reporting:** chỉ đưa vào denominator những lead đủ **30 ngày** follow-up (và Q đủ 7 ngày). Đặt nhãn rõ cohort được dùng.
2. **Vintage curves:** so tỷ lệ Q/A ở cùng **ngày tuổi** của lead, ví dụ D+7, D+14, D+30, và hiển thị count at risk/eligible.
3. **Time-to-event/survival:** khi có censoring do cutoff, dùng mô hình thời gian tới qualified/first booking phù hợp và báo giả định kiểm duyệt, thay vì coi chưa đủ kỳ là thất bại.

Không lấy mô hình dự báo dựa trên các giả định vào bảng như **số actual completed customers**. Nếu báo forecasted CAC, phải tách khỏi observed CAC.

### 12.3. Thời gian ghi nhận lead và booking lệch nhau

Một new customer có lead ngày **25/09**, booking đầu ngày **10/10**. Nếu đo **CAC theo lead cohort tháng 9**, người đó thuộc cohort **tháng 9**, dù booking phát sinh **tháng 10**.

Nếu hệ thống lấy **spend tháng 9 / first bookings phát sinh tháng 9** thì trộn **hai quần thể khác nhau**, có thể chứa booking của lead tháng 8 và bỏ booking tháng 10 của lead tháng 9. Đây là **calendar spend / calendar conversions**, một metric vận hành khác cần định nghĩa riêng, không thay cho cohort CAC.

## 13. Attribution: mỗi khách mới được ghi công mấy lần?

Kênh marketing thường có nhiều điểm chạm: Paid Social để người dùng biết tới sản phẩm; Paid Search đáp ứng nhu cầu tìm ngay; Organic giải thích quy trình; sales/referral giúp hoàn tất booking.

Có nhiều **attribution frameworks**:

- **First-touch:** ghi công kênh đầu tiên trong scope tracking.
- **Last-touch:** ghi công kênh cuối trước outcome.
- **Single primary acquisition channel:** khóa kênh theo một event hợp lệ và luật ưu tiên đã định trước.
- **Multi-touch:** chia trọng số/tín dụng giữa kênh; tổng credit cho một customer thường được chuẩn hóa bằng 1, nếu metric cần fractional attributed customers.
- **Incrementality:** dùng thí nghiệm hoặc causal identification để ước lượng **khách hàng tăng thêm do kênh/chiến dịch**, không chỉ khách được attribution.

**Bộ chính dùng single primary acquisition channel**, một person có **một channel** từ lead cohort đến Q và A. Tổng `\sum_c A_c=140` bằng **số người new unique** toàn cohort.

### 13.1. Tình huống double counting độc lập

Giả sử khách X chạm vào cả Paid Search và Paid Social rồi booking lần đầu. Nếu hai dashboard cùng ghi một `conversion=1` với full credit, tổng hai kênh là **2 conversions** nhưng backend chỉ có **1 new customer**.

Để có CAC cộng gộp hợp lệ:

1. Dựng **master person ID** ổn định sau khi privacy/identity mapping phù hợp.
2. Xác nhận first-ever completed booking trên backend.
3. Gắn **một primary channel** theo luật đã công bố, hoặc phân chia **fractional credits** cộng bằng 1.
4. Đối soát `\sum_c A_c=N_{\mathrm{new\ unique}}` trong single-touch.
5. Nếu phân bổ chi phí shared, không phân bổ cùng một khoản đầy đủ sang hai channel.

### 13.2. Cross-device và missing attribution

Nếu khách bắt đầu tìm trên điện thoại nhưng booking trên laptop, user ID có thể thay đổi. Tracking không có đủ coverage có thể tạo nhiều leads hoặc bỏ conversions.

Nên có nhóm **Unattributed/Unknown** thay vì tự ép khách vào kênh được quan sát cuối, và báo:
- tỷ lệ thiếu channel ID;
- tỷ lệ identity match;
- conversion có booking backend nhưng không nối được lead;
- thay đổi tracking qua app version/consent policy.

Không được giấu nhóm Unknown khi so kênh; lựa chọn chỉ người match được có thể làm CAC trông đẹp giả.

## 14. Mối liên hệ kinh tế: CAC thấp chưa chắc unit economics tốt

**CAC chỉ đo chi phí thu hút**, chưa bao gồm giá trị khách hàng mang lại. Một customer có thể mua một booking rất nhỏ, hoặc có refund, support cost cao. Cần so với **contribution margin** ở chân trời đủ dữ liệu.

### 14.1. Một phép stress test độc lập, không phải dữ liệu thật

Giả sử **trong một mô phỏng kinh tế riêng**, mỗi new customer tạo **750 nghìn VND contribution margin trong 90 ngày**, trước acquisition cost, và con số đó giống nhau ở bốn kênh. Đây **chỉ là giả định số học**, không có trong bảng dữ liệu marketing và không nói các kênh thực tế có customer quality bằng nhau.

| Kênh | CAC (nghìn) | Margin 90 ngày giả định | Margin − CAC (nghìn/customer) |
|---|---:|---:|---:|
| Paid Search | 600,00 | 750 | **+150,00** |
| Paid Social | 1.000,00 | 750 | **−250,00** |
| Partnerships | 400,00 | 750 | **+350,00** |
| Organic Content | 761,90 | 750 | **−11,90** |
| Tổng blended | 628,57 | 750 | **+121,43** |

Bảng chỉ giúp kiểm tra ngưỡng kinh tế trong **giả định đồng nhất margin**. Không được suy “Partnerships tạo lợi nhuận tốt nhất” khi chưa có dữ liệu margin thật, chi phí giữ chân, vòng đời, chi phí cố định, cách phân bổ và uncertainty.

### 14.2. Tại sao chưa gọi đây là ROI hay CLV?

- **CLV** thường liên quan dòng lợi nhuận kỳ vọng trong một chân trời, discount và hành vi tương lai.
- **CAC** là chi phí trên customer **attributed**, không nhất thiết chi phí tạo **incremental** customer.
- Một campaign tăng booking nhưng ưu đãi quá lớn có thể làm incremental margin âm.
- Nếu content spend có lợi ích vượt 90 ngày, phân bổ chi phí thiếu/khác kỳ làm phép so méo.

**Đánh giá can thiệp nên dùng incremental contribution margin trên tất cả đơn vị được gán**, cùng guardrails và chân trời quan sát, thay vì chỉ bảng CAC bình quân.

## 15. Chất lượng dữ liệu và metric contract versioning

Để giữ kết quả so sánh qua tháng và kênh:

| Thành phần | Kiểm thử nên có |
|---|---|
| **Raw events** | Khử retry theo event/lead key, không đếm bot form nhiều lần |
| **Identity** | Cùng person nhiều lead IDs được merge nhất quán; không lộ PII |
| **Validity** | Invalid/spam được xác nhận trước qualification |
| **Qualification** | `quality_rule_version`, `qualified_at` và reviewer/source tồn tại |
| **New customer** | First-ever completed booking theo ledger lịch sử, không chỉ first trong tháng |
| **Maturity** | Đủ 7 ngày qualification và 30 ngày conversion, logging đầy đủ |
| **Channel** | Primary source lock, no cross-channel person double count |
| **Spend** | Ledger reconciliation, cost allocation version, không ghi chi phí chung hai lần |
| **Time** | Lead-time, qualification-time, booking-time, as-of, timezone rõ ràng |
| **Denominators** | `Raw-Dup-Invalid=Valid`, `0\le A\le Q\le V` |
| **Unknown data** | Không mặc định missing là zero; báo count chưa match/đang chờ |
| **Reporting** | Table số tuyệt đối + CPQL/CAC + CVR, cost scope và cảnh báo N/A |

### 15.1. Bẫy “missing quality = unqualified”

Nếu 30% leads từ một kênh chưa được nhân viên sales đánh giá vì backlog, gán toàn bộ vào “not qualified” sẽ kéo `Q` xuống và đẩy CPQL lên, dù khách có thể tốt. Nên có ít nhất trạng thái:

- `qualified`;
- `reviewed_not_qualified`;
- `pending_review`;
- `invalid/spam`;
- `not_observable`.

Với mature cohort, đánh giá SLA và tính đầy đủ stage trước khi dùng CPQL để quyết định dừng kênh.

## 16. Những trường hợp không nên gộp vào một CAC

Một tên gọi CAC có thể chỉ các estimands khác nhau:

1. **Attributed acquisition CAC:** marketing cost cohort / customers mới được attribution, như bộ chính.
2. **Media-only CAC:** paid media spend / attributed first customers; bỏ creative/ops/referral theo scope, khác số 1.
3. **Sales-and-marketing fully loaded CAC:** gồm sales payroll, marketing tools, partners và overhead phân bổ; scope rộng hơn.
4. **Incremental CAC:** chi phí **tăng thêm** của một can thiệp / số new customers **tăng thêm ước lượng nhân quả**. Nếu denominator incremental bằng 0 hoặc âm, tỉ số có thể không xác định/không hữu ích; cần báo effect tuyệt đối và CI.
5. **Blended acquisition CAC:** tổng acquisition spending / total new unique customers theo population đã định nghĩa. Nếu có channel Unknown, phải làm rõ numerator/denominator bao gồm hay loại Unknown.
6. **CAC theo thị trường/segment:** có thể lệch vì độ tuổi cohort, giá quảng cáo, supply và customer value; không thay cho aggregate.

Không so media-only CAC của một kênh với fully loaded CAC của kênh khác rồi xếp hạng, vì đó là **đơn vị kế toán khác nhau**.

### 16.1. Cost scope và conversion scope phải ghép cặp

Nếu denominator gồm new customers do đối tác giới thiệu tháng 9, nhưng numerator bỏ hoàn toàn referral commissions sẽ làm CAC thấp giả. Ngược lại, nếu numerator gồm ngân sách retention cho customers cũ, trong khi denominator chỉ new customers của tháng 9, CAC bị đội lên.

**Bất kỳ thay đổi cost scope cũng cần ghi và version cùng metric**, nếu không sự thay đổi CAC có thể do kế toán chứ không do performance.

## 17. Một kế hoạch phân tích trước khi viết code

```mermaid
flowchart TD
    A["Câu hỏi: cost / qualified lead hay new customer?"]
      --> B["Chốt cohort, 7d Q window, 30d A window"]
    B --> C["Customer/lead identity và primary attribution"]
    C --> D["Raw lead receipts → dedup → validity"]
    D --> E["Qualified v1 event đúng thời hạn"]
    E --> F["First-ever completed booking đúng thời hạn"]
    F --> G["Spend ledger và cost allocation cùng cohort"]
    G --> H["Reconcile counts, costs, missing, maturity"]
    H --> I["CPQL, CAC và conversion rates theo kênh"]
    I --> J["Đọc volume, channel mix, margin, scale limits"]
    J --> K["Đề xuất holdout hoặc thử nghiệm incremental"]
```

**Đầu ra tối thiểu:** Bảng cho mỗi kênh có `C,Raw,Dup,Invalid,V,Q,A`; ba conversion rates; `CPQL,CAC` cùng scope; số unknown/pending và ngày cutoff. Nếu các nguồn không thể nối đúng cohort, cần **nói rõ chưa có matched-cohort CAC** thay vì dùng phép chia đại khái không cùng population.

## 18. Python: dựng bảng chi phí và funnel có kiểm tra số học

Đoạn mã dưới dùng **Python 3, pandas và NumPy**, không cần tải file hoặc truy cập hệ thống. Dữ liệu ở **mức channel aggregate**, đủ để tái hiện mọi phép chia trong bài. Đây là **bảng kết quả của pipeline đã dedup và phân loại**, không thay thế bước nối từng lead tới booking trong dữ liệu thật.

```python
import numpy as np
import pandas as pd

channels = pd.DataFrame(
    [
        # channel, media, partner_fee, creative, ops,
        # raw_records, duplicate, invalid, valid, qualified, new_customers
        ("Paid Search",       24,  0,  3, 3, 600,  40,  60, 500, 200, 50),
        ("Paid Social",       18,  0,  4, 2, 800, 100, 100, 600, 120, 24),
        ("Partnerships",       0, 12,  3, 3, 300,  20,  30, 250, 150, 45),
        ("Organic Content",    0,  0, 10, 6, 450,  50,  50, 350, 105, 21),
    ],
    columns=[
        "channel", "media_m", "partner_fee_m", "creative_m", "ops_m",
        "raw_records", "duplicate", "invalid", "valid",
        "qualified", "new_customers"
    ],
)

cost_cols = ["media_m", "partner_fee_m", "creative_m", "ops_m"]
channels["cost_m_vnd"] = channels[cost_cols].sum(axis=1)
channels["cost_k_vnd"] = channels["cost_m_vnd"] * 1000

# 1) Kiểm tra channel uniqueness và cost có cùng đơn vị triệu VND.
assert channels["channel"].is_unique
assert channels[cost_cols].ge(0).all().all()
assert channels["cost_m_vnd"].tolist() == [30, 24, 18, 16]
assert channels["cost_m_vnd"].sum() == 88

# 2) Kiểm tra raw -> valid -> qualified -> first new customer.
assert (
    channels["raw_records"]
    - channels["duplicate"]
    - channels["invalid"]
    == channels["valid"]
).all()
assert (
    (channels["valid"] >= channels["qualified"])
    & (channels["qualified"] >= channels["new_customers"])
    & (channels["new_customers"] >= 0)
).all()

# 3) Reconcile totals, tuyệt đối không trộn event records với unique persons.
expected_totals = {
    "raw_records": 2150,
    "duplicate": 210,
    "invalid": 240,
    "valid": 1700,
    "qualified": 575,
    "new_customers": 140,
}
for column, expected in expected_totals.items():
    assert int(channels[column].sum()) == expected

print("Acquisition cost (million VND):", channels["cost_m_vnd"].sum())
print("Valid leads:", channels["valid"].sum())
print("Qualified leads:", channels["qualified"].sum())
print("First-time customers:", channels["new_customers"].sum())
```

**Lưu ý quan trọng:** Các cột `raw, duplicate, invalid` trong ví dụ đã được thiết kế theo **quy tắc loại trùng và kiểm tra người**. Nếu dữ liệu thực có nhiều `lead_id` cho cùng `person_id`, việc chốt primary channel phải diễn ra **trước khi cộng theo channel**, để cùng một người không bị tính ở hai nhóm.

## 19. Python: tính CPQL, CAC, conversion rates và blended metrics

Tiếp tục chạy dựa trên `channels` ở mục 18. Đơn vị mọi cost ratio là **nghìn VND / lead hoặc khách hàng**, vì `cost_k_vnd=1000\times cost_m_vnd`.

```python
def safe_ratio(numerator, denominator):
    # Nếu denominator=0, metric không xác định: dùng NaN, không dùng zero.
    denom = pd.Series(denominator, dtype="float64")
    numer = pd.Series(numerator, dtype="float64")
    return numer.div(denom.replace(0, np.nan))

channels["cost_raw_k"] = safe_ratio(
    channels["cost_k_vnd"], channels["raw_records"]
)
channels["cost_valid_k"] = safe_ratio(
    channels["cost_k_vnd"], channels["valid"]
)
channels["cpql_k"] = safe_ratio(
    channels["cost_k_vnd"], channels["qualified"]
)
channels["cac_k"] = safe_ratio(
    channels["cost_k_vnd"], channels["new_customers"]
)
channels["valid_to_q"] = safe_ratio(
    channels["qualified"], channels["valid"]
)
channels["q_to_new"] = safe_ratio(
    channels["new_customers"], channels["qualified"]
)
channels["valid_to_new"] = safe_ratio(
    channels["new_customers"], channels["valid"]
)

# Kiểm chứng những ví dụ tính tay trước khi báo cáo.
expected_cpql = [150, 200, 120, 16000 / 105]
expected_cac = [600, 1000, 400, 16000 / 21]
expected_vq = [0.40, 0.20, 0.60, 0.30]
expected_qa = [0.25, 0.20, 0.30, 0.20]

assert np.allclose(channels["cpql_k"], expected_cpql)
assert np.allclose(channels["cac_k"], expected_cac)
assert np.allclose(channels["valid_to_q"], expected_vq)
assert np.allclose(channels["q_to_new"], expected_qa)

# Identity CAC = CPQL / (qualified -> new) ở cùng population.
assert np.allclose(
    channels["cac_k"],
    channels["cpql_k"] / channels["q_to_new"]
)

# Blended phải lấy tổng tử số / tổng mẫu số, không mean(CAC).
total_cost_k = float(channels["cost_k_vnd"].sum())
blended_cpql = total_cost_k / channels["qualified"].sum()
blended_cac = total_cost_k / channels["new_customers"].sum()
blended_cost_valid = total_cost_k / channels["valid"].sum()

assert np.isclose(total_cost_k, 88000)
assert np.isclose(blended_cpql, 88000 / 575)
assert np.isclose(blended_cac, 88000 / 140)
assert np.isclose(blended_cost_valid, 88000 / 1700)
assert np.isclose(
    channels["cac_k"].mean(), 690.4761904761905
)

print(
    channels[[
        "channel", "cost_m_vnd", "valid", "qualified", "new_customers",
        "cost_valid_k", "cpql_k", "cac_k",
        "valid_to_q", "q_to_new", "valid_to_new"
    ]].round(4).to_string(index=False)
)
print("Blended CPQL (k VND):", round(blended_cpql, 2))
print("Blended CAC (k VND):", round(blended_cac, 2))
print("Wrong unweighted channel average CAC:", channels["cac_k"].mean())
```

### 19.1. Không hiển thị NaN như 0 đồng

Nếu một channel có spend nhưng **không có khách mới**, hàm `safe_ratio` trả về `NaN` cho CAC. Trong báo cáo, nên hiển thị **N/A (0 new customers)** cùng số chi phí. Với cohort chưa đủ kỳ, hiển thị **Pending/maturity incomplete**, không dùng N/A của 0 conversion như thể kênh hoàn toàn thất bại.

### 19.2. Lợi ích của đối soát hai công thức

Trong một funnel Q là tập con V và A là tập con Q:

\[
\frac{C}{A}
=
\frac{C/V}{(Q/V)(A/Q)}.
\]

Nếu hai phép tính CAC trực tiếp và thông qua conversion rates **không khớp**, thường có lỗi khác cohort, attribution, rounding, cost scope hoặc denominator. Với dữ liệu minh họa cả hai cùng trả về chính xác một giá trị trước khi làm tròn.

## 20. Python: sensitivity check trước khi kết luận performance

Cùng một số chi phí, thay đổi định nghĩa qualified hoặc conversion window có thể làm số ratio biến động rất nhiều. Hai tình huống sau **không sửa bảng gốc**.

### 20.1. Giả định một quality rubric nghiêm hơn ở Paid Social

Giữ spend `24` triệu và **24 first customers** như trước. Giả sử sau khi **đổi rule qualification**, số qualified của Paid Social giảm từ `120` xuống `100`, và giả định cả 24 người first customers vẫn thuộc tập Q mới.

```python
social_cost_k = 24000.0
social_Q_old, social_Q_new = 120, 100
social_A = 24

old_cpql = social_cost_k / social_Q_old
new_cpql = social_cost_k / social_Q_new
old_cac = social_cost_k / social_A
new_cac = social_cost_k / social_A

assert old_cpql == 200.0
assert new_cpql == 240.0
assert old_cac == new_cac == 1000.0

print("CPQL old/new:", old_cpql, new_cpql)
print("CAC old/new:", old_cac, new_cac)
```

**CPQL tăng 200→240 nghìn**, trong khi **CAC giữ 1.000 nghìn**. Đó có thể chỉ là **thay đổi policy**, không phải kênh đột nhiên kém hiệu quả hơn. Trong production cần **version hóa cả chất lượng Q lẫn new customer definition**.

### 20.2. Nếu thật sự có thêm sáu khách mới với cùng chi phí?

**Kịch bản số học độc lập:** Paid Social vẫn chi `24` triệu, vẫn `Q=120` nhưng `A` tăng từ **24 lên 30**, tức Q→New tăng từ **20% lên 25%**.

\[
\mathrm{CAC}_{\mathrm{old}}=24.000/24=1.000,
\quad
\mathrm{CAC}_{\mathrm{new}}=24.000/30=800
\text{ nghìn VND}.
\]

Chi phí trên một khách giảm **20%**, nhưng điều này **không có nghĩa** một tính năng bất kỳ có thể tạo thêm sáu khách mới. Cần kiểm nghiệm chính nguyên nhân/điều kiện tạo thay đổi: chất lượng lead, booking flow, supply, giá hay hiệu ứng mùa vụ.

### 20.3. Cùng chi phí theo channel chưa đủ để biết uncertainty

Ở Partnerships chỉ có `A=45` khách mới; nếu các điều kiện khác giữ nguyên, 44 khách cho CAC `18.000/44≈409,09` nghìn, 46 khách cho `18.000/46≈391,30` nghìn. Đây là **phân tích độ nhạy ±1 customer**, không phải confidence interval.

Nếu cần suy luận thống kê, nên có **user-level event data**, nguồn mẫu, thiết kế lấy mẫu và phương pháp phù hợp; không diễn giải chênh lệch CAC giữa các channel quan sát như một kiểm định nhân quả.

## 21. R: tái tính bảng CPQL/CAC trên cùng bốn kênh

Đây là **base R** không cần thư viện ngoài. Dữ liệu được khai báo lại để đoạn code chạy độc lập, không phụ thuộc Python.

```r
channels <- data.frame(
  channel = c(
    "Paid Search", "Paid Social",
    "Partnerships", "Organic Content"
  ),
  media_m = c(24, 18, 0, 0),
  partner_fee_m = c(0, 0, 12, 0),
  creative_m = c(3, 4, 3, 10),
  ops_m = c(3, 2, 3, 6),
  raw_records = c(600, 800, 300, 450),
  duplicate = c(40, 100, 20, 50),
  invalid = c(60, 100, 30, 50),
  valid = c(500, 600, 250, 350),
  qualified = c(200, 120, 150, 105),
  new_customers = c(50, 24, 45, 21),
  stringsAsFactors = FALSE
)

cost_columns <- c(
  "media_m", "partner_fee_m", "creative_m", "ops_m"
)
channels$cost_m <- rowSums(channels[, cost_columns])
channels$cost_k <- channels$cost_m * 1000

stopifnot(
  nrow(channels) == 4L,
  !anyDuplicated(channels$channel),
  identical(channels$cost_m, c(30, 24, 18, 16)),
  sum(channels$cost_m) == 88,
  sum(channels$raw_records) == 2150,
  sum(channels$duplicate) == 210,
  sum(channels$invalid) == 240,
  sum(channels$valid) == 1700,
  sum(channels$qualified) == 575,
  sum(channels$new_customers) == 140,
  all(channels$raw_records - channels$duplicate -
      channels$invalid == channels$valid),
  all(channels$qualified <= channels$valid),
  all(channels$new_customers <= channels$qualified)
)

# Trong ví dụ, mọi mẫu số đều > 0.
channels$cost_valid_k <- channels$cost_k / channels$valid
channels$cpql_k <- channels$cost_k / channels$qualified
channels$cac_k <- channels$cost_k / channels$new_customers

channels$valid_to_q <- channels$qualified / channels$valid
channels$q_to_new <- channels$new_customers / channels$qualified
channels$valid_to_new <- channels$new_customers / channels$valid

stopifnot(isTRUE(all.equal(
  channels$cpql_k, c(150, 200, 120, 16000/105)
)))
stopifnot(isTRUE(all.equal(
  channels$cac_k, c(600, 1000, 400, 16000/21)
)))
stopifnot(isTRUE(all.equal(
  channels$cac_k,
  channels$cpql_k / channels$q_to_new
)))

blended_cpql_k <- sum(channels$cost_k) / sum(channels$qualified)
blended_cac_k <- sum(channels$cost_k) / sum(channels$new_customers)

stopifnot(isTRUE(all.equal(
  blended_cpql_k, 88000/575
)))
stopifnot(isTRUE(all.equal(
  blended_cac_k, 88000/140
)))

print(channels[, c(
  "channel", "cost_m", "valid", "qualified", "new_customers",
  "cost_valid_k", "cpql_k", "cac_k",
  "valid_to_q", "q_to_new", "valid_to_new"
)])
cat("Blended CPQL (thousand VND):", blended_cpql_k, "\n")
cat("Blended CAC (thousand VND):", blended_cac_k, "\n")
```

**Rủi ro production:** Nếu một kênh `qualified=0` hoặc `new_customers=0`, phép chia sẽ trả `Inf` hoặc `NaN`; cần xử lý như N/A có nguyên nhân. Nếu kênh chưa mature, hiển thị cờ **incomplete outcome window** thay vì báo kết luận cuối kỳ.

### 21.1. Khi dùng dplyr?

Có thể dùng `group_by(channel)` và `summarise()` cho bảng user-level, nhưng phải:
- dedup `person_id` trước khi group;
- có primary channel một người duy nhất;
- lấy first-ever completed booking đúng lịch sử;
- giữ trạng thái missing riêng;
- đối soát kết quả theo từng tầng.

Một lệnh `summarise(n())` trên raw forms sẽ không tự ra qualified leads hay new customers hợp lệ.

## 22. SQL: nối lead cohort với qualification và first-ever booking

**Lưu ý:** Khác với ví dụ Python/R dùng số liệu aggregate, SQL ở đây mô tả **cách tạo lại các counts từ dữ liệu từng người**. Nó là một **khung PostgreSQL-style**, không phải câu lệnh đã thực thi trên hệ thống thật. Tên bảng, trạng thái, schema và chính sách snapshot phải điều chỉnh theo data contract.

### 22.1. Các bảng đầu vào đáng tin

Giả định đã có các bảng/view:

- `acquisition_leads_canonical(lead_id, person_id, primary_channel, lead_created_at, is_valid, no_prior_completed_booking)`: **một dòng duy nhất/person** trong acquisition cohort sau khi khử retry/cross-channel duplication; primary channel được khóa theo chính sách.
- `qualification_events(lead_id, qualified_at, status, quality_rule_version)`: log thẩm định theo từng lead, có thể có nhiều events nhưng chỉ tính lần qualified hợp lệ đầu tiên.
- `booking_ledger_asof(booking_id, person_id, completed_at, status_asof, net_paid_amount)`: booking backend canonical trong **toàn bộ lịch sử có thể xác minh tới cutoff**, không chỉ booking trong tháng 9; trạng thái/tiền phản ánh as-of.
- `channel_cost_allocations(primary_channel, lead_cohort_month, allocated_cost_vnd, allocation_id)`: các chi phí đã phân bổ **một lần** cho cohort tháng 9, cùng scope với bảng bài học.
- `:start_ts` = 01/09/2026 00:00 +07; `:end_ts` = 01/10/2026 00:00 +07; `:cutoff_ts` = 01/11/2026 00:00 +07. Đây là các **timestamp có timezone**, không phải chuỗi ngày tùy timezone server.

**Quan trọng:** `no_prior_completed_booking` phải được xác minh từ **full history trước lead creation**. Nếu bảng booking thiếu lịch sử cũ, không đủ căn cứ gọi khách đã booking trong kỳ là “mới”.

### 22.2. Tính Q/A theo từng person trước khi group by channel

```sql
-- PostgreSQL-style pseudocode; :params truyền từ hệ thống báo cáo.
WITH cohort AS (
    SELECT
        lead_id,
        person_id,
        primary_channel,
        lead_created_at
    FROM acquisition_leads_canonical
    WHERE is_valid = TRUE
      AND no_prior_completed_booking = TRUE
      AND lead_created_at >= :start_ts
      AND lead_created_at <  :end_ts
),
qualified_7d AS (
    SELECT
        c.person_id,
        MIN(q.qualified_at) AS qualified_at
    FROM cohort AS c
    JOIN qualification_events AS q
      ON q.lead_id = c.lead_id
     AND q.status = 'qualified'
     AND q.quality_rule_version = 'quality_v1'
     AND q.qualified_at >= c.lead_created_at
     AND q.qualified_at <=
         c.lead_created_at + INTERVAL '7 days'
     AND q.qualified_at < :cutoff_ts
    GROUP BY c.person_id
),
first_completed_ever AS (
    SELECT
        person_id,
        MIN(completed_at) AS first_booking_at
    FROM booking_ledger_asof
    WHERE status_asof = 'completed'
      AND net_paid_amount > 0
      AND completed_at < :cutoff_ts
    GROUP BY person_id
),
person_outcomes AS (
    SELECT
        c.person_id,
        c.primary_channel,
        CASE
          WHEN q.qualified_at IS NOT NULL THEN 1
          ELSE 0
        END AS is_qualified,
        CASE
          WHEN q.qualified_at IS NOT NULL
           AND b.first_booking_at >= q.qualified_at
           AND b.first_booking_at <=
               c.lead_created_at + INTERVAL '30 days'
           AND b.first_booking_at < :cutoff_ts
          THEN 1 ELSE 0
        END AS is_new_customer
    FROM cohort AS c
    LEFT JOIN qualified_7d AS q
      ON q.person_id = c.person_id
    LEFT JOIN first_completed_ever AS b
      ON b.person_id = c.person_id
),
channel_outcomes AS (
    SELECT
        primary_channel,
        COUNT(*) AS valid_leads,
        SUM(is_qualified) AS qualified_leads,
        SUM(is_new_customer) AS new_customers
    FROM person_outcomes
    GROUP BY primary_channel
),
channel_cost AS (
    SELECT
        primary_channel,
        SUM(allocated_cost_vnd) AS acquisition_cost_vnd
    FROM channel_cost_allocations
    WHERE lead_cohort_month = DATE '2026-09-01'
    GROUP BY primary_channel
)
SELECT
    COALESCE(s.primary_channel, o.primary_channel) AS channel,
    s.acquisition_cost_vnd,
    o.valid_leads,
    o.qualified_leads,
    o.new_customers,
    CASE
      WHEN o.qualified_leads > 0
       AND s.acquisition_cost_vnd IS NOT NULL
      THEN ROUND(
          s.acquisition_cost_vnd::numeric /
          o.qualified_leads, 2
      )
      ELSE NULL
    END AS cpql_vnd_per_qualified_lead,
    CASE
      WHEN o.new_customers > 0
       AND s.acquisition_cost_vnd IS NOT NULL
      THEN ROUND(
          s.acquisition_cost_vnd::numeric /
          o.new_customers, 2
      )
      ELSE NULL
    END AS cac_vnd_per_new_customer
FROM channel_cost AS s
FULL OUTER JOIN channel_outcomes AS o
  ON o.primary_channel = s.primary_channel
ORDER BY channel;
```

**Cách đọc:** Ở SQL này, chi phí là **VND** nên CPQL/CAC đầu ra là **VND/người**, không còn nghìn VND. Ví dụ Paid Search kỳ vọng `CPQL=150.000` VND và `CAC=600.000` VND nếu tables chứa đúng dữ liệu minh họa; còn bảng so sánh của bài dùng `150` và `600` **nghìn VND**.

### 22.3. Bốn điều SQL không tự giải quyết

1. Bảng `acquisition_leads_canonical` phải thực sự **dedup person_id toàn cohort và khóa attribution**. Nếu một person vẫn có hai dòng hai kênh, `COUNT(*)` sẽ đếm trùng dù query chạy thành công.
2. `first_completed_ever` phải có **lịch sử booking đầy đủ**, không chỉ lọc booking tháng 9; booking đã completed từ tháng 8 sẽ khiến người đó **không còn là new customer**.
3. Nếu booking status được cập nhật sau cutoff, bảng `booking_ledger_asof` phải có **historical snapshot**, không đọc current status để giả lập quá khứ.
4. Nếu user có nhiều lead IDs, `qualification_events` không được join khiến một người qualified hai lần; cần xác minh lead-episode mapping và mốc `qualified_at` thuộc **đúng lead cohort**.

Đặc biệt, nếu một first booking diễn ra **trước qualification**, logic `is_new_customer=0` là **quy ước funnel** của bài. Một KPI về tất cả first bookings (kể cả không qualified) sẽ có tập mẫu số và tên khác, không được dùng cùng phương trình `CAC=CPQL/p_{Q\to A}`.

### 22.4. SQL đối soát identity và funnel

```sql
-- Canonical acquisition leads: một người không được có hai dòng.
SELECT person_id, COUNT(*) AS rows_per_person
FROM acquisition_leads_canonical
WHERE lead_created_at >= :start_ts
  AND lead_created_at <  :end_ts
GROUP BY person_id
HAVING COUNT(*) > 1;

-- Hạn mức 30 ngày phải xét cả qualification và booking,
-- không chỉ DATE_TRUNC('month', completed_at).
-- Nếu spend ledger có allocation_id trùng, cần kiểm tra nguồn.
SELECT allocation_id, COUNT(*) AS n
FROM channel_cost_allocations
WHERE lead_cohort_month = DATE '2026-09-01'
GROUP BY allocation_id
HAVING COUNT(*) > 1;
```

Trước khi báo cáo, kiểm tra:
- `\sum A_c=\mathrm{COUNT(DISTINCT\ person\_id\ with\ first\ booking)}` trong cùng contract;
- `\sum Q_c=\mathrm{COUNT(DISTINCT\ qualified\ person\_id)}`;
- `A_c\le Q_c\le V_c` và `\sum C_c` khớp spend ledger;
- số `raw, duplicate, invalid` được đối soát từ **pipeline staging riêng**; không thể suy lại chúng chỉ từ bảng canonical đã khử trùng;
- tỷ lệ `Unknown channel` và bookings không match được person/lead được công khai;
- tất cả lead trong cohort đã qua 30 ngày tại cutoff hoặc gắn trạng thái incomplete.

## 23. Dashboard và cách đọc hiệu quả kênh để ra quyết định

Một bảng dashboard có thể dùng **hai lớp** để không lẫn volume với hiệu quả:

**Lớp 1 — chỉ số quan sát và tính nhất quán**

| Nhóm thông tin | Nội dung bắt buộc |
|---|---|
| **Cohort** | Lead created từ **01/09 đến trước 01/10/2026**, timezone Asia/Ho_Chi_Minh |
| **Maturity** | Qualified ≤7 ngày, first booking ≤30 ngày, cutoff **01/11/2026** |
| **Attribution** | Primary acquisition channel, một person chỉ đếm một lần |
| **Volume** | Raw, duplicate, invalid, valid unique, qualified, new unique |
| **Spending** | Media, partner commission, creative, tools/ops; allocated 1 lần |
| **Quality** | Qualification status completeness, booking backend quality, unknown attribution |
| **Guardrails** | Refund/cancellation, complaints, contact opt-outs, margin |
| **Kỳ so sánh** | Same scope, rule version, data maturity, budget size và inventory |

**Lớp 2 — tỷ số theo từng tầng**

- Cost per raw record và cost per **valid unique lead**.
- **CPQL** theo cùng `quality_v1` và cùng 7-day horizon.
- **CAC** theo first-ever completed booking trong 30 ngày.
- `V\to Q`, `Q\to A`, `V\to A` rates.
- Tổng tử số và mẫu số rõ; **blended CAC/CPQL bằng ratio of sums**, không mean của từng channel.

### 23.1. Một báo cáo ngắn cho marketing lead

> “Đối với **lead cohort 09/2026** đã đủ thời gian theo dõi tới **01/11/2026**, bốn kênh được phân bổ **88 triệu VND acquisition costs**, tạo **1.700 valid unique leads**, trong đó **575 qualified leads** (trong 7 ngày) và **140 first-time customers** (booking hoàn tất trong 30 ngày sau lead và sau qualification). **Blended CPQL** là **153,04 nghìn VND/qualified lead**, **blended CAC** là **628,57 nghìn VND/new customer**. **Partnerships** có CAC quan sát thấp nhất (**400 nghìn**) nhưng chỉ đóng góp **45 new customers**; **Paid Search** tạo số khách mới tuyệt đối cao nhất (**50**) với CAC **600 nghìn**. **Paid Social** có cost per raw record thấp nhất **30 nghìn** nhưng CAC **1.000 nghìn**, phản ánh tỷ lệ chuyển đổi sang qualified và customer thấp hơn. Đây là báo cáo **attribution và chi phí bình quân**, chưa xác nhận hiệu quả nhân quả hoặc lợi nhuận; cần kiểm chứng quality, biên lợi nhuận, scale và triển khai có holdout trước khi điều chuyển lớn ngân sách.”

### 23.2. Ưu tiên câu hỏi tiếp theo, không vội “đóng kênh”

Từ cùng bảng số học, có thể đặt câu hỏi:

- **Paid Social:** Tỷ lệ valid→Q chỉ **20%** so với Search **40%** — có vấn đề targeting, form friction, CRM response SLA hay tiêu chí đánh giá?
- **Partnerships:** Q→New **30%**, cao nhất — có thể mở rộng số đối tác mà không làm CAC tăng mạnh, hay kênh đã gần hết nguồn referral chất lượng?
- **Organic Content:** Chỉ có **21 khách mới**; cost allocation nội dung qua nhiều tháng đã phù hợp chưa? Lead content có mục đích thuê ngắn/dài hạn khác kênh trả phí?
- **Paid Search:** Tạo **50 khách mới**, cao nhất — biên lợi nhuận sau booking của nhóm có đủ trả CAC **600 nghìn** không?

**Các câu hỏi này là giả thuyết**, không phải nguyên nhân đã được chứng minh bằng một bảng cohort. Có thể chọn một nhánh có đủ quy mô rồi kiểm tra bằng thử nghiệm nội bộ, phân tích định tính hoặc kiểm định phù hợp.

## 24. Bài tập thực hành

Trừ chỗ ghi rõ **“kịch bản độc lập”**, các bài 1–17, 19–20 và 23–24 dùng **cùng bộ bốn kênh** ở mục 4–5. Đơn vị spend là **triệu VND**, còn CPQL/CAC báo bằng **nghìn VND/đối tượng**. Không nhập dữ liệu ngoài bài.

**Bài 1 — Định nghĩa.** Phân biệt cost per raw lead record, cost per valid lead, CPQL và CAC. Tại sao chỉ nói “CPL” dễ mơ hồ?

**Bài 2 — Cohort.** Cửa sổ lead và thời điểm cutoff trong bài là gì? Qualified và new customer có tối đa bao nhiêu ngày để xảy ra theo policy?

**Bài 3 — Customer identity.** Một người nhấp hai kênh và có một booking đầu tiên. Vì sao không thể đếm người đó là hai new customers khi tính blended CAC?

**Bài 4 — Funnel reconciliation.** Tính tổng raw, duplicates, invalid và valid từ bốn kênh. Xác nhận `Raw-Dup-Invalid=Valid` ở tổng.

**Bài 5 — Cost reconciliation.** Tính tổng paid media, referral fee, creative và ops của bốn kênh; tổng acquisition cost bằng bao nhiêu triệu VND?

**Bài 6 — Raw vs valid lead.** Tính cost/raw record và cost/valid lead của Paid Search. Vì sao hai số khác nhau?

**Bài 7 — Paid Search.** Tính CPQL và CAC của Paid Search, ghi đơn vị. Kiểm tra đẳng thức `CAC=CPQL/(A/Q)`.

**Bài 8 — Paid Social.** Tính CPQL/CAC và cost/valid lead. Paid Social có thật rẻ hơn Search khi mục tiêu là new customer không?

**Bài 9 — Partnerships.** Tính CPQL/CAC và ba conversion rates của Partnerships.

**Bài 10 — Organic Content.** Tính CPQL/CAC với cost 16 triệu; tại sao paid media bằng 0 không có nghĩa acquisition cost bằng 0?

**Bài 11 — Blended metrics.** Dùng tổng spend, qualified leads và new customers để tính CPQL/CAC blended.

**Bài 12 — Sai lầm trung bình không trọng số.** Tính trung bình cộng của bốn CAC và so với blended CAC. Tại sao khác?

**Bài 13 — Funnel theo kênh.** Tính valid→qualified, qualified→new và valid→new cho Paid Social.

**Bài 14 — Funnel toàn cohort.** Tính ba conversion rates tương tự trên tổng V=1.700, Q=575, A=140.

**Bài 15 — Kiểm chứng identity.** Từ Paid Search cost/valid=60, valid→Q=40% và Q→New=25%, dùng công thức đại số để khôi phục CAC.

**Bài 16 — Mẫu số bằng zero.** Một kênh chi 8 triệu VND, có 20 qualified leads nhưng 0 first new customers ở một matured cohort. CPQL là bao nhiêu? CAC hiển thị thế nào?

**Bài 17 — Thay đổi quality rubric.** Trong **kịch bản độ nhạy** Paid Social giữ C=24 triệu và A=24, nhưng Q giảm từ 120 xuống 100. CPQL và CAC thay đổi thế nào?

**Bài 18 — Maturity (kịch bản độc lập).** Một cohort có cost 10 triệu, tới 01/10 thấy 10 khách mới, tới 01/11 thấy 20 khách mới. Tính hai tỷ số và giải thích vì sao không nên coi chúng là hai campaign performance độc lập.

**Bài 19 — Mix và scale.** Paid Search có 50 new customers CAC=600 nghìn; Partnerships có 45 new CAC=400 nghìn. Có thể kết luận chuyển toàn bộ ngân sách Search sang Partnerships sẽ giữ CAC=400 không? Nêu ít nhất hai lý do.

**Bài 20 — Cost scope.** Với Paid Search, media-only CAC bằng bao nhiêu? Khác gì so với acquisition CAC=600 nghìn?

**Bài 21 — Unit economics (kịch bản độc lập).** Giả sử mỗi new customer có contribution margin 90 ngày là 750 nghìn VND trước CAC, như mục 14. Tính margin−CAC của Search, Social, Partners và Organic. Có thể gọi là incremental profit không?

**Bài 22 — Incrementality (kịch bản độc lập).** Đề xuất một thí nghiệm holdout đo hiệu quả **tăng thêm** của một acquisition campaign. Nêu đơn vị ngẫu nhiên hóa, outcome chính, denominator và hai guardrails.

**Bài 23 — QA.** Nêu ít nhất sáu kiểm tra cần PASS trước khi đưa CPQL/CAC vào dashboard, gồm attribution, cost scope, cohort maturity và missing data.

**Bài 24 — Báo cáo cho PM.** Viết 5–7 câu mô tả kết quả tháng 9, bao gồm spend, Q, A, CPQL/CAC blended, hai kênh đáng chú ý và một cảnh báo về giới hạn diễn giải.

## 25. Đáp án và hướng tự đối chiếu

1. Cost/raw = C/raw records; cost/valid = C/valid unique leads; **CPQL=C/Q**; **CAC=C/A**. “CPL” có thể chỉ raw/valid/qualified nên cần nêu mẫu số.
2. Lead cohort `[01/09/2026,01/10/2026)` giờ Việt Nam; cutoff **01/11/2026 00:00+07**. Qualified trong **7 ngày**, first completed booking sau Q trong **30 ngày kể từ lead creation**.
3. Một person chỉ là **một** khách mới, dùng primary-channel attribution hoặc multi-touch fractional credits tổng bằng 1; không cộng full credit của hai kênh thành hai khách.
4. Raw **2.150**; dup **210**; invalid **240**; valid `2.150-210-240=\boxed{1.700}`.
5. Paid media **42**, referral **12**, creative **20**, ops **14**; tổng `42+12+20+14=\boxed{88}` triệu VND.
6. Paid Search raw cost `30.000/600=\boxed{50}` nghìn/record; valid `30.000/500=\boxed{60}` nghìn/lead. Mẫu số raw gồm retry/invalid.
7. Search `CPQL=30.000/200=\boxed{150}` nghìn; `CAC=30.000/50=\boxed{600}` nghìn; `150/(50/200)=150/0,25=600`.
8. Social CPQL `24.000/120=\boxed{200}` nghìn; CAC `24.000/24=\boxed{1.000}` nghìn; cost/valid `24.000/600=\boxed{40}` nghìn. Social rẻ hơn về valid lead nhưng **đắt hơn về khách hàng mới** so với Search.
9. Partners `CPQL=18.000/150=\boxed{120}`; `CAC=18.000/45=\boxed{400}` nghìn. V→Q = `150/250=\boxed{60\%}`, Q→A = `45/150=\boxed{30\%}`, V→A=`45/250=\boxed{18\%}`.
10. Organic `CPQL=16.000/105\approx\boxed{152{,}38}` và `CAC=16.000/21\approx\boxed{761{,}90}` nghìn; creative/content và ops đã được phân bổ **16 triệu**, không phải zero.
11. Blended `CPQL=88.000/575\approx\boxed{153{,}04}` và `CAC=88.000/140\approx\boxed{628{,}57}` nghìn.
12. Trung bình không trọng số CAC `(600+1.000+400+761{,}9048)/4\approx\boxed{690{,}48}` nghìn, **khác 628,57** vì kênh đóng góp các số new customers khác nhau. Blended là tổng chi phí/tổng khách mới.
13. Social V→Q = `120/600=20\%`; Q→New = `24/120=20\%`; V→New = `24/600=4\%`.
14. Tổng V→Q `575/1700\approx\boxed{33{,}82\%}`; Q→New `140/575\approx\boxed{24{,}35\%}`; V→New `140/1700\approx\boxed{8{,}24\%}`.
15. `CAC=60/(0,4\times0,25)=60/0,1=\boxed{600}` nghìn VND.
16. CPQL = `8.000/20=\boxed{400}` nghìn; CAC **N/A/không xác định** vì A=0, không hiển thị 0 hoặc suy số vô hạn như một KPI kinh tế hữu ích.
17. CPQL Social tăng `24.000/120=200` lên `24.000/100=\boxed{240}` nghìn, còn CAC vẫn `24.000/24=\boxed{1.000}` nghìn, giả sử 24 first customers vẫn là Q theo rubric mới.
18. 01/10 ratio `10.000/10=\boxed{1.000}` nghìn, 01/11 `10.000/20=\boxed{500}` nghìn. Cùng cohort/cost nhưng **conversion maturity khác**; snapshot sớm chưa phải 30-day final CAC.
19. **Không.** Volume Partnerships có thể hạn chế, partner fees tăng theo volume, chất lượng lead thay đổi, margin/cancellation khác, hoặc các channels cạnh tranh cùng một nhu cầu.
20. Search media-only CAC `24.000/50=\boxed{480}` nghìn, thấp hơn acquisition CAC `30.000/50=600` vì chưa tính 3 triệu creative và 3 triệu ops. Hai cost scopes khác nhau.
21. Margin−CAC theo giả định 750 nghìn: Search **+150**, Social **−250**, Partners **+350**, Organic **≈−11,90** nghìn/customer. **Không** tự là incremental profit; thiếu causal lift, margin theo channel, fixed costs, horizon/lifetime và độ bất định.
22. Ví dụ randomize **eligible prospects hoặc vùng địa lý phù hợp** thành treatment/holdout tùy contamination risk; đo **incremental first completed bookings hoặc contribution margin trên assigned unit** đủ 30 ngày; guardrails gồm opt-out/complaints, cancellations/refunds, contact frequency/support. Phân tích ITT, CI, identity và exposure.
23. Ví dụ kiểm tra: unique person IDs, primary attribution không trùng; raw−dup−invalid=valid; Q subset V/A subset Q; first-ever completed backend; Q trong 7 ngày và A trong 30 ngày; đủ mature; spend ledger phân bổ một lần; cost scope consistent; Unknown/missing tách khỏi zero.
24. Bản đạt nêu: **88 triệu VND cost, 1.700 valid, 575 Q, 140 A**, blended CPQL **153,04 nghìn**, CAC **628,57 nghìn**; Partnerships CAC **400 nghìn** thấp nhất nhưng chỉ có **45** new, Paid Search **50** new lớn nhất CAC **600**, Paid Social CAC **1.000** dù cost/raw thấp. Kèm caveat attribution, cost allocation, conversion maturity, margin và nhân quả.

## 26. Ghi nhớ

- **CPQL = chi phí acquisition phân bổ / số qualified leads duy nhất**; **CAC = cùng phạm vi chi phí / số khách hàng mới duy nhất**. CPL thô, cost/valid, CPQL và CAC là **bốn câu hỏi khác nhau**.
- Trước khi tính phải chốt **cohort entry, unique person/lead, quality rule, first-ever paid booking, primary attribution, cost scope, 7/30-day horizon, timezone và reporting cutoff**. Đừng cộng hai kênh cùng ghi một khách hàng mới.
- Trong bộ giả định: **88 triệu VND chi phí**, **2.150 raw records → 1.700 valid leads → 575 qualified leads → 140 new customers**. CPQL blended **≈153,04 nghìn VND**; CAC blended **≈628,57 nghìn VND**.
- **Paid Social** có cost/raw chỉ **30 nghìn**, nhưng CAC **1.000 nghìn** do chuyển đổi thấp hơn; **Partnerships** có CAC quan sát **400 nghìn** tại quy mô 45 khách; **Paid Search** tạo nhiều new customers nhất (**50**) với CAC 600 nghìn.
- **Blended ratio = tổng chi phí / tổng đối tượng**, không phải trung bình đơn giản giữa các kênh. Q/A rates và identity `CAC=CPQL/(Q\to A)` giúp đối soát số khi các tập lồng nhau đúng.
- **Maturity và snapshot** rất quan trọng: spend tháng 9 chia first bookings tháng 9 không tự là matched cohort CAC; phải cho cohort đủ 30 ngày hoặc dùng phân tích thời gian tới sự kiện phù hợp.
- **CAC quan sát theo attribution khác incremental CAC và CLV/lợi nhuận**. So kênh cần quality, conversion, channel mix, nguồn chi phí, margin, khả năng mở rộng, uncertainty và thí nghiệm nếu muốn kết luận nhân quả.





