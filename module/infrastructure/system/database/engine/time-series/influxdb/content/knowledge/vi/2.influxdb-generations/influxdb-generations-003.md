# InfluxDB 2.x: organization, bucket, token và Flux

> **Phạm vi:** InfluxDB OSS **2.x** (ví dụ máy chủ tại `http://localhost:8086`) và ngôn ngữ **Flux**. Bài này thuộc chương **Các thế hệ InfluxDB**, nhằm làm rõ cách tổ chức, bảo vệ, ghi và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Các lệnh `influx` là **CLI 2.x**, tách biệt với tiến trình máy chủ `influxd`.

## 1. Sau bài học, bạn làm được gì?

- Giải thích được quan hệ giữa **organization**, **bucket**, **API token** và dữ liệu bên trong InfluxDB 2.x.
- Chọn được **tag**, **field**, **timestamp** và thời gian lưu giữ thích hợp cho luồng dữ liệu.
- Tạo bucket, cấp token quyền tối thiểu, ghi **line protocol**, truy vấn bằng **Flux** qua UI, CLI hoặc HTTP API.
- Tính trung bình theo cửa sổ thời gian, biến đổi dạng bảng, lập tác vụ tổng hợp định kỳ và nối Telegraf với InfluxDB 2.x.
- Nhận ra những chỗ khác nhau giữa InfluxDB 1.x, 2.x, 3.x để không dùng nhầm lệnh hoặc ngôn ngữ truy vấn.

## 2. InfluxDB 2.x nằm ở đâu trong các thế hệ?

| Khía cạnh | InfluxDB 1.x | **InfluxDB 2.x (trọng tâm)** | InfluxDB 3.x |
|---|---|---|---|
| Tổ chức lưu trữ phổ biến | `database` và `retention policy` | **`organization` → `bucket`**, retention gắn với bucket | Mô hình cơ sở dữ liệu/bảng của engine 3.x |
| Kiểu xác thực điển hình | Người dùng/mật khẩu, quyền database | **API token**, giới hạn quyền theo tài nguyên | Token/cơ chế bảo mật theo sản phẩm 3.x |
| Ngôn ngữ truy vấn | InfluxQL; một số bản có Flux nếu bật/cấu hình | **Flux** qua API v2; InfluxQL qua giao diện tương thích v1 nếu cấu hình phù hợp | **SQL và InfluxQL**; không hỗ trợ Flux theo đường chính thức |
| API ghi/truy vấn cần phân biệt | `/write`, `/query` kiểu v1 | `/api/v2/write`, `/api/v2/query` cho Flux | API/CLI của 3.x, có các endpoint tương thích tùy sản phẩm |

**Không đồng nhất các thế hệ.** Ví dụ `SELECT mean(...) FROM ...` là InfluxQL, **không phải** cú pháp Flux. Tương tự, không đưa một script Flux sang InfluxDB 3.x và kỳ vọng chạy nguyên vẹn. InfluxData vẫn hỗ trợ Flux cho 2.x nhưng đã chuyển Flux sang **maintenance mode** (duy trì, sửa lỗi quan trọng; không phát triển tính năng mới). Khi học hoặc bảo trì hệ thống **2.x**, Flux vẫn là công cụ phù hợp.

## 3. Sơ đồ tư duy: tổ chức, lưu trữ, quyền và truy vấn

```mermaid
flowchart LR
    C["Cảm biến / ứng dụng / Telegraf"] -->|"Line protocol"| W["/api/v2/write"]
    W --> B["Bucket: iot_raw"]
    O["Organization: plant-ops"] -->|"sở hữu"| B
    B --> Q["Flux: from → range → filter"]
    Q --> R["Đồ thị / tổng hợp / cảnh báo"]
    T["API token"] -. "cho phép ghi" .-> W
    T -. "cho phép đọc" .-> Q
    B -->|"Flux task, downsampling"| D["Bucket: iot_5m"]
```

Hãy tách bốn câu hỏi:

1. **Dữ liệu thuộc tổ chức nào?** → `organization`.
2. **Dữ liệu được chứa ở đâu, giữ bao lâu?** → `bucket` và retention.
3. **Ai hoặc chương trình nào được đọc/ghi?** → `API token` và quyền đi kèm.
4. **Muốn lấy, lọc và xử lý mẫu theo thời gian ra sao?** → `Flux`.

### 3.1 Organization

`Organization` là không gian quản lý logic cho người dùng, bucket, dashboard, task và các tài nguyên liên quan. Mỗi bucket thuộc một organization. Một yêu cầu ghi/truy vấn cần được định tuyến đúng tổ chức, thường bằng **tên hoặc ID của organization**, ngoài việc có token hợp lệ.

Ví dụ nhà máy quản trị telemetry theo tổ chức `plant-ops`. Bên trong có thể bố trí `iot_raw` (dữ liệu gốc), `iot_5m` (dữ liệu đã tổng hợp) và `ops_metrics` (metrics của máy chủ). Đây là **một cách thiết kế**, không phải các tên do InfluxDB tự tạo.

### 3.2 Bucket

`Bucket` là vùng lưu trữ chuỗi thời gian **có tên**, thuộc organization và có **retention period**. Trong InfluxDB 2.x, bucket gộp hai ý niệm mà người học 1.x thường gặp là *database* và *retention policy* theo cách gần đúng về mục đích quản trị; chúng không phải hai cấu trúc đồng nhất trong mọi API.

- `iot_raw`: giữ mẫu cảm biến chi tiết 7 ngày.
- `iot_5m`: giữ giá trị tổng hợp 5 phút trong 90 ngày.
- `ops_metrics`: giữ metrics của máy chủ trong 7 ngày.

**Retention áp dụng ở mức bucket**, không đặt riêng cho từng tag hoặc measurement trong cùng bucket. Giá trị `0` nghĩa là lưu vô hạn; thời gian lưu hữu hạn tối thiểu theo tài liệu OSS 2.x là **1 giờ**. Dữ liệu quá hạn *đủ điều kiện* để xóa, nhưng việc xóa được thực hiện theo **shard group** và chu kỳ kiểm tra: không nên coi mốc retention như thời điểm xóa chính xác đến từng giây. Retention không thay thế cho chính sách sao lưu.

### 3.3 Token

**API token** là thông tin xác thực mà CLI, Telegraf hoặc ứng dụng gửi cùng yêu cầu HTTP. Token có thể mang quyền rất rộng (operator/all-access) hoặc chỉ có quyền **đọc/ghi một số bucket cụ thể**. Quyền ghi và đọc là hai quyền khác nhau; một bộ thu thập chỉ gửi điểm dữ liệu thường không cần quyền đọc.

| Chủ thể | Token nên dùng | Lý do |
|---|---|---|
| CLI quản trị ban đầu | Token đủ quyền tạo bucket/token | Thao tác cấu hình hệ thống |
| Telegraf gửi metrics | **Write** cho bucket đích | Không cần đọc dữ liệu lịch sử |
| Dashboard chỉ xem dữ liệu | **Read** cho bucket nguồn | Hạn chế thao tác ghi/sửa cấu hình |
| Tác vụ tổng hợp | Quyền **read** bucket nguồn và **write** bucket đích (theo cơ chế chạy task) | Chỉ truy cập tài nguyên cần thiết |

Token và quyền được quản lý ở phía máy chủ; **đừng đưa token vào mã nguồn, ảnh chụp màn hình hoặc ví dụ công khai**. Sau khi tạo token, lưu giá trị tại nơi quản lý bí mật; ở các phiên bản 2.x gần đây, đặc biệt từ **OSS 2.9.0** với tính năng băm token mặc định, không thể trông chờ đọc lại chuỗi token gốc từ máy chủ. Quyền của token đã tạo không thể chỉnh sửa trực tiếp; cần cấp token mới với quyền đúng và thu hồi token cũ khi luân chuyển.

## 4. Mô hình dữ liệu bên trong bucket

Một điểm (point) thời gian trong InfluxDB có dạng:

- **measurement**: tên hiện tượng đo, ví dụ `env_sensor`, `cpu`, `http_request`;
- **tag set**: cặp khóa/giá trị dạng chuỗi, thích hợp cho định danh và bộ lọc phổ biến, ví dụ `device_id=sensor-01`, `site=hcm`;
- **field set**: đại lượng hoặc giá trị sự kiện, ví dụ `temperature_c=28.4`, `humidity_pct=61.2`, `battery_pct=89i`;
- **timestamp**: thời điểm ghi nhận điểm; thường lưu theo Unix timestamp và hiển thị theo ngữ cảnh UTC/múi giờ truy vấn.

Ví dụ **line protocol** đúng định dạng:

```text
env_sensor,device_id=sensor-01,site=hcm temperature_c=28.4,humidity_pct=61.2,battery_pct=89i
env_sensor,device_id=sensor-02,site=hcm temperature_c=29.1,humidity_pct=58.6,battery_pct=86i
```

Dấu cách đầu tiên phân tách **measurement/tags** khỏi **fields**; dấu cách thứ hai, nếu có, phân tách **fields** khỏi **timestamp**. Ở đây bỏ timestamp để InfluxDB tự gán thời điểm tiếp nhận (phù hợp cho bài thực hành đọc dữ liệu gần đây). Số `89i` là *integer*; số `28.4` là *float*. Nếu tự gửi epoch theo **giây**, cần đặt `precision=s`; mặc định API v2 hiểu timestamp theo **nanosecond**, dễ dẫn đến dữ liệu xuất hiện ở sai thời điểm khi quên tham số.

**Chọn tag hay field?** `device_id` và `site` thường là tag vì hay lọc/nhóm; `temperature_c` và `humidity_pct` là field vì là giá trị đo. Không đặt ID của từng request, timestamp dạng chuỗi hoặc chuỗi duy nhất tăng vô hạn thành tag nếu không cần: chúng làm số tổ hợp series tăng rất nhanh, ảnh hưởng bộ nhớ và chỉ mục ở engine TSM của InfluxDB 2.x.

Trong kết quả Flux, dữ liệu thường xuất hiện ở dạng **một hàng cho mỗi field** tại mỗi thời điểm:

| `_time` | `_measurement` | `device_id` | `_field` | `_value` |
|---|---|---|---|---|
| Thời điểm T | `env_sensor` | `sensor-01` | `temperature_c` | `28.4` |
| Thời điểm T | `env_sensor` | `sensor-01` | `humidity_pct` | `61.2` |
| Thời điểm T | `env_sensor` | `sensor-01` | `battery_pct` | `89` |

`_measurement`, `_field`, `_value` và `_time` là các cột quan trọng của mô hình Flux. Kết quả có thể gồm **nhiều bảng** do Flux nhóm theo các khóa như measurement, field và tag; đừng mặc định mọi hàng đều ở một bảng duy nhất.

## 5. Thực hành 1 — tạo organization/bucket và phân quyền

**Giả định:** InfluxDB OSS 2.x đã được cài, chạy tại `http://localhost:8086` và đã hoàn tất cấu hình ban đầu trong UI (tạo người dùng, organization `plant-ops`, bucket đầu tiên, token quản trị). Máy có **InfluxDB CLI 2.x** (`influx`). Các lệnh dưới đây dùng **Bash**; trên PowerShell cần điều chỉnh cú pháp thiết lập biến môi trường (ví dụ `$env:INFLUX_ORG = "plant-ops"`).

### Bước 1: cấu hình kết nối CLI

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="THAY_BANG_TOKEN_QUAN_TRI"
```

Đây là **biến môi trường của phiên terminal**, chỉ để minh họa. Trong triển khai thực tế, sử dụng kho bí mật hoặc phương án phân phối token an toàn; hạn chế ghi token vào lịch sử shell. Thay thế token mẫu trước khi dùng lệnh. Nếu có nhiều kết nối, CLI cũng hỗ trợ `influx config create` và active config.

### Bước 2: tạo bucket với retention rõ ràng

```bash
influx bucket create --org plant-ops --name iot_raw --retention 7d
influx bucket create --org plant-ops --name iot_5m --retention 90d
influx bucket list --org plant-ops
```

Kết quả `influx bucket list` cho biết **ID bucket**, tên và thời gian lưu giữ. Ghi lại ID thật của `iot_raw`; lệnh tạo token giới hạn theo bucket yêu cầu **bucket ID**, không chỉ tên bucket.

### Bước 3: tạo token quyền tối thiểu

```bash
# Thay ID_IOT_RAW bằng bucket ID được trả về bởi influx bucket list.
influx auth create --org plant-ops \
  --description "telegraf-write-iot-raw" \
  --write-bucket ID_IOT_RAW

# Tạo token khác cho ứng dụng chỉ đọc bucket.
influx auth create --org plant-ops \
  --description "dashboard-read-iot-raw" \
  --read-bucket ID_IOT_RAW
```

CLI cần token đang có **quyền tạo authorization** để tạo các token này. Sao chép giá trị mới cấp vào kho bí mật; đừng nhầm **ID của token** với **chuỗi token cần gửi trong Authorization header**. Khi thử nghiệm, token quản trị dùng tạo tài nguyên; sau đó chuyển Telegraf sang **write-only token** và dashboard sang **read-only token**.

Phân biệt cờ `--write-bucket ID` (ghi **một bucket cụ thể**) với `--write-buckets` (quyền quản trị các bucket thuộc organization); tên gần giống nhau nhưng ý nghĩa quyền khác nhau.

## 6. Thực hành 2 — ghi dữ liệu cảm biến bằng CLI và HTTP API

### Ghi một điểm bằng CLI

```bash
influx write --org plant-ops --bucket iot_raw \
  'env_sensor,device_id=sensor-01,site=hcm temperature_c=28.4,humidity_pct=61.2,battery_pct=89i'

influx write --org plant-ops --bucket iot_raw \
  'env_sensor,device_id=sensor-02,site=hcm temperature_c=29.1,humidity_pct=58.6,battery_pct=86i'
```

Bởi không khai báo timestamp, hai điểm có thời gian ghi gần thời điểm chạy lệnh và sẽ được tìm thấy bằng truy vấn khoảng `-1h`. Trên hệ thống thực, cảm biến nên gửi **timestamp đo thực tế** khi yêu cầu theo dõi độ trễ/đồng bộ, kèm precision đúng.

### Ghi qua HTTP API của InfluxDB 2.x

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/write?org=plant-ops&bucket=iot_raw&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'env_sensor,device_id=sensor-03,site=hn temperature_c=26.7,humidity_pct=67.0,battery_pct=92i'
```

Endpoint `POST /api/v2/write` tiếp nhận **line protocol**, không nhận câu lệnh Flux. Ở ví dụ này `precision=s` được khai báo để chỉ ra cách đặt precision khi gửi Unix timestamp dạng giây; vì dòng dữ liệu **không có timestamp**, máy chủ vẫn dùng thời điểm nhận. Một phản hồi ghi thành công thường là **HTTP 204 No Content**, không có JSON kết quả để in ra.

> **Lưu ý phiên bản:** API v2 mặc định dùng `precision=ns` khi có timestamp. Nếu gửi số epoch 10 chữ số (giây) mà không dùng `precision=s`, điểm sẽ bị đặt gần năm 1970, khiến câu truy vấn “giờ vừa qua” không thấy dữ liệu.

## 7. Thực hành 3 — đọc và biến đổi dữ liệu bằng Flux

Flux là ngôn ngữ xử lý dữ liệu dựa trên **pipeline**; toán tử `|>` chuyển kết quả của hàm trước vào hàm sau. Với InfluxDB 2.x, chuỗi cơ bản nhất là:

```flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "hcm")
  |> yield(name: "temperature_hcm")
```

Giải thích lần lượt:

1. `from(bucket: ...)` chọn nguồn đọc; nó **không tạo** bucket.
2. `range(start: -1h)` bắt buộc giới hạn thời gian khi truy vấn nguồn InfluxDB; có thể dùng `stop` hoặc timestamp tuyệt đối khi cần.
3. `filter(fn: (r) => ...)` chọn measurement, field, tag hoặc các cột khác. Trong hàm, `r` đại diện cho **một hàng**.
4. `yield(name: ...)` đặt tên luồng kết quả gửi ra UI/CLI/API.

### 7.1 Tổng hợp theo cửa sổ thời gian

Để giảm số điểm khi vẽ đồ thị nhiệt độ, tính nhiệt độ trung bình theo từng cửa sổ **5 phút** của từng nhóm dữ liệu:

```flux
from(bucket: "iot_raw")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temp_mean_5m")
```

`aggregateWindow()` thực hiện chia cửa sổ và áp dụng hàm thống kê `mean`. Mặc định dữ liệu thường được nhóm theo các khóa của series (ví dụ `site`, `device_id`), nên kết quả **không tự gộp mọi cảm biến thành một**. Nếu cần giá trị trung bình chung trên tất cả thiết bị, phải chủ động xem xét và thay đổi các khóa nhóm bằng `group()` trước khi tổng hợp.

### 7.2 Xem nhiều field thành cột (pivot)

Vì Flux mặc định biểu diễn `temperature_c` và `humidity_pct` ở những hàng riêng, dùng `pivot()` khi cần cấu trúc dạng rộng để lập bảng:

```flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or r._field == "humidity_pct"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> keep(columns: ["_time", "site", "device_id", "temperature_c", "humidity_pct"])
```

Kết quả dự kiến có các cột `_time`, `site`, `device_id`, `temperature_c` và `humidity_pct`. Nếu mẫu của hai field không có **cùng timestamp**, chúng có thể không nằm chung hàng; dữ liệu từ **cùng một point** như ví dụ line protocol sẽ phù hợp để pivot.

### 7.3 Phát hiện giá trị vượt ngưỡng bằng truy vấn

```flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r._value > 30.0)
```

Truy vấn này **chỉ trả về các điểm vượt 30°C**. Nó **chưa tự gửi cảnh báo**: để cảnh báo chạy định kỳ, cần cấu hình **check**, **notification endpoint/rule** trong tính năng giám sát của InfluxDB 2.x hoặc xử lý kết quả ở ứng dụng ngoài.

### 7.4 Chạy Flux bằng CLI và API

Có thể dán từng script ở trên vào Data Explorer trong UI InfluxDB 2.x, hoặc chạy trực tiếp:

```bash
influx query --org plant-ops '
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor" and r._field == "temperature_c")
'
```

Với ứng dụng HTTP, endpoint truy vấn **khác** endpoint ghi:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/query?org=plant-ops" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data-binary 'from(bucket: "iot_raw")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "env_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")'
```

Kết quả HTTP của Flux ở chế độ này là **annotated CSV** (có thông tin nhóm và kiểu dữ liệu), không phải mảng JSON hàng thông thường. Mã hóa kết quả dạng bảng trong ứng dụng phải xử lý các dòng chú thích `#group`, `#datatype`, `#default` nếu dùng định dạng mặc định.

## 8. Telegraf kết nối với InfluxDB 2.x ra sao?

**Telegraf** là tác nhân thu thập metrics từ hệ điều hành, ứng dụng hoặc thiết bị và đẩy tới InfluxDB. Cần dùng **`[[outputs.influxdb_v2]]`** cho đích InfluxDB 2.x, với ba thông tin cơ bản: **organization, bucket, token**. Để thử với metrics CPU, tạo bucket riêng:

```bash
influx bucket create --org plant-ops --name ops_metrics --retention 7d
```

Tạo **write-only token** cho `ops_metrics` bằng cách lấy ID từ `influx bucket list` rồi dùng `influx auth create --write-bucket ID_OPS_METRICS` tương tự mục 5. Sau đó dùng cấu hình `telegraf.conf` minh họa:

```toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  organization = "plant-ops"
  bucket = "ops_metrics"
  token = "$INFLUX_WRITE_TOKEN"
```

`INFLUX_WRITE_TOKEN` là biến môi trường chứa **token ghi riêng**. Khởi động Telegraf bằng cấu hình trên và truy vấn `ops_metrics` để kiểm tra measurement `cpu`:

```flux
from(bucket: "ops_metrics")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_user")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Tùy cấu hình input và hệ điều hành, các tag như `cpu` và `host` có thể xuất hiện. Với hệ thống sản xuất, cân nhắc gom bản ghi theo lô, kiểm soát tần suất lấy mẫu và giám sát độ trễ gửi để giảm tải ghi.

## 9. Lưu giữ, tổng hợp định kỳ và cảnh báo

### 9.1 Từ dữ liệu gốc sang dữ liệu tổng hợp

Để giữ dữ liệu dài ngày mà không lưu tất cả điểm chi tiết, có thể chạy **Flux task** mỗi 5 phút, đọc bucket `iot_raw` rồi ghi trung bình vào `iot_5m`:

```flux
option task = {
  name: "rollup_env_5m",
  every: 5m,
  offset: 1m
}

from(bucket: "iot_raw")
  |> range(start: -task.every)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or r._field == "humidity_pct"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> to(bucket: "iot_5m", org: "plant-ops")
```

Tạo task từ giao diện InfluxDB 2.x hoặc lưu script vào **một file Flux bên ngoài phạm vi bài học** rồi thực hiện `influx task create --file ...` trên hệ thống của bạn. Để task chạy, chủ thể thực thi phải có quyền **đọc** bucket nguồn và **ghi** bucket đích. `offset: 1m` tạo khoảng đệm cho dữ liệu đến trễ trong một phút; nếu thiết bị gửi trễ lâu hơn, cần điều chỉnh chiến lược cửa sổ/tái xử lý phù hợp. Theo dõi lịch sử chạy task, không coi lịch đặt đồng nghĩa luôn hoàn thành đúng giờ.

**Phân biệt rõ:** `range(start: -7d)` trong một câu truy vấn là **khoảng tìm kiếm**, còn bucket retention `7d` là **chính sách lưu trữ**. Việc đổi range không làm InfluxDB giữ thêm điểm đã bị xóa.

### 9.2 Quy trình cảnh báo ngưỡng

Một quy trình phổ biến cho cảm biến nhiệt độ:

1. Tạo **check** đánh giá điều kiện như nhiệt độ vượt 30°C hoặc thiết bị ngừng gửi dữ liệu.
2. Định nghĩa **notification endpoint** (ví dụ nơi nhận thông báo được sản phẩm hỗ trợ).
3. Gắn **notification rule** để gửi thông báo khi trạng thái thay đổi hoặc thỏa điều kiện.
4. Kiểm tra quyền truy cập, độ trễ đo, khoảng đánh giá và hành vi khi mất dữ liệu trước khi vận hành.

Script Flux `filter(_value > 30)` ở mục 7.3 là **khối truy vấn**, không thay thế các bước cấu hình thông báo. Các tính năng giám sát có chi tiết UI/API khác nhau tùy bản OSS/Cloud; nên xác nhận trong đúng phiên bản triển khai.

## 10. Sai lầm thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân có thể xảy ra | Cách kiểm tra/xử lý |
|---|---|---|
| Truy vấn chạy nhưng trả về rỗng | Dùng bucket/org khác, range quá hẹp, sai `_measurement`/`_field` hoặc dữ liệu quá hạn | Liệt kê bucket, nới `range`, lọc dần từng điều kiện, kiểm tra timestamp |
| Ghi thành công nhưng “mất” dữ liệu gần đây | Timestamp gửi theo giây nhưng máy chủ hiểu nanosecond | Đặt `precision=s` cho epoch giây; kiểm tra `_time` thực tế |
| HTTP trả `401` hoặc `403` | Token thiếu/sai, bị thu hồi hoặc thiếu quyền bucket | Kiểm tra token ở header và phạm vi quyền; dùng token mới đúng đích |
| CLI báo không tìm thấy bucket | Tên bucket sai hoặc đặt sai organization | `influx bucket list --org ...`, đối chiếu **tên** và **ID** |
| Query chậm, lượng series tăng mạnh | Đưa giá trị duy nhất liên tục (request ID, timestamp) vào tag; quét khoảng thời gian quá rộng | Thiết kế lại tag, giảm cardinality, lọc trước khi tổng hợp, dùng bucket downsampled |
| Dữ liệu vượt retention vẫn đọc được trong thời gian ngắn | Xóa được tiến hành theo shard group và chu kỳ enforcement | Kiểm tra thời gian retention, shard group duration, không suy luận rằng retention vô hiệu |
| Task không có kết quả trong bucket đích | Task chưa được kích hoạt, token thiếu quyền, dữ liệu nguồn không khớp filter hoặc lỗi khi chạy | Xem lịch sử chạy/log task, kiểm tra `to()` và quyền ghi bucket đích |
| `pivot` sinh nhiều hàng hoặc giá trị rỗng | Nhiều field không được ghi cùng timestamp hoặc khóa nhóm khác nhau | Kiểm tra `_time` và tags, quyết định có cần căn chỉnh cửa sổ hoặc `group()` |
| Nhầm InfluxQL với Flux | Gọi `/query` kiểu v1 với script Flux hoặc đưa SQL/InfluxQL vào `/api/v2/query` như Flux | Xác nhận **ngôn ngữ, API và phiên bản server** trước khi gửi |

### Vài nguyên tắc vận hành

- Tách các bucket theo **mục đích, vòng đời dữ liệu và quyền truy cập**, tránh tạo bucket vô hạn theo từng cảm biến nhỏ.
- Giới hạn cardinality của tag, giám sát dung lượng/hiệu năng và lên kế hoạch downsampling theo yêu cầu dashboard.
- Kiểm tra độ chính xác timestamp, UTC/múi giờ hiển thị và mức độ trễ của dữ liệu đến sau.
- Áp dụng token quyền tối thiểu, luân chuyển token khi cần; không dùng token operator cho các agent thu thập.
- Đặt thời gian lưu giữ dựa trên nhu cầu điều tra sự cố và chi phí; thử khôi phục từ bản sao lưu, vì retention không phải backup.
- Khi nâng cấp sang 3.x, đánh giá lại **ngôn ngữ truy vấn, Flux task và mô hình dữ liệu** thay vì chỉ đổi địa chỉ API.

## 11. Bài tập tự thực hành có tiêu chí kiểm chứng

**Bối cảnh:** Ba cảm biến nhiệt độ tại hai địa điểm cần gửi dữ liệu mỗi 10 giây. Dashboard xem dữ liệu 24 giờ gần nhất; báo cáo chỉ cần trung bình 5 phút trong ba tháng.

1. Trong organization `plant-ops`, tạo `iot_raw` retention 7 ngày và `iot_5m` retention 90 ngày. **Kiểm chứng:** `influx bucket list` hiển thị hai bucket và retention tương ứng.
2. Tạo token ghi riêng cho `iot_raw`; tạo token chỉ đọc cho dashboard. **Kiểm chứng:** token ghi gửi được point nhưng không được cấp quyền quản trị bucket; token đọc truy vấn được nhưng không có quyền ghi.
3. Ghi ít nhất ba điểm `env_sensor` với tag `site` và `device_id`, field `temperature_c` và `humidity_pct`, đúng thời gian hiện tại. **Kiểm chứng:** Flux `range(start: -1h)` trả về các điểm mới, lọc được theo site và measurement.
4. Viết Flux lọc `temperature_c` rồi tính `mean` theo cửa sổ 5 phút; viết truy vấn khác `pivot` nhiệt độ và độ ẩm thành hai cột. **Kiểm chứng:** nhận đúng các cột và hiểu vì sao số bảng/số hàng có thể khác số thiết bị.
5. Thiết lập task 5 phút ghi dữ liệu tổng hợp vào `iot_5m`; xem logs sau khi chạy. **Kiểm chứng:** bucket đích có điểm tương ứng và có thể query theo thời gian.
6. Giải thích vì sao chuyển sang InfluxDB 3.x có thể buộc viết lại Flux và Flux task. **Đáp án cốt lõi:** 3.x ưu tiên SQL/InfluxQL, không hỗ trợ Flux chính thức.

**Câu hỏi kiểm tra hiểu biết:**

- Vì sao `bucket` và `token` giải quyết **hai loại vấn đề khác nhau**?
- Vì sao `device_id` nên là tag nhưng `temperature_c` là field?
- Nếu API ghi trả `204` mà Flux `range(start: -1h)` trống, bạn cần kiểm tra những gì?
- Khi muốn giữ dữ liệu gốc ngắn ngày, dữ liệu tổng hợp dài ngày, cần **một hay hai bucket**, và vì sao?

## 12. Ghi nhớ

Với **InfluxDB 2.x**, luồng thao tác có thể tóm tắt:

**Organization** xác định phạm vi quản lý → **Bucket** chứa chuỗi thời gian và quyết định retention → **Token** quy định quyền đọc/ghi → **Line protocol/Telegraf** đưa dữ liệu vào → **Flux** lọc, nhóm, tổng hợp và tạo nguồn cho dashboard, task, cảnh báo.

Sức mạnh của InfluxDB đến từ việc xem **thời gian và đặc trưng của chuỗi số liệu** là trung tâm. Chất lượng schema, cardinality, timestamp, quyền truy cập và chính sách lưu giữ ảnh hưởng trực tiếp đến hiệu năng, độ tin cậy và chi phí vận hành.

### Tài liệu chính thức để đối chiếu theo phiên bản

- [InfluxDB OSS 2.x – buckets và retention](https://docs.influxdata.com/influxdb/v2/admin/buckets/) và [chi tiết cơ chế xóa dữ liệu](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB OSS 2.x – tạo token](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/) và [các cờ `influx auth create`](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/).
- [InfluxDB OSS 2.x – ghi line protocol](https://docs.influxdata.com/influxdb/v2/get-started/write/) và [truy vấn Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/).
- [InfluxDB OSS 2.x – HTTP API để truy vấn](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/).
- [Telegraf – output plugin InfluxDB v2](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) và [InfluxDB 2.x – task](https://docs.influxdata.com/influxdb/v2/process-data/get-started/).
- [Flux maintenance mode và giới hạn khi lên InfluxDB 3](https://docs.influxdata.com/flux/v0/future-of-flux/) (đối chiếu với [sản phẩm InfluxDB 3](https://docs.influxdata.com/influxdb3/which-influxdb-3/)).
