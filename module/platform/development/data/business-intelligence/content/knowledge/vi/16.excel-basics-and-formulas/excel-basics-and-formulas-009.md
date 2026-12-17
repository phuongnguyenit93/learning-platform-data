# Dùng AVERAGEIFS và kiểm tra ảnh hưởng của ô trống đến mẫu số

## 1. Vấn đề kinh doanh: vì sao số trung bình có thể đúng công thức nhưng gây hiểu nhầm?

Một nhóm vận hành muốn biết **thời gian xử lý đơn trung bình của kênh WEB tại vùng Bắc**. Trong bảng Excel có 8 đơn hoàn tất thuộc phạm vi cần phân tích, nhưng chỉ 5 đơn có số ngày xử lý hợp lệ; ba đơn còn lại chứa ô trống, chuỗi `N/A` hoặc công thức trả về `""`. Nếu lấy trung bình các giá trị số, Excel cho kết quả **2,2 ngày/đơn**. Nếu ai đó tự điền mọi trường hợp thiếu bằng số **0**, kết quả đổi thành **1,375 ngày/đơn** mà không có đơn nào được xử lý nhanh hơn.

Đây là ví dụ cho một rủi ro quan trọng trong **BUSINESS_INTELLIGENCE**: công thức vẫn chạy và không báo lỗi nhưng **mẫu số** (số quan sát tham gia phép chia) đã thay đổi. Excel có thể bỏ qua ô trống và văn bản trong vùng tính trung bình, còn số 0 được đưa vào phép tính. Vì vậy, một báo cáo chỉ hiển thị giá trị `AVERAGEIFS` mà không kiểm tra **độ đầy đủ của dữ liệu** có thể dẫn đến quyết định vận hành sai.

Bài học thuộc chương **Excel và công thức cơ bản**, hỗ trợ mục tiêu chuẩn hóa chỉ số, kiểm tra số liệu và xây bảng tính/bảng điều khiển phục vụ quyết định kinh doanh. Những nguyên tắc phân biệt `0`, `NULL`, dữ liệu lỗi và mẫu số cũng cần được duy trì khi chuyển số liệu sang Power BI, Tableau, Looker hoặc kho dữ liệu, dù cú pháp công thức giữa các công cụ khác nhau.

**Sau bài học, người học có thể:**

1. Dùng đúng cú pháp `AVERAGEIFS` với nhiều tiêu chí về vùng, kênh, trạng thái và thời gian.
2. Giải thích vì sao `AVERAGEIFS` có thể tính trên **ít dòng hơn `COUNTIFS`** với cùng điều kiện.
3. Phân biệt **số 0 thực**, **ô trống thật**, **chuỗi rỗng do công thức**, **văn bản không phải số** và **ô chứa lỗi**.
4. Kiểm tra mẫu số bằng `ISNUMBER` và `COUNTIFS`, tính tỷ lệ bao phủ và đặt ngưỡng cảnh báo dữ liệu thiếu.
5. Tránh thay ô thiếu bằng 0 không có căn cứ, tránh trung bình giản đơn của các trung bình nhóm và xử lý trường hợp không có quan sát hợp lệ.
6. Đóng gói phép tính trong Excel Table, thêm kiểm tra đầu vào và diễn giải kết quả đủ ngữ cảnh trên báo cáo BI.

## 2. Cú pháp AVERAGEIFS và mẫu số thực tế

Cú pháp Excel:

```excel
=AVERAGEIFS(average_range, criteria_range1, criteria1,
            [criteria_range2, criteria2], ...)
```

| Đối số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `average_range` | Vùng chứa **giá trị cần tính trung bình** | `$E$2:$E$12` là số ngày xử lý |
| `criteria_range1` | Vùng để xét điều kiện thứ nhất | `$B$2:$B$12` là vùng kinh doanh |
| `criteria1` | Giá trị/biểu thức tiêu chí thứ nhất | `"Bắc"` hoặc `$H$2` |
| `criteria_range2`, `criteria2` | Các cặp điều kiện bổ sung | Kênh = WEB, trạng thái = Hoàn tất |

`AVERAGEIFS` dùng **quan hệ AND giữa các điều kiện**: một dòng chỉ thuộc tập đang xét khi **tất cả** tiêu chí tương ứng đều khớp. Các `criteria_range` phải có kích thước/hình dạng phù hợp với `average_range`; không nối vùng 11 dòng với vùng 10 dòng. Kết quả là **trung bình cộng các giá trị số đủ điều kiện**, không phải trung bình của mọi dòng khớp tiêu chí nếu vùng `average_range` có giá trị không phải số.

Viết bằng ký hiệu:

\[
\overline{x}_{S}=\frac{\sum_{i\in S,\;x_i\text{ là số}}x_i}
{\#\{i\in S:x_i\text{ là số}\}}
\]

Ở đây `S` là tập các dòng **khớp mọi điều kiện**. Mẫu số của phép trung bình là **số dòng khớp tiêu chí và có `x_i` dạng số**. Nếu mẫu số bằng 0, không thể tính trung bình hợp lệ; không nên tự biến kết quả thành `0`.

### 2.1. Khác nhau giữa AVERAGE, AVERAGEIF và AVERAGEIFS

| Hàm | Vai trò | Ví dụ |
| --- | --- | --- |
| `AVERAGE(E2:E12)` | Trung bình các giá trị số trong vùng, không lọc nhóm | Thời gian xử lý của toàn bộ đơn có giá trị số |
| `AVERAGEIF(C2:C12,"WEB",E2:E12)` | Trung bình theo **một** tiêu chí | Tất cả các dòng kênh WEB có số ngày xử lý |
| `AVERAGEIFS(E2:E12,B2:B12,"Bắc",C2:C12,"WEB")` | Trung bình theo **nhiều** tiêu chí | Dòng vùng Bắc và kênh WEB có số ngày xử lý |
| `COUNTIFS(...)` | Đếm các dòng khớp tiêu chí, **không tự phân biệt** giá trị trung bình có phải số không | Số đơn thuộc vùng/kênh/trạng thái được chọn |

Thứ tự các đối số cần chú ý: `AVERAGEIF(range,criteria,[average_range])` đặt vùng điều kiện **trước** vùng trung bình tùy chọn, còn `AVERAGEIFS(average_range,criteria_range1,criteria1,...)` luôn đặt **vùng trung bình trước**.

### 2.2. Excel xử lý ô trống, chữ và số 0 thế nào?

Khi xét một ô **trong vùng cần lấy trung bình**, cần phân biệt:

| Giá trị trong ô `average_range` | Được tính vào AVERAGEIFS? | Giải thích |
| --- | --- | --- |
| `2`, `4`, `5` dạng số | Có | Cộng vào tử số và tăng mẫu số một đơn vị |
| `0` dạng số | **Có** | Giá trị đo hợp lệ bằng 0, vẫn tăng mẫu số |
| Ô **trống thật** | Không | Không có quan sát số để lấy trung bình |
| Công thức cho kết quả `""` | Không coi là giá trị số | Trông trống nhưng ô vẫn chứa công thức; cần kiểm tra bằng `ISNUMBER` |
| Văn bản `"N/A"` | Không | Không phải số; cần đánh dấu dữ liệu thiếu/không hợp lệ |
| Chuỗi `"0"` được lưu dạng **văn bản** | Không được mặc định tương đương số 0 | Cần chuẩn hóa kiểu, kiểm tra `ISNUMBER` trước khi tính |
| Ô có lỗi như `#N/A`, `#VALUE!` | Có thể làm công thức báo lỗi | Không nên dùng `IFERROR(...,0)` để che lỗi nguồn |
| Ngày Excel lưu dạng serial số | Có thể được xem là số | Không dùng cột ngày làm `average_range` nếu KPI là số ngày xử lý |

Về nghiệp vụ, **ô thiếu** và **số 0** khác nhau: `0 ngày` có thể là đơn xử lý trong ngày, còn ô chưa ghi nhận thời gian xử lý không cho biết đơn được xử lý trong 0 ngày. Không thay ô trống bằng 0 trừ khi chủ KPI xác nhận đó **thực sự là giá trị 0** theo định nghĩa.

## 3. Dữ liệu mẫu để nhập vào Excel

Tạo worksheet `Orders` có cột từ **A đến G**:

| Cột | Tiêu đề cột | Kiểu dữ liệu |
| --- | --- | --- |
| A | `OrderID` | Text, khóa đơn duy nhất trong ví dụ |
| B | `Region` | Text: Bắc hoặc Nam |
| C | `Channel` | Text: WEB hoặc STORE |
| D | `Status` | Text: Hoàn tất hoặc Hủy |
| E | `ProcessingDays` | Số ngày xử lý không âm khi có dữ liệu |
| F | `IsNumeric` | Cột phụ sẽ tính `ISNUMBER` cho cột E |
| G | `CompletedDate` | Ngày Excel thực, không phải chuỗi hiển thị |

Nhập **11 dòng** sau vào hàng **2–12**. Đây là dữ liệu giả định để học tập, không phải dữ liệu doanh nghiệp thật; mọi ngày thuộc **tháng 11/2026**.

| Hàng | A – OrderID | B – Region | C – Channel | D – Status | E – ProcessingDays | G – CompletedDate |
| ---: | --- | --- | --- | --- | --- | --- |
| 2 | O101 | Bắc | WEB | Hoàn tất | **2** | 05/11/2026 |
| 3 | O102 | Bắc | WEB | Hoàn tất | **0** | 05/11/2026 |
| 4 | O103 | Bắc | WEB | Hoàn tất | *(để trống thật)* | 06/11/2026 |
| 5 | O104 | Bắc | WEB | Hoàn tất | **4** | 07/11/2026 |
| 6 | O105 | Bắc | WEB | **Hủy** | 8 | 07/11/2026 |
| 7 | O106 | **Nam** | WEB | Hoàn tất | 6 | 08/11/2026 |
| 8 | O107 | Bắc | **STORE** | Hoàn tất | 3 | 08/11/2026 |
| 9 | O108 | Bắc | WEB | Hoàn tất | `N/A` dạng text | 09/11/2026 |
| 10 | O109 | Bắc | WEB | Hoàn tất | **0** | 09/11/2026 |
| 11 | O110 | Bắc | WEB | Hoàn tất | **5** | 10/11/2026 |
| 12 | O111 | Bắc | WEB | Hoàn tất | *Công thức trả về `""`* | 10/11/2026 |

**Cách nhập quan trọng:**

1. Ở **E4**, xóa hoàn toàn nội dung ô (ô trống thật); không gõ chữ “trống”.
2. Ở **E9**, nhập văn bản `N/A` (không gõ công thức `=NA()` vì sẽ tạo giá trị lỗi `#N/A`).
3. Ở **E12**, nhập công thức `=IF(FALSE,3,"")` để tạo **chuỗi rỗng do công thức**; ô có thể nhìn giống E4 nhưng khác cấu trúc.
4. Ở **E3** và **E10**, nhập **số 0 thật**, không dùng ký tự chữ `"0"`. Định dạng `Number` cho cột E.
5. Ở **G2:G12**, nhập ngày Excel thật, có thể định dạng `dd/mm/yyyy`. Nếu dán dữ liệu CSV, kiểm tra ngày không trở thành text hoặc đảo ngày/tháng.

Đặt các tiêu chí tra cứu ngoài bảng dữ liệu:

| Ô | Giá trị/nhãn | Ý nghĩa |
| --- | --- | --- |
| `H2` | `Bắc` | Vùng cần tính |
| `H3` | `WEB` | Kênh cần tính |
| `H4` | `Hoàn tất` | Trạng thái được chấp nhận |
| `H5` | `90%` | Ngưỡng chất lượng **minh họa** do bài học đặt ra |

Các ô `H2:H5` chỉ chứa **đầu vào điều kiện**, không nằm trong bảng giao dịch A:G. Ngưỡng 90% là lựa chọn cho bài tập để luyện đánh dấu cảnh báo; trong dự án thật phải được chủ dữ liệu/nhóm vận hành thống nhất theo rủi ro và mức độ quan trọng.

### 3.1. Đầu tiên hãy xác định tập dòng đúng điều kiện

Điều kiện `Region = Bắc` **và** `Channel = WEB` **và** `Status = Hoàn tất` khớp đúng tám đơn:

`O101, O102, O103, O104, O108, O109, O110, O111`.

Trong tám đơn:

- **Năm đơn có giá trị số**: O101 = 2; O102 = 0; O104 = 4; O109 = 0; O110 = 5.
- **Ba đơn không có giá trị số**: O103 trống thật, O108 là text `N/A`, O111 là kết quả công thức `""`.
- O105 có giá trị 8 nhưng bị loại vì **Hủy**; O106 bị loại vì **Nam**; O107 bị loại vì **STORE**.

Tổng các quan sát số hợp lệ là `2 + 0 + 4 + 0 + 5 = 11 ngày`. **Trung bình là `11 / 5 = 2,2 ngày/đơn có giá trị số`**, không phải `11 / 8`.

## 4. Tính AVERAGEIFS và kiểm tra kết quả từng bước

### 4.1. Viết công thức với tiêu chí cố định

```excel
=AVERAGEIFS($E$2:$E$12,$B$2:$B$12,"Bắc",$C$2:$C$12,"WEB",$D$2:$D$12,"Hoàn tất")
```

Kết quả kỳ vọng: **2,2**. Các điều kiện chỉ xác định **dòng thuộc phạm vi**; sau khi lọc, phép trung bình sử dụng **năm giá trị số**, gồm hai số 0 thật.

Thay tiêu chí bằng tham chiếu ô để báo cáo có thể đổi vùng/kênh:

```excel
=AVERAGEIFS($E$2:$E$12,$B$2:$B$12,$H$2,$C$2:$C$12,$H$3,$D$2:$D$12,$H$4)
```

Dấu `$` cố định vùng và ô tiêu chí khi sao chép công thức. Nếu một dashboard cần tính từng vùng trong bảng tổng hợp, có thể cố định cột hoặc hàng **có chủ ý**, nhưng phải kiểm tra tham chiếu khi kéo xuống/kéo ngang. Không dùng ô tiêu chí chứa dấu cách thừa hoặc giá trị khác từ điển chuẩn nếu muốn so khớp chính xác.

### 4.2. Đếm **tất cả đơn phù hợp** bằng COUNTIFS

Ở `J2`:

```excel
=COUNTIFS($B$2:$B$12,$H$2,$C$2:$C$12,$H$3,$D$2:$D$12,$H$4)
```

Kết quả: **8 đơn**. Công thức **không nhìn vào E** nên bao gồm cả đơn có E trống, `N/A` và `""`. Đây là **mẫu số của chỉ số độ bao phủ dữ liệu**, nhưng **chưa phải mẫu số** mà `AVERAGEIFS` thực sự lấy để tính trung bình.

### 4.3. Đánh dấu các ô có giá trị số bằng ISNUMBER

Ở `F2`, nhập:

```excel
=ISNUMBER(E2)
```

Kéo công thức tới **F12**. Kết quả trả về `TRUE` nếu ô E là một giá trị số Excel, kể cả **0**; trả `FALSE` đối với ô trống, text `N/A` hoặc chuỗi rỗng do công thức. Vì vậy, **F4, F9, F12** là `FALSE`, còn **F3, F10** là `TRUE`.

Ở `J3`, đếm số dòng vừa khớp ba tiêu chí vừa có giá trị số ở E:

```excel
=COUNTIFS($B$2:$B$12,$H$2,$C$2:$C$12,$H$3,$D$2:$D$12,$H$4,$F$2:$F$12,TRUE)
```

Kết quả: **5 đơn**. Đây là **mẫu số đúng** cho `AVERAGEIFS` trong ví dụ không có lỗi dữ liệu phức tạp. Kiểm tra đối chiếu:

`SUM = 11`; `COUNT số hợp lệ = 5`; `AVERAGEIFS = 11/5 = 2,2`.

Có thể kiểm tra **tử số** ở `J8` bằng `SUMIFS` trên cùng phạm vi:

```excel
=SUMIFS($E$2:$E$12,$B$2:$B$12,$H$2,$C$2:$C$12,$H$3,$D$2:$D$12,$H$4)
```

Kết quả `J8 = 11`. Sau đó đối chiếu `J8/J3 = 11/5 = 2,2` với `J4`. Phép kiểm tra này hợp lệ với dữ liệu mẫu đã phân loại, nhưng không thay thế kiểm tra ô lỗi hoặc kiểu dữ liệu bất thường trong bảng nguồn.

**Vì sao dùng ISNUMBER?** `COUNTIFS` trên cột E với tiêu chí `"<>"/">=0"` không phải phép kiểm tra số chắc chắn cho mọi trường hợp. `"<>"` có thể tính cả text không phải số; điều kiện so sánh số có thể xử lý ô trống theo ngữ nghĩa riêng. Cột phụ `ISNUMBER` minh bạch hơn khi cần **đếm đúng số quan sát dạng số** và phân tích chất lượng.

### 4.4. Đo ảnh hưởng dữ liệu thiếu bằng hai mẫu số khác nhau

Ở `J4`, lấy trung bình có kiểm tra không có quan sát số:

```excel
=IF(J3=0,NA(),AVERAGEIFS($E$2:$E$12,$B$2:$B$12,$H$2,$C$2:$C$12,$H$3,$D$2:$D$12,$H$4))
```

Ở `J5`, tính **tỷ lệ có dữ liệu số**:

```excel
=IF(J2=0,NA(),J3/J2)
```

Ở `J6`, đếm **dòng phù hợp nhưng không có giá trị số**:

```excel
=J2-J3
```

Ở `J7`, hiển thị trạng thái kiểm tra theo ngưỡng minh họa:

```excel
=IF(J2=0,"Không có đơn trong phạm vi",IF(J3=0,"Chưa có số hợp lệ",IF(J5<$H$5,"Cần kiểm tra dữ liệu","Đủ ngưỡng minh họa")))
```

Kết quả tổng hợp:

| Ô chỉ số | Ý nghĩa | Kết quả mẫu |
| --- | --- | ---: |
| `J2` | Tổng đơn khớp điều kiện | **8** |
| `J3` | Đơn có `ProcessingDays` dạng số | **5** |
| `J4` | Số ngày xử lý trung bình của đơn **có dữ liệu số** | **2,2 ngày** |
| `J5` | Tỷ lệ quan sát có dữ liệu số | **62,5%** |
| `J6` | Đơn chưa có giá trị số | **3** |
| `J7` | Cảnh báo so ngưỡng 90% | **Cần kiểm tra dữ liệu** |

`NA()` trong công thức cho ra `#N/A` có chủ đích khi **không có mẫu số**; khi đưa vào biểu đồ hoặc giao diện, có thể dùng chỉ báo riêng hoặc lớp trình bày để hiển thị “Chưa có dữ liệu”. Không nên đổi thành `0`: 0 ngày là một **kết quả số có ý nghĩa**, còn mẫu không tồn tại là một trạng thái khác.

Đặc biệt, `IFERROR(AVERAGEIFS(...),0)` có thể che **không có quan sát, lỗi nguồn hoặc lỗi công thức** thành 0. Nếu cần chặn lỗi khi xuất báo cáo, hãy giữ một trường **trạng thái chất lượng** riêng và phân loại nguyên nhân, không dùng một giá trị 0 cho mọi lỗi.

## 5. Bốn thử nghiệm để hiểu ảnh hưởng của ô trống

Đây là phần cốt lõi để phát hiện **mẫu số thay đổi**. Hãy sao chép bảng `Orders` sang một worksheet thực hành riêng **nếu muốn thử thay đổi ô**, để không phá dữ liệu gốc.

### Thử nghiệm A — giữ 0 là giá trị hợp lệ

Các đơn O102 và O109 có `ProcessingDays = 0`, thể hiện xử lý trong ngày theo định nghĩa của ví dụ. Chúng **được tính**:

```text
Tử số = 2 + 0 + 4 + 0 + 5 = 11
Mẫu số = 5 giá trị số
Trung bình = 11 / 5 = 2,2 ngày
```

Nếu người dùng **loại 0** với tiêu chí bổ sung như `">0"`, kết quả sẽ là `(2+4+5)/3 ≈ 3,67 ngày`. Đây là chỉ số **“thời gian trung bình của đơn mất hơn 0 ngày”**, không còn là KPI ban đầu. Việc loại 0 chỉ hợp lý khi KPI chủ đích yêu cầu và được đặt tên rõ.

### Thử nghiệm B — điền mọi giá trị thiếu bằng 0

Giả sử ai đó điền **0** vào E4, E9 và E12 thay vì để thiếu (tức biến cả text và công thức rỗng thành 0). Khi đó:

```text
Tổng ngày = 2 + 0 + 0 + 4 + 0 + 0 + 5 + 0 = 11
Số quan sát số = 8
Trung bình mới = 11 / 8 = 1,375 ngày
```

KPI giảm từ **2,2 xuống 1,375 ngày** chỉ vì thay đổi cách điền ô, **không chứng minh vận hành nhanh hơn**. Tỷ lệ bao phủ dạng số sẽ thành **100%**, nhưng đó là 100% **sau khi áp giả định gán thiếu = 0**, không phải 100% số liệu thật đã được thu thập.

Nếu nghiệp vụ có chính sách ước lượng (*imputation*) hợp lệ, phải ghi rõ phương pháp, phiên bản, số dòng được ước lượng và ảnh hưởng đến KPI; không được trộn dữ liệu đo thật với giá trị tự điền mà không đánh dấu.

### Thử nghiệm C — chỉ có thêm một giá trị hợp lệ

Giả sử O103 được xác minh thực tế xử lý trong **3 ngày** và E4 được cập nhật từ trống thật thành số **3**, còn hai dòng thiếu khác giữ nguyên:

- Tổng số ngày tăng từ 11 lên **14**.
- Mẫu số số hợp lệ tăng từ 5 lên **6**.
- Trung bình mới là `14/6 ≈ 2,33 ngày`.
- Độ bao phủ tăng từ `5/8=62,5%` lên `6/8=75%`.

Nhận định chính xác là **“Có thêm một quan sát được xác minh; trung bình trên các quan sát có số đổi thành 2,33 ngày”**, không tự tuyên bố hiệu suất xấu đi. Khi dữ liệu thiếu không ngẫu nhiên (ví dụ các đơn xử lý chậm thường chưa ghi ngày hoàn tất), trung bình từ những đơn có số có thể **bị lệch so với toàn bộ đơn**, kể cả khi công thức Excel chính xác.

### Thử nghiệm D — xóa toàn bộ các giá trị số trong phạm vi

Nếu cả năm ô số hợp lệ của nhóm Bắc–WEB–Hoàn tất trở thành trống/text, mẫu số của `AVERAGEIFS` bằng **0**. Hàm có thể trả lỗi **`#DIV/0!`**; công thức kiểm tra tại J4 hiển thị trạng thái `#N/A` có chủ đích.

Đừng coi đây là **thời gian xử lý bằng 0 ngày** hoặc báo cáo “đạt mục tiêu thời gian”. Trường hợp này phải được phân loại **không đủ dữ liệu để tính KPI**. Đối với KPI có rủi ro cao, có thể ngừng công bố số hiện tại và sử dụng kỳ đã kiểm chứng gần nhất với ghi chú về độ trễ.

## 6. Vì sao ô trống và công thức trả về chuỗi rỗng phải được kiểm tra riêng?

Trong bảng tính thực tế, một cột `ProcessingDays` có thể được tạo bằng `IF`, `XLOOKUP`, Power Query hoặc thao tác nhập tay. Hai ô **nhìn như nhau** có thể mang trạng thái khác nhau:

| Loại ô | Ví dụ | `ISBLANK` | `ISNUMBER` | Cần xử lý |
| --- | --- | --- | --- | --- |
| Trống thật | E4 không có giá trị/công thức | TRUE | FALSE | Kiểm tra chưa nạp hay không áp dụng |
| Công thức trả `""` | E12 chứa `=IF(FALSE,3,"")` | FALSE | FALSE | Tìm lý do công thức không tạo số |
| Chuỗi dấu cách | `" "` | FALSE | FALSE | Làm sạch text; không nhầm với trống |
| Văn bản `N/A` | E9 chứa `N/A` dạng text | FALSE | FALSE | Phân loại chưa có số hoặc không áp dụng |
| Số 0 | E3 chứa số `0` | FALSE | TRUE | Giữ nếu nghiệp vụ xác nhận hợp lệ |
| Chuỗi `"0"` | Nhập với dấu nháy đầu hoặc kiểu Text | FALSE | FALSE | Cần đổi kiểu có kiểm tra |
| `#N/A` dạng lỗi | `=NA()` | FALSE | FALSE theo phép kiểm tra kiểu, nhưng công thức khác có thể lan lỗi | Cách ly/điều tra, không lặng lẽ thay 0 |

Có thể tạo thêm cột chẩn đoán `ValueQuality` ở `I2` (không làm thay đổi bảng nguồn) và sao chép đến `I12`:

```excel
=IF(ISERROR(E2),"ERROR",IF(ISNUMBER(E2),"NUMERIC",IF(ISBLANK(E2),"BLANK",IF(E2="","EMPTY_TEXT","TEXT"))))
```

Kết quả mong đợi: O103 = `BLANK`, O108 = `TEXT`, O111 = `EMPTY_TEXT`, O102/O109 = `NUMERIC`. Thứ tự kiểm tra quan trọng: `ISBLANK` được xét **trước** `E2=""`, nên ô trống thật không bị gọi nhầm là chuỗi rỗng.

**Lưu ý về lỗi:** các hàm tính trung bình và tổng có thể báo lỗi nếu trong vùng dữ liệu có lỗi Excel. Dù `ISNUMBER` dùng để xác định kiểu, nó không thay thế quá trình **phát hiện lỗi, sửa dữ liệu đầu vào và xác minh bộ quy tắc làm sạch**. Không dùng `IFERROR(...,0)` trong cột gốc chỉ để làm đẹp dashboard.

### 6.1. N/A, không áp dụng và chưa thu thập không phải một trạng thái

Khi một giá trị không tồn tại, cần xác nhận **lý do**:

- **Chưa thu thập/đang chờ cập nhật:** chỉ số chưa đầy đủ, cần cập nhật hoặc cảnh báo.
- **Không áp dụng:** một loại đơn không có quy trình xử lý tương ứng; có thể loại khỏi mẫu **nếu định nghĩa mẫu số cho phép**.
- **Lỗi hoặc nhập sai:** cần cách ly và sửa; không thể coi là mẫu bằng 0.
- **Số 0 hợp lệ:** có đo lường và kết quả bằng 0, được đưa vào trung bình.

Nếu nhập tất cả bốn tình huống thành ô trống hoặc số `0`, báo cáo không thể phân biệt **chất lượng dữ liệu** với **hiệu suất nghiệp vụ**. Trong hệ thống BI trưởng thành, nên có thêm trường `value_status` hoặc cờ chất lượng, thay vì bắt người dùng suy đoán ý nghĩa từ một ô Excel.

## 7. Dùng AVERAGEIFS với nhiều tiêu chí và khoảng ngày

Người dùng có thể muốn tính trung bình theo **tháng, vùng, kênh và trạng thái**. Vì cột `CompletedDate` ở G là ngày Excel thật, có thể bổ sung hai điều kiện biên kỳ:

```excel
=AVERAGEIFS($E$2:$E$12,
            $B$2:$B$12,$H$2,
            $C$2:$C$12,$H$3,
            $D$2:$D$12,$H$4,
            $G$2:$G$12,">="&DATE(2026,11,1),
            $G$2:$G$12,"<"&DATE(2026,12,1))
```

**Kết quả vẫn là 2,2** vì mọi dòng mẫu thuộc tháng 11/2026. Cách lọc **`>= ngày đầu tháng`** và **`< ngày đầu tháng kế tiếp`** tạo khoảng nửa mở `[01/11,01/12)`. Nó phù hợp khi dữ liệu có cả thành phần giờ, tránh bỏ mất các giao dịch vào cuối ngày 30/11.

Nếu dùng `"<=30/11/2026"` trực tiếp trên dữ liệu ngày giờ có cả giờ phút, có thể loại các giao dịch sau **00:00 của ngày 30/11** nếu kiểu dữ liệu lưu timestamp. Khi nguồn thực tế có UTC, cần chuẩn hóa ngày theo **múi giờ nghiệp vụ** trước khi áp tiêu chí Excel; định dạng hiển thị `dd/mm/yyyy` không tự giải quyết chuyển đổi múi giờ.

### 7.1. Tiêu chí động và ký tự đại diện

Hàm hỗ trợ toán tử như `">="&K2`, `"<"&K3`, hoặc tiêu chí khớp text. Với tiêu chí kiểu text, cần lưu ý:

- Các so sánh text của họ `AVERAGEIFS` nhìn chung **không phân biệt chữ hoa/thường**; không được dựa vào đó để phân biệt hai mã nghiệp vụ chỉ khác kiểu chữ.
- Ký tự `*` và `?` có ý nghĩa **wildcard** trong tiêu chí text. Nếu cần khớp dấu `*`/`?` theo nghĩa ký tự thật, dùng quy tắc escape với `~` theo tài liệu Excel.
- Giá trị `"Bắc "` có khoảng trắng ở cuối không nên được xem là cùng dữ liệu chuẩn với `"Bắc"`. Nên làm sạch mã/nhãn trong một bảng nguồn hoặc Power Query thay vì thêm điều kiện đoán.
- Không tự chuyển text như `"N/A"`, `"0"` hoặc `"2 ngày"` sang số bằng công thức mù quáng; cần quy tắc parse có kiểm thử và giữ bản gốc khi cần truy vết.

### 7.2. Dùng bảng Excel (Excel Table) để vùng tự mở rộng

Với dữ liệu định kỳ, chọn A1:G12 rồi **Insert → Table** (hoặc `Ctrl+T`), xác nhận có header. Đặt tên bảng **`tblOrders`**. Cột `IsNumeric` là cột tính toán:

```excel
=ISNUMBER([@ProcessingDays])
```

Công thức trung bình bằng structured references:

```excel
=AVERAGEIFS(tblOrders[ProcessingDays],tblOrders[Region],$H$2,tblOrders[Channel],$H$3,tblOrders[Status],$H$4)
```

Đếm giá trị số hợp lệ:

```excel
=COUNTIFS(tblOrders[Region],$H$2,tblOrders[Channel],$H$3,tblOrders[Status],$H$4,tblOrders[IsNumeric],TRUE)
```

Ưu điểm: khi thêm dòng vào bảng, vùng structured reference thường mở rộng theo; tránh công thức `$E$2:$E$12` không bao gồm các dòng nạp mới. Nhưng phải kiểm tra **cột có đúng kiểu**, không có hàng tổng (*Total Row*) lẫn vào tính toán và không nối dữ liệu bị trùng từ các nguồn khác nhau.

### 7.3. Tham số phân cách trong các bản Excel

Ví dụ dùng **tên hàm tiếng Anh** và dấu phẩy `,` giữa tham số. Một số cài đặt Excel dùng dấu chấm phẩy `;`; khi đó cần thay **dấu phân cách đối số**, không đổi ý nghĩa công thức. Ví dụ:

```excel
=AVERAGEIFS(E2:E12;B2:B12;"Bắc";C2:C12;"WEB";D2:D12;"Hoàn tất")
```

Giá trị hiển thị cũng phụ thuộc định dạng vùng: **2,2** thường có dấu phẩy thập phân trong thiết lập tiếng Việt, nhưng có thể hiển thị **2.2** trong thiết lập dùng dấu chấm.

## 8. Kiểm tra nhóm nhỏ và tránh trung bình của trung bình

Một lỗi khác thường xuất hiện khi đội BI tính `AVERAGEIFS` riêng cho từng vùng rồi lấy `AVERAGE` của các kết quả vùng, bất chấp số đơn mỗi vùng khác nhau.

Từ bảng dữ liệu mẫu:

- **Bắc – WEB – Hoàn tất**: 5 quan sát số, tổng **11 ngày**, trung bình `11/5 = 2,2`.
- **Nam – WEB – Hoàn tất**: 1 quan sát số (O106 = 6), tổng **6 ngày**, trung bình **6**.
- **Tất cả vùng – WEB – Hoàn tất**: 6 quan sát số, tổng **17 ngày**, trung bình `17/6 ≈ 2,8333 ngày`.

Nếu lấy trung bình giản đơn `(2,2 + 6) / 2`, kết quả là **4,1 ngày** — **sai** cho chỉ số trung bình theo đơn của toàn kênh WEB vì Bắc có 5 quan sát còn Nam chỉ có 1.

Công thức đúng là **trung bình có trọng số theo số quan sát số**:

\[
\overline{x}_{\mathrm{WEB}}=
\frac{(2{,}2\times5)+(6\times1)}{5+1}
=\frac{17}{6}\approx2{,}8333\text{ ngày}.
\]

Trong Excel, có thể tính trực tiếp từ dữ liệu dòng:

```excel
=AVERAGEIFS($E$2:$E$12,$C$2:$C$12,"WEB",$D$2:$D$12,"Hoàn tất")
```

Hoặc nếu chỉ có bảng tổng hợp thì phải lưu **tổng thời gian xử lý** và **số quan sát số** của từng nhóm, sau đó tính `SUM(tổng thời gian)/SUM(số quan sát)`. Không lấy trung bình của các trung bình nhóm khi số quan sát khác nhau. Tương tự, tỷ lệ chuyển đổi, AOV hay giá trị đơn trung bình phải tính lại từ **tử số và mẫu số phù hợp** khi thay đổi mức tổng hợp.

### 8.1. AVERAGEIFS không tự thay thế logic nghiệp vụ

Ví dụ một chỉ số “thời gian xử lý đơn trung bình” có thể có nhiều định nghĩa:

- **Chỉ đơn hoàn tất** hay gồm đơn hủy?
- **Ngày lịch** hay ngày làm việc?
- **Tính số 0** cho đơn xử lý trong ngày hay ghi nhận dưới một đơn vị khác?
- **Loại đơn chờ xử lý** khỏi mẫu hay coi là thiếu dữ liệu?
- **Đo tới lúc giao hàng**, lúc đóng gói hay lúc hệ thống duyệt đơn?

Khi các nhóm sử dụng các định nghĩa khác nhau, hai `AVERAGEIFS` đều có thể đúng cú pháp nhưng không thể so trực tiếp. Phải ghi rõ định nghĩa KPI, nguồn, loại đơn đủ điều kiện và thời điểm chốt trước khi công bố.

## 9. Kiểm tra dữ liệu ẩn, filter và trạng thái nguồn

`AVERAGEIFS` làm việc trên **toàn vùng tham chiếu phù hợp điều kiện**; nó không tự giới hạn ở các dòng người dùng đang nhìn thấy sau khi ẩn/filter bảng như một phép tổng hợp chỉ trên dòng hiển thị. Khi người dùng lọc Excel Table để chỉ thấy Bắc–WEB, công thức vẫn nên có tiêu chí Bắc–WEB rõ; đừng giả định việc ẩn các dòng khác thay đổi định nghĩa KPI.

Nếu cần tính trung bình **chỉ trên những dòng đang hiển thị**, đó là yêu cầu khác. Một số hàm như `SUBTOTAL` hoặc `AGGREGATE` có cơ chế tương tác với dòng lọc/ẩn, nhưng không phải phép thay thế trực tiếp `AVERAGEIFS` nhiều tiêu chí. Có thể dùng cột phụ biểu thị dòng hợp lệ/hiển thị và một giải pháp đã kiểm thử, hoặc thay đổi lựa chọn qua các ô tiêu chí. Phải ghi rõ dashboard đang tính theo **phạm vi filter của giao diện** hay theo **toàn tập dữ liệu đã phê duyệt**.

### 9.1. Kỳ chưa hoàn tất không thể được xem là một tập đầy đủ

Giả sử bảng chứa các đơn tháng 11 nhưng API mới nạp đến ngày 20/11, trong khi chỉ số cần cả tháng. `AVERAGEIFS` sẽ tính trung bình **những đơn có số đã tải**, chứ **không báo** rằng toàn kỳ còn thiếu. Tháng đang nạp có thể có đặc điểm khác tháng đã chốt, nên kết quả không nên gắn nhãn “trung bình tháng 11” như một KPI cuối cùng.

Hãy bổ sung một bảng kiểm soát nguồn/kỳ:

| Trường kiểm soát | Ví dụ | Cách dùng |
| --- | --- | --- |
| `source_period` | 11/2026 | Kỳ nghiệp vụ |
| `coverage_status` | COMPLETE / INCOMPLETE | Đã hoàn tất nạp và đối soát chưa |
| `data_as_of` | 20/11/2026 23:59 | Dữ liệu thực tế bao phủ đến đâu |
| `last_successful_refresh` | 21/11/2026 07:30 | Pipeline làm mới gần nhất |
| `quality_rate` | 62,5% quan sát có số | Biết độ thiếu riêng của trường xử lý |
| `owner` | Nhóm vận hành đơn hàng | Ai chịu trách nhiệm xử lý |

**Hai điều kiện độc lập** cần kiểm tra: **kỳ nguồn đã hoàn tất** và **trường KPI có đủ giá trị số hợp lệ**. Kỳ có trạng thái COMPLETE vẫn có thể chỉ đạt 62,5% chất lượng cho cột thời gian xử lý. Ngược lại, 100% dòng đã tải có số không chứng minh API đã trả đủ mọi đơn của kỳ.

## 10. Tạo báo cáo Excel an toàn cho chỉ số trung bình

Một bố cục gọn có thể gồm:

| Thành phần dashboard | Nội dung | Lưu ý |
| --- | --- | --- |
| Ô chọn `H2:H4` | Vùng, kênh, trạng thái | Dùng Data Validation để tránh gõ sai từ điển |
| KPI chính | **2,2 ngày/đơn có số** | Không đặt tên “trung bình mọi đơn” khi có 3/8 dòng thiếu |
| Chỉ số chất lượng | **5/8 = 62,5%** | Hiển thị cùng KPI, ngưỡng được duyệt |
| Cảnh báo | **3 đơn không có giá trị số** | Cho phép drill vào O103, O108, O111 |
| Ngữ cảnh nguồn | Kỳ, thời điểm nạp/chốt, định nghĩa KPI | Không giấu trạng thái nguồn vào tooltip |
| Chi tiết | Danh sách đơn lỗi và lý do | Có thể mở sheet kiểm tra và truy ngược dữ liệu |

**Tiêu đề khuyến nghị:** “Bắc · WEB · Đơn hoàn tất: thời gian xử lý trung bình **2,2 ngày trên 5 đơn có số** (độ bao phủ **62,5%**, cần kiểm tra 3 đơn thiếu)”. Tiêu đề vừa nêu kết quả vừa bảo vệ người đọc khỏi hiểu nhầm mẫu số.

### 10.1. Checklist nghiệm thu bảng tính

1. Dải `average_range` và mọi `criteria_range` cùng kích thước, không vô tình gồm header hoặc hàng tổng.
2. Điều kiện vùng/kênh/trạng thái đúng từ điển và đúng grain đơn; không có bản ghi trùng ID.
3. Hai giá trị `0` hợp lệ được tính vào trung bình; ô trống, `N/A`, `""` không bị biến thành số 0.
4. Có **cả COUNTIFS khớp phạm vi** và **đếm ISNUMBER khớp phạm vi** để lộ số quan sát thực tế.
5. `AVERAGEIFS = tổng các giá trị số đủ điều kiện / số giá trị số đủ điều kiện` trong bộ dữ liệu mẫu.
6. Khi không có quan sát số, hiển thị trạng thái chưa đủ thay vì `0`; nếu có lỗi nguồn phải được điều tra.
7. Thời gian ngày, khoảng kỳ, số 0 và số lưu dạng text được kiểm tra kiểu dữ liệu.
8. Số trung bình toàn hệ thống được tính lại theo dòng/tử số-mẫu số, không trung bình giản đơn các trung bình vùng.
9. Nếu dùng Excel Table, thêm dòng mới vẫn mở rộng vùng; refresh và filter không làm sai phạm vi KPI.
10. Báo cáo có `data_as_of`, trạng thái hoàn tất, phiên bản quy tắc và người chịu trách nhiệm đối soát.

### 10.2. Ca kiểm thử ranh giới

| Thử nghiệm | Kết quả kỳ vọng |
| --- | --- |
| Giữ dữ liệu gốc | 8 đơn phù hợp, 5 giá trị số, trung bình **2,2**, độ bao phủ **62,5%** |
| Đổi `H2=Nam` và giữ WEB/Hoàn tất | 1 đơn, trung bình **6** |
| Đổi `H3=STORE` và giữ Bắc/Hoàn tất | 1 đơn, trung bình **3** |
| Đổi `H4=Hủy` và giữ Bắc/WEB | 1 đơn, trung bình **8**; đây là nhóm nghiệp vụ **khác** |
| Chỉ nhóm không có đơn hoặc không có giá trị số | Không trả `0` giả; có trạng thái không đủ mẫu |
| Đổi E4 từ trống thành số `3` | 6 giá trị số, trung bình **≈2,33**, bao phủ **75%** |
| Nhập `"0"` dạng text ở E3 | `ISNUMBER(E3)=FALSE`; mẫu số giảm, báo dữ liệu cần chuẩn hóa |
| Nạp thêm một đơn mới ngoài hàng 12 | Excel Table mở rộng; công thức vùng cố định cần được rà soát |
| Kỳ nguồn chuyển từ COMPLETE sang INCOMPLETE | Không công bố số trung bình như kỳ đã chốt chỉ vì công thức còn trả số |

## 11. Bài thực hành và phần tự đối chiếu

**Tình huống độc lập:** Một bộ phận chăm sóc khách hàng muốn tính **thời gian phản hồi đầu tiên** theo kênh và ưu tiên. Mỗi ticket có ID duy nhất; đơn vị phút. Có 9 ticket trong kỳ đã đối soát, trong đó `0` nghĩa là phản hồi ngay (giá trị hợp lệ). Dữ liệu giả định:

| Ticket | Kênh | Ưu tiên | `FirstResponseMinutes` |
| --- | --- | --- | --- |
| T01 | CHAT | Cao | **4** |
| T02 | CHAT | Cao | **0** |
| T03 | CHAT | Cao | *(ô trống thật)* |
| T04 | CHAT | Cao | **8** |
| T05 | EMAIL | Cao | **12** |
| T06 | CHAT | Thấp | **20** |
| T07 | CHAT | Cao | `N/A` dạng text |
| T08 | CHAT | Cao | **6** |
| T09 | CHAT | Cao | Công thức trả `""` |

Giả sử các cột lần lượt là `A=Ticket`, `B=Channel`, `C=Priority`, `D=FirstResponseMinutes`, dữ liệu ở hàng 2:10. Hãy giải quyết:

1. Viết công thức `AVERAGEIFS` tính phản hồi trung bình của kênh **CHAT**, ưu tiên **Cao**.
2. Đếm **tất cả ticket** khớp hai tiêu chí, đếm **ticket có giá trị số** bằng cột phụ `ISNUMBER` rồi tính tỷ lệ bao phủ.
3. Tính trung bình nếu người xử lý **sai** khi thay tất cả giá trị thiếu của nhóm bằng `0`. Giải thích vì sao kết quả mới không phản ánh cải thiện thực tế.
4. Nếu ticket T03 được xác minh có thời gian phản hồi **10 phút**, cập nhật mẫu số, trung bình và tỷ lệ bao phủ.
5. Nêu bốn điều kiện cần có trước khi đưa KPI lên dashboard định kỳ, bao gồm ngữ nghĩa số 0, kỳ hoàn tất, dữ liệu text và cỡ mẫu.
6. Giải thích vì sao không nên tính trung bình tổng kênh CHAT bằng cách lấy trung bình giản đơn giữa nhóm Cao và nhóm Thấp.

**Tự đối chiếu sau khi tự làm:**

- Ticket CHAT–Cao: **T01, T02, T03, T04, T07, T08, T09** = **7 ticket**. Có **4 giá trị số** là `4, 0, 8, 6`; tổng **18 phút**, trung bình **`18/4=4,5 phút`**. Tỷ lệ bao phủ **`4/7≈57,14%`**; ba ticket thiếu giá trị số.
- Công thức nếu số liệu ở cột D:

  ```excel
  =AVERAGEIFS($D$2:$D$10,$B$2:$B$10,"CHAT",$C$2:$C$10,"Cao")
  ```

  Cột phụ E: `=ISNUMBER(D2)` sao chép xuống; đếm giá trị số bằng `COUNTIFS` kết hợp kênh, ưu tiên và E=TRUE.
- Nếu đổi ba trường hợp thiếu thành số **0**, trung bình thành `18/7≈2,5714 phút`. Số giảm chỉ do **gán thiếu=0**, không có thêm bằng chứng thời gian phản hồi.
- Nếu T03 được cập nhật hợp lệ thành **10 phút**, tổng là `18+10=28`, có **5 giá trị số**, trung bình **`28/5=5,6 phút`** và độ bao phủ **`5/7≈71,43%`**.
- Điều kiện phát hành tối thiểu: xác nhận KPI “phản hồi đầu tiên”, số 0 là hợp lệ, kỳ đã nạp/đối soát đủ, text và ô lỗi được xử lý minh bạch, mẫu số được hiển thị và ngưỡng dữ liệu thiếu có người phê duyệt.
- Nhóm CHAT–Thấp có T06 = **20 phút** (một giá trị số), còn CHAT–Cao có bốn giá trị số trung bình **4,5 phút**. Trung bình tất cả CHAT (chưa sửa thiếu) là `(18+20)/(4+1)=7,6 phút`, **không phải `(4,5+20)/2=12,25 phút`**.

**Ghi nhớ:** `AVERAGEIFS` lọc các dòng theo điều kiện nhưng **mẫu số của số trung bình chỉ gồm các quan sát dạng số**. Số **0** được tính, còn ô trống/text không phải số có thể làm **mẫu số nhỏ hơn số dòng khớp điều kiện**. Luôn đặt `AVERAGEIFS` cạnh số dòng phù hợp, số giá trị số hợp lệ, tỷ lệ bao phủ và trạng thái nguồn; không biến dữ liệu thiếu thành 0 chỉ để báo cáo trông đầy đủ.
