# Chọn output tương thích InfluxDB 1.x, 2.x hoặc 3

> **Chương:** Thu thập với Telegraf  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp và các thế hệ InfluxDB; thực hành thu thập bằng Telegraf, lưu giữ, cảnh báo và vận hành.

## 1. Output plugin quyết định dữ liệu được gửi tới đâu

Telegraf chia pipeline thành hai nhóm plugin chính:

- **Input plugins** lấy metrics từ CPU, bộ nhớ, hệ điều hành, HTTP endpoint, MQTT, Prometheus, thiết bị mạng hoặc dịch vụ ứng dụng.
- **Output plugins** gửi metrics đã thu thập tới InfluxDB, Kafka, OpenTelemetry, file hoặc dịch vụ khác.

Input có thể chạy tốt nhưng dữ liệu vẫn không xuất hiện trong InfluxDB nếu output sai plugin, sai endpoint, sai loại xác thực hoặc ánh xạ nhầm nơi lưu. Vì vậy, khi kết nối Telegraf với InfluxDB, bước đầu tiên là **xác định chính xác sản phẩm đích và API ghi mà nó hỗ trợ**.

Tên plugin gần giống nhau nhưng cấu hình khác:

| Output plugin | Được giới thiệu từ Telegraf | Đích ghi chính |
| --- | ---: | --- |
| `outputs.influxdb` | v0.1.1 | InfluxDB 1.x qua HTTP hoặc UDP |
| `outputs.influxdb_v2` | v1.8.0 | InfluxDB 2.x qua HTTP; cũng được dùng với API tương thích v2 của một số sản phẩm InfluxDB 3 |
| `outputs.influxdb_v3` | v1.38.0 | Native HTTP write API của InfluxDB 3 Core/Enterprise |

Các mốc trên là phiên bản Telegraf có plugin, không phải phiên bản server InfluxDB. Ví dụ, `outputs.influxdb_v3` xuất hiện từ Telegraf 1.38.0; server InfluxDB 3 Core/Enterprise phải có API native tương ứng. Một cấu hình plugin được parse thành công không chứng minh endpoint đã chấp nhận request. <sup>[1]–[4]</sup>

```mermaid
flowchart TD
    A["Xác định server / dịch vụ"] --> B{"API ghi nào được hỗ trợ?"}
    B -->|"InfluxDB 1.x"| C["outputs.influxdb"]
    B -->|"InfluxDB 2.x / Cloud TSM"| D["outputs.influxdb_v2"]
    B -->|"InfluxDB 3 Core / Enterprise, native"| E["outputs.influxdb_v3 (Telegraf >= 1.38)"]
    B -->|"InfluxDB 3 compatibility v2"| D
    B -->|"InfluxDB 3 compatibility v1"| C
    C --> F["Kiểm tra URL, auth, database"]
    D --> G["Kiểm tra URL, token, org, bucket"]
    E --> H["Kiểm tra URL, token, database"]
    F --> I["Validate config và ghi thử"]
    G --> I
    H --> I
```

**Không chọn plugin theo tên phiên bản mà không kiểm tra API.** InfluxDB 3 có thể nhận ghi từ plugin v1/v2 qua compatibility API, nhưng đó không phải bằng chứng nó hỗ trợ toàn bộ hành vi quản trị, truy vấn hoặc schema của 1.x/2.x.

## 2. Ma trận chọn plugin theo sản phẩm đích

| Sản phẩm đích | Output Telegraf nên chọn | Mapping nơi lưu | Xác thực thường dùng |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | `outputs.influxdb` | `database` + retention policy | Basic Auth (username/password) nếu bật |
| InfluxDB OSS 2.x | `outputs.influxdb_v2` | `organization` + `bucket` | API token |
| InfluxDB Cloud (TSM) | `outputs.influxdb_v2` | Organization thật + bucket | API token |
| InfluxDB 3 Core/Enterprise, native API | `outputs.influxdb_v3` (Telegraf 1.38+) | `database` | Database token |
| InfluxDB 3 Core/Enterprise, API tương thích v2 | `outputs.influxdb_v2` | `organization=""`, `bucket` = database name | Database token |
| InfluxDB 3 Core/Enterprise, API tương thích v1 | `outputs.influxdb` | `database` | Token đặt ở `password`; `username` bị bỏ qua |
| InfluxDB Cloud Serverless | `outputs.influxdb_v2` | `organization=""`, `bucket` = tên bucket Cloud | API token |
| InfluxDB Cloud Dedicated | `outputs.influxdb_v2` theo hướng dẫn dịch vụ | `organization=""`, `bucket` = database name | Database token |

Hai ngoại lệ ở InfluxDB 3 cần nhớ:

1. **Compatibility API:** dùng plugin cũ để giữ cấu hình collector đang có, nhưng đặt đúng các giá trị mapping và auth dành riêng cho endpoint tương thích.
2. **Dịch vụ Cloud khác nhau:** Cloud (TSM) vẫn có mô hình organization/bucket của 2.x; Cloud Serverless và Cloud Dedicated dùng engine 3 nhưng tài liệu hướng dẫn Telegraf sử dụng `outputs.influxdb_v2` với organization rỗng. Không sao chép cấu hình Cloud TSM sang hai dịch vụ này.

Tài liệu Telegraf hiện hành ghi `outputs.influxdb_v3` được hỗ trợ cho Core/Enterprise từ 1.38.0; hướng dẫn Cloud Serverless và Cloud Dedicated hiện hướng dẫn plugin v2. Nếu dùng một dịch vụ InfluxDB 3 Cloud mới hoặc dịch vụ do nhà cung cấp quản lý khác, hãy kiểm tra trang cấu hình Telegraf riêng của dịch vụ và endpoint/credential mà tài khoản cung cấp. <sup>[3]–[8]</sup>

## 3. Chuẩn bị trước khi cấu hình output

Trước khi sửa `telegraf.conf`, ghi lại các thông tin sau:

| Thông tin | Ví dụ minh họa | Vì sao cần |
| --- | --- | --- |
| Sản phẩm và phiên bản server | InfluxDB OSS 2.7 hoặc 3 Core | Chọn đúng output/API |
| Phiên bản Telegraf | 1.38.x | Kiểm tra plugin có sẵn |
| URL/port | `http://127.0.0.1:8086` hoặc `https://region.example` | Trỏ tới write endpoint, không phải trang quản trị UI |
| Nơi lưu | Database hoặc bucket | Tránh ghi vào nhầm môi trường |
| Credential | Token hoặc username/password | Đúng loại auth và đúng quyền ghi |
| TLS/proxy | CA, client certificate, proxy nếu có | Kết nối an toàn qua mạng doanh nghiệp |
| Chính sách dữ liệu | Timestamp, tags, field types, retention | Đảm bảo collector ghi đúng ý nghĩa |

**Nguyên tắc quyền tối thiểu:** Telegraf thường chỉ cần quyền **write** vào database/bucket đích. Không dùng operator/admin token cho collector nếu có thể cấp token ghi giới hạn. Không đưa token thật vào Git, file mẫu hoặc log hỗ trợ; sử dụng biến môi trường hoặc secret store của Telegraf.

### Kiểm tra phiên bản Telegraf

```bash
telegraf version
telegraf --usage influxdb
telegraf --usage influxdb_v2
telegraf --usage influxdb_v3
```

`--usage` giúp xem cấu hình plugin mà binary đang cài thực sự biết. Nếu Telegraf quá cũ để nhận `outputs.influxdb_v3`, nâng cấp Telegraf hoặc dùng compatibility API v1/v2 nếu server và chính sách vận hành cho phép. Không đổi tên plugin trong file để “ép” binary cũ hỗ trợ API mới.

## 4. InfluxDB 1.x: dùng `outputs.influxdb`

Plugin `outputs.influxdb` là output truyền thống của Telegraf. Plugin hỗ trợ **HTTP hoặc UDP**; cấu hình HTTP thường phù hợp hơn khi cần response để phát hiện lỗi ghi. UDP chỉ nên dùng khi chấp nhận đặc tính datagram không có xác nhận ghi theo từng request.

### 4.1. Cấu hình HTTP tới InfluxDB OSS 1.x

Giả sử server InfluxDB 1.x đang lắng nghe HTTP tại `127.0.0.1:8086`, database `host_metrics` đã được tạo, và xác thực đang bật:

```toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "host_metrics"
  username = "${INFLUX_USER}"
  password = "${INFLUX_PASSWORD}"
  timeout = "5s"
```

Ý nghĩa các tùy chọn quan trọng:

- `urls`: URL HTTP/UDP của InfluxDB; HTTP mặc định thường dùng cổng 8086.
- `database`: database nhận metrics.
- `username`/`password`: Basic Auth khi server yêu cầu xác thực.
- `retention_policy`: chọn retention policy có sẵn; để rỗng dùng policy mặc định.
- `skip_database_creation`: đặt `true` nếu database đã tồn tại hoặc user không có quyền tạo database.
- `timeout`: thời gian chờ HTTP request.

Nếu server không bật authentication trong môi trường lab, có thể bỏ hai dòng username/password. Trong production, không để InfluxDB 1.x không xác thực trên mạng mà Telegraf có thể truy cập.

### 4.2. Chọn retention policy và database theo tag

Với InfluxDB 1.x, plugin hỗ trợ `retention_policy` hoặc `retention_policy_tag`. Nếu có nhiều database theo site, `database_tag` có thể chọn database từ một tag, còn `exclude_database_tag` quyết định tag định tuyến đó có được giữ trong dữ liệu hay không.

```toml
[[outputs.influxdb]]
  urls = ["https://influx-v1.example.internal:8086"]
  database = "host_metrics"
  retention_policy = "autogen"
  username = "${INFLUX_USER}"
  password = "${INFLUX_PASSWORD}"
  skip_database_creation = true
```

Đặt `skip_database_creation=true` là lựa chọn an toàn khi Telegraf chỉ nên ghi dữ liệu và tài khoản không có quyền quản trị. Database và retention policy cần được provision trước bằng công cụ quản trị riêng. Không dựa vào output plugin để tự tạo tài nguyên trong môi trường đã khóa quyền.

### 4.3. Khi nào dùng UDP?

```toml
[[outputs.influxdb]]
  urls = ["udp://192.0.2.20:8089"]
  database = "host_metrics"
  udp_payload = "512B"
```

UDP không cung cấp xác nhận HTTP cho mỗi batch. Packet có thể bị mất do mạng, kích thước datagram, firewall hoặc buffer socket; plugin không thể biết chính xác server đã nhận và ghi bao nhiêu point. Database cho UDP thường phải được cấu hình ở phía server/receiver. Không chọn UDP chỉ vì muốn giảm latency nếu yêu cầu là phải biết dữ liệu đã được lưu.

**Khuyến nghị:** dùng HTTP cho pipeline cần quan sát response, auth, TLS và retry; chỉ chọn UDP khi đã đo, hiểu giới hạn payload và chấp nhận mất gói. <sup>[1], [9]</sup>

## 5. InfluxDB 2.x và Cloud TSM: dùng `outputs.influxdb_v2`

InfluxDB 2.x tổ chức dữ liệu theo **organization** và **bucket**. Plugin `outputs.influxdb_v2` gửi qua HTTP và xác thực bằng **API token**. Plugin được giới thiệu từ Telegraf 1.8.0.

### 5.1. Cấu hình cho InfluxDB OSS 2.x

Giả sử InfluxDB OSS 2.x chạy tại `http://127.0.0.1:8086`, organization là `ops`, bucket là `host_metrics`:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "ops"
  bucket = "host_metrics"
  timeout = "5s"
```

Không có trường `database` ở plugin này. Nếu điền tên bucket vào `database` hoặc đặt organization trống với InfluxDB 2.x OSS thông thường, request có thể thất bại hoặc trỏ sai nơi. Token phải có quyền **write** trên bucket mục tiêu; token read-only không đủ.

### 5.2. Cấu hình cho InfluxDB Cloud (TSM)

Cloud TSM sử dụng cùng output v2, nhưng URL phải là endpoint vùng do InfluxData cung cấp:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://region-id.aws.cloud2.influxdata.com"]
  token = "${INFLUX_CLOUD_TOKEN}"
  organization = "ops-prod"
  bucket = "host_metrics"
  content_encoding = "gzip"
```

URL ở trên chỉ là ví dụ về hình dạng endpoint; sao chép URL đúng region từ giao diện Cloud. Không dùng `localhost:8086` cho dịch vụ hosted. Dùng HTTPS, token chỉ có quyền ghi bucket cần thiết và bảo vệ secret khỏi log.

### 5.3. Chọn bucket bằng tag

`outputs.influxdb_v2` hỗ trợ `bucket_tag` để định tuyến metric tới bucket theo tag; `exclude_bucket_tag` có thể loại tag điều hướng khỏi dữ liệu được ghi:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "ops"
  bucket = "default_metrics"
  bucket_tag = "target_bucket"
  exclude_bucket_tag = true
```

Nếu metric có tag `target_bucket`, plugin dùng giá trị tag đó để chọn bucket; nếu không có thì dùng `bucket` mặc định. Chỉ dùng định tuyến động khi producer kiểm soát được tập giá trị hợp lệ và token có quyền tương ứng. Tag điều hướng không phải một cách cấp quyền: server vẫn kiểm tra token và quyền bucket.

### 5.4. Các tùy chọn cần chú ý

- `token`: API token; hỗ trợ secret store và biến môi trường.
- `organization`: tên hoặc ID organization theo yêu cầu API.
- `bucket`: tên bucket đích.
- `bucket_tag`/`exclude_bucket_tag`: chọn bucket theo metric tag.
- `content_encoding`: gzip hoặc identity.
- `influx_omit_timestamp`: bỏ timestamp để server gán thời điểm ingest; chỉ bật nếu muốn ngữ nghĩa thời gian nhận và chấp nhận các mẫu gần nhau có thể bị nhập nhằng.
- `http_headers`, proxy, TLS và timeout: dùng khi hạ tầng yêu cầu header/proxy/chứng chỉ riêng.

Đừng bật `influx_omit_timestamp` chỉ để “sửa lỗi timestamp”. Với metrics từ cảm biến, thời điểm đo là một phần dữ liệu; nếu thay bằng thời gian server nhận, biểu đồ trễ mạng sẽ lệch so với thời điểm vật lý. <sup>[2], [6], [10]</sup>

## 6. InfluxDB 3 Core/Enterprise: chọn native output hay compatibility output

InfluxDB 3 có các API ghi native và API tương thích v1/v2. Telegraf có thể ghi qua cả ba, nhưng **native plugin là lựa chọn ưu tiên khi dùng phiên bản Telegraf hỗ trợ**; compatibility plugin phù hợp khi cần duy trì collector cũ hoặc đang nâng cấp theo từng bước.

### 6.1. Native API: `outputs.influxdb_v3` (Telegraf 1.38+)

Plugin `outputs.influxdb_v3` được giới thiệu từ Telegraf 1.38.0 và ghi qua native HTTP API của InfluxDB 3 Core/Enterprise. Ví dụ:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "host_metrics"
  timeout = "5s"
```

Các trường chính:

- `urls`: endpoint HTTP của InfluxDB 3; Core thường dùng cổng 8181 khi chạy local.
- `token`: database token có quyền ghi vào database đích.
- `database`: database nhận metrics; InfluxDB 3 dùng database/table thay cho organization/bucket của 2.x.
- `timeout`: giới hạn thời gian request.

Plugin v3 còn có một số tùy chọn ảnh hưởng trực tiếp tới cách ghi:

| Tùy chọn | Tác dụng | Lưu ý |
| --- | --- | --- |
| `database_tag` | Dùng giá trị metric tag để chọn database thay cho `database` mặc định | Kiểm soát giá trị tag; database đích phải tồn tại/được phép theo cấu hình server |
| `exclude_database_tag` | Không ghi tag điều hướng database vào point | Dùng khi tag chỉ là routing metadata |
| `sync` | Chờ WAL persistence đồng bộ trước khi xác nhận | Mặc định `true`; đặt `false` giảm latency nhưng tăng nguy cơ mất dữ liệu |
| `omit_timestamp` | Bỏ timestamp do Telegraf gửi, để server gán thời điểm ingest | Mặc định `false`; chỉ bật khi muốn dùng thời gian nhận |
| `content_encoding` | Nén request body, mặc định gzip | Có thể chọn none/identity nếu endpoint hoặc proxy không hỗ trợ |
| `tls_ca`, `tls_cert`, `tls_key` | Cấu hình CA và client certificate | Dùng cho HTTPS/mTLS trong mạng riêng |
| `insecure_skip_verify` | Bỏ xác minh chứng chỉ server | Không bật trong production |

**Giữ `sync=true` nếu cần xác nhận sau khi WAL được đồng bộ.** Tùy chọn này ảnh hưởng durability, không phải chỉ là tinh chỉnh tốc độ. Chỉ đặt `sync=false` sau khi đã chấp nhận rõ rủi ro và có cơ chế khôi phục nguồn dữ liệu.

### 6.2. Giữ cấu hình v2 cũ khi ghi vào InfluxDB 3 Core

Nếu đang có Telegraf trước 1.38 hoặc muốn giữ plugin v2 trong giai đoạn migration, InfluxDB 3 Core hỗ trợ write API tương thích v2. Cấu hình phải ánh xạ bucket sang database:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_TOKEN}"
  organization = ""
  bucket = "host_metrics"
```

Trong trường hợp này:

- `organization` phải là chuỗi rỗng `""`.
- `bucket` chứa **tên database InfluxDB 3**.
- `token` là database token của InfluxDB 3, không phải token organization 2.x.
- `urls` trỏ tới endpoint Core/Enterprise 3, thường cổng 8181, không phải 8086 của 2.x OSS.

Một bucket 2.x và một database 3.x là hai khái niệm khác nhau dù compatibility API dùng tham số `bucket`. Đừng đổi tên cấu hình `bucket` thành `database` khi vẫn sử dụng `outputs.influxdb_v2`; plugin chỉ hiểu schema cấu hình của chính nó.

### 6.3. Giữ cấu hình v1 cũ qua API tương thích v1

Nếu collector đang dùng `outputs.influxdb` và chưa thể chuyển sang v3/v2 plugin, có thể dùng compatibility API v1 của InfluxDB 3:

```toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8181"]
  database = "host_metrics"
  skip_database_creation = true
  username = "ignored"
  password = "${INFLUXDB3_TOKEN}"
```

Đây là trường hợp đặc biệt:

- `database` là database name trong InfluxDB 3.
- `skip_database_creation` đặt `true`; tạo database trước bằng API/quản trị v3.
- `password` mang database token.
- `username` bị bỏ qua bởi compatibility API.
- Không gửi lệnh tạo database qua API v1 compatibility; plugin không thể biến compatibility endpoint thành công cụ quản trị database v3.

Không áp dụng quy tắc `username` bị bỏ qua/`password` là token cho InfluxDB 1.x thực. Ở server 1.x, hai trường này có ý nghĩa Basic Auth khi bật xác thực.

### 6.4. Cloud Serverless và Cloud Dedicated dùng cấu hình riêng

Tài liệu Cloud Serverless hướng dẫn Telegraf dùng `outputs.influxdb_v2` với organization rỗng, bucket là tên bucket Cloud và token ghi:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://cloud2.influxdata.com"]
  token = "${INFLUX_CLOUD_TOKEN}"
  organization = ""
  bucket = "metrics"
```

Cloud Dedicated cũng hướng dẫn `outputs.influxdb_v2` và organization rỗng; `bucket` chứa **database name** do dịch vụ cấp:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://cluster-id.a.influxdb.io"]
  token = "${INFLUX_DEDICATED_TOKEN}"
  organization = ""
  bucket = "host_metrics"
```

Các URL chỉ minh họa hình dạng endpoint. Hãy dùng region URL của Cloud Serverless hoặc cluster URL của Cloud Dedicated trong tài khoản. Không lấy URL trang đăng nhập/console làm write endpoint. Tài liệu từng dịch vụ là nguồn xác định plugin được hỗ trợ; không tự suy rằng plugin v3 native của Core/Enterprise cũng là cách cấu hình chính thức cho mọi dịch vụ Cloud. <sup>[3]–[8]</sup>

Lưu ý phiên bản: plugin `outputs.influxdb_v2` được giới thiệu từ Telegraf 1.8.0, nhưng hướng dẫn Cloud Serverless và Cloud Dedicated nêu yêu cầu Telegraf **1.9.2 trở lên**. Khi triển khai hosted service, tuân theo mức tối thiểu của trang sản phẩm, không chỉ dựa vào ngày plugin được giới thiệu.

### 6.5. So sánh ba cách ghi vào InfluxDB 3

| Cách ghi | Telegraf tối thiểu | URL/API | Mapping | Khi nên chọn |
| --- | ---: | --- | --- | --- |
| Native v3 | 1.38.0 | Native `/api/v3/write_lp` | `database` | Collector mới, muốn dùng API native |
| Compatibility v2 | Theo plugin v2 (1.8.0+); dịch vụ Cloud có yêu cầu riêng | `/api/v2/write` | `organization=""`, `bucket=database` trên Core/Dedicated; Serverless dùng bucket | Giữ cấu hình v2/Cloud |
| Compatibility v1 | Theo plugin v1 (0.1.1+) | `/write` | `database`; token ở password trong 3 | Giữ collector v1 cũ trong migration |

Các plugin compatibility giúp **ghi dữ liệu**. Chúng không làm InfluxDB 3 hỗ trợ toàn bộ hành vi query, retention policy, tổ chức hoặc quản trị của thế hệ cũ. Khi có thể, dùng plugin native v3 trên Core/Enterprise và giữ rõ khác biệt Cloud theo tài liệu dịch vụ. <sup>[3], [4], [7], [8]</sup>

## 7. Cấu hình output nâng cao dùng chung

### 7.1. URL dự phòng không phải load balancing

Các plugin InfluxDB nhận danh sách `urls`. Telegraf chọn một URL để ghi trong mỗi chu kỳ; nếu endpoint đó không khả dụng, plugin có thể thử endpoint khác theo cơ chế của phiên bản plugin. Không hiểu danh sách URL là chia đều từng point hoặc một cơ chế replication nhất quán. Nếu nhiều URL trỏ tới các database độc lập, dữ liệu có thể được ghi sang nơi khác nhau tùy lần chọn.

Với một cluster, hãy cung cấp các URL node/endpoint được tài liệu cluster khuyến nghị. Không đặt hai URL của hai môi trường dev/prod trong cùng một danh sách chỉ để “có dự phòng”.

### 7.2. TLS và chứng chỉ

Khi ghi qua HTTPS, kiểm tra:

- URL bắt đầu bằng `https://` và hostname khớp chứng chỉ.
- CA nội bộ được cài hoặc cấu hình đúng qua `tls_ca`.
- Nếu dùng mutual TLS, client certificate và private key khớp nhau.
- Đồng hồ máy collector và server không lệch lớn khiến chứng chỉ bị xem là chưa hiệu lực/hết hạn.
- `insecure_skip_verify` vẫn là `false` trong production.

Nếu gặp lỗi `x509: certificate signed by unknown authority`, bổ sung CA đúng; không tắt xác minh TLS như cách khắc phục lâu dài. Nếu có proxy, kiểm tra proxy URL và quy tắc allowlist cho endpoint database.

### 7.3. Secret và token

Ví dụ dùng environment variable:

```toml
[[outputs.influxdb_v3]]
  urls = ["https://influx.example.internal"]
  token = "${INFLUXDB_TOKEN}"
  database = "host_metrics"
```

Telegraf cũng hỗ trợ secret store cho token/password ở những plugin tương ứng. Chọn một cơ chế quản lý secret phù hợp hệ điều hành/container; giới hạn quyền đọc file cấu hình; không in biến secret ra log hoặc dùng `echo` để kiểm tra giá trị.

### 7.4. Một pipeline có nhiều output

Telegraf cho phép cấu hình nhiều output plugin hoặc nhiều instance cùng plugin. Mỗi output có buffer riêng và nhận metrics vượt qua filter của chính nó. Ví dụ, có thể gửi metrics CPU sang InfluxDB 3 và gửi một nhóm metrics khác sang file:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "host_metrics"
  namedrop = ["debug_*"]

[[outputs.file]]
  files = ["stdout"]
  namepass = ["debug_*"]
```

Filter `namedrop`/`namepass` phải được kiểm tra trên **tên measurement/metric thực tế**. Mỗi output xử lý độc lập; một output lỗi không có nghĩa output khác rollback. Vì vậy, dual-write phục vụ migration không phải giao dịch nguyên tử giữa hai database. Cần theo dõi kết quả từng output và đối soát dữ liệu.

## 8. Kiểm tra cấu hình trước khi chạy service

Telegraf có hai chế độ thử rất dễ nhầm:

| Lệnh | Thực hiện gì? | Có ghi tới InfluxDB không? |
| --- | --- | :---: |
| `telegraf version` | Hiển thị phiên bản binary | Không |
| `telegraf --usage influxdb_v3` | Hiển thị cấu hình plugin v3 mà binary hỗ trợ | Không |
| `telegraf --config telegraf.conf --test` | Chạy input, processor, aggregator một lần và in metrics | **Không** |
| `telegraf --config telegraf.conf --once` | Chạy một lượt pipeline gồm cả output | **Có** |
| `telegraf --config telegraf.conf` | Chạy agent liên tục theo interval | **Có** |

`--test` hữu ích để xác minh input đang thu thập được metrics, nhưng **không kiểm tra kết nối output**. Khi muốn thử ghi thực tế, dùng `--once` với token và database/bucket thử nghiệm. Các service input cần thời gian nhận dữ liệu đẩy vào có thể cần `--test-wait` hoặc một môi trường chạy lâu hơn.

### 8.1. Tạo file cấu hình tối thiểu

Có thể sinh cấu hình chỉ chứa input CPU và output cần thử:

```bash
telegraf --input-filter cpu --output-filter influxdb_v3 config > telegraf.conf
```

Trên Windows PowerShell, dùng executable tương ứng:

```powershell
.\telegraf.exe --input-filter cpu --output-filter influxdb_v3 config |
  Out-File -Encoding utf8 telegraf.conf
```

PowerShell 5 mặc định có thể ghi UTF-16LE nếu không chỉ định encoding; Telegraf cần file TOML UTF-8. Sau khi sinh file, điền URL/token/database đúng sản phẩm đích và bỏ các plugin không cần thiết.

### 8.2. Kiểm tra input rồi kiểm tra output

```bash
# Bước 1: xem metrics mà input tạo ra, chưa ghi ra đích
telegraf --config telegraf.conf --test

# Bước 2: chạy một lượt hoàn chỉnh, bao gồm output
telegraf --config telegraf.conf --once
```

Khi chạy `--once`, xem log để xác nhận output được nạp, kết nối đúng host và request được chấp nhận. Sau đó query đúng database/bucket, measurement/table và khoảng thời gian vừa ghi. Đừng chỉ dựa vào exit code của `--test` để kết luận Telegraf đã ghi thành công.

## 9. Di trú output khi nâng cấp InfluxDB

Khi chuyển từ InfluxDB 1.x/2.x sang InfluxDB 3, nên thay đổi output có kiểm soát. Input và processor có thể giữ nguyên trong giai đoạn đầu để tập trung kiểm tra đường ghi.

### 9.1. Dual-write tới hệ cũ và hệ mới

Ví dụ cùng metrics CPU được gửi tới InfluxDB 2.x cũ và InfluxDB 3 Core mới:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://influx-v2.internal:8086"]
  token = "${INFLUX_V2_TOKEN}"
  organization = "ops"
  bucket = "host_metrics"
  alias = "legacy-v2"

[[outputs.influxdb_v3]]
  urls = ["http://influx-v3.internal:8181"]
  token = "${INFLUX_V3_TOKEN}"
  database = "host_metrics"
  alias = "target-v3"
```

Hai output có buffer riêng và ghi độc lập. Dual-write giúp so sánh dữ liệu song song, nhưng:

- Không có commit nguyên tử giữa hai server; một output có thể ghi thành công trong khi output kia lỗi.
- Không dùng cùng một token nếu hai server có cơ chế quyền khác nhau.
- Giữ timestamp ổn định để đối chiếu cùng một quan sát; không bỏ timestamp ở một phía.
- Theo dõi log, buffer, retry và dropped metrics **riêng cho từng output**.
- Không giả định số point phải giống tuyệt đối nếu có khác biệt về retention, schema, filter hoặc thời điểm bắt đầu dual-write.

### 9.2. Quy trình cutover an toàn

1. **Lập inventory:** ghi lại input, processor, tags/fields, output cũ, database/bucket, token và endpoint.
2. **Tạo đích mới:** chuẩn bị database, token có quyền ghi và endpoint/TLS cho InfluxDB 3.
3. **Thêm output mới ở môi trường canary:** chỉ một nhóm host hoặc một phần metrics.
4. **Đối soát:** so sánh thời gian đầu/cuối, số point theo measurement, tags, giá trị tổng hợp và độ trễ ingest.
5. **Mở rộng dual-write:** theo dõi lỗi riêng từng output và xác nhận backlog được xả hết.
6. **Chuyển reader/dashboard/alert:** cập nhật query phù hợp engine đích, không chỉ đổi URL writer.
7. **Ngừng output cũ:** chỉ sau khi có cửa sổ đối soát đủ dài và quy trình rollback rõ ràng.

Không xóa bucket/database cũ ngay sau khi output mới bắt đầu nhận dữ liệu. Giữ đủ thời gian để phát hiện sự khác biệt về retention, field type, timestamp hoặc tag mapping.

### 9.3. Khi cần giữ cấu hình cũ tạm thời

Nếu Telegraf chưa thể nâng cấp lên 1.38, có thể dùng plugin v2 hoặc v1 compatibility cho InfluxDB 3 Core/Enterprise nếu API tương ứng được bật:

- V2 plugin: `organization=""`, `bucket` bằng database name, token v3.
- V1 plugin: `database`, `skip_database_creation=true`, `password` là token v3; username không có tác dụng.

Đây là **cầu nối migration**, không phải lý do để giữ vĩnh viễn cấu hình cũ nếu native plugin có sẵn và được khuyến nghị. Sau khi nâng Telegraf, kiểm tra plugin v3 bằng `--usage influxdb_v3` rồi chuyển thử từng nhóm collector.

## 10. Chẩn đoán lỗi output theo triệu chứng

| Triệu chứng | Nguyên nhân có khả năng | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `undefined plugin: influxdb_v3` hoặc plugin không tồn tại | Telegraf cũ hơn 1.38 hoặc binary build không có plugin | Kiểm `telegraf version`/`--usage`; nâng cấp hoặc dùng compatibility API được hỗ trợ |
| Connection refused tới 8086/8181 | Sai port, service chưa chạy hoặc container network sai | Xác minh endpoint theo sản phẩm; Core thường 8181, OSS 1.x/2.x thường 8086 |
| HTTP 401 | Token/password sai hoặc không được server nhận | Tạo/cấp credential đúng loại, kiểm biến môi trường và endpoint |
| HTTP 403 | Credential hợp lệ nhưng thiếu quyền ghi | Cấp quyền write đúng database/bucket; không thay bằng admin token vô hạn |
| Database/bucket không tồn tại | Mapping nơi lưu sai hoặc chưa provision | V1/3: kiểm database; v2/Cloud TSM: kiểm organization và bucket |
| InfluxDB 3 compatibility v2 báo lỗi org | Đang gửi organization 2.x thật tới Core compatibility API | Đặt `organization=""`, `bucket` bằng database name |
| InfluxDB 3 compatibility v1 lỗi tạo database | Plugin cố tạo tài nguyên qua endpoint v1 | Đặt `skip_database_creation=true` và tạo database bằng công cụ v3 |
| Dữ liệu vào sai nơi | Sai URL, database/bucket, `database_tag`/`bucket_tag` | Kiểm giá trị tag routing và mặc định fallback |
| Output không báo lỗi nhưng query trống | Query nhầm engine, measurement, time range hoặc retention | Query đúng đích và mốc thời gian; kiểm write log và database |
| Lỗi chứng chỉ TLS | Thiếu CA, hostname không khớp hoặc certificate hết hạn | Cấu hình CA/client cert và hostname; không tắt xác minh trong production |
| Một output nhận dữ liệu, output kia không | Dual-write độc lập, token/endpoint/filter khác nhau | Kiểm từng output alias, buffer, logs và filters |

### Phân biệt lỗi cấu hình và lỗi nguồn

Nếu `--test` không tạo ra metrics, tập trung kiểm input, quyền hệ điều hành, plugin và dữ liệu nguồn. Nếu `--test` có metrics nhưng `--once` thất bại, tập trung kiểm output, URL, token, database/bucket, TLS và HTTP response. Nếu `--once` ghi thành công nhưng dashboard trống, kiểm query engine, retention, timestamp và schema ở phía đọc.

## 11. Bài tập chọn output theo tình huống

### Tình huống A — InfluxDB OSS 1.8, Telegraf cũ

Một máy chủ InfluxDB 1.8 dùng database `server_metrics`, bật Basic Auth. Telegraf cần gửi CPU metrics qua HTTP.

**Chọn:** `outputs.influxdb`. Cấu hình `urls` trỏ tới cổng 8086, `database` là `server_metrics`, `username`/`password` là credential của user được cấp quyền ghi. Không dùng `organization`/`bucket` vì đó là cấu hình v2.

### Tình huống B — InfluxDB OSS 2.7

Server 2.7 có organization `platform`, bucket `infra` và API token chỉ có quyền ghi bucket.

**Chọn:** `outputs.influxdb_v2` với `organization="platform"`, `bucket="infra"` và token. Không dùng `outputs.influxdb_v3` chỉ vì binary Telegraf đủ mới; plugin native v3 dành cho server InfluxDB 3.

### Tình huống C — InfluxDB 3 Core, Telegraf 1.38

Server Core chạy cổng 8181, database `infra` đã tạo và có database token.

**Chọn ưu tiên:** `outputs.influxdb_v3` với `database="infra"`. Đây là native write API. Nếu cần giữ cấu hình v2 cũ, có thể dùng `outputs.influxdb_v2` nhưng phải đặt organization rỗng và bucket bằng database name.

### Tình huống D — InfluxDB 3 Core, Telegraf 1.34

Collector chưa thể nâng cấp trong cửa sổ thay đổi này nhưng cần tiếp tục ghi vào Core.

**Chọn tạm:** `outputs.influxdb_v2` qua API tương thích v2, với `organization=""`, `bucket` bằng database name và token Core. Lập kế hoạch nâng cấp Telegraf để chuyển sang native v3 sau khi kiểm thử.

### Tình huống E — InfluxDB Cloud Serverless

Tài khoản Cloud Serverless có bucket `sensors` và API token write. Một cấu hình cũ có `organization="my-org"`.

**Chọn:** `outputs.influxdb_v2` theo hướng dẫn Cloud Serverless; dùng regional URL, `organization=""`, `bucket="sensors"` và token write. Cấu hình org 2.x thông thường không áp dụng cho API tương thích của dịch vụ này.

### Tình huống F — InfluxDB 3 Cloud Dedicated

Telegraf cần ghi vào database `production` của cluster Dedicated.

**Chọn:** theo hướng dẫn Cloud Dedicated dùng `outputs.influxdb_v2`, URL cluster, `organization=""`, `bucket="production"` và database token. Không giả định `localhost:8181` hay URL Admin UI là write endpoint.

### Câu hỏi tự kiểm tra

**Câu 1.** Plugin nào được giới thiệu từ Telegraf 1.38.0 để ghi native vào InfluxDB 3 Core/Enterprise?  
**Đáp án:** `outputs.influxdb_v3`.

**Câu 2.** Trong cấu hình `outputs.influxdb_v2` cho InfluxDB OSS 2.x, `organization` và `bucket` có thể bỏ trống không?  
**Đáp án:** Không. Cần organization và bucket đích hợp lệ, token có quyền ghi bucket.

**Câu 3.** Khi dùng `outputs.influxdb_v2` để ghi vào InfluxDB 3 Core qua compatibility API, phải đặt organization thế nào?  
**Đáp án:** Chuỗi rỗng `""`; `bucket` mang database name của Core.

**Câu 4.** Khi dùng `outputs.influxdb` để ghi vào InfluxDB 3 Core qua API tương thích v1, credential nằm ở đâu?  
**Đáp án:** Token được truyền qua `password`; `username` bị bỏ qua. Database phải được tạo trước và đặt `skip_database_creation=true`.

**Câu 5.** `telegraf --test` có xác nhận request tới InfluxDB đã thành công không?  
**Đáp án:** Không. `--test` chạy input/processor/aggregator nhưng không chạy output. Dùng `--once` để chạy một lượt gồm output.

**Câu 6.** Có thể dùng `outputs.influxdb_v3` cho mọi sản phẩm Cloud InfluxDB 3 không?  
**Đáp án:** Không được giả định như vậy. Kiểm tra tài liệu đúng dịch vụ; Cloud Serverless và Cloud Dedicated hiện hướng dẫn dùng plugin v2 compatibility.

**Câu 7.** Hai output được cấu hình dual-write. Nếu output cũ ghi thành công nhưng output mới lỗi, Telegraf có rollback output cũ không?  
**Đáp án:** Không. Output có buffer và trạng thái riêng; cần giám sát, retry và đối soát độc lập.

## 12. Checklist trước khi triển khai collector

- [ ] Đã xác định đúng sản phẩm: InfluxDB 1.x, 2.x, Cloud TSM, 3 Core/Enterprise, Cloud Serverless hay Cloud Dedicated.
- [ ] Đã kiểm tra phiên bản Telegraf và sự hiện diện của plugin bằng `telegraf version`/`telegraf --usage`.
- [ ] Đã chọn output phù hợp với API ghi được hỗ trợ; không chỉ dựa vào tên server.
- [ ] URL trỏ tới write endpoint và đúng port/region/cluster, không phải trang quản trị UI.
- [ ] Mapping database, organization, bucket và retention policy đúng với phiên bản/dịch vụ.
- [ ] Token/password có quyền write tối thiểu và được lưu bằng secret store hoặc environment variable.
- [ ] TLS CA, hostname và client certificate được kiểm tra; không tắt xác minh chứng chỉ trong production.
- [ ] Input tạo ra metrics đúng khi chạy `--test`; output được xác nhận bằng `--once` và query ở đích.
- [ ] Đã xem log, HTTP response, buffer và dropped/rejected metrics.
- [ ] Nếu dual-write, đã đối soát hai đích và có kế hoạch rollback trước khi ngừng output cũ.

## 13. Ghi nhớ

1. **InfluxDB 1.x:** dùng `outputs.influxdb`, cấu hình database và Basic Auth khi cần; HTTP phù hợp hơn UDP nếu cần xác nhận ghi.
2. **InfluxDB 2.x/Cloud TSM:** dùng `outputs.influxdb_v2`, organization thật, bucket và API token.
3. **InfluxDB 3 Core/Enterprise:** Telegraf 1.38+ dùng `outputs.influxdb_v3` native; plugin v1/v2 vẫn có thể dùng qua compatibility API với mapping/auth riêng.
4. **Cloud Serverless/Dedicated:** theo tài liệu dịch vụ; hướng dẫn Telegraf hiện dùng `outputs.influxdb_v2` với organization rỗng và bucket ánh xạ tới bucket/database của dịch vụ.
5. **Kiểm thử đúng tầng:** `--test` xác minh dữ liệu input; `--once` xác minh cả output; query đích xác nhận point thực sự xuất hiện.
6. **Di trú có đối soát:** dual-write không nguyên tử; theo dõi từng output, giữ timestamp ổn định và chỉ cutover sau khi kiểm chứng.

### Tài liệu tham khảo chính thức

1. [Telegraf — InfluxDB v1.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb/): URL HTTP/UDP, database, retention policy, Basic Auth và database tag.
2. [Telegraf — InfluxDB v2.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/): token, organization, bucket, bucket tag và HTTP options.
3. [Telegraf — InfluxDB v3.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/): plugin từ 1.38.0, native API, database, sync, TLS và encoding.
4. [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): lựa chọn native v3 hoặc compatibility v1/v2.
5. [InfluxDB 3 Core — Use Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/): yêu cầu phiên bản và ví dụ kết nối.
6. [InfluxDB Cloud (TSM) — Use Telegraf](https://docs.influxdata.com/influxdb/cloud/write-data/no-code/use-telegraf/): output v2 cho Cloud TSM.
7. [InfluxDB Cloud Serverless — Configure Telegraf](https://docs.influxdata.com/influxdb3/cloud-serverless/write-data/use-telegraf/configure/): URL vùng, token, organization rỗng và bucket.
8. [InfluxDB Cloud Dedicated — Configure Telegraf](https://docs.influxdata.com/influxdb3/cloud-dedicated/write-data/use-telegraf/configure/): output v2, cluster URL, organization rỗng và database.
9. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): nhiều output, filters, buffer và hành vi khi write lỗi.
10. [Telegraf — Commands and flags](https://docs.influxdata.com/telegraf/v1/commands/): `--test`, `--once`, input/output filters.
11. [Telegraf — Troubleshoot](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): kiểm tra input, output, logs và lỗi kết nối.

**Kết luận:** Chọn output Telegraf dựa trên **API ghi thực tế của sản phẩm đích**. Tên plugin chỉ là điểm bắt đầu; cấu hình URL, nơi lưu, token và compatibility mapping mới quyết định metrics có tới đúng database/bucket hay không. Khi đã chọn đúng plugin, xác minh bằng một lượt ghi thực tế và query ở đích trước khi triển khai rộng.
