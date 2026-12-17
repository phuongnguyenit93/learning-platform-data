# Chọn đơn vị phân tích theo đơn hàng, khách hàng hoặc hợp đồng

## Mục tiêu học tập

Trong chương **Lợi nhuận và hiệu quả đơn vị** của module **DATA_ANALYTICS**, cùng một hoạt động kinh doanh có thể được xem ở ba cấp:

- **Đơn hàng (order):** giao dịch nào tạo ra biên đóng góp tốt, đơn nào gây chi phí xử lý lớn?
- **Khách hàng (customer/account):** một khách mang lại bao nhiêu đóng góp sau chi phí thu hút và phục vụ trong một cửa sổ xác định?
- **Hợp đồng (contract):** một cam kết thương mại tạo ra bao nhiêu đóng góp sau chi phí thiết lập, triển khai hoặc quản lý hợp đồng?

Một giao dịch tốt không có nghĩa khách hàng đó có lợi nhuận; một hợp đồng giá trị cao cũng chưa chắc có biên đóng góp cao. Lý do nằm ở **grain (độ hạt dữ liệu)**, **mẫu số**, **cửa sổ quan sát**, **cấp phát sinh chi phí** và cách liên kết các đối tượng.

Câu hỏi trung tâm:

> **Khi quyết định tối ưu giá giao dịch, đầu tư vào khách hàng hay đàm phán hợp đồng, nên chọn đơn vị nào để đo lợi nhuận và hiệu quả đơn vị, và làm sao đối soát ba cách nhìn mà không đếm tiền hai lần?**

Sau bài học, người học có thể:

1. Xác định **đơn vị ra quyết định** trước khi chọn `order_id`, `customer_id` hoặc `contract_id` làm grain.
2. Viết **metric contract** cho doanh thu thuần, direct cost, cost-to-serve, acquisition cost, contract onboarding và contribution margin.
3. Chỉ rõ **mẫu số** của các KPI: margin/order, margin/customer, margin/contract, margin rate và tỷ lệ đơn hủy.
4. Nhận biết quan hệ **một khách nhiều đơn**, **một khách nhiều hợp đồng**, **một hợp đồng nhiều đơn**, **đơn không thuộc hợp đồng**.
5. Tạo một tình huống tự chứa có **6 khách hàng, 4 hợp đồng và 14 đơn (12 hoàn tất, 2 hủy)** bằng Python/R.
6. Đối soát **doanh thu thuần 3.300 triệu VND**, direct costs 1.330, service costs 335 và contribution ở cấp đơn **1.635 triệu VND** cho 12 đơn hoàn tất.
7. Đưa acquisition và onboarding vào đúng cấp phát sinh: chi phí thu hút **550**, chi phí thiết lập hợp đồng **330**, contribution cuối cùng theo khách hàng **755 triệu VND**, trong phạm vi giả lập.
8. Tránh **join fan-out, mẫu số bị chọn sau kết quả, double counting, phân bổ chi phí không có căn cứ và nhầm doanh thu ghi nhận với GMV/giá trị hợp đồng**.
9. Hiểu vì sao một KPI ở grain khác nhau **không thể cộng hoặc so trực tiếp** dù có cùng đơn vị tiền.
10. Thực hành **Python/pandas, SQL PostgreSQL, base R**, kiểm tra ràng buộc và hoàn thành bài tập có đáp án.

> **Bộ dữ liệu và mọi số tiền trong bài hoàn toàn giả lập**, không phải dữ liệu thật của Rental App. Các biên đóng góp minh họa **không phải lợi nhuận ròng công ty**, và chênh lệch giữa các nhóm không tự chứng minh quan hệ nhân quả.

## 1. Chọn grain theo câu hỏi, không theo bảng dễ truy xuất nhất

**Grain** là cấp độ mà **mỗi dòng kết quả** đại diện cho một đơn vị quan sát duy nhất. Một bảng có 14 dòng đơn hàng không thể tự động trở thành “14 khách hàng” hoặc “14 hợp đồng”.

| Câu hỏi quyết định | Grain phù hợp | Đơn vị KPI | Không được hiểu thành |
| --- | --- | --- | --- |
| Mỗi đơn hoàn tất đóng góp bao nhiêu sau biến phí giao dịch? | **order_id** | Triệu VND/đơn hoàn tất | Lợi nhuận/customer |
| Đơn nào có tỷ lệ direct cost cao? | **order_id**, rồi tổng hợp theo nhóm | % doanh thu đơn hoàn tất | Chi phí phục vụ cả khách |
| Khách mới có hoàn lại chi phí thu hút trong 90 ngày không? | **customer_id trong acquisition cohort** | Triệu VND/khách mới | Lợi nhuận/trọn đời |
| Một khách có bao nhiêu giao dịch và có đơn hủy không? | **customer_id**, tổng hợp toàn bộ order fact | Đơn/khách | Booking rate của thị trường |
| Hợp đồng nào có biên đóng góp sau chi phí thiết lập? | **contract_id** | Triệu VND/hợp đồng | Margin của khách không hợp đồng |
| Một khách ký hai hợp đồng có đóng góp tổng bao nhiêu? | **customer_id**, sau khi gom hai hợp đồng | Triệu VND/khách | Hai khách khác nhau |
| Đo chương trình giá ở cấp khách hàng có làm tăng contribution không? | **customer_id randomized**, có nhóm đối chứng | Incremental contribution/khách đủ điều kiện | Chênh margin/order sau điều trị |
| Kiểm toán doanh thu đã ghi nhận trong tháng? | **recognized revenue ledger + accounting period** | Triệu VND/tháng | Doanh thu theo cohort bất kỳ |

Không có một grain nào “tốt nhất cho mọi báo cáo”. Chọn grain dựa trên **đối tượng có thể hành động**, **nguồn phát sinh tiền** và **estimand cần ước lượng**.

### 1.1. Grain đầu vào khác grain đầu ra

Từ một bảng **order-level** có thể tổng hợp lên customer-level bằng `GROUP BY customer_id`. Nhưng không thể lấy một **customer-level CAC** và ghép vào từng đơn rồi cộng nguyên giá trị như thể CAC phát sinh mỗi lần đặt.

Tương tự, một khách ký **hai hợp đồng** có thể có:

- Hai dòng trong contract table.
- Ba dòng completed orders.
- Một dòng acquisition spend.
- Một dòng customer trong cohort.

Một câu query sai có thể biến khách này thành **sáu dòng** nếu nối đồng thời bảng order và contract chỉ bằng customer_id (3×2). Khi đó cả doanh thu lẫn chi phí có thể bị nhân.

### 1.2. Ba câu hỏi “per unit” khác nhau

Đặt:

\[
\mathrm{CM/order}=
\frac{\mathrm{Tổng\ contribution\ từ\ completed\ orders}}
{\mathrm{Số\ completed\ orders}}.
\]

\[
\mathrm{CM/customer}=
\frac{\mathrm{Contribution\ còn\ lại\ của\ customer\ cohort}}
{\mathrm{Số\ khách\ đủ\ điều\ kiện\ trong\ cohort}}.
\]

\[
\mathrm{CM/contract}=
\frac{\mathrm{Contribution\ còn\ lại\ theo\ contract}}
{\mathrm{Số\ contracts\ thuộc\ phạm\ vi}}.
\]

Nếu numerator ở hai chỉ số có **chi phí khác nhau**, không dùng chúng như ba cách viết của một tỷ lệ. Nếu mẫu số có **cửa sổ khác nhau**, việc so còn kém hợp lệ hơn.

## 2. Cấu trúc quan hệ: customer, contract và order

### 2.1. Các bảng nghiệp vụ

| Thực thể | Khóa duy nhất | Thuộc tính ví dụ | Grain |
| --- | --- | --- | --- |
| **Customers** | `customer_id` | segment_at_t0, acquired_at, acquisition_cost | Một khách |
| **Contracts** | `contract_id` | customer_id, signed_at, onboarding_cost | Một hợp đồng |
| **Orders** | `order_id` | customer_id, contract_id có thể NULL, trạng thái, tiền, ngày | Một đơn nghiệp vụ |
| **Finance adjustments** | `adjustment_id` | order_id, adjustment_type, amount, recognized_at | Một điều chỉnh sổ cái |

Trong bộ dữ liệu chính, mỗi order có **đúng một customer_id**. Một order có thể **không thuộc hợp đồng**, hoặc tham chiếu **một contract_id**. Mỗi contract thuộc **đúng một customer** tại thời điểm phân tích.

### 2.2. Hướng quan hệ

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    CUSTOMER ||--o{ CONTRACT : signs
    CONTRACT o|--o{ ORDER : covers
    CUSTOMER {
        string customer_id PK
        string segment_at_t0
        decimal acquisition_cost_m
    }
    CONTRACT {
        string contract_id PK
        string customer_id FK
        decimal onboarding_cost_m
    }
    ORDER {
        string order_id PK
        string customer_id FK
        string contract_id FK
        string status
        decimal net_revenue_m
        decimal direct_cost_m
        decimal service_cost_m
    }
~~~

Sơ đồ trên minh họa cardinality nghiệp vụ, **không thay thế kiểm tra dữ liệu**. Tối thiểu phải xác minh:

- `customer_id` duy nhất trong Customers.
- `contract_id` duy nhất trong Contracts.
- `order_id` duy nhất trong Orders.
- Nếu order có contract_id, contract tồn tại và `orders.customer_id = contracts.customer_id`.
- Nếu contract_id NULL, order vẫn thuộc đúng một customer.
- Các bảng dimension có lịch sử thay đổi phải lấy **bản ghi hiệu lực tại thời điểm đo**, không nối mọi version.

### 2.3. Có nên coi hợp đồng là một “khách hàng” không?

Không. Một khách tổ chức có thể ký **nhiều hợp đồng**; số hợp đồng phản ánh số cam kết, không phải số account có thể tiếp cận. Nếu so:

\[
\frac{\mathrm{CM\ của\ business\ customers}}
{\mathrm{Số\ business\ contracts}}
\]

với

\[
\frac{\mathrm{CM\ của\ retail\ customers}}
{\mathrm{Số\ retail\ customers}},
\]

hai mẫu số không tương đồng. Muốn so khách hàng giữa phân khúc, hãy dùng **cùng customer grain** và ghi rõ cost scopes.

## 3. Cohort, thời gian và phạm vi lợi nhuận

### 3.1. Bài có ba loại thời điểm

- **Ngày customer được thu hút, t0:** **01/07/2026 00:00 UTC**.
- **Ngày ký 4 hợp đồng doanh nghiệp:** **03/07/2026 00:00 UTC**.
- **Ngày đơn hàng:** mô phỏng bằng offset D5–D70 từ t0.
- **Cửa sổ 90 ngày đầu:** **[01/07/2026, 29/09/2026)**, nghĩa D0–D89.
- **Ngày snapshot:** **05/10/2026 00:00 UTC**, giả định dữ liệu hoàn tất và refunds/adjustments thuộc phạm vi đã được phản ánh.

Đây là **customer-acquisition-cohort unit economics trong 90 ngày**, không phải bảng P&L chỉ riêng tháng 7, 8 hoặc 9.

Chi phí acquisition gắn tại t0 và contract onboarding gắn tại ngày ký **được trừ toàn bộ trong ví dụ 90 ngày theo một chính sách cohort**. Trong đời thật có thể cần capitalizing/amortizing theo chuẩn kế toán, revenue recognition theo kỳ hoặc phân tích cashflow; không coi chính sách minh họa là quy tắc hạch toán bắt buộc.

### 3.2. Những khoản tiền nào được đưa vào?

Tất cả tiền dưới đây tính bằng **triệu VND (m VND)**:

| Field | Cấp phát sinh | Phạm vi trong ví dụ |
| --- | --- | --- |
| `net_revenue_m` | Order | Doanh thu thuần nền tảng đã ghi nhận từ completed order |
| `direct_cost_m` | Order | Direct fulfillment/payment costs chưa trừ trong net revenue |
| `service_cost_m` | Order | Biến phí hỗ trợ/vận hành gán đúng order |
| `acquisition_cost_m` | Customer | Chi phí thu hút một customer mới trong cohort |
| `onboarding_cost_m` | Contract | Chi phí thiết lập contract, trừ một lần/contract |
| `deal_face_value_m` | Không sử dụng trong revenue bài | Giá trị kỳ vọng/chào giá không tự là recognized revenue |

**Gross Merchandise Value (GMV)** có thể lớn hơn nhiều so với `net_revenue_m` vì tiền phải trả đối tác hoặc hoàn/hủy. Không gọi số revenue trong bài là GMV và không thay margin bằng GMV.

### 3.3. Hai đơn hủy trong bộ số

Đơn `O13` và `O14` có trạng thái **cancelled**. Bộ số **giả định các đơn này đã hủy đầy đủ trước ghi nhận doanh thu và không còn chi phí trực tiếp/chi phí phục vụ phát sinh được hạch toán trong phạm vi**, nên:

\[
V_{\mathrm{cancelled}}=D_{\mathrm{cancelled}}=S_{\mathrm{cancelled}}=0.
\]

Điều này **chỉ là giả định mô phỏng**. Trong thực tế, hủy đơn có thể vẫn gây **phí hoàn tiền, chăm sóc, vận hành, bồi hoàn, voucher không thu hồi**; khi đó các chi phí phải được tính vào customer/contract unit economics theo chính sách kế toán, ngay cả khi order không completed. **Không chọn completed orders rồi loại chi phí hủy có thật khỏi báo cáo toàn khách.**

**Denominator khác nhau:**

- Conversion/fulfillment KPI cần **14 submitted orders** nếu 14 là số đơn hợp lệ được tạo.
- Margin per completed order dùng **12 completed orders**.
- Cost of cancellation và cancellation rate cần toàn bộ **14 submitted orders**.

## 4. Dữ liệu giả lập: 6 khách, 4 hợp đồng, 14 đơn

### 4.1. Customers và chi phí acquisition

| Customer | Segment tại t0 | Acquired at | Acquisition cost, triệu VND |
| --- | --- | --- | ---: |
| **C01** | Retail | 01/07/2026 | **50** |
| **C02** | Retail | 01/07/2026 | **40** |
| **C03** | Retail | 01/07/2026 | **60** |
| **C04** | Business | 01/07/2026 | **120** |
| **C05** | Business | 01/07/2026 | **130** |
| **C06** | Business | 01/07/2026 | **150** |
| **Tổng** | 3 Retail + 3 Business | | **550** |

Phân khúc được định nghĩa tại t0, **không** chọn lại theo doanh thu hay biên đóng góp đã xảy ra trong D0–D89. Một customer có nhiều orders vẫn chỉ có **một acquisition cost** của chính họ.

### 4.2. Contracts và chi phí thiết lập

| Contract | Customer owner | Signed at | Onboarding cost, triệu VND |
| --- | --- | --- | ---: |
| **K01** | C04 | 03/07/2026 | **60** |
| **K02** | C04 | 03/07/2026 | **80** |
| **K03** | C05 | 03/07/2026 | **90** |
| **K04** | C06 | 03/07/2026 | **100** |
| **Tổng** | 3 Business customers | | **330** |

**C04 có hai hợp đồng K01 và K02.** Đây là chi tiết quan trọng: nếu đếm hợp đồng như khách, C04 có thể bị tính là hai customers trong CAC hoặc customer margin.

### 4.3. Orders trong 90 ngày đầu

**D** là số ngày 24 giờ kể từ 01/07. Tất cả số tiền trong bảng là **triệu VND**. Dấu “—” nghĩa là không có contract_id.

| Order | Customer | Contract | Offset | Status | Net revenue | Direct cost | Service cost |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| O01 | C01 | — | D5 | completed | **100** | **30** | **10** |
| O02 | C01 | — | D20 | completed | **200** | **80** | **20** |
| O03 | C02 | — | D12 | completed | **150** | **60** | **15** |
| O04 | C02 | — | D29 | completed | **50** | **20** | **10** |
| O05 | C03 | — | D50 | completed | **100** | **60** | **10** |
| O06 | C04 | K01 | D10 | completed | **400** | **160** | **40** |
| O07 | C04 | K01 | D30 | completed | **200** | **80** | **20** |
| O08 | C04 | K02 | D40 | completed | **300** | **120** | **30** |
| O09 | C05 | K03 | D12 | completed | **500** | **200** | **50** |
| O10 | C05 | K03 | D47 | completed | **300** | **120** | **30** |
| O11 | C06 | K04 | D19 | completed | **600** | **240** | **60** |
| O12 | C06 | K04 | D60 | completed | **400** | **160** | **40** |
| O13 | C01 | — | D22 | cancelled | **0** | **0** | **0** |
| O14 | C05 | K03 | D70 | cancelled | **0** | **0** | **0** |

**Kết cấu:**

- 14 orders submitted; **12 completed**, **2 cancelled**.
- 5 completed orders của Retail, 7 của Business.
- Retail không có contract, Business có **4 contracts** (trong đó C04 có 2).
- Hợp đồng K03 chứa hai completed orders và **một cancelled order**, nên nếu đếm toàn bộ orders có contract mà không lọc status, số “completed” sẽ bị sai.

### 4.4. Toàn bộ số tiền đủ để tự đối chiếu

| Chỉ số | Retail | Business | Tổng |
| --- | ---: | ---: | ---: |
| Customers | **3** | **3** | **6** |
| Contracts | **0** | **4** | **4** |
| Submitted orders | **6** | **8** | **14** |
| Completed orders | **5** | **7** | **12** |
| Cancelled orders | **1** | **1** | **2** |
| Net revenue, triệu VND | **600** | **2.700** | **3.300** |
| Direct costs, triệu VND | **250** | **1.080** | **1.330** |
| Service costs, triệu VND | **65** | **270** | **335** |
| Acquisition costs, triệu VND | **150** | **400** | **550** |
| Contract onboarding, triệu VND | **0** | **330** | **330** |

**Các con số này được xây dựng cố định**, không phải một tập mẫu ngẫu nhiên. Không suy ra phân phối của khách thật hay quan hệ nguyên nhân từ sáu customers giả lập.

## 5. Đo hiệu quả ở grain đơn hàng

### 5.1. Contribution margin của một completed order

Trong phạm vi bài:

\[
\boxed{
CM^{order}_i=
V_i-D_i-S_i,
}
\]

với:

- \(V_i\): net platform revenue ghi nhận của order \(i\).
- \(D_i\): direct costs của order \(i\).
- \(S_i\): service/variable operations costs của order \(i\).

**Chưa trừ** acquisition cost của customer hay onboarding cost của contract vào CM order cơ bản. Chúng là chi phí **phát sinh ở grain khác**.

Ví dụ order `O06`:

\[
CM_{O06}=400-160-40=\boxed{200\text{ triệu VND}}.
\]

Order `O05`:

\[
CM_{O05}=100-60-10=\boxed{30\text{ triệu VND}}.
\]

### 5.2. Tổng margin theo completed orders

| Nhóm | Net revenue | Direct cost | Service cost | Contribution trước acquisition/onboarding |
| --- | ---: | ---: | ---: | ---: |
| Retail | 600 | 250 | 65 | **285** |
| Business | 2.700 | 1.080 | 270 | **1.350** |
| **Tổng** | **3.300** | **1.330** | **335** | **1.635** |

Đơn vị: **triệu VND**.

Kiểm tra:

\[
\boxed{3300-1330-335=1635.}
\]

### 5.3. Order-level margin per completed order

\[
\boxed{
CM^{completed\ order}_{avg}
=\frac{1635}{12}
=136{,}25\text{ triệu VND/đơn hoàn tất}.
}
\]

Theo segment:

\[
Retail:\quad\frac{285}{5}=\boxed{57{,}00}.
\]

\[
Business:\quad\frac{1350}{7}\approx\boxed{192{,}86}.
\]

**Không so 192,86 với 57 và kết luận khách Business hiệu quả gấp 3,38 lần**: đây là đóng góp **mỗi completed order**, không tính customer acquisition và contract onboarding, số đơn trên khách và đặc điểm giá/chi phí khác nhau.

### 5.4. Margin rate và trung bình tỷ lệ cá thể

Tỷ lệ contribution trên revenue:

\[
\boxed{
CMRate=\frac{\sum_i CM^{order}_i}{\sum_i V_i}.
}
\]

Toàn bộ:

\[
\frac{1635}{3300}
=\boxed{49{,}55\%}.
\]

Retail:

\[
285/600=\boxed{47{,}50\%}.
\]

Business:

\[
1350/2700=\boxed{50{,}00\%}.
\]

**Bình quân phần trăm của từng order** không nhất thiết bằng tỷ lệ **tổng contribution/tổng revenue**, vì order có doanh thu khác nhau. Nếu muốn báo company aggregate margin rate, dùng **ratio of sums**, không dùng trung bình không trọng số của per-order percentages.

### 5.5. Cancelled orders là gì trong mẫu số?

Tỷ lệ hủy trên **submitted orders**:

\[
\boxed{CancellationRate=\frac{2}{14}\approx14{,}29\%.}
\]

**Order margin 1635/12** trả lời “mỗi completed order tạo bao nhiêu CM trước chi phí cấp cao hơn”. Nếu dùng 1635/14, ta đang hỏi đóng góp trên **mỗi submitted order**, bằng **116,79 triệu VND/submitted order** trong điều kiện đơn hủy có chi phí sau hủy bằng 0. Hai tỷ lệ có mục tiêu khác nhau.

Trong production, nếu canceled order vẫn tốn support, phí gateway hoặc refund, **không được** ghi service cost của đơn hủy bằng 0 chỉ để bảng completed đẹp hơn.

### 5.6. Khi nào nên chọn order grain?

Phù hợp khi cần:

- So **giá, chiết khấu, transaction fees, direct cost**, biên đóng góp trên từng giao dịch.
- Tìm loại order có tỷ lệ hoàn/hủy cao, chi phí logistics lớn.
- Tối ưu fulfillment hoặc hỗ trợ trong phạm vi **order-level cost**.
- Đánh giá hiệu quả checkout nếu outcome là order event và đơn vị được gán điều trị chính xác.

Không đủ khi cần:

- Chi phí acquisition trên một customer.
- Tác động của contract onboarding.
- Nhu cầu quay lại, churn hoặc CLV.
- So giá trị hai customer có số orders khác nhau.
- Quyết định giảm ngân sách thu hút khách dựa trên **CM/order**.

## 6. Đo hiệu quả ở grain khách hàng

### 6.1. Tại sao giữ cả khách có đơn hủy?

Customer cohort có **6 customers được thu hút** tại t0. Dù một khách không có completed orders, họ vẫn thuộc **denominator** của acquisition cohort và có thể vẫn tốn acquisition/onboarding/support.

Công thức theo customer \(c\):

\[
\boxed{
CM^{customer}_{90,c}
=
\sum_{i:\ customer(i)=c,\ D0-D89}CM^{order}_i
-
A_c
-
\sum_{k:\ owner(k)=c}H_k,
}
\]

với:

- \(A_c\): acquisition cost của customer \(c\), trừ **một lần**.
- \(H_k\): contract onboarding cost của contract \(k\) mà khách sở hữu, trừ **một lần/contract**.
- Tổng order CM gồm mọi adjustment/cancellation cost thuộc customer trong phạm vi. Trong bộ số, hai canceled orders có CM=0 theo giả định đã nói.

**Không nhân \(A_c\) theo số orders. Không nhân \(H_k\) theo số orders của contract.**

### 6.2. Tính tay cho từng customer

| Customer | Completed orders | Order CM cộng lại | Acquisition | Contract onboarding | **CM90/customer sau các cost pools** |
| --- | ---: | ---: | ---: | ---: | ---: |
| **C01** | 2 | 160 | 50 | 0 | **110** |
| **C02** | 2 | 95 | 40 | 0 | **55** |
| **C03** | 1 | 30 | 60 | 0 | **−30** |
| **C04** | 3 | 450 | 120 | 140 | **190** |
| **C05** | 2 | 400 | 130 | 90 | **180** |
| **C06** | 2 | 500 | 150 | 100 | **250** |
| **Tổng** | **12** | **1.635** | **550** | **330** | **755** |

Đơn vị tiền: **triệu VND**.

Ví dụ C04:

\[
CM^{customer}_{C04}=450-120-(60+80)
=\boxed{190}.
\]

C04 **có hai hợp đồng** nhưng chỉ là **một customer mới**, CAC 120 chỉ được trừ một lần.

### 6.3. Tổng customer cohort và unit economics per acquired customer

\[
\boxed{
CM^{customer}_{all}=1635-550-330=755.
}
\]

\[
\boxed{
AverageCM90PerAcquiredCustomer=\frac{755}{6}
\approx125{,}83\text{ triệu VND/khách}.
}
\]

Theo segment tại t0:

| Segment | Customers | Order CM | Acquisition | Onboarding | CM90 sau cost pools | **CM90/customer** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Retail | **3** | 285 | 150 | 0 | **135** | **45,00** |
| Business | **3** | 1.350 | 400 | 330 | **620** | **206,67** |
| **Tổng** | **6** | **1.635** | **550** | **330** | **755** | **125,83** |

Một customer C03 có CM90 **âm 30 triệu**, dù `O05` là một completed order có CM trước CAC **dương 30 triệu**. Đây là lý do chọn customer grain nếu quyết định liên quan tới **chi phí thu hút/giữ khách**, không chỉ pricing từng giao dịch.

### 6.4. Lợi nhuận 90 ngày không phải lifetime value

Không biết C03 sẽ mua thêm vào quý tới, C04 sẽ gia hạn bao nhiêu contract, hoặc onboarding cost có được bù vào năm sau không. Vì vậy **CM90/customer không tự là CLV lifetime**.

Một hướng tính CLV theo customer cần dự báo:

\[
CLV_{c,H}
=
\sum_{t=0}^{H}
\frac{E[\text{net revenue}_{c,t}
-\text{direct}_{c,t}
-\text{service}_{c,t}
-\text{retention}_{c,t}]}{(1+r)^t}
-\text{customer acquisition}_c
-\text{onboarding}_c,
\]

với các cửa sổ/kỳ chiết khấu nhất quán, giả định churn và **cách phân bổ onboarding** hợp lệ. Đây là **một định nghĩa minh họa**, không bắt buộc cho mọi doanh nghiệp. Nếu LTV đã trừ CAC, không lại trừ CAC khi tạo chỉ số “LTV/CAC” mà không nói rõ numerator.

### 6.5. Khi nào chọn customer grain?

Phù hợp với:

- CAC, contribution/customer, retention/churn, repeat purchase.
- Phân khúc theo thông tin tại t0, đánh giá acquisition cohort.
- Ưu tiên chăm sóc account, cross-sell và kiểm soát chi phí vận hành trên khách.
- A/B được **randomize theo customer** và đánh giá total customer outcomes.
- Chương trình ảnh hưởng số orders/customer, không chỉ margin/order.

Không đủ nếu cần:

- Tách một khách có nhiều hợp đồng thành các **đơn vị cam kết** có owner, SLA, renewal riêng.
- Đo hiệu quả của từng contract onboarding/delivery.
- Phân tích margin/order để tối ưu giá hoặc thanh toán giao dịch.
- Quyết định không nhất quán với account identity (một account thuộc nhiều legal entities hoặc có account merge).

## 7. Đo hiệu quả ở grain hợp đồng

### 7.1. Contract-level numerator và denominator

Trong bộ số, **chỉ có khách Business có hợp đồng**. Mỗi contract có nhiều completed orders và một chi phí onboarding riêng. Công thức:

\[
\boxed{
CM^{contract}_{90,k}
=
\sum_{i:\ contract(i)=k}CM^{order}_i
-
H_k.
}
\]

**Chưa trừ customer acquisition \(A_c\)** vì cost đó phát sinh **trên customer**, có thể phục vụ **nhiều hợp đồng**. Nếu phải lập fully allocated contract view, cần driver được công bố và đối soát tổng allocation.

### 7.2. Tính từng hợp đồng

| Contract | Customer | Completed orders | Net revenue | Direct | Service | Order CM | Onboarding | **Contract CM** |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **K01** | C04 | 2 | 600 | 240 | 60 | **300** | 60 | **240** |
| **K02** | C04 | 1 | 300 | 120 | 30 | **150** | 80 | **70** |
| **K03** | C05 | 2 | 800 | 320 | 80 | **400** | 90 | **310** |
| **K04** | C06 | 2 | 1.000 | 400 | 100 | **500** | 100 | **400** |
| **Tổng** | 3 customers | **7** | **2.700** | **1.080** | **270** | **1.350** | **330** | **1.020** |

Tiền: **triệu VND**.

\[
\boxed{
AverageCMPerContract=
\frac{1020}{4}
=255\text{ triệu VND/hợp đồng}.
}
\]

**Nhưng 255 không phải business customer CM/customer 206,67!** Hai số có mẫu số và cost scope khác nhau: contract CM **chưa trừ** acquisition cost, và C04 được tính **hai hợp đồng**.

### 7.3. Doanh thu của hợp đồng không tự là booked GMV hay recognized revenue

Trong bộ số, contract revenue được **tính từ completed orders đã có recognized net platform revenue**. Một contract thực tế có thể có:

- Tổng giá trị cam kết (TCV) lớn hơn tiền sử dụng thực.
- Annual recurring revenue (ARR) khác doanh thu ghi nhận trong 90 ngày.
- Ngày ký trước khi dịch vụ được cung cấp.
- Khối lượng sử dụng thay đổi và mức chiết khấu theo bậc.
- Hủy/giảm phạm vi hợp đồng trong kỳ.
- Phí onboarding ghi nhận/khấu hao theo chính sách tài chính.

Vì vậy không tự điền **TCV/ARR** vào `net_revenue_m`, và không cộng contract face value với order recognized revenue như hai nguồn thu riêng.

### 7.4. Nếu cần phân tích contract-level sau CAC?

Customer C04 ký hai hợp đồng, CAC **120 triệu**. Có nhiều cách phân bổ:

- **Theo số contract:** K01/K02 mỗi hợp đồng nhận **60 triệu**.
- **Theo revenue của contract:** K01 có 600, K02 có 300, nên nhận \(\frac{600}{900}\times120=80\) và \(\frac{300}{900}\times120=40\).

**Cả hai driver đều phân bổ đúng 120 cho C04**, nhưng cho contract margins khác nhau.

| Contract | CM trước CAC | CAC chia đều theo số contract | CM sau phân bổ đều | CAC theo revenue | CM sau phân bổ theo revenue |
| --- | ---: | ---: | ---: | ---: | ---: |
| K01 | 240 | **60** | **180** | **80** | **160** |
| K02 | 70 | **60** | **10** | **40** | **30** |
| K03 | 310 | **130** | **180** | **130** | **180** |
| K04 | 400 | **150** | **250** | **150** | **250** |
| **Tổng** | **1.020** | **400** | **620** | **400** | **620** |

Những khoản **CAC 400** này chính là chi phí acquisition của **ba Business customers C04–C06** đã trừ ở customer view. **Không trừ một lần nữa khi cộng contract contribution vào customer contribution.**

Đây chỉ là **allocation sensitivity**, không chứng minh K02 gây tốn chính xác 60 hoặc 40 triệu tiền thu hút. Nếu C04 được thu hút **trước khi ký hai hợp đồng** thì khoản CAC có thể là chi phí quan hệ khách hàng chung, **không phải incremental cost của K02**.

### 7.5. Khi nào chọn contract grain?

Hữu ích khi:

- Đánh giá khả năng bù chi phí onboarding/triển khai của từng cam kết.
- So SLA, điều khoản giá, mức sử dụng, renewal và cancellation theo hợp đồng.
- Đàm phán điều chỉnh phí/giới hạn sử dụng của một contract cụ thể.
- Quản lý một customer có nhiều legal agreements.
- Tính cost-to-serve theo agreement khi nguồn chi phí có thể gán đáng tin.

**Không dùng contract grain** để suy ra số customer mới hoặc retention/customer, vì một customer có thể ký nhiều contract, nhiều contracts gia hạn, và contract renewal không đồng nghĩa customer vẫn tạo giá trị tổng thể.

## 8. Cùng một tiền, ba cách nhìn: không cộng chồng contribution

Tóm tắt ba numerator:

\[
\underbrace{1635}_{\text{Completed-order CM}}
-
\underbrace{550}_{\text{Customer acquisition}}
-
\underbrace{330}_{\text{Contract onboarding}}
=
\underbrace{755}_{\text{Customer-cohort CM90}}.
\]

Contract view:

\[
\underbrace{1350}_{\text{Business completed-order CM}}
-
\underbrace{330}_{\text{Business onboarding}}
=
\underbrace{1020}_{\text{Contract CM trước CAC}}.
\]

Và khi phân bổ CAC của Business đúng một lần:

\[
\underbrace{1020}_{\text{Contract CM}}
-
\underbrace{400}_{\text{Business customer CAC}}
=
\underbrace{620}_{\text{Business contribution sau CAC}}.
\]

Retail customer contribution:

\[
285-150=\underbrace{135}_{\text{Retail CM90}}.
\]

Kết hợp **không trùng phạm vi**:

\[
\boxed{620+135=755.}
\]

**Tuyệt đối không tính** \(1635+1020+755\) là “lợi nhuận tổng ba tầng”. Đây là **ba lăng kính nhìn vào tiền giao dịch liên quan nhau**, không phải ba dòng doanh thu/CM độc lập.

### 8.1. Bảng so trực quan

| Grain | Population | Numerator | Denominator | KPI |
| --- | --- | --- | ---: | ---: |
| Completed order | Toàn bộ 12 completed | Order CM trước CAC/onboarding = **1.635** | 12 orders | **136,25 m VND/order** |
| Acquired customer | 6 customers tại t0 | CM sau acquisition + onboarding = **755** | 6 customers | **125,83 m VND/customer** |
| Business contract | 4 contracts | Order CM gắn contract − onboarding = **1.020** | 4 contracts | **255,00 m VND/contract** |
| Business contract, CAC allocated | 4 contracts | **620** sau phân bổ 400 CAC | 4 contracts | **155,00 m VND/contract** |

**Không xếp “255 > 136,25 > 125,83, nên contract tốt nhất”**. Các mẫu số là những đối tượng khác nhau, numerator cost scope cũng khác. Chỉ so **trong cùng định nghĩa hoặc được chuẩn hóa có cơ sở**.

### 8.2. Nếu muốn ra quyết định giá theo đơn?

Sử dụng order CM và contribution rate, nhưng kiểm tra liệu tăng giá có làm giảm lượng đơn/customer, hợp đồng có penalty hay không. Nếu đề xuất đổi giá **áp dụng cho cả customer**, KPI quyết định nên có thêm customer-level outcome vì số đơn có thể thay đổi.

### 8.3. Nếu muốn giảm chi phí thu hút?

Dùng CAC/customer, margin/customer và retention theo cohort. Không dùng biên trên các completed orders **đã có** làm bằng chứng thu hút thêm customers sẽ sinh lợi; những người bị bỏ khỏi completed sample có thể chính là nhóm không chuyển đổi.

## 9. Ranh giới lợi nhuận và cách diễn giải kết quả

### 9.1. “Contribution” không phải “net profit”

Bài đã tính:

\[
\mathrm{Contribution}_{90}
=
\mathrm{NetPlatformRevenue}
-
\mathrm{OrderDirect}
-
\mathrm{OrderService}
-
\mathrm{Acquisition}
-
\mathrm{ContractOnboarding}.
\]

**Chưa bao gồm** tất cả chi phí cố định chung, R&D, quản lý, pháp lý, depreciation, vốn, thuế, financing và khoản ngoài data contract. Vì thế số **755 triệu VND** là contribution theo **cost scope đã định nghĩa**, không phải lợi nhuận ròng doanh nghiệp.

### 9.2. Revenue recognition và cashflow là hai thời điểm khác nhau

Một completed order có thể:

- Đã ghi nhận doanh thu nhưng khách chưa thanh toán.
- Đã thu tiền trước nhưng chưa đủ điều kiện ghi nhận doanh thu.
- Có một phần phải chuyển nhà cung cấp.
- Bị điều chỉnh/hoàn sau snapshot.

Nếu mục tiêu là **cash payback**, cần cash receipts, payouts, refunds, timing của acquisition/onboarding và working capital. Không suy payback date từ margin cộng dồn của toàn bộ 90 ngày.

### 9.3. Chia chi phí cố định theo đơn vị không đồng nghĩa tránh được

Một đội CSKH có chi phí cố định trong ngắn hạn. Nếu tăng thêm 20 orders mà team còn năng lực, **marginal support cost** của 20 orders có thể thấp hơn mức allocated average. Nếu giảm 20 orders, chi phí lương không chắc giảm.

Do đó:

\[
\mathrm{AllocatedAverageCost}
\neq
\mathrm{MarginalCost}
\neq
\mathrm{AvoidableCost}.
\]

Chọn đúng đại lượng theo quyết định: pricing, capacity planning, đóng contract, rút khỏi segment hoặc ước lượng hiệu quả customer.

## 10. Python: dựng dataframes từ dữ liệu giả lập

Code tự chứa, cần pandas và NumPy. Mục này **chỉ dựng đúng ba bảng** `customers`, `contracts`, `orders`. Bước sau mới tổng hợp để tránh vô tình đổi grain.

~~~python
import pandas as pd
import numpy as np

t0 = pd.Timestamp("2026-07-01T00:00:00Z")
period_end = pd.Timestamp("2026-09-29T00:00:00Z")
snapshot_at = pd.Timestamp("2026-10-05T00:00:00Z")

customers = pd.DataFrame([
    ("C01", "Retail",   50.0),
    ("C02", "Retail",   40.0),
    ("C03", "Retail",   60.0),
    ("C04", "Business",120.0),
    ("C05", "Business",130.0),
    ("C06", "Business",150.0),
], columns=["customer_id","segment_at_t0","acquisition_cost_m"])
customers["acquired_at"] = t0

contracts = pd.DataFrame([
    ("K01","C04", 60.0),
    ("K02","C04", 80.0),
    ("K03","C05", 90.0),
    ("K04","C06",100.0),
], columns=["contract_id","customer_id","onboarding_cost_m"])
contracts["signed_at"] = pd.Timestamp(
    "2026-07-03T00:00:00Z"
)

# order_id, customer_id, contract_id, day offset, status,
# net revenue, direct costs, service costs, all m VND.
orders = pd.DataFrame([
    ("O01","C01",None, 5,"completed",100., 30.,10.),
    ("O02","C01",None,20,"completed",200., 80.,20.),
    ("O03","C02",None,12,"completed",150., 60.,15.),
    ("O04","C02",None,29,"completed", 50., 20.,10.),
    ("O05","C03",None,50,"completed",100., 60.,10.),
    ("O06","C04","K01",10,"completed",400.,160.,40.),
    ("O07","C04","K01",30,"completed",200., 80.,20.),
    ("O08","C04","K02",40,"completed",300.,120.,30.),
    ("O09","C05","K03",12,"completed",500.,200.,50.),
    ("O10","C05","K03",47,"completed",300.,120.,30.),
    ("O11","C06","K04",19,"completed",600.,240.,60.),
    ("O12","C06","K04",60,"completed",400.,160.,40.),
    ("O13","C01",None,22,"cancelled",  0.,  0., 0.),
    ("O14","C05","K03",70,"cancelled",  0.,  0., 0.),
], columns=[
    "order_id","customer_id","contract_id",
    "day_offset","status",
    "net_revenue_m","direct_cost_m","service_cost_m"
])

orders["order_at"] = (
    t0 + pd.to_timedelta(orders["day_offset"],unit="D")
)

assert len(customers)==6
assert len(contracts)==4
assert len(orders)==14
assert customers["customer_id"].is_unique
assert contracts["contract_id"].is_unique
assert orders["order_id"].is_unique
assert set(orders["customer_id"]).issubset(
    set(customers["customer_id"])
)
assert set(contracts["customer_id"]).issubset(
    set(customers["customer_id"])
)
assert set(orders["status"])=={"completed","cancelled"}
assert (orders["order_at"]>=t0).all()
assert (orders["order_at"]<period_end).all()
assert (snapshot_at>period_end)

# Referential integrity: contract used by order must belong
# to the same customer, not merely exist.
with_contract = orders.loc[
    orders["contract_id"].notna(),
    ["order_id","contract_id","customer_id"]
]
checked = with_contract.merge(
    contracts[["contract_id","customer_id"]],
    on="contract_id",how="left",
    validate="many_to_one",
    suffixes=("_order","_contract"),
)
assert checked["customer_id_contract"].notna().all()
assert (
    checked["customer_id_order"]
    == checked["customer_id_contract"]
).all()

# In this artificial case all cancelled orders have zero money.
money_cols = ["net_revenue_m","direct_cost_m","service_cost_m"]
assert (
    orders.loc[orders["status"].eq("cancelled"),money_cols]
    .eq(0).all().all()
)

print("Customers/contracts/orders:",len(customers),len(contracts),len(orders))
print(orders.groupby("status").size())
~~~

### 10.1. Mã kiểm tra khóa còn quan trọng hơn biểu đồ đẹp

Nếu một contract K02 thuộc C04 nhưng O08 lại khai customer C05, việc join contract cost vào order có thể **làm sai lợi nhuận của cả hai khách**. Mã ở trên kiểm tra cả:

- `contract_id` tồn tại.
- `customer_id` từ order đúng với customer owner của contract.

Nếu thứ tự bảng thay đổi, kết quả vẫn đúng nhờ **khóa**, không gán bằng vị trí dòng.

### 10.2. Không biến các order đã hủy thành giá trị “missing”

Hai đơn hủy có giá trị tiền **0 đã định nghĩa rõ** trong mô phỏng. Với production, số 0 có thể khác **NULL vì thiếu financial ledger**. Hãy tách trạng thái `not_applicable`, `unposted`, `pending_refund` và `known_zero` nếu cần; không tự `fillna(0)` lên dữ liệu kế toán thiếu.

## 11. Python: tính order-level, customer-level và contract-level

### 11.1. Chỉ lấy completed orders để tính margin/đơn hoàn tất

~~~python
import numpy as np

completed = orders.loc[
    orders["status"].eq("completed")
    & (orders["order_at"]>=t0)
    & (orders["order_at"]<period_end)
].copy()

completed["order_cm_m"] = (
    completed["net_revenue_m"]
    - completed["direct_cost_m"]
    - completed["service_cost_m"]
)

assert len(completed)==12
assert completed["order_id"].is_unique

assert np.isclose(completed["net_revenue_m"].sum(),3300)
assert np.isclose(completed["direct_cost_m"].sum(),1330)
assert np.isclose(completed["service_cost_m"].sum(),335)
assert np.isclose(completed["order_cm_m"].sum(),1635)
assert np.isclose(completed["order_cm_m"].mean(),136.25)

order_margin_rate = (
    completed["order_cm_m"].sum()
    / completed["net_revenue_m"].sum()
)
cancel_rate = (
    orders["status"].eq("cancelled").sum()/len(orders)
)

assert np.isclose(order_margin_rate,1635/3300)
assert np.isclose(cancel_rate,2/14)

print("Order CM:",completed["order_cm_m"].sum())
print("CM/completed order:",completed["order_cm_m"].mean())
print("Margin rate:",order_margin_rate)
print("Cancellation rate:",cancel_rate)
~~~

### 11.2. Customer summary: tổng hợp đơn rồi mới nối CAC

~~~python
order_by_customer = (
    completed.groupby("customer_id",as_index=False)
    .agg(
        n_completed=("order_id","nunique"),
        order_revenue_m=("net_revenue_m","sum"),
        order_direct_m=("direct_cost_m","sum"),
        order_service_m=("service_cost_m","sum"),
        order_cm_m=("order_cm_m","sum"),
    )
)

onboarding_by_customer = (
    contracts.groupby("customer_id",as_index=False)
    .agg(
        n_contracts=("contract_id","nunique"),
        onboarding_m=("onboarding_cost_m","sum")
    )
)

customer_result = (
    customers.merge(
        order_by_customer,on="customer_id",
        how="left",validate="one_to_one",
    )
    .merge(
        onboarding_by_customer,on="customer_id",
        how="left",validate="one_to_one",
    )
)

# These zeros mean no matching orders/contracts, *not*
# a missing finance ledger. Validate source completeness first.
cols_no_orders = [
    "n_completed","order_revenue_m","order_direct_m",
    "order_service_m","order_cm_m","n_contracts","onboarding_m"
]
customer_result[cols_no_orders] = (
    customer_result[cols_no_orders].fillna(0)
)

customer_result["cm90_after_all_costs_m"] = (
    customer_result["order_cm_m"]
    - customer_result["acquisition_cost_m"]
    - customer_result["onboarding_m"]
)

customer_result = customer_result.sort_values("customer_id")

expected_customer_cm = [110.,55.,-30.,190.,180.,250.]
assert np.allclose(
    customer_result["cm90_after_all_costs_m"].to_numpy(),
    expected_customer_cm
)
assert np.isclose(
    customer_result["cm90_after_all_costs_m"].sum(),755
)
assert np.isclose(
    customer_result["acquisition_cost_m"].sum(),550
)
assert np.isclose(customer_result["onboarding_m"].sum(),330)

print(customer_result[[
    "customer_id","segment_at_t0","n_completed",
    "n_contracts","order_cm_m","acquisition_cost_m",
    "onboarding_m","cm90_after_all_costs_m"
]])
~~~

Nếu thật sự có khách **0 completed orders**, `LEFT JOIN` và giữ một dòng/customer vẫn đưa khách đó vào denominator. Điều này rất quan trọng với **customer acquisition economics**: không chỉ phân tích những khách đã mua/thuê thành công.

### 11.3. Contract summary: gắn completed orders theo contract

~~~python
contract_orders = completed.loc[
    completed["contract_id"].notna()
].copy()

order_by_contract = (
    contract_orders.groupby("contract_id",as_index=False)
    .agg(
        n_completed=("order_id","nunique"),
        revenue_m=("net_revenue_m","sum"),
        direct_m=("direct_cost_m","sum"),
        service_m=("service_cost_m","sum"),
        order_cm_m=("order_cm_m","sum"),
    )
)

contract_result = contracts.merge(
    order_by_contract,
    on="contract_id",how="left",validate="one_to_one",
)

# Complete contract dimension, with no completed order if
# necessary. Missing ledger costs remain a separate QA issue.
cols = [
    "n_completed","revenue_m",
    "direct_m","service_m","order_cm_m"
]
contract_result[cols] = contract_result[cols].fillna(0)

contract_result["cm_after_onboarding_m"] = (
    contract_result["order_cm_m"]
    - contract_result["onboarding_cost_m"]
)

contract_result = contract_result.sort_values("contract_id")

assert np.allclose(
    contract_result["cm_after_onboarding_m"].to_numpy(),
    [240.,70.,310.,400.]
)
assert np.isclose(
    contract_result["order_cm_m"].sum(),1350
)
assert np.isclose(
    contract_result["onboarding_cost_m"].sum(),330
)
assert np.isclose(
    contract_result["cm_after_onboarding_m"].sum(),1020
)

print(contract_result[[
    "contract_id","customer_id","n_completed",
    "order_cm_m","onboarding_cost_m",
    "cm_after_onboarding_m"
]])
~~~

### 11.4. Reconcile ba cấp trước khi công bố

~~~python
retail_cm = customer_result.loc[
    customer_result["segment_at_t0"].eq("Retail"),
    "cm90_after_all_costs_m"
].sum()

business_cm = customer_result.loc[
    customer_result["segment_at_t0"].eq("Business"),
    "cm90_after_all_costs_m"
].sum()

assert np.isclose(retail_cm,135)
assert np.isclose(business_cm,620)
assert np.isclose(retail_cm+business_cm,755)

# Contract before customer CAC:
assert np.isclose(
    contract_result["cm_after_onboarding_m"].sum()
    - customers.loc[
        customers["segment_at_t0"].eq("Business"),
        "acquisition_cost_m"
    ].sum(),
    business_cm,
)

# Base order CM minus each independent cost pool once.
assert np.isclose(
    completed["order_cm_m"].sum()
    - customers["acquisition_cost_m"].sum()
    - contracts["onboarding_cost_m"].sum(),
    customer_result["cm90_after_all_costs_m"].sum()
)

print("ORDER_CUSTOMER_CONTRACT_RECONCILIATION=PASS")
~~~

Điểm kỹ thuật then chốt: giữ **customer là một dòng** trong `customer_result`, **contract là một dòng** trong `contract_result`, **order là một dòng** trong `completed`. Không ghép ngược ba bảng chi tiết vào một fact rồi cộng các khoản tiền có grain cao hơn.


## 12. Join fan-out: đúng khóa vẫn có thể sai số tiền

Khi làm việc với **one-to-many relationships**, một phép join **hợp lệ về khóa** vẫn có thể tạo ra nhiều dòng hơn grain mong đợi. Hãy xem ba lỗi khác nhau.

### 12.1. Lỗi A — Acquisition cost bị nhân theo order

Nếu thực hiện:

~~~python
wrong_customer_join = completed.merge(
    customers[["customer_id","acquisition_cost_m"]],
    on="customer_id",
    how="left",
    validate="many_to_one",
)

wrong_acquisition_total = (
    wrong_customer_join["acquisition_cost_m"].sum()
)

assert np.isclose(wrong_acquisition_total,1160)
assert np.isclose(customers["acquisition_cost_m"].sum(),550)

print("WRONG duplicated CAC:",wrong_acquisition_total)
print("TRUE customer CAC:",customers["acquisition_cost_m"].sum())
~~~

Tại sao **1.160**?

| Customer | CAC thật | Completed orders | CAC bị SUM sau join |
| --- | ---: | ---: | ---: |
| C01 | 50 | 2 | 100 |
| C02 | 40 | 2 | 80 |
| C03 | 60 | 1 | 60 |
| C04 | 120 | 3 | 360 |
| C05 | 130 | 2 | 260 |
| C06 | 150 | 2 | 300 |
| **Tổng** | **550** | **12** | **1.160** |

`validate="many_to_one"` chứng minh phép join khớp **many orders → one customer**; nó **không bảo đảm** rằng cộng CAC sau join là hợp lệ. Đây là khác biệt giữa **referential integrity** và **metric grain correctness**.

**Cách đúng:** tính CAC từ **bảng Customers ở customer grain**; nếu cần báo margin/customer, tổng hợp order CM lên customer trước khi join acquisition cost.

### 12.2. Lỗi B — Onboarding cost bị nhân theo số order của contract

~~~python
wrong_contract_join = completed.loc[
    completed["contract_id"].notna()
].merge(
    contracts[["contract_id","onboarding_cost_m"]],
    on="contract_id",
    how="left",
    validate="many_to_one",
)

wrong_onboarding_total = (
    wrong_contract_join["onboarding_cost_m"].sum()
)

assert np.isclose(wrong_onboarding_total,580)
assert np.isclose(contracts["onboarding_cost_m"].sum(),330)

print("WRONG duplicated onboarding:",wrong_onboarding_total)
print("TRUE contract onboarding:",contracts["onboarding_cost_m"].sum())
~~~

Lý do:

\[
K01:60\times2=120,\quad K02:80\times1=80,
\]

\[
K03:90\times2=180,\quad K04:100\times2=200.
\]

Tổng sai = **580 triệu**, thay vì **330 triệu VND**.

**Cách đúng:** tính onboarding trong bảng Contracts **một lần/contract**. Nếu cần đưa xuống order, phải thực hiện **allocation** với tổng phân bổ mỗi contract bằng đúng onboarding cost gốc.

### 12.3. Lỗi C — Nối Orders với Contracts chỉ bằng customer_id

C04 có **3 completed orders** và **2 contracts**. Nếu:

~~~python
business_orders = completed.loc[
    completed["customer_id"].isin(["C04","C05","C06"])
].copy()

wrong_many_to_many = business_orders.merge(
    contracts[["customer_id","contract_id"]],
    on="customer_id",
    how="left",
    suffixes=("_order","_any"),
)

assert len(business_orders)==7
assert len(wrong_many_to_many)==10
assert np.isclose(
    business_orders["net_revenue_m"].sum(),2700
)
assert np.isclose(
    wrong_many_to_many["net_revenue_m"].sum(),3600
)

print("Rows before/after:",7,len(wrong_many_to_many))
print("Wrong business revenue:",
      wrong_many_to_many["net_revenue_m"].sum())
~~~

C04 bị biến từ **3 orders thành 6 rows** khi ghép cả hai contracts của customer; Business revenue bị nhân **900 triệu** thành tổng **3.600** thay vì **2.700 triệu**.

**Nếu cần join order với contract, sử dụng `orders.contract_id = contracts.contract_id`, đồng thời xác minh customer owner**. Không chỉ join theo customer_id khi một khách có nhiều contracts.

### 12.4. Grain-aware reconciliation checklist

Trước khi chấp nhận kết quả:

1. So số dòng và distinct keys **trước/sau join**.
2. Dùng `validate` tương ứng với expected cardinality, nhưng **không xem đó là đủ**.
3. Đối soát tổng tiền trên **bảng nguồn đúng grain**, không chỉ trên fact sau join.
4. Kiểm tra có khoản chi nào phát sinh ở cấp cao hơn nhưng bị nhân ra nhiều dòng không.
5. Với SCD/account/contract versions, lấy **bản hiệu lực** tại transaction time.
6. Chốt quy tắc record dedup, refund adjustment và currency.
7. Nếu phải phân bổ cost, ghi rõ driver và chứng minh **conservation of total**.

## 13. Phân bổ chi phí xuống grain nhỏ hơn: khi nào, bằng cách nào?

Có những quyết định đòi hỏi xem “fully allocated contribution” của order hoặc contract, ví dụ chọn gia hạn hợp đồng nào. Phân bổ cost có thể hữu ích nhưng **không làm một khoản chi customer-level tự trở thành chi phí phát sinh mỗi order**.

### 13.1. Nguyên tắc conservation

Với customer \(c\) có các contract \(k\):

\[
\boxed{
\sum_{k:\ owner(k)=c}
AllocatedCAC_{ck}
=
CAC_c.
}
\]

Nếu phân bổ onboarding của contract \(k\) xuống các orders:

\[
\boxed{
\sum_{i:\ contract(i)=k}
AllocatedOnboarding_{ki}
=
Onboarding_k.
}
\]

Nếu 0 completed orders, không thể chia theo completed-order count; cần driver khác hoặc **giữ cost unallocated**. Không tự chia cho 0.

### 13.2. Kịch bản CAC của C04

C04 có:

- CAC **120 triệu**.
- Hai contracts K01, K02.
- Contract revenue tương ứng **600 và 300 triệu**.

**Driver A — chia đều contract:**

\[
CAC_{K01}=120/2=60,\quad CAC_{K02}=60.
\]

**Driver B — theo revenue:**

\[
CAC_{K01}=120\times600/900=80,
\]

\[
CAC_{K02}=120\times300/900=40.
\]

Contract margin của K01/K02 sau allocation là **180/10** theo driver A, **160/30** theo driver B. Tổng hai contracts sau CAC luôn:

\[
240+70-120=\boxed{190\text{ triệu VND}},
\]

khớp **C04 customer CM90**.

### 13.3. Python: hai phương pháp phân bổ, một tổng kết quả

~~~python
import numpy as np

allocation = contract_result[[
    "contract_id","customer_id",
    "revenue_m","cm_after_onboarding_m"
]].copy()

n_contracts_per_customer = (
    contracts.groupby("customer_id")["contract_id"].nunique()
)
acq_per_customer = customers.set_index(
    "customer_id"
)["acquisition_cost_m"]

allocation["customer_cac_m"] = (
    allocation["customer_id"].map(acq_per_customer)
)
allocation["n_customer_contracts"] = (
    allocation["customer_id"].map(n_contracts_per_customer)
)

allocation["cac_equal_m"] = (
    allocation["customer_cac_m"]
    / allocation["n_customer_contracts"]
)

revenue_per_customer = (
    allocation.groupby("customer_id")["revenue_m"].transform("sum")
)

# This driver requires positive customer contract revenue.
assert (revenue_per_customer>0).all()

allocation["cac_by_revenue_m"] = (
    allocation["customer_cac_m"]
    * allocation["revenue_m"]/revenue_per_customer
)

allocation["cm_equal_alloc_m"] = (
    allocation["cm_after_onboarding_m"]
    - allocation["cac_equal_m"]
)

allocation["cm_revenue_alloc_m"] = (
    allocation["cm_after_onboarding_m"]
    - allocation["cac_by_revenue_m"]
)

allocation = allocation.sort_values("contract_id")

assert np.allclose(
    allocation["cac_equal_m"].to_numpy(),
    [60.,60.,130.,150.]
)
assert np.allclose(
    allocation["cac_by_revenue_m"].to_numpy(),
    [80.,40.,130.,150.]
)
assert np.allclose(
    allocation["cm_equal_alloc_m"].to_numpy(),
    [180.,10.,180.,250.]
)
assert np.allclose(
    allocation["cm_revenue_alloc_m"].to_numpy(),
    [160.,30.,180.,250.]
)
assert np.isclose(allocation["cac_equal_m"].sum(),400)
assert np.isclose(allocation["cac_by_revenue_m"].sum(),400)
assert np.isclose(allocation["cm_equal_alloc_m"].sum(),620)
assert np.isclose(allocation["cm_revenue_alloc_m"].sum(),620)

print(allocation)
~~~

### 13.4. Một điểm cần tránh khi phân bổ theo doanh thu

Revenue-based allocation dùng một biến xảy ra **sau acquisition**. Nó có thể hợp lý cho **báo cáo hạch toán phân bổ nội bộ**, nhưng có thể không phù hợp để so **hiệu quả thu hút của contract tại thời điểm quyết định**: revenue tương lai chưa biết, phụ thuộc vào nhiều can thiệp và có thể bằng 0.

Muốn ra quyết định tại t0, dùng thông tin có sẵn tại t0 hoặc công bố rằng đây là **ex-post cost allocation**. Nếu mục tiêu là **incremental decision**, ưu tiên xem cost có **thực sự tránh được/tăng thêm** khi giữ hoặc loại contract, thay vì chọn driver sao cho kết quả nhìn đẹp.

### 13.5. Phân bổ vào order có làm margin/order “thật hơn” không?

Nếu đưa customer CAC và contract onboarding xuống order:

- Được: tạo một **fully allocated unit view** để báo trách nhiệm cost theo policy.
- Không được: tuyên bố mỗi order **gây ra** chính xác phần CAC được phân bổ.
- Không được: cộng allocated order margin và original customer/contract cost thêm lần nữa.
- Cần: giữ cả **direct/variable contribution** và **allocated contribution**, giải thích driver, sensitivity.

Một KPI order-level fully allocated thường **không phù hợp** để quyết định có chấp nhận **một order biên** hay không, nếu CAC/onboarding đã là sunk costs đối với order đó.

## 14. Tổng, tỷ lệ và mẫu số: những thứ dễ bị tráo đổi

### 14.1. Ratio of sums khác mean of ratios

Margin rate của toàn bộ completed orders:

\[
\frac{\sum_i (V_i-D_i-S_i)}{\sum_i V_i}
=\frac{1635}{3300}\approx49{,}55\%.
\]

Nếu lấy \(\frac1{12}\sum_i CM_i/V_i\), mỗi order có **trọng số bằng nhau**, dù order 50 triệu và 600 triệu có doanh thu rất khác. Đó là **trung bình tỷ lệ margin/order**, không phải tổng margin chia tổng revenue.

Tương tự, nếu có 3 khách mỗi người có 1/2/10 orders, trung bình margin/customer có ý nghĩa khác trung bình margin/order. Cả hai có thể đúng, nhưng phải dùng **mẫu số phù hợp với estimand**.

### 14.2. Số customer và số contract không thể suy từ số order

Trong dữ liệu:

\[
\mathrm{CompletedOrders}=12,\quad
\mathrm{Customers}=6,\quad
\mathrm{Contracts}=4.
\]

Có **3 customers Business** và **4 contracts Business**, do C04 có hai. Nếu dùng `COUNT(DISTINCT contract_id)` làm số Business customers, KPI acquisition/customer sẽ thấp giả.

### 14.3. Tỷ lệ hủy theo order và theo customer

- **Order cancellation rate:** \(2/14=14,29\%\).
- **Customers có ≥1 cancelled order:** C01 và C05 → \(2/6=33,33\%\).

Đây là **hai tỷ lệ khác nhau**. Không bảo “33,33% orders hủy”, cũng không bảo “14,29% customers hủy”.

Nếu một chương trình đổi UX làm **số order/customer** tăng, tỷ lệ hủy/order và tỷ lệ customer có hủy **có thể đi khác hướng**; điều đó không tự là mâu thuẫn.

### 14.4. Contract renewal là một KPI khác với customer retention

Một customer C04 có K01 và K02. Nếu K01 hết hạn không gia hạn nhưng K02 tiếp tục, có thể:

- Contract renewal rate giảm.
- Customer vẫn active.
- Customer revenue và margin vẫn dương.

Muốn đo churn, cần định nghĩa **entity** và **event**:

- Churn/customer: mất quan hệ khách.
- Churn/contract: một agreement không còn hiệu lực hoặc không gia hạn.
- Churn/revenue: giá trị recurring revenue mất đi, sau adjustments.

Không gán contract churn trực tiếp cho customer churn.

## 15. Cohort, maturity và survivorship: quyết định denominator tại t0

### 15.1. Nếu chỉ lấy người đã mua, mẫu số acquisition sẽ sai

Một **tình huống độc lập**, không cộng vào bộ sáu khách: 100 customers mới được thu hút, 70 có completed orders trong D90, 30 không có.

Nếu acquisition cost là 1.000 triệu VND:

\[
CAC/customer=\frac{1000}{100}=10\text{ triệu}.
\]

Nếu chỉ lấy 70 customers đã completed orders:

\[
\frac{1000}{70}\approx14{,}29\text{ triệu}
\]

là **cost per new transacting customer**, KPI khác. Nếu chỉ lấy margin của 70 rồi nói “tất cả customers có profit” là **survivorship/selection bias**, vì 30 người còn lại vẫn có thể đã tốn acquisition và onboarding.

### 15.2. Cửa sổ 90 ngày phải đủ trưởng thành

Trong bài, tất cả customers có t0 01/07, được quan sát tới hết D89 tại snapshot 05/10. Khi so cohort tháng 7 với cohort tháng 9 ở snapshot 01/10, cohort tháng 9 **chưa đủ D90**.

Không gán phần revenue và margin **chưa xảy ra** thành 0 rồi kết luận tháng 9 yếu hơn. Cần:

- Cùng follow-up window (ví dụ D0–D29 đã mature cho tất cả).
- Hoặc mô hình xử lý censoring/forecast, tách quan sát và dự báo.
- Thống kê **mature customers/contracts/orders** và độ trễ ghi sổ.
- Kiểm tra refund/chargeback lag trước khi freeze financial snapshot.

### 15.3. Tránh phân khúc hậu kết quả

Nếu gọi “high-value customer” là **top 20% khách có CM90 đã quan sát**, rồi so CM90 của high vs low, chênh lệch gần như là **định nghĩa nhóm**.

Khi quyết định acquisition tại t0, segment và feature phải có sẵn **trước outcome**. Có thể dùng phân khúc ex-post cho mô tả nhưng ghi rõ **không phù hợp để khẳng định tác động hay dự báo t0 nếu có leakage**.

### 15.4. Thời điểm hợp đồng và thời điểm sử dụng

Nếu contract signed trước/đầu cohort nhưng completed orders xảy ra sau, phải xác định:

- Onboarding cost hạch toán lúc nào?
- Có phân bổ theo contract term hay trừ đủ trong cohort như mô phỏng?
- Hợp đồng có orders nằm ngoài 90 ngày không?
- Nếu một contract kéo dài nhiều kỳ, chi phí setup có tạo lợi ích tương lai?
- Nếu contract được renew/revised, hợp đồng mới hay version cũ?

Không ép một hợp đồng 24 tháng phải được “hoàn vốn” trong 90 ngày mà không ghi rõ đó là một **horizon-specific diagnostic**, không phải lifetime contract value.

## 16. Đưa ra quyết định: đơn vị nào chịu tác động?

### 16.1. Tối ưu phí giao dịch

Giả sử muốn giảm service cost mỗi completed order. **Order grain** trả lời:

- Order type nào có service cost/revenue cao?
- Chi phí thực hiện có phải biến phí theo từng order?
- Nếu giảm khoản này có ảnh hưởng tỷ lệ hủy hoặc chất lượng?

Tuy nhiên chính sách thay đổi có thể làm customers **đặt nhiều/ít orders hơn**. Kết quả tổng của customer vẫn cần theo dõi.

### 16.2. Quyết định chi acquisition

Khách C03 có order CM **+30** nhưng sau CAC **−30** trong D90. Không thể kết luận “dừng mọi hoạt động nhắm khách giống C03” từ một khách giả lập, nhưng ví dụ cho thấy **đơn hàng dương không đủ để đánh giá acquisition**.

Decision unit hợp lý: **customer-at-acquisition**, denominator gồm mọi customer đủ điều kiện. Cần tính thêm:

- CAC/customer theo nguồn và cohort.
- Tổng contribution/customer trên thời gian đủ dài.
- Repeat booking/retention.
- Customer onboarding và support ngoài từng order.
- Variance/risk và phân khúc pre-treatment.
- Incremental acquisition thay vì chỉ attributed acquisition.

### 16.3. Quyết định về hợp đồng

Contract K02 có CM sau onboarding **70 triệu**, sau CAC chia đều là **10 triệu**, sau CAC phân bổ theo revenue là **30 triệu**. Đây không phải “ba lợi nhuận thật khác nhau”; hai con số sau thể hiện **chính sách phân bổ CAC**.

Nếu xét gia hạn K02, đừng mặc định phải “trừ CAC của C04 lại một lần” vì khoản acquisition ban đầu có thể đã phát sinh **trước quyết định gia hạn**. Cần tập trung:

- Revenue, direct/service costs **tăng thêm nếu gia hạn**.
- Chi phí gia hạn/đàm phán/tuân thủ thực sự phát sinh.
- Capacity và cross-contract effects.
- Điều kiện chấm dứt, SLA, penalty và cashflow.
- Giá trị quan hệ C04 nếu bỏ K02 ảnh hưởng K01.

### 16.4. Chọn KPI primary trước khi chạy phân tích

Một khung ra quyết định:

| Quyết định | Randomization/decision unit | Primary KPI thích hợp | Guardrails |
| --- | --- | --- | --- |
| Thay cách đóng gói/giá của từng order | Order nếu interference được kiểm soát; có thể cần customer | Contribution/order đủ điều kiện | Cancellations, customer outcomes, công bằng giá |
| Đổi acquisition channel | Customer/prospect tại thời điểm đủ điều kiện | Incremental CM/customer hoặc incremental customers | CAC, retention, fraud, privacy |
| Cải tiến onboarding contract | Contract nếu có thể tách độc lập; nhiều contract cùng customer cần clustering | CM/contract và time-to-first-value | SLA, quality, customer-wide CM |
| Đổi chương trình giữ chân khách | Customer/account | Total CM/customer randomized | Churn, complaints, incentives, long-term harms |
| Mở rộng nhóm business có nhiều hợp đồng | Customer + contract hierarchy | CM/customer + contract economics | Concentration, capacity, renewals |

**Đơn vị randomization và đơn vị phân tích phải được khớp hoặc sai số phải xử lý clustering**, không coi 10 orders của một customer là 10 khách độc lập.

## 17. Ví dụ thử nghiệm độc lập: lợi nhuận trên khách tăng nhưng trên đơn giảm

**Đây là tình huống riêng, không cộng vào 6 customers/14 orders.**

Giả sử một chương trình được **phân bổ ngẫu nhiên ở customer grain**, mỗi arm có 100 customers đủ điều kiện được chọn trước:

| Metric | Control | Treatment |
| --- | ---: | ---: |
| Customers randomized | **100** | **100** |
| Completed orders trong kỳ | **120** | **150** |
| Order contribution trước chi phí chương trình | **420 triệu** | **480 triệu** |
| Chi phí chương trình tăng thêm | **0 triệu** | **40 triệu** |
| Net contribution sau chương trình | **420 triệu** | **440 triệu** |

### 17.1. Tính theo customer — đúng decision unit

\[
CM/customer_{Control}=420/100=4{,}20\text{ triệu}.
\]

\[
CM/customer_{Treatment}=(480-40)/100=4{,}40\text{ triệu}.
\]

\[
\boxed{\Delta CM/customer=4{,}40-4{,}20=+0{,}20\text{ triệu}.}
\]

Theo điểm ước lượng, program tăng contribution **0,20 triệu VND/customer được phân bổ** trong cửa sổ minh họa. Để công bố tác động, cần xác minh randomization, nguồn outcome, thời gian theo dõi và **uncertainty** từ dữ liệu cấp customer.

### 17.2. Nếu nhìn completed order, thứ hạng đảo

\[
CM/order_{Control}=420/120=3{,}50\text{ triệu}.
\]

\[
CM/order_{Treatment}=(480-40)/150\approx2{,}93\text{ triệu}.
\]

Treatment có **net contribution/order thấp hơn**, nhưng **net contribution/customer cao hơn**, do số orders/customer tăng.

Không mâu thuẫn: per-order và per-customer là **hai estimands khác nhau**. Nếu treatment ảnh hưởng **số orders**, phân tích chỉ những orders xảy ra sau treatment cũng là conditioning on a **post-treatment outcome**. Không được tự nói chương trình “gây hại” chỉ từ per-order metric.

### 17.3. Cần chú ý uncertainty và customer dependence

Số tổng trên chỉ cho phép kiểm tra số học; chưa có phân phối contribution/customer nên không thể tính đúng SE hay CI. Với trial thật cần:

- Giữ **intention-to-treat** gồm mọi customers được randomize.
- Attribution chi phí chương trình tới cả arm, không chỉ người thực sự dùng voucher.
- Randomization balance và sample ratio checks.
- **SE/CI theo customer**, kể cả nếu thu thập orders ở cấp thấp hơn.
- Guardrails cancellations, complaints, retention và margin dài hạn.
- Không nhầm tăng số đơn ngắn hạn do trợ giá với giá trị ròng bền vững.

### 17.4. Python xác minh hai mẫu số

~~~python
import numpy as np

control_customers=100
test_customers=100
control_orders=120
test_orders=150

control_cm_before_program_m=420.0
test_cm_before_program_m=480.0
test_program_spend_m=40.0

control_net_m=control_cm_before_program_m
test_net_m=test_cm_before_program_m-test_program_spend_m

uplift_customer_m = (
    test_net_m/test_customers
    - control_net_m/control_customers
)
delta_order_m = (
    test_net_m/test_orders
    - control_net_m/control_orders
)

assert np.isclose(control_net_m,420)
assert np.isclose(test_net_m,440)
assert np.isclose(uplift_customer_m,0.2)
assert np.isclose(delta_order_m,440/150-420/120)
assert delta_order_m<0

print("Net CM/customer uplift:",uplift_customer_m)
print("Net CM/order delta:",delta_order_m)
~~~

**Không gọi đây là kết quả A/B đáng tin đã được chứng minh**, vì các tổng được chọn giả lập và không có dữ liệu phân tán/kiểm định. Nó chỉ minh họa sự cần thiết phải chọn đúng unit trước khi tối ưu.

## 18. SQL PostgreSQL: chọn đúng grain trước khi nối chi phí

Các bảng sau là **schema giả định**, không phải tên bảng đã xác minh trong sản phẩm thật:

- `analytics.customers(customer_id,segment_at_t0,acquired_at,acquisition_cost_m)`: một dòng/customer của cohort.
- `analytics.contracts(contract_id,customer_id,signed_at,onboarding_cost_m)`: một dòng/contract.
- `analytics.orders(order_id,customer_id,contract_id,order_at,status,net_revenue_m,direct_cost_m,service_cost_m)`: một dòng/order sau dedup nghiệp vụ.
- Nếu có nhiều phiên bản trạng thái hoặc refund adjustments, phải **chuẩn hóa source-of-truth** trước khi áp các query dưới.

### 18.1. SQL sai vì cost pool được join ở cấp order rồi cộng

~~~sql
-- MINH HỌA SAI, KHÔNG dùng cho báo cáo tài chính.
SELECT
    SUM(c.acquisition_cost_m) AS wrong_acquisition_cost
FROM analytics.orders AS o
JOIN analytics.customers AS c
  ON c.customer_id = o.customer_id
WHERE o.status='completed'
  AND o.order_at >=
    TIMESTAMPTZ '2026-07-01 00:00:00+00'
  AND o.order_at <
    TIMESTAMPTZ '2026-09-29 00:00:00+00';
~~~

Với dữ liệu chính, số sai là **1.160 triệu** thay vì **550 triệu VND**. Đây là lỗi grain ngay cả khi database xác nhận `customers.customer_id` unique.

### 18.2. SQL đúng: order → customer, hợp đồng → customer, rồi mới nối

~~~sql
-- PostgreSQL minh họa; nguồn đã được dedup và
-- các cost fields đã đối soát đầy đủ ở grain riêng.
WITH cohort AS (
    SELECT
        customer_id, segment_at_t0,
        acquired_at, acquisition_cost_m
    FROM analytics.customers
    WHERE acquired_at >=
        TIMESTAMPTZ '2026-07-01 00:00:00+00'
      AND acquired_at <
        TIMESTAMPTZ '2026-07-02 00:00:00+00'
),
orders_in_window AS (
    SELECT
        o.order_id,o.customer_id,o.contract_id,
        o.status,o.net_revenue_m,o.direct_cost_m,
        o.service_cost_m
    FROM analytics.orders AS o
    JOIN cohort AS c
      ON c.customer_id=o.customer_id
    WHERE o.order_at>=c.acquired_at
      AND o.order_at<c.acquired_at + INTERVAL '90 days'
),
order_customer AS (
    SELECT
        customer_id,
        COUNT(*) FILTER (WHERE status='completed')
            AS completed_orders,
        COUNT(*) FILTER (WHERE status='cancelled')
            AS cancelled_orders,
        SUM(CASE WHEN status='completed'
                 THEN net_revenue_m ELSE 0 END) AS revenue_m,
        SUM(CASE WHEN status='completed'
                 THEN direct_cost_m ELSE 0 END) AS direct_m,
        SUM(CASE WHEN status='completed'
                 THEN service_cost_m ELSE 0 END) AS service_m
    FROM orders_in_window
    GROUP BY customer_id
),
contract_customer AS (
    SELECT
        k.customer_id,
        COUNT(*) AS n_contracts,
        SUM(k.onboarding_cost_m) AS onboarding_m
    FROM analytics.contracts AS k
    JOIN cohort AS c ON c.customer_id=k.customer_id
    WHERE k.signed_at >= c.acquired_at
      AND k.signed_at < c.acquired_at + INTERVAL '90 days'
    GROUP BY k.customer_id
),
customer_finance AS (
    SELECT
        c.customer_id,c.segment_at_t0,
        COALESCE(o.completed_orders,0) AS completed_orders,
        COALESCE(o.cancelled_orders,0) AS cancelled_orders,
        COALESCE(o.revenue_m,0) AS revenue_m,
        COALESCE(o.direct_m,0) AS direct_m,
        COALESCE(o.service_m,0) AS service_m,
        c.acquisition_cost_m,
        COALESCE(k.onboarding_m,0) AS onboarding_m,
        (
            COALESCE(o.revenue_m,0)
            -COALESCE(o.direct_m,0)
            -COALESCE(o.service_m,0)
            -c.acquisition_cost_m
            -COALESCE(k.onboarding_m,0)
        ) AS customer_cm90_m
    FROM cohort AS c
    LEFT JOIN order_customer AS o
      ON c.customer_id=o.customer_id
    LEFT JOIN contract_customer AS k
      ON c.customer_id=k.customer_id
)
SELECT
    segment_at_t0,
    COUNT(*) AS customers,
    SUM(completed_orders) AS completed_orders,
    SUM(cancelled_orders) AS cancelled_orders,
    SUM(revenue_m) AS revenue_m,
    SUM(direct_m) AS direct_m,
    SUM(service_m) AS service_m,
    SUM(acquisition_cost_m) AS acquisition_m,
    SUM(onboarding_m) AS onboarding_m,
    SUM(customer_cm90_m) AS customer_cm90_m,
    AVG(customer_cm90_m) AS cm90_per_customer_m
FROM customer_finance
GROUP BY segment_at_t0
ORDER BY segment_at_t0;
~~~

Kỳ vọng:

| Segment | Customers | Completed | Cancelled | Revenue | Direct | Service | Acquisition | Onboarding | CM90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Retail | 3 | 5 | 1 | 600 | 250 | 65 | 150 | 0 | **135** |
| Business | 3 | 7 | 1 | 2.700 | 1.080 | 270 | 400 | 330 | **620** |
| **Tổng** | **6** | **12** | **2** | **3.300** | **1.330** | **335** | **550** | **330** | **755** |

**Giới hạn của query production minh họa:**

1. Hai đơn cancel trong ví dụ có **chi phí còn lại bằng 0**. Nếu canceled orders thật có costs, phải đưa costs vào customer CM theo policy, không bỏ vì `status<>'completed'`.
2. `COALESCE` chỉ hợp lệ khi thiếu row đồng nghĩa **không có hoạt động**, không phải **missing ledger records**. Thiếu ghi nhận phải báo MissingCost, không gán cost=0.
3. Contract signed-in-window phải được xác định đúng scope; nếu onboarding cost của contract signed trước t0 nhưng phục vụ cohort, cách lọc có thể cần sửa.
4. Nếu một contract được ký với nhiều account/legal owners, quan hệ và allocation không còn đơn giản one-to-many.
5. Nếu amount là GMV hoặc chưa trừ refund, không được gọi `net_revenue_m`.
6. Customer t0 cohort phải được dedup, và orders phải **một dòng/order** trước SUM.
7. Không dùng query này như báo cáo doanh thu tài chính theo **accounting month**.

### 18.3. SQL cho contract view trước CAC

~~~sql
WITH completed_order_by_contract AS (
    SELECT
        contract_id,
        COUNT(*) AS completed_orders,
        SUM(net_revenue_m) AS revenue_m,
        SUM(direct_cost_m) AS direct_m,
        SUM(service_cost_m) AS service_m
    FROM analytics.orders
    WHERE status='completed'
      AND contract_id IS NOT NULL
      AND order_at >=
        TIMESTAMPTZ '2026-07-01 00:00:00+00'
      AND order_at <
        TIMESTAMPTZ '2026-09-29 00:00:00+00'
    GROUP BY contract_id
)
SELECT
    k.contract_id,
    k.customer_id,
    COALESCE(o.completed_orders,0) AS completed_orders,
    COALESCE(o.revenue_m,0) AS revenue_m,
    COALESCE(o.direct_m,0) AS direct_m,
    COALESCE(o.service_m,0) AS service_m,
    k.onboarding_cost_m,
    (
        COALESCE(o.revenue_m,0)
        -COALESCE(o.direct_m,0)
        -COALESCE(o.service_m,0)
        -k.onboarding_cost_m
    ) AS cm_after_onboarding_m
FROM analytics.contracts AS k
LEFT JOIN completed_order_by_contract AS o
  ON o.contract_id=k.contract_id
WHERE k.signed_at >=
    TIMESTAMPTZ '2026-07-01 00:00:00+00'
  AND k.signed_at <
    TIMESTAMPTZ '2026-09-29 00:00:00+00'
ORDER BY k.contract_id;
~~~

Kết quả mong đợi K01/K02/K03/K04: **240/70/310/400 triệu VND**, tổng **1.020**. Query không phân bổ customer CAC vào contract; nếu muốn fully allocated, làm bước allocation riêng có reconciliation.

### 18.4. SQL QA khóa và tính nhất quán chủ sở hữu

~~~sql
-- Duplicate customer dimension.
SELECT customer_id,COUNT(*) AS n
FROM analytics.customers
GROUP BY customer_id
HAVING COUNT(*)>1;

-- Duplicate contract dimension.
SELECT contract_id,COUNT(*) AS n
FROM analytics.contracts
GROUP BY contract_id
HAVING COUNT(*)>1;

-- Duplicate order fact.
SELECT order_id,COUNT(*) AS n
FROM analytics.orders
GROUP BY order_id
HAVING COUNT(*)>1;

-- Order có contract nhưng owner của contract khác order.
SELECT o.order_id,o.customer_id AS order_customer,
       k.customer_id AS contract_customer
FROM analytics.orders AS o
LEFT JOIN analytics.contracts AS k
  ON k.contract_id=o.contract_id
WHERE o.contract_id IS NOT NULL
  AND (
      k.contract_id IS NULL
      OR k.customer_id IS DISTINCT FROM o.customer_id
  );
~~~

**Phân tích không thể vá dữ liệu phát sinh lỗi bằng cách dùng `DISTINCT(amount)`**. Hai orders khác nhau có thể cùng tiền. Cần identity/order_id, chính sách trạng thái và adjustment ledger đúng.

## 19. Base R: tái tạo dữ liệu và đối soát ba grain

Bộ mã **base R**, không cần Python hoặc file. Các số giống dữ liệu mục 4, chỉ thứ tự in dòng có thể khác.

### 19.1. Dựng Customers, Contracts và Orders

~~~r
t0 <- as.POSIXct("2026-07-01 00:00:00",tz="UTC")

customers <- data.frame(
  customer_id=sprintf("C%02d",1:6),
  segment_at_t0=c(
    rep("Retail",3),rep("Business",3)
  ),
  acquisition_cost_m=c(50,40,60,120,130,150),
  stringsAsFactors=FALSE
)
customers$acquired_at <- rep(t0,6)

contracts <- data.frame(
  contract_id=sprintf("K%02d",1:4),
  customer_id=c("C04","C04","C05","C06"),
  onboarding_cost_m=c(60,80,90,100),
  stringsAsFactors=FALSE
)
contracts$signed_at <- rep(t0+2*86400,4)

orders <- data.frame(
  order_id=sprintf("O%02d",1:14),
  customer_id=c(
    "C01","C01","C02","C02","C03",
    "C04","C04","C04","C05","C05",
    "C06","C06","C01","C05"
  ),
  contract_id=c(
    NA_character_,NA_character_,NA_character_,
    NA_character_,NA_character_,
    "K01","K01","K02","K03","K03",
    "K04","K04",NA_character_,"K03"
  ),
  day_offset=c(
    5L,20L,12L,29L,50L,10L,30L,40L,
    12L,47L,19L,60L,22L,70L
  ),
  status=c(rep("completed",12),rep("cancelled",2)),
  net_revenue_m=c(
    100,200,150,50,100,400,200,300,500,300,600,400,0,0
  ),
  direct_cost_m=c(
    30,80,60,20,60,160,80,120,200,120,240,160,0,0
  ),
  service_cost_m=c(
    10,20,15,10,10,40,20,30,50,30,60,40,0,0
  ),
  stringsAsFactors=FALSE
)
orders$order_at <- t0+orders$day_offset*86400

stopifnot(
  nrow(customers)==6,
  nrow(contracts)==4,
  nrow(orders)==14,
  !anyDuplicated(customers$customer_id),
  !anyDuplicated(contracts$contract_id),
  !anyDuplicated(orders$order_id),
  all(orders$customer_id %in% customers$customer_id)
)

# Contract owner must match order owner.
with_k <- orders[!is.na(orders$contract_id),]
k_idx <- match(with_k$contract_id,contracts$contract_id)

stopifnot(
  !anyNA(k_idx),
  all(with_k$customer_id==contracts$customer_id[k_idx])
)

print(table(orders$status))
~~~

### 19.2. Order margin và customer contribution

~~~r
completed <- orders[orders$status=="completed",]
completed$order_cm_m <- (
  completed$net_revenue_m
  -completed$direct_cost_m
  -completed$service_cost_m
)

stopifnot(
  nrow(completed)==12,
  isTRUE(all.equal(sum(completed$net_revenue_m),3300)),
  isTRUE(all.equal(sum(completed$direct_cost_m),1330)),
  isTRUE(all.equal(sum(completed$service_cost_m),335)),
  isTRUE(all.equal(sum(completed$order_cm_m),1635))
)

money_cols <- c(
  "net_revenue_m","direct_cost_m",
  "service_cost_m","order_cm_m"
)

order_by_customer <- aggregate(
  completed[,money_cols],
  by=list(customer_id=completed$customer_id),
  FUN=sum
)

onboarding_by_customer <- aggregate(
  onboarding_cost_m~customer_id,
  data=contracts,FUN=sum
)

customer_fin <- merge(
  customers,order_by_customer,
  by="customer_id",all.x=TRUE,sort=FALSE
)
customer_fin <- merge(
  customer_fin,onboarding_by_customer,
  by="customer_id",all.x=TRUE,sort=FALSE
)

# NA here means no matching order or no contract,
# not permission to fill missing finance records with zero.
for (col in c(money_cols,"onboarding_cost_m")) {
  customer_fin[[col]][is.na(customer_fin[[col]])] <- 0
}

customer_fin$cm90_m <- (
  customer_fin$order_cm_m
  -customer_fin$acquisition_cost_m
  -customer_fin$onboarding_cost_m
)

customer_fin <- customer_fin[match(
  sprintf("C%02d",1:6),customer_fin$customer_id
),]

stopifnot(
  isTRUE(all.equal(
    customer_fin$cm90_m,
    c(110,55,-30,190,180,250)
  )),
  isTRUE(all.equal(sum(customer_fin$cm90_m),755)),
  isTRUE(all.equal(sum(customer_fin$acquisition_cost_m),550)),
  isTRUE(all.equal(sum(customer_fin$onboarding_cost_m),330))
)

print(customer_fin[,c(
  "customer_id","segment_at_t0",
  "order_cm_m","acquisition_cost_m",
  "onboarding_cost_m","cm90_m"
)])
~~~

### 19.3. Contract margin và hai allocation drivers

~~~r
order_k <- completed[!is.na(completed$contract_id),]

contract_order <- aggregate(
  order_k[,money_cols],
  by=list(contract_id=order_k$contract_id),
  FUN=sum
)

contract_fin <- merge(
  contracts,contract_order,
  by="contract_id",all.x=TRUE,sort=FALSE
)
for (col in money_cols) {
  contract_fin[[col]][is.na(contract_fin[[col]])] <- 0
}

contract_fin <- contract_fin[match(
  sprintf("K%02d",1:4),contract_fin$contract_id
),]

contract_fin$cm_after_onboard_m <- (
  contract_fin$order_cm_m
  -contract_fin$onboarding_cost_m
)

stopifnot(
  isTRUE(all.equal(
    contract_fin$cm_after_onboard_m,
    c(240,70,310,400)
  )),
  isTRUE(all.equal(sum(contract_fin$cm_after_onboard_m),1020))
)

acq_idx <- match(
  contract_fin$customer_id,customers$customer_id
)
contract_fin$customer_cac_m <- (
  customers$acquisition_cost_m[acq_idx]
)

contract_counts <- table(contracts$customer_id)
n_contracts <- as.numeric(
  contract_counts[contract_fin$customer_id]
)

contract_fin$cac_equal_m <- (
  contract_fin$customer_cac_m/n_contracts
)

customer_contract_revenue <- ave(
  contract_fin$net_revenue_m,
  contract_fin$customer_id,
  FUN=sum
)

contract_fin$cac_by_revenue_m <- (
  contract_fin$customer_cac_m
  * contract_fin$net_revenue_m
  / customer_contract_revenue
)

stopifnot(
  isTRUE(all.equal(contract_fin$cac_equal_m,c(60,60,130,150))),
  isTRUE(all.equal(contract_fin$cac_by_revenue_m,c(80,40,130,150))),
  isTRUE(all.equal(sum(contract_fin$cac_equal_m),400)),
  isTRUE(all.equal(sum(contract_fin$cac_by_revenue_m),400)),
  isTRUE(all.equal(
    sum(contract_fin$cm_after_onboard_m
      -contract_fin$cac_equal_m),620
  ))
)

print(contract_fin[,c(
  "contract_id","customer_id","net_revenue_m",
  "cm_after_onboard_m","cac_equal_m","cac_by_revenue_m"
)])
~~~

### 19.4. Python và R phải khớp những gì?

- **6 customers, 4 contracts, 14 orders**.
- **12 completed, 2 cancelled**.
- Total net revenue/direct/service **3.300/1.330/335**.
- Completed-order contribution **1.635**, acquisition **550**, onboarding **330**.
- Customer CM90 **755** với từng customer **110/55/−30/190/180/250**.
- Contract CM trước CAC **240/70/310/400**, tổng **1.020**.
- Business contract contribution sau CAC allocated đúng một lần **620**.

**Không cần R và Python in cùng thứ tự cột/dòng**, nhưng join keys, cost scope, horizon, financial units và tổng phải giống nhau.

## 20. Dashboard: ba grain, ba câu hỏi riêng

Một dashboard có thể có **ba trang hoặc ba vùng rõ ràng**, nhưng không dùng cùng tên “profit per unit” cho tất cả.

### 20.1. Trang Orders

| KPI | Ví dụ | Metadata bắt buộc |
| --- | --- | --- |
| Submitted orders | **14** | Cửa sổ D0–D89 |
| Completed orders | **12** | Định nghĩa status |
| Cancellation rate | **14,29%** | 2/14, tính trên submitted |
| Net revenue/completed order | \(3300/12=\) **275 triệu** | Excludes canceled |
| Order CM/completed order | **136,25 triệu** | Trước CAC/onboarding |
| Order contribution margin rate | **49,55%** | Ratio of sums, không mean raw % |

### 20.2. Trang Customers

| KPI | Ví dụ | Metadata |
| --- | --- | --- |
| Acquired customers | **6** | Cohort tại 01/07 |
| Total acquisition costs | **550 triệu** | Một cost/customer |
| CAC/customer | \(550/6≈\) **91,67 triệu** | Acquisition cost per customer |
| CM90/customer sau các costs | **125,83 triệu** | 755/6, 90-day horizon |
| Retail vs Business CM90/customer | **45** vs **206,67 triệu** | Nhóm tại t0 |
| Customers có cancellation | **2/6=33,33%** | Không là order cancellation rate |

### 20.3. Trang Contracts

| KPI | Ví dụ | Metadata |
| --- | --- | --- |
| Contracts | **4** | K01–K04, Business |
| Contract onboard spend | **330 triệu** | Một lần/contract |
| Contract CM trước CAC | **1.020 triệu** | Order CM−onboarding |
| CM/contract trước CAC | **255 triệu** | Chưa phân bổ acquisition |
| CM/contract sau CAC allocated | **155 triệu** | 620/4; nêu allocation driver |
| C04 contracts | **2** | Không phải hai customers |

### 20.4. Cách hiển thị tránh đánh tráo

- Ghi **đơn vị** trong tiêu đề và cột: triệu VND/order, triệu VND/customer, triệu VND/contract.
- Ghi **cửa sổ** (D0–D89) và tình trạng maturity.
- Ghi **numerator cost scope**: trước/sau acquisition/onboarding.
- Hiển thị **n** cùng rate/mean; nếu n nhỏ, cảnh báo instability.
- Không dùng một trục tung để so 136,25/order với 125,83/customer như ba sản phẩm bán được.
- Với phản hồi sản phẩm, bổ sung phân phối P25/P50/P75 và outliers thay vì chỉ mean.

### 20.5. Python: ba biểu đồ tách biệt theo grain

~~~python
import matplotlib.pyplot as plt

# Order: one figure.
fig,ax=plt.subplots(figsize=(7,4))
seg_order = completed.merge(
    customers[["customer_id","segment_at_t0"]],
    on="customer_id",validate="many_to_one"
).groupby("segment_at_t0")["order_cm_m"].mean()

ax.bar(seg_order.index,seg_order.values)
ax.set(
    title="Contribution per completed order — giả lập",
    ylabel="Triệu VND/đơn hoàn tất"
)
fig.tight_layout()
plt.show()

# Customer: separate figure, same horizon but different grain.
fig,ax=plt.subplots(figsize=(7,4))
seg_customer = customer_result.groupby(
    "segment_at_t0"
)["cm90_after_all_costs_m"].mean()

ax.bar(seg_customer.index,seg_customer.values)
ax.set(
    title="90-day CM per acquired customer — giả lập",
    ylabel="Triệu VND/khách mới"
)
fig.tight_layout()
plt.show()

# Contract: separate figure, only contracts, before CAC.
fig,ax=plt.subplots(figsize=(7,4))
ax.bar(
    contract_result["contract_id"],
    contract_result["cm_after_onboarding_m"]
)
ax.set(
    title="Contribution per contract before CAC — giả lập",
    ylabel="Triệu VND/hợp đồng"
)
fig.tight_layout()
plt.show()
~~~

Các chart trên biểu diễn **dữ liệu chế tác xác định**, không có confidence intervals. Trong báo cáo thật, cần xem sample size, variation, dữ liệu thiếu, sensitivity to allocation và uncertainty khi đưa ra khuyến nghị.

## 21. Checklist QA: chọn đúng đơn vị trước khi viết SQL

| Lỗi thường gặp | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng order count làm customer count | CAC/customer sai | Distinct customer_id từ cohort |
| Dùng contract count làm customer count | Khách đa hợp đồng bị nhân | Customer grain tách riêng |
| Join customers→orders rồi SUM CAC | Chi phí 550 thành 1.160 | Tổng hợp order lên customer trước |
| Join contracts→orders rồi SUM onboarding | Chi phí 330 thành 580 | Tổng hợp order lên contract trước |
| Join order và contract chỉ bằng customer_id | Business revenue 2.700 thành 3.600 | Nối bằng contract_id và owner validation |
| COUNT DISTINCT order nhưng SUM tiền raw | Tiền vẫn nhân vì duplicate | Chuẩn hóa one row/order |
| Lọc completed rồi coi canceled cost=0 | Bỏ chi phí hủy thật | Canceled cost ledger riêng |
| Coi NULL là 0 tiền | Tăng margin giả | Coverage flags, financial completeness |
| Gọi GMV là net revenue | Profit phình | Revenue recognition source |
| Trừ voucher đã nằm trong net revenue lần nữa | Double count | Taxonomy nhất quán |
| Cộng order CM + customer CM + contract CM | Đếm ba lần cùng tiền | Các views không cộng nhau |
| Giữ customer CAC ở mỗi order | Sai causal attribution | Allocation với conservation |
| Chọn revenue allocation driver sau khi xem rank | Cherry-picking | Driver policy trước kết quả |
| Dùng customer có completed làm mẫu số CAC | Survivorship bias | Full acquisition cohort |
| Dùng customer type sau D90 để dự báo t0 | Outcome leakage | Segment at t0 |
| So month-1 với mature quarter-1 | Follow-up không tương đồng | Same horizon/maturity |
| Dùng net profit name cho CM thiếu overhead | Quá mức kết luận | Cost scope disclosure |
| Coi allocated cost là marginal cost | Quyết định cắt lỗ sai | Avoidability/capacity |
| Dùng contract TCV như revenue thực | Sai timing và accounting | Recognized net revenue |
| Số order per customer biến đổi do treatment | Per-order post-treatment selection | Customer-level ITT |
| Không phân biệt customer churn và contract churn | KPI retention sai | Entity-specific definition |
| Một order tham chiếu contract khác customer | Misattributed margin | FK + ownership check |
| Account hierarchy merger/split chưa xử lý | Lặp/thiếu customers | Identity mapping version |
| Currency mix hoặc đơn vị triệu/đồng | Sai đến 10^6 | Unit/FX metadata |
| Refund điều chỉnh sau snapshot | Số lịch sử thay đổi | Accounting cutoff/version |
| Không báo n hoặc distribution | Mean ảo cho nhóm ít quan sát | n, median/quantiles, QA |

### 21.1. Assertions chặn lỗi trước khi bàn giao

~~~python
assert customers["customer_id"].is_unique
assert contracts["contract_id"].is_unique
assert orders["order_id"].is_unique

assert len(customers)==6
assert len(contracts)==4
assert len(orders)==14
assert len(completed)==12

assert np.isclose(
    completed["net_revenue_m"].sum(),3300
)
assert np.isclose(
    completed["direct_cost_m"].sum(),1330
)
assert np.isclose(
    completed["service_cost_m"].sum(),335
)
assert np.isclose(
    completed["order_cm_m"].sum(),1635
)

assert np.isclose(
    customer_result["acquisition_cost_m"].sum(),550
)
assert np.isclose(
    contract_result["onboarding_cost_m"].sum(),330
)
assert np.isclose(
    contract_result["cm_after_onboarding_m"].sum(),1020
)
assert np.isclose(
    customer_result["cm90_after_all_costs_m"].sum(),755
)

assert np.isclose(
    customer_result.loc[
        customer_result["segment_at_t0"].eq("Retail"),
        "cm90_after_all_costs_m"
    ].sum(),135
)
assert np.isclose(
    customer_result.loc[
        customer_result["segment_at_t0"].eq("Business"),
        "cm90_after_all_costs_m"
    ].sum(),620
)

print("UNIT_ECONOMICS_GRAIN_QA=PASS")
~~~

**QA số học này không bảo đảm nguồn thật hợp lệ.** Thực tế còn cần kiểm tra events/retries, financial adjustments, bản ghi hóa đơn, phê duyệt phân bổ, privacy và source freshness.

## 22. Quy trình chuẩn từ câu hỏi đến khuyến nghị

### Bước 1 — Viết quyết định cụ thể

Ví dụ:

- “Có nên điều chỉnh giá giao dịch X?”
- “Có nên tăng ngân sách thu hút nhóm customer Y?”
- “Hợp đồng K02 có nên được gia hạn với điều khoản cũ không?”

**Mỗi câu có decision unit khác nhau.**

### Bước 2 — Chọn primary grain và estimand

- Pricing per transaction → order-level contribution, nhưng theo dõi customer outcomes.
- Acquisition/retention → customer acquisition cohort và total CM/customer.
- Contract renewal/onboarding → contract-level incremental contribution, rủi ro tương tác với customer khác.

Ghi rõ **đơn vị có thể thay đổi bởi quyết định** và **đơn vị phân tích chính**.

### Bước 3 — Định nghĩa population và time horizon

- Full created/eligible cohort, không chỉ người thành công.
- 90-day horizon đã mature hay chưa?
- Order completed vs submitted?
- Contract active, signed, renewed hay all originated?
- Customer mới, active hay all customers?

### Bước 4 — Khóa revenue và cost taxonomy

Dùng đúng:

- Recognized net revenue.
- Direct/service order costs.
- Customer acquisition spend.
- Contract onboarding.
- Refund/cancellation adjustments.
- Shared overhead ở lớp riêng, nếu chưa có driver hợp lệ.

### Bước 5 — Tái dựng khóa và fact grain

- Customer unique.
- Contract unique, owner đúng.
- Order unique, status đúng.
- Finance adjustments đúng kỳ.
- Quan hệ 1:N và SCD snapshot có hiệu lực.

### Bước 6 — Tổng hợp từ thấp lên cao

- Order→customer, order→contract.
- Contract onboarding→customer khi cần.
- Customer CAC **trừ một lần** tại customer grain.
- Nếu muốn allocation xuống contract/order, conservation và sensitivity.

### Bước 7 — Đối soát nhiều chiều

Kiểm tra:

\[
3300-1330-335=1635,
\]

\[
1635-550-330=755,
\]

\[
1020-400=620,\qquad620+135=755.
\]

Nếu bất kỳ đẳng thức nào sai, không phát hành kết luận trước khi tìm nguyên nhân.

### Bước 8 — Diễn giải đúng phạm vi

Không xếp rank khác grain. Không gọi contribution 90 ngày là CLV, net income hoặc tác động nhân quả. Báo điều gì được đo và điều gì còn thiếu.

### Bước 9 — Quyết định và thiết kế kiểm chứng

Ghi owner, metric, units, financial cutoff, guardrails, độ nhạy allocation, giới hạn cỡ mẫu và cách đánh giá trong thực tế. Đặc biệt cần **không tối ưu per-order mean** nếu action thay đổi số order/customer.

## 23. Bài tập thực hành

**Bài 1–18, 20–22 và 24** dùng bộ dữ liệu chính 6 customers, 4 contracts, 14 orders. **Bài 19** dùng tình huống thử nghiệm độc lập ở mục 17. **Bài 23** là câu hỏi quyết định. Không cộng số liệu của các tình huống độc lập vào bảng chính.

### Bài 1 — Chọn đơn vị

Một PM muốn tăng tỷ suất lợi nhuận giao dịch; một CRM manager muốn biết khách có hoàn CAC; một contract owner muốn đánh giá gia hạn. Hãy chọn primary grain cho mỗi câu hỏi và nêu giới hạn.

### Bài 2 — Quan hệ khóa

Trong ví dụ, C04 có mấy completed orders, mấy contracts và mấy customers? Giải thích vì sao join customer_id vào contract rồi order có thể tạo fan-out.

### Bài 3 — Cohort và thời gian

Nêu t0, D0–D89, snapshot và phạm vi hạch toán acquisition/onboarding. Vì sao không gọi bảng là P&L tháng 9?

### Bài 4 — Order margin

Tính CM của O06, O05 và tổng CM trên completed orders.

### Bài 5 — Mean margin/order

Tính CM/completed order của toàn bộ, Retail và Business. Nêu lý do không thể suy trực tiếp giá trị lifetime từ các số này.

### Bài 6 — Margin rate

Tính ratio of sums cho toàn bộ completed orders và Retail, Business. Vì sao không dùng trung bình margin% đơn lẻ làm company margin rate?

### Bài 7 — Cancellation denominators

Tính order cancellation rate và customer share có ít nhất một cancelled order. Hai tỷ lệ khác nhau thế nào?

### Bài 8 — Customer C04

C04 có ba completed orders với CM 200/100/150, CAC 120, onboarding K01=60, K02=80. Tính CM90/customer C04.

### Bài 9 — Customer table

Tính CM90 sau CAC/onboarding cho C01–C06, đối soát tổng.

### Bài 10 — Average CM/customer

Tính CM90/customer trên 6 customers và riêng Retail, Business. Đâu là mẫu số thích hợp cho acquisition cohort?

### Bài 11 — Contract margin

Tính CM của K01–K04 sau onboarding nhưng trước CAC, và tổng/average.

### Bài 12 — Fully allocated contract CAC

C04 có CAC 120 và contract revenues 600/300. Phân bổ đều và theo revenue vào K01/K02; CM sau phân bổ từng contract thay đổi thế nào?

### Bài 13 — Reconciliation

Kiểm tra hai đẳng thức: \(1635-550-330=755\) và \((1020-400)+135=755\). Vì sao không cộng 1635, 1020 và 755?

### Bài 14 — CAC fan-out

Nếu join customer CAC vào 12 completed order rows rồi SUM, cost sai thành bao nhiêu? Nêu cách aggregate đúng.

### Bài 15 — Onboarding fan-out

Nếu join onboarding vào từng completed order thuộc contract rồi SUM, cost sai thành bao nhiêu và vì sao?

### Bài 16 — Join bằng customer_id thay vì contract_id

Business có 7 completed orders; C04 có 3 orders và 2 contracts. Nếu join tất cả Business orders với contracts chỉ bằng customer_id, số rows và tổng Business revenue sai thành gì?

### Bài 17 — Sự khác nhau giữa margin và cashflow

Một contract đã có recognized revenue nhưng khách thanh toán sau 60 ngày. Có thể suy ngày cash payback từ CM90 không? Cần nguồn nào?

### Bài 18 — Tại sao CM90/customer âm chưa chắc là CLV âm?

C03 có CM90=-30. Nêu ít nhất ba dữ liệu cần để đánh giá có nên tiếp tục thu hút customers kiểu này hay không.

### Bài 19 — Tình huống A/B độc lập

Control 100 customers, 120 completed orders, CM trước program 420 triệu. Treatment 100 customers, 150 orders, CM trước program 480 triệu, program cost 40 triệu. Tính Δ net CM/customer và Δ net CM/order. Tại sao không chọn per-order làm primary một cách tự động?

### Bài 20 — Python end-to-end

Chạy Python mục 10–13; xác minh total revenue 3300, direct1330, service335, order CM1635, customer CM755, contract CM1020, Business sau CAC620.

### Bài 21 — R/SQL end-to-end

Chạy base R mục 19 và so với logic PostgreSQL mục 18. Nêu hai trường hợp `COALESCE(0)` không an toàn ở production.

### Bài 22 — Chuyển grain cho churn

Nếu C04 mất K01 nhưng giữ K02 và còn tạo orders, có nên coi C04 là churned customer không? Khi nào contract churn và customer churn khác nhau?

### Bài 23 — Đề xuất quyết định

Một giám đốc thấy contract K02 sau CAC chia đều chỉ còn 10 triệu CM, muốn chấm dứt ngay. Viết ít nhất sáu điều kiện phải kiểm tra trước khi kết luận.

### Bài 24 — Bản ghi nhớ quản trị

Viết 7–9 câu cho người quản lý, giải thích vì sao ba chỉ số per-order, per-customer, per-contract không được xếp hạng trực tiếp; đưa số liệu tổng và đề xuất một hướng kiểm chứng.

### Gợi ý tự đối chiếu

1. **Bài 1:** Giao dịch → **order**, acquisition/retention → **customer**, gia hạn/SLA/triển khai → **contract**. Mỗi grain còn cần financial/time/cost scope và đối chiếu các đơn vị khác nếu quyết định có spillover.
2. **Bài 2:** C04 có **3 completed orders, 2 contracts, 1 customer**. Join orders và contracts bằng customer_id thành 3×2=**6 rows**, thay vì 3 order rows đúng; customer CAC bị nhân nếu SUM sai.
3. **Bài 3:** t0 **01/07/2026**; D0–D89 **[01/07,29/09/2026)**; snapshot **05/10/2026**. Acquisition customer và onboarding contract được trừ trong cùng cohort 90 ngày theo chính sách minh họa, không phải P&L tháng.
4. **Bài 4:** O06 \(400-160-40=\mathbf{200}\), O05 \(100-60-10=\mathbf{30}\). Order CM tổng \(3300-1330-335=\mathbf{1635}\) triệu.
5. **Bài 5:** Overall **1635/12=136,25**, Retail **285/5=57**, Business **1350/7≈192,86 triệu VND/completed order**. Không có CAC/onboarding, retention/lifetime hoặc future orders.
6. **Bài 6:** Overall **1635/3300≈49,55%**, Retail **285/600=47,5%**, Business **1350/2700=50%**. Ratio of sums có trọng số revenue, khác mean của 12 per-order ratios.
7. **Bài 7:** Canceled orders **2/14≈14,29%**; customers C01 và C05 có ít nhất một hủy **2/6≈33,33%**. Đơn vị khác nhau.
8. **Bài 8:** C04 order CM \(200+100+150=450\); acquisition 120; onboarding \(60+80=140\); CM90 **450−120−140=190**.
9. **Bài 9:** C01 **110**, C02 **55**, C03 **−30**, C04 **190**, C05 **180**, C06 **250**; tổng **755 triệu**.
10. **Bài 10:** Overall **755/6≈125,83**, Retail **135/3=45**, Business **620/3≈206,67 triệu VND/customer mới**. Denominator full six acquired customers.
11. **Bài 11:** K01 **240**, K02 **70**, K03 **310**, K04 **400**, tổng **1020**, average **255 triệu/contract**, chưa CAC.
12. **Bài 12:** Chia đều CAC K01/K02 **60/60**, CM **180/10**. Theo revenue CAC **80/40**, CM **160/30**. Tổng của C04 sau acquisition luôn **190**.
13. **Bài 13:** \(1635−550−330=\mathbf{755}\); \(1020−400+135=\mathbf{755}\). Các cấp chứa tiền liên quan, không là ba khoản contribution độc lập.
14. **Bài 14:** CAC sai **1.160** thay vì **550** do lặp mỗi customer CAC theo completed orders. Đưa order CM lên customer trước khi join CAC hoặc cộng CAC trực tiếp trên Customers.
15. **Bài 15:** Onboarding sai \(2×60+1×80+2×90+2×100=\mathbf{580}\), đúng **330**. Cost là một lần/contract.
16. **Bài 16:** Business **7 orders** bị nhân thành **10 join rows**, Business revenue **3600** thay vì **2700 triệu**, vì riêng C04 orders 900 bị lặp thành 1800. Join bằng contract_id và validate customer owner.
17. **Bài 17:** **Không**. Accrual CM không cho cash timing; cần invoice, collection, payouts/refunds, contract terms, cashflow và chi phí vốn.
18. **Bài 18:** C03 có thể tạo đơn các quý sau. Cần retention/repeat frequency, CM future orders, support/retention costs tương lai, churn, attribution CAC, seasonality và discounting; CM90 âm không tự kết luận CLV âm.
19. **Bài 19:** Control net CM/customer **4,2**, Treatment \((480−40)/100=\mathbf{4,4}\), Δ **+0,2 triệu/customer**. Control net CM/order **420/120=3,5**, Treatment **440/150≈2,933**, Δ khoảng **−0,567 triệu/order**. Action randomize theo customer, order count thay đổi hậu treatment, nên dùng customer-level ITT cho câu hỏi quyết định, kèm uncertainty.
20. **Bài 20:** Totals **3300/1330/335/1635/550/330/755/1020/620** triệu theo cost scope tương ứng; row identities và keys phải đúng.
21. **Bài 21:** R và SQL phải cùng grain và totals. `COALESCE(0)` nguy hiểm khi **cost ledger bị thiếu** hoặc **refund/chargeback chưa post** — cả hai không chứng minh chi phí/doanh thu bằng zero.
22. **Bài 22:** Không nhất thiết churned customer; K01 lost có thể là contract churn trong khi C04 giữ K02, tiếp tục active. Định nghĩa churn theo entity/horizon.
23. **Bài 23:** Kiểm tra allocation driver, CAC đã sunk hay incremental, doanh thu/chi phí gia hạn trong tương lai, rủi ro ảnh hưởng K01, customer-wide contribution, penalties/SLA, cashflow, capacity, churn/renewal model, legal/compliance, uncertainty và nguồn finance. Không chấm dứt vì một số allocated margin.
24. **Bài 24:** Ví dụ: “Bộ dữ liệu giả lập có 6 khách, 4 hợp đồng và 14 đơn, trong đó 12 đơn hoàn tất. Completed-order contribution sau direct và service costs là **1.635 triệu VND**, tương đương **136,25 triệu/đơn hoàn tất**. Sau khi trừ **550 triệu acquisition/customer** và **330 triệu onboarding/contract**, contribution của acquisition cohort là **755 triệu**, tương đương **125,83 triệu/khách mới**. Bốn business contracts tạo **1.020 triệu** sau onboarding nhưng trước CAC, tức **255 triệu/contract**, không cùng phạm vi cost với customer margin. C04 có hai hợp đồng nhưng vẫn là một customer, vì vậy không được cộng contract CM và customer CM hai lần. Với phân bổ CAC đúng một lần, business contract CM tổng còn **620 triệu**, bằng customer contribution Business. Các kết quả là 90-day contribution giả lập, không phải net profit hay CLV. Trước khi đổi giá hoặc gia hạn, cần đối soát financial ledger, kiểm tra chi phí tránh được, maturity và thử chính sách có guardrails theo đúng decision unit.”

## 24. Kết luận

**Chọn đơn vị phân tích là bước thiết kế câu hỏi kinh doanh, không phải thao tác nhóm dữ liệu sau cùng.** Nếu cần tối ưu giao dịch, order grain giúp kiểm tra revenue/direct/service costs và cancellation. Nếu cần đánh giá acquisition, customer grain giữ đầy đủ cohort và trừ CAC/customer đúng một lần. Nếu cần quyết định triển khai hoặc gia hạn hợp đồng, contract grain cho thấy contribution sau onboarding, nhưng khách có thể sở hữu nhiều hợp đồng và CAC không tự thuộc về một contract duy nhất.

Trong tình huống DATA_ANALYTICS giả lập, **6 customers, 4 contracts, 14 submitted orders và 12 completed orders** tạo **3.300 triệu VND recognized net revenue**, **1.330 triệu direct costs**, **335 triệu service costs**, tức **1.635 triệu order contribution**. Sau **550 triệu acquisition** và **330 triệu onboarding**, customer-cohort contribution còn **755 triệu**. Business contracts có **1.020 triệu contribution trước CAC** và **620 triệu sau khi phân bổ đúng 400 triệu Business CAC**, còn Retail customers đóng góp **135 triệu**; \(620+135=755\). Các phép đối soát đúng không có nghĩa các con số là lợi nhuận ròng hoặc giá trị khách hàng trọn đời.

Một báo cáo tốt luôn nói rõ **“mỗi đơn nào, mỗi khách nào hay mỗi hợp đồng nào; tử số gồm những chi phí gì; mẫu số thuộc population nào; theo dõi bao lâu; có chi phí bị nhân hoặc phân bổ hai lần không; và quyết định sẽ tác động ở cấp nào?”**. Từ đó mới có thể biến dữ liệu giao dịch thành **khuyến nghị kinh doanh có căn cứ**.
