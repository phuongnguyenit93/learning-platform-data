# Chuyển ngày dạng văn bản và chốt kỳ bằng DATE, EOMONTH và NETWORKDAYS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện một ô Excel chứa **ngày thật** khác với ô chứa **chuỗi nhìn giống ngày**; giải thích vì sao định dạng hiển thị không tự chuyển kiểu dữ liệu.
2. Dùng `DATE` kết hợp việc tách thành phần ngày/tháng/năm để chuyển văn bản có **định dạng đã xác nhận** thành giá trị ngày, đồng thời phát hiện ngày không hợp lệ và tình huống nhập nhằng vùng.
3. Dùng `DATE` và `EOMONTH` để xác định **ngày đầu tháng**, **ngày cuối tháng**, **đầu kỳ tiếp theo** và thiết lập điều kiện lọc kỳ an toàn cả khi dữ liệu có giờ.
4. Dùng `NETWORKDAYS` để đếm ngày làm việc theo lịch nghỉ; phân biệt **ngày lịch**, **ngày làm việc**, **ngày chốt dữ liệu** và **hạn hoàn thành báo cáo**.
5. Thiết kế phép đối soát và bảng tính hỗ trợ quy trình chốt số liệu BI, tránh đưa những giao dịch sai định dạng hoặc chưa xác minh vào KPI.

## 1. Vì sao ngày tháng ảnh hưởng trực tiếp đến báo cáo BI?

Trong **BUSINESS_INTELLIGENCE**, báo cáo kinh doanh phải chuẩn hóa chỉ số, mô hình dữ liệu, bảng tính và dashboard, đồng thời kiểm tra tính chính xác và lịch làm mới. **Ngày tháng** là điều kiện cốt lõi để trả lời:

- Giao dịch thuộc tháng nào, khi nào phải ghi vào kỳ báo cáo?
- Báo cáo tính đến **ngày phát sinh**, **ngày hạch toán** hay **ngày nạp dữ liệu**?
- Chốt kỳ cuối tháng vào ngày lịch nào; nếu cuối tháng rơi vào cuối tuần thì xử lý ra sao?
- Đội báo cáo còn bao nhiêu **ngày làm việc** để hoàn thành đối soát?
- Vì sao số trên Excel khác Power BI, Tableau hoặc Looker sau khi lọc theo tháng?

Một chuỗi `"30/11/2026"` có thể chỉ là văn bản trong một hệ thống xuất dữ liệu. Nếu Excel không nhận nó là ngày, các phép so sánh thời gian, `EOMONTH`, PivotTable và bộ lọc thời gian có thể sai hoặc không hoạt động như mong đợi. Ngược lại, nếu tự chuyển `"11/12/2026"` theo định dạng tháng/ngày của máy thay vì ngày/tháng của nguồn, giao dịch có thể bị đưa nhầm sang kỳ khác mà không báo lỗi.

**Nguyên tắc:** xác nhận **ý nghĩa nghiệp vụ**, **định dạng văn bản đầu vào** và **múi giờ** trước; chuyển thành ngày Excel có kiểm tra; rồi mới tính mốc kỳ và số ngày làm việc.

## 2. Ngày thật trong Excel khác văn bản ngày thế nào?

Excel lưu đa số ngày hợp lệ bằng **số sê-ri (serial number)**; phần nguyên biểu thị ngày, còn phần thập phân có thể biểu thị **thời gian trong ngày**. Cách hiển thị như `dd/mm/yyyy` chỉ là **number format** của ô.

| Nội dung ô | Bản chất có thể có | Hệ quả khi tính |
|---|---|---|
| `02/11/2026` được Excel nhận diện là ngày | Giá trị số ngày, được hiển thị dưới dạng ngày | Có thể dùng `EOMONTH`, `YEAR`, `MONTH`, so sánh ngày |
| `'02/11/2026` nhập với dấu nháy đơn ở đầu | Chuỗi văn bản | Không được giả định hàm ngày sẽ hiểu đúng |
| `2026-11-02` từ CSV | Có thể là chuỗi hoặc giá trị ngày, tùy cách nhập | Phải kiểm tra kiểu dữ liệu sau khi tải |
| `02/11/2026 18:30` là ngày-giờ thật | Số ngày có phần thập phân | Phải lưu ý điều kiện **cuối kỳ có giờ** |
| `31/11/2026` | Ngày không tồn tại | Cần phát hiện, không tự đổi sang tháng 12 |

Kiểm tra cơ bản:

~~~excel
=ISNUMBER(B2)
=ISTEXT(B2)
~~~

- `ISNUMBER(B2)` thường trả `TRUE` nếu ô chứa ngày thật, vì ngày là số. Tuy nhiên, `TRUE` cũng có thể chỉ là **một số thông thường**, nên cần kiểm tra cột và nguồn trước khi diễn giải số đó là ngày.
- `ISTEXT(B2)` trả `TRUE` nếu ô là văn bản, kể cả khi nội dung trông như một ngày.
- Đổi định dạng ô từ **Text** sang **Date** không bảo đảm chuyển dữ liệu văn bản hiện có thành ngày thật. Cần thao tác chuyển kiểu, rồi kiểm tra lại.

Nếu thấy `#####` ở ô ngày, nguyên nhân có thể là cột quá hẹp hoặc giá trị ngày/giờ không biểu diễn được theo định dạng; **không kết luận dữ liệu bị mất** chỉ từ dấu này. Khi nhập từ các workbook có hệ ngày **1900/1904** khác nhau, cũng cần kiểm tra dịch chuyển ngày và chính sách chuyển đổi của file.

## 3. Chuyển văn bản thành ngày bằng DATE

### 3.1. Cấu trúc và khả năng của DATE

~~~excel
=DATE(year,month,day)
~~~

`DATE` tạo một **giá trị ngày** từ ba thành phần năm, tháng, ngày. Ví dụ:

~~~excel
=DATE(2026,11,2)
~~~

Khi định dạng ô đầu ra là `dd/mm/yyyy`, kết quả hiển thị **02/11/2026**. Nếu ô xuất hiện dưới dạng số, hãy định dạng hiển thị ngày; giá trị nền tảng đã là ngày.

**Cảnh báo quan trọng:** `DATE` có thể **chuẩn hóa các thành phần vượt phạm vi**, thay vì báo lỗi như người học thường kỳ vọng. Ví dụ `DATE(2026,11,31)` cho **01/12/2026** vì tháng 11 không có ngày 31. Hành vi hữu ích khi tính toán dịch tháng nhưng **không phải phép kiểm tra ngày nguồn hợp lệ**.

### 3.2. Đừng dùng DATEVALUE theo cảm tính với ngày nhập nhằng

`DATEVALUE(text)` có thể chuyển văn bản thành ngày khi nội dung được nhận theo thiết lập ngôn ngữ/vùng của Excel. Ví dụ:

~~~excel
=DATEVALUE(B2)
~~~

Tuy nhiên, `11/12/2026` có thể được hiểu là **11/12** (ngày 11 tháng 12) hoặc **12/11** (ngày 12 tháng 11), tùy quy ước nguồn và máy. Vì vậy:

1. Hỏi hoặc kiểm tra **hợp đồng dữ liệu nguồn**: `dd/mm/yyyy`, `mm/dd/yyyy`, hay `yyyy-mm-dd`?
2. Không dựa vào việc “Excel đã không báo lỗi” để kết luận ngày được hiểu đúng.
3. Khi nhập CSV, ưu tiên **Power Query → Change Type Using Locale** với kiểu Date và locale phù hợp, hoặc tách thành phần để xây bằng `DATE`.
4. Chốt quy tắc nhất quán trước khi nối dữ liệu nhiều hệ thống.

Không tự đoán định dạng dựa vào vài dòng: những chuỗi có ngày và tháng đều ≤ 12 thường **không đủ thông tin để nhận biết** quy ước.

### 3.3. Tách ngày/tháng/năm của chuỗi dd/mm/yyyy

Giả sử ô `B2` chắc chắn chứa **văn bản** theo mẫu `dd/mm/yyyy` (đúng 10 ký tự, ngày và tháng có hai chữ số), sau khi loại khoảng trắng thừa. Các thành phần:

~~~excel
=VALUE(LEFT(TRIM(B2),2))       // ngày
=VALUE(MID(TRIM(B2),4,2))      // tháng
=VALUE(RIGHT(TRIM(B2),4))      // năm
~~~

Các đoạn `// ngày`, `// tháng`... là **chú giải trong tài liệu**, không thuộc cú pháp Excel; khi nhập vào ô chỉ nhập biểu thức bắt đầu từ dấu `=`.

Hàm `DATE` kết hợp các thành phần:

~~~excel
=DATE(VALUE(RIGHT(TRIM(B2),4)),
      VALUE(MID(TRIM(B2),4,2)),
      VALUE(LEFT(TRIM(B2),2)))
~~~

Đây mới là **bước tạo ngày**, chưa đủ để xác minh tính hợp lệ. Dòng `31/11/2026` sẽ bị tự chuyển sang **01/12/2026** nếu không so ngược kết quả với ba thành phần nguồn.

### 3.4. Công thức chuyển có kiểm tra hợp lệ

Với Excel hỗ trợ `LET` (Microsoft 365 và các phiên bản Excel mới có hàm này), có thể dùng công thức sau trong **D2** và sao chép xuống. Kết quả là **ngày thật** nếu đầu vào hợp lệ, hoặc **chuỗi rỗng** nếu sai; tuyệt đối không dùng chuỗi rỗng ấy như một ngày thành công.

~~~excel
=IFERROR(
    LET(
        t,TRIM(B2),
        d,VALUE(LEFT(t,2)),
        m,VALUE(MID(t,4,2)),
        y,VALUE(RIGHT(t,4)),
        v,DATE(y,m,d),
        IF(
            AND(
                LEN(t)=10,
                MID(t,3,1)="/",
                MID(t,6,1)="/",
                DAY(v)=d,
                MONTH(v)=m,
                YEAR(v)=y
            ),
            v,
            ""
        )
    ),
    ""
)
~~~

Công thức **kiểm tra chiều dài, ký tự phân cách và ngày được DATE tạo ra có trùng ngày/tháng/năm nguồn**. Ví dụ `31/11/2026` không qua kiểm tra vì `DATE` trả ngày 01/12, không khớp `d=31` và `m=11`. Đầu vào không phải số hoặc thiếu thành phần cũng trả chuỗi rỗng nhờ `IFERROR`. `TRIM` bỏ khoảng trắng thông thường ở đầu/cuối; nếu nguồn có khoảng trắng không ngắt hoặc ký tự vô hình, cần thêm bước làm sạch và kiểm chứng.

Tạo cột **E2** để **không che giấu lỗi**:

~~~excel
=IF(ISNUMBER(D2),"OK","CHECK_DATE")
~~~

Với dữ liệu nhập đúng dạng văn bản, cột D là kết quả chuẩn hóa và E ghi rõ trường hợp cần xác minh. Định dạng D là Date. Khi triển khai thật, một bảng ngoại lệ nên giữ **mã nguồn, văn bản gốc, lý do lỗi, người kiểm tra và thời điểm xử lý**.

Nếu phiên bản Excel không có `LET`, có thể dùng các cột phụ để lấy ngày/tháng/năm bằng `LEFT`, `MID`, `RIGHT`, tạo ngày bằng `DATE`, rồi kiểm tra `DAY`, `MONTH`, `YEAR` của kết quả trước khi cho phép đưa vào báo cáo. **Không bỏ bước so ngược** chỉ để rút ngắn công thức.

**Thiết lập vùng:** một số máy dùng dấu chấm phẩy `;` thay cho dấu phẩy `,` để phân tách tham số. Công thức mẫu ở đây dùng dấu phẩy; nếu Excel báo lỗi cú pháp, điều chỉnh **dấu phân cách tham số** phù hợp, không tự đảo ngày/tháng của nguồn.

### 3.5. Khi nguồn dùng yyyy-mm-dd

Với chuỗi chuẩn `2026-11-02` có đúng cấu trúc `yyyy-mm-dd`, công thức tách:

~~~excel
=DATE(VALUE(LEFT(B2,4)),
      VALUE(MID(B2,6,2)),
      VALUE(RIGHT(B2,2)))
~~~

Vẫn cần kiểm tra chữ số, dấu `-`, chiều dài và việc `YEAR`/`MONTH`/`DAY` có khớp văn bản nguồn, vì `DATE` tự chuẩn hóa số vượt giới hạn. Với nguồn là **datetime kèm múi giờ**, chỉ tách 10 ký tự đầu mà bỏ giờ/múi giờ có thể đưa sự kiện về **sai ngày nghiệp vụ**; phải chuẩn hóa timestamp và múi giờ báo cáo trước.

## 4. Dữ liệu xuyên suốt: chốt doanh thu tháng 11/2026

Giả sử nhóm BI nhận tệp giao dịch theo ngày hạch toán từ một hệ thống bán hàng. Các chuỗi `date_text` đều được **quy định là dd/mm/yyyy**, không có phần giờ. Doanh thu thuần dòng đã phản ánh giảm giá/hoàn theo chính sách giả định; không có dòng bị trùng mã. Đơn vị tiền **VND**. Đây là **dữ liệu giả định để học**, không phải giao dịch thực.

| Hàng Excel | Mã giao dịch (A) | date_text (B) | net_revenue_vnd (C) | Ghi chú |
|---|---|---|---:|---|
| 2 | TX01 | `02/11/2026` | 1.200.000 | Hợp lệ |
| 3 | TX02 | `06/11/2026` | 800.000 | Hợp lệ |
| 4 | TX03 | `20/11/2026` | 500.000 | Có thể là ngày nghỉ nội bộ, **vẫn là ngày giao dịch hợp lệ** |
| 5 | TX04 | `30/11/2026` | 1.500.000 | Ngày cuối tháng 11 |
| 6 | TX05 | `01/12/2026` | 600.000 | Thuộc tháng 12 |
| 7 | TX06 | `31/11/2026` | 900.000 | **Không tồn tại ngày 31/11** |
| 8 | TX07 | `11/12/2026` | 700.000 | Ngày 11 tháng 12 theo hợp đồng nguồn; nhập nhằng nếu đoán định dạng |

Sau khi dùng công thức D2 và E2 của mục 3:

| Giao dịch | D: ngày được công nhận | E: trạng thái |
|---|---|---|
| TX01 | 02/11/2026 | **OK** |
| TX02 | 06/11/2026 | **OK** |
| TX03 | 20/11/2026 | **OK** |
| TX04 | 30/11/2026 | **OK** |
| TX05 | 01/12/2026 | **OK** |
| TX06 | *(rỗng)* | **CHECK_DATE** |
| TX07 | 11/12/2026 | **OK** |

**Không tự sửa TX06 thành 01/12/2026** chỉ vì `DATE` có thể chuyển như vậy. Cần đối chiếu nguồn để tìm ngày đúng hoặc ghi nhận chưa xác minh. **Không loại TX03 vì đó là ngày nghỉ nội bộ**: ngày làm việc dùng cho SLA không đồng nghĩa ngày được phép ghi nhận giao dịch.

### 4.1. Định nghĩa kỳ bằng DATE và EOMONTH

`EOMONTH(start_date,months)` trả về **ngày cuối cùng của tháng**, tính từ tháng chứa `start_date` rồi dịch `months` tháng. Thường dùng:

~~~excel
=DATE(2026,11,1)             // ngày đầu tháng 11/2026
=EOMONTH(DATE(2026,11,1),0)  // 30/11/2026
=EOMONTH(DATE(2026,11,1),-1) // 31/10/2026
=EOMONTH(DATE(2026,11,1),1)  // 31/12/2026
~~~

Từ một ngày bất kỳ thuộc tháng báo cáo, ví dụ `J2 = DATE(2026,11,15)`:

~~~excel
=DATE(YEAR(J2),MONTH(J2),1) // 01/11/2026: ngày đầu tháng
=EOMONTH(J2,-1)+1           // 01/11/2026: cách tương đương
=EOMONTH(J2,0)              // 30/11/2026: ngày cuối tháng
=EOMONTH(J2,0)+1            // 01/12/2026: ngày đầu tháng tiếp theo
~~~

**Lưu ý:** các biểu thức kết quả là **giá trị ngày**, không phải văn bản `"30/11/2026"`. Định dạng ô mới quyết định cách chúng hiển thị.

Nên tạo một vùng điều khiển:

| Ô | Vai trò | Công thức | Kết quả hiển thị |
|---|---|---|---|
| **J2** | Ngày tham chiếu của tháng báo cáo | `=DATE(2026,11,15)` | 15/11/2026 |
| **J3** | Đầu kỳ | `=DATE(YEAR(J2),MONTH(J2),1)` | **01/11/2026** |
| **J4** | Cuối kỳ theo lịch | `=EOMONTH(J2,0)` | **30/11/2026** |
| **J5** | Đầu kỳ tiếp theo | `=J4+1` | **01/12/2026** |

Việc dùng **một ô tham chiếu** giúp người vận hành chuyển từ tháng 11 sang tháng 12 mà không phải sửa mọi công thức lọc. Khi cần chốt theo **quý hoặc năm tài chính**, phải xác định kỳ theo lịch doanh nghiệp, không mặc nhiên thay bằng tháng dương lịch.

### 4.2. SUMIFS và COUNTIFS theo kỳ đã chuẩn hóa

Vì cột D đã là ngày hợp lệ (hoặc rỗng khi lỗi) và E có trạng thái, hãy tính doanh thu tháng 11 bằng:

~~~excel
=SUMIFS($C$2:$C$8,
        $D$2:$D$8,">="&$J$3,
        $D$2:$D$8,"<"&$J$5,
        $E$2:$E$8,"OK")
~~~

Đếm số giao dịch hợp lệ của tháng:

~~~excel
=COUNTIFS($D$2:$D$8,">="&$J$3,
          $D$2:$D$8,"<"&$J$5,
          $E$2:$E$8,"OK")
~~~

**Kết quả:** tháng 11 có **4 giao dịch**, doanh thu **1.200.000 + 800.000 + 500.000 + 1.500.000 = 4.000.000 VND**. TX05 và TX07 thuộc tháng 12; TX06 chưa xác minh nên **không được đưa ngầm vào bất kỳ kỳ nào**.

Lý do dùng điều kiện **từ đầu kỳ (bao gồm) đến đầu kỳ tiếp theo (không bao gồm)** thay vì `<= ngày cuối tháng`:

~~~text
Đúng cho cả ngày-giờ:
    event_datetime >= 01/11/2026 00:00
AND event_datetime <  01/12/2026 00:00

Có thể bỏ sót nếu dữ liệu có giờ:
    event_datetime <= 30/11/2026 00:00
~~~

Ví dụ một giao dịch **30/11/2026 lúc 18:30** là ngày cuối kỳ nhưng lớn hơn giá trị ngày **30/11/2026 00:00**. Do đó, điều kiện `<=EOMONTH(...)` có thể loại sai giao dịch khi cột chứa timestamp. Điều kiện nửa mở `[đầu kỳ, đầu kỳ tiếp theo)` an toàn hơn.

Nếu dữ liệu được định nghĩa theo **múi giờ địa phương**, hãy chuẩn hóa từ timestamp nguồn trước khi đặt ranh giới; một timestamp UTC gần nửa đêm có thể thuộc ngày khác trong Asia/Ho_Chi_Minh.

### 4.3. DATE và EOMONTH không tự “chốt” hệ thống

Hai hàm trên chỉ tính **mốc thời gian**. Việc báo cáo “đã chốt” hay chưa còn phụ thuộc:

- Nguồn đã gửi đủ giao dịch và các điều chỉnh liên quan chưa?
- Có đối soát doanh thu giữa nguồn và bảng phân tích không?
- Dữ liệu đến muộn sau ngày chốt được tính lại kỳ cũ hay hạch toán kỳ mới?
- Ai phê duyệt kỳ đã hoàn chỉnh?
- Bản công bố và lần refresh có mã phiên bản để tra cứu không?

Không đặt nhãn **FINAL** cho báo cáo chỉ vì `TODAY()` lớn hơn `EOMONTH`. Nhóm BI cần giữ riêng **ngày cuối kỳ nghiệp vụ**, **hạn vận hành**, **data cutoff**, **lần tải thành công** và **trạng thái xác nhận**.

## 5. NETWORKDAYS: đếm số ngày làm việc thực sự

### 5.1. Cú pháp và điều kiện đếm

~~~excel
=NETWORKDAYS(start_date,end_date,[holidays])
~~~

`NETWORKDAYS` đếm **số ngày làm việc trong khoảng bao gồm cả ngày bắt đầu và ngày kết thúc**, mặc định coi **thứ Bảy và Chủ nhật là cuối tuần**. Danh sách `holidays` là các **ngày nghỉ bổ sung** cần loại khỏi lịch làm việc.

Ví dụ **không có nghỉ bổ sung**:

~~~excel
=NETWORKDAYS(DATE(2026,11,2),DATE(2026,11,6))
~~~

Tháng 11/2026 có **02/11 là thứ Hai** và **06/11 là thứ Sáu**. Kết quả **5 ngày làm việc**, vì hàm tính **cả thứ Hai và thứ Sáu**.

### 5.2. Tạo danh sách ngày nghỉ là ngày Excel thật

Giả sử doanh nghiệp có **ngày nghỉ nội bộ 20/11/2026**, không phải một giả định về ngày nghỉ lễ bắt buộc của mọi doanh nghiệp. Đặt tại ô `L2`:

~~~excel
=DATE(2026,11,20)
~~~

Định dạng L2 là ngày; khi dùng trên bảng tính, có thể đặt tên vùng **`HolidayDates`** hoặc sử dụng `$L$2:$L$2`. **Không nhập văn bản `"20/11/2026"` rồi mặc nhiên tin rằng NETWORKDAYS đã loại được ngày đó**.

~~~excel
=NETWORKDAYS(DATE(2026,11,1),DATE(2026,11,30))
// 21 ngày thứ Hai đến thứ Sáu trong cả tháng 11/2026

=NETWORKDAYS(DATE(2026,11,1),DATE(2026,11,30),$L$2:$L$2)
// 20 ngày làm việc vì loại thêm ngày nghỉ nội bộ 20/11

=NETWORKDAYS(DATE(2026,11,20),DATE(2026,11,30),$L$2:$L$2)
// 6 ngày làm việc: 23–27/11 và 30/11
~~~

Các dòng `//` chỉ là lời giải thích, không phải công thức để nhập vào ô. Ngày nghỉ trùng cuối tuần không bị trừ thành hai ngày; `NETWORKDAYS` đếm các ngày còn lại theo lịch làm việc đã định.

### 5.3. Dùng cho chốt kỳ và thời hạn báo cáo

Giả sử **tháng 11/2026 kết thúc theo lịch ngày 30/11** và quy trình yêu cầu **hoàn thành đối soát vào cuối ngày làm việc thứ ba sau ngày cuối tháng**. Đếm số ngày làm việc từ **01/12 đến 03/12/2026**:

~~~excel
=NETWORKDAYS(EOMONTH($J$2,0)+1,DATE(2026,12,3),$L$2:$L$2)
// Kết quả: 3 (thứ Ba 01/12, thứ Tư 02/12, thứ Năm 03/12)
~~~

**NETWORKDAYS trả về số ngày, không trả ngày hạn.** Nếu muốn tính **ngày hạn** là ngày làm việc thứ ba *sau* cuối tháng, hàm thích hợp là `WORKDAY`:

~~~excel
=WORKDAY(EOMONTH($J$2,0),3,$L$2:$L$2)
// Kết quả: 03/12/2026
~~~

Nếu nguồn vận hành coi **thứ Bảy là ngày làm việc** hoặc có lịch ca đặc thù, `NETWORKDAYS` mặc định không phù hợp. Dùng `NETWORKDAYS.INTL` và `WORKDAY.INTL` với mã cuối tuần hoặc cấu hình tuần làm việc được phê duyệt. Ngày nghỉ và lịch làm việc còn có thể khác nhau theo vùng, đơn vị vận chuyển hoặc phòng ban.

### 5.4. Bao gồm hai đầu mốc: một lỗi SLA phổ biến

Giả sử một yêu cầu được mở **thứ Hai 02/11/2026** và xử lý xong **thứ Sáu 06/11/2026**, không có ngày nghỉ thêm trong khoảng. `NETWORKDAYS(02/11,06/11)` bằng **5** vì đếm cả ngày mở và ngày hoàn tất.

Nếu hợp đồng SLA định nghĩa **“số ngày làm việc trôi qua sau ngày mở”**, thường phải **loại ngày mở**:

~~~excel
=NETWORKDAYS(DATE(2026,11,2)+1,DATE(2026,11,6))
// 4 ngày: 03/11, 04/11, 05/11, 06/11
~~~

Chỉ dùng cách này khi **ngày kết thúc không trước ngày bắt đầu** và hợp đồng SLA thực sự loại ngày mở. Nếu SLA tính theo **giờ làm việc** hoặc có thời điểm mở lúc 16:50, `NETWORKDAYS` không đủ để tính chính xác thời lượng; phải dùng lịch giờ làm, ca trực và thời điểm chi tiết.

## 6. Phân biệt cuối tháng dương lịch và ngày làm việc cuối tháng

`EOMONTH` xác định **cuối tháng theo lịch**, không quan tâm ngày đó là thứ Bảy, Chủ nhật hay ngày nghỉ. `NETWORKDAYS` đếm ngày làm việc; `WORKDAY` tìm một ngày làm việc theo quy tắc.

Ví dụ tháng **10/2026** có **31/10/2026 là thứ Bảy**:

~~~excel
=EOMONTH(DATE(2026,10,15),0)
// 31/10/2026: ngày cuối tháng dương lịch (thứ Bảy)

=WORKDAY(EOMONTH(DATE(2026,10,15),0)+1,-1)
// 30/10/2026: ngày làm việc cuối tháng nếu nghỉ thứ Bảy, Chủ nhật
~~~

Không suy rằng mọi giao dịch ngày **31/10** phải chuyển sang tháng 11 chỉ vì cuối tháng là ngày nghỉ. **Phân loại kỳ doanh thu** theo chính sách ngày hạch toán/nghiệp vụ; **hạn nhân viên hoàn thành báo cáo** theo lịch làm việc của tổ chức. Hai khái niệm có thể có hai ngày khác nhau.

Nếu có lịch nghỉ bổ sung, thêm vùng `holidays` vào `WORKDAY`. Nếu một ngày chốt nội bộ rơi trước cuối tháng dương lịch, báo cáo cần nói rõ **phạm vi đã chốt tới ngày nào** và cách xử lý giao dịch xảy ra sau mốc vận hành đó.

## 7. Mẫu quy trình chốt kỳ trong Excel

Một quy trình có thể vận hành và kiểm toán được:

~~~mermaid
flowchart TD
    A["Nhận date_text và giao dịch nguồn"] --> B["Xác minh định dạng, timezone và loại ngày"]
    B --> C["DATE + tách thành phần, kiểm tra ngược"]
    C --> D{"Ngày hợp lệ?"}
    D -->|"Không"| E["Gắn CHECK_DATE; chuyển chủ nguồn xác minh"]
    D -->|"Có"| F["Ngày Excel thật, có khóa nguồn"]
    F --> G["DATE/EOMONTH tạo đầu-cuối kỳ"]
    G --> H["SUMIFS/COUNTIFS lọc [đầu kỳ, kỳ tiếp theo)"]
    H --> I["NETWORKDAYS/WORKDAY kiểm tra lịch làm việc và SLA"]
    I --> J["Đối soát, duyệt chốt và lưu lần cập nhật"]
    E --> J
~~~

### 7.1. Bảng cấu hình kỳ nên có

| Trường | Giá trị minh họa | Công dụng |
|---|---|---|
| `ReportingMonth` | 11/2026 | Kỳ cần báo cáo |
| `PeriodStart` | **01/11/2026** | Ranh giới bao gồm |
| `PeriodEnd` | **30/11/2026** | Ngày cuối theo lịch |
| `NextPeriodStart` | **01/12/2026** | Ranh giới loại trừ |
| `WorkCalendar` | Thứ Hai–thứ Sáu, nghỉ nội bộ 20/11 | Tính thời hạn vận hành |
| `BusinessDays` | **20** | Ngày làm việc tháng 11 theo lịch giả định |
| `ReconciliationDeadline` | **03/12/2026** | Hạn 3 ngày làm việc sau cuối tháng theo ví dụ |
| `SourceCutoff` | Lấy từ lần nạp thực tế | Biết dữ liệu đã phản ánh tới mốc nào |
| `RefreshTime` | Lấy từ log làm mới thành công | Khác `SourceCutoff` |
| `CloseStatus` | DRAFT / RECONCILED / APPROVED | Không tự suy từ hàm ngày |

Trong hệ thống thật, lịch nghỉ phải được cập nhật và phê duyệt theo năm và đơn vị áp dụng. Không dùng một danh sách lịch nghỉ mặc định cho tất cả phòng ban nếu ca làm việc khác nhau.

### 7.2. Kiểm soát chất lượng trước khi công bố

1. **Kiểu dữ liệu:** mọi ngày chuẩn hóa thuộc kỳ báo cáo phải là số ngày Excel thật; `ISNUMBER` và định dạng hiển thị được kiểm tra.
2. **Nguồn và văn bản gốc:** giữ `date_text`, mã giao dịch và quy tắc `dd/mm/yyyy`; không ghi đè mà mất bằng chứng.
3. **Ngày sai:** TX06 phải là `CHECK_DATE`, không bị đưa vào tháng 12 do `DATE` tự chuẩn hóa.
4. **Tổng và số dòng:** tháng 11 có **4 giao dịch**, **4.000.000 VND**; tháng 12 có **2 giao dịch hợp lệ**, **1.300.000 VND**; còn **1 giao dịch cần xác minh**, giá trị **900.000 VND**.
5. **Ranh giới kỳ:** giao dịch 30/11 lúc 18:30 vẫn thuộc tháng 11 nếu ngày hạch toán là 30/11; 01/12 không thuộc tháng 11.
6. **Lịch làm việc:** tháng 11 có **21 ngày thứ Hai–thứ Sáu**, hoặc **20 ngày** sau khi loại nghỉ nội bộ 20/11.
7. **Trạng thái chốt:** tổng giao dịch đã đối soát với hệ thống nguồn, ghi giờ chốt và thời gian cập nhật; ngoại lệ chưa xác minh được công bố theo quy tắc nghiệp vụ.

**Không gọi doanh thu 4.000.000 VND là tổng đầy đủ đã phê duyệt** nếu chưa kiểm tra TX06 thuộc kỳ nào và có cần tính vào báo cáo hay không. Đây là **tổng các dòng tháng 11 đã xác minh trong bộ dữ liệu mẫu**, không phải chứng cứ cả nguồn đã hoàn chỉnh.

## 8. Những sai lầm phổ biến và cách xử lý

| Sai sót | Biểu hiện | Cách kiểm tra/khắc phục |
|---|---|---|
| Nhầm văn bản ngày thành ngày thật | `EOMONTH` hoặc Pivot hoạt động sai | Kiểm tra `ISTEXT`/`ISNUMBER`, chuyển có xác minh |
| Dùng `DATEVALUE` mà không xác nhận locale | `11/12` bị đảo thành `12/11` | Chốt định dạng nguồn và tách `DATE` theo vị trí |
| Tự chuẩn hóa ngày không tồn tại | `31/11` thành `01/12` | So lại `DAY`, `MONTH`, `YEAR` với thành phần gốc |
| Dùng `TEXT(date,"yyyy-mm")` như thể là ngày | Kỳ trở thành chuỗi, so sánh ngày dễ sai | Dùng `DATE`/`EOMONTH` để tính; `TEXT` chỉ để hiển thị nhãn |
| Lọc `<=EOMONTH` trên timestamp | Bỏ giao dịch có giờ trong ngày cuối tháng | Dùng **< đầu kỳ tiếp theo** |
| Đổi ngày chốt do ngày nghỉ | Giao dịch cuối tuần bị chuyển sai kỳ | Tách lịch vận hành và thời điểm nghiệp vụ |
| Nghĩ `NETWORKDAYS` trả ngày hạn | Kết quả là số nguyên, không phải ngày | Dùng `WORKDAY` để tìm hạn; `NETWORKDAYS` để đếm |
| Không truyền danh sách ngày nghỉ | SLA nhanh hơn thực tế | Dùng vùng lịch nghỉ có kiểu Date và được quản lý |
| Không phân biệt đầu mốc có tính hay không | SLA lệch 1 ngày | Chốt điều kiện bao gồm ngày mở/hoàn thành |
| Dùng lịch thứ Bảy–Chủ nhật cho đội làm cuối tuần | Đếm ngày sai với ca trực | Dùng `NETWORKDAYS.INTL` theo lịch phù hợp |
| `TODAY()` làm kỳ thay đổi ngầm | Mở lại file thì kỳ đã trôi sang tháng khác | Dùng ô kỳ báo cáo được chốt; ghi phiên bản khi phát hành |
| Sửa dữ liệu sai ngay trên file xuất | Không truy lại được sai lệch lịch sử | Giữ ngày gốc, trạng thái xác minh, nhật ký điều chỉnh |

### Liên hệ Power Query, Power BI, Tableau và Looker

- **Excel/Power Query:** có thể nhập tệp và chọn **Change Type Using Locale** để bảo đảm `dd/mm/yyyy` được hiểu theo quy ước; lưu bước chuyển kiểu và lỗi để đối soát.
- **Power BI:** dùng cột Date/DateTime đúng kiểu và bảng thời gian phù hợp; điều kiện ngày có giờ phải được định nghĩa ở bước dữ liệu hoặc measure một cách nhất quán.
- **Tableau:** xác minh data type Date vs DateTime vs String, cách parse và bộ lọc thời gian; không coi nhãn chuỗi là trường Date thật.
- **Looker:** định nghĩa dimension thời gian và timezone trong mô hình theo nguồn chuẩn; xác nhận điều kiện lọc kỳ và ngữ nghĩa ngày hạch toán.

Không nên để mỗi công cụ tự đoán định dạng ngày từ tệp nguồn theo locale người dùng. Nhóm BI cần chuẩn hóa một lần, kiểm thử bằng **ngày không nhập nhằng**, **ngày nhập nhằng**, **ngày không hợp lệ**, **ngày cuối tháng** và **timestamp sát nửa đêm**.

## 9. Bài thực hành: chốt kỳ khi cuối tháng rơi vào cuối tuần

Một bảng giao dịch giả định khác có văn bản ngày theo đúng **dd/mm/yyyy**, đơn vị **VND**, ngày hạch toán đã thống nhất trong múi giờ Việt Nam. Mỗi mã là một giao dịch riêng:

| Mã | date_text | Doanh thu (VND) |
|---|---|---:|
| P01 | `05/10/2026` | 900.000 |
| P02 | `20/10/2026` | 300.000 |
| P03 | `31/10/2026` | 700.000 |
| P04 | `01/11/2026` | 400.000 |
| P05 | `32/10/2026` | 800.000 |

Theo lịch làm việc giả định, tổ chức nghỉ **thứ Bảy, Chủ nhật** và có một **ngày nghỉ nội bộ thứ Ba 20/10/2026**. Giao dịch có thể phát sinh vào ngày nghỉ, vì vậy ngày 20/10 và 31/10 không tự động bị loại khỏi doanh thu.

**Yêu cầu:**

1. Dùng `DATE` và công thức kiểm tra để phân loại ngày hợp lệ/chưa hợp lệ. Giải thích vì sao `32/10/2026` không thể được tự chuyển sang tháng 11 mà coi như đúng.
2. Xác định ngày đầu tháng 10, cuối tháng 10 và đầu tháng 11 bằng `DATE`/`EOMONTH`.
3. Tính doanh thu và số giao dịch **hợp lệ** của tháng 10 theo bộ lọc từ đầu kỳ đến trước kỳ sau.
4. Đếm số ngày làm việc tháng 10 **trước và sau** khi loại ngày nghỉ nội bộ. Xác định ngày làm việc cuối tháng.
5. Nếu cần hoàn thành đối soát trong **hai ngày làm việc sau 31/10**, tính ngày hạn và giải thích vì sao `NETWORKDAYS` một mình không phải hàm trả ngày hạn.
6. Nêu ít nhất ba phép kiểm tra chất lượng trước khi công bố báo cáo tháng 10, trong đó có một phép kiểm tra về timestamp giờ cuối ngày và một phép kiểm tra về ngày sai.

### Gợi ý tự đối chiếu

- P01–P04 có ngày hợp lệ; **P05 = CHECK_DATE**, phải đối chiếu nguồn, không tự chấp nhận kết quả chuẩn hóa của `DATE`.
- `DATE(2026,10,1)` là **01/10/2026**; `EOMONTH(DATE(2026,10,1),0)` là **31/10/2026 (thứ Bảy)**; ngày đầu kỳ sau là **01/11/2026**.
- Tháng 10 có **3 giao dịch hợp lệ** P01/P02/P03 với doanh thu **900.000 + 300.000 + 700.000 = 1.900.000 VND**. P04 thuộc tháng 11; P05 giá trị 800.000 chưa được phân kỳ.
- Tháng 10/2026 có **22 ngày thứ Hai–thứ Sáu**; loại ngày nghỉ nội bộ 20/10 còn **21 ngày làm việc**. Ngày làm việc cuối tháng là **30/10/2026 (thứ Sáu)** theo lịch này.
- Sau 31/10 (thứ Bảy), hai ngày làm việc tiếp theo là **02/11 (thứ Hai)** và **03/11 (thứ Ba)**; hạn đối soát là **03/11/2026** bằng `WORKDAY(EOMONTH(DATE(2026,10,1),0),2,HolidayRange)`, khi ngày nghỉ nội bộ chỉ là 20/10.
- Cần kiểm tra `ISNUMBER` của ngày đã chuyển, đánh dấu `32/10` và giữ bản gốc, lọc **>=01/10 và <01/11** để không bỏ giao dịch **31/10 lúc 23:30**, đối soát tổng tiền và số dòng, ghi trạng thái làm mới/chốt kỳ.

## Ghi nhớ

**DATE tạo giá trị ngày từ các thành phần đã xác nhận; EOMONTH xác định ranh giới tháng theo lịch; NETWORKDAYS đếm ngày làm việc theo cuối tuần và ngày nghỉ.** Ba hàm có nhiệm vụ khác nhau và không tự chứng minh dữ liệu đã được chốt hay hoàn chỉnh. Khi văn bản nguồn có định dạng nhập nhằng hoặc ngày không tồn tại, cần kiểm tra ngược kết quả chuyển trước khi tính KPI. Trong BI, hãy dùng khoảng kỳ nửa mở, tách ngày nghiệp vụ khỏi hạn vận hành, giữ danh sách ngoại lệ và đối soát trước khi công bố. Cách làm này giúp số liệu theo kỳ trên Excel và dashboard Power BI, Tableau hoặc Looker nhất quán và có thể truy vết.
