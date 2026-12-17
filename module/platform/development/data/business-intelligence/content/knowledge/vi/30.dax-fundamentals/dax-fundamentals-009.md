# Đối chiếu measure đầu tiên với bảng tính tay trong Excel và Power BI

## 1. Vì sao cần đối chiếu measure?

Một measure trong Power BI có thể đúng cú pháp nhưng vẫn sai vì chọn nhầm cột, dữ liệu bị nhân bản, kiểu dữ liệu không đúng hoặc bộ lọc đang tác động ngoài dự kiến. Trước khi đưa KPI lên dashboard, người làm BI cần chứng minh phép tính trong model cho kết quả giống một phép tính độc lập trên cùng tập dữ liệu.

**Đối chiếu measure** là quá trình tính cùng một chỉ số bằng các cách độc lập, sau đó so sánh kết quả ở tổng thể và theo các lát cắt như vùng, tháng hoặc kênh. Excel phù hợp để tính kiểm tra bằng SUM, SUMIFS hoặc PivotTable; Power BI dùng measure DAX và filter context để hiển thị kết quả tương ứng.

Trong **BUSINESS_INTELLIGENCE**, chuẩn hóa chỉ số và kiểm tra số liệu là điều kiện để báo cáo hỗ trợ quyết định kinh doanh. Bài học thuộc chương **DAX cơ bản**, tập trung tạo measure đầu tiên tính doanh thu thuần và đối chiếu nó với phép cộng tay, Excel và Power BI trên cùng một bảng giao dịch nhỏ.

Sau bài học, người học có thể:

1. Giải thích measure DAX và vai trò của filter context.
2. Tạo measure tổng doanh thu bằng hàm SUM.
3. Tính độc lập cùng chỉ số bằng Excel SUM và SUMIFS.
4. Đối chiếu tổng doanh thu và kết quả theo vùng/tháng.
5. Dùng Card, Table hoặc Matrix trong Power BI để kiểm tra kết quả.
6. Phân biệt giá trị 0 với trường hợp không có dòng dữ liệu phù hợp.
7. Điều tra sai lệch do kiểu dữ liệu, quan hệ, filter, duplicate hoặc khác phạm vi dữ liệu.

## 2. Bộ dữ liệu dùng chung cho ba cách tính

Tình huống: nhóm BI cần kiểm tra measure **Net Revenue** của báo cáo bán hàng tháng 1 đến tháng 3/2026. Mỗi dòng là một giao dịch/đơn hàng; doanh thu đã là giá trị thuần VND theo quy ước nguồn, không cần tính lại chiết khấu hay thuế trong bài này.

Tạo bảng dữ liệu sau trong Excel hoặc nhập vào Power BI:

```csv
OrderID,OrderDate,RegionCode,ChannelCode,NetRevenueVND
OD-001,2026-01-03,BAC,WEB,450000
OD-002,2026-01-03,NAM,STORE,700000
OD-003,2026-01-10,BAC,WEB,0
OD-004,2026-02-01,TRUNG,WEB,520000
OD-005,2026-02-28,BAC,MOBILE,300000
OD-006,2026-03-02,NAM,WEB,620000
OD-007,2026-03-05,TRUNG,STORE,180000
OD-008,2026-03-08,BAC,STORE,230000
```

Các quy ước:

- `OrderID` là mã giao dịch duy nhất.
- `OrderDate` là ngày nghiệp vụ, định dạng ISO `yyyy-MM-dd`.
- `RegionCode` gồm `BAC`, `NAM`, `TRUNG`.
- `ChannelCode` gồm `WEB`, `STORE`, `MOBILE`.
- `NetRevenueVND` là số nguyên VND; giá trị 0 là hợp lệ.
- Không có dòng bị hủy hoặc hoàn tiền trong ví dụ; mọi dòng đều thuộc phạm vi kỳ kiểm tra.

### 2.1. Kiểm tra chất lượng đầu vào trước khi tính

Trước khi đối chiếu, xác nhận:

| Kiểm tra | Kết quả mong đợi |
| --- | ---: |
| Số dòng | 8 |
| OrderID duy nhất | 8 |
| OrderDate bị trống | 0 |
| NetRevenueVND null | 0 |
| NetRevenueVND có kiểu số nguyên | Có |
| Giá trị doanh thu bằng 0 | 1 dòng |

Nếu dữ liệu Excel và Power BI không giống nhau, việc so sánh công thức không còn ý nghĩa. Hãy dùng cùng một bản dữ liệu, cùng kỳ và cùng quy tắc loại trừ.

## 3. Tính tay để tạo kết quả kiểm soát độc lập

Trước khi viết công thức, cộng trực tiếp tám giá trị doanh thu:

450.000 + 700.000 + 0 + 520.000 + 300.000 + 620.000 + 180.000 + 230.000

**3.000.000 VND**

Đây là tổng kiểm soát toàn bộ bảng. Có thể tính thêm theo từng nhóm để dễ phát hiện sai lệch:

### 3.1. Tổng theo vùng

| RegionCode | Phép cộng | Net Revenue |
| --- | --- | ---: |
| BAC | 450.000 + 0 + 300.000 + 230.000 | 980.000 |
| NAM | 700.000 + 620.000 | 1.320.000 |
| TRUNG | 520.000 + 180.000 | 700.000 |
| **Tổng** | 980.000 + 1.320.000 + 700.000 | **3.000.000** |

### 3.2. Tổng theo tháng

| Tháng | Phép cộng | Net Revenue |
| --- | --- | ---: |
| 2026-01 | 450.000 + 700.000 + 0 | 1.150.000 |
| 2026-02 | 520.000 + 300.000 | 820.000 |
| 2026-03 | 620.000 + 180.000 + 230.000 | 1.030.000 |
| **Tổng** | 1.150.000 + 820.000 + 1.030.000 | **3.000.000** |

Tổng theo vùng và tổng theo tháng đều phải khớp tổng toàn bộ. Đây là hai phép đối chiếu độc lập theo chiều phân tích.

## 4. Đối chiếu trong Excel bằng SUM và SUMIFS

### 4.1. Tạo Excel Table

1. Dán dữ liệu vào một worksheet.
2. Chọn vùng dữ liệu và nhấn **Ctrl + T**.
3. Xác nhận bảng có header.
4. Đặt tên bảng trong Table Design là `tblSales`.
5. Đặt `OrderDate` thành Date và `NetRevenueVND` thành Number/Whole Number.

Excel Table giúp công thức dùng tên cột, tự mở rộng khi thêm dòng và dễ dùng trong PivotTable.

### 4.2. Tính tổng doanh thu

Trong một ô kiểm tra, nhập:

```excel
=SUM(tblSales[NetRevenueVND])
```

Kết quả mong đợi: **3.000.000**.

Đối chiếu với phép cộng tay ở phần 3. Nếu khác, kiểm tra vùng dữ liệu của bảng, dòng bị bỏ ngoài Table, ô doanh thu đang lưu dạng text hoặc phạm vi dữ liệu không giống nhau. Hàm SUM thông thường cộng toàn bộ giá trị số trong cột của Table, kể cả dòng đang bị ẩn bởi AutoFilter.

### 4.3. Tính tổng theo vùng bằng SUMIFS

Tạo danh sách vùng `BAC`, `NAM`, `TRUNG` ở cột A. Tại B2, nhập:

```excel
=SUMIFS(tblSales[NetRevenueVND],tblSales[RegionCode],A2)
```

Sao chép công thức xuống các dòng còn lại. Kết quả:

| RegionCode | Excel SUMIFS |
| --- | ---: |
| BAC | 980.000 |
| NAM | 1.320.000 |
| TRUNG | 700.000 |
| **Tổng** | **3.000.000** |

### 4.4. Tính tổng theo tháng

Tạo cột A chứa ngày đầu tháng dưới dạng Date:

- 01/01/2026
- 01/02/2026
- 01/03/2026

Tại B2, nhập:

```excel
=SUMIFS(
    tblSales[NetRevenueVND],
    tblSales[OrderDate],">="&A2,
    tblSales[OrderDate],"<"&EDATE(A2,1)
)
```

Sao chép xuống. Dùng khoảng nửa mở từ đầu tháng đến trước ngày đầu tháng kế tiếp để tránh nhầm ngày cuối tháng hoặc dữ liệu có phần thời gian nếu cột nguồn là datetime.

Kết quả mong đợi lần lượt là **1.150.000**, **820.000** và **1.030.000 VND**.

Excel có thể dùng dấu chấm phẩy thay dấu phẩy làm dấu phân cách tham số tùy thiết lập vùng. Nếu công thức báo lỗi cú pháp, thay dấu phân cách cho phù hợp; không đổi nội dung điều kiện.

### 4.5. Đối chiếu kết hợp vùng và tháng

Để kiểm tra một lát cắt có nhiều điều kiện, đặt mã vùng ở `A2` và ngày đầu tháng ở `B1`. Nhập:

```excel
=SUMIFS(
    tblSales[NetRevenueVND],
    tblSales[RegionCode],$A2,
    tblSales[OrderDate],">="&B$1,
    tblSales[OrderDate],"<"&EDATE(B$1,1)
)
```

Với `A2 = BAC` và `B1 = 01/02/2026`, kết quả phải là **300.000 VND**. Đây là phép kiểm tra cùng lúc điều kiện vùng và khoảng ngày, tương ứng với filter context kết hợp trong Power BI.

### 4.6. Đối chiếu bằng PivotTable

1. Chọn một ô trong `tblSales`.
2. Chọn **Insert → PivotTable**.
3. Kéo `RegionCode` vào Rows.
4. Kéo `NetRevenueVND` vào Values và xác nhận phép tổng hợp là **Sum**.
5. Tạo PivotTable thứ hai với `OrderDate` ở Rows; Group theo Years và Months nếu Excel hỗ trợ.
6. So sánh Grand Total và từng nhóm với bảng tính tay.

Nếu Excel tự chọn **Count** thay vì Sum, thường cột doanh thu đang được nhận diện là text hoặc chứa kiểu dữ liệu không đồng nhất. Sửa kiểu dữ liệu trước khi so sánh.

## 5. Tạo measure đầu tiên trong Power BI

### 5.1. Nạp cùng dữ liệu

1. Mở Power BI Desktop.
2. Chọn **Home → Enter data** hoặc lấy đúng file Excel chứa `tblSales`.
3. Đặt tên bảng là `FactSales`.
4. Kiểm tra kiểu dữ liệu trong Model/Data view:
   - `OrderID`: Text.
   - `OrderDate`: Date.
   - `RegionCode`: Text.
   - `ChannelCode`: Text.
   - `NetRevenueVND`: Whole number.
5. Xác nhận bảng có 8 dòng và không có dòng nào bị loại khỏi quá trình load.

### 5.2. Tạo measure Net Revenue

Chọn bảng `FactSales`, chọn **Modeling → New measure** và nhập:

```dax
Net Revenue =
SUM ( FactSales[NetRevenueVND] )
```

Measure này cộng các giá trị trong cột `NetRevenueVND` của những dòng đang nằm trong filter context hiện tại. Nó không lưu một giá trị cố định cho từng dòng; Power BI tính lại measure theo visual, slicer, filter và quan hệ đang tác động.

Đặt format là Whole number hoặc Currency phù hợp, dùng đơn vị VND trong tiêu đề/format của báo cáo. Không chia cho 1.000 hay 1.000.000 nếu chưa ghi rõ đơn vị hiển thị.

### 5.3. Measure khác calculated column như thế nào?

| Đặc điểm | Measure | Calculated column |
| --- | --- | --- |
| Tính khi nào | Khi truy vấn visual hoặc biểu thức cần giá trị | Khi model tính toán/refresh |
| Kết quả | Một giá trị theo filter context | Một giá trị cho mỗi dòng |
| Lưu trong model | Lưu định nghĩa, kết quả được tính theo ngữ cảnh | Lưu giá trị cột đã tính |
| Ví dụ | `Net Revenue = SUM(FactSales[NetRevenueVND])` | `MonthStart = DATE(YEAR(FactSales[OrderDate]),MONTH(FactSales[OrderDate]),1)` |

Đối với tổng doanh thu, dùng measure vì kết quả cần thay đổi theo vùng, tháng, kênh và các bộ lọc của report.

### 5.4. Tạo cột tháng để kiểm tra theo tháng

Để nhóm giao dịch theo tháng trong bài thực hành, tạo calculated column:

```dax
MonthStart =
DATE (
    YEAR ( FactSales[OrderDate] ),
    MONTH ( FactSales[OrderDate] ),
    1
)
```

Đặt kiểu dữ liệu là Date và format `yyyy-MM`. Đây là cột phân nhóm cho ví dụ nhỏ; trong mô hình sản xuất, nên dùng Date dimension dùng chung thay vì phụ thuộc vào cột tháng riêng trong fact.

## 6. Đối chiếu measure trong report bằng Card và Matrix

### 6.1. Card tổng doanh thu

1. Tạo một Card visual.
2. Kéo measure `[Net Revenue]` vào Fields/Data.
3. Không áp dụng filter nào ngoài phạm vi dữ liệu bài thực hành.
4. Kiểm tra Card hiển thị **3.000.000 VND**.

Đây là phép đối chiếu đầu tiên với `SUM(tblSales[NetRevenueVND])` trong Excel và phép cộng tay. Nếu ba kết quả giống nhau, tổng thể đang khớp; vẫn cần kiểm tra theo chiều phân tích để phát hiện sai quan hệ hoặc phân nhóm.

### 6.2. Matrix theo vùng và tháng

Để tạo matrix cho bài học, có thể tạo hai dimension nhỏ:

Tạo từng bảng bằng thao tác **Modeling → New table** riêng; mỗi biểu thức dưới đây là một calculated table độc lập, không dán cả hai biểu thức vào cùng một lần tạo bảng.

```dax
DimRegion =
DISTINCT ( FactSales[RegionCode] )
```

```dax
DimMonth =
DISTINCT ( FactSales[MonthStart] )
```

Tạo quan hệ one-to-many:

- `DimRegion[RegionCode]` → `FactSales[RegionCode]`.
- `DimMonth[MonthStart]` → `FactSales[MonthStart]`.

Trong Matrix visual:

- Rows: `DimRegion[RegionCode]`.
- Columns: `DimMonth[MonthStart]`.
- Values: `[Net Revenue]`.

Kết quả có dữ liệu:

| RegionCode | 2026-01 | 2026-02 | 2026-03 | Tổng vùng |
| --- | ---: | ---: | ---: | ---: |
| BAC | 450.000 | 300.000 | 230.000 | 980.000 |
| NAM | 700.000 | — | 620.000 | 1.320.000 |
| TRUNG | — | 520.000 | 180.000 | 700.000 |
| **Tổng tháng** | **1.150.000** | **820.000** | **1.030.000** | **3.000.000** |

Dấu `—` biểu thị không có dòng giao dịch phù hợp trong tổ hợp vùng/tháng đó; measure gốc có thể trả BLANK. Nếu bật **Show items with no data** hoặc dùng dimension đầy đủ, các tổ hợp không có giao dịch có thể được hiển thị.

### 6.3. Phân biệt 0 với không có dòng

Trong dữ liệu có một giao dịch BAC ngày 10/01 với doanh thu bằng 0. Đây là dòng giao dịch hợp lệ và có giá trị doanh thu 0. Ngược lại, tổ hợp TRUNG/2026-01 không có dòng giao dịch nào.

Có thể tạo measure đếm dòng:

```dax
Transaction Rows =
COUNTROWS ( FactSales )
```

Khi filter tới BAC/2026-01, measure đếm dòng trả về 2; một trong hai dòng có doanh thu 0. Với TRUNG/2026-01, không có dòng nên measure có thể trả BLANK. Không gộp hai tình huống thành một khái niệm chất lượng dữ liệu.

Nếu yêu cầu trình bày cần hiển thị 0 thay cho BLANK, tạo measure trình bày riêng:

```dax
Net Revenue Display =
COALESCE ( [Net Revenue], 0 )
```

Giữ `[Net Revenue]` làm measure đối chiếu gốc. Dùng `[Net Revenue Display]` cho visual cần số 0 ở tổ hợp không có dòng, đồng thời giữ measure đếm dòng để người dùng phân biệt không có giao dịch với giao dịch doanh thu bằng 0.

## 7. Kiểm tra filter context bằng các tình huống cụ thể

Measure `SUM` không đổi công thức khi người dùng chọn vùng hoặc tháng. Filter context làm thay đổi tập dòng mà `SUM` nhìn thấy.

| Bộ lọc đang áp dụng | Dòng được tính | Kết quả mong đợi |
| --- | --- | ---: |
| Không có filter | Cả 8 dòng | 3.000.000 |
| RegionCode = BAC | OD-001, OD-003, OD-005, OD-008 | 980.000 |
| RegionCode = NAM | OD-002, OD-006 | 1.320.000 |
| RegionCode = TRUNG | OD-004, OD-007 | 700.000 |
| Tháng 2026-02 | OD-004, OD-005 | 820.000 |
| BAC và tháng 2026-02 | OD-005 | 300.000 |
| ChannelCode = WEB | OD-001, OD-003, OD-004, OD-006 | 1.590.000 |

Kiểm tra từng trường hợp bằng cách chọn slicer hoặc filter pane trong Power BI rồi so với công thức SUMIFS tương ứng trong Excel. Khi chọn nhiều filter, chúng cùng tác động lên tập dòng theo quan hệ và logic filter của model.

## 8. Bảng đối chiếu Excel và Power BI

Sau khi tính xong, ghi kết quả vào một bảng kiểm soát:

| Phạm vi | Tính tay | Excel | Power BI | Kết quả |
| --- | ---: | ---: | ---: | --- |
| Toàn bộ dữ liệu | 3.000.000 | 3.000.000 | 3.000.000 | Khớp |
| BAC | 980.000 | 980.000 | 980.000 | Khớp |
| NAM | 1.320.000 | 1.320.000 | 1.320.000 | Khớp |
| TRUNG | 700.000 | 700.000 | 700.000 | Khớp |
| 2026-01 | 1.150.000 | 1.150.000 | 1.150.000 | Khớp |
| 2026-02 | 820.000 | 820.000 | 820.000 | Khớp |
| 2026-03 | 1.030.000 | 1.030.000 | 1.030.000 | Khớp |

Đối chiếu tổng thể là cần thiết nhưng chưa đủ. Nếu tổng chung khớp nhưng vùng BAC thiếu 100.000 và NAM thừa 100.000, tổng vẫn bằng nhau nhưng phân bổ sai. Vì vậy phải đối chiếu theo ít nhất một vài chiều nghiệp vụ quan trọng.

## 9. Điều tra khi kết quả không khớp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Excel 3.000.000, Power BI thấp hơn | Có dòng không load hoặc bị filter | So số dòng, xem Power Query filters và report/page/visual filters |
| Power BI cao hơn Excel | Fact bị nhân bản do merge hoặc quan hệ | Kiểm tra OrderID duy nhất, row count trước/sau merge và grain |
| Tổng khớp nhưng theo vùng lệch | RegionCode bị chuẩn hóa sai hoặc dimension mapping sai | So từng OrderID và mã vùng gốc |
| Tháng bị lệch | OrderDate sai kiểu, sai timezone hoặc nhóm tháng sai | Kiểm tra kiểu Date/DateTime và MonthStart |
| Excel SUMIFS bằng 0 | Criteria date/text hoặc vùng điều kiện sai | Kiểm tra kiểu cột, ngày đầu tháng và mã vùng |
| Power BI trả BLANK | Không có dòng trong filter context hoặc quan hệ không lọc được fact | Kiểm tra dimension relationship, active state và filter direction |
| Power BI trả 0 nhưng không có giao dịch | Measure dùng COALESCE | Xem [Net Revenue] và [Transaction Rows] riêng |
| Card đúng, Matrix sai | Trường hàng/cột hoặc quan hệ dimension sai | Kiểm tra dimension, relationship và filter context của visual |

### 9.1. Quy trình xử lý sai lệch

1. Chốt cùng một bản dữ liệu và phạm vi ngày cho Excel lẫn Power BI.
2. So sánh số dòng và danh sách OrderID để tìm dòng thiếu/thừa.
3. Kiểm tra kiểu dữ liệu của ngày và doanh thu.
4. Kiểm tra các filter trong Power Query, report, page và visual.
5. Kiểm tra quan hệ và khóa dimension.
6. So sánh từng nhóm vùng/tháng, sau đó drill-through tới OrderID.
7. Chỉ sửa measure sau khi xác định nguyên nhân; không thêm điều chỉnh số học để ép tổng khớp.

## 10. Bài thực hành: xác nhận measure Net Revenue

**Tình huống:** bạn nhận bảng tám giao dịch ở phần 2 và cần xác nhận measure `[Net Revenue]` trước khi đưa vào report doanh thu quý I/2026.

**Yêu cầu:**

1. Nhập dữ liệu vào Excel Table tên `tblSales` và Power BI table tên `FactSales`.
2. Kiểm tra 8 dòng, 8 OrderID duy nhất, không có ngày null và cột doanh thu là số nguyên.
3. Tính tổng bằng phép cộng tay và Excel `SUM`.
4. Dùng `SUMIFS` tính tổng theo vùng và tháng.
5. Tạo measure DAX `[Net Revenue] = SUM(FactSales[NetRevenueVND])`.
6. Tạo Card tổng và Matrix theo vùng/tháng; đối chiếu với kết quả Excel.
7. Lần lượt lọc BAC, NAM, TRUNG, tháng 2 và tổ hợp BAC/tháng 2.
8. Kiểm tra sự khác biệt giữa dòng có doanh thu 0 và tổ hợp không có dòng giao dịch.
9. Ghi kết quả vào bảng đối chiếu và nêu nguyên nhân nếu bất kỳ phạm vi nào không khớp.

### 10.1. Phần tự đối chiếu

- Tổng toàn bộ: **3.000.000 VND**.
- Theo vùng: BAC **980.000**, NAM **1.320.000**, TRUNG **700.000 VND**.
- Theo tháng: tháng 1 **1.150.000**, tháng 2 **820.000**, tháng 3 **1.030.000 VND**.
- Theo kênh: WEB **1.590.000**, STORE **1.110.000**, MOBILE **300.000 VND**.
- BAC và tháng 2: **300.000 VND**.
- Có 8 dòng giao dịch; một dòng có doanh thu 0. Tổ hợp không có dòng có thể trả BLANK ở measure gốc, còn measure COALESCE hiển thị 0.
- Nếu dữ liệu và filter giống nhau, kết quả tính tay, Excel và Power BI phải khớp ở mọi phạm vi trên.

**Ghi nhớ:** Measure SUM cộng cột doanh thu trong filter context hiện tại. Để tin cậy measure đầu tiên, hãy tính cùng chỉ số độc lập bằng phép cộng tay và Excel, đối chiếu tổng và các lát cắt nghiệp vụ, rồi kiểm tra filter, kiểu dữ liệu, quan hệ và grain khi có sai lệch. Giữ riêng BLANK và giá trị 0 để báo cáo phản ánh đúng việc có hay không có giao dịch.
