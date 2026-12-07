# LAG, LEAD và so sánh các bản ghi trong cùng chuỗi

> **Chương:** SQL thời gian (3.x). **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Bài này hướng dẫn dùng các hàm cửa sổ SQL `LAG()` và `LEAD()` trong InfluxDB 3 để lấy giá trị của bản ghi trước hoặc sau bản ghi hiện tại. Từ đó, bạn có thể tính chênh lệch nhiệt độ, tốc độ tăng của counter, phát hiện thay đổi trạng thái và đối chiếu các lần đo trong cùng một chuỗi sensor.

Dữ liệu chuỗi thời gian thường cần được so sánh theo trình tự: nhiệt độ hiện tại cao hơn lần đo trước bao nhiêu, số request tăng thế nào kể từ lần lấy mẫu trước, trạng thái dịch vụ có vừa đổi không, hoặc bản ghi kế tiếp của cảm biến xuất hiện khi nào. `LAG()` và `LEAD()` thực hiện những phép so sánh này trên các hàng của một cửa sổ, không cần tự ghép bảng cho trường hợp liền kề thông thường.

Điểm quyết định tính đúng là xác định **một chuỗi logic** bằng `PARTITION BY` và xác định thứ tự thời gian bằng `ORDER BY` bên trong `OVER`. Nếu partition thiếu tag định danh, giá trị của hai thiết bị có thể bị so chéo. Nếu thứ tự không xác định, “bản ghi trước” có thể không phải lần đo trước theo thời gian.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích window function, partition và thứ tự hàng trong InfluxDB 3 SQL.
2. Dùng `LAG(expression, offset, default)` để lấy giá trị từ hàng trước.
3. Dùng `LEAD(expression, offset, default)` để lấy giá trị từ hàng sau.
4. Chọn các tag cần thiết trong `PARTITION BY` để chỉ so sánh các bản ghi cùng sensor/host/series.
5. Tính delta, phần trăm thay đổi, khoảng thời gian giữa các lần đo và tốc độ thay đổi.
6. Phân biệt “hàng trước” với “đúng thời điểm cách đây một khoảng cố định”.
7. Xử lý hàng đầu/cuối partition, giá trị NULL, timestamp trùng và dữ liệu lấy mẫu không đều.
8. Dùng `LAG()` để tính mức tăng counter và xử lý trường hợp counter reset.
9. Biết khi nào dùng self-join thay cho LAG/LEAD và cách kiểm thử kết quả.

## 2. Window function trong InfluxDB 3 SQL

### 2.1. Window function giữ lại từng hàng

Aggregate thông thường như `AVG(temp_c) GROUP BY sensor_id` gom nhiều hàng thành một hàng cho mỗi nhóm. Window function thực hiện phép tính trên một tập hàng liên quan nhưng vẫn giữ từng hàng đầu vào; kết quả được thêm thành cột mới.

Ví dụ, mỗi lần đo nhiệt độ vẫn xuất hiện trong kết quả, đồng thời có thêm nhiệt độ trung bình của sensor:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    AVG(temp_c) OVER (PARTITION BY sensor_id) AS sensor_avg
FROM temperature
ORDER BY sensor_id, time;
~~~

`LAG` và `LEAD` cũng trả về một giá trị trên mỗi hàng. Khác với `AVG`, chúng tra cứu giá trị ở vị trí hàng trước/sau trong partition.

### 2.2. Cấu trúc OVER

Cú pháp khái quát:

~~~sql
function(expression, offset, default)
OVER (
    PARTITION BY column_a, column_b
    ORDER BY time ASC
)
~~~

- `PARTITION BY` chia các hàng thành các nhóm độc lập. Hàm chỉ tìm hàng trước/sau bên trong partition hiện tại.
- `ORDER BY` bên trong `OVER` xác định thứ tự xử lý hàng cho window function.
- `ASC` sắp xếp tăng dần; với timestamp, thời gian cũ đứng trước thời gian mới.
- `offset` xác định lùi/tiến bao nhiêu hàng, không phải bao nhiêu giây.
- `default` là giá trị thay thế khi vị trí offset nằm ngoài partition.

`ORDER BY` bên trong `OVER` khác `ORDER BY` ở cuối câu SQL. Cái đầu quyết định hàng nào là trước/sau để tính LAG/LEAD; cái sau chỉ quyết định thứ tự trình bày kết quả trả về. Nên khai báo cả hai khi cần kết quả dễ đọc và ổn định.

### 2.3. Partition phải đại diện đúng một chuỗi logic

Trong InfluxDB 3, một measurement được truy vấn như một bảng SQL. Các tag key thường trở thành cột dùng mô tả series; field key là các cột dữ liệu. Hãy partition theo các tag định danh cần thiết để một phép so sánh không đi qua ranh giới sensor.

Ví dụ:

| time | site | sensor_id | room | temp_c |
| --- | --- | --- | --- | ---: |
| 10:00 | hcm | th-01 | lab | 25.0 |
| 10:01 | hcm | th-02 | lab | 30.0 |
| 10:02 | hcm | th-01 | lab | 25.5 |
| 10:03 | hcm | th-02 | lab | 31.0 |

Nếu partition chỉ theo `room`, các sensor cùng phòng sẽ bị xếp chung một chuỗi. Với `sensor_id` duy nhất toàn hệ thống, có thể dùng:

~~~sql
PARTITION BY sensor_id
~~~

Nếu sensor ID chỉ duy nhất trong từng site, phải dùng cả hai:

~~~sql
PARTITION BY site, sensor_id
~~~

Nguyên tắc là chọn đủ tag để xác định cùng một đối tượng đo. Không partition theo một tag có giá trị giống nhau ở nhiều thiết bị nếu những thiết bị đó cần được so sánh độc lập.

### 2.4. Vì sao cần ORDER BY time?

Nếu không có thứ tự trong window, SQL không có cơ sở nghiệp vụ để xác định “hàng trước” và “hàng sau”. Với chuỗi thời gian, thường dùng:

~~~sql
OVER (
    PARTITION BY site, sensor_id
    ORDER BY time ASC
)
~~~

Khi đó:

- `LAG(temp_c, 1)` lấy nhiệt độ của lần đo trước theo thời gian.
- `LEAD(temp_c, 1)` lấy nhiệt độ của lần đo kế tiếp theo thời gian.
- `LAG(temp_c, 2)` lấy giá trị cách hai hàng trước trong cùng sensor.
- `LEAD(temp_c, 2)` lấy giá trị cách hai hàng sau trong cùng sensor.

Nếu nhiều hàng trong cùng partition có timestamp trùng nhau, `ORDER BY time` có thể chưa tạo thứ tự duy nhất. Hãy thêm cột phân định ổn định như sequence/event ID nếu schema có cột đó. Không dựa vào thứ tự vật lý mà engine tình cờ trả về.

## 3. LAG(): lấy giá trị của hàng trước

### 3.1. Cú pháp và tham số

~~~sql
LAG(expression [, offset [, default]])
OVER (
    PARTITION BY ...
    ORDER BY ...
)
~~~

| Tham số | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `expression` | Giá trị cần lấy từ hàng trước | Có thể là cột hoặc biểu thức |
| `offset` | Số hàng lùi về trước hàng hiện tại | Mặc định là 1 |
| `default` | Giá trị trả về khi offset nằm ngoài partition | Nếu bỏ qua, kết quả là NULL; kiểu phải tương thích với expression |
| `PARTITION BY` | Phạm vi các hàng được phép so sánh | Không bắt buộc nếu muốn so toàn bộ kết quả như một chuỗi |
| `ORDER BY` | Thứ tự để xác định hàng trước | Nên khai báo rõ, thường là `time ASC` |

Ví dụ lấy nhiệt độ trước đó của từng sensor:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS previous_temp
FROM temperature
ORDER BY sensor_id, time;
~~~

`LAG(temp_c)` tương đương `LAG(temp_c, 1)`. Hàng đầu tiên của mỗi partition không có hàng trước nên `previous_temp` là `NULL`.

### 3.2. Offset là vị trí hàng, không phải thời gian

Với dữ liệu đo mỗi phút, `LAG(temp_c, 1)` thường tương ứng lần đo trước một phút. Nhưng nếu sensor gửi không đều, hai lần đo có thể cách nhau 30 giây, 7 phút hoặc lâu hơn.

Ví dụ:

| time | temp_c |
| --- | ---: |
| 10:00 | 20.0 |
| 10:02 | 21.0 |
| 10:15 | 23.0 |

Tại 10:15, `LAG(temp_c, 1)` trả 21.0 của hàng trước lúc 10:02. Nó không tìm giá trị ở đúng 10:14 hoặc 09:15. Vì vậy, tên alias nên là `previous_temp` hoặc `previous_reading` thay vì `temp_1m_ago` nếu chu kỳ đo không được đảm bảo.

### 3.3. Giá trị mặc định ở đầu partition

Có thể cung cấp giá trị mặc định:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c, 1, 0.0) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS previous_temp
FROM temperature
ORDER BY sensor_id, time;
~~~

Ở hàng đầu tiên của mỗi sensor, `previous_temp` nhận 0.0 thay vì NULL. Chỉ dùng mặc định này nếu 0 là một giá trị thay thế có ý nghĩa trong nghiệp vụ. Với nhiệt độ, áp suất hoặc độ ẩm, 0 có thể là số đo thật và sẽ làm người đọc hiểu nhầm rằng đã có một lần đo trước bằng 0.

Thông thường, giữ NULL giúp biểu diễn đúng việc “không có hàng trước”. Nếu cần phân biệt không có hàng trước với hàng trước có field NULL, hãy kiểm tra thêm khóa thời gian/định danh hoặc dùng cột phụ thích hợp.

### 3.4. Lấy nhiều hàng trước

Offset lớn hơn 1 hữu ích khi cần so sánh với một số lần đo trước:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c, 1) OVER (
        PARTITION BY sensor_id ORDER BY time
    ) AS previous_temp,
    LAG(temp_c, 2) OVER (
        PARTITION BY sensor_id ORDER BY time
    ) AS two_readings_ago
FROM temperature
ORDER BY sensor_id, time;
~~~

Với dữ liệu đều đặn mỗi 5 phút, offset 2 tương ứng khoảng 10 phút trước. Với dữ liệu không đều, nó chỉ có nghĩa là hai hàng trước. Cần xem lại khoảng cách timestamp trước khi diễn giải thành thời lượng.

### 3.5. LAG có thể lấy biểu thức, không chỉ một field

Ngoài field trực tiếp, expression có thể là phép tính. Tuy nhiên, để dễ đọc và tránh lặp logic, thường nên tạo alias trong CTE/subquery rồi so sánh ở lớp ngoài:

~~~sql
WITH previous_readings AS (
    SELECT
        time,
        sensor_id,
        temp_c,
        LAG(temp_c) OVER (
            PARTITION BY sensor_id
            ORDER BY time
        ) AS previous_temp
    FROM temperature
)
SELECT
    time,
    sensor_id,
    temp_c,
    previous_temp,
    temp_c - previous_temp AS temp_delta
FROM previous_readings
ORDER BY sensor_id, time;
~~~

CTE giúp tách hai việc: trước tiên xác định giá trị ở hàng trước; sau đó dùng giá trị đó để tính delta hoặc phần trăm thay đổi.


## 4. LEAD(): lấy giá trị của hàng sau

### 4.1. Cú pháp và tham số

~~~sql
LEAD(expression [, offset [, default]])
OVER (
    PARTITION BY ...
    ORDER BY ...
)
~~~

`LEAD` có cùng cách khai báo với `LAG`, nhưng di chuyển về phía hàng sau trong partition theo thứ tự đã chọn.

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LEAD(temp_c, 1) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS next_temp
FROM temperature
ORDER BY sensor_id, time;
~~~

Với `ORDER BY time ASC`, `next_temp` là giá trị của lần đo tiếp theo theo thời gian. Hàng cuối cùng của mỗi sensor không có hàng sau nên trả về NULL nếu không cung cấp default.

### 4.2. Khi nào dùng LEAD?

- Xem lần đo kế tiếp để tính chênh lệch tiến về phía trước.
- Đối chiếu trạng thái hiện tại với trạng thái kế tiếp để xác định điểm sắp chuyển trạng thái.
- Tính khoảng thời gian tới lần ghi tiếp theo.
- Kiểm tra khoảng cách giữa các event và tìm những khoảng trống bất thường.
- Gắn thời điểm kết thúc của một khoảng với bản ghi bắt đầu nếu dữ liệu đã được biểu diễn theo event boundary.

Ví dụ tính delta tới lần đo kế tiếp:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LEAD(temp_c) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) - temp_c AS next_temp_delta
FROM temperature
ORDER BY sensor_id, time;
~~~

Delta dương có nghĩa giá trị lần đo kế tiếp cao hơn hiện tại; delta âm có nghĩa giá trị giảm. Đây là so sánh với hàng sau trong dữ liệu đã lưu, không phải dự báo tương lai.

### 4.3. Offset và default của LEAD

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LEAD(temp_c, 2, -1.0) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS temp_two_rows_ahead
FROM temperature
ORDER BY sensor_id, time;
~~~

Offset 2 lấy giá trị ở hai hàng sau trong cùng partition. Nếu không có hàng ở vị trí đó, biểu thức trả -1.0. Default phải tương thích kiểu với expression; không dùng sentinel tùy tiện nếu nó có thể bị hiểu nhầm là số đo thật.

## 5. Dataset thực hành: hai cảm biến có chu kỳ đo khác nhau

### 5.1. Dữ liệu mẫu

Dùng measurement `temperature` với tags `site` và `sensor_id`, field `temp_c`. Hai sensor gửi mẫu không cùng nhịp:

| time (UTC) | site | sensor_id | temp_c |
| --- | --- | --- | ---: |
| 2025-01-01 10:00 | hcm | th-01 | 20.0 |
| 2025-01-01 10:05 | hcm | th-01 | 22.0 |
| 2025-01-01 10:15 | hcm | th-01 | 21.5 |
| 2025-01-01 10:30 | hcm | th-01 | 25.0 |
| 2025-01-01 10:00 | hcm | th-02 | 30.0 |
| 2025-01-01 10:10 | hcm | th-02 | 31.0 |
| 2025-01-01 10:20 | hcm | th-02 | 33.0 |
| 2025-01-01 10:30 | hcm | th-02 | 32.0 |

Trong ví dụ, `sensor_id` phân biệt hai chuỗi. Nếu sensor ID chỉ duy nhất trong từng site, vẫn nên partition theo cả `site` và `sensor_id` để không so chéo dữ liệu khi mở rộng sang nhiều địa điểm.

### 5.2. Query lấy previous, next và delta

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    LAG(temp_c, 1) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS previous_temp,
    temp_c - LAG(temp_c, 1) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS delta_from_previous,
    LEAD(temp_c, 1) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS next_temp
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time < '2025-01-01T11:00:00Z'
ORDER BY site, sensor_id, time;
~~~

Kết quả mong đợi:

| sensor_id | time | temp_c | previous_temp | delta_from_previous | next_temp |
| --- | --- | ---: | ---: | ---: | ---: |
| th-01 | 10:00 | 20.0 | NULL | NULL | 22.0 |
| th-01 | 10:05 | 22.0 | 20.0 | 2.0 | 21.5 |
| th-01 | 10:15 | 21.5 | 22.0 | -0.5 | 25.0 |
| th-01 | 10:30 | 25.0 | 21.5 | 3.5 | NULL |
| th-02 | 10:00 | 30.0 | NULL | NULL | 31.0 |
| th-02 | 10:10 | 31.0 | 30.0 | 1.0 | 33.0 |
| th-02 | 10:20 | 33.0 | 31.0 | 2.0 | 32.0 |
| th-02 | 10:30 | 32.0 | 33.0 | -1.0 | NULL |

Hàng đầu và cuối của mỗi sensor có NULL ở cột không có hàng lân cận. Giá trị của th-01 không bao giờ được dùng làm previous/next của th-02 vì `PARTITION BY site, sensor_id` tách hai chuỗi.

### 5.3. Tính phần trăm thay đổi

Phần trăm thay đổi so với lần đo trước:

\[
\text{percent change} =
\frac{\text{current} - \text{previous}}{\text{previous}} \times 100
\]

Dùng CTE để chỉ tính LAG một lần:

~~~sql
WITH compared AS (
    SELECT
        time,
        site,
        sensor_id,
        temp_c,
        LAG(temp_c) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_temp
    FROM temperature
    WHERE
        time >= '2025-01-01T10:00:00Z'
        AND time < '2025-01-01T11:00:00Z'
)
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    previous_temp,
    temp_c - previous_temp AS delta_temp,
    CASE
        WHEN previous_temp IS NULL OR previous_temp = 0 THEN NULL
        ELSE ROUND(
            100.0 * (temp_c - previous_temp) / previous_temp,
            2
        )
    END AS percent_change
FROM compared
ORDER BY site, sensor_id, time;
~~~

Điều kiện trong `CASE` tránh chia cho 0 và giữ NULL khi chưa có giá trị trước đó. Với sensor th-01:

- 10:05: tăng 2.0°C, tương đương 10%.
- 10:15: giảm 0.5°C, tương đương khoảng -2.27%.
- 10:30: tăng 3.5°C, tương đương khoảng 16.28%.

Phần trăm thay đổi không thay thế delta tuyệt đối. Khi giá trị trước gần 0, tỷ lệ phần trăm có thể rất lớn dù thay đổi tuyệt đối nhỏ.

### 5.4. Tính khoảng cách thời gian giữa hai lần đo

Có thể dùng `LAG(time)` để biết lần đo trước cách hiện tại bao lâu:

~~~sql
WITH intervals AS (
    SELECT
        time,
        site,
        sensor_id,
        temp_c,
        LAG(time) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
)
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    previous_time,
    to_unixtime(time) - to_unixtime(previous_time) AS seconds_since_previous
FROM intervals
ORDER BY site, sensor_id, time;
~~~

Với th-01, khoảng cách giữa các lần đo lần lượt là 300, 600 và 900 giây. Với th-02, mỗi khoảng cách là 600 giây. Hàng đầu tiên mỗi sensor có `previous_time = NULL` nên số giây cũng NULL.

Đây là cách kiểm tra dữ liệu có đúng chu kỳ dự kiến không. Nếu sensor được cấu hình gửi mỗi 5 phút nhưng `seconds_since_previous` có lúc là 1.800 giây, có thể nguồn bị trễ hoặc mất mẫu. LAG giúp phát hiện gap nhưng không tự xác định nguyên nhân.

## 6. So sánh hàng trước/hàng sau với thời điểm cố định

### 6.1. LAG không phải truy vấn “đúng một giờ trước”

Giả sử sensor ghi lúc 10:00, 10:07 và 11:00. Tại 11:00:

- `LAG(value, 1)` lấy giá trị ở 10:07 vì đó là hàng trước.
- Nó không lấy một giá trị đúng lúc 10:00 chỉ vì đó là một giờ trước.
- Nếu cần đúng thời điểm 10:00, phải so sánh timestamp bằng interval arithmetic.

Đây là điểm quan trọng khi dữ liệu lấy mẫu không đều, bị trễ hoặc có sự kiện chỉ phát khi giá trị thay đổi.

### 6.2. Self-join cho đúng một giờ trước

Ví dụ lấy giá trị của cùng sensor tại chính xác một giờ trước:

~~~sql
SELECT
    current.time,
    current.site,
    current.sensor_id,
    current.temp_c AS current_temp,
    previous.temp_c AS temp_one_hour_ago,
    current.temp_c - previous.temp_c AS hourly_delta
FROM temperature AS current
LEFT JOIN temperature AS previous
    ON current.site = previous.site
    AND current.sensor_id = previous.sensor_id
    AND previous.time = current.time - INTERVAL '1 hour'
WHERE
    current.time >= '2025-01-01T10:00:00Z'
    AND current.time < '2025-01-01T12:00:00Z'
ORDER BY current.site, current.sensor_id, current.time;
~~~

`LEFT JOIN` giữ lại lần đo hiện tại ngay cả khi không có bản ghi đúng một giờ trước; khi đó các cột `previous` là NULL. Các điều kiện join phải bao gồm toàn bộ tag định danh series, nếu thiếu sensor/site thì có thể ghép nhầm hai đối tượng.

### 6.3. Khi nào dùng LAG, khi nào dùng self-join?

| Yêu cầu | Cách làm | Vì sao |
| --- | --- | --- |
| So với lần đo liền trước | `LAG(value, 1)` | Offset theo vị trí hàng |
| So với hai lần đo trước | `LAG(value, 2)` | Offset theo vị trí hàng |
| So với lần đo liền sau | `LEAD(value, 1)` | Tra cứu hàng kế tiếp |
| So với đúng 15 phút trước | Self-join theo `time - INTERVAL '15 minutes'` | Khớp timestamp mục tiêu |
| So với bản ghi gần nhất trước một thời điểm nhưng không nhất thiết đúng giờ | Join có điều kiện thời gian và chọn bản ghi gần nhất theo logic phù hợp | Cần quy tắc nearest-match |
| Tìm khoảng trống giữa các lần đo | `time - LAG(time)` hoặc chênh lệch epoch | Đo khoảng cách thực tế giữa hàng liền trước |

Không thay self-join bằng `LAG(value, 1)` khi yêu cầu nghiệp vụ là một khoảng thời gian chính xác. Hai thao tác trả lời hai câu hỏi khác nhau.

## 7. Phân tích trạng thái và phát hiện thay đổi

### 7.1. Phát hiện trạng thái vừa thay đổi

Giả sử measurement `service_health` có field `state` và tag `host`. Có thể lấy trạng thái trước:

~~~sql
WITH state_history AS (
    SELECT
        time,
        host,
        state,
        LAG(state) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_state
    FROM service_health
)
SELECT
    time,
    host,
    previous_state,
    state AS current_state,
    CASE
        WHEN previous_state IS NULL THEN 'first_observation'
        WHEN previous_state <> state THEN 'changed'
        ELSE 'unchanged'
    END AS state_change
FROM state_history
ORDER BY host, time;
~~~

Hàng đầu tiên mỗi host là `first_observation` vì chưa có state trước. Khi state khác state trước, kết quả là `changed`. Đây là cách phát hiện thay đổi giữa hai lần quan sát; nó không tự khẳng định thời điểm transition thực sự nằm chính xác tại timestamp hiện tại nếu nguồn chỉ lấy mẫu định kỳ.

### 7.2. Chỉ lấy những hàng có transition

Có thể bọc truy vấn trên thành CTE rồi lọc `state_change = 'changed'` ở lớp ngoài. Không nên đặt điều kiện so sánh state sau LAG trong cùng WHERE trước khi window function được tính, vì WHERE loại hàng trước khi cửa sổ nhìn thấy chúng.

Ví dụ:

~~~sql
WITH state_history AS (
    SELECT
        time,
        host,
        state,
        LAG(state) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_state
    FROM service_health
),
transitions AS (
    SELECT
        time,
        host,
        previous_state,
        state AS current_state
    FROM state_history
    WHERE previous_state IS NOT NULL
      AND previous_state <> state
)
SELECT *
FROM transitions
ORDER BY host, time;
~~~

### 7.3. Dùng LEAD để xác định thời điểm bản ghi kế tiếp

`LEAD(time)` có thể thêm timestamp của lần đo sau:

~~~sql
SELECT
    time,
    host,
    state,
    LEAD(time) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS next_time,
    LEAD(state) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS next_state
FROM service_health
ORDER BY host, time;
~~~

Nếu một hàng có `state = 'critical'` và `next_state = 'healthy'`, dữ liệu cho thấy lần quan sát tiếp theo đã trở về healthy. Thời gian từ critical đến lần quan sát healthy là khoảng giữa hai timestamp, không phải bằng chứng chính xác thời điểm hệ thống hồi phục nếu không có event transition.

### 7.4. Đếm sự kiện chuyển trạng thái

Sau khi tạo cột previous_state, có thể tạo cờ 1/0 cho mỗi hàng đổi trạng thái:

~~~sql
WITH state_history AS (
    SELECT
        time,
        host,
        state,
        LAG(state) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_state
    FROM service_health
)
SELECT
    time,
    host,
    previous_state,
    state,
    CASE
        WHEN previous_state IS NOT NULL
         AND previous_state <> state THEN 1
        ELSE 0
    END AS transition_flag
FROM state_history
ORDER BY host, time;
~~~

Tổng `transition_flag` theo host hoặc theo ngày có thể dùng để đếm số lần thay đổi quan sát được. Không tính hàng đầu tiên của mỗi partition là transition vì nó chưa có trạng thái trước để so sánh.


## 8. LAG cho counter: tính mức tăng và xử lý reset

### 8.1. Counter khác gauge

Gauge có thể tăng hoặc giảm, ví dụ nhiệt độ, CPU utilization hoặc queue depth. Counter thường tích lũy theo thời gian, ví dụ tổng request, tổng byte hoặc tổng lỗi kể từ khi process khởi động. Counter thường tăng, nhưng có thể reset về 0 khi process khởi động lại.

Nếu cộng trực tiếp các giá trị counter, phần tích lũy ở những lần đọc trước bị đếm lặp. Cần lấy hiệu giữa hai lần đọc liên tiếp:

~~~text
increase = current_counter - previous_counter
~~~

`LAG` lấy giá trị trước đó; phép trừ cho biết mức tăng giữa hai lần quan sát khi counter không reset.

### 8.2. Tính mức tăng không âm

~~~sql
WITH counter_history AS (
    SELECT
        time,
        host,
        requests_total,
        LAG(requests_total) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests
    FROM metrics
)
SELECT
    time,
    host,
    requests_total,
    previous_requests,
    GREATEST(requests_total - previous_requests, 0) AS requests_increase
FROM counter_history
ORDER BY host, time;
~~~

Ví dụ:

| time | host | requests_total | previous_requests | requests_increase |
| --- | --- | ---: | ---: | ---: |
| 00:00 | api-01 | 1000 | NULL | 0 |
| 01:00 | api-01 | 1250 | 1000 | 250 |
| 02:00 | api-01 | 1600 | 1250 | 350 |
| 03:00 | api-01 | 50 | 1600 | 0 |
| 04:00 | api-01 | 300 | 50 | 250 |

`GREATEST(delta, 0)` loại mức tăng âm do counter reset. Đây là chính sách bảo thủ: tại hàng reset, mức tăng được ghi là 0 để không tạo một delta âm lớn. Nếu counter thực sự reset về 0, cách này bỏ qua số request có thể đã phát sinh sau reset nhưng trước lần đọc kế tiếp.

### 8.3. Chính sách khác khi biết counter reset về 0

Nếu biết chắc counter reset về 0 và giá trị hiện tại sau reset phản ánh số request kể từ khi khởi động lại, có thể chọn chính sách cộng giá trị hiện tại tại hàng reset:

~~~sql
CASE
    WHEN previous_requests IS NULL THEN 0
    WHEN requests_total >= previous_requests
        THEN requests_total - previous_requests
    ELSE requests_total
END AS requests_increase
~~~

Với ví dụ 1600 → 50, mức tăng ở hàng reset sẽ là 50 thay vì 0. Chỉ dùng chính sách này khi reset về 0 được xác nhận. Nếu counter có thể reset về giá trị khác 0, có nhiều lần reset giữa hai lần lấy mẫu hoặc series identity thay đổi, cần thêm thông tin về process start/restart để tính chính xác.

Một cách tốt hơn là đưa `instance_id` hoặc `process_start_time` vào tag/schema và partition theo host cùng instance. Khi process khởi động lại, series mới bắt đầu; không so counter của process mới với process cũ.

### 8.4. Tính rate trên giây

Mức tăng counter không phải rate nếu khoảng cách giữa hai lần đo thay đổi. Để tính request/giây, chia mức tăng cho thời gian thực giữa hai timestamp:

~~~sql
WITH counter_history AS (
    SELECT
        time,
        host,
        requests_total,
        LAG(requests_total) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests,
        LAG(time) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_time
    FROM metrics
)
SELECT
    time,
    host,
    requests_total,
    previous_requests,
    GREATEST(requests_total - previous_requests, 0) AS requests_increase,
    CASE
        WHEN previous_time IS NULL
          OR previous_requests IS NULL
          OR requests_total IS NULL
          OR time = previous_time THEN NULL
        ELSE GREATEST(requests_total - previous_requests, 0)
             / (to_unixtime(time) - to_unixtime(previous_time))
    END AS requests_per_second
FROM counter_history
ORDER BY host, time;
~~~

`to_unixtime()` chuyển timestamp thành số giây từ Unix epoch. Hiệu giữa hai kết quả là số giây thực tế giữa hai mẫu. Nếu khoảng lấy mẫu là 30 giây hoặc 5 phút, phép tính vẫn dùng đúng elapsed time thay vì giả định chu kỳ cố định.

Lưu ý: ví dụ trên dùng chính sách reset âm thành 0. Nếu cần tính cả giá trị counter sau reset về 0, thay biểu thức `GREATEST(...)` bằng chính sách CASE đã nêu và áp dụng thống nhất trong cả mức tăng lẫn rate.

### 8.5. Tính tổng mức tăng bằng window aggregate

Sau khi tính delta không âm, có thể dùng window aggregate để tạo tổng tích lũy:

~~~sql
WITH counter_diffs AS (
    SELECT
        time,
        host,
        GREATEST(
            requests_total - LAG(requests_total) OVER (
                PARTITION BY host
                ORDER BY time
            ),
            0
        ) AS requests_increase
    FROM metrics
)
SELECT
    time,
    host,
    requests_increase,
    SUM(requests_increase) OVER (
        PARTITION BY host
        ORDER BY time
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_increase
FROM counter_diffs
ORDER BY host, time;
~~~

CTE đầu tính mức tăng giữa các lần đọc; query ngoài cộng dồn mức tăng theo thời gian trong từng host. Đây là tổng từ đầu tập dữ liệu đang truy vấn, không mặc nhiên là tổng từ lúc process khởi động nếu WHERE đã giới hạn một cửa sổ ngắn.

## 9. WHERE, time range và hàng đầu partition

### 9.1. WHERE lọc dữ liệu trước khi window function tính toán

Một lỗi phổ biến là lọc đúng khoảng thời gian cần hiển thị rồi mới gọi LAG. Giả sử có dữ liệu lúc 09:55, 10:00 và 10:05, nhưng query chỉ lấy từ 10:00:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS previous_temp
FROM temperature
WHERE time >= '2025-01-01T10:00:00Z'
  AND time < '2025-01-01T11:00:00Z';
~~~

Hàng lúc 10:00 sẽ là hàng đầu tiên còn lại trong partition của query, nên `previous_temp` là NULL. Bản ghi 09:55 đã bị WHERE loại khỏi tập đầu vào trước khi LAG tính toán.

Nếu cần so sánh hàng đầu tiên trong khoảng hiển thị với hàng ngay trước khoảng đó, phải lấy thêm lịch sử trước thời điểm bắt đầu, tính LAG, rồi mới lọc kết quả hiển thị.

### 9.2. Dùng CTE để mở rộng lookback

~~~sql
WITH history AS (
    SELECT
        time,
        site,
        sensor_id,
        temp_c
    FROM temperature
    WHERE
        time >= '2025-01-01T09:00:00Z'
        AND time < '2025-01-01T11:00:00Z'
),
compared AS (
    SELECT
        time,
        site,
        sensor_id,
        temp_c,
        LAG(temp_c) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_temp
    FROM history
)
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    previous_temp,
    temp_c - previous_temp AS delta_temp
FROM compared
WHERE time >= '2025-01-01T10:00:00Z'
ORDER BY site, sensor_id, time;
~~~

Ở đây query lấy lịch sử từ 09:00, tính LAG trên tập mở rộng, sau đó chỉ hiển thị hàng từ 10:00. Chọn lookback đủ dài để bao gồm hàng trước cần so sánh. Nếu dữ liệu rất không đều và không có giới hạn gap, một lookback cố định có thể vẫn không tìm được predecessor; khi đó cần thiết kế truy vấn để lấy bản ghi trước theo logic riêng.

### 9.3. LAG và NULL

Cần phân biệt:

- Không có hàng trước trong partition: LAG trả NULL nếu không có default.
- Có hàng trước nhưng giá trị expression của hàng đó là NULL: LAG cũng trả NULL.
- Có hàng trước với giá trị 0: LAG trả 0, không phải NULL.
- Có hàng trước nhưng bị WHERE loại trước window: LAG không nhìn thấy hàng đó.

Nếu dữ liệu có field không được ghi ở một point, giá trị field khi truy vấn có thể là NULL. Đừng tự thay NULL thành 0 nếu 0 có ý nghĩa đo thực. Có thể dùng `CASE` hoặc hàm xử lý NULL để phân biệt missing với zero theo quy tắc nghiệp vụ.

### 9.4. Dữ liệu trùng timestamp và thứ tự không duy nhất

Nếu nhiều hàng trong cùng partition có cùng timestamp, `ORDER BY time` không đủ để xác định thứ tự giữa chúng. Khi đó LAG/LEAD có thể chọn hàng liền kề theo một thứ tự không xác định.

Nếu schema có khóa phụ như `event_id` hoặc `sequence_no`, thêm vào thứ tự:

~~~sql
OVER (
    PARTITION BY sensor_id
    ORDER BY time, sequence_no
)
~~~

Không tự tạo một ID giả chỉ để làm truy vấn chạy. Nếu nguồn không có thứ tự phân định và các bản ghi cùng thời điểm mang ý nghĩa khác nhau, cần quyết định quy tắc xử lý duplicate ở tầng dữ liệu.

### 9.5. Partition thiếu tag có thể làm sai kết quả

Ví dụ partition chỉ theo `site` sẽ trộn tất cả sensor tại một site. Nếu mục tiêu là so sánh cùng sensor, phải partition thêm `sensor_id`. Tương tự, nếu cùng host có nhiều process hoặc service độc lập, thêm tag định danh tương ứng.

Không đưa mọi tag vào PARTITION một cách máy móc. Hãy chọn các cột mô tả đúng một chuỗi logic. Partition quá rộng làm trộn dữ liệu; partition quá chi tiết có thể tạo các partition chỉ có một hàng, khiến phần lớn LAG/LEAD thành NULL.

## 10. Giới hạn và lựa chọn truy vấn

### 10.1. LAG/LEAD so sánh theo hàng, không tự nội suy

Nếu sensor có mẫu 10:00 và 10:30, LAG tại 10:30 trả giá trị 10:00. Nó không nội suy giá trị 10:15. Nếu cần giá trị tại một timestamp không có bản ghi, phải chọn phương pháp nội suy hoặc downsample phù hợp; LAG/LEAD không tự tạo hàng thời gian.

### 10.2. LEAD không phải dự báo

`LEAD(value, 1)` chỉ đọc hàng tiếp theo đang có trong tập dữ liệu. Nó không dự đoán giá trị tương lai chưa được ghi. Dùng LEAD để phân tích offline, kiểm tra chuỗi event hoặc gắn thông tin về bản ghi sau; không gọi nó là forecast.

### 10.3. LAG/LEAD và các aggregate window function

Có thể dùng LAG/LEAD cùng các window aggregate trong cùng câu SQL, ví dụ so sánh giá trị hiện tại với trung bình của sensor. Nhưng hãy tách các bước thành CTE nếu biểu thức lặp lại hoặc khó đọc. Mỗi hàm phải dùng đúng partition và thứ tự; không giả định một window definition có thể dùng chung nếu phạm vi khác nhau.

### 10.4. Phạm vi sản phẩm và ngôn ngữ truy vấn

Bài này dùng SQL window functions của InfluxDB 3. Không thay thế cú pháp `LAG`/`LEAD` này trực tiếp vào InfluxQL của InfluxDB 1.x hoặc Flux của InfluxDB 2.x. Khi di trú, chọn query engine phù hợp với sản phẩm đang chạy và kiểm tra tài liệu edition/release.

InfluxDB 3 Core dùng Apache DataFusion cho SQL. Tài liệu SQL chính thức của Core có các ví dụ LAG, LEAD, PARTITION BY, ORDER BY, xử lý counter reset và self-join cho exact time offset. Các trang hướng dẫn tương ứng cũng có cho Enterprise, Clustered và Cloud Serverless; vẫn nên kiểm tra API/edition thực tế của deployment.

## 11. Bài lab: so sánh nhiệt độ và tính mức tăng counter

### Bước 1: xem dữ liệu nhiệt độ thô

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temp_c
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time < '2025-01-01T11:00:00Z'
ORDER BY site, sensor_id, time;
~~~

Xác nhận mỗi sensor có bốn hàng và các timestamp không giống nhau giữa hai sensor.

### Bước 2: lấy previous và next

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS previous_temp,
    LEAD(temp_c) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS next_temp
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time < '2025-01-01T11:00:00Z'
ORDER BY site, sensor_id, time;
~~~

Đối chiếu: th-01 có previous lần lượt NULL, 20.0, 22.0, 21.5; th-02 có NULL, 30.0, 31.0, 33.0. Next của hàng cuối mỗi sensor là NULL.

### Bước 3: tính delta và phần trăm

~~~sql
WITH readings AS (
    SELECT
        time,
        sensor_id,
        temp_c,
        LAG(temp_c) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_temp
    FROM temperature
)
SELECT
    time,
    sensor_id,
    temp_c,
    previous_temp,
    temp_c - previous_temp AS delta_temp,
    CASE
        WHEN previous_temp IS NULL OR previous_temp = 0 THEN NULL
        ELSE ROUND(100.0 * (temp_c - previous_temp) / previous_temp, 2)
    END AS percent_change
FROM readings
ORDER BY sensor_id, time;
~~~

Kiểm tra th-01 có delta 2.0, -0.5, 3.5; th-02 có delta 1.0, 2.0, -1.0.

### Bước 4: tính gap giữa các lần ghi

~~~sql
WITH intervals AS (
    SELECT
        time,
        sensor_id,
        LAG(time) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
)
SELECT
    time,
    sensor_id,
    previous_time,
    to_unixtime(time) - to_unixtime(previous_time) AS seconds_since_previous
FROM intervals
ORDER BY sensor_id, time;
~~~

Kỳ vọng th-01 có các gap 300, 600, 900 giây; th-02 có ba gap 600 giây. Hàng đầu tiên mỗi partition có NULL.

### Bước 5: xử lý counter reset

Dùng bảng `metrics` có `host`, `time` và `requests_total`. Chạy query mức tăng không âm tại mục 8.2. Xác nhận khi counter giảm từ 1600 xuống 50, delta không âm trả 0 theo chính sách bảo thủ; lần sau tăng từ 50 lên 300 thì delta là 250.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| LAG trả NULL ở hàng đầu | Không có hàng trước trong partition hoặc WHERE đã loại hàng lịch sử | Kiểm tra partition và mở rộng lookback |
| Giá trị trước thuộc sensor khác | PARTITION BY thiếu tag định danh | Thêm site, sensor_id, host hoặc instance cần thiết |
| “Previous” không phải lần đo trước theo thời gian | OVER thiếu ORDER BY time hoặc sort key không duy nhất | Khai báo thứ tự thời gian và khóa phụ ổn định |
| LAG không tìm đúng 15 phút trước | Offset là số hàng, không phải interval | Dùng self-join với time arithmetic |
| Delta counter âm rất lớn | Counter reset hoặc partition trộn process | Dùng chính sách reset và partition theo instance |
| Rate sai khi sampling không đều | Chia delta cho chu kỳ giả định cố định | Tính elapsed seconds từ LAG(time) |
| Phần trăm thay đổi lỗi | Previous value bằng 0 hoặc NULL | Dùng CASE để tránh chia cho 0 |
| LEAD trả NULL ở hàng cuối | Không có hàng sau trong partition | Đây là hành vi bình thường; chọn default nếu có ý nghĩa |
| Hàng có timestamp trùng cho kết quả không ổn định | ORDER BY chưa tạo thứ tự duy nhất | Thêm tie-breaker có ý nghĩa hoặc xử lý duplicate |
| Query quá tốn tài nguyên | Partition lớn, range rộng hoặc nhiều cột không cần thiết | Giới hạn time range, lọc tags/measurement và chỉ chọn cột cần dùng |

### Checklist trước khi dùng trong dashboard

- [ ] Đã xác định các tag tạo thành một chuỗi logic.
- [ ] PARTITION BY chứa đủ khóa sensor/host/service.
- [ ] ORDER BY trong OVER dùng time theo đúng chiều.
- [ ] Có tie-breaker nếu timestamp trùng trong partition.
- [ ] Hiểu offset là số hàng, không phải số giây.
- [ ] Xác định chính sách NULL/default cho hàng đầu/cuối.
- [ ] Mở rộng lookback nếu cần predecessor trước khoảng hiển thị.
- [ ] Dùng self-join khi cần khớp timestamp cố định.
- [ ] Kiểm tra counter reset trước khi tính delta/rate.
- [ ] Đối chiếu kết quả với một dataset nhỏ đã biết đáp án.

## 13. Bài tập tự kiểm tra

### Bài 1 — LAG cơ bản

Một sensor có nhiệt độ 20, 22, 21 tại ba timestamp liên tiếp. Kết quả `LAG(temp, 1)` theo thứ tự thời gian là gì?

**Đáp án:** NULL, 20, 22. Hàng đầu tiên không có predecessor trong partition.

### Bài 2 — LEAD cơ bản

Với cùng chuỗi 20, 22, 21, kết quả `LEAD(temp, 1)` là gì?

**Đáp án:** 22, 21, NULL. Hàng cuối không có successor trong partition.

### Bài 3 — Partition đúng

Hai sensor A và B cùng ghi 20, 30, 22, 31 theo thứ tự xen kẽ. Muốn so sánh lần trước của từng sensor, partition theo cột nào?

**Đáp án:** Partition theo sensor ID (và site nếu ID không duy nhất toàn hệ thống). Nếu không partition, giá trị của A và B có thể bị so chéo.

### Bài 4 — Offset có phải thời gian?

Một sensor ghi lúc 10:00, 10:02 và 10:30. Tại 10:30, `LAG(value, 1)` lấy bản ghi nào?

**Đáp án:** Bản ghi lúc 10:02. LAG lấy hàng trước, không tìm giá trị đúng một phút hoặc một giờ trước.

### Bài 5 — Exact time offset

Cần so sánh với giá trị đúng 15 phút trước trong dữ liệu lấy mẫu không đều. Nên dùng LAG hay self-join?

**Đáp án:** Self-join theo sensor ID và điều kiện timestamp của hàng trước bằng timestamp hiện tại trừ INTERVAL '15 minutes'. LAG chỉ lấy hàng liền trước.

### Bài 6 — Counter reset

Counter có các giá trị 1000, 1250, 1600, 50, 300. Dùng GREATEST(current - previous, 0), các mức tăng là bao nhiêu?

**Đáp án:** 0, 250, 350, 0, 250. Đây là chính sách bỏ qua delta âm tại hàng reset; nếu biết reset về 0 và muốn tính số đếm sau restart, có thể dùng CASE để tính giá trị hiện tại tại hàng reset.

### Bài 7 — WHERE và hàng trước

Có bản ghi lúc 09:55 và 10:00. Query WHERE chỉ lấy từ 10:00 rồi dùng LAG. Vì sao hàng 10:00 nhận NULL?

**Đáp án:** WHERE loại bản ghi 09:55 trước khi window function chạy. Muốn lấy predecessor, dùng CTE/subquery với lookback rộng hơn, tính LAG rồi lọc kết quả ngoài cùng.

### Bài 8 — Timestamp trùng

Hai bản ghi cùng sensor có cùng timestamp nhưng khác event_id. Vì sao chỉ ORDER BY time có thể chưa đủ?

**Đáp án:** Thứ tự giữa hai hàng đồng timestamp không được xác định duy nhất. Thêm event_id/sequence_no làm khóa phụ nếu có ý nghĩa và ổn định.

### Bài 9 — Phần trăm thay đổi

Giá trị trước bằng 0, giá trị hiện tại bằng 5. Vì sao không tính trực tiếp phần trăm thay đổi?

**Đáp án:** Mẫu số bằng 0 làm phép chia không xác định. Dùng CASE để trả NULL hoặc một trạng thái nghiệp vụ riêng khi previous value bằng 0.

### Bài 10 — LEAD có phải dự báo?

Một truy vấn LEAD trả 28°C cho hàng tiếp theo. Điều đó có nghĩa sensor sẽ đạt 28°C trong tương lai không?

**Đáp án:** Không. Đó là giá trị của hàng kế tiếp đã có trong tập dữ liệu, không phải dự báo cho một giá trị chưa được ghi.

## 14. Ghi nhớ

- `LAG(expression, offset, default)` lấy expression ở hàng trước trong cùng partition; offset mặc định là 1.
- `LEAD(expression, offset, default)` lấy expression ở hàng sau trong cùng partition.
- `PARTITION BY` phải mô tả đúng một chuỗi logic: sensor, host, device hoặc process instance.
- `ORDER BY time ASC` trong `OVER` xác định thứ tự thời gian; `ORDER BY` cuối query chỉ sắp xếp kết quả hiển thị.
- Hàng đầu với LAG và hàng cuối với LEAD trả NULL nếu không có default.
- Offset là số hàng, không phải khoảng thời gian. Dùng self-join với interval arithmetic khi cần đúng một thời điểm trước đó.
- LAG giúp tính delta, phần trăm thay đổi, rate và mức tăng counter; phải xử lý NULL, chia cho 0 và counter reset.
- WHERE lọc đầu vào trước khi window function chạy. Muốn predecessor nằm trước time range hiển thị, mở rộng lookback rồi lọc ở query ngoài.
- Timestamp trùng cần tie-breaker ổn định nếu thứ tự hàng ảnh hưởng kết quả.
- Đây là SQL window functions của InfluxDB 3; không mặc định áp dụng cú pháp này cho InfluxQL 1.x hoặc Flux 2.x.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Compare values in SQL queries: LAG, LEAD, percentage change, exact time offsets và counter resets](https://docs.influxdata.com/influxdb3/core/query-data/sql/compare-values/)
2. [InfluxDB 3 Core — SQL window functions: OVER, PARTITION BY, ORDER BY và window frames](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/)
3. [InfluxDB 3 Core — SQL reference: cú pháp, CTE, identifier và timestamp](https://docs.influxdata.com/influxdb3/core/reference/sql/)
4. [InfluxDB 3 Enterprise — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/enterprise/query-data/sql/compare-values/)
5. [InfluxDB Clustered — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/clustered/query-data/sql/compare-values/)
6. [InfluxDB Cloud Serverless — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/cloud-serverless/query-data/sql/compare-values/)
7. [InfluxDB 3 Core — SQL time and date functions: to_unixtime() và interval operations](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/)

*Tài liệu và cú pháp trong bài dựa trên SQL của InfluxDB 3 Core hiện hành. Kiểm thử truy vấn trên đúng edition/release và schema của database trước khi triển khai. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
