# Chọn chỉ tạo kết nối, nạp ra bảng hoặc nạp vào mô hình dữ liệu

Trong **Business Intelligence (BI)**, Power Query không chỉ giúp lấy và làm sạch dữ liệu. Sau khi biến đổi xong, bạn còn phải quyết định **kết quả truy vấn sẽ được đặt ở đâu**: chỉ giữ truy vấn để các truy vấn khác dùng, hiển thị thành một Excel Table trên worksheet, hay đưa dữ liệu vào Data Model để tạo quan hệ và measure. Chọn sai đích nạp có thể làm workbook nặng, tạo nhiều bản sao dữ liệu, khó kiểm soát refresh hoặc khiến bạn không thể xây mô hình BI như dự định.

Bài học thuộc chương **Nhập và biến đổi với Power Query** của module `BUSINESS_INTELLIGENCE`. Mục tiêu là giúp bạn hiểu ba lựa chọn phổ biến trong Excel Power Query:

- **Only Create Connection (Chỉ tạo kết nối):** lưu truy vấn/kết nối để tái sử dụng, không đổ kết quả thành bảng trên worksheet.
- **Table (Bảng):** nạp kết quả thành Excel Table để xem, lọc, dùng công thức và tham chiếu trực tiếp.
- **Add this data to the Data Model (Thêm dữ liệu vào Mô hình Dữ liệu):** nạp kết quả vào mô hình dữ liệu trong workbook để tạo quan hệ, measure DAX và PivotTable/PivotChart dựa trên mô hình.

Ba lựa chọn này không phải lúc nào cũng loại trừ nhau. Bạn có thể **chỉ tạo kết nối đồng thời thêm dữ liệu vào Data Model**, hoặc **nạp ra Table và đồng thời thêm cùng dữ liệu vào Data Model**. Hãy chọn đích theo cách báo cáo sẽ sử dụng dữ liệu.

Sau bài học, bạn có thể:

- Phân biệt truy vấn/kết nối, Excel Table và Data Model.
- Chọn đích nạp cho truy vấn staging, truy vấn dùng chung, bảng kiểm tra và bảng fact/dimension.
- Thực hiện **Close & Load To...** và cấu hình các lựa chọn trong hộp thoại Import Data.
- Kết hợp connection-only với Data Model khi không cần bảng hiển thị trên worksheet.
- Hiểu tác động đến refresh, kích thước workbook, quan hệ dữ liệu và PivotTable.
- Đối soát dữ liệu sau nạp và tránh nhầm việc ẩn worksheet với bảo mật dữ liệu.

## 1. Ba khái niệm cần phân biệt

### 1.1. Query và connection

**Query** là chuỗi bước Power Query dùng để lấy, làm sạch và biến đổi dữ liệu. Ví dụ: đọc file CSV, đổi kiểu ngày, loại dòng trống, chuẩn hóa mã khu vực và đổi tên cột.

**Connection** là thông tin kết nối gắn với truy vấn và nguồn dữ liệu, cùng cấu hình cần thiết để làm mới. Khi chọn Only Create Connection, truy vấn vẫn tồn tại trong workbook và xuất hiện trong danh sách **Queries & Connections**. Bạn có thể mở, chỉnh sửa, refresh hoặc tham chiếu truy vấn này từ truy vấn khác.

Only Create Connection có nghĩa là **không nạp kết quả thành một bảng worksheet**. Nó không có nghĩa là truy vấn bị xóa, không thể refresh hoặc dữ liệu nguồn không còn được truy cập.

### 1.2. Excel Table

Khi chọn **Table**, kết quả truy vấn được nạp thành một bảng có tiêu đề, bộ lọc và cấu trúc cột trên worksheet. Bạn có thể:

- Xem từng dòng và kiểm tra trực tiếp dữ liệu đã biến đổi.
- Dùng công thức Excel tham chiếu đến tên cột của Table.
- Tạo biểu đồ, PivotTable hoặc báo cáo dựa trên bảng.
- Chia sẻ một vùng dữ liệu rõ ràng cho người dùng cần kiểm tra.

Worksheet có giới hạn tối đa **1.048.576 dòng**. Một bảng lớn nạp ra worksheet làm tăng kích thước file và có thể khiến thao tác mở, lưu, lọc hoặc tính toán chậm hơn.

### 1.3. Data Model

**Data Model** là mô hình dữ liệu trong workbook Excel. Nó lưu các bảng dữ liệu đã nạp vào mô hình, cho phép tạo quan hệ giữa bảng, xây measure bằng DAX và dùng PivotTable/PivotChart để phân tích nhiều bảng cùng lúc.

Ví dụ mô hình bán hàng có:

- `FactSales`: các giao dịch bán hàng, mỗi dòng là một đơn hàng.
- `DimRegion`: danh mục khu vực, mỗi dòng là một khu vực.
- `DimDate`: danh mục ngày, mỗi dòng là một ngày.

Bạn có thể tạo quan hệ từ `DimRegion` sang `FactSales`, từ `DimDate` sang `FactSales`, sau đó dùng một measure doanh số để phân tích theo tháng hoặc khu vực.

Data Model không phải là một worksheet ẩn. Dữ liệu được nạp vào mô hình để PivotTable, Power Pivot và các công cụ trong workbook sử dụng. Mô hình có thể chứa nhiều bảng và quan hệ mà không cần hiển thị toàn bộ dữ liệu thành bảng trên sheet.

## 2. So sánh ba đích nạp

| Lựa chọn | Dữ liệu được đặt ở đâu? | Khi nào phù hợp? | Điểm cần chú ý |
|---|---|---|---|
| **Only Create Connection** | Truy vấn/kết nối trong workbook; không có bảng kết quả trên worksheet. | Truy vấn staging, truy vấn trung gian, nguồn cho các query khác. | Không thể nhìn toàn bộ kết quả trực tiếp trên sheet; muốn xem cần preview trong Power Query hoặc nạp qua query khác. |
| **Table** | Một Excel Table trên worksheet. | Bảng nhỏ/vừa cần kiểm tra, công thức Excel, chia sẻ chi tiết hoặc báo cáo đơn giản. | Tốn không gian sheet; giới hạn số dòng worksheet; có thể tạo bản sao nếu đồng thời nạp Data Model. |
| **Data Model** | Các dòng được lưu trong mô hình dữ liệu của workbook. | Phân tích nhiều bảng, quan hệ 1-nhiều, measure DAX, PivotTable/PivotChart và dữ liệu lớn hơn khả năng trình bày tiện lợi trên sheet. | Cần hiểu mô hình, quan hệ và DAX; dung lượng vẫn phụ thuộc bộ nhớ, phiên bản Excel và môi trường. |

### 2.1. Có thể kết hợp các lựa chọn

Trong hộp thoại **Import Data**, tùy phiên bản Excel và loại truy vấn, bạn có thể chọn:

- `Table` và đánh dấu `Add this data to the Data Model`: cùng một kết quả được nạp ra worksheet và vào Data Model.
- `Only Create Connection` và đánh dấu `Add this data to the Data Model`: truy vấn không tạo bảng trên worksheet nhưng dữ liệu vẫn được nạp vào Data Model.
- `Only Create Connection` và không đánh dấu `Add this data to the Data Model`: chỉ giữ truy vấn/kết nối, không nạp kết quả vào hai đích đó.

Điểm này rất quan trọng: **connection-only không đồng nghĩa với Data Model**. Nếu muốn truy vấn staging không hiển thị trên sheet nhưng vẫn dùng bảng kết quả trong mô hình, hãy chọn cả Only Create Connection và Add this data to the Data Model.

## 3. Tình huống BI: báo cáo doanh số theo khu vực

Toàn bộ tên, dữ liệu và số liệu sau đây là **giả định để học**.

Nhóm BI nhận dữ liệu đơn hàng từ hệ thống bán hàng. Báo cáo cần phân tích doanh số theo khu vực, đồng thời giữ một bảng ngoại lệ để nhân viên vận hành kiểm tra các đơn không ở trạng thái `PAID`.

### 3.1. Dữ liệu đơn hàng đầu vào

| OrderID | BusinessDate | RegionKey | Status | NetSales (triệu VND) |
|---|---|---|---|---:|
| ORD-001 | 2026-07-01 | N | PAID | 120 |
| ORD-002 | 2026-07-02 | S | PAID | 180 |
| ORD-003 | 2026-07-03 | N | PAID | 90 |
| ORD-004 | 2026-07-04 | S | PAID | 110 |
| ORD-005 | 2026-07-05 | N | CANCELLED | 50 |
| ORD-006 | 2026-07-06 | S | REFUNDED | 70 |

Danh mục khu vực:

| RegionKey | RegionName |
|---|---|
| N | North |
| S | South |

KPI trong báo cáo là doanh số thuần của đơn `PAID`:

- 4 đơn `PAID`.
- North: **210 triệu VND**.
- South: **290 triệu VND**.
- Tổng doanh số `PAID`: **500 triệu VND**.
- Tổng của cả sáu dòng, bao gồm `CANCELLED` và `REFUNDED`: **620 triệu VND**.

Hai số tổng này khác nhau vì 120 triệu VND thuộc hai trạng thái không nằm trong KPI `PAID`. Giữ trạng thái trong fact giúp báo cáo có thể phân tích hoặc kiểm tra các đơn này khi cần.

### 3.2. Thiết kế các truy vấn

Tạo ba truy vấn trong Power Query:

| Tên truy vấn | Vai trò | Đích nạp đề xuất |
|---|---|---|
| `stg_Sales` | Đọc nguồn, chuẩn hóa kiểu dữ liệu, tên cột và mã khu vực. | **Only Create Connection** |
| `fact_Sales` | Tham chiếu `stg_Sales`, giữ các trường cần cho phân tích giao dịch. | **Only Create Connection** + **Add this data to the Data Model** |
| `audit_Exceptions` | Tham chiếu `stg_Sales`, lọc đơn có trạng thái khác `PAID` để nhân viên kiểm tra. | **Table** trên worksheet |

Tạo thêm truy vấn `dim_Region` từ danh mục khu vực và nạp vào Data Model. Nếu người dùng cần xem danh mục trực tiếp trên sheet, có thể chọn Table đồng thời thêm vào Data Model; nếu chỉ dùng làm dimension, không cần bảng worksheet.

Với thiết kế này:

- `stg_Sales` là truy vấn trung gian, không tạo bản sao hiển thị.
- `fact_Sales` được lưu trong Data Model để tạo quan hệ và measure.
- `audit_Exceptions` hiển thị thành bảng để đội vận hành kiểm tra.
- `dim_Region` cung cấp tên khu vực cho báo cáo.

## 4. Thực hiện Close & Load To...

Trong Excel:

1. Chọn dữ liệu nguồn và mở **Data → From Table/Range** hoặc tạo query từ nguồn phù hợp.
2. Thực hiện các bước biến đổi trong Power Query Editor.
3. Khi hoàn tất, mở **Home → Close & Load ▼**.
4. Chọn **Close & Load To...** để mở hộp thoại **Import Data**.
5. Chọn đích nạp phù hợp: Table, Only Create Connection và/hoặc Add this data to the Data Model.
6. Nếu chọn Table, chọn **New worksheet** hoặc **Existing worksheet** và chỉ định ô bắt đầu.
7. Nhấn **OK** và kiểm tra kết quả trong workbook.

Với query đã tồn tại, có thể mở **Data → Queries & Connections**, nhấp phải vào tên query và chọn **Load To...** để thay đổi đích nạp. Tên lệnh và vị trí có thể khác đôi chút theo phiên bản Excel.

### 4.1. Nạp truy vấn staging dưới dạng connection-only

Với `stg_Sales`:

1. Mở **Close & Load To...**.
2. Chọn **Only Create Connection**.
3. Không đánh dấu **Add this data to the Data Model** nếu staging chỉ là nguồn trung gian cho truy vấn khác.
4. Nhấn **OK**.

Kết quả: `stg_Sales` xuất hiện trong **Queries & Connections**, nhưng không có bảng dữ liệu `stg_Sales` trên worksheet và cũng không có bảng tương ứng trong Data Model.

Truy vấn khác vẫn có thể **Reference** `stg_Sales` trong Power Query. Khi nguồn thay đổi, thao tác Refresh All có thể làm mới chuỗi truy vấn phụ thuộc theo cấu hình refresh.

### 4.2. Nạp fact vào Data Model mà không tạo bảng worksheet

Với `fact_Sales`:

1. Chọn **Close & Load To...**.
2. Chọn **Only Create Connection**.
3. Đánh dấu **Add this data to the Data Model**.
4. Nhấn **OK**.

Kết quả: truy vấn vẫn được quản lý như một connection trong workbook; các dòng của `fact_Sales` được nạp vào Data Model, không xuất thành Excel Table trên worksheet.

Sau đó, vào **Power Pivot → Manage** (nếu phiên bản Excel có tab Power Pivot) hoặc tạo PivotTable sử dụng **This Workbook's Data Model**. Bạn có thể tạo quan hệ và measure trên mô hình.

### 4.3. Nạp bảng ngoại lệ ra worksheet

Với `audit_Exceptions`:

1. Chọn **Close & Load To...**.
2. Chọn **Table**.
3. Chọn **New worksheet**.
4. Không đánh dấu Add this data to the Data Model nếu bảng chỉ phục vụ kiểm tra thủ công và không cần tham gia mô hình.
5. Nhấn **OK**.

Kết quả là bảng hiển thị hai dòng ngoại lệ:

| OrderID | Status | NetSales (triệu VND) |
|---|---|---:|
| ORD-005 | CANCELLED | 50 |
| ORD-006 | REFUNDED | 70 |

Nhân viên vận hành có thể lọc, thêm ghi chú ở vùng riêng hoặc đối chiếu với hệ thống nguồn. Không nhập ghi chú thủ công vào các cột do Power Query quản lý nếu refresh có thể ghi đè nội dung đó; nên lưu phần xử lý ở một bảng riêng với khóa OrderID.

## 5. Nạp Table và Data Model cùng lúc

Đôi khi một bảng vừa cần xem chi tiết trên worksheet vừa cần tham gia mô hình. Khi đó:

1. Mở **Close & Load To...**.
2. Chọn **Table** và vị trí worksheet.
3. Đánh dấu **Add this data to the Data Model**.
4. Nhấn **OK**.

Kết quả có hai đích chứa dữ liệu: một Excel Table trên sheet và một bảng trong Data Model. Điều này hữu ích khi người dùng cần kiểm tra từng dòng, trong khi analyst vẫn cần quan hệ và measure.

Tuy nhiên, dữ liệu được lưu ở cả hai nơi có thể làm workbook lớn hơn. Không nên bật cả hai đích theo thói quen. Hãy hỏi: **người dùng có thực sự cần nhìn hoặc dùng công thức trên worksheet không?** Nếu không, nạp vào Data Model là đủ.

## 6. Dùng Data Model để tạo quan hệ và measure

Sau khi `fact_Sales` và `dim_Region` đã được thêm vào Data Model:

### 6.1. Tạo quan hệ

Tạo quan hệ một-nhiều:

`dim_Region[RegionKey] (1) → fact_Sales[RegionKey] (*)`

Điều kiện:

- `dim_Region[RegionKey]` phải duy nhất.
- Mỗi giá trị `fact_Sales[RegionKey]` phải tìm thấy trong dimension hoặc được xử lý như khóa chưa xác định theo quy tắc mô hình.
- Hai cột khóa phải có kiểu dữ liệu tương thích.
- Không tạo quan hệ nhiều-nhiều chỉ để che lỗi trùng khóa trong dimension.

Nếu có bảng lịch `dim_Date`, có thể tạo quan hệ:

`dim_Date[Date] (1) → fact_Sales[BusinessDate] (*)`

Mỗi dòng fact là một đơn hàng; mỗi dòng dimension là một khu vực hoặc một ngày. Đây là mô hình dạng sao (star schema) cơ bản.

### 6.2. Tạo measure DAX

Trong Data Model, tạo measure:

```dax
Paid Sales :=
CALCULATE(
    SUM(fact_Sales[NetSales]),
    fact_Sales[Status] = "PAID"
)
```

Measure chỉ cộng doanh số của đơn `PAID`. Khi đặt `dim_Region[RegionName]` vào Rows và `Paid Sales` vào Values, kết quả:

| Khu vực | Paid Sales (triệu VND) |
|---|---:|
| North | **210** |
| South | **290** |
| **Tổng** | **500** |

Nếu muốn xem toàn bộ trạng thái, tạo thêm measure:

```dax
All Status Net Sales :=
SUM(fact_Sales[NetSales])
```

Kết quả của measure này là **620 triệu VND**. Việc tách measure giúp người dùng hiểu vì sao doanh số toàn bộ giao dịch khác KPI doanh số đã thanh toán.

## 7. Query staging và query tham chiếu

Một quy trình có nhiều bước nên chia thành truy vấn trung gian và truy vấn đầu ra:

```mermaid
flowchart TD
    A[CSV / Excel / database] --> B[stg_Sales]
    B -->|Reference| C[fact_Sales]
    B -->|Reference + Filter| D[audit_Exceptions]
    E[Region source] --> F[dim_Region]
    C --> G[Data Model]
    F --> G
    D --> H[Worksheet Table]
    G --> I[PivotTable / DAX / Dashboard]
```

**Reference** tạo truy vấn mới dựa trên kết quả của truy vấn hiện có. Điều này giúp giữ một nơi xử lý các bước chung như chuẩn hóa tên cột và kiểu dữ liệu. Query staging thường chỉ cần connection-only; query cuối cùng được nạp vào đúng nơi tiêu thụ.

### 7.1. Vì sao không nạp mọi query ra worksheet?

Nếu nạp `stg_Sales`, `fact_Sales`, `audit_Exceptions` và các query trung gian ra nhiều sheet, workbook có thể lưu nhiều bản sao gần giống nhau. Điều này:

- Làm tăng dung lượng file.
- Tạo thêm vùng người dùng có thể vô tình sửa hoặc tham chiếu nhầm.
- Làm workbook có nhiều bảng khó quản lý.
- Tăng thời gian refresh và tính toán nếu có nhiều bảng lớn.

Chỉ nạp ra worksheet những bảng mà người dùng cần xem, kiểm tra hoặc dùng công thức trực tiếp. Các bước trung gian nên là connection-only nếu không cần một đích dữ liệu khác.

## 8. Refresh và tác động của đích nạp

Đích nạp không làm thay đổi logic biến đổi của query, nhưng quyết định nơi kết quả được cập nhật khi refresh.

| Đích nạp | Khi Refresh | Cần kiểm tra |
|---|---|---|
| Only Create Connection | Làm mới truy vấn/kết nối và kết quả phục vụ các query phụ thuộc theo cấu hình. | Credential, privacy level, nguồn, query dependency và lỗi refresh. |
| Table | Cập nhật các dòng trong Excel Table được Power Query quản lý. | Số dòng, schema, vị trí bảng, công thức bên ngoài và ghi chú thủ công. |
| Data Model | Cập nhật bảng tương ứng trong mô hình. | Số dòng, quan hệ, kiểu dữ liệu, measure và PivotTable cache sau refresh. |
| Table + Data Model | Cập nhật cả hai đích. | Đối chiếu hai nơi, dung lượng workbook và không tạo bản sao ngoài ý muốn. |

Chọn **Data → Refresh All** để làm mới các truy vấn/kết nối và các đối tượng phụ thuộc được cấu hình. Có thể đặt thuộc tính refresh theo query, ví dụ refresh khi mở file hoặc refresh nền, tùy phiên bản Excel và yêu cầu vận hành.

Không giả định mọi nguồn luôn refresh thành công. Kết nối có thể lỗi vì file nguồn đổi vị trí, credential hết hạn, quyền bị thu hồi, schema đổi hoặc mạng/API không khả dụng.

## 9. Chọn đích nạp theo nhu cầu báo cáo

| Nhu cầu | Đích nạp phù hợp | Lý do |
|---|---|---|
| Query đọc file nguồn, làm sạch tên cột để query khác dùng | **Only Create Connection** | Là bước trung gian, không cần hiển thị kết quả. |
| Bảng danh sách lỗi cần nhân viên xem và xử lý | **Table** | Người dùng cần xem từng dòng và lọc. |
| Fact giao dịch dùng nhiều dimension, measure DAX | **Only Create Connection + Data Model** | Dữ liệu nằm trong mô hình, không cần thêm bảng sheet. |
| Dimension khu vực dùng trong PivotTable | **Data Model** | Cần quan hệ với fact; chỉ nạp Table nếu có nhu cầu xem riêng. |
| Bảng tra cứu nhỏ dùng công thức Excel trực tiếp | **Table** | Công thức và người dùng cần tham chiếu vùng bảng. |
| Bảng vừa cần kiểm tra chi tiết vừa cần quan hệ mô hình | **Table + Data Model** | Hai nhóm người dùng có hai cách sử dụng khác nhau. |
| Dữ liệu lớn hơn mức tiện lợi để hiển thị trên sheet | **Data Model**, nếu phù hợp dung lượng và phiên bản | Tránh giới hạn dòng worksheet; vẫn phải quản lý bộ nhớ và hiệu năng. |

### 9.1. Cây quyết định nhanh

```mermaid
flowchart TD
    A[Query đã biến đổi xong] --> B{Có cần xem từng dòng trên worksheet?}
    B -- Có --> C{Có cần quan hệ / DAX / mô hình nhiều bảng?}
    C -- Có --> D[Table + Add to Data Model]
    C -- Không --> E[Table]
    B -- Không --> F{Có cần tham gia Data Model?}
    F -- Có --> G[Only Create Connection + Add to Data Model]
    F -- Không --> H[Only Create Connection]
```

Đây là quy tắc chọn đích ban đầu. Với báo cáo cụ thể, vẫn phải cân nhắc số dòng, người dùng, công thức phụ thuộc, quyền truy cập và khả năng refresh.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Only Create Connection nghĩa là không lưu query. | Query vẫn tồn tại trong workbook và có thể refresh hoặc được query khác tham chiếu. |
| Connection-only tự động có mặt trong Data Model. | Không. Muốn có dữ liệu trong model phải đánh dấu Add this data to the Data Model. |
| Add to Data Model luôn tạo một Table trên worksheet. | Không. Có thể chọn Only Create Connection đồng thời thêm dữ liệu vào Data Model. |
| Table và Data Model là hai tên gọi của cùng một nơi. | Table là bảng trên worksheet; Data Model là mô hình dữ liệu trong workbook. |
| Nạp Table là đủ để tạo quan hệ nhiều bảng trong Power Pivot. | Để dùng quan hệ và measure DAX trong Data Model, bảng cần được nạp vào model. |
| Chọn Data Model là dữ liệu không tốn bộ nhớ. | Data Model vẫn chiếm tài nguyên; nén tốt không có nghĩa dung lượng vô hạn. |
| Ẩn sheet hoặc chỉ nạp connection-only giúp bảo mật nguồn. | Không. Quyền file, quyền truy cập nguồn và dữ liệu đã nạp mới quyết định ai có thể xem. |
| Refresh All bảo đảm tất cả dữ liệu mới đã hợp lệ. | Refresh chỉ cập nhật; vẫn cần kiểm tra lỗi, số dòng, khóa và tổng. |
| Nạp cả Table và Model luôn tốt hơn. | Chỉ dùng khi thật sự cần hai đích; nếu không, có thể làm workbook nặng hơn. |

## 11. Quyền truy cập và bảo vệ dữ liệu

Đích nạp là quyết định về **cách sử dụng dữ liệu**, không phải cơ chế bảo mật.

- Người có quyền mở workbook có thể xem dữ liệu được nạp vào Table hoặc Data Model theo khả năng của Excel và workbook.
- Only Create Connection không bảo đảm người dùng workbook không thể truy cập nguồn hoặc query; quyền nguồn, credential và quyền chỉnh sửa workbook vẫn quan trọng.
- Ẩn worksheet, ẩn query hoặc không nạp ra sheet không phải biện pháp bảo mật để che dữ liệu nhạy cảm.
- Không đưa dữ liệu lương, thông tin cá nhân hoặc trường hạn chế vào workbook chia sẻ cho nhóm không có quyền xem.
- Nếu nguồn có nhiều nhóm quyền, tạo nguồn xuất bản đã giảm thiểu dữ liệu hoặc dùng nền tảng có kiểm soát truy cập phù hợp.

Đặc biệt, nếu workbook có chứa dữ liệu trong Data Model, người dùng được cấp workbook có thể phân tích dữ liệu đó qua PivotTable hoặc các tính năng phù hợp. Đừng coi việc không nhìn thấy bảng trên worksheet là dữ liệu đã được bảo vệ.

## 12. Bài tập thực hành

Dùng bộ dữ liệu sáu đơn ở mục 3.1, danh mục hai khu vực North/South và yêu cầu:

- `stg_Sales`: chuẩn hóa dữ liệu nguồn.
- `fact_Sales`: giữ toàn bộ trạng thái giao dịch để phân tích.
- `dim_Region`: danh mục khu vực.
- `audit_Exceptions`: các đơn có trạng thái khác `PAID`.

Tự trả lời trước khi xem đáp án:

1. `stg_Sales` nên nạp vào đâu nếu chỉ làm nguồn cho các query khác?
2. `fact_Sales` cần dùng quan hệ và measure DAX nhưng không cần bảng hiển thị trên sheet. Chọn cấu hình nào trong Import Data?
3. `audit_Exceptions` cần cho nhân viên xem và lọc từng dòng. Nên chọn đích nào?
4. Nếu `dim_Region` tham gia quan hệ với `fact_Sales`, nó cần được nạp vào đâu?
5. Giải thích sự khác nhau giữa Only Create Connection và Only Create Connection kèm Add this data to the Data Model.
6. Nếu chọn Table và đồng thời Add this data to the Data Model, dữ liệu sẽ xuất hiện ở đâu?
7. Tính Paid Sales theo North, South và tổng. Vì sao tổng mọi trạng thái khác Paid Sales?
8. Nếu người dùng chỉ cần xem báo cáo tổng hợp, có nên cấp quyền Editor trên workbook chỉ vì họ cần refresh không? Giải thích theo quy trình vận hành.
9. Vì sao không nên nạp tất cả query staging và query trung gian thành Table?
10. Sau Refresh All, nêu ít nhất bốn kiểm tra cần thực hiện trước khi công bố báo cáo.

### Đáp án tự đối chiếu

1. **Only Create Connection**, không thêm Data Model nếu staging chỉ là nguồn trung gian.
2. Chọn **Only Create Connection** và đánh dấu **Add this data to the Data Model**. Kết quả vào mô hình nhưng không tạo Table trên worksheet.
3. Chọn **Table**, nạp ra worksheet mới để nhân viên xem và lọc.
4. Nạp `dim_Region` vào **Data Model** để tạo quan hệ với `fact_Sales`. Có thể nạp thêm Table nếu có nhu cầu xem trực tiếp.
5. Lựa chọn thứ nhất chỉ giữ query/connection; lựa chọn thứ hai còn nạp dữ liệu của query vào Data Model để tạo quan hệ, measure và PivotTable.
6. Có cả Excel Table trên worksheet và bảng tương ứng trong Data Model.
7. North **210**, South **290**, tổng **500 triệu VND**. Tổng mọi trạng thái là **620 triệu VND**, gồm thêm 50 `CANCELLED` và 70 `REFUNDED`.
8. **Không mặc nhiên.** Chỉ cấp Editor khi người đó cần sửa query hoặc workbook và được phép làm vậy. Có thể thiết kế quy trình refresh do owner/analyst vận hành, còn người xem chỉ nhận Viewer.
9. Tạo nhiều bản sao dữ liệu, tăng dung lượng workbook, khó quản lý vùng dữ liệu và có thể làm chậm refresh/tính toán.
10. Ví dụ: trạng thái refresh không lỗi; số dòng và schema đúng; khóa không trùng; kiểu ngày/số đúng; quan hệ dimension-fact hợp lệ; tổng Paid Sales bằng 500; PivotTable cập nhật; bảng ngoại lệ có đúng hai đơn.

## 13. Checklist trước khi chọn Load To

| Hạng mục | Câu hỏi nghiệm thu |
|---|---|
| **Mục đích truy vấn** | Đây là staging, bảng cho người xem, fact hay dimension? |
| **Worksheet** | Người dùng có cần xem từng dòng hoặc dùng công thức Excel trực tiếp không? |
| **Data Model** | Có cần quan hệ nhiều bảng, measure DAX hoặc PivotTable dựa trên mô hình không? |
| **Kết hợp đích** | Có lý do rõ để nạp đồng thời Table và Data Model không? |
| **Kích thước** | Số dòng có phù hợp worksheet, bộ nhớ và hiệu năng workbook không? |
| **Query dependency** | Các truy vấn khác có tham chiếu staging connection-only không? |
| **Refresh** | Đã xác định ai refresh, nguồn dùng credential nào và cách xử lý lỗi chưa? |
| **Đối soát** | Số dòng, khóa, tổng và trạng thái đã khớp số kiểm soát chưa? |
| **Bảo mật** | Người nhận workbook có được phép xem mọi dữ liệu đã nạp vào sheet/model không? |
| **Vận hành** | Có owner, hướng dẫn refresh và quy trình thay đổi schema không? |

**Ghi nhớ:** Chọn **Only Create Connection** cho truy vấn trung gian không cần hiển thị; chọn **Table** khi người dùng cần xem, lọc hoặc dùng công thức trên worksheet; chọn **Add this data to the Data Model** khi cần quan hệ, DAX và PivotTable trên nhiều bảng. Có thể kết hợp connection-only với Data Model để giữ workbook gọn mà vẫn phân tích được, hoặc kết hợp Table với Data Model khi thật sự cần cả hai cách sử dụng. Đích nạp quyết định nơi dữ liệu được lưu và sử dụng; kiểm tra quyền, refresh và đối soát vẫn là trách nhiệm riêng của quy trình BI.
