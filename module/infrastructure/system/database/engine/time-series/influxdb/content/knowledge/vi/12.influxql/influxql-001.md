# Phạm vi hỗ trợ InfluxQL và khác biệt giữa các thế hệ

> **Chương:** InfluxQL. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giải thích một truy vấn InfluxQL có thể chạy ở InfluxDB 1.x, 2.x và 3.x đến mức nào, qua endpoint nào, trên mô hình dữ liệu nào và với giới hạn gì. Trọng tâm là **phạm vi hỗ trợ và tương thích theo thế hệ**, không phải dạy lại toàn bộ cú pháp InfluxQL hay đi sâu vào Flux/SQL.

## 1. Vì sao cùng một câu InfluxQL có thể chạy ở nơi này nhưng lỗi ở nơi khác?

Một dashboard cũ gửi:

```sql
SELECT MEAN("temperature_c")
FROM "sensors"."autogen"."room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

Trên InfluxDB OSS 1.x, đây là truy vấn InfluxQL tự nhiên: database là `sensors`, retention policy là `autogen`, measurement là `room_temp`. Khi chuyển sang InfluxDB OSS 2.x, dữ liệu nằm trong **bucket**; truy vấn vẫn có thể chạy qua API tương thích v1 nếu database/retention policy trong truy vấn được ánh xạ tới bucket bằng **DBRP mapping**. Nhưng các câu quản trị như `CREATE DATABASE`, `GRANT` hoặc `SELECT INTO` không được hỗ trợ đầy đủ trong lớp tương thích đó.

Trên InfluxDB 3 Core, InfluxQL tiếp tục tồn tại để hỗ trợ workload cũ, nhưng database và table được tổ chức khác; một số metaquery/cú pháp series chưa được triển khai và giới hạn thời gian truy vấn của Core cũng khác. InfluxDB 3 có SQL là ngôn ngữ truy vấn chính; Flux không còn được hỗ trợ chính thức.

Do đó, **“có InfluxQL” không có nghĩa “mọi câu lệnh InfluxQL 1.x đều hoạt động như cũ”**. Cần xác định đồng thời phiên bản, edition/dịch vụ, data model, endpoint và danh sách feature support.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích InfluxQL là ngôn ngữ truy vấn chuỗi thời gian, khác với SQL quan hệ tổng quát.
- Xác định InfluxQL gốc của InfluxDB 1.x và vai trò tùy chọn của Flux từ 1.8.
- Mô tả lớp tương thích InfluxQL của InfluxDB 2.x, DBRP mapping và những câu lệnh bị giới hạn.
- Phân biệt InfluxDB 3 Core, Enterprise và Cloud về API/query language; hiểu các giới hạn riêng của Core.
- Chọn endpoint, client và ngôn ngữ phù hợp cho metrics, cảm biến, sự kiện và dashboard.
- Lập kế hoạch kiểm tra/migration để không nhầm lỗi cú pháp với lỗi DBRP, quyền hoặc feature chưa được hỗ trợ.

## 2. InfluxQL là gì và nó được thiết kế cho mô hình nào?

InfluxQL (Influx Query Language) là ngôn ngữ truy vấn kiểu SQL, được thiết kế riêng cho dữ liệu chuỗi thời gian trong InfluxDB. Nó có các khái niệm như measurement, field, tag, timestamp, time range, aggregate theo cửa sổ và metadata query. Dáng vẻ giống SQL giúp người dùng quen SELECT, WHERE, GROUP BY, nhưng InfluxQL **không phải SQL tổng quát** và không nên giả định có mọi khả năng của hệ quản trị quan hệ.

Ví dụ truy vấn một giờ dữ liệu cảm biến:

```sql
SELECT MEAN("temperature_c")
FROM "room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

Ý nghĩa:

- `FROM` chọn measurement (trên 3.x, table tương ứng).
- `WHERE` giới hạn thời gian và các chiều dữ liệu.
- `MEAN()` tính trung bình field trong từng nhóm.
- `GROUP BY time(5m)` gom các điểm thành cửa sổ 5 phút.
- Tag `site` chia kết quả theo địa điểm.

Điểm khác biệt cốt lõi giữa các thế hệ không nằm ở việc viết hoa `SELECT` hay tên hàm. Nó nằm ở **data model và execution surface**:

| Thành phần | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| Đơn vị lưu trữ cấp cao | Database + retention policy (RP) | Bucket (gộp database và RP) | Database |
| Measurement | Measurement | Measurement trong bucket | Table |
| Query language chính | InfluxQL | Flux trong API/query experience v2; InfluxQL qua compatibility | SQL; InfluxQL cho workload time-series/legacy |
| API InfluxQL quen thuộc | `/query` | `/query` v1 compatibility | `/query` compatibility và `/api/v3/query_influxql` native |
| Khả năng quản trị bằng InfluxQL | Rộng theo mô hình 1.x | Rất hạn chế | Phụ thuộc implementation; không xem như 1.x admin language |

## 3. InfluxDB 1.x: InfluxQL là ngôn ngữ gốc

### 3.1. Phạm vi native

Trong InfluxDB OSS/Enterprise 1.x, InfluxQL là ngôn ngữ truy vấn gốc. CLI `influx` mở shell InfluxQL; HTTP query API `/query` nhận câu truy vấn qua tham số `q` và database qua `db`. Người vận hành dùng InfluxQL để:

- Đọc điểm đo: `SELECT`, lọc theo field/tag/time, aggregate, selector, `GROUP BY time()`.
- Khám phá schema: `SHOW DATABASES`, `SHOW RETENTION POLICIES`, `SHOW MEASUREMENTS`, `SHOW TAG KEYS`, `SHOW FIELD KEYS`, `SHOW SERIES`.
- Quản lý dữ liệu theo khả năng và quyền của bản triển khai: `CREATE DATABASE`, `CREATE RETENTION POLICY`, `DROP`, `DELETE`.
- Chuyển/ghi kết quả truy vấn trong cùng InfluxDB bằng `SELECT ... INTO` khi phù hợp.
- Khai báo continuous query (CQ) để downsample/rollup dữ liệu theo lịch.
- Quản lý user/permission bằng các câu lệnh tương ứng nếu authentication được bật và danh tính có quyền.

Những lệnh quản trị/xóa có tác động dữ liệu; không chạy trong shell production chỉ để “thử cú pháp”. Quyền user và cấu hình server có thể giới hạn lệnh thực tế.

### 3.2. Endpoint và CLI

Ví dụ truy vấn qua CLI:

```bash
influx -host localhost -port 8086
```

Trong shell:

```sql
USE "sensors"
SELECT MEAN("temperature_c")
FROM "autogen"."room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

Ví dụ gọi HTTP API v1:

```bash
curl --get 'http://localhost:8086/query' \
  --data-urlencode 'db=sensors' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "autogen"."room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

Nếu authentication bật, request phải cung cấp credential theo cấu hình server. Đừng đưa password thật vào shell history hoặc log.

### 3.3. Flux xuất hiện trong 1.x không làm InfluxQL biến mất

Từ **InfluxDB 1.8+**, Flux được đóng gói cùng server nhưng **tắt mặc định**; có thể bật bằng `flux-enabled = true` trong `[http]` của `influxdb.conf`. Flux ở 1.8+ là hướng truy vấn bổ sung, implementation read-only và không ghi dữ liệu trở lại InfluxDB. InfluxQL vẫn là ngôn ngữ gốc và tiếp tục được dùng rộng rãi.

Không nên kết luận “InfluxDB 1.x chỉ có InfluxQL” nếu đang làm việc với 1.8+; cũng không nên kết luận “Flux luôn sẵn sàng” nếu endpoint chưa bật. Kiểm tra phiên bản và cấu hình thực tế trước khi chọn client/query language.

## 4. InfluxDB 2.x: InfluxQL là lớp tương thích với mô hình bucket

### 4.1. Vì sao cần DBRP mapping?

InfluxQL được thiết kế cho data model 1.x:

```text
database + retention policy + measurement
```

InfluxDB 2.x dùng bucket thay thế database và RP. Để tiếp tục dùng InfluxQL, hệ thống tạo ánh xạ:

```text
DBRP (database + retention policy)  ─────►  bucket
```

Ví dụ:

| InfluxQL name | Bucket thực |
|---|---|
| `sensors.autogen` | `bucket-sensors-prod` |
| `sensors.archive` | `bucket-sensors-archive` |

Truy vấn legacy vẫn ghi `sensors.autogen.room_temp`, nhưng server dùng mapping để tìm bucket tương ứng. Nếu mapping thiếu/sai, lỗi có thể trông giống measurement không tồn tại dù dữ liệu đang có trong bucket.

### 4.2. Kiểm tra và tạo DBRP mapping

Với InfluxDB OSS 2.10, dùng CLI `influx`:

```bash
influx v1 dbrp list
```

Tạo mapping cho một bucket chưa được ánh xạ:

```bash
influx v1 dbrp create \
  --db sensors \
  --rp autogen \
  --bucket-id BUCKET_ID \
  --default
```

`BUCKET_ID` phải được thay bằng ID thật của bucket; CLI cần organization và token có quyền quản trị mapping. Một DBRP combination chỉ ánh xạ tới một bucket. Không dùng tên ví dụ như ID thật.

Một số trường hợp InfluxDB 2.10 tự tạo mapping:

- Ghi qua endpoint tương thích v1 `/write`.
- Nâng cấp từ InfluxDB 1.x lên 2.10 theo quy trình hỗ trợ.
- Tạo bucket có virtual DBRP mapping.

Virtual DBRP mapping chỉ đọc; nếu cần thay đổi ánh xạ, tạo explicit mapping. Dù hệ thống có tự tạo mapping, vẫn nên chạy `influx v1 dbrp list` để xác nhận đúng database/RP/bucket thay vì đoán theo tên.

### 4.3. API InfluxQL tương thích v1

Trong InfluxDB 2.x, InfluxQL query đi qua **`/query` compatibility endpoint**, không phải endpoint Flux `/api/v2/query`.

```bash
curl --get 'http://localhost:8086/query' \
  --header 'Authorization: Token YOUR_API_TOKEN' \
  --data-urlencode 'db=sensors' \
  --data-urlencode 'rp=autogen' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

`db` và `rp` xác định DBRP mapping; `q` là câu InfluxQL đã URL-encode. Endpoint mặc định trả JSON; có thể yêu cầu CSV bằng header `Accept: application/csv`. Token phải có quyền đọc bucket đích.

InfluxDB 2.x cũng có InfluxQL shell tương thích:

```bash
influx v1 shell
```

Điểm cần nhớ: **`/api/v2/query` là Flux query API**, còn **`/query` là InfluxQL compatibility API**. Gửi InfluxQL vào Flux endpoint hoặc gửi Flux script vào `/query` là nhầm giao thức, không phải lỗi câu truy vấn.

### 4.4. Tập câu lệnh InfluxQL được hỗ trợ trong OSS 2.x

Theo bảng hỗ trợ InfluxDB OSS 2.x hiện hành, tập lệnh gồm:

| Câu lệnh | Trạng thái | Ý nghĩa thực tế |
|---|---|---|
| `SELECT` | Hỗ trợ, **read-only** | Truy vấn dữ liệu từ bucket đã có DBRP mapping |
| `SHOW DATABASES` | Hỗ trợ | Liệt kê tên database tương thích |
| `SHOW SERIES` | Hỗ trợ | Khám phá series |
| `SHOW MEASUREMENTS` | Hỗ trợ | Liệt kê measurement |
| `SHOW TAG KEYS` / `SHOW FIELD KEYS` | Hỗ trợ | Khám phá tag/field key |
| `SHOW SERIES EXACT CARDINALITY` | Hỗ trợ | Truy vấn cardinality exact theo hỗ trợ của phiên bản |
| `SHOW TAG KEY CARDINALITY` / `SHOW FIELD KEY CARDINALITY` | Hỗ trợ | Thống kê cardinality key |
| `EXPLAIN ANALYZE` | Hỗ trợ | Phân tích kế hoạch/thực thi query |
| `DELETE` | Hỗ trợ, **xóa dữ liệu** | Không dùng như query read thông thường |
| `DROP MEASUREMENT` | Hỗ trợ, **xóa dữ liệu** | Có tác động phá hủy |
| `SELECT INTO` | Không hỗ trợ | Không dùng InfluxQL để chuyển kết quả query sang measurement khác |
| `CREATE`, `ALTER` | Không hỗ trợ | Quản lý bucket/resource bằng API/UI/CLI v2 |
| `GRANT`, `REVOKE`, `KILL` | Không hỗ trợ | Dùng authorization/API và công cụ quản trị v2 |
| `SHOW SERIES CARDINALITY` | Không hỗ trợ | Dùng các metaquery được hỗ trợ hoặc công cụ phù hợp |
| `DROP` khác | Hỗ trợ giới hạn | Không giả định mọi biến thể `DROP` của 1.x đều chạy |

Hai ngoại lệ quan trọng: `DELETE` và `DROP MEASUREMENT` vẫn có thể xóa dữ liệu; còn `SELECT` là read-only. Vì vậy, gọi compatibility API là “chỉ đọc hoàn toàn” sẽ không chính xác.

### 4.5. Flux vẫn là lựa chọn chính trong 2.x

InfluxDB OSS 2.x dùng Flux làm query language chính trong `/api/v2/query`, Data Explorer và nhiều task/processing workflow. InfluxQL giữ vai trò chuyển tiếp cho dashboard, client và ứng dụng cũ. Hai ngôn ngữ không dùng cùng endpoint và không có cùng feature set.

Nếu một ứng dụng mới cần join nhiều bảng/nguồn, biến đổi dữ liệu phức tạp hoặc workflow Flux, hãy thiết kế theo Flux API của 2.x thay vì cố ép câu truy vấn thành InfluxQL. Nếu đang giữ hệ thống InfluxDB 1.x và muốn nâng cấp từng bước, compatibility endpoint giúp giữ một phần truy vấn legacy trong thời gian chuyển đổi.

## 5. InfluxDB 3.x: InfluxQL vẫn có, nhưng SQL là ngôn ngữ chính

### 5.1. Phạm vi sản phẩm 3.x

Các sản phẩm InfluxDB 3 hiện hỗ trợ **SQL và InfluxQL**. Flux không được hỗ trợ chính thức trên các sản phẩm 3.x. API surface khác nhau theo sản phẩm:

| Sản phẩm | Ngôn ngữ query | API/compatibility cần lưu ý |
|---|---|---|
| InfluxDB 3 Core | SQL và InfluxQL | Có native v3 query APIs và endpoint tương thích v1 |
| InfluxDB 3 Enterprise | SQL và InfluxQL | Native v3 APIs; hướng triển khai production nhiều node/HA |
| InfluxDB 3 Cloud | SQL và InfluxQL | Managed, dựa trên Enterprise; có native v3 APIs |
| InfluxDB Cloud Serverless | SQL và InfluxQL | Dùng endpoint tương thích v1/v2; không có native v3 write API |
| InfluxDB Cloud Dedicated / Clustered | SQL và InfluxQL | Xem API surface và feature matrix của dịch vụ/phiên bản cụ thể |

Không suy ra rằng mọi sản phẩm mang tên “InfluxDB 3” có cùng endpoint, giới hạn query, tính năng quản trị hay mô hình vận hành. Khi chọn client, kiểm tra sản phẩm cụ thể trước.

### 5.2. Data model 1.x được chuyển nghĩa như thế nào?

InfluxQL 1.x dùng ba thành phần:

```text
database + retention policy + measurement
```

Trong InfluxDB 3 Core, mapping về data model là:

```text
database 1.x + retention policy 1.x  ─►  database 3
measurement 1.x                       ─►  table 3
```

Do đó, khi truy vấn InfluxQL trên 3.x:

- `FROM` vẫn trỏ tới tên measurement legacy, nhưng đối tượng vật lý tương ứng là table.
- Không có RP riêng theo mô hình 1.x trong query target; DBRP cũ được hợp nhất thành database.
- Tên database và table cần được xác định theo quy trình migration/ingest của 3.x, không tự ghép `db.rp.measurement` như thể engine vẫn là 1.x.

Ví dụ query trên InfluxDB 3 Core:

```sql
SELECT MEAN("temperature_c")
FROM "room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

Chọn database qua CLI/API, thay vì dựa vào RP qualifier của 1.x:

```bash
influxdb3 query \
  --database sensors \
  --language influxql \
  'SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

### 5.3. API query của InfluxDB 3

InfluxDB 3 có native endpoint:

- `GET`/`POST /api/v3/query_influxql` để chạy InfluxQL.
- `GET`/`POST /api/v3/query_sql` để chạy SQL.

Request chỉ rõ database (`db`) và query (`q`). Ví dụ:

```bash
curl --get 'http://localhost:8181/api/v3/query_influxql' \
  --header 'Authorization: Bearer DATABASE_TOKEN' \
  --data-urlencode 'db=sensors' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h'
```

Endpoint tương thích v1 `/query` vẫn có sẵn trong Core để hỗ trợ client/integration cũ. Với compatibility endpoint, InfluxDB 3 yêu cầu token; có thể dùng `Authorization: Bearer` hoặc `Authorization: Token`. Nếu client cũ chỉ hỗ trợ Basic auth, InfluxDB 3 kiểm tra phần password như token và bỏ qua username. Không nhầm password của user 1.x với password tài khoản thực trong 3.x.

### 5.4. Giới hạn InfluxQL trong InfluxDB 3 Core

InfluxQL đang được tái kiến trúc để chạy trên storage engine 3; quá trình này còn tiếp diễn. Không được coi toàn bộ feature set của InfluxDB 1.x là có sẵn trong Core.

Theo feature support của InfluxDB 3 Core hiện hành:

- `SLIMIT` và `SOFFSET` chưa được hỗ trợ.
- Các metaquery như `SHOW DATABASES`, `SHOW RETENTION POLICIES`, `SHOW MEASUREMENTS`, `SHOW SERIES`, `SHOW TAG KEYS`, `SHOW TAG VALUES`, `SHOW FIELD KEYS` và các metaquery cardinality được liệt kê là chưa hỗ trợ.
- Một số hàm và biến thể truy vấn đang được triển khai; cần kiểm tra bảng feature support thay vì giả định tên hàm có trong reference nghĩa là bản đang chạy hỗ trợ mọi cách kết hợp.
- Query time range của **Core** hiện bị giới hạn xấp xỉ 72 giờ (cho cả dữ liệu gần và lịch sử) theo tài liệu Core hiện hành. Đây là giới hạn sản phẩm Core, không phải quy tắc chung cho mọi sản phẩm InfluxDB 3; Enterprise có khả năng truy vấn lịch sử dài hơn với compaction.

Vì vậy, một dashboard 1.x dựa vào `SHOW MEASUREMENTS`, `SHOW TAG KEYS`, `SLIMIT` hoặc truy vấn nhiều ngày cần được kiểm tra trước khi chuyển sang Core. Không chỉ test một câu `SELECT` đơn giản rồi kết luận tương thích đầy đủ.

### 5.5. Vì sao SQL là lựa chọn chính ở 3.x?

SQL trong InfluxDB 3 được xây trên Apache DataFusion và có khả năng truy vấn quan hệ rộng hơn InfluxQL, bao gồm joins, unions và window functions. InfluxQL vẫn hữu ích cho workload time-series cũ và client cần giữ cú pháp quen thuộc, nhưng không cung cấp toàn bộ khả năng query của SQL.

Ví dụ cùng một mục tiêu tính trung bình theo cửa sổ:

**InfluxQL:**

```sql
SELECT MEAN("temperature_c")
FROM "room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

**SQL:**

```sql
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  site,
  avg(temperature_c) AS avg_temperature
FROM room_temp
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, site
ORDER BY 1, site
```

Đây là hai biểu diễn của một bài toán, không phải hai ngôn ngữ có thể thay thế từng ký tự. SQL dùng tên hàm, biểu thức thời gian, quy tắc grouping và alias theo SQL engine; cần kiểm thử kết quả/độ chính xác khi chuyển query.

## 6. Ma trận khác biệt theo thế hệ

| Năng lực | InfluxDB 1.x | InfluxDB 2.x OSS/Cloud TSM | InfluxDB 3.x |
|---|---|---|---|
| InfluxQL native | Có, là ngôn ngữ gốc | Không phải query engine/data model gốc; chạy qua v1 compatibility | Có, cùng SQL |
| Flux | 1.8+ có thể bật; tắt mặc định; read-only | Ngôn ngữ chính trong v2 | Không được hỗ trợ chính thức |
| SQL | Không phải query language chính | Không phải query language chính | Ngôn ngữ query chính |
| Query endpoint | `/query` | `/query` v1 compatibility | `/api/v3/query_influxql` và `/query` compatibility |
| Data model | Database + RP + measurement | Bucket, cần DBRP mapping cho InfluxQL | Database + table |
| `SELECT` | Đọc dữ liệu; có thể kết hợp `INTO` trong 1.x | `SELECT` read-only | Có, nhưng feature/function coverage đang hoàn thiện |
| `SELECT INTO` | Có trong native 1.x | Không hỗ trợ qua InfluxQL compatibility | Không coi là khả năng tương thích 1.x; dùng API/SQL/workflow phù hợp |
| `CREATE DATABASE` / `CREATE RETENTION POLICY` | Có trong native 1.x theo quyền | Không hỗ trợ qua InfluxQL compatibility; dùng bucket API/CLI | Dùng API/CLI quản trị database, không giả định câu DDL 1.x |
| `GRANT` / `REVOKE` qua InfluxQL | Có trong native 1.x theo auth model | Không hỗ trợ qua InfluxQL compatibility | Quyền theo sản phẩm/edition và API auth, không dùng InfluxQL 1.x để quản trị |
| `SHOW ...` metaqueries | Hỗ trợ nhiều nhóm | Chỉ một tập đã công bố | Core hiện có giới hạn lớn ở metaqueries |
| Client v1 cũ | Tự nhiên, cùng API model | Có thể dùng compatibility endpoint nếu query/operation nằm trong tập hỗ trợ | Có thể dùng v1 compatibility API, nhưng phải kiểm tra model/auth/features |
| Giới hạn query lịch sử | Theo engine/thiết lập 1.x | Theo bucket, workload và query engine v2 | Core có cửa sổ khoảng 72 giờ; Enterprise/Cloud cần xem edition/service |

**Đừng lấy cột “InfluxQL supported” làm câu trả lời duy nhất.** Một hệ thống có thể chạy `SELECT` nhưng thất bại ở `CREATE`, `SHOW`, `SELECT INTO`, query metadata hoặc authentication.

## 7. Chọn ngôn ngữ và endpoint cho từng loại workload

| Nhu cầu | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| Giữ dashboard InfluxQL hiện có | Dùng native InfluxQL | Dùng `/query` + DBRP mapping; kiểm tra câu lệnh có được hỗ trợ | Dùng `/query` compatibility hoặc `/api/v3/query_influxql`; audit feature support |
| Query metrics/cảm biến theo time window | InfluxQL phù hợp | Flux là lựa chọn native; InfluxQL dùng cho tương thích | SQL cho khả năng query rộng; InfluxQL cho truy vấn time-series legacy |
| Join dữ liệu từ nhiều nguồn/bảng | Không phải thế mạnh của InfluxQL | Flux hỗ trợ composition/join theo khả năng Flux | SQL/DataFusion phù hợp hơn |
| Rollup/downsample | CQ hoặc pipeline ngoài | Flux task hoặc pipeline; không dựa vào InfluxQL `SELECT INTO` | SQL/Processing Engine/workflow phù hợp theo edition |
| Quản trị database, retention, user | Native API/InfluxQL 1.x | UI/API/CLI v2 | API/CLI theo sản phẩm 3.x |
| Di chuyển từ 1.x | Không cần | DBRP mapping + kiểm tra compatibility | Migration model DB/table và chuyển query |

Quy tắc lựa chọn:

1. **Hệ thống 1.x đang ổn định:** giữ InfluxQL nếu query, CQ, Kapacitor và client đang phụ thuộc vào nó; không cần migration chỉ vì có phiên bản mới.
2. **Dùng 2.x:** dùng Flux cho tính năng native của 2.x; dùng InfluxQL compatibility để giữ dashboard/client cũ trong phạm vi hỗ trợ, với DBRP mapping đã xác minh.
3. **Dùng 3.x:** ưu tiên SQL cho ứng dụng mới và query phức tạp; giữ InfluxQL khi nó đáp ứng workload legacy và feature set của edition cụ thể.
4. **Có Flux queries khi chuyển sang 3.x:** lập kế hoạch chuyển sang SQL hoặc InfluxQL; Flux không được hỗ trợ chính thức trên 3.x.

## 8. Quy trình đánh giá tương thích trước khi nâng cấp

### 8.1. Lập inventory truy vấn

Thu thập từ dashboard, ứng dụng, alert, cron, script, CLI và thư viện client:

- Câu `SELECT` và function đang dùng.
- `GROUP BY time()`, `fill()`, `SLIMIT`, `SOFFSET`, regular expression và subquery.
- Metaquery `SHOW ...`.
- Lệnh ghi/quản trị như `SELECT INTO`, CQ, `CREATE`, `DROP`, `DELETE`, `GRANT`, `REVOKE`.
- Endpoint, authentication scheme, database/RP hoặc bucket.
- Khoảng thời gian truy vấn lớn nhất và yêu cầu historical backfill.

Không chỉ grep source code. Dashboard/alert thường chứa InfluxQL trong JSON export, biến template hoặc cấu hình của hệ thống ngoài repository.

### 8.2. Phân loại theo rủi ro

| Nhóm | Câu hỏi | Cách xử lý |
|---|---|---|
| Read query cơ bản | `SELECT`, `WHERE`, `GROUP BY time()` có được hỗ trợ? | Chạy trên target version, so sánh số dòng và giá trị |
| Function | Function và cách kết hợp có trong feature matrix? | Kiểm thử từng function với dữ liệu đại diện |
| Metadata | `SHOW MEASUREMENTS`, `SHOW TAG KEYS` có chạy? | Thay bằng API/SQL metadata nếu cần |
| Write/DDL | `SELECT INTO`, CQ, `CREATE`, `GRANT` có tương thích? | Chuyển sang API/CLI/workflow target |
| DBRP | Database/RP cũ ánh xạ đúng bucket? | Kiểm tra DBRP list và default RP |
| Client | Client cũ có gọi đúng endpoint/auth? | Test phiên bản thư viện và HTTP trace |
| Time range | Query lịch sử có vượt giới hạn Core/service? | Chọn edition phù hợp hoặc thiết kế downsample/partition |

### 8.3. So sánh kết quả, không chỉ so sánh status

Với một tập dữ liệu kiểm thử giống nhau, chạy query trên nguồn và đích, sau đó so sánh:

- Số series/measurement/table và số dòng trả về.
- Timestamp đầu/cuối, timezone và precision.
- Aggregate theo cửa sổ, quy tắc bucket boundary và `fill`.
- Giá trị NULL/missing, kiểu field và alias.
- Kết quả với dữ liệu đến muộn hoặc khoảng thời gian rỗng.
- Quyền truy cập và lỗi khi query database không được cấp.

Một query trả HTTP 200 không bảo đảm ý nghĩa kết quả giống bản cũ. Query có thể chạy nhưng mapping nhầm bucket, time range khác hoặc hàm được diễn giải khác.

## 9. Lab: một query qua ba thế hệ

**Mục đích:** So sánh đường truy vấn và ranh giới tương thích; không yêu cầu cài ba server trên cùng máy. Các lệnh chỉ chạy khi bạn có instance lab tương ứng và credential có quyền đọc. Tên database, bucket ID và token trong ví dụ phải thay bằng giá trị thật của môi trường lab.

### 9.1. InfluxDB OSS 1.x

Giả sử database `sensors`, RP `autogen`, measurement `room_temp` đã có dữ liệu:

```bash
influx -host localhost -port 8086
```

```sql
USE "sensors"
SELECT MEAN("temperature_c")
FROM "autogen"."room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

Hoặc gọi HTTP `/query` với `db=sensors`. Đây là mô hình native, không cần DBRP mapping.

### 9.2. InfluxDB OSS 2.x

Giả sử bucket `bucket-sensors` chứa cùng measurement. Xác minh mapping:

```bash
influx v1 dbrp list --db sensors
```

Nếu chưa có mapping, tạo DBRP với ID bucket thật:

```bash
influx v1 dbrp create \
  --db sensors \
  --rp autogen \
  --bucket-id YOUR_BUCKET_ID \
  --default
```

Sau đó query qua `/query`:

```bash
curl --get 'http://localhost:8086/query' \
  --header 'Authorization: Token YOUR_API_TOKEN' \
  --data-urlencode 'db=sensors' \
  --data-urlencode 'rp=autogen' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

Nếu mapping đúng nhưng truy vấn vẫn lỗi, kiểm tra quyền token, bucket, endpoint, câu lệnh có nằm trong subset hỗ trợ và response body. Không gửi câu `SELECT INTO` hoặc `CREATE DATABASE` vào compatibility API rồi kỳ vọng semantics của 1.x.

### 9.3. InfluxDB 3 Core

Giả sử database 3.x là `sensors`, table là `room_temp`. Dùng CLI:

```bash
influxdb3 query \
  --database sensors \
  --language influxql \
  'SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

Hoặc dùng native endpoint `/api/v3/query_influxql` với `db=sensors`, `q=...` và token. Nếu client cũ chỉ biết `/query`, thử v1 compatibility endpoint nhưng phải kiểm tra token/auth và feature support.

Thử thêm một metaquery mà dashboard 1.x có thể đang sử dụng:

```sql
SHOW MEASUREMENTS
```

Trên InfluxDB 1.x, lệnh này được hỗ trợ. Trên InfluxDB 3 Core hiện hành, metaquery này chưa được hỗ trợ theo feature matrix; dùng SQL `SHOW TABLES` hoặc cơ chế metadata phù hợp thay thế. Không lấy việc `SELECT` chạy thành công làm bằng chứng toàn bộ InfluxQL đã tương thích.

## 10. Các lỗi thường gặp khi chuyển thế hệ

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Query báo measurement/database không tồn tại trên 2.x | DBRP mapping thiếu/sai hoặc default RP khác | `influx v1 dbrp list`; xác minh bucket ID, db, rp và default |
| `SELECT` chạy nhưng `SELECT INTO` lỗi trên 2.x | InfluxQL compatibility không hỗ trợ `SELECT INTO` | Dùng Flux/task hoặc pipeline phù hợp của v2 |
| `CREATE DATABASE`/`GRANT` lỗi trên 2.x | Đây là lệnh quản trị 1.x không được compatibility API hỗ trợ | Dùng UI/API/CLI v2 cho bucket và authorization |
| Dashboard dùng `/api/v2/query` nhưng gửi InfluxQL | Gửi sai query language/endpoint | InfluxQL đi `/query`; Flux đi `/api/v2/query` |
| Client 1.x kết nối 3.x nhưng auth thất bại | Client dùng Basic auth với password người dùng cũ | V1 compatibility của 3.x yêu cầu token ở password hoặc dùng Bearer/Token header |
| `SHOW MEASUREMENTS` chạy ở 1.x nhưng lỗi ở Core | Metaquery chưa hỗ trợ trong InfluxDB 3 Core | Dùng SQL metadata (`SHOW TABLES`) hoặc API phù hợp |
| `SLIMIT`/`SOFFSET` lỗi trên Core | Feature chưa được triển khai | Sửa query/đổi SQL; kiểm tra feature matrix của bản hiện tại |
| Query lịch sử vài ngày lỗi/truncated trên Core | Giới hạn query time range khoảng 72h | Xem edition/service; Core không thay thế Enterprise cho mọi workload lịch sử dài |
| Flux query không chạy trên 3.x | Flux không được hỗ trợ chính thức | Chuyển Flux sang SQL hoặc InfluxQL; không chỉ đổi URL endpoint |
| Query trả kết quả nhưng số liệu khác | Mapping sai, time range/precision/fill/grouping khác | So sánh DB/RP/bucket, timestamps, group windows và sample values |
| Một số hàm chạy ở 1.x nhưng lỗi ở Core | InfluxQL 3 đang được tái triển khai; coverage chưa hoàn tất | Kiểm tra function support đúng release và chuyển sang SQL khi cần |

## 11. Bài tập củng cố

### Bài 1 — Chọn endpoint

Một ứng dụng dùng InfluxDB OSS 2.x gửi câu `SELECT MEAN(value) FROM cpu` tới `/api/v2/query` và nhận lỗi parse. Vì sao?

**Đáp án:** `/api/v2/query` là Flux query API. InfluxQL compatibility query dùng `/query` với DBRP mapping và tham số `db`, `q`. Sửa endpoint không đủ nếu DBRP mapping hoặc quyền bucket còn thiếu.

### Bài 2 — Vì sao `SELECT INTO` không chạy trên 2.x?

Một script 1.x dùng `SELECT ... INTO` để downsample dữ liệu. Sau khi chuyển sang 2.x, query bị từ chối. Hãy giải thích và nêu hướng thay thế.

**Đáp án:** InfluxQL compatibility của OSS 2.x không hỗ trợ `SELECT INTO`; `SELECT` chỉ read-only. Dùng Flux task hoặc pipeline/API thích hợp để tính và ghi dữ liệu tổng hợp. Không nhầm việc `SELECT` truy vấn được với việc InfluxQL hỗ trợ mọi thao tác ghi.

### Bài 3 — DBRP mapping

Bucket `prod_metrics` có ID `abc123`. Ứng dụng cũ truy vấn `metrics.autogen.cpu`. Cần mapping nào?

**Đáp án:** DBRP `database=metrics`, `retention_policy=autogen`, `bucketID=abc123`; đánh dấu default nếu đây là RP mặc định của database `metrics`. Xác minh bằng `influx v1 dbrp list`.

### Bài 4 — InfluxDB 3 Core

Một dashboard cần `SHOW MEASUREMENTS`, `SLIMIT 10` và truy vấn dữ liệu 14 ngày. Có thể kết luận Core tương thích với dashboard chỉ vì một query `SELECT` ngắn chạy được không?

**Đáp án:** Không. Core hiện không hỗ trợ `SHOW MEASUREMENTS` và `SLIMIT`; query range khoảng 72 giờ. Cần thay metadata query bằng SQL/API, điều chỉnh logic series limit và xem xét Enterprise/service phù hợp cho lịch sử 14 ngày. Kiểm tra lại feature matrix theo release trước triển khai.

### Bài 5 — Lựa chọn ngôn ngữ

Một dự án mới dùng InfluxDB 3, cần join metric với bảng tham chiếu thiết bị và tạo cửa sổ thời gian. Nên ưu tiên InfluxQL hay SQL?

**Đáp án:** Ưu tiên SQL vì engine SQL/DataFusion hỗ trợ joins, unions, window functions và query quan hệ rộng hơn. InfluxQL phù hợp nếu muốn giữ query time-series legacy và feature set đủ dùng.

### Bài 6 — Flux khi chuyển từ 2.x sang 3.x

Một nhóm đang dùng Flux trên InfluxDB OSS 2.x và dự định chuyển sang InfluxDB 3 Core. Có thể giữ nguyên Flux script và chỉ đổi host?

**Đáp án:** Không. Flux không được hỗ trợ chính thức trong InfluxDB 3. Phải phân loại từng script và chuyển sang SQL hoặc InfluxQL; kiểm thử kết quả, cửa sổ thời gian, join, aggregate và alert trước cutover.

## 12. Checklist trước khi chọn InfluxQL

- [ ] Đã xác định chính xác phiên bản và edition/service: 1.x, 2.x OSS/Cloud TSM hay sản phẩm 3.x.
- [ ] Đã chọn đúng query endpoint: `/query`, `/api/v2/query`, `/api/v3/query_influxql` hoặc `/api/v3/query_sql`.
- [ ] Với 2.x, DBRP mapping đã tồn tại, đúng database/RP/bucket và default.
- [ ] Đã kiểm tra câu lệnh trong danh sách supported/unsupported, đặc biệt `SELECT INTO`, DDL, `SHOW`, `SLIMIT`, `SOFFSET`.
- [ ] Đã xác minh function coverage, query time range và semantics của `GROUP BY time()`, `fill`, timestamp.
- [ ] Client/integration đang dùng đúng authentication scheme và có quyền trên database/bucket.
- [ ] Đã test readback trên dữ liệu đại diện và so sánh kết quả với hệ thống cũ.
- [ ] Đã lập kế hoạch chuyển Flux sang SQL/InfluxQL nếu đích là InfluxDB 3.
- [ ] Đã ghi nhận giới hạn của edition/service và kiểm tra lại khi nâng cấp phiên bản.

## 13. Ghi nhớ và tài liệu tham khảo

- **InfluxDB 1.x:** InfluxQL là ngôn ngữ gốc. Flux được thêm từ 1.8+, tắt mặc định và read-only.
- **InfluxDB 2.x:** dữ liệu nằm trong bucket; InfluxQL hoạt động qua v1 compatibility API và DBRP mapping. Đây là tập lệnh giới hạn, không phải InfluxQL 1.x đầy đủ.
- **InfluxDB 3.x:** SQL là ngôn ngữ chính, InfluxQL được hỗ trợ cho time-series/legacy; Flux không được hỗ trợ chính thức. Core có giới hạn query và feature support riêng.
- **Compatibility là nhiều lớp:** parser, statement support, data model, endpoint, authentication và query limits đều phải tương thích.
- Trước migration, kiểm kê query, function, metadata, DDL/DML, DBRP, client và time range; sau migration phải so sánh kết quả chứ không chỉ kiểm tra HTTP 200.

Tài liệu chính thức:

1. [InfluxDB 1 OSS — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/) — đặc tả và câu lệnh InfluxQL gốc.
2. [InfluxDB 1 OSS — Enable Flux](https://docs.influxdata.com/influxdb/v1/flux/installation/) — Flux trong 1.8+, tắt mặc định và cách bật.
3. [InfluxDB OSS 2.x — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — compatibility API, supported/unsupported statements.
4. [InfluxDB OSS 2.x — Manage DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/) — tạo, liệt kê, virtual và automatic DBRP mappings.
5. [InfluxDB OSS 2.x — InfluxDB 1.x compatibility API](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/) — `/query`, `/write` và các caveat.
6. [InfluxDB 3 — Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — khác biệt Core, Enterprise, Cloud, Serverless và query languages.
7. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL/InfluxQL, CLI/API và giới hạn khoảng thời gian của Core.
8. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — `SLIMIT`, `SOFFSET`, metaqueries và function support.
9. [InfluxDB 3 Core — Query with the v1 HTTP API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/) — endpoint `/query` và xác thực tương thích v1.
10. [InfluxDB 3 Core — Query API](https://docs.influxdata.com/influxdb3/core/api/query-data/) — `/api/v3/query_influxql`, `/api/v3/query_sql` và định dạng kết quả.
