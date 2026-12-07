# Tạo database, table và xem schema trong InfluxDB 3

## 1. Mục tiêu của bài thực hành

Trong InfluxDB 3, một hệ thống theo dõi CPU, cảm biến hoặc sự kiện thường bắt đầu bằng **database** để quản lý dữ liệu, **table** để nhóm loại quan sát và **schema** để mô tả cột thời gian, tags và fields. Người vận hành cần biết tạo tài nguyên, kiểm tra chúng đã tồn tại hay chưa và đọc lại schema thực tế trước khi kết nối Telegraf, truy vấn SQL hoặc cấu hình cảnh báo.

Bài thuộc chương **Quản trị tài nguyên** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Nội dung tập trung vào **InfluxDB 3 Core** và chỉ rõ các điểm khác của **InfluxDB 3 Enterprise**, đặc biệt là cách định nghĩa schema. Những API và lệnh `influxdb3` bên dưới áp dụng cho dòng InfluxDB 3, **không** áp nguyên xi cho InfluxDB 1.x/2 OSS hay mọi sản phẩm InfluxDB Cloud.

Sau bài học, bạn có thể:

1. Chọn đúng database, table và retention period theo bài toán metrics/cảm biến/sự kiện.
2. Tạo database bằng **CLI hoặc HTTP API**, liệt kê và xác minh cấu hình đã tạo.
3. Tạo table **tự động khi ghi Line Protocol** hoặc **thủ công với định nghĩa tags/fields**.
4. Xem table/column bằng **`SHOW TABLES`, `SHOW COLUMNS` và `information_schema`**; phân biệt cột tag, field và timestamp.
5. Thêm cột một cách có kiểm soát; biết khi nào cần schema **implicit** hoặc **explicit** và cách xử lý lỗi thường gặp.

> **Giới hạn lab:** giả sử một instance InfluxDB 3 Core/Enterprise đang chạy tại `http://127.0.0.1:8181` và đã có **admin token**. Chỉ dùng database `lab_metrics` và các table `cpu`, `environment`, `device_event` của lab. Những lệnh `create` và `write` thay đổi tài nguyên tại server được chỉ định; không chạy với endpoint production nếu chưa xác nhận phạm vi.

## 2. Mô hình tài nguyên trong InfluxDB 3

```mermaid
flowchart TD
    S["InfluxDB 3 Core / Enterprise"] --> DB["Database: lab_metrics"]
    DB --> T1["Table: cpu"]
    DB --> T2["Table: environment"]
    DB --> T3["Table: device_event"]
    T1 --> K1["time | host | env | usage_pct | cores"]
    T2 --> K2["time | site | device_id | temperature_c | humidity_pct"]
    T3 --> K3["time | device_id | severity | code | active"]
    P["Line Protocol points"] --> T1
    P --> T2
    P --> T3
```

| Khái niệm | Chức năng | Ví dụ | Lưu ý theo thế hệ |
|---|---|---|---|
| **Database** | Chứa nhiều table, xác định phạm vi truy vấn/quản trị và retention mặc định | `lab_metrics` | InfluxDB 3 **không** dùng `bucket` làm tài nguyên chính như v2 |
| **Table** | Nhóm các point có cùng tên và schema cột | `cpu`, `environment` | Tên table tương ứng **measurement** trong Line Protocol |
| **Tag column** | Chiều định danh/lọc/nhóm; giá trị chuỗi | `host`, `site` | Tag set cùng timestamp góp phần xác định point |
| **Field column** | Giá trị đo hoặc trạng thái có kiểu | `usage_pct` (float64), `cores` (int64), `active` (bool) | Cần thống nhất field type |
| **`time`** | Cột thời điểm ghi nhận point | Timestamp nanosecond | Tạo **tự động**, không khai báo thủ công bằng `--fields time:...` |
| **Schema mode** | Quy định khi ghi table/column chưa khai báo | `implicit`, `explicit` | Core chỉ `implicit`; Enterprise 3.12+ có thể dùng `explicit` |

Một point điển hình:

```text
cpu,host=web-01,env=dev usage_pct=42.5,cores=8i
```

- `cpu` là **table**; `host` và `env` là **tags**.
- `usage_pct` là field **float64**; `cores=8i` là field **int64** vì hậu tố `i`.
- Không đưa timestamp cuối dòng thì **server gán thời điểm hiện tại**. Trong lab này cách đó giúp truy vấn `WHERE time >= now() - INTERVAL '1 hour'` có dữ liệu.
- Mọi cột có phạm vi trong **database `lab_metrics`**: hai database khác nhau có thể đều có table `cpu` nhưng không dùng chung dữ liệu.

**Cảnh báo quan trọng:** SQL trong InfluxDB 3 chủ yếu để **đọc dữ liệu và metadata**. Các lệnh như `CREATE DATABASE`, `CREATE TABLE` hay `ALTER TABLE` theo cú pháp SQL quan hệ **không phải cách quản trị được tài liệu InfluxDB 3 Core hướng dẫn**. Hãy sử dụng **`influxdb3 create ...`** hoặc **`/api/v3/configure/...`**. Phân biệt việc **khai báo table** với việc ghi những point đầu tiên vào table.

## 3. Kiểm tra server, token và phiên bản trước khi tạo tài nguyên

Ví dụ sau dùng **Bash** trên Linux/macOS/WSL. Nếu dùng Windows PowerShell, gọi `curl.exe` và thay cách khai báo biến môi trường theo PowerShell; không copy nguyên cú pháp `read`/`$VAR` sang PowerShell.

```bash
# Chỉ kiểm tra URL đang dùng, không sửa dữ liệu.
curl -sS -i http://127.0.0.1:8181/ping

# Nếu influxdb3 CLI được cài tại máy này:
influxdb3 --version

# Nhập token vào shell; tránh in token ra lịch sử lệnh.
read -r -s -p 'InfluxDB 3 admin token: ' INFLUXDB3_AUTH_TOKEN
printf '\n'
export INFLUXDB3_AUTH_TOKEN
export INFLUXDB3_HOST_URL='http://127.0.0.1:8181'
```

`GET /ping` là kiểm tra thông tin server; các header `x-influxdb-version` và `x-influxdb-build` giúp biết đó là **Core** hay **Enterprise**. `influxdb3 --version` kiểm tra **binary CLI cục bộ**; hai thông tin có thể khác nếu CLI không nằm trong container/server đang chạy. Khi `/ping` trả 401 hoặc 403, dùng token phù hợp theo cấu hình xác thực; không suy rằng server không hoạt động.

Admin token dùng cho **tạo database/table**, quyền ghi/đọc dữ liệu có thể được cấp bằng token ít đặc quyền hơn tùy sản phẩm. Không dùng admin token lâu dài trong Telegraf/dashboard nếu đã có loại token với quyền tối thiểu. Với container, có thể gọi CLI **bên trong** đúng server bằng `docker exec`, nhưng phải đảm bảo token, host URL và cổng trong container được thiết lập phù hợp.

### Kiểm tra database hiện có trước khi tạo

```bash
# CLI dùng hai biến môi trường ở trên:
influxdb3 show databases

# HTTP API (dùng GET, không làm thay đổi tài nguyên):
curl -sS \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  'http://127.0.0.1:8181/api/v3/configure/database'
```

Chú ý **tên database phân biệt hoa thường**; `lab_metrics` khác `Lab_Metrics`. Nếu database mục tiêu đã tồn tại, **không tạo lại để đổi retention hoặc schema mode**. Kiểm tra cấu hình và chọn một database lab khác nếu cần thay đổi. Danh sách database không tự cho biết table nào có dữ liệu; bước kiểm tra table và schema thực hiện ở phần sau.

## 4. Tạo database bằng CLI hoặc HTTP API

### 4.1. Cách A: CLI `influxdb3 create database`

Chọn retention hợp lý trước khi tạo. Ví dụ giữ dữ liệu lab trong **7 ngày**:

```bash
influxdb3 create database \
  --retention-period 7d \
  lab_metrics

influxdb3 show databases
```

Ở đây CLI sử dụng `INFLUXDB3_HOST_URL` và `INFLUXDB3_AUTH_TOKEN` đã đặt trong môi trường. Tên database là **đối số cuối**, không phải `--bucket` hoặc `--org` của InfluxDB 2. Nếu không định nghĩa retention, Core mặc định **lưu không thời hạn** (`none`).

**Quy tắc retention của InfluxDB 3 Core:** retention được quyết định **lúc tạo database** và **không đổi trực tiếp về sau**. Muốn đổi 7 ngày thành 30 ngày, phải tạo database mới với retention thích hợp và có kế hoạch di trú dữ liệu/truy vấn. Đây là khác biệt quan trọng so với Enterprise, có khả năng quản trị retention linh hoạt hơn và retention riêng từng table.

| Giá trị retention | Tác dụng | Ghi chú |
|---|---|---|
| `7d` | Giữ các point tối đa khoảng 7 ngày theo timestamp | Hợp lý cho lab metrics ngắn |
| `30d` | Giữ khoảng 30 ngày | Cân nhắc storage/chi phí |
| `1h` | Mức tối thiểu thực tế nêu trong tài liệu | Không nên chọn cho bài cần backfill |
| `none` hoặc bỏ `--retention-period` | Không đặt giới hạn tuổi dữ liệu | Không có nghĩa là không bị giới hạn dung lượng đĩa |
| `0d` | Đánh dấu dữ liệu hết hạn ngay | **Không phải** cách cấu hình infinite retention của v1/v2 |

Thời hạn lưu dựa trên **timestamp trong point**, không dựa vào thời điểm bạn gửi HTTP. Ví dụ point có timestamp 2025 sẽ đã hết hạn trong database 7 ngày nếu đang thực hành vào tháng 12/2026; truy vấn không thấy nó **không có nghĩa write API đã làm mất dữ liệu**.

### 4.2. Cách B: HTTP `POST /api/v3/configure/database`

**Tương đương** với lệnh CLI ở trên; chọn **một cách** trên database mới:

```bash
# Ví dụ tạo database KHÁC tên để không đụng database đã tạo bằng CLI.
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/configure/database' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{
    "db": "lab_events",
    "retention_period": "30d",
    "schema_mode": "implicit"
  }'
```

Khi thành công, API tạo database trả HTTP **200** cùng cấu hình database. `schema_mode: "implicit"` được hỗ trợ trong Core; yêu cầu `explicit` đối với Core bị từ chối. API không yêu cầu câu SQL `CREATE DATABASE`. Khi thử command HTTP, đọc cả **HTTP status** và **response body**; không chỉ kiểm tra process `curl` exit 0 (vì `curl` có thể thành công về mặt mạng ngay cả khi server trả 4xx).

### 4.3. Tên database có quy tắc riêng

Tài liệu Core quy định tên database tối đa **511 ký tự ASCII**, dùng chữ cái, số, `_` và `-`, bắt đầu bằng chữ hoặc số; không chứa khoảng trắng. Một dấu `/` có thể được dùng cho **cơ chế đặt tên DBRP** tương thích InfluxQL, chẳng hạn `telegraf/autogen`. Tên phân biệt hoa thường và không nên bắt đầu bằng `_`.

| Tên | Hợp lệ theo quy ước | Vì sao |
|---|---|---|
| `lab_metrics` | Có | Dễ đọc trong CLI/SQL |
| `prod-metrics` | Có | Có dấu `-` cho phép trong database name |
| `my database` | Không | Có khoảng trắng |
| `metrics.prod` | Không | Dấu `.` không thuộc tập ký tự hỗ trợ |
| `_internal` | Tránh/không dùng để tự tạo | Prefix hệ thống |
| `telegraf/autogen` | Dùng khi cần ánh xạ DBRP | Một dấu `/` theo quy ước tương thích InfluxQL |

Trong thiết kế mới, ưu tiên một database đơn giản như `lab_metrics`. Cú pháp `telegraf/autogen` chỉ cần khi tương thích với các câu InfluxQL/ứng dụng legacy phụ thuộc mô hình database + retention policy. InfluxDB 3 không tự tạo resource retention-policy độc lập theo mô hình cũ.

## 5. Tạo table theo cách tự động: ghi Line Protocol

Đây là **implicit schema mode** mặc định của Core. Khi một point có tên table chưa từng xuất hiện, InfluxDB 3 tự tạo table và các cột tương ứng dựa trên **table name, tags và fields** trong Line Protocol.

### 5.1. Ghi điểm CPU để hệ thống tạo table `cpu`

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'cpu,host=web-01,env=dev usage_pct=42.5,cores=8i'
```

Điều kiện: đã tạo `lab_metrics` ở mục 4. Ghi thành công thường có **204 No Content**; `accept_partial=false` từ chối **cả batch** nếu có dòng không hợp lệ, thuận tiện khi kiểm chứng schema. Với `accept_partial=true` (giá trị mặc định của native v3 write API), một số dòng có thể đã được lưu dù HTTP trả lỗi cho những dòng khác.

Kết quả logic dự kiến:

| time | host *(tag)* | env *(tag)* | usage_pct *(field float64)* | cores *(field int64)* |
|---|---|---|---:|---:|
| Thời điểm server nhận | web-01 | dev | 42.5 | 8 |

Hệ thống tự tạo **table `cpu`** gồm các cột trên. Việc gửi `cores=8` **không có hậu tố `i`** sẽ diễn giải là **float**, dẫn tới schema khác. Dùng `cores=8i` để khớp số nguyên. Thứ tự tags ở **những lần ghi đầu vào table** có thể ảnh hưởng trật tự cột/tag, vì vậy nhóm vận hành cần xác định chiều thường lọc (ví dụ `host`, `env`) trước khi mở rộng lượng ingest.

### 5.2. Tạo table cảm biến cùng một database

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'environment,site=factory-a,device_id=sensor-07 temperature_c=27.4,humidity_pct=61.0,online=true'
```

Một database giờ có thể có **hai table `cpu` và `environment`**. Ở table thứ hai, `site`/`device_id` là tags; `temperature_c`/`humidity_pct` là float fields; `online` là bool field. Timestamp được gán tự động tại thời điểm nhận để điểm xuất hiện trong cửa sổ truy vấn gần nhất.

**Điểm cần hiểu:** không cần tự tạo table trước khi ghi trong Core **implicit**. Nhưng nếu point đầu tiên có typo như `temprature_c`, InfluxDB cũng có thể tạo **cột sai tên**. Do đó tự động tạo schema không thay thế schema contract và validation ở Telegraf/ứng dụng.

## 6. Tạo table thủ công để kiểm soát schema ngay từ đầu

Core cho phép tạo table **thủ công** dù database vẫn dùng `implicit`. Điều này giúp khai báo tags/fields và type **trước khi ghi dữ liệu**. Đừng nhầm khả năng tạo table thủ công với **explicit schema mode**: ở Core, table có thể được khai báo trước nhưng **các cột mới vẫn có thể được thêm khi ghi** nếu schema implicit cho phép.

> **Lưu ý quan trọng:** `influxdb3 create table` yêu cầu ít nhất **một tag column** trong lệnh tạo thủ công; field columns có thể tùy chọn. Tuy nhiên trong **Enterprise 3.12 với upgraded engine**, table đã khai báo mà **chưa có field nào** có thể gây lỗi truy vấn HTTP 500. Vì vậy nên khai báo ít nhất một field khi tạo table thủ công.

### 6.1. Tạo table `device_event` bằng CLI

```bash
influxdb3 create table \
  --database lab_metrics \
  --tags device_id,severity \
  --fields code:utf8,active:bool,battery_v:float64 \
  device_event
```

Đây là cú pháp có các thành phần:

- `--database lab_metrics`: database đã tồn tại.
- `--tags device_id,severity`: khai báo hai cột tag **kiểu chuỗi**; thứ tự nên ưu tiên chiều lọc thường xuyên.
- `--fields code:utf8,active:bool,battery_v:float64`: khai báo trường string, bool và float; các tên type là cú pháp của **CLI create table**.
- `device_event`: tên table mới. Lệnh sẽ **tự thêm cột `time`**.

Các type field được hỗ trợ trong khai báo gồm **`int64`, `uint64`, `float64`, `utf8`, `bool`**. Tag values vẫn là chuỗi; không khai báo `device_id:int64` vì nó là tag. Một table có thể chứa nhiều fields, nhưng tên tag và field **không được trùng** nhau.

Ghi một point vào table mới:

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'device_event,device_id=sensor-07,severity=warning code="LOW_BATTERY",active=true,battery_v=3.62'
```

Ở đây `code="LOW_BATTERY"` là field **UTF-8 string** có dấu ngoặc kép; `active=true` là Boolean; `battery_v=3.62` là float. Chỉ dùng ví dụ trong lab có dữ liệu giả; không tạo sự kiện cảnh báo thực trên hệ thống production chỉ để kiểm tra cú pháp.

### 6.2. Tạo table tương đương bằng HTTP API

Tạo **một table khác tên**, chẳng hạn `sensor_status`, để không trùng `device_event` đã tạo:

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/configure/table' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{
    "db": "lab_metrics",
    "table": "sensor_status",
    "tags": ["site", "device_id"],
    "fields": [
      {"name": "battery_v", "type": "float64"},
      {"name": "online", "type": "bool"},
      {"name": "state", "type": "utf8"}
    ]
  }'
```

Trong HTTP body, `tags` là **mảng strings**; `fields` là **mảng objects `{"name","type"}`**, khác dạng chuỗi phân cách bằng dấu phẩy của CLI. Lệnh `POST /api/v3/configure/table` khai báo table; `POST /api/v3/write_lp` **ghi points**. Hai route có mục đích khác nhau và đều cần token có quyền tương ứng.

### 6.3. Khi nào dùng tự động, khi nào khai báo thủ công?

| Trường hợp | Cách phù hợp | Đánh đổi |
|---|---|---|
| Lab khám phá với dữ liệu thử | **Implicit + ghi để tự tạo** | Nhanh nhưng typo có thể tạo cột không mong muốn |
| Pipeline production có schema đã thống nhất | **Khai báo table trước** + validation | Review được type và tags; Core implicit vẫn không khóa mọi cột mới |
| Cần từ chối mọi table/column chưa khai báo ngay ở database | **Enterprise explicit schema** | Cần Enterprise 3.12+ và catalog feature level phù hợp |
| Cần retention riêng theo table | **Enterprise** | Core dùng retention ở database |

Không đưa quy tắc schema từ InfluxDB 1/2 sang máy chủ v3 mà không kiểm tra. Ví dụ `CREATE MEASUREMENT` không phải phép SQL DDL dùng để tạo table của InfluxDB 3 Core.

## 7. Xem danh sách database, table và cột bằng CLI/SQL

Sau khi tạo tài nguyên, nên kiểm tra **metadata thực của server**. Cần phân biệt ba câu hỏi: database có tồn tại không; table có được tạo không; các cột trong table có đúng type và tên không.

### 7.1. Danh sách database

```bash
influxdb3 show databases

# Đọc danh sách qua HTTP admin:
curl -sS \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  'http://127.0.0.1:8181/api/v3/configure/database'
```

Đừng dùng `SHOW DATABASES` theo cú pháp InfluxQL/SQL cũ thay cho lệnh quản trị được tài liệu v3 hỗ trợ. `influxdb3 show databases` là **CLI admin command**, còn các câu `SHOW TABLES` / `SHOW COLUMNS` ở mục tiếp theo là **SQL query** được gửi vào một database đã chọn.

### 7.2. Danh sách table bằng `SHOW TABLES`

```bash
influxdb3 query \
  --database lab_metrics \
  "SHOW TABLES"

# Dùng HTTP nếu không cài CLI:
curl -sS --get \
  'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode 'q=SHOW TABLES' \
  --data-urlencode 'format=json'
```

Trong đầu ra `SHOW TABLES`, **`table_schema=iox`** là các table chứa dữ liệu như `cpu`, `environment`, `device_event` và `sensor_status`. Các row thuộc `system` hay `information_schema` biểu diễn metadata/hệ thống, không phải measurement mới do bạn vừa ghi. Nếu danh sách có thêm table, chúng có thể do cùng database được dùng bởi ứng dụng khác; tránh kết luận chỉ có bốn table dựa trên ví dụ.

**Phân biệt InfluxQL:** trong v3 có thể truy vấn `SHOW MEASUREMENTS` bằng **InfluxQL** khi chọn đúng `--language influxql` và database/DBRP. `SHOW TABLES` là **SQL**, không dùng nó như một câu lệnh InfluxQL.

### 7.3. Xem cột và type bằng `SHOW COLUMNS`

```bash
influxdb3 query \
  --database lab_metrics \
  "SHOW COLUMNS IN cpu"

influxdb3 query \
  --database lab_metrics \
  "SHOW COLUMNS IN environment"

influxdb3 query \
  --database lab_metrics \
  "SHOW COLUMNS IN device_event"
```

Kết quả điển hình từ `cpu`:

| column_name | data_type (dạng hiển thị tham khảo) | is_nullable | Diễn giải |
|---|---|---|---|
| `time` | `Timestamp(Nanosecond, None)` | `NO` | Thời điểm của point |
| `host` | `Dictionary(Int32, Utf8)` | `YES` | Tag column |
| `env` | `Dictionary(Int32, Utf8)` | `YES` | Tag column |
| `usage_pct` | `Float64` | `YES` | Field số thực |
| `cores` | `Int64` | `YES` | Field số nguyên |

**Đây là ví dụ minh họa, không phải output từ server đang chạy.** Tag columns có thể hiện kiểu Arrow/DataFusion `Dictionary(Int32, Utf8)` trong metadata; điều đó không biến tag thành integer, giá trị tag vẫn là chuỗi. Các field không có trong một point thường trả `null` ở kết quả bảng; `time` luôn tồn tại.

### 7.4. Xem metadata chi tiết qua `information_schema`

```sql
-- Chạy trong ngữ cảnh database lab_metrics.
SELECT
  table_schema, table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name IN ('cpu', 'environment', 'device_event', 'sensor_status')
ORDER BY table_name, column_name;
```

Ví dụ gửi SQL trên qua HTTP:

```bash
curl -sS --get \
  'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode "q=SELECT table_name,column_name,data_type,is_nullable FROM information_schema.columns WHERE table_schema = 'iox' ORDER BY table_name,column_name" \
  --data-urlencode 'format=json'
```

`information_schema.columns` là một **view metadata SQL**, không phải table dữ liệu cảm biến. Đó là lựa chọn tốt để **kiểm tra tự động** rằng field `temperature_c` vẫn là `Float64`, `online` vẫn là `Boolean`, hoặc phát hiện `temprature_c` bị tạo nhầm. `SHOW COLUMNS` hiển thị dễ đọc khi kiểm tra thủ công; `information_schema.columns` tiện tích hợp CI/đối chiếu schema manifest.

### 7.5. Schema có tồn tại không đồng nghĩa đã có point

Để phân biệt **đã tạo table** và **đã ghi dữ liệu**, đọc một vài hàng:

```sql
SELECT time, host, env, usage_pct, cores
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
```

Table `sensor_status` tạo trước bằng admin API **có schema** nhưng **chưa có point** nên query có thể trả rỗng. Với `cpu` được ghi ở mục 5, query sẽ có row nếu write thành công và chưa quá retention. Đừng nhầm `SHOW TABLES` chứng minh có dữ liệu hoặc `SHOW COLUMNS` chứng minh mọi row đều có đủ field.

## 8. Phát triển schema: thêm cột và giữ type ổn định

Khi đã có table `environment` với tags `site,device_id` và fields `temperature_c,humidity_pct,online`, giả sử bạn muốn ghi thêm điện áp pin `battery_v`. Trong InfluxDB 3, schema có thể **mở rộng**; nhưng việc **rename, loại bỏ hoặc đổi type** cột không được hỗ trợ như thao tác update table đơn giản.

### 8.1. Khai báo cột mới bằng CLI

```bash
influxdb3 update table \
  --database lab_metrics \
  --fields battery_v:float64 \
  environment

influxdb3 query \
  --database lab_metrics \
  "SHOW COLUMNS IN environment"
```

Nếu dùng **HTTP API**, phương thức để **thêm cột** là `PATCH /api/v3/configure/table`:

```bash
# Ví dụ chỉ để đối chiếu với CLI; khi đã thêm thành công,
# khai báo lại cột cùng type được xem là no-op.
curl -sS -i -X PATCH \
  'http://127.0.0.1:8181/api/v3/configure/table' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{
    "db": "lab_metrics",
    "table": "environment",
    "fields": [{"name": "battery_v", "type": "float64"}]
  }'
```

**Không dùng `PUT` để thêm cột.** Trong InfluxDB 3 Enterprise, `PUT /api/v3/configure/table` liên quan cấu hình retention của table và có thể trả HTTP 200 trong khi bỏ qua `fields`/`tags`. Để thêm cột dùng **`PATCH`**; khi tạo table lần đầu dùng **`POST`**.

Sau khi thêm:

```text
environment,site=factory-a,device_id=sensor-07 temperature_c=27.8,battery_v=3.71
```

Các point cũ không tự có giá trị `battery_v`, nên khi query có thể thấy **`null`** ở những row lịch sử. Không coi `null` là pin 0 V hay dữ liệu bị mất; đó là **field chưa tồn tại trong điểm đo trước đây**.

### 8.2. Vì sao không đổi type bằng ghi dữ liệu?

```text
# Cột đã được tạo với type float64:
environment,device_id=sensor-07 temperature_c=27.8

# Sai về type: cùng field nhưng string:
environment,device_id=sensor-07 temperature_c="27.8"
```

Hai dòng không thể dùng để “nâng schema” từ float sang string. InfluxDB 3 kiểm tra kiểu cột và có thể từ chối lần ghi thứ hai bằng lỗi kiểu cột không hợp lệ. Với thay đổi cần thiết, hãy tạo **field mới** có tên rõ ý nghĩa (ví dụ `temperature_status` kiểu chuỗi) hoặc table mới với kế hoạch migration; không xóa/làm lại table production chỉ vì muốn sửa một field.

**Giới hạn Core hiện hành** cần cân nhắc khi thiết kế schema:

- Tối đa **5 databases**.
- Tối đa **2.000 tables** tính trên toàn instance Core.
- Tối đa **500 columns mỗi table**, bao gồm **một cột `time`**, tức còn tối đa **499 cột tag + field**.

Các giới hạn này là của **InfluxDB 3 Core theo tài liệu phiên bản hiện hành**, **không tự áp cho Enterprise/Cloud**. Nếu Telegraf sinh tên field động theo thiết bị như `temp_sensor_001`, `temp_sensor_002`, ... thì một table có thể nhanh chóng thành bảng rất rộng; đúng hơn là giữ `temperature_c` thành field cố định và đưa `device_id` vào tag theo schema contract.

## 9. Enterprise 3.12+: schema implicit và explicit

Ở **InfluxDB 3 Core**, database luôn dùng **implicit schema mode**. **InfluxDB 3 Enterprise 3.12+** cung cấp **explicit schema mode** để từ chối table/column chưa được định nghĩa. Đây là tính năng **riêng của Enterprise**, cần đúng binary và **catalog feature level** của cụm. Một cụm nâng cấp nhiều node phải xác minh tất cả node đã đạt phiên bản/cấp catalog phù hợp trước khi dùng.

| Hành vi | Core implicit | Enterprise implicit (mặc định) | Enterprise explicit |
|---|---|---|---|
| Ghi vào table chưa tồn tại | Tạo table tự động | Tạo table tự động | **Từ chối** |
| Ghi field/tag mới | Có thể mở rộng schema theo dữ liệu | Có thể mở rộng schema theo dữ liệu | **Từ chối** cho tới khi khai báo |
| `influxdb3 create table` | Có | Có | **Bắt buộc** trước khi ghi vào table mới |
| Thêm cột qua `update table`/`PATCH` | Có | Có | Có, theo khai báo |
| Thay đổi schema mode sau khi tạo DB | Không | Không | Không |
| Retention riêng từng table | Không | Có tùy cấu hình/phiên bản Enterprise | Có tùy cấu hình/phiên bản Enterprise |

### Ví dụ chỉ dành cho Enterprise 3.12+ có explicit schema

Đoạn dưới là **một nhánh lab khác**, không chạy vào Core. Đặt database mới `enterprise_explicit_lab`:

```bash
# Enterprise 3.12+ với catalog feature level đã sẵn sàng:
influxdb3 create database \
  --schema-mode explicit \
  --retention-period 7d \
  enterprise_explicit_lab

influxdb3 create table \
  --database enterprise_explicit_lab \
  --tags host,region \
  --fields usage_pct:float64,online:bool \
  cpu
```

Ghi đúng schema:

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=enterprise_explicit_lab&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=web-01,region=ap-southeast-1 usage_pct=42.5,online=true'
```

Nếu ghi `cpu,host=web-01,rack=r1 usage_pct=42.5` khi `rack` **chưa khai báo**, server **từ chối** và nêu cột chưa được định nghĩa. Muốn nhận tag `rack`, **thêm cột trước** bằng `influxdb3 update table --database enterprise_explicit_lab --tags rack cpu` (hoặc HTTP PATCH), rồi mới cho producer gửi field/tag mới.

Với batch nhiều point và API native v3, `accept_partial=true` mặc định có thể **lưu những dòng hợp lệ** trong khi từ chối các dòng không đúng schema; `accept_partial=false` từ chối **cả batch** nếu có dòng lỗi. Không dựa chỉ vào HTTP status 400 để kết luận **không có dữ liệu nào được ghi** khi dùng mặc định. Trong một cụm Enterprise nhiều node, catalog có thể cần thời gian ngắn để đồng bộ giữa các node; khi khai báo schema ở node A rồi ghi ngay vào node B, cần retry phù hợp nếu B chưa nhìn thấy cột mới.

**Giới hạn không thể đảo tại chỗ:** sau khi tạo database `implicit`, không chuyển trực tiếp thành `explicit` hay ngược lại. Khi muốn thay chế độ, tạo database mới, di trú dữ liệu và chuyển từng producer/consumer có kiểm thử. Các thao tác này là thay đổi vận hành, **không cần làm trong bài lab Core**.

## 10. Khi nào nên tạo database/table mới?

| Nhu cầu | Quyết định thường hợp lý | Cần kiểm tra |
|---|---|---|
| Thêm field nhiệt độ vào table `environment` hiện hữu | Thêm column `temperature_c` nếu semantic/table phù hợp | Type, đơn vị, schema mode, bảng rộng |
| Metrics CPU và sự kiện thiết bị khác cấu trúc | Hai table `cpu` và `device_event` | Quy luật timestamp, tags và fields |
| Môi trường `dev` và `prod` cần quyền/retention tách biệt | Database tách riêng nếu giới hạn sản phẩm cho phép | Core giới hạn 5 DB, backup/quyền |
| Cần retention khác giữa các loại dữ liệu | Enterprise có thể dùng table-level retention; Core cần database tương ứng | Retention Core cố định lúc tạo |
| Đổi field từ float sang string | Field/table mới, lên kế hoạch migration | Không thể dùng update table đổi type |
| Thêm thiết bị mới cùng loại | Thêm point với tag `device_id` mới | Không tạo table mới cho từng thiết bị |

**Bài toán Telegraf:** nguồn `inputs.cpu` thường tạo measurement CPU có tags/fields theo cấu hình plugin. Nếu Telegraf ghi qua endpoint tương thích v2 vào InfluxDB 3, giá trị **bucket ở API v2 có thể ánh xạ tới database v3**. Điều đó **không biến database v3 thành bucket v2**. Schema table vẫn được hình thành từ Line Protocol, và cần kiểm tra cột thực sau khi ingest. Chỉ ra một table `cpu` và nhiều host khác nhau qua tag `host` thường giúp query thống nhất hơn việc tạo table riêng cho mỗi host.

## 11. Bài tập thực hành có lời giải

**Yêu cầu:** một hệ thống nhận metrics CPU mỗi 10 giây, nhiệt độ mỗi phút và sự kiện thiết bị khi trạng thái thay đổi. Bạn muốn giữ dữ liệu tối đa 7 ngày, truy vấn SQL theo host/thiết bị và kiểm tra schema trước khi nối dashboard.

Hãy thực hiện trên **InfluxDB 3 Core lab**:

1. Xác minh sản phẩm và version bằng `GET /ping`, xác minh token quản trị.
2. Tạo `lab_metrics` retention `7d`; dùng `influxdb3 show databases` kiểm tra.
3. Ghi một point `cpu` để table tự được tạo; gọi `SHOW TABLES` và `SHOW COLUMNS IN cpu`.
4. Tạo thủ công table `device_event` với tags `device_id,severity` và fields `code:utf8,active:bool`; ghi một point.
5. Thêm `battery_v:float64` vào `device_event` bằng `update table`; xem schema và ghi điểm mới có field này.
6. Query 10 row gần nhất của hai table. Giải thích tại sao table có schema có thể chưa chứa row, tại sao một field mới có thể là `null` ở row cũ, và tại sao không thể đổi type bằng câu `ALTER TABLE` SQL thông thường.

**Đáp án tham khảo cho câu truy vấn SQL** (chạy trong database `lab_metrics`):

```sql
-- 1. Danh sách tables (lọc table_schema = 'iox' trong kết quả).
SHOW TABLES;

-- 2. Danh sách cột và type.
SHOW COLUMNS IN cpu;
SHOW COLUMNS IN device_event;

-- 3. Dữ liệu CPU gần nhất.
SELECT time, host, usage_pct, cores
FROM cpu
ORDER BY time DESC
LIMIT 10;

-- 4. Sự kiện thiết bị gần nhất.
SELECT time, device_id, severity, code, active, battery_v
FROM device_event
ORDER BY time DESC
LIMIT 10;

-- 5. Metadata schema để đối chiếu chương trình.
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name IN ('cpu', 'device_event')
ORDER BY table_name, column_name;
```

**Cách tự chấm:** một database tồn tại với retention đã chọn; table `cpu` và `device_event` xuất hiện trong schema `iox`; `SHOW COLUMNS` có `time`, các tag keys và field keys đúng type; query CPU trả `42.5` và `8`, query event trả `LOW_BATTERY`; field `battery_v` hiện trong schema sau update và row chưa ghi field này có thể `null`. Nếu làm theo đúng thứ tự ở bài, tránh mở rộng query tới dữ liệu ngoài lab.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng cao | Cách kiểm tra |
|---|---|---|
| `401`/`403` khi tạo DB/table | Token sai/thiếu quyền admin hoặc URL gateway khác | Kiểm tra token role, host, `GET /ping` |
| `404` với `/api/v3/configure/database` | Đang trỏ InfluxDB 1/2, product cloud khác hoặc proxy sai | Xác nhận server build, đúng API v3 Core/Enterprise |
| `database not found` | Chưa tạo DB, sai tên, khác chữ hoa/thường | `influxdb3 show databases` |
| `table not found` trong SQL | Table chưa được khai báo/chưa ghi point hoặc sai DB | `SHOW TABLES` trong đúng database |
| `SHOW TABLES` có nhiều table hệ thống | Không lọc `table_schema` | Chọn `iox` để xem user tables |
| `SHOW COLUMNS` có `Dictionary(Int32, Utf8)` | Metadata Arrow representation của tag | Tag vẫn là string; không ép sang int |
| Field `cores` hiện `Float64` nhưng muốn integer | Gửi `cores=8` thay `cores=8i` lúc đầu | Sửa producer, dùng cột/table mới nếu cần migration |
| Field mới bị từ chối trong Enterprise | Database dùng `explicit`, chưa khai báo | `update table` hoặc PATCH, đợi đồng bộ catalog |
| Ghi thành công nhưng query không thấy point | Time ngoài khoảng query/retention, sai DB, timestamp precision | Kiểm tra time/precision/retention và nguồn ingest |
| Có cột sai chính tả `temprature_c` | Implicit schema nhận field mới | Chặn lỗi ở collector, migration sang cột đúng |
| Cần đổi retention Core sau tạo | Retention Core bất biến | Tạo database mới, lên kế hoạch migration |
| Đổi type/rename bằng `PATCH` bị lỗi | Schema evolution **add-only** | Field/table mới, đối soát consumer |
| Query table chưa có field ở Enterprise upgraded engine 3.12 trả 500 | Giới hạn đã được tài liệu nêu | Khai báo ít nhất một field trước khi query |

### Checklist trước khi bàn giao tài nguyên

| Hạng mục | Điều kiện đạt |
|---|---|
| Server | Xác định Core hay Enterprise và bản phát hành thực |
| Database | Đúng tên, retention và schema mode; kiểm tra bằng CLI/API |
| Table | Có chủ sở hữu, danh sách tags/fields, đơn vị và schema contract |
| Type | Numeric/string/bool nhất quán giữa Telegraf và schema thực |
| Timestamp | Đúng event time, UTC và precision của write endpoint |
| Metadata | `SHOW TABLES` và `SHOW COLUMNS` phù hợp manifest |
| Data | Query ít nhất một point thực, tách biệt với kiểm tra table rỗng |
| Quyền | Admin token chỉ dùng quản trị; producer dùng token phù hợp quyền |
| Thay đổi | Nếu thêm cột, kiểm thử consumer; không tự đổi type/retention phá vỡ |

## Tài liệu chính thức để đối chiếu

Tài liệu InfluxData thay đổi theo phiên bản; luôn mở đúng sản phẩm **Core** hoặc **Enterprise** đã xác nhận từ server:

1. [InfluxDB 3 Core — Create a database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/) — CLI, configure API, retention bất biến và giới hạn tên.
2. [InfluxDB 3 Core — Manage databases](https://docs.influxdata.com/influxdb3/core/admin/databases/) — list, retention và giới hạn Core.
3. [InfluxDB 3 Core — Create a table](https://docs.influxdata.com/influxdb3/core/admin/tables/create/) — tự tạo qua Line Protocol hoặc khai báo trước bằng CLI/HTTP.
4. [InfluxDB 3 Core — Explore schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/) — `SHOW TABLES` và `SHOW COLUMNS`.
5. [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/) — `information_schema.columns` và metadata của cột.
6. [InfluxDB 3 Core — Add columns](https://docs.influxdata.com/influxdb3/core/admin/tables/update/) — `influxdb3 update table` và `PATCH /api/v3/configure/table`.
7. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/) — implicit/explicit, schema enforcement và yêu cầu Enterprise 3.12.
8. [InfluxDB 3 Enterprise — Create a table](https://docs.influxdata.com/influxdb3/enterprise/admin/tables/create/) — retention theo table và lưu ý table không có field trên upgraded engine.
9. [InfluxDB 3 Core — Line Protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — cú pháp point, tag, field và timestamp.

**Ghi nhớ:** quản trị InfluxDB 3 theo quy trình **xác minh server/token → tạo database → tạo hoặc ghi để hình thành table → kiểm tra schema → thử ghi/đọc → kiểm soát thay đổi**. Core thuận tiện nhờ implicit schema và tạo table thủ công; Enterprise có thể dùng explicit schema để kiểm soát chặt. Mọi cấu hình chỉ được coi là đúng khi metadata và point thực tế trên **đúng database** đã được đọc lại.
