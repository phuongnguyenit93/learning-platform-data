# Kiểm tra kỳ thời gian, múi giờ và ranh giới ngày chốt

## 1. Vì sao báo cáo sai kỳ dù công thức cộng đúng?

Một báo cáo có thể tính tổng doanh thu đúng trên từng dòng nhưng vẫn sai khi người dùng chọn tháng, tuần hoặc ngày. Nguyên nhân thường nằm ở cách xác định kỳ báo cáo: hệ thống lưu thời điểm theo UTC, người dùng xem theo giờ địa phương, bộ lọc dùng sai ranh giới cuối kỳ hoặc ngày kinh doanh có giờ chốt riêng.

Ví dụ, một giao dịch xảy ra lúc 00:00 ngày 01/04 theo giờ Việt Nam tương ứng 17:00 ngày 31/03 UTC. Nếu báo cáo tháng 04 lọc theo tháng UTC, giao dịch đó có thể bị xếp nhầm vào tháng 03. Ngược lại, một giao dịch lúc 00:00 ngày 01/05 giờ Việt Nam vẫn thuộc ngày 30/04 UTC và có thể bị kéo nhầm vào tháng 04 nếu dùng ranh giới UTC mà không chuyển đổi.

Trong **BUSINESS_INTELLIGENCE**, kiểm tra số liệu cần bao gồm cả định nghĩa thời gian, múi giờ và thời điểm khóa sổ. Bài học thuộc chương **Kiểm tra số liệu**, tập trung xác minh kỳ báo cáo, chuyển đổi thời gian và xử lý ranh giới ngày chốt để tổng hợp đúng kỳ nghiệp vụ.

Sau bài học, người học có thể:

1. Phân biệt DATE, timestamp có múi giờ và timestamp không có múi giờ.
2. Chọn múi giờ nghiệp vụ phù hợp với báo cáo.
3. Chuyển ranh giới kỳ địa phương sang thời điểm UTC tương ứng.
4. Dùng khoảng thời gian nửa mở để tránh đếm trùng ở ranh giới.
5. Phân biệt ngày lịch với ngày kinh doanh có giờ chốt riêng.
6. Kiểm tra tuần, tháng tài chính và quy tắc ngày bắt đầu tuần.
7. Xử lý dữ liệu đến muộn và thời điểm đóng sổ.
8. Xây dựng checklist đối chiếu số dòng, tổng tiền và các bản ghi sát ranh giới.

## 2. Xác định định nghĩa kỳ báo cáo trước khi truy vấn

Trước khi viết bộ lọc, cần thống nhất các thuộc tính sau:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Loại kỳ | Ngày lịch, tuần, tháng hay kỳ tài chính? | Tháng dương lịch |
| Múi giờ | Kỳ được hiểu theo múi giờ nào? | Asia/Ho_Chi_Minh |
| Ranh giới đầu kỳ | Thời điểm nào được tính vào kỳ? | 00:00 ngày đầu tháng |
| Ranh giới cuối kỳ | Thời điểm cuối là bao gồm hay loại trừ? | Loại trừ 00:00 ngày đầu tháng kế tiếp |
| Giờ chốt | Ngày kinh doanh đổi ngày lúc mấy giờ? | 04:00 giờ địa phương |
| Trường thời gian | Dùng thời điểm phát sinh, ghi nhận hay tải dữ liệu? | event_timestamp |
| Độ trễ dữ liệu | Chấp nhận giao dịch đến muộn tới khi nào? | Chốt lại sau 2 ngày |
| Lịch đặc biệt | Có ngày nghỉ, tuần 4-4-5 hoặc năm tài chính không? | Năm tài chính bắt đầu tháng 04 |

Không có một bộ lọc thời gian đúng cho mọi báo cáo. Báo cáo vận hành có thể dùng thời điểm sự kiện; báo cáo kế toán có thể dùng ngày ghi nhận; báo cáo giao hàng có thể dùng thời điểm hoàn tất. Hãy ghi rõ trường thời gian và quy tắc nghiệp vụ trong định nghĩa KPI.

## 3. Phân biệt DATE và các loại timestamp

### 3.1. DATE là ngày, không phải thời điểm

Trường kiểu DATE như `order_date` chỉ chứa năm, tháng, ngày. Nó không có giờ và không tự mang múi giờ. Nếu nguồn đã chuyển đổi thời điểm sang ngày địa phương theo quy tắc nghiệp vụ, không chuyển DATE qua UTC lần nữa.

Ví dụ:

| order_date | Diễn giải |
| --- | --- |
| 2026-04-01 | Đơn được gán vào ngày nghiệp vụ 01/04 |
| 2026-04-30 | Đơn được gán vào ngày nghiệp vụ 30/04 |

Lọc tháng 04 trên DATE:

```sql
WHERE order_date >= DATE '2026-04-01'
  AND order_date <  DATE '2026-05-01'
```

### 3.2. Timestamp có múi giờ

Timestamp có múi giờ đại diện một thời điểm cụ thể trên dòng thời gian. Khi hiển thị, hệ thống có thể chuyển thời điểm đó sang múi giờ người xem hoặc múi giờ báo cáo.

Ví dụ cùng một thời điểm:

| UTC | Asia/Ho_Chi_Minh |
| --- | --- |
| 2026-03-31 17:00:00 UTC | 2026-04-01 00:00:00 |
| 2026-04-30 17:00:00 UTC | 2026-05-01 00:00:00 |

### 3.3. Timestamp không có múi giờ

Một cột timestamp không có múi giờ chỉ lưu ngày và giờ dạng đồng hồ. Nó không cho biết đó là giờ UTC, giờ máy chủ hay giờ địa phương. Hệ thống phải có quy ước rõ ràng, ví dụ:

- `event_ts_utc`: timestamp không múi giờ nhưng quy ước giá trị luôn là UTC.
- `store_local_ts`: timestamp không múi giờ được lưu theo giờ cửa hàng.

Không thể xác định thời điểm tuyệt đối chỉ từ một giá trị như `2026-04-01 00:30:00` nếu không biết quy ước nguồn. Trước khi chuyển đổi, cần xác nhận múi giờ lưu trữ với chủ sở hữu dữ liệu.

## 4. Chuyển kỳ tháng theo giờ Việt Nam sang UTC

Tình huống: báo cáo tháng 04/2026 được định nghĩa theo giờ Việt Nam, múi giờ IANA `Asia/Ho_Chi_Minh`. Việt Nam dùng UTC+07:00 trong ví dụ này.

### 4.1. Ranh giới của tháng 04/2026

Theo giờ địa phương:

- Đầu kỳ: 01/04/2026 00:00:00.
- Cuối kỳ: 01/05/2026 00:00:00, không bao gồm thời điểm này.

Quy đổi sang UTC:

| Ranh giới | Giờ Việt Nam | UTC |
| --- | --- | --- |
| Đầu kỳ | 2026-04-01 00:00:00 | 2026-03-31 17:00:00 |
| Cuối kỳ | 2026-05-01 00:00:00 | 2026-04-30 17:00:00 |

Do đó khoảng UTC tương ứng là từ 31/03/2026 17:00:00 đến trước 30/04/2026 17:00:00.

### 4.2. Dữ liệu sát ranh giới

Giả sử nguồn có các sự kiện sau. Cột event_ts_utc lưu thời điểm UTC; doanh thu dùng đơn vị quy ước.

```csv
event_id,event_ts_utc,local_time_vietnam,sales
E-01,2026-03-31 16:59:59,2026-03-31 23:59:59,100
E-02,2026-03-31 17:00:00,2026-04-01 00:00:00,200
E-03,2026-04-30 16:59:59,2026-04-30 23:59:59,300
E-04,2026-04-30 17:00:00,2026-05-01 00:00:00,400
E-05,2026-04-01 15:30:00,2026-04-01 22:30:00,500
```

Kết quả phân kỳ theo giờ Việt Nam:

| event_id | Giờ Việt Nam | Thuộc tháng 04? | Lý do |
| --- | --- | --- | --- |
| E-01 | 31/03 23:59:59 | Không | Trước đầu kỳ |
| E-02 | 01/04 00:00:00 | Có | Đúng đầu kỳ |
| E-03 | 30/04 23:59:59 | Có | Trước cuối kỳ |
| E-04 | 01/05 00:00:00 | Không | Đúng cuối kỳ loại trừ |
| E-05 | 01/04 22:30:00 | Có | Nằm trong tháng |

Tổng tháng 04 theo giờ Việt Nam là 200 + 300 + 500 = **1.000**. Nếu lọc tháng 04 theo UTC từ 01/04 00:00 đến 01/05 00:00 UTC, kết quả sẽ gồm E-03, E-04 và E-05, tổng **1.200**. Bộ lọc đó vừa bỏ sót E-02, vừa nhận nhầm E-04.

## 5. Dùng khoảng thời gian nửa mở để lọc chính xác

### 5.1. Nguyên tắc [start, end)

Nên lọc theo dạng:

`timestamp >= start AND timestamp < end`

Trong đó:

- `start` được bao gồm.
- `end` bị loại trừ.

Cách này tránh phải đoán giây hoặc mili giây cuối cùng của ngày. Nó hoạt động nhất quán dù cột timestamp có độ chính xác giây, mili giây hay micro giây.

### 5.2. Ví dụ PostgreSQL với cột timestamptz

Nếu `event_ts` là timestamp with time zone, lọc tháng 04/2026 theo giờ Việt Nam bằng hai thời điểm UTC:

```sql
SELECT
    event_id,
    sales
FROM analytics.events
WHERE event_ts >= TIMESTAMPTZ '2026-03-31 17:00:00+00'
  AND event_ts <  TIMESTAMPTZ '2026-04-30 17:00:00+00';
```

Kết quả mong đợi là E-02, E-03 và E-05; tổng sales = 1.000.

### 5.3. Nếu cột timestamp không có múi giờ nhưng lưu UTC

Nếu `event_ts_utc` là timestamp without time zone và quy ước dữ liệu luôn là UTC, có thể so sánh với hai mốc UTC dạng timestamp không múi giờ:

```sql
SELECT
    event_id,
    sales
FROM analytics.events
WHERE event_ts_utc >= TIMESTAMP '2026-03-31 17:00:00'
  AND event_ts_utc <  TIMESTAMP '2026-04-30 17:00:00';
```

Đoạn SQL này chỉ đúng khi cột thực sự lưu UTC-naive. Nếu cột lưu giờ địa phương hoặc giờ máy chủ, phải chuyển đổi theo quy ước thật của nguồn.

### 5.4. Hiển thị giờ địa phương trong PostgreSQL

Với cột `event_ts` kiểu timestamptz:

```sql
SELECT
    event_ts,
    event_ts AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_event_time
FROM analytics.events;
```

Với cột `event_ts_utc` kiểu timestamp without time zone nhưng lưu UTC:

```sql
SELECT
    event_ts_utc,
    (event_ts_utc AT TIME ZONE 'UTC')
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_event_time
FROM analytics.events;
```

Hai biểu thức trên dành cho hai kiểu cột khác nhau. Không áp dụng biểu thức chuyển UTC hai lần lên một cột đã là timestamptz.

## 6. Ranh giới ngày chốt và ngày kinh doanh

Một số hoạt động không đổi ngày lúc 00:00. Ví dụ cửa hàng, nhà hàng hoặc vận hành ca đêm có thể chốt ngày lúc 04:00 sáng. Khi đó giao dịch lúc 02:00 ngày 01/04 vẫn thuộc ngày kinh doanh 31/03.

### 6.1. Định nghĩa ngày kinh doanh

Giả sử quy tắc:

- Múi giờ: Asia/Ho_Chi_Minh.
- Giờ chốt ngày: 04:00.
- Khoảng từ 04:00 ngày D tới trước 04:00 ngày D+1 thuộc ngày kinh doanh D.

| Thời điểm địa phương | Ngày lịch | Ngày kinh doanh |
| --- | --- | --- |
| 2026-04-01 03:59:59 | 01/04 | 31/03 |
| 2026-04-01 04:00:00 | 01/04 | 01/04 |
| 2026-04-02 02:15:00 | 02/04 | 01/04 |
| 2026-04-02 04:00:00 | 02/04 | 02/04 |

### 6.2. Tính business_date

Nếu `local_event_ts` đã là timestamp địa phương:

```sql
SELECT
    local_event_ts,
    CAST(local_event_ts - INTERVAL '4 hours' AS DATE) AS business_date
FROM analytics.store_events;
```

Nếu `event_ts` là timestamptz, chuyển sang múi giờ địa phương trước, sau đó mới trừ giờ chốt:

```sql
SELECT
    event_ts,
    CAST(
        (event_ts AT TIME ZONE 'Asia/Ho_Chi_Minh')
        - INTERVAL '4 hours'
        AS DATE
    ) AS business_date
FROM analytics.store_events;
```

Không trừ bốn giờ trước khi chuyển sang múi giờ nghiệp vụ; nếu làm ngược thứ tự, bản ghi sát nửa đêm có thể bị gán sai ngày.

### 6.3. Khoảng UTC cho một ngày kinh doanh

Ngày kinh doanh 01/04/2026 bắt đầu lúc 04:00 ngày 01/04 giờ Việt Nam và kết thúc lúc 04:00 ngày 02/04. Trong ví dụ UTC+7, khoảng UTC tương ứng là:

- Đầu: 2026-03-31 21:00:00 UTC.
- Cuối: 2026-04-01 21:00:00 UTC, không bao gồm.

Lọc bằng khoảng nửa mở vẫn áp dụng:

```sql
WHERE event_ts >= TIMESTAMPTZ '2026-03-31 21:00:00+00'
  AND event_ts <  TIMESTAMPTZ '2026-04-01 21:00:00+00'
```

Với ngày kinh doanh có giờ chốt, ranh giới tháng cũng phải được định nghĩa theo giờ chốt. Không dùng ranh giới 00:00 nếu quy tắc báo cáo quy định 04:00.

## 7. Tuần, tháng tài chính và lịch báo cáo

### 7.1. Ngày bắt đầu tuần

Các hệ thống có thể dùng tuần bắt đầu thứ Hai hoặc Chủ nhật. Nếu báo cáo bán hàng bắt đầu tuần vào thứ Hai nhưng bảng tổng hợp dùng Chủ nhật, cùng một giao dịch có thể xuất hiện ở hai tuần khác nhau.

Hãy ghi rõ:

- Ngày bắt đầu tuần.
- Múi giờ dùng để xác định ngày.
- Quy tắc tuần đầu năm (ví dụ ISO week hay lịch riêng).
- Cách gán những ngày đầu/cuối năm thuộc tuần giao năm.

### 7.2. Tháng tài chính

Nếu năm tài chính bắt đầu tháng 04, tháng tài chính đầu tiên có thể là FY2027-M01 thay vì tháng 01 theo lịch. Không dùng tên tháng dương lịch thay cho fiscal period nếu dashboard được quản trị theo năm tài chính.

Nên có bảng calendar dimension chứa:

| Trường | Ví dụ |
| --- | --- |
| calendar_date | 2026-04-01 |
| calendar_month | 2026-04 |
| fiscal_year | FY2027 |
| fiscal_period | FY2027-M01 |
| week_start_date | 2026-03-30 |
| is_business_day | true |
| holiday_name | NULL |

Với lịch 4-4-5 hoặc lịch bán lẻ, nên dùng bảng lịch đã được nghiệp vụ phê duyệt thay vì suy ra kỳ bằng DATE_TRUNC đơn giản.

## 8. Dữ liệu đến muộn và thời điểm khóa sổ

Thời điểm sự kiện xảy ra và thời điểm dữ liệu được nạp vào kho có thể khác nhau. Một giao dịch có event_time thuộc ngày cuối tháng nhưng chỉ đến warehouse vào ngày hôm sau.

Ví dụ:

| order_id | event_time_local | loaded_at_local | Giá trị |
| --- | --- | --- | ---: |
| O-901 | 2026-04-30 23:55 | 2026-05-02 09:00 | 250 |

Nếu báo cáo tháng 04 chạy ngay ngày 01/05, đơn O-901 có thể chưa xuất hiện. Nếu báo cáo được chốt lại ngày 03/05, đơn có thể được bổ sung vào tháng 04 vì event_time thuộc tháng 04.

### 8.1. Xác định trường thời gian đúng

| Trường | Dùng để trả lời |
| --- | --- |
| event_time | Sự kiện kinh doanh thực sự xảy ra khi nào? |
| created_at | Bản ghi được tạo trong ứng dụng khi nào? |
| loaded_at | Dữ liệu được nạp vào warehouse khi nào? |
| posted_at | Giao dịch được ghi nhận vào sổ khi nào? |
| closed_at | Kỳ hoặc chứng từ được đóng khi nào? |

Không thay thế event_time bằng loaded_at chỉ vì loaded_at dễ lọc hơn. Hai trường phục vụ hai mục đích khác nhau.

### 8.2. Quy định đóng sổ và chạy lại

Một quy trình đóng sổ cần nêu:

1. Giờ tạo báo cáo sơ bộ.
2. Khoảng chờ dữ liệu đến muộn.
3. Thời điểm đóng sổ cuối cùng.
4. Có cho phép chạy lại kỳ đã đóng không.
5. Nếu chạy lại, cách ghi nhận phiên bản và giải thích chênh lệch.

Nên lưu thời điểm snapshot, thời điểm tải dữ liệu cuối cùng, khoảng kỳ báo cáo và múi giờ dùng để tạo báo cáo. Nhờ đó, người kiểm tra có thể tái lập kết quả tại thời điểm phát hành.

## 9. Bộ kiểm tra ranh giới thời gian

### 9.1. Kiểm tra bốn điểm quanh ranh giới

Với khoảng [start, end), tạo hoặc tìm bản ghi tại:

1. Ngay trước start.
2. Đúng start.
3. Ngay trước end theo độ chính xác của nguồn.
4. Đúng end.

Kỳ vọng:

| Vị trí | Kết quả |
| --- | --- |
| Trước start | Bị loại |
| Đúng start | Được tính |
| Trước end | Được tính |
| Đúng end | Bị loại |

### 9.2. SQL kiểm tra số dòng và tổng tiền

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(event_ts) AS non_null_timestamp_count,
    SUM(sales) AS total_sales,
    MIN(event_ts) AS first_event_ts,
    MAX(event_ts) AS last_event_ts
FROM analytics.events
WHERE event_ts >= TIMESTAMPTZ '2026-03-31 17:00:00+00'
  AND event_ts <  TIMESTAMPTZ '2026-04-30 17:00:00+00';
```

Với dữ liệu mẫu ở phần 4, kết quả phải là ba dòng, ba timestamp không NULL, tổng sales = 1.000, thời điểm đầu là E-02 và cuối là E-03 (nếu xét thứ tự thời gian).

### 9.3. Đối chiếu ngày địa phương

```sql
SELECT
    CAST(event_ts AT TIME ZONE 'Asia/Ho_Chi_Minh' AS DATE) AS local_date,
    COUNT(*) AS row_count,
    SUM(sales) AS total_sales
FROM analytics.events
GROUP BY CAST(event_ts AT TIME ZONE 'Asia/Ho_Chi_Minh' AS DATE)
ORDER BY local_date;
```

Đối chiếu tổng theo local_date với tổng theo kỳ báo cáo. Nếu dùng ngày kinh doanh có giờ chốt, nhóm theo business_date đã tính theo quy tắc ở phần 6 thay vì chỉ CAST timestamp sang DATE.

## 10. Múi giờ có thay đổi theo mùa và các lỗi thường gặp

### 10.1. Dùng tên múi giờ, không chỉ dùng độ lệch cố định

Với các khu vực có daylight saving time (DST), độ lệch UTC có thể thay đổi theo mùa. Không nên mặc định một vùng luôn là UTC-5 hoặc UTC+1. Dùng tên múi giờ IANA như `America/New_York` hoặc `Europe/Berlin` để hệ thống áp dụng quy tắc lịch sử và DST.

Khi đồng hồ chuyển sang giờ mùa hè, một số giờ địa phương có thể không tồn tại; khi chuyển về giờ chuẩn, một khoảng giờ địa phương có thể xuất hiện hai lần. Lưu thời điểm tuyệt đối theo UTC và chuyển sang múi giờ báo cáo khi tạo ngày/kỳ. Với thời gian nhập từ người dùng, cần quy tắc xử lý giờ không tồn tại hoặc bị lặp.

Việt Nam dùng UTC+07:00 trong ví dụ này và không có chuyển đổi DST hiện hành; vẫn nên dùng tên `Asia/Ho_Chi_Minh` để thể hiện rõ múi giờ nghiệp vụ thay vì hard-code độ lệch trong toàn bộ logic.

### 10.2. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Giao dịch gần nửa đêm vào sai tháng | Lọc theo UTC thay vì múi giờ nghiệp vụ | Chuyển start/end địa phương sang UTC rồi đối chiếu |
| Thiếu bản ghi đúng đầu kỳ | Dùng dấu lớn hơn thay vì lớn hơn hoặc bằng | Kiểm tra điều kiện start |
| Bị đếm trùng bản ghi đúng cuối kỳ | Dùng BETWEEN hoặc <= end cho hai kỳ liền nhau | Dùng khoảng [start, end) |
| Báo cáo lệch vài giờ | Cột nguồn lưu giờ địa phương nhưng bị hiểu là UTC, hoặc ngược lại | Xác nhận kiểu cột và quy ước lưu trữ |
| Ngày bị lùi một ngày | DATE bị chuyển đổi múi giờ lần nữa | Xác nhận nguồn là DATE hay timestamp |
| Giao dịch ca đêm sang ngày kinh doanh sai | Chưa áp dụng giờ chốt riêng | Kiểm tra business_date và cutoff hour |
| Tổng tháng thay đổi sau khi phát hành | Dữ liệu đến muộn hoặc báo cáo bị chạy lại | Kiểm tra loaded_at, snapshot và chính sách restatement |
| Tuần đầu/cuối năm sai | Khác quy tắc week start hoặc ISO week | Đối chiếu calendar dimension |
| Báo cáo khu vực DST lệch một giờ | Hard-code offset cố định | Dùng tên múi giờ IANA và kiểm tra ngày chuyển DST |

## 11. Quy trình xác minh trước khi phát hành báo cáo

1. Ghi định nghĩa kỳ: lịch hay tài chính, múi giờ, giờ chốt, tuần bắt đầu ngày nào.
2. Xác nhận trường nguồn: DATE, timestamp with time zone hay timestamp không múi giờ.
3. Xác nhận quy ước lưu trữ UTC hoặc local time với chủ sở hữu nguồn.
4. Tính ranh giới đầu kỳ và cuối kỳ theo múi giờ nghiệp vụ.
5. Chuyển hai ranh giới sang UTC nếu cột lưu thời điểm UTC.
6. Dùng điều kiện lớn hơn hoặc bằng start và nhỏ hơn end.
7. Kiểm tra bản ghi ngay trước, đúng tại và ngay sau từng ranh giới.
8. Đối chiếu số dòng, số khóa duy nhất, tổng tiền và min/max timestamp.
9. Kiểm tra ngày kinh doanh, lịch tài chính, ngày nghỉ và quy tắc tuần nếu có.
10. Xác nhận dữ liệu đến muộn, snapshot và trạng thái đóng sổ.
11. Ghi múi giờ, khoảng thời gian, thời điểm chạy và phiên bản dữ liệu trên báo cáo.

## 12. Bài thực hành: kiểm tra kỳ tháng 04/2026 theo giờ Việt Nam

**Tình huống:** nhóm BI nhận bảng sự kiện có event_ts_utc lưu theo UTC và sales theo đơn vị quy ước. Báo cáo tháng phải theo múi giờ Asia/Ho_Chi_Minh. Bộ dữ liệu mẫu nằm ở phần 4.2.

**Yêu cầu:**

1. Xác định đầu kỳ và cuối kỳ tháng 04/2026 theo giờ Việt Nam.
2. Quy đổi hai ranh giới sang UTC.
3. Viết bộ lọc theo khoảng nửa mở [start, end).
4. Xác định E-01 đến E-05 thuộc tháng nào theo giờ Việt Nam.
5. Tính tổng sales tháng 04 theo giờ Việt Nam.
6. Tính kết quả nếu lọc tháng 04 theo UTC và giải thích chênh lệch.
7. Kiểm tra một ngày kinh doanh có giờ chốt 04:00.
8. Giải thích cách xử lý đơn phát sinh cuối tháng nhưng chỉ được nạp vào warehouse ngày hôm sau.

### 12.1. Phần tự đối chiếu

- Đầu tháng 04 giờ Việt Nam: **2026-04-01 00:00:00** = **2026-03-31 17:00:00 UTC**.
- Cuối kỳ loại trừ: **2026-05-01 00:00:00** = **2026-04-30 17:00:00 UTC**.
- E-01 thuộc tháng 03; E-02, E-03, E-05 thuộc tháng 04; E-04 thuộc tháng 05.
- Tổng tháng 04 theo giờ Việt Nam: **1.000**.
- Bộ lọc UTC theo tháng dương lịch lấy E-03, E-04, E-05, tổng **1.200**.
- Ngày kinh doanh 01/04 với giờ chốt 04:00 chạy từ **2026-03-31 21:00:00 UTC** đến trước **2026-04-01 21:00:00 UTC**.
- Bản ghi đến muộn phải được xử lý theo chính sách snapshot và đóng sổ đã công bố.

**Ghi nhớ:** Một kỳ báo cáo phải có múi giờ, ranh giới và trường thời gian được định nghĩa rõ. Chuyển ranh giới địa phương sang UTC, lọc theo khoảng [start, end), áp dụng giờ chốt trước khi gán ngày kinh doanh và kiểm tra dữ liệu đến muộn trước khi khóa sổ. Luôn thử các bản ghi sát ranh giới để chứng minh chúng được đưa vào đúng kỳ.
