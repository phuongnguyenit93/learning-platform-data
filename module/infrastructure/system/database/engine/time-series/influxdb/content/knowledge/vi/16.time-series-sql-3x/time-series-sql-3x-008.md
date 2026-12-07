# Phát hiện khoảng trống và sử dụng hàm gap filling được hỗ trợ

> **Chương:** SQL thời gian (3.x)  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Phát hiện bucket thiếu dữ liệu và xử lý khoảng trống bằng SQL của InfluxDB 3 Core. Bài tập trung vào DATE_BIN_GAPFILL, INTERPOLATE và LOCF, cách đặt time bounds, phân biệt bucket rỗng với bucket thiếu mẫu, và lựa chọn chiến lược điền dữ liệu theo ý nghĩa của metrics, cảm biến và sự kiện.

## 1. Khoảng trống trong time-series có nghĩa gì?

Một cảm biến được cấu hình gửi nhiệt độ mỗi phút. Dashboard kỳ vọng có một điểm lúc 08:00, 08:01, 08:02, 08:03 và tiếp tục như vậy. Nhưng dữ liệu chỉ có 08:00, 08:01, 08:03 và 08:05. Hai khoảng thời gian không có quan sát.

Khoảng trống có thể do nhiều nguyên nhân:

- Thiết bị mất nguồn hoặc mất kết nối mạng.
- Telegraf hoặc collector tạm dừng.
- Gateway không gửi batch trong thời gian dự kiến.
- Một số bản ghi bị loại do filter hoặc lỗi payload.
- Dữ liệu đến trễ và chưa được ghi khi dashboard truy vấn.
- Không có event nào xảy ra trong khoảng đó.

Không phải mọi khoảng trống đều mang cùng ý nghĩa. Với một cảm biến nhiệt độ, thiếu mẫu có thể biểu thị mất quan sát. Với event counter, một phút không có event có thể là số lượng bằng 0. Với trạng thái máy, giá trị gần nhất có thể vẫn có hiệu lực cho tới khi có trạng thái mới. Vì vậy, trước khi điền dữ liệu, cần phân biệt **không có quan sát**, **quan sát có giá trị NULL**, **không có event**, và **series không tồn tại trong phạm vi truy vấn**.

Trong InfluxDB 3 Core SQL, cơ chế gap filling được hỗ trợ bằng ba thành phần:

1. `DATE_BIN_GAPFILL()` tạo các bucket thời gian và chèn hàng cho bucket không có dữ liệu.
2. `INTERPOLATE()` điền giá trị aggregate còn thiếu bằng nội suy giữa các giá trị có sẵn.
3. `LOCF()` điền giá trị aggregate còn thiếu bằng cách mang quan sát gần nhất phía trước tiến lên.

Sau bài học, người học có thể:

- Phát hiện khoảng trống bằng time range, bucket và số lượng mẫu kỳ vọng.
- Phân biệt `DATE_BIN()` với `DATE_BIN_GAPFILL()`.
- Viết truy vấn gap filling có time bounds rõ ràng.
- Dùng `INTERPOLATE(aggregate_expression)` cho dữ liệu liên tục phù hợp.
- Dùng `LOCF(aggregate_expression)` cho giá trị có semantics giữ nguyên tới lần cập nhật tiếp theo.
- Phân biệt bucket rỗng với bucket chỉ có một phần số mẫu kỳ vọng.
- Hiểu giới hạn interval, origin và timezone của gap filling trong Core.
- Tránh biến dữ liệu thiếu thành số liệu giả hoặc che giấu tình trạng collector mất kết nối.
- Kiểm chứng kết quả trước khi đưa vào dashboard hoặc báo cáo.

## 2. Phát hiện khoảng trống trước khi điền

### 2.1. Xác định chu kỳ lấy mẫu kỳ vọng

Giả sử cảm biến `s-17` được cấu hình gửi một point mỗi 10 giây. Một bucket một phút thường có khoảng sáu point nếu collector hoạt động ổn định.

| Chu kỳ nguồn | Bucket truy vấn | Số mẫu kỳ vọng gần đúng |
| --- | --- | ---: |
| 10 giây | 1 phút | 6 |
| 30 giây | 5 phút | 10 |
| 1 phút | 5 phút | 5 |
| 5 phút | 1 giờ | 12 |

Đây là số mẫu kỳ vọng, không phải bảo đảm. Jitter, timestamp bị trễ, retry, batch ghi trùng hoặc khoảng thời gian đầu/cuối không trọn vẹn có thể làm count thay đổi.

Cần biết rõ:
- Nguồn phát mẫu theo chu kỳ nào.
- Một point có tương ứng một mẫu hay một event không.
- Measurement/field nào đại diện cho mẫu cần kiểm tra.
- Tag nào xác định một series độc lập, ví dụ `device`, `host`, `service`.
- Time range có bao gồm trọn các bucket cần kiểm tra không.

### 2.2. DATE_BIN() chỉ nhóm các bucket có dữ liệu

Ví dụ đếm mẫu theo phút:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 minute', time) AS bucket_start,
    device,
    COUNT(*) AS sample_count
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T09:00:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

`DATE_BIN()` đưa timestamp về đầu bucket một phút. `GROUP BY 1, device` nhóm theo bucket và từng thiết bị.

Tuy nhiên, nếu một phút hoàn toàn không có point, `DATE_BIN()` không tự tạo hàng cho phút đó. Kết quả có thể nhảy từ 08:01 sang 08:03. Nhìn vào bảng kết quả chỉ thấy các bucket hiện diện; không thấy một hàng có count bằng 0 cho bucket vắng mặt.

Vì vậy, `DATE_BIN()` phù hợp để tổng hợp dữ liệu có sẵn. Khi cần tạo các hàng đại diện cho khoảng thời gian không có dữ liệu, dùng `DATE_BIN_GAPFILL()`.

### 2.3. Phân biệt missing bucket và partial bucket

Giả sử nguồn gửi mỗi 10 giây, bucket một phút kỳ vọng sáu mẫu:

- **Missing bucket:** không có point nào trong bucket.
- **Partial bucket:** có một đến năm point; collector có thể mất một phần mẫu.
- **Expected bucket:** có sáu point theo chu kỳ dự kiến.
- **Excess bucket:** có hơn sáu point; có thể do nguồn gửi nhanh hơn, retry hoặc ghi trùng.

Chỉ kiểm tra bucket có hàng hay không là chưa đủ. Một bucket có một mẫu vẫn có thể là dữ liệu thiếu nếu kỳ vọng sáu mẫu. Hãy giữ `COUNT(*)` hoặc một chỉ số count song song với aggregate để phân biệt các trường hợp này.

## 3. DATE_BIN_GAPFILL(): tạo hàng cho bucket rỗng

### 3.1. Cú pháp và cách hoạt động

Cú pháp:

~~~sql
DATE_BIN_GAPFILL(interval, time_expression [, origin_timestamp])
~~~

Hàm chia time-series thành các bucket như `DATE_BIN()`. Điểm khác biệt là nếu một bucket không có hàng, InfluxDB 3 Core chèn một hàng mới với:

- Timestamp đặt tại thời điểm bắt đầu bucket.
- Các cột được liệt kê trong `GROUP BY` được điền giá trị nhóm tương ứng.
- Các cột aggregate được đặt thành `NULL`.

Ví dụ:

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
    device,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T08:06:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

Nếu `s-17` có dữ liệu lúc 08:00, 08:01, 08:03 và 08:05, kết quả có các hàng 08:02 và 08:04 với `avg_temperature_c = NULL`. Nhờ vậy, dashboard có thể nhận biết chính xác hai bucket thiếu dữ liệu.

### 3.2. WHERE phải có cận thời gian dưới và trên

`DATE_BIN_GAPFILL()` yêu cầu truy vấn có điều kiện time bounds trong `WHERE`:

~~~sql
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T09:00:00Z'
~~~

Không chỉ lọc một phía bằng `time >= ...` hoặc `time > ...`. Hãy chỉ rõ cả mốc bắt đầu và kết thúc để hàm biết khoảng cần tạo bucket.

Nên dùng khoảng nửa mở [start, stop) khi các truy vấn liền kề cần tránh đếm trùng điểm tại ranh giới. Ví dụ khoảng 08:00–09:00 gồm 08:00 nhưng không gồm 09:00; truy vấn kế tiếp có thể bắt đầu đúng 09:00.

### 3.3. Bucket không có dữ liệu được trả về dưới dạng NULL

`DATE_BIN_GAPFILL()` tạo hàng, nhưng không tự quyết định giá trị thay thế. Nếu bucket trống, các cột aggregate là `NULL`:

| bucket_start | device | avg_temperature_c |
| --- | --- | ---: |
| 08:00 | s-17 | 20.0 |
| 08:01 | s-17 | 22.0 |
| 08:02 | s-17 | NULL |
| 08:03 | s-17 | 26.0 |
| 08:04 | s-17 | NULL |
| 08:05 | s-17 | 28.0 |

Đây là trạng thái trung gian hữu ích. Có thể:
- Giữ NULL để biểu diễn thiếu quan sát.
- Dùng `INTERPOLATE()` nếu giá trị có thể được ước lượng giữa hai đầu mốc.
- Dùng `LOCF()` nếu giá trị trước đó được xem là còn hiệu lực.
- Tạo cột trạng thái missing/partial riêng để dashboard hiển thị chất lượng dữ liệu.

Không coi NULL là 0. NULL biểu thị không có giá trị aggregate; 0 là một giá trị số có ý nghĩa riêng.

### 3.4. Giới hạn nhóm dữ liệu được tạo

Hàm điền các bucket rỗng cho các nhóm xuất hiện trong tập dữ liệu được truy vấn và được xác định bởi `GROUP BY`. Nếu một thiết bị hoàn toàn không có bất kỳ hàng nào trong time range, truy vấn nguồn có thể không có nhóm device đó để sinh các bucket.

Ví dụ: `s-17` gửi một mẫu rồi mất kết nối thì có thể được gap-fill cho các bucket còn lại. Nhưng `s-99` không có bất kỳ point nào trong toàn bộ khoảng truy vấn có thể không xuất hiện trong kết quả.

Nếu dashboard phải hiển thị cả thiết bị chưa từng gửi dữ liệu trong khoảng đó, cần có danh mục thiết bị/series làm nguồn nhóm độc lập và tạo time grid để đối chiếu (ví dụ bằng bảng inventory cùng dãy timestamp và phép LEFT JOIN nếu schema/query engine hỗ trợ). Không giả định `DATE_BIN_GAPFILL()` tự biết mọi device đang được quản lý.

## 4. INTERPOLATE(): nội suy giữa các giá trị có sẵn

### 4.1. Cú pháp

`INTERPOLATE()` điền giá trị NULL trong cột aggregate bằng cách nội suy giữa các giá trị không NULL. Hàm phải dùng cùng `DATE_BIN_GAPFILL()` và nhận một biểu thức aggregate:

~~~sql
INTERPOLATE(aggregate_expression)
~~~

Ví dụ với nhiệt độ:

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
    device,
    INTERPOLATE(AVG(temperature_c)) AS temperature_estimate
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T08:06:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

Nếu nhiệt độ ở 08:01 là 22 °C và ở 08:03 là 26 °C, bucket 08:02 được nội suy tuyến tính thành khoảng 24 °C.

### 4.2. Ví dụ tính tay

| Thời điểm | Giá trị quan sát | Giá trị sau interpolate |
| --- | ---: | ---: |
| 08:00 | 20.0 | 20.0 |
| 08:01 | 22.0 | 22.0 |
| 08:02 | NULL | 24.0 |
| 08:03 | 26.0 | 26.0 |
| 08:04 | NULL | 27.0 |
| 08:05 | 28.0 | 28.0 |

Ở 08:02, hai đầu mốc là 22 và 26 cách nhau hai phút. Giá trị ở giữa nằm giữa hai đầu, nên 24. Ở 08:04, giá trị nằm giữa 26 và 28, nên 27.

Đây là giá trị ước lượng dựa trên giả định thay đổi tuyến tính trong khoảng trống. Cảm biến không thực sự gửi các mẫu 24 °C hoặc 27 °C tại các thời điểm đó.

### 4.3. Khi nào interpolation có ý nghĩa?

Có thể cân nhắc nội suy khi:
- Field là đại lượng liên tục, ví dụ nhiệt độ, độ ẩm, áp suất hoặc vị trí.
- Khoảng trống ngắn so với tốc độ biến đổi tự nhiên của tín hiệu.
- Hai đầu mốc có dữ liệu hợp lệ.
- Người dùng hiểu rõ giá trị được điền là ước lượng.

Không nên nội suy máy móc cho:
- Trạng thái rời rạc như `running`, `stopped`, `offline`.
- Số event, số request hoặc số lỗi trong từng bucket.
- Giá trị delta/counter tăng thêm như kWh tiêu thụ mỗi phút.
- Dữ liệu đếm mà mỗi đơn vị chỉ có thể là số nguyên.
- Tín hiệu có bước nhảy hoặc chuyển trạng thái đột ngột.

Nội suy giữa 0 và 100 event để tạo 50 event trong bucket thiếu không phản ánh một quan sát thực tế. Tương tự, nội suy lượng điện tiêu thụ có thể tạo ra sản lượng giả.

### 4.4. Không ngoại suy vô căn cứ ở hai đầu

Nội suy cần các giá trị có sẵn để làm mốc. Nếu khoảng trống nằm trước mẫu đầu tiên hoặc sau mẫu cuối cùng trong phạm vi truy vấn, không có đủ hai đầu mốc để nội suy tuyến tính đáng tin cậy.

Hãy mở rộng time range nếu cần thêm ngữ cảnh, nhưng không mở rộng qua một khoảng thời gian mà dữ liệu không còn liên quan. Giữ NULL ở vùng không có cơ sở nội suy thay vì tự đặt giá trị.

## 5. LOCF(): mang quan sát gần nhất về phía trước

### 5.1. Ý nghĩa và cú pháp

LOCF là viết tắt của **Last Observation Carried Forward**. Hàm điền NULL bằng giá trị không NULL gần nhất đã quan sát ở phía trước trong cùng chuỗi:

~~~sql
LOCF(aggregate_expression)
~~~

Ví dụ:

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
    device,
    LOCF(AVG(temperature_c)) AS temperature_carried
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T08:06:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

Với dữ liệu ở trên, kết quả:

| Thời điểm | Giá trị quan sát | Giá trị sau LOCF |
| --- | ---: | ---: |
| 08:00 | 20.0 | 20.0 |
| 08:01 | 22.0 | 22.0 |
| 08:02 | NULL | 22.0 |
| 08:03 | 26.0 | 26.0 |
| 08:04 | NULL | 26.0 |
| 08:05 | 28.0 | 28.0 |

LOCF giữ nguyên quan sát trước đó cho tới khi có giá trị mới. Nó không ước lượng xu hướng giữa hai điểm.

### 5.2. Khi nào LOCF phù hợp?

LOCF có thể phù hợp với:
- Trạng thái cấu hình có hiệu lực tới khi có thay đổi.
- Trạng thái thiết bị được gửi khi chuyển trạng thái.
- Một giá trị setpoint được giữ nguyên giữa hai lần cập nhật.
- Một số gauge thay đổi chậm, nếu chính sách nghiệp vụ cho phép giữ giá trị gần nhất trong thời gian ngắn.

Không nên dùng LOCF vô thời hạn. Nếu cảm biến ngừng gửi trong ba giờ, việc giữ nhiệt độ cuối cùng suốt ba giờ có thể khiến dashboard trông như thiết bị vẫn đang được quan sát. Hãy đặt giới hạn thời gian stale ở lớp truy vấn/ứng dụng hoặc hiển thị trạng thái tuổi dữ liệu.

### 5.3. LOCF không đồng nghĩa dữ liệu vẫn mới

Giá trị được mang về phía trước là giá trị cũ. Để tránh hiểu nhầm, dashboard nên hiển thị:
- Thời điểm quan sát gốc gần nhất.
- Tuổi của dữ liệu (ví dụ đã cũ 4 phút).
- Trạng thái collector hoặc thiết bị.
- Cờ cho biết hàng là observed hay filled.

Nếu chỉ hiển thị con số sau LOCF mà không hiển thị tuổi dữ liệu, người xem có thể tưởng đó là mẫu mới.

### 5.4. Leading gap không có giá trị trước để mang tới

Nếu bucket đầu tiên trong time range rỗng, LOCF không có một quan sát trước đó trong chuỗi để mang tới. Mở rộng mốc bắt đầu truy vấn có thể cung cấp giá trị trước, nhưng phải bảo đảm giá trị đó còn hợp lệ theo chính sách stale. Không mang một trạng thái cũ qua một khoảng outage dài mà không có kiểm soát.

## 6. So sánh INTERPOLATE và LOCF

| Tiêu chí | INTERPOLATE | LOCF |
| --- | --- | --- |
| Cách điền | Ước lượng giữa các giá trị có sẵn | Giữ giá trị không NULL gần nhất ở trước |
| Dữ liệu phù hợp | Gauge liên tục, thay đổi tương đối trơn | Trạng thái/setpoint giữ nguyên đến lần cập nhật |
| Cần giá trị phía sau | Có, để nội suy khoảng giữa | Không; chỉ cần giá trị phía trước |
| Tạo dữ liệu quan sát thật? | Không | Không |
| Nguy cơ chính | Làm mượt hoặc bịa ra biến động chưa quan sát | Che giấu thiết bị đã ngừng gửi |
| Không phù hợp | Event count, delta, trạng thái rời rạc | Event count, delta, giá trị thay đổi nhanh hoặc outage dài |

Ví dụ cùng một bucket 08:02:
- INTERPOLATE dùng 22 °C lúc 08:01 và 26 °C lúc 08:03 để ước lượng 24 °C.
- LOCF lấy 22 °C từ 08:01 và mang tới 08:02.

Hai kết quả khác nhau vì giả định dữ liệu khác nhau. Không chọn hàm chỉ vì kết quả nhìn đẹp hơn trên chart.

## 7. Phát hiện bucket thiếu và bucket thiếu mẫu

### 7.1. Dùng DATE_BIN_GAPFILL để đếm số mẫu

Giả sử sensor gửi mỗi 10 giây, kỳ vọng sáu mẫu trong một phút:

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
    device,
    COUNT(*) AS sample_count,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T09:00:00Z'
    AND temperature_c IS NOT NULL
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

Với bucket có dữ liệu, `sample_count` cho biết số hàng được quan sát. Với bucket được gap-fill nhưng không có dữ liệu, cột aggregate được chèn dưới dạng NULL. Nhờ đó có thể phân biệt bucket hoàn toàn trống với bucket có số mẫu thấp hơn kỳ vọng.

### 7.2. Phân loại trạng thái bucket bằng CTE

~~~sql
WITH per_minute AS (
    SELECT
        DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
        device,
        COUNT(*) AS sample_count,
        AVG(temperature_c) AS avg_temperature_c
    FROM sensor_readings
    WHERE
        time >= TIMESTAMP '2026-12-07T08:00:00Z'
        AND time < TIMESTAMP '2026-12-07T09:00:00Z'
        AND temperature_c IS NOT NULL
    GROUP BY 1, device
)
SELECT
    bucket_start,
    device,
    sample_count,
    avg_temperature_c,
    CASE
        WHEN sample_count IS NULL THEN 'MISSING'
        WHEN sample_count < 6 THEN 'PARTIAL'
        WHEN sample_count = 6 THEN 'OK'
        ELSE 'EXCESS'
    END AS collection_status
FROM per_minute
ORDER BY bucket_start, device;
~~~

Với chu kỳ 10 giây:
- `MISSING`: không có mẫu trong bucket.
- `PARTIAL`: có từ 1 đến 5 mẫu.
- `OK`: có đúng 6 mẫu.
- `EXCESS`: có hơn 6 mẫu.

Điều chỉnh ngưỡng theo chu kỳ thực tế và cách collector ghi dữ liệu. Nếu Telegraf gửi mỗi 15 giây, bucket một phút kỳ vọng khoảng bốn mẫu; nếu nguồn gửi jitter, cần cho phép sai số thay vì áp một ngưỡng cứng.

### 7.3. Không nhầm bucket rỗng với dữ liệu bị loại

Nếu WHERE có thêm điều kiện `temperature_c IS NOT NULL`, những hàng không có nhiệt độ bị loại khỏi tập tính. Một bucket có point nhưng tất cả giá trị nhiệt độ NULL có thể trông như bucket không có mẫu hợp lệ.

Khi cần phân biệt:
- Tổng số point của measurement.
- Số point có field nhiệt độ.
- Số point hợp lệ theo kiểm tra chất lượng.

Hãy truy vấn count riêng cho từng khái niệm hoặc giữ cờ chất lượng dữ liệu. Không gọi mọi trường hợp NULL là lỗi collector.

## 8. DATE_BIN_GAPFILL và giới hạn interval

### 8.1. Các đơn vị interval được hỗ trợ

Tài liệu InfluxDB 3 Core hiện hành liệt kê các đơn vị được hỗ trợ cho `DATE_BIN_GAPFILL()`:

| Đơn vị | Ví dụ |
| --- | --- |
| Nanosecond | `INTERVAL '100 nanoseconds'` |
| Microsecond | `INTERVAL '250 microseconds'` |
| Millisecond | `INTERVAL '100 milliseconds'` |
| Second | `INTERVAL '10 seconds'` |
| Minute | `INTERVAL '5 minutes'` |
| Hour | `INTERVAL '1 hour'` |
| Day | `INTERVAL '1 day'` |
| Week | `INTERVAL '1 week'` |

`DATE_BIN_GAPFILL()` hiện không hỗ trợ interval tháng, năm hoặc thế kỷ. Không sao chép một truy vấn `DATE_BIN(INTERVAL '1 month', ...)` rồi thay tên hàm thành `DATE_BIN_GAPFILL()` và cho rằng nó sẽ hoạt động.

Nếu cần báo cáo tháng có gap filling, phải thiết kế một time spine theo lịch tháng và join với aggregate phù hợp, hoặc chọn một cách xử lý được phiên bản/sản phẩm triển khai hỗ trợ. Không giả định month duration luôn bằng 30 ngày.

### 8.2. Origin và ranh giới bucket

Có thể truyền origin để căn ranh giới:

~~~sql
SELECT
    DATE_BIN_GAPFILL(
        INTERVAL '15 minutes',
        time,
        TIMESTAMP '1970-01-01T00:05:00Z'
    ) AS bucket_start,
    device,
    INTERPOLATE(AVG(temperature_c)) AS temperature_estimate
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T09:00:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

Origin là mốc neo để tính ranh giới. Dùng nó khi lịch nghiệp vụ bắt đầu ở mốc khác với ranh giới mặc định. Origin không thay đổi timestamp của point gốc; nó thay đổi cách phân point vào bucket.

### 8.3. UTC, timezone và ngày theo giờ địa phương

`DATE_BIN_GAPFILL()` trong Core sử dụng interval cố định và origin. Một ngày 24 giờ là khoảng thời gian cố định; nó không tự hiểu lịch địa phương có thay đổi giờ mùa hè (DST).

Nếu báo cáo cần cửa sổ theo giờ tường tại timezone có DST, InfluxDB 3 Enterprise có hàm riêng `DATE_BIN_WALLCLOCK_GAPFILL()` và hỗ trợ timezone wall-clock. Không coi hàm Enterprise đó là khả năng của Core.

Ở Việt Nam, timezone `Asia/Ho_Chi_Minh` hiện không có DST, nhưng vẫn cần quy định rõ timestamp nguồn được lưu theo UTC và ranh giới báo cáo được diễn giải theo timezone nào. Với hệ thống nhiều khu vực, không hardcode một timezone cho tất cả series.

## 9. Quy tắc chọn chiến lược gap filling theo loại dữ liệu

| Loại dữ liệu | Ví dụ | Chiến lược thường cân nhắc | Vì sao |
| --- | --- | --- | --- |
| Gauge liên tục | Nhiệt độ, độ ẩm, áp suất | INTERPOLATE cho khoảng ngắn; giữ NULL nếu gap dài | Có thể ước lượng giữa hai quan sát |
| Trạng thái giữ nguyên | Chế độ máy, setpoint, trạng thái cấu hình | LOCF trong giới hạn stale | Giá trị có hiệu lực đến lần cập nhật |
| Event count | Số request, số lỗi, số giao dịch | Giữ NULL hoặc xác định 0 theo nghiệp vụ | Không có event khác với không có dữ liệu |
| Delta/counter increment | kWh mỗi phút, byte tăng thêm | Không nội suy/LOCF; giữ NULL và điều tra nguồn | Giá trị được điền sẽ tạo ra lượng tiêu thụ giả |
| Counter tuyệt đối | Tổng byte từ khi khởi động | LOCF chỉ khi cần hiển thị snapshot và có stale limit | Không dùng giá trị carried-forward để tính delta giả |
| Trạng thái an toàn | E-stop, áp suất vượt ngưỡng | Giữ missing/unknown và phát hiện outage | Không suy đoán trạng thái an toàn từ mẫu cũ |

Đặc biệt với event count, một bucket không có hàng chỉ có thể được coi là 0 nếu đã biết collector hoạt động và hệ thống có thể khẳng định không có event. Nếu collector cũng mất kết nối, kết quả đúng là “không biết”, không phải 0.

## 10. Gap filling không sửa dữ liệu gốc

`DATE_BIN_GAPFILL()`, `INTERPOLATE()` và `LOCF()` tạo kết quả trong lúc truy vấn. Chúng không ghi các hàng tổng hợp hoặc giá trị được điền ngược vào bucket hay measurement nguồn.

Điều này có nghĩa:
- Truy vấn raw sau đó vẫn chỉ thấy các point đã được ghi thật.
- Giá trị nội suy không phải telemetry gốc.
- LOCF không kéo dài timestamp gốc; nó tạo một giá trị trình bày tại bucket mới.
- Query gap-fill chạy lại có thể cho kết quả khác nếu dữ liệu đến trễ được ghi bổ sung.

Nếu cần lưu kết quả tổng hợp để phục vụ hệ thống khác, hãy dùng một quy trình ghi/downsampling riêng và đánh dấu nguồn gốc dữ liệu. Không biến giá trị suy diễn thành dữ liệu gốc mà không có cột provenance hoặc quy ước rõ ràng.

## 11. Tối ưu và kiểm soát chất lượng

### 11.1. Giới hạn time range

Gap filling tạo thêm hàng cho các bucket rỗng. Nếu truy vấn một năm với bucket một giây, số hàng kết quả tiềm năng có thể rất lớn dù nguồn không có dữ liệu.

Luôn:
- Chọn time bounds vừa đủ cho dashboard/báo cáo.
- Chọn interval phù hợp với sampling cadence.
- Giới hạn tag group cần thiết.
- Tránh tạo time grid quá mịn khi người dùng chỉ cần xu hướng.
- Kiểm tra số bucket dự kiến trước khi chạy truy vấn rộng.

Ví dụ một ngày với bucket một phút có tối đa 1.440 bucket cho mỗi series. Nếu có 5.000 device, kết quả có thể lên tới hàng triệu hàng. Tính số bucket nhân số series trước khi triển khai.

### 11.2. Lọc sớm và nhóm đúng

Đặt điều kiện time bounds và tag filters trong truy vấn trước khi tổng hợp. Giữ tag `device`, `site` hoặc `service` nếu cần gap riêng từng series. Nếu bỏ tag khỏi GROUP BY, các series có thể bị gộp và gap của thiết bị này bị che bởi dữ liệu thiết bị khác.

### 11.3. Hiển thị cả giá trị và chất lượng dữ liệu

Dashboard có thể hiển thị:
- Giá trị quan sát.
- Giá trị sau interpolation/LOCF.
- Cờ `MISSING`, `PARTIAL`, `OK`.
- Count mẫu thực tế.
- Tuổi của quan sát gần nhất.

Nếu chỉ hiển thị giá trị sau gap filling, người dùng không biết dữ liệu là quan sát thật hay được suy diễn. Giữ trạng thái chất lượng là một phần của kết quả.

### 11.4. Cẩn thận với dữ liệu đến trễ

Một bucket có thể trống ở lần query đầu vì Telegraf chưa flush batch hoặc đường truyền bị trễ. Sau đó point đến muộn và bucket trở thành có dữ liệu.

Vì vậy:
- Chọn query range có độ trễ chấp nhận được.
- Đừng lập tức kết luận sensor hỏng từ một lần query.
- So sánh với trạng thái collector và thời điểm ingest.
- Nếu dashboard tự refresh, giá trị gap-filled có thể thay đổi khi dữ liệu đến.
- Định nghĩa rõ khoảng thời gian chờ trước khi đánh dấu một gap là sự cố.

### 11.5. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| DATE_BIN không hiện bucket trống | Hàm chỉ nhóm các hàng hiện có | Dùng DATE_BIN_GAPFILL |
| DATE_BIN_GAPFILL báo lỗi | Thiếu time bounds hoặc interval không hỗ trợ | Kiểm tra WHERE có cả cận dưới/trên và interval |
| Hàng gap có NULL | Đây là kết quả mặc định của gapfill | Chọn giữ NULL, INTERPOLATE hoặc LOCF |
| INTERPOLATE không điền được | Không có đủ giá trị hai phía hoặc biểu thức không phải aggregate | Kiểm tra dữ liệu trước/sau và dùng INTERPOLATE(AVG(field)) |
| LOCF vẫn NULL ở đầu chuỗi | Không có quan sát trước để mang tới | Mở rộng range có kiểm soát hoặc giữ unknown |
| Không thấy device mất dữ liệu hoàn toàn | Không có group nguồn để tạo | Đối chiếu inventory/time spine |
| Kết quả gap-fill quá lớn | Interval quá nhỏ hoặc quá nhiều tag groups | Tăng interval, lọc series |
| Event count được điền thành số giả | Dùng interpolation/LOCF sai semantics | Giữ NULL hoặc áp dụng quy tắc zero có bằng chứng |
| Nhiệt độ nhìn ổn định dù sensor mất mạng | LOCF giữ giá trị cũ quá lâu | Hiển thị stale age và giới hạn LOCF |
| Bucket ngày lệch giờ địa phương | Đang dùng interval cố định/UTC origin | Xác định timezone và yêu cầu wall-clock |
| Query thay đổi sau khi refresh | Dữ liệu đến trễ được ghi bổ sung | Kiểm tra ingest lag và query watermark |

## 12. Bài thực hành có đáp án

**Bài 1 — Phát hiện bucket thiếu.** Một sensor gửi mỗi phút, dữ liệu có 08:00, 08:01, 08:03. Hàm nào tạo hàng cho 08:02?

**Đáp án:** `DATE_BIN_GAPFILL(INTERVAL '1 minute', time)` cùng WHERE có cận thời gian dưới và trên. `DATE_BIN()` thông thường không tự tạo hàng cho bucket vắng mặt.

**Bài 2 — Chọn hàm điền nhiệt độ.** Nhiệt độ 22 °C lúc 08:01 và 26 °C lúc 08:03; muốn ước lượng 08:02 thì dùng gì?

**Đáp án:** `INTERPOLATE(AVG(temperature_c))`, kết quả nội suy tuyến tính khoảng 24 °C. Đây là giá trị ước lượng, không phải point gốc.

**Bài 3 — Chọn LOCF.** Một setpoint là 50 trong 08:00 và không đổi tới lần cập nhật tiếp theo. Muốn giữ giá trị ở bucket 08:01 thì dùng gì?

**Đáp án:** `LOCF(AVG(setpoint))` hoặc aggregate expression phù hợp với field và schema. Chỉ dùng nếu semantics xác nhận setpoint còn hiệu lực cho tới khi cập nhật.

**Bài 4 — Event count.** Bucket không có event. Có nên nội suy giữa 2 và 8 event thành 5 event?

**Đáp án:** Không. Event count là số lượng rời rạc. Giữ NULL hoặc gán 0 chỉ khi xác nhận nguồn hoạt động và thực sự không có event.

**Bài 5 — Thiếu mẫu một phần.** Nguồn gửi 10 giây, bucket một phút có bốn mẫu. Đây có phải bucket rỗng?

**Đáp án:** Không. Đây là bucket partial; count thấp hơn sáu mẫu kỳ vọng. DATE_BIN_GAPFILL không tạo thêm hàng vì bucket đã có dữ liệu.

**Bài 6 — WHERE bounds.** Vì sao DATE_BIN_GAPFILL cần cả `time >= start` và `time < stop`?

**Đáp án:** Hàm cần biết giới hạn để tạo các bucket rỗng trong khoảng yêu cầu. Chỉ có một cận không xác định được phạm vi cần gap-fill.

**Bài 7 — LOCF đầu chuỗi.** Bucket đầu tiên không có giá trị và không có quan sát trước trong query range. LOCF lấy giá trị nào?

**Đáp án:** Không có giá trị trước để mang tới, vì vậy không nên kỳ vọng LOCF tự tạo một giá trị hợp lệ. Có thể mở rộng range nếu có mẫu trước còn hiệu lực; nếu không, giữ unknown.

**Bài 8 — Interval tháng.** DATE_BIN_GAPFILL có hỗ trợ INTERVAL '1 month' trong Core không?

**Đáp án:** Không theo tài liệu Core hiện hành. Gapfill hỗ trợ tới tuần; tháng/năm/thế kỷ chưa được hỗ trợ. Dùng chiến lược time spine khác nếu cần lịch tháng.

**Bài 9 — Thiết bị không gửi cả ngày.** Vì sao device không xuất hiện dù dùng DATE_BIN_GAPFILL?

**Đáp án:** Hàm tạo bucket rỗng cho các nhóm có trong tập dữ liệu được truy vấn; nó không tự biết mọi thiết bị trong inventory. Cần nguồn danh mục thiết bị hoặc time grid độc lập để phát hiện series hoàn toàn vắng mặt.

**Bài 10 — Giá trị sau gap filling.** Giá trị INTERPOLATE có được ghi vào measurement gốc không?

**Đáp án:** Không. Đây là giá trị tạo ra trong kết quả query. Muốn lưu cần một quy trình ghi/downsampling riêng và phải đánh dấu đó là dữ liệu suy diễn.

## 13. Checklist trước khi dùng gap filling trong dashboard

| Hạng mục | Câu hỏi kiểm tra | Tiêu chí đạt |
| --- | --- | --- |
| Sampling cadence | Nguồn kỳ vọng gửi bao lâu một mẫu? | Biết số mẫu dự kiến mỗi bucket |
| Time bounds | WHERE có cận dưới và cận trên? | Khoảng gap-fill xác định rõ |
| Interval | Bucket có phù hợp sampling và mục tiêu? | Không tạo hàng quá dày |
| Group key | Gap cần tách theo device/site/service? | Không gộp nhầm series |
| Empty vs partial | Đã phân biệt bucket rỗng và thiếu một phần mẫu? | Có count và ngưỡng kỳ vọng |
| INTERPOLATE | Field có liên tục và khoảng gap đủ ngắn? | Không bịa event/delta |
| LOCF | Giá trị cũ có còn hiệu lực? | Có stale limit |
| Leading/trailing gap | Có giá trị làm mốc? | Không ngoại suy vô căn cứ |
| Interval support | Đơn vị có nằm trong Core support? | Không dùng month/year với gapfill |
| Timezone | Báo cáo cần UTC hay wall-clock? | Ranh giới bucket đúng |
| Missing series | Có device hoàn toàn vắng mặt? | Có inventory/time spine nếu cần |
| Provenance | Giá trị là observed hay filled? | Dashboard thể hiện rõ |
| Validation | Đã so với raw data và collector status? | Kết luận gap có bằng chứng |

## 14. Phạm vi phiên bản và hàm được hỗ trợ

Bài này tập trung vào **SQL của InfluxDB 3 Core**:

- `DATE_BIN_GAPFILL()` tạo hàng cho bucket không có dữ liệu và yêu cầu time bounds trong WHERE.
- `INTERPOLATE(aggregate_expression)` nội suy giá trị aggregate còn NULL.
- `LOCF(aggregate_expression)` mang quan sát gần nhất về phía trước.
- Các hàm INTERPOLATE và LOCF phải được dùng cùng DATE_BIN_GAPFILL.
- Interval gapfill được tài liệu Core hiện hành hỗ trợ từ nanosecond tới week; month, year và century chưa được hỗ trợ.
- `DATE_BIN_WALLCLOCK_GAPFILL()` là hàm wall-clock theo timezone được tài liệu InfluxDB 3 Enterprise mô tả riêng; không coi nó là hàm Core.

Không nhầm các hàm SQL này với `fill()` của Flux trong InfluxDB OSS 2.x. Flux và SQL Core có query model, cú pháp và cơ chế tạo bucket khác nhau. Khi chuyển dashboard giữa các thế hệ, phải viết lại logic gap detection/filling theo API và query language đích.

## 15. Tài liệu chính thức để tra cứu

1. [InfluxDB 3 Core — Fill gaps in data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/) — quy trình DATE_BIN_GAPFILL, INTERPOLATE và LOCF.
2. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — cú pháp, interval hỗ trợ và giới hạn DATE_BIN_GAPFILL.
3. [InfluxDB 3 Core — Miscellaneous SQL functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/misc/) — aggregate expression của INTERPOLATE và LOCF.
4. [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/) — SQL query model, GROUP BY và time-series examples.
5. [InfluxDB 3 Enterprise — Wall-clock gap filling](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/functions/time-and-date/) — DATE_BIN_WALLCLOCK_GAPFILL và timezone/DST.

> **Nguyên tắc gap filling:** DATE_BIN_GAPFILL tạo hàng cho khoảng trống; INTERPOLATE ước lượng giữa các quan sát; LOCF mang giá trị trước đó về phía trước. Cả hai cách điền đều tạo giá trị suy diễn trong kết quả truy vấn. Hãy giữ count, trạng thái missing và tuổi dữ liệu để người dùng phân biệt quan sát thật với dữ liệu được điền.
