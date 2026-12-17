# Phát hiện đường lọc mơ hồ khi bật quan hệ hai chiều

## 1. Vì sao quan hệ hai chiều có thể làm mô hình mơ hồ?

Trong Power BI, quan hệ giữa các bảng quyết định cách bộ lọc truyền từ bảng này sang bảng khác. Với mô hình sao thông thường, bộ lọc thường đi từ bảng chiều (dimension) sang bảng sự kiện (fact) theo hướng một chiều. Cách tổ chức này giúp người dùng hiểu rõ một slicer đang tác động tới những dữ liệu nào.

Khi bật **Both** (lọc hai chiều), bộ lọc có thể truyền ngược từ fact về dimension và tiếp tục sang bảng khác. Nếu mô hình có nhiều fact table cùng liên kết với các dimension, việc bật Both trên nhiều quan hệ có thể tạo ra nhiều đường truyền bộ lọc giữa cùng hai bảng. Khi đó, Power BI có thể phát hiện **ambiguous filter paths** (đường lọc mơ hồ).

Một đường lọc mơ hồ xảy ra khi có từ hai đường quan hệ đang hoạt động có thể truyền bộ lọc giữa hai bảng theo những tuyến khác nhau. Bộ máy không thể coi đó là một tuyến duy nhất có ý nghĩa nghiệp vụ rõ ràng. Tùy cấu hình mô hình và truy vấn, Power BI có thể từ chối kích hoạt quan hệ gây mơ hồ hoặc báo lỗi khi xử lý truy vấn.

Vấn đề này không đơn thuần là sơ đồ có nhiều đường nối. Điều quan trọng là **các quan hệ đang hoạt động, hướng truyền bộ lọc và khả năng một bộ lọc đi qua nhiều tuyến**.

Bài thuộc chương **Mô hình dữ liệu Power BI** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích cách filter context truyền qua quan hệ trong Power BI.
2. Phân biệt quan hệ một chiều, hai chiều, active và inactive.
3. Nhận diện mô hình hình thoi (diamond) và vòng quan hệ có thể tạo nhiều đường lọc.
4. Phát hiện đường lọc mơ hồ trong Model view và khi kiểm tra DAX.
5. Phân biệt lỗi ambiguous path với lỗi cardinality, khóa trùng hoặc dữ liệu bị nhân dòng.
6. Thiết kế lại mô hình sao để giữ hướng lọc đơn giản.
7. Dùng USERELATIONSHIP hoặc CROSSFILTER trong measure khi cần một hành vi đặc biệt.
8. Biết khi nào cần bridge table, dimension theo vai trò hoặc bảng rời.
9. Kiểm tra lại kết quả measure, slicer và bảo mật sau khi thay đổi quan hệ.
10. Ghi lại quyết định mô hình và kiểm soát rủi ro trước khi phát hành báo cáo.

## 2. Cách Power BI truyền bộ lọc qua quan hệ

Một relationship nối các cột khóa giữa hai bảng. Ví dụ, DimCustomer[CustomerKey] nối với FactSales[CustomerKey]. Khi người dùng chọn một khách hàng trong slicer, filter context có thể truyền từ DimCustomer sang FactSales qua quan hệ đang hoạt động.

Trong mô hình sao:

- Dimension chứa danh sách thực thể như khách hàng, sản phẩm, ngày và cửa hàng.
- Fact chứa các sự kiện ở một grain xác định như dòng bán hàng hoặc lần phục vụ.
- Quan hệ thường là 1:* từ dimension tới fact.
- Hướng lọc thường là **Single**, từ phía 1 sang phía *.

Sơ đồ cơ bản:

~~~mermaid
flowchart TD
    D["DimDate"] --> F["FactSales"]
    C["DimCustomer"] --> F
    P["DimProduct"] --> F
    S["DimStore"] --> F
~~~

Các dimension lọc fact. Một lựa chọn ngày, khách hàng, sản phẩm hoặc cửa hàng có thể thu hẹp các dòng FactSales. Đây là hành vi dễ dự đoán và phù hợp với phần lớn báo cáo.

### 2.1. Single và Both

| Cross-filter direction | Ý nghĩa | Trường hợp thường gặp |
|---|---|---|
| **Single** | Bộ lọc truyền theo một hướng của quan hệ; trong mô hình sao thường từ dimension sang fact. | Cấu hình mặc định nên ưu tiên cho quan hệ 1:*. |
| **Both** | Bộ lọc có thể truyền theo cả hai hướng qua quan hệ. | Chỉ bật khi có nhu cầu nghiệp vụ rõ và đã kiểm tra toàn bộ đường đi. |

Both không làm dữ liệu vật lý bị nhân đôi. Nó thay đổi cách filter context lan qua mô hình. Một measure có thể trả kết quả khác khi dimension cũng bị lọc ngược từ fact.

### 2.2. Active và inactive

- **Active relationship**: được dùng tự động khi filter context truyền giữa hai bảng.
- **Inactive relationship**: không tự truyền bộ lọc trong truy vấn thông thường; có thể được kích hoạt trong một measure bằng USERELATIONSHIP khi phù hợp.

Một quan hệ inactive vẫn xuất hiện trên sơ đồ, nhưng không tạo cùng hành vi truyền lọc tự động như quan hệ active. Khi tìm đường mơ hồ, cần phân biệt rõ đường nào thực sự đang active.

### 2.3. Đường đi trực tiếp và đường đi gián tiếp

Hai bảng có thể không nối trực tiếp nhưng vẫn có đường truyền bộ lọc qua một hoặc nhiều bảng trung gian.

Ví dụ:

~~~text
DimDate -> FactSales -> DimCustomer
~~~

Đây là một đường từ DimDate đến DimCustomer nếu các quan hệ trên cho phép truyền lọc theo hướng đó.

Nếu đồng thời có:

~~~text
DimDate -> FactService -> DimCustomer
~~~

thì có hai đường từ DimDate đến DimCustomer. Khi các quan hệ tương ứng đều cho phép lọc hai chiều, mô hình có thể trở nên mơ hồ.

## 3. Ví dụ mô hình hình thoi với hai fact table

Một doanh nghiệp có hai quy trình:

- Bán hàng: FactSales lưu các giao dịch bán.
- Dịch vụ: FactService lưu các lượt hỗ trợ/chăm sóc khách hàng.

Cả hai fact table đều liên kết với DimDate và DimCustomer.

~~~mermaid
flowchart TB
    Date["DimDate"]
    Customer["DimCustomer"]
    Sales["FactSales"]
    Service["FactService"]

    Date <--> Sales
    Sales <--> Customer
    Date <--> Service
    Service <--> Customer
~~~

Có hai tuyến truyền lọc giữa DimDate và DimCustomer:

1. DimDate → FactSales → DimCustomer.
2. DimDate → FactService → DimCustomer.

Nếu các quan hệ được đặt Both để cho phép filter truyền từ fact về dimension, bộ lọc ngày có thể đi theo cả hai tuyến để tác động tới khách hàng. Power BI có thể xác định cấu hình này là ambiguous vì có nhiều đường active giữa cùng các bảng.

### 3.1. Vì sao người dùng muốn bật Both?

Một yêu cầu thường gặp là: chọn một sản phẩm, sau đó muốn danh sách khách hàng chỉ còn những người đã mua sản phẩm đó. Nếu quan hệ DimProduct → FactSales là Single, bộ lọc sản phẩm đi vào FactSales nhưng không truyền ngược về DimCustomer.

Người thiết kế có thể bật Both ở quan hệ FactSales–DimCustomer để cho phép lọc ngược. Cách này có thể đáp ứng yêu cầu trong một mô hình nhỏ, nhưng nếu FactSales và FactService cùng kết nối DimCustomer và DimDate, việc bật Both trên nhiều quan hệ sẽ tạo các tuyến vòng hoặc tuyến song song.

### 3.2. Câu hỏi nghiệp vụ phía sau đường lọc

Khi chọn một ngày, danh sách khách hàng cần hiển thị là:

- Khách hàng có giao dịch bán hàng trong ngày?
- Khách hàng có lượt dịch vụ trong ngày?
- Khách hàng có cả hoạt động bán hàng và dịch vụ?
- Khách hàng có ít nhất một trong hai hoạt động?

Đây là các định nghĩa khác nhau. Một cấu hình Both toàn mô hình không tự quyết định câu trả lời nghiệp vụ nào là đúng. Trước khi thay đổi relationship, hãy xác định kết quả người dùng thực sự cần.

## 4. Nhận diện các dấu hiệu của ambiguous filter path

Các dấu hiệu phổ biến:

- Power BI hiển thị thông báo có ambiguous paths giữa hai bảng khi tạo hoặc kích hoạt quan hệ.
- Một thay đổi Cross-filter direction sang Both không được chấp nhận vì tạo nhiều tuyến active.
- Một measure hoặc truy vấn gặp lỗi liên quan đến ambiguous path.
- Một slicer lọc một bảng theo nhiều tuyến khác nhau, tạo hành vi khó giải thích hoặc không đúng kỳ vọng.
- Mô hình có hình thoi hoặc vòng khép kín khi theo các mũi tên filter direction.
- Một fact table đang truyền lọc ngược qua dimension để tác động sang fact table khác.

Không phải mọi vòng trong sơ đồ đều chắc chắn gây lỗi; một số cấu hình có thể hợp lệ tùy active/inactive, hướng lọc và quan hệ. Cần kiểm tra **đường truyền filter thực tế**, không kết luận chỉ dựa vào hình dáng sơ đồ.

### 4.1. Thông báo lỗi thường gặp

Thông báo có thể nêu rằng tồn tại nhiều đường dẫn giữa hai bảng hoặc rằng quan hệ mới sẽ tạo ambiguous paths. Câu chữ thay đổi theo thao tác và phiên bản Power BI.

Khi gặp lỗi:

1. Ghi lại hai bảng được nêu trong thông báo.
2. Xác định quan hệ đang được tạo hoặc đổi hướng.
3. Trong Model view, lần theo mọi đường active nối hai bảng.
4. Kiểm tra từng mũi tên cross-filter direction.
5. Xác định quan hệ nào có thể trở lại dimension hoặc đi qua fact khác.
6. Chọn một tuyến nghiệp vụ có chủ đích hoặc thay đổi cách thiết kế measure/model.

### 4.2. Không nhầm với lỗi quan hệ khác

| Lỗi | Nguyên nhân | Dấu hiệu |
|---|---|---|
| **Ambiguous paths** | Nhiều đường truyền filter active giữa các bảng. | Thông báo về nhiều đường quan hệ hoặc filter context không rõ tuyến. |
| **Many-to-many/cardinality** | Khóa ở hai phía không duy nhất theo quan hệ mong muốn. | Không thể tạo quan hệ 1:* hoặc phải chọn cardinality khác. |
| **Duplicate key** | Dimension có nhiều dòng cho cùng một khóa. | Quan hệ 1:* không hợp lệ hoặc số liệu bị nhân khi join upstream. |
| **Inactive relationship** | Có quan hệ nhưng không được tự động sử dụng. | Bộ lọc không đi theo quan hệ đó cho đến khi measure kích hoạt. |
| **Circular dependency** | Một biểu thức/cột tính toán phụ thuộc vòng vào biểu thức khác. | Lỗi dependency khi tính toán model, không nhất thiết là ambiguous relationship path. |

## 5. Kiểm tra đường lọc trong Model view

Trong Power BI Desktop:

1. Chọn **Model view**.
2. Phóng to khu vực có các bảng liên quan.
3. Xác định hai bảng được nhắc trong lỗi hoặc hai bảng có hành vi lọc bất thường.
4. Lần theo tất cả quan hệ active nối chúng.
5. Đọc hướng mũi tên trên relationship line.
6. Mở **Manage relationships** để kiểm tra Active, Cardinality và Cross-filter direction.
7. Ghi lại đường đi bằng danh sách bảng trung gian.

Ví dụ bảng kiểm tra:

| Quan hệ | Cardinality | Active | Cross-filter |
|---|---|---|---|
| DimDate – FactSales | 1:* | Yes | Both |
| DimCustomer – FactSales | 1:* | Yes | Both |
| DimDate – FactService | 1:* | Yes | Both |
| DimCustomer – FactService | 1:* | Yes | Both |

Với cấu hình trên, có hai tuyến hai chiều giữa DimDate và DimCustomer. Đây là điểm cần xem xét trước khi bật hoặc giữ Both.

### 5.1. Vẽ bảng đường đi

Ghi mỗi tuyến thành một chuỗi:

| Tuyến | Đường đi | Có thể lọc ngược? |
|---|---|---|
| A | DimDate → FactSales → DimCustomer | Có, nếu cả hai relationship cho phép hướng đó. |
| B | DimDate → FactService → DimCustomer | Có, nếu cả hai relationship cho phép hướng đó. |

Nếu hai tuyến cùng active và cùng truyền được filter giữa cùng hai bảng, có nguy cơ ambiguous path.

### 5.2. Kiểm tra quan hệ inactive

Đường qua một quan hệ inactive không truyền filter tự động theo cách thông thường. Tuy nhiên, measure dùng USERELATIONSHIP có thể kích hoạt quan hệ đó trong phạm vi phép tính. Vì vậy khi kiểm tra measure, không chỉ nhìn trạng thái active trong sơ đồ; cần xem measure có chủ động thay đổi relationship behavior hay không.

## 6. Kiểm tra hành vi bằng measure và slicer

Model view giúp nhìn đường đi; kiểm tra bằng dữ liệu giúp xác minh tác động thực tế.

Giả sử có các bảng:

- DimDate[DateKey].
- DimCustomer[CustomerKey].
- FactSales[CustomerKey], FactSales[DateKey], FactSales[NetSalesVND].
- FactService[CustomerKey], FactService[DateKey], FactService[CaseID].

Tạo measure cơ bản:

~~~dax
Sales Amount =
SUM ( FactSales[NetSalesVND] )
~~~

~~~dax
Sales Customer Count =
DISTINCTCOUNT ( FactSales[CustomerKey] )
~~~

~~~dax
Service Case Count =
COUNTROWS ( FactService )
~~~

~~~dax
Service Customer Count =
DISTINCTCOUNT ( FactService[CustomerKey] )
~~~

Đặt slicer DimDate[DateKey], một visual đếm khách hàng và hai card measure. Quan sát:

- Sales Amount có thay đổi theo ngày không?
- Service Case Count có thay đổi theo ngày không?
- Customer list có bị lọc theo Sales, Service hay cả hai?
- Khi chọn một khách hàng, cả hai fact có bị lọc như mong đợi không?

Nếu mục tiêu là xem khách hàng có hoạt động ở cả hai quy trình, hãy định nghĩa rõ phép giao (intersection). Nếu mục tiêu là khách hàng có ít nhất một hoạt động, hãy định nghĩa phép hợp (union). Không để người dùng suy ra ngữ nghĩa từ một slicer hoạt động tình cờ.

### 6.1. Tạo measure chẩn đoán theo ngữ cảnh hiện tại

Có thể dùng các measure sau để quan sát số khách hàng đang còn trong từng fact theo filter context:

~~~dax
Sales Customers in Context =
DISTINCTCOUNT ( FactSales[CustomerKey] )
~~~

~~~dax
Service Customers in Context =
DISTINCTCOUNT ( FactService[CustomerKey] )
~~~

~~~dax
Customers in Current Dimension =
DISTINCTCOUNT ( DimCustomer[CustomerKey] )
~~~

So sánh các giá trị khi chọn ngày, sản phẩm và khách hàng. Nếu một bộ lọc chỉ nên tác động tới Sales nhưng lại làm Service thay đổi, hãy lần theo đường relationship và measure có dùng CROSSFILTER/USERELATIONSHIP hay không.

### 6.2. Tách kiểm tra model khỏi kiểm tra visual

Một visual có thể chịu ảnh hưởng của visual interaction, page filter, report filter hoặc DAX measure. Để xác định relationship path:

- Tạo trang thử nghiệm chỉ có một slicer và vài card measure.
- Tắt các visual interaction không cần thiết trong bài kiểm tra.
- Kiểm tra measure đơn giản trước measure phức tạp.
- Dùng cùng một bộ lọc và ghi lại kết quả trước/sau thay đổi relationship.
- Thử các tổ hợp slicer độc lập và đồng thời.

Đừng quy mọi thay đổi visual cho ambiguous path; hãy loại trừ filter từ trang, visual interaction và logic DAX trước.

## 7. Giải pháp ưu tiên: giữ quan hệ một chiều trong mô hình sao

Trong phần lớn mô hình BI, giải pháp bền vững là để dimension lọc fact theo một chiều.

~~~mermaid
flowchart TD
    Date["DimDate"] --> Sales["FactSales"]
    Customer["DimCustomer"] --> Sales
    Product["DimProduct"] --> Sales
    Store["DimStore"] --> Sales

    Date --> Service["FactService"]
    Customer --> Service
    Store --> Service
~~~

Mỗi dimension dùng chung (conformed dimension) lọc các fact liên quan. Bộ lọc không tự đi từ FactSales ngược về DimCustomer rồi sang FactService.

### 7.1. Vì sao star schema giảm rủi ro?

- Dimension ở phía 1 có khóa duy nhất.
- Fact ở phía nhiều lưu sự kiện theo grain xác định.
- Quan hệ có hướng rõ ràng từ dimension tới fact.
- Các fact table không cần lọc trực tiếp lẫn nhau.
- Measure có thể tổng hợp từng fact theo cùng dimension mà không tạo đường vòng.

Nếu muốn hiển thị danh sách khách hàng có doanh số, có thể xây measure hoặc visual dựa trên FactSales; không nhất thiết phải bật Both cho toàn relationship để filter truyền ngược về dimension.

### 7.2. Không nối fact table trực tiếp chỉ để truyền filter

Ví dụ FactSales nối FactBudget theo StoreCode và MonthKey thường không phải thiết kế tốt. Hai fact có thể có grain khác nhau, khóa không duy nhất và quan hệ nhiều-nhiều. Dùng DimStore và DimDate chung để lọc cả hai fact; định nghĩa measure riêng cho Sales và Budget.

## 8. Khi cần lọc ngược: chọn giải pháp theo phạm vi

Không phải mọi trường hợp dùng Both đều sai. Một số yêu cầu nghiệp vụ thực sự cần filter truyền ngược, ví dụ slicer sản phẩm chỉ hiển thị nhóm khách hàng có giao dịch. Nhưng nên giới hạn hành vi ở nơi cần thiết.

Các lựa chọn:

1. Giữ Single trong model và viết measure có CROSSFILTER cho một phép tính.
2. Dùng USERELATIONSHIP cho một quan hệ thay thế đang inactive.
3. Thiết kế bridge table để mô hình hóa quan hệ nhiều-nhiều có kiểm soát.
4. Dùng dimension theo vai trò khi hai ngữ cảnh cần lọc độc lập.
5. Dùng bảng rời và TREATAS khi cần chuyển filter trong một measure cụ thể.

Không chọn Both như giải pháp đầu tiên chỉ vì một slicer chưa lọc được danh sách mong muốn.

## 9. Dùng CROSSFILTER để thay hướng lọc trong một measure

CROSSFILTER thay đổi hướng lọc của một relationship trong phạm vi phép tính CALCULATE. Đây là lựa chọn khi một measure cụ thể cần hành vi lọc ngược, nhưng phần còn lại của mô hình vẫn nên giữ Single.

Ví dụ đếm khách hàng có doanh số trong ngữ cảnh hiện tại:

~~~dax
Customers With Sales =
CALCULATE (
    DISTINCTCOUNT ( DimCustomer[CustomerKey] ),
    CROSSFILTER (
        DimCustomer[CustomerKey],
        FactSales[CustomerKey],
        BOTH
    )
)
~~~

Measure này yêu cầu quan hệ giữa DimCustomer và FactSales truyền filter hai chiều trong phép tính. Nó không biến toàn bộ relationship thành Both cho mọi visual.

### 9.1. Khi dùng CROSSFILTER

- Dùng trong CALCULATE/CALCULATETABLE.
- Tham chiếu hai cột ở hai đầu của một relationship hiện có.
- Chọn hướng phù hợp như BOTH, ONEWAY hoặc NONE theo yêu cầu.
- Kiểm tra measure khi có các dimension/fact khác cùng tham gia filter context.
- Không dùng để che business key hoặc cardinality sai.

CROSSFILTER không tự giải quyết mọi ambiguity. Nếu measure đồng thời tạo nhiều tuyến lọc, cần thiết kế lại phạm vi hoặc mô hình.

## 10. Dùng USERELATIONSHIP cho quan hệ thay thế

Một ví dụ phổ biến là FactSales có hai ngày:

- OrderDateKey: ngày đặt hàng.
- ShipDateKey: ngày giao hàng.

DimDate có thể có một quan hệ active tới OrderDateKey và một quan hệ inactive tới ShipDateKey.

~~~mermaid
flowchart LR
    Date["DimDate"] -->|"Active"| Order["FactSales.OrderDateKey"]
    Date -.->|"Inactive"| Ship["FactSales.ShipDateKey"]
~~~

Measure doanh thu theo ngày đặt hàng:

~~~dax
Sales by Order Date =
SUM ( FactSales[NetSalesVND] )
~~~

Measure doanh thu theo ngày giao hàng:

~~~dax
Sales by Ship Date =
CALCULATE (
    SUM ( FactSales[NetSalesVND] ),
    USERELATIONSHIP (
        DimDate[DateKey],
        FactSales[ShipDateKey]
    )
)
~~~

USERELATIONSHIP kích hoạt quan hệ đã tồn tại trong phạm vi measure. Nó không tự tạo relationship mới và không phải công cụ chung để giải quyết diamond path giữa hai fact table.

### 10.1. Khi nào nên tạo hai date dimension theo vai trò?

Nếu người dùng cần đồng thời lọc Order Date và Ship Date bằng hai slicer độc lập, có thể tạo hai dimension:

- DimOrderDate → FactSales[OrderDateKey].
- DimShipDate → FactSales[ShipDateKey].

Cách này giúp ngữ nghĩa slicer rõ ràng và tránh phụ thuộc vào việc bật/tắt một relationship trong measure.

## 11. Dùng bridge table cho quan hệ nhiều-nhiều

Một số tình huống thực sự là nhiều-nhiều, ví dụ một khách hàng có thể thuộc nhiều nhóm khách hàng và một nhóm có nhiều khách hàng. Thay vì nối trực tiếp hai dimension bằng Both, tạo bridge:

~~~mermaid
flowchart LR
    Group["DimCustomerGroup"] --> Bridge["BridgeCustomerGroup"]
    Customer["DimCustomer"] --> Bridge
    Customer --> Sales["FactSales"]
    Date["DimDate"] --> Sales
~~~

Bridge chứa các cặp khóa hợp lệ, ví dụ CustomerKey và GroupKey. Quan hệ từ dimension tới bridge có thể dùng hướng một chiều theo thiết kế; bridge cần có grain và quy tắc phân bổ rõ.

### 11.1. Tránh đếm trùng trong bridge

Nếu một khách hàng thuộc nhiều nhóm, tổng số khách hàng theo từng nhóm có thể cộng lại lớn hơn số khách hàng duy nhất toàn doanh nghiệp. Đây không nhất thiết là lỗi; đó là hệ quả của membership nhiều-nhiều.

Nếu doanh nghiệp cần phân bổ doanh thu theo nhóm, cần xác định allocation weight sao cho tổng trọng số theo khách hàng bằng 1 hoặc theo quy tắc được phê duyệt. Không nhân doanh thu đầy đủ vào mọi nhóm rồi cộng tổng các nhóm như thể các nhóm loại trừ lẫn nhau.

## 12. Dùng TREATAS khi cần chuyển filter có chủ đích

Một bảng slicer rời (disconnected table) không có relationship với model. Có thể dùng TREATAS trong measure để áp giá trị chọn từ bảng rời lên một cột đích.

Ví dụ bảng rời **SelectedProduct** chứa ProductCode:

~~~dax
Sales for Selected Products =
CALCULATE (
    [Sales Amount],
    TREATAS (
        VALUES ( SelectedProduct[ProductCode] ),
        DimProduct[ProductCode]
    )
)
~~~

Measure chuyển các giá trị đang chọn từ SelectedProduct[ProductCode] thành filter trên DimProduct[ProductCode]. Từ đó quan hệ Single DimProduct → FactSales tiếp tục truyền filter.

TREATAS hữu ích khi muốn kiểm soát filter ở cấp measure mà không thêm relationship toàn cục. Tuy nhiên, phải kiểm tra kiểu dữ liệu, giá trị không khớp và ngữ nghĩa của bảng rời. Không dùng TREATAS để che một mô hình khóa không nhất quán.

## 13. Vì sao không nên bật Both trên mọi quan hệ?

Bật Both rộng rãi có thể dẫn đến:

- Nhiều đường lọc active giữa các bảng.
- Khó giải thích tại sao một slicer tác động tới visual khác.
- Measure thay đổi khi thêm một relationship mới.
- Các fact table lọc lẫn nhau ngoài ý muốn.
- Khó kiểm thử và duy trì mô hình khi thêm dimension/fact.
- Có thể làm truy vấn phức tạp hơn và ảnh hưởng hiệu năng.
- Cần kiểm tra kỹ hành vi bảo mật ở các quan hệ có cross-filter hai chiều.

Một mô hình nhỏ có thể chưa bộc lộ vấn đề. Khi thêm FactReturns, FactBudget hoặc FactService, những đường mới có thể tạo diamond path mà trước đó chưa có.

### 13.1. Tác động tới Row-Level Security

Nếu dùng Row-Level Security (RLS), phải kiểm tra cách security filter truyền qua mô hình. Cross-filter direction và tùy chọn **Apply security filter in both directions** có vai trò khác nhau; không mặc định rằng bật Both cho quan hệ là đủ để tạo đúng phạm vi bảo mật.

Kiểm tra bằng **View as** cho từng role và từng loại người dùng. Đảm bảo người dùng không nhìn thấy fact/dimension ngoài phạm vi được cấp. Việc measure trả số đúng cho admin không chứng minh RLS đúng cho người xem.

## 14. Quy trình xử lý khi Power BI báo ambiguous paths

Thực hiện theo thứ tự:

1. **Lưu bản sao PBIX** trước khi thay đổi quan hệ của mô hình đang dùng.
2. Đọc thông báo lỗi và ghi hai bảng hoặc relationship liên quan.
3. Mở Model view, tìm tất cả active paths giữa các bảng đó.
4. Liệt kê từng relationship: cardinality, active/inactive, direction.
5. Vẽ các tuyến filter có thể đi qua bảng trung gian.
6. Xác định yêu cầu nghiệp vụ: filter cần truyền từ đâu tới đâu và để trả lời câu hỏi nào.
7. Chuyển những relationship không cần lọc ngược về Single.
8. Nếu chỉ một measure cần hành vi đặc biệt, cân nhắc CROSSFILTER hoặc USERELATIONSHIP.
9. Nếu là quan hệ nhiều-nhiều thực sự, thiết kế bridge và xác định grain.
10. Kiểm tra lại measure, slicer, visual interactions và RLS.
11. Đối chiếu số liệu trước/sau bằng bộ dữ liệu kiểm thử.
12. Ghi lại quyết định và cập nhật tài liệu mô hình.

Không thay đổi đồng thời nhiều relationship rồi chỉ kiểm tra một visual. Thay từng nhóm có kiểm soát để xác định thay đổi nào làm filter behavior khác đi.

## 15. Ví dụ thực hành: sửa mô hình bán hàng và dịch vụ

Một doanh nghiệp có bốn bảng:

**DimDate**

| DateKey | Date |
|---:|---|
| 20261201 | 2026-12-01 |
| 20261202 | 2026-12-02 |
| 20261203 | 2026-12-03 |

**DimCustomer**

| CustomerKey | CustomerName |
|---:|---|
| 101 | An |
| 102 | Bình |
| 103 | Chi |
| 104 | Dũng |

**FactSales**

| DateKey | CustomerKey | NetSalesVND |
|---:|---:|---:|
| 20261201 | 101 | 1.000.000 |
| 20261201 | 102 | 500.000 |
| 20261202 | 101 | 700.000 |
| 20261203 | 103 | 300.000 |

**FactService**

| DateKey | CustomerKey | CaseID |
|---:|---:|---|
| 20261201 | 103 | C001 |
| 20261202 | 102 | C002 |
| 20261202 | 104 | C003 |
| 20261203 | 101 | C004 |

### 15.1. Cấu hình gây rủi ro

Nếu cả bốn quan hệ Date/Customer tới hai fact đều là Both, có hai đường từ DimDate tới DimCustomer:

- Qua FactSales.
- Qua FactService.

Một slicer ngày có thể lọc khách hàng qua hai quy trình khác nhau. Mô hình không có định nghĩa rõ rằng danh sách khách hàng là theo Sales, Service, union hay intersection.

### 15.2. Cấu hình khuyến nghị

Đặt các quan hệ:

- DimDate (1) → FactSales (*), Single.
- DimCustomer (1) → FactSales (*), Single.
- DimDate (1) → FactService (*), Single.
- DimCustomer (1) → FactService (*), Single.

Khi chọn ngày, cả hai fact được lọc theo ngày. Không cần lọc ngược từ fact này qua dimension rồi sang fact kia.

### 15.3. Measure minh họa

~~~dax
Sales Amount =
SUM ( FactSales[NetSalesVND] )
~~~

~~~dax
Service Cases =
COUNTROWS ( FactService )
~~~

~~~dax
Customers with Sales =
DISTINCTCOUNT ( FactSales[CustomerKey] )
~~~

~~~dax
Customers with Service =
DISTINCTCOUNT ( FactService[CustomerKey] )
~~~

Khi chọn ngày 2026-12-01:

- Sales Amount = 1.500.000 VND.
- Service Cases = 1.
- Customers with Sales = 2.
- Customers with Service = 1.

Khách hàng có hoạt động bán hàng là An và Bình. Khách hàng có hoạt động dịch vụ là Chi. Nếu cần danh sách khách hàng có hoạt động ở cả hai quy trình, đó là phép giao rỗng trong ngày này; nếu cần danh sách có ít nhất một hoạt động, đó là tập An, Bình và Chi. Đây là logic nghiệp vụ cần được định nghĩa bằng measure hoặc bảng phân tích, không nên phó mặc cho Both toàn mô hình.

## 16. Checklist review trước khi bật Both

- [ ] Đã xác định câu hỏi nghiệp vụ cần lọc ngược.
- [ ] Đã xác định rõ bảng nguồn filter và bảng đích cần nhận filter.
- [ ] Đã kiểm tra tất cả active paths giữa các bảng.
- [ ] Đã kiểm tra đường đi qua các fact table khác.
- [ ] Đã xác minh cardinality và tính duy nhất của khóa ở phía 1.
- [ ] Đã kiểm tra quan hệ active và inactive.
- [ ] Đã cân nhắc giữ Single và dùng CROSSFILTER ở measure.
- [ ] Đã cân nhắc USERELATIONSHIP cho quan hệ thay thế.
- [ ] Đã cân nhắc bridge hoặc dimension theo vai trò.
- [ ] Đã thử các tổ hợp slicer riêng lẻ và đồng thời.
- [ ] Đã kiểm tra measure và visual interactions.
- [ ] Đã kiểm tra RLS bằng View as.
- [ ] Đã so sánh kết quả trước/sau thay đổi bằng số liệu kiểm thử.
- [ ] Đã đánh giá hiệu năng và khả năng bảo trì.
- [ ] Đã ghi lại lý do, phạm vi và người phê duyệt thay đổi.

## 17. Bài tập độc lập: phát hiện đường lọc mơ hồ

Một mô hình Power BI có:

- DimDate.
- DimCustomer.
- FactSales.
- FactService.

Bốn quan hệ đều active và cardinality 1:*:

1. DimDate → FactSales.
2. DimCustomer → FactSales.
3. DimDate → FactService.
4. DimCustomer → FactService.

Nhóm BI đổi Cross-filter direction của cả bốn quan hệ thành Both để slicer có thể lọc ngược từ fact về dimension.

### 17.1. Yêu cầu

1. Liệt kê hai đường lọc giữa DimDate và DimCustomer.
2. Giải thích vì sao bật Both trên nhiều quan hệ có thể tạo ambiguous paths.
3. Nêu cấu hình relationship nên ưu tiên cho mô hình sao.
4. Giải thích vì sao Both không làm dữ liệu fact bị nhân đôi về mặt vật lý.
5. Viết measure đếm số khách hàng có doanh số.
6. Nêu cách xử lý nếu chỉ một measure cần filter truyền ngược.
7. Giải thích khi nào USERELATIONSHIP phù hợp.
8. Nêu ba kiểm tra cần làm với RLS sau khi thay đổi relationship.
9. Với ngày 2026-12-01 trong dữ liệu ví dụ, tính Sales Amount, Service Cases, Customers with Sales và Customers with Service.

### 17.2. Đáp án tự đối chiếu

**1. Hai đường lọc:**

- DimDate → FactSales → DimCustomer.
- DimDate → FactService → DimCustomer.

**2. Lý do ambiguous:** Khi các quan hệ đều cho phép truyền filter hai chiều, bộ lọc ngày có thể đi tới khách hàng theo cả đường Sales và đường Service. Có nhiều tuyến active để truyền filter giữa cùng hai bảng, làm ngữ nghĩa lọc không còn duy nhất.

**3. Cấu hình ưu tiên:** Giữ các quan hệ dimension-to-fact ở hướng Single. DimDate và DimCustomer lọc từng fact độc lập.

**4. Không nhân dữ liệu vật lý:** Both thay đổi filter propagation trong model. Nó không thêm bản sao của dòng FactSales hoặc FactService vào bảng.

**5. Measure:**

~~~dax
Customers with Sales =
DISTINCTCOUNT ( FactSales[CustomerKey] )
~~~

Measure đếm khách hàng duy nhất có dòng bán hàng trong filter context hiện tại.

**6. Filter ngược cho một measure:** Giữ relationship Single trong model và dùng CROSSFILTER trong CALCULATE cho measure cụ thể, sau khi xác minh không tạo thêm đường mơ hồ.

**7. USERELATIONSHIP:** Dùng khi model có một relationship inactive đã tồn tại, ví dụ cùng DimDate nối tới OrderDateKey active và ShipDateKey inactive; measure cần tính theo ngày giao hàng thì kích hoạt quan hệ ShipDateKey.

**8. Kiểm tra RLS:** Dùng View as cho từng role; xác minh phạm vi khách hàng/cửa hàng; kiểm tra các bảng fact liên quan không bị lộ qua đường lọc ngược ngoài ý muốn.

**9. Kết quả ngày 2026-12-01:**

- Sales Amount = 1.000.000 + 500.000 = **1.500.000 VND**.
- Service Cases = **1**.
- Customers with Sales = **2** (An, Bình).
- Customers with Service = **1** (Chi).

## 18. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft hiện hành khi thiết kế mô hình:

1. [Bi-directional relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-bidirectional-filtering) — hướng dẫn sử dụng quan hệ hai chiều và các rủi ro.
2. [Active vs inactive relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-active-inactive) — cách chọn quan hệ active/inactive.
3. [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema) — mô hình sao và vai trò dimension/fact.
4. [CROSSFILTER function](https://learn.microsoft.com/dax/crossfilter-function-dax) — thay đổi hướng lọc trong biểu thức DAX.
5. [USERELATIONSHIP function](https://learn.microsoft.com/dax/userelationship-function-dax) — kích hoạt quan hệ inactive trong phép tính.
6. [TREATAS function](https://learn.microsoft.com/dax/treatas-function-dax) — áp tập giá trị làm filter cho cột đích.
7. [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many) — thiết kế và kiểm soát quan hệ nhiều-nhiều.

**Ghi nhớ:** Khi bật Both, hãy kiểm tra mọi tuyến filter active chứ không chỉ quan hệ vừa sửa. Nếu một bộ lọc có thể đi từ bảng nguồn tới bảng đích qua hai fact table hoặc nhiều tuyến khác nhau, hãy xác định lại ngữ nghĩa nghiệp vụ và ưu tiên mô hình sao với hướng Single. Dùng CROSSFILTER, USERELATIONSHIP, bridge hoặc TREATAS trong phạm vi có chủ đích khi thật sự cần. Một mô hình tốt phải giúp người dùng hiểu vì sao slicer làm thay đổi số liệu và cho phép kiểm tra được kết quả đó.
