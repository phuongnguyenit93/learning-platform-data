# Cấu trúc tệp cấu hình và kiểm tra dữ liệu trước khi gửi

> **Chương:** Thu thập với Telegraf  
> **Phạm vi:** Tổ chức tệp cấu hình Telegraf, hiểu vai trò các khối cấu hình, tách plugin theo file, cấu hình agent và output, bảo vệ thông tin kết nối, rồi kiểm tra metrics trước khi bật luồng ghi. Bài tập trung vào **vòng đời cấu hình và quy trình kiểm tra**, không đi sâu vào chuyển đổi JSON/CSV sang Line Protocol.
>
> **Bối cảnh:** Telegraf thu thập metrics máy chủ, cảm biến và sự kiện; dữ liệu được xử lý qua processor/aggregator rồi gửi đến InfluxDB. Một cấu hình tốt cần dễ đọc, dễ kiểm thử, tách biệt môi trường, phát hiện lỗi trước khi gửi và có thể vận hành ổn định khi service chạy nền.

## 1. Telegraf đọc cấu hình và tạo luồng metrics như thế nào?

Telegraf là agent thu thập dữ liệu theo plugin. Một tiến trình có thể nạp nhiều input, processor, aggregator và output. Cấu hình quyết định:

- **Thu thập gì:** CPU, memory, disk, network, MQTT, HTTP, SNMP, file hoặc nguồn tùy chỉnh.
- **Xử lý thế nào:** đổi tên measurement/field, thêm/bỏ tags, lọc metrics, chuẩn hóa hoặc tổng hợp.
- **Gửi đi đâu:** InfluxDB 1.x, InfluxDB 2.x, InfluxDB 3 qua output tương thích, file hoặc hệ thống khác.
- **Chạy khi nào:** chu kỳ input, thời điểm flush, batch và buffer.
- **Làm sao kiểm chứng:** nạp cấu hình, chạy thử input, xem metric đầu ra, gửi một lần tới đích thử nghiệm và đọc lại.

~~~mermaid
flowchart LR
    A["Tệp TOML"] --> B["Telegraf nạp cấu hình"]
    B --> C["Inputs: thu thập"]
    C --> D["Processors: biến đổi / lọc"]
    D --> E["Aggregators: tổng hợp (nếu có)"]
    E --> F["Outputs: gửi batch"]
    F --> G["InfluxDB / File / Đích khác"]
    H["--test / --once / --debug"] -.-> C
    H -.-> F
~~~

Một **metric** nội bộ thường có measurement name, tags, fields và timestamp. Input plugin tạo metric; processor có thể sửa hoặc loại metric; aggregator tạo metric tổng hợp theo cửa sổ; output serialize và gửi. Mỗi plugin có options riêng, nên cấu hình phải khớp **phiên bản Telegraf và plugin đang cài**.

### 1.1. Cấu trúc tổng thể của tệp TOML

Một tệp Telegraf thường có các nhóm sau:

| Khối | Cú pháp TOML | Vai trò |
| --- | --- | --- |
| Agent | `[agent]` | Chu kỳ thu thập, batch, buffer, flush, hostname |
| Input | `[[inputs.<plugin>]]` | Nguồn metrics |
| Processor | `[[processors.<plugin>]]` | Biến đổi/lọc metric |
| Aggregator | `[[aggregators.<plugin>]]` | Tạo metrics tổng hợp |
| Output | `[[outputs.<plugin>]]` | Đích nhận metrics |
| Secret store | `[[secretstores.<plugin>]]` | Cung cấp bí mật theo cơ chế được hỗ trợ |

Dấu ngoặc vuông kép `[[...]]` biểu thị một **plugin instance** trong mảng TOML. Có thể khai báo nhiều input cùng loại hoặc nhiều output; các instance có thể có options khác nhau. Khối `[agent]` là một table cấu hình chung, thường chỉ khai báo một lần trong cấu hình tổng hợp.

Ví dụ khung tối thiểu:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
~~~

Ví dụ này lấy CPU và memory, sau đó ghi metrics thành Line Protocol ra stdout để quan sát. Chưa có output InfluxDB nên không ghi dữ liệu vào database.

---

## 2. Cấu hình Agent: Chu kỳ, batch, buffer và flush

Khối `[agent]` ảnh hưởng tới tất cả plugin trong tiến trình. Đây là nơi quyết định nhịp thu thập và nhịp gửi dữ liệu.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "10s"
  flush_jitter = "2s"
  precision = "1s"
  hostname = "edge-gateway-01"
  omit_hostname = false
~~~

| Option | Ý nghĩa | Cách lựa chọn |
| --- | --- | --- |
| `interval` | Khoảng thời gian input được gọi để thu thập | Chọn theo tốc độ thay đổi của metric và tải nguồn |
| `round_interval` | Căn lịch thu thập theo ranh giới interval | Hữu ích khi muốn các agent có nhịp gần đồng bộ |
| `metric_batch_size` | Số metrics tối đa trong một batch gửi tới output | Tăng có thể giảm overhead request, nhưng batch lớn cần bộ nhớ và payload lớn hơn |
| `metric_buffer_limit` | Số metrics tối đa buffer cho mỗi output khi đích chậm/mất kết nối | Cần đủ để hấp thụ gián đoạn ngắn; không thay thế hàng đợi bền vững |
| `flush_interval` | Nhịp Telegraf cố gắng flush batch tới output | Có thể bằng interval hoặc dài hơn tùy độ trễ chấp nhận |
| `flush_jitter` | Thêm độ lệch ngẫu nhiên vào lịch flush | Giảm việc nhiều agent cùng dồn request vào một thời điểm |
| `precision` | Độ chính xác timestamp của metric | Không nâng độ chính xác vượt thông tin thực của nguồn |
| `hostname` | Giá trị host mặc định gắn vào metric nếu phù hợp | Nên ổn định và không chứa thông tin nhạy cảm |
| `omit_hostname` | Bỏ tag host mặc định | Dùng khi đã có tag định danh riêng hoặc muốn schema nhất quán |

### 2.1. Hiểu quan hệ giữa interval, batch và buffer

Giả sử một agent thu 500 metrics mỗi 10 giây, flush mỗi 10 giây:

- Mỗi chu kỳ tạo khoảng 500 metrics.
- `metric_batch_size = 1000` cho phép một batch chứa đủ lượng đó.
- `metric_buffer_limit = 10000` cho mỗi output có thể giữ khoảng 20 chu kỳ ở mức 500 metrics/chu kỳ, nếu không có yếu tố khác làm thay đổi số metrics.

Đây chỉ là **ước lượng số lượng**, không phải bảo đảm lưu được 200 giây dữ liệu trong mọi tình huống. Metric có thể tăng đột biến, processor/aggregator có thể nhân hoặc giảm số metrics, và buffer có thể bị đầy trước khi output phục hồi.

Nếu output chậm:

1. Telegraf tiếp tục thu metrics trong khi còn chỗ buffer.
2. Output được thử gửi lại theo cơ chế của plugin.
3. Khi buffer đầy, metrics mới có thể bị loại bỏ; log sẽ cho biết output đang không theo kịp.
4. Tăng buffer chỉ kéo dài thời gian chịu gián đoạn, đồng thời tăng RAM; cần khắc phục nguyên nhân output chậm hoặc thiết kế hàng đợi bền vững ở tầng khác nếu yêu cầu không mất dữ liệu.

**Không đặt `metric_buffer_limit` quá thấp so với batch size**, vì output có thể không tích lũy đủ metrics để tạo batch như mong muốn. Cũng không đặt buffer rất lớn mà không dự toán RAM cho số lượng agent và output.

### 2.2. Chọn interval theo loại dữ liệu

| Nguồn | Interval minh họa | Cần cân nhắc |
| --- | --- | --- |
| CPU/memory máy chủ | 10s | Chi phí đọc thấp, đủ cho dashboard vận hành |
| Dung lượng filesystem | 1m | Thường không cần đọc mỗi giây |
| Cảm biến nhiệt độ chậm | Theo cadence của sensor, ví dụ 30s | Không tạo mẫu giả giữa hai lần đo |
| Hàng đợi message | 5s–10s | Cân đối API rate và khả năng phát hiện backlog |
| Sự kiện phát sinh tức thời | Theo event source, không nhất thiết poll theo interval | Cần phân biệt event-driven với polling |

Interval ngắn không tự làm dữ liệu chính xác hơn. Nếu nguồn chỉ cập nhật mỗi phút, poll mỗi giây có thể lặp lại cùng một giá trị. Nếu yêu cầu lưu từng event, hãy chọn input/plugin có khả năng nhận sự kiện thay vì giả lập bằng poll.

---

## 3. Khai báo Input: Chỉ thu thập những gì thực sự cần

Mỗi `[[inputs.<plugin>]]` là một instance input. Ví dụ máy Linux:

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "overlay"]

[[inputs.net]]
  interfaces = ["eth0", "ens*"]
~~~

Một số nguyên tắc:

- Bật đúng metric cần sử dụng. `percpu = true` tạo thêm chiều dữ liệu theo CPU core; chỉ bật khi dashboard cần phân tích từng core.
- Lọc filesystem/interface không liên quan để giảm metrics và cardinality.
- Kiểm tra tên interface thực tế trên máy đích; không sao chép `eth0` từ máy mẫu nếu máy chạy `ens160`.
- Input plugin có thể yêu cầu quyền OS, package hoặc endpoint riêng. Cấu hình đúng TOML không đảm bảo plugin có quyền đọc nguồn.
- Với plugin chạy trên nhiều hệ điều hành, options có thể khác; đối chiếu trang plugin theo phiên bản Telegraf đang cài.

### 3.1. Một plugin, nhiều instance

Có thể khai báo nhiều instance cùng loại khi cần hai endpoint hoặc hai bộ lọc:

~~~toml
[[inputs.http]]
  urls = ["https://api-a.example.net/metrics"]
  method = "GET"
  timeout = "5s"

[[inputs.http]]
  urls = ["https://api-b.example.net/metrics"]
  method = "GET"
  timeout = "5s"
~~~

Hai instance tạo metrics từ hai nguồn. Nếu chúng tạo cùng measurement/tag/timestamp, cần xem xét định danh nguồn để tránh va chạm hoặc khó phân biệt. Không dựa vào tên file cấu hình để tạo tag tự động; khai báo chiều nguồn rõ trong metric hoặc processor.

### 3.2. Kiểm tra plugin options trước khi viết cấu hình

Telegraf có nhiều plugin và options thay đổi theo release. Trên máy đã cài đúng binary:

~~~bash
telegraf --version
telegraf --usage cpu
telegraf --usage mem
telegraf --usage influxdb_v2
~~~

`--usage` hiển thị hướng dẫn cấu hình cho plugin có trong binary. Nếu plugin không tồn tại trong bản build hoặc tên sai, không nên copy options từ một bài hướng dẫn cho bản khác. Kiểm tra plugin directory và release tương ứng trước khi triển khai.

---

## 4. Processor và Aggregator: Đặt xử lý ở đúng nơi

### 4.1. Processor thay đổi metrics trước khi output

Processor có thể rename measurement/field, đổi kiểu, thêm tag, lọc hoặc biến đổi metric. Ví dụ đổi tên một field để tên nhất quán:

~~~toml
[[processors.rename]]
  [[processors.rename.replace]]
    measurement = "cpu"
    field = "usage_user"
    dest = "cpu_user_pct"
~~~

Chỉ bật processor khi có mục tiêu schema rõ. Nếu dashboard đang đọc `usage_user`, đổi tên thành `cpu_user_pct` sẽ làm query cũ không còn khớp. Khi cần thay đổi, có thể chạy song song field cũ/mới trong thời gian chuyển đổi hoặc cập nhật consumer theo kế hoạch.

### 4.2. Aggregator tạo metric tổng hợp

Aggregator nhận metrics theo cửa sổ hoặc quy tắc plugin và phát ra metric mới. Ví dụ aggregator `basicstats` có thể tạo thống kê cơ bản từ field numeric:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  drop_original = false
  stats = ["mean", "max", "min"]
~~~

Cấu hình aggregator phải được đối chiếu với phiên bản/plugin hiện hành; một số aggregator yêu cầu khai báo field hoặc metric selection. Hãy xác minh output bằng `--test`/`--once` và kiểm tra tên metric tổng hợp, timestamp và tags.

**Không nhầm aggregator của Telegraf với retention/downsampling tự động của InfluxDB.** Telegraf tạo metrics tổng hợp trước khi ghi; retention policy/bucket chỉ quản lý thời gian lưu, không tự tính mean/max.

### 4.3. Chú ý thứ tự xử lý

Về logic, luồng là input → processor → aggregator → output, nhưng plugin có thể có quy tắc ordering và option riêng. Nếu processor đổi tên field, aggregator cần tham chiếu tên sau biến đổi. Nếu aggregator drop original, dashboard không còn dữ liệu thô từ output đó. Hãy kiểm tra chính xác metric đầu ra trong môi trường thử nghiệm trước khi bật cấu hình production.

---

## 5. Output: Chọn đúng đích và cấu hình kết nối

### 5.1. Gửi tới InfluxDB 2.x OSS

Ví dụ output plugin:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
  timeout = "5s"
~~~

Các trường cần xác nhận:

| Option | Câu hỏi |
| --- | --- |
| `urls` | URL đúng host, port, HTTP/HTTPS và region chưa? |
| `token` | Token có quyền write đúng bucket không? |
| `organization` | Organization có tồn tại và đúng tên/ID không? |
| `bucket` | Bucket đúng retention và môi trường chưa? |
| `timeout` | Có phù hợp độ trễ mạng và endpoint không? |

Đối với InfluxDB 1.x, dùng output plugin `[[outputs.influxdb]]` với URL/database/retention policy phù hợp. Đối với InfluxDB 3, lựa chọn output phụ thuộc sản phẩm: Core/Enterprise có thể dùng output native v3 trên phiên bản Telegraf hỗ trợ, còn một số dịch vụ managed dùng API tương thích v2. Không thay URL của v2 bằng URL v3 rồi giữ nguyên các option mà không kiểm tra tài liệu plugin và sản phẩm.

### 5.2. Output file để quan sát metric

Khi chỉ muốn nhìn dữ liệu sau input/processor/aggregator:

~~~toml
[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
~~~

Output file hữu ích để xem metrics ở dạng LP. Trong chế độ `--once`, nếu cấu hình cả output file và output InfluxDB, Telegraf gửi metrics tới **cả hai output**. Hãy tránh để output thử nghiệm vô tình ghi vào production.

### 5.3. Nhiều output có nghĩa là fan-out

Có thể cấu hình đồng thời output file và output InfluxDB, hoặc hai endpoint khác nhau. Mỗi output có buffer riêng và có thể gặp lỗi độc lập. Nếu một output chậm, output còn lại vẫn có thể hoạt động; theo dõi log riêng của từng output. Không coi fan-out là cơ chế backup bền vững trừ khi đã thiết kế kiểm tra tính đầy đủ và khả năng replay.

---

## 6. Tách cấu hình thành nhiều file để dễ vận hành

Khi một agent có nhiều nguồn, một file duy nhất dễ dài và khó review. Telegraf hỗ trợ nạp một file chính cùng thư mục cấu hình bổ sung.

Ví dụ cấu trúc Linux:

~~~text
/etc/telegraf/
  telegraf.conf
  telegraf.d/
    10-input-host.conf
    20-input-http.conf
    30-processors.conf
    90-output-influx.conf
~~~

File chính giữ cấu hình chung:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
~~~

File `10-input-host.conf`:

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]
~~~

File `90-output-influx.conf`:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
~~~

Chạy:

~~~bash
telegraf \
  --config /etc/telegraf/telegraf.conf \
  --config-directory /etc/telegraf/telegraf.d \
  --test
~~~

`--config-directory` nạp các file cấu hình có phần mở rộng `.conf` trong thư mục chỉ định. Chỉ đặt các file cấu hình Telegraf hợp lệ ở đó; tránh đưa backup, file tạm hoặc bản cũ có đuôi `.conf` vào cùng thư mục vì chúng cũng có thể được nạp.

### 6.1. Nguyên tắc chia file

- Một file cho nhóm input liên quan, một file cho processor, một file cho output.
- Giữ `[agent]` trong file chính để tránh cấu hình chung bị lặp hoặc khó kiểm soát.
- Đặt tên file có thứ tự dễ đọc; tuy nhiên **không dùng tên file làm bảo đảm thứ tự xử lý plugin**.
- Không khai báo trùng output ngoài ý muốn; hai instance cùng endpoint có thể gửi dữ liệu trùng.
- Mỗi môi trường (dev/staging/prod) có cấu hình endpoint và secret riêng.
- Khi deploy, kiểm tra **tập file thực tế được nạp**, không chỉ file chính.

### 6.2. Nạp một file riêng để thử nghiệm

Có thể dùng `--config` trỏ trực tiếp tới file thử nghiệm:

~~~bash
telegraf --config ./telegraf-lab.conf --test
~~~

Khi chạy service, cần bảo đảm service sử dụng đúng đường dẫn cấu hình. Một lần chạy terminal với file lab không chứng minh service systemd/Windows đang nạp cùng file.

---

## 7. Biến môi trường và bảo vệ token

Không ghi token thật vào file cấu hình được commit. Telegraf hỗ trợ thay biến môi trường trong cấu hình:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.net"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
~~~

Trên Linux shell:

~~~bash
export INFLUX_TOKEN="token-value-from-secret-store"
telegraf --config telegraf.conf --test
~~~

Trên Windows PowerShell:

~~~powershell
$env:INFLUX_TOKEN = "token-value-from-secret-store"
telegraf.exe --config .\telegraf.conf --test
~~~

Các lưu ý vận hành:

- Biến phải tồn tại trong **environment của chính tiến trình Telegraf**. Biến được khai báo trong terminal tương tác không tự xuất hiện trong Windows service hoặc systemd unit.
- Nếu Telegraf chạy như service, cấu hình biến qua cơ chế service/secret manager của hệ điều hành; sau khi thay đổi cần restart service theo quy trình.
- Cấp token quyền tối thiểu, thường chỉ write vào bucket cần thiết.
- Hạn chế quyền đọc file cấu hình và log; tránh in token ra stdout/debug.
- Không truyền token thật qua command line nếu nó có thể xuất hiện trong process list hoặc shell history.
- Có thể dùng secret-store plugin nếu phiên bản và deployment hỗ trợ; xác minh plugin/config theo tài liệu release thay vì giả định mọi binary đều có.

**Kiểm tra an toàn:** trong log hoặc output cấu hình, chỉ xác nhận biến đã được resolve và kết nối được; không copy giá trị token vào ticket, chat hoặc báo cáo.

---

## 8. Quy trình kiểm tra trước khi gửi dữ liệu

Không có một lệnh duy nhất chứng minh toàn bộ pipeline đã tốt. Dùng các chế độ Telegraf theo mục tiêu khác nhau.

### 8.1. Kiểm tra phiên bản và hướng dẫn plugin

~~~bash
telegraf --version
telegraf --usage cpu
telegraf --usage influxdb_v2
~~~

Xác nhận binary là bản dự kiến và có plugin cần dùng. Nếu cấu hình được viết theo Telegraf 1.x mới nhưng server chạy bản cũ hơn, option mới có thể bị từ chối hoặc plugin không tồn tại.

### 8.2. `--test`: Thu thập thử và in metrics

~~~bash
telegraf --config telegraf.conf --test
~~~

`--test` gọi inputs để thu thập một lần và in metrics ra stdout. Đây là cách kiểm tra:

- Input plugin có khởi tạo và đọc được nguồn không.
- Metrics có xuất hiện không.
- Measurement, tags, fields và timestamp có hợp lý không.
- Processor có vô tình loại hết hoặc đổi tên sai không.

**Giới hạn quan trọng:** `--test` không chạy luồng output bình thường để xác nhận ghi tới InfluxDB. Thấy metrics trên màn hình **không chứng minh token, bucket, DNS, TLS hay quyền ghi đang đúng**.

Nếu không thấy metric, kiểm tra input plugin, quyền OS, endpoint nguồn, filter và thời gian chờ của input. Một số input cần thời gian hoặc sự kiện mới phát dữ liệu.

### 8.3. `--once`: Thu thập một lần và gửi qua output thật

~~~bash
telegraf --config telegraf.conf --once
~~~

`--once` chạy inputs một lần rồi flush metrics tới outputs đã cấu hình. Đây là bước kiểm tra tích hợp có tác dụng thật. Trước khi chạy:

1. Trỏ output tới database/bucket lab hoặc môi trường staging.
2. Đảm bảo input không tạo lượng metrics quá lớn.
3. Xác nhận token và đích ghi.
4. Chạy một lần, kiểm tra exit/log.
5. Query lại đúng time range ở InfluxDB để xác nhận dữ liệu thực sự đến nơi.

Nếu chạy với output production, `--once` **vẫn ghi dữ liệu thật**. Không dùng nó như lệnh “dry run”.

### 8.4. `--debug`: Quan sát tiến trình khi chạy liên tục

~~~bash
telegraf --config telegraf.conf --debug
~~~

Chế độ debug tăng thông tin log để điều tra plugin, batch, output và lỗi kết nối. Dùng trong thời gian ngắn và bảo vệ log vì thông tin vận hành có thể nhạy cảm. Sau khi xử lý, quay lại mức log bình thường.

### 8.5. So sánh các chế độ

| Lệnh | Input được chạy | Output được gọi theo luồng bình thường | Mục tiêu |
| --- | --- | --- | --- |
| `telegraf --version` | Không | Không | Xác nhận binary |
| `telegraf --usage <plugin>` | Không | Không | Xem options plugin |
| `telegraf --test` | Có, một lần | **Không** | Xem metrics trước khi gửi |
| `telegraf --once` | Có, một lần | **Có** | Kiểm tra ghi thật |
| `telegraf --debug` | Có, liên tục | Có | Điều tra vận hành |

`--test` và `--once` không thay thế lẫn nhau. Nếu muốn kiểm tra nội dung metric, dùng test; nếu muốn xác minh output end-to-end, dùng once với đích an toàn.

---

## 9. Kiểm tra metric trước khi gửi: Đọc đúng output

Giả sử `--test` in ra:

~~~text
cpu,cpu=cpu-total,host=edge-01 usage_idle=91.2,usage_system=3.4,usage_user=5.4 1765000000000000000
mem,host=edge-01 available=4294967296i,used_percent=37.5 1765000000000000000
~~~

Trước khi gửi, kiểm tra:

| Kiểm tra | Ví dụ đạt | Ví dụ cần xem lại |
| --- | --- | --- |
| Measurement | `cpu`, `mem` | Tên động thay đổi mỗi lần chạy |
| Tag host | `host=edge-01` ổn định | Host trống hoặc sai máy |
| Tag CPU | `cpu=cpu-total` khi cần tổng | Mỗi lần xuất hiện một giá trị không mong muốn |
| Field type | `available` integer, `used_percent` float | Field số bị đổi thành string |
| Timestamp | Gần thời gian đo | Năm 1970 hoặc tương lai do precision |
| Số metrics | Phù hợp số input/thiết bị | Tăng đột biến vì bật `percpu` hoặc duplicate input |
| Processor | Tên/field đúng hợp đồng | Field bị drop hoặc rename ngoài dự kiến |

Nếu `--test` in Line Protocol, đây là cách kiểm tra **đầu ra sau input và processor/aggregator**. Tập trung xác nhận cấu hình Telegraf tạo ra metric như dự kiến.

### 9.1. Đếm metrics và phát hiện thiếu nguồn

Với 4 interface mạng, `inputs.net` có thể tạo nhiều metric theo interface. Nếu cấu hình chỉ định `interfaces = ["eth0"]` mà host thật chỉ có `ens160`, input có thể không trả metrics như mong đợi. Trước khi sửa output, kiểm tra chính nguồn và filter.

Với CPU, `percpu = true` có thể tạo metric cho từng core và metric tổng. Nếu dashboard chỉ cần tổng CPU, `percpu = false`, `totalcpu = true` giúp giảm số metrics. Đây là một ví dụ giảm lượng dữ liệu ngay từ cấu hình input.

### 9.2. Xác minh output bằng một lần ghi

Sau `--once`, xác minh trên InfluxDB:

- Query đúng database/bucket.
- Chọn khoảng thời gian vừa chạy, không dùng time range lịch sử cũ.
- Kiểm tra measurement và tag host/device.
- Đếm một field cụ thể để tránh nhầm số dòng với số point.
- Đối chiếu thời gian ghi và cadence input.
- Nếu output trả lỗi, xem status và body/log; HTTP 204 chỉ áp dụng cho những write API có hợp đồng trả 204.

Một lần chạy không có lỗi chưa chứng minh agent sẽ chịu được mất mạng 10 phút hoặc tải tăng gấp 10. Sau xác minh cơ bản, cần chạy soak test phù hợp và quan sát buffer/output.

---

## 10. Cấu hình mẫu hoàn chỉnh cho máy chủ Linux

Ví dụ sau thu CPU, memory và disk, thêm output file để quan sát và output InfluxDB 2.x để ghi. Dùng trong **lab/staging**; nếu thêm hai output, metrics được fan-out tới cả hai.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "10s"
  flush_jitter = "2s"
  precision = "1s"
  hostname = "edge-gateway-01"
  omit_hostname = false

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "overlay"]

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
  timeout = "5s"
~~~

Quy trình thử:

~~~bash
# 1. Xem metrics đầu ra; không gửi output plugin
telegraf --config ./telegraf.conf --test

# 2. Gửi một lần tới các output đã cấu hình
telegraf --config ./telegraf.conf --once

# 3. Khi cần điều tra chi tiết, chạy tiến trình debug riêng
telegraf --config ./telegraf.conf --debug
~~~

Trong bước 1, `--test` giúp xác nhận metrics. Trong bước 2, output file và InfluxDB đều nhận metrics theo cấu hình. Không chạy `--once` nếu bạn không muốn ghi vào bucket đang cấu hình.

### 10.1. Tách output production khỏi bước thử

Một cách an toàn là có file `telegraf-lab.conf` dùng output file hoặc bucket lab, còn file production chỉ được service nạp sau khi đã kiểm tra. Không dùng chung token production trong file lab nếu không cần.

Ví dụ cấu hình output lab:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_LAB_TOKEN}"
  organization = "factory_lab"
  bucket = "telegraf_test"
~~~

Đổi cấu hình input/processor không nhất thiết phải đổi output; giữ ranh giới này giúp kiểm thử metric mà không ghi nhầm vào dữ liệu vận hành.

---

## 11. Chạy Telegraf như service và kiểm tra cấu hình đang thực thi

Chạy terminal thủ công và chạy service là hai bối cảnh khác nhau. Service có thể dùng binary, config path, environment, user và working directory khác.

### 11.1. Linux với systemd

Kiểm tra trạng thái:

~~~bash
systemctl status telegraf
~~~

Theo dõi log:

~~~bash
journalctl -u telegraf -f
~~~

Sau khi thay config hoặc environment, restart theo quy trình vận hành:

~~~bash
sudo systemctl restart telegraf
~~~

`systemctl status` xác nhận service còn chạy; `journalctl` cho biết plugin có lỗi khi khởi tạo/ghi không. Đừng giả định lệnh terminal `export INFLUX_TOKEN=...` đã truyền vào service systemd. Environment cho service phải được cấu hình theo unit/drop-in hoặc secret mechanism phù hợp, rồi reload/restart theo quy trình của máy.

### 11.2. Windows service

Trên Windows, xác nhận service Telegraf đang dùng đúng executable và tham số config. Dùng Services hoặc công cụ quản trị service để kiểm tra trạng thái; xem Event Viewer/log path được cấu hình. Nếu chạy thử bằng PowerShell, biến `$env:INFLUX_TOKEN` chỉ có trong process con từ cửa sổ đó, không tự áp dụng cho Windows service đã chạy trước đó.

### 11.3. Xác nhận config path và config fragments

Khi service không nhận cấu hình mới:

- Kiểm tra tham số `--config` và `--config-directory`.
- Xác nhận file có quyền đọc bởi service account.
- Kiểm tra file fragment có phần mở rộng `.conf` và cú pháp TOML hợp lệ.
- Xác nhận service đã restart và process mới đang chạy.
- Xem log khởi động để biết plugin nào được nạp.

Một file hợp lệ ở thư mục người dùng không chứng minh service có quyền đọc file đó.

---

## 12. Lỗi cấu hình thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra |
| --- | --- | --- |
| `Error parsing ...` | TOML sai cú pháp, dấu nháy/ngoặc hoặc type sai | Chạy `--test`, xem tên file và dòng lỗi |
| Biến môi trường rỗng | Biến chưa có trong environment của process | Kiểm tra môi trường service và tên biến |
| Input không sinh metrics | Plugin không có quyền, sai endpoint/interface, filter quá hẹp | Dùng `--usage`, chạy `--test`, xem log input |
| `--test` có metrics nhưng InfluxDB không có dữ liệu | `--test` không gọi output bình thường | Chạy `--once` với bucket lab, đọc lại |
| `401` hoặc `403` | Token sai, hết hạn hoặc thiếu quyền | Xác minh token và quyền write bucket |
| DNS/TLS/timeout | Sai host, CA, proxy, firewall hoặc timeout | Kiểm tra network từ chính host chạy Telegraf |
| Output queue/buffer đầy | Đích chậm hoặc mất kết nối kéo dài | Xem log output, batch, buffer, throughput |
| Field type conflict | Nguồn gửi cùng field với kiểu khác nhau | Chuẩn hóa type trước output; kiểm tra schema đích |
| Timestamp ở năm 1970/tương lai | Precision/timezone sai | Xác nhận event time và đơn vị |
| Metrics nhân đôi | Nạp hai config fragments cùng input hoặc hai agent chạy song song | Kiểm tra service/process và tập config được nạp |
| Dashboard không thấy host mới | Hostname bị omit, tag filter sai hoặc input không có tag | Xem metric `--test` và query theo time range |
| Sau restart plugin cũ vẫn hoạt động | Service nạp config khác hoặc restart thất bại | Kiểm tra process args, service status và startup log |

### 12.1. Một trình tự điều tra ngắn

1. Xác nhận đúng binary và version: `telegraf --version`.
2. Xác nhận đúng file config: đường dẫn `--config`, thư mục `--config-directory`.
3. Kiểm tra options plugin: `telegraf --usage <plugin>`.
4. Chạy `--test` để xác nhận input và metric.
5. Nếu metric đúng, chạy `--once` vào đích lab để kiểm tra output.
6. Query lại InfluxDB và kiểm tra timestamp, measurement, tags, fields.
7. Nếu chỉ lỗi khi service chạy, so sánh environment, user, quyền file, network và service arguments.

Không đổi đồng thời input, processor, output, token và interval trong một lần điều tra; thay từng yếu tố để biết lỗi được sửa ở đâu.

---

## 13. Checklist trước khi phát hành cấu hình

### Cấu trúc và phiên bản

- [ ] Đã xác nhận phiên bản Telegraf và plugin tồn tại trong binary.
- [ ] `[agent]` được khai báo một lần trong cấu hình tổng hợp.
- [ ] Mỗi input/processor/aggregator/output có đúng cú pháp `[[...]]`.
- [ ] File fragment nằm đúng thư mục và chỉ chứa cấu hình cần nạp.
- [ ] Không có hai instance/plugin/service chạy trùng ngoài chủ đích.

### Thu thập và xử lý

- [ ] Input có quyền truy cập nguồn và filter đúng interface/endpoint.
- [ ] Interval phù hợp cadence nguồn.
- [ ] Processor không làm mất field/tag mà consumer đang cần.
- [ ] Aggregator tạo đúng thống kê, cửa sổ và timestamp nếu được dùng.
- [ ] `--test` sinh metrics đúng measurement, tags, fields và time.

### Gửi và vận hành

- [ ] Output đúng host, scheme, org, bucket/database và API của sản phẩm.
- [ ] Token không nằm trong source công khai và có quyền tối thiểu.
- [ ] `--once` đã chạy thành công với đích lab/staging.
- [ ] Đã query lại InfluxDB để xác nhận end-to-end.
- [ ] Batch, buffer, flush và timeout phù hợp tải thực.
- [ ] Service account có quyền đọc file và nhận environment variables.
- [ ] Đã có log/monitoring cho output errors, buffer, drops và service restarts.
- [ ] Có bản cấu hình trước đó và kế hoạch rollback.

**Nguyên tắc vận hành:** Cấu hình chỉ được xem là sẵn sàng khi cả ba lớp đều đạt: **Telegraf nạp đúng cấu hình**, **input tạo đúng metrics**, và **output gửi được tới đúng đích**. `--test` xác minh lớp thu thập; `--once` với môi trường thử nghiệm xác minh đường ghi; log service xác minh tiến trình thực tế đang chạy đúng file và quyền.

## Tài liệu tham khảo chính thức

1. [Telegraf — Configuration options](https://docs.influxdata.com/telegraf/v1/configuration/) — cấu trúc cấu hình, agent, config file và plugin.
2. [Telegraf — Command line options](https://docs.influxdata.com/telegraf/v1/commands/) — `--config`, `--config-directory`, `--test`, `--once`, `--debug`, `--usage`.
3. [Telegraf — Input plugins](https://docs.influxdata.com/telegraf/v1/plugins/#input-plugins) — danh mục plugin thu thập.
4. [Telegraf — Processor plugins](https://docs.influxdata.com/telegraf/v1/plugins/#processor-plugins) — biến đổi/lọc metrics.
5. [Telegraf — Aggregator plugins](https://docs.influxdata.com/telegraf/v1/plugins/#aggregator-plugins) — tổng hợp metrics.
6. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/plugins/#output-plugins) — đích gửi metrics.
7. [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — cấu hình token, org, bucket.
8. [Telegraf — File output](https://docs.influxdata.com/telegraf/v1/output-plugins/file/) — quan sát metrics/Line Protocol.
9. [Telegraf — Environment variables](https://docs.influxdata.com/telegraf/v1/configuration/#environment-variables) — thay biến môi trường trong config.
10. [Telegraf — Installation](https://docs.influxdata.com/telegraf/v1/installation/) — cài đặt và chạy agent theo hệ điều hành.
