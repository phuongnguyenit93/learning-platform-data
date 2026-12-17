# Chọn quan hệ hoạt động, không hoạt động hoặc bảng ngày riêng theo vai trò

Một bảng giao dịch thường có nhiều cột ngày mang ý nghĩa khác nhau. Với bán hàng, một đơn có thể có **OrderDate** (ngày đặt hàng), **ShipDate** (ngày giao cho đơn vị vận chuyển) và **DeliveryDate** (ngày khách nhận hàng). Khi đưa dữ liệu vào Power BI, người thiết kế phải quyết định cách các cột ngày này nhận bộ lọc từ bảng lịch.

Nếu chọn sai quan hệ, biểu đồ có thể hiển thị doanh thu theo ngày đặt hàng trong khi người xem tưởng đó là doanh thu theo ngày giao hàng. Nếu cố kích hoạt nhiều đường lọc giữa cùng hai bảng, mô hình có thể phát sinh đường lọc mơ hồ. Power BI hỗ trợ hai cách phổ biến: giữ một quan hệ hoạt động và dùng quan hệ không hoạt động trong measure bằng DAX, hoặc tạo các bảng ngày riêng theo từng vai trò để các bộ lọc ngày hoạt động độc lập.

Bài học thuộc chương **Mô hình dữ liệu Power BI** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung giúp người làm BI chọn đúng thiết kế theo nhu cầu phân tích, hiểu tác động lên slicer và measure, rồi kiểm tra kết quả bằng dữ liệu đối soát.

Sau bài học, người học có thể:

1. Phân biệt quan hệ hoạt động và không hoạt động trong Power BI.
2. Hiểu vì sao một cặp bảng thường chỉ có một quan hệ hoạt động trực tiếp giữa cùng hai cột vai trò.
3. Dùng USERELATIONSHIP để tính measure theo ngày giao hàng hoặc ngày nhận hàng.
4. Tạo các bảng ngày riêng như DimOrderDate, DimShipDate và DimDeliveryDate.
5. Chọn giữa một bảng ngày với quan hệ không hoạt động và mô hình nhiều bảng ngày theo vai trò.
6. Thiết lập cardinality, filter direction và kiểu dữ liệu ngày đúng.
7. Kiểm tra measure bằng tổng số giao dịch, tổng tiền và các mốc ngày mẫu.

## 1. Bối cảnh: một fact có nhiều vai trò ngày

Giả sử bảng FactSales có một dòng cho mỗi đơn hàng. Một đơn có thể được tạo, gửi đi và giao tới khách ở các ngày khác nhau.

### 1.1. Dữ liệu mẫu

Các giao dịch dưới đây là dữ liệu giả định để thực hành, dùng VND và thuộc kỳ tháng 11/2026. Mỗi OrderID là duy nhất và mỗi dòng là một đơn hàng.

| OrderID | OrderDate | ShipDate | DeliveryDate | AmountVND | Status |
|---|---|---|---|---:|---|
| S001 | 01/11/2026 | 02/11/2026 | 04/11/2026 | 100.000 | Delivered |
| S002 | 01/11/2026 | 03/11/2026 | 05/11/2026 | 200.000 | Delivered |
| S003 | 02/11/2026 | *(trống)* | *(trống)* | 150.000 | Pending |
| S004 | 03/11/2026 | 04/11/2026 | 07/11/2026 | 300.000 | Delivered |
| S005 | 05/11/2026 | 06/11/2026 | *(trống)* | 250.000 | Shipped |

Mỗi cột ngày trả lời một câu hỏi khác nhau:

- **OrderDate:** doanh số được ghi nhận theo ngày khách đặt đơn.
- **ShipDate:** giá trị đơn hàng được gửi đi theo ngày nào.
- **DeliveryDate:** đơn hàng được giao tới khách theo ngày nào.

Không thay thế các cột này bằng một trường Date duy nhất trong fact. Chúng biểu diễn các sự kiện khác nhau và có thể rỗng khi đơn chưa đi đến bước tương ứng.

### 1.2. Mốc kiểm soát dữ liệu

| Chỉ tiêu | Kết quả |
|---|---:|
| Số đơn hàng | **5** |
| Tổng AmountVND | **1.000.000 VND** |
| Số đơn có ShipDate | **4** |
| Tổng AmountVND có ShipDate | **850.000 VND** |
| Số đơn có DeliveryDate | **3** |
| Tổng AmountVND có DeliveryDate | **600.000 VND** |
| Đơn chưa gửi | **1 đơn, 150.000 VND** |
| Đơn chưa giao | **2 đơn, 400.000 VND** |

Tổng tiền theo OrderDate là 1.000.000 VND. Tổng theo ShipDate chỉ là 850.000 VND vì S003 chưa có ngày gửi. Tổng theo DeliveryDate là 600.000 VND vì S003 và S005 chưa có ngày giao.

Các tổng này không mâu thuẫn. Mỗi measure đang trả lời câu hỏi theo một sự kiện ngày khác nhau.

## 2. Hiểu quan hệ hoạt động và không hoạt động

Trong Model view, quan hệ giữa bảng thường được hiển thị bằng đường nối:

- **Đường liền (active relationship):** bộ lọc được truyền tự động theo hướng lọc đã cấu hình.
- **Đường nét đứt (inactive relationship):** quan hệ tồn tại trong mô hình nhưng không truyền bộ lọc mặc định.

### 2.1. Một bảng ngày và nhiều quan hệ tới fact

Có thể tạo một bảng DimDate rồi nối tới ba cột ngày trong FactSales:

~~~mermaid
flowchart LR
    D[DimDate.Date]
    O[FactSales.OrderDate]
    S[FactSales.ShipDate]
    L[FactSales.DeliveryDate]
    D -->|Active| O
    D -.->|Inactive| S
    D -.->|Inactive| L
~~~

Sơ đồ khái niệm: ba đường nối cùng xuất phát từ DimDate tới FactSales, nhưng chỉ quan hệ tới OrderDate hoạt động. Hai quan hệ còn lại là không hoạt động.

Power BI cho phép nhiều quan hệ giữa cùng hai bảng nhưng chỉ một quan hệ trong số đó được đặt Active tại một thời điểm. Điều này giúp tránh việc một bộ lọc ngày truyền đồng thời qua nhiều đường cạnh tranh tới cùng fact.

Không có nghĩa toàn bộ mô hình chỉ được phép có một quan hệ hoạt động. Các cặp bảng khác nhau vẫn có thể có nhiều quan hệ hoạt động nếu không tạo đường lọc mơ hồ.

### 2.2. Quan hệ hoạt động

Quan hệ hoạt động phù hợp với vai trò ngày được dùng thường xuyên nhất. Với mô hình bán hàng, OrderDate thường là ngày mặc định để xem doanh số đặt hàng.

Khi DimDate[Date] nối active với FactSales[OrderDate]:

- Slicer từ DimDate lọc FactSales theo OrderDate.
- Biểu đồ dùng Year, Month hoặc Date từ DimDate tự động nhóm measure theo ngày đặt đơn.
- Measure tổng doanh thu thông thường không cần chỉ rõ quan hệ.

Ví dụ measure:

~~~dax
Total Sales :=
SUM ( FactSales[AmountVND] )
~~~

Nếu dùng DimDate trên trục biểu đồ, Total Sales được tính theo OrderDate do đó là quan hệ đang hoạt động.

### 2.3. Quan hệ không hoạt động

Quan hệ không hoạt động được lưu trong mô hình nhưng không truyền bộ lọc tự động. Nó hữu ích khi một cột ngày phụ chỉ được dùng trong một số measure cụ thể.

Ví dụ, quan hệ DimDate[Date] → FactSales[ShipDate] được tạo nhưng để Inactive. Khi cần tính doanh thu theo ngày gửi, measure phải chủ động kích hoạt quan hệ đó trong ngữ cảnh tính toán bằng USERELATIONSHIP.

Một slicer DimDate thông thường không tự chuyển sang ShipDate chỉ vì quan hệ không hoạt động đã tồn tại. Nếu không có measure dùng USERELATIONSHIP, bộ lọc vẫn đi theo quan hệ active OrderDate.

### 2.4. Khi nào Power BI yêu cầu chọn quan hệ khác?

Nếu tạo hai quan hệ active từ cùng DimDate tới hai cột ngày của cùng FactSales, Power BI sẽ không cho cả hai cùng hoạt động như hai đường lọc song song giữa cùng cặp bảng. Hãy chọn một quan hệ mặc định; các vai trò còn lại dùng quan hệ inactive hoặc bảng ngày riêng.

Ngoài trường hợp nhiều quan hệ giữa cùng hai bảng, mô hình còn có thể gặp ambiguous paths khi có nhiều đường lọc active đi qua các bảng khác nhau. Khi đó cần xem lại filter direction, cấu trúc star schema và các quan hệ song song, thay vì bật Both cho mọi quan hệ.

## 3. Thiết lập một bảng ngày với quan hệ không hoạt động

Đây là lựa chọn gọn khi báo cáo chủ yếu phân tích theo một vai trò ngày tại một thời điểm, còn các vai trò phụ được gọi bằng measure riêng.

### 3.1. Tạo bảng DimDate

Có thể tạo bảng ngày bằng DAX trong Power BI Desktop:

~~~dax
DimDate =
ADDCOLUMNS (
    CALENDAR (
        DATE ( 2026, 1, 1 ),
        DATE ( 2026, 12, 31 )
    ),
    "Year", YEAR ( [Date] ),
    "MonthNumber", MONTH ( [Date] ),
    "MonthName", FORMAT ( [Date], "MMM" ),
    "YearMonth", FORMAT ( [Date], "YYYY-MM" ),
    "YearMonthSort", YEAR ( [Date] ) * 100 + MONTH ( [Date] )
)
~~~

Ví dụ cố định năm 2026 để dễ thực hành. Trong mô hình thực tế, phạm vi lịch nên bao phủ toàn bộ lịch sử và kỳ dự báo cần phân tích; có thể dùng CALENDAR với min/max ngày từ dữ liệu hoặc quy tắc kỳ do nghiệp vụ thống nhất.

Sau khi tạo:

1. Chọn bảng DimDate.
2. Dùng **Table tools → Mark as date table**.
3. Chọn cột Date.
4. Kiểm tra Date không trùng, không rỗng và liên tục.
5. Chọn MonthName rồi **Sort by column → MonthNumber**.
6. Chọn YearMonth rồi **Sort by column → YearMonthSort**.

Bảng ngày phải có một dòng duy nhất cho mỗi ngày. Không dùng cột ngày trong fact làm bảng ngày nếu nó có ngày trùng hoặc bỏ ngày không phát sinh giao dịch.

### 3.2. Tạo các quan hệ

Trong Model view, kéo các cột để tạo:

| Bảng phía 1 | Bảng phía nhiều | Cardinality | Active |
|---|---|---|---|
| DimDate[Date] | FactSales[OrderDate] | One-to-many (1:*) | Yes |
| DimDate[Date] | FactSales[ShipDate] | One-to-many (1:*) | No |
| DimDate[Date] | FactSales[DeliveryDate] | One-to-many (1:*) | No |

Thiết lập hướng lọc **Single** từ DimDate sang FactSales trong mô hình star schema thông thường.

Trước khi tạo quan hệ, kiểm tra cả ba cột ngày trong FactSales có kiểu Date. Nếu cột là DateTime có phần giờ, giá trị 01/11/2026 08:30 không bằng DimDate[Date] = 01/11/2026 00:00. Hãy tạo cột chỉ chứa ngày bằng Power Query Date.From hoặc DAX phù hợp trước khi nối.

### 3.3. Viết measure theo từng vai trò ngày

Measure cơ sở:

~~~dax
Total Sales :=
SUM ( FactSales[AmountVND] )
~~~

Theo ngày đặt hàng, dùng quan hệ active:

~~~dax
Sales by Order Date :=
[Total Sales]
~~~

Theo ngày gửi hàng, kích hoạt quan hệ inactive:

~~~dax
Sales by Ship Date :=
CALCULATE (
    [Total Sales],
    USERELATIONSHIP (
        DimDate[Date],
        FactSales[ShipDate]
    ),
    NOT ISBLANK ( FactSales[ShipDate] )
)
~~~

Theo ngày giao tới khách:

~~~dax
Sales by Delivery Date :=
CALCULATE (
    [Total Sales],
    USERELATIONSHIP (
        DimDate[Date],
        FactSales[DeliveryDate]
    ),
    NOT ISBLANK ( FactSales[DeliveryDate] )
)
~~~

USERELATIONSHIP dùng hai cột của một quan hệ đã được định nghĩa trong model. Trong CALCULATE, quan hệ này được dùng cho phép tính hiện tại; quan hệ active xung đột giữa cùng hai bảng được thay thế trong ngữ cảnh measure đó.

Không cần bật quan hệ ShipDate thành Active vĩnh viễn để tính measure này. Slicer DimDate vẫn lọc measure theo ngày gửi khi measure gọi USERELATIONSHIP.

Điều kiện NOT ISBLANK được thêm để tổng measure chỉ tính các giao dịch đã có ngày gửi/giao. Nếu chỉ dùng USERELATIONSHIP mà không có bộ lọc ngày trên visual, các dòng có ngày trống có thể vẫn góp vào grand total; hãy xác định rõ KPI có tính các giao dịch chưa phát sinh sự kiện ngày hay không.

### 3.4. Tạo measure đếm đơn đã gửi

~~~dax
Shipped Orders :=
CALCULATE (
    DISTINCTCOUNT ( FactSales[OrderID] ),
    USERELATIONSHIP (
        DimDate[Date],
        FactSales[ShipDate]
    ),
    NOT ISBLANK ( FactSales[ShipDate] )
)
~~~

Measure đếm đơn đã gửi loại rõ các dòng ShipDate trống, kể cả ở grand total không có bộ lọc ngày cụ thể. Nếu OrderID không duy nhất ở grain fact, cần xác định khóa đơn đúng trước khi dùng DISTINCTCOUNT.

### 3.5. Đọc kết quả theo ngày

Với dữ liệu mẫu:

| Ngày | Sales by Order Date | Sales by Ship Date | Sales by Delivery Date |
|---|---:|---:|---:|
| 01/11/2026 | 300.000 | *(trống)* | *(trống)* |
| 02/11/2026 | 150.000 | 100.000 | *(trống)* |
| 03/11/2026 | 300.000 | 200.000 | *(trống)* |
| 04/11/2026 | *(trống)* | 300.000 | 100.000 |
| 05/11/2026 | 250.000 | *(trống)* | 200.000 |
| 06/11/2026 | *(trống)* | 250.000 | *(trống)* |
| 07/11/2026 | *(trống)* | *(trống)* | 300.000 |
| **Tổng** | **1.000.000** | **850.000** | **600.000** |

Khi đặt DimDate[Date] lên trục và dùng ba measure, mỗi measure sẽ nhóm theo vai trò ngày tương ứng. Tổng measure ShipDate/DeliveryDate thấp hơn tổng OrderDate do các đơn chưa có ngày gửi hoặc ngày giao.

Lưu ý: visual có thể ẩn ngày không có dữ liệu. Bật **Show items with no data** nếu cần hiển thị đủ dải ngày để đối chiếu; cách hiển thị blank/zero nên thống nhất với định nghĩa báo cáo.

## 4. Tạo bảng ngày riêng theo từng vai trò

Khi người dùng cần chọn ngày đặt hàng và ngày giao hàng bằng **hai slicer độc lập**, một DimDate với quan hệ inactive thường không đủ trực quan. Một slicer DimDate chỉ có một bộ lọc ngày; các measure USERELATIONSHIP có thể diễn giải bộ lọc đó theo vai trò khác nhau, nhưng người xem không thể chọn hai khoảng ngày độc lập cho hai vai trò.

Giải pháp là tạo các bảng ngày riêng, còn gọi là **role-playing dimensions**.

### 4.1. Tạo các bảng ngày

Bắt đầu từ một query ngày chuẩn trong Power Query, ví dụ qDateBase, có các trường Date, Year, MonthNumber, MonthName và YearMonth.

Tạo ba query tham chiếu (Reference) hoặc bản sao (Duplicate):

- DimOrderDate: dùng cho OrderDate.
- DimShipDate: dùng cho ShipDate.
- DimDeliveryDate: dùng cho DeliveryDate.

Mỗi query phải trả về cùng một dải ngày và cùng các cột lịch. Reference giúp tái sử dụng các bước biến đổi từ query gốc; khi nạp vào model, mỗi query vẫn là một bảng riêng.

Có thể tạo bảng tính toán bằng DAX nếu lịch được xây dựng trong model:

~~~dax
DimOrderDate =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2026, 1, 1 ), DATE ( 2026, 12, 31 ) ),
    "Year", YEAR ( [Date] ),
    "MonthNumber", MONTH ( [Date] ),
    "MonthName", FORMAT ( [Date], "MMM" ),
    "YearMonth", FORMAT ( [Date], "YYYY-MM" )
)

DimShipDate = DimOrderDate

DimDeliveryDate = DimOrderDate
~~~

Ví dụ trên tạo ba bảng riêng có cùng dải ngày. Nếu dùng Power Query, nên tạo một query lịch gốc có đủ thuộc tính rồi Reference thành các bảng vai trò để tránh lặp logic.

### 4.2. Tạo quan hệ active cho từng vai trò

Trong Model view:

| Bảng ngày | Cột ngày trong FactSales | Cardinality | Active |
|---|---|---|---|
| DimOrderDate[Date] | FactSales[OrderDate] | 1:* | Yes |
| DimShipDate[Date] | FactSales[ShipDate] | 1:* | Yes |
| DimDeliveryDate[Date] | FactSales[DeliveryDate] | 1:* | Yes |

Mỗi bảng ngày là một bảng dimension riêng, nên mỗi quan hệ từ bảng ngày đó tới FactSales có thể hoạt động đồng thời. Đặt hướng lọc Single từ bảng ngày sang FactSales.

Đánh dấu từng bảng là Date Table bằng cột Date. Kiểm tra cột Date duy nhất, liên tục, không null và kiểu Date. Không nối cả ba bảng ngày vào cùng một cột FactSales[OrderDate]; mỗi vai trò phải nối đúng cột tương ứng.

### 4.3. Dùng slicer độc lập

Trong Report view:

- Thêm slicer DimOrderDate[Date] với nhãn **Ngày đặt hàng**.
- Thêm slicer DimShipDate[Date] với nhãn **Ngày gửi hàng**.
- Nếu cần, thêm slicer DimDeliveryDate[Date] với nhãn **Ngày giao hàng**.

Các slicer này lọc FactSales qua quan hệ active tương ứng. Có thể chọn tháng đặt hàng là tháng 11 và tháng giao hàng là tháng 12 để tìm các đơn được đặt tháng 11 nhưng giao tháng 12.

Khi một visual dùng DimShipDate[MonthName] trên trục, measure Total Sales tự được lọc theo ShipDate. Không cần USERELATIONSHIP vì quan hệ của DimShipDate đã active.

### 4.4. Measure với role-playing dimensions

~~~dax
Total Sales :=
SUM ( FactSales[AmountVND] )
~~~

~~~dax
Sales by Order Date :=
CALCULATE (
    [Total Sales],
    NOT ISBLANK ( FactSales[OrderDate] )
)
~~~

~~~dax
Sales by Ship Date :=
CALCULATE (
    [Total Sales],
    NOT ISBLANK ( FactSales[ShipDate] )
)
~~~

~~~dax
Sales by Delivery Date :=
CALCULATE (
    [Total Sales],
    NOT ISBLANK ( FactSales[DeliveryDate] )
)
~~~

Mỗi measure loại các giao dịch chưa có ngày của vai trò tương ứng, nhờ đó grand total khớp với tổng các sự kiện có ngày. Trường ngày trong visual/slicer xác định vai trò lọc. Nên đặt tên measure và nhãn visual rõ ràng để người đọc hiểu ngày nào đang được dùng.

### 4.5. Lưu ý khi dùng nhiều slicer ngày

Các slicer độc lập có thể cùng lọc FactSales. Nếu người dùng chọn OrderDate từ 01–05/11 và ShipDate từ 06–10/11, kết quả là các đơn thỏa **cả hai điều kiện**: được đặt trong khoảng đầu và gửi trong khoảng sau.

Đây là hành vi AND giữa các bộ lọc, không phải hai biểu đồ độc lập. Nếu cần hai visual so sánh hai vai trò ngày mà không muốn bộ lọc của slicer này ảnh hưởng visual kia, cấu hình **Edit interactions** hoặc dùng trang báo cáo riêng. Cần thiết kế tương tác rõ ràng, không chỉ thêm nhiều slicer.

## 5. Chọn cách thiết kế theo nhu cầu phân tích

Không có một cách duy nhất phù hợp mọi báo cáo. Chọn mô hình theo cách người dùng cần tương tác với thời gian.

| Nhu cầu | Một DimDate + quan hệ inactive | Nhiều bảng ngày theo vai trò |
|---|---|---|
| Một slicer ngày dùng chung để phân tích nhiều measure theo các vai trò khác nhau | Phù hợp | Có thể dùng nhưng nhiều bảng hơn |
| Một visual so sánh OrderDate và ShipDate theo cùng khoảng ngày được chọn | Phù hợp với USERELATIONSHIP | Phù hợp |
| Hai slicer độc lập cho ngày đặt và ngày gửi | Khó biểu diễn bằng một bảng ngày | Phù hợp |
| Nhiều vai trò ngày được dùng thường xuyên trong visual | Cần nhiều measure USERELATIONSHIP | Trực quan hơn |
| Mô hình cần ít bảng dimension hơn | Phù hợp | Tăng số bảng |
| Người dùng dễ nhận biết ý nghĩa từng slicer | Cần đặt nhãn measure/visual rõ | Rõ hơn nhờ tên bảng ngày |

### 5.1. Chọn một DimDate + inactive khi

- Báo cáo có một bộ lọc ngày chung.
- Vai trò mặc định như OrderDate được dùng phần lớn thời gian.
- Các measure ShipDate/DeliveryDate chỉ cần cho một số KPI.
- Người thiết kế muốn giữ mô hình gọn và quản lý một bảng lịch.

Ví dụ: một trang báo cáo chọn tháng 11/2026 rồi hiển thị doanh thu theo ngày đặt, giá trị hàng đã gửi theo ngày gửi và giá trị đã giao theo ngày giao, tất cả trong cùng khoảng ngày lịch.

### 5.2. Chọn role-playing dimensions khi

- Người dùng cần hai hoặc nhiều slicer ngày độc lập.
- Cần phân tích khoảng cách giữa ngày đặt, ngày gửi và ngày giao.
- Nhiều visual thường xuyên dùng từng vai trò ngày.
- Tên vai trò cần hiện rõ trong field list và giao diện báo cáo.

Ví dụ: người quản lý chọn ngày đặt hàng từ 01–15/11 và ngày giao từ 16–30/11 để phân tích các đơn được đặt nửa đầu tháng nhưng giao nửa cuối tháng.

### 5.3. Có thể kết hợp cả hai cách trong một mô hình?

Có thể, nhưng cần thiết kế rõ để tránh tạo nhiều đường lọc không cần thiết. Một số mô hình có một DimDate chính cho OrderDate và các bảng role-playing riêng cho ShipDate/DeliveryDate. Tuy nhiên, nếu đã có DimShipDate active, thường không cần thêm một quan hệ inactive từ DimDate tới ShipDate cho cùng mục đích.

Giữ số lượng bảng và quan hệ ở mức cần thiết. Ghi rõ vai trò ngày trong tên bảng, tên measure và nhãn slicer.

## 6. Cardinality, filter direction và chất lượng cột ngày

### 6.1. Cardinality đúng

Trong mô hình star schema, bảng ngày nằm ở phía **One (1)** vì mỗi ngày xuất hiện đúng một lần. FactSales nằm phía **Many (*)** vì nhiều đơn có thể cùng ngày.

Nếu Power BI chỉ đề xuất Many-to-many, kiểm tra:

- Bảng ngày có ngày trùng hay không.
- Có dòng blank/null trong cột Date không.
- Kiểu dữ liệu hai cột có khớp không.
- Có đang nối nhầm cột Date với DateTime không.
- Có dùng cột ngày trong fact thay vì bảng dimension duy nhất không.

Không ép quan hệ many-to-many để bỏ qua lỗi chất lượng bảng ngày. Hãy sửa khóa ở phía dimension.

### 6.2. Hướng lọc Single là mặc định nên ưu tiên

Với DimDate → FactSales, hướng lọc Single cho phép ngày lọc giao dịch. Đây là cấu hình dễ dự đoán trong star schema.

Bật Both chỉ khi có yêu cầu nghiệp vụ và đã đánh giá đường lọc trong toàn mô hình. Nhiều quan hệ bidirectional có thể tạo ambiguous paths, kết quả khó giải thích và hiệu năng kém hơn.

### 6.3. Xử lý blank date

FactSales[ShipDate] hoặc DeliveryDate có thể trống khi đơn chưa được gửi/giao. Những dòng này không thuộc ngày cụ thể trong DimDate. Không thay blank bằng ngày giả như 01/01/1900 để làm quan hệ khớp.

Nếu cần báo cáo riêng đơn chưa gửi/chưa giao, tạo measure hoặc trạng thái nghiệp vụ riêng. Ví dụ:

~~~dax
Orders Not Shipped :=
CALCULATE (
    DISTINCTCOUNT ( FactSales[OrderID] ),
    ISBLANK ( FactSales[ShipDate] )
)
~~~

Measure này đếm đơn chưa có ShipDate trong ngữ cảnh bộ lọc còn lại. Nếu cần phân tích theo ngày đặt hàng, quan hệ active OrderDate vẫn áp dụng.

### 6.4. Không để cột DateTime làm quan hệ sai

Nếu FactSales[ShipDate] chứa thời gian, tạo cột ngày không có giờ trước khi nối. Ví dụ trong Power Query:

~~~powerquery
= Table.TransformColumns(
    PreviousStep,
    {
        {"ShipDate", each if _ = null then null else Date.From(_), type date}
    }
)
~~~

Nếu cần giữ thời điểm chính xác, lưu thêm cột ShipDateTime riêng và dùng ShipDateOnly để liên kết với bảng lịch.

### 6.5. Tránh Auto date/time thay cho Date dimension dùng chung

Power BI có thể tạo bảng ngày ẩn cho một số cột Date/DateTime khi Auto date/time được bật. Các bảng ẩn này có thể tiện cho phân tích nhanh, nhưng khó quản lý khi mô hình có nhiều vai trò ngày, nhiều fact và cần cùng định nghĩa lịch.

Với mô hình BI dùng chung, nên tạo Date dimension có chủ đích, đánh dấu là Date Table và dùng nhất quán cho các quan hệ vai trò.

## 7. Quy trình chọn và kiểm thử mô hình

### 7.1. Bắt đầu từ câu hỏi nghiệp vụ

Trước khi tạo relationship, hỏi người dùng báo cáo cần trả lời điều gì:

- Doanh thu theo ngày đặt hàng?
- Giá trị đơn đã gửi theo ngày gửi?
- Số đơn giao thành công theo ngày giao?
- Chọn một khoảng ngày chung rồi so sánh các vai trò?
- Hay chọn khoảng ngày đặt và ngày gửi độc lập?

Câu trả lời quyết định mô hình. Không bắt đầu bằng việc tạo mọi quan hệ có thể có rồi để người dùng tự đoán.

### 7.2. Các bước triển khai với một DimDate

1. Xác định vai trò ngày mặc định, thường là OrderDate.
2. Tạo DimDate có một dòng cho mỗi ngày và đánh dấu Date Table.
3. Tạo quan hệ active tới FactSales[OrderDate].
4. Tạo quan hệ inactive tới ShipDate và DeliveryDate.
5. Viết measure cho từng vai trò phụ bằng USERELATIONSHIP.
6. Đặt DimDate[Date] lên slicer và trục biểu đồ.
7. So sánh kết quả với bảng kiểm soát đã tính độc lập.
8. Kiểm tra ngày trống, khoảng ngày không phát sinh giao dịch và bộ lọc chéo.

### 7.3. Các bước triển khai với role-playing dimensions

1. Tạo query lịch gốc qDateBase có dải ngày đầy đủ.
2. Reference hoặc Duplicate thành DimOrderDate, DimShipDate và DimDeliveryDate.
3. Nạp ba bảng riêng vào model.
4. Mark as date table cho từng bảng bằng cột Date.
5. Tạo quan hệ active 1:* từ mỗi bảng tới đúng cột ngày trong FactSales.
6. Đặt tên slicer/visual theo vai trò ngày.
7. Kiểm tra cách các slicer tương tác với nhau và với các visual.
8. Đối soát từng vai trò với các tổng mẫu.

### 7.4. Bảng kiểm thử nhanh

| Kiểm tra | Kết quả mong đợi với dữ liệu mẫu |
|---|---:|
| Total Sales theo OrderDate | **1.000.000 VND** |
| Sales by Ship Date | **850.000 VND** |
| Sales by Delivery Date | **600.000 VND** |
| Shipped Orders | **4** |
| Orders Not Shipped | **1** |
| Orders có DeliveryDate | **3** |
| Orders chưa giao | **2** |

Nếu tổng ShipDate bằng 1.000.000 VND, kiểm tra xem measure có đang dùng nhầm quan hệ active OrderDate hay không. Nếu tổng DeliveryDate bằng 850.000 VND, có thể measure đang dùng nhầm ShipDate.

### 7.5. Kiểm tra bộ lọc trên visual

Với mô hình một DimDate:

- Dùng DimDate[Date] trên slicer.
- Đặt Sales by Order Date, Sales by Ship Date và Sales by Delivery Date trong cùng visual.
- Chọn một khoảng ngày và xác nhận từng measure phản ánh vai trò tương ứng.
- Kiểm tra measure có dùng đúng USERELATIONSHIP hay chưa.

Với role-playing dimensions:

- Dùng DimOrderDate[Date] và DimShipDate[Date] làm hai slicer riêng.
- Chọn hai khoảng ngày khác nhau.
- Xác nhận visual chỉ hiển thị các đơn thỏa cả hai điều kiện nếu cả hai slicer cùng tương tác.
- Dùng Edit interactions nếu một slicer không nên lọc một visual cụ thể.

## 8. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Measure theo ShipDate giống hệt OrderDate | Measure không gọi USERELATIONSHIP hoặc gọi sai cột | Kiểm tra CALCULATE và hai cột trong USERELATIONSHIP |
| Slicer DimDate không lọc theo ShipDate | Quan hệ ShipDate đang inactive và measure không kích hoạt nó | Dùng measure có USERELATIONSHIP hoặc tạo DimShipDate riêng |
| Power BI không cho bật hai quan hệ giữa cùng hai bảng | Có hai vai trò ngày từ cùng DimDate tới cùng FactSales | Giữ một quan hệ active; quan hệ còn lại inactive hoặc dùng role-playing dimensions |
| Relationship báo many-to-many | DimDate có ngày trùng, null hoặc kiểu dữ liệu không khớp | Sửa bảng ngày và kiểu dữ liệu; kiểm tra uniqueness |
| Tổng ShipDate thấp hơn dự kiến | Có ShipDate blank hoặc ngày ngoài phạm vi DimDate | Đếm dòng blank, mở rộng lịch và kiểm tra nguồn |
| Ngày bị lệch hoặc không khớp | Fact chứa DateTime có giờ, Date dimension chỉ có Date | Tạo cột Date-only trước khi nối |
| Hai slicer ngày cho kết quả quá ít | Hai bộ lọc cùng áp vào FactSales theo điều kiện AND | Kiểm tra Edit interactions hoặc thiết kế lại trang |
| Tháng hiển thị theo thứ tự chữ cái | MonthName chưa Sort by MonthNumber | Thiết lập Sort by column |
| Đếm đơn lớn hơn số đơn thực | OrderID không duy nhất ở grain fact hoặc fact là dòng chi tiết | Dùng khóa đúng grain và DISTINCTCOUNT phù hợp |
| Bộ lọc ngày ảnh hưởng nhầm visual | Visual dùng trường từ bảng ngày khác vai trò hoặc tương tác mặc định | Kiểm tra field wells, relationship và Edit interactions |

### 8.1. Kiểm tra measure có dùng đúng quan hệ

Measure theo ngày gửi phải tham chiếu đúng:

~~~dax
Sales by Ship Date :=
CALCULATE (
    [Total Sales],
    USERELATIONSHIP (
        DimDate[Date],
        FactSales[ShipDate]
    ),
    NOT ISBLANK ( FactSales[ShipDate] )
)
~~~

Nếu measure dùng FactSales[OrderDate] hoặc DimDate[Date] nối tới cột khác, kết quả sẽ không trả lời đúng câu hỏi. USERELATIONSHIP cũng không tự tạo quan hệ; quan hệ phải tồn tại sẵn trong model.

### 8.2. Kiểm tra ngày ngoài phạm vi lịch

Nếu FactSales có ShipDate là 02/01/2027 nhưng DimDate chỉ kết thúc 31/12/2026, ngày đó không khớp bảng lịch. Mở rộng DimDate để bao phủ kỳ dữ liệu thực tế và kỳ phân tích dự kiến.

Không tạo một ngày giả để ép bản ghi khớp. Ghi nhận các ngày ngoài phạm vi như một lỗi chất lượng hoặc cập nhật phạm vi lịch.

## 9. Checklist thiết kế quan hệ ngày

### 9.1. Trước khi tạo quan hệ

- [ ] Đã xác định grain của FactSales.
- [ ] Đã hiểu ý nghĩa nghiệp vụ của OrderDate, ShipDate và DeliveryDate.
- [ ] Đã xác định vai trò ngày mặc định.
- [ ] Đã xác định người dùng cần một slicer chung hay nhiều slicer độc lập.
- [ ] Các cột ngày có kiểu Date và cùng mức chi tiết.
- [ ] Bảng ngày có một dòng duy nhất cho mỗi ngày.

### 9.2. Sau khi tạo quan hệ

- [ ] Quan hệ active/inactive đúng theo thiết kế.
- [ ] Cardinality là 1:* từ dimension tới fact.
- [ ] Filter direction là Single trừ khi có lý do được phê duyệt.
- [ ] Các bảng ngày đã được Mark as date table.
- [ ] MonthName và YearMonth được sắp xếp theo cột số.
- [ ] Measure dùng USERELATIONSHIP đúng cặp cột nếu cần.
- [ ] Không có ambiguous paths ngoài dự kiến.
- [ ] Blank dates và dates ngoài phạm vi được theo dõi.

### 9.3. Trước khi phát hành

- [ ] Tổng theo OrderDate khớp tổng giao dịch.
- [ ] Tổng theo ShipDate loại đúng đơn chưa gửi.
- [ ] Tổng theo DeliveryDate loại đúng đơn chưa giao.
- [ ] Slicer và visual có nhãn rõ vai trò ngày.
- [ ] Tương tác giữa các slicer đã được kiểm thử.
- [ ] Không dùng ngày giả để che dữ liệu thiếu.
- [ ] Tài liệu mô hình ghi rõ quan hệ nào active và measure nào dùng USERELATIONSHIP.

## 10. Bài tập thực hành

Dùng bộ FactSales gồm năm đơn hàng ở mục 1. Mỗi bài tập độc lập trừ khi đề bài nêu rõ đang sử dụng cùng mô hình.

### Bài 1 — Chọn quan hệ mặc định

Báo cáo bán hàng thường được quản lý theo ngày khách đặt đơn. Người dùng chỉ thỉnh thoảng xem số tiền theo ngày gửi và ngày giao.

1. Nên đặt quan hệ nào active?
2. Hai quan hệ còn lại nên đặt trạng thái gì?
3. Vì sao không bật cả ba quan hệ cùng lúc?
4. Measure nào cần dùng USERELATIONSHIP?

### Bài 2 — Viết measure theo ShipDate

Đã có DimDate[Date] nối active với FactSales[OrderDate] và inactive với FactSales[ShipDate].

1. Viết measure Total Sales.
2. Viết measure Sales by Ship Date.
3. Viết measure đếm số đơn đã gửi.
4. Giải thích vì sao đơn S003 không xuất hiện trong tổng theo ShipDate.

### Bài 3 — Đối soát các vai trò ngày

Tính:

1. Tổng tiền theo OrderDate.
2. Tổng tiền theo ShipDate.
3. Tổng tiền theo DeliveryDate.
4. Số đơn chưa gửi và số đơn chưa giao.
5. Giải thích vì sao ba tổng tiền không bằng nhau.

### Bài 4 — Thiết kế role-playing dimensions

Người quản lý muốn có hai slicer độc lập: Ngày đặt hàng và Ngày gửi hàng.

1. Cần tạo những bảng ngày nào?
2. Mỗi bảng ngày nối với cột nào trong FactSales?
3. Quan hệ nào được active?
4. Có cần USERELATIONSHIP cho measure Total Sales khi dùng các bảng ngày riêng không?
5. Nếu cả hai slicer cùng chọn khoảng ngày, bộ lọc hoạt động như thế nào?

### Bài 5 — Lỗi cardinality

Power BI đề xuất quan hệ many-to-many giữa DimDate[Date] và FactSales[ShipDate].

1. Nêu ba nguyên nhân có thể.
2. Cách kiểm tra DimDate có ngày trùng?
3. Nếu FactSales[ShipDate] là DateTime, cần xử lý gì?
4. Vì sao không nên giữ many-to-many chỉ để bỏ qua lỗi?

### Bài 6 — Lỗi measure

Measure sau được tạo:

~~~dax
Sales by Ship Date :=
[Total Sales]
~~~

Visual dùng DimDate[Date] nhưng kết quả vẫn theo ngày đặt hàng.

1. Vì sao kết quả chưa theo ngày gửi?
2. Sửa measure như thế nào?
3. USERELATIONSHIP có tự tạo relationship mới không?
4. Quan hệ nào vẫn là active mặc định?

### Bài 7 — Ngày ngoài phạm vi lịch

DimDate bao phủ đến 31/12/2026. Một đơn có ShipDate là 02/01/2027.

1. Vì sao đơn không xuất hiện trên trục ngày gửi?
2. Cần kiểm tra và điều chỉnh gì?
3. Có nên thay ShipDate bằng 31/12/2026 để giữ tổng không?
4. Nên theo dõi ngày ngoài phạm vi như thế nào?

### Bài 8 — Chọn kiến trúc

Một dashboard logistics cần phân tích đồng thời:

- Số đơn theo ngày đặt.
- Số đơn theo ngày gửi.
- Số đơn theo ngày giao.
- Slicer độc lập cho khoảng ngày đặt và ngày giao.

1. Nên dùng một DimDate với inactive relationships hay role-playing dimensions?
2. Những bảng ngày nào cần có?
3. Cần chú ý gì về tương tác slicer?
4. Nêu các kiểm soát cần có trước khi phát hành.

## 11. Gợi ý tự đối chiếu

### Bài 1

- Đặt DimDate[Date] → FactSales[OrderDate] là Active.
- ShipDate và DeliveryDate là Inactive.
- Chỉ một quan hệ giữa cùng cặp DimDate và FactSales hoạt động để tránh đường lọc cạnh tranh.
- Các measure theo ShipDate/DeliveryDate dùng USERELATIONSHIP; measure theo OrderDate dùng quan hệ active.

### Bài 2

~~~dax
Total Sales :=
SUM ( FactSales[AmountVND] )
~~~

~~~dax
Sales by Ship Date :=
CALCULATE (
    [Total Sales],
    USERELATIONSHIP (
        DimDate[Date],
        FactSales[ShipDate]
    ),
    NOT ISBLANK ( FactSales[ShipDate] )
)
~~~

~~~dax
Shipped Orders :=
CALCULATE (
    DISTINCTCOUNT ( FactSales[OrderID] ),
    USERELATIONSHIP (
        DimDate[Date],
        FactSales[ShipDate]
    ),
    NOT ISBLANK ( FactSales[ShipDate] )
)
~~~

S003 có ShipDate blank nên bị loại bởi điều kiện NOT ISBLANK và không được tính cả trong các nhóm ngày lẫn grand total của measure theo ngày gửi.

### Bài 3

- OrderDate: **1.000.000 VND**.
- ShipDate: **850.000 VND**.
- DeliveryDate: **600.000 VND**.
- Chưa gửi: **1 đơn, 150.000 VND**.
- Chưa giao: **2 đơn, 400.000 VND**.
- Tổng khác nhau vì một số đơn chưa có ShipDate hoặc DeliveryDate.

### Bài 4

- Tạo DimOrderDate và DimShipDate.
- DimOrderDate[Date] nối active tới FactSales[OrderDate]; DimShipDate[Date] nối active tới FactSales[ShipDate].
- Cả hai quan hệ đều active vì mỗi bảng ngày là dimension riêng.
- Total Sales không cần USERELATIONSHIP; slicer/axis từ bảng ngày nào sẽ lọc theo vai trò đó.
- Nếu cả hai slicer cùng tác động, FactSales phải thỏa đồng thời cả điều kiện ngày đặt và ngày gửi.

### Bài 5

- Có thể DimDate trùng ngày, cột có null, kiểu dữ liệu không khớp hoặc fact đang chứa DateTime.
- Group By Date và đếm số dòng; mỗi ngày phải có đúng một dòng.
- Tạo cột Date-only bằng Date.From trong Power Query rồi nối cột đó.
- Many-to-many có thể làm filter và tổng hợp khó dự đoán; sửa khóa dimension thay vì bỏ qua chất lượng dữ liệu.

### Bài 6

- Measure chỉ gọi Total Sales nên dùng quan hệ active OrderDate.
- Thêm CALCULATE và USERELATIONSHIP với DimDate[Date] và FactSales[ShipDate].
- USERELATIONSHIP dùng một quan hệ đã tồn tại, không tự tạo quan hệ.
- OrderDate vẫn là quan hệ active mặc định ngoài ngữ cảnh measure sử dụng USERELATIONSHIP.

### Bài 7

- DimDate không có ngày 02/01/2027 nên không có ngày để truyền bộ lọc tới ShipDate đó.
- Mở rộng lịch bao phủ 2027 và kỳ dự báo; kiểm tra ngày nguồn có hợp lệ.
- Không thay ngày thật bằng ngày giả vì làm sai thời điểm nghiệp vụ.
- Tạo kiểm tra Min/Max ngày fact so với Min/Max DimDate và báo số dòng ngoài phạm vi.

### Bài 8

- Role-playing dimensions phù hợp vì cần nhiều vai trò ngày và slicer độc lập.
- Tạo DimOrderDate, DimShipDate và DimDeliveryDate, mỗi bảng nối active tới đúng cột.
- Kiểm tra Edit interactions; hai slicer độc lập có thể cùng lọc FactSales theo AND nếu cùng tác động một visual.
- Kiểm soát grain, ngày trùng, kiểu Date, blank dates, ngày ngoài phạm vi, tổng theo từng vai trò và nhãn slicer/measure.

**Ghi nhớ:** Chọn quan hệ ngày theo cách người dùng phân tích. Một DimDate với một quan hệ active và các quan hệ inactive dùng USERELATIONSHIP phù hợp khi có một bộ lọc ngày chung. Các bảng ngày riêng theo vai trò phù hợp khi cần slicer độc lập và nhiều phân tích ngày đồng thời. Dù chọn cách nào, phải giữ đúng grain, khóa ngày duy nhất, filter direction dễ dự đoán và đối soát từng vai trò trước khi phát hành.





