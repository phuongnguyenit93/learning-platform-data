# Khám phá table, column và metadata hệ thống

> **Chương:** SQL cơ bản (3.x). **Phạm vi:** khám phá cấu trúc dữ liệu trong InfluxDB 3 bằng SQL: liệt kê table, xem column, đọc các view trong **information_schema** và nhận biết các system table. Ví dụ dùng InfluxDB 3 Core/Enterprise, database **telemetry**, table **env_sensor**, tag **site**/**device_id** và field **temperature_c**/**humidity_pct**.

Trong InfluxDB 3, cách khám phá schema chuyển sang mô hình SQL quen thuộc: database chứa table, table chứa column. Một measurement trong các thế hệ trước tương ứng với một table; thời gian, tag và field được thể hiện thành các column. Để hiểu dữ liệu trước khi viết truy vấn phân tích, hãy bắt đầu bằng **SHOW TABLES**, tiếp tục với **SHOW COLUMNS**, rồi dùng **information_schema** khi cần lọc, sắp xếp hoặc tự động hóa việc kiểm tra metadata.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả mối quan hệ database, table, column trong InfluxDB 3.
2. Dùng **SHOW TABLES** để liệt kê table trong database và phân biệt table người dùng với object hệ thống.
3. Dùng **SHOW COLUMNS** để xem tên cột, kiểu dữ liệu và khả năng nhận giá trị null.
4. Truy vấn **information_schema.tables**, **information_schema.columns** và các view metadata liên quan.
5. Nhận biết vai trò của schema **iox**, **system** và **information_schema**.
6. Phân biệt dữ liệu time-series do ứng dụng ghi với metadata vận hành do server cung cấp.
7. Dùng **SHOW ALL** và **information_schema.df_settings** để xem cấu hình của phiên query hiện tại.
8. Kết hợp metadata với truy vấn SQL thông thường để kiểm tra schema trước khi phân tích.
9. Nhận diện khác biệt quan trọng giữa metadata SQL của InfluxDB 3 và lệnh khám phá InfluxQL cũ.
10. Xây dựng quy trình khám phá schema an toàn, có thể lặp lại trong CLI, HTTP API và ứng dụng.

## 2. Mô hình dữ liệu InfluxDB 3

InfluxDB 3 tổ chức dữ liệu theo ba cấp:

```mermaid
flowchart TD
    DB["Database: telemetry"] --> USER["Schema: iox"]
    DB --> SYS["Schema: system"]
    DB --> META["Schema: information_schema"]
    USER --> T["Table: env_sensor"]
    T --> C1["time"]
    T --> C2["site, device_id"]
    T --> C3["temperature_c, humidity_pct"]
    SYS --> S1["queries / parquet_files / caches"]
    META --> M1["tables / columns / views / df_settings"]
```

| Khái niệm InfluxDB 3 | Khái niệm quen thuộc ở InfluxDB 1.x/2.x | Ý nghĩa |
|---|---|---|
| Database | v2 bucket; gần với v1 database + retention policy về phạm vi chứa dữ liệu | Không gian chứa các table |
| Table | Measurement | Nhóm dữ liệu cùng schema |
| Column | Time, tag key hoặc field key | Thuộc tính của mỗi hàng |
| Schema | Nhóm logic các table trong catalog | Phân biệt dữ liệu người dùng và metadata hệ thống |

Một table time-series thường có:

- **time**: timestamp của điểm dữ liệu, có độ chính xác nanosecond.
- **Tag columns**: metadata dạng chuỗi để mô tả nguồn hoặc ngữ cảnh, ví dụ site và device_id.
- **Field columns**: giá trị đo, ví dụ nhiệt độ, độ ẩm, trạng thái hoặc bộ đếm.

Ví dụ bảng cảm biến:

| time | site | device_id | temperature_c | humidity_pct |
|---|---|---|---:|---:|
| 2026-12-07 10:00:00 UTC | hcm | s-01 | 28.4 | 65.2 |
| 2026-12-07 10:00:10 UTC | hcm | s-01 | 28.7 | 64.9 |
| 2026-12-07 10:00:00 UTC | hn | s-03 | 27.8 | 58.4 |

Trong InfluxDB 3, tag và field đều xuất hiện như column khi truy vấn SQL. Metadata kiểu dữ liệu giúp nhận biết cách lưu trữ; đừng mặc định rằng mọi column kiểu chuỗi đều là tag, vì field kiểu string cũng có thể tồn tại.

## 3. Chọn database trước khi khám phá

Các lệnh metadata được thực thi trong ngữ cảnh database cụ thể. Khi dùng CLI, chỉ định database bằng **--database**; khi dùng HTTP API, truyền tham số **db**.

Ví dụ:

```bash
influxdb3 query --database telemetry --token "$INFLUX_TOKEN" "SHOW TABLES"
```

Nếu dùng HTTP Query API, request cũng cần database:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" --header "Authorization: Bearer $INFLUX_TOKEN" --data-urlencode "db=telemetry" --data-urlencode "q=SHOW TABLES" --data-urlencode "format=jsonl"
```

Trong ví dụ, endpoint mặc định của InfluxDB 3 Core là localhost cổng 8181. Môi trường triển khai có thể dùng host, TLS, cổng hoặc token khác. Token phải có quyền query database được chọn; không đưa token thật vào mã nguồn hoặc log.

## 4. SHOW TABLES: liệt kê table trong database

### 4.1 Cú pháp cơ bản

```sql
SHOW TABLES
```

**SHOW TABLES** trả về danh sách table và các object metadata mà catalog hiển thị trong database. Kết quả thường có các cột:

| Column | Ý nghĩa |
|---|---|
| table_catalog | Catalog chứa object |
| table_schema | Schema logic của object |
| table_name | Tên table hoặc view |
| table_type | Loại object, ví dụ BASE TABLE hoặc VIEW |

Ví dụ kết quả rút gọn:

```text
table_catalog | table_schema       | table_name       | table_type
public        | iox                | env_sensor       | BASE TABLE
public        | iox                | device_status    | BASE TABLE
public        | system             | queries          | BASE TABLE
public        | system             | parquet_files    | BASE TABLE
public        | information_schema | tables           | VIEW
public        | information_schema | columns          | VIEW
public        | information_schema | views            | VIEW
public        | information_schema | df_settings      | VIEW
```

Đây là ví dụ minh họa. Danh sách system table và view cụ thể phụ thuộc phiên bản, sản phẩm và cấu hình server.

### 4.2 Phân biệt table dữ liệu với metadata object

Cột **table_schema** cho biết object thuộc nhóm nào:

| table_schema | Vai trò |
|---|---|
| **iox** | Table do người dùng tạo hoặc được tạo từ dữ liệu ingest |
| **system** | Table cung cấp thông tin vận hành của server |
| **information_schema** | View mô tả schema và metadata SQL |

Thông thường, table dữ liệu cảm biến/metrics nằm trong schema **iox**. **system** chứa thông tin về server hoặc quá trình thực thi. **information_schema** chứa các view để tra cứu cấu trúc catalog. Cột **table_type** giúp phân biệt table với view metadata.

Không coi mọi dòng trả về từ **SHOW TABLES** là measurement do Telegraf tạo. Hãy lọc theo **table_schema** và **table_type** trước khi xây dựng danh sách table nghiệp vụ.

### 4.3 Lọc danh sách table bằng information_schema

Khi cần lọc, sắp xếp hoặc kết hợp metadata, dùng view **information_schema.tables**:

```sql
SELECT table_catalog, table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema = 'iox'
ORDER BY table_name;
```

Ví dụ này chỉ liệt kê table dữ liệu trong schema **iox**, không đưa view metadata hoặc system table vào danh sách. Nếu cần rà soát tất cả object, bỏ điều kiện **table_schema**.

### 4.4 Không nhầm SHOW TABLES với InfluxQL SHOW MEASUREMENTS

Trong InfluxDB 3, **SHOW TABLES** là câu lệnh SQL. Nếu gọi CLI ở chế độ InfluxQL, **SHOW MEASUREMENTS** là cú pháp tương ứng để liệt kê measurement. **SHOW TABLES** không phải câu lệnh InfluxQL.

Ví dụ:

```bash
influxdb3 query --language influxql --database telemetry --token "$INFLUX_TOKEN" "SHOW MEASUREMENTS"
```

Khi học SQL 3.x, dùng **SHOW TABLES** và **information_schema.tables**. Không trộn cú pháp của hai query language trong cùng một câu lệnh.

## 5. SHOW COLUMNS: xem cấu trúc một table

### 5.1 Cú pháp

Để xem schema của table **env_sensor**:

```sql
SHOW COLUMNS IN env_sensor
```

Tài liệu InfluxDB 3 cũng minh họa dạng **SHOW COLUMNS FROM table**. Dùng cú pháp được hỗ trợ bởi phiên bản đang triển khai; cả hai dạng đều chỉ định table cần introspect trong tài liệu SQL InfluxDB 3.

Kết quả thường có:

| Column | Ý nghĩa |
|---|---|
| table_catalog | Catalog của table |
| table_schema | Schema của table |
| table_name | Tên table |
| column_name | Tên column |
| data_type | Kiểu dữ liệu theo SQL/DataFusion |
| is_nullable | Column có thể nhận NULL hay không |

Ví dụ:

```text
table_schema | table_name | column_name   | data_type                  | is_nullable
iox          | env_sensor | device_id     | Dictionary(Int32, Utf8)    | YES
iox          | env_sensor | humidity_pct  | Float64                    | YES
iox          | env_sensor | site          | Dictionary(Int32, Utf8)    | YES
iox          | env_sensor | temperature_c | Float64                    | YES
iox          | env_sensor | time          | Timestamp(Nanosecond,None) | NO
```

Tên cột và kiểu trong ví dụ là minh họa cho schema cảm biến. Kết quả thực tế phụ thuộc Line Protocol đã ghi, schema mode và phiên bản server.

### 5.2 Đọc kiểu dữ liệu

Một số kiểu thường gặp:

| Kiểu hiển thị | Diễn giải thường gặp |
|---|---|
| **Timestamp(Nanosecond, None)** | Timestamp độ chính xác nanosecond |
| **Dictionary(Int32, Utf8)** | Chuỗi được biểu diễn qua dictionary encoding; thường gặp ở tag column |
| **Float64** | Số thực 64-bit |
| **Int64** | Số nguyên có dấu 64-bit |
| **UInt64** | Số nguyên không dấu 64-bit |
| **Boolean** | Giá trị true/false |
| **Utf8** hoặc kiểu chuỗi tương ứng | Dữ liệu chuỗi |

InfluxDB 3 dùng kiểu column theo engine truy vấn DataFusion/Arrow. Kiểu dictionary là cách biểu diễn chuỗi hiệu quả, thường gặp với tag. Tuy nhiên, không phân loại tag/field chỉ bằng phỏng đoán tên cột hoặc kiểu chuỗi; đối chiếu schema ingest và định nghĩa table nếu cần phân biệt chính xác.

### 5.3 Đọc is_nullable

**is_nullable** cho biết column có thể nhận giá trị NULL hay không:

- **NO**: schema không cho phép NULL ở column đó.
- **YES**: column có thể không có giá trị trong một hàng.

Trong ví dụ, **time** là **NO**, vì mỗi hàng time-series cần timestamp. Các tag hoặc field khác có thể là **YES** tùy schema và dữ liệu. Khi viết truy vấn, dùng **IS NULL**/**IS NOT NULL** nếu cần kiểm tra giá trị thiếu; không thay NULL bằng 0 hoặc chuỗi rỗng nếu nghiệp vụ không quy định.

## 6. information_schema.columns: truy vấn metadata chi tiết

**SHOW COLUMNS** thuận tiện để xem nhanh một table. Khi cần lọc nhiều table hoặc lấy metadata cho công cụ tự động, truy vấn view **information_schema.columns**.

```sql
SELECT table_catalog, table_schema, table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'env_sensor'
ORDER BY ordinal_position;
```

Các cột metadata có thể bao gồm **ordinal_position**, **numeric_precision** và những thuộc tính bổ sung tùy view/phiên bản. Để xem toàn bộ metadata có sẵn, dùng **SELECT *** trong môi trường khám phá; trong ứng dụng, chọn rõ các cột cần thiết để giảm phụ thuộc vào thay đổi schema.

### 6.1 Liệt kê column của nhiều table

```sql
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
ORDER BY table_name, ordinal_position;
```

Query này giúp lập báo cáo schema cho toàn database. Kết quả được sắp xếp theo table rồi theo thứ tự column. Dùng báo cáo này để phát hiện table thiếu column kỳ vọng, kiểu dữ liệu khác nhau hoặc schema thay đổi giữa các lần ingest.

### 6.2 Tìm column theo tên

```sql
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND column_name = 'temperature_c'
ORDER BY table_name;
```

Query giúp tìm table nào có column **temperature_c**. Đây là cách hữu ích khi hệ thống có nhiều measurement/table và người vận hành chỉ biết tên field cần điều tra.

## 7. Schema, catalog và các view metadata khác

Ngoài **tables** và **columns**, InfluxDB 3 có thể cung cấp các view trong schema **information_schema**, chẳng hạn:

| View | Mục đích |
|---|---|
| **information_schema.tables** | Danh sách table/view và schema |
| **information_schema.columns** | Metadata column và kiểu dữ liệu |
| **information_schema.views** | Thông tin về view |
| **information_schema.schemata** | Danh sách schema trong catalog |
| **information_schema.df_settings** | Các thiết lập session của DataFusion |

Các view khả dụng có thể thay đổi theo phiên bản và sản phẩm. Hãy dùng **SHOW TABLES** để kiểm tra object thực sự được công bố trong database thay vì giả định tất cả bản cài có cùng danh sách.

Ví dụ xem các schema:

```sql
SELECT *
FROM information_schema.schemata
ORDER BY schema_name;
```

Ví dụ xem view metadata:

```sql
SELECT *
FROM information_schema.views
ORDER BY table_name;
```

Khi cần tìm metadata cụ thể, truy vấn view tương ứng thay vì quét dữ liệu time-series. **information_schema** được thiết kế cho introspection; nó không thay thế table dữ liệu **iox**.

## 8. System tables: metadata vận hành của server

Schema **system** cung cấp table nội bộ để xem thông tin vận hành. Tùy bản phát hành InfluxDB 3, có thể thấy các table như:

| System table | Thông tin tiêu biểu |
|---|---|
| **system.queries** | Trạng thái và thông tin truy vấn đã/đang thực thi |
| **system.parquet_files** | Metadata về các Parquet file lưu dữ liệu |
| **system.distinct_caches** | Thông tin cache distinct |
| **system.last_caches** | Thông tin cache last-value |
| **system.processing_engine_plugins** | Metadata plugin của processing engine |
| **system.processing_engine_triggers** | Metadata trigger của processing engine |

Đây là metadata hệ thống, không phải table do cảm biến gửi vào. Không giả định mọi system table có mặt trong mọi sản phẩm hoặc phiên bản; kiểm tra **SHOW TABLES** trước khi query.

### 8.1 Xem lịch sử/trạng thái query

Ví dụ đọc một số query gần đây:

```sql
SELECT id, phase, issue_time, query_type, query_text,
       plan_duration, execute_duration, end2end_duration,
       success, running
FROM system.queries
LIMIT 10;
```

**system.queries** có thể cung cấp thông tin về câu query, thời gian lập kế hoạch/thực thi, trạng thái thành công và trạng thái đang chạy. Schema cụ thể phụ thuộc phiên bản. Đây là dữ liệu vận hành có tính tạm thời; không dùng nó như audit log bền vững hoặc nguồn lịch sử lâu dài.

Một số môi trường triển khai phân tán có thể chỉ hiển thị trạng thái của node/pod đang phục vụ request; kết quả không nhất thiết là góc nhìn toàn cluster. Với điều tra sự cố, kết hợp metadata này với log và công cụ giám sát chính thức của môi trường.

### 8.2 Đọc metadata Parquet

**system.parquet_files** cung cấp metadata về các file Parquet mà engine quản lý. Tùy phiên bản, các column có thể mô tả table, kích thước, số hàng hoặc thông tin file. Trước khi viết query cụ thể, hãy kiểm tra schema:

```sql
SELECT column_name, data_type, is_nullable, ordinal_position
FROM information_schema.columns
WHERE table_schema = 'system'
  AND table_name = 'parquet_files'
ORDER BY ordinal_position;
```

Truy vấn này chỉ rõ schema **system**, tránh nhầm table hệ thống với table người dùng trong **iox**. Sau đó chỉ chọn các column mà phiên bản đang chạy cung cấp. Không dựa vào một tên column từ phiên bản khác nếu chưa xác minh bằng metadata.

## 9. SHOW ALL và cấu hình session

**SHOW ALL** trả về các option của **session query hiện tại**:

```sql
SHOW ALL
```

Có thể truy vấn view tương ứng:

```sql
SELECT name, setting
FROM information_schema.df_settings
ORDER BY name;
```

Ví dụ một số setting DataFusion có thể xuất hiện:

| Setting | Ý nghĩa khái quát |
|---|---|
| **datafusion.catalog.default_catalog** | Catalog mặc định |
| **datafusion.catalog.default_schema** | Schema mặc định |
| **datafusion.catalog.information_schema** | Trạng thái bật/tắt information_schema |
| **datafusion.execution.batch_size** | Kích thước batch xử lý |
| **datafusion.execution.target_partitions** | Số partition mục tiêu cho thực thi |
| **datafusion.execution.time_zone** | Time zone của session |

Giá trị cụ thể phụ thuộc phiên bản, cấu hình và session. **SHOW ALL** không phải bản xuất toàn bộ cấu hình server, không phải danh sách quyền người dùng và không thay thế endpoint quản trị. Dùng nó để hiểu môi trường thực thi SQL mà query hiện tại đang sử dụng.

## 10. Kết hợp khám phá schema với truy vấn dữ liệu

Sau khi biết table và column, có thể viết SQL đọc dữ liệu với tên và kiểu đã xác minh:

```sql
SELECT time, site, device_id, temperature_c, humidity_pct
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
ORDER BY time DESC
LIMIT 100;
```

Quy trình nên là:

1. **SHOW TABLES** để xác định table có tồn tại.
2. **SHOW COLUMNS IN env_sensor** để xác minh column và kiểu.
3. **information_schema.columns** để tự động kiểm tra metadata nếu cần.
4. Sau đó mới viết **SELECT** trên table dữ liệu.

Cách làm này giúp tránh lỗi do tên table/column sai hoặc giả định kiểu dữ liệu không đúng. Đừng dùng **information_schema.columns** như thể nó chứa các điểm nhiệt độ; nó chỉ mô tả schema.

## 11. Khác biệt giữa tag, field và time khi nhìn từ SQL

Trong InfluxDB 3, tag, field và time đều hiện ra dưới dạng column, nhưng vai trò vẫn khác nhau:

| Loại | Cách biểu diễn trong table | Mục đích |
|---|---|---|
| Time | Column **time**, timestamp nanosecond | Thời điểm của point và thứ tự dữ liệu |
| Tag | Column dạng chuỗi/dictionary | Nhận diện nguồn hoặc ngữ cảnh, ví dụ site/device |
| Field | Column giá trị | Metric, sensor reading, trạng thái hoặc thuộc tính đo |

Metadata kiểu dữ liệu giúp phát hiện kiểu thực tế, nhưng một column string có thể là tag hoặc field string. Để hiểu đúng nguồn gốc, đối chiếu cấu hình ghi Line Protocol hoặc định nghĩa table. Không suy ra mọi string đều là tag.

Trong InfluxDB 3 Core, primary key của một hàng được tạo từ timestamp và tag set. Thứ tự tag khi xác định primary key có ý nghĩa với schema table; vì vậy khi khám phá schema, ghi nhận đầy đủ tag column thay vì chỉ nhìn các field số.

## 12. Implicit schema và explicit schema

InfluxDB 3 Core mặc định sử dụng **implicit schema**: table/column có thể được tạo tự động khi dữ liệu được ghi lần đầu. Vì vậy **SHOW TABLES** và **SHOW COLUMNS** rất hữu ích để xem schema thực tế sau ingest.

InfluxDB 3 Enterprise hỗ trợ **explicit schema** theo cấu hình database: table và column được khai báo trước; write tham chiếu table/column chưa khai báo có thể bị từ chối. Khi dùng explicit schema, metadata trở thành cách kiểm tra hợp đồng schema mà hệ thống yêu cầu.

| Chế độ | Hành vi tổng quát |
|---|---|
| Implicit | Table/column được tạo từ dữ liệu ghi vào |
| Explicit | Table/column phải được khai báo theo schema; write phải tuân thủ định nghĩa |

Không giả định mọi InfluxDB 3 deployment đều cho phép cùng một quy trình tạo/sửa schema. Việc khai báo hoặc thay đổi schema là công việc quản trị; bài này tập trung đọc và xác minh metadata hiện có.

## 13. Quy trình khám phá schema cho một table mới

Giả sử Telegraf bắt đầu ghi metric vào database **telemetry**, tạo table **host_metrics**.

### Bước 1 — Liệt kê table

```sql
SHOW TABLES;
```

Xác nhận **host_metrics** xuất hiện trong schema **iox**.

### Bước 2 — Xem column

```sql
SHOW COLUMNS IN host_metrics;
```

Ghi nhận các column như **time**, **host**, **cpu_usage**, **memory_used**. Kiểm tra kiểu timestamp, kiểu tag và kiểu field.

### Bước 3 — Kiểm tra bằng information_schema

```sql
SELECT column_name, data_type, is_nullable, ordinal_position
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'host_metrics'
ORDER BY ordinal_position;
```

Đây là dạng query có thể tích hợp vào quy trình kiểm tra schema tự động.

### Bước 4 — So sánh với kỳ vọng

Ví dụ schema mong đợi:

| Column | Vai trò dự kiến | Kiểu dự kiến |
|---|---|---|
| time | Timestamp | Timestamp nanosecond |
| host | Tag | String/dictionary |
| cpu_usage | Field | Float64 |
| memory_used | Field | Integer hoặc unsigned integer |

Nếu kiểu khác dự kiến, kiểm tra Line Protocol và dữ liệu được gửi. Không tự ép kiểu trong truy vấn để che giấu sai lệch ingest trước khi hiểu nguyên nhân.

### Bước 5 — Chạy truy vấn thử

```sql
SELECT time, host, cpu_usage, memory_used
FROM host_metrics
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY time DESC
LIMIT 20;
```

Nếu query báo column không tồn tại, quay lại bước 2 và 3 để xác minh tên. Nếu không có hàng, kiểm tra khoảng thời gian và pipeline ingest; metadata tồn tại không chứng minh table đã có dữ liệu mới.

## 14. Khám phá metadata qua CLI và HTTP API

### 14.1 CLI

Liệt kê table:

```bash
influxdb3 query --database telemetry --token "$INFLUX_TOKEN" "SHOW TABLES"
```

Xem column:

```bash
influxdb3 query --database telemetry --token "$INFLUX_TOKEN" "SHOW COLUMNS IN env_sensor"
```

Lệnh CLI giúp kiểm tra nhanh trong terminal. Cần dùng token có quyền query phù hợp và chỉ định đúng database.

### 14.2 HTTP Query API

Query metadata bằng SQL qua **/api/v3/query_sql**:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" --header "Authorization: Bearer $INFLUX_TOKEN" --data-urlencode "db=telemetry" --data-urlencode "q=SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = 'iox' AND table_name = 'env_sensor' ORDER BY ordinal_position" --data-urlencode "format=jsonl"
```

**jsonl** phù hợp khi muốn stream kết quả theo từng JSON object. Query API cũng hỗ trợ các format khác như JSON, CSV, pretty và Parquet tùy phiên bản. Khi chỉ cần kiểm tra thủ công, pretty hoặc JSON có thể dễ đọc hơn; khi xử lý dữ liệu lớn, chọn format phù hợp với client.

## 15. Chẩn đoán lỗi khám phá schema

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| **SHOW TABLES** không thấy table mong đợi | Chọn nhầm database hoặc dữ liệu chưa được ghi | Xác nhận **--database**/**db**, kiểm tra ingest |
| Table xuất hiện nhưng không có column mong đợi | Tên field/tag khác hoặc schema chưa được tạo | Chạy **SHOW COLUMNS**, kiểm tra Line Protocol |
| **information_schema.columns** trả rỗng | Sai **table_schema**, **table_name** hoặc database context | Kiểm tra **SHOW TABLES**, lọc đúng schema |
| Nhầm **system** với table dữ liệu | Không xem **table_schema** | Phân biệt **iox**, **system**, **information_schema** |
| **SHOW TABLES** lỗi trong InfluxQL mode | Dùng SQL command trong InfluxQL | Chuyển sang SQL; InfluxQL dùng **SHOW MEASUREMENTS** |
| Column kiểu string nhưng không biết tag hay field | Kiểu dữ liệu không đủ để xác định nguồn gốc | Đối chiếu cấu hình ingest/schema |
| **SHOW ALL** không giống cấu hình server | Đây là session setting của query engine | Dùng công cụ cấu hình/quản trị đúng phạm vi |
| **system.queries** không có lịch sử cũ | Dữ liệu có tính tạm thời hoặc phạm vi node | Dùng logs/monitoring cho lịch sử bền vững |
| Một system table không tồn tại | Khác biệt phiên bản/sản phẩm | Kiểm tra danh sách **SHOW TABLES** hiện tại |

## 16. Bài tập tự kiểm tra

### Bài A — Liệt kê table

Yêu cầu: liệt kê table do người dùng tạo trong database hiện tại.

**Đáp án:**

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'iox'
ORDER BY table_name;
```

### Bài B — Xem column

Yêu cầu: xem cấu trúc table **env_sensor**.

**Đáp án:**

```sql
SHOW COLUMNS IN env_sensor;
```

### Bài C — Tìm field theo tên

Yêu cầu: tìm các table có column **temperature_c**.

**Đáp án:**

```sql
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND column_name = 'temperature_c';
```

### Bài D — Phân biệt schema

Trong kết quả **SHOW TABLES**, table có **table_schema = 'system'** có phải table metrics do Telegraf ghi không?

**Đáp án:** Không mặc định. **system** chứa metadata/vận hành của server; table do người dùng tạo thường nằm trong **iox**. Phải đọc cả schema và table type.

### Bài E — Metadata hay dữ liệu?

**information_schema.columns** trả về các điểm nhiệt độ hay mô tả column?

**Đáp án:** Nó mô tả schema: tên column, kiểu dữ liệu, table và các thuộc tính metadata. Dữ liệu nhiệt độ nằm trong table nghiệp vụ như **iox.env_sensor**.

### Bài F — SQL hay InfluxQL?

Vì sao **SHOW TABLES** báo lỗi khi chạy CLI ở chế độ InfluxQL?

**Đáp án:** **SHOW TABLES** là SQL. Với InfluxQL, dùng **SHOW MEASUREMENTS** để liệt kê measurement.

## 17. Checklist khám phá schema

- [ ] Đã chọn đúng database trước khi chạy lệnh metadata.
- [ ] Đã dùng **SHOW TABLES** để xác nhận table tồn tại.
- [ ] Đã kiểm tra **table_schema** và **table_type**.
- [ ] Đã dùng **SHOW COLUMNS** để xem column và kiểu dữ liệu.
- [ ] Đã dùng **information_schema.columns** khi cần lọc hoặc tự động hóa.
- [ ] Đã phân biệt **iox**, **system** và **information_schema**.
- [ ] Đã kiểm tra NULL và timestamp type trước khi xây dựng truy vấn.
- [ ] Không suy ra tag/field chỉ từ tên hoặc kiểu chuỗi.
- [ ] Không nhầm **SHOW TABLES** của SQL với **SHOW MEASUREMENTS** của InfluxQL.
- [ ] Đã kiểm tra phiên bản trước khi phụ thuộc vào system table cụ thể.
- [ ] Không coi **SHOW ALL** hoặc **system.queries** là audit log hay cấu hình toàn server.
- [ ] Token và thông tin xác thực không bị ghi vào mã nguồn hoặc log.

## 18. Kết luận

Khám phá schema trong InfluxDB 3 bắt đầu từ **SHOW TABLES** để biết table nào tồn tại, tiếp theo là **SHOW COLUMNS** để hiểu column và kiểu dữ liệu. Khi cần lọc hoặc tự động hóa, các view **information_schema.tables** và **information_schema.columns** cung cấp metadata có thể truy vấn bằng SQL. Schema **iox** chứa table dữ liệu người dùng, **system** cung cấp thông tin vận hành, còn **information_schema** mô tả catalog và schema. Phân biệt rõ ba nhóm này giúp ứng dụng chọn đúng table, kiểm tra hợp đồng dữ liệu và tránh nhầm metadata với các điểm time-series.

### Tài liệu chính thức

- [InfluxDB 3 Core — Explore your schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/).
- [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/).
- [InfluxDB 3 Core — Use the HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/).
- [InfluxDB 3 Core — List tables](https://docs.influxdata.com/influxdb3/core/admin/tables/list/).
- [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/).
- [InfluxDB 3 Core — Get started and data model](https://docs.influxdata.com/influxdb3/core/get-started/).
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
