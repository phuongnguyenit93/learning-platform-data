# Ma trận ngôn ngữ truy vấn, API và công cụ theo từng sản phẩm

> **Chương:** Các thế hệ InfluxDB  
> **Đề bài:** Ma trận ngôn ngữ truy vấn, API và công cụ theo từng sản phẩm  
> **Đối tượng:** Người triển khai cơ sở dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài học phân biệt các sản phẩm InfluxDB 1, 2, 3 ở góc độ truy vấn, ghi dữ liệu, CLI, SDK, Telegraf và dashboard. Các bảng dựa trên tài liệu InfluxData được đối chiếu tháng 12/2026; khi áp dụng cần xác nhận phiên bản và edition đang chạy.

## 1. Tại sao cùng là “InfluxDB” mà query không chạy?

Một đội ngũ có ba hệ thống:

- **InfluxDB OSS 2.x** lưu CPU, RAM và mức sử dụng đĩa, trước đây dùng Flux.
- **InfluxDB Cloud Serverless** nhận nhiệt độ từ cảm biến IoT.
- **InfluxDB 3 Core** dùng để phát triển ứng dụng metrics.

Tất cả đều có thể nhận *line protocol*, chẳng hạn:

```text
sensor,site=factory_a,device_id=s01 temperature_c=29.5,humidity_pct=61.0
```

Nhưng cùng một câu Flux như `from(bucket: "sensors") |> range(start: -1h)` sẽ hoạt động ở OSS 2.x, còn ở 3 Core thì **không hỗ trợ**. Cloud Serverless nhận dữ liệu qua `/api/v2/write` nhưng **không** hỗ trợ truy vấn qua `/api/v2/query`. Ngược lại, Core hỗ trợ SQL qua `/api/v3/query_sql`, trong khi Cloud Serverless chủ yếu dùng **Flight+gRPC** để chạy SQL.

Vì vậy, trước khi tích hợp hãy xác nhận bốn trục **độc lập**:

| Trục | Ví dụ | Điều quyết định |
| --- | --- | --- |
| **Thế hệ engine** | TSM ở InfluxDB 1/2; engine 3 dựa trên Arrow/DataFusion và lưu trữ cột | Mô hình dữ liệu, khả năng truy vấn |
| **Tên sản phẩm/edition** | 3 Core, 3 Enterprise, 3 Cloud, Cloud Serverless, Cloud Dedicated, Clustered | API nào tồn tại, cách quản trị |
| **Ngôn ngữ query** | InfluxQL, Flux, SQL | Cú pháp và cách xử lý dữ liệu |
| **Giao thức và công cụ** | `/write`, `/api/v2/write`, `/api/v3/write_lp`, HTTP query, Flight, CLI | Cách client kết nối và parse kết quả |

**Mục tiêu học tập:** Sau bài này bạn có thể chọn đúng ngôn ngữ đọc dữ liệu, endpoint ghi/đọc, token và công cụ; lập bảng cấu hình cho pipeline Telegraf → InfluxDB → dashboard/cảnh báo; và nhận diện lỗi khi chuyển đổi thế hệ.

## 2. Ma trận sản phẩm và ngôn ngữ truy vấn

### 2.1. Ma trận toàn cảnh

| Sản phẩm | Engine / cách triển khai | Container dữ liệu | Ngôn ngữ truy vấn |
| --- | --- | --- | --- |
| **InfluxDB 1 OSS** | TSM, tự quản lý | `database → retention policy → measurement` | **InfluxQL**, Flux **tùy chọn từ 1.8 khi được bật** |
| **InfluxDB 1 Enterprise** | TSM, cụm thương mại | `database → retention policy → measurement` | **InfluxQL**, Flux tùy chọn từ 1.8 khi bật |
| **InfluxDB 1 Cloud** | Managed theo thế hệ 1 | `database → retention policy → measurement` | InfluxQL, Flux tùy tính năng của dịch vụ |
| **InfluxDB OSS 2.x** | TSM, tự quản lý | `organization → bucket → measurement` | **Flux**; **InfluxQL** qua ánh xạ DBRP |
| **InfluxDB Cloud (TSM)** | TSM, managed theo thế hệ 2 | `organization → bucket → measurement` | **Flux**, **InfluxQL** qua DBRP |
| **InfluxDB 3 Core** | Engine 3, miễn phí, một node | `database → table` | **SQL**, **InfluxQL**; **không Flux** |
| **InfluxDB 3 Enterprise** | Engine 3, tự quản lý, hỗ trợ HA | `database → table` | **SQL**, **InfluxQL**; **không Flux** |
| **InfluxDB 3 Cloud** | Managed InfluxDB 3 Enterprise, single tenant | `database → table` | **SQL**, **InfluxQL**; **không Flux** |
| **InfluxDB Cloud Serverless** | Engine 3, managed multi-tenant | Bucket ở giao diện/API, table trong engine | **SQL**, **InfluxQL**; Flux **không được hỗ trợ chính thức** |
| **InfluxDB Cloud Dedicated** | Engine 3, managed single tenant | `database → table` | **SQL**, **InfluxQL**; **không Flux** |
| **InfluxDB Clustered** | Engine 3, cluster Kubernetes tự quản lý | `database → table` | **SQL**, **InfluxQL**; **không Flux** |

**Đừng dùng “Cloud” như một tên sản phẩm đầy đủ.** `InfluxDB Cloud (TSM)` thuộc thế hệ 2; `Cloud Serverless`, `Cloud Dedicated` và `InfluxDB 3 Cloud` đều dùng engine 3 nhưng **bề mặt API không giống nhau**. InfluxDB 3 Cloud là dịch vụ managed của Enterprise; đây không phải tên mới của Cloud Serverless.

**Flux hiện ở chế độ bảo trì:** InfluxData tiếp tục hỗ trợ các workload Flux hiện có của thế hệ 1/2, nhưng không đưa Flux vào engine 3. Nếu có query Flux khi chuyển sang 3, cần đổi thành SQL/InfluxQL hoặc giữ hệ cũ trong giai đoạn chuyển đổi. Không nên suy từ chữ “InfluxDB” mà tự chọn Flux.

### 2.2. Ba kiểu mô hình dữ liệu cần phân biệt

**InfluxDB 1.x** đặt dữ liệu trong `database` và `retention policy`. Đo CPU có thể nằm ở `metrics.autogen.cpu`. Cú pháp InfluxQL sử dụng measurement, tags, fields và `time`.

**InfluxDB 2.x** tổ chức bằng `organization` và `bucket`; bucket kết hợp container và retention. Flux định danh measurement qua `_measurement`, field qua `_field` và giá trị trường qua `_value`. Nếu muốn truy vấn bằng InfluxQL tương thích v1, phải **ánh xạ DBRP** (database + retention policy) sang bucket. DBRP mapping là ánh xạ tên, không tự chuyển hay nhân bản dữ liệu.

**InfluxDB 3.x** sử dụng database/table trong SQL/InfluxQL. Khi dùng API ghi v2-compatible của **3 Core/Enterprise/Dedicated/Clustered**, tham số tên `bucket` có thể chỉ **database 3** chứ không phải bucket thế hệ 2. Cloud Serverless là trường hợp khác: giao diện sản phẩm vẫn quản lý **bucket**. Vì vậy cùng từ `bucket` ở URL không đảm bảo cùng mô hình lưu trữ.

### 2.3. Hình cây quyết định truy vấn

```mermaid
flowchart TD
    A["Biết tên sản phẩm & edition?"] -->|Chưa| B["Xác minh host, edition, version, tài liệu"]
    B --> A
    A -->|Rồi| C{"Thế hệ nào?"}
    C -->|1| D["InfluxQL; Flux 1.8+ nếu bật"]
    C -->|2| E["Flux; InfluxQL qua DBRP"]
    C -->|3| F{"Nhóm sản phẩm 3?"}
    F -->|Core / Enterprise / 3 Cloud| G["SQL/InfluxQL qua HTTP v3 hoặc Flight"]
    F -->|Serverless / Dedicated / Clustered| H["SQL/InfluxQL qua Flight; InfluxQL qua /query"]
```

**Giới hạn edition:** InfluxDB 3 **Core** giới hạn khoảng thời gian **một truy vấn** ở mức xấp xỉ **72 giờ**, kể cả khi truy vấn dữ liệu lịch sử. Đây không phải retention 72 giờ; dữ liệu không tự biến mất chỉ vì một truy vấn bị giới hạn. InfluxDB 3 **Enterprise** hướng tới truy vấn lịch sử dài, HA và workload sản xuất. Việc cùng hỗ trợ SQL không khiến hai edition tương đương về giới hạn vận hành.

---

## 3. Ma trận API ghi dữ liệu

Line protocol vẫn là định dạng ghi phổ biến:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [timestamp]
```

Ví dụ:

```text
sensor,site=factory_a,device_id=s01 temperature_c=29.5,status="ok" 1704067200
```

Đây là điểm của measurement/table `sensor`, có hai tags và hai fields. Timestamp `1704067200` là **Unix seconds**; muốn ghi đúng giờ phải khai báo precision tương ứng cho API. Số này tương đương `2024-01-01T00:00:00Z`. Trong các bài thực hành cần xem điểm mới ngay, có thể bỏ timestamp để server gắn thời điểm ghi.

### 3.1. Endpoint ghi theo sản phẩm

| Sản phẩm | Endpoint ghi chính / được khuyên dùng | Tham số đích | Endpoint tương thích |
| --- | --- | --- | --- |
| InfluxDB 1 OSS/Enterprise | `POST /write` | `db=DB`; tùy chọn `rp=RP` | Native v1 |
| InfluxDB 1 Cloud | `POST /write` theo hỗ trợ của dịch vụ | `db=DB` | Kiểm tra cấu hình Cloud 1 cụ thể |
| InfluxDB OSS 2.x | `POST /api/v2/write` | `org=ORG&bucket=BUCKET` | V1 `/write` khi cấu hình tương thích |
| InfluxDB Cloud (TSM) | `POST /api/v2/write` | `org=ORG&bucket=BUCKET` | V1 `/write` qua tương thích |
| InfluxDB 3 Core | **`POST /api/v3/write_lp`** | `db=DATABASE` | `/api/v2/write`, `/write` |
| InfluxDB 3 Enterprise | **`POST /api/v3/write_lp`** | `db=DATABASE` | `/api/v2/write`, `/write` |
| InfluxDB 3 Cloud | **`POST /api/v3/write_lp`** | `db=DATABASE` | V1/V2 API tương thích |
| InfluxDB Cloud Serverless | **`POST /api/v2/write`** | `bucket=BUCKET` | `/write`; **không native v3** |
| InfluxDB Cloud Dedicated | **`POST /api/v2/write`** | `bucket=DATABASE` | `/write`; **không native v3** |
| InfluxDB Clustered | **`POST /api/v2/write`** | `bucket=DATABASE` | `/write`; **không native v3** |

*Chú thích:* “API tương thích v2” chỉ có nghĩa endpoint nhận giao thức ghi giống v2. **Không được suy** server hỗ trợ Flux, API `/api/v2/query`, CLI 2.x hay bucket theo kiểu OSS 2.x.

### 3.2. Precision cho từng giao thức

| Giao thức write | Truyền timestamp giây | Mặc định nếu bỏ precision | Lưu ý |
| --- | --- | --- | --- |
| V1 `/write` | `precision=s` | Nanosecond | Một số precision phút/giờ tùy API v1 |
| V2 `/api/v2/write` | `precision=s` | Nanosecond ở các API compatibility Core/Enterprise | Nên truyền rõ thay vì dựa vào mặc định của mọi sản phẩm |
| Native v3 `/api/v3/write_lp` | `precision=second` | `auto`, đoán theo độ lớn | Native v3 hỗ trợ chọn `second`, `millisecond`, `microsecond`, `nanosecond` |

**Lỗi phổ biến:** gửi epoch seconds `1704067200` nhưng không khai báo precision với API v2. Server có thể hiểu đây là **nanoseconds**, khiến timestamp rơi về gần năm 1970. Query `WHERE time >= now() - INTERVAL '1 hour'` sẽ rỗng dù HTTP write trả 204. Khi chuyển từ v2 sang v3 native, nhớ đổi **`precision=s` thành `precision=second`** nếu khai báo trong URL.

### 3.3. Ví dụ gọi HTTP ghi theo đúng thế hệ

Các ví dụ sau giả định database/bucket đã được tạo và dùng **bash/zsh**. Thay token/host bằng giá trị từ môi trường thật; không commit token vào repository.

**InfluxDB 1 OSS — API v1, database `factory`:**

```bash
curl --request POST \
  'http://localhost:8086/write?db=factory' \
  --data-binary 'sensor,site=factory_a temperature_c=29.5'
```

Với server đã bật authentication, bổ sung credential đúng chính sách 1.x; ví dụ ngắn này giả định môi trường local chưa bật auth. Không có `bucket` hay `org`.

**InfluxDB 2 OSS — API v2, bucket `factory_raw`:**

```bash
export INFLUX_TOKEN="YOUR_WRITE_TOKEN"
curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=factory_raw' \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor,site=factory_a temperature_c=29.5'
```

**InfluxDB 3 Core — native v3, database `factory`:**

```bash
export INFLUXDB3_AUTH_TOKEN="YOUR_DATABASE_OR_ADMIN_TOKEN"
curl --request POST \
  'http://localhost:8181/api/v3/write_lp?db=factory' \
  --header "Authorization: Bearer ${INFLUXDB3_AUTH_TOKEN}" \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor,site=factory_a temperature_c=29.5'
```

3 Enterprise và 3 Cloud cũng có native v3, nhưng dùng hostname, TLS và token thích hợp với bản triển khai thay cho `localhost`.

**Cloud Serverless — API v2-compatible, bucket `factory_raw`:**

```bash
export INFLUX_TOKEN="YOUR_WRITE_TOKEN"
curl --request POST \
  'https://YOUR_REGION_HOST/api/v2/write?bucket=factory_raw' \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor,site=factory_a temperature_c=29.5'
```

**Cloud Dedicated/Clustered:** thay bằng host cluster và `bucket=DATABASE_NAME`. Tham số `org` trong các API v2-compatible này không được dùng để xác định database (nếu truyền, không để giá trị rỗng); tên database nằm ở **`bucket`**. Không tự đổi endpoint thành v3.

**Kết quả write:** API line protocol thường trả `204 No Content` khi ghi thành công. Đọc thông báo lỗi thay vì chỉ dựa vào mã 2xx: native v3 có tùy chọn `accept_partial=true` cho phép chấp nhận một phần batch. Mã `400` có thể là line protocol/precision, `401/403` là authentication/authorization, `413` là payload quá lớn, `422` có thể liên quan schema limits tùy sản phẩm.

---

## 4. Ma trận API đọc: Một lỗi phổ biến của người đã biết v2

### 4.1. Endpoint query

| Sản phẩm | Ngôn ngữ | API / giao thức truy vấn đúng |
| --- | --- | --- |
| InfluxDB 1 OSS/Enterprise | InfluxQL | **`/query`** (HTTP GET/POST tùy câu lệnh) |
| InfluxDB 1 có Flux đã bật | Flux | Cơ chế Flux của 1.x được bật/cấu hình riêng |
| InfluxDB OSS 2.x | Flux | **`POST /api/v2/query`** |
| InfluxDB Cloud (TSM) | Flux | **`POST /api/v2/query`** |
| 2 OSS / Cloud (TSM) | InfluxQL | **`/query`** qua DBRP mapping |
| InfluxDB 3 Core | SQL | **`/api/v3/query_sql`** hoặc **Flight+gRPC** |
| InfluxDB 3 Core | InfluxQL | **`/api/v3/query_influxql`**, **`/query`**, Flight |
| InfluxDB 3 Enterprise / 3 Cloud | SQL/InfluxQL | Native HTTP v3 query hoặc Flight; `/query` cho InfluxQL |
| Cloud Serverless | SQL/InfluxQL | **Flight+gRPC** (SQL và InfluxQL); **`/query`** (InfluxQL) |
| Cloud Dedicated | SQL/InfluxQL | **Flight+gRPC** (SQL và InfluxQL); **`/query`** (InfluxQL) |
| Clustered | SQL/InfluxQL | **Flight+gRPC** (SQL và InfluxQL); **`/query`** (InfluxQL) |

**Cảnh báo quan trọng:** Đối với **Cloud Serverless, Cloud Dedicated và Clustered**, **`/api/v2/query` không hỗ trợ** SQL/Flux của engine 3. Trường hợp “`POST /api/v2/write` trả 204 nhưng `POST /api/v2/query` trả 404” là một cấu hình query **sai giao thức**, không phải bằng chứng rằng write thất bại.

**Định dạng kết quả cũng khác nhau:** API InfluxQL v1 `/query` trả JSON theo cấu trúc `results/series`; API Flux v2 có thể trả annotated CSV; native v3 HTTP hỗ trợ JSON/CSV/JSONL/Parquet tùy tham số; Flight+gRPC trao đổi dữ liệu qua Apache Arrow. Client đọc phải biết định dạng và schema kết quả.

### 4.2. Một nghiệp vụ, ba câu query

Bài toán: trung bình nhiệt độ theo **cửa sổ 5 phút** cho khu vực `factory_a` trong giờ qua. Giả sử có measurement/table `sensor`, tag `site` và field `temperature_c`.

**InfluxQL — InfluxDB 1.x, 2.x có DBRP, và sản phẩm 3.x hỗ trợ InfluxQL:**

```sql
SELECT MEAN("temperature_c") AS "avg_temperature"
FROM "sensor"
WHERE "site" = 'factory_a'
  AND time >= now() - 1h
GROUP BY time(5m)
```

Đây là **InfluxQL**, không phải SQL chuẩn. Đặc biệt, InfluxQL hỗ trợ trong 3.x là **ngôn ngữ truy vấn**; không suy rằng mọi lệnh quản trị cũ như `CREATE RETENTION POLICY` cũng tương thích với mọi bản 3.

**Flux — InfluxDB 2 OSS/Cloud (TSM):**

```flux
from(bucket: "factory_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor" and
    r._field == "temperature_c" and
    r.site == "factory_a"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "average_5m")
```

Flux dùng `_measurement`, `_field`, `_value` và `_time`; đây là cột của bảng kết quả Flux. Không dùng cú pháp `|>` trong SQL v3.

**SQL — engine InfluxDB 3 (chạy qua đường SQL phù hợp với từng sản phẩm):**

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature,
  MAX(temperature_c) AS peak_temperature,
  COUNT(*) AS samples
FROM sensor
WHERE site = 'factory_a'
  AND time >= now() - INTERVAL '1 hour'
GROUP BY 1, site
ORDER BY window_start;
```

`DATE_BIN` nhóm timestamp thành cửa sổ, `AVG`/`MAX`/`COUNT` cho thống kê nhiệt độ và số mẫu. Trong SQL v3, các field của table nằm ở cột `temperature_c` thay vì sử dụng `_field` và `_value`. Khi so sánh kết quả với Flux, lưu ý `aggregateWindow` có thể gắn thời điểm **cuối** cửa sổ, còn `DATE_BIN` trả **đầu** cửa sổ.

### 4.3. Ví dụ gọi API query

**InfluxDB 1 OSS — HTTP InfluxQL v1:**

```bash
curl --get 'http://localhost:8086/query' \
  --data-urlencode 'db=factory' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "sensor" WHERE time >= now() - 1h'
```

Nếu dùng **InfluxDB 2 OSS** với URL `/query`, bổ sung token thích hợp và xác nhận DBRP mapping.

**InfluxDB 2 OSS — HTTP Flux v2:**

```bash
export INFLUX_TOKEN="YOUR_READ_TOKEN"
curl --request POST \
  'http://localhost:8086/api/v2/query?org=factory' \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary 'from(bucket: "factory_raw") |> range(start: -1h) |> limit(n: 5)'
```

**InfluxDB 3 Core — HTTP SQL v3:**

```bash
export INFLUXDB3_AUTH_TOKEN="YOUR_READ_TOKEN"
curl --get 'http://localhost:8181/api/v3/query_sql' \
  --header "Authorization: Bearer ${INFLUXDB3_AUTH_TOKEN}" \
  --data-urlencode 'db=factory' \
  --data-urlencode "q=SELECT time, site, temperature_c FROM sensor WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 10"
```

Với **Cloud Serverless/Dedicated/Clustered**, dùng **Flight+gRPC** qua SDK/driver/CLI tương thích để chạy SQL. Nếu chỉ có HTTP tương thích v1, dùng **`/query` và InfluxQL**. Không lấy ví dụ `/api/v3/query_sql` của Core rồi chỉ thay hostname thành host Serverless.

---

## 5. Ma trận công cụ CLI và UI

### 5.1. Bốn chương trình dễ bị gọi chung là “influx CLI”

| Công cụ | Bản sử dụng phổ biến | Chức năng | Điều cần nhớ |
| --- | --- | --- | --- |
| **`influx` shell 1.x** | InfluxDB 1 OSS/Enterprise | InfluxQL, DB/RP, nhập điểm | `influx -execute 'SHOW DATABASES'` |
| **`influx` CLI 2.x** | 2 OSS, Cloud (TSM) | Bucket, token, Flux query; `influx v1 shell` cho InfluxQL | `influx query ...` gửi Flux |
| **`influx` CLI, phần hỗ trợ của Cloud Serverless** | Cloud Serverless | Quản trị bucket/token, ghi | **Không** dùng `influx query` để chạy SQL |
| **`influxdb3`** | 3 Core, 3 Enterprise, 3 Cloud | `write`, `query`, `create database`, quản trị tùy quyền | Native CLI v3; không đồng nghĩa với `influx3` |
| **`influxctl`** | Cloud Dedicated, Clustered | Quản trị cluster, DB, token; thao tác được sản phẩm hỗ trợ | Không có cho Cloud Serverless |
| **`influx3` data CLI** | Cloud Serverless, Dedicated, Clustered | CLI cộng đồng: ghi qua HTTP, query qua Flight | Khác binary `influxdb3` |

Với **Cloud Dedicated/Clustered**, tài liệu chính thức khuyên **không dùng `influx` CLI 2.x** dù một số lệnh có thể chạy tình cờ. Với **InfluxDB 3 Cloud**, dùng `influxdb3` và chỉ các subcommand được dịch vụ managed hỗ trợ; không chạy `influxdb3 serve` trên máy cá nhân để thay server Cloud.

### 5.2. SDK, dashboard và collector theo sản phẩm

| Sản phẩm | Client / protocol đọc | Giao diện thích hợp | Telegraf output để ghi |
| --- | --- | --- | --- |
| 1 OSS/Enterprise | V1 client, InfluxQL HTTP | Chronograf, Grafana | **`outputs.influxdb`** |
| 2 OSS | V2 client + Flux HTTP, InfluxQL v1 compatibility | InfluxDB 2 UI, Grafana | **`outputs.influxdb_v2`** |
| Cloud (TSM) | V2 client + Flux HTTP, InfluxQL v1 compatibility | Cloud UI, Grafana | **`outputs.influxdb_v2`** |
| 3 Core | V3 client, Flight, HTTP v3 | **InfluxDB 3 Explorer**, Grafana | **`outputs.influxdb_v3`** |
| 3 Enterprise | V3 client, Flight, HTTP v3 | **InfluxDB 3 Explorer**, Grafana | **`outputs.influxdb_v3`** |
| 3 Cloud | V3 client, Flight, HTTP v3 | Managed UI | Native v3-compatible output |
| Cloud Serverless | V3 client/Flight; InfluxQL v1 HTTP | Cloud UI, Grafana Flight SQL | **`outputs.influxdb_v2`** |
| Cloud Dedicated | V3 client/Flight; InfluxQL v1 HTTP | Grafana Flight SQL, BI tools | **`outputs.influxdb_v2`** |
| Clustered | V3 client/Flight; InfluxQL v1 HTTP | Grafana Flight SQL, BI tools | **`outputs.influxdb_v2`** |

*Ghi chú:* **InfluxDB 3 Explorer** là sản phẩm UI cho **Core và Enterprise**. Ở 3 Enterprise **3.11 trở lên**, Explorer có thể được tích hợp vào server khi được bật; 3 Core có thể dùng Explorer qua Docker. Không giả định mọi sản phẩm managed engine 3 đều chạy cùng Explorer.

**Client v2 có thể ghi nhưng không phải chắc chắn có thể đọc:** một SDK v2 gọi `/api/v2/write` vào engine 3 vẫn phù hợp với compatibility API. Nhưng phương thức query của SDK v2 vốn nhắm Flux `/api/v2/query` sẽ không tự chuyển thành SQL. Cần đổi **riêng read client** sang SDK v3 hoặc Flight client, hoặc API InfluxQL v1.

### 5.3. Telegraf output: Cấu hình ngắn theo sản phẩm

**1 OSS/Enterprise:**

```toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "factory"
```

**2 OSS/Cloud (TSM):**

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "factory_raw"
```

**3 Core/Enterprise:**

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_AUTH_TOKEN}"
  database = "factory"
```

Plugin `outputs.influxdb_v3` yêu cầu **Telegraf 1.38.0 trở lên**. Với bản Telegraf cũ, 3 Core/Enterprise có thể dùng plugin v1/v2 và write endpoint tương thích.

**Cloud Serverless, Cloud Dedicated, Clustered qua v2 compatibility:**

```toml
[[outputs.influxdb_v2]]
  urls = ["https://YOUR_PRODUCT_HOST"]
  token = "${INFLUX_TOKEN}"
  organization = ""
  bucket = "factory"
```

Ở Cloud Serverless, `bucket` phải là **tên bucket**; ở Dedicated/Clustered, `bucket` là **tên database**. Trên 2 OSS, `organization` không để rỗng khi API cần organization thực. Với managed Cloud, thay URL mẫu và token theo tài liệu riêng của sản phẩm.

Chạy `telegraf --config telegraf.conf --test` để xem input tạo được metrics (chế độ test **không xác nhận dữ liệu đến output**); sau đó chạy agent thực tế và query theo time range để xác nhận dữ liệu tới nơi.

---

## 6. DBRP mapping, API tương thích và xác thực

### 6.1. DBRP mapping ở 2.x là gì?

InfluxQL được xây cho cặp `database / retention policy` của 1.x. InfluxDB 2.x lại lưu trong bucket. Để dùng `/query` trên 2.x, phải có mapping, ví dụ:

```text
InfluxQL: database="plant", retention_policy="autogen"
                       |
                       v
InfluxDB 2 bucket: "factory_raw"
```

Việc ánh xạ này **không sao chép dữ liệu**. Nếu Flux vào bucket vẫn đọc được mà InfluxQL báo “database not found”, xem lại DBRP mapping. 2.x hỗ trợ một tập InfluxQL truy vấn; các lệnh quản trị 1.x không nhất thiết có ngữ nghĩa đầy đủ như hệ cũ.

Cloud Serverless cũng có cơ chế DBRP khi dùng `/query` tương thích v1, dù engine bên dưới là thế hệ 3. Đối với Core/Enterprise, API `/query` là tương thích cho InfluxQL; cần xem tài liệu product để xác định tên database tham chiếu.

### 6.2. Authentication và quyền

| Nhóm | Cách xác thực thường gặp | Cần kiểm tra |
| --- | --- | --- |
| 1.x tự quản lý | Username/password nếu bật HTTP authentication | Tài khoản, database và quyền |
| 2.x OSS / Cloud (TSM) | API token, header `Authorization: Token ...` | Quyền đọc/ghi bucket |
| 3 Core/Enterprise/3 Cloud | Database/admin token theo triển khai; header `Bearer` hoặc `Token` được API chấp nhận | Host, token đúng scope, database |
| Cloud Serverless | API token theo bucket/org của dịch vụ | V2 write, Flight query, DBRP nếu dùng v1 |
| Cloud Dedicated/Clustered | Database token; management auth tách biệt cho `influxctl` | Quyền dữ liệu khác quyền quản trị |

Trong ví dụ thực tế, ưu tiên cấp token **read-only** cho dashboard và **write-only** cho collector khi sản phẩm hỗ trợ. Không lưu token trong Markdown/config được commit; dùng secret manager hoặc biến môi trường. Đừng mặc định token 2.x cũ tự dùng được trên database mới mà không tạo quyền tương ứng.

### 6.3. Chọn response format

- **InfluxQL `/query`**: thường trả JSON gồm `results` và `series`; client v1 hiểu cấu trúc này.
- **Flux `/api/v2/query`**: thường trả annotated CSV; gồm bảng/field/time theo mô hình Flux.
- **Native v3 HTTP**: có JSON, CSV, JSONL, Parquet và dạng khác theo API/`format`; chọn định dạng theo app.
- **Flight+gRPC**: dữ liệu Arrow dạng cột, phù hợp SQL/BI/SDK và query volume lớn.

Một truy vấn trả HTTP 200 nhưng ứng dụng lỗi parser có thể do **client mong chờ CSV Flux trong khi server trả JSON hoặc Arrow**, không phải câu SQL sai.

---

## 7. Chẩn đoán nhanh qua URL và lỗi

Một cấu hình đọc được như sau:

```yaml
write_url: https://metrics.example.com/api/v2/write
query_url: https://metrics.example.com/query
token: "${DB_TOKEN}"
bucket: factory_raw
```

Từ cấu hình này **chưa thể kết luận server là 2.x**. Cặp `/api/v2/write` và `/query` xuất hiện cả trên các sản phẩm engine 3. Phải biết **sản phẩm**, đường đọc và bản client.

| Hiện tượng | Khả năng cao | Hành động |
| --- | --- | --- |
| `/api/v2/write` trả 204, `/api/v2/query` trả 404 trên Cloud Serverless | Query nhắm endpoint Flux không được hỗ trợ | Dùng Flight SQL/InfluxQL hoặc v1 `/query` InfluxQL |
| `/api/v3/write_lp` trả 404 trên Cloud Dedicated | Sản phẩm không mở native write v3 | Dùng `/api/v2/write`, `bucket=database` |
| SQL qua HTTP `/api/v3/query_sql` thất bại trên Clustered | Nhầm API native Core với Clustered | Dùng Flight+gRPC hoặc `/query` InfluxQL |
| Flux có `|>` báo lỗi trên Core | Core không hỗ trợ Flux | Chuyển SQL/InfluxQL |
| 2 OSS `/query` báo database không tồn tại nhưng Flux đọc được | Thiếu/nhầm DBRP mapping | Kiểm tra mapping `db/rp→bucket` |
| `401/403` khi API ghi | Token sai/thiếu scope | Kiểm tra header, quyền database/bucket |
| Ghi thành công, query “1 giờ qua” rỗng | Timestamp sai precision, timezone, retention, tên table/cột | Đọc điểm mới và xác nhận epoch precision |
| `influx query` thất bại trên Cloud Dedicated | CLI 2.x không được hỗ trợ | Chọn `influx3` data CLI/SDK Flight; `influxctl` để admin |
| Plugin Telegraf v3 không tồn tại | Telegraf trước 1.38 | Nâng phiên bản hoặc dùng output v2-compatible |
| Query vượt giới hạn ở 3 Core | Range dài hơn khoảng 72 giờ | Chia range/đổi edition phù hợp |
| Alert không chạy sau chuyển 2→3 | Flux task/check không tự di chuyển sang 3 | Thiết kế lại Processor/trigger hoặc hệ cảnh báo ngoài |

Trình tự kiểm tra nên là **product/edition → URL/endpoint → authentication → database/bucket → query language → timestamp/schema**. Tránh sửa tags/fields của dữ liệu đang tốt khi lỗi bắt nguồn từ API.

### 7.1. Khi nào 404 là lỗi cấu hình bình thường?

Hãy phân biệt:

- `POST /api/v2/write` dùng được trên Cloud Serverless vì đây là endpoint **ghi tương thích**.
- `POST /api/v2/query` không được hỗ trợ trên Cloud Serverless; endpoint này được dùng cho **Flux trên 2.x**, không phải SQL trên engine 3.
- SQL trên Cloud Serverless/Dedicated/Clustered đi qua **Flight+gRPC**; InfluxQL còn có thể đi qua `/query`.

Bởi vậy “API ghi có đuôi v2” **không suy ra** “API đọc cũng v2”. Ghi và đọc là hai hợp đồng độc lập.

---

## 8. Chuyển đổi hệ thống 1.x/2.x sang 3.x

### 8.1. Điều gì có thể giữ lại, điều gì phải sửa?

| Thành phần đang dùng | Sang engine 3 | Mức độ thay đổi |
| --- | --- | --- |
| Line protocol từ sensor/Telegraf | Có thể giữ định dạng cơ bản | Kiểm tra schema, precision, kiểu dữ liệu |
| V1 `/write` | Có endpoint tương thích ở các sản phẩm 3 đã nêu | Đổi token, tên đích, xác nhận quyền |
| V2 `/api/v2/write` | Có endpoint tương thích | `bucket` có thể là database, phụ thuộc sản phẩm |
| InfluxQL SELECT | Có InfluxQL ở sản phẩm 3 | Kiểm tra từng phép toán, không bê nguyên DDL v1 |
| Flux `from(bucket:) |> ...` | **Không có Flux được hỗ trợ ở 3** | Viết lại SQL hoặc InfluxQL |
| Flux tasks/checks của 2.x | Không tự di chuyển sang 3 | Dùng Processing Engine nếu bản hỗ trợ hoặc pipeline/cảnh báo ngoài |
| V2 `/api/v2/query` | Không phải đường SQL ở 3 | Đổi sang HTTP v3 native hoặc Flight |
| Dashboard v2 Flux | Phải đổi datasource/query | Kiểm tra grouping, window, timezone và null |
| `influx` CLI 2.x | Không phải CLI chuẩn của 3 Core | Chọn `influxdb3` hoặc `influxctl`/`influx3` |
| Retention policy/bucket | Schema và retention 3 khác | Thiết kế database/retention của đích |

### 8.2. Kiểm chứng kết quả truy vấn sau migration

Giả sử Flux cũ dùng `aggregateWindow(every: 5m, fn: mean)`, SQL mới dùng `DATE_BIN(INTERVAL '5 minutes', time)`. Query có thể cùng “đúng” mà timestamp trả về khác nhau: Flux mặc định thường gắn thời điểm **kết thúc cửa sổ**, trong khi `DATE_BIN` trả **thời điểm bắt đầu cửa sổ**.

Trước khi chuyển dashboard/cảnh báo:

1. Cố định cùng **start/end UTC** và ranh giới bao hàm dữ liệu ở hai đầu.
2. So sánh cùng **site/device**, field và bộ giá trị nguồn; chú ý Flux tách dữ liệu theo `_field` còn SQL có cột field.
3. Đối chiếu **COUNT, AVG, MAX, MIN** theo từng cửa sổ; xem cách xử lý bucket/cửa sổ rỗng và giá trị null.
4. Kiểm tra **precision**, dữ liệu đến muộn và điểm trùng timestamp; không dựa vào hành vi ghi đè của engine 1/2 khi thiết kế 3.
5. Đo giới hạn query range, quyền token và kết quả hiển thị của dashboard; một query không báo lỗi vẫn có thể đổi ngữ nghĩa cảnh báo.

---

## 9. Tình huống luyện tập

**Tình huống A — Server metrics trên 2 OSS.** Bạn muốn lấy CPU 10 giây/lần bằng Telegraf và vẽ biểu đồ Flux.  
**Chọn:** `outputs.influxdb_v2`, `POST /api/v2/write` vào bucket, `POST /api/v2/query` cho Flux, `influx` CLI 2.x hoặc UI/Grafana phù hợp.

**Tình huống B — IoT trên Cloud Serverless.** Ứng dụng đang dùng v2 write client và muốn phân tích p95 latency bằng SQL.  
**Chọn:** tiếp tục `/api/v2/write?bucket=...`, dùng InfluxDB 3 SDK/Flight SQL hoặc công cụ BI tương thích. Không dùng `influx query` hay `/api/v2/query` để chạy SQL.

**Tình huống C — Production dài hạn trên 3 Enterprise.** Ghi native, đọc SQL và có pipeline xử lý dữ liệu.  
**Chọn:** `/api/v3/write_lp`, `/api/v3/query_sql` hoặc Flight, `influxdb3` CLI, `outputs.influxdb_v3` trên Telegraf ≥1.38, tìm hiểu Processing Engine plugin/trigger theo phiên bản. Không dùng giả định giới hạn truy vấn của 3 Core để mô tả Enterprise.

**Tình huống D — Kubernetes chạy InfluxDB Clustered.** Đội ngũ quen lệnh `influx query` và nhận lỗi.  
**Chọn:** quản trị cluster bằng `influxctl`, query SQL bằng `influx3` hoặc SDK Flight; nhận dữ liệu qua `/api/v2/write`; `/query` nếu cần InfluxQL.

### Bài tập: Hai cấu hình khác nhau chỉ ở sản phẩm

```yaml
system_a:
  product: "InfluxDB Cloud (TSM)"
  writer: "/api/v2/write"
  reader: "/api/v2/query"
  query_language: "Flux"

system_b:
  product: "InfluxDB Cloud Serverless"
  writer: "/api/v2/write"
  reader: "/api/v2/query"
  query_language: "Flux"
```

**Cấu hình nào sai?** **B**: `Cloud Serverless` hỗ trợ v2 write nhưng không hỗ trợ query Flux qua v2. Đổi reader thành Flight+gRPC SQL/InfluxQL hoặc `/query` InfluxQL. **A** hợp lệ theo API Cloud (TSM), miễn là token, bucket, organization đúng.

### Bài tập điền tên CLI

1. InfluxDB 1 OSS cần `SHOW DATABASES`: **`influx` shell 1.x**.
2. InfluxDB 2 OSS cần truy vấn Flux: **`influx query`** của CLI 2.x.
3. InfluxDB 3 Core cần truy vấn SQL: **`influxdb3 query`**.
4. Cloud Dedicated cần quản trị database/token: **`influxctl`**.
5. Cloud Serverless muốn query SQL từ terminal: **`influx3` data CLI** hoặc SDK Flight.

Trả lời chung “dùng influx CLI” không đủ vì **ba tên lệnh gần giống có thể nhắm ba API hoàn toàn khác nhau**.

---

## 10. Checklist áp dụng trong dự án metrics/cảm biến

Ghi lại các trường sau cho từng kết nối để dev và vận hành cùng nhìn một hợp đồng:

| Thuộc tính | Ví dụ cho 3 Core | Cần xác nhận |
| --- | --- | --- |
| Product + edition + version | InfluxDB 3 Core, version đã cài | Có đúng bề mặt API không |
| Server URL | `http://127.0.0.1:8181` (dev local) | Host, scheme HTTPS, TLS |
| Container | Database `factory` | Không nhầm `db` và `bucket` |
| Write endpoint | `/api/v3/write_lp` | Có native v3 hay chỉ compatibility |
| Timestamp precision | `second` nếu gửi epoch seconds | Không lẫn `s` kiểu v2 |
| Query language | SQL | Không gửi Flux |
| Query endpoint | `/api/v3/query_sql` | Không dùng `/api/v2/query` |
| Result transport | JSON/CSV hoặc Arrow/Flight | Client parse đúng |
| CLI | `influxdb3` | Không lẫn `influx3` |
| Collector | Telegraf `outputs.influxdb_v3`, ≥1.38 | Plugin và token đúng |
| Auth | Database token đủ quyền | Scope read/write, không lộ secret |
| Retention và query range | Tùy database; Core ~72h/query | Phù hợp dashboard dài hạn |
| Kiểm tra thực tế | Ghi 1 điểm → query → so timestamp | End-to-end trước khi bật alert |

Đối với cảnh báo, đừng chỉ kiểm tra một query trung bình đúng. Xác định số điểm tối thiểu trong cửa sổ, cách xử lý **no-data**, ngưỡng báo/hết báo, timezone và độ trễ của pipeline. Những quyết định này bị ảnh hưởng bởi sự khác nhau giữa Flux tasks/checks của 2.x và các cơ chế xử lý trên sản phẩm 3.x.

---

## 11. Tài liệu chính thức cần tra theo đúng edition

1. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — phân biệt sản phẩm, engine và Flux/SQL.
2. [InfluxData platform introduction](https://docs.influxdata.com/platform/introduction/) — bảng so sánh toàn nền tảng.
3. [InfluxDB 1 OSS — influx shell](https://docs.influxdata.com/influxdb/v1/tools/shell/) — InfluxQL CLI của 1.x.
4. [InfluxDB 2 OSS — InfluxQL query](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — DBRP mapping, API `/query`.
5. [InfluxDB Cloud (TSM) — API quick start](https://docs.influxdata.com/influxdb/cloud/api/quick-start/) — write v2, Flux query, InfluxQL tương thích.
6. [InfluxDB 3 Core — write API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — v3 native, v2/v1 compatibility, precision.
7. [InfluxDB 3 Core — query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL, InfluxQL và giới hạn ~72 giờ.
8. [InfluxDB 3 Enterprise — query data](https://docs.influxdata.com/influxdb3/enterprise/get-started/query/) — SQL, InfluxQL, HTTP/Flight.
9. [InfluxDB 3 Cloud — query](https://docs.influxdata.com/influxdb3/cloud/get-started/query/) và [write API](https://docs.influxdata.com/influxdb3/cloud/api/write-data/) — managed Enterprise.
10. [Cloud Serverless — compatibility v2](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/v2/) — ghi qua `/api/v2/write` nhưng không query v2.
11. [Cloud Serverless — execute queries](https://docs.influxdata.com/influxdb3/cloud-serverless/query-data/execute-queries/) — Flight SQL/InfluxQL, `/query`.
12. [Cloud Dedicated — API compatibility](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/api-compatibility/) — v2 write, Flight query.
13. [Clustered — API compatibility](https://docs.influxdata.com/influxdb3/clustered/api/data-api/api-compatibility/) — v1/v2 compatibility và Flight.
14. [Telegraf — output plugin directory](https://docs.influxdata.com/telegraf/v1/plugins/) — `influxdb`, `influxdb_v2`, `influxdb_v3`.
15. [InfluxDB 3 Explorer — about](https://docs.influxdata.com/influxdb3/explorer/about/) — UI áp dụng cho Core/Enterprise.
16. [The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/) — trạng thái bảo trì Flux.
