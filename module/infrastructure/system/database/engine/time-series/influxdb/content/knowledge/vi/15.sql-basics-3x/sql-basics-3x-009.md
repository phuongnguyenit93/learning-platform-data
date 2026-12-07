# HAVING, truy vấn con và common table expression

> **Chương:** SQL cơ bản (3.x)  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Lọc kết quả sau tổng hợp bằng `HAVING`; lồng truy vấn để so sánh với ngưỡng hoặc tập dữ liệu khác; dùng `WITH` để đặt tên các bước trung gian. Ví dụ tập trung vào SQL của InfluxDB 3 Core, với bảng metrics cảm biến và sự kiện máy móc.

## 1. Bài toán: tìm nhóm thiết bị bất thường, không chỉ từng điểm bất thường

Một nhà máy thu thập nhiệt độ từ nhiều máy bơm. Mỗi thiết bị gửi hàng trăm điểm đo trong ngày. Người vận hành không chỉ muốn tìm điểm có nhiệt độ cao hơn 40 °C; họ muốn biết **thiết bị nào có nhiệt độ trung bình theo giờ vượt ngưỡng**, **nhóm nào có đủ số mẫu để đáng tin cậy**, và **những nhóm nào cao hơn mức trung vị chung của toàn nhà máy**.

Ba kỹ thuật SQL giải quyết ba phần khác nhau:

- `WHERE` lọc **từng hàng** trước khi tổng hợp, ví dụ chỉ xét 24 giờ gần nhất và loại bản ghi thử nghiệm.
- `HAVING` lọc **nhóm sau khi GROUP BY đã tính aggregate**, ví dụ chỉ giữ thiết bị có nhiệt độ trung bình trên 38 °C và ít nhất 10 mẫu.
- Truy vấn con và CTE chia một phép phân tích thành các câu truy vấn nhỏ, ví dụ tính ngưỡng toàn cục trước rồi so sánh từng nhóm, hoặc tính số liệu theo giờ rồi lọc kết quả.

Ví dụ rút gọn:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS sample_count
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id
HAVING AVG(temperature_c) > 38.0
   AND COUNT(*) >= 10
ORDER BY avg_temp DESC;
```

Truy vấn này không trả về mọi phép đo nóng. Nó trả về các **nhóm site + device** có nhiệt độ trung bình vượt ngưỡng và đủ số mẫu trong cửa sổ thời gian.

Sau bài, người học có thể:

1. Phân biệt điều kiện ở `WHERE` và `HAVING`.
2. Viết điều kiện aggregate với alias, nhiều biểu thức và ngưỡng theo nghiệp vụ.
3. Phân biệt scalar/non-scalar và correlated/non-correlated subquery.
4. Dùng subquery trong `SELECT`, `FROM`, `WHERE` và `HAVING` đúng loại.
5. Dùng `IN`, `EXISTS` và `NOT EXISTS` để đối chiếu metrics với sự kiện.
6. Tổ chức nhiều bước phân tích bằng một hoặc nhiều CTE trong `WITH`.
7. Kiểm tra null, time range, cardinality và chi phí thực thi.

## 2. WHERE và HAVING: lọc ở hai giai đoạn khác nhau

### 2.1. WHERE lọc hàng trước khi tổng hợp

`WHERE` đánh giá từng record đầu vào. Những hàng không thỏa điều kiện bị loại trước khi SQL nhóm dữ liệu và tính `AVG`, `COUNT`, `MAX` hoặc hàm aggregate khác.

Ví dụ chỉ xét dữ liệu trong 24 giờ gần nhất và site sản xuất:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND site = 'plant-a'
GROUP BY site, device_id;
```

Điều kiện `time` và `site` áp dụng cho từng điểm đo. Bản ghi ngoài thời gian hoặc thuộc site khác không được đưa vào phép tính trung bình.

### 2.2. HAVING lọc nhóm sau khi tổng hợp

`HAVING` được đánh giá sau `GROUP BY` và các aggregate đã được tính. Ví dụ chỉ giữ thiết bị có nhiệt độ trung bình trên 38 °C:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id
HAVING AVG(temperature_c) > 38.0;
```

Không thể thay điều kiện này bằng `WHERE AVG(temperature_c) > 38.0` vì `AVG` là giá trị chỉ có sau bước tổng hợp. `HAVING` là nơi kiểm tra aggregate của mỗi nhóm.

### 2.3. Dùng cả WHERE và HAVING trong một truy vấn

Ví dụ loại điểm đo không hợp lệ trước khi tính, rồi chỉ giữ nhóm có đủ số mẫu và nhiệt độ trung bình cao:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS sample_count,
    MAX(temperature_c) AS peak_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND temperature_c IS NOT NULL
  AND temperature_c BETWEEN -20 AND 100
GROUP BY site, device_id
HAVING COUNT(*) >= 10
   AND AVG(temperature_c) > 38.0
ORDER BY avg_temp DESC;
```

`WHERE` loại giá trị null và số đo ngoài dải hợp lệ khỏi tập đầu vào. `HAVING` loại các nhóm có ít hơn 10 mẫu hoặc trung bình chưa vượt ngưỡng.

### 2.4. Thứ tự logic để đọc một truy vấn aggregate

Để hiểu kết quả, có thể hình dung các giai đoạn logic:

1. `FROM`: xác định bảng/nguồn.
2. `WHERE`: lọc hàng đầu vào.
3. `GROUP BY`: chia hàng thành các nhóm.
4. Aggregate: tính `COUNT`, `AVG`, `MIN`, `MAX`, `SUM`...
5. `HAVING`: lọc các nhóm theo aggregate hoặc biểu thức nhóm.
6. `SELECT`: tạo các cột kết quả.
7. `ORDER BY` và `LIMIT`: sắp xếp, giới hạn kết quả.

Đây là mô hình tư duy về ngữ nghĩa; bộ tối ưu có thể thay đổi kế hoạch thực thi vật lý nếu vẫn giữ kết quả tương đương.

### 2.5. HAVING có thể tham chiếu aggregate alias

InfluxDB 3 SQL cho phép dùng alias của aggregate trong `HAVING`:

```sql
SELECT
    site,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY site
HAVING avg_temp > 37.5
   AND samples >= 100
ORDER BY avg_temp DESC;
```

Nếu cần tương thích giữa nhiều SQL engine hoặc tránh mơ hồ với tên cột, có thể viết lại aggregate expression trực tiếp:

```sql
HAVING AVG(temperature_c) > 37.5
   AND COUNT(*) >= 100
```

Alias giúp câu truy vấn dễ đọc, nhưng không thay đổi phạm vi aggregate hay cách nhóm.

## 3. HAVING theo thiết bị, site và cửa sổ thời gian

### 3.1. Lọc nhóm theo nhiều điều kiện aggregate

Ví dụ tìm thiết bị có trung bình cao, đỉnh cao và đủ mẫu:

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    MAX(temperature_c) AS peak_temp,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '12 hours'
  AND temperature_c IS NOT NULL
GROUP BY site, device_id
HAVING AVG(temperature_c) >= 38.0
   AND MAX(temperature_c) >= 45.0
   AND COUNT(*) >= 30
ORDER BY peak_temp DESC;
```

Mỗi điều kiện trong `HAVING` kiểm tra một đặc điểm khác nhau của nhóm. Một thiết bị chỉ có một đỉnh 50 °C nhưng trung bình thấp có thể bị loại; một thiết bị trung bình cao nhưng mới gửi hai mẫu cũng bị loại.

### 3.2. Nhóm theo bucket thời gian bằng DATE_BIN

Trong InfluxDB 3 SQL, `DATE_BIN` có thể gom timestamp thành các cửa sổ cố định. Ví dụ tính trung bình nhiệt độ mỗi 15 phút cho từng thiết bị:

```sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY
    DATE_BIN(INTERVAL '15 minutes', time),
    site,
    device_id
HAVING AVG(temperature_c) > 38.0
   AND COUNT(*) >= 5
ORDER BY window_start DESC, avg_temp DESC;
```

`GROUP BY` tạo một nhóm cho mỗi tổ hợp cửa sổ, site và thiết bị. `HAVING` chỉ giữ những cửa sổ có trung bình vượt 38 °C và ít nhất 5 điểm đo. Đây là cách phân biệt “một điểm vượt ngưỡng” với “mức trung bình của cả cửa sổ vượt ngưỡng”.

### 3.3. HAVING không thay thế bộ lọc thời gian

Đừng dùng `HAVING` để lọc timestamp của mọi điểm nếu điều kiện có thể đặt trong `WHERE`. Giới hạn thời gian sớm giúp giảm số hàng phải đọc và tổng hợp:

```sql
-- Nên giới hạn dữ liệu đầu vào trước khi nhóm
SELECT device_id, AVG(temperature_c) AS avg_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY device_id
HAVING AVG(temperature_c) > 38;
```

Nếu đặt logic time range sau tổng hợp, kết quả có thể thay đổi ngữ nghĩa hoặc yêu cầu xử lý nhiều dữ liệu hơn. Với time-series, luôn xác định rõ khoảng thời gian mà aggregate đại diện.

### 3.4. HAVING và giá trị NULL

Aggregate thường bỏ qua giá trị null ở cột đầu vào; `COUNT(*)` đếm hàng, trong khi `COUNT(temperature_c)` đếm giá trị không null của cột đó. Hai biểu thức có thể cho kết quả khác nhau:

```sql
SELECT
    device_id,
    COUNT(*) AS total_rows,
    COUNT(temperature_c) AS valid_temperature_rows,
    AVG(temperature_c) AS avg_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY device_id
HAVING COUNT(temperature_c) >= 10;
```

Ở đây nhóm chỉ được giữ khi có ít nhất 10 giá trị nhiệt độ không null. Nếu dùng `COUNT(*)`, những hàng có nhiệt độ null vẫn được tính vào tổng số hàng. Chọn đúng phép đếm theo định nghĩa “mẫu hợp lệ” của nghiệp vụ.

## 4. Truy vấn con: đặt một câu SELECT bên trong câu SELECT khác

### 4.1. Cấu trúc và vai trò

Subquery (inner query/nested query) là câu `SELECT` nằm trong một câu SQL khác. Query bên ngoài dùng kết quả query bên trong như một giá trị, một tập giá trị hoặc một bảng trung gian.

InfluxDB 3 SQL cho phép subquery trong:

- `SELECT`: thêm một giá trị scalar vào danh sách cột.
- `FROM`: dùng kết quả inner query như một bảng để query tiếp.
- `WHERE`: so sánh hàng hiện tại với kết quả subquery hoặc kiểm tra sự tồn tại.
- `HAVING`: so sánh aggregate của nhóm với kết quả subquery.

Ví dụ khung:

```sql
SELECT ...
FROM (
    SELECT ...
    FROM ...
    WHERE ...
) AS intermediate_result
WHERE ...;
```

Subquery trong `FROM` thường cần alias để query bên ngoài tham chiếu đến bảng trung gian rõ ràng.

### 4.2. Scalar và non-scalar subquery

Hai khái niệm này mô tả **hình dạng kết quả**:

| Loại | Kết quả | Cách dùng thường gặp |
| --- | --- | --- |
| Scalar subquery | Một cột, một hàng, tức một giá trị | So sánh với `>`, `<`, `=`, hoặc dùng như một biểu thức trong `SELECT` |
| Non-scalar subquery | Nhiều hàng hoặc một tập kết quả | Dùng với `IN`, `NOT IN`, `EXISTS`, `NOT EXISTS` theo quy tắc của operator |

Scalar subquery phải trả về tối đa một giá trị. Nếu không có hàng nào, kết quả scalar là `NULL`. Nếu subquery trả nhiều hơn một hàng trong ngữ cảnh cần scalar, truy vấn không hợp lệ.

Non-scalar subquery dùng với `IN`/`NOT IN` phải trả về **một cột**; các giá trị của cột đó được xem như danh sách để so sánh. Không đặt một subquery trả nhiều cột vào một vế `IN` đơn.

### 4.3. Correlated và non-correlated subquery

Hai khái niệm này mô tả **mối quan hệ với query bên ngoài**:

- **Non-correlated:** inner query tự chạy, không tham chiếu cột của query ngoài. Ví dụ tính nhiệt độ trung bình toàn nhà máy.
- **Correlated:** inner query tham chiếu giá trị từ hàng hoặc nhóm hiện tại của query ngoài. Ví dụ tính median theo đúng site của thiết bị đang xét.

| Phân loại | Ví dụ | Hành vi |
| --- | --- | --- |
| Scalar, non-correlated | `SELECT AVG(temp) FROM sensor_readings` | Một ngưỡng chung để so sánh nhiều hàng |
| Non-scalar, non-correlated | `SELECT DISTINCT device_id FROM machine_events` | Danh sách thiết bị xuất hiện trong sự kiện |
| Scalar, correlated | `WHERE r.temp > (SELECT MEDIAN(...) WHERE s.site = r.site)` | Ngưỡng thay đổi theo site ở hàng ngoài |
| Non-scalar, correlated | `WHERE EXISTS (SELECT 1 WHERE e.device_id = r.device_id ...)` | Kiểm tra có sự kiện liên quan tới hàng ngoài hay không |

Subquery correlated thường tốn chi phí hơn vì kết quả phụ thuộc vào hàng ngoài và có thể cần đánh giá theo từng hàng. Nếu có thể biểu diễn bằng một aggregate chung hoặc join phù hợp, hãy so sánh kế hoạch và thời gian chạy trước khi chọn.

## 5. Subquery trong WHERE: so sánh ngưỡng và kiểm tra sự kiện

### 5.1. Scalar subquery: so sánh với trung bình toàn cục

Tìm các điểm đo có nhiệt độ cao hơn nhiệt độ trung bình của toàn bộ tập dữ liệu trong 24 giờ:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND temperature_c > (
      SELECT AVG(temperature_c)
      FROM sensor_readings
      WHERE time >= now() - INTERVAL '24 hours'
  )
ORDER BY time DESC;
```

Inner query trả về một giá trị trung bình. Query ngoài so sánh từng điểm với giá trị đó. Cả hai phía dùng cùng time range để mẫu số liệu và ngưỡng tham chiếu có cùng phạm vi thời gian.

Nếu subquery không có dữ liệu hợp lệ, `AVG` trả về `NULL`; phép so sánh `temperature_c > NULL` không là TRUE, vì vậy hàng không được trả về. Hãy kiểm tra dữ liệu đầu vào hoặc xử lý null theo yêu cầu nghiệp vụ.

### 5.2. Non-scalar subquery với IN: tìm thiết bị có cảnh báo

Giả sử `machine_events` lưu tag/field `device_id` và field `severity`. Tìm phép đo từ các thiết bị từng có cảnh báo critical trong 24 giờ:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND device_id IN (
      SELECT DISTINCT device_id
      FROM machine_events
      WHERE time >= now() - INTERVAL '24 hours'
        AND severity = 'critical'
  )
ORDER BY time DESC;
```

Inner query trả về một cột `device_id` có thể chứa nhiều giá trị. `IN` giữ những hàng đo có `device_id` nằm trong tập đó. Cách này phù hợp khi chỉ cần kiểm tra thành viên của tập, không cần lấy thêm cột mô tả từ bảng sự kiện.

### 5.3. EXISTS với correlated subquery: kiểm tra sự kiện cùng thiết bị và thời điểm

Tìm các phép đo có sự kiện critical cùng thiết bị và cùng timestamp:

```sql
SELECT
    r.time,
    r.site,
    r.device_id,
    r.temperature_c
FROM sensor_readings AS r
WHERE r.time >= now() - INTERVAL '24 hours'
  AND EXISTS (
      SELECT 1
      FROM machine_events AS e
      WHERE e.device_id = r.device_id
        AND e.time = r.time
        AND e.severity = 'critical'
  )
ORDER BY r.time DESC;
```

Inner query tham chiếu `r.device_id` và `r.time` từ query ngoài nên đây là correlated subquery. `EXISTS` chỉ kiểm tra có ít nhất một hàng phù hợp; nó không cần trả dữ liệu của hàng sự kiện ra ngoài.

Trong InfluxDB 3 SQL, `EXISTS`/`NOT EXISTS` hỗ trợ correlated subquery. Nếu chỉ cần kiểm tra sự tồn tại, `EXISTS` thường diễn đạt ý định rõ hơn việc đếm số hàng trong subquery.

### 5.4. NOT EXISTS: tìm phép đo không có sự kiện tương ứng

Tìm thiết bị có phép đo nhưng không có sự kiện critical tại đúng thời điểm:

```sql
SELECT
    r.time,
    r.device_id,
    r.temperature_c
FROM sensor_readings AS r
WHERE r.time >= now() - INTERVAL '6 hours'
  AND r.temperature_c >= 40.0
  AND NOT EXISTS (
      SELECT 1
      FROM machine_events AS e
      WHERE e.device_id = r.device_id
        AND e.time = r.time
        AND e.severity = 'critical'
  )
ORDER BY r.time DESC;
```

Đây là truy vấn tìm “điểm nóng chưa có event critical tương ứng”. Nó chỉ xác định không tồn tại event có cùng khóa và timestamp chính xác; nó không chứng minh hệ thống cảnh báo bị hỏng, vì event có thể được ghi trễ hoặc timestamp có sai lệch.

### 5.5. Cẩn thận với NULL trong NOT IN

Nếu subquery của `NOT IN` trả về một giá trị `NULL`, phép so sánh có thể thành UNKNOWN và loại cả những hàng người viết tưởng sẽ được giữ. Ví dụ:

```sql
-- Cẩn thận: tập kết quả có thể chứa NULL
SELECT device_id
FROM sensor_readings
WHERE device_id NOT IN (
    SELECT device_id
    FROM machine_events
);
```

Nếu `machine_events.device_id` có thể null, dùng `NOT EXISTS` với điều kiện tương quan thường an toàn và rõ nghĩa hơn:

```sql
SELECT r.device_id
FROM sensor_readings AS r
WHERE r.device_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM machine_events AS e
      WHERE e.device_id = r.device_id
  );
```

Điều kiện `r.device_id IS NOT NULL` nói rõ rằng chỉ muốn xét các phép đo có định danh thiết bị.

## 6. Subquery trong FROM và HAVING

### 6.1. FROM subquery: tổng hợp kết quả của một phép tổng hợp khác

Subquery trong `FROM` tạo một tập kết quả trung gian để query ngoài xử lý tiếp. Ví dụ tìm trung bình của mức nhiệt độ đỉnh theo từng thiết bị:

```sql
SELECT
    site,
    AVG(device_peak_temp) AS avg_device_peak
FROM (
    SELECT
        site,
        device_id,
        MAX(temperature_c) AS device_peak_temp
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, device_id
) AS per_device
GROUP BY site
ORDER BY site;
```

Inner query tạo một hàng cho mỗi thiết bị với nhiệt độ cao nhất. Outer query lấy trung bình các giá trị đỉnh đó theo site. Đây khác với `AVG(temperature_c)` trên toàn bộ điểm đo: mỗi thiết bị chỉ đóng góp một giá trị peak, không phải số lượng điểm đo của thiết bị đó.

### 6.2. HAVING với scalar subquery: so sánh nhóm với median chung

Ví dụ chỉ giữ các cửa sổ một giờ có nhiệt độ trung bình cao hơn median toàn nhà máy trong 24 giờ:

```sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
    AVG(temperature_c) AS avg_temp,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY DATE_BIN(INTERVAL '1 hour', time)
HAVING AVG(temperature_c) > (
    SELECT MEDIAN(temperature_c)
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
)
ORDER BY hour_start;
```

Inner query trả về một giá trị median làm baseline. `HAVING` so sánh aggregate của từng cửa sổ với ngưỡng đó. Đây là scalar, non-correlated subquery vì median không phụ thuộc vào từng cửa sổ bên ngoài.

### 6.3. HAVING với non-scalar subquery: giữ cửa sổ có cảnh báo

Giả sử `machine_events` ghi sự kiện cảnh báo có timestamp. Tìm các cửa sổ 15 phút có ít nhất một event severity critical:

```sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    MAX(temperature_c) AS peak_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY
    DATE_BIN(INTERVAL '15 minutes', time),
    site,
    device_id
HAVING DATE_BIN(INTERVAL '15 minutes', time) IN (
    SELECT DISTINCT
        DATE_BIN(INTERVAL '15 minutes', time)
    FROM machine_events
    WHERE time >= now() - INTERVAL '24 hours'
      AND severity = 'critical'
)
ORDER BY window_start DESC, site, device_id;
```

Inner query trả về một cột là các mốc đầu cửa sổ có cảnh báo. `IN` giữ các nhóm cảm biến có `window_start` nằm trong tập đó. Vì điều kiện chỉ so sánh thời gian cửa sổ, nếu muốn khớp đúng thiết bị/site, phải đưa thêm các chiều định danh vào subquery và điều kiện phù hợp; không mặc định mọi máy trong cùng 15 phút đều liên quan tới cùng một event.

### 6.4. HAVING với correlated subquery: baseline riêng cho từng site

Nếu mỗi nhà máy có mức vận hành bình thường khác nhau, so sánh từng nhóm với median của chính site đó:

```sql
SELECT
    DATE_BIN(INTERVAL '1 hour', s.time) AS hour_start,
    s.site,
    AVG(s.temperature_c) AS avg_temp
FROM sensor_readings AS s
WHERE s.time >= now() - INTERVAL '24 hours'
GROUP BY
    DATE_BIN(INTERVAL '1 hour', s.time),
    s.site
HAVING AVG(s.temperature_c) > (
    SELECT MEDIAN(b.temperature_c)
    FROM sensor_readings AS b
    WHERE b.site = s.site
      AND b.time >= now() - INTERVAL '24 hours'
    GROUP BY b.site
)
ORDER BY hour_start DESC, s.site;
```

Subquery tham chiếu `s.site` từ query ngoài, nên baseline thay đổi theo site. Hãy bảo đảm subquery trả tối đa một hàng cho mỗi site; `GROUP BY b.site` đáp ứng điều đó nếu `site` xác định một nhóm.

Correlated subquery dễ diễn đạt logic theo từng nhóm, nhưng thường tốn kém hơn non-correlated subquery. Với dữ liệu lớn, so sánh với cách tính bảng baseline một lần bằng CTE rồi join vào kết quả aggregate.

### 6.5. Subquery trong SELECT: bổ sung một giá trị mô tả

Subquery trong `SELECT` chỉ hỗ trợ scalar subquery. Ví dụ thêm mô tả event critical gần cùng timestamp/thiết bị:

```sql
SELECT
    s.time,
    s.device_id,
    s.temperature_c,
    (
        SELECT MAX(e.description)
        FROM machine_events AS e
        WHERE e.device_id = s.device_id
          AND e.time = s.time
          AND e.severity = 'critical'
    ) AS alert_description
FROM sensor_readings AS s
WHERE s.time >= now() - INTERVAL '6 hours'
ORDER BY s.time DESC;
```

Inner query trả về một giá trị mô tả (hoặc null nếu không có event phù hợp). Nếu cần trả nhiều cột của event hoặc nhiều event cho mỗi điểm đo, dùng `JOIN` thay vì scalar subquery.

## 7. Common table expression (CTE) với WITH

### 7.1. CTE là gì?

CTE (common table expression) là một truy vấn phụ có tên, khai báo bằng `WITH` ở đầu câu SQL. CTE giúp chia một query lớn thành các bước có ý nghĩa, sau đó query chính tham chiếu từng bước như một bảng:

```sql
WITH recent_readings AS (
    SELECT time, site, device_id, temperature_c
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '1 hour'
)
SELECT *
FROM recent_readings
WHERE temperature_c > 38.0;
```

Tên `recent_readings` chỉ có hiệu lực trong câu SQL hiện tại. CTE không tự tạo measurement/table mới, không ghi dữ liệu và không tồn tại sau khi câu lệnh kết thúc.

### 7.2. Nhiều CTE trong một WITH

Có thể khai báo nhiều CTE, phân tách bằng dấu phẩy. CTE phía sau có thể tham chiếu CTE được khai báo trước:

```sql
WITH recent AS (
    SELECT time, site, device_id, temperature_c
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
),
device_summary AS (
    SELECT
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        MAX(temperature_c) AS peak_temp,
        COUNT(*) AS samples
    FROM recent
    GROUP BY site, device_id
)
SELECT *
FROM device_summary
WHERE samples >= 10
  AND avg_temp > 38.0
ORDER BY avg_temp DESC;
```

Luồng đọc:

1. `recent` lọc thời gian và chỉ giữ các cột cần thiết.
2. `device_summary` tổng hợp theo site và thiết bị.
3. Query cuối lọc các nhóm đã tổng hợp và sắp xếp.

CTE giúp tách rõ phần lọc dữ liệu, phần tổng hợp và phần trình bày kết quả. Nếu cần lọc theo aggregate ngay trong CTE, có thể đặt `HAVING` trong phần định nghĩa CTE.

### 7.3. Đặt HAVING bên trong CTE

Ví dụ chỉ đưa các nhóm đủ số mẫu vào bước phân tích tiếp:

```sql
WITH hourly_device AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        MAX(temperature_c) AS peak_temp,
        COUNT(*) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY
        DATE_BIN(INTERVAL '1 hour', time),
        site,
        device_id
    HAVING COUNT(*) >= 5
)
SELECT
    hour_start,
    site,
    device_id,
    avg_temp,
    peak_temp,
    samples
FROM hourly_device
WHERE avg_temp > 38.0
   OR peak_temp > 45.0
ORDER BY hour_start DESC, peak_temp DESC;
```

Ở đây `HAVING COUNT(*) >= 5` lọc nhóm trong lúc tổng hợp. `WHERE avg_temp > 38.0 OR peak_temp > 45.0` ở query ngoài lọc các cột đã được CTE tính sẵn. Query ngoài không cần lặp lại biểu thức aggregate.

### 7.4. CTE thay cho correlated subquery lặp lại

Giả sử muốn so sánh trung bình theo giờ của mỗi site với median nền của chính site đó. Có thể tính baseline một lần thành CTE, rồi join với kết quả hourly:

```sql
WITH site_baseline AS (
    SELECT
        site,
        MEDIAN(temperature_c) AS baseline_temp
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '48 hours'
    GROUP BY site
),
hourly_metrics AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        site,
        AVG(temperature_c) AS avg_temp,
        COUNT(*) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY
        DATE_BIN(INTERVAL '1 hour', time),
        site
    HAVING COUNT(*) >= 5
)
SELECT
    h.hour_start,
    h.site,
    h.avg_temp,
    b.baseline_temp,
    h.samples
FROM hourly_metrics AS h
INNER JOIN site_baseline AS b
    ON h.site = b.site
WHERE h.avg_temp > b.baseline_temp
ORDER BY h.hour_start DESC, h.site;
```

Hai CTE có trách nhiệm riêng:

- `site_baseline` tính một ngưỡng median cho mỗi site trên bảy ngày.
- `hourly_metrics` tính số liệu theo giờ trên 24 giờ và chỉ giữ nhóm có ít nhất năm mẫu.
- Query cuối ghép theo `site` rồi so sánh hai giá trị đã tính.

Cách này có thể dễ tối ưu và đọc hơn correlated subquery khi cùng một baseline được dùng cho nhiều nhóm. Tuy nhiên, CTE không mặc định là cache hay bảng vật lý; bộ tối ưu SQL quyết định cách thực thi. Đo truy vấn trên dữ liệu thực tế và xem kế hoạch nếu cần.

### 7.5. CTE và subquery trong FROM: chọn theo độ rõ

Hai cách có thể diễn đạt cùng một logic:

```sql
-- Dùng subquery trong FROM
SELECT site, AVG(avg_temp) AS mean_hourly_temp
FROM (
    SELECT
        site,
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        AVG(temperature_c) AS avg_temp
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, DATE_BIN(INTERVAL '1 hour', time)
) AS hourly
GROUP BY site;
```

```sql
-- Dùng CTE đặt tên cho bước trung gian
WITH hourly AS (
    SELECT
        site,
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        AVG(temperature_c) AS avg_temp
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, DATE_BIN(INTERVAL '1 hour', time)
)
SELECT site, AVG(avg_temp) AS mean_hourly_temp
FROM hourly
GROUP BY site;
```

Chọn subquery nếu chỉ có một bước trung gian ngắn, nằm gọn trong một vị trí. Chọn CTE nếu bước trung gian có tên nghiệp vụ, được dùng lại hoặc query có nhiều tầng cần đọc độc lập.

## 8. Chọn giữa HAVING, subquery, CTE và JOIN

Các kỹ thuật này có thể kết hợp, nhưng mỗi kỹ thuật giải quyết một dạng bài toán khác nhau:

| Nhu cầu | Công cụ phù hợp | Ví dụ |
| --- | --- | --- |
| Lọc từng phép đo trước aggregate | `WHERE` | Chỉ đọc 24 giờ, site sản xuất, field không null |
| Lọc nhóm dựa trên kết quả aggregate | `HAVING` | Chỉ giữ device có `AVG(temp) > 38` |
| So sánh với một giá trị tham chiếu duy nhất | Scalar subquery | Điểm đo cao hơn `AVG(temp)` toàn cục |
| Kiểm tra giá trị thuộc một tập | `IN` + non-scalar subquery | Thiết bị nằm trong danh sách có event critical |
| Kiểm tra có/không có hàng liên quan | `EXISTS` / `NOT EXISTS` | Có event cùng device/time hay chưa |
| Tính một bảng trung gian để aggregate tiếp | Subquery trong `FROM` hoặc CTE | Peak từng device rồi tính trung bình theo site |
| Chia truy vấn dài thành các bước có tên | CTE trong `WITH` | Lọc readings → tính hourly metrics → áp ngưỡng |
| Lấy thêm cột từ bảng liên quan | `JOIN` | Trả event description, severity hoặc metadata cùng hàng đo |

### 8.1. Khi nào subquery có thể thay JOIN?

Nếu chỉ cần kiểm tra **có ít nhất một hàng liên quan**, `EXISTS` có thể diễn đạt rõ hơn join:

```sql
SELECT r.time, r.device_id, r.temperature_c
FROM sensor_readings AS r
WHERE r.time >= now() - INTERVAL '6 hours'
  AND EXISTS (
      SELECT 1
      FROM machine_events AS e
      WHERE e.device_id = r.device_id
        AND e.severity = 'critical'
  );
```

Join trực tiếp có thể nhân bản hàng đo nếu một thiết bị có nhiều event. `EXISTS` chỉ kiểm tra có match, nên không nhân bản hàng ngoài vì nhiều event trùng điều kiện.

### 8.2. Khi nào nên dùng JOIN?

Nếu cần trả thêm dữ liệu từ bảng event, ví dụ `description`, `severity`, `acknowledged`, hãy dùng JOIN:

```sql
SELECT
    r.time,
    r.device_id,
    r.temperature_c,
    e.severity,
    e.description
FROM sensor_readings AS r
INNER JOIN machine_events AS e
    ON e.device_id = r.device_id
   AND e.time = r.time
WHERE r.time >= now() - INTERVAL '6 hours'
  AND e.severity = 'critical'
ORDER BY r.time DESC;
```

Nếu một phép đo khớp nhiều event, query sẽ trả nhiều hàng cho phép đo đó. Hãy xác định có cần aggregate event, chọn event mới nhất, hoặc giữ tất cả event; đừng dùng `DISTINCT` chỉ để che hiện tượng nhân bản chưa được giải thích.

### 8.3. HAVING và WHERE trong truy vấn có subquery

Đặt điều kiện theo đúng giai đoạn:

- Điều kiện giới hạn dữ liệu đầu vào cho cả outer query hoặc inner query: `WHERE`.
- Điều kiện trên aggregate của từng nhóm: `HAVING`.
- Điều kiện tham chiếu một ngưỡng tính bằng query khác: subquery trong `WHERE` hoặc `HAVING` tùy ngưỡng áp cho từng hàng hay từng nhóm.

Ví dụ, nếu ngưỡng là median toàn nhà máy, có thể đặt scalar subquery trong `HAVING`. Nếu ngưỡng là median riêng từng site, correlated subquery hoặc CTE baseline + JOIN sẽ biểu đạt mối quan hệ đó.

## 9. Hiệu năng và giới hạn thực tế

### 9.1. Đưa time range và điều kiện chọn lọc vào sớm

Time-series thường có lượng điểm lớn. Đặt điều kiện trên cột `time` trong mỗi nhánh đọc dữ liệu:

```sql
WHERE time >= now() - INTERVAL '24 hours'
  AND time < now()
```

Nếu query ngoài có time range nhưng subquery bên trong lại quét toàn bộ lịch sử, phần subquery vẫn có thể xử lý lượng dữ liệu lớn. Chỉ mở rộng phạm vi khi baseline nghiệp vụ thật sự cần dài hơn.

### 9.2. Chỉ chọn cột cần thiết

Tránh `SELECT *` trong subquery khi query ngoài chỉ cần một khóa hoặc một aggregate. Ví dụ:

```sql
-- Gọn: trả một cột cho IN
SELECT DISTINCT device_id
FROM machine_events
WHERE time >= now() - INTERVAL '24 hours'
  AND severity = 'critical';
```

Subquery dùng với `IN` phải trả một cột; lấy thêm các cột không dùng sẽ làm câu lệnh sai hoặc phức tạp hơn.

### 9.3. Cân nhắc correlated subquery

Correlated subquery tham chiếu query ngoài và thường phải đánh giá theo các hàng của query ngoài. Tài liệu InfluxDB lưu ý loại này thường kém hiệu năng hơn non-correlated subquery. Nếu cần baseline cho nhiều site/device, thử:

1. Tính baseline theo key một lần trong CTE.
2. Aggregate dữ liệu đo theo cùng key.
3. JOIN hai kết quả trên key.

Sau đó so sánh với correlated subquery trên cùng time range và cùng dữ liệu. Không có một cách luôn nhanh nhất cho mọi cardinality và mọi phiên bản.

### 9.4. Tránh aggregate lặp lại

Nếu cùng một biểu thức phức tạp xuất hiện nhiều lần, cân nhắc đưa nó vào CTE:

```sql
WITH device_stats AS (
    SELECT
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        MAX(temperature_c) AS peak_temp,
        COUNT(*) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, device_id
)
SELECT *
FROM device_stats
WHERE samples >= 10
  AND avg_temp > 38
  AND peak_temp > 45;
```

CTE làm biểu thức dễ đọc và giảm lặp trong source query. Nó không bảo đảm aggregate chỉ tính đúng một lần hoặc kết quả được lưu vật lý; hãy dựa vào kế hoạch thực thi và phép đo thực tế.

### 9.5. Giữ đúng grain và tránh nhân bản hàng

Trước khi chọn subquery hoặc join, xác định grain của kết quả: một hàng là một điểm đo, một thiết bị mỗi giờ, hay một thiết bị mỗi ngày? Nếu query ngoài có một hàng cho mỗi thiết bị nhưng subquery/join trả nhiều hàng cho mỗi thiết bị, kết quả có thể bị nhân bản.

Các cách kiểm soát:

- Dùng `DISTINCT` trong subquery danh sách khóa khi cần loại khóa lặp.
- Dùng `GROUP BY` để đưa dữ liệu về đúng grain trước khi join.
- Dùng `EXISTS` khi chỉ cần kiểm tra sự tồn tại, không cần trả các hàng liên quan.
- Kiểm tra số hàng trước và sau mỗi bước; không thêm `DISTINCT` ở cuối khi chưa hiểu nguyên nhân duplicate.

### 9.6. Giới hạn time range và sản phẩm InfluxDB 3

InfluxDB 3 Core hiện giới hạn truy vấn vào khoảng **72 giờ** cho dữ liệu gần đây hoặc lịch sử nhằm bảo đảm hiệu năng. Giới hạn và cấu hình truy vấn có thể khác giữa Core, Enterprise và các dịch vụ Cloud. Nếu query baseline cần dữ liệu dài hơn, kiểm tra đúng sản phẩm, phiên bản và hướng dẫn time-range của deployment trước khi thiết kế.

## 10. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `WHERE AVG(temp) > 38` báo lỗi | Aggregate đặt ở giai đoạn lọc hàng | Chuyển điều kiện aggregate sang `HAVING` |
| `HAVING` không giữ nhóm nào | Ngưỡng, time range hoặc aggregate không đúng kỳ vọng | Kiểm tra số nhóm và giá trị aggregate trước khi thêm HAVING |
| Scalar subquery báo trả nhiều hàng | Inner query không thực sự tạo một giá trị | Thêm aggregate, lọc đúng key hoặc thiết kế lại thành `IN`/`EXISTS` |
| Subquery trong `IN` báo sai số cột | Inner query trả nhiều hơn một cột | Chỉ SELECT khóa cần so sánh |
| `NOT IN` trả rỗng bất ngờ | Tập con có `NULL` | Dùng `NOT EXISTS` hoặc lọc null trong inner query |
| Correlated subquery không tìm thấy cột ngoài | Alias/phạm vi tham chiếu sai | Đặt alias cho query ngoài và dùng alias đó trong inner query |
| CTE không tìm thấy tên | Sai thứ tự khai báo hoặc tên CTE | Khai báo CTE trước khi tham chiếu, kiểm tra chính tả |
| CTE trả số liệu khác kỳ vọng | Lọc ở bước sai hoặc aggregate trước khi lọc | Kiểm tra WHERE trong CTE, GROUP BY và HAVING |
| Kết quả join nhân bản | Một khóa có nhiều hàng ở bảng liên quan | Xác định grain, aggregate/deduplicate hoặc dùng EXISTS |
| Query chạy lâu | Time range rộng, correlated subquery hoặc subquery quét lại dữ liệu | Giới hạn thời gian, lọc cột sớm, thử CTE baseline và đo lại |

### 10.1. Quy trình debug

1. Chạy riêng inner query để xem nó trả một giá trị, một cột nhiều hàng hay nhiều cột.
2. Xác nhận scalar subquery thật sự chỉ trả tối đa một hàng.
3. Với `IN`/`NOT IN`, kiểm tra cột trả về và khả năng có null.
4. Với correlated subquery, xác nhận alias ngoài được tham chiếu đúng và điều kiện liên kết có đủ khóa.
5. Với `HAVING`, chạy cùng `SELECT`/`GROUP BY` nhưng bỏ `HAVING` để xem aggregate trước khi lọc.
6. Với CTE, chạy từng CTE độc lập (thay query cuối bằng `SELECT * FROM cte_name`) để xác nhận từng tầng.
7. So sánh số hàng và time range giữa các bước để tìm nơi dữ liệu bị loại hoặc nhân bản.

## 11. Bài lab: tổng hợp nhiệt độ và đối chiếu cảnh báo

Lab giả định InfluxDB 3 Core có database chứa hai table:

- `sensor_readings`: `time`, `site`, `device_id`, `temperature_c`.
- `machine_events`: `time`, `site`, `device_id`, `severity`, `description`.

Tên bảng/cột là ví dụ; thay theo schema thật. Dùng time range ngắn trong giới hạn của deployment. Các câu lệnh dưới đây chỉ đọc dữ liệu.

### Bước 1 — Lọc hàng đầu vào

```sql
SELECT time, site, device_id, temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
  AND temperature_c IS NOT NULL
LIMIT 20;
```

Xác nhận dữ liệu có trong khoảng thời gian, giá trị null và các tag nhận diện.

### Bước 2 — Aggregate và HAVING

```sql
SELECT
    site,
    device_id,
    AVG(temperature_c) AS avg_temp,
    COUNT(temperature_c) AS samples,
    MAX(temperature_c) AS peak_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY site, device_id
HAVING AVG(temperature_c) > 38
   AND COUNT(temperature_c) >= 5
ORDER BY avg_temp DESC;
```

So sánh kết quả khi thay `HAVING` bằng điều kiện trên từng hàng ở `WHERE`. Giải thích vì sao hai cách không tương đương.

### Bước 3 — Scalar subquery

```sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
  AND temperature_c > (
      SELECT AVG(temperature_c)
      FROM sensor_readings
      WHERE time >= now() - INTERVAL '6 hours'
  );
```

Ghi lại giá trị trung bình do inner query trả về và giải thích nó được dùng làm ngưỡng như thế nào.

### Bước 4 — IN và EXISTS

```sql
SELECT DISTINCT device_id
FROM sensor_readings
WHERE device_id IN (
    SELECT device_id
    FROM machine_events
    WHERE time >= now() - INTERVAL '6 hours'
      AND severity = 'critical'
);
```

Thử viết lại bằng `EXISTS` tương quan theo device_id. So sánh kết quả và giải thích sự khác nhau về cách diễn đạt.

### Bước 5 — CTE nhiều bước

```sql
WITH device_hourly AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        MAX(temperature_c) AS peak_temp,
        COUNT(*) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '6 hours'
    GROUP BY
        DATE_BIN(INTERVAL '1 hour', time),
        site,
        device_id
    HAVING COUNT(*) >= 3
),
alert_hours AS (
    SELECT *
    FROM device_hourly
    WHERE avg_temp > 38
       OR peak_temp > 45
)
SELECT *
FROM alert_hours
ORDER BY hour_start DESC, site, device_id;
```

Giải thích nhiệm vụ của từng CTE, số hàng sau mỗi tầng và tại sao `HAVING` nằm trong `device_hourly` còn `WHERE` nằm trong `alert_hours`.

### Bước 6 — Bài tập mở rộng

1. Thay ngưỡng chung bằng median riêng từng site qua correlated subquery.
2. Viết lại câu trên bằng CTE `site_baseline` và JOIN.
3. Tìm phép đo nhiệt độ cao không có event critical cùng thiết bị/timestamp bằng `NOT EXISTS`.
4. Cố ý để inner query trả nhiều hàng trong ngữ cảnh scalar; quan sát lỗi và sửa lại.
5. Thêm một giá trị null vào cột khóa thử nghiệm và so sánh `NOT IN` với `NOT EXISTS`.
6. Đo thời gian chạy của correlated subquery và CTE baseline trên cùng khoảng dữ liệu.

## 12. Khác biệt giữa InfluxDB 3 SQL, InfluxQL và Flux

### 12.1. SQL trong InfluxDB 3

SQL của InfluxDB 3 Core được xây dựng trên Apache Arrow DataFusion và hỗ trợ các cấu trúc truy vấn quan hệ như `HAVING`, subquery, `WITH`/CTE, JOIN, UNION và window function. Các ví dụ trong bài dùng cú pháp SQL của InfluxDB 3.

### 12.2. InfluxQL không phải SQL đầy đủ

InfluxQL là ngôn ngữ SQL-like cho InfluxDB 1.x và compatibility APIs. InfluxQL **không hỗ trợ mệnh đề `HAVING`**; có thể dùng subquery trong `FROM` để tạo kết quả aggregate trung gian rồi query ngoài lọc kết quả tương tự. Không sao chép nguyên ví dụ `HAVING` của SQL sang InfluxQL.

### 12.3. Flux thuộc thế hệ InfluxDB 2.x

Flux là ngôn ngữ pipeline dùng trong InfluxDB 2.x, với mô hình stream of tables và các hàm như `filter()`, `group()`, `aggregateWindow()`. Flux không phải cú pháp SQL và không được hỗ trợ chính thức trên các sản phẩm InfluxDB 3. Khi làm việc với InfluxDB 3, dùng SQL hoặc InfluxQL theo khả năng của sản phẩm.

### 12.4. Kiểm tra đúng sản phẩm và phiên bản

InfluxDB 3 Core, Enterprise và các dịch vụ Cloud có chung định hướng SQL nhưng có thể khác về giới hạn time range, API, quyền truy cập và cấu hình. Trước khi đưa truy vấn vào dashboard/ứng dụng:

- Xác nhận engine và phiên bản server.
- Kiểm tra SQL reference của đúng sản phẩm.
- Kiểm tra time range được hỗ trợ.
- Thử câu truy vấn con trong query editor/CLI của môi trường đích.
- Đo thời gian chạy và số hàng trả về trên dữ liệu đại diện.

## 13. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 3 Core — HAVING clause](https://docs.influxdata.com/influxdb3/core/reference/sql/having/): vị trí HAVING sau GROUP BY, trước ORDER BY và khác biệt với WHERE.
2. [InfluxDB 3 Core — Subqueries](https://docs.influxdata.com/influxdb3/core/reference/sql/subqueries/): subquery trong SELECT/FROM/WHERE/HAVING; scalar, non-scalar, correlated và non-correlated.
3. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): cú pháp SELECT, GROUP BY, HAVING, WITH, aggregate và các clause.
4. [InfluxDB 3 Core — Basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): cách đọc dữ liệu bằng SQL và giới hạn query time.
5. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL, InfluxQL và khác biệt với Flux.
6. [InfluxDB 3 Core — InfluxQL subqueries](https://docs.influxdata.com/influxdb3/core/reference/influxql/subqueries/): cách dùng subquery trong InfluxQL khi không có HAVING.

**Ghi nhớ:** `WHERE` lọc hàng trước aggregate; `HAVING` lọc nhóm sau aggregate. Scalar subquery trả một giá trị; non-scalar subquery dùng với `IN`/`EXISTS` theo quy tắc số cột và kiểu operator. Correlated subquery tham chiếu hàng ngoài và có thể tốn kém hơn. CTE trong `WITH` đặt tên cho các bước truy vấn trung gian, giúp câu SQL dễ đọc và dễ kiểm tra. Hãy giới hạn time range, giữ đúng grain, chú ý NULL và kiểm tra cú pháp trên đúng sản phẩm InfluxDB 3 đang chạy.
