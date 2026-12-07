# DIFFERENCE, DERIVATIVE và NON_NEGATIVE_DERIVATIVE

> **Chương:** InfluxQL  
> **Phạm vi:** Phân tích lượng thay đổi giữa hai mẫu liên tiếp và tốc độ thay đổi theo thời gian bằng ba hàm InfluxQL: `DIFFERENCE()`, `DERIVATIVE()` và `NON_NEGATIVE_DERIVATIVE()`. Bài tập trung vào ý nghĩa, đơn vị, cách nhóm chuỗi, xử lý counter reset và truy vấn trên cửa sổ thời gian.

## 1. Chọn hàm theo câu hỏi

Giả sử một cảm biến gửi nhiệt độ:

| Thời điểm | temperature_c |
| --- | ---: |
| 10:00:00 | 24.0 |
| 10:00:10 | 24.5 |
| 10:00:20 | 25.2 |
| 10:00:30 | 24.8 |

- **Đã thay đổi bao nhiêu kể từ mẫu trước?** `DIFFERENCE()`.
- **Thay đổi nhanh hay chậm theo thời gian?** `DERIVATIVE()`.
- **Tốc độ tăng không âm của counter là bao nhiêu?** `NON_NEGATIVE_DERIVATIVE()`.

~~~mermaid
flowchart TD
    A["Field values theo thời gian"] --> B{"Cần tính gì?"}
    B -->|"Lượng thay đổi"| C["DIFFERENCE()"]
    B -->|"Tốc độ có dấu"| D["DERIVATIVE()"]
    B -->|"Tốc độ không âm"| E["NON_NEGATIVE_DERIVATIVE()"]
    C --> F["Delta giữ âm, dương, 0"]
    D --> G["Rate giữ âm, dương, 0"]
    E --> H["Bỏ bước có rate âm"]
~~~

### 1.1. Gauge và counter

**Gauge** có thể tăng hoặc giảm tự nhiên: nhiệt độ, độ ẩm, áp suất, CPU utilization, memory usage, độ sâu hàng đợi và mực nước. Dấu âm của gauge thường có ý nghĩa.

**Counter** là bộ đếm tích lũy, thường tăng trong một vòng đời: tổng request, tổng byte, tổng packet hoặc tổng năng lượng. Counter có thể trở về 0 khi process/device restart hoặc quay vòng khi chạm giới hạn bộ đếm.

| Loại dữ liệu | Hàm thường phù hợp | Lý do |
| --- | --- | --- |
| Nhiệt độ, áp suất, CPU usage | DIFFERENCE hoặc DERIVATIVE | Tăng và giảm đều có ý nghĩa |
| Tổng request, tổng byte | NON_NEGATIVE_DERIVATIVE | Quan tâm tốc độ tăng counter |
| Tổng điện năng kWh | DIFFERENCE hoặc NON_NEGATIVE_DERIVATIVE | Delta là lượng tiêu thụ giữa hai lần đọc |
| Mực nước | DIFFERENCE hoặc DERIVATIVE | Không được loại thay đổi âm |

---

## 2. DIFFERENCE(): Delta giữa hai giá trị liên tiếp

`DIFFERENCE()` trả về phép trừ giữa giá trị hiện tại và giá trị ngay trước nó trong cùng chuỗi:

**Delta = giá trị sau − giá trị trước.**

Hàm không chia cho thời gian, vì vậy kết quả giữ nguyên đơn vị của field.

### 2.1. Cú pháp

~~~sql
SELECT DIFFERENCE("field_key")
FROM "measurement"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-01T01:00:00Z';
~~~

Có thể chọn mọi field bằng wildcard hoặc field keys theo regular expression:

~~~sql
SELECT DIFFERENCE(*) FROM "sensor_reading" WHERE time >= now() - 1h;
SELECT DIFFERENCE(/_total$/) FROM "http_metrics" WHERE time >= now() - 1h;
~~~

`DIFFERENCE()` hỗ trợ field số nguyên có dấu và số thực theo tài liệu InfluxDB 1.x/2.x. Không áp dụng trực tiếp cho tag, boolean hoặc string field.

### 2.2. Ví dụ: Chênh lệch nhiệt độ

| Timestamp | temperature_c |
| --- | ---: |
| 10:00:00 | 24.0 |
| 10:00:10 | 24.5 |
| 10:00:20 | 25.2 |
| 10:00:30 | 24.8 |

Các delta lần lượt là +0.5 °C, +0.7 °C và −0.4 °C.

~~~sql
SELECT DIFFERENCE("temperature_c")
FROM "sensor_reading"
WHERE "device_id" = 's01'
  AND time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:01:00Z';
~~~

| Timestamp của mẫu sau | difference |
| --- | ---: |
| 10:00:10 | +0.5 |
| 10:00:20 | +0.7 |
| 10:00:30 | −0.4 |

Timestamp kết quả gắn với mẫu sau trong cặp được so sánh. Với N giá trị liên tiếp, thường có N−1 kết quả vì mẫu đầu tiên chưa có mẫu trước trong tập kết quả.

### 2.3. Ví dụ: Lượng điện năng tiêu thụ giữa hai lần đọc

| Timestamp | energy_total_kwh |
| --- | ---: |
| 08:00:00 | 120.0 |
| 08:15:00 | 121.4 |
| 08:30:00 | 123.1 |
| 08:45:00 | 124.0 |

~~~sql
SELECT DIFFERENCE("energy_total_kwh")
FROM "power_meter"
WHERE "meter_id" = 'm01'
  AND time >= '2026-12-01T08:00:00Z'
  AND time <  '2026-12-01T09:00:00Z';
~~~

Kết quả là 1.4, 1.7 và 0.9 kWh. Đây là lượng tăng thêm giữa hai lần đọc, không phải công suất. Muốn quy đổi thành tốc độ tiêu thụ, dùng `DERIVATIVE()`.

### 2.4. Counter reset tạo delta âm

| Timestamp | requests_total |
| --- | ---: |
| 12:00:00 | 1,000 |
| 12:02:00 | 1,120 |
| 12:05:00 | 1,270 |
| 12:07:00 | 20 |
| 12:08:00 | 80 |

`DIFFERENCE()` trả +120, +150, −1,250 và +60. Delta âm ở 12:07 có thể do process restart, nhưng cũng có thể là gauge giảm thực sự. Cần biết loại metric và vòng đời nguồn trước khi kết luận.

---

## 3. DERIVATIVE(): Tốc độ thay đổi theo thời gian

`DERIVATIVE()` lấy delta giữa hai mẫu liên tiếp rồi chuẩn hóa theo khoảng thời gian. Kết quả có đơn vị **field unit / time unit**.

**Rate = delta giá trị / thời gian thực giữa hai mẫu × unit.**

Trong cú pháp cơ bản, nếu bỏ unit thì mặc định là 1 giây.

### 3.1. Cú pháp và unit

~~~sql
SELECT DERIVATIVE("field_key")
FROM "measurement";
~~~

~~~sql
SELECT DERIVATIVE("field_key", 1m)
FROM "measurement";
~~~

`unit` là duration literal, ví dụ 1s, 1m, 5m hoặc 1h. Unit là thang chuẩn hóa tốc độ, không phải yêu cầu dữ liệu phải được lấy mẫu đúng theo khoảng đó.

Nếu hai mẫu cách nhau 10 giây và field tăng 0.5 °C:

- DERIVATIVE(field, 1s) = 0.05 °C/giây.
- DERIVATIVE(field, 1m) = 3.0 °C/phút.

### 3.2. Ví dụ: Tốc độ tăng nhiệt độ

Từ dữ liệu ở mục 2.2:

- 0.5 °C trong 10 giây = 3.0 °C/phút.
- 0.7 °C trong 10 giây = 4.2 °C/phút.
- −0.4 °C trong 10 giây = −2.4 °C/phút.

~~~sql
SELECT DERIVATIVE("temperature_c", 1m)
FROM "sensor_reading"
WHERE "device_id" = 's01'
  AND time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:01:00Z';
~~~

| Timestamp | derivative |
| --- | ---: |
| 10:00:10 | +3.0 °C/phút |
| 10:00:20 | +4.2 °C/phút |
| 10:00:30 | −2.4 °C/phút |

### 3.3. Khoảng cách giữa các mẫu có thể khác nhau

Giả sử counter tăng 100 request:

- 1,000 lúc 10:00:00.
- 1,100 lúc 10:00:10: tốc độ 10 request/giây.
- 1,200 lúc 10:01:00: tốc độ khoảng 1.667 request/giây.

Delta giống nhau nhưng rate khác nhau vì khoảng thời gian thực khác nhau. `DERIVATIVE()` dựa trên timestamp giữa các điểm liên tiếp; không chia delta cho interval dự kiến nếu dữ liệu có mất mẫu hoặc ingest trễ.

### 3.4. Ví dụ: Request throughput theo host

~~~sql
SELECT DERIVATIVE("requests_total", 1s)
FROM "http_metrics"
WHERE "service" = 'checkout'
  AND time >= now() - 30m
GROUP BY "host";
~~~

Mỗi host được tính thành một chuỗi riêng. Kết quả có đơn vị request/giây. Muốn quy đổi theo phút, đổi unit thành 1m.

### 3.5. So sánh DIFFERENCE và DERIVATIVE

| Thuộc tính | DIFFERENCE() | DERIVATIVE() |
| --- | --- | --- |
| Công thức | Giá trị sau − giá trị trước | Delta chia cho thời gian, quy đổi theo unit |
| Tham số unit | Không có | Có, tùy chọn |
| Đơn vị kết quả | Cùng đơn vị field | Đơn vị field / đơn vị thời gian |
| Giá trị âm | Giữ lại | Giữ lại |
| Dùng cho | Lượng thay đổi giữa hai mẫu | Tốc độ tăng/giảm |

Năng lượng tăng 0.5 kWh trong 10 giây: DIFFERENCE là 0.5 kWh; DERIVATIVE(..., 1m) là 3 kWh/phút. Không gọi delta 0.5 kWh là công suất nếu chưa xét thời gian.

---

## 4. NON_NEGATIVE_DERIVATIVE(): Chỉ giữ tốc độ không âm

`NON_NEGATIVE_DERIVATIVE()` tính tốc độ như `DERIVATIVE()` nhưng chỉ trả về tốc độ không âm (dương hoặc bằng 0). Bước có tốc độ âm bị loại hoặc biểu diễn là null tùy phiên bản/định dạng kết quả.

### 4.1. Cú pháp

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("field_key")
FROM "measurement";
~~~

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("field_key", 1s)
FROM "measurement";
~~~

Trong cú pháp cơ bản, unit mặc định là 1s. Hàm hỗ trợ field số, không dùng cho string hoặc boolean.

### 4.2. Ví dụ: Tốc độ counter không âm

| Timestamp | requests_total |
| --- | ---: |
| 12:00:00 | 1,000 |
| 12:02:00 | 1,120 |
| 12:05:00 | 1,270 |
| 12:07:00 | 20 |
| 12:08:00 | 80 |

Tốc độ theo giây giữa các mẫu là +1.000, +0.833, −10.417 và +1.000 request/s. Hàm non-negative loại bước âm ở 12:07.

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("requests_total", 1s)
FROM "http_metrics"
WHERE "service" = 'checkout'
  AND time >= '2026-12-01T12:00:00Z'
  AND time <  '2026-12-01T13:00:00Z'
GROUP BY "host";
~~~

Hàm phù hợp khi field thực sự là counter không giảm trong một vòng đời. Nó loại tốc độ âm, nhưng **không tự khôi phục số request bị mất trong khoảng reset**.

### 4.3. Không dùng cho gauge có thể giảm

| Timestamp | temperature_c |
| --- | ---: |
| 10:00:00 | 26.0 |
| 10:05:00 | 27.2 |
| 10:10:00 | 26.4 |

DERIVATIVE(..., 1m) cho +0.24 và −0.16 °C/phút. NON_NEGATIVE_DERIVATIVE bỏ bước −0.16. Nếu dashboard dùng kết quả này để mô tả xu hướng nhiệt độ, biểu đồ sẽ che mất giai đoạn làm mát.

Chỉ dùng hàm non-negative khi dấu âm biểu thị trạng thái không hợp lệ theo mô hình metric, không phải một thay đổi vật lý hợp lệ.

### 4.4. Reset và rollover không giống nhau

- **Reset:** process restart và counter trở về 0.
- **Rollover:** bộ đếm hữu hạn chạm giá trị tối đa rồi quay về 0.

`NON_NEGATIVE_DERIVATIVE()` chỉ loại bước âm; nó không biết đó là reset hay rollover và không tự cộng phần trước rollover vào phần sau.

Ví dụ bộ đếm unsigned 32-bit:

- Giá trị tối đa: 4,294,967,295.
- Giá trị trước rollover: 4,294,967,290.
- Giá trị sau rollover: 12.
- Nếu biết chắc modulus là 2^32, delta đúng qua rollover là (4,294,967,295 − 4,294,967,290) + 1 + 12 = **18**.

`NON_NEGATIVE_DERIVATIVE()` không tự tính ra 18; nó chỉ loại bước có delta âm. Muốn tính đúng lượng tăng qua rollover, phải xử lý ở nguồn/processor hoặc tạo field đã hiệu chỉnh với quy tắc modulus rõ ràng.

Nếu reset xảy ra giữa hai lần lấy mẫu, chỉ hai điểm trước/sau không cho biết reset lúc nào và có bao nhiêu sự kiện bị mất. Cần lưu restart event, process start time, boot ID hoặc reset marker.

---

## 5. Giữ từng series độc lập bằng tag

Các hàm so sánh giá trị **trong từng series**. Một series được xác định bởi measurement và tag set. Không nên tính chênh lệch giữa hai thiết bị khác nhau.

| Timestamp | device_id | temperature_c |
| --- | --- | ---: |
| 10:00:00 | s01 | 24.0 |
| 10:00:00 | s02 | 30.0 |
| 10:00:10 | s01 | 24.5 |
| 10:00:10 | s02 | 29.5 |

~~~sql
SELECT DIFFERENCE("temperature_c")
FROM "sensor_reading"
WHERE time >= now() - 1h
GROUP BY "device_id";
~~~

Kết quả được tính riêng: s01 là +0.5; s02 là −0.5.

Có thể lọc site và nhóm theo host/interface:

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("bytes_sent_total", 1s)
FROM "network_metrics"
WHERE "site" = 'hcm'
  AND time >= now() - 15m
GROUP BY "host", "interface";
~~~

Mỗi tổ hợp host/interface tạo một nhóm kết quả. Chọn tag grouping theo câu hỏi vận hành; thêm quá nhiều tag vào grouping làm số nhóm và lượng kết quả tăng.

---

## 6. Kết hợp GROUP BY time(): Tính trên cửa sổ đã tổng hợp

Cú pháp cơ bản của ba hàm có thể group theo tags nhưng không áp dụng trực tiếp với `GROUP BY time()`. Khi muốn tính biến thiên giữa các cửa sổ thời gian, dùng cú pháp nâng cao: lồng một aggregate hoặc selector bên trong hàm biến đổi.

Thứ tự xử lý:

1. Chia dữ liệu thành các cửa sổ bằng `GROUP BY time()`.
2. Tính aggregate/selector trong mỗi cửa sổ.
3. Tính difference hoặc derivative giữa các kết quả cửa sổ liên tiếp.

~~~mermaid
flowchart LR
    A["Raw points"] --> B["GROUP BY time(5m)"]
    B --> C["MEAN / SUM / LAST"]
    C --> D["DIFFERENCE / DERIVATIVE / NON_NEGATIVE_DERIVATIVE"]
    D --> E["Delta hoặc rate giữa các cửa sổ"]
~~~

### 6.1. DIFFERENCE của trung bình theo cửa sổ

~~~sql
SELECT DIFFERENCE(MEAN("temperature_c"))
FROM "sensor_reading"
WHERE time >= now() - 6h
GROUP BY time(5m), "device_id";
~~~

Truy vấn tính nhiệt độ trung bình của mỗi thiết bị trong từng cửa sổ 5 phút, sau đó lấy trung bình cửa sổ sau trừ trung bình cửa sổ trước. Kết quả có đơn vị °C, không phải °C/phút.

| Cửa sổ | mean temperature_c |
| --- | ---: |
| 10:00–10:05 | 24.0 |
| 10:05–10:10 | 24.8 |
| 10:10–10:15 | 25.1 |

Kết quả difference là +0.8 và +0.3 °C.

### 6.2. DERIVATIVE của trung bình theo cửa sổ

~~~sql
SELECT DERIVATIVE(MEAN("temperature_c"), 1m)
FROM "sensor_reading"
WHERE time >= now() - 6h
GROUP BY time(5m), "device_id";
~~~

Nếu trung bình tăng 0.8 °C giữa hai cửa sổ 5 phút, tốc độ là 0.8 × 1/5 = **0.16 °C/phút**.

Nếu bỏ unit trong cú pháp nâng cao, unit mặc định là khoảng GROUP BY time(). Với time(5m), kết quả mặc định được chuẩn hóa theo 5 phút, khác với cú pháp cơ bản vốn mặc định 1 giây. Ghi rõ unit trong truy vấn dashboard/alert để tránh nhầm.

### 6.3. NON_NEGATIVE_DERIVATIVE của counter đã tổng hợp

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE(LAST("requests_total"), 1m)
FROM "http_metrics"
WHERE time >= now() - 6h
GROUP BY time(1m), "service", "host";
~~~

Mỗi cửa sổ lấy giá trị counter cuối cùng; sau đó tính tốc độ không âm giữa các cửa sổ. Nếu counter reset trong một cửa sổ hoặc cửa sổ không có dữ liệu, kết quả có thể bị thiếu hoặc bị loại. Không diễn giải chuỗi rỗng là hệ thống không có request.

### 6.4. Các hàm lồng nhau được hỗ trợ

Tài liệu InfluxDB 1.x liệt kê các hàm aggregate/selector có thể dùng trong cú pháp nâng cao:

- Aggregates: `COUNT()`, `MEAN()`, `MEDIAN()`, `MODE()`, `SUM()`.
- Selectors: `FIRST()`, `LAST()`, `MIN()`, `MAX()`, `PERCENTILE()`.

~~~sql
SELECT DIFFERENCE(MAX("queue_depth"))
FROM "queue_metrics"
WHERE time >= now() - 1h
GROUP BY time(5m), "queue";
~~~

~~~sql
SELECT DERIVATIVE(SUM("bytes_sent"), 1m)
FROM "network_metrics"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Không đặt field expression trần vào hàm biến đổi rồi thêm GROUP BY time() theo cú pháp cơ bản. Với time grouping, dùng aggregate/selector lồng bên trong theo cú pháp nâng cao.

---

## 7. Khoảng trống dữ liệu, fill và cửa sổ đầu tiên

### 7.1. Kết quả đầu tiên thường không có delta

Vì hàm cần hai giá trị liên tiếp, mẫu đầu tiên trong tập dữ liệu được truy vấn không có giá trị trước đó để so sánh. Nếu query bắt đầu tại 10:00:00, mẫu đầu tiên là 10:00:00 và kết quả đầu tiên gắn với mẫu kế tiếp lúc 10:00:10.

Nếu dashboard cần rate tại ranh giới 10:00:00, phải lấy thêm mẫu trước ranh giới đó để hàm có đủ cặp. Sau đó lọc phần hiển thị theo khoảng thời gian mong muốn ở tầng query/client phù hợp.

### 7.2. Mất mẫu làm thay đổi rate

| Timestamp | temperature_c |
| --- | ---: |
| 10:00:00 | 24.0 |
| 10:00:10 | 24.2 |
| 10:00:40 | 25.0 |

DIFFERENCE ở mẫu cuối là +0.8 °C. DERIVATIVE(..., 1m) là 0.8 × 60 / 30 = **1.6 °C/phút**. Nếu nhầm khoảng cách là 10 giây, ta sẽ tính 4.8 °C/phút, sai gấp ba. Luôn dựa vào timestamp thực tế.

### 7.3. Không dùng fill(0) để che khoảng trống tùy tiện

Với query group theo time, bucket không có dữ liệu có thể trả null hoặc không có điểm tùy hàm/response. Có thể khai báo `fill(null)`:

~~~sql
SELECT DERIVATIVE(MEAN("temperature_c"), 1m)
FROM "sensor_reading"
WHERE time >= now() - 6h
GROUP BY time(5m), "device_id" fill(null);
~~~

- `fill(0)` tạo số 0 giả; derivative kế tiếp có thể tạo spike hoặc delta âm giả.
- `fill(previous)` lặp giá trị cũ; derivative có thể bằng 0 dù cảm biến không gửi dữ liệu.
- `fill(linear)` tạo giá trị nội suy; tốc độ thu được không còn là phép tính thuần túy trên các quan sát thật.

Chỉ dùng fill khi ý nghĩa nghiệp vụ cho phép. Với monitoring, giữ null thường tốt hơn che giấu mất telemetry.

---

## 8. Đơn vị, timestamp và precision

### 8.1. Đơn vị đầu ra

| Field đầu vào | DIFFERENCE | DERIVATIVE(..., 1s) | DERIVATIVE(..., 1m) |
| --- | --- | --- | --- |
| temperature_c | °C | °C/giây | °C/phút |
| energy_total_kwh | kWh | kWh/giây | kWh/phút |
| requests_total | request | request/giây | request/phút |
| bytes_total | byte | byte/giây | byte/phút |
| queue_depth | job | job/giây | job/phút |

Nếu muốn hiển thị MB/s, byte/s phải được chia cho 1,000,000 (MB thập phân) hoặc 1,048,576 (MiB). Các hàm này không tự đổi đơn vị vật lý.

### 8.2. Timestamp của kết quả là thời điểm mẫu sau

Kết quả difference/derivative đại diện cho thay đổi từ thời điểm mẫu trước đến thời điểm mẫu sau, và thường gắn timestamp của điểm sau. Điểm rate ở 10:00:10 mô tả khoảng 10:00:00–10:00:10, không phải phép đo tức thời chính xác tại 10:00:10.

### 8.3. Precision ghi và thời gian query phải nhất quán

Nếu nguồn ghi sai precision, timestamp có thể rơi vào năm 1970 hoặc tương lai; derivative khi đó không còn ý nghĩa. Khi kết quả bất thường, xác nhận timezone, precision trên write endpoint, thứ tự điểm, khoảng cách mẫu và time range.

---

## 9. Lỗi truy vấn thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Không có kết quả ở điểm đầu tiên | Chưa có mẫu trước để tạo cặp | Lấy thêm một mẫu sớm hơn trong time range |
| DIFFERENCE trả số âm | Giá trị giảm giữa hai mẫu | Giữ lại nếu field là gauge; kiểm tra reset nếu là counter |
| DERIVATIVE có spike lớn | Timestamp cách xa/gần bất thường, outlier hoặc reset | Kiểm tra raw points và actual time delta |
| NON_NEGATIVE_DERIVATIVE mất một số khoảng | Bước thay đổi âm bị loại/null | Xác minh reset, rollover hay giảm hợp lệ |
| Rate sai đơn vị | Unit mặc định 1s hoặc unit truyền vào không đúng | Chỉ định rõ 1s, 1m, 1h |
| Lỗi khi thêm GROUP BY time() | Dùng cú pháp cơ bản với transformation | Lồng aggregate/selector như MEAN(), SUM(), LAST() |
| Rate giữa các thiết bị bị lẫn | Không giữ tag grouping theo thiết bị | GROUP BY tag định danh |
| Tốc độ bằng 0 trong cửa sổ trống | Dùng fill(previous) hoặc fill(0) | Kiểm tra bucket thiếu và chọn fill(null) |
| Không hỗ trợ field | Field là string/boolean hoặc kiểu không hỗ trợ | Dùng numeric field có type ổn định |
| Query khác giữa v1, v2 và 3 | Khác API compatibility hoặc tập tính năng | Xác nhận product/version và feature support |

### 9.1. Không nhầm InfluxQL với Flux

InfluxDB 2.x có thể truy vấn InfluxQL qua API tương thích v1 và DBRP mapping; query mặc định của API v2 vẫn là Flux. Tên hàm trong hai ngôn ngữ không chứng minh ngữ nghĩa hoặc cú pháp giống nhau.

Flux có hàm `difference()` với tham số riêng như `nonNegative` và `initialZero`. Không sao chép cú pháp Flux vào truy vấn InfluxQL.

### 9.2. Kiểm tra hỗ trợ theo sản phẩm và phiên bản

- **InfluxDB 1.x OSS/Enterprise:** tài liệu InfluxQL mô tả cú pháp cơ bản và nâng cao của ba hàm.
- **InfluxDB 2.x OSS/Cloud TSM:** InfluxQL hoạt động qua v1-compatible query API và DBRP mapping; không phải endpoint Flux `/api/v2/query`.
- **InfluxDB 3 Core:** có tài liệu riêng cho transformation functions; InfluxQL đang được tái kiến trúc cho storage engine mới, nên cần kiểm tra feature support của đúng release.
- **InfluxDB 3 Enterprise/Clustered/Cloud:** xác minh tài liệu đúng sản phẩm, không suy mọi khả năng InfluxQL của Core áp dụng giống hệt cho mọi edition.

Tài liệu InfluxDB 3 Core hiện liệt kê ba hàm này, đồng thời nhấn mạnh một số tính năng InfluxQL vẫn đang được triển khai. Kiểm tra trang feature support trước khi đưa truy vấn vào production.

---

## 10. Thực hành tổng hợp

Giả sử database có measurement `sensor_reading` và `http_metrics`.

~~~text
sensor_reading,device_id=s01,site=hcm temperature_c=24.0 1796119200000000000
sensor_reading,device_id=s01,site=hcm temperature_c=24.5 1796119210000000000
sensor_reading,device_id=s01,site=hcm temperature_c=25.2 1796119220000000000
sensor_reading,device_id=s01,site=hcm temperature_c=24.8 1796119230000000000

http_metrics,host=edge-01,service=checkout requests_total=1000i 1796126400000000000
http_metrics,host=edge-01,service=checkout requests_total=1120i 1796126520000000000
http_metrics,host=edge-01,service=checkout requests_total=1270i 1796126700000000000
http_metrics,host=edge-01,service=checkout requests_total=20i 1796126820000000000
http_metrics,host=edge-01,service=checkout requests_total=80i 1796126880000000000
~~~

### 10.1. Nhiệt độ thay đổi bao nhiêu?

~~~sql
SELECT DIFFERENCE("temperature_c")
FROM "sensor_reading"
WHERE "device_id" = 's01'
  AND time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:01:00Z';
~~~

Kết quả mong đợi: +0.5, +0.7, −0.4 °C.

### 10.2. Nhiệt độ thay đổi nhanh thế nào theo phút?

~~~sql
SELECT DERIVATIVE("temperature_c", 1m)
FROM "sensor_reading"
WHERE "device_id" = 's01'
  AND time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:01:00Z';
~~~

Kết quả mong đợi: +3.0, +4.2, −2.4 °C/phút.

### 10.3. Request rate không âm trên từng host

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("requests_total", 1s)
FROM "http_metrics"
WHERE time >= '2026-12-01T12:00:00Z'
  AND time <  '2026-12-01T13:00:00Z'
GROUP BY "host", "service";
~~~

Với chuỗi counter mẫu:

- 1000 → 1120 trong 120 giây: 1 request/s.
- 1120 → 1270 trong 180 giây: khoảng 0.833 request/s.
- 1270 → 20: bước âm do reset giả định, bị loại/null.
- 20 → 80 trong 60 giây: 1 request/s.

Để xác nhận reset thật, đối chiếu restart event hoặc process start time. Query chỉ lọc tốc độ âm, không chứng minh nguyên nhân.

### 10.4. Tốc độ trung bình giữa các cửa sổ 5 phút

~~~sql
SELECT DERIVATIVE(MEAN("temperature_c"), 1m)
FROM "sensor_reading"
WHERE time >= now() - 2h
GROUP BY time(5m), "device_id";
~~~

Kết quả mô tả tốc độ thay đổi giữa các giá trị trung bình của từng cửa sổ, đơn vị °C/phút; không phải derivative trực tiếp giữa từng raw point.

---

## 11. Quy trình chọn hàm và checklist

1. **Xác định kiểu metric:** gauge hay counter; có reset/rollover không?
2. **Xác định câu hỏi:** cần delta, tốc độ có dấu hay tốc độ không âm?
3. **Kiểm tra timestamp:** dữ liệu có đủ hai mẫu liên tiếp và khoảng cách mẫu có hợp lý?
4. **Chọn unit:** ghi rõ đơn vị đầu ra.
5. **Giữ tag grouping:** mỗi thiết bị, host, interface hoặc service được tính riêng khi có chuỗi độc lập.
6. **Nếu group theo time:** lồng aggregate/selector trước transformation.
7. **Kiểm tra missing/reset:** không biến null thành zero tùy tiện.
8. **Kiểm tra sản phẩm:** xác nhận version, API compatibility và function support.
9. **So sánh với raw points:** tự tính một vài cặp để xác minh.
10. **Đặt ngưỡng cảnh báo:** dùng đúng đơn vị delta/rate.

- [ ] Field đầu vào là numeric và có kiểu ổn định.
- [ ] DIFFERENCE được dùng khi cần delta, không cần chia thời gian.
- [ ] DERIVATIVE được dùng khi cần tốc độ theo thời gian.
- [ ] NON_NEGATIVE_DERIVATIVE chỉ dùng khi tốc độ âm cần được loại.
- [ ] Unit được khai báo rõ, đặc biệt khi dùng GROUP BY time().
- [ ] Query có mẫu trước trong khoảng thời gian được đọc.
- [ ] Tag grouping giữ các series độc lập.
- [ ] Không dùng fill(0) để che dữ liệu bị thiếu.
- [ ] Counter reset và rollover được xử lý theo ngữ nghĩa nguồn.
- [ ] Đã xác minh kết quả bằng raw data và đúng phiên bản InfluxDB.

**Ghi nhớ:** `DIFFERENCE()` trả lời “đã đổi bao nhiêu”; `DERIVATIVE()` trả lời “đổi nhanh thế nào”; `NON_NEGATIVE_DERIVATIVE()` trả lời “tốc độ tăng không âm là bao nhiêu”. Hàm thứ ba không tự sửa counter reset hay rollover. Chọn hàm dựa trên ý nghĩa metric, khoảng thời gian thực và cách dữ liệu được thu thập.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1.x — DIFFERENCE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#difference) — phép trừ giữa các field values liên tiếp và cú pháp nâng cao.
2. [InfluxDB 1.x — DERIVATIVE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#derivative) — tốc độ thay đổi, unit mặc định và nested aggregate.
3. [InfluxDB 1.x — NON_NEGATIVE_DERIVATIVE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#non_negative_derivative) — lọc tốc độ âm và cú pháp cơ bản/nâng cao.
4. [InfluxDB OSS 2.x — InfluxQL transformation functions](https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/transformations/) — cú pháp và ví dụ transformation functions trong InfluxQL.
5. [InfluxDB OSS 2.x — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — v1 compatibility API, DBRP mapping và cách query.
6. [InfluxDB 3 Core — InfluxQL transformation functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/transformations/) — hành vi functions, unit và GROUP BY time.
7. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — trạng thái hỗ trợ InfluxQL theo engine/release.
8. [InfluxDB 3 Core — Query with InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/) — query qua v1-compatible /query.
