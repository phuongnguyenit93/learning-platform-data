# Đo thông lượng, độ trễ và độ đầy đủ của luồng ghi

> **Chương:** Ghi dữ liệu. **Phạm vi:** quan sát và đánh giá chất lượng ingest của InfluxDB cho metrics, cảm biến và sự kiện. Bài tập trung vào ba câu hỏi vận hành: **ghi được bao nhiêu dữ liệu mỗi giây, dữ liệu mất bao lâu để tới nơi, và có bao nhiêu dữ liệu kỳ vọng thực sự được ghi nhận**. Ví dụ chính dùng **InfluxDB OSS 2.x**, HTTP Write API v2, Telegraf và Flux; hành vi Cloud và InfluxDB 3 được ghi chú riêng khi khác biệt.

Một endpoint trả HTTP 204 không tự chứng minh luồng ingest đang khỏe. Batch có thể được gửi chậm, hàng đợi có thể tăng, một số dòng có thể bị từ chối, sensor có thể ngừng gửi hoặc dữ liệu đến muộn làm dashboard trông như bị mất. Muốn đánh giá đúng, phải đo đồng thời **throughput**, **latency**, **completeness**, và đối chiếu chúng ở cả nguồn gửi, agent thu thập và nơi lưu trữ.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt request/s, point/s, field values/s và bytes/s; chọn đơn vị đo thông lượng phù hợp.
2. Đo thời gian gửi một batch, độ trễ từ sự kiện đến collector và độ trễ tới khi dữ liệu truy vấn được.
3. Dùng Telegraf `inputs.internal` để theo dõi `internal_agent`, `internal_gather` và `internal_write`.
4. Tính số điểm kỳ vọng từ lịch gửi và so sánh với số điểm quan sát được theo thiết bị/cửa sổ.
5. Phát hiện nghẽn bằng buffer size, write duration, retry, rejected/dropped metrics và HTTP response.
6. Phân biệt lỗi toàn batch với partial write, ACK đồng bộ của OSS và ACK bất đồng bộ của Cloud.
7. Xây dashboard/alert cho thông lượng, p95 latency, queue pressure và completeness mà không nhầm timestamp sự kiện với thời gian ghi.

## 2. Ba chỉ số trả lời ba câu hỏi khác nhau

| Chỉ số | Định nghĩa | Đơn vị thường dùng | Câu hỏi vận hành |
|---|---|---|---|
| **Thông lượng (throughput)** | Lượng dữ liệu được xử lý hoặc ghi nhận trên một đơn vị thời gian | point/s, metric/s, field values/s, bytes/s, request/s | Hệ thống đang xử lý được bao nhiêu? |
| **Độ trễ (latency)** | Thời gian từ một mốc bắt đầu tới mốc kết thúc được định nghĩa | ms, s; p50/p95/p99 | Một batch hoặc một mẫu mất bao lâu để đi qua pipeline? |
| **Độ đầy đủ (completeness)** | Tỷ lệ dữ liệu thực nhận so với dữ liệu kỳ vọng trong cùng phạm vi | %, missing samples, gap duration | Có bao nhiêu mẫu bị thiếu hoặc không được xác nhận? |

Không dùng một chỉ số để thay thế hai chỉ số còn lại:

- Throughput cao vẫn có thể đi cùng latency cao nếu hệ thống đang xử lý backlog.
- Latency thấp của các request thành công không phản ánh những request đã bị drop trước khi gửi.
- Completeness 100% trong một cửa sổ có thể chỉ do nguồn gửi ít mẫu hơn lịch dự kiến nếu lịch kỳ vọng không được định nghĩa độc lập.
- HTTP 204 là ACK của request theo semantics sản phẩm; nó không tự chứng minh sensor đã phát đủ mọi mẫu từ đầu nguồn.

### 2.1 Phân biệt các đơn vị thông lượng

Một Telegraf metric thường được serialize thành một point Line Protocol, và một point có thể chứa nhiều field. Vì vậy:

| Đơn vị | Đếm gì? | Ví dụ |
|---|---|---|
| request/s | Số HTTP write request mỗi giây | 2 request/s |
| point/s | Số point gửi/ghi mỗi giây | 1.200 point/s |
| metric/s | Số metric Telegraf chuyển tới output mỗi giây | 1.200 metric/s |
| field values/s | Số giá trị field trong các point | 3.600 field values/s nếu mỗi point có 3 field |
| bytes/s | Số byte payload gửi qua mạng mỗi giây | 250 KB/s |

Giả sử mỗi request chứa **600 point**, client gửi **2 request/s**:

\[
\text{point/s}=600\times2=1.200.
\]

Nếu mỗi point chứa 3 field:

\[
\text{field values/s}=1.200\times3=3.600.
\]

Chỉ số request/s là **không đủ để suy ra point/s** nếu không biết kích thước batch. Khi so sánh hai hệ thống, phải ghi rõ đang đếm request, metric, point, field values hay byte.

## 3. Xác định các mốc thời gian trước khi đo latency

Một pipeline có nhiều mốc:

```mermaid
sequenceDiagram
    participant S as Sensor / ứng dụng
    participant T as Telegraf / gateway
    participant Q as Buffer / batch
    participant I as InfluxDB
    participant R as Client truy vấn
    S->>S: t_event: sự kiện hoặc phép đo xảy ra
    S->>T: Gửi dữ liệu
    Note over T: t_collect: collector nhận / đọc metric
    T->>Q: Thêm metric vào buffer
    Q->>I: t_send: gửi HTTP write
    Note over I: t_ingest: InfluxDB tiếp nhận / xử lý ghi
    I-->>T: t_ack: HTTP response
    R->>I: Truy vấn theo event time
    I-->>R: t_visible: kết quả query đọc được
```

Đặt tên mốc rõ ràng:

- **`t_event`**: thời điểm hiện tượng xảy ra hoặc thiết bị lấy mẫu.
- **`t_collect`**: thời điểm Telegraf/gateway nhận hoặc đọc mẫu.
- **`t_send`**: thời điểm client bắt đầu gửi batch.
- **`t_ack`**: thời điểm client nhận HTTP response.
- **`t_visible`**: thời điểm một truy vấn độc lập có thể đọc được point.

Từ đó có thể định nghĩa:

\[
L_{\mathrm{collection}}=t_{\mathrm{collect}}-t_{\mathrm{event}}
\]

\[
L_{\mathrm{queue+write}}=t_{\mathrm{ack}}-t_{\mathrm{send}}
\]

\[
L_{\mathrm{end\ to\ end}}=t_{\mathrm{visible}}-t_{\mathrm{event}}
\]

Các độ trễ chỉ có ý nghĩa khi hai mốc được đo trên cùng chuẩn thời gian và đồng hồ đã đồng bộ. Thời lượng request ở cùng một tiến trình nên dùng **monotonic clock** để tránh bị ảnh hưởng bởi điều chỉnh NTP; timestamp xuyên nhiều máy cần UTC/epoch và kiểm tra clock skew.

### 3.1 `now() - _time` không mặc nhiên là write latency

Trong InfluxDB, `_time` thường là **timestamp chính của point**. Nếu thiết bị gửi event time, `_time` là thời điểm sự kiện/đo; nó có thể cũ hơn nhiều so với lúc ghi do batch hoặc mất mạng.

\[
\text{now()}-\_time
\]

là **tuổi của dữ liệu tại thời điểm query**. Nó chỉ gần với thời gian kể từ lúc ghi nếu nguồn không gửi timestamp và server gán giờ tiếp nhận. Không đặt tên chỉ số này là ingestion latency nếu chưa biết ý nghĩa `_time`.

### 3.2 ACK có nghĩa khác nhau theo sản phẩm

- **InfluxDB OSS 2.x:** Write API xử lý ghi đồng bộ; HTTP 204 nghĩa là toàn bộ dữ liệu trong request đã được ghi thành công theo API. Khi query ngay sau ACK, dữ liệu OSS có thể đọc được.
- **InfluxDB Cloud (TSM):** write bất đồng bộ; HTTP 204 xác nhận request đã được xác thực và xếp hàng để ghi. Dữ liệu có thể chưa đọc được ngay vì tính nhất quán cuối cùng.
- **InfluxDB 3:** cần xác nhận đúng endpoint/API. `write_lp` và endpoint tương thích v2 có thể có chính sách partial write khác nhau; không tái sử dụng nguyên logic xử lý response của 2.x.

Khi báo latency, phải ghi rõ đo **client send → ACK**, **event → ACK**, hay **event → query visible** và đang dùng sản phẩm nào.

## 4. Đo throughput ở nguồn gửi và tại InfluxDB

### 4.1 Công thức cơ bản

Với khoảng quan sát dài \(T\) giây:

\[
\text{request/s}=\frac{\text{successful requests}}{T}
\]

\[
\text{point/s}=\frac{\text{points accepted}}{T}
\]

\[
\text{bytes/s}=\frac{\text{payload bytes sent}}{T}
\]

Nếu một point có nhiều field, field values/s có thể cao hơn point/s. Khi đếm point bằng truy vấn field, hãy chọn một field đại diện **luôn xuất hiện trong mọi point**; nếu field có thể vắng mặt, số đếm field đó không còn đại diện cho tổng point.

### 4.2 Ví dụ tải dự kiến

Một hệ thống có **120 cảm biến**, mỗi thiết bị gửi **một point mỗi 10 giây**, mỗi point có 3 field:

\[
\text{expected point/s}=120/10=12
\]

\[
\text{expected point/min}=12\times60=720
\]

\[
\text{expected field values/s}=12\times3=36
\]

Trong một phút đủ dữ liệu, mỗi thiết bị kỳ vọng **6 point**; toàn hệ thống kỳ vọng **720 point** và **2.160 field values**. Nếu Telegraf gom 600 point/request, chỉ cần khoảng 2 request để chuyển 1.200 point; do đó request/s và point/s không thể thay thế nhau.

Đây là tốc độ kỳ vọng theo lịch. Nếu sensor có jitter, batch hoặc gửi bù, hãy phân tích theo **event time** và **write time** riêng.

### 4.3 Đo throughput từ dữ liệu đã ghi bằng Flux

Ví dụ dưới đây dùng **InfluxDB OSS 2.x / Flux**. Giả định measurement `env_sensor` có field `temperature_c` trong mọi point của cảm biến; mỗi phút tính số mẫu:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> keep(columns: ["_time", "site", "device_id", "_value"])
```

Kết quả `_value` là **số mẫu temperature_c trong cửa sổ 1 phút** cho từng group/series. Nếu cần quy đổi ra point/s:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> map(fn: (r) => ({
    r with
    _value: float(v: r._value) / 60.0
  }))
  |> yield(name: "observed_points_per_second")
```

Nếu muốn tính tổng cả site thay vì từng thiết bị, thay đổi group key trước khi tổng hợp:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> group(columns: ["_measurement", "_field", "site"])
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> map(fn: (r) => ({
    r with
    _value: float(v: r._value) / 60.0
  }))
```

`aggregateWindow()` mặc định đặt `_time` của kết quả ở cuối cửa sổ. Truy vấn trên đo số điểm **đã có trong bucket theo event timestamp**. Nếu một batch gửi muộn, điểm có thể được tính vào cửa sổ quá khứ chứ không phải phút nó được ghi.

**Giới hạn:** cửa sổ không có point có thể không xuất hiện khi `createEmpty: false`. Không diễn giải “không có hàng” thành zero nếu chưa so với danh sách thiết bị và lịch kỳ vọng.

### 4.4 Đo request và byte ở client

Để có request/s và bytes/s, instrument client trước/sau mỗi request:

- `requests_attempted`: số request đã bắt đầu.
- `requests_acked`: số request nhận response thành công theo định nghĩa sản phẩm.
- `points_in_batch`: số dòng/point gửi trong body.
- `payload_bytes`: số byte thực tế của body (trước hoặc sau nén, phải ghi rõ).
- `request_duration_ms`: thời gian từ lúc bắt đầu gửi đến khi nhận response.
- `http_status`: mã phản hồi; nên ghi dưới dạng metric field/counter hoặc log, tránh tag có cardinality cao theo request ID.
- `retry_count`: số lần retry cho cùng batch.

Không gộp request retry vào số point mới nếu batch đã được ghi một phần. Một request retry là một **lần gửi**, không nhất thiết là một lượng point mới.

## 5. Dùng Telegraf internal metrics để quan sát agent

Telegraf có input plugin `internal`, thu thập số liệu hoạt động của chính agent và các plugin. Đây là nguồn hữu ích để phát hiện output chậm, buffer tăng, metric bị drop/reject và thời gian ghi.

### 5.1 Các measurement cần quan sát

`[[inputs.internal]]` có thể phát các measurement sau:

| Measurement | Field quan trọng | Ý nghĩa |
|---|---|---|
| `internal_agent` | `metrics_gathered` | Số metric input thu thập thành công |
| `internal_agent` | `metrics_written` | Số metric output ghi thành công |
| `internal_agent` | `metrics_dropped` | Số metric bị loại khỏi buffer mà không gửi |
| `internal_agent` | `metrics_rejected` | Số metric bị service endpoint từ chối |
| `internal_agent` | `gather_errors`, `gather_timeouts`, `write_errors` | Lỗi thu thập, timeout và lỗi ghi |
| `internal_gather` | `metrics_gathered`, `gather_time_ns`, `gather_errors` | Hiệu suất từng loại input plugin |
| `internal_write` | `buffer_size`, `buffer_limit` | Số metric đang chờ và giới hạn buffer của output |
| `internal_write` | `metrics_added`, `metrics_written`, `metrics_dropped`, `metrics_rejected`, `metrics_filtered` | Luồng metric qua output |
| `internal_write` | `write_errors`, `errors`, `write_time_ns` | Lỗi và thời lượng thao tác write của output |

Các measurement này được mô tả trong tài liệu plugin `inputs.internal`. Tên/tag cụ thể có thể thêm thông tin phiên bản, host, input/output hoặc plugin instance; hãy kiểm tra mẫu metric thực tế trên bản Telegraf đang chạy.

### 5.2 Cấu hình thu internal metrics

Ví dụ Telegraf gửi cả CPU metrics và số liệu nội bộ vào bucket vận hành `ops_metrics` trên InfluxDB OSS 2.x:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.internal]]
  per_instance = true
  collect_memstats = true

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  organization = "plant-ops"
  bucket = "ops_metrics"
  token = "$INFLUX_WRITE_TOKEN"
```

- `metric_batch_size` là số metric tối đa trong một batch output.
- `metric_buffer_limit` là số metric tối đa được giữ trong buffer của mỗi output.
- `flush_interval` là nhịp output cố gắng gửi batch; output cũng có thể gửi sớm khi batch đầy.
- `per_instance=true` giúp tách số liệu theo từng instance plugin trong trường hợp có nhiều cấu hình cùng loại.
- Token chỉ cần quyền **write** vào bucket `ops_metrics`.

Nếu Telegraf chạy trong container cùng network với InfluxDB, URL cần dùng hostname service, ví dụ `http://influxdb2:8086`, thay cho `localhost`.

### 5.3 Query buffer pressure và write duration

Truy vấn `internal_write` của output `influxdb_v2`:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) => r._measurement == "internal_write")
  |> filter(fn: (r) => r.output == "influxdb_v2")
  |> filter(fn: (r) =>
    r._field == "buffer_size" or
    r._field == "buffer_limit" or
    r._field == "metrics_written" or
    r._field == "metrics_dropped" or
    r._field == "metrics_rejected" or
    r._field == "write_errors" or
    r._field == "write_time_ns"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

`write_time_ns` là thời gian của thao tác write ở output, không phải latency của từng point riêng lẻ. Có thể đổi nanosecond sang millisecond để dễ đọc:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "internal_write" and
    r.output == "influxdb_v2" and
    r._field == "write_time_ns"
  )
  |> map(fn: (r) => ({
    r with
    _value: float(v: r._value) / 1000000.0
  }))
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "mean_output_write_ms")
```

Để quan sát buffer occupancy, tỷ lệ buffer đang dùng:

\[
\text{buffer occupancy (\%)}=
\frac{\text{buffer\_size}}{\text{buffer\_limit}}\times100.
\]

Với cấu hình giới hạn 10.000 metric, buffer size 8.500 tương đương **85%**. Nếu occupancy tăng liên tục, output đang không theo kịp tốc độ metric được thêm vào hoặc destination đang gián đoạn. Một mẫu đơn lẻ cao chưa đủ kết luận; hãy quan sát xu hướng và đối chiếu `metrics_dropped`, `write_errors`.

### 5.4 Đọc counter đúng cách

Một số field như `metrics_written`, `metrics_dropped` và `write_errors` biểu diễn số đếm. Trước khi dùng `difference()` hoặc `derivative()`, hãy xem các giá trị thực tế qua nhiều lần thu thập:

- Nếu giá trị tăng lũy kế, lấy delta giữa hai lần đo để tính tốc độ.
- Nếu plugin/version phát delta theo từng chu kỳ, dùng trực tiếp và không lấy delta lần nữa.
- Khi agent restart, counter có thể reset; không diễn giải delta âm là throughput âm.
- `write_time_ns` là thời lượng write; không áp dụng `difference()` như counter nếu muốn đọc thời lượng mỗi lần.

Ví dụ **chỉ dùng khi đã xác nhận field là counter tăng lũy kế**:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "internal_write" and
    r.output == "influxdb_v2" and
    r._field == "metrics_written"
  )
  |> difference(nonNegative: true)
  |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
  |> yield(name: "written_metrics_delta")
```

Nếu một metric là counter toàn agent và một metric là per-output, không cộng chúng một cách tùy tiện; xác định đúng cấp đếm trước khi lập dashboard.

## 6. Đo latency: từ request đến query visibility

### 6.1 Request latency ở client

Đo thời lượng request bằng monotonic clock trong client:

```text
t0 = monotonic_clock()
response = POST /api/v2/write (payload batch)
t1 = monotonic_clock()

request_duration_ms = (t1 - t0) * 1000
record(request_duration_ms, status, point_count, payload_bytes)
```

Đây là thời gian **client quan sát**, bao gồm thời gian gửi body, network, xử lý phía server và nhận response. Nó không chỉ là thời gian ghi vào storage engine.

Theo dõi phân vị:

- **p50:** latency điển hình của một nửa số request.
- **p95:** 95% request hoàn tất trong hoặc dưới giá trị này.
- **p99:** phản ánh phần đuôi chậm, hữu ích khi batch thỉnh thoảng bị nghẽn.

Không chỉ lấy trung bình: một số ít request rất chậm có thể bị che bởi mean thấp.

### 6.2 Telegraf `write_time_ns` không phải end-to-end latency

`internal_write.write_time_ns` đo thời lượng thao tác write của output plugin. Nó hữu ích để theo dõi output chậm, nhưng không cho biết:

- sensor đã đo từ bao lâu trước khi Telegraf nhận;
- metric đã nằm trong buffer bao lâu trước khi flush;
- từng point trong batch có độ trễ riêng bao nhiêu;
- thời gian từ ACK tới lúc Cloud query nhìn thấy dữ liệu.

Muốn đo thời gian chờ trong buffer, cần ghi mốc collect và send ở agent/client hoặc instrument thêm log/metrics. Muốn đo end-to-end visibility, ghi một probe có timestamp/ID xác định rồi poll query tới khi point đọc được; phải phân biệt đây là phép đo probe, không phải latency của mọi point.

### 6.3 Tuổi mẫu và độ trễ đầu-cuối

Nếu point mang event timestamp, có thể theo dõi **sample age** tại dashboard bằng cách so sánh thời gian hiện tại với `_time`. Nhưng kết quả còn phụ thuộc clock skew giữa sensor và server. Để đo end-to-end đáng tin hơn, cần:

1. timestamp event từ nguồn;
2. timestamp collector nhận;
3. request start/ACK ở client;
4. phép thử query visibility nếu sản phẩm có ghi bất đồng bộ.

Đừng gắn `t_ack` vào cùng point trước khi gửi: ACK chỉ có sau khi request hoàn tất. Hãy lưu mốc ACK trong telemetry/log riêng hoặc gửi một record audit sau đó với khóa liên kết phù hợp.

## 7. Đo độ đầy đủ: so sánh dữ liệu thực nhận với lịch kỳ vọng

### 7.1 Xác định số mẫu kỳ vọng

Giả sử có 120 sensor, mỗi sensor gửi một point mỗi 10 giây. Trong một phút:

\[
N_{\mathrm{expected}}=
N_{\mathrm{devices}}\times
\frac{W_{\mathrm{seconds}}}{\Delta t_{\mathrm{seconds}}}
=120\times\frac{60}{10}=720.
\]

Nếu thực tế có 684 mẫu hợp lệ:

\[
\text{completeness}=
\frac{684}{720}\times100
=95\%.
\]

Có 36 mẫu chưa quan sát được trong phạm vi đó. Tỷ lệ này chỉ đúng nếu:

- danh sách 120 sensor đang hoạt động được xác định độc lập;
- lịch mỗi 10 giây thực sự áp dụng cho cả 120 sensor;
- cửa sổ thời gian và timezone đã thống nhất;
- đếm theo **một field đại diện có mặt ở mọi point**;
- loại trừ các sensor đã chủ động ngừng hoạt động/bảo trì theo trạng thái inventory.

Nếu số điểm lớn hơn kỳ vọng, đừng tự động chặn completeness ở 100%; đó có thể là duplicate/replay, sampling cadence thay đổi hoặc inventory sai.

### 7.2 Đếm mẫu theo từng thiết bị và phút

Ví dụ Flux OSS 2.x:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> keep(columns: ["_time", "site", "device_id", "_value"])
  |> sort(columns: ["_time"])
```

Với cadence 10 giây, mỗi thiết bị đủ dữ liệu thường có **6 điểm mỗi phút**. `_value=4` nghĩa là chỉ có 4 mẫu `temperature_c` quan sát được trong cửa sổ; cần điều tra hai mẫu còn thiếu hoặc xác nhận lịch lấy mẫu đã thay đổi.

**Giới hạn quan trọng:** `createEmpty: false` bỏ cửa sổ trống. Nếu thiết bị hoàn toàn không gửi dữ liệu, nó có thể không xuất hiện trong kết quả. Phải so kết quả với **inventory/danh sách thiết bị và lịch kỳ vọng độc lập**; không suy rằng chỉ các series xuất hiện trong query là tất cả thiết bị đang hoạt động.

### 7.3 Phân biệt missing, late và duplicate

| Tình huống | Biểu hiện khi query theo event time | Cách xác minh |
|---|---|---|
| **Missing sample** | Không có point trong cửa sổ kỳ vọng | So với sequence/heartbeat và lịch thiết bị |
| **Late arrival** | Point xuất hiện ở cửa sổ event time cũ sau một thời gian | So `t_event` với `t_collect`, write/ACK; chạy lại phép đếm |
| **Duplicate/replay** | Nhiều lần gửi cùng một event hoặc cùng point identity | Theo dõi source sequence/request log; InfluxDB có thể hợp nhất point trùng |
| **Rejected point** | Client gửi nhưng field/type/retention/token sai | Đọc HTTP response body, `metrics_rejected`, error log |
| **Dropped before write** | Agent buffer đầy hoặc input/output loại metric | `metrics_dropped`, `buffer_size`, `buffer_limit`, filter và log |
| **Source stopped** | Không có metric mới dù database vẫn healthy | Heartbeat, sensor status, agent gather metrics |
| **Query window sai** | Dữ liệu tồn tại nhưng nằm ngoài range/filter | Đối chiếu `_time`, precision, bucket, measurement/field |

Một request retry có thể khiến client nghĩ “đã gửi hai lần”, trong khi InfluxDB chỉ có một point identity do cùng measurement/tag set/timestamp. Ngược lại, nếu retry bỏ timestamp và server gán thời gian nhận mới, nó có thể tạo point mới. Vì vậy completeness dựa vào số point cuối cùng không phát hiện được mọi trường hợp duplicate attempt; nên giữ sequence hoặc request counters ở lớp nguồn.

### 7.4 Theo dõi khoảng trống giữa các mẫu

Với mỗi thiết bị, cần biết không chỉ số lượng mẫu mà còn **khoảng trống dài nhất**. Ví dụ 6 mẫu/phút có thể đều phân bố 10 giây; nhưng nếu 3 mẫu đến cùng một lúc rồi 30 giây không có gì, số lượng vẫn là 6 nhưng chất lượng thời gian khác.

Flux `elapsed()` có thể giúp kiểm tra khoảng cách giữa các điểm liên tiếp:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> group(columns: ["site", "device_id"])
  |> sort(columns: ["_time"])
  |> elapsed(unit: 1s)
  |> keep(columns: ["_time", "site", "device_id", "elapsed"])
```

Với lịch 10 giây, `elapsed=30` là khoảng cách dài hơn cadence mong đợi. Nó không chứng minh chính xác hai mẫu bị mất: thiết bị có thể chủ động đổi lịch, batch đến muộn hoặc timestamp bị lệch. Cần kết hợp với source sequence, collection timestamp và logs.

## 8. Xử lý write response và partial writes

Để đánh giá completeness, phải đọc **mã HTTP và body**, không chỉ đếm số request đã gửi.

### 8.1 InfluxDB OSS 2.x

Theo Write API và tài liệu troubleshooting của OSS 2.x:

| HTTP | Ý nghĩa với write | Phản ứng đề xuất |
|---|---|---|
| **204** | Toàn bộ dữ liệu trong request được ghi thành công | Ghi nhận số point/batch đã ACK; tiếp tục theo dõi query |
| **400** | Request sai cú pháp; toàn bộ request bị từ chối | Không retry nguyên trạng; sửa line/payload |
| **401 / 403** | Thiếu token hoặc token không có quyền | Kiểm tra secret, org/bucket và quyền write |
| **404** | Bucket/resource không tồn tại hoặc định tuyến sai | Kiểm tra org/bucket và endpoint |
| **413** | Payload quá lớn | Chia batch nhỏ hơn, đo bytes/point |
| **422** | Một phần hoặc toàn bộ dữ liệu bị từ chối; dữ liệu hợp lệ khác có thể đã được ghi | Đọc response body, xác định các dòng lỗi và đối soát batch |
| **429** | Bị giới hạn request nếu dịch vụ/endpoint áp dụng | Tuân thủ `Retry-After` nếu có, backoff |
| **5xx / 503** | Lỗi server hoặc dịch vụ tạm không khả dụng | Retry có backoff, giới hạn số lần, quan sát buffer và lỗi |

Trong OSS 2.x, **422 partial write** có nghĩa dữ liệu hợp lệ trong batch có thể đã được ghi và phần lỗi bị từ chối. Không giả định request 422 đồng nghĩa “không có dòng nào được ghi”. Nếu retry, giữ timestamp và field values để tránh tạo điểm mới hoặc ghi đè sai.

### 8.2 InfluxDB Cloud (TSM)

Cloud TSM có semantics khác: write bất đồng bộ và HTTP 204 xác nhận request được xác thực/đưa vào queue, chưa nhất thiết query thấy dữ liệu ngay. Dùng phép đo riêng:

- **ACK latency:** client send → HTTP 204.
- **Visibility latency:** client send → point xuất hiện trong query.
- **Rejected writes:** response/error được ghi nhận theo cơ chế của dịch vụ.

Không kết luận ingestion đã hoàn tất về mặt đọc chỉ từ ACK nếu đang dùng dịch vụ eventual consistency.

### 8.3 Retry không kiểm soát làm sai số đo

Khi timeout, client có thể không biết server đã nhận request hay chưa. Nếu retry cả batch:

- cùng timestamp và cùng identity: InfluxDB có thể hợp nhất field set, field trùng bị ghi sau ghi đè;
- timestamp mới do server gán: retry có thể thành point khác;
- partial write: một phần batch đã tồn tại trước khi retry.

Thiết kế producer nên giữ batch identity/sequence, timestamp sự kiện, số lần retry và response. Với nguồn cần đảm bảo không mất event, dùng sequence/ack ở tầng message broker hoặc durable queue; InfluxDB time-series point count không thay thế được cơ chế delivery acknowledgement ở nguồn.

## 9. Xác định điểm nghẽn từ các chỉ số kết hợp

| Quan sát | Diễn giải có thể | Bước điều tra |
|---|---|---|
| Input gathered tăng, output written thấp hơn, buffer tăng | Output/destination không theo kịp input | Kiểm tra write duration, network, server CPU/disk, response errors |
| Buffer tăng rồi `metrics_dropped` tăng | Output ngừng hoặc chậm lâu tới mức buffer đầy | Kiểm tra downtime, buffer limit, retry, server |
| Write duration tăng, buffer chưa tăng | Request chậm nhưng output vẫn đang xử lý | Đo p95 client latency, batch size, server resource, network |
| Throughput thấp nhưng request latency thấp | Nguồn phát ít, batch nhỏ hoặc flush cadence thấp | So expected source rate, metric_batch_size và flush interval |
| ACK nhanh nhưng query visibility chậm trên Cloud | Dịch vụ nhận queue nhanh hơn thời gian dữ liệu xuất hiện | Đo visibility latency riêng, không chỉ ACK |
| `metrics_rejected` hoặc HTTP 422 tăng | Dữ liệu không hợp lệ, field type conflict, retention hoặc schema | Lấy response body, phân loại dòng lỗi |
| Completeness giảm nhưng write errors bằng 0 | Sensor/input có thể không phát đủ, query range sai, dữ liệu đến muộn | Kiểm tra gather metrics, heartbeat, event timestamp, inventory |
| Point/s cao hơn dự kiến | Duplicate/replay, cadence đổi hoặc nhiều producer | So sequence, request counters, source inventory |
| Field values/s thay đổi nhưng point/s ổn định | Mỗi point có số field khác nhau hoặc schema đổi | Theo dõi field presence/type; không dùng field rate thay point rate |

**Không tăng batch size hoặc buffer limit ngay khi thấy queue tăng.** Trước hết xác định input rate, output service rate, latency và lỗi. Tăng buffer chỉ kéo dài thời gian trước khi drop nếu destination không thể bắt kịp; nó không làm tăng throughput bền vững.

## 10. Dashboard và cảnh báo vận hành

Một dashboard tối thiểu nên có các panel riêng:

1. **Ingest throughput:** point/s, request/s, bytes/s; hiển thị nguồn và đích.
2. **Write latency:** p50/p95/p99 của client request; nếu dùng Telegraf, hiển thị `write_time_ns` trung bình/cao nhất như duration output.
3. **Queue pressure:** `buffer_size`, `buffer_limit`, occupancy %, xu hướng tăng/giảm.
4. **Write quality:** `write_errors`, `metrics_rejected`, `metrics_dropped`, HTTP 4xx/5xx và partial writes.
5. **Completeness:** observed/expected theo thiết bị và cửa sổ; số mẫu thiếu và max gap.
6. **Data freshness:** tuổi của mẫu cuối theo thiết bị, tách riêng event time và collection/ACK nếu có.
7. **Source health:** `metrics_gathered`, `gather_errors`, `gather_timeouts`, heartbeat và trạng thái sensor.

### 10.1 Ví dụ ngưỡng khởi đầu

Các ngưỡng dưới đây chỉ là **giá trị minh họa** cho lab, cần hiệu chỉnh theo SLA và nhịp lấy mẫu:

| Điều kiện | Ngưỡng thử nghiệm | Phản ứng |
|---|---|---|
| Buffer occupancy | Trên 80% liên tục 5 phút | Điều tra output lag và destination |
| Dropped metrics | Lớn hơn 0 trong cửa sổ | Cảnh báo mất dữ liệu; kiểm tra buffer/agent |
| Write errors | Tăng liên tục trong 2–3 chu kỳ | Kiểm tra endpoint, token, response và network |
| Completeness | Dưới 99% trong 5 phút | Xác định device/zone thiếu mẫu |
| p95 write latency | Cao hơn 500 ms trong 5 phút | So sánh batch size, server load và network |
| Sample age | Lớn hơn 3 lần cadence kỳ vọng | Kiểm tra sensor, Telegraf và event time |

Không đặt alert chỉ dựa trên mean toàn hệ thống: một thiết bị ngừng gửi hoàn toàn có thể bị che bởi 119 thiết bị còn lại. Tốt hơn là tính theo `device_id`/site rồi tổng hợp trạng thái cảnh báo.

## 11. Quy trình thực hành từ đầu đến cuối

**Bối cảnh:** 120 cảm biến gửi một point/10 giây, ba field mỗi point; Telegraf ghi vào bucket `sensor_raw`, internal metrics được ghi vào `ops_metrics`. InfluxDB là OSS 2.x. Organization và hai bucket đã tồn tại; token ghi được cấp đúng quyền.

### Bước 1 — Cấu hình Telegraf thu internal metrics

Dùng cấu hình ở mục 5.2, đảm bảo:

- `inputs.internal` được bật;
- output `influxdb_v2` trỏ đúng server, organization và bucket `ops_metrics`;
- `metric_batch_size` và `metric_buffer_limit` được ghi lại;
- token có quyền write cho bucket đích.

### Bước 2 — Tạo dữ liệu thử có cadence xác định

Một producer lab phát một point mỗi 10 giây với event timestamp chính xác. Mỗi point có field đại diện `temperature_c` luôn hiện diện, cùng `humidity_pct` và `battery_pct`. Trong một phút, 120 thiết bị kỳ vọng 720 point.

Không cần dùng dữ liệu giả để đánh giá latency production. Trong lab, có thể dùng một producer nhỏ hoặc Telegraf input phù hợp và ghi lại số điểm thực sự phát.

### Bước 3 — Quan sát output metrics

Truy vấn `internal_agent`:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) => r._measurement == "internal_agent")
  |> filter(fn: (r) =>
    r._field == "metrics_gathered" or
    r._field == "metrics_written" or
    r._field == "metrics_dropped" or
    r._field == "metrics_rejected" or
    r._field == "gather_errors" or
    r._field == "write_errors"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Kiểm tra `internal_write` cho output:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "internal_write" and
    r.output == "influxdb_v2"
  )
  |> filter(fn: (r) =>
    r._field == "buffer_size" or
    r._field == "buffer_limit" or
    r._field == "write_time_ns" or
    r._field == "metrics_dropped" or
    r._field == "metrics_rejected"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Kỳ vọng khi hệ thống ổn định: buffer thường thấp so với limit, dropped/rejected/errors không tăng, write time không tăng kéo dài. Không yêu cầu `metrics_gathered` bằng `metrics_written` tuyệt đối trong mọi thời điểm vì batch, internal metrics và nhiều input/output có thể khác nhau; phải hiểu phạm vi đếm của từng field.

### Bước 4 — Đếm point đã ghi theo thiết bị

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> keep(columns: ["_time", "device_id", "_value"])
```

So mỗi thiết bị với **6 mẫu/phút** nếu cadence 10 giây và thiết bị được kỳ vọng hoạt động trong toàn cửa sổ. Tập inventory phải được cung cấp độc lập để nhận diện thiết bị không có hàng kết quả.

### Bước 5 — Tính completeness theo cửa sổ

Giả sử trong một phút, inventory có 120 thiết bị hoạt động, kỳ vọng 6 mẫu/thiết bị; query/đối soát thu được tổng 684 mẫu hợp lệ:

```text
expected_points = 120 devices × 6 samples/device = 720
observed_points = 684
missing_points = 720 - 684 = 36
completeness = 684 / 720 × 100 = 95%
```

Ghi nhận cả **36 mẫu thiếu**, danh sách device và khoảng trống thời gian. Không chỉ lưu phần trăm 95% vì nó không chỉ ra nguồn gây lỗi.

### Bước 6 — Đo latency request và visibility

Từ client, ghi `request_duration_ms`, `points_in_batch`, `payload_bytes`, `http_status` và `retry_count` cho mỗi batch. Tính p50/p95/p99 theo khoảng 5 phút. Nếu chạy OSS 2.x, 204 xác nhận request ghi thành công theo API; chạy query probe để đo thêm khoảng thời gian đến lúc point đọc được. Nếu thử Cloud TSM, đo ACK và query visibility riêng vì write là asynchronous.

### Bước 7 — Tạo tình huống lỗi để kiểm tra phản ứng

Trong môi trường lab, mô phỏng từng tình huống riêng:

- Tạm dừng InfluxDB hoặc chặn network: buffer Telegraf tăng, write errors/retries xuất hiện; nếu kéo dài tới buffer limit, metric cũ có thể bị drop.
- Gửi một field type không tương thích: kiểm tra response và rejected points; không giả định cả batch đều thành công.
- Dừng một sensor: completeness theo device giảm dù output DB vẫn khỏe.
- Gửi một batch muộn: point được tính vào event-time window cũ; latency end-to-end tăng.
- Khôi phục kết nối: kiểm tra buffer drain, throughput tăng tạm thời và completeness sau backfill.

Không chạy mô phỏng gây gián đoạn trên hệ thống production khi chưa có cửa sổ thử nghiệm và kế hoạch khôi phục.

## 12. Bài tập và câu hỏi tự kiểm tra

### Bài A — Request rate và point rate

Một gateway gửi 5 request/giây, mỗi request chứa 400 point; mỗi point có 4 field. Tính request/s, point/s và field values/s.

**Đáp án:** 5 request/s; 2.000 point/s; 8.000 field values/s. Không báo “5 điểm/giây”.

### Bài B — Completeness

Có 80 thiết bị, mỗi thiết bị dự kiến một mẫu mỗi 20 giây trong 2 phút. Query tìm được 450 mẫu đại diện.

- Expected: \(80\times120/20=480\) point.
- Missing: \(480-450=30\).
- Completeness: \(450/480\times100=93,75\%\).

Nêu ít nhất hai lý do khiến count thấp: sensor ngừng gửi, collector lỗi, buffer drop, partial write, filter/range sai, late arrival nằm ở event-time window khác.

### Bài C — Buffer đang tăng

Telegraf có `buffer_limit=10000`; `buffer_size` tăng từ 2.000 lên 8.000 trong 5 phút; `metrics_gathered` vẫn tăng; `metrics_dropped=0`.

**Câu hỏi:** Có thể kết luận đã mất dữ liệu không? **Chưa.** Buffer chưa đầy và dropped chưa tăng, nhưng output đang tích lũy backlog. Cần kiểm tra write duration, HTTP errors, server/network và tốc độ drain. Nếu buffer tiếp tục tăng tới limit, Telegraf có thể drop metric cũ.

### Bài D — HTTP 204 nhưng query chưa thấy

Với OSS 2.x, 204 nghĩa gì? Với Cloud TSM, 204 nghĩa gì?

**Đáp án:** OSS 2.x xử lý write đồng bộ và 204 xác nhận toàn bộ dữ liệu request đã ghi. Cloud TSM xác nhận dữ liệu được xác thực/xếp hàng; do asynchronous/eventual consistency, query có thể chưa thấy ngay.

### Bài E — `now() - _time`

Một cảm biến đo lúc 10:00, Telegraf gửi batch lúc 10:05, query lúc 10:06. `now() - _time` bằng khoảng 6 phút. Có thể gọi đây là write latency? **Không.** Đó là sample age theo event timestamp. Cần đo request duration hoặc event-to-ACK/visibility bằng các mốc riêng.

### Bài F — Counter Telegraf

`metrics_written` tăng 1.000 rồi 1.500. Có thể tính 500 metric giữa hai lần đo không? **Có nếu đã xác minh field là counter lũy kế và không có reset**; nếu plugin phát delta theo chu kỳ thì không lấy difference lần nữa.

## 13. Quy trình vận hành và checklist

Trước khi tuyên bố luồng ingest ổn định, kiểm tra:

- **Throughput:** có expected point/s, request/s, bytes/s; ghi rõ point/metric/field values.
- **Latency:** có request duration p50/p95/p99; phân biệt collect, queue, ACK và query visibility.
- **Completeness:** có inventory thiết bị, cadence kỳ vọng, count theo device/window, missing/gap và late arrivals.
- **Telegraf:** theo dõi `metrics_gathered`, `metrics_written`, `metrics_dropped`, `metrics_rejected`, `write_errors`, `buffer_size`, `buffer_limit`, `write_time_ns`.
- **HTTP:** lưu response code/body, phân loại 204/4xx/422/429/5xx theo sản phẩm; không retry mù.
- **Timestamp:** đồng bộ UTC, kiểm tra precision và event time; không dùng `_time` như write time nếu nguồn gắn event timestamp.
- **Backpressure:** nếu queue tăng, xác định tốc độ input/output và thời gian còn lại trước buffer limit; không chỉ tăng buffer để che vấn đề.
- **Recovery:** sau khi network/server phục hồi, xác nhận backlog được drain, missing samples có được replay và không tạo duplicate sai.
- **Dashboard/alert:** hiển thị riêng từng thiết bị hoặc zone; ngưỡng theo SLA, không để trung bình toàn hệ thống che một nguồn đã dừng.
- **Bằng chứng:** giữ số liệu thử nghiệm, truy vấn, HTTP response và phiên bản Telegraf/InfluxDB để so sánh trước/sau thay đổi.

## 14. Kết luận

Đo thông lượng, độ trễ và độ đầy đủ là ba góc nhìn bổ sung nhau của một luồng ghi. **Throughput** cho biết năng lực xử lý, **latency** cho biết thời gian chờ, còn **completeness** cho biết dữ liệu kỳ vọng có thực sự tới nơi hay không. Telegraf `inputs.internal` cung cấp số liệu thiết yếu về gather, output, buffer, lỗi và thời lượng write; Flux giúp đếm mẫu theo cửa sổ và thiết bị; client instrumentation bổ sung request rate, payload bytes, phân vị latency và visibility delay.

Một luồng ghi chỉ được xem là đáng tin khi tốc độ phù hợp nhu cầu, queue không tăng mất kiểm soát, lỗi/rejected/dropped được phát hiện, và số mẫu thực nhận khớp lịch kỳ vọng trong giới hạn cho phép. Hãy đo cả phía gửi lẫn phía lưu trữ, định nghĩa rõ từng mốc thời gian và giữ inventory/sequence độc lập để phát hiện mất dữ liệu.

### Tài liệu chính thức

- [Telegraf — Internal input plugin và các field internal_agent, internal_gather, internal_write](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/).
- [Telegraf — cách output batch metric, retry và xử lý buffer đầy](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/).
- [Telegraf — cấu hình agent, interval, flush và buffer](https://docs.influxdata.com/telegraf/v1/configuration/).
- [InfluxDB OSS 2.x — Write API /api/v2/write](https://docs.influxdata.com/influxdb/v2/api/write/).
- [InfluxDB OSS 2.x — troubleshooting write responses và rejected points](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
- [InfluxDB OSS 2.x — các HTTP response code](https://docs.influxdata.com/influxdb/v2/api/response-codes/).
- [InfluxDB Cloud TSM — write bất đồng bộ và eventual consistency](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/).
- [InfluxDB 3 Core — write response, partial write và accept_partial](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) và [elapsed()](https://docs.influxdata.com/flux/v0/stdlib/universe/elapsed/).
