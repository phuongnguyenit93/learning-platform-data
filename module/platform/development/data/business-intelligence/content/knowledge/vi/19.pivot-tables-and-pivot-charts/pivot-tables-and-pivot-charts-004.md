# Nhóm ngày theo tháng, quý và năm khi nguồn chứa ngày sai kiểu

## 1. Vì sao PivotTable không nhóm được ngày dù ô nhìn giống ngày?

Trưởng bộ phận kinh doanh muốn xem doanh thu theo **năm → quý → tháng**. Bảng nguồn hiển thị các giá trị như “03/01/2026”, “2026-03-05” và “31/12/2025”. Nhưng khi đưa trường ngày vào PivotTable rồi chọn **Group**, Excel báo không thể nhóm; hoặc cùng một tháng bị chia thành nhiều mục, số liệu tháng 3 rơi vào tháng 5, và tổng theo quý không khớp bảng giao dịch.

Đây thường là vấn đề **kiểu dữ liệu và quy tắc diễn giải ngày**, không phải chỉ do bố cục PivotTable. Trong Excel, một ô được **định dạng trông giống ngày** chưa chắc chứa ngày thật. Nó có thể là text, số seri chưa định dạng, chuỗi ngày nhập theo định dạng khu vực khác, giá trị rỗng, lỗi, hoặc ngày bất khả thi như **30/02/2026**. Một vài giá trị sai kiểu cũng có thể làm chức năng nhóm ngày của toàn PivotTable không hoạt động.

Trong module **BUSINESS_INTELLIGENCE**, việc nhóm ngày phải gắn với chuỗi công việc: **chuẩn hóa ngày nghiệp vụ → kiểm tra dữ liệu → định nghĩa KPI → tổng hợp bằng PivotTable → trình bày bằng PivotChart hoặc báo cáo trên Excel, Power BI, Tableau, Looker**. Nếu đổi định dạng hiển thị mà không sửa kiểu dữ liệu, hoặc âm thầm bỏ dòng sai ngày, báo cáo có thể đẹp nhưng không đáng tin.

Sau bài này, bạn có thể:

1. Nhận diện ngày thật, ngày dạng text, số seri ngày và ngày không hợp lệ.
2. Chuyển text **dd/MM/yyyy** hoặc **yyyy-MM-dd** thành kiểu Date theo quy tắc công khai, tránh phụ thuộc thiết lập máy.
3. Tách bản ghi lỗi vào danh sách ngoại lệ, kiểm tra tổng tiền và số đơn trước khi tạo PivotTable.
4. Nhóm dữ liệu hợp lệ theo **Years, Quarters, Months** và xử lý trường hợp Group không dùng được.
5. Tạo khóa **YearMonth/YearQuarter** đúng thứ tự, cập nhật PivotChart và kiểm thử khi nguồn thay đổi.

## 2. Ngày Excel thật khác ngày hiển thị như thế nào?

Excel thường lưu ngày dưới dạng **số seri** (với một số phần thập phân cho thời gian), rồi dùng định dạng ô để hiển thị thành ngày. Ví dụ một ngày thật có thể được hiển thị là “03/01/2026” hoặc “2026-01-03” tùy kiểu định dạng, nhưng vẫn là **một giá trị số ngày** để hàm `YEAR`, `MONTH`, `DATE` và bộ nhóm Pivot xử lý.

| Tình huống | Nhìn trên ô | Giá trị thực | Có thể nhóm ngày trực tiếp? |
|---|---|---|---|
| Ngày Excel hợp lệ | 31/12/2025 | Số seri ngày, ô được format Date | **Có**, nếu các dòng Pivot có ngày hợp lệ và loại nguồn hỗ trợ Group. |
| Text theo DMY | 03/01/2026 | Chuỗi 10 ký tự | **Không đáng tin**; phải chuyển thành Date. |
| Text theo ISO | 2026-03-05 | Chuỗi text | **Không** cho tới khi được phân tích thành Date. |
| Số seri chưa format | Số 5 chữ số | Kiểu số có thể đại diện ngày | Chỉ khi xác nhận nguồn và hệ ngày; định dạng Date không tự sửa số sai. |
| Ngày bất khả thi | 30/02/2026 | Text hoặc giá trị lỗi | **Không**; phải báo ngoại lệ. |
| Ô rỗng, `""` hoặc lỗi | Trống / `#VALUE!` | Không phải ngày hợp lệ | Có thể cản nhóm; phải kiểm tra và xử lý. |

### Thử nhanh trong Excel

Nếu ô `A2` được nhập là text ngày và `A3` là ngày thật:

~~~excel
=ISNUMBER(A2)
=ISTEXT(A2)
=ISNUMBER(A3)
=YEAR(A3)
~~~

Với dữ liệu minh họa bên dưới, kết quả lần lượt là **FALSE, TRUE, TRUE, 2025**. `ISNUMBER` giúp xác định một ô đang chứa **giá trị số**, nhưng **không chứng minh** mọi số trong cột đều là ngày đúng: số tiền 46000 cũng là số, và ngày âm/dùng hệ 1904 hoặc timestamp sai múi giờ vẫn có thể gây lỗi. Cần kiểm tra thêm **phạm vi ngày, ý nghĩa trường và tính hợp lệ**.

**Đổi Number Format sang Date không biến text thành ngày.** Nếu nguồn đã có chuỗi “03/04/2026”, Excel trên máy dùng MDY có thể hiểu là **ngày 4 tháng 3**, trong khi hợp đồng dữ liệu DMY yêu cầu **ngày 3 tháng 4**. Hãy xác nhận quy tắc từ nguồn, không để thiết lập vùng tự quyết định ngày kinh doanh.

## 3. Bộ dữ liệu thực hành: ngày thật lẫn ngày text

Giả sử nhóm BI nhận bảng đơn hàng bán tại Việt Nam với ngày nghiệp vụ theo **Asia/Ho_Chi_Minh**, định dạng text quy định **dd/MM/yyyy** hoặc **yyyy-MM-dd**, doanh thu thuần theo VND. Mỗi dòng là **một đơn PAID duy nhất**; không có hoàn tiền hoặc gửi trùng, mọi dòng đã thống nhất chính sách tiền và trạng thái. Hai dòng có ngày chưa xác minh sẽ được **cách ly**, không đoán sang tháng khác. Đây là **dữ liệu giả định phục vụ học tập**, không phải số của một doanh nghiệp thật.

Tại worksheet `Raw`, tạo các cột **A = OrderDateRaw**, **B = OrderID**, **C = Region**, **D = NetRevenueVND**. Dữ liệu từ hàng 2 đến hàng 13:

| Hàng | OrderDateRaw và kiểu nhập | OrderID | Region | Doanh thu thuần (VND) |
|---|---|---|---|---:|
| 2 | `"25/12/2025"` — **text DMY** | O101 | BAC | 1.200.000 |
| 3 | `=DATE(2025,12,31)` — **ngày thật** | O102 | NAM | 800.000 |
| 4 | `"03/01/2026"` — **text DMY** | O103 | BAC | 1.000.000 |
| 5 | `=DATE(2026,1,16)` — **ngày thật** | O104 | NAM | 600.000 |
| 6 | `"28/02/2026"` — **text DMY** | O105 | BAC | 900.000 |
| 7 | `=DATE(2026,2,15)` — **ngày thật** | O106 | NAM | 700.000 |
| 8 | `"2026-03-05"` — **text ISO** | O107 | BAC | 1.400.000 |
| 9 | `=DATE(2026,3,20)` — **ngày thật** | O108 | NAM | 400.000 |
| 10 | `"03/04/2026"` — **text DMY, dễ nhầm** | O109 | BAC | 1.100.000 |
| 11 | `"2026-04-30"` — **text ISO** | O110 | NAM | 500.000 |
| 12 | **Ô trống thật** — chưa có ngày | O111 | BAC | 300.000 |
| 13 | `"30/02/2026"` — **text ngày bất khả thi** | O112 | NAM | 600.000 |

**Để tái tạo đúng kiểu dữ liệu:** với những giá trị được đánh dấu *text*, định dạng ô thành **Text** trước khi nhập hoặc nhập ký tự nháy đơn trước chuỗi; dấu nháy đơn dùng để nhập không phải ký tự dữ liệu của ngày. Với những ô ghi `=DATE(...)`, nhập công thức đó rồi định dạng hiển thị `dd/mm/yyyy` để người học thấy ngày thật. Hàng 12 để trống ô A12. Chọn A1:D13 → **Insert → Table**, xác nhận có header, đặt tên bảng là **`tblRawSales`**. Cột mã đơn để dạng Text, tiền là Number.

Đừng chép literal cả cột thành text rồi chỉ đổi màu: mục tiêu của bộ dữ liệu này là có **kiểu hỗn hợp thực sự** trong `OrderDateRaw`. Nếu nguồn thực đã bị Excel tự chuyển sai trước khi nhận, nên nhập lại từ CSV/API với schema đúng thay vì dựa vào chuỗi đã bị biến đổi.

### 3.1. Tổng nguồn và tổng chỉ có ngày hợp lệ

| Phạm vi | Số đơn | Doanh thu thuần (VND) |
|---|---:|---:|
| Toàn bộ dữ liệu thô | **12** | **9.500.000** |
| Ngày hợp lệ, đủ điều kiện vào báo cáo kỳ | **10** | **8.600.000** |
| Thiếu ngày — O111 | **1** | **300.000** |
| Ngày không hợp lệ — O112 | **1** | **600.000** |
| **Ngoại lệ cần xử lý** | **2** | **900.000** |

**Kiểm tra:** 8.600.000 + 300.000 + 600.000 = **9.500.000 VND**; 10 + 1 + 1 = **12 đơn**. Tỷ lệ đơn có ngày hợp lệ là **10/12 = 83,33%**; giá trị doanh thu có ngày hợp lệ là **8,6/9,5 = 90,53%**. **Không được gọi 8,6 triệu là toàn bộ doanh thu** nếu báo cáo chưa xử lý 900 nghìn VND ngoại lệ. Có thể công bố báo cáo **theo ngày đã xác minh** cùng số ngoại lệ và tình trạng tạm tính, hoặc chặn phát hành theo chính sách kiểm soát.

## 4. Chẩn đoán lỗi ngày trước khi nhóm Pivot

Trước khi sửa file nguồn, kiểm tra những vấn đề sau:

| Kiểm tra | Cách làm | Kết quả cần hiểu |
|---|---|---|
| Text hay số | `=ISTEXT(A2)`, `=ISNUMBER(A3)` | A2 là text; A3 là ngày dạng số. |
| Chuỗi ngày có độ dài đúng | `=LEN(A4)` | `03/01/2026` dài 10 ký tự nếu không có ký tự thừa. |
| Ký tự trắng ẩn | `TRIM`, `CLEAN`, `SUBSTITUTE(...,CHAR(160)," ")` | Dùng để khảo sát tiền xử lý, không làm mất dấu phân cách ngày. |
| DMY hay MDY | So `03/04/2026` với hợp đồng nguồn | Theo DMY là **03/04/2026**, không phải 04/03/2026. |
| Ngày thực sự tồn tại | `30/02/2026` | Phải đánh dấu **INVALID_DATE**, không được tự cuộn sang tháng 3. |
| Ngày bị bỏ trống | A12 không có giá trị | **MISSING_DATE**, khác ngày không hợp lệ. |
| Phạm vi kỳ | Ngày kinh doanh chỉ trong **2025–2026** của bài | Một serial số tạo ngày năm 1900 hoặc 2099 phải kiểm tra lại. |
| Vai trò ngày | Ngày tạo, thanh toán, giao hay ghi sổ? | Chốt **một trường ngày nghiệp vụ** cho cùng KPI. |

**Đừng dùng mỗi `DATEVALUE(A2)` hoặc `VALUE(A2)` cho toàn bộ cột.** Các hàm này có thể phụ thuộc locale của máy hoặc diễn giải chuỗi mơ hồ khác hợp đồng. Đặc biệt, `DATE(2026,2,30)` trong Excel **cuộn sang tháng 3** chứ không tự báo rằng ngày 30/02 là không hợp lệ. Nếu tự tách năm/tháng/ngày bằng `LEFT/MID/RIGHT`, phải kiểm tra ngược `YEAR/MONTH/DAY` để ngăn tạo ngày sai nhưng trông hợp lệ.

## 5. Chuyển ngày hỗn hợp thành Date bằng công thức Excel

Thêm các cột vào `tblRawSales`: **E = OrderDate**, **F = DateStatus**, **G = Year**, **H = Quarter**, **I = YearMonth**, **J = MonthStart**, **K = YearQuarter**, **L = MonthSort**.

Nếu dùng **Excel Microsoft 365 hoặc Excel 2021 có `LET`**, đặt công thức sau ở **E2**, rồi áp dụng cho tất cả dòng. Công thức nhận **ngày thật** hoặc text có định dạng **đúng 10 ký tự** theo DMY/ISO; chỉ chấp nhận kỳ **2025–2026** của bài minh họa. Nó trả **serial Date hợp lệ** hoặc **chuỗi rỗng `""`**, không tự đoán các định dạng khác:

~~~excel
=LET(
  raw_value,A2,
  IF(
    ISNUMBER(raw_value),
    IF(
      AND(raw_value>=DATE(2025,1,1),raw_value<DATE(2027,1,1)),
      INT(raw_value),
      ""
    ),
    LET(
      txt,TRIM(SUBSTITUTE(CLEAN(raw_value&""),CHAR(160)," ")),
      is_iso,AND(LEN(txt)=10,MID(txt,5,1)="-",MID(txt,8,1)="-"),
      is_dmy,AND(LEN(txt)=10,MID(txt,3,1)="/",MID(txt,6,1)="/"),
      yy,IF(is_iso,IFERROR(--LEFT(txt,4),-1),
                IF(is_dmy,IFERROR(--RIGHT(txt,4),-1),-1)),
      mm,IF(is_iso,IFERROR(--MID(txt,6,2),-1),
                IF(is_dmy,IFERROR(--MID(txt,4,2),-1),-1)),
      dd,IF(is_iso,IFERROR(--RIGHT(txt,2),-1),
                IF(is_dmy,IFERROR(--LEFT(txt,2),-1),-1)),
      trial,IFERROR(DATE(yy,mm,dd),0),
      valid,IFERROR(
        AND(
          OR(is_iso,is_dmy),
          yy>=2025,yy<=2026,
          mm>=1,mm<=12,
          dd>=1,dd<=31,
          YEAR(trial)=yy,
          MONTH(trial)=mm,
          DAY(trial)=dd
        ),
        FALSE
      ),
      IF(valid,trial,"")
    )
  )
)
~~~

**Tại sao công thức tương đối dài?** Mục đích là làm rõ ba bước khác nhau:

1. **Nhận kiểu dữ liệu:** nếu A2 đã là số ngày Excel trong kỳ được phép, dùng `INT` để lấy ngày, bỏ phần giờ khi trường nghiệp vụ chỉ cần ngày. Nếu hệ thống cần ghi nhận timestamp, phải xác định timezone trước khi lấy ngày.
2. **Nhận đúng định dạng text:** ISO phải có dấu `-` ở vị trí 5/8; DMY phải có dấu `/` ở vị trí 3/6; tách chính xác các thành phần năm, tháng, ngày. Ngày theo định dạng MDY không được chấp nhận một cách ngầm định.
3. **Kiểm tra ngày có thật:** sau `DATE`, phải so ngược `YEAR`, `MONTH` và `DAY` với phần đã tách. Với `30/02/2026`, `DATE` tự chuyển ngày nhưng phép kiểm tra ngược phát hiện tháng/ngày không còn khớp, nên trả chuỗi rỗng.

**Giới hạn có chủ đích:** công thức minh họa chỉ nhận text đúng 10 ký tự với ngày/tháng hai chữ số, và chỉ chấp nhận năm 2025–2026. Nguồn thực có `3/4/2026`, thời điểm ISO có timezone, năm khác, hệ ngày 1904 hoặc các định dạng riêng phải **mở rộng data contract và ca thử**, không tự coi chúng là lỗi hay tự đoán. Với dữ liệu khối lượng lớn hoặc nhiều loại nguồn, cách Power Query ở mục 7 thường dễ duy trì hơn.

### 5.1. Định dạng ô và gắn trạng thái chất lượng

Định dạng cột E thành **Date** với mẫu hiển thị `dd/mm/yyyy`. Khi ô E trả `""`, đừng diễn giải là “ngày 0”; nó là trường hợp **chưa có Date hợp lệ**. Ở F2:

~~~excel
=IF(
  ISNUMBER(E2),
  "VALID",
  IF(
    LEN(TRIM(SUBSTITUTE(A2&"",CHAR(160)," ")))=0,
    "MISSING_DATE",
    "INVALID_DATE"
  )
)
~~~

Sao chép F2 xuống F13. Kết quả mong đợi: **10 VALID, 1 MISSING_DATE ở O111, 1 INVALID_DATE ở O112**. Khi Excel Table tự điền công thức xuống cột mới, hãy kiểm tra nó đã phủ đủ 12 đơn.

**Không đưa cột E có công thức trả chuỗi rỗng cho dòng lỗi vào một PivotTable dự định group ngày.** Kết quả `""` là text, có thể vẫn xuất hiện trong nguồn Pivot và làm thao tác Group thất bại. Bước tiếp theo cần **lọc vật lý ra một bảng nguồn riêng chỉ có Date thực**, đồng thời lưu dòng ngoại lệ để đối soát. Lọc một slicer trong Pivot đôi khi không đủ để biến trường hỗn hợp thành cột Date đồng nhất.

## 6. Tạo khóa nhóm tháng, quý và năm không bị lẫn giữa các năm

Sau khi có ngày sạch ở E, các cột phụ giúp dùng Pivot ngay cả khi chức năng Group không khả dụng. Các công thức sau áp dụng ở hàng 2, sao chép xuống:

| Cột | Công thức | Vai trò |
|---|---|---|
| G — Year | `=IF(F2="VALID",YEAR(E2),"")` | Năm dương lịch. |
| H — Quarter | `=IF(F2="VALID","Q"&ROUNDUP(MONTH(E2)/3,0),"")` | Q1, Q2, Q3, Q4. |
| I — YearMonth | `=IF(F2="VALID",TEXT(E2,"yyyy-mm"),"")` | Nhãn **2025-12**, **2026-01**; không nhập nhằng năm. |
| J — MonthStart | `=IF(F2="VALID",DATE(YEAR(E2),MONTH(E2),1),"")` | Date đầu tháng, thuận lợi cho biểu đồ trục thời gian. |
| K — YearQuarter | `=IF(F2="VALID",YEAR(E2)&"-Q"&ROUNDUP(MONTH(E2)/3,0),"")` | Nhãn **2025-Q4**, **2026-Q1**. |
| L — MonthSort | `=IF(F2="VALID",YEAR(E2)*100+MONTH(E2),"")` | Khóa số 202512, 202601, … để sắp xếp ổn định. |

**Lưu ý:** các cột phụ của dòng lỗi cũng trả `""` và chỉ phục vụ kiểm tra ở bảng thô. Bảng Pivot **chỉ nên đọc nguồn VALID đã tách riêng**, tránh để nhóm “(blank)” lẫn với một tháng thực. Nếu doanh nghiệp dùng **quý tài chính** không bắt đầu tháng 1, công thức `ROUNDUP(MONTH(E2)/3,0)` và chức năng Group Quarters tiêu chuẩn **không mô tả quý tài chính đó**; cần lịch tài chính riêng có định nghĩa được duyệt.

### Vì sao không chỉ dùng MONTH?

Nếu dùng riêng `=MONTH(OrderDate)` và nhóm theo tháng 1, giao dịch **tháng 1/2025** và **tháng 1/2026** có thể bị gộp thành một nhóm “1”. Dùng cặp `Year + Month`, nhãn `yyyy-mm` hoặc `MonthStart` để giữ đúng kỳ. Tương tự, nhãn “Q1” đơn lẻ là quý thuộc **nhiều năm**; cần luôn hiển thị hoặc nhóm theo **năm trước quý**.

## 7. Làm sạch bằng Power Query và tách bảng ngoại lệ

Với nguồn CSV hoặc Excel Table được cập nhật định kỳ, **Power Query** thích hợp hơn việc lặp công thức sửa ngày thủ công. Mục tiêu đầu ra:

- **`SalesWithDateStatus`:** mọi dòng gốc, có thêm `OrderDate` kiểu date hoặc null và `DateStatus`.
- **`SalesValid`:** chỉ dòng `DateStatus = "VALID"`, `OrderDate` là Date thực; dùng làm nguồn Pivot.
- **`DateExceptions`:** dòng thiếu hoặc không hợp lệ; dùng để điều tra/đối soát, **không xóa khỏi lịch sử dữ liệu nguồn**.

### 7.1. Mã M minh họa có thể dùng lại

Trong Power Query, tạo query đọc Table `tblRawSales`. **Trước bước phân tích**, tránh một bước `Changed Type` tự động ép `OrderDateRaw` theo locale không rõ. Đoạn M sau tạo một query tên `SalesWithDateStatus`, hỗ trợ giá trị date/datetime, số seri phù hợp hoặc text theo **hai định dạng đã duyệt**. Trường `NetRevenueVND` cần được kiểm tra là số trong các bước nhập nguồn trước khi đưa vào Pivot:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="tblRawSales"]}[Content],
    RawColumns = Table.SelectColumns(
        Source,
        {"OrderDateRaw", "OrderID", "Region", "NetRevenueVND"}
    ),
    AddOrderDate = Table.AddColumn(
        RawColumns,
        "OrderDate",
        each
            let
                raw = [OrderDateRaw],
                parsed =
                    if raw = null then null
                    else if Value.Is(raw, type date) then raw
                    else if Value.Is(raw, type datetime) then Date.From(raw)
                    else if Value.Is(raw, type number) then
                        (try Date.From(raw) otherwise null)
                    else if Value.Is(raw, type text) then
                        let
                            t = Text.Trim(
                                Text.Replace(
                                    Text.Clean(raw),
                                    Character.FromNumber(160),
                                    " "
                                )
                            ),
                            iso = try Date.FromText(
                                t, [Format="yyyy-MM-dd", Culture="en-US"]
                            ) otherwise null,
                            dmy = if iso <> null then iso
                                  else (try Date.FromText(
                                      t, [Format="dd/MM/yyyy", Culture="vi-VN"]
                                  ) otherwise null)
                        in
                            dmy
                    else null,
                checked =
                    if parsed = null then null
                    else if parsed >= #date(2025,1,1)
                         and parsed < #date(2027,1,1)
                         then parsed
                         else null
            in
                checked,
        type nullable date
    ),
    AddStatus = Table.AddColumn(
        AddOrderDate,
        "DateStatus",
        each
            if [OrderDate] <> null then "VALID"
            else if [OrderDateRaw] = null then "MISSING_DATE"
            else if Value.Is([OrderDateRaw], type text)
                    and Text.Trim([OrderDateRaw]) = ""
                    then "MISSING_DATE"
            else "INVALID_DATE",
        type text
    )
in
    AddStatus
~~~

**Vì sao có bước `RawColumns`?** Nếu đã làm phần Excel ở mục 5, `tblRawSales` còn có những cột phụ `OrderDate` và `DateStatus`. Power Query chỉ lấy **bốn cột nguồn ban đầu** trước khi thêm cột cùng tên, tránh lỗi trùng tên và tránh dùng kết quả xử lý cũ làm đầu vào cho phép kiểm tra mới. Khi nhập text ngày trong bảng ví dụ, dấu nháy kép chỉ biểu diễn **chuỗi văn bản** trong tài liệu, không phải ký tự cần gõ vào ô Excel.

**Chính sách cần kiểm chứng:** `Date.From(number)` diễn giải số theo hệ seri mà Power Query hỗ trợ; nếu workbook nguồn dùng **hệ ngày 1904** hoặc số ngoài quy tắc nguồn, phải xác minh ngày với một vài bản ghi đã biết trước khi cho vào `VALID`. Đoạn trên chỉ phục vụ tập năm 2025–2026, nên loại các ngày ngoài phạm vi để kiểm tra. Trường timestamp có timezone cần được đổi về **ngày kinh doanh Việt Nam** trước khi dùng `Date.From`, không thể cắt ngày UTC một cách mặc định.

Trong môi trường thực, đôi khi nhận `datetimezone`; phải bổ sung nhánh chuyển múi giờ theo chính sách trước khi lấy Date, rồi thêm test biên tại 00:00. Đừng cắt năm theo hệ thống máy cá nhân.

### 7.2. Tạo hai đầu ra tách biệt

Trong Power Query, nhấp phải query `SalesWithDateStatus` → **Reference** để tạo hai query:

| Query | Bộ lọc | Đầu ra |
|---|---|---|
| **SalesValid** | `[DateStatus] = "VALID"` | 10 đơn, `OrderDate` là **Date**, doanh thu 8.600.000 VND. |
| **DateExceptions** | `[DateStatus] <> "VALID"` | O111 và O112, doanh thu 900.000 VND; giữ mã đơn và chuỗi gốc. |

Nạp **SalesValid** thành một Excel Table độc lập (có thể đặt tên `tblSalesValid`), **DateExceptions** thành bảng kiểm soát. Để tránh đếm lặp, không trộn hai bảng đầu ra vào một Pivot chỉ vì chúng cùng nguồn. Nếu dòng O112 được sửa từ nguồn thành ngày hợp lệ, sau Refresh nó sẽ chuyển từ ngoại lệ sang `SalesValid`; mọi số liệu kỳ bị ảnh hưởng phải được đối soát lại và báo cáo có thể cần phiên bản mới.

**Khi Power Query không phải lựa chọn khả thi:** có thể lọc `DateStatus = VALID`, sao chép sang một Table mới và dán **Values** cột `OrderDate` dưới dạng Date thật. Tuy nhiên, quy trình thủ công cần lưu nguồn, thời điểm chốt và bước làm mới, dễ bỏ sót dòng mới hơn mô hình Reference + Refresh.

## 8. Tạo PivotTable và Group theo Years, Quarters, Months

Chỉ bắt đầu sau khi **`tblSalesValid` có 10 dòng, cột `OrderDate` kiểu Date thực và không có null/text/error**.

### Thao tác trên giao diện

1. Chọn một ô của **`tblSalesValid`** → **Insert → PivotTable** → tạo trên sheet `PivotReport`.
2. Kéo **`OrderDate`** vào **Rows**, **`NetRevenueVND`** vào **Values**, xác nhận phép tổng hợp là **Sum** chứ không phải Count. Kéo `OrderID` vào Values và dùng **Count** vì giả định một dòng mỗi đơn.
3. Nhấp phải vào một giá trị **ngày** trong phần Rows → **Group...**. Trong hộp thoại Grouping, chọn đồng thời **Years**, **Quarters**, **Months**; xác nhận khoảng đầu/cuối phù hợp phạm vi dữ liệu. Tên trường nhóm có thể là `Years`, `Quarters`, `Months` tùy phiên bản.
4. Trong vùng Rows, sắp theo **Years → Quarters → Months**. Có thể thu gọn cấp năm/quý hoặc mở để xem tháng con; định dạng số tiền VND bằng **Number Format** của Value Field Settings.
5. Bật tổng phụ theo cấp cần dùng và **Grand Total** theo hợp đồng báo cáo. Không cộng lại các dòng subtotal và grand total như dữ liệu giao dịch.
6. Đối chiếu **Grand Total = 8.600.000 VND, Count OrderID = 10** với bảng kiểm soát. Đặt cạnh báo cáo một chỉ số **ngoại lệ 900.000 VND, 2 đơn**, để không gán nhãn tổng Pivot thành tổng toàn bộ nguồn thô.

### Kết quả năm–quý–tháng mong đợi

| Năm | Quý dương lịch | Tháng | Số đơn | Doanh thu thuần (VND) |
|---|---|---|---:|---:|
| **2025** | Q4 | **12/2025** | 2 | **2.000.000** |
| **Tổng 2025** | | | **2** | **2.000.000** |
| **2026** | Q1 | **01/2026** | 2 | **1.600.000** |
| 2026 | Q1 | **02/2026** | 2 | **1.600.000** |
| 2026 | Q1 | **03/2026** | 2 | **1.800.000** |
| **Tổng Q1/2026** | | | **6** | **5.000.000** |
| 2026 | Q2 | **04/2026** | 2 | **1.600.000** |
| **Tổng 2026** | | | **8** | **6.600.000** |
| **Grand Total nguồn ngày hợp lệ** | | | **10** | **8.600.000** |

**Các hàng tổng được nêu để đối chiếu, không phải một bảng fact cộng trực tiếp.** Tùy cách bố trí subtotal, PivotTable có thể hiển thị thêm dòng tổng Q4/2025 hoặc Q2/2026; không dùng việc đếm số hàng hiển thị để suy số đơn. Tính doanh thu Q1/2026 bằng **1.600.000 + 1.600.000 + 1.800.000 = 5.000.000 VND**. Tổng 2026 là **5.000.000 + 1.600.000 = 6.600.000 VND**.

### Những sai lệch hay gặp trong lúc Group

- **Chỉ nhóm theo Months:** tháng 1 của nhiều năm có thể bị gộp vào cùng một mục nếu không có tầng năm phù hợp. Hãy chọn Years cùng Months hoặc dùng YearMonth đã chuẩn hóa.
- **Sai thứ tự cấp:** đặt Months lên trước Years khiến thông điệp và cách đọc kỳ dễ nhập nhằng. Sắp theo năm → quý → tháng.
- **Sai kiểu đo lường:** Excel mặc định đếm ô text ở Values, nên `NetRevenueVND` bị Count thay vì Sum; cần chuẩn hóa kiểu tiền thành Number.
- **Pivot dựa trên Data Model/OLAP:** chức năng Group thủ công không phải lúc nào được hỗ trợ giống PivotTable nguồn bảng thường. Khi bị giới hạn, tạo **Date dimension**, `YearMonth` và `YearQuarter` trong model, không cố ép Group.

## 9. Phương án thay thế: nhóm bằng cột Year, Quarter, YearMonth

Trong một số quy trình, bạn **không nên hoặc không thể** nhấp Group trên trường ngày: nguồn dùng Data Model, cần quý tài chính, có nhiều Pivot dùng chung một nhóm kỳ, hoặc muốn công bố quy tắc nhóm trong semantic layer.

Trong `tblSalesValid`, tạo cột:

~~~excel
=YEAR([@OrderDate])
=ROUNDUP(MONTH([@OrderDate])/3,0)
=DATE(YEAR([@OrderDate]),MONTH([@OrderDate]),1)
=TEXT([@OrderDate],"yyyy-mm")
=YEAR([@OrderDate])*100+MONTH([@OrderDate])
~~~

Ví dụ năm = **2026**, quý = **1**, MonthStart = **01/03/2026** (ngày thật), nhãn YearMonth = **2026-03**, khóa sắp xếp = **202603** cho O107. Các công thức là **năm phép tính riêng cho năm cột** chứ không đặt liên tiếp năm dòng vào cùng một ô.

Trong PivotTable, kéo **Year → Quarter → YearMonth** vào Rows, hoặc dùng **MonthStart** được định dạng `mmm yyyy` trên trục thời gian. Nếu nhãn quý chỉ là `Q1`, phải đặt **Year** phía trên để hai Q1 của hai năm không bị gộp nhầm. Với Power Pivot/Power BI, có thể đặt **Sort by Column** cho YearMonth dùng khóa YearMonthSort theo thiết kế model; trong Pivot thường, MonthStart dưới dạng ngày thật giúp thứ tự thời gian dễ ổn định hơn chuỗi tháng địa phương.

**Ví dụ quý tài chính:** doanh nghiệp có năm tài chính bắt đầu tháng 4 thì 04–06 có thể là Q1 tài chính, không phải Q2 dương lịch. Hãy dùng bảng lịch tài chính đã duyệt để ánh xạ ngày vào FiscalYear, FiscalQuarter và FiscalMonth, ghi rõ quy tắc đổi năm. Cột `ROUNDUP(MONTH(...)/3,0)` **chỉ** tính quý dương lịch.

### Bảng lịch và vai trò ngày

Với báo cáo có ngày tạo đơn, ngày thanh toán và ngày giao, đừng âm thầm thay trường Pivot khi thấy nhóm không đúng. Chốt **ngày nghiệp vụ** theo KPI, ví dụ thanh toán hợp lệ theo `PaidDate`; nếu cần nhiều vai trò ngày, tạo các quan hệ/measure rõ vai trò trong mô hình dữ liệu. Cùng một đơn có thể thuộc tháng tạo đơn và tháng thanh toán khác nhau, đều hợp lý cho hai câu hỏi khác nhau.

## 10. PivotChart: trình bày đúng thứ tự kỳ và tổng số

Sau khi PivotTable đúng số liệu, chọn PivotTable → **PivotTable Analyze → PivotChart** (tên tab tùy phiên bản). Với báo cáo doanh thu theo tháng, một **biểu đồ cột theo 2025-12 → 2026-01 → 2026-02 → 2026-03 → 2026-04** là cách so sánh dễ đọc.

| Thành phần | Thiết kế đề xuất | Điều cần kiểm tra |
|---|---|---|
| **Trục ngang** | YearMonth hoặc MonthStart có cả năm | Không gom tháng 12/2025 với tháng 12/2026. |
| **Trục dọc** | Doanh thu thuần, đơn vị VND hoặc triệu VND có nhãn | Không đổi đơn vị mà quên đổi nhãn. |
| **Thứ tự** | Thời gian tăng dần | Không sắp theo alphabet của nhãn tháng ngôn ngữ tự do. |
| **Chú giải** | Khu vực nếu thật sự cần so cơ cấu; hoặc bỏ nếu chỉ một chuỗi | Tránh nhiều màu không có ý nghĩa. |
| **Bộ lọc** | Kỳ, vùng, trạng thái theo hợp đồng KPI | Slicer kết nối đúng PivotTable/PivotChart cần đồng bộ. |
| **Nguồn và trạng thái** | “Ngày hợp lệ: 10/12 đơn; ngoại lệ 2 đơn, 900.000 VND” | Không tạo ấn tượng bản báo cáo đã đủ nguồn. |

Nếu muốn biểu đồ **quý**, chọn cấp Year/Quarter hoặc nguồn tổng quý có nhãn `2025-Q4`, `2026-Q1`, `2026-Q2`. Đừng dùng riêng `Q1` vì Q1 thuộc năm nào chưa được thể hiện.

### Giữ đúng mẫu số khi phân tích tỷ trọng và AOV

Tổng tiền các tháng có thể cộng thành 8.600.000 VND, nhưng **AOV = tổng doanh thu / số đơn** ở cùng cấp, không cộng AOV từng tháng. Chẳng hạn Q1/2026 có 5.000.000 VND và 6 đơn, nên AOV Q1 ≈ **833.333,33 VND/đơn**. Trong Excel Pivot thường có thể đặt cột tính riêng từ tổng doanh thu và số đơn, hoặc dùng measure trong Data Model; tránh lấy **Average of Revenue** trên fact dòng hàng nếu grain không phải một dòng/đơn.

Slicer chỉ thay đổi **phạm vi phân tích**, không phải điều kiện chất lượng ngày. Bộ lọc vùng Bắc phải làm thay đổi tổng tiền đúng theo tập đơn Bắc có ngày hợp lệ, còn **bảng ngoại lệ** vẫn cần cho biết phạm vi nguồn nào chưa được bao phủ; nếu không, người dùng có thể hiểu tổng sau lọc là tổng toàn bộ nguồn của vùng.

## 11. Làm mới dữ liệu, ngày đến muộn và các vấn đề hệ thống

### 11.1. Refresh không tự bảo đảm đúng

Một luồng cập nhật nên tách:

~~~mermaid
flowchart TD
    A["Nguồn đơn hàng ngày hỗn hợp"] --> B["Kiểm tra kiểu / locale / phạm vi"]
    B --> C["Chuẩn hóa OrderDate"]
    C --> D{"Ngày hợp lệ?"}
    D -->|Có| E["SalesValid: Date thật"]
    D -->|Không| F["DateExceptions: giữ dữ liệu gốc"]
    E --> G["Refresh PivotTable và PivotChart"]
    E --> H["Đối soát nhóm năm / quý / tháng"]
    F --> H
    G --> H
    H --> I{"Đạt chính sách chất lượng?"}
    I -->|Có| J["Công bố có as-of, phiên bản, phạm vi"]
    I -->|Không| K["Báo tạm tính / chặn phát hành và xử lý ngoại lệ"]
~~~

Nếu nguồn thêm một dòng mới vào `tblRawSales`, cần **Refresh Power Query** để cập nhật `SalesValid` và `DateExceptions`, rồi **Refresh PivotTable/PivotChart** hoặc dùng Refresh All theo thứ tự kiểm soát. Nếu giao diện không đổi sau Refresh, xác nhận nguồn Table đã mở rộng, query đã chạy thành công, Pivot dùng đúng bảng/query chứ không phải vùng cố định A1:D13, và cache có dữ liệu mới.

### 11.2. Excel có hệ ngày 1900 và 1904

Các workbook có thể sử dụng **1900 Date System** hoặc **1904 Date System**. Cùng một số seri có thể biểu thị ngày khác nhau tùy hệ, chênh **1.462 ngày** giữa hai hệ cho các ngày hiện đại. Khi sao chép hoặc nhập số seri từ workbook khác, **không chỉ format thành Date rồi tin ngay**. Kiểm tra hệ ngày trong tùy chọn workbook, so sánh một vài đơn có ngày gốc đáng tin cậy và ghi nhận quy tắc chuyển đổi. Bài học không dùng ngày quanh đầu năm 1900, nơi còn có những đặc thù lịch sử trong Excel.

### 11.3. Timestamp và múi giờ

Nếu nguồn chứa timestamp UTC, ví dụ `2026-03-31 18:30:00Z`, khi đổi sang giờ Việt Nam (UTC+7) nó thành **01/04/2026 01:30**, nên thuộc **tháng 4** nếu báo cáo dùng ngày kinh doanh Việt Nam. Nếu cắt `DATE` trực tiếp từ chuỗi UTC, đơn bị đưa nhầm sang **tháng 3**. Quy tắc đúng: chuyển về timezone nghiệp vụ **trước** khi lấy ngày và tính năm/quý/tháng. Công thức chỉ xử lý ngày ở mục 5 **không được dùng thay bước chuyển timezone này**.

### 11.4. Bản đã chốt khác dữ liệu hiện tại

Giao dịch đến muộn hoặc chỉnh sửa ngày giao dịch có thể chuyển một khoản từ tháng này sang tháng khác. Với báo cáo quản trị đã chốt, cần lưu `data_as_of`, trạng thái `provisional/final`, phiên bản KPI và chính sách công bố lại. Dashboard Excel, bản in, Power BI, Tableau hoặc Looker chỉ nên so sánh khi cùng phạm vi và quy tắc nghiệp vụ.

## 12. Troubleshooting: không Group được hoặc Group ra kết quả bất thường

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra / cách giải quyết |
|---|---|---|
| Excel báo **Cannot group that selection** | Cột nguồn còn text, null, `""`, lỗi, ngày không hợp lệ | Kiểm tra `ISNUMBER`/`DateStatus` từng dòng; chỉ tạo Pivot trên `SalesValid`. |
| Có cả “03/01/2026” và một mục ngày khác trông giống hệt | Một giá trị là text, một giá trị là Date | Kiểm tra kiểu và chuẩn hóa ở nguồn trước khi Refresh. |
| Ngày `03/04/2026` rơi vào tháng 3 | Máy/connector dùng MDY thay vì DMY | Parse với locale/Format **dd/MM/yyyy** được duyệt; đối chiếu ngày dễ mơ hồ. |
| `30/02/2026` bị đẩy sang tháng 3 | Dùng `DATE` nhưng không kiểm tra ngược | So `YEAR/MONTH/DAY`, đưa dòng sai vào `DateExceptions`. |
| Các tháng cùng tên bị gộp giữa năm | Nhóm theo Months mà thiếu năm | Group **Years + Quarters + Months** hoặc dùng `YearMonth`. |
| Biểu đồ xếp tháng sai thứ tự | Nhãn text thiếu khóa thời gian | Dùng `MonthStart` kiểu Date hoặc khóa `Year*100+Month`. |
| Doanh thu hiển thị **Count** thay vì **Sum** | Cột tiền bị nhập text hoặc Value Field Settings sai | Chuyển tiền sang Number, đặt Sum, đối soát nguồn. |
| Pivot không có chức năng Group thông thường | Pivot từ Data Model/OLAP hoặc giới hạn nguồn | Dùng Date dimension/cột Year, Quarter, YearMonth trong model. |
| Refresh xong vẫn thiếu tháng mới | Vùng nguồn cố định, query chưa refresh, cache/slicer cũ | Kiểm tra Excel Table, trạng thái query, Refresh All và nguồn Pivot. |
| Tổng Pivot 8,6 triệu khác tổng nguồn 9,5 triệu | Hai dòng thiếu/không hợp lệ ngày bị cách ly | Đưa chỉ số ngoại lệ 900 nghìn, không tự sửa Pivot cho “khớp” giả. |
| Nhóm ngày khác giữa hai workbook | Locale, hệ 1900/1904, vai trò ngày, timezone khác | Kiểm tra hợp đồng trường và phiên bản dữ liệu, đối chiếu ngày gốc. |
| Nhiều dòng của cùng một đơn gây đếm quá số đơn | Fact có grain dòng hàng, không phải dòng đơn | Dùng khóa đơn phân biệt hoặc model chính xác, không `Count(order_id)` ngây thơ. |

Một chuỗi chẩn đoán hiệu quả là: **đúng trường ngày? → đúng kiểu Date? → đúng locale/timezone? → còn null/error? → dùng đúng nguồn Pivot? → đúng cấp năm/quý/tháng? → đúng grain, KPI và as-of?**. Sửa lỗi tận nguồn trước khi chỉnh hình thức biểu đồ.

## 13. Kiểm thử chéo và tiêu chí nghiệm thu

Đừng chỉ kiểm tra “bấm Group thành công”. Hãy có một bộ test có **dữ liệu đầu vào và kết quả mong đợi**:

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | O101: text DMY `25/12/2025` | Ngày thật 25/12/2025, thuộc **2025 Q4, 2025-12**. |
| T02 | O102: `DATE(2025,12,31)` | `ISNUMBER` đúng, giữ ngày 31/12/2025, không bị đổi kỳ. |
| T03 | O103: `03/01/2026` | Thuộc **03/01/2026**, không phải 01/03/2026. |
| T04 | O107: text ISO `2026-03-05` | Thuộc **2026 Q1, 2026-03**. |
| T05 | O109: text DMY `03/04/2026` | Thuộc **2026 Q2, 2026-04**. |
| T06 | O111: ô ngày trống | **MISSING_DATE**, 300.000 VND vào bảng ngoại lệ. |
| T07 | O112: `30/02/2026` | **INVALID_DATE**, 600.000 VND vào bảng ngoại lệ; không tự cuộn tháng. |
| T08 | Tổng từ `SalesValid` | **10 đơn, 8.600.000 VND**. |
| T09 | Tổng từ `DateExceptions` | **2 đơn, 900.000 VND**. |
| T10 | Tổng `SalesValid + DateExceptions` | **12 đơn, 9.500.000 VND**, khớp nguồn. |
| T11 | Group theo năm/quý/tháng | **2025 Q4 = 2 triệu; 2026 Q1 = 5 triệu; 2026 Q2 = 1,6 triệu**. |
| T12 | PivotChart tháng | Đủ năm mốc 2025-12 → 2026-04, theo thứ tự thời gian. |
| T13 | Thêm một đơn PAID ngày **02/05/2026**, 200.000 VND (kịch bản riêng) | Sau Refresh `SalesValid` có **11 đơn, 8.800.000 VND** và có tháng 05/2026; ngoại lệ vẫn 900.000 nếu không đổi dòng khác. |
| T14 | Nhận timestamp UTC `2026-03-31 18:30Z` | Sau đổi UTC+7, ngày nghiệp vụ **01/04/2026**, không phải 31/03. |
| T15 | Dùng Pivot dựa trên Data Model không Group được | Vẫn tạo được kết quả theo `Year/Quarter/YearMonth` từ dimension hoặc cột đã duyệt. |

**T13 là kịch bản bổ sung sau dữ liệu gốc**, không cộng dồn vào các bảng đáp án gốc trừ khi câu hỏi yêu cầu. Với ví dụ nguồn 12 đơn, **bảng Pivot đúng chỉ bao gồm 10 đơn ngày hợp lệ**. Các tỷ lệ chất lượng phải sử dụng mẫu số 12 dòng nguồn, không chỉ 10 dòng đã lọc.

Khi nghiệm thu báo cáo, lưu: bản dữ liệu, quy tắc DMY/ISO, timezone, hệ ngày Excel, phiên bản công thức/query, số dòng ngoại lệ, người duyệt và ảnh/table đối soát. Nếu số liệu không thể tái hiện sau Refresh, chưa nên xem đó là báo cáo chính thức.

## 14. Bài tập thực hành

Dùng đúng dữ liệu **12 đơn** ở mục 3. Các ngày dạng text tuân thủ DMY hoặc ISO như đã nêu; không tự thêm đơn hoặc sửa hai dòng ngoại lệ nếu đề không yêu cầu.

**Yêu cầu:**

1. Phân loại 12 giá trị ngày gốc thành **Date thật**, **text hợp lệ**, **thiếu ngày**, **ngày không hợp lệ**. Tổng mỗi loại bao nhiêu?
2. Tại sao đổi format cột A thành Date chưa đủ? Giải thích riêng trường hợp `03/04/2026` và `30/02/2026`.
3. Viết công thức hoặc mô tả bước Power Query để tạo `OrderDate` thực và `DateStatus`. Tại sao cần kiểm tra ngược các thành phần sau `DATE`?
4. Sau khi tách `SalesValid`, lập bảng doanh thu/số đơn theo **2025 Q4, 2026 Q1, 2026 Q2** và đối soát tổng.
5. Tính doanh thu từng tháng **12/2025, 01/2026, 02/2026, 03/2026, 04/2026** và xác định tháng có doanh thu cao thứ hai (nếu có đồng hạng, ghi đủ).
6. Nêu các thao tác Group trong PivotTable và một trường hợp cần dùng cột `YearMonth` thay vì Group trực tiếp.
7. Nếu chỉ nhóm theo Month = 1, vấn đề gì xảy ra khi có thêm dữ liệu **01/2025**? Đưa cách sửa.
8. Một người báo tổng Pivot 8,6 triệu là tổng doanh thu của **12 đơn**. Đề xuất câu ghi chú đúng kèm tỷ lệ bao phủ và giá trị ngoại lệ.
9. Dữ liệu mới bổ sung một đơn PAID **02/05/2026**, 200.000 VND. Dự đoán số đơn/doanh thu `SalesValid` sau Refresh và khoản ngoại lệ còn lại.
10. Nếu nguồn chứa timestamp UTC sát nửa đêm, vì sao phải chuyển múi giờ trước khi tính quý/tháng?

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | **4 Date thật** (O102, O104, O106, O108); **6 text hợp lệ** (O101, O103, O105, O107, O109, O110); **1 thiếu** (O111); **1 sai ngày** (O112). |
| 2 | Format chỉ đổi cách hiển thị, không đổi chuỗi thành date đáng tin. `03/04/2026` theo DMY là 3/4, có thể bị hiểu thành 4/3 theo MDY; `30/02/2026` không tồn tại. |
| 3 | Tách DMY/ISO theo định dạng rõ, tạo Date, so `YEAR/MONTH/DAY` với số đầu vào; dùng `DateStatus` để giữ lỗi. Kiểm tra ngược ngăn `DATE` tự chuyển 30/02 sang tháng 3. |
| 4 | **2025 Q4: 2 đơn / 2.000.000 VND**; **2026 Q1: 6 đơn / 5.000.000**; **2026 Q2: 2 đơn / 1.600.000**. Tổng **10 đơn / 8.600.000**. |
| 5 | **12/2025: 2.000.000**; **01/2026: 1.600.000**; **02/2026: 1.600.000**; **03/2026: 1.800.000**; **04/2026: 1.600.000**. Tháng cao thứ hai là **03/2026 với 1.800.000**. |
| 6 | Pivot nguồn `SalesValid` → Rows `OrderDate` → Group → **Years + Quarters + Months**; Values Sum doanh thu/Count đơn. Nếu Pivot dựa trên Data Model không hỗ trợ Group trực tiếp, dùng cột/dimension lịch. |
| 7 | Tháng 1 của hai năm có thể bị gộp; thêm **Year** vào cấp trên hoặc dùng `yyyy-mm` / `MonthStart`. |
| 8 | Ghi **“Doanh thu theo ngày hợp lệ: 8.600.000 VND, 10/12 đơn (83,33%); ngoại lệ ngày: 900.000 VND, 2 đơn; mức bao phủ theo doanh thu 90,53%”**. Không gọi là toàn bộ nguồn. |
| 9 | Sau thêm một đơn hợp lệ: **11 đơn, 8.800.000 VND**; ngoại lệ vẫn **2 đơn, 900.000 VND** nếu không thay nguồn cũ. |
| 10 | Một timestamp UTC cuối tháng có thể là ngày đầu tháng mới theo giờ Việt Nam; đổi timezone rồi lấy ngày mới gán đúng tháng/quý nghiệp vụ. |

## 15. Ghi nhớ

**Nhóm ngày chính xác bắt đầu từ kiểu Date thật và hợp đồng ngày nghiệp vụ**, không bắt đầu bằng nút Group. Cần nhận diện text/serial, parse DMY và ISO có kiểm soát, chặn ngày bất khả thi, tách bản ghi thiếu ngày, rồi đối soát toàn bộ nguồn trước khi tạo PivotTable trên tập `VALID`. Khi nhóm, hãy giữ đủ cấp **năm → quý → tháng** hoặc dùng `YearMonth`/bảng lịch để tránh lẫn kỳ giữa các năm. PivotChart phải phản ánh cùng ngày, KPI, trạng thái chốt và phạm vi; báo cáo chỉ có giá trị quản trị khi tổng tiền **cùng các ngoại lệ và độ bao phủ** đều được trình bày minh bạch. Cách làm này cũng tạo nền dữ liệu thống nhất cho báo cáo trong Excel, Power BI, Tableau và Looker.
