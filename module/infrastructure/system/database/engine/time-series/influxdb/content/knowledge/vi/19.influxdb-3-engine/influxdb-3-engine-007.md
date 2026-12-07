# Last Value Cache cho truy vấn giá trị gần nhất

> **Chương:** Bộ máy InfluxDB 3. **Phạm vi:** Sử dụng Last Value Cache (LVC) trong InfluxDB 3 Core và Enterprise để đọc nhanh giá trị mới nhất hoặc N giá trị gần nhất của các field theo từng tổ hợp khóa. Bài tập trung vào cách chọn key columns/value columns, cấu hình count và TTL, truy vấn bằng SQL, kiểm tra cache, chi phí bộ nhớ, warm-up/restart và khác biệt khi chạy Enterprise nhiều node. LVC là cache trong bộ nhớ gắn với table; dữ liệu gốc vẫn nằm trong table của InfluxDB.

## 1. Bài toán: đọc trạng thái mới nhất của hàng nghìn thiết bị

Một hệ thống IoT có thể ghi dữ liệu mỗi vài giây cho hàng nghìn cảm biến. Dashboard tổng quan thường không cần toàn bộ lịch sử; nó chỉ cần nhiệt độ, độ ẩm và thời điểm đo mới nhất của mỗi phòng. Một màn hình vận hành khác có thể cần 5 lần đo gần nhất để hiển thị xu hướng ngắn hạn.

Nếu mỗi lần refresh dashboard đều truy vấn bảng lịch sử, lọc theo từng tag rồi sắp xếp timestamp giảm dần để lấy dòng mới nhất, database phải lặp lại công việc tìm kiếm trên dữ liệu time series. Khi số series lớn và dashboard refresh liên tục, chi phí này tăng nhanh.

**Last Value Cache (LVC)** giữ sẵn N giá trị mới nhất của các cột được chọn cho từng tổ hợp khóa. Khi ứng dụng cần trạng thái mới nhất, nó đọc cache bằng hàm SQL last_cache() thay vì quét bảng lịch sử cho mỗi lần yêu cầu.

Ví dụ bảng home có:

- Tags: room, wall.
- Fields: temp, hum, co.

Nếu chọn room,wall làm key columns và temp,hum,co làm value columns, cache có thể giữ một dòng mới nhất cho mỗi cặp room/wall. Với count = 4, cache giữ tối đa bốn giá trị gần nhất cho từng cặp đó.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích LVC giải quyết loại truy vấn nào và giới hạn của nó.
- Chọn đúng các cột khóa để phân biệt từng series/thiết bị.
- Chọn các field cần cache, số giá trị count và thời gian sống TTL.
- Tạo LVC bằng CLI hoặc HTTP API trong InfluxDB 3.
- Truy vấn cache bằng last_cache() trong SQL và lọc theo tag.
- Theo dõi cấu hình qua system.last_caches hoặc CLI.
- Ước lượng số dòng và chi phí bộ nhớ theo cardinality.
- Xử lý cache warm-up, restart, null và cluster nhiều node.

## 2. LVC là gì và không phải là gì?

### 2.1. LVC lưu những gì?

LVC là cache trong bộ nhớ, gắn với một table cụ thể. Khi tạo cache, bạn chọn:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Table | Bảng nguồn của cache | home |
| Key columns | Các cột phân biệt từng nhóm dữ liệu | room, wall |
| Value columns | Các cột giá trị cần giữ | temp, hum, co |
| Count | Số giá trị gần nhất giữ cho mỗi tổ hợp key | 1, 5 |
| TTL | Thời gian sống của các entry trong cache | 30mins, 4h |
| Cache name | Tên định danh để truy vấn/quản trị | homeLastCache |

LVC lưu giá trị theo từng tổ hợp key columns. time cũng tham gia định danh một dòng cache; do đó các mẫu khác thời điểm của cùng một tổ hợp tag có thể được giữ như các giá trị gần nhất.

### 2.2. Một cache hay nhiều cache trên một table?

Một table có thể có nhiều LVC. Ví dụ table home có thể có:

- homeLatest: count = 1, dành cho màn hình trạng thái hiện tại.
- homeRecent: count = 5, dành cho biểu đồ xu hướng ngắn.

Hai cache có thể chọn tập value columns, key columns, count và TTL khác nhau. Không cần tăng count của một cache cho mọi workload nếu các màn hình có nhu cầu khác nhau; tuy nhiên, mỗi cache bổ sung cũng tiêu thụ bộ nhớ.

### 2.3. LVC không thay thế table lịch sử

LVC không phải kho lưu trữ bền vững và không thay thế database/table:

- Table nguồn giữ dữ liệu time series theo retention và chính sách lưu trữ.
- LVC giữ một cửa sổ nhỏ gồm các giá trị gần nhất trong bộ nhớ.
- Query qua LVC chỉ thấy các cột và số giá trị được cache.
- Xóa LVC không xóa point trong table nguồn.
- Muốn phân tích lịch sử dài, tính tổng hợp hoặc truy vấn khoảng tùy ý, hãy truy vấn table nguồn bằng SQL.

LVC cũng không phải cache tự động áp dụng cho mọi câu SELECT. Ứng dụng phải gọi rõ last_cache() trong FROM để đọc cache.

## 3. Chọn key columns và value columns

### 3.1. Key columns xác định mỗi nhóm dữ liệu

Key columns thường là tag, dùng để phân biệt thiết bị, địa điểm hoặc đối tượng:

| Table | Key columns gợi ý | Value columns gợi ý |
|---|---|---|
| home | room, wall | temp, hum, co |
| machine_metrics | plant, machine_id | rpm, vibration, load_pct |
| vehicle_gps | vehicle_id | latitude, longitude, speed |
| service_metrics | service, instance | request_count, error_count, latency_ms |

Chọn đủ cột để một tổ hợp key đại diện cho đúng một chuỗi logic. Nếu table chứa nhiều thiết bị nhưng key chỉ có site, các thiết bị trong cùng site có thể bị gom chung; cache sẽ không còn một trạng thái riêng cho từng thiết bị.

Ví dụ machine_metrics có tag plant, machine_id, sensor_id. Nếu mỗi máy có nhiều cảm biến rung, key plant,machine_id chưa đủ; cần thêm sensor_id nếu màn hình cần trạng thái mới nhất riêng cho từng cảm biến.

### 3.2. Kiểu dữ liệu được phép làm key

Tài liệu InfluxDB 3 mô tả key columns thường là tag nhưng không bắt buộc chỉ là tag. Các kiểu được hỗ trợ gồm:

- String.
- Integer.
- Unsigned integer.
- Boolean.

Timestamp không cần thêm vào --key-columns; timestamp tự tham gia định danh hàng cache cùng các key columns.

### 3.3. Không đưa tag cardinality cao vào key nếu không cần

Cardinality của LVC là số tổ hợp giá trị duy nhất của các key columns. Nếu:

- site có 10 giá trị.
- device có 2.000 giá trị.
- sensor_id có 5 cảm biến trên mỗi thiết bị.

thì số tổ hợp có thể lên tới:

\[
10 \times 2{,}000 \times 5 = 100{,}000
\]

Với count = 5, cache có thể cần lưu khoảng:

\[
100{,}000 \times 5 = 500{,}000 \text{ rows}
\]

Đây là ước lượng số dòng, chưa phải ước lượng byte chính xác. Bộ nhớ thực tế còn phụ thuộc số value columns, kiểu dữ liệu, độ dài chuỗi và overhead của cấu trúc cache.

Chỉ đưa tag vào key khi workload cần phân biệt nó. Nếu dashboard chỉ hiển thị trạng thái theo device, không cần thêm request_id, session_id hoặc một ID thay đổi theo từng event vào key.

### 3.4. Value columns là các giá trị cần trả về

Value columns thường là field, ví dụ temp, hum, rpm, status_code. Chúng cũng có thể là tag nếu ứng dụng cần hiển thị tag như một giá trị trong kết quả.

Khi chỉ định --value-columns, cache chỉ lưu các cột đã chọn. Field mới được thêm vào table sau đó sẽ không tự động xuất hiện trong cache.

Nếu bỏ --value-columns, InfluxDB mặc định cache time và tất cả cột khác ngoài key columns. Cách này tự thích nghi khi schema thêm cột, nhưng có thể làm cache lớn dần và đưa vào cache các cột mà dashboard không dùng.

**Quy tắc thực tế:** chọn value columns tường minh cho workload ổn định, cần kiểm soát bộ nhớ; chỉ bỏ tùy chọn này khi bạn muốn cache tự mở rộng theo schema và đã chấp nhận chi phí.

## 4. Count và TTL

### 4.1. Count: giữ bao nhiêu giá trị gần nhất?

count là số giá trị giữ cho mỗi tổ hợp key columns:

| Count | Kết quả sử dụng |
|---:|---|
| 1 | Một trạng thái mới nhất cho mỗi thiết bị/nhóm |
| 3 | Ba mẫu gần nhất để so sánh nhanh |
| 5 | Năm mẫu gần nhất cho biểu đồ xu hướng ngắn |

Nếu có 2.000 tổ hợp key và count = 5, số dòng ước tính là 10.000. Tăng count làm tăng số dòng và bộ nhớ; không đặt count lớn chỉ để phòng trường hợp có thể cần lịch sử.

Tài liệu quản trị hiện mô tả count trong khoảng [1-10], trong khi release notes InfluxDB 3 Core v3.0.2 ghi nhận đã loại bỏ giới hạn kích thước Last Values Cache; tài liệu CLI hiện hành nêu mặc định 1 mà không công bố upper bound. Vì vậy, không nên hard-code một giới hạn tối đa dùng chung cho mọi build. Hãy kiểm tra influxdb3 create last_cache --help và tài liệu đúng phiên bản triển khai trước khi chọn count lớn.

### 4.2. TTL: entry cache sống bao lâu?

TTL (time-to-live) quy định thời gian sống của các entry trong cache:

- Mặc định được tài liệu CLI hiện hành ghi là 4 giờ.
- CLI nhận duration dạng human-readable, ví dụ 30mins, 1h, 10s.
- HTTP API nhận TTL theo giây, ví dụ 1800 tương ứng 30 phút.

TTL là vòng đời của entry cache, không phải retention của database. Đặt TTL 30 phút không xóa dữ liệu cũ hơn 30 phút khỏi table nguồn; nó chỉ giới hạn thời gian entry tồn tại trong LVC.

Chọn TTL theo độ tươi của ứng dụng. Một dashboard thiết bị hoạt động liên tục có thể cần TTL gần với vài chu kỳ thu thập; một bảng trạng thái ít cập nhật cần TTL dài hơn hoặc có logic cảnh báo stale riêng.

### 4.3. Phân biệt TTL với freshness

TTL không đảm bảo dữ liệu trong cache là dữ liệu mới theo nghiệp vụ. Nếu cảm biến ngừng gửi nhưng entry chưa hết TTL, dashboard vẫn có thể nhìn thấy giá trị cũ. Vì vậy ứng dụng nên đọc time trong kết quả cache và tự xác định độ cũ:

```sql
SELECT
    room,
    wall,
    temp,
    hum,
    time
FROM last_cache('home', 'homeLastCache')
WHERE room = 'Kitchen'
ORDER BY time DESC
```

Nếu now() - time vượt ngưỡng freshness mà hệ thống quy định, hiển thị trạng thái stale hoặc kiểm tra nguồn dữ liệu. Đừng coi một giá trị còn nằm trong LVC là bằng chứng cảm biến vẫn đang hoạt động.

## 5. Tạo Last Value Cache

### 5.1. Điều kiện trước khi tạo

Trước khi tạo LVC:

1. Đã có database.
2. Đã có table và các cột key/value cần cache.
3. Có token có quyền quản trị cần thiết.
4. Đã xác định workload cần latest-one hay latest-N.
5. Đã ước lượng cardinality của key và số dòng cache.

### 5.2. Tạo cache bằng CLI trong InfluxDB 3 Core

Ví dụ table home có room, wall, temp, hum, co:

```bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  --key-columns room,wall \
  --value-columns temp,hum,co \
  --count 5 \
  --ttl 30mins \
  homeLastCache
```

Ý nghĩa:

- --database: database chứa table.
- --table: table nguồn.
- --key-columns: phân biệt từng phòng/tường.
- --value-columns: chỉ giữ ba field cần dùng.
- --count 5: giữ năm giá trị gần nhất cho mỗi cặp room/wall.
- --ttl 30mins: entry cache có TTL 30 phút.
- homeLastCache: tên LVC để query và quản trị.

Token có thể truyền qua biến môi trường INFLUXDB3_AUTH_TOKEN theo tài liệu CLI. Không ghi token thật vào script, log hoặc repository.

### 5.3. Tạo cache bằng HTTP API

InfluxDB 3 Core cung cấp endpoint POST /api/v3/configure/last_cache. JSON dùng mảng cho các cột và TTL theo giây:

```bash
curl --request POST \
  "https://localhost:8181/api/v3/configure/last_cache" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "telemetry",
    "table": "home",
    "name": "homeLastCache",
    "key_columns": ["room", "wall"],
    "value_columns": ["temp", "hum", "co"],
    "count": 5,
    "ttl": 1800
  }'
```

Các khác biệt cần nhớ:

| Thuộc tính | CLI | HTTP API |
|---|---|---|
| Key/value columns | Danh sách phân cách bằng dấu phẩy | JSON array |
| TTL | Human-readable, ví dụ 30mins | Số giây, ví dụ 1800 |
| Endpoint | influxdb3 create last_cache | POST /api/v3/configure/last_cache |

Response 201 cho biết cache đã được tạo. Các lỗi như request không hợp lệ, thiếu quyền hoặc cache trùng tên cần được xử lý theo HTTP status trả về; không coi việc gửi request là thành công nếu chưa kiểm tra response.

### 5.4. Khác biệt Enterprise trong cluster nhiều node

InfluxDB 3 Enterprise bổ sung --node-spec để chọn node nào nạp dữ liệu lịch sử vào cache khi tạo cache hoặc khi restart. Mặc định all cho phép các node có khả năng query/processing nạp lịch sử.

Ví dụ:

```bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  --node-spec "nodes:node-01,node-02" \
  --key-columns room,wall \
  --value-columns temp,hum,co \
  --count 5 \
  --ttl 30mins \
  homeLastCache
```

Chỉ node được chọn nạp dữ liệu lịch sử. Các query-capable node khác vẫn phục vụ LVC và nhận dữ liệu ghi mới, nhưng trước khi có write mới, query trên node không được chọn có thể chỉ thấy dữ liệu được ghi sau khi cache được tạo hoặc sau lần restart. Chỉ giới hạn node warm-up nếu chấp nhận kết quả tạm thời chưa đầy đủ.

--node-spec là tùy chọn Enterprise; không sao chép nó vào lệnh Core.

## 6. Truy vấn Last Value Cache bằng SQL

### 6.1. Dùng last_cache() trong FROM

Để query LVC, dùng hàm last_cache() trong mệnh đề FROM:

```sql
SELECT *
FROM last_cache('home', 'homeLastCache')
```

Hàm nhận:

- table_name: tên table nguồn, truyền dưới dạng string literal.
- cache_name: tên cache, cũng là string literal. Cần truyền tên cache khi table có nhiều LVC; nên luôn chỉ định tường minh để query dễ đọc.

LVC phải được truy vấn bằng SQL. InfluxQL không hỗ trợ hàm last_cache().

### 6.2. Lấy trạng thái mới nhất của một phòng

```sql
SELECT
    room,
    wall,
    temp,
    hum,
    co,
    time
FROM last_cache('home', 'homeLastCache')
WHERE room = 'Kitchen'
ORDER BY time DESC
```

Nếu cache dùng count = 5, query có thể trả tối đa năm mẫu gần nhất cho mỗi tổ hợp room,wall của phòng Kitchen. Nếu chỉ muốn một hàng cho một tổ hợp key, tạo cache với count = 1 hoặc lọc kết quả theo yêu cầu ứng dụng.

### 6.3. Lấy trạng thái cho một thiết bị

Ví dụ table machine_metrics, cache machineLatest có key columns plant,machine_id, value columns rpm,vibration,load_pct:

```sql
SELECT
    plant,
    machine_id,
    rpm,
    vibration,
    load_pct,
    time
FROM last_cache('machine_metrics', 'machineLatest')
WHERE
    plant = 'plant-a'
    AND machine_id = 'm-014'
ORDER BY time DESC
```

LVC giữ trạng thái gần nhất theo tổ hợp plant/machine. Query vẫn có thể dùng các mệnh đề SQL như WHERE, ORDER BY và chọn cột cụ thể để phục vụ từng màn hình.

### 6.4. Lấy N giá trị gần nhất cho biểu đồ ngắn

Với count = 5, query:

```sql
SELECT
    room,
    wall,
    temp,
    time
FROM last_cache('home', 'homeLastCache')
WHERE room = 'Kitchen'
ORDER BY wall, time DESC
```

cho phép ứng dụng vẽ một chuỗi ngắn cho mỗi tường trong phòng. count được áp dụng cho từng tổ hợp key columns, không phải tổng số dòng của toàn table.

### 6.5. Không nhầm LVC với LIMIT trên table gốc

Hai cách dưới đây có mục đích khác nhau:

```sql
-- Lấy các hàng từ cache đã duy trì theo key columns
SELECT *
FROM last_cache('home', 'homeLastCache')
WHERE room = 'Kitchen'
```

```sql
-- Truy vấn table lịch sử và giới hạn kết quả tổng thể
SELECT time, room, wall, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 5
```

LIMIT 5 ở query table gốc giới hạn tổng số hàng kết quả; nó không có nghĩa năm mẫu gần nhất cho mỗi room/wall. LVC được thiết kế để giữ N giá trị cho mỗi tổ hợp key.

## 7. Kiểm tra, giám sát và xóa cache

### 7.1. Liệt kê cấu hình cache bằng CLI

Dùng system table last_caches:

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches
```

Kết quả cung cấp thông tin tương tự:

| table | name | key_column_names | value_column_names | count | ttl |
|---|---|---|---|---:|---:|
| home | homeLastCache | [room, wall] | [temp, hum, co] | 5 | 1800 |

Có thể chọn cột cần xem:

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches \
  --select name,key_column_names,value_column_names,count,ttl
```

### 7.2. Query system table bằng SQL

```sql
SELECT
    "table",
    name,
    key_column_names,
    value_column_names,
    count,
    ttl
FROM system.last_caches
WHERE "table" = 'home'
```

Đây là cách tích hợp kiểm tra cấu hình cache vào công cụ quản trị hoặc dashboard nội bộ. Tên cache, key/value columns, count và TTL giúp phát hiện cache được tạo sai cấu hình dự kiến.

### 7.3. Xóa LVC khi không còn dùng

CLI:

```bash
influxdb3 delete last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  homeLastCache
```

HTTP API dùng DELETE /api/v3/configure/last_cache với query parameters db, table và name.

Xóa LVC chỉ xóa cấu hình/cache tương ứng; dữ liệu time series trong table home vẫn còn. Nếu dashboard đang gọi last_cache('home','homeLastCache'), cần cập nhật ứng dụng trước hoặc cùng lúc với việc xóa cache.

## 8. Bộ nhớ, cardinality và hiệu năng

### 8.1. Ước lượng số dòng

Ước lượng ban đầu:

\[
\text{rows} \approx \text{key cardinality} \times \text{count}
\]

Ví dụ:

- room có 20 giá trị.
- wall có 4 giá trị.
- count = 3.

Cardinality key tối đa theo tích là \(20 \times 4 = 80\). Số dòng ước lượng là \(80 \times 3 = 240\).

Đây là ước lượng trên các tổ hợp có thể tồn tại. Nếu dữ liệu thực tế chỉ có một số tổ hợp, số dòng có thể thấp hơn; nếu có thêm key columns, cardinality có thể tăng rất nhanh.

### 8.2. Những yếu tố làm cache lớn

- Nhiều tổ hợp key columns.
- count cao.
- Nhiều value columns.
- Cột chuỗi có giá trị dài.
- Nhiều cache khác nhau trên cùng table.

LVC nằm trong bộ nhớ của node. Tăng số dòng cache có thể tăng memory pressure và ảnh hưởng các workload khác. Đừng dùng LVC như một bản sao toàn bộ dữ liệu mới nhất của mọi series nếu ứng dụng chỉ cần một vài field.

### 8.3. Cách thiết kế cache gọn

1. Chọn key columns đúng theo cách ứng dụng truy vấn, không sao chép mọi tag của series.
2. Chỉ cache field cần hiển thị hoặc tính toán nhanh.
3. Bắt đầu với count = 1 cho màn hình trạng thái; tăng count khi có yêu cầu cụ thể.
4. Đặt TTL phù hợp với chu kỳ cập nhật và freshness của ứng dụng.
5. Tạo nhiều cache nhỏ theo workload nếu cần các tập field/count khác nhau, nhưng tính tổng bộ nhớ của tất cả cache.
6. Theo dõi số key thực tế và điều chỉnh khi thiết bị/tenant mới được thêm.

### 8.4. TTL eviction interval

InfluxDB 3 có tùy chọn --last-cache-eviction-interval để xác định chu kỳ kiểm tra/loại bỏ entry hết hạn. Tài liệu cấu hình hiện hành ghi mặc định 10 giây. Đây là chu kỳ eviction của cache, không phải chu kỳ lấy mẫu của Telegraf và cũng không phải retention của table.

Không điều chỉnh eviction interval chỉ để làm dashboard mới hơn; freshness phụ thuộc dữ liệu được ghi, timestamp và TTL. Thay đổi cấu hình server cần căn cứ tài liệu của đúng phiên bản và đo tác động thực tế.

## 9. Warm-up, restart, null và dữ liệu đến muộn

### 9.1. Cache cần nạp dữ liệu lịch sử khi khởi tạo

Khi tạo LVC, InfluxDB nạp dữ liệu lịch sử phù hợp từ table vào cache, sau đó các write mới tiếp tục cập nhật cache. Việc nạp lịch sử có thể tạo tải đọc và tiêu thụ bộ nhớ trong giai đoạn khởi tạo.

Với bảng lớn hoặc nhiều key, nên:

- Chọn key/value columns và count trước khi tạo cache.
- Tạo cache trong cửa sổ có thể theo dõi tải.
- Theo dõi query latency, memory và thời gian warm-up.
- Chỉ chuyển dashboard sang LVC sau khi đã xác minh cache trả đủ các nhóm dữ liệu cần thiết.

### 9.2. Restart và tính sẵn sàng của cache

LVC là cache trong bộ nhớ và bị flush khi server dừng. Tài liệu Core mô tả việc nạp dữ liệu lịch sử khi tạo cache và reload khi restart, đồng thời cảnh báo có thể có khoảng thời gian một số giá trị chưa sẵn sàng sau restart. Vì vậy, ứng dụng không nên giả định LVC luôn đầy đủ ngay khi endpoint query hoạt động trở lại.

Trong giai đoạn warm-up:

- Cache có thể chưa chứa mọi key/value mà dashboard mong đợi.
- Kết quả rỗng không nhất thiết có nghĩa table nguồn không có dữ liệu.
- Có thể tạm thời fallback sang query table gốc cho các màn hình cần độ đầy đủ cao.
- Chỉ đánh dấu cache ready sau khi kiểm tra các key quan trọng hoặc theo cơ chế readiness do hệ thống triển khai cung cấp.

Kiểm tra hành vi của đúng build InfluxDB 3 đang chạy trước khi thiết kế SLA quanh thời gian warm-up.

### 9.3. Cluster Enterprise và node warm-up

Trong Enterprise, node-spec có thể giới hạn node nạp dữ liệu lịch sử. Các node bị loại khỏi danh sách vẫn có thể phục vụ cache và nhận write mới, nhưng kết quả của chúng có thể thiếu dữ liệu lịch sử cho tới khi có dữ liệu mới đi qua. Nếu query được phân phối đến node chưa warm-up, dashboard có thể thấy các nhóm bị thiếu.

Đối với workload cần latest value nhất quán giữa các query node, để mặc định all thường dễ vận hành hơn. Chỉ giới hạn node khi có lý do giảm tải warm-up rõ ràng và ứng dụng đã xử lý kết quả tạm thời không đầy đủ.

### 9.4. Giá trị NULL vẫn là giá trị được cache

Tài liệu InfluxDB nêu rõ cột có giá trị NULL vẫn được xem là giá trị và được cache. Nếu một write không cung cấp giá trị cho một cột đã tồn tại, cột đó có thể được cache thành NULL.

Ví dụ một point mới có temp = 24.1 nhưng không có hum. Cache có thể trả hum = NULL ở mẫu mới nhất. Ứng dụng không nên tự động lấy độ ẩm từ mẫu cũ hơn rồi ghép vào mẫu mới nếu chưa có quy tắc rõ ràng; làm vậy có thể tạo một bản ghi trông đầy đủ nhưng thực tế ghép hai thời điểm khác nhau.

Nếu cần giữ giá trị gần nhất không NULL cho từng field, hãy xác minh semantics của dữ liệu và thiết kế truy vấn/producer phù hợp. Không giả định LVC sẽ bỏ qua NULL để giữ lại giá trị trước.

### 9.5. Dữ liệu đến muộn hoặc timestamp ngoài thứ tự

LVC phục vụ các truy vấn giá trị gần nhất, nhưng hệ thống ingest có thể nhận dữ liệu trễ, timestamp out-of-order hoặc dữ liệu backfill. Không đồng nhất write đến sau với event time mới nhất.

Với pipeline có late-arriving data:

- Giữ time trong kết quả cache để ứng dụng kiểm tra độ mới.
- So sánh với query table gốc trong giai đoạn kiểm thử.
- Tạo test gồm write đúng thứ tự, write timestamp cũ đến muộn và ghi đè cùng timestamp.
- Xác minh cache trên đúng phiên bản có trả đúng mẫu theo yêu cầu nghiệp vụ.
- Nếu cần tính đúng tuyệt đối cho event-time, hãy xác định rõ quy tắc ưu tiên timestamp và có đường query nguồn để đối soát.

Không xây dựng cảnh báo dữ liệu stale chỉ dựa vào việc cache có trả một hàng; cần kiểm tra timestamp của hàng đó.

## 10. Lab: tạo cache cho dữ liệu cảm biến trong InfluxDB 3 Core

Lab sử dụng table mẫu home với tags room, wall và fields temp, hum, co. Có thể dùng dataset mẫu InfluxData hoặc thay bằng table lab của bạn. Các lệnh không ghi hoặc xóa dữ liệu nguồn.

### 10.1. Kiểm tra schema và dữ liệu

Trong SQL Explorer hoặc query API:

```sql
SHOW COLUMNS FROM home
```

Xác minh table có các cột:

- room, wall: tags phân biệt cảm biến.
- temp, hum, co: fields đo lường.
- time: timestamp.

Xem một phần dữ liệu nguồn:

```sql
SELECT time, room, wall, temp, hum, co
FROM home
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY time DESC
LIMIT 20
```

### 10.2. Tạo cache

```bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  --key-columns room,wall \
  --value-columns temp,hum,co \
  --count 3 \
  --ttl 1h \
  homeLabLatest
```

Nếu database của bạn không tên telemetry, thay bằng database đúng. Tên cache homeLabLatest phải duy nhất trong phạm vi table.

### 10.3. Kiểm tra cấu hình đã tạo

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches
```

Xác minh table, name, key_column_names, value_column_names, count và ttl khớp cấu hình mong muốn.

### 10.4. Query cache cho một phòng

```sql
SELECT
    time,
    room,
    wall,
    temp,
    hum,
    co
FROM last_cache('home', 'homeLabLatest')
WHERE room = 'Kitchen'
ORDER BY wall, time DESC
```

Vì count là 3, mỗi tổ hợp room/wall có thể có tối đa ba mẫu gần nhất. So sánh timestamp và giá trị với table nguồn để xác minh cache đã warm-up.

### 10.5. Kiểm tra freshness

Giả sử dashboard coi dữ liệu cũ hơn 10 phút là stale. Đọc time từ cache và áp dụng ngưỡng ở ứng dụng hoặc trong SQL theo nhu cầu:

```sql
SELECT
    room,
    wall,
    temp,
    hum,
    time
FROM last_cache('home', 'homeLabLatest')
WHERE room = 'Kitchen'
ORDER BY time DESC
```

Tính now - time ở lớp ứng dụng hoặc dùng biểu thức thời gian được SQL engine hỗ trợ trong phiên bản triển khai. Ghi nhận rõ trường hợp không có row, row có giá trị NULL và row quá cũ; đây là ba trạng thái khác nhau.

### 10.6. Xóa cache thử nghiệm

```bash
influxdb3 delete last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  homeLabLatest
```

Sau khi xóa, truy vấn table home vẫn trả dữ liệu lịch sử. Chỉ đường đọc qua last_cache('home','homeLabLatest') không còn sử dụng được vì cache đã bị xóa.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Chỉ thấy một thiết bị trong cache | Key columns thiếu tag phân biệt thiết bị | Bổ sung device_id/sensor_id vào key và tạo lại cache |
| Cache có quá nhiều dòng | Cardinality key cao hoặc count lớn | Bỏ key không cần thiết, giảm count, chỉ cache field cần dùng |
| Query last_cache() báo không tìm thấy cache | Sai table/cache name hoặc cache chưa tạo | Kiểm tra system.last_caches và tên trong FROM |
| SQL query được nhưng InfluxQL lỗi | last_cache() chỉ hỗ trợ SQL | Chuyển query sang SQL |
| Cache không có field mới | Đã khai báo value columns tường minh trước khi field được thêm | Cập nhật/recreate cache để thêm field mới |
| Giá trị mới nhất có NULL | Write mới không gửi cột đó; NULL vẫn được cache | Xử lý NULL theo nghiệp vụ; không tự ghép giá trị cũ |
| Kết quả thiếu sau restart | Cache đang warm-up hoặc chưa có entry mới | Kiểm tra trạng thái, đối chiếu table nguồn và dùng fallback tạm thời |
| Enterprise node trả dữ liệu thiếu | Node không được chọn nạp historical data bằng node-spec | Dùng node-spec all hoặc chờ/kiểm soát warm-up theo thiết kế |
| Dashboard hiển thị dữ liệu cũ | Entry còn trong TTL nhưng cảm biến không gửi mẫu mới | Kiểm tra time, áp dụng stale threshold và deadman monitoring |
| TTL API bị sai | Truyền duration string vào API | API cần số giây; CLI mới dùng human-readable duration |
| Count bị từ chối hoặc khác tài liệu | Khác biệt build/version và tài liệu giới hạn count chưa đồng nhất | Kiểm tra influxdb3 create last_cache --help và release notes của binary |
| Cache tạo thành công nhưng query không đủ key | Cache warm-up chưa hoàn tất hoặc key columns không khớp schema | Kiểm tra cấu hình, so sánh table nguồn và xác minh key combinations |

## 12. Bài tập củng cố

### Bài 1 — Chọn key columns

Table factory_metrics có tags plant, line, machine_id, sensor_id và fields temperature, vibration. Mỗi máy có ba cảm biến rung. Nếu dashboard cần trạng thái riêng cho từng cảm biến, key columns nên là gì?

**Đáp án:** Tối thiểu plant,line,machine_id,sensor_id. Nếu bỏ sensor_id, ba cảm biến trong cùng máy có thể bị gom vào cùng nhóm cache.

### Bài 2 — Ước lượng số dòng

Có 12 site, 40 thiết bị mỗi site, 2 sensor mỗi thiết bị và count = 3. Ước lượng số dòng tối đa theo tổ hợp key?

**Đáp án:** \(12 \times 40 \times 2 \times 3 = 2.880\) dòng, giả sử mọi tổ hợp đều tồn tại.

### Bài 3 — Count hay LIMIT?

Bạn muốn giữ ba mẫu gần nhất cho mỗi thiết bị trong 500 thiết bị. Nên đặt count = 3 hay query một cache count = 1 rồi LIMIT 3?

**Đáp án:** count = 3. LIMIT 3 giới hạn ba hàng tổng thể, không giữ ba mẫu cho từng key combination.

### Bài 4 — TTL và retention

Cache có TTL 15 phút, bucket giữ dữ liệu 30 ngày. Một point hết TTL có bị xóa khỏi table không?

**Đáp án:** Không. TTL của LVC chỉ hết hạn entry trong cache; retention của database/bucket mới quản lý vòng đời dữ liệu nguồn.

### Bài 5 — Field mới được thêm

Cache được tạo với --value-columns temp,hum. Sau đó table có field pressure. Field này có tự xuất hiện trong cache không?

**Đáp án:** Không. Value columns đã chỉ định tường minh; cần cập nhật/recreate cache để thêm pressure. Nếu bỏ tùy chọn value columns lúc tạo, các cột mới ngoài key columns có thể được cache tự động.

### Bài 6 — NULL trong cache

Write mới có temp = 25.0 nhưng không gửi hum. Vì sao query cache có thể trả hum = NULL thay vì giá trị humidity của mẫu trước?

**Đáp án:** NULL column values vẫn được xem là giá trị và được cache. Ứng dụng phải quyết định cách xử lý thiếu dữ liệu; không giả định cache bỏ qua NULL.

### Bài 7 — Restart và cluster

Một Enterprise cluster giới hạn node-spec chỉ còn node-01. Query đến node-02 ngay sau restart có thể thiếu dữ liệu nào?

**Đáp án:** Historical values có thể chưa được nạp trên node-02; node này vẫn phục vụ cache và nhận write mới, nhưng có thể chỉ trả các giá trị được ghi sau cache creation/restart cho tới khi có dữ liệu mới.

### Bài 8 — Cache hay query table?

Dashboard cần latest value theo từng thiết bị mỗi giây; báo cáo tháng cần trung bình theo ngày. Nên dùng cache nào?

**Đáp án:** LVC phù hợp cho dashboard latest-per-device. Báo cáo tháng cần query table nguồn và aggregate theo ngày; LVC không thay thế lịch sử.

## 13. Checklist triển khai LVC

- [ ] Đã xác định workload thực sự cần latest-one hoặc latest-N.
- [ ] Table nguồn và các cột đã tồn tại.
- [ ] Key columns phân biệt đúng từng series/thiết bị.
- [ ] Không đưa tag cardinality cao vào key nếu không cần.
- [ ] Value columns chỉ chứa field/tag mà ứng dụng thực sự sử dụng.
- [ ] Đã quyết định có muốn tự động đưa field mới vào cache hay không.
- [ ] Count được chọn theo số mẫu cần hiển thị và đã kiểm tra tương thích với version.
- [ ] TTL phù hợp với freshness; không nhầm TTL với retention.
- [ ] Đã ước lượng key cardinality × count và memory budget.
- [ ] Query gọi đúng last_cache(table, cache) bằng SQL.
- [ ] Đã kiểm tra cache qua system.last_caches.
- [ ] Đã so sánh kết quả cache với table nguồn sau warm-up.
- [ ] Ứng dụng xử lý cache miss, NULL, stale timestamp và restart.
- [ ] Với Enterprise cluster, đã đánh giá node-spec và kết quả tạm thời chưa đầy đủ.
- [ ] Đã xác định cách xóa cache mà không ảnh hưởng dữ liệu nguồn.

## 14. Ghi nhớ và tài liệu tham khảo

- LVC là cache trong bộ nhớ gắn với table, giữ N giá trị gần nhất cho từng tổ hợp key columns.
- Key columns thường là tag; timestamp cũng tham gia định danh một hàng cache. Value columns thường là field.
- count áp dụng cho từng tổ hợp key, không phải tổng số hàng của table.
- last_cache() phải được gọi rõ trong FROM của SQL; InfluxQL không hỗ trợ hàm này.
- TTL của cache khác retention của database. LVC không thay thế table lịch sử và không phải bản sao lưu.
- Cardinality key và count quyết định quy mô dòng cache; số dòng ước lượng bằng key cardinality nhân count.
- NULL vẫn được cache; giá trị thiếu trong write mới có thể tạo NULL thay vì giữ giá trị field cũ.
- LVC được lưu trong bộ nhớ; restart/warm-up và cấu hình node của Enterprise có thể ảnh hưởng tính đầy đủ tạm thời.
- Tài liệu hiện có khác biệt về giới hạn count: trang quản trị ghi [1-10], release notes Core v3.0.2 ghi đã bỏ giới hạn kích thước LVC và CLI reference không nêu upper bound. Kiểm tra đúng binary/version trước khi đặt count lớn.

Tài liệu chính thức:

1. [InfluxDB 3 Core — Manage the Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/) — mục đích, key/value columns, count, TTL, cardinality, null và restart.
2. [InfluxDB 3 Core — Create a Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/create/) — tạo cache bằng CLI/HTTP API, key/value columns và TTL.
3. [InfluxDB 3 Core — Query a Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/query/) — last_cache() trong SQL và lọc theo tag.
4. [InfluxDB 3 Core — SQL cache functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/cache/) — chữ ký hàm last_cache().
5. [InfluxDB 3 Core — Show information about Last Value Caches](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/show/) — system table last_caches và cách giám sát cấu hình.
6. [InfluxDB 3 Core — CLI create last_cache](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/last_cache/) — tùy chọn CLI và mặc định count/TTL.
7. [InfluxDB 3 Enterprise — Manage the Last Value Cache](https://docs.influxdata.com/influxdb3/enterprise/admin/last-value-cache/) — node specification và warm-up trên cluster nhiều node.
8. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — thay đổi LVC size limitation từ v3.0.2.
