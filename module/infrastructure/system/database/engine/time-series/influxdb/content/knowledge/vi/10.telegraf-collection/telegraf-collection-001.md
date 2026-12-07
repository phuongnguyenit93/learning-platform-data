# Vai trò input, processor, aggregator và output trong luồng thu thập

> **Chương:** Thu thập với Telegraf. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giải thích cách bốn nhóm plugin phối hợp trong pipeline Telegraf: **input** thu nhận và phân tích dữ liệu nguồn; **processor** biến đổi từng metric; **aggregator** gom nhiều metric theo cửa sổ thời gian; **output** lọc, tuần tự hóa và gửi dữ liệu tới đích. Trọng tâm là hiểu thứ tự chạy, cách dữ liệu đi qua các bước, cấu hình ví dụ cho metrics/cảm biến/sự kiện và kiểm chứng kết quả trước khi đưa vào InfluxDB.

## 1. Mục tiêu và phạm vi

Telegraf không chỉ là một chương trình đọc CPU rồi gửi tới InfluxDB. Nó là một agent có pipeline plugin, trong đó nhiều nguồn dữ liệu có thể đi qua cùng các bước xử lý, tạo ra cả dữ liệu thô và dữ liệu tổng hợp, sau đó được phân phối tới một hoặc nhiều đích.

Sau bài này, người học có thể:

1. Mô tả đúng đường đi của metric qua **input → processor → aggregator → processor pass thứ hai → output buffer → output**.
2. Phân biệt input kiểu polling và service/listener, vai trò parser, timestamp, filter và lỗi thu thập.
3. Chọn processor cho thao tác trên từng metric như đổi tên, chuyển kiểu, thêm tag, chuẩn hóa giá trị; biết điều khiển thứ tự và tránh xử lý hai lần.
4. Chọn aggregator khi phép tính cần nhiều metric trong một cửa sổ; hiểu period, delay, grace, grouping và drop_original.
5. Cấu hình output để gửi đúng subset metric, serializer, batch, flush và buffer; phân biệt lỗi input, lỗi xử lý, lỗi aggregation và lỗi ghi.
6. Thực hành một pipeline CPU/cảm biến nhỏ, quan sát dữ liệu trước/sau từng tầng và xác nhận dữ liệu tới InfluxDB.

**Phạm vi bài:** tập trung vào trách nhiệm và cách phối hợp bốn nhóm plugin. Việc lựa chọn giữa HTTP API, CLI, SDK và Telegraf là chủ đề riêng; bài này không đi sâu vào lựa chọn transport nói chung. Thiết kế schema, retention, alerting và query lịch sử cũng chỉ được nhắc khi ảnh hưởng trực tiếp đến pipeline.

## 2. Bản đồ pipeline: một luồng, bốn vai trò

~~~mermaid
flowchart TD
  A["Input plugins<br/>Thu nhận + parse"] --> B["Processor pass 1<br/>Biến đổi từng metric"]
  B --> C["Aggregator plugins<br/>Gom theo cửa sổ thời gian"]
  C --> D{"Metric nào đi tiếp?"}
  D -->|"Metric gốc"| G["Output filters"]
  D -->|"Metric aggregate"| E["Processor pass 2"]
  E --> G
  G --> H["Output buffer riêng từng output"]
  H --> I["Output plugins<br/>Serialize + write"]
  I --> J["InfluxDB / file / destination khác"]
  J --> K["Response, retry, log và kiểm chứng"]
~~~

Telegraf áp dụng một chuỗi cố định cho các plugin đã bật:

1. Mỗi **input** thu metric và đưa metric hợp lệ vào pipeline.
2. **Processor pass 1** biến đổi metric theo cấu hình và filter.
3. **Aggregator** nhận metric phù hợp, giữ trong cửa sổ và phát metric tổng hợp khi cửa sổ kết thúc.
4. Mặc định, **chỉ metric aggregate** đi qua processor pass 2; metric gốc tiếp tục tới output sau pass đầu tiên.
5. Mỗi **output** áp filter riêng, buffer riêng, serialize và gửi batch đến đích.

Processor và aggregator đều là tùy chọn. Nếu không cấu hình hai loại này, metric từ input chuyển thẳng tới output buffer. Một Telegraf process có thể có nhiều input, nhiều processor, nhiều aggregator và nhiều output; dữ liệu từ các input đi qua cùng các stage chung, rồi fan-out tới output nào có filter phù hợp.

**Câu hỏi cần tự đặt ở từng tầng:** metric nào được tạo ra? Nó thay đổi gì? Có phải chờ dữ liệu khác mới tính được không? Đích nào cần nhận bản gốc hay bản tổng hợp? Có thể chứng minh điểm cuối cùng đã được ghi không?

## 3. Telegraf metric: đơn vị dữ liệu đi qua pipeline

Telegraf chuyển dữ liệu nguồn thành một **metric** có các thành phần chính:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Measurement name | Nhóm metric | cpu, temperature, mqtt_consumer |
| Tags | Nhãn string dùng định danh/nhóm | host=app-01, site=hn-01, sensor=th-07 |
| Fields | Giá trị đo | usage_idle=94.8, temperature_c=26.7, healthy=true |
| Timestamp | Thời điểm gắn với metric | Unix timestamp của phép đo hoặc thời điểm thu thập |

Một metric line protocol minh họa:

~~~text
temperature,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800000000000
~~~

Timestamp trong ví dụ là nanosecond và chỉ minh họa cấu trúc; khi thực hành phải dùng timestamp gần hiện tại, đúng precision. Các plugin có thể giữ nguyên timestamp do input tạo, làm tròn theo precision, hoặc thay bằng collection start/end tùy cấu hình.

Processor và aggregator không xử lý một JSON thô theo cách tùy ý: chúng thao tác trên **metric đã được parser tạo ra**. Vì vậy khi một field biến mất, kiểu dữ liệu sai hoặc tag không xuất hiện, cần xác định lỗi nằm ở parser/input, processor filter hay output filter.

### 3.1. Metric có thể được tạo từ nhiều kiểu nguồn

- **Polling source:** Telegraf gọi hệ điều hành, API hoặc dịch vụ theo interval rồi tạo metric.
- **Service source:** plugin lắng nghe MQTT, socket, HTTP hoặc message queue và phát metric khi dữ liệu tới.
- **Raw payload source:** plugin đọc file/message/HTTP response rồi dùng data_format parser để chuyển payload thành metric.
- **Synthetic/derived source:** processor hoặc aggregator tạo metric mới từ metric trước đó.

Một output có thể nhận cả metric gốc và metric dẫn xuất. Hãy đặt tên/filter rõ để dashboard biết cpu là raw hay cpu_1m là summary.

## 4. Input plugins: thu nhận và parse

### 4.1. Trách nhiệm của input

Input là **cửa vào** của pipeline. Nó quyết định:

- Đọc nguồn nào: CPU, memory, disk, database, MQTT, HTTP, SNMP, file hoặc queue.
- Thu theo lịch hay nhận dữ liệu khi nó đến.
- Chuyển dữ liệu nguồn thành measurement, tags, fields và timestamp như thế nào.
- Loại metric nào được đưa vào pipeline thông qua metric filters.

Input không có trách nhiệm ghi vào InfluxDB; đó là nhiệm vụ của output. Input cũng không nên tự gom các mẫu theo thời gian nếu yêu cầu đó thuộc aggregator.

### 4.2. Polling input và service input

| Loại input | Cách hoạt động | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Polling** | Telegraf gọi plugin theo agent interval hoặc interval riêng | inputs.cpu, inputs.mem, inputs.disk | Lịch lấy mẫu, collection jitter, timeout và lỗi khi nguồn không phản hồi |
| **Service/listener** | Plugin nhận dữ liệu khi sự kiện tới, không chờ interval thu thập | inputs.mqtt_consumer, inputs.http_listener_v2, inputs.socket_listener | Backlog, QoS/ack, tốc độ producer, timestamp event và mất kết nối |

Với polling, interval = "10s" nghĩa là cố gắng lấy metric mỗi 10 giây. Nó không đảm bảo mọi nguồn phản hồi đúng 10 giây hoặc timestamp trùng chính xác; cần xét thời gian gọi, jitter, plugin-specific interval và đồng hồ máy.

Với service input, metric được phát khi có message. Không nên ép timestamp về cùng một mốc quá thô nếu nhiều event xảy ra trong khoảng đó; các metric cùng identity và timestamp có thể bị hợp nhất khi ghi vào InfluxDB.

### 4.3. Ví dụ polling: CPU và memory

~~~toml
[agent]
  interval = "10s"
  round_interval = true

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[inputs.mem]]
~~~

Hai input cùng chạy trong một agent. CPU có thể tạo measurement cpu với tag như cpu=cpu-total, field như usage_idle, usage_user; memory tạo measurement mem với các field như used_percent. Cấu trúc field thực tế phụ thuộc plugin và hệ điều hành, cần kiểm tra bằng output test của đúng phiên bản Telegraf.

### 4.4. Ví dụ service input: nhận message MQTT

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt.example:1883"]
  topics = ["factory/+/temperature"]
  qos = 1
  client_id = "telegraf-factory"
  data_format = "json"
~~~

Ví dụ chỉ minh họa cách một service input lắng nghe topic và dùng parser JSON; payload JSON cụ thể cần được ánh xạ đúng field/tag bằng cấu hình data format phù hợp. Không giả định mọi JSON tự động trở thành measurement có tag sensor như mong muốn. Cần kiểm tra message có timestamp, key số có được parse thành số, và topic có thể cung cấp nhãn nguồn nào.

### 4.5. Parser, timestamp và filter ở input

Với plugin đọc dữ liệu thô, data_format chọn parser. Parser xác định cách map payload vào metric; một cấu hình sai có thể biến số thành string, bỏ field hoặc tạo measurement không như kỳ vọng.

Các tùy chọn input thường cần chú ý:

- interval: chu kỳ polling của input; mặc định theo [agent] interval.
- precision: làm tròn timestamp của input theo khoảng thời gian cấu hình.
- time_source: metric giữ timestamp của metric, collection_start hoặc collection_end gắn thời điểm bắt đầu/kết thúc thu thập. Không dùng cho service inputs.
- collection_jitter và collection_offset: phân tán hoặc dịch lịch polling để tránh nhiều agent dồn request cùng lúc.
- Metric filters như namepass, namedrop, tagpass, tagdrop: chọn metric được đi vào pipeline.

**Ví dụ rủi ro:** nếu service input có nhiều event trong cùng giây nhưng đặt precision 1 giây, timestamp có thể bị làm tròn về cùng mốc; nếu measurement/tag set cũng giống nhau, khi ghi có thể xảy ra hợp nhất điểm. Không làm tròn timestamp service input khi chưa hiểu hậu quả.

### 4.6. Input filters: bỏ metric trước khi xử lý

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  namepass = ["cpu"]
  fieldinclude = ["usage_idle", "usage_user", "usage_system"]
~~~

Input filters chạy sau khi plugin thu thập. Metric không qua filter sẽ không đi vào các processor/aggregator/output sau đó. Đây là cách giảm dữ liệu ngay đầu pipeline, nhưng nếu filter nhầm field hoặc measurement, dữ liệu đã bị loại trước khi output có cơ hội ghi.

**Khi input không có metric:** kiểm tra plugin có khởi tạo được không, endpoint/credential nguồn, topic subscription, parser, interval, log và filter. Chưa cần điều tra InfluxDB output nếu metric chưa xuất hiện ở input stage.

## 5. Processor plugins: biến đổi từng metric

### 5.1. Trách nhiệm của processor

Processor thực hiện thao tác **ngay trên metric đang đi qua** và phát metric đã biến đổi. Nó phù hợp với công việc không cần chờ nhiều mẫu trong một cửa sổ:

- Chuẩn hóa tên measurement, tag và field.
- Chuyển kiểu số/string/boolean khi nguồn trả sai định dạng.
- Thêm tags môi trường, site, region hoặc nguồn.
- Ánh xạ trạng thái văn bản sang mã.
- Tính toán hoặc biến đổi giá trị trên một metric.
- Lọc metric theo tên, tag hoặc field.

Processor không phải aggregator: nó không tự giữ các mẫu trong một khoảng thời gian để tính mean/max theo cửa sổ.

### 5.2. Đổi tên và chuẩn hóa metadata

Ví dụ nguồn gửi tag hostname, fields lower và upper; contract muốn tag host, fields min và max:

~~~toml
[[processors.rename]]
  [[processors.rename.replace]]
    tag = "hostname"
    dest = "host"

  [[processors.rename.replace]]
    field = "lower"
    dest = "min"

  [[processors.rename.replace]]
    field = "upper"
    dest = "max"
~~~

Thêm tag cố định cho tất cả metric phù hợp:

~~~toml
[[processors.override]]
  [processors.override.tags]
    environment = "production"
    region = "ap-southeast-1"
~~~

Tag thêm vào sẽ ảnh hưởng đến series/cardinality ở đích. Chỉ thêm giá trị có ích cho lọc/nhóm; không thêm request ID hoặc timestamp duy nhất thành tag cho metrics có tốc độ cao.

### 5.3. Chuyển kiểu và ánh xạ giá trị

Nguồn có thể gửi số dưới dạng string. Dùng converter khi schema contract yêu cầu số:

~~~toml
[[processors.converter]]
  [processors.converter.fields]
    float = ["temperature_c"]
    integer = ["retry_count"]
~~~

Nếu field status có giá trị green/amber/red, enum processor có thể tạo mã số:

~~~toml
[[processors.enum]]
  [[processors.enum.mapping]]
    fields = ["status"]
    dest = "status_code"
    [processors.enum.mapping.value_mappings]
      green = 1
      amber = 2
      red = 3
~~~

Giữ field status gốc nếu cần đọc hiểu; field status_code hữu ích khi cần so sánh hoặc cảnh báo bằng số. Xác minh kiểu output và hành vi khi gặp giá trị không nằm trong mapping.

### 5.4. Biến đổi có điều kiện và custom logic

Processor có thể dùng metric filters để chỉ áp dụng lên nhóm phù hợp. Ví dụ dùng regex processor để chuẩn hóa tag response code thành nhóm 2xx/4xx, làm số lượng giá trị tag hữu hạn hơn:

~~~toml
[[processors.regex]]
  namepass = ["nginx_requests"]

  [[processors.regex.tags]]
    key = "resp_code"
    pattern = "^2\\d\\d$"
    replacement = "2xx"
~~~

Đoạn cấu hình minh họa cho nhánh 2xx; nếu muốn map 4xx/5xx thì cần mapping tương ứng hoặc processor khác. Với logic không có plugin phù hợp, có thể dùng processors.starlark để viết phép biến đổi nhỏ; custom script phải kiểm tra field có tồn tại, đúng kiểu và xử lý được dữ liệu bất thường.

### 5.5. Thứ tự processor và filter

Nhiều processor được thực thi theo thứ tự xuất hiện trong config; có thể đặt order để điều khiển thứ tự rõ ràng. Nếu thứ tự quan trọng, hãy đặt order cho **tất cả** processor trong nhóm.

Ví dụ: đổi tên hostname thành host trước, sau đó chuẩn hóa khoảng trắng trong host:

~~~toml
[[processors.rename]]
  order = 1
  [[processors.rename.replace]]
    tag = "hostname"
    dest = "host"

[[processors.strings]]
  order = 2
  [[processors.strings.trim]]
    tag = "host"
~~~

Processor filters quyết định metric nào được biến đổi; metric không khớp filter đi tiếp **nguyên trạng**, không bị loại khỏi pipeline. Phân biệt điều này với filter của input/output, nơi metric không khớp có thể bị loại khỏi đầu vào hoặc không được gửi tới output đó.

## 6. Aggregator plugins: gom metric theo cửa sổ

### 6.1. Khi nào cần aggregator?

Aggregator phù hợp khi kết quả phụ thuộc vào **nhiều metric quan sát trong một khoảng thời gian**. Ví dụ:

- Tính min/max/mean CPU trong mỗi phút.
- Tính quantile p50/p95/p99 của latency trong 30 giây.
- Tạo histogram số request theo các khoảng latency.
- Giữ giá trị cuối cùng của mỗi chuỗi trong một cửa sổ.
- Ghép các metric có cùng measurement, tag set và timestamp thành một metric nhiều field.

Khác với processor, aggregator cần lưu metric trong bộ nhớ theo cửa sổ trước khi phát kết quả. Nó không thay thế query aggregation trong InfluxDB; aggregator thực hiện **tiền xử lý ngay tại agent**, còn query phía InfluxDB vẫn có thể aggregate theo nhu cầu dashboard.

### 6.2. Period, delay và grace

| Tùy chọn | Ý nghĩa | Ví dụ và hệ quả |
| --- | --- | --- |
| **period** | Độ dài cửa sổ aggregate | 1m gom metric trong một phút |
| **delay** | Thời gian chờ trước khi flush cửa sổ để các input cùng chu kỳ kịp gửi metric | 2s cho nguồn poll mất vài giây mới hoàn tất |
| **grace** | Thời gian chấp nhận metric đến muộn vào kỳ aggregate kế tiếp | 5s có thể giữ lại một khoảng cho metric trễ; không phải cơ chế backfill vô hạn |
| **drop_original** | Có bỏ metric gốc sau khi aggregate không | false giữ cả raw và aggregate; true chỉ phát aggregate |

Theo cấu hình mặc định hiện được tài liệu hóa, period là 30s, delay là 100ms, grace là 0s và drop_original là false. Đối với hệ thống thật, đặt rõ giá trị thay vì dựa vào mặc định, vì plugin/phiên bản có thể thay đổi và chu kỳ nguồn khác nhau.

Aggregator chỉ gom metric có timestamp nằm trong kỳ hiện tại; metric cũ hơn khoảng period không được đưa vào cửa sổ đang mở. Delay cho các input có cùng interval thời gian kịp phát metric; grace dành cho metric đến trễ trong phạm vi thời gian được cấu hình. Nếu nguồn có late arrival lớn, cần cân nhắc queue/backfill hoặc xử lý tại tầng lưu trữ thay vì kéo grace dài không giới hạn.

### 6.3. Grouping và taginclude

Mặc định, aggregator tạo kết quả theo từng tổ hợp **measurement + field + tag set** mà nó nhận. Nếu CPU có tags host và cpu, mỗi host/cpu có chuỗi aggregate riêng. Dùng taginclude để chỉ giữ các tag cần thiết cho phân nhóm:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  taginclude = ["host"]
  stats = ["min", "max", "mean"]
~~~

Nếu loại bỏ tag sensor khỏi grouping, nhiều sensor có thể bị gộp thành một nhóm; điều này chỉ đúng khi mục tiêu là thống kê chung. Đừng xóa nhãn phân biệt nguồn nếu người dùng cần dashboard theo từng thiết bị.

### 6.4. Basic statistics: min, max, mean

Ví dụ tổng hợp CPU mỗi phút:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  delay = "2s"
  grace = "5s"
  namepass = ["cpu"]
  name_override = "cpu_1m"
  stats = ["min", "max", "mean"]
  drop_original = false
~~~

Nếu input gửi field usage_idle, aggregator có thể tạo các field như usage_idle_min, usage_idle_max và usage_idle_mean. Vì drop_original=false, metric cpu thô vẫn đi tới output; metric tổng hợp có tên cpu_1m cũng được phát. Để chỉ lưu summary, đặt drop_original=true; khi đó dữ liệu 10 giây gốc không đi tới output qua nhánh đó.

### 6.5. Quantile và histogram

Đối với latency, mean không phản ánh tốt phần đuôi. Quantile aggregator có thể tạo các giá trị p50/p95/p99:

~~~toml
[[aggregators.quantile]]
  period = "1m"
  namepass = ["http_response"]
  quantiles = [0.50, 0.95, 0.99]
  drop_original = false
~~~

Thuật toán t-digest mặc định ước lượng quantile hiệu quả cho nhiều mẫu; thuật toán exact như R7/R8 có thể chính xác hơn trên tập nhỏ nhưng dùng nhiều bộ nhớ hơn. Khi cần so sánh kết quả với hệ thống khác, phải ghi rõ thuật toán và cách đặt cửa sổ.

Histogram aggregator đếm giá trị vào bucket:

~~~toml
[[aggregators.histogram]]
  period = "1m"
  namepass = ["http_response"]
  [[aggregators.histogram.config]]
    buckets = [0.0, 10.0, 50.0, 100.0]
    measurement_name = "http_response"
    fields = ["latency_ms"]
~~~

Histogram hữu ích khi muốn biết phân bố độ trễ; cần xác định bucket phù hợp với đơn vị và SLO. Đừng lấy histogram bucket counts rồi cộng dồn lại như thể đó là các mẫu raw độc lập nếu chưa hiểu semantics cumulative histogram.

### 6.6. Final và merge

**Final aggregator** phát giá trị cuối của một chuỗi trong mỗi period hoặc khi chuỗi ngừng phát tùy output strategy:

~~~toml
[[aggregators.final]]
  period = "1m"
  output_strategy = "periodic"
  keep_original_field_names = true
  namepass = ["job_status"]
  drop_original = true
~~~

Phù hợp cho downsample trạng thái cuối của batch job, nhưng không thay thế event log: các trạng thái trung gian có thể bị bỏ khi chỉ giữ final.

**Merge aggregator** ghép các metric có cùng measurement, tag set và timestamp thành một metric có nhiều field:

~~~toml
[[aggregators.merge]]
  round_timestamp_to = "1s"
  namepass = ["cpu"]
  drop_original = true
~~~

Ví dụ trước merge:

~~~text
cpu,host=node1 usage_time=42 1709572232000000000
cpu,host=node1 idle_time=42 1709572232000000000
~~~

Sau merge:

~~~text
cpu,host=node1 usage_time=42,idle_time=42 1709572232000000000
~~~

Rounding timestamp có thể ghép metric đến lệch nhau trong khoảng nhỏ, nhưng cũng có thể làm gộp các lần đo thực sự khác nhau. Chỉ dùng khi timestamp được định nghĩa tương thích và phép ghép có ý nghĩa.

## 7. Thứ tự processor quanh aggregator: lỗi khó nhận ra

Khi có ít nhất một aggregator, pipeline Telegraf mặc định tạo **processor stage trước và sau aggregator**:

1. Processor pass 1 chạy trên metric gốc.
2. Aggregator nhận metric đã được processor biến đổi và tạo metric tổng hợp.
3. Metric aggregate đi qua processor pass 2.
4. Metric gốc đã qua pass 1 tiếp tục tới output, không chạy processor lần nữa.

Điều này hữu ích nếu muốn đổi tên field aggregate sau khi tính; nhưng có thể tạo lỗi nếu processor không idempotent.

### 7.1. Ví dụ scale hai lần

Giả sử processor nhân field với 10, input là 5:

| Bước | Giá trị |
| --- | ---: |
| Input | 5 |
| Processor pass 1 | 50 |
| Aggregator mean của cửa sổ | 50 |
| Processor pass 2 (cùng scale) | 500 |

Raw metric đi tới output có giá trị 50; aggregate metric lại thành 500. Đây là lỗi khó phát hiện vì raw vẫn trông đúng, chỉ summary bị sai.

### 7.2. Chọn rõ phía processor cần chạy

Trong agent config, có hai tùy chọn:

~~~toml
[agent]
  skip_processors_before_aggregators = false
  skip_processors_after_aggregators = true
~~~

Ví dụ trên cho processor chạy **chỉ trước aggregator**, phù hợp khi cần chuẩn hóa dữ liệu raw rồi mới tính summary, và không muốn biến đổi aggregate lần nữa.

Nếu muốn processor chỉ chạy sau aggregator, đặt skip_processors_before_aggregators = true. Nếu muốn cả hai pass, đặt skip_processors_after_aggregators = false và bảo đảm processor có thể chạy lặp mà không làm sai kết quả.

Tài liệu Telegraf hiện ghi default của skip_processors_after_aggregators được lên kế hoạch chuyển thành true từ 1.40; để tránh khác biệt giữa phiên bản, **khai báo rõ hai tùy chọn theo ý định**, không dựa vào default.

Một lựa chọn khác là đặt metric filters để aggregate bypass processor không phù hợp, hoặc đổi tên aggregate bằng name_override rồi dùng namedrop/namepass để kiểm soát. Custom Starlark processor nên idempotent nếu có thể chạy trên cả raw và aggregate.

## 8. Output plugins: lọc, buffer, serialize và ghi

### 8.1. Trách nhiệm của output

Output là **cửa ra** của pipeline. Mỗi output:

- Nhận metric từ các stage trước và áp metric filters riêng.
- Chuyển metric sang định dạng mà đích hiểu, thường qua serializer.
- Gom metric thành batch theo kích thước và flush interval.
- Gửi tới InfluxDB, file, message queue hoặc dịch vụ khác.
- Giữ buffer riêng và retry khi write thất bại theo cơ chế của Telegraf/plugin.

Một Telegraf process có thể có nhiều output. Ví dụ một output ghi raw vào bucket iot_raw, output khác ghi aggregate vào bucket iot_5m, và output file ghi bản debug. Output filters quyết định mỗi đích nhận subset nào; không cần chạy hai Telegraf process chỉ để phân luồng các metric khác nhau nếu một pipeline có thể đáp ứng.

### 8.2. Ví dụ output cho InfluxDB OSS 2.x

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "iot_raw"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "10s"
~~~

Output này gửi metric phù hợp tới bucket iot_raw. Token chỉ nên có quyền ghi bucket cần thiết; nếu cần output khác vào bucket summary, tạo một instance output riêng với filter và bucket riêng.

### 8.3. Ví dụ output cho InfluxDB 3 Core

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  database = "iot_raw"
  metric_batch_size = 10000
  metric_buffer_limit = 100000
  flush_interval = "10s"
~~~

Đây là output native v3; phiên bản Telegraf/plugin phải hỗ trợ. InfluxDB 1.x thường dùng outputs.influxdb với database; OSS 2.x dùng outputs.influxdb_v2 với organization/bucket; 3 Core dùng outputs.influxdb_v3 với database hoặc output compatibility phù hợp. Cấu hình output cần khớp đích thực tế, không chỉ đổi URL.

### 8.4. Hai output để tách raw và aggregate

Giả sử aggregator đổi tên summary thành cpu_1m và giữ metric gốc cpu. Hai output có thể dùng filters riêng:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "ops_raw"
  namepass = ["cpu", "mem"]

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "ops_1m"
  namepass = ["cpu_1m", "mem_1m"]
~~~

Mỗi output nhận tập metric khác nhau. Nếu aggregator giữ tên measurement gốc, phải phân biệt raw/aggregate bằng name_override, tag hoặc filter phù hợp; nếu không, cùng một measurement có thể đi nhầm bucket.

### 8.5. Batch, flush và buffer

Các tùy chọn output quan trọng:

| Tùy chọn | Ý nghĩa | Tác động |
| --- | --- | --- |
| metric_batch_size | Số metric tối đa mỗi lần write | Quá nhỏ tăng overhead; quá lớn tăng bộ nhớ và nguy cơ request nặng |
| flush_interval | Khoảng tối đa giữa các lần flush | Ngắn giảm độ trễ nhưng tăng số request |
| flush_jitter | Phân tán thời điểm flush | Tránh nhiều agent đồng loạt đẩy tải |
| metric_buffer_limit | Số metric chưa gửi tối đa trong buffer của output | Giới hạn khả năng chịu outage |
| data_format | Serializer cho output hỗ trợ serialization | Phải đúng định dạng đích |

Mỗi output có **buffer riêng**. Khi destination unreachable, metric tích lũy tới metric_buffer_limit rồi Telegraf retry ở lần flush tiếp theo.

Với buffer_strategy = "memory" (mặc định), buffer chỉ ở RAM; khi đầy, Telegraf loại metric cũ nhất để nhường chỗ metric mới, và dữ liệu trong buffer mất nếu agent dừng. Với buffer_strategy = "disk", mỗi output ghi buffer ra WAL trong buffer_directory và xóa entry sau khi write thành công; theo tài liệu hiện hành, dung lượng file buffer không bị Telegraf giới hạn tự động, nên phải giám sát ổ đĩa.

~~~toml
[agent]
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "10s"
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
~~~

Đường dẫn buffer_directory cần tồn tại và Telegraf có quyền ghi. Chọn disk buffer khi cần chịu restart/outage tốt hơn, nhưng vẫn phải quản trị dung lượng, permission và backup/cleanup phù hợp; nó không tự tạo cam kết exactly-once cho nghiệp vụ.

### 8.6. Output filters và serializer

Output filters chạy trước khi gửi. Các output khác nhau có thể dùng namepass/namedrop/tagpass/fieldinclude riêng. Một metric bị filter khỏi output A vẫn có thể được output B nhận nếu nó khớp filter của B.

Với output hỗ trợ serializer, data_format xác định định dạng dữ liệu gửi đi, ví dụ line protocol, JSON hoặc CSV tùy plugin. Cần kiểm tra:

- Field số/boolean/string có được serialize đúng kiểu không?
- Timestamp có giữ đúng precision không?
- Tags có được escape đúng và còn đầy đủ không?
- Metric name/field name sau aggregator có đúng schema đích không?

## 9. Cấu hình tổng hợp: input → processor → aggregator → output

Ví dụ sau thu CPU, thêm tag môi trường, đổi field, tính thống kê một phút và ghi cả raw lẫn summary vào hai bucket **InfluxDB OSS 2.x**. Chạy trên Telegraf có plugin tương ứng và các bucket/token đã tạo.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  skip_processors_before_aggregators = false
  skip_processors_after_aggregators = true

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[processors.override]]
  [processors.override.tags]
    environment = "production"

[[processors.rename]]
  order = 2
  [[processors.rename.replace]]
    field = "usage_idle"
    dest = "idle_pct"

[[aggregators.basicstats]]
  period = "1m"
  delay = "2s"
  grace = "5s"
  namepass = ["cpu"]
  name_override = "cpu_1m"
  taginclude = ["host", "cpu", "environment"]
  stats = ["min", "max", "mean"]
  drop_original = false

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "ops_raw"
  namepass = ["cpu"]

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "ops_1m"
  namepass = ["cpu_1m"]
~~~

### 9.1. Đọc cấu hình theo luồng

1. Input CPU thu metric theo 10 giây.
2. Processor override thêm tag environment=production.
3. Processor rename đổi usage_idle thành idle_pct.
4. Aggregator basicstats gom metric cpu theo cửa sổ một phút, tạo min/max/mean và đổi tên measurement thành cpu_1m.
5. drop_original=false giữ raw cpu để output raw nhận, đồng thời summary cpu_1m tới output summary.
6. skip_processors_after_aggregators=true bảo đảm aggregate không bị processor đổi tên field thêm lần nữa.
7. Hai output filters tách measurement và ghi vào hai bucket riêng.

Trong thực tế, measurement CPU có thể gồm nhiều field ngoài usage_idle; ví dụ cấu hình này chỉ đổi field usage_idle, các field khác giữ nguyên. Aggregator có thể tạo thống kê cho các field số mà plugin nhận và phù hợp với cấu hình; hãy kiểm tra kết quả thực tế trước khi coi đây là contract hoàn chỉnh.

### 9.2. Nếu chỉ muốn lưu summary

Đặt:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  stats = ["min", "max", "mean"]
  drop_original = true
~~~

Khi đó metric raw bị aggregator loại khỏi pipeline; chỉ aggregate đi tới output. Hãy chắc chắn không còn output khác cần raw. Nếu vẫn cần dữ liệu raw cho điều tra sự cố, giữ drop_original=false và route raw tới bucket có retention phù hợp.

## 10. Metric filters ở bốn loại plugin: cùng cú pháp, khác vị trí

Telegraf cho phép nhiều loại plugin sử dụng metric filters, nhưng ý nghĩa của filter phụ thuộc vị trí:

| Plugin | Filter chạy lúc nào? | Metric không khớp sẽ ra sao? |
| --- | --- | --- |
| **Input** | Sau khi input thu thập/parse | Không đi vào pipeline |
| **Processor** | Trước khi metric vào processor | Bypass processor, tiếp tục nguyên trạng |
| **Aggregator** | Trước khi metric vào aggregator | Không được aggregate bởi plugin đó, nhưng tiếp tục pipeline |
| **Output** | Trước khi output gửi metric | Không được gửi tới output đó; có thể vẫn tới output khác |

Các filter thường dùng:

- **namepass/namedrop:** chọn hoặc loại measurement theo tên.
- **tagpass/tagdrop:** chọn hoặc loại theo tag key/value.
- **fieldinclude/fieldexclude:** chỉ giữ hoặc loại field nhất định.
- **taginclude/tagexclude:** giữ hoặc loại tag trong metric; với aggregator, taginclude còn ảnh hưởng cách tạo nhóm aggregate.

Ví dụ một processor chỉ chuẩn hóa metric temperature, còn metric cpu đi tiếp không đổi:

~~~toml
[[processors.converter]]
  namepass = ["temperature"]
  [processors.converter.fields]
    float = ["value"]
~~~

Ví dụ một output chỉ nhận summary:

~~~toml
[[outputs.file]]
  files = ["./summary.lp"]
  data_format = "influx"
  namepass = ["cpu_1m", "mem_1m"]
~~~

Không nhầm **bypass processor** với **drop metric**. Nếu một metric không qua processor, nó vẫn có thể được output ghi; nếu không qua input filter hoặc output filter, nó có thể bị loại khỏi nhánh đó hoàn toàn.

## 11. Lab: quan sát metric trước và sau từng tầng

Mục tiêu là dùng một nguồn CPU đơn giản để chứng minh vai trò bốn plugin. Lab chỉ ghi ra file cục bộ; sau khi hiểu pipeline, có thể thay output file bằng InfluxDB trong môi trường thử.

### Bước 1. Tạo cấu hình lab

Lưu cấu hình dưới tên **telegraf-pipeline-lab.conf**. Đây là một file cấu hình độc lập, chỉ có một bảng [agent]:

~~~toml
[agent]
  interval = "5s"
  round_interval = true
  flush_interval = "5s"
  metric_batch_size = 100
  metric_buffer_limit = 1000
  skip_processors_before_aggregators = false
  skip_processors_after_aggregators = true

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[processors.override]]
  [processors.override.tags]
    lab = "pipeline"

[[processors.rename]]
  order = 2
  [[processors.rename.replace]]
    field = "usage_idle"
    dest = "idle_pct"

[[aggregators.basicstats]]
  period = "15s"
  delay = "1s"
  grace = "2s"
  namepass = ["cpu"]
  name_override = "cpu_15s"
  stats = ["min", "max", "mean"]
  drop_original = false

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  namepass = ["cpu", "cpu_15s"]
~~~

Trước khi chạy, kiểm tra Telegraf có cài plugin CPU, basicstats aggregator và file output tương ứng. Cấu hình có thể cần quyền đọc thống kê CPU theo nền tảng. Output stdout giúp xem line protocol và không cần token/database.

### Bước 2. Kiểm tra input

~~~bash
telegraf --config telegraf-pipeline-lab.conf --test
~~~

Quan sát metric cpu có tag/field gì, timestamp ra sao. Nếu field usage_idle không xuất hiện trên nền tảng hiện tại, sửa tên field trong processor theo metric thật. Chế độ test hữu ích để xem input và dữ liệu đầu vào; nó không thay thế bài thử một cửa sổ aggregator hoàn chỉnh.

### Bước 3. Chạy pipeline đủ lâu

~~~bash
telegraf --config telegraf-pipeline-lab.conf
~~~

Để agent chạy ít nhất 45–60 giây rồi dừng bằng cách shutdown bình thường. Output stdout sẽ thể hiện:

- Metric gốc measurement cpu, tag lab=pipeline, field idle_pct sau processor.
- Metric aggregate measurement cpu_15s, các field min/max/mean tương ứng.
- Timestamp và tag group của các metric được phát ở từng cửa sổ.

Vì drop_original=false, có cả raw và aggregate. Nếu chỉ thấy cpu, kiểm tra agent có chạy đủ period, aggregator namepass và thời gian flush. Nếu chỉ thấy cpu_15s, kiểm tra output filter và drop_original.

### Bước 4. Đọc lại và so kết quả

Với từng cửa sổ 15 giây:

1. Lấy các giá trị idle_pct của raw metric trong cửa sổ.
2. Tự tính min, max và mean.
3. So với idle_pct_min, idle_pct_max và idle_pct_mean của cpu_15s.
4. Kiểm tra aggregate chỉ gộp cùng nhóm tag; nếu host/cpu khác nhau, kết quả phải tách nhóm.

CPU thay đổi theo thời gian nên không có một giá trị cố định để so; điều quan trọng là aggregate bằng phép tính trên tập raw thực sự nằm trong cửa sổ.

### Bước 5. Thử từng lỗi có kiểm soát

| Thay đổi lab | Hiện tượng cần quan sát | Tầng cần điều tra |
| --- | --- | --- |
| Đổi namepass cpu thành mem | Không có metric CPU đi vào aggregator | Aggregator filter |
| Đổi field usage_idle thành tên không tồn tại | Processor không đổi field; aggregate không có field kỳ vọng | Input schema/processor |
| Đặt drop_original=true | Không còn raw cpu ở output | Aggregator |
| Đặt output namepass chỉ cpu_15s | Không thấy raw dù aggregator vẫn phát | Output filter |
| Tăng period lên 5m nhưng chỉ chạy 1 phút | Chưa có aggregate hoàn chỉnh theo cửa sổ | Aggregator/window lifecycle |
| Dừng output file hoặc ghi vào path không có quyền | Metric được tạo nhưng output báo lỗi | Output plugin/permission |

Không sửa nhiều tầng cùng lúc; thay một tùy chọn rồi chạy lại để biết nguyên nhân.

## 12. Bài lab mở rộng: đưa pipeline tới InfluxDB

Sau khi pipeline stdout đã đúng, thay output file bằng output tương ứng phiên bản InfluxDB. Ví dụ **OSS 2.x**:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  organization = "training"
  bucket = "telegraf_lab"
  namepass = ["cpu", "cpu_15s"]
~~~

Hoặc **InfluxDB 3 Core** với plugin v3 native:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  database = "telegraf_lab"
  namepass = ["cpu", "cpu_15s"]
~~~

Thay secret reference bằng cơ chế secret store/biến môi trường phù hợp, không commit token. Nếu output nhận cả raw và aggregate trong cùng database/bucket, query cần lọc measurement cpu hoặc cpu_15s để so sánh.

**Đọc lại trên InfluxDB OSS 2.x bằng Flux:**

~~~flux
from(bucket: "telegraf_lab")
  |> range(start: -10m)
  |> filter(fn: (r) =>
    (r._measurement == "cpu" or r._measurement == "cpu_15s") and
    r.lab == "pipeline"
  )
  |> sort(columns: ["_time"])
~~~

**Đọc lại trên InfluxDB 3 Core bằng SQL:**

~~~sql
SELECT time, lab, idle_pct, idle_pct_min, idle_pct_max, idle_pct_mean
FROM cpu_15s
WHERE time >= now() - INTERVAL '10 minutes'
ORDER BY time DESC
LIMIT 20;
~~~

Truy vấn minh họa theo tên field do cấu hình rename/aggregator tạo ra; cần xem raw schema thực tế nếu plugin có field khác hoặc version thay đổi cách đặt tên aggregate. InfluxDB 1.x dùng InfluxQL và output plugin v1; không chạy Flux/SQL trong nhánh 1.x.

## 13. Chẩn đoán pipeline theo dấu hiệu

| Triệu chứng | Khả năng thường gặp | Cách kiểm tra theo thứ tự |
| --- | --- | --- |
| Không có metric | Input không chạy, thiếu quyền nguồn, parser lỗi, filter loại hết | Log startup/input → config plugin → --test → filters |
| Input có metric nhưng field sai | Parser map sai, data_format không khớp, type conversion thiếu | Xem output input, payload nguồn, processor converter |
| Metric biến mất sau processor | Processor custom trả nil/drop, filter plugin không khớp hoặc processor lỗi | Tạm bỏ processor trong lab; kiểm tra log và filter |
| Raw có nhưng aggregate không có | Chưa đủ period, timestamp ngoài kỳ, aggregator namepass sai, tag grouping khác dự kiến | Kiểm tra period/delay/grace, input timestamp và filter |
| Aggregate gấp 10/100 lần | Processor bị chạy hai pass hoặc công thức nhân lặp | Kiểm tra skip_processors_after_aggregators, processor order/filter |
| Aggregate bị gộp nhiều host/sensor | taginclude không giữ tag phân biệt | Kiểm tra grouping và danh sách tag giữ lại |
| Raw biến mất sau khi bật aggregator | drop_original=true | Quyết định cần raw hay summary, điều chỉnh drop_original |
| Output A có nhưng B không | Output filters, quyền hoặc buffer của từng output | Xem namepass/tagpass, credentials, log và buffer riêng |
| Telegraf chạy nhưng InfluxDB không có điểm | Output URL/token/org/bucket/database, write error, timeout | Log output, test quyền, đọc đúng time range |
| Mất dữ liệu sau restart | Buffer memory chưa flush hoặc process dừng đột ngột | Xem buffer_strategy, disk WAL, shutdown/flush |
| Disk đầy khi server đích ngừng | Disk buffer không có giới hạn dung lượng tự động | Theo dõi buffer_directory, cảnh báo disk và backpressure |

### 13.1. Phân tầng log

Khi cần tăng mức log, làm trong môi trường thử trước. Log debug/trace có thể chứa payload hoặc thông tin nhạy cảm tùy plugin; không bật dài hạn mà không có giới hạn lưu và kiểm soát quyền. Mỗi plugin có thể dùng alias để phân biệt instance trong log:

~~~toml
[[inputs.cpu]]
  alias = "host_cpu"

[[outputs.influxdb_v3]]
  alias = "write_ops_metrics"
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_SECRET_REFERENCE"
  database = "ops_metrics"
~~~

Alias giúp xác định plugin nào đang lỗi khi cấu hình có nhiều instance cùng loại.

## 14. Quy tắc vận hành và thiết kế pipeline dễ bảo trì

1. **Giữ pipeline dễ đọc:** nhóm cấu hình theo input, processor, aggregator và output; dùng alias cho plugin trùng loại.
2. **Giảm metric ở đúng tầng:** input filters giảm dữ liệu ngay đầu; processor filters giới hạn biến đổi; aggregator filters chọn dữ liệu để tính; output filters phân luồng đích.
3. **Chuẩn hóa trước khi aggregate:** tên measurement, đơn vị, kiểu field và tag phải nhất quán trước khi gom cửa sổ.
4. **Không aggregate quá sớm:** nếu cần điều tra raw, giữ dữ liệu gốc hoặc gửi raw tới một output riêng.
5. **Đặt cửa sổ có chủ đích:** period phải phù hợp nhịp input; delay/grace phù hợp độ trễ và late arrival; không mặc định một phút cho mọi nguồn.
6. **Kiểm soát processor pass:** khai báo rõ skip_processors_before_aggregators và skip_processors_after_aggregators theo mục tiêu.
7. **Quản lý output riêng:** mỗi output có buffer, filter, token và retry riêng; không cho một lỗi destination che khuất destination khác.
8. **Giám sát buffer và hàng đợi:** memory buffer có thể drop metric cũ khi đầy; disk buffer cần giám sát dung lượng.
9. **Kiểm thử cấu hình trước rollout:** kiểm tra parse config, --test, chạy pipeline có cửa sổ, rồi query readback.
10. **Version pinning:** ghi rõ phiên bản Telegraf và InfluxDB, vì plugin, defaults và output support có thể khác giữa release.

## 15. Checklist trước khi đưa pipeline vào production

- [ ] Mỗi input có nguồn, lịch hoặc trigger, parser và timestamp rõ ràng.
- [ ] Input filters không loại nhầm measurement/tag/field cần thiết.
- [ ] Processor có mục đích cụ thể, thứ tự rõ, xử lý đúng kiểu và có filter.
- [ ] Đã quyết định processor chạy trước, sau hay cả hai phía aggregator.
- [ ] Aggregator có period, delay, grace, grouping và drop_original phù hợp.
- [ ] Đã xác minh raw và aggregate không bị gộp sai theo tag.
- [ ] Output filters route raw/summary tới đúng destination.
- [ ] Output serializer, batch size, flush interval và buffer limit được cấu hình.
- [ ] Buffer strategy phù hợp yêu cầu restart/outage; disk buffer có cảnh báo dung lượng.
- [ ] Token và secret được quản lý an toàn, quyền ghi giới hạn đúng bucket/database.
- [ ] Đã thử input, processor, aggregator và output độc lập trong lab.
- [ ] Đã có readback và so sánh aggregate với dữ liệu raw mẫu.
- [ ] Đã đo points/s, output latency, retry, queue depth và lỗi plugin dưới tải đại diện.

## 16. Câu hỏi tự kiểm tra

1. **Input** khác **output** ở đâu? Input thu và parse metric; output lọc, serialize, buffer và ghi metric tới đích.
2. Khi processor không khớp filter, metric có bị xóa không? Không; nó bypass processor và tiếp tục nguyên trạng.
3. Khi aggregator có drop_original=false, output có thể nhận gì? Cả metric gốc và metric aggregate nếu filters cho phép.
4. Vì sao processor có thể chạy hai lần? Vì Telegraf có processor stage trước và sau aggregator; pass thứ hai xử lý aggregate.
5. Khi nào dùng processor thay aggregator? Processor khi chỉ cần biến đổi metric hiện tại; aggregator khi kết quả cần nhiều metric trong cửa sổ.
6. Vì sao period=1m không tự bảo đảm mỗi phút có đủ 12 mẫu nếu input chạy 5 giây? Có thể input lỗi, late, filter drop, hoặc nguồn không phát đủ; aggregator chỉ gom những gì nhận được.
7. Nếu output A lỗi, output B có thể vẫn ghi không? Có thể; mỗi output có filter và buffer riêng, cần kiểm tra log của từng instance.
8. Tại sao disk buffer cần giám sát dung lượng? Telegraf lưu WAL cho từng output và không tự giới hạn dung lượng file buffer theo tài liệu hiện hành.
9. Nếu summary cao gấp 10 lần raw, tầng nào cần kiểm tra? Processor pass thứ hai và các phép biến đổi không idempotent.
10. --test có chứng minh aggregator hoàn thành cửa sổ và InfluxDB nhận dữ liệu không? Không; cần chạy pipeline đủ thời gian, kiểm tra output và query readback.

## 17. Tài liệu tham khảo

- [The Telegraf data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): thứ tự input, processor, aggregator, processor pass thứ hai, buffer và output.
- [Transform data with aggregator and processor plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/aggregator_processor/): phân biệt processor/aggregator, ví dụ rename/converter/override/basicstats/quantile/histogram/merge và processor chạy hai lần.
- [Common Telegraf plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/): interval, time_source, period, delay, grace, drop_original, order, batch và buffer.
- [Configure Telegraf](https://docs.influxdata.com/telegraf/v1/configuration/): cấu trúc TOML, agent, plugin instances, filters và secret stores.
- [Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/): data_format, parser, ánh xạ tags/fields và timestamp.
- [Telegraf input plugins](https://docs.influxdata.com/telegraf/v1/input-plugins/): các nguồn thu thập và tùy chọn input.
- [Telegraf processor plugins](https://docs.influxdata.com/telegraf/v1/processor-plugins/): danh sách plugin biến đổi metric.
- [Telegraf aggregator plugins](https://docs.influxdata.com/telegraf/v1/aggregator-plugins/): danh sách plugin aggregate.
- [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/output-plugins/): đích ghi và tùy chọn output.
- [Telegraf commands](https://docs.influxdata.com/telegraf/v1/commands/): --test, --once, --config và các lệnh kiểm tra.

**Kết quả cần nhớ:** input quyết định **metric nào được thu và parse**; processor quyết định **một metric được chuẩn hóa/biến đổi ra sao**; aggregator quyết định **nhiều metric trong một cửa sổ trở thành thống kê nào**; output quyết định **metric nào tới đích nào, theo batch và buffer nào**. Khi hiểu đúng ranh giới trách nhiệm và thứ tự pipeline, việc chẩn đoán dữ liệu thiếu, aggregate sai hoặc output lỗi trở nên có căn cứ thay vì thay đổi cấu hình theo cảm tính.
