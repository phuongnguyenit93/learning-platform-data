# Dựng measure DAX cho doanh số, tiền thu, tiền hoàn và tiền thuần

> **Chương:** Dự án dashboard Power BI  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một dashboard bán hàng thường có bốn con số được hỏi cùng lúc: doanh số đã ghi nhận, tiền khách đã thanh toán, tiền đã hoàn lại và số tiền thu còn lại sau hoàn. Bốn con số này liên quan với nhau nhưng phát sinh ở những thời điểm và hệ thống khác nhau. Nếu cộng chúng từ một bảng đã ghép sẵn, một đơn hàng có nhiều dòng hàng, nhiều lần thanh toán hoặc nhiều lần hoàn tiền có thể làm số liệu bị nhân lên.

Bài học này xây dựng mô hình dữ liệu và các measure DAX để trả lời bốn câu hỏi trên. Trọng tâm là giữ đúng grain của từng sự kiện, xác định ngày áp dụng cho mỗi measure, dùng relationship phù hợp và đối soát số liệu với hệ thống nguồn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt doanh số ghi nhận, tiền nhận từ khách, tiền hoàn và tiền thuần.
2. Xác định grain của FactSalesLine, FactPayment và FactRefund.
3. Thiết kế star schema để phân tích các sự kiện trên cùng dashboard.
4. Thiết lập relationship ngày chủ động và không chủ động trong Power BI.
5. Viết measure DAX dùng CALCULATE, SUM và USERELATIONSHIP.
6. Tránh cộng trùng khi đơn có nhiều dòng, nhiều lần thu hoặc nhiều lần hoàn.
7. Xử lý thanh toán một phần, hoàn một phần, giao dịch thất bại và nhiều tiền tệ.
8. Thiết kế dashboard theo thời điểm bán, thời điểm thu và thời điểm hoàn.
9. Đối soát measure với hệ thống bán hàng, cổng thanh toán và hệ thống hoàn tiền.
10. Giải thích vì sao doanh số, tiền thu và tiền thuần trong một kỳ có thể khác nhau.

## 2. Bài toán và bốn định nghĩa chỉ số

Giả sử nhóm kinh doanh cần theo dõi hiệu quả bán hàng và thu tiền theo ngày, kênh, khách hàng và phương thức thanh toán.

| Chỉ số | Câu hỏi | Sự kiện dùng để tính |
|---|---|---|
| Doanh số (Sales Amount) | Giá trị hàng bán đã được ghi nhận là bao nhiêu? | Dòng bán hàng được ghi nhận |
| Tiền thu (Cash Received) | Khách đã thanh toán thành công bao nhiêu? | Giao dịch nhận tiền thành công |
| Tiền hoàn (Refunds) | Đã hoàn lại khách bao nhiêu? | Giao dịch hoàn tiền thành công |
| Tiền thuần (Net Cash Collected) | Sau khi trừ tiền hoàn, còn thu ròng bao nhiêu? | Tiền thu trừ tiền hoàn |

Quy ước mẫu trong bài:

\[
\text{Net Cash Collected} =
\text{Cash Received} - \text{Refunds}
\]

Đây là **tiền thu thuần sau hoàn tiền**, không phải lợi nhuận ròng, số dư tiền mặt hoặc doanh thu thuần kế toán. Phí cổng thanh toán, chargeback, thuế và các khoản phải thu được theo dõi riêng nếu cần tính số tiền đối soát thực nhận.

## 3. Phân biệt doanh số và dòng tiền

Doanh số và tiền thu thường không bằng nhau trong cùng một kỳ.

- Doanh số được ghi nhận theo chính sách bán hàng/kế toán, ví dụ ngày giao hàng hoặc ngày xuất hóa đơn đã được phê duyệt.
- Tiền thu được ghi nhận khi giao dịch thanh toán thực sự thành công theo quy tắc của hệ thống thanh toán.
- Tiền hoàn được ghi nhận khi lệnh hoàn tiền thành công hoặc được hạch toán theo chính sách đã thống nhất.
- Một đơn có thể được thanh toán nhiều lần, thanh toán trước một phần hoặc thanh toán sau ngày ghi nhận doanh số.
- Một khoản hoàn trong tháng này có thể liên quan đến đơn bán từ tháng trước.

Vì vậy, không nên kỳ vọng:

\[
\text{Sales Amount} = \text{Cash Received}
\]

hoặc:

\[
\text{Net Cash Collected} = \text{Net Sales Revenue}
\]

trong mọi kỳ. Muốn đối chiếu chênh lệch cần xét công nợ, tiền đặt cọc, thuế, phí vận chuyển, thời điểm thanh toán, hoàn tiền và điều chỉnh kế toán.

### 3.1. Phạm vi của từng chỉ số

**Doanh số:** Trong bài này, Sales Amount là giá trị dòng hàng sau chiết khấu dòng và chiết khấu cấp đơn đã phân bổ, trước khi trừ tiền hoàn. Amount được quy đổi về reporting currency và loại trừ VAT/thuế thu hộ theo giả định mẫu.

**Tiền thu:** Là khoản tiền thực nhận thành công từ khách hàng. Nếu giao dịch có trạng thái pending, failed, void hoặc cancelled thì không tính vào Cash Received. Mỗi giao dịch tiền chỉ được ghi nhận một lần.

**Tiền hoàn:** Là khoản hoàn tiền thành công đã phát sinh. Yêu cầu hoàn đang chờ duyệt hoặc bị từ chối không được tính.

**Tiền thuần:** Là Cash Received trừ Refunds trong cùng filter context của báo cáo. Chỉ số có thể âm trong kỳ nếu tiền hoàn của các đơn cũ lớn hơn tiền thu mới trong kỳ.

Nếu cần doanh thu thuần sau hàng trả, hãy tạo measure riêng dựa trên FactSalesReturn/CreditNote và chính sách ghi nhận doanh thu. Không mặc định Refunds bằng Sales Returns: hoàn tiền có thể không đồng nghĩa hàng đã trả hoặc credit note đã được ghi nhận.

## 4. Chốt grain của ba fact table

Đây là bước quan trọng nhất để tránh double count.

| Fact table | Grain đề xuất | Khóa sự kiện | Amount chính |
|---|---|---|---|
| FactSalesLine | Một dòng sản phẩm của một giao dịch bán đã ghi nhận | SalesLineID | NetSalesReportingCurrency |
| FactPayment | Một giao dịch/thử thanh toán, đã chuẩn hóa còn một bản ghi cho mỗi transaction | PaymentTransactionID | ReceivedAmountReportingCurrency |
| FactRefund | Một yêu cầu/giao dịch hoàn, đã chuẩn hóa còn một bản ghi cho mỗi refund transaction | RefundTransactionID | RefundAmountReportingCurrency |

Ví dụ một đơn có ba dòng sản phẩm, hai lần thanh toán và một lần hoàn tiền sẽ có:

- Ba dòng trong FactSalesLine.
- Hai dòng trong FactPayment.
- Một dòng trong FactRefund.

Không merge cả ba fact thành một bảng chi tiết bằng OrderID rồi SUM amount. Khi đó ba dòng bán × hai dòng thanh toán × một dòng hoàn có thể tạo sáu dòng, làm doanh số và tiền thu bị nhân lên.

## 5. Thiết kế mô hình dữ liệu

Mô hình tham khảo:

~~~text
DimDate
  |-- active: RecognitionDate ------> FactSalesLine
  |-- inactive: PaymentDate --------> FactPayment
  |-- inactive: RefundDate ---------> FactRefund

DimOrder ---------> FactSalesLine / FactPayment / FactRefund
DimCustomer ------> FactSalesLine / FactPayment / FactRefund
DimChannel -------> FactSalesLine / FactPayment / FactRefund
DimRegion --------> FactSalesLine / FactPayment / FactRefund
DimProduct -------> FactSalesLine only
DimPaymentMethod -> FactPayment only
DimRefundReason --> FactRefund only
~~~

### 5.1. FactSalesLine

Các cột gợi ý:

| Cột | Ý nghĩa |
|---|---|
| SalesLineID | Khóa duy nhất dòng bán |
| OrderID | Mã đơn hàng |
| RecognitionDateKey | Ngày ghi nhận doanh số |
| ProductKey | Khóa sản phẩm |
| CustomerKey | Khóa khách hàng |
| ChannelKey | Khóa kênh |
| RegionKey | Khóa khu vực |
| SalesStatus | Trạng thái ghi nhận |
| NetSalesReportingCurrency | Doanh số sau discount, trước sales return |
| ReportingCurrencyCode | Đồng tiền báo cáo |

NetSalesReportingCurrency đã bao gồm quy tắc phân bổ chiết khấu cấp đơn. Không lặp toàn bộ OrderDiscount trên từng dòng nếu chưa phân bổ.

### 5.2. FactPayment

Một dòng là một transaction/thử thanh toán sau khi đã chuẩn hóa lịch sử trạng thái:

| Cột | Ý nghĩa |
|---|---|
| PaymentTransactionID | Khóa giao dịch nhận tiền |
| OrderID | Đơn hàng liên quan |
| PaymentDateKey | Ngày giao dịch được ghi nhận; với giao dịch thành công là ngày tiền được nhận |
| CustomerKey | Khách hàng |
| ChannelKey | Kênh liên quan nếu có |
| PaymentMethodKey | Tiền mặt, chuyển khoản, thẻ, ví... |
| PaymentStatus | Trạng thái giao dịch |
| ReceivedAmountReportingCurrency | Số tiền thực nhận đã quy đổi; không tính giao dịch chưa thành công |
| PaymentFeeReportingCurrency | Phí gắn với giao dịch nếu nguồn cung cấp và dùng cùng PaymentDateKey |
| OriginalAmount | Số tiền theo tiền tệ gốc |
| OriginalCurrencyCode | Tiền tệ gốc |

Nếu một đơn được trả bằng hai lần thanh toán, lưu hai giao dịch riêng. Có thể giữ trạng thái succeeded, failed hoặc pending để phục vụ giám sát. Nếu hệ thống nguồn có nhiều bản ghi trạng thái cho cùng PaymentTransactionID (ví dụ authorized, captured, settled), phải chuẩn hóa còn một bản ghi đại diện cho transaction và một trạng thái chuẩn trước khi nạp fact. Không cộng cả bản ghi capture và settlement nếu chúng mô tả cùng một khoản tiền.

### 5.3. FactRefund

Một dòng là một yêu cầu/transaction hoàn tiền sau khi đã chuẩn hóa lịch sử trạng thái:

| Cột | Ý nghĩa |
|---|---|
| RefundTransactionID | Khóa giao dịch hoàn |
| OriginalPaymentTransactionID | Giao dịch thu gốc nếu có |
| OrderID | Đơn hàng liên quan |
| RefundDateKey | Ngày trạng thái hoàn được ghi nhận; với giao dịch thành công là ngày hoàn tiền |
| CustomerKey | Khách hàng |
| RefundReasonKey | Lý do hoàn |
| RefundStatus | Trạng thái hoàn |
| RefundAmountReportingCurrency | Số tiền đã hoàn |
| OriginalAmount | Số tiền theo tiền tệ gốc |
| OriginalCurrencyCode | Tiền tệ gốc |

Một payment có thể được hoàn nhiều lần. Mỗi refund transaction có ID riêng; có thể giữ trạng thái requested, approved, succeeded hoặc failed để giám sát, nhưng measure chỉ cộng một lần khi giao dịch đã thành công. Không cộng các bản ghi trạng thái requested, approved và succeeded như ba khoản hoàn khác nhau.

## 6. Thiết lập relationship trong Power BI

### 6.1. Quan hệ ngày

Trong mô hình ví dụ, dùng một DimDate chung:

| From | To | Cardinality | Trạng thái |
|---|---|---|---|
| DimDate[DateKey] | FactSalesLine[RecognitionDateKey] | 1:* | Active |
| DimDate[DateKey] | FactPayment[PaymentDateKey] | 1:* | Inactive |
| DimDate[DateKey] | FactRefund[RefundDateKey] | 1:* | Inactive |

Filter direction nên là một chiều từ dimension sang fact trong mô hình thông thường. DimDate[DateKey] phải duy nhất và cùng kiểu dữ liệu với các foreign key.

Sales Amount dùng relationship active mặc định. Cash Received và Refunds kích hoạt relationship ngày tương ứng bên trong measure bằng USERELATIONSHIP.

### 6.2. Dùng một date slicer hay ba date slicer?

Với một DimDate chung, cùng một date slicer được diễn giải theo ngày phù hợp với từng measure:

- Sales Amount theo RecognitionDate.
- Cash Received theo PaymentDate.
- Refunds theo RefundDate.

Đây là cách tiện để xem doanh số ghi nhận, tiền thu và tiền hoàn phát sinh trong cùng một khoảng ngày. Tiêu đề dashboard phải ghi rõ date basis để người xem hiểu mỗi KPI đang dùng loại ngày nào.

Nếu người dùng cần chọn độc lập kỳ bán, kỳ thu và kỳ hoàn trên cùng trang, hãy tạo ba date dimension riêng (DimSalesDate, DimPaymentDate, DimRefundDate), mỗi dimension có relationship active đến fact tương ứng. Khi đó cần measure và slicer riêng cho từng loại ngày.

## 7. Viết measure DAX cho doanh số

Giả sử FactSalesLine đã chứa NetSalesReportingCurrency và SalesStatus. Relationship DimDate → FactSalesLine theo RecognitionDateKey đang active.

~~~dax
Sales Amount =
CALCULATE (
    SUM ( FactSalesLine[NetSalesReportingCurrency] ),
    FactSalesLine[SalesStatus] = "Recognized"
)
~~~

Measure này:

- Cộng doanh số sau chiết khấu.
- Chỉ tính dòng đã ghi nhận.
- Tự phản ứng với filter của ngày ghi nhận, sản phẩm, khách hàng, kênh và khu vực khi các relationship tương ứng hợp lệ.

Nếu nguồn chỉ nạp các dòng đã ghi nhận, có thể bỏ điều kiện SalesStatus. Không thêm điều kiện trạng thái tùy tiện nếu hệ thống dùng một bộ mã trạng thái khác.

### 7.1. Doanh số trước và sau chiết khấu

Nếu mô hình lưu riêng các amount:

Mỗi định nghĩa dưới đây là một measure riêng trong Power BI; tạo từng measure độc lập trong semantic model.

~~~dax
Gross Sales =
CALCULATE (
    SUM ( FactSalesLine[GrossSalesReportingCurrency] ),
    FactSalesLine[SalesStatus] = "Recognized"
)

Line Discount =
CALCULATE (
    SUM ( FactSalesLine[LineDiscountReportingCurrency] ),
    FactSalesLine[SalesStatus] = "Recognized"
)

Allocated Order Discount =
CALCULATE (
    SUM ( FactSalesLine[AllocatedOrderDiscountReportingCurrency] ),
    FactSalesLine[SalesStatus] = "Recognized"
)

Net Sales =
[Gross Sales]
    - [Line Discount]
    - [Allocated Order Discount]
~~~

Nếu đã có cột NetSalesReportingCurrency được kiểm thử ở ETL, dùng measure Sales Amount ở trên để tránh lặp logic ở nhiều dashboard. Chọn một định nghĩa chính thức trong semantic model.

## 8. Measure DAX cho tiền thu

Cash Received là tổng các giao dịch nhận tiền thành công theo PaymentDateKey:

~~~dax
Cash Received =
CALCULATE (
    SUM ( FactPayment[ReceivedAmountReportingCurrency] ),
    FactPayment[PaymentStatus] = "Succeeded",
    USERELATIONSHIP (
        DimDate[DateKey],
        FactPayment[PaymentDateKey]
    )
)
~~~

USERELATIONSHIP yêu cầu relationship giữa hai cột đã tồn tại trong model và đang ở trạng thái inactive. Hàm này kích hoạt relationship đó trong thời gian measure được tính.

Nếu nguồn có trạng thái Captured và Settled ở hai bản ghi khác nhau cho cùng một giao dịch, không đổi điều kiện thành IN {"Captured", "Settled"} để cộng cả hai. Trước hết phải xác định sự kiện nào thể hiện tiền đã nhận, sau đó chuẩn hóa một dòng canonical cho mỗi giao dịch tiền.

## 9. Measure DAX cho tiền hoàn

Refunds là tổng các giao dịch hoàn tiền thành công theo RefundDateKey:

~~~dax
Refunds =
CALCULATE (
    SUM ( FactRefund[RefundAmountReportingCurrency] ),
    FactRefund[RefundStatus] = "Succeeded",
    USERELATIONSHIP (
        DimDate[DateKey],
        FactRefund[RefundDateKey]
    )
)
~~~

Các yêu cầu hoàn chưa thành công không được cộng vào measure này. Nếu nguồn dùng trạng thái Completed hoặc Posted thay cho Succeeded, hãy dùng đúng trạng thái được Finance/payment owner xác nhận.

Refunds là tiền trả lại khách. Nếu cần đo giá trị hàng trả làm giảm doanh thu, hãy xây dựng FactSalesReturn hoặc FactCreditNote với ngày và chính sách ghi nhận riêng.

## 10. Measure tiền thuần

Tiền thuần sau hoàn tiền:

~~~dax
Net Cash Collected =
[Cash Received] - [Refunds]
~~~

Không cần viết lại CALCULATE và filter trạng thái trong measure này vì hai measure thành phần đã chứa logic nghiệp vụ. Cách viết này giúp tái sử dụng và kiểm thử từng phần. Nếu cần tính tiền quyết toán sau phí, tạo measure Net Settlement riêng bằng Cash Received trừ Refunds và Payment Fees; Payment Fees phải có nguồn, currency và date basis được chuẩn hóa như mục 16.

## 11. Ví dụ dữ liệu và kết quả

Giả sử tất cả amount đã được quy đổi sang VND và thuế thu hộ được loại khỏi doanh số.

### 11.1. FactSalesLine

| SalesLineID | OrderID | Recognition Date | Net Sales |
|---|---|---|---:|
| SL-001 | SO-1001 | 2026-11-01 | 540.000 |
| SL-002 | SO-1001 | 2026-11-01 | 360.000 |
| SL-003 | SO-1002 | 2026-11-02 | 450.000 |
| **Tổng** | | | **1.350.000** |

Sales Amount = 540.000 + 360.000 + 450.000 = **1.350.000 VND**.

### 11.2. FactPayment

| PaymentTransactionID | OrderID | Payment Date | Status | Received Amount |
|---|---|---|---|---:|
| PAY-001 | SO-1001 | 2026-11-02 | Succeeded | 500.000 |
| PAY-002 | SO-1001 | 2026-11-03 | Succeeded | 400.000 |
| PAY-003 | SO-1002 | 2026-11-04 | Succeeded | 450.000 |
| **Tổng** | | | | **1.350.000** |

Cash Received = 500.000 + 400.000 + 450.000 = **1.350.000 VND**.

SO-1001 được thanh toán hai lần. Cả hai giao dịch đều là khoản tiền thực nhận riêng nên đều được cộng.

### 11.3. FactRefund

| RefundTransactionID | OrderID | Refund Date | Status | Refund Amount |
|---|---|---|---|---:|
| REF-001 | SO-1001 | 2026-11-05 | Succeeded | 100.000 |
| REF-002 | SO-1002 | 2026-11-08 | Succeeded | 50.000 |
| **Tổng** | | | | **150.000** |

Refunds = 100.000 + 50.000 = **150.000 VND**.

### 11.4. Kết quả measure

| Measure | Kết quả |
|---|---:|
| Sales Amount | 1.350.000 VND |
| Cash Received | 1.350.000 VND |
| Refunds | 150.000 VND |
| Net Cash Collected | **1.200.000 VND** |

Ví dụ này cho thấy số tiền thuần sau hoàn bằng 1.350.000 - 150.000 = 1.200.000 VND. Trong thực tế, doanh số và tiền thu của một kỳ có thể khác do thời điểm ghi nhận và thanh toán.

## 12. Cách đọc date slicer và filter context

Với một DimDate chung và relationship như mục 6:

| Measure | Ngày dùng khi người dùng chọn khoảng thời gian |
|---|---|
| Sales Amount | RecognitionDate |
| Cash Received | PaymentDate |
| Refunds | RefundDate |
| Net Cash Collected | PaymentDate cho Cash Received trừ RefundDate cho Refunds |

Điều này có nghĩa Net Cash Collected trong một tháng là tiền thu phát sinh trong tháng trừ tiền hoàn phát sinh trong tháng. Nó không nhất thiết là tiền thu của các đơn được bán trong tháng đó.

Nếu cần trả lời “các đơn bán trong tháng này đã thu được bao nhiêu tiền đến nay?”, đó là phân tích theo cohort/order date. Cần mô hình liên kết theo OrderID, xác định cửa sổ theo dõi và measure riêng; không thay USERELATIONSHIP một cách tùy tiện.

## 13. Phân tích theo khách hàng, kênh và phương thức thanh toán

Các dimension thường dùng:

- DimCustomer: CustomerKey, segment và nhóm khách hàng.
- DimChannel: kênh phát sinh giao dịch.
- DimRegion: khu vực được xác định tại thời điểm của từng sự kiện.
- DimPaymentMethod: tiền mặt, thẻ, chuyển khoản, ví điện tử.
- DimRefundReason: lý do hoàn tiền.
- DimProduct: sản phẩm và ngành hàng, thường chỉ liên kết với FactSalesLine.

DimCustomer hoặc DimChannel có thể liên kết đến nhiều fact nếu cùng một định nghĩa và khóa được chuẩn hóa tại từng sự kiện. DimPaymentMethod chỉ có ý nghĩa với FactPayment; DimRefundReason chỉ có ý nghĩa với FactRefund.

DimOrder là dimension tùy chọn, một dòng cho mỗi OrderID, có thể liên kết một-nhiều đến cả ba fact để lọc các giao dịch thuộc cùng đơn. Không nối FactSalesLine trực tiếp với FactPayment hoặc FactRefund. Nếu không cần phân tích xuyên fact theo đơn, có thể giữ OrderID như degenerate dimension trong từng fact.

Không tự động phân bổ tiền thu hoặc tiền hoàn về từng sản phẩm bằng cách join OrderID sang các dòng bán. Nếu cần phân tích dòng tiền theo SKU, phải có quy tắc phân bổ payment/refund xuống order line được phê duyệt và tổng phân bổ phải khớp giao dịch gốc.

## 14. Thiết kế dashboard

### 14.1. Trang Executive Overview

KPI cards:

- Sales Amount.
- Cash Received.
- Refunds.
- Net Cash Collected.

Biểu đồ:

- Xu hướng bốn measure theo ngày/tháng.
- Doanh số theo kênh.
- Tiền thu theo phương thức thanh toán.
- Tiền hoàn theo lý do.

Ghi rõ date basis trong tiêu đề hoặc tooltip. Ví dụ: “Doanh số theo ngày ghi nhận” và “Tiền thu theo ngày giao dịch thành công”.

### 14.2. Trang Payment Monitoring

- Tiền thu theo Payment Method.
- Giao dịch thành công, thất bại và đang chờ.
- Số lượng giao dịch.
- Giá trị trung bình mỗi giao dịch nếu cần.
- Danh sách giao dịch lỗi để bộ phận phụ trách kiểm tra.

Không đưa giao dịch pending hoặc failed vào Cash Received.

### 14.3. Trang Refund Monitoring

- Refunds theo ngày hoàn.
- Refunds theo lý do.
- Số giao dịch hoàn.
- Hoàn một phần và hoàn toàn bộ.
- Refunds theo kênh hoặc nhóm khách hàng nếu dữ liệu cho phép.

Không gọi mọi refund là hàng trả. Một khoản hoàn có thể là goodwill refund, điều chỉnh giá hoặc hủy dịch vụ.

### 14.4. Trang Reconciliation

- Tổng payment theo ngày và payment provider.
- Tổng refund theo ngày.
- Chênh lệch với settlement report.
- Giao dịch trùng hoặc thiếu mã tham chiếu.
- Giao dịch chưa đối soát.
- Thời điểm dữ liệu cập nhật gần nhất.

## 15. Đối soát và kiểm tra chất lượng

### 15.1. Kiểm tra FactSalesLine

- SalesLineID duy nhất.
- RecognitionDateKey có trong DimDate.
- SalesStatus được chuẩn hóa.
- NetSalesReportingCurrency khớp quy tắc Gross Sales trừ discount.
- Tổng doanh số đối chiếu với báo cáo bán hàng/Finance trong cùng kỳ và cùng phạm vi.

### 15.2. Kiểm tra FactPayment

- PaymentTransactionID duy nhất theo grain đã chọn.
- Chỉ giao dịch thành công mới tính vào Cash Received.
- Không có bản ghi duplicate cho cùng một lần nhận tiền.
- PaymentDateKey có trong DimDate.
- Tổng theo ngày và payment provider đối chiếu với payment/settlement source theo cùng định nghĩa gross/net.

### 15.3. Kiểm tra FactRefund

- RefundTransactionID duy nhất.
- Chỉ hoàn thành công mới tính vào Refunds.
- Refund không vượt giá trị còn có thể hoàn theo chính sách, hoặc có exception được giải thích.
- RefundDateKey có trong DimDate.
- Tổng tiền hoàn đối chiếu với refund ledger/provider.

### 15.4. Kiểm tra measure

Tạo một trang kiểm thử với:

- Kỳ có dữ liệu.
- Kỳ không có dữ liệu.
- Giao dịch thất bại.
- Thanh toán nhiều đợt.
- Hoàn tiền một phần.
- Hoàn tiền của đơn bán ở kỳ trước.
- Filter theo Customer, Channel và Payment Method.
- Tổng toàn kỳ so với tổng chi tiết.

Các measure amount phải cộng được qua các chiều additive phù hợp. Không cộng distinct count theo tháng để ra số đơn duy nhất cả năm nếu một đơn có thể xuất hiện trong nhiều tháng.

## 16. Nhiều tiền tệ, thuế và phí

Không cộng trực tiếp amount VND, USD và EUR trong một measure.

Nếu có nhiều tiền tệ:

1. Lưu OriginalAmount và OriginalCurrencyCode.
2. Lưu ExchangeRate, RateDate và nguồn tỷ giá.
3. Quy đổi sang ReportingCurrency theo chính sách được Finance duyệt.
4. Lưu ReceivedAmountReportingCurrency và RefundAmountReportingCurrency.
5. Đối soát cả amount gốc và amount đã quy đổi.

Tiền thực nhận từ khách có thể bao gồm VAT, phí vận chuyển hoặc khoản thu hộ, trong khi Sales Amount có thể loại trừ các khoản đó. Hãy định nghĩa rõ phạm vi trước khi so sánh hai measure.

Payment Fees, chargebacks và settlement adjustments nên được lưu riêng. Nếu muốn tính Net Settlement, dùng measure:

~~~dax
Payment Fees =
CALCULATE (
    SUM ( FactPayment[PaymentFeeReportingCurrency] ),
    FactPayment[PaymentStatus] = "Succeeded",
    USERELATIONSHIP (
        DimDate[DateKey],
        FactPayment[PaymentDateKey]
    )
)

Net Settlement =
[Cash Received] - [Refunds] - [Payment Fees]
~~~

Chỉ dùng công thức này nếu Payment Fees đã được chuẩn hóa cùng currency, kỳ và chính sách ghi nhận.
Ví dụ trên giả định phí gắn với cùng PaymentDateKey của transaction. Nếu nhà cung cấp quyết toán vào ngày khác, hãy dùng FactSettlement có SettlementDateKey và measure theo ngày quyết toán riêng; không gán phí sang PaymentDate chỉ để dùng chung slicer.

## 17. Những lỗi DAX và mô hình thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Merge Sales, Payment và Refund theo OrderID | Amount bị nhân dòng | Giữ ba fact riêng |
| Cộng cột PaymentStatus event capture và settle | Tiền thu bị tính hai lần | Chuẩn hóa một sự kiện nhận tiền |
| Tính Refunds theo OrderDate | Lệch kỳ hoàn tiền | Dùng RefundDateKey |
| Không dùng USERELATIONSHIP cho payment/refund date | Slicer ngày không lọc đúng fact | Kích hoạt relationship tương ứng trong measure |
| Dùng tất cả trạng thái refund | Tính cả yêu cầu chưa hoàn thành | Lọc trạng thái thành công |
| Trừ Refunds khỏi Sales Amount mà không có credit note | Trộn dòng tiền với doanh thu | Tạo measure sales return riêng |
| Cộng nhiều currency | Tổng không có ý nghĩa | Quy đổi về reporting currency |
| Phân tích tiền thu theo Product bằng join thô | Payment bị nhân theo số dòng SKU | Dùng allocation bridge có kiểm soát |
| Đặt tên Net Profit cho Net Cash | Người xem hiểu sai chỉ số | Đặt tên Net Cash Collected |

## 18. Hiệu năng và quản trị semantic model

- Giữ star schema và relationship một chiều khi phù hợp.
- Tránh relationship many-to-many nếu chưa có bridge và quy tắc rõ.
- Dùng surrogate key/date key ổn định.
- Xử lý deduplication và currency conversion ở ETL khi có thể.
- Dùng measure dùng chung trong semantic model thay vì viết lại ở từng report.
- Ẩn cột khóa kỹ thuật không cần cho người dùng cuối.
- Định dạng measure amount theo reporting currency.
- Tạo description cho measure, nêu rõ date basis và status filter.
- Theo dõi refresh, model size và query performance.

Ví dụ mô tả measure trong semantic model:

| Measure | Description |
|---|---|
| Sales Amount | Doanh số sau chiết khấu, theo RecognitionDate, chỉ dòng Recognized, trước sales return |
| Cash Received | Tiền nhận thành công theo PaymentDate |
| Refunds | Tiền hoàn thành công theo RefundDate |
| Net Cash Collected | Cash Received trừ Refunds theo date basis của từng sự kiện |

## 19. Bảo mật và quyền truy cập

- Phân quyền workspace, app và semantic model theo vai trò.
- Dùng RLS khi người dùng chỉ được xem một khu vực hoặc nhóm khách hàng.
- Hạn chế chi tiết PaymentTransactionID, RefundTransactionID và thông tin khách hàng.
- Kiểm tra quyền export underlying data.
- Không để thông tin thẻ, tài khoản ngân hàng hoặc dữ liệu nhạy cảm không cần thiết trong dashboard.
- Kiểm thử RLS bằng tài khoản đại diện từng nhóm người dùng.

## 20. Checklist nghiệm thu

### Mô hình dữ liệu

- [ ] FactSalesLine, FactPayment và FactRefund có grain riêng?
- [ ] Khóa sự kiện của từng fact là duy nhất?
- [ ] Không join trực tiếp các fact gây fanout?
- [ ] DimDate có relationship active cho RecognitionDate?
- [ ] PaymentDate và RefundDate có relationship inactive hoặc date dimension riêng?
- [ ] Các dimension dùng chung có cùng định nghĩa và khóa?

### Measure DAX

- [ ] Sales Amount chỉ tính trạng thái ghi nhận hợp lệ?
- [ ] Cash Received chỉ tính giao dịch nhận tiền thành công?
- [ ] Refunds chỉ tính giao dịch hoàn thành công?
- [ ] Các measure payment/refund dùng USERELATIONSHIP đúng date key?
- [ ] Net Cash Collected = Cash Received - Refunds?
- [ ] Currency và tax basis đã được chuẩn hóa?
- [ ] Measure có description nêu date basis?

### Dashboard và đối soát

- [ ] KPI hiển thị rõ ngày ghi nhận, ngày thu và ngày hoàn?
- [ ] Có trang tổng quan, payment monitoring, refund monitoring và reconciliation?
- [ ] Tổng doanh số, payment và refund khớp nguồn theo cùng phạm vi?
- [ ] Có kiểm thử thanh toán nhiều đợt và hoàn tiền một phần?
- [ ] Người dùng hiểu Net Cash Collected không phải Net Profit?
- [ ] Quyền truy cập và export đã được kiểm tra?

**Ghi nhớ:** Doanh số, tiền thu và tiền hoàn là ba loại sự kiện khác nhau. Khi mỗi loại được lưu ở fact table đúng grain và measure dùng đúng ngày ghi nhận, dashboard có thể trình bày cả bốn chỉ số mà không nhân đôi giao dịch hoặc đánh đồng doanh thu với dòng tiền.
