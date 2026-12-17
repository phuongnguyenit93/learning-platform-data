# Kiểm chứng số dư cuối kỳ khi tồn kho cộng được theo kho nhưng không cộng theo ngày

## Mục tiêu bài học

Số dư tồn kho là một chỉ tiêu dạng trạng thái tại một thời điểm. Nếu doanh nghiệp có 100 sản phẩm trong kho A vào cuối tháng 1 và 120 sản phẩm trong kho A vào cuối tháng 2, không thể cộng hai số này để nói rằng doanh nghiệp đang có 220 sản phẩm. Đó là hai lần chụp số dư của cùng một loại tài sản ở hai thời điểm khác nhau.

Ngược lại, tại cùng một thời điểm cuối tháng 2, số dư kho A và kho B có thể cộng lại để biết tổng tồn kho toàn hệ thống, nếu chúng dùng cùng đơn vị đo và không có giao dịch chuyển kho bị ghi trùng.

Trong DAX, đây là một mẫu tính **semi-additive (cộng được theo một số chiều nhưng không cộng theo chiều thời gian)**. Bài học này hướng dẫn kiểm chứng số dư cuối kỳ: cộng số lượng giữa các kho và sản phẩm tại cùng ngày chốt, đồng thời chọn đúng ngày chốt trong ngữ cảnh lọc hiện tại thay vì cộng số dư qua nhiều ngày.

Sau bài học, bạn có thể:

- Phân biệt số dư tồn kho với luồng nhập, xuất trong kỳ.
- Xác định grain của bảng snapshot tồn kho.
- Giải thích vì sao số dư cộng được theo kho/sản phẩm nhưng không cộng theo ngày.
- Viết measure lấy số dư tại ngày cuối cùng được chọn.
- Dùng bảng kiểm soát snapshot hoàn tất để xử lý lịch ngày dài hơn dữ liệu.
- Hiểu cách tổng của visual được tính lại tại ngày chốt cuối cùng.
- Kiểm tra số dư theo kho, sản phẩm và kỳ báo cáo.
- Phân biệt snapshot đầy đủ với snapshot thưa hoặc thiếu bản ghi.
- Phát hiện trùng grain, thiếu snapshot, sai đơn vị và dữ liệu chưa hoàn tất.
- Đối soát measure DAX với bảng nguồn và quy tắc vận hành kho.

Bài thuộc chương **Mẫu tính DAX** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** FactInventorySnapshot có một dòng cho mỗi ngày chụp × kho × sản phẩm. Số lượng là số đơn vị đang có tại thời điểm cuối ngày chụp. Hai sản phẩm P01 và P02 trong ví dụ dùng cùng đơn vị cơ sở là chiếc. Dữ liệu chỉ có ba ngày snapshot cuối tháng: 31/01/2026, 28/02/2026 và 31/03/2026.

## 1. Phân biệt số dư và luồng phát sinh

### 1.1. Luồng phát sinh có thể cộng theo thời gian

Một số chỉ tiêu phản ánh hoạt động xảy ra trong một khoảng thời gian:

- Số lượng nhập kho trong ngày.
- Số lượng xuất kho trong tháng.
- Giá trị bán hàng trong quý.
- Số đơn phát sinh trong năm.

Nếu các dòng giao dịch không bị trùng và cùng phạm vi nghiệp vụ, có thể cộng số phát sinh của nhiều ngày để ra tổng của cả kỳ.

Ví dụ, tháng 1 nhập 100 chiếc và tháng 2 nhập 120 chiếc thì tổng nhập trong hai tháng là 220 chiếc.

### 1.2. Số dư phản ánh trạng thái tại một thời điểm

Số dư tồn kho trả lời câu hỏi: “Tại thời điểm chốt, doanh nghiệp còn bao nhiêu hàng?”

Ví dụ:

| Ngày chốt | Kho A | Kho B | Tổng tồn |
|---|---:|---:|---:|
| 31/01/2026 | 150 | 120 | 270 |
| 28/02/2026 | 145 | 120 | 265 |
| 31/03/2026 | 170 | 115 | 285 |

Số dư cuối tháng 1 là 270 chiếc. Số dư cuối tháng 2 là 265 chiếc. Số dư cuối tháng 3 là 285 chiếc.

Không được cộng 270 + 265 + 285 để nói tồn kho cuối tháng 3 là 820 chiếc. Con số 820 chỉ là tổng của ba lần chụp số dư, không phải tồn kho hiện tại.

### 1.3. Vì sao tồn kho cộng được theo kho?

Tại cùng ngày 31/03/2026:

\[
Tồn\ kho\ toàn\ hệ\ thống = Tồn\ kho\ kho\ A + Tồn\ kho\ kho\ B
\]

\[
285 = 170 + 115
\]

Đây là phép cộng hợp lệ vì hai kho cùng được đo tại một thời điểm, cùng đơn vị và không trùng phạm vi hàng hóa.

Nếu một đơn vị sản phẩm được ghi đồng thời ở kho đi và kho đến trong giao dịch chuyển kho, cần bảo đảm snapshot phản ánh vị trí thực tế tại thời điểm chốt để không đếm trùng.

### 1.4. Semi-additive là gì?

Một measure semi-additive có thể cộng theo một số chiều nhưng cần quy tắc riêng theo chiều khác.

Với số dư tồn kho:

| Chiều phân tích | Cách tổng hợp |
|---|---|
| Kho | Cộng tại cùng ngày chốt |
| Sản phẩm | Cộng nếu cùng đơn vị đo hoặc đã quy đổi |
| Khu vực | Cộng nếu các kho không chồng lấn |
| Ngày/tháng | Chọn số dư tại ngày chốt, không cộng các ngày |
| Đơn vị đo khác nhau | Tách riêng hoặc quy đổi trước khi cộng |

Mẫu tính trong bài là **Ending Balance / Closing Balance**: lấy số dư tại ngày cuối cùng phù hợp với kỳ hoặc ngày người dùng chọn.

## 2. Xác định grain của bảng snapshot tồn kho

### 2.1. Grain của FactInventorySnapshot

Trong bài này, grain được định nghĩa:

**Một dòng FactInventorySnapshot đại diện cho số lượng tồn của một sản phẩm tại một kho vào cuối một ngày snapshot.**

Khóa nghiệp vụ của một dòng là:

\[
SnapshotDate + WarehouseCode + ProductCode
\]

Nếu dữ liệu đến từ nhiều hệ thống, có thể cần thêm SourceSystem hoặc TenantCode.

Một khóa grain phải xác định duy nhất một dòng số dư. Nếu cùng ngày, kho và sản phẩm có nhiều dòng, cần xác định đó là dữ liệu trùng hay các vị trí/bin cần được cộng trước khi tạo snapshot ở grain kho-sản phẩm.

### 2.2. Cấu trúc bảng fact

| Cột | Vai trò | Kiểu dữ liệu |
|---|---|---|
| SnapshotDate | Ngày chụp số dư | Date |
| WarehouseKey | Khóa kho | Whole Number hoặc Text |
| ProductKey | Khóa sản phẩm | Whole Number hoặc Text |
| QuantityOnHand | Số lượng còn tại thời điểm chụp | Decimal Number |
| UnitOfMeasure | Đơn vị đo nếu chưa chuẩn hóa | Text |
| SnapshotBatchID | Mã batch nạp snapshot | Text |

Có thể có thêm UnitCost, InventoryValue, LotKey hoặc BinKey nếu grain và yêu cầu quản trị cần đến các thuộc tính đó.

### 2.3. Bảng dimension

Mô hình tối thiểu gồm:

- DimDate: ngày, tháng, quý, năm.
- DimWarehouse: mã kho, tên kho, khu vực.
- DimProduct: mã sản phẩm, tên, nhóm hàng, đơn vị cơ sở.
- FactInventorySnapshot: số dư tại từng ngày chụp, kho và sản phẩm.
- SnapshotControl: bảng kiểm soát các ngày snapshot đã hoàn tất.

Quan hệ cơ bản:

~~~mermaid
erDiagram
    DimDate ||--o{ FactInventorySnapshot : SnapshotDate
    DimWarehouse ||--o{ FactInventorySnapshot : WarehouseKey
    DimProduct ||--o{ FactInventorySnapshot : ProductKey

    DimDate {
        date Date PK
        int Year
        int MonthNumber
        string YearMonth
    }
    DimWarehouse {
        int WarehouseKey PK
        string WarehouseCode
        string WarehouseName
        string Region
    }
    DimProduct {
        int ProductKey PK
        string ProductCode
        string ProductName
        string BaseUOM
    }
    FactInventorySnapshot {
        date SnapshotDate FK
        int WarehouseKey FK
        int ProductKey FK
        decimal QuantityOnHand
        decimal UnitCost
        string SnapshotBatchID
    }
~~~

SnapshotControl là bảng kiểm soát rời (disconnected table), không cần quan hệ trực tiếp với fact hoặc DimDate trong mẫu DAX của bài.

### 2.4. Thiết lập quan hệ

Trong Power BI:

- DimDate[Date] → FactInventorySnapshot[SnapshotDate].
- DimWarehouse[WarehouseKey] → FactInventorySnapshot[WarehouseKey].
- DimProduct[ProductKey] → FactInventorySnapshot[ProductKey].

Mỗi quan hệ có cardinality 1:* và hướng lọc Single từ dimension sang fact. Cột ở phía One phải duy nhất, không null; hai phía phải tương thích kiểu dữ liệu.

Đánh dấu DimDate là Date Table nếu dùng các hàm time intelligence. DimDate cần có ngày liên tục, duy nhất và kiểu Date.

## 3. Bộ dữ liệu snapshot thực hành

Bộ dữ liệu có hai kho và hai sản phẩm. Mỗi ngày snapshot có đủ bốn tổ hợp kho-sản phẩm.

| SnapshotDate | Warehouse | Product | QuantityOnHand |
|---|---|---|---:|
| 31/01/2026 | WH-A | P01 | 100 |
| 31/01/2026 | WH-A | P02 | 50 |
| 31/01/2026 | WH-B | P01 | 80 |
| 31/01/2026 | WH-B | P02 | 40 |
| 28/02/2026 | WH-A | P01 | 90 |
| 28/02/2026 | WH-A | P02 | 55 |
| 28/02/2026 | WH-B | P01 | 85 |
| 28/02/2026 | WH-B | P02 | 35 |
| 31/03/2026 | WH-A | P01 | 110 |
| 31/03/2026 | WH-A | P02 | 60 |
| 31/03/2026 | WH-B | P01 | 70 |
| 31/03/2026 | WH-B | P02 | 45 |

### 3.1. Tổng số dư theo từng ngày

| Ngày snapshot | WH-A | WH-B | Tổng |
|---|---:|---:|---:|
| 31/01/2026 | 150 | 120 | 270 |
| 28/02/2026 | 145 | 120 | 265 |
| 31/03/2026 | 170 | 115 | 285 |

### 3.2. Số dư cuối tháng 3 theo kho

| Kho | P01 | P02 | Tổng |
|---|---:|---:|---:|
| WH-A | 110 | 60 | 170 |
| WH-B | 70 | 45 | 115 |
| **Tổng** | **180** | **105** | **285** |

Số dư cuối kỳ được cộng theo kho và sản phẩm tại cùng ngày 31/03/2026. Kết quả toàn hệ thống là 285 chiếc.

### 3.3. Đối chiếu tổng qua thời gian

Tổng ba lần snapshot:

\[
270 + 265 + 285 = 820
\]

820 không phải số dư cuối kỳ. Đây là tổng số dư của ba thời điểm. Measure Ending Inventory Qty phải trả 285 khi toàn bộ ba tháng đang nằm trong filter context và ngày snapshot hoàn tất gần nhất là 31/03/2026.

## 4. Tạo các measure nền tảng

### 4.1. Snapshot Qty

Measure này cộng số lượng trong các dòng fact hiện có của filter context:

~~~dax
Snapshot Qty =
SUM ( FactInventorySnapshot[QuantityOnHand] )
~~~

Snapshot Qty hữu ích để kiểm tra một ngày cụ thể. Tuy nhiên, nếu đặt trực tiếp vào visual theo tháng mà không chọn ngày cuối kỳ, Power BI sẽ cộng tất cả snapshot của tháng và cho kết quả sai với chỉ tiêu số dư.

### 4.2. Snapshot Row Count

~~~dax
Snapshot Row Count =
COUNTROWS ( FactInventorySnapshot )
~~~

Measure giúp kiểm tra số dòng snapshot trong context. Ví dụ mỗi ngày cần có 2 kho × 2 sản phẩm = 4 dòng. Nếu ngày cuối tháng có 3 dòng, cần điều tra trước khi công bố số dư.

### 4.3. Distinct Warehouse Count

~~~dax
Snapshot Warehouse Count =
DISTINCTCOUNT ( FactInventorySnapshot[WarehouseKey] )
~~~

Có thể dùng để kiểm tra số kho được nạp trong snapshot. Để kiểm tra đầy đủ, so sánh với số kho đang được kỳ vọng từ danh mục kho và trạng thái hoạt động tại ngày chốt.

### 4.4. Distinct Product Count

~~~dax
Snapshot Product Count =
DISTINCTCOUNT ( FactInventorySnapshot[ProductKey] )
~~~

Không chỉ kiểm tra tổng số sản phẩm; cần kiểm tra số tổ hợp kho-sản phẩm theo từng snapshot date. Một sản phẩm có thể được nạp ở kho A nhưng thiếu ở kho B.

## 5. Measure số dư tại ngày cuối cùng được chọn

### 5.1. Trường hợp đơn giản: mọi ngày được chọn đều có snapshot hoàn chỉnh

Nếu dữ liệu có snapshot đầy đủ ở mọi ngày người dùng có thể chọn, có thể lấy ngày lớn nhất trong filter context:

~~~dax
Ending Inventory Qty - Selected Date =
VAR AsOfDate =
    MAX ( 'Date'[Date] )
RETURN
    IF (
        ISBLANK ( AsOfDate ),
        BLANK (),
        CALCULATE (
            [Snapshot Qty],
            REMOVEFILTERS ( 'Date' ),
            'Date'[Date] = AsOfDate
        )
    )
~~~

Giải thích:

1. AsOfDate lấy ngày lớn nhất trong filter context hiện tại.
2. CALCULATE đánh giá lại Snapshot Qty.
3. REMOVEFILTERS('Date') xóa bộ lọc ngày đang áp dụng.
4. Điều kiện 'Date'[Date] = AsOfDate áp lại đúng ngày chốt.
5. Bộ lọc kho và sản phẩm vẫn được giữ vì measure chỉ xóa filter từ DimDate.

Nếu visual có từng tháng, AsOfDate là ngày cuối cùng thuộc tháng đó. Ở dòng Total, AsOfDate là ngày lớn nhất của toàn bộ khoảng thời gian được chọn.

### 5.2. Vì sao phải xóa filter ngày rồi áp lại ngày chốt?

Visual theo tháng đang chứa filter trên DimDate. Measure cần lấy snapshot đúng một ngày trong tháng. Việc xóa bộ lọc cũ rồi áp lại ngày chốt làm rõ ý định: tính số dư tại một thời điểm.

Các filter khác như Warehouse, Product hoặc Region vẫn còn hiệu lực. Vì vậy, cùng measure có thể trả số dư theo từng kho, từng sản phẩm hoặc toàn hệ thống.

### 5.3. Giới hạn của công thức đơn giản

Công thức trên giả định ngày lớn nhất trong context có snapshot hoàn chỉnh. Nếu DimDate kéo dài đến cuối năm nhưng dữ liệu mới chỉ nạp đến tháng 3, MAX(Date[Date]) có thể là 31/12 và measure trả BLANK.

Tương tự, nếu snapshot chỉ được chụp cuối tháng nhưng người dùng chọn ngày 15 trong tháng, ngày 15 không có bản ghi để tính.

Trong môi trường sản xuất, nên chọn **ngày snapshot hoàn tất gần nhất không vượt quá ngày cuối được chọn**, thay vì giả định ngày lớn nhất trong lịch luôn có dữ liệu.

## 6. Dùng SnapshotControl để chọn ngày snapshot hoàn tất

### 6.1. Vì sao cần bảng kiểm soát snapshot?

Một ngày có dữ liệu chưa chắc đã nạp đủ. Ví dụ batch ngày 31/03 có thể đã nạp WH-A nhưng WH-B vẫn đang xử lý. Nếu lấy MAX(SnapshotDate) trực tiếp từ fact, báo cáo có thể hiển thị số dư thiếu.

SnapshotControl lưu trạng thái hoàn tất sau khi quy trình nạp và kiểm tra đã kết thúc.

| SnapshotDate | IsComplete | BatchID |
|---|---|---|
| 31/01/2026 | TRUE | INV-20260131 |
| 28/02/2026 | TRUE | INV-20260228 |
| 31/03/2026 | TRUE | INV-20260331 |

Bảng này không có quan hệ với DimDate hoặc FactInventorySnapshot trong ví dụ. Nó được ETL cập nhật sau khi kiểm tra số dòng, danh sách kho, sản phẩm và tổng số dư.

### 6.2. Measure lấy ngày snapshot hoàn tất gần nhất

~~~dax
Latest Complete Snapshot Date =
VAR SelectedEndDate =
    MAX ( 'Date'[Date] )
VAR LastCompleteDate =
    MAXX (
        FILTER (
            ALL ( SnapshotControl ),
            SnapshotControl[IsComplete] = TRUE ()
                && SnapshotControl[SnapshotDate] <= SelectedEndDate
        ),
        SnapshotControl[SnapshotDate]
    )
RETURN
    LastCompleteDate
~~~

Measure tìm ngày snapshot được đánh dấu hoàn tất và không lớn hơn ngày cuối đang được chọn.

Ví dụ:

- Chọn đến 15/02/2026: lấy 31/01/2026.
- Chọn đến 28/02/2026: lấy 28/02/2026.
- Không lọc ngày và lịch kéo dài đến cuối năm: lấy 31/03/2026 nếu đó là snapshot hoàn tất gần nhất.
- Chọn đến 15/03/2026: lấy 28/02/2026, vì snapshot tháng 3 chưa tới ngày chụp 31/03.

### 6.3. Measure Ending Inventory Qty dùng ngày hoàn tất

~~~dax
Ending Inventory Qty =
VAR AsOfDate =
    [Latest Complete Snapshot Date]
RETURN
    IF (
        ISBLANK ( AsOfDate ),
        BLANK (),
        CALCULATE (
            [Snapshot Qty],
            REMOVEFILTERS ( 'Date' ),
            'Date'[Date] = AsOfDate
        )
    )
~~~

Đây là measure khuyến nghị cho ví dụ khi ngày snapshot có thể khác ngày cuối lịch hoặc dữ liệu có thể chưa nạp đến ngày hiện tại.

Filter theo kho và sản phẩm vẫn được giữ ở bước cuối. Ngày chốt được chọn từ bảng kiểm soát chung, do đó các kho được so sánh trên cùng một ngày hoàn tất.

### 6.4. Không dùng ngày snapshot mới nhất riêng của từng kho để thay cho ngày chung

Nếu WH-A đã nạp ngày 31/03 nhưng WH-B mới nạp đến 28/02, lấy ngày mới nhất riêng cho mỗi kho rồi cộng có thể tạo tổng gồm hai thời điểm khác nhau.

Điều đó có thể hữu ích cho một báo cáo “số dư mới nhất từng kho”, nhưng không phải số dư toàn hệ thống tại một ngày chốt thống nhất. Với báo cáo đóng kỳ, nên dùng ngày snapshot hoàn tất chung và cách ly kho thiếu dữ liệu.

### 6.5. Hiển thị ngày chốt và độ trễ dữ liệu

Vì measure có thể dùng snapshot gần nhất trước ngày người dùng chọn, báo cáo cần cho biết ngày thực tế được dùng:

~~~dax
Inventory As Of Date =
[Latest Complete Snapshot Date]
~~~

Có thể hiển thị số ngày chậm so với ngày cuối đang được chọn:

~~~dax
Inventory Snapshot Age Days =
VAR RequestedEndDate =
    MAX ( 'Date'[Date] )
VAR AsOfDate =
    [Latest Complete Snapshot Date]
RETURN
    IF (
        ISBLANK ( AsOfDate ),
        BLANK (),
        DATEDIFF ( AsOfDate, RequestedEndDate, DAY )
    )
~~~

Nếu chính sách báo cáo yêu cầu đúng ngày đóng kỳ, không chấp nhận số dư từ snapshot cũ hơn, hãy kiểm tra ngày snapshot có bằng ngày chốt yêu cầu hay không và trả BLANK/cờ ngoại lệ khi không khớp. Không để người xem hiểu số dư tháng 4 là số dư cuối tháng 4 nếu measure thực tế đang dùng snapshot ngày 31/03.

## 7. Kiểm chứng tính cộng được theo kho và sản phẩm

### 7.1. Bảng theo kho tại ngày chốt

Tạo Table hoặc Matrix visual:

- Rows: DimWarehouse[WarehouseName].
- Values: [Ending Inventory Qty].
- Slicer: DimDate[Date] hoặc DimDate[YearMonth].

Khi chọn tháng 3:

| Kho | Ending Inventory Qty |
|---|---:|
| WH-A | 170 |
| WH-B | 115 |
| **Total** | **285** |

Dòng Total bằng 170 + 115 = 285 vì cả hai kho cùng dùng ngày snapshot 31/03/2026.

### 7.2. Bảng theo sản phẩm tại ngày chốt

| Sản phẩm | Ending Inventory Qty |
|---|---:|
| P01 | 180 |
| P02 | 105 |
| **Total** | **285** |

Điều này đúng vì P01 và P02 dùng cùng đơn vị đo là chiếc. Nếu một sản phẩm tính theo kg và sản phẩm khác tính theo lít, không được cộng thành một tổng số lượng không có ý nghĩa.

### 7.3. Kiểm tra theo kho và sản phẩm

| Kho | P01 | P02 | Tổng kho |
|---|---:|---:|---:|
| WH-A | 110 | 60 | 170 |
| WH-B | 70 | 45 | 115 |
| **Tổng sản phẩm** | **180** | **105** | **285** |

Matrix này giúp phát hiện một tổ hợp kho-sản phẩm bị thiếu hoặc bị ghi trùng. Tổng theo hàng và cột phải khớp cùng số dư 285.

### 7.4. Khi nào không được cộng theo sản phẩm?

Không cộng trực tiếp số lượng nếu:

- Sản phẩm dùng đơn vị cơ sở khác nhau.
- Một sản phẩm được ghi theo thùng, sản phẩm khác theo chiếc.
- Có quy cách đóng gói thay đổi mà chưa quy đổi.
- Dữ liệu đang trộn số lượng vật lý và số lượng quy đổi.

Có thể chuẩn hóa về BaseUOM trong dimension hoặc fact, hoặc tách visual theo đơn vị đo. Không chỉ đổi nhãn hiển thị mà phải chuyển đổi giá trị thực.

## 8. Kiểm chứng không cộng số dư qua ngày

### 8.1. Snapshot Qty trực tiếp sẽ cộng sai khi xem theo tháng

Nếu đặt [Snapshot Qty] trực tiếp vào visual theo tháng, kết quả của ví dụ là:

| Tháng | Snapshot Qty trực tiếp |
|---|---:|
| 01/2026 | 270 |
| 02/2026 | 265 |
| 03/2026 | 285 |
| **Total** | **820** |

Đây là tổng ba lần chụp số dư. Nó không phải số dư cuối kỳ.

### 8.2. Ending Inventory Qty trả về số dư cuối tháng

Dùng [Ending Inventory Qty]:

| Tháng | Ending Inventory Qty |
|---|---:|
| 01/2026 | 270 |
| 02/2026 | 265 |
| 03/2026 | 285 |
| **Total** | **285** |

Dòng Total được measure đánh giá lại trong filter context tổng. Ngày chốt của tổng là 31/03/2026, vì vậy kết quả là 285.

Đây là hành vi mong muốn của một measure semi-additive. Không yêu cầu Total bằng tổng các giá trị tháng đang hiển thị.

### 8.3. Vì sao không dùng SUMX trên các ngày để cộng ending balance?

Công thức dạng:

~~~dax
Ending Inventory - Wrong =
SUMX (
    VALUES ( 'Date'[Date] ),
    [Ending Inventory Qty]
)
~~~

sẽ cộng số dư của từng ngày trong tập ngày. Với snapshot cuối tháng, nó có thể cộng 270 + 265 + 285 = 820. Đây chính là điều cần tránh khi đo số dư tại thời điểm cuối kỳ.

Nếu cần một chỉ tiêu khác như “tổng số dư cuối ngày qua các ngày” hoặc “inventory-days”, hãy đặt tên và định nghĩa riêng; không gọi đó là Ending Inventory.

### 8.4. Phân biệt Ending Balance và Average Balance

Một số báo cáo cần số dư bình quân trong kỳ. Đó là một chỉ tiêu khác:

- Ending Balance: số dư tại ngày cuối kỳ.
- Average Daily Balance: bình quân số dư ngày trong kỳ.
- Average Month-End Balance: bình quân các số dư tại cuối từng tháng.

Không dùng một measure thay thế cho các khái niệm này. Phải xác định cách tính bình quân: bình quân ngày, bình quân cuối tháng hay bình quân theo số ngày có dữ liệu.

## 9. Xử lý snapshot thiếu hoặc không hoàn chỉnh

### 9.1. Thiếu một tổ hợp kho-sản phẩm

Nếu snapshot ngày 31/03 có WH-A/P01, WH-A/P02, WH-B/P01 nhưng thiếu WH-B/P02, tổng 240 không có nghĩa là tồn kho thực tế bằng 240. Có thể dòng thiếu có số dư 45, hoặc batch chưa nạp xong.

Không tự coi dòng thiếu là 0 nếu quy trình nguồn không cam kết cách biểu diễn đó.

### 9.2. Quy ước số dư bằng 0

Nếu một tổ hợp kho-sản phẩm thực sự có số dư bằng 0, có hai cách quản lý:

- Ghi rõ một dòng snapshot với QuantityOnHand = 0.
- Có bảng trạng thái xác nhận tổ hợp đó đã được kiểm tra và không có tồn.

Đối với periodic snapshot đầy đủ, ghi dòng zero thường giúp phân biệt số dư bằng 0 với dữ liệu chưa được nạp.

### 9.3. Kiểm tra số dòng kỳ vọng

Với 2 kho và 2 sản phẩm đang hoạt động, mỗi ngày cần 4 tổ hợp. Với 3 ngày, số dòng kỳ vọng là 12.

Nếu dimension có danh sách kho và sản phẩm thay đổi theo thời gian, số tổ hợp kỳ vọng phải được tính theo trạng thái hiệu lực tại ngày snapshot, không lấy tích số đơn giản của toàn bộ danh mục lịch sử.

### 9.4. Không đánh dấu batch hoàn tất quá sớm

Chỉ đặt IsComplete = TRUE khi:

- Tất cả file nguồn cần thiết đã đến.
- Số kho và sản phẩm được đối chiếu.
- Khóa grain không trùng.
- Các dòng lỗi đã được xử lý hoặc cách ly theo quy trình.
- Tổng số lượng và giá trị khớp hệ thống nguồn.
- Batch có thể được dùng làm ngày chốt báo cáo.

SnapshotControl là cơ chế điều phối; nó cần phản ánh trạng thái thực của quy trình nạp.

## 10. Trường hợp snapshot thưa và số dư gần nhất theo từng thực thể

### 10.1. Snapshot thưa khác snapshot định kỳ đầy đủ

Một số nguồn chỉ ghi dòng khi số dư thay đổi. Nếu kho WH-A/P01 không thay đổi trong tháng 3, nguồn có thể không tạo dòng mới cho tổ hợp đó vào ngày 31/03.

Trong trường hợp này, không thể dùng measure chọn đúng ngày 31/03 rồi SUM vì các tổ hợp không có dòng sẽ bị thiếu, dù số dư trước đó vẫn còn hiệu lực.

Đây là mô hình sparse snapshot hoặc event-sourced balance, cần một quy tắc “lấy giá trị gần nhất không vượt quá ngày chốt” cho từng kho-sản phẩm.

### 10.2. Nguyên tắc lấy số dư gần nhất theo từng kho-sản phẩm

Với mỗi tổ hợp WarehouseKey + ProductKey:

1. Lấy ngày chốt do người dùng chọn.
2. Tìm SnapshotDate gần nhất nhưng không lớn hơn ngày chốt.
3. Lấy QuantityOnHand tại ngày đó.
4. Cộng số dư của các tổ hợp trong filter context hiện tại.

Measure này có thể cộng các kho có ngày snapshot gần nhất khác nhau. Vì vậy, phải hiển thị rõ đây là “số dư mới nhất theo từng tổ hợp” và cân nhắc độ trễ của từng kho. Không dùng nó thay cho báo cáo đóng kỳ yêu cầu tất cả kho cùng ngày chốt.

### 10.3. Ví dụ measure cho sparse snapshot

Giả sử fact chỉ có các lần ghi nhận số dư thay đổi, khóa kho và sản phẩm đã được tạo trong fact. Measure minh họa:

~~~dax
Latest Known Inventory Qty =
VAR SelectedEndDate =
    MAX ( 'Date'[Date] )
VAR EntityList =
    CALCULATETABLE (
        SUMMARIZE (
            FactInventorySnapshot,
            FactInventorySnapshot[WarehouseKey],
            FactInventorySnapshot[ProductKey]
        ),
        REMOVEFILTERS ( 'Date' )
    )
RETURN
    SUMX (
        EntityList,
        VAR LastSnapshotDate =
            CALCULATE (
                MAX ( FactInventorySnapshot[SnapshotDate] ),
                REMOVEFILTERS ( 'Date' ),
                FactInventorySnapshot[SnapshotDate] <= SelectedEndDate
            )
        RETURN
            IF (
                ISBLANK ( LastSnapshotDate ),
                BLANK (),
                CALCULATE (
                    SUM ( FactInventorySnapshot[QuantityOnHand] ),
                    REMOVEFILTERS ( 'Date' ),
                    FactInventorySnapshot[SnapshotDate] = LastSnapshotDate
                )
            )
    )
~~~

Measure lặp qua các tổ hợp kho-sản phẩm trong filter context, tìm ngày ghi nhận gần nhất cho từng tổ hợp rồi cộng các số dư tương ứng.

Cần kiểm thử kỹ với dữ liệu thật, đặc biệt khi dimension có các tổ hợp không có fact, hàng hóa ngừng kinh doanh hoặc số dư được xóa bằng giao dịch điều chỉnh. Nếu một tổ hợp không có bản ghi nào, measure trả BLANK cho tổ hợp đó; không tự diễn giải BLANK thành zero.

### 10.4. Không trộn hai cách tính

- Periodic snapshot đầy đủ: chọn một ngày hoàn tất chung rồi cộng các dòng tại ngày đó.
- Sparse snapshot: lấy ngày gần nhất theo từng tổ hợp rồi cộng, đồng thời công bố độ mới dữ liệu.

Hai measure trả lời hai câu hỏi khác nhau. Hãy đặt tên và mô tả đúng để người dùng không nhầm.

## 11. Kiểm tra grain và tính duy nhất của snapshot

### 11.1. Đếm dòng trùng grain

Tạo measure kiểm tra số tổ hợp bị lặp:

~~~dax
Duplicate Snapshot Grain Count =
VAR GrainGroups =
    SUMMARIZE (
        FactInventorySnapshot,
        FactInventorySnapshot[SnapshotDate],
        FactInventorySnapshot[WarehouseKey],
        FactInventorySnapshot[ProductKey],
        "RowsAtGrain", COUNTROWS ( FactInventorySnapshot )
    )
RETURN
    COUNTROWS (
        FILTER (
            GrainGroups,
            [RowsAtGrain] > 1
        )
    )
~~~

Kết quả mong đợi là 0 nếu fact đúng grain. Nếu kết quả lớn hơn 0, kiểm tra:

- Batch được nạp lặp.
- Cùng một sản phẩm có nhiều bin nhưng grain chưa bao gồm BinKey.
- Nguồn gửi lại giao dịch điều chỉnh.
- Khóa kho hoặc sản phẩm bị chuẩn hóa sai.

Nếu có nhiều bin hợp lệ, có thể nâng grain thành SnapshotDate × Warehouse × Bin × Product rồi tổng hợp lên kho. Không xóa duplicate chỉ dựa vào việc các dòng có giá trị giống nhau.

### 11.2. Kiểm tra ngày snapshot có bao phủ đủ tổ hợp

Có thể dùng bảng kiểm soát tải để ghi:

- SnapshotDate.
- ExpectedWarehouseCount.
- LoadedWarehouseCount.
- ExpectedProductWarehousePairs.
- LoadedProductWarehousePairs.
- DuplicateGrainCount.
- IsComplete.
- BatchID.

IsComplete chỉ TRUE khi tất cả tiêu chí bắt buộc đã đạt.

### 11.3. Kiểm tra khóa không ánh xạ

Các khóa kho hoặc sản phẩm không tìm thấy trong dimension cần được cách ly và báo cáo. Không bỏ dòng khỏi fact để làm sạch số liệu mà không lưu nguyên nhân.

## 12. Kiểm tra số dư bằng DAX Query View

### 12.1. Kiểm tra tổng theo ngày

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    'Date'[Date],
    "Snapshot Rows", [Snapshot Row Count],
    "Raw Snapshot Qty", [Snapshot Qty],
    "Ending Inventory Qty", [Ending Inventory Qty]
)
ORDER BY
    'Date'[Date]
~~~

Trong ngày snapshot hoàn tất, Snapshot Rows kỳ vọng là 4. Raw Snapshot Qty và Ending Inventory Qty phải bằng nhau tại ngày đó.

Ở ngày không có snapshot, Raw Snapshot Qty có thể BLANK; Ending Inventory Qty dùng ngày snapshot hoàn tất gần nhất theo SnapshotControl.

### 12.2. Kiểm tra theo kho tại ngày cuối cùng

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    DimWarehouse[WarehouseName],
    "Ending Inventory Qty", [Ending Inventory Qty]
)
ORDER BY
    DimWarehouse[WarehouseName]
~~~

Khi ngày chốt là 31/03/2026, kết quả:

| Warehouse | Ending Inventory Qty |
|---|---:|
| WH-A | 170 |
| WH-B | 115 |
| **Total** | **285** |

### 12.3. Kiểm tra theo sản phẩm và kho

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    DimWarehouse[WarehouseName],
    DimProduct[ProductCode],
    "Ending Inventory Qty", [Ending Inventory Qty]
)
ORDER BY
    DimWarehouse[WarehouseName],
    DimProduct[ProductCode]
~~~

Dùng kết quả để đối chiếu ma trận kho-sản phẩm ở mục 7.3.

### 12.4. Kiểm tra tổng không cộng theo ngày

~~~dax
EVALUATE
ROW (
    "Sum of Snapshot Qty", [Snapshot Qty],
    "Ending Inventory Qty", [Ending Inventory Qty]
)
~~~

Với filter context chứa cả ba snapshot date:

- Sum of Snapshot Qty = 820.
- Ending Inventory Qty = 285.

Hai kết quả khác nhau vì measure thứ nhất cộng các lần chụp, measure thứ hai chọn một ngày chốt.

## 13. Mở rộng: số dư tồn kho theo giá trị

Ngoài số lượng, doanh nghiệp có thể cần giá trị tồn kho cuối kỳ. Nếu fact lưu UnitCost tại đúng grain snapshot:

~~~dax
Ending Inventory Value =
VAR AsOfDate =
    [Latest Complete Snapshot Date]
RETURN
    IF (
        ISBLANK ( AsOfDate ),
        BLANK (),
        CALCULATE (
            SUMX (
                FactInventorySnapshot,
                FactInventorySnapshot[QuantityOnHand]
                    * FactInventorySnapshot[UnitCost]
            ),
            REMOVEFILTERS ( 'Date' ),
            'Date'[Date] = AsOfDate
        )
    )
~~~

Measure tính giá trị trên từng dòng kho-sản phẩm rồi cộng tại ngày chốt. Nếu giá vốn được quản lý theo lô, phương pháp FIFO/Moving Average hoặc bảng định giá riêng, phải lấy UnitCost từ đúng mô hình định giá đã được phê duyệt.

Không dùng giá vốn hiện tại để định giá lại snapshot lịch sử nếu yêu cầu báo cáo là giá trị tại thời điểm đó. Không cộng số lượng giữa các đơn vị đo khác nhau chỉ vì cùng là số.

## 14. Lỗi thường gặp và cách khắc phục

### 14.1. Dùng SUM(QuantityOnHand) trực tiếp theo tháng

Measure cộng tất cả snapshot trong tháng. Thay bằng measure chọn ngày snapshot cuối kỳ.

### 14.2. Dùng SUMX qua các ngày

SUMX(VALUES(Date), [Ending Inventory Qty]) cộng số dư nhiều ngày. Chỉ dùng nếu nghiệp vụ thực sự cần tổng số dư theo ngày, ví dụ inventory-days.

### 14.3. Dùng MAX(Date[Date]) khi lịch vượt quá dữ liệu

Ngày lớn nhất của lịch có thể ở tương lai so với snapshot mới nhất. Dùng SnapshotControl để lấy ngày hoàn tất gần nhất không vượt quá ngày cuối được chọn.

### 14.4. Lấy ngày mới nhất riêng cho từng kho trong báo cáo đóng kỳ

Tổng có thể trộn số dư ở các ngày khác nhau. Dùng một ngày hoàn tất chung nếu cần số dư toàn hệ thống tại cùng thời điểm.

### 14.5. Coi dòng thiếu là zero

Thiếu dòng có thể là lỗi nạp, không phải tồn kho bằng 0. Cần quy ước zero rõ ràng hoặc bảng kiểm soát tổ hợp.

### 14.6. Không kiểm tra duplicate grain

Nhiều dòng cùng ngày-kho-sản phẩm có thể nhân đôi số dư. Xác định grain và kiểm tra trước khi tổng hợp.

### 14.7. Cộng các đơn vị đo không tương thích

Chiếc, thùng, kg và lít không thể cộng trực tiếp. Chuẩn hóa UOM hoặc tách báo cáo.

### 14.8. Không phân biệt snapshot đầy đủ và snapshot thưa

Measure chọn ngày chung phù hợp với periodic snapshot đầy đủ. Snapshot thưa cần logic lấy số dư gần nhất theo từng tổ hợp và phải công bố độ mới dữ liệu.

### 14.9. Dùng ngày hiện tại thay cho ngày chốt dữ liệu

Ngày hiện tại không chứng minh dữ liệu đã hoàn tất. Chọn ngày dựa trên trạng thái snapshot được kiểm tra, không dựa trên đồng hồ máy.

### 14.10. Cộng số dư theo thời gian rồi gọi là tồn cuối kỳ

Tổng số dư nhiều ngày không có ý nghĩa như tồn cuối kỳ. Dùng tên measure phản ánh đúng câu hỏi nghiệp vụ.

## 15. Quy trình xây dựng và nghiệm thu measure số dư cuối kỳ

1. **Xác định loại fact:** periodic snapshot đầy đủ hay sparse snapshot.
2. **Khai báo grain:** ngày × kho × sản phẩm hoặc chi tiết hơn nếu có bin/lô.
3. **Chuẩn hóa đơn vị:** cùng UOM hoặc có quy tắc quy đổi.
4. **Kiểm tra khóa:** ngày, kho, sản phẩm không null và grain không trùng.
5. **Kiểm tra độ đầy đủ:** số kho, số sản phẩm và số tổ hợp kỳ vọng.
6. **Xác nhận ngày hoàn tất:** cập nhật SnapshotControl sau khi batch đạt kiểm soát.
7. **Tạo measure nền:** Snapshot Qty, Snapshot Row Count.
8. **Tạo measure cuối kỳ:** chọn ngày hoàn tất gần nhất trong filter context.
9. **Kiểm tra theo kho và sản phẩm:** tổng hàng/cột phải khớp cùng ngày chốt.
10. **Kiểm tra Total theo thời gian:** Total trả số dư tại ngày chốt cuối, không cộng các ngày.
11. **Đối soát:** so sánh với báo cáo kho hoặc hệ thống nguồn tại cùng thời điểm.
12. **Tài liệu hóa:** thời điểm chốt, trạng thái batch, UOM, ngoại lệ và người chịu trách nhiệm.

## 16. Bài tập thực hành

Dùng bộ dữ liệu ở mục 3. FactInventorySnapshot có grain một dòng cho mỗi SnapshotDate × Warehouse × Product. SnapshotControl đánh dấu ba ngày 31/01, 28/02 và 31/03 là hoàn tất. Các sản phẩm dùng cùng đơn vị cơ sở là chiếc.

### Bài 1 — Phân biệt semi-additive

1. Vì sao số dư tồn kho cộng được theo kho tại cùng ngày?
2. Vì sao không cộng số dư của tháng 1, tháng 2 và tháng 3?
3. Phân biệt snapshot balance và inventory movement.
4. Nêu grain của FactInventorySnapshot.

### Bài 2 — Tính số dư cuối kỳ

1. Tính tổng tồn kho từng ngày snapshot.
2. Tính số dư cuối tháng 3 của WH-A và WH-B.
3. Tính tổng tồn cuối tháng 3 toàn hệ thống.
4. Tính số dư theo P01 và P02 tại ngày 31/03.

### Bài 3 — Viết measure DAX

Viết:

1. Snapshot Qty.
2. Latest Complete Snapshot Date.
3. Ending Inventory Qty.

Giải thích vì sao measure cuối chỉ xóa filter từ DimDate và giữ filter kho/sản phẩm.

### Bài 4 — Kiểm tra dòng Total

Khi visual có ba tháng:

1. Snapshot Qty trả các giá trị nào?
2. Total của Snapshot Qty là bao nhiêu?
3. Ending Inventory Qty trả các giá trị tháng nào?
4. Total của Ending Inventory Qty phải là bao nhiêu?
5. Vì sao không cộng ba số dư tháng để ra Total?

### Bài 5 — Phát hiện snapshot chưa hoàn tất

Batch ngày 31/03 có đủ WH-A nhưng thiếu WH-B/P02. Đề xuất:

1. SnapshotControl[IsComplete] nên là TRUE hay FALSE?
2. Có nên công bố tổng tồn kho ngày 31/03 không?
3. Cần kiểm tra gì trước khi đánh dấu hoàn tất?
4. Vì sao không tự coi dòng thiếu là zero?

### Bài 6 — Xử lý snapshot thưa

Một tổ hợp kho-sản phẩm không có bản ghi ngày 31/03 vì số dư không đổi từ 28/02.

1. Vì sao measure chọn đúng ngày 31/03 có thể trả thiếu số dư?
2. Nêu nguyên tắc lấy snapshot gần nhất không vượt quá ngày chốt.
3. Vì sao tổng theo từng kho có thể trộn thời điểm nếu mỗi kho dùng ngày gần nhất riêng?
4. Khi nào cần hiển thị độ mới dữ liệu theo kho?

### Bài 7 — Kiểm tra grain

Viết measure Duplicate Snapshot Grain Count hoặc mô tả cách nhóm theo SnapshotDate, WarehouseKey, ProductKey và đếm số dòng. Kết quả mong đợi là bao nhiêu nếu dữ liệu hợp lệ?

### Bài 8 — Kiểm chứng đơn vị và giá trị

1. Vì sao không cộng trực tiếp số lượng của sản phẩm tính bằng chiếc và sản phẩm tính bằng kg?
2. Nêu cách tính Ending Inventory Value khi fact có UnitCost.
3. Vì sao phải dùng giá vốn đúng thời điểm snapshot?
4. Đề xuất ba chỉ tiêu đối soát trước khi công bố báo cáo tồn kho.

## 17. Gợi ý tự đối chiếu

### Bài 1

Tồn kho cộng được theo kho vì các kho được đo tại cùng một thời điểm, cùng đơn vị và phạm vi không chồng lấn. Không cộng các tháng vì mỗi số dư là trạng thái tại một thời điểm. Movement là luồng nhập/xuất trong khoảng thời gian và có thể cộng theo kỳ. Grain là SnapshotDate × Warehouse × Product.

### Bài 2

- 31/01: 270 chiếc.
- 28/02: 265 chiếc.
- 31/03: 285 chiếc.
- WH-A cuối tháng 3: 110 + 60 = 170.
- WH-B cuối tháng 3: 70 + 45 = 115.
- Toàn hệ thống: 170 + 115 = 285.
- P01: 110 + 70 = 180.
- P02: 60 + 45 = 105.

### Bài 3

~~~dax
Snapshot Qty =
SUM ( FactInventorySnapshot[QuantityOnHand] )
~~~

~~~dax
Latest Complete Snapshot Date =
VAR SelectedEndDate =
    MAX ( 'Date'[Date] )
RETURN
    MAXX (
        FILTER (
            ALL ( SnapshotControl ),
            SnapshotControl[IsComplete] = TRUE ()
                && SnapshotControl[SnapshotDate] <= SelectedEndDate
        ),
        SnapshotControl[SnapshotDate]
    )
~~~

~~~dax
Ending Inventory Qty =
VAR AsOfDate =
    [Latest Complete Snapshot Date]
RETURN
    IF (
        ISBLANK ( AsOfDate ),
        BLANK (),
        CALCULATE (
            [Snapshot Qty],
            REMOVEFILTERS ( 'Date' ),
            'Date'[Date] = AsOfDate
        )
    )
~~~

Chỉ xóa filter ngày để áp ngày chốt; filter kho và sản phẩm vẫn cần để tính số dư của từng nhóm.

### Bài 4

Snapshot Qty theo tháng: 270, 265 và 285; Total = 820. Ending Inventory Qty theo tháng: 270, 265 và 285; Total = 285. Total được tính lại trong context toàn kỳ và lấy snapshot hoàn tất cuối cùng 31/03, không cộng các lần chụp.

### Bài 5

IsComplete phải là FALSE vì còn thiếu tổ hợp kho-sản phẩm. Không công bố tổng như số dư hoàn tất. Kiểm tra danh sách kho, sản phẩm, số dòng kỳ vọng, duplicate grain, batch nguồn, số lượng và đối soát. Dòng thiếu có thể là dữ liệu chưa nạp; zero phải được xác nhận rõ.

### Bài 6

Measure chỉ lọc ngày 31/03 không tìm được dòng của tổ hợp bị thiếu. Với sparse snapshot, tìm ngày có bản ghi gần nhất nhưng không vượt quá ngày chốt cho từng kho-sản phẩm. Nếu mỗi kho dùng ngày khác nhau, tổng phản ánh nhiều thời điểm; hiển thị last snapshot date hoặc data age để người dùng hiểu độ trễ.

### Bài 7

Nhóm fact theo SnapshotDate, WarehouseKey, ProductKey, đếm RowsAtGrain rồi đếm số nhóm có RowsAtGrain > 1. Dữ liệu hợp lệ có Duplicate Snapshot Grain Count = 0.

### Bài 8

Chiếc và kg là các đơn vị không thể cộng trực tiếp. Có thể quy đổi về BaseUOM nếu có hệ số được quản lý, hoặc hiển thị riêng. Ending Inventory Value tính tổng QuantityOnHand × UnitCost tại cùng ngày chốt. Dùng giá vốn đúng thời điểm để tránh định giá lịch sử bằng giá hiện tại. Chỉ tiêu đối soát có thể gồm số dòng snapshot, số tổ hợp kho-sản phẩm, tổng số lượng theo kho và tổng giá trị so với hệ thống nguồn.

## Ghi nhớ để áp dụng

Số dư tồn kho là chỉ tiêu semi-additive: **cộng theo kho và sản phẩm tại cùng ngày, nhưng chọn một ngày chốt khi tổng hợp theo thời gian**. Measure cuối kỳ phải xác định ngày snapshot hợp lệ, áp lại đúng ngày đó và giữ các bộ lọc phân tích khác.

Trước khi công bố, hãy xác nhận: **grain snapshot có duy nhất không? Ngày chốt đã hoàn tất chưa? Mỗi kho-sản phẩm đã có bản ghi hoặc trạng thái zero rõ ràng chưa? Các đơn vị đo có tương thích không? Tổng theo kho có khớp tổng toàn hệ thống tại cùng ngày không? Total theo thời gian có trả số dư cuối kỳ thay vì tổng các snapshot không?**

Nếu snapshot chưa hoàn tất, hãy cách ly kỳ đó và nêu rõ ngày dữ liệu gần nhất đã được xác nhận. Một số dư cuối kỳ chỉ đáng tin khi cả giá trị, ngày chốt và độ đầy đủ của dữ liệu đều được kiểm chứng.
