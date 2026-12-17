# Tính mức tăng tuyệt đối và tỷ lệ tăng khi kỳ gốc bằng không

## 1. Bài toán kinh doanh

Khi so sánh doanh thu kỳ này với kỳ trước, người làm báo cáo thường trình bày hai chỉ tiêu: mức tăng/giảm tuyệt đối và tỷ lệ tăng/giảm phần trăm. Mức tăng tuyệt đối là phép trừ giữa hai kỳ. Tỷ lệ tăng thường lấy mức chênh lệch chia cho giá trị kỳ gốc.

Vấn đề xuất hiện khi kỳ gốc bằng 0. Nếu doanh thu kỳ trước là 0 và kỳ này là 40 triệu đồng, mức tăng tuyệt đối là 40 triệu đồng nhưng tỷ lệ tăng phần trăm không xác định vì phép chia cho 0 không có kết quả hữu hạn. Nếu cả hai kỳ đều bằng 0, mức chênh lệch là 0 nhưng tỷ lệ phần trăm vẫn không xác định theo công thức thông thường.

Trong chương **Phân tích thời gian với DAX** của module **BUSINESS_INTELLIGENCE**, bài này hướng dẫn xây dựng measure so sánh cùng kỳ năm trước, xử lý rõ trường hợp kỳ gốc bằng 0, phân biệt dữ liệu bằng 0 với dữ liệu thiếu và trình bày kết quả để người đọc không hiểu nhầm. Mục tiêu là giữ được mức tăng tuyệt đối, đồng thời hiển thị tỷ lệ phần trăm một cách có ý nghĩa.

Sau bài học, bạn có thể:

- Tính doanh thu kỳ hiện tại, kỳ gốc, chênh lệch tuyệt đối và tỷ lệ thay đổi.
- Dùng SAMEPERIODLASTYEAR hoặc DATEADD với bảng ngày chuẩn.
- Dùng DIVIDE để xử lý mẫu số bằng 0 mà không phát sinh lỗi chia.
- Phân biệt kỳ gốc bằng 0 với kỳ gốc không có dữ liệu.
- Gắn nhãn “Phát sinh mới” hoặc “Không xác định” thay vì tự gán tỷ lệ 100%.
- Hiểu vì sao tổng tỷ lệ tăng được tính lại từ tổng doanh thu, không phải trung bình các tỷ lệ theo tháng.
- Xử lý riêng chỉ tiêu có thể mang giá trị âm như lợi nhuận.

## 2. Định nghĩa chỉ tiêu

Giả sử:

- C là giá trị kỳ hiện tại.
- B là giá trị kỳ gốc dùng để so sánh, ví dụ cùng kỳ năm trước.

**Mức tăng/giảm tuyệt đối:**

\[
\Delta = C-B
\]

**Tỷ lệ tăng/giảm thông thường:**

\[
g = \frac{C-B}{B}\times 100\%
\]

Công thức tỷ lệ chỉ có ý nghĩa khi B khác 0 và cách diễn giải phù hợp với bản chất chỉ tiêu. Khi B = 0, phép chia không xác định. Không được tự động thay kết quả bằng 100%, 0% hoặc một số tùy ý.

### 2.1. Quy tắc trình bày khi kỳ gốc bằng 0

| Kỳ gốc B | Kỳ hiện tại C | Chênh lệch tuyệt đối | Tỷ lệ thông thường | Nhãn gợi ý |
|---:|---:|---:|---|---|
| 0 | 40 triệu | +40 triệu | Không xác định | Phát sinh mới |
| 0 | 0 | 0 | Không xác định | Cả hai kỳ bằng 0 |
| 0 | -10 triệu | -10 triệu | Không xác định | Kiểm tra dấu và định nghĩa |
| 100 triệu | 150 triệu | +50 triệu | +50% | Tăng |
| 100 triệu | 60 triệu | -40 triệu | -40% | Giảm |
| 100 triệu | 0 | -100 triệu | -100% | Không phát sinh trong kỳ hiện tại |

Với chỉ tiêu doanh thu không âm, hai tình huống kỳ gốc bằng 0 thường là “phát sinh mới” hoặc “không phát sinh ở cả hai kỳ”. Nếu chỉ tiêu có thể âm, chẳng hạn lợi nhuận, cần thêm quy tắc diễn giải riêng ở mục 11.

### 2.2. Phạm vi kỳ so sánh

Bài thực hành dùng so sánh cùng tháng năm trước (*year-over-year*, YoY). Một measure khác có thể so với tháng trước (*month-over-month*, MoM), quý trước hoặc kỳ kế hoạch. Công thức xử lý mẫu số bằng 0 vẫn giống nhau; chỉ phần xác định kỳ gốc thay đổi.

## 3. Bộ dữ liệu thực hành

Tạo bảng FactMonthlySales với một hàng cho mỗi tháng. Mỗi tháng trong fixture đều có bản ghi, kể cả tháng doanh thu bằng 0. Giá trị 0 là dữ liệu đã xác nhận không phát sinh doanh thu, không phải ô trống do chưa tải dữ liệu.

### 3.1. FactMonthlySales

| MonthStart | SalesAmount | Ghi chú |
|---|---:|---|
| 2025-01-01 | 100.000.000 | Có doanh thu |
| 2025-02-01 | 0 | Kỳ gốc bằng 0 |
| 2025-03-01 | 80.000.000 | Có doanh thu |
| 2025-04-01 | 0 | Cả hai kỳ không phát sinh |
| 2026-01-01 | 150.000.000 | Tăng so với kỳ gốc |
| 2026-02-01 | 40.000.000 | Phát sinh mới từ nền 0 |
| 2026-03-01 | 60.000.000 | Giảm so với kỳ gốc |
| 2026-04-01 | 0 | Cả hai kỳ bằng 0 |

Đơn vị SalesAmount là VND. Dữ liệu có bốn tháng so sánh từ tháng 1 đến tháng 4 của hai năm.

### 3.2. Kết quả mong đợi theo tháng

| Tháng 2026 | Kỳ gốc 2025 | Kỳ hiện tại 2026 | Chênh lệch | Tỷ lệ tăng/giảm |
|---|---:|---:|---:|---|
| 01 | 100.000.000 | 150.000.000 | +50.000.000 | +50% |
| 02 | 0 | 40.000.000 | +40.000.000 | Không xác định — Phát sinh mới |
| 03 | 80.000.000 | 60.000.000 | -20.000.000 | -25% |
| 04 | 0 | 0 | 0 | Không xác định — Cả hai kỳ bằng 0 |
| **Tổng** | **180.000.000** | **250.000.000** | **+70.000.000** | **+38,89%** |

Tổng tỷ lệ là 70.000.000 / 180.000.000 = 38,89%. Đây là tỷ lệ tính trên tổng kỳ, không phải trung bình cộng các tỷ lệ theo tháng.

## 4. Tạo bảng ngày chuẩn và quan hệ

Time intelligence trong DAX cần một bảng ngày có một dòng cho mỗi ngày liên tục, không trùng ngày và bao phủ đủ kỳ hiện tại lẫn kỳ gốc.

Tạo calculated table:

~~~dax
DimDate =
ADDCOLUMNS (
    CALENDAR (
        DATE ( 2025, 1, 1 ),
        DATE ( 2026, 12, 31 )
    ),
    "Year", YEAR ( [Date] ),
    "MonthNo", MONTH ( [Date] ),
    "YearMonth", FORMAT ( [Date], "yyyy-MM" ),
    "YearMonthSort", YEAR ( [Date] ) * 100 + MONTH ( [Date] )
)
~~~

Trong Model view:

1. Đặt DimDate[Date] ở phía 1.
2. Tạo quan hệ Active One-to-many từ DimDate[Date] tới FactMonthlySales[MonthStart].
3. Đặt Cross filter direction = Single.
4. Đánh dấu DimDate là Date table, dùng cột Date.
5. Chọn DimDate[YearMonth] và Sort by column = DimDate[YearMonthSort].

FactMonthlySales[MonthStart] phải có kiểu Date và chứa ngày đầu tháng. Một bộ lọc tháng trên DimDate sẽ giữ toàn bộ ngày trong tháng; quan hệ sẽ lọc bản ghi fact có MonthStart ở ngày đầu tháng tương ứng.

## 5. Tạo measure kỳ hiện tại và kỳ gốc

Measure doanh thu:

~~~dax
Sales Amount =
SUM ( FactMonthlySales[SalesAmount] )
~~~

Measure cùng kỳ năm trước:

~~~dax
Sales Previous Year =
CALCULATE (
    [Sales Amount],
    SAMEPERIODLASTYEAR ( DimDate[Date] )
)
~~~

SAMEPERIODLASTYEAR dịch tập ngày trong filter context hiện tại lùi một năm. Khi Matrix có DimDate[YearMonth] ở Rows và đang hiển thị năm 2026, measure lấy tháng tương ứng năm 2025. Có thể dùng DATEADD(DimDate[Date], -1, YEAR) thay cho SAMEPERIODLASTYEAR trong mẫu YoY này.

~~~dax
Sales Previous Year (DATEADD) =
CALCULATE (
    [Sales Amount],
    DATEADD ( DimDate[Date], -1, YEAR )
)
~~~

Hai measure kỳ gốc phải cho kết quả giống nhau trong các ngữ cảnh tháng/năm liên tục của bài thực hành. Nếu báo cáo dùng kỳ không liên tục hoặc lựa chọn ngày đặc biệt, cần kiểm tra hành vi của hàm time intelligence và định nghĩa kỳ so sánh trước khi phát hành.

## 6. Tính mức tăng tuyệt đối

Chênh lệch tuyệt đối là phép trừ. Giữ BLANK nếu một trong hai kỳ không có dữ liệu để tránh biến “thiếu kỳ so sánh” thành 0:

~~~dax
Sales Change =
VAR CurrentSales =
    [Sales Amount]
VAR PriorSales =
    [Sales Previous Year]
RETURN
    IF (
        ISBLANK ( CurrentSales )
            || ISBLANK ( PriorSales ),
        BLANK (),
        CurrentSales - PriorSales
    )
~~~

Khi kỳ gốc bằng 0 nhưng có bản ghi xác nhận, measure vẫn tính bình thường:

- Tháng 02: 40.000.000 - 0 = **+40.000.000 VND**.
- Tháng 04: 0 - 0 = **0 VND**.

Không dùng điều kiện PriorSales = 0 để trả BLANK cho Sales Change. Kỳ gốc bằng 0 không ngăn cản phép trừ; nó chỉ làm tỷ lệ phần trăm không xác định.

## 7. Tính tỷ lệ tăng có xử lý mẫu số bằng 0

Dùng DIVIDE thay cho toán tử chia trực tiếp:

~~~dax
Sales Growth % =
VAR CurrentSales =
    [Sales Amount]
VAR PriorSales =
    [Sales Previous Year]
VAR ChangeAmount =
    CurrentSales - PriorSales
RETURN
    IF (
        ISBLANK ( CurrentSales )
            || ISBLANK ( PriorSales ),
        BLANK (),
        DIVIDE (
            ChangeAmount,
            PriorSales
        )
    )
~~~

DIVIDE trả BLANK khi mẫu số bằng 0 và không được cung cấp kết quả thay thế. Đây là hành vi phù hợp khi tỷ lệ không xác định. Định dạng measure là Percentage, chọn số chữ số thập phân phù hợp với báo cáo.

Kết quả:

| Tháng | Sales Change | Sales Growth % |
|---|---:|---:|
| 2026-01 | +50.000.000 | 50% |
| 2026-02 | +40.000.000 | BLANK |
| 2026-03 | -20.000.000 | -25% |
| 2026-04 | 0 | BLANK |

Không thay mẫu số 0 bằng 1 để tránh lỗi chia; việc đó tạo ra một tỷ lệ không có ý nghĩa kinh doanh. Cũng không ép mọi trường hợp kỳ gốc bằng 0 thành 100%.

## 8. Thêm nhãn giải thích trường hợp không xác định

BLANK đúng về mặt tính toán nhưng người xem có thể không biết vì sao tỷ lệ trống. Tạo measure trạng thái riêng:

~~~dax
Sales Growth Status =
VAR CurrentSales =
    [Sales Amount]
VAR PriorSales =
    [Sales Previous Year]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( CurrentSales ), "Chưa có dữ liệu kỳ hiện tại",
        ISBLANK ( PriorSales ), "Chưa có dữ liệu kỳ gốc",
        PriorSales = 0 && CurrentSales = 0,
            "Cả hai kỳ bằng 0 — Tỷ lệ không xác định",
        PriorSales = 0 && CurrentSales > 0,
            "Phát sinh mới — Tỷ lệ không xác định",
        PriorSales = 0 && CurrentSales < 0,
            "Kỳ gốc bằng 0 — Cần kiểm tra dấu",
        PriorSales < 0,
            "Kỳ gốc âm — Kiểm tra quy ước tỷ lệ",
        "Có thể tính tỷ lệ"
    )
~~~

Đưa Sales Growth Status vào Table hoặc Matrix cùng Sales Amount, Sales Previous Year, Sales Change và Sales Growth %. Người đọc sẽ thấy mức tăng tuyệt đối ngay cả khi tỷ lệ không thể tính.

### 8.1. Vì sao cần phân biệt BLANK với 0?

| Trường hợp | Ý nghĩa | Cách xử lý |
|---|---|---|
| PriorSales = 0, có bản ghi kỳ gốc | Đã xác nhận kỳ gốc không phát sinh | Giữ Sales Change; Growth % là BLANK; trạng thái “Phát sinh mới” hoặc “Cả hai kỳ bằng 0”. |
| PriorSales = BLANK | Không có dữ liệu kỳ gốc trong ngữ cảnh | Không kết luận là tăng từ 0; trạng thái “Chưa có dữ liệu kỳ gốc”. |
| CurrentSales = 0, có bản ghi kỳ hiện tại | Đã xác nhận kỳ này không phát sinh | Tính chênh lệch nếu có kỳ gốc; tỷ lệ có thể là -100% nếu kỳ gốc dương. |
| CurrentSales = BLANK | Chưa có dữ liệu kỳ hiện tại | Không coi là 0 nếu chưa xác nhận dữ liệu đã tải đầy đủ. |

Với dữ liệu giao dịch, không có dòng fact có thể có nghĩa là không phát sinh, nhưng cũng có thể là ETL chưa tải xong. Chỉ coi là 0 khi nguồn hoặc quy trình kiểm soát xác nhận kỳ đã hoàn tất và không có giao dịch. Có thể dùng bảng kiểm soát tải dữ liệu hoặc snapshot theo tháng để phân biệt kỳ không phát sinh với kỳ chưa hoàn tất.

## 9. Trình bày KPI và tổng kỳ

Tạo Matrix:

- Rows: DimDate[YearMonth].
- Values: [Sales Amount], [Sales Previous Year], [Sales Change], [Sales Growth %], [Sales Growth Status].
- Page filter hoặc slicer Year = 2026.

Kết quả kỳ vọng:

| YearMonth | Sales Amount | Sales Previous Year | Sales Change | Sales Growth % | Status |
|---|---:|---:|---:|---:|---|
| 2026-01 | 150.000.000 | 100.000.000 | 50.000.000 | 50% | Có thể tính tỷ lệ |
| 2026-02 | 40.000.000 | 0 | 40.000.000 | (blank) | Phát sinh mới |
| 2026-03 | 60.000.000 | 80.000.000 | -20.000.000 | -25% | Có thể tính tỷ lệ |
| 2026-04 | 0 | 0 | 0 | (blank) | Cả hai kỳ bằng 0 |
| **Total** | **250.000.000** | **180.000.000** | **70.000.000** | **38,89%** | **Có thể tính tỷ lệ** |

Grand total của Sales Growth % được tính lại bằng 70.000.000 / 180.000.000 = 38,89%. Nó không lấy trung bình 50%, BLANK, -25%, BLANK. Tỷ lệ tổng phải được tính từ tổng tử số và tổng mẫu số theo định nghĩa KPI.

### 9.1. Không dùng nhãn văn bản thay cho measure số

Giữ Sales Growth % là measure số để có thể dùng trong biểu đồ, conditional formatting và phép tính tiếp theo. Sales Growth Status là measure văn bản riêng để giải thích BLANK. Không tạo một measure trả chuỗi “50%” hoặc “Phát sinh mới” rồi dùng nó làm trục số; định dạng số và nhãn trạng thái cần được tách biệt.

## 10. Biến thể hiển thị thay cho BLANK

Một số dashboard muốn hiện dấu gạch ngang khi tỷ lệ không xác định. Có thể tạo measure văn bản chỉ dùng để hiển thị:

~~~dax
Sales Growth Display =
VAR GrowthRate =
    [Sales Growth %]
VAR Status =
    [Sales Growth Status]
RETURN
    IF (
        ISBLANK ( GrowthRate ),
        "— (" & Status & ")",
        FORMAT ( GrowthRate, "0.0%" )
    )
~~~

Measure này thuận tiện cho tooltip hoặc bảng chú giải, nhưng trả về Text nên không phù hợp làm measure trục số hoặc dùng trong tính toán. Giữ measure số Sales Growth % làm nguồn cho phân tích.

## 11. Chỉ tiêu có thể mang giá trị âm

Với doanh thu, kỳ gốc thường không âm. Với lợi nhuận, EBITDA, dòng tiền ròng hoặc số dư, kỳ gốc có thể âm. Công thức chuẩn (Current - Prior) / Prior có thể tạo cách diễn giải ngược trực giác khi mẫu số âm.

Ví dụ:

| Kỳ gốc | Kỳ hiện tại | Chênh lệch | Chia cho kỳ gốc | Diễn giải |
|---:|---:|---:|---:|---|
| -100 | -50 | +50 | -50% | Lỗ giảm, tình hình cải thiện nhưng tỷ lệ chuẩn mang dấu âm |
| -100 | +50 | +150 | -150% | Chuyển từ lỗ sang lãi nhưng tỷ lệ chuẩn vẫn âm |
| +100 | -50 | -150 | -150% | Chuyển từ lãi sang lỗ |

Một số tổ chức dùng chênh lệch chia cho trị tuyệt đối kỳ gốc để biểu diễn mức thay đổi tương đối:

~~~dax
Change % of Absolute Base =
VAR PriorValue =
    [Profit Previous Year]
VAR ChangeAmount =
    [Profit Change]
RETURN
    IF (
        ISBLANK ( PriorValue ),
        BLANK (),
        DIVIDE (
            ChangeAmount,
            ABS ( PriorValue )
        )
    )
~~~

Với -100 chuyển thành -50, công thức này cho +50%; với -100 chuyển thành +50, cho +150%. Đây là một quy ước riêng, không phải cách thay thế mặc định cho mọi chỉ tiêu. Chủ sở hữu KPI phải phê duyệt cách diễn giải và đặt tên rõ, ví dụ “Mức thay đổi so với trị tuyệt đối kỳ gốc”. Khi kỳ gốc bằng 0, tỷ lệ này vẫn không xác định.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng phép chia trực tiếp Change / Prior | Có thể lỗi hoặc trả kết quả không kiểm soát khi Prior = 0 | Dùng DIVIDE và xác định trạng thái. |
| Ép Prior = 0 thành 1 | Tạo tỷ lệ giả, phụ thuộc đơn vị đo | Không thay mẫu số bằng số tùy ý. |
| Gán 100% khi kỳ gốc bằng 0 | Làm sai ý nghĩa thống kê và KPI | Hiển thị BLANK/N/A cùng nhãn “Phát sinh mới”. |
| Coi BLANK là 0 | Che giấu kỳ chưa tải hoặc thiếu dữ liệu | Kiểm tra tính đầy đủ trước khi kết luận không phát sinh. |
| Tính trung bình các tỷ lệ theo tháng ở grand total | Tổng không còn là tỷ lệ trên tổng giá trị | Tính lại từ tổng hiện tại và tổng kỳ gốc. |
| Dùng ngày fact thay cho Date table không liên tục | Time intelligence có thể trả sai hoặc thiếu kỳ | Dùng bảng ngày liên tục, đánh dấu Date table và tạo quan hệ đúng. |
| Dùng công thức tăng trưởng chuẩn cho lợi nhuận âm | Dấu phần trăm có thể khó hiểu hoặc gây hiểu nhầm | Thống nhất quy ước với chủ sở hữu KPI. |

## 13. Ma trận kiểm thử

Chạy các ca dưới đây với fixture ở mục 3. Đặt bộ lọc Year = 2026 khi kiểm tra từng tháng.

| Test | Ngữ cảnh | Kết quả mong đợi |
|---|---|---|
| T01 — January | 2026-01 | Prior 100 triệu; Current 150 triệu; Change +50 triệu; Growth +50%. |
| T02 — February zero base | 2026-02 | Prior 0; Current 40 triệu; Change +40 triệu; Growth BLANK; Status Phát sinh mới. |
| T03 — March decline | 2026-03 | Prior 80 triệu; Current 60 triệu; Change -20 triệu; Growth -25%. |
| T04 — Both zero | 2026-04 | Prior 0; Current 0; Change 0; Growth BLANK; Status Cả hai kỳ bằng 0. |
| T05 — Grand total | Jan–Apr 2026 | Prior 180 triệu; Current 250 triệu; Change +70 triệu; Growth 38,89%. |
| T06 — Missing baseline | Trong bản sao test, bỏ dòng 2025-01-01; chọn 2026-01 | Current 150 triệu; Prior BLANK; Change/Growth BLANK; Status Chưa có dữ liệu kỳ gốc. |
| T07 — Missing current | Trong bản sao test, bỏ dòng 2026-01-01; chọn 2026-01 | Current BLANK; Prior 100 triệu; Change/Growth BLANK; Status Chưa có dữ liệu kỳ hiện tại. |
| T08 — Date table | Kiểm tra DimDate | Mỗi ngày duy nhất, liên tục; Date table được đánh dấu đúng cột. |
| T09 — Relationship | Kiểm tra MonthStart | Mỗi dòng fact nối được tới ngày đầu tháng trong DimDate. |
| T10 — Total logic | Xem grand total Growth % | 70 / 180 = 38,89%, không phải trung bình các tỷ lệ tháng. |
| T11 — Negative base | Profit từ -100 lên -50 | Chênh lệch +50; tỷ lệ chuẩn -50%; tỷ lệ theo trị tuyệt đối kỳ gốc +50% nếu quy ước này được phê duyệt. |

## 14. Bài tập thực hành

Dùng dữ liệu FactMonthlySales ở mục 3. Mỗi tháng có một bản ghi; giá trị 0 là số liệu đã xác nhận. Đơn vị là VND. Kỳ so sánh là cùng tháng năm trước.

**Yêu cầu:**

1. Viết measure Sales Amount và Sales Previous Year.
2. Viết measure Sales Change sao cho kỳ gốc bằng 0 vẫn tính được mức tăng tuyệt đối.
3. Viết measure Sales Growth % dùng DIVIDE.
4. Giải thích vì sao tháng 02/2026 có mức tăng 40.000.000 VND nhưng không có tỷ lệ tăng phần trăm.
5. Giải thích vì sao tháng 04/2026 có chênh lệch bằng 0 nhưng tỷ lệ vẫn không xác định.
6. Tính tỷ lệ tăng ở grand total từ tháng 01 đến tháng 04/2026.
7. Phân biệt kỳ gốc bằng 0 với kỳ gốc BLANK.
8. Nêu cách trình bày trường hợp “Phát sinh mới” trên Matrix.
9. Giải thích vì sao không nên tự gán 100% khi kỳ gốc bằng 0.
10. Nếu chỉ tiêu là lợi nhuận và kỳ gốc âm, cần thống nhất thêm điều gì trước khi trình bày tỷ lệ?

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | Sales Amount = SUM(FactMonthlySales[SalesAmount]); Sales Previous Year = CALCULATE([Sales Amount], SAMEPERIODLASTYEAR(DimDate[Date])). |
| 2 | Sales Change = CurrentSales - PriorSales; chỉ trả BLANK khi một kỳ thiếu dữ liệu, không phải khi PriorSales = 0. |
| 3 | Dùng DIVIDE(CurrentSales - PriorSales, PriorSales); mẫu số 0 trả BLANK. |
| 4 | 40.000.000 - 0 = +40.000.000 VND; phép chia cho kỳ gốc 0 không xác định. Gắn nhãn Phát sinh mới. |
| 5 | 0 - 0 = 0 VND; 0/0 vẫn không xác định, không được gán 0% nếu định nghĩa dùng tỷ lệ chuẩn. |
| 6 | (250.000.000 - 180.000.000) / 180.000.000 = **38,89%**. |
| 7 | Zero là số liệu đã xác nhận không phát sinh; BLANK có thể là chưa có dữ liệu, chưa tải xong hoặc không có bản ghi kỳ gốc. |
| 8 | Giữ measure Sales Growth % dạng số trả BLANK, thêm Sales Growth Status = Phát sinh mới và có thể hiển thị measure văn bản riêng trong tooltip. |
| 9 | 100% không suy ra từ công thức; đó là tỷ lệ giả và làm sai so sánh. |
| 10 | Thống nhất dùng mẫu số có dấu hay trị tuyệt đối, ý nghĩa dấu dương/âm và tên chỉ tiêu với chủ sở hữu KPI. |

## 15. Checklist và ghi nhớ

- [ ] Đã định nghĩa rõ kỳ hiện tại và kỳ gốc.
- [ ] Đã dùng Date table liên tục, đánh dấu đúng và nối với cột ngày của fact.
- [ ] Đã kiểm tra dữ liệu kỳ gốc và kỳ hiện tại trước khi tính tỷ lệ.
- [ ] Mức tăng tuyệt đối vẫn được tính khi kỳ gốc bằng 0.
- [ ] Tỷ lệ phần trăm dùng DIVIDE; mẫu số 0 trả BLANK hoặc trạng thái theo chính sách KPI.
- [ ] Đã phân biệt số 0 được xác nhận với BLANK/thiếu dữ liệu.
- [ ] Đã hiển thị nhãn giải thích “Phát sinh mới” và “Cả hai kỳ bằng 0”.
- [ ] Grand total được tính từ tổng hiện tại và tổng kỳ gốc, không lấy trung bình tỷ lệ tháng.
- [ ] Nếu chỉ tiêu có thể âm, quy ước tỷ lệ đã được chủ sở hữu KPI phê duyệt.
- [ ] Measure số và measure trạng thái văn bản được tách riêng.

Khi kỳ gốc bằng 0, mức tăng tuyệt đối vẫn xác định được bằng Current trừ Prior, nhưng tỷ lệ tăng phần trăm thông thường không xác định. Dùng DIVIDE để trả BLANK cho mẫu số 0, đồng thời cung cấp nhãn giải thích như “Phát sinh mới” hoặc “Cả hai kỳ bằng 0”. Không đồng nhất BLANK với zero, vì kỳ chưa có dữ liệu không giống kỳ đã xác nhận không phát sinh. Với tổng nhiều tháng, tính tỷ lệ từ tổng mức tăng chia cho tổng kỳ gốc; không lấy trung bình các tỷ lệ tháng. Nếu chỉ tiêu có thể âm, phải thống nhất quy ước diễn giải riêng trước khi công bố KPI.
