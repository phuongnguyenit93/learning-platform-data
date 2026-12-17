# Tính doanh thu từng dòng bằng SUMX và kiểm tra tổng khi đơn giá thay đổi

Trong **Business Intelligence (BI)**, bảng bán hàng thường lưu từng dòng sản phẩm của một đơn hàng. Doanh thu của mỗi dòng được tính từ số lượng và đơn giá giao dịch; tổng doanh thu là tổng của các dòng sau khi tính riêng. Khi đơn giá thay đổi, nhóm BI cần biết chính xác dòng nào bị ảnh hưởng và tổng mới có khớp với số kiểm soát hay không.

Trong DAX, hàm lặp **`SUMX`** giải quyết bài toán này: hàm duyệt từng dòng của một bảng, tính biểu thức theo dòng hiện tại rồi cộng các kết quả. Vì vậy, bạn có thể tính doanh thu từ `Quantity × UnitPrice` mà không cần tạo một calculated column trung gian.

Bài học thuộc chương **Mẫu tính DAX** của module `BUSINESS_INTELLIGENCE`. Trọng tâm là tính doanh thu từng dòng bằng `SUMX`, theo dõi tác động khi đơn giá giao dịch thay đổi và đối soát tổng trước khi đưa chỉ số vào báo cáo.

Sau bài học, bạn có thể:

- Xác định hạt dữ liệu của bảng fact và công thức doanh thu cấp dòng.
- Viết measure DAX dùng `SUMX` để nhân số lượng với đơn giá trên từng dòng.
- Phân biệt `SUM` với `SUMX` và tránh nhân tổng số lượng với tổng đơn giá.
- Giải thích cách filter context giới hạn các dòng được `SUMX` duyệt.
- Cập nhật đơn giá của một giao dịch, tính phần chênh lệch và kiểm tra tổng mới.
- Phân biệt đơn giá thực tế trên giao dịch với giá niêm yết hiện hành trong danh mục.
- Dùng số kiểm soát độc lập để xác nhận doanh thu sau khi refresh.

## 1. Doanh thu tổng phải được tính từ các dòng giao dịch

Khi một đơn hàng có nhiều sản phẩm, mỗi dòng có thể có số lượng và đơn giá khác nhau. Doanh thu của một dòng:

\[
\text{Line Revenue} = \text{Quantity} \times \text{UnitPrice}
\]

Doanh thu của bảng:

\[
\text{Revenue} = \sum_{i=1}^{n}
(\text{Quantity}_i \times \text{UnitPrice}_i)
\]

Phép nhân diễn ra **trên từng dòng trước**, rồi mới cộng kết quả. Không thể thay thế bằng tích của tổng số lượng và tổng đơn giá, vì Quantity của một dòng phải đi cùng UnitPrice của chính dòng đó.

`SUMX` là iterator phù hợp cho mẫu tính này. Đối số thứ nhất là bảng cần duyệt; đối số thứ hai là biểu thức được đánh giá trong row context của từng dòng.

## 2. Tình huống thực hành: doanh số theo dòng sản phẩm

Toàn bộ tên, dữ liệu và số liệu dưới đây là **giả định để học**. Đơn vị đơn giá và doanh thu là **triệu VND**. Bảng `SalesLines` có hạt dữ liệu là **một dòng sản phẩm trong một đơn hàng**.

### 2.1. Dữ liệu giao dịch ban đầu

| LineID | OrderID | OrderDate | ProductKey | Quantity | UnitPrice | Line Revenue |
|---|---|---|---|---:|---:|---:|
| L001 | ORD-101 | 2026-01-05 | P01 | 2 | 100 | 200 |
| L002 | ORD-101 | 2026-01-05 | P02 | 1 | 250 | 250 |
| L003 | ORD-102 | 2026-01-10 | P01 | 3 | 100 | 300 |
| L004 | ORD-103 | 2026-01-12 | P03 | 2 | 300 | 600 |
| L005 | ORD-104 | 2026-01-20 | P02 | 2 | 250 | 500 |
| **Tổng** | | | | **10** | | **1.850** |

`Line Revenue` trong bảng chỉ là kết quả tính để người học kiểm tra. Ở phần thực hành, ta sẽ tính lại bằng DAX.

### 2.2. Kiểm soát ban đầu

| Sản phẩm | LineID | Revenue (triệu VND) |
|---|---|---:|
| P01 | L001, L003 | 500 |
| P02 | L002, L005 | 750 |
| P03 | L004 | 600 |
| **Tổng** | **5 dòng** | **1.850** |

Có 5 dòng giao dịch, tổng số lượng là 10 và tổng doanh thu là 1.850 triệu VND. Đây là baseline để so sánh sau khi đơn giá thay đổi.

## 3. Tạo measure doanh thu bằng SUMX

Nạp bảng `SalesLines` vào Power BI hoặc Excel Data Model. Chọn bảng này, mở **Modeling → New measure** và nhập:

```dax
Revenue :=
SUMX(
    SalesLines,
    SalesLines[Quantity] * SalesLines[UnitPrice]
)
```

Measure có hai phần:

- `SalesLines` là bảng mà `SUMX` sẽ duyệt. Nếu visual hoặc slicer đã lọc bảng, iterator chỉ xử lý những dòng còn lại trong filter context đó.
- `SalesLines[Quantity] * SalesLines[UnitPrice]` là biểu thức tính cho từng dòng. Trong mỗi lần lặp, DAX đọc Quantity và UnitPrice của cùng một dòng rồi nhân chúng.

Khi không có bộ lọc, kết quả:

\[
200 + 250 + 300 + 600 + 500 = 1{,}850
\]

Measure `Revenue` trả về **1.850 triệu VND**.

### 3.1. Cách DAX duyệt từng dòng

Có thể đọc `SUMX` như quy trình:

1. Lấy tập dòng của `SalesLines` sau khi áp dụng filter context.
2. Đặt row context lên dòng đầu tiên.
3. Tính `Quantity × UnitPrice` của dòng hiện tại.
4. Chuyển sang dòng tiếp theo và lặp lại phép tính.
5. Cộng tất cả kết quả thành một giá trị.

Với dữ liệu ban đầu, các kết quả theo dòng lần lượt là 200, 250, 300, 600 và 500. Tổng là 1.850.

`SUMX` không bắt buộc phải có calculated column `Line Revenue`. Biểu thức được tính khi measure được đánh giá. Điều này hữu ích khi muốn tái sử dụng phép tính theo các bộ lọc khác nhau mà không lưu thêm một cột cho mỗi dòng.

## 4. Phân biệt SUM và SUMX

`SUM` nhận một cột số và cộng các giá trị trong cột đó:

```dax
Revenue from Amount Column :=
SUM(SalesLines[LineRevenue])
```

Công thức này phù hợp nếu nguồn đã có cột doanh thu dòng hoặc bạn đã tạo calculated column `LineRevenue`.

`SUMX` nhận một bảng và một biểu thức:

```dax
Revenue :=
SUMX(
    SalesLines,
    SalesLines[Quantity] * SalesLines[UnitPrice]
)
```

Dùng `SUMX` khi giá trị cần cộng phải được tính từ một hay nhiều cột theo từng dòng. Nếu đã có sẵn cột doanh thu dòng đúng chuẩn, `SUM` thường đơn giản hơn.

Không viết phép tính sau để thay thế:

```dax
-- Sai về logic doanh thu:
SUM(SalesLines[Quantity]) *
SUM(SalesLines[UnitPrice])
```

Với dữ liệu ban đầu, tổng Quantity là 10 và tổng UnitPrice là 1.000. Nhân hai tổng cho kết quả 10.000 triệu VND, trong khi doanh thu đúng là 1.850 triệu VND. Phép tính này đã ghép số lượng của dòng này với đơn giá của dòng khác, làm mất quan hệ giữa hai giá trị cùng giao dịch.

## 5. Kiểm tra tổng khi đơn giá một dòng thay đổi

Giả sử nhà cung cấp cập nhật giá sản phẩm P01 từ ngày 10/01/2026. Giao dịch L003 được xác nhận có đơn giá thực tế mới là **120 triệu VND**, thay cho 100 triệu VND. L001 diễn ra ngày 05/01 và vẫn giữ đơn giá đã bán là 100 triệu VND.

Chỉ cập nhật UnitPrice của dòng L003:

| LineID | OrderDate | ProductKey | Quantity | UnitPrice cũ | UnitPrice mới | Revenue mới |
|---|---|---|---:|---:|---:|---:|
| L001 | 2026-01-05 | P01 | 2 | 100 | 100 | 200 |
| L002 | 2026-01-05 | P02 | 1 | 250 | 250 | 250 |
| L003 | 2026-01-10 | P01 | 3 | 100 | 120 | 360 |
| L004 | 2026-01-12 | P03 | 2 | 300 | 300 | 600 |
| L005 | 2026-01-20 | P02 | 2 | 250 | 250 | 500 |
| **Tổng** | | | **10** | | | **1.910** |

Doanh thu mới của L003:

\[
3 \times 120 = 360
\]

Mức tăng ở dòng này:

\[
3 \times (120 - 100) = 60
\]

Do đó:

\[
\text{Revenue mới} = 1{,}850 + 60 = 1{,}910
\]

Khi dữ liệu nguồn được cập nhật và mô hình refresh, measure `Revenue` tự tính lại. Không cần sửa công thức DAX vì biểu thức vẫn là Quantity nhân UnitPrice trên từng dòng.

### 5.1. Đối soát theo sản phẩm sau thay đổi

| Sản phẩm | Revenue cũ | Revenue mới | Chênh lệch |
|---|---:|---:|---:|
| P01 | 500 | 560 | +60 |
| P02 | 750 | 750 | 0 |
| P03 | 600 | 600 | 0 |
| **Tổng** | **1.850** | **1.910** | **+60** |

Kiểm tra chéo:

- Chỉ P01 thay đổi.
- L001 giữ nguyên 200.
- L003 tăng từ 300 lên 360.
- Các dòng còn lại giữ nguyên.
- Tổng mới phải tăng đúng 60 triệu VND.

Nếu measure trả về 1.950 hoặc 2.010, hãy kiểm tra xem giá mới có bị áp dụng nhầm cho nhiều dòng hoặc có dòng bị nhân bản trong mô hình hay không.

## 6. Đối chiếu tổng với số kiểm soát độc lập

Trong vận hành, tổng doanh thu tính từ fact nên được so sánh với số kiểm soát đã được phê duyệt. Ví dụ, sau khi xác nhận thay đổi đơn giá, bảng kiểm soát `RevenueControl` có một dòng:

| PeriodStart | ExpectedRevenue |
|---|---:|
| 2026-01-01 | 1.910 |

Đơn vị `ExpectedRevenue` là triệu VND. Bảng kiểm soát phải đến từ nguồn đối soát được quản lý, không được tính lại từ chính bảng SalesLines cần kiểm tra.

Nếu filter context đang chọn đúng một kỳ và bảng kiểm soát có đúng một giá trị tương ứng, tạo measure:

```dax
Revenue Variance :=
VAR ExpectedRevenue =
    SELECTEDVALUE(RevenueControl[ExpectedRevenue])
RETURN
    IF(
        ISBLANK(ExpectedRevenue),
        BLANK(),
        [Revenue] - ExpectedRevenue
    )
```

Measure trạng thái:

```dax
Revenue Check :=
VAR ExpectedRevenue =
    SELECTEDVALUE(RevenueControl[ExpectedRevenue])
VAR Difference =
    [Revenue] - ExpectedRevenue
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(ExpectedRevenue), "NO CONTROL",
        ABS(Difference) <= 0.01, "OK",
        "CHECK"
    )
```

Với doanh thu thực tế 1.910 và kiểm soát 1.910, `Revenue Variance` bằng 0 và `Revenue Check` trả về `OK`. Ngưỡng 0,01 triệu VND tương đương 10.000 VND trong ví dụ; thay đổi ngưỡng theo đơn vị và chính sách đối soát.

`SELECTEDVALUE` chỉ trả về một giá trị khi filter context xác định duy nhất một giá trị kiểm soát. Nếu không chọn kỳ hoặc chọn nhiều kỳ, measure có thể trả blank/`NO CONTROL`. Trong mô hình nhiều kỳ, cần dùng dimension tháng hoặc cơ chế lọc nhất quán để doanh thu và số kiểm soát đang so sánh cùng một phạm vi thời gian.

## 7. Đơn giá giao dịch và giá hiện hành trong danh mục

Đây là một rủi ro mô hình dữ liệu quan trọng. `SalesLines[UnitPrice]` trong ví dụ là **đơn giá thực tế được áp dụng cho giao dịch**. Nó ghi lại mức giá khách hàng đã mua tại thời điểm phát sinh.

Giá hiện hành trong `DimProduct` có thể thay đổi. Nếu dùng `RELATED(DimProduct[CurrentUnitPrice])` để tính lại doanh thu cho mọi dòng lịch sử, một lần đổi giá sản phẩm có thể viết lại doanh thu quá khứ.

Ví dụ, nếu giá hiện hành của P01 là 120 và áp dụng giá đó cho cả L001 lẫn L003:

- L001 sẽ bị tính thành 2 × 120 = 240 thay vì 200.
- L003 là 3 × 120 = 360.
- Doanh thu P01 thành 600 thay vì 560.
- Tổng toàn bảng thành **1.950 triệu VND**, cao hơn doanh thu giao dịch đúng 40 triệu VND.

Để báo cáo doanh thu thực tế:

- Lưu đơn giá đã bán trên từng dòng fact hoặc lưu giá áp dụng theo lịch sử hiệu lực.
- Không thay thế giá giao dịch lịch sử bằng giá hiện hành của danh mục.
- Nếu chỉ có bảng giá theo thời gian, phải tra đúng mức giá có hiệu lực tại ngày giao dịch (as-of date).
- Lưu dấu vết điều chỉnh khi giao dịch đã ghi nhận được cập nhật sau đó.

`SUMX` tính đúng theo các giá trị được đưa vào biểu thức. Nó không thể tự quyết định một cột giá là giá niêm yết, giá lịch sử hay giá đã thanh toán; điều đó phải được xác định từ mô hình và quy tắc nghiệp vụ.

## 8. Tái sử dụng measure theo sản phẩm và thời gian

Measure:

```dax
Revenue :=
SUMX(
    SalesLines,
    SalesLines[Quantity] * SalesLines[UnitPrice]
)
```

Có thể dùng trong nhiều visual:

| Visual | Trường phân nhóm | Kết quả |
|---|---|---|
| Card | Không có nhóm | 1.910 triệu VND |
| Table | ProductKey | P01 = 560; P02 = 750; P03 = 600 |
| Column chart | ProductName | Một cột cho mỗi sản phẩm |
| Line chart | YearMonth từ DimDate | Doanh thu theo tháng |

Nếu `DimProduct` có quan hệ một-nhiều với `SalesLines`, visual dùng `DimProduct[ProductName]` sẽ lọc bảng fact theo sản phẩm. `SUMX` chỉ duyệt các dòng còn lại trong filter context.

Nếu dùng slicer tháng, measure cũng chỉ tính các dòng trong tháng đang chọn, miễn là quan hệ giữa `DimDate` và `SalesLines` được thiết lập đúng. Không cần viết measure riêng cho từng sản phẩm hoặc tháng.

## 9. Calculated column hay measure SUMX?

Có thể tạo calculated column:

```dax
LineRevenue =
    SalesLines[Quantity] * SalesLines[UnitPrice]
```

Sau đó dùng measure:

```dax
Revenue from Column :=
SUM(SalesLines[LineRevenue])
```

Hai cách có thể cho cùng tổng trong cùng filter context, nhưng khác mục đích:

| Calculated column + SUM | Measure với SUMX |
|---|---|
| Tính và lưu doanh thu cho từng dòng khi xử lý mô hình. | Tính biểu thức theo dòng khi measure được đánh giá. |
| Hữu ích nếu cần dùng giá trị dòng để lọc, phân nhóm, hiển thị chi tiết hoặc xuất. | Hữu ích nếu chỉ cần tổng doanh thu và muốn tránh lưu cột trung gian. |
| Có thể làm tăng dung lượng mô hình. | Thường tiết kiệm bộ nhớ hơn, nhưng chi phí tính toán phụ thuộc số dòng và biểu thức. |
| Giá trị dòng không đổi theo slicer. | Tổng measure thay đổi theo filter context. |

Nếu nguồn đã cung cấp `LineRevenue` đúng định nghĩa, `SUM` là đủ. Nếu doanh thu cần được tính từ Quantity và UnitPrice trong mô hình, `SUMX` là mẫu tính trực tiếp.

## 10. Lỗi thường gặp khi dùng SUMX

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| Tổng doanh thu lớn bất thường | Nhân tổng Quantity với tổng UnitPrice hoặc dữ liệu bị nhân bản do quan hệ. | Dùng SUMX theo từng dòng; kiểm tra hạt dữ liệu và quan hệ. |
| Tổng không thay đổi sau khi sửa đơn giá | Nguồn chưa refresh, visual dùng measure khác hoặc cột giá không phải cột giao dịch. | Kiểm tra nguồn, refresh và trường được dùng trong measure. |
| Tất cả dòng lịch sử đổi theo giá hiện tại | Công thức lấy CurrentUnitPrice từ dimension. | Dùng giá giao dịch hoặc bảng giá có hiệu lực theo thời gian. |
| Doanh thu theo sản phẩm bị lặp | Dimension không lọc được fact hoặc khóa dimension bị trùng. | Kiểm tra quan hệ một-nhiều và khóa. |
| Measure tổng đúng nhưng chênh lệch từng dòng | Đơn giá hoặc số lượng nguồn sai, hoặc quy tắc làm tròn khác nhau. | Đối chiếu LineID, Quantity, UnitPrice và chính sách làm tròn. |
| Revenue Check báo NO CONTROL | Không có đúng một số kiểm soát trong filter context. | Chọn kỳ và bảo đảm số kiểm soát tương ứng tồn tại. |
| Chênh lệch nhỏ nhưng bị CHECK | Tolerance không phù hợp đơn vị hoặc độ chính xác. | Xác nhận ngưỡng với chủ sở hữu KPI; không tự nới ngưỡng để che sai lệch. |

## 11. Bài tập thực hành

Dùng bảng `SalesLines` ở mục 2. Đơn vị là triệu VND. Sau đó cập nhật đơn giá của L003 từ 100 lên 120; các dòng khác giữ nguyên.

Tự giải trước khi xem đáp án:

1. Viết measure `Revenue` bằng `SUMX`.
2. Tính doanh thu của từng dòng trước khi thay đổi đơn giá.
3. Tính tổng doanh thu ban đầu.
4. Sau khi đổi UnitPrice của L003 thành 120, tính doanh thu mới của dòng này.
5. Tính phần doanh thu tăng thêm do thay đổi đơn giá.
6. Tính tổng doanh thu mới và đối chiếu với số kiểm soát 1.910 triệu VND.
7. Tính doanh thu P01 trước và sau thay đổi.
8. Vì sao `SUM(Quantity) * SUM(UnitPrice)` không phải cách tính doanh thu?
9. Nếu lấy giá hiện hành P01 = 120 áp dụng cho cả L001 và L003, tổng bị sai bao nhiêu so với cách lưu giá giao dịch?
10. Nêu các kiểm tra cần thực hiện sau khi refresh mô hình.

### Đáp án tự đối chiếu

1. `Revenue := SUMX(SalesLines, SalesLines[Quantity] * SalesLines[UnitPrice])`.
2. L001 = 200; L002 = 250; L003 = 300; L004 = 600; L005 = 500 triệu VND.
3. Tổng ban đầu = **1.850 triệu VND**.
4. L003 mới = 3 × 120 = **360 triệu VND**.
5. Mức tăng = 3 × (120 − 100) = **60 triệu VND**.
6. Tổng mới = 1.850 + 60 = **1.910 triệu VND**; khớp kiểm soát, variance bằng 0.
7. P01 ban đầu = 200 + 300 = **500 triệu VND**; sau thay đổi = 200 + 360 = **560 triệu VND**.
8. Vì tổng Quantity và tổng UnitPrice không còn ghép theo đúng dòng; tích hai tổng không bằng tổng các tích từng dòng.
9. L001 bị tính tăng sai 2 × (120 − 100) = **40 triệu VND**; tổng sẽ thành 1.950 thay vì 1.910 triệu VND.
10. Kiểm tra số dòng, khóa LineID duy nhất, Quantity, UnitPrice, doanh thu từng dòng, tổng theo sản phẩm, tổng toàn kỳ, filter context và số kiểm soát độc lập.

## 12. Checklist trước khi công bố doanh thu

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Hạt dữ liệu** | Mỗi dòng fact đại diện đúng một dòng sản phẩm/giao dịch. |
| **Công thức** | Dùng SUMX để nhân Quantity và UnitPrice trên cùng dòng. |
| **Đơn giá** | Xác định rõ giá giao dịch thực tế, không nhầm với giá hiện hành. |
| **Thay đổi giá** | Có ngày hiệu lực, dòng bị ảnh hưởng và lý do cập nhật. |
| **Đối soát dòng** | Kiểm tra LineID, Quantity, UnitPrice và Line Revenue. |
| **Đối soát tổng** | Tổng mới = tổng cũ + phần chênh lệch được giải thích. |
| **Filter context** | Kiểm tra kết quả theo sản phẩm, tháng và các slicer. |
| **Số kiểm soát** | So sánh với nguồn độc lập, cùng kỳ và cùng đơn vị. |
| **Mô hình** | Quan hệ dimension-fact không làm nhân bản dòng giao dịch. |
| **Bàn giao** | Ghi nhận thời điểm refresh, số kiểm soát và người xác nhận. |

**Ghi nhớ:** `SUMX` duyệt từng dòng, tính `Quantity × UnitPrice` rồi cộng kết quả. Khi đơn giá thay đổi, chỉ những dòng giao dịch thực sự chịu thay đổi mới được cập nhật; measure tự tính lại sau refresh. Hãy lưu đúng đơn giá thực tế của giao dịch, kiểm tra phần chênh lệch ở cấp dòng và tổng, rồi đối chiếu với số kiểm soát độc lập trước khi công bố báo cáo.
