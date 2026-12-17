# Tạo calculated field ở mức dòng và mức tổng hợp

Trong Tableau, calculated field cho phép tạo chỉ số và quy tắc nghiệp vụ ngay trong workbook hoặc data source. Có hai cách tính cần phân biệt: **row-level calculation** đánh giá biểu thức trên từng dòng dữ liệu; **aggregate calculation** tính trên một tập dòng đã được gom theo mức chi tiết của view.

Phân biệt đúng hai mức này giúp tránh lỗi trộn giá trị tổng hợp với giá trị chưa tổng hợp, đồng thời giúp chọn đúng công thức cho doanh thu, giá bán bình quân, tỷ lệ chiết khấu và số đơn hàng. Một công thức có thể đúng ở bảng chi tiết nhưng cho kết quả sai khi đưa lên biểu đồ tổng hợp nếu người viết không xác định rõ mức tính.

Bài học thuộc chương **Trường tính toán Tableau** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn tạo calculated field từ dữ liệu giao dịch, kiểm tra kết quả ở cấp dòng và cấp view, xử lý lỗi aggregate/non-aggregate và chọn phép tổng hợp phù hợp với câu hỏi kinh doanh.

Sau khi hoàn thành, người học có thể:

1. Phân biệt row-level calculation và aggregate calculation.
2. Tạo calculated field tính doanh thu gộp, doanh thu thuần và tỷ lệ chiết khấu trên từng dòng.
3. Tạo aggregate calculation cho tổng doanh thu, giá bán bình quân và tỷ lệ tổng hợp.
4. Giải thích vì sao Tableau báo lỗi khi trộn aggregate và non-aggregate.
5. Chọn SUM, AVG, MIN, MAX, COUNTD và ATTR phù hợp với ý nghĩa chỉ số.
6. Kiểm tra cách một calculated field thay đổi kết quả khi thêm Dimension vào view.
7. Phân biệt calculated field với LOD expression và table calculation.
8. Đối chiếu kết quả với dữ liệu nguồn trước khi sử dụng trong dashboard.

## 1. Hai mức tính trong Tableau

### 1.1. Row-level calculation — tính ở mức dòng

Row-level calculation đánh giá biểu thức cho từng bản ghi trong nguồn dữ liệu. Công thức thường tham chiếu trực tiếp các trường mà không bọc chúng bằng hàm tổng hợp như SUM hoặc AVG.

Ví dụ, mỗi dòng bán hàng có Quantity, Unit Price và Discount Amount. Calculated field **Gross Line Amount** có công thức:

~~~tableau
[Quantity] * [Unit Price]
~~~

Với từng dòng, Tableau tính số lượng nhân đơn giá. Một calculated field khác là **Net Line Sales**:

~~~tableau
[Gross Line Amount] - [Discount Amount]
~~~

Hai phép tính này được đánh giá riêng cho từng dòng trước khi dữ liệu được tổng hợp trong view.

Row-level calculation có thể trả về số, chuỗi, ngày hoặc Boolean. Ví dụ phân loại dòng có doanh thu thuần từ một triệu đồng trở lên:

~~~tableau
IF [Net Line Sales] >= 1000000 THEN
    "High value"
ELSE
    "Standard"
END
~~~

Kết quả là một nhãn cho từng dòng bán hàng. Khi đưa nhãn vào Rows hoặc Color, Tableau nhóm các dòng theo giá trị đó.

### 1.2. Aggregate calculation — tính ở mức tổng hợp

Aggregate calculation dùng hàm tổng hợp để tính trên tập bản ghi tương ứng với một mark (điểm dữ liệu) trong view.

Một row-level numeric field khi được kéo vào view cũng thường được Tableau áp dụng phép tổng hợp mặc định, chẳng hạn SUM. Điều đó không biến công thức gốc thành aggregate calculation: công thức vẫn tính từng dòng trước, rồi Tableau cộng các kết quả theo mark. Hãy phân biệt mức tính của biểu thức với phép tổng hợp mà pill đang dùng trong view.

Ví dụ, **Total Net Sales**:

~~~tableau
SUM([Net Line Sales])
~~~

Nếu view chỉ có một KPI tổng, Tableau cộng doanh thu thuần của tất cả dòng đang được lọc. Nếu đưa Region vào Rows, cùng công thức được đánh giá riêng cho mỗi khu vực.

Một ví dụ khác là giá bán thuần bình quân trên mỗi đơn vị:

~~~tableau
SUM([Net Line Sales]) / SUM([Quantity])
~~~

Công thức cộng tổng doanh thu thuần rồi chia tổng số lượng trong cùng mark. Đây là bình quân có trọng số theo số lượng; nó không phải trung bình cộng đơn giản của giá bán từng dòng.

### 1.3. Mức tính không đồng nghĩa với Dimension và Measure

Cần phân biệt ba khái niệm:

- **Row-level hay aggregate:** biểu thức được tính trên từng dòng hay trên tập dòng đã tổng hợp.
- **Dimension hay Measure:** vai trò trường dùng để phân nhóm hoặc đo lường trong Tableau.
- **Discrete hay Continuous:** cách trường được hiển thị như giá trị rời rạc hay trục liên tục.

Một row-level calculation có thể trả về số và được Tableau dùng như Measure. Một aggregate calculation cũng có thể trả về chuỗi, ví dụ nhãn "High Sales" hoặc "Low Sales". Vì vậy không thể kết luận một trường là row-level chỉ vì nó nằm trong Measures, hoặc aggregate chỉ vì nó là Measure.

### 1.4. Khi nào dùng từng loại?

| Nhu cầu | Mức tính phù hợp | Ví dụ |
|---|---|---|
| Tính tiền của từng dòng hàng | Row-level | Quantity × Unit Price |
| Trừ chiết khấu trên từng dòng | Row-level | Gross Line Amount − Discount Amount |
| Gắn nhãn dòng giá trị cao | Row-level | IF [Net Line Sales] >= ... |
| Tổng doanh thu theo Region | Aggregate | SUM([Net Line Sales]) |
| Giá bán bình quân có trọng số | Aggregate | SUM(Sales) / SUM(Quantity) |
| Đếm đơn hàng duy nhất | Aggregate | COUNTD([Order ID]) |
| So sánh tổng doanh thu với ngưỡng | Aggregate | IF SUM(Sales) >= ... |

Hãy xác định câu hỏi cần trả lời trước, sau đó mới chọn mức tính.

## 2. Bộ dữ liệu thực hành

### 2.1. Bảng giao dịch

Dùng bảng SalesLines có một dòng cho mỗi dòng hàng trong đơn bán. Các giá trị tiền tệ tính bằng VND.

| Line ID | Order ID | Date | Region | Product | Quantity | Unit Price | Discount Amount |
|---|---|---|---|---|---:|---:|---:|
| L001 | O100 | 01/11/2026 | North | Laptop | 2 | 5.000.000 | 500.000 |
| L002 | O100 | 01/11/2026 | North | Mouse | 3 | 200.000 | 0 |
| L003 | O101 | 02/11/2026 | South | Laptop | 1 | 5.000.000 | 250.000 |
| L004 | O102 | 02/11/2026 | South | Chair | 2 | 1.500.000 | 200.000 |
| L005 | O103 | 03/11/2026 | North | Chair | 1 | 1.500.000 | 0 |
| L006 | O104 | 04/11/2026 | South | Mouse | 4 | 200.000 | 40.000 |

Bảng có sáu dòng nhưng chỉ có năm đơn hàng vì O100 gồm hai dòng hàng. Đây là điểm cần lưu ý khi tính số đơn: COUNT hoặc COUNTD trên Order ID cho kết quả khác nhau.

### 2.2. Tổng kiểm soát từ nguồn

Tính doanh thu gộp từng dòng bằng Quantity × Unit Price, sau đó trừ Discount Amount:

| Line ID | Gross Line Amount | Discount Amount | Net Line Sales |
|---|---:|---:|---:|
| L001 | 10.000.000 | 500.000 | **9.500.000** |
| L002 | 600.000 | 0 | **600.000** |
| L003 | 5.000.000 | 250.000 | **4.750.000** |
| L004 | 3.000.000 | 200.000 | **2.800.000** |
| L005 | 1.500.000 | 0 | **1.500.000** |
| L006 | 800.000 | 40.000 | **760.000** |
| **Tổng** | **20.900.000** | **990.000** | **19.910.000** |

Tổng số lượng là **13**. Số đơn hàng duy nhất là **5**.

Đối chiếu theo Region:

| Region | Gross Sales | Discount | Net Sales |
|---|---:|---:|---:|
| North | 12.100.000 | 500.000 | **11.600.000** |
| South | 8.800.000 | 490.000 | **8.310.000** |
| **Tổng** | **20.900.000** | **990.000** | **19.910.000** |

Đối chiếu theo Product:

| Product | Net Sales |
|---|---:|
| Laptop | **14.250.000** |
| Mouse | **1.360.000** |
| Chair | **4.300.000** |
| **Tổng** | **19.910.000** |

Các tổng này là mốc kiểm tra calculated field trong các phần tiếp theo.

## 3. Tạo row-level calculated field

### 3.1. Mở trình tạo calculated field

Trong Tableau Desktop:

1. Kết nối tới nguồn dữ liệu SalesLines.
2. Mở worksheet.
3. Trong Data pane, nhấp phải vào vùng trống hoặc menu của data source.
4. Chọn **Create Calculated Field**. Có thể mở từ menu **Analysis → Create Calculated Field**.
5. Nhập tên trường ở ô Name.
6. Nhập biểu thức ở vùng công thức.
7. Kiểm tra thông báo hợp lệ, sau đó chọn OK.

Tên calculated field được nhập riêng ở ô Name; phần code block dưới đây chỉ chứa biểu thức cần nhập vào vùng công thức.

### 3.2. Gross Line Amount

Tên field: **Gross Line Amount**

~~~tableau
[Quantity] * [Unit Price]
~~~

Kết quả từng dòng:

- L001: 10.000.000 VND.
- L002: 600.000 VND.
- L003: 5.000.000 VND.
- L004: 3.000.000 VND.
- L005: 1.500.000 VND.
- L006: 800.000 VND.

Tổng Gross Line Amount là **20.900.000 VND** khi được tổng hợp bằng SUM.

### 3.3. Net Line Sales

Tên field: **Net Line Sales**

~~~tableau
[Gross Line Amount] - [Discount Amount]
~~~

Field này tính doanh thu thuần của từng dòng sau khi trừ chiết khấu. Tổng SUM([Net Line Sales]) phải bằng **19.910.000 VND**.

Nếu nguồn đã có một cột doanh thu thuần đáng tin cậy, hãy xác nhận định nghĩa và dùng nhất quán. Không trừ chiết khấu lần thứ hai nếu SalesAmount trong nguồn vốn đã là số sau chiết khấu.

### 3.4. Discount Rate per Line

Tên field: **Discount Rate per Line**

~~~tableau
IF [Gross Line Amount] = 0 THEN
    NULL
ELSE
    [Discount Amount] / [Gross Line Amount]
END
~~~

Đây là tỷ lệ chiết khấu của từng dòng. Ví dụ:

- L001: 500.000 / 10.000.000 = 5%.
- L003: 250.000 / 5.000.000 = 5%.
- L004: 200.000 / 3.000.000 ≈ 6,67%.
- L002 và L005: 0%.

Trường hợp Gross Line Amount bằng 0 trả NULL để tránh phép chia không hợp lệ. Định dạng field thành Percentage khi hiển thị.

### 3.5. High Value Line

Tên field: **Line Value Band**

~~~tableau
IF [Net Line Sales] >= 1000000 THEN
    "High value"
ELSE
    "Standard"
END
~~~

Đây là phân loại ở cấp dòng. L001, L003, L004 và L005 thuộc High value; L002 và L006 thuộc Standard.

Nếu kéo Line Value Band vào Color và SUM([Net Line Sales]) vào Text, Tableau cộng doanh thu theo hai nhóm nhãn đã tạo ở cấp dòng. Không nhầm việc phân loại từng dòng với việc phân loại tổng doanh thu của một khu vực.

## 4. Tạo aggregate calculated field

### 4.1. Total Net Sales

Tên field: **Total Net Sales**

~~~tableau
SUM([Net Line Sales])
~~~

Nếu không có Dimension trong view, kết quả là **19.910.000 VND**. Nếu đưa Region vào Rows, Tableau tính tổng theo từng khu vực:

- North: 11.600.000 VND.
- South: 8.310.000 VND.

Aggregate calculation không cố định ở mức toàn bảng; nó được đánh giá theo mức chi tiết của view và các bộ lọc hiện tại.

### 4.2. Total Quantity

Tên field: **Total Quantity**

~~~tableau
SUM([Quantity])
~~~

Tổng số lượng là **13**. Đưa Product vào Rows sẽ cho số lượng bán theo từng sản phẩm:

- Laptop: 3.
- Mouse: 7.
- Chair: 3.

### 4.3. Distinct Orders

Tên field: **Distinct Orders**

~~~tableau
COUNTD([Order ID])
~~~

Kết quả là **5** đơn hàng duy nhất. Nếu dùng COUNT([Order ID]), kết quả là 6 vì Tableau đếm số giá trị không rỗng theo dòng.

COUNTD phù hợp khi câu hỏi là có bao nhiêu đơn hàng khác nhau trong phạm vi filter hiện tại. Nếu Order ID có thể trùng giữa nhiều hệ thống hoặc chi nhánh, cần tạo khóa đơn hàng duy nhất theo quy tắc nghiệp vụ trước khi đếm.

### 4.4. Weighted Average Selling Price

Tên field: **Weighted Average Selling Price**

~~~tableau
SUM([Net Line Sales]) / SUM([Quantity])
~~~

Kết quả:

\[
19.910.000 / 13 = 1.531.538,46 \text{ VND/đơn vị}
\]

Đây là giá bán thuần bình quân có trọng số theo số lượng. Nó phù hợp hơn việc lấy AVG([Net Line Sales] / [Quantity]) nếu mỗi dòng có số lượng khác nhau và doanh nghiệp muốn bình quân trên từng đơn vị bán ra.

Nếu cần bình quân đơn giản của giá từng dòng, đó là một chỉ số khác; phải đặt tên riêng và giải thích cách tính.

### 4.5. Overall Discount Rate

Tên field: **Overall Discount Rate**

~~~tableau
SUM([Discount Amount]) / SUM([Gross Line Amount])
~~~

Kết quả tổng thể:

\[
990.000 / 20.900.000 \approx 4,74\%
\]

Không lấy AVG([Discount Rate per Line]) để đại diện tỷ lệ chiết khấu chung nếu giá trị các dòng khác nhau. AVG sẽ cho mỗi dòng trọng số ngang nhau, trong khi tỷ lệ toàn kỳ cần tổng chiết khấu chia tổng doanh thu gộp.

## 5. Vì sao Tableau báo lỗi aggregate và non-aggregate?

### 5.1. Không thể trộn hai mức tính trong cùng biểu thức

Ví dụ công thức sau thường gây lỗi:

~~~tableau
SUM([Net Line Sales]) / [Quantity]
~~~

SUM([Net Line Sales]) là aggregate, còn [Quantity] là giá trị row-level chưa tổng hợp. Tableau không thể tự suy đoán phải dùng Quantity của dòng nào khi đang tính một mark tổng hợp.

Cách sửa là chọn cùng một mức tổng hợp cho cả tử và mẫu:

~~~tableau
SUM([Net Line Sales]) / SUM([Quantity])
~~~

Hoặc nếu đang cần tính tỷ lệ ở từng dòng, hãy dùng công thức row-level và không đặt SUM trong biểu thức:

~~~tableau
[Net Line Sales] / [Quantity]
~~~

Hai công thức trả lời hai câu hỏi khác nhau. Không chọn cách sửa chỉ để hết lỗi; phải xác định tỷ lệ đang cần là tỷ lệ từng dòng hay tỷ lệ tổng hợp có trọng số.

### 5.2. Ví dụ lỗi khi IF trộn aggregate và dimension

Công thức sau có thể báo lỗi:

~~~tableau
IF SUM([Net Line Sales]) > 10000000 THEN
    [Region]
ELSE
    "Other"
END
~~~

Điều kiện SUM([Net Line Sales]) là aggregate, còn [Region] là dimension row-level. Nếu muốn trả về một giá trị Region duy nhất trong mark, có thể dùng ATTR:

~~~tableau
IF SUM([Net Line Sales]) > 10000000 THEN
    ATTR([Region])
ELSE
    "Other"
END
~~~

ATTR([Region]) hiển thị giá trị khi mark chỉ có một Region; nếu có nhiều Region, Tableau hiển thị dấu sao. Đây là tín hiệu cho biết mark chứa nhiều giá trị Region, không phải tên một vùng đại diện.

Nếu mục tiêu là phân loại từng dòng theo doanh thu, hãy tạo row-level field Line Value Band như mục 3.5 rồi nhóm theo Region. Đừng dùng ATTR chỉ để che lỗi khi chưa hiểu mark có thể chứa nhiều Region.

### 5.3. Dùng MIN hoặc MAX khi ý nghĩa cho phép

Có thể dùng MIN([Target]) hoặc MAX([Target]) để đưa một trường vào phép tính aggregate nếu trong mỗi mark trường đó chỉ có một giá trị hoặc nghiệp vụ cho phép lấy giá trị nhỏ nhất/lớn nhất.

Ví dụ:

~~~tableau
SUM([Net Line Sales]) / MIN([Target])
~~~

Chỉ đúng khi Target là mục tiêu duy nhất trong mark đang xem. Nếu mark chứa nhiều mục tiêu, MIN chọn mục tiêu thấp nhất và có thể làm sai tỷ lệ. Hãy kiểm tra grain của Target trước khi dùng MIN/MAX.

### 5.4. Quy tắc sửa lỗi

Khi Tableau báo lỗi không thể trộn aggregate và non-aggregate:

1. Xác định từng phần của biểu thức đang ở mức dòng hay mức tổng hợp.
2. Xác định câu hỏi nghiệp vụ cần tính ở mức nào.
3. Nếu cần tính tổng hợp, dùng aggregate function cho các trường liên quan.
4. Nếu cần tính từng dòng, bỏ hàm tổng hợp và tạo row-level field.
5. Chỉ dùng ATTR, MIN hoặc MAX khi cách tổng hợp đó có ý nghĩa nghiệp vụ.
6. Kiểm tra lại kết quả ở nhiều mức chi tiết của view.

## 6. Quan sát cách calculated field thay đổi theo view

### 6.1. Tạo worksheet tổng doanh thu

1. Kéo **Total Net Sales** vào Text trên Marks card.
2. Không thêm Dimension vào Rows hoặc Columns.
3. Kết quả phải là **19.910.000 VND**.

Đây là tổng trong filter context hiện tại, không nhất thiết là tổng toàn bộ nguồn nếu có filter ở worksheet, dashboard hoặc data source.

### 6.2. Phân tích theo Region

1. Kéo Region vào Rows.
2. Giữ Total Net Sales ở Text.
3. Kết quả North = 11.600.000 và South = 8.310.000 VND.
4. Tổng hai khu vực phải bằng 19.910.000 VND.

Cùng một aggregate calculation được tính lại cho từng mark do Region xác định mức chi tiết của view.

### 6.3. Phân tích theo Product và Region

1. Kéo Product vào Rows.
2. Kéo Region vào Columns.
3. Kéo Total Net Sales vào Text.
4. Bật Grand Totals nếu cần.

Kết quả theo từng tổ hợp:

| Product | North | South | Tổng |
|---|---:|---:|---:|
| Laptop | 9.500.000 | 4.750.000 | **14.250.000** |
| Mouse | 600.000 | 760.000 | **1.360.000** |
| Chair | 1.500.000 | 2.800.000 | **4.300.000** |
| **Tổng** | **11.600.000** | **8.310.000** | **19.910.000** |

### 6.4. Tạo view so sánh tỷ lệ chiết khấu

Đặt Region vào Rows và Overall Discount Rate vào Text. Kết quả:

- North: 500.000 / 12.100.000 ≈ **4,13%**.
- South: 490.000 / 8.800.000 ≈ **5,57%**.
- Tổng: 990.000 / 20.900.000 ≈ **4,74%**.

Nếu thay bằng AVG([Discount Rate per Line]), kết quả sẽ là trung bình tỷ lệ từng dòng, không phải tỷ lệ chiết khấu có trọng số trên doanh thu gộp. Hãy chọn đúng định nghĩa chỉ số.

## 7. Phân biệt calculated field, LOD expression và table calculation

### 7.1. Calculated field ở mức dòng hoặc tổng hợp

Row-level calculation xử lý từng dòng nguồn. Aggregate calculation xử lý tập dòng tạo nên mark trong view. Mức tổng hợp phụ thuộc dimensions và filters của view.

### 7.2. LOD expression

Level of Detail (LOD) expression cho phép chỉ định mức chi tiết mà Tableau cần tính, độc lập hoặc bổ sung so với mức chi tiết của view.

Ví dụ FIXED doanh thu theo Region:

~~~tableau
{ FIXED [Region] : SUM([Net Line Sales]) }
~~~

Field này tính doanh thu theo Region, kể cả khi view có thêm Product. Khi đưa vào view theo Product, giá trị FIXED theo Region có thể lặp lại trên từng Product trong cùng Region. Không cộng các giá trị lặp này để suy ra tổng toàn công ty.

FIXED LOD có quy tắc thứ tự xử lý filter riêng: nó thường được tính trước dimension filters thông thường, trừ khi filter được thêm vào context hoặc thuộc nhóm filter được xử lý trước FIXED. Vì vậy khi kết quả không thay đổi theo một filter, hãy kiểm tra order of operations của Tableau thay vì cho rằng LOD giống aggregate calculation thông thường.

### 7.3. Table calculation

Table calculation được tính trên các mark đã có trong view, ví dụ tổng chạy hoặc phần trăm trên tổng:

~~~tableau
RUNNING_SUM(SUM([Net Line Sales]))
~~~

~~~tableau
SUM([Net Line Sales]) / TOTAL(SUM([Net Line Sales]))
~~~

Table calculation phụ thuộc cách Tableau phân vùng (partitioning) và địa chỉ hóa (addressing) các mark. Thay đổi Rows, Columns hoặc Compute Using có thể làm kết quả đổi.

Không dùng table calculation để thay thế row-level calculation khi cần tính tiền từng dòng. Không dùng LOD chỉ để né lỗi aggregate/non-aggregate nếu chưa xác định mức chi tiết mong muốn.

## 8. Chọn hàm tổng hợp đúng với câu hỏi

| Hàm | Ý nghĩa | Ví dụ phù hợp | Cần chú ý |
|---|---|---|---|
| SUM | Cộng giá trị | Tổng doanh thu, số lượng | Chỉ cộng các đại lượng có thể cộng |
| AVG | Trung bình số học | Tuổi trung bình, giá trị mỗi dòng trung bình | Không tự động là bình quân có trọng số |
| MIN | Giá trị nhỏ nhất | Ngày đầu tiên, giá thấp nhất | Không dùng thay giá trị duy nhất nếu có nhiều giá trị |
| MAX | Giá trị lớn nhất | Ngày cuối, giá cao nhất | Cần hiểu phạm vi filter |
| COUNT | Đếm giá trị không rỗng | Số dòng có Order ID | Có thể đếm trùng đơn hàng |
| COUNTD | Đếm giá trị duy nhất | Số đơn hàng, khách hàng duy nhất | Có thể tốn tài nguyên hơn COUNT |
| ATTR | Hiển thị giá trị nếu duy nhất | Nhãn Region trong mark | Hiển thị sao khi có nhiều giá trị |

Một số nguyên tắc:

- Doanh thu thuần: SUM([Net Line Sales]).
- Số đơn hàng: COUNTD([Order ID]).
- Giá bán bình quân theo đơn vị: SUM(Sales) / SUM(Quantity).
- Tỷ lệ chiết khấu tổng: SUM(Discount) / SUM(Gross Sales).
- Ngày giao dịch cuối: MAX([Date]).

Không chọn hàm chỉ vì nó làm công thức chạy được. Hãy kiểm tra ý nghĩa thống kê và nghiệp vụ của phép tổng hợp.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tableau báo cannot mix aggregate and non-aggregate | Công thức trộn SUM(...) với trường row-level | Đưa các thành phần về cùng mức tính phù hợp |
| Tỷ lệ tổng khác kỳ vọng | AVG tỷ lệ dòng thay vì tổng tử số / tổng mẫu số | Dùng SUM(denominator) và SUM(numerator) theo định nghĩa |
| Số đơn hàng cao hơn thực tế | Dùng COUNT thay cho COUNTD | Dùng COUNTD(Order ID) nếu cần đơn duy nhất |
| Tổng doanh thu bị nhân lên | Join làm lặp dòng hoặc LOD bị lặp trên nhiều mark | Kiểm tra relationship/join và grain |
| Distinct Customer thấp hơn hoặc cao hơn | Đếm khách theo từng ngày rồi cộng | Tính distinct trên tập khách hàng phù hợp hoặc dùng fact chi tiết |
| FIXED LOD không đổi theo filter | Dimension filter không nằm trong context | Kiểm tra Tableau order of operations và context filter |
| ATTR hiển thị dấu sao | Mark chứa nhiều giá trị khác nhau | Xem lại grain hoặc chọn cách hiển thị phù hợp |
| Giá bình quân sai khi đổi nhóm | Dùng AVG giá dòng thay vì bình quân có trọng số | Dùng SUM(Sales) / SUM(Quantity) |
| Tổng chạy thay đổi khi đổi view | Table calculation partition/addressing thay đổi | Cấu hình Compute Using và kiểm tra mark |
| Row-level classification không khớp tổng nhóm | Ngưỡng được áp dụng trước hay sau tổng không đúng yêu cầu | Xác định phân loại dòng hay phân loại nhóm |
| Chiết khấu âm hoặc vượt 100% | Dữ liệu nguồn, hoàn hàng hoặc công thức chưa thống nhất | Kiểm tra quy tắc nghiệp vụ và giá trị nguồn |

### 9.1. Chẩn đoán theo thứ tự

1. Kiểm tra grain của dữ liệu nguồn.
2. Xác định công thức cần tính từng dòng hay theo mark.
3. Kiểm tra các trường đang được Tableau tổng hợp tự động.
4. Xem Dimensions đang có trong Rows, Columns, Detail, Color và Filters.
5. Kiểm tra relationship/join có làm lặp dòng hay không.
6. Đối chiếu một vài dòng nguồn rồi mới đối chiếu tổng.
7. Kiểm tra LOD hoặc table calculation nếu công thức dùng các cơ chế này.

## 10. Quy trình tạo và xác minh calculated field

1. Viết rõ định nghĩa nghiệp vụ và grain.
2. Tạo row-level field trước nếu cần chuẩn hóa từng dòng.
3. Tạo aggregate field dùng các row-level field đã kiểm tra.
4. Kiểm tra cú pháp và kiểu dữ liệu trong formula editor.
5. Tạo worksheet kiểm tra ở cấp dòng với Line ID.
6. Tạo worksheet tổng hợp không có Dimension để đối chiếu tổng toàn bộ.
7. Thêm Region, Product và Date để kiểm tra ở nhiều mức view.
8. Thay đổi filter và xác minh tử số/mẫu số vẫn đúng định nghĩa.
9. So sánh kết quả với bảng tính hoặc phép tính độc lập từ nguồn.
10. Đặt tên calculated field thể hiện rõ ý nghĩa và đơn vị.

### Mẫu kiểm tra

| Field | Mức tính | Kết quả cần kiểm tra |
|---|---|---:|
| Gross Line Amount | Row-level | Tổng = 20.900.000 |
| Net Line Sales | Row-level | Tổng = 19.910.000 |
| Discount Rate per Line | Row-level | L001 = 5% |
| Total Net Sales | Aggregate | 19.910.000 |
| Total Quantity | Aggregate | 13 |
| Distinct Orders | Aggregate | 5 |
| Weighted Average Selling Price | Aggregate | 1.531.538,46 VND |
| Overall Discount Rate | Aggregate | 4,74% |

## 11. Checklist nghiệm thu

### 11.1. Định nghĩa và mức tính

- [ ] Grain của nguồn dữ liệu được mô tả rõ.
- [ ] Row-level field không chứa hàm tổng hợp ngoài ý muốn.
- [ ] Aggregate field dùng các hàm phù hợp với ý nghĩa chỉ số.
- [ ] Tử số và mẫu số được tính trong cùng filter context.
- [ ] Phân biệt bình quân đơn giản và bình quân có trọng số.
- [ ] Phân biệt COUNT và COUNTD.

### 11.2. Tableau view

- [ ] Kết quả ở cấp dòng khớp dữ liệu nguồn.
- [ ] Tổng toàn bộ khớp tổng kiểm soát.
- [ ] Kết quả theo Region/Product/Date được đối chiếu.
- [ ] Không có lỗi aggregate/non-aggregate.
- [ ] ATTR không che giấu mark có nhiều giá trị.
- [ ] LOD và table calculation được kiểm tra theo order of operations/partitioning.

### 11.3. Sẵn sàng sử dụng

- [ ] Tên field dễ hiểu và nhất quán.
- [ ] Định dạng VND, số lượng và phần trăm rõ ràng.
- [ ] Null, zero và giá trị không hợp lệ được xử lý theo quy tắc nghiệp vụ.
- [ ] Công thức được mô tả để người khác có thể bảo trì.
- [ ] Các filter và tương tác dashboard không làm sai ý nghĩa KPI.

## 12. Bài tập thực hành

Dùng sáu dòng SalesLines ở mục 2. Các bài tập độc lập, trừ khi đề bài nêu rõ cùng filter context.

### Bài 1 — Tạo row-level field

Tạo các calculated field:

1. Gross Line Amount.
2. Net Line Sales.
3. Discount Rate per Line.
4. Line Value Band với ngưỡng 1.000.000 VND.

Tính kết quả cho L001 và L006.

### Bài 2 — Tạo aggregate field

Tạo các field:

1. Total Net Sales.
2. Total Quantity.
3. Distinct Orders.
4. Weighted Average Selling Price.

Tính kết quả tổng thể.

### Bài 3 — Tính tỷ lệ chiết khấu

1. Tạo Overall Discount Rate.
2. Tính tỷ lệ toàn bộ dữ liệu.
3. Tính tỷ lệ North và South.
4. Giải thích vì sao AVG(Discount Rate per Line) không nhất thiết bằng tỷ lệ toàn bộ.

### Bài 4 — Sửa lỗi aggregate/non-aggregate

Giải thích vì sao công thức sau lỗi và viết lại:

~~~tableau
SUM([Net Line Sales]) / [Quantity]
~~~

Nêu một trường hợp cần dùng row-level formula và một trường hợp cần aggregate formula.

### Bài 5 — Phân loại theo ngưỡng

Viết hai calculated field:

1. Row-level: phân loại từng dòng có Net Line Sales từ 1.000.000 VND trở lên.
2. Aggregate: phân loại mark có tổng Net Line Sales từ 10.000.000 VND trở lên.

Giải thích vì sao hai field có thể cho kết quả khác nhau khi view có Region.

### Bài 6 — Đếm đơn hàng

1. Dùng COUNT([Order ID]) và COUNTD([Order ID]).
2. Kết quả của mỗi hàm là bao nhiêu?
3. Vì sao O100 chỉ là một đơn dù có hai dòng hàng?

### Bài 7 — LOD và table calculation

1. Viết FIXED LOD tính doanh thu theo Region.
2. Viết table calculation tính tổng chạy doanh thu.
3. Giải thích hai phép tính khác nhau như thế nào về mức chi tiết và sự phụ thuộc vào view.

### Bài 8 — Kiểm tra worksheet

Thiết kế một worksheet có Product trên Rows, Region trên Columns và Total Net Sales trên Text. Nêu kết quả cho từng tổ hợp, tổng hàng/cột và ba kiểm tra cần thực hiện trước khi đưa vào dashboard.

## 13. Gợi ý tự đối chiếu

### Bài 1

Gross Line Amount:

~~~tableau
[Quantity] * [Unit Price]
~~~

Net Line Sales:

~~~tableau
[Gross Line Amount] - [Discount Amount]
~~~

Discount Rate per Line:

~~~tableau
IF [Gross Line Amount] = 0 THEN
    NULL
ELSE
    [Discount Amount] / [Gross Line Amount]
END
~~~

Line Value Band:

~~~tableau
IF [Net Line Sales] >= 1000000 THEN
    "High value"
ELSE
    "Standard"
END
~~~

- L001: Gross = 10.000.000; Net = 9.500.000; Discount Rate = **5%**; High value.
- L006: Gross = 800.000; Net = 760.000; Discount Rate = **5%**; Standard.

### Bài 2

~~~tableau
SUM([Net Line Sales])
~~~

~~~tableau
SUM([Quantity])
~~~

~~~tableau
COUNTD([Order ID])
~~~

~~~tableau
SUM([Net Line Sales]) / SUM([Quantity])
~~~

- Total Net Sales = **19.910.000 VND**.
- Total Quantity = **13**.
- Distinct Orders = **5**.
- Weighted Average Selling Price = 19.910.000 / 13 = **1.531.538,46 VND**.

### Bài 3

~~~tableau
SUM([Discount Amount]) / SUM([Gross Line Amount])
~~~

- Toàn bộ: 990.000 / 20.900.000 = **4,74%**.
- North: 500.000 / 12.100.000 = **4,13%**.
- South: 490.000 / 8.800.000 = **5,57%**.
- AVG tỷ lệ dòng cho mỗi dòng trọng số bằng nhau, trong khi tỷ lệ tổng dùng doanh thu gộp làm trọng số.

### Bài 4

Công thức ban đầu trộn aggregate SUM([Net Line Sales]) với row-level [Quantity]. Công thức tổng hợp đúng:

~~~tableau
SUM([Net Line Sales]) / SUM([Quantity])
~~~

Nếu cần tỷ lệ ở từng dòng:

~~~tableau
[Net Line Sales] / [Quantity]
~~~

Hai công thức không thay thế cho nhau; một công thức tính theo từng dòng, công thức còn lại tính trên tổng của mark.

### Bài 5

Row-level:

~~~tableau
IF [Net Line Sales] >= 1000000 THEN
    "High value"
ELSE
    "Standard"
END
~~~

Aggregate:

~~~tableau
IF SUM([Net Line Sales]) >= 10000000 THEN
    "High sales mark"
ELSE
    "Other mark"
END
~~~

North có tổng 11.600.000 nên mark North là High sales mark; South có 8.310.000 nên là Other mark. Phân loại dòng vẫn dựa trên từng dòng bán hàng, không phụ thuộc tổng của Region.

### Bài 6

- COUNT([Order ID]) = **6** vì có sáu giá trị theo dòng.
- COUNTD([Order ID]) = **5** vì O100 xuất hiện hai lần nhưng chỉ là một đơn hàng.
- Chọn hàm theo định nghĩa KPI: đếm dòng hay đếm đơn duy nhất.

### Bài 7

FIXED LOD:

~~~tableau
{ FIXED [Region] : SUM([Net Line Sales]) }
~~~

Running total:

~~~tableau
RUNNING_SUM(SUM([Net Line Sales]))
~~~

FIXED LOD tính ở mức Region được khai báo và có quy tắc filter riêng. Running total tính trên các mark trong view và phụ thuộc partitioning/addressing.

### Bài 8

| Product | North | South | Tổng |
|---|---:|---:|---:|
| Laptop | 9.500.000 | 4.750.000 | **14.250.000** |
| Mouse | 600.000 | 760.000 | **1.360.000** |
| Chair | 1.500.000 | 2.800.000 | **4.300.000** |
| **Tổng** | **11.600.000** | **8.310.000** | **19.910.000** |

Kiểm tra:

1. Tổng hàng và cột phải cộng khớp 19.910.000 VND.
2. Mỗi mark chỉ chứa đúng Product và Region tương ứng.
3. COUNTD(Order ID), tỷ lệ và giá bình quân được tính ở đúng grain, không cộng các giá trị không cộng gộp.

**Ghi nhớ:** Row-level calculation tính từng dòng; aggregate calculation tính trên tập dòng tạo nên mark trong view. Hãy chuẩn hóa dữ liệu từng dòng trước, sau đó tổng hợp bằng hàm phù hợp với chỉ số. Khi Tableau báo lỗi aggregate/non-aggregate, xác định lại mức tính và ý nghĩa nghiệp vụ trước khi sửa công thức.

