# Tìm công thức bị thay bằng hằng số và công thức khác mẫu trong một cột

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích rủi ro khi một ô trong cột công thức bị ghi đè bằng **giá trị cố định** hoặc chứa **công thức khác mẫu** so với các dòng còn lại.
2. Dùng **Go To Special**, `ISFORMULA`, `FORMULATEXT` và kiểm tra lỗi công thức của Excel để phát hiện các ô cần xem xét.
3. Phân biệt **công thức khác văn bản** với **công thức khác cấu trúc tương đối**, sử dụng `FormulaR1C1` trong VBA hoặc cách kiểm tra tương đương để so mẫu.
4. Đối chiếu công thức với định nghĩa nghiệp vụ, giá trị đầu ra và tổng kiểm soát để phát hiện cả lỗi **không làm thay đổi tổng** lẫn lỗi làm sai KPI.
5. Lập nhật ký phát hiện, sửa có kiểm soát, kiểm tra lại và bảo vệ bảng tính phục vụ báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Vì sao một ô công thức bị thay bằng hằng số lại nguy hiểm?

Trong bảng tính báo cáo, một cột có thể được tính bằng cùng một quy tắc cho hàng trăm hoặc hàng nghìn dòng. Ví dụ, **doanh thu thuần từng dòng** được tính bằng số lượng nhân đơn giá rồi trừ chiết khấu. Nếu một người vô tình dán giá trị lên một ô trong cột, ô đó vẫn hiển thị một con số hợp lý nhưng **không còn tự cập nhật khi dữ liệu đầu vào thay đổi**.

Một trường hợp khác: một ô vẫn có công thức, nhưng công thức đã bị sửa khác mẫu, chẳng hạn quên trừ chiết khấu. Excel vẫn tính ra kết quả và không nhất thiết hiển thị lỗi. Báo cáo có thể lệch mà không có dấu hiệu rõ ràng.

Hai rủi ro chính:

| Dạng lỗi | Ví dụ | Vì sao khó phát hiện |
|---|---|---|
| **Công thức bị thay bằng hằng số (hardcode)** | Các dòng khác dùng `=C2*D2-E2`, riêng F8 bị thay bằng số `200000` | Kết quả tại thời điểm hiện tại có thể vẫn đúng; khi số lượng hoặc giá đổi, ô không cập nhật |
| **Công thức khác mẫu (inconsistent formula)** | Các dòng dùng `=C2*D2-E2`, riêng F9 dùng `=C9*D9` | Vẫn là công thức hợp lệ, không có `#VALUE!`; có thể bỏ sót chiết khấu |

Trong **BUSINESS_INTELLIGENCE**, những lỗi này có thể ảnh hưởng doanh thu theo cửa hàng, biên lợi nhuận, tỷ lệ hoàn, chi phí hoặc KPI trên dashboard. Vì vậy kiểm toán bảng tính không chỉ kiểm tra công thức có báo lỗi hay không; phải kiểm tra **cấu trúc công thức, tính đầy đủ của công thức, logic nghiệp vụ và kết quả tổng hợp**.

Đây là một bước kiểm soát trong quy trình xây dựng báo cáo phục vụ quyết định kinh doanh: dữ liệu đã kiểm toán có thể tiếp tục được dùng trong **Excel, Power BI, Tableau hoặc Looker**. Nếu công thức nguồn bị ghi đè hoặc khác mẫu mà không được phát hiện, lỗi có thể lan sang nhiều bảng tổng hợp và dashboard.

**Phạm vi bài:** kiểm tra cột công thức trên worksheet/Excel Table. Cột này khác với calculated column trong Data Model của Power Pivot; cách kiểm tra và thời điểm tính toán có thể khác.

## 2. Bộ dữ liệu giả định để kiểm toán

Giả sử nhóm BI có bảng doanh thu theo dòng giao dịch của ba cửa hàng A, B, C trong tháng 11/2026. Mỗi dòng là một giao dịch bán hàng đã ghi nhận; tiền tính bằng **VND**; không có thuế/phí khác; `DiscountTotalVND` là **tổng chiết khấu của cả dòng**, không phải chiết khấu trên mỗi chiếc.

Quy tắc nghiệp vụ được phê duyệt:

~~~text
NetRevenueVND = Qty * UnitPriceVND - DiscountTotalVND
~~~

Dữ liệu đầu vào và kết quả dự kiến:

| Dòng | TxnID | Store | Qty | UnitPriceVND | DiscountTotalVND | NetRevenueVND đúng |
|---:|---|---|---:|---:|---:|---:|
| 2 | T01 | A | 2 | 100.000 | 10.000 | **190.000** |
| 3 | T02 | A | 1 | 200.000 | 0 | **200.000** |
| 4 | T03 | B | 3 | 150.000 | 0 | **450.000** |
| 5 | T04 | B | 1 | 500.000 | 50.000 | **450.000** |
| 6 | T05 | C | 2 | 80.000 | 0 | **160.000** |
| 7 | T06 | C | 1 | 300.000 | 10.000 | **290.000** |
| 8 | T07 | A | 4 | 50.000 | 0 | **200.000** |
| 9 | T08 | B | 2 | 120.000 | 10.000 | **230.000** |
| **Tổng** | | | **16** | | **80.000** | **2.170.000** |

Trong workbook thử nghiệm:

- Cột A = `TxnID`, B = `Store`, C = `Qty`, D = `UnitPriceVND`, E = `DiscountTotalVND`, F = `NetRevenueVND`.
- Ô F2:F9 được thiết kế là **một cột công thức đồng nhất**.
- Công thức chuẩn ở F2 là `=C2*D2-E2`, rồi điền xuống các dòng còn lại.
- Bản workbook đang được kiểm toán có **F8 bị ghi đè bằng hằng số 200000** (giá trị tình cờ vẫn đúng) và **F9 có công thức sai mẫu `=C9*D9`** (bỏ chiết khấu).

Đây là tình huống học tập. Khi kiểm toán một file thật, phải xác nhận công thức chuẩn, đơn vị và phạm vi với **chủ sở hữu chỉ số** trước khi kết luận ô nào sai.

## 3. Hiểu rõ ba trạng thái: công thức, hằng số và ô trống

Trong vùng F2:F9, một ô có thể:

1. Chứa **công thức** bắt đầu bằng dấu `=`.
2. Chứa **hằng số** được nhập hoặc dán trực tiếp, chẳng hạn số `200000`.
3. **Trống thật** — chưa có giá trị và cũng không có công thức.
4. Chứa công thức nhưng trả về chuỗi rỗng `""`; ô này nhìn như trống nhưng vẫn có công thức.

Không nên gộp các trường hợp này thành một nhãn “có dữ liệu/không có dữ liệu”.

### 3.1. Dùng ISFORMULA để phân loại

Trong cột kiểm tra G2:

~~~excel
=IF(ISBLANK(F2),"BLANK",
    IF(ISFORMULA(F2),"FORMULA","CONSTANT"))
~~~

Kết quả:

- `FORMULA`: ô chứa công thức, kể cả khi công thức trả về chuỗi rỗng.
- `CONSTANT`: ô có giá trị nhưng không phải công thức; cần xem đó có phải hardcode không.
- `BLANK`: ô trống thật.

Ví dụ trên F8, `ISFORMULA(F8)` trả **FALSE** vì F8 chứa số được nhập trực tiếp, dù số ấy bằng đúng kết quả dự kiến 200.000 VND.

**Không kết luận mọi hằng số trong worksheet đều là lỗi.** Cột mã giao dịch, số lượng nhập từ nguồn, ngày bán hoặc tỷ giá đã được phê duyệt có thể là dữ liệu đầu vào hợp lệ. Chỉ kiểm tra **vùng được kỳ vọng là cột công thức**; so sánh với thiết kế và tài liệu nghiệp vụ.

### 3.2. Dùng FORMULATEXT để đọc công thức

Trong H2:

~~~excel
=IF(ISFORMULA(F2),FORMULATEXT(F2),"")
~~~

`FORMULATEXT` trả về công thức dưới dạng văn bản, ví dụ `=C2*D2-E2`. Nếu F8 là hằng số, công thức không tồn tại nên nhánh IF trả chuỗi rỗng.

Điểm cần nhớ: `FORMULATEXT(F2)` và `FORMULATEXT(F3)` thường khác nhau về số dòng (`C2` so với `C3`) dù hai công thức có **cùng cấu trúc tương đối**. Vì thế không thể so sánh nguyên văn hai kết quả FORMULATEXT để kết luận công thức khác mẫu.

### 3.3. Kiểm tra bằng Go To Special

Đối với vùng công thức đã xác định:

1. Chọn **F2:F9** (hoặc vùng dữ liệu tương ứng, không chọn cả worksheet).
2. Vào **Home → Find & Select → Go To Special**.
3. Chọn **Constants** và đánh dấu **Numbers** để chọn các số được nhập trực tiếp trong vùng.
4. Kiểm tra các ô được chọn, ghi lại địa chỉ và xác minh với chủ sở hữu cột.
5. Có thể chọn **Formulas** để xem các ô có công thức; so với vùng dữ liệu dự kiến.

Trong ví dụ, Go To Special → Constants → Numbers sẽ chọn **F8**. Đây là cách phát hiện nhanh hardcode dạng số. Nếu hằng số là văn bản, lỗi, TRUE/FALSE, cần chọn loại tương ứng hoặc dùng công thức phân loại.

**Hạn chế:** Go To Special không giải thích vì sao một ô là hằng số, cũng không biết hằng số ấy hợp lệ hay không. Nó chỉ giúp khoanh vùng. Nếu vùng chọn gồm tiêu đề, dòng tổng hoặc dữ liệu đầu vào, kết quả sẽ có nhiều hằng số hợp lệ và gây nhiễu.

## 4. Tìm công thức khác mẫu trong cùng một cột

### 4.1. Vì sao so sánh FORMULATEXT trực tiếp chưa đủ?

Giả sử:

~~~excel
F2 = C2*D2-E2
F3 = C3*D3-E3
F4 = C4*D4-E4
~~~

Văn bản công thức khác nhau vì số dòng thay đổi, nhưng cả ba đều có cùng cấu trúc: **lấy Qty nhân UnitPrice rồi trừ Discount**.

Một công thức như `=C9*D9` mới thật sự khác mẫu vì thiếu phần trừ chiết khấu. Cần so sánh công thức sau khi chuẩn hóa tham chiếu tương đối, thay vì chỉ so chuỗi A1.

### 4.2. Dùng FormulaR1C1 để chuẩn hóa tham chiếu

Trong VBA, thuộc tính `Range.FormulaR1C1` biểu diễn công thức ở dạng R1C1. Ví dụ:

| Ô | Công thức A1 | Cùng cấu trúc R1C1 |
|---|---|---|
| F2 | `=C2*D2-E2` | `=RC[-3]*RC[-2]-RC[-1]` |
| F3 | `=C3*D3-E3` | `=RC[-3]*RC[-2]-RC[-1]` |
| F4 | `=C4*D4-E4` | `=RC[-3]*RC[-2]-RC[-1]` |
| F9 sai | `=C9*D9` | `=RC[-3]*RC[-2]` |

Các công thức đúng trở thành **cùng một chuỗi R1C1** vì chúng đều tham chiếu ba cột tương đối giống nhau. Công thức F9 khác mẫu sẽ bị phát hiện.

**Cách đọc:** `RC[-3]` nghĩa là cùng hàng, lùi ba cột từ F về C; `RC[-2]` về D; `RC[-1]` về E. R1C1 giữ được ý nghĩa của tham chiếu tương đối, tuyệt đối và hỗn hợp tốt hơn việc tự xóa số dòng khỏi FORMULATEXT.

### 4.3. Kiểm tra lỗi công thức không nhất quán có sẵn trong Excel

Excel có thể đánh dấu một số công thức khác mẫu bằng **Error Checking** hoặc dấu tam giác xanh:

- Mở **File → Options → Formulas**.
- Xem phần **Error Checking Rules**, bật quy tắc phát hiện công thức không nhất quán trong vùng hoặc cột tính toán nếu phiên bản có hỗ trợ.
- Với Excel Table, công thức khác với calculated column thường có thể được cảnh báo là **Inconsistent Calculated Column Formula**.

Đây là một lớp cảnh báo hữu ích, nhưng **không phải kiểm toán toàn diện**:

- Quy tắc có thể bị tắt hoặc bỏ qua.
- Một công thức sai nhưng đồng nhất cả cột sẽ không nhất thiết bị cảnh báo.
- Một ngoại lệ có chủ đích có thể bị đánh dấu là không nhất quán.
- Công thức khác mẫu nhưng cho cùng kết quả ở dữ liệu hiện tại vẫn có thể nguy hiểm khi dữ liệu đổi.

Vì vậy nên kết hợp cảnh báo Excel với kiểm tra mẫu R1C1 và đối soát logic nghiệp vụ.

## 5. Macro VBA kiểm tra hằng số và mẫu công thức R1C1

Với vùng công thức lớn, có thể dùng macro sau để tạo một **sheet báo cáo kiểm toán mới**. Macro:

- Yêu cầu người dùng chọn **một cột công thức**.
- Lấy công thức đầu tiên tìm thấy làm mẫu tham chiếu.
- Ghi trạng thái từng ô: `FORMULA_PATTERN_OK`, `DIFFERENT_PATTERN`, `CONSTANT` hoặc `BLANK`.
- Ghi địa chỉ, công thức R1C1, giá trị hiện tại và mẫu tham chiếu.
- **Không ghi đè giá trị hoặc công thức nguồn**; chỉ thêm sheet kết quả vào workbook.

Trước khi chạy, hãy lưu một **bản sao kiểm toán** của workbook. Khi chọn vùng, bảo đảm công thức đầu tiên trong vùng đã được xác minh là công thức chuẩn.

~~~vb
Option Explicit

Public Sub AuditFormulaColumn()
    Dim sourceRange As Range
    Dim sourceCell As Range
    Dim sourceBook As Workbook
    Dim reportSheet As Worksheet
    Dim baselinePattern As String
    Dim currentPattern As String
    Dim cellStatus As String
    Dim valueText As String
    Dim reportRow As Long

    On Error Resume Next
    Set sourceRange = Application.InputBox( _
        Prompt:="Chon mot cot cong thuc, bat dau bang mot cong thuc da xac minh.", _
        Title:="Formula audit", Type:=8)
    On Error GoTo 0

    If sourceRange Is Nothing Then Exit Sub

    If sourceRange.Areas.Count <> 1 _
       Or sourceRange.Columns.Count <> 1 Then
        MsgBox "Hay chon mot vung lien tuc chi gom mot cot.", vbExclamation
        Exit Sub
    End If

    Set sourceBook = sourceRange.Worksheet.Parent
    Set reportSheet = sourceBook.Worksheets.Add( _
        After:=sourceBook.Worksheets(sourceBook.Worksheets.Count))
    reportSheet.Name = "Audit_" & Format(Now, "yymmdd_hhnnss")

    reportSheet.Cells(1, 1).Value = "SourceSheet"
    reportSheet.Cells(1, 2).Value = "CellAddress"
    reportSheet.Cells(1, 3).Value = "Status"
    reportSheet.Cells(1, 4).Value = "FormulaR1C1"
    reportSheet.Cells(1, 5).Value = "CurrentValue"
    reportSheet.Cells(1, 6).Value = "BaselineFormulaR1C1"
    reportRow = 2

    baselinePattern = vbNullString

    For Each sourceCell In sourceRange.Cells
        currentPattern = vbNullString

        If sourceCell.HasFormula Then
            currentPattern = CStr(sourceCell.FormulaR1C1)

            If Len(baselinePattern) = 0 Then
                baselinePattern = currentPattern
            End If

            If StrComp(currentPattern, baselinePattern, _
                       vbTextCompare) = 0 Then
                cellStatus = "FORMULA_PATTERN_OK"
            Else
                cellStatus = "DIFFERENT_PATTERN"
            End If
        ElseIf IsEmpty(sourceCell.Value2) Then
            cellStatus = "BLANK"
        Else
            cellStatus = "CONSTANT"
        End If

        If IsError(sourceCell.Value) Then
            valueText = "#ERROR"
        ElseIf IsEmpty(sourceCell.Value2) Then
            valueText = "(blank)"
        Else
            valueText = CStr(sourceCell.Value2)
        End If

        reportSheet.Cells(reportRow, 1).Value = _
            sourceRange.Worksheet.Name
        reportSheet.Cells(reportRow, 2).Value = _
            sourceCell.Address(False, False)
        reportSheet.Cells(reportRow, 3).Value = cellStatus
        reportSheet.Cells(reportRow, 4).Value = currentPattern
        reportSheet.Cells(reportRow, 5).Value = valueText
        reportSheet.Cells(reportRow, 6).Value = baselinePattern

        reportRow = reportRow + 1
    Next sourceCell

    reportSheet.Rows(1).Font.Bold = True
    reportSheet.Columns("A:F").AutoFit

    MsgBox "Da tao bao cao: " & reportSheet.Name, vbInformation
End Sub
~~~

### 5.1. Cách chạy và đọc kết quả

1. Lưu bản sao dưới dạng **Excel Macro-Enabled Workbook (.xlsm)** nếu cần giữ macro.
2. Nhấn `Alt+F11`, chọn **Insert → Module**, dán mã VBA.
3. Chạy `AuditFormulaColumn` từ **Developer → Macros** hoặc cửa sổ VBA.
4. Chọn vùng `F2:F9`; vùng nên bắt đầu bằng một công thức chuẩn đã được kiểm chứng.
5. Mở sheet `Audit_...` mới tạo, lọc cột **Status** để xem các ô cần kiểm tra.

Với dữ liệu ví dụ, kết quả dự kiến:

| CellAddress | Status | FormulaR1C1 / giá trị | Giải thích |
|---|---|---|---|
| F2 | FORMULA_PATTERN_OK | `=RC[-3]*RC[-2]-RC[-1]` | Mẫu tham chiếu |
| F3 | FORMULA_PATTERN_OK | `=RC[-3]*RC[-2]-RC[-1]` | Cùng cấu trúc |
| F4 | FORMULA_PATTERN_OK | `=RC[-3]*RC[-2]-RC[-1]` | Cùng cấu trúc |
| F5 | FORMULA_PATTERN_OK | `=RC[-3]*RC[-2]-RC[-1]` | Cùng cấu trúc |
| F6 | FORMULA_PATTERN_OK | `=RC[-3]*RC[-2]-RC[-1]` | Cùng cấu trúc |
| F7 | FORMULA_PATTERN_OK | `=RC[-3]*RC[-2]-RC[-1]` | Cùng cấu trúc |
| **F8** | **CONSTANT** | **200000** | Có giá trị nhưng không có công thức |
| **F9** | **DIFFERENT_PATTERN** | `=RC[-3]*RC[-2]` | Thiếu tham chiếu chiết khấu |

### 5.2. Giới hạn của macro

- Macro **không tự biết công thức nào đúng về nghiệp vụ**. Nó chỉ so các mẫu tương đối với công thức đầu tiên tìm thấy. Nếu cả cột đều sai cùng một cách, tất cả có thể được đánh dấu `FORMULA_PATTERN_OK`.
- Nếu công thức đầu tiên trong vùng là một ngoại lệ hợp lệ hoặc công thức sai, các dòng đúng có thể bị đánh dấu `DIFFERENT_PATTERN`. Hãy chọn vùng bắt đầu ở dòng đã kiểm chứng và so baseline với đặc tả nghiệp vụ.
- Công thức khác mẫu có thể là ngoại lệ có chủ đích, chẳng hạn dòng điều chỉnh, dòng tổng hoặc quy tắc riêng được phê duyệt. Phải có lý do và bằng chứng, không tự động sửa.
- Macro tạo một sheet mới nên workbook cần cho phép thêm sheet; nếu cấu trúc workbook bị bảo vệ, cần xử lý quyền trước.
- Macro được thiết kế cho **cột công thức từng dòng thông thường**. Công thức mảng, dynamic array spill, calculated column của Data Model hoặc các thiết kế đặc biệt cần cách kiểm tra riêng.
- `FormulaR1C1` phát hiện khác biệt cấu trúc tham chiếu, nhưng không chứng minh nguồn đầu vào, đơn vị, logic nghiệp vụ hoặc công thức không có tham chiếu ngoài workbook là hợp lệ.

## 6. Phân tích kết quả trong tình huống mẫu

### 6.1. Tính tổng theo công thức chuẩn

~~~text
T01 = 2 * 100.000 - 10.000 = 190.000
T02 = 1 * 200.000 - 0      = 200.000
T03 = 3 * 150.000 - 0      = 450.000
T04 = 1 * 500.000 - 50.000 = 450.000
T05 = 2 * 80.000 - 0       = 160.000
T06 = 1 * 300.000 - 10.000 = 290.000
T07 = 4 * 50.000 - 0       = 200.000
T08 = 2 * 120.000 - 10.000 = 230.000

Tổng đúng = 2.170.000 VND
~~~

### 6.2. Giá trị workbook đang tính

F8 bị hardcode **200.000 VND**, trùng kết quả kỳ vọng tại thời điểm kiểm toán. F9 bỏ chiết khấu nên ra:

~~~text
F9 sai = 2 * 120.000 = 240.000 VND
F9 đúng = 2 * 120.000 - 10.000 = 230.000 VND
Chênh F9 = +10.000 VND

Tổng hiện tại = 2.180.000 VND
Tổng đúng     = 2.170.000 VND
Chênh tổng    =   +10.000 VND
~~~

Theo cửa hàng:

| Store | Tổng đúng | Tổng workbook hiện tại | Chênh lệch |
|---|---:|---:|---:|
| A | **590.000** | **590.000** | **0** |
| B | **1.130.000** | **1.140.000** | **+10.000** |
| C | **450.000** | **450.000** | **0** |
| **Tổng** | **2.170.000** | **2.180.000** | **+10.000** |

**F8 cho thấy tổng khớp ở dòng đó không chứng minh ô còn công thức.** Nếu đơn giá T07 thay đổi ngày mai, F8 vẫn đứng yên ở 200.000; công thức đúng phải tính lại theo Qty, UnitPrice và Discount. **F9 cho thấy công thức vẫn tồn tại không chứng minh công thức đúng.**

### 6.3. Nếu hardcode đúng và sai công thức bù trừ nhau?

Trong tình huống hiện tại, F8 hardcode đúng còn F9 sai làm tổng lệch +10.000. Nhưng có thể một lỗi khác ở một dòng tạo chênh lệch −10.000, khiến Grand Total quay về **2.170.000 VND**. Khi đó:

- Tổng toàn công ty có thể khớp.
- Tổng theo cửa hàng có thể vẫn lệch nếu hai lỗi ở hai cửa hàng khác nhau.
- Nếu hai lỗi nằm cùng cửa hàng, cả tổng cửa hàng cũng có thể khớp.
- **Kiểm tra ISFORMULA và mẫu R1C1 vẫn phát hiện được F8/F9**, trong khi chỉ nhìn tổng có thể bỏ sót.

Vì vậy cần kết hợp **kiểm tra cấu trúc công thức, đối chiếu đầu ra từng dòng và tổng kiểm soát theo phân đoạn**.

## 7. Bảng kiểm toán và mẫu đối chiếu thủ công

### 7.1. Bảng phát hiện

| ID | Cell | Loại phát hiện | Bằng chứng | Tác động/đánh giá |
|---|---|---|---|---|
| AUD-01 | F8 | **CONSTANT** | `ISFORMULA=FALSE`, giá trị 200.000 | Công thức bị thay; giá trị hiện tại đúng nhưng không tự cập nhật |
| AUD-02 | F9 | **DIFFERENT_PATTERN** | `FormulaR1C1` thiếu `RC[-1]` | Có thể bỏ chiết khấu, làm doanh thu tăng 10.000 |

Bảng này cần thêm **người phát hiện, thời điểm, phiên bản file, người sở hữu công thức, trạng thái xử lý, bằng chứng phê duyệt** khi dùng trong kiểm toán thật. Không ghi mật khẩu hoặc thông tin nhạy cảm vào nhật ký.

### 7.2. Chọn mẫu thủ công theo rủi ro

Không cần chỉ kiểm tra một số ô ngẫu nhiên rồi bỏ qua các ô đã bị cờ:

1. **Kiểm tra toàn bộ ngoại lệ tự động phát hiện:** F8 và F9 phải được xem xét, không lấy mẫu bỏ bớt.
2. **Kiểm tra công thức chuẩn:** chọn ít nhất một dòng công thức được xác nhận đúng, so với tài liệu nghiệp vụ.
3. **Kiểm tra dòng đầu/cuối và điểm chuyển vùng:** công thức ở dòng đầu, dòng cuối, sau khi thêm bản ghi mới hoặc sau một lần dán dữ liệu.
4. **Kiểm tra dòng có điều chỉnh:** chiết khấu, hoàn trả, giá trị âm, số lượng bằng 0 hoặc ngoại lệ được phép.
5. **Chọn thêm một số dòng không bị cờ:** để phát hiện công thức sai đồng nhất hoặc lỗi mà mẫu so sánh không nhận ra.

Mẫu thủ công cần đối chiếu **Qty, UnitPrice, Discount, công thức được duyệt và kết quả độc lập**. Không chỉ mở công thức trên cùng workbook rồi so hai ô với nhau; nguồn đối chiếu nên là chứng từ hoặc quy tắc được chủ sở hữu xác nhận.

### 7.3. Phiếu kiểm tra một ô

~~~text
Audit ID: AUD-02
Workbook / phiên bản: ghi tên và phiên bản thực tế
Worksheet / Cell: Sales / F9
Expected formula: =C9*D9-E9
Observed formula: =C9*D9
R1C1 expected: =RC[-3]*RC[-2]-RC[-1]
R1C1 observed: =RC[-3]*RC[-2]
Expected result: 230.000 VND
Observed result: 240.000 VND
Delta: +10.000 VND
Evidence: giao dịch T08 và quy tắc doanh thu thuần đã phê duyệt
Disposition: sửa sau khi chủ sở hữu xác nhận
Retest: kiểm tra công thức, kết quả dòng, tổng cửa hàng và tổng toàn bộ
~~~

Không tự thay công thức chỉ vì thấy khác mẫu. Trước hết phải xác nhận **khác mẫu có phải ngoại lệ được phê duyệt hay là lỗi**. Nếu không có bằng chứng cho ngoại lệ, chuyển cho người sở hữu bảng tính hoặc KPI xác nhận trước khi phát hành.

## 8. Sửa lỗi có kiểm soát

### 8.1. Công thức bị thay bằng hằng số

Với F8, nếu chủ sở hữu xác nhận công thức chuẩn áp dụng:

~~~excel
=C8*D8-E8
~~~

Có thể sửa trực tiếp F8 hoặc khôi phục công thức của calculated column trong Excel Table bằng thao tác điền công thức đã xác minh. Sau đó:

- Kiểm tra F8 là công thức bằng `ISFORMULA(F8)`.
- So sánh `FORMULATEXT` hoặc `FormulaR1C1` với mẫu chuẩn.
- Thay đổi Qty/UnitPrice/Discount **trong bản sao thử nghiệm** để xác nhận kết quả cập nhật; không sửa dữ liệu thật nếu chưa được phép.

Nếu F8 là **hằng số điều chỉnh được phê duyệt** (ví dụ giá trị đã được kế toán xác nhận và phải giữ cố định theo chính sách), không chuyển nó thành công thức một cách máy móc. Hãy tách trường điều chỉnh riêng, ghi lý do, người duyệt và ngày hiệu lực để người đọc phân biệt dữ liệu nhập với phép tính.

### 8.2. Công thức khác mẫu

Với F9, nếu công thức chuẩn áp dụng cho mọi dòng là:

~~~excel
=C9*D9-E9
~~~

thì sửa F9 theo công thức này sau khi xác minh chính sách chiết khấu. Không sao chép từ F8 nếu F8 là hằng số; dùng một ô công thức chuẩn đã được kiểm chứng, hoặc nhập công thức theo địa chỉ dòng tương ứng.

Sau sửa, chạy lại kiểm tra toàn vùng F2:F9. Không chỉ kiểm tra F9 đã đúng; bảo đảm **không có ô khác bị thay bằng hằng số, không có công thức sai mẫu mới và tổng các chiều đều khớp**.

### 8.3. Kiểm tra lại sau khi sửa

| Kiểm tra | Trước sửa | Kết quả mong đợi sau sửa |
|---|---|---|
| F8 có công thức? | **Không** | **Có** |
| F9 có cùng mẫu R1C1? | **Không** | **Có** |
| Số ô CONSTANT trong F2:F9 | **1** | **0**, nếu toàn cột đúng là cột công thức |
| Số ô DIFFERENT_PATTERN | **1** | **0**, nếu không có ngoại lệ được phê duyệt |
| Doanh thu cửa hàng A | 590.000 | **590.000 VND** |
| Doanh thu cửa hàng B | 1.140.000 | **1.130.000 VND** |
| Doanh thu cửa hàng C | 450.000 | **450.000 VND** |
| Tổng doanh thu | 2.180.000 | **2.170.000 VND** |

Nếu có ngoại lệ hợp lệ, không đặt tiêu chí “không còn công thức khác mẫu” một cách cứng nhắc; cần có **danh sách ngoại lệ được phê duyệt** và phép kiểm tra riêng cho từng loại.

## 9. Phòng ngừa công thức bị ghi đè trong workbook BI

### 9.1. Dùng Excel Table cho cột tính toán

Khi vùng dữ liệu là **Excel Table**, nhập công thức vào một ô trong calculated column, Excel thường tự điền công thức cho các dòng còn lại và duy trì quy tắc khi thêm dòng mới. Đây là biện pháp giảm thao tác thủ công, không phải bảo đảm không thể bị ghi đè.

Khuyến nghị:

- Dùng tên cột rõ ràng như `NetRevenueVND` và công thức có structured reference: `=[@Qty]*[@UnitPriceVND]-[@DiscountTotalVND]`.
- Kiểm tra cảnh báo **Inconsistent Calculated Column Formula**.
- Không dán một vùng giá trị lên cột công thức nếu không có chủ đích và ghi nhận.
- Khi thêm dòng, xác minh Table mở rộng và công thức được tự điền.
- Giữ cột đầu vào và cột tính toán tách biệt; màu nền có thể hỗ trợ nhận diện nhưng không thay thế kiểm soát.

### 9.2. Khóa ô công thức và bảo vệ sheet

Một cách giảm nguy cơ thao tác nhầm:

1. Đặt ô nhập liệu ở trạng thái **Unlocked**.
2. Giữ các ô công thức ở trạng thái **Locked**.
3. Vào **Review → Protect Sheet**, cho phép các thao tác cần thiết và hạn chế sửa công thức.
4. Kiểm thử bằng tài khoản/người dùng thực tế xem họ có thể nhập dữ liệu mà không phá cột tính toán không.

**Protect Sheet không phải cơ chế bảo mật dữ liệu mạnh** và không thay thế phân quyền file, quản lý phiên bản hoặc kiểm soát truy cập. Người có quyền phù hợp vẫn có thể thay đổi cấu trúc hoặc bỏ bảo vệ theo chính sách. Mục tiêu ở đây là giảm lỗi vô ý.

### 9.3. Lưu dấu vết và phiên bản

- Lưu file trên kho có **version history** hoặc quy trình quản lý phiên bản.
- Ghi người sửa, thời điểm, lý do và phê duyệt cho các thay đổi công thức quan trọng.
- Tách **input**, **calculation**, **output** thành khu vực rõ ràng; không dùng cùng một ô vừa nhập vừa tính.
- Đặt tên phiên bản công thức/KPI và giữ một bản chuẩn đã nghiệm thu.
- Khi công thức thay đổi, kiểm tra tác động lên PivotTable, PivotChart và báo cáo liên kết.

## 10. Quy trình kiểm toán cột công thức trước khi phát hành

~~~mermaid
flowchart TD
    A["Sao lưu workbook và chốt phiên bản kiểm toán"] --> B["Xác định vùng cột được kỳ vọng có công thức"]
    B --> C["Xác nhận công thức chuẩn với chủ sở hữu KPI"]
    C --> D["ISFORMULA / Go To Special tìm hằng số và ô trống"]
    D --> E["FormulaR1C1 so mẫu công thức"]
    E --> F["Đối chiếu kết quả từng dòng và tổng kiểm soát"]
    F --> G["Chọn mẫu thủ công theo rủi ro, đối chiếu chứng từ"]
    G --> H{"Có phát hiện?"}
    H -->|"Có"| I["Ghi nhật ký, xác minh nguyên nhân và phê duyệt sửa"]
    I --> J["Sửa có kiểm soát, chạy lại toàn bộ kiểm tra"]
    J --> H
    H -->|"Không"| K["Ghi bằng chứng, phiên bản và người xác nhận"]
~~~

Checklist:

- [ ] Đã xác định đúng vùng dữ liệu và vùng công thức; không nhầm với tiêu đề, dòng tổng hoặc cột input.
- [ ] Đã xác nhận công thức chuẩn, đơn vị, mức hạt và quy tắc ngoại lệ.
- [ ] Đã phát hiện ô hằng số, ô trống và ô công thức khác mẫu.
- [ ] Đã so mẫu R1C1 với một công thức chuẩn được kiểm chứng.
- [ ] Đã kiểm tra các dòng điều chỉnh, dòng đầu/cuối và các dòng không bị cờ.
- [ ] Đã đối soát kết quả theo dòng, cửa hàng, kỳ và tổng toàn bộ.
- [ ] Đã ghi nhận phát hiện, bằng chứng, người xử lý và phê duyệt.
- [ ] Đã kiểm tra lại sau sửa và xác nhận PivotTable/PivotChart liên quan.
- [ ] Đã lưu phiên bản workbook và thời điểm kiểm toán.

## 11. Những giới hạn cần hiểu khi kiểm toán công thức

1. **Cả cột dùng cùng một công thức sai:** kiểm tra mẫu chỉ chứng minh tính đồng nhất, không chứng minh logic đúng. Phải so với công thức nghiệp vụ đã duyệt.
2. **Hardcode tình cờ bằng kết quả đúng:** tổng hiện tại không đổi; ISFORMULA/Go To Special mới phát hiện được.
3. **Ngoại lệ hợp lệ:** một vài dòng có thể có quy tắc khác; phải có mô tả và phê duyệt, không tự sửa theo đa số.
4. **Công thức có cùng cấu trúc nhưng tham chiếu sai tuyệt đối:** ví dụ tất cả đều tham chiếu nhầm bảng tỷ giá; mẫu R1C1 đồng nhất vẫn không phát hiện ý nghĩa sai.
5. **Công thức có tham chiếu ngoài:** liên kết workbook có thể trỏ tới file cũ hoặc bị lỗi; cần kiểm tra nguồn và trạng thái liên kết.
6. **Dynamic array hoặc công thức mảng:** các ô spill không nhất thiết đều là ô công thức độc lập; phải kiểm tra vùng neo và phạm vi spill.
7. **Ô ẩn hoặc dòng bị lọc:** kiểm tra chỉ vùng đang hiển thị có thể bỏ sót ô sai bị ẩn; cần xác định có bao gồm toàn bộ vùng dữ liệu không.
8. **Công thức trả lỗi hoặc chuỗi rỗng:** cần phân loại riêng, không coi là ô trống thật.
9. **Công thức có điều kiện:** công thức vẫn đúng cấu trúc nhưng kết quả có thể bỏ qua một loại giao dịch do điều kiện logic sai; cần kiểm tra dữ liệu biên.
10. **Tổng đúng nhưng phân nhóm sai:** kiểm tra thêm theo cửa hàng, kỳ, sản phẩm và dòng nguồn; không chỉ nhìn Grand Total.

## 12. Bài thực hành: kiểm toán cột lợi nhuận gộp

Một bảng tính giả định có một dòng cho mỗi giao dịch. Đơn vị tiền là **VND**; không có thuế hoặc chi phí khác. Công thức nghiệp vụ được chủ sở hữu xác nhận:

~~~text
GrossProfitVND = NetRevenueVND - CostVND
~~~

Dữ liệu:

| Row | TxnID | NetRevenueVND | CostVND | GrossProfitVND đang có |
|---:|---|---:|---:|---:|
| 2 | G01 | 500.000 | 350.000 | 150.000 (công thức) |
| 3 | G02 | 800.000 | 500.000 | 300.000 (công thức) |
| 4 | G03 | 250.000 | 180.000 | 70.000 (hằng số) |
| 5 | G04 | 1.000.000 | 650.000 | 350.000 (công thức) |
| 6 | G05 | 400.000 | 250.000 | 160.000 (công thức khác mẫu) |
| 7 | G06 | 600.000 | 420.000 | 180.000 (công thức) |

Giả sử công thức chuẩn tại D2 là:

~~~excel
=B2-C2
~~~

Riêng D6 đang có công thức:

~~~excel
=B6-C6+10000
~~~

**Yêu cầu:**

1. Phân loại D2:D7 thành FORMULA, CONSTANT, BLANK theo `ISFORMULA`; ô nào cần kiểm tra trước?
2. Tính lợi nhuận gộp đúng của từng dòng và tổng đúng toàn bảng.
3. Tính tổng hiện tại theo các giá trị đang hiển thị; giải thích vì sao có thể khác tổng đúng.
4. Nêu công thức R1C1 chuẩn của D2 và công thức R1C1 của D6; ô nào là DIFFERENT_PATTERN?
5. Nếu D4 là hằng số nhưng đang đúng bằng kết quả, vì sao không thể bỏ qua?
6. Đề xuất hai phép kiểm tra độc lập ngoài so mẫu công thức và một phiếu ghi nhận lỗi cho D6.
7. Sau khi sửa, nêu các kiểm tra phải chạy lại trước khi dùng số liệu trên dashboard.

### Gợi ý tự đối chiếu

- D2, D3, D5, D6, D7 là **công thức**; D4 là **CONSTANT**. Không có ô trống trong ví dụ.
- Lợi nhuận đúng: G01 **150.000**, G02 **300.000**, G03 **70.000**, G04 **350.000**, G05 **150.000**, G06 **180.000 VND**. Tổng đúng = **1.200.000 VND**.
- Tổng hiện tại = 150.000 + 300.000 + 70.000 + 350.000 + 160.000 + 180.000 = **1.210.000 VND**; chênh **+10.000 VND** do D6 cộng thừa.
- D2 có công thức `=B2-C2`; dạng R1C1 là `=RC[-2]-RC[-1]`. D6 có `=B6-C6+10000`; dạng R1C1 là `=RC[-2]-RC[-1]+10000`, nên **DIFFERENT_PATTERN**.
- D4 đúng giá trị hiện tại nhưng đã mất công thức. Nếu B4 hoặc C4 thay đổi, D4 không tự cập nhật; phải xác minh và khôi phục công thức nếu cột yêu cầu tính đồng nhất.
- Đối chiếu từng dòng với phép trừ NetRevenue−Cost; đối chiếu tổng theo giao dịch hoặc chứng từ nguồn; ghi TxnID, ô, công thức mong đợi/thực tế, chênh lệch, bằng chứng và người duyệt.
- Sau sửa, kiểm tra D4 có công thức, D6 cùng mẫu R1C1, mọi kết quả dòng, tổng **1.200.000 VND**, phân đoạn theo kỳ/cửa hàng nếu có, rồi refresh PivotTable/PivotChart và ghi phiên bản.

## Ghi nhớ

**Công thức còn tồn tại chưa chắc đúng; kết quả hiện tại đúng cũng chưa chứng minh ô còn công thức.** Hãy xác định vùng công thức và mẫu nghiệp vụ trước, dùng `ISFORMULA` hoặc Go To Special để tìm hằng số, dùng `FormulaR1C1` để so cấu trúc tương đối, rồi đối chiếu kết quả theo dòng và các tổng kiểm soát. Mọi ngoại lệ cần có lý do, bằng chứng và người phê duyệt. Sau khi sửa, kiểm tra lại toàn vùng và các PivotTable/PivotChart phụ thuộc trước khi công bố KPI. Đây là một phần thiết yếu của kiểm toán bảng tính và bảo đảm báo cáo BI đáng tin cậy.
