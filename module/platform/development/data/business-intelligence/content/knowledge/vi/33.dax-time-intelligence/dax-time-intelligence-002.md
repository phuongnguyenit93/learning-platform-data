# So sánh doanh thu theo ngày đặt và ngày giao bằng USERELATIONSHIP

## 1. Vì sao một bảng fact cần nhiều vai trò ngày?

Một đơn hàng thường có nhiều mốc thời gian: ngày tạo đơn, ngày xác nhận, ngày xuất kho, ngày giao hàng, ngày thanh toán hoặc ngày hoàn tất. Cùng một giá trị doanh thu có thể được phân tích theo từng mốc để trả lời những câu hỏi khác nhau:

- Khách hàng đã đặt bao nhiêu đơn trong từng ngày?
- Doanh thu của các đơn được giao trong từng ngày là bao nhiêu?
- Đơn đã đặt nhưng chưa giao còn bao nhiêu giá trị?
- Khoảng cách giữa ngày đặt và ngày giao có đang tăng không?

Nếu bảng fact chỉ có một quan hệ ngày đang hoạt động với bảng Date, bộ lọc ngày mặc định chỉ truyền theo vai trò ngày đó. Power BI cho phép tạo thêm quan hệ ngày ở trạng thái inactive. Khi viết measure, DAX có thể tạm kích hoạt quan hệ cần dùng bằng hàm `USERELATIONSHIP`.

Bài này xây dựng một mô hình có hai vai trò ngày: `OrderDate` (ngày đặt) và `ShipDate` (ngày giao). Ta dùng một bảng Date dùng chung, đặt quan hệ ngày đặt ở trạng thái active và quan hệ ngày giao ở trạng thái inactive. Sau đó, measure dùng `USERELATIONSHIP` để tính doanh thu theo ngày giao mà không phải tạo thêm một bảng fact.

Đây là bài thuộc chương **Phân tích thời gian với DAX** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Nhận diện các vai trò ngày khác nhau trong một bảng fact.
2. Thiết kế bảng Date dùng chung và hai relationship tới ngày đặt/ngày giao.
3. Phân biệt relationship active và inactive trong Model view.
4. Viết measure doanh thu theo ngày đặt và ngày giao.
5. Giải thích cách `USERELATIONSHIP` thay đổi đường truyền filter trong phép tính.
6. Phân biệt phân tích theo ngày sự kiện với phân tích theo cohort đơn hàng.
7. Xử lý đơn chưa có ngày giao và kiểm tra chênh lệch tổng.
8. Biết khi nào nên dùng một Date dimension chung và khi nào nên dùng hai role-playing Date dimensions.

## 2. Mô hình dữ liệu và grain

Ta dùng bảng `FactOrders` có grain **một dòng cho mỗi đơn hàng**. Mỗi đơn có một ngày đặt, có thể có hoặc chưa có ngày giao, cùng giá trị doanh thu.

| OrderID | OrderDate | ShipDate | NetAmountVnd |
|---|---|---|---:|
| O-001 | 02/01/2026 | 04/01/2026 | 100.000 |
| O-002 | 03/01/2026 | 03/01/2026 | 200.000 |
| O-003 | 04/01/2026 | BLANK | 150.000 |
| O-004 | 04/01/2026 | 06/01/2026 | 80.000 |
| O-005 | 05/01/2026 | 07/01/2026 | 120.000 |

Tổng giá trị đơn hàng là 650.000 VND. Trong đó, đơn O-003 chưa có ngày giao, có giá trị 150.000 VND.

Mô hình sẽ có ba bảng:

- `Date`: một dòng cho mỗi ngày lịch, khóa là `Date[Date]`.
- `FactOrders`: dữ liệu đơn hàng, có hai cột ngày.
- Các dimension nghiệp vụ khác như `DimCustomer` hoặc `DimProduct` có thể nối với FactOrders theo mô hình star schema.

Hai cột ngày đóng vai trò khác nhau:

| Cột | Ý nghĩa | Dùng trả lời |
|---|---|---|
| `FactOrders[OrderDate]` | Ngày đơn được đặt | Đơn hàng phát sinh khi nào? |
| `FactOrders[ShipDate]` | Ngày đơn được giao | Đơn hàng được giao khi nào? |

Không thay `ShipDate` bằng `OrderDate` chỉ vì một trong hai cột có nhiều giá trị null hơn. Mỗi cột biểu diễn một sự kiện nghiệp vụ riêng.

## 3. Tạo bảng Date dùng chung

Bảng Date cần có đúng một dòng cho mỗi ngày trong khoảng dữ liệu cần phân tích. Ví dụ:

```dax
Date =
ADDCOLUMNS (
    CALENDAR (
        DATE ( 2026, 1, 1 ),
        DATE ( 2026, 12, 31 )
    ),
    "Year", YEAR ( [Date] ),
    "Month Number", MONTH ( [Date] ),
    "Month", FORMAT ( [Date], "MMM" ),
    "Year Month", FORMAT ( [Date], "YYYY-MM" ),
    "Quarter", "Q" & FORMAT ( INT ( ( MONTH ( [Date] ) - 1 ) / 3 ) + 1, "0" )
)
```

Đây là calculated table minh họa cho dữ liệu năm 2026. Trong dự án thật, phạm vi Date nên bao phủ toàn bộ ngày đặt và ngày giao có thể xuất hiện, kể cả ngày giao sau kỳ đặt hàng hoặc kỳ báo cáo hiện tại.

Sau khi tạo:

1. Chọn bảng `Date` trong Model view.
2. Dùng **Mark as date table** và chọn cột `Date[Date]`.
3. Xác nhận cột Date có kiểu dữ liệu Date, không có giá trị trùng và không bị thiếu ngày trong khoảng.
4. Đặt sort-by cho `Date[Month]` theo `Date[Month Number]` nếu dùng tên tháng.
5. Dùng các cột của Date dimension làm slicer, trục biểu đồ và hàng/cột của matrix.

Không dùng trực tiếp cột ngày trong FactOrders làm slicer chính nếu muốn cùng một bộ lọc ngày điều khiển các measure theo những vai trò ngày khác nhau.

## 4. Tạo hai relationship trong Model view

Trong Power BI Desktop, mở **Model view** và tạo hai relationship:

| Từ bảng | Đến bảng | Cardinality | Trạng thái |
|---|---|---|---|
| `Date[Date]` | `FactOrders[OrderDate]` | One-to-many (1:*) | Active |
| `Date[Date]` | `FactOrders[ShipDate]` | One-to-many (1:*) | Inactive |

Thiết lập thông thường:

- `Date[Date]` ở phía một; FactOrders ở phía nhiều.
- Cross-filter direction là **Single**, từ Date tới FactOrders.
- Relationship ngày đặt được Active.
- Relationship ngày giao được tạo nhưng để Inactive.

Trong Model view, đường relationship active thường hiển thị liền; relationship inactive hiển thị nét đứt. Khi tạo relationship thứ hai giữa cùng hai bảng, Power BI không cho cả hai cùng active trong một đường lọc thông thường vì có thể tạo đường truyền filter mơ hồ.

Sơ đồ khái niệm:

```mermaid
flowchart LR
    D["Date<br/>một dòng mỗi ngày"]
    F["FactOrders<br/>một dòng mỗi đơn"]
    D -->|"Active: OrderDate"| F
    D -.->|"Inactive: ShipDate"| F
```

Relationship inactive vẫn được lưu trong model. Measure có thể kích hoạt nó trong phạm vi phép tính bằng `USERELATIONSHIP`.

### 4.1. Điều kiện để relationship khớp

Trước khi tạo relationship, xác minh:

- `Date[Date]` là duy nhất.
- Cả hai cột ngày có kiểu dữ liệu tương thích.
- Giá trị `OrderDate` và `ShipDate` nằm trong phạm vi Date dimension.
- Các cột fact không chứa thành phần giờ nếu Date dimension chỉ lưu ngày.
- Không có quy tắc chuyển múi giờ làm ngày ở nguồn lệch ngày trong model.

Nếu `ShipDate` có kiểu DateTime với thời gian khác 00:00:00, nó sẽ không khớp với cột Date chỉ chứa ngày. Hãy tạo cột ngày đã chuẩn hóa ở nguồn hoặc Power Query, ví dụ lấy phần ngày bằng `Date.From([ShipDate])`. Giữ cột thời gian gốc nếu nghiệp vụ cần phân tích giờ giao.

## 5. Tạo measure doanh thu cơ sở

Measure cơ sở cộng giá trị đơn hàng:

```dax
Order Amount =
SUM ( FactOrders[NetAmountVnd] )
```

Vì relationship active đang nối `Date[Date]` với `FactOrders[OrderDate]`, khi Date dimension lọc model, measure `[Order Amount]` mặc định được phân tích theo **ngày đặt**.

Có thể đặt tên rõ vai trò:

```dax
Sales by Order Date =
[Order Amount]
```

Tên measure nên thể hiện vai trò ngày để người thiết kế report không vô tình diễn giải nó thành doanh thu theo ngày giao.

## 6. Dùng USERELATIONSHIP để tính theo ngày giao

Measure doanh thu theo ngày giao:

```dax
Sales by Ship Date =
CALCULATE (
    [Order Amount],
    USERELATIONSHIP (
        'Date'[Date],
        FactOrders[ShipDate]
    )
)
```

`USERELATIONSHIP` chỉ định relationship đã tồn tại giữa hai cột được truyền vào. Trong phép tính của `CALCULATE`, relationship ngày giao được dùng; relationship ngày đặt đang active giữa cùng hai bảng bị thay thế cho lần đánh giá này.

Kết quả:

- Khi trục visual dùng `Date[Date]`, `[Sales by Order Date]` nhóm doanh thu theo OrderDate.
- `[Sales by Ship Date]` nhóm cùng dữ liệu theo ShipDate.
- Cả hai measure dùng chung Date dimension và cùng một filter context bên ngoài, nhưng đường relationship được dùng trong từng phép tính khác nhau.

`USERELATIONSHIP` không tạo relationship mới, không sửa trạng thái active/inactive của model sau khi measure chạy và không thay đổi dữ liệu nguồn. Nó chỉ điều khiển relationship được dùng trong phép tính hiện tại.

## 7. So sánh kết quả theo ngày

Với dữ liệu mẫu:

| Ngày | Doanh thu theo ngày đặt | Doanh thu theo ngày giao |
|---|---:|---:|
| 02/01/2026 | 100.000 | BLANK |
| 03/01/2026 | 200.000 | 200.000 |
| 04/01/2026 | 230.000 | 100.000 |
| 05/01/2026 | 120.000 | BLANK |
| 06/01/2026 | BLANK | 80.000 |
| 07/01/2026 | BLANK | 120.000 |
| **Tổng** | **650.000** | **500.000** |

Doanh thu theo ngày giao là 500.000 VND vì đơn O-003 chưa có ShipDate. Giá trị 150.000 VND của đơn này vẫn thuộc doanh thu theo ngày đặt.

Tổng hai measure khác nhau không nhất thiết là lỗi. Chúng phân loại cùng đơn hàng theo hai sự kiện thời gian khác nhau. Chỉ khi nghiệp vụ yêu cầu tất cả đơn phải được giao trong phạm vi kiểm soát mới cần xem 150.000 VND là giá trị chưa giao.

### 7.1. Hiển thị trên biểu đồ

Để so sánh:

1. Chọn Line chart hoặc Clustered column chart.
2. Đưa `Date[Date]` vào trục X.
3. Đưa `[Sales by Order Date]` và `[Sales by Ship Date]` vào Values.
4. Dùng cùng một slicer từ Date dimension.
5. Hiển thị đơn vị VND và chọn cấp ngày/tháng phù hợp.

Các ngày không có đơn đặt hoặc không có đơn giao có thể hiện blank. Nếu quy ước báo cáo coi ngày không phát sinh là 0, có thể tạo measure trình bày riêng:

```dax
Sales by Ship Date Display =
COALESCE ( [Sales by Ship Date], 0 )
```

Giữ measure gốc để phân biệt không có dòng giao hàng với tổng giá trị bằng 0. Không dùng measure Display làm đầu vào cho các phép tính khác nếu việc thay blank bằng 0 làm thay đổi ý nghĩa KPI.

## 8. Measure đếm đơn theo từng vai trò ngày

Nếu mỗi dòng FactOrders là một đơn, có thể đếm:

```dax
Orders by Order Date =
DISTINCTCOUNT ( FactOrders[OrderID] )
```

Measure theo ngày giao:

```dax
Orders by Ship Date =
CALCULATE (
    DISTINCTCOUNT ( FactOrders[OrderID] ),
    USERELATIONSHIP (
        'Date'[Date],
        FactOrders[ShipDate]
    )
)
```

Trong ví dụ, tổng số đơn đặt là 5; tổng số đơn có ngày giao là 4. Đơn O-003 chưa giao nên không xuất hiện trong phép đếm theo ShipDate.

Nếu fact có grain một dòng mỗi dòng hàng thay vì một dòng mỗi đơn, vẫn có thể dùng DISTINCTCOUNT(OrderID) để đếm đơn, nhưng cần kiểm tra trường hợp một đơn được giao thành nhiều đợt hoặc có nhiều ngày giao. Khi một đơn có nhiều ngày giao, grain dòng hàng hoặc dòng shipment phải được mô hình hóa đúng; không ép toàn bộ đơn về một ngày giao duy nhất nếu dữ liệu nghiệp vụ không như vậy.

## 9. Theo dõi đơn chưa có ngày giao

Một đơn không có ShipDate thường có nghĩa là chưa được giao, nhưng cũng có thể là lỗi nạp dữ liệu hoặc ngày giao chưa được đồng bộ. Cần phân biệt trạng thái nghiệp vụ với giá trị null.

Measure giá trị đơn chưa có ngày giao, được phân tích theo ngày đặt:

```dax
Unshipped Order Amount =
CALCULATE (
    [Order Amount],
    ISBLANK ( FactOrders[ShipDate] )
)
```

Measure đếm đơn chưa giao:

```dax
Unshipped Order Count =
CALCULATE (
    DISTINCTCOUNT ( FactOrders[OrderID] ),
    ISBLANK ( FactOrders[ShipDate] )
)
```

Với ví dụ, hai measure trả 150.000 VND và 1 đơn. Do measure vẫn dùng relationship active theo OrderDate, khi đặt Date[Month] lên trục, số đơn chưa giao được nhóm theo tháng đặt.

Nếu cần một card toàn bộ đơn chưa giao bất kể ngày đặt đang chọn, phải quyết định rõ có bỏ filter Date hay không. Ví dụ:

```dax
Unshipped Order Amount All Order Dates =
CALCULATE (
    [Unshipped Order Amount],
    REMOVEFILTERS ( 'Date' )
)
```

Measure này bỏ filter từ Date dimension để tính toàn bộ giá trị chưa giao. Các filter khác như Customer hoặc Region vẫn có thể tiếp tục áp dụng.

Không dùng một measure bỏ filter Date cho biểu đồ theo ngày nếu mục tiêu là phân tích đơn chưa giao theo ngày đặt.

## 10. Ngày đặt và ngày giao là hai cách phân nhóm khác nhau

Đây là điểm cần giải thích rõ với người dùng báo cáo:

- **Theo ngày đặt:** đơn được ghi nhận vào kỳ nào dựa trên lúc khách đặt.
- **Theo ngày giao:** giá trị được ghi nhận vào kỳ nào dựa trên lúc đơn được giao.

Khi dùng slicer tháng 01/2026:

- Measure ngày đặt lấy các đơn có OrderDate trong tháng 1.
- Measure ngày giao lấy các đơn có ShipDate trong tháng 1.

Đây là hai tập sự kiện theo thời gian, không nhất thiết là cùng một nhóm đơn. Đơn đặt cuối tháng 1 nhưng giao đầu tháng 2 sẽ xuất hiện trong doanh thu ngày đặt của tháng 1 và doanh thu ngày giao của tháng 2.

Vì vậy, không nên đặt tên hai measure là “Doanh thu tháng 1” mà không ghi rõ cơ sở ngày. Hãy dùng nhãn “Doanh thu theo ngày đặt” và “Doanh thu theo ngày giao”.

### 10.1. Phân tích cohort theo ngày đặt là câu hỏi khác

Nếu câu hỏi là “Trong số các đơn đặt tháng 1, bao nhiêu tiền đã được giao đến ngày 10/2?”, đây là phân tích cohort theo OrderDate kết hợp trạng thái giao hàng tại một thời điểm. Một slicer Date dùng USERELATIONSHIP cho ShipDate không tự giải quyết toàn bộ câu hỏi này, vì filter Date khi đó đang lọc theo ngày giao.

Với cohort, cần giữ tập đơn theo OrderDate và kiểm tra ShipDate theo cutoff date riêng. Có thể dùng một bảng ngày vai trò riêng cho cutoff hoặc một measure có chủ đích loại bỏ/áp dụng lại filter Date. Thiết kế phải thể hiện rõ:

1. Kỳ chọn đơn theo OrderDate.
2. Ngày chốt để đánh giá ShipDate.
3. Đơn nào đã giao trước hoặc đúng ngày chốt.
4. Đơn nào vẫn chưa giao tại thời điểm chốt.

Không diễn giải measure ngày giao thông thường thành measure cohort.

## 11. Khi nào dùng một Date dimension và khi nào dùng hai?

### 11.1. Một Date dimension dùng chung với USERELATIONSHIP

Phù hợp khi:

- Phần lớn visual chỉ cần một vai trò ngày tại một thời điểm.
- Người dùng muốn cùng một slicer ngày điều khiển measure theo ngày đặt hoặc ngày giao.
- Cần so sánh hai measure trên cùng một trục ngày.
- Model muốn giữ một Date dimension dùng chung.

Ưu điểm là mô hình gọn, một bộ thuộc tính ngày và ít bảng dimension lặp lại. Hạn chế là một slicer Date chung không thể đồng thời chọn hai khoảng ngày độc lập cho OrderDate và ShipDate trong cùng visual.

### 11.2. Hai role-playing Date dimensions

Nếu người dùng cần chọn độc lập ngày đặt và ngày giao, có thể tạo hai bản sao dimension:

- `Order Date` nối active với `FactOrders[OrderDate]`.
- `Ship Date` nối active với `FactOrders[ShipDate]`.

Mỗi dimension có slicer riêng. Cả hai filter có thể cùng tác động lên FactOrders trong một measure, tạo giao cắt theo hai vai trò ngày.

Ví dụ, người dùng chọn đơn đặt trong tháng 1 và đơn giao trong tháng 2; fact chỉ giữ các đơn thỏa cả hai điều kiện.

Đây là lựa chọn phù hợp khi cần phân tích hai vai trò ngày độc lập trong cùng một trang. Đổi lại, model có thêm bảng Date và cần quản lý hai bộ cột ngày, slicer, sort order và định dạng.

### 11.3. Không tạo bản sao Date chỉ để tránh hiểu USERELATIONSHIP

Nếu báo cáo chỉ cần một slicer ngày chung và hai measure so sánh theo hai sự kiện, một Date dimension cùng relationship inactive thường đủ. Chỉ thêm role-playing dimension khi trải nghiệm phân tích cần hai bộ lọc ngày độc lập hoặc cần các vai trò ngày cùng hoạt động đồng thời.

## 12. Những giới hạn và lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chưa tạo relationship ShipDate nhưng đã gọi USERELATIONSHIP | Measure báo lỗi vì relationship được chỉ định không tồn tại | Tạo relationship inactive trong Model view |
| Chỉ có một relationship và không biết vai trò ngày đang active | Measure mặc định bị hiểu sai | Đặt tên measure theo OrderDate/ShipDate |
| Dùng sai cột trong USERELATIONSHIP | Kích hoạt nhầm đường quan hệ hoặc báo lỗi | Dùng đúng hai endpoint của relationship đã tạo |
| ShipDate chứa giờ, Date dimension chỉ có ngày | Nhiều dòng không khớp ngày | Chuẩn hóa cột ngày ở nguồn/Power Query |
| Date dimension không bao phủ ngày giao | Đơn giao ngoài phạm vi không xuất hiện theo ngày giao | Mở rộng lịch đến ngày giao lớn nhất và phạm vi dự kiến |
| Dùng FactOrders[ShipDate] trực tiếp làm slicer nhưng kỳ vọng Date dimension lọc theo ngày giao | Slicer không dùng đúng role-playing dimension | Dùng Date[Date] cùng measure USERELATIONSHIP hoặc tạo Ship Date dimension |
| So sánh tổng ngày đặt và ngày giao rồi kết luận mất doanh thu | Hai measure đang nhóm theo hai sự kiện khác nhau; đơn chưa giao có thể không xuất hiện ở ngày giao | Đối soát đơn chưa giao và ngày giao ngoài kỳ |
| Dùng measure ngày giao để trả lời cohort theo ngày đặt | Tập đơn bị lọc theo ngày giao thay vì tập đơn ban đầu | Thiết kế measure cohort riêng |
| Đếm COUNTROWS khi fact có nhiều dòng mỗi đơn | Đếm dòng hàng thay vì số đơn | Dùng DISTINCTCOUNT(OrderID) khi grain yêu cầu |
| Chọn hai Date dimension nhưng chỉ dùng một slicer | Người dùng không kiểm soát được vai trò ngày còn lại | Đặt nhãn và slicer độc lập rõ ràng |

## 13. Đối soát số liệu trước khi công bố

Với dữ liệu mẫu, kiểm tra các số liệu:

| Kiểm soát | Kết quả mong đợi |
|---|---:|
| Tổng Order Amount theo OrderDate | 650.000 VND |
| Tổng Sales by Ship Date | 500.000 VND |
| Unshipped Order Amount | 150.000 VND |
| Orders by Order Date | 5 |
| Orders by Ship Date | 4 |
| Unshipped Order Count | 1 |

Hai tổng tiền phải thỏa:

```text
650.000 = 500.000 + 150.000
```

Đẳng thức này đúng trong ví dụ vì mọi đơn hoặc đã có ShipDate hoặc thuộc nhóm chưa có ShipDate, và không có trạng thái khác như hủy đơn, hoàn tiền hay giao một phần.

Trong hệ thống thật, cần mở rộng đối soát nếu có:

- Đơn bị hủy trước khi giao.
- Đơn hoàn tiền hoặc trả hàng.
- Đơn giao một phần qua nhiều lần.
- ShipDate được cập nhật lại sau khi giao.
- Ngày đặt hoặc ngày giao được ghi theo múi giờ khác nhau.
- Giá trị doanh thu ghi nhận theo chính sách kế toán khác với ngày sự kiện logistics.

Không mặc định doanh thu kế toán phải ghi nhận theo ShipDate. Measure ngày giao trong bài chỉ phân tích giá trị đơn theo ngày giao để phục vụ vận hành; ngày ghi nhận doanh thu tài chính có thể là một vai trò ngày khác.

## 14. Bài thực hành độc lập: so sánh ngày đặt và ngày giao

**Tình huống giả định riêng:** nhóm BI có bảng FactOrders, một dòng cho mỗi đơn hàng. Cột OrderDate luôn có giá trị; ShipDate có thể blank nếu đơn chưa giao. NetAmountVnd là giá trị đơn. Model có một bảng Date duy nhất, relationship active tới OrderDate và inactive tới ShipDate.

### 14.1. Dữ liệu

| OrderID | OrderDate | ShipDate | NetAmountVnd |
|---|---|---|---:|
| O-101 | 10/03/2026 | 12/03/2026 | 300.000 |
| O-102 | 10/03/2026 | 15/03/2026 | 200.000 |
| O-103 | 11/03/2026 | BLANK | 150.000 |
| O-104 | 12/03/2026 | 12/03/2026 | 250.000 |
| O-105 | 14/03/2026 | 16/03/2026 | 100.000 |

### 14.2. Yêu cầu

1. Tạo hai relationship Date tới OrderDate và ShipDate; xác định quan hệ active/inactive.
2. Viết measure Order Amount.
3. Viết measure Sales by Order Date.
4. Viết measure Sales by Ship Date dùng USERELATIONSHIP.
5. Viết measure đếm đơn theo ngày giao.
6. Viết measure giá trị đơn chưa giao theo ngày đặt.
7. Lập bảng theo Date[Date] để so sánh doanh thu theo hai vai trò ngày.
8. Tính tổng doanh thu theo ngày đặt, tổng theo ngày giao và giá trị chưa giao.
9. Giải thích vì sao một slicer tháng 3 có thể cho hai tổng khác nhau.
10. Nêu thay đổi mô hình nếu người dùng cần lọc độc lập OrderDate và ShipDate.

### 14.3. Gợi ý tự đối chiếu

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng theo ngày đặt | 1.000.000 VND |
| Tổng theo ngày giao | 850.000 VND |
| Giá trị đơn chưa giao | 150.000 VND |
| Số đơn đặt | 5 |
| Số đơn đã có ngày giao | 4 |
| Số đơn chưa giao | 1 |

Theo ngày đặt:

| Ngày | Doanh thu |
|---|---:|
| 10/03/2026 | 500.000 |
| 11/03/2026 | 150.000 |
| 12/03/2026 | 250.000 |
| 14/03/2026 | 100.000 |

Theo ngày giao:

| Ngày | Doanh thu |
|---|---:|
| 12/03/2026 | 550.000 |
| 15/03/2026 | 200.000 |
| 16/03/2026 | 100.000 |

Đơn O-103 chưa có ngày giao nên 150.000 VND không nằm trong tổng theo ShipDate. Hai slicer ngày độc lập chỉ cần thiết nếu người dùng muốn đồng thời chọn một khoảng OrderDate và một khoảng ShipDate.

## 15. Checklist trước khi đưa measure vào báo cáo

- [ ] Grain của FactOrders đã rõ; biết một dòng là một đơn hay một dòng hàng.
- [ ] Bảng Date có một dòng cho mỗi ngày và bao phủ cả OrderDate lẫn ShipDate.
- [ ] Date[Date] là duy nhất, đúng kiểu Date và được đánh dấu Date table.
- [ ] Relationship Date → OrderDate là active.
- [ ] Relationship Date → ShipDate tồn tại và là inactive.
- [ ] Cả hai relationship dùng đúng cột và có cardinality 1:*.
- [ ] ShipDate không còn thành phần giờ nếu nối với Date-only key.
- [ ] Measure ngày đặt dùng relationship active theo đúng ý nghĩa.
- [ ] Measure ngày giao dùng USERELATIONSHIP với đúng hai cột endpoint.
- [ ] Slicer và trục thời gian dùng cột từ Date dimension.
- [ ] Đã thống kê đơn chưa giao và giá trị chưa giao riêng.
- [ ] Đã kiểm tra ngày giao nằm ngoài phạm vi Date dimension.
- [ ] Đã phân biệt phân tích theo ngày sự kiện với cohort theo ngày đặt.
- [ ] Nếu cần lọc hai vai trò ngày độc lập, đã cân nhắc role-playing Date dimensions.
- [ ] Tổng theo ngày đặt, ngày giao và chưa giao được đối soát với nguồn.
- [ ] Đã xem xét hủy đơn, giao một phần, hoàn trả và quy tắc ghi nhận doanh thu.

**Kết luận:** Dùng một Date dimension với relationship active cho OrderDate và inactive cho ShipDate giúp cùng một lịch phân tích được hai vai trò ngày. Measure dùng USERELATIONSHIP trong CALCULATE để chuyển đường truyền filter sang ngày giao. Hãy kiểm tra grain, kiểu dữ liệu ngày, phạm vi lịch và đơn chưa giao; đồng thời giải thích rõ rằng doanh thu theo ngày đặt và ngày giao là hai cách phân nhóm sự kiện khác nhau. Khi cần hai bộ lọc ngày độc lập, hãy cân nhắc hai role-playing Date dimensions.
