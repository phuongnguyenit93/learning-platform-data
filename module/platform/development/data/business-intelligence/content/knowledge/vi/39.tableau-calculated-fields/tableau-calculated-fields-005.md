# Tính thời gian xử lý với DATEPART, DATETRUNC và DATEDIFF

Một doanh nghiệp muốn biết đơn hàng thường được xử lý trong bao lâu, tháng nào có thời gian hoàn tất dài nhất và tỷ lệ đơn vượt SLA có tăng hay không. Dữ liệu lưu thời điểm tạo đơn và thời điểm hoàn tất, nhưng nếu chỉ trừ hai cột ngày thì người phân tích có thể nhầm số ngày lịch với số giờ thực tế, hoặc nhóm tháng theo ngày giao dịch thay vì theo tháng chuẩn.

Trong chương **Trường tính toán Tableau** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn dùng ba hàm ngày quan trọng: **DATEPART**, **DATETRUNC** và **DATEDIFF**. DATEPART trích xuất thành phần của ngày như năm, tháng hoặc tuần; DATETRUNC đưa một thời điểm về đầu kỳ tương ứng; DATEDIFF đếm số ranh giới đơn vị thời gian giữa hai mốc. Người học sẽ áp dụng các hàm để phân tích thời gian xử lý đơn hàng, so sánh SLA, nhóm dữ liệu theo ngày/tuần/tháng và tránh nhầm lẫn giữa số ranh giới ngày với thời lượng thực tế.

> **Nguyên tắc:** DATEPART trả lời “mốc này thuộc thành phần nào?”, DATETRUNC trả lời “đầu kỳ của mốc này là ngày nào?”, còn DATEDIFF trả lời “đã đi qua bao nhiêu ranh giới của đơn vị thời gian?”. Chọn đúng hàm theo câu hỏi nghiệp vụ trước khi xây calculated field.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích mục đích và cú pháp của DATEPART, DATETRUNC và DATEDIFF.
2. Trích xuất năm, quý, tháng, tuần, ngày và giờ từ một trường Date/DateTime.
3. Chuẩn hóa ngày giao dịch về đầu ngày, đầu tuần, đầu tháng hoặc đầu quý.
4. Tính số ranh giới ngày, tháng, quý hoặc giờ giữa hai mốc thời gian.
5. Phân biệt số ranh giới thời gian với thời lượng đã trôi qua.
6. Xây dựng calculated field cho thời gian xử lý đơn hàng và kiểm tra SLA.
7. Xử lý giá trị NULL, mốc thời gian đảo ngược và dữ liệu DateTime.
8. Kiểm soát ngày bắt đầu tuần và các quy ước lịch tài chính.
9. Kiểm tra kết quả trên worksheet và đối soát với một số bản ghi mẫu.

## 2. Tình huống và dữ liệu mẫu

Một bộ phận vận hành muốn theo dõi thời gian từ lúc đơn được tạo đến lúc đơn hoàn tất. Bảng Orders có độ hạt một dòng cho mỗi đơn hàng:

| OrderID | OrderCreatedAt | OrderCompletedAt | Branch | SLAHours |
|---|---|---|---|---:|
| O1001 | 03/01/2025 09:15 | 03/01/2025 11:45 | HCM | 4 |
| O1002 | 03/01/2025 23:50 | 04/01/2025 00:10 | HCM | 2 |
| O1003 | 05/01/2025 10:00 | 07/01/2025 09:00 | Hanoi | 24 |
| O1004 | 31/01/2025 16:00 | 02/02/2025 10:00 | Hanoi | 48 |
| O1005 | 01/02/2025 08:30 | NULL | HCM | 8 |

Các cột OrderCreatedAt và OrderCompletedAt là DateTime. Dấu thời gian trong bảng được hiểu theo cùng múi giờ nghiệp vụ; ví dụ không có bước chuyển UTC sang giờ địa phương.

Các câu hỏi phân tích:

- Đơn được tạo trong năm, quý, tháng nào?
- Đơn thuộc tuần nào nếu tuần bắt đầu vào thứ Hai?
- Mỗi đơn đi qua bao nhiêu ranh giới ngày?
- Thời lượng thực tế từ tạo đến hoàn tất là bao nhiêu giờ?
- Đơn nào vượt SLA?
- Làm sao nhóm nhiều ngày về cùng một tháng để so sánh doanh thu hoặc số đơn?

## 3. DATEPART — trích xuất thành phần thời gian

DATEPART trả về một số nguyên đại diện cho thành phần được chọn từ một giá trị ngày hoặc thời gian.

### 3.1. Cú pháp

~~~text
DATEPART(date_part, date, [start_of_week])
~~~

Trong đó:

- date_part: thành phần cần lấy, ví dụ year, quarter, month, week, day, weekday, hour, minute hoặc second.
- date: trường Date/DateTime hoặc biểu thức ngày cần phân tích.
- start_of_week: tùy chọn để xác định ngày đầu tuần khi date_part là tuần hoặc thứ trong tuần.

DATEPART trả về số, không phải nhãn văn bản. Ví dụ DATEPART('month', [OrderCreatedAt]) trả về 1 cho tháng 1 và 2 cho tháng 2.

### 3.2. Trích xuất năm và tháng

Calculated field **Created Year**:

~~~tableau
DATEPART('year', [OrderCreatedAt])
~~~

Calculated field **Created Month Number**:

~~~tableau
DATEPART('month', [OrderCreatedAt])
~~~

Calculated field **Created Quarter**:

~~~tableau
DATEPART('quarter', [OrderCreatedAt])
~~~

Với dữ liệu mẫu:

| OrderID | Created Year | Created Quarter | Created Month Number |
|---|---:|---:|---:|
| O1001 | 2025 | 1 | 1 |
| O1002 | 2025 | 1 | 1 |
| O1003 | 2025 | 1 | 1 |
| O1004 | 2025 | 1 | 1 |
| O1005 | 2025 | 1 | 2 |

Tháng 1 có số 1, tháng 2 có số 2. Nếu dùng số tháng làm nhãn hiển thị, cần thêm năm khi dữ liệu trải qua nhiều năm; nếu không, tháng 1 của nhiều năm sẽ bị gộp.

### 3.3. Trích xuất ngày và giờ

Calculated field **Created Day Number**:

~~~tableau
DATEPART('day', [OrderCreatedAt])
~~~

Calculated field **Created Hour**:

~~~tableau
DATEPART('hour', [OrderCreatedAt])
~~~

Calculated field **Created Weekday**:

~~~tableau
DATEPART('weekday', [OrderCreatedAt], 'monday')
~~~

Tham số monday làm rõ quy ước bắt đầu tuần cho phép tính weekday. Nếu không chỉ định, kết quả tuần/thứ có thể phụ thuộc thiết lập ngày đầu tuần của workbook, nguồn dữ liệu hoặc môi trường.

DATEPART('day', ...) trả ngày trong tháng, không phải số ngày kể từ đầu năm. Nếu cần số thứ tự ngày trong năm, dùng trường lịch đã được chuẩn hóa ở nguồn hoặc xác minh date part tương ứng có được connector đang dùng hỗ trợ.

### 3.4. Dùng DATEPART để tạo khóa nhóm

Có thể tạo khóa tháng dạng số để sắp xếp:

~~~tableau
DATEPART('year', [OrderCreatedAt]) * 100
    + DATEPART('month', [OrderCreatedAt])
~~~

Kết quả:

| Thời điểm | Khóa YYYYMM |
|---|---:|
| 03/01/2025 | 202501 |
| 31/01/2025 | 202501 |
| 01/02/2025 | 202502 |

Khóa này phù hợp để sắp xếp hoặc nối dữ liệu đã chuẩn hóa theo năm-tháng. Nếu cần một giá trị Date thực sự để dùng trên trục thời gian, DATETRUNC('month', ...) thường phù hợp hơn.

## 4. DATETRUNC — đưa thời điểm về đầu kỳ

DATETRUNC giữ lại cấp thời gian được chọn và đặt các cấp nhỏ hơn về đầu kỳ. Ví dụ, DATETRUNC('month', [OrderCreatedAt]) trả về ngày đầu tháng tại thời điểm 00:00:00.

### 4.1. Cú pháp

~~~text
DATETRUNC(date_part, date, [start_of_week])
~~~

Các date part thường dùng:

- year: đầu năm.
- quarter: đầu quý.
- month: đầu tháng.
- week: đầu tuần.
- day: đầu ngày.
- hour: đầu giờ.
- minute: đầu phút.

### 4.2. Chuẩn hóa về đầu tháng

Calculated field **Order Month**:

~~~tableau
DATETRUNC('month', [OrderCreatedAt])
~~~

Ví dụ:

| OrderCreatedAt | Order Month |
|---|---|
| 03/01/2025 09:15 | 01/01/2025 00:00 |
| 31/01/2025 16:00 | 01/01/2025 00:00 |
| 01/02/2025 08:30 | 01/02/2025 00:00 |

Hai đơn trong tháng 1 có cùng giá trị Order Month. Trường này có thể dùng làm dimension tháng trên Rows/Columns hoặc làm khóa nhóm trong phép tổng hợp.

### 4.3. Chuẩn hóa về đầu ngày, quý và năm

Calculated field **Order Day**:

~~~tableau
DATETRUNC('day', [OrderCreatedAt])
~~~

Calculated field **Order Quarter**:

~~~tableau
DATETRUNC('quarter', [OrderCreatedAt])
~~~

Calculated field **Order Year**:

~~~tableau
DATETRUNC('year', [OrderCreatedAt])
~~~

Các giá trị đầu kỳ là kiểu ngày/giờ, do đó có thể sắp xếp theo thời gian và tránh việc mỗi ngày trong cùng tháng tạo thành một nhóm riêng.

### 4.4. Chuẩn hóa về đầu tuần

Nếu doanh nghiệp quy ước tuần bắt đầu vào thứ Hai:

~~~tableau
DATETRUNC('week', [OrderCreatedAt], 'monday')
~~~

Ví dụ các thời điểm thứ Hai đến Chủ nhật trong cùng một tuần sẽ được đưa về ngày thứ Hai của tuần đó. Khi so sánh tuần giữa workbook, database và hệ thống kế toán, phải thống nhất:

- Ngày bắt đầu tuần.
- Quy tắc tuần đầu năm.
- Có dùng ISO week hay tuần lịch riêng của doanh nghiệp.
- Múi giờ trước khi xác định ngày.

Không suy ra số tuần chỉ từ DATEPART('week', ...) nếu chưa thống nhất quy tắc tuần.

### 4.5. DATETRUNC khác DATEPART như thế nào?

| Hàm | Ví dụ | Kết quả | Kiểu kết quả |
|---|---|---|---|
| DATEPART('month', [OrderCreatedAt]) | 31/01/2025 16:00 | 1 | Số nguyên |
| DATETRUNC('month', [OrderCreatedAt]) | 31/01/2025 16:00 | 01/01/2025 00:00 | Date/DateTime |

DATEPART hữu ích cho phân loại như tháng số 1, quý 1 hoặc giờ 16. DATETRUNC hữu ích khi cần gom các ngày về cùng một kỳ thời gian mà vẫn giữ trường ngày có thể sắp xếp theo thứ tự.

## 5. DATEDIFF — đếm ranh giới giữa hai mốc

DATEDIFF trả về số ranh giới của đơn vị thời gian đã đi qua từ mốc bắt đầu đến mốc kết thúc. Hàm này không mặc định đo thời lượng thực tế theo giờ/phút với độ chính xác liên tục.

### 5.1. Cú pháp

~~~text
DATEDIFF(date_part, start_date, end_date, [start_of_week])
~~~

Trong đó:

- date_part: đơn vị cần đếm, ví dụ year, quarter, month, week, day, hour, minute hoặc second.
- start_date: mốc bắt đầu.
- end_date: mốc kết thúc.
- start_of_week: tùy chọn khi tính theo tuần.

Thứ tự hai mốc rất quan trọng. Đổi chỗ start_date và end_date có thể làm kết quả đổi dấu.

### 5.2. Tính số ngày lịch giữa hai mốc

Calculated field **Processing Day Boundaries**:

~~~tableau
DATEDIFF(
    'day',
    [OrderCreatedAt],
    [OrderCompletedAt]
)
~~~

Kết quả theo dữ liệu mẫu:

| OrderID | Tạo lúc | Hoàn tất lúc | DATEDIFF('day') |
|---|---|---|---:|
| O1001 | 03/01 09:15 | 03/01 11:45 | 0 |
| O1002 | 03/01 23:50 | 04/01 00:10 | 1 |
| O1003 | 05/01 10:00 | 07/01 09:00 | 2 |
| O1004 | 31/01 16:00 | 02/02 10:00 | 2 |

O1002 chỉ mất 20 phút theo thời gian thực nhưng DATEDIFF('day') trả 1 vì hai mốc nằm ở hai ngày lịch khác nhau. O1004 đi qua ranh giới ngày 1/2 và 2/2 nên kết quả là 2.

### 5.3. Tính số ranh giới tháng và năm

~~~tableau
DATEDIFF(
    'month',
    [OrderCreatedAt],
    [OrderCompletedAt]
)
~~~

~~~tableau
DATEDIFF(
    'year',
    [OrderCreatedAt],
    [OrderCompletedAt]
)
~~~

Đơn O1004 được tạo ngày 31/01 và hoàn tất ngày 02/02:

- DATEDIFF('day') = 2.
- DATEDIFF('month') = 1.
- DATEDIFF('year') = 0.

Kết quả tháng bằng 1 vì đã đi qua ranh giới đầu tháng 2, không có nghĩa thời lượng là trọn một tháng.

### 5.4. Tính số giờ hoặc phút

Nếu cần ước lượng thời lượng theo giờ, có thể dùng:

~~~tableau
DATEDIFF(
    'second',
    [OrderCreatedAt],
    [OrderCompletedAt]
) / 3600.0
~~~

Calculated field **Processing Minutes**:

~~~tableau
DATEDIFF(
    'minute',
    [OrderCreatedAt],
    [OrderCompletedAt]
)
~~~

Với O1002:

- Số ranh giới ngày = 1.
- Số phút = 20.
- Số giờ = 20 / 60 = 0,3333 giờ.

Đây là lý do không dùng DATEDIFF('day') để thay thế thời lượng SLA tính bằng giờ.

### 5.5. Độ chính xác và ranh giới

DATEDIFF đếm ranh giới đơn vị. Với hai mốc cùng ngày nhưng cách nhau gần 24 giờ, DATEDIFF('day') vẫn có thể bằng 0 nếu chưa đi qua nửa đêm. Ngược lại, hai mốc cách nhau vài phút nhưng nằm hai ngày khác nhau có thể cho kết quả 1.

Nếu nghiệp vụ cần thời lượng thực tế:

- Chọn đơn vị nhỏ hơn phù hợp như second hoặc minute.
- Chia để đổi sang giờ/ngày thập phân.
- Kiểm tra độ chính xác của kiểu DateTime ở nguồn.
- Xác định múi giờ và quy tắc daylight saving nếu nguồn có sử dụng.
- Không làm tròn trước khi so sánh SLA.

## 6. Tính thời gian xử lý đơn hàng

Định nghĩa thời gian xử lý phải rõ ràng trước khi tạo calculated field. Trong ví dụ này, thời gian xử lý là thời lượng liên tục từ OrderCreatedAt đến OrderCompletedAt, tính theo giờ lịch.

### 6.1. Thời lượng xử lý theo giờ

Calculated field **Processing Hours**:

~~~tableau
IF ISNULL([OrderCreatedAt])
    OR ISNULL([OrderCompletedAt])
    OR [OrderCompletedAt] < [OrderCreatedAt]
THEN
    NULL
ELSE
    DATEDIFF(
        'second',
        [OrderCreatedAt],
        [OrderCompletedAt]
    ) / 3600.0
END
~~~

Giải thích:

1. Nếu thiếu một trong hai mốc, không thể tính thời gian xử lý.
2. Nếu thời điểm hoàn tất nhỏ hơn thời điểm tạo, dữ liệu có vấn đề và không nên trả thời lượng âm như một kết quả hợp lệ.
3. DATEDIFF('second') đếm số ranh giới giây.
4. Chia 3600 để đổi giây thành giờ.

Với dữ liệu mẫu:

| OrderID | Processing Hours |
|---|---:|
| O1001 | 2,5 |
| O1002 | 0,3333 |
| O1003 | 47 |
| O1004 | 42 |
| O1005 | NULL — chưa hoàn tất |

### 6.2. Tính thời gian xử lý theo phút

Nếu SLA được theo dõi theo phút:

~~~tableau
IF ISNULL([OrderCreatedAt])
    OR ISNULL([OrderCompletedAt])
    OR [OrderCompletedAt] < [OrderCreatedAt]
THEN
    NULL
ELSE
    DATEDIFF(
        'second',
        [OrderCreatedAt],
        [OrderCompletedAt]
    ) / 60.0
END
~~~

Dùng đơn vị giây rồi chia 60 giúp tránh việc làm tròn về số phút nguyên trước khi tính. Nếu doanh nghiệp chấp nhận độ chính xác theo phút nguyên, có thể dùng DATEDIFF('minute') trực tiếp.

### 6.3. Tính thời gian theo ngày lịch

Nếu KPI được định nghĩa là số lần chuyển ngày lịch:

~~~tableau
DATEDIFF(
    'day',
    DATETRUNC('day', [OrderCreatedAt]),
    DATETRUNC('day', [OrderCompletedAt])
)
~~~

Kết quả trả lời “đơn đi qua bao nhiêu ranh giới ngày”, không phải “đơn mất bao nhiêu giờ”. Đặt tên measure rõ như **Số ngày lịch đã đi qua** để tránh hiểu nhầm.

## 7. Kiểm tra SLA

Giả sử SLAHours là số giờ tối đa cho phép để hoàn tất đơn. Tạo calculated field **SLA Status**:

~~~tableau
IF ISNULL([Processing Hours]) THEN
    "Chưa hoàn tất hoặc thiếu thời gian"
ELSEIF [Processing Hours] <= [SLAHours] THEN
    "Đạt SLA"
ELSE
    "Vượt SLA"
END
~~~

Với dữ liệu mẫu:

| OrderID | Processing Hours | SLAHours | SLA Status |
|---|---:|---:|---|
| O1001 | 2,5 | 4 | Đạt SLA |
| O1002 | 0,3333 | 2 | Đạt SLA |
| O1003 | 47 | 24 | Vượt SLA |
| O1004 | 42 | 48 | Đạt SLA |
| O1005 | NULL | 8 | Chưa hoàn tất hoặc thiếu thời gian |

### 7.1. Tính số giờ vượt SLA

~~~tableau
IF ISNULL([Processing Hours])
    OR ISNULL([SLAHours])
THEN
    NULL
ELSEIF [Processing Hours] > [SLAHours] THEN
    [Processing Hours] - [SLAHours]
ELSE
    0
END
~~~

### 7.2. SLA theo giờ lịch và giờ làm việc

DATEDIFF('hour') hoặc phép đổi từ giây sang giờ đo thời gian liên tục. Hàm không tự loại cuối tuần, ngày nghỉ, giờ ngoài ca hoặc thời gian tạm dừng.

Nếu SLA chỉ tính giờ làm việc:

- Cần bảng lịch làm việc theo chi nhánh hoặc bộ phận.
- Cần danh sách ngày nghỉ và giờ mở cửa.
- Xác định rõ thời điểm bắt đầu/kết thúc được tính.
- Tính phần giao nhau giữa khoảng xử lý và các khoảng làm việc.

Không gọi Processing Hours là Business Hours nếu chưa áp dụng lịch làm việc.

## 8. Kết hợp DATEPART và DATETRUNC để phân tích theo kỳ

Hai hàm thường được dùng cùng nhau: DATEPART tạo thuộc tính phân loại, DATETRUNC tạo mốc ngày chuẩn để nhóm.

### 8.1. Nhóm số đơn theo tháng

Calculated field **Order Month**:

~~~tableau
DATETRUNC('month', [OrderCreatedAt])
~~~

Trong worksheet:

1. Kéo Order Month vào Columns.
2. Kéo COUNTD(OrderID) vào Rows.
3. Chọn biểu đồ đường hoặc cột.
4. Định dạng nhãn tháng theo MMM YYYY để tránh gộp tháng giữa nhiều năm.

### 8.2. Nhóm thời gian xử lý trung bình theo tháng tạo đơn

Dùng Order Month ở Columns và AVG(Processing Hours) ở Rows. Khi đó mỗi đơn được phân nhóm theo tháng tạo đơn, nhưng thời lượng được tính đến thời điểm hoàn tất.

Nếu muốn phân tích theo tháng hoàn tất, tạo trường khác:

~~~tableau
DATETRUNC('month', [OrderCompletedAt])
~~~

Hai góc nhìn trả lời câu hỏi khác nhau:

- Tháng tạo đơn: nhóm theo cohort đơn được tiếp nhận.
- Tháng hoàn tất: nhóm theo thời điểm công việc được giải quyết.

Không dùng chung một trường tháng cho cả hai câu hỏi nếu nghiệp vụ cần phân biệt.

### 8.3. So sánh cùng tháng qua nhiều năm

DATEPART('month', [OrderCreatedAt]) có thể dùng làm trục mùa vụ từ tháng 1 đến tháng 12. Nhưng khi dùng riêng trường này, tháng 1 của 2024 và tháng 1 của 2025 sẽ nằm cùng một nhóm.

Nếu cần so sánh từng tháng cụ thể, dùng DATETRUNC('month', [OrderCreatedAt]) hoặc kết hợp DATEPART('year') và DATEPART('month').

## 9. Tuần, quý và lịch tài chính

### 9.1. Xác định tuần bắt đầu vào thứ Hai

Tạo **Week Start**:

~~~tableau
DATETRUNC(
    'week',
    [OrderCreatedAt],
    'monday'
)
~~~

Tạo **Week Number**:

~~~tableau
DATEPART(
    'week',
    [OrderCreatedAt],
    'monday'
)
~~~

Khi so sánh số tuần giữa năm, cần xác nhận quy tắc tuần đầu tiên của năm. Một số tổ chức dùng ISO week, một số dùng tuần lịch bắt đầu vào Chủ nhật hoặc thứ Hai nhưng có quy tắc tuần đầu năm khác ISO.

### 9.2. Đầu quý theo lịch

~~~tableau
DATETRUNC('quarter', [OrderCreatedAt])
~~~

DATEPART('quarter', [OrderCreatedAt]) trả số quý 1 đến 4 theo lịch dương. DATETRUNC('quarter', ...) trả ngày bắt đầu quý lịch tương ứng.

### 9.3. Năm tài chính không bắt đầu vào tháng 1

Nếu năm tài chính bắt đầu vào tháng 4, không tự giả định DATEPART('year') hoặc DATETRUNC('quarter') sẽ khớp với mọi quy ước tài chính của doanh nghiệp. Kiểm tra thiết lập fiscal year start của trường ngày trong Tableau và xác nhận cách các hàm/visual diễn giải fiscal date part trong workbook.

Nếu doanh nghiệp dùng lịch 4-4-5 hoặc kỳ kế toán riêng:

- Tạo dimension calendar/fiscal period ở nguồn hoặc trong mô hình dữ liệu.
- Có FiscalYear, FiscalPeriod, FiscalQuarter và PeriodStartDate.
- Nối dữ liệu giao dịch với kỳ tài chính đã chuẩn hóa.
- Dùng DATETRUNC cho tháng/tuần lịch khi cần phân tích lịch dương.
- Dùng khóa kỳ tài chính khi báo cáo theo kỳ kế toán.

Không dùng DATEDIFF('month') để thay thế việc đếm kỳ tài chính nếu mỗi kỳ không trùng một tháng dương lịch.

## 10. NULL, kiểu dữ liệu và chất lượng thời gian

### 10.1. Xử lý mốc NULL

Nếu OrderCompletedAt là NULL vì đơn chưa hoàn tất, DATEDIFF trả NULL. Không thay NULL bằng TODAY() một cách vô điều kiện nếu KPI yêu cầu thời gian xử lý của đơn đã hoàn tất; làm như vậy sẽ trộn thời gian đang mở với thời gian hoàn tất.

Nếu cần theo dõi tuổi của đơn đang mở, tạo calculated field riêng:

~~~tableau
IF ISNULL([OrderCreatedAt]) THEN
    NULL
ELSEIF ISNULL([OrderCompletedAt]) THEN
    DATEDIFF(
        'second',
        [OrderCreatedAt],
        NOW()
    ) / 3600.0
ELSE
    DATEDIFF(
        'second',
        [OrderCreatedAt],
        [OrderCompletedAt]
    ) / 3600.0
END
~~~

Tên trường nên thể hiện đây là tuổi đơn tính đến thời điểm hiện tại, ví dụ **Open Order Age Hours**. Kết quả thay đổi theo thời điểm truy vấn và có thể khác giữa extract refresh và live connection.

### 10.2. Phân biệt Date và DateTime

- Date chỉ chứa ngày, không có giờ.
- DateTime chứa ngày và thời điểm trong ngày.
- Nếu chuyển DateTime sang Date, phần giờ bị loại bỏ.
- DATEDIFF('day') trên DateTime đếm ranh giới ngày, không phải số chu kỳ 24 giờ trọn vẹn.

Trước khi tính SLA, xác nhận kiểu dữ liệu và mức chính xác ở nguồn. Nếu dữ liệu bị làm tròn đến phút, không diễn giải kết quả đến mili giây.

### 10.3. Múi giờ

Nếu hệ thống nguồn lưu UTC nhưng người dùng vận hành theo giờ Việt Nam:

1. Xác định cột thời gian đang ở UTC hay local time.
2. Chọn một quy tắc chuyển đổi thống nhất.
3. Chuyển đổi trước khi nhóm ngày/tuần/tháng nếu ngày nghiệp vụ theo giờ địa phương.
4. Đối soát các giao dịch gần nửa đêm UTC/local.

Không chuyển đổi một phía trong Tableau nhưng phía SQL lại nhóm theo UTC rồi kết luận hai báo cáo sai nhau.

### 10.4. Kiểm tra thời gian đảo ngược

Tạo **Invalid Processing Timestamp**:

~~~tableau
NOT ISNULL([OrderCreatedAt])
AND NOT ISNULL([OrderCompletedAt])
AND [OrderCompletedAt] < [OrderCreatedAt]
~~~

Dùng trường này làm filter hoặc cảnh báo chất lượng dữ liệu. Không âm thầm đổi dấu hoặc lấy ABS của thời lượng vì điều đó che khuất lỗi thứ tự timestamp.

## 11. Dùng các calculated field trong worksheet

### 11.1. Biểu đồ thời gian xử lý theo tháng

1. Kéo Order Month vào Columns.
2. Kéo AVG(Processing Hours) vào Rows.
3. Kéo Branch vào Color.
4. Thêm COUNTD(OrderID) vào Tooltip để cung cấp số đơn làm cơ sở.
5. Thêm filter trạng thái đơn nếu cần.
6. Định dạng trục theo giờ và đặt tiêu đề rõ ràng.

### 11.2. Bảng SLA theo chi nhánh

Tạo calculated field **SLA Met Flag**:

~~~tableau
IF ISNULL([Processing Hours]) OR ISNULL([SLAHours]) THEN
    NULL
ELSEIF [Processing Hours] <= [SLAHours] THEN
    1
ELSE
    0
END
~~~

Tạo **SLA Met Rate**:

~~~tableau
SUM([SLA Met Flag]) / COUNT([SLA Met Flag])
~~~

Trong môi trường Tableau, COUNT(expression) đếm các giá trị không NULL. Measure này chỉ tính những đơn có thể xác định trạng thái SLA. Nếu doanh nghiệp muốn tính đơn chưa hoàn tất là chưa đạt SLA sau khi quá hạn, cần định nghĩa riêng cho đơn đang mở thay vì để NULL tự động bị loại.

### 11.3. Kiểm tra chi tiết một đơn

Tạo worksheet dạng bảng gồm:

- OrderID.
- OrderCreatedAt.
- OrderCompletedAt.
- Processing Hours.
- SLAHours.
- SLA Status.

Sắp xếp Processing Hours giảm dần để tìm các đơn có thời gian xử lý dài. Dùng OrderID để đối chiếu trực tiếp với hệ thống vận hành.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng DATEPART('month') làm khóa tháng duy nhất | Tháng cùng tên ở nhiều năm bị gộp. | Dùng DATETRUNC('month') hoặc kết hợp năm và tháng. |
| Dùng DATEPART khi cần ngày đầu kỳ | Chỉ có số thành phần, không có mốc ngày chuẩn. | Dùng DATETRUNC. |
| Dùng DATETRUNC khi cần số tháng/quý | Kết quả là ngày đầu kỳ thay vì số. | Dùng DATEPART. |
| Hiểu DATEDIFF('day') là số chu kỳ 24 giờ | SLA theo giờ có thể bị phân loại sai. | Tính bằng second/minute rồi đổi đơn vị. |
| Đảo start_date và end_date | Kết quả âm hoặc sai hướng. | Giữ thứ tự bắt đầu trước, kết thúc sau. |
| Bỏ qua start_of_week | Số tuần hoặc ngày trong tuần khác giữa môi trường. | Chỉ định rõ ngày bắt đầu tuần. |
| Gộp tháng không có năm | Tháng 1 của nhiều năm bị nhập làm một. | Dùng mốc tháng hoặc khóa YYYYMM. |
| Thay NULL bằng TODAY() cho mọi đơn | Trộn thời gian đã hoàn tất với tuổi đơn đang mở. | Tạo KPI riêng cho đơn hoàn tất và đơn đang mở. |
| Không kiểm tra timestamp đảo ngược | Thời lượng âm bị coi là kết quả hợp lệ. | Tạo cờ dữ liệu không hợp lệ. |
| Nhóm UTC và local time khác nhau | Giao dịch có thể rơi vào ngày/tháng khác. | Chuẩn hóa múi giờ trước khi nhóm. |
| Dùng tháng/quý lịch cho lịch tài chính riêng | Kỳ báo cáo không khớp kỳ kế toán. | Dùng fiscal calendar dimension đã chuẩn hóa. |
| Gọi giờ lịch là giờ làm việc | SLA không phản ánh lịch ca và ngày nghỉ. | Tính theo business calendar riêng. |

## 13. Bài thực hành có đáp án

Một doanh nghiệp có các đơn hàng:

| OrderID | OrderCreatedAt | OrderCompletedAt | SLAHours |
|---|---|---|---:|
| A01 | 03/01/2025 09:15 | 03/01/2025 11:45 | 4 |
| A02 | 03/01/2025 23:50 | 04/01/2025 00:10 | 2 |
| A03 | 05/01/2025 10:00 | 07/01/2025 09:00 | 24 |
| A04 | 31/01/2025 16:00 | 02/02/2025 10:00 | 48 |
| A05 | 01/02/2025 08:30 | NULL | 8 |

Giả định mọi timestamp dùng cùng múi giờ, SLA tính theo giờ lịch liên tục và mỗi dòng đại diện một đơn hàng.

### Yêu cầu

1. Tạo calculated field lấy năm tạo đơn bằng DATEPART.
2. Tạo calculated field đưa OrderCreatedAt về đầu tháng bằng DATETRUNC.
3. Tính số ranh giới ngày giữa thời điểm tạo và hoàn tất.
4. Tính thời lượng xử lý theo giờ bằng DATEDIFF('second').
5. Xác định đơn nào đạt SLA, đơn nào vượt SLA.
6. Giải thích vì sao A02 có DATEDIFF('day') bằng 1 nhưng thời gian xử lý chỉ 20 phút.
7. Nêu cách xử lý A05 chưa có thời điểm hoàn tất.
8. Nếu tuần bắt đầu thứ Hai, viết calculated field đưa OrderCreatedAt về đầu tuần.

### Đáp án tự đối chiếu

**1. Năm tạo đơn:**

~~~tableau
DATEPART('year', [OrderCreatedAt])
~~~

**2. Đầu tháng:**

~~~tableau
DATETRUNC('month', [OrderCreatedAt])
~~~

**3. Ranh giới ngày:**

~~~tableau
DATEDIFF(
    'day',
    [OrderCreatedAt],
    [OrderCompletedAt]
)
~~~

Kết quả: A01 = 0; A02 = 1; A03 = 2; A04 = 2; A05 = NULL.

**4. Thời lượng giờ:**

~~~tableau
DATEDIFF(
    'second',
    [OrderCreatedAt],
    [OrderCompletedAt]
) / 3600.0
~~~

Kết quả:

| Đơn | Thời lượng xử lý |
|---|---:|
| A01 | 2,5 giờ |
| A02 | 0,3333 giờ |
| A03 | 47 giờ |
| A04 | 42 giờ |
| A05 | NULL |

**5. SLA:**

- A01: đạt, vì 2,5 <= 4.
- A02: đạt, vì 0,3333 <= 2.
- A03: vượt, vì 47 > 24.
- A04: đạt, vì 42 <= 48.
- A05: chưa thể xác định thời gian hoàn tất.

**6. A02:** Hai timestamp nằm ở hai ngày lịch khác nhau nên đã đi qua một ranh giới ngày. Thời gian thực tế là 20 phút, không phải 24 giờ.

**7. A05:** Giữ Processing Hours là NULL cho KPI đơn đã hoàn tất; nếu cần theo dõi tuổi đơn đang mở, tạo measure riêng dùng NOW() và ghi rõ đó là thời lượng tạm tính.

**8. Đầu tuần thứ Hai:**

~~~tableau
DATETRUNC('week', [OrderCreatedAt], 'monday')
~~~

## 14. Checklist trước khi công bố phân tích thời gian xử lý

- [ ] Xác định rõ mốc bắt đầu và kết thúc của thời gian xử lý.
- [ ] Xác nhận kiểu Date hay DateTime của từng cột.
- [ ] Thống nhất múi giờ trước khi nhóm hoặc tính khoảng cách.
- [ ] Dùng DATEPART khi cần thành phần số của ngày.
- [ ] Dùng DATETRUNC khi cần chuẩn hóa về đầu kỳ.
- [ ] Dùng DATEDIFF khi câu hỏi là số ranh giới đơn vị thời gian.
- [ ] Không nhầm DATEDIFF('day') với số chu kỳ 24 giờ.
- [ ] Chọn đơn vị second/minute/hour phù hợp với SLA.
- [ ] Giữ thứ tự start_date và end_date chính xác.
- [ ] Xử lý NULL và đơn chưa hoàn tất theo định nghĩa KPI.
- [ ] Phát hiện timestamp đảo ngược.
- [ ] Chỉ định start_of_week khi báo cáo cần quy ước tuần cố định.
- [ ] Xác nhận lịch tài chính nếu kỳ báo cáo không theo lịch dương.
- [ ] Phân biệt giờ lịch và giờ làm việc.
- [ ] Đối soát một số OrderID với hệ thống nguồn.

**Kết luận:** DATEPART, DATETRUNC và DATEDIFF giải quyết ba nhu cầu thời gian khác nhau: trích xuất thành phần, chuẩn hóa mốc kỳ và đếm ranh giới giữa hai mốc. Khi phân tích thời gian xử lý và SLA, phải phân biệt số ngày lịch với thời lượng thực tế, xử lý NULL và timestamp bất hợp lệ, đồng thời thống nhất múi giờ và lịch làm việc trước khi công bố kết quả.
