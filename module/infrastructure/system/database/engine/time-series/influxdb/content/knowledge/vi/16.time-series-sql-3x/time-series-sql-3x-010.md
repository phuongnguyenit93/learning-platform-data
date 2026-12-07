# Top N, giá trị mới nhất và xếp hạng theo từng thiết bị

> **Chương:** SQL thời gian (3.x)  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Chọn Top N toàn cục và theo từng thiết bị; lấy điểm đo hoặc trạng thái mới nhất; xếp hạng giá trị theo nhóm bằng `ROW_NUMBER()`, `RANK()` và `DENSE_RANK()` trong SQL của InfluxDB 3 Core.

## 1. Bài toán: Top N toàn hệ thống khác Top N của từng thiết bị

Một nhà máy có hàng trăm máy bơm, mỗi máy gửi nhiệt độ, áp suất và trạng thái theo thời gian. Đội vận hành cần trả lời ba câu hỏi:

1. **Top N toàn nhà máy:** những điểm đo nhiệt độ cao nhất trong 24 giờ qua là gì?
2. **Top N theo từng thiết bị:** ba điểm nhiệt độ cao nhất của mỗi máy bơm là những điểm nào?
3. **Giá trị mới nhất:** mỗi máy hiện ghi nhận nhiệt độ và trạng thái gì, vào thời điểm nào?

Các câu hỏi nghe giống nhau nhưng cần cách truy vấn khác nhau:

- `ORDER BY ... LIMIT N` chọn N hàng của **toàn bộ kết quả**.
- `ROW_NUMBER() OVER (PARTITION BY device_id ORDER BY ...)` đánh số hàng riêng trong từng thiết bị; bọc trong CTE/subquery rồi lọc `row_number <= N` để lấy Top N mỗi nhóm.
- `RANK()` và `DENSE_RANK()` giữ các giá trị đồng hạng theo quy tắc xếp hạng; phù hợp khi cần bao gồm các trường hợp hòa điểm ở ranh giới Top N.
- `selector_last(value, time)` trả về struct gồm timestamp và giá trị được chọn cho mỗi nhóm; phù hợp khi cần giá trị cuối của một field.

Ví dụ Top 10 toàn cục:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY temperature_c DESC, time DESC
LIMIT 10;
```

Truy vấn trên chỉ trả tối đa 10 hàng của toàn nhà máy. Nếu một thiết bị chiếm cả 10 vị trí, kết quả không tự bổ sung hàng từ thiết bị khác. Đó là lý do cần window function khi đề bài là Top N **cho từng thiết bị**.

Sau bài, người học có thể chọn đúng kỹ thuật theo grain dữ liệu, giải thích cách xử lý đồng hạng, lấy bản ghi mới nhất có đủ cột liên quan, và tránh nhầm thời điểm mới nhất với giá trị lớn nhất.

## 2. `ORDER BY` và `LIMIT`: Top N toàn cục

### 2.1. Sắp xếp rồi giới hạn số hàng

`ORDER BY` xác định thứ tự của kết quả; `LIMIT` giới hạn tổng số hàng trả về. Ví dụ tìm 5 điểm áp suất thấp nhất trong 6 giờ:

```sql
SELECT
    time,
    site,
    device_id,
    pressure_bar
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
  AND pressure_bar IS NOT NULL
ORDER BY pressure_bar ASC, time DESC
LIMIT 5;
```

`ASC` đưa giá trị nhỏ lên trước; `DESC` đưa giá trị lớn lên trước. Có thể thêm cột phụ trong `ORDER BY` để định nghĩa cách sắp xếp khi hai giá trị bằng nhau. Ở ví dụ này, nếu hai điểm có cùng áp suất thì điểm mới hơn được xếp trước.

### 2.2. Top N theo một metric

Ví dụ Top 20 điểm có CPU usage cao nhất:

```sql
SELECT
    time,
    host,
    cpu,
    usage_user
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY usage_user DESC, time DESC
LIMIT 20;
```

Điều kiện thời gian nằm trong `WHERE`, trước khi sắp xếp và giới hạn. Như vậy “Top 20” có nghĩa là Top 20 **trong một giờ được chọn**, không phải Top 20 của toàn bộ lịch sử.

### 2.3. LIMIT không phải Top N cho từng nhóm

Giả sử có 100 thiết bị và muốn lấy 3 điểm cao nhất từ mỗi thiết bị. Câu sau không đáp ứng yêu cầu:

```sql
SELECT site, device_id, time, temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY temperature_c DESC
LIMIT 3;
```

Nó trả tối đa 3 hàng toàn cục. `LIMIT 3` không được khởi động lại khi SQL chuyển sang thiết bị tiếp theo. Cần dùng window function với `PARTITION BY` ở phần sau.

### 2.4. ORDER BY ngoài và ORDER BY trong OVER là hai việc riêng

Trong truy vấn có window function:

- `ORDER BY` bên trong `OVER (...)` xác định thứ tự tính số thứ tự/xếp hạng **trong mỗi partition**.
- `ORDER BY` ở cuối câu SQL xác định thứ tự **hiển thị kết quả cuối cùng**.

Không giả định thứ tự đánh số bên trong window tự động là thứ tự dòng trả về cho client. Nếu cần kết quả được trình bày theo site, thiết bị và thứ hạng, hãy viết thêm `ORDER BY site, device_id, rn` ở query ngoài.

## 3. Window function: PARTITION BY, ORDER BY và xếp hạng

### 3.1. PARTITION BY chia nhóm nhưng không gộp hàng

Window function tính giá trị trên một cửa sổ hàng liên quan đến hàng hiện tại và vẫn giữ từng hàng đầu vào. `PARTITION BY` chia tập hàng thành các nhóm độc lập; mỗi thiết bị có một chuỗi thứ tự riêng.

Ví dụ đánh số các phép đo của từng máy theo thời gian mới nhất:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c,
    ROW_NUMBER() OVER (
        PARTITION BY site, device_id
        ORDER BY time DESC
    ) AS recency_no
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY site, device_id, recency_no;
```

Với mỗi cặp `site`, `device_id`, hàng mới nhất nhận `recency_no = 1`, hàng tiếp theo nhận 2, v.v. Window function không làm mất các hàng còn lại; nó thêm cột tính toán vào mỗi hàng.

### 3.2. PARTITION BY phải thể hiện đúng danh tính nhóm

Nếu `device_id` chỉ duy nhất trong từng site, hãy phân vùng theo cả `site` và `device_id`. Nếu chỉ dùng `PARTITION BY device_id`, hai thiết bị trùng ID ở hai site có thể bị xếp chung một partition.

Tương tự, nếu cần xếp hạng riêng theo `site`, dùng `PARTITION BY site`. Nếu muốn xếp hạng toàn nhà máy, bỏ `PARTITION BY` để mọi hàng nằm trong cùng một partition.

### 3.3. ROW_NUMBER, RANK và DENSE_RANK

Ba hàm thường dùng có cách xử lý đồng hạng khác nhau:

| Giá trị theo thứ tự giảm dần | `ROW_NUMBER()` | `RANK()` | `DENSE_RANK()` |
| --- | ---: | ---: | ---: |
| 99.0 | 1 | 1 | 1 |
| 99.0 | 2 | 1 | 1 |
| 97.0 | 3 | 3 | 2 |
| 95.0 | 4 | 4 | 3 |

- `ROW_NUMBER()` luôn cấp số thứ tự duy nhất cho từng hàng; hai hàng cùng giá trị vẫn có số khác nhau.
- `RANK()` gán cùng hạng cho giá trị bằng nhau và bỏ qua số hạng tiếp theo (sau hạng 1 có hai hàng, hạng kế là 3).
- `DENSE_RANK()` cũng gán cùng hạng cho giá trị bằng nhau nhưng không bỏ số (hạng kế tiếp là 2).

Chọn `ROW_NUMBER()` khi cần đúng N hàng mỗi nhóm. Chọn `RANK()` hoặc `DENSE_RANK()` khi yêu cầu nghiệp vụ là giữ các giá trị đồng hạng; khi đó kết quả có thể nhiều hơn N hàng.

### 3.4. Tie-breaker để kết quả ổn định

Nếu chỉ viết `ORDER BY temperature_c DESC`, nhiều hàng cùng nhiệt độ không có thứ tự phụ được xác định. `ROW_NUMBER()` vẫn đánh số duy nhất nhưng thứ tự giữa các hàng bằng điểm có thể không ổn định qua lần chạy.

Thêm một cột phụ có ý nghĩa, chẳng hạn `time DESC`, `sensor_id ASC` hoặc `event_id ASC`:

```sql
ROW_NUMBER() OVER (
    PARTITION BY site, device_id
    ORDER BY temperature_c DESC, time DESC, sensor_id ASC
)
```

Chỉ dùng `sensor_id` hoặc `event_id` nếu cột đó thực sự tồn tại và có ý nghĩa phân biệt hàng trong schema. Không bịa một tie-breaker không ổn định như thứ tự vật lý mà storage trả về.

## 4. Top N theo từng thiết bị bằng ROW_NUMBER

### 4.1. Lấy ba điểm nhiệt độ cao nhất của mỗi máy

Window function được tính trong `SELECT`; không thể lọc alias của window ngay ở `WHERE` cùng cấp vì `WHERE` được xử lý trước window expression. Hãy đặt phép xếp hạng trong CTE hoặc subquery, rồi lọc ở query ngoài:

```sql
WITH ranked_readings AS (
    SELECT
        time,
        site,
        device_id,
        temperature_c,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY temperature_c DESC, time DESC
        ) AS rn
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
)
SELECT
    time,
    site,
    device_id,
    temperature_c,
    rn
FROM ranked_readings
WHERE rn <= 3
ORDER BY site, device_id, rn;
```

Kết quả có tối đa ba hàng cho mỗi cặp site/thiết bị. Một thiết bị có ít hơn ba điểm hợp lệ sẽ trả ít hàng hơn; không có hàng giả được tạo để đủ N.

### 4.2. Top N theo từng site

Nếu câu hỏi là ba máy có nhiệt độ trung bình cao nhất trong từng site, trước hết phải aggregate về một hàng cho mỗi máy, rồi xếp hạng các hàng aggregate:

```sql
WITH device_average AS (
    SELECT
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        COUNT(temperature_c) AS sample_count
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
    GROUP BY site, device_id
),
ranked_devices AS (
    SELECT
        site,
        device_id,
        avg_temp,
        sample_count,
        ROW_NUMBER() OVER (
            PARTITION BY site
            ORDER BY avg_temp DESC, device_id ASC
        ) AS rn
    FROM device_average
    WHERE sample_count >= 10
)
SELECT site, device_id, avg_temp, sample_count, rn
FROM ranked_devices
WHERE rn <= 3
ORDER BY site, rn;
```

Điểm quan trọng là **xếp hạng sau aggregate**. Nếu xếp hạng trực tiếp trên `sensor_readings`, query sẽ xếp hạng từng điểm đo chứ không phải trung bình của thiết bị.

### 4.3. Giữ các trường hợp đồng hạng ở ranh giới Top N

Nếu yêu cầu “Top 3 nhiệt độ, bao gồm mọi thiết bị đồng hạng ở vị trí thứ ba”, dùng `RANK()` thay cho `ROW_NUMBER()`:

```sql
WITH ranked AS (
    SELECT
        time,
        site,
        device_id,
        temperature_c,
        RANK() OVER (
            PARTITION BY site, device_id
            ORDER BY temperature_c DESC
        ) AS temp_rank
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
)
SELECT *
FROM ranked
WHERE temp_rank <= 3
ORDER BY site, device_id, temp_rank, time DESC;
```

Nếu hai hàng cùng nhiệt độ cao nhất, cả hai đều có hạng 1; hạng tiếp theo có thể là 3. `RANK() <= 3` có thể trả hơn ba hàng trong một thiết bị. `DENSE_RANK() <= 3` giữ ba mức giá trị khác nhau đầu tiên, kể cả khi mỗi mức có nhiều hàng.

## 5. Lấy giá trị mới nhất theo từng thiết bị

### 5.1. Dùng ROW_NUMBER để lấy toàn bộ hàng mới nhất

Khi cần cả timestamp, trạng thái, nhiệt độ, áp suất và metadata của cùng một record, xếp hạng theo thời gian giảm dần rồi lấy hàng số 1:

```sql
WITH latest_per_device AS (
    SELECT
        time,
        site,
        device_id,
        state,
        temperature_c,
        pressure_bar,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY time DESC, sample_id DESC
        ) AS rn
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
)
SELECT
    site,
    device_id,
    time AS latest_time,
    state,
    temperature_c,
    pressure_bar
FROM latest_per_device
WHERE rn = 1
ORDER BY site, device_id;
```

`sample_id` ở ví dụ là cột tie-breaker giả định của schema. Nếu bảng không có cột này, bỏ nó và dùng một cột định danh ổn định khác nếu có. Khi mỗi thiết bị có thể có nhiều hàng cùng timestamp, chỉ `ORDER BY time DESC` không xác định được hàng nào được chọn ở vị trí 1.

Query này lấy **một hàng mới nhất trong 24 giờ gần nhất của mỗi thiết bị**. Nếu một thiết bị không có record trong khoảng 24 giờ, thiết bị đó không xuất hiện. Tăng hoặc thay đổi time range nếu yêu cầu là “latest available” trong phạm vi lưu trữ mà deployment cho phép.

### 5.2. Lấy latest value của một field bằng selector_last

Nếu chỉ cần giá trị cuối cùng của một field và timestamp tương ứng, InfluxDB 3 SQL có selector `selector_last(expression, timestamp)`. Selector trả về một struct có hai thuộc tính `time` và `value`:

```sql
SELECT
    site,
    device_id,
    selector_last(temperature_c, time)['time'] AS latest_temp_time,
    selector_last(temperature_c, time)['value'] AS latest_temp
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id
ORDER BY site, device_id;
```

Mỗi nhóm site/thiết bị trả một timestamp và giá trị nhiệt độ được selector chọn theo thứ tự thời gian tăng dần (tức điểm cuối trong nhóm). Dùng selector này khi cần một cặp timestamp/giá trị cho một biểu thức; không nhầm nó với `MAX(temperature_c)`.

### 5.3. Latest state và latest metric

Có thể áp dụng selector cho field khác:

```sql
SELECT
    site,
    device_id,
    selector_last(state, time)['time'] AS state_time,
    selector_last(state, time)['value'] AS latest_state
FROM machine_status
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id;
```

Ví dụ trên chỉ trả trạng thái cuối cùng theo từng thiết bị. Nếu cần cả trạng thái, nhiệt độ, áp suất và các cột khác **cùng một record mới nhất**, dùng `ROW_NUMBER()` trên bảng gốc. Gọi `selector_last()` riêng cho nhiều field có thể chọn timestamp khác nhau nếu các field được cập nhật ở những thời điểm khác nhau; không ghép các kết quả độc lập rồi giả định chúng thuộc cùng một record.

### 5.4. Phân biệt LAST, MAX và selector_max

| Biểu thức | Trả về | Câu hỏi được trả lời |
| --- | --- | --- |
| `selector_last(value, time)` | Struct gồm timestamp và value ở điểm cuối theo thời gian | Giá trị này gần nhất được ghi khi nào? |
| `last_value(value ORDER BY time)` | Giá trị cuối theo thứ tự được chỉ định | Giá trị cuối trong nhóm là bao nhiêu? |
| `MAX(value)` | Giá trị lớn nhất, không kèm timestamp của hàng đó | Giá trị nào cao nhất? |
| `selector_max(value, time)` | Struct gồm timestamp và giá trị lớn nhất | Đỉnh lớn nhất xuất hiện khi nào? |
| `MAX(time)` | Timestamp lớn nhất trong nhóm | Mốc thời gian lớn nhất là gì? |

Ví dụ: máy có nhiệt độ 45 °C lúc 08:00, sau đó giảm còn 37 °C lúc 09:00. `selector_last(temperature_c, time)` trả 37 °C lúc 09:00; `MAX(temperature_c)` trả 45 °C; `selector_max(temperature_c, time)` trả 45 °C cùng timestamp 08:00. “Mới nhất” không đồng nghĩa với “lớn nhất”.

## 6. Xếp hạng sự kiện và trạng thái theo thiết bị

### 6.1. Top 2 sự kiện gần nhất của từng máy

Nếu cần danh sách hai sự kiện gần nhất theo mỗi máy, xếp hạng theo timestamp giảm dần:

```sql
WITH recent_events AS (
    SELECT
        time,
        site,
        device_id,
        severity,
        event_type,
        description,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY time DESC, event_id DESC
        ) AS rn
    FROM machine_events
    WHERE time >= now() - INTERVAL '7 days'
)
SELECT
    time,
    site,
    device_id,
    severity,
    event_type,
    description,
    rn
FROM recent_events
WHERE rn <= 2
ORDER BY site, device_id, rn;
```

`event_id` là cột định danh sự kiện giả định để xử lý hai event cùng timestamp. Nếu không có cột như vậy, hãy dùng khóa ổn định có thật trong schema hoặc chấp nhận rằng thứ tự giữa các hàng trùng timestamp không được xác định hoàn toàn.

### 6.2. Xếp hạng mức độ nghiêm trọng theo thiết bị

Giả sử có cột số `severity_score`, Top 3 sự kiện nghiêm trọng nhất mỗi thiết bị:

```sql
WITH ranked_events AS (
    SELECT
        time,
        site,
        device_id,
        severity,
        severity_score,
        event_type,
        RANK() OVER (
            PARTITION BY site, device_id
            ORDER BY severity_score DESC
        ) AS severity_rank
    FROM machine_events
    WHERE time >= now() - INTERVAL '7 days'
      AND severity_score IS NOT NULL
)
SELECT *
FROM ranked_events
WHERE severity_rank <= 3
ORDER BY site, device_id, severity_rank, time DESC;
```

`RANK()` phù hợp nếu các event có cùng severity score phải được giữ cùng hạng. Nếu dashboard cần đúng ba event cho mỗi thiết bị, đổi sang `ROW_NUMBER()` và bổ sung tie-breaker.

### 6.3. Thiết bị chưa gửi dữ liệu gần đây

Có thể dùng kết quả latest-per-device để phát hiện thiết bị cũ hơn ngưỡng thời gian:

```sql
WITH latest AS (
    SELECT
        site,
        device_id,
        MAX(time) AS latest_time
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
    GROUP BY site, device_id
)
SELECT
    site,
    device_id,
    latest_time,
    now() - latest_time AS age_since_last_point
FROM latest
WHERE latest_time < now() - INTERVAL '10 minutes'
ORDER BY latest_time ASC;
```

Ở đây `MAX(time)` chỉ dùng để xác định timestamp lớn nhất của nhóm, không cố trả thêm các field của hàng đó. Nếu cần `state` hoặc `temperature_c` ở đúng timestamp mới nhất, dùng mẫu `ROW_NUMBER()` ở mục 5.1. Vì đầu vào chỉ xét 24 giờ, thiết bị không có điểm trong toàn bộ 24 giờ sẽ không xuất hiện; để phát hiện cả trường hợp đó, cần danh mục thiết bị làm nguồn chuẩn và LEFT JOIN.

## 7. Top N theo từng cửa sổ thời gian

Trong phân tích time-series, Top N thường cần tính lại theo mỗi cửa sổ: ví dụ ba thiết bị có nhiệt độ trung bình cao nhất **trong từng giờ**, hoặc năm host có CPU usage cao nhất trong mỗi 15 phút.

### 7.1. Aggregate theo cửa sổ rồi xếp hạng trong cửa sổ

Ví dụ lấy Top 3 thiết bị theo nhiệt độ trung bình ở mỗi site và mỗi giờ:

```sql
WITH hourly_device AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS window_start,
        site,
        device_id,
        AVG(temperature_c) AS avg_temp,
        COUNT(temperature_c) AS samples
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
    GROUP BY
        DATE_BIN(INTERVAL '1 hour', time),
        site,
        device_id
),
ranked_hourly AS (
    SELECT
        window_start,
        site,
        device_id,
        avg_temp,
        samples,
        ROW_NUMBER() OVER (
            PARTITION BY window_start, site
            ORDER BY avg_temp DESC, device_id ASC
        ) AS rn
    FROM hourly_device
    WHERE samples >= 5
)
SELECT
    window_start,
    site,
    device_id,
    avg_temp,
    samples,
    rn
FROM ranked_hourly
WHERE rn <= 3
ORDER BY window_start DESC, site, rn;
```

Thứ tự xử lý rất quan trọng:

1. `WHERE` giới hạn dữ liệu gốc vào 24 giờ và loại giá trị null.
2. `GROUP BY DATE_BIN(...), site, device_id` tạo một hàng cho mỗi thiết bị trong mỗi cửa sổ giờ.
3. `ROW_NUMBER()` phân vùng theo `window_start` và `site`, nên thứ tự xếp hạng được khởi động lại cho từng site trong từng giờ.
4. Query ngoài giữ ba thiết bị đầu tiên của từng partition.

Nếu bỏ `window_start` khỏi `PARTITION BY`, query chỉ xếp hạng thiết bị theo toàn bộ 24 giờ, không phải xếp hạng lại trong mỗi giờ.

### 7.2. Dùng RANK nếu phải giữ mọi thiết bị đồng hạng

Thay `ROW_NUMBER()` bằng `RANK()` khi muốn giữ mọi thiết bị có cùng điểm trung bình tại ranh giới Top 3. Có thể trả hơn ba thiết bị trong một giờ nếu có đồng hạng. `DENSE_RANK()` sẽ chọn ba mức điểm trung bình cao nhất, không bỏ qua thứ hạng sau các giá trị bằng nhau.

### 7.3. Cửa sổ thời gian và múi giờ

`DATE_BIN()` gom timestamp theo khoảng cố định. Khi so sánh kết quả giữa dashboard và báo cáo ca trực, xác định rõ timestamp đang ở UTC hay đã chuyển múi giờ; không cộng/trừ offset ở nhiều tầng query. Nếu dùng giờ địa phương có DST, một ngày có thể dài 23 hoặc 25 giờ; không mặc định mỗi ngày lịch luôn là 24 giờ.

## 8. Last Values Cache cho truy vấn latest lặp lại

Khi dashboard liên tục cần giá trị mới nhất của một số tag set, InfluxDB 3 Core có **Last Values Cache (LVC)**. Cache lưu N giá trị gần nhất theo series hoặc column hierarchy trong bộ nhớ. Đây là cơ chế tối ưu được cấu hình riêng; một câu `selector_last()` thông thường không tự động có nghĩa là truy vấn LVC.

Sau khi quản trị viên tạo LVC cho bảng, SQL đọc cache qua hàm `last_cache()` trong `FROM`:

```sql
SELECT
    room,
    temp
FROM last_cache('home', 'homeCache')
WHERE room = 'Kitchen';
```

Tên bảng và tên cache trong ví dụ là giả định; phải thay bằng cấu hình đã tạo trên server. `last_cache()` là hàm SQL riêng của InfluxDB 3 Core; InfluxQL không hỗ trợ hàm này. Nếu cache chưa được cấu hình hoặc tên cache sai, query không thể dùng nó như một bảng thông thường.

Chọn cách truy vấn theo nhu cầu:

| Nhu cầu | Cách phù hợp |
| --- | --- |
| Ad hoc query, không có cache chuyên dụng | `ROW_NUMBER()` hoặc `selector_last()` |
| Lấy một field và timestamp mới nhất trong từng nhóm | `selector_last(value, time)` |
| Lấy cả hàng mới nhất gồm nhiều cột | `ROW_NUMBER() ... ORDER BY time DESC` |
| Dashboard đọc liên tục last N values từ series/tag hierarchy đã cấu hình | `last_cache()` |

LVC có giới hạn cấu hình và phạm vi dữ liệu riêng. Đọc tài liệu quản trị cache và xác nhận cache bao phủ đúng bảng, cột/tag hierarchy trước khi chuyển dashboard sang `last_cache()`.

## 9. Phạm vi thời gian quyết định ý nghĩa Top N và latest

### 9.1. Xếp hạng chỉ trong tập hàng sau WHERE

Window function chỉ nhìn thấy những hàng còn lại sau `FROM`/`WHERE`. Do đó:

- `WHERE time >= now() - INTERVAL '1 hour'` rồi xếp hạng sẽ cho Top N trong một giờ.
- `WHERE time >= now() - INTERVAL '24 hours'` rồi `ROW_NUMBER() ... ORDER BY time DESC` sẽ cho điểm mới nhất trong 24 giờ.
- Nếu thiết bị không có điểm trong time range, thiết bị không xuất hiện trong kết quả; query không tự tạo hàng đại diện cho thiết bị im lặng.

Đừng gọi kết quả là “giá trị mới nhất hiện tại” nếu query chỉ tìm trong 15 phút gần nhất. Hãy ghi rõ time range trên dashboard hoặc trong tài liệu báo cáo.

### 9.2. Lưu ý giới hạn truy vấn InfluxDB 3 Core

InfluxDB 3 Core giới hạn time range truy vấn vào khoảng **72 giờ** theo cấu hình mặc định nhằm kiểm soát số file Parquet và hiệu năng. Giới hạn thực tế có thể thấp hơn tùy dữ liệu/file; có thể điều chỉnh `query-file-limit`, nhưng tăng giới hạn có thể làm tăng độ trễ, bộ nhớ và nguy cơ OOM. Nếu cần tìm latest trên lịch sử dài hơn hoặc chạy Top N toàn lịch sử, kiểm tra cấu hình và cân nhắc InfluxDB 3 Enterprise hoặc một quy trình tổng hợp phù hợp.

### 9.3. Latest theo thiết bị không tự bao gồm thiết bị chưa từng gửi dữ liệu

Các truy vấn `GROUP BY device_id` hoặc `PARTITION BY device_id` chỉ trả về thiết bị có hàng trong input. Muốn liệt kê cả thiết bị chưa gửi dữ liệu trong khoảng, cần có một bảng danh mục thiết bị làm nguồn chuẩn và `LEFT JOIN` với kết quả latest. Không thể suy ra các ID chưa từng xuất hiện chỉ từ bảng measurements.

## 10. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Top 3 chỉ có ba hàng toàn hệ thống | Dùng `ORDER BY ... LIMIT 3` thay vì partition | Dùng `ROW_NUMBER() OVER (PARTITION BY ...)` rồi lọc ở query ngoài |
| Mỗi thiết bị có nhiều hơn N hàng | Dùng `RANK()`/`DENSE_RANK()` và có đồng hạng | Dùng `ROW_NUMBER()` nếu cần đúng N hàng; giữ rank nếu cần bao gồm ties |
| Hạng thay đổi giữa các lần chạy | Window `ORDER BY` không có tie-breaker | Thêm timestamp/ID ổn định vào thứ tự xếp hạng |
| Thiết bị biến mất khỏi latest report | Không có điểm trong time range đã lọc | Nới time range hoặc LEFT JOIN với danh mục thiết bị |
| Latest value khác với max value | Nhầm điểm mới nhất với điểm có giá trị lớn nhất | Dùng `selector_last()` cho latest; `selector_max()` cho maximum và timestamp |
| Timestamp mới nhất không đi cùng metric | Dùng `MAX(time)` riêng và `MAX(value)` riêng | Dùng `ROW_NUMBER()` để lấy cả hàng hoặc `selector_last()` cho đúng field |
| Trạng thái và nhiệt độ có timestamp khác nhau | Mỗi field được cập nhật ở thời điểm khác nhau | Lấy latest row chung nếu cùng record; nếu mỗi field độc lập, giữ timestamp riêng |
| Window function không dùng được trong WHERE | WHERE được xử lý trước window expression | Đặt window trong CTE/subquery, lọc alias ở query ngoài |
| Query latest lâu | Quét time range quá rộng hoặc query dashboard lặp lại | Giới hạn thời gian, chọn cột cần thiết, cân nhắc Last Values Cache |
| Query vượt giới hạn time range | InfluxDB 3 Core chạm giới hạn file/query | Thu hẹp khoảng, xem `query-file-limit` và khả năng deployment |

### 10.1. Checklist trước khi phát hành truy vấn

1. Xác định “Top N” là toàn cục, theo thiết bị, theo site hay theo cửa sổ thời gian.
2. Xác định thứ hạng dựa trên từng điểm đo hay aggregate của nhóm.
3. Đặt time range rõ ràng trong mỗi nhánh đọc dữ liệu.
4. Chọn `ROW_NUMBER`, `RANK` hay `DENSE_RANK` theo yêu cầu đồng hạng.
5. Bổ sung tie-breaker ổn định nếu cần thứ tự xác định.
6. Với latest, xác nhận cần một field hay toàn bộ hàng mới nhất.
7. Kiểm tra thiết bị không có dữ liệu trong time range và null ở field được xếp hạng.
8. Kiểm tra query range và giới hạn của Core/Enterprise trước khi triển khai dashboard.

## 11. Bài lab: Top N và latest cho cảm biến nhà máy

Lab giả định InfluxDB 3 Core có các bảng:

- `sensor_readings(time, site, device_id, sample_id, temperature_c, pressure_bar, state)`.
- `machine_status(time, site, device_id, state)`.
- `machine_events(time, site, device_id, event_id, severity, event_type, description)`.

Tên bảng/cột là ví dụ; thay theo schema thật. Chỉ chạy truy vấn đọc trên bucket/database thử nghiệm.

### Bước 1 — Top 10 toàn cục

```sql
SELECT time, site, device_id, temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
  AND temperature_c IS NOT NULL
ORDER BY temperature_c DESC, time DESC
LIMIT 10;
```

Đếm số hàng và xem có thiết bị nào chiếm nhiều vị trí không.

### Bước 2 — Top 3 theo thiết bị

```sql
WITH ranked AS (
    SELECT
        time,
        site,
        device_id,
        temperature_c,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY temperature_c DESC, time DESC, sample_id DESC
        ) AS rn
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
      AND temperature_c IS NOT NULL
)
SELECT *
FROM ranked
WHERE rn <= 3
ORDER BY site, device_id, rn;
```

Kiểm tra mỗi cặp site/thiết bị có tối đa ba hàng.

### Bước 3 — So sánh cách xử lý đồng hạng

Thay `ROW_NUMBER()` lần lượt bằng `RANK()` và `DENSE_RANK()`. Tạo hoặc tìm dữ liệu có hai điểm nhiệt độ bằng nhau; giải thích vì sao số hàng đầu ra có thể khác nhau.

### Bước 4 — Lấy toàn bộ hàng mới nhất

```sql
WITH latest AS (
    SELECT
        time,
        site,
        device_id,
        state,
        temperature_c,
        pressure_bar,
        ROW_NUMBER() OVER (
            PARTITION BY site, device_id
            ORDER BY time DESC, sample_id DESC
        ) AS rn
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '24 hours'
)
SELECT site, device_id, time, state, temperature_c, pressure_bar
FROM latest
WHERE rn = 1
ORDER BY site, device_id;
```

Kiểm tra `time` có thực sự là timestamp của hàng được chọn không. So sánh với cách lấy `MAX(time)` riêng để thấy vì sao không nên ghép timestamp với giá trị aggregate độc lập.

### Bước 5 — Latest value bằng selector

```sql
SELECT
    site,
    device_id,
    selector_last(temperature_c, time)['time'] AS latest_time,
    selector_last(temperature_c, time)['value'] AS latest_temperature
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id;
```

So sánh timestamp và value với kết quả bước 4. Nếu có nhiều field được cập nhật không đồng thời, giải thích vì sao selector từng field có thể trả timestamp khác nhau.

### Bước 6 — Top 3 thiết bị theo giờ

Viết lại truy vấn Top 3 ở mục 7.1 và thay cửa sổ một giờ bằng 15 phút. Kiểm tra `PARTITION BY` có chứa `window_start` để thứ hạng được khởi động lại ở mỗi cửa sổ hay không.

### Bước 7 — Phân tích thiết bị không có dữ liệu

Chọn một time range ngắn mà một thiết bị không gửi điểm đo. Xác nhận thiết bị không xuất hiện trong truy vấn latest-per-device. Giải thích cần bảng danh mục thiết bị và LEFT JOIN ra sao để dashboard vẫn hiển thị thiết bị đó với `latest_time` null.

## 12. SQL thời gian trong InfluxDB 3 và các ngôn ngữ khác

InfluxDB 3 Core hỗ trợ SQL và InfluxQL. SQL dùng engine Apache DataFusion và hỗ trợ window functions, `OVER`, `PARTITION BY`, `ROW_NUMBER`, `RANK`, `DENSE_RANK`, selector functions và `last_cache()`. InfluxQL có cú pháp SQL-like nhưng không cung cấp đầy đủ khả năng window ranking như SQL; không chép nguyên truy vấn `ROW_NUMBER() OVER (...)` sang InfluxQL.

Flux là ngôn ngữ pipeline của InfluxDB 2.x, dùng `group()`, `sort()`, `last()` và các phép biến đổi stream of tables. Flux không được hỗ trợ trên InfluxDB 3. Khi triển khai, xác nhận đúng sản phẩm và query language; ví dụ trong bài dùng SQL của InfluxDB 3 Core.

## 13. Tài liệu chính thức để kiểm chứng

1. [SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/): `OVER`, `PARTITION BY`, `ORDER BY`, `ROW_NUMBER`, `RANK`, `DENSE_RANK` và window frame.
2. [SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): `ORDER BY`, `LIMIT`, `WITH` và cú pháp SQL của InfluxDB 3 Core.
3. [SQL selector functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/selector/): `selector_first`, `selector_last`, `selector_max`, struct `time`/`value` và cách truy cập bằng bracket notation.
4. [SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/): `last_value`, `max`, `first_value` và khác biệt giữa aggregate và selector.
5. [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL, time range khoảng 72 giờ của Core và Last Values Cache.
6. [Query a Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/query/): hàm SQL `last_cache()` và yêu cầu cache đã được cấu hình.
7. [SQL cache functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/cache/): `last_cache()` và `distinct_cache()`.

**Ghi nhớ:** `ORDER BY ... LIMIT N` là Top N toàn cục. Top N theo thiết bị cần `PARTITION BY` và một tầng query ngoài để lọc thứ hạng. `ROW_NUMBER()` cho đúng N hàng; `RANK()`/`DENSE_RANK()` giữ đồng hạng theo quy tắc riêng. Lấy điểm mới nhất bằng thứ tự `time DESC` hoặc `selector_last()`; `MAX(value)` chỉ tìm giá trị lớn nhất. Time range trong `WHERE` xác định tập hàng mà Top N/latest được tính, vì vậy phải nêu rõ phạm vi thời gian và xử lý thiết bị không có dữ liệu.
