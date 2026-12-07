# Quy ước tên, đơn vị đo và phiên bản schema

## Vì sao schema chuỗi thời gian cần một hợp đồng rõ ràng?

Giả sử ba cảm biến cùng gửi nhiệt độ về InfluxDB. Thiết bị A ghi `temp=27.5` theo độ C, thiết bị B ghi `temperature=81.5` theo độ F, và thiết bị C ghi `temperature_mk=300650i` theo milli-Kelvin. Cả ba điểm đều hợp lệ về cú pháp Line Protocol, nhưng một dashboard dùng phép `mean()` trên các giá trị ấy sẽ cho kết quả sai nếu không biết đơn vị. Tình huống tương tự xảy ra khi `cpu_usage=0.82` của một ứng dụng là **tỷ lệ 0–1**, còn `usage=82` của Telegraf là **phần trăm 0–100**.

Tên cột là một phần của **hợp đồng dữ liệu**. Một phép đổi tên, đổi đơn vị, đổi kiểu số hoặc đổi vai trò **tag/field** có thể làm sai báo cáo và cảnh báo ngay cả khi hệ thống vẫn tiếp nhận dữ liệu. Vì vậy, trong module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, thiết kế schema phải kết hợp ba trục:

1. **Tên** nói rõ đối tượng, đại lượng và cách truy vấn; đủ đơn giản để dùng trong InfluxQL, Flux và SQL.
2. **Đơn vị và kiểu dữ liệu** làm cho các phép tính, so sánh ngưỡng và việc ghi lại bằng Telegraf nhất quán.
3. **Phiên bản schema** ghi nhận thay đổi ý nghĩa dữ liệu và quy định cách producer/consumer chuyển đổi an toàn.

Bài này thuộc chương **Thiết kế schema**. Nó sử dụng InfluxDB Line Protocol để minh họa; lựa chọn sản phẩm, API ghi, ngôn ngữ truy vấn và giới hạn schema có thể khác giữa **InfluxDB 1/2 (TSM)**, **InfluxDB 3 Core** và **InfluxDB 3 Enterprise**.

### Kết quả học tập

Hoàn thành bài, người học có thể định nghĩa một quy ước tên và bảng đơn vị cho CPU metrics, cảm biến và sự kiện; giải thích rõ tag, field, thời gian; phân loại thay đổi schema thành tương thích hay phá vỡ; lập kế hoạch nâng phiên bản có thử nghiệm và khả năng quay về; và kiểm tra dữ liệu đầu vào trước khi tạo dashboard/cảnh báo.

## 1. Bắt đầu từ hợp đồng dữ liệu, rồi mới chọn tên

Trong **InfluxDB 1.x**, dữ liệu thường đặt trong **database → retention policy → measurement**; trong **InfluxDB 2 OSS**, là **organization → bucket → measurement**; trong **InfluxDB 3 Core/Enterprise**, là **database → table**. Cả ba nhận được điểm dữ liệu kiểu:

```text
<measurement_or_table>,<tag_key>=<tag_value> <field_key>=<value> <timestamp>
```

Ví dụ chuẩn hóa cho một cảm biến:

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,humidity_pct=61.0,battery_v=3.74 1735689600000000000
```

| Thành phần | Vai trò | Quy ước đề xuất |
|---|---|---|
| Database/bucket | Phân vùng logic, quyền và retention | `plant_metrics`, `prod_metrics`; tên ổn định theo môi trường và mục đích |
| Measurement/table | Nhóm quan sát cùng loại | `environment`, `cpu`, `device_event` |
| Tag key | Chiều định danh/lọc/nhóm | `device_id`, `site`, `host`, `env` |
| Tag value | Giá trị ngữ cảnh **chuỗi** | `sensor-07`, `factory-a`, `prod` |
| Field key | Đại lượng hoặc trạng thái được đo | `temperature_c`, `humidity_pct`, `battery_v` |
| Field value | Giá trị có type rõ ràng | Float, integer, Boolean, string theo schema |
| Timestamp | Thời điểm quan sát | Unix epoch UTC, precision được khai báo riêng ở write API |

**Điều cần tránh:** tên `environment` không phải là tên database; `device_id` là tag key và `sensor-07` là tag value; `battery_v` là field đo điện áp, không phải tag nhận diện; timestamp không phải là field thay thế. Một point có thể có nhiều fields nhưng chỉ có **một timestamp**.

### Quy trình đặt hợp đồng cho một measurement

Trước khi ghi dữ liệu thật, trả lời đủ bảy câu hỏi:

1. **Sự kiện/đại lượng là gì?** CPU usage, cảm biến môi trường hay sự kiện thiết bị? Một measurement nên chứa các hàng có ý nghĩa tương đồng.
2. **Một point ứng với điều gì?** Một lần lấy mẫu mỗi host mỗi 10 giây, một lần đo mỗi cảm biến mỗi phút, hay một sự kiện khi trạng thái thay đổi?
3. **Những chiều nào thường dùng trong WHERE/GROUP BY?** Đặt thành tags phù hợp, ví dụ `site`, `device_id`.
4. **Giá trị nào biến thiên và cần tính toán?** Đặt thành fields với type/đơn vị rõ ràng.
5. **Timestamp là event time hay ingest time?** Ghi rõ nguồn đồng hồ, độ phân giải, cách xử lý point đến trễ.
6. **Đối tượng tiêu thụ là ai?** Dashboard, cảnh báo, báo cáo lịch sử, pipeline backfill, SDK?
7. **Có giới hạn gì từ thế hệ InfluxDB?** TSM chịu chi phí series cardinality; InfluxDB 3 lưu theo bảng/cột và có giới hạn số cột/đặc tính sắp xếp khác.

## 2. Quy ước đặt tên nhất quán

### 2.1. Một bộ quy tắc dễ áp dụng xuyên thế hệ

Khuyến nghị dùng các tên **ASCII, chữ thường, snake_case**, bắt đầu bằng chữ cái; chỉ dùng chữ `a-z`, số `0-9` và dấu gạch dưới `_`. Đây là **quy ước của đội**, không phải khẳng định mọi sản phẩm InfluxDB chỉ cho phép các ký tự này. Lợi ích là tên dễ dùng trong **InfluxQL, Flux, SQL**, ít cần escape/quote và phù hợp schema contract.

| Thành phần | Tên khuyến nghị | Tránh | Lý do |
|---|---|---|---|
| Database/bucket | `prod_metrics`, `lab_sensors` | `My DB!` | Ít phụ thuộc escape/giới hạn sản phẩm |
| Measurement/table | `cpu`, `environment`, `device_event` | `cpu-web-01`, `temperature_factory_a` | Không nhúng tag values vào tên |
| Tag key | `host`, `device_id`, `region` | `HostName`, `site/region` | Một chính tả, dễ truy vấn |
| Field key | `usage_user_pct`, `temperature_c`, `latency_ms` | `VALUE`, `temp`, `latency` | Nêu đủ đại lượng/đơn vị |
| Giá trị phân loại | `prod`, `staging`, `warning` | `Production` và `production` dùng lẫn | Tag values phân biệt hoa thường |
| Thời điểm | Cột hệ thống `time` | Tự thêm field `time` chứa text | Tránh đụng cột timestamp hệ thống |

**Quy tắc dùng một tên cho một ý nghĩa:** `host` không đồng thời được hiểu là tên máy ở service A và tên Kubernetes namespace ở service B. Nếu ý nghĩa khác, tạo key riêng như `host` và `namespace`. Không dùng cùng key vừa làm tag vừa làm field trong một measurement/table; InfluxDB 3 lưu chúng dưới dạng **cột cùng namespace**, có thể từ chối ghi do xung đột.

### 2.2. Tên measurement/table diễn tả nhóm quan sát

**Không tạo measurement mới cho từng host, thiết bị, ngày hoặc giá trị động.** Hai cách:

```text
# Khó quản lý: mã host bị nhúng trong tên measurement:
cpu_web_01 usage_pct=53.1
cpu_web_02 usage_pct=46.5

# Dễ lọc/nhóm: một measurement và tag host:
cpu,host=web-01 usage_pct=53.1
cpu,host=web-02 usage_pct=46.5
```

Với cách thứ hai, chỉ cần truy vấn `cpu` rồi lọc `host` hoặc tổng hợp nhiều host. Một measurement/table nên phục vụ **một loại quan sát có schema tương đối đồng nhất**. Nếu gộp tất cả CPU, HTTP, nhiệt độ, sự kiện vào một bảng `metrics` với hàng trăm cột phần lớn `null`, ta tạo **wide/sparse schema**, làm tăng công sức truy vấn và có thể ảnh hưởng tài nguyên ở InfluxDB 3.

**Tránh đặt tên chung chung** `data`, `value` cho mọi loại dữ liệu không có metadata kèm theo. Tuy nhiên `value` là field hợp lý khi table chỉ biểu diễn **một đại lượng duy nhất** có hợp đồng đơn vị riêng, ví dụ `ambient_temperature` có một field `value` và unit °C được ghi trong catalog.

### 2.3. Tag keys, tags và dữ liệu biến thiên

Phân loại theo **mục đích đọc**, **mức độ lặp lại** và **cardinality**:

| Thuộc tính | Tag hay field? | Lý do |
|---|---|---|
| `host`, `service`, `region`, `site` | Tag | Chiều tìm kiếm/nhóm lặp lại |
| `device_id` | Tag khi cần lịch sử theo thiết bị | Xem xét cardinality ở TSM v1/v2 |
| `temperature_c`, `usage_user_pct`, `latency_ms` | Field | Giá trị số biến thiên, cần thống kê |
| `request_id`/`trace_id` duy nhất | Thường field ở TSM; tùy bài toán ở v3 | Tạo series rất lớn nếu làm tag trong TSM |
| `status` | Tag **hoặc** field, theo hợp đồng | Tag khi cần phân nhóm ít nhãn; field khi là kết quả quan sát |
| `message` tự do | Field string | Không phù hợp làm dimension có nhiều giá trị |
| `schema_major` | Thường giữ trong catalog; chỉ làm tag nếu thật sự cần lọc | Thêm tag thay đổi series key và có thể tạo point khác |

Trên **InfluxDB 1/2 TSM**, tag values được lập chỉ mục; tổ hợp `measurement + tag set` tạo series key. Nhiều giá trị tag duy nhất làm tăng cardinality và có thể gây áp lực lên index/bộ nhớ. **InfluxDB 3 Core** xử lý high-cardinality tags khác TSM; nhưng hàng quá rộng, nhiều tag và thứ tự cột vẫn ảnh hưởng lưu trữ/truy vấn. Do đó không nên máy móc áp câu “ID có nhiều giá trị tuyệt đối không được là tag” cho mọi phiên bản.

### 2.4. Ký tự đặc biệt, từ khóa và trường hệ thống

InfluxDB Line Protocol có escape cho khoảng trắng, dấu phẩy và dấu bằng. Nhưng càng dùng nhiều dấu đặc biệt, câu SQL/InfluxQL càng phải quote identifier; ví dụ tên `cpu-usage` có thể cần `"cpu-usage"` trong SQL. Tên cột `time` gắn với thời gian hệ thống, còn các từ như `SELECT`, `FROM`, `GROUP` là SQL/InfluxQL keywords, nên tránh dùng làm tên field/tag.

Trong **InfluxDB 3 Core**, tài liệu đặt tên nêu hạn chế riêng cho database/table và khuyến cáo **không bắt đầu bằng dấu gạch dưới** vì có thể va chạm namespace hệ thống. Chúng ta thống nhất quy tắc đội **`^[a-z][a-z0-9_]*$`** cho tên logical thông dụng và kiểm tra riêng giới hạn độ dài/ký tự của **sản phẩm đang chạy**; không coi regex này là cú pháp chấp nhận duy nhất của mọi InfluxDB.

## 3. Đơn vị đo là một phần của schema, không chỉ là chú thích trên dashboard

### 3.1. Chọn một đơn vị lưu trữ chuẩn cho mỗi field

Đơn vị cần gắn với **field contract** và ổn định theo thời gian. Gợi ý ưu tiên đơn vị SI/đơn vị vận hành quen thuộc và luôn ghi rõ độ chính xác:

| Đại lượng | Field gợi ý | Đơn vị lưu | Ví dụ hợp lệ | Quy ước cần ghi rõ |
|---|---|---|---|---|
| Nhiệt độ | `temperature_c` | °C | `27.4` | °C là Celsius, không phải Kelvin |
| Độ ẩm tương đối | `humidity_pct` | % | `61.0` | Giá trị 0–100, không phải 0–1 |
| CPU usage | `usage_user_pct` | % | `17.5` | 0–100; ngữ nghĩa per-core/aggregate cần mô tả |
| Thời gian phản hồi | `latency_ms` | millisecond | `12.5` | Có thể chọn `latency_seconds` cho hệ SI; thống nhất một chuẩn |
| Dung lượng bộ nhớ | `memory_used_bytes` | byte | `67108864i` | Binary KiB/MiB khác decimal kB/MB |
| Lưu lượng truyền | `throughput_bytes_per_s` | byte/giây | `1048576.0` | Phân biệt bytes/s với bits/s |
| Áp suất | `pressure_pa` | pascal | `101325.0` | Không lẫn kPa, hPa, bar |
| Điện áp | `battery_v` | volt | `3.74` | Nếu nguồn là millivolt, chuyển đổi trước |
| Công suất | `power_w` | watt | `240.0` | Không lẫn watt và kW |
| Năng lượng | `energy_wh` | watt-hour | `120.0` | Wh là năng lượng, W là công suất |
| Số lần lỗi | `error_total` | count | `12i` | Xác định counter tích lũy và reset |
| Trạng thái | `online` | Boolean (không có đơn vị vật lý) | `true` | Không biến Boolean thành chuỗi `"true"` |
| Nồng độ | `co2_ppm` | ppm | `840.0` | Nêu rõ chuẩn ppm/điều kiện quy đổi nếu cần |

Đừng suy đơn vị chỉ từ hình thức giá trị. `1000` có thể là **1000 ms**, **1000 µs**, **1000 bytes** hoặc **1000 kPa**; không có contract thì không thể xác minh đúng cảnh báo.

**Tránh viết `mb`, `MB` hoặc `m` làm hậu tố không có từ điển:** chúng dễ nhầm giữa megabit, megabyte, millibar và mét. Dùng `bytes`/`bits`, `_ms`, `_seconds`, `_pa` và ghi rõ quy ước. Nếu chọn lưu **đơn vị SI cơ sở** thay cho hậu tố thường gặp, ví dụ `duration_seconds` thay `latency_ms`, hãy nhất quán từ data source tới dashboard.

### 3.2. Quy đổi tại ranh giới ingest

Giả sử gateway nhận nhiệt độ theo °F, pin theo millivolt và thời gian theo microsecond. Pipeline nên đưa về canonical schema:

```text
# Đầu vào từ cảm biến, chỉ là payload giả định:
temperature_f = 81.32
battery_mv    = 3740
sample_time_us = 1735689600000000

# Quy đổi:
temperature_c = (temperature_f - 32) * 5 / 9   # 27.4
battery_v     = battery_mv / 1000              # 3.74
sample_time_ns = sample_time_us * 1000          # 1735689600000000000
```

Line Protocol chuẩn sau transform:

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,battery_v=3.74 1735689600000000000
```

**Khuyến nghị:** chuyển đổi một lần tại collector/processor/SDK, cùng chỗ xác minh giá trị và log lỗi. Không để từng dashboard tự quyết định cách quy đổi; sẽ dẫn tới nhiều phiên bản của cùng metric. Nếu bắt buộc lưu giá trị raw để kiểm toán, đặt field **khác tên và ghi rõ raw unit**, chẳng hạn `temperature_f_raw`, không ghi đè vào `temperature_c`.

### 3.3. Độ chính xác và phép làm tròn

Phân biệt ba khái niệm:

- **Độ phân giải cảm biến**: chẳng hạn cảm biến báo bước 0,1 °C.
- **Độ chính xác đo**: ví dụ sai số ±0,5 °C; không phải tăng số chữ số thập phân là cảm biến chính xác hơn.
- **Độ phân giải timestamp**: ví dụ lấy mẫu mỗi 10 giây; dùng epoch nanosecond không làm dữ liệu có thông tin theo nanosecond.

Ghi dữ liệu với đúng type: `temperature_c=27.4` là float, `packets_total=42i` là signed integer, `ok=true` là Boolean, `state="running"` là string. Khi làm tròn, quy định quy tắc và nơi thực hiện; **không liên tục làm tròn lại qua nhiều lần chuyển đổi** vì có thể tích lũy sai số.

### 3.4. Loại metric cũng phải được định nghĩa

Hai field cùng đơn vị vẫn có thể có ngữ nghĩa khác:

| Loại | Ví dụ | Cách diễn giải và cảnh báo |
|---|---|---|
| **Gauge** | `temperature_c`, `memory_used_bytes` | Giá trị tại thời điểm đo; có thể giảm hoặc tăng |
| **Counter tích lũy** | `http_requests_total`, `error_total` | Thường không giảm giữa các lần reset; tính rate/delta phải phát hiện reset |
| **Rate đã tính** | `requests_per_s` | Mức trung bình trên một cửa sổ xác định |
| **Duration** | `latency_ms` | Thời gian của một sự kiện/transaction, có thể tổng hợp percentile |
| **Trạng thái** | `online=true` hoặc `state="running"` | Giá trị phân loại/Boolean; không lấy trung bình chuỗi trạng thái tùy tiện |

Ví dụ: bộ đếm tăng từ 999 lên 3 sau khi restart **không có nghĩa** có “-996 lỗi” trong kỳ. Phép tính rate phải nhận diện reset. Một field `http_requests_total` mà lúc thì ghi delta, lúc thì ghi counter tích lũy là **lỗi semantic schema**, ngay cả khi type vẫn là integer.

## 4. Quy ước timestamp và sự kiện

Thời điểm của point phải được định nghĩa rõ trong hợp đồng:

| Thuộc tính | Đề xuất | Vì sao quan trọng |
|---|---|---|
| `timestamp_semantics` | `event_time` hoặc `sample_time` | Cảm biến offline cần giữ thời điểm đo, không gán thời gian gửi lại |
| `timestamp_timezone` | `UTC` | Tránh sai lệch khi đổi múi giờ/DST |
| `timestamp_precision` | `ns`, `ms` hoặc `s` được khai báo cùng API | Tránh nhầm 10^3, 10^6, 10^9 lần |
| `clock_source` | Thiết bị đồng bộ NTP / Telegraf host clock | Biết nguồn sai số |
| `late_data_policy` | Cho phép dữ liệu đến trễ trong khoảng xác định | Backfill không bị hiểu nhầm thành sự kiện hiện tại |

Ví dụ cùng thời điểm **2025-01-01T00:00:00Z**:

```text
# precision=s
environment,device_id=sensor-07 temperature_c=27.4 1735689600

# precision=ms
environment,device_id=sensor-07 temperature_c=27.4 1735689600000

# precision=ns
environment,device_id=sensor-07 temperature_c=27.4 1735689600000000000
```

Mỗi dòng là một ví dụ **thay thế**, không gửi cả ba vào cùng database nếu muốn minh họa một lần đo. Cấu hình `precision` của write API cần khớp số nguyên ở cuối Line Protocol. InfluxDB v1/v2 API thường dùng `s`/`ms`/`us`/`ns`; native write API InfluxDB 3 Core dùng tên precision như `second`/`millisecond`/`microsecond`/`nanosecond` và có thể tự suy đoán theo `auto`. Để tái hiện kết quả, **ưu tiên khai báo tường minh**; không suy từ số chữ số của timestamp.

## 5. Phiên bản schema: phân biệt phiên bản dữ liệu với phiên bản server

**Schema version** là phiên bản của **hợp đồng dữ liệu mà đội sở hữu**, chẳng hạn `environment/2.0.0`. Nó khác ba loại phiên bản khác:

- **Server version**: InfluxDB OSS `2.10.x` hay InfluxDB 3 Core `3.12.x`.
- **CLI/SDK version**: phiên bản thư viện/command gọi API.
- **Producer version**: firmware cảm biến, Telegraf agent, bản release ứng dụng.

Một firmware `5.0.0` có thể tiếp tục xuất schema `environment/2.1.0`. Ngược lại, producer `1.6` có thể phải hỗ trợ đồng thời `environment/1.x` và `environment/2.x` trong thời gian migration. **Không suy phiên bản schema từ version server hoặc firmware**.

### 5.1. Đề xuất chính sách version theo Semantic Versioning

Đội có thể dùng `MAJOR.MINOR.PATCH` cho **hợp đồng schema** với quy tắc công bố rõ; đây là **chính sách quản trị đề xuất**, không phải cơ chế InfluxDB tự cấp:

| Loại thay đổi | Ví dụ | Phân loại đề xuất | Cách triển khai |
|---|---|---|---|
| Bổ sung field **tùy chọn** không thay nghĩa cũ | `battery_v` thêm vào `environment` | **MINOR**: `1.2.0 → 1.3.0` | Giữ consumer cũ hoạt động; xác minh cột mới |
| Thêm tài liệu/định nghĩa mà dữ liệu không đổi | Sửa mô tả độ chính xác, bổ sung ví dụ | **PATCH**: `1.3.0 → 1.3.1` | Cập nhật catalog/docs, không buộc rewrite dữ liệu |
| Đổi tên field | `temp` → `temperature_c` | **MAJOR** nếu bỏ tên cũ | Duy trì hai tên trong giai đoạn chuyển tiếp hoặc table mới |
| Đổi **đơn vị** nhưng giữ field key | `latency_ms` từ ms sang giây mà không đổi tên | **MAJOR, nên tránh** | Tạo field `latency_seconds` hoặc tên mới; không trộn trong field cũ |
| Đổi type field | `error_total` float → integer | **MAJOR** | Field/table mới; kiểm tra ghi sai type và chuyển dữ liệu |
| Tag thành field hoặc ngược lại | `device_id` từ tag → field | **MAJOR** | Đổi semantics identity/series và câu truy vấn |
| Đổi nghĩa timestamp | Ingest time → event time | **MAJOR** | Backfill/cắt chuyển có kiểm chứng |
| Đổi tần suất lấy mẫu | 10s → 5s | MINOR hoặc MAJOR tùy API/dashboard | Cập nhật sampling contract, retention, cảnh báo, kiểm tra biểu đồ |

**Không có một quy tắc duy nhất cho mọi hệ thống**: thay đổi thêm field vẫn có thể phá consumer có logic chọn `SELECT *` và giả định tập cột cố định. Cần dựa trên **consumer contract** đã công bố, không chỉ nhìn khả năng InfluxDB chấp nhận thêm cột.

### 5.2. Đặt schema version ở đâu?

Ưu tiên **catalog/manifest cùng mã nguồn** làm nguồn chân lý. Không mặc định thêm `schema_version` vào **mọi point**, vì cách đó làm dữ liệu phình lên và có thể đổi point identity khi biến thành tag.

| Cách quản lý | Khi phù hợp | Lưu ý |
|---|---|---|
| **Manifest ngoài InfluxDB** (`schema_id`, `version`, fields, units, owner, ngày hiệu lực) | **Mặc định đề xuất** | Được review cùng producer/consumer; không làm thay đổi series |
| Metadata trong pipeline/telemetry producer | Cần debug các bản collector đang phát dữ liệu | Phân biệt version producer và version schema |
| `schema_major=2` làm **tag** | Consumer cần phân tách major bằng filter trực tiếp | Tag mới đổi **series key**; nếu cùng timestamp vẫn là point khác |
| `schema_version="2.1.0"` làm **field string** | Muốn lưu dấu version với từng quan sát | Không thay point identity; khó dùng làm dimension trong TSM |
| Table mới như `environment_v2` | Breaking change mạnh, cần chạy song song | Dashboard/truy vấn phải đọc đúng table; quản lý retention/backfill |

Không dùng tag `schema_version=2026-12-07T12:34:56Z` cho **mỗi lần ghi**: nó tạo tổ hợp tag rất lớn, đặc biệt nguy hiểm với TSM. Với **InfluxDB 3**, phân chia table theo version cũng làm tăng công việc truy vấn và di trú; hãy cân nhắc mục tiêu chứ không tự động thêm suffix `_vN` cho mọi minor release.

### 5.3. Mẫu schema contract (không phải file InfluxDB bắt buộc)

Mẫu YAML dưới đây là **tài liệu do đội tự quản**, để review cùng ứng dụng, Telegraf và dashboard. Nó không phải cú pháp `module-info.json` hay cấu hình server InfluxDB:

```yaml
schema_id: telemetry.environment
schema_version: 2.0.0
owner: observability-team
effective_from_utc: "2026-12-07T00:00:00Z"
target:
  product: InfluxDB 3 Core
  database: plant_metrics
  table: environment
time:
  semantic: sample_time
  timezone: UTC
  precision: ns
  source: sensor_clock_synchronized
tags:
  device_id: {type: string, required: true}
  site: {type: string, required: true}
fields:
  temperature_c: {type: float64, unit: Cel, required: true}
  humidity_pct: {type: float64, unit: "%", range: [0, 100]}
  battery_v: {type: float64, unit: V, range: [0, 6]}
quality:
  missing: omit_field
  duplicate_points: reject_or_handle_before_write
  invalid_measurements: quarantine
compatibility:
  previous_schema: telemetry.environment/1.4.0
  dual_read_until: "2027-01-31T00:00:00Z"
```

Các giá trị như `range`, `required`, `duplicate_points` và `invalid_measurements` là **quy tắc kiểm tra của pipeline/đội**, không phải lời hứa rằng InfluxDB sẽ tự thực thi chúng. Hệ thống cần validator ở producer/collector, kiểm tra chất lượng dữ liệu và quy trình xử lý các record bị từ chối. Với InfluxDB 3 Core có **implicit schema**, ví dụ một field mới có thể được tạo khi lần đầu xuất hiện; công việc quản trị schema vẫn là trách nhiệm của đội.

## 6. Thay đổi schema qua từng thế hệ InfluxDB

Một số quyết định không thể đưa ra nếu chưa biết **bản triển khai**. Bảng sau diễn giải các ràng buộc phổ biến:

| Vấn đề | InfluxDB 1/2 OSS (TSM) | InfluxDB 3 Core | InfluxDB 3 Enterprise |
|---|---|---|---|
| Nhóm dữ liệu | Measurement trong database/RP (v1) hoặc bucket (v2) | Table trong database | Table trong database |
| Tạo field mới | Schema-on-write; point ghi field mới có thể mở rộng dữ liệu | **Implicit schema**: tự nhận table/column từ Line Protocol | **Implicit mặc định** hoặc **explicit** nếu tạo database ở chế độ hỗ trợ |
| Chốt type field | Cùng shard TSM có thể gặp **field type conflict** nếu đổi kiểu; qua shard có nuances | Cột có type; ghi sai type bị từ chối | Cột có type; explicit schema kiểm tra table/column đã khai báo |
| Rename/type change tại chỗ | Không nên xem là thao tác migration không rủi ro | **Thêm cột là additive; không hỗ trợ rename/remove/đổi type của cột hiện hữu qua update table** | Tương tự; cần quy trình migration riêng |
| High-cardinality tags | Cần đánh giá **series cardinality** và index | Engine khác TSM; vẫn cân nhắc nhiều tags, độ rộng schema | Tùy phiên bản/storage mode và cấu hình cụm |
| Ngôn ngữ kiểm tra | InfluxQL (v1), Flux và API tương thích InfluxQL (v2) | SQL và InfluxQL | SQL và InfluxQL |

**Điểm phiên bản cần nhận diện:** trong InfluxDB 3 Core, các phiên bản hiện hành của tài liệu chính thức mô tả **implicit schema mode**: bảng/cột được tạo qua dữ liệu ghi; Core không cho tạo database `explicit schema mode`. Với **InfluxDB 3 Enterprise 3.12+**, có thể chọn `explicit` ngay khi tạo database để yêu cầu khai báo table/column trước khi ghi; chế độ này **không thể đổi tại chỗ** sau khi tạo database. Nếu dùng bản Enterprise thấp hơn hoặc cụm chưa đạt catalog feature level tương ứng, phải kiểm tra lại tính năng. Khi sửa schema, **chỉ thêm cột** qua giao diện cập nhật; đổi tên hoặc đổi type đòi hỏi chiến lược cột/table mới và di trú.

### 6.1. Trật tự tags trong InfluxDB 3 là quyết định thiết kế sớm

Với **InfluxDB 3 Core**, tài liệu schema design nêu **lần ghi đầu tiên vào table** ảnh hưởng **thứ tự cột vật lý**; nên ưu tiên các tag được lọc thường xuyên trong query. Chẳng hạn nếu phần lớn truy vấn lọc `site` rồi `device_id`, hãy nhất quán đặt các tags ưu tiên đó ở đầu dữ liệu ghi đầu tiên:

```text
environment,site=factory-a,device_id=sensor-07 temperature_c=27.4
```

Không đồng nhất quy tắc này với khuyến nghị sắp tag keys theo thứ tự chữ cái thường gặp ở **TSM**. Việc tối ưu phải theo **sản phẩm và truy vấn thật**, còn quy ước chung vẫn là các tag keys/field keys phải nhất quán về ý nghĩa.

### 6.2. Không để schema “nở” vô tình

Một collector có bug có thể sinh `temp_sensor_001`, `temp_sensor_002`, ... thành **field keys mới**. Ở InfluxDB 3, chúng trở thành **nhiều cột**; table quá rộng/sparse gây tăng chi phí và có thể chạm **giới hạn cột theo cấu hình/phiên bản**. Ở TSM, schema động vẫn khó tổng hợp và bảo trì.

**Đúng hơn:** giữ `temperature_c` là **field key cố định**, đưa định danh thiết bị vào **tag value** khi phù hợp:

```text
# Không nên tạo field động cho mỗi thiết bị
environment temp_sensor_001=27.4,temp_sensor_002=27.6

# Mỗi thiết bị là một point, schema ổn định
environment,device_id=sensor-001 temperature_c=27.4
environment,device_id=sensor-002 temperature_c=27.6
```

## 7. Kế hoạch nâng schema không làm sai lịch sử dữ liệu

Giả sử schema `environment/1.4.0` có field `temp_f` (°F) nhưng sản phẩm mới dùng `environment/2.0.0` với `temperature_c` (°C). **Đổi đơn vị là thay đổi ý nghĩa dữ liệu**; không được tiếp tục ghi °C vào field cũ `temp_f` hoặc đổi tên mù quáng vì dashboard cũ có thể vẫn nhân công thức từ °F.

### 7.1. Chiến lược “expand → migrate → contract”

```mermaid
flowchart LR
    A["1. Contract v1 đang chạy"] --> B["2. Expand: thêm field mới và kiểm tra"]
    B --> C["3. Dual-read/dual-write có kiểm soát"]
    C --> D["4. Backfill lịch sử, đối soát theo khoảng thời gian"]
    D --> E["5. Chuyển dashboard, alert, SDK sang v2"]
    E --> F["6. Ngừng field cũ khi hết thời gian tương thích"]
    F --> G["7. Theo dõi và ghi phiên bản mới"]
```

Trong giai đoạn chuyển tiếp, producer có thể ghi **cả field cũ và mới vào cùng một point**, cùng source tags và timestamp, nếu **hai đại lượng thực sự đo cùng một sự kiện**:

```text
# Schema 1.x: field cũ
environment,device_id=sensor-07,site=factory-a temp_f=81.32 1735689600000000000

# Trong migration: một point chứa hai field với đơn vị tường minh
environment,device_id=sensor-07,site=factory-a temp_f=81.32,temperature_c=27.4 1735689660000000000

# Sau thời gian hỗ trợ: chỉ field mới
environment,device_id=sensor-07,site=factory-a temperature_c=27.5 1735689720000000000
```

**Không dựa vào cơ chế ghi trùng cùng point để backfill field theo kiểu UPDATE.** Trong InfluxDB 1/2 TSM, field sets trùng measurement/tag/timestamp được hợp nhất và field trùng key thường lấy giá trị ghi mới. Nhưng ở **InfluxDB 3 Core**, đụng point identity với cùng field key có thể có kết quả ghi đè **không xác định theo thứ tự ghi**. Với schema migration cần dữ liệu chuẩn xác, nên tạo point/table đích rõ ràng, backfill/kiểm tra trong môi trường staging và đối soát trước khi chuyển đọc.

### 7.2. Khi nào phải tạo table mới?

Đối với thay đổi kiểu field từ `error_count=12.0` thành `error_count=12i`, hoặc đổi cấu trúc identity từ `device_id` là field thành tag, **không thể coi đó là bổ sung cột bình thường** ở InfluxDB 3. Hãy cân nhắc:

- **Field key mới** trong cùng table, nếu tag set và ngữ nghĩa quan sát vẫn ổn định.
- **Table mới** như `environment_v2` nếu đổi nhiều thành phần, đổi tag set/identity, hoặc cần tách giai đoạn giao tiếp dữ liệu.
- **Database/bucket mới** nếu cần policy khác cho retention, quyền hoặc cô lập môi trường. Đặc biệt với InfluxDB 3 Core, retention period của database được chọn lúc tạo và **không thay đổi trực tiếp về sau**.

**Không nhất thiết tạo `_v2` chỉ vì thêm một field optional**: điều đó buộc downstream phải hợp nhất nhiều table không cần thiết. Quyết định phải cân bằng khả năng tương thích, truy vấn, chi phí backfill và thời gian hỗ trợ song song.

### 7.3. Kịch bản chuyển đổi với InfluxDB 3 SQL

Giả sử đã có bảng `environment` ở database `plant_metrics` và giai đoạn dual-write đã ghi cả `temp_f` và `temperature_c`. Query kiểm tra trong InfluxDB 3 Core/Enterprise:

```sql
-- Kiểm tra độ lệch giữa dữ liệu cũ (F) và mới (C).
SELECT
    time,
    device_id,
    site,
    temp_f,
    temperature_c,
    ABS(temperature_c - ((temp_f - 32.0) * 5.0 / 9.0)) AS delta_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND temp_f IS NOT NULL
  AND temperature_c IS NOT NULL
ORDER BY time DESC
LIMIT 100;
```

**Mục tiêu:** `delta_c` nhỏ hơn ngưỡng làm tròn đã công bố, ví dụ `0.05 °C` nếu pipeline làm tròn hai chữ số thập phân. Query này chỉ kiểm tra những point có **cả hai field**; phải kiểm tra **tỷ lệ thiếu** của field mới riêng, nếu không dashboard có thể bỏ sót hàng mà query không thấy.

Với **InfluxDB 2 OSS/Flux**, cùng ý tưởng phải làm việc trên `_measurement`, `_field` và `_value`; không dùng nguyên câu SQL trên `/api/v2/query`. Với **InfluxDB 1 OSS**, viết InfluxQL hoặc xử lý transform ngoài DB phù hợp. Không dùng một đoạn migration cho mọi thế hệ.

### 7.4. Checklist rollout schema

1. **Định nghĩa thay đổi:** ghi schema cũ/mới, ý nghĩa, type, unit, tag identity, timestamp, owner.
2. **Tìm consumer:** truy vấn, dashboard, alert thresholds, scheduled tasks/Telegraf processors, SDK, ETL và báo cáo downstream.
3. **Chốt version:** major/minor/patch theo chính sách, thời điểm hiệu lực, thời gian hỗ trợ song song.
4. **Thử ở staging:** ghi và đọc point mẫu với cùng sản phẩm/phiên bản InfluxDB thực tế; kiểm tra field type conflicts và reserved names.
5. **Dual-write/dual-read có mục đích:** bảo đảm không nhân đôi sự kiện hoặc tạo sai series key; so sánh cả giá trị lẫn coverage.
6. **Backfill có kiểm soát:** tính timestamp chính xác, giới hạn retention, khả năng rollback, tránh overwrite bất định của v3.
7. **Cắt chuyển:** cập nhật dashboards, cảnh báo và hướng dẫn cho team; quan sát lỗi write/query và chỉ số data quality.
8. **Ngừng hợp đồng cũ:** sau thời gian tương thích, ngừng phát và khai báo deprecated; xóa dữ liệu/cột cũ chỉ theo quy trình sản phẩm phù hợp.

## 8. Kết nối quy ước với Telegraf và cảnh báo

Telegraf thường cung cấp tên measurement/tag/field theo plugin, không tự áp quy ước tên của dự án. Ví dụ plugin CPU có thể phát field `usage_user`, ý nghĩa thường là **phần trăm CPU**; theo contract của đội có thể chuẩn hóa thành `usage_user_pct` tại bước processor/collector nếu đó là tên thống nhất. Quan trọng là mọi nguồn CPU đều đi qua **cùng ánh xạ**; đừng để chỉ một host đổi tên làm dashboard bỏ sót.

Mô hình luồng:

```text
Telegraf input / SDK / gateway
    -> parse source payload + xác định firmware/producer version
    -> kiểm tra required tags, field types, bounds và timestamp
    -> chuẩn hóa tên + quy đổi đơn vị vào canonical schema
    -> ghi InfluxDB (đúng API theo 1.x / 2 OSS / 3 Core/Enterprise)
    -> truy vấn/ghi nhận schema_version, data-quality metrics
    -> dashboard / cảnh báo đọc dữ liệu đã chuẩn hóa
```

Các kiểm tra đáng có tại nguồn/collector:

| Kiểm tra | Ví dụ | Hành động khi sai |
|---|---|---|
| Required tag | Thiếu `device_id` hoặc `site` | Từ chối/quarantine với lý do, không gán định danh giả |
| Type | `temperature_c="27.4"` là string thay vì float | Parse/validate tại ranh giới nếu hợp lệ; không đưa string vào cột số |
| Unit | Nguồn gửi °F nhưng field tên `temperature_c` | Convert theo schema source, nếu không xác định unit thì cách ly |
| Range | `humidity_pct=172` | Đánh dấu bất thường; ngưỡng vật lý/đặc thù thiết bị xác định ở contract |
| Timestamp | Tương lai nhiều giờ hoặc quá cũ | Quarantine/log, tránh “sửa” im lặng bằng now() |
| Duplicate identity | Hai sự kiện có cùng tags và timestamp | Định danh event rõ; không tin field `event_id` tự làm point khác |
| Unknown field | `temprature_c` viết sai chính tả | Bắt lỗi trước khi v3 implicit schema tạo cột mới |

### Ví dụ cảnh báo sai vì đổi đơn vị

Đội vận hành có ngưỡng cảnh báo **nhiệt độ lớn hơn 35 °C**. Nếu producer mới gửi `95` (°F) vào `temperature_c`, alert sẽ báo sai rằng nhiệt độ 95 °C; nếu dashboard tự đổi từ °F nhưng alert không đổi, hai nơi sẽ mâu thuẫn.

Giải pháp là lưu **`temperature_c=35.0`**, khai báo ngưỡng `35 °C` bằng cùng đơn vị, và có test xác minh `95 °F → 35 °C` trước khi thay source. Nếu độ ẩm cảnh báo dưới `30%`, trường `humidity_pct=0.28` không tương đương 28%; cần quy định chính thức là `28.0` trên thang 0–100.

## 9. Ví dụ thực hành thiết kế ba schema

### 9.1. Metrics máy chủ

```text
cpu,env=prod,host=web-01,region=ap-southeast-1 usage_user_pct=17.4,usage_system_pct=5.8 1735689600000000000
memory,env=prod,host=web-01,region=ap-southeast-1 used_bytes=67108864i,total_bytes=134217728i 1735689600000000000
```

- `cpu` và `memory` là hai nhóm đại lượng khác nhau, nhưng dùng cùng tags `env`, `host`, `region` để dễ liên hệ.
- `usage_user_pct` và `usage_system_pct` đều theo **thang 0–100**; `used_bytes` và `total_bytes` là số nguyên byte.
- Nếu dashboard muốn phần trăm RAM, công thức từ hai fields phải xử lý mẫu có `total_bytes=0` hoặc thiếu field; không mặc định mọi host đều có mẫu cùng timestamp.

### 9.2. Cảm biến môi trường

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,humidity_pct=61.0,battery_v=3.74 1735689600000000000
```

- `device_id`, `site` là tags để tra lịch sử theo thiết bị/khu vực.
- Các số liệu vật lý là fields có hậu tố đơn vị.
- Timestamp là thời điểm đo của sensor theo **UTC**, không phải thời gian server nhận lại batch sau sự cố mạng.

### 9.3. Sự kiện thiết bị

```text
device_event,device_id=sensor-07,severity=warning code="LOW_BATTERY",battery_v=3.2,active=true 1735689600000000000
```

Sự kiện có thể có tag `severity` vì số giá trị phân loại ít và thường lọc theo mức độ; `code` là field string trong ví dụ. Nếu cần nhóm theo `code` liên tục, đánh giá chuyển thành tag dựa trên cardinality và engine. **Hai sự kiện cùng measurement, tag set và timestamp có thể đụng point identity**; đổi mỗi `code` trong field không giúp chúng trở thành hai point khác nhau. Nếu bảo toàn sự kiện là yêu cầu cứng, bổ sung chiến lược định danh event theo mô hình và độ phân giải timestamp phù hợp, sau đó kiểm chứng trên engine đang dùng.

## 10. Bài tập kiểm tra hợp đồng schema

Cho dữ liệu chưa chuẩn hóa:

```text
SENSOR_A,site=FactoryA TEMP=77.0 1735689600
SENSOR_B,site=FactoryA temperature=298.15 1735689600
cpu_web01 usage=0.83
http_request,service=payments duration=1200i,status=500i
```

Giả định **SENSOR_A đo °F**, **SENSOR_B đo Kelvin**, `usage=0.83` là ratio 0–1, `duration=1200i` là microsecond. Hãy tự trả lời:

1. Đề xuất canonical measurement/table, tag keys và field keys để đọc hai cảm biến như cùng đại lượng.
2. Quy đổi giá trị hai cảm biến sang °C và ghi một dòng Line Protocol minh họa với precision `s` cho mỗi sensor.
3. Chuẩn hóa CPU usage và request duration: field tên gì, giá trị sau chuyển đổi là bao nhiêu?
4. Khi dashboard cũ dùng `usage`, việc đổi field thành `usage_pct` nên được version như thế nào? Cần kiểm tra những consumer nào?

**Lời giải gợi ý:**

```text
# Đặt precision=s trên API ghi cho hai timestamp 1735689600.
environment,device_id=sensor-a,site=factory-a temperature_c=25.0 1735689600
environment,device_id=sensor-b,site=factory-a temperature_c=25.0 1735689600

# Ratio 0.83 -> 83%:
cpu,host=web-01 usage_pct=83.0

# 1200 microsecond -> 1.2 millisecond:
http_request,service=payments duration_ms=1.2,status_code=500i
```

- Hai sensor cùng đo **25 °C** vì `(77 - 32) × 5/9 = 25` và `298.15 - 273.15 = 25`.
- `status_code=500i` là một **field integer** theo ví dụ. Nếu cần phân nhóm status code, có thể cân nhắc tag (chuỗi) ở một schema khác; không thay role âm thầm.
- Khi tên `usage` đổi thành `usage_pct`, nếu dashboard/alert cũ vẫn đọc `usage` thì sẽ mất dữ liệu. Dùng chiến lược tương thích (dual-write hoặc transform) rồi tăng **MAJOR** khi bỏ tên cũ; kiểm tra dashboard, alert, ETL, SDK và consumer truy vấn.

## 11. Bảng kiểm trước khi công bố schema

| Câu hỏi | Điều kiện đạt |
|---|---|
| Tên có thống nhất không? | Tên đơn nghĩa, chữ thường/snake_case, không nhúng host/date, không đụng keywords |
| Units có nhất quán không? | Mỗi field có đơn vị chuẩn, thang đo và công thức convert được lưu |
| Field types có ổn định không? | Float/int/bool/string rõ ràng, không có write type conflict |
| Tags có phù hợp không? | Lọc/nhóm được, không gây cardinality quá lớn ở TSM; tránh nhiều cột/sparse schema ở v3 |
| Timestamp có rõ nghĩa không? | Event/sample time, UTC, precision, clock và late-data policy |
| Schema version có được quản lý không? | Manifest, owner, effective date, migration/deprecation plan |
| Consumer có đọc đúng không? | Dashboard, alert, ETL, Telegraf, SDK có smoke test giá trị/đơn vị |
| Đã kiểm tra đúng sản phẩm chưa? | Có tên InfluxDB 1/2/3, Core/Enterprise/Cloud và API/ngôn ngữ tương ứng |
| Có thể rollback không? | Ghi rõ thời gian dual-read/write, mapping cũ/mới, kiểm chứng backfill |

**Ghi nhớ:** quy ước tên giúp hỏi đúng câu hỏi, đơn vị đo giúp tính đúng kết quả, còn phiên bản schema giúp thay đổi dữ liệu **có kiểm soát**. Một schema tốt phải bảo toàn ý nghĩa của point qua ứng dụng, Telegraf, InfluxDB, dashboard và cảnh báo, không chỉ thỏa parser của Line Protocol.

## Nguồn đọc chính thức theo sản phẩm

1. [InfluxDB 1 OSS — Schema and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/) — measurement, series, tag/field, cardinality và quy ước tên với TSM.
2. [InfluxDB 2 OSS — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — chọn measurement/tag/field theo cách truy vấn và khả năng lập chỉ mục.
3. [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — primary key, wide/sparse schema, trật tự tags và cách đặt tên.
4. [InfluxDB 3 Core — Naming restrictions](https://docs.influxdata.com/influxdb3/core/reference/naming-restrictions/) — giới hạn tên database/table và reserved keywords.
5. [InfluxDB 3 Core — Line Protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — type, timestamp, escape và ví dụ point.
6. [InfluxDB 3 Core — Add columns to a table](https://docs.influxdata.com/influxdb3/core/admin/tables/update/) — thay đổi **chỉ thêm cột**, không rename/đổi type tại chỗ.
7. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/) — explicit schema mode ở Enterprise 3.12+, khai báo cột và sự khác biệt với Core.
