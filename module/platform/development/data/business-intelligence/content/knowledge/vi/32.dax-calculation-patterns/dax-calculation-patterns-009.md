# Dùng TREATAS để áp dụng lựa chọn từ bảng không có quan hệ vật lý

## 1. Khi nào cần TREATAS?

Trong một báo cáo bán hàng, người dùng muốn chọn vùng trên một slicer riêng, nhưng bảng lựa chọn này không có quan hệ vật lý với mô hình dữ liệu. Có thể đó là bảng chọn được tạo riêng để thử kịch bản, bảng mã nhận từ một file khác, hoặc một bộ lọc cần áp dụng có điều kiện cho một measure. Nếu chỉ đặt cột của bảng rời vào slicer, lựa chọn sẽ không tự lọc bảng giao dịch.

`TREATAS` giải quyết tình huống này bằng cách lấy một tập giá trị từ một biểu thức bảng rồi áp dụng chúng như bộ lọc lên cột của một bảng khác. DAX tạo một **quan hệ ảo trong phép tính của measure**; mô hình không cần tạo relationship vật lý giữa hai bảng.

Trong **BUSINESS_INTELLIGENCE**, các measure phải phản ánh đúng quy tắc phân tích và phản ứng đúng với bộ lọc ngày, vùng, kênh hoặc kịch bản. Bài học thuộc chương **Mẫu tính DAX**, tập trung dùng `TREATAS` để chuyển lựa chọn vùng từ một bảng disconnected sang dimension vùng, trong khi vẫn giữ bộ lọc thời gian và các bộ lọc khác.

Sau bài học, người học có thể:

1. Giải thích bảng disconnected và quan hệ ảo trong DAX.
2. Hiểu cú pháp `TREATAS(table_expression, target_column...)`.
3. Tạo bảng lựa chọn không có relationship vật lý.
4. Dùng `VALUES` để lấy một hoặc nhiều giá trị được chọn.
5. Áp dụng lựa chọn lên dimension đích bằng `CALCULATE` và `TREATAS`.
6. Giữ bộ lọc ngày và các dimension khác trong cùng phép tính.
7. Kiểm tra trường hợp chọn một vùng, nhiều vùng, chọn tất cả hoặc xóa lựa chọn.
8. Xử lý giá trị không khớp, sai kiểu dữ liệu và lỗi do đặt nhầm cột trong visual.

## 2. Dữ liệu và mô hình bán hàng

Tình huống: nhóm BI có báo cáo doanh thu theo vùng và tháng. Mỗi dòng trong `FactSales` là một giao dịch; doanh thu thuần được lưu ở cột `NetRevenueVND`.

Tạo bảng giao dịch:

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

Tạo dimension vùng:

```dax
DimRegion =
DATATABLE (
    "RegionCode", STRING,
    "RegionName", STRING,
    {
        { "BAC", "Bắc" },
        { "NAM", "Nam" },
        { "TRUNG", "Trung" }
    }
)
```

`DimDate` là bảng ngày liên tục từ 01/01/2026 đến 31/03/2026, có một dòng cho mỗi ngày và cột `Date` kiểu Date.

### 2.1. Tạo các quan hệ vật lý của mô hình

Trong Model view, tạo hai relationship active, one-to-many, lọc một chiều từ dimension sang fact:

- `DimDate[Date]` (1) → `FactSales[OrderDate]` (*).
- `DimRegion[RegionCode]` (1) → `FactSales[RegionCode]` (*).

Các quan hệ này là cấu trúc vật lý bình thường của mô hình sao. Bảng `RegionSelector` sẽ được tạo ở phần sau và **không có relationship** tới `DimRegion` hoặc `FactSales`.

### 2.2. Kết quả kiểm soát nguồn

| Vùng | Tháng 1 | Tháng 2 | Tháng 3 | Tổng |
| --- | ---: | ---: | ---: | ---: |
| Bắc | 450.000 | 300.000 | 230.000 | 980.000 |
| Nam | 700.000 | 0 | 620.000 | 1.320.000 |
| Trung | 0 | 520.000 | 180.000 | 700.000 |
| **Tổng** | **1.150.000** | **820.000** | **1.030.000** | **3.000.000** |

Trong bảng, số 0 ở một tổ hợp vùng/tháng có thể biểu thị không có giao dịch; dữ liệu cũng có một giao dịch OD-003 với doanh thu thực tế bằng 0. Measure gốc có thể trả `BLANK()` cho tổ hợp không có dòng.

## 3. Tạo measure doanh thu cơ sở

Chọn bảng `FactSales`, vào **Modeling → New measure**:

```dax
Net Revenue =
SUM ( FactSales[NetRevenueVND] )
```

Đây là measure cơ sở để kiểm tra mô hình trước khi thêm bảng lựa chọn:

- Không có bộ lọc: 3.000.000 VND.
- Vùng Bắc: 980.000 VND.
- Vùng Nam: 1.320.000 VND.
- Vùng Trung: 700.000 VND.
- Tháng 2: 820.000 VND.

Nếu measure cơ sở không khớp tổng nguồn, cần sửa dữ liệu, kiểu cột hoặc quan hệ trước khi điều tra `TREATAS`.

## 4. Tạo bảng lựa chọn vùng không có relationship

### 4.1. Tạo RegionSelector

Chọn **Modeling → New table** và nhập:

```dax
RegionSelector =
SELECTCOLUMNS (
    DimRegion,
    "SelectedRegionCode", DimRegion[RegionCode],
    "RegionLabel", DimRegion[RegionName]
)
```

Bảng `RegionSelector` sao chép mã và tên vùng từ `DimRegion` tại thời điểm model refresh. Các cột được đặt tên khác để dễ nhận diện vai trò bảng chọn và giảm nguy cơ Power BI tự nhận diện quan hệ theo tên cột giống nhau.

### 4.2. Giữ bảng ở trạng thái disconnected

Trong Model view:

1. Xác nhận `RegionSelector` không có đường relationship tới `DimRegion` hoặc `FactSales`.
2. Nếu Power BI tự tạo relationship, chọn và xóa relationship đó.
3. Không nối `RegionSelector[SelectedRegionCode]` với `DimRegion[RegionCode]`.
4. Dùng `RegionSelector[RegionLabel]` làm trường trong slicer.

Nếu có relationship vật lý, slicer có thể lọc model trực tiếp và không còn minh họa đúng mục tiêu của bài. `TREATAS` sẽ thực hiện việc chuyển lựa chọn bên trong measure.

### 4.3. Vì sao cần bảng disconnected?

Một bảng lựa chọn riêng hữu ích khi:

- Muốn một slicer chỉ tác động tới một số measure, không lọc toàn bộ report.
- Muốn so sánh một nhóm vùng được chọn với tổng của nhóm khác.
- Muốn tạo lựa chọn kịch bản mà không thay đổi quan hệ vật lý của model.
- Muốn ánh xạ giá trị từ bảng ngoài vào dimension đích trong một phép tính.

Đổi lại, measure nào cần nhận lựa chọn phải chủ động dùng `TREATAS`. Những measure khác không tự động bị slicer disconnected tác động.

## 5. Hiểu cú pháp TREATAS

Cú pháp khái quát:

```dax
TREATAS (
    <table_expression>,
    <target_column_1>,
    [<target_column_2>, ...]
)
```

Ý nghĩa:

- `table_expression` trả về một bảng có một hoặc nhiều cột giá trị.
- Mỗi cột trong biểu thức được ánh xạ theo thứ tự tới một cột đích tương ứng.
- Số cột nguồn và số cột đích phải bằng nhau.
- Kiểu dữ liệu của cột nguồn nên tương thích với cột đích.
- Giá trị không tồn tại trong cột đích sẽ bị bỏ qua, không tạo thêm thành viên mới trong dimension.

Ví dụ đơn giản:

```dax
TREATAS (
    VALUES ( RegionSelector[SelectedRegionCode] ),
    DimRegion[RegionCode]
)
```

`VALUES` trả về tập mã vùng đang được chọn từ slicer. `TREATAS` áp dụng tập mã đó như bộ lọc lên `DimRegion[RegionCode]`. Relationship vật lý giữa hai bảng không được tạo ra; bộ lọc ảo chỉ có hiệu lực trong phép tính sử dụng biểu thức này.

## 6. Tạo measure áp dụng lựa chọn bằng TREATAS

Tạo measure:

```dax
Net Revenue by Selected Regions =
CALCULATE (
    [Net Revenue],
    TREATAS (
        VALUES ( RegionSelector[SelectedRegionCode] ),
        DimRegion[RegionCode]
    )
)
```

Khi người dùng chọn BAC và TRUNG trong slicer:

1. `VALUES(RegionSelector[SelectedRegionCode])` trả về bảng một cột gồm BAC và TRUNG.
2. `TREATAS` áp dụng hai mã này lên `DimRegion[RegionCode]`.
3. Relationship vật lý từ `DimRegion` tới `FactSales` truyền bộ lọc xuống các giao dịch.
4. `CALCULATE` tính lại `[Net Revenue]` trong filter context đã nhận bộ lọc vùng ảo.

### 6.1. Xử lý trường hợp không có lựa chọn

Nếu slicer không có filter, `VALUES` trả về tất cả mã đang có trong `RegionSelector`. Vì bảng này được tạo từ toàn bộ `DimRegion`, measure vẫn tính tất cả vùng.

Nếu muốn xử lý tường minh trạng thái chưa chọn và tránh phụ thuộc vào danh sách selector, có thể dùng:

```dax
Net Revenue by Selected Regions =
VAR HasSelection =
    ISFILTERED ( RegionSelector[RegionLabel] )
        || ISFILTERED ( RegionSelector[SelectedRegionCode] )
VAR SelectedCodes =
    VALUES ( RegionSelector[SelectedRegionCode] )
RETURN
    IF (
        HasSelection,
        CALCULATE (
            [Net Revenue],
            TREATAS (
                SelectedCodes,
                DimRegion[RegionCode]
            )
        ),
        [Net Revenue]
    )
```

Cách viết này trả về measure cơ sở khi không có filter trực tiếp trên các cột selector; khi người dùng chọn một hoặc nhiều vùng thì mới áp dụng `TREATAS`. Chọn một trong hai mẫu measure và đặt tên nhất quán, không tạo hai measure cùng tên trong model.

## 7. Dựng slicer và kiểm tra kết quả

### 7.1. Tạo slicer từ bảng disconnected

1. Thêm Slicer visual vào report.
2. Kéo `RegionSelector[RegionLabel]` vào slicer.
3. Bật lựa chọn một hoặc nhiều giá trị tùy nhu cầu.
4. Không dùng `DimRegion[RegionName]` cho slicer lựa chọn disconnected này.

Để kiểm tra, tạo Card chứa `[Net Revenue by Selected Regions]`. Thêm Matrix với Rows là `DimRegion[RegionName]` và Values là measure này. Dùng thêm slicer ngày từ `DimDate[Date]` để xác nhận filter thời gian vẫn được giữ.

### 7.2. Kết quả theo lựa chọn vùng

| Lựa chọn trên RegionSelector | Mã được áp dụng | Doanh thu kỳ không giới hạn ngày |
| --- | --- | ---: |
| Không chọn / tất cả | BAC, NAM, TRUNG | 3.000.000 |
| Chỉ Bắc | BAC | 980.000 |
| Chỉ Nam | NAM | 1.320.000 |
| Bắc và Trung | BAC, TRUNG | 1.680.000 |
| Nam và Trung | NAM, TRUNG | 2.020.000 |

Các giá trị này đối chiếu với bảng kiểm soát nguồn ở phần 2.2.

### 7.3. Kiểm tra theo tháng và giữ filter thời gian

Chọn BAC và TRUNG trên `RegionSelector`, sau đó dùng slicer `DimDate[Date]`:

| Khoảng ngày | Bắc | Trung | Tổng được chọn |
| --- | ---: | ---: | ---: |
| 01/01–31/01/2026 | 450.000 | 0 | 450.000 |
| 01/02–28/02/2026 | 300.000 | 520.000 | 820.000 |
| 01/03–31/03/2026 | 230.000 | 180.000 | 410.000 |
| 01/01–31/03/2026 | 980.000 | 700.000 | 1.680.000 |

`TREATAS` chỉ áp dụng filter vùng lên `DimRegion[RegionCode]`; nó không xóa filter trên `DimDate`. Vì vậy bộ lọc thời gian tiếp tục tác động lên measure.

## 8. TREATAS có tác động tới measure và visual nào?

`TREATAS` không làm cho bảng disconnected bắt đầu lọc toàn bộ model. Chỉ những measure có dùng `TREATAS` mới nhận lựa chọn từ bảng đó.

Ví dụ:

```dax
Order Count by Selected Regions =
CALCULATE (
    DISTINCTCOUNT ( FactSales[OrderID] ),
    TREATAS (
        VALUES ( RegionSelector[SelectedRegionCode] ),
        DimRegion[RegionCode]
    )
)
```

Measure này đếm đơn hàng theo lựa chọn vùng. Nếu một Card khác chỉ dùng `[Net Revenue]` mà không dùng `TREATAS`, Card đó vẫn hiển thị tổng theo các filter vật lý khác và không bị slicer disconnected tác động.

Có thể tạo measure bao quanh các KPI cần nhận lựa chọn, ví dụ doanh thu, số đơn hoặc lợi nhuận. Cần ghi rõ measure nào chịu tác động của slicer disconnected để người xem không hiểu nhầm rằng slicer lọc mọi visual.

## 9. Kết hợp TREATAS với các bộ lọc khác

### 9.1. Giữ bộ lọc ngày

`TREATAS` được dùng làm filter argument trong `CALCULATE`. Khi ánh xạ mã vùng sang `DimRegion[RegionCode]`, filter ngày từ `DimDate[Date]` vẫn còn. Không cần đưa cột ngày vào `TREATAS` nếu bảng selector chỉ chọn vùng.

### 9.2. Giữ bộ lọc kênh

Nếu model có `DimChannel` và relationship tới `FactSales`, slicer kênh vẫn lọc dữ liệu cùng với lựa chọn vùng ảo. Ví dụ chọn BAC + TRUNG và WEB:

- BAC/WEB: 450.000 VND (gồm giao dịch 0).
- TRUNG/WEB: 520.000 VND.
- Tổng BAC + TRUNG trong WEB: **970.000 VND**.

Các bộ lọc trên những dimension khác không bị `TREATAS` xóa.

### 9.3. TREATAS và filter đang có trên cột đích

`CALCULATE` áp dụng filter của `TREATAS` lên cột đích. Nếu cùng cột đích đã có một filter khác, filter argument có thể thay thế filter hiện có trên cột đó. Nếu cần giao giữa tập giá trị được chọn và filter đang có, cân nhắc dùng `KEEPFILTERS`:

```dax
Net Revenue Intersecting Region Selection =
CALCULATE (
    [Net Revenue],
    KEEPFILTERS (
        TREATAS (
            VALUES ( RegionSelector[SelectedRegionCode] ),
            DimRegion[RegionCode]
        )
    )
)
```

`KEEPFILTERS` yêu cầu filter mới giao với filter hiện tại thay vì thay thế nó. Chỉ dùng khi nghiệp vụ cần giao hai tập điều kiện; nếu mục tiêu là để selector quyết định tập vùng, measure ở phần 6 là đủ.

## 10. Nhiều cột và những giới hạn cần biết

### 10.1. Ánh xạ nhiều cột theo thứ tự

`TREATAS` có thể ánh xạ nhiều cột cùng lúc. Ví dụ một bảng selector chứa cặp mã vùng và mã kênh; hai cột đích dưới đây cùng thuộc bảng `FactSales`:

```dax
TREATAS (
    SUMMARIZE (
        ScenarioSelector,
        ScenarioSelector[RegionCode],
        ScenarioSelector[ChannelCode]
    ),
    FactSales[RegionCode],
    FactSales[ChannelCode]
)
```

Cột thứ nhất của bảng nguồn ánh xạ tới `FactSales[RegionCode]`; cột thứ hai ánh xạ tới `FactSales[ChannelCode]`. Số lượng và thứ tự cột phải khớp. Ví dụ này là một filter argument để đặt bên trong `CALCULATE` của measure; bảng `ScenarioSelector` phải có hai cột tương ứng và được giữ disconnected.

### 10.2. Giá trị không khớp và kiểu dữ liệu

- Giá trị selector không tồn tại trong cột đích sẽ bị bỏ qua.
- Mã vùng có khoảng trắng, khác cách viết hoa/thường hoặc sai chính tả có thể không khớp như mong đợi.
- Kiểu dữ liệu nguồn và đích phải tương thích; không nên ánh xạ text sang integer mà không chuẩn hóa.
- Nếu selector không có giá trị phù hợp, measure có thể trả blank hoặc 0 tùy biểu thức và dữ liệu còn lại.

Nên chuẩn hóa mã ở nguồn hoặc trong Power Query, giữ cùng quy ước cho mã dimension và mã selector. Không dùng tên hiển thị có dấu làm khóa nếu mã ổn định đã có sẵn.

### 10.3. TREATAS không thay thế relationship vật lý cho toàn model

| Tình huống | Relationship vật lý | TREATAS |
| --- | --- | --- |
| Dimension lọc nhiều fact và nhiều measure | Phù hợp | Phải viết lại cho từng measure cần áp dụng |
| Slicer cần lọc đồng bộ nhiều visual | Tự truyền filter theo quan hệ | Chỉ tác động tới visual/measure dùng công thức |
| Ánh xạ một lựa chọn rời vào measure cụ thể | Có thể không cần thêm quan hệ | Phù hợp |
| Muốn quản lý đường lọc ở cấp model | Có thể xem và quản lý trong Model view | Không tạo đường quan hệ trong Model view |

`TREATAS` là công cụ áp dụng filter trong biểu thức DAX, không phải cơ chế thay thế toàn bộ mô hình quan hệ. Nếu hai bảng có quan hệ nghiệp vụ ổn định và cần dùng chung rộng rãi, hãy cân nhắc relationship vật lý phù hợp.

## 11. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Slicer disconnected không làm Card thay đổi | Card dùng measure cơ sở không có TREATAS | Thay bằng measure có TREATAS |
| Chọn một vùng nhưng kết quả vẫn là toàn bộ | Slicer đang dùng cột của DimRegion thay vì RegionSelector hoặc measure tham chiếu nhầm cột | Kiểm tra field trong slicer và VALUES |
| Kết quả luôn blank | Mã selector không khớp mã đích hoặc kiểu dữ liệu khác nhau | So sánh giá trị, kiểu text/integer và khoảng trắng |
| Không có lựa chọn nhưng chỉ hiện một phần vùng | RegionSelector chỉ chứa một phần mã của DimRegion | Kiểm tra nội dung bảng selector và quy tắc khi bỏ chọn |
| Slicer vùng ảnh hưởng một số Card nhưng không ảnh hưởng Card khác | Chỉ một số measure dùng TREATAS | Ghi rõ phạm vi áp dụng của từng measure |
| Bộ lọc ngày biến mất | Measure xóa filter quá rộng ở nơi khác hoặc quan hệ ngày sai | Kiểm tra toàn bộ CALCULATE và relationship DimDate |
| Chọn nhiều mã nhưng chỉ nhận một mã | Dùng SELECTEDVALUE thay cho VALUES | Dùng VALUES để trả về bảng nhiều giá trị |
| Kết quả khác khi có filter vùng sẵn | Filter argument thay thế filter trên cột đích | Xem xét KEEPFILTERS nếu cần giao hai tập |

Quy trình điều tra:

1. Kiểm tra slicer đang dùng cột nào từ bảng selector.
2. Tạo một visual Table tạm để xem các giá trị trong `RegionSelector`.
3. Kiểm tra `VALUES(RegionSelector[SelectedRegionCode])` trả về tập mã nào.
4. Đối chiếu từng mã với `DimRegion[RegionCode]`.
5. Kiểm tra measure có dùng đúng cột đích trong `TREATAS`.
6. Kiểm tra relationship vật lý từ dimension đích tới fact.
7. Thử Card chỉ có measure cơ sở, sau đó Card có measure TREATAS để tách lỗi.

## 12. Bài thực hành: chọn nhiều vùng từ bảng disconnected

**Tình huống:** nhóm BI có bảng `FactSales` gồm tám giao dịch từ tháng 1 đến tháng 3/2026 và dimension `DimRegion`. Người quản lý muốn chọn một hoặc nhiều vùng từ slicer riêng; lựa chọn này chỉ áp dụng cho measure doanh thu được chỉ định. Slicer ngày vẫn phải lọc kết quả.

**Yêu cầu:**

1. Tạo `RegionSelector` từ `DimRegion` với hai cột `SelectedRegionCode` và `RegionLabel`.
2. Đảm bảo `RegionSelector` không có relationship vật lý với bất kỳ bảng nào.
3. Tạo slicer bằng `RegionSelector[RegionLabel]`.
4. Tạo measure `[Net Revenue]` và measure dùng `CALCULATE` + `TREATAS`.
5. Tạo Card tổng và Matrix theo `DimRegion[RegionName]`.
6. Thử không chọn vùng, chỉ Bắc, chỉ Nam, Bắc + Trung và Nam + Trung.
7. Chọn Bắc + Trung, sau đó lọc từng tháng; xác nhận slicer ngày vẫn có tác dụng.
8. Chọn thêm kênh WEB nếu model có dimension kênh; đối chiếu tổng vùng được chọn.
9. Tạo một Card chỉ dùng measure cơ sở để chứng minh slicer disconnected không tự lọc mọi measure.
10. Thử một mã không tồn tại hoặc khác kiểu dữ liệu và giải thích kết quả.

### 12.1. Phần tự đối chiếu

- Không chọn vùng: **3.000.000 VND**.
- Chỉ Bắc: **980.000 VND**.
- Chỉ Nam: **1.320.000 VND**.
- Bắc + Trung: **1.680.000 VND**.
- Nam + Trung: **2.020.000 VND**.
- Bắc + Trung trong tháng 1: **450.000 VND**.
- Bắc + Trung trong tháng 2: **820.000 VND**.
- Bắc + Trung trong tháng 3: **410.000 VND**.
- Bắc + Trung trong toàn quý: **1.680.000 VND**.
- Bắc + Trung và kênh WEB trong toàn quý: **970.000 VND**.

**Ghi nhớ:** `TREATAS` lấy một tập giá trị từ bảng nguồn và áp dụng chúng như filter lên cột đích trong phép tính DAX. Kết hợp `VALUES`, `CALCULATE` và một bảng disconnected để tạo slicer lựa chọn một hoặc nhiều giá trị; các bộ lọc ngày và dimension khác vẫn được giữ nếu không bị xóa. `TREATAS` chỉ tác động tới measure có dùng nó, không tạo relationship vật lý và không tự lọc mọi visual trong report.
