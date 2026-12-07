# Distinct Value Cache cho khám phá giá trị tag theo hỗ trợ

> **Chương:** Bộ máy InfluxDB 3  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Hiểu và vận hành Distinct Value Cache (DVC) trong InfluxDB 3 để trả nhanh danh sách giá trị tag và các cột chuỗi đã chọn. Bài tập trung vào mô hình cache, cách tạo/quản lý bằng CLI và HTTP API, truy vấn bằng SQL, tổ chức cột theo phân cấp, giới hạn cardinality/TTL, tính đầy đủ sau restart và cách tích hợp vào bộ lọc dashboard.

## 1. DVC giải quyết bài toán khám phá giá trị nào?

Một dashboard giám sát nhà máy thường có các bộ lọc:

- Site: plant-a, plant-b, plant-c.
- Khu vực: boiler, compressor, warehouse.
- Loại thiết bị: thermometer, pressure_sensor, flow_meter.
- Phiên bản firmware: 2.4.1, 2.4.2, 2.5.0.

Khi người dùng mở dashboard, ứng dụng cần truy vấn các giá trị đang tồn tại để điền dropdown hoặc template variable. Nếu mỗi lần mở dashboard đều chạy SELECT DISTINCT trên bảng telemetry lớn, query có thể phải đọc nhiều dữ liệu chỉ để tạo danh sách lựa chọn. Với bảng dài hạn và nhiều điểm đo, thao tác khám phá metadata này có thể tốn I/O và CPU không tương xứng với số dòng kết quả.

**Distinct Value Cache (DVC)** là cache trong bộ nhớ của InfluxDB 3, lưu các giá trị khác nhau của một hoặc nhiều cột được chọn trong một table. DVC giúp truy vấn danh sách giá trị tag/field nhanh hơn mà không phải quét lại toàn bộ dữ liệu time-series mỗi lần người dùng mở bộ lọc.

DVC thường hữu ích cho:

- Dropdown lọc theo site, host, region, device type hoặc service.
- Grafana template variables phụ thuộc lẫn nhau, ví dụ country → county → city.
- API nội bộ trả danh sách giá trị đang được sử dụng.
- Trang khám phá dữ liệu cần gợi ý tag value cho người dùng.

DVC không lưu toàn bộ point, không thay thế bảng telemetry và không phải cache kết quả truy vấn tùy ý. Nó chỉ giữ các tổ hợp giá trị của những cột đã cấu hình, trong giới hạn cardinality và thời gian sống đã đặt.

## 2. DVC có trong phiên bản và sản phẩm nào?

DVC được tài liệu InfluxDB 3 Core và InfluxDB 3 Enterprise mô tả. Có thể tạo cache thủ công bằng CLI hoặc HTTP API, sau đó truy vấn bằng SQL. InfluxDB 3 Enterprise có thêm các khả năng quản lý theo node trong cluster và tùy chọn tự động tạo DVC cho một số đường truy vấn khám phá tag.

| Sản phẩm/khả năng | DVC thủ công | Khả năng tự động |
|---|---|---|
| InfluxDB 3 Core | Có: CLI, HTTP API và SQL distinct_cache() | Không nên giả định có Enterprise auto-DVC |
| InfluxDB 3 Enterprise | Có: CLI, HTTP API, SQL và node specification | Có thể bật auto-DVC theo storage engine/phiên bản |
| InfluxDB OSS 1.x/2.x (TSM) | Không có DVC của InfluxDB 3 | Dùng cơ chế query/metadata của thế hệ tương ứng |

Một số mốc cần biết khi đọc tài liệu:

- InfluxDB 3 Core v3.8.2 bổ sung SQL table function tag_values() để truy vấn tag value.
- InfluxDB 3 Enterprise v3.9.0 giới thiệu auto-DVC cho SHOW TAG VALUES và tag_values() trong nhánh performance-upgrade preview.
- Tài liệu cấu hình storage engine Enterprise hiện hành dùng --enable-auto-dvc, --auto-dvc-max-cardinality và --auto-dvc-refresh-interval. Tên cũ --pt-enable-auto-dvc thuộc giai đoạn preview; từ InfluxDB 3.11, tiền tố pt- của nhóm tùy chọn storage engine được loại bỏ.

Vì vậy, trước khi sao chép lệnh cấu hình auto-DVC, xác minh phiên bản, edition và storage engine thực tế. Phần hướng dẫn chính của bài dùng DVC thủ công trên InfluxDB 3 Core; các ghi chú Enterprise được tách riêng.

## 3. DVC lưu những gì?

### 3.1. Cache gắn với một table

Một DVC luôn gắn với một database và một table cụ thể. Khi tạo, người vận hành chọn các cột cần theo dõi. Một table có thể có nhiều DVC khác nhau với tên, bộ cột, giới hạn và mục đích riêng.

Ví dụ table environment có schema:

| Cột | Vai trò | Ví dụ |
|---|---|---|
| site | Tag | plant-a, plant-b |
| room | Tag | boiler, warehouse |
| device_type | Tag | thermometer, flow_meter |
| sensor_id | Tag | s07, s08 |
| temp_c | Field float | 25.4, 81.2 |
| firmware_version | Field string | 2.4.1, 2.5.0 |

DVC thường được tạo cho tag vì tag là nhãn dùng để lọc và nhóm dữ liệu. Tài liệu InfluxDB 3 cũng cho phép cache cột field kiểu chuỗi; không nên mặc định mọi kiểu field số đều phù hợp với mục đích khám phá tag value.

### 3.2. DVC giữ tổ hợp cột, không chỉ một danh sách rời

Giả sử tạo cache với các cột theo thứ tự:

`country, county, city`

DVC lưu các tổ hợp hợp lệ đã xuất hiện trong dữ liệu:

| country | county | city |
|---|---|---|
| Austria | Salzburg | Salzburg |
| Austria | Vienna | Vienna |
| Belgium | Antwerp | Antwerp |
| Belgium | West Flanders | Bruges |
| Denmark | Capital Region | Copenhagen |

Thứ tự cột cấu hình tạo thành thứ bậc của cache. Với dữ liệu phân cấp, hãy đặt cột cấp cao trước, cột phụ thuộc sau. Ví dụ country → county → city, hoặc site → room → device_type.

Điều này giúp query chọn các giá trị con theo giá trị cha. Nếu đổi thứ tự thành city,country,county, cấu trúc thứ bậc không còn phù hợp với cách dashboard lọc từ country xuống city.

### 3.3. Giá trị lặp trong kết quả nhiều cột

Khi truy vấn một cột đơn lẻ, DVC không trả các giá trị trùng lặp của cột đó. Khi truy vấn nhiều cột, một giá trị có thể xuất hiện nhiều lần nếu nó đi cùng các giá trị khác nhau ở cột còn lại.

Ví dụ:

| country | county | city |
|---|---|---|
| Estonia | Ida-Viru County | Kohtla-Järve |
| Estonia | Ida-Viru County | Narva |

Ida-Viru County xuất hiện ở hai hàng vì nó liên kết với hai city khác nhau. Đây không phải duplicate sai; mỗi hàng là một tổ hợp khác nhau. Nếu chỉ cần danh sách county, truy vấn riêng cột county sẽ trả các giá trị duy nhất.

### 3.4. NULL cũng là một giá trị được cache

Nếu một cột tồn tại trong schema nhưng một số point không cung cấp giá trị cho cột đó, DVC có thể lưu NULL như một giá trị phân biệt. Khi truy vấn nhiều cột, một hàng có thể có NULL ở vị trí cột thiếu.

Ứng dụng cần quyết định cách hiển thị NULL: có thể hiển thị “Chưa gán”, bỏ qua trong dropdown hoặc giữ lại như một lựa chọn riêng. Không nên tự chuyển NULL thành chuỗi rỗng nếu hai trạng thái này có ý nghĩa khác nhau trong dữ liệu.

## 4. DVC khác SELECT DISTINCT và các cache khác thế nào?

### 4.1. SELECT DISTINCT trên bảng gốc

Truy vấn thông thường có thể lấy các giá trị tag khác nhau:

```sql
SELECT DISTINCT site
FROM environment
WHERE time >= now() - INTERVAL '7 days'
  AND time <= now()
ORDER BY site;
```

Cách này lấy giá trị trong khoảng thời gian được lọc. Nếu bỏ time bound trên bảng telemetry lớn, query có thể phải quét lượng dữ liệu rất lớn để xây dựng danh sách distinct. Time bound cũng có nghĩa giá trị không xuất hiện trong 7 ngày vừa qua sẽ không được trả về, dù nó từng tồn tại trước đó.

### 4.2. Truy vấn DVC

Sau khi tạo cache cho cột site, query tương đương có thể đọc trực tiếp DVC:

```sql
SELECT site
FROM distinct_cache('environment', 'environment_filters')
ORDER BY site;
```

Query đọc tập giá trị đang còn trong cache; không cần time predicate trên bảng telemetry. TTL và giới hạn cardinality của DVC quyết định giá trị nào còn được giữ.

### 4.3. So sánh các cách khám phá tag value

| Cách | Nguồn dữ liệu | Có time range? | Đặc điểm |
|---|---|---|---|
| SELECT DISTINCT column FROM table | Bảng dữ liệu gốc | Thường nên có để giới hạn scan | Linh hoạt, nhưng có thể tốn kém với bảng lớn |
| SQL distinct_cache() | DVC đã cấu hình | Không cần time bound trên bảng gốc | Trả nhanh các giá trị còn trong cache |
| SQL tag_values() | Table function khám phá tag | Theo semantics của function/phiên bản | Có từ Core v3.8.2; không đồng nghĩa một DVC do người vận hành tạo |
| InfluxQL SHOW TAG VALUES | API truy vấn metadata InfluxQL | Có thể có predicate WHERE | Enterprise auto-DVC có thể tăng tốc nếu được bật và phiên bản hỗ trợ |

distinct_cache() là table function dùng để đọc DVC đã tạo. tag_values() là table function khác để khám phá tag values. Trên InfluxDB 3 Enterprise, auto-DVC có thể được cấu hình để hỗ trợ SHOW TAG VALUES và tag_values(); không nhầm tính năng tự động này với DVC thủ công trên Core.

### 4.4. DVC không phải Last Value Cache

| Tiêu chí | Distinct Value Cache (DVC) | Last Value Cache (LVC) |
|---|---|---|
| Mục đích | Danh sách giá trị khác nhau của cột | Giá trị gần nhất của field theo series |
| Ví dụ | Danh sách site, room, device_type | Nhiệt độ mới nhất của từng sensor_id |
| Đầu ra | Tổ hợp giá trị cột | Các hàng chứa field value mới nhất |
| SQL function | distinct_cache() | last_cache() |
| Câu hỏi trả lời | “Có những giá trị tag nào?” | “Giá trị gần nhất của thiết bị là bao nhiêu?” |

DVC cũng không phải Parquet file cache, query result cache hay một index đầy đủ cho mọi điều kiện SQL. Mỗi cơ chế giải quyết một loại truy cập riêng.

## 5. Tạo DVC bằng influxdb3 CLI

### 5.1. Điều kiện trước khi tạo

Trước khi tạo DVC, cần:

1. Có database đích.
2. Có table trong database.
3. Các cột cần cache đã tồn tại hoặc được engine nhận diện.
4. Có token được phép quản trị cache trên database.
5. Xác định các cột cần khám phá, thứ tự phân cấp và giới hạn cardinality/age.

Ví dụ tạo cache cho site, room và device type:

```bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table environment \
  --columns site,room,device_type \
  --max-cardinality 10000 \
  --max-age 24h \
  environment_filters
```

Trong ví dụ:

- --database: database chứa table.
- --table: table cần cache.
- --columns: danh sách cột phân biệt, phân cách bằng dấu phẩy.
- --max-cardinality: số tổ hợp cột tối đa cache.
- --max-age: thời gian tối đa giữ một giá trị, dùng định dạng thời lượng như 24h, 30d.
- environment_filters: tên DVC; nếu bỏ tên, CLI có thể tự tạo tên.

Token được truyền qua biến môi trường để tránh ghi secret trực tiếp trong script hoặc lịch sử lệnh. Thay database, table, tên cột và token theo môi trường triển khai.

### 5.2. Cardinality là số tổ hợp cột

Với cache site,room,device_type, cardinality là số tổ hợp duy nhất của ba cột, không phải tổng số giá trị riêng lẻ trong từng cột.

Ví dụ có:

- 3 site.
- Mỗi site có 10 room.
- Mỗi room có 4 device type.

Số tổ hợp tối đa theo mô hình đầy đủ là 3 × 10 × 4 = 120. Nếu chỉ có 80 tổ hợp thực sự xuất hiện trong dữ liệu thì DVC lưu 80 tổ hợp, không tự tạo 40 tổ hợp chưa từng có.

### 5.3. Giới hạn mặc định và cách chọn

Tài liệu InfluxDB 3 Core hiện hành nêu:

| Tham số | Mặc định | Ý nghĩa |
|---|---:|---|
| max-cardinality | 100000 | Tối đa 100.000 tổ hợp giá trị trong cache |
| max-age | 24h | Giá trị có tuổi tối đa 24 giờ |

Mỗi giá trị được làm mới tuổi khi giá trị đó được ghi lại. Khi vượt giới hạn cardinality, các giá trị cũ nhất có thể bị loại để nhường chỗ cho giá trị mới. Do đó, DVC có giới hạn là danh sách giá trị gần đây theo chính sách cache, không phải danh mục lịch sử vĩnh viễn.

Không chọn max-cardinality quá lớn theo cảm tính. Hãy ước lượng số tổ hợp có thật, theo dõi bộ nhớ và thời gian query, rồi tăng giới hạn khi có số liệu chứng minh cần thiết.

## 6. Tạo DVC qua HTTP API

Nếu ứng dụng quản trị cần tự động tạo cache, dùng endpoint:

`POST /api/v3/configure/distinct_cache`

Ví dụ request JSON:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/configure/distinct_cache" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "db": "telemetry",
    "table": "environment",
    "name": "environment_filters",
    "columns": ["site", "room", "device_type"],
    "max_cardinality": 10000,
    "max_age": 86400
  }'
```

API dùng JSON array cho columns, còn CLI dùng chuỗi phân cách bằng dấu phẩy. API nhận max_age theo giây; 86400 tương ứng 24 giờ. CLI nhận định dạng thời lượng thân thiện như 24h.

Các trường chính:

| Trường JSON | Bắt buộc? | Ý nghĩa |
|---|---|---|
| db | Có | Database |
| table | Có | Table |
| columns | Có | Danh sách cột cache |
| name | Không | Tên cache |
| max_cardinality | Không | Số tổ hợp tối đa |
| max_age | Không | Tuổi tối đa, tính bằng giây |

API trả thành công khi cache được tạo. Nếu cache cùng cấu hình đã tồn tại, response có thể cho biết cache không được tạo thêm; mã cụ thể cần đối chiếu tài liệu API của phiên bản server. Không tự động coi mọi response khác 2xx là “đã tạo”.

DVC là cấu hình có ảnh hưởng bộ nhớ server. Chỉ token quản trị phù hợp mới nên được cấp quyền tạo/xóa cache; ứng dụng dashboard thông thường chỉ cần quyền query.

## 7. Truy vấn DVC bằng SQL

### 7.1. Lấy toàn bộ tổ hợp

```sql
SELECT *
FROM distinct_cache('environment', 'environment_filters');
```

Query này trả các tổ hợp giá trị mà cache đang giữ. Không có timestamp point vì DVC không phải bảng raw time-series.

### 7.2. Lấy danh sách một cột

```sql
SELECT site
FROM distinct_cache('environment', 'environment_filters')
ORDER BY site;
```

Dùng cho dropdown site. Một cột riêng không lặp giá trị trong kết quả DVC.

### 7.3. Lọc giá trị con theo giá trị cha

Lấy room trong một site:

```sql
SELECT room
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
ORDER BY room;
```

Lấy loại thiết bị trong một room:

```sql
SELECT device_type
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
  AND room = 'boiler'
ORDER BY device_type;
```

Đây là cách tổ chức các dropdown phụ thuộc. Khi người dùng đổi site, ứng dụng chạy lại query room; khi người dùng đổi room, ứng dụng chạy lại query device type.

### 7.4. Dùng nhiều cache trên cùng một table

Một table có thể có nhiều DVC. Ví dụ:

- environment_filters: site,room,device_type.
- environment_firmware: site,firmware_version.
- environment_owners: site,owner_team.

Nếu một table có nhiều DVC, chỉ định rõ tên cache trong distinct_cache('table','cache_name') để query đọc đúng bộ cột. Không giả định cache đầu tiên hoặc cache mới nhất sẽ được chọn theo ý muốn.

### 7.5. DVC chỉ truy vấn được bằng SQL

Hàm distinct_cache() phải nằm trong FROM của câu SQL SELECT. InfluxQL không hỗ trợ hàm này.

Ví dụ hợp lệ:

```sql
SELECT city
FROM distinct_cache('wind_data', 'wind_locations')
WHERE country = 'Spain';
```

Không viết:

```sql
SHOW TAG VALUES FROM distinct_cache('wind_data', 'wind_locations');
```

Nếu ứng dụng chỉ dùng InfluxQL, hãy dùng cú pháp SHOW TAG VALUES theo khả năng edition/phiên bản. Với DVC thủ công, sử dụng SQL là đường truy vấn trực tiếp được tài liệu hóa.

## 8. Tích hợp với Grafana và giao diện lọc

### 8.1. Template variables phụ thuộc nhau

Một dashboard EU wind có thể có ba biến:

1. country: danh sách quốc gia.
2. county: các county thuộc country đã chọn.
3. city: các city thuộc country và county đã chọn.

Các query cho biến:

```sql
-- Biến country
SELECT country
FROM distinct_cache('wind_data', 'wind_locations')
ORDER BY country;
```

```sql
-- Biến county
SELECT county
FROM distinct_cache('wind_data', 'wind_locations')
WHERE country = 'Austria'
ORDER BY county;
```

```sql
-- Biến city
SELECT city
FROM distinct_cache('wind_data', 'wind_locations')
WHERE country = 'Austria'
  AND county = 'Vienna'
ORDER BY city;
```

Trong Grafana, thay giá trị mẫu bằng biến đã chọn, dùng format quote phù hợp của Grafana và kiểm tra multi-select/All option. Không nối chuỗi người dùng nhập tùy ý vào SQL; cần dùng cơ chế escaping/format biến của Grafana.

Sau khi chọn country/county/city, query dữ liệu gốc vẫn đọc table time-series:

```sql
SELECT time, city, wind_speed
FROM wind_data
WHERE time >= now() - INTERVAL '1 hour'
  AND time <= now()
  AND country = 'Austria'
  AND county = 'Vienna'
  AND city = 'Vienna'
ORDER BY time DESC
LIMIT 1000;
```

DVC chỉ cung cấp các lựa chọn cho UI; nó không thay thế truy vấn dữ liệu thực tế của panel.

### 8.2. InfluxDB 3 Explorer

Có thể quản lý DVC trong Explorer:

1. Mở Configure → Caches.
2. Chọn tab Distinct Value Caches.
3. Chọn database để xem các cache đang gắn với database.
4. Tạo cache bằng tên, database, table, columns, max cardinality và max age.
5. Vào Query Data → Data Explorer, mở table có DVC badge.
6. Chọn tên cache hoặc cột để Explorer tạo SQL query đọc DVC.

Cách cài Explorer phụ thuộc server: Enterprise từ v3.11 có thể tích hợp Explorer chạy WASM; Core và Enterprise cũ hơn cần triển khai Explorer theo hướng dẫn cài đặt tương ứng. Không suy ra rằng mọi server InfluxDB 3 đều có cùng giao diện Explorer được bật sẵn.

### 8.3. Auto-DVC trên InfluxDB 3 Enterprise

Auto-DVC là tùy chọn riêng của Enterprise, dùng để tự tạo cache cho các đường truy vấn khám phá tag như InfluxQL SHOW TAG VALUES và SQL tag_values() khi phiên bản/storage engine hỗ trợ.

Trong tài liệu cấu hình storage engine Enterprise hiện hành:

| Tùy chọn | Mặc định | Ý nghĩa |
|---|---:|---|
| --enable-auto-dvc | Tắt | Bật tự động tạo DVC |
| --auto-dvc-max-cardinality | 100000 | Giới hạn cardinality cho cache tự tạo |
| --auto-dvc-refresh-interval | 10m | Chu kỳ refresh nền; tối thiểu 1s |

Các tùy chọn này thuộc storage engine được tài liệu Enterprise hiện hành mô tả. Tên cũ có tiền tố --pt- thuộc giai đoạn performance-upgrade preview; từ v3.11, nhóm tùy chọn đã loại bỏ tiền tố đó. Không áp dụng các cờ này cho InfluxDB 3 Core hoặc một Enterprise release khác mà chưa kiểm tra influxdb3 serve --help-all và tài liệu đúng version.

Auto-DVC phù hợp khi muốn hệ thống tự tối ưu đường SHOW TAG VALUES/tag_values(). DVC thủ công phù hợp khi đội vận hành muốn chọn chính xác table, columns, cache name, TTL và giới hạn.

## 9. Theo dõi, làm mới và xóa DVC

### 9.1. Liệt kê cache hiện có

Dùng system table distinct_caches:

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table distinct_caches
```

System table giúp xác nhận cache đã được đăng ký, table liên kết và thông tin cấu hình mà server công bố. Có thể dùng để kiểm tra sau triển khai hoặc điều tra cache name sai.

### 9.2. Dữ liệu mới đi vào cache

Khi point mới được ghi vào table gắn với DVC, các giá trị thuộc cột cache được cập nhật vào DVC. Nếu giá trị mới tạo ra tổ hợp chưa từng thấy, cardinality tăng. Nếu giá trị cũ được ghi lại, tuổi của giá trị đó được làm mới theo cơ chế TTL.

DVC không tự biến một giá trị đã hết TTL thành giá trị lịch sử vĩnh viễn. Nếu cần danh sách danh mục đầy đủ qua nhiều tháng/năm, hãy lưu danh mục chuẩn ở một bảng tham chiếu hoặc hệ thống master data; không dùng cache ngắn hạn làm nguồn dữ liệu duy nhất.

### 9.3. DVC là cache trong bộ nhớ

DVC dùng bộ nhớ của node. Cache lớn hơn cần nhiều RAM hơn; cardinality cao có thể làm tăng memory footprint và ảnh hưởng hiệu năng query. Khi server dừng, DVC bị flush vì đây là cache trong bộ nhớ. Tài liệu Core mô tả cache nạp dữ liệu lịch sử khi tạo và tự reload khi restart, đồng thời cảnh báo có thể có giai đoạn một số giá trị chưa xuất hiện lại cho đến khi dữ liệu mới được ghi.

Vì vậy, sau restart:

- Không mặc định dropdown đã có danh sách đầy đủ ngay lập tức.
- Kiểm tra trạng thái cache và query kết quả trên đúng node.
- Theo dõi việc nạp dữ liệu/ghi mới trước khi đánh dấu cache đã warm.
- Nếu danh sách phải đầy đủ ngay khi khởi động, duy trì nguồn danh mục chuẩn độc lập hoặc có quy trình warm-up/đối chiếu.

Trong Enterprise cluster, node-spec có thể giới hạn node nào nạp dữ liệu lịch sử. Node bị loại khỏi danh sách vẫn có thể phục vụ cache và nhận giá trị mới, nhưng kết quả trên node đó có thể chỉ chứa giá trị được ghi kể từ khi cache được tạo hoặc node restart. Chỉ giới hạn node khi chấp nhận giai đoạn kết quả chưa đầy đủ và đã có kế hoạch warm-up.

### 9.4. Xóa DVC khi không còn sử dụng

CLI:

```bash
influxdb3 delete distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table environment \
  environment_filters
```

HTTP API dùng DELETE /api/v3/configure/distinct_cache với query parameters db, table và name. Xóa DVC không xóa point trong table gốc; nó chỉ gỡ cấu hình/cache đã chọn.

Trước khi xóa, kiểm tra dashboard, biến Grafana, ứng dụng hoặc script nào còn gọi cache name đó. Nếu cần đổi bộ cột hoặc giới hạn, tạo cấu hình mới có kế hoạch chuyển consumer, xác minh kết quả rồi mới xóa cache cũ.

## 10. Thiết kế DVC để tránh thiếu giá trị hoặc tiêu thụ RAM quá mức

### 10.1. Chọn cột có ích cho bộ lọc

Ưu tiên cột mà người dùng thực sự cần chọn hoặc lọc:

- site, region, environment, device_type, service, host.
- Các cột phân cấp như country, county, city.
- String field có ý nghĩa khám phá, ví dụ firmware_version hoặc status_label.

Không cache tất cả tag chỉ vì có thể. Mỗi tổ hợp cột tăng độ rộng và số tổ hợp mà cache phải quản lý.

### 10.2. Tránh cột có cardinality quá cao

Các cột thường không phù hợp cho dropdown distinct cache:

- UUID hoặc request ID mới ở gần như mọi point.
- Timestamp, sequence number hoặc trace ID.
- Giá trị ngẫu nhiên theo từng event.
- Identifier sinh theo mỗi lần retry.

Nếu mỗi row có một giá trị riêng, DVC có thể gần bằng số row cần theo dõi, tiêu tốn bộ nhớ và làm cache query kém hiệu quả. DVC hướng tới danh sách giá trị có thể chọn, không phải kho liệt kê từng sự kiện.

### 10.3. Sắp xếp cột theo quan hệ phân cấp

Nếu một cột phụ thuộc vào cột khác, đặt cột cha trước:

| Mô hình | Thứ tự nên dùng |
|---|---|
| Địa lý | country,county,city |
| Hạ tầng | region,site,rack,host |
| Nhà máy | plant,area,line,machine |
| Dịch vụ | environment,namespace,service,instance_type |

Thứ tự cấu hình ảnh hưởng thứ bậc cache và cách các query có điều kiện tận dụng dữ liệu. Hãy thiết kế theo cách người dùng điều hướng bộ lọc, không theo thứ tự bảng chữ cái tùy ý.

### 10.4. Chọn TTL theo nghiệp vụ

| Loại giá trị | TTL tham khảo về mặt thiết kế |
|---|---|
| Danh mục site/region ít thay đổi | Có thể cần TTL dài hơn |
| Host/instance thường xuyên tạo và xóa | TTL ngắn hơn để bỏ giá trị cũ |
| Trạng thái triển khai/firmware | Chọn theo chu kỳ rollout |
| Event label tạm thời | TTL ngắn và giới hạn cardinality chặt |

Đây là gợi ý lựa chọn, không phải giá trị mặc định của sản phẩm. Default hiện hành là 24 giờ; quyết định cuối cùng dựa trên tốc độ thay đổi và yêu cầu chính xác của dropdown.

### 10.5. Giới hạn cardinality và chấp nhận tính không đầy đủ

Khi vượt max cardinality, các giá trị cũ nhất có thể bị loại để nhường chỗ cho giá trị mới. Điều này bảo vệ bộ nhớ nhưng có thể làm dropdown không còn hiển thị một giá trị lâu không xuất hiện.

Nếu yêu cầu nghiệp vụ là “mọi site từng tồn tại đều phải được chọn”, DVC có giới hạn TTL/cap không đủ để làm danh mục chuẩn. Hãy dùng bảng dimension/reference hoặc dịch vụ inventory làm nguồn đầy đủ, còn DVC dùng để tăng tốc khám phá các giá trị gần đây.

### 10.6. Theo dõi thay vì đoán

Theo dõi ít nhất:

- Số lượng DVC theo database/table.
- Cột và thứ tự cột của từng cache.
- max_cardinality, max_age và số tổ hợp dự kiến.
- Memory của node và độ trễ truy vấn DVC.
- Tần suất giá trị bị mất khỏi dropdown do TTL/cap.
- Trạng thái cache sau restart và tình trạng warm-up.
- Kết quả giữa các node trong Enterprise cluster nếu có node-spec.

Khi có dấu hiệu cache lớn, giảm số cột, tách cache theo mục đích hoặc hạ TTL/cardinality trước khi tăng RAM một cách mù quáng.

## 11. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| distinct_cache() báo không tìm thấy cache | Sai database, table hoặc cache name | Kiểm tra distinct_caches system table và tên truyền vào SQL |
| Không tạo được cache | Table/cột chưa tồn tại hoặc token thiếu quyền | Kiểm tra schema, database, token và response API |
| Query DVC không trả giá trị mới | Write chưa vào table, cache chưa nhận write hoặc node đang warm-up | Xác minh write, query raw table và trạng thái cache |
| Dropdown thiếu giá trị cũ | TTL hết hạn hoặc vượt max cardinality | Kiểm tra max-age/max-cardinality; dùng reference table nếu cần danh mục lịch sử |
| DVC trả nhiều hàng có cùng một county | Query nhiều cột và county đi với nhiều city | Chỉ SELECT county hoặc lọc theo country |
| Có NULL trong kết quả | Một số row không có giá trị ở cột đã cache | Xử lý NULL ở UI theo nghiệp vụ |
| Cache tốn nhiều RAM | Cache quá nhiều cột hoặc cardinality cao | Bỏ cột ID động, giảm cap, chia cache theo mục đích |
| InfluxQL báo không hỗ trợ distinct_cache() | Dùng SQL table function trong InfluxQL | Chạy query bằng SQL; InfluxQL không hỗ trợ function này |
| Kết quả khác nhau giữa node Enterprise | Chỉ một số node nạp historical data theo node specification | Kiểm tra node-spec, warm-up và query node đang phục vụ |
| Auto-DVC không kích hoạt | Enterprise option chưa bật hoặc sai flag theo version/storage engine | Kiểm tra edition, version, serve --help-all và tên flag hiện hành |

Không xử lý lỗi bằng cách tạo liên tục cache mới với tên ngẫu nhiên. Việc đó làm tăng tài nguyên, gây khó kiểm soát consumer và che giấu nguyên nhân thật.

## 12. Bài thực hành: tạo bộ lọc site/room/device

### 12.1. Kịch bản

Database telemetry có table environment với tag site, room, device_type, sensor_id; field temp_c và field chuỗi firmware_version. Dashboard cần ba dropdown theo thứ bậc site → room → device type.

Mục tiêu:

1. Tạo DVC cho ba tag.
2. Lấy danh sách site.
3. Lấy room theo site đã chọn.
4. Lấy device type theo site và room.
5. Kiểm tra thông tin cache và xóa cache sau khi thực hành.

### 12.2. Tạo cache

```bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table environment \
  --columns site,room,device_type \
  --max-cardinality 10000 \
  --max-age 24h \
  environment_filters
```

### 12.3. Truy vấn dropdown site

```sql
SELECT site
FROM distinct_cache('environment', 'environment_filters')
ORDER BY site;
```

Ghi lại các site được trả về. Nếu danh sách rỗng, kiểm tra table có dữ liệu và cache có đúng database/table hay không.

### 12.4. Truy vấn room theo site

```sql
SELECT room
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
ORDER BY room;
```

Thay plant-a bằng giá trị site thực tế. Kết quả phải là các room có tổ hợp dữ liệu với site đã chọn.

### 12.5. Truy vấn device type theo site và room

```sql
SELECT device_type
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
  AND room = 'boiler'
ORDER BY device_type;
```

Kết quả là các loại thiết bị đã xuất hiện ở room boiler thuộc plant-a.

### 12.6. Kiểm tra toàn bộ tổ hợp

```sql
SELECT *
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
ORDER BY room, device_type;
```

Đối chiếu các tổ hợp room/device type với dữ liệu nguồn. Nếu một thiết bị không xuất hiện trong khoảng thời gian cache còn hiệu lực, nó có thể đã hết TTL hoặc chưa từng được ghi vào table.

### 12.7. Kiểm tra metadata và dọn dẹp

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table distinct_caches
```

Sau khi xác nhận cache name và cấu hình, xóa cache thử nghiệm nếu không còn dùng:

```bash
influxdb3 delete distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table environment \
  environment_filters
```

Không xóa cache đang được dashboard hoặc service sử dụng.

## 13. Bài tập và lời giải

### Bài 1 — Chọn cột để tạo DVC

Một dashboard lọc theo region, cluster, namespace và pod UID. Cột nào nên cân nhắc đưa vào DVC?

**Đáp án:** region, cluster, namespace thường có ích cho dropdown phân cấp. pod_uid thường có cardinality cao và thay đổi liên tục; chỉ cache nếu thật sự cần chọn từng pod và đã ước lượng được số tổ hợp, TTL và bộ nhớ.

### Bài 2 — Cardinality của tổ hợp

Cache có 4 site, 5 room/site và 3 device type/room. Giả sử mọi tổ hợp đều tồn tại. Cardinality tối đa là bao nhiêu?

**Đáp án:** 4 × 5 × 3 = 60 tổ hợp. Nếu chỉ 42 tổ hợp có dữ liệu, cache chỉ cần giữ các tổ hợp thực tế đó.

### Bài 3 — Vì sao county lặp lại?

Query SELECT country, county, city FROM distinct_cache(...) cho thấy county lặp lại hai lần.

**Đáp án:** cùng county gắn với hai city khác nhau nên hai hàng là hai tổ hợp hợp lệ. Query một cột SELECT county ... sẽ trả danh sách county duy nhất.

### Bài 4 — Vì sao cache không còn một giá trị cũ?

Giá trị từng có trong dropdown nhưng biến mất sau nhiều ngày không có point mới.

**Đáp án:** có thể giá trị đã vượt max-age hoặc bị loại khi cache chạm max-cardinality. DVC không phải danh mục lịch sử vĩnh viễn; dùng reference table nếu cần giữ mọi giá trị từng tồn tại.

### Bài 5 — Vì sao query DVC không dùng InfluxQL?

Ứng dụng gửi SELECT * FROM distinct_cache(...) qua endpoint InfluxQL.

**Đáp án:** distinct_cache() là SQL table function. InfluxQL không hỗ trợ hàm này; cần chạy qua SQL query API hoặc CLI query SQL.

### Bài 6 — Vì sao DVC có NULL?

Một số row không có cột room dù cột này đã tồn tại trong schema.

**Đáp án:** NULL được xem là một giá trị và có thể được cache. Ứng dụng cần quyết định hiển thị, bỏ qua hoặc biểu diễn thành lựa chọn “Chưa gán”.

### Bài 7 — Enterprise cluster có kết quả không đồng nhất

Cache được cấu hình chỉ cho hai node nạp dữ liệu lịch sử. Query chạy trên node khác chỉ trả giá trị được ghi sau khi cache tạo.

**Đáp án:** node bị loại khỏi node-spec không nạp historical values. Node đó vẫn phục vụ cache và nhận dữ liệu mới; kết quả có thể tạm thời thiếu giá trị lịch sử. Mở rộng node spec hoặc chờ/kiểm soát warm-up theo kiến trúc cluster.

### Bài 8 — Có nên cache request ID?

Mỗi request tạo một UUID khác nhau và dashboard không có nhu cầu lọc theo request ID.

**Đáp án:** không nên. Cardinality gần bằng số request, làm cache lớn và tốn RAM mà không cải thiện trải nghiệm khám phá tag. Chỉ cache cột thực sự phục vụ bộ lọc.

### Câu hỏi tự kiểm tra

1. **DVC là gì?** Cache trong bộ nhớ của các giá trị khác nhau cho một hoặc nhiều cột được chọn trong table InfluxDB 3.
2. **DVC thường dùng cho mục đích gì?** Điền dropdown, Grafana variables và khám phá tag value.
3. **Một table có thể có nhiều DVC không?** Có.
4. **DVC lưu point đầy đủ không?** Không; nó lưu các tổ hợp giá trị cột đã cấu hình.
5. **DVC thường cache tag hay field?** Thường là tag; cũng có thể cache string field.
6. **Thứ tự cột cấu hình có ý nghĩa gì?** Tạo thứ bậc cache; cột cha nên đứng trước cột con.
7. **Cardinality DVC được tính thế nào?** Số tổ hợp giá trị duy nhất của các cột đã cache.
8. **Giá trị có thể lặp trong kết quả nhiều cột không?** Có, khi nó liên kết với giá trị khác nhau ở cột khác.
9. **NULL có được cache không?** Có, NULL được xem là một giá trị.
10. **DVC mặc định giữ giá trị bao lâu?** max-age mặc định 24 giờ.
11. **Cardinality mặc định là bao nhiêu?** max-cardinality mặc định 100.000 tổ hợp.
12. **CLI và HTTP API biểu diễn max-age khác nhau thế nào?** CLI dùng duration như 24h; API dùng số giây như 86400.
13. **SQL function để đọc DVC là gì?** distinct_cache('table','cache').
14. **InfluxQL có hỗ trợ distinct_cache() không?** Không.
15. **DVC khác LVC thế nào?** DVC trả danh sách giá trị khác nhau; LVC trả giá trị field gần nhất theo series.
16. **DVC có phải nguồn danh mục vĩnh viễn không?** Không; TTL, cardinality và restart ảnh hưởng dữ liệu cache.
17. **InfluxDB Core có hỗ trợ tạo DVC thủ công không?** Có, bằng CLI hoặc HTTP API.
18. **Auto-DVC là tính năng gì?** Tùy chọn Enterprise tự tạo DVC cho một số truy vấn khám phá tag khi version/storage engine hỗ trợ và được bật.
19. **Nếu cần mọi giá trị từng tồn tại trong lịch sử thì dùng gì?** Dùng bảng tham chiếu hoặc inventory làm nguồn chuẩn; không phụ thuộc cache có TTL/cap.
20. **Sau khi xóa DVC, point trong table gốc có mất không?** Không; chỉ cache bị xóa.

## 14. Tài liệu tham khảo chính thức

- [InfluxDB 3 Core — Manage the Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/).
- [InfluxDB 3 Core — Create a Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/create/).
- [InfluxDB 3 Core — Cache distinct values HTTP API](https://docs.influxdata.com/influxdb3/core/api/cache-distinct-values/).
- [InfluxDB 3 Core — SQL cache functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/cache/).
- [InfluxDB 3 Core — influxdb3 create distinct_cache CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/distinct_cache/).
- [InfluxDB 3 Enterprise — Manage the Distinct Value Cache](https://docs.influxdata.com/influxdb3/enterprise/admin/distinct-value-cache/).
- [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/).
- [InfluxDB 3 Explorer — Manage Distinct Value Caches](https://docs.influxdata.com/influxdb3/explorer/manage-caches/distinct-value-caches/).
- [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/).
- [InfluxData — Query distinct tag values with DVC](https://www.influxdata.com/blog/query-distinct-tag-values-influxdb/).

**Ghi nhớ:** DVC là cache trong bộ nhớ cho các tổ hợp giá trị cột cần khám phá, thường là tag. Tạo cache theo đúng table và thứ bậc cột, giới hạn cardinality/TTL theo nhu cầu, rồi truy vấn bằng SQL distinct_cache(). DVC tăng tốc dropdown và dashboard nhưng không thay thế bảng dữ liệu gốc hay danh mục lịch sử chuẩn; phải theo dõi memory, TTL, cache warm-up và sự khác biệt giữa Core với các tùy chọn Enterprise.
