# Quan sát chuyển đổi ngữ cảnh khi tính measure trong hàm lặp

Trong DAX, hàm lặp như SUMX hoặc AVERAGEX tạo **row context** để lần lượt xử lý từng dòng của bảng đầu vào. Row context cho biết biểu thức đang đứng ở dòng nào, nhưng tự nó không lọc các dòng của bảng fact trong mô hình. Đây là điểm dễ gây nhầm khi tính một measure bên trong hàm lặp.

Khi biểu thức của iterator gọi một **measure**, DAX tự áp dụng cơ chế tương đương CALCULATE cho lần đánh giá measure đó. CALCULATE chuyển row context hiện hành thành filter context. Quá trình này được gọi là **context transition**. Nhờ vậy, measure được tính theo khách hàng, sản phẩm hoặc nhóm đang được lặp qua, thay vì trả lại cùng một tổng cho mọi vòng lặp.

Bài này quan sát trực tiếp sự khác biệt bằng một mô hình bán hàng nhỏ. Ta sẽ so sánh measure được gọi trong SUMX, biểu thức SUM trực tiếp không có CALCULATE, và phiên bản dùng CALCULATE tường minh. Kết quả cho thấy vì sao một công thức có vẻ hợp lý vẫn có thể nhân lặp tổng doanh thu, và cách kiểm tra để phát hiện lỗi đó.

Trong module **BUSINESS_INTELLIGENCE**, DAX phải hỗ trợ chỉ số nhất quán và có thể giải thích. Hiểu context transition giúp người xây dựng mô hình đọc đúng measure, thiết kế phép tính theo từng nhóm và tránh sai lệch khi dùng iterator trong báo cáo quản trị.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt row context và filter context.
2. Giải thích vì sao SUMX và AVERAGEX tạo row context.
3. Nhận biết measure reference trong iterator kích hoạt context transition ngầm.
4. Phân biệt measure reference với biểu thức tổng hợp trực tiếp như SUM trong cùng row context.
5. Viết phiên bản dùng CALCULATE tường minh để quan sát context transition.
6. Dự đoán kết quả đúng và sai của SUMX khi lặp qua khách hàng.
7. Dùng AVERAGEX để tính doanh thu trung bình trên mỗi khách hàng và phân biệt với trung bình mỗi giao dịch.
8. Hiểu vai trò của relationship trong việc truyền filter từ dimension sang fact.
9. Kiểm tra tác động của filter context bên ngoài và biến VAR khi đặt trong hay ngoài iterator.
10. Chọn iterator phù hợp và kiểm soát chi phí khi số dòng lặp lớn.

## 1. Hai loại ngữ cảnh cần phân biệt

### 1.1. Row context

Row context là ngữ cảnh của dòng hiện hành. Nó xuất hiện trong:

- Calculated column khi DAX tính từng dòng của bảng.
- Hàm lặp như SUMX, AVERAGEX, FILTER, ADDCOLUMNS và các iterator khác.
- Một số hàm tạo bảng hoặc xử lý từng dòng.

Ví dụ, SUMX lặp qua bảng khách hàng. Ở vòng đầu, row context chứa khách hàng C01; vòng tiếp theo là C02; sau đó là C03.

Row context cho phép biểu thức đọc giá trị của dòng hiện hành, chẳng hạn DimCustomer[CustomerKey]. Nhưng điều đó **không tự động lọc FactSales** theo khách hàng hiện hành.

### 1.2. Filter context

Filter context là tập điều kiện đang giới hạn các dòng được phép tham gia phép tính. Nó có thể đến từ:

- Slicer và filter của report.
- Hàng và cột của Matrix.
- Trục và tương tác giữa các visual.
- Bộ lọc được tạo bởi CALCULATE.
- Context transition từ row context.

Measure tổng doanh thu:

~~~dax
Sales Amount =
SUM ( FactSales[NetAmountVND] )
~~~

Measure này cộng các dòng FactSales đang nhìn thấy trong filter context hiện tại.

Nếu filter context giới hạn CustomerKey = C01, measure trả doanh thu của C01. Nếu không có bộ lọc khách hàng, measure trả tổng doanh thu của tất cả khách hàng đang nằm trong các bộ lọc khác.

### 1.3. So sánh trực quan

| Đặc điểm | Row context | Filter context |
|---|---|---|
| Câu hỏi trả lời | Đang xử lý dòng nào? | Những dòng nào được phép tham gia tính toán? |
| Nơi thường xuất hiện | Calculated column, iterator | Visual, slicer, CALCULATE |
| Tác động trực tiếp lên bảng fact | Không tự lọc fact chỉ vì đang đứng ở một dòng dimension | Có giới hạn tập dòng được tính |
| Chuyển đổi | CALCULATE hoặc measure reference trong row context | Được tạo/điều chỉnh bởi filter và CALCULATE |

Không nên hiểu row context là một bộ lọc. Row context có thể cung cấp giá trị của dòng hiện hành cho biểu thức; context transition mới chuyển thông tin dòng đó thành filter context.

## 2. Mô hình dữ liệu thực hành

### 2.1. Cấu trúc mô hình

Bài dùng mô hình sao gồm:

- DimCustomer: một dòng cho mỗi khách hàng.
- FactSales: một dòng cho mỗi giao dịch bán hàng.

Relationship:

~~~text
DimCustomer[CustomerKey]  (1) -------- (*)  FactSales[CustomerKey]
                         active
                         single direction
~~~

Relationship phải đang active và truyền filter từ DimCustomer sang FactSales. Nếu relationship không tồn tại, không active hoặc không truyền filter theo hướng cần thiết, context transition trên DimCustomer không tự tạo được kết quả lọc FactSales như ví dụ.

### 2.2. Tạo bảng DimCustomer

Trong Power BI Desktop, chọn Modeling → New table:

~~~dax
DimCustomer =
DATATABLE (
    "CustomerKey", STRING,
    "CustomerName", STRING,
    {
        { "C01", "An" },
        { "C02", "Bình" },
        { "C03", "Chi" }
    }
)
~~~

CustomerKey là khóa duy nhất trong dimension.

### 2.3. Tạo bảng FactSales

Chọn Modeling → New table:

~~~dax
FactSales =
DATATABLE (
    "TxnID", STRING,
    "CustomerKey", STRING,
    "NetAmountVND", INTEGER,
    {
        { "T001", "C01", 100000 },
        { "T002", "C01", 150000 },
        { "T003", "C02", 200000 },
        { "T004", "C02", 50000 },
        { "T005", "C03", 300000 }
    }
)
~~~

Grain của FactSales là một dòng cho một TxnID. Trong bài, mỗi giao dịch thuộc đúng một CustomerKey.

### 2.4. Tạo relationship

Trong Model view:

1. Kéo DimCustomer[CustomerKey] sang FactSales[CustomerKey].
2. Xác nhận cardinality là One-to-many (1:*).
3. Xác nhận DimCustomer ở phía 1, FactSales ở phía *.
4. Đặt relationship là Active.
5. Dùng hướng lọc một chiều từ DimCustomer sang FactSales.
6. Kiểm tra CustomerKey không trùng và không rỗng ở DimCustomer.

### 2.5. Đối soát dữ liệu đầu vào

| Khách hàng | Giao dịch | Doanh thu |
|---|---:|---:|
| C01 – An | 2 | **250.000 VND** |
| C02 – Bình | 2 | **250.000 VND** |
| C03 – Chi | 1 | **300.000 VND** |
| **Tổng** | **5** | **800.000 VND** |

Tổng doanh thu 800.000 VND sẽ là mốc đối soát cho các công thức tiếp theo.

## 3. Measure cơ sở và phép tính trực tiếp

### 3.1. Tạo measure Sales Amount

~~~dax
Sales Amount =
SUM ( FactSales[NetAmountVND] )
~~~

Khi đặt measure này trong Card không có filter khách hàng, kết quả là 800.000 VND.

Khi đặt CustomerName vào Rows của Matrix và Sales Amount vào Values, filter context của từng hàng khách hàng sẽ giới hạn FactSales. Matrix hiển thị:

| CustomerName | Sales Amount |
|---|---:|
| An | **250.000** |
| Bình | **250.000** |
| Chi | **300.000** |
| **Total** | **800.000** |

Ở Matrix, visual tạo filter context cho mỗi hàng. Đây là cách measure được tính theo từng khách hàng mà không cần viết SUMX.

### 3.2. Tạo measure đếm khách hàng

~~~dax
Customer Count =
DISTINCTCOUNT ( DimCustomer[CustomerKey] )
~~~

Trong filter context hiện tại, measure trả số khách hàng duy nhất đang được nhìn thấy. Không nhầm số khách hàng với số giao dịch trong FactSales.

### 3.3. Tổng trực tiếp không cần iterator

Nếu mục tiêu chỉ là tổng doanh thu trong filter context hiện tại, dùng:

measure [Sales Amount] đã tạo ở mục 3.1. Không tạo một measure thứ hai cùng tên.

Không cần bọc SUM trong SUMX nếu không có yêu cầu tính một biểu thức riêng cho từng dòng hoặc từng nhóm. Iterator hữu ích khi phải đánh giá biểu thức theo từng dòng rồi cộng, lấy trung bình, tìm min/max hoặc thực hiện phép tính phức tạp hơn.

## 4. Iterator tạo row context như thế nào?

### 4.1. SUMX

Cú pháp:

~~~dax
SUMX (
    <table>,
    <expression>
)
~~~

SUMX:

1. Đánh giá biểu thức table để tạo tập dòng sẽ lặp.
2. Tạo row context cho từng dòng trong tập đó.
3. Đánh giá expression trong row context hiện hành.
4. Cộng các giá trị expression trả về.
5. Bỏ qua giá trị BLANK trong phép cộng theo quy tắc của SUMX.

Trong ví dụ:

~~~dax
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    ...
)
~~~

VALUES trả danh sách CustomerKey duy nhất trong filter context hiện hành. Với dữ liệu mẫu và không có bộ lọc bên ngoài, danh sách gồm C01, C02 và C03.

SUMX lần lượt tạo row context cho từng khóa. Nhưng row context đó chưa tự biến thành filter context trên FactSales.

### 4.2. AVERAGEX

AVERAGEX có cấu trúc tương tự nhưng tính trung bình các kết quả expression:

~~~dax
AVERAGEX (
    <table>,
    <expression>
)
~~~

Ví dụ:

~~~dax
Average Sales per Customer =
AVERAGEX (
    VALUES ( DimCustomer[CustomerKey] ),
    [Sales Amount]
)
~~~

Biểu thức được đánh giá cho từng khách hàng rồi lấy trung bình các kết quả không BLANK. Với dữ liệu mẫu:

\[
(250.000 + 250.000 + 300.000) / 3
= 266.666,67
\]

Đây là doanh thu trung bình trên mỗi khách hàng có trong tập VALUES, không phải giá trị giao dịch trung bình.

## 5. Measure reference trong iterator tạo context transition ngầm

### 5.1. Công thức cần quan sát

~~~dax
Sales by Customer =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    [Sales Amount]
)
~~~

Biểu thức bên trong SUMX gọi measure [Sales Amount]. Khi DAX đánh giá measure trong row context hiện hành, measure reference được xử lý tương đương với một lời gọi CALCULATE ngầm.

Có thể hình dung cách viết tương đương về mặt ngữ nghĩa:

~~~dax
Sales by Customer Explicit =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    CALCULATE ( [Sales Amount] )
)
~~~

Hoặc mở rộng measure cơ sở:

~~~dax
Sales by Customer Explicit Sum =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    CALCULATE (
        SUM ( FactSales[NetAmountVND] )
    )
)
~~~

CALCULATE chuyển row context của CustomerKey hiện hành thành filter context. Filter này truyền qua relationship active từ DimCustomer sang FactSales.

### 5.2. Theo dõi từng vòng lặp

Với dữ liệu mẫu:

| Vòng lặp | Row context | Filter context sau chuyển đổi | [Sales Amount] |
|---|---|---|---:|
| 1 | CustomerKey = C01 | DimCustomer[CustomerKey] = C01 | **250.000** |
| 2 | CustomerKey = C02 | DimCustomer[CustomerKey] = C02 | **250.000** |
| 3 | CustomerKey = C03 | DimCustomer[CustomerKey] = C03 | **300.000** |

SUMX cộng ba kết quả:

\[
250.000 + 250.000 + 300.000 = 800.000
\]

Kết quả bằng tổng Sales Amount của toàn bộ tập khách hàng trong ví dụ vì mỗi giao dịch thuộc đúng một khách hàng và các khóa dimension đầy đủ, duy nhất.

### 5.3. Tại sao measure reference tự kích hoạt?

Measure là biểu thức được đánh giá trong filter context. Khi gọi measure trong row context, DAX phải chuyển thông tin dòng hiện hành thành filter context để measure có thể được tính theo dòng/nhóm đó.

Vì vậy, measure reference trong iterator có hành vi context transition ngầm. Người viết không cần thêm CALCULATE chỉ để kích hoạt chuyển đổi này.

Đây là khác biệt quan trọng giữa:

- Gọi measure: [Sales Amount].
- Gọi hàm tổng hợp trực tiếp: SUM(FactSales[NetAmountVND]).

Hàm SUM trực tiếp không tự tạo context transition chỉ vì nó nằm trong iterator.

## 6. So sánh công thức đúng và sai

### 6.1. Công thức đúng: gọi measure

~~~dax
Sales by Customer =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    [Sales Amount]
)
~~~

Kết quả theo từng vòng là 250.000, 250.000 và 300.000 VND. Tổng là 800.000 VND.

### 6.2. Công thức tương đương: CALCULATE tường minh

~~~dax
Sales by Customer Explicit =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    CALCULATE (
        SUM ( FactSales[NetAmountVND] )
    )
)
~~~

CALCULATE thực hiện context transition từ row context sang filter context. Kết quả vẫn là 800.000 VND.

### 6.3. Công thức sai: SUM trực tiếp không chuyển đổi ngữ cảnh

~~~dax
Sales by Customer Wrong =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    SUM ( FactSales[NetAmountVND] )
)
~~~

Trong mỗi vòng lặp, row context chứa một CustomerKey. Nhưng SUM trực tiếp chỉ tính theo filter context hiện có; nó không tự chuyển row context thành filter context.

Nếu không có filter khách hàng bên ngoài:

- Vòng C01: SUM thấy toàn bộ FactSales = 800.000.
- Vòng C02: SUM vẫn thấy toàn bộ FactSales = 800.000.
- Vòng C03: SUM vẫn thấy toàn bộ FactSales = 800.000.

SUMX cộng:

\[
800.000 + 800.000 + 800.000 = 2.400.000
\]

Kết quả sai bằng tổng doanh thu nhân số khách hàng đang lặp.

### 6.4. Bảng đối chiếu

| Công thức | Kết quả | Giải thích |
|---|---:|---|
| [Sales Amount] | **800.000** | Tổng trong filter context hiện tại |
| SUMX(VALUES(CustomerKey), [Sales Amount]) | **800.000** | Measure reference tạo context transition |
| SUMX(VALUES(CustomerKey), CALCULATE(SUM(...))) | **800.000** | CALCULATE tường minh |
| SUMX(VALUES(CustomerKey), SUM(...)) | **2.400.000** | Không chuyển row context; lặp lại tổng hiện tại |

Lỗi không nằm ở SUMX. Lỗi là biểu thức bên trong không dùng row context để tạo bộ lọc cho phép tổng hợp.

## 7. Quan sát context transition bằng bảng trung gian

### 7.1. Dùng ADDCOLUMNS để xem kết quả từng khách hàng

Có thể kiểm tra kết quả từng vòng lặp bằng một truy vấn DAX trong DAX Query View hoặc DAX Studio:

~~~dax
EVALUATE
ADDCOLUMNS (
    VALUES ( DimCustomer[CustomerKey] ),
    "Customer Sales", [Sales Amount]
)
ORDER BY
    [CustomerKey]
~~~

Kết quả mong đợi:

| CustomerKey | Customer Sales |
|---|---:|
| C01 | **250.000** |
| C02 | **250.000** |
| C03 | **300.000** |

ADDCOLUMNS tạo row context cho từng dòng trong bảng đầu vào. Khi expression gọi [Sales Amount], measure reference tạo context transition và lọc FactSales theo khách hàng hiện hành.

Đây là cách quan sát trực tiếp hơn so với chỉ xem tổng cuối cùng của SUMX.

### 7.2. Thử thay measure bằng SUM trực tiếp

~~~dax
EVALUATE
ADDCOLUMNS (
    VALUES ( DimCustomer[CustomerKey] ),
    "Customer Sales Wrong",
        SUM ( FactSales[NetAmountVND] )
)
ORDER BY
    [CustomerKey]
~~~

Không có context transition, nên trong filter context không có bộ lọc khách hàng, mỗi dòng có thể hiển thị cùng tổng 800.000 VND.

Kết quả này cho thấy row context được tạo bởi ADDCOLUMNS không tự lọc FactSales.

### 7.3. Cách đọc kết quả

Nếu mọi khách hàng đều hiện cùng một tổng, hãy kiểm tra:

1. Expression có gọi measure hay hàm tổng hợp trực tiếp?
2. Có CALCULATE khi cần chuyển row context không?
3. Relationship từ dimension đến fact có active không?
4. Khóa dimension có duy nhất và khớp dữ liệu fact không?
5. Filter context bên ngoài có làm tập khách hàng lặp thay đổi không?

Không sửa bằng cách nhân/chia kết quả theo số khách hàng. Cần sửa đúng ngữ cảnh tính toán.

## 8. Context transition và filter context bên ngoài

### 8.1. Bộ lọc từ slicer vẫn có ý nghĩa

Giả sử report có slicer theo năm hoặc kênh bán. Filter context bên ngoài giới hạn các dòng FactSales trước khi measure được tính.

Khi SUMX lặp qua VALUES(DimCustomer[CustomerKey]):

1. VALUES lấy danh sách khách hàng trong filter context hiện tại.
2. SUMX tạo row context cho từng khóa trong danh sách.
3. Measure reference tạo context transition.
4. Filter khách hàng được kết hợp với các điều kiện filter context liên quan.
5. [Sales Amount] tính doanh thu của khách hàng đó trong phạm vi slicer đang chọn.

Ví dụ, khi người dùng chọn một kỳ chỉ có giao dịch của C01 và C02, vòng lặp sẽ tính doanh thu của C01 và C02 trong kỳ đó. Filter theo ngày không bị xóa chỉ vì context transition xảy ra trên CustomerKey.

### 8.2. Filter cùng cột và CALCULATE

CALCULATE có quy tắc thay thế hoặc kết hợp filter trên cột tùy cách biểu thức được viết. Context transition tạo filter từ row context; nếu có filter hiện hữu trên cùng cột, cần hiểu cách CALCULATE xử lý filter đó.

KEEPFILTERS có thể thay đổi hành vi để filter mới được giao với filter hiện hữu thay vì thay thế theo quy tắc mặc định.

Ví dụ khái quát:

~~~dax
Sales by Customer Keep Selection =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    CALCULATE (
        [Sales Amount],
        KEEPFILTERS (
            VALUES ( DimCustomer[CustomerKey] )
        )
    )
)
~~~

Trong công thức thông thường lặp qua VALUES(CustomerKey), tập khóa đã chịu filter context bên ngoài. Chỉ thêm KEEPFILTERS khi logic filter cần giao với điều kiện đã có; không thêm máy móc vào mọi measure.

### 8.3. Relationship quyết định filter có tới được fact không

Context transition tạo filter trên cột của bảng đang được lặp. Để filter đó giới hạn FactSales, cần đường truyền filter hợp lệ.

Nếu DimCustomer không có relationship với FactSales:

- Measure [Sales Amount] không tự biết CustomerKey hiện hành phải lọc fact.
- Các vòng lặp có thể lặp lại cùng tổng doanh thu.
- Cần thiết kế relationship phù hợp hoặc chủ động truyền filter bằng TREATAS trong trường hợp mô hình có chủ đích dùng bảng rời.

Nếu relationship inactive, có thể cần USERELATIONSHIP bên trong CALCULATE theo đúng nghiệp vụ. Không dùng USERELATIONSHIP nếu không xác định rõ vai trò khóa và đường lọc mong muốn.

### 8.4. Lặp qua một cột hay toàn bộ dimension?

Ví dụ dùng:

~~~dax
VALUES ( DimCustomer[CustomerKey] )
~~~

chỉ lặp qua một cột khóa, nên context transition dễ quan sát: filter được tạo trên CustomerKey hiện hành.

Nếu lặp qua toàn bộ DimCustomer, row context có nhiều cột hơn. Context transition có thể chuyển nhiều giá trị của dòng dimension thành filter context. Điều này có thể làm biểu thức nhạy với các thuộc tính khác của dimension và cấu trúc expanded table.

Hãy lặp qua tập cột nhỏ nhất đáp ứng nghiệp vụ, thường là khóa duy nhất hoặc nhóm cần tính.

## 9. Vị trí của VAR trong iterator

### 9.1. VAR bên ngoài iterator được tính một lần trong ngữ cảnh bên ngoài

Ví dụ:

~~~dax
Sales by Customer Wrong VAR =
VAR OuterSales = [Sales Amount]
RETURN
    SUMX (
        VALUES ( DimCustomer[CustomerKey] ),
        OuterSales
    )
~~~

OuterSales được đánh giá khi biến được định nghĩa, trong filter context bên ngoài iterator. Giá trị đó là 800.000 VND trong ví dụ không có filter khách hàng.

SUMX sau đó lặp ba khách hàng nhưng chỉ cộng lại cùng giá trị OuterSales ba lần:

\[
800.000 \times 3 = 2.400.000
\]

Việc tham chiếu biến không khiến measure được tính lại trong row context của mỗi vòng.

### 9.2. VAR bên trong expression của iterator được tính theo từng vòng

~~~dax
Sales by Customer VAR =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    VAR CurrentCustomerSales = [Sales Amount]
    RETURN
        CurrentCustomerSales
)
~~~

Biến CurrentCustomerSales được định nghĩa bên trong expression của SUMX. Mỗi vòng lặp có row context riêng; measure reference được đánh giá tại đó và context transition xảy ra.

Kết quả là:

- C01: 250.000.
- C02: 250.000.
- C03: 300.000.
- Tổng: 800.000 VND.

### 9.3. Quy tắc đọc VAR

Hãy hỏi biến được định nghĩa ở đâu:

- VAR trước SUMX: thường được đánh giá trong ngữ cảnh bên ngoài iterator.
- VAR bên trong expression của SUMX: được đánh giá theo row context của vòng hiện tại.
- VAR bên trong CALCULATE hoặc một iterator lồng: phải xem đúng vị trí định nghĩa và thứ tự đánh giá.

VAR lưu kết quả biểu thức tại ngữ cảnh định nghĩa; nó không phải công thức được tự động tính lại mỗi khi tên biến được tham chiếu.

## 10. AVERAGEX: trung bình theo khách hàng khác trung bình theo giao dịch

### 10.1. Trung bình doanh thu trên mỗi khách hàng

~~~dax
Average Sales per Customer =
AVERAGEX (
    VALUES ( DimCustomer[CustomerKey] ),
    [Sales Amount]
)
~~~

Với dữ liệu mẫu:

\[
(250.000 + 250.000 + 300.000) / 3
= 266.666,67
\]

Measure này tính doanh thu từng khách hàng bằng context transition rồi lấy trung bình trên danh sách khách hàng.

### 10.2. Trung bình giá trị giao dịch

~~~dax
Average Transaction Value =
AVERAGE ( FactSales[NetAmountVND] )
~~~

Với năm giao dịch:

\[
(100.000 + 150.000 + 200.000 + 50.000 + 300.000) / 5
= 160.000
\]

Đây là doanh thu trung bình mỗi dòng giao dịch, khác với doanh thu trung bình mỗi khách hàng.

### 10.3. So sánh ý nghĩa

| Measure | Giá trị | Grain trung bình |
|---|---:|---|
| Average Sales per Customer | **266.666,67 VND** | Khách hàng |
| Average Transaction Value | **160.000 VND** | Giao dịch |

Tên measure phải nói rõ mẫu số. Nếu chỉ đặt tên Average Sales, người dùng có thể không biết đang lấy trung bình theo khách hàng, đơn hàng hay dòng giao dịch.

### 10.4. Khách hàng không có giao dịch

Nếu DimCustomer có khách hàng chưa phát sinh giao dịch, [Sales Amount] có thể trả BLANK cho khách hàng đó. AVERAGEX bỏ qua BLANK khi tính trung bình.

Nếu muốn khách hàng không giao dịch được tính là 0, cần quyết định nghiệp vụ rõ ràng và có thể dùng COALESCE:

~~~dax
Average Sales per Customer Including Zero =
AVERAGEX (
    VALUES ( DimCustomer[CustomerKey] ),
    COALESCE ( [Sales Amount], 0 )
)
~~~

Hai measure có thể cho kết quả khác nhau. Hãy ghi rõ mẫu số là khách hàng có giao dịch hay toàn bộ khách hàng trong phạm vi lọc.

## 11. Iterator lồng nhau và chi phí tính toán

### 11.1. Context transition trong iterator lồng

Khi nhiều iterator lồng nhau, có thể tồn tại nhiều row context đồng thời. Measure reference bên trong có thể kích hoạt context transition trên các row context đang hoạt động.

Ví dụ khái quát:

~~~dax
Sales by Customer and Product =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    SUMX (
        VALUES ( DimProduct[ProductKey] ),
        [Sales Amount]
    )
)
~~~

Vòng ngoài tạo row context khách hàng. Vòng trong tạo row context sản phẩm. Measure [Sales Amount] được đánh giá trong ngữ cảnh có cả khách hàng và sản phẩm hiện hành, nếu các relationship tương ứng đang active và truyền filter đến fact.

Không cần dùng iterator lồng nếu measure tổng hợp trực tiếp hoặc visual đã cung cấp filter context phù hợp. Iterator lồng có thể tăng số lần đánh giá đáng kể.

### 11.2. Cardinality của bảng lặp

Nếu lặp qua 10 khách hàng, chi phí thường nhỏ hơn nhiều so với lặp qua hàng triệu dòng fact. Cần chọn bảng đầu vào có grain phù hợp:

- Lặp qua VALUES(CustomerKey) để tính theo khách hàng.
- Lặp qua VALUES(ProductKey) để tính theo sản phẩm.
- Lặp qua FactSales khi thực sự cần biểu thức theo từng dòng giao dịch.

Đừng lặp qua bảng fact chỉ để tính một tổng đơn giản. Dùng SUM hoặc measure cơ sở nếu không cần logic từng dòng.

### 11.3. Measure trong iterator không phải lúc nào cũng sai hiệu năng

Measure reference trong iterator là mẫu DAX hợp lệ và thường cần thiết. Điều cần quản lý là số dòng lặp, độ phức tạp của measure, relationship và số lần đánh giá.

Có thể dùng DAX Studio hoặc Performance Analyzer để xem truy vấn và thời gian. Đo trên dữ liệu đại diện, không suy luận hiệu năng chỉ từ số lượng hàm trong công thức.

## 12. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ row context tự lọc FactSales | SUM trả cùng tổng ở mỗi vòng | Dùng measure reference hoặc CALCULATE để tạo context transition |
| Dùng SUM trực tiếp trong SUMX qua dimension | Tổng toàn cục bị cộng lặp | Dùng [Sales Amount] hoặc CALCULATE(SUM(...)) |
| Nghĩ mọi hàm tổng hợp đều tự context transition | Dự đoán sai kết quả | Phân biệt measure reference với hàm tổng hợp trực tiếp |
| Lặp qua bảng dimension không có relationship | Measure không lọc fact theo dòng | Tạo relationship phù hợp hoặc dùng TREATAS có chủ đích |
| Relationship inactive | Bộ lọc không truyền theo đường mong muốn | Kiểm tra active relationship hoặc USERELATIONSHIP |
| Dùng VAR measure trước iterator | Cùng một giá trị bị dùng lại mỗi vòng | Đặt VAR bên trong expression nếu cần tính theo từng dòng |
| Lặp qua toàn bộ fact cho tổng đơn giản | Tốn chi phí không cần thiết | Dùng SUM hoặc measure cơ sở |
| Dùng AVERAGEX nhưng không xác định grain | Người dùng hiểu sai mẫu số | Đặt tên rõ trung bình theo khách hàng hay giao dịch |
| Coi BLANK giống 0 trong mọi trường hợp | Trung bình có thể sai | Quy định rõ có tính khách hàng không giao dịch hay không |
| Lặp qua khóa không duy nhất | Một nhóm có thể bị tính nhiều lần | Dùng VALUES trên khóa dimension duy nhất |
| Bỏ qua filter context ngoài | Kết quả khác khi có slicer | Kiểm thử cùng các filter ngày, vùng và sản phẩm |
| Dùng KEEPFILTERS máy móc | Bộ lọc bị giao ngoài ý muốn | Chỉ dùng khi muốn giữ giao với filter hiện có |
| Dùng iterator lồng quá nhiều cấp | Query chậm và khó đọc | Giảm cardinality, đơn giản hóa measure và đo hiệu năng |

## 13. Bài tập thực hành

Dùng mô hình và dữ liệu ở mục 2. Giữ relationship active một-nhiều từ DimCustomer sang FactSales, hướng lọc một chiều.

**Câu 1.** Giải thích row context và filter context. Vì sao row context không tự lọc FactSales?

**Câu 2.** Tính doanh thu theo từng khách hàng C01, C02 và C03. Đối chiếu tổng 800.000 VND.

**Câu 3.** Viết measure Sales Amount bằng SUM.

**Câu 4.** Viết measure SUMX lặp qua VALUES(DimCustomer[CustomerKey]) và gọi [Sales Amount]. Giải thích context transition xảy ra ở đâu.

**Câu 5.** Viết phiên bản dùng CALCULATE tường minh. Vì sao kết quả tương đương measure reference?

**Câu 6.** Tính kết quả của SUMX lặp ba khách hàng nhưng dùng SUM(FactSales[NetAmountVND]) trực tiếp trong expression. Giải thích vì sao kết quả bị lặp.

**Câu 7.** Viết truy vấn ADDCOLUMNS để quan sát doanh thu từng khách hàng khi expression gọi measure. Viết phiên bản sai dùng SUM trực tiếp.

**Câu 8.** Giả sử người dùng lọc theo một tháng. Filter context tháng có còn hiệu lực trong mỗi vòng SUMX không? Giải thích.

**Câu 9.** So sánh Average Sales per Customer với Average Transaction Value. Vì sao hai kết quả khác nhau?

**Câu 10.** Phân biệt VAR đặt trước SUMX và VAR được định nghĩa bên trong expression của SUMX.

**Câu 11.** Nếu DimCustomer không có relationship active với FactSales, measure bên trong iterator có tự lọc fact không? Đề xuất cách xử lý.

**Câu 12.** Vì sao lặp qua VALUES(CustomerKey) thường hợp lý hơn lặp qua toàn bộ FactSales khi mục tiêu là doanh thu theo khách hàng?

**Câu 13.** Thiết kế checklist kiểm tra một measure có iterator trước khi đưa vào dashboard.

### Gợi ý tự đối chiếu

1. Row context xác định dòng hiện hành; filter context giới hạn dòng tham gia phép tính. Row context không tự tạo bộ lọc cho bảng fact.
2. C01 = 250.000; C02 = 250.000; C03 = 300.000; tổng = 800.000 VND.
3. Sales Amount = SUM(FactSales[NetAmountVND]).
4. SUMX tạo row context cho từng CustomerKey; [Sales Amount] là measure reference nên kích hoạt CALCULATE ngầm và context transition.
5. SUMX(VALUES(CustomerKey), CALCULATE(SUM(FactSales[NetAmountVND]))). CALCULATE chuyển row context thành filter context.
6. SUM trực tiếp thấy tổng 800.000 ở mỗi vòng; ba vòng cho 2.400.000 VND.
7. ADDCOLUMNS(VALUES(CustomerKey), "Customer Sales", [Sales Amount]) cho 250.000, 250.000, 300.000; thay measure bằng SUM trực tiếp sẽ lặp 800.000 ở từng dòng nếu không có filter khách hàng bên ngoài.
8. Có. Filter tháng vẫn là một phần filter context; context transition bổ sung filter khách hàng hiện hành để measure tính trong tháng đang chọn.
9. Average Sales per Customer = 266.666,67 VND; Average Transaction Value = 160.000 VND. Một measure lấy trung bình theo khách hàng, measure kia theo giao dịch.
10. VAR ngoài iterator được đánh giá trong ngữ cảnh bên ngoài và tái sử dụng; VAR bên trong expression được đánh giá trong row context của từng vòng.
11. Không. Cần relationship phù hợp, hoặc truyền filter có chủ đích bằng TREATAS/USERELATIONSHIP theo mô hình.
12. VALUES(CustomerKey) lặp một lần mỗi khách hàng duy nhất; FactSales lặp từng giao dịch và có thể tạo nhiều context transition không cần thiết.
13. Kiểm bảng lặp, grain, measure reference/CALCULATE, relationship, filter context, VAR placement, BLANK, kết quả từng nhóm, tổng đối soát và hiệu năng.

### Checklist nghiệm thu context transition trong iterator

- [ ] Xác định rõ bảng và grain được iterator lặp.
- [ ] Xác nhận row context được tạo bởi iterator.
- [ ] Phân biệt row context với filter context.
- [ ] Kiểm tra expression gọi measure hay dùng hàm tổng hợp trực tiếp.
- [ ] Nếu dùng measure, hiểu context transition ngầm.
- [ ] Nếu dùng biểu thức cột trực tiếp, thêm CALCULATE khi cần context transition.
- [ ] Relationship từ dimension đến fact active và truyền filter đúng hướng.
- [ ] Khóa dimension duy nhất và không bị thiếu mapping ngoài dự kiến.
- [ ] Filter context từ slicer và visual được giữ theo yêu cầu.
- [ ] VAR được định nghĩa ở đúng vị trí so với iterator.
- [ ] Xác định cách xử lý BLANK và khách hàng không có giao dịch.
- [ ] So sánh kết quả từng vòng với tổng measure cơ sở.
- [ ] Kiểm tra các trường hợp filter một khách hàng, nhiều khách hàng và toàn bộ khách hàng.
- [ ] Đo hiệu năng nếu iterator có cardinality lớn hoặc lồng nhiều cấp.
- [ ] Tên measure thể hiện rõ grain và ý nghĩa nghiệp vụ.

**Ghi nhớ:** Iterator tạo row context; row context không tự lọc bảng fact. Khi expression gọi measure, DAX thực hiện context transition ngầm để biến dòng hiện hành thành filter context. Nếu dùng SUM trực tiếp mà không có CALCULATE, tổng trong filter context bên ngoài có thể bị lặp ở mọi vòng. Hãy kiểm tra relationship, vị trí VAR, grain và kết quả từng vòng để bảo đảm measure phản ánh đúng ý nghĩa kinh doanh.
