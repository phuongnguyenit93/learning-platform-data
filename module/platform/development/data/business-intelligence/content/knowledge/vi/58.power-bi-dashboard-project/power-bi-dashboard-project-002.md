# Lập mô hình sao với dòng hàng, thanh toán và hoàn tiền ở đúng mức chi tiết

Một dashboard bán hàng thường cần trả lời đồng thời ba nhóm câu hỏi: doanh nghiệp đã bán được gì, khách hàng đã thanh toán bao nhiêu và doanh nghiệp đã hoàn lại bao nhiêu. Ba nhóm dữ liệu này liên quan cùng một đơn hàng nhưng phát sinh ở các sự kiện và mức chi tiết khác nhau.

Một đơn hàng có thể có nhiều dòng sản phẩm. Khách hàng có thể thanh toán một lần hoặc nhiều lần, dùng nhiều phương thức. Một giao dịch thanh toán có thể được phân bổ cho nhiều đơn hàng. Một đơn hàng hoặc dòng hàng có thể được hoàn tiền nhiều lần, hoàn một phần hoặc hoàn toàn. Nếu nối trực tiếp ba bảng chi tiết chỉ bằng Order ID, số dòng sẽ nhân lên và các số tiền bị cộng lặp.

Bài thực hành này xây dựng mô hình sao cho dự án Power BI bằng cách xác định grain trước, tách các fact theo quy trình nghiệp vụ, dùng dimension dùng chung để lọc và tổng hợp, sau đó kiểm tra số liệu bằng SQL và DAX. Trọng tâm là giữ đúng mức chi tiết của dòng hàng, phân bổ thanh toán và phân bổ hoàn tiền.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định business process và grain cho từng fact table.
2. Phân biệt order header, order line, payment transaction, payment allocation và refund allocation.
3. Thiết kế FactSalesOrderLine, FactPaymentAllocation và FactRefundAllocation.
4. Xác định dimension dùng chung và các role-playing date dimensions.
5. Thiết lập quan hệ one-to-many đúng chiều trong Power BI.
6. Giải thích vì sao join trực tiếp nhiều fact table gây fanout và double counting.
7. Viết SQL tổng hợp từng fact độc lập trước khi đối soát.
8. Viết DAX measure cho doanh thu, thanh toán, hoàn tiền và số đơn.
9. Phân biệt doanh thu bán hàng với dòng tiền thu và hoàn.
10. Kiểm tra grain, khóa, phân bổ, đối soát và tính toàn vẹn dữ liệu.
11. Thiết kế các trang dashboard phục vụ Sales, Finance và Operations.
12. Hoàn thiện checklist triển khai và nghiệm thu mô hình.

## 1. Đề bài dự án và phạm vi

### 1.1. Bối cảnh

Một doanh nghiệp bán lẻ có hệ thống bán hàng, cổng thanh toán và hệ thống xử lý hoàn tiền. Ban điều hành muốn có dashboard Power BI để theo dõi:

- Số đơn hàng và số dòng hàng.
- Số lượng bán theo sản phẩm.
- Doanh thu trước hoàn tiền.
- Số tiền đã thu thành công.
- Số tiền đã hoàn thành công.
- Tỷ lệ hoàn tiền.
- Phương thức thanh toán.
- Lý do hoàn tiền.
- So sánh ngày đặt hàng, ngày thanh toán và ngày hoàn tiền.

Các nguồn có cấu trúc khác nhau:

| Nguồn | Mức dữ liệu | Ví dụ |
|---|---|---|
| Orders | Một dòng mỗi đơn hàng | O100 |
| Order Lines | Một dòng mỗi sản phẩm trong đơn | O100-L01, O100-L02 |
| Payment Events | Một dòng mỗi sự kiện thanh toán | Capture, settlement, failed attempt |
| Payment Allocations | Một dòng phân bổ tiền thanh toán cho đơn | PAY01 phân bổ cho O100 |
| Refund Transactions | Một dòng mỗi giao dịch hoàn tiền | RF01 |
| Refund Allocations | Một dòng phân bổ hoàn tiền cho dòng hàng gốc | RF01 hoàn cho O100-L01 |

### 1.2. Kết quả cần bàn giao

Dự án cần có:

1. Sơ đồ business process.
2. Grain statement cho từng fact.
3. Danh sách dimension và khóa.
4. Star schema diagram.
5. Quy tắc xử lý payment/refund allocation.
6. SQL hoặc Power Query tạo các bảng mart.
7. Relationships trong Power BI Model view.
8. Bộ DAX measures.
9. Dashboard theo nhóm câu hỏi.
10. Data quality và reconciliation tests.
11. Tài liệu định nghĩa KPI và giới hạn số liệu.

### 1.3. Phạm vi và giả định

Trong ví dụ chính:

- Doanh thu bán hàng là giá trị dòng hàng sau giảm giá, trước hoàn tiền.
- Payment amount là số tiền đã capture hoặc ghi nhận thu thành công theo một sự kiện tài chính được chọn.
- Refund amount là số tiền hoàn đã thành công.
- Failed payment attempts không được cộng vào tiền đã thu.
- Authorization và capture không được cộng như hai khoản thu độc lập.
- Refund amount được lưu là số dương; khi tính dòng tiền ròng thì lấy tiền thu trừ tiền hoàn.
- Thuế, phí vận chuyển và phí cổng thanh toán được quản lý riêng hoặc phân bổ theo quy tắc được phê duyệt.
- Tất cả số tiền trong ví dụ cùng một loại tiền tệ. Dự án đa tiền tệ phải có quy tắc quy đổi riêng.

Các giả định này phải được xác nhận với Sales và Finance trước khi áp dụng vào dữ liệu thật.

## 2. Hiểu business process trước khi tạo bảng

### 2.1. Quy trình bán hàng

Một đơn hàng có thể chứa nhiều dòng hàng:

~~~text
Order O100
   |
   +-- Line 01: Product A, quantity 2
   |
   +-- Line 02: Product B, quantity 1
~~~

Mỗi dòng hàng có sản phẩm, số lượng, giá, chiết khấu và thành tiền riêng. Đơn hàng là cấp header; dòng hàng là cấp detail.

### 2.2. Quy trình thanh toán

Một đơn hàng có thể được thanh toán bằng nhiều lần hoặc nhiều phương thức:

~~~text
Order O100
   |
   +-- Payment PAY01: Card, 200
   |
   +-- Payment PAY02: Wallet, 130
~~~

Một giao dịch thanh toán cũng có thể được phân bổ cho nhiều hóa đơn/đơn hàng trong một số hệ thống. Vì vậy cần xác định payment transaction và payment allocation có cùng grain hay không.

### 2.3. Quy trình hoàn tiền

Một đơn hàng có thể được hoàn một phần hoặc nhiều lần:

~~~text
Order O100
   |
   +-- Refund RF01 -> Line 01: 90
   |
   +-- Refund RF02 -> Line 02: 30
~~~

Một refund transaction có thể hoàn cho nhiều dòng hàng. Nếu chỉ có tổng tiền hoàn ở header, không được tự chia số tiền cho sản phẩm khi chưa có quy tắc phân bổ được duyệt.

### 2.4. Vì sao ba quy trình cần ba fact?

| Quy trình | Sự kiện được đo | Grain |
|---|---|---|
| Sales | Bán một dòng hàng | Một dòng mỗi order line |
| Payment | Phân bổ một giao dịch thanh toán cho một đơn hàng | Một dòng mỗi payment transaction-order allocation |
| Refund | Phân bổ một giao dịch hoàn tiền cho một dòng hàng gốc | Một dòng mỗi refund transaction-order line allocation |

Ba quy trình dùng chung một số dimension như Date, Customer và Order, nhưng không có cùng grain. Do đó, không gộp chúng thành một bảng detail duy nhất.

## 3. Xác định grain cho từng fact table

### 3.1. Grain là gì?

Grain là câu mô tả chính xác một dòng trong fact table đại diện cho sự kiện hoặc đối tượng nào.

Ví dụ:
- Một dòng trong FactSalesOrderLine đại diện cho một dòng sản phẩm trong một đơn hàng.
- Một dòng trong FactPaymentAllocation đại diện cho một phần tiền của một giao dịch thanh toán được phân bổ cho một đơn hàng.
- Một dòng trong FactRefundAllocation đại diện cho một phần tiền hoàn được phân bổ cho một dòng hàng gốc.

Grain phải được chốt trước khi chọn measure, khóa và relationship.

### 3.2. Grain statement

| Fact | Grain statement | Khóa nghiệp vụ duy nhất |
|---|---|---|
| FactSalesOrderLine | Một dòng cho mỗi order line | OrderLineID |
| FactPaymentAllocation | Một dòng cho mỗi payment transaction được phân bổ cho một order | PaymentTransactionID + OrderID + AllocationSequence |
| FactRefundAllocation | Một dòng cho mỗi refund transaction được phân bổ cho một order line | RefundTransactionID + OrderLineID + AllocationSequence |

Nếu nguồn đã có AllocationID duy nhất, dùng AllocationID làm business key. Nếu một cặp transaction-order hoặc transaction-order-line có nhiều lần phân bổ, cần thêm sequence hoặc allocation ID để phân biệt.

### 3.3. Grain khác nhau không phải lỗi

FactSalesOrderLine có thể có 100 dòng cho 20 đơn. FactPaymentAllocation có thể có 24 dòng cho 20 đơn. FactRefundAllocation có thể có 7 dòng cho 20 đơn.

Số dòng không cần bằng nhau. Điều quan trọng là mỗi dòng có ý nghĩa rõ và các measure chỉ được tổng hợp trong phạm vi grain phù hợp.

### 3.4. Không đưa số liệu header vào fact detail nếu chưa phân bổ

Ví dụ, một đơn có shipping fee 30. Nếu có ba order lines và shipping fee được copy thành 30 trên cả ba dòng, tổng shipping fee sẽ thành 90.

Có hai cách:
- Tạo FactOrderCharge với grain một dòng mỗi khoản phí ở cấp order.
- Phân bổ 30 cho ba dòng theo một quy tắc được duyệt, chẳng hạn theo tỷ trọng giá trị dòng hàng.

Không lặp giá trị header trên từng detail row rồi cộng như measure thông thường.

## 4. Thiết kế FactSalesOrderLine

### 4.1. Grain

Một dòng FactSalesOrderLine đại diện cho một dòng sản phẩm của một đơn hàng tại thời điểm ghi nhận bán hàng.

### 4.2. Các trường đề xuất

| Cột | Vai trò | Ghi chú |
|---|---|---|
| SalesLineKey | Surrogate key | Khóa thay thế trong warehouse |
| OrderKey | Foreign key | Liên kết DimOrder |
| OrderLineID | Business key | Mã dòng hàng nguồn |
| OrderDateKey | Foreign key | Ngày đặt hàng |
| CustomerKey | Foreign key | Khách hàng tại thời điểm giao dịch |
| ProductKey | Foreign key | Sản phẩm |
| StoreKey | Foreign key | Cửa hàng/kênh bán |
| CurrencyKey | Foreign key | Loại tiền |
| Quantity | Measure | Số lượng bán |
| GrossSalesAmount | Measure | Giá trị trước giảm giá |
| DiscountAmount | Measure | Chiết khấu |
| NetSalesBeforeRefund | Measure | Gross trừ discount |
| TaxAmount | Measure | Thuế nếu ghi nhận ở line grain |

Không đưa RefundAmount vào FactSalesOrderLine nếu hoàn tiền xảy ra sau bán hàng và được quản lý như một business process riêng.

### 4.3. Công thức dòng hàng

~~~text
GrossSalesAmount = Quantity * UnitPrice
NetSalesBeforeRefund = GrossSalesAmount - DiscountAmount
~~~

Nếu có promotion, voucher, bundle hoặc discount ở cấp order, phải xác định cách phân bổ xuống line hoặc giữ ở fact cấp order charge riêng.

### 4.4. Ví dụ dữ liệu

| OrderLineID | OrderID | Product | Qty | Gross | Discount | Net before refund |
|---|---|---|---:|---:|---:|---:|
| O100-L01 | O100 | Product A | 2 | 200 | 20 | 180 |
| O100-L02 | O100 | Product B | 1 | 150 | 0 | 150 |
| O101-L01 | O101 | Product A | 1 | 100 | 10 | 90 |

Tổng NetSalesBeforeRefund:
- O100 = 180 + 150 = 330.
- O101 = 90.
- Toàn bộ ví dụ = 420.

### 4.5. Đơn hàng bị hủy hoặc thay đổi

Cần thống nhất:
- Dòng bị hủy có được giữ trong fact không?
- Hủy trước khi ghi nhận bán có NetSales bằng 0 hay không có dòng?
- Hủy sau khi ghi nhận bán có tạo reversal/cancellation event không?
- Sửa số lượng hoặc giá có ghi đè hay tạo adjustment record?

Với báo cáo lịch sử có yêu cầu audit, nên giữ được trạng thái và sự kiện điều chỉnh thay vì âm thầm ghi đè dữ liệu đã công bố.

## 5. Thiết kế FactPaymentAllocation

### 5.1. Phân biệt payment transaction và payment allocation

Payment transaction là sự kiện thanh toán ở cổng thanh toán hoặc sổ giao dịch. Payment allocation là phần tiền của giao dịch đó được gán cho một order.

Ví dụ một payment transaction 300 có thể được phân bổ:
- 200 cho O100.
- 100 cho O101.

Nếu báo cáo theo order, cần một dòng cho mỗi allocation. Nếu lưu một dòng payment 300 rồi gắn nhiều OrderID, grain không rõ.

### 5.2. Grain

Một dòng FactPaymentAllocation đại diện cho một phần của một giao dịch thanh toán thành công được phân bổ cho một đơn hàng.

### 5.3. Các trường đề xuất

| Cột | Vai trò | Ghi chú |
|---|---|---|
| PaymentAllocationKey | Surrogate key | Khóa thay thế |
| PaymentAllocationID | Business key | ID phân bổ duy nhất |
| PaymentTransactionID | Degenerate dimension | Mã giao dịch thanh toán |
| OrderKey | Foreign key | Đơn hàng được phân bổ |
| OrderDateKey | Foreign key | Ngày đặt đơn gốc, phục vụ cohort analysis |
| CustomerKey | Foreign key | Khách hàng |
| PaymentDateKey | Foreign key | Ngày thanh toán |
| PaymentMethodKey | Foreign key | Card, wallet, bank transfer |
| CurrencyKey | Foreign key | Loại tiền |
| AllocatedPaymentAmount | Measure | Số tiền phân bổ thành công |
| AllocatedFeeAmount | Measure tùy chọn | Phí được phân bổ theo policy |

Fact này chỉ chứa các khoản thanh toán được ghi nhận thành công theo sự kiện tài chính đã chọn. Failed attempt không được cộng vào Captured Amount.

### 5.4. Authorization, capture và settlement

Một payment gateway có thể ghi nhiều trạng thái:
- Authorization.
- Capture.
- Settlement.
- Reversal.
- Failed attempt.

Nếu cộng cả authorization và capture, một khoản thanh toán có thể bị tính hai lần. Chọn một sự kiện tài chính đại diện cho số tiền đã thu trong KPI, thường là capture thành công hoặc settlement theo quy tắc Finance.

Nếu cần phân tích tỷ lệ thanh toán thất bại, tạo FactPaymentAttempt riêng với grain một dòng cho mỗi lần thử thanh toán. Không trộn attempt thất bại với số tiền đã thu thành công.

### 5.5. Ví dụ phân bổ

| PaymentAllocationID | TransactionID | OrderID | Method | Allocated amount |
|---|---|---|---|---:|
| PA01 | PAY01 | O100 | Card | 200 |
| PA02 | PAY02 | O100 | Wallet | 130 |
| PA03 | PAY03 | O101 | Card | 90 |

Tổng tiền thanh toán phân bổ:
- O100 = 330.
- O101 = 90.
- Toàn bộ = 420.

Nếu một transaction có nhiều allocation rows, tổng AllocatedPaymentAmount theo transaction phải khớp số tiền được phép phân bổ của transaction đó.

### 5.6. Khi nào cần FactPaymentEvent riêng?

Tạo FactPaymentEvent nếu cần phân tích:
- Authorization.
- Capture.
- Settlement.
- Reversal.
- Gateway response.
- Processing latency.

Grain khi đó là một dòng cho mỗi payment event ID. Không cộng tất cả event amount như tiền thu. Cần phân loại event type và quy tắc signed amount để không đếm cả vòng đời của một khoản thanh toán nhiều lần.

## 6. Thiết kế FactRefundAllocation

### 6.1. Phân biệt refund transaction và refund allocation

Refund transaction là sự kiện hoàn tiền được ghi nhận bởi hệ thống thanh toán. Refund allocation là phần tiền hoàn được phân bổ cho một order line cụ thể.

Ví dụ một refund transaction 120 có thể gồm:
- 90 hoàn cho O100-L01.
- 30 hoàn cho O100-L02.

### 6.2. Grain

Một dòng FactRefundAllocation đại diện cho một phần của một refund transaction được phân bổ cho một order line gốc.

### 6.3. Các trường đề xuất

| Cột | Vai trò | Ghi chú |
|---|---|---|
| RefundAllocationKey | Surrogate key | Khóa thay thế |
| RefundAllocationID | Business key | ID phân bổ duy nhất |
| RefundTransactionID | Degenerate dimension | Mã giao dịch hoàn |
| OrderKey | Foreign key | Đơn hàng gốc |
| OrderLineID | Degenerate dimension | Dòng hàng được hoàn |
| CustomerKey | Foreign key | Khách hàng |
| ProductKey | Foreign key | Sản phẩm gốc |
| OriginalOrderDateKey | Foreign key | Ngày đặt đơn gốc |
| RefundDateKey | Foreign key | Ngày hoàn tiền |
| RefundReasonKey | Foreign key | Lý do hoàn |
| CurrencyKey | Foreign key | Loại tiền |
| RefundedQuantity | Measure | Số lượng hoàn |
| AllocatedRefundAmount | Measure | Số tiền hoàn phân bổ |

Một dòng hàng có thể có nhiều refund allocations nếu khách được hoàn từng phần ở nhiều thời điểm.

### 6.4. Ví dụ

| RefundAllocationID | RefundTransactionID | OrderLineID | Refund qty | Refund amount |
|---|---|---|---:|---:|
| RA01 | RF01 | O100-L01 | 1 | 90 |
| RA02 | RF02 | O100-L02 | 0 | 30 |

Tổng hoàn tiền của O100 = 120.

Ví dụ RA02 có RefundedQuantity bằng 0 vì đây là khoản điều chỉnh giá hoặc goodwill refund không gắn với việc trả lại số lượng hàng. Trong dữ liệu thật, hãy phân biệt quantity return, price adjustment, shipping refund và goodwill compensation.

### 6.5. Refund ở header grain không được tự gán cho sản phẩm

Nếu nguồn chỉ lưu RefundTransactionID, OrderID và RefundAmount:
- Có thể tạo FactRefundTransaction ở grain một dòng mỗi refund transaction.
- Có thể báo cáo refund theo ngày, order hoặc customer.
- Không thể báo cáo refund theo Product một cách đáng tin cậy nếu không có allocation rule.

Chỉ tạo FactRefundAllocation khi nguồn có dòng phân bổ hoặc có quy tắc phân bổ được business owner phê duyệt. Tổng allocated refund theo transaction phải đối soát với header refund amount.

### 6.6. Refund không phải lúc nào cũng là return

Refund có thể xảy ra mà không có hàng trả về:
- Hoàn phí vận chuyển.
- Hoàn một phần giá.
- Goodwill compensation.
- Điều chỉnh thanh toán.
- Hủy dịch vụ.

Return có thể xảy ra trước khi hoàn tiền. Nếu cần phân tích logistics và tiền hoàn, cân nhắc tách FactReturnEvent và FactRefundAllocation vì hai quy trình có thời điểm và trạng thái khác nhau.

## 7. Thiết kế các dimension dùng chung

### 7.1. Dimension là gì?

Dimension cung cấp ngữ cảnh để lọc và nhóm các fact:
- Ai mua?
- Mua sản phẩm nào?
- Ở cửa hàng/khu vực nào?
- Vào ngày nào?
- Thanh toán bằng cách nào?
- Hoàn tiền vì lý do gì?

Dimension cần có khóa duy nhất ở phía one của relationship.

### 7.2. Danh sách dimension

| Dimension | Grain | Thuộc tính ví dụ | Fact sử dụng |
|---|---|---|---|
| DimDate | Một dòng mỗi ngày | Date, Month, Quarter, Year | Sales, Payment, Refund |
| DimCustomer | Một dòng mỗi phiên bản khách hàng | Customer Segment, Region | Cả ba |
| DimProduct | Một dòng mỗi sản phẩm/phiên bản | SKU, Category, Brand | Sales, Refund |
| DimStore | Một dòng mỗi cửa hàng/phiên bản | Store, Region | Sales và Refund nếu có |
| DimOrder | Một dòng mỗi đơn hàng | Order Number, Channel, Order Type | Cả ba |
| DimPaymentMethod | Một dòng mỗi phương thức | Card, Wallet, Bank | Payment |
| DimRefundReason | Một dòng mỗi lý do | Damaged, Wrong Item, Goodwill | Refund |
| DimCurrency | Một dòng mỗi loại tiền | Currency Code, Decimal Places | Cả ba |

DimOrder là dimension giao dịch tùy chọn, hữu ích khi cần lọc hoặc đối soát các fact theo cùng một đơn hàng. Nếu không cần thuộc tính order-level để phân tích, Order Number có thể được giữ như degenerate dimension trong từng fact.

### 7.3. Surrogate key

Dùng surrogate key cho dimension:
- CustomerKey.
- ProductKey.
- StoreKey.
- DateKey.
- OrderKey.

Không mặc định business key luôn ổn định hoặc duy nhất theo thời gian. Nếu dimension dùng Slowly Changing Dimension Type 2, mỗi phiên bản có surrogate key riêng và effective date.

Với Customer/Product SCD2, phải chọn chính sách thời điểm gắn phiên bản. Ví dụ, phân tích refund theo cohort đơn hàng thường dùng CustomerKey/ProductKey tại thời điểm đặt hàng hoặc bán hàng gốc; phân tích trạng thái hiện tại có thể dùng phiên bản hiện hành. Không trộn hai cách gán trong cùng một KPI nếu chưa ghi rõ định nghĩa.

### 7.4. Conformed dimensions

Một dimension dùng chung cho nhiều fact được gọi là conformed dimension nếu có cùng định nghĩa và cách sử dụng.

Ví dụ:
- DimCustomer lọc sales, payment và refund.
- DimOrder lọc các sự kiện thuộc cùng đơn.
- DimProduct lọc sales line và refund allocation.
- Date dimensions phân biệt ngày đặt hàng, ngày thanh toán và ngày hoàn tiền.

Không tạo ba bảng Customer khác nhau với định nghĩa Region khác nhau nếu muốn so sánh nhất quán giữa các fact.

### 7.5. Role-playing date dimensions

Một sự kiện có thể có nhiều ngày:
- OrderDate.
- PaymentDate.
- RefundDate.
- SettlementDate.

Trong Power BI, có thể dùng các bản sao role-playing của DimDate như DimOrderDate, DimPaymentDate và DimRefundDate để các slicer hoạt động độc lập và có relationship active rõ ràng.

Một lựa chọn khác là dùng một DimDate với một active relationship và các inactive relationships được kích hoạt trong measure bằng USERELATIONSHIP. Chọn cách nào phụ thuộc nhu cầu phân tích đồng thời nhiều loại ngày.

## 8. Sơ đồ star schema cho dự án

### 8.1. Mô hình logic

~~~mermaid
flowchart LR
    OD[DimOrderDate] --> S[FactSalesOrderLine]
    OD --> P[FactPaymentAllocation]
    OD --> R[FactRefundAllocation]
    PD[DimPaymentDate] --> P
    RD[DimRefundDate] --> R
    O[DimOrder] --> S
    O --> P
    O --> R
    C[DimCustomer] --> S
    C --> P
    C --> R
    PR[DimProduct] --> S
    PR --> R
    ST[DimStore] --> S
    PM[DimPaymentMethod] --> P
    RR[DimRefundReason] --> R
~~~

Sơ đồ rút gọn chỉ thể hiện các dimension dùng chung và các role-playing dates. DimCurrency cũng liên kết 1:* tới cả ba fact nhưng được lược khỏi sơ đồ để dễ đọc. Mỗi relationship cần có khóa và cardinality được xác minh bằng dữ liệu thực tế.

### 8.2. Relationships đề xuất

| From dimension | To fact | Cardinality | Filter direction |
|---|---|---|---|
| DimOrder | FactSalesOrderLine | 1:* | Single |
| DimOrder | FactPaymentAllocation | 1:* | Single |
| DimOrder | FactRefundAllocation | 1:* | Single |
| DimCustomer | FactSalesOrderLine | 1:* | Single |
| DimCustomer | FactPaymentAllocation | 1:* | Single |
| DimCustomer | FactRefundAllocation | 1:* | Single |
| DimOrderDate | FactSalesOrderLine | 1:* | Single |
| DimOrderDate | FactPaymentAllocation | 1:* | Single |
| DimOrderDate | FactRefundAllocation | 1:* | Single |
| DimPaymentDate | FactPaymentAllocation | 1:* | Single |
| DimRefundDate | FactRefundAllocation | 1:* | Single |
| DimProduct | FactSalesOrderLine | 1:* | Single |
| DimProduct | FactRefundAllocation | 1:* | Single |
| DimStore | FactSalesOrderLine | 1:* | Single |
| DimPaymentMethod | FactPaymentAllocation | 1:* | Single |
| DimRefundReason | FactRefundAllocation | 1:* | Single |
| DimCurrency | FactSalesOrderLine | 1:* | Single |
| DimCurrency | FactPaymentAllocation | 1:* | Single |
| DimCurrency | FactRefundAllocation | 1:* | Single |

DimOrderDate lọc các fact theo ngày đặt đơn gốc; DimPaymentDate lọc theo ngày thanh toán; DimRefundDate lọc theo ngày hoàn. FactPaymentAllocation giữ OrderDateKey để có thể phân tích payment theo cohort đơn hàng, đồng thời giữ PaymentDateKey để phân tích dòng tiền theo ngày thực thu.

Trong relationship table, quan hệ DimOrderDate tới FactRefundAllocation dùng OriginalOrderDateKey; quan hệ DimRefundDate tới cùng fact dùng RefundDateKey. Hai quan hệ có mục đích khác nhau và được lọc bằng hai role-playing dimensions riêng.

### 8.3. Không nối trực tiếp fact với fact

Không tạo quan hệ trực tiếp:
- FactSalesOrderLine ↔ FactPaymentAllocation.
- FactSalesOrderLine ↔ FactRefundAllocation.
- FactPaymentAllocation ↔ FactRefundAllocation.

Dùng DimOrder, DimCustomer, Date và các conformed dimensions để lọc nhiều fact. Microsoft khuyến nghị star schema với dimension để lọc/nhóm và fact để tổng hợp; việc liên kết trực tiếp hai fact bằng many-to-many thường hạn chế cách lọc và có thể bỏ sót dữ liệu khi chất lượng khóa không tốt.

### 8.4. Tránh quan hệ hai chiều không cần thiết

Ưu tiên single-direction filtering từ dimension tới fact. Quan hệ Both có thể tạo đường lọc mơ hồ, đặc biệt khi nhiều fact dùng chung dimension.

Chỉ dùng bidirectional khi có yêu cầu rõ, hiểu tác động và đã kiểm tra không tạo ambiguity hoặc ảnh hưởng RLS.

### 8.5. Bridge table khi có many-to-many

Nếu một payment transaction phân bổ cho nhiều order, FactPaymentAllocation chính là bảng ở grain allocation để thể hiện mối quan hệ này.

Nếu một khách hàng có nhiều tài khoản hoặc một đơn có nhiều campaign attribution, có thể cần bridge riêng:
- BridgeCustomerAccount.
- BridgeOrderCampaign.
- BridgeOrderSalesRep.

Bridge phải có grain và quy tắc phân bổ rõ. Nếu có allocation percentage, tổng tỷ lệ theo đối tượng phải đạt 100% hoặc có trạng thái chưa phân bổ được giải thích.

## 9. Minh họa lỗi fanout khi join trực tiếp

### 9.1. Dữ liệu một đơn

Order O100 có:

**Sales lines**

| OrderLineID | NetSalesBeforeRefund |
|---|---:|
| O100-L01 | 180 |
| O100-L02 | 150 |
| Tổng | 330 |

**Payment allocations**

| PaymentTransactionID | AllocatedPaymentAmount |
|---|---:|
| PAY01 | 200 |
| PAY02 | 130 |
| Tổng | 330 |

**Refund allocations**

| RefundTransactionID | AllocatedRefundAmount |
|---|---:|
| RF01 | 90 |
| RF02 | 30 |
| Tổng | 120 |

### 9.2. Fanout xảy ra như thế nào?

Khi join ba bảng detail bằng OrderKey, mỗi bảng có hai dòng cho O100. Kết quả có:

2 sales lines × 2 payment allocations × 2 refund allocations = 8 rows.

Mỗi sales line lặp lại bốn lần. Mỗi payment allocation lặp lại bốn lần. Mỗi refund allocation lặp lại bốn lần.

| Measure | Tổng đúng | Tổng sau join sai |
|---|---:|---:|
| Net Sales | 330 | 1.320 |
| Captured Payment | 330 | 1.320 |
| Refund | 120 | 480 |

Số tiền bị nhân lên dù dữ liệu nguồn không thay đổi. Đây là fanout/double counting do join các tập detail có quan hệ one-to-many cùng lúc.

### 9.3. SQL sai để minh họa

~~~sql
SELECT
  SUM(s.NetSalesBeforeRefund) AS SalesAmount,
  SUM(p.AllocatedPaymentAmount) AS PaymentAmount,
  SUM(r.AllocatedRefundAmount) AS RefundAmount
FROM FactSalesOrderLine AS s
JOIN FactPaymentAllocation AS p
  ON s.OrderKey = p.OrderKey
JOIN FactRefundAllocation AS r
  ON s.OrderKey = r.OrderKey
WHERE s.OrderKey = 100;
~~~

Không dùng mẫu này cho báo cáo thực tế. Điều kiện join theo OrderKey không làm cho các dòng detail tự ghép thành một grain duy nhất.

### 9.4. Cách đúng: tổng hợp từng fact trước

~~~sql
WITH sales_by_order AS (
  SELECT
    OrderKey,
    SUM(NetSalesBeforeRefund) AS SalesAmount
  FROM FactSalesOrderLine
  GROUP BY OrderKey
),
payments_by_order AS (
  SELECT
    OrderKey,
    SUM(AllocatedPaymentAmount) AS CapturedAmount
  FROM FactPaymentAllocation
  GROUP BY OrderKey
),
refunds_by_order AS (
  SELECT
    OrderKey,
    SUM(AllocatedRefundAmount) AS RefundedAmount
  FROM FactRefundAllocation
  GROUP BY OrderKey
)
SELECT
  o.OrderKey,
  COALESCE(s.SalesAmount, 0) AS SalesAmount,
  COALESCE(p.CapturedAmount, 0) AS CapturedAmount,
  COALESCE(r.RefundedAmount, 0) AS RefundedAmount,
  COALESCE(p.CapturedAmount, 0)
    - COALESCE(r.RefundedAmount, 0) AS NetCashMovement
FROM DimOrder AS o
LEFT JOIN sales_by_order AS s
  ON o.OrderKey = s.OrderKey
LEFT JOIN payments_by_order AS p
  ON o.OrderKey = p.OrderKey
LEFT JOIN refunds_by_order AS r
  ON o.OrderKey = r.OrderKey;
~~~

Mỗi CTE được tổng hợp về một dòng mỗi OrderKey trước khi kết hợp. Đây là bảng đối soát cấp order; semantic model vẫn nên giữ ba fact riêng để phân tích theo ngày, sản phẩm, phương thức thanh toán và lý do hoàn.

## 10. Xây dựng bảng dữ liệu bằng SQL

### 10.1. Chuẩn hóa dimension và khóa

Trước khi tạo fact:
- Làm sạch business keys.
- Tạo surrogate keys.
- Chuẩn hóa currency code.
- Chuẩn hóa timezone.
- Xử lý unknown member.
- Xác định effective date cho SCD2.
- Kiểm tra dimension key duy nhất.

Nên có một unknown key thống nhất, ví dụ -1, cho các dòng chưa map được, đồng thời ghi DQ issue. Không tự thay khóa thiếu bằng một giá trị có ý nghĩa nghiệp vụ.

### 10.2. Tạo FactSalesOrderLine

Ví dụ SQL minh họa:

~~~sql
CREATE TABLE mart.FactSalesOrderLine AS
SELECT
  s.SalesLineKey,
  o.OrderKey,
  s.OrderLineID,
  s.OrderDateKey,
  s.CustomerKey,
  s.ProductKey,
  s.StoreKey,
  s.CurrencyKey,
  s.Quantity,
  s.GrossSalesAmount,
  s.DiscountAmount,
  s.GrossSalesAmount - s.DiscountAmount
    AS NetSalesBeforeRefund,
  s.TaxAmount
FROM staging.OrderLines AS s
JOIN mart.DimOrder AS o
  ON s.OrderID = o.OrderNumber;
~~~

Ví dụ giả định bước staging đã lookup và gắn SalesLineKey, OrderDateKey, CustomerKey, ProductKey, StoreKey và CurrencyKey. DimOrder chỉ cung cấp OrderKey; không lấy các khóa line/product/customer từ DimOrder. Nếu staging chưa có surrogate keys, phải lookup từng dimension theo business key và effective date trước khi tạo fact.

### 10.3. Tạo FactPaymentAllocation

~~~sql
CREATE TABLE mart.FactPaymentAllocation AS
SELECT
  a.PaymentAllocationKey,
  a.PaymentAllocationID,
  a.PaymentTransactionID,
  o.OrderKey,
  a.OrderDateKey,
  a.CustomerKey,
  a.PaymentDateKey,
  a.PaymentMethodKey,
  a.CurrencyKey,
  a.AllocatedPaymentAmount,
  a.AllocatedFeeAmount
FROM staging.PaymentAllocations AS a
JOIN mart.DimOrder AS o
  ON a.OrderID = o.OrderNumber
WHERE a.AllocationStatus = 'SUCCESS';
~~~

Điều kiện SUCCESS cần ánh xạ với trạng thái tài chính được Finance phê duyệt. Nếu nguồn lưu cả authorization và capture, phải chọn đúng event và không đưa cả hai vào bảng tiền thu.

### 10.4. Tạo FactRefundAllocation

~~~sql
CREATE TABLE mart.FactRefundAllocation AS
SELECT
  r.RefundAllocationKey,
  r.RefundAllocationID,
  r.RefundTransactionID,
  o.OrderKey,
  r.OrderLineID,
  r.CustomerKey,
  r.ProductKey,
  r.OriginalOrderDateKey,
  r.RefundDateKey,
  r.RefundReasonKey,
  r.CurrencyKey,
  r.RefundedQuantity,
  r.AllocatedRefundAmount
FROM staging.RefundAllocations AS r
JOIN mart.DimOrder AS o
  ON r.OrderID = o.OrderNumber
WHERE r.RefundStatus = 'SUCCESS';
~~~

Nếu refund source chỉ có header amount mà không có line allocation, tạo FactRefundTransaction ở grain transaction. Không giả lập ProductKey hoặc OrderLineID để tạo phân tích sản phẩm.

### 10.5. SCD Type 2 cho Customer/Product

Nếu thuộc tính Customer Segment hoặc Product Category thay đổi theo thời gian:
- Lưu effective_from và effective_to.
- Có cờ current_record.
- Fact trỏ tới surrogate key đúng tại thời điểm sự kiện.
- Không dùng business key hiện tại để ghi đè lịch sử nếu báo cáo cần historical truth.

Ví dụ khách hàng chuyển từ Segment A sang Segment B. Giao dịch tháng trước cần giữ Segment A nếu policy báo cáo theo thuộc tính tại thời điểm giao dịch.

### 10.6. Incremental load và idempotency

Với pipeline tăng dần:
- Chọn watermark theo source event time hoặc update timestamp phù hợp.
- Xử lý late-arriving events.
- Dùng MERGE theo business key hoặc replace partition.
- Đảm bảo chạy lại không tạo duplicate allocations.
- Reconcile tổng tiền trước và sau load.
- Chỉ tiến watermark sau khi batch được commit thành công.

Payment/refund thường có trạng thái thay đổi sau giao dịch ban đầu. Chỉ lọc theo CreatedAt có thể bỏ sót cập nhật trạng thái; cần xem source update time hoặc event log.

## 11. Thiết lập model trong Power BI

### 11.1. Nạp dimension và fact

Trong Power BI Desktop:
1. Get Data từ warehouse hoặc curated data mart.
2. Nạp dimension trước hoặc cùng lúc với fact.
3. Kiểm tra data type của key.
4. Đặt tên bảng theo vai trò.
5. Ẩn surrogate key khỏi report field list nếu người dùng không cần.
6. Đặt format cho tiền, số lượng và ngày.
7. Tạo measures trong bảng Measures riêng nếu phù hợp.

### 11.2. Tạo relationships

Trong Model view:
- Dimension ở phía 1.
- Fact ở phía *.
- Relationship active nếu là đường lọc mặc định.
- Cross-filter direction Single cho hầu hết quan hệ dimension-to-fact.
- Không nối các fact detail trực tiếp.
- Kiểm tra duplicate ở dimension key trước khi tạo relationship.

### 11.3. Role-playing dates

Có thể tạo:
- DimOrderDate.
- DimPaymentDate.
- DimRefundDate.

DimOrderDate lọc ngày đặt hàng và ngày đặt của đơn gốc trên refund allocation. DimPaymentDate lọc ngày thanh toán. DimRefundDate lọc ngày hoàn tiền.

Cách này cho phép dashboard đặt ba slicer ngày độc lập. Nếu chỉ cần một date slicer dùng cho một vai trò tại một thời điểm, có thể dùng một DimDate với active/inactive relationships và USERELATIONSHIP trong DAX.

### 11.4. Kiểm tra cardinality

Trước khi xác nhận 1:*:
- Cột dimension key phải unique.
- Fact foreign key có thể lặp.
- Không có key null ngoài trường hợp unknown member được thiết kế.
- Không có relationship many-to-many do dimension bị duplicate ngoài dự kiến.

Power BI có thể tự đoán cardinality nhưng cần kiểm tra lại bằng profiling và quy tắc nghiệp vụ.

### 11.5. Kiểm tra filter propagation

Tạo một table visual thử:
- Order Number.
- Product.
- Sales Amount.
- Captured Amount.
- Refund Amount.

Chọn một Order Number và xác nhận các fact được lọc qua DimOrder. Chọn Product và xác nhận sales/refund thay đổi; payment allocation không nhất thiết thay đổi theo Product vì payment chưa được phân bổ tới line.

Đây là hành vi đúng nếu payment fact chỉ có grain order allocation.

## 12. Xây dựng DAX measures

### 12.1. Các measure cơ bản

~~~dax
Sales Before Refunds =
SUM(FactSalesOrderLine[NetSalesBeforeRefund])

Captured Amount =
SUM(FactPaymentAllocation[AllocatedPaymentAmount])

Refund Amount =
SUM(FactRefundAllocation[AllocatedRefundAmount])

Net Cash Movement =
[Captured Amount] - [Refund Amount]

Distinct Orders =
DISTINCTCOUNT(FactSalesOrderLine[OrderKey])

Sales Quantity =
SUM(FactSalesOrderLine[Quantity])

Refunded Quantity =
SUM(FactRefundAllocation[RefundedQuantity])

Refund Transactions =
DISTINCTCOUNT(FactRefundAllocation[RefundTransactionID])

Payment Allocations =
COUNTROWS(FactPaymentAllocation)

Payment Transactions =
DISTINCTCOUNT(FactPaymentAllocation[PaymentTransactionID])
~~~

Refund Transactions là distinct count trên allocation fact. Nếu một refund transaction phân bổ cho nhiều dòng, transaction chỉ được đếm một lần trong tổng toàn bộ nhưng có thể xuất hiện trong nhiều nhóm sản phẩm. Vì vậy distinct count không cộng được qua các category.

Payment Transactions cũng là distinct count. Nếu một payment transaction được phân bổ cho nhiều order, transaction có thể xuất hiện trong nhiều nhóm Order nhưng chỉ được đếm một lần ở Grand Total.

### 12.2. Refund theo ngày hoàn tiền và theo cohort đơn hàng

Hai câu hỏi khác nhau:

- Refund by Refund Date: trong tháng này đã hoàn bao nhiêu tiền?
- Refund by Original Order Date: các đơn được đặt trong tháng đó cuối cùng đã bị hoàn bao nhiêu?

Nếu dùng DimRefundDate, measure phản ánh dòng tiền hoàn phát sinh trong kỳ. Nếu dùng DimOrderDate, measure phản ánh refund gắn với cohort đơn hàng.

Không gọi cả hai là Refund theo tháng mà không ghi rõ date basis.

### 12.3. Refund rate theo order cohort

~~~dax
Refund Amount - Order Cohort =
SUM(FactRefundAllocation[AllocatedRefundAmount])

Refund Rate - Order Cohort =
DIVIDE(
    [Refund Amount - Order Cohort],
    [Sales Before Refunds]
)
~~~

Measure này giả định DimOrderDate có relationship active với OrderDateKey của FactSalesOrderLine và OriginalOrderDateKey của FactRefundAllocation. Nó đo refund allocations của các đơn thuộc cohort ngày đặt hàng đang chọn.

### 12.4. Net sales after refunds

~~~dax
Sales After Refunds - Order Cohort =
[Sales Before Refunds] - [Refund Amount - Order Cohort]
~~~

Đây là giá trị bán hàng sau hoàn tiền theo order cohort, theo giả định refund được phân bổ đầy đủ cho dòng hàng gốc và cùng loại tiền tệ. Nếu có refund không phân bổ được hoặc chargeback, cần hiển thị riêng.

### 12.5. Phân biệt net cash và net sales

- Sales Before Refunds: giá trị dòng hàng sau giảm giá, trước hoàn tiền.
- Captured Amount: tiền đã thu thành công.
- Refund Amount: tiền đã hoàn thành công.
- Net Cash Movement: tiền thu trừ tiền hoàn trong khoảng thời gian giao dịch tiền.
- Sales After Refunds - Order Cohort: doanh thu dòng hàng trừ hoàn tiền phân bổ cho các đơn trong cohort.

Các chỉ số này không nhất thiết bằng nhau do thời điểm thu tiền, trả góp, công nợ, thuế, phí vận chuyển, phí thanh toán, chargeback và chênh lệch tỷ giá.

### 12.6. Distinct count không cộng được

Một order có thể có nhiều product category. Khi đếm distinct order theo từng category, một order có thể xuất hiện ở nhiều category. Tổng Grand Total phải được tính lại trên toàn bộ filter context, không cộng các số distinct count của từng category.

Dùng DISTINCTCOUNT cho OrderKey hoặc RefundTransactionID. Không thay bằng SUM của số đếm theo từng nhóm nếu cần tổng distinct chính xác.

## 13. Thiết kế dashboard Power BI

### 13.1. Trang Executive Overview

KPI cards:
- Sales Before Refunds.
- Captured Amount.
- Refund Amount.
- Net Cash Movement.
- Distinct Orders.
- Refund Rate - Order Cohort.

Biểu đồ:
- Sales trend theo Order Date.
- Captured trend theo Payment Date.
- Refund trend theo Refund Date.
- Sales by Region.
- Sales by Product Category.

Ghi rõ date basis trên tiêu đề và tooltip.

### 13.2. Trang Sales Line Analysis

Phân tích:
- Product.
- Category.
- Quantity.
- Gross sales.
- Discount.
- Net sales before refund.
- Store/Region.
- Order Date.

Không cộng header-level order amount ở grain line. Nếu cần shipping/tax ở cấp order, hiển thị từ fact riêng hoặc phân bổ đã được kiểm chứng.

### 13.3. Trang Payment Analysis

Phân tích:
- Captured Amount.
- Payment Method.
- Payment Date.
- Payment Allocation Count.
- Payment Transaction Count.
- Fees.
- Failed Attempts nếu có FactPaymentAttempt riêng.

Không tính failed attempts là tiền đã thu. Không đếm authorization và capture như hai giao dịch thu độc lập.

### 13.4. Trang Refund Analysis

Phân tích:
- Refund Amount.
- Refunded Quantity.
- Refund Reason.
- Refund Date.
- Product/Category.
- Original Order Date.
- Refund Transactions.

Nếu refund chưa có line allocation, chỉ phân tích ở cấp transaction/order và ghi rõ giới hạn.

### 13.5. Trang Order Reconciliation

Hiển thị theo Order:
- Sales Before Refunds.
- Captured Amount.
- Refund Amount.
- Net Cash Movement.
- Sales After Refunds - Order Cohort.
- Difference/Exception Status.

Đây là trang đối soát, không phải bằng chứng rằng mọi chỉ số kế toán phải bằng nhau. Cần xác định các khoản còn thiếu như tax, shipping, outstanding, fees, chargebacks và FX.

### 13.6. Interaction và drill-through

- Slicer Order Date.
- Slicer Payment Date.
- Slicer Refund Date.
- Customer/Region/Product.
- Drill-through tới Order Detail.
- Tooltip cho định nghĩa KPI và date basis.
- Bookmark cho Executive và Operations views.

Không dùng slicer ngày chung nếu người xem không hiểu nó đang lọc ngày đặt hàng, thanh toán hay hoàn tiền.

## 14. Data quality và reconciliation tests

### 14.1. Kiểm tra grain và khóa

| Test | Quy tắc | Kết quả mong đợi |
|---|---|---|
| Sales line uniqueness | OrderLineID hoặc SalesLineKey duy nhất | Không duplicate |
| Payment allocation uniqueness | PaymentAllocationID duy nhất | Không duplicate |
| Refund allocation uniqueness | RefundAllocationID duy nhất | Không duplicate |
| Dimension uniqueness | Dimension surrogate key duy nhất | Không duplicate |
| Orphan keys | Fact foreign key có dimension match | Không orphan ngoài unknown key |

### 14.2. Kiểm tra phân bổ thanh toán

Theo từng PaymentTransactionID:
- Tổng AllocatedPaymentAmount không vượt amount được phép phân bổ.
- Tổng allocation khớp payment capture/settlement theo policy.
- Currency giống nhau hoặc có conversion rule.
- Không có allocation thành công cho transaction thất bại.
- Không cộng cả authorization và capture.

### 14.3. Kiểm tra phân bổ hoàn tiền

Theo từng RefundTransactionID:
- Tổng AllocatedRefundAmount khớp refund header amount.
- OrderLineID thuộc đúng OrderID.
- ProductKey khớp sản phẩm của dòng gốc.
- RefundDate không trước thời điểm nghiệp vụ cho phép.
- Tổng refund không vượt số tiền có thể hoàn, trừ ngoại lệ được duyệt.
- Không có allocation trùng.

### 14.4. Kiểm tra đối soát theo order

Tạo order-level aggregates:
- Sales Amount.
- Captured Amount.
- Refund Amount.

So sánh với nguồn order/payment/refund. Sai lệch cần được phân loại:
- Chưa thanh toán hết.
- Thanh toán nhiều đợt.
- Refund pending/failed.
- Shipping/tax.
- Payment fee.
- FX.
- Chargeback.
- Allocation chưa hoàn tất.

Không ép các tổng bằng nhau bằng cách sửa số liệu hoặc bỏ các trạng thái chưa xử lý.

### 14.5. Kiểm tra tính nhất quán trong Power BI

- Chọn một OrderKey và so sánh SQL với DAX.
- Chọn một ProductKey và kiểm tra sales/refund.
- Chọn Payment Method và kiểm tra captured amount.
- Thử nhiều date slicers.
- Kiểm tra Grand Total của DISTINCTCOUNT.
- So sánh visual tổng với order reconciliation query.
- Kiểm tra blank/unknown dimension members.
- Kiểm tra row-level security nếu có.

## 15. Hiệu năng và vận hành mô hình

### 15.1. Giảm cardinality không cần thiết

- Dùng integer surrogate keys.
- Không đưa full transaction text vào dimension.
- Giữ timestamp chi tiết ở fact khi cần; tạo DateKey riêng.
- Ẩn các cột kỹ thuật khỏi report view.
- Không đưa cột không dùng vào semantic model.

### 15.2. Aggregation

Khi dữ liệu lớn, có thể tạo summary tables:
- Sales by Date/Product/Region.
- Payment by Date/Method/Region.
- Refund by Date/Reason/Product.

Mỗi summary table phải có grain rõ và được đối soát với fact detail. Không join các summary table có grain khác nhau trực tiếp nếu chưa chuẩn hóa khóa nhóm.

### 15.3. Incremental refresh

Nếu fact có partition theo ngày:
- FactSalesOrderLine có thể refresh theo OrderDate.
- FactPaymentAllocation theo PaymentDate.
- FactRefundAllocation theo RefundDate hoặc update timestamp, tùy cách xử lý late-arriving updates.

Refund có thể phát sinh muộn cho đơn cũ. Nếu chỉ refresh theo OriginalOrderDate, hệ thống có thể bỏ sót refund mới. Cần dùng RefundDate hoặc rolling reprocess window phù hợp.

### 15.4. Monitoring

Theo dõi:
- Row count theo batch.
- Sum sales/payment/refund.
- Latest business date.
- Allocation mismatch.
- Orphan key count.
- Refresh duration.
- Query duration.
- Model size.
- Failed refresh.
- DAX measure reconciliation.

## 16. Quy trình triển khai dự án từng bước

### Bước 1 – Chốt câu hỏi nghiệp vụ

Sales, Finance và Operations xác nhận KPI, date basis và trạng thái giao dịch được tính.

### Bước 2 – Profile nguồn

Kiểm tra:
- Order header/lines.
- Payment transaction/allocation.
- Refund transaction/allocation.
- Business keys.
- Duplicate.
- Null.
- Currency.
- Status transitions.
- Timestamp/timezone.

### Bước 3 – Viết grain statement

Ghi grain cho từng fact trước khi tạo table hoặc relationship.

### Bước 4 – Thiết kế dimensions

Xác định:
- Date roles.
- Customer.
- Product.
- Store.
- Order.
- Payment method.
- Refund reason.
- Currency.

### Bước 5 – Tạo facts độc lập

Tạo sales line, payment allocation và refund allocation. Không flatten ba quy trình vào một bảng.

### Bước 6 – Tạo allocation logic

Xác nhận payment/refund header totals được phân bổ đúng. Ghi policy cho các khoản không thể phân bổ.

### Bước 7 – Tạo semantic model

Thiết lập one-to-many relationships, single-direction filters và role-playing dates.

### Bước 8 – Viết measures

Tạo measure riêng cho sales, payment, refund, cash movement và cohort refund rate.

### Bước 9 – Dựng dashboard

Tạo các trang Executive, Sales, Payment, Refund và Reconciliation.

### Bước 10 – Kiểm thử

Chạy grain checks, allocation checks, reconciliation, DAX validation và security tests.

### Bước 11 – UAT

Sales xác nhận sales metrics; Finance xác nhận payment/refund và date basis; người dùng điều hành xác nhận dashboard trả lời đúng câu hỏi.

### Bước 12 – Publish và vận hành

Ghi owner, refresh schedule, data cutoff, support contact, version và quy trình xử lý issue.

## 17. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gộp sales, payment, refund vào một fact | Grain không nhất quán | Tách fact theo business process |
| Join ba fact bằng OrderID | Fanout và double counting | Aggregate độc lập hoặc dùng star schema |
| Lưu payment header amount trên từng allocation | Tổng payment bị lặp | Lưu allocated amount ở allocation grain |
| Copy refund header amount vào từng line | Refund bị nhân theo số line | Có refund allocation hoặc giữ header fact |
| Cộng authorization và capture | Tiền thu bị đếm hai lần | Chọn một financial event chuẩn |
| Cộng failed payment attempts | Báo cáo tiền thu cao hơn thực tế | Tách FactPaymentAttempt |
| Coi sales amount là cash collected | Nhầm doanh thu với dòng tiền | Tạo measures riêng |
| Dùng Refund Date để tính cohort refund | Sai mẫu số/thời gian phân tích | Phân biệt Original Order Date và Refund Date |
| Gán refund header vào Product tùy ý | Phân tích sản phẩm sai | Chỉ phân bổ khi có rule được duyệt |
| Quan hệ fact-to-fact many-to-many | Filter khó hiểu và thiếu linh hoạt | Dùng conformed dimensions/bridge |
| Dùng Both direction mọi nơi | Ambiguous path, giảm hiệu năng | Ưu tiên Single direction |
| Dùng distinct count rồi cộng subtotal | Grand Total sai | Tính lại distinct count trong filter context |
| Không xử lý currency | Cộng các loại tiền không tương thích | Quy đổi theo FX policy |
| Lặp order-level shipping trên từng line | Shipping bị cộng nhiều lần | Fact charge riêng hoặc allocation |
| Refresh theo order date duy nhất | Bỏ sót refund đến muộn | Reprocess theo refund/update date |
| Không kiểm tra dimension keys | Relationship sai hoặc refresh fail | DQ uniqueness và orphan tests |

## 18. Bài tập thực hành

Dùng dữ liệu O100 tại mục 9:
- Sales lines: 180 và 150.
- Payment allocations: 200 và 130.
- Refund allocations: 90 và 30.

**Câu 1.** Viết grain statement cho ba fact table.

**Câu 2.** Vì sao một đơn hàng có thể có nhiều payment allocations?

**Câu 3.** Một refund transaction hoàn cho hai order lines. FactRefundAllocation cần có bao nhiêu dòng?

**Câu 4.** Tính NetSalesBeforeRefund của O100.

**Câu 5.** Tính Captured Amount của O100.

**Câu 6.** Tính Refund Amount của O100.

**Câu 7.** Tính Net Cash Movement theo dữ liệu ví dụ.

**Câu 8.** Nếu join trực tiếp ba bảng detail theo OrderKey, kết quả có bao nhiêu dòng?

**Câu 9.** Vì sao Sales Amount bị thành 1.320 sau join sai?

**Câu 10.** Viết cách tổng hợp từng fact theo OrderKey trước khi đối soát.

**Câu 11.** Nêu dimension dùng chung cho ba fact và dimension chỉ dùng cho một số fact.

**Câu 12.** Phân biệt Refund by Refund Date và Refund by Original Order Date.

**Câu 13.** Vì sao failed payment attempt không được cộng vào Captured Amount?

**Câu 14.** Nếu refund header amount không có line allocation, có thể phân tích refund theo Product không? Giải thích.

**Câu 15.** Nêu ít nhất năm data quality tests cho payment/refund allocation.

**Câu 16.** Vì sao DISTINCTCOUNT số đơn theo category không cộng được thành tổng?

**Câu 17.** Một đơn có shipping fee ở header. Nêu hai cách tránh cộng lặp shipping fee.

**Câu 18.** Thiết kế các trang chính cho dashboard và nêu KPI trên mỗi trang.

### Gợi ý tự đối chiếu

1. Sales: một dòng mỗi order line; Payment: một dòng mỗi payment transaction-order allocation; Refund: một dòng mỗi refund transaction-order line allocation.
2. Vì khách có thể trả nhiều đợt hoặc nhiều phương thức; một payment cũng có thể được phân bổ cho nhiều order.
3. Hai dòng allocation, mỗi dòng gắn với một order line và số tiền phân bổ tương ứng.
4. 180 + 150 = 330.
5. 200 + 130 = 330.
6. 90 + 30 = 120.
7. 330 - 120 = 210.
8. 2 × 2 × 2 = 8 dòng.
9. Mỗi sales line lặp bốn lần nên 330 × 4 = 1.320.
10. Dùng ba CTE/group by độc lập theo OrderKey rồi join các kết quả đã tổng hợp.
11. Order, Customer và các date roles có thể dùng chung; Product dùng cho Sales/Refund; PaymentMethod chỉ dùng Payment; RefundReason chỉ dùng Refund.
12. Refund Date đo tiền hoàn phát sinh trong kỳ; Original Order Date đo hoàn tiền gắn với cohort đơn được đặt trong kỳ.
13. Vì attempt thất bại chưa tạo ra khoản tiền thu thành công.
14. Không, trừ khi có allocation rule được phê duyệt; nếu không chỉ báo cáo theo order/transaction.
15. Unique allocation ID, tổng allocation khớp header, không vượt amount, status thành công, đúng order, đúng line/product, currency hợp lệ, không orphan key.
16. Một order có thể xuất hiện ở nhiều category; Grand Total tính distinct trên toàn filter context.
17. Tạo FactOrderCharge ở grain order charge hoặc phân bổ shipping xuống line theo policy đã duyệt.
18. Executive Overview; Sales Line Analysis; Payment Analysis; Refund Analysis; Order Reconciliation.

### Checklist nghiệm thu mô hình sao

- [ ] Business processes đã được xác định riêng.
- [ ] Grain statement có cho từng fact.
- [ ] FactSalesOrderLine có một dòng mỗi order line.
- [ ] FactPaymentAllocation có một dòng mỗi payment-order allocation.
- [ ] FactRefundAllocation có một dòng mỗi refund-order-line allocation.
- [ ] Payment transaction và allocation được phân biệt.
- [ ] Refund transaction và line allocation được phân biệt.
- [ ] Không cộng authorization và capture như hai khoản thu.
- [ ] Failed attempts được tách khỏi captured amount.
- [ ] Refund header không bị lặp trên nhiều line.
- [ ] Header charges được giữ riêng hoặc phân bổ có policy.
- [ ] Dimension keys duy nhất.
- [ ] Fact foreign keys có mapping hoặc unknown member rõ.
- [ ] Conformed dimensions được định nghĩa thống nhất.
- [ ] Date roles được mô hình hóa rõ.
- [ ] Relationships chủ yếu là 1:* và single direction.
- [ ] Không nối trực tiếp các fact detail.
- [ ] Many-to-many có bridge/allocation grain và rule rõ.
- [ ] SQL aggregate/reconciliation không tạo fanout.
- [ ] DAX measures tách sales, payment, refund và cash movement.
- [ ] Distinct count được kiểm tra Grand Total.
- [ ] Currency và FX policy được xác nhận.
- [ ] Refund late-arriving được xử lý trong refresh strategy.
- [ ] Dashboard ghi rõ date basis.
- [ ] Tooltip, drill-through và security được kiểm thử.
- [ ] Sales, Finance và Report Owner ký UAT.
- [ ] Có owner, SLA, refresh, version và support path.

## 19. Tài liệu tham khảo chính thức

- [Microsoft Learn — Understand star schema and the importance for Power BI](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema): phân biệt dimension/fact, grain, surrogate key và role-playing dimensions.
- [Microsoft Learn — Many-to-many relationship guidance](https://learn.microsoft.com/en-us/power-bi/guidance/relationships-many-to-many): lý do tránh liên kết trực tiếp các fact bằng many-to-many và cách dùng dimension/bridge.
- [Microsoft Learn — Model relationships in Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-relationships-understand): cardinality, cross-filter direction, active/inactive relationships và USERELATIONSHIP.
- [Microsoft Learn — Create and manage relationships in Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-create-and-manage-relationships): thiết lập relationship và kiểm tra ambiguity.
- [Microsoft Learn — DISTINCTCOUNT function (DAX)](https://learn.microsoft.com/en-us/dax/distinctcount-function-dax): distinct count và tính không cộng được của grand total.
- [Microsoft Learn — End-to-end: From raw data to a shared Power BI app](https://learn.microsoft.com/en-us/power-bi/create-reports/tutorial-end-to-end-power-bi): hướng dẫn xây semantic model star schema và chia sẻ report.

**Ghi nhớ:** Mỗi fact table phải có một grain rõ ràng và ổn định. Sales line, payment allocation và refund allocation là ba quy trình khác nhau; hãy giữ chúng thành các fact riêng, kết nối qua dimension dùng chung và tổng hợp độc lập khi cần đối soát. Đừng join các bảng detail theo OrderID rồi cộng tiền. Phân biệt doanh thu, tiền thu và tiền hoàn; chỉ phân bổ xuống sản phẩm khi có dữ liệu hoặc quy tắc được phê duyệt. Một mô hình tốt phải cho ra số liệu đúng ở cả chi tiết, subtotal và grand total.
