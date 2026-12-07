# Kiểm soát tốc độ gửi, bộ đệm và áp lực ngược

## Mục tiêu: giữ luồng ghi ổn định khi tải tăng hoặc đích ghi chậm

Một hệ thống giám sát có thể thu thập CPU mỗi 10 giây, nhiệt độ cảm biến mỗi phút và sự kiện thiết bị ngay khi phát sinh. Khi mọi thứ bình thường, dữ liệu được gửi đến InfluxDB đều đặn. Nhưng nếu có hàng nghìn agent cùng flush vào một thời điểm, mạng chậm, server đang persist dữ liệu hoặc API tạm từ chối write, **tốc độ dữ liệu đi vào** có thể lớn hơn **tốc độ đích ghi xử lý**. Hàng đợi sẽ tăng, độ trễ sẽ dài ra và cuối cùng dữ liệu có thể bị loại bỏ.

Trong module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, bài này tập trung vào ba cơ chế vận hành:

1. **Tốc độ gửi (write rate):** điều tiết tần suất thu thập, kích thước batch, thời gian flush và số request đồng thời.
2. **Bộ đệm (buffer):** giữ các metric đang chờ gửi thành công, tính dung lượng cần thiết và lựa chọn bộ đệm RAM hay đĩa.
3. **Áp lực ngược (backpressure):** phản ứng khi server/network không theo kịp, tôn trọng mã HTTP, retry có kiểm soát và giảm tải ở nguồn khi cần.

Telegraf được dùng làm ví dụ chính vì nó có sẵn input, processor, aggregator, output và cơ chế buffer. Những nguyên tắc tương tự áp dụng cho SDK, ứng dụng tự ghi Line Protocol và message queue. Bài không đi sâu vào thiết kế schema, cấu hình retention, truy vấn hay cài đặt Docker; chỉ dùng chúng làm ngữ cảnh để minh họa đường ghi.

Sau bài học, bạn có thể tính thời gian chịu đựng một đợt gián đoạn, chọn batch/flush phù hợp, nhận ra buffer sắp đầy, xử lý HTTP 400/413/429/503 và phân biệt **buffer của Telegraf** với **write buffer/WAL của InfluxDB**.

## 1. Nhìn luồng ghi như một hệ thống hàng đợi

```mermaid
flowchart LR
    A["Nguồn dữ liệu<br/>CPU / sensor / events"] --> B["Telegraf inputs"]
    B --> C["Processor / aggregator<br/>lọc, chuẩn hóa, tổng hợp"]
    C --> D["Output buffer<br/>RAM hoặc disk WAL"]
    D --> E["Batch + serialize<br/>Line Protocol / gzip"]
    E --> F["HTTP write API"]
    F --> G["InfluxDB write path<br/>validate / WAL / persist"]
    G --> H["HTTP response"]
    H -->|"204 / accepted"| I["Xóa metric khỏi buffer"]
    H -->|"429 / 503 / timeout"| J["Giữ lại và retry có kiểm soát"]
    H -->|"400 / invalid point"| K["Phân tích lỗi / sửa hoặc quarantine"]
    J --> D
```

Mỗi tầng có đơn vị đo khác nhau:

| Tầng | Đại lượng cần theo dõi | Ý nghĩa |
|---|---|---|
| Input | metric/giây hoặc message/giây | Tốc độ nguồn tạo dữ liệu |
| Telegraf output buffer | metric đang chờ | Khối lượng backlog cục bộ |
| Batch | metric/request và byte/request | Khối lượng gửi trong một HTTP request |
| HTTP | request/giây, độ trễ, status code | Mức độ đáp ứng của endpoint |
| InfluxDB 3 WAL buffer | write request đang chờ WAL flush | Áp lực ở phía server, không phải số point |
| Storage/persistence | WAL flush, snapshot, thời gian ghi | Tốc độ hoàn tất công việc lưu trữ |

**Không dùng lẫn các đơn vị.** `metric_batch_size` trong Telegraf đếm **Telegraf metrics**; khuyến nghị batch của InfluxDB 3 Core đo **dòng Line Protocol hoặc byte**; `wal-max-buffered-writes` của InfluxDB 3 đo **số write request đang chờ WAL flush**. Một request có thể chứa nhiều point, vì vậy ba con số này không thể thay thế cho nhau.

### 1.1. Producer rate và consumer rate

Ký hiệu:

- `λ` (lambda): tốc độ metric đi vào, đơn vị metric/giây.
- `μ` (mu): tốc độ đích ghi xử lý thành công, cùng đơn vị.
- `Q`: số metric đang chờ trong buffer.
- `B`: dung lượng tối đa của buffer, tính bằng metric.

Khi `λ ≤ μ` trong thời gian đủ dài, hệ thống có thể xử lý hết dữ liệu và hàng đợi ổn định. Khi `λ > μ`, backlog tăng gần đúng theo:

\[
\Delta Q = (\lambda - \mu) \times t
\]

Nếu server ngừng nhận write hoàn toàn (`μ = 0`), buffer tăng theo `λ × t`. Một buffer hữu hạn chỉ **mua thời gian** cho hệ thống phục hồi; nó không làm cho một workload quá tải kéo dài trở nên ổn định.

### 1.2. Ví dụ tính dung lượng cần thiết

Giả sử một Telegraf agent thu thập trung bình **800 metrics/giây**. Bạn muốn chịu được một lần mất kết nối **60 giây** mà không làm tràn buffer:

\[
B_{\min} = 800 \times 60 = 48\,000\ \text{metrics}
\]

Chọn giới hạn minh họa `metric_buffer_limit = 60\,000` để có phần dự phòng cho dao động tải. Nếu hệ thống có nhiều output, **mỗi output có buffer riêng**, nên cần tính dung lượng và RAM/đĩa cho từng output.

Sau khi kết nối phục hồi, giả sử InfluxDB nhận ổn định `1\,200 metrics/giây` trong khi nguồn vẫn tiếp tục phát `800 metrics/giây`. Tốc độ xả backlog là:

\[
\mu-\lambda = 1\,200 - 800 = 400\ \text{metrics/giây}
\]

Backlog 48.000 metrics sẽ cần khoảng:

\[
T_{\text{drain}} = \frac{48\,000}{400} = 120\ \text{giây}
\]

Nếu sau phục hồi đích ghi chỉ xử lý được đúng 800 metrics/giây, buffer **không thể xả backlog** vì toàn bộ năng lực chỉ đủ phục vụ dữ liệu mới. Muốn hết backlog, cần tạm tăng năng lực ghi, giảm tốc độ nguồn hoặc chủ động xử lý dữ liệu tồn.

## 2. Batch, flush interval và jitter

Telegraf giữ metric ở buffer của từng output. Nó gửi tối đa `metric_batch_size` metrics mỗi batch khi `flush_interval` đến hạn, **hoặc sớm hơn khi batch đã đầy**. Các tùy chọn này tác động trực tiếp đến số request, độ trễ và kích thước payload.

| Tùy chọn | Điều khiển | Tăng quá mức có thể gây |
|---|---|---|
| `metric_batch_size` | Số metric tối đa trong một write | Payload lớn, độ trễ retry lớn, request có thể vượt giới hạn server/proxy |
| `flush_interval` | Thời gian tối đa giữa các lần flush | Flush quá dày làm tăng request overhead; quá thưa làm tăng độ trễ |
| `flush_jitter` | Ngẫu nhiên hóa thời điểm flush | Giá trị quá lớn làm thời gian gửi không đều |
| `metric_buffer_limit` | Số metric chưa gửi được giữ trong output | Dùng RAM lớn nếu buffer memory; buffer đầy có thể drop dữ liệu |

### 2.1. Cách batch ảnh hưởng số request

Giả sử nguồn phát `800 metrics/giây`, `metric_batch_size = 4\,000` và `flush_interval = 5s`:

- Sau khoảng 5 giây, nguồn tạo khoảng 4.000 metrics.
- Telegraf có thể flush batch đầy trước khi đến thời điểm flush kế tiếp.
- Nếu tải giảm, batch không đầy vẫn được gửi khi đến `flush_interval`.
- Nếu batch đầy sớm, Telegraf gửi ngay; không phải chờ hết chu kỳ.

Với batch đầy 4.000 metrics, tải 800 metrics/giây tạo xấp xỉ một request mỗi 5 giây. Đây là phép ước lượng; số byte thực tế còn phụ thuộc số fields, tags, độ dài chuỗi và encoding.

### 2.2. Chọn batch theo sản phẩm InfluxDB

Không có một batch size tối ưu cho mọi thế hệ:

| Sản phẩm/tài liệu | Khuyến nghị được công bố | Cách áp dụng |
|---|---|---|
| **InfluxDB 3 Core** | Khoảng **10.000 dòng Line Protocol hoặc 10 MB**, ngưỡng nào đạt trước thì dừng batch | Đo cả số dòng lẫn byte; không gửi batch lớn hơn giới hạn HTTP proxy |
| **InfluxDB 1 OSS** | Tài liệu write khuyến nghị khoảng **5.000–10.000 points** mỗi batch | Dùng làm mốc khởi đầu cho v1, rồi benchmark trên máy thật |
| **InfluxDB 2 OSS/Cloud** | Tùy server, Cloud quota, payload và client | Thử tăng dần; theo dõi 413, 429, latency và throughput |

Telegraf mặc định chuyển một metric thành một biểu diễn Line Protocol tương ứng, nhưng số byte của metric có thể rất khác nhau. Một metric có nhiều tag/field string dài có thể chiếm nhiều byte hơn một metric chỉ có vài số đo. Vì vậy **đừng chọn batch chỉ theo số metric**; kiểm tra kích thước payload đại diện và giới hạn của endpoint/proxy.

### 2.3. Jitter để tránh nhiều agent cùng flush một lúc

Nếu 500 máy chủ đều thu thập ở mốc giây tròn và flush ngay cùng một thời điểm, InfluxDB có thể nhận một đợt burst lớn dù tốc độ trung bình cả phút không cao. `flush_jitter` phân tán các lần flush của từng agent; `collection_jitter` phân tán thời điểm input thu thập.

Ví dụ:

```toml
[agent]
  interval = "10s"
  collection_jitter = "2s"
  flush_interval = "5s"
  flush_jitter = "2s"
```

Các giá trị trên chỉ là **điểm bắt đầu minh họa**, không phải cấu hình bắt buộc. Khi chọn jitter, tính cả độ trễ chấp nhận được của dashboard/cảnh báo; không để jitter lớn đến mức dữ liệu đến sau cửa sổ tổng hợp.

## 3. Cấu hình Telegraf để điều tiết write

Ví dụ dưới đây dành cho **InfluxDB 3 Core/Enterprise** với Telegraf v1 và plugin `outputs.influxdb_v3`. Database `lab_metrics` đã được tạo, token lấy từ secret store hoặc biến môi trường.

```toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  flush_jitter = "1s"
  metric_batch_size = 5000
  metric_buffer_limit = 50000
  # memory là mặc định; disk được giải thích ở mục 4.
  buffer_strategy = "memory"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "lab_metrics"
```

Giải thích:

- Input CPU và memory thu thập theo chu kỳ; output v3 nhận các metric qua buffer riêng.
- `metric_batch_size = 5000` đặt trần số metric trong một write của output.
- `flush_interval = 5s` đặt thời gian tối đa giữa hai lần flush; batch đầy có thể được gửi sớm hơn.
- `metric_buffer_limit = 50000` đặt sức chứa minh họa của buffer output; với tải 800 metrics/giây, dung lượng tương ứng khoảng 62,5 giây nếu không gửi được.
- `buffer_strategy = "memory"` giữ metric trong RAM. Nếu buffer đầy, Telegraf bỏ metric cũ nhất để nhường chỗ cho dữ liệu mới.

**Không sao chép mù các con số này vào production.** Đo tải thực, số output, kích thước metric, RAM, yêu cầu chịu outage và độ trễ chấp nhận được trước khi chốt.

### 3.1. Giảm tải trước khi tăng buffer

Khi đích ghi không theo kịp, kiểm tra dữ liệu nào thực sự cần lưu:

- Tăng `interval` của input ít quan trọng (ví dụ CPU từ 1 giây lên 10 giây) để giảm số mẫu.
- Dùng `namepass`/`namedrop`, `tagpass`/`tagdrop` hoặc `fieldinclude`/`fieldexclude` để lọc metric không cần thiết.
- Dùng aggregator khi nghiệp vụ chỉ cần trung bình/min/max theo cửa sổ; xác nhận có được phép bỏ mẫu gốc hay không.
- Tránh thu thập trùng cùng một metric từ nhiều input/agent mà không có lý do.
- Dùng gzip khi payload có nhiều văn bản lặp; đo CPU nén/giải nén và băng thông sau khi bật.

Giảm tải ở đầu vào thường tốt hơn tăng buffer mãi, vì buffer chỉ trì hoãn thời điểm phải xử lý backlog.

## 4. Chọn buffer RAM hay buffer đĩa

Mỗi Telegraf output có **buffer độc lập** để giữ metric đang chờ write thành công. Khi endpoint không truy cập được, Telegraf giữ batch và thử gửi lại ở lần flush tiếp theo. Cách buffer phụ thuộc `buffer_strategy` ở cấp agent.

| Chiến lược | Cơ chế | Ưu điểm | Giới hạn/rủi ro |
|---|---|---|---|
| `memory` (mặc định) | Giữ metric trong RAM | Đơn giản, nhanh, ít phụ thuộc filesystem | Telegraf dừng/crash thì metric đang chờ mất; buffer đầy sẽ drop metric cũ nhất |
| `disk` | Mỗi output ghi buffer xuống write-ahead log trong `buffer_directory` | Có thể khôi phục metric đang chờ sau khi Telegraf restart | Tính năng còn được tài liệu mô tả là **experimental**; không tự giới hạn dung lượng đĩa |

### 4.1. Bật disk buffer

Trong cùng section `[agent]` của cấu hình, thay chiến lược RAM bằng:

```toml
[agent]
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
```

`buffer_directory` phải nằm trên filesystem **bền vững**, có quyền ghi cho user chạy Telegraf và có đủ dung lượng. Mỗi output tạo một thư mục con riêng. Sau khi restart, Telegraf gửi các entry cũ trong buffer trước khi chuyển sang metric mới.

**Disk buffer không phải kho lưu vô hạn.** Tài liệu Telegraf nêu disk usage không được tự giới hạn; nếu server ngừng lâu, dữ liệu tiếp tục được ghi vào đĩa cho đến khi filesystem cạn. Hãy đặt quota/giới hạn ở tầng filesystem hoặc volume, giám sát dung lượng trống và có cảnh báo sớm. Không đặt buffer trên thư mục tạm bị xóa khi reboot/container recreate.

Với disk-based buffer, một số thống kê như `buffer_limit` không còn mang ý nghĩa giới hạn như ở RAM; `buffer_fullness` có thể vượt 100%. Theo dõi **dung lượng filesystem**, `buffer_size`, lỗi ghi đĩa và khả năng xả backlog sau phục hồi.

### 4.2. Buffer không đồng nghĩa đảm bảo giao hàng đầu-cuối

Với input kiểu polling như CPU/RAM, Telegraf tạo metric mới theo chu kỳ. Nếu buffer đầy và metric cũ bị loại bỏ, nguồn thường không phát lại đúng mẫu đã mất.

Với nguồn queue như MQTT/Kafka/AMQP, **tracking metrics** có thể giữ thông điệp chưa được chuyển qua output và chỉ acknowledge về input sau khi metric được chuyển giao. Khi Telegraf hoặc host dừng trước khi hoàn tất, message chưa ack có thể được queue gửi lại. Tuy nhiên:

- Acknowledgment tracking chỉ áp dụng cho **internal plugins** theo tài liệu Telegraf; external plugins có thể ack bất kể kết quả output.
- Tracking metrics không tự tạo cam kết exactly-once xuyên suốt queue, Telegraf, mạng và InfluxDB.
- Khi retry, cùng một sự kiện có thể được phát lại; ứng dụng cần thiết kế định danh/idempotency phù hợp và kiểm tra hành vi ghi trùng theo thế hệ InfluxDB.

Nếu sự kiện phải được bảo toàn, dùng queue bền vững với retention/ack phù hợp, cấu hình tracking metrics cho input được hỗ trợ và kiểm tra cả đường xử lý sau restart. Đừng dựa riêng vào một buffer RAM của Telegraf.

## 5. Hiểu áp lực ngược từ phản hồi InfluxDB

Khi server nhận write, nó có thể chấp nhận toàn bộ batch, từ chối một phần hoặc tạm thời không nhận thêm. **Mã HTTP và response body quyết định cách xử lý tiếp theo**; không retry tất cả lỗi theo cùng một cách.

### 5.1. Các phản hồi thường gặp

| HTTP status | Ý nghĩa thường gặp | Hành động phía sender |
|---|---|---|
| `204 No Content` | Toàn bộ batch được InfluxDB 3 Core ingest | Đánh dấu batch đã gửi thành công và giải phóng buffer tương ứng |
| `400 Bad Request` | Một phần hoặc toàn bộ point bị từ chối (Line Protocol, field type, timestamp/retention...) | Đọc response body, xác định dòng lỗi; sửa hoặc quarantine dữ liệu sai, không retry nguyên batch không đổi |
| `401 Unauthorized` / `403 Forbidden` | Token thiếu/sai hoặc không có quyền | Sửa credential/quyền; retry liên tục không giải quyết được |
| `404 Not Found` | Database/organization/bucket/endpoint không tồn tại hoặc sai tên | Sửa đích ghi, không retry mù |
| `413 Request Entity Too Large` | Payload vượt giới hạn request của server/proxy | Giảm số dòng/byte mỗi batch hoặc chia batch |
| `429 Too Many Requests` | Rate quota hoặc buffer giới hạn; ý nghĩa phụ thuộc sản phẩm | Tôn trọng `Retry-After` nếu có; nếu Core 3.12 báo WAL buffer full thì chờ ngắn và retry có backoff |
| `503 Service Unavailable` | Server tạm thời không thể nhận write | Tôn trọng `Retry-After`, giảm concurrency/tốc độ và thử lại có backoff |
| Timeout / mất kết nối | Không nhận được phản hồi; chưa biết chắc server đã ingest hay chưa | Không tăng tốc retry; kiểm tra tính idempotent, log và query đối soát |

**Đặc biệt với InfluxDB 3 Core:** write API đồng bộ; `204` cho biết batch đã ingest, còn `400` có thể cho biết **một phần batch đã được ghi và có thể query được**. Response body mô tả point bị reject (tối đa 100 point chi tiết). Vì thế, không được mặc định `400` nghĩa là không có gì được lưu.

### 5.2. 429 không có cùng nguyên nhân trên mọi sản phẩm

- **InfluxDB 3 Core 3.12+** thực thi giới hạn `--wal-max-buffered-writes`. Khi số write request đang chờ WAL flush chạm ngưỡng, Core trả `429` với thông điệp buffer đầy và yêu cầu retry sau một khoảng ngắn. Đây là giới hạn **số request**, không phải số point hay số Telegraf metrics.
- **InfluxDB Cloud (TSM)** và **Cloud Serverless** có quota/rate limit riêng; `429` thường đi cùng header `Retry-After` cho biết số giây cần đợi.
- Không áp cách diễn giải một status code của Cloud cho mọi OSS/Enterprise, hoặc ngược lại. Đọc tài liệu của đúng endpoint/product và response body thực tế.

### 5.3. Retry có backoff và jitter

Khi lỗi là tạm thời, sender nên đợi trước khi gửi lại. Một chiến lược phổ biến là exponential backoff có jitter:

\[
d_n = \operatorname{random}(0,\ \min(d_{\max}, d_0 \times 2^n))
\]

Trong đó `d_0` là thời gian chờ ban đầu, `n` là số lần retry và `d_max` là trần. Nếu server gửi `Retry-After`, ưu tiên tuân thủ giá trị server yêu cầu (có thể cộng jitter sau thời điểm đó nếu chính sách cho phép).

Quy tắc vận hành:

1. **Không retry 401/403/404** như lỗi mạng; sửa token hoặc endpoint.
2. Với **413**, giảm batch bytes trước khi thử lại.
3. Với **400**, parse chi tiết rejected points; chỉ gửi lại dữ liệu đã sửa hoặc phần thực sự chưa được chấp nhận.
4. Với **429/503**, giảm request rate/concurrency, tôn trọng Retry-After hoặc chờ ngắn theo backoff.
5. Với timeout, lưu trạng thái request và dùng timestamp/identity ổn định để đối soát; không giả định request thất bại chỉ vì client mất response.
6. Đặt giới hạn số retry và chính sách quarantine/dead-letter cho dữ liệu không thể ghi; không để một batch lỗi vĩnh viễn chặn toàn bộ backlog.

### 5.4. Vì sao retry toàn bộ batch có thể tạo dữ liệu sai?

Nếu client gửi một batch gồm 1.000 dòng và server trả lỗi partial write, một số dòng đã được lưu. Nếu client gửi lại nguyên 1.000 dòng mà không đọc response:

- Dữ liệu hợp lệ có thể bị gửi lại.
- Point có cùng identity (measurement/table, tag set, timestamp) có hành vi ghi trùng phụ thuộc thế hệ/engine.
- Sự kiện có timestamp do server gán hoặc được tạo lại khi retry có thể xuất hiện như point mới.
- Field xung đột ở InfluxDB 3 Core không được giả định là luôn “last write wins”.

Với event stream, hãy giữ event timestamp/ID ổn định ở nguồn và xử lý dedup theo hợp đồng dữ liệu. Với metrics dạng gauge được lấy mẫu định kỳ, retry cùng một point có thể ít rủi ro hơn, nhưng vẫn phải hiểu semantics ghi trùng của server đang dùng.

## 6. Phân biệt buffer Telegraf và buffer/WAL của InfluxDB 3

Hai phía cùng có từ “buffer” nhưng giữ những thứ khác nhau:

| Đặc điểm | Telegraf output buffer | InfluxDB 3 WAL/write buffer |
|---|---|---|
| Nằm ở đâu? | Agent/collector | Server InfluxDB |
| Đơn vị chính | Metric chưa gửi thành công | Write request chờ WAL flush |
| Mục đích | Chịu mất kết nối hoặc write thất bại từ phía client | Điều phối ingest và ghi bền phía server |
| Cách đầy | Memory buffer có thể drop metric cũ nhất; disk buffer có thể cạn filesystem | InfluxDB 3.12+ từ chối write mới bằng HTTP 429 khi chạm giới hạn |
| Quan sát | `internal_write.buffer_size`, `metrics_dropped`, log Telegraf | HTTP 429, log WAL/write buffer và cấu hình server |
| Điều chỉnh | `metric_batch_size`, `metric_buffer_limit`, `flush_interval`, `buffer_strategy` | `--wal-max-buffered-writes`, `--wal-flush-interval` và năng lực disk/memory |

Trong InfluxDB 3 Core, tài liệu hiện hành nêu:

- `--wal-max-buffered-writes` có mặc định **100.000 write requests**.
- Giới hạn này được **enforce từ v3.12**; khi buffer chạm cap, write mới bị từ chối với `429` cho tới khi flush giải phóng chỗ.
- Tên tùy chọn trước v3.11 là `--wal-max-write-buffer-size`; từ 3.11 tên mới là `--wal-max-buffered-writes`, tên cũ chỉ còn là alias deprecated.
- `--wal-flush-interval` có mặc định `1s`; tài liệu gợi ý `100ms` cho local disk, nhưng thay đổi phải dựa trên đặc tính thiết bị lưu trữ và phép đo thực tế.

**Không tăng giới hạn WAL chỉ để che giấu producer gửi nhanh hơn server xử lý.** Buffer lớn hơn có thể giữ nhiều request chờ hơn nhưng không làm tăng năng lực persist bền vững. Nếu disk hoặc CPU là nút thắt, cần giảm tải, tăng năng lực hạ tầng hoặc phân phối ingest hợp lý.

## 7. Giảm burst và tăng hiệu quả truyền

### 7.1. Gzip giảm byte truyền, không giảm số metric

Nén gzip có thể giảm payload và băng thông, đặc biệt khi Line Protocol có nhiều tên field/tag lặp. InfluxDB 3 Core khuyến nghị gzip; tài liệu Telegraf ghi nhận `outputs.influxdb_v3` nén request body bằng gzip mặc định. Nếu dùng `outputs.influxdb_v2` để ghi qua API tương thích, có thể cấu hình:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8181"]
  token = "${INFLUXDB_TOKEN}"
  organization = "ignored"
  bucket = "lab_metrics"
  content_encoding = "gzip"
```

Đo cả CPU phía agent và server trước/sau khi bật nén. Gzip làm giảm byte truyền nhưng không giảm số point cần xử lý, và không thay thế batching.

### 7.2. Chia nhỏ batch theo byte khi dữ liệu không đồng đều

Hai batch cùng có 5.000 metrics có thể khác nhau nhiều về kích thước: batch CPU chỉ có số và tags ngắn, còn batch event chứa JSON/string dài. Nếu chỉ dùng metric count, batch thứ hai có thể vượt giới hạn HTTP/proxy.

Khi tự xây client:

- Đặt cả **giới hạn số point** và **giới hạn byte** cho một request.
- Flush khi chạm ngưỡng nào đến trước.
- Không chia tách giữa một dòng Line Protocol; giữ nguyên một point trên một dòng.
- Dùng gzip nếu phù hợp, nhưng vẫn giới hạn kích thước payload đã nén/không nén theo yêu cầu của endpoint.

### 7.3. Tách output theo ưu tiên dữ liệu

Không phải metric nào cũng có cùng yêu cầu mất dữ liệu:

| Loại dữ liệu | Cách xử lý khi tải cao |
|---|---|
| CPU/RAM định kỳ | Có thể tăng interval, lọc bớt field/host ít quan trọng hoặc giảm tần suất |
| Nhiệt độ cảm biến | Giữ tần suất theo yêu cầu an toàn/vận hành; cân nhắc buffer disk và cảnh báo tràn |
| Sự kiện lỗi/giao dịch | Ưu tiên queue bền vững, tracking/ack phù hợp và dead-letter cho message lỗi |
| Debug/verbose logs | Giới hạn sampling, lọc mức log hoặc gửi sang hệ lưu trữ log chuyên dụng |

Telegraf cho phép nhiều output có filter riêng. Có thể gửi nhóm sự kiện quan trọng sang output/queue khác với metrics định kỳ, tránh để một luồng payload lớn làm nghẽn toàn bộ dữ liệu.

## 8. Theo dõi buffer và phát hiện áp lực ngược trước khi mất dữ liệu

### 8.1. Thu thập self-metrics của Telegraf

Thêm internal input vào cấu hình:

```toml
[[inputs.internal]]
  collect_memstats = true
  per_instance = true
```

Các measurement quan trọng:

| Measurement | Field | Cách đọc |
|---|---|---|
| `internal_agent` | `metrics_gathered` | Tổng metric input đã thu thập |
| `internal_agent` | `metrics_written` | Tổng metric output ghi thành công |
| `internal_agent` | `metrics_dropped` | Tổng metric bị bỏ khỏi buffer |
| `internal_agent` | `metrics_rejected` | Metric bị endpoint từ chối |
| `internal_agent` | `write_errors` | Số lần output write lỗi |
| `internal_write` | `buffer_size` | Số metric đang nằm trong buffer output |
| `internal_write` | `buffer_limit` | Sức chứa cấu hình của buffer (không áp dụng như giới hạn RAM cho disk buffer) |
| `internal_write` | `metrics_added` / `metrics_written` | Tốc độ metric đi vào output so với đã ghi |
| `internal_write` | `metrics_dropped` / `metrics_rejected` | Dấu hiệu mất hoặc bị từ chối dữ liệu |
| `internal_write` | `write_time_ns` | Thời gian thực hiện write |

`metrics_written`, `metrics_dropped` và `write_errors` là bộ đếm tích lũy; nên tính **rate/delta theo thời gian**, không chỉ nhìn giá trị tuyệt đối. `buffer_size` là trạng thái hiện tại. Với disk buffer, theo dõi thêm filesystem usage vì buffer có thể không bị giới hạn bởi `metric_buffer_limit`.

### 8.2. Tín hiệu cảnh báo nên thiết lập

- `buffer_size / buffer_limit` tăng liên tục và tiến gần ngưỡng đầy.
- `metrics_dropped` tăng trong khoảng thời gian ngắn.
- `metrics_rejected` hoặc `write_errors` tăng bất thường.
- `write_time_ns` tăng cùng lúc với throughput giảm.
- Dung lượng thư mục `buffer_directory` tăng nhanh hoặc dung lượng disk còn lại xuống thấp.
- HTTP 429/503 xuất hiện liên tục; `Retry-After` kéo dài hoặc số retry tăng.

Một cảnh báo buffer không nên chỉ phát khi đã đạt 100%. Có thể dùng ngưỡng cảnh báo sớm như **70–80%** trong môi trường lab rồi hiệu chỉnh theo độ biến động và thời gian xử lý sự cố. Đây là ngưỡng vận hành đề xuất, không phải giá trị mặc định của Telegraf.

## 9. Quy trình tuning có kiểm soát

Thực hiện theo thứ tự để biết thay đổi nào tạo hiệu quả:

1. **Đo baseline:** ghi nhận input metrics/s, output metrics/s, số byte/request, p50/p95 write latency, buffer_size, write errors và CPU/RAM/disk.
2. **Xác minh bottleneck:** phân biệt agent CPU, network/proxy, server CPU/RAM, WAL/disk và giới hạn quota của Cloud.
3. **Tối ưu batch:** tăng dần `metric_batch_size` và theo dõi request rate, payload bytes, 413 và latency; không vượt giới hạn endpoint.
4. **Điều chỉnh flush:** chọn `flush_interval` theo latency chấp nhận được; thêm `flush_jitter` khi nhiều agent cùng gửi.
5. **Tính buffer:** dựa trên input rate và thời gian outage cần chịu; tính thêm dung lượng RAM/đĩa, không chỉ số metric.
6. **Chọn memory/disk:** memory cho workload có thể chấp nhận mất mẫu trong giới hạn; disk cho yêu cầu chịu restart/outage cao hơn, kèm quota và giám sát filesystem.
7. **Điều tiết nguồn:** tăng interval, jitter, filter, aggregate hoặc tách luồng ưu tiên.
8. **Thử lỗi có chủ đích ở lab:** dừng InfluxDB trong một khoảng thời gian, quan sát buffer tăng, khởi động lại server và đo thời gian xả backlog; xác nhận có/không có metric bị drop.
9. **Kiểm tra sau thay đổi:** so sánh throughput và latency cùng mức tải; chỉ giữ cấu hình mới khi kết quả ổn định.

**Không đổi đồng thời batch, buffer, flush interval và WAL limit.** Nếu thay tất cả cùng lúc, bạn không biết nguyên nhân cải thiện hoặc suy giảm.

## 10. Bài thực hành: mô phỏng server chậm và phục hồi

### Tình huống

Một Telegraf agent phát `800 metrics/giây`. Cấu hình lab dùng `metric_batch_size = 4.000`, `flush_interval = 5s` và `metric_buffer_limit = 60.000`. InfluxDB tạm dừng nhận write trong 60 giây, sau đó phục hồi và xử lý được `1.200 metrics/giây`.

### Câu hỏi

1. Buffer tăng thêm bao nhiêu metric trong 60 giây mất kết nối?
2. Buffer 60.000 có đủ sức chứa trong giai đoạn này không?
3. Sau khi phục hồi, tốc độ xả backlog là bao nhiêu?
4. Cần khoảng bao lâu để xả hết backlog trong khi nguồn vẫn tiếp tục gửi?
5. Nếu server trả `429` do WAL buffer full trên InfluxDB 3 Core 3.12+, sender nên làm gì?

### Lời giải

1. `800 × 60 = 48.000 metrics`.
2. Buffer 60.000 đủ cho ví dụ này, còn khoảng 12.000 metric dung lượng dự phòng. Trong thực tế phải tính dao động burst và các output khác.
3. Tốc độ xả backlog là `1.200 − 800 = 400 metrics/giây`.
4. `48.000 / 400 = 120 giây`.
5. Chờ ngắn theo chỉ dẫn server, áp dụng retry có backoff/jitter, giảm concurrency hoặc tốc độ gửi; không retry liên tục ngay lập tức và không tăng batch/concurrency khi server đang báo buffer đầy.

### Bài kiểm tra thêm

Giả sử thay bằng `buffer_strategy = "memory"` và buffer đạt 60.000 rồi tiếp tục tăng. Điều gì xảy ra? **Telegraf drop metric cũ nhất để nhường chỗ cho metric mới**; khi Telegraf restart, các metric còn chờ trong RAM cũng mất. Nếu dùng disk buffer, cần theo dõi điều gì? **Dung lượng filesystem**, vì disk buffer không tự giới hạn mức sử dụng.

## 11. Bảng chẩn đoán nhanh

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `buffer_size` tăng mãi | Input rate lớn hơn output throughput | Đo bottleneck, giảm tải nguồn, tăng năng lực đích hoặc phân luồng |
| `metrics_dropped` tăng | Buffer memory đã đầy | Tăng buffer có tính toán, dùng disk nếu phù hợp, khôi phục output nhanh |
| Nhiều request nhỏ, CPU/network overhead cao | Batch quá nhỏ hoặc flush quá dày | Tăng batch/flush interval từng bước, đo payload bytes |
| `413 Request Entity Too Large` | Payload quá lớn | Chia batch theo byte và số dòng |
| `429` trên Core 3.12+ | WAL write request buffer đầy | Retry có backoff, giảm concurrency/tốc độ, kiểm tra WAL flush/disk |
| `429` trên Cloud | Service quota/rate limit | Đọc `Retry-After`, điều chỉnh rate theo quota sản phẩm |
| `503` | Server tạm thời không nhận write | Tôn trọng `Retry-After`, giữ buffer và retry |
| `400` với batch có một số dòng sai | Partial write/rejected points | Đọc body, tách dòng lỗi, sửa hoặc quarantine |
| Telegraf khởi động khi InfluxDB chưa sẵn sàng rồi thoát | `startup_error_behavior` mặc định `error` | Cân nhắc `retry` nếu muốn plugin retry ở chu kỳ sau |
| Disk buffer tăng đến đầy ổ | Đích ghi không phục hồi hoặc throughput quá thấp | Đặt quota/cảnh báo, kiểm soát thời gian giữ, giải quyết bottleneck |
| Sau timeout không biết batch đã ghi chưa | Client không nhận response | Đối soát dữ liệu, dùng identity/timestamp ổn định và tránh replay mù |

## 12. Checklist vận hành

- [ ] Đã đo input rate và output throughput trên cùng đơn vị.
- [ ] `metric_batch_size` phù hợp với cả số metric và kích thước byte thực tế.
- [ ] `flush_interval` đáp ứng yêu cầu độ trễ; `flush_jitter` giúp phân tán burst.
- [ ] `metric_buffer_limit` đủ chịu outage dự kiến và không vượt ngân sách RAM.
- [ ] Nếu dùng disk buffer, `buffer_directory` là volume bền vững, có quota và cảnh báo dung lượng.
- [ ] Có `inputs.internal` và dashboard/alert cho buffer_size, metrics_dropped, metrics_rejected, write_errors.
- [ ] HTTP 400/413/429/503 được xử lý theo từng loại; có backoff và giới hạn retry.
- [ ] Queue input có tracking/ack phù hợp nếu yêu cầu không mất message; đã hiểu giới hạn internal/external plugin.
- [ ] Đã thử mô phỏng mất kết nối và đo thời gian phục hồi/xả backlog trong lab.
- [ ] Đã phân biệt buffer Telegraf với WAL buffer của InfluxDB; không tăng giới hạn server để che overload kéo dài.

## Tài liệu chính thức để đối chiếu

1. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/) — batching, buffer riêng từng output, retry, drop oldest và partial write.
2. [Telegraf — The data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/) — pipeline, buffer memory/disk và tracking metrics.
3. [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/) — `metric_batch_size`, `metric_buffer_limit`, `flush_interval`, `flush_jitter`, startup behavior.
4. [Telegraf — Monitor Telegraf](https://docs.influxdata.com/telegraf/v1/administer/monitor/) và [Internal input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/) — `internal_agent`, `internal_write`, buffer_size và dropped/rejected metrics.
5. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/) — batch 10.000 dòng hoặc 10 MB, gzip và timestamp precision.
6. [InfluxDB 3 Core — HTTP write API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/) — chọn endpoint v3/v2/v1 và output plugin Telegraf tương ứng.
7. [InfluxDB 3 Core — Troubleshoot writes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — 204, 400 partial write, 503 Retry-After, write latency và memory.
8. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — `wal-flush-interval` và `wal-max-buffered-writes`.
9. [InfluxDB OSS v2 — Write API](https://docs.influxdata.com/influxdb/v2/api/write/) — 429, quota và `Retry-After` cho Cloud.
10. [InfluxDB OSS v1 — Write API](https://docs.influxdata.com/influxdb/v1/api/write/) — batch write và giới hạn request của nhánh v1.

**Ghi nhớ:** batch giúp giảm overhead, buffer hấp thụ burst/ngắt kết nối trong thời gian hữu hạn, còn backpressure buộc sender điều chỉnh tốc độ theo khả năng thực của receiver. Một luồng ghi ổn định cần **đo tốc độ vào/ra, tính dung lượng buffer, quan sát trạng thái output và retry theo phản hồi của đúng phiên bản InfluxDB**.
