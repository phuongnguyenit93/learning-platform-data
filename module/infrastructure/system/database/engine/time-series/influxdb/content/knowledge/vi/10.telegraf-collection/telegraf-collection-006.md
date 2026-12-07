# Chuẩn hóa tag, đổi tên field và lọc metric

> **Chương: Thu thập với Telegraf.** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, giúp tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Trọng tâm ở đây là **chuẩn hóa metric ngay trong pipeline Telegraf**: thống nhất tag và giá trị tag giữa nhiều nguồn, đổi tên measurement/field/tag theo hợp đồng dữ liệu, và lọc metric/field/tag không cần thiết trước khi gửi tới InfluxDB. Bài tập trung vào cấu hình processor và metric filters; không đi sâu thiết kế schema tổng thể, timestamp/precision, backfill hay quản trị retention.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao các input plugin khác nhau có thể phát ra cùng một thông tin nhưng dùng tên measurement, tag và field khác nhau.
2. Thiết kế quy tắc chuẩn hóa có tính ổn định: tên thống nhất, giá trị tag thống nhất, kiểu field nhất quán và không làm mất thông tin định danh.
3. Dùng các processor `rename`, `strings`, `regex`, `converter` và `enum` đúng mục đích.
4. Phân biệt **selector** (chọn/bỏ cả metric) với **modifier** (chỉ giữ hoặc loại tag/field).
5. Dùng `namepass`, `namedrop`, `tagpass`, `tagdrop`, `metricpass`, `fieldinclude`, `fieldexclude`, `taginclude` và `tagexclude`.
6. Sắp xếp thứ tự processor, kiểm tra dữ liệu trước/sau biến đổi và phát hiện trường hợp lọc nhầm hoặc xóa hết fields.
7. Xác minh metric cuối cùng được ghi vào InfluxDB đúng tên, tag, field và tập dữ liệu cần lưu.

## 2. Vì sao cần chuẩn hóa ở tầng thu thập?

Trong một hệ thống, nhiều input plugin có thể lấy cùng loại dữ liệu nhưng dùng quy ước khác nhau:

| Nguồn | Metric đầu vào minh họa | Khác biệt |
|---|---|---|
| MQTT cảm biến | `environment,site=HCM,sensor=s01 temp="28.4"` | Tên tag `sensor`, field `temp`, site viết hoa, số đo ở dạng chuỗi. |
| Agent máy chủ | `cpu,host=web-01 usage_idle=81.2` | Measurement `cpu`, tag `host`, field theo tên plugin. |
| HTTP exporter | `nginx_requests,resp_code=200 request_time=0.13` | Tag status là mã đầy đủ, có thể cần nhóm thành lớp 2xx/4xx/5xx. |
| Ứng dụng | `service,hostname=api-01 status="green"` | Tag `hostname` thay vì `host`; trạng thái dạng chữ. |

Nếu lưu nguyên trạng, truy vấn downstream phải nhớ nhiều tên khác nhau cho cùng một khái niệm. Khi chuẩn hóa trong Telegraf, các hệ thống tiêu thụ có thể dùng quy ước nhất quán.

Một quy tắc mục tiêu có thể là:

- Tên measurement dùng quy ước ổn định, ví dụ `sensor_environment`, `host_cpu`.
- Tag định danh dùng `host`, `device_id`, `site`, `environment`.
- Field dùng tên mô tả đại lượng và đơn vị, ví dụ `temperature_c`, `humidity_pct`, `usage_idle_pct`.
- Giá trị tag phân loại dùng chữ thường và bảng giá trị thống nhất, ví dụ `site=hcm`, `environment=production`.
- Metric, tag hoặc field không phục vụ truy vấn/vận hành được loại có chủ đích trước khi ghi.

**Chuẩn hóa không có nghĩa là đổi mọi thứ thành chữ thường hoặc xóa mọi tag lạ.** Mỗi phép biến đổi phải giữ nguyên ý nghĩa, tránh nhập nhằng giữa hai nguồn, và được kiểm tra trước khi áp dụng trên toàn bộ luồng dữ liệu.

## 3. Metric đi qua pipeline Telegraf như thế nào?

Processor hoạt động ở giữa input và output:

```mermaid
flowchart LR
    A["Input plugins<br/>MQTT, CPU, Prometheus, disk"] --> B["Processor 1<br/>Chuẩn hóa giá trị tag"]
    B --> C["Processor 2<br/>Đổi tên tag/field"]
    C --> D["Processor 3<br/>Chuyển kiểu dữ liệu"]
    D --> E["Metric filters<br/>Giữ/bỏ metric, tag, field"]
    E --> F["Output filters"]
    F --> G[("InfluxDB")]
    F --> H[("File / output khác")]
```

- **Input plugin** tạo metric từ dữ liệu nguồn. Một số input cho phép đổi tên measurement, gắn tag hoặc lọc field ngay trong cấu hình input.
- **Processor plugin** biến đổi metric đang có: đổi tên, sửa giá trị, chuyển kiểu, thêm tag hoặc lọc.
- **Output plugin** có thể nhận một tập metric riêng nhờ filter; cùng một metric không nhất thiết phải gửi đến mọi output.

Telegraf phân biệt hai loại thao tác:

| Loại | Ví dụ | Kết quả |
|---|---|---|
| Biến đổi metric | Đổi tag `hostname` thành `host` | Metric vẫn được giữ nhưng tên tag thay đổi. |
| Lọc metric | Bỏ metric `container_debug` | Metric không đi tiếp qua input/output tương ứng; processor filter có semantics riêng. |
| Lọc thành phần | Chỉ giữ field `usage_idle` | Metric chỉ còn field được chọn; nếu không còn field nào thì metric bị loại. |

**Chọn đúng vị trí xử lý:** nếu input không cần thu một loại dữ liệu ngay từ đầu, lọc tại input có thể tiết kiệm xử lý và bộ nhớ. Nếu nhiều input cần cùng quy tắc, dùng processor chung. Nếu chỉ một đích không cần metric, lọc tại output để các output khác vẫn nhận được dữ liệu.

## 4. Chuẩn hóa tag: tên, giá trị và nguồn gắn tag

### 4.1. Phân biệt tag key và tag value

- **Tag key** là tên thuộc tính, ví dụ `device_id`, `site`, `environment`.
- **Tag value** là giá trị của thuộc tính, ví dụ `s01`, `hcm`, `production`.

Hai việc chuẩn hóa khác nhau:

```text
# Đổi tên tag key:
environment,hostname=web-01 site=HCM value=1.0
# sau rename:
environment,host=web-01 site=HCM value=1.0

# Chuẩn hóa tag value:
environment,host=web-01,site=HCM value=1.0
# sau lowercase:
environment,host=web-01,site=hcm value=1.0
```

Dùng `processors.rename` để đổi **key**; dùng `processors.strings` hoặc `processors.regex` để đổi **value**. Nhầm hai thao tác có thể làm metric có tên tag đúng nhưng giá trị vẫn không thống nhất.

### 4.2. Gắn tag mặc định bằng global tags hoặc override processor

Tag chung cho tất cả metric của agent có thể đặt trong `[global_tags]`:

```toml
[global_tags]
  environment = "production"
  region = "ap-southeast-1"
```

Đây là lựa chọn phù hợp khi tất cả metrics của agent thuộc cùng môi trường/vùng. Nếu cần đảm bảo một số tag tồn tại hoặc áp dụng quy tắc ghi đè tại pipeline, dùng `processors.override`:

```toml
[[processors.override]]
  order = 1
  [processors.override.tags]
    environment = "production"
    region = "ap-southeast-1"
```

Override processor có thể chuẩn hóa tag naming convention và gắn metadata chung. Hãy xác định rõ tag nào là authoritative: nếu input đã có `environment=staging` nhưng processor ép thành `production`, dữ liệu có thể bị phân loại sai. Chỉ ghi đè khi chính sách triển khai xác nhận giá trị mới là đúng.

### 4.3. Chuẩn hóa chữ hoa/thường và khoảng trắng trong tag value

Ví dụ tag `site` từ các nguồn có thể là `HCM`, `hcm`, `" HCM "`. Dùng `processors.strings`:

```toml
[[processors.strings]]
  order = 1
  namepass = ["sensor_environment"]

  [[processors.strings.trim]]
    tag = "site"

  [[processors.strings.lowercase]]
    tag = "site"
```

Kết quả minh họa:

```text
# Trước:
sensor_environment,site=" HCM ",device_id=s01 temperature_c=28.4

# Sau:
sensor_environment,site=hcm,device_id=s01 temperature_c=28.4
```

Processor `strings` còn hỗ trợ `uppercase`, `titlecase`, `trim_left`, `trim_right`, `trim_prefix`, `trim_suffix` và `replace`. Các thao tác được áp dụng theo thứ tự khai báo. Có thể chỉ định `dest` để lưu giá trị đã chuẩn hóa vào tag/field mới thay vì sửa tại chỗ.

**Lưu ý:** chữ thường chỉ là quy ước. Nếu mã thiết bị phân biệt hoa/thường hoặc giá trị có ngữ nghĩa nguyên bản, đừng tự ý đổi. Với mã quốc gia, tên site hoặc môi trường, nên có bảng ánh xạ giá trị hợp lệ thay vì chỉ áp dụng lowercase.

### 4.4. Đổi tên tag bằng rename processor

Giả sử một plugin phát tag `hostname`, còn các nguồn khác dùng `host`. Chuẩn hóa về `host`:

```toml
[[processors.rename]]
  order = 2

  [[processors.rename.replace]]
    tag = "hostname"
    dest = "host"

  [[processors.rename.replace]]
    tag = "sensor"
    dest = "device_id"
```

Ví dụ:

```text
# Trước:
service,hostname=api-01,sensor=s01 status="green"

# Sau:
service,host=api-01,device_id=s01 status="green"
```

Nếu metric đã có tag `host` cùng lúc với `hostname`, cần kiểm tra hành vi xung đột. Processor rename có quy tắc xử lý khi đích đã tồn tại; không giả định hai giá trị sẽ tự hợp nhất theo cách mong muốn. Hãy thử bằng metric có cả hai key trước khi triển khai.

### 4.5. Đổi tên measurement và field cùng processor

Một nguồn có thể phát:

```text
network_interface_throughput,hostname=backend-01 lower=10i,upper=1000i,mean=500i
```

Dùng rename processor để đưa về tên thống nhất:

```toml
[[processors.rename]]
  order = 2

  [[processors.rename.replace]]
    measurement = "network_interface_throughput"
    dest = "throughput"

  [[processors.rename.replace]]
    tag = "hostname"
    dest = "host"

  [[processors.rename.replace]]
    field = "lower"
    dest = "min"

  [[processors.rename.replace]]
    field = "upper"
    dest = "max"
```

Kết quả:

```text
throughput,host=backend-01 min=10i,max=1000i,mean=500i
```

Mỗi thao tác `replace` xử lý một loại key: `measurement`, `tag` hoặc `field`. Không khai báo đồng thời nhiều loại trong một block `replace`.

## 5. Đổi tên theo quy tắc và chuẩn hóa giá trị bằng regex

Khi tên/giá trị tuân theo một pattern, `processors.regex` giúp chuẩn hóa hàng loạt. Nó có thể xử lý giá trị tag/field dạng chuỗi, đổi tên tag/field và đổi tên measurement bằng biểu thức chính quy.

### 5.1. Chuẩn hóa HTTP response code

Các mã HTTP 200, 201, 204, 404, 500 có thể tạo nhiều tag value. Nếu dashboard chỉ cần nhóm lớp mã, dùng regex:

```toml
[[processors.regex]]
  order = 3
  namepass = ["nginx_requests"]

  [[processors.regex.tags]]
    key = "resp_code"
    pattern = "^(\\d)\\d\\d$"
    replacement = "${1}xx"
```

Kết quả:

```text
# Trước:
nginx_requests,resp_code=200 request_time=0.13

# Sau:
nginx_requests,resp_code=2xx request_time=0.13
```

Các mã `200`, `201`, `204` đều thành `2xx`; `404` thành `4xx`. Chỉ áp dụng nếu báo cáo không cần phân biệt từng mã cụ thể. Nếu vẫn cần mã chi tiết, giữ tag gốc và tạo tag mới (dùng `result_key`) hoặc giữ mã đầy đủ ở một field phù hợp.

### 5.2. Regex đổi tên field và tag key

```toml
[[processors.regex]]
  order = 3
  namepass = ["search_metrics"]

  [[processors.regex.field_rename]]
    pattern = "^search_(\\w+)d$"
    replacement = "${1}"

  [[processors.regex.tag_rename]]
    pattern = "^legacy_(\\w+)$"
    replacement = "${1}"
```

Regex rename khác regex value conversion:

- `fields` và `tags` thay đổi **giá trị** của key được chọn.
- `field_rename` và `tag_rename` thay đổi **tên key**.
- `metric_rename` đổi tên measurement.

Nếu key đích đã tồn tại, `result_key` có thể điều khiển cách giữ/ghi đè trong các phần rename. Mặc định khi đích trùng, Telegraf giữ cả key hiện tại và key nguồn, không thực hiện rename. Hãy kiểm tra đúng semantics của phiên bản đang cài.

### 5.3. Regex chỉ xử lý field string

Regex processor chỉ áp dụng chuyển đổi giá trị cho **field kiểu string**. Ví dụ field `request="/api/orders/1001"` có thể trích route template; field số `latency_ms=120.5` không được regex xử lý như chuỗi số.

Nếu cần chuẩn hóa số, dùng converter/processor phù hợp. Không chuyển một field numeric sang string chỉ để chạy regex rồi lại ép ngược, trừ khi có yêu cầu rõ và đã đánh giá chi phí.

## 6. Chuyển kiểu field và chuẩn hóa giá trị phân loại

### 6.1. Converter: khi nguồn gửi số dưới dạng string

Một số JSON, CSV hoặc input plugin có thể tạo field dạng chuỗi:

```text
sensor_environment,device_id=s01 temperature_c="28.4",humidity_pct="66.0"
```

Nếu cần tính trung bình hoặc so sánh số, chuyển kiểu trước khi ghi:

```toml
[[processors.converter]]
  order = 4
  namepass = ["sensor_environment"]

  [processors.converter.fields]
    float = ["temperature_c", "humidity_pct"]
```

Kết quả:

```text
sensor_environment,device_id=s01 temperature_c=28.4,humidity_pct=66.0
```

Converter có thể chuyển fields thành integer, float, string hoặc boolean theo cấu hình. Khi chuyển sang integer, kiểm tra cách xử lý phần thập phân và dữ liệu không parse được; không mặc định làm tròn theo nghiệp vụ. Với tag/field conversion, cần đảm bảo metric vẫn được định danh đúng và không tạo ra các điểm ghi đè ngoài ý muốn.

### 6.2. Enum: ánh xạ trạng thái thành mã chuẩn

Một input có thể phát trạng thái `green`, `amber`, `red`. Nếu cần số mã để tính toán hoặc cảnh báo:

```toml
[[processors.enum]]
  order = 5
  namepass = ["service_health"]

  [[processors.enum.mapping]]
    fields = ["status"]
    dest = "status_code"

    [processors.enum.mapping.value_mappings]
      green = 1
      amber = 2
      red = 3
```

Kết quả:

```text
# Trước:
service_health,host=api-01 status="green"

# Sau:
service_health,host=api-01 status="green",status_code=1i
```

Nếu không có mapping cho một giá trị và không cấu hình default, field nguồn được giữ nguyên và field đích không được tạo. Đây thường là lựa chọn an toàn hơn việc tự gán một mã mặc định có thể che giấu trạng thái mới. Nếu cần default, chọn giá trị biểu diễn rõ “unknown/other” và kiểm tra cách dashboard sử dụng.

## 7. Lọc metric: selector và modifier

Telegraf có hai nhóm metric filters.

**Selectors** quyết định plugin có xử lý metric hay không. Các selector thường dùng:

- `namepass`, `namedrop`: theo measurement name.
- `tagpass`, `tagdrop`: theo tag key/value.
- `metricpass`: biểu thức CEL linh hoạt.

**Modifiers** giữ hoặc loại các thành phần trong metric:

- `fieldinclude`, `fieldexclude`: chọn fields.
- `taginclude`, `tagexclude`: chọn tags.

| Filter | Đối tượng | Tác dụng |
|---|---|---|
| `namepass` | Measurement | Chỉ cho measurement khớp pattern đi qua plugin. |
| `namedrop` | Measurement | Loại measurement khớp pattern. |
| `tagpass` | Metric dựa trên tag | Chỉ metric có tag/value khớp mới được xử lý. |
| `tagdrop` | Metric dựa trên tag | Loại metric khớp điều kiện. |
| `metricpass` | Toàn metric | Giữ metric khi biểu thức CEL trả về true. |
| `fieldinclude` | Field keys | Chỉ giữ field khớp pattern. |
| `fieldexclude` | Field keys | Loại field khớp pattern. |
| `taginclude` | Tag keys | Chỉ giữ tag khớp pattern. |
| `tagexclude` | Tag keys | Loại tag khớp pattern. |

### 7.1. Lọc theo measurement name

Ví dụ chỉ giữ metric REST client từ Prometheus exporter:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  namepass = ["rest_client_*"]
```

Ngược lại, bỏ tất cả metric container từ một endpoint:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  namedrop = ["container_*"]
```

`namepass` và `namedrop` xét **measurement name**, không xét tên input plugin, tên tag hay field. Nếu measurement đã được đổi tên bằng `name_override` hoặc processor trước giai đoạn filter tương ứng, phải dùng tên thực tế tại điểm filter áp dụng.

### 7.2. Lọc theo tag value bằng tagpass/tagdrop

Ví dụ chỉ thu disk metrics có filesystem `ext4` hoặc `xfs`, hay path thuộc `/opt`/`/home`:

```toml
[[inputs.disk]]
  [inputs.disk.tagpass]
    fstype = ["ext4", "xfs"]
    path = ["/opt", "/home*"]
```

**Điểm dễ nhầm:** điều kiện trên các tag key khác nhau trong `tagpass` được kết hợp bằng **OR**. Metric sẽ qua nếu fstype khớp **hoặc** path khớp. `tagdrop` là phép loại ngược lại sau khi metric qua tagpass.

Ngoài ra, do cú pháp TOML, nếu dùng table tường minh `[inputs.disk.tagpass]`, đặt nó ở **cuối cấu hình input plugin đó**; nếu đặt trước các option khác, TOML có thể hiểu nhầm những option sau thuộc bảng tagpass. Inline table cũng có quy tắc vị trí riêng.

### 7.3. Khi cần điều kiện AND: metricpass với CEL

Nếu yêu cầu là filesystem thuộc ext4/xfs **và** path chính xác `/var/lib/influxdb`, dùng biểu thức CEL:

```toml
[[inputs.disk]]
  metricpass = 'tags["fstype"] in ["ext4", "xfs"] && tags["path"] == "/var/lib/influxdb"'
```

`metricpass` có thể đọc `name`, `tags`, `fields` và `time`. CEL linh hoạt hơn selector đơn giản nhưng có chi phí xử lý cao hơn; với throughput lớn, ưu tiên `namepass`, `tagpass` hoặc `fieldinclude` khi đủ đáp ứng.

**Cảnh báo khi viết CEL:** nếu biểu thức tham chiếu tag/field không tồn tại, lỗi runtime được ghi log và metric có thể được cho qua. Vì vậy không dùng `metricpass` làm ranh giới bảo mật hoặc giả định mọi lỗi đều fail-closed. Kiểm tra input có cấu trúc khác nhau và thử cả trường hợp thiếu key.

### 7.4. Chỉ giữ một số fields

Ví dụ CPU tổng chỉ cần user/system/idle, loại bỏ các field không dùng:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  fieldinclude = ["usage_user", "usage_system", "usage_idle"]
```

Hoặc loại hai field cụ thể:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  fieldexclude = ["usage_guest", "usage_steal"]
```

Modifiers chạy sau selector. Nếu `fieldinclude` không khớp field nào và metric không còn field, metric sẽ bị loại. Kiểm tra tên field thực tế của input plugin trước khi cấu hình; đừng dựa vào tên field tưởng tượng.

### 7.5. Chỉ giữ một số tags

Ví dụ CPU có thể sinh tag `cpu` cho từng core. Nếu chỉ cần phân biệt total và không cần metadata khác, dùng `taginclude`:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  taginclude = ["cpu"]
```

Hoặc loại tag filesystem:

```toml
[[inputs.disk]]
  tagexclude = ["fstype"]
```

Hãy cẩn thận: `taginclude` có thể xóa cả tag `host` hoặc global tags nếu chúng không nằm trong danh sách giữ. Nếu cần giữ local/global tags được khai báo tường minh, kiểm tra tùy chọn `always_include_local_tags` và `always_include_global_tags` theo phiên bản Telegraf.

## 8. Filter áp dụng ở input, processor hay output khác nhau thế nào?

Cùng một cấu hình selector nhưng vị trí plugin quyết định tác động:

| Vị trí filter | Metric không khớp sẽ… | Trường hợp dùng |
|---|---|---|
| Input plugin | Không được phát ra từ input đó | Không thu những measurement/interface không cần thiết. |
| Processor plugin | Bỏ qua processor đó và tiếp tục downstream **không đổi bởi processor này** | Chỉ biến đổi một nhóm metric, metric khác vẫn được gửi. |
| Aggregator plugin | Không được đưa vào phép tổng hợp đó; metric gốc tiếp tục theo pipeline | Chỉ tổng hợp nhóm metric đã chọn. |
| Output plugin | Không được gửi tới output đó | Chia luồng metrics đến các đích khác nhau. |

Ví dụ hai output: InfluxDB nhận CPU/memory, còn file nhận HTTP request metrics để debug:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "infrastructure"
  namepass = ["host_cpu", "host_memory"]

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  namepass = ["nginx_requests"]
```

Metric không khớp filter của một output chỉ bị loại khỏi **output đó**; nó vẫn có thể đi tới output khác. Nếu output đầu tiên nhận metric nhưng output thứ hai không nhận, đó là kết quả của routing, không nhất thiết là lỗi collector.

### 8.1. Selector và modifier được áp dụng theo thứ tự

Quy tắc tổng quát:

1. Selector chạy trước modifier.
2. `namepass` được xét trước `namedrop`.
3. `tagpass` được xét trước `tagdrop`.
4. Sau khi metric được chọn, `fieldinclude/fieldexclude` và `taginclude/tagexclude` điều chỉnh nội dung.

Vì vậy, không nên xóa một tag bằng `tagexclude` rồi kỳ vọng `tagpass` ở cùng plugin vẫn có thể dùng tag đã bị xóa; selectors được đánh giá trước modifiers.

## 9. Thứ tự processor và tương tác với aggregator

Khi có nhiều biến đổi, thứ tự là một phần của hợp đồng dữ liệu. Ví dụ:

1. Chuẩn hóa giá trị tag `site` về chữ thường.
2. Đổi tên `sensor` thành `device_id`.
3. Đổi tên field `temp` thành `temperature_c`.
4. Chuyển field `temperature_c` từ string sang float.
5. Lọc/route metric đến output.

Nếu chuyển kiểu trước khi đổi tên, processor converter phải tham chiếu tên field cũ. Nếu filter theo tên measurement sau khi measurement đã được đổi, filter phải dùng tên mới.

Telegraf cho phép `order` để kiểm soát thứ tự processor. Khi thứ tự quan trọng, **đặt order tường minh cho tất cả processor liên quan**, không chỉ một vài processor; processor không khai báo order có thể được thực hiện trước nhóm có order. Nếu không dùng order, giữ thứ tự khai báo trong cấu hình và xác minh bằng test.

### 9.1. Pipeline có aggregator có thể chạy processor hai lần

Khi cấu hình aggregator, pipeline có thể có dạng:

```text
Input -> Processor pass 1 -> Aggregator -> Processor pass 2 -> Output
```

Metric gốc đã qua processor trước aggregator; metric aggregate được tạo ở giữa pipeline rồi qua processor pass tiếp theo. Điều này có thể gây biến đổi hai lần nếu processor không idempotent. Ví dụ scale field nhân 10 có thể khiến raw metric 5 thành 50, rồi aggregate mean 50 lại thành 500 ở pass thứ hai.

Nếu pipeline dùng aggregator, đọc kỹ các tùy chọn `skip_processors_before_aggregators` và `skip_processors_after_aggregators`. Tài liệu Telegraf hiện hành cảnh báo mặc định của `skip_processors_after_aggregators` được lên kế hoạch thay đổi ở phiên bản 1.40; hãy đặt rõ giá trị theo ý định pipeline và phiên bản đang triển khai. Với custom processor, ưu tiên logic idempotent hoặc dùng filter để phân biệt raw metrics với aggregate metrics.

## 10. Ví dụ pipeline hoàn chỉnh: chuẩn hóa dữ liệu cảm biến và CPU

Giả sử MQTT payload của sensor chứa site viết hoa, tag `sensor`, field `temp` và `humidity` là chuỗi. Mục tiêu lưu vào InfluxDB 2.x với tên chuẩn:

- Measurement: `sensor_environment`.
- Tags: `site`, `device_id`, `environment`.
- Fields: `temperature_c`, `humidity_pct` dạng float.
- CPU chỉ lưu tổng máy, giữ ba fields quan trọng.

### 10.1. Cấu hình input

```toml
[agent]
  interval = "10s"

[global_tags]
  environment = "production"

[[inputs.mqtt_consumer]]
  servers = ["tcp://localhost:1883"]
  topics = ["factory/sensors/+/environment"]
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_environment"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "site"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "sensor"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temp"
      type = "string"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "humidity"
      type = "string"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  name_override = "host_cpu"
  fieldinclude = ["usage_user", "usage_system", "usage_idle"]
```

Payload mẫu:

```json
{
  "site": " HCM ",
  "sensor": "s01",
  "temp": "28.4",
  "humidity": "66.0"
}
```

### 10.2. Cấu hình processors

```toml
# Bước 1: chuẩn hóa tag value site.
[[processors.strings]]
  order = 1
  namepass = ["sensor_environment"]

  [[processors.strings.trim]]
    tag = "site"

  [[processors.strings.lowercase]]
    tag = "site"

# Bước 2: đổi tag/field key theo hợp đồng dữ liệu.
[[processors.rename]]
  order = 2
  namepass = ["sensor_environment"]

  [[processors.rename.replace]]
    tag = "sensor"
    dest = "device_id"

  [[processors.rename.replace]]
    field = "temp"
    dest = "temperature_c"

  [[processors.rename.replace]]
    field = "humidity"
    dest = "humidity_pct"

# Bước 3: chuyển field string thành float.
[[processors.converter]]
  order = 3
  namepass = ["sensor_environment"]

  [processors.converter.fields]
    float = ["temperature_c", "humidity_pct"]
```

### 10.3. Output

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "sensors"
```

Kết quả line protocol kỳ vọng (timestamp được Telegraf tạo theo thời gian metric, phần timestamp được lược bỏ trong ví dụ):

```text
sensor_environment,environment=production,site=hcm,device_id=s01 temperature_c=28.4,humidity_pct=66.0
host_cpu,environment=production,cpu=cpu-total usage_user=...,usage_system=...,usage_idle=...
```

Kết quả này cho thấy metric cảm biến đã có tag key/value chuẩn, field names và kiểu số phù hợp; CPU vẫn là metric riêng và chỉ còn fields được chọn. Hãy kiểm tra thứ tự tag/field thực tế và dữ liệu đầu ra bằng Telegraf test trước khi dùng làm hợp đồng cho dashboard.

## 11. Ví dụ lọc riêng cho từng nhóm dữ liệu

### 11.1. Chỉ lấy interface mạng có ý nghĩa

Nếu input network tạo nhiều interface ảo không cần thiết, dùng `tagdrop`:

```toml
[[inputs.net]]
  [inputs.net.tagdrop]
    interface = ["lo", "docker*", "veth*"]
```

Nếu cần chỉ giữ interface khớp một danh sách cụ thể:

```toml
[[inputs.net]]
  [inputs.net.tagpass]
    interface = ["eth0", "ens*"]
```

### 11.2. Chỉ ghi metric cần thiết vào từng bucket

Ví dụ output production chỉ nhận sensor và host metrics; output debug giữ nginx metrics trong thời gian kiểm tra:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "production_metrics"
  namepass = ["sensor_environment", "host_cpu"]

[[outputs.file]]
  files = ["./debug-metrics.lp"]
  data_format = "influx"
  namepass = ["nginx_requests"]
```

Output file cần quyền ghi và dung lượng phù hợp; xóa/rotate file theo chính sách log của hệ thống. Không gửi tất cả dữ liệu nhạy cảm sang file debug chỉ để tiện kiểm tra.

### 11.3. Lọc theo field nhưng giữ metric

Nếu input Prometheus tạo metric có nhiều fields nhưng chỉ cần `request_count` và `error_count`:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9090/metrics"]
  fieldinclude = ["request_count", "error_count"]
```

Nếu field names thực tế khác, cấu hình sẽ loại các field cần thiết và có thể làm metric rỗng. Trước tiên hãy quan sát dữ liệu đầu vào bằng test, sau đó mới khai báo include list.

## 12. Kiểm thử chuẩn hóa và lọc trước khi ghi

Một cấu hình Telegraf hợp lệ về TOML vẫn có thể tạo dữ liệu sai do tên key, thứ tự processor hoặc filter không khớp.

### 12.1. Kiểm tra cấu hình và metric sau input/processor

Với input polling như CPU, có thể chạy:

```bash
telegraf --config telegraf.conf --test
```

Lệnh test giúp xem metric đầu ra từ input và processor; nó không chứng minh output server đã nhận dữ liệu. Với service input như MQTT listener, cần cấu hình test/wait và gửi một bản tin trong khoảng thời gian kiểm thử, hoặc dùng môi trường thử có broker sẵn sàng.

### 12.2. Kiểm tra một metric theo từng bước

Dùng một payload mẫu cố định và lập bảng expected transformation:

| Bước | Measurement | Tags | Fields |
|---|---|---|---|
| Input | `sensor_environment` | `site=" HCM ",sensor=s01` | `temp="28.4",humidity="66.0"` |
| Sau strings | `sensor_environment` | `site=hcm,sensor=s01` | Không đổi |
| Sau rename | `sensor_environment` | `site=hcm,device_id=s01` | `temperature_c="28.4",humidity_pct="66.0"` |
| Sau converter | `sensor_environment` | `site=hcm,device_id=s01` | `temperature_c=28.4,humidity_pct=66.0` |
| Sau filters | Metric còn nguyên nếu name/tag/field pass | Các tag được giữ theo taginclude/tagexclude | Chỉ các field được giữ |

Sau đó chạy một lần gửi thật bằng `--once` trong môi trường thử và query InfluxDB để xác nhận measurement, tag, field type và số điểm.

### 12.3. Kiểm thử trường hợp biên

- Metric không có tag `site` có bị regex/strings xử lý lỗi hay đi qua không?
- Tag `site` có giá trị ngoài danh sách, ví dụ `hcm-west`, có bị chuẩn hóa sai thành `hcm` không?
- Field `temperature_c` có giá trị `"N/A"` thì converter xử lý ra sao?
- Measurement bị đổi tên rồi `namepass` có dùng đúng tên sau biến đổi không?
- `fieldinclude` có vô tình loại hết fields của metric khác không?
- `taginclude` có xóa `host` hoặc global tags cần cho dashboard không?
- Hai output có nhận đúng tập metric và không vô tình ghi trùng sang cùng đích không?
- Khi processor không match `namepass`, metric có đi tiếp nguyên trạng như dự kiến không?

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Dashboard không tìm thấy tag `host` | Processor đổi `hostname` không chạy hoặc filter đã bỏ tag | Quan sát metric sau rename và tag modifiers. |
| Tag value có cả `HCM` và `hcm` | Chưa trim/lowercase ở mọi nguồn hoặc processor filter scope sai | Kiểm tra từng input và `namepass`. |
| Field numeric bị lưu thành string | Parser tạo string, converter thiếu hoặc field name đã đổi sau filter | Đối chiếu thứ tự rename → converter. |
| Metric biến mất hoàn toàn | `namepass`/`tagpass` không khớp hoặc modifiers xóa hết fields | Bỏ filter tạm trong staging, kiểm tra input metric thô. |
| Một metric không qua processor nhưng vẫn được ghi | Filter đặt trên processor; metric không match chỉ bỏ qua processor và tiếp tục | Chuyển filter sang input/output nếu muốn drop khỏi luồng. |
| Metric được gửi tới sai bucket/output | Output filters chồng lấn hoặc tag routing không đúng | Kiểm tra selector của từng output và tag routing. |
| Giá trị regex không đổi | Field không phải string, pattern không khớp hoặc key sai | Xác nhận type/value và test regex riêng. |
| Field đích ghi đè giá trị cũ | Rename/converter/enum dùng destination đã tồn tại | Kiểm tra collision và chọn tên đích riêng. |
| CPU metric bị mất tag host | `taginclude` chỉ giữ `cpu` | Bổ sung tag cần thiết hoặc dùng `tagexclude`. |
| CEL filter có lỗi nhưng metric vẫn qua | CEL runtime lỗi khi tham chiếu key không tồn tại | Kiểm tra log và đảm bảo expression xử lý mọi dạng metric. |
| Metric aggregate bị đổi giá trị hai lần | Processor chạy ở cả hai pass quanh aggregator | Đặt skip option rõ hoặc làm processor idempotent. |

## 14. Nguyên tắc triển khai an toàn

1. **Xác định contract trước:** thống nhất measurement name, tag keys/values, field names/types và danh sách metric được phép ghi.
2. **Giới hạn scope processor:** dùng `namepass`/`tagpass` để processor chỉ tác động đúng nhóm metric.
3. **Đổi tên trước khi lọc theo tên mới:** nếu pipeline dựa vào measurement đã chuẩn hóa, đảm bảo filter chạy sau bước rename tương ứng.
4. **Giữ giá trị gốc khi cần audit:** có thể dùng `dest` để tạo tag/field mới, rồi loại field nguồn tại output sau khi xác nhận.
5. **Không xóa định danh thiết yếu:** `host`, `device_id`, `site` chỉ loại khi đã biết dashboard/query không cần.
6. **Không đưa dữ liệu biến động cao vào tag một cách tùy tiện:** request ID, trace ID, full URL có query và user ID thường không phù hợp làm tag lâu dài trong TSM.
7. **Không dùng filter làm cơ chế bảo mật:** metric filters là kiểm soát dữ liệu pipeline; quyền truy cập dữ liệu phải được thực hiện tại hệ thống đích.
8. **Triển khai theo từng input:** thử một nguồn, so output, rồi mới áp dụng quy tắc chung cho các nguồn khác.
9. **Theo dõi sau triển khai:** số metric trước/sau filter, số field bị loại, số processor errors, output write errors và độ đầy đủ dashboard.
10. **Có rollback:** giữ bản cấu hình trước thay đổi, so sánh sample và có thể quay lại nếu tag/field mới làm query cũ hỏng.

## 15. Bài tập thực hành có lời giải

### Bài tập 1 — Chuẩn hóa tag

Input phát:

```text
temperature,hostname=NODE-01,site=" HCM " temp=28.4
```

Yêu cầu: tag `hostname` đổi thành `host`, `site` thành chữ thường và bỏ khoảng trắng, field `temp` đổi thành `temperature_c`.

**Lời giải gợi ý:**

- `processors.strings`: `trim` rồi `lowercase` cho tag `site`.
- `processors.rename`: `hostname -> host`, `temp -> temperature_c`.

Kết quả:

```text
temperature,host=NODE-01,site=hcm temperature_c=28.4
```

### Bài tập 2 — Lọc metric hay lọc field?

Bạn cần bỏ toàn bộ metric measurement `container_debug`, nhưng vẫn giữ các fields `cpu_usage` và `memory_usage` trong `container_stats`.

**Lời giải:** dùng `namedrop=["container_debug"]` để bỏ cả measurement; dùng `fieldinclude=["cpu_usage","memory_usage"]` cho input/processor/output phù hợp để giữ fields. Không dùng `fieldexclude` để thay thế cho việc drop measurement.

### Bài tập 3 — Vì sao tagpass không phải AND?

Cấu hình:

```toml
[[inputs.disk]]
  [inputs.disk.tagpass]
    fstype = ["ext4"]
    path = ["/data"]
```

**Câu hỏi:** Metric có `fstype=xfs` và `path=/data` có qua không?

**Đáp án:** Có, vì tagpass kết hợp điều kiện trên các tag key bằng OR: path khớp là đủ. Nếu cần fstype ext4 **và** path /data, dùng `metricpass` CEL hoặc một logic lọc khác có ngữ nghĩa AND.

### Bài tập 4 — Regex có đổi được field số không?

Field `response_time=1.25` là float; bạn cấu hình `processors.regex.fields` với key `response_time`.

**Đáp án:** regex processor chỉ xử lý field string; field float sẽ không được biến đổi theo regex. Dùng converter/math processor phù hợp nếu cần chuyển đổi số.

### Bài tập 5 — Chọn processor đúng

| Yêu cầu | Công cụ phù hợp |
|---|---|
| Đổi tag key `hostname` thành `host` | `processors.rename` |
| Chuyển `site=" HCM "` thành `site=hcm` | `processors.strings` |
| Đổi `resp_code=200` thành `resp_code=2xx` | `processors.regex` |
| Chuyển field `temp="28.4"` thành float | `processors.converter` |
| Ánh xạ `status="green"` sang mã số | `processors.enum` |
| Chỉ gửi measurement `host_cpu` tới output InfluxDB | `namepass` trên output đó |
| Chỉ giữ field `usage_idle` | `fieldinclude` |

### Bài tập 6 — Phát hiện processor order sai

Một pipeline có field `temp` kiểu string. Processor đầu tiên converter `temperature_c` thành float, processor thứ hai rename `temp` thành `temperature_c`.

**Đáp án:** converter chạy trước khi field đích tồn tại nên không chuyển được `temp`. Đổi thứ tự thành **rename trước, converter sau**, rồi kiểm tra metric sau mỗi bước.

## 16. Checklist trước khi bật cấu hình trên production

- [ ] Measurement, tag keys và field names có contract rõ ràng.
- [ ] Chuẩn hóa tag key và tag value được phân biệt đúng.
- [ ] Giá trị chữ hoa/thường, khoảng trắng và alias được xử lý có chủ đích.
- [ ] Processor rename xử lý đúng trường hợp tag/field đích đã tồn tại.
- [ ] Regex chỉ dùng cho field string; pattern đã thử trên dữ liệu thực.
- [ ] Converter không biến lỗi parse thành giá trị số giả.
- [ ] Enum có quy tắc cho trạng thái chưa biết.
- [ ] Selectors và modifiers được đặt đúng loại.
- [ ] Đã kiểm tra tagpass OR và dùng metricpass khi cần AND.
- [ ] taginclude/fieldinclude không vô tình xóa hết thông tin cần thiết.
- [ ] Processor order được khai báo rõ khi phụ thuộc thứ tự.
- [ ] Đã xem xét processor chạy hai pass khi pipeline có aggregator.
- [ ] Mỗi output nhận đúng subset metric; không ghi nhầm dữ liệu debug vào production.
- [ ] Đã test metric trước/sau processor và query readback ở InfluxDB.
- [ ] Có rollback và dashboard/alert giám sát thay đổi sau triển khai.

## 17. Kết luận

Telegraf có thể làm lớp chuẩn hóa hữu ích giữa nhiều nguồn dữ liệu và InfluxDB. Dùng **rename** để thống nhất measurement/tag/field keys, **strings/regex** để chuẩn hóa giá trị, **converter/enum** để điều chỉnh kiểu và mã phân loại, rồi dùng **selectors/modifiers** để chỉ giữ metric, tag và field thực sự cần thiết. Chất lượng kết quả phụ thuộc vào scope và thứ tự processor: một filter đặt ở input, processor hay output có thể tạo ra kết quả rất khác nhau.

Hãy kiểm tra bằng metric mẫu trước khi triển khai: **input → sau từng processor → sau filter → output**. Khi line protocol cuối cùng có tên và giá trị đúng, dashboard/query dùng được và không mất metric cần thiết, pipeline mới đạt yêu cầu chuẩn hóa.

## Tài liệu tham khảo Telegraf chính thức

1. Telegraf — *Transform data with aggregator and processor plugins*, data flow, rename, converter, enum, regex và processor order: https://docs.influxdata.com/telegraf/v1/configure_plugins/aggregator_processor/
2. Telegraf — *Filter Telegraf metrics*, selectors, modifiers, tagpass OR và thứ tự filter: https://docs.influxdata.com/telegraf/v1/configuration/filtering/
3. Telegraf — *Rename processor plugin*: https://docs.influxdata.com/telegraf/v1/processor-plugins/rename/
4. Telegraf — *Regex processor plugin*, tag/field value và key rename: https://docs.influxdata.com/telegraf/v1/processor-plugins/regex/
5. Telegraf — *Strings processor plugin*, lowercase, trim, replace: https://docs.influxdata.com/telegraf/v1/processor-plugins/strings/
6. Telegraf — *Converter processor plugin*, field type conversion: https://docs.influxdata.com/telegraf/v1/processor-plugins/converter/
7. Telegraf — *Enum processor plugin*, value mapping: https://docs.influxdata.com/telegraf/v1/processor-plugins/enum/
8. Telegraf — *Override processor plugin*, thêm/chuẩn hóa tag: https://docs.influxdata.com/telegraf/v1/processor-plugins/override/
9. Telegraf — *Common plugin options*, processor order và aggregator options: https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/
10. Telegraf — *Configure Telegraf*, input/output/processor và metric filtering: https://docs.influxdata.com/telegraf/v1/configuration/
