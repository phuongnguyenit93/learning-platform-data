# Kiểm tra doanh số tháng 2 là 120 và tiền thuần là 30 sau khi hoàn tiền đơn A

## 1. Mục tiêu kiểm tra dashboard

Một dashboard bán hàng cần thể hiện đúng doanh số, khoản hoàn và tiền thuần sau hoàn tiền. Với yêu cầu của bài này, người dùng cần xác nhận hai kết quả:

- Doanh số trước hoàn tiền trong tháng 2: **120**.
- Tiền thuần sau khi ghi nhận khoản hoàn của đơn A: **30**.

Phép kiểm tra cốt lõi là:

\[
Tiền\ thuần = Doanh\ số\ trước\ hoàn - Tiền\ hoàn
\]

Nếu không có khoản điều chỉnh nào khác, khoản hoàn cần được đối chiếu là:

\[
Tiền\ hoàn = 120 - 30 = 90
\]

Số 90 ở đây là giá trị suy ra từ hai tổng đã nêu, không phải dữ kiện độc lập về giao dịch hoàn. Muốn xác nhận báo cáo đúng, cần kiểm tra bản ghi hoàn tiền của đơn A trong hệ thống nguồn và xác nhận số tiền thực tế bằng 90 theo cùng đơn vị báo cáo.

Bài thuộc chương **Dự án dashboard Power BI** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt doanh số trước hoàn tiền, tiền hoàn và tiền thuần.
2. Xác định grain của dữ liệu bán hàng và dữ liệu hoàn tiền.
3. Thiết kế mô hình Power BI cho Sales và Refunds.
4. Phân biệt ngày bán với ngày ghi nhận hoàn tiền.
5. Viết measure DAX cho doanh số, hoàn tiền và tiền thuần.
6. Kiểm tra giao dịch của đơn A và tổng tháng 2.
7. Tránh nhân đôi số liệu khi ghép hai bảng fact.
8. Kiểm tra filter context, relationship và date slicer.
9. Đối soát kết quả Power BI với dữ liệu nguồn.
10. Thiết kế visual và checklist nghiệm thu dashboard.

## 2. Định nghĩa chỉ số trước khi viết DAX

Tên gọi “doanh số” có thể mang nhiều nghĩa. Trước khi kiểm tra số 120, cần thống nhất metric đang đại diện cho điều gì.

Trong bài này, dùng các định nghĩa sau:

| Chỉ số | Định nghĩa |
|---|---|
| Doanh số trước hoàn tiền | Tổng giá trị bán hàng đủ điều kiện ghi nhận trong kỳ, sau các điều chỉnh bán hàng đã được định nghĩa như chiết khấu, nhưng trước khi trừ hoàn tiền. |
| Tiền hoàn | Tổng số tiền đã hoàn cho khách hàng và được ghi nhận theo quy tắc thời gian đã chọn. |
| Tiền thuần sau hoàn | Doanh số trước hoàn tiền trừ tiền hoàn trong cùng phạm vi báo cáo. |

Cần làm rõ doanh số 120 là:

- Giá trị đơn hàng trước chiết khấu?
- Giá trị sau chiết khấu nhưng trước hoàn tiền?
- Doanh thu đã ghi nhận theo kế toán?
- Tổng tiền thanh toán thực thu?
- Hay giá trị đơn hàng đã xác nhận, chưa tính hủy?

Bài tập dùng **doanh số trước hoàn tiền sau chiết khấu và trước hoàn**. Không cộng thuế, phí vận chuyển hoặc các khoản khác trừ khi quy định KPI của doanh nghiệp yêu cầu.

### 2.1. Tiền thuần không tự động là lợi nhuận

Tiền thuần sau hoàn trong bài này chỉ là doanh số sau khi trừ hoàn tiền. Nó không phải lợi nhuận vì chưa trừ giá vốn, chi phí vận hành, quảng cáo hoặc các khoản chi phí khác.

Nên đặt label rõ như **Doanh số thuần sau hoàn** hoặc **Net Sales after Refunds**, tránh dùng tên “Lợi nhuận” hay “Tiền lãi”.

### 2.2. Chốt đơn vị và tiền tệ

Dữ kiện 120 và 30 chưa nêu đơn vị. Vì vậy, trong bài dùng **đơn vị báo cáo** thay cho VND, USD hoặc nghìn đồng.

Khi triển khai thật, phải ghi đơn vị trên KPI card và xác nhận mọi giao dịch cùng currency hoặc đã được quy đổi theo tỷ giá được duyệt.

Không cộng trực tiếp VND với USD. Nếu có nhiều currency, cần quy đổi về currency báo cáo theo chính sách tỷ giá và ngày quy đổi.

## 3. Kiểm tra phép tính mục tiêu

Với số liệu yêu cầu:

| Thành phần | Giá trị |
|---|---:|
| Doanh số trước hoàn tiền tháng 2 | 120 |
| Tiền hoàn đơn A cần đối chiếu | 90 |
| Tiền thuần sau hoàn | 30 |

Kiểm tra:

\[
120 - 90 = 30
\]

Nếu nguồn xác nhận tiền hoàn đơn A là 90 và không có khoản điều chỉnh khác trong phạm vi báo cáo, kết quả 30 là đúng theo định nghĩa đã chọn.

Nếu khoản hoàn thực tế khác 90, hoặc còn khoản giảm trừ khác, không được ép measure về 30. Cần xác định nguyên nhân chênh lệch từ dữ liệu nguồn.

### 3.1. Phân biệt dữ kiện và giả định minh họa

Bài chỉ cung cấp hai tổng mục tiêu 120 và 30, đồng thời nói khoản hoàn liên quan đơn A. Số tiền hoàn 90 được suy ra với giả định không có điều chỉnh khác.

Để minh họa cách đối chiếu ở cấp giao dịch, phần sau giả sử đơn A có giá trị trước hoàn 90 và được hoàn đủ 90. Hai đơn B và C có giá trị lần lượt 20 và 10. Đây là bộ dữ liệu minh họa để kiểm thử công thức, không phải thông tin bổ sung được xác nhận từ hệ thống thực tế.

## 4. Xác định grain của dữ liệu

Grain là mức chi tiết của một dòng dữ liệu. Mô hình cần xác định rõ:

- Fact Sales: một dòng cho một đơn hàng, hoặc một dòng cho một dòng sản phẩm nếu dữ liệu được lưu ở cấp order line.
- Fact Refunds: một dòng cho một giao dịch hoàn tiền hoặc một dòng hoàn tiền.
- Dim Order: một dòng cho một mã đơn hàng duy nhất.
- Dim Date: một dòng cho một ngày duy nhất.

Nếu Fact Sales ở grain đơn hàng, Order ID phải duy nhất trong bảng sau khi xử lý dữ liệu trùng. Nếu Fact Sales ở grain dòng sản phẩm, mỗi dòng cần có Line ID duy nhất và doanh số phải dùng Line Amount, không lặp Order Total trên từng dòng.

Fact Refunds có thể có nhiều dòng cho cùng một Order ID vì một đơn có thể được hoàn nhiều lần hoặc hoàn một phần. Do đó không giả định Order ID duy nhất trong bảng Refunds.

## 5. Chuẩn bị dữ liệu mẫu để kiểm tra

Bộ dữ liệu minh họa dùng một năm báo cáo giả định để thể hiện ngày. Khi triển khai, thay bằng năm thực tế cần kiểm tra.

### 5.1. Fact Sales

| Order ID | Order Date | Sales Amount | Order Status |
|---|---|---:|---|
| A | 05/02/2025 | 90 | Completed |
| B | 12/02/2025 | 20 | Completed |
| C | 20/02/2025 | 10 | Completed |
| **Tổng** | | **120** | |

Sales Amount trong ví dụ là giá trị sau chiết khấu, trước hoàn tiền. Các đơn đã hủy hoặc void không nằm trong tổng này.

### 5.2. Fact Refunds

| Refund ID | Order ID | Refund Date | Refund Amount | Refund Status |
|---|---|---|---:|---|
| R001 | A | 25/02/2025 | 90 | Completed |
| **Tổng** | | | **90** | |

Refund Amount được lưu dưới dạng số dương. Measure sẽ trừ số tiền hoàn khỏi doanh số.

### 5.3. Kết quả mong đợi

| Order ID | Doanh số trước hoàn | Tiền hoàn | Tiền thuần |
|---|---:|---:|---:|
| A | 90 | 90 | 0 |
| B | 20 | 0 | 20 |
| C | 10 | 0 | 10 |
| **Tổng tháng 2** | **120** | **90** | **30** |

Bảng này là kiểm tra chi tiết ở cấp đơn hàng. Nếu nguồn thực tế có nhiều giao dịch hơn, vẫn áp dụng nguyên tắc tổng hợp và đối chiếu tương tự.

## 6. Thiết kế mô hình dữ liệu trong Power BI

Không nên ghép trực tiếp Fact Sales và Fact Refunds thành một bảng phẳng nếu hai bảng có grain khác nhau. Một đơn có thể có nhiều dòng hoàn, khiến giá trị Sales Amount bị lặp khi join.

Mô hình đề xuất:

- Dim Date lọc Fact Sales theo Order Date.
- Dim Date lọc Fact Refunds theo Refund Date cho báo cáo theo ngày phát sinh.
- Dim Order lọc cả Fact Sales và Fact Refunds theo Order ID.
- Fact Sales và Fact Refunds không nối trực tiếp với nhau.

### 6.1. Sơ đồ quan hệ

~~~mermaid
flowchart TD
    Date["Dim Date"] -->|"1:* Order Date"| Sales["Fact Sales"]
    Date -->|"1:* Refund Date"| Refunds["Fact Refunds"]
    Order["Dim Order"] -->|"1:* Order ID"| Sales
    Order -->|"1:* Order ID"| Refunds
~~~

Các relationship nên có:

| Bảng phía 1 | Bảng phía nhiều | Cột khóa | Cardinality |
|---|---|---|---|
| Dim Date | Fact Sales | Date → Order Date | One-to-many |
| Dim Date | Fact Refunds | Date → Refund Date | One-to-many |
| Dim Order | Fact Sales | Order ID → Order ID | One-to-many |
| Dim Order | Fact Refunds | Order ID → Order ID | One-to-many |

Chiều lọc thông thường đi từ dimension tới fact. Tránh bật bidirectional filter rộng nếu không có lý do rõ ràng vì có thể tạo đường lọc mơ hồ.

### 6.2. Tạo Dim Order

Dim Order cần có mỗi Order ID đúng một lần. Nếu bảng nguồn không có sẵn dimension này, có thể tạo trong Power Query hoặc warehouse từ tập Order ID duy nhất của Sales và Refunds.

Dim Order nên chứa các thuộc tính mô tả đơn hàng cần dùng như Order ID, Customer ID, Channel hoặc Order Type nếu chúng có định nghĩa ổn định.

Không lấy Order Total từ Dim Order rồi cộng với Fact Sales nếu cùng một giá trị đã có ở fact. Dimension chủ yếu dùng để lọc và mô tả.

### 6.3. Tạo Dim Date

Dim Date cần:

- Mỗi ngày chỉ xuất hiện một lần.
- Không thiếu ngày trong phạm vi phân tích.
- Có Year, Month Number, Month Name và Year-Month.
- Được đánh dấu là Date Table trong Power BI khi dùng mô hình thời gian.
- Có kiểu Date đúng, không phải text.

Dùng Year-Month như 2025-02 để lọc tháng 2 của một năm cụ thể. Nếu chỉ lọc Month Number = 2, báo cáo có thể cộng tháng 2 của nhiều năm.

## 7. Phân biệt ngày bán và ngày hoàn tiền

Đây là điểm có thể làm kết quả thay đổi đáng kể.

Một đơn có thể được đặt trong tháng 1 nhưng hoàn tiền trong tháng 2. Có ít nhất hai cách báo cáo:

**Theo ngày phát sinh giao dịch (event date):**

- Sales được ghi nhận theo Order Date.
- Refund được ghi nhận theo Refund Date.
- Báo cáo tháng 2 thể hiện tiền bán trong tháng 2 trừ các khoản hoàn thực sự phát sinh trong tháng 2.

**Theo cohort ngày đặt đơn (order cohort):**

- Sales được gắn với tháng đặt đơn.
- Refund được quy về đơn hàng gốc, kể cả khi hoàn ở tháng sau.
- Báo cáo cho biết doanh số của nhóm đơn đặt trong tháng 2 sau các khoản hoàn liên quan đến nhóm đó.

Hai cách trả lời hai câu hỏi khác nhau. Không trộn chúng mà không ghi rõ định nghĩa.

### 7.1. Chọn cách cho bài kiểm tra này

Để xác nhận mục tiêu 120 và 30 trong ví dụ, giả định:

- Các đơn A, B và C được ghi nhận trong tháng 2.
- Khoản hoàn R001 của đơn A cũng được ghi nhận trong tháng 2.
- Doanh số trước hoàn và tiền hoàn dùng cùng đơn vị.
- Không có khoản điều chỉnh khác.

Vì vậy, measure chính dùng event date: Sales theo Order Date trừ Refund theo Refund Date.

Nếu thực tế đơn A được đặt ở tháng trước, cần xác định báo cáo muốn xem net movement của tháng 2 hay net sales của cohort đơn đặt trong tháng 2.

## 8. Viết measure DAX cơ bản

Giả sử các bảng đã được nạp và relationship đúng như mô hình trên.

### 8.1. Doanh số trước hoàn tiền

~~~dax
Sales Before Refunds :=
SUM ( 'Fact Sales'[Sales Amount] )
~~~

Measure này cộng giá trị bán hàng đủ điều kiện theo filter context hiện tại. Nếu bảng chứa cả đơn hủy, cần lọc trạng thái theo định nghĩa KPI đã duyệt, hoặc loại các đơn không hợp lệ ở bước chuẩn hóa dữ liệu.

Ví dụ khi cần loại trạng thái Cancelled và Voided:

~~~dax
Sales Before Refunds :=
CALCULATE (
    SUM ( 'Fact Sales'[Sales Amount] ),
    'Fact Sales'[Order Status] <> "Cancelled",
    'Fact Sales'[Order Status] <> "Voided"
)
~~~

Đây là hai cách triển khai thay thế cho cùng một measure; chỉ tạo một phiên bản Sales Before Refunds trong model. Không thêm điều kiện trạng thái nếu nguồn đã loại các đơn này; tránh loại dữ liệu hai lần hoặc làm sai định nghĩa.

### 8.2. Tiền hoàn

~~~dax
Refund Amount :=
CALCULATE (
    SUM ( 'Fact Refunds'[Refund Amount] ),
    'Fact Refunds'[Refund Status] = "Completed"
)
~~~

Chỉ cộng giao dịch hoàn đã hoàn tất nếu metric được định nghĩa theo tiền thực sự hoàn. Nếu doanh nghiệp muốn theo dõi cả khoản refund pending hoặc requested, cần có measure riêng.

### 8.3. Tiền thuần sau hoàn

~~~dax
Net Sales :=
[Sales Before Refunds] - [Refund Amount]
~~~

Measure này được tính lại theo filter context. Khi người dùng chọn tháng 2, Dim Date lọc Fact Sales theo Order Date và Fact Refunds theo Refund Date. Kết quả phản ánh doanh số và tiền hoàn phát sinh trong cùng kỳ.

### 8.4. Tỷ lệ hoàn tiền

~~~dax
Refund Rate :=
DIVIDE ( [Refund Amount], [Sales Before Refunds] )
~~~

Với bộ dữ liệu mẫu, tỷ lệ hoàn là 90 / 120 = 75%. Đây chỉ là tỷ lệ giá trị hoàn trên doanh số trước hoàn, không phải tỷ lệ số đơn được hoàn.

Nếu cần tỷ lệ đơn có hoàn, dùng số Order ID được hoàn chia cho số Order ID đủ điều kiện và định nghĩa rõ mẫu số.

## 9. Kiểm tra riêng đơn A

Dim Order lọc đồng thời Fact Sales và Fact Refunds. Có thể tạo measure để xác minh giao dịch đơn A.

~~~dax
Sales for Order A :=
CALCULATE (
    [Sales Before Refunds],
    KEEPFILTERS ( 'Dim Order'[Order ID] = "A" )
)
~~~

~~~dax
Refund for Order A :=
CALCULATE (
    [Refund Amount],
    KEEPFILTERS ( 'Dim Order'[Order ID] = "A" )
)
~~~

~~~dax
Net Sales for Order A :=
[Sales for Order A] - [Refund for Order A]
~~~

Kết quả mong đợi trong dữ liệu mẫu:

| Measure | Kết quả |
|---|---:|
| Sales for Order A | 90 |
| Refund for Order A | 90 |
| Net Sales for Order A | 0 |

Nếu measure Refund for Order A trả về 0 trong khi Fact Refunds có R001, kiểm tra relationship Dim Order → Fact Refunds, Order ID có cùng kiểu dữ liệu và giá trị hay không, và Refund Status có đúng Completed không.

## 10. Phân biệt tiền hoàn dương và âm

Nguồn dữ liệu có thể biểu diễn khoản hoàn theo hai cách:

**Cách A — Refund Amount là số dương:**

| Refund | Refund Amount |
|---|---:|
| R001 | 90 |

Khi đó:

~~~dax
Net Sales :=
[Sales Before Refunds] - [Refund Amount]
~~~

**Cách B — Refund Amount được ghi âm:**

| Refund | Signed Amount |
|---|---:|
| R001 | -90 |

Khi đó:

~~~dax
Net Sales :=
[Sales Before Refunds] + [Signed Refund Amount]
~~~

Chọn một quy ước duy nhất trong semantic model. Nếu nguồn lưu số âm nhưng measure lại trừ tiếp số âm, kết quả sẽ tăng lên 210 thay vì giảm xuống 30.

Nên chuẩn hóa sign convention ở Power Query hoặc warehouse, ghi rõ trong data dictionary và kiểm thử với một refund mẫu.

## 11. DAX theo ngày hoàn gốc của đơn hàng

Nếu doanh nghiệp muốn phân tích cohort theo ngày đặt đơn, Fact Refunds cần có Original Order Date hoặc có thể lấy ngày này qua Dim Order.

Có thể tạo relationship thứ hai giữa Dim Date và Fact Refunds:

- Active: Dim Date[Date] → Fact Refunds[Refund Date].
- Inactive: Dim Date[Date] → Fact Refunds[Original Order Date].

Sau đó dùng USERELATIONSHIP:

~~~dax
Refund Amount by Original Order Date :=
CALCULATE (
    [Refund Amount],
    USERELATIONSHIP (
        'Dim Date'[Date],
        'Fact Refunds'[Original Order Date]
    )
)
~~~

Net Sales theo cohort:

~~~dax
Net Sales by Order Cohort :=
[Sales Before Refunds] - [Refund Amount by Original Order Date]
~~~

Measure này quy khoản hoàn về ngày của đơn gốc. Nó phù hợp để đánh giá nhóm đơn theo tháng đặt hàng, nhưng có thể làm thay đổi kết quả lịch sử khi đơn của tháng trước được hoàn ở tháng sau.

Không dùng đồng thời hai cách gọi đều là “Net Sales tháng 2” mà không nêu rõ một measure theo event date và một measure theo order cohort.

## 12. Dùng filter context đúng cách

Measure DAX được tính theo filter context do slicer, visual, page filter, report filter và relationship tạo ra.

Để kiểm tra tháng 2:

1. Dùng Dim Date[Year-Month] làm slicer.
2. Chọn đúng năm và tháng 2.
3. Không dùng riêng Month Name nếu mô hình có nhiều năm.
4. Kiểm tra measure Sales Before Refunds.
5. Kiểm tra Refund Amount.
6. Kiểm tra Net Sales.
7. Chọn riêng Order A để kiểm tra chi tiết.

Không viết measure cố định tháng 2 nếu dashboard cần hoạt động cho mọi tháng. Filter tháng nên đến từ Dim Date để người dùng thay kỳ báo cáo.

### 12.1. Kiểm tra tổng và chi tiết

Khi chọn tháng 2, KPI card phải hiển thị:

- Sales Before Refunds = 120.
- Refund Amount = 90.
- Net Sales = 30.

Khi chọn Order A, bảng chi tiết phải hiển thị Sales = 90, Refund = 90 và Net = 0.

Khi bỏ filter Order ID, tổng phải trở về 120, 90 và 30. Nếu tổng thay đổi bất thường khi thêm một dimension vào visual, kiểm tra grain và relationship.

## 13. Tránh nhân đôi số liệu do join

Không nối trực tiếp Fact Sales với Fact Refunds rồi SUM Sales Amount nếu một đơn có nhiều dòng refund.

Ví dụ đơn A có:

- Một dòng Sales Amount = 90.
- Hai dòng refund, lần lượt 40 và 50.

Nếu join trực tiếp theo Order ID, kết quả có hai dòng với Sales Amount = 90 trên mỗi dòng. SUM Sales Amount sau join sẽ thành 180, trong khi doanh số đúng của đơn A là 90.

Mô hình dimension dùng chung tránh lỗi này:

- Dim Order có một dòng A.
- Fact Sales có một dòng A.
- Fact Refunds có hai dòng A.
- Measures tổng hợp riêng từng fact rồi được lọc bởi cùng dimension.

Nếu cần bảng đối soát ở cấp đơn, có thể tạo bảng aggregate theo Order ID với Sales Amount và Refund Amount đã tổng hợp riêng, sau đó tính Net Amount. Không join các dòng chi tiết khác grain trước khi aggregate.

## 14. Kiểm tra dữ liệu nguồn

Trước khi nghi ngờ DAX, xác minh dữ liệu.

### 14.1. Kiểm tra Fact Sales

- Order ID không bị thiếu.
- Mã đơn hợp lệ và không bị trùng ngoài dự kiến.
- Sales Amount có kiểu số.
- Đơn hủy/void được xử lý theo định nghĩa.
- Ngày đặt đơn thuộc đúng tháng và timezone.
- Currency đã được chuẩn hóa.
- Giá trị doanh số không bị lặp do dữ liệu order line.

### 14.2. Kiểm tra Fact Refunds

- Refund ID duy nhất.
- Order ID tham chiếu tồn tại trong Dim Order.
- Refund Amount có kiểu số và sign convention đúng.
- Refund Status được lọc đúng.
- Refund Date và Original Order Date không bị nhầm.
- Một refund không bị nạp lặp do retry API hoặc ETL.
- Tổng hoàn một đơn không vượt quá số tiền đủ điều kiện hoàn, trừ các trường hợp điều chỉnh có lý do và được phê duyệt.

### 14.3. Kiểm tra khoản hoàn của đơn A

Tạo bảng chi tiết có:

- Order ID.
- Sales Amount.
- Refund ID.
- Refund Date.
- Refund Amount.
- Refund Status.
- Net Amount.

Lọc Order ID = A và xác nhận:

1. Có bản ghi bán hàng của A.
2. Có bản ghi hoàn R001 hoặc mã hoàn tương ứng.
3. Khoản hoàn đã Completed.
4. Giá trị hoàn thực tế được ghi nhận là 90 theo đơn vị báo cáo.
5. Không có bản ghi refund trùng.
6. Không có một khoản điều chỉnh khác đang bị tính hai lần.

## 15. Kiểm tra bằng SQL độc lập

Nếu nguồn là SQL database, có thể đối chiếu tổng trước khi Power BI xử lý. Câu SQL sau là ví dụ với bảng ở grain đơn hàng và refund đã lưu số tiền dương.

~~~sql
WITH sales_feb AS (
    SELECT
        order_id,
        SUM(sales_amount) AS sales_amount
    FROM fact_sales
    WHERE order_date >= DATE '2025-02-01'
      AND order_date <  DATE '2025-03-01'
      AND order_status NOT IN ('Cancelled', 'Voided')
    GROUP BY order_id
),
refunds_feb AS (
    SELECT
        order_id,
        SUM(refund_amount) AS refund_amount
    FROM fact_refunds
    WHERE refund_date >= DATE '2025-02-01'
      AND refund_date <  DATE '2025-03-01'
      AND refund_status = 'Completed'
    GROUP BY order_id
)
SELECT
    SUM(s.sales_amount) AS sales_before_refunds,
    SUM(COALESCE(r.refund_amount, 0)) AS refund_amount,
    SUM(s.sales_amount) - SUM(COALESCE(r.refund_amount, 0)) AS net_sales
FROM sales_feb s
LEFT JOIN refunds_feb r
    ON s.order_id = r.order_id;
~~~

Đây là SQL minh họa; cú pháp DATE literal có thể khác theo database. Cả hai CTE đã aggregate theo Order ID trước khi join để tránh nhân dòng.

Lưu ý: query trên chỉ giữ đơn có Sales trong tháng 2. Nếu cần tính tiền hoàn phát sinh trong tháng 2 cho đơn bán ở tháng trước, phải bổ sung nhóm refund không có sales trong kỳ hoặc dùng một mô hình event ledger thống nhất. Không được loại refund đó chỉ vì đơn không xuất hiện trong CTE sales_feb.

## 16. Thiết kế dashboard kiểm tra

Một trang dashboard kiểm tra có thể gồm:

### 16.1. KPI cards

| Card | Measure | Kết quả mẫu |
|---|---|---:|
| Doanh số trước hoàn | Sales Before Refunds | 120 |
| Tiền hoàn | Refund Amount | 90 |
| Tiền thuần sau hoàn | Net Sales | 30 |
| Tỷ lệ hoàn theo giá trị | Refund Rate | 75% |

Đặt đơn vị báo cáo trên card hoặc trong subtitle. Không để số 120 và 30 xuất hiện mà không giải thích là VND, nghìn đồng hay đơn vị khác.

### 16.2. Bảng đối soát theo đơn

| Order ID | Sales | Refund | Net |
|---|---:|---:|---:|
| A | 90 | 90 | 0 |
| B | 20 | 0 | 20 |
| C | 10 | 0 | 10 |
| **Total** | **120** | **90** | **30** |

Bảng này giúp người dùng xác định đơn nào tạo ra khoản chênh lệch. Có thể thêm Refund Status và Refund Date để kiểm tra nguyên nhân.

### 16.3. Biểu đồ theo ngày

Dùng line hoặc column chart với:

- Trục X: Dim Date[Date].
- Series 1: Sales Before Refunds.
- Series 2: Refund Amount.
- Series 3: Net Sales.

Ghi rõ Sales dùng Order Date và Refund dùng Refund Date. Nếu muốn so sánh theo order cohort, dùng measure Refund Amount by Original Order Date và đổi subtitle để tránh người dùng hiểu nhầm.

## 17. Tạo measure kiểm tra tự động

Để đối soát độc lập, cần có số kiểm soát lấy từ nguồn chuẩn, ví dụ báo cáo đối soát đã được Finance xác nhận. Có thể nạp bảng Fact Control với grain mỗi ngày và currency, gồm Date, Currency và Net Sales Control. Bảng này được lọc bởi Dim Date và Dim Currency giống các fact nghiệp vụ; nếu chỉ có một currency, có thể không cần Dim Currency riêng.

Không tạo Fact Control bằng cách tính lại chính measure Net Sales trong Power BI. Nếu hai bên dùng cùng một công thức và cùng dữ liệu nguồn, phép so sánh sẽ không phát hiện lỗi upstream.

Measure lấy tổng kiểm soát:

~~~dax
Source Net Sales Control :=
SUM ( 'Fact Control'[Net Sales Control] )
~~~

Measure đối chiếu với nguồn:

~~~dax
Net Sales Reconciliation :=
VAR SourceNet = [Source Net Sales Control]
VAR ModelNet = [Net Sales]
RETURN
    IF (
        NOT ISBLANK ( SourceNet )
            && ABS ( ModelNet - SourceNet ) < 0.01,
        "PASS",
        "CHECK"
    )
~~~

Nếu control chỉ có tổng tháng, hãy liên kết theo Year-Month bằng dimension tháng hoặc so sánh ở đúng grain tháng; không nối một dòng tổng tháng với từng ngày rồi làm nhân bản giá trị. Hai phía phải cùng kỳ, currency, trạng thái đơn và định nghĩa ngày. Ngưỡng 0.01 chỉ là ví dụ cho dữ liệu có độ chính xác hai chữ số thập phân; chọn tolerance theo currency, kiểu dữ liệu và quy tắc làm tròn của tổ chức.

Measure kiểm tra target của bài tập:

~~~dax
February Target Check :=
VAR SalesValue = [Sales Before Refunds]
VAR RefundValue = [Refund Amount]
VAR NetValue = [Net Sales]
RETURN
    IF (
        ABS ( SalesValue - 120 ) < 0.01
            && ABS ( RefundValue - 90 ) < 0.01
            && ABS ( NetValue - 30 ) < 0.01,
        "PASS",
        "CHECK"
    )
~~~

Đây là measure QA cho bộ test mục tiêu. Không hard-code 120, 90 và 30 vào KPI production vì các tháng khác có giá trị khác. Trong dashboard vận hành, dùng measure động; chỉ giữ target check ở trang kiểm thử hoặc test case.

## 18. Kiểm tra filter, relationship và thời gian

Nếu số tổng đúng nhưng chi tiết sai, kiểm tra:

- Dim Date có lọc cả hai fact không?
- Relationship có active và đúng chiều không?
- Order ID có kiểu dữ liệu giống nhau giữa các bảng không?
- Dim Order có khóa duy nhất không?
- Có filter ẩn ở page hoặc report không?
- Refund Status có loại bỏ Completed không?
- Refund Date có thực sự thuộc tháng 2 không?
- Có dùng nhầm Original Order Date?
- Slicer có đang lọc năm khác hoặc nhiều năm không?

Một lỗi thường gặp là slicer dùng Fact Sales[Month] thay vì Dim Date. Khi đó nó có thể chỉ lọc Fact Sales mà không lọc Fact Refunds. Dùng dimension ngày chung làm slicer.

## 19. Xử lý trường hợp đơn A được bán tháng trước

Giả sử đơn A được bán ngày 28/01 nhưng hoàn tiền ngày 05/02.

Nếu báo cáo theo event date:

- Tháng 1 có Sales của A.
- Tháng 2 có Refund của A.
- Tiền thuần phát sinh tháng 2 có thể âm 90 nếu không có Sales tháng 2 bù lại.

Nếu báo cáo theo order cohort:

- Sales của A thuộc cohort tháng 1.
- Refund 90 được quy về cohort tháng 1.
- Net Sales của cohort tháng 1 giảm tương ứng.

Vì vậy, câu “tiền thuần tháng 2 sau khi hoàn đơn A” cần xác định đang nói về dòng tiền/hoạt động phát sinh tháng 2 hay kết quả cuối cùng của các đơn được đặt trong tháng 2.

Nếu doanh nghiệp cần cả hai góc nhìn, tạo hai measure và hai tiêu đề riêng thay vì dùng một metric mơ hồ.

## 20. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Doanh số thành 210 | Refund âm nhưng measure lại trừ. | Chuẩn hóa dấu hoặc cộng số refund âm. |
| Doanh số bị nhân đôi | Join trực tiếp Sales với nhiều Refund rows. | Aggregate theo grain hoặc dùng star schema với dimensions chung. |
| Net Sales vẫn là 120 | Fact Refunds không được lọc hoặc Refund Status không đạt điều kiện. | Kiểm tra relationship, filter và trạng thái refund. |
| Net Sales là 30 nhưng đơn A không có refund | Tổng có thể đúng do một khoản khác bù trừ. | Đối chiếu riêng Order A và Refund ID. |
| Tháng 2 cộng nhiều năm | Chỉ lọc Month Number = 2. | Dùng Year-Month hoặc Year và Month. |
| Refund bị trừ ở sai tháng | Dùng Order Date thay cho Refund Date hoặc ngược lại. | Chốt event-date hay order-cohort definition. |
| Refund bị tính hai lần | Refund ID trùng do nạp lại hoặc join. | Kiểm tra khóa giao dịch và idempotency. |
| Tổng đúng nhưng theo đơn sai | Filter context hoặc relationship không đúng. | Kiểm tra Dim Order và visual context. |
| Đơn hủy vẫn được cộng | Chưa lọc trạng thái theo KPI. | Chuẩn hóa trạng thái và áp dụng quy tắc được duyệt. |
| Tiền thuần không khớp SQL | Power BI và SQL dùng kỳ, status hoặc timezone khác nhau. | Đồng bộ định nghĩa và điều kiện lọc. |
| Tỷ lệ hoàn vượt 100% | Refund trùng, hoàn vượt doanh số, hoặc hai metric khác population. | Kiểm tra transaction và định nghĩa mẫu số. |
| KPI card đúng nhưng bảng chi tiết sai | Fact grain hoặc dimension trong visual tạo context không mong muốn. | Kiểm tra grain và measures theo từng cấp. |

## 21. Quy trình nghiệm thu dashboard

Thực hiện theo thứ tự:

1. Xác nhận định nghĩa doanh số trước hoàn, tiền hoàn và tiền thuần.
2. Xác nhận đơn vị và currency.
3. Xác định năm và phạm vi tháng 2.
4. Kiểm tra grain Fact Sales và Fact Refunds.
5. Kiểm tra khóa Order ID, Refund ID và Dim Date.
6. Kiểm tra relationship và hướng lọc.
7. Kiểm tra Sales Amount của tháng 2 bằng 120.
8. Kiểm tra Refund Amount của đơn A bằng số tiền thực tế trong nguồn; 90 chỉ là số suy ra từ mục tiêu nếu không có điều chỉnh khác.
9. Kiểm tra Net Sales bằng 30.
10. Kiểm tra bảng chi tiết A, B, C hoặc tập đơn thực tế.
11. Kiểm tra filter theo ngày, trạng thái và đơn hàng.
12. Đối chiếu với SQL hoặc báo cáo nguồn độc lập.
13. Kiểm tra refresh và thời điểm dữ liệu.
14. Lưu bằng chứng và người xác nhận.

Không đánh dấu PASS chỉ vì KPI card hiển thị đúng hai số mục tiêu. Cần xác nhận các giao dịch cấu thành tổng và định nghĩa kỳ báo cáo.

## 22. Bài tập độc lập

Một dashboard Power BI cần xác nhận doanh số tháng 2 là 120 và tiền thuần là 30 sau khi hoàn tiền đơn A.

Dữ kiện được giao:

- Doanh số trước hoàn trong tháng 2: 120.
- Tiền thuần sau hoàn tiền: 30.
- Khoản hoàn liên quan đơn A.
- Đơn vị báo cáo chưa được nêu.
- Chưa có xác nhận độc lập về giá trị refund, ngày refund hoặc việc có điều chỉnh khác hay không.

### Yêu cầu

1. Nêu công thức kiểm tra tiền thuần.
2. Tính khoản hoàn suy ra nếu không có điều chỉnh nào khác.
3. Liệt kê dữ liệu nguồn cần lấy để xác minh khoản hoàn của đơn A.
4. Thiết kế Fact Sales, Fact Refunds, Dim Date và Dim Order.
5. Nêu grain và relationship giữa các bảng.
6. Viết measure Sales Before Refunds, Refund Amount và Net Sales.
7. Giải thích cách chọn Refund Date hay Original Order Date.
8. Nêu cách xử lý nếu Refund Amount được lưu số âm.
9. Thiết kế KPI cards và bảng chi tiết theo Order ID.
10. Nêu ít nhất năm kiểm tra chất lượng dữ liệu.
11. Giải thích vì sao không join hai bảng fact ở grain khác nhau rồi SUM.
12. Viết tiêu chí PASS/FAIL cho dashboard.

### Đáp án tự đối chiếu

Với giả định không có khoản điều chỉnh khác:

- Sales Before Refunds = 120.
- Refund Amount = 90.
- Net Sales = 30.

Công thức:

\[
120 - 90 = 30
\]

Kết quả này chỉ được xác nhận khi hệ thống nguồn có refund hoàn tất của đơn A với số tiền 90 theo cùng đơn vị và phạm vi kỳ đã chọn.

Nếu nguồn chỉ cho biết doanh số 120 và net 30 mà không có refund detail, có thể xác nhận phép tính suy ra nhưng chưa thể xác nhận tính đúng của giao dịch hoàn.

## 23. Checklist nghiệm thu

### Định nghĩa và kỳ báo cáo

- [ ] Doanh số trước hoàn có định nghĩa rõ.
- [ ] Tiền hoàn chỉ tính trạng thái phù hợp.
- [ ] Tiền thuần được định nghĩa là Sales trừ Refund.
- [ ] Đơn vị và currency thống nhất.
- [ ] Năm và tháng được chọn chính xác.
- [ ] Event date hay order cohort đã được xác định.

### Mô hình dữ liệu

- [ ] Fact Sales có grain rõ ràng.
- [ ] Fact Refunds có grain rõ ràng.
- [ ] Order ID và Refund ID được kiểm tra trùng.
- [ ] Dim Order có Order ID duy nhất.
- [ ] Dim Date có ngày duy nhất và liên tục.
- [ ] Relationship 1:* đúng chiều.
- [ ] Không join trực tiếp hai fact gây fanout.
- [ ] Refund status và sign convention được chuẩn hóa.

### DAX và dashboard

- [ ] Sales Before Refunds trả về 120 theo bộ test.
- [ ] Refund Amount của đơn A khớp nguồn; 90 là giá trị suy ra cần xác minh.
- [ ] Net Sales trả về 30 theo bộ test.
- [ ] Measure dùng DIVIDE hoặc logic xử lý chia cho 0 khi tính tỷ lệ.
- [ ] Slicer dùng Dim Date và Year-Month.
- [ ] Bảng chi tiết cho thấy refund của đơn A.
- [ ] KPI card có đơn vị và mô tả.
- [ ] Không hard-code giá trị test vào KPI production.

### Đối soát và vận hành

- [ ] Tổng được đối chiếu với nguồn độc lập.
- [ ] Refund ID không bị nạp lặp.
- [ ] Đơn hủy và void được xử lý đúng.
- [ ] Ngày bán và ngày hoàn không bị nhầm.
- [ ] Refresh hoàn tất và freshness được ghi nhận.
- [ ] Có bằng chứng test và người xác nhận.

## 24. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft Learn khi xây dựng model và DAX:

1. [Understand star schema and the importance for Power BI](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema) — grain, dimension, fact và thiết kế mô hình.
2. [Model relationships in Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-relationships-understand) — cardinality, active/inactive relationship và filter direction.
3. [Design guidance for date tables in Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-date-tables) — date table, ngày liên tục và đánh dấu Date Table.
4. [SUM function (DAX)](https://learn.microsoft.com/en-us/dax/sum-function-dax) — cộng giá trị số trong filter context.
5. [CALCULATE function (DAX)](https://learn.microsoft.com/en-us/dax/calculate-function-dax) — thay đổi filter context khi tính measure.
6. [DIVIDE function (DAX)](https://learn.microsoft.com/en-us/dax/divide-function-dax) — phép chia an toàn khi mẫu số bằng 0.
7. [USERELATIONSHIP function (DAX)](https://learn.microsoft.com/en-us/dax/userelationship-function-dax) — kích hoạt relationship không active trong một phép tính.
8. [KEEPFILTERS function (DAX)](https://learn.microsoft.com/en-us/dax/keepfilters-function-dax) — giữ và giao filter hiện tại với filter được áp dụng trong CALCULATE.

**Ghi nhớ:** Với bài kiểm tra này, 120 là doanh số trước hoàn, 30 là tiền thuần mục tiêu và 90 là khoản hoàn suy ra khi không có điều chỉnh khác. Muốn xác nhận dashboard đúng, phải kiểm tra giao dịch hoàn của đơn A, chọn đúng ngày ghi nhận, giữ grain của từng fact và để DAX tính theo filter context. Một KPI card khớp số chưa đủ; dữ liệu nguồn, mô hình, measure và chi tiết giao dịch đều phải đối soát được.
