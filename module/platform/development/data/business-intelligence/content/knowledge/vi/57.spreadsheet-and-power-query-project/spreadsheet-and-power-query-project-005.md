# Tạo PivotTable doanh thu theo tháng và đối chiếu với SUMIFS

## 1. Mục tiêu của bài thực hành

PivotTable giúp tổng hợp nhanh dữ liệu giao dịch theo tháng, vùng, kênh hoặc sản phẩm. Hàm SUMIFS cho phép tính lại cùng một chỉ tiêu bằng các điều kiện rõ ràng trong bảng tính. Khi dùng cả hai, người làm báo cáo có thể vừa khám phá dữ liệu linh hoạt, vừa kiểm tra độc lập tổng doanh thu theo từng kỳ.

Một báo cáo chỉ đáng tin cậy khi người lập hiểu dữ liệu đầu vào, chọn đúng cách nhóm ngày, giữ nguyên phạm vi lọc và đối chiếu được kết quả. PivotTable và SUMIFS là hai cách tính khác nhau trên cùng dữ liệu; nếu định nghĩa hoặc bộ lọc không giống nhau, chênh lệch có thể đến từ cách làm chứ không phải lỗi dữ liệu.

Trong **BUSINESS_INTELLIGENCE**, hệ thống báo cáo phục vụ quyết định kinh doanh bằng cách chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật. Bài học thuộc chương **Dự án bảng tính và Power Query**, tập trung tạo PivotTable doanh thu theo tháng và đối chiếu với SUMIFS.

Sau bài học, người học có thể:

1. Chuẩn bị bảng giao dịch có kiểu dữ liệu và cấu trúc phù hợp.
2. Chuyển vùng dữ liệu thành Excel Table để nguồn PivotTable tự mở rộng.
3. Tạo PivotTable tính tổng doanh thu theo tháng và năm.
4. Dùng SUMIFS với điều kiện ngày đầu tháng và ngày đầu tháng kế tiếp.
5. Xử lý đúng ngày có thành phần giờ phút.
6. Đối chiếu kết quả PivotTable với SUMIFS và số dòng giao dịch.
7. Giữ nhất quán bộ lọc, phạm vi và định nghĩa doanh thu.
8. Refresh, xử lý lỗi và lưu quy trình cập nhật có thể lặp lại.

## 2. Xác định dữ liệu, grain và chỉ tiêu cần tính

### 2.1. Grain của bảng giao dịch

Ví dụ trong bài dùng bảng bán hàng với grain **một dòng cho một giao dịch/đơn hàng**. Mỗi OrderID chỉ xuất hiện một lần. Nếu nguồn thực tế có nhiều dòng sản phẩm cho một đơn hàng, grain sẽ là một dòng cho mỗi sản phẩm trong đơn; khi đó không được cộng một trường tổng giá trị đơn hàng bị lặp trên từng dòng.

Trước khi tạo PivotTable, cần trả lời:

- Một dòng đại diện cho đơn hàng, dòng sản phẩm hay lần thanh toán?
- OrderID có duy nhất ở grain hiện tại không?
- NetRevenue là giá trị ở mức dòng hay tổng đơn?
- Hoàn tiền và giảm giá đã được phản ánh trong NetRevenue chưa?
- Ngày dùng để phân nhóm là ngày đặt, ngày hoàn tất hay ngày ghi nhận doanh thu?

### 2.2. Định nghĩa chỉ tiêu trong bài

Chỉ tiêu dùng là **NetRevenue**, tức doanh thu thuần đã được chuẩn hóa theo định nghĩa của bài. Dữ liệu mẫu đã chứa giá trị doanh thu thuần trên mỗi giao dịch; bài này không tính lại giảm giá hoặc hoàn tiền.

Nếu hệ thống thực tế cần trừ hoàn tiền, chiết khấu hoặc điều chỉnh, phải thống nhất quy tắc với metric owner trước khi tổng hợp. Không trừ lần thứ hai một khoản đã được phản ánh trong NetRevenue.

### 2.3. Phạm vi thời gian

Báo cáo minh họa gồm tháng 01, 02 và 03 năm 2026. Dùng cả **tháng và năm** khi nhóm ngày. Nếu chỉ nhóm theo tên tháng, tháng 01/2025 và tháng 01/2026 có thể bị gộp vào cùng một nhóm.

## 3. Bộ dữ liệu thực hành

### 3.1. Dữ liệu giao dịch

Bảng dưới đây có 10 giao dịch. Cột OrderDate là ngày giờ thực tế, không phải chuỗi văn bản; định dạng hiển thị dùng năm-tháng-ngày và giờ:phút.

| OrderID | OrderDate | Channel | Region | NetRevenue (VND) |
| --- | --- | --- | --- | ---: |
| HD001 | 2026-01-03 09:15 | Online | North | 1.200.000 |
| HD002 | 2026-01-15 14:30 | Retail | South | 850.000 |
| HD003 | 2026-01-31 23:45 | Online | South | 1.450.000 |
| HD004 | 2026-02-01 00:10 | Retail | North | 980.000 |
| HD005 | 2026-02-12 11:00 | Online | North | 1.600.000 |
| HD006 | 2026-02-28 18:20 | Retail | South | 1.100.000 |
| HD007 | 2026-03-01 08:30 | Online | North | 1.750.000 |
| HD008 | 2026-03-14 16:45 | Retail | North | 920.000 |
| HD009 | 2026-03-20 10:00 | Online | South | 1.300.000 |
| HD010 | 2026-03-31 23:59 | Retail | South | 1.050.000 |

### 3.2. Kết quả cần đạt

| Tháng | Số giao dịch | Doanh thu thuần kỳ vọng |
| --- | ---: | ---: |
| 01/2026 | 3 | 3.500.000 |
| 02/2026 | 3 | 3.680.000 |
| 03/2026 | 4 | 5.020.000 |
| **Tổng** | **10** | **12.200.000** |

Đây là kết quả kiểm soát để người học đối chiếu sau khi tự tạo PivotTable và công thức SUMIFS.

## 4. Chuẩn bị dữ liệu trong Excel

### 4.1. Đưa dữ liệu vào worksheet

Đặt mỗi trường trên một cột và dùng một hàng tiêu đề duy nhất. Không chèn dòng tổng, dòng trống hoặc tiêu đề phụ vào giữa vùng dữ liệu. Tránh merge cell trong bảng nguồn.

Các tên cột nên ngắn, rõ nghĩa và ổn định:

- OrderID
- OrderDate
- Channel
- Region
- NetRevenue

### 4.2. Kiểm tra kiểu dữ liệu

- OrderID: text hoặc mã định danh, không dùng để tính tổng.
- OrderDate: Excel Date/Time serial, có thể hiển thị giờ phút.
- Channel và Region: text có danh mục nhất quán.
- NetRevenue: số (numeric), không phải chuỗi có dấu phân cách được nhập như text.

Nếu OrderDate đang là text, PivotTable có thể không nhóm được theo tháng. Hãy chuyển đổi bằng Power Query hoặc công cụ chuyển kiểu phù hợp với locale của dữ liệu. Không chỉ đổi định dạng hiển thị; định dạng Date không tự biến một chuỗi text thành giá trị ngày.

### 4.3. Kiểm tra chất lượng trước khi tổng hợp

| Kiểm tra | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| OrderID | Đếm mã và kiểm tra trùng | 10 mã duy nhất trong dữ liệu mẫu |
| OrderDate | Kiểm tra giá trị ngày hợp lệ | Không có ngày trống hoặc text sai định dạng |
| NetRevenue | Kiểm tra kiểu số và ô lỗi | Tất cả giá trị là số |
| Channel / Region | Chuẩn hóa khoảng trắng và cách viết | Không có nhóm trùng do khác chữ hoa/thường hoặc khoảng trắng |
| Phạm vi ngày | MIN/MAX của OrderDate | Từ 03/01/2026 đến 31/03/2026 |

Nếu dữ liệu thật có giao dịch bị hủy, hoàn tiền hoặc điều chỉnh âm, hãy giữ đúng quy tắc nghiệp vụ và ghi rõ chúng được tính vào KPI nào. Không xóa bản ghi chỉ vì giá trị âm hoặc khác thường nếu chưa xác minh.

## 5. Chuyển vùng nguồn thành Excel Table

1. Chọn một ô bất kỳ trong vùng dữ liệu.
2. Nhấn Ctrl+T hoặc chọn Insert → Table.
3. Kiểm tra vùng được chọn bao gồm toàn bộ cột và dòng dữ liệu.
4. Đánh dấu My table has headers.
5. Chọn OK.
6. Mở Table Design và đổi Table Name thành `tblSales`.

Excel Table có các lợi ích:

- Tự mở rộng khi thêm dòng giao dịch mới ngay dưới bảng.
- Công thức dùng Structured References dễ đọc.
- PivotTable có thể dùng Table làm nguồn.
- Tên cột rõ ràng và ít phụ thuộc vị trí cột.

Khi thêm dữ liệu mới, cần xác nhận dòng đã nằm trong Table. Sau đó vẫn phải Refresh PivotTable để cập nhật Pivot Cache.

## 6. Tạo PivotTable doanh thu theo tháng

### 6.1. Chèn PivotTable

1. Chọn một ô trong Table `tblSales`.
2. Chọn Insert → PivotTable.
3. Xác nhận Table/Range là `tblSales`.
4. Chọn New Worksheet để tạo báo cáo trên trang mới.
5. Chọn OK.

Đặt tên worksheet, ví dụ `PT_MonthlyRevenue`. Đặt tiêu đề báo cáo và ghi rõ đơn vị tiền tệ, kỳ dữ liệu.

### 6.2. Kéo trường vào vùng phù hợp

Trong PivotTable Fields:

- Kéo OrderDate vào Rows.
- Kéo NetRevenue vào Values.
- Đảm bảo Value Field Settings đang là Sum of NetRevenue.

Nếu Excel tự chọn Count of NetRevenue, thường cột NetRevenue có ô text, ô trống không đúng kiểu hoặc dữ liệu không đồng nhất. Kiểm tra nguồn trước khi đổi thủ công sang Sum.

### 6.3. Nhóm ngày theo tháng và năm

1. Nhấp phải vào một ngày trong PivotTable.
2. Chọn Group.
3. Chọn Months và Years.
4. Bỏ chọn các khoảng thời gian không cần thiết như Days hoặc Quarters nếu báo cáo chỉ cần tháng.
5. Chọn OK.

Khi có dữ liệu nhiều năm, giữ cả Years và Months. Có thể đặt Years ở trên Months trong Rows để tạo cấu trúc năm → tháng.

### 6.4. Nếu không thấy lệnh Group

Kiểm tra:

- OrderDate có phải giá trị ngày/giờ thật không?
- Có ô trống hoặc giá trị lỗi trong cột ngày không?
- Một vài dòng có định dạng text khác các dòng còn lại không?
- PivotTable có đang dùng Data Model hoặc OLAP source với quy tắc nhóm khác không?

Sửa kiểu dữ liệu ở nguồn rồi Refresh. Nếu Pivot Cache vẫn giữ cấu trúc cũ, tạo lại PivotTable sau khi làm sạch nguồn.

## 7. Định dạng và bổ sung bộ lọc PivotTable

### 7.1. Định dạng doanh thu

Mở Value Field Settings → Number Format và chọn Number hoặc Currency/Accounting theo quy ước báo cáo. Với VND, có thể dùng dấu phân cách hàng nghìn và 0 chữ số thập phân nếu phù hợp.

Đổi tên Custom Name thành `Doanh thu thuần`. Tránh chỉ đổi định dạng một vài ô trong PivotTable vì khi refresh, định dạng thủ công có thể không được duy trì.

### 7.2. Thêm bộ lọc

Có thể kéo:

- Channel vào Filters để lọc Online/Retail.
- Region vào Filters để lọc North/South.

Hoặc chọn PivotTable Analyze → Insert Slicer để tạo bộ lọc trực quan. Slicer giúp người dùng hiểu bộ lọc đang áp dụng.

### 7.3. Kiểm tra phạm vi lọc

Trước khi đối chiếu với SUMIFS, hãy ghi lại:

- Channel đang chọn.
- Region đang chọn.
- Years/Months đang hiển thị.
- Có ẩn item hoặc filter label nào không?

PivotTable có thể đang hiển thị tổng đã lọc trong khi công thức SUMIFS tính toàn bộ bảng. Hai kết quả không thể so sánh trực tiếp nếu phạm vi khác nhau.

## 8. Tạo bảng tổng hợp tháng bằng SUMIFS

### 8.1. Tạo cột MonthStart

Trên worksheet đối chiếu, tạo bảng:

| MonthStart | Tháng hiển thị |
| --- | --- |
| 2026-01-01 | Jan 2026 |
| 2026-02-01 | Feb 2026 |
| 2026-03-01 | Mar 2026 |

MonthStart phải là giá trị ngày Excel thật, mỗi giá trị là ngày đầu tháng. Có thể định dạng ô thành mmm yyyy để hiển thị gọn; không nhập nhãn tháng dạng text rồi dùng nó làm điều kiện ngày.

### 8.2. Cú pháp SUMIFS

SUMIFS cộng một vùng số khi tất cả các điều kiện tương ứng đều đúng:

`SUMIFS(sum_range, criteria_range1, criteria1, [criteria_range2, criteria2], ...)`

Trong đó:

- sum_range: cột số cần cộng.
- criteria_range: cột dùng để kiểm tra điều kiện.
- criteria: điều kiện áp dụng cho từng dòng.

### 8.3. Công thức theo tháng

Giả sử MonthStart nằm ở A2. Công thức:

```excel
=SUMIFS(tblSales[NetRevenue],tblSales[OrderDate],">="&$A2,tblSales[OrderDate],"<"&DATE(YEAR($A2),MONTH($A2)+1,1))
```

Ý nghĩa:

- Điều kiện thứ nhất lấy OrderDate lớn hơn hoặc bằng ngày đầu tháng.
- Điều kiện thứ hai lấy OrderDate nhỏ hơn ngày đầu tháng kế tiếp.
- DATE(YEAR(A2),MONTH(A2)+1,1) tự chuyển tháng 12 sang ngày đầu tháng 1 năm kế tiếp.

Sao chép công thức xuống các tháng còn lại. Do dùng Structured References, công thức không phụ thuộc số dòng hiện tại của Table.

### 8.4. Vì sao dùng nhỏ hơn ngày đầu tháng kế tiếp?

Cột OrderDate có thể chứa cả ngày và giờ. Nếu dùng điều kiện nhỏ hơn hoặc bằng ngày cuối tháng tại thời điểm 00:00, giao dịch lúc 23:59 ngày cuối tháng có thể bị bỏ sót.

Dùng khoảng:

`OrderDate >= MonthStart` và `OrderDate < FirstDayOfNextMonth`

sẽ bao gồm mọi thời điểm trong tháng, kể cả 23:59:59. Không cần đoán giờ cuối ngày hoặc số chữ số phần giây.

### 8.5. Đếm số giao dịch theo tháng

Để kiểm tra số dòng, dùng COUNTIFS với cùng hai điều kiện ngày:

```excel
=COUNTIFS(tblSales[OrderDate],">="&$A2,tblSales[OrderDate],"<"&DATE(YEAR($A2),MONTH($A2)+1,1))
```

Số giao dịch theo tháng giúp phát hiện trường hợp tổng tiền khớp tình cờ nhưng một số dòng bị thiếu và dòng khác bị trùng giá trị.

## 9. Đối chiếu PivotTable với SUMIFS

### 9.1. Bảng đối chiếu

Tạo bảng có các cột:

| Tháng | PivotTable | SUMIFS | Chênh lệch | Trạng thái |
| --- | ---: | ---: | ---: | --- |
| Jan 2026 | 3.500.000 | 3.500.000 | 0 | PASS |
| Feb 2026 | 3.680.000 | 3.680.000 | 0 | PASS |
| Mar 2026 | 5.020.000 | 5.020.000 | 0 | PASS |
| **Tổng** | **12.200.000** | **12.200.000** | **0** | **PASS** |

### 9.2. Công thức chênh lệch

Giả sử PivotTable được sao chép hoặc tham chiếu vào B2:B4 và SUMIFS ở C2:C4:

```excel
=B2-C2
```

Trạng thái kiểm tra:

```excel
=IF(ABS(D2)<0.01,"PASS","CHECK")
```

Ngưỡng 0,01 chỉ là ví dụ. Với VND không có phần thập phân, có thể yêu cầu bằng nhau tuyệt đối; với dữ liệu có quy đổi hoặc làm tròn, Finance/Data Owner phải phê duyệt tolerance. Không đặt tolerance lớn chỉ để biến chênh lệch thành PASS.

### 9.3. Đối chiếu tổng số dòng và tổng tiền

Ngoài từng tháng, kiểm tra:

- Tổng số giao dịch: 10.
- Tổng NetRevenue: 12.200.000 VND.
- Tổng ba tháng bằng tổng toàn bộ Table.
- Không có giao dịch ngoài phạm vi ngày bị bỏ sót.

Nếu PivotTable và SUMIFS đều dùng chung một nguồn sai, hai kết quả vẫn có thể khớp. Vì vậy đối chiếu giữa hai phép tính không thay thế kiểm tra chất lượng nguồn hoặc đối soát với hệ thống chuẩn.

## 10. Mở rộng SUMIFS theo Channel và Region

Nếu PivotTable đang lọc theo Channel hoặc Region, SUMIFS cũng phải dùng cùng điều kiện. Ví dụ E1 chứa Channel cần chọn và F1 chứa Region:

```excel
=SUMIFS(tblSales[NetRevenue],tblSales[OrderDate],">="&$A2,tblSales[OrderDate],"<"&DATE(YEAR($A2),MONTH($A2)+1,1),tblSales[Channel],$E$1,tblSales[Region],$F$1)
```

Nếu báo cáo cần trạng thái All, hãy thiết kế logic riêng để bỏ điều kiện tương ứng khi chọn All. Không truyền chuỗi All vào SUMIFS và kỳ vọng nó tự hiểu là mọi giá trị.

Có thể dùng IF để chọn giữa công thức có filter và công thức không có filter. Với nhiều chiều, cân nhắc tạo một bảng tiêu chí rõ ràng hoặc dùng PivotTable/Slicer thay vì tạo công thức lồng nhau quá khó kiểm tra.

## 11. Lưu ý về locale, ngày giờ và dữ liệu nhiều năm

### 11.1. Dấu phân cách đối số

Các công thức trong bài dùng tên hàm tiếng Anh và dấu phẩy. Tùy ngôn ngữ Excel và Regional Settings, máy có thể yêu cầu dấu chấm phẩy giữa các đối số. Nếu công thức báo lỗi cú pháp, hãy đổi dấu phân cách theo cấu hình Excel; không thay đổi logic điều kiện.

### 11.2. Ngày dạng text

Một chuỗi như `2026-01-03` trông giống ngày nhưng có thể vẫn là text. Hãy kiểm tra bằng ISNUMBER hoặc đổi kiểu bằng Power Query với locale phù hợp. Không dựa vào căn lề trái/phải như phép kiểm tra duy nhất.

Nếu nguồn có timestamp ISO 8601 kèm ký hiệu UTC, cần xử lý timezone trước khi xác định tháng nghiệp vụ. Excel Date/Time thông thường không tự lưu thông tin timezone. Thống nhất business timezone với owner trước khi nhóm tháng.

### 11.3. Nhiều năm

Luôn nhóm cả Years và Months trong PivotTable. Trong SUMIFS, MonthStart có chứa năm nên công thức tự phân biệt tháng cùng tên ở các năm khác nhau.

### 11.4. Dữ liệu bổ sung

Khi tháng mới được thêm:

1. Dán hoặc nạp giao dịch mới vào Table `tblSales`.
2. Xác nhận Table đã mở rộng.
3. Thêm MonthStart tương ứng vào bảng đối chiếu nếu cần.
4. Refresh PivotTable.
5. Sao chép công thức SUMIFS và COUNTIFS cho tháng mới.
6. Kiểm tra tổng và chênh lệch.

## 12. Refresh và tổ chức cập nhật định kỳ

### 12.1. Refresh PivotTable

- Nhấp phải PivotTable → Refresh; hoặc
- Chọn Data → Refresh All để cập nhật các kết nối và PivotTable liên quan.

Refresh cập nhật Pivot Cache từ nguồn hiện tại. Nó không tự sửa dữ liệu lỗi, không tự bảo đảm nguồn mới nằm trong Table và không xác nhận KPI đã đúng.

### 12.2. Quy trình cập nhật tháng

1. Nhận file hoặc nguồn dữ liệu đã được phê duyệt.
2. Kiểm tra schema, kiểu ngày, kiểu số và mã giao dịch.
3. Nạp dữ liệu vào Table hoặc Power Query theo quy trình.
4. Kiểm tra số dòng, khóa trùng, ngày ngoài phạm vi và giá trị bất thường.
5. Refresh PivotTable.
6. Cập nhật MonthStart và công thức SUMIFS/COUNTIFS.
7. Đối chiếu theo từng tháng và tổng kỳ.
8. Điều tra chênh lệch và lưu bằng chứng.
9. Ghi as-of time, người cập nhật và trạng thái kiểm tra.
10. Phát hành theo quyền truy cập đã được duyệt.

### 12.3. Lưu dấu vết

Nên ghi:

- Tên file và thời điểm nhận nguồn.
- Kỳ dữ liệu và timezone.
- Số dòng đầu vào.
- Thời điểm refresh.
- Kết quả đối chiếu PivotTable/SUMIFS.
- Lỗi hoặc ngoại lệ đã xử lý.
- Người thực hiện và người xác nhận.

Không ghi đè bản báo cáo đã phát hành mà không có version hoặc lịch sử điều chỉnh.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| PivotTable chỉ hiện Count | NetRevenue có text hoặc kiểu không đồng nhất | Chuyển cột về numeric, kiểm tra lỗi rồi Refresh |
| Không nhóm được theo tháng | OrderDate là text, có ô trống hoặc giá trị lỗi | Chuẩn hóa Date/Time và kiểm tra toàn bộ cột |
| Tháng 01 nhiều năm bị gộp | Chỉ group Months, không group Years | Group cả Years và Months |
| Giao dịch cuối tháng bị thiếu trong SUMIFS | Dùng điều kiện <= ngày cuối tháng ở 00:00 | Dùng < ngày đầu tháng kế tiếp |
| PivotTable không nhận dòng mới | Nguồn Pivot là vùng cố định hoặc Table chưa mở rộng | Dùng Table làm nguồn, xác nhận range rồi Refresh |
| SUMIFS trả 0 | Criteria range sai kiểu, ngày là text hoặc MonthStart là text | Kiểm tra kiểu dữ liệu và giá trị mốc tháng |
| PivotTable khác SUMIFS | Bộ lọc không giống nhau hoặc phạm vi ngày khác | So filter, kỳ, timezone và tiêu chí |
| Tổng tháng đúng nhưng tổng kỳ sai | Thiếu tháng, filter ẩn hoặc công thức không được sao chép | Kiểm tra danh sách MonthStart và Grand Total |
| Doanh thu bị nhân đôi | Grain sai hoặc OrderID lặp | Xác minh grain, khóa và phép join nguồn |
| Refresh xong số vẫn cũ | Pivot chưa refresh đúng nguồn hoặc nguồn chưa cập nhật | Kiểm tra source, Table range, connection và refresh status |

## 14. Quy trình hoàn chỉnh

1. Xác nhận định nghĩa NetRevenue, grain và trường ngày cần nhóm.
2. Chuẩn hóa kiểu dữ liệu, mã và giá trị doanh thu.
3. Chuyển dữ liệu thành Excel Table `tblSales`.
4. Tạo PivotTable từ Table.
5. Group OrderDate theo Years và Months.
6. Đặt Sum of NetRevenue vào Values và định dạng số.
7. Thêm filter hoặc slicer nếu báo cáo cần phân tích theo chiều.
8. Tạo MonthStart bằng giá trị ngày đầu tháng thật.
9. Tính doanh thu từng tháng bằng SUMIFS với cận ngày đầu tháng và đầu tháng kế tiếp.
10. Tính số dòng bằng COUNTIFS.
11. So sánh từng tháng, tổng kỳ và số giao dịch.
12. Điều tra mọi chênh lệch trước khi phát hành.
13. Lưu as-of time, bằng chứng và hướng dẫn Refresh.

## 15. Bài thực hành và phần tự đối chiếu

**Yêu cầu thực hành:**

1. Nhập 10 dòng giao dịch ở phần 3 vào Excel và chuyển thành Table `tblSales`.
2. Tạo PivotTable tổng NetRevenue theo Years và Months.
3. Tạo bảng MonthStart cho ba tháng đầu năm 2026.
4. Viết SUMIFS và COUNTIFS cho từng tháng.
5. So sánh kết quả PivotTable và SUMIFS.
6. Thử lọc Channel = Online trên PivotTable và viết công thức SUMIFS tương ứng.
7. Thêm một giao dịch ngày 01/04/2026 và kiểm tra tháng 03 không bị cộng nhầm giao dịch đó.
8. Thêm một giao dịch lúc 23:59 ngày cuối tháng và xác nhận công thức vẫn tính đúng.
9. Lưu quy trình cập nhật để người khác có thể lặp lại.

### 15.1. Kết quả kiểm soát

| Tháng | COUNTIFS | SUMIFS |
| --- | ---: | ---: |
| 01/2026 | 3 | 3.500.000 |
| 02/2026 | 3 | 3.680.000 |
| 03/2026 | 4 | 5.020.000 |
| **Tổng** | **10** | **12.200.000** |

Đối chiếu theo Channel:

| Channel | Số giao dịch | NetRevenue |
| --- | ---: | ---: |
| Online | 5 | 7.300.000 |
| Retail | 5 | 4.900.000 |
| **Tổng** | **10** | **12.200.000** |

Đối chiếu theo tháng và channel phải dùng cùng điều kiện trong PivotTable và SUMIFS. Tổng Online + Retail phải bằng tổng toàn bộ dữ liệu vì hai nhóm này phân hoạch đầy đủ và không trùng lặp trong bộ dữ liệu mẫu.

**Ghi nhớ:** PivotTable giúp tổng hợp và khám phá dữ liệu; SUMIFS cung cấp một phép tính độc lập có điều kiện rõ ràng. Để đối chiếu đúng, hãy giữ cùng grain, kỳ, timezone, định nghĩa doanh thu và bộ lọc. Với ngày giờ, dùng điều kiện lớn hơn hoặc bằng đầu tháng và nhỏ hơn đầu tháng kế tiếp để không bỏ sót giao dịch cuối ngày.
