# COUNT, SUM, AVG, MIN, MAX và GROUP BY

> **Chương:** SQL cơ bản (3.x)  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Sử dụng các hàm tổng hợp SQL trong InfluxDB 3 để đếm, cộng, tính trung bình, tìm giá trị nhỏ nhất/lớn nhất và nhóm dữ liệu theo tag hoặc khoảng thời gian. Bài tập trung vào semantics của từng phép tính, GROUP BY, DATE_BIN, dữ liệu NULL, kiểu số và cách đọc kết quả trên metrics, cảm biến và sự kiện.

## 1. Từ hàng dữ liệu đến số liệu vận hành

Một dashboard có thể hiển thị hàng triệu điểm dữ liệu, nhưng người vận hành thường cần trả lời những câu hỏi ngắn gọn:

- Mỗi thiết bị gửi bao nhiêu mẫu trong một giờ?
- Nhiệt độ trung bình, thấp nhất và cao nhất của từng máy là bao nhiêu?
- Mỗi service xử lý bao nhiêu request trong 5 phút?
- Tổng lượng điện tiêu thụ trong từng giờ là bao nhiêu?
- Host nào có CPU trung bình cao nhất?
- Trong một khu vực, có bao nhiêu cảm biến đang cung cấp dữ liệu?

Các hàm **COUNT**, **SUM**, **AVG**, **MIN** và **MAX** chuyển một nhóm hàng thành các giá trị tổng hợp. **GROUP BY** xác định nhóm nào được tính riêng. Trong dữ liệu chuỗi thời gian, nhóm thường được tạo từ tag như device, site, host, service hoặc từ một biểu thức thời gian như DATE_BIN().

Bài này sử dụng SQL của **InfluxDB 3 Core**. Trong mô hình SQL của Core, measurement được biểu diễn thành table; tags, fields và timestamp được đưa ra dưới dạng các cột. InfluxDB 3 Core sử dụng SQL engine dựa trên Apache Arrow DataFusion. Cú pháp và ví dụ vì vậy cần được hiểu trong phạm vi InfluxDB 3, không mặc định áp dụng nguyên xi cho InfluxDB OSS 1.x hoặc OSS 2.x.

Sau bài học, người học có thể:

- Giải thích kết quả và mục đích của COUNT, SUM, AVG, MIN và MAX.
- Phân biệt đếm hàng với đếm giá trị field có dữ liệu.
- Chọn phép tính phù hợp với gauge, delta counter, counter tuyệt đối và event.
- Viết GROUP BY theo một hoặc nhiều tag.
- Tổng hợp theo time bucket bằng DATE_BIN() và GROUP BY expression.
- Kết hợp nhiều hàm trong một truy vấn mà không làm sai ngữ nghĩa.
- Hiểu ảnh hưởng của NULL, kiểu số, đơn vị và tần suất sampling.
- Tránh các lỗi như lấy trung bình của các trung bình không trọng số, cộng dồn counter tuyệt đối hoặc chọn cột không nằm trong GROUP BY.
- Tối ưu truy vấn bằng time range, filter và group key phù hợp.

## 2. Mô hình SQL của InfluxDB 3 Core

InfluxDB 3 Core cung cấp mô hình SQL trong đó measurement được truy vấn như table. Các tag, field và timestamp trở thành các cột có thể chọn, lọc, nhóm hoặc tổng hợp.

Ví dụ một measurement cảm biến có thể được nhìn như bảng:

| time | site | device | temperature_c | humidity_pct |
| --- | --- | --- | ---: | ---: |
| 2026-12-07 08:00:00Z | plant-a | s-17 | 20.0 | 61.0 |
| 2026-12-07 08:01:00Z | plant-a | s-17 | 22.0 | 62.0 |
| 2026-12-07 08:02:00Z | plant-a | s-17 | 24.0 | 62.5 |
| 2026-12-07 08:00:00Z | plant-a | s-18 | 10.0 | 55.0 |
| 2026-12-07 08:01:00Z | plant-a | s-18 | 11.0 | 55.5 |
| 2026-12-07 08:02:00Z | plant-a | s-18 | 12.0 | 56.0 |

Trong ví dụ:

- **sensor_readings** là tên table/measurement.
- **time** là timestamp.
- **site**, **device** là các cột tag dùng phân nhóm và lọc.
- **temperature_c**, **humidity_pct** là các cột field số có thể đưa vào hàm aggregate.

Khám phá table và schema bằng SQL:

~~~sql
SHOW TABLES;

SHOW COLUMNS IN sensor_readings;
~~~

Tên table/cột đơn giản có thể không cần quote, nhưng dùng dấu ngoặc kép cho identifier có ký tự đặc biệt, khoảng trắng hoặc khi muốn giữ chính xác cách viết. SQL identifiers trong InfluxDB 3 Core không phân biệt hoa thường theo mặc định.

### 2.1. Một hàng không đồng nghĩa một field

Trong mô hình SQL, một point có thể được biểu diễn thành một hàng với nhiều field columns. Ví dụ một point có temperature và humidity là một hàng có cả hai giá trị. Khi dùng COUNT(*), đang đếm hàng; không phải đếm tổng số field cells.

Nếu một measurement có các field thưa, một hàng có thể không có giá trị cho một field cụ thể. Khi đó phải xác định đang muốn đếm point rows hay đếm những hàng có giá trị field thực sự.

### 2.2. Kiểu dữ liệu quyết định phép tính hợp lệ

InfluxDB 3 Core sử dụng hệ kiểu SQL/Arrow. Các field số thường được ánh xạ thành kiểu integer hoặc floating point:

| Kiểu SQL | Dạng Arrow | Ví dụ |
| --- | --- | --- |
| BIGINT | INT64 | Bộ đếm nguyên có dấu |
| BIGINT UNSIGNED | UINT64 | Bộ đếm nguyên không âm |
| FLOAT | FLOAT32 | Số thực độ chính xác đơn |
| DOUBLE | FLOAT64 | Số thực độ chính xác kép |
| BOOLEAN | Boolean | Trạng thái true/false |
| STRING / VARCHAR | UTF8 | Tên service, trạng thái dạng chữ |
| TIMESTAMP | Timestamp nanosecond | Thời điểm point |

SUM và AVG phù hợp với dữ liệu số. MIN và MAX so sánh giá trị theo thứ tự của kiểu dữ liệu. Không thể lấy AVG của một tag string như device hoặc site. Nếu field số được lưu dưới dạng chuỗi, hãy xác minh dữ liệu và chuyển kiểu có chủ đích thay vì giả định SQL tự hiểu.

## 3. Cấu trúc một truy vấn tổng hợp

Một truy vấn tổng hợp thường có dạng:

~~~sql
SELECT
    group_column,
    AGGREGATE_FUNCTION(field_column) AS result_name
FROM measurement
WHERE
    time >= now() - INTERVAL '1 hour'
GROUP BY group_column
ORDER BY group_column;
~~~

Các thành phần:

1. **SELECT** chọn tag/cột nhóm và biểu thức tổng hợp.
2. **FROM** chọn table/measurement.
3. **WHERE** giới hạn time range và lọc tag/field trước khi tính.
4. **GROUP BY** xác định các hàng thuộc cùng một nhóm.
5. **ORDER BY** sắp xếp kết quả sau khi tổng hợp.

Nếu truy vấn có GROUP BY, mọi cột hoặc biểu thức xuất hiện độc lập trong SELECT phải có trong GROUP BY; các biểu thức tổng hợp được phép xuất hiện mà không cần đưa field gốc vào GROUP BY.

Ví dụ hợp lệ:

~~~sql
SELECT
    device,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY device
ORDER BY device;
~~~

Ví dụ không hợp lệ về mặt quy tắc nhóm:

~~~sql
SELECT
    device,
    site,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
GROUP BY device;
~~~

Truy vấn thứ hai chọn site nhưng không nhóm theo site và cũng không tổng hợp site. Sửa bằng cách thêm site vào GROUP BY hoặc bỏ site khỏi SELECT:

~~~sql
SELECT
    device,
    site,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
GROUP BY device, site;
~~~

## 4. COUNT(): đếm hàng và quan sát

### 4.1. Đếm số hàng

COUNT(*) thường dùng để đếm số hàng trong mỗi nhóm:

~~~sql
SELECT
    device,
    COUNT(*) AS point_rows
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY device
ORDER BY device;
~~~

Nếu mỗi hàng tương ứng một point của measurement, point_rows là số hàng trong khoảng thời gian của từng device. Đây là phép đo hữu ích để kiểm tra collector có gửi đều hay không.

Đếm event theo service:

~~~sql
SELECT
    service,
    COUNT(*) AS request_rows
FROM http_requests
WHERE time >= now() - INTERVAL '15 minutes'
GROUP BY service
ORDER BY service;
~~~

Kết quả đếm số request rows được lưu trong table, với điều kiện mỗi request được ghi thành một hàng. Nếu một request bị ghi thành nhiều hàng hoặc measurement khác nhau, COUNT(*) không tự biết chúng thuộc cùng một request nghiệp vụ.

### 4.2. Đếm theo cột field

Có thể truyền biểu thức hoặc tên cột cho COUNT:

~~~sql
SELECT
    COUNT(temperature_c) AS temperature_rows
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour';
~~~

Lưu ý riêng cho InfluxDB 3 Core: tài liệu SQL aggregate hiện hành mô tả COUNT(expression) là số hàng trong cột và ghi rõ phép đếm bao gồm giá trị NULL. Tài liệu hướng dẫn lọc bằng điều kiện IS NOT NULL nếu mục tiêu là loại các giá trị NULL khỏi số đếm. Đây là chi tiết cần kiểm tra trên đúng phiên bản Core đang triển khai; không tự áp đặt giả định từ một SQL engine khác.

Nếu mục tiêu là đếm những hàng có giá trị nhiệt độ thực sự, viết rõ điều kiện:

~~~sql
SELECT
    COUNT(*) AS rows_with_temperature
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NOT NULL;
~~~

Cách viết này thể hiện chính xác ý định: lọc những hàng có nhiệt độ rồi đếm hàng còn lại.

### 4.3. Đếm số điểm mỗi time bucket

Để kiểm tra tần suất dữ liệu theo từng 5 phút:

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
    device,
    COUNT(*) AS point_count
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '6 hours'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

DATE_BIN() tạo mốc đầu bucket. GROUP BY 1 nghĩa là nhóm theo biểu thức đầu tiên trong SELECT, ở đây là bucket_start; device tạo nhóm con theo thiết bị.

Nếu một bucket có point_count thấp hơn dự kiến, kiểm tra lịch thu thập, kết nối gateway, filter và thời điểm thiết bị bắt đầu gửi dữ liệu.

### 4.4. Khi nào COUNT không đủ?

COUNT(*) chỉ đếm hàng. Nó không phân biệt:
- Một event hợp lệ và một event lỗi.
- Một request thành công và một request timeout.
- Một point sensor có đầy đủ fields và một point thiếu field quan trọng.

Muốn đếm theo điều kiện, lọc trong WHERE hoặc dùng biểu thức điều kiện phù hợp. Luôn xác định đơn vị đếm là point, event, request, sample hay bản ghi nghiệp vụ.

## 5. SUM(): tính tổng các giá trị

### 5.1. Cộng các giá trị tăng thêm

SUM cộng các giá trị của biểu thức trong từng nhóm:

~~~sql
SELECT
    meter_id,
    SUM(energy_delta_kwh) AS energy_used_kwh
FROM energy_intervals
WHERE
    time >= now() - INTERVAL '24 hours'
GROUP BY meter_id
ORDER BY meter_id;
~~~

Ví dụ field energy_delta_kwh là lượng điện tiêu thụ tăng thêm trong từng khoảng đo. SUM cho tổng lượng tiêu thụ trong 24 giờ.

Dữ liệu minh họa:

| time | meter_id | energy_delta_kwh |
| --- | --- | ---: |
| 08:00 | m-01 | 0.4 |
| 08:01 | m-01 | 0.5 |
| 08:02 | m-01 | 0.3 |
| 08:03 | m-01 | 0.6 |
| 08:04 | m-01 | 0.2 |

Tổng là:

\(0.4 + 0.5 + 0.3 + 0.6 + 0.2 = 2.0\;\text{kWh}\)

### 5.2. SUM theo giờ bằng DATE_BIN()

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
    meter_id,
    SUM(energy_delta_kwh) AS energy_used_kwh
FROM energy_intervals
WHERE
    time >= now() - INTERVAL '7 days'
GROUP BY 1, meter_id
ORDER BY hour_start, meter_id;
~~~

Mỗi hàng kết quả đại diện cho tổng mức tiêu thụ tăng thêm của một meter trong một giờ. Nếu muốn tổng theo ngày, đổi interval thành một ngày; nếu cần tháng lịch, dùng INTERVAL '1 month' và kiểm tra ranh giới thời gian theo nghiệp vụ.

### 5.3. Không SUM counter tuyệt đối

Cần phân biệt hai dạng dữ liệu:

- **Delta:** lượng tăng thêm trong một khoảng, ví dụ 0.4 kWh trong phút vừa qua. Có thể SUM các delta.
- **Counter tuyệt đối:** tổng số đọc tích lũy từ khi thiết bị khởi động, ví dụ 100.2, 100.7, 101.0 kWh. Không SUM trực tiếp các lần đọc này.

Nếu cộng counter tuyệt đối, kết quả là 301.9 kWh, trong khi đồng hồ chỉ tăng từ 100.2 lên 101.0, tức tăng 0.8 kWh. Cần tính chênh lệch giữa các lần đọc, xử lý reset/rollover, rồi mới tổng hợp các delta.

SUM cũng không phải lúc nào có ý nghĩa vật lý. Cộng các nhiệt độ của nhiều sensor thường không tạo ra đại lượng nghiệp vụ hữu ích; hãy dùng AVG, MIN hoặc MAX tùy câu hỏi.

## 6. AVG(): trung bình số học

### 6.1. Trung bình của một nhóm

AVG tính trung bình số học của các giá trị số trong nhóm:

~~~sql
SELECT
    device,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY device
ORDER BY device;
~~~

Với thiết bị s-17 có các giá trị 20, 22, 24, 27, 25, 23:

- Tổng giá trị = 141.
- Số mẫu = 6.
- Trung bình = 141 / 6 = 23.5 °C.

AVG phù hợp với gauge như nhiệt độ, độ ẩm, CPU utilization hoặc áp suất nếu mỗi mẫu có trọng số thời gian tương đương theo mục tiêu phân tích.

### 6.2. AVG là bí danh của MEAN

Trong SQL của InfluxDB 3 Core, AVG() là hàm trung bình và MEAN là bí danh. Dùng AVG() giúp câu lệnh gần với SQL phổ biến; khi đọc query cũ có MEAN(), hiểu rằng chúng biểu đạt cùng phép tính trong tài liệu Core.

### 6.3. Trung bình toàn bộ mẫu và trung bình theo thiết bị là hai câu hỏi khác nhau

Giả sử:
- Device A gửi 10 mẫu, trung bình 100 ms.
- Device B gửi 100 mẫu, trung bình 200 ms.

Trung bình của 110 quan sát là:

\(\frac{10\times100 + 100\times200}{110}\approx190.91\;\text{ms}\)

Nếu lấy trung bình đơn giản của hai giá trị trung bình thiết bị:

\(\frac{100+200}{2}=150\;\text{ms}\)

Hai kết quả khác nhau vì cách thứ nhất cho mỗi mẫu trọng số bằng nhau, còn cách thứ hai cho mỗi thiết bị trọng số bằng nhau. Khi cần trung bình toàn bộ request, phải tính trên toàn bộ observations hoặc dùng tổng có trọng số theo count. Không lấy AVG của các AVG nhóm nếu số mẫu mỗi nhóm khác nhau.

### 6.4. AVG của gauge không tự cân theo thời gian

Nếu một sensor gửi 10 mẫu trong một phút rồi ngừng 20 phút, AVG trên các sample có mặt vẫn cho mỗi sample trọng số bằng nhau. Nó không tự suy ra sensor đã duy trì giá trị đó trong 20 phút mất dữ liệu.

Với dữ liệu lấy mẫu không đều, phân biệt:
- Trung bình theo số lần quan sát.
- Trung bình có trọng số theo thời gian.
- Trung bình sau khi đã resample vào các time bucket cố định.

Chọn cách tính theo ý nghĩa nghiệp vụ; không diễn giải AVG của sample như time-weighted average nếu chưa thực hiện bước chuẩn hóa thời gian.

## 7. MIN() và MAX(): cực trị trong nhóm

### 7.1. Giá trị nhỏ nhất và lớn nhất

~~~sql
SELECT
    device,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY device
ORDER BY device;
~~~

MIN trả giá trị nhỏ nhất; MAX trả giá trị lớn nhất trong nhóm. Chúng hữu ích cho:
- Nhiệt độ thấp nhất/cao nhất trong ca.
- CPU peak theo host.
- Áp suất thấp nhất trong dây chuyền.
- Độ trễ request lớn nhất trong một cửa sổ.
- Giá trị cảm biến vượt khỏi miền vận hành bình thường.

MIN và MAX chỉ trả giá trị cực trị. Không mặc định kết quả đã cho biết timestamp hoặc record gốc tạo ra cực trị đó. Nếu cần cả thời điểm, dùng selector/time-aware function phù hợp với SQL Core hoặc truy vấn riêng để tìm record tương ứng.

### 7.2. MIN/MAX không thay percentile

MAX nhạy với một giá trị ngoại lệ duy nhất. P95/P99 mô tả phần đuôi theo vị trí phân phối. Nếu mục tiêu là phát hiện spike tuyệt đối, MAX phù hợp; nếu mục tiêu là trải nghiệm phần lớn người dùng, percentile thường phù hợp hơn.

Tương tự, MIN không cho biết phần lớn mẫu nằm ở đâu. Một sensor có MIN 10 °C và MAX 90 °C có thể có gần như mọi mẫu quanh 25 °C. Cần thêm AVG hoặc các thống kê phân phối khi muốn hiểu hình dạng dữ liệu.

### 7.3. Tách cực trị theo bucket

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
    host,
    MIN(cpu_usage) AS cpu_min,
    AVG(cpu_usage) AS cpu_avg,
    MAX(cpu_usage) AS cpu_max
FROM host_metrics
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, host
ORDER BY bucket_start, host;
~~~

Một bucket trả ba chỉ số để thấy mức thấp, mức trung bình và đỉnh CPU. Giữ host trong GROUP BY để không gộp các máy khác nhau.

## 8. GROUP BY theo tag: phân nhóm theo thực thể

### 8.1. Nhóm theo một tag

~~~sql
SELECT
    site,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site
ORDER BY site;
~~~

Mỗi site có một dòng kết quả. Tất cả các thiết bị cùng site đóng góp vào phép tính. Đây là câu hỏi về trung bình của toàn bộ observations trong site, không phải trung bình không trọng số giữa các thiết bị.

### 8.2. Nhóm theo nhiều tag

~~~sql
SELECT
    site,
    device,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c,
    AVG(temperature_c) AS avg_temperature_c,
    COUNT(*) AS point_count
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device
ORDER BY site, device;
~~~

Mỗi cặp site-device tạo một nhóm riêng. GROUP BY nhiều tag hữu ích khi cần tổng hợp theo thiết bị trong từng nhà máy, theo service trong từng region hoặc theo host trong từng environment.

### 8.3. Chọn đúng tag trong GROUP BY

| Câu hỏi | GROUP BY phù hợp |
| --- | --- |
| Trung bình toàn nhà máy | Không nhóm theo device; có thể nhóm theo site |
| Trung bình riêng từng sensor | device |
| So sánh từng sensor trong mỗi site | site, device |
| Đếm request theo service | service |
| Đếm request theo service và status code | service, status_code |
| CPU trung bình từng host | host |
| CPU trung bình theo cluster | cluster |

Mỗi tag thêm vào GROUP BY làm kết quả chi tiết hơn và thường tạo nhiều nhóm hơn. Chỉ giữ tag cần thiết cho câu hỏi; không group theo request_id duy nhất nếu mục tiêu là thống kê theo service.

### 8.4. GROUP BY và cột SELECT

Quy tắc quan trọng của SQL Core:

- Cột tag độc lập trong SELECT phải nằm trong GROUP BY.
- Field dùng bên trong AVG/SUM/MIN/MAX/COUNT được tổng hợp, không cần nằm trong GROUP BY.
- Không SELECT time thô cùng aggregate theo device nếu chưa nhóm time hoặc chuyển time thành bucket.
- Có thể nhóm theo biểu thức đã chọn bằng ordinal, ví dụ GROUP BY 1.

Ví dụ nhóm theo tag và bucket thời gian:

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS bucket_start,
    site,
    COUNT(*) AS sample_count,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '1 day'
GROUP BY 1, site
ORDER BY bucket_start, site;
~~~

## 9. GROUP BY thời gian với DATE_BIN()

### 9.1. DATE_BIN() tạo ranh giới bucket

Trong SQL của InfluxDB 3 Core, dùng DATE_BIN() để gom timestamp vào các khoảng thời gian. Cú pháp:

~~~sql
DATE_BIN(interval, timestamp_expression [, origin_timestamp])
~~~

Ví dụ:

~~~sql
DATE_BIN(INTERVAL '15 minutes', time)
~~~

Hàm trả về thời điểm bắt đầu của bucket 15 phút chứa timestamp. Với timestamp 08:18:18Z, bucket 15 phút tương ứng bắt đầu lúc 08:15:00Z.

**DATE_BIN() là hàm nên dùng trong ví dụ SQL Core để downsample theo thời gian.** Không tự thay bằng TIME_BUCKET() từ tài liệu của một hệ thống SQL khác; đó không phải tên hàm trong ví dụ InfluxDB Core đang học.

### 9.2. Tổng hợp mỗi 15 phút

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS bucket_start,
    site,
    COUNT(*) AS sample_count,
    AVG(water_level) AS avg_water_level
FROM water_level
WHERE
    time >= TIMESTAMP '2026-12-07T00:00:00Z'
    AND time < TIMESTAMP '2026-12-08T00:00:00Z'
GROUP BY 1, site
ORDER BY bucket_start, site;
~~~

Mỗi hàng đại diện cho một site trong một bucket 15 phút. WHERE dùng khoảng nửa mở: bao gồm thời điểm bắt đầu và loại trừ thời điểm kết thúc. Cách viết này giúp các truy vấn liền kề không đếm trùng điểm đúng tại ranh giới.

### 9.3. Căn ranh giới bằng origin_timestamp

Mặc định DATE_BIN() căn bucket theo Unix epoch. Tham số origin_timestamp cho phép dịch điểm neo:

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '1 hour',
        time,
        TIMESTAMP '1970-01-01T00:15:00Z'
    ) AS bucket_start,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1
ORDER BY bucket_start;
~~~

Với origin 00:15Z, ranh giới bucket giờ được dịch theo mốc 15 phút. Tham số này hữu ích khi ca sản xuất, chu kỳ báo cáo hoặc lịch nghiệp vụ không bắt đầu đúng đầu giờ.

Origin thay đổi cách chia bucket, không thay đổi timestamp gốc. Khi đổi origin, kiểm tra các điểm sát ranh giới để bảo đảm chúng thuộc đúng kỳ báo cáo.

### 9.4. Ngày, tuần và tháng

DATE_BIN hỗ trợ nhiều đơn vị interval, gồm nanosecond, microsecond, millisecond, second, minute, hour, day, week, month và year.

Ví dụ tổng năng lượng theo ngày:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 day', time) AS day_start,
    meter_id,
    SUM(energy_delta_kwh) AS energy_kwh
FROM energy_intervals
WHERE time >= now() - INTERVAL '30 days'
GROUP BY 1, meter_id
ORDER BY day_start, meter_id;
~~~

Tổng sản lượng theo tháng:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 month', time) AS month_start,
    line_id,
    SUM(units_produced) AS total_units
FROM production_events
WHERE time >= now() - INTERVAL '1 year'
GROUP BY 1, line_id
ORDER BY month_start, line_id;
~~~

Dùng interval tháng khi báo cáo theo tháng lịch; không thay bằng 30 ngày cố định. Nếu nghiệp vụ dùng ngày địa phương hoặc ca theo múi giờ, cần xác định origin theo UTC tương ứng và kiểm tra ranh giới lịch. Timestamp SQL của Core có độ phân giải nanosecond và không mang timezone offset trong kiểu timestamp; đừng trộn giờ địa phương với UTC mà không chuyển đổi rõ ràng.

## 10. Kết hợp nhiều aggregate trong cùng truy vấn

### 10.1. Sensor: count, avg, min và max

~~~sql
SELECT
    site,
    device,
    COUNT(*) AS sample_count,
    AVG(temperature_c) AS avg_temperature_c,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NOT NULL
GROUP BY site, device
ORDER BY site, device;
~~~

Một truy vấn cho biết số mẫu nhiệt độ hợp lệ, mức trung bình và khoảng cực trị của từng thiết bị. Điều kiện IS NOT NULL làm rõ rằng sample_count chỉ tính hàng có giá trị nhiệt độ.

### 10.2. API: số request và độ trễ

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
    service,
    COUNT(*) AS request_count,
    AVG(duration_ms) AS avg_latency_ms,
    MIN(duration_ms) AS min_latency_ms,
    MAX(duration_ms) AS max_latency_ms
FROM http_requests
WHERE
    time >= now() - INTERVAL '6 hours'
    AND duration_ms IS NOT NULL
GROUP BY 1, service
ORDER BY bucket_start, service;
~~~

Kết quả cho biết lưu lượng và độ trễ cơ bản theo service. AVG không mô tả tail latency; nếu cần p95/p99, phải dùng hàm percentile phù hợp hoặc truy vấn phân phối riêng. Không gọi MAX là p99.

### 10.3. Hệ thống: CPU theo host

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
    host,
    AVG(usage_system) AS avg_cpu_system,
    MAX(usage_system) AS peak_cpu_system,
    COUNT(*) AS sample_count
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND usage_system IS NOT NULL
GROUP BY 1, host
ORDER BY bucket_start, host;
~~~

Nếu một host có sample_count thấp hơn các host khác, so sánh AVG có thể thiếu công bằng do dữ liệu bị mất. Hãy hiển thị count và kiểm tra agent/collector trước khi kết luận host nhẹ tải.

### 10.4. Sự kiện: đếm lỗi theo service và mã lỗi

~~~sql
SELECT
    service,
    status_code,
    COUNT(*) AS error_events
FROM api_events
WHERE
    time >= now() - INTERVAL '1 hour'
    AND status_code >= 500
GROUP BY service, status_code
ORDER BY service, status_code;
~~~

Nếu status_code là tag/string, điều kiện phải so sánh theo kiểu dữ liệu thực tế, ví dụ status_code = '500'. Hãy xem schema bằng SHOW COLUMNS trước khi chọn phép so sánh.

## 11. NULL, kiểu số và ý nghĩa nghiệp vụ

### 11.1. NULL không phải số 0

NULL có nghĩa là không có giá trị được biết hoặc không áp dụng. Nó khác 0:

- temperature_c = 0 là một phép đo có giá trị.
- temperature_c = NULL là không có giá trị nhiệt độ trong hàng đó.
- energy_delta_kwh = 0 có thể là thiết bị đo được không tiêu thụ.
- energy_delta_kwh = NULL có thể là không có mẫu hoặc không đọc được.

Không thay NULL bằng 0 chỉ để dashboard không có khoảng trống. Làm vậy có thể kéo AVG xuống, làm SUM thay đổi và tạo ra tín hiệu giả.

### 11.2. Lọc NULL rõ ràng khi cần

~~~sql
SELECT
    AVG(temperature_c) AS avg_temperature_c,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NOT NULL;
~~~

Lọc trước khi tổng hợp giúp tập quan sát đầu vào được xác định rõ. Với COUNT trong tài liệu Core, hãy chú ý ghi chú về NULL ở mục COUNT và kiểm tra hành vi của phiên bản triển khai.

### 11.3. Ép kiểu có chủ đích

Nếu một cột numeric cần chuyển sang kiểu khác, dùng CAST hoặc cú pháp cast của SQL:

~~~sql
SELECT
    AVG(temperature_raw::DOUBLE) AS avg_temperature
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour';
~~~

Chỉ ép kiểu khi biết dữ liệu nguồn có thể chuyển đổi. Chuỗi không phải số hoặc giá trị vượt giới hạn kiểu đích có thể gây lỗi hoặc mất thông tin. Không ép tất cả số nguyên sang FLOAT nếu cần giữ chính xác các bộ đếm lớn; FLOAT/DOUBLE có giới hạn độ chính xác hữu hạn.

### 11.4. Đơn vị phải nhất quán trước khi cộng hoặc so sánh

Không cộng nhiệt độ Celsius với Fahrenheit, millisecond với microsecond hoặc byte với kilobyte mà chưa quy đổi. Cùng một cột nên có semantics và đơn vị nhất quán.

| Field | Phép tính thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| temperature_c | AVG, MIN, MAX | SUM nhiệt độ như đại lượng tiêu thụ |
| cpu_usage_pct | AVG, MIN, MAX | AVG không trọng số giữa các nhóm khi sample count khác |
| energy_delta_kwh | SUM | SUM counter tuyệt đối |
| request_count_delta | SUM | Đếm lại cùng event nhiều lần |
| duration_ms | AVG, MIN, MAX, COUNT | Dùng MAX thay p95 |
| event rows | COUNT(*) | Nhầm số hàng với số người dùng duy nhất |

## 12. Lỗi GROUP BY và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Lỗi cột không nằm trong GROUP BY | SELECT có tag không được nhóm hoặc aggregate | Thêm tag vào GROUP BY hoặc bỏ khỏi SELECT |
| Một dòng cho toàn bộ site thay vì từng device | Chỉ GROUP BY site | Thêm device nếu cần từng thiết bị |
| Quá nhiều dòng kết quả | GROUP BY tag có cardinality cao như request_id | Nhóm theo service/host/site phù hợp |
| Kết quả time bucket lệch | DATE_BIN mặc định neo theo epoch | Kiểm tra origin_timestamp |
| Đếm thiếu event | WHERE lọc nhầm field/tag hoặc time range | Kiểm tra schema và ranh giới thời gian |
| COUNT không như mong đợi | Chưa xác định cách xử lý NULL | Dùng điều kiện IS NOT NULL khi cần đếm hàng có giá trị |
| SUM quá lớn | Cộng counter tuyệt đối hoặc lặp point | Kiểm tra semantics field và duplicate |
| AVG toàn hệ thống lệch | Lấy trung bình các AVG nhóm không trọng số | Tính trên raw rows hoặc dùng sum/count có trọng số |
| MAX cao bất thường | Một spike hoặc giá trị lỗi | Kiểm tra raw points và nguồn phát |
| MIN bằng 0 ngoài dự kiến | NULL đã bị thay bằng 0 hoặc nguồn gửi giá trị 0 | Kiểm tra ingest và fill policy |
| Query chậm | Time range rộng, lọc muộn, group quá nhiều | Giới hạn thời gian và nhóm tối thiểu cần thiết |

## 13. Tối ưu truy vấn tổng hợp

### 13.1. Lọc theo thời gian trước

Luôn giới hạn time range phù hợp:

~~~sql
WHERE time >= now() - INTERVAL '24 hours'
  AND time < now()
~~~

Time range rõ giúp query chỉ đọc phạm vi cần thiết và tránh trộn dữ liệu lịch sử ngoài mục tiêu. Với báo cáo theo ngày/ca, ưu tiên timestamp bắt đầu và kết thúc rõ ràng thay vì range quá rộng rồi lọc ở ứng dụng.

### 13.2. Lọc theo measurement và tag

Chỉ truy vấn table cần thiết, lọc service/site/host/device nếu mục tiêu là một nhóm. Không group theo tất cả tag chỉ vì chúng tồn tại trong schema.

### 13.3. Chọn cột cần thiết

Không dùng SELECT * nếu chỉ cần ba aggregate. Chọn các biểu thức và tag cần thiết giúp kết quả gọn, giảm dữ liệu trả về và làm rõ mục đích truy vấn.

### 13.4. Chọn khoảng DATE_BIN vừa đủ

Bucket 1 giây trên 30 ngày có thể tạo số lượng lớn kết quả; bucket 1 giờ lại có thể che mất spike ngắn. Chọn interval theo độ phân giải chart và mục tiêu vận hành.

### 13.5. Đừng đánh đổi độ đúng lấy tốc độ hiển thị

- Dùng AVG cho mức điển hình, MAX để giữ peak.
- Dùng SUM cho delta/increment.
- Dùng COUNT để biết cỡ mẫu.
- Hiển thị sample_count cùng AVG/MAX nếu dữ liệu có thể thiếu.
- Giữ raw data phù hợp nếu cần điều tra sự kiện ngắn.

## 14. Bài thực hành có đáp án

**Bài 1 — Đếm số point.** Muốn đếm số hàng trong table sensor_readings trong một giờ, dùng hàm nào?

**Đáp án:** COUNT(*) với WHERE time >= now() - INTERVAL '1 hour'. Nếu muốn tách theo device, thêm device vào SELECT và GROUP BY device.

**Bài 2 — Đếm hàng có nhiệt độ.** Muốn đếm hàng có temperature_c không NULL thì viết thế nào?

**Đáp án:** Lọc temperature_c IS NOT NULL trong WHERE rồi dùng COUNT(*). Điều này làm rõ tập hàng được đếm.

**Bài 3 — Tổng năng lượng.** Các delta lần lượt là 0.4, 0.5, 0.3 kWh. SUM trả kết quả bao nhiêu?

**Đáp án:** 1.2 kWh. Đây là lượng tăng thêm nên cộng các delta có ý nghĩa.

**Bài 4 — Counter tuyệt đối.** Các số đọc meter là 100.2, 100.7, 101.0 kWh. Có nên SUM trực tiếp?

**Đáp án:** Không. Đây là số đọc tích lũy. Chênh lệch cuối và đầu là 0.8 kWh nếu không có reset/rollover; cần tính delta rồi tổng hợp.

**Bài 5 — AVG theo device.** Device A có 10 mẫu trung bình 100 ms; B có 100 mẫu trung bình 200 ms. Trung bình của toàn bộ 110 mẫu là bao nhiêu?

**Đáp án:** (10 × 100 + 100 × 200) / 110 ≈ 190.91 ms. Trung bình 150 ms của hai AVG không trọng số trả lời một câu hỏi khác.

**Bài 6 — Cực trị.** Muốn biết CPU thấp nhất và cao nhất mỗi host trong 5 phút, cần các hàm và nhóm nào?

**Đáp án:** MIN(cpu_usage), MAX(cpu_usage), DATE_BIN(INTERVAL '5 minutes', time), GROUP BY bucket và host.

**Bài 7 — GROUP BY sai.** SELECT site, device, AVG(temp) nhưng chỉ GROUP BY site. Lỗi nằm ở đâu?

**Đáp án:** device được SELECT độc lập nhưng không có trong GROUP BY và cũng không được aggregate. Thêm device vào GROUP BY hoặc bỏ nó khỏi SELECT.

**Bài 8 — Time bucket.** Muốn đếm request mỗi 15 phút theo service, dùng biểu thức thời gian nào?

**Đáp án:** DATE_BIN(INTERVAL '15 minutes', time) AS bucket_start, sau đó GROUP BY 1, service.

**Bài 9 — AVG hay MAX.** Cần xem CPU điển hình và spike trong mỗi bucket. Nên chọn gì?

**Đáp án:** Tính cả AVG và MAX. AVG mô tả mức trung bình của các mẫu; MAX giữ giá trị cao nhất, không thay thế percentile.

**Bài 10 — NULL.** Một hàng có temperature_c NULL. Có nên coi đó là 0 °C khi tính trung bình?

**Đáp án:** Không, trừ khi quy tắc nghiệp vụ xác nhận NULL có nghĩa là 0. Thông thường NULL biểu thị thiếu giá trị; lọc IS NOT NULL nếu muốn tính trên mẫu có nhiệt độ.

## 15. Checklist trước khi đưa truy vấn vào dashboard

| Hạng mục | Câu hỏi kiểm tra | Tiêu chí đạt |
| --- | --- | --- |
| Table | Đã chọn đúng measurement/table? | Đúng nguồn dữ liệu |
| Time range | Khoảng bắt đầu/kết thúc có rõ? | Không thiếu hoặc đếm trùng ranh giới |
| COUNT | Đang đếm hàng hay giá trị field? | Đơn vị đếm được ghi rõ |
| NULL | NULL được xử lý như thế nào? | Không tự hiểu NULL là 0 |
| SUM | Field là delta hay counter tuyệt đối? | Không cộng lặp counter |
| AVG | Mỗi mẫu có trọng số như nhau hay theo thời gian? | Đúng câu hỏi thống kê |
| MIN/MAX | Có cần timestamp của cực trị? | Nếu cần, dùng truy vấn selector phù hợp |
| GROUP BY | Mọi cột SELECT độc lập đã được nhóm? | Không lỗi grouping |
| DATE_BIN | Bucket và origin có đúng lịch? | Ranh giới thời gian đúng |
| Units | Các field cùng đơn vị? | Không cộng/so sánh sai đơn vị |
| Cardinality | Có group theo tag duy nhất từng event? | Số nhóm hợp lý |
| Validation | Đã đối chiếu vài raw rows? | Aggregate có thể giải thích |

## 16. Phạm vi phiên bản và ngôn ngữ truy vấn

Bài này sử dụng SQL của InfluxDB 3 Core:

- Measurement được truy vấn như table.
- Tags, fields và time xuất hiện dưới dạng các cột.
- SQL engine của Core dựa trên DataFusion và Arrow.
- AVG có bí danh MEAN trong tài liệu SQL Core.
- DATE_BIN() dùng để gom timestamp vào time bins.
- COUNT, SUM, AVG, MIN và MAX là các aggregate functions được tài liệu Core liệt kê.

Không nhầm với các thế hệ khác:

| Sản phẩm | Ngôn ngữ truy vấn chủ đạo | Lưu ý |
| --- | --- | --- |
| InfluxDB OSS 1.x | InfluxQL | Có cú pháp GROUP BY time() và các hàm MEAN/SUM/COUNT riêng |
| InfluxDB OSS 2.x | Flux | InfluxQL có thể dùng qua v1 compatibility API và DBRP mapping |
| InfluxDB 3 Core | SQL và InfluxQL | Ví dụ bài này dùng SQL native; không chạy Flux query như OSS 2.x |

Nếu chuyển truy vấn từ InfluxQL sang SQL, phải đổi cả cú pháp nhóm thời gian, tên hàm, cách tham chiếu field/tag và semantics của API. Không thay đơn giản MEAN thành AVG rồi giả định toàn bộ query đã tương thích.

## 17. Tài liệu chính thức để tra cứu

1. [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/) — cách dùng aggregate và GROUP BY.
2. [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/) — COUNT, AVG/MEAN, SUM, MIN và MAX.
3. [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/sql/group-by/) — nhóm theo tag, biểu thức và ordinal.
4. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — DATE_BIN và interval.
5. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — kiểu số, timestamp, string và Arrow.
6. [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/) — cú pháp truy vấn SQL và cách khám phá schema.

> **Nguyên tắc tổng hợp:** COUNT xác định số hàng/quan sát; SUM cộng lượng tăng thêm; AVG mô tả trung bình của tập mẫu; MIN và MAX giữ hai cực trị; GROUP BY xác định từng nhóm; DATE_BIN tạo các bucket thời gian. Trước khi tin vào kết quả, hãy kiểm tra time range, NULL, kiểu số, đơn vị và semantics của field.
