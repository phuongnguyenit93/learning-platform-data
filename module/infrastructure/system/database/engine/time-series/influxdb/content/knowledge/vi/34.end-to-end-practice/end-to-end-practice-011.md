# Đánh giá dự án bằng độ đúng dữ liệu, khả năng phục hồi và mục tiêu hiệu năng

> **Chương:** Thực hành tổng hợp  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Tình huống xuyên suốt:** Xây dựng nền tảng telemetry cho kho lạnh nhiều khu vực. Cảm biến gửi nhiệt độ, độ ẩm và trạng thái cửa; Telegraf thu thập qua MQTT và ghi vào InfluxDB; nhóm vận hành truy vấn dashboard, phát hiện dữ liệu sai/mất, kiểm tra backup và diễn tập phục hồi. Bài tập trung vào cách nghiệm thu một dự án bằng bằng chứng dữ liệu, recovery và hiệu năng thay vì chỉ xác nhận dịch vụ đã chạy.

## 1. Mục tiêu nghiệm thu dự án

Một dự án InfluxDB chỉ được xem là sẵn sàng khi ba câu hỏi đều có câu trả lời đo được:

1. **Dữ liệu có đúng và đủ không?** Điểm đo có đúng thiết bị, đơn vị, kiểu dữ liệu và thời điểm; có mất, trùng, đến muộn hoặc sai phạm vi giá trị không?
2. **Có phục hồi được không?** Khi mất node, hỏng volume, lỗi object storage hoặc thao tác nhầm, nhóm có thể khôi phục dữ liệu và dịch vụ trong RPO/RTO đã cam kết không?
3. **Có đáp ứng hiệu năng không?** Hệ thống có nhận ingest peak, phục vụ query đồng thời và duy trì headroom tài nguyên theo SLO không?

Ba nhóm tiêu chí phải được kiểm tra riêng và liên kết trong một bài end-to-end. Ví dụ, write API trả HTTP 204 chỉ chứng minh request được chấp nhận theo semantics của endpoint; nó chưa chứng minh dữ liệu không thiếu, không sai timestamp, đã được backup hoặc query dashboard đáp ứng latency mục tiêu.

Kết quả nghiệm thu cần gồm:

- Mô tả kiến trúc, version/edition và cấu hình triển khai.
- Hợp đồng dữ liệu cùng bộ dữ liệu chuẩn có thể tái tạo.
- Kết quả đối chiếu dữ liệu nguồn với dữ liệu InfluxDB.
- Kết quả query và dashboard theo workload đại diện.
- Biên bản backup, restore thử nghiệm và phép đo RPO/RTO.
- Báo cáo tải ghi, truy vấn đồng thời, tài nguyên và điểm bão hòa.
- Danh sách rủi ro còn lại, chủ sở hữu và hành động trước go-live.

## 2. Kịch bản dự án kho lạnh

Giả sử doanh nghiệp có 20 kho, mỗi kho có 50 cảm biến. Mỗi cảm biến gửi một bản ghi mỗi 10 giây gồm nhiệt độ, độ ẩm và trạng thái cửa. Ngoài ra, hệ thống nhận event như cửa mở, mất kết nối hoặc pin yếu.

| Thành phần | Giả định thiết kế |
| --- | --- |
| Số kho | 20 |
| Cảm biến mỗi kho | 50 |
| Tổng cảm biến | 1.000 |
| Chu kỳ telemetry | 10 giây |
| Field mỗi điểm telemetry | temperature_c, humidity_pct, door_open |
| Dữ liệu sự kiện | Door open/close, offline/online, low battery |
| Lưu trữ chi tiết | 30 ngày, điều chỉnh theo chính sách doanh nghiệp |
| Người dùng dashboard | Vận hành kho, giám sát trung tâm, đội kỹ thuật |
| Đường đi dữ liệu | Sensor → MQTT broker → Telegraf → InfluxDB → query/dashboard/alert |

Tải trung bình của telemetry:

~~~text
points_per_interval = 20 warehouses × 50 sensors = 1,000 points
interval_seconds = 10
average_ingest = 1,000 / 10 = 100 points/second
~~~

Một điểm chứa ba field nên số field value mỗi giây là khoảng 300, nhưng throughput point vẫn là 100 point/s. Không nhầm point rate với field-value rate hoặc HTTP request rate.

Để lập capacity, bổ sung kịch bản peak như reconnect đồng loạt sau mất mạng, gửi bù dữ liệu trễ và tăng số cảm biến. Ví dụ peak multiplier 5 lần cho ra 500 point/s trong giai đoạn burst. Đây là giả định của bài tập; dự án thật phải lấy từ telemetry nguồn và lịch sử vận hành.

## 3. Kiến trúc và trách nhiệm từng thành phần

~~~text
Sensors / PLC
    |
    | MQTT telemetry + events
    v
MQTT broker
    |
    | QoS / retained session / reconnect
    v
Telegraf agents
    |
    | parse, tag, batch, retry
    v
InfluxDB write API
    |
    +--> Time-series storage / WAL / compaction
    |
    +--> Query API
             |
             +--> Dashboard
             +--> Alert evaluation
             +--> Data quality reconciliation
    |
    +--> Backup target / restore environment
~~~

| Thành phần | Trách nhiệm | Bằng chứng cần nghiệm thu |
| --- | --- | --- |
| Sensor/PLC | Đo và đóng dấu thời gian nguồn | Device ID, sequence, timestamp, đơn vị và firmware |
| MQTT broker | Nhận, giữ và chuyển tiếp message | QoS, session, retained policy, queue depth và message loss |
| Telegraf | Parse, chuẩn hóa tag/field, batch và gửi | Config version, input/output errors, buffer, retry |
| InfluxDB | Persist và query time-series | Version, API, auth, storage engine, write/query metrics |
| Dashboard/alert | Biến dữ liệu thành thông tin vận hành | Query đúng, ngưỡng cảnh báo, thời gian phát hiện |
| Backup target | Lưu bản sao độc lập | Backup ID, thời điểm, checksum/inventory và quyền truy cập |
| Recovery environment | Chứng minh khả năng khôi phục | Restore log, data reconciliation và thời gian phục hồi |

Thiết kế phải chỉ rõ nơi kết thúc TLS, nơi giữ credential, network boundary và trách nhiệm khi message bị retry. Một hệ thống có nhiều thành phần nhưng không có chủ sở hữu cho queue, backup và alert sẽ khó nghiệm thu.

## 4. Định nghĩa SLO, RPO và RTO trước khi triển khai

Không chọn ngưỡng sau khi đã nhìn thấy kết quả benchmark. Chủ dự án và người vận hành cần thống nhất mục tiêu trước.

Ví dụ tiêu chí khởi đầu cho bài tập:

| Mục tiêu | Giá trị minh họa | Cách đo |
| --- | --- | --- |
| Ingest availability | ≥ 99,9% trong cửa sổ tháng | Tỷ lệ request ghi thành công và khoảng mất dịch vụ |
| Write latency | p95 ≤ 500 ms ở tải mục tiêu | Client đo từ gửi batch đến nhận response |
| Dashboard query | p95 ≤ 2 giây, p99 ≤ 5 giây | Query set cố định, số user đồng thời xác định |
| Data completeness | ≥ 99,99% trong cửa sổ nghiệm thu | Đối chiếu expected source sequence với dữ liệu đã query |
| Timestamp correctness | Sai lệch ≤ 2 giây với nguồn đã đồng bộ NTP | So sánh event time với reference clock |
| RPO | ≤ 5 phút | Điểm dữ liệu gần nhất có thể khôi phục sau sự cố |
| RTO | ≤ 30 phút | Từ lúc bắt đầu incident đến lúc dịch vụ và dữ liệu đạt tiêu chí phục hồi |
| Recovery validation | 100% test cases quan trọng đạt | Query, count, range, aggregate và checksum |

Các con số trên chỉ là ví dụ để xây dựng bài nghiệm thu. Chúng không phải cam kết mặc định của InfluxDB. RPO/RTO phải phù hợp backup cadence, durability mode, topology, provider và khả năng thực hiện của đội vận hành.

**Phân biệt:** RPO nói lượng dữ liệu có thể mất theo thời gian; RTO nói thời gian để dịch vụ trở lại mức hoạt động được. Backup chạy mỗi giờ không tự động bảo đảm RPO một giờ nếu backup không nhất quán hoặc chưa từng restore thử.

## 5. Hợp đồng dữ liệu và mô hình time-series

### 5.1. Chuẩn hóa measurement, tags, fields và timestamp

Telemetry mẫu:

~~~text
coldroom,site=HCM-01,warehouse=WH-01,device=sensor-007 temperature_c=4.2,humidity_pct=65.0,door_open=false 1735689600000000000
~~~

- Measurement: coldroom.
- Tags: site, warehouse, device; là định danh/thuộc tính dùng để lọc và nhóm.
- Fields: temperature_c, humidity_pct, door_open; là giá trị đo.
- Timestamp: Unix epoch nanosecond trong ví dụ.

Hợp đồng dữ liệu phải ghi tên, kiểu, đơn vị, miền hợp lệ, nullable behavior và nguồn của từng field. Ví dụ temperature_c là float theo độ C, humidity_pct là float theo phần trăm, door_open là boolean.

Không lưu số serial thay đổi liên tục hoặc message UUID thành tag nếu không cần filter theo chúng; tag cardinality tăng có thể làm chi phí index và storage tăng. Nếu cần kiểm toán event duy nhất, thiết kế event identity riêng và đánh giá cardinality có chủ đích.

### 5.2. Quy tắc timestamp

- Dùng event time do sensor phát sinh, không mặc định dùng thời điểm Telegraf nhận message.
- Đồng bộ clock của sensor/gateway bằng NTP hoặc cơ chế tương đương.
- Chuẩn hóa timezone ở tầng ingest; Unix epoch không chứa timezone offset.
- Ghi rõ precision khi gửi qua HTTP API.
- Kiểm tra timestamp quá xa tương lai/quá cũ, timestamp bằng 0 và sai đơn vị ms/ns.
- Định nghĩa chính sách cho dữ liệu đến muộn và dữ liệu replay.

InfluxDB point identity dựa trên measurement/table, tag set và timestamp. Với InfluxDB 1.x/2.x, ghi lại cùng identity sẽ hợp nhất field set; nếu cùng field key xuất hiện, giá trị của lần ghi mới thắng. Với InfluxDB 3, field set cũng được hợp nhất nhưng giá trị của field trùng key không có thứ tự overwrite được bảo đảm; không dùng cùng timestamp/tag set để cập nhật trạng thái mới nhất. Gửi lại cùng identity không tạo hai event độc lập. Nếu cần lưu mọi lần thay đổi, dùng append-only pattern với timestamp duy nhất hoặc tag định danh duy nhất và chấp nhận chi phí cardinality; không chỉ thêm một field event_id vì field không làm point identity khác đi.

### 5.3. Quy tắc kiểu dữ liệu

Một field không nên thay đổi kiểu tùy theo thiết bị hoặc firmware. Ví dụ temperature_c lúc là float, lúc là chuỗi "4.2" sẽ gây lỗi parse hoặc schema/type conflict tùy engine/version.

Hợp đồng cần xác định:

| Field | Kiểu | Đơn vị | Ví dụ kiểm tra |
| --- | --- | --- | --- |
| temperature_c | Float | °C | Trong miền vật lý đã thỏa thuận |
| humidity_pct | Float | % | 0–100 |
| door_open | Boolean | Không có | true/false |
| battery_pct | Float hoặc integer đã thống nhất | % | 0–100 |
| sequence_no | Integer | Không có | Tăng theo từng thiết bị |

Không biến dữ liệu lỗi thành 0 để “đủ điểm”. Giá trị thiếu, parse error và giá trị ngoài miền phải được ghi nhận riêng để có thể điều tra.

## 6. Thu thập bằng Telegraf qua MQTT

### 6.1. Payload và topic

Một topic có thể theo mẫu:

~~~text
sensors/HCM-01/WH-01/sensor-007/telemetry
sensors/HCM-01/WH-01/sensor-007/events
~~~

Payload telemetry dùng line protocol:

~~~text
coldroom,site=HCM-01,warehouse=WH-01,device=sensor-007 temperature_c=4.2,humidity_pct=65.0,door_open=false 1735689600000000000
~~~

Telegraf inputs.mqtt_consumer có thể parse payload dạng line protocol bằng data_format = "influx". Có thể giữ topic làm tag để trace nguồn message; tránh giữ topic chứa giá trị ngẫu nhiên hoặc token.

### 6.2. Cấu hình Telegraf cho InfluxDB 3

Telegraf 1.38+ có output plugin outputs.influxdb_v3 để ghi trực tiếp vào InfluxDB 3 Core/Enterprise. Ví dụ cấu hình tối giản:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt-broker:1883"]
  topics = ["sensors/#"]
  client_id = "telegraf-coldchain-01"
  data_format = "influx"
  qos = 1

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "${INFLUX_TOKEN}"
  database = "coldchain"
  sync = true
~~~

Đây là ví dụ cấu hình cần điều chỉnh theo broker, TLS, QoS, số agent và chính sách retry. Không đưa token thật vào file version control. Dùng environment variable hoặc secret store; trên production dùng TLS và giới hạn quyền token cho đúng database.

sync = true giữ chế độ chờ WAL persistence trước khi output xác nhận write theo semantics của plugin/server. Đặt sync = false có thể giảm latency nhưng làm suy yếu bảo đảm durability của response; không bật trong bài nghiệm thu durability nếu chưa có quyết định rủi ro được phê duyệt.

### 6.3. Telegraf cho InfluxDB 1.x và 2.x

Chọn output plugin đúng thế hệ:

| Server | Telegraf output | Cấu hình định tuyến |
| --- | --- | --- |
| InfluxDB 1.x | outputs.influxdb | URL, database, retention policy và auth theo cấu hình v1 |
| InfluxDB 2.x | outputs.influxdb_v2 | URL, token, organization và bucket |
| InfluxDB 3.x | outputs.influxdb_v3 | URL, token và database; yêu cầu Telegraf 1.38+ |

Với InfluxDB 3, Telegraf cũ có thể dùng output v1/v2 qua compatibility API. Khi dùng outputs.influxdb_v2 cho InfluxDB 3 Core, organization đặt rỗng và bucket mang tên database. Với dự án mới, ưu tiên native v3 output khi phiên bản Telegraf đáp ứng.

### 6.4. Kiểm tra cấu hình trước khi chạy

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

--test giúp xem metric được parse; service input như MQTT có thể cần broker hoạt động và không phải lúc nào cũng xuất kết quả qua --test. Dùng --once hoặc chạy agent trong môi trường thử nghiệm theo hành vi plugin. Sau đó kiểm tra log output, buffer, retry và số message nhận.

## 7. Chuẩn bị InfluxDB và phân biệt API theo version

| Phiên bản | Port mặc định | API ghi thường dùng | Query language |
| --- | ---: | --- | --- |
| InfluxDB 1.x | 8086 | POST /write?db=... | InfluxQL |
| InfluxDB 2.x | 8086 | POST /api/v2/write?org=...&bucket=... | Flux; InfluxQL qua compatibility API |
| InfluxDB 3 Core/Enterprise | 8181 | POST /api/v3/write_lp?db=... | SQL và InfluxQL |

Đừng dùng URL/port/token của thế hệ này cho thế hệ khác mà không xác nhận compatibility mode. Kiểm tra version qua /ping, sau đó thử đúng API và quyền token.

### 7.1. Kiểm tra ghi thử

InfluxDB 3:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=coldchain&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'coldroom,site=HCM-01,warehouse=WH-01,device=sensor-007 temperature_c=4.2,humidity_pct=65.0,door_open=false 1735689600000000000'
~~~

InfluxDB 3 /api/v3/write_lp hỗ trợ accept_partial. Mặc định cho phép ghi các line hợp lệ khi một số line lỗi; response có thể là HTTP 400 kèm thông tin partial write. Trong bước nghiệm thu dữ liệu chuẩn, dùng accept_partial=false để batch bị từ chối toàn bộ nếu có line không hợp lệ, giúp test phát hiện lỗi rõ ràng. Đây là lựa chọn cho phép thử; workload production cần quyết định partial-write policy theo yêu cầu ingest.

InfluxDB 2.x:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @telemetry.lp
~~~

InfluxDB 1.x:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=coldchain&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @telemetry.lp
~~~

Response 204 No Content cho biết batch được chấp nhận theo API; tiếp tục query và đối chiếu để xác minh tính đúng dữ liệu.

### 7.2. Timestamp precision

InfluxDB 1.x/2.x yêu cầu precision phù hợp với timestamp gửi lên. InfluxDB 3 native write API hỗ trợ precision=auto và các đơn vị cụ thể như second, millisecond, microsecond, nanosecond. Trong nghiệm thu, nên chỉ định rõ precision để tránh phụ thuộc suy đoán. Một timestamp mili giây bị gửi như nano giây có thể làm dữ liệu rơi vào năm/thời điểm không mong đợi.

## 8. Xây dựng bộ dữ liệu chuẩn và phép đối chiếu

### 8.1. Golden dataset

Tạo một bộ dữ liệu nhỏ, có expected result biết trước:

| Thiết bị | Thời điểm UTC | Nhiệt độ | Độ ẩm | Cửa |
| --- | --- | ---: | ---: | --- |
| sensor-007 | 2025-01-01 00:00:00 | 4.2 | 65.0 | false |
| sensor-007 | 2025-01-01 00:00:10 | 4.3 | 64.8 | false |
| sensor-007 | 2025-01-01 00:00:20 | 8.5 | 66.1 | true |
| sensor-008 | 2025-01-01 00:00:00 | 3.9 | 61.0 | false |

Lưu golden dataset cùng manifest gồm số line, số thiết bị, khoảng thời gian, expected count theo measurement và expected aggregate. Dùng bản sao bất biến để chạy lại sau mỗi lần thay config hoặc version.

### 8.2. Đối chiếu completeness

Đối chiếu theo từng cửa sổ thời gian và từng device:

~~~text
expected_points = active_devices × expected_samples_per_device
observed_unique_points = count_distinct(device, timestamp, measurement)
missing_points = max(0, expected_points - observed_unique_points)
completeness = observed_unique_points / expected_points × 100%
~~~

observed_unique_points phải được tính theo identity mong đợi, không lấy tổng số dòng thô nếu có replay. Theo dõi duplicate_count riêng; nếu observed count lớn hơn expected, completeness không được báo trên 100%. Không lấy số điểm toàn database làm bằng chứng duy nhất. Một thiết bị có thể mất toàn bộ dữ liệu trong khi tổng count vẫn gần đúng do thiết bị khác gửi bù. Đối chiếu theo device, interval và source sequence để định vị khoảng thiếu.

### 8.3. Kiểm tra duplicate và replay

Với mỗi device, kiểm tra sequence number và timestamp:

- Sequence bị lặp có thể là broker redelivery hoặc Telegraf retry.
- Sequence nhảy có thể là mất message hoặc nguồn không phát liên tục.
- Timestamp lặp có thể hợp lệ nếu cùng sample được replay; nhưng không tạo hai point độc lập nếu identity trùng.
- Cùng timestamp nhưng giá trị khác cần điều tra clock reset, correction hoặc overwrite. Với InfluxDB 3, không dựa vào overwrite để giữ giá trị mới nhất vì kết quả duplicate có thể không xác định.

Định nghĩa chính sách replay: giữ bản đầu, giữ bản mới nhất, hoặc ghi correction có audit. InfluxDB không tự cung cấp một event ledger bất biến chỉ vì dữ liệu được gửi bằng line protocol.

### 8.4. Kiểm tra range và invariant

Kiểm tra:

- Nhiệt độ ngoài miền cảm biến/thiết bị được khai báo.
- Độ ẩm ngoài 0–100%.
- Field boolean có chuỗi "true"/"false" thay vì boolean thật.
- Timestamp tương lai hoặc quá cũ so với cửa sổ chấp nhận.
- Thiết bị không hoạt động vẫn gửi dữ liệu.
- Một thiết bị đổi site/warehouse nhưng tag không được cập nhật đúng.
- Firmware/schema version thay đổi kiểu field.

Giá trị ngoài miền không nhất thiết phải bị xóa; lưu raw evidence hoặc quarantine theo thiết kế để điều tra. Không biến lỗi thành giá trị hợp lệ bằng cách ép kiểu im lặng.

## 9. Query kiểm tra dữ liệu theo thế hệ

### 9.1. InfluxDB 1.x — InfluxQL

~~~sql
SELECT COUNT(temperature_c), MIN(temperature_c), MAX(temperature_c)
FROM coldroom
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z'
  AND site = 'HCM-01'
GROUP BY device
~~~

Dùng kết quả để đối chiếu số sample và range theo thiết bị. Kiểm tra retention policy và shard time range khi cửa sổ truy vấn vượt retention.

### 9.2. InfluxDB 2.x — Flux

~~~flux
from(bucket: "coldchain")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-02T00:00:00Z)
  |> filter(fn: (r) => r._measurement == "coldroom")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "HCM-01")
  |> group(columns: ["device"])
  |> count()
~~~

Flux group key ảnh hưởng cách count và aggregate được tính. Giữ cùng group columns khi so sánh các lượt test.

### 9.3. InfluxDB 3 — SQL

~~~sql
SELECT
  device,
  COUNT(temperature_c) AS sample_count,
  MIN(temperature_c) AS min_temp,
  MAX(temperature_c) AS max_temp,
  AVG(temperature_c) AS avg_temp
FROM coldroom
WHERE time >= TIMESTAMP '2025-01-01 00:00:00'
  AND time < TIMESTAMP '2025-01-02 00:00:00'
  AND site = 'HCM-01'
GROUP BY device
ORDER BY device;
~~~

Kiểm tra kiểu timestamp và SQL dialect theo version đang chạy. Dùng cùng time boundary, filter, field và group semantics giữa các thế hệ để so sánh kết quả công bằng.

### 9.4. Đối chiếu độc lập

Không chỉ dùng một truy vấn trên chính InfluxDB để chứng minh dữ liệu đúng. Đối chiếu ít nhất hai nguồn:

1. Manifest/sequence từ publisher hoặc MQTT test harness.
2. Kết quả query từ InfluxDB.
3. Log/metrics của Telegraf và broker để giải thích khoảng mất.

Tổng count đúng nhưng giá trị sai, timestamp sai hoặc tag sai vẫn là lỗi dữ liệu. Chọn mẫu điểm theo device/time và so sánh từng field với nguồn chuẩn.

## 10. Dashboard và cảnh báo trong bài nghiệm thu

Dashboard không chỉ là ảnh chụp đẹp; mỗi panel phải có câu hỏi vận hành và query có thể kiểm chứng.

| Panel | Câu hỏi | Kiểm tra |
| --- | --- | --- |
| Nhiệt độ mới nhất theo kho | Kho nào đang gần/vượt ngưỡng? | Latest value, đúng device/site và timestamp |
| Trend nhiệt độ 1 giờ | Nhiệt độ tăng nhanh ở thời điểm nào? | Aggregate theo cửa sổ và timezone |
| Sensor last-seen | Thiết bị nào ngừng gửi? | So sánh last timestamp với now |
| Door-open events | Cửa mở lâu bất thường ở đâu? | Event count và duration |
| Telegraf delivery | Agent nào đang buffer/retry? | Output errors, buffer fullness và message receive |
| InfluxDB health | Server có sẵn sàng ghi/query? | Health, write errors, query latency và resource |

Định nghĩa alert cùng threshold, duration, severity, owner và action. Ví dụ: cảnh báo khi cảm biến không có sample mới trong 60 giây; nhiệt độ vượt ngưỡng liên tục 5 phút; hoặc output error của Telegraf tăng trong ba cửa sổ liên tiếp. Các ngưỡng cần theo chính sách kho và loại hàng, không lấy mặc định trong bài làm tiêu chuẩn an toàn thực phẩm.

Test alert bằng dữ liệu mô phỏng có nhãn, ghi thời điểm tạo điều kiện, thời điểm rule đánh giá, thời điểm notification tới người nhận và thời gian xử lý. Không dùng cảnh báo thật cho đội vận hành khi chưa thông báo đây là diễn tập.

## 11. Kiểm thử hiệu năng đầu-cuối

### 11.1. Xác định workload

Từ kịch bản 1.000 cảm biến mỗi 10 giây, đường cơ sở là 100 point/s. Bổ sung:

- Peak reconnect/replay: 5× tải trung bình trong thời gian giới hạn.
- Nhiều dashboard: query latest, trend 1 giờ, aggregate 24 giờ và last-seen.
- Query rộng theo site và query hẹp theo device.
- Dữ liệu đến muộn và batch retry sau khi broker reconnect.

### 11.2. Chạy theo pha

1. Baseline: không ingest, đo query nền và tài nguyên.
2. Write-only: tăng writer/batch đến tải mục tiêu.
3. Read-only: tăng query concurrency theo bậc.
4. Mixed: ingest peak cùng dashboard query.
5. Burst: mô phỏng reconnect đồng loạt.
6. Soak: duy trì tải đại diện trong thời gian đủ dài để quan sát compaction/backlog.
7. Recovery: ngừng load và đo thời gian queue/backlog về baseline.

Ghi throughput, p50/p95/p99, error/retry rate, CPU, RSS, disk IOPS/latency, network, WAL/compaction hoặc object-store metrics. Theo dõi load generator để bảo đảm client không trở thành bottleneck.

### 11.3. Điều kiện pass

- Ingest throughput đạt peak đã thỏa thuận.
- Write p95/p99 và dashboard query p95/p99 nằm trong SLO.
- Không mất dữ liệu ngoài mức cho phép của RPO.
- Error/retry không tạo vòng lặp vô hạn.
- WAL/compaction/object-store backlog không tăng không kiểm soát.
- CPU, RAM, disk và network còn headroom đã quy định.
- Sau burst, backlog giảm về baseline trong thời gian mục tiêu.

Không ép production tới crash để tìm điểm bão hòa. Chạy trên môi trường thử nghiệm có giới hạn, quota và tiêu chí dừng đã phê duyệt.

## 12. Kiểm thử backup và restore

Backup chỉ có giá trị vận hành khi restore đã được chạy thử và dữ liệu sau restore được đối chiếu.

### 12.1. InfluxDB 1.x

InfluxDB 1.x có influxd backup và influxd restore; portable format được dùng cho nhiều phiên bản 1.5–1.13. Ví dụ tạo portable backup:

~~~bash
influxd backup -portable /backup/coldchain-$(date +%Y%m%d-%H%M)
~~~

Restore cần target version tương thích và theo đúng quy trình của portable/legacy format. Ví dụ lệnh restore portable cần chạy theo trạng thái service và yêu cầu phiên bản đã được kiểm tra:

~~~bash
influxd restore -portable /backup/coldchain-20250101-1200
~~~

Backup của v1 bỏ qua WAL và in-memory cache; vì vậy phải hiểu điểm nhất quán và khả năng mất các write mới chưa được snapshot trước khi cam kết RPO.

### 12.2. InfluxDB 2.x

Dùng influx backup với root/operator token:

~~~bash
influx backup /backup/coldchain-v2 -t "$INFLUX_OPERATOR_TOKEN"
~~~

Restore trên instance cô lập theo quy trình influx restore; nếu cần khôi phục toàn bộ metadata, dùng chế độ full theo đúng hướng dẫn và version CLI/server tương thích. Ví dụ với backup cần operator token:

~~~bash
influx restore --full --operator-token "$INFLUX_OPERATOR_TOKEN" /backup/coldchain-v2
~~~

Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Backup full có thể không chứa plaintext operator token; khi restore bằng CLI tương thích, cần cung cấp --operator-token. Capture và quản lý token phục hồi trước khi upgrade, không giả định có thể lấy lại plaintext từ file backup.

### 12.3. InfluxDB 3 Core

InfluxDB 3 Core hiện không có built-in backup/restore command. Core persist data và metadata vào object storage; quy trình manual backup phải copy đúng thứ tự để giữ consistency:

**Thứ tự backup:**

1. snapshots/
2. dbs/
3. wal/
4. catalog/
5. _catalog_checkpoint

**Thứ tự restore:**

1. _catalog_checkpoint
2. catalog/
3. wal/
4. dbs/
5. snapshots/

Thực hiện trong downtime hoặc cửa sổ tải thấp theo tài liệu chính thức, giữ nguyên node ID và cấu trúc object. Restore ghi đè trạng thái hiện có; chỉ thực hiện trên môi trường được phê duyệt, có backup khác và kế hoạch rollback. Dữ liệu sau snapshot cuối cùng có thể không có trong bản backup nếu WAL đã bị loại khỏi bản sao theo trạng thái backup.

### 12.4. InfluxDB 3 Enterprise

Enterprise có workflow backup/restore riêng, gồm tạo backup và theo dõi restore qua lệnh influxdb3. Ví dụ khởi tạo restore từ backup:

~~~bash
influxdb3 create restore --backup base
influxdb3 status restore
influxdb3 show restores
~~~

Restore Enterprise là thao tác point-in-time rollback theo semantics của backup, không phải merge cộng dồn. Chỉ chạy trên cluster đúng topology/version, theo hướng dẫn Enterprise và có phê duyệt change.

### 12.5. Tiêu chí nghiệm thu backup

- Backup nằm ngoài failure domain của primary storage.
- Có inventory/manifest, thời điểm, version và checksum hoặc cơ chế xác minh tương ứng.
- Có mã hóa, quyền truy cập, retention và người chịu trách nhiệm.
- Restore thành công trên môi trường cô lập.
- Database/table/bucket, schema, token/metadata cần thiết và time range được xác minh.
- Count, min/max timestamp, aggregate và mẫu point khớp golden dataset.
- RPO/RTO thực đo đáp ứng mục tiêu.

Không dùng replication hoặc object-store versioning như một bản backup duy nhất; chúng có thể sao chép cả dữ liệu sai hoặc thao tác xóa nhầm.

## 13. Diễn tập sự cố và phục hồi

Chạy từng fault scenario riêng trong môi trường staging:

| Kịch bản | Điều cần quan sát | Tiêu chí phục hồi |
| --- | --- | --- |
| MQTT broker mất kết nối | Queue/session/reconnect, message redelivery | Dữ liệu sau reconnect không mất ngoài RPO và không sai thứ tự theo chính sách |
| Telegraf dừng | Broker backlog, agent restart, retry | Agent trở lại và gửi bù đúng |
| InfluxDB restart | Client retry, write errors, readiness | Service lên lại, query được dữ liệu đã xác nhận |
| Disk gần đầy | WAL/compaction errors, write rejection | Capacity được bổ sung, backlog hồi phục |
| Object store chậm/từ chối | PUT/GET/LIST latency, retries | Storage trở lại, WAL/compaction tiến triển |
| Mất node/host | Failover hoặc restore workflow | Dịch vụ đạt RTO và dữ liệu đạt RPO |
| Restore backup | Metadata/data consistency | Query, count và mẫu dữ liệu đạt expected result |

Không cố tình xóa WAL, TSM, Parquet hoặc catalog file để mô phỏng lỗi. Dùng fault injection ở network, service availability hoặc bucket test riêng; bảo toàn dữ liệu của môi trường thật.

### 13.1. Runbook phục hồi

1. Ghi nhận incident time, phạm vi ảnh hưởng và trạng thái nguồn.
2. Dừng hoặc giảm producer nếu tiếp tục ghi làm tăng backlog không kiểm soát.
3. Giữ log, metrics, broker queue và storage evidence.
4. Xác định engine/version và recovery procedure tương ứng.
5. Chọn backup point đáp ứng RPO và kiểm tra integrity.
6. Restore trên môi trường đích theo thứ tự/command của phiên bản.
7. Khởi động service và xác minh health/readiness.
8. Đối chiếu golden dataset, time range, count, sequence và aggregate.
9. Mở lại ingest theo từng giai đoạn, quan sát backlog.
10. Ghi RPO/RTO thực tế, dữ liệu thiếu và hành động phòng ngừa.

## 14. Ma trận nghiệm thu dự án

| Nhóm | Test case | Bằng chứng | Pass khi |
| --- | --- | --- | --- |
| Data correctness | Golden dataset | Count, range, sample compare | Khớp expected |
| Data completeness | Tất cả device/time window | Sequence reconciliation | Completeness đạt SLO |
| Duplicate/replay | Gửi lặp cùng batch | Identity và query result | Theo đúng chính sách replay |
| Timestamp | UTC, precision, late data | So sánh event time | Sai lệch trong ngưỡng |
| Schema | Field type/unit/tag set | Schema contract và query | Không conflict ngoài thiết kế |
| Ingest | Peak write load | Throughput/latency/errors | Đạt SLO |
| Query | Dashboard query mix | p95/p99/timeout | Đạt SLO |
| Resource | CPU/RAM/disk/network | Metrics trong test | Còn headroom |
| Alert | Sensor offline/temperature high | Alert event timeline | Đúng rule và thời gian |
| Backup | Backup artifact/inventory | Log và manifest | Có bản sao nhất quán |
| Restore | Restore isolated target | Reconciliation report | Dữ liệu và metadata cần thiết đúng |
| Recovery | Fault scenario | RPO/RTO stopwatch | Đạt mục tiêu |
| Security | Token/TLS/access | Config review và auth test | Least privilege, secret không lộ |

Mỗi test case cần có ID, người thực hiện, thời điểm, môi trường, dữ liệu đầu vào, expected result, actual result, evidence link và trạng thái. Một test không chạy không được đánh dấu PASS.

## 15. Bài thực hành tổng hợp theo từng ngày

### Ngày 1 — Chốt yêu cầu và hợp đồng dữ liệu

- Chọn version/edition và storage backend.
- Chốt SLO, RPO, RTO, retention và peak load.
- Định nghĩa measurement, tags, fields, types, units và timestamp policy.
- Sinh golden dataset và manifest expected.

### Ngày 2 — Dựng pipeline ingest

- Cấu hình MQTT topic và Telegraf input.
- Chọn output plugin đúng version.
- Thiết lập token least privilege và TLS.
- Chạy telegraf --test, ghi thử và kiểm tra query.

### Ngày 3 — Xác minh dữ liệu và dashboard

- Đối chiếu count theo device/time.
- Kiểm tra duplicate, missing interval, timestamp và range.
- Xây query cho latest, trend, aggregate và last-seen.
- Kiểm tra alert bằng dữ liệu mô phỏng.

### Ngày 4 — Backup/restore

- Tạo backup theo đúng engine/version.
- Restore vào môi trường cô lập.
- Đối chiếu golden dataset, metadata và time range.
- Ghi RPO/RTO thực đo và điểm còn thiếu.

### Ngày 5 — Performance và fault testing

- Chạy write-only, read-only, mixed, burst và soak.
- Giám sát CPU, RAM, disk, network và storage backend.
- Diễn tập mất MQTT, Telegraf restart, InfluxDB restart và object-store interruption.
- Đánh giá backlog recovery và quyết định go-live.

## 16. Mẫu báo cáo nghiệm thu

~~~text
PROJECT:
ENVIRONMENT:
INFLUXDB_VERSION:
EDITION:
STORAGE_ENGINE:
TELEGRAF_VERSION:
OUTPUT_PLUGIN:
DATASET_ID:

DATA_CORRECTNESS:
  expected_points:
  observed_points:
  completeness_percent:
  duplicate_count:
  missing_sequence_count:
  invalid_value_count:
  timestamp_out_of_range_count:
  sample_comparison:

PERFORMANCE:
  average_ingest_points_per_second:
  peak_ingest_points_per_second:
  write_p95_ms:
  write_p99_ms:
  query_p95_ms:
  query_p99_ms:
  concurrent_queries:
  error_rate_percent:
  cpu_peak_percent:
  memory_peak_bytes:
  disk_latency_ms:
  backlog_recovery_seconds:

RECOVERY:
  backup_id:
  backup_time:
  restore_test_time:
  measured_rpo:
  measured_rto:
  restored_point_count:
  reconciliation_result:

DECISION:
  data_correctness: PASS/FAIL
  recovery: PASS/FAIL
  performance: PASS/FAIL
  security: PASS/FAIL
  go_live: APPROVED/NOT_APPROVED
OPEN_RISKS:
OWNERS:
NEXT_ACTIONS:
~~~

Không để token, password, private key hoặc dữ liệu cá nhân nhạy cảm trong báo cáo. Dùng ID/đường dẫn evidence có kiểm soát quyền truy cập.

## 17. Tiêu chí go-live và vận hành sau nghiệm thu

Chỉ đề xuất go-live khi:

- Data contract đã được chủ sở hữu dữ liệu chấp thuận.
- Golden dataset, completeness và timestamp validation đạt.
- Ingest/query SLO đạt dưới workload đại diện và peak.
- Backup có thể restore; RPO/RTO thực đo đáp ứng mục tiêu.
- Dashboard và alert có owner, escalation và quy trình xử lý.
- Secret/TLS/access control được kiểm tra.
- Có runbook cho broker, Telegraf, InfluxDB, storage và restore.
- Có capacity headroom và kế hoạch tăng trưởng.
- Các rủi ro còn lại có owner, deadline và mức chấp nhận.

Sau go-live, tiếp tục theo dõi trend ingest, missing sample, write/query p95/p99, WAL/compaction hoặc object-store backlog, disk/bucket growth, backup age và restore drill. Lặp lại kiểm thử sau thay đổi lớn về version, schema, Telegraf plugin, retention, storage backend hoặc workload.

## 18. Tài liệu chính thức để kiểm chứng

1. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): cấu hình output và hành vi khi write thất bại.
2. [Telegraf — MQTT Consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/): MQTT topics, payload parser, QoS và tracking metrics.
3. [Telegraf — InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/): plugin v3, yêu cầu Telegraf 1.38+ và tùy chọn sync.
4. [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): native v3 output và compatibility outputs v1/v2.
5. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/api/write-data/): write endpoints, timestamp precision, partial writes và response codes.
6. [InfluxDB 1 OSS — Backup and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable backup, restore và WAL/cache behavior.
7. [InfluxDB 2 OSS — Backup and restore](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/): CLI backup/restore và metadata.
8. [InfluxDB 2 OSS — Backup data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): operator token và token hashing từ 2.9.0.
9. [InfluxDB 3 Core — Backup and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): object structure và thứ tự backup/restore.
10. [InfluxDB 3 Enterprise — Backup and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): workflow backup/restore Enterprise.
11. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point identity, duplicate writes và cảnh báo overwrite không xác định.
12. [InfluxDB 2 OSS — Duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/): cách hợp nhất field set và xử lý point trùng.

**Ghi nhớ:** Nghiệm thu dự án phải chứng minh dữ liệu đúng từ nguồn đến query, phục hồi được bằng một lần restore thực tế và đạt SLO dưới workload đại diện. Hãy cố định data contract và golden dataset, đo theo từng lớp, dùng đúng backup procedure của engine/version, rồi chỉ go-live khi cả correctness, recovery và performance đều có bằng chứng.
