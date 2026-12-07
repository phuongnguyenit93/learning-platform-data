# Theo dõi Telegraf, hàng đợi gửi và dữ liệu đến chậm

> **Chương:** Giám sát vận hành  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Theo dõi sức khỏe từng Telegraf agent và từng input/output, phát hiện hàng đợi gửi tăng, metric bị drop/reject, nguồn queue bị nghẽn và dữ liệu đến trễ so với thời điểm sự kiện. Ví dụ gắn với Telegraf v1 và InfluxDB 1.x, 2.x, 3 Core; không coi một write response thành công là bằng chứng duy nhất rằng toàn bộ dữ liệu nguồn đã được lưu.

## 1. Quan sát toàn bộ đường đi của một metric

Một hệ thống thu thập dữ liệu chuỗi thời gian có nhiều hàng đợi và nhiều mốc thời gian. Nếu chỉ nhìn dashboard InfluxDB, người vận hành khó phân biệt agent không thu thập được, agent đã thu thập nhưng chưa gửi, broker còn backlog hay dữ liệu đã được ghi với timestamp cũ.

Đường đi cơ bản:

~~~text
Thiết bị / ứng dụng / broker
          |
          v
  Telegraf input plugin
  - polling hoặc service input
  - parse và gắn timestamp
          |
          v
  Processor / Aggregator (tùy chọn)
          |
          v
  Output buffer riêng cho từng output
          |
          v
  Batch + flush + retry
          |
          v
  HTTP write API / destination
          |
          v
  InfluxDB database / bucket
          |
          v
  Query, dashboard và cảnh báo
~~~

Cần phân biệt ba loại backlog:

1. **Queue ở nguồn:** Kafka, MQTT, AMQP hoặc hệ thống message broker còn message chưa được consumer xác nhận. Queue này nằm ngoài Telegraf.
2. **Buffer của output Telegraf:** metric đã đi vào pipeline nhưng chưa được output ghi thành công. Mỗi output plugin có buffer riêng.
3. **Cửa sổ aggregator:** metric đang chờ đủ thời gian để được tổng hợp. Đây là trạng thái chờ theo event timestamp, không phải lỗi kết nối đến InfluxDB.

Dữ liệu đến chậm cũng có hai ý nghĩa khác nhau:

- **Write chậm:** metric được Telegraf thu thập đúng lúc nhưng phải chờ buffer, retry hoặc mạng trước khi đến InfluxDB.
- **Event đến trễ:** dữ liệu chỉ được gửi đến Telegraf sau thời điểm sự kiện đã xảy ra, ví dụ thiết bị offline rồi gửi bù, broker backlog hoặc job replay.

Một dashboard vận hành tốt phải quan sát được cả agent, output, broker, write endpoint và độ trễ giữa event time với arrival time.

## 2. Metric nội bộ của Telegraf

### 2.1. Bật internal input

Telegraf có input plugin `inputs.internal` để thu thập metric về chính tiến trình Telegraf và các plugin. Plugin này có từ Telegraf v1.2.0+ và đưa metric nội bộ qua pipeline bình thường như các input khác.

Ví dụ:

~~~toml
[[inputs.internal]]
  ## Tách số liệu theo từng instance của plugin.
  per_instance = true

  ## Thu thập thống kê bộ nhớ của Go runtime.
  collect_memstats = true

  ## Bật thêm Go runtime metrics khi cần điều tra sâu.
  # collect_gostats = false
~~~

`per_instance = true` hữu ích khi có nhiều instance cùng loại input/output. Nếu để mặc định, thống kê có thể được tổng hợp theo loại plugin. Có thể đặt `alias` cho các instance plugin để nhận diện chúng trong log và metric.

### 2.2. Các measurement cần quan sát

| Measurement | Phạm vi | Field quan trọng | Ý nghĩa vận hành |
|---|---|---|---|
| `internal_agent` | Tổng thể agent | `metrics_gathered`, `metrics_written`, `metrics_dropped`, `metrics_rejected`, `gather_errors`, `gather_timeouts`, `write_errors` | Tín hiệu tổng quan về thu thập và ghi |
| `internal_gather` | Từng input type/instance | `gather_time_ns`, `gather_errors`, `gather_timeouts`, `metrics_gathered`, `startup_errors` | Input nào chậm hoặc không thu thập được |
| `internal_write` | Từng output type/instance | `buffer_size`, `buffer_limit`, `metrics_added`, `metrics_written`, `metrics_dropped`, `metrics_rejected`, `metrics_filtered`, `write_errors`, `write_time_ns` | Output nào bị backpressure hoặc từ chối dữ liệu |
| `internal_memstats` | Tiến trình Telegraf | `heap_alloc_bytes`, `heap_in_use_bytes`, `heap_sys_bytes`, `num_gc`, `total_alloc_bytes` | Áp lực bộ nhớ và hoạt động garbage collection |
| `internal_<plugin>` | Plugin cụ thể | Các field do plugin định nghĩa | Ví dụ số request, message nhận được hoặc payload size |

Một số tag thường dùng:

- `host`: máy đang chạy Telegraf.
- `input`: loại input trong `internal_gather`.
- `output`: loại output trong `internal_write`.
- `version`: phiên bản Telegraf.
- `go_version`: phiên bản Go dùng để build Telegraf.
- `alias`: định danh instance nếu plugin được cấu hình alias.

### 2.3. Phân biệt drop, reject và filter

Ba field này không có cùng ý nghĩa:

| Field | Ý nghĩa | Hành động |
|---|---|---|
| `metrics_dropped` | Metric bị loại khỏi buffer mà không được gửi, thường do buffer đầy | Điều tra backlog, năng lực output và dung lượng buffer |
| `metrics_rejected` | Metric bị service endpoint hoặc serializer từ chối | Kiểm tra HTTP response, line protocol, schema, precision và quyền |
| `metrics_filtered` | Metric không khớp filter cấu hình của output | Xác minh filter có đúng chủ đích hay không |

`metrics_filtered` không tự động là mất dữ liệu: có thể metric được gửi sang output khác hoặc bị loại theo thiết kế. `metrics_rejected` cũng không đồng nghĩa toàn bộ batch đã mất; một số output hỗ trợ partial write và xử lý phần bị từ chối riêng. Hành vi retry/reject phụ thuộc output plugin và destination.

### 2.4. Không trừ tổng gathered cho tổng written để kết luận mất dữ liệu

`metrics_gathered` là số metric input thu thập thành công; `metrics_written` tổng hợp từ output plugin. Hai số này không phải lúc nào cũng có thể trừ trực tiếp để tính số metric thất lạc:

- Một metric có thể được gửi đến nhiều output.
- Output filter có thể cố ý chỉ nhận một tập metric.
- Processor hoặc aggregator có thể tạo metric mới hoặc thay đổi số lượng metric.
- Input/service plugin có thể có semantics riêng.
- Counter có thể reset khi tiến trình khởi động lại.

Hãy đọc `internal_write` theo từng tag `output` và đối chiếu với filter/processor tương ứng. Dùng chênh lệch counter theo từng khoảng thời gian, có xử lý reset khi Telegraf restart, thay vì chỉ nhìn giá trị tích lũy từ đầu tiến trình.

## 3. Lưu và chuyển tiếp metric giám sát

### 3.1. Gửi internal metrics đến InfluxDB

Ví dụ cho InfluxDB OSS 2.x:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.internal]]
  per_instance = true
  collect_memstats = true

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "$TELEGRAF_MONITOR_TOKEN"
  organization = "ops"
  bucket = "telegraf_monitoring"
  namepass = ["internal_*"]
~~~

Token phải chỉ có quyền ghi vào bucket giám sát. Dùng secret store hoặc cơ chế inject secret của nền tảng; không commit token thật vào file cấu hình.

Đối với các thế hệ khác, chọn output plugin tương ứng:

| Destination | Telegraf output plugin | Thông tin đích |
|---|---|---|
| InfluxDB 1.x | `outputs.influxdb` | URL, database, username/password hoặc credential phù hợp |
| InfluxDB 2.x | `outputs.influxdb_v2` | URL, token, organization, bucket |
| InfluxDB 3 Core | `outputs.influxdb_v3` | URL, token, database |

Ví dụ output cho InfluxDB 3 Core:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["https://influx3.example.internal:8181"]
  token = "$INFLUXDB3_MONITOR_TOKEN"
  database = "telegraf_monitoring"
  namepass = ["internal_*"]
~~~

Dùng bucket/database riêng cho telemetry vận hành giúp đặt retention, quyền truy cập và dashboard giám sát độc lập với dữ liệu nghiệp vụ. Giữ các tag như `host`, `input`, `output`, `version` để drill-down; không thêm tag có giá trị ngẫu nhiên hoặc thay đổi liên tục.

### 3.2. Không phụ thuộc hoàn toàn vào chính output đang cần giám sát

Nếu `inputs.internal` gửi metric qua chính output InfluxDB đang mất kết nối, các metric giám sát cũng có thể nằm trong buffer của output đó. Trong lúc sự cố kéo dài, dashboard trung tâm có thể không nhận được trạng thái mới nhất của agent.

Nên có ít nhất một đường quan sát độc lập:

- Thu thập log và trạng thái service từ systemd/journald hoặc Windows Event Log.
- Dùng `outputs.prometheus_client` để mở endpoint `/metrics` cho Prometheus scrape tại chỗ.
- Dùng Telegraf Controller/heartbeat cho fleet nếu tổ chức triển khai sản phẩm này.
- Theo dõi queue depth và consumer lag trực tiếp tại broker.
- Theo dõi dung lượng đĩa nơi đặt disk buffer từ hệ điều hành.

Ví dụ expose internal metrics qua Prometheus:

~~~toml
[[outputs.prometheus_client]]
  listen = ":9273"
  path = "/metrics"
  namepass = ["internal_*"]
~~~

Chỉ mở endpoint trên interface/mạng quản trị cần thiết. Nếu Prometheus không scrape được, log và service monitor của hệ điều hành vẫn phải cho biết Telegraf còn chạy hay không.

### 3.3. Log và trạng thái tiến trình

Telegraf mặc định ghi log ra stderr; khi chạy bằng systemd, log thường được thu vào journal. Trên Windows, thông báo khởi động service được ghi vào Windows Event Log. Có thể bật debug tạm thời khi điều tra, nhưng cần tắt sau khi xử lý để tránh log quá nhiều và vô tình lộ thông tin cấu hình.

Theo dõi ít nhất:

- Service có đang running không.
- Thời điểm log gần nhất.
- Startup error của input/output.
- Lỗi DNS, TLS, timeout, authentication hoặc permission.
- Thời gian từ lần gather cuối và lần write thành công cuối.
- Số lần restart và nguyên nhân restart.

## 4. Hàng đợi gửi và buffer của output

### 4.1. Batching và flush

Mỗi output plugin có buffer riêng chứa metric đang chờ ghi. Telegraf gửi batch tối đa `metric_batch_size` metric khi đạt `flush_interval`, hoặc sớm hơn nếu batch đã đầy.

| Tùy chọn | Tác dụng | Cần theo dõi |
|---|---|---|
| `metric_batch_size` | Số metric tối đa trong một lần write | Batch quá nhỏ làm tăng overhead request; quá lớn có thể vượt giới hạn payload/timeout |
| `flush_interval` | Khoảng thời gian tối đa giữa các lần flush | Flush quá chậm làm tăng độ trễ; quá nhanh làm tăng request overhead |
| `flush_jitter` | Thêm độ lệch ngẫu nhiên cho flush | Giảm việc nhiều agent cùng flush tạo write spike |
| `metric_buffer_limit` | Số metric chưa gửi tối đa của mỗi output trong memory buffer | Tăng khả năng chịu outage nhưng tăng mức RAM tối đa |

Output có thể flush trước `flush_interval` nếu batch đầy. Hãy tune theo kích thước metric, tần suất ingest, latency và giới hạn của destination; không sao chép một bộ số cấu hình cho mọi agent.

### 4.2. Ước lượng thời gian chịu outage

Với memory buffer, có thể ước lượng gần đúng:

\[
T_{\text{buffer}} \approx \frac{B}{R}
\]

Trong đó:

- \(B\): `metric_buffer_limit`, tính theo metric.
- \(R\): tốc độ metric đi vào output, tính theo metric/giây.
- \(T_{\text{buffer}}\): thời gian chịu outage xấp xỉ trước khi buffer đầy.

Ví dụ output nhận 500 metric/giây và buffer chứa tối đa 300.000 metric:

\[
T_{\text{buffer}} \approx \frac{300.000}{500} = 600 \text{ giây}
\]

Tức khoảng 10 phút nếu tốc độ đến ổn định và không có write thành công. Đây là ước lượng cho từng output; output khác có thể có tốc độ và buffer riêng.

Khi destination ngừng hoạt động, Telegraf giữ batch thất bại trong buffer và thử lại ở lần flush tiếp theo. Khi buffer memory đầy, Telegraf bỏ metric cũ nhất để dành chỗ cho metric mới. Vì vậy, buffer tăng liên tục là cảnh báo sớm; `metrics_dropped > 0` cho biết dữ liệu đã thực sự bị loại khỏi buffer.

### 4.3. Thời gian hồi phục sau outage

Khi destination hoạt động lại, output phải vừa gửi backlog vừa tiếp nhận metric mới. Gọi:

- \(Q\): backlog đang chờ.
- \(W\): tốc độ output có thể ghi thành công.
- \(R\): tốc độ metric mới tiếp tục đến.

Nếu \(W \leq R\), backlog không thể giảm. Nếu \(W > R\), thời gian xả backlog lý tưởng gần đúng là:

\[
T_{\text{drain}} \approx \frac{Q}{W-R}
\]

Ví dụ backlog 200.000 metric, output ghi được 1.500 metric/giây và đầu vào tiếp tục tạo 500 metric/giây:

\[
T_{\text{drain}} \approx \frac{200.000}{1.500-500} = 200 \text{ giây}
\]

Nếu output chỉ vừa đủ ghi bằng tốc độ đầu vào, buffer có thể không bao giờ trở về mức thấp. Cần xem xét capacity destination, batch size, số output worker nếu plugin hỗ trợ và tốc độ ingest nguồn.

### 4.4. Memory buffer và disk buffer

| Chế độ | Cách hoạt động | Rủi ro và cách giám sát |
|---|---|---|
| `memory` (mặc định) | Buffer nằm trong RAM của tiến trình | Mất metric đang chờ nếu Telegraf dừng; khi đầy, metric cũ nhất bị drop |
| `disk` | Mỗi output lưu buffer vào write-ahead log trong `buffer_directory`; xóa entry sau khi ghi thành công | Cần theo dõi dung lượng đĩa, quyền thư mục, I/O và thời gian replay sau restart |

Ví dụ bật disk buffer:

~~~toml
[agent]
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
~~~

Disk buffer giúp giữ metric chờ ghi qua lần restart của Telegraf. Sau khi khởi động lại, Telegraf flush dữ liệu đã có trong log trước khi chuyển sang metric mới. Tài liệu Telegraf nêu disk buffer không tự giới hạn dung lượng thư mục; nếu filesystem đầy, agent hoặc dịch vụ khác trên máy có thể bị ảnh hưởng.

Disk buffer được giới thiệu trong Telegraf v1.32.0. Hãy kiểm tra release note và thử nghiệm trên đúng phiên bản đang chạy trước khi triển khai rộng. Theo dõi:

- Dung lượng còn trống của filesystem chứa `buffer_directory`.
- Kích thước thư mục theo thời gian.
- Tốc độ tăng khi destination mất kết nối.
- Tốc độ giảm sau khi destination hồi phục.
- Quyền truy cập, owner và độ bền của volume khi container/VM restart.

`buffer_limit` trong `internal_write` không có ý nghĩa như capacity của memory buffer khi dùng disk strategy. Telegraf Controller có biến CEL `buffer_fullness` cho đánh giá buffer; với disk buffer, giá trị này có thể vượt 1.0. Không áp dụng ngưỡng memory-buffer theo tỷ lệ `buffer_size / buffer_limit` cho disk buffer.

### 4.5. Nhiều output có nhiều buffer độc lập

Nếu một Telegraf agent gửi metric đến InfluxDB và một hệ thống khác, mỗi output có buffer và tiến trình retry riêng. Một output có thể nghẽn trong khi output còn lại vẫn ghi được.

Điều này có hai hệ quả:

- Quan sát `internal_write` theo tag `output`, không chỉ theo `host`.
- Không suy ra destination A khỏe chỉ vì destination B ghi thành công.

Có thể dùng `namepass`, `namedrop`, `tagpass` hoặc `tagexclude` để tách luồng. Filter phải được review như một phần của hợp đồng dữ liệu: metric bị filter có thể là chủ đích, nhưng filter sai có thể khiến dữ liệu không bao giờ đến bucket đích.

## 5. Queue input và xác nhận message

### 5.1. Tracking metrics hoạt động như thế nào?

Một số queue-based input như MQTT, Kafka hoặc AMQP có thể hỗ trợ tracking metrics. Khi bật tracking, Telegraf chỉ xác nhận message với nguồn sau khi metric đã được chuyển qua pipeline và handed to output theo semantics của plugin.

Nếu Telegraf hoặc host dừng trước khi hoàn tất delivery, message chưa được xác nhận có thể được broker gửi lại khi consumer hoạt động trở lại. Điều này giúp giảm nguy cơ mất message trong quá trình xử lý.

**Không phải mọi input plugin đều hỗ trợ tracking metrics.** Cần kiểm tra tài liệu của plugin cụ thể. Tài liệu Telegraf cũng lưu ý delivery acknowledgment áp dụng cho internal plugins; external plugins có thể acknowledge metric bất kể output thực tế.

### 5.2. `max_undelivered_messages`

Input hỗ trợ tracking có thể cung cấp `max_undelivered_messages`, giới hạn số message Telegraf đọc trước khi cần acknowledgment.

- Đặt quá cao có thể khiến Telegraf đẩy các batch liên tục đến output và bỏ qua nhịp flush thông thường.
- Đặt quá thấp có thể làm broker không cung cấp đủ message để output tạo batch hiệu quả.
- Chọn giá trị theo `metric_batch_size`, tốc độ message, khả năng output và giới hạn prefetch của broker.

Ví dụ với một input có hỗ trợ tracking:

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt.example.internal:1883"]
  topics = ["factory/+/events"]
  client_id = "telegraf-factory-events"
  qos = 1
  persistent_session = true
  max_undelivered_messages = 1000
  data_format = "json_v2"
~~~

Đây là cấu hình minh họa; các option và tracking support cần đối chiếu với phiên bản/plugin MQTT đang triển khai. Với Kafka, AMQP hoặc queue khác, tên option và semantics acknowledgment có thể khác.

### 5.3. Tracking không đồng nghĩa exactly-once

Tracking giúp nguồn không xác nhận message quá sớm, nhưng không biến toàn bộ broker → Telegraf → InfluxDB thành một transaction exactly-once. Có thể xảy ra trường hợp output đã ghi thành công nhưng acknowledgment về broker chưa hoàn tất; khi đó message có thể được phát lại.

Để xử lý replay an toàn:

- Giữ timestamp sự kiện gốc ổn định qua các lần retry.
- Giữ tag nhận diện nguồn/thiết bị nhất quán.
- Không thay timestamp bằng `now()` mỗi lần replay nếu muốn cùng một sự kiện được ghi vào cùng một point identity.
- Nếu nghiệp vụ cần nhận diện event riêng, giữ event ID như field hoặc metadata phù hợp.
- Đánh giá semantics ghi trùng của destination và consumer trước khi bật retry/replay.

InfluxDB xác định point dựa trên measurement/table, tag set và timestamp. Cùng một point identity được ghi lại có thể hợp nhất/ghi đè field set theo quy tắc của engine; nếu timestamp thay đổi mỗi lần replay, bản ghi có thể trở thành nhiều point riêng.

### 5.4. Theo dõi broker riêng với Telegraf

`internal_write.buffer_size` cho biết backlog ở output Telegraf, không cho biết toàn bộ queue depth ở Kafka/MQTT/AMQP. Cần thêm metric từ broker hoặc consumer group:

- Message count/bytes còn trong queue.
- Consumer lag hoặc offset lag.
- Tốc độ publish và consume.
- Số lần redelivery/retry.
- Số message dead-letter hoặc rejected.
- Age của message cũ nhất nếu broker cung cấp.

Nếu broker lag tăng nhưng output buffer thấp, vấn đề có thể ở input/consumer hoặc broker. Nếu broker lag thấp nhưng output buffer tăng, tập trung vào destination/write path.

## 6. Hiểu write response của InfluxDB

Telegraf giữ batch và retry khi output write thất bại, nhưng không phải mọi HTTP error đều có cùng ý nghĩa. Phải xem response body và phiên bản InfluxDB.

### 6.1. InfluxDB OSS 2.x

Với write API `/api/v2/write` của InfluxDB OSS 2.x:

| HTTP status | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `204` | Toàn bộ dữ liệu trong batch được ghi và queryable | Ghi nhận write thành công |
| `400` | Line protocol sai; batch bị từ chối | Sửa format, escaping, field type hoặc precision |
| `401` | Token thiếu/sai hoặc không có quyền write | Kiểm tra token, organization và bucket |
| `404` | Organization hoặc bucket không tồn tại | Kiểm tra resource và cấu hình đích |
| `422` | Một phần hoặc toàn bộ point bị từ chối do lỗi ngữ nghĩa như schema conflict/retention | Đọc response body, xác định rejected points |
| `503` | Server tạm thời không nhận write; có `Retry-After` | Retry theo hướng dẫn và theo dõi buffer |

InfluxDB OSS 2.x ghi đồng bộ: response thể hiện trạng thái cuối cùng của write và dữ liệu được chấp nhận đã queryable. InfluxDB Cloud có thêm quota/rate-limit behavior, bao gồm HTTP `429` trong một số trường hợp; không áp dụng bảng lỗi Cloud cho mọi OSS deployment.

### 6.2. InfluxDB 3 Core

Với InfluxDB 3 Core, write API có semantics khác:

| HTTP status | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `204` | Toàn bộ batch được ingest | Ghi nhận thành công |
| `400` | Một phần hoặc toàn bộ dữ liệu bị từ chối; response body mô tả rejected points | Đọc body, phân biệt partial write với toàn bộ batch bị từ chối |
| `401` | Thiếu/sai Authorization hoặc token không có quyền ghi database | Kiểm tra token và scope |
| `404` | Database/resource không tồn tại | Kiểm tra database name và endpoint |
| `503` | Server tạm thời không nhận write; có thể có `Retry-After` | Retry sau thời gian được chỉ định |

Trong InfluxDB 3 Core, mặc định `no_sync=false`, write response chỉ trả về sau khi dữ liệu được ghi bền vững qua WAL. Với batch có point lỗi, không được giả định `400` đồng nghĩa mọi point đều bị loại; hãy đọc response body để phân biệt partial write với toàn bộ batch bị từ chối.
Nếu bật `no_sync=true`, server có thể acknowledge trước khi WAL persistence hoàn tất; độ trễ thấp hơn nhưng rủi ro mất dữ liệu khi process/crash trước khi flush cao hơn. Không dùng chế độ này cho dữ liệu không thể tái tạo nếu chưa chấp nhận trade-off durability.

Từ InfluxDB 3.12, khi WAL buffer đạt giới hạn được cấu hình, Core có thể trả HTTP `429` với thông báo buffer đầy và yêu cầu retry sau một khoảng ngắn. Đây là backpressure từ server; theo dõi write latency, WAL buffer và response trước khi tăng tốc gửi.

### 6.3. Lỗi có thể sửa và lỗi cần retry

| Nhóm lỗi | Ví dụ | Retry có ích không? |
|---|---|---|
| Tạm thời | Timeout, mất mạng, `503`, rate limit có thời hạn | Có, theo backoff/Retry-After |
| Authentication | `401`, token hết hạn/sai scope | Không cho đến khi credential được sửa |
| Resource | `404` database/bucket không tồn tại | Không cho đến khi resource/config được sửa |
| Payload/schema | Line protocol sai, type conflict, retention rejection | Retry nguyên batch thường không giải quyết được |
| Backpressure | Buffer server đầy, `429` hoặc `503` theo phiên bản | Có thể retry sau khi server giải phóng capacity |

Một số output plugin có khả năng xử lý partial write: đánh dấu metric được chấp nhận, bỏ metric bị từ chối và giữ phần còn lại để retry. Không giả định mọi plugin đều xử lý partial response giống nhau. Kiểm tra `metrics_rejected`, `metrics_dropped`, log và response của output plugin.

## 7. Theo dõi dữ liệu đến chậm

### 7.1. Phân biệt event time, read time và arrival time

Một metric có thể có nhiều mốc thời gian:

| Mốc | Ý nghĩa | Nguồn |
|---|---|---|
| Event time | Thời điểm sự kiện/đo lường thực sự xảy ra | Sensor, ứng dụng hoặc message payload |
| Telegraf read/gather time | Thời điểm Telegraf đọc hoặc thu thập dữ liệu | Input plugin/agent |
| Arrival/ingest time | Thời điểm dữ liệu đến broker, Telegraf hoặc InfluxDB | Broker, producer hoặc lớp ingest được instrument |

InfluxDB lưu timestamp của point. Timestamp này thường nên đại diện cho event time của phép đo. Không nên thay event time bằng thời điểm write chỉ để biểu đồ trông mới hơn; làm vậy sẽ che giấu dữ liệu đến trễ và làm sai timeline của sự kiện.

Telegraf parser có thể đọc timestamp từ payload. Nếu không cấu hình timestamp, Telegraf gán thời điểm dữ liệu được đọc. Với Unix timestamp, cần chọn đúng format `unix`, `unix_ms`, `unix_us` hoặc `unix_ns`; nếu thiết bị gửi local timestamp thay cho UTC, cần xử lý timezone theo cấu hình parser.

### 7.2. Giữ arrival timestamp riêng

InfluxDB không tự thêm một field arrival timestamp phổ quát vào mọi point. Nếu cần đo độ trễ đầu-cuối, producer, broker hoặc lớp ingest phải cung cấp thêm một timestamp nhận dữ liệu.

Ví dụ schema sự kiện:

~~~text
sensor_events,sensor=s-17 temperature_c=28.4,received_at_unix_ns=1735689665000000000i 1735689600000000000
~~~

Trong ví dụ:

- Timestamp cuối dòng là event time của phép đo.
- `received_at_unix_ns` là field integer chứa thời điểm hệ thống nhận message.
- Chênh lệch hai mốc cho biết arrival delay.

Không giả định Telegraf tự sinh `received_at_unix_ns`. Trường này phải được producer/broker đưa vào payload hoặc được một lớp ingest riêng bổ sung. Nếu chỉ có event timestamp, có thể đo tuổi của dữ liệu tại thời điểm query, nhưng không thể kết luận chính xác dữ liệu đã mất bao lâu trên đường truyền.

### 7.3. Tính arrival delay trong InfluxDB 3 SQL

Nếu `received_at_unix_ns` là field integer theo nanosecond:

~~~sql
SELECT
    time AS event_time,
    to_timestamp(received_at_unix_ns) AS received_at,
    to_unixtime(to_timestamp(received_at_unix_ns))
      - to_unixtime(time) AS arrival_delay_seconds,
    sensor,
    temperature_c
FROM sensor_events
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY time DESC;
~~~

`to_timestamp()` diễn giải integer đầu vào là Unix nanosecond timestamp. `to_unixtime()` đổi timestamp thành giây Unix để tính chênh lệch. Nếu nguồn dùng millisecond hoặc microsecond, phải chuyển đổi đúng đơn vị trước khi dùng hàm này.

### 7.4. Tính arrival delay trong Flux

Với InfluxDB 2.x và Flux, có thể pivot field arrival time cùng field đo rồi so sánh epoch nanosecond:

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_events" and
        (r._field == "temperature_c" or
         r._field == "received_at_unix_ns")
    )
    |> group(columns: ["sensor", "_field"])
    |> last()
    |> group(columns: ["sensor"])
    |> pivot(
        rowKey: ["_time", "sensor"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({
        r with
        arrival_delay_seconds:
            float(v: int(v: r.received_at_unix_ns) - int(v: r._time))
            / 1000000000.0
    }))
~~~

Đây là ví dụ cho trường hợp mỗi sensor có một point chứa cả field đo và arrival timestamp tương ứng. Nếu hai field được ghi thành các point khác timestamp hoặc khác tag set, phải căn chỉnh chúng trước khi pivot. Không dùng `last()` để ghép hai luồng có identity khác nhau.

### 7.5. Đo độ trễ theo phân vị và theo nguồn

Không chỉ nhìn một point trễ nhất. Nên tính và theo dõi:

- p50 arrival delay: độ trễ thường gặp.
- p95/p99 arrival delay: phần đuôi của phân phối, hữu ích để phát hiện backlog bất thường.
- Tỷ lệ point vượt SLA, ví dụ trễ hơn 30 giây.
- Age của point mới nhất theo `site`, `device`, `source` hoặc `consumer`.
- Khoảng cách giữa hai lần ingest liên tiếp của từng nguồn.

Nếu một thiết bị chỉ gửi mỗi 5 phút, không thể dùng cùng ngưỡng “không có dữ liệu trong 1 phút” như một sensor gửi mỗi giây. Ngưỡng phải dựa trên cadence dự kiến, jitter, mạng và SLA.

### 7.6. Dữ liệu đến trễ ảnh hưởng aggregator như thế nào?

Telegraf aggregator dùng `period` để xác định cửa sổ và `delay` để chờ các input cùng chu kỳ có thời gian gửi metric. `grace` quy định khoảng thời gian metric đến trễ còn được chấp nhận vào aggregation period kế tiếp theo semantics của aggregator; đây không phải cơ chế backfill tùy ý mọi cửa sổ lịch sử.

Các điểm cần nhớ:

- `period` là kích thước cửa sổ.
- `delay` là thời gian chờ trước khi flush aggregate.
- `grace` là khoảng thời gian bổ sung để chấp nhận metric đến trễ vào kỳ aggregation kế tiếp.
- Metric có timestamp nằm ngoài period hiện tại không được tính vào cửa sổ đó.
- `grace` mặc định là `0s`.
- `drop_original` mặc định là `false`, nghĩa là aggregator vừa phát aggregate vừa chuyển tiếp metric gốc.

Ví dụ:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  delay = "5s"
  grace = "30s"
  drop_original = false
  stats = ["mean", "min", "max"]
~~~

Nếu nguồn có thể trễ 20 giây, hãy chọn `grace` đủ rộng theo semantics và chu kỳ của aggregator để metric đến muộn còn được chấp nhận trong kỳ kế tiếp. Tăng `grace` làm thời gian chờ xử lý dài hơn và có thể tăng độ trễ đầu ra. Nếu metric đến sau khi cửa sổ/grace đã kết thúc, aggregator không tự sửa lại mọi aggregate lịch sử. Hãy giữ raw metric nếu cần khả năng đối soát hoặc backfill.

## 8. Truy vấn giám sát theo từng thế hệ InfluxDB

### 8.1. InfluxQL trên InfluxDB 1.x/2.x

Truy vấn trạng thái gần nhất của từng output:

~~~sql
SELECT
  last("buffer_size") AS buffer_size,
  last("buffer_limit") AS buffer_limit,
  last("metrics_dropped") AS metrics_dropped,
  last("metrics_rejected") AS metrics_rejected,
  last("write_errors") AS write_errors,
  last("write_time_ns") AS write_time_ns
FROM "internal_write"
WHERE time > now() - 15m
GROUP BY "host", "output";
~~~

Truy vấn số liệu input:

~~~sql
SELECT
  last("gather_errors") AS gather_errors,
  last("gather_timeouts") AS gather_timeouts,
  last("gather_time_ns") AS gather_time_ns,
  last("metrics_gathered") AS metrics_gathered
FROM "internal_gather"
WHERE time > now() - 15m
GROUP BY "host", "input";
~~~

Dùng `GROUP BY` theo `host`, `input` hoặc `output` để tìm agent/plugin gặp sự cố. Counter là giá trị tích lũy; cần xem mức tăng giữa các lần lấy mẫu thay vì chỉ cảnh báo khi giá trị lớn hơn 0.

### 8.2. Flux trên InfluxDB 2.x

Ví dụ lấy `buffer_size` và `buffer_limit` mới nhất cho từng host/output trong memory-buffer mode:

~~~flux
from(bucket: "telegraf_monitoring")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "internal_write" and
        (r._field == "buffer_size" or r._field == "buffer_limit")
    )
    |> group(columns: ["host", "output", "_field"])
    |> last()
    |> group(columns: ["host", "output"])
    |> pivot(
        rowKey: ["_time", "host", "output"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({
        r with
        buffer_ratio:
            if r.buffer_limit > 0 then
                float(v: r.buffer_size) / float(v: r.buffer_limit)
            else
                0.0
    }))
~~~

Chỉ dùng tỷ lệ này khi `buffer_limit` có ý nghĩa cho loại buffer đang chạy. Với disk strategy, theo dõi filesystem và buffer directory; không coi `buffer_limit` là capacity của disk.

Để điều tra input chậm:

~~~flux
from(bucket: "telegraf_monitoring")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "internal_gather" and
        (r._field == "gather_time_ns" or
         r._field == "gather_errors" or
         r._field == "gather_timeouts")
    )
    |> group(columns: ["host", "input", "_field"])
    |> last()
~~~

### 8.3. SQL trên InfluxDB 3 Core

Trong InfluxDB 3 Core, internal measurement được truy vấn như table. Ví dụ lấy mẫu gần đây:

~~~sql
SELECT
    time,
    host,
    output,
    buffer_size,
    buffer_limit,
    metrics_dropped,
    metrics_rejected,
    write_errors,
    write_time_ns
FROM internal_write
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY time DESC;
~~~

Ví dụ xem lỗi gather:

~~~sql
SELECT
    time,
    host,
    input,
    gather_errors,
    gather_timeouts,
    gather_time_ns,
    metrics_gathered
FROM internal_gather
WHERE time >= now() - INTERVAL '30 minutes'
ORDER BY time DESC;
~~~

Nếu dashboard cần một hàng mới nhất cho từng host/output, có thể dùng `GROUP BY`/window hoặc truy vấn `last` theo cú pháp SQL mà phiên bản InfluxDB 3 đang hỗ trợ. Kiểm tra schema table thực tế và query plan khi dữ liệu giám sát có nhiều agent.

## 9. Quy tắc cảnh báo có ích

Không nên phát cảnh báo chỉ vì một lần buffer tăng ngắn hoặc một input có một lần timeout. Kết hợp trạng thái hiện tại, tốc độ thay đổi và thời gian kéo dài.

| Tín hiệu | Cảnh báo gợi ý | Ý nghĩa |
|---|---|---|
| `internal_write.buffer_size` | Tăng liên tục hoặc duy trì gần `buffer_limit` trong nhiều chu kỳ | Output không theo kịp tốc độ đầu vào |
| `internal_write.metrics_dropped` | Counter tăng trong khoảng đo | Đã có metric bị loại khỏi buffer |
| `internal_write.metrics_rejected` | Tăng liên tục | Destination/serializer từ chối metric |
| `internal_write.write_errors` | Lặp lại qua nhiều lần flush | Write path lỗi |
| `internal_write.write_time_ns` | p95/p99 tăng so với baseline | Destination/network chậm |
| `internal_gather.gather_errors` | Tăng theo input | Input không thu thập thành công |
| `internal_gather.gather_timeouts` | Tăng hoặc vượt chu kỳ gather | Plugin thu thập quá lâu |
| `internal_memstats.heap_in_use_bytes` | Tăng dai dẳng cùng buffer | Agent có nguy cơ thiếu RAM |
| Heartbeat `Last Reported` | Quá reporting threshold | Agent ngừng gửi heartbeat |
| Broker consumer lag | Tăng liên tục hoặc age message cũ nhất vượt SLA | Telegraf không consume kịp |
| Arrival delay p95/p99 | Vượt SLA của nguồn | Dữ liệu đến sau event time quá lâu |
| Latest event age | Vượt cadence + jitter cho phép | Nguồn có thể ngừng phát dữ liệu |

Một số cách đặt ngưỡng khởi đầu (cần hiệu chỉnh theo tải thực tế):

- Memory buffer vượt 80% trong 3–5 chu kỳ: warning.
- Memory buffer vượt 95% hoặc `metrics_dropped` tăng: critical.
- `metrics_rejected` tăng liên tục: warning/critical tùy số lượng và loại lỗi.
- `write_errors` tăng qua nhiều lần flush: warning; kết hợp buffer gần đầy thành critical.
- Không có heartbeat quá 2–3 lần interval dự kiến: kiểm tra agent và Controller.
- Arrival delay p95 vượt SLA của nguồn: cảnh báo trễ dữ liệu; p99 tăng đột biến có thể là backlog hoặc replay.

Các ngưỡng này không thay thế SLA. Agent gửi metric mỗi 60 giây cần ngưỡng last-seen khác agent gửi mỗi 5 giây. Disk buffer cần cảnh báo dung lượng volume, không chỉ tỷ lệ `buffer_size / buffer_limit`.

### 9.1. Cảnh báo counter cần xử lý reset

Các field như `metrics_dropped`, `write_errors`, `metrics_gathered` là counter tích lũy. Telegraf restart có thể làm counter quay về 0. Khi tính rate/delta:

- Nhóm theo host và output/input.
- Sắp xếp theo timestamp.
- Xử lý counter reset do restart.
- Phân biệt không có mẫu với giá trị bằng 0.
- Tránh tính rate khi khoảng cách giữa hai mẫu không hợp lý.

Không cảnh báo vì counter lịch sử lớn nhưng không tăng trong khoảng hiện tại. Cần cảnh báo theo delta hoặc rate của counter.

### 9.2. Giám sát heartbeat ở quy mô fleet

Telegraf Controller có thể theo dõi fleet bằng `outputs.heartbeat`. Plugin heartbeat có từ Telegraf v1.37.0+. Mỗi heartbeat mang `instance_id`, hostname và có thể kèm statistics/configs/logs/status.

Ví dụ:

~~~toml
[[outputs.heartbeat]]
  url = "https://telegraf-controller.example.internal/agents/heartbeat"
  instance_id = "plant-a-edge-17"
  token = "$TELEGRAF_CONTROLLER_TOKEN"
  interval = "1m"
  include = ["hostname", "statistics", "configs", "logs"]
~~~

Telegraf Controller dùng reporting rule để đánh dấu agent không gửi heartbeat đúng hạn. Với Telegraf v1.38.2+, heartbeat plugin hỗ trợ đánh giá trạng thái bằng CEL:

~~~toml
[[outputs.heartbeat]]
  url = "https://telegraf-controller.example.internal/agents/heartbeat"
  instance_id = "plant-a-edge-17"
  token = "$TELEGRAF_CONTROLLER_TOKEN"
  interval = "1m"
  include = ["hostname", "statistics", "configs", "logs", "status"]

  [outputs.heartbeat.status]
    ok = "metrics > 0 && log_errors == 0"
    warn = "log_errors > 0"
    fail = "log_errors > 10"
    order = ["fail", "warn", "ok"]
    default = "ok"
~~~

Nếu biểu thức dùng `log_errors` hoặc `log_warnings`, phải include `logs` hoặc `statistics`; nếu chỉ include `status`, các counter log có thể luôn bằng 0 và tạo trạng thái khỏe giả. Dùng biến `buffer_fullness` của heartbeat CEL để đánh giá buffer khi cần; đây là biến của status evaluation, không đồng nghĩa với một field luôn có trong `internal_write`.

Telegraf Controller là sản phẩm quản lý fleet riêng. Heartbeat không thay thế việc giám sát broker, InfluxDB hoặc hệ điều hành; nếu Controller mất kết nối, agent vẫn có thể đang thu thập và ghi dữ liệu bình thường.

## 10. Chẩn đoán theo triệu chứng

| Triệu chứng | Nơi kiểm tra đầu tiên | Cách phân biệt |
|---|---|---|
| Agent không có metric mới | Service status, log, `internal_gather` | Input không chạy, plugin startup error hoặc source không có dữ liệu |
| `metrics_gathered` tăng nhưng `metrics_written` không tăng | `internal_write`, output log | Output buffer/retry hoặc output filter |
| `buffer_size` tăng, `write_errors` tăng | Network, DNS, TLS, destination health | Write path không ổn định |
| `metrics_dropped` tăng | Buffer limit và output throughput | Buffer đã đầy và bỏ metric cũ |
| `metrics_rejected` tăng nhưng buffer không tăng nhiều | Response body, schema, serializer | Metric bị destination từ chối thay vì chờ gửi |
| Buffer thấp nhưng broker lag cao | Consumer group, broker queue, input plugin | Agent chưa consume hoặc input bị nghẽn |
| Broker lag thấp nhưng buffer cao | Output plugin, InfluxDB write API | Consumer đọc được nhưng destination không nhận kịp |
| Telegraf restart làm mất dữ liệu đang chờ | `buffer_strategy`, `buffer_directory` | Memory buffer không bền qua restart |
| Disk buffer tăng mãi | Filesystem, destination, write throughput | Output không drain backlog hoặc server bị chặn |
| Dashboard báo dữ liệu trễ nhưng write API thành công | Event timestamp, broker timestamp, parser | Dữ liệu được ghi thành công với event time cũ |
| Aggregate thiếu điểm muộn | Aggregator `period`, `delay`, `grace` | Metric đến sau cửa sổ aggregation |
| Một số field không xuất hiện | `metrics_rejected`, response body, field type | Schema conflict, parse error hoặc partial write |
| Agent còn chạy nhưng Controller báo Not Reporting | Heartbeat URL/token, mạng tới Controller | Đường heartbeat lỗi độc lập với output InfluxDB |

## 11. Runbook khi buffer tăng hoặc dữ liệu đến trễ

### Bước 1 — Xác định phạm vi

- Một agent hay toàn fleet?
- Một output hay tất cả output?
- Một input/source hay nhiều nguồn?
- Queue broker có backlog không?
- InfluxDB có health/ready bình thường không?

Nếu nhiều agent cùng tăng buffer, ưu tiên kiểm tra destination, network, quota và capacity InfluxDB. Nếu chỉ một agent, kiểm tra host, plugin và tuyến mạng của agent đó.

### Bước 2 — Kiểm tra input

- Xem `internal_gather` theo `input`.
- Kiểm tra `gather_errors`, `gather_timeouts`, `startup_errors`.
- Đọc log plugin và xác minh endpoint/source còn hoạt động.
- Với service input, kiểm tra socket/listener và message source; `interval` có thể không áp dụng như polling input.

### Bước 3 — Kiểm tra output

- Xem `internal_write` theo `output`.
- Xác định `buffer_size` tăng hay đã chạm giới hạn.
- Kiểm tra `write_errors`, `write_time_ns`, `metrics_rejected`, `metrics_dropped`.
- Đọc response body và HTTP status.
- Xác minh URL, token, database/bucket, TLS, payload size và schema.

Không tăng `metric_buffer_limit` trước khi hiểu nguyên nhân output không drain. Tăng buffer chỉ kéo dài thời gian chịu outage; nó không tăng throughput của destination.

### Bước 4 — Bảo vệ dữ liệu đang chờ

- Nếu memory buffer gần đầy, ưu tiên khôi phục output hoặc giảm tải có kiểm soát.
- Nếu disk buffer, kiểm tra filesystem còn dung lượng và quyền truy cập.
- Không xóa thủ công file WAL khi chưa hiểu cấu trúc buffer.
- Với queue source, xác minh message chưa bị ack quá sớm và broker retention còn đủ.
- Ghi lại khoảng thời gian có thể đã drop/reject để đối soát.

### Bước 5 — Khi destination hồi phục

- Theo dõi buffer giảm dần.
- Đảm bảo throughput ghi thành công lớn hơn tốc độ metric mới đến.
- Kiểm tra queue lag có giảm không.
- So sánh event time với arrival time để phát hiện dữ liệu replay đến muộn.
- Xác minh không có schema rejection kéo dài.
- Theo dõi disk usage cho đến khi buffer WAL được drain.

### Bước 6 — Xác minh dữ liệu sau sự cố

- Đối chiếu số message nguồn, số message đã ack và số point có thể query.
- Tìm khoảng trống theo host/device và event time.
- Kiểm tra duplicate/replay bằng event ID hoặc point identity.
- Ghi nhận thời gian bắt đầu/kết thúc outage, số metric dropped/rejected và nguồn bị ảnh hưởng.
- Điều chỉnh buffer, batch, retry, broker prefetch hoặc capacity theo kết quả đo.

## 12. Bài thực hành: giám sát một agent thu thập cảm biến

### 12.1. Kịch bản

Một gateway ở nhà máy có:

- Telegraf thu thập nhiệt độ mỗi 10 giây.
- MQTT broker nhận event từ các sensor.
- InfluxDB 2.x lưu telemetry vào bucket `telemetry`.
- Một output khác ghi internal metrics vào bucket `telegraf_monitoring`.
- Grafana đọc telemetry và trạng thái vận hành.

Mục tiêu:

1. Phát hiện input sensor ngừng thu thập.
2. Phát hiện output buffer tăng khi InfluxDB không nhận write.
3. Phát hiện metric bị drop hoặc reject.
4. Phát hiện MQTT consumer lag.
5. Đo arrival delay từ event timestamp đến thời điểm broker nhận message.

### 12.2. Cấu hình input và output

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.internal]]
  per_instance = true
  collect_memstats = true

[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt.example.internal:1883"]
  topics = ["factory/+/sensor"]
  client_id = "telegraf-factory-gateway"
  qos = 1
  persistent_session = true
  max_undelivered_messages = 1000
  data_format = "json_v2"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "$INFLUX_TELEMETRY_TOKEN"
  organization = "ops"
  bucket = "telemetry"
  namedrop = ["internal_*"]

[[outputs.influxdb_v2]]
  alias = "telegraf-monitoring"
  urls = ["https://influx.example.internal:8086"]
  token = "$INFLUX_MONITOR_TOKEN"
  organization = "ops"
  bucket = "telegraf_monitoring"
  namepass = ["internal_*"]
~~~

Cấu hình này minh họa hai output độc lập. Input MQTT phải dùng đúng parser/schema payload và plugin version có tracking support nếu muốn acknowledgment sau output. Nếu không cần tách token/bucket, có thể dùng một output và tổ chức bucket/filter theo thiết kế đã duyệt.

### 12.3. Thiết kế event time và arrival time

Payload nguồn nên giữ:

- `event_time`: thời điểm sensor đo.
- `broker_received_at`: thời điểm broker nhận message hoặc timestamp do broker cung cấp.
- `sensor_id`: định danh ổn định của sensor.
- Các field đo như `temperature_c`.

Telegraf parser cần cấu hình timestamp đúng định dạng của `event_time`. Nếu không cấu hình, Telegraf có thể gán thời điểm đọc payload và làm mất khả năng đo event lateness thực tế.

Đưa `broker_received_at` vào field integer nanosecond hoặc một representation thời gian có thể chuyển đổi rõ ràng. Tính arrival delay và theo dõi p95/p99 theo `sensor_id`/site.

### 12.4. Kiểm tra và nghiệm thu

- `internal_gather` không có `gather_errors`/`gather_timeouts` kéo dài.
- `internal_write.buffer_size` trở về mức nền sau mỗi đợt flush.
- `metrics_dropped` không tăng trong điều kiện bình thường.
- `metrics_rejected` bằng 0 hoặc có giải thích cho các rejection dự kiến.
- MQTT consumer lag không tăng liên tục.
- Arrival delay p95 nằm trong SLA của nguồn.
- Khi mô phỏng InfluxDB tạm ngừng, buffer tăng và sau khi phục hồi thì giảm.
- Nếu Telegraf restart trong lúc destination mất kết nối, disk buffer hoặc broker replay giữ được dữ liệu theo thiết kế.
- Dashboard/alert nhận biết được agent mất heartbeat ngay cả khi bucket telemetry không có point mới.

## 13. Checklist vận hành định kỳ

### Telegraf agent

- [ ] `inputs.internal` được bật và gửi được tới đường monitoring.
- [ ] Có tag `host`, `input`, `output`, `version` để phân biệt agent/plugin.
- [ ] Có `alias` hoặc `per_instance` khi cần phân biệt nhiều plugin instance.
- [ ] Log và service status được thu thập.
- [ ] Bộ nhớ Telegraf và thời gian gather/write có baseline.

### Output buffer

- [ ] `metric_batch_size`, `flush_interval`, `flush_jitter` được chọn theo tải.
- [ ] `metric_buffer_limit` được tính theo tốc độ metric và outage mục tiêu.
- [ ] Có alert cho buffer tăng, drop và reject.
- [ ] Disk buffer có kiểm soát dung lượng, quyền và I/O của filesystem.
- [ ] Không xóa WAL thủ công khi chưa có runbook.

### Queue input

- [ ] Plugin được xác nhận hỗ trợ tracking metrics nếu cần ack sau output.
- [ ] `max_undelivered_messages` phù hợp với batch size và broker.
- [ ] Broker queue depth/consumer lag được giám sát độc lập.
- [ ] Retention/persistent session của broker đáp ứng thời gian outage dự kiến.
- [ ] Có xử lý replay và duplicate theo event timestamp/identity.

### Dữ liệu đến trễ

- [ ] Parser giữ event timestamp từ nguồn.
- [ ] Arrival timestamp được instrument riêng nếu cần đo end-to-end lag.
- [ ] Có p95/p99 arrival delay và latest-event age theo nguồn.
- [ ] Aggregator `delay`/`grace` được đặt theo lateness thực tế.
- [ ] Raw event được giữ nếu cần đối soát/backfill.

### Destination InfluxDB

- [ ] Có theo dõi HTTP write status và response body.
- [ ] Phân biệt lỗi tạm thời với authentication, resource và schema error.
- [ ] Kiểm tra token, database/bucket, retention và timestamp precision.
- [ ] Theo dõi capacity, memory, WAL hoặc rate limit theo đúng phiên bản InfluxDB.
- [ ] Có quy trình đối soát sau outage.

## 14. Bài tập và lời giải

### Bài 1 — Buffer tăng nhưng chưa drop

`buffer_size` tăng từ 1.000 lên 7.000, `buffer_limit` là 10.000 và `metrics_dropped` vẫn bằng 0. Điều gì đang xảy ra?

**Đáp án:** Output đang tích lũy backlog và chưa chạm giới hạn. Cần xem tốc độ tăng buffer, `write_errors`, `write_time_ns` và destination health. Đây là cảnh báo sớm trước khi drop xảy ra.

### Bài 2 — Buffer đầy

`buffer_size` duy trì bằng `buffer_limit` và `metrics_dropped` tăng. Hành động ưu tiên là gì?

**Đáp án:** Khôi phục output hoặc giảm backlog bằng cách xử lý nguyên nhân destination chậm. Tăng buffer chỉ kéo dài thời gian chịu outage và tăng RAM, không giải quyết throughput.

### Bài 3 — Drop khác reject thế nào?

`metrics_dropped` tăng nhưng `metrics_rejected` không tăng. Có thể kết luận gì?

**Đáp án:** Metric đã bị loại khỏi buffer trước khi gửi, thường vì buffer đầy. Không có bằng chứng rằng destination đã từ chối chúng; kiểm tra output backpressure và buffer capacity.

### Bài 4 — Rejected points

`metrics_rejected` tăng, buffer không tăng nhiều và InfluxDB trả lỗi field type conflict. Có nên tăng `metric_buffer_limit` không?

**Đáp án:** Không. Đây là lỗi schema/semantic. Cần sửa field type hoặc dữ liệu đầu vào; retry nguyên batch không giải quyết lỗi cố định.

### Bài 5 — Nguồn queue còn backlog

`internal_write.buffer_size` thấp nhưng Kafka consumer lag tăng. Nên kiểm tra ở đâu?

**Đáp án:** Kiểm tra input plugin, consumer group, partition assignment, broker/network và tốc độ consume. Output không nghẽn không có nghĩa Telegraf đang đọc queue kịp.

### Bài 6 — Tracking metrics

Khi Telegraf crash trước khi xác nhận message với broker, điều gì có thể xảy ra?

**Đáp án:** Message chưa được xác nhận có thể được broker gửi lại. Đây là cơ chế giảm mất message, nhưng có thể tạo replay; cần thiết kế point identity và event timestamp ổn định.

### Bài 7 — Buffer disk

Disk buffer đang dùng nhưng `buffer_limit` không phản ánh backlog. Nên theo dõi gì?

**Đáp án:** Theo dõi dung lượng filesystem, kích thước `buffer_directory`, tốc độ tăng/giảm WAL và write throughput. `buffer_limit` không phải capacity của disk strategy.

### Bài 8 — Event time cũ

InfluxDB trả write success nhưng dashboard xuất hiện point có timestamp từ 20 phút trước. Đây có phải write latency không?

**Đáp án:** Chưa chắc. Có thể dữ liệu được gửi muộn nhưng giữ event timestamp gốc. Cần có arrival timestamp riêng để đo delay; timestamp point chỉ cho biết event time.

### Bài 9 — Parser không cấu hình timestamp

Payload chứa timestamp sự kiện nhưng Telegraf parser không đọc trường đó. Timestamp được gán theo thời điểm nào?

**Đáp án:** Telegraf gán thời điểm dữ liệu được đọc. Cần cấu hình parser để dùng đúng timestamp nguồn nếu muốn giữ event time.

### Bài 10 — Aggregator grace

Aggregator có `period = 1m`, `grace = 0s`. Metric đến sau khi cửa sổ đã flush có được cộng vào aggregate cũ không?

**Đáp án:** Không theo cấu hình mặc định này. Đặt grace phù hợp với độ trễ nguồn và giữ raw metric nếu cần đối soát các điểm đến muộn hơn.

### Bài 11 — HTTP 400 và 503

InfluxDB trả `400` do line protocol sai hoặc `503` do service unavailable. Cách xử lý có giống nhau không?

**Đáp án:** Không. `503` là lỗi tạm thời và có thể retry theo `Retry-After`. `400` do payload sai cần sửa dữ liệu/cấu hình; retry nguyên batch không làm payload hợp lệ.

### Bài 12 — InfluxDB 2.x partial write

InfluxDB OSS 2.x trả `422 Unprocessable Entity`. Có thể có point trong batch đã được ghi không?

**Đáp án:** Có. Response body mô tả rejected points; dữ liệu được chấp nhận vẫn được ingest và queryable. Cần đối chiếu partial write thay vì coi toàn bộ batch đã mất.

### Bài 13 — InfluxDB 3 Core partial write

InfluxDB 3 Core trả `400 Bad Request`. Có thể có point hợp lệ đã được ingest không?

**Đáp án:** Có. Core có thể ingest phần hợp lệ và từ chối phần sai; response body cho biết rejected points. Cần phân biệt semantics này với `400` của InfluxDB OSS 2.x.

### Bài 14 — Heartbeat nhưng không có telemetry

Telegraf Controller vẫn nhận heartbeat nhưng InfluxDB không có metric sensor mới. Điều này chứng minh gì?

**Đáp án:** Agent còn gửi heartbeat, nhưng chưa chứng minh input sensor và output telemetry hoạt động. Kiểm tra `internal_gather`, `internal_write`, broker lag và event time.

### Bài 15 — Không có heartbeat

Agent không xuất hiện heartbeat mới, nhưng broker consumer lag và InfluxDB telemetry vẫn tăng. Có thể agent đã chết không?

**Đáp án:** Có thể heartbeat path bị lỗi riêng, hoặc Controller/network có vấn đề. Kiểm tra service status, log, endpoint heartbeat và output telemetry độc lập.

### Câu hỏi tự kiểm tra

1. **`inputs.internal` có từ Telegraf phiên bản nào?** v1.2.0+.
2. **`internal_agent` cho biết gì?** Tổng quan metric gathered/written/dropped/rejected và lỗi gather/write.
3. **`internal_gather` giúp điều tra điều gì?** Input nào chậm, lỗi hoặc timeout.
4. **`internal_write` giúp điều tra điều gì?** Buffer, write error, reject, drop và write time của output.
5. **`metrics_dropped` khác `metrics_rejected` thế nào?** Dropped là bỏ khỏi buffer; rejected là bị service/serializer từ chối.
6. **`metrics_filtered` có luôn là mất dữ liệu không?** Không; có thể là filter có chủ đích hoặc metric được gửi qua output khác.
7. **Mỗi output có buffer riêng không?** Có.
8. **Khi memory buffer đầy, Telegraf làm gì?** Bỏ metric cũ nhất để dành chỗ cho metric mới.
9. **`metric_buffer_limit` tính theo đơn vị gì?** Số metric chưa gửi trên mỗi output.
10. **Disk buffer lưu dữ liệu vào đâu?** Write-ahead log trong `buffer_directory`.
11. **Disk buffer có tự giới hạn dung lượng thư mục không?** Không; cần giám sát filesystem.
12. **Disk buffer được giới thiệu từ Telegraf phiên bản nào?** v1.32.0.
13. **`flush_interval` có nghĩa gì?** Thời gian tối đa giữa các lần flush của output.
14. **Khi batch đầy trước flush interval thì sao?** Output có thể flush sớm.
15. **Tracking metrics giúp gì cho queue input?** Chỉ acknowledge message sau khi metric được chuyển tới output theo semantics plugin.
16. **Mọi input plugin có tracking metrics không?** Không; phải kiểm tra plugin cụ thể.
17. **`max_undelivered_messages` dùng làm gì?** Giới hạn message đọc nhưng chưa được acknowledge.
18. **Tracking metrics có đảm bảo exactly-once không?** Không; message có thể replay khi acknowledgment chưa hoàn tất.
19. **Vì sao event timestamp cần ổn định qua replay?** Để cùng một sự kiện giữ identity theo measurement/tag set/timestamp.
20. **InfluxDB point timestamp thường đại diện cho thời điểm nào?** Event/measurement time của dữ liệu.
21. **Nếu parser không đọc timestamp nguồn, Telegraf dùng thời điểm nào?** Thời điểm dữ liệu được đọc.
22. **InfluxDB có tự thêm arrival timestamp cho mọi point không?** Không có field arrival timestamp phổ quát; cần instrument riêng nếu muốn đo.
23. **`received_at_unix_ns` nên lưu gì?** Thời điểm message được nhận ở producer/broker/ingest layer.
24. **Arrival delay được tính thế nào?** Arrival time trừ event time.
25. **`period` của aggregator là gì?** Kích thước cửa sổ tổng hợp.
26. **`delay` của aggregator là gì?** Thời gian chờ trước khi flush aggregate.
27. **`grace` của aggregator là gì?** Khoảng thời gian bổ sung chấp nhận metric đến trễ.
28. **`grace` mặc định là bao nhiêu?** 0 giây.
29. **InfluxDB OSS 2.x dùng status nào cho partial write?** `422 Unprocessable Entity`.
30. **InfluxDB 3 Core có thể trả `400` khi partial write không?** Có; đọc response body để xác định phần được ingest và phần bị từ chối.
31. **`503` thường biểu thị điều gì?** Server tạm thời không nhận write; kiểm tra `Retry-After`.
32. **InfluxDB 3.12 có thể trả `429` trong tình huống nào?** WAL buffer đạt giới hạn và write tạm thời bị từ chối.
33. **Vì sao không trừ gathered và written để kết luận mất metric?** Multiple outputs, filters, processors, aggregators và reset counter làm hai số không tương đương.
34. **Telegraf heartbeat output có từ phiên bản nào?** v1.37.0+.
35. **CEL status evaluation trong heartbeat cần phiên bản nào?** Telegraf v1.38.2+.
36. **Heartbeat có chứng minh InfluxDB output khỏe không?** Không; cần theo dõi riêng output và write path.
37. **Vì sao phải giám sát broker lag ngoài internal_write?** Buffer output không phản ánh queue depth ở broker.
38. **Khi buffer giảm sau outage, cần kiểm tra gì?** Throughput drain, rejected points, duplicate/replay và event lateness.
39. **Tăng buffer có chữa destination chậm không?** Không; chỉ tăng thời gian chịu outage.
40. **Chỉ số nào phù hợp để đo độ trễ đầu-cuối?** Arrival delay phân vị giữa timestamp nhận và event timestamp, theo nguồn.

## 15. Tài liệu tham khảo chính thức

- [Telegraf — Monitor Telegraf](https://docs.influxdata.com/telegraf/v1/administer/monitor/).
- [Telegraf — Internal input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/).
- [Telegraf — Data pipeline, buffering and delivery](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/).
- [Telegraf — Output plugins and write failures](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/).
- [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/).
- [Telegraf — Metrics and tracking metrics](https://docs.influxdata.com/telegraf/v1/concepts/metrics/).
- [Telegraf — Parse incoming data and timestamps](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/).
- [Telegraf — Heartbeat output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/heartbeat/).
- [Telegraf Controller — Set agent statuses](https://docs.influxdata.com/telegraf/controller/agents/status/).
- [Telegraf Controller — Monitor agents](https://docs.influxdata.com/telegraf/controller/agents/monitor/).
- [InfluxDB OSS 2.x — Troubleshoot write responses](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
- [InfluxDB 3 Core — Troubleshoot write responses and rejected points](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
- [InfluxDB 3 Core — Line protocol timestamp](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/).
 - [InfluxDB 3 Core — WAL buffer and write configuration](https://docs.influxdata.com/influxdb3/core/reference/config-options/).

**Ghi nhớ:** Theo dõi riêng input, output buffer, broker queue và arrival delay. `metrics_dropped`, `metrics_rejected` và `metrics_filtered` là ba trạng thái khác nhau. Memory buffer đầy sẽ drop metric cũ; disk buffer giữ WAL nhưng cần giám sát dung lượng đĩa. Queue tracking giảm nguy cơ mất message nhưng không đảm bảo exactly-once. Giữ event timestamp gốc và instrument arrival timestamp riêng để đo dữ liệu đến trễ. Luôn đọc HTTP response theo đúng phiên bản InfluxDB trước khi quyết định retry hay sửa payload.
