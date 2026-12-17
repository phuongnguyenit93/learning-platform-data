# Chuyển bảng ngân sách nhiều cột tháng về dạng dài bằng Unpivot

Trong **Business Intelligence (BI)**, bảng ngân sách thường được trình bày theo dạng rộng: mỗi trung tâm chi phí là một dòng, còn từng tháng là một cột riêng như `2026-01`, `2026-02`, `2026-03`. Cách trình bày này dễ đọc khi in hoặc nhập thủ công, nhưng gây khó khăn khi phân tích theo tháng, nối với bảng lịch, so sánh ngân sách với thực tế và mở rộng báo cáo khi có tháng mới.

**Unpivot** trong Power Query chuyển các cột tháng thành hai cột: một cột mô tả tháng (Attribute) và một cột chứa giá trị ngân sách (Value). Sau chuyển đổi, mỗi dòng biểu diễn một trung tâm chi phí trong một tháng. Đây là dạng dữ liệu dài, phù hợp để lọc, nhóm, tổng hợp, tạo PivotTable và mô hình BI.

Bài học thuộc chương **Nhập và biến đổi với Power Query** của module `BUSINESS_INTELLIGENCE`. Mục tiêu là thực hiện trọn quy trình từ bảng ngân sách nhiều cột tháng đến bảng dài có kiểu dữ liệu rõ ràng, kiểm tra số liệu sau chuyển đổi và thiết kế truy vấn có thể cập nhật khi thêm tháng.

Sau bài học, bạn có thể:

- Nhận diện bảng rộng và giải thích vì sao nên chuyển thành dạng dài trước khi phân tích.
- Phân biệt **Unpivot Columns** và **Unpivot Other Columns**.
- Chuyển bảng ngân sách có nhiều cột tháng thành các dòng trung tâm chi phí–tháng.
- Đổi tên, chuẩn hóa kiểu dữ liệu và chuyển nhãn tháng thành giá trị ngày.
- Viết và đọc mã Power Query M tương ứng.
- Làm mới dữ liệu khi thêm tháng mới, đồng thời kiểm soát thay đổi cấu trúc nguồn.
- Đối soát số dòng, tổng theo tháng và tổng toàn bộ trước khi dùng trong báo cáo BI.

## 1. Bảng rộng và bảng dài

### 1.1. Bảng rộng (wide format)

Một bảng ngân sách có thể trông như sau:

| Mã trung tâm chi phí | Bộ phận | Khu vực | 2026-01 | 2026-02 | 2026-03 |
|---|---|---|---:|---:|---:|
| CC-001 | Kinh doanh | North | 120 | 130 | 125 |
| CC-002 | Kinh doanh | South | 100 | 105 | 110 |
| CC-003 | Marketing | HQ | 80 | 90 | 95 |
| CC-004 | Vận hành | HQ | 150 | 145 | 155 |
| CC-005 | Nghiên cứu | HQ | 60 | 65 | 70 |
| **Tổng** |  |  | **510** | **535** | **555** |

Đơn vị của các giá trị ngân sách là **triệu VND**. Dòng Tổng chỉ để người đọc đối chiếu; trong bảng dữ liệu đầu vào dùng cho Power Query, hãy bỏ dòng tổng này. Nếu giữ lại, Unpivot sẽ biến dòng tổng thành các bản ghi giống dữ liệu trung tâm chi phí và làm số liệu bị cộng trùng.

Ở dạng rộng, ba tháng được lưu trong ba cột riêng. Nếu muốn tính ngân sách theo tháng, bạn phải tham chiếu hoặc chọn nhiều cột tháng. Khi có tháng thứ tư, truy vấn và biểu đồ có thể phải chỉnh sửa nếu cấu trúc được thiết kế cứng.

### 1.2. Bảng dài (long format)

Sau Unpivot, dữ liệu trở thành:

| Mã trung tâm chi phí | Bộ phận | Khu vực | Tháng | Ngân sách |
|---|---|---|---|---:|
| CC-001 | Kinh doanh | North | 2026-01 | 120 |
| CC-001 | Kinh doanh | North | 2026-02 | 130 |
| CC-001 | Kinh doanh | North | 2026-03 | 125 |
| CC-002 | Kinh doanh | South | 2026-01 | 100 |
| CC-002 | Kinh doanh | South | 2026-02 | 105 |
| CC-002 | Kinh doanh | South | 2026-03 | 110 |
| CC-003 | Marketing | HQ | 2026-01 | 80 |
| CC-003 | Marketing | HQ | 2026-02 | 90 |
| CC-003 | Marketing | HQ | 2026-03 | 95 |
| CC-004 | Vận hành | HQ | 2026-01 | 150 |
| CC-004 | Vận hành | HQ | 2026-02 | 145 |
| CC-004 | Vận hành | HQ | 2026-03 | 155 |
| CC-005 | Nghiên cứu | HQ | 2026-01 | 60 |
| CC-005 | Nghiên cứu | HQ | 2026-02 | 65 |
| CC-005 | Nghiên cứu | HQ | 2026-03 | 70 |

Mỗi dòng giờ có một giá trị tháng duy nhất. Có **5 trung tâm chi phí × 3 tháng = 15 dòng**. Cột Tháng mô tả kỳ ngân sách, cột Ngân sách chứa số tiền. Các cột mã trung tâm chi phí, bộ phận và khu vực được lặp lại theo từng tháng để mỗi bản ghi vẫn có đủ ngữ cảnh.

### 1.3. Vì sao bảng dài thuận tiện hơn cho BI?

- Có thể dùng một bộ lọc Tháng cho mọi kỳ thay vì chọn nhiều cột riêng.
- Có thể nối Tháng với bảng lịch (Date/Calendar dimension) bằng ngày chuẩn.
- Có thể so sánh ngân sách, thực tế và dự báo trong cùng cấu trúc: mỗi dòng có loại số liệu và kỳ tương ứng.
- Khi thêm tháng, một truy vấn được thiết kế động có thể đưa tháng mới vào mà không cần tạo cột KPI mới.
- Có thể nhóm theo tháng, bộ phận, khu vực hoặc trung tâm chi phí bằng cùng một trường giá trị.

Unpivot không tự làm dữ liệu đúng hơn. Nó chỉ thay đổi hình dạng. Bạn vẫn phải xác nhận đơn vị, khóa, kỳ, kiểu dữ liệu và cách hiểu ô trống.

## 2. Chuẩn bị bảng nguồn trong Excel

Tạo một worksheet có tên `Budget_Input` và nhập năm dòng dữ liệu ở mục 1.1, **không có dòng Tổng**. Chọn vùng dữ liệu rồi nhấn **Ctrl+T** để chuyển thành Excel Table. Đánh dấu bảng có tiêu đề và đặt tên bảng là `BudgetWide` trong thẻ **Table Design → Table Name**.

Một số quy tắc cần làm trước khi mở Power Query:

1. Mỗi dòng là một trung tâm chi phí; không gộp nhiều trung tâm vào cùng một dòng.
2. `Mã trung tâm chi phí` là khóa dạng văn bản; không để Excel bỏ ký tự hoặc số 0 đầu nếu mã có định dạng cố định.
3. Các cột tháng phải có tên nhất quán, ví dụ `2026-01`, `2026-02`, `2026-03`.
4. Giá trị ngân sách phải là số; không nhập chữ `triệu`, dấu tiền tệ hoặc ghi chú vào ô số.
5. Không chèn dòng tiêu đề phụ, ô gộp, subtotal hoặc grand total vào bên trong vùng dữ liệu.
6. Không để hai cột có cùng tên.

**Định nghĩa hạt dữ liệu (grain):** một bản ghi nguồn là ngân sách của **một trung tâm chi phí**; sau Unpivot, hạt dữ liệu trở thành ngân sách của **một trung tâm chi phí trong một tháng**. Xác định hạt dữ liệu trước giúp phát hiện dòng trùng hoặc tổng bị nhân đôi.

## 3. Thực hiện Unpivot bằng giao diện Power Query

### 3.1. Nạp bảng vào Power Query

1. Đặt con trỏ trong Excel Table `BudgetWide`.
2. Chọn **Data → From Table/Range**.
3. Power Query Editor mở ra với năm dòng và các cột định danh, tháng.
4. Kiểm tra hàng tiêu đề đã được nhận đúng; nếu chưa, dùng **Home → Use First Row as Headers**.
5. Kiểm tra dữ liệu không có dòng Tổng, dòng trống giả hoặc tiêu đề lặp lại.

### 3.2. Chọn các cột định danh

Trong ví dụ, ba cột phải giữ nguyên là:

- `Mã trung tâm chi phí`
- `Bộ phận`
- `Khu vực`

Giữ Ctrl và chọn cả ba cột này trong Power Query Editor.

### 3.3. Chọn Unpivot Other Columns

Khi ba cột định danh đang được chọn:

1. Mở thẻ **Transform**.
2. Chọn **Unpivot Columns ▼**.
3. Chọn **Unpivot Other Columns**.

Power Query giữ nguyên ba cột định danh và biến tất cả cột còn lại thành hai cột:

- `Attribute`: tên cột tháng trước khi chuyển.
- `Value`: giá trị ngân sách tương ứng.

Đổi tên:

- `Attribute` → `Tháng`
- `Value` → `Ngân sách`

Kết quả cần có 15 dòng và năm cột: ba cột định danh, Tháng, Ngân sách.

### 3.4. Unpivot Columns khác Unpivot Other Columns thế nào?

| Lệnh | Bạn chọn gì trước khi bấm | Kết quả |
|---|---|---|
| **Unpivot Columns** | Chọn các cột tháng muốn chuyển. | Chỉ các cột đã chọn trở thành Attribute/Value; các cột còn lại được giữ. |
| **Unpivot Other Columns** | Chọn các cột định danh cần giữ. | Các cột không được chọn sẽ trở thành Attribute/Value. |

Với bảng ngân sách có số tháng tăng dần theo thời gian, **Unpivot Other Columns** thường thuận tiện hơn: giữ cố định các cột định danh, còn mọi cột tháng mới được thêm vào bảng Excel sẽ tự tham gia Unpivot khi Refresh.

Tuy nhiên, đây chỉ là cách thiết kế động khi schema có quy ước rõ. Nếu ai đó thêm cột `Người phụ trách` hoặc `Ghi chú` vào bảng nguồn mà không cập nhật danh sách cột định danh, Unpivot Other Columns cũng sẽ chuyển cột mới đó thành một giá trị tháng. Vì vậy, cần quản lý danh sách cột định danh và hợp đồng cấu trúc nguồn.

## 4. Chuẩn hóa cột Tháng và Ngân sách

Sau Unpivot, Tháng đang là văn bản lấy từ tên cột, ví dụ `2026-01`. Đây chưa phải giá trị Date. Để nối với bảng lịch và phân tích theo thời gian, hãy tạo một cột ngày đại diện cho **ngày đầu tháng**.

### 4.1. Chuyển nhãn tháng thành ngày

Trong Power Query:

1. Chọn cột Tháng.
2. Chọn **Add Column → Custom Column**.
3. Đặt tên cột mới là `Tháng bắt đầu`.
4. Nhập công thức M:

```powerquery
Date.FromText(
    [Tháng] & "-01",
    [Format = "yyyy-MM-dd", Culture = "en-US"]
)
```

Với `2026-01`, kết quả là ngày **01/01/2026**; `2026-02` thành **01/02/2026**. Định dạng cột mới là **Date**. Chuỗi ISO `yyyy-MM-dd` giúp việc phân tích ngày rõ ràng, không phụ thuộc cách người dùng hiển thị ngày theo locale.

Có thể giữ cột Tháng làm nhãn hiển thị và dùng Tháng bắt đầu làm khóa nối với bảng lịch. Không cần thay nhãn gốc nếu nó hữu ích khi truy vết tiêu đề cột nguồn.

### 4.2. Đặt kiểu dữ liệu đúng

| Cột | Kiểu dữ liệu nên dùng | Lý do |
|---|---|---|
| Mã trung tâm chi phí | Text | Đây là khóa, không phải đại lượng để tính toán. |
| Bộ phận | Text | Nhãn phân loại. |
| Khu vực | Text | Nhãn phân loại. |
| Tháng | Text | Giữ nguyên tên cột tháng gốc. |
| Tháng bắt đầu | Date | Dùng lọc thời gian và nối Calendar. |
| Ngân sách | Decimal Number hoặc Fixed Decimal Number | Dùng tổng hợp tiền; chọn kiểu phù hợp độ chính xác nghiệp vụ. |

Không chuyển mã trung tâm chi phí sang Number. Nếu mã là `0012`, chuyển thành số có thể làm mất số 0 đầu và khiến quan hệ với bảng danh mục không khớp.

## 5. Mã Power Query M hoàn chỉnh

Khi dùng Excel Table tên `BudgetWide`, có thể mở **Home → Advanced Editor** và tham khảo truy vấn sau:

```powerquery
let
    Source =
        Excel.CurrentWorkbook(){[Name = "BudgetWide"]}[Content],

    #"Changed Identifier Types" =
        Table.TransformColumnTypes(
            Source,
            {
                {"Mã trung tâm chi phí", type text},
                {"Bộ phận", type text},
                {"Khu vực", type text}
            },
            "vi-VN"
        ),

    #"Unpivoted Month Columns" =
        Table.UnpivotOtherColumns(
            #"Changed Identifier Types",
            {"Mã trung tâm chi phí", "Bộ phận", "Khu vực"},
            "Tháng",
            "Ngân sách"
        ),

    #"Changed Budget Type" =
        Table.TransformColumnTypes(
            #"Unpivoted Month Columns",
            {{"Ngân sách", type number}},
            "vi-VN"
        ),

    #"Added Month Start" =
        Table.AddColumn(
            #"Changed Budget Type",
            "Tháng bắt đầu",
            each Date.FromText(
                [Tháng] & "-01",
                [Format = "yyyy-MM-dd", Culture = "en-US"]
            ),
            type date
        ),

    #"Reordered Columns" =
        Table.ReorderColumns(
            #"Added Month Start",
            {
                "Mã trung tâm chi phí",
                "Bộ phận",
                "Khu vực",
                "Tháng",
                "Tháng bắt đầu",
                "Ngân sách"
            }
        )
in
    #"Reordered Columns"
```

Các bước chính:

- `Excel.CurrentWorkbook()` đọc Excel Table trong workbook hiện tại.
- `Table.TransformColumnTypes()` đặt các cột định danh thành Text.
- `Table.UnpivotOtherColumns()` giữ ba cột định danh và chuyển tất cả cột còn lại thành cặp tháng–ngân sách.
- `Table.TransformColumnTypes()` chuyển giá trị ngân sách thành số.
- `Table.AddColumn()` tạo ngày đầu tháng từ tên cột.
- `Table.ReorderColumns()` sắp xếp lại cột để dễ đọc.

Điểm đáng chú ý: truy vấn không liệt kê cứng các cột `2026-01`, `2026-02`, `2026-03` trong bước chuyển kiểu. Vì vậy, khi thêm cột tháng mới có định dạng đúng vào Excel Table, bước Unpivot Other Columns có thể nhận cột đó sau khi Refresh. Giá trị mới vẫn phải chuyển được sang kiểu số và tên cột phải theo mẫu `yyyy-MM`.

## 6. Đối soát kết quả sau Unpivot

Không chỉ nhìn thấy 15 dòng là đủ. Hãy kiểm tra số dòng, khóa, tháng và tổng giá trị.

### 6.1. Kiểm tra số dòng

Nguồn có 5 trung tâm chi phí và 3 tháng, do đó:

`5 × 3 = 15` bản ghi sau Unpivot.

Nếu kết quả có 14 hoặc 16 dòng, hãy kiểm tra ô trống, cột tháng bị bỏ sót, dòng trùng hoặc cột mô tả bị đưa nhầm vào vùng Unpivot.

### 6.2. Kiểm tra tổng theo tháng

| Tháng | Tổng ngân sách (triệu VND) |
|---|---:|
| 2026-01 | **510** |
| 2026-02 | **535** |
| 2026-03 | **555** |
| **Tổng 3 tháng** | **1.600** |

Tổng theo từng tháng phải khớp tổng cột tương ứng ở bảng nguồn. Tổng toàn bộ sau Unpivot phải bằng **1.600 triệu VND**.

### 6.3. Kiểm tra khóa và hạt dữ liệu

Khóa nghiệp vụ của bảng dài là tổ hợp:

`Mã trung tâm chi phí + Tháng bắt đầu`

Mỗi cặp khóa chỉ được xuất hiện một lần trong ví dụ. Có thể dùng Power Query **Group By** theo hai cột này, đếm số dòng và kiểm tra mọi nhóm có Count = 1. Nếu có hai dòng cùng trung tâm chi phí trong một tháng, phải tìm nguyên nhân trước khi cộng ngân sách.

Các kiểm tra khác:

- Có đủ 5 mã trung tâm chi phí.
- Có đủ 3 tháng.
- Không có giá trị Ngân sách là text hoặc Error.
- Không có dòng Tổng nguồn bị nhập vào dữ liệu.
- Tổng theo tháng và tổng toàn bộ khớp bảng kiểm soát.

## 7. Thêm tháng mới và làm mới truy vấn

Giả sử nhóm ngân sách thêm cột `2026-04` vào Excel Table `BudgetWide`:

| Mã trung tâm chi phí | Bộ phận | Khu vực | 2026-01 | 2026-02 | 2026-03 | 2026-04 |
|---|---|---|---:|---:|---:|---:|
| CC-001 | Kinh doanh | North | 120 | 130 | 125 | 140 |
| CC-002 | Kinh doanh | South | 100 | 105 | 110 | 115 |
| CC-003 | Marketing | HQ | 80 | 90 | 95 | 100 |
| CC-004 | Vận hành | HQ | 150 | 145 | 155 | 160 |
| CC-005 | Nghiên cứu | HQ | 60 | 65 | 70 | 75 |

Sau **Data → Refresh All**, truy vấn dùng `Table.UnpivotOtherColumns()` sẽ nhận `2026-04` là cột tháng mới vì nó không nằm trong danh sách cột định danh.

Tháng mới có:

- CC-001: 140
- CC-002: 115
- CC-003: 100
- CC-004: 160
- CC-005: 75
- Tổng tháng 04: **590 triệu VND**

Kết quả dài lúc này có **5 × 4 = 20 dòng** và tổng bốn tháng **2.190 triệu VND**. Đây là kiểm tra sau Refresh: tháng 04 phải xuất hiện đủ 5 trung tâm, tổng 590; tổng bốn tháng phải bằng 1.600 + 590 = 2.190.

### 7.1. Quy tắc đặt tên cột tháng

Nên thống nhất tên tháng theo một định dạng duy nhất, ví dụ:

- `2026-01`
- `2026-02`
- `2026-03`

Tránh trộn `Jan`, `Tháng 1`, `01/2026`, `2026_01` và `2026-01` trong cùng một bảng. Nếu tên cột không theo một mẫu, bước chuyển thành ngày cần quy tắc riêng và có thể phân tích sai.

### 7.2. Quản lý thay đổi schema

`Unpivot Other Columns` tự nhận cột mới, nhưng điều đó không có nghĩa mọi cột mới đều là tháng. Hãy có hợp đồng cấu trúc nguồn:

- Danh sách cột định danh được thống nhất.
- Cột tháng tuân theo mẫu `yyyy-MM`.
- Không thêm cột ghi chú hoặc người phụ trách vào giữa các cột tháng mà không cập nhật truy vấn.
- Khi thay đổi tên cột định danh, sửa danh sách giữ lại trong `Table.UnpivotOtherColumns`.
- Khi thêm cột tháng, kiểm tra tên cột, kiểu số và tổng trước khi công bố.

## 8. Xử lý ô trống, số 0 và dữ liệu không hợp lệ

Trong dữ liệu ngân sách, ba trường hợp sau có ý nghĩa khác nhau:

| Giá trị nguồn | Cách hiểu có thể có | Xử lý |
|---|---|---|
| `0` | Đã xác nhận ngân sách tháng bằng 0. | Giữ lại như số 0; đây là dữ liệu hợp lệ. |
| `null` / ô trống | Chưa nhập, chưa duyệt hoặc không áp dụng. | Giữ lại để điều tra hoặc loại khỏi phép tính theo quy tắc đã thống nhất; không tự đổi thành 0. |
| Text như `N/A`, `Chờ duyệt` | Giá trị không phải số hoặc trạng thái nghiệp vụ. | Làm rõ quy tắc; tách trạng thái sang cột riêng hoặc đưa vào danh sách lỗi. |

Nếu ô trống có nghĩa là **chưa có ngân sách**, việc đổi thành 0 sẽ làm báo cáo hiểu nhầm rằng ngân sách đã được xác nhận bằng 0. Nếu ô trống có nghĩa là **không áp dụng**, cần có cờ hoặc metadata để phân biệt.

Sau Unpivot, có thể lọc Ngân sách khác null khi KPI chỉ tính các giá trị đã được duyệt. Nhưng hãy lưu hoặc báo cáo riêng số dòng bị loại để người dùng biết dữ liệu thiếu. Không lọc bỏ null âm thầm.

### 8.1. Ví dụ bước lọc null có kiểm soát

Nếu chính sách nghiệp vụ xác nhận các ô trống không được tính vào ngân sách đã duyệt, có thể thêm bước:

```powerquery
Table.SelectRows(
    #"Added Month Start",
    each [Ngân sách] <> null
)
```

Đặt tên bước rõ ràng, ví dụ `Filtered Approved Amounts`, và ghi nhận số dòng bị loại. Nếu cần theo dõi thiếu dữ liệu, nên tạo một truy vấn kiểm tra riêng thay vì xóa dấu vết.

## 9. Tạo báo cáo từ bảng dài

Sau khi Close & Load bảng dài, bạn có thể tạo PivotTable hoặc dùng Power BI để tổng hợp.

Một PivotTable cơ bản:

- **Rows:** Bộ phận hoặc Mã trung tâm chi phí.
- **Columns:** Tháng bắt đầu.
- **Values:** Sum of Ngân sách.
- **Filters/Slicers:** Khu vực, Bộ phận.

Dù PivotTable có thể hiển thị lại các tháng thành cột, nguồn vẫn giữ ở dạng dài. Điều này giúp mô hình dữ liệu có một trường tháng thống nhất và dễ ghép với bảng lịch.

### 9.1. Mô hình dữ liệu đề xuất

Có thể xem bảng sau Unpivot là một bảng fact ngân sách:

| Bảng | Hạt dữ liệu | Khóa/quan hệ |
|---|---|---|
| `FactBudget` | Một trung tâm chi phí trong một tháng | `CostCenterKey` + `MonthKey` |
| `DimCostCenter` | Một trung tâm chi phí | `CostCenterKey` |
| `DimDate` | Một ngày hoặc một tháng tùy thiết kế lịch | `DateKey` / `MonthStart` |

Nếu fact ngân sách có hạt theo tháng, quan hệ thời gian thường dùng ngày đầu tháng hoặc khóa tháng. Không nối một bảng fact tháng với bảng lịch ngày theo cách khiến mỗi ngân sách bị nhân lên cho mọi ngày trong tháng. Có thể dùng một dimension tháng riêng hoặc quy ước khóa ngày đầu tháng.

Nếu so sánh với dữ liệu thực tế, hãy đưa actual về cùng hạt dữ liệu **trung tâm chi phí–tháng** trước khi ghép hoặc tạo measure. Nếu một bên ở cấp giao dịch, phải tổng hợp actual lên cấp tháng và trung tâm chi phí trước khi so sánh.

## 10. Các lỗi thường gặp khi Unpivot

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| Kết quả có quá nhiều dòng | Dòng Tổng, subtotal hoặc dòng trống đã nằm trong nguồn. | Xóa dòng tổng khỏi bảng nguồn; lọc dòng dữ liệu hợp lệ. |
| Một cột Bộ phận xuất hiện trong Tháng | Chọn sai cột định danh hoặc dùng Unpivot Other Columns khi quên giữ cột mô tả. | Bổ sung cột đó vào danh sách cột cần giữ. |
| Tháng mới không xuất hiện | Dùng Unpivot Columns với danh sách tháng cố định hoặc cột mới nằm ngoài Excel Table. | Mở rộng Table và cân nhắc Unpivot Other Columns. |
| Cột mới Ghi chú bị đưa vào Tháng | Unpivot Other Columns nhận tất cả cột ngoài danh sách giữ. | Cập nhật hợp đồng schema, giữ cột mô tả hoặc kiểm tra tên tháng hợp lệ. |
| Ngân sách thành Error | Có text, dấu phân cách hoặc kiểu số không đồng nhất. | Kiểm tra giá trị nguồn, locale và bước Changed Type. |
| `2026-01` không thành Date | Nhãn tháng không theo mẫu hoặc công thức ngày chưa thêm `-01`. | Chuẩn hóa tên tháng và dùng `Date.FromText` với format rõ. |
| Tổng sau Unpivot cao hơn nguồn | Dòng tổng bị giữ lại, trung tâm bị trùng hoặc nguồn có nhiều bản ghi. | Kiểm tra grain, khóa và tổng theo tháng. |
| Tổng thấp hơn nguồn | Cột tháng bị bỏ sót, null bị lọc, lỗi chuyển kiểu hoặc dòng nguồn bị loại. | So sánh từng cột tháng, trạng thái null và số dòng bị lọc. |
| Refresh báo không tìm thấy cột | Tên cột định danh bị đổi hoặc xóa. | Khôi phục schema hoặc cập nhật truy vấn và kiểm thử lại. |
| Tháng sắp xếp theo chữ | Dùng Tháng dạng text làm trục thời gian. | Dùng Tháng bắt đầu kiểu Date để sắp xếp theo thời gian. |

## 11. Quy trình nghiệm thu trước khi dùng dữ liệu

1. Kiểm tra bảng nguồn là Excel Table, có tiêu đề duy nhất và không có dòng tổng.
2. Xác nhận hạt nguồn là một dòng cho một trung tâm chi phí.
3. Chọn đúng các cột định danh và thực hiện Unpivot.
4. Đổi tên Attribute/Value thành Tháng/Ngân sách.
5. Chuyển nhãn tháng thành Tháng bắt đầu kiểu Date.
6. Chuyển ngân sách thành Number; mã trung tâm chi phí vẫn là Text.
7. Kiểm tra 15 dòng, 5 mã, 3 tháng và khóa trung tâm–tháng duy nhất.
8. Đối soát tổng tháng 01 = 510, tháng 02 = 535, tháng 03 = 555 và tổng = 1.600 triệu VND.
9. Thử thêm tháng 04, Refresh và xác nhận 20 dòng, tổng tháng 04 = 590, tổng bốn tháng = 2.190 triệu VND.
10. Ghi nhận cách xử lý ô trống, cột mới, lỗi kiểu dữ liệu và người sở hữu nguồn.

## 12. Bài tập thực hành

Dùng bảng ngân sách năm dòng ở mục 1.1, không có dòng Tổng. Mọi số tiền dùng đơn vị triệu VND. Truy vấn giữ ba cột định danh Mã trung tâm chi phí, Bộ phận, Khu vực; ba cột tháng có tên `2026-01`, `2026-02`, `2026-03`.

Tự giải trước khi xem phần đối chiếu:

1. Sau Unpivot, có bao nhiêu dòng? Hạt dữ liệu của mỗi dòng là gì?
2. Nên chọn **Unpivot Columns** hay **Unpivot Other Columns** nếu muốn giữ ba cột định danh và tự nhận các tháng mới?
3. Sau chuyển đổi, Attribute và Value nên đổi tên thành gì?
4. Viết biểu thức M tạo Tháng bắt đầu từ nhãn `2026-02`.
5. Tổng ngân sách tháng 01, tháng 02, tháng 03 và tổng ba tháng là bao nhiêu?
6. Nếu thêm cột `2026-04` có các giá trị 140, 115, 100, 160, 75, kết quả sau Refresh có bao nhiêu dòng và tổng tháng 04 là bao nhiêu?
7. Vì sao không nên giữ dòng Tổng trong bảng nguồn trước Unpivot?
8. Một ô ngân sách để trống có luôn đồng nghĩa với ngân sách bằng 0 không? Nêu cách xử lý phù hợp.
9. Nếu thêm cột Người phụ trách sau này, truy vấn Unpivot Other Columns có thể làm gì với cột này? Cần thay đổi ra sao?
10. Vì sao nên dùng Tháng bắt đầu kiểu Date để nối với Calendar thay vì dùng nhãn tháng dạng Text?

### Đáp án tự đối chiếu

1. **15 dòng** (`5 trung tâm × 3 tháng`). Mỗi dòng là ngân sách của một trung tâm chi phí trong một tháng.
2. Chọn ba cột định danh rồi dùng **Unpivot Other Columns**. Các cột tháng hiện có và cột tháng mới sẽ được chuyển thành cặp Attribute/Value.
3. Attribute → Tháng; Value → Ngân sách.
4. `Date.FromText([Tháng] & "-01", [Format = "yyyy-MM-dd", Culture = "en-US"])`. Với `2026-02`, kết quả là ngày 01/02/2026.
5. Tháng 01 = **510**, tháng 02 = **535**, tháng 03 = **555**, tổng = **1.600 triệu VND**.
6. Có **20 dòng** (`5 × 4`); tổng tháng 04 = **590 triệu VND**; tổng bốn tháng = **2.190 triệu VND**.
7. Dòng Tổng cũng bị Unpivot thành các bản ghi và bị cộng thêm vào tổng chi tiết, gây double count.
8. **Không.** Ô trống có thể là chưa nhập/chưa duyệt/không áp dụng; số 0 là ngân sách đã xác nhận bằng 0. Giữ null hoặc phân loại theo quy tắc nghiệp vụ, không tự thay bằng 0.
9. Cột mới nằm ngoài danh sách cột định danh nên có thể bị Unpivot thành một giá trị Attribute. Bổ sung Người phụ trách vào danh sách cột giữ lại hoặc điều chỉnh schema/query.
10. Date hỗ trợ sắp xếp thời gian, lọc theo năm/quý/tháng và quan hệ với Calendar. Nhãn Text có thể sắp xếp theo chữ và không phải khóa ngày chuẩn.

## 13. Checklist trước khi đưa bảng dài vào mô hình BI

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Nguồn** | Excel Table có tiêu đề rõ, không chứa dòng tổng/subtotal. |
| **Grain** | Một dòng nguồn cho một trung tâm chi phí; một dòng đích cho một trung tâm–tháng. |
| **Cột định danh** | Đã giữ đủ mã trung tâm, bộ phận và khu vực; mã vẫn là Text. |
| **Unpivot** | Chọn đúng Unpivot Columns hoặc Unpivot Other Columns theo cấu trúc. |
| **Tháng** | Tên cột theo chuẩn `yyyy-MM`; có cột ngày đầu tháng kiểu Date. |
| **Ngân sách** | Kiểu số, đơn vị triệu VND rõ; không trộn text vào cột giá trị. |
| **Ô trống** | Null và số 0 được phân biệt; mọi dòng bị lọc có lý do. |
| **Schema** | Cột tháng mới được nhận; cột mô tả mới không bị Unpivot nhầm. |
| **Đối soát** | 15 dòng; tháng 01 = 510, tháng 02 = 535, tháng 03 = 555; tổng = 1.600. |
| **Refresh** | Thêm tháng 04 cho kết quả 20 dòng, tháng 04 = 590, tổng = 2.190. |
| **Mô hình** | Khóa trung tâm–tháng duy nhất; quan hệ với Calendar không nhân bản ngân sách. |
| **Bàn giao** | Có mô tả nguồn, đơn vị, quy tắc tháng, xử lý null và chủ sở hữu truy vấn. |

**Ghi nhớ:** Unpivot biến mỗi cột tháng thành một bản ghi **trung tâm chi phí–tháng**, giúp ngân sách có cấu trúc dài phù hợp để lọc, tổng hợp và nối với mô hình BI. Hãy giữ đúng cột định danh, chuẩn hóa nhãn tháng thành Date, đặt ngân sách thành kiểu số và đối soát tổng trước khi dùng. Với nguồn có thêm tháng theo thời gian, `Unpivot Other Columns` giúp truy vấn mở rộng sau Refresh, miễn là danh sách cột định danh và quy ước schema được quản lý rõ ràng.
