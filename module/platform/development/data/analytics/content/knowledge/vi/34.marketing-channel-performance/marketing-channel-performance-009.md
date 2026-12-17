# Đo thời gian hoàn vốn thu hút khách hàng theo nhóm tháng đầu tiên

Một kênh marketing có thể mang về nhiều khách hàng mới với **chi phí thu hút thấp**, nhưng nếu khách hàng chỉ phát sinh doanh thu nhỏ, có nhiều hoàn tiền hoặc chi phí phục vụ cao thì khoản chi thu hút **chưa chắc đã được hoàn lại**. Ngược lại, một kênh có chi phí thu hút ban đầu cao hơn vẫn có thể tạo ra nhóm khách hàng có **biên đóng góp tích lũy tăng nhanh**, giúp hoàn vốn sớm hơn.

Trong chương **Hiệu quả kênh marketing** của **DATA_ANALYTICS**, bài này hướng dẫn trả lời một câu hỏi cụ thể:

> **Sau bao nhiêu tháng kể từ tháng khách hàng được thu hút lần đầu, tổng biên đóng góp của chính nhóm khách hàng đó bù đủ chi phí thu hút ban đầu đã phân bổ cho nhóm?**

Phương pháp quan trọng là **cohort theo tháng đầu tiên** (*first-acquisition-month cohort*): xác định mỗi khách hàng mới thuộc đúng **một tháng gia nhập đủ điều kiện**, rồi theo dõi **dòng đóng góp tài chính của đúng tập khách hàng ban đầu** qua các tháng tuổi cohort. Chúng ta dùng **CAC, monthly contribution margin, cumulative contribution, cumulative recovery ratio và payback period**. Đồng thời phải xử lý câu hỏi: dữ liệu đủ dài chưa, khách hàng đã ngừng mua có còn nằm trong mẫu số không, chi phí kênh được phân bổ thế nào, và các tỷ lệ đang nói về **quan sát lịch sử** hay **dự báo**?

Toàn bộ số liệu, kênh, doanh thu và chi phí trong bài là **ví dụ giả định của một nền tảng hỗ trợ thuê/chuyển chỗ ở**. Việc đề cập giao dịch trả phí chỉ là cách dựng tình huống để tính toán; không khẳng định nền tảng hoặc doanh nghiệp nào đang thu những loại phí đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tháng thu hút đầu tiên**, **tháng lịch báo cáo** và **tháng tuổi của cohort**.
2. Định nghĩa **khách hàng mới**, mốc `first_qualified_paid_at`, đơn vị khách hàng và quy tắc không đếm trùng.
3. Tính **CAC theo cohort**, có xét đúng phạm vi chi phí thu hút và phân bổ từ nhiều kênh.
4. Phân biệt **doanh thu gộp, doanh thu thuần, gross margin, contribution margin** và dòng tiền khi xác định hoàn vốn.
5. Tính **monthly contribution/customer** và **cumulative contribution/customer** với mẫu số giữ nguyên là số khách mới của cohort.
6. Tìm **tháng hoàn vốn đã quan sát**, thời gian hoàn vốn quy đổi gần đúng trong tháng và điều kiện của cách nội suy.
7. Hiểu trường hợp cohort **chưa hoàn vốn trong cửa sổ quan sát**: đó không phải “không bao giờ hoàn vốn”.
8. So sánh cohort tại **cùng tuổi cohort**, tránh trộn khách già/trẻ khác thời gian theo dõi.
9. Phân biệt **CAC payback**, **LTV/CAC**, **ROAS**, **ROI** và **cash payback**, không dùng thay nhau.
10. Nhận diện rủi ro **chậm phân bổ cost, lag từ quảng cáo đến mua, hoàn tiền, chi phí biến đổi và channel attribution**.
11. Tái tạo kết quả bằng **Python/pandas**, **base R** và mẫu **SQL** đúng grain.
12. Đánh giá sự không chắc chắn, mùa vụ, selection, lợi nhuận tương lai và khả năng phân tích theo kênh.
13. Trình bày các metric chính, mức bao phủ dữ liệu và caveat trong một **cohort payback dashboard**.
14. Đưa ra khuyến nghị có căn cứ về phân tích kênh mà không nhầm quan sát với tác động nhân quả.

## 2. Câu hỏi kinh doanh và phép đo phù hợp

Đặt câu hỏi:

> “Đối với các khách hàng có **giao dịch trả phí hợp lệ đầu tiên** trong tháng 4, tháng 5 và tháng 6 năm 2026, sau những tháng hoạt động tiếp theo, **biên đóng góp cộng dồn** đã bù được chi phí thu hút phân bổ cho cohort nào? Cohort nào chỉ mới đang tiến tới điểm hoàn vốn?”

Đầu ra kỳ vọng gồm:

| Đầu ra | Câu hỏi trả lời |
| --- | --- |
| **Bảng khách hàng mới và CAC** | Có bao nhiêu khách lần đầu trong từng tháng, chi phí thu hút phân bổ là bao nhiêu? |
| **Biên đóng góp theo tuổi cohort** | Khách hàng nhóm đó tạo ra bao nhiêu giá trị ròng sau chi phí biến đổi ở mỗi tháng? |
| **Biên đóng góp tích lũy** | Sau mỗi tháng, đã thu hồi được bao nhiêu phần chi phí thu hút? |
| **Tháng hoàn vốn đã quan sát** | Ở kỳ nào, tổng đóng góp lần đầu đạt hoặc vượt CAC? |
| **Trạng thái chưa quan sát đủ** | Những cohort nào chưa hoàn vốn vì mới có 1–3 tháng dữ liệu? |
| **Phân tích theo kênh** | Chi phí kênh có đầy đủ, đối tượng và biên đóng góp có cùng phạm vi không? |
| **Độ nhạy và khuyến nghị** | Kết quả phụ thuộc vào margin definition, refund, attribution và horizon ra sao? |

Không đánh đồng **“thu hút được khách”** với **“khách có khả năng mang lại lợi nhuận dài hạn”**. Một khách có giao dịch đầu tiên vẫn có thể chưa bù chi phí thu hút.

## 3. “Nhóm tháng đầu tiên” là tháng nào?

Trong bài, mỗi khách hàng được gắn vào **tháng có giao dịch trả phí hợp lệ đầu tiên từ trước đến nay trong nguồn đo đã chốt**:

\[
c_i=\operatorname{month\_start}
\left(\operatorname{first\_qualified\_paid\_at}_i\right).
\]

Ví dụ, khách P có giao dịch đầu tiên vào **20/04/2026** được gắn vào **cohort 2026-04**, bất kể sau đó mua thêm vào tháng 5 hoặc tháng 8. Khách Q có giao dịch đầu tiên vào **03/05/2026** thuộc **cohort 2026-05**, dù đã tạo tài khoản từ tháng 4.

**Không** chuyển khách P sang cohort tháng 8 khi họ quay lại; một người **chỉ có một first-acquisition cohort** theo định nghĩa này.

### 3.1. Tháng đầu tiên không phải luôn là tháng đầu ghé sản phẩm

Các mốc có thể khác nhau:

| Mốc | Ý nghĩa | Trả lời câu hỏi nào? |
| --- | --- | --- |
| `first_touch_at` | Lần đầu thấy quảng cáo/đến website | Hành trình tiếp cận marketing |
| `registered_at` | Lần đầu tạo tài khoản | Chi phí thu hút user đăng ký |
| `first_qualified_lead_at` | Lead đủ điều kiện đầu tiên | Chi phí tạo qualified lead |
| **`first_qualified_paid_at`** | **Giao dịch trả phí hợp lệ đầu tiên** | **Hoàn vốn CAC của khách hàng mua thực sự** trong bài |
| `first_repeat_paid_at` | Giao dịch trả phí tiếp theo | Retention/repeat purchase, không phải cohort entry |

Nếu doanh nghiệp định nghĩa “customer” là **lead đủ điều kiện**, vẫn có thể tính payback theo lead cohort; nhưng cả **CAC numerator, denominator, contribution attribution và tuổi cohort** phải dùng đúng đơn vị **qualified lead**, không trộn với số người có đơn trả phí.

### 3.2. Một người có nhiều đơn và nhiều thiết bị

Ở mức **customer_id**, một người có thể có nhiều đơn: mọi đóng góp sau giao dịch đầu tiên được **quy về cohort khách hàng gốc**. Nếu cùng một người đổi thiết bị hoặc tạo tài khoản trùng, việc ghép identity phải dựa trên cơ chế được phép xử lý và có QA; không tự ghép thông tin cá nhân ngoài quyền hợp lệ để “cứu” số liệu.

### 3.3. Cohort acquisition và nguồn quảng cáo cần cùng logic

Chi phí quảng cáo có thể được ghi nhận **trước tháng giao dịch đầu tiên**. Ví dụ quảng cáo chạy cuối tháng 3 dẫn đến giao dịch đầu tiên tháng 4. Nếu lấy **chi tiêu quảng cáo tháng 4** chia cho **người mua mới tháng 4** mà không xem lag, số CAC có thể lệch. Bài dùng **chi phí thu hút đã được phân bổ cho đúng khách/cohort** như một **giả định có ghi rõ**, chứ không coi chi tiêu quảng cáo của tháng lịch cùng tên mặc nhiên bằng chi phí thu hút cohort.

## 4. Đơn vị và cửa sổ phân tích của bộ dữ liệu học tập

| Trường | Quy ước giả định |
| --- | --- |
| **Unit chính** | **Khách hàng mới duy nhất** `customer_id`, không phải đơn hàng |
| **Cohort tháng đầu** | `2026-04`, `2026-05`, `2026-06` |
| **Cohort assignment** | Tháng UTC của `first_qualified_paid_at` |
| **Tháng tuổi `a`** | `a=0` là **tháng lịch đầu tiên có giao dịch**, `a=1` là tháng lịch kế, ... |
| **Cửa sổ dòng đóng góp** | Từ đầu tháng entry tới trước `2026-09-01 00:00 UTC` |
| **Data as of** | `2026-09-03 00:00 UTC`, giả định hoàn tất xử lý dữ liệu tới hết tháng 8 với lag 2 ngày |
| **Đơn vị tiền** | **VND**, không quy đổi tỷ giá |
| **CAC cost scope** | Chi phí thu hút ban đầu được phân bổ cho từng cohort, không bao gồm chi phí giữ chân tương lai |
| **Monthly contribution** | Doanh thu thuần nền tảng trừ **chi phí biến đổi để tạo/phục vụ doanh thu** của cohort trong tháng |
| **Quan sát được** | Tháng 4 có tuổi 0–4; tháng 5 tuổi 0–3; tháng 6 tuổi 0–2 |

**Giới hạn của cách chia theo tháng lịch:** khách lần đầu vào ngày 30/04 có ít ngày tạo contribution trong `a=0` hơn khách lần đầu ngày 01/04. Do đó “5 tháng” ở bài là **năm kỳ tháng lịch tính cả tháng đầu**, không nhất thiết là chính xác 150 ngày sau lúc một người đăng ký. Khi doanh nghiệp cần **payback theo số ngày thực từ acquisition**, phải xây event-time aligned cohort hoặc time-to-cumulative-payback theo từng khách, không dùng nhãn tháng lịch thay thế.

### 4.1. Vì sao chọn đóng sổ tới tháng 8?

Vì tại `data_as_of=03/09` các tháng **4, 5, 6, 7 và 8** đã kết thúc, cho phép dùng các kỳ tài chính đã chốt trong dữ liệu giả định. Nếu phân tích vào giữa tháng 8, con số age 4 của cohort tháng 4 sẽ là **partial month**, không được so với một tháng hoàn chỉnh mà thiếu nhãn.

## 5. CAC: chi phí thu hút trên mỗi khách mới

Với cohort `c`:

\[
\boxed{
CAC_c=\frac{A_c}{N_c},
}
\]

trong đó:

- `A_c`: **chi phí thu hút đã phân bổ cho đúng khách trong cohort `c`**.
- `N_c`: **số khách hàng mới duy nhất**, được xác minh ở tháng entry đó.

`A_c` có thể bao gồm chi phí truyền thông trả phí, hoa hồng giới thiệu, ưu đãi thu hút hoặc chi phí đội tăng trưởng có tính trực tiếp theo chính sách tài chính đã chốt. **Không** tự cộng tất cả chi phí cố định sản phẩm vào CAC khi định nghĩa yêu cầu direct acquisition CAC; đồng thời **không** bỏ qua khoản chi bắt buộc nếu muốn đo **fully loaded CAC**.

### 5.1. Phân biệt CAC theo phạm vi

| Loại | Có thể tính | Điều cần ghi rõ |
| --- | --- | --- |
| **Paid-media CAC** | Chi phí paid media / khách mới được attribution vào paid media | Chi phí creative/agency hoặc ưu đãi có gồm không? |
| **Direct acquisition CAC** | Paid media + direct incentives/affiliate/referral theo quy tắc / khách thu hút | Không gộp ngầm retention spend |
| **Fully loaded acquisition CAC** | Direct spend + phần nhân lực/overhead marketing-sales được phân bổ | Cần phương pháp phân bổ có thể kiểm toán |
| **Blended CAC** | Tổng chi phí acquisition / tổng khách mới gồm paid+organic theo định nghĩa | Có thể che khác biệt kênh và attribution |

Trong bảng chính, dùng một loại nhất quán là **`allocated_acquisition_cost_vnd`** theo phạm vi chi phí acquisition đã chốt. Nếu thay từ direct sang fully loaded, kết quả payback **sẽ đổi**; đó không phải lỗi toán học mà là **đổi định nghĩa kinh tế**.

### 5.2. Không đếm khách mới theo từng đơn

Nếu một khách vừa có đơn đầu tiên vừa có ba đơn lặp lại trong cùng tháng, họ vẫn đóng góp **1** vào `N_c`. Những đơn tiếp theo đóng góp **margin vào tháng tuổi phù hợp**, không làm tăng denominator. Nếu đếm **số đơn** thay số khách mới, CAC bị ước lượng thấp và payback có thể trông nhanh hơn thực tế.

## 6. Contribution margin: tiền “thu hồi được” phải định nghĩa cẩn thận

Để ước lượng **economic CAC payback**, bài chọn:

\[
\boxed{
CM_{c,a}
=\text{Net platform revenue}_{c,a}
-\text{Variable fulfillment/service costs}_{c,a}.
}
\]

**Net platform revenue** là doanh thu thực sự thuộc về nền tảng theo cách ghi nhận được chốt — có thể sau hoàn/hủy/chiết khấu — chứ không nhất thiết là **toàn bộ giá trị giao dịch (GMV)** của hàng hóa/dịch vụ do đối tác cung ứng.

Các chi phí biến đổi có thể gồm:

- Phí thanh toán và xử lý giao dịch.
- Hoa hồng/chi phí cung ứng, phục vụ đơn.
- Voucher/ưu đãi nếu được hạch toán là khoản giảm doanh thu hoặc chi phí biến đổi (chỉ trừ **một lần**).
- Chăm sóc hỗ trợ thay đổi theo giao dịch, xử lý hoàn tiền/tranh chấp.
- Chi phí biến đổi khác phát sinh để tạo ra hoặc duy trì doanh thu theo phạm vi đã chốt.

**Nguyên tắc không đếm hai lần:** khoản acquisition incentive đã nằm trong `A_c` thì không tự trừ lại vào `CM_{c,a}`, trừ khi đang trình bày một reconciliation tài chính có điều chỉnh để tránh double count. Nếu incentive được hạch toán vào net revenue thì phải điều chỉnh cost scope sao cho nhất quán.

### 6.1. Ví dụ một đơn: GMV cao chưa chắc contribution cao

**Ví dụ giao dịch riêng, không cộng vào bảng ba cohort:** một dịch vụ có tổng giá trị hợp đồng **1.000.000 VND**, nhưng nền tảng chỉ được ghi nhận **120.000 VND phí thuần**. Phí thanh toán 10.000 VND, chi phí hỗ trợ/phục vụ biến đổi 35.000 VND:

\[
CM=120.000-10.000-35.000=\boxed{75.000\ \mathrm{VND}}.
\]

Dùng **GMV 1.000.000 VND** làm tiền thu hồi CAC sẽ phóng đại payback hơn **13 lần so với CM trong ví dụ này**. Đây là lý do cần bàn với Finance/Revenue Operations về **định nghĩa recognized net revenue và contribution** trước khi tính cohort.

### 6.2. Biên đóng góp có thể âm

Nếu một tháng phát sinh refund hoặc variable service cost lớn hơn doanh thu, `CM_{c,a}<0` là hoàn toàn có thể. **Không** ép mọi ô âm thành 0 để tạo đường payback luôn tăng. Khi đường cumulative contribution có thể giảm sau một refund lớn, cần phân biệt **lần đầu chạm ngưỡng** và **hoàn vốn được duy trì**.

### 6.3. Economic payback không đương nhiên là cash payback

Contribution theo cơ sở kế toán dồn tích có thể được ghi nhận trước khi thu tiền mặt; công nợ, chargeback và lịch thanh toán cho đối tác có thể khiến dòng tiền khác. Nếu lãnh đạo hỏi **“bao giờ tiền mặt thu về bù tiền mặt đã chi”**, cần lập **cash-flow payback** theo thu/chi tiền thực, không tự đổi nhãn contribution-margin payback thành cash payback.

## 7. Bộ dữ liệu chính: ba cohort khách hàng mới

**Dữ liệu học tập độc lập được thiết kế cho bài này:**

| Cohort tháng đầu tiên | Khách mới `N_c` | Chi phí acquisition phân bổ `A_c` | CAC |
| --- | ---: | ---: | ---: |
| **2026-04** | **100** | **30.000.000 VND** | **300.000 VND/khách** |
| **2026-05** | **120** | **42.000.000 VND** | **350.000 VND/khách** |
| **2026-06** | **80** | **20.000.000 VND** | **250.000 VND/khách** |
| **Tổng trong ba cohort** | **300** | **92.000.000 VND** | **306.667 VND/khách (blended, làm tròn)** |

Lưu ý `92.000.000/300=306.666{,}67` VND/khách là **blended CAC của đúng ba cohort này**, không phải trung bình không trọng số của `300k`, `350k` và `250k`:

\[
\frac{300+350+250}{3}=300
\quad \text{(nghìn VND; sai nếu gắn nhãn blended CAC).}
\]

Trung bình đơn giản 300 nghìn là **trung bình ba CAC theo tháng**, một đại lượng khác. Blended CAC phải dùng **tổng chi phí / tổng khách**, có trọng số theo số người.

### 7.1. Dòng contribution thực tế quan sát được

Đơn vị trong hai bảng bên dưới là **triệu VND**, đã trừ chi phí biến đổi nhưng **chưa trừ CAC ban đầu**. Ký hiệu **—** = **chưa có tháng tuổi đó tại snapshot**, tuyệt đối **không** đồng nghĩa 0.

| Cohort | Age 0 (tháng đầu) | Age 1 | Age 2 | Age 3 | Age 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **2026-04** | **6,0** | **7,0** | **8,0** | **7,0** | **6,0** |
| **2026-05** | **10,8** | **13,2** | **11,4** | **9,6** | **—** |
| **2026-06** | **3,6** | **4,8** | **5,6** | **—** | **—** |

Nếu đặt vào lịch:

| Cohort | Age 0 | Age 1 | Age 2 | Age 3 | Age 4 |
| --- | --- | --- | --- | --- | --- |
| **Apr** | Apr 2026 | May 2026 | Jun 2026 | Jul 2026 | Aug 2026 |
| **May** | May 2026 | Jun 2026 | Jul 2026 | Aug 2026 | Chưa quan sát (Sep) |
| **Jun** | Jun 2026 | Jul 2026 | Aug 2026 | Chưa quan sát (Sep) | Chưa quan sát (Oct) |

**Không thêm contribution dự báo vào cùng bảng mà thiếu nhãn forecast.** Những tháng chưa đến hạn không phải thất bại, cũng không phải mặc định có đóng góp bằng 0.

### 7.2. Đóng góp bình quân trên khách **ban đầu**

Chia contribution của từng cohort trong một tháng tuổi cho đúng **`N_c` cố định**:

| Cohort | Age 0 | Age 1 | Age 2 | Age 3 | Age 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **2026-04 (100 khách)** | 60 | 70 | 80 | 70 | 60 |
| **2026-05 (120 khách)** | 90 | 110 | 95 | 80 | — |
| **2026-06 (80 khách)** | 45 | 60 | 70 | — | — |

Đơn vị: **nghìn VND / khách được thu hút ban đầu / tháng tuổi**.

Ví dụ May age 1:

\[
13.200.000/120=110.000\ \mathrm{VND/khách}.
\]

Nếu chỉ có 80/120 khách May hoạt động lại ở age 1, **không** tự chia 13,2 triệu cho 80 rồi dùng số đó so với CAC trên 120. Tỷ lệ trên **khách còn hoạt động** là một metric khác, giúp tìm hiểu cường độ mua khi active, nhưng **không thay** per-acquired-customer contribution của bài hoàn vốn.

## 8. Cumulative contribution và tỷ lệ đã thu hồi

Đặt:

\[
CM^{\mathrm{cum}}_{c,a}
=\sum_{j=0}^{a} CM_{c,j}.
\]

Với `UCM_{c,a}=CM^{\mathrm{cum}}_{c,a}/N_c` là cumulative contribution **trên khách đầu cohort**:

\[
\boxed{
RR_{c,a}
=\frac{CM^{\mathrm{cum}}_{c,a}}{A_c}
=\frac{UCM_{c,a}}{CAC_c}.
}
\]

`RR` (*recovery ratio*) bằng 1 nghĩa là **đã bù đủ chi phí acquisition theo định nghĩa đóng góp**; nhỏ hơn 1 là chưa thu hồi đủ; lớn hơn 1 là vượt mức bù CAC. Nó **không đồng nghĩa tỷ suất lợi nhuận toàn công ty**.

### 8.1. Bảng cumulative contribution

Đơn vị: **triệu VND**.

| Cohort | Age 0 | Age 1 | Age 2 | Age 3 | Age 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **2026-04** | 6,0 | 13,0 | 21,0 | 28,0 | **34,0** |
| **2026-05** | 10,8 | 24,0 | 35,4 | **45,0** | — |
| **2026-06** | 3,6 | 8,4 | **14,0** | — | — |

Số học:

- April: `6+7+8+7+6=34` triệu.
- May: `10{,}8+13{,}2+11{,}4+9{,}6=45` triệu.
- June: `3{,}6+4{,}8+5{,}6=14` triệu.

### 8.2. Tỷ lệ đã thu hồi theo tuổi cohort

| Cohort | Age 0 | Age 1 | Age 2 | Age 3 | Age 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **2026-04** | 20,00% | 43,33% | **70,00%** | 93,33% | **113,33%** |
| **2026-05** | 25,71% | 57,14% | **84,29%** | **107,14%** | — |
| **2026-06** | 18,00% | 42,00% | **70,00%** | — | — |

Ví dụ:

\[
RR_{\mathrm{May},2}
=\frac{35.400.000}{42.000.000}
\approx\boxed{84{,}29\%}.
\]

Khoản `RR_{\mathrm{May},2}=84,29\%` nói rằng **sau ba tháng lịch kể cả tháng đầu**, tổng contribution quan sát được đã thu hồi khoảng 84,29% chi phí acquisition gắn cho cohort May. **Không** thể đọc thành “84,29% khách hàng May đã hoàn vốn riêng”.

## 9. Payback period: tìm thời điểm đầu tiên chạm ngưỡng

Theo tổng cohort:

\[
\boxed{
a_c^*=\min\left\{
a\ge0: CM^{\mathrm{cum}}_{c,a}\ge A_c
\right\}.
}
\]

Khi giá trị `a_c^*` tồn tại trong dữ liệu đã quan sát, **payback month count** theo quy ước của bài là:

\[
\boxed{P_c^{\mathrm{discrete}}=a_c^*+1\text{ tháng lịch}.}
\]

**Tại sao cộng 1?** Vì `age=0` là **tháng thứ nhất**, `age=1` là tháng thứ hai, `age=4` là **tháng thứ năm**. Cách đếm này theo **calendar periods**, không bảo đảm chính xác số ngày kể từ giao dịch đầu tiên của mọi khách.

### 9.1. Cohort 2026-04 hoàn vốn ở tháng thứ năm

Chi phí thu hút `A_{\mathrm{Apr}}=30` triệu; cumulative tới:

- Hết **age 3** (tháng 7): **28 triệu**, chưa đủ.
- Hết **age 4** (tháng 8): **34 triệu**, đã vượt 30.

Vậy:

\[
a_{\mathrm{Apr}}^*=4,\qquad
\boxed{P_{\mathrm{Apr}}^{\mathrm{discrete}}=5\text{ tháng lịch}.}
\]

Số dư contribution vượt acquisition tại cuối kỳ:

\[
34-30=\boxed{4\text{ triệu VND}}.
\]

### 9.2. Cohort 2026-05 hoàn vốn ở tháng thứ tư

`A_{\mathrm{May}}=42` triệu:

- Hết **age 2** (tháng 7): **35,4 triệu**.
- Hết **age 3** (tháng 8): **45 triệu**.

Vậy:

\[
a_{\mathrm{May}}^*=3,\qquad
\boxed{P_{\mathrm{May}}^{\mathrm{discrete}}=4\text{ tháng lịch}.}
\]

Số dư vượt acquisition `45-42=\boxed{3\text{ triệu VND}}`. **CAC May cao hơn Apr** (350k vs 300k), nhưng May **đã hoàn vốn sớm hơn theo số tháng cohort** vì contribution bình quân các kỳ đầu cao hơn. Đây là một lý do không xếp kênh hoặc cohort chỉ theo CAC.

### 9.3. Cohort 2026-06: chưa quan sát đủ để kết luận payback

`A_{\mathrm{Jun}}=20` triệu, cumulative sau age 2 (hết tháng 8) mới **14 triệu**.

\[
RR_{\mathrm{Jun},2}=14/20=70\%<100\%.
\]

Tại `data_as_of` chỉ biết:

> “Cohort June **chưa hoàn vốn trong ba tháng đã quan sát (age 0–2)**; thời gian hoàn vốn thực chưa được quan sát.”

Không ghi **`payback=0`, `payback=\infty` hoặc “không bao giờ hoàn vốn”**. Khi một cohort chưa chạm ngưỡng, có thể mã hóa **`NOT_YET_OBSERVED`** với `observed_months=3`.

### 9.4. Bảng kết quả chính

| Cohort | CAC | Contribution lũy kế mới nhất | Thu hồi mới nhất | Trạng thái | Payback quan sát |
| --- | ---: | ---: | ---: | --- | --- |
| **2026-04** | 300.000 VND | 34 triệu | 113,33% | **Đã chạm ngưỡng** | **5 tháng lịch (age 4)** |
| **2026-05** | 350.000 VND | 45 triệu | 107,14% | **Đã chạm ngưỡng** | **4 tháng lịch (age 3)** |
| **2026-06** | 250.000 VND | 14 triệu | 70,00% | **Chưa quan sát tới ngưỡng** | **Chưa xác định, ≥3 tháng theo dõi** |

Ghi **“≥3 tháng theo dõi”** chỉ là mô tả cửa sổ hiện có: June đã trải qua **3 kỳ tháng**, chưa hoàn vốn vào cuối kỳ thứ ba, nên nếu sau đó hoàn vốn trong mô hình tháng lịch thì sẽ thuộc **kỳ thứ tư hoặc muộn hơn**. Không dự đoán chính xác kỳ nào khi chưa có dữ liệu.

## 10. Nội suy payback trong một tháng: chỉ là xấp xỉ

Nếu muốn trình bày **một số tháng có phần thập phân** thay vì chỉ biết hoàn vốn ở kỳ thứ tư hay thứ năm, có thể **giả định contribution phát sinh đều trong tháng hoàn vốn**.

Cho `a^*` là age tháng đầu vượt ngưỡng, `C_{a^*-1}` là cumulative contribution cuối tháng trước và `CM_{a^*}>0` là contribution của tháng chạm ngưỡng:

\[
\boxed{
P^{\mathrm{interp}}_c
=a_c^*+
\frac{A_c-CM^{\mathrm{cum}}_{c,a_c^*-1}}
{CM_{c,a_c^*}}
}
\quad \text{tháng lịch quy đổi kể từ đầu tháng cohort.}
\]

Khi `a^*=0`, đặt `CM^{\mathrm{cum}}_{c,-1}=0`. Số `a^*` trước phân số biểu diễn **số tháng lịch đã hoàn tất trước tháng vượt ngưỡng**. Phân số là phần của tháng vượt ngưỡng **nếu contribution đến đều trong tháng**.

### 10.1. Nội suy cohort tháng 4

Hết age 3, Apr thu hồi 28 triệu trên chi phí 30 triệu. Trong age 4, contribution là 6 triệu:

\[
P_{\mathrm{Apr}}^{\mathrm{interp}}
=4+\frac{30-28}{6}
=4+\frac{1}{3}
\approx\boxed{4{,}33\text{ tháng lịch quy đổi}}.
\]

Tương ứng **đạt ngưỡng đâu đó trong tháng lịch thứ năm** dưới giả định tiền đóng góp phân bố đều. Kết quả rời rạc chính xác trong dữ liệu theo tháng vẫn là **5 tháng lịch**.

### 10.2. Nội suy cohort tháng 5

Hết age 2, May thu hồi 35,4 triệu trên chi phí 42 triệu. Age 3 đóng góp 9,6 triệu:

\[
P_{\mathrm{May}}^{\mathrm{interp}}
=3+\frac{42-35{,}4}{9{,}6}
=3+0{,}6875
=\boxed{3{,}6875\text{ tháng lịch quy đổi}}.
\]

### 10.3. Khi nào không nên báo thời gian nội suy?

**Không** nội suy nếu:

- Cohort **chưa chạm ngưỡng** trong các kỳ đã quan sát.
- Monthly contribution của tháng được cho là chạm ngưỡng **không dương** hoặc có sai lệch kế toán khiến phân bố trong tháng không biết.
- Không có quyền tin rằng contribution **xấp xỉ đều** giữa các ngày; ví dụ dịch vụ ghi phí vào ngày cuối tháng.
- Tháng đầu có exposure rất lệch giữa người mua đầu tháng và cuối tháng.
- Dữ liệu cash flow thực cho phép xác định ngày hoàn vốn chính xác hơn — khi đó dùng **timestamp dòng tiền** chứ không nội suy từ tổng tháng.

**Phải ghi đúng nhãn:** “interpolated month-equivalent estimate” **không phải ngày hoàn vốn thực tế của khách hàng**. Mức xấp xỉ 4,33 vs 3,69 không đủ để tuyên bố cohort May chắc chắn tốt hơn về mọi phương diện kinh tế.

## 11. So sánh cohort tại cùng tuổi, không so khi độ trưởng thành khác

Nếu chỉ nhìn **tỷ lệ đã thu hồi mới nhất**, May 107,14%, Apr 113,33%, Jun 70%: người xem dễ kết luận June là cohort kém nhất. Nhưng June mới có **3 tháng quan sát**, còn April có **5 tháng**, May **4 tháng**.

Để so sánh công bằng hơn, đặt một **common horizon `H=3` tháng lịch kể từ entry**: dùng **age 0, 1, 2** cho **cả ba cohort**.

| Cohort | Khách mới | CAC | Cumulative CM hết age 2 | CM/khách hết age 2 | Recovery hết age 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Apr** | 100 | 300k | 21,0 triệu | 210k | **70,00%** |
| **May** | 120 | 350k | 35,4 triệu | 295k | **84,29%** |
| **Jun** | 80 | 250k | 14,0 triệu | 175k | **70,00%** |

**Phát hiện mô tả:** June và April có cùng recovery ratio **70% ở tuổi 2**, mặc dù CAC và biên đóng góp tuyệt đối khác nhau. May thu hồi khoảng **84,29% ở tuổi 2**, nhanh hơn theo metric đã chọn. Đây mới là **so sánh cùng độ trưởng thành**, dù vẫn chưa loại bỏ thay đổi nguồn traffic, seasonality hoặc chính sách.

### 11.1. Lựa chọn common horizon là một quyết định phân tích

Đặt `H=3` trong bộ ví dụ chỉ vì tất cả ba cohort đã có **ít nhất ba kỳ tháng hoàn chỉnh**. Nếu thêm cohort July mới có hai kỳ, horizon chung chỉ còn hai; nếu chỉ muốn xem age 4, chỉ April đủ tuổi, không thể trình bày bảng so ba cohort có ô June/May là 0.

Khi xây dashboard tháng, nên có:

- **Cohort view:** mỗi hàng là tháng đầu, mỗi cột là tuổi `a`, ô chưa trưởng thành = **NA/PENDING**.
- **Common-age comparison:** chỉ so các hàng có đủ tuổi cho horizon `H` cụ thể.
- **Latest observed view:** thể hiện tiến độ hiện tại nhưng **không dùng làm thứ hạng hiệu quả tuyệt đối** khi độ tuổi khác.

### 11.2. Đừng nhầm recovery ratio với xác suất mỗi khách đã hoàn vốn

`CM^{\mathrm{cum}}_{c,a}/A_c` là **tỷ số tài chính tổng của cohort**, không phải một biến Bernoulli. Một số khách tạo contribution rất lớn có thể làm cả nhóm bù CAC dù nhiều người khác chưa tạo đủ contribution riêng. Nếu cần tỷ lệ **khách riêng lẻ đạt ngưỡng LTV≥CAC phân bổ**, đó là một phép tính phân phối ở **customer-level** khác, cần chi phí phân bổ hợp lý cho từng khách và lưu ý độ bất định; không tự đọc tỷ lệ 84,29% là “84,29% khách May đã hòa vốn”.

## 12. Cách đọc ba đường hoàn vốn trên biểu đồ

Một **cumulative recovery chart** hợp lý có:

- Trục X = **tuổi cohort** theo các kỳ calendar month hoàn chỉnh: 1, 2, 3, 4, 5.
- Trục Y = **% CAC đã được bù bằng contribution tích lũy**, không phải % retention.
- Đường ngang **100%** = ngưỡng bù chi phí acquisition.
- **Chấm cuối** ở tháng cuối thực sự quan sát của từng cohort, **không nối đường tới các tháng chưa có dữ liệu**.
- Chú thích `N_c`, `CAC_c`, kỳ snapshot, margin definition.

Trong bộ này:

~~~text
Cohort         Kỳ 1     Kỳ 2     Kỳ 3     Kỳ 4     Kỳ 5
2026-04         20%      43%      70%      93%     113%   ← chạm ngưỡng kỳ 5
2026-05         26%      57%      84%     107%       —    ← chạm ngưỡng kỳ 4
2026-06         18%      42%      70%       —        —    ← chưa quan sát đủ
Ngưỡng         100%     100%     100%     100%     100%
~~~

Nếu đồ thị nối đường June tới recovery 100% bằng một đoạn chấm chấm **dự báo**, cần phân biệt rõ **observed** với **forecast/scenario**. Không lấp ô thiếu bằng 0 rồi vẽ một đường đi xuống giả.

## 13. Ví dụ kênh: CAC thấp không đồng nghĩa payback nhanh

Giả sử khoản acquisition cost tổng theo từng cohort ở bảng chính đã được phân bổ tiếp theo các kênh **Paid Search (PS)**, **Paid Social (SO)** và **Partner (PA)**:

| Cohort | Kênh | Khách mới được phân bổ | Chi phí thu hút phân bổ | CAC kênh |
| --- | --- | ---: | ---: | ---: |
| Apr | **PS** | 55 | 18,0 triệu | ≈327,27k |
| Apr | **SO** | 25 | 8,0 triệu | 320,00k |
| Apr | **PA** | 20 | 4,0 triệu | 200,00k |
| May | **PS** | 60 | 22,0 triệu | ≈366,67k |
| May | **SO** | 40 | 14,0 triệu | 350,00k |
| May | **PA** | 20 | 6,0 triệu | 300,00k |
| Jun | **PS** | 40 | 10,0 triệu | 250,00k |
| Jun | **SO** | 20 | 6,0 triệu | 300,00k |
| Jun | **PA** | 20 | 4,0 triệu | 200,00k |

Các hàng cộng khớp **N=100/120/80** và **cost=30/42/20 triệu** theo cohort. Đây là **chi phí được phân bổ**, không tự chứng minh mỗi đồng spend ở kênh đó gây ra khách hàng mới.

### 13.1. Vì sao không thể tính channel payback từ bảng này?

Chúng ta có **monthly contribution tổng của cả cohort**, nhưng **chưa có monthly contribution theo khách thuộc kênh PS/SO/PA**. Vì thế:

\[
CM_{c,a}=\sum_h CM_{c,h,a}
\]

chỉ là một đẳng thức tổng hợp nếu đã có dữ liệu ở mức `h`, **không cho phép suy ngược từng `CM_{c,h,a}`** từ tổng `CM_{c,a}`.

Ví dụ, dù PA-Apr có CAC chỉ **200k**, ta **không biết** nhóm 20 người PA tạo margin nhanh hay chậm. **Không được tự chia margin của cohort theo tỷ trọng số người hoặc chi phí rồi gọi đó là channel margin thực tế.** Có thể lập một **kịch bản** “margin/khách bằng nhau giữa kênh” để khám phá độ nhạy, nhưng phải ghi rõ là **giả định không được xác minh**.

### 13.2. Công thức payback theo kênh khi có đủ dữ liệu

Với kênh `h`, cohort `c`:

\[
CAC_{c,h}=\frac{A_{c,h}}{N_{c,h}},
\]
\[
RR_{c,h,a}
=\frac{\sum_{j=0}^{a}CM_{c,h,j}}{A_{c,h}},
\]

và `P_{c,h}` là kỳ đầu `RR_{c,h,a}\ge1` khi có quan sát đầy đủ.

Điều kiện: cost được **phân bổ nhất quán và không đếm hai lần**, customer attribution rule được chốt, margin nối đúng **nhóm khách của kênh**, không chọn một mẫu khách khác khi làm numerator.

## 14. Attribution: kênh nào “sở hữu” khách mới?

Một khách có thể thấy quảng cáo PS, đọc bài SEO, nhấn email, rồi thực hiện đơn trả phí. Vì vậy “khách mới do PS thu hút” không phải một sự thật tự hiển nhiên; cần một **attribution policy**:

- **First touch:** gắn khách cho điểm chạm đầu hợp lệ trong lookback.
- **Last eligible touch:** gắn cho điểm chạm gần conversion nhất trong lookback.
- **Multi-touch fractional:** phân bổ credit theo một quy tắc trọng số, tổng trọng số bằng 1.
- **Experimental/incrementality:** muốn ước lượng khách tăng thêm **do kênh**, cần thiết kế holdout, geo experiment hoặc phương pháp nhân quả phù hợp.

**Attribution shares không tương đương causal incrementality.** Một kênh nhận nhiều credit có thể chủ yếu nhận khách vốn sẽ mua ngay cả khi không có quảng cáo; ngược lại một kênh mới có hiệu quả tăng thêm nhưng ít credit do quy tắc last touch.

### 14.1. Khớp chi phí và số khách theo cùng định nghĩa

Nếu dùng **100% last-touch attribution**:

\[
\sum_h N_{c,h}=N_c
\]

cho các kênh tạo thành một phân hoạch đầy đủ của cohort. Nếu dùng **fractional credit**, tổng **credit-weighted customers** theo kênh có thể cộng về `N_c`, nhưng `N_{c,h}` có thể là số **thập phân credit units**, **không phải số người duy nhất**. Trong báo cáo phải đặt tên `credited_conversions`, không hiển thị như headcount đếm người nguyên.

Chi phí acquisition dùng phải tính phần có liên quan và quy tắc phân bổ nhất quán với nhóm khách. Nếu một chiến dịch đẩy cả brand, organic và paid mà chỉ có một bảng chi phí tổng, không tự phân chia chính xác đến từng cohort mà thiếu căn cứ.

### 14.2. Lag từ spend đến conversion

Một chính sách ví dụ:

> “Giao dịch đầu tiên trong tháng c được nối với các touchpoints hợp lệ từ 30 ngày trước conversion; chiến dịch có thể chạy ở tháng c−1. Cost được phân bổ theo credit cho những khách thuộc cohort c; phần spend không quy được hoặc phục vụ khách hiện hữu phải được reconciled và báo riêng.”

Cách này có thể khác **spend in calendar month c / buyers first paid in month c**. Cả hai có thể là KPI hợp lý cho mục tiêu khác nhau, nhưng **không được đổi qua lại không thông báo**.

## 15. Cohort khách mới gồm paid và organic: mẫu số nào đúng?

Nếu tổng acquisition cost chỉ gồm paid campaigns nhưng denominator gồm **mọi khách mới paid + organic**, CAC sẽ bị **thấp** so với CAC paid-attributed nếu organic chiếm tỷ trọng đáng kể. Đây có thể là một **blended CAC** chủ ý, nhưng phải ghi chính xác:

| KPI | Tử số | Mẫu số | Điều cần diễn giải |
| --- | --- | --- | --- |
| **Paid CAC** | Chi phí paid theo attribution scope | Khách mới credited/attributed paid | Không đại diện organic |
| **Blended CAC** | Acquisition cost trong scope toàn công ty | Tất cả khách mới trong scope | Nhạy với tỷ trọng paid/organic |
| **Channel CAC** | Acquisition cost phân bổ kênh `h` | Khách mới kênh `h` theo policy | Nhạy với attribution và credit |
| **Marginal/incremental CAC** | Chi phí tăng thêm theo can thiệp | Khách **tăng thêm** do can thiệp | Cần thiết kế nhân quả, không suy từ last touch |

**Không có một loại CAC duy nhất đúng cho mọi quyết định.** Nếu cần quyết định mở rộng ngân sách, **incremental unit economics** có thể khác đáng kể so với CAC lịch sử do khách mới ở mức spend tiếp theo khó thu hút hơn.

## 16. Churn và repeat purchase tác động payback ra sao?

Số khách trong cohort **giữ nguyên**:

\[
N_c=\text{số khách thu hút lần đầu của cohort c}.
\]

Nhưng contribution theo tháng có thể đến từ:

- Khách mua lại.
- Khách dùng nhiều dịch vụ hợp lệ trong một tháng.
- Khách không mua thêm nhưng phát sinh phí/điều chỉnh liên quan đơn cũ.
- Khoản refund/cost correction làm **đóng góp âm**.

Một người **không còn hoạt động** có contribution bằng 0 trong tháng đó nếu đã xác minh không có khoản phát sinh; họ **không bị xóa** khỏi denominator `N_c`.

### 16.1. “Contribution per active customer” là KPI khác

Cho một cohort có `N=100` khách đầu tiên, age 2 có `40` người active và tạo `8` triệu contribution:

\[
\text{CM per acquired customer}=8.000.000/100=80.000,
\]
\[
\text{CM per active customer}=8.000.000/40=200.000.
\]

Cả hai có ý nghĩa:

- **80k** dùng để xem mỗi khách đã thu hút trả lại bao nhiêu tiền cho CAC ban đầu.
- **200k** mô tả cường độ kinh tế trong những khách còn active.

Không dùng **200k** ở tử số cumulative payback với **CAC per acquired customer** rồi tuyên bố hoàn vốn nhanh hơn. Đó là **trộn denominator** và tạo survivorship bias.

### 16.2. Không suy churn từ doanh thu bằng 0 một tháng

Một số dịch vụ không được dùng hàng tháng. Không mua trong age 1 có thể vì nhu cầu theo chu kỳ hoặc mục tiêu đã hoàn thành, không chứng minh khách rời bỏ vĩnh viễn. Khi dự báo payback, nên xem **repeat purchase window, completion, propensity và mùa vụ**, không ép mọi khách có contribution 0 một tháng thành churn absorbing state.

## 17. Tỷ lệ thu hồi tổng hợp của nhiều cohort: bẫy khác độ tuổi

Tại snapshot, nếu cộng ba cohort:

\[
CM^{\mathrm{obs}}_{\mathrm{all}}
=34+45+14=\boxed{93\text{ triệu VND}},
\]
\[
A_{\mathrm{all}}=30+42+20=\boxed{92\text{ triệu VND}},
\]
\[
RR^{\mathrm{latest}}_{\mathrm{all}}=93/92\approx101{,}09\%.
\]

Đúng phép chia, nhưng **không có nghĩa “toàn bộ cohort đã hoàn vốn theo cùng lịch tuổi”**:

- April được theo **5 kỳ**.
- May được theo **4 kỳ**.
- June được theo **3 kỳ**.

Tổng `93/92` **trộn các tuổi khác nhau**. Nó có thể hữu ích cho reconciliation mức tổng tại một snapshot, nhưng **không** cho payback period chung hoặc nói cohort June đã bù CAC.

### 17.1. So tổng hợp ở cùng tuổi 2

Cùng tuổi `a=2`, tổng cumulative:

\[
21+35{,}4+14=70{,}4\text{ triệu},
\]
\[
RR_{\mathrm{combined},a=2}
=\frac{70{,}4}{92}
\approx76{,}52\%.
\]

Đây là **weighted recovery at age 2** của ba cohort trong bài. Nó **không** là trung bình số học của ba recovery rates:

\[
\frac{70\%+84{,}29\%+70\%}{3}\approx74{,}76\%.
\]

Vì chi phí acquisition mỗi cohort khác nhau, pooled ratio hợp lý theo cùng scope là **tổng contribution / tổng cost**, tức **trung bình có trọng số theo acquisition cost**.

### 17.2. Khi tổng cost và contribution không cùng scope

Không thể cộng contribution của **paid+organic cohort** rồi chia chỉ paid spend, hoặc cộng CAC cost theo ba kênh nhưng lấy margin của một kênh. Bất cứ tổng hợp nào cũng cần cùng **population, acquisition definition, margin policy và currency**.

## 18. Bổ sung ROAS, LTV/CAC và ROI để không đổi tên metric

| Metric | Công thức khái quát | Điều đo | Không thay cho |
| --- | --- | --- | --- |
| **CAC** | Acquisition cost / new acquired customers | Chi phí thu hút một khách | Chất lượng và lợi nhuận vòng đời |
| **CAC payback** | Kỳ đầu cumulative contribution ≥ acquisition cost | Thời gian bù chi phí thu hút | ROAS, IRR, chính xác ngày thu tiền |
| **Recovery ratio** | Cumulative contribution / acquisition cost | Mức bù CAC tới một horizon | Xác suất một khách đã hoàn vốn |
| **LTV/CAC** | Lifetime contribution value / acquisition cost per customer | Giá trị trọn vòng đời tương đối với CAC | Payback **thời gian** |
| **ROAS** | Attributed ad revenue / ad spend | Doanh thu quy về quảng cáo so chi phí quảng cáo | Contribution margin hoặc incremental ROAS |
| **ROI** | (Benefit−Cost)/Cost, với phạm vi benefit/cost xác định | Tỷ suất sinh lợi của khoản đầu tư | Tự động là customer cohort payback |
| **Cash payback** | Kỳ dòng tiền tích lũy thuần bù dòng tiền đầu tư | Dòng tiền thực | Contribution-margin accrual payback |

Ví dụ, `ROAS=3` có thể đi kèm contribution thấp nếu phần lớn doanh thu chuyển cho đối tác, có hoàn tiền, hỗ trợ cao. Một `LTV/CAC=3` có thể vẫn hoàn vốn **rất chậm** nếu khách tạo giá trị trong nhiều năm; trong điều kiện vốn hạn chế, **thời gian bù vốn** vẫn quan trọng.

### 18.1. LTV là dự báo, payback hiện tại có thể là quan sát

Nếu một cohort mới có ba tháng dữ liệu, “12-month LTV” gần như chắc chắn cần **ước lượng phần chưa quan sát**. Không ghép forecast contribution vào cumulative observed rồi viết “đã hoàn vốn sau 5 tháng”. Cách làm đúng là báo riêng:

- **Observed-to-date recovery/payback**.
- **Forecast payback**, đi kèm mô hình, giả định repeat/churn, biên độ bất định và phương án bất lợi.

### 18.2. Tiền có giá trị theo thời gian

Payback không chiết khấu **không xét cost of capital**. Với dòng contribution tương lai, khi phân tích đầu tư dài hạn có thể xem:

\[
NPV=-A_c+\sum_{a\ge0}
\frac{CM_{c,a}}{(1+r)^{t_a}},
\]

trong đó `r` là suất chiết khấu **cùng kỳ** và `t_a` biểu diễn thời gian tương ứng. Đây là thước đo tài chính khác, đòi giả định rõ; **không** thay tên NPV dương thành “CAC hoàn vốn trong N tháng” nếu không tính riêng thời điểm bù chi phí.

## 19. Right censoring: chưa hoàn vốn khác không thể hoàn vốn

Thời gian từ acquisition đến khi cumulative contribution **lần đầu vượt CAC** là một biến thời gian đến sự kiện (*time-to-event*). Những cohort còn trẻ chưa quan sát hết một horizon cần được xem là **right-censored** đối với sự kiện payback.

Cho `T_c` là kỳ hoàn vốn và `H_c` là số kỳ tháng đã quan sát. Thông tin ở snapshot gồm:

\[
\widetilde T_c=\min(T_c,H_c),
\qquad
\delta_c=\mathbf{1}(T_c\le H_c).
\]

Với June:

- `H_{\mathrm{Jun}}=3` kỳ tháng (age 0–2).
- `\delta_{\mathrm{Jun}}=0`: **chưa có lần chạm ngưỡng trong phần dữ liệu**.
- Chỉ biết `T_{\mathrm{Jun}}>3` kỳ tháng theo quy ước kiểm tra tại **cuối mỗi tháng**, nếu không có điều chỉnh tương lai chưa ghi nhận.

**Không** được đặt `T_{\mathrm{Jun}}=3` hoặc `\infty` trong bảng so các cohort. Nếu một báo cáo dùng “average payback” chỉ trung bình April và May, đó là **trung bình điều kiện trên cohort đã hoàn vốn**, có nguy cơ chọn lọc ra những cohort nhanh nhất.

### 19.1. Không áp Kaplan–Meier máy móc lên ba cohort tổng

Ba cohort ở đây **không phải ba khách hàng độc lập**, và sự kiện “tổng contribution của cohort vượt tổng CAC” không phải một sự kiện riêng của từng khách một cách trực tiếp. Nếu muốn nghiên cứu phân phối **payback theo khách hoặc theo nhiều cohort**, phải định nghĩa estimand đúng và đủ số cụm quan sát. Chỉ có ba cohort cộng gộp thì không nên mô phỏng một **survival curve có vẻ chắc chắn**.

Hơn nữa, khi cumulative margin có thể **giảm sau khi đã vượt CAC** do refund, định nghĩa “first crossing” cần so với yêu cầu **sustained payback**. Các công cụ survival thông thường cho sự kiện hấp thụ phải được dùng đúng với định nghĩa.

### 19.2. Cửa sổ dữ liệu và độ trễ phải được chốt

Các tình trạng quan sát:

| Trạng thái | Ý nghĩa | Xử lý khi tính payback |
| --- | --- | --- |
| **OBSERVED_PAID_BACK** | Đã có tháng có cumulative CM ≥ allocated cost | Báo kỳ crossing thực quan sát |
| **NOT_YET_OBSERVED** | Đã quan sát các tháng hoàn chỉnh, chưa chạm ngưỡng | Báo số tháng đã theo dõi và recovery mới nhất |
| **PENDING_MONTH** | Tháng tuổi tiếp theo chưa đóng sổ | Không gán 0/không suy ra thất bại |
| **UNKNOWN_FINANCE_COVERAGE** | Thiếu ledger, cost allocation, hoàn tiền hoặc watermark | Chưa đủ điều kiện kết luận |
| **REVISED_AFTER_CLOSE** | Backfill/điều chỉnh sau snapshot cũ | Version hóa kết quả và giải thích thay đổi |

**Không lấy số 0 từ SQL COALESCE làm bằng chứng “không có doanh thu” nếu dữ liệu có thể còn thiếu.** Chỉ xác nhận 0 khi sổ và nguồn dữ liệu của đúng kỳ đã được chứng minh hoàn chỉnh.

## 20. First crossing và sustained payback khi có refund

Trong bộ dữ liệu chính mọi monthly contribution đều dương nên cumulative tăng. Trên thực tế, một khoản hoàn tiền lớn có thể làm **cumulative contribution giảm**.

**Ví dụ độc lập, đơn vị triệu VND, không cộng vào ba cohort:** chi phí acquisition `A=10`; monthly contribution theo các kỳ là `[5,6,-4,4]`. Cumulative:

| Kỳ | Contribution tháng | Cumulative | So với CAC 10 |
| --- | ---: | ---: | --- |
| 1 | 5 | 5 | Chưa đạt |
| 2 | 6 | **11** | **Đạt lần đầu** |
| 3 | −4 | **7** | Lại thấp hơn |
| 4 | 4 | **11** | Vượt ngưỡng lần nữa |

Nếu chỉ hỏi **first observed crossing**, kết quả là **kỳ 2**. Nhưng nếu chính sách tài chính yêu cầu **đã bù CAC và không xuống dưới ngưỡng nữa trong cửa sổ theo dõi**, kỳ 2 chưa thỏa; cuối kỳ 4 mới lại trên ngưỡng.

Định nghĩa **sustained payback cho cả tương lai vô hạn** không thể xác nhận chỉ từ dữ liệu tới kỳ 4; ta chỉ có thể nói **sustained within observed horizon** nếu các kỳ còn lại của horizon đều đạt ngưỡng. Khi có refund sau snapshot, phải cập nhật kết quả theo accounting policy, không giữ một nhãn “đã thu hồi vĩnh viễn” thiếu điều kiện.

### 20.1. Hai cách xử lý refund đều cần ghi rõ

1. **Restate tháng gốc:** hoàn tiền liên quan giao dịch tháng 4 được ghi giảm contribution tháng 4 khi khóa sổ có điều chỉnh hồi tố.
2. **Recognize tháng phát sinh điều chỉnh:** dòng refund được ghi âm trong tháng công nhận refund (ví dụ tháng 8).

Hai cách dẫn tới **đường cumulative và tháng crossing khác nhau**. Không trộn chúng trong cùng dashboard. Chọn theo chuẩn đối soát sổ và mục đích phân tích, với một phiên bản `metric_definition` rõ.

## 21. Độ nhạy: kết luận đổi khi CAC hoặc margin đổi

Cách kiểm tra quan trọng là **thay đổi giả định kinh tế nhưng giữ nguyên cohort và tuổi quan sát**, xem status payback còn bền vững không.

### 21.1. CAC April cao hơn 20%

Nếu một khoản acquisition cost trước đó bị bỏ sót, nâng `A_{\mathrm{Apr}}` từ **30** lên **36 triệu** (giả định độc lập):

\[
RR_{\mathrm{Apr},4}^{\mathrm{new}}
=34/36\approx94{,}44\%.
\]

April **không còn vượt ngưỡng trong 5 tháng quan sát**, thay vì kết luận đã payback kỳ thứ năm. Đây là **sensitivity case**, không phải thực tế chi phí mới phát hiện.

### 21.2. Contribution của May thấp hơn 10%

Nếu margin của May ở tất cả bốn kỳ được điều chỉnh xuống **90%** (ví dụ các chi phí biến đổi bị bỏ sót):

\[
CM_{\mathrm{May}}^{\mathrm{cum,new}}
=45\times0{,}9=40{,}5\text{ triệu},
\]
\[
RR_{\mathrm{May},3}^{\mathrm{new}}
=40{,}5/42\approx96{,}43\%.
\]

May cũng chuyển từ **đã chạm ngưỡng** sang **chưa chạm ngưỡng trong bốn kỳ**.

### 21.3. Ngược lại: CAC May thấp hơn 20%

Nếu phạm vi acquisition cost được định nghĩa nhỏ hơn 20%:

\[
A_{\mathrm{May}}^{\mathrm{new}}=42\times0{,}8=33{,}6\text{ triệu},
\]

thì May đã vượt 33,6 triệu ngay **age 2**, vì cumulative age 2 là **35,4 triệu**. Theo định nghĩa mới, May payback ở **kỳ thứ ba**, không phải kỳ thứ tư.

Như vậy **một con số payback không tách rời định nghĩa cost/margin**. Báo cáo phải ghi `cost_scope`, `margin_scope` và phiên bản kế toán; một thay đổi chính sách hạch toán có thể làm payback “cải thiện” trên giấy mà hành vi khách hàng không thay đổi.

### 21.4. Bảng kịch bản kiểm tra, không trộn vào thực tế

| Kịch bản | Thay đổi giả định | Recovery mới nhất | Kết luận trong horizon quan sát |
| --- | --- | ---: | --- |
| **Apr gốc** | Cost 30m, CM 34m | 113,33% | Payback kỳ 5 |
| Apr cost +20% | Cost **36m**, CM giữ 34m | **94,44%** | Chưa quan sát crossing |
| **May gốc** | Cost 42m, CM 45m | 107,14% | Payback kỳ 4 |
| May CM −10% | Cost 42m, CM **40,5m** | **96,43%** | Chưa quan sát crossing |
| May cost −20% | Cost **33,6m**, CM giữ 45m | **133,93%** | Payback kỳ 3 |

Không thể cộng các kịch bản thành một dashboard “số liệu lịch sử”; chúng là **các world giả định khác nhau**.

## 22. Dự báo June: phải tách dự báo khỏi dữ liệu quan sát

June còn **6 triệu VND** contribution để bù đủ CAC 20 triệu sau age 2:

\[
\text{Remaining acquisition cost}
=20-14=\boxed{6\text{ triệu VND}}.
\]

Đặt các kịch bản cực kỳ đơn giản **từ age 3 trở đi** (tất cả số liệu mới là giả định):

| Kịch bản từ age 3 | CM giả định cho mỗi tháng tương lai | Khi nào cumulative lần đầu đạt 20m? | Trạng thái |
| --- | ---: | --- | --- |
| **Nhanh** | **6 triệu/tháng** | Age 3 (tháng thứ 4) | Forecast, không quan sát |
| **Giữa** | **3 triệu/tháng** | Age 4 (tháng thứ 5) | Forecast |
| **Chậm** | **2 triệu/tháng** | Age 5 (tháng thứ 6) | Forecast |
| **Không thêm margin** | **0** | Không đạt trong bất kỳ tháng nào theo giả định này | Scenario, không kết luận thực tế |

**Không có cơ sở khẳng định June sẽ đạt kịch bản nào từ ba dòng observed**. Các kịch bản chỉ giúp trả lời: “Nếu repeat contribution tương lai ở các mức ấy, điểm hoàn vốn thay đổi ra sao?”.

### 22.1. Khi cần forecast nghiêm túc hơn

Một mô hình forecast có thể dùng:

- Lịch sử nhiều cohort cũ **đủ thời gian theo dõi**.
- Repeat purchase/retention theo tuổi cohort và nhóm khách.
- Mức contribution theo khách active, refunds/chargebacks/costs.
- Seasonality, mức giá, supply availability và thay đổi chính sách.
- Backtesting theo thời gian: forecast tại snapshot quá khứ rồi so với actual sau này.
- Prediction intervals/scenarios và quy tắc không sử dụng dữ liệu tương lai khi train.

Các dự báo chỉ có giá trị khi **nói rõ giả định và mức bất định**. Không ép mô hình trả một tháng hoàn vốn cụ thể cho cohort vốn có khả năng **không bao giờ bù đủ acquisition cost**.

## 23. So sánh nhiều cohort mà không tự tạo selection bias

Các cohort April, May, June không phải ba nhóm được randomize. Khác nhau có thể do:

- Thời điểm acquisition và mùa vụ chuyển nhà.
- Mức spend/cạnh tranh quảng cáo, bid strategy và saturation.
- Kênh/creative mix, địa bàn, thiết bị, gói dịch vụ.
- Thay đổi onboarding, pricing, ưu đãi, phương thức thanh toán.
- Khả năng cung cấp dịch vụ, refund policies và chất lượng hỗ trợ.
- Khác nhau về ngày trong tháng khi có giao dịch đầu.
- Chất lượng dữ liệu/định nghĩa financial events trong từng tháng.

Vì vậy “May hoàn vốn nhanh hơn April” là **kết quả quan sát của cohort theo định nghĩa**, không chứng minh **thay đổi marketing trong May gây hoàn vốn nhanh**.

### 23.1. Quan sát theo cohort first-paid là một kiểu lựa chọn

Nếu một chiến dịch mới làm tăng **tỷ lệ đăng ký nhưng giảm tỷ lệ mua đầu tiên**, phân tích chỉ khách **đã mua lần đầu** có thể cho CAC/payback trông đẹp trong khi **chi phí thu hút toàn bộ phễu** xấu đi. Khi quyết định về ngân sách, nên theo dõi thêm:

- Marketing spend / eligible prospects.
- Qualified lead và first-paid conversion.
- Cost per qualified buyer đúng attribution.
- Payback theo cohort first-paid, nhưng với **chi phí ở toàn bộ funnel** được phân bổ hợp lý.

Trong A/B về thu hút khách, **chọn chỉ người đã thành khách sau treatment** để so chất lượng khách có thể gây **post-treatment selection**; primary metric nên gắn với **đối tượng randomize trước can thiệp** nếu muốn causal effect.

### 23.2. Đặt thước đo theo kênh và thời kỳ

Nếu PS-Apr có CAC 327k và PS-Jun 250k, sự khác biệt có thể do creative, bid, thành phần khách, attribution window hoặc cost allocation. Không tự tuyên bố “PS ngày càng hiệu quả” khi mới có **một số CAC** và chưa đo **biên đóng góp cùng tuổi, incremental customers và uncertainty**.

## 24. Python/pandas: tạo bảng cohort và contribution tự chứa

Đoạn mã bên dưới tái tạo **đúng dữ liệu chính** ở mục 7 bằng số nguyên VND. Nó **không đọc dữ liệu thật** và không tạo danh tính khách hàng cá nhân. Đây là ví dụ tính **cohort aggregates đã được kiểm toán về grain**, không thay cho bước kiểm tra event-level trong hệ thống thật.

~~~python
import numpy as np
import pandas as pd

COHORTS = pd.DataFrame([
    {
        "cohort_month": "2026-04",
        "new_customers": 100,
        "acquisition_cost_vnd": 30_000_000,
    },
    {
        "cohort_month": "2026-05",
        "new_customers": 120,
        "acquisition_cost_vnd": 42_000_000,
    },
    {
        "cohort_month": "2026-06",
        "new_customers": 80,
        "acquisition_cost_vnd": 20_000_000,
    },
])

MARGIN_BY_AGE_VND = {
    "2026-04": [
        6_000_000, 7_000_000, 8_000_000,
        7_000_000, 6_000_000,
    ],
    "2026-05": [
        10_800_000, 13_200_000,
        11_400_000, 9_600_000,
    ],
    "2026-06": [
        3_600_000, 4_800_000, 5_600_000,
    ],
}

LAST_CLOSED_MONTH = "2026-08"
DATA_AS_OF = pd.Timestamp("2026-09-03T00:00:00Z")
assert DATA_AS_OF >= pd.Timestamp(
    "2026-09-01T00:00:00Z"
) + pd.Timedelta(days=2)

def month_number(ym: str) -> int:
    period = pd.Period(ym, freq="M")
    return period.year * 12 + period.month

monthly_rows = []
for cohort_month, margins in MARGIN_BY_AGE_VND.items():
    max_observed_age = (
        month_number(LAST_CLOSED_MONTH)
        - month_number(cohort_month)
    )
    assert len(margins) == max_observed_age + 1
    for age, contribution in enumerate(margins):
        calendar_month = str(
            pd.Period(cohort_month, freq="M") + age
        )
        monthly_rows.append({
            "cohort_month": cohort_month,
            "age_month": age,
            "calendar_month": calendar_month,
            "contribution_vnd": int(contribution),
        })

MONTHLY = pd.DataFrame(monthly_rows).sort_values(
    ["cohort_month", "age_month"]
).reset_index(drop=True)

assert len(COHORTS) == 3
assert COHORTS["cohort_month"].is_unique
assert (COHORTS["new_customers"] > 0).all()
assert (COHORTS["acquisition_cost_vnd"] > 0).all()
assert len(MONTHLY) == 5+4+3
assert MONTHLY["cohort_month"].isin(
    COHORTS["cohort_month"]
).all()
assert not MONTHLY.duplicated(
    ["cohort_month", "age_month"]
).any()
assert MONTHLY["calendar_month"].max() == "2026-08"
assert COHORTS["new_customers"].sum() == 300
assert COHORTS["acquisition_cost_vnd"].sum() == 92_000_000
assert MONTHLY["contribution_vnd"].sum() == 93_000_000

print("Acquisition cohorts:")
print(COHORTS)
print("Observed cohort-month contribution:")
print(MONTHLY)
~~~

### 24.1. Cách các tháng khớp lịch

`pd.Period("2026-04","M")+4` cho **2026-08**. Trong tập dữ liệu:

- April có **5 kỳ** từ Apr đến Aug.
- May có **4 kỳ** từ May đến Aug.
- June có **3 kỳ** từ Jun đến Aug.

Mã kiểm tra **số tháng quan sát cần có** dựa trên tháng chốt cuối. Nếu người học vô tình bổ sung age 3 cho June (Sep 2026) trong bảng tại snapshot tháng 8, assertion sẽ thất bại; như vậy tránh sử dụng dữ liệu tương lai.

### 24.2. Dữ liệu tổng hợp không đủ để kiểm chứng identity

Vì `COHORTS` chỉ có số khách mới tổng, đoạn mã giả định các khách đã được deduplicate từ hệ thống đầu vào. Trong thực tế, cần kiểm tra **first-paid timestamp**, customer ID, eligibility, channel assignment và ledger postings theo khách **trước khi nhóm tháng**. Đừng dùng một assertion trên bảng tổng làm chứng cứ rằng identity đã được làm sạch.

## 25. Python: CAC, cumulative contribution và payback quan sát

Chạy tiếp từ `COHORTS` và `MONTHLY`. Phép `merge(validate="many_to_one")` bảo đảm mỗi cohort month gắn với **một** dòng cost/cohort-size; không nhân cost do raw ledger có nhiều transactions.

~~~python
data = MONTHLY.merge(
    COHORTS,
    on="cohort_month",
    how="left",
    validate="many_to_one",
)
assert data["new_customers"].notna().all()
assert data["acquisition_cost_vnd"].notna().all()

data["cac_vnd"] = (
    data["acquisition_cost_vnd"] / data["new_customers"]
)
data["monthly_cm_per_new_customer_vnd"] = (
    data["contribution_vnd"] / data["new_customers"]
)
data["cumulative_contribution_vnd"] = (
    data.groupby("cohort_month")["contribution_vnd"].cumsum()
)
data["cum_cm_per_new_customer_vnd"] = (
    data["cumulative_contribution_vnd"] / data["new_customers"]
)
data["recovery_ratio"] = (
    data["cumulative_contribution_vnd"]
    / data["acquisition_cost_vnd"]
)
data["net_after_acquisition_vnd"] = (
    data["cumulative_contribution_vnd"]
    - data["acquisition_cost_vnd"]
)

# Kiểm chứng CAC và cumulative CM từ dữ liệu gốc.
expected_cac = {
    "2026-04": 300_000,
    "2026-05": 350_000,
    "2026-06": 250_000,
}
expected_cumulative = {
    "2026-04": [
        6_000_000, 13_000_000,
        21_000_000, 28_000_000, 34_000_000,
    ],
    "2026-05": [
        10_800_000, 24_000_000,
        35_400_000, 45_000_000,
    ],
    "2026-06": [
        3_600_000, 8_400_000, 14_000_000,
    ],
}
for cohort, g in data.groupby("cohort_month", sort=True):
    assert np.isclose(g["cac_vnd"].iloc[0], expected_cac[cohort])
    assert g["cumulative_contribution_vnd"].tolist() == (
        expected_cumulative[cohort]
    )

assert np.isclose(
    data.loc[
        (data["cohort_month"] == "2026-05")
        & (data["age_month"] == 2),
        "recovery_ratio",
    ].iloc[0],
    35_400_000/42_000_000
)

print(data[[
    "cohort_month", "age_month", "calendar_month",
    "new_customers", "cac_vnd",
    "contribution_vnd", "cumulative_contribution_vnd",
    "recovery_ratio", "net_after_acquisition_vnd",
]].to_string(index=False))
~~~

### 25.1. Một tháng không có giao dịch có thể có contribution bằng 0 hoặc âm

Nếu đã biết sổ tài chính của một kỳ đầy đủ và người trong cohort không có đơn hoặc điều chỉnh, contribution có thể bằng **0**. Nếu có refund/cost correction, contribution có thể **âm**. Không sinh “0” cho một tháng **chưa đóng sổ** hoặc tài khoản thiếu ledger. Trong bộ dữ liệu giả định mọi tháng từ entry tới Aug đều có tổng contribution được quan sát; ngoài khoảng đó mã không sinh dòng.

## 26. Python: tìm kỳ crossing và thời gian nội suy

Đoạn này xác định:

- **Observed payback month count:** `age^*+1` nếu có crossing.
- **Interpolated month equivalent:** `age^*+(A-C_{\mathrm{prev}})/CM_{\mathrm{cross}}`, chỉ áp dụng nếu tháng vượt ngưỡng có CM dương và đã chốt.
- **NOT_YET_OBSERVED:** giữ `payback_months` và `interpolated_months` là `NaN`, không ép 0.

~~~python
payback_rows = []

for cohort, g in data.groupby("cohort_month", sort=True):
    g = g.sort_values("age_month").reset_index(drop=True)
    acquired = int(g["new_customers"].iloc[0])
    cost = int(g["acquisition_cost_vnd"].iloc[0])
    hits = g.loc[g["cumulative_contribution_vnd"] >= cost]
    observed_months = len(g)

    if hits.empty:
        status = "NOT_YET_OBSERVED"
        month_count = np.nan
        interpolated = np.nan
        first_age = np.nan
    else:
        first = hits.iloc[0]
        first_age = int(first["age_month"])
        month_count = first_age + 1
        status = "OBSERVED_PAID_BACK"

        cm_in_crossing = float(first["contribution_vnd"])
        prev_cum = (
            0.0 if first_age == 0
            else float(
                g.loc[
                    g["age_month"] == first_age - 1,
                    "cumulative_contribution_vnd",
                ].iloc[0]
            )
        )
        interpolated = (
            first_age + (cost-prev_cum)/cm_in_crossing
            if cm_in_crossing > 0 else np.nan
        )

    payback_rows.append({
        "cohort_month": cohort,
        "new_customers": acquired,
        "cac_vnd": cost/acquired,
        "observed_months": observed_months,
        "latest_cm_vnd": int(
            g["cumulative_contribution_vnd"].iloc[-1]
        ),
        "latest_recovery": float(
            g["recovery_ratio"].iloc[-1]
        ),
        "payback_status": status,
        "payback_age": first_age,
        "payback_calendar_months": month_count,
        "interpolated_months": interpolated,
    })

payback = pd.DataFrame(payback_rows).sort_values(
    "cohort_month"
).reset_index(drop=True)

apr, may, jun = [
    payback.loc[payback["cohort_month"] == c].iloc[0]
    for c in ["2026-04", "2026-05", "2026-06"]
]
assert apr["payback_status"] == "OBSERVED_PAID_BACK"
assert apr["payback_calendar_months"] == 5
assert np.isclose(apr["interpolated_months"], 4+2/6)
assert may["payback_calendar_months"] == 4
assert np.isclose(may["interpolated_months"], 3+6.6/9.6)
assert jun["payback_status"] == "NOT_YET_OBSERVED"
assert jun["observed_months"] == 3
assert pd.isna(jun["payback_calendar_months"])
assert pd.isna(jun["interpolated_months"])

print(payback.round(4).to_string(index=False))
~~~

### 26.1. Vì sao dùng `np.nan` thay cho 0?

`0 tháng` sẽ ngụ ý hoàn vốn ngay tại entry; `NOT_YET_OBSERVED` nghĩa là **chưa thấy crossing trong horizon đã theo dõi**. Giữ trống payback cho June giúp dashboard không tự đưa June thành cohort tốt nhất (0 tháng) hoặc tệ nhất (∞ tháng).

### 26.2. Nếu cumulative lên rồi xuống?

Đoạn mã chọn **first crossing** và không tự kiểm tra **sustained payback**. Để định nghĩa một thời điểm “luôn trên CAC tới hết kỳ đã quan sát”, có thể tính cho mỗi age xem **mọi cumulative value từ age đó tới hết cửa sổ** còn ≥cost không. Nhưng ngay cả khi đúng trong lịch sử, không thể khẳng định sẽ không có refund tương lai.

## 27. Python: so common age và giữ ô tương lai là NA

Chạy tiếp:

~~~python
H = 2  # Tuổi thứ 3: age0, age1, age2 đều đã đóng sổ.
at_age_2 = (
    data.loc[data["age_month"] == H, [
        "cohort_month", "new_customers",
        "acquisition_cost_vnd",
        "cumulative_contribution_vnd", "recovery_ratio",
    ]]
    .sort_values("cohort_month")
    .reset_index(drop=True)
)

assert len(at_age_2) == 3
expected_age2 = {
    "2026-04": 0.7,
    "2026-05": 35.4/42,
    "2026-06": 0.7,
}
for row in at_age_2.itertuples(index=False):
    assert np.isclose(
        row.recovery_ratio,
        expected_age2[row.cohort_month]
    )

pooled_equal_age = (
    at_age_2["cumulative_contribution_vnd"].sum()
    / at_age_2["acquisition_cost_vnd"].sum()
)
assert np.isclose(pooled_equal_age, 70_400_000/92_000_000)

heatmap_table = (
    data.pivot(
        index="cohort_month",
        columns="age_month",
        values="recovery_ratio",
    )
    .reindex(index=["2026-04", "2026-05", "2026-06"],
             columns=[0, 1, 2, 3, 4])
)
assert pd.isna(heatmap_table.loc["2026-05", 4])
assert pd.isna(heatmap_table.loc["2026-06", 3])
assert pd.isna(heatmap_table.loc["2026-06", 4])

print("Equal-age recovery at age2:")
print(at_age_2)
print("Pooled equal-age recovery:", pooled_equal_age)
print("Cohort-age matrix; NA = NOT OBSERVED:")
print((heatmap_table*100).round(2))
~~~

**Cảnh báo:** `pivot` có `NaN` khi một tuổi chưa có dòng. Điều đó **chưa đủ phân biệt** “tháng tương lai chưa tới” với “tháng đã tới nhưng dữ liệu bị thiếu” trong dữ liệu thật. Cần **calendar-aware maturity flags và finance completeness flags** từ upstream để phân loại; ở bộ học tập ta **biết** missing age3/age4 do snapshot nên `NaN` là pending, không phải missingness ngẫu nhiên.

## 28. Python: vẽ recovery curves với đường ngưỡng 100%

Chỉ vẽ các kỳ có dữ liệu thật, không kéo đường June sang tương lai.

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 5))
for cohort, g in data.groupby("cohort_month", sort=True):
    ax.plot(
        g["age_month"]+1,
        g["recovery_ratio"]*100,
        marker="o",
        linewidth=2,
        label=cohort,
    )

ax.axhline(100, linestyle="--", linewidth=1.5,
           label="Ngưỡng hoàn vốn 100%")
ax.set_xlim(0.7, 5.3)
ax.set_xticks([1, 2, 3, 4, 5])
ax.set_xlabel(
    "Số kỳ tháng lịch từ tháng mua đầu tiên (kể cả tháng entry)"
)
ax.set_ylabel(
    "Cumulative contribution / allocated acquisition cost (%)"
)
ax.set_title(
    "CAC recovery theo cohort — chỉ các tháng đã quan sát"
)
ax.grid(axis="y", alpha=0.2)
ax.legend()
fig.tight_layout()
plt.show()
~~~

### 28.1. Cách giải thích cho người xem dashboard

April **chạm ngưỡng khi quan sát đủ năm kỳ**, May **bốn kỳ**, June **chưa chạm sau ba kỳ**. Khoảng trắng của June ở kỳ 4 và 5 là **chưa đến/hết độ trưởng thành** tại snapshot, không là zero contribution.

Nếu dùng đường dốc tuyến tính trong biểu đồ, nó nối **các điểm tổng hợp cuối tháng**; không chứng minh cumulative contribution đã tăng đều từng ngày trong tháng. Để biết crossing date chính xác, cần sổ dòng tiền/kế toán theo ngày và quy tắc attribution đúng.

## 29. Python: đối soát phân bổ chi phí theo kênh

Ví dụ phần 13 có phân bổ **N** và **cost** theo kênh. Đoạn dưới kiểm tra rằng không có một cohort nào bị cấp chi phí hai lần hoặc bỏ sót khách trong bảng phân hoạch minh họa. **Không tự tính channel payback** khi chưa có channel-specific margin ledger.

~~~python
CHANNEL_COSTS = pd.DataFrame([
    ["2026-04", "PS", 55, 18_000_000],
    ["2026-04", "SO", 25, 8_000_000],
    ["2026-04", "PA", 20, 4_000_000],
    ["2026-05", "PS", 60, 22_000_000],
    ["2026-05", "SO", 40, 14_000_000],
    ["2026-05", "PA", 20, 6_000_000],
    ["2026-06", "PS", 40, 10_000_000],
    ["2026-06", "SO", 20, 6_000_000],
    ["2026-06", "PA", 20, 4_000_000],
], columns=[
    "cohort_month", "channel", "new_customers",
    "acquisition_cost_vnd",
])

assert not CHANNEL_COSTS.duplicated(
    ["cohort_month", "channel"]
).any()
assert CHANNEL_COSTS["new_customers"].gt(0).all()

reconciled = (
    CHANNEL_COSTS.groupby("cohort_month", as_index=False)
    [["new_customers", "acquisition_cost_vnd"]].sum()
    .merge(
        COHORTS, on="cohort_month",
        how="inner", validate="one_to_one",
        suffixes=("_by_channel", "_cohort")
    )
)
assert len(reconciled) == 3
assert (
    reconciled["new_customers_by_channel"] ==
    reconciled["new_customers_cohort"]
).all()
assert (
    reconciled["acquisition_cost_vnd_by_channel"] ==
    reconciled["acquisition_cost_vnd_cohort"]
).all()

CHANNEL_COSTS["cac_vnd"] = (
    CHANNEL_COSTS["acquisition_cost_vnd"]
    / CHANNEL_COSTS["new_customers"]
)
print("Channel CAC only (channel payback NOT available):")
print(CHANNEL_COSTS.round(2).to_string(index=False))
~~~

### 29.1. Một kiểm tra tổng chưa đủ

Tổng khách cộng khớp **chưa chứng minh mỗi khách chỉ thuộc một kênh**. Có thể một người bị gắn PS và SO, người khác bị bỏ sót, khiến tổng số vẫn 100. Cần kiểm tra ở **customer_id** nếu mô hình attribution yêu cầu **mỗi người một kênh**, hoặc **sum(weights)=1** theo khách khi dùng fractional attribution, và bảo vệ quyền riêng tư khi xử lý định danh.

## 30. Base R: tái lập payback của ba cohort

Đoạn R sau **tự chứa**, dùng số nguyên/numeric VND và tạo đúng 12 dòng cohort-month. Nó không cần package ngoài base R và không đọc dữ liệu thực.

~~~r
cohorts <- data.frame(
  cohort_month = c("2026-04", "2026-05", "2026-06"),
  new_customers = c(100L, 120L, 80L),
  acquisition_cost_vnd = c(
    30000000, 42000000, 20000000
  ),
  stringsAsFactors = FALSE
)

margin_by_age <- list(
  "2026-04" = c(6000000, 7000000, 8000000,
                7000000, 6000000),
  "2026-05" = c(10800000, 13200000,
                11400000, 9600000),
  "2026-06" = c(3600000, 4800000, 5600000)
)

monthly <- do.call(rbind, lapply(names(margin_by_age), function(c) {
  margins <- margin_by_age[[c]]
  data.frame(
    cohort_month = c,
    age_month = seq_along(margins)-1L,
    contribution_vnd = margins,
    stringsAsFactors = FALSE
  )
}))
rownames(monthly) <- NULL

stopifnot(
  nrow(cohorts) == 3L,
  nrow(monthly) == 12L,
  !anyDuplicated(cohorts$cohort_month),
  sum(cohorts$new_customers) == 300L,
  sum(cohorts$acquisition_cost_vnd) == 92000000,
  sum(monthly$contribution_vnd) == 93000000
)

pos <- match(monthly$cohort_month, cohorts$cohort_month)
stopifnot(!anyNA(pos))
monthly$new_customers <- cohorts$new_customers[pos]
monthly$acquisition_cost_vnd <- cohorts$acquisition_cost_vnd[pos]
monthly$cac_vnd <- (
  monthly$acquisition_cost_vnd/monthly$new_customers
)
monthly$cumulative_contribution_vnd <- ave(
  monthly$contribution_vnd,
  monthly$cohort_month,
  FUN = cumsum
)
monthly$recovery_ratio <- (
  monthly$cumulative_contribution_vnd /
  monthly$acquisition_cost_vnd
)
monthly$cm_per_acquired_customer_vnd <- (
  monthly$contribution_vnd/monthly$new_customers
)

get_payback <- function(g) {
  g <- g[order(g$age_month), , drop = FALSE]
  cost <- g$acquisition_cost_vnd[1]
  hits <- which(g$cumulative_contribution_vnd >= cost)
  if (length(hits) == 0L) {
    return(data.frame(
      cohort_month = g$cohort_month[1],
      status = "NOT_YET_OBSERVED",
      observed_months = nrow(g),
      discrete_months = NA_integer_,
      interpolated_months = NA_real_,
      latest_recovery = tail(g$recovery_ratio, 1)
    ))
  }
  j <- hits[1]
  age <- g$age_month[j]
  prev <- if (j == 1L) 0 else {
    g$cumulative_contribution_vnd[j-1L]
  }
  cm <- g$contribution_vnd[j]
  interpolation <- if (cm > 0) {
    age + (cost-prev)/cm
  } else {
    NA_real_
  }
  data.frame(
    cohort_month = g$cohort_month[1],
    status = "OBSERVED_PAID_BACK",
    observed_months = nrow(g),
    discrete_months = age + 1L,
    interpolated_months = interpolation,
    latest_recovery = tail(g$recovery_ratio, 1)
  )
}

payback <- do.call(
  rbind,
  lapply(split(monthly, monthly$cohort_month), get_payback)
)
rownames(payback) <- NULL
payback <- payback[order(payback$cohort_month), ]

stopifnot(
  payback$discrete_months[
    payback$cohort_month == "2026-04"
  ] == 5,
  payback$discrete_months[
    payback$cohort_month == "2026-05"
  ] == 4,
  is.na(payback$discrete_months[
    payback$cohort_month == "2026-06"
  ]),
  isTRUE(all.equal(
    payback$interpolated_months[
      payback$cohort_month == "2026-04"
    ], 4+2/6
  )),
  isTRUE(all.equal(
    payback$interpolated_months[
      payback$cohort_month == "2026-05"
    ], 3+6.6/9.6
  ))
)

age2 <- subset(monthly, age_month == 2L)
pooled_age2 <- (
  sum(age2$cumulative_contribution_vnd) /
  sum(age2$acquisition_cost_vnd)
)
stopifnot(
  nrow(age2) == 3L,
  isTRUE(all.equal(pooled_age2, 70400000/92000000))
)

print(monthly)
print(payback)
cat("Pooled recovery at age2:", pooled_age2, "\n")
~~~

### 30.1. Điểm cần hiểu trước khi dùng trên dữ liệu thật

`ave(..., FUN=cumsum)` cộng dồn **theo đúng cohort**, với điều kiện mỗi nhóm đã được **sắp theo `age_month`**. Ở đây ta tạo các dòng theo tuổi tăng dần. Trong pipeline thật, hãy **sắp thứ tự rõ ràng**, kiểm tra không thiếu kỳ đã trưởng thành và **có một dòng/cohort/age** trước cumsum; nếu không, cumulative có thể cộng sai hoặc nhảy qua tháng thiếu.

### 30.2. R và Python dùng cùng định nghĩa mới so được

Nếu kết quả hai ngôn ngữ khác nhau, kiểm tra:

1. Có đúng **300 khách mới** và chi phí 92 triệu không?
2. Monthly contribution có đúng **12 dòng tổng hợp**, tổng 93 triệu không?
3. Có **age 0** tính từ tháng đầu không?
4. Có giữ **June age 3/4 là NA/pending** không?
5. Có dùng contribution **trước trừ acquisition cost** không?
6. Có lấy **first crossing** và cộng 1 khi đổi age 0-based thành số kỳ tháng không?
7. Có nội suy với giả định contribution đều trong tháng hay đang tính ngày thực?

Đừng dùng khác biệt làm tròn vài đồng để kết luận mô hình khác nhau về kinh tế; nhưng khác mẫu số hoặc cửa sổ là **khác metric**.

## 31. SQL: tạo cohort khách mới và dòng contribution đúng người

Mẫu dưới đây dùng **PostgreSQL với schema giả định**, không khẳng định các bảng này có thật:

- `customers(customer_id, allowed_for_analysis)`: quyền phân tích hợp lệ, một dòng/khách.
- `paid_transactions(customer_id, paid_at, is_qualified)`: giao dịch trả phí đầu tiên và các giao dịch lặp, có thể nhiều dòng/khách.
- `acquisition_cost_allocations(cohort_month, channel, allocated_cost_vnd, is_approved)`: **chi phí đã phân bổ tới tháng cohort** theo policy; có thể nhiều dòng theo kênh, nên phải tổng hợp **trước khi JOIN**.
- `contribution_ledger(customer_id, recognized_at, contribution_vnd, is_final, allowed_for_analysis)`: dòng biên đóng góp **ròng sau chi phí biến đổi nhưng chưa trừ CAC**; bao gồm adjustment âm theo chính sách kế toán.
- `cohort_finance_close(cohort_month, calendar_month, is_complete)`: **một dòng/cohort/tháng** xác nhận độ hoàn chỉnh của ledger/late adjustments, không tự suy completeness từ việc có dòng doanh thu.

Ví dụ xây **2026-04 tới 2026-06 cohorts**, theo dõi tới **tháng đóng sổ cuối là Aug 2026**:

~~~sql
-- PostgreSQL. Ngày tháng được quy về UTC.
-- Không lọc first_paid theo lookback trước khi tính MIN:
-- cần xác định 'first ever qualified paid' theo lịch sử đủ dài.
WITH params AS (
  SELECT
    DATE '2026-08-01' AS last_closed_month,
    TIMESTAMPTZ '2026-09-01 00:00:00+00' AS ledger_cutoff
),
first_paid AS (
  SELECT
    p.customer_id,
    MIN(p.paid_at) AS first_qualified_paid_at
  FROM paid_transactions AS p
  WHERE p.is_qualified = TRUE
  GROUP BY p.customer_id
),
cohort_members AS (
  SELECT
    f.customer_id,
    DATE_TRUNC(
      'month', f.first_qualified_paid_at AT TIME ZONE 'UTC'
    )::date AS cohort_month
  FROM first_paid AS f
  JOIN customers AS u
    ON u.customer_id = f.customer_id
  WHERE u.allowed_for_analysis = TRUE
    AND f.first_qualified_paid_at >=
        TIMESTAMPTZ '2026-04-01 00:00:00+00'
    AND f.first_qualified_paid_at <
        TIMESTAMPTZ '2026-07-01 00:00:00+00'
),
cohort_sizes AS (
  SELECT
    cohort_month,
    COUNT(DISTINCT customer_id)::numeric AS new_customers
  FROM cohort_members
  GROUP BY cohort_month
),
allocated_costs AS (
  SELECT
    cohort_month,
    SUM(allocated_cost_vnd)::numeric AS acquisition_cost_vnd
  FROM acquisition_cost_allocations
  WHERE is_approved = TRUE
    AND cohort_month >= DATE '2026-04-01'
    AND cohort_month < DATE '2026-07-01'
  GROUP BY cohort_month
),
monthly_cm AS (
  SELECT
    m.cohort_month,
    DATE_TRUNC(
      'month', l.recognized_at AT TIME ZONE 'UTC'
    )::date AS calendar_month,
    SUM(l.contribution_vnd)::numeric AS contribution_vnd
  FROM cohort_members AS m
  JOIN contribution_ledger AS l
    ON l.customer_id = m.customer_id
  CROSS JOIN params AS p
  WHERE l.is_final = TRUE
    AND l.allowed_for_analysis = TRUE
    AND l.recognized_at >=
        (m.cohort_month::timestamp AT TIME ZONE 'UTC')
    AND l.recognized_at < p.ledger_cutoff
  GROUP BY
    m.cohort_month,
    DATE_TRUNC(
      'month', l.recognized_at AT TIME ZONE 'UTC'
    )::date
),
age_grid AS (
  SELECT
    c.cohort_month,
    c.new_customers,
    a.acquisition_cost_vnd,
    series.calendar_month_ts::date AS calendar_month,
    (
      (EXTRACT(YEAR FROM series.calendar_month_ts)
       - EXTRACT(YEAR FROM c.cohort_month))*12
      + EXTRACT(MONTH FROM series.calendar_month_ts)
      - EXTRACT(MONTH FROM c.cohort_month)
    )::integer AS age_month
  FROM cohort_sizes AS c
  LEFT JOIN allocated_costs AS a
    ON a.cohort_month = c.cohort_month
  CROSS JOIN params AS p
  JOIN LATERAL GENERATE_SERIES(
    c.cohort_month::timestamp,
    p.last_closed_month::timestamp,
    INTERVAL '1 month'
  ) AS series(calendar_month_ts) ON TRUE
),
monthly_verified AS (
  SELECT
    g.*,
    CASE
      WHEN COALESCE(q.is_complete, FALSE)
      THEN COALESCE(cm.contribution_vnd, 0::numeric)
      ELSE NULL
    END AS monthly_contribution_vnd,
    CASE
      WHEN COALESCE(q.is_complete, FALSE)
      THEN 'COMPLETE'
      ELSE 'UNKNOWN_FINANCE_COVERAGE'
    END AS finance_status
  FROM age_grid AS g
  LEFT JOIN monthly_cm AS cm
    ON cm.cohort_month = g.cohort_month
   AND cm.calendar_month = g.calendar_month
  LEFT JOIN cohort_finance_close AS q
    ON q.cohort_month = g.cohort_month
   AND q.calendar_month = g.calendar_month
),
rolling AS (
  SELECT
    v.*,
    SUM(v.monthly_contribution_vnd) OVER (
      PARTITION BY v.cohort_month
      ORDER BY v.age_month
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS preliminary_cum_contribution,
    COUNT(*) FILTER (
      WHERE v.monthly_contribution_vnd IS NULL
    ) OVER (
      PARTITION BY v.cohort_month
      ORDER BY v.age_month
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS unknown_months_to_date
  FROM monthly_verified AS v
)
SELECT
  cohort_month,
  calendar_month,
  age_month,
  new_customers,
  acquisition_cost_vnd,
  acquisition_cost_vnd
    / NULLIF(new_customers, 0) AS cac_vnd,
  finance_status,
  monthly_contribution_vnd,
  CASE
    WHEN unknown_months_to_date = 0
    THEN preliminary_cum_contribution
    ELSE NULL
  END AS cumulative_contribution_vnd,
  CASE
    WHEN unknown_months_to_date = 0
      AND acquisition_cost_vnd > 0
    THEN preliminary_cum_contribution
      / acquisition_cost_vnd
    ELSE NULL
  END AS recovery_ratio
FROM rolling
ORDER BY cohort_month, age_month;
~~~

### 31.1. Tại sao không JOIN chi phí raw với ledger raw?

Nếu cohort May có **120 khách**, một kênh có **nhiều dòng spend** và mỗi khách có **nhiều ledger entries**, JOIN trực tiếp hai bảng raw theo cohort/month có thể tạo **many-to-many fanout**, nhân chi phí hoặc contribution. Mẫu SQL dùng:

- `cohort_sizes` → **một dòng/cohort**.
- `allocated_costs` → **một dòng/cohort**, đã SUM approved costs.
- `monthly_cm` → **một dòng/cohort/calendar_month**.
- `age_grid` → **một dòng/cohort/age**, chỉ với các tháng đã chốt.

Như vậy chi phí không bị SUM lại theo mỗi đơn. **Dù SQL chạy đúng, vẫn cần đối soát** cost allocation với báo cáo Finance theo scope, không chỉ tin row count.

### 31.2. Vì sao không bỏ qua kỳ thiếu financial data?

Nếu `monthly_cm` không có dòng cho June age 1, đó có thể là **thực sự không có margin** hoặc **ledger chưa hoàn chỉnh**. Chỉ `COALESCE(...,0)` khi `cohort_finance_close.is_complete=TRUE`. Nếu có một tháng UNKNOWN, query đặt **cumulative_contribution và recovery_ratio = NULL từ tháng đó trở đi**, thay vì cộng vượt qua chỗ thiếu và tạo payback giả.

### 31.3. Query chưa tự xác nhận mọi quy tắc kinh tế

1. `first_paid` cần lịch sử giao dịch đủ dài, **không chỉ ba tháng gần nhất**; nếu lịch sử cũ bị thiếu, khách cũ bị đếm thành khách mới.
2. `paid_at` là thời điểm giao dịch đủ điều kiện; chỉnh sửa hoàn/hủy sau đó cần policy xác định **first qualified** ở snapshot.
3. `customers` và `cohort_finance_close` phải **unique theo khóa**; một dòng trùng có thể làm fanout.
4. `contribution_ledger` cần idempotent ledger IDs, dấu âm cho hoàn trả, chuẩn tiền và revenue share. Đừng trừ CAC ở đây nếu `acquisition_cost_vnd` vẫn được so ở ngưỡng.
5. `acquisition_cost_allocations` phải gắn đúng cohort với kênh/campaign, đảm bảo không thiếu spend, không phân bổ một đồng hai lần.
6. `last_closed_month` và `ledger_cutoff` là hai mốc khác: báo cáo chỉ được xác nhận khi **tất cả kỳ tài chính liên quan đã closed**.
7. Cột `finance_status` chỉ dựa vào dữ liệu close được giả định; không thay kiểm toán sổ tài chính.
8. Nếu attribution hoặc giá thay đổi, tạo **metric/version mới** hoặc restate có giải thích, không vẽ nối hai định nghĩa như một chuỗi thống nhất.

### 31.4. Cách tìm crossing ngay trong SQL

Sau khi có bảng kết quả `recovery_ratio` theo `cohort_month` và `age_month`, logic khái quát:

~~~sql
-- Giả sử cohort_recovery_view là output đã được kiểm tra
-- từ truy vấn trên, mỗi dòng một cohort và một age tháng.
SELECT
  cohort_month,
  MIN(age_month) FILTER (
    WHERE recovery_ratio >= 1
  ) AS first_payback_age,
  MIN(age_month) FILTER (
    WHERE recovery_ratio >= 1
  ) + 1 AS first_payback_calendar_month_count
FROM cohort_recovery_view
GROUP BY cohort_month
ORDER BY cohort_month;
~~~

Trong SQL thật, phải **giữ `NULL`** cho cohort chưa crossing và phân biệt trạng thái **UNKNOWN_FINANCE_COVERAGE** với **NOT_YET_OBSERVED**. Không đặt `COALESCE(MIN(...),0)`, vì 0 là **tháng tuổi hợp lệ** và sẽ biến thiếu dữ liệu thành một kết luận sai.

## 32. Kiểm toán số học và định nghĩa trước khi công bố

Một bảng cohort có thể trông hợp lý nhưng sai do cộng trùng chi phí, đếm khách lặp lại hoặc dùng GMV thay contribution. Với dữ liệu học tập, bảng QA tối thiểu:

| Kiểm tra | Kết quả kỳ vọng | Nếu sai, điều tra |
| --- | --- | --- |
| **Cohort months** | Apr, May, Jun 2026 | First paid date/timezone |
| **N khách mới** | `100+120+80=300` | Duplicate customer, khách cũ quay lại |
| **Cost phân bổ** | `30+42+20=92` triệu | Cost scope, trùng spend, attribution lag |
| **CAC Apr/May/Jun** | `300k/350k/250k` | Đổi denominator, cost không cùng cohort |
| **Số dòng monthly ledger sau tổng hợp** | `5+4+3=12` | Thiếu tháng đã đóng sổ hoặc thêm tháng tương lai |
| **CM Apr** | `6+7+8+7+6=34` triệu | Net revenue/cost signs |
| **CM May** | `10,8+13,2+11,4+9,6=45` triệu | Refund, double count |
| **CM Jun** | `3,6+4,8+5,6=14` triệu | Completeness Aug, no September |
| **Tổng CM đã quan sát** | **93 triệu** | Không trộn tuổi khi diễn giải |
| **Tỷ lệ latest Apr/May/Jun** | 113,33% / 107,14% / 70,00% | Cumulative vs monthly bị lẫn |
| **Đồng tuổi age 2** | 70,00% / 84,29% / 70,00% | Lấy age chứ không calendar month |
| **Payback discrete** | Apr 5 kỳ, May 4 kỳ, Jun **NULL** | Off-by-one age0, missing=zero |
| **Payback nội suy** | Apr ≈4,33; May =3,6875 | Không đồng nhất công thức thời gian |
| **Channel N & cost reconciliation** | Mọi kênh cộng đúng từng cohort | Attribution sum-to-one, trùng ID |
| **Finance coverage** | 12/12 kỳ quan sát chính đầy đủ | Unknown ledger, backfill, refunds |

### 32.1. Giám sát biến động khi dữ liệu được cập nhật

Nếu báo cáo chạy ngày 03/09 cho kỳ hết 31/08, tháng 10 phát hiện **refund hồi tố**, cần phân biệt:

1. **Báo cáo lịch sử theo snapshot cũ**: cho biết điều đã biết lúc 03/09.
2. **Báo cáo restated**: cập nhật số với điều chỉnh mới, ghi lý do và version.

Không lặng lẽ sửa biểu đồ payback cũ mà người ra quyết định không biết số thay đổi do **sổ tài chính được cập nhật**, thay vì do khách hàng “tự đổi hành vi trong quá khứ”.

### 32.2. Kiểm tra dấu của chi phí và điều chỉnh

Trong ledger có thể tồn tại:

- Phí nền tảng là số dương.
- Refund/chargeback là số âm.
- Chi phí thanh toán/hoàn tất đơn là số âm trong contribution hoặc cột chi phí dương được trừ theo công thức.
- Acquisition spend là một khoản cost **dương** `A_c` được so với cumulative CM.

Nếu cả refund và variable expense được ghi **số âm**, đừng thực hiện phép `CM=net_revenue−cost` lần nữa trên một ledger đã tính contribution, vì có thể **cộng ngược chi phí** hoặc trừ hai lần. Chọn rõ raw revenue/cost columns hay một **precomputed net contribution**.

## 33. Trình bày kết quả cho người quản lý

Một dashboard tốt không chỉ có một số “CAC payback = 4,2 months”, mà giúp người đọc trả lời:

**Cohort nào?** Người có first qualified paid transaction tháng 4/5/6, số khách 100/120/80.

**Đã chi bao nhiêu?** Chi phí thu hút đã phân bổ là 30/42/20 triệu, với mô tả cost scope.

**Đã bù đến đâu?** April 113,33%, May 107,14%, June 70% ở **tuổi quan sát mới nhất**, với cách ghi tuổi rõ ràng.

**Bao lâu?** April crossing **kỳ tháng 5**, May **kỳ tháng 4**, June **chưa quan sát được crossing**.

**Có so sánh công bằng?** Cùng age 2: Apr 70%, May 84,29%, June 70%.

**Mức chắc chắn?** Dữ liệu giả định cho QA số học, chưa xác minh độ ổn định theo thời gian, attribution, Finance completeness và kết quả incremental.

### 33.1. Mẫu diễn giải đầy đủ

> “Trong ba cohort khách có giao dịch trả phí hợp lệ đầu tiên vào tháng 4–6/2026, chi phí thu hút phân bổ là **92 triệu VND** trên **300 khách mới**. Cohort April có CAC **300k** và đã bù đủ chi phí vào **kỳ tháng thứ năm**, còn cohort May có CAC **350k** nhưng đạt ngưỡng từ **kỳ tháng thứ tư** nhờ dòng contribution bình quân cao hơn trong các kỳ đầu. June có CAC **250k** và mới thu hồi **70%** sau **ba kỳ tháng hoàn chỉnh**, chưa đủ quan sát để ghi thời gian payback. Tại cùng tuổi ba kỳ, May thu hồi **84,29%**, còn April và June đều **70%**, là phép so mô tả ít bị lệch do số tháng theo dõi hơn cách so latest. Các kết quả giả định phụ thuộc vào phạm vi chi phí, chính sách biên đóng góp và attribution; cần kiểm toán ledger và xác nhận trên nhiều cohort trước khi thay đổi ngân sách kênh.”

### 33.2. Đề xuất tiếp theo có căn cứ

Không nên hành động “dồn hết ngân sách về June vì CAC thấp nhất” hoặc “dừng June vì chưa payback”:

- **June có ít kỳ quan sát hơn** và chưa có channel-specific margin.
- CAC lịch sử **không** đo khách tăng thêm nếu thay đổi ngân sách ở biên.
- Lợi nhuận biên trong một thị trường/đợt chiến dịch có thể thay đổi khi tăng spend.
- Các cohort có thể có **mùa vụ, nguồn cung, gói dịch vụ và mix** khác nhau.

Hướng phù hợp là chuẩn hóa **cost allocation + contribution ledger**, xây bảng cùng tuổi cohort và nghiên cứu ổn định theo kênh/đợt; nếu cần xác nhận một thay đổi chi tiêu marketing giúp tăng **incremental margin**, cân nhắc thiết kế thử nghiệm/đánh giá nhân quả có đủ horizon.

## 34. Những lỗi thường gặp khi đo CAC payback theo cohort

| Lỗi | Điều gây sai | Cách khắc phục |
| --- | --- | --- |
| Dùng **tháng tạo tài khoản** thay first qualified paid | Đo cohort khác với nhóm đã mua | Chốt mốc entry và tên metric |
| Một khách có 3 đơn được đếm 3 new customers | CAC bị hạ thấp | Distinct `customer_id`, first-ever event |
| Chỉ dùng lịch sử 3 tháng để tìm “first-ever” | Khách mua cũ bị gọi mới | Lịch sử đủ dài và identity QA |
| Gắn khách quay lại sang cohort tháng hiện tại | Denominator thay đổi theo tháng | Cohort cố định theo first event |
| Chi quảng cáo tháng c / khách mua tháng c không xét lag | Chi phí/khách sai thời điểm | Attribution + cost reconciliation |
| Cost paid nhưng denominator paid+organic mà không ghi | CAC thấp giả hoặc blended vô ý | Nêu paid vs blended vs fully loaded |
| Cùng một khách được gắn hai kênh theo last-touch | Channel totals có thể trùng | Kiểm tra sum-to-one theo policy |
| Có channel CAC rồi suy ngay channel payback | Thiếu contribution theo khách của kênh | Build channel-specific margin ledger |
| Lấy GMV làm contribution | Phóng đại khả năng thu hồi CAC | Net platform revenue − variable costs |
| Trừ voucher/refund hai lần | CM thấp giả | Dùng accounting policy nhất quán |
| Trừ CAC ở margin rồi tiếp tục so margin với CAC | Double-count acquisition cost | CM **trước CAC** so với `A_c` một lần |
| Chỉ chia contribution cho khách còn active | Survivorship bias, payback nhanh giả | Chia cho số **khách mới ban đầu** |
| Cộng tháng trước mà thiếu tuổi giữa | Cumulative sai | Densify chỉ các kỳ đã đóng sổ, QA completeness |
| Dùng `COALESCE(NULL,0)` cho tháng chưa tới | Chưa quan sát bị coi không tạo tiền | PENDING/UNKNOWN riêng |
| June chưa payback thì ghi `\infty` hoặc 0 | Censoring sai | `NOT_YET_OBSERVED` và số kỳ |
| So Apr latest 5 tháng với Jun latest 3 tháng | Khác horizon | So recovery **cùng tuổi** |
| Tính blended CAC bằng trung bình ba CAC tháng | Không cân theo N | Tổng cost / tổng acquired |
| Tính recovery chung từ latest mỗi cohort rồi gọi tuổi cố định | Trộn các horizon | Reconcile tổng riêng, common-age view riêng |
| Nhầm `age=4` với “4 tháng” | Age0 là tháng đầu | Payback discrete = age + 1 |
| Nội suy và gọi là ngày thu tiền mặt thực | Giả định đều trong tháng không được kiểm tra | Ghi estimate và dùng cash ledger nếu cần |
| Không xét negative CM/refund sau crossing | Payback có thể bị đảo trạng thái | First vs sustained within horizon |
| Gọi accrual contribution là cash flow | Khác thời điểm nhận/chi tiền | Cash payback riêng |
| Gọi ROAS, LTV/CAC và payback là một | Khác tử/mẫu, thời gian, profit scope | Viết metric contract |
| Chỉ dùng paid-first customers để so causal effect A/B | Điều kiện post-treatment | ITT trên eligible assigned, unit phù hợp |
| Đổi cost scope nhưng giữ tên KPI cũ | “Cải thiện” do accounting | Version metric, ghi restatement |
| Không phân biệt observed vs forecast | Thuyết phục sai về độ chắc chắn | Cột trạng thái, forecast scenarios và uncertainty |
| Không đủ quyền ghép customer IDs | Vi phạm privacy/governance | Data minimization và quyền xử lý hợp lệ |

## 35. Bài tập thực hành

Tất cả bài tập dùng **ba cohort Apr/May/Jun 2026** trong mục 7–9, trừ khi ghi rõ **tình huống phụ độc lập**. Không cộng số liệu tình huống phụ vào bảng gốc. Đọc đề và tính trước khi mở đáp án ở cuối mục.

### Bài 1 — Cohort theo tháng đầu tiên

Khách X đăng ký 25/03, có giao dịch trả phí hợp lệ đầu vào **20/04** và mua lại 12/08. Khách Y đăng ký 20/04 và trả phí đầu vào **03/05**. X và Y thuộc cohort nào nếu mốc entry là `first_qualified_paid_at`? Việc mua lại của X có làm đổi cohort không?

### Bài 2 — Tính CAC riêng

Tính CAC (VND/khách) từ `N` và `A` của Apr, May, Jun. So cohort nào có CAC thấp nhất, và giải thích vì sao điều đó **chưa đủ** xếp hạng channel payback.

### Bài 3 — Blended CAC đúng mẫu số

Tính blended CAC của cả ba cohort. So với trung bình số học của ba CAC và giải thích khác biệt.

### Bài 4 — GMV khác contribution

Trong **ví dụ đơn riêng** ở mục 6, GMV 1.000.000 VND, phí nền tảng thuần 120.000, phí thanh toán 10.000 và chi phí hỗ trợ biến đổi 35.000. Contribution của nền tảng là bao nhiêu? Vì sao dùng GMV để hoàn vốn là sai?

### Bài 5 — Dòng contribution trên khách đầu cohort

Ở age 1 của cohort May, tổng contribution **13,2 triệu** và có **120 khách mới ban đầu**. Tính contribution/khách. Nếu chỉ 80 khách hoạt động trong kỳ, tại sao không chia cho 80 khi tính CAC payback?

### Bài 6 — Cumulative April

Từ các tháng `[6,7,8,7,6]` triệu, lập cumulative contribution Apr age0–age4. Khi nào lần đầu ≥cost 30 triệu?

### Bài 7 — Cumulative May

Từ `[10,8;13,2;11,4;9,6]` triệu, tính cumulative May age0–age3, và số dư trên acquisition cost ở cuối age3.

### Bài 8 — June: chưa đủ quan sát

Từ `[3,6;4,8;5,6]` triệu, tính cumulative June age2 và recovery ratio trên cost 20 triệu. Có được gọi June “không bao giờ hoàn vốn” không?

### Bài 9 — Payback rời rạc April

Giả sử age0 là tháng lịch đầu tiên, April vượt ngưỡng tại age4. Báo số **kỳ tháng lịch** payback là bao nhiêu? Vì sao không ghi 4?

### Bài 10 — Nội suy April

Cost Apr 30 triệu, cumulative cuối age3 là 28 triệu, age4 contribution 6 triệu. Tính thời gian nội suy theo công thức `a^*+(A-C_{a^*-1})/CM_{a^*}` và giải thích giả định.

### Bài 11 — Nội suy May

Cost 42 triệu, cumulative cuối age2 là 35,4 triệu, age3 contribution 9,6 triệu. Tính payback discrete và interpolated months.

### Bài 12 — Cùng tuổi cohort

Tính recovery ratio tại age2 cho **cả Apr, May, Jun**. Tại sao nên so các tỷ lệ này hơn việc so recovery mới nhất của ba cohort?

### Bài 13 — Cộng gộp đúng horizon

Tính tổng contribution age0–age2 của ba cohort và tỷ lệ thu hồi trên tổng cost. Vì sao phép lấy trung bình `(70\%+84,29\%+70\%)/3` không bằng tỷ lệ gộp theo cost?

### Bài 14 — Tổng latest chưa đồng nhất tuổi

Cộng contribution đã quan sát tới tháng 8 của Apr, May, Jun và chia tổng chi phí. Vì sao nếu kết quả trên 100% thì vẫn **không** thể nói June đã hoàn vốn?

### Bài 15 — CAC theo kênh

Trong cohort Apr, Paid Search có 55 người và cost 18 triệu, Partner có 20 người và cost 4 triệu. Tính CAC hai kênh. Có đủ dữ liệu để so **thời gian payback theo kênh** không?

### Bài 16 — Attribution lag

Một khách thấy quảng cáo ngày 28/03 rồi trả phí lần đầu ngày 02/04. Nếu gắn cost theo `first_paid_month`, có nên tự coi chi quảng cáo phát sinh tháng 3 là **không liên quan** cohort Apr không? Nêu một giải pháp đo hợp lý.

### Bài 17 — CAC April +20%

Trong **kịch bản độc lập**, acquisition cost Apr tăng lên 36 triệu, contribution tới age4 vẫn 34 triệu. Tính recovery mới nhất và payback status trong horizon quan sát.

### Bài 18 — CM May −10%

Trong **kịch bản độc lập**, mọi monthly CM May giảm 10%, cost vẫn 42 triệu. Tính cumulative mới nhất, recovery ratio và trạng thái hoàn vốn cuối age3.

### Bài 19 — Cost May −20%

Trong **kịch bản độc lập**, cost May thành 33,6 triệu, contribution giữ nguyên. May sẽ lần đầu vượt CAC ở tuổi nào và tương ứng bao nhiêu kỳ tháng?

### Bài 20 — June forecast

Sau age2, June còn thiếu bao nhiêu triệu để hòa vốn? Nếu các kỳ tiếp theo tạo **3 triệu contribution/kỳ**, ở tuổi nào June sẽ chạm ngưỡng? Có được ghi kết quả ấy là observed không?

### Bài 21 — Khoản hoàn tiền sau crossing

Trong **tình huống riêng** cost=10 triệu, monthly CM `[5,6,-4,4]`. Viết cumulative từng kỳ. Kỳ first-crossing là kỳ nào? Có thể nói đã “hoàn vốn vĩnh viễn” ngay kỳ 2 không?

### Bài 22 — Cohort chưa trưởng thành

Một cohort July tại snapshot cuối Aug chỉ có age0 và age1, chưa bù CAC. Nên đặt `payback_calendar_months` bằng 0, 2, vô hạn hay NA? Cần báo thêm thông tin nào?

### Bài 23 — Cash vs accrual

Một khách có doanh thu nền tảng được **ghi nhận** trong tháng 6 nhưng tiền mặt thu vào tháng 8. Có thể dùng cùng một con số month June để báo cả economic payback và cash payback không? Vì sao?

### Bài 24 — Missing finance tháng giữa

Trong một dữ liệu khác, cohort Apr có ledger age0, age1, age3 nhưng **thiếu trạng thái completeness của age2**. Có được cumsum từ age1 nhảy sang age3 và gọi recovery ở age3 là đúng không? Cần xử lý gì?

### Bài 25 — Quyết định ngân sách và nhân quả

Paid Search June có CAC thấp hơn Paid Search April. Đội marketing muốn tăng mạnh ngân sách June vì nghĩ lợi nhuận chắc chắn cao hơn. Nêu ít nhất **bốn** thông tin/phân tích cần trước quyết định và một thiết kế để ước lượng **incremental value**.

### Bài 26 — Viết báo cáo quản lý

Viết **5–7 câu** nêu định nghĩa cohort, N và cost, payback Apr/May, status June, recovery ở common age2, hạn chế attribution/margin và bước kiểm tra tiếp theo.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** X thuộc **cohort 2026-04** vì giao dịch trả phí đủ điều kiện đầu tiên vào 20/04; Y thuộc **cohort 2026-05** vì giao dịch đầu vào 03/05. Lần mua lại của X tháng 8 tạo contribution ở **age 4 của cohort April**, không chuyển X sang cohort August. Tháng đăng ký không dùng làm entry theo metric này.

**Bài 2:** Apr `30.000.000/100=300.000` VND/khách. May `42.000.000/120=350.000`. Jun `20.000.000/80=250.000`. **June CAC thấp nhất**, nhưng payback còn phụ thuộc contribution sau acquisition, refund, attribution và thời gian trưởng thành; chưa kết luận channel nào tốt nhất.

**Bài 3:** Blended CAC `(30+42+20)\text{ triệu}/(100+120+80)=92.000.000/300\approx306.667` VND/khách. Trung bình không trọng số của ba CAC `(300+350+250)/3=300` nghìn VND/khách. Hai con số khác vì nhóm May có **120 khách** và CAC cao hơn; tổng hợp đúng theo người phải **weighted bằng quy mô cohort**.

**Bài 4:** `CM=120.000-10.000-35.000=\boxed{75.000\ \mathrm{VND}}`. GMV 1 triệu có thể thuộc phần lớn về đơn vị cung ứng, chưa trừ biến phí; dùng GMV sẽ phóng đại khoản tiền có thể bù CAC.

**Bài 5:** Contribution/khách acquired ở May age1 `13.200.000/120=\boxed{110.000}` VND. Nếu chia cho 80 người active sẽ là `165.000` VND/active customer, một **metric khác**. CAC ban đầu được tính cho **cả 120 khách**, nên payback phải dùng contribution trên toàn cohort ban đầu (kể cả người không hoạt động tháng đó).

**Bài 6:** April cumulative age0..4 là **`[6,13,21,28,34]` triệu VND**. Chi phí 30 triệu nên **age4** là age đầu ≥30, tức **kỳ tháng thứ năm**.

**Bài 7:** May cumulative lần lượt **`10,8;24;35,4;45` triệu VND**. Cuối age3 vượt chi phí 42 triệu **3 triệu**.

**Bài 8:** June cumulative age0..2 là **`3,6;8,4;14` triệu**; recovery `14/20=70\%`. June **chưa hoàn vốn trong ba kỳ tháng đã quan sát**, không thể kết luận không bao giờ hoàn vốn.

**Bài 9:** `age4+1=\boxed{5\text{ kỳ tháng lịch}}`. Age0 đã là tháng thứ nhất nên không ghi “4 tháng”. Nếu cần thời gian thực theo ngày kể từ từng giao dịch đầu, phải thay thiết kế cohort-time chứ không tự biến age=4 thành đúng bốn tháng tròn.

**Bài 10:** `P_{\mathrm{Apr}}^{interp}=4+(30-28)/6=4+\frac13\approx\boxed{4,33}` tháng lịch quy đổi. Dựa trên **giả định contribution age4 phân bố đều trong tháng**; đây không phải ngày vượt CAC thật.

**Bài 11:** May first crossing **age3**, nên payback rời rạc **4 kỳ tháng**. Nội suy `3+(42-35,4)/9,6=3+6,6/9,6=\boxed{3,6875}` tháng lịch quy đổi.

**Bài 12:** Apr `21/30=70\%`; May `35,4/42≈84,29\%`; June `14/20=70\%` ở **age2**. So cùng tuổi giữ horizon bằng nhau; so latest sẽ trộn Apr 5 kỳ, May 4 kỳ, June 3 kỳ và có thể xếp June thấp chỉ vì mới được quan sát ít tháng.

**Bài 13:** Tổng cumulative tới age2 `21+35,4+14=\boxed{70,4}` triệu VND. Tổng acquisition cost 92 triệu, recovery chung **`70,4/92≈76,52\%`**. Trung bình không trọng số `(70+84,2857+70)/3≈74,76\%` vì không phản ánh cost shares khác nhau.

**Bài 14:** Latest observed contribution tổng **`34+45+14=93` triệu**, cost tổng **92 triệu**; recovery latest gộp **`93/92≈101,09\%`**. Chỉ có April và May đã vượt CAC từng cohort; June vẫn **14/20=70%**, chưa hoàn vốn. Tổng latest còn **trộn ba horizon khác nhau**, nên không cho biết payback chung ở một age.

**Bài 15:** Apr PS CAC `18.000.000/55≈327.273` VND, Apr PA CAC `4.000.000/20=200.000` VND. **Chưa thể tính channel payback** vì bảng margin chỉ có tổng cả cohort, không gắn khoản đóng góp theo khách/kênh.

**Bài 16:** **Không.** Với quy tắc attribution lookback 30 ngày, chi quảng cáo 28/03 có thể được phân bổ cho khách first-paid 02/04; phải dùng customer-touchpoint/campaign policy rõ, reconcile spend và cost allocation theo cohort, ghi lag và phần spend không quy được. Lấy chi phí tháng lịch April trực tiếp có thể bỏ sót cost thực liên quan.

**Bài 17:** Apr sensitivity `34/36≈\boxed{94,44\%}`, **chưa chạm ngưỡng** trong năm kỳ tháng đã quan sát. Không ghi “payback ở tháng thứ năm” dưới cost scope 36 triệu; tháng vượt ngưỡng mới **chưa quan sát được**.

**Bài 18:** May sensitivity `45\times0,9=40,5` triệu; recovery `40,5/42≈\boxed{96,43\%}`. Với cost 42 triệu, chưa crossing trong bốn kỳ đã có. Đây là kết quả **giả định** nếu margin bị điều chỉnh, không thay thế số observed gốc.

**Bài 19:** Cost May còn `42\times0,8=\boxed{33,6}` triệu. Cuối age1 cumulative 24 triệu (`<33,6`); cuối age2 35,4 triệu (`≥33,6`). Payback rời rạc theo scope mới là **age2 = kỳ thứ ba**. Đây chỉ là kịch bản giảm cost.

**Bài 20:** June thiếu `20-14=\boxed{6}` triệu. Nếu giả định contribution **3 triệu/kỳ** sau age2, cuối age3 cumulative 17 triệu, cuối **age4** cumulative 20 triệu. Crossing **kỳ tháng thứ năm** là **forecast scenario**, chưa phải observed.

**Bài 21:** Cumulative theo bốn kỳ là **`[5,11,7,11]` triệu**. First crossing ở **kỳ 2**, nhưng refund −4 triệu khiến cumulative kỳ 3 xuống 7 triệu, dưới CAC 10. Không nói đã hoàn vốn vĩnh viễn từ kỳ 2; theo cửa sổ lịch sử, kỳ 4 mới lại vượt ngưỡng, và vẫn không biết về tương lai.

**Bài 22:** Chọn **`NA` với status `NOT_YET_OBSERVED`**, `observed_months=2` và recovery mới nhất, cùng snapshot/coverage. Không đặt 0 (payback ngay), 2 (chưa crossing) hoặc vô hạn (không biết tương lai). Nếu finance chưa đủ coverage, dùng **UNKNOWN_FINANCE_COVERAGE** thay vì NOT_YET_OBSERVED.

**Bài 23:** **Không.** Economic payback trên cơ sở recognized contribution có thể dùng dòng ghi nhận tháng 6; cash payback cần dòng **tiền thực thu tháng 8**, điều chỉnh cả cash outflows khi tính. Hai thời điểm khác và không thể đổi nhãn một metric thành metric kia.

**Bài 24:** **Không.** Thiếu completeness của age2 khiến cumulative age3 không có cơ sở biết đầy đủ; `SUM` bỏ qua `NULL` có thể tạo kết quả thấp giả hoặc lệch thời điểm payback. Cần kiểm tra finance close, bổ sung ledger hợp lệ hoặc giữ **UNKNOWN** cho cumulative từ tuổi thiếu trở đi, không âm thầm gán 0.

**Bài 25:** Cần ít nhất **(1)** contribution của khách PS theo cohort và cùng tuổi, **(2)** attribution/cost reconciliation và lag, **(3)** khác biệt seasonality/traffic mix, **(4)** completeness, refund và margin policy, **(5)** nguồn cung/saturation và marginal CAC nếu tăng spend, **(6)** độ bất định qua nhiều cohort. Để đo incremental value, có thể dùng **geo holdout/marketing incrementality experiment** hoặc thiết kế ngẫu nhiên tương thích spillover và ngân sách; đo **incremental contribution trừ incremental spend**, theo dõi guardrails/longer horizon. Không suy tác động tăng ngân sách từ CAC historical một mình.

**Bài 26:** Ví dụ: “Chúng tôi xác định cohort theo **tháng giao dịch trả phí đủ điều kiện đầu tiên** ở từng khách, với ba nhóm April, May, June gồm **100, 120, 80 khách mới** và tổng acquisition cost phân bổ **92 triệu VND**. April có CAC **300k**, tích lũy 34 triệu contribution và **hoàn vốn ở kỳ tháng thứ năm**. May có CAC **350k**, tích lũy 45 triệu và **hoàn vốn ở kỳ thứ tư**. June có CAC **250k** nhưng mới quan sát **ba kỳ** với recovery **70%**, vì vậy payback còn **chưa xác định**. Khi so ở cùng age2, May thu hồi **84,29%** còn April và June đều **70%**, tránh phần nào lệch do khác số tháng theo dõi. Các con số phụ thuộc vào cách gán khách mới, phân bổ cost và contribution sau refunds/variable costs; trước khi tối ưu ngân sách cần kiểm tra sổ tài chính, attribution và kết quả trên nhiều cohort/kênh có cùng độ trưởng thành.”

</details>

## 36. Checklist trước khi chốt báo cáo CAC payback

- [ ] **Câu hỏi kinh doanh** rõ: cần economic contribution payback hay cash payback?
- [ ] **Customer unit** và identity matching được chốt, một người không bị đếm nhiều lần do nhiều đơn/thiết bị.
- [ ] **First qualified paid event** được xác định trên lịch sử đủ dài, có quy tắc xử lý hoàn/hủy.
- [ ] **Cohort month** theo timezone đã công bố; không đổi tháng khi khách mua lại.
- [ ] Phân biệt **tháng entry theo lịch** và số ngày thực từ giao dịch đầu tiên.
- [ ] **Acquisition cost scope** được ghi: paid, direct, fully loaded, blended.
- [ ] Cost có được **phân bổ đúng cohort**, xử lý campaign lag và spend không quy được.
- [ ] Paid/organic/channel denominator dùng **cùng attribution policy** với cost.
- [ ] Khi phân bổ đa kênh, đã kiểm tra **sum-to-one credit** và tránh duplicate customers.
- [ ] Không trộn **số khách mới** với **số đơn** hoặc số lead nếu khác định nghĩa.
- [ ] Net platform revenue không bị đồng nhất với GMV khi nền tảng chỉ hưởng phí.
- [ ] Variable costs, discounts, refunds/chargebacks có **dấu và phạm vi nhất quán**.
- [ ] Acquisition spend **không bị trừ hai lần** trong contribution và ngưỡng cost.
- [ ] Có QA financial close, ingestion lag và restatements theo snapshot.
- [ ] Một dòng **cohort × age month**, với số khách đầu cohort và cost cố định.
- [ ] Monthly contribution được ghi cả trường hợp **0 đã xác minh** và giá trị **âm**.
- [ ] **PENDING_MONTH** và **UNKNOWN_FINANCE_COVERAGE** không bị biến thành 0.
- [ ] `CAC=A/N`, `CM^{cum}=\sum CM`, `RR=CM^{cum}/A` được tính trên cùng cohort.
- [ ] Monthly contribution/khách dùng **số khách mới ban đầu**, không chỉ người còn active.
- [ ] **Age0 là tháng đầu**, payback discrete = first-crossing age + 1.
- [ ] Nội suy trong tháng chỉ có khi **crossing observed**, CM dương và giả định phù hợp.
- [ ] Nếu refund làm cumulative giảm, báo rõ **first vs sustained** payback.
- [ ] Cohort chưa crossing nhận **NOT_YET_OBSERVED** cùng số kỳ quan sát, không 0/∞.
- [ ] Heatmap ô chưa đủ tuổi hiển thị **NA/pending** và snapshot rõ ràng.
- [ ] So sánh hiệu quả qua cohort ở **common age** và ghi rõ horizon.
- [ ] Không kết luận từ **latest pooled recovery** khi cohort có tuổi khác nhau.
- [ ] Chi phí kênh và margin kênh đã có **cùng population/attribution** trước khi tính channel payback.
- [ ] Có sensitivity với cost scope, CM/refunds, lag, giá, seasonality và selection.
- [ ] Forecast phần chưa quan sát được **tách riêng** khỏi actual, có giả định và uncertainty.
- [ ] Không nhầm **CAC payback, ROAS, ROI, LTV/CAC, NPV**.
- [ ] Nếu khuyến nghị thay ngân sách, đã cân nhắc **incrementality, saturation, marginal CAC**.
- [ ] Không tuyên bố quan hệ nhân quả từ so cohort lịch sử không được randomize.
- [ ] Có privacy/access controls, data minimization, không công khai customer identifiers.
- [ ] Lưu `cohort_definition_version`, `cost_scope_version`, `margin_policy_version`, `data_as_of`, code và owner.

## 37. Ghi nhớ

**CAC payback theo nhóm tháng đầu tiên** trả lời: *Nhóm khách hàng mới có giao dịch đủ điều kiện đầu tiên trong tháng c cần bao nhiêu kỳ tháng để tổng **biên đóng góp** phát sinh từ chính nhóm đó bù được chi phí thu hút đã phân bổ?* Nó **không** chỉ hỏi tỷ lệ doanh thu/chi quảng cáo trong một tháng hay mức độ hoạt động của người còn mua lại.

Ba công thức nền:

\[
\boxed{
CAC_c=\frac{A_c}{N_c},\qquad
RR_{c,a}=\frac{\sum_{j=0}^{a}CM_{c,j}}{A_c},\qquad
P_c=\min\{a+1:\ RR_{c,a}\ge1\}
}
\]

trong đó `P_c` chỉ được báo như một **payback period đã quan sát** nếu đã có crossing trong các kỳ tài chính đầy đủ. Nếu chưa, giữ **NOT_YET_OBSERVED**, số kỳ quan sát và recovery mới nhất; không gán số kỳ tương lai.

Trong bộ **dữ liệu học tập**:

- **April 2026:** **100 khách mới**, cost **30 triệu**, CAC **300k**, CM tích lũy **34 triệu** tới age4, **payback kỳ thứ năm** (nội suy ≈4,33 tháng lịch quy đổi).
- **May 2026:** **120 khách mới**, cost **42 triệu**, CAC **350k**, CM tích lũy **45 triệu** tới age3, **payback kỳ thứ tư** (nội suy 3,6875 tháng lịch quy đổi).
- **June 2026:** **80 khách mới**, cost **20 triệu**, CAC **250k**, CM tích lũy **14 triệu** tới age2, **70% đã thu hồi**, **chưa có payback observed**.

So sánh đúng ở **age2 chung**, tỷ lệ thu hồi là **70% / 84,29% / 70%**; không xếp hạng June thấp nhất chỉ vì June chưa có dữ liệu tháng thứ tư/thứ năm. **CAC thấp nhất không tự là hoàn vốn nhanh nhất**, contribution phải được đo sau biến phí và refund, còn attribution chi phí phải khớp đúng customer cohort/channel.

Quy trình **DATA_ANALYTICS** có căn cứ là **câu hỏi kinh doanh → định nghĩa khách mới/tháng entry → đối soát CAC cost allocation → dựng contribution ledger theo customer và age → kiểm tra finance maturity/missingness → tính cumulative recovery/payback → so common age → thử sensitivity/forecast có nhãn → phân tích theo kênh có đủ dữ liệu → đánh giá incremental effect nếu ra quyết định thay ngân sách**. Báo cáo đáng tin không chỉ cung cấp con số “mấy tháng” mà còn cho biết **định nghĩa nào tạo ra con số ấy, dữ liệu đã quan sát được tới đâu và điều gì chưa thể kết luận**.
