# Sai số số thực, ép kiểu và chuyển đổi đơn vị đo

> **Chương:** Tính đúng đắn dữ liệu  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Giữ đúng ý nghĩa số liệu từ lúc ghi vào InfluxDB đến khi truy vấn và hiển thị. Bài tập trung vào sai số biểu diễn số thực, lựa chọn integer/float, ép kiểu trong InfluxQL, Flux và SQL của InfluxDB 3, cùng chuyển đổi đơn vị cho metrics, cảm biến và sự kiện.

## 1. Vì sao một con số đúng cú pháp vẫn có thể sai?

Một cảm biến nhiệt độ gửi 23,7 °C, dashboard hiển thị 74,66 °F. Một API ghi độ trễ 1.250 ms, báo cáo muốn biểu diễn 1,25 giây. Một đồng hồ năng lượng gửi 1250 Wh nhưng dashboard lại gắn nhãn kWh. Các giá trị có thể đều là số hợp lệ, song nếu hệ thống nhầm đơn vị hoặc ép kiểu không đúng thì kết quả nghiệp vụ sai.

Có ba nhóm vấn đề cần tách riêng:

1. **Sai số biểu diễn số thực:** một số thập phân như 0,1 thường không có biểu diễn nhị phân hữu hạn. Phép tính trên float có thể tạo sai số rất nhỏ.
2. **Ép kiểu:** chuyển float sang integer có thể loại bỏ phần thập phân; chuyển DOUBLE sang FLOAT làm giảm độ chính xác; chuyển số lớn sang kiểu nhỏ hơn có thể mất dữ liệu hoặc vượt miền biểu diễn.
3. **Chuyển đổi đơn vị:** nhân/chia sai hệ số, nhầm đơn vị SI với đơn vị nhị phân hoặc chuyển đổi nhiều lần có thể làm sai giá trị dù kiểu dữ liệu hoàn toàn hợp lệ.

Trong InfluxDB, tính đúng đắn bắt đầu từ schema và line protocol. Sau đó query engine có thể ép kiểu, tính toán và đổi đơn vị. Nếu field được ghi sai kiểu hoặc sai đơn vị, một câu SQL đúng cú pháp không thể tự suy ra ý nghĩa thật của số liệu.

Sau bài học, người học có thể:

- Giải thích vì sao FLOAT/DOUBLE không biểu diễn chính xác mọi số thập phân.
- Chọn integer, unsigned integer hay float theo bản chất dữ liệu.
- Nhận biết hậu quả của chuyển đổi FLOAT32, DOUBLE, BIGINT và BIGINT UNSIGNED.
- Ép kiểu có chủ đích trong SQL, Flux và InfluxQL.
- Phân biệt cast với rounding và chuyển đổi đơn vị.
- Quy đổi nhiệt độ, thời gian, dung lượng, áp suất và năng lượng bằng hệ số đúng.
- Phát hiện lỗi do chia nguyên, overflow, truncation, unit mismatch và timestamp precision.
- Thiết kế tên field và quy ước đơn vị nhất quán giữa Telegraf, ứng dụng, InfluxDB và dashboard.
- Kiểm chứng dữ liệu bằng sai số cho phép, mẫu đối chiếu và các phép chuyển đổi ngược.

## 2. Số nguyên và số thực trong dữ liệu time-series

### 2.1. Chọn kiểu theo bản chất đại lượng

Không phải mọi số đều nên lưu dưới dạng float. Hãy xác định đại lượng là số đếm rời rạc, số đo liên tục hay một giá trị có đơn vị cố định.

| Đại lượng | Ví dụ | Kiểu thường phù hợp | Lý do |
| --- | --- | --- | --- |
| Số request | 1250 request | Integer | Đếm nguyên, không có nửa request |
| Số byte | 1048576 bytes | Integer/unsigned | Đơn vị cơ sở là số nguyên |
| Số lỗi trong khoảng | 3 errors | Integer | Số lượng rời rạc |
| Nhiệt độ | 23.7 °C | Float | Có phần thập phân |
| Độ trễ | 12.45 ms | Float hoặc integer theo đơn vị nhỏ | Phụ thuộc độ phân giải nguồn |
| Điện áp | 3.302 V | Float | Đại lượng đo liên tục |
| Năng lượng tăng thêm | 0.125 kWh | Float hoặc integer Wh | Chọn theo độ phân giải và quy ước |
| Tiền hoặc số dư chính xác | 12345 cents | Integer scaled | Tránh sai số nhị phân của số thập phân |

Kiểu lưu trữ phải đáp ứng miền giá trị và độ phân giải cần thiết. Đừng chọn float chỉ vì dữ liệu “trông giống số”; số đếm, ID hoặc số byte nguyên thường cần giữ chính xác từng đơn vị.

### 2.2. Line protocol diễn giải số như thế nào?

Line protocol dùng dấu hậu tố để phân biệt số nguyên:

~~~text
sensor_readings,device=s-17 temperature_c=23.7
system_metrics,host=node-01 request_count=1250i
system_metrics,host=node-01 bytes_sent=1048576u
~~~

Trong line protocol:

- Số không có hậu tố như `23.7` hoặc `1250` được phân tích là float.
- Hậu tố `i` biểu thị signed integer 64-bit.
- Hậu tố `u` biểu thị unsigned integer 64-bit trong các phiên bản hỗ trợ unsigned.
- Giá trị chuỗi phải đặt trong dấu ngoặc kép.
- Tag value luôn là chuỗi, kể cả khi nội dung trông giống số.

Ví dụ `request_count=1250` là float; `request_count=1250i` là integer. Hai cách viết không tương đương về kiểu. Với dữ liệu đếm, nên ghi hậu tố integer để tránh biến số đếm thành số thực không cần thiết.

InfluxDB OSS 1.x line protocol truyền thống hỗ trợ float, signed integer, string và boolean. OSS 2.x và InfluxDB 3 Core bổ sung unsigned integer trong line protocol. Hãy kiểm tra phiên bản đích trước khi gửi hậu tố `u`.

### 2.3. Tag số vẫn là chuỗi

Ví dụ:

~~~text
machine_metrics,device=m-01,plant_id=42 temperature_c=23.7
~~~

`plant_id=42` là tag value dạng chuỗi, không phải integer field. Không thể dùng tag như một đại lượng đo để tính SUM hoặc AVG. Nếu một giá trị cần dùng trong phép tính, ghi nó thành field với kiểu số phù hợp; giữ tag cho mục tiêu lọc, nhóm và nhận diện series.

### 2.4. Kiểm tra kiểu trước khi đổi schema

Nếu một field ban đầu được ghi là integer rồi ứng dụng bắt đầu gửi float, server có thể từ chối write hoặc phát sinh khác biệt theo engine/shard. Đừng đổi kiểu một field đang có dữ liệu chỉ bằng cách thay `125i` thành `125.5`.

Cách chuyển đổi an toàn thường là:
1. Xác định kiểu hiện tại và phiên bản InfluxDB.
2. Chọn kiểu đích và quy tắc chuyển đổi.
3. Ghi vào field mới có tên thể hiện schema/đơn vị mới, ví dụ `duration_ms_float` hoặc `energy_wh`.
4. Kiểm tra dữ liệu mới bằng query.
5. Chuyển consumer/dashboard sau khi đã đối chiếu.
6. Chỉ ngừng field cũ theo quy trình migration và retention phù hợp.

Ép kiểu trong query không viết lại dữ liệu gốc đã lưu.

## 3. Sai số biểu diễn số thực

### 3.1. Vì sao 0,1 không được lưu chính xác?

Máy tính thường biểu diễn số thực bằng chuẩn IEEE-754. Một số thập phân có biểu diễn nhị phân hữu hạn nếu mẫu số sau rút gọn chỉ gồm các thừa số 2. Những số như 0,5 hoặc 0,25 biểu diễn chính xác; 0,1 hoặc 0,2 thường có chuỗi bit lặp vô hạn và phải được làm tròn về giá trị gần nhất có thể lưu.

Do đó, phép tính:

~~~text
0.1 + 0.2
~~~

có thể cho kết quả hiển thị gần `0.30000000000000004` thay vì đúng chuỗi thập phân `0.3`. Sai khác nhỏ này không nhất thiết là lỗi InfluxDB; đó là đặc tính của số thực nhị phân.

### 3.2. FLOAT32 và FLOAT64 khác nhau thế nào?

| Kiểu | Độ rộng | Số chữ số có nghĩa gần đúng | Dùng khi |
| --- | ---: | ---: | --- |
| FLOAT / FLOAT32 | 32 bit | Khoảng 7 chữ số | Dữ liệu không cần độ chính xác cao |
| DOUBLE / FLOAT64 | 64 bit | Khoảng 15–16 chữ số | Phần lớn phép đo số thực và tính toán |
| BIGINT / INT64 | 64 bit | Số nguyên chính xác trong miền signed | Bộ đếm nguyên, giá trị scaled integer |
| BIGINT UNSIGNED / UINT64 | 64 bit | Số nguyên không âm trong miền unsigned | Bộ đếm không âm có thể vượt signed range |

Trong SQL của InfluxDB 3 Core, `FLOAT` là 32-bit và `DOUBLE` là 64-bit. Một chi tiết quan trọng: float field values được InfluxDB lưu nội bộ dưới dạng FLOAT64; khi ép sang SQL `FLOAT`, kết quả truy vấn bị thu hẹp xuống 32-bit và có thể mất độ chính xác. Đừng hiểu `FLOAT` trong SQL Core là bí danh của double precision như ở một số hệ quản trị khác.

### 3.3. Số chữ số có nghĩa không phải số chữ số sau dấu phẩy

Một số có thể lớn hoặc rất nhỏ nhưng vẫn chỉ có một số chữ số có nghĩa nhất định:

- `1234567.0` có bảy chữ số có nghĩa.
- `0.0001234567` cũng có bảy chữ số có nghĩa.
- `1234567890123456` có 16 chữ số có nghĩa.

FLOAT32 có khoảng 7 chữ số có nghĩa; DOUBLE có khoảng 15–16. Ép một giá trị có 12 chữ số có nghĩa sang FLOAT32 có thể làm mất các chữ số thấp hơn, ngay cả khi số chữ số sau dấu phẩy không nhiều.

### 3.4. Sai số tuyệt đối và sai số tương đối

- **Sai số tuyệt đối:** `|giá trị tính - giá trị tham chiếu|`.
- **Sai số tương đối:** sai số tuyệt đối chia cho độ lớn giá trị tham chiếu (khi giá trị tham chiếu khác 0).

Ví dụ cảm biến có giá trị tham chiếu 100.0 và query trả 100.0001:
- Sai số tuyệt đối là 0.0001.
- Sai số tương đối là 0.0001 / 100 = 0.000001, tương đương 0.0001%.

Cùng sai số tuyệt đối 0.0001 nhưng với giá trị tham chiếu 0.001 thì sai số tương đối lớn hơn nhiều. Khi xác định tolerance, phải xét cả độ lớn và độ chính xác cần thiết của thiết bị.

### 3.5. Sai số có thể tích lũy qua phép tính

Nếu cộng hàng triệu giá trị float, mỗi phép cộng có thể làm tròn kết quả trung gian. Tổng cuối cùng có thể khác một chút so với tổng toán học lý tưởng. Kết quả còn có thể phụ thuộc thứ tự cộng và cách engine thực thi song song.

Đối với metrics, sai số nhỏ thường chấp nhận được nếu nằm trong tolerance nghiệp vụ. Với số dư, tiền, số lượng vật tư hoặc bộ đếm cần chính xác tuyệt đối, nên lưu đơn vị nguyên nhỏ nhất hoặc dùng mô hình fixed-point thay vì dựa vào float.

## 4. Giữ chính xác số đếm và đại lượng cần tính chính xác

### 4.1. Dùng integer cho số đếm

Line protocol:

~~~text
api_metrics,service=checkout request_count=1250i,error_count=3i
~~~

Truy vấn SQL Core:

~~~sql
SELECT
    SUM(request_count) AS total_requests,
    SUM(error_count) AS total_errors
FROM api_metrics
WHERE time >= now() - INTERVAL '1 hour';
~~~

Các số đếm được lưu dưới dạng integer để tránh biểu diễn thành số thực. Trước khi dùng `SUM`, vẫn cần kiểm tra miền giá trị tổng để không vượt giới hạn kiểu integer.

### 4.2. Dùng scaled integer cho số thập phân cần chính xác

Nếu một giá trị cần độ chính xác tới 0,01 đơn vị, có thể lưu số nguyên theo đơn vị nhỏ nhất:

- 123,45 đơn vị lưu thành 12345 centi-units.
- 12,345 kWh có thể lưu thành 12345 Wh nếu độ phân giải nguồn là 1 Wh.
- 3,275 V có thể lưu thành 3275 mV nếu độ phân giải là 1 mV.

Tên field cần thể hiện đơn vị đang lưu, ví dụ `price_cents`, `energy_wh`, `voltage_mv`. Khi hiển thị, chia cho hệ số scale ở query hoặc tầng ứng dụng.

Ví dụ:

~~~sql
SELECT
    SUM(energy_wh)::DOUBLE / 1000.0 AS energy_kwh
FROM meter_samples
WHERE time >= now() - INTERVAL '24 hours';
~~~

Cách này giữ phép cộng ở đơn vị Wh nguyên, rồi đổi sang kWh khi đọc. Hãy chọn scale sao cho không vượt miền BIGINT và không tuyên bố độ chính xác cao hơn thiết bị thực tế cung cấp.

### 4.3. Giới hạn integer và unsigned

Signed 64-bit có miền từ -9.223.372.036.854.775.808 đến 9.223.372.036.854.775.807. Unsigned 64-bit có miền từ 0 đến 18.446.744.073.709.551.615.

Không ép một số unsigned lớn hơn signed maximum sang BIGINT có dấu mà không kiểm tra. Tương tự, tổng của nhiều giá trị hợp lệ riêng lẻ vẫn có thể vượt giới hạn của kiểu kết quả.

Khi xử lý byte counters, packet counters hoặc sequence numbers, kiểm tra:
- Giá trị lớn nhất mỗi point.
- Tốc độ tăng và thời gian tích lũy.
- Có thể reset hoặc rollover hay không.
- Kiểu kết quả của phép SUM.
- Cách hệ thống downstream đọc số unsigned.

## 5. Ép kiểu trong SQL của InfluxDB 3 Core

### 5.1. Hai cách viết CAST

SQL Core hỗ trợ hàm `CAST()` và cú pháp rút gọn `::`:

~~~sql
SELECT
    CAST(1234.5 AS BIGINT) AS integer_value,
    1234.5::BIGINT AS integer_value_short,
    CAST('1234.5' AS DOUBLE) AS double_value,
    '1234.5'::DOUBLE AS double_value_short;
~~~

Dùng `CAST(expression AS type)` khi muốn câu lệnh dễ đọc; dùng `expression::type` khi viết truy vấn ngắn. Cả hai biểu đạt thao tác ép kiểu trong query, không thay đổi kiểu đã lưu trên disk.

### 5.2. Chuyển integer sang DOUBLE

~~~sql
SELECT
    request_count,
    request_count::DOUBLE AS request_count_double
FROM api_metrics
WHERE time >= now() - INTERVAL '15 minutes';
~~~

Ép integer sang DOUBLE hữu ích khi cần chia để tạo tỷ lệ hoặc thực hiện phép tính thập phân. Tuy nhiên, DOUBLE chỉ biểu diễn chính xác mọi số nguyên tới 2^53; số nguyên lớn hơn có thể không còn phân biệt được từng đơn vị khi đổi sang double.

### 5.3. Chuyển DOUBLE sang FLOAT

~~~sql
SELECT
    voltage::DOUBLE AS voltage_double,
    voltage::FLOAT AS voltage_float
FROM sensor_readings
WHERE time >= now() - INTERVAL '10 minutes';
~~~

`FLOAT` trong SQL Core là 32-bit. Giá trị có hơn khoảng bảy chữ số có nghĩa có thể bị làm tròn khi cast. Chỉ dùng nếu downstream yêu cầu FLOAT32 hoặc chấp nhận độ chính xác thấp hơn; không cast mọi field sang FLOAT chỉ để đồng nhất kiểu.

### 5.4. Chuyển FLOAT/DOUBLE sang BIGINT sẽ cắt phần thập phân

~~~sql
SELECT
    12.99::BIGINT AS positive_truncated,
    (-12.99)::BIGINT AS negative_truncated;
~~~

Ép float sang integer trong SQL Core **truncate** phần thập phân, không làm tròn tới số nguyên gần nhất. Vì vậy 12,99 thành 12; -12,99 thành -12.

Nếu nghiệp vụ cần làm tròn, hãy dùng quy tắc rounding tường minh trước khi cast. Không dùng cast như một cách làm tròn.

### 5.5. Chuyển chuỗi số sang DOUBLE

~~~sql
SELECT
    CAST('23.75' AS DOUBLE) AS temperature_value,
    CAST('1.25E+3' AS DOUBLE) AS scientific_value;
~~~

Core hỗ trợ chuyển chuỗi biểu diễn số hợp lệ sang DOUBLE, bao gồm dạng scientific notation. Chuỗi không phải số như `'23,75 C'` không phải dữ liệu số sạch. Hãy chuẩn hóa đơn vị và dấu thập phân ở ingest; không trộn ký tự đơn vị vào field numeric.

### 5.6. Chuyển timestamp sang integer

Trong SQL Core, ép cột `time` sang BIGINT trả về Unix epoch tính theo nanosecond:

~~~sql
SELECT
    time,
    time::BIGINT AS epoch_nanoseconds
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 minute'
LIMIT 5;
~~~

Nếu cần biểu diễn epoch seconds:

~~~sql
SELECT
    time::BIGINT::DOUBLE / 1000000000.0 AS epoch_seconds
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 minute'
LIMIT 5;
~~~

Không nhầm epoch nanoseconds với milliseconds hoặc seconds. Một timestamp có số chữ số lớn không tự cho biết đơn vị; precision lúc ghi và kiểu dữ liệu cần được ghi rõ.

## 6. Ép kiểu trong Flux và InfluxQL

### 6.1. Flux: toFloat(), toInt() và toUInt()

Trong Flux của InfluxDB OSS 2.x, các hàm `toFloat()`, `toInt()` và `toUInt()` chuyển kiểu cột `_value`.

Ví dụ chuyển độ trễ sang float trước khi chia:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: r._value / 1000.0
    }))
~~~

`toInt()` và `toUInt()` cắt phần thập phân khi chuyển từ float. Ví dụ 12.99 thành 12; -12.99 thành -12 với `toInt()`. `toUInt()` chỉ phù hợp với dữ liệu không âm; không dùng để chuyển số âm sang unsigned.

Các hàm này thao tác với `_value`. Nếu cần đổi một cột khác, dùng `map()` và hàm chuyển đổi scalar phù hợp; kiểm tra schema đầu ra để chắc chắn không vô tình chuyển tag hoặc timestamp.

### 6.2. InfluxQL: cast số bằng ::

InfluxQL hỗ trợ cast numeric field giữa float và integer trong các phiên bản TSM:

~~~sql
SELECT "water_level"::float
FROM "h2o_feet"
WHERE time > now() - 1h;
~~~

~~~sql
SELECT "water_level"::integer
FROM "h2o_feet"
WHERE time > now() - 1h;
~~~

InfluxQL cast có phạm vi hẹp hơn SQL Core. Không giả định cú pháp SQL như `CAST(value AS DOUBLE)` có thể sao chép nguyên xi vào InfluxQL. Trong InfluxDB 3, InfluxQL cũng có contract cast riêng: numeric field có thể được cast sang numeric type khác; float sang integer/unsigned bị truncate, không rounding.

### 6.3. Cast không sửa kiểu dữ liệu đã ghi

Có ba lớp khác nhau:

- **Write-time type:** kiểu field được line protocol khai báo.
- **Query-time cast:** kiểu biểu thức trả về trong kết quả query.
- **Display formatting:** số chữ số dashboard hoặc client hiển thị.

Nếu query cast integer thành float, dữ liệu gốc vẫn là integer. Nếu dashboard hiển thị hai chữ số thập phân, điều đó không làm giá trị lưu trữ có độ chính xác hai chữ số. Giữ rõ sự khác nhau giữa kiểu ghi, kiểu tính toán và định dạng hiển thị.

## 7. Phép chia, overflow và thứ tự ép kiểu

### 7.1. Không dựa vào phép chia nguyên để tạo tỷ lệ

Khi tính tỷ lệ, cast sang DOUBLE trước phép chia và dùng literal thập phân:

~~~sql
SELECT
    request_errors::DOUBLE / request_total::DOUBLE AS error_ratio
FROM service_summary;
~~~

Ví dụ 1 chia 4 cần kết quả 0,25. Nếu biểu thức bị xử lý theo integer arithmetic, phần thập phân có thể bị mất. Ép kiểu rõ ràng giúp query thể hiện ý định tính tỷ lệ.

Có thể nhân 100 để tạo phần trăm:

~~~sql
SELECT
    100.0 * request_errors::DOUBLE /
    NULLIF(request_total::DOUBLE, 0.0) AS error_percent
FROM service_summary;
~~~

`NULLIF(..., 0)` tránh chia cho zero. Kết quả NULL khi mẫu số bằng 0 là phù hợp hơn việc tạo một tỷ lệ vô nghĩa.

### 7.2. Cast trước khi nhân nếu phép nhân integer có thể overflow

Giả sử `bytes_sent` là BIGINT và cần đổi sang bit:

~~~sql
SELECT
    bytes_sent::DOUBLE * 8.0 AS bits_sent
FROM network_metrics;
~~~

Cast toán hạng trước phép nhân để biểu thức được tính trên DOUBLE. Nếu thực hiện phép nhân trên integer trước rồi mới cast, giá trị trung gian có thể vượt giới hạn integer.

Tuy vậy, DOUBLE không còn biểu diễn chính xác mọi integer lớn hơn 2^53. Nếu cần chính xác tuyệt đối, giữ phép tính integer trong miền an toàn hoặc chia/scale theo một thiết kế integer có kiểm soát; không xem DOUBLE là cách giải quyết mọi overflow.

### 7.3. Tổng hợp có thể làm sai lệch nếu đổi kiểu quá sớm

Nếu một field là số đếm nguyên, giữ integer qua bước SUM khi kiểu kết quả còn đủ miền. Chỉ chuyển sang DOUBLE khi cần tỷ lệ hoặc phép tính thập phân.

Nếu cast từng point từ DOUBLE sang BIGINT trước khi SUM, phần thập phân bị cắt ở từng point. Ví dụ ba point 0,9 + 0,9 + 0,9:
- SUM raw float = 2,7.
- Cast từng point sang integer rồi SUM = 0 + 0 + 0 = 0.
- SUM trước rồi mới cast = 2.

Ba kết quả trả lời ba cách xử lý khác nhau. Chọn thứ tự phép tính theo nghiệp vụ, không theo sự tiện tay của cú pháp.

## 8. Chuyển đổi đơn vị đo: chuẩn hóa trước khi so sánh

### 8.1. Mỗi field phải có đơn vị rõ ràng

Đặt tên field có hậu tố đơn vị hoặc ghi metadata schema bên ngoài:

| Tên field | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `temperature_c` | °C | Nhiệt độ Celsius |
| `temperature_f` | °F | Nhiệt độ Fahrenheit |
| `duration_ms` | ms | Độ trễ millisecond |
| `duration_s` | s | Độ trễ second |
| `bytes_sent` | byte | Dung lượng byte |
| `memory_mib` | MiB | Dung lượng theo 2^20 byte |
| `pressure_kpa` | kPa | Áp suất kilopascal |
| `energy_wh` | Wh | Năng lượng watt-hour |
| `energy_kwh` | kWh | Năng lượng kilowatt-hour |
| `voltage_mv` | mV | Điện áp millivolt |

Không ghi cùng một field lúc là milliseconds, lúc là seconds. Cùng tên field phải có một ý nghĩa và một đơn vị nhất quán. Nếu cần đổi đơn vị lưu trữ, tạo field mới hoặc migration rõ ràng.

### 8.2. Chọn canonical unit

Trong hệ thống nhiều nguồn, chọn một đơn vị chuẩn cho từng đại lượng, ví dụ:
- Nhiệt độ: °C.
- Thời gian xử lý: ms hoặc ns tùy độ phân giải.
- Dung lượng: byte.
- Áp suất: Pa hoặc kPa.
- Năng lượng: Wh hoặc J theo quy ước nghiệp vụ.

Chuẩn hóa ở một ranh giới có trách nhiệm, thường là collector/ingestion hoặc lớp query dùng chung. Đừng để mỗi dashboard tự quy đổi theo công thức riêng; điều đó tạo ra nhiều cách hiểu cho cùng một field.

### 8.3. Quy đổi thời gian

| Từ | Sang | Công thức |
| --- | --- | --- |
| Millisecond | Second | ms / 1.000 |
| Microsecond | Second | µs / 1.000.000 |
| Nanosecond | Second | ns / 1.000.000.000 |
| Second | Millisecond | s × 1.000 |
| Minute | Second | min × 60 |
| Hour | Second | h × 3.600 |

Ví dụ SQL Core:

~~~sql
SELECT
    duration_ms::DOUBLE / 1000.0 AS duration_s,
    duration_ms::DOUBLE AS duration_ms_original
FROM http_requests
WHERE time >= now() - INTERVAL '15 minutes';
~~~

Nếu nguồn ghi duration theo microsecond, chia cho 1.000.000 thay vì 1.000. Đừng suy ra đơn vị chỉ từ tên cột; xác minh hợp đồng dữ liệu của producer.

### 8.4. Quy đổi nhiệt độ

Đổi Celsius sang Fahrenheit:

\[
°F = (°C \times 9/5) + 32
\]

Đổi Celsius sang Kelvin:

\[
K = °C + 273.15
\]

SQL Core:

~~~sql
SELECT
    temperature_c,
    temperature_c::DOUBLE * 9.0 / 5.0 + 32.0 AS temperature_f,
    temperature_c::DOUBLE + 273.15 AS temperature_k
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour';
~~~

Không đổi Celsius sang Fahrenheit chỉ bằng phép nhân 9/5; cần cộng 32. Không dùng công thức chuyển đổi nhiệt độ như một phép đổi tỷ lệ đơn giản vì Celsius và Fahrenheit có offset.

### 8.5. Quy đổi áp suất

| Từ | Sang | Hệ số |
| --- | --- | ---: |
| kPa | Pa | × 1.000 |
| bar | Pa | × 100.000 |
| hPa | Pa | × 100 |
| psi | Pa | × 6.894,757293 |

Ví dụ:

~~~sql
SELECT
    pressure_kpa,
    pressure_kpa::DOUBLE * 1000.0 AS pressure_pa
FROM pressure_sensors;
~~~

Với psi, dùng hệ số chuyển đổi phù hợp với độ chính xác của cảm biến và tiêu chuẩn hệ thống. Không ghi `pressure` mà không có đơn vị nếu nhiều nguồn có thể gửi các đơn vị khác nhau.

### 8.6. Quy đổi dung lượng

Phân biệt hệ thập phân và nhị phân:

| Đơn vị | Số byte |
| --- | ---: |
| kB | 1.000 |
| MB | 1.000.000 |
| GB | 1.000.000.000 |
| KiB | 1.024 |
| MiB | 1.048.576 |
| GiB | 1.073.741.824 |

Đổi byte sang MiB:

~~~sql
SELECT
    bytes_sent::DOUBLE / 1048576.0 AS mebibytes_sent
FROM network_metrics;
~~~

Không dùng hệ số 1.000.000 nếu dashboard gắn nhãn MiB. MB và MiB khác nhau; tên nhãn phải khớp hệ số đã dùng.

### 8.7. Quy đổi năng lượng

| Từ | Sang | Công thức |
| --- | --- | --- |
| Wh | kWh | Wh / 1.000 |
| kWh | Wh | kWh × 1.000 |
| J | Wh | J / 3.600 |
| kWh | J | kWh × 3.600.000 |

SQL Core:

~~~sql
SELECT
    energy_wh::DOUBLE / 1000.0 AS energy_kwh
FROM energy_intervals;
~~~

Phải phân biệt năng lượng (Wh/kWh) với công suất (W/kW). Công suất là tốc độ truyền năng lượng; không đổi W sang kWh bằng một hệ số cố định nếu chưa biết khoảng thời gian. Với công suất trung bình P (kW) duy trì trong t giờ, năng lượng là P × t (kWh).

## 9. Tránh nhầm đơn vị timestamp và precision khi ghi

Timestamp trong line protocol là Unix epoch theo precision được khai báo. Mặc định thường là nanosecond. Một số nguyên timestamp có thể biểu diễn cùng một thời điểm theo các đơn vị khác nhau:

| Precision | Giá trị minh họa cho cùng thời điểm 2026-12-07T08:00:00Z |
| --- | ---: |
| Seconds | 1796630400 |
| Milliseconds | 1796630400000 |
| Microseconds | 1796630400000000 |
| Nanoseconds | 1796630400000000000 |

Nếu gửi timestamp millisecond nhưng khai báo nanosecond, điểm sẽ rơi vào thời điểm sai rất xa. Đây không phải sai số float; đây là sai đơn vị timestamp.

Khi ghi qua HTTP API, khai báo precision đúng với payload. Không ép timestamp nanosecond sang DOUBLE để làm phép tính nếu cần giữ chính xác từng nanosecond; DOUBLE không thể phân biệt mọi integer ở miền lớn này. Dùng integer 64-bit để giữ epoch nanosecond và chỉ đổi sang giây dạng DOUBLE khi mục tiêu là hiển thị/xấp xỉ.

## 10. Quy đổi trong Flux và InfluxQL

### 10.1. Flux: đổi duration_ms sang seconds

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: r._value / 1000.0
    }))
~~~

Pipeline giữ nguyên timestamp và tags, chỉ thay `_value` bằng giá trị giây. Đặt tên field gốc và đơn vị trong query/dashboard để người đọc không nhầm kết quả mới với milliseconds.

### 10.2. InfluxQL: chuyển đổi field số trong SELECT

Ví dụ tính duration theo giây:

~~~sql
SELECT "duration_ms" / 1000.0 AS "duration_s"
FROM "http_requests"
WHERE time > now() - 1h;
~~~

InfluxQL hỗ trợ toán tử số học trên field numeric. Với cast, dùng cú pháp InfluxQL như `"field"::float` hoặc `"field"::integer` khi cần chỉ định kiểu số. Đừng dùng cú pháp SQL Core `CAST(... AS DOUBLE)` trong một truy vấn InfluxQL.

### 10.3. SQL Core: biểu thức có alias đơn vị

~~~sql
SELECT
    time,
    duration_ms::DOUBLE / 1000.0 AS duration_s,
    bytes_sent::DOUBLE / 1048576.0 AS mebibytes_sent,
    temperature_c::DOUBLE * 9.0 / 5.0 + 32.0 AS temperature_f
FROM http_sensor_metrics
WHERE time >= now() - INTERVAL '1 hour';
~~~

Alias mô tả đơn vị đầu ra. Điều này giúp downstream không nhầm một cột đã quy đổi với field gốc.

## 11. Rounding, formatting và tolerance

### 11.1. Rounding chỉ ở ranh giới cần thiết

Có thể cần làm tròn để hiển thị 23,74 °C thành 23,7 °C hoặc báo cáo năng lượng tới 2 chữ số thập phân. Nhưng không nên làm tròn từng mẫu quá sớm nếu các bước sau cần độ chính xác cao hơn.

Ví dụ ba giá trị 0,146; 0,146; 0,146:
- Làm tròn từng mẫu một chữ số: 0,1 + 0,1 + 0,1 = 0,3.
- Cộng trước rồi làm tròn: 0,438 làm tròn một chữ số = 0,4.

Kết quả khác nhau vì thứ tự rounding. Chọn chính sách rounding ở cấp nghiệp vụ và áp dụng nhất quán. Giữ raw value nếu cần điều tra hoặc tính toán lại.

### 11.2. Không so sánh float bằng dấu bằng tuyệt đối

Khi xác minh một phép tính số thực, nên dùng tolerance:

~~~sql
SELECT
    ABS(measured_value - expected_value) <= 0.0001 AS within_tolerance
FROM validation_samples;
~~~

Ngưỡng 0,0001 chỉ là ví dụ. Tolerance phải dựa trên:
- Độ chính xác của thiết bị.
- Đơn vị và miền giá trị.
- Sai số cho phép trong nghiệp vụ.
- Sai số do chuyển đổi và thuật toán.
- Yêu cầu báo cáo hoặc SLO.

Nếu so sánh gần 0, cần dùng tolerance tuyệt đối; nếu so sánh giá trị rất lớn, có thể cần thêm tolerance tương đối.

### 11.3. Giữ raw value và derived value tách biệt

Nếu cần lưu cả giá trị nguồn và giá trị quy đổi, đặt field riêng:
- `temperature_c` — giá trị chuẩn.
- `temperature_f` — giá trị quy đổi.
- `duration_ms` — giá trị nguồn.
- `duration_s` — giá trị quy đổi.

Không ghi đè dữ liệu nguồn bằng một con số đã quy đổi mà không thay tên field hoặc version schema. Việc lưu cả hai chỉ nên làm khi có lý do sử dụng rõ ràng; nếu không, giữ một canonical field và tính ở query để tránh dữ liệu trùng lặp không đồng bộ.

## 12. Kiểm soát tính đúng đắn ở ranh giới ingest

### 12.1. Hợp đồng dữ liệu cho mỗi field

Với từng field, tài liệu hóa:

| Thuộc tính | Ví dụ |
| --- | --- |
| Tên | `temperature_c` |
| Kiểu | float64 |
| Đơn vị | degree Celsius |
| Miền hợp lệ | -40 đến 125 |
| Độ phân giải nguồn | 0,1 °C |
| Tần suất | 10 giây |
| Quy tắc missing | Không ghi point nếu cảm biến không có mẫu |
| Quy tắc conversion | Chỉ đổi sang °F ở presentation |

Hợp đồng này giúp producer, Telegraf, InfluxDB, query và dashboard dùng cùng một định nghĩa.

### 12.2. Kiểm tra dữ liệu trước khi write

Ở collector hoặc ứng dụng:
- Xác minh kiểu số parse được.
- Kiểm tra giá trị nằm trong miền vật lý hợp lý.
- Kiểm tra đơn vị nguồn đã được xác định.
- Không đổi chuỗi có ký hiệu đơn vị thành số bằng cách cắt chuỗi tùy tiện.
- Phát hiện NaN hoặc Infinity nếu downstream không hỗ trợ/không chấp nhận.
- Ghi log hoặc metric riêng khi conversion thất bại.

Không tự thay dữ liệu lỗi bằng 0. Giữ missing/invalid state rõ ràng để không làm méo thống kê.

### 12.3. Đổi kiểu field cần migration có chủ đích

InfluxDB OSS 1.x/2.x TSM có quy tắc field type theo shard; một field thường không thể tùy tiện nhận nhiều kiểu trong cùng shard. InfluxDB 3 có SQL/Arrow type model riêng và cần kiểm tra schema bằng `SHOW COLUMNS` hoặc tài liệu phiên bản đang chạy.

Khi thay đổi từ integer sang float, hoặc đổi đơn vị từ ms sang s:
1. Tạo field mới hoặc measurement/table version mới.
2. Ghi dữ liệu mới với kiểu và đơn vị đã chốt.
3. Đối chiếu cùng một time range giữa field cũ và field mới.
4. Chuyển dashboard/alert/consumer.
5. Lưu lại mapping migration và mốc chuyển đổi.

Cast trong SELECT không phải migration và không thay đổi lịch sử.

## 13. Ma trận khác biệt theo thế hệ InfluxDB

| Sản phẩm | Kiểu ghi số | Ép kiểu truy vấn | Lưu ý |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | Float mặc định, signed integer với hậu tố `i` | InfluxQL cast số giữa float và integer | Field type có ràng buộc theo shard; unsigned không phải kiểu line protocol truyền thống |
| InfluxDB OSS 2.x | Float, signed integer `i`, unsigned integer `u` | Flux `toFloat()`, `toInt()`, `toUInt()`; InfluxQL qua API tương thích v1 có cast riêng | Flux conversion sang integer truncate phần thập phân |
| InfluxDB 3 Core | Float64 mặc định, integer `i`, unsigned `u`, string, boolean | SQL `CAST`/`::`; InfluxQL có contract cast riêng | SQL FLOAT là 32-bit; DOUBLE là 64-bit; cast float sang integer truncate |

Đừng trộn cú pháp giữa các query language:
- SQL Core dùng `CAST(value AS DOUBLE)` hoặc `value::DOUBLE`.
- Flux dùng `toFloat()` cho cột `_value`.
- InfluxQL dùng `field::float` hoặc `field::integer` trong SELECT.
- Line protocol dùng hậu tố `i` và `u` ở write-time.

Trước khi chuyển query giữa các thế hệ, kiểm tra kiểu lưu trữ, kiểu trả về và quy tắc cast của endpoint cụ thể.

## 14. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Số đếm hiển thị có phần thập phân | Producer ghi số không có hậu tố `i` | Ghi integer đúng kiểu ở line protocol |
| Giá trị lớn mất vài chữ số cuối | Cast BIGINT sang DOUBLE vượt 2^53 | Giữ integer hoặc scaled integer |
| 23.7 °C đổi thành Fahrenheit sai | Thiếu cộng 32 hoặc nhầm hệ số | Dùng (C × 9/5) + 32 |
| 1250 ms thành 1250 s | Thiếu chia 1000 | Chuẩn hóa đơn vị và alias |
| MiB hiển thị thấp hơn dự kiến | Dùng 1.000.000 thay vì 1.048.576 | Phân biệt MB và MiB |
| Float sang integer mất phần lẻ | Cast truncate chứ không round | Dùng rounding tường minh trước cast nếu nghiệp vụ cần |
| Giá trị sau query khác dữ liệu nguồn | Query cast hoặc conversion | Đối chiếu raw field và biểu thức |
| Write bị type conflict | Cùng field nhận kiểu khác nhau | Dùng field mới và migration |
| Tỷ lệ luôn bằng 0 | Phép chia integer | Cast sang DOUBLE trước phép chia |
| Tổng counter quá lớn | SUM counter tuyệt đối hoặc overflow | Tính delta, kiểm tra miền kiểu |
| Timestamp lệch nhiều năm | Nhầm ns, µs, ms hoặc s | Kiểm tra precision của write API |
| Dashboard có số khác nhau giữa panel | Mỗi panel tự quy đổi khác nhau | Dùng canonical unit và query chung |

## 15. Bài thực hành có đáp án

**Bài 1 — Chọn kiểu ghi.** Một collector gửi 1.250 request trong một phút. Line protocol nên ghi `request_count=1250` hay `request_count=1250i`?

**Đáp án:** `request_count=1250i` nếu đây là số đếm nguyên. Không có hậu tố `i`, giá trị số mặc định được phân tích thành float.

**Bài 2 — FLOAT hay DOUBLE.** Một field cần khoảng 12 chữ số có nghĩa. Trong SQL Core nên cast sang FLOAT hay DOUBLE?

**Đáp án:** DOUBLE 64-bit có khoảng 15–16 chữ số có nghĩa. FLOAT 32-bit chỉ khoảng 7 chữ số và có thể mất độ chính xác.

**Bài 3 — Cast không rounding.** SQL Core cast 12.99 sang BIGINT trả về gì?

**Đáp án:** 12. Cast truncate phần thập phân, không làm tròn lên 13.

**Bài 4 — Chuyển độ trễ.** Một request mất 1.250 ms. Giá trị theo giây là bao nhiêu?

**Đáp án:** 1.250 / 1.000 = 1,25 giây.

**Bài 5 — Celsius sang Fahrenheit.** Nhiệt độ 20 °C tương ứng bao nhiêu °F?

**Đáp án:** (20 × 9/5) + 32 = 68 °F.

**Bài 6 — Byte sang MiB.** 10.485.760 byte bằng bao nhiêu MiB?

**Đáp án:** 10.485.760 / 1.048.576 = 10 MiB. Nếu chia 1.000.000 thì đó là MB theo hệ thập phân, không phải MiB.

**Bài 7 — Tỷ lệ lỗi.** Có 3 lỗi trên 200 request. Vì sao nên cast sang DOUBLE trước khi chia?

**Đáp án:** Để bảo đảm phép tính trả tỷ lệ thập phân 0,015 thay vì bị xử lý theo integer arithmetic. Dùng 3.0 / 200.0 hoặc cast hai toán hạng.

**Bài 8 — Tổng số tiền.** Cần lưu số tiền chính xác tới cent. Nên lưu 12.34 dưới dạng float hay 1234 cents integer?

**Đáp án:** Scaled integer 1234 cents thường phù hợp hơn nếu miền giá trị nằm trong giới hạn integer. Chỉ chia 100 ở lớp trình bày.

**Bài 9 — Timestamp.** Một timestamp có giá trị 1.796.630.400.000 được gửi như nanosecond trong khi thực tế là millisecond. Vấn đề là gì?

**Đáp án:** Khai báo precision sai. Giá trị millisecond bị diễn giải như nanosecond nên thời điểm lệch rất xa; phải khai báo precision ms khi ghi.

**Bài 10 — Sai số float.** Vì sao không nên kiểm tra actual = expected tuyệt đối sau một chuỗi phép tính float?

**Đáp án:** Biểu diễn nhị phân và phép tính có thể tạo sai số rất nhỏ. Dùng tolerance tuyệt đối/tương đối phù hợp với độ chính xác cảm biến và yêu cầu nghiệp vụ.

## 16. Checklist trước khi ghi hoặc quy đổi số liệu

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Semantics | Field là count, gauge, delta hay counter? | Chọn kiểu và phép tính đúng |
| Type at write | Float, integer hay unsigned? | Line protocol đúng hậu tố |
| Precision | Cần bao nhiêu chữ số có nghĩa? | Không cast FLOAT32 quá sớm |
| Range | Giá trị và tổng có vượt miền kiểu? | Không overflow |
| Cast | Cast đang truncate hay làm tròn? | Quy tắc được ghi rõ |
| Arithmetic | Phép chia có cần kết quả thập phân? | Cast sang DOUBLE khi cần |
| Unit | Field có đơn vị và suffix rõ? | Producer/consumer thống nhất |
| Conversion | Hệ số và offset có đúng? | Kiểm tra bằng ví dụ tính tay |
| Timestamp | Precision ns/us/ms/s có khớp? | Điểm nằm đúng thời gian |
| Tolerance | Sai số cho phép là bao nhiêu? | Có ngưỡng kiểm chứng |
| Migration | Đổi kiểu/đơn vị có field mới? | Không làm mơ hồ dữ liệu lịch sử |
| Validation | Đã đối chiếu raw và converted values? | Có thể tái hiện kết quả |

## 17. Tài liệu chính thức để tra cứu

1. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — BIGINT, BIGINT UNSIGNED, FLOAT32, DOUBLE/FLOAT64 và độ chính xác.
2. [InfluxDB 3 Core — Cast values to different data types](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/) — CAST, cú pháp `::`, truncation và chuyển đổi numeric.
3. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — float, integer `i`, unsigned `u` và timestamp precision.
4. [InfluxDB OSS 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — kiểu field và hậu tố numeric.
5. [Flux — toFloat()](https://docs.influxdata.com/flux/v0/stdlib/universe/tofloat/) — chuyển `_value` sang float.
6. [Flux — toInt()](https://docs.influxdata.com/flux/v0/stdlib/universe/toint/) — chuyển `_value` sang integer và hành vi truncate.
7. [Flux — toUInt()](https://docs.influxdata.com/flux/v0/stdlib/universe/touint/) — chuyển `_value` sang unsigned integer.
8. [InfluxDB OSS 1.x — InfluxQL data types and cast operations](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — cú pháp cast numeric trong InfluxQL.
9. [InfluxDB 3 Core — InfluxQL SELECT and casting](https://docs.influxdata.com/influxdb3/core/reference/influxql/select/) — cast số và hành vi truncate trong InfluxQL Core.
10. [InfluxDB 3 Core — SQL arithmetic operators](https://docs.influxdata.com/influxdb3/core/reference/sql/operators/arithmetic/) — phép cộng, trừ, nhân, chia và modulo.

> **Nguyên tắc tính đúng:** giữ đúng kiểu từ lúc ingest; chỉ cast khi có mục tiêu; không nhầm truncate với rounding; quy đổi theo đơn vị có tên rõ ràng; giữ timestamp đúng precision; và kiểm tra float bằng tolerance thay vì đòi hỏi bằng tuyệt đối. Một giá trị chỉ có ý nghĩa khi kiểu, đơn vị, độ chính xác và thời điểm của nó đều được xác định.
