# Thu thập HTTP, MQTT, Kafka và dữ liệu thiết bị theo plugin

> **Chương:** Thu thập với Telegraf  
> **Phạm vi:** Chọn và cấu hình input plugins của Telegraf để lấy metrics từ HTTP API/webhook, MQTT broker, Apache Kafka và thiết bị công nghiệp/mạng như PLC Modbus, OPC UA, SNMP. Trọng tâm là cách nhận payload, chọn parser, ánh xạ metric, giữ timestamp, xử lý kết nối và kiểm chứng input trước khi chuyển dữ liệu sang InfluxDB.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt HTTP polling (`inputs.http`) với HTTP listener (`inputs.http_listener_v2`), MQTT subscription và Kafka consumer group.
2. Chọn đúng plugin theo cách nguồn phát dữ liệu: poll, push, publish/subscribe, event stream, register hoặc OID.
3. Chọn parser phù hợp với payload: Influx line protocol, JSON, JSON v2, XPath JSON, CSV, Prometheus và các format khác.
4. Ánh xạ measurement, tags, fields, timestamp; tránh mất kiểu dữ liệu, sai đơn vị, sai event time và schema không ổn định.
5. Cấu hình Modbus, OPC UA và SNMP theo đúng địa chỉ, kiểu dữ liệu, byte order, namespace, bảo mật và chu kỳ thu thập.
6. Hiểu MQTT QoS, Kafka consumer group/offset và tracking metrics của Telegraf; thiết kế xử lý duplicate/replay phù hợp.
7. Kiểm thử input, xử lý lỗi kết nối/parse, theo dõi độ trễ và bảo vệ endpoint/credentials.

**Vai trò của Telegraf:** Input plugin lấy bytes/message/register; parser chuyển dữ liệu thành metric; processor có thể chuẩn hóa/lọc; output plugin chuyển metric đến InfluxDB hoặc hệ thống khác. Telegraf không phải message broker và không giữ bản sao raw payload như kho lưu trữ lâu dài. Nếu cần audit payload gốc, phải lưu nó ở broker, object storage hoặc log platform.

## 2. Chọn plugin theo cách nguồn phát dữ liệu

~~~mermaid
flowchart LR
    A["HTTP API"] --> P["Telegraf input"]
    B["Webhook / HTTP push"] --> P
    C["MQTT broker"] --> P
    D["Kafka topic"] --> P
    E["PLC / Modbus / OPC UA"] --> P
    F["Router / switch / SNMP"] --> P
    P --> Q["Parser"]
    Q --> M["Metric: measurement + tags + fields + time"]
    M --> R["Processors / filters"]
    R --> O["Output plugin"]
    O --> I["InfluxDB"]
~~~

| Nguồn | Plugin | Kiểu hoạt động | Khi phù hợp |
|---|---|---|---|
| REST API, endpoint metrics | `inputs.http` | Polling | Telegraf chủ động đọc trạng thái theo chu kỳ |
| Webhook, ứng dụng push | `inputs.http_listener_v2` | Service listener | Nguồn gửi event khi có thay đổi |
| MQTT broker | `inputs.mqtt_consumer` | Service subscriber | IoT telemetry, cảm biến, message theo topic |
| Apache Kafka | `inputs.kafka_consumer` | Service consumer group | Event stream có lưu backlog và partition |
| PLC/đồng hồ điện | `inputs.modbus` | Polling | Đọc coil và register qua TCP/serial |
| OPC UA server | `inputs.opcua` | Client subscription/reader | Dữ liệu công nghiệp có node ID và timestamp |
| Router, switch, UPS | `inputs.snmp` | Polling | Đọc OID riêng lẻ hoặc bảng interface/system |

### 2.1. Polling input và service input

| Nhóm | Ví dụ | Vai trò của interval |
|---|---|---|
| Polling | HTTP, Modbus, SNMP | Thường quyết định chu kỳ gather; plugin có thể có interval riêng |
| Service input | HTTP listener, MQTT consumer, Kafka consumer | Không điều khiển tần suất message đến; service chạy liên tục |
| Subscription | OPC UA | Server gửi notification theo subscription/publishing settings |

Không đặt interval 1 giây cho MQTT/Kafka rồi kỳ vọng broker gửi message mỗi giây. Tốc độ message do publisher/broker quyết định; Telegraf có các cấu hình riêng cho reconnect, keepalive, queue và giới hạn message chưa được giao.

## 3. Parser và ánh xạ metric

Một metric Telegraf có bốn phần:

~~~text
measurement + tags + fields + timestamp
~~~

Ví dụ:

~~~text
factory_sensor,site=hcm,device_id=s17 temperature_c=28.6,humidity_pct=61.5,online=true 1735689600000000000
~~~

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Measurement | `factory_sensor` | Nhóm quan sát cùng cấu trúc |
| Tags | `site`, `device_id` | Chiều định danh/lọc/nhóm |
| Fields | `temperature_c`, `humidity_pct`, `online` | Giá trị đo và trạng thái |
| Timestamp | Epoch nanoseconds | Thời điểm quan sát |

Input plugin thường có tùy chọn `data_format`; parser quyết định key nào thành tag, key nào thành field và timestamp được lấy từ đâu. Nếu không cấu hình timestamp trong parser, Telegraf thường gắn thời gian **đọc/nhận payload**. Với dữ liệu được broker chuyển tiếp trễ, timestamp lúc nhận không nhất thiết là thời điểm cảm biến đo.

### 3.1. Chọn parser

| Parser | Nguồn/phù hợp | Lưu ý |
|---|---|---|
| `influx` | Payload đã là Influx line protocol | Giữ rõ measurement/tags/fields/time |
| `json` | JSON phẳng | Numeric values thành float; strings/booleans bị bỏ trừ khi khai báo `tag_keys` hoặc `json_string_fields` |
| `json_v2` | JSON cần chọn path và ép kiểu | GJSON path; có field/tag/object |
| `xpath_json` | JSON lồng nhau, arrays | XPath 1.0; tài liệu hiện hành khuyến nghị cho cấu hình mới, nhất là arrays |
| `csv` | Dữ liệu bảng | Cần khai báo cột, kiểu, tag và timestamp |
| `prometheus` | Prometheus exposition | Giữ semantics metric/labels/counter |
| `value` | Một giá trị đơn | Cần chọn data type và measurement |
| `grok`, `logfmt`, `avro`, `protobuf`, `xml` | Log/message/binary | Chọn parser theo định dạng nguồn |

### 3.2. Quy tắc mapping

- Tags là chiều ổn định như `site`, `device_id`, `line`, `interface`; fields là số đo/trạng thái như `temperature_c`, `voltage_v`, `error_count`.
- Đặt đơn vị trong field key; không ghi cùng `temperature` lúc là Celsius, lúc là Fahrenheit.
- Giữ kiểu field nhất quán. Parser nên ép kiểu rõ ràng khi nguồn gửi lẫn số và chuỗi.
- Nếu payload có nhiều sensor trong một array, tạo một metric cho mỗi phần tử và giữ sensor identity ở tag.
- Tránh lưu toàn bộ JSON thành một field string nếu cần aggregate; cũng tránh biến mọi số đo thành tag.
- Giữ timestamp nguồn nếu đó là event time cần dùng để phân tích; không thay bằng thời gian Telegraf nhận khi replay dữ liệu lịch sử.

### 3.3. Timestamp và precision

Telegraf có thể đọc timestamp từ payload hoặc dùng thời điểm gather. Với Unix timestamp, phải khai báo đúng `unix`, `unix_ms`, `unix_us` hoặc `unix_ns`. Ví dụ `1709572232123` là milliseconds; nếu parse thành seconds, point sẽ rơi sai thời gian. Unix epoch là UTC; chuỗi giờ địa phương không offset cần timezone/layout rõ ràng.

## 4. HTTP polling — đọc REST API

`inputs.http` chủ động gọi một hoặc nhiều URL và parse response. Dùng cho gateway, ứng dụng hoặc thiết bị có endpoint đọc metrics.

Payload ví dụ:

~~~json
{
  "gateway": {"name": "gw-hcm-01", "site": "hcm"},
  "timestamp": 1735689600,
  "sensors": [
    {"id": "s17", "temp": 28.6, "humidity": 61.5, "active": true},
    {"id": "s18", "temp": 29.1, "humidity": 60.8, "active": true}
  ]
}
~~~

Cấu hình `xpath_json` tạo một metric cho mỗi sensor:

~~~toml
[[inputs.http]]
  urls = ["https://gateway.example.internal/api/v1/sensors"]
  method = "GET"
  timeout = "5s"
  token = "INJECT_API_TOKEN_FROM_SECRET_STORE"
  data_format = "xpath_json"

  [[inputs.http.xpath]]
    metric_selection = "/sensors/*"
    metric_name = "string('factory_sensor')"
    timestamp = "/timestamp"
    timestamp_format = "unix"

    [inputs.http.xpath.tags]
      device_id = "id"
      site = "/gateway/site"

    [inputs.http.xpath.fields]
      temperature_c = "number(temp)"
      humidity_pct = "number(humidity)"
      online = "active = 'true'"
~~~

Output dự kiến:

~~~text
factory_sensor,device_id=s17,site=hcm humidity_pct=61.5,online=true,temperature_c=28.6 1735689600000000000
factory_sensor,device_id=s18,site=hcm humidity_pct=60.8,online=true,temperature_c=29.1 1735689600000000000
~~~

`metric_selection = "/sensors/*"` chọn từng phần tử array. Nếu chọn `/sensors`, parser có thể chọn node container và các query tương đối như `id`, `temp` không trả dữ liệu.

### 4.1. HTTP polling: timeout, auth và rate limit

- Chọn interval dựa trên tốc độ thay đổi và giới hạn API; không poll mỗi giây nếu nguồn chỉ cập nhật mỗi phút.
- Đặt timeout phù hợp ngân sách gather; nhiều URL/endpoint có thể khiến thời gian gather vượt interval.
- Dùng bearer token, Basic Auth, OAuth2 hoặc cookie auth khi nguồn hỗ trợ; Telegraf HTTP input có secret-store support cho thông tin xác thực.
- Cấu hình TLS CA/client certificate nếu cần; không tắt xác minh TLS để né lỗi chứng chỉ.
- Xử lý HTTP 429, 5xx, timeout và response sai schema; theo dõi request errors.
- Nếu API phân trang, phải thiết kế cách lấy hết dữ liệu; không giả định plugin tự hiểu mọi pagination convention.

## 5. HTTP listener — nhận webhook và dữ liệu push

`inputs.http_listener_v2` mở HTTP service để ứng dụng khác chủ động POST payload. Dùng khi nguồn chỉ gửi event khi có thay đổi hoặc không muốn Telegraf poll liên tục.

### 5.1. Nhận line protocol

~~~toml
[[inputs.http_listener_v2]]
  service_address = "tcp://127.0.0.1:8080"
  paths = ["/telegraf"]
  methods = ["POST"]
  http_success_code = 204
  read_timeout = "10s"
  write_timeout = "10s"
  data_format = "influx"
~~~

Gửi thử:

~~~bash
curl --include --request POST \
  'http://127.0.0.1:8080/telegraf' \
  --header 'Content-Type: text/plain' \
  --data-binary 'factory_sensor,site=hcm,device_id=s17 temperature_c=28.6,online=true'
~~~

HTTP 204 ở đây là phản hồi của **Telegraf listener**, không phải ACK từ InfluxDB output và cũng không phải xác nhận backup. Nếu output sau đó lỗi, không thể suy rằng request đã được ghi bền vững vào InfluxDB.

### 5.2. Nhận JSON và bảo vệ listener

Có thể đổi `data_format` thành `json_v2` hoặc `xpath_json` theo schema payload. Ví dụ JSON phẳng:

~~~toml
[[inputs.http_listener_v2]]
  service_address = "tcp://127.0.0.1:8080"
  paths = ["/webhook"]
  methods = ["POST"]
  basic_username = "INJECT_WEBHOOK_USER"
  basic_password = "INJECT_WEBHOOK_PASSWORD"
  data_format = "json_v2"

  [[inputs.http_listener_v2.json_v2]]
    measurement_name = "machine_event"
    [[inputs.http_listener_v2.json_v2.tag]]
      path = "site"
    [[inputs.http_listener_v2.json_v2.tag]]
      path = "device_id"
    [[inputs.http_listener_v2.json_v2.field]]
      path = "severity"
      type = "int"
    [[inputs.http_listener_v2.json_v2.field]]
      path = "temperature_c"
      type = "float"
~~~

Listener là service input; interval không quyết định khi nào webhook tới. Nếu cần truy cập từ mạng, cấu hình TLS hoặc đặt sau reverse proxy/API gateway, giới hạn network source, xác thực client và giới hạn body size. Không mở endpoint không xác thực ra Internet.

Nếu muốn Telegraf làm proxy/relay tương thích API ghi InfluxDB v1/v2, tài liệu khuyến nghị plugin chuyên biệt `influxdb_listener` hoặc `influxdb_v2_listener`; không coi generic HTTP listener là reverse proxy tự động.

## 6. MQTT consumer — nhận telemetry từ broker

`inputs.mqtt_consumer` subscribe topic trên MQTT broker và parse message theo `data_format`. Đây là service input chạy liên tục.

Ví dụ topic:

~~~text
sensors/hcm/s17/telemetry
sensors/hcm/s18/telemetry
sensors/hn/s21/telemetry
~~~

Payload:

~~~json
{
  "temperature_c": 28.6,
  "humidity_pct": 61.5,
  "online": true,
  "event_time": 1735689600
}
~~~

### 6.1. Cấu hình MQTT + JSON v2

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["ssl://mqtt.example.internal:8883"]
  topics = ["sensors/+/+/telemetry"]
  client_id = "telegraf-factory-sensors"
  qos = 1
  persistent_session = true
  topic_tag = "mqtt_topic"
  max_reconnect_interval = "30s"
  max_undelivered_messages = 1000
  tls_ca = "/etc/telegraf/certs/mqtt-ca.pem"
  username = "INJECT_MQTT_USER"
  password = "INJECT_MQTT_PASSWORD"
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "factory_sensor"
    timestamp_path = "event_time"
    timestamp_format = "unix"
    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"
    [[inputs.mqtt_consumer.json_v2.field]]
      path = "humidity_pct"
      type = "float"
    [[inputs.mqtt_consumer.json_v2.field]]
      path = "online"
      type = "bool"
~~~

`mqtt_topic` lưu nguyên topic thành tag. Nếu cần tách site/device từ topic, cấu hình `topic_parsing` thay vì để dashboard parse chuỗi:

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["ssl://mqtt.example.internal:8883"]
  topics = ["sensors/+/+/telemetry"]
  client_id = "telegraf-factory-sensors"
  qos = 1
  persistent_session = true
  data_format = "influx"

  [[inputs.mqtt_consumer.topic_parsing]]
    topic = "sensors/+/+/telemetry"
    measurement = "_/_/_/_"
    tags = "_/site/device_id/_"
~~~

Ví dụ topic parsing dành cho payload **Influx line protocol**. `_` bỏ một thành phần; `+` là wildcard một cấp và `#` là wildcard nhiều cấp trong MQTT subscription. Nếu topic có thêm segment, phải sửa pattern và mapping.

### 6.2. QoS và persistent session

| MQTT QoS | Semantics giao thức | Đánh đổi |
|---|---|---|
| 0 | At most once | Ít overhead; message có thể mất khi đường truyền lỗi |
| 1 | At least once | Có thể nhận lại message trùng; consumer cần xử lý duplicate |
| 2 | Exactly once trong trao đổi MQTT theo protocol | Nhiều bước hơn; không bảo đảm exactly-once từ publisher qua Telegraf tới InfluxDB |

Để tiếp tục nhận message khi Telegraf offline, dùng `client_id` ổn định, bật `persistent_session = true`, publisher/subscriber cùng dùng QoS 1 hoặc 2 và chọn `max_undelivered_messages` phù hợp với output batch. Persistent session giữ các subscription ban đầu; thay topic có thể cần session/client ID mới theo kế hoạch.

Plugin có tracking metrics: message chỉ được ACK về broker khi metric đã được giao đến các output nội bộ. Điều này giảm nguy cơ mất message nếu Telegraf dừng giữa chừng, nhưng có thể dẫn đến redelivery/duplicate khi output đã ghi xong mà ACK chưa hoàn tất. InfluxDB không thực thi giao dịch exactly-once với MQTT broker.

## 7. Kafka consumer — đọc event stream theo consumer group

`inputs.kafka_consumer` đọc message từ Kafka topics theo consumer group. Nhiều Telegraf instances cùng group chia partition; các group khác nhau có thể đọc cùng topic độc lập.

~~~text
Kafka topic: factory.telemetry
  partition 0 ──> Telegraf A
  partition 1 ──> Telegraf B
  partition 2 ──> Telegraf A
  partition 3 ──> Telegraf B
~~~

Nếu có 8 partitions và 12 Telegraf instances trong cùng group, tối đa 8 consumer có thể nhận partition ở một thời điểm; các instance dư có thể không nhận partition. Scale song song phụ thuộc partition count và tốc độ xử lý.

### 7.1. Cấu hình Kafka + JSON v2

Message:

~~~json
{
  "device": "press-04",
  "line": "assembly-2",
  "temperature_c": 76.2,
  "vibration": 0.41,
  "event_time": 1735689600
}
~~~

Cấu hình:

~~~toml
[[inputs.kafka_consumer]]
  brokers = ["kafka-1.example.internal:9093", "kafka-2.example.internal:9093"]
  topics = ["factory.telemetry"]
  consumer_group = "telegraf-influx-sensors"
  offset = "oldest"
  topic_tag = "kafka_topic"
  max_message_len = 1000000
  max_undelivered_messages = 1000
  enable_tls = true
  tls_ca = "/etc/telegraf/certs/kafka-ca.pem"
  sasl_username = "INJECT_KAFKA_USER"
  sasl_password = "INJECT_KAFKA_PASSWORD"
  sasl_mechanism = "SCRAM-SHA-512"
  data_format = "json_v2"

  [[inputs.kafka_consumer.json_v2]]
    measurement_name = "factory_event"
    timestamp_path = "event_time"
    timestamp_format = "unix"
    [[inputs.kafka_consumer.json_v2.tag]]
      path = "device"
    [[inputs.kafka_consumer.json_v2.tag]]
      path = "line"
    [[inputs.kafka_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"
    [[inputs.kafka_consumer.json_v2.field]]
      path = "vibration"
      type = "float"
~~~

`offset = "oldest"` chỉ áp dụng khi consumer group **chưa có committed offset**; khi group đã có offset, Kafka tiếp tục từ vị trí đã lưu. `newest` bỏ backlog cũ khi group chưa có offset và bắt đầu từ dữ liệu mới.

### 7.2. Tracking và backlog

Kafka input hỗ trợ tracking metrics. Telegraf có thể chờ metric được giao đến output trước khi ACK message về broker, giúp message chưa hoàn tất được đọc lại khi agent dừng. `max_undelivered_messages` giới hạn số message đã đọc nhưng chưa được output xác nhận.

Điều chỉnh giá trị này cùng `metric_batch_size`, `flush_interval`, output latency, retry và thời gian rebalance. Đặt quá lớn làm tăng buffer và áp lực ghi; đặt quá thấp có thể khiến batch không đủ lớn để flush hiệu quả.

Tracking không phải exactly-once end-to-end. Nếu InfluxDB đã nhận dữ liệu nhưng Telegraf dừng trước khi ACK/offset được xác nhận, Kafka có thể giao lại message. Giữ event timestamp ổn định, có ID/sequence từ nguồn và đối soát duplicate nếu nghiệp vụ cần.

## 8. Thu thập thiết bị công nghiệp: Modbus

`inputs.modbus` đọc register của PLC, đồng hồ điện hoặc biến tần qua Modbus TCP, RTU over TCP, ASCII over TCP hoặc serial RTU/ASCII.

### 8.1. Cấu hình Modbus TCP

~~~toml
[[inputs.modbus]]
  name = "power_meter"
  controller = "tcp://192.0.2.10:502"
  transmission_mode = "TCP"
  slave_id = 1
  timeout = "1s"
  configuration_type = "register"

  holding_registers = [
    { name = "voltage_v", byte_order = "AB", data_type = "FIXED", scale = 0.1, address = [0] },
    { name = "energy_kwh", byte_order = "ABCD", data_type = "FIXED", scale = 0.001, address = [5, 6] },
  ]

  input_registers = [
    { name = "current_a", byte_order = "ABCD", data_type = "FIXED", scale = 0.001, address = [1, 2] },
  ]
~~~

Địa chỉ register, slave ID, byte order, kiểu số và scale **phải lấy từ manual của đúng thiết bị**. Một số vendor đánh địa chỉ từ 1, một số cấu hình từ 0; sai lệch một register có thể đọc nhầm đại lượng mà không gây lỗi kết nối.

| Tham số | Ý nghĩa | Lỗi thường gặp |
|---|---|---|
| `controller` | TCP endpoint hoặc serial device | Sai IP/port, COM/tty, quyền truy cập serial |
| `slave_id` | Địa chỉ thiết bị trên bus | Đọc nhầm slave hoặc ID không tồn tại |
| `register`/`address` | Coil, discrete, holding hoặc input register | Lẫn vùng register hoặc offset |
| `data_type` | INT16/UINT16/INT32/FLOAT32/FIXED... | Diễn giải sai bit pattern |
| `byte_order` | Thứ tự byte/word như AB, ABCD, DCBA | Giá trị lớn bất thường hoặc âm không hợp lý |
| `scale` | Chuyển raw value sang đơn vị nghiệp vụ | Ghi 2300 thay vì 230.0 V |
| `timeout`/retries | Giới hạn thời gian và thử lại | Gather kéo dài quá interval |

Plugin Modbus có nhiều `configuration_type` như `register`, `request`, `metric`; **không trộn các kiểu cấu hình** trong cùng instance. Nếu cần nhiều slave ID hoặc nhiều nhóm request, chọn kiểu cấu hình phù hợp với release.

## 9. Thu thập thiết bị công nghiệp: OPC UA

`inputs.opcua` kết nối OPC UA server và subscribe các nodes được khai báo. Khác Modbus register polling, OPC UA có namespace/node ID, session, security policy/mode, certificate và timestamp từ server/source.

~~~toml
[[inputs.opcua]]
  endpoint = "opc.tcp://plc01.example.internal:4840"
  name = "plc_telemetry"
  connect_timeout = "5s"
  request_timeout = "10s"
  session_timeout = "20m"
  security_policy = "Basic256Sha256"
  security_mode = "SignAndEncrypt"
  auth_method = "Certificate"
  certificate = "/etc/telegraf/certs/telegraf-client.pem"
  private_key = "/etc/telegraf/certs/telegraf-client-key.pem"
  remote_certificate = "/etc/telegraf/certs/plc-server.pem"
  timestamp = "source"

  [[inputs.opcua.nodes]]
    name = "temperature_c"
    id = "ns=2;s=Line1.Temperature"
    default_tags = {site = "hcm", device_id = "plc01"}

  [[inputs.opcua.nodes]]
    name = "motor_speed_rpm"
    id = "ns=2;s=Line1.MotorSpeed"
    default_tags = {site = "hcm", device_id = "plc01"}
~~~

`id` phải lấy từ OPC UA browser/server, không đoán từ tên node hiển thị. Có thể dùng `namespace_uri` kết hợp identifier để tham chiếu ổn định hơn khi namespace index thay đổi giữa server instances.

Plugin hỗ trợ timestamp `gather` (Telegraf nhận), `server` (server cung cấp) và `source` (source cung cấp). Với dữ liệu lịch sử hoặc sự kiện cần thời điểm đo, xác minh timestamp hợp lệ rồi chọn `server`/`source`. Nếu không cấu hình certificate/key, Telegraf có thể tạo self-signed certificate tạm thời mỗi lần khởi động; phù hợp lab nhưng không nên dùng production vì server có thể phải cấp quyền lại sau restart.

## 10. Thu thập thiết bị mạng: SNMP

`inputs.snmp` poll SNMP agents bằng OID đơn lẻ hoặc SNMP tables. Dùng cho router, switch, firewall, UPS, printer và thiết bị hạ tầng.

~~~toml
[[inputs.snmp]]
  agents = ["udp://192.0.2.20:161"]
  version = 3
  sec_name = "INJECT_SNMP_USER"
  auth_protocol = "SHA256"
  auth_password = "INJECT_SNMP_AUTH_SECRET"
  sec_level = "authPriv"
  priv_protocol = "AES"
  priv_password = "INJECT_SNMP_PRIV_SECRET"
  agent_host_tag = "source"
  timeout = "5s"
  retries = 3

  [[inputs.snmp.field]]
    oid = "RFC1213-MIB::sysUpTime.0"
    name = "sys_uptime"
    conversion = "float(2)"

  [[inputs.snmp.field]]
    oid = "RFC1213-MIB::sysName.0"
    name = "sys_name"
    is_tag = true

  [[inputs.snmp.table]]
    oid = "IF-MIB::ifTable"
    name = "interface"
~~~

SNMPv3 hỗ trợ authentication và privacy encryption; không dùng community mặc định `public` hoặc SNMPv1/v2c trên mạng không tin cậy. `auth_protocol`, `priv_protocol`, user và security level phải khớp thiết bị.

SNMP table có thể tạo một metric cho mỗi row. Index thường hữu ích làm tags; counter bytes/packets giữ là fields. Khi cần chọn cột, dùng `[[inputs.snmp.table.field]]` lồng nhau và `is_tag = true` cho trường định danh. Polling hàng nghìn OID/table mỗi giây có thể tạo tải đáng kể; dùng GETBULK, `max_repetitions`, timeout, retries và interval có chủ đích.

## 11. Kết hợp nhiều input trong một Telegraf agent

Một agent có thể chạy nhiều input plugins cùng lúc. Ví dụ rút gọn:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"

[[inputs.http]]
  urls = ["http://app01:8080/metrics"]
  data_format = "prometheus"

[[inputs.mqtt_consumer]]
  servers = ["ssl://mqtt.example.internal:8883"]
  topics = ["sensors/+/+/telemetry"]
  client_id = "telegraf-plant"
  qos = 1
  persistent_session = true
  data_format = "influx"

[[inputs.kafka_consumer]]
  brokers = ["kafka-1:9093", "kafka-2:9093"]
  topics = ["factory.events"]
  consumer_group = "telegraf-factory"
  offset = "oldest"
  data_format = "influx"

[[inputs.modbus]]
  name = "power_meter"
  controller = "tcp://192.0.2.10:502"
  slave_id = 1
  configuration_type = "register"
  holding_registers = [
    {name = "voltage_v", byte_order = "AB", data_type = "FIXED", scale = 0.1, address = [0]},
  ]
~~~

Đây là cấu hình tổng hợp để minh họa, cần bổ sung TLS/credentials cho MQTT/Kafka, parser tương ứng với payload thật và kiểm tra kết nối trước khi chạy. Không bật nhiều input trùng nhau cùng thu một nguồn nếu chưa xác định cách chống duplicate.

Mỗi plugin có thể tạo measurement khác nhau; nên giữ measurement theo loại dữ liệu và thống nhất tags chung như `site`, `device_id`, `source`. Nếu nhiều input dùng cùng measurement, bảo đảm field keys và types không xung đột.

## 12. Kiểm thử input plugin và dữ liệu thực tế

### 12.1. Polling input

Với HTTP, Modbus, SNMP, thường có thể kiểm tra một lần gather:

~~~bash
telegraf --config ./telegraf.conf --test
~~~

Output ở chế độ test cho biết metric line protocol sau parser/processors; **không ghi ra InfluxDB** vì test mode không chạy outputs. Kiểm tra measurement, tag, field type và timestamp trước khi bật output.

### 12.2. Service input

MQTT, Kafka và HTTP listener chờ message đến. Dùng `--test-wait` để Telegraf ở lại đủ lâu nhận message:

~~~bash
telegraf --config ./telegraf.conf --test --test-wait 10
~~~

Trong thời gian đó, publish message MQTT, produce Kafka record hoặc POST vào HTTP listener. Nếu không có message, test có thể kết thúc mà không in metric; đây không tự động có nghĩa plugin cấu hình sai.

### 12.3. Kiểm tra toàn pipeline

`--test` chỉ kiểm tra input/parser/processors; muốn kiểm tra output trong môi trường lab có thể dùng `--once` khi phù hợp, hoặc chạy agent thực và query lại database. Với service input, vẫn cần có message tới trong thời gian agent chạy.

Checklist cho mỗi nguồn:

1. Xác nhận kết nối và xác thực broker/API/device.
2. Gửi một payload có giá trị đã biết.
3. Kiểm tra metric line protocol được in ra.
4. Xác nhận tag/field/timestamp đúng với nguồn.
5. Chạy output thật trong database test và query lại.
6. Gửi payload lỗi hoặc ngắt kết nối có kiểm soát để quan sát log, retry và reconnect.
7. Đối chiếu số message nguồn với số metric được chấp nhận ở output.

## 13. Xử lý lỗi và bảo vệ pipeline

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| HTTP 401/403 | Token hết hạn, thiếu scope, sai header | Kiểm tra auth policy/secret ref, không log token |
| HTTP 429/5xx | API rate limit hoặc server bận | Giảm polling rate, timeout/retry hợp lý |
| JSON parse error | Payload thay schema, path sai, array lồng nhau | Lưu sample payload, chạy `--test --debug`, chọn parser đúng |
| MQTT reconnect liên tục | Broker URI/TLS/client ID/auth sai, keepalive | Kiểm tra CA, credentials, broker ACL và client session |
| MQTT nhận duplicate | QoS 1/2 redelivery hoặc Telegraf restart trước ACK | Kiểm tra event ID/sequence, giữ timestamp ổn định, xử lý dedup |
| Kafka lag tăng | Output chậm, batch/undelivered limit, consumer group ít partition | Kiểm tra consumer lag, partition assignment, output latency |
| Kafka message không đọc lại từ đầu | Consumer group đã có committed offset | Kiểm tra group ID và offset; chỉ đổi group khi có kế hoạch replay |
| Modbus giá trị bất thường | Sai register address, byte order, scale, data type | Đối chiếu register map/manual, thử một register known-good |
| OPC UA không subscribe | Node ID/namespace sai, session/certificate không trusted | Dùng OPC UA browser, kiểm tra server cert và security mode |
| SNMP table thiếu cột | OID/MIB/index mapping hoặc quyền SNMPv3 | Thử snmpget/snmptable, kiểm tra MIB và security level |
| Field bị thiếu | JSON parser bỏ strings/booleans hoặc path không khớp | Khai báo json_string_fields, tag/field path hoặc parser khác |
| Timestamp sai | Dùng gather time, sai unix precision hoặc timezone | Kiểm tra timestamp nguồn và timestamp_format |

### 13.1. Bảo mật

- Chỉ cho phép Telegraf truy cập đúng API/broker/device; giới hạn network ACL và firewall.
- Dùng TLS cho HTTP/MQTT/Kafka/OPC UA khi giao thức hỗ trợ; xác minh CA và hostname.
- Dùng MQTT ACL giới hạn topic subscribe, Kafka ACL giới hạn topic/group và SNMPv3 authPriv.
- Lưu credentials qua environment/secret store; không commit password, token, community string hoặc private key.
- Với HTTP listener, bind vào interface nội bộ, giới hạn body size, xác thực client và đặt sau API gateway/reverse proxy khi cần.
- Chạy Telegraf với quyền hệ điều hành tối thiểu; chỉ cấp quyền đọc serial device/COM/USB cần thiết.
- Không bật trace/debug payload lâu dài ở production; log có thể chứa dữ liệu nhạy cảm và tăng mạnh dung lượng.

## 14. Thiết kế collection cadence, timestamp và schema

### 14.1. Polling interval không phải tần suất mọi nguồn

Nếu Modbus poll mất 1,2 giây nhưng interval là 1 giây, gather có thể vượt lịch tùy plugin/runtime; cần đặt timeout, pause và interval để không gây áp lực lên PLC. Với HTTP API, interval quá ngắn có thể chạm rate limit. Với MQTT/Kafka, tốc độ message do publisher/broker quyết định, nên điều khiển bằng queue/batch/consumer concurrency.

### 14.2. Đừng đánh mất thời điểm đo

| Nguồn | Timestamp ưu tiên | Nếu không có timestamp nguồn |
|---|---|---|
| HTTP API lịch sử | Timestamp trong response với format rõ | Telegraf gather time chỉ phù hợp cho trạng thái hiện tại |
| MQTT telemetry | Event timestamp trong payload | Thời gian Telegraf nhận; phải biết dữ liệu có thể trễ |
| Kafka event | Timestamp trong payload hoặc timestamp message theo hợp đồng producer | Dùng timestamp Kafka phù hợp, không tự tạo now cho bản ghi cũ |
| OPC UA | source hoặc server nếu cần thời điểm đo | gather là thời điểm Telegraf nhận |
| Modbus/SNMP poll | Thời điểm gather/poll | Thiết bị thường chỉ trả trạng thái hiện tại, không có lịch sử event time |

Nếu nguồn dùng epoch milliseconds nhưng parser hiểu seconds, point sẽ rơi vào tương lai xa. Hãy thử một sample có timestamp đã biết và kiểm tra output line protocol trước khi ingest số lượng lớn.

### 14.3. Giữ schema ổn định khi nhiều nguồn cùng ghi

- Dùng cùng field key và kiểu cho cùng ý nghĩa; `temperature_c` luôn là số °C, không lúc là chuỗi và lúc là Fahrenheit.
- Chuẩn hóa tên tag `site`, `device_id`, `line`, `source`; đừng để MQTT dùng `device`, Kafka dùng `deviceName`, Modbus dùng `slave` cho cùng khái niệm mà không có lý do.
- Đưa firmware version hoặc event category vào tag khi cần lọc/nhóm; giữ giá trị đo thành field.
- Nếu một nguồn có nhiều loại payload, dùng parser/object mapping để tạo measurement có cấu trúc riêng, hoặc filter/route trước khi output.
- Với event log có payload rất lớn, lưu chi tiết trong log store; chỉ đưa metrics và event attributes cần truy vấn vào InfluxDB.

## 15. Bài tập thực hành và câu hỏi tự đánh giá

### Bài tập 1 — HTTP pull hay HTTP push?

Một thiết bị điện có API GET /api/status cập nhật mỗi 30 giây. Một hệ thống cảnh báo khác chỉ gửi webhook khi có alarm. Chọn plugin nào?

**Đáp án:** Dùng `inputs.http` polling cho trạng thái thiết bị (interval phù hợp, ví dụ 30–60 giây) và `inputs.http_listener_v2` cho webhook alarm. Không dùng listener để poll API, cũng không poll webhook.

### Bài tập 2 — MQTT topic thành tags

Topic là `sensors/hcm/s17/telemetry`. Hãy xác định tags phù hợp.

**Đáp án:** `site=hcm`, `device_id=s17`; `telemetry` là loại message/measurement nếu cần phân biệt. Không đưa toàn bộ topic vào field string nếu cần filter theo site/device.

### Bài tập 3 — Kafka consumer group

Có 8 Kafka partitions và chạy 12 Telegraf instances trong cùng consumer group. Điều gì xảy ra?

**Đáp án:** Tối đa 8 consumer có thể được gán partition ở một thời điểm; các instance dư có thể không nhận partition. Muốn scale consumer throughput, phải xem partition count, message processing time và output capacity. Dùng group khác sẽ khiến pipeline độc lập đọc lại toàn bộ stream.

### Bài tập 4 — Modbus register

Đồng hồ điện trả voltage raw 2301 ở register INT16, scale 0.1. Field mong muốn là `voltage_v`. Cần ghi bao nhiêu?

**Đáp án:** 230.1 V nếu register map xác nhận raw value là đơn vị 0,1 V. Phải xác minh byte order/address trước khi áp dụng scale; không đoán từ một giá trị mẫu.

### Bài tập 5 — OPC UA timestamp

Một node có source timestamp và Telegraf đang dùng `timestamp = "gather"`. Vì sao dashboard chậm 5 phút so với PLC?

**Đáp án:** Point mang thời gian Telegraf nhận, không phải thời điểm source đo. Kiểm tra đồng hồ PLC/Telegraf và chọn source hoặc server nếu server cung cấp timestamp hợp lệ.

### Bài tập 6 — Parser JSON

Một HTTP API trả JSON có temperature số, device_id chuỗi và online boolean. Dùng `data_format = "json"` nhưng chỉ thấy temperature. Vì sao?

**Đáp án:** JSON parser đơn giản mặc định parse số thành field; strings/booleans bị bỏ trừ khi cấu hình tag_keys hoặc json_string_fields. Có thể chuyển sang json_v2 hoặc xpath_json để khai báo mapping cụ thể.

## 16. Tài liệu tham khảo chính thức

1. [Telegraf — Collect data with input plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/).
2. [Telegraf — Parse incoming data, tags/fields và timestamp](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/).
3. [Telegraf — Input data formats](https://docs.influxdata.com/telegraf/v1/data_formats/input/).
4. [HTTP Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/http/).
5. [HTTP Listener v2 Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/http_listener_v2/).
6. [MQTT Consumer Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/).
7. [Apache Kafka Consumer Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/kafka_consumer/).
8. [Collect data from Kafka — worked example](https://docs.influxdata.com/telegraf/v1/examples/collect-kafka/).
9. [Modbus Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/modbus/).
10. [OPC UA Client Reader Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/opcua/).
11. [SNMP Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/snmp/).
12. [Telegraf JSON v2 input data format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/).
13. [Telegraf XPath JSON input data format](https://docs.influxdata.com/telegraf/v1/data_formats/input/xpath_json/).

**Điểm chốt:** Chọn input plugin theo **cách nguồn phát dữ liệu**: poll HTTP, nhận webhook, subscribe MQTT, consume Kafka, đọc register Modbus, subscribe OPC UA hoặc poll SNMP. Sau đó chọn parser đúng cấu trúc payload, ánh xạ tags/fields/timestamp có chủ đích và kiểm chứng output bằng dữ liệu thật. Một cấu hình Telegraf chỉ đáng tin khi biết rõ nó đọc từ đâu, mất dữ liệu ở đâu khi nguồn gián đoạn và metric được tạo ra mang đúng ý nghĩa nghiệp vụ.
