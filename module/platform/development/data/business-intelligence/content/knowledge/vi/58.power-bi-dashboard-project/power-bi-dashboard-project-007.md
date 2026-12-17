# Kiểm tra ngày đặt, ngày giao và ngày thanh toán bằng cùng một đơn mẫu

## 1. Vì sao phải phân biệt ba loại ngày?

Trong quy trình bán hàng, một đơn hàng có thể trải qua nhiều mốc thời gian:

- **Ngày đặt hàng (Order Date):** ngày khách tạo hoặc xác nhận đơn.
- **Ngày giao hàng (Delivery Date):** ngày đơn được giao thành công cho khách theo định nghĩa vận hành.
- **Ngày thanh toán (Payment Date):** ngày khoản thanh toán được ghi nhận hoặc đơn được thanh toán đủ theo quy tắc tài chính.

Ba mốc ngày trả lời ba câu hỏi khác nhau. Sales thường muốn biết hôm nay có bao nhiêu đơn được đặt; Operations muốn biết hôm nay đã giao bao nhiêu đơn; Finance muốn biết hôm nay ghi nhận được bao nhiêu khoản thanh toán. Nếu cả ba biểu đồ đều dùng chung Order Date, báo cáo giao hàng và thanh toán sẽ bị gán sang ngày đặt, làm sai diễn biến theo thời gian.

Trong dự án dashboard Power BI, cần xác định rõ vai trò của từng ngày trong mô hình dữ liệu, measure và bộ lọc. Một đơn có thể được đặt vào ngày này, giao vào ngày khác và thanh toán vào một ngày khác nữa. Không nên thay thế ba ngày bằng một trường Date duy nhất rồi giả định mọi KPI có cùng ý nghĩa thời gian.

Sau bài học, bạn có thể:

- Phân biệt Order Date, Delivery Date và Payment Date.
- Xây dựng một đơn hàng mẫu có timeline rõ ràng.
- Tạo Date table trong Power BI và thiết lập relationship đúng vai trò.
- Dùng active/inactive relationship và USERELATIONSHIP trong DAX.
- Tạo các Date dimension riêng khi cần lọc độc lập nhiều vai trò ngày.
- Phân biệt phân tích theo ngày sự kiện và cohort theo ngày đặt hàng.
- Tính thời gian từ đặt đến giao, từ đặt đến thanh toán và từ giao đến thanh toán.
- Kiểm tra các trường hợp thiếu ngày, thanh toán từng phần và giao hàng nhiều lần.

## 2. Một đơn mẫu và timeline nghiệp vụ

Dùng cùng một đơn hàng xuyên suốt bài:

| Thuộc tính | Giá trị |
|---|---|
| Order ID | ORD-001 |
| Order Date | 10/12/2026 |
| Delivery Date | 13/12/2026 |
| Payment Date | 15/12/2026 |
| Order Amount | 1.200.000 VND |
| Delivery Status | Delivered |
| Payment Status | Paid |

Giả định:

- Ngày đặt là ngày đơn được xác nhận trong hệ thống bán hàng.
- Ngày giao là ngày giao thành công, không phải ngày xuất kho hoặc ngày bàn giao cho đơn vị vận chuyển.
- Ngày thanh toán là ngày khoản tiền được ghi nhận đủ trong hệ thống tài chính.
- Đơn được thanh toán một lần, không có thanh toán từng phần hoặc hoàn tiền.
- Các phép tính khoảng cách ngày dùng ngày lịch, không loại trừ cuối tuần và ngày lễ.

~~~mermaid
timeline
    title Timeline của đơn ORD-001
    10/12/2026 : Đặt hàng
    13/12/2026 : Giao thành công
    15/12/2026 : Thanh toán đủ
~~~

Từ cùng một đơn:

- Từ đặt đến giao: 3 ngày lịch.
- Từ đặt đến thanh toán: 5 ngày lịch.
- Từ giao đến thanh toán: 2 ngày lịch.

Đây là khoảng cách giữa các giá trị ngày, không phải thời lượng làm việc. Nếu cần tính SLA theo giờ hoặc ngày làm việc, phải dùng timestamp và lịch làm việc riêng.

## 3. Tạo dữ liệu mẫu trong Power Query

Trong Power BI Desktop, chọn **Transform data → New Source → Blank Query**, mở **Advanced Editor** và nhập dữ liệu mẫu:

~~~powerquery
let
    Source =
        #table(
            type table [
                OrderID = text,
                OrderDate = date,
                DeliveryDate = date,
                PaymentDate = date,
                OrderAmount = Int64.Type,
                DeliveryStatus = text,
                PaymentStatus = text
            ],
            {
                {
                    "ORD-001",
                    #date(2026, 12, 10),
                    #date(2026, 12, 13),
                    #date(2026, 12, 15),
                    1200000,
                    "Delivered",
                    "Paid"
                }
            }
        )
in
    Source
~~~

Đặt tên query là `Orders` rồi chọn **Close & Apply**.

Trong dữ liệu thực tế, nên giữ cả timestamp nếu nghiệp vụ cần đo SLA theo giờ. Có thể tạo thêm cột date-only để liên kết với Date table. Nếu nguồn lưu UTC, chuyển về timezone nghiệp vụ trước khi tách ngày; nếu tách ngày trước khi đổi timezone, giao dịch gần nửa đêm có thể rơi vào ngày báo cáo sai.

## 4. Hiểu ý nghĩa từng trường ngày

| Trường | Sự kiện | Câu hỏi điển hình |
|---|---|---|
| OrderDate | Đơn được xác nhận | Có bao nhiêu đơn được đặt trong ngày? |
| DeliveryDate | Đơn giao thành công | Có bao nhiêu đơn được giao trong ngày? |
| PaymentDate | Thanh toán được ghi nhận đủ | Có bao nhiêu đơn được thanh toán trong ngày? |

### 4.1. Order Date

Order Date thường là ngày dùng để phân tích nhu cầu và số đơn phát sinh. Ví dụ đơn ORD-001 thuộc cohort đặt hàng ngày 10/12/2026.

Nếu doanh nghiệp có trạng thái Draft, Pending, Confirmed và Cancelled, cần thống nhất trạng thái nào được tính là một đơn đặt hợp lệ. Không mặc định mọi bản ghi tạo trong hệ thống đều là đơn hàng đã xác nhận.

### 4.2. Delivery Date

Delivery Date trong bài là ngày giao thành công. Một số hệ thống có nhiều mốc khác nhau:

- Ship Date: ngày xuất kho hoặc giao cho đơn vị vận chuyển.
- Delivery Attempt Date: ngày giao thử.
- Delivered Date: ngày khách nhận hàng thành công.

Nếu báo cáo đo năng suất kho vận, Ship Date có thể phù hợp. Nếu đo trải nghiệm nhận hàng, Delivered Date phù hợp hơn. Catalog và metric definition cần ghi rõ trường được chọn.

### 4.3. Payment Date

Payment Date cần phân biệt:

- Payment Initiated Date: thời điểm bắt đầu thanh toán.
- Payment Authorized Date: thời điểm được cấp phép.
- Payment Settled/Posted Date: thời điểm tiền được quyết toán hoặc ghi nhận.
- Fully Paid Date: ngày đơn được thanh toán đủ.

Ví dụ dùng Fully Paid Date. Nếu đơn có nhiều giao dịch thanh toán, một cột PaymentDate đơn giản có thể không đủ; cần bảng Payment Transactions với nhiều dòng cho một order_id và quy tắc xác định ngày thanh toán đủ.

## 5. Tạo Date table trong Power BI

Date table cung cấp một dãy ngày liên tục để dùng trong slicer, trục thời gian và các phép tính lịch. Không nên dùng trực tiếp ba cột ngày rời rạc trong bảng fact làm ba bộ lọc độc lập mà không thiết kế quan hệ.

Tạo calculated table bằng DAX:

~~~dax
Date =
VAR AllEventDates =
    FILTER (
        UNION (
            SELECTCOLUMNS ( Orders, "EventDate", Orders[OrderDate] ),
            SELECTCOLUMNS ( Orders, "EventDate", Orders[DeliveryDate] ),
            SELECTCOLUMNS ( Orders, "EventDate", Orders[PaymentDate] )
        ),
        NOT ISBLANK ( [EventDate] )
    )
VAR MinDate =
    MINX ( AllEventDates, [EventDate] )
VAR MaxDate =
    MAXX ( AllEventDates, [EventDate] )
RETURN
    CALENDAR (
        DATE ( YEAR ( MinDate ), 1, 1 ),
        DATE ( YEAR ( MaxDate ), 12, 31 )
    )
~~~

Với dự án thực tế, nên mở rộng Date table đến hết năm tài chính hoặc khoảng dự báo, không chỉ giới hạn ở các ngày đang có giao dịch. Nếu bảng Orders rỗng, cần quy tắc xử lý MinDate/MaxDate thay vì để bảng ngày lỗi.

Sau khi tạo:

1. Chọn bảng `Date`.
2. Chọn **Table tools → Mark as date table**.
3. Chọn cột `Date[Date]`.
4. Tạo các cột Year, Month Number, Month Name và Year-Month nếu báo cáo cần.
5. Sắp xếp Month Name theo Month Number để thứ tự tháng đúng.

Date table phải có một dòng cho mỗi ngày, không trùng và không thiếu ngày trong khoảng cần báo cáo.

## 6. Thiết lập relationship cho ba vai trò ngày

Trong **Model view**, tạo các relationship từ Date[Date] đến ba trường ngày trong Orders:

| From | To | Cardinality | Trạng thái |
|---|---|---|---|
| Date[Date] | Orders[OrderDate] | One-to-many | Active |
| Date[Date] | Orders[DeliveryDate] | One-to-many | Inactive |
| Date[Date] | Orders[PaymentDate] | One-to-many | Inactive |

Date là phía one; Orders là phía many. Relationship nên dùng filter direction một chiều từ Date sang Orders trong mô hình star schema thông thường.

Power BI chỉ cho phép một relationship active giữa cùng hai bảng tại một thời điểm trong mô hình này. Relationship OrderDate được đặt active mặc định; hai relationship còn lại đặt inactive và được kích hoạt trong measure bằng USERELATIONSHIP.

### 6.1. Vì sao không bật cả ba relationship?

Nếu nhiều đường lọc ngày cùng active, mô hình có thể trở nên mơ hồ hoặc tạo đường lọc không mong muốn. Một Date table duy nhất với một relationship active và các relationship inactive giúp chọn vai trò ngày theo từng measure.

Nếu người dùng cần ba slicer độc lập cùng lúc — một slicer Order Date, một slicer Delivery Date và một slicer Payment Date — nên tạo ba Date dimension riêng. Cách này được trình bày ở mục 11.

## 7. Viết measure theo Order Date

Vì relationship Date[Date] → Orders[OrderDate] đang active, measure đếm đơn theo ngày đặt có thể viết trực tiếp:

~~~dax
Order Count by Order Date =
COALESCE (
    DISTINCTCOUNT ( Orders[OrderID] ),
    0
)
~~~

Với một đơn mẫu, khi chọn ngày 10/12/2026 trong Date slicer:

- Order Count by Order Date = 1.
- Ngày 13/12 hoặc 15/12 không được tính là ngày đặt của ORD-001.

Nếu bảng có nhiều dòng cho một order do order items, DISTINCTCOUNT giúp đếm đơn duy nhất. Tuy nhiên, cần xác nhận grain và relationship; không dùng DISTINCTCOUNT để che giấu lỗi nhân dòng ở mô hình.

Trong fixture này ORD-001 là đơn hợp lệ. Với dữ liệu thật, thêm điều kiện trạng thái theo metric contract, chẳng hạn chỉ tính Confirmed/Delivered/Paid và loại Draft/Cancelled nếu đó là quy tắc đã được nghiệp vụ phê duyệt.

## 8. Viết measure theo Delivery Date

Kích hoạt relationship đến DeliveryDate trong phạm vi measure:

~~~dax
Delivered Order Count by Delivery Date =
COALESCE (
    CALCULATE (
        DISTINCTCOUNT ( Orders[OrderID] ),
        USERELATIONSHIP ( 'Date'[Date], Orders[DeliveryDate] ),
        Orders[DeliveryStatus] = "Delivered"
    ),
    0
)
~~~

Khi chọn ngày 13/12/2026:

- Delivered Order Count by Delivery Date = 1.
- Khi chọn ngày 10/12 hoặc 15/12, measure này bằng 0 trong fixture.

Measure đang trả lời: “Có bao nhiêu đơn được giao thành công vào ngày được chọn?” Nó không trả lời: “Trong số đơn được đặt vào ngày được chọn, có bao nhiêu đơn cuối cùng được giao?” Hai câu hỏi cần hai measure và cách lọc khác nhau.

## 9. Viết measure theo Payment Date

Tương tự, dùng USERELATIONSHIP cho PaymentDate:

~~~dax
Paid Order Count by Payment Date =
COALESCE (
    CALCULATE (
        DISTINCTCOUNT ( Orders[OrderID] ),
        USERELATIONSHIP ( 'Date'[Date], Orders[PaymentDate] ),
        Orders[PaymentStatus] = "Paid"
    ),
    0
)
~~~

Có thể tính giá trị thanh toán theo ngày:

~~~dax
Paid Amount by Payment Date =
COALESCE (
    CALCULATE (
        SUM ( Orders[OrderAmount] ),
        USERELATIONSHIP ( 'Date'[Date], Orders[PaymentDate] ),
        Orders[PaymentStatus] = "Paid"
    ),
    0
)
~~~

Với ORD-001:

- Ngày 15/12/2026: Paid Order Count by Payment Date = 1.
- Paid Amount by Payment Date = 1.200.000 VND.
- Ngày 10/12 hoặc 13/12: hai measure theo Payment Date bằng 0.

Nếu có thanh toán từng phần, không dùng OrderAmount như số tiền thực nhận trong ngày. Khi đó cần measure SUM(PaymentTransactions[PaymentAmount]) theo PaymentTransactionDate; số đơn fully paid cần được xác định riêng theo tổng tiền đã thanh toán đạt số phải trả.

## 10. Đọc kết quả khi đổi Date slicer

Với một Date table và ba measure theo ba vai trò, cùng một slicer Date có thể lọc mỗi measure qua relationship tương ứng:

| Ngày được chọn | Order Count by Order Date | Delivered Orders by Delivery Date | Paid Orders by Payment Date |
|---|---:|---:|---:|
| 10/12/2026 | 1 | 0 | 0 |
| 13/12/2026 | 0 | 1 | 0 |
| 15/12/2026 | 0 | 0 | 1 |

Kết quả này cho thấy cùng một đơn hàng xuất hiện ở ba ngày khác nhau tùy câu hỏi. Đây không phải ba đơn hàng khác nhau; nếu cộng ba cột, tổng số sự kiện là 3 nhưng số đơn duy nhất vẫn là 1.

Đơn mẫu dùng để kiểm tra ngữ nghĩa và relationship, không đủ để kết luận xu hướng, mùa vụ hoặc hiệu quả tổng thể. Khi triển khai, mở rộng sang tập dữ liệu có nhiều đơn và kiểm tra các trường hợp trạng thái/ngoại lệ.

### 10.1. Thiết kế visual

Có thể dùng:

- Line chart với Date trên trục X và ba measure theo vai trò ngày.
- Card hiển thị Order Count, Delivered Orders và Paid Orders cho ngày được chọn.
- Table hiển thị OrderID cùng OrderDate, DeliveryDate và PaymentDate để tra cứu.
- Tooltip giải thích rõ mỗi measure dùng ngày nào.

Đặt tên visual rõ ràng, ví dụ “Đơn đặt theo ngày đặt”, “Đơn giao theo ngày giao” và “Đơn thanh toán theo ngày thanh toán”. Tránh nhãn chung “Orders by Date” khi chart có nhiều vai trò ngày.

## 11. Khi cần ba bộ lọc ngày độc lập

Một Date slicer duy nhất chỉ đại diện một lựa chọn ngày dùng chung cho các measure trong visual. Nếu nghiệp vụ cần lọc độc lập, ví dụ:

- Chọn các đơn đặt từ 01–15/12.
- Trong nhóm đơn đó, chỉ xem đơn giao từ 05–20/12.
- Đồng thời chỉ xem đơn được thanh toán trong tháng 12.

thì nên dùng ba Date dimension riêng:

- DimOrderDate.
- DimDeliveryDate.
- DimPaymentDate.

Tạo mỗi dimension từ cùng một Date table chuẩn, sau đó thiết lập relationship active riêng:

| Date dimension | Relationship active |
|---|---|
| DimOrderDate[Date] | Orders[OrderDate] |
| DimDeliveryDate[Date] | Orders[DeliveryDate] |
| DimPaymentDate[Date] | Orders[PaymentDate] |

Ví dụ tạo calculated tables:

~~~dax
DimOrderDate = 'Date'

DimDeliveryDate = 'Date'

DimPaymentDate = 'Date'
~~~

Trong Model view, nối từng dimension đến cột ngày tương ứng và đặt cả ba relationship active. Dùng từng dimension cho slicer riêng. Khi đó measure đơn giản có thể dùng filter context từ đúng role-playing dimension.

Không đặt cả ba slicer trên cùng một Date table rồi kỳ vọng chúng độc lập; cùng một dimension sẽ chia sẻ filter context. Role-playing dimensions giải quyết nhu cầu lọc độc lập và làm tên slicer rõ ràng hơn.

## 12. Phân biệt event-date analysis và cohort analysis

Đây là khác biệt quan trọng khi đọc dashboard:

- **Event-date analysis:** đếm sự kiện xảy ra trong khoảng ngày. Ví dụ đơn được giao vào ngày 13/12.
- **Order cohort analysis:** chọn các đơn được đặt trong khoảng ngày rồi theo dõi kết quả giao/thanh toán của chính nhóm đơn đó.

Với ORD-001:

| Cách phân tích | Ngày được dùng | Kết quả |
|---|---|---|
| Order event | 10/12 | 1 đơn đặt |
| Delivery event | 13/12 | 1 đơn giao |
| Payment event | 15/12 | 1 đơn thanh toán |
| Cohort theo Order Date | 10/12 | Đơn ORD-001 được giao sau 3 ngày và thanh toán sau 5 ngày |

Nếu muốn tính tỷ lệ đơn đặt ngày 10/12 đã giao, filter cohort phải giữ OrderDate = 10/12 rồi kiểm tra DeliveryStatus/DeliveryDate. Không chuyển filter sang DeliveryDate = 10/12, vì như vậy câu hỏi đã đổi thành số đơn giao trong ngày đặt.

### 12.1. Measure giao hàng theo cohort đặt hàng

Với relationship OrderDate active, có thể viết:

~~~dax
Delivered Orders by Order Cohort =
COALESCE (
    CALCULATE (
        DISTINCTCOUNT ( Orders[OrderID] ),
        Orders[DeliveryStatus] = "Delivered"
    ),
    0
)
~~~

Measure này giữ filter OrderDate từ Date table và đếm đơn trong cohort đã chọn có trạng thái giao thành công. Nó không dùng USERELATIONSHIP với DeliveryDate.

### 12.2. Measure thanh toán theo cohort đặt hàng

~~~dax
Paid Orders by Order Cohort =
COALESCE (
    CALCULATE (
        DISTINCTCOUNT ( Orders[OrderID] ),
        Orders[PaymentStatus] = "Paid"
    ),
    0
)
~~~

Nếu muốn xem thời gian thanh toán của cohort, dùng measure lead time ở mục 13. Cần ghi rõ ngày chốt dữ liệu vì cohort mới có thể chưa đủ thời gian để giao hoặc thanh toán.

## 13. Tính thời gian từ đặt đến giao và thanh toán

Với dữ liệu date-only, có thể tạo measure:

~~~dax
Average Delivery Lead Days =
AVERAGEX (
    FILTER (
        Orders,
        NOT ISBLANK ( Orders[DeliveryDate] )
            && Orders[DeliveryStatus] = "Delivered"
    ),
    DATEDIFF ( Orders[OrderDate], Orders[DeliveryDate], DAY )
)
~~~

~~~dax
Average Payment Cycle Days =
AVERAGEX (
    FILTER (
        Orders,
        NOT ISBLANK ( Orders[PaymentDate] )
            && Orders[PaymentStatus] = "Paid"
    ),
    DATEDIFF ( Orders[OrderDate], Orders[PaymentDate], DAY )
)
~~~

~~~dax
Average Days from Delivery to Payment =
AVERAGEX (
    FILTER (
        Orders,
        NOT ISBLANK ( Orders[DeliveryDate] )
            && NOT ISBLANK ( Orders[PaymentDate] )
            && Orders[PaymentStatus] = "Paid"
    ),
    DATEDIFF ( Orders[DeliveryDate], Orders[PaymentDate], DAY )
)
~~~

Với một đơn mẫu:

| Measure | Kết quả |
|---|---:|
| Average Delivery Lead Days | 3 |
| Average Payment Cycle Days | 5 |
| Average Days from Delivery to Payment | 2 |

Tên measure có chữ Average vì trong báo cáo nhiều đơn, AVERAGEX tính trung bình theo các đơn hợp lệ trong filter context. Với một đơn, giá trị trung bình chính là số ngày của đơn đó.

Vì relationship active mặc định là OrderDate, các measure trên được nhóm theo cohort ngày đặt. Nếu muốn nhóm thời gian giao theo ngày giao hoặc chu kỳ thanh toán theo ngày thanh toán, có thể tạo measure bao ngoài:

~~~dax
Average Delivery Lead Days by Delivery Date =
CALCULATE (
    [Average Delivery Lead Days],
    USERELATIONSHIP ( 'Date'[Date], Orders[DeliveryDate] )
)

Average Payment Cycle Days by Payment Date =
CALCULATE (
    [Average Payment Cycle Days],
    USERELATIONSHIP ( 'Date'[Date], Orders[PaymentDate] )
)
~~~

Đặt tên measure theo vai trò ngày để người xem phân biệt rõ cohort với event date.

DATEDIFF với DAY đếm ranh giới ngày lịch. Nếu cần giờ thực tế, dùng datetime và DATEDIFF ở HOUR/MINUTE hoặc tính duration theo timestamp. Nếu cần ngày làm việc, dùng calendar có cờ IsWorkingDay và quy tắc ngày nghỉ.

## 14. Các trường hợp dữ liệu cần xử lý

### 14.1. Chưa giao hoặc chưa thanh toán

Nếu DeliveryDate hoặc PaymentDate còn trống, không thay bằng OrderDate. Giá trị trống có nghĩa sự kiện chưa xảy ra hoặc chưa được ghi nhận. Phân biệt hai trường hợp này bằng status và data quality process.

### 14.2. Đơn bị hủy

Đơn CANCELLED có thể có OrderDate nhưng không có DeliveryDate hoặc PaymentDate. Xác định rõ có tính đơn hủy vào Order Count hay không. Nếu dashboard đo đơn đã xác nhận, loại đơn hủy theo metric contract.

### 14.3. Thanh toán từng phần

Một order có thể có nhiều payment transaction. Cần bảng fact PaymentTransactions với grain một dòng mỗi giao dịch, không nhồi nhiều ngày thanh toán vào một cột của Orders. Có thể định nghĩa:

- First Payment Date.
- Last Payment Date.
- Fully Paid Date.
- Total Paid Amount.

Mỗi KPI phải ghi rõ mốc nào được sử dụng.

### 14.4. Giao nhiều lần

Một đơn có thể giao thành nhiều shipment. Nếu cần đo số lần giao, thời gian giao từng kiện hoặc tỷ lệ giao đủ, dùng bảng Shipments/DeliveryEvents. Một DeliveryDate duy nhất trên Orders chỉ phù hợp nếu định nghĩa là ngày hoàn tất giao toàn bộ đơn.

### 14.5. Timestamp và timezone

Nếu nguồn ghi UTC, chuyển sang timezone nghiệp vụ trước khi tạo date-only. Ví dụ timestamp 16/12 lúc 17:30 UTC có thể thuộc ngày 17/12 tại Việt Nam. Thống nhất timezone giữa Order, Delivery, Payment và Date table.

## 15. Kiểm tra mô hình và kết quả

Với đơn mẫu ORD-001, chạy các kiểm tra:

| Kiểm tra | Expected |
|---|---|
| OrderID duy nhất | 1 |
| OrderDate | 10/12/2026 |
| DeliveryDate | 13/12/2026 |
| PaymentDate | 15/12/2026 |
| Order Count theo 10/12 | 1 |
| Delivered Count theo 13/12 | 1 |
| Paid Count theo 15/12 | 1 |
| Delivery lead time | 3 ngày |
| Payment cycle | 5 ngày |
| Delivery-to-payment | 2 ngày |

### 15.1. Kiểm tra relationship

- Date table có ngày liên tục và không trùng.
- Relationship active nối đúng OrderDate.
- Relationship DeliveryDate và PaymentDate được đặt inactive trong mô hình một Date table.
- USERELATIONSHIP tham chiếu đúng cặp cột.
- Filter direction không tạo đường lọc mơ hồ.
- Date slicer và visual dùng đúng Date dimension.

### 15.2. Kiểm tra kết quả khi chọn ngày

Chọn lần lượt 10/12, 13/12 và 15/12. So ba measure event-date với bảng expected ở mục 10. Nếu cả ba KPI đều xuất hiện vào ngày 10/12, kiểm tra xem measure có vô tình dùng active OrderDate thay vì relationship ngày tương ứng hay không.

### 15.3. Kiểm tra cohort

Chọn OrderDate = 10/12/2026. Xác nhận ORD-001 vẫn nằm trong cohort khi xem trạng thái giao và thanh toán. Không đổi sang DeliveryDate hoặc PaymentDate nếu mục tiêu là theo dõi kết quả của nhóm đơn đã đặt ngày 10/12.

## 16. Thiết kế dashboard

Một trang phân tích có thể chia thành ba vùng:

1. **Order activity:** số đơn theo Order Date, giá trị đơn và xu hướng đặt hàng.
2. **Delivery performance:** số đơn giao theo Delivery Date, lead time và tỷ lệ giao thành công.
3. **Payment performance:** số đơn thanh toán theo Payment Date, số tiền thu và payment cycle.

Nếu người dùng cần lọc độc lập ba vai trò ngày, đặt ba slicer với nhãn rõ:

- Order date range.
- Delivery date range.
- Payment date range.

Nếu dùng một slicer chung để so sánh ba event-date measures, ghi chú rằng mỗi measure dùng relationship khác nhau. Tránh đặt nhãn “Date” chung mà không nói rõ ngữ nghĩa.

### 16.1. Tooltip và tiêu đề động

Tooltip nên nêu:

- Tên vai trò ngày.
- Khoảng ngày đang chọn.
- Định nghĩa trạng thái đơn được tính.
- Data as of và timezone.

Ví dụ tiêu đề: “Đơn giao thành công theo Delivery Date — 01–31/12/2026”.

### 16.2. Không cộng các event thành số đơn

ORD-001 tạo ra ba sự kiện ở ba ngày. Nếu cộng Order Count, Delivered Count và Paid Count, tổng là ba sự kiện, không phải ba đơn duy nhất. Dùng KPI riêng hoặc measure distinct order trên một vai trò ngày đã xác định.

## 17. Bài tập thực hành

Dùng đơn ORD-001 với dữ liệu:

| Trường | Giá trị |
|---|---|
| OrderDate | 10/12/2026 |
| DeliveryDate | 13/12/2026 |
| PaymentDate | 15/12/2026 |
| OrderAmount | 1.200.000 VND |
| DeliveryStatus | Delivered |
| PaymentStatus | Paid |

Yêu cầu:

1. Viết định nghĩa nghiệp vụ của ba ngày.
2. Xác định Date relationship nào active và relationship nào inactive trong mô hình một Date table.
3. Viết measure Order Count theo OrderDate.
4. Viết measure Delivered Order Count dùng USERELATIONSHIP.
5. Viết measure Paid Order Count dùng USERELATIONSHIP.
6. Tính ba khoảng thời gian giữa các sự kiện.
7. Dự đoán kết quả của ba measure khi chọn lần lượt 10/12, 13/12 và 15/12.
8. Giải thích cách tạo ba slicer ngày độc lập.
9. Giải thích sự khác nhau giữa số đơn giao trong ngày và số đơn của cohort đặt trong ngày đã được giao.
10. Nêu cách xử lý nếu đơn thanh toán thành hai lần hoặc giao thành hai shipment.

### Đáp án tự đối chiếu

| Ngày chọn | Order Count | Delivered Count | Paid Count |
|---|---:|---:|---:|
| 10/12/2026 | 1 | 0 | 0 |
| 13/12/2026 | 0 | 1 | 0 |
| 15/12/2026 | 0 | 0 | 1 |

Khoảng cách ngày: đặt đến giao 3 ngày; đặt đến thanh toán 5 ngày; giao đến thanh toán 2 ngày. Trong mô hình một Date table, OrderDate active; DeliveryDate và PaymentDate inactive, được kích hoạt theo từng measure. Nếu cần lọc độc lập ba ngày cùng lúc, dùng ba role-playing Date dimension và ba relationship active. Với thanh toán nhiều lần hoặc giao nhiều lần, tạo bảng transaction/event riêng ở đúng grain.

## 18. Checklist và ghi nhớ

- [ ] Định nghĩa rõ Order Date, Delivery Date và Payment Date.
- [ ] Phân biệt ngày giao thành công với ngày xuất kho/ship.
- [ ] Phân biệt ngày thanh toán đủ với ngày bắt đầu hoặc được cấp phép thanh toán.
- [ ] Chuẩn hóa timezone và date-only trước khi tạo relationship.
- [ ] Date table liên tục, không trùng và được Mark as date table.
- [ ] Relationship active mặc định nối OrderDate.
- [ ] DeliveryDate và PaymentDate dùng USERELATIONSHIP khi cần.
- [ ] Dùng role-playing Date dimensions nếu cần ba slicer độc lập.
- [ ] Phân biệt event-date analysis với order cohort analysis.
- [ ] Tính lead time theo đúng đơn vị lịch hoặc giờ làm việc.
- [ ] Xử lý BLANK, đơn hủy, thanh toán từng phần và giao nhiều lần.
- [ ] Visual và slicer có nhãn thể hiện đúng vai trò ngày.
- [ ] Không cộng ba event counts như thể là số đơn duy nhất.
- [ ] Đối soát kết quả bằng cùng một đơn mẫu trước khi mở rộng sang dữ liệu thật.

Một đơn hàng có thể được đặt, giao và thanh toán ở ba ngày khác nhau. Mô hình Power BI phải giữ riêng ba vai trò ngày để mỗi KPI trả lời đúng câu hỏi nghiệp vụ. Với một Date table, dùng một relationship active và các relationship inactive kết hợp USERELATIONSHIP; khi cần lọc độc lập nhiều vai trò ngày, dùng role-playing Date dimensions. Luôn phân biệt event-date với cohort theo ngày đặt, xác định rõ trạng thái được tính và kiểm tra timeline bằng một đơn mẫu trước khi triển khai cho toàn bộ dữ liệu.
