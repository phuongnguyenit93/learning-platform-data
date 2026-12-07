# Thiết kế dữ liệu thô, tổng hợp định kỳ và chính sách lưu giữ

## Mục tiêu thực hành

Một hệ thống time-series vận hành lâu dài cần giải quyết đồng thời ba việc:

1. Thu thập và giữ dữ liệu gốc đủ chi tiết để điều tra sự cố, kiểm tra cảm biến và tính lại kết quả.
2. Tạo các lớp dữ liệu tổng hợp theo cửa sổ thời gian để dashboard và báo cáo dài hạn không phải quét toàn bộ dữ liệu thô.
3. Xóa dữ liệu hết hạn theo chính sách đã thống nhất, đồng thời bảo đảm công việc tổng hợp hoàn tất trước khi dữ liệu nguồn bị loại bỏ.

Bài thực hành này xây dựng pipeline telemetry cho một nhà máy: cảm biến gửi nhiệt độ, áp suất, độ rung và bộ đếm năng lượng theo chu kỳ 10 giây. Dữ liệu được giữ theo ba độ phân giải: raw 10 giây, rollup 1 phút và rollup 1 giờ. Các khoảng lưu giữ bên dưới là ví dụ thiết kế để học và thử nghiệm; hệ thống thật phải chọn theo yêu cầu điều tra, vận hành, chi phí và quy định lưu trữ.

Phạm vi gồm Telegraf, mô hình measurement/tag/field, tính dung lượng, tổng hợp có trọng số, dữ liệu đến trễ, backfill và khác biệt triển khai trên InfluxDB 1.x, 2.x, 3 Core và 3 Enterprise.

## 1. Bài toán và kiến trúc đích

Giả sử nhà máy có 1.000 thiết bị. Mỗi thiết bị gửi một metric mỗi 10 giây. Đội vận hành cần:

- Xem dữ liệu 10 giây trong hai tuần gần nhất để điều tra rung động bất thường hoặc hiệu chuẩn cảm biến.
- Xem xu hướng theo phút trong 90 ngày để phân tích ca sản xuất và so sánh thiết bị.
- Xem xu hướng theo giờ trong khoảng hai năm để lập kế hoạch bảo trì và báo cáo năng lượng.
- Giữ sự kiện cảnh báo ở dạng chi tiết để biết chính xác điều gì đã xảy ra, thay vì chỉ lưu trung bình theo phút.
- Chấp nhận dữ liệu đến trễ trong một khoảng thời gian xác định; dữ liệu đến sau khoảng đó phải có quy trình backfill riêng.

Kiến trúc logic:

~~~text
Cảm biến / PLC / Gateway
          |
          | MQTT hoặc giao thức thiết bị
          v
       Telegraf
  parse JSON / gắn tag
  chuẩn hóa timestamp
          |
          | write raw, chu kỳ 10 giây
          v
   InfluxDB - raw
   sensor_raw (10s)
   retention 14 ngày
          |
          | task / CQ / scheduled downsampler
          v
   InfluxDB - rollup 1m
   sensor_1m
   retention 90 ngày
          |
          | task / CQ / scheduled downsampler
          v
   InfluxDB - rollup 1h
   sensor_1h
   retention 730 ngày

Sự kiện cảnh báo -----------------> alarm_events
                                    retention theo yêu cầu nghiệp vụ
~~~

Dữ liệu raw và rollup là các lớp dữ liệu riêng. Công việc tổng hợp đọc từ lớp nguồn và ghi kết quả sang lớp đích. Retention chỉ quản lý tuổi dữ liệu; nó không tự tính trung bình, tổng hoặc giá trị cực đại thay cho công việc downsampling.

Không xóa dữ liệu raw trước khi xác nhận rollup đã chạy thành công, có đủ dữ liệu và đã qua thời gian chờ dữ liệu đến trễ. Nếu cần lưu lâu để kiểm toán, phải có chính sách backup/archive riêng; retention trong InfluxDB không thay thế backup.

## 2. Thiết kế schema cho raw và rollup

### 2.1. Measurement và tag

Dùng measurement raw tên sensor_raw với các tag có số lượng giá trị hữu hạn và có ý nghĩa khi lọc:

| Tag | Ví dụ | Lý do |
|---|---|---|
| site | hcmc | Phân biệt nhà máy/khu vực |
| line | line-a | Lọc theo dây chuyền |
| device_id | press-04 | Xem lịch sử từng thiết bị |
| sensor_type | pressure | Phân biệt loại cảm biến nếu cùng measurement |

Không đưa timestamp, request ID, event ID, UUID của mỗi bản tin hoặc giá trị ngẫu nhiên vào tag. Những giá trị có số lượng rất lớn làm tăng series cardinality và chi phí index. Nếu cần giữ mã sự kiện duy nhất, thường lưu nó trong field hoặc một hệ thống sự kiện chuyên dụng.

Tag nên được giữ lại trong rollup nếu người dùng cần lọc theo tag đó. Nếu bỏ device_id khi tổng hợp, kết quả sẽ gộp nhiều thiết bị thành một chuỗi; sau này không thể khôi phục số liệu từng thiết bị từ rollup đó.

### 2.2. Field của dữ liệu raw

Một payload JSON mẫu từ gateway:

~~~json
{
  "ts": 1704074400000,
  "site": "hcmc",
  "line": "line-a",
  "device_id": "press-04",
  "sensor_type": "pressure",
  "temperature_c": 28.4,
  "pressure_kpa": 101.2,
  "vibration_mm_s": 0.31,
  "energy_wh_total": 19402,
  "energy_delta_wh": 1.7,
  "quality_ok": true
}
~~~

Dữ liệu sau khi Telegraf parse có ý nghĩa tương đương với Line Protocol:

~~~text
sensor_raw,site=hcmc,line=line-a,device_id=press-04,sensor_type=pressure temperature_c=28.4,pressure_kpa=101.2,vibration_mm_s=0.31,energy_wh_total=19402i,energy_delta_wh=1.7,quality_ok=true 1704074400000000000
~~~

Timestamp trong JSON ở ví dụ này là Unix mili giây; Telegraf phải được cấu hình đúng timestamp_format. InfluxDB lưu thời điểm theo UTC. Nếu gateway gửi giờ địa phương, payload phải có offset hoặc được parse bằng timezone đã xác định. Không cộng/trừ offset thêm lần nữa ở bước downsampling.

### 2.3. Field của dữ liệu tổng hợp

Không nên chỉ giữ mỗi giá trị trung bình. Một rollup 1 phút có thể cần các field:

| Field rollup | Cách tính từ raw | Mục đích |
|---|---|---|
| temperature_sum | Tổng nhiệt độ trong cửa sổ | Tính trung bình có trọng số ở cấp cao hơn |
| temperature_count | Số mẫu nhiệt độ hợp lệ | Nhận biết thiếu mẫu và tính trung bình |
| temperature_min | Nhiệt độ nhỏ nhất | Tìm mức thấp nhất |
| temperature_max | Nhiệt độ lớn nhất | Tìm đỉnh nhiệt độ |
| pressure_sum / pressure_count | Tổng và số mẫu áp suất | Tính trung bình chính xác |
| pressure_min / pressure_max | Cực trị áp suất | Kiểm tra giới hạn vận hành |
| vibration_max | Độ rung lớn nhất | Bắt đỉnh rung ngắn |
| energy_delta_wh | Năng lượng tăng trong cửa sổ | Tính tổng năng lượng tiêu thụ |

Có thể lưu thêm mean để query thuận tiện, nhưng vẫn nên giữ sum và count nếu cần gộp tiếp lên 1 giờ hoặc 1 ngày.

Sự kiện cảnh báo nên được lưu thành measurement riêng, ví dụ alarm_events, với tag site, line, device_id và severity; field có thể gồm alarm_code, observed_value, threshold và message. Không đưa event_id ngẫu nhiên thành tag nếu số lượng sự kiện rất lớn. Không downsample sự kiện cảnh báo như gauge: giữ thời điểm, mã lỗi và nội dung cần điều tra theo retention nghiệp vụ.

Measurement rollup 1 giờ có thể lưu temperature_sum, temperature_count, temperature_min, temperature_max, pressure_sum, pressure_count, pressure_min, pressure_max, vibration_max và energy_delta_wh. Dashboard tính trung bình bằng tổng sum chia tổng count.

### 2.4. Vì sao không được lấy trung bình của các trung bình một cách tùy tiện?

Giả sử một phút có 6 mẫu hợp lệ và phút kế tiếp chỉ có 2 mẫu. Trung bình của hai giá trị trung bình sẽ cho mỗi phút trọng số bằng nhau, dù số mẫu khác nhau.

Trung bình đúng cho cả hai phút là:

\[
\text{mean} =
\frac{\sum \text{temperature\_sum}}
     {\sum \text{temperature\_count}}
\]

Nếu chỉ có temperature_avg và không có count, không thể luôn tính lại trung bình chính xác khi gộp nhiều cửa sổ. Vì vậy, giữ sum và count là cách an toàn cho rollup nhiều tầng.

Với min/max, phép gộp đơn giản hơn: min của các giá trị min theo phút là min theo giờ; max của các giá trị max theo phút là max theo giờ.

### 2.5. Bộ đếm tích lũy và reset

Field energy_wh_total là bộ đếm tích lũy. Không cộng các giá trị bộ đếm này trong một cửa sổ. Ví dụ các giá trị 1000, 1005, 1010 không có nghĩa tiêu thụ 3.015 Wh; mức tăng trong khoảng chỉ là 10 Wh nếu không có reset.

Với một bộ đếm tăng đơn điệu, delta trong cửa sổ có thể tính từ giá trị cuối trừ giá trị đầu. Nhưng phải xử lý riêng:

- Thiết bị khởi động lại và bộ đếm trở về 0.
- Bộ đếm bị rollover ở giới hạn phần cứng.
- Mẫu đầu/cuối bị thiếu.
- Thiết bị gửi lại dữ liệu cũ hoặc timestamp sai thứ tự.

Nếu giá trị cuối nhỏ hơn giá trị đầu, không tự động lấy số âm làm mức tiêu thụ. Cần biết thiết bị reset về 0 hay rollover theo một modulus cụ thể. Nếu không có thông tin reset, đánh dấu cửa sổ không hợp lệ hoặc áp dụng quy tắc đã được nhà sản xuất xác nhận. Nên giữ raw để có thể tính lại delta khi phát hiện lỗi.

Trong các ví dụ pipeline tiếp theo, energy_delta_wh là mức tăng đã được gateway hoặc một bước xử lý reset-aware tính cho từng mẫu. Nếu nguồn chỉ gửi energy_wh_total, hãy bổ sung bước tính delta có state trước khi tạo field này; không lấy hiệu giữa các batch rời rạc mà bỏ qua reset hoặc mẫu bị thiếu.

## 3. Chọn retention cho từng lớp

Một cấu hình minh họa:

| Lớp dữ liệu | Độ phân giải | Thời gian lưu | Lý do |
|---|---:|---:|---|
| Raw | 10 giây | 14 ngày | Điều tra sự cố, kiểm tra cảm biến và tính lại rollup gần đây |
| Rollup 1m | 1 phút | 90 ngày | Báo cáo vận hành theo ca/ngày, phân tích xu hướng |
| Rollup 1h | 1 giờ | 730 ngày | Phân tích mùa vụ, bảo trì và báo cáo dài hạn |
| Alarm events | Theo sự kiện | Theo quy định, ví dụ 1 năm | Giữ nguyên nội dung và thời điểm cảnh báo |

Các khoảng này không phải mặc định của InfluxDB. Hãy hỏi người sử dụng dữ liệu: cần điều tra chi tiết trong bao lâu, báo cáo phải truy vấn được trong bao lâu, dữ liệu có yêu cầu pháp lý hay không và backup được lưu ở đâu.

### 3.1. Tính lượng điểm dữ liệu trước khi chọn thời gian lưu

Với một series gửi một điểm mỗi 10 giây:

- 86.400 giây/ngày chia 10 giây = 8.640 điểm/ngày/thiết bị.
- 1.000 thiết bị tạo 8,64 triệu điểm raw mỗi ngày.
- 14 ngày raw tương đương khoảng 120,96 triệu điểm.
- Rollup 1 phút tạo 1.440 điểm/ngày/thiết bị; 90 ngày tương đương 129,6 triệu điểm cho 1.000 thiết bị.
- Rollup 1 giờ tạo 24 điểm/ngày/thiết bị; 730 ngày tương đương 17,52 triệu điểm cho 1.000 thiết bị.

Đây là số lượng point theo giả định một series cho mỗi thiết bị ở mỗi lớp. Một point có thể chứa nhiều field. Nếu mỗi thiết bị có nhiều measurement hoặc tag set khác nhau, số point và số series sẽ tăng.

Công thức ước lượng:

\[
\text{points/day} =
\text{series count}
\times
\frac{86400}{\text{sampling interval in seconds}}
\]

Số point không phải số byte. Dung lượng thực còn phụ thuộc số tag, số field, độ dài chuỗi, cardinality, mức nén, shard/file layout và overhead index. Hãy đo dung lượng thực trên một mẫu đại diện rồi ngoại suy; không lấy số point nhân một hằng số byte tùy ý để chốt ngân sách.

Lưu ý: tổng point của rollup 1 phút có thể lớn hơn số point raw giữ 14 ngày vì rollup được lưu lâu hơn. Downsampling giảm độ phân giải theo thời gian, nhưng retention dài hơn vẫn có thể làm tổng dữ liệu lưu trữ tăng.

### 3.2. Khoảng trễ và thời gian dự phòng

Raw retention phải dài hơn tổng thời gian cần để:

- Nhận dữ liệu trễ tối đa từ gateway.
- Chờ task/CQ chạy và retry khi lỗi.
- Khôi phục sau thời gian database hoặc scheduler ngừng hoạt động.
- Kiểm tra chất lượng rollup và thực hiện backfill.
- Xử lý sự cố vận hành trước khi dữ liệu nguồn bị xóa.

Ví dụ, nếu thiết bị có thể gửi bù dữ liệu trong 24 giờ, task chạy mỗi giờ và đội vận hành cần thêm hai ngày để xử lý sự cố, retention raw 14 ngày có thể phù hợp hơn raw 2 ngày. Hãy dùng worst-case đã đo hoặc được thống nhất, không chỉ lấy độ trễ trung bình.

## 4. Thu thập dữ liệu bằng Telegraf

Telegraf có input plugin để đọc MQTT và parser JSON để chuyển payload thành measurement, tag, field và timestamp. Với JSON có cấu trúc đơn giản, có thể dùng json_v2 để khai báo rõ giá trị nào là tag, field và timestamp.

Ví dụ cấu hình input MQTT:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt-broker:1883"]
  topics = ["plant/+/sensors"]
  qos = 1
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_raw"
    timestamp_path = "ts"
    timestamp_format = "unix_ms"
    timestamp_timezone = "UTC"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "site"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "line"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "device_id"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "sensor_type"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "pressure_kpa"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "vibration_mm_s"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "energy_wh_total"
      type = "int"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "energy_delta_wh"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "quality_ok"
      type = "bool"
~~~

Đường dẫn JSON phải khớp payload thực tế. Nếu một topic có nhiều loại message hoặc field không phải lúc nào cũng xuất hiện, hãy dùng cấu hình optional có chủ đích và kiểm thử từng shape; không bật optional cho tất cả chỉ để che lỗi dữ liệu nguồn.

Timestamp trong ví dụ là Unix mili giây. Nếu gateway gửi RFC3339 có offset, dùng timestamp format tương ứng và kiểm tra timezone. Không để Telegraf tự gán thời điểm nhận nếu nghiệp vụ cần thời điểm cảm biến đo.

### 4.1. Chọn output theo phiên bản InfluxDB

InfluxDB 1.x:

~~~toml
[[outputs.influxdb]]
  urls = ["http://influxdb1:8086"]
  database = "plant"
  retention_policy = "raw_14d"
~~~

InfluxDB 2.x:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://influxdb2:8086"]
  token = "INFLUX_TOKEN_FROM_SECRET_STORE"
  organization = "ops"
  bucket = "plant-raw"
~~~

InfluxDB 3.x với Telegraf 1.38 trở lên:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "INFLUX_TOKEN_FROM_SECRET_STORE"
  database = "plant_raw"
~~~

Lưu token trong secret store hoặc biến môi trường; không commit token thật vào file cấu hình. Với InfluxDB 3, output plugin v3 dùng native HTTP API; các output plugin v1/v2 có thể dùng compatibility API nếu cần tương thích cấu hình cũ.

Chuỗi INFLUX_TOKEN_FROM_SECRET_STORE trong ví dụ chỉ là chỗ giữ chỗ. Thay bằng cú pháp tham chiếu secret store hoặc biến môi trường mà Telegraf deployment đang hỗ trợ; không dùng nguyên chuỗi giữ chỗ để kết nối.

Telegraf gom metric thành batch theo flush interval hoặc khi batch đủ lớn. Khi write thất bại, batch được giữ trong output buffer và thử lại ở lần flush sau. Buffer có giới hạn; nếu đích mất kết nối quá lâu và buffer đầy, Telegraf loại metric cũ nhất để nhận metric mới. Nếu không được phép mất dữ liệu khi mất kết nối kéo dài, hãy thiết kế durable message queue hoặc cơ chế spool riêng; không coi bộ nhớ buffer của Telegraf là kho lưu trữ bền vững.

MQTT consumer hỗ trợ delivery tracking; với cấu hình phù hợp, message được acknowledge sau khi output ghi thành công. Hãy thử nghiệm retry, reconnect, broker session và duplicate delivery trong môi trường của mình.

## 5. Tạo lớp lưu trữ theo phiên bản

### 5.1. InfluxDB 1.x: Retention Policy và Continuous Query

InfluxDB 1.x cho phép một database có nhiều retention policy. Một RP được đặt làm DEFAULT để writer không chỉ định RP sẽ ghi vào đó.

Tạo database và các RP:

~~~sql
CREATE DATABASE "plant";

CREATE RETENTION POLICY "raw_14d"
ON "plant"
DURATION 14d
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "rollup_90d"
ON "plant"
DURATION 90d
REPLICATION 1;

CREATE RETENTION POLICY "rollup_2y"
ON "plant"
DURATION 730d
REPLICATION 1;
~~~

Ví dụ trên dành cho single-node, do đó replication factor là 1. InfluxDB Enterprise cluster cần đặt replication theo topology và chính sách sẵn sàng của cụm.

Tạo CQ tổng hợp raw thành dữ liệu 1 phút:

~~~sql
CREATE CONTINUOUS QUERY "cq_sensor_1m"
ON "plant"
RESAMPLE EVERY 1m FOR 15m
BEGIN
  SELECT
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max",
    SUM("pressure_kpa") AS "pressure_sum",
    COUNT("pressure_kpa") AS "pressure_count",
    MAX("vibration_mm_s") AS "vibration_max",
    SUM("energy_delta_wh") AS "energy_delta_wh"
  INTO "rollup_90d"."sensor_1m"
  FROM "raw_14d"."sensor_raw"
  GROUP BY time(1m), *
END;
~~~

GROUP BY time(1m) tạo cửa sổ một phút. Dấu * giữ các tag trong kết quả để rollup vẫn có thể lọc theo site, line và device_id. Nếu không giữ tag, kết quả có thể gộp các thiết bị thành một series.

RESAMPLE EVERY 1m FOR 15m yêu cầu CQ chạy mỗi phút và xét lại cửa sổ dữ liệu gần đây dài 15 phút. FOR phải ít nhất bằng GROUP BY time interval hoặc EVERY interval để tránh khoảng trống giữa các lần chạy. Chọn thời gian FOR dựa trên độ trễ dữ liệu đã đo.

Tạo CQ từ rollup 1 phút lên 1 giờ:

~~~sql
CREATE CONTINUOUS QUERY "cq_sensor_1h"
ON "plant"
RESAMPLE EVERY 1h FOR 2h
BEGIN
  SELECT
    SUM("temperature_sum") AS "temperature_sum",
    SUM("temperature_count") AS "temperature_count",
    MIN("temperature_min") AS "temperature_min",
    MAX("temperature_max") AS "temperature_max",
    SUM("pressure_sum") AS "pressure_sum",
    SUM("pressure_count") AS "pressure_count",
    MAX("vibration_max") AS "vibration_max",
    SUM("energy_delta_wh") AS "energy_delta_wh"
  INTO "rollup_2y"."sensor_1h"
  FROM "rollup_90d"."sensor_1m"
  GROUP BY time(1h), *
END;
~~~

Để đọc trung bình nhiệt độ theo giờ, lấy tổng temperature_sum chia tổng temperature_count. Không lấy trung bình đơn giản của các temperature_avg theo phút nếu số mẫu giữa các phút khác nhau.

CQ cơ bản chạy trên dữ liệu realtime và tự tạo time range khi thực thi. Nếu cần xử lý dữ liệu lịch sử cũ hơn khoảng realtime của CQ, chạy truy vấn INTO có time range rõ ràng để backfill. Không giả định tạo CQ hôm nay sẽ tự tổng hợp toàn bộ lịch sử đã có trong database.

Kiểm tra CQ và RP bằng lệnh quản trị tương ứng, đồng thời query trực tiếp measurement đích. Retention enforcement của InfluxDB 1.x được kiểm tra định kỳ; mặc định khoảng kiểm tra là 30 phút. Dữ liệu vượt tuổi RP có thể còn tồn tại cho tới lần enforcement tiếp theo.

### 5.2. InfluxDB 2.x: Bucket retention và Flux Tasks

Trong InfluxDB 2.x, tách raw và rollup thành các bucket có retention riêng:

~~~bash
influx bucket create --name plant-raw --org ops --retention 14d
influx bucket create --name plant-1m --org ops --retention 90d
influx bucket create --name plant-1h --org ops --retention 730d
~~~

Một task Flux có thể chạy mỗi giờ, đợi thêm năm phút để nhận dữ liệu đến trễ, sau đó tổng hợp cửa sổ một phút. Ví dụ dưới đây minh họa việc giữ sum và count cho temperature để tính trung bình có trọng số về sau:

~~~flux
option task = {
    name: "plant-sensor-1m-temperature",
    every: 1h,
    offset: 5m,
}

source =
    from(bucket: "plant-raw")
        |> range(start: -duration(v: int(v: task.every) * 2))
        |> filter(fn: (r) =>
            r._measurement == "sensor_raw" and
            r._field == "temperature_c"
        )

temperatureSum =
    source
        |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
        |> set(key: "_field", value: "temperature_sum")

temperatureCount =
    source
        |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
        |> set(key: "_field", value: "temperature_count")

energyDelta =
    from(bucket: "plant-raw")
        |> range(start: -duration(v: int(v: task.every) * 2))
        |> filter(fn: (r) =>
            r._measurement == "sensor_raw" and
            r._field == "energy_delta_wh"
        )
        |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
        |> set(key: "_field", value: "energy_delta_wh")

union(tables: [temperatureSum, temperatureCount, energyDelta])
    |> set(key: "_measurement", value: "sensor_1m")
    |> to(bucket: "plant-1m", org: "ops")
~~~

Đây là skeleton cho field temperature. Trong task production, tạo thêm nhánh cho min, max, pressure và vibration; giữ nguyên các tag cần phân tích. Không đổi toàn bộ field sang một kiểu chung. Các field count là số nguyên; field tổng và cực trị là số phù hợp với dữ liệu nguồn.

Nếu chỉ cần trung bình của một field và không cần gộp tiếp có trọng số, có thể dùng aggregateWindow với fn: mean. Nhưng nếu 1m sẽ được tổng hợp lên 1h, lưu sum và count giúp kết quả không bị lệch khi có phút thiếu mẫu.

Task dùng task.every để xác định khoảng truy vấn và offset để trì hoãn thời điểm chạy. Ví dụ range trên đọc lại hai khoảng task.every gần nhất, giúp xử lý dữ liệu đến trễ trong khoảng đó. Điều chỉnh độ dài lookback và offset theo độ trễ thực tế; nếu thiết bị có thể gửi bù sau nhiều ngày, cần thêm quy trình backfill thay vì chỉ tăng task schedule một cách vô hạn.

Tạo task 1 giờ từ bucket 1 phút sang bucket 1 giờ theo cùng nguyên tắc: lọc sensor_1m, tổng temperature_sum và temperature_count, lấy min của temperature_min, max của temperature_max và tổng energy_delta_wh. Lưu kết quả vào plant-1h.

Lưu ý vận hành:

- Task không được bảo đảm chạy đúng tuyệt đối vào thời điểm lịch đã đặt; kiểm tra task run logs và trạng thái task.
- Nếu bucket nguồn có retention hữu hạn, task phải hoàn tất trước khi dữ liệu nguồn vượt bucket retention.
- Khi dữ liệu có thể đến trễ, dùng offset đủ lớn và khoảng range có overlap có chủ đích.
- Chạy một query hoặc task backfill riêng cho dữ liệu cũ hơn lookback của task.
- Kiểm tra output sau khi task chạy; task được tạo không có nghĩa rollup đã có đủ dữ liệu.

Retention enforcement của InfluxDB 2.x chạy định kỳ, mặc định khoảng 30 phút. Nó xóa shard group sau khi toàn bộ time range của shard group nằm ngoài retention period. Vì vậy dữ liệu có thể còn query được sau tuổi retention trong một khoảng phụ thuộc shard group duration và thời điểm enforcement.

### 5.3. InfluxDB 3 Core: database retention và Processing Engine

InfluxDB 3 Core hợp nhất khái niệm database và retention policy. Nếu chuyển từ InfluxDB 1.x, cần hiểu rằng RP không còn là thành phần retention độc lập trong data model của Core. Nếu chuyển từ InfluxDB 2.x, database tương ứng với bucket theo cách tổ chức dữ liệu.

Tạo ba database với thời gian lưu riêng:

~~~bash
influxdb3 create database --retention-period 14d plant_raw
influxdb3 create database --retention-period 90d plant_1m
influxdb3 create database --retention-period 730d plant_1h
~~~

Trong Core, retention period chỉ được đặt lúc tạo database và không thể thay đổi sau đó. Nếu cần thời gian lưu khác, phải tạo database mới với retention mong muốn rồi migrate dữ liệu theo kế hoạch.

InfluxDB 3 Core có Processing Engine để chạy Python plugin theo trigger. Processing Engine cần được bật bằng plugin directory; Docker và gói DEB/RPM có thể đã cấu hình sẵn, còn binary/source có thể cần khai báo plugin directory.

InfluxDB cung cấp Downsampler plugin chính thức. Ví dụ tạo trigger tổng hợp nhiệt độ, áp suất và rung động từ raw sang database 1 phút:

~~~bash
influxdb3 create trigger \
  --database plant_raw \
  --path "gh:influxdata/downsampler/downsampler.py" \
  --trigger-spec "every:1h" \
  --trigger-arguments 'source_measurement=sensor_raw,target_measurement=sensor_1m,target_database=plant_1m,interval=1m,window=2h,offset=5m,calculations=temperature_c:avg.pressure_kpa:avg.vibration_mm_s:max.energy_delta_wh:sum,specific_fields=temperature_c.pressure_kpa.vibration_mm_s.energy_delta_wh' \
  sensor_1m_downsample
~~~

Trong ví dụ:

- source_measurement là measurement nguồn.
- target_measurement là measurement đích.
- target_database là database chứa rollup.
- interval là độ phân giải của từng cửa sổ kết quả.
- window là khoảng lịch sử mỗi lần downsampling xử lý.
- offset dịch cửa sổ thời gian theo cấu hình plugin.
- calculations cho phép chỉ định phép tính theo từng field.
- specific_fields giới hạn các field được xử lý.

Downsampler plugin hỗ trợ các phép tính như avg, sum, min, max, median, count, stddev, first_value, last_value, var và approx_median. Mỗi record tổng hợp có metadata record_count, time_from và time_to để biết số điểm nguồn được gộp và khoảng timestamp nguồn.

Lệnh minh họa ở trên dùng avg cho temperature và pressure. record_count là số point nguồn được gộp, không mặc nhiên là số giá trị hợp lệ của từng field. Nếu field có thể vắng mặt ở một số point, không dùng record_count làm temperature_count; hãy dùng phép count riêng hoặc custom plugin để giữ count theo field. Khi trigger chạy mỗi giờ nhưng window là hai giờ, các lần chạy có vùng thời gian overlap. Trước khi bật production, kiểm thử duplicate output trên đúng bản InfluxDB 3 và chọn cách xử lý late data/backfill phù hợp; không coi ví dụ lịch chạy là bảo đảm upsert.

Tạo trigger thứ hai từ plant_1m sang plant_1h với cùng plugin, đổi database nguồn, measurement nguồn/đích, interval thành 1h và window phù hợp. Chỉ tổng hợp từ các field đã thiết kế để gộp đúng; nếu cần trung bình có trọng số, bảo đảm có sum/count tương ứng và kiểm tra phép tính của plugin/phiên bản đang triển khai.

Downsampler plugin cũng hỗ trợ HTTP-triggered downsampling để backfill theo batch. Dùng batch_size, backfill_start và backfill_end để chia dữ liệu lịch sử thành các lô vừa phải. Theo dõi log trong bảng system.processing_engine_logs; log có task ID để truy vết từng lần thực thi.

Lưu ý về tính lặp: khi chạy lại một khoảng thời gian, output có thể trùng measurement/tag/timestamp với rollup đã có. InfluxDB 3 Core không nên được giả định là luôn ghi đè duplicate point theo kiểu lần ghi sau thắng. Hãy thử nghiệm semantics trên đúng phiên bản; với backfill đã xuất bản, dùng quy trình staging/rebuild có kiểm soát và xác minh kết quả trước khi chuyển dashboard sang dữ liệu mới.

Retention của InfluxDB 3 Core được áp dụng ở thời điểm query: điểm vượt retention period sẽ bị lọc khỏi kết quả, dù file dữ liệu vật lý có thể chưa bị xóa ngay. Đơn vị hợp lệ gồm giờ, ngày, tuần, tháng và năm; mức tối thiểu thực tế là 1 giờ. Dùng none cho lưu vô hạn. Giá trị 0d có nghĩa dữ liệu hết hạn ngay khi query, khác với InfluxDB 1.x và 2.x nơi retention 0 có ý nghĩa lưu vô hạn.

### 5.4. InfluxDB 3 Enterprise: retention theo database và table

InfluxDB 3 Enterprise hỗ trợ database retention và table retention. Table retention ghi đè database retention cho table đó. Ví dụ, database mặc định giữ 90 ngày nhưng table raw có thể đặt 14 ngày và table audit có thể đặt một năm.

Cách thiết kế:

- Database retention đặt thời gian mặc định cho các table.
- Table retention dùng cho table có nhu cầu khác biệt, chẳng hạn raw telemetry lưu ngắn và audit event lưu lâu.
- Table retention được đặt khi tạo table; tài liệu hiện hành nêu không thể cập nhật table retention sau khi tạo.
- Database retention có thể cập nhật; table có retention riêng tiếp tục áp dụng thời gian riêng.

Enterprise cũng có Processing Engine và Downsampler plugin. Khi triển khai cụm, cần kiểm tra node chạy trigger, quyền truy cập dữ liệu, retry, log, object storage và chính sách vận hành của cụm. Không sao chép nguyên cấu hình Core sang Enterprise mà bỏ qua topology và license.

## 6. Truy vấn và xác minh các lớp dữ liệu

### 6.1. Query raw để điều tra thiết bị

InfluxQL:

~~~sql
SELECT
  "temperature_c",
  "pressure_kpa",
  "vibration_mm_s",
  "energy_wh_total",
  "energy_delta_wh"
FROM "raw_14d"."sensor_raw"
WHERE
  "site" = 'hcmc'
  AND "device_id" = 'press-04'
  AND time >= now() - 2h
ORDER BY time ASC;
~~~

Flux:

~~~flux
from(bucket: "plant-raw")
    |> range(start: -2h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_raw" and
        r.site == "hcmc" and
        r.device_id == "press-04"
    )
    |> keep(columns: ["_time", "_field", "_value", "site", "line", "device_id"])
    |> sort(columns: ["_time"])
~~~

SQL trong InfluxDB 3:

~~~sql
SELECT
  time,
  temperature_c,
  pressure_kpa,
  vibration_mm_s,
  energy_wh_total,
  energy_delta_wh
FROM sensor_raw
WHERE site = 'hcmc'
  AND device_id = 'press-04'
  AND time >= now() - INTERVAL '2 hours'
ORDER BY time;
~~~

Các truy vấn này dùng khoảng thời gian có giới hạn và tag filter cụ thể để giảm lượng dữ liệu phải quét.

### 6.2. Query rollup 1 phút

Để xem trung bình nhiệt độ 1 phút từ sum/count, công thức là temperature_sum chia temperature_count. Nếu dữ liệu được lưu theo dạng field trong một measurement, pivot hoặc phép tổng hợp tương ứng phải đưa sum và count về cùng hàng trước khi chia.

Nếu dùng InfluxQL với các field đã được lưu cùng point:

~~~sql
SELECT
  "temperature_sum" / "temperature_count" AS "temperature_avg",
  "temperature_min",
  "temperature_max",
  "vibration_max",
  "energy_delta_wh"
FROM (
  SELECT
    SUM("temperature_sum") AS "temperature_sum",
    SUM("temperature_count") AS "temperature_count",
    MIN("temperature_min") AS "temperature_min",
    MAX("temperature_max") AS "temperature_max",
    MAX("vibration_max") AS "vibration_max",
    SUM("energy_delta_wh") AS "energy_delta_wh"
  FROM "rollup_90d"."sensor_1m"
  WHERE
    "site" = 'hcmc'
    AND "device_id" = 'press-04'
    AND time >= now() - 24h
  GROUP BY time(1h), "site", "device_id"
)
~~~

Kết quả trả về mỗi giờ là phép tổng hợp từ các cửa sổ 1 phút. Nếu muốn xem từng phút, dùng GROUP BY time(1m) hoặc query trực tiếp các point rollup.

Truy vấn này giả định rollup 1 phút có các field temperature_sum và temperature_count. Nếu pipeline chỉ lưu temperature_avg, phải query theo field thực tế và không áp dụng công thức sum/count khi các field đó không tồn tại.

### 6.3. Query rollup 1 giờ bằng SQL InfluxDB 3

SQL date_bin gom timestamp vào cửa sổ thời gian. Ví dụ tính trung bình có trọng số và cực trị theo giờ từ dữ liệu 1 phút:

Truy vấn dưới đây cũng giả định measurement sensor_1m được thiết kế để giữ sum/count/min/max. Nếu Downsampler plugin chỉ ghi avg, hãy đổi truy vấn theo schema output thực tế hoặc bổ sung custom aggregation để lưu thống kê cần thiết.

~~~sql
SELECT
  date_bin(INTERVAL '1 hour', time) AS hour_start,
  site,
  line,
  device_id,
  SUM(temperature_sum) / NULLIF(SUM(temperature_count), 0) AS temperature_avg,
  MIN(temperature_min) AS temperature_min,
  MAX(temperature_max) AS temperature_max,
  MAX(vibration_max) AS vibration_max,
  SUM(energy_delta_wh) AS energy_delta_wh
FROM sensor_1m
WHERE time >= now() - INTERVAL '30 days'
GROUP BY 1, site, line, device_id
ORDER BY hour_start;
~~~

Nếu đã có measurement sensor_1h, query dashboard nên đọc trực tiếp từ đó thay vì mỗi lần tính lại từ raw. Kiểm tra các tag group có giữ đúng device/site/line và timestamp của rollup có đại diện cho đầu cửa sổ hay cuối cửa sổ theo quy ước của pipeline.

## 7. Dữ liệu đến trễ, resampling và backfill

Dữ liệu có thể đến trễ vì gateway mất mạng, broker giữ message, thiết bị gửi bù hoặc đồng hồ thiết bị sai. Nếu task chỉ đọc cửa sổ vừa kết thúc, điểm đến sau khi task chạy có thể không nằm trong rollup.

Thiết kế cần phân biệt:

- **Late arrival trong SLA:** dữ liệu đến trễ nhưng vẫn nằm trong khoảng chờ được chấp nhận; task chạy lại cửa sổ gần đây.
- **Backfill ngoài SLA:** dữ liệu đến sau khoảng chờ; chạy quy trình backfill riêng theo time range.
- **Data correction:** dữ liệu cũ được sửa từ nguồn; cần xác định rollup nào bị ảnh hưởng và tính lại có kiểm soát.

### 7.1. Chọn offset và lookback

Ví dụ thiết bị có thể gửi trễ tối đa 5 phút:

- Task chạy mỗi giờ.
- Offset 5 phút để chờ message đến sau ranh giới giờ.
- Lookback bao phủ đủ cửa sổ cần tính lại.
- Raw retention phải đủ dài để task phục hồi sau outage và backfill.

Đo độ trễ bằng timestamp sự kiện so với thời điểm nhận tại Telegraf/InfluxDB. Đừng đặt offset theo cảm tính. Nếu độ trễ p99 là 4 phút nhưng có trường hợp mất mạng 2 giờ, offset 5 phút chỉ xử lý độ trễ thường gặp; trường hợp 2 giờ vẫn cần backfill.

### 7.2. InfluxDB 1.x

CQ hoạt động trên dữ liệu realtime. RESAMPLE EVERY/FOR cho phép chạy lại khoảng gần đây, nhưng không tự động backfill toàn bộ lịch sử trước khi CQ được tạo. Dùng truy vấn INTO với time range tường minh để nạp dữ liệu cũ.

Trước khi raw RP hết hạn, kiểm tra CQ đã chạy đủ và measurement đích có đủ cửa sổ. Khoảng FOR phải đủ lớn để bao phủ trễ và lịch chạy, nhưng không nên tăng vô hạn vì sẽ làm CQ đọc lại nhiều dữ liệu.

### 7.3. InfluxDB 2.x

Task option offset trì hoãn execution nhưng giữ time range theo task schedule. Task downsampling nên chạy trước khi dữ liệu nguồn vượt bucket retention. Với dữ liệu cũ, chạy script Flux có range tường minh để backfill hoặc tạo quy trình chạy một lần riêng.

Task có thể thực thi lại vùng thời gian overlap. Nếu cùng measurement/tag/time được ghi lại, hãy hiểu rõ semantics ghi điểm trùng và bảo đảm giá trị tính lại ổn định. Giữ task query có giới hạn time range để tránh quét toàn bộ bucket trong mỗi lần chạy.

### 7.4. InfluxDB 3.x

Downsampler plugin hỗ trợ scheduled processing và HTTP backfill theo batch. Dùng scheduled window cho dữ liệu gần đây và endpoint backfill cho khoảng lịch sử cụ thể. Theo dõi task_id trong system.processing_engine_logs, xác nhận từng batch thành công và kiểm tra số record_count.

Không giả định retry hoặc chạy lại cửa sổ sẽ hoạt động như upsert trên mọi phiên bản InfluxDB 3. Nếu cần thay rollup cũ, hãy thử trên database test và xác nhận hành vi duplicate point, sau đó dùng quy trình rebuild/staging có thể kiểm soát và rollback.

## 8. Chính sách lưu giữ và thời điểm dữ liệu thực sự biến mất

Retention được áp dụng dựa trên timestamp của point so với thời gian hiện tại. Dữ liệu có timestamp cũ do backfill có thể đã hết hạn ngay khi ghi vào bucket/database có retention ngắn.

| Phiên bản | Đơn vị cấu hình | Cách enforcement |
|---|---|---|
| InfluxDB 1.x | Retention Policy trong database | Dịch vụ retention kiểm tra định kỳ và xóa shard đã hết hạn |
| InfluxDB 2.x | Retention period của bucket | Dịch vụ retention xóa shard group khi toàn bộ khoảng shard group vượt retention |
| InfluxDB 3 Core | Retention period của database | Query-time filter; file vật lý có thể được xóa sau đó |
| InfluxDB 3 Enterprise | Retention database và table | Query-time filter, sau đó dịch vụ retention dọn file/compaction |

Với InfluxDB 2.x, retention service mặc định chạy mỗi 30 phút. Dữ liệu có thể query được cho tới khi shard group bị xóa; thời gian tồn tại thực tế có thể lên tới retention period cộng shard group duration. Không kiểm thử retention bằng giả định dữ liệu biến mất đúng tại giây đạt tuổi retention.

Với InfluxDB 3 Core, point quá tuổi retention bị lọc khỏi kết quả query ngay cả khi file vật lý chưa bị xóa hoàn toàn. Đây là khác biệt quan trọng khi đối chiếu dung lượng object storage với số liệu query.

Với InfluxDB 1.x, dùng DURATION INF để lưu vô hạn; RP hữu hạn có thời gian tối thiểu một giờ. Với InfluxDB 2.x, retention bằng 0 (ví dụ 0s) có nghĩa lưu vô hạn; bucket hữu hạn có thời gian tối thiểu một giờ. Với InfluxDB 3 Core/Enterprise, duration 0 đánh dấu dữ liệu hết hạn ngay ở query time; dùng none nếu muốn lưu vô hạn. Đừng sao chép giá trị 0 giữa các thế hệ.

Retention không thay thế backup. Backup cần có lịch, phạm vi, thời gian lưu và bài kiểm tra restore riêng. Nếu yêu cầu pháp lý bắt buộc giữ bản gốc, không được chỉ dựa vào rollup vì dữ liệu chi tiết đã bị mất khi downsampling.

## 9. Kiểm thử nghiệm thu end-to-end

Thực hiện trên database/bucket thử nghiệm, với measurement và tag nhận diện riêng. Không dùng dữ liệu production để thử các RP ngắn hoặc retention 1 giờ.

### 9.1. Kiểm thử ingest

- Gửi ít nhất 30 điểm cách nhau 10 giây cho một device.
- Kiểm tra measurement, tag, field type và timestamp.
- Xác nhận timestamp đọc lại khớp thời điểm sự kiện UTC.
- Gửi một bản tin có field thiếu và một bản tin có giá trị sai kiểu để kiểm tra parser/validation.
- Ngắt kết nối broker hoặc InfluxDB trong thời gian ngắn; xác nhận retry, buffer và acknowledgement hoạt động theo thiết kế.

### 9.2. Kiểm thử rollup

Với 30 điểm raw trong 5 phút, rollup 1 phút phải có tối đa 5 cửa sổ cho device đó nếu mỗi cửa sổ có ít nhất một mẫu. Xác nhận:

- temperature_count bằng số mẫu temperature hợp lệ trong mỗi phút.
- temperature_sum bằng tổng các mẫu hợp lệ.
- temperature_min và temperature_max khớp dữ liệu raw.
- temperature_avg tính từ sum/count khớp kết quả tính độc lập.
- Tag site, line, device_id không bị mất.
- Cửa sổ không có dữ liệu không bị biến thành số 0 nếu số 0 không phải giá trị đo thật.

Sau đó tạo đủ dữ liệu 1 phút để kiểm tra rollup 1 giờ; xác nhận tổng count bằng tổng count theo phút và min/max không bị thay đổi sai.

### 9.3. Kiểm thử late arrival

1. Gửi các điểm của một cửa sổ 1 phút.
2. Chờ task/CQ xử lý lần đầu.
3. Gửi một điểm có event timestamp thuộc cửa sổ cũ nhưng đến muộn trong khoảng SLA.
4. Chờ task chạy lại hoặc thực hiện resample.
5. Kiểm tra sum, count, min/max của rollup được cập nhật đúng theo semantics của phiên bản.
6. Gửi một điểm ngoài SLA và xác nhận quy trình backfill được kích hoạt.
7. Kiểm tra log có thể truy ra source time range, task run và kết quả.

### 9.4. Kiểm thử retention

Không chờ 14 ngày hoặc 90 ngày trong CI. Tạo môi trường test riêng với retention nhỏ nhất được phiên bản hỗ trợ, thường là 1 giờ, và dùng dữ liệu có timestamp kiểm soát.

- Kiểm tra cấu hình retention đúng trên RP/bucket/database/table.
- Kiểm tra điểm trong hạn vẫn query được.
- Kiểm tra điểm vượt hạn được lọc/xóa theo semantics của phiên bản.
- Với v1/v2, chờ retention enforcement service và shard boundary phù hợp; không assert xóa tức thời.
- Với v3, xác nhận query-time filter trước, sau đó quan sát quá trình dọn dữ liệu vật lý.
- Kiểm tra rollup còn tồn tại sau khi raw hết hạn.
- Kiểm tra backup/restore độc lập với retention.

### 9.5. Tiêu chí nghiệm thu

| Tiêu chí | Kết quả cần đạt |
|---|---|
| Ingest | Không mất tag/field và timestamp đúng |
| Raw | Có thể truy vấn dữ liệu chi tiết trong khoảng raw retention |
| Rollup 1m | Sum/count/min/max khớp dữ liệu nguồn |
| Rollup 1h | Trung bình có trọng số và cực trị đúng |
| Late data | Dữ liệu trong SLA được đưa vào rollup |
| Backfill | Khoảng lịch sử có thể chạy lại và đối chiếu |
| Retention | Mỗi lớp hết hạn đúng chính sách |
| Observability | Có log task/CQ, số điểm đầu vào/đầu ra và lỗi |
| Recovery | Có thể phục hồi sau outage mà không xóa raw quá sớm |

## 10. Giám sát pipeline và xử lý lỗi

Theo dõi ít nhất các chỉ số:

- Số message/metric nhận được từ broker.
- Số metric Telegraf parse thành công và bị loại.
- Output buffer của Telegraf, số lần retry và thời gian write.
- Số điểm raw theo từng thiết bị và độ trễ event-time so với ingest-time.
- Lần chạy gần nhất của CQ/task/trigger và trạng thái thành công.
- Số record được downsample, record_count, time_from và time_to.
- Số cửa sổ rollup bị thiếu, số mẫu trong mỗi cửa sổ và thời gian hoàn tất.
- Dung lượng raw/rollup, tốc độ tăng dữ liệu và thời gian còn lại trước khi raw hết hạn.

Bảng chẩn đoán:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Raw có dữ liệu nhưng rollup trống | CQ/task chưa chạy, filter sai, source measurement sai | Xem lịch chạy, query nguồn với đúng time range và tag |
| Rollup thiếu các phút cuối | Task chạy trước khi dữ liệu đến, offset/lookback quá ngắn | So sánh event-time/ingest-time và tăng khoảng chờ theo SLA |
| Trung bình 1h lệch | Trung bình của trung bình không có trọng số | Dùng tổng sum chia tổng count |
| Tổng năng lượng rất lớn | Cộng bộ đếm tích lũy thay vì tính delta | Kiểm tra counter reset và phép tính delta |
| Tag biến mất ở rollup | GROUP BY không giữ tag hoặc pipeline đổi group key | Kiểm tra GROUP BY *, group key Flux hoặc GROUP BY SQL |
| Raw biến mất trước khi rollup xong | Retention ngắn hơn lịch chạy/lookback/outage | Tăng raw retention và chạy rollup trước hạn |
| Dữ liệu cũ không được CQ xử lý | CQ chỉ chạy realtime | Backfill bằng INTO query có time range |
| Task v2 chạy trễ | Scheduler không cam kết chạy chính xác từng giây | Xem task run logs và thời gian thực thi |
| Dữ liệu hết hạn nhưng dung lượng chưa giảm | Enforcement/compaction chưa hoàn tất | Kiểm tra shard group hoặc retention service |
| Rollup v3 thay đổi không như mong đợi sau retry | Duplicate point không có semantics last-write-wins được bảo đảm | Kiểm tra đúng version và dùng quy trình rebuild có kiểm soát |

## 11. Quy tắc thiết kế để tránh mất dữ liệu và sai số

- Giữ raw đủ lâu để phục hồi task sau outage và xử lý late data.
- Chỉ giảm retention raw sau khi rollup đã được xác minh.
- Không gộp mất tag mà dashboard hoặc nghiệp vụ còn cần.
- Giữ sum/count khi cần tổng hợp nhiều tầng.
- Không lấy trung bình của trung bình nếu số mẫu mỗi cửa sổ có thể khác nhau.
- Không cộng bộ đếm tích lũy; tính delta và xử lý reset/rollover.
- Không điền 0 vào cửa sổ trống nếu 0 có ý nghĩa khác với “không có mẫu”.
- Định nghĩa timestamp event-time và ingest-time riêng trong log/monitoring.
- Dùng offset/lookback có căn cứ từ phân bố late arrival.
- Backfill theo batch có giới hạn, ghi log và đối chiếu số điểm.
- Tránh tag cardinality không cần thiết.
- Theo dõi query và dung lượng riêng cho từng lớp dữ liệu.
- Có backup và bài kiểm tra restore ngoài retention.

## 12. Kịch bản thực hành hoàn chỉnh

Triển khai một môi trường thử với 3 database/bucket:

- plant_raw: dữ liệu 10 giây, giữ 14 ngày.
- plant_1m: dữ liệu tổng hợp 1 phút, giữ 90 ngày.
- plant_1h: dữ liệu tổng hợp 1 giờ, giữ 730 ngày.

Cấu hình Telegraf đọc MQTT JSON, chuẩn hóa timestamp Unix mili giây và ghi raw. Tạo dữ liệu thử cho ba thiết bị với site và line khác nhau. Xác nhận dữ liệu raw có đúng số mẫu và đúng tag.

Tiếp theo tạo task/CQ/trigger tổng hợp 1 phút. Mỗi cửa sổ cần có temperature_sum, temperature_count, temperature_min, temperature_max, pressure_sum, pressure_count, vibration_max và energy_delta_wh. Đối chiếu một cửa sổ bằng cách query raw rồi tự tính kết quả độc lập.

Tạo rollup 1 giờ từ dữ liệu 1 phút. Tính temperature_avg bằng tổng temperature_sum chia tổng temperature_count. Kiểm tra min/max, số mẫu và energy_delta_wh. Đảm bảo tag vẫn giữ đúng device/site/line.

Gửi một mẫu đến trễ 3 phút để kiểm tra offset/lookback. Sau đó gửi một mẫu trễ 2 giờ để chạy backfill. Kiểm tra log, khoảng thời gian được xử lý và kết quả sau backfill.

Cuối cùng tạo môi trường retention test riêng. Dùng retention 1 giờ, ghi điểm có timestamp trong hạn và ngoài hạn, quan sát hành vi query và enforcement theo phiên bản. Xác nhận rollup còn tồn tại sau khi raw hết hạn. Lưu lại cấu hình, query, kết quả và log làm artifact nghiệm thu.

## Tài liệu tham khảo chính thức

- [InfluxDB 1.x: Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/)
- [InfluxDB 1.x: Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/)
- [InfluxDB 1.x: Retention enforcement configuration](https://docs.influxdata.com/influxdb/v1/administration/config/)
- [InfluxDB 2.x: Downsample data with tasks](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/)
- [InfluxDB 2.x: Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/)
- [InfluxDB 2.x: Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/)
- [InfluxDB 2.x: Create a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/)
- [InfluxDB 3 Core: Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/)
- [InfluxDB 3 Core: Create database and set retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
- [InfluxDB 3 Core: Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/)
- [InfluxDB 3 Core: Downsampler plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/downsampler/)
- [InfluxDB 3 Enterprise: Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/)
- [InfluxDB 3 Core: SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/)
- [Telegraf: JSON v2 input data format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/)
- [Telegraf: Collect data from MQTT](https://docs.influxdata.com/telegraf/v1/examples/collect-mqtt/)
- [Telegraf: InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/)
- [Telegraf: Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/)

