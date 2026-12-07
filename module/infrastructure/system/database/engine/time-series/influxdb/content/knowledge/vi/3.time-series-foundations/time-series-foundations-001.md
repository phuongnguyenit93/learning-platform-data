# Phân biệt thời gian sự kiện, thời gian thu thập và thời gian ghi

> **Chương:** Nền tảng thời gian. **Ngữ cảnh:** InfluxDB cho metrics, cảm biến và sự kiện; các ví dụ ghi/truy vấn cụ thể sử dụng **InfluxDB OSS 2.x**, **line protocol**, **Telegraf** và **Flux**. Khái niệm ba mốc thời gian áp dụng rộng hơn InfluxDB, nhưng API và ngôn ngữ truy vấn có thể khác ở các thế hệ InfluxDB.

Một biểu đồ có thể hiện nhiệt độ **29,4°C lúc 10:00**, trong khi cảm biến đo lúc 09:59:54, cổng thu nhận lúc 10:00:03, và cơ sở dữ liệu tiếp nhận lúc 10:00:15. Nếu ba thời điểm này bị đánh đồng, hệ thống dễ tính sai độ trễ, cảnh báo trễ, mất mẫu khi truy vấn và tổng hợp sai các cửa sổ thời gian.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa và phân biệt **thời gian sự kiện** (`event time`), **thời gian thu thập** (`collection time`) và **thời gian ghi** (`write/ingestion time`).
2. Xác định mỗi thời điểm do thiết bị, tác nhân thu thập hay hệ thống nhận dữ liệu ghi nhận; nhận biết khi nào hai mốc trùng nhau.
3. Giải thích InfluxDB lưu **một timestamp chính cho mỗi point** ở đâu trong `line protocol` và vì sao cột `_time` không mặc nhiên là thời gian ghi.
4. Phân tích độ trễ, dữ liệu đến muộn/không theo thứ tự, lệch đồng hồ, timestamp precision, múi giờ và ảnh hưởng đến truy vấn, retention và cảnh báo.
5. Thực hành ghi dữ liệu có mốc thời gian rõ ràng và dùng **Flux** tính chênh lệch giữa thời gian sự kiện, thu thập và bắt đầu gửi.
6. Cấu hình một luồng Telegraf có timestamp từ payload và nhận biết giới hạn của phép đo “thời gian ghi”.

## 2. Ba chiếc đồng hồ của một điểm dữ liệu

### 2.1 Định nghĩa theo mốc quan sát

| Ký hiệu | Tên | Câu hỏi cần trả lời | Ai thường nắm mốc này? | Ví dụ |
|---|---|---|---|---|
| `t_event` | **Thời gian sự kiện** | Hiện tượng xảy ra hoặc giá trị được quan sát **khi nào**? | Cảm biến, ứng dụng tạo sự kiện, nguồn log | Cảm biến đo nhiệt độ lúc 10:00:00 UTC |
| `t_collect` | **Thời gian thu thập** | Thành phần thu thập nhận/đọc mẫu **khi nào**? | Telegraf, agent, gateway, scraper | Gateway nhận bản tin lúc 10:00:05 UTC |
| `t_write` | **Thời gian ghi/tiếp nhận** | Yêu cầu ghi được hệ thống lưu trữ tiếp nhận/xử lý **khi nào**? | InfluxDB, client gửi ghi và hệ thống quan sát request | Server xác nhận ghi thành công gần 10:00:12 UTC |

**Quy ước:** Một pipeline có thể có nhiều gateway, hàng đợi và bộ xử lý. Ở đây, `t_collect` là lần **thu thập được xác định rõ** (ví dụ Telegraf đọc/nhận metric), còn `t_write` là mốc tiếp nhận ghi tại InfluxDB. Nếu cần chính xác hơn, đặt tên từng điểm đo như `gateway_received_at`, `telegraf_received_at`, `write_request_started_at`, `write_ack_received_at`. Không nên gộp các mốc trung gian khi đánh giá SLA.

**Không phải lúc nào cũng có đủ ba timestamp.** Một điểm InfluxDB thông thường chỉ mang `_time` và giá trị đo; muốn phân biệt thêm các mốc cần **instrumentation** và đưa chúng vào trường dữ liệu hoặc hệ thống log/trace riêng.

### 2.2 Một ví dụ tuyến thời gian

```mermaid
sequenceDiagram
    participant S as Cảm biến
    participant G as Gateway / Telegraf
    participant Q as Hàng đợi / bộ đệm
    participant I as InfluxDB OSS 2.x
    S->>S: 10:00:00Z đo nhiệt độ (t_event)
    S->>G: Phát bản tin telemetry
    Note over G: 10:00:05Z thu thập (t_collect)
    G->>Q: Xếp hàng / batch
    Q->>I: Gửi line protocol
    Note over I: Khoảng 10:00:12Z ghi/nhận (t_write)
    I-->>G: Phản hồi HTTP
```

Trong ví dụ, giả sử đồng hồ các thành phần đã đồng bộ:

- **Độ trễ từ sự kiện đến thu thập:** `t_collect − t_event = 5 giây`.
- **Độ trễ từ thu thập đến ghi:** `t_write − t_collect = 7 giây`.
- **Độ trễ đầu cuối:** `t_write − t_event = 12 giây`.

Khi cả ba mốc tin cậy và cùng chuẩn thời gian, `độ trễ đầu cuối = độ trễ thu thập + độ trễ từ thu thập đến ghi`.

Cần phân biệt **thời điểm bắt đầu gửi HTTP** và **thời điểm máy chủ đã nhận/ghi**: chúng khác nhau do mạng, thời gian xếp hàng, xử lý và phản hồi. `write_request_started_at` là mốc đo ở client, **không phải bằng chứng đã commit vào InfluxDB**. Thời điểm client nhận HTTP `204 No Content` chỉ cho biết yêu cầu ghi đã thành công theo API; nó cũng không chứng minh chính xác timestamp nội bộ của lần ghi.

### 2.3 Tại sao ba mốc có thể trùng nhau?

- **Metric lấy mẫu trực tiếp:** Agent đọc CPU usage rồi tạo metric ngay; `t_event` (thời điểm quan sát) có thể **xấp xỉ** `t_collect`.
- **Dữ liệu push từ cảm biến:** Thiết bị đo lúc 10:00 nhưng khi mất mạng mới phát lúc 10:05; `t_event` khác xa `t_collect`.
- **Sự kiện ứng dụng có hàng đợi:** Dịch vụ tạo order lúc 10:00:00, collector nhận Kafka message lúc 10:00:03, dữ liệu đến InfluxDB lúc 10:01:00; thời gian ghi phụ thuộc cơ chế batch, retry và tải hệ thống.
- **Nguồn không cấp timestamp:** Collector thường gán thời điểm nhận/đọc; khi ấy **mốc được lưu thay cho event time thực**, không thể khôi phục chính xác thời điểm sự kiện nếu thông tin đã mất.

## 3. InfluxDB thực sự lưu timestamp nào?

### 3.1 Timestamp chính của point

Một dòng **line protocol** gồm `measurement`, `tags`, `fields` và **timestamp tùy chọn**:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=29.4 1704067200
```

Với yêu cầu ghi được đặt `precision=s`, `1704067200` nghĩa là **2024-01-01T00:00:00Z**. Nếu đó là thời gian đo, InfluxDB sẽ lưu thời gian đo là timestamp chính; truy vấn Flux sẽ hiển thị nó ở cột **`_time`**.

Nếu bỏ timestamp ở cuối:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=29.4
```

**InfluxDB OSS 2.x dùng thời gian hệ thống của máy chủ tại lúc nhận dữ liệu để gán timestamp**. Khi đó `_time` gần **thời gian ghi/tiếp nhận**, không còn bảo toàn event time nếu sự kiện đã xảy ra trước đó. Không nên suy luận rằng `_time` luôn là lúc cảm biến đo, hoặc luôn là lúc Telegraf nhận: **ý nghĩa `_time` phụ thuộc thời điểm mà người gửi đã chọn và đặt vào line protocol**.

> **Quy tắc thiết kế:** Nếu cần phân tích chuỗi dữ liệu theo thời điểm hiện tượng xảy ra, đặt **event time** làm timestamp chính. Lưu thêm các mốc khác khi cần phân tích độ trễ, kiểm toán hay vận hành.

### 3.2 Một point không có ba timestamp mặc định

InfluxDB không tự sinh ba cột `event_time`, `collection_time` và `write_time` cho một point. Bạn có thể thiết kế schema gồm:

- `_time`: thời gian sự kiện (timestamp chính).
- `collected_at_ms`: thời gian collector đọc/nhận, lưu ở **field kiểu integer** (Unix milliseconds).
- `send_started_at_ms`: thời gian bắt đầu gửi HTTP, lưu ở **field kiểu integer**; chỉ là mốc quan sát **trước** khi ghi.
- `temperature_c`: field số đo; `device_id`, `site`: **tags** có cardinality được kiểm soát.

`write_ack_received_at` đo **sau khi có HTTP response**, nên không thể biết trước lúc tạo point lần đầu. Nếu bắt buộc theo dõi mốc đó, ghi vào log/trace của client hoặc một bản ghi audit riêng và đối soát bằng ID thích hợp. Không gán nhãn “server commit time” cho một trường mà client tự đo trước khi gửi.

**Cẩn trọng với trùng point:** Trong InfluxDB OSS 2.x (engine TSM), một point được nhận diện theo **measurement + toàn bộ tag set + timestamp**. Ghi lại cùng bộ ba này có thể hợp nhất các field; nếu trùng field key, giá trị mới thay giá trị cũ. Việc gửi bổ sung `write_ack` vào cùng point sẽ mang ý nghĩa **cập nhật field**, không bảo đảm tạo sự kiện lịch sử thứ hai.

### 3.3 Timestamp precision và múi giờ

| Biểu diễn | Mốc cố định 2024-01-01T00:00:00Z | Ý nghĩa |
|---|---:|---|
| Unix seconds (`s`) | `1704067200` | Số giây từ epoch |
| Unix milliseconds (`ms`) | `1704067200000` | Số mili giây |
| Unix microseconds (`us`) | `1704067200000000` | Số micro giây |
| Unix nanoseconds (`ns`) | `1704067200000000000` | Số nano giây |
| RFC3339 UTC | `2024-01-01T00:00:00Z` | Cách hiển thị con người đọc |

Ở **InfluxDB OSS 2.x**, HTTP `POST /api/v2/write` và CLI `influx write` mặc định hiểu Unix timestamp theo **nanoseconds** nếu không chỉ định precision. Phải khai báo đúng `precision=s` / `--precision s` khi gửi `1704067200`; nếu bỏ qua, InfluxDB có thể hiểu đó là số nanosecond từ 1970, dẫn đến điểm nằm ở **thời gian sai**, bị retention từ chối hoặc không xuất hiện trong khoảng truy vấn.

Múi giờ không làm thay đổi khoảnh khắc thực: `2024-01-01T00:00:00Z` tương đương **07:00:00 ngày 01/01/2024 tại UTC+07:00**. Ngược lại, `2024-01-01 00:00:00 +07:00` là `2023-12-31T17:00:00Z`. Nên chuẩn hóa epoch/UTC ở pipeline và chỉ đổi múi giờ ở lớp hiển thị. “Lệch 7 giờ” có thể do hiển thị múi giờ, không nhất thiết là đồng hồ hỏng.

**Độ chính xác** (`precision`) không đồng nghĩa **độ đúng** (`accuracy`). Timestamp có 9 chữ số nanosecond vẫn có thể sai hàng phút do clock skew. Không chọn precision chi tiết hơn khả năng lấy mẫu thực tế chỉ để dữ liệu “trông chính xác hơn”.

## 4. Độ trễ được đo như thế nào?

### 4.1 Các công thức

Đặt:

```text
collection_delay = t_collect - t_event
post_collection_delay = t_write - t_collect
end_to_end_delay = t_write - t_event
```

Khi đồng hồ đồng bộ, đường đi có thứ tự và mốc đúng nghĩa, các độ trễ thường không âm. Tuy nhiên, các hệ thống phân tán có thể trả giá trị âm do **đồng hồ thiết bị chạy nhanh, timestamp bị gắn sai múi giờ, gửi dữ liệu tương lai** hoặc chọn sai thời điểm thu thập. Không tự động ép độ trễ âm thành 0: làm thế sẽ che lỗi đồng bộ.

**Hai loại thời gian cần tách:**

- **Wall-clock time:** ngày giờ UTC/epoch dùng gắn sự kiện qua nhiều máy; chịu ảnh hưởng điều chỉnh đồng hồ.
- **Monotonic duration:** khoảng thời gian đo bằng đồng hồ đơn điệu bên trong **cùng một tiến trình/máy**, thích hợp đo thời lượng HTTP request hoặc batch; không được đem giá trị monotonic làm timestamp epoch trong line protocol.

### 4.2 Phép đo tốt và phép đo không hợp lệ

| Phép đo | Kết luận hợp lệ | Giới hạn |
|---|---|---|
| `t_collect − t_event` | Ước lượng độ trễ đầu vào từ thiết bị đến collector | Cần đồng bộ clock giữa thiết bị và collector |
| `t_send_started − t_collect` | Thời gian lưu chờ/batch trước khi bắt đầu gửi | **Chưa bao gồm** mạng, server và phản hồi |
| `t_ack_received − t_send_started` | Thời lượng một lượt gửi theo góc nhìn client | Không đồng nghĩa nội bộ DB commit đúng lúc nhận ACK |
| `now() − _time` ở thời điểm query | **Tuổi của dữ liệu tại lúc truy vấn** | Không phải ingestion latency nếu `_time` là event time |
| `t_write − t_event` khi có số đo server đáng tin | Độ trễ từ sự kiện đến ghi | Cần telemetry bổ sung; InfluxDB không tự cấp mốc này cho từng point |

Các percentiles như p50, p95, p99 giúp phát hiện độ trễ tăng đột biến tốt hơn việc chỉ nhìn trung bình. Cần đo riêng *collection lag*, *buffering/transport lag* và tỷ lệ request lỗi/retry để định vị nút thắt.

## 5. Thực hành InfluxDB 2.x — bảo toàn thời gian sự kiện

Phần này cố ý dùng mốc **2024-01-01T00:00:00Z** cố định để có thể kiểm chứng bằng kết quả số học, bất kể ngày đang thực hành. **Vì là dữ liệu lịch sử**, hãy tạo bucket thử nghiệm riêng **không giới hạn retention** (`retention=0`), rồi xóa bucket khi hoàn tất. Bucket sản xuất nên chọn retention hữu hạn đúng chính sách.

**Điều kiện:** InfluxDB OSS **2.x** đang chạy trên `http://localhost:8086`; organization `plant-ops` đã tồn tại; đã cài **CLI `influx` 2.x**; token có quyền tạo bucket, ghi và truy vấn trong phạm vi cần thiết. Ví dụ lệnh dưới đây dùng **Bash**; PowerShell cần điều chỉnh cách đặt biến môi trường và dấu nháy.

### Bước 1 — Tạo bucket thử nghiệm

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="THAY_BANG_TOKEN_HOP_LE"

# Nếu bucket time_lab đã tồn tại, bỏ qua lệnh tạo.
influx bucket create --org "$INFLUX_ORG" \
  --name time_lab --retention 0

influx bucket list --org "$INFLUX_ORG"
```

`retention=0` nghĩa là **lưu vô thời hạn** cho bài thử nghiệm. Không để bucket này tích lũy dữ liệu thật không giới hạn mà không có người quản lý.

### Bước 2 — Viết hai điểm có event time và mốc thu thập/gửi

Giả sử cùng cảm biến `s-01` phát hai giá trị:

| Point | Event UTC | Thu thập UTC | Bắt đầu gửi UTC | Nhiệt độ |
|---|---|---|---|---:|
| A | 00:00:00 | 00:00:05 | 00:00:12 | 28,4°C |
| B | 00:00:10 | 00:00:11 | 00:00:15 | 28,9°C |

Vì `_time` được chọn là event time, hai dòng line protocol như sau:

```text
env_reading,device_id=s-01,site=hcm temperature_c=28.4,collected_at_ms=1704067205000i,send_started_at_ms=1704067212000i 1704067200
env_reading,device_id=s-01,site=hcm temperature_c=28.9,collected_at_ms=1704067211000i,send_started_at_ms=1704067215000i 1704067210
```

Ghi vào bucket bằng **CLI 2.x** với `--precision s`:

```bash
influx write --org "$INFLUX_ORG" --bucket time_lab --precision s \
  'env_reading,device_id=s-01,site=hcm temperature_c=28.4,collected_at_ms=1704067205000i,send_started_at_ms=1704067212000i 1704067200'

influx write --org "$INFLUX_ORG" --bucket time_lab --precision s \
  'env_reading,device_id=s-01,site=hcm temperature_c=28.9,collected_at_ms=1704067211000i,send_started_at_ms=1704067215000i 1704067210'
```

**Đọc kỹ:** Các số `collected_at_ms` và `send_started_at_ms` ở đây là **giá trị giả lập để minh họa**; không phải metadata InfluxDB tự đo. Dấu `i` xác định field **integer**. Timestamp cuối mỗi dòng là Unix **seconds**, được chuyển đúng nhờ `--precision s`.

Có thể dùng HTTP API 2.x để thay thế lệnh CLI:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/write?org=$INFLUX_ORG&bucket=time_lab&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'env_reading,device_id=s-02,site=hcm temperature_c=27.8,collected_at_ms=1704067203000i,send_started_at_ms=1704067209000i 1704067200'
```

HTTP ghi thành công trả **204 No Content**; code này không xuất ra một server commit timestamp của từng point.

### Bước 3 — Dùng Flux để xem thời gian gốc và tính độ trễ

Truy vấn đúng cú pháp **Flux dành cho InfluxDB 2.x**:

```flux
from(bucket: "time_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_reading")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or
    r._field == "collected_at_ms" or
    r._field == "send_started_at_ms"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> map(fn: (r) => ({
    r with
    event_to_collect_ms:
      r.collected_at_ms - (int(v: r._time) / 1000000),
    collect_to_send_ms:
      r.send_started_at_ms - r.collected_at_ms,
    event_to_send_ms:
      r.send_started_at_ms - (int(v: r._time) / 1000000)
  }))
  |> keep(columns: [
    "_time", "device_id", "site", "temperature_c",
    "event_to_collect_ms", "collect_to_send_ms", "event_to_send_ms"
  ])
  |> sort(columns: ["_time"])
```

Ý nghĩa của phép tính:

- `int(v: r._time)` chuyển thời gian Flux sang Unix **nanoseconds**; chia `1000000` để đưa về **milliseconds**.
- `pivot()` chuyển các hàng `_field`/`_value` thành cột riêng để tính với hai field mốc thời gian.
- `event_to_collect_ms` đo thời gian tới collector; `collect_to_send_ms` đo chờ tới lúc **bắt đầu** gửi; `event_to_send_ms` là tổng đến lúc bắt đầu gửi, **không** phải `event_to_write_ms`.

Kết quả mong đợi (lệnh HTTP tùy chọn thêm dòng `s-02`, bảng bên dưới chỉ ghi hai point `s-01`):

| `_time` (UTC) | `device_id` | `event_to_collect_ms` | `collect_to_send_ms` | `event_to_send_ms` |
|---|---|---:|---:|---:|
| 2024-01-01 00:00:00 | s-01 | 5000 | 7000 | 12000 |
| 2024-01-01 00:00:10 | s-01 | 1000 | 4000 | 5000 |

Bạn có thể chạy script trên trong **Data Explorer** của InfluxDB 2.x hoặc đặt đoạn Flux vào tham số query của CLI. Ví dụ rút gọn để xác minh timestamp:

```bash
influx query --org "$INFLUX_ORG" '
from(bucket: "time_lab")
  |> range(start: 2024-01-01T00:00:00Z, stop: 2024-01-01T00:01:00Z)
  |> filter(fn: (r) => r._measurement == "env_reading")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> sort(columns: ["_time"])
'
```

**Kiểm chứng quan trọng:** Dù bạn chạy lệnh `influx write` vào một ngày khác năm 2024, `_time` của điểm vẫn là ngày **01/01/2024**, vì bạn đã cung cấp event time một cách tường minh. Cột `_time` **không đổi thành ngày chạy CLI**.

### Bước 4 — So sánh với dữ liệu không gửi timestamp

```bash
influx write --org "$INFLUX_ORG" --bucket time_lab \
  'arrival_demo,device_id=s-01 temperature_c=30.1'
```

Ở dòng này, InfluxDB tự gán timestamp theo đồng hồ máy chủ lúc ghi. Nếu truy vấn chỉ trong **2024-01-01**, điểm `arrival_demo` sẽ **không** nằm trong khoảng đó. Dùng truy vấn `range(start: -15m)` ngay sau khi ghi để thấy mốc `_time` hiện tại.

Kết luận từ thực hành: **chỉ nhìn `_time` không đủ để kết luận ý nghĩa nghiệp vụ của timestamp**. Phải xem thiết kế schema và quy tắc gắn timestamp của nguồn.

## 6. Telegraf: thời gian thu thập đến từ đâu?

Telegraf là agent/plugin thu metrics, cảm biến và sự kiện. Quy trình thường đi theo **input → processor/aggregator (nếu có) → output**, có thể qua batch và flush interval. Một điểm quan trọng: **thời điểm Telegraf gửi ra output không tự động thay thế timestamp của metric đã có**.

### 6.1 Hai trường hợp phổ biến

**Trường hợp A — timestamp do nguồn phát ra.** Một cảm biến gửi JSON:

```json
{
  "device_id": "sensor-01",
  "temperature_c": 28.4,
  "event_ts_ms": 1704067200000
}
```

Với input plugin hỗ trợ `json_v2`, có thể chọn `event_ts_ms` làm timestamp của metric. Ví dụ sau dùng input `file` chỉ để minh họa parser, không phụ thuộc broker MQTT hay thiết bị thật:

```toml
[[inputs.file]]
  files = ["./sensor-event.json"]
  data_format = "json_v2"

  [[inputs.file.json_v2]]
    measurement_name = "env_sensor"
    timestamp_path = "event_ts_ms"
    timestamp_format = "unix_ms"

    [[inputs.file.json_v2.tag]]
      path = "device_id"
      rename = "device_id"

    [[inputs.file.json_v2.field]]
      path = "temperature_c"
      rename = "temperature_c"
      type = "float"

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  organization = "plant-ops"
  bucket = "time_lab"
  token = "$INFLUX_WRITE_TOKEN"
```

Trong trường hợp này, parser đặt metric timestamp theo **Unix milliseconds trong payload**, và `outputs.influxdb_v2` gửi nó tới InfluxDB 2.x. Cấu hình mẫu chỉ mô tả cấu trúc; để chạy cần tạo `sensor-event.json` với JSON trên, thiết lập token ghi, và khởi động Telegraf phù hợp môi trường. Bucket thử nghiệm đặt retention vô hạn ở mục 5 để dữ liệu năm 2024 có thể được ghi và kiểm tra.

**Trường hợp B — nguồn không có timestamp.** Với `json_v2`, nếu không khai báo `timestamp_path`, parser dùng thời gian hiện tại ở lúc tạo metric. Đây thường gần **collection time**, không phải event time có nguồn gốc. Nếu khai báo `timestamp_path` nhưng đường dẫn không tìm thấy giá trị, parser cũng có thể dùng thời gian hiện tại; cần theo dõi sự kiện thiếu timestamp thay vì âm thầm coi dữ liệu là đúng.

Một số plugin input Telegraf còn có tùy chọn `time_source` như `metric` (giữ timestamp của metric), `collection_start` hoặc `collection_end`. **Tính khả dụng phụ thuộc loại plugin và phiên bản Telegraf**; tùy chọn này không áp dụng cho mọi service input. Do đó không nên giả định “Telegraf luôn đặt timestamp lúc thu thập” hoặc “Telegraf luôn giữ event time”, mà cần kiểm tra đúng cấu hình input, parser, processor và output.

### 6.2 Ghi lại provenance của timestamp

Nếu dữ liệu đến từ nhiều nhà cung cấp, hữu ích khi khai báo quy ước:

| Thành phần | Gợi ý lưu trữ | Vì sao |
|---|---|---|
| Event timestamp | `_time` | Đồ thị/truy vấn theo thời gian hiện tượng |
| Nguồn đồng hồ | Tag ít biến thể như `time_origin=device` hoặc `time_origin=collector` | Phân biệt nguồn thật và thời gian suy diễn |
| Thời điểm collector nhận | Field `collected_at_ms` | Tính trễ ở tầng nhận dữ liệu |
| Bắt đầu gửi batch | Log/trace ở output, có thể gắn correlation ID | Tính thời gian chờ trong agent và mạng |
| HTTP ACK/failed retry | Log/metrics của agent hoặc gateway | Xác định sức khỏe pipeline; không tự có trong point |

**Không nên** biến mỗi timestamp hoặc ID request duy nhất thành một tag: cardinality tăng rất nhanh. Tag phù hợp cho giá trị hay lọc/nhóm như `device_id`, `site` và loại nguồn đồng hồ có số lượng nhỏ; mốc thời gian phụ là **field**, metadata log hoặc trace.

## 7. Sự kiện đến muộn và thứ tự dữ liệu

### 7.1 Thứ tự sự kiện khác thứ tự ghi

Giả sử ba sự kiện theo event time:

| Sự kiện | `t_event` | `t_collect` | `t_write` |
|---|---|---|---|
| A | 10:00:00 | 10:00:01 | 10:00:02 |
| B | 10:00:05 | 10:00:06 | **10:00:30** (batch chờ) |
| C | 10:00:10 | 10:00:11 | 10:00:12 |

**Thứ tự xảy ra:** A → B → C. **Thứ tự ghi:** A → C → B. Nếu dùng event time làm `_time`, khi truy vấn và `sort(columns: ["_time"])`, bạn vẫn thấy **A → B → C** theo lịch sử hiện tượng, dù B đến sau C.

Nhưng nếu bỏ event timestamp và để server gán giờ nhận, B sẽ mang thời điểm khoảng **10:00:30**, tạo ra lịch sử **sai về thời điểm sự kiện**. Đó là lý do nên bảo toàn event time cho dữ liệu từ mạng không ổn định.

### 7.2 Tác động đến `range()` và cửa sổ tổng hợp

Với Flux trong InfluxDB 2.x:

```flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

`range()` lọc **`_time`**, còn `aggregateWindow()` phân điểm vào cửa sổ theo **timestamp chính**. Do vậy:

- Điểm được ghi **hôm nay** nhưng event time của **ba ngày trước** không xuất hiện trong `range(start: -1h)`.
- Điểm có `_time` nằm trong cửa sổ 10:00–10:05 sẽ tham gia tính trung bình cửa sổ đó, **kể cả khi đến DB lúc 10:10**, miễn dữ liệu vẫn tồn tại và truy vấn được chạy lại.
- Nếu một **Flux task** đã tính và lưu kết quả cho cửa sổ 10:00–10:05 trước khi B đến, kết quả lưu trước đó **không tự động chính xác lại** chỉ vì dữ liệu gốc đến muộn. Cần thiết kế lookback/recompute hoặc cơ chế xử lý trễ phù hợp, tránh nhân đôi kết quả.

### 7.3 Retention cũng dựa vào timestamp của point

Trong InfluxDB OSS 2.x, retention của bucket dựa trên **thời gian của dữ liệu được lưu**, không dựa trên thời điểm client gửi request. Ví dụ bucket giữ **7 ngày**: một cảm biến offline **10 ngày** rồi gửi dữ liệu cũ có event timestamp từ 10 ngày trước có thể bị **từ chối vì vượt retention**; dữ liệu đã ghi sẽ được dọn theo chính sách shard group và chu kỳ enforcement. Nếu bỏ timestamp để “ghi cho được”, bạn sẽ làm mất mốc lịch sử và biến mẫu cũ thành mẫu mới.

**Giải pháp thiết kế:** quy định khoảng late-arrival được chấp nhận (ví dụ 24 giờ), chọn retention đủ dài, lập quy trình backfill nếu cần và cân nhắc bucket riêng cho phục hồi. Không dùng thời gian ghi thay event time như một mẹo né retention khi yêu cầu phân tích vẫn phụ thuộc thời gian sự kiện.

### 7.4 Trùng timestamp khi nhiều mẫu cùng giây

Nếu cảm biến gửi hai mẫu ở 10:00:00.100 và 10:00:00.900, nhưng client làm tròn cả hai thành `precision=s` và dùng cùng measurement/tags, InfluxDB 2.x có thể coi chúng là **cùng point** và cập nhật field thay vì lưu hai bản ghi độc lập. Chọn độ phân giải timestamp đủ để phân biệt mẫu (millisecond nếu thiết bị đo ở millisecond); kiểm soát đồng hồ và đặc tính nguồn. **Không** thêm tag timestamp/UUID cho mỗi mẫu chỉ để né trùng lặp mà không cân nhắc cardinality.

## 8. Ba tình huống ứng dụng

### 8.1 Monitoring CPU và metrics server

Agent đọc CPU tại thời điểm hiện tại; `t_event` gần `t_collect`. Nếu đẩy mỗi 10 giây, timestamp của metric nên phản ánh **lúc lấy mẫu**, còn `t_write` có thể xảy ra sau đó vì batch hoặc mạng. Trong downtime, việc agent tự gán thời gian mới cho số đo cũ sẽ che khoảng trống thực tế.

**Cảnh báo phù hợp:** phát hiện mất dữ liệu mới theo ngưỡng tuổi của `_time`, kết hợp theo dõi kết nối/ghi lỗi. Cẩn trọng: “điểm cuối cùng quá cũ” có thể do nguồn đã dừng phát, do collector lỗi hoặc do DB không nhận; cần thêm telemetry để phân biệt.

### 8.2 Cảm biến IoT đôi khi mất mạng

Thiết bị ghi một mẫu mỗi phút kèm event timestamp chuẩn UTC, lưu đệm trên thiết bị rồi gửi bù khi có sóng. Muốn phân tích biểu đồ nhiệt độ theo diễn biến thật, **giữ nguyên timestamp của thiết bị**; theo dõi `collection_delay` và `end_to_end_delay` riêng để giám sát mạng. Thiết bị phải có đồng hồ được đồng bộ hoặc ít nhất có cơ chế đánh dấu timestamp không đáng tin cậy.

### 8.3 Sự kiện nghiệp vụ và queue

Một ứng dụng tạo `payment_authorized` lúc 12:00:00, collector đọc message lúc 12:00:05 và InfluxDB nhận batch lúc 12:00:40. Nếu phân tích số lượng thanh toán theo phút, event time đưa sự kiện vào **phút 12:00**. Nếu giám sát độ trễ xử lý, cần **cả mốc tạo sự kiện và các mốc pipeline**, không dùng một mình `_time`.

Với event cần giữ **mọi bản ghi** riêng biệt, đừng quên InfluxDB 2.x nhận diện point theo measurement/tags/timestamp. Nếu nhiều sự kiện có cùng timestamp và cùng tag set, thiết kế series/key phù hợp hoặc dùng hệ thống event log chuyên dụng song song; đừng lạm dụng UUID làm tag không giới hạn.

## 9. Những lỗi chẩn đoán được từ timestamp

| Hiện tượng quan sát | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Dữ liệu vừa ghi nhưng truy vấn `-1h` rỗng | Point mang event time cũ, timestamp ghi nhầm precision hoặc timestamp tương lai | Kiểm tra line protocol, `precision`, mở rộng `range`, xem `_time` thực |
| Biểu đồ tụ nhiều điểm tại lúc mạng hồi phục | Điểm được gán giờ **thu thập/ghi** thay event time | Kiểm tra payload, parser Telegraf `timestamp_path`, quy tắc fallback |
| Chênh lệch âm giữa sự kiện và collector | Nguồn đồng hồ sai, múi giờ bị xử lý hai lần hoặc chọn sai mốc đo | Đối chiếu UTC và offset, đồng bộ NTP/chrony, kiểm tra timestamp nguồn |
| Thiết bị UTC+07 lệch 7 giờ trên dashboard | UI hiển thị UTC thay giờ địa phương hoặc parse sai chuỗi không có timezone | Đối chiếu ISO 8601 có `Z`/offset, cấu hình timezone ở UI |
| 2 mẫu cùng một giây chỉ thấy 1 | Precision quá thô; measurement, tags và timestamp trùng nhau | Kiểm tra sample rate, precision và cơ chế duplicate point |
| HTTP gửi thành công nhưng không có số liệu kỳ vọng | Parser bị sai field/tags, query lọc sai `_field`, timestamp ngoài khoảng | Xem response, sample line protocol, query theo measurement trước |
| Backfill dữ liệu cũ bị từ chối | Timestamp nằm ngoài retention cho phép hoặc nằm ngoài miền timestamp hợp lệ | Kiểm tra HTTP error, retention bucket, timestamp thực và precision |
| Cảnh báo “mất tín hiệu” sai khi batch chậm | Nhìn vào tuổi `_time` mà không theo dõi pipeline ingestion | Theo dõi buffer, queue, retry, ACK và heartbeat riêng |
| Giá trị tổng hợp theo phút không cập nhật sau gửi bù | Task xử lý cửa sổ đã chạy trước lúc late data tới | Bổ sung lookback/recompute, kiểm tra task run và bucket đích |
| CPU usage ở múi giờ hiện tại nhưng nhiệt độ năm 1970 | Một nguồn dùng milliseconds/seconds mà write endpoint hiểu nanoseconds | Kiểm tra `precision=ms/s`, timestamp epoch, không dùng clock UI để suy đoán |

### Checklist quan sát vận hành

- Đồng bộ UTC của sensor, gateway, collector và server bằng NTP/chrony hoặc cơ chế phù hợp; ghi lại nguồn đồng hồ.
- Lưu chính xác ý nghĩa `_time` trong tài liệu schema, nhất là khi nguồn thiếu timestamp.
- Chuẩn hóa đơn vị thời gian (`s`, `ms`, `us`, `ns`) tại điểm chuyển đổi, kiểm tra bằng một epoch mẫu cố định.
- Đo tỷ lệ message trễ, lag p95/p99, độ sâu hàng đợi, retry rate, độ trễ ACK và tỷ lệ điểm bị từ chối.
- Chọn cửa sổ query, lịch tổng hợp, retention và độ trễ chấp nhận được nhất quán với SLA.
- Đánh dấu các giá trị timestamp thiếu/suy diễn hoặc lỗi, thay vì biến chúng thành mốc “chính xác” không có cơ sở.
- Quan sát nguồn và output **riêng**: lỗi ingest có thể khiến biểu đồ trống dù sensor vẫn đo bình thường.

## 10. Khác biệt phiên bản cần nhớ

| Chủ đề | InfluxDB 1.x | **InfluxDB OSS 2.x** | InfluxDB 3.x |
|---|---|---|---|
| Timestamp của điểm | Line protocol, Unix timestamp theo precision | **Line protocol**, Unix timestamp theo precision | Line protocol; API v3 có quy tắc precision riêng |
| Truy vấn quen dùng | InfluxQL; một số bản/cấu hình có Flux | **Flux** qua `/api/v2/query`; có tuyến tương thích InfluxQL v1 khi cấu hình | SQL và InfluxQL là trọng tâm; không dùng Flux làm API truy vấn mặc định |
| Ghi dữ liệu minh họa | `/write` (API v1) | **`/api/v2/write`**, `precision=s/ms/us/ns` | `/api/v3/write_lp` hoặc API tương thích tùy sản phẩm |
| Ý nghĩa event/collection/write time | Là quy ước pipeline, không phải ba timestamp tự sinh | **Là quy ước pipeline, không phải ba timestamp tự sinh** | Vẫn phải định nghĩa nghiệp vụ rõ |

Các ví dụ `from(bucket: ...)`, `range()`, `pivot()` và `map()` trong bài này là **Flux cho InfluxDB 2.x**. Không đưa nguyên các script đó sang InfluxDB 3.x nếu chưa thiết kế lại truy vấn theo SQL/InfluxQL. Khi đổi thế hệ InfluxDB, luôn kiểm tra lại cách xác thực, endpoint ghi và precision được hỗ trợ, đặc biệt vì API v3 khác API v2 về tùy chọn mặc định.

## 11. Bài tập thực hành và tự kiểm tra

**Bài tập A — phân loại thời gian.** Cảm biến đo lúc 08:00:00Z, gateway nhận lúc 08:00:09Z và InfluxDB báo ghi thành công gần 08:00:20Z. Hãy xác định `t_event`, `t_collect`, `t_write` và chênh lệch 9 giây, 11 giây, 20 giây theo ba công thức. Cần nêu thêm giới hạn khi `t_write` chỉ được ước lượng từ thời điểm client nhận ACK.

**Bài tập B — sửa timestamp.** Một client gửi:

```text
sensor,device_id=dev01 temperature_c=28.0 1704067200
```

vào `/api/v2/write` và quên `precision=s`. Hãy giải thích tại sao `range(start: 2024-01-01T00:00:00Z)` không thấy điểm. **Gợi ý:** endpoint v2 mặc định là nanosecond, trong khi client đang gửi epoch theo giây.

**Bài tập C — Telegraf.** Một payload JSON có `event_ts_ms` nhưng parser dùng `timestamp_path` không tồn tại. Nêu tác động với biểu đồ khi thiết bị gửi bù sau 2 giờ; đề xuất bước kiểm thử parser và cách phát hiện trường timestamp bị thiếu. **Gợi ý:** thời gian của collector có thể thay thế event time nếu parser fallback.

**Bài tập D — biến động cửa sổ.** Điểm B có event time 10:00:05 nhưng write time 10:00:30. Một task tính trung bình cửa sổ 10:00:00–10:00:10 ngay lúc 10:00:20. Vì sao kết quả lưu có thể thiếu B? Hãy đề xuất chiến lược rerun/recompute hoặc chấp nhận độ trễ tối đa.

**Câu hỏi phản biện:**

1. Có thể khôi phục chính xác event time sau khi chỉ lưu timestamp do InfluxDB tự gán lúc nhận không? **Không**, trừ khi còn nguồn/log lưu thời gian sự kiện.
2. Có thể gọi `now() - _time` là ingestion lag không? **Không mặc nhiên**; đó là tuổi của point tại thời gian truy vấn.
3. Có thể ghi `collected_at_ms` làm tag để dễ lọc không? **Không nên** nếu giá trị gần như duy nhất trên mỗi mẫu, vì cardinality.
4. Tại sao phải biết ý nghĩa `_time` trước khi đặt retention hoặc đánh giá late arrivals? Vì **range, aggregation và retention** dựa vào timestamp lưu, không dựa vào “lúc nhìn thấy trên dashboard”.

## 12. Tổng kết bằng một quy ước rõ ràng

Một điểm telemetry có **thời gian của hiện tượng** (`t_event`), **thời gian hệ thống thu nhận** (`t_collect`) và **thời gian đi vào kho lưu trữ** (`t_write`). Ba mốc trả lời ba câu hỏi khác nhau. Khi dùng InfluxDB cho metrics, cảm biến và sự kiện, hãy chủ động chọn **ý nghĩa của timestamp chính `_time`**, khai báo đơn vị/múi giờ, giữ mốc bổ sung nếu cần đo độ trễ và theo dõi hệ thống ghi riêng để không suy đoán sai từ dữ liệu.

**Quy ước khuyến nghị:** bảo toàn event time cho phân tích lịch sử; thu thập timestamp ở collector nếu cần giám sát đầu vào; đo request/ACK ở client và lưu log khi cần phân tích thời gian ghi. Với pipeline không có event timestamp, cần thừa nhận dữ liệu đang đại diện cho **thời điểm thu thập/tiếp nhận**, thay vì quảng bá nó là thời gian sự kiện chính xác.

### Nguồn tài liệu chính thức

- [InfluxDB OSS 2.x — Line protocol và semantics của timestamp](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — ghi dữ liệu, precision và `/api/v2/write`](https://docs.influxdata.com/influxdb/v2/get-started/write/).
- [InfluxDB OSS 2.x — xử lý timestamp bằng Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/operate-on-timestamps/).
- [InfluxDB OSS 2.x — dữ liệu duplicate và chính sách hợp nhất field](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 2.x — retention theo timestamp và shard group](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [Telegraf — `json_v2` input data format, timestamp_path/format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/).
- [Telegraf — input plugin options và `time_source`](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/).
- [InfluxDB 3 Core — write API và khác biệt precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
