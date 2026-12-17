# Tính tỷ trọng bằng REMOVEFILTERS mà vẫn giữ bộ lọc thời gian

## 1. Bài toán tỷ trọng trong báo cáo kinh doanh

Một dashboard doanh thu thường cần trả lời hai câu hỏi cùng lúc: mỗi vùng tạo ra bao nhiêu doanh thu và vùng đó chiếm bao nhiêu phần trăm tổng doanh thu trong kỳ đang xem. Khi người dùng chọn tháng 1 và tháng 2, tỷ trọng phải được tính trên tổng doanh thu của chính hai tháng đó. Khi chuyển sang tháng 3, mẫu số phải đổi theo tháng 3.

Trong Matrix theo vùng, mỗi dòng tự áp dụng bộ lọc vùng. Nếu lấy doanh thu của dòng chia cho chính doanh thu ở dòng đó, kết quả sẽ là 100% cho mọi vùng. Cần loại bỏ bộ lọc vùng khỏi mẫu số, đồng thời giữ lại bộ lọc ngày và các bộ lọc nghiệp vụ khác.

Trong **BUSINESS_INTELLIGENCE**, measure cần thể hiện đúng định nghĩa KPI và phản ứng đúng với slicer, filter, quan hệ trong mô hình. Bài học thuộc chương **Ngữ cảnh tính toán DAX**, tập trung dùng `CALCULATE` và `REMOVEFILTERS` để tính tỷ trọng doanh thu theo vùng trong kỳ được chọn.

Sau bài học, người học có thể:

1. Giải thích filter context của một measure trong visual.
2. Hiểu `CALCULATE` thay đổi filter context khi tính biểu thức.
3. Dùng `REMOVEFILTERS(DimRegion)` để loại bộ lọc vùng khỏi mẫu số.
4. Giữ bộ lọc ngày từ Date dimension và các bộ lọc khác như kênh.
5. Tạo measure doanh thu, tổng doanh thu mọi vùng trong kỳ và tỷ trọng doanh thu.
6. Kiểm tra tỷ trọng bằng số liệu tính tay theo một khoảng ngày cụ thể.
7. Nhận biết lỗi khi dùng cột vùng từ fact, quan hệ không hoạt động hoặc RLS giới hạn dữ liệu.

## 2. Dữ liệu và mô hình dùng trong bài

Tình huống: nhóm BI xây dựng báo cáo doanh thu theo ba vùng Bắc, Nam và Trung. Người dùng có thể chọn khoảng ngày và kênh bán hàng. Mỗi dòng trong `FactSales` là một giao dịch; `NetRevenueVND` là doanh thu thuần VND.

Tạo bảng `FactSales`:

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

Tạo các dimension:

| DimRegion[RegionCode] | DimRegion[RegionName] |
| --- | --- |
| BAC | Bắc |
| NAM | Nam |
| TRUNG | Trung |

| DimChannel[ChannelCode] |
| --- |
| WEB |
| STORE |
| MOBILE |

`DimDate` là bảng ngày liên tục từ 01/01/2026 đến 31/03/2026, có một dòng mỗi ngày và cột `Date` kiểu Date.

### 2.1. Thiết lập quan hệ

Trong Model view, tạo các quan hệ active một-nhiều, lọc một chiều từ dimension sang fact:

- `DimDate[Date]` (1) → `FactSales[OrderDate]` (*).
- `DimRegion[RegionCode]` (1) → `FactSales[RegionCode]` (*).
- `DimChannel[ChannelCode]` (1) → `FactSales[ChannelCode]` (*).

Dùng `DimDate[Date]` cho slicer thời gian, `DimRegion[RegionName]` cho hàng của Matrix và `DimChannel[ChannelCode]` cho slicer kênh. Không dùng cột vùng trong fact làm trường hiển thị chính cho bài này; công thức sẽ xóa filter trên dimension `DimRegion`.

### 2.2. Kết quả kiểm soát dữ liệu

| Vùng | Tháng 1 | Tháng 2 | Tháng 3 | Tổng |
| --- | ---: | ---: | ---: | ---: |
| Bắc | 450.000 | 300.000 | 230.000 | 980.000 |
| Nam | 700.000 | 0 | 620.000 | 1.320.000 |
| Trung | 0 | 520.000 | 180.000 | 700.000 |
| **Tổng** | **1.150.000** | **820.000** | **1.030.000** | **3.000.000** |

Các số 0 trong bảng trên biểu thị không có doanh thu ở tổ hợp vùng/tháng; với measure `SUM` gốc, tổ hợp không có dòng có thể trả `BLANK()`. Dữ liệu có một giao dịch OD-003 với doanh thu thực tế bằng 0; cần phân biệt giao dịch này với tổ hợp không có giao dịch.

## 3. Tạo measure doanh thu cơ sở

Trong Power BI Desktop, chọn bảng `FactSales`, vào **Modeling → New measure** và tạo:

```dax
Net Revenue =
SUM ( FactSales[NetRevenueVND] )
```

Measure này cộng doanh thu của các dòng đang được giữ lại bởi filter context. Ví dụ:

- Không có bộ lọc: tổng là 3.000.000 VND.
- Chỉ chọn vùng Bắc: tổng là 980.000 VND.
- Chỉ chọn tháng 2: tổng là 820.000 VND.
- Chọn vùng Bắc và tháng 2: tổng là 300.000 VND.

Định dạng measure là Whole number hoặc Currency với đơn vị VND. Measure cơ sở này sẽ được dùng cả ở tử số và mẫu số của phép tính tỷ trọng.

## 4. Hiểu CALCULATE và REMOVEFILTERS

`CALCULATE` đánh giá một biểu thức trong filter context đã được sửa đổi. Các đối số filter của nó có thể thêm, thay thế hoặc loại bỏ bộ lọc trước khi biểu thức được tính.

`REMOVEFILTERS` là một filter modifier dùng trong các hàm như `CALCULATE`. Nó yêu cầu DAX xóa bộ lọc khỏi cột hoặc bảng được chỉ định. Nó không tự tạo ra một bảng kết quả để đưa vào visual.

Ví dụ:

```dax
Net Revenue All Regions =
CALCULATE (
    [Net Revenue],
    REMOVEFILTERS ( DimRegion )
)
```

Nếu visual đang ở dòng vùng Bắc, filter context ban đầu có bộ lọc `DimRegion[RegionName] = "Bắc"`. `REMOVEFILTERS(DimRegion)` xóa các bộ lọc thuộc dimension vùng, nên measure được tính trên mọi vùng. Bộ lọc ngày từ `DimDate` vẫn còn vì công thức không xóa filter trên bảng ngày.

Nên xóa cả bảng `DimRegion` khi muốn bỏ mọi điều kiện vùng, kể cả bộ lọc theo mã vùng, tên vùng hoặc nhóm vùng nếu chúng là các cột của dimension đó. Nếu chỉ xóa một cột, các bộ lọc trên cột khác của cùng dimension có thể vẫn còn.

## 5. Tạo measure tỷ trọng doanh thu theo vùng

Tạo measure:

```dax
Region Revenue Share =
DIVIDE (
    [Net Revenue],
    [Net Revenue All Regions]
)
```

Trong đó:

- **Tử số** `[Net Revenue]` giữ nguyên filter context hiện tại, gồm vùng của dòng Matrix, ngày được chọn và các slicer khác.
- **Mẫu số** `[Net Revenue All Regions]` bỏ filter từ `DimRegion`, nhưng vẫn giữ filter ngày, kênh và các điều kiện khác không bị công thức xóa.
- `DIVIDE` xử lý trường hợp mẫu số bằng 0 an toàn hơn phép chia `/`; nếu không chỉ định kết quả thay thế, mẫu số bằng 0 hoặc blank sẽ cho kết quả blank.

Chọn measure `Region Revenue Share`, đặt **Format = Percentage** và chọn 2 chữ số thập phân. Không nhân measure với 100 nếu đã định dạng Percentage, vì Power BI tự hiển thị tỷ lệ thập phân thành phần trăm.

### 5.1. Có thể viết gộp trong một measure

Nếu chưa muốn tạo measure mẫu số riêng, có thể viết:

```dax
Region Revenue Share =
DIVIDE (
    [Net Revenue],
    CALCULATE (
        [Net Revenue],
        REMOVEFILTERS ( DimRegion )
    )
)
```

Hai cách viết cho cùng logic. Tách measure mẫu số riêng thường dễ đọc, kiểm tra và tái sử dụng hơn trong model.

## 6. Vì sao bộ lọc thời gian vẫn được giữ?

Giả sử người dùng chọn ngày từ 01/01/2026 đến 28/02/2026 bằng slicer `DimDate[Date]`. Filter context của một ô trong Matrix có thể gồm:

- Bộ lọc vùng từ `DimRegion[RegionName]`.
- Bộ lọc ngày từ `DimDate[Date]`.
- Bộ lọc kênh từ `DimChannel[ChannelCode]`.
- Các filter khác ở report, page hoặc visual.

Trong mẫu số, `REMOVEFILTERS(DimRegion)` chỉ xóa điều kiện từ dimension vùng. Điều kiện ngày và các điều kiện ở dimension khác vẫn tác động lên `[Net Revenue]`.

| Thành phần filter context | Tử số | Mẫu số |
| --- | --- | --- |
| Vùng của dòng Matrix | Giữ | Xóa |
| Khoảng ngày được chọn | Giữ | Giữ |
| Kênh bán hàng | Giữ | Giữ |
| Nhóm sản phẩm hoặc phân khúc khác | Giữ | Giữ |
| Filter trên các bảng khác không bị xóa | Giữ | Giữ |

Đây là điểm cốt lõi của bài: chỉ bỏ bộ lọc cần bỏ. Nếu dùng `REMOVEFILTERS()` không có đối số, toàn bộ filter context có thể bị xóa và mẫu số sẽ trở thành tổng rộng hơn khoảng thời gian người dùng chọn.

## 7. Đối chiếu bằng khoảng thời gian tháng 1 và tháng 2

Chọn `DimDate[Date]` từ 01/01/2026 đến hết 28/02/2026. Tổng doanh thu trong kỳ là:

1.150.000 + 820.000 = **1.970.000 VND**.

Vì mẫu số bỏ filter vùng nhưng giữ filter ngày, mẫu số của cả ba dòng vùng đều là 1.970.000 VND.

| Vùng | Doanh thu trong kỳ (tử số) | Tổng mọi vùng trong kỳ (mẫu số) | Tỷ trọng |
| --- | ---: | ---: | ---: |
| Bắc | 750.000 | 1.970.000 | 38,07% |
| Nam | 700.000 | 1.970.000 | 35,53% |
| Trung | 520.000 | 1.970.000 | 26,40% |
| **Tổng** | **1.970.000** | **1.970.000** | **100,00%** |

Kiểm tra phép tính:

- Bắc: 750.000 / 1.970.000 = 38,07%.
- Nam: 700.000 / 1.970.000 = 35,53%.
- Trung: 520.000 / 1.970.000 = 26,40%.
- Tổng ba tỷ trọng = 100,00% (sai khác nhỏ có thể xuất hiện nếu cộng số đã làm tròn ở nhiều dòng).

Nếu mẫu số không giữ filter ngày, kết quả sẽ chia doanh thu tháng 1–2 cho tổng cả quý là 3.000.000 VND; các tỷ trọng khi đó lần lượt là 25,00%, 23,33% và 17,33%, không trả lời câu hỏi về cơ cấu trong kỳ đã chọn.

## 8. Dựng visual và kiểm tra trong Power BI

### 8.1. Thêm slicer thời gian

1. Tạo Slicer visual.
2. Kéo `DimDate[Date]` vào slicer.
3. Chọn kiểu Between hoặc phạm vi ngày phù hợp.
4. Chọn từ 01/01/2026 đến 28/02/2026.

Dùng cột ngày từ dimension `DimDate` để filter truyền qua quan hệ tới `FactSales`.

### 8.2. Tạo Matrix theo vùng

Thêm Matrix visual:

- Rows: `DimRegion[RegionName]`.
- Values: `[Net Revenue]`, `[Net Revenue All Regions]`, `[Region Revenue Share]`.

Kết quả cần thấy:

- `[Net Revenue]` khác nhau theo từng vùng.
- `[Net Revenue All Regions]` bằng 1.970.000 ở cả ba dòng.
- `[Region Revenue Share]` lần lượt là 38,07%, 35,53% và 26,40%.
- Grand Total của tỷ trọng là 100,00%.

### 8.3. Thử thay đổi slicer

Thử các phạm vi sau và xác nhận mẫu số thay đổi theo thời gian:

Các tỷ trọng 0,00% trong bảng dưới dùng cách hiển thị số 0 cho vùng không có giao dịch. Với measure gốc `Region Revenue Share`, tổ hợp không có dòng có thể trả `BLANK()`; phần 9.1 hướng dẫn measure trình bày dùng `COALESCE`.

| Phạm vi ngày | Tổng kỳ | Bắc | Nam | Trung |
| --- | ---: | ---: | ---: | ---: |
| 01/01–31/01/2026 | 1.150.000 | 39,13% | 60,87% | 0,00% |
| 01/02–28/02/2026 | 820.000 | 36,59% | 0,00% | 63,41% |
| 01/01–28/02/2026 | 1.970.000 | 38,07% | 35,53% | 26,40% |
| 01/01–31/03/2026 | 3.000.000 | 32,67% | 44,00% | 23,33% |

Nếu chọn tháng 2 mà mẫu số vẫn là 3.000.000, hãy kiểm tra slicer có dùng `DimDate[Date]` hay không và quan hệ ngày có active, đúng kiểu dữ liệu hay không.

## 9. Giữ các bộ lọc khác và hiểu phạm vi của REMOVEFILTERS

### 9.1. Giữ filter kênh

Nếu người dùng chọn kênh WEB, filter kênh vẫn tác động lên cả tử số và mẫu số. Measure sẽ tính tỷ trọng từng vùng trong tổng doanh thu WEB của kỳ đang chọn. `REMOVEFILTERS(DimRegion)` không xóa filter từ `DimChannel`.

Ví dụ, chọn WEB và khoảng tháng 1–2:

- Bắc: 450.000 VND.
- Nam: không có dòng NAM/WEB trong hai tháng này; measure gốc có thể trả `BLANK()`.
- Trung: 520.000 VND.
- Tổng WEB trong kỳ: 970.000 VND.

Tạo measure trình bày nếu nghiệp vụ muốn hiển thị 0% cho vùng không có giao dịch:

```dax
Region Revenue Share Display =
DIVIDE (
    COALESCE ( [Net Revenue], 0 ),
    [Net Revenue All Regions]
)
```

Với measure này, tỷ trọng WEB là Bắc 46,39%, Nam 0,00%, Trung 53,61%. Mẫu số 970.000 được giữ theo ngày và kênh, đồng thời cộng qua mọi vùng. Nếu không có doanh thu ở tất cả vùng trong kỳ, mẫu số blank/0 nên `DIVIDE` vẫn trả blank.

### 9.2. Dùng REMOVEFILTERS trên cả dimension hay một cột?

| Biểu thức | Tác động |
| --- | --- |
| `REMOVEFILTERS(DimRegion)` | Xóa filter trên toàn bộ dimension vùng |
| `REMOVEFILTERS(DimRegion[RegionCode])` | Chỉ xóa filter trên cột RegionCode |
| `REMOVEFILTERS()` | Xóa toàn bộ filter context trong biểu thức CALCULATE; thường quá rộng cho bài toán này |

Nếu Matrix dùng `DimRegion[RegionName]` mà measure chỉ xóa `DimRegion[RegionCode]`, filter theo tên vùng vẫn còn; mẫu số có thể vẫn là doanh thu của từng dòng. Hãy chọn phạm vi xóa filter theo đúng trường người dùng dùng để phân tích.

### 9.3. Trường vùng phải đến từ dimension

Measure ở bài này xóa filter trên `DimRegion`. Nếu visual hoặc slicer dùng trực tiếp `FactSales[RegionCode]`, filter được đặt trực tiếp lên fact có thể vẫn còn sau khi xóa filter của dimension. Khi đó mẫu số không còn là tổng mọi vùng như mong muốn.

Giải pháp:

1. Dùng `DimRegion[RegionName]` hoặc `DimRegion[RegionCode]` cho slicer, hàng Matrix và filter vùng.
2. Kiểm tra quan hệ active từ DimRegion tới FactSales.
3. Nếu model có nhiều đường lọc vùng, xác định rõ bảng/cột nào đang tạo filter trước khi chọn biểu thức REMOVEFILTERS.

### 9.4. Giới hạn của RLS

`REMOVEFILTERS` không vượt qua Row-Level Security. Nếu người dùng chỉ được phép xem vùng Bắc và Nam, mẫu số chỉ tổng hợp các dòng mà người dùng được quyền truy cập; nó không tiết lộ doanh thu vùng Trung. Đây là hành vi bảo mật cần giữ nguyên, không phải lỗi tính tỷ trọng.

## 10. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Mọi vùng đều hiện 100% | Mẫu số vẫn chịu filter vùng | Kiểm tra REMOVEFILTERS có xóa đúng dimension đang dùng trong visual |
| Tỷ trọng cộng không bằng 100% | Thiếu vùng, filter ngoài dự kiến, RLS hoặc làm tròn | Kiểm tra tổng doanh thu và phạm vi vùng người dùng được xem |
| Chọn ngày nhưng mẫu số không đổi | Slicer không dùng Date dimension hoặc quan hệ ngày sai | Kiểm tra `DimDate[Date]` và quan hệ active |
| Chọn kênh làm mẫu số không đổi như mong đợi | Filter kênh không truyền tới fact | Kiểm tra dimension kênh, quan hệ và hướng lọc |
| Mẫu số vẫn theo từng vùng | Chỉ xóa một cột nhưng filter đến từ cột khác; hoặc visual dùng cột vùng trong fact | Dùng trường từ DimRegion và xóa filter trên đúng dimension |
| Tỷ trọng khác nhau giữa người dùng | RLS giới hạn các dòng có thể xem | Kiểm tra role và danh tính người dùng thử |
| Chia cho 0 hoặc blank | Không có doanh thu trong kỳ sau khi lọc | Dùng DIVIDE và xác định cách hiển thị blank/0 theo định nghĩa KPI |

Khi điều tra, đặt ba measure cạnh nhau trong Matrix: `[Net Revenue]`, `[Net Revenue All Regions]` và `[Region Revenue Share]`. Nhìn mẫu số trước giúp xác định vấn đề nằm ở filter context hay ở phép chia.

## 11. Bài thực hành: tỷ trọng vùng theo kỳ người dùng chọn

**Tình huống:** nhóm BI có bảng `FactSales` gồm tám giao dịch từ tháng 1 đến tháng 3/2026 như phần 2. Dashboard có slicer ngày, slicer kênh và Matrix doanh thu theo vùng. Người quản lý muốn biết mỗi vùng chiếm bao nhiêu phần trăm tổng doanh thu của kỳ đang chọn, trong khi vẫn giữ điều kiện kênh.

**Yêu cầu:**

1. Tạo `DimDate`, `DimRegion` và `DimChannel`, nối mỗi dimension với `FactSales` bằng quan hệ one-to-many active.
2. Tạo measure `[Net Revenue]` bằng `SUM`.
3. Tạo measure `[Net Revenue All Regions]` bằng `CALCULATE` và `REMOVEFILTERS(DimRegion)`.
4. Tạo measure `[Region Revenue Share]` bằng `DIVIDE`.
5. Dùng `DimDate[Date]` cho slicer và `DimRegion[RegionName]` cho Matrix.
6. Chọn ngày 01/01–28/02/2026, đối chiếu doanh thu, mẫu số và tỷ trọng của từng vùng.
7. Thay slicer sang tháng 2 rồi toàn quý; xác nhận mẫu số đổi theo khoảng ngày.
8. Chọn kênh WEB và kiểm tra mẫu số vẫn giữ filter kênh.
9. Thử thay trường vùng của Matrix bằng `FactSales[RegionCode]`; giải thích vì sao mẫu số có thể không còn bỏ được filter vùng.
10. Nêu cách RLS ảnh hưởng tới mẫu số khi người xem chỉ được quyền xem một số vùng.

### 11.1. Phần tự đối chiếu

- Với kỳ tháng 1–2, tổng mọi vùng là **1.970.000 VND**.
- Bắc: **750.000 VND**, tỷ trọng **38,07%**.
- Nam: **700.000 VND**, tỷ trọng **35,53%**.
- Trung: **520.000 VND**, tỷ trọng **26,40%**.
- Tổng tỷ trọng ba vùng là **100,00%**.
- Với tháng 2 riêng, tổng là **820.000 VND**; tỷ trọng Bắc **36,59%**, Nam **0,00%**, Trung **63,41%**.
- Với kênh WEB trong tháng 1–2, tổng là **970.000 VND**; tỷ trọng Bắc **46,39%**, Nam **0,00%**, Trung **53,61%**.
- Nếu chọn toàn quý, mẫu số là **3.000.000 VND**; tỷ trọng Bắc **32,67%**, Nam **44,00%**, Trung **23,33%**.

**Ghi nhớ:** `CALCULATE` thay đổi filter context; `REMOVEFILTERS(DimRegion)` loại bộ lọc vùng khỏi mẫu số, còn bộ lọc từ `DimDate` và các dimension khác vẫn được giữ. Dùng trường vùng từ dimension trong visual, kiểm tra quan hệ và đối chiếu mẫu số theo từng khoảng ngày. `REMOVEFILTERS` không bỏ qua RLS và không nên xóa toàn bộ filter context khi chỉ cần tính tổng mọi vùng trong kỳ được chọn.
