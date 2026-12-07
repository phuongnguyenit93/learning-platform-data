# MOVING_AVERAGE, PERCENTILE và CUMULATIVE_SUM theo hỗ trợ

> **Chương:** InfluxQL  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Hiểu và sử dụng ba hàm InfluxQL để làm mượt chuỗi mẫu, phân tích phân vị và tính tổng lũy kế trên dữ liệu metrics, cảm biến và sự kiện. Nội dung phân biệt cú pháp cơ bản, cú pháp kết hợp với GROUP BY time(), ngữ nghĩa cửa sổ và mức hỗ trợ theo InfluxDB OSS 1.x, OSS 2.x và InfluxDB 3 Core.

## 1. Ba câu hỏi phân tích khác nhau

Một hệ thống giám sát máy ép gửi nhiệt độ mỗi phút, API gửi độ trễ của từng request và đồng hồ điện gửi lượng điện tiêu thụ tăng thêm trong mỗi khoảng đo. Cả ba đều là dữ liệu chuỗi thời gian, nhưng câu hỏi phân tích không giống nhau:

- Nhiệt độ đang dao động ngắn hạn hay thực sự có xu hướng tăng? Dùng **MOVING_AVERAGE()** để làm mượt các mẫu liên tiếp.
- 95% request hoàn thành trong bao lâu và phần đuôi chậm có tăng không? Dùng **PERCENTILE()** để lấy phân vị, chẳng hạn p95.
- Tổng điện năng đã tiêu thụ từ đầu ca đến thời điểm hiện tại là bao nhiêu? Dùng **CUMULATIVE_SUM()** trên các giá trị tiêu thụ tăng thêm theo từng khoảng.

Ba hàm giải quyết ba dạng phép biến đổi khác nhau. Không nên thay thế chúng cho nhau:

| Hàm | Nhóm InfluxQL | Kết quả | Câu hỏi phù hợp |
| --- | --- | --- | --- |
| **MOVING_AVERAGE(field, N)** | Transformation | Trung bình trượt của N giá trị liên tiếp | Xu hướng gần đây đã thay đổi ra sao? |
| **PERCENTILE(field, N)** | Selector | Giá trị ở phân vị N của tập mẫu | Ngưỡng mà N% mẫu nằm ở phía thấp hơn là bao nhiêu? |
| **CUMULATIVE_SUM(field)** | Transformation | Tổng chạy cộng dồn qua các giá trị | Tổng lượng tăng thêm tính từ đầu khoảng truy vấn là bao nhiêu? |

Sau bài học, người học có thể viết truy vấn ba hàm, chọn đúng loại nhóm dữ liệu, giải thích ảnh hưởng của time range và time buckets, đọc kết quả theo từng tag group, và kiểm tra khác biệt hỗ trợ giữa các thế hệ InfluxDB.

## 2. Trước khi dùng hàm: InfluxQL xử lý nhóm dữ liệu nào?

InfluxQL không tính trên một bảng quan hệ tùy ý. Một truy vấn thường chọn measurement, field, tag filter, time range và các nhóm kết quả.

Ví dụ line protocol của cảm biến:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=20.0 1796630400000000000
sensor_readings,device=s-17,site=plant-a temperature_c=22.0 1796630460000000000
sensor_readings,device=s-17,site=plant-a temperature_c=24.0 1796630520000000000
sensor_readings,device=s-17,site=plant-a temperature_c=27.0 1796630580000000000
sensor_readings,device=s-17,site=plant-a temperature_c=25.0 1796630640000000000
sensor_readings,device=s-17,site=plant-a temperature_c=23.0 1796630700000000000
~~~

Các timestamp trên là nanosecond UTC, tương ứng các phút liên tiếp từ 2026-12-07T08:00:00Z đến 08:05:00Z. Khi ghi bằng HTTP API, phải khai báo precision phù hợp với số timestamp.

Đọc dữ liệu theo thứ tự thời gian:

| Thời điểm UTC | device | temperature_c |
| --- | --- | ---: |
| 08:00 | s-17 | 20.0 |
| 08:01 | s-17 | 22.0 |
| 08:02 | s-17 | 24.0 |
| 08:03 | s-17 | 27.0 |
| 08:04 | s-17 | 25.0 |
| 08:05 | s-17 | 23.0 |

Trong các ví dụ bên dưới:

- **sensor_readings** là measurement.
- **temperature_c** là field số.
- **device** và **site** là tags để lọc hoặc phân nhóm.
- **time** là timestamp của point.
- Các hàm được áp dụng trên field values sau khi InfluxQL xác định phạm vi và group của truy vấn.

**Nguyên tắc:** hãy lọc đúng time range và tag group trước khi diễn giải kết quả. Cùng một hàm có thể cho kết quả khác nhau nếu phạm vi truy vấn hoặc cách nhóm dữ liệu thay đổi.

## 3. MOVING_AVERAGE(): trung bình trượt của các mẫu liên tiếp

### 3.1. Ý nghĩa và cú pháp cơ bản

**MOVING_AVERAGE()** trả về trung bình của một cửa sổ gồm N giá trị field liên tiếp. Mỗi khi có thêm một giá trị, cửa sổ dịch đi một mẫu và tính lại trung bình.

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:06:00Z'
~~~

Với các giá trị 20, 22, 24, 27, 25, 23 và N = 3:

| Cửa sổ mẫu | Phép tính | Trung bình trượt |
| --- | --- | ---: |
| 20, 22, 24 | (20 + 22 + 24) / 3 | 22.000 |
| 22, 24, 27 | (22 + 24 + 27) / 3 | 24.333 |
| 24, 27, 25 | (24 + 27 + 25) / 3 | 25.333 |
| 27, 25, 23 | (27 + 25 + 23) / 3 | 25.000 |

Kết quả bắt đầu ở mẫu thứ N vì chưa đủ N giá trị để tính cửa sổ đầu tiên. Với N = 3, hai mẫu đầu không có moving average hoàn chỉnh.

### 3.2. N là số giá trị, không phải khoảng thời gian

Trong truy vấn:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 5)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= now() - 1h
~~~

N = 5 nghĩa là lấy **5 giá trị liên tiếp**. Hàm không diễn giải số 5 thành 5 phút.

Nếu cảm biến gửi đúng một mẫu mỗi phút, cửa sổ 5 giá trị gần tương ứng 5 phút. Nếu cảm biến gửi không đều, năm mẫu có thể trải dài 20 giây hoặc 12 phút. Vì vậy:

- Dùng N theo số mẫu khi tốc độ thu thập ổn định.
- Nếu muốn làm mượt các kết quả đã được gom theo thời gian, dùng cú pháp nâng cao với GROUP BY time().
- Kiểm tra khoảng trống dữ liệu trước khi gọi một cửa sổ N mẫu là “N phút”.

### 3.3. Lọc theo tags

Có thể tính riêng cho từng thiết bị:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE time >= now() - 1h
GROUP BY "device"
~~~

Mỗi nhóm device có chuỗi mẫu riêng. Moving average của s-17 không lấy lẫn giá trị của s-18.

Trong InfluxQL OSS 1.x/2.x, cú pháp cơ bản hỗ trợ nhóm theo tags nhưng không kết hợp trực tiếp với GROUP BY time(). Khi cần tính moving average trên các bucket thời gian, phải dùng cú pháp nâng cao.

### 3.4. Dùng moving average để làm mượt, không để che mất spike

Moving average giảm dao động ngắn hạn và giúp nhìn xu hướng. Đổi lại, nó làm chậm phản ứng với thay đổi đột ngột và có thể che một spike ngắn.

Trong dashboard vận hành, nên hiển thị đồng thời:
- Chuỗi raw để nhìn giá trị thực và phát hiện spike.
- Moving average để nhìn xu hướng.
- Ngưỡng cảnh báo hoặc giới hạn vận hành ở lớp riêng.

Không dùng moving average thay thế dữ liệu gốc trong điều tra sự cố hoặc tính toán yêu cầu an toàn.

## 4. MOVING_AVERAGE() với GROUP BY time(): cú pháp nâng cao

### 4.1. Vì sao phải lồng hàm?

Khi dùng GROUP BY time(), InfluxQL cần tính một giá trị đại diện cho từng bucket thời gian trước. Sau đó MOVING_AVERAGE() mới chạy trên chuỗi kết quả bucket đó.

Cú pháp tổng quát:

~~~sql
SELECT MOVING_AVERAGE(<aggregate_or_selector>(<field_key>), N)
FROM <measurement>
WHERE <time_and_tag_filters>
GROUP BY time(<interval>), <tag_keys>
~~~

Ví dụ tính trung bình nhiệt độ mỗi phút rồi lấy moving average của ba phút:

~~~sql
SELECT MOVING_AVERAGE(MEAN("temperature_c"), 3)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(1m)
~~~

Thứ tự xử lý:

1. Chọn các point trong time range.
2. Chia dữ liệu thành bucket một phút.
3. Tính MEAN(temperature_c) trong từng bucket.
4. Lấy ba kết quả bucket liên tiếp để tính moving average.
5. Trả chuỗi trung bình trượt theo thời gian.

Với bucket một phút và N = 3, cửa sổ kết quả đại diện cho ba bucket liên tiếp. Nếu đổi bucket thành 5 phút, cùng N = 3 sẽ tương ứng ba kết quả 5 phút, không phải ba mẫu gốc.

### 4.2. Những hàm có thể lồng

Theo tài liệu InfluxQL của OSS 1.x/2.x, MOVING_AVERAGE() hỗ trợ các hàm lồng sau:

- COUNT()
- MEAN()
- MEDIAN()
- MODE()
- SUM()
- FIRST()
- LAST()
- MIN()
- MAX()
- PERCENTILE()

Ví dụ moving average của p95 latency theo bucket năm phút:

~~~sql
SELECT MOVING_AVERAGE(PERCENTILE("latency_ms", 95), 3)
FROM "api_requests"
WHERE time >= now() - 6h
GROUP BY time(5m), "service"
~~~

Truy vấn thực hiện hai phép tính: p95 của từng bucket 5 phút, rồi moving average trên ba kết quả p95 liên tiếp. Đây là cách làm mượt xu hướng tail latency mà vẫn giữ ý nghĩa percentile theo từng cửa sổ.

### 4.3. Không trộn cú pháp cơ bản và nâng cao

Ví dụ sau không phải dạng phù hợp để tính trung bình theo bucket thời gian trên OSS TSM:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE time >= now() - 1h
GROUP BY time(1m)
~~~

Khi cần GROUP BY time(), hãy lồng một aggregate/selector:

~~~sql
SELECT MOVING_AVERAGE(MEAN("temperature_c"), 3)
FROM "sensor_readings"
WHERE time >= now() - 1h
GROUP BY time(1m)
~~~

InfluxDB 3 Core cũng yêu cầu dùng aggregate hoặc selector khi nhóm theo thời gian cho MOVING_AVERAGE(). Đối chiếu đúng tài liệu sản phẩm và phiên bản đang chạy.

## 5. PERCENTILE(): đọc phân vị và phần đuôi phân phối

### 5.1. Ý nghĩa

**PERCENTILE(field, N)** trả về giá trị ở phân vị N của tập field values trong phạm vi truy vấn hoặc trong từng nhóm thời gian.

- **PERCENTILE(field, 50):** phân vị 50, gần với median.
- **PERCENTILE(field, 90):** p90; khoảng 90% giá trị nằm ở hoặc thấp hơn ngưỡng này theo định nghĩa percentile.
- **PERCENTILE(field, 95):** p95, thường dùng để đánh giá tail latency.
- **PERCENTILE(field, 99):** p99, nhạy với nhóm request rất chậm.
- **PERCENTILE(field, 100):** giá trị cực đại theo tài liệu Core.

P95 không phải trung bình của 95% mẫu và cũng không phải giá trị lớn nhất. Nó là ngưỡng phân vị dùng để mô tả phần đuôi của phân phối.

### 5.2. P95 latency toàn khoảng truy vấn

~~~sql
SELECT PERCENTILE("latency_ms", 95)
FROM "api_requests"
WHERE "service" = 'checkout'
  AND time >= now() - 1h
~~~

Kết quả là một giá trị p95 cho các request checkout trong một giờ. Dùng nó để so sánh tail latency giữa các khoảng thời gian, dịch vụ hoặc khu vực.

P95 hữu ích khi mean latency trông bình thường nhưng một phần request vẫn rất chậm. Ví dụ mean 80 ms có thể cùng tồn tại với p95 450 ms nếu có một nhóm request bị nghẽn.

### 5.3. P95 theo time buckets và tag group

~~~sql
SELECT PERCENTILE("latency_ms", 95)
FROM "api_requests"
WHERE time >= now() - 6h
GROUP BY time(5m), "service"
~~~

Kết quả là một chuỗi p95 cho từng service trong từng bucket 5 phút. Cách đọc:

- Trục thời gian là mốc bucket.
- Mỗi service có nhóm kết quả riêng.
- Một điểm tăng p95 cho biết phần đuôi latency trong bucket đó tăng.
- Bucket ít request có percentile kém ổn định; nên theo dõi số lượng mẫu cùng lúc.

### 5.4. N hợp lệ và khác biệt giữa phiên bản

| Phiên bản/tài liệu | Tham số N | Ghi chú |
| --- | --- | --- |
| InfluxDB OSS 1.x | Số nguyên hoặc số thực từ 0 đến 100, bao gồm hai đầu | Field phải là số int64 hoặc float64 |
| InfluxDB OSS 2.x InfluxQL compatibility | Từ 0 đến 100 theo tài liệu InfluxQL v2 | Truy vấn qua API tương thích v1 |
| InfluxDB 3 Core hiện hành | Lớn hơn 0 và nhỏ hơn hoặc bằng 100 | Tài liệu Core ghi N = 0 trả về null |

Vì khác biệt ở biên N = 0, để truy vấn portable giữa các thế hệ, dùng **0 < N <= 100**. Trong thực tế p50, p90, p95, p99 thường hữu ích hơn percentile 0.

### 5.5. PERCENTILE là selector, không phải time-weighted statistic

PERCENTILE chọn giá trị phân vị từ tập field values. Nó không tự cân bằng theo khoảng thời gian giữa các mẫu.

Nếu một sensor gửi 100 mẫu trong một phút rồi im lặng 20 phút, các mẫu dày đặc có thể chiếm phần lớn phân phối của time range. Khi cần phân tích theo thời gian, dùng GROUP BY time() để tạo các cửa sổ rõ ràng và kiểm tra số lượng mẫu trong mỗi bucket.

PERCENTILE hỗ trợ field số. Không dùng trực tiếp cho string fields như trạng thái "running" hoặc "offline".

## 6. CUMULATIVE_SUM(): tổng chạy cộng dồn

### 6.1. Ý nghĩa và cú pháp cơ bản

**CUMULATIVE_SUM(field)** trả về tổng của giá trị hiện tại và mọi giá trị trước đó trong chuỗi kết quả của từng group.

~~~sql
SELECT CUMULATIVE_SUM("energy_delta_kwh")
FROM "meter_intervals"
WHERE "meter" = 'm-01'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:05:00Z'
~~~

Giả sử meter gửi lượng tiêu thụ tăng thêm ở mỗi phút:

| Thời điểm | energy_delta_kwh | cumulative_sum |
| --- | ---: | ---: |
| 08:00 | 0.4 | 0.4 |
| 08:01 | 0.5 | 0.9 |
| 08:02 | 0.3 | 1.2 |
| 08:03 | 0.6 | 1.8 |
| 08:04 | 0.2 | 2.0 |

Cumulative sum trả lời “tổng tăng thêm kể từ đầu khoảng đang truy vấn là bao nhiêu?”. Nó không tự ghi lại một counter vĩnh viễn vào storage.

### 6.2. Cumulative sum trên các bucket thời gian

Khi cần tổng từng giờ rồi cộng dồn theo giờ:

~~~sql
SELECT CUMULATIVE_SUM(SUM("energy_delta_kwh"))
FROM "meter_intervals"
WHERE "meter" = 'm-01'
  AND time >= now() - 24h
GROUP BY time(1h)
~~~

InfluxQL tính SUM trong từng bucket một giờ, sau đó tính CUMULATIVE_SUM trên chuỗi các tổng theo giờ. Cú pháp nâng cao yêu cầu hàm bên trong là aggregate hoặc selector được hỗ trợ.

Có thể nhóm riêng theo từng meter:

~~~sql
SELECT CUMULATIVE_SUM(SUM("energy_delta_kwh"))
FROM "meter_intervals"
WHERE time >= now() - 24h
GROUP BY time(1h), "meter"
~~~

Mỗi meter có một chuỗi cộng dồn độc lập.

### 6.3. Chọn field đúng để tránh cộng sai

Cumulative sum phù hợp với **giá trị tăng thêm** như:
- Điện năng tiêu thụ trong mỗi khoảng.
- Số request mới trong mỗi phút.
- Byte truyền thêm trong một chu kỳ.
- Số lỗi mới phát sinh trong một khoảng.

Không cộng trực tiếp một field vốn đã là counter tích lũy. Ví dụ đồng hồ điện đã gửi các số đọc 100.2, 100.7, 101.0 kWh; cumulative sum các giá trị đó sẽ cho 100.2, 200.9, 301.9, không phải tổng tiêu thụ thực. Với counter tích lũy, cần tính delta giữa các lần đọc hoặc dùng mô hình truy vấn counter phù hợp trước khi cộng dồn.

### 6.4. Cumulative sum phụ thuộc điểm bắt đầu của WHERE

Nếu query bắt đầu lúc 08:00, tổng cộng dồn bắt đầu từ những giá trị được chọn từ 08:00. Nếu query bắt đầu lúc 12:00, kết quả bắt đầu lại từ dữ liệu 12:00.

Do đó:
- Muốn tổng của ca làm việc, đặt WHERE time từ đầu ca.
- Muốn tổng ngày, đặt WHERE từ đầu ngày theo timezone nghiệp vụ.
- Muốn tổng cả tháng, đặt range từ đầu tháng.
- Muốn số liệu lifetime, cần lấy đủ dữ liệu từ điểm bắt đầu hoặc lưu một baseline/counter đã được quản lý ở lớp ứng dụng.

Không diễn giải giá trị đầu tiên của CUMULATIVE_SUM như tổng lifetime nếu query chỉ lấy một cửa sổ gần đây.

## 7. Kết hợp ba hàm trong một quy trình phân tích

Một pipeline phân tích có thể đi theo thứ tự:

~~~mermaid
flowchart TD
    A["Raw time-series points"] --> B["WHERE: time range + tag filters"]
    B --> C["GROUP BY tags / time buckets"]
    C --> D["PERCENTILE: phân tích phân phối"]
    C --> E["MEAN/SUM: tổng hợp theo bucket"]
    E --> F["MOVING_AVERAGE: làm mượt xu hướng"]
    E --> G["CUMULATIVE_SUM: tổng chạy cộng dồn"]
    D --> H["Dashboard / báo cáo"]
    F --> H
    G --> H
~~~

Ví dụ với API:
1. PERCENTILE(latency_ms, 95) cho biết p95 của từng service mỗi 5 phút.
2. MOVING_AVERAGE(PERCENTILE(latency_ms, 95), 3) làm mượt chuỗi p95 qua ba bucket 5 phút.
3. Nếu có field request_count_delta theo bucket, CUMULATIVE_SUM(SUM(request_count_delta)) cho biết tổng request từ đầu khoảng truy vấn.

Không nhất thiết đưa cả ba hàm vào một SELECT duy nhất. Tách truy vấn theo mục tiêu giúp dễ kiểm chứng và tránh hiểu sai các bước biến đổi.

## 8. Cú pháp, nhóm dữ liệu và giới hạn cửa sổ

### 8.1. Basic syntax và advanced syntax

| Hàm | Cú pháp cơ bản | Khi có GROUP BY time() |
| --- | --- | --- |
| MOVING_AVERAGE | MOVING_AVERAGE(field, N) | Lồng aggregate/selector, ví dụ MOVING_AVERAGE(MEAN(field), N) |
| PERCENTILE | PERCENTILE(field, N) | Có thể tính percentile riêng cho từng time bucket |
| CUMULATIVE_SUM | CUMULATIVE_SUM(field) | Lồng aggregate/selector, ví dụ CUMULATIVE_SUM(SUM(field)) |

Đối với MOVING_AVERAGE và CUMULATIVE_SUM, cú pháp cơ bản có thể nhóm theo tags nhưng không nhóm trực tiếp theo time trong các phiên bản TSM. Khi cần nhóm theo time, dùng advanced syntax.

### 8.2. Danh sách hàm lồng được hỗ trợ

Tài liệu InfluxQL OSS 1.x/2.x liệt kê các hàm được hỗ trợ bên trong MOVING_AVERAGE và CUMULATIVE_SUM:

- COUNT()
- MEAN()
- MEDIAN()
- MODE()
- SUM()
- FIRST()
- LAST()
- MIN()
- MAX()
- PERCENTILE()

Không tự suy ra mọi function đều có thể lồng. Nếu một hàm không nằm trong danh sách tài liệu của phiên bản đang dùng, hãy thử trên dữ liệu lab hoặc dùng subquery/chuỗi truy vấn thay thế nếu sản phẩm hỗ trợ.

### 8.3. Thiếu mẫu, bucket rỗng và fill()

Nếu dữ liệu không đến đều:
- MOVING_AVERAGE cơ bản chạy trên các giá trị có mặt, nên N mẫu có thể trải dài một khoảng thời gian không cố định.
- GROUP BY time() tạo các bucket theo khoảng thời gian.
- Bucket không có dữ liệu có thể không có giá trị; dùng fill() sẽ thay đổi chuỗi mà hàm phía sau xử lý.
- fill(0) biến bucket trống thành 0; điều này có thể làm giảm moving average hoặc thay đổi cumulative sum.
- fill(previous) giữ giá trị trước đó; điều này có thể hợp lý cho một số trạng thái nhưng sai với dữ liệu tiêu thụ tăng thêm.

Chỉ dùng fill() khi ý nghĩa dữ liệu cho phép. Một bucket không có mẫu không tự động có nghĩa nhiệt độ bằng 0 hoặc không tiêu thụ điện.

### 8.4. Timestamp của kết quả

Với GROUP BY time(), kết quả aggregate/selector thường mang timestamp của ranh giới bucket. Vì vậy timestamp ở hàng kết quả không nhất thiết là timestamp của một point gốc.

Khi ghép dữ liệu với dashboard hoặc query khác, phải hiểu kết quả đại diện cho:
- một giá trị của point gốc;
- một aggregate của bucket;
- hay một phép biến đổi trên chuỗi aggregate.

Không dùng timestamp của bucket như thời điểm chính xác một request hoặc cảm biến đã phát mẫu.

### 8.5. Time range và số mẫu đầu cửa sổ

Moving average cần đủ N giá trị. Nếu dashboard chỉ hiển thị từ 08:00 nhưng truy vấn cũng bắt đầu đúng 08:00, điểm đầu tiên có thể thiếu vì chưa có N-1 giá trị trước đó.

Có thể mở rộng phạm vi truy vấn lùi thêm thời gian để lấy đủ dữ liệu đầu vào, rồi giới hạn phần hiển thị theo nhu cầu dashboard. Với bucket 1 phút và N = 5, cần tối thiểu bốn bucket trước thời điểm muốn hiển thị kết quả đầu tiên.

## 9. Mức hỗ trợ theo thế hệ InfluxDB

InfluxQL có lịch sử lâu đời ở OSS 1.x. OSS 2.x sử dụng Flux làm ngôn ngữ truy vấn native, nhưng vẫn có InfluxQL qua API tương thích v1. InfluxDB 3 Core hiện triển khai InfluxQL trên storage engine mới và tiếp tục hoàn thiện ma trận hỗ trợ.

| Sản phẩm | Cách dùng InfluxQL | MOVING_AVERAGE | PERCENTILE | CUMULATIVE_SUM |
| --- | --- | --- | --- | --- |
| InfluxDB OSS 1.x | InfluxQL native | Có | Có | Có |
| InfluxDB OSS 2.x | V1 compatibility query API; cần DBRP mapping tới bucket | Có trong InfluxQL compatibility docs | Có trong InfluxQL compatibility docs | Có trong InfluxQL compatibility docs |
| InfluxDB 3 Core | InfluxQL query support của Core | Được liệt kê hỗ trợ | Được liệt kê hỗ trợ | Được liệt kê hỗ trợ |

**Lưu ý quan trọng:**

- OSS 2.x vẫn dùng Flux cho query native; InfluxQL được gọi qua endpoint tương thích v1 và DBRP mapping.
- InfluxDB 3 Core đang tái kiến trúc InfluxQL cho storage engine mới. Việc ba hàm có trong danh sách hỗ trợ không có nghĩa mọi câu lệnh, clause hoặc metaquery InfluxQL cũ đều được hỗ trợ.
- Các trang tài liệu Core có thể thay đổi khi phát hành mới; kiểm tra support matrix của đúng bản cài đặt trước khi chuyển workload.
- Với truy vấn cần chạy trên nhiều thế hệ, ưu tiên field số, cú pháp cơ bản/advanced được tài liệu từng phiên bản xác nhận, và thử nghiệm cùng một dataset trên từng engine.

### 9.1. OSS 2.x: DBRP mapping là điều kiện của InfluxQL

InfluxQL dùng mô hình database và retention policy; OSS 2.x lưu dữ liệu trong bucket. DBRP mapping ánh xạ một cặp database/retention policy tới bucket để endpoint tương thích v1 có thể định tuyến truy vấn.

Nếu query InfluxQL không tìm thấy dữ liệu trong OSS 2.x:
1. Kiểm tra bucket có dữ liệu.
2. Kiểm tra DBRP mapping có trỏ đúng bucket.
3. Kiểm tra database và retention policy trong FROM clause.
4. Kiểm tra token có quyền query bucket.
5. Sau đó mới kiểm tra hàm và time range.

### 9.2. InfluxDB 3 Core: kiểm tra support matrix, không chỉ tên hàm

Tài liệu Core hiện liệt kê MOVING_AVERAGE(), PERCENTILE() và CUMULATIVE_SUM() trong nhóm hàm được hỗ trợ. Tuy nhiên, InfluxQL của Core không đồng nhất hoàn toàn với mọi bản OSS 1.x; một số clause hoặc metaquery vẫn đang được triển khai.

Khi chuyển truy vấn:
- Xác nhận function có trong support matrix.
- Xác nhận cú pháp GROUP BY time() và nested function có được hỗ trợ.
- Thử cả truy vấn cơ bản lẫn truy vấn có tag group.
- So sánh kết quả ở ranh giới N = 0 của PERCENTILE; Core hiện trả null cho N = 0.
- Không coi thành công parse là bằng chứng kết quả nghiệp vụ tương đương.

## 10. Tối ưu và chẩn đoán kết quả

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| MOVING_AVERAGE không trả hàng ở đầu range | Chưa đủ N giá trị | Mở rộng time range lùi thêm N-1 mẫu |
| Moving average không đại diện đúng số phút | Tần suất mẫu không đều | Dùng GROUP BY time() và nested aggregate |
| MOVING_AVERAGE báo lỗi với GROUP BY time() | Đang dùng basic syntax | Lồng MEAN(), SUM(), MAX() hoặc hàm được hỗ trợ |
| PERCENTILE trả kết quả khác kỳ vọng | N sai, field không phải số, sample quá ít hoặc range khác | Kiểm tra kiểu field, N, số mẫu và WHERE |
| P95 nhảy mạnh trong bucket ít request | Cỡ mẫu quá nhỏ | Hiển thị thêm COUNT() hoặc tăng bucket phù hợp |
| CUMULATIVE_SUM bắt đầu từ 0.4 thay vì tổng ngày | WHERE chỉ lấy dữ liệu từ một mốc gần đây | Mở rộng time range tới đầu kỳ cần tính |
| Cumulative sum tăng quá lớn | Đang cộng một field vốn là counter tích lũy | Dùng delta theo khoảng trước khi cộng |
| Cumulative sum có bước nhảy bất thường | fill(0), fill(previous), duplicate hoặc missing data | Kiểm tra bucket, fill và nguồn metric |
| Kết quả Core khác OSS 1.x | Khác biệt engine hoặc support/version | So sánh support matrix và test dataset |
| Query chạy chậm | Time range rộng, thiếu tag filter, nhiều group | Giới hạn thời gian và lọc đúng nhóm |

### 10.1. Tối ưu truy vấn

- Luôn đặt điều kiện time range đủ hẹp cho mục tiêu phân tích.
- Lọc tag cần thiết trước khi tính hàm, ví dụ device, site hoặc service.
- Chọn bucket interval phù hợp độ phân giải dữ liệu; bucket quá nhỏ tạo nhiều nhóm, quá lớn che mất biến động.
- Tránh wildcard (*) nếu measurement có nhiều field số không liên quan.
- Dùng COUNT() để kiểm tra cỡ mẫu khi đọc percentile.
- Với moving average, chọn N theo độ mượt mong muốn và tần suất mẫu.
- Với cumulative sum, xác định rõ kỳ reset theo ngày, ca hoặc tháng.

### 10.2. Kiểm chứng bằng truy vấn nền

Khi kết quả hàm không hợp lý, chạy truy vấn nền trước:

~~~sql
SELECT "temperature_c"
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:06:00Z'
~~~

Sau đó mới thêm hàm:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:06:00Z'
~~~

So sánh raw samples với kết quả biến đổi giúp phát hiện sai field, sai tag, thiếu mẫu hoặc nhầm time range.

## 11. Bài thực hành tổng hợp

### 11.1. Làm mượt nhiệt độ

Dữ liệu sensor s-17 có các mẫu:

| Phút | Nhiệt độ |
| --- | ---: |
| 08:00 | 20.0 |
| 08:01 | 22.0 |
| 08:02 | 24.0 |
| 08:03 | 27.0 |
| 08:04 | 25.0 |
| 08:05 | 23.0 |

Truy vấn:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:06:00Z'
~~~

Kết quả mong đợi theo cửa sổ 3 mẫu: 22.0, 24.333, 25.333 và 25.0 tại các thời điểm kết thúc cửa sổ 08:02, 08:03, 08:04, 08:05. Dùng chuỗi này để nhìn xu hướng, nhưng giữ raw series để thấy spike 27.0.

### 11.2. Phân tích tail latency

~~~sql
SELECT
  PERCENTILE("latency_ms", 95)
FROM "api_requests"
WHERE time >= now() - 6h
GROUP BY time(5m), "service"
~~~

Mỗi service có chuỗi p95 theo bucket năm phút. Nếu p95 tăng mà MEAN vẫn ổn định, nhóm request chậm có thể đang xấu đi. Kết hợp COUNT() để biết bucket có đủ request làm mẫu hay không.

### 11.3. Làm mượt p95

~~~sql
SELECT
  MOVING_AVERAGE(PERCENTILE("latency_ms", 95), 3)
FROM "api_requests"
WHERE time >= now() - 6h
GROUP BY time(5m), "service"
~~~

Đây là cú pháp nâng cao: percentile được tính trong từng bucket, rồi moving average chạy trên ba bucket p95 liên tiếp. Với bucket 5 phút, cửa sổ làm mượt gồm ba kết quả bucket, tương ứng khoảng 15 phút nếu không thiếu bucket.

### 11.4. Tính tổng năng lượng trong ca

~~~sql
SELECT CUMULATIVE_SUM("energy_delta_kwh")
FROM "meter_intervals"
WHERE "meter" = 'm-01'
  AND time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'
~~~

Truy vấn bắt đầu ở 06:00 nên cumulative sum là tổng lượng tiêu thụ tăng thêm kể từ đầu ca. Nếu đổi mốc bắt đầu sang 12:00, kết quả sẽ reset theo dữ liệu được chọn từ 12:00.

### 11.5. Tổng theo giờ rồi cộng dồn

~~~sql
SELECT CUMULATIVE_SUM(SUM("energy_delta_kwh"))
FROM "meter_intervals"
WHERE "meter" = 'm-01'
  AND time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'
GROUP BY time(1h)
~~~

Mỗi điểm kết quả là tổng lũy kế của các tổng theo giờ. Dùng khi dashboard cần đường tổng tăng theo từng giờ thay vì từng mẫu cảm biến.

## 12. Bài tập tự kiểm tra có đáp án

**Bài 1 — N của MOVING_AVERAGE.** MOVING_AVERAGE(field, 5) có nghĩa là trung bình của năm phút?

**Đáp án:** Không nhất thiết. N = 5 là năm field values liên tiếp. Chỉ gần tương ứng năm phút nếu dữ liệu đều một mẫu mỗi phút.

**Bài 2 — Thiếu điểm đầu.** Một chuỗi có sáu mẫu và moving average N = 3. Có bao nhiêu kết quả hoàn chỉnh?

**Đáp án:** Bốn kết quả, vì cần đủ ba mẫu cho cửa sổ đầu tiên và hai mẫu đầu chưa đủ cửa sổ.

**Bài 3 — P95.** PERCENTILE(latency_ms, 95) có phải độ trễ trung bình của 95% request?

**Đáp án:** Không. Đây là ngưỡng phân vị 95 của phân phối latency trong phạm vi truy vấn; khoảng 95% giá trị ở phía thấp hơn hoặc bằng ngưỡng theo định nghĩa percentile.

**Bài 4 — PERCENTILE theo thời gian.** Muốn p95 riêng cho mỗi 5 phút, cần clause nào?

**Đáp án:** GROUP BY time(5m). Có thể thêm tag key như service để có p95 riêng theo từng service.

**Bài 5 — CUMULATIVE_SUM.** Các lượng điện tăng thêm là 0.4, 0.5, 0.3 kWh. Kết quả cumulative sum?

**Đáp án:** 0.4, 0.9, 1.2 kWh.

**Bài 6 — Counter đã tích lũy.** Một đồng hồ báo tổng 100, 101, 103 kWh. Cộng dồn trực tiếp các giá trị này có ra 103 kWh không?

**Đáp án:** Không. Cumulative sum cho 100, 201, 304. Cần lấy delta giữa các lần đọc rồi cộng các delta.

**Bài 7 — GROUP BY time với moving average.** Vì sao MOVING_AVERAGE(field, 3) GROUP BY time(1m) không phải cú pháp cơ bản đúng trên TSM?

**Đáp án:** Cú pháp nâng cao cần lồng một aggregate/selector, ví dụ MOVING_AVERAGE(MEAN(field), 3), để tính giá trị từng bucket trước.

**Bài 8 — Query range của cumulative sum.** Vì sao cùng một field có thể cho kết quả cumulative sum khác khi đổi mốc WHERE time?

**Đáp án:** Cumulative sum bắt đầu từ những giá trị được chọn trong query range. Thay mốc đầu làm thay đổi tập giá trị được cộng.

**Bài 9 — Khác biệt InfluxDB 3 Core.** PERCENTILE(field, 0) có giống OSS 1.x không?

**Đáp án:** Không nên giả định giống nhau. Tài liệu OSS 1.x/2.x cho phép N từ 0 đến 100; tài liệu InfluxDB 3 Core hiện hành ghi N phải lớn hơn 0 và N = 0 trả null. Để portable, dùng N lớn hơn 0.

## 13. Checklist trước khi đưa truy vấn vào dashboard

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Field | Field có kiểu số phù hợp không? | Hàm nhận đúng field |
| Group | Đã lọc và nhóm đúng device/service/site chưa? | Không trộn các chuỗi khác nhau |
| Time range | Khoảng truy vấn có đủ mẫu đầu vào không? | Không mất cửa sổ đầu hoặc reset cumulative sai |
| Moving average | N là số mẫu hay số bucket? | Cửa sổ được giải thích rõ |
| Percentile | Cỡ mẫu mỗi bucket đủ lớn chưa? | P95/P99 không bị diễn giải quá mức |
| Cumulative sum | Field là increment hay counter đã tích lũy? | Không cộng lặp số đọc tổng |
| GROUP BY time | Đã dùng nested aggregate/selector cho moving/cumulative chưa? | Query đúng cú pháp phiên bản |
| fill | Bucket rỗng được xử lý ra sao? | Không tự thêm số 0 sai nghĩa |
| Version | Đã kiểm tra InfluxQL support matrix? | Query chạy đúng engine |
| Dashboard | Có raw series để đối chiếu không? | Có thể giải thích đường biến đổi |

## 14. Tài liệu chính thức để tra cứu

1. [InfluxDB OSS 1.x — InfluxQL functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/) — danh mục hàm, cú pháp và ví dụ cho OSS 1.x.
2. [InfluxDB OSS 1.x — MOVING_AVERAGE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/transformations/#moving_average) — cửa sổ N giá trị và cú pháp nâng cao với GROUP BY time().
3. [InfluxDB OSS 1.x — PERCENTILE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/selectors/#percentile) — tham số phân vị và selector semantics.
4. [InfluxDB OSS 1.x — CUMULATIVE_SUM()](https://docs.influxdata.com/influxdb/v1/query_language/functions/transformations/#cumulative_sum) — tổng chạy cộng dồn và nested functions.
5. [InfluxDB OSS 2.x — Query with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — endpoint tương thích v1, DBRP mapping và giới hạn query.
6. [InfluxDB OSS 2.x — MOVING_AVERAGE()](https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/transformations/#moving_average) — basic/advanced syntax.
7. [InfluxDB OSS 2.x — PERCENTILE()](https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/selectors/#percentile) — selector và Nth percentile.
8. [InfluxDB OSS 2.x — CUMULATIVE_SUM()](https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/transformations/#cumulative_sum) — cumulative transformation.
9. [InfluxDB 3 Core — InfluxQL functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/) — các hàm được tài liệu Core công bố.
10. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — ma trận hỗ trợ theo tính năng và hàm.
11. [InfluxDB 3 Core — MOVING_AVERAGE() và CUMULATIVE_SUM()](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/transformations/) — hành vi và cú pháp trên storage engine Core.
12. [InfluxDB 3 Core — PERCENTILE()](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/selectors/) — giới hạn N, kiểu dữ liệu và time grouping.

> **Nguyên tắc chọn hàm:** MOVING_AVERAGE làm mượt các giá trị liên tiếp; PERCENTILE mô tả vị trí trong phân phối; CUMULATIVE_SUM cộng các lượng tăng thêm theo thứ tự thời gian. Luôn xác định group, time range, bucket interval và phiên bản InfluxDB trước khi diễn giải kết quả.
