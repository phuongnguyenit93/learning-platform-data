# Chuyển Flux sang SQL hoặc InfluxQL theo ý nghĩa phép tính

> **Chương:** Di chuyển phiên bản  
> **Phạm vi:** Chuyển truy vấn Flux đang dùng với InfluxDB 1.8+/2.x sang SQL hoặc InfluxQL khi thay đổi nền tảng, nâng cấp hoặc chuẩn hóa cách truy vấn. Bài tập trung vào việc giữ đúng ngữ nghĩa của phép tính trên chuỗi thời gian: tập dữ liệu đầu vào, nhóm, cửa sổ thời gian, selector, pivot, phép tính giữa các mẫu và cách xử lý dữ liệu thiếu.
>
> **Kết quả cần đạt:** Phân tích được Flux pipeline thành các bước xử lý; chọn SQL hay InfluxQL theo phiên bản đích; chuyển được các phép lọc, aggregateWindow, group, pivot, first/last, difference, derivative và fill; nhận diện chỗ không có tương đương một-một; và kiểm chứng kết quả bằng bộ dữ liệu chuẩn trước khi chuyển query production.

## 1. Xác định ngôn ngữ theo phiên bản trước khi chuyển query

Không thể chọn SQL hoặc InfluxQL chỉ dựa vào việc câu truy vấn cũ viết bằng Flux. Trước tiên phải xác định phiên bản, edition và API mà ứng dụng sẽ gọi.

| Sản phẩm | Flux | InfluxQL | SQL |
| --- | --- | --- | --- |
| InfluxDB OSS/Enterprise 1.x | Từ v1.8; phải bật Flux endpoint. Flux của v1.8 là read-only | Ngôn ngữ truy vấn chính của v1 | Không phải query engine native |
| InfluxDB OSS 2.x | Được hỗ trợ; Flux là ngôn ngữ truy vấn chủ đạo của thế hệ này | Có đường tương thích InfluxQL cho workload cũ | Không phải query engine native |
| InfluxDB 3 Core | Không được hỗ trợ chính thức | Có, nhưng một số tính năng đang được tái triển khai | Ngôn ngữ truy vấn chính |
| InfluxDB 3 Enterprise và các sản phẩm InfluxDB 3 | Không được hỗ trợ chính thức | Có, nhưng cần kiểm tra feature support theo sản phẩm/version | Ngôn ngữ truy vấn chính |

Flux được InfluxData duy trì ở chế độ maintenance: tiếp tục hỗ trợ cho InfluxDB 1.x và 2.x, nhưng không phát triển tính năng mới như trước. Flux không được hỗ trợ chính thức trên các sản phẩm InfluxDB 3. Nếu chuyển sang v3, cần viết lại Flux queries và Flux tasks bằng SQL, InfluxQL hoặc công cụ xử lý phù hợp.

### 1.1. Khi nào chọn SQL?

Ưu tiên SQL khi đích là InfluxDB 3 và phép tính cần:
- Kết hợp dữ liệu từ nhiều bảng bằng JOIN.
- So sánh các dòng theo thứ tự thời gian bằng LAG/LEAD.
- Dùng window functions, PARTITION BY và frame.
- Tính toán theo biểu thức SQL quen thuộc, CASE, CAST hoặc subquery.
- Dùng DATE_BIN, DATE_BIN_GAPFILL, INTERPOLATE hoặc LOCF cho chuỗi thời gian.
- Kết hợp truy vấn time-series với các phép phân tích quan hệ.

SQL là lựa chọn mặc định nên đánh giá trước khi viết mới trên InfluxDB 3. Tuy nhiên, vẫn phải xác nhận các hàm và giới hạn của SQL engine ở version đích.

### 1.2. Khi nào chọn InfluxQL?

InfluxQL phù hợp khi:
- Query cũ đã dùng SELECT/FROM/WHERE/GROUP BY time.
- Phép tính chủ yếu là lọc theo time/tag, aggregate hoặc selector.
- Muốn giữ cú pháp quen thuộc khi chuyển workload InfluxDB v1.
- Không cần join quan hệ phức tạp hoặc window analytics nâng cao.

InfluxQL trên InfluxDB 3 đang được tái kiến trúc để chạy trên storage engine mới. Không giả định mọi metaquery, function hay clause của InfluxDB 1.x đều có mặt trong v3. Kiểm tra feature-support của đúng sản phẩm trước khi chốt.

### 1.3. Khi nào giữ Flux?

Nếu vẫn chạy InfluxDB 1.8 hoặc 2.x và chưa có kế hoạch chuyển sang v3, có thể tiếp tục chạy Flux hiện tại trong giai đoạn chuyển tiếp. Không cần viết lại chỉ vì Flux đang ở maintenance mode.

Dù vậy, nên:
- Lập inventory các query và task đang dùng Flux.
- Đo mức độ phụ thuộc vào function/package riêng.
- Tách logic nghiệp vụ khỏi chuỗi pipeline khi có thể.
- Ưu tiên SQL/InfluxQL cho query mới nếu roadmap là InfluxDB 3.
- Không xem Flux còn chạy được trên một môi trường Cloud Serverless là bằng chứng nó được hỗ trợ chính thức trên InfluxDB 3.

---

## 2. Dịch ngữ nghĩa, không thay tên hàm

Một Flux query là pipeline xử lý stream of tables. SQL chủ yếu biểu diễn phép chiếu, lọc, nhóm, tổng hợp và phân tích trên tập dòng. InfluxQL biểu diễn truy vấn time-series theo measurement, tag, field và time window.

Vì mô hình khác nhau, cùng một câu lệnh có thể tạo kết quả khác nếu không xác định rõ:
- Một dòng kết quả đại diện cho một point, một series hay một time bucket?
- Các tag nào tạo nhóm độc lập?
- Mốc thời gian đầu ra là đầu hay cuối cửa sổ?
- Cửa sổ được căn theo epoch, offset hay timezone?
- Bucket không có point trả về null, không có dòng hay được nội suy?
- first/last được chọn theo thời gian hay theo giá trị lớn/nhỏ?
- Difference là chênh lệch với mẫu trước hay với mẫu đúng một khoảng thời gian trước?
- Counter reset được xử lý thế nào?
- Có cần giữ thứ tự dữ liệu không?

### 2.1. Mô hình dữ liệu dùng trong ví dụ

Giả sử dữ liệu sensor có measurement/table sensors, tag site, sensor_id, và các field temperature, humidity, energy_total.

Một số dòng minh họa:

| time | site | sensor_id | temperature | humidity | energy_total |
| --- | --- | --- | ---: | ---: | ---: |
| 10:00:00Z | factory-a | s-01 | 25.0 | 60 | 1200 |
| 10:01:00Z | factory-a | s-01 | 25.5 | 61 | 1204 |
| 10:02:00Z | factory-a | s-01 | 26.0 | 60 | 1209 |
| 10:00:00Z | factory-a | s-02 | 24.0 | 58 | 800 |
| 10:01:00Z | factory-a | s-02 | 24.2 | 59 | 803 |

Trong InfluxDB 1.x/2.x, dữ liệu thường được diễn tả qua measurement, tag và field. Flux đọc dữ liệu theo bucket và biểu diễn mỗi field thành các dòng có _measurement, _field, _value, _time cùng tag columns.

Trong InfluxDB 3, dữ liệu được truy vấn theo database/table và cột. Measurement được ánh xạ thành table; tags và fields trở thành các cột có kiểu dữ liệu. Khi chuyển sang v3, không mặc định phải pivot dữ liệu chỉ vì query Flux cũ có _field.

### 2.2. Bảng ánh xạ khái niệm

| Flux | SQL trên InfluxDB 3 | InfluxQL |
| --- | --- | --- |
| from(bucket: ...) | FROM table trong database được chọn | FROM measurement |
| range(start:, stop:) | WHERE time >= ... AND time < ... | WHERE time >= ... AND time < ... |
| filter(fn:) | WHERE | WHERE |
| keep() / drop() | SELECT cột cần giữ hoặc loại | Chọn field/tag cần trả về |
| group() | GROUP BY cho aggregate; PARTITION BY cho window; đôi khi không cần thao tác | GROUP BY tag và/hoặc time() |
| aggregateWindow() | DATE_BIN() + aggregate + GROUP BY | Aggregate + GROUP BY time() |
| mean(), sum(), min(), max() | AVG(), SUM(), MIN(), MAX() | MEAN(), SUM(), MIN(), MAX() |
| first(), last() | selector_first(), selector_last() | FIRST(), LAST() |
| pivot() | Chọn cột trực tiếp; hoặc conditional aggregation/joins nếu dữ liệu đang ở dạng long | Chọn nhiều field trong measurement; không có pivot tổng quát tương đương |
| difference() | value - LAG(value) OVER (...) | DIFFERENCE() |
| derivative() | Difference chia cho elapsed time giữa các dòng | DERIVATIVE() |
| fill() | DATE_BIN_GAPFILL() kết hợp INTERPOLATE() hoặc LOCF() | fill() trong GROUP BY time() |
| map() | Biểu thức SELECT, CASE, CAST | Biểu thức/function mà InfluxQL hỗ trợ |
| join package | SQL JOIN với điều kiện rõ ràng | Không có phép join quan hệ tổng quát tương đương |

Bảng trên chỉ là điểm khởi đầu. Luôn kiểm tra group, timestamp, null và kiểu dữ liệu của đầu ra.

---

## 3. Chuyển nguồn dữ liệu, time range và filter

Đây là phần thường có thể chuyển gần như trực tiếp, nhưng phải bảo toàn time bounds và tên cột.

### 3.1. Flux: lấy nhiệt độ của một sensor

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-12-07T10:00:00Z,
        stop: 2026-12-07T11:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.site == "factory-a" and
        r.sensor_id == "s-01",
    )
    |> keep(columns: ["_time", "_value", "site", "sensor_id"])
    |> sort(columns: ["_time"])
~~~

### 3.2. SQL: cùng ý nghĩa trên InfluxDB 3

~~~sql
SELECT
    time,
    temperature,
    site,
    sensor_id
FROM sensors
WHERE
    time >= TIMESTAMP '2026-12-07T10:00:00Z'
    AND time < TIMESTAMP '2026-12-07T11:00:00Z'
    AND site = 'factory-a'
    AND sensor_id = 's-01'
ORDER BY time;
~~~

### 3.3. InfluxQL: cùng ý nghĩa trên InfluxDB 1.x/2.x hoặc v3 có hỗ trợ

~~~sql
SELECT "temperature"
FROM "sensors"
WHERE
    time >= '2026-12-07T10:00:00Z'
    AND time < '2026-12-07T11:00:00Z'
    AND "site" = 'factory-a'
    AND "sensor_id" = 's-01'
ORDER BY time ASC;
~~~

Các điểm phải kiểm tra:
- Flux range() dùng start và stop; phạm vi có tính chất start-inclusive, stop-exclusive. Giữ đúng quy tắc đó khi viết SQL/InfluxQL.
- Trong SQL v3, database được chọn ở connection/CLI/API; FROM sensors chỉ định table.
- InfluxQL dùng database và retention policy qua context hoặc qualified measurement.
- Flux _value đại diện cho giá trị của field đã lọc; trong SQL v3 field thường là cột riêng như temperature.
- keep() tương ứng với việc chọn cột trong SELECT. Nếu giữ tag columns, phải đưa chúng vào SELECT.
- Thêm ORDER BY time khi thứ tự đầu ra là một phần yêu cầu. Không dựa vào thứ tự vật lý của dữ liệu.

### 3.4. Filter theo giá trị sau khi chọn field

Flux:

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r._value > 30.0,
    )
~~~

SQL:

~~~sql
SELECT time, site, sensor_id, temperature
FROM sensors
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature > 30.0;
~~~

InfluxQL:

~~~sql
SELECT "temperature"
FROM "sensors"
WHERE
    time >= now() - 1h
    AND "temperature" > 30.0;
~~~

Filter trên tag và filter trên field có thể cho kế hoạch thực thi khác nhau. Khi chuyển query, giữ đúng điều kiện nghiệp vụ nhưng cũng kiểm tra schema: một giá trị là tag trong hệ thống cũ có thể được biểu diễn thành column trong v3.

---

## 4. Chuyển aggregateWindow và GROUP BY time

Đây là chỗ dễ tạo sai lệch âm thầm nhất vì cả ba ngôn ngữ có thể trả ra cùng một giá trị trung bình nhưng timestamp của bucket khác nhau.

### 4.1. Flux aggregateWindow

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.site == "factory-a",
    )
    |> group(columns: ["sensor_id"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_start",
        createEmpty: false,
    )
~~~

aggregateWindow() yêu cầu _start và _stop, thường được tạo bởi range(). Mặc định timeSrc là _stop; ví dụ đặt _start để timestamp kết quả đại diện cho đầu bucket.

### 4.2. SQL DATE_BIN

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    sensor_id,
    AVG(temperature) AS avg_temperature
FROM sensors
WHERE
    time >= now() - INTERVAL '1 hour'
    AND site = 'factory-a'
GROUP BY 1, sensor_id
ORDER BY window_start, sensor_id;
~~~

DATE_BIN() trả về đầu khoảng thời gian chứa timestamp. Nếu cần căn bucket theo một mốc cụ thể, truyền origin_timestamp thay vì dựa vào Unix epoch mặc định.

### 4.3. InfluxQL GROUP BY time()

~~~sql
SELECT MEAN("temperature")
FROM "sensors"
WHERE
    time >= now() - 1h
    AND "site" = 'factory-a'
GROUP BY time(5m), "sensor_id" fill(null);
~~~

InfluxQL GROUP BY time() tạo các cửa sổ theo ranh giới thời gian đã căn chỉnh; có thể dùng offset để dịch ranh giới. Timestamp đầu ra là mốc thời gian bucket theo quy tắc của InfluxQL.

### 4.4. Những khác biệt cần giữ

| Khía cạnh | Flux aggregateWindow | SQL DATE_BIN | InfluxQL GROUP BY time |
| --- | --- | --- | --- |
| Cửa sổ | every, period, offset | DATE_BIN(interval, time, origin) | time(interval, offset) |
| Timestamp mặc định | _stop qua timeSrc mặc định | Đầu bucket | Mốc bucket |
| Nhóm theo tag | Group key của Flux table | Đưa tag vào SELECT/GROUP BY | Đưa tag vào GROUP BY |
| Cửa sổ rỗng | createEmpty tạo empty tables; aggregate và selector có hành vi khác nhau | DATE_BIN không tự sinh row trống | fill() xử lý cửa sổ thiếu trong nhóm time |
| Calendar month/year | Có hỗ trợ duration calendar và timezone location | DATE_BIN hỗ trợ nhiều đơn vị calendar; kiểm tra hàm gapfill riêng | Kiểm tra giới hạn duration của phiên bản |
| Offset | offset | origin_timestamp | Offset của time() |

Nếu dashboard cũ vẽ giá trị tại cuối cửa sổ nhưng query mới trả timestamp đầu cửa sổ, biểu đồ có thể lệch 5 phút dù số trung bình đúng. Chọn rõ timeSrc trong Flux hoặc alias window_start trong SQL; không so sánh chỉ dựa trên field value.

Flux còn cho phép period khác every để tạo các cửa sổ chồng lấn hoặc có độ dài khác tần suất bước. InfluxQL GROUP BY time() biểu diễn cửa sổ cố định theo interval; không thể thay trực tiếp mọi cấu hình period/every bằng một time() duy nhất. Với trường hợp chồng lấn, viết SQL bằng biểu thức/window logic phù hợp hoặc tính ở tầng xử lý riêng rồi so sánh tập kết quả.

Ranh giới lịch cũng cần được kiểm tra. Flux hỗ trợ location và duration theo lịch; cửa sổ tuần mặc định bám Unix epoch là thứ Năm, có thể dịch sang thứ Hai bằng offset -3d. DATE_BIN dùng origin để căn bucket cố định; DATE_BIN_GAPFILL có tập interval hỗ trợ hẹp hơn. InfluxQL time() dùng interval/offset đã căn chỉnh. Nếu báo cáo cần ngày/tháng theo múi giờ địa phương, DST hoặc tuần bắt đầu thứ Hai, hãy cố định timezone và origin rõ ràng, rồi so sánh timestamp đầu ra trên ngày chuyển DST.

### 4.5. So sánh bằng ví dụ cụ thể

Giả sử bucket 5 phút từ 10:00:00Z đến 10:04:59.999Z có trung bình 25.4°C:
- Flux mặc định có thể gắn kết quả tại _stop, tức mốc cuối cửa sổ theo metadata range.
- Flux đặt timeSrc: _start gắn kết quả tại đầu cửa sổ.
- SQL DATE_BIN(INTERVAL '5 minutes', time) trả đầu bucket, ví dụ 10:00:00Z.
- InfluxQL GROUP BY time(5m) dùng ranh giới bucket đã căn theo epoch/offset.

Đối chiếu timestamp thực tế, không chỉ giả định các ngôn ngữ đều đặt nhãn bucket giống nhau.

---

## 5. Phân biệt group key, GROUP BY và PARTITION BY

Flux group() thay đổi group key và cách stream được chia thành các bảng. Bản thân group() không tính tổng hợp.

SQL GROUP BY gom các dòng để aggregate và thường làm giảm số dòng. SQL PARTITION BY trong window function chia các dòng thành nhóm độc lập nhưng vẫn giữ từng dòng.

InfluxQL GROUP BY phân nhóm theo tag và/hoặc time interval để tính aggregate/selector.

Ví dụ Flux:

~~~flux
data
    |> group(columns: ["site", "sensor_id"])
    |> sort(columns: ["_time"])
    |> difference()
~~~

Ý nghĩa: chia stream thành từng sensor, sắp xếp theo thời gian, rồi lấy chênh lệch giữa các mẫu liên tiếp trong mỗi sensor.

SQL:

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temperature,
    temperature - LAG(temperature) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS temperature_change
FROM sensors
ORDER BY site, sensor_id, time;
~~~

Ở đây PARTITION BY mới là phần tương ứng với group key cho phép tính trên dòng trước. Nếu chỉ dùng GROUP BY site, sensor_id, SQL sẽ gom nhiều mẫu thành một dòng tổng hợp và làm mất chuỗi quan sát.

InfluxQL có thể tính DIFFERENCE() trong từng nhóm tag:

~~~sql
SELECT DIFFERENCE("temperature")
FROM "sensors"
WHERE time >= now() - 1h
GROUP BY "site", "sensor_id";
~~~

Không có một phép InfluxQL tổng quát để thay toàn bộ thao tác regroup stream của Flux. Nếu pipeline cần thay group key nhiều lần trước và sau nhiều phép biến đổi, SQL thường biểu đạt rõ hơn bằng subquery/window function.

---

## 6. Chuyển first, last, min và max đúng ý nghĩa

Cần phân biệt:
- last() hoặc LAST() lấy giá trị ở mẫu có timestamp mới nhất trong nhóm.
- max() hoặc MAX() lấy giá trị số lớn nhất; timestamp có thể thuộc một mẫu khác.
- selector_max() trong SQL v3 trả cả thời gian và giá trị của mẫu có giá trị lớn nhất.

### 6.1. Flux last

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature",
    )
    |> group(columns: ["site", "sensor_id"])
    |> last()
~~~

### 6.2. SQL selector_last

~~~sql
SELECT
    site,
    sensor_id,
    selector_last(temperature, time)['time'] AS last_time,
    selector_last(temperature, time)['value'] AS last_temperature
FROM sensors
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, sensor_id
ORDER BY site, sensor_id;
~~~

Selector trả về struct gồm time và value; phải lấy đúng property muốn hiển thị.

### 6.3. InfluxQL LAST

~~~sql
SELECT LAST("temperature")
FROM "sensors"
WHERE time >= now() - 24h
GROUP BY "site", "sensor_id";
~~~

### 6.4. Max không phải last

Flux:

~~~flux
data |> max()
~~~

SQL:

~~~sql
SELECT MAX(temperature)
FROM sensors
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, sensor_id;
~~~

Nếu cần timestamp của mẫu cực đại, dùng selector_max(temperature, time)['time'] và ['value'], không dùng MAX() đơn lẻ.

InfluxQL:

~~~sql
SELECT MAX("temperature")
FROM "sensors"
WHERE time >= now() - 24h
GROUP BY "site", "sensor_id";
~~~

Khi kiểm tra kết quả, chọn nhóm có giá trị tăng rồi giảm để chắc chắn last và max không bị nhầm.

---

## 7. Chuyển pivot: xác định dữ liệu đang ở dạng long hay wide

Flux thường đọc mỗi field thành một dòng riêng:
- _time
- _measurement
- _field
- _value
- Các tag columns

pivot() biến giá trị _field thành các cột như temperature, humidity, energy_total. Trong InfluxDB 3, các field đã được truy vấn như các cột của table; nhiều query không cần pivot.

### 7.1. Flux pivot

~~~flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        (r._field == "temperature" or r._field == "humidity"),
    )
    |> pivot(
        rowKey: ["_time", "site", "sensor_id"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
~~~

Kết quả mong muốn: mỗi sensor và timestamp có một dòng với hai cột temperature, humidity.

### 7.2. SQL trên schema wide của InfluxDB 3

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temperature,
    humidity
FROM sensors
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY site, sensor_id, time;
~~~

Không cần dựng lại thao tác pivot nếu hai field đã là hai cột trong table sensors.

### 7.3. SQL khi nguồn thực sự là long-form

Nếu dữ liệu được đưa vào một bảng dạng long với cột field_name và field_value, có thể dùng conditional aggregation:

~~~sql
SELECT
    time,
    site,
    sensor_id,
    MAX(CASE WHEN field_name = 'temperature' THEN field_value END) AS temperature,
    MAX(CASE WHEN field_name = 'humidity' THEN field_value END) AS humidity
FROM sensor_fields_long
WHERE time >= now() - INTERVAL '15 minutes'
GROUP BY time, site, sensor_id
ORDER BY site, sensor_id, time;
~~~

Ví dụ này chỉ áp dụng khi schema đích thật sự có các cột field_name và field_value. Không sao chép nguyên ví dụ sang table v3 đã có cột field riêng.

### 7.4. InfluxQL

Với measurement chứa nhiều field, InfluxQL có thể chọn nhiều field trong cùng một SELECT:

~~~sql
SELECT "temperature", "humidity"
FROM "sensors"
WHERE time >= now() - 15m
ORDER BY time ASC;
~~~

Đây là truy vấn nhiều field theo cùng timestamp/series. Nó không phải phép pivot tổng quát để ghép các measurement hoặc nguồn dữ liệu có schema khác nhau.

### 7.5. Kiểm tra va chạm row/column

Flux pivot yêu cầu mỗi cặp rowKey/columnKey ánh xạ tới một giá trị. Nếu có nhiều dòng trùng cùng cặp, giá trị cuối cùng gặp trong input được sử dụng. Khi chuyển sang SQL conditional aggregation, MAX() có thể chọn giá trị số lớn nhất thay vì giá trị cuối theo thứ tự thời gian.

Trước khi chuyển, xác định:
- Có duplicate rows cho cùng sensor/time/field không?
- Có cần chọn latest row theo timestamp hoặc sequence không?
- Có cần giữ các tag trong group key không?
- Có field nào vắng mặt khiến kết quả là null không?

Nếu phải chọn latest row, dùng ROW_NUMBER() hoặc selector có timestamp thích hợp thay vì dùng MAX như một cách pivot mặc định.

---

## 8. Chuyển difference và derivative

Hai phép tính này thường dùng cho counter, năng lượng tích lũy, số request và lưu lượng.

- **Difference:** chênh lệch giữa giá trị hiện tại và giá trị trước đó.
- **Derivative:** tốc độ thay đổi theo thời gian; chênh lệch được chuẩn hóa theo elapsed time và đơn vị.

### 8.1. Flux difference

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "energy_total",
    )
    |> group(columns: ["site", "sensor_id"])
    |> sort(columns: ["_time"])
    |> difference(nonNegative: true, initialZero: true)
~~~

difference() hoạt động trên các dòng liên tiếp trong từng table. Mặc định dòng đầu tiên không có previous row nên không tạo được difference. nonNegative và initialZero điều khiển cách xử lý khi giá trị hiện tại nhỏ hơn giá trị trước.

### 8.2. SQL với LAG

~~~sql
WITH ordered AS (
    SELECT
        time,
        site,
        sensor_id,
        energy_total,
        LAG(energy_total) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_energy
    FROM sensors
    WHERE time >= now() - INTERVAL '1 hour'
)
SELECT
    time,
    site,
    sensor_id,
    energy_total,
    previous_energy,
    energy_total - previous_energy AS energy_delta
FROM ordered
ORDER BY site, sensor_id, time;
~~~

Dòng đầu của mỗi partition có previous_energy = NULL; phép trừ cũng trả NULL. Nếu nghiệp vụ muốn dòng đầu là 0, dùng COALESCE có chủ đích, không tự động thay NULL trong mọi phép tính.

### 8.3. Xử lý counter reset

Với counter tích lũy có thể reset về 0:
- Nếu current >= previous, delta = current - previous.
- Nếu current < previous, có thể đó là reset, rollover hoặc dữ liệu đến sai thứ tự.
- Không mặc định mọi giá trị giảm đều là reset hợp lệ.

Mẫu SQL nếu nghiệp vụ xác nhận reset về 0 và muốn tính lại từ đầu:

~~~sql
CASE
    WHEN previous_energy IS NULL THEN NULL
    WHEN energy_total >= previous_energy
        THEN energy_total - previous_energy
    ELSE energy_total
END AS energy_delta_after_reset
~~~

Mẫu này không xử lý counter rollover có maximum cụ thể. Nếu counter 32-bit quay vòng, cần biết modulus và áp dụng công thức rollover riêng.

InfluxQL có DIFFERENCE() và NON_NEGATIVE_DIFFERENCE(); kiểm tra behavior của phiên bản đang dùng và thử với dữ liệu reset. Trên InfluxDB 3, function support có thể khác InfluxDB 1.x.

### 8.4. Derivative cần thời gian thực tế giữa hai mẫu

Nếu sensor gửi không đều, lấy difference chia cố định 60 giây có thể sai. Flux derivative(unit: ...) chuẩn hóa theo elapsed time giữa các điểm liên tiếp.

SQL có thể dùng LAG() để lấy cả giá trị và timestamp trước đó, sau đó tính:

~~~text
rate_per_second =
  (current_value - previous_value)
  / elapsed_seconds
~~~

Khi triển khai SQL, dùng phép tính timestamp/interval được hỗ trợ trong SQL dialect của version đích. Với dữ liệu irregular, elapsed_seconds phải lấy từ chênh lệch timestamp thực tế, không lấy sampling interval kỳ vọng.

InfluxQL có DERIVATIVE() và NON_NEGATIVE_DERIVATIVE(). Nếu cần chuẩn hóa đơn vị, kiểm tra unit và hành vi timestamp của function trên version đích.

### 8.5. Không nhầm previous row với previous time bucket

LAG(value, 1) trả dòng trước trong partition, không đảm bảo timestamp đúng bằng một phút trước. Nếu dữ liệu không đều và yêu cầu so sánh đúng thời điểm time - 1 minute, cần self-join theo timestamp hoặc tạo time buckets trước rồi mới LAG.

Đây là khác biệt quan trọng giữa:
- Chênh lệch với lần đo trước.
- Chênh lệch giữa hai bucket liên tiếp.
- Chênh lệch với một thời điểm offset cố định.

Ba yêu cầu này có thể cho kết quả khác nhau.

---

## 9. Chuyển fill và gap filling

Dữ liệu chuỗi thời gian thường có khoảng trống do thiết bị offline, mạng gián đoạn hoặc sampling không đều. Phải quyết định có giữ khoảng trống, điền giá trị cố định, mang giá trị trước hay nội suy.

### 9.1. Flux createEmpty và fill

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.sensor_id == "s-01",
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: true,
        timeSrc: "_start",
    )
    |> fill(column: "_value", value: 0.0)
~~~

createEmpty yêu cầu aggregateWindow tạo empty tables cho cửa sổ trống. Aggregate functions và selector functions không xử lý empty table giống nhau: selector có thể bỏ empty table. fill() thay giá trị null trong bảng; nó không phải lúc nào cũng tự tạo mọi timestamp còn thiếu nếu upstream chưa sinh cửa sổ tương ứng.

### 9.2. SQL DATE_BIN_GAPFILL

SQL v3 dùng DATE_BIN_GAPFILL() để sinh row cho cửa sổ không có dữ liệu; sau đó dùng INTERPOLATE() hoặc LOCF() cho aggregate.

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '5 minutes', time) AS window_start,
    sensor_id,
    INTERPOLATE(AVG(temperature)) AS avg_temperature
FROM sensors
WHERE
    time >= TIMESTAMP '2026-12-07T10:00:00Z'
    AND time <= TIMESTAMP '2026-12-07T11:00:00Z'
    AND site = 'factory-a'
GROUP BY 1, sensor_id
ORDER BY window_start, sensor_id;
~~~

Dùng LOCF(AVG(temperature)) nếu nghiệp vụ muốn giữ quan sát gần nhất cho tới khi có mẫu mới. Hai cách có ý nghĩa khác nhau:
- INTERPOLATE tạo giá trị giữa các quan sát có dữ liệu.
- LOCF giữ giá trị đã quan sát gần nhất.

DATE_BIN_GAPFILL() yêu cầu time bounds trong WHERE. Tài liệu InfluxDB 3 Core hiện nêu gapfill hỗ trợ interval đến tuần; không giả định hỗ trợ month/year giống DATE_BIN().

### 9.3. InfluxQL fill

~~~sql
SELECT MEAN("temperature")
FROM "sensors"
WHERE
    time >= '2026-12-07T10:00:00Z'
    AND time < '2026-12-07T11:00:00Z'
    AND "site" = 'factory-a'
GROUP BY time(5m), "sensor_id" fill(previous);
~~~

Các lựa chọn thường gặp:
- fill(null): giữ timestamp với giá trị null.
- fill(none): bỏ row có field null.
- fill(0): thay bằng giá trị cố định.
- fill(previous): dùng giá trị trước đó.
- fill(linear): nội suy tuyến tính.

Kiểm tra function/option support của đúng phiên bản InfluxDB 3 nếu dùng InfluxQL ở v3.

### 9.4. Chọn chính sách fill theo loại dữ liệu

| Dữ liệu | Cách xử lý thường hợp lý | Rủi ro nếu chọn sai |
| --- | --- | --- |
| Nhiệt độ/độ ẩm | Giữ null hoặc interpolate có giới hạn | LOCF quá lâu che giấu sensor offline |
| Trạng thái thiết bị | LOCF trong TTL ngắn | Trạng thái cũ bị hiểu nhầm là trạng thái hiện tại |
| Counter năng lượng | Không nội suy tùy tiện; xử lý reset/mất mẫu riêng | Tạo ra sản lượng giả |
| Request count theo phút | Có thể fill 0 nếu nguồn telemetry bảo đảm không có event nghĩa là 0 | 0 có thể bị nhầm với telemetry pipeline bị lỗi |
| CPU utilization | Interpolate cho visualization có kiểm soát; giữ null trong alert logic | Làm mượt mất spike hoặc che gap |

Luôn phân biệt “không có dữ liệu” với “giá trị đo bằng 0”. Đây là quyết định nghiệp vụ, không chỉ là cú pháp query.

---

## 10. Chuyển moving average, cumulative sum và window analytics

### 10.1. Moving average

Flux:

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensors" and r._field == "temperature")
    |> group(columns: ["sensor_id"])
    |> movingAverage(n: 3)
~~~

SQL window function:

~~~sql
SELECT
    time,
    sensor_id,
    temperature,
    AVG(temperature) OVER (
        PARTITION BY sensor_id
        ORDER BY time
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS moving_avg_3
FROM sensors
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY sensor_id, time;
~~~

ROWS BETWEEN 2 PRECEDING AND CURRENT ROW là ba dòng, không nhất thiết là ba phút. Nếu sampling không đều, dùng RANGE/time-based frame phù hợp hoặc resample trước.

InfluxQL có MOVING_AVERAGE(field, n) trong các phiên bản hỗ trợ. Kiểm tra function support nếu đích là InfluxDB 3.

### 10.2. Cumulative sum

Flux:

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensors" and r._field == "energy_delta")
    |> group(columns: ["sensor_id"])
    |> cumulativeSum()
~~~

SQL:

~~~sql
SELECT
    time,
    sensor_id,
    energy_delta,
    SUM(energy_delta) OVER (
        PARTITION BY sensor_id
        ORDER BY time
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_energy
FROM sensor_energy
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY sensor_id, time;
~~~

InfluxQL có CUMULATIVE_SUM() trong các phiên bản hỗ trợ. Xác minh cách nhóm series và thứ tự thời gian; không so sánh tổng lũy kế giữa các series đã bị gộp khác nhau.

### 10.3. Window function không đồng nghĩa aggregate window

Aggregate window giảm nhiều dòng thành một dòng mỗi nhóm/bucket. Analytic window giữ từng dòng và thêm một giá trị tính toán.

Ví dụ:
- DATE_BIN() + AVG() + GROUP BY: mỗi 5 phút có một trung bình.
- AVG() OVER (PARTITION BY ... ORDER BY ... ROWS ...): mỗi point vẫn tồn tại, kèm trung bình trượt.

Chọn sai loại window có thể làm mất dữ liệu chi tiết hoặc tạo số dòng khác hẳn query Flux cũ.

---

## 11. Chuyển map và biểu thức tính toán

Flux map() thay đổi record từng dòng. SQL thường dùng biểu thức trong SELECT, CASE, phép toán và CAST.

Flux:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        temperature_f: r.temperature * 9.0 / 5.0 + 32.0,
        high_temperature: r.temperature >= 30.0,
    }))
~~~

SQL:

~~~sql
SELECT
    time,
    sensor_id,
    temperature,
    temperature * 9.0 / 5.0 + 32.0 AS temperature_f,
    CASE
        WHEN temperature >= 30.0 THEN TRUE
        ELSE FALSE
    END AS high_temperature
FROM sensors
WHERE time >= now() - INTERVAL '1 hour';
~~~

InfluxQL hỗ trợ nhiều phép toán và transformation functions nhưng không có khả năng biểu đạt tương đương mọi record transformation của Flux. Nếu một phép tính cần logic nhiều nhánh, thao tác chuỗi phức tạp hoặc nhiều nguồn ngoài database, cân nhắc:
- Chuyển sang SQL nếu query engine có function tương ứng.
- Tính ở application/service.
- Dùng pipeline xử lý bên ngoài.
- Tạo cột đã chuẩn hóa trong bước ingest nếu phù hợp schema.

Không nhồi logic nghiệp vụ phức tạp vào query chỉ để giữ nguyên hình dạng pipeline Flux.

---

## 12. Chuyển join và phép tính nhiều nguồn

Flux hỗ trợ join streams từ nhiều bucket, measurement và cả nguồn ngoài InfluxDB. Các join functions yêu cầu xác định khóa ghép và group keys tương thích.

SQL phù hợp hơn khi đích InfluxDB 3 cần JOIN theo sensor, site, timestamp hoặc khóa nghiệp vụ.

Ví dụ SQL join hai bảng đã có cùng database:

~~~sql
SELECT
    s.time,
    s.sensor_id,
    s.temperature,
    d.target_temperature,
    s.temperature - d.target_temperature AS deviation
FROM sensor_readings AS s
JOIN sensor_desired_state AS d
    ON s.sensor_id = d.sensor_id
    AND s.time = d.time
WHERE s.time >= now() - INTERVAL '1 hour'
ORDER BY s.sensor_id, s.time;
~~~

Nếu dữ liệu hai nguồn không có timestamp khớp chính xác, phải định nghĩa quy tắc ghép:
- Exact timestamp.
- Nearest prior sample.
- Join theo time bucket.
- Join trong một tolerance window.
- Join theo business key và khoảng hiệu lực.

Không đổi Flux join.time() thành SQL JOIN ... ON left.time = right.time nếu Flux cũ thực sự ghép theo logic thời gian hoặc tolerance khác.

InfluxQL không phải ngôn ngữ join quan hệ tổng quát. Nếu query Flux phụ thuộc join nhiều nguồn, SQL hoặc bước ETL bên ngoài thường phù hợp hơn.

---

## 13. Chọn giữa SQL và InfluxQL cho các phép tính phổ biến

| Nhu cầu | SQL v3 | InfluxQL | Gợi ý |
| --- | --- | --- | --- |
| Lọc time/tag/field | WHERE | WHERE | Cả hai |
| Trung bình theo tag | AVG + GROUP BY | MEAN + GROUP BY tag | Cả hai |
| Trung bình theo time bucket | DATE_BIN + AVG | MEAN + GROUP BY time() | Cả hai; kiểm tra boundary |
| Lấy mẫu mới nhất | selector_last | LAST | Cả hai |
| Chênh lệch với mẫu trước | LAG + arithmetic | DIFFERENCE | SQL linh hoạt hơn |
| Tốc độ thay đổi | LAG + elapsed time | DERIVATIVE | Kiểm tra unit và reset |
| Gapfill | DATE_BIN_GAPFILL + INTERPOLATE/LOCF | fill() | Khác ngữ nghĩa sinh row |
| Moving average | Window frame | MOVING_AVERAGE | SQL linh hoạt về frame |
| Join hai bảng | JOIN | Không có join tổng quát | SQL |
| Pivot nhiều field | Schema wide hoặc conditional aggregation | Chọn nhiều field, giới hạn reshape | SQL linh hoạt hơn |
| Window analytics | LAG/LEAD/AVG OVER | Hạn chế hơn | SQL |
| Metadata/cardinality query | SQL catalog/schema queries | Metaqueries InfluxQL nhưng v3 có thể thiếu | Kiểm tra v3 feature support |

### 13.1. Hạn chế InfluxQL trên InfluxDB 3

InfluxQL v3 đang được tái kiến trúc. Tài liệu feature support nêu một số ví dụ:
- SLIMIT và SOFFSET chưa được hỗ trợ trong InfluxDB 3 Core.
- Nhiều metaquery kiểu SHOW SERIES, SHOW TAG VALUES hoặc cardinality metaquery không có cùng mức hỗ trợ như v1.
- Một số function đang được triển khai hoặc xác nhận lại.

Do đó, một query chạy trên InfluxDB 1.x chưa chắc chạy trên v3 chỉ vì cùng là InfluxQL. Trước migration, đối chiếu từng clause/function với feature-support page của đúng Core/Enterprise/Cloud product.

### 13.2. Giới hạn query time range của InfluxDB 3 Core

InfluxDB 3 Core có giới hạn query time range khoảng 72 giờ theo cấu hình mặc định được tài liệu hóa. Đây là giới hạn liên quan đến số Parquet files mà query có thể truy cập; thay đổi giới hạn có thể làm tăng memory, object-store requests và giảm hiệu năng.

Nếu Flux cũ quét nhiều tuần/tháng:
- Chia query thành các time ranges phù hợp.
- Dùng rollup/summary data nếu workload cần đọc lịch sử dài.
- Đánh giá cấu hình và trade-off của Core.
- Đánh giá Enterprise nếu workload cần query dài hạn và compaction tối ưu file layout.

Không mặc định việc chuyển sang SQL tự loại bỏ giới hạn tài nguyên của storage/query engine.

---

## 14. Flux tasks, scheduled queries và continuous queries

Chuyển biểu thức query chưa đủ nếu Flux được gọi bởi task chạy định kỳ.

Một Flux task thường gồm:
- Schedule hoặc interval.
- Query logic.
- Destination bucket/measurement.
- Retry, notification hoặc downstream action.

InfluxDB 3 không hỗ trợ native Flux tasks. Khi chuyển hệ thống:
1. Tách query logic khỏi phần scheduling.
2. Chuyển phần tính toán sang SQL/InfluxQL hoặc ứng dụng.
3. Chọn scheduler phù hợp: cron, orchestrator, job service hoặc cơ chế được sản phẩm đích hỗ trợ.
4. Ghi kết quả vào table/bucket đích qua write API phù hợp.
5. Thiết kế idempotency để chạy lại không tạo dữ liệu sai.
6. Theo dõi job duration, failure và late data.

InfluxQL Continuous Queries là tính năng của InfluxDB 1.x/Enterprise 1.x. Không giả định Continuous Query của v1 tự được chuyển thành SQL task hoặc Flux task trên v3.

Nếu task chỉ downsample dữ liệu, đánh giá lại nhu cầu. InfluxDB 3 có storage/query architecture khác; một số workload trước đây cần task để giảm chi phí có thể không còn cần cùng cách triển khai. Phải đo query latency và chi phí lưu trữ trước khi bỏ pipeline cũ.

---

## 15. Quy trình migration an toàn

### Bước 1 — Inventory

Lập danh sách:
- Flux queries trong ứng dụng.
- Dashboard panels.
- Alert queries.
- Flux tasks.
- Queries gọi qua API/CLI.
- Các function/package được import.
- Query có join, pivot, custom map hoặc calendar windows.

Đánh dấu owner, tần suất chạy, time range, độ quan trọng và SLA.

### Bước 2 — Ghi lại hợp đồng đầu ra

Với mỗi query, ghi:
- Số dòng và grain của một dòng.
- Cột và kiểu dữ liệu.
- Group keys/tag dimensions.
- Time range và timezone.
- Timestamp label của bucket.
- Cách xử lý null/gap.
- Đơn vị và quy tắc rounding.
- Selector semantics.
- Counter reset behavior.
- Thứ tự dòng nếu client phụ thuộc.

### Bước 3 — Chọn ngôn ngữ

- Chọn SQL cho phép tính quan hệ, joins và window analytics.
- Chọn InfluxQL cho query time-series đơn giản, tương thích với cú pháp cũ và feature đích đã xác minh.
- Chỉ giữ Flux khi vẫn ở version hỗ trợ và chưa chuyển sang v3.
- Tách các function không có tương đương thành bước xử lý riêng thay vì tạo bản dịch giả.

### Bước 4 — Chuyển theo nhóm phép tính

Chuyển theo thứ tự:
1. Source/range/filter.
2. Projection/keep/drop.
3. Group và aggregate.
4. Selector.
5. Window/time bucket.
6. Pivot/join.
7. Difference/derivative/moving average.
8. Fill/gapfill.
9. Scheduled task và write-back.

Bắt đầu với các query ít phụ thuộc function đặc thù để xác nhận API và schema.

### Bước 5 — So sánh trên cùng dữ liệu

Dùng một tập dữ liệu chuẩn có:
- Nhiều tag values.
- Nhiều fields.
- Dòng trùng timestamp nếu schema cho phép.
- Khoảng thời gian không có dữ liệu.
- Counter reset.
- Sampling không đều.
- Giá trị âm, zero và null.
- Mẫu nằm đúng ranh giới time bucket.

Chạy Flux cũ và query mới trên cùng time range, cùng timezone và cùng data snapshot.

### Bước 6 — Kiểm tra sai lệch

| Kiểm tra | Điều kiện chấp nhận |
| --- | --- |
| Row count | Bằng nhau hoặc có chênh lệch được giải thích |
| Group count | Mỗi tag group đúng |
| Timestamp | Đúng boundary, timezone và start/stop convention |
| Numeric result | Trong tolerance đã định nghĩa |
| Null/gap | Cùng chính sách hoặc thay đổi được phê duyệt |
| Selector | Đúng row/time, không nhầm max với last |
| Counter | Reset/rollover đúng |
| Ordering | Client nhận thứ tự ổn định nếu cần |
| Latency | Đạt SLA ở concurrency production |
| API/auth | Endpoint, token scope và response format đúng |

Không chỉ so sánh vài giá trị đầu ra. Dùng golden dataset và kiểm tra các tình huống biên.

### Bước 7 — Canary và rollback

- Chạy query mới song song ở môi trường staging.
- Canary một nhóm dashboard/client.
- Theo dõi latency, error rate, memory và số row.
- Chuyển traffic theo từng nhóm.
- Giữ query cũ và cấu hình endpoint để rollback trong thời gian xác nhận.
- Chỉ xóa Flux task/query cũ khi đã kiểm tra job mới và output được ghi đúng.

---

## 16. Bài thực hành: chuyển query năng lượng theo sensor

Giả sử Flux query cũ:
- Đọc bucket telemetry.
- Lọc measurement sensors, field energy_total.
- Chỉ lấy factory-a.
- Chia theo sensor.
- Tính chênh lệch không âm giữa các mẫu liên tiếp.
- Tổng hợp lượng tiêu thụ theo 5 phút.

### 16.1. Flux

~~~flux
from(bucket: "telemetry")
    |> range(start: 2026-12-07T10:00:00Z, stop: 2026-12-07T11:00:00Z)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "energy_total" and
        r.site == "factory-a",
    )
    |> group(columns: ["sensor_id"])
    |> sort(columns: ["_time"])
    |> difference(nonNegative: true)
    |> aggregateWindow(
        every: 5m,
        fn: sum,
        timeSrc: "_start",
        createEmpty: false,
    )
~~~

### 16.2. SQL pattern

~~~sql
WITH ordered AS (
    SELECT
        time,
        site,
        sensor_id,
        energy_total,
        LAG(energy_total) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_energy
    FROM sensors
    WHERE
        time >= TIMESTAMP '2026-12-07T10:00:00Z'
        AND time < TIMESTAMP '2026-12-07T11:00:00Z'
        AND site = 'factory-a'
),
deltas AS (
    SELECT
        time,
        site,
        sensor_id,
        CASE
            WHEN previous_energy IS NULL THEN NULL
            WHEN energy_total >= previous_energy
                THEN energy_total - previous_energy
            ELSE NULL
        END AS energy_delta
    FROM ordered
)
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    sensor_id,
    SUM(energy_delta) AS energy_used
FROM deltas
WHERE energy_delta IS NOT NULL
GROUP BY 1, sensor_id
ORDER BY window_start, sensor_id;
~~~

Ví dụ SQL này thể hiện chính sách bỏ mẫu đầu và bỏ counter reset/giảm. Nếu Flux cũ dùng nonNegative: true với một behavior khác cho reset, phải điều chỉnh CASE để khớp chính xác; không mặc định NULL là kết quả tương đương.

Đặc biệt, Flux difference(nonNegative: true) có thể bỏ hoặc xử lý khác dòng có giá trị giảm tùy initialZero và phiên bản Flux. SQL CASE ở trên giữ dòng đó với delta NULL. Nếu consumer phân biệt row bị loại với row có NULL, phải kiểm tra số dòng và chọn cách lọc/giữ row đúng hợp đồng đầu ra.

### 16.3. InfluxQL hướng thay thế

~~~sql
SELECT SUM("energy_delta")
FROM (
    SELECT NON_NEGATIVE_DIFFERENCE("energy_total") AS "energy_delta"
    FROM "sensors"
    WHERE
        time >= '2026-12-07T10:00:00Z'
        AND time < '2026-12-07T11:00:00Z'
        AND "site" = 'factory-a'
    GROUP BY "sensor_id"
)
GROUP BY time(5m), "sensor_id";
~~~

Đây là mẫu để đánh giá trên InfluxDB 1.x/2.x. Với InfluxDB 3, kiểm tra hỗ trợ subquery, function và GROUP BY của đúng edition/version trước khi dùng. Nếu InfluxQL v3 thiếu một clause cần thiết, chuyển phép tính sang SQL thay vì cố ép query.

### 16.4. Kiểm chứng

- Chọn một sensor có counter tăng đều.
- Chọn một sensor có counter reset.
- Chọn một sensor bị mất mẫu giữa hai khoảng.
- So sánh delta theo từng mẫu.
- So sánh tổng theo bucket 5 phút.
- Kiểm tra timestamp bucket start.
- Kiểm tra bucket rỗng.
- Xác nhận đơn vị energy và cách làm tròn.
- Chạy lại query với time range khác để phát hiện hard-coded boundary.

---

## 17. Checklist trước khi chuyển Flux sang SQL/InfluxQL

### Phiên bản và khả năng hỗ trợ

- [ ] Đã xác định đúng InfluxDB version và edition.
- [ ] Đã xác nhận Flux endpoint còn được hỗ trợ ở nguồn.
- [ ] Đích v3 không phụ thuộc Flux.
- [ ] Đã kiểm tra SQL/InfluxQL feature support của đích.
- [ ] Đã xác nhận API/CLI endpoint và authentication.

### Ngữ nghĩa dữ liệu

- [ ] Đã xác định row grain và group key.
- [ ] Time range start/stop giữ đúng semantics.
- [ ] Bucket boundary và timestamp output được xác nhận.
- [ ] Timezone và calendar windows được xác nhận.
- [ ] Selector không bị thay bằng aggregate sai nghĩa.
- [ ] Difference/derivative giữ đúng reset và elapsed time.
- [ ] Pivot không làm thay đổi cách chọn duplicate row.
- [ ] Fill/gapfill không biến missing data thành zero sai nghiệp vụ.
- [ ] Kiểu dữ liệu, null và đơn vị được giữ đúng.

### Hiệu năng và vận hành

- [ ] Query mới được benchmark trên data volume thật.
- [ ] Đã đo p95/p99 và concurrency.
- [ ] Query có time predicate phù hợp.
- [ ] Scheduled tasks đã có scheduler thay thế.
- [ ] Output write-back có idempotency.
- [ ] Dashboard/alert đã được kiểm tra.
- [ ] Có canary và rollback.
- [ ] Query cũ chỉ bị gỡ sau khi kết quả mới được chấp nhận.

**Ghi nhớ:** Flux mô tả stream/table transformations; SQL mô tả phép tính trên rows, groups và windows; InfluxQL cung cấp cú pháp time-series quen thuộc với GROUP BY time(), selectors và transformations. Hãy chuyển theo ý nghĩa của phép tính, đặc biệt là group key, timestamp bucket, selector, counter reset và missing data. Với InfluxDB 3, ưu tiên SQL cho query mới, dùng InfluxQL khi feature đích đáp ứng, và không dựa vào Flux như một ngôn ngữ được hỗ trợ chính thức.

## Tài liệu tham khảo chính thức

1. [The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/) — trạng thái maintenance, phạm vi hỗ trợ v1/v2 và không hỗ trợ chính thức trên InfluxDB 3.
2. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — query language support, product differences và hướng migration.
3. [Enable Flux in InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/flux/installation/) — Flux có từ v1.8 và mặc định tắt.
4. [Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — pipeline, filter, group và table transformations.
5. [Flux aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — every, period, offset, timeSrc, timeDst và createEmpty.
6. [Flux pivot()](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/) — rowKey, columnKey, valueColumn và duplicate mapping.
7. [Flux group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — group key, grouping mode và thứ tự dữ liệu.
8. [Flux difference()](https://docs.influxdata.com/flux/v0/stdlib/universe/difference/) — difference, nonNegative, keepFirst và initialZero.
9. [InfluxDB 3 Core SQL time/date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — DATE_BIN và DATE_BIN_GAPFILL.
10. [InfluxDB 3 Core SQL aggregate and selector queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/) — GROUP BY, aggregates, selectors và timestamp.
11. [InfluxDB 3 Core SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/) — LAG, LEAD, PARTITION BY và window frames.
12. [InfluxDB 3 Core SQL gap filling](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/) — DATE_BIN_GAPFILL, INTERPOLATE và LOCF.
13. [InfluxDB 3 Core InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — các clause, metaquery và function đang được triển khai.
14. [InfluxDB 1 OSS InfluxQL GROUP BY time and fill](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — time windows và fill options.
15. [InfluxDB 3 Core query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL/InfluxQL support, Flux không được hỗ trợ và CLI query language.
