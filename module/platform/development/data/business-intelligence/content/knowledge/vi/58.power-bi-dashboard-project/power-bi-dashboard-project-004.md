# Đối chiếu đơn A thu 100 tháng 1 và hoàn 20 tháng 2 với số tiền thuần 80

> **Chương:** Dự án dashboard Power BI  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu dự án

Dự án xây dựng một báo cáo Power BI cho tình huống một đơn hàng A thu được 100 trong tháng 1 và phát sinh hoàn tiền 20 trong tháng 2. Báo cáo phải thể hiện đúng dòng tiền theo tháng phát sinh giao dịch, đồng thời cho biết giá trị thuần của đơn hàng sau khi tính cả khoản hoàn.

Sau bài học, người học có thể:

- Phân biệt doanh số đơn hàng, tiền thu, tiền hoàn và số tiền thuần.
- Chọn đúng grain cho bảng giao dịch thu/hoàn.
- Mô hình hóa đơn hàng và các sự kiện thanh toán/hoàn tiền.
- Phân biệt ngày đặt đơn với ngày phát sinh giao dịch tiền.
- Viết measure DAX cho tiền thu, tiền hoàn, dòng tiền thuần và giá trị thuần theo đơn.
- Thiết kế bộ lọc thời gian mà không làm mất khoản hoàn khi xem theo cohort đơn hàng.
- Xây dashboard theo tháng giao dịch và theo tháng đặt đơn.
- Đối soát kết quả Power BI với dữ liệu nguồn.
- Kiểm tra các trường hợp hoàn một phần, hoàn nhiều lần, giao dịch đảo và dữ liệu trùng.
- Phát hành dashboard có định nghĩa KPI, nguồn dữ liệu, thời điểm cập nhật và giới hạn diễn giải rõ ràng.

## 2. Tình huống nghiệp vụ và câu hỏi cần trả lời

Đơn hàng A được tạo trong tháng 1. Khách hàng thanh toán 100 trong tháng 1. Sau đó, doanh nghiệp hoàn lại 20 cho khách hàng trong tháng 2. Không có khoản thu hoặc hoàn nào khác trong ví dụ.

| Sự kiện | Tháng phát sinh | Số tiền có dấu |
|---|---|---:|
| Thu tiền đơn A | Tháng 1 | +100 |
| Hoàn tiền một phần đơn A | Tháng 2 | -20 |
| **Dòng tiền thuần sau hai sự kiện** | **Lũy kế** | **80** |

Dashboard cần trả lời riêng:

1. Trong tháng 1, đã thu bao nhiêu tiền?
2. Trong tháng 2, đã hoàn bao nhiêu tiền?
3. Dòng tiền thuần phát sinh trong từng tháng là bao nhiêu?
4. Tính đến hết tháng 2, đơn A còn lại bao nhiêu tiền thuần?
5. Nếu chọn tháng 1 trên bộ lọc giao dịch, người xem có đang xem dòng tiền tháng 1 hay giá trị vòng đời của các đơn đặt trong tháng 1?

Câu hỏi thứ năm rất quan trọng. Một bộ lọc ngày giao dịch tháng 1 chỉ chọn sự kiện tháng 1; nó không tự động có nghĩa là xem toàn bộ lịch sử thu/hoàn của các đơn được tạo trong tháng 1.

### 2.1. Phạm vi và giả định

- Đơn vị tiền trong ví dụ là đơn vị tiền tệ giả định, không gắn với VND hay một currency thực tế.
- Đơn A có ngày đặt trong tháng 1.
- Khoản thu 100 được ghi nhận là sự kiện Collection trong tháng 1.
- Khoản hoàn 20 được ghi nhận là sự kiện Refund trong tháng 2.
- Refund được lưu dưới dạng số âm trong cột SignedAmount.
- Không có thuế, phí, chargeback, tỷ giá hoặc khoản điều chỉnh khác.
- Ví dụ chỉ có một đơn và hai sự kiện để tập trung vào logic ngày và dấu của số tiền.

Khi triển khai thực tế, cần xác nhận định nghĩa tiền thu, tiền hoàn, thời điểm ghi nhận, currency, timezone và chính sách kế toán/thanh toán của tổ chức.

## 3. Phân biệt các khái niệm tiền

Không nên dùng một KPI chung tên Sales cho mọi loại giá trị.

| Khái niệm | Ý nghĩa | Ví dụ đơn A |
|---|---|---:|
| Order Amount | Giá trị đơn hàng theo hệ thống bán hàng | Theo đơn đặt |
| Collection | Tiền thực tế thu từ khách hàng | 100 |
| Refund | Tiền trả lại khách hàng | 20 theo trị tuyệt đối |
| Net Cash Movement | Thu cộng với hoàn theo dấu của giao dịch | +100 tháng 1; -20 tháng 2 |
| Net Collected per Order | Tổng collection và refund gắn với đơn, trong phạm vi lịch sử được chọn | 80 |
| Recognized Revenue | Doanh thu được ghi nhận theo chính sách kế toán | Không suy ra trực tiếp từ dữ liệu thu/hoàn này |

Tiền thu thuần 80 trong bài là tổng các sự kiện tiền gắn với đơn A, không tự động đồng nghĩa với doanh thu kế toán đã ghi nhận. Nếu cần báo cáo recognized revenue, phải có dữ liệu và quy tắc ghi nhận của Finance.

### 3.1. Công thức nghiệp vụ

~~~text
Net Cash Movement = Collection Amount + Signed Refund Amount

Net Collected per Order
  = SUM(All Collection and Refund Events for the Order)
~~~

Với đơn A:

~~~text
Month 1 Net Cash Movement = +100
Month 2 Net Cash Movement = -20
Cumulative Net Cash Movement through Month 2 = 100 - 20 = 80
Order A Net Collected = 80
~~~

Nếu trình bày Refund Amount như một KPI dương để người xem dễ đọc, measure Refund Amount phải đổi dấu khi tổng hợp các dòng Refund âm. Còn measure Net Cash Movement phải giữ nguyên dấu của giao dịch.

## 4. Thiết kế dữ liệu nguồn

Để tính đúng theo tháng phát sinh, mỗi lần thu hoặc hoàn phải là một sự kiện riêng.

### 4.1. Bảng FactCashEvent

Grain: một dòng cho một sự kiện tiền được ghi nhận trong hệ thống thanh toán hoặc sổ giao dịch đã chọn.

| TransactionID | OrderID | EventType | EventDate | SignedAmount | OriginalTransactionID |
|---|---|---|---|---:|---|
| TX-001 | A | Collection | 2026-01-15 | 100 | |
| TX-002 | A | Refund | 2026-02-10 | -20 | TX-001 |

Ngày cụ thể trong bảng là ngày minh họa để phân loại sự kiện vào tháng 1 và tháng 2 năm 2026. Nếu nguồn thực tế có ngày khác, dùng timestamp nguồn đã được thống nhất.

Các trường khuyến nghị khác:

- CurrencyCode: mã tiền tệ.
- PaymentMethod: phương thức thanh toán.
- TransactionStatus: trạng thái giao dịch.
- SourceSystem: hệ thống nguồn.
- SourceTransactionID: định danh giao dịch nguồn.
- IngestedAt: thời điểm dữ liệu được nạp.
- RefundReason: lý do hoàn tiền.
- IsReversal: cờ giao dịch đảo nếu hệ thống có khái niệm này.

### 4.2. Bảng DimOrder

Grain: một dòng cho một đơn hàng.

| OrderID | OrderDate | CustomerID | OrderStatus |
|---|---|---|---|
| A | 2026-01-10 | C-001 | Partially Refunded |

DimOrder có thể chứa thêm channel, region, product category hoặc sales owner tùy nhu cầu phân tích. Không lưu lặp tổng tiền thu/hoàn vào DimOrder nếu các giá trị này có thể được tính từ nhiều sự kiện trong FactCashEvent.

### 4.3. Vì sao không gộp thu và hoàn vào một dòng đơn?

Nếu chỉ lưu một cột NetAmount = 80 trên đơn A, dashboard theo tháng giao dịch không thể cho biết 100 phát sinh trong tháng 1 và -20 phát sinh trong tháng 2.

Nếu chỉ lưu OrderDate và Amount = 100, khoản hoàn tháng 2 có thể bị cộng nhầm vào tháng 1 hoặc không được thể hiện đúng tháng hoàn.

Mô hình event giữ được lịch sử tiền phát sinh và cho phép phân tích theo transaction date, order date, loại giao dịch và đơn hàng.

## 5. Mô hình dữ liệu Power BI và vai trò ngày

Mô hình cần hỗ trợ hai trục thời gian khác nhau:

- **Transaction Date:** ngày khoản thu hoặc hoàn thực sự phát sinh.
- **Order Date:** ngày đơn hàng được tạo.

Đây là hai câu hỏi phân tích khác nhau, vì vậy nên dùng hai bảng ngày riêng hoặc một thiết kế role-playing date được kiểm soát.

### 5.1. Star schema đề xuất

~~~text
DimTransactionDate  1 ---- * FactCashEvent * ---- 1 DimOrder
                                                  |
                                                  |
DimOrderDate        1 ----------------------------+

FactCashEvent
  - TransactionID
  - OrderID
  - EventType
  - EventDate
  - SignedAmount
  - CurrencyCode
  - OriginalTransactionID
~~~

Quan hệ logic:

- DimTransactionDate[Date] nối một-nhiều với FactCashEvent[EventDate] và là quan hệ active.
- DimOrder[OrderID] nối một-nhiều với FactCashEvent[OrderID].
- DimOrderDate[Date] nối một-nhiều với DimOrder[OrderDate] và là quan hệ active.
- Dùng filter direction một chiều từ dimension đến fact theo thiết kế thông thường.
- Không bật bidirectional chỉ để làm slicer hoạt động nếu chưa đánh giá ảnh hưởng đến filter propagation.

Khi người dùng lọc DimTransactionDate theo tháng 1, chỉ sự kiện thu tháng 1 được chọn. Khi người dùng lọc DimOrderDate theo tháng 1, tất cả sự kiện thu/hoàn thuộc các đơn được tạo tháng 1 có thể được chọn, bao gồm khoản hoàn tháng 2.

### 5.2. Tạo bảng ngày

Có thể tạo bảng ngày bằng DAX. Ví dụ dưới đây giả định dữ liệu đã có ngày giao dịch và ngày đặt đơn:

~~~dax
DimTransactionDate =
CALENDAR(
    MIN(FactCashEvent[EventDate]),
    MAX(FactCashEvent[EventDate])
)
~~~

~~~dax
DimOrderDate =
CALENDAR(
    MIN(DimOrder[OrderDate]),
    MAX(DimOrder[OrderDate])
)
~~~

Sau khi tạo:

- Thêm Year, Month Number, Month Name và YearMonth.
- Sort Month Name theo Month Number.
- Mark as date table trong Power BI Desktop.
- Đảm bảo khoảng ngày bao phủ đủ kỳ báo cáo.
- Dùng cột YearMonth dạng khóa sắp xếp YYYYMM để tránh sắp xếp tên tháng theo alphabet.

Trong production, nên dùng một calendar table chuẩn có đủ ngày tài chính, ngày nghỉ và fiscal period nếu nghiệp vụ yêu cầu.

## 6. Chuẩn hóa sự kiện thu và hoàn

### 6.1. Quy tắc dấu

Trong FactCashEvent:

- Collection: SignedAmount dương.
- Refund: SignedAmount âm.
- Reversal: dấu phụ thuộc bản chất bút toán đảo và chính sách nguồn; không tự động xem mọi reversal là refund.
- Chargeback: cần phân loại riêng nếu nghiệp vụ muốn theo dõi tranh chấp thanh toán.

Không lưu Refund = +20 trong SignedAmount rồi cộng thẳng với Collection, vì kết quả sẽ thành 120. Nếu nguồn chỉ cung cấp RefundAmount dương, tạo bước chuẩn hóa để đổi thành số âm cho dòng Refund.

### 6.2. Trạng thái giao dịch

Chỉ tính các giao dịch có trạng thái được công nhận, ví dụ Settled hoặc Posted theo định nghĩa của tổ chức. Giao dịch Pending, Failed hoặc Voided không được tự động tính là tiền đã thu/hoàn.

Nếu khoản hoàn được yêu cầu trong tháng 2 nhưng chỉ hoàn tất trong tháng 3, cần phân biệt RefundRequestedDate và RefundPostedDate. Dashboard dòng tiền thường dùng ngày tiền thực sự được ghi nhận theo nguồn được phê duyệt.

### 6.3. Kiểm tra dữ liệu

- TransactionID duy nhất.
- OrderID tồn tại trong DimOrder.
- EventType thuộc danh mục hợp lệ.
- EventDate hợp lệ.
- SignedAmount có dấu đúng loại sự kiện.
- Refund có OriginalTransactionID hoặc tham chiếu giao dịch gốc nếu nguồn hỗ trợ.
- CurrencyCode được xác định.
- Không nạp giao dịch Pending/Failed vào measure tiền đã ghi nhận.
- Không cộng trùng khi cùng giao dịch xuất hiện ở nhiều lần extract.

## 7. Nạp dữ liệu và tạo model

Quy trình Power BI điển hình:

1. Kết nối file/warehouse/API chứa order và cash events.
2. Chọn đúng bảng nguồn.
3. Chuẩn hóa kiểu dữ liệu và timezone.
4. Loại bản ghi kỹ thuật không thuộc phạm vi.
5. Kiểm tra duplicate TransactionID.
6. Chuẩn hóa EventType và dấu SignedAmount.
7. Kiểm tra OrderID tham chiếu được DimOrder.
8. Nạp FactCashEvent và DimOrder.
9. Tạo DimTransactionDate và DimOrderDate.
10. Tạo relationships.
11. Viết measure DAX tập trung.
12. Xây visual và kiểm thử với bộ dữ liệu mẫu.

Nên giữ query staging riêng nếu nguồn cần nhiều bước làm sạch. Không chỉnh sửa số liệu nguồn trực tiếp trên dashboard để ép kết quả khớp kỳ vọng.

## 8. Viết measure DAX

Các measure dưới đây giả định:

- FactCashEvent chứa các giao dịch đã được chuẩn hóa và hợp lệ.
- Collection lưu SignedAmount dương.
- Refund lưu SignedAmount âm.
- Quan hệ DimTransactionDate với EventDate đang active.
- Quan hệ DimOrderDate với DimOrder[OrderDate] đang active.
- DimOrder lọc FactCashEvent qua OrderID.

### 8.1. Dòng tiền thuần

~~~dax
Net Cash Movement =
SUM(FactCashEvent[SignedAmount])
~~~

Measure này giữ dấu của sự kiện. Tháng 1 trả về +100; tháng 2 trả về -20.

### 8.2. Tiền thu

~~~dax
Collected Amount =
CALCULATE(
    SUM(FactCashEvent[SignedAmount]),
    KEEPFILTERS(FactCashEvent[EventType] = "Collection")
)
~~~

### 8.3. Tiền hoàn hiển thị dưới dạng số dương

~~~dax
Refund Amount =
-CALCULATE(
    SUM(FactCashEvent[SignedAmount]),
    KEEPFILTERS(FactCashEvent[EventType] = "Refund")
)
~~~

Tháng 2 trả về 20. Measure này chỉ để hiển thị tổng giá trị hoàn dương; không dùng nó thay cho Net Cash Movement.

### 8.4. Số giao dịch

~~~dax
Transaction Count =
DISTINCTCOUNT(FactCashEvent[TransactionID])
~~~

Nếu có transaction ID null hoặc dữ liệu trùng, cần xử lý chất lượng nguồn trước khi sử dụng KPI này.

### 8.5. Giá trị thuần vòng đời của đơn theo tháng đặt

~~~dax
Lifetime Net Collected by Order Cohort =
CALCULATE(
    [Net Cash Movement],
    REMOVEFILTERS(DimTransactionDate)
)
~~~

Measure này loại bộ lọc ngày giao dịch nhưng giữ bộ lọc đơn hàng, ngày đặt đơn và các dimension liên quan. Khi chọn tháng đặt đơn là tháng 1, measure có thể cộng cả khoản thu tháng 1 và hoàn tháng 2 của các đơn thuộc cohort tháng 1.

Không dùng measure này trên visual cần thể hiện dòng tiền phát sinh theo từng tháng giao dịch, vì nó cố ý bỏ filter DimTransactionDate.

### 8.6. Dòng tiền thuần lũy kế

~~~dax
Cumulative Net Cash =
CALCULATE(
    [Net Cash Movement],
    FILTER(
        ALLSELECTED(DimTransactionDate),
        DimTransactionDate[Date] <= MAX(DimTransactionDate[Date])
    )
)
~~~

Với bộ lọc tháng 1 đến tháng 2, cumulative net cash cuối tháng 1 là 100 và cuối tháng 2 là 80. Kiểm tra cách measure phản ứng với slicer ngày trong báo cáo thực tế; nếu cần lũy kế toàn thời gian bất kể khoảng chọn, dùng biến thể DAX được định nghĩa rõ theo yêu cầu.

## 9. Kiểm tra kết quả theo tháng giao dịch

Với hai sự kiện mẫu, bảng theo Transaction Month phải hiển thị:

| Transaction Month | Collected Amount | Refund Amount | Net Cash Movement | Cumulative Net Cash |
|---|---:|---:|---:|---:|
| Tháng 1 | 100 | 0 | 100 | 100 |
| Tháng 2 | 0 | 20 | -20 | 80 |
| **Tổng** | **100** | **20** | **80** | **80 ở cuối kỳ** |

Lưu ý: tổng của cột Cumulative Net Cash không có ý nghĩa cộng dồn. Giá trị 80 là điểm cuối kỳ, không phải tổng các số 100 và 80.

### 9.1. Diễn giải

- Tháng 1 doanh nghiệp nhận 100.
- Tháng 2 doanh nghiệp trả lại 20.
- Dòng tiền thuần trong riêng tháng 2 là -20.
- Lũy kế đến hết tháng 2 còn 80.

Không nói “tháng 2 doanh thu là -20” nếu measure đang thể hiện dòng tiền hoàn. Cần gọi đúng tên metric.

## 10. Kiểm tra giá trị thuần theo đơn hàng

Một trang khác có thể hiển thị giá trị thuần theo OrderID hoặc theo tháng đặt đơn.

| OrderID | Order Month | Collected | Refund | Lifetime Net Collected |
|---|---|---:|---:|---:|
| A | Tháng 1 | 100 | 20 | 80 |

Trong visual này, measure Lifetime Net Collected by Order Cohort phải tính cả sự kiện tháng 2, dù đơn A được tạo trong tháng 1.

### 10.1. Hai bộ lọc thời gian phải được đặt tên rõ

- Transaction Month: tháng phát sinh thu/hoàn.
- Order Month: tháng tạo đơn hàng.

Không đặt cả hai slicer tên chung là Month. Người xem cần biết bộ lọc đang tác động lên ngày nào.

### 10.2. Ví dụ cách người dùng hiểu sai

Nếu người dùng chọn Transaction Month = tháng 1 rồi xem Net Cash Movement, kết quả là 100. Đây là kết quả đúng cho dòng tiền phát sinh trong tháng 1.

Nếu người dùng muốn xem giá trị thuần vòng đời của đơn tạo tháng 1, cần dùng Order Month = tháng 1 và measure loại bỏ filter ngày giao dịch. Kết quả của đơn A là 80.

Hai con số 100 và 80 đều đúng nhưng trả lời hai câu hỏi khác nhau.

## 11. Thiết kế dashboard Power BI

Nên thiết kế dashboard theo quyết định, tránh nhồi tất cả thông tin vào một trang.

### 11.1. Trang 1 — Cash Movement Overview

Mục đích: theo dõi tiền thu và hoàn phát sinh theo thời gian.

KPI cards:

- Collected Amount.
- Refund Amount.
- Net Cash Movement.
- Cumulative Net Cash.
- Transaction Count.

Visual:

- Column chart theo Transaction Month với Collected và Refund.
- Line chart thể hiện Cumulative Net Cash.
- Table giao dịch để drill xuống TransactionID.
- Slicer Transaction Month, EventType và Currency.

### 11.2. Trang 2 — Order Cohort Net Value

Mục đích: xem số tiền thuần theo tháng đặt đơn hoặc theo đơn.

Visual:

- Net Collected theo Order Month.
- Bảng OrderID, OrderDate, Collected, Refund, Lifetime Net.
- Slicer Order Month, Customer hoặc Order Status.
- Drill-through đến chi tiết sự kiện thu/hoàn.

Measure trên trang này phải có định nghĩa rõ là giá trị vòng đời trong phạm vi dữ liệu đã nạp, không phải chỉ số theo tháng phát sinh.

### 11.3. Trang 3 — Refund Analysis

Mục đích: hiểu nguyên nhân và xu hướng hoàn tiền.

Visual:

- Refund Amount theo tháng giao dịch.
- Refund rate theo cohort đơn hàng nếu có mẫu số đơn phù hợp.
- Refund reason.
- Số đơn có hoàn một phần/toàn phần.
- Thời gian từ ngày đặt đến ngày hoàn.
- Bảng giao dịch hoàn và liên kết giao dịch gốc.

Không tính Refund Rate bằng cách chia tiền hoàn tháng này cho tiền thu tháng này nếu hai nhóm giao dịch thuộc các cohort đơn khác nhau. Phải xác định rõ numerator và denominator cùng phạm vi.

### 11.4. Thiết kế và khả năng đọc

- Dùng dấu âm cho Net Cash Movement âm.
- Hiển thị đơn vị tiền và currency.
- Hiển thị ngày cập nhật nguồn.
- Dùng nhãn rõ ràng cho Transaction Month và Order Month.
- Có tooltip giải thích cách tính.
- Không dùng màu sắc làm tín hiệu duy nhất.
- Không ẩn các khoản hoàn chỉ vì chúng làm KPI giảm.

## 12. Bộ lọc, drill-through và tương tác

### 12.1. Slicer

Tối thiểu:

- Transaction Month.
- Order Month trên trang cohort.
- EventType.
- CurrencyCode nếu có nhiều currency.
- OrderID hoặc Customer segment nếu được phép.

Không đồng bộ slicer Transaction Month sang trang Order Cohort nếu điều đó làm người xem tưởng measure lifetime đang bị giới hạn trong tháng giao dịch. Kiểm tra Sync slicers và Edit interactions.

### 12.2. Drill-through

Từ một tháng hoặc một OrderID, người dùng có thể mở trang chi tiết:

- TransactionID.
- OrderID.
- EventType.
- EventDate.
- SignedAmount.
- OriginalTransactionID.
- TransactionStatus.

Giới hạn chi tiết theo quyền truy cập. Không đưa thông tin thanh toán nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào drill-through.

### 12.3. Tooltip

Tooltip có thể giải thích:

- Collection là dòng tiền dương.
- Refund là dòng tiền âm trong fact.
- Refund Amount được hiển thị dương để dễ đọc.
- Net Cash Movement giữ nguyên dấu.
- Lifetime Net theo đơn loại bỏ filter Transaction Date và giữ cohort Order Date.

## 13. Xử lý hoàn một phần, nhiều lần và hoàn toàn bộ

Tình huống đơn A hoàn 20 là hoàn một phần. Mô hình event hỗ trợ nhiều lần hoàn.

Ví dụ:

| TransactionID | OrderID | EventType | Month | SignedAmount |
|---|---|---|---|---:|
| TX-001 | A | Collection | 1 | 100 |
| TX-002 | A | Refund | 2 | -10 |
| TX-003 | A | Refund | 3 | -10 |

Net Collected của đơn A sau tháng 3 vẫn là 80. Tháng 2 có dòng tiền -10 và tháng 3 có dòng tiền -10.

Nếu hoàn toàn bộ 100 sau khi đã thu 100, net collected bằng 0. Không xóa giao dịch thu ban đầu; giữ cả hai sự kiện để audit.

### 13.1. Hoàn vượt số tiền thu

Nếu tổng Refund lớn hơn tổng Collection cho một đơn, tạo exception để kiểm tra:

- Có thiếu giao dịch thu không?
- Có hoàn trùng không?
- Có refund thuộc đơn khác nhưng liên kết sai không?
- Có chargeback hoặc adjustment cần phân loại riêng không?
- Có currency mismatch không?

Không tự giới hạn refund về 0 trong DAX để che dữ liệu sai.

## 14. Kiểm soát chất lượng và đối soát

### 14.1. Kiểm tra transaction

- TransactionID duy nhất.
- OrderID có tồn tại.
- EventType hợp lệ.
- EventDate không null.
- SignedAmount đúng dấu.
- CurrencyCode được xác định.
- TransactionStatus đủ điều kiện ghi nhận.
- Refund có reference đến giao dịch gốc nếu nguồn hỗ trợ.
- Không có duplicate do refresh hoặc nhiều lần extract.

### 14.2. Đối soát tổng

So sánh:

- Tổng Collection theo nguồn thanh toán.
- Tổng Refund theo nguồn thanh toán.
- Net Cash Movement theo nguồn.
- Tổng measure Power BI theo cùng kỳ, currency, status và timezone.

Công thức kiểm tra:

~~~text
Net Cash Movement
  = Total Collection
    - Total Refund Magnitude
~~~

Với ví dụ:

~~~text
100 - 20 = 80
~~~

Nếu chênh lệch, kiểm tra filter context, transaction status, dấu, ngày, currency, duplicate và phạm vi nguồn.

### 14.3. Kiểm tra mô hình và DAX

- Relationship DimTransactionDate active đến EventDate.
- Relationship DimOrderDate active đến OrderDate.
- DimOrder lọc FactCashEvent theo OrderID.
- Không có many-to-many ngoài thiết kế.
- Không bật bidirectional tùy tiện.
- Measure lifetime chỉ bỏ filter ngày giao dịch theo đúng mục đích.
- Measure refund hiển thị dương nhưng net giữ refund âm.
- Slicer và interaction không làm thay đổi sai câu hỏi nghiệp vụ.

## 15. Refresh, phát hành và vận hành

### 15.1. Quy trình phát hành

1. Kiểm tra dữ liệu nguồn và kỳ.
2. Làm mới Power Query/model.
3. Chạy kiểm tra transaction và relationship.
4. Đối soát Collection, Refund và Net.
5. Kiểm thử tháng giao dịch và tháng đặt đơn.
6. Kiểm thử slicer, drill-through và tooltip.
7. Xác nhận KPI definition với Finance/Business Owner.
8. Publish theo workspace và quyền đã duyệt.
9. Kiểm tra dashboard sau publish.
10. Ghi source_as_of, refresh timestamp và người sign-off.

### 15.2. Theo dõi sau phát hành

- Refresh success/failure.
- Data freshness.
- Transaction count.
- Refund exceptions.
- Net reconciliation variance.
- Thay đổi định nghĩa metric.
- Quyền xem chi tiết giao dịch.
- Hiệu năng visual và thời gian phản hồi.

Nếu refresh thất bại, hiển thị thời điểm dữ liệu gần nhất và trạng thái stale. Không để người dùng tưởng dashboard đã cập nhật nếu dữ liệu còn ở kỳ trước.

## 16. Ví dụ thực hành: xây dashboard cho đơn A

### 16.1. Dữ liệu đầu vào

Tạo hai bảng:

**DimOrder**

| OrderID | OrderDate |
|---|---|
| A | 2026-01-10 |

**FactCashEvent**

| TransactionID | OrderID | EventType | EventDate | SignedAmount | OriginalTransactionID |
|---|---|---|---|---:|---|
| TX-001 | A | Collection | 2026-01-15 | 100 | |
| TX-002 | A | Refund | 2026-02-10 | -20 | TX-001 |

### 16.2. Yêu cầu thực hành

1. Nạp hai bảng vào Power BI.
2. Tạo DimTransactionDate và DimOrderDate.
3. Tạo relationship theo thiết kế.
4. Viết measure Net Cash Movement.
5. Viết measure Collected Amount và Refund Amount.
6. Viết measure Lifetime Net Collected by Order Cohort.
7. Tạo bảng theo Transaction Month.
8. Tạo bảng theo Order Month và OrderID.
9. Tạo card Net Cash Movement và Lifetime Net Collected.
10. Chọn Transaction Month = tháng 1 và giải thích vì sao dòng tiền là 100.
11. Chọn Order Month = tháng 1 và xác nhận giá trị thuần vòng đời đơn A là 80.
12. Đối soát kết quả với bảng nguồn.

### 16.3. Kết quả tự đối chiếu

| Câu hỏi | Kết quả |
|---|---:|
| Tiền thu tháng 1 | 100 |
| Tiền hoàn tháng 2 (hiển thị dương) | 20 |
| Net Cash Movement tháng 1 | 100 |
| Net Cash Movement tháng 2 | -20 |
| Cumulative Net Cash cuối tháng 2 | 80 |
| Lifetime Net Collected của đơn A | 80 |

Khi chọn Transaction Month = tháng 1, Net Cash Movement là 100. Khi chọn Order Month = tháng 1 và xem giá trị vòng đời theo đơn, kết quả là 80. Hai kết quả không mâu thuẫn vì khác vai trò ngày.

## 17. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tháng 1 hiển thị 80 | Đã gán refund vào tháng đặt đơn | Dùng EventDate cho dòng tiền |
| Tháng 2 không có refund | Chỉ lưu trạng thái đơn hiện tại | Lưu event hoàn riêng |
| Net bằng 120 | Refund lưu số dương và cộng thẳng | Chuẩn hóa refund thành số âm |
| Net bằng 100 dù đã hoàn | Refund không liên kết OrderID hoặc bị lọc mất | Kiểm tra relationship và filter context |
| Đơn A hiển thị 100 ở cohort | Measure vẫn bị filter transaction date | Dùng measure lifetime loại filter DimTransactionDate |
| Tổng tiền bị nhân đôi | Relationship many-to-many hoặc duplicate transaction | Kiểm tra grain và TransactionID |
| Refund rate quá cao | Mẫu số và tử số khác cohort | Chuẩn hóa định nghĩa refund rate |
| Giao dịch pending được cộng | Không lọc TransactionStatus | Chỉ tính trạng thái đủ điều kiện |
| Currency cộng trực tiếp | Thiếu quy đổi tiền tệ | Tách currency hoặc dùng FX policy |
| Slicer tháng ảnh hưởng sai trang | Sync slicers/Edit interactions không đúng | Kiểm tra vai trò ngày từng trang |
| Cumulative net sai | Filter context của calendar chưa đúng | Kiểm tra ALLSELECTED và trục thời gian |
| Refund vượt collection | Thiếu thu, hoàn trùng hoặc liên kết sai | Tạo exception, không ép về 0 |
| Revenue bị đồng nhất với cash | Không phân biệt Finance policy | Tách recognized revenue khỏi cash movement |
| Refresh cũ nhưng không cảnh báo | Không hiển thị source timestamp | Thêm freshness indicator |

## 18. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Nạp đơn A | Có đúng một OrderID A |
| **AC-02** | Nạp giao dịch thu | Có TX-001 amount +100 |
| **AC-03** | Nạp giao dịch hoàn | Có TX-002 amount -20 |
| **AC-04** | TransactionID trùng | Phát hiện duplicate |
| **AC-05** | EventType không hợp lệ | Đưa vào exception |
| **AC-06** | Refund thiếu OrderID | Đưa vào exception |
| **AC-07** | Refund thiếu giao dịch gốc | Cảnh báo theo policy nguồn |
| **AC-08** | EventDate tháng 1 | Thuộc Transaction Month 1 |
| **AC-09** | EventDate tháng 2 | Thuộc Transaction Month 2 |
| **AC-10** | Collection measure | Trả về 100 |
| **AC-11** | Refund measure | Hiển thị 20 |
| **AC-12** | Net Cash tháng 1 | Trả về 100 |
| **AC-13** | Net Cash tháng 2 | Trả về -20 |
| **AC-14** | Net Cash lũy kế cuối tháng 2 | Trả về 80 |
| **AC-15** | Lifetime Net của đơn A | Trả về 80 |
| **AC-16** | Lọc Transaction Month 1 | Dòng tiền phát sinh là 100 |
| **AC-17** | Lọc Order Month 1 | Lifetime net của A là 80 |
| **AC-18** | Refund một phần nhiều lần | Tổng refund được cộng đúng |
| **AC-19** | Refund toàn bộ | Net collected bằng 0 nếu tổng thu bằng tổng hoàn |
| **AC-20** | Refund vượt Collection | Tạo exception |
| **AC-21** | Pending transaction | Không tính vào posted cash theo policy |
| **AC-22** | DimTransactionDate relationship | Lọc đúng EventDate |
| **AC-23** | DimOrderDate relationship | Lọc đúng OrderDate và cohort |
| **AC-24** | Lifetime measure | Chỉ bỏ filter transaction date |
| **AC-25** | Currency khác nhau | Không cộng trực tiếp nếu chưa quy đổi |
| **AC-26** | Slicer sync | Không gây hiểu nhầm giữa hai vai trò ngày |
| **AC-27** | Drill-through | Hiển thị đúng transaction và OrderID |
| **AC-28** | Refresh | Có timestamp và trạng thái mới nhất |
| **AC-29** | Reconciliation | Tổng nguồn và Power BI khớp |
| **AC-30** | Business sign-off | Finance/Owner xác nhận định nghĩa KPI |

Mỗi test cần lưu model version, measure version, filter context, kỳ, currency, expected/actual, tester, thời điểm và bằng chứng PASS/FAIL.

## 19. Checklist phát hành và ghi nhớ

### 19.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Business definition** | Phân biệt Collection, Refund, Net Cash và Revenue |
| **Fact grain** | Một dòng mỗi transaction event |
| **Signed amount** | Thu dương, hoàn âm theo policy |
| **Order dimension** | OrderID và OrderDate hợp lệ |
| **Date roles** | Transaction Date và Order Date tách biệt |
| **Relationships** | Đúng cardinality và filter direction |
| **DAX** | Measure monthly và lifetime đúng ngữ nghĩa |
| **Slicers** | Nhãn và interaction rõ |
| **Dashboard** | Trang cash movement và order cohort riêng |
| **Refund handling** | Partial, multiple và full refund được xử lý |
| **Data quality** | Duplicate, status, currency và reference được kiểm tra |
| **Reconciliation** | Collection − Refund = Net |
| **Security** | Chi tiết giao dịch theo đúng quyền |
| **Refresh** | Freshness và lỗi refresh được hiển thị |
| **Sign-off** | Finance/Business Owner xác nhận |

### 19.2. Ghi nhớ

Báo cáo thu và hoàn phải giữ lịch sử từng sự kiện tiền. Thu 100 trong tháng 1 và hoàn 20 trong tháng 2 tạo dòng tiền tháng 1 là +100, tháng 2 là -20 và lũy kế sau tháng 2 là 80. Nếu chỉ lưu số thuần 80 trên đơn hàng, dashboard không còn biết khoản hoàn phát sinh ở tháng nào.

Mô hình Power BI nên phân biệt ngày giao dịch và ngày đặt đơn. Measure theo Transaction Date trả lời dòng tiền phát sinh theo kỳ; measure theo Order Cohort có thể tính toàn bộ lịch sử thu/hoàn của đơn bằng cách loại filter ngày giao dịch nhưng giữ filter đơn và ngày đặt. Không dùng một slicer tháng cho hai câu hỏi mà không giải thích rõ.

**Chỉ phát hành dashboard khi dòng tiền theo tháng, giá trị thuần theo đơn, vai trò ngày, dấu giao dịch và đối soát nguồn đều đúng; không gọi dòng tiền thuần là doanh thu kế toán nếu chưa có định nghĩa Finance xác nhận.**