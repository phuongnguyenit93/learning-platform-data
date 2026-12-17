# Phân tích tần suất mua, giá trị đơn hàng và chu kỳ mua lại

Một ứng dụng cho thuê chỗ ở ghi nhận **14 đơn đã thanh toán hợp lệ** từ **8 khách đã mua**, trong một tập **12 tài khoản đủ điều kiện**. Tổng tiền đã thu sau khi trừ các khoản hoàn tiền đã xác nhận là **18.650.000 VND**. Đội kinh doanh có thể đưa ra ba con số:

- **1,75 đơn/người mua**;
- **1.332.143 VND/đơn** (làm tròn);
- **50% khách đã mua có từ hai đơn trở lên** ở ngày chốt.

Ba chỉ số đều đúng với dữ liệu ví dụ, nhưng trả lời **ba câu hỏi khác nhau**. Một khách vừa đặt phòng cách đây ba ngày chưa thể được đánh giá công bằng về việc “có mua lại trong 30 ngày” so với người đã mua lần đầu từ hai tháng trước. Tương tự, **giá trị tiền khách trả sau hoàn** không nhất thiết là **doanh thu kế toán** hay **lợi nhuận** của nền tảng.

Bài học **“Phân tích tần suất mua, giá trị đơn hàng và chu kỳ mua lại”** thuộc chương **Giá trị khách hàng** của module **DATA_ANALYTICS**. Ta sẽ chuyển câu hỏi kinh doanh thành hợp đồng chỉ số, dùng Python/pandas tính tần suất, AOV, repeat purchase và thời gian giữa các đơn; đồng thời phân biệt **quan sát chưa đủ thời gian**, **đơn bị hủy**, **hoàn tiền**, **người chưa mua** và **đơn đến kho dữ liệu muộn**.

**Toàn bộ khách, đơn hàng, khoản tiền và ngày tháng ở đây là dữ liệu giả định phục vụ học phương pháp**, không phải số liệu doanh nghiệp thực. Các ô Python được biên soạn để người học tự chạy; tại lượt soạn Markdown này **không thực thi Python hoặc vòng Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chốt đúng **đơn vị phân tích** là đơn hàng, tài khoản đủ điều kiện, người đã mua hay lần mua lại.
2. Định nghĩa **một đơn hàng hợp lệ**, trạng thái thanh toán, hủy, hoàn tiền, retry và nguồn dữ liệu chuẩn.
3. Tính **purchase frequency** theo người mua và theo toàn bộ tài khoản đủ điều kiện, giải thích vì sao mẫu số khác nhau.
4. Phân biệt số đơn hàng, số người mua, số người mua lại và **repeat-order share**.
5. Tính **average order value (AOV)** với giá trị đơn được chốt theo một contract tiền tệ.
6. Phân biệt **gross amount, net after refund, GMV, doanh thu thuần của nền tảng, take rate, contribution margin và CLV**.
7. Giải thích vì sao **AOV bình quân trên mọi đơn** khác **trung bình AOV từng khách**.
8. Tính **recency, frequency, monetary** nhưng tránh tự biến chúng thành kết luận nhân quả.
9. Sắp đơn hợp lệ theo **event time**, lấy khoảng cách **giữa hai đơn liên tiếp** và **từ đơn đầu tới đơn thứ hai**.
10. Chỉ ra khác biệt giữa **trung bình chỉ trên người đã mua lại** và phân phối thời gian mua lại trên **toàn bộ người mua lần đầu**.
11. Xây **repeat-within-30-days cohort** với mẫu số chỉ gồm khách đã có đủ thời gian quan sát.
12. Áp dụng Kaplan–Meier ở mức minh họa để xử lý người chưa có đơn thứ hai bị **right-censored**; nêu điều kiện diễn giải.
13. Nhận ra **biên 30 ngày**, quy ước timezone, dữ liệu đến muộn, refund được cập nhật sau cutoff và lịch sử giao dịch thiếu.
14. Tính chỉ số theo tháng lịch và nhận diện **mix effect** khi AOV hay frequency biến động.
15. Thiết kế bảng kiểm tra chất lượng, sensitivity theo horizon và báo cáo có độ bất định.
16. Đề xuất thí nghiệm hoặc nghiên cứu phù hợp, không gọi khác biệt giữa nhóm mua lại và nhóm chưa mua lại là tác động của CRM.

## 2. Bắt đầu từ câu hỏi: ai mua, mua gì và khi nào?

### 2.1. Bốn cấp dữ liệu phải phân biệt

| Cấp (*grain*) | Một hàng đại diện | Câu hỏi thường gặp |
| --- | --- | --- |
| **Eligible account** | Một tài khoản đủ điều kiện ở snapshot | Bao nhiêu tài khoản có ít nhất một đơn? |
| **Buyer** | Một tài khoản có ≥1 đơn hợp lệ | Người đã mua đặt bao nhiêu đơn trung bình? |
| **Order** | Một `order_id` hợp lệ duy nhất | AOV của đơn hợp lệ là bao nhiêu? |
| **Order interval** | Khoảng giữa hai đơn liên tiếp của cùng người mua | Sau bao lâu người mua đặt lại? |

Nếu một người đã mua 4 đơn, họ đóng góp **4 order rows**, **1 buyer** và **3 interpurchase intervals**. Nếu một tài khoản chưa từng mua, họ đóng góp **1 eligible account**, **0 order**, **0 khoảng cách mua lại**; không gán chu kỳ mua lại của họ bằng 0 ngày.

### 2.2. Hợp đồng chỉ số của bài

| Thành phần | Giá trị quy ước | Lý do |
| --- | --- | --- |
| **Ngày chốt** | **01/12/2026 00:00 UTC** | Không dùng kết quả sau cutoff |
| **Nguồn tài khoản** | 12 account được xác minh, eligible từ **01/09/2026** | Giữ cả người chưa có đơn |
| **Nguồn đơn** | Ledger thanh toán/booking nghiệp vụ | Không dùng click hoặc màn hình “thành công” làm order |
| **Đơn hợp lệ** | `status="settled"`, duy nhất theo `order_id`, event time trước cutoff | Loại `cancelled`, `pending` |
| **Giá trị đo** | `paid_vnd - refunded_vnd` theo thông tin đã xác nhận tại cutoff | Một đại lượng **tiền thu ròng sau hoàn** dùng cho demo |
| **Đơn vị tiền** | VND; không đổi tiền tệ ngầm | Tránh cộng các đồng tiền khác nhau |
| **Thời gian đơn** | `order_at_utc` ở trạng thái settled có hiệu lực | Không dùng ingestion time để đo chu kỳ |
| **Kỳ báo cáo theo lịch** | 01/10–31/10 và 01/11–30/11/2026 | So sánh tháng lịch |
| **Chu kỳ mua lại** | Khoảng từ order hợp lệ trước tới order hợp lệ kế tiếp cùng user | Một user có thể tạo nhiều khoảng |
| **Horizon mua lại chính** | **30 ngày (720 giờ)** từ order đầu | Được chọn trước khi xem kết quả |
| **Biên 30 ngày** | Đơn thứ hai đúng **+30 ngày** được tính | Contract dùng \(\le30\) ngày |
| **Người chưa mua lần hai** | Chưa có sự kiện quan sát; có thể right-censored | Không mặc định “không bao giờ mua lại” |

**Lưu ý về dữ liệu lịch sử:** ví dụ giả định nguồn order đầy đủ từ khi 12 account đủ điều kiện (01/09/2026) tới cutoff. Ngoài đời, lịch sử thiếu từ trước ngày migrate hoặc thay booking ID sẽ làm “first order” bị hiểu sai thành “first order observed”.

### 2.3. Câu hỏi kinh doanh tương ứng

1. **Khả năng mua trong kỳ:** trong 12 account eligible, bao nhiêu account có ≥1 đơn tháng 11?
2. **Cường độ mua của người đã mua:** mỗi buyer tháng 11 đặt bao nhiêu đơn?
3. **Quy mô giao dịch:** giá trị trung bình mỗi đơn tháng 11 là bao nhiêu?
4. **Mua lại:** trong người đã có đơn đầu, bao nhiêu người xuất hiện đơn thứ hai trong 30 ngày, và những người còn ít thời gian theo dõi được xử lý thế nào?
5. **Chất lượng tăng trưởng:** số đơn tăng do nhiều buyers hơn, do frequency cao hơn, hay do AOV và mix giao dịch thay đổi?

Các câu hỏi khác nhau cần các **mẫu số khác nhau**. Không có một chỉ số đơn lẻ thay thế tất cả.

## 3. Định nghĩa đơn hàng hợp lệ và giá trị tiền đo

### 3.1. “Booking” chưa chắc là đơn mua thành công

Một hành trình thuê chỗ ở có thể có các trạng thái:

~~~text
search → listing view → checkout start
                         |
                         v
                    payment pending
                         |
             +-----------+----------+
             |                      |
             v                      v
       settled/paid          failed/cancelled
             |
         refund later?
             |
     partial / full refund
~~~

**Đếm đơn mua hợp lệ trong bài:** chỉ các bản ghi `settled` với khóa `order_id` nghiệp vụ duy nhất. Một order bị retry log không tạo order thứ hai. Một checkout `pending` hoặc booking đã `cancelled` không được xem là completed purchase ở contract này.

**Cẩn trọng:** trong sản phẩm thật, `settled` có thể không trùng thời điểm booking confirmed hay hoàn thành kỳ lưu trú. Cần khóa tình trạng giao dịch theo tiêu chuẩn doanh nghiệp, đặc biệt nếu đơn có thể bị chargeback, void hoặc hoàn toàn bộ sau đó.

### 3.2. Giá trị đơn: chốt một đại lượng, tránh gọi nhầm doanh thu

Trong ví dụ:

\[
\boxed{
V_i^{net}=\text{paid\_vnd}_i-\text{refunded\_vnd}_i.
}
\]

Trong đó `paid_vnd` là **tiền thực thu của giao dịch trước các khoản refund đã biết tại cutoff**, không phải giá niêm yết trước khuyến mãi; `refunded_vnd` là khoản hoàn đã xác nhận đối với chính order đó tại cutoff. Những đơn có refund một phần **vẫn được tính là một order hợp lệ**, giá trị net thấp hơn.

| Chỉ số | Định nghĩa trong bài | Không được suy đồng nghĩa với |
| --- | --- | --- |
| **Gross paid value** | Tổng tiền đã thu trước các khoản refund đã biết | GMV niêm yết, doanh thu chuẩn kế toán |
| **Net paid value** | Gross paid trừ refunds đã xác nhận | Lợi nhuận, doanh thu của sàn |
| **Gross-paid AOV** | Gross paid / số đơn settled | Giá trị hàng niêm yết |
| **Net-paid AOV** | Net paid / số đơn settled | LTV hoặc contribution margin |
| **Take rate** | Phần phí nền tảng theo contract / GMV đủ điều kiện | Không thể tính nếu thiếu phí nền tảng |
| **Contribution margin** | Doanh thu đóng góp sau các chi phí biến đổi thích hợp | Không thể suy từ net paid của khách |
| **Customer lifetime value (CLV)** | Giá trị kỳ vọng trong một horizon, theo mô hình và định nghĩa | Không bằng AOV × frequency một cách máy móc |

Từ dữ liệu này, ta **chưa có phí nền tảng, chi phí giao dịch, hoa hồng, thuế và cost to serve**, nên **không tính doanh thu thuần hay lợi nhuận/CLV**. Trong bài, gọi chính xác là **giá trị tiền thu sau hoàn (net paid)**.

### 3.3. Hoàn tiền không có nghĩa xóa đơn ngay lập tức

Giả sử order O06 đã settled 2.500.000 VND và sau đó hoàn **100.000 VND**. Trong hợp đồng này:

- order O06 **vẫn là một đơn hợp lệ**;
- net value O06 là **2.400.000 VND**;
- số lượng order **không bị trừ một** do refund một phần.

Nếu sau này O06 được **hoàn toàn bộ và hủy giao dịch** thì công ty phải xác định rule có loại khỏi count hay không, và từ thời điểm nào. Không tự dùng công thức “tiền net=0 → chưa từng mua” khi **định nghĩa frequency là settled orders**.

## 4. Dữ liệu giả định: 12 tài khoản, 14 đơn hợp lệ

Tất cả tài khoản c01–c12 đã eligible từ **01/09/2026**. Chốt dữ liệu tại **01/12/2026 00:00 UTC**. Dưới đây là các order đã settled, với ngày settled ở **00:00 UTC** để dễ tính khoảng cách ngày.

### 4.1. Ledger đơn hợp lệ

| Order | Khách | Ngày settled UTC | Gross paid (VND) | Refund (VND) | Net paid (VND) |
| --- | --- | --- | ---: | ---: | ---: |
| O01 | c01 | 01/10 | 1.200.000 | 0 | 1.200.000 |
| O02 | c01 | 12/10 | 800.000 | 0 | 800.000 |
| O03 | c01 | 01/11 | 1.100.000 | 0 | 1.100.000 |
| O04 | c01 | 21/11 | 900.000 | 0 | 900.000 |
| O05 | c02 | 05/10 | 2.000.000 | 0 | 2.000.000 |
| O06 | c02 | 08/10 | 2.500.000 | **100.000** | **2.400.000** |
| O07 | c03 | 15/10 | 600.000 | 0 | 600.000 |
| O08 | c03 | 14/11 | 900.000 | **150.000** | **750.000** |
| O09 | c04 | 20/10 | 1.500.000 | 0 | 1.500.000 |
| O10 | c05 | 05/11 | 1.800.000 | 0 | 1.800.000 |
| O11 | c05 | 25/11 | 1.200.000 | 0 | 1.200.000 |
| O12 | c06 | 08/11 | 900.000 | 0 | 900.000 |
| O13 | c07 | 20/11 | 2.100.000 | 0 | 2.100.000 |
| O14 | c08 | 28/11 | 1.400.000 | 0 | 1.400.000 |
| **Tổng** | **8 buyers** | **14 orders** | **18.900.000** | **250.000** | **18.650.000** |

Có thêm hai bản ghi khác nhưng **không được đưa vào 14 đơn hợp lệ**: X15 của c09 vào 25/10 ở trạng thái `cancelled` (từng thu 1.000.000 VND và hoàn đủ 1.000.000 VND), X16 của c10 vào 26/11 ở trạng thái `pending` (chưa thu). c11 và c12 không có order record.

Raw log còn có **một retry của O06**, trùng `order_id` và business payload nhưng khác thời điểm nhận. Tổng raw rows = **17**, sau dedupe có **16 order business records**, lọc `settled` còn **14 order hợp lệ**.

### 4.2. Bảng theo tài khoản

| Account | Số đơn settled | Net paid VND | Đã mua lại tới cutoff? | Ghi chú |
| --- | ---: | ---: | --- | --- |
| **c01** | **4** | **4.000.000** | Có | Ba khoảng giữa các đơn |
| **c02** | **2** | **4.400.000** | Có | O06 refund một phần |
| **c03** | **2** | **1.350.000** | Có | Đơn thứ hai đúng ngày 30 |
| **c04** | **1** | **1.500.000** | Chưa quan sát | Đơn đầu từ 20/10 |
| **c05** | **2** | **3.000.000** | Có | Mua lại sau 20 ngày |
| **c06** | **1** | **900.000** | Chưa quan sát | Đơn đầu 08/11 |
| **c07** | **1** | **2.100.000** | Chưa quan sát | Đơn đầu 20/11 |
| **c08** | **1** | **1.400.000** | Chưa quan sát | Đơn đầu 28/11 |
| **c09–c12** | **0** | **0** | Không thuộc tập buyer | Giữ trong mẫu số eligible |
| **Tổng** | **14** | **18.650.000** | **4/8 observed repeat buyers** | **12 eligible accounts** |

Người chưa có đơn **không bị xóa khỏi bảng tài khoản**. Tuy nhiên khi tính **AOV mỗi order**, một tài khoản không có đơn **không đóng góp “đơn giá trị 0”**, vì không tồn tại order nào để lấy trung bình.

## 5. Tần suất mua (purchase frequency): chọn đúng mẫu số

### 5.1. Số đơn trung bình trên **người đã mua**

Gọi \(O\) là số order settled và \(B\) là số buyer duy nhất có ít nhất một order.

\[
\boxed{
\operatorname{Frequency}_{buyer}
=\frac{O}{B}.
}
\]

Toàn bộ lịch sử đã chốt của ví dụ:

\[
\boxed{
\operatorname{Frequency}_{buyer}
=\frac{14}{8}=1{,}75\text{ đơn/người mua}.
}
\]

Ý nghĩa: trung bình những khách đã có ít nhất một đơn đặt **1,75 đơn trong khoảng lịch sử được quan sát**. Đây **không** phải mỗi tài khoản có 1,75 đơn, vì bốn tài khoản chưa mua đã bị loại khỏi mẫu số.

### 5.2. Số đơn trung bình trên **mọi tài khoản eligible**

Nếu mục tiêu là “mỗi tài khoản đủ điều kiện mang lại bao nhiêu đơn?”:

\[
\boxed{
\operatorname{OrdersPerEligibleAccount}
=\frac{14}{12}\approx1{,}17\text{ đơn/tài khoản}.
}
\]

Đây là đại lượng khác, có mẫu số gồm cả bốn tài khoản không mua.

Tương tự:

\[
\boxed{
\operatorname{BuyerPenetration}
=\frac{8}{12}=66{,}67\%.
}
\]

Mối quan hệ kiểm tra:

\[
\frac{14}{12}
=\underbrace{\frac{8}{12}}_{\text{tỷ lệ tài khoản mua}}
\times
\underbrace{\frac{14}{8}}_{\text{đơn/người mua}}.
\]

Do đó muốn tăng số đơn trên eligible account có thể cần tăng **tỷ lệ có mua**, **tần suất trong những người đã mua**, hoặc cả hai. Phương trình này là **phân rã đại số**, không chứng minh một chiến dịch sẽ tạo ra tăng trưởng.

### 5.3. Người mua lại khác đơn mua lại

Gọi **repeat buyer** là người có **≥2 đơn settled** trong lịch sử đủ đầy đến cutoff.

- Repeat buyers: **c01, c02, c03, c05** ⇒ **4/8 = 50%** trong buyers.
- Mỗi buyer có một **first order**: tổng **8 first orders**.
- Các order còn lại là **repeat orders**: \(14-8=\boxed{6}\).

Vì vậy:

\[
\boxed{
\operatorname{RepeatOrderShare}
=\frac{6}{14}\approx42{,}86\%.
}
\]

**50% repeat-buyer rate khác 42,86% repeat-order share**. c01 có ba repeat orders nhưng chỉ là **một repeat buyer**.

**Chú ý về follow-up:** số 4/8 là **đã quan sát mua lại tới cutoff**, không phải “xác suất sẽ mua lại trong 30 ngày”. c08 vừa mua lần đầu 28/11, còn đúng **3 ngày** theo dõi trước cutoff; người này chưa có đủ cơ hội 30 ngày như c01.

### 5.4. “Monthly purchase frequency” cần period rõ

Trong tháng 11:

- **8 đơn hợp lệ**;
- **6 buyers** (c01, c03, c05, c06, c07, c08);
- **12 eligible accounts**.

Do đó:

\[
\frac{8}{6}\approx1{,}33
\quad\text{đơn/người có mua tháng 11},
\]

\[
\frac{8}{12}\approx0{,}67
\quad\text{đơn/tài khoản eligible tháng 11}.
\]

Trong tháng 10 có **6 đơn** từ **4 buyers** ⇒ **1,50 đơn/buyer tháng 10**. Việc so 1,50 với 1,33 có thể phản ánh **mix người mua và thời gian**, không tự là thay đổi hành vi của cùng một cohort.

## 6. Giá trị đơn hàng trung bình (Average Order Value)

### 6.1. AOV đúng cấp order

Với mỗi order settled có net value \(V_i^{net}\):

\[
\boxed{
AOV_{net}
=\frac{\sum_i V_i^{net}}{\#\{\text{đơn settled}\}}.
}
\]

Trong dữ liệu:

\[
\boxed{
AOV_{net}
=\frac{18.650.000}{14}
\approx1.332.143\text{ VND/đơn}.
}
\]

Nếu đo **gross paid AOV**:

\[
\boxed{
AOV_{gross}
=\frac{18.900.000}{14}
=\boxed{1.350.000\text{ VND/đơn}}.
}
\]

Chênh lệch hai AOV là:

\[
\frac{250.000}{14}
\approx17.857\text{ VND/đơn}.
\]

**Cả hai phép tính hợp lệ khi được đặt tên đúng**. Nhưng nếu dashboard tháng trước dùng gross, tháng sau chuyển net mà giữ nhãn “AOV”, xu hướng sẽ bị sai chỉ vì đổi công thức.

### 6.2. AOV theo tháng

| Tháng | Settled orders | Buyers | Gross paid | Refunds | Net paid | Net-paid AOV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **10/2026** | 6 | 4 | 8.600.000 | 100.000 | **8.500.000** | **1.416.667** |
| **11/2026** | 8 | 6 | 10.300.000 | 150.000 | **10.150.000** | **1.268.750** |
| **Tổng** | **14** | **8 buyer duy nhất** | **18.900.000** | **250.000** | **18.650.000** | **1.332.143** |

**Quan trọng:** dòng tổng có **8 buyer duy nhất** chứ không phải \(4+6=10\), vì c01 và c03 mua ở cả hai tháng. Nếu cộng số buyer tháng 10 và tháng 11, hai người này bị đếm lặp.

AOV tháng 11 thấp hơn tháng 10:

\[
\left(
\frac{1.268.750}{8.500.000/6}-1
\right)\times100\%
\approx-10{,}44\%.
\]

Không được kết luận “khách giảm sức mua 10,44%” từ đó: AOV có thể giảm do **cơ cấu loại phòng, ưu đãi, tỷ lệ refund, kênh traffic và nhóm buyer** đổi. Cần phân rã mix/price/refund và kiểm tra kích thước mẫu trước khi đề xuất hành động.

### 6.3. Trung bình AOV từng người mua khác AOV toàn bộ order

AOV riêng của tám buyers:

| Buyer | Net paid VND | Số order | Net AOV riêng VND |
| --- | ---: | ---: | ---: |
| c01 | 4.000.000 | 4 | 1.000.000 |
| c02 | 4.400.000 | 2 | 2.200.000 |
| c03 | 1.350.000 | 2 | 675.000 |
| c04 | 1.500.000 | 1 | 1.500.000 |
| c05 | 3.000.000 | 2 | 1.500.000 |
| c06 | 900.000 | 1 | 900.000 |
| c07 | 2.100.000 | 1 | 2.100.000 |
| c08 | 1.400.000 | 1 | 1.400.000 |
| **Trung bình không trọng số các AOV cá nhân** | | | **1.409.375** |

**1.409.375 VND** là *mean customer AOV*: mỗi buyer đóng góp **một trọng số ngang nhau**. **1.332.143 VND** là *AOV theo order*: khách có nhiều đơn đóng góp nhiều hơn.

\[
\frac{1}{8}\sum_{u\text{ đã mua}}\frac{V_u}{O_u}
\neq
\frac{\sum_u V_u}{\sum_u O_u}
\]

nói chung. Không nói một trong hai phép tính “sai” khi cả hai đều có ý nghĩa khác nhau; **chọn estimand phù hợp** rồi đặt tên rõ.

### 6.4. “Giá trị bình quân trên account” khác AOV

Nếu chia net paid cho **12 eligible accounts**:

\[
\boxed{
\text{NetPaidPerEligibleAccount}
=\frac{18.650.000}{12}
\approx1.554.167\text{ VND/account}.
}
\]

Nếu chia cho **8 buyers**:

\[
\boxed{
\text{NetPaidPerBuyer}
=\frac{18.650.000}{8}
=\boxed{2.331.250\text{ VND/buyer}}.
}
\]

Cả hai có đơn vị **VND/account hoặc VND/buyer**, không phải VND/order. Chúng vẫn chỉ là **giá trị đã quan sát trong kỳ**, không phải **lifetime value dự kiến**.

## 7. Chu kỳ mua lại: từ lịch sử order đến khoảng cách

### 7.1. Khoảng cách giữa hai order liên tiếp

Sắp order settled theo:

1. `user_id`;
2. `order_at_utc` tăng dần;
3. `order_id` dùng để sort ổn định khi timestamp bằng nhau.

Với người \(u\), khoảng cách giữa order thứ \(k\) và \(k+1\):

\[
\boxed{
\Delta_{u,k}
=\frac{t_{u,k+1}-t_{u,k}}{24\text{ giờ}}.
}
\]

Đơn vị “ngày” ở bài là **24 giờ thực**, không phải số lần chuyển qua mốc ngày địa phương. Nếu hai order xảy ra cùng timestamp, \(\Delta=0\) có thể là dữ liệu hợp lệ cho hai giao dịch tức thời hoặc là dấu hiệu retry/duplicate cần QA; không tự loại/giữ mà thiếu contract.

### 7.2. Các khoảng cách từ dữ liệu

| Buyer | Ngày order hợp lệ | Các khoảng liên tiếp (ngày) |
| --- | --- | --- |
| **c01** | 01/10, 12/10, 01/11, 21/11 | **11, 20, 20** |
| **c02** | 05/10, 08/10 | **3** |
| **c03** | 15/10, 14/11 | **30** |
| **c05** | 05/11, 25/11 | **20** |
| c04, c06, c07, c08 | Chỉ một order | **Chưa có khoảng liên tiếp quan sát** |

Sáu khoảng đã nhìn thấy là:

\[
\{3,\ 11,\ 20,\ 20,\ 20,\ 30\}\text{ ngày}.
\]

Vì vậy:

\[
\boxed{
\operatorname{MeanObservedGap}
=\frac{3+11+20+20+20+30}{6}
=\frac{104}{6}
\approx17{,}33\text{ ngày},
}
\]

\[
\boxed{
\operatorname{MedianObservedGap}=20\text{ ngày}.
}
\]

Đây là **trung bình/median trên sáu khoảng đã quan sát**, nên c01 với ba khoảng có **trọng số ba lần** so c02 với một khoảng. Còn những người chỉ mới có một order **không đóng góp khoảng mua lại**.

### 7.3. Thời gian từ order đầu tới order thứ hai

Nếu mỗi buyer chỉ đóng góp **một first-to-second gap**:

- c01: 11 ngày;
- c02: 3 ngày;
- c03: 30 ngày;
- c05: 20 ngày.

\[
\boxed{
\operatorname{MeanFirstToSecondObserved}
=\frac{11+3+30+20}{4}
=16\text{ ngày},
}
\]

\[
\boxed{
\operatorname{MedianFirstToSecondObserved}
=\frac{11+20}{2}
=15{,}5\text{ ngày}.
}
\]

**16 ngày** không mâu thuẫn với **17,33 ngày** ở trên: một số dùng **bốn khách có quan sát đơn thứ hai**, số kia dùng **sáu cặp order liên tiếp**, trong đó c01 góp ba khoảng.

### 7.4. Lỗi chọn mẫu người “đã mua lại”

Nếu chỉ tính mean/median trên khách có ≥2 order, những người đang chờ mua lại bị loại. Chẳng hạn:

- c06 mua lần đầu 08/11, mới có **23 ngày** đến cutoff;
- c07 mua lần đầu 20/11, mới có **11 ngày**;
- c08 mua lần đầu 28/11, mới có **3 ngày**.

Không thể nói họ **“sẽ không mua lần hai”**, cũng không thể coi chu kỳ của họ là 23/11/3 ngày, vì chưa có đơn thứ hai.

Mean gap trên observed repeaters thường trả lời câu hỏi **điều kiện**: “trong các lần mua lại đã nhìn thấy, thời gian khoảng bao lâu?”. Nó **không phải ước lượng không thiên lệch hiển nhiên** cho toàn bộ buyer cohort nếu nhiều người chưa đủ follow-up hoặc có khả năng sẽ không bao giờ mua lại.

## 8. Repeat purchase trong 30 ngày: cohort đã trưởng thành

### 8.1. Chọn anchor và horizon

**Anchor của từng buyer:** thời điểm **đơn settled đầu tiên** trong lịch sử được coi đầy đủ.

**Outcome:** có **đơn settled thứ hai** với:

\[
0<t_2-t_1\le30\text{ ngày}.
\]

**Maturity:** tại cutoff cần:

\[
t_{\mathrm{first}}+30\text{ ngày}
\le t_{\mathrm{cutoff}}.
\]

Trong ví dụ, **đơn thứ hai đúng ngày +30 được tính**; đây là quy ước inclusive được chốt. Nếu pipeline dùng khoảng nửa mở, có thể chọn \(<30\) thay thế nhưng phải đổi cả bảng, code và nhãn metric.

### 8.2. Bảng first-to-second và thời gian theo dõi

| Buyer | First order | Second order | Gap tới second | Follow-up tại 01/12 | Đủ 30 ngày? | Repeat ≤30d |
| --- | --- | --- | ---: | ---: | --- | --- |
| c01 | 01/10 | 12/10 | **11** | **61** | Có | Có |
| c02 | 05/10 | 08/10 | **3** | **57** | Có | Có |
| c03 | 15/10 | 14/11 | **30** | **47** | Có | **Có, đúng biên** |
| c04 | 20/10 | Chưa | — | **42** | Có | Không |
| c05 | 05/11 | 25/11 | **20** | **26** | **Chưa** | **Đã thấy repeat trước 30d** |
| c06 | 08/11 | Chưa | — | **23** | **Chưa** | Chưa xác định 30d |
| c07 | 20/11 | Chưa | — | **11** | **Chưa** | Chưa xác định 30d |
| c08 | 28/11 | Chưa | — | **3** | **Chưa** | Chưa xác định 30d |

**Điểm tinh tế:** c05 đã mua lần hai vào ngày 20, nên biết người này **thực sự đạt outcome ≤30 ngày** dù cohort theo cách complete-window **chưa đủ 30 ngày theo dõi** tại cutoff. Khi tính **mature-only 30-day rate**, ta vẫn chỉ dùng **những first buyers có đủ 30 ngày**, gồm c01–c04. Đây là lựa chọn estimand dễ giải thích nhưng bỏ bớt thông tin từ c05. **Time-to-event/Kaplan–Meier** có thể tận dụng phần quan sát ấy dưới giả định.

### 8.3. Ba cách tính không nên đánh đồng

**Cách A — observed-ever repeat buyers:**

\[
\boxed{
\frac{4}{8}=50\%
}
\]

Dùng tất cả buyers, event đã nhìn thấy tới cutoff, bất kể first purchase date; không phải “30-day repeat probability”.

**Cách B — mature-only 30-day repeat rate:**

Chỉ gồm **c01, c02, c03, c04**, trong đó ba người mua lần hai trong 30 ngày:

\[
\boxed{
\frac{3}{4}=75\%.
}
\]

Đây là tỷ lệ **theo cohort đã đủ cơ hội 30 ngày**. Với dữ liệu thật, những người mua lần đầu sớm hơn có thể khác người mua lần đầu muộn hơn, nên 75% không tự đại diện cho mọi người mới mua.

**Cách C — Kaplan–Meier với right censoring:** dùng cả **8 first buyers**, tận dụng ngày mua lại quan sát của c05 và thời gian theo dõi của c06/c07/c08, dưới **giả định censoring độc lập và dữ liệu giao dịch đầy đủ**. Bài sẽ tính được **72,66%** tới ngày 30; đó là một **ước lượng khác**, không phải 75% bị tính sai.

## 9. Right censoring và Kaplan–Meier cho lần mua lại đầu tiên

### 9.1. Hai biến quan sát

Gọi \(T_i\) là thời gian từ **đơn đầu** tới **đơn thứ hai** của buyer \(i\), nếu có. Với cửa sổ \(\tau=30\) ngày và ngày chốt, thời gian theo dõi tối đa:

\[
C_i
=\min\left(30,\;
\frac{t_{\mathrm{cutoff}}-t_{\mathrm{first},i}}
{24\text{ giờ}}\right).
\]

Ta quan sát:

\[
\boxed{
X_i=\min(T_i,C_i),
\qquad
\delta_i=\mathbf{1}\{T_i\le C_i\}.
}
\]

- \(\delta_i=1\): **đã quan sát** đơn thứ hai trong thời gian theo dõi.
- \(\delta_i=0\): chưa thấy đơn thứ hai trước khi hết thời gian quan sát ⇒ **right-censored**.

Với buyer không mua lần hai nhưng đã đủ 30 ngày, ta có thể censor tại **30 ngày** vì mục tiêu là F(30). Điều này **không khẳng định họ không bao giờ mua lại sau ngày 30**.

### 9.2. Dữ liệu time-to-second-order

| Buyer | \(X_i\) (ngày) | \(\delta_i\) | Giải thích |
| --- | ---: | ---: | --- |
| c01 | 11 | 1 | Second order ngày 11 |
| c02 | 3 | 1 | Second order ngày 3 |
| c03 | 30 | 1 | Second order đúng ngày 30 |
| c04 | 30 | 0 | Chưa second order trong 30d |
| c05 | 20 | 1 | Second order ngày 20, dù chưa đủ 30d follow-up |
| c06 | 23 | 0 | Chưa second order trước cutoff |
| c07 | 11 | 0 | Chưa second order trước cutoff |
| c08 | 3 | 0 | Chưa second order trước cutoff |

Có **4 observed repeat events** và **4 censored durations**. Với dữ liệu làm tròn ngày, event và censor có thể xảy ra **cùng thời lượng** (ngày 3, 11 và 30) nhưng thuộc **những buyers khác nhau**.

### 9.3. Risk set và product-limit

Với mỗi thời điểm \(t_j\):

- \(n_j\) là buyer **còn at risk ngay trước** \(t_j\);
- \(d_j\) là số second-order events tại \(t_j\);
- \(c_j\) là số censored tại \(t_j\).

Kaplan–Meier:

\[
\boxed{
\widehat S(t)
=\prod_{t_j\le t}\left(1-\frac{d_j}{n_j}\right),
\qquad
\widehat F(t)=1-\widehat S(t).
}
\]

Ở đây \(S(t)\) là xác suất **chưa có đơn thứ hai trước/tới thời điểm t** theo định nghĩa time-to-event; \(F(t)\) là xác suất tích lũy **đã có đơn thứ hai trong t ngày**, **không phải retention hoạt động hoặc xác suất còn sử dụng app**.

| Thời lượng | At risk trước t | Second-order events | Censored | \(\widehat S(t)\) | \(\widehat F(t)\) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **3** | 8 | 1 | 1 | \(7/8=0{,}875\) | **12,50%** |
| **11** | 6 | 1 | 1 | \(35/48\approx0{,}72917\) | **27,08%** |
| **20** | 4 | 1 | 0 | \(35/64\approx0{,}54688\) | **45,31%** |
| **23** | 3 | 0 | 1 | \(35/64\approx0{,}54688\) | **45,31%** |
| **30** | 2 | 1 | 1 | \(35/128\approx0{,}27344\) | **72,66%** |

Vì có một event và một censor **cùng thời lượng** ở ngày 3, risk set 8 được dùng để tính event, **sau đó** mới loại người bị censor khỏi tập nguy cơ của thời điểm tiếp theo. Tương tự tại ngày 11 và 30.

\[
\widehat S(30)
=\frac78\times\frac56\times\frac34\times\frac12
=\boxed{\frac{35}{128}},
\]

\[
\boxed{
\widehat F(30)=1-\frac{35}{128}
=\frac{93}{128}
=\boxed{72{,}66\%}.
}
\]

### 9.4. Điều kiện để đọc KM đúng

**Independent/non-informative censoring** là giả định cốt lõi. Trong bộ ví dụ, buyer mua lần đầu muộn hơn có ít thời gian theo dõi và **có thể có hành vi khác buyer mua sớm**. Censoring do cutoff hành chính **không tự động độc lập** với chu kỳ mua lại nếu tháng mua đầu, kênh acquisition, mùa du lịch hay chiến dịch thay đổi.

Cần kiểm tra:

- cohort ngày/tháng của **first purchase**;
- kênh acquisition và market;
- loại chỗ ở, loại giao dịch và giá trị order;
- mất event khi đổi ID/device;
- chính sách hoàn/hủy và trạng thái thanh toán;
- booking đến muộn và độ đầy đủ lịch sử.

Đường KM trong bài **chỉ có 8 buyers** và tại ngày 30 còn **2 buyers trong risk set**. Một event ngày 30 làm đường ước lượng nhảy lớn; không đọc **72,66%** như một dự báo chính xác, và không tự vẽ F(60)/F(90) từ đường đã censor ở 30 ngày.

### 9.5. Người không bao giờ mua lại, competing risks và mean cycle

Một số account có thể **không bao giờ có đơn thứ hai** hoặc đóng tài khoản vĩnh viễn trước khi mua lại. Điều đó khác với người chưa đủ quan sát. Nếu đóng account thực sự ngăn khả năng repeat purchase, sự kiện đó có thể là **competing risk**; coi nó như right censoring độc lập và đọc \(1-S_{\mathrm{KM}}\) như cumulative incidence có thể tạo sai lệch.

Nếu muốn **mean time to second order** trên toàn population, cần theo dõi dài, hiểu cơ chế không bao giờ lặp lại và giả định mô hình; trung bình trên người đã repeat **không đủ** để suy mean population. Có thể dùng **restricted mean time without second order** ở horizon chốt trước, nhưng phải diễn giải là *thời gian chờ được chặn*, không phải mean trên người đã repeat.

## 10. Phân tích theo tháng: volume, frequency, AOV và mix

Giá trị tiền thu ròng trong tháng có một phân rã đơn giản:

\[
\boxed{
\text{Net paid value}
=\text{Eligible accounts}
\times\frac{\text{Buyers}}{\text{Eligible}}
\times\frac{\text{Orders}}{\text{Buyers}}
\times\frac{\text{Net paid value}}{\text{Orders}}.
}
\]

Đây là đẳng thức đại số theo **cùng kỳ, cùng population, cùng chính sách đơn hàng**. Nếu dùng buyer tháng 10 với order tháng 11, hoặc doanh thu theo lưu trú tháng 11 nhưng đơn theo ngày booking, phép phân rã sẽ không còn cùng estimand.

### 10.1. Tháng 10 so với tháng 11

| Metric | Tháng 10 | Tháng 11 |
| --- | ---: | ---: |
| Eligible accounts | 12 | 12 |
| Buyers trong tháng | **4** | **6** |
| Buyer penetration | **33,33%** | **50,00%** |
| Settled orders | **6** | **8** |
| Orders per buyer trong tháng | **1,50** | **1,33** |
| Net paid value | **8,50 triệu** | **10,15 triệu** |
| Net-paid AOV | **1,417 triệu** | **1,269 triệu** |

Tổng net paid tháng 11 **cao hơn** tháng 10 khoảng **19,41%**, nhưng AOV **thấp hơn** khoảng **10,44%**. Điều này **không mâu thuẫn**: số buyer và order tăng, trong khi giá trị bình quân/order giảm.

Cần hỏi tiếp:

- Có nhiều buyer mới chọn đơn giá thấp hơn không?
- Có thay đổi ưu đãi, phí, độ dài kỳ lưu trú, loại phòng hay refund không?
- Tỷ trọng kênh paid/organic hoặc thị trường thay đổi không?
- Có đủ dữ liệu booking/refund ở cả hai tháng và cùng thời điểm chốt không?
- Các tháng có sự kiện mùa vụ/khuyến mãi khác nhau không?

Không gán toàn bộ biến động cho “khách mua rẻ đi” nếu thiếu phân rã và dữ liệu chất lượng.

### 10.2. First orders và repeat orders trong tháng

Trong tháng 11 có **8 orders**:

- **4 first-ever orders**: c05, c06, c07, c08.
- **4 repeat orders**: c01 hai đơn (O03/O04), c03 một đơn (O08), c05 một đơn (O11).

Do đó repeat-order share **trong tháng 11** là:

\[
\frac48=\boxed{50\%}.
\]

Đây **không** phải tỷ lệ người mua tháng 11 sẽ mua lại, và cũng không phải repeat-buyer rate của cohort first-buyers tháng 11. Một order thứ hai của c05 có thể được đếm cùng tháng first order, còn c01 có repeat liên tháng.

## 11. RFM và sự tập trung giá trị: làm sao tránh diễn giải quá mức?

### 11.1. Ba thành phần

Với cùng snapshot:

- **R (recency):** thời gian từ **order hợp lệ gần nhất** tới cutoff.
- **F (frequency):** số order hợp lệ trong một cửa sổ xác định.
- **M (monetary):** tổng net paid value trong cùng cửa sổ.

Ví dụ c01 có bốn order, last order 21/11 nên recency tại 01/12 là **10 ngày**, tổng net 4.000.000 VND. c02 có hai order và last order 08/10 nên recency là **54 ngày**, tổng net 4.400.000 VND.

**Không áp RFM giống nhau cho người chưa bao giờ mua**: recency from last purchase của c09–c12 là **NA/not applicable**, không phải 0 ngày hoặc vô hạn một cách tùy tiện. Có thể tạo nhóm **non-buyer** tách biệt.

### 11.2. Tập trung doanh thu không phải CLV

Hai buyers có net paid lớn nhất:

- c02: **4.400.000 VND**;
- c01: **4.000.000 VND**.

Tổng:

\[
\frac{8.400.000}{18.650.000}
\approx\boxed{45{,}04\%}
\]

giá trị net của tám buyers trong ví dụ. Đây là **concentration của giá trị đã quan sát**, không chứng minh hai khách có **CLV cao nhất** hay đáng được ưu ái nhất. CLV cần horizon, tỷ lệ margin, churn/retention, discounting và các giả định riêng; tổng đã thanh toán chưa cho biết chi phí phục vụ hoặc khả năng mua về sau.

## 12. Thực hành Python: từ ledger đến frequency, AOV và time-to-repeat

Các ô code dùng **pandas, NumPy và matplotlib**, tự tạo dữ liệu giả định. Không cần file ngoài hay truy cập Internet. Hãy chạy theo thứ tự; assertion thể hiện **kết quả dự kiến**, chưa được xác nhận bằng việc thực thi trong lượt viết Markdown.

### Ô 1 — Chốt cutoff và dựng population đủ điều kiện

~~~python
import numpy as np
import pandas as pd

AS_OF_UTC = pd.Timestamp("2026-12-01T00:00:00Z")
ELIGIBLE_SINCE_UTC = pd.Timestamp("2026-09-01T00:00:00Z")
REPEAT_HORIZON_DAYS = 30
METRIC_VERSION = "settled_netpaid_repeat_utc_v1"

accounts = pd.DataFrame({
    "user_id": [f"c{i:02d}" for i in range(1, 13)],
    "eligible_since_utc": [ELIGIBLE_SINCE_UTC] * 12,
    "eligible": [True] * 12,
})

assert accounts["user_id"].is_unique
assert len(accounts) == 12
assert accounts["eligible_since_utc"].lt(AS_OF_UTC).all()
assert REPEAT_HORIZON_DAYS == 30

print("Metric:", METRIC_VERSION)
print("Snapshot:", AS_OF_UTC)
print("Eligible accounts:", len(accounts))
~~~

**Không tạo population từ bảng đơn.** Nếu dùng `DISTINCT user_id` trong bảng order làm eligible account list, c09–c12 biến mất và buyer penetration sẽ **bị đẩy lên 100%** giả.

### Ô 2 — Tạo 16 order business records, trong đó 14 settled

~~~python
order_specs = [
    # order_id, user_id, event date, status, paid, refund
    ("O01", "c01", "2026-10-01", "settled", 1200000,       0),
    ("O02", "c01", "2026-10-12", "settled",  800000,       0),
    ("O03", "c01", "2026-11-01", "settled", 1100000,       0),
    ("O04", "c01", "2026-11-21", "settled",  900000,       0),

    ("O05", "c02", "2026-10-05", "settled", 2000000,       0),
    ("O06", "c02", "2026-10-08", "settled", 2500000,  100000),

    ("O07", "c03", "2026-10-15", "settled",  600000,       0),
    ("O08", "c03", "2026-11-14", "settled",  900000,  150000),

    ("O09", "c04", "2026-10-20", "settled", 1500000,       0),

    ("O10", "c05", "2026-11-05", "settled", 1800000,       0),
    ("O11", "c05", "2026-11-25", "settled", 1200000,       0),

    ("O12", "c06", "2026-11-08", "settled",  900000,       0),
    ("O13", "c07", "2026-11-20", "settled", 2100000,       0),
    ("O14", "c08", "2026-11-28", "settled", 1400000,       0),

    ("X15", "c09", "2026-10-25", "cancelled",1000000,1000000),
    ("X16", "c10", "2026-11-26", "pending",        0,       0),
]

orders = pd.DataFrame(order_specs, columns=[
    "order_id", "user_id", "order_date",
    "status", "paid_vnd", "refunded_vnd",
])
orders["order_at_utc"] = pd.to_datetime(
    orders["order_date"], utc=True
)
orders["received_at_utc"] = (
    orders["order_at_utc"] + pd.Timedelta(hours=2)
)

assert len(orders) == 16
assert orders["order_id"].is_unique
assert orders["status"].value_counts().to_dict() == {
    "settled": 14, "cancelled": 1, "pending": 1
}
assert orders["order_at_utc"].lt(AS_OF_UTC).all()
assert orders["user_id"].isin(accounts["user_id"]).all()

print(orders.to_string(index=False))
~~~

Các order `X15` và `X16` có thật trong **ledger ví dụ**, nhưng **không thuộc tập settled orders** của metric. Không tính mọi order row như một lần mua thành công.

### Ô 3 — Mô phỏng retry order và chống trùng khóa nghiệp vụ

~~~python
retry = orders.loc[
    orders["order_id"].eq("O06")
].copy()
assert len(retry) == 1

# Cùng order ID, cùng business payload;
# log lại với thời điểm pipeline nhận muộn hơn.
retry["received_at_utc"] += pd.Timedelta(days=2)

raw_orders = (
    pd.concat([orders, retry], ignore_index=True)
    .sample(frac=1, random_state=33)
    .reset_index(drop=True)
)

assert len(raw_orders) == 17
assert raw_orders["order_id"].duplicated().sum() == 1

business_fields = [
    "user_id", "order_at_utc", "status",
    "paid_vnd", "refunded_vnd",
]
payload_variants = (
    raw_orders.groupby("order_id")[business_fields]
    .nunique(dropna=False)
)
assert payload_variants.le(1).all().all()

canonical_orders = (
    raw_orders.sort_values(
        ["received_at_utc", "order_id"],
        kind="mergesort",
    )
    .drop_duplicates("order_id", keep="first")
    .reset_index(drop=True)
)

assert len(canonical_orders) == 16
assert canonical_orders["order_id"].is_unique

print("Raw rows:", len(raw_orders))
print("Canonical business orders:", len(canonical_orders))
~~~

**Quy tắc demo:** duplicate của cùng order ID có payload business giống nhau. Nếu một order ID có nhiều **status transitions** khác nhau, không được tùy tiện giữ bản nhận sớm nhất rồi bỏ các cập nhật; phải xây trạng thái **as-of** từ event stream hoặc bảng status chuẩn.

### Ô 4 — Lọc settled, kiểm tra refund và đơn vị tiền

~~~python
ledger = canonical_orders.loc[
    canonical_orders["status"].eq("settled")
    & canonical_orders["order_at_utc"].lt(AS_OF_UTC)
].copy()

ledger["net_vnd"] = (
    ledger["paid_vnd"] - ledger["refunded_vnd"]
)

assert len(ledger) == 14
assert ledger["order_id"].is_unique
assert ledger["paid_vnd"].ge(0).all()
assert ledger["refunded_vnd"].ge(0).all()
assert (
    ledger["refunded_vnd"] <= ledger["paid_vnd"]
).all()
assert ledger["net_vnd"].ge(0).all()
assert ledger["user_id"].nunique() == 8

total_paid = int(ledger["paid_vnd"].sum())
total_refund = int(ledger["refunded_vnd"].sum())
total_net = int(ledger["net_vnd"].sum())

assert total_paid == 18_900_000
assert total_refund == 250_000
assert total_net == 18_650_000

print("Paid:", total_paid, "VND")
print("Refund:", total_refund, "VND")
print("Net paid:", total_net, "VND")
~~~

Trong dữ liệu thật, tiền **không dùng float để lưu giá trị ghi sổ**; có thể dùng integer đơn vị nhỏ nhất hoặc Decimal. Nếu nhiều currency, không cộng trực tiếp VND với USD. Các khoản refund cũng cần as-of cutoff nhất quán.

### Ô 5 — Purchase frequency, penetration và AOV tổng

~~~python
n_eligible = len(accounts)
n_buyers = ledger["user_id"].nunique()
n_orders = len(ledger)

orders_per_buyer = n_orders / n_buyers
orders_per_eligible = n_orders / n_eligible
buyer_penetration = n_buyers / n_eligible

gross_paid_aov = total_paid / n_orders
net_paid_aov = total_net / n_orders
net_paid_per_buyer = total_net / n_buyers
net_paid_per_eligible = total_net / n_eligible

assert (n_eligible, n_buyers, n_orders) == (12, 8, 14)
assert np.isclose(orders_per_buyer, 1.75)
assert np.isclose(orders_per_eligible, 14 / 12)
assert np.isclose(buyer_penetration, 8 / 12)
assert np.isclose(gross_paid_aov, 1_350_000)
assert np.isclose(net_paid_aov, 18_650_000 / 14)
assert np.isclose(net_paid_per_buyer, 2_331_250)

# Phân rã orders/account = penetration × orders/buyer.
assert np.isclose(
    orders_per_eligible,
    buyer_penetration * orders_per_buyer,
)

print("Orders/buyer:", orders_per_buyer)
print("Buyer penetration:", buyer_penetration)
print("Net-paid AOV (VND/order):", round(net_paid_aov))
~~~

Một **đơn** có thể có giá trị 0 net nếu policy vẫn giữ settled sau full refund; ở bộ ví dụ không có trường hợp đó. Không âm thầm đổi mẫu số khi gặp refund mà không cập nhật contract.

### Ô 6 — Một hàng/account và khách không mua không bị xóa

~~~python
customer_values = (
    ledger.groupby("user_id")
    .agg(
        n_orders=("order_id", "nunique"),
        net_vnd=("net_vnd", "sum"),
        gross_vnd=("paid_vnd", "sum"),
        first_order_at=("order_at_utc", "min"),
        last_order_at=("order_at_utc", "max"),
    )
    .reset_index()
)

customer_table = accounts.merge(
    customer_values,
    on="user_id",
    how="left",
    validate="one_to_one",
)

for column in ["n_orders", "net_vnd", "gross_vnd"]:
    customer_table[column] = (
        customer_table[column].fillna(0).astype(int)
    )

customer_table["has_purchased"] = (
    customer_table["n_orders"] >= 1
)
customer_table["has_repeat_purchase"] = (
    customer_table["n_orders"] >= 2
)
customer_table["aov_per_buyer"] = (
    customer_table["net_vnd"]
    / customer_table["n_orders"].replace(0, np.nan)
)

assert len(customer_table) == 12
assert customer_table["user_id"].is_unique
assert customer_table["has_purchased"].sum() == 8
assert customer_table["has_repeat_purchase"].sum() == 4
assert customer_table["n_orders"].sum() == 14
assert customer_table["net_vnd"].sum() == 18_650_000
assert customer_table["aov_per_buyer"].isna().sum() == 4

mean_of_customer_aovs = (
    customer_table["aov_per_buyer"].mean()
)
assert np.isclose(mean_of_customer_aovs, 1_409_375)

print(customer_table[[
    "user_id", "n_orders", "net_vnd",
    "has_repeat_purchase", "aov_per_buyer",
]].to_string(index=False))
~~~

Không điền `aov_per_buyer=0` cho khách không mua rồi lấy trung bình của 12 account; đó sẽ biến một giá trị **không xác định do không có order** thành một con số 0 có ý nghĩa khác.

### Ô 7 — Repeat buyers và repeat orders là hai chỉ số

~~~python
repeat_buyers = int(
    customer_table["has_repeat_purchase"].sum()
)
observed_buyers = int(
    customer_table["has_purchased"].sum()
)

repeat_buyer_share = repeat_buyers / observed_buyers

# Mỗi buyer có một first order.
first_order_count = observed_buyers
repeat_order_count = n_orders - first_order_count
repeat_order_share = repeat_order_count / n_orders

assert repeat_buyers == 4
assert observed_buyers == 8
assert np.isclose(repeat_buyer_share, 0.5)
assert repeat_order_count == 6
assert np.isclose(repeat_order_share, 6 / 14)

print("Ever observed repeat buyers:", f"{repeat_buyers}/8")
print("Repeat orders among all orders:", f"{repeat_order_count}/14")
~~~

**Observed-ever repeat** không chốt cửa sổ 30 ngày từ lần đầu và có bias do người mua sớm có nhiều thời gian quan sát. Đừng gắn nhãn nó thành **D30 repeat**.

### Ô 8 — Monthly KPIs và kiểm tra buyer trùng hai tháng

~~~python
ledger["order_month"] = (
    ledger["order_at_utc"].dt.strftime("%Y-%m")
)

monthly = (
    ledger.groupby("order_month")
    .agg(
        n_orders=("order_id", "nunique"),
        n_buyers=("user_id", "nunique"),
        gross_paid_vnd=("paid_vnd", "sum"),
        refunded_vnd=("refunded_vnd", "sum"),
        net_paid_vnd=("net_vnd", "sum"),
    )
    .sort_index()
)

monthly["net_aov_vnd"] = (
    monthly["net_paid_vnd"] / monthly["n_orders"]
)
monthly["orders_per_buyer"] = (
    monthly["n_orders"] / monthly["n_buyers"]
)
monthly["buyer_penetration"] = (
    monthly["n_buyers"] / len(accounts)
)

assert monthly.index.tolist() == ["2026-10", "2026-11"]
assert monthly["n_orders"].tolist() == [6, 8]
assert monthly["n_buyers"].tolist() == [4, 6]
assert monthly["net_paid_vnd"].tolist() == [
    8_500_000, 10_150_000
]
assert np.isclose(
    monthly.loc["2026-11", "net_aov_vnd"], 1_268_750
)
assert monthly["n_buyers"].sum() == 10
assert ledger["user_id"].nunique() == 8

print(monthly.round(3).to_string())
~~~

Tổng **4+6=10 buyer-months** không bằng **8 unique buyers** trên cả hai tháng. c01/c03 mua ở hai tháng, được đếm một lần mỗi tháng nhưng chỉ một lần toàn lịch sử.

### Ô 9 — First orders và repeat orders trong tháng 11

~~~python
ordered = (
    ledger.sort_values(
        ["user_id", "order_at_utc", "order_id"],
        kind="mergesort",
    )
    .reset_index(drop=True)
)

ordered["order_rank"] = (
    ordered.groupby("user_id").cumcount() + 1
)
ordered["is_repeat_order"] = ordered["order_rank"] >= 2
ordered["order_month"] = (
    ordered["order_at_utc"].dt.strftime("%Y-%m")
)

november_orders = ordered.loc[
    ordered["order_month"].eq("2026-11")
]

n_nov_first = int(
    november_orders["order_rank"].eq(1).sum()
)
n_nov_repeat = int(
    november_orders["is_repeat_order"].sum()
)

assert (n_nov_first, n_nov_repeat) == (4, 4)
assert len(november_orders) == 8

# Các first buyers tháng 11: c05,c06,c07,c08.
nov_first_buyers = sorted(
    november_orders.loc[
        november_orders["order_rank"].eq(1), "user_id"
    ].tolist()
)
assert nov_first_buyers == ["c05", "c06", "c07", "c08"]

print("November first orders:", n_nov_first)
print("November repeat orders:", n_nov_repeat)
~~~

**First order** ở đây nghĩa là first order trong **lịch sử nguồn được coi đầy đủ**, không phải first order **trong tháng 11**. Nếu chỉ xếp thứ tự trên bảng November, c01/c03 có thể bị nhầm là new buyers.

### Ô 10 — Tính mọi khoảng giữa hai đơn liên tiếp

~~~python
ordered["prev_order_at"] = (
    ordered.groupby("user_id")["order_at_utc"].shift(1)
)
ordered["gap_days"] = (
    ordered["order_at_utc"] - ordered["prev_order_at"]
).dt.total_seconds() / 86_400

observed_gaps = (
    ordered["gap_days"]
    .dropna()
    .sort_values()
    .to_numpy(dtype=float)
)

np.testing.assert_allclose(
    observed_gaps,
    [3, 11, 20, 20, 20, 30],
)
assert len(observed_gaps) == 6
assert np.isclose(observed_gaps.mean(), 104 / 6)
assert np.isclose(np.median(observed_gaps), 20)
assert ordered["gap_days"].dropna().ge(0).all()

print("All consecutive-order gaps:", observed_gaps)
print("Observed gap mean:", observed_gaps.mean())
print("Observed gap median:", np.median(observed_gaps))
~~~

c01 có ba khoảng, các buyers c02/c03/c05 mỗi người một khoảng. Đọc **17,33 ngày** là mean trên **order-pair intervals**, không phải mean trên **toàn bộ eligible accounts**.

### Ô 11 — First-to-second gap: một interval tối đa mỗi buyer

~~~python
first_two = (
    ordered.loc[
        ordered["order_rank"].isin([1, 2]),
        ["user_id", "order_rank", "order_at_utc"],
    ]
    .pivot(
        index="user_id",
        columns="order_rank",
        values="order_at_utc",
    )
    .rename(columns={
        1: "first_order_at",
        2: "second_order_at",
    })
    .reset_index()
)

first_two["first_to_second_days"] = (
    first_two["second_order_at"]
    - first_two["first_order_at"]
).dt.total_seconds() / 86_400

first_repeat_gaps = (
    first_two["first_to_second_days"]
    .dropna()
    .to_numpy(dtype=float)
)

assert len(first_two) == 8
assert len(first_repeat_gaps) == 4
np.testing.assert_allclose(
    np.sort(first_repeat_gaps),
    [3, 11, 20, 30],
)
assert np.isclose(first_repeat_gaps.mean(), 16)
assert np.isclose(np.median(first_repeat_gaps), 15.5)

print(first_two.to_string(index=False))
~~~

Người chưa có đơn thứ hai có `second_order_at=NaT` và `first_to_second_days=NaN`, **không phải 0 ngày**. Đây mới là nền để xử lý follow-up và censoring một cách nhất quán.

### Ô 12 — Mature-only repeat-within-30-day rate

~~~python
first_two["followup_days"] = (
    AS_OF_UTC - first_two["first_order_at"]
).dt.total_seconds() / 86_400

first_two["repeat_within_30d"] = (
    first_two["first_to_second_days"].notna()
    & first_two["first_to_second_days"].gt(0)
    & first_two["first_to_second_days"].le(
        REPEAT_HORIZON_DAYS
    )
)
first_two["mature_30d"] = (
    first_two["followup_days"] >= REPEAT_HORIZON_DAYS
)

mature_buyers = first_two.loc[
    first_two["mature_30d"]
]
n_mature = len(mature_buyers)
n_repeat30_mature = int(
    mature_buyers["repeat_within_30d"].sum()
)
mature_repeat_rate = n_repeat30_mature / n_mature

assert n_mature == 4
assert n_repeat30_mature == 3
assert np.isclose(mature_repeat_rate, 3 / 4)
assert int(first_two["repeat_within_30d"].sum()) == 4

print(first_two[[
    "user_id", "followup_days",
    "first_to_second_days",
    "mature_30d", "repeat_within_30d",
]].to_string(index=False))
print("Mature-only repeat<=30d:", f"{n_repeat30_mature}/{n_mature}")
~~~

c03 có repeat **đúng +30 ngày** và được tính. c05 **đã có repeat +20 ngày** nhưng không có trọn 30 ngày follow-up; metric **mature-only** loại c05 khỏi mẫu 4 buyers, trong khi time-to-event dùng được event đã quan sát của họ.

### Ô 13 — Censoring table cho first-to-second event

~~~python
event_frame = first_two[[
    "user_id", "first_to_second_days",
    "followup_days", "repeat_within_30d",
]].copy()

event_frame["event"] = (
    event_frame["repeat_within_30d"].astype(int)
)

event_frame["duration_days"] = np.where(
    event_frame["event"].eq(1),
    event_frame["first_to_second_days"],
    np.minimum(
        event_frame["followup_days"],
        REPEAT_HORIZON_DAYS,
    ),
)

assert len(event_frame) == 8
assert event_frame["duration_days"].ge(0).all()
assert int(event_frame["event"].sum()) == 4
assert int(event_frame["event"].eq(0).sum()) == 4

expected = {
    "c01": (11, 1),
    "c02": (3, 1),
    "c03": (30, 1),
    "c04": (30, 0),
    "c05": (20, 1),
    "c06": (23, 0),
    "c07": (11, 0),
    "c08": (3, 0),
}

for row in event_frame.itertuples(index=False):
    duration, event = expected[row.user_id]
    assert np.isclose(row.duration_days, duration)
    assert row.event == event

print(event_frame[[
    "user_id", "duration_days", "event"
]].to_string(index=False))
~~~

Với người không có repeat event tới cutoff, `duration_days` bằng **thời gian theo dõi sẵn có bị chặn ở 30**, không phải một chu kỳ mua lại đã hoàn thành.

### Ô 14 — Kaplan–Meier thủ công và xử lý ties

~~~python
def km_repeat_table(df):
    duration = df["duration_days"].to_numpy(dtype=float)
    event = df["event"].to_numpy(dtype=int)

    if len(duration) == 0:
        raise ValueError("Buyer cohort rỗng")
    if not np.isfinite(duration).all():
        raise ValueError("Duration phải hữu hạn")
    if np.any(duration < 0) or not np.isin(event, [0, 1]).all():
        raise ValueError("Duration/event không hợp lệ")

    result = []
    survival = 1.0

    for t in np.sort(np.unique(duration)):
        at_risk = int(np.sum(duration >= t))
        n_event = int(np.sum(
            (duration == t) & (event == 1)
        ))
        n_censored = int(np.sum(
            (duration == t) & (event == 0)
        ))

        # Censor tại t vẫn có mặt trong risk set ngay trước t;
        # tính event trước khi loại censor cho mốc tiếp theo.
        if n_event > 0:
            survival *= 1 - n_event / at_risk

        result.append({
            "time_days": float(t),
            "n_at_risk": at_risk,
            "n_repeat_event": n_event,
            "n_censored": n_censored,
            "survival_no_second": survival,
            "cumulative_repeat": 1 - survival,
        })

    return pd.DataFrame(result)


km = km_repeat_table(event_frame)

assert km["time_days"].tolist() == [3, 11, 20, 23, 30]
assert km["n_at_risk"].tolist() == [8, 6, 4, 3, 2]
assert km["n_repeat_event"].tolist() == [1, 1, 1, 0, 1]
assert km["n_censored"].tolist() == [1, 1, 0, 1, 1]
assert np.isclose(
    km.loc[km["time_days"].eq(30),
           "survival_no_second"].iloc[0],
    35 / 128,
)
assert np.isclose(
    km["cumulative_repeat"].iloc[-1], 93 / 128
)

print(km.round(5).to_string(index=False))
~~~

Đường KM tính tỷ lệ **mua lại lần đầu**, không tính tổng tần suất mua nhiều lần. Đừng sử dụng nó như **lifetime value** hoặc tỷ lệ giữ chân hoạt động. Với 8 buyers và nhiều censored observations, kết quả chỉ có giá trị minh họa.

### Ô 15 — Độ nhạy theo horizon 7, 14 và 30 ngày

~~~python
horizon_rows = []

for horizon in [7, 14, 30]:
    matured = first_two.loc[
        first_two["followup_days"].ge(horizon)
    ]

    n_first_buyers = len(matured)
    n_with_second = int((
        matured["first_to_second_days"].notna()
        & matured["first_to_second_days"].gt(0)
        & matured["first_to_second_days"].le(horizon)
    ).sum())

    horizon_rows.append({
        "horizon_days": horizon,
        "n_mature_first_buyers": n_first_buyers,
        "n_repeat_by_horizon": n_with_second,
        "mature_only_repeat_rate": (
            n_with_second / n_first_buyers
            if n_first_buyers else np.nan
        ),
    })

horizon_table = pd.DataFrame(horizon_rows)

assert horizon_table["n_mature_first_buyers"].tolist() == [
    7, 6, 4
]
assert horizon_table["n_repeat_by_horizon"].tolist() == [
    1, 2, 3
]
np.testing.assert_allclose(
    horizon_table["mature_only_repeat_rate"].to_numpy(),
    [1/7, 2/6, 3/4],
)

print(horizon_table.round(4).to_string(index=False))
~~~

**Cửa sổ dài hơn không thể mặc nhiên được giải thích như “retention tăng”** khi **mẫu mature thay đổi từ 7 xuống 6 rồi 4**. Nếu muốn đường lũy tích trên cùng population, cần cohort đã mature toàn bộ horizon hoặc survival analysis theo giả định thích hợp.

### Ô 16 — Kiểm tra giá trị tập trung và recency

~~~python
buyers_only = customer_table.loc[
    customer_table["has_purchased"]
].copy()

buyers_only["purchase_recency_days"] = (
    AS_OF_UTC - buyers_only["last_order_at"]
).dt.total_seconds() / 86_400

top_two = (
    buyers_only.sort_values(
        ["net_vnd", "user_id"], ascending=[False, True]
    )
    .head(2)
)
top_two_net = int(top_two["net_vnd"].sum())
top_two_share = top_two_net / total_net

assert top_two["user_id"].tolist() == ["c02", "c01"]
assert top_two_net == 8_400_000
assert np.isclose(
    top_two_share, 8_400_000 / 18_650_000
)

assert np.isclose(
    buyers_only.set_index("user_id")
    .loc["c01", "purchase_recency_days"], 10
)
assert np.isclose(
    buyers_only.set_index("user_id")
    .loc["c02", "purchase_recency_days"], 54
)

print("Top two net paid:", top_two_net)
print("Top two share:", f"{top_two_share:.2%}")
~~~

Recency theo **ngày since last settled order** là feature quan sát, không phải “số ngày khách không dùng app”. Người đã đặt chỗ có thể không cần đặt lại trong nhiều tuần vì chu kỳ tiêu dùng tự nhiên dài.

### Ô 17 — Order đến muộn làm sai cả AOV lẫn repeat

Giả sử O08 (đơn thứ hai của c03, net **750.000 VND**) thực sự settled **14/11** nhưng đến kho phân tích sau snapshot. Một pipeline chưa nhận O08 sẽ báo **13 orders**, net **17.900.000 VND**, chỉ còn **3 observed repeat buyers** thay vì 4.

~~~python
missing_o08 = ledger.loc[
    ~ledger["order_id"].eq("O08")
].copy()

assert len(missing_o08) == 13
assert int(missing_o08["net_vnd"].sum()) == 17_900_000

missing_buyers = (
    missing_o08.groupby("user_id")["order_id"].nunique()
)
n_observed_repeat_missing = int(
    (missing_buyers >= 2).sum()
)

assert n_observed_repeat_missing == 3
assert int(missing_buyers.size) == 8

aov_missing_o08 = (
    missing_o08["net_vnd"].sum() / len(missing_o08)
)
assert np.isclose(
    aov_missing_o08, 17_900_000 / 13
)
assert aov_missing_o08 > net_paid_aov

print("Full orders:", len(ledger))
print("Missing O08 orders:", len(missing_o08))
print("Full AOV:", net_paid_aov)
print("Missing O08 AOV:", aov_missing_o08)
print("Observed repeat buyers before backfill:",
      n_observed_repeat_missing)
~~~

**Đây là thiếu dữ liệu nguồn**, không phải một tác động sản phẩm. Khi O08 được backfill, cả tần suất, AOV và thống kê chu kỳ mua lại **của snapshot lịch sử** có thể đổi. Cần watermark, version và audit lịch sử correction; không coi thay đổi sau backfill là nhu cầu mua tự tăng.

### Ô 18 — Biểu đồ AOV theo tháng và bảng bàn giao

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8, 4))
ax.bar(
    monthly.index.tolist(),
    monthly["net_aov_vnd"].to_numpy() / 1_000_000,
)
ax.set(
    xlabel="Tháng settled order (UTC)",
    ylabel="Net-paid AOV (triệu VND/order)",
    title="AOV theo tháng — dữ liệu giả định, n nhỏ",
)
for i, value in enumerate(monthly["n_orders"]):
    ax.text(
        i,
        monthly["net_aov_vnd"].iloc[i] / 1_000_000,
        f"n={int(value)} orders",
        ha="center", va="bottom",
    )
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "metric_version": METRIC_VERSION,
    "as_of_exclusive_utc": str(AS_OF_UTC),
    "population": "eligible verified accounts",
    "order_rule": "settled unique order_id",
    "money_definition": "paid_vnd minus refunded_vnd",
    "currency": "VND",
    "n_eligible_accounts": n_eligible,
    "n_buyers": n_buyers,
    "n_settled_orders": n_orders,
    "gross_paid_vnd": total_paid,
    "refunded_vnd": total_refund,
    "net_paid_vnd": total_net,
    "net_aov_vnd": float(net_paid_aov),
    "orders_per_buyer": float(orders_per_buyer),
    "observed_repeat_buyers": repeat_buyers,
    "repeat_order_count": repeat_order_count,
    "mature_repeat_30d_num": n_repeat30_mature,
    "mature_repeat_30d_denom": n_mature,
    "km_repeat_30d": float(km["cumulative_repeat"].iloc[-1]),
    "limitations": (
        "synthetic sample; late/refund data; censoring assumption"
    ),
}])

assert handoff.shape == (1, 20)
assert handoff.loc[0, "n_settled_orders"] == 14
assert handoff.loc[0, "net_paid_vnd"] == 18_650_000
assert handoff.loc[0, "mature_repeat_30d_num"] == 3
assert handoff.loc[0, "mature_repeat_30d_denom"] == 4
assert np.isclose(handoff.loc[0, "km_repeat_30d"], 93 / 128)

print(handoff.round(4).to_string(index=False))
~~~

Bảng bàn giao production còn phải có **owner, nguồn/phiên bản order ledger, booking status contract, refund cutoff, currency treatment, tax/take-rate policy, ingestion watermark, return/cancellation adjustments, kênh và loại thị trường, số khách không đủ follow-up, n at-risk tại horizon, CI và code/query version**.

## 13. Phân khúc giá trị và những rủi ro thường gặp

### 13.1. Một khách giá trị cao hiện tại không chắc mua lại sớm

c02 có tổng net paid **4.400.000 VND**, cao nhất mẫu, nhưng đơn gần nhất là **08/10**, cách cutoff **54 ngày**. c01 có net thấp hơn một chút (**4.000.000 VND**) nhưng vừa đặt ngày 21/11, cách cutoff **10 ngày**. Một chương trình hướng tới khách “giá trị lớn” và một chương trình hướng tới “khách có khả năng quay lại sớm” có thể có **thứ tự ưu tiên khác nhau**.

Không coi **recency dài** là “khách đã churn” nếu nhu cầu thuê chỗ ở có chu kỳ tự nhiên dài hoặc khách đang trong một kỳ lưu trú.

### 13.2. Tần suất mua lại cao chưa chắc tạo giá trị kinh tế cao

Tài khoản đặt nhiều order nhỏ có thể tăng frequency nhưng chi phí xử lý, coupon hoặc hoàn tiền cũng tăng. AOV cao có thể đến từ một order lớn duy nhất; không cho biết repeat behavior. Nên đặt ba nhóm chỉ số cạnh nhau:

- **Volume/intensity:** orders/buyer, orders/eligible, repeat-order count.
- **Transaction value:** gross/net AOV, net value/account, refund ratio.
- **Repeat behavior:** matured repeat-by-horizon, KM curve, first-to-second gap, cỡ mẫu và at-risk.

Nếu có thêm take rate, fees, variable costs và margin đáng tin, mới mở rộng sang **contribution**, CLV hoặc unit economics.

### 13.3. Phân khúc theo lịch sử không tự chỉ ra ai sẽ phản hồi can thiệp

Khách repeat tự nhiên cao có thể sẽ mua lại ngay cả khi **không nhận ưu đãi**. Gửi coupon cho mọi khách frequent buyer có thể làm tăng chi phí mà **không tăng incremental orders**. Nếu mục tiêu là đánh giá một chương trình khuyến khích mua lại, cần thí nghiệm có đối chứng hoặc thiết kế nhân quả chặt chẽ.

## 14. Thống kê, bất định và các quyết định phân tích

### 14.1. Cỡ mẫu rất nhỏ

Các số **4/8**, **3/4** và **5/...?** trong những báo cáo cực nhỏ có độ bất định lớn. Đặc biệt **mature-only 30-day rate = 3/4** chỉ có bốn buyers; thêm một người không repeat có thể đưa tỷ lệ xuống 60% nếu mẫu số thành 5, còn thêm một người repeat có thể đưa tỷ lệ lên 80%. Đừng dùng hai chữ số phần trăm như một cam kết dự báo.

**Lưu ý:** mẫu đã được dựng để minh họa chứ không phải mẫu ngẫu nhiên từ thị trường. Mọi CI nhị thức tính trên nó (nếu thực hành thêm) chỉ mang tính **giảng giải**, không là suy luận đáng tin về khách hàng thực.

### 14.2. Khoảng lặp lại không phải các quan sát độc lập

Một buyer nhiều orders đóng góp nhiều khoảng \(\Delta_{u,k}\). Khoảng của cùng buyer có thể tương quan và buyer frequency cao tự được đặt trọng số lớn hơn. Khi ước lượng CI của **mean gap cho các buyers**, không nên xem sáu khoảng là sáu người độc lập; cân nhắc bootstrap theo **buyer cluster** nếu thiết kế phù hợp.

### 14.3. Multiple metrics và các câu hỏi khác nhau

Nếu đội phân tích xem rất nhiều biến thể:

- AOV gross và AOV net;
- 7, 14, 30, 60, 90-day repeat;
- buyer-level vs eligible-level frequency;
- theo nhiều phân khúc kênh, market và loại phòng;

rồi chỉ báo những metric thuận lợi, nguy cơ **metric shopping / multiple testing** tăng. Cần chốt primary metric, horizon và hierarchy trước khi kết luận hoặc chạy A/B.

### 14.4. Thiết kế thí nghiệm tăng repeat purchase

Một thiết kế hợp lý cho “nhắc người mua mới đặt lần hai trong 30 ngày”:

1. Xác định account vừa **có first settled order**, đủ điều kiện và có quyền nhận CRM.
2. Randomize account vào **treatment/holdout** trước khi gửi thông điệp.
3. Chốt time zero = first order hoặc assignment theo analysis plan thống nhất, có pre-treatment covariates.
4. Primary outcome: có **second settled order trong 30 ngày**, xét matured cohorts/giả định censoring.
5. Secondary: AOV net của đơn thứ hai, cancellation/refund, complaints, opt-out, chi phí ưu đãi.
6. Phân tích **intent-to-treat** trên account được randomize, không chỉ người đã mở email.
7. Báo risk difference, CI, kiểm tra lịch nhìn/multiplicity và chất lượng dữ liệu.
8. Không kết luận tăng CLV nếu chỉ thấy tăng order count mà chưa có margin/horizon đủ dài.

Cả **retention hành vi**, **repeat purchase** và **net value** có thể tốt lên hoặc xấu đi theo những cách khác nhau; không để một chỉ số thay toàn bộ quyết định.

## 15. Các lỗi phân tích thường gặp

| Lỗi | Vì sao sai? | Cách đúng |
| --- | --- | --- |
| Dùng raw rows làm orders | Retry hoặc status update trùng | Order ID/status as-of + dedupe |
| Đếm `pending`/`cancelled` như settled | Chưa hoàn tất hoặc đã hủy | Chốt valid purchase contract |
| Dùng booking click làm doanh thu | Click không bảo đảm thanh toán | Ledger nghiệp vụ và đơn vị tiền |
| Cộng paid VND với USD | Tiền tệ khác nhau | Chuẩn hóa currency/FX theo contract |
| AOV tính trên mọi eligible account | Không có order vẫn bị coi “đơn 0” | AOV theo valid order |
| Gọi net after refund là profit | Thiếu margin, phí và cost to serve | Ghi đúng net paid proxy |
| Refund một phần thì trừ một order | Nhầm giá trị với số lượng giao dịch | Giữ một order, điều chỉnh net |
| Lấy buyers làm denominator của buyer penetration | 8/8 = 100% giả | Eligible accounts làm mẫu số |
| Nói 14/8 = orders/account | Denominator 8 là buyers | Gọi orders/buyer; 14/12 là orders/eligible |
| Nói repeat buyer rate = repeat order share | Tử số/mẫu số khác | 4/8 vs 6/14 |
| Gọi observed-ever repeat rate là D30 | Buyers mới có ít thời gian | Maturity hoặc survival analysis |
| Coi c08 chưa mua lại là sẽ không bao giờ | Mới theo dõi ba ngày | Right censor |
| Chỉ lấy mean gap trên repeaters làm mean population | Selection/censoring | Báo conditional, dùng time-to-event phù hợp |
| Cộng mọi gap rồi xem như buyers độc lập | Buyer nhiều orders có trọng số lớn | Tách first-to-second và all gaps |
| Không xử lý order cùng timestamp | Có thể retry hoặc hai đơn thật | Khóa business, tie policy |
| Dùng received time tính repeat gap | Ingestion muộn kéo dài chu kỳ giả | Event time |
| Thiếu lịch sử trước migrate | Nhầm first-observed thành first-ever | Chỉ rõ history coverage/left truncation |
| So AOV hai tháng mà bỏ mix/refund | Khác mẫu buyers và loại đơn | Phân rã volume, mix, giá trị, refunds |
| Gọi AOV giảm là “khách chi ít hơn” | AOV mỗi đơn, không đo mỗi buyer | Báo net/account, net/buyer, product mix |
| Biến observed buyer thành CLV dự báo | Không có chi phí/horizon/retention model | Dự báo CLV riêng |
| Đọc KM F(30) như chắc chắn | N at-risk cuối chỉ hai buyer, giả định mạnh | Báo uncertainty/censoring |
| Gọi association của nhóm frequent buyer là causal | Người mua thường khác người mua ít | A/B holdout hoặc causal design |
| Dùng order sau cutoff tạo feature tại cutoff | Target leakage | Tách as-of features và future outcomes |
| Báo thay đổi do backfill là tăng trưởng | Dữ liệu lịch sử được sửa | Version và audit correction |

## 16. Bài tập tự thực hành

**Bài 1 — Định nghĩa order hợp lệ.** Vì sao retry của O06, đơn X15 cancelled và X16 pending không được đếm là ba lần mua thành công bổ sung? Cần những khóa và trạng thái nào?

**Bài 2 — Frequency và penetration.** Với 12 eligible accounts, 8 buyers và 14 orders, tính orders/buyer, orders/eligible và buyer penetration. Chứng minh đẳng thức phân rã.

**Bài 3 — Repeat buyer vs repeat order.** Có bao nhiêu buyer đã mua ít nhất hai lần và có bao nhiêu repeat orders? Tính hai tỷ lệ khác nhau.

**Bài 4 — AOV gross/net.** Từ 18.900.000 VND paid, 250.000 VND refunds, 14 orders, tính gross AOV, net AOV và chênh lệch VND/order. Vì sao net AOV không đồng nghĩa profit?

**Bài 5 — AOV buyer-level.** Tính AOV riêng của c01 và c02. Tại sao trung bình AOV của 8 buyers 1.409.375 VND lại khác AOV trên 14 orders?

**Bài 6 — Giá trị per account.** Tính net paid per buyer và net paid per eligible account. Có được gọi chúng là CLV không?

**Bài 7 — Monthly KPI.** Tính net paid AOV tháng 10 và tháng 11, số buyers/orders mỗi tháng. Vì sao không cộng buyers 4+6 thành tổng 10 unique buyers?

**Bài 8 — First vs repeat orders trong tháng 11.** Liệt kê 4 first orders và 4 repeat orders tháng 11. Tại sao phải sắp thứ tự order qua **toàn lịch sử**, không chỉ nhìn tháng 11?

**Bài 9 — All consecutive gaps.** Viết đủ sáu interpurchase gaps và tính mean/median. Buyer nào đóng góp nhiều hơn một gap?

**Bài 10 — First-to-second gap.** Liệt kê bốn first-to-second gaps quan sát và tính mean/median. Có thể coi mean đó là thời gian trung bình mua lại của mọi buyer không?

**Bài 11 — Cửa sổ 30 ngày.** Tại cutoff 01/12, buyer nào đủ 30 ngày từ first order? Bao nhiêu người trong nhóm đó repeat ≤30 ngày? Vì sao c05 vẫn có event repeat dù chưa mature 30 ngày?

**Bài 12 — Tie ở ngày 3 và 11.** Tại ngày 3 có một repeat event và một censor; risk set bằng bao nhiêu? Sau ngày 3 còn bao nhiêu buyer at-risk cho ngày 11? Tính S(3) và S(11).

**Bài 13 — Kaplan–Meier.** Dùng bảng risk set tính S(30), F(30). So với mature-only 3/4 và observed-ever 4/8. Nêu tối thiểu hai giả định/giới hạn.

**Bài 14 — Sensitivity horizon.** Với horizon 7, 14 và 30 ngày, tính số first buyers đã mature, số repeat trong horizon và tỷ lệ theo mẫu mature. Có được kết luận xác suất mua lại tăng mạnh vì 14-day rate thấp hơn 30-day rate không?

**Bài 15 — Late order và refund.** Nếu O08 chưa về kho, còn bao nhiêu orders, net paid bao nhiêu, AOV có tăng hay giảm và số repeat buyers còn bao nhiêu? Tại sao đây không phải tác động sản phẩm?

**Bài 16 — Kết luận và thử nghiệm.** Viết 6–8 câu cho quản lý tóm tắt 14 orders/8 buyers/12 eligible, AOV net, repeat 30 ngày theo mature/KM, cảnh báo refund/censoring và đề xuất cách kiểm định một chiến dịch tăng second purchase.

### Đáp án tự đối chiếu

1. **Bài 1:** Retry của O06 cùng `order_id` là **một order logic**. X15 `cancelled`, X16 `pending` không đáp ứng `status=settled`. Cần order ID, status as-of, event time, paid/refund fields và idempotency, đối chiếu booking ledger.
2. **Bài 2:** Orders/buyer \(14/8=1{,}75\); orders/eligible \(14/12\approx1{,}17\); penetration \(8/12=66{,}67\%\). \(14/12=(8/12)(14/8)\).
3. **Bài 3:** Repeat buyers **c01,c02,c03,c05** ⇒ \(4/8=50\%\). Repeat orders \(14-8=6\) ⇒ \(6/14=42{,}86\%\).
4. **Bài 4:** Gross AOV \(18.900.000/14=1.350.000\). Net AOV \(18.650.000/14\approx1.332.143\). Chênh \(250.000/14\approx17.857\) VND/đơn. Chưa có take rate, cost to serve và margin nên không tính profit.
5. **Bài 5:** c01 \(4.000.000/4=1.000.000\); c02 \(4.400.000/2=2.200.000\). Mean customer AOV **1.409.375** trọng số ngang mỗi buyer; AOV **1.332.143** trọng số theo số orders.
6. **Bài 6:** Net/buyer \(18.650.000/8=2.331.250\); net/eligible \(18.650.000/12\approx1.554.167\) VND. **Không gọi CLV**, vì chỉ giá trị lịch sử, chưa có margin/forecast/horizon.
7. **Bài 7:** Tháng 10 **6 orders, 4 buyers**, net 8,5 triệu, AOV khoảng **1.416.667**. Tháng 11 **8 orders, 6 buyers**, net 10,15 triệu, AOV **1.268.750**. c01 và c03 xuất hiện cả hai tháng nên có **8 unique buyers** trên toàn kỳ, không phải 10.
8. **Bài 8:** First orders tháng 11: O10(c05), O12(c06), O13(c07), O14(c08). Repeat: O03(c01), O04(c01), O08(c03), O11(c05). Nếu chỉ rank trong tháng, c01/c03 bị nhầm là first-time buyers.
9. **Bài 9:** Gaps \(\{3,11,20,20,20,30\}\); mean \(104/6\approx17{,}33\) ngày, median **20 ngày**. c01 đóng góp ba gaps, các repeat buyers khác mỗi người một gap.
10. **Bài 10:** First-to-second của c01=11, c02=3, c03=30, c05=20; mean \(64/4=16\) ngày, median \((11+20)/2=15{,}5\) ngày. **Không**, vì những buyer chưa second order bị loại và có censoring.
11. **Bài 11:** Mature: **c01,c02,c03,c04**, repeat trong 30 ngày: **c01,c02,c03**, tỷ lệ **3/4=75%**. c05 second order sau 20 ngày nên đã có event, nhưng first order mới 26 ngày trước cutoff nên không nằm trong **mature-only denominator**.
12. **Bài 12:** Risk set tại ngày 3 là **8**, có 1 event và 1 censor, sau đó còn **6** cho ngày 11. \(S(3)=7/8\), \(S(11)=(7/8)(5/6)=35/48\).
13. **Bài 13:** \(S(30)=(7/8)(5/6)(3/4)(1/2)=35/128\approx27{,}34\%\). \(F(30)=93/128\approx\boxed{72{,}66\%}\). Mature-only **75%** và observed-ever **50%** là các estimand khác. Giới hạn: n nhỏ, 2 at-risk cuối, independent censoring, lịch mua đầu và event completeness.
14. **Bài 14:** Horizon 7 ngày: **7 mature**, **1 repeat** ⇒ **1/7≈14,29%**. Horizon 14: **6 mature**, **2 repeat** ⇒ **2/6≈33,33%**. Horizon 30: **4 mature**, **3 repeat** ⇒ **3/4=75%**. **Không** đọc đây là cùng một cohort vì denominator theo maturity thay đổi.
15. **Bài 15:** Thiếu O08 ⇒ **13 orders**, net **17.900.000 VND**, AOV \(17.900.000/13\approx1.376.923\) **tăng giả**; số observed repeat buyers từ 4 xuống **3**. Đây là lỗi nguồn event đến muộn/backfill, không phải sản phẩm thay đổi.
16. **Bài 16:** Ví dụ: “Trong bộ dữ liệu giả định có 12 tài khoản đủ điều kiện, 8 người đã mua và 14 đơn settled hợp lệ tới 01/12/2026. Giá trị tiền thu sau hoàn là 18,65 triệu VND, net-paid AOV khoảng 1,332 triệu VND/đơn và frequency 1,75 đơn/người mua. Có 4/8 buyers đã quan sát mua lại ít nhất một lần, nhưng chỉ bốn first buyers đã đủ 30 ngày theo dõi, trong đó 3/4 có đơn thứ hai ≤30 ngày. Kaplan–Meier cho ước lượng F(30) khoảng 72,66% dưới giả định censoring độc lập, với risk set nhỏ nên bất định lớn. Refund, cancelled/pending orders và late events phải được xử lý theo contract để không làm sai mẫu số và giá trị. Net paid chưa phải doanh thu nền tảng hoặc CLV. Nếu muốn biết nhắc mua lại có hiệu quả, cần A/B user-level với holdout, primary outcome second settled order trong 30 ngày và guardrails về refund, hủy, chi phí ưu đãi.”

## 17. Checklist triển khai chỉ số frequency, AOV và repeat cycle

### Contract và dữ liệu nguồn

- [ ] Chốt cohort eligible accounts và định danh có quyền sử dụng; không lấy population từ order table.
- [ ] Chốt status order settled/paid và chính sách pending, cancelled, full/partial refund.
- [ ] Đếm **unique order_id**, xử lý retries/status transitions đúng as-of.
- [ ] Chốt source-of-truth của order, event time, timezone, currency và đơn vị tiền.
- [ ] Chốt paid/gross/net value, refund timestamp, tax/fee/take-rate, không gọi nhầm thành revenue/profit.
- [ ] Có dấu vết lịch sử từ khi eligible tới cutoff; biết trường hợp left truncation/migration.
- [ ] Có event ingestion watermark, correction/backfill và metric version.

### Frequency và AOV

- [ ] Phân biệt orders/eligible và orders/buyer, buyer penetration và frequency.
- [ ] Có số n eligible, n buyers, n orders, n repeat buyers và n repeat orders.
- [ ] AOV dùng **sum value/order count**, không mặc định mean customer AOV.
- [ ] Người không có order không bị điền giá trị order bằng 0.
- [ ] Mọi giá trị tiền cùng currency và cùng rule refund.
- [ ] So tháng có buyer mix, sản phẩm, refund và acquisition cohort tương thích.
- [ ] Không cộng distinct buyers các tháng như unique buyers toàn kỳ.

### Chu kỳ mua lại

- [ ] Sắp order theo event time, kiểm tra order ID và ties.
- [ ] Phân biệt all consecutive gaps với first-to-second gap.
- [ ] Không gọi mean observed repeaters là mean của toàn population.
- [ ] Chốt horizon 7/14/30 ngày và quy tắc biên trước khi tính.
- [ ] Tạo bảng first buyers với thời gian follow-up thực tới cutoff.
- [ ] Mature-only denominator không chứa khách chưa đủ horizon.
- [ ] Nếu dùng KM, có risk set, censored indicator và kiểm tra giả định.
- [ ] Không coi chưa repeat tại cutoff là sẽ không repeat về sau.
- [ ] Nếu đóng tài khoản ngăn repeat, đánh giá competing-risk thay vì censor độc lập tùy tiện.
- [ ] Không ngoại suy F(60)/F(90) khi không có support dữ liệu.

### Báo cáo và quyết định

- [ ] Công bố raw/settled counts, repeat buyers, AOV và kỳ báo cáo cùng mẫu số.
- [ ] Có cảnh báo độ bất định, mix và dữ liệu dựng/n nhỏ.
- [ ] Không gọi net paid là CLV hoặc profit nếu thiếu margin/horizon.
- [ ] Kết luận mô tả tách khỏi kết luận nhân quả về CRM/ưu đãi.
- [ ] Nếu kiểm định can thiệp, có randomization/holdout, ITT và guardrails.
- [ ] Bàn giao owner, metric version, cutoff, SQL/Python, data source và lịch data QA.

## Ghi nhớ

- **Tần suất mua** phải gắn với mẫu số: **14/8=1,75 đơn/buyer**, còn **14/12≈1,17 đơn/eligible account**.
- **AOV là giá trị/đơn**, không phải giá trị/khách. Trong ví dụ, **net-paid AOV≈1.332.143 VND/order**, gross-paid AOV=1.350.000 VND/order.
- **Net paid after refund không tự là doanh thu kế toán, lợi nhuận hoặc CLV.** Phải biết phí, chi phí và chính sách nhận doanh thu.
- **4/8=50% observed repeat buyers** khác **6/14=42,86% repeat-order share**.
- **Mean all observed intervals≈17,33 ngày** khác **mean first-to-second trên observed repeaters=16 ngày**; người chưa repeat vẫn đang được theo dõi.
- **Repeat ≤30 ngày** phải xét cửa sổ: **3/4=75% trong mature first buyers**, còn KM dùng censoring cho khoảng **72,66%** dưới giả định cần thiết.
- **Một event đúng ngày +30 được tính** trong contract này; thay dấu \(\le\) thành \(\lt\) sẽ đổi kết quả của c03.
- **Tháng 11 có 8 orders, 6 buyers, net 10,15 triệu VND**; AOV thấp hơn tháng 10 không chứng minh mỗi khách chi ít hơn.
- **Refund, retry, cancelled/pending, thiếu lịch sử và event đến muộn** đều có thể đổi frequency/AOV/repeat mà hành vi thật không đổi.
- **Tỷ lệ mua lại mô tả không phải tác động của chiến dịch**. Muốn biết nhắc mua lại có tăng đơn không, dùng thí nghiệm có holdout và guardrails.

Tư duy **“chốt population và valid order → đối soát trạng thái, hoàn tiền, currency → tính frequency/AOV theo mẫu số đúng → sắp order theo thời gian → tách first-to-second khỏi mọi khoảng mua lại → kiểm tra maturity/censoring → đánh giá mix và bất định → đề xuất thử nghiệm có đối chứng”** giúp người làm DATA_ANALYTICS hiểu tần suất mua, giá trị đơn hàng và chu kỳ mua lại mà không đánh đồng giao dịch đã quan sát với giá trị tương lai chưa biết.
