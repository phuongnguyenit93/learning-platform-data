# Dùng tham số để thay đổi ngưỡng cảnh báo và kỳ so sánh

## 1. Khi nào nên dùng tham số?

Một dashboard doanh thu thường có những giả định mà người xem muốn thay đổi trong lúc phân tích: ngưỡng doanh thu tối thiểu để cảnh báo, tháng cần xem, hoặc kỳ được dùng làm mốc so sánh. Nếu mỗi lần thay đổi giả định đều phải sửa công thức hoặc tạo một worksheet mới, báo cáo sẽ khó bảo trì và người dùng khó tự kiểm tra kịch bản.

Trong Tableau, **parameter (tham số)** là một giá trị do người dùng hoặc người thiết kế cung cấp cho workbook. Calculated field có thể đọc giá trị tham số để thay đổi kết quả tính toán. Ví dụ:

- Thay đổi ngưỡng doanh thu từ 1.000.000 lên 1.200.000 VND để xem vùng nào cần chú ý.
- Chọn tháng 03/2026 làm kỳ hiện tại.
- Chọn so sánh với tháng trước hoặc cùng tháng năm trước.

Tham số không tự lọc dữ liệu chỉ vì người dùng thay đổi giá trị. Nó chỉ ảnh hưởng tới kết quả khi được sử dụng trong calculated field, reference line, filter hoặc một hành động phù hợp.

Trong **BUSINESS_INTELLIGENCE**, báo cáo cần chuẩn hóa chỉ số và hỗ trợ người quản lý đánh giá hiệu quả kinh doanh theo các giả định rõ ràng. Bài học thuộc chương **Trường tính toán Tableau**, tập trung dùng tham số để thay đổi ngưỡng cảnh báo và kỳ so sánh mà không phải viết lại calculated field.

Sau bài học, người học có thể:

1. Phân biệt parameter với filter.
2. Tạo tham số số, ngày và chuỗi trong Tableau.
3. Dùng tham số trong calculated field để xác định trạng thái cảnh báo.
4. Dùng tham số chọn kỳ so sánh để thay đổi measure đối chiếu.
5. Tính chênh lệch tuyệt đối và phần trăm thay đổi.
6. Hiển thị parameter control trên worksheet hoặc dashboard.
7. Kiểm tra trường hợp không có dữ liệu so sánh hoặc mẫu số bằng 0.
8. Xác minh kết quả bằng bộ dữ liệu và các giá trị tham số khác nhau.

## 2. Dữ liệu mẫu và định nghĩa chỉ số

Tình huống: nhóm BI theo dõi doanh thu theo vùng và tháng. Người dùng muốn chọn một tháng, thay đổi ngưỡng cảnh báo doanh thu theo vùng và chọn một trong hai kỳ so sánh:

- **Tháng trước**.
- **Cùng tháng năm trước**.

Để bài học tập trung vào tham số và calculated field, dữ liệu đã được tổng hợp sẵn ở grain **một dòng cho mỗi vùng trong mỗi tháng**. Trường OrderMonth luôn là ngày đầu tháng.

```csv
OrderMonth,RegionCode,SalesVND
2025-02-01,BAC,900000
2025-02-01,NAM,1200000
2025-02-01,TRUNG,800000
2025-03-01,BAC,1000000
2025-03-01,NAM,1300000
2025-03-01,TRUNG,900000
2026-02-01,BAC,1100000
2026-02-01,NAM,1250000
2026-02-01,TRUNG,950000
2026-03-01,BAC,850000
2026-03-01,NAM,1500000
2026-03-01,TRUNG,1000000
```

### 2.1. Grain và kiểu dữ liệu

| Trường | Ý nghĩa | Kiểu dữ liệu |
| --- | --- | --- |
| OrderMonth | Ngày đầu tháng ghi nhận doanh thu | Date |
| RegionCode | Mã vùng BAC, NAM hoặc TRUNG | String |
| SalesVND | Doanh thu tháng theo vùng | Number (whole) |

Không cộng dữ liệu này với một bảng giao dịch chi tiết nếu chưa xác định grain và quy tắc kết hợp. Mỗi dòng ở đây đã là tổng doanh thu của một vùng trong một tháng.

### 2.2. Số kiểm soát nguồn

| Tháng | Bắc | Nam | Trung | Tổng |
| --- | ---: | ---: | ---: | ---: |
| 02/2025 | 900.000 | 1.200.000 | 800.000 | 2.900.000 |
| 03/2025 | 1.000.000 | 1.300.000 | 900.000 | 3.200.000 |
| 02/2026 | 1.100.000 | 1.250.000 | 950.000 | 3.300.000 |
| 03/2026 | 850.000 | 1.500.000 | 1.000.000 | 3.350.000 |

Đơn vị của mọi giá trị là VND. Các tổng này là mốc đối chiếu khi thay đổi tham số.

## 3. Kết nối dữ liệu và tạo calculated field cơ sở

1. Mở Tableau Desktop và kết nối tới file CSV hoặc nhập dữ liệu mẫu.
2. Đặt tên nguồn dữ liệu là `Regional Monthly Sales`.
3. Kiểm tra `OrderMonth` là Date, `RegionCode` là String và `SalesVND` là Number (Whole).
4. Mở một worksheet mới.

Tạo calculated field **Month Start**:

```tableau
DATETRUNC('month', [OrderMonth])
```

Tạo calculated field **Monthly Sales**:

```tableau
SUM([SalesVND])
```

Kéo `RegionCode` vào Rows và `Monthly Sales` vào Text. Không đặt filter tháng ở bước này; trước tiên kiểm tra mỗi vùng và tổng dữ liệu khớp bảng kiểm soát.

## 4. Tạo tham số chọn tháng và ngưỡng cảnh báo

### 4.1. Tham số pSelectedMonth

Tham số này xác định tháng hiện tại cần phân tích.

1. Trong Data pane, mở menu và chọn **Create Parameter**.
2. Đặt Name là `pSelectedMonth`.
3. Data type: **Date**.
4. Current value: `2026-03-01`.
5. Allowable values: **List**.
6. Thêm các ngày đầu tháng có trong dữ liệu: `2025-02-01`, `2025-03-01`, `2026-02-01`, `2026-03-01`.
7. Chọn OK.
8. Nhấp phải tham số và chọn **Show Parameter** để hiển thị control.

Dùng ngày đầu tháng làm giá trị tham số giúp so sánh tháng nhất quán. Nếu cho người dùng chọn một ngày bất kỳ trong tháng, công thức vẫn chuẩn hóa về ngày đầu tháng bằng `DATETRUNC`.

### 4.2. Tham số pAlertThreshold

Tham số này xác định mức doanh thu tối thiểu cần đạt ở từng vùng:

1. Chọn **Create Parameter**.
2. Name: `pAlertThreshold`.
3. Data type: **Integer**.
4. Current value: `1000000`.
5. Allowable values: **Range**.
6. Minimum: `500000`.
7. Maximum: `2000000`.
8. Step size: `100000`.
9. Chọn OK, sau đó **Show Parameter**.

Quy tắc nghiệp vụ trong bài: vùng có doanh thu tháng được chọn **nhỏ hơn** ngưỡng sẽ có trạng thái `Cần chú ý`. Nếu doanh thu bằng đúng ngưỡng, trạng thái là `Đạt ngưỡng`.

## 5. Dùng tham số ngưỡng trong calculated field cảnh báo

### 5.1. Tạo doanh thu của tháng được chọn

Tạo calculated field **Sales Selected Month**:

```tableau
IF [Month Start] = DATETRUNC('month', [pSelectedMonth]) THEN
    [SalesVND]
END
```

Đây là calculated field ở mức dòng. Với những dòng thuộc tháng đang chọn, trường trả về doanh thu; những tháng khác trả về NULL. Khi đưa vào view, dùng `SUM` để tổng hợp theo vùng hoặc toàn bộ dữ liệu.

Tạo calculated field **Sales Selected Month Total**:

```tableau
SUM([Sales Selected Month])
```

### 5.2. Tạo trạng thái cảnh báo

Tạo calculated field **Alert Status**:

```tableau
IF ISNULL(SUM([Sales Selected Month])) THEN
    "Không có dữ liệu"
ELSEIF SUM([Sales Selected Month]) < [pAlertThreshold] THEN
    "Cần chú ý"
ELSE
    "Đạt ngưỡng"
END
```

Đưa `RegionCode` vào Rows, `Sales Selected Month Total` và `Alert Status` vào Text. Kéo `Alert Status` vào Color để phân biệt các trạng thái.

Với tháng 03/2026 và ngưỡng 1.000.000 VND:

| Vùng | Doanh thu | Trạng thái |
| --- | ---: | --- |
| BAC | 850.000 | Cần chú ý |
| NAM | 1.500.000 | Đạt ngưỡng |
| TRUNG | 1.000.000 | Đạt ngưỡng |

### 5.3. Thay đổi ngưỡng và quan sát kết quả

Thử thay `pAlertThreshold`:

| Ngưỡng | BAC | NAM | TRUNG |
| ---: | --- | --- | --- |
| 900.000 | Cần chú ý | Đạt ngưỡng | Đạt ngưỡng |
| 1.000.000 | Cần chú ý | Đạt ngưỡng | Đạt ngưỡng |
| 1.100.000 | Cần chú ý | Đạt ngưỡng | Cần chú ý |
| 1.600.000 | Cần chú ý | Cần chú ý | Cần chú ý |

Tham số chỉ thay đổi điều kiện tính toán; không sửa dữ liệu nguồn. Khi người xem đổi ngưỡng, calculated field được tính lại theo giá trị mới.

Tạo thêm calculated field **Threshold Label** để hiển thị giả định đang dùng:

```tableau
"Ngưỡng cảnh báo: "
+ STR([pAlertThreshold])
+ " VND"
```

Đưa trường này vào một worksheet dạng Text rồi đặt cạnh tiêu đề dashboard để người xem không hiểu nhầm trạng thái cảnh báo.

## 6. Tạo tham số chọn kỳ so sánh

### 6.1. Tham số pComparisonPeriod

Tạo parameter:

1. Name: `pComparisonPeriod`.
2. Data type: **String**.
3. Allowable values: **List**.
4. Thêm hai giá trị chính xác:
   - `Tháng trước`
   - `Cùng tháng năm trước`
5. Current value: `Tháng trước`.
6. Chọn OK và **Show Parameter**.

Đây là tham số dạng danh sách. Người dùng chọn một giá trị, calculated field sẽ quyết định measure nào được dùng làm kỳ so sánh.

### 6.2. Tạo doanh thu tháng trước

Tạo calculated field **Sales Previous Month**:

```tableau
IF [Month Start] =
    DATEADD('month', -1, DATETRUNC('month', [pSelectedMonth]))
THEN
    [SalesVND]
END
```

### 6.3. Tạo doanh thu cùng tháng năm trước

Tạo calculated field **Sales Same Month Last Year**:

```tableau
IF [Month Start] =
    DATEADD('year', -1, DATETRUNC('month', [pSelectedMonth]))
THEN
    [SalesVND]
END
```

Hai calculated field trên cũng trả về giá trị ở mức dòng và được tổng hợp trong view bằng `SUM`.

### 6.4. Tạo measure kỳ so sánh động

Tạo calculated field **Sales Comparison Period**:

```tableau
CASE [pComparisonPeriod]
WHEN "Tháng trước" THEN
    SUM([Sales Previous Month])
WHEN "Cùng tháng năm trước" THEN
    SUM([Sales Same Month Last Year])
END
```

Tham số `pComparisonPeriod` quyết định nhánh CASE được sử dụng. Không cần tạo hai dashboard hoặc hai bộ KPI riêng cho hai kiểu so sánh.

## 7. Tính chênh lệch và tỷ lệ thay đổi

### 7.1. Chênh lệch tuyệt đối

Tạo calculated field **Sales Change**:

```tableau
[Sales Selected Month Total] - [Sales Comparison Period]
```

Kết quả dương nghĩa là doanh thu tháng đang chọn cao hơn kỳ so sánh; kết quả âm nghĩa là thấp hơn.

### 7.2. Phần trăm thay đổi

Tạo calculated field **Sales Change %**:

```tableau
IF ISNULL([Sales Comparison Period])
    OR [Sales Comparison Period] = 0
THEN
    NULL
ELSE
    [Sales Change] / [Sales Comparison Period]
END
```

Định dạng trường này là **Percentage** với hai chữ số thập phân.

Không thay NULL bằng 0% một cách tự động. Nếu không có dữ liệu ở kỳ so sánh hoặc kỳ so sánh bằng 0, tỷ lệ tăng trưởng không có mẫu số hợp lệ. Dashboard nên thể hiện `Không có cơ sở so sánh` hoặc để trống theo quy ước nghiệp vụ.

### 7.3. Nhãn kỳ so sánh

Tạo calculated field **Comparison Label**:

```tableau
CASE [pComparisonPeriod]
WHEN "Tháng trước" THEN "So với tháng trước"
WHEN "Cùng tháng năm trước" THEN "So với cùng tháng năm trước"
END
```

Có thể tạo nhãn đầy đủ cho dashboard:

```tableau
"Tháng "
+ STR(MONTH([pSelectedMonth]))
+ "/"
+ STR(YEAR([pSelectedMonth]))
+ " | "
+ [Comparison Label]
```

Đưa nhãn vào tiêu đề hoặc subtitle để người xem luôn biết kỳ hiện tại và kỳ so sánh đang được chọn.

## 8. Đối chiếu kết quả khi thay đổi tham số

Chọn:

- `pSelectedMonth = 2026-03-01`.
- `pAlertThreshold = 1000000`.

### 8.1. Chọn so sánh với tháng trước

Khi `pComparisonPeriod = Tháng trước`:

| Vùng | Tháng 03/2026 | Tháng 02/2026 | Chênh lệch | Thay đổi |
| --- | ---: | ---: | ---: | ---: |
| BAC | 850.000 | 1.100.000 | -250.000 | -22,73% |
| NAM | 1.500.000 | 1.250.000 | +250.000 | +20,00% |
| TRUNG | 1.000.000 | 950.000 | +50.000 | +5,26% |
| **Tổng** | **3.350.000** | **3.300.000** | **+50.000** | **+1,52%** |

### 8.2. Chọn so sánh với cùng tháng năm trước

Khi `pComparisonPeriod = Cùng tháng năm trước`:

| Vùng | Tháng 03/2026 | Tháng 03/2025 | Chênh lệch | Thay đổi |
| --- | ---: | ---: | ---: | ---: |
| BAC | 850.000 | 1.000.000 | -150.000 | -15,00% |
| NAM | 1.500.000 | 1.300.000 | +200.000 | +15,38% |
| TRUNG | 1.000.000 | 900.000 | +100.000 | +11,11% |
| **Tổng** | **3.350.000** | **3.200.000** | **+150.000** | **+4,69%** |

### 8.3. Chọn tháng không có dữ liệu kỳ trước

Thử `pSelectedMonth = 2026-02-01` và `pComparisonPeriod = Tháng trước`. Bộ dữ liệu mẫu không có tháng 01/2026 nên:

- Doanh thu tháng 02/2026 vẫn là 3.300.000 VND.
- Doanh thu tháng trước là NULL.
- Sales Change và Sales Change % không có giá trị so sánh hợp lệ.

Đổi `pComparisonPeriod` sang `Cùng tháng năm trước`: doanh thu tháng 02/2025 là 2.900.000 VND; chênh lệch là +400.000 VND, tương đương +13,79%.

Trường hợp này giúp kiểm tra dashboard không hiển thị 0% tăng trưởng khi thực tế thiếu dữ liệu kỳ đối chiếu.

## 9. Đưa tham số vào dashboard

### 9.1. Tạo worksheet cảnh báo

Tạo worksheet **Cảnh báo theo vùng**:

1. Kéo `RegionCode` vào Rows.
2. Kéo `Sales Selected Month Total` vào Text.
3. Kéo `Alert Status` vào Color và Text.
4. Định dạng `Sales Selected Month Total` theo VND.
5. Kiểm tra trạng thái khi thay `pAlertThreshold`.

### 9.2. Tạo worksheet so sánh

Tạo worksheet **So sánh kỳ**:

- Rows: `RegionCode`.
- Measure: `Sales Selected Month Total`.
- Measure: `Sales Comparison Period`.
- Measure: `Sales Change`.
- Measure: `Sales Change %`.

Có thể dùng bar chart để đặt hai kỳ cạnh nhau và dùng màu hoặc nhãn cho phần chênh lệch. Đảm bảo tên measure và tiêu đề thể hiện rõ kỳ hiện tại, kỳ so sánh.

### 9.3. Hiển thị parameter controls

Trên dashboard:

1. Thêm worksheet Cảnh báo theo vùng và So sánh kỳ.
2. Từ menu của worksheet hoặc Data pane, hiển thị control `pSelectedMonth`.
3. Hiển thị control `pAlertThreshold`.
4. Hiển thị control `pComparisonPeriod`.
5. Đặt các control cạnh tiêu đề hoặc trong khu vực điều khiển.
6. Đưa `Threshold Label` và nhãn kỳ so sánh vào dashboard.
7. Thử thay đổi từng tham số và xác nhận tất cả worksheet có sử dụng tham số đều cập nhật.

Parameter là giá trị dùng chung ở cấp workbook. Một tham số có thể được sử dụng bởi nhiều worksheet; thay đổi control sẽ cập nhật calculated field tham chiếu tới nó trên các sheet đó.

## 10. Phân biệt parameter với filter và lưu ý khi sử dụng

| Đặc điểm | Parameter | Filter |
| --- | --- | --- |
| Giá trị | Một giá trị tại một thời điểm (hoặc một giá trị được chọn từ danh sách) | Một tập giá trị được giữ lại trong dữ liệu |
| Tác động | Chỉ ảnh hưởng nơi công thức/đối tượng tham chiếu tham số | Lọc các mark/dòng theo trường được lọc |
| Tự lọc dữ liệu | Không, trừ khi được dùng trong calculated field hoặc filter logic | Có |
| Phạm vi | Có thể dùng chung giữa nhiều worksheet trong workbook | Phụ thuộc cách đặt filter và áp dụng cho sheet |
| Ví dụ | Chọn ngưỡng 1.000.000 VND | Chỉ giữ RegionCode = BAC |

### 10.1. Tham số không thay thế filter

Nếu người dùng thay `pSelectedMonth` nhưng worksheet không có calculated field tham chiếu tới tham số, dữ liệu trong worksheet sẽ không đổi. Muốn lọc các dòng hiển thị theo tham số, có thể tạo Boolean calculated field:

```tableau
[Month Start] = DATETRUNC('month', [pSelectedMonth])
```

Kéo trường này vào Filters và giữ `True`. Tuy nhiên, nếu dashboard cần so sánh cả tháng trước hoặc cùng tháng năm trước, không áp dụng filter này lên toàn bộ dữ liệu nguồn trước khi tính các kỳ so sánh; làm vậy sẽ loại mất dòng của kỳ đối chiếu. Trong mẫu bài học, các calculated field có điều kiện theo từng kỳ được dùng để giữ dữ liệu cần thiết cho cả hai phía.

### 10.2. Thay đổi allowable values

Nếu thêm tháng mới vào nguồn, cập nhật danh sách allowable values của `pSelectedMonth`. Nếu danh sách tháng thay đổi thường xuyên, có thể cân nhắc parameter động (dynamic parameter) nếu phiên bản Tableau và nguồn dữ liệu hỗ trợ. Dù dùng danh sách tĩnh hay động, vẫn cần kiểm tra kỳ so sánh có dữ liệu.

### 10.3. Không dùng tham số để che giấu định nghĩa KPI

Ngưỡng cảnh báo là giả định do người dùng chọn; cần ghi rõ đơn vị, phạm vi và điều kiện so sánh. Nếu ngưỡng khác nhau theo vùng hoặc ngành hàng, một tham số đơn lẻ có thể không phù hợp; khi đó cần bảng mục tiêu có khóa nghiệp vụ hoặc logic KPI riêng.

## 11. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Thay ngưỡng nhưng trạng thái không đổi | Alert Status chưa tham chiếu `pAlertThreshold` hoặc control đang ẩn/khác tham số | Mở calculated field và xác nhận đúng parameter |
| Mọi vùng có cùng trạng thái | View thiếu RegionCode hoặc calculated field bị FIXED LOD không phù hợp | Thêm RegionCode vào view và kiểm tra LOD |
| Chọn kỳ so sánh nhưng số liệu không đổi | CASE dùng sai chuỗi hoặc worksheet không dùng Sales Comparison Period | Kiểm tra giá trị parameter và field trên sheet |
| Tỷ lệ thay đổi là NULL | Không có dữ liệu kỳ trước hoặc mẫu số bằng 0 | Kiểm tra Sales Comparison Period |
| Kỳ hiện tại bị lặp doanh thu | Dữ liệu có nhiều dòng ngoài grain đã giả định hoặc measure được tổng hợp sai | Kiểm tra grain và số dòng theo tháng/vùng |
| Chọn tháng nhưng sheet khác không đổi | Sheet không tham chiếu parameter hoặc đang dùng filter riêng | Kiểm tra calculated field trên từng sheet |
| Tháng mới không xuất hiện trong control | Allowable values là List tĩnh chưa cập nhật | Thêm ngày đầu tháng hoặc cấu hình dynamic parameter |
| Ngưỡng bằng doanh thu vẫn báo động | Dùng <= trong khi quy tắc yêu cầu chỉ cảnh báo khi nhỏ hơn | Kiểm tra toán tử < trong Alert Status |

Quy trình điều tra:

1. Xác nhận giá trị đang hiển thị trên từng parameter control.
2. Mở calculated field tham chiếu parameter để kiểm tra tên và kiểu dữ liệu.
3. Kiểm tra grain và filter của worksheet.
4. Kiểm tra kỳ hiện tại và kỳ so sánh có trong nguồn hay không.
5. Đối chiếu tổng theo vùng với bảng kiểm soát.
6. Kiểm tra NULL/0 trước khi diễn giải tỷ lệ tăng trưởng.

## 12. Bài thực hành: xây dựng dashboard cảnh báo và so sánh động

**Tình huống:** nhóm BI có bảng doanh thu theo tháng và vùng ở phần 2. Quản lý muốn tự thay tháng cần xem, ngưỡng cảnh báo doanh thu theo vùng và cách chọn kỳ so sánh. Dashboard cần hiển thị doanh thu hiện tại, doanh thu kỳ đối chiếu, chênh lệch và trạng thái cảnh báo.

**Yêu cầu:**

1. Nạp dữ liệu, kiểm tra grain một dòng/vùng/tháng và tạo `Month Start`, `Monthly Sales`.
2. Tạo `pSelectedMonth` với bốn ngày đầu tháng có trong dữ liệu.
3. Tạo `pAlertThreshold` từ 500.000 đến 2.000.000, bước 100.000 VND.
4. Tạo `pComparisonPeriod` với hai lựa chọn Tháng trước và Cùng tháng năm trước.
5. Tạo calculated field doanh thu tháng hiện tại, tháng trước và cùng tháng năm trước.
6. Tạo `Alert Status`, `Sales Comparison Period`, `Sales Change` và `Sales Change %`.
7. Tạo hai worksheet cảnh báo và so sánh, đưa ba parameter controls vào dashboard.
8. Kiểm tra tháng 03/2026 với ngưỡng 1.000.000 và lần lượt chọn hai kỳ so sánh.
9. Đổi ngưỡng thành 1.100.000 và ghi lại vùng thay đổi trạng thái.
10. Chọn tháng 02/2026 với kỳ so sánh Tháng trước; giải thích vì sao tỷ lệ thay đổi để trống.

### 12.1. Phần tự đối chiếu

- Tháng 03/2026: **3.350.000 VND**.
- So với tháng 02/2026: **3.300.000 VND**, tăng **50.000 VND / 1,52%**.
- So với tháng 03/2025: **3.200.000 VND**, tăng **150.000 VND / 4,69%**.
- Ngưỡng 1.000.000: BAC cảnh báo; NAM và TRUNG đạt ngưỡng.
- Ngưỡng 1.100.000: BAC và TRUNG cảnh báo; NAM đạt ngưỡng.
- Tháng 02/2026 so với tháng trước: không có dữ liệu tháng 01/2026 trong nguồn, nên kỳ so sánh và tỷ lệ thay đổi là NULL.
- Tháng 02/2026 so với tháng 02/2025: tăng từ 2.900.000 lên 3.300.000 VND, chênh lệch **400.000 VND / 13,79%**.

**Ghi nhớ:** Parameter cho phép người dùng thay đổi giả định của workbook. Dùng tham số số để điều chỉnh ngưỡng cảnh báo, tham số ngày để chọn tháng và tham số chuỗi để chọn kỳ so sánh. Calculated field phải tham chiếu rõ các tham số, xử lý trường hợp thiếu dữ liệu hoặc mẫu số bằng 0, đồng thời hiển thị ngưỡng và kỳ đang dùng để người xem hiểu đúng kết quả.
