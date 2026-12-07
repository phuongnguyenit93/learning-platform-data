# Giám sát lỗi parser, lỗi output, mất dữ liệu và nghẽn bộ đệm

> **Chương:** Thu thập với Telegraf  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Theo dõi và chẩn đoán chất lượng thu thập của Telegraf: parser/input, pipeline, output, buffer, mất dữ liệu và khả năng quan sát fleet. Ví dụ dùng Telegraf v1 và InfluxDB 3 Core; những khác biệt của output/edition phải đối chiếu plugin đang triển khai.

## 1. Vì sao cần giám sát chính Telegraf?

Telegraf là agent chạy ở giữa nguồn dữ liệu và InfluxDB. Một dashboard InfluxDB trống không cho biết ngay lỗi nằm ở đâu: cảm biến có thể ngừng gửi, parser có thể không đọc được payload, processor có thể lọc nhầm metric, output có thể mất kết nối, hoặc buffer đã đầy và loại bỏ dữ liệu cũ. Nếu chỉ kiểm tra InfluxDB server, ta có thể bỏ sót lỗi ngay từ máy thu thập.

Hãy hình dung một gateway ở dây chuyền đóng gói. Input MQTT vẫn nhận bản tin, nhưng JSON của firmware mới đổi trường `temperature` thành object lồng; parser cũ không chuyển được dữ liệu thành metric. Telegraf vẫn chạy, output InfluxDB vẫn kết nối bình thường, song dashboard không có nhiệt độ mới. Một tình huống khác: parser hoạt động, nhưng token output hết quyền; buffer tăng dần, đến giới hạn thì Telegraf bỏ metrics cũ nhất. Hai sự cố tạo ra biểu hiện giống nhau ở dashboard nhưng cách khắc phục hoàn toàn khác.

Bài này tập trung vào **quan sát đường đi của metric và phân biệt các loại thất bại**. Mục tiêu không phải hướng dẫn cấu hình mọi parser hay xây chính sách retry tổng quát; hãy dùng các chỉ số và phép thử để tìm đúng chặng đang lỗi.

Sau bài, người học có thể:

1. Phân biệt **parser/input errors**, lỗi xử lý pipeline, lỗi serialize/write ở output và lỗi kết nối tới đích.
2. Dùng `--test`, `--once`, file output và debug log đúng mục đích để cô lập sự cố.
3. Bật `inputs.internal` và đọc `internal_agent`, `internal_gather`, `internal_write` để thấy collection, rejected/dropped metrics và buffer pressure.
4. Nhận biết mất dữ liệu do parser, filter, buffer memory đầy, disk đầy, output bị từ chối hoặc agent ngừng hoạt động.
5. Xây cảnh báo cho backlog, drop, write errors và agent im lặng; biết giới hạn của self-monitoring khi chính output giám sát cũng lỗi.

## 2. Nhìn toàn bộ pipeline trước khi chẩn đoán

Một metric Telegraf đi qua nhiều bước:

```mermaid
flowchart LR
  A["Nguồn: file / MQTT / HTTP / sensor"] --> B["Input plugin"]
  B --> C["Parser: JSON / CSV / Influx / ..."]
  C --> D["Metric filters"]
  D --> E["Processors"]
  E --> F["Aggregators"]
  F --> G["Output buffer riêng"]
  G --> H["Serializer + Output plugin"]
  H --> I["InfluxDB / destination"]
  C -. "parse error" .-> X["Logs / diagnostics"]
  H -. "write error" .-> Y["Buffer + retry next flush"]
  G -. "buffer full" .-> Z["Metrics dropped"]
```

Telegraf không giữ bản sao dữ liệu thô như một kho message lâu dài. Với input đọc raw data, parser chuyển dữ liệu thành metric gồm measurement name, tags, fields và timestamp. Sau đó processor/aggregator có thể biến đổi, tạo metric tổng hợp hoặc lọc. Output plugin nhận những metric đi qua filter của nó, serialize thành định dạng đích và ghi theo batch.

| Chặng | Việc xảy ra | Dấu hiệu cần quan sát |
| --- | --- | --- |
| Nguồn/input | Đọc file, poll API, nhận MQTT, thu CPU/sensor | Input có nhận dữ liệu? Poll timeout? Service input có còn kết nối? |
| Parser | Chuyển payload thành metric | Parse error, JSON schema thay đổi, timestamp không hợp lệ, kiểu giá trị không đúng |
| Filter/processor/aggregator | Lọc, đổi tên/đơn vị, thêm tag, tổng hợp | Metric bị loại có chủ đích? Processor lỗi? Aggregator chưa hết cửa sổ? |
| Output buffer | Giữ metric chờ ghi thành công | `buffer_size` tăng? Đã chạm `buffer_limit`? Disk buffer tăng nhanh? |
| Output/serializer | Tạo payload và gửi destination | Serialize error, timeout, DNS/TLS, 401/403, 4xx/5xx, rejected metrics |
| InfluxDB | Xác thực, kiểm tra schema, ghi và lưu dữ liệu | HTTP status, lỗi field type/schema, database/bucket sai, query filter sai |

**Nguyên tắc chẩn đoán:** xác định chặng cuối cùng đã xác nhận thành công, rồi đi tiếp chặng kế tiếp. Đừng kết luận “InfluxDB mất dữ liệu” chỉ vì truy vấn không có điểm; cũng đừng kết luận “parser hỏng” khi `internal_write.buffer_size` đang tăng và output trả lỗi xác thực.

## 3. Phân biệt parser error và lỗi input

### 3.1. Parser làm gì?

Input plugin đọc raw data thường có tùy chọn `data_format` để chọn parser. Parser tạo metric từ dữ liệu đầu vào. Với JSON, ba parser phổ biến có mục đích khác nhau:

| Parser | Phù hợp khi | Điểm cần kiểm tra |
| --- | --- | --- |
| `json` | JSON phẳng, đơn giản | Cấu trúc thực có đúng kiểu parser mong đợi? |
| `json_v2` | JSON object phức tạp hơn, cần cấu hình chi tiết | Path, field/tag, kiểu và cấu trúc lồng nhau đã khớp chưa? |
| `xpath_json` | Chọn dữ liệu JSON bằng XPath; phù hợp cấu trúc phức tạp/array | Expression có khớp payload thực không? Tài liệu hiện hành khuyến nghị cân nhắc parser này cho cấu hình mới, nhất là khi làm việc với arrays |

Parser sai không nhất thiết làm tiến trình Telegraf dừng. Một input có thể tiếp tục nhận payload tiếp theo nhưng ghi log lỗi cho bản tin không parse được. Vì vậy cần xem **log của đúng plugin instance**, không chỉ xem service process còn chạy.

Ví dụ các thay đổi nguồn thường gây lỗi:

- Firmware đổi `temperature_c: 38.2` thành `temperature_c: "38.2"`; parser hoặc processor có thể xử lý kiểu mới khác dự kiến.
- JSON chuyển `device_id` từ trường cấp cao nhất vào `device.id`; path cấu hình cũ không còn khớp.
- Một trường timestamp chuyển từ Unix milliseconds sang RFC3339 nhưng `timestamp_format` vẫn giữ cấu hình cũ.
- CSV thêm cột hoặc đổi thứ tự, trong khi cấu hình parser đang dựa vào thứ tự cột cũ.
- Input nhận HTML trang lỗi hoặc thông báo proxy thay cho JSON; parser báo lỗi dù kết nối HTTP vẫn thành công.

### 3.2. Phân biệt parse error với không có dữ liệu

| Hiện tượng | Có thể là | Cách xác minh |
| --- | --- | --- |
| Input có log parse error | Payload sai format/field/path/timestamp | Lấy một payload mẫu từ nguồn, chạy `--test`, kiểm tra cấu hình `data_format` |
| Không có log lỗi nhưng `metrics_gathered` không tăng | Nguồn không gửi, plugin không poll, service input chưa nhận message hoặc filter sau gather | Kiểm tra trạng thái nguồn, input logs, `internal_gather` và bộ lọc |
| `--test` in ra ít metric hơn kỳ vọng | Parser chỉ tạo một số metric, input filter loại bớt hoặc dữ liệu nguồn thiếu | So sánh payload thô với metric Telegraf đã parse |
| `--test` không in gì với MQTT/HTTP listener | Service input chờ dữ liệu push nhưng test kết thúc quá sớm | Dùng `--test-wait <seconds>` hoặc kiểm tra khi chạy service bình thường |
| Metric có mặt nhưng timestamp lệch | Parser không cấu hình timestamp, format sai hoặc timezone nguồn sai | Kiểm tra `timestamp_format`, độ chính xác và quy tắc UTC/local timezone |

**Telegraf không lưu raw payload để phát lại sau khi parser thất bại.** Với dữ liệu nghiệp vụ quan trọng, hãy giữ bản tin gốc ở broker/queue hoặc lưu vào vùng cách ly trước khi parse; log lỗi chỉ giúp chẩn đoán, không thay thế raw-data retention.

### 3.3. Kiểm tra parser mà không gửi dữ liệu tới InfluxDB

Chạy một lần thu thập:

```powershell
telegraf --config .\telegraf.conf --test
```

`--test` chạy input, processor và aggregator rồi in metric ra stdout; **không chạy output plugin**, nên lệnh này không ghi vào InfluxDB. Với service input cần đợi message, dùng:

```powershell
telegraf --config .\telegraf.conf --test --test-wait 10
```

Sau đó đối chiếu metric đầu ra với payload nguồn: measurement, tags, fields, kiểu dữ liệu và timestamp. Nếu test báo lỗi, giải quyết parser/input trước khi điều tra output.

## 4. Phân biệt lỗi output, serializer và destination

Parser đã tạo metric không có nghĩa dữ liệu đã được lưu. Output plugin còn phải áp dụng filter, serialize và gửi payload đến server. Những nhóm lỗi thường gặp:

| Nhóm | Ví dụ | Dấu hiệu |
| --- | --- | --- |
| Cấu hình output | URL sai, database/bucket sai, thiếu input/output plugin | Startup error hoặc không thể kết nối |
| Mạng/DNS | DNS không phân giải, route/firewall, connection reset | Timeout, connection refused, no such host |
| TLS | CA không tin cậy, hostname không khớp, chứng chỉ hết hạn | x509/TLS handshake error |
| Xác thực/quyền | Token sai, thiếu quyền ghi database/bucket | HTTP 401/403 |
| Schema/kiểu dữ liệu | Field đổi float sang string, tag/field conflict, tên table không hợp lệ | HTTP 400/422 hoặc lỗi do plugin/server trả |
| Giới hạn request | Batch quá lớn | HTTP 413 hoặc lỗi payload |
| Throttling/khả năng phục vụ | Server quá tải, WAL buffer đầy, quota Cloud | HTTP 429/503 hoặc `Retry-After` |
| Serialize | Metric không biểu diễn được trong `data_format`/serializer của output | Lỗi trước hoặc trong thao tác write; destination có thể chưa nhận request |

### 4.1. Tách lỗi serialize khỏi lỗi kết nối

Nếu `--test` cho thấy metric đúng nhưng output không ghi được, thêm một output file trong cấu hình lab:

```toml
[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
```

Sau đó chạy một lượt đầy đủ:

```powershell
telegraf --config .\telegraf.conf --once
```

`--once` chạy cả input, processor, aggregator và output. File output cho thấy line protocol mà Telegraf serialize; nếu output file cũng lỗi, kiểm tra metric/serializer. Nếu file output đúng mà InfluxDB output lỗi, tập trung vào URL, TLS, token, quyền, database/bucket, schema và phản hồi HTTP.

Đây là kỹ thuật cô lập, không nên để output debug ghi payload nhạy cảm vào log production. Tắt output file sau khi điều tra và bảo vệ log có chứa tag/field nội bộ.

### 4.2. Log và mức debug

Mặc định Telegraf ghi log ra **stderr**; khi chạy dưới systemd, log thường đi vào **journal**. Trên Windows, thông báo khởi động service xuất hiện trong **Windows Event Log**. Khi điều tra, bật tạm:

```toml
[agent]
  debug = true
```

Debug log giúp thấy plugin nào được load, kết nối output, plugin nào khởi động và thông báo chi tiết hơn. Sau khi tìm được nguyên nhân, hạ debug về mức phù hợp để tránh log quá nhiều, tăng dung lượng lưu và vô tình ghi nội dung nhạy cảm. Cấu hình log file/rotation theo logging settings của Telegraf và hệ điều hành.

## 5. Đọc self-metrics bằng `inputs.internal`

Telegraf có input plugin `internal` để thu thập thống kê của chính agent và các plugin. Những metric này đi qua pipeline bình thường, nên có thể ghi vào InfluxDB, file hoặc destination giám sát khác.

Ví dụ:

```toml
[[inputs.internal]]
  collect_memstats = true
  per_instance = true
```

`per_instance = true` giúp thống kê tách theo từng instance của plugin thay vì chỉ gộp theo loại plugin. Nếu có nhiều input/output cùng loại, gán `alias` rõ ràng cho từng instance để dễ xác định nguồn thống kê.

### 5.1. Các measurement chính

| Measurement | Scope | Field cần chú ý | Câu hỏi được trả lời |
| --- | --- | --- | --- |
| `internal_agent` | Tổng hợp toàn agent | `metrics_gathered`, `metrics_written`, `metrics_rejected`, `metrics_dropped`, `gather_errors`, `gather_timeouts`, `write_errors` | Agent đang thu thập, ghi, từ chối hoặc làm rơi metric ở mức tổng thể ra sao? |
| `internal_gather` | Theo input plugin type/instance | `errors`, `gather_errors`, `gather_time_ns`, `gather_timeouts`, `metrics_gathered`, `startup_errors` | Input nào đang lỗi, chậm hoặc không phát metric? |
| `internal_write` | Theo output plugin type/instance | `buffer_size`, `buffer_limit`, `errors`, `metrics_added`, `metrics_dropped`, `metrics_filtered`, `metrics_rejected`, `metrics_written`, `startup_errors`, `write_errors`, `write_time_ns` | Output nào không theo kịp, bị từ chối hoặc làm rơi dữ liệu? |
| `internal_memstats` | Bộ nhớ runtime Go | `heap_alloc_bytes`, `heap_sys_bytes`, `num_gc`, `total_alloc_bytes` và các field runtime khác | Agent có dấu hiệu tăng bộ nhớ hoặc áp lực GC không? |

### 5.2. Ý nghĩa các bộ đếm dễ nhầm

- **`metrics_gathered`:** số metric được input thu thập thành công. Đây không nhất thiết là số bản tin nguồn; một bản tin có thể tạo nhiều metric hoặc không tạo metric nào.
- **`metrics_written`:** số metric output ghi thành công. Nếu có nhiều output, số tổng hợp không phải số điểm duy nhất ở InfluxDB.
- **`metrics_rejected`:** metric bị service đích hoặc serialization từ chối. Cần đọc log/output response để biết nguyên nhân.
- **`metrics_dropped`:** metric bị bỏ khỏi buffer mà không gửi được, thường do buffer đầy.
- **`metrics_filtered`:** metric không vượt qua filter của output. Đây có thể là hành vi có chủ đích, không tự động xem là mất dữ liệu.
- **`gather_errors` / `write_errors`:** số thao tác gather/write thất bại; thống kê này không bao gồm startup errors.
- **`startup_errors`:** lỗi xảy ra khi plugin khởi động, cần xem cùng log load/configuration.
- **`buffer_size`:** số metric hiện có trong output buffer; **`buffer_limit`** là sức chứa cấu hình cho memory buffer.

Đừng lấy `metrics_gathered - metrics_written` rồi kết luận ngay số metric mất: processor/aggregator có thể biến đổi hoặc tạo thêm metric, output filters có thể chủ động loại metric, nhiều output có buffer độc lập, và các bộ đếm có thể ở scope khác nhau. Hãy so sánh **xu hướng cùng một plugin instance, cùng cửa sổ thời gian và cùng pipeline**.

### 5.3. Đọc theo từng input/output instance

Các measurement `internal_gather` được gắn tag `input=<plugin_name>` và thông tin version; `internal_write` có tag `output=<plugin_name>`. Khi cấu hình `per_instance` hoặc `alias`, có thể tách nhiều instance cùng loại. Đừng chỉ nhìn số tổng: một input MQTT có thể lỗi trong khi input CPU vẫn thu thập bình thường; một output InfluxDB có thể nghẽn trong khi output file vẫn ghi được.

Ví dụ đọc dấu hiệu:

| Quan sát | Diễn giải ban đầu |
| --- | --- |
| `internal_gather.errors` tăng ở `input=mqtt_consumer`, `metrics_gathered` đứng yên | Kiểm tra broker, subscription, payload và parser MQTT |
| `internal_gather.gather_timeouts` tăng ở `input=snmp` | Poll SNMP kéo dài hơn chu kỳ hoặc thiết bị/mạng chậm |
| `internal_write.write_errors` và `errors` tăng ở output InfluxDB | Xem status/response, kết nối, quyền, schema |
| `internal_write.buffer_size` tăng dần về `buffer_limit` | Output không ghi nhanh bằng tốc độ metric đi vào |
| `internal_write.metrics_rejected` tăng nhưng buffer không tăng lâu | Destination/serializer từ chối metric; kiểm tra schema và kiểu dữ liệu |
| `internal_write.metrics_dropped` tăng | Đã có metric bị bỏ; cần điều tra buffer fullness và outage |

`internal` là self-observability, không phải nguồn chân lý duy nhất. Nếu output duy nhất đang giám sát Telegraf chính là output bị lỗi, các self-metrics mới cũng có thể không tới InfluxDB. Dùng log, hệ giám sát độc lập hoặc heartbeat/Controller để phát hiện agent im lặng.

## 6. Nhận biết nghẽn bộ đệm và mất dữ liệu

Mỗi output plugin có **buffer riêng**. Telegraf ghi batch tối đa `metric_batch_size` metrics theo `flush_interval`, hoặc sớm hơn khi batch đầy. Khi đích không truy cập được, batch lỗi được giữ lại trong buffer và Telegraf thử gửi ở lần flush tiếp theo. Nếu đích tiếp tục chậm, buffer tăng.

### 6.1. Memory buffer

`buffer_strategy = "memory"` là mặc định:

- Buffer giữ metrics trong RAM cho từng output.
- `metric_buffer_limit` giới hạn số metrics được giữ trong buffer của output.
- Khi buffer đầy, Telegraf **drop metrics cũ nhất** để nhường chỗ cho metric mới.
- Khi Telegraf dừng hoặc tiến trình bị kill, các metric đang nằm trong memory buffer bị mất.

Điều này tạo ra một dạng mất dữ liệu dễ bỏ sót: agent vẫn chạy, input vẫn thu thập metric mới, nhưng dữ liệu cũ không còn được gửi sau khi buffer tràn. Cần theo dõi cả `buffer_size` và bộ đếm `metrics_dropped`; chỉ nhìn service status là chưa đủ.

### 6.2. Disk buffer

Với `buffer_strategy = "disk"`, mỗi output ghi buffer vào write-ahead log (WAL) trong `buffer_directory`. Khi write thành công, entry được loại khỏi buffer; sau khi agent khởi động lại, Telegraf flush các entry cũ trước khi gửi metric mới.

**Lưu ý phiên bản:** tài liệu cấu hình Telegraf hiện đánh dấu disk-backed buffer là **experimental**. Trước khi dùng trong production, kiểm tra release notes của đúng phiên bản Telegraf, thử restart/upgrade/rollback và xác minh WAL trên volume thật. Không coi tính năng này là thay thế mặc định cho message queue bền vững.

**Disk buffer không tự giới hạn dung lượng đĩa.** Nếu destination ngừng quá lâu, thư mục buffer có thể tăng cho tới khi đầy volume. Vì vậy phải theo dõi:

- Dung lượng và tốc độ tăng của `buffer_directory`.
- Dung lượng còn trống trên volume chứa WAL.
- Thời gian tồn đọng ước tính và tốc độ backlog giảm sau khi server hồi phục.
- Lỗi ghi file, quyền truy cập, antivirus/backup lock, ổ đĩa offline hoặc volume tạm bị xóa khi restart.

Disk buffer giảm nguy cơ mất metric khi Telegraf restart, nhưng không thay thế một queue bền vững có retention, replication và chính sách DLQ. Nếu đĩa đầy, agent có thể không còn nơi để giữ metric; cần backpressure và cảnh báo sớm.

### 6.3. Ước tính thời gian buffer chịu được outage

Giả sử một output nhận `R = 200 metrics/giây`, `metric_buffer_limit = 10.000 metrics`. Bỏ qua biến động batch, thời gian buffer có thể giữ dữ liệu xấp xỉ:

```text
buffer_horizon ≈ metric_buffer_limit / incoming_rate
               ≈ 10,000 / 200
               ≈ 50 seconds
```

Đây là ước tính đơn giản cho memory buffer. Nếu một metric chứa nhiều field, byte/metric thay đổi; nhiều output có buffer riêng; input burst hoặc flush thành công một phần làm thời gian thực tế khác đi. Muốn chịu outage 30 phút ở tốc độ 200 metrics/giây, chỉ 10.000 metrics là không đủ; cần khoảng `200 × 1.800 = 360.000 metrics` (chưa tính headroom), hoặc một queue/buffer bền vững khác.

Với disk buffer, không suy ra thời gian giữ chỉ từ `metric_buffer_limit`; hãy đo tốc độ tăng thư mục WAL và dung lượng volume trong thử nghiệm có tải thực.

### 6.4. Phân biệt drop, reject và filter

| Trạng thái | Ý nghĩa | Cần làm gì? |
| --- | --- | --- |
| Dropped | Metric bị bỏ khỏi buffer mà không được gửi | Điều tra buffer full, output outage, disk/RAM; đánh giá phạm vi dữ liệu đã mất |
| Rejected | Service hoặc serializer từ chối metric | Đọc lỗi parser/schema/HTTP response; sửa dữ liệu/quyền |
| Filtered | Metric bị output filter loại | So sánh với cấu hình `namepass`, `tagpass`, `fieldpass`…; xác nhận đây là chủ ý |
| Buffered/pending | Metric còn chờ output thành công | Theo dõi buffer size/age, destination health và tốc độ drain |

Không cộng tất cả các bộ đếm này thành một con số “mất dữ liệu”. Filter có thể là chủ đích; reject có thể chưa từng vào database; dropped xác nhận metric đã bị loại khỏi buffer; buffered là dữ liệu còn chờ.

## 7. Cấu hình một agent tự giám sát

Ví dụ dưới đây dùng **Telegraf 1.38+** để thu CPU và thống kê nội bộ, ghi vào **InfluxDB 3 Core**. Đây là cấu hình minh họa cho lab; cần token và database đã được tạo trước:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  buffer_strategy = "disk"
  buffer_directory = "C:/ProgramData/telegraf/buffer"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.internal]]
  collect_memstats = true
  per_instance = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "telegraf_observability"
```

Với **InfluxDB OSS 2.x**, thay output v3 bằng `[[outputs.influxdb_v2]]` và khai báo `organization`, `bucket`, `token` theo server 2.x. Không đưa hai output thay thế vào production nếu chưa có chủ đích ghi kép và đã tính tải.

### 7.1. Query `internal_write` trong InfluxDB 3 Core

Xem buffer và lỗi output trong một giờ gần nhất:

```sql
SELECT
  time,
  output,
  buffer_size,
  buffer_limit,
  metrics_dropped,
  metrics_rejected,
  write_errors
FROM internal_write
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 200;
```

Đếm nhanh xem output nào có drop:

```sql
SELECT
  output,
  MAX(metrics_dropped) AS latest_dropped,
  MAX(buffer_size) AS peak_buffer_size,
  MAX(buffer_limit) AS configured_buffer_limit
FROM internal_write
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY output;
```

Các counter trong `internal_*` là số liệu tích lũy theo cách plugin định nghĩa; `MAX()` ở ví dụ trên chỉ là phép xem giá trị lớn nhất trong cửa sổ, không phải luôn là số drop **mới phát sinh**. Để tính tốc độ lỗi, cần lấy delta giữa hai mẫu hoặc dùng hàm rate phù hợp với phiên bản SQL đang chạy. Với disk buffer, `buffer_limit` không phải giới hạn dung lượng đĩa; theo dõi thư mục WAL ở hệ điều hành.

### 7.2. Query `internal_gather` để tìm input có vấn đề

```sql
SELECT
  time,
  input,
  errors,
  gather_errors,
  gather_timeouts,
  metrics_gathered,
  startup_errors
FROM internal_gather
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 200;
```

Nếu `mqtt_consumer` tăng `errors` nhưng `cpu` vẫn có metric, sự cố nhiều khả năng tập trung ở broker, subscription, payload hoặc parser MQTT; nếu tất cả input đều không hoạt động, xem service process, cấu hình agent, mạng hoặc quyền hệ điều hành. Luôn đối chiếu log cùng timestamp.

### 7.3. Query tương đương trên InfluxDB OSS 2.x

Với OSS 2.x, self-metrics nằm trong bucket được output ghi vào. Ví dụ Flux để xem số buffer:

```flux
from(bucket: "telegraf_observability")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "internal_write")
  |> filter(fn: (r) =>
    r._field == "buffer_size" or
    r._field == "metrics_dropped" or
    r._field == "write_errors"
  )
  |> yield(name: "output_health")
```

Chọn bucket và khoảng thời gian đúng với nơi Telegraf đang ghi. Không dán SQL v3 vào Flux Data Explorer 2.x.

### 7.4. Không tự giám sát qua đúng output đang hỏng

Nếu Telegraf chỉ có một output tới InfluxDB và server đó ngừng hoạt động, `inputs.internal` vẫn có thể thu thập số liệu nhưng **không có nơi để gửi các self-metrics mới**. Để tránh điểm mù:

- Giữ log ở nơi độc lập với InfluxDB đích (Windows Event Log, systemd journal hoặc log collector).
- Dùng process/service monitor để biết agent còn chạy, restart loop hay dừng hẳn.
- Với fleet, cân nhắc heartbeat output và **Telegraf Controller** để xem agent nào còn báo cáo, lỗi và plugin statistics.
- Có thể gửi heartbeat/health signal đến một destination độc lập nếu kiến trúc cho phép.
- Cảnh báo dựa trên **agent không còn heartbeat** từ hệ thống ngoài; không chỉ dựa vào một dashboard đang đọc cùng server đã mất kết nối.

Một output file debug không phải giải pháp giám sát lâu dài nếu nó ghi vào ổ đĩa cùng máy đang thiếu dung lượng. Phải tính độc lập của kênh quan sát với thành phần cần quan sát.

## 8. Phân biệt mất dữ liệu ở từng tầng

Mất dữ liệu có thể xảy ra trước khi metric được tạo, trong pipeline, ở output buffer hoặc sau khi server nhận. Bảng sau giúp phân biệt:

| Tầng | Dấu hiệu | Có thể đã mất gì? | Bằng chứng cần giữ |
| --- | --- | --- | --- |
| Nguồn/broker | Sequence/offset nguồn nhảy, message không tới agent | Bản tin chưa bao giờ đến Telegraf | Broker lag, source counter, sequence ID, log thiết bị |
| Parser | Parse errors, không có metric tương ứng | Raw message không chuyển thành metric | Raw payload, parser error, phiên bản schema nguồn |
| Input filter | Input có thu thập nhưng metric bị lọc trước pipeline | Metric bị loại theo filter | Cấu hình `namepass`/`tagpass`/`fieldpass` và số liệu nguồn |
| Processor/aggregator | Metric thay đổi, bị drop hoặc chưa đến cuối cửa sổ aggregate | Một số metric gốc hoặc metric tổng hợp không xuất ra như mong đợi | Config processor/aggregator, filter, timestamp và log |
| Output filter | `metrics_filtered` tăng | Metric không được gửi tới output đó, có thể là chủ đích | Filter của đúng output instance |
| Output buffer | `metrics_dropped` tăng, buffer chạm ngưỡng | Metric cũ bị bỏ để nhường chỗ | `internal_write`, dung lượng memory/disk, thời gian outage |
| Serializer/output | `metrics_rejected`, `write_errors` hoặc lỗi serialize | Metric chưa được destination chấp nhận | Log, response HTTP, payload đã serialize |
| InfluxDB/query | Output báo thành công nhưng truy vấn không thấy | Có thể query sai database/bucket/time range, retention hoặc filter; chưa đủ bằng chứng mất dữ liệu | Response ghi, schema, timestamp, query và retention |

### 8.1. Theo dõi end-to-end bằng heartbeat/sequence

Counter nội bộ của Telegraf cho biết trạng thái agent, nhưng không chứng minh **mọi bản tin của từng thiết bị** đã đến database. Với luồng sự kiện hoặc telemetry quan trọng, nên thêm tín hiệu end-to-end:

1. Nguồn phát một heartbeat theo chu kỳ, gắn `source_id` và số thứ tự tăng dần (sequence).
2. Gateway/broker ghi lại số message nhận, offset hoặc sequence cuối đã xử lý.
3. Telegraf xuất metric heartbeat riêng, không phụ thuộc vào metric nghiệp vụ đang được parser xử lý.
4. Hệ thống giám sát downstream theo dõi thời điểm heartbeat cuối, khoảng trống sequence và độ trễ ingest.
5. Khi sequence bị nhảy, đối chiếu broker/gateway log để phân biệt mất trên mạng, parser reject, queue overflow hay output drop.

Sequence là bằng chứng kiểm tra luồng; nó không tự biến InfluxDB thành hệ thống đảm bảo exactly-once. Nếu cần đối soát event duy nhất, giữ ID/offset và cơ chế dedup ở queue hoặc ứng dụng nguồn.

### 8.2. Độ trễ ingest và thời gian im lặng

Với dữ liệu có timestamp từ thiết bị, có thể so sánh:

- **Event time:** thời điểm thiết bị đo hoặc tạo sự kiện.
- **Receive time:** thời điểm Telegraf/gateway nhận dữ liệu.
- **Write/ingest time:** thời điểm dữ liệu được ghi tới InfluxDB.

Khoảng cách giữa các thời điểm giúp nhận ra độ trễ mạng, queue backlog và server write latency. Nếu parser không được cấu hình timestamp, Telegraf gán thời gian đọc dữ liệu; khi đó không thể suy ra event-time lag chỉ từ timestamp cuối. Đối với thiết bị im lặng, đặt ngưỡng theo chu kỳ gửi và độ trễ mạng dự kiến, tránh cảnh báo giả khi có batch/aggregation theo cửa sổ.

### 8.3. Khi nghi ngờ agent tiêu thụ quá nhiều CPU/RAM

Trước hết xem `internal_memstats` và host metrics để xác định áp lực bộ nhớ có đi cùng backlog hay không. Nếu cần profile sâu, Telegraf có thể bật pprof bằng `--pprof-addr` (tắt mặc định):

```powershell
telegraf --config .\\telegraf.conf --pprof-addr localhost:6060
```

Mở `http://localhost:6060/debug/pprof/` chỉ từ máy được phép truy cập; giữ bind ở loopback khi chẩn đoán cục bộ và tắt endpoint sau khi xong. Có thể xem heap profile hoặc CPU profile ngắn để tìm plugin/processor gây tải. Không mở pprof công khai trên mạng production.

## 9. Runbook: chẩn đoán theo thứ tự

Khi dashboard thiếu dữ liệu, hãy thực hiện các bước theo thứ tự dưới đây. Mỗi bước nhằm xác nhận hoặc loại trừ một lớp; không thay nhiều cấu hình cùng lúc vì sẽ mất dấu nguyên nhân.

### Bước 1 — Xác nhận agent và cấu hình thực sự đang chạy

1. Xác nhận process/service Telegraf đang hoạt động và dùng đúng file cấu hình.
2. Xác nhận phiên bản Telegraf và các plugin được load trong startup log.
3. Kiểm tra service account có quyền đọc file/certificate, truy cập socket/network và ghi thư mục buffer.
4. Với Windows service, xem Windows Event Log cho lỗi khởi động; với Linux systemd, xem journal.

Nếu agent không chạy hoặc plugin không được load, chưa cần điều tra query InfluxDB.

### Bước 2 — Cô lập input và parser

Chạy `telegraf --config .\\telegraf.conf --test`. Đối chiếu metric in ra với payload nguồn:

- Có đúng measurement name không?
- Tag nào có mặt, tag nào thiếu?
- Field có đúng kiểu số/boolean/string không?
- Timestamp có đúng nguồn, format, precision và UTC/local timezone không?
- Có parser error, missing field hoặc dữ liệu bị filter không?

Với service input, thêm `--test-wait` đủ dài để nguồn gửi message. Nếu test mode không có dữ liệu, điều đó chưa chứng minh input production không hoạt động; một số service input chỉ phát khi nhận push.

### Bước 3 — Chạy một vòng đầy đủ và quan sát output

Chạy `telegraf --config .\\telegraf.conf --once` trong môi trường lab hoặc thời điểm được phép. Lệnh này **thực hiện write thật** tới các output đã cấu hình. Kiểm tra:

- Output plugin có được khởi động không?
- Có kết nối thành công không?
- Có lỗi serialize hoặc HTTP response không?
- `internal_write.write_errors`, `metrics_rejected`, `buffer_size` có thay đổi không?
- File output (nếu bật tạm) có cho thấy payload đúng không?

Không dùng `--once` một cách tùy tiện trên cấu hình production có input/output gây tác dụng phụ; hãy biết rõ nó sẽ đọc và ghi dữ liệu thật.

### Bước 4 — Phân loại lỗi output

| Log/HTTP response | Kiểm tra tiếp |
| --- | --- |
| `context deadline exceeded` / client timeout | DNS, proxy, firewall, TLS, latency, server overload |
| `no such host` | DNS resolver, hostname, container network, search domain |
| `connection refused` | Server chưa listen, sai port, service down, firewall |
| `x509` / TLS handshake | CA chain, hostname, thời hạn chứng chỉ, clock |
| `401` / `403` | Token, secret, scope/quyền ghi, header xác thực |
| `404` | URL/path API, database/bucket, organization hoặc endpoint sai |
| `400` / `422` | Line protocol, schema, field type, tên measurement/table, giới hạn |
| `413` | Chia batch, kiểm tra giới hạn request |
| `429` / `503` | Throttling/WAL buffer/availability; tôn trọng `Retry-After`, giảm tốc độ |

Mã lỗi cụ thể phụ thuộc sản phẩm và endpoint InfluxDB. Đừng retry vô hạn lỗi token, URL, schema hoặc serializer; sửa nguyên nhân rồi chạy lại một batch nhỏ.

### Bước 5 — Kiểm tra buffer và dữ liệu đã bị drop chưa

- Xem `internal_write.buffer_size` so với `buffer_limit` (memory buffer).
- Xem delta `metrics_dropped`, `metrics_rejected`, `write_errors`.
- Với disk buffer, xem kích thước `buffer_directory`, free space và tốc độ tăng; không coi `buffer_limit` là giới hạn dung lượng disk.
- Nếu buffer đã tràn, xác định thời điểm bắt đầu drop và phạm vi dữ liệu mất; không chỉ khởi động lại agent rồi xem lỗi biến mất.
- Nếu server hồi phục, quan sát tốc độ backlog drain và liệu output có theo kịp input mới.

### Bước 6 — Xác minh tại destination

Sau khi Telegraf báo write thành công:

1. Kiểm tra đúng database/bucket và measurement/table.
2. Kiểm tra time range có chứa timestamp của dữ liệu hay không.
3. Kiểm tra retention, schema, tag/field filters và tên trường.
4. Truy vấn một thiết bị cụ thể, một khoảng thời gian ngắn và chỉ vài field.
5. Đối chiếu source sequence/heartbeat nếu cần chứng minh tính liên tục end-to-end.

Output báo thành công chỉ xác nhận write endpoint đã chấp nhận dữ liệu theo semantics của nó; dashboard vẫn có thể trống do truy vấn sai hoặc dữ liệu nằm ngoài time range.

## 10. Bài lab: tạo lỗi có kiểm soát và quan sát dấu hiệu

Lab này dùng một môi trường thử nghiệm, không tạo lỗi trên agent hoặc InfluxDB production. Bạn cần Telegraf v1, file cấu hình riêng, quyền chạy command và một output destination test (InfluxDB 3 Core hoặc file).

### 10.1. Cấu hình input mẫu và self-metrics

Tạo một file cấu hình lab với input file đọc JSON và internal plugin:

```toml
[agent]
  interval = "5s"
  flush_interval = "5s"
  debug = true

[[inputs.file]]
  files = ["./samples/sensor.json"]
  data_format = "json"
  tag_keys = ["device_id"]

[[inputs.internal]]
  collect_memstats = true
  per_instance = true

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
```

File `samples/sensor.json` nên chứa một JSON object phẳng, ví dụ:

```json
{
  "device_id": "pump07",
  "temperature_c": 38.4,
  "pressure_bar": 2.1
}
```

Đây là ví dụ lab để kiểm tra đường parse/serialize. Với JSON nested hoặc array, chọn parser phù hợp (`json_v2` hoặc `xpath_json`) và khai báo mapping đúng; không giả định parser JSON phẳng tự flatten mọi cấu trúc.

JSON parser phẳng mặc định chuyển **numeric values** thành fields; string và boolean bị bỏ qua trừ khi khai báo chúng thành tag qua `tag_keys` hoặc giữ làm field qua `json_string_fields`. Trong cấu hình lab, `device_id` được đưa thành tag bằng `tag_keys`; nếu bỏ tùy chọn này, metric vẫn có thể được tạo nhưng không có tag thiết bị như mong đợi. `inputs.file` đọc toàn bộ file ở mỗi interval; nếu muốn chỉ xử lý dòng mới được append, cân nhắc `inputs.tail`.

### 10.2. Kiểm tra parser

Chạy:

```powershell
telegraf --config .\\telegraf-lab.conf --test
```

Ghi lại measurement, tags, fields và timestamp. Sau đó đổi tạm file JSON thành payload sai, ví dụ thiếu dấu ngoặc hoặc đổi kiểu cấu trúc. Chạy lại test, xem log parser và đối chiếu metric đầu ra. Khôi phục file hợp lệ sau khi thử.

### 10.3. Kiểm tra output

Với cấu hình có `outputs.file`, chạy:

```powershell
telegraf --config .\\telegraf-lab.conf --once
```

Kiểm tra line protocol được in ra. Nếu thêm output InfluxDB lab, so sánh:

- File output đúng, InfluxDB output lỗi: điều tra URL, quyền, TLS, schema và response.
- Cả file output và InfluxDB output đều không có metric: quay lại input/parser/filter.
- File output có metric nhưng InfluxDB query trống: kiểm tra database/bucket, timestamp, retention và query.

### 10.4. Kiểm tra buffer pressure mà không làm mất dữ liệu production

Trong môi trường lab, trỏ output tới endpoint test tạm thời không có server, giữ input chạy một khoảng ngắn và quan sát `internal_write`/log. Nếu dùng memory buffer với giới hạn nhỏ, bạn có thể thấy buffer tăng và `metrics_dropped` khi đầy. Không dùng phép thử này trên dữ liệu thật: buffer đầy có chủ đích sẽ làm mất metrics cũ.

Sau đó khôi phục endpoint, quan sát output có ghi lại backlog còn giữ hay không. Lặp lại với disk buffer trên volume lab; dừng và khởi động lại Telegraf để xác minh dữ liệu trong WAL còn được flush. Theo dõi free space của volume.

### 10.5. Bảng kết quả cần ghi

| Thử nghiệm | Log/metric dự kiến | Kết luận cần rút ra |
| --- | --- | --- |
| JSON hợp lệ | Input tạo metric; `metrics_gathered` tăng | Parser hoạt động |
| JSON sai | Parse error/log input; metric tương ứng không được tạo | Raw payload cần được giữ để sửa/replay |
| Output endpoint không tồn tại | `write_errors` tăng; buffer tích lũy | Output chưa theo kịp |
| Memory buffer chạm giới hạn | `buffer_size` chạm `buffer_limit`; `metrics_dropped` tăng | Metric cũ bị loại |
| Disk buffer có backlog | WAL directory tăng; sau restart backlog vẫn còn | Disk buffer duy trì dữ liệu qua restart, nhưng cần theo dõi dung lượng |
| Output phục hồi | Buffer giảm dần, `metrics_written` tăng | Destination đang drain backlog |

## 11. Thiết kế cảnh báo và vận hành

Đừng chỉ tạo một alert cho `write_errors > 0`. Cần kết hợp **tỷ lệ lỗi, độ dài backlog, dữ liệu drop, thời gian im lặng và sức khỏe tiến trình**.

| Tín hiệu | Cảnh báo khi | Phản ứng |
| --- | --- | --- |
| Input `gather_errors` / `gather_timeouts` | Tăng liên tục qua nhiều chu kỳ | Kiểm tra nguồn, parser, timeout và network của plugin |
| Output `write_errors` / `metrics_rejected` | Tăng liên tục hoặc vượt ngưỡng | Kiểm tra response, token, schema và serializer |
| Memory `buffer_size / buffer_limit` | Vượt ngưỡng cảnh báo (ví dụ 70–80%) và tiếp tục tăng | Kiểm tra tốc độ input/output, destination và batch |
| `metrics_dropped` | Delta lớn hơn 0 | Xác định chính xác khoảng thời gian và số metric đã mất |
| Disk buffer directory | Tốc độ tăng bất thường hoặc free space thấp | Tăng dung lượng, khôi phục output, áp dụng backpressure |
| Agent heartbeat | Không có heartbeat quá 2–3 chu kỳ mong đợi | Kiểm tra service/process, host, network và đường heartbeat |
| `gather_time_ns` / `write_time_ns` | p95/p99 tăng so với baseline | Xem plugin chậm, DNS/TLS, batch và server latency |

Các ngưỡng như 70–80% hoặc 2–3 chu kỳ chỉ là **ví dụ khởi đầu**; đặt theo tốc độ dữ liệu, chu kỳ gửi, outage budget và SLA của hệ thống. Với disk buffer, không dùng phép chia `buffer_size / buffer_limit` nếu buffer_limit không có ý nghĩa cho disk strategy; theo dõi volume và backlog bằng chỉ số phù hợp.

### 11.1. Runbook khi buffer gần đầy

1. Xác nhận output nào đang có buffer tăng; đừng chỉ xem tổng agent.
2. Đọc lỗi output gần nhất và xác định destination unreachable, reject schema, auth hay throttling.
3. Kiểm tra tốc độ input mới, output latency, batch size và số request đồng thời.
4. Khôi phục destination hoặc giảm tốc độ upstream; dùng backpressure nếu có thể.
5. Đảm bảo còn RAM/đĩa để giữ backlog; disk buffer cần kiểm tra free space.
6. Khi destination hồi phục, quan sát buffer drain và drop counter; xác minh dữ liệu đầu/cuối trong khoảng outage.
7. Nếu đã có drop, ghi nhận thời gian/phạm vi mất dữ liệu, cảnh báo downstream và đối soát với source sequence/queue.

### 11.2. Khi nào cần Telegraf Controller hoặc hệ thống giám sát ngoài?

Một máy Telegraf có thể tự ghi `internal_*` về InfluxDB. Một fleet hàng trăm/hàng nghìn agent cần biết agent nào **không còn báo cáo** ngay cả khi output chính bị hỏng. Từ **Telegraf 1.37+**, heartbeat output plugin có thể gửi trạng thái agent tới Telegraf Controller; Controller hiển thị agent status, error counts và plugin statistics, còn trạng thái có thể được đánh giá bằng CEL expressions. Một hệ thống giám sát ngoài khác cũng có thể đảm nhiệm heartbeat/process monitoring nếu đã có sẵn.

Giám sát fleet nên tách ba câu hỏi:

- **Process health:** service/agent còn chạy không?
- **Collection health:** input còn nhận và parse được dữ liệu không?
- **Delivery health:** output có ghi được, buffer có backlog hoặc drop không?

Agent còn chạy không chứng minh collection khỏe; collection có metric không chứng minh output đã lưu; output không báo lỗi không chứng minh truy vấn/dashboard đang đọc đúng phạm vi dữ liệu.

## 12. Tài liệu chính thức để kiểm chứng

1. [Monitor Telegraf](https://docs.influxdata.com/telegraf/v1/administer/monitor/): self-metrics, internal plugin, logs và Telegraf Controller.
2. [Telegraf Internal Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/): field của `internal_agent`, `internal_gather`, `internal_write` và `internal_memstats`.
3. [Troubleshoot Telegraf](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): `--test`, `--once`, file output, debug logs và các lỗi thường gặp.
4. [Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/): lựa chọn parser, JSON parser, tags/fields và timestamp.
5. [JSON input data format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json/): hành vi parser JSON phẳng, numeric/string/bool fields và cách map tag.
6. [The Telegraf data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): input → processor → aggregator → output buffer → output, batch và buffering.
7. [Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): output buffer, retry ở lần flush sau và hành vi khi buffer đầy.
8. [Telegraf configuration](https://docs.influxdata.com/telegraf/v1/configuration/): agent settings, memory/disk buffer và cấu hình plugin.
9. [Telegraf release notes](https://docs.influxdata.com/telegraf/v1/release-notes/): thay đổi theo phiên bản, gồm disk-backed buffer được đánh dấu experimental.
10. [Telegraf Heartbeat output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/heartbeat/): gửi agent metrics và trạng thái qua CEL.
11. [Telegraf Controller](https://docs.influxdata.com/telegraf/controller/): quản lý và theo dõi agent ở quy mô fleet.

**Ghi nhớ:** Muốn biết dữ liệu mất ở đâu, hãy theo dõi từ **nguồn → parser/input → pipeline → output buffer → serializer/output → InfluxDB**. `internal_gather` cho thấy collection, `internal_write` cho thấy delivery và buffer, `metrics_dropped` xác nhận metric bị bỏ, còn log giải thích nguyên nhân. Kết hợp `--test`/`--once`, self-metrics, heartbeat độc lập và kiểm tra dữ liệu đích để xác định đúng lỗi trước khi sửa cấu hình.

