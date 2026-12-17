# Thêm đơn B đặt tháng 2 giá 120, thu 50 tháng 2 và 70 tháng 3

## 1. Mục tiêu dự án

Trong dashboard Power BI theo dõi đơn hàng và dòng tiền, cần bổ sung đơn B có giá trị đặt hàng 120 trong tháng 2. Khách hàng thanh toán 50 trong tháng 2 và phần còn lại 70 trong tháng 3.

Tình huống này có vẻ chỉ cần thêm một dòng đơn hàng, nhưng thực tế có ba mốc nghiệp vụ khác nhau:

- Tháng ghi nhận đơn hàng: tháng 2.
- Tháng nhận tiền lần thứ nhất: tháng 2, số tiền 50.
- Tháng nhận tiền lần thứ hai: tháng 3, số tiền 70.

Nếu chỉ lưu một dòng đơn hàng với một cột tháng và một cột số tiền đã thu, dashboard sẽ khó thể hiện đúng dòng tiền qua nhiều tháng. Nếu ghi 120 vào tháng 2 như doanh thu/tiền thu, báo cáo tiền thu sẽ cao hơn thực tế trong tháng 2 và thiếu khoản thu tháng 3.

Bài này xây dựng một mô hình Power BI nhỏ nhưng đúng grain để phân biệt **giá trị đơn hàng theo tháng đặt**, **tiền thu theo tháng nhận tiền** và **số dư chưa thu tại cuối tháng**. Sau đó, bài hướng dẫn thêm dữ liệu, viết DAX, thiết kế visual và đối soát kết quả.

Đây là bài thuộc chương **Dự án dashboard Power BI** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Bổ sung đơn B vào dữ liệu đơn hàng mà không làm mất lịch sử thanh toán.
2. Thiết kế hai fact table với grain khác nhau: một dòng mỗi đơn và một dòng mỗi lần thu tiền.
3. Liên kết dữ liệu bằng dimension dùng chung và dimension ngày.
4. Viết measure DAX cho giá trị đơn, tiền đã thu và số dư tại một ngày chốt.
5. Phân tích đơn hàng theo tháng đặt và tiền thu theo tháng nhận.
6. Thiết kế dashboard thể hiện tiến độ thu tiền qua nhiều tháng.
7. Đối soát tổng tiền, số dư và phát hiện lỗi nhập liệu.

## 2. Dữ kiện và giả định

### 2.1. Dữ kiện bắt buộc

| Thuộc tính | Giá trị |
|---|---:|
| Mã đơn | B |
| Tháng đặt đơn | Tháng 2 |
| Giá trị đơn | 120 |
| Tiền thu trong tháng 2 | 50 |
| Tiền thu trong tháng 3 | 70 |
| Tổng tiền đã thu | 120 |
| Số dư chưa thu sau tháng 2 | 70 |
| Số dư chưa thu sau tháng 3 | 0 |

Đơn vị tiền chưa được chỉ định trong đề bài. Trong ví dụ minh họa, dùng **đơn vị tiền (ĐV)**; khi áp dụng vào dự án thật, thay bằng VND, nghìn VND hoặc đơn vị tiền được thống nhất.

### 2.2. Giả định để minh họa mô hình

- Các mốc tháng 2 và tháng 3 thuộc cùng một năm báo cáo, ký hiệu là năm N.
- Để minh họa cột Date, giả định đơn B được đặt ngày 15/02/N, thu lần một ngày 20/02/N và thu lần hai ngày 10/03/N. Ngày cụ thể chỉ dùng để minh họa; dữ kiện nghiệp vụ bắt buộc là tháng và số tiền.
- Không có hủy đơn, giảm giá bổ sung, hoàn tiền, phí, lãi hoặc điều chỉnh khác.
- Toàn bộ giá trị đơn 120 được xem là khoản phải thu phát sinh khi đơn được xác nhận theo quy tắc của bài tập.
- Hai khoản thu 50 và 70 đều được phân bổ cho đơn B.

**Lưu ý về kế toán:** giá trị đơn hàng không mặc nhiên là doanh thu kế toán. Doanh thu có thể được ghi nhận khi giao hàng, hoàn thành dịch vụ hoặc đáp ứng điều kiện ghi nhận theo chính sách doanh nghiệp. Bài này dùng chỉ tiêu *giá trị đơn hàng* để theo dõi đơn và *tiền đã thu* để theo dõi dòng tiền. Nếu dự án cần doanh thu kế toán, hãy bổ sung ngày và giá trị ghi nhận doanh thu riêng.

## 3. Chuẩn hóa dữ liệu đầu vào

Không lưu hai khoản thu vào hai cột kiểu Thu tháng 2 và Thu tháng 3 trong bảng đơn hàng. Cách đó khó mở rộng khi một đơn có ba, bốn hoặc nhiều lần thanh toán.

Tách thành hai bảng nghiệp vụ:

### 3.1. Bảng FactOrderLines — một dòng cho mỗi dòng hàng

| OrderLineID | OrderID | OrderDate | LineOrderValue |
|---|---|---|---:|
| BL-01 | B | 15/02/N | 120 |

Grain: **một dòng cho mỗi dòng hàng thuộc đơn hàng**. Trong dữ liệu mẫu, đơn B chỉ có một dòng hàng với giá trị 120. Nếu đơn thực tế có nhiều dòng, tổng LineOrderValue của các dòng thuộc đơn B phải bằng giá trị đơn 120.

Các trường tối thiểu:

- OrderLineID: mã dòng hàng duy nhất.
- OrderID: mã đơn chứa dòng hàng; có thể lặp khi một đơn có nhiều dòng.
- OrderDate: ngày đặt/xác nhận đơn theo định nghĩa nghiệp vụ.
- LineOrderValue: giá trị của dòng hàng theo đơn vị tiền đã thống nhất.

### 3.2. Bảng FactReceipts — một dòng cho mỗi lần nhận tiền

| ReceiptID | OrderID | ReceiptDate | ReceiptAmount |
|---|---|---|---:|
| B-01 | B | 20/02/N | 50 |
| B-02 | B | 10/03/N | 70 |
| **Tổng** | | | **120** |

Grain: **một dòng cho mỗi giao dịch nhận tiền được ghi nhận**.

Các trường tối thiểu:

- ReceiptID: mã giao dịch thu duy nhất.
- OrderID: mã đơn được thanh toán.
- ReceiptDate: ngày tiền được nhận hoặc ngày ghi nhận thu theo quy tắc đã thống nhất.
- ReceiptAmount: số tiền thu của giao dịch.

Một đơn có thể có nhiều dòng trong FactReceipts. Vì vậy không được giả định OrderID là duy nhất trong bảng thu tiền.

### 3.3. Vì sao không gộp hai bảng?

Nếu join FactOrderLines với FactReceipts thành một bảng phẳng, LineOrderValue 120 sẽ lặp lại trên hai dòng thanh toán:

| OrderLineID | OrderID | LineOrderValue | ReceiptDate | ReceiptAmount |
|---|---|---:|---|---:|
| BL-01 | B | 120 | 20/02/N | 50 |
| BL-01 | B | 120 | 10/03/N | 70 |

Khi cộng LineOrderValue, kết quả sai thành 240. Nếu đơn có nhiều dòng hàng và nhiều lần thu, phép join còn có thể nhân bản chéo giữa các dòng hàng và receipt. Đây là lỗi nhân bản dữ liệu do thay đổi grain sau join.

Giữ hai fact table riêng giúp:

- Cộng giá trị đơn đúng một lần.
- Cộng từng lần thu đúng theo ngày nhận tiền.
- Theo dõi một đơn được thanh toán nhiều đợt.
- Mở rộng sang hoàn tiền, điều chỉnh hoặc nhiều phương thức thu mà không phải thêm cột tháng.

## 4. Mô hình dữ liệu trong Power BI

### 4.1. Các bảng cần có

| Bảng | Grain | Vai trò |
|---|---|---|
| DimDate | Một dòng mỗi ngày | Lọc và phân tích theo thời gian |
| DimOrder | Một dòng mỗi OrderID | Dimension dùng chung cho đơn và khoản thu |
| FactOrderLines | Một dòng mỗi dòng hàng | Giá trị đơn theo ngày đặt |
| FactReceipts | Một dòng mỗi lần thu | Tiền thu theo ngày nhận |

DimOrder có danh sách OrderID duy nhất. Trong dự án lớn, bảng này có thể chứa thêm mã khách hàng, loại đơn, kênh bán hoặc thuộc tính đơn hàng; chỉ thêm các thuộc tính có định nghĩa và nguồn đáng tin cậy.

### 4.2. Sơ đồ quan hệ

```mermaid
flowchart TD
    Date["DimDate"] --> OrderLines["FactOrderLines"]
    Date --> Receipts["FactReceipts"]
    Order["DimOrder"] --> OrderLines
    Order --> Receipts
```

Tạo các quan hệ:

| Bên một | Bên nhiều | Khóa | Ý nghĩa |
|---|---|---|---|
| DimDate[Date] | FactOrderLines[OrderDate] | Date | Phân tích theo ngày đặt |
| DimDate[Date] | FactReceipts[ReceiptDate] | Date | Phân tích theo ngày nhận tiền |
| DimOrder[OrderID] | FactOrderLines[OrderID] | OrderID | Thuộc tính đơn lọc các dòng hàng |
| DimOrder[OrderID] | FactReceipts[OrderID] | OrderID | Thuộc tính đơn lọc các lần thu |

DimOrder có một dòng cho mỗi OrderID duy nhất. Cả FactOrderLines và FactReceipts đều có thể có nhiều dòng cho cùng một OrderID, nên hai quan hệ từ DimOrder là 1:n.

Đặt Cross filter direction là Single từ DimDate/DimOrder xuống các fact table. Dùng quan hệ active từ DimDate tới OrderDate trong FactOrderLines và từ DimDate tới ReceiptDate trong FactReceipts. Hai fact table có thể cùng nhận filter từ một dimension ngày vì chúng là hai nhánh riêng. Không tạo quan hệ trực tiếp giữa hai fact table. Hướng lọc một chiều từ dimension giúp tránh đường lọc vòng hoặc mơ hồ giữa các fact.

### 4.3. Bảng DimDate

DimDate cần có ít nhất:

- Date: kiểu Date, duy nhất, liên tục.
- Year: năm.
- MonthNumber: số tháng.
- MonthName: tên tháng.
- YearMonth: nhãn năm-tháng dùng để hiển thị và sắp xếp.
- YearMonthKey: khóa số theo dạng Year * 100 + MonthNumber để sắp xếp YearMonth theo thời gian.
- MonthEnd: ngày cuối tháng nếu cần chốt số dư.

Không dùng riêng tên tháng như Tháng 2 làm khóa thời gian nếu báo cáo có nhiều năm. Tháng 2 của năm N và tháng 2 của năm N+1 phải là hai kỳ khác nhau.

Đặt Sort by column của YearMonth là YearMonthKey, đánh dấu DimDate là Date table trong Power BI và kiểm tra ngày không trùng, không thiếu trong phạm vi báo cáo.

## 5. Nạp dữ liệu bằng Power Query

### 5.1. Chuẩn bị FactOrderLines

1. Nạp bảng dòng hàng của đơn hàng.
2. Đặt OrderLineID và OrderID thành Text để giữ mã có chữ hoặc số 0 ở đầu.
3. Đặt OrderDate thành Date.
4. Đặt LineOrderValue thành Decimal Number hoặc Fixed Decimal Number tùy độ chính xác tiền tệ.
5. Kiểm tra OrderLineID không rỗng và không trùng; OrderID có thể lặp nếu đơn có nhiều dòng hàng.
6. Kiểm tra tổng LineOrderValue theo OrderID bằng giá trị đơn nguồn và không âm ngoài các trường hợp nghiệp vụ cho phép.

### 5.2. Chuẩn bị FactReceipts

1. Nạp bảng giao dịch thu tiền.
2. Đặt ReceiptID và OrderID thành Text.
3. Đặt ReceiptDate thành Date.
4. Đặt ReceiptAmount thành Decimal Number hoặc Fixed Decimal Number.
5. Kiểm tra ReceiptID duy nhất.
6. Kiểm tra mỗi OrderID có tồn tại trong danh sách đơn.
7. Kiểm tra giao dịch thu có ngày và số tiền hợp lệ.

### 5.3. Tạo DimOrder

Tạo danh sách OrderID duy nhất từ nguồn đơn hàng hoặc bảng master đơn hàng. Không lấy distinct OrderID từ FactReceipts làm nguồn duy nhất vì có thể có đơn chưa thu khoản nào.

Có thể tạo DimOrder bằng Reference từ truy vấn đơn hàng rồi giữ lại OrderID và các thuộc tính đơn cần thiết, sau đó Remove Duplicates trên OrderID.

### 5.4. Kiểm tra chất lượng dữ liệu

| Kiểm tra | Kết quả mong đợi |
|---|---|
| FactOrderLines có OrderID B | Có ít nhất một dòng thuộc đơn B |
| Tổng LineOrderValue của B | 120 |
| FactReceipts có OrderID B | Có hai dòng |
| Tổng ReceiptAmount của B | 120 |
| ReceiptID | Không trùng |
| ReceiptDate | Đúng tháng 2 và tháng 3 |
| OrderID trong FactReceipts | Có khóa tương ứng trong DimOrder |
| Ngày | Nằm trong phạm vi DimDate |

Nếu khoản thu vượt giá trị đơn, không tự động cắt số tiền về 120. Ghi nhận ngoại lệ và xác định đó là thu thừa, tiền ứng trước, phí, hay dữ liệu sai.

## 6. Viết measure DAX

Các measure dưới đây giả định quan hệ DimDate và DimOrder đã được tạo như phần trước.

### 6.1. Giá trị đơn hàng

```dax
Order Value =
COALESCE (
    SUM ( FactOrderLines[LineOrderValue] ),
    0
)
```

Measure này cộng giá trị các dòng hàng trong filter context hiện tại. Vì tổng LineOrderValue theo OrderID bằng giá trị đơn, kết quả là tổng giá trị đơn. Khi trục biểu đồ là DimDate[YearMonth], measure phân nhóm theo tháng đặt vì quan hệ active đi tới FactOrderLines[OrderDate].

### 6.2. Tiền đã thu

```dax
Cash Collected =
COALESCE (
    SUM ( FactReceipts[ReceiptAmount] ),
    0
)
```

Khi trục biểu đồ là cùng DimDate[YearMonth], measure phân nhóm theo tháng nhận tiền vì quan hệ active đi tới FactReceipts[ReceiptDate].

### 6.3. Số dư chưa thu tại ngày chốt

Số dư chưa thu tại ngày chốt được tính bằng giá trị đơn lũy kế trừ tiền thu lũy kế đến ngày đó:

```dax
Outstanding As Of =
VAR AsOfDate =
    MAX ( DimDate[Date] )
VAR OrdersToDate =
    CALCULATE (
        [Order Value],
        FILTER (
            ALL ( DimDate ),
            DimDate[Date] <= AsOfDate
        )
    )
VAR ReceiptsToDate =
    CALCULATE (
        [Cash Collected],
        FILTER (
            ALL ( DimDate ),
            DimDate[Date] <= AsOfDate
        )
    )
RETURN
    OrdersToDate - ReceiptsToDate
```

ALL(DimDate) xóa filter ngày/tháng hiện tại để tính lũy kế từ đầu lịch sử tới ngày chốt đang xét. Các filter khác như khách hàng, khu vực hoặc loại đơn vẫn được giữ lại nếu có trong model.

Khi dùng measure này theo trục tháng, MAX(DimDate[Date]) là ngày lớn nhất trong tháng đang hiển thị. Do đó, giá trị trả về là số dư tại cuối mỗi tháng.

Measure giả định mọi giá trị đơn đều trở thành khoản phải thu theo quy tắc của bài, không có hủy đơn, điều chỉnh hoặc hoàn tiền. Trong dự án thật, cần xác định chính xác thời điểm phát sinh công nợ và xử lý các nghiệp vụ điều chỉnh.

### 6.4. Tùy chọn: tỷ lệ đã thu lũy kế

```dax
Collection Rate As Of =
VAR AsOfDate =
    MAX ( DimDate[Date] )
VAR OrdersToDate =
    CALCULATE (
        [Order Value],
        FILTER (
            ALL ( DimDate ),
            DimDate[Date] <= AsOfDate
        )
    )
VAR ReceiptsToDate =
    CALCULATE (
        [Cash Collected],
        FILTER (
            ALL ( DimDate ),
            DimDate[Date] <= AsOfDate
        )
    )
RETURN
    DIVIDE ( ReceiptsToDate, OrdersToDate )
```

Định dạng measure này là Percentage. Nếu chưa phát sinh giá trị đơn đến ngày chốt, DIVIDE trả BLANK theo mặc định thay vì tạo lỗi chia cho 0.

Không dùng tiền thu trong tháng chia cho giá trị đơn trong tháng để làm tỷ lệ thu nợ của tháng nếu hai khoản không thuộc cùng cohort. Với đơn B, tháng 3 có tiền thu 70 nhưng không có đơn mới; tỷ lệ 70/0 không có ý nghĩa.

## 7. Kết quả kỳ vọng cho đơn B

### 7.1. Giá trị đơn theo tháng đặt

| Tháng | Order Value |
|---|---:|
| Tháng 2/N | 120 |
| Tháng 3/N | 0 |

Toàn bộ giá trị đơn 120 được gắn với tháng 2, là tháng đặt đơn.

### 7.2. Tiền thu theo tháng nhận

| Tháng | Cash Collected |
|---|---:|
| Tháng 2/N | 50 |
| Tháng 3/N | 70 |
| **Tổng** | **120** |

Tiền thu được phân bổ theo ngày nhận tiền thực tế. Không chuyển 70 của tháng 3 ngược về tháng 2 chỉ vì đơn được đặt trong tháng 2.

### 7.3. Số dư chưa thu cuối tháng

| Ngày chốt | Giá trị đơn lũy kế | Tiền thu lũy kế | Outstanding As Of |
|---|---:|---:|---:|
| Cuối tháng 2/N | 120 | 50 | 70 |
| Cuối tháng 3/N | 120 | 120 | 0 |

Đối soát:

```text
120 - 50 = 70  (cuối tháng 2)
120 - (50 + 70) = 0  (cuối tháng 3)
```

Collection Rate As Of lần lượt là 50 / 120 = 41,67% ở cuối tháng 2 và 120 / 120 = 100% ở cuối tháng 3.

Nếu dashboard hiển thị số dư 70 ở tháng 2 và 0 ở tháng 3, đồng thời tiền thu lần lượt 50 và 70, mô hình đang phản ánh đúng dữ kiện của đơn B.

## 8. Thiết kế dashboard

Dashboard nên giúp người quản lý trả lời ba câu hỏi:

1. Có bao nhiêu giá trị đơn được tạo trong kỳ?
2. Trong kỳ đã thu được bao nhiêu tiền?
3. Tại cuối kỳ còn bao nhiêu giá trị chưa thu?

### 8.1. Trang Tổng quan

Các KPI card:

- Tổng giá trị đơn hàng.
- Tổng tiền đã thu.
- Số dư chưa thu tại ngày chốt.
- Tỷ lệ thu lũy kế.

Mỗi card cần có nhãn và mô tả rõ kỳ tính. Ví dụ, “Số dư chưa thu tại 31/03/N” khác với “Tiền chưa thu phát sinh riêng trong tháng 3”.

### 8.2. Biểu đồ theo tháng

Dùng clustered column chart hoặc combo chart với:

- Axis: DimDate[YearMonth].
- Series 1: Order Value.
- Series 2: Cash Collected.

Kết quả của đơn B:

| Tháng | Giá trị đơn | Tiền thu |
|---|---:|---:|
| Tháng 2/N | 120 | 50 |
| Tháng 3/N | 0 | 70 |

Measure Order Value và Cash Collected dùng COALESCE để hiển thị 0 khi tháng đó không có dòng fact. Nếu visual vẫn bỏ qua tháng không có dữ liệu, bật Show items with no data cho trường tháng trên trục và bảo đảm DimDate bao phủ đủ kỳ. Biểu đồ giúp nhìn thấy giá trị đơn phát sinh trước và tiền thu có thể tiếp tục ở kỳ sau.

### 8.3. Biểu đồ số dư cuối kỳ

Dùng line chart:

- Axis: DimDate[YearMonth].
- Values: Outstanding As Of.

Kết quả:

| Tháng | Số dư cuối tháng |
|---|---:|
| Tháng 2/N | 70 |
| Tháng 3/N | 0 |

### 8.4. Bảng chi tiết đơn hàng và thu tiền

Một bảng chi tiết có thể hiển thị:

| OrderID | Tháng đặt | Giá trị đơn | Lần thu | Ngày thu | Số tiền thu |
|---|---|---:|---|---|---:|
| B | Tháng 2/N | 120 | B-01 | 20/02/N | 50 |
| B | Tháng 2/N | 120 | B-02 | 10/03/N | 70 |

Đây là bảng phục vụ tra cứu. Không cộng cột Giá trị đơn trên bảng đã bung mỗi đơn thành nhiều lần thu, vì LineOrderValue sẽ lặp theo số receipt. Nếu cần tổng giá trị đơn trong visual có grain receipt, hãy dùng measure được thiết kế để tránh nhân bản hoặc tách visual theo đúng grain.

## 9. Kiểm tra và đối soát

### 9.1. Đối soát tổng tiền

Ba kiểm tra bắt buộc:

```text
SUM(FactOrderLines[LineOrderValue]) = 120
SUM(FactReceipts[ReceiptAmount]) = 120
Outstanding cuối tháng 3 = 0
```

### 9.2. Kiểm tra số dư âm

Nếu tổng tiền thu lũy kế lớn hơn giá trị đơn lũy kế, Outstanding As Of sẽ âm. Không tự động thay bằng 0 nếu chưa biết nguyên nhân. Có thể đó là:

- Thu thừa.
- Tiền ứng trước.
- Khoản thu được phân bổ sai đơn.
- Giá trị đơn thiếu hoặc bị hủy.
- Giao dịch thu bị ghi trùng.

Hãy tạo visual hoặc measure kiểm soát để đưa trường hợp này vào danh sách ngoại lệ.

### 9.3. Kiểm tra trùng lặp

- FactOrderLines: mỗi OrderLineID chỉ xuất hiện một lần; OrderID có thể lặp theo số dòng hàng.
- FactReceipts: mỗi ReceiptID chỉ xuất hiện một lần.
- Một OrderID có thể xuất hiện nhiều lần trong FactReceipts.
- DimOrder: OrderID phải duy nhất.
- DimDate: Date phải duy nhất và liên tục.

### 9.4. Kiểm tra ngày

Đảm bảo OrderDate và ReceiptDate có kiểu Date, không bị chuyển thành Text. Kiểm tra timezone nếu nguồn ghi timestamp theo UTC nhưng báo cáo theo giờ địa phương. Nếu một giao dịch phát sinh gần nửa đêm, chuyển đổi timezone sai có thể làm giao dịch rơi sang tháng khác.

## 10. Mở rộng mô hình cho các nghiệp vụ thực tế

Khi dự án có thêm dữ liệu, cần mở rộng có kiểm soát:

| Nghiệp vụ | Thiết kế bổ sung |
|---|---|
| Một đơn có nhiều lần thu | Giữ nhiều dòng FactReceipts |
| Một khoản thu thanh toán nhiều đơn | Thêm bảng phân bổ ReceiptAllocation với grain một dòng mỗi lần phân bổ |
| Hoàn tiền | Tạo FactRefunds hoặc giao dịch tiền có loại giao dịch rõ ràng |
| Hủy đơn | Có trạng thái đơn và ngày hủy; điều chỉnh khoản phải thu theo chính sách |
| Giảm giá sau khi xác nhận | Lưu adjustment riêng hoặc cập nhật có audit |
| Doanh thu ghi nhận khi giao hàng | Tạo FactRevenueRecognition theo ngày ghi nhận |
| Nhiều loại tiền tệ | Lưu currency code, tỷ giá và quy tắc quy đổi |
| Thu một phần hoặc trả thừa | Phân loại tiền chưa phân bổ và khoản phải thu theo đơn |

Nếu một khoản thu được phân bổ cho nhiều đơn, không lặp toàn bộ ReceiptAmount ở từng đơn. Hãy dùng bảng phân bổ để tổng các allocation không vượt số tiền giao dịch thu, trừ trường hợp có khoản chưa phân bổ được theo dõi riêng.

## 11. Quy trình thực hiện trong Power BI Desktop

### Bước 1: Chuẩn bị nguồn

Tạo hai bảng FactOrderLines và FactReceipts theo đúng grain. Thêm DimOrder và DimDate.

### Bước 2: Làm sạch bằng Power Query

Chuẩn hóa kiểu dữ liệu, khóa, ngày và số tiền. Loại bỏ dòng trùng theo khóa giao dịch sau khi đã xác minh; không xóa bản ghi chỉ vì giá trị bằng 0.

### Bước 3: Tạo quan hệ

Tạo quan hệ từ DimDate và DimOrder tới từng fact. Kiểm tra cardinality, filter direction và không tạo quan hệ fact-to-fact many-to-many.

### Bước 4: Tạo measures

Tạo Order Value, Cash Collected, Outstanding As Of và Collection Rate As Of. Định dạng tiền và tỷ lệ phù hợp.

### Bước 5: Dựng visual

Tạo KPI cards, biểu đồ giá trị đơn/tiền thu theo tháng, biểu đồ số dư cuối tháng và bảng chi tiết.

### Bước 6: Đối soát

Dùng một bảng kiểm tra nhỏ chỉ có đơn B. So sánh kết quả Power BI với bảng tính tay ở phần 7.

### Bước 7: Publish và vận hành

Publish lên workspace phù hợp. Thiết lập refresh theo nguồn dữ liệu, quyền truy cập, RLS nếu có nhiều khách hàng hoặc đơn vị, và theo dõi refresh history.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Ghi một dòng đơn B và hai cột Thu T2, Thu T3 | Khó mở rộng khi có nhiều lần thu | Dùng FactReceipts một dòng mỗi giao dịch |
| Gộp đơn hàng và khoản thu thành một bảng phẳng | Giá trị đơn bị lặp theo số lần thu | Tách fact theo grain |
| Gán toàn bộ 120 vào tiền thu tháng 2 | Tiền thu tháng 2 bị ghi cao | Ghi 50 tháng 2 và 70 tháng 3 |
| Dùng OrderDate để phân tích tiền thu | Khoản 70 bị chuyển về tháng 2 | Dùng ReceiptDate cho Cash Collected |
| Dùng ReceiptDate để phân tích giá trị đơn | Giá trị đơn bị phân bổ theo các lần thu | Dùng OrderDate cho Order Value |
| Gọi Order Value là doanh thu kế toán | Có thể sai thời điểm ghi nhận | Tách giá trị đơn và doanh thu ghi nhận |
| Nối trực tiếp hai fact bằng quan hệ many-to-many | Tổng tiền khó kiểm soát, dễ nhân bản | Dùng dimensions chung |
| Dùng tháng không có năm | Trộn tháng 2 của nhiều năm | Dùng YearMonth hoặc Date |
| Tính số dư chỉ bằng tiền thu trong tháng | Không mang số dư từ kỳ trước | Tính lũy kế tới ngày chốt |
| Dùng tỷ lệ tiền thu tháng chia đơn hàng tháng | Tỷ lệ sai khi thu khác kỳ đặt | Dùng tỷ lệ lũy kế hoặc cohort phù hợp |
| Không xử lý khoản thu thừa | Số dư âm bị che giấu | Đưa vào danh sách ngoại lệ |
| Cộng LineOrderValue trên bảng receipt detail | Đơn có nhiều lần thu bị cộng lặp | Dùng visual đúng grain hoặc measure phù hợp |

## 13. Bài thực hành

**Yêu cầu:** Bổ sung đơn B vào dashboard hiện có. Đơn được đặt trong tháng 2, giá trị 120; nhận 50 trong tháng 2 và 70 trong tháng 3.

### 13.1. Nhiệm vụ

1. Thêm một dòng hàng vào FactOrderLines.
2. Thêm hai dòng vào FactReceipts.
3. Tạo hoặc cập nhật DimOrder để có OrderID B.
4. Kiểm tra hai quan hệ ngày và hai quan hệ đơn hàng.
5. Tạo measure Order Value và Cash Collected.
6. Tạo measure Outstanding As Of.
7. Tạo biểu đồ giá trị đơn và tiền thu theo tháng.
8. Tạo biểu đồ số dư cuối tháng.
9. Tạo bảng chi tiết hai lần thu của đơn B.
10. Đối soát số liệu trước khi publish.

### 13.2. Dữ liệu cần nhập

FactOrderLines:

| OrderLineID | OrderID | OrderDate | LineOrderValue |
|---|---|---|---:|
| BL-01 | B | 15/02/N | 120 |

FactReceipts:

| ReceiptID | OrderID | ReceiptDate | ReceiptAmount |
|---|---|---|---:|
| B-01 | B | 20/02/N | 50 |
| B-02 | B | 10/03/N | 70 |

Ngày cụ thể là giả định để thực hành; giữ nguyên tháng và số tiền nếu nguồn thực tế có ngày khác.

## 14. Đáp án tự đối chiếu

| Chỉ tiêu | Tháng 2/N | Tháng 3/N |
|---|---:|---:|
| Giá trị đơn phát sinh | 120 | 0 |
| Tiền thu trong tháng | 50 | 70 |
| Giá trị đơn lũy kế | 120 | 120 |
| Tiền thu lũy kế | 50 | 120 |
| Số dư chưa thu cuối tháng | 70 | 0 |

Kiểm tra cuối:

- Tổng giá trị đơn B = 120.
- Tổng tiền thu của B = 50 + 70 = 120.
- Số dư cuối tháng 2 = 120 - 50 = 70.
- Số dư cuối tháng 3 = 120 - 120 = 0.
- Không được ghi 120 là tiền thu trong tháng 2.
- Không được cộng LineOrderValue hai lần khi hiển thị cùng hai receipt.

Nếu kết quả Power BI khác bảng trên, kiểm tra grain của từng fact, quan hệ ngày, filter context và cách viết measure lũy kế.

## 15. Checklist trước khi hoàn thành dự án

- [ ] FactOrderLines có dòng hàng của đơn B, tổng giá trị dòng hàng là 120.
- [ ] FactReceipts có hai dòng: 50 tháng 2 và 70 tháng 3.
- [ ] ReceiptID duy nhất và OrderID B tồn tại trong DimOrder.
- [ ] DimDate bao phủ cả tháng 2 và tháng 3 của năm N.
- [ ] OrderDate và ReceiptDate là kiểu Date.
- [ ] Quan hệ ngày lọc đúng cả hai fact theo ngày tương ứng.
- [ ] Không có quan hệ many-to-many trực tiếp giữa hai fact.
- [ ] Order Value theo tháng là 120 ở tháng 2 và 0 ở tháng 3.
- [ ] Cash Collected theo tháng là 50 ở tháng 2 và 70 ở tháng 3.
- [ ] Outstanding As Of cuối tháng 2 là 70.
- [ ] Outstanding As Of cuối tháng 3 là 0.
- [ ] Visual chi tiết không làm nhân bản giá trị đơn.
- [ ] Đã phân biệt giá trị đơn với doanh thu kế toán.
- [ ] Đã kiểm tra khoản thu thừa, khoản thu trùng và ngày ngoài lịch.
- [ ] Dashboard hiển thị kỳ và ngày chốt rõ ràng.

## 16. Tài liệu tham khảo

- Microsoft Learn: [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- Microsoft Learn: [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- Microsoft Learn: [Create and manage date tables in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-date-tables)
- Microsoft Learn: [CALCULATE function (DAX)](https://learn.microsoft.com/dax/calculate-function-dax)
- Microsoft Learn: [ALL function (DAX)](https://learn.microsoft.com/dax/all-function-dax)
- Microsoft Learn: [DIVIDE function (DAX)](https://learn.microsoft.com/dax/divide-function-dax)

**Kết luận:** Đơn B có giá trị 120 trong tháng đặt là tháng 2, nhưng tiền thu được ghi nhận theo hai thời điểm: 50 trong tháng 2 và 70 trong tháng 3. Mô hình Power BI cần tách FactOrderLines và FactReceipts theo đúng grain, dùng dimension ngày và đơn hàng chung, sau đó tính số dư lũy kế tại ngày chốt. Kết quả đúng là số dư 70 cuối tháng 2 và 0 cuối tháng 3; không nhân đôi giá trị đơn và không đồng nhất giá trị đặt hàng với doanh thu kế toán.
