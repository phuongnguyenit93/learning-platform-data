# NOW, INTERVAL và biểu thức thời gian

> **Chương:** SQL thời gian (3.x)  
> **Phạm vi:** Sử dụng thời điểm hiện tại bằng **NOW()**, biểu diễn khoảng thời gian bằng **INTERVAL** và kết hợp chúng với cột **time** để truy vấn theo cửa sổ tương đối, mốc tuyệt đối và ngày lịch. Bài cũng giải thích timestamp UTC, múi giờ, ranh giới thời gian và cách nhóm mốc bằng **DATE_TRUNC()** hoặc **DATE_BIN()**.
>
> **Kết quả cần đạt:** Viết được điều kiện thời gian động và cố định cho InfluxDB 3 SQL; phân biệt “24 giờ gần nhất” với “ngày hôm qua”; xử lý đúng timestamp, interval, Unix epoch và múi giờ; tránh mất hoặc lặp bản ghi tại ranh giới truy vấn.

## 1. Ba thành phần nền tảng của truy vấn thời gian

Một truy vấn chuỗi thời gian thường cần ba thành phần:

1. **Timestamp:** một thời điểm cụ thể, ví dụ 2026-12-07T08:00:00Z.
2. **Interval:** độ dài giữa hai mốc, ví dụ 15 phút, 6 giờ hoặc 7 ngày.
3. **NOW:** thời điểm hiện tại được xác định khi câu truy vấn chạy.

~~~mermaid
flowchart TD
    A["NOW(): mốc hiện tại UTC"] --> B["INTERVAL: độ dài khoảng"]
    C["Timestamp literal: mốc tuyệt đối"] --> D["Biểu thức thời gian"]
    B --> D
    D --> E["WHERE time >= start AND time < stop"]
    E --> F["Các điểm nằm trong khoảng cần đọc"]
~~~

Ví dụ, lấy dữ liệu trong một giờ gần nhất:

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= NOW() - INTERVAL '1 hour'
    AND time < NOW()
ORDER BY time;
~~~

Trong ví dụ này, NOW() xác định mốc hiện tại theo UTC; INTERVAL '1 hour' biểu diễn một giờ; phép trừ tạo mốc bắt đầu; điều kiện trên time giới hạn dữ liệu nằm trong cửa sổ vừa xác định.

SQL của InfluxDB 3 được xây dựng trên Apache Arrow DataFusion. Cú pháp có nhiều điểm quen thuộc với SQL quan hệ, nhưng cần dùng các kiểu dữ liệu và hàm thời gian được InfluxDB 3 hỗ trợ.

---

## 2. Timestamp trong InfluxDB 3 SQL

### 2.1. Cột time biểu diễn một thời điểm

Trong InfluxDB 3 SQL, measurement được hiển thị như table; tag, field và timestamp được truy vấn như các cột. Cột time có kiểu TIMESTAMP với độ chính xác nanosecond.

Kiểu Arrow tương ứng là Timestamp(Nanosecond, None): timestamp không mang phần offset múi giờ trong kiểu dữ liệu. Thời điểm lưu trữ được biểu diễn theo UTC.

Điều này có nghĩa:

- Hai chuỗi giờ địa phương giống nhau ở hai múi giờ khác nhau không nhất thiết là cùng một thời điểm.
- Timestamp có hậu tố Z biểu thị UTC.
- Timestamp có offset như +07:00 hoặc -04:00 mang thông tin offset ở literal.
- Khi hiển thị cho người dùng, có thể chuyển cách biểu diễn sang múi giờ địa phương; không nên thay đổi ý nghĩa thời điểm gốc.

### 2.2. Timestamp literal

InfluxDB 3 SQL hỗ trợ timestamp dạng RFC3339 và một số dạng RFC3339-like. Ví dụ:

~~~sql
SELECT *
FROM sensor_reading
WHERE
    time >= TIMESTAMP '2026-12-01T00:00:00Z'
    AND time < TIMESTAMP '2026-12-02T00:00:00Z';
~~~

Có thể dùng cast:

~~~sql
SELECT
    '2026-12-01T08:30:00Z'::TIMESTAMP AS event_time;
~~~

Các dạng timestamp literal thường gặp:

| Literal | Ý nghĩa |
| --- | --- |
| '2026-12-01T08:30:00Z' | Thời điểm UTC |
| '2026-12-01T08:30:00+07:00' | Thời điểm có offset +07:00 |
| '2026-12-01 08:30:00' | Timestamp không có offset tường minh |
| TIMESTAMP '2026-12-01T08:30:00Z' | Timestamp literal được chỉ định rõ kiểu |

**Thực hành tốt:** Với mốc thời gian tuyệt đối, ưu tiên RFC3339 có Z hoặc offset rõ ràng. Tránh nhập giờ địa phương không kèm múi giờ rồi giả định server biết người nhập đang ở đâu.

### 2.3. Unix epoch và đơn vị thời gian

Unix epoch là số lượng đơn vị thời gian tính từ mốc 1970-01-01T00:00:00Z. Đơn vị phải rõ ràng:

- Epoch seconds: giây.
- Epoch milliseconds: mili giây.
- Epoch microseconds: micro giây.
- Epoch nanoseconds: nano giây.

Trong SQL, một integer epoch có thể được cast sang TIMESTAMP. Với InfluxDB 3 SQL, timestamp integer được cast theo nanosecond:

~~~sql
SELECT
    1796112000000000000::TIMESTAMP AS event_time;
~~~

Đừng nhầm số epoch tính bằng giây với số epoch tính bằng nanosecond. Nếu đưa 1796112000 (seconds) vào phép cast nanosecond, kết quả sẽ nằm gần epoch thay vì năm 2026.

Nếu dữ liệu đầu vào là Unix seconds, dùng from_unixtime():

~~~sql
SELECT
    from_unixtime(1796112000) AS event_time;
~~~

from_unixtime() nhận integer Unix timestamp theo giây. Nếu nguồn cung cấp milliseconds hoặc nanoseconds, phải đổi đúng đơn vị trước khi chuyển đổi; không đưa số nguyên vào hàm rồi hy vọng hệ thống tự đoán.

### 2.4. Kiểm tra kiểu trước khi so sánh

So sánh cột time với một giá trị có kiểu rõ ràng giúp tránh nhầm lẫn giữa string, integer và timestamp:

~~~sql
SELECT
    time,
    temperature_c
FROM sensor_temperature
WHERE
    time >= '2026-12-01T00:00:00Z'::TIMESTAMP
    AND time < '2026-12-02T00:00:00Z'::TIMESTAMP;
~~~

Nếu truy vấn nhận timestamp từ ứng dụng, nên chuẩn hóa đầu vào thành RFC3339 hoặc truyền tham số đúng kiểu thay vì nối chuỗi không kiểm soát.

---

## 3. NOW(): Mốc hiện tại của truy vấn

### 3.1. Giá trị và múi giờ

NOW() trả về timestamp hiện tại theo UTC. Hàm được xác định tại thời điểm truy vấn và giữ nguyên một giá trị trong toàn bộ query plan, bất kể bộ thực thi đánh giá hàm ở bước nào.

CURRENT_TIMESTAMP là alias của NOW().

Ví dụ:

~~~sql
SELECT *
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '15 minutes'
    AND time < NOW();
~~~

Cửa sổ này dịch chuyển theo thời điểm mỗi lần chạy. Nếu chạy lại sau năm phút, mốc bắt đầu và kết thúc cũng dịch chuyển theo năm phút.

### 3.2. NOW() ổn định trong một câu truy vấn

Giả sử query sử dụng NOW() ở cả hai điều kiện:

~~~sql
SELECT *
FROM sensor_temperature
WHERE
    time >= NOW() - INTERVAL '1 day'
    AND time < NOW();
~~~

Hai lần gọi NOW() trong cùng câu truy vấn cùng dựa trên một mốc query-time. Cửa sổ vì vậy nhất quán, không bị kéo dài hoặc co lại do hàm được đánh giá ở hai thời điểm thực thi khác nhau.

Điều này hữu ích khi:

- Lấy dữ liệu trong 15 phút gần nhất.
- Tính metrics trong một giờ gần nhất.
- Kiểm tra sự kiện trong 24 giờ gần nhất.
- Tạo dashboard tự cập nhật mà không cần thay timestamp literal thủ công.

### 3.3. NOW() khác CURRENT_DATE()

CURRENT_DATE() trả về ngày UTC hiện tại, không phải timestamp có giờ/phút/giây. Tài liệu InfluxDB 3 ghi kiểu trả về của CURRENT_DATE() là DATE32; kiểu này không được InfluxDB hỗ trợ trực tiếp như một giá trị lưu trong cột. Khi cần dùng trong truy vấn InfluxDB, cast kết quả sang TIMESTAMP hoặc STRING.

Ví dụ:

~~~sql
SELECT
    CURRENT_DATE()::TIMESTAMP AS utc_day_start;
~~~

Không dùng CURRENT_DATE() như thể nó là timestamp có độ chính xác nanosecond. Khi cần ranh giới đầu ngày, có thể dùng DATE_TRUNC('day', NOW()).

---

## 4. INTERVAL: Biểu diễn độ dài thời gian

### 4.1. Cú pháp literal

SQL dùng từ khóa INTERVAL và chuỗi mô tả khoảng thời gian:

~~~sql
INTERVAL '15 minutes'
INTERVAL '1 hour'
INTERVAL '7 days'
INTERVAL '1 month'
INTERVAL '2 days 1 hour 31 minutes'
~~~

Một số đơn vị được hỗ trợ:

| Đơn vị | Ví dụ |
| --- | --- |
| Nanosecond | INTERVAL '500 nanoseconds' |
| Microsecond | INTERVAL '10 microseconds' |
| Millisecond | INTERVAL '250 milliseconds' |
| Second | INTERVAL '30 seconds' |
| Minute | INTERVAL '5 minutes' |
| Hour | INTERVAL '2 hours' |
| Day | INTERVAL '3 days' |
| Week | INTERVAL '2 weeks' |
| Month | INTERVAL '1 month' |
| Year | INTERVAL '1 year' |
| Century | INTERVAL '1 century' |

Có thể kết hợp nhiều đơn vị trong cùng literal:

~~~sql
SELECT
    NOW() - INTERVAL '2 days 3 hours 15 minutes' AS range_start;
~~~

### 4.2. Cộng và trừ interval với timestamp

| Biểu thức | Ý nghĩa |
| --- | --- |
| NOW() - INTERVAL '1 hour' | Một giờ trước |
| NOW() - INTERVAL '24 hours' | 24 giờ trước |
| NOW() - INTERVAL '7 days' | Bảy ngày trước |
| NOW() + INTERVAL '15 minutes' | 15 phút sau mốc hiện tại |
| TIMESTAMP '2026-12-01T00:00:00Z' + INTERVAL '1 day' | Cùng giờ ngày kế tiếp theo phép tính timestamp |
| TIMESTAMP '2026-12-01T00:00:00Z' - INTERVAL '30 minutes' | Lùi 30 phút từ mốc cố định |

Ví dụ lấy dữ liệu trong 6 giờ gần nhất:

~~~sql
SELECT
    time,
    host,
    memory_used
FROM system_memory
WHERE
    time >= NOW() - INTERVAL '6 hours'
    AND time < NOW();
~~~

### 4.3. Phân biệt 24 giờ và một ngày lịch

INTERVAL '24 hours' biểu diễn một khoảng 24 giờ. INTERVAL '1 day' biểu diễn một đơn vị ngày trong kiểu interval. Trong truy vấn theo UTC, chúng thường dẫn đến cùng một độ dài thời gian ở các trường hợp thông thường, nhưng không nên đánh đồng khái niệm “24 giờ gần nhất” với “ngày lịch hôm qua”.

Hai câu hỏi khác nhau:

- **24 giờ gần nhất:** bắt đầu từ thời điểm hiện tại lùi 24 giờ.
- **Ngày hôm qua:** từ 00:00 ngày hôm qua đến 00:00 ngày hôm nay theo múi giờ lịch đã chọn.

Với nghiệp vụ báo cáo ngày, dùng ranh giới lịch. Với monitoring realtime, thường dùng cửa sổ rolling như 15 phút, 1 giờ hoặc 24 giờ.

### 4.4. Tháng không phải lúc nào cũng bằng 30 ngày

INTERVAL '1 month' và INTERVAL '30 days' có ý nghĩa khác nhau:

- Một tháng là đơn vị lịch; số ngày phụ thuộc tháng.
- 30 ngày là một khoảng gồm 30 ngày.
- Một năm lịch không phải lúc nào cũng bằng 365 ngày.

Nếu yêu cầu là “từ cùng ngày của tháng trước” hoặc “tháng lịch hiện tại”, dùng đơn vị tháng và hàm ngày phù hợp. Nếu yêu cầu là “720 giờ gần nhất”, biểu diễn theo giờ hoặc ngày cố định thay vì tháng lịch.

### 4.5. Không nhầm SQL INTERVAL với duration của InfluxQL

Trong InfluxDB 3, có thể dùng SQL và InfluxQL qua các giao diện truy vấn riêng. Cú pháp không giống nhau:

~~~sql
-- SQL
SELECT *
FROM cpu
WHERE time >= NOW() - INTERVAL '7 days';
~~~

~~~sql
-- InfluxQL
SELECT *
FROM cpu
WHERE time >= now() - 7d;
~~~

Không chép literal 7d của InfluxQL vào biểu thức SQL INTERVAL rồi mặc định cả hai ngôn ngữ có cùng grammar. Bài này dùng SQL của InfluxDB 3.

---

## 5. Biểu thức thời gian tương đối

### 5.1. Lấy dữ liệu trong khoảng gần nhất

Các mẫu truy vấn thường dùng:

~~~sql
-- 15 phút gần nhất
SELECT *
FROM http_requests
WHERE time >= NOW() - INTERVAL '15 minutes'
  AND time < NOW();

-- 6 giờ gần nhất
SELECT *
FROM cpu
WHERE time >= NOW() - INTERVAL '6 hours'
  AND time < NOW();

-- 24 giờ gần nhất
SELECT *
FROM sensor_temperature
WHERE time >= NOW() - INTERVAL '1 day'
  AND time < NOW();

-- 7 ngày gần nhất
SELECT *
FROM device_events
WHERE time >= NOW() - INTERVAL '7 days'
  AND time < NOW();
~~~

Các khoảng trên là rolling window. Mỗi lần query chạy, NOW() được xác định lại theo thời điểm query mới.

### 5.2. Lấy một khoảng trong quá khứ tương đối với hiện tại

Ví dụ lấy dữ liệu từ bảy ngày trước đến sáu ngày trước:

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_temperature
WHERE
    time >= NOW() - INTERVAL '7 days'
    AND time < NOW() - INTERVAL '6 days';
~~~

Cách viết này phù hợp khi muốn kiểm tra một cửa sổ lịch sử tương đối với thời điểm chạy query. Hai mốc đều dựa trên cùng giá trị NOW() trong query.

### 5.3. Kết hợp điều kiện thời gian và tag/field

Ví dụ chỉ lấy request của dịch vụ checkout ở host edge-01 trong 30 phút gần nhất:

~~~sql
SELECT
    time,
    host,
    service,
    request_count
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '30 minutes'
    AND time < NOW()
    AND service = 'checkout'
    AND host = 'edge-01'
ORDER BY time;
~~~

Điều kiện thời gian giới hạn vùng dữ liệu cần đọc; điều kiện tag/field thu hẹp nội dung cần trả về.

### 5.4. Giới hạn truy vấn không có time predicate

Có thể chạy:

~~~sql
SELECT *
FROM cpu;
~~~

Nhưng truy vấn không có time boundary có thể trả về lượng dữ liệu rất lớn, chạy lâu hoặc bị cắt bớt kết quả. Với dữ liệu chuỗi thời gian, nên chủ động đặt khoảng thời gian nếu mục tiêu là phân tích một giai đoạn cụ thể.

---

## 6. Biểu thức thời gian tuyệt đối

### 6.1. Dùng mốc cố định để tái lập kết quả

Khi cần so sánh kết quả giữa nhiều lần chạy, điều tra sự cố hoặc lập báo cáo có thể kiểm toán, dùng mốc tuyệt đối:

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= TIMESTAMP '2026-12-01T08:00:00Z'
    AND time < TIMESTAMP '2026-12-01T09:00:00Z'
ORDER BY time;
~~~

Ưu điểm:

- Cùng một câu truy vấn có cùng ranh giới thời gian ở các lần chạy.
- Dễ đối chiếu với incident, release hoặc lịch bảo trì.
- Có thể lưu truy vấn cùng tham số thời gian trong báo cáo.

### 6.2. Dùng cặp start/stop theo quy tắc nửa mở

Nên ưu tiên khoảng:

~~~sql
WHERE time >= start_time
  AND time < stop_time
~~~

Đây là khoảng **nửa mở**: bao gồm điểm đúng tại start, không bao gồm điểm đúng tại stop.

Ví dụ hai khoảng liên tiếp:

- Ca A: [08:00, 09:00)
- Ca B: [09:00, 10:00)

Một điểm có timestamp đúng 09:00 chỉ thuộc ca B. Nhờ đó, khi ghép các khoảng liên tiếp, không bị tính trùng điểm ở ranh giới.

Nếu dùng <= stop_time cho cả hai khoảng, điểm đúng tại ranh giới có thể xuất hiện ở cả hai truy vấn.

### 6.3. Cẩn thận với BETWEEN

BETWEEN trong SQL có tính bao gồm hai đầu mút. Ví dụ:

~~~sql
WHERE time BETWEEN
    TIMESTAMP '2026-12-01T08:00:00Z'
    AND TIMESTAMP '2026-12-01T09:00:00Z'
~~~

Điều kiện này bao gồm cả điểm đúng 08:00 và 09:00. Với các báo cáo ghép nhiều cửa sổ liền nhau, nên dùng >= start AND < stop để tránh lặp bản ghi ở biên.

---

## 7. Ngày lịch, DATE_TRUNC và ranh giới báo cáo

### 7.1. Rolling window và calendar window

Lấy dữ liệu trong 24 giờ gần nhất:

~~~sql
SELECT *
FROM device_events
WHERE
    time >= NOW() - INTERVAL '24 hours'
    AND time < NOW();
~~~

Lấy dữ liệu của ngày UTC hôm qua:

~~~sql
SELECT *
FROM device_events
WHERE
    time >= DATE_TRUNC('day', NOW() - INTERVAL '1 day')
    AND time < DATE_TRUNC('day', NOW());
~~~

Hai truy vấn không tương đương:

- Truy vấn đầu bắt đầu đúng 24 giờ trước thời điểm hiện tại.
- Truy vấn thứ hai bắt đầu tại 00:00 UTC của ngày hôm qua và kết thúc tại 00:00 UTC hôm nay.

### 7.2. DATE_TRUNC() làm tròn xuống ranh giới lịch

DATE_TRUNC(precision, expression) cắt timestamp về đầu của đơn vị lịch được chọn.

Các precision phổ biến:

- year
- month
- week
- day
- hour
- minute
- second

Ví dụ:

~~~sql
SELECT
    DATE_TRUNC('hour', NOW()) AS current_hour_start,
    DATE_TRUNC('day', NOW()) AS current_day_start,
    DATE_TRUNC('month', NOW()) AS current_month_start;
~~~

Nếu NOW() là 08:43 UTC, DATE_TRUNC('hour', NOW()) trả về mốc 08:00 UTC; DATE_TRUNC('day', NOW()) trả về đầu ngày UTC.

### 7.3. Báo cáo theo giờ

~~~sql
SELECT
    DATE_TRUNC('hour', time) AS hour_start,
    host,
    AVG(cpu_usage) AS avg_cpu
FROM cpu
WHERE
    time >= NOW() - INTERVAL '24 hours'
    AND time < NOW()
GROUP BY hour_start, host
ORDER BY hour_start, host;
~~~

DATE_TRUNC('hour', time) tạo nhãn đầu giờ. Những điểm cùng giờ được tổng hợp vào cùng nhóm.

### 7.4. Báo cáo theo tuần hoặc tháng

~~~sql
SELECT
    DATE_TRUNC('week', time) AS week_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= TIMESTAMP '2026-10-01T00:00:00Z'
    AND time < TIMESTAMP '2026-12-01T00:00:00Z'
GROUP BY week_start, service
ORDER BY week_start, service;
~~~

~~~sql
SELECT
    DATE_TRUNC('month', time) AS month_start,
    device_id,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-01-01T00:00:00Z'
    AND time < TIMESTAMP '2027-01-01T00:00:00Z'
GROUP BY month_start, device_id
ORDER BY month_start, device_id;
~~~

Dùng DATE_TRUNC khi muốn ranh giới theo lịch như đầu giờ, đầu ngày, đầu tuần hoặc đầu tháng.

---

## 8. DATE_BIN(): Chia timestamp thành các khoảng đều nhau

### 8.1. Khác biệt giữa DATE_TRUNC và DATE_BIN

DATE_TRUNC() cắt timestamp về ranh giới lịch. DATE_BIN() đưa timestamp về đầu khoảng (bin) có độ dài đã chọn.

Ví dụ với khoảng 15 phút, timestamp 08:18:18 được đưa về đầu bin 08:15:00.

| Hàm | Mục đích |
| --- | --- |
| DATE_TRUNC('hour', time) | Đầu giờ theo lịch |
| DATE_TRUNC('day', time) | Đầu ngày theo lịch |
| DATE_BIN(INTERVAL '15 minutes', time) | Đầu bin 15 phút |
| DATE_BIN(INTERVAL '1 day', time) | Đầu bin một ngày |

### 8.2. Cú pháp

~~~sql
DATE_BIN(interval, timestamp_expression[, origin_timestamp])
~~~

- interval: độ dài mỗi bin.
- timestamp_expression: cột hoặc biểu thức timestamp cần phân bin.
- origin_timestamp: mốc gốc tùy chọn để xác định ranh giới bin; mặc định là Unix epoch.

### 8.3. Tính trung bình CPU theo bin 15 phút

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    host,
    AVG(cpu_usage) AS avg_cpu
FROM cpu
WHERE
    time >= NOW() - INTERVAL '6 hours'
    AND time < NOW()
GROUP BY window_start, host
ORDER BY window_start, host;
~~~

Mỗi host có một kết quả cho từng bin 15 phút có dữ liệu. window_start là timestamp đầu bin, không phải thời điểm của từng mẫu gốc.

### 8.4. Chọn origin khi cần căn chỉnh cửa sổ

Mặc định, ranh giới bin dựa trên Unix epoch. Có thể truyền origin_timestamp khi cần một mốc căn chỉnh khác:

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '15 minutes',
        time,
        TIMESTAMP '2026-12-01T00:00:00Z'
    ) AS window_start,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-01T00:00:00Z'
    AND time < TIMESTAMP '2026-12-02T00:00:00Z'
GROUP BY window_start
ORDER BY window_start;
~~~

Chọn origin rõ ràng khi cửa sổ cần khớp lịch vận hành, ca sản xuất hoặc mốc bắt đầu của một chiến dịch đo. Nếu dùng origin khác nhau giữa các truy vấn, ranh giới bin có thể không khớp nhau.

---

## 9. Múi giờ: Lọc theo giờ địa phương nhưng lưu trữ theo UTC

### 9.1. Tại sao múi giờ quan trọng?

InfluxDB biểu diễn timestamp theo UTC. Một báo cáo “ngày 6 tháng 12 tại Việt Nam” không nhất thiết trùng với ngày UTC 6 tháng 12.

Việt Nam dùng múi giờ Asia/Ho_Chi_Minh (UTC+07:00). Ngày địa phương 2026-12-06 bắt đầu tại:

- Giờ địa phương: 2026-12-06 00:00:00 +07:00
- UTC tương ứng: 2026-12-05 17:00:00Z

Vì vậy, nếu dùng 2026-12-06T00:00:00Z làm ranh giới, bạn đang lấy từ 07:00 sáng tại Việt Nam, không phải từ nửa đêm địa phương.

### 9.2. Lọc theo ngày địa phương bằng AT TIME ZONE

Dùng timestamp không có offset như giờ trên đồng hồ địa phương, sau đó gắn múi giờ bằng AT TIME ZONE:

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_temperature
WHERE
    time >= '2026-12-06 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
    AND time < '2026-12-07 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
ORDER BY time;
~~~

Cặp mốc trên biểu diễn trọn ngày 6 tháng 12 theo lịch Việt Nam. Điều kiện vẫn so sánh với cột time của InfluxDB, vốn được lưu theo UTC.

### 9.3. Hiển thị thêm thời gian địa phương bằng tz()

Nếu muốn xem cả timestamp UTC và cách biểu diễn tại Việt Nam:

~~~sql
SELECT
    time AS time_utc,
    tz(time, 'Asia/Ho_Chi_Minh') AS time_vietnam,
    device_id,
    temperature_c
FROM sensor_temperature
WHERE
    time >= NOW() - INTERVAL '1 hour'
    AND time < NOW()
ORDER BY time;
~~~

tz() chuyển timestamp sang múi giờ được chỉ định để hiển thị hoặc xử lý theo giờ địa phương. Cột time gốc vẫn có thể giữ làm mốc UTC để đối chiếu.

### 9.4. AT TIME ZONE và tz() không hoàn toàn giống nhau

Hai cách có khác biệt khi đầu vào là timestamp không có timezone:

- AT TIME ZONE trên timestamp không có timezone diễn giải giờ đó như wall-clock time của múi giờ được chỉ định.
- tz() chuyển timestamp sang múi giờ đích; nếu đầu vào không có timezone, hàm giả định đầu vào là UTC.

Ví dụ:

~~~sql
-- Diễn giải giờ 00:00 là giờ địa phương Los Angeles
SELECT
    '2024-01-01 00:00:00'::TIMESTAMP
        AT TIME ZONE 'America/Los_Angeles';

-- Chuyển timestamp 00:00 UTC sang giờ Los Angeles
SELECT
    tz('2024-01-01 00:00:00'::TIMESTAMP, 'America/Los_Angeles');
~~~

Hai câu lệnh có mục đích khác nhau. Khi tạo biên thời gian cho báo cáo địa phương, cần xác định dữ liệu đầu vào là giờ địa phương hay thời điểm UTC trước khi chọn toán tử.

### 9.5. Tránh tự cộng cố định offset trong truy vấn lịch

Có thể thấy phép cộng INTERVAL '7 hours' hữu ích khi muốn đổi một timestamp UTC sang cách hiển thị UTC+07. Tuy nhiên, không nên dùng offset cố định thay cho tên múi giờ trong mọi hệ thống:

- Một số vùng có quy tắc daylight saving time.
- Offset có thể thay đổi theo lịch sử hoặc quy định địa phương.
- Báo cáo lịch nên dùng tên vùng như Asia/Ho_Chi_Minh hoặc America/Los_Angeles khi cần ngữ nghĩa múi giờ.

Với Việt Nam hiện dùng UTC+07 ổn định, nhưng tên múi giờ vẫn giúp câu truy vấn thể hiện đúng ý định.

---

## 10. Các mẫu truy vấn thời gian dùng trong vận hành

### 10.1. Monitoring realtime: 5 phút gần nhất

~~~sql
SELECT
    time,
    host,
    cpu_usage,
    memory_used
FROM system_metrics
WHERE
    time >= NOW() - INTERVAL '5 minutes'
    AND time < NOW()
ORDER BY time DESC;
~~~

Dùng cho dashboard realtime hoặc kiểm tra nhanh tình trạng host.

### 10.2. Phân tích xu hướng: 7 ngày gần nhất

~~~sql
SELECT
    time,
    service,
    request_count,
    error_count
FROM service_metrics
WHERE
    time >= NOW() - INTERVAL '7 days'
    AND time < NOW()
ORDER BY time;
~~~

Dùng cho phân tích xu hướng theo cửa sổ rolling bảy ngày.

### 10.3. Báo cáo ngày UTC hôm qua

~~~sql
SELECT
    time,
    device_id,
    energy_total_kwh
FROM power_meter
WHERE
    time >= DATE_TRUNC('day', NOW() - INTERVAL '1 day')
    AND time < DATE_TRUNC('day', NOW())
ORDER BY time;
~~~

Dùng khi báo cáo được định nghĩa theo ngày UTC.

### 10.4. Báo cáo ngày địa phương Việt Nam

~~~sql
SELECT
    time,
    device_id,
    energy_total_kwh
FROM power_meter
WHERE
    time >= '2026-12-06 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
    AND time < '2026-12-07 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
ORDER BY time;
~~~

Dùng khi báo cáo theo ngày làm việc hoặc lịch sản xuất ở Việt Nam.

### 10.5. Tổng hợp mỗi 15 phút

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '24 hours'
    AND time < NOW()
GROUP BY window_start, service
ORDER BY window_start, service;
~~~

Dùng DATE_BIN khi cần các cửa sổ có độ dài cố định và muốn giữ một timestamp đại diện cho đầu mỗi cửa sổ.

### 10.6. Kiểm tra dữ liệu quanh thời điểm triển khai

~~~sql
SELECT
    time,
    host,
    cpu_usage,
    memory_used
FROM system_metrics
WHERE
    time >= TIMESTAMP '2026-12-06T09:30:00Z'
    AND time < TIMESTAMP '2026-12-06T10:30:00Z'
ORDER BY time;
~~~

Dùng mốc tuyệt đối để so sánh trước và sau release, deployment hoặc thay đổi cấu hình.

---

## 11. Những lỗi thời gian thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Truy vấn không trả dữ liệu | Dùng sai UTC/local time hoặc time range | Kiểm tra mốc literal, offset và vùng thời gian |
| Kết quả lệch 7 giờ | Dùng giờ địa phương như thể đó là UTC | Dùng AT TIME ZONE 'Asia/Ho_Chi_Minh' cho biên giờ địa phương |
| Timestamp rơi gần năm 1970 | Epoch seconds bị cast như nanoseconds | Xác định đơn vị; dùng from_unixtime() nếu đầu vào là seconds |
| Truy vấn lấy thiếu điểm cuối | Dùng < stop nhưng nghĩ stop được bao gồm | Xác định rõ quy tắc nửa mở và chọn stop phù hợp |
| Hai báo cáo liền nhau có điểm trùng | Cả hai đều dùng <= stop | Dùng >= start AND < stop |
| “Hôm qua” trả sai khoảng | Dùng NOW() - INTERVAL '24 hours' | Dùng DATE_TRUNC() để tạo ngày lịch |
| “Một tháng” lệch kỳ vọng | Nhầm tháng lịch với 30 ngày | Chọn INTERVAL '1 month' hoặc INTERVAL '30 days' theo nghiệp vụ |
| Cửa sổ tổng hợp lệch mốc ca | DATE_BIN dùng origin mặc định không phù hợp | Truyền origin_timestamp rõ ràng |
| Query chậm hoặc trả quá nhiều dữ liệu | Không giới hạn time trong WHERE | Thêm ranh giới thời gian phù hợp |
| Mỗi lần chạy báo cáo có kết quả khác | Dùng NOW() cho báo cáo cần tái lập | Dùng timestamp tuyệt đối và lưu tham số truy vấn |

### 11.1. Kiểm tra từng thành phần khi kết quả lệch

Khi truy vấn trả kết quả không đúng kỳ vọng, kiểm tra theo thứ tự:

1. Cột time đang dùng là timestamp hay một field văn bản khác?
2. Timestamp literal có Z hoặc offset không?
3. Giá trị epoch được nhập theo seconds, milliseconds hay nanoseconds?
4. NOW() được hiểu theo UTC hay người viết đang nghĩ theo giờ địa phương?
5. Interval là giờ/ngày cố định hay đơn vị lịch như tháng/năm?
6. Ranh giới stop có được bao gồm không?
7. Có cần origin riêng cho DATE_BIN() không?
8. Có đang so sánh ngày lịch với rolling window không?

Không sửa offset bằng cách cộng/trừ một số giờ cho đến khi đã xác nhận ngữ nghĩa của timestamp đầu vào.

---

## 12. Bài thực hành: Truy vấn metrics và cảm biến theo thời gian

Giả sử database factory có các table:

- cpu: field cpu_usage, tag host.
- sensor_temperature: field temperature_c, tag device_id, site.
- http_requests: field request_count, tag service, host.
- power_meter: field energy_total_kwh, tag meter_id.

### Bước 1 — Lấy CPU trong 30 phút gần nhất

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= NOW() - INTERVAL '30 minutes'
    AND time < NOW()
ORDER BY time;
~~~

Giải thích vì sao cửa sổ này thay đổi theo mỗi lần chạy.

### Bước 2 — Lấy cảm biến trong một khoảng tuyệt đối

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
ORDER BY time;
~~~

Xác định hai mốc đang biểu diễn ngày UTC hay ngày địa phương.

### Bước 3 — So sánh rolling 24 giờ với ngày hôm qua

~~~sql
-- Rolling 24 hours
SELECT COUNT(*) AS point_count
FROM sensor_temperature
WHERE time >= NOW() - INTERVAL '24 hours'
  AND time < NOW();
~~~

~~~sql
-- Previous UTC calendar day
SELECT COUNT(*) AS point_count
FROM sensor_temperature
WHERE
    time >= DATE_TRUNC('day', NOW() - INTERVAL '1 day')
    AND time < DATE_TRUNC('day', NOW());
~~~

Giải thích vì sao hai số lượng điểm có thể khác nhau.

### Bước 4 — Lấy báo cáo theo ngày Việt Nam

~~~sql
SELECT
    device_id,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= '2026-12-06 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
    AND time < '2026-12-07 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
GROUP BY device_id
ORDER BY device_id;
~~~

Giải thích vì sao mốc UTC bắt đầu tương ứng với 17:00 ngày hôm trước tại Việt Nam.

### Bước 5 — Tổng hợp request theo cửa sổ 15 phút

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '6 hours'
    AND time < NOW()
GROUP BY window_start, service
ORDER BY window_start, service;
~~~

Xác định vai trò của DATE_BIN và lý do mỗi cửa sổ cần có một timestamp đại diện cho đầu cửa sổ.

### Bước 6 — Kiểm tra epoch seconds và nanoseconds

~~~sql
SELECT
    from_unixtime(1796112000) AS from_seconds,
    1796112000000000000::TIMESTAMP AS from_nanoseconds;
~~~

Hai biểu thức phải biểu diễn cùng một thời điểm. Nếu kết quả khác nhau, kiểm tra lại đơn vị epoch đã dùng.

### Tiêu chí hoàn thành

- [ ] Viết được query rolling window bằng NOW() và INTERVAL.
- [ ] Viết được query absolute window bằng timestamp literal.
- [ ] Phân biệt rolling 24 giờ với ngày lịch hôm qua.
- [ ] Giải thích được timestamp UTC và cách áp dụng Asia/Ho_Chi_Minh.
- [ ] Phân biệt epoch seconds với epoch nanoseconds.
- [ ] Dùng DATE_TRUNC cho ranh giới lịch và DATE_BIN cho cửa sổ đều.
- [ ] Dùng khoảng nửa mở để tránh trùng dữ liệu tại ranh giới.

---

## 13. Checklist trước khi đưa truy vấn thời gian vào production

### Timestamp và timezone

- [ ] Cột được lọc là time có kiểu timestamp.
- [ ] Timestamp literal dùng RFC3339 và có Z hoặc offset rõ ràng.
- [ ] Đã xác nhận timestamp được hiểu theo UTC hay giờ địa phương.
- [ ] Dùng tên múi giờ phù hợp khi nghiệp vụ yêu cầu ngày địa phương.
- [ ] Không tự cộng/trừ offset trước khi xác nhận ngữ nghĩa đầu vào.

### NOW và INTERVAL

- [ ] NOW() được dùng cho cửa sổ động.
- [ ] Timestamp cố định được dùng cho báo cáo cần tái lập.
- [ ] Interval có đơn vị rõ ràng.
- [ ] Phân biệt ngày/giờ rolling với đơn vị lịch.
- [ ] Không nhầm SQL INTERVAL '7 days' với duration shorthand của InfluxQL.

### Ranh giới và nhóm thời gian

- [ ] Dùng time >= start AND time < stop cho khoảng nửa mở.
- [ ] Không vô tình đếm hai lần điểm tại ranh giới.
- [ ] Dùng DATE_TRUNC cho đầu giờ/ngày/tuần/tháng theo lịch.
- [ ] Dùng DATE_BIN cho cửa sổ độ dài xác định.
- [ ] Chọn origin_timestamp nếu cần căn chỉnh bin theo lịch vận hành.
- [ ] Query có time predicate để giới hạn dữ liệu cần đọc.

**Ghi nhớ:** NOW() tạo mốc hiện tại UTC cho truy vấn; INTERVAL biểu diễn độ dài thời gian; timestamp literal xác định một thời điểm cụ thể. DATE_TRUNC xử lý ranh giới lịch, còn DATE_BIN chia dữ liệu thành các cửa sổ đều. Khi làm báo cáo, phải xác định rõ rolling window hay calendar window, UTC hay giờ địa phương và quy tắc bao gồm/loại trừ điểm tại ranh giới.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — NOW(), CURRENT_TIMESTAMP, DATE_TRUNC(), DATE_BIN(), tz() và các hàm ngày giờ.
2. [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — truy vấn theo mốc tương đối, mốc tuyệt đối và múi giờ.
3. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — kiểu TIMESTAMP, độ chính xác nanosecond, INTERVAL và timestamp literal.
4. [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/sql/where/) — lọc theo thời gian, ngày hôm qua và rolling 24 giờ.
5. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — literal, quoting, duration units và cú pháp SQL.
6. [InfluxDB 3 Core — InfluxQL time and time zones](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/) — tài liệu đối chiếu về cú pháp thời gian riêng của InfluxQL.
