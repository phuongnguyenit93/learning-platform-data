# Thiết kế tập tag, thứ tự khóa và thay đổi cột theo phiên bản InfluxDB 3

> **Chương:** Thiết kế schema  
> **Phạm vi module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến, sự kiện; lựa chọn tag, field, timestamp; phân biệt các thế hệ InfluxDB; thu thập bằng Telegraf, lưu giữ, cảnh báo và tối ưu vận hành.

## 1. Tại sao thiết kế tag từ đầu quan trọng hơn một tên cột?

Một hệ thống giám sát tòa nhà nhận nhiệt độ và độ ẩm từ nhiều cảm biến. Dashboard thường hỏi:

1. “Trong **site** `hn`, nhiệt độ trung bình của **từng phòng** trong 15 phút gần đây là bao nhiêu?”
2. “Cảm biến `s1` có gửi dữ liệu trong 3 phút vừa qua không?”
3. “Thiết bị thuộc khu vực nào bị nóng bất thường và đang chạy firmware gì?”

Nếu nhập dữ liệu tùy tiện, người vận hành có thể vẫn vẽ được biểu đồ ban đầu nhưng sau đó gặp bảng quá rộng, nhiều giá trị `NULL`, hiệu năng lọc kém hoặc không thể đổi tên/kiểu cột đang dùng. **InfluxDB 3 là hệ thống có schema được hình thành khi ghi** (schema-on-write) theo mặc định, nhưng các quyết định về thứ tự tag và kiểu cột được lưu lại, không tự điều chỉnh theo những query xuất hiện về sau.

Trong InfluxDB 3 **Core** và **Enterprise**, mô hình là:

```mermaid
flowchart LR
    A["Database: building"] --> B["Table: sensor_env"]
    B --> C["Tag columns: site, room, device"]
    B --> D["Field columns: temperature_c, humidity_pct"]
    B --> E["Time: UTC timestamp"]
    C --> F["Primary key / sorting"]
    E --> F
    D --> G["Aggregation / alert"]
    F --> G
```

Khác biệt thuật ngữ cần giữ rõ:

| InfluxDB 1.x/2.x (TSM) | InfluxDB 3 Core/Enterprise | Ý nghĩa khi chuyển hệ |
| --- | --- | --- |
| Database/retention policy (1.x) hoặc bucket (2.x) | **Database** | Nơi lưu trữ; chính sách retention vẫn cần kiểm tra theo sản phẩm |
| Measurement | **Table** | Nhóm điểm có chung cấu trúc dữ liệu |
| Tag key/value | **Cột tag**, giá trị string | Phần nhận diện point, liên quan đến sắp xếp vật lý |
| Field key/value | **Cột field**, có kiểu dữ liệu xác định | Giá trị đo, dữ liệu có thể tổng hợp |
| Timestamp | Cột **time** | Thời điểm quan sát; tham gia primary key |

Mục tiêu của bài là thiết kế được **tập tag có chủ ý**, đặt **thứ tự khóa hợp với query thường chạy**, hiểu **thêm cột được nhưng không đổi tùy ý cột đã tạo**, và lập kế hoạch **tiến hóa schema** an toàn theo biến thể/phiên bản InfluxDB 3.

## 2. Đi từ câu hỏi nghiệp vụ đến tập tag tối thiểu

Xét point biểu diễn một lần đo của cảm biến:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
sensor_env,site=hn,room=A,device=s2 temperature_c=25.0,humidity_pct=60.0 1735689600000000000
sensor_env,site=hn,room=B,device=s3 temperature_c=27.5,humidity_pct=57.0 1735689600000000000
```

Timestamp `1735689600000000000` là `2025-01-01T00:00:00Z` theo precision `ns`; khi thử trên hệ có retention ngắn, hãy thay bằng timestamp mới nằm trong khoảng được giữ. Ở đây:

- **`sensor_env`** là measurement trong line protocol, trở thành table của InfluxDB 3.
- **`site`, `room`, `device`** là tags để lọc và nhận diện nguồn.
- **`temperature_c`, `humidity_pct`** là fields dạng float để tính toán.
- **`time`** là timestamp của lần đo; cột time luôn có giá trị.

**Tập tag** (tag set) của dòng thứ nhất là các cặp `{site=hn, room=A, device=s1}`. Trong cùng table, **primary key của point = tag set + timestamp**. Dòng thứ hai khác tag `device` nên là point khác, dù timestamp bằng nhau. Nếu bỏ `device` và cả hai cảm biến ở cùng phòng ghi cùng time, chúng có thể **đụng khóa point**, khiến dữ liệu bị hợp nhất và giá trị field trùng không tất định trong InfluxDB 3.

### 2.1. Đặt cái gì vào tag, cái gì vào field?

| Thuộc tính | Đề xuất | Tại sao? |
| --- | --- | --- |
| `site` | Tag | Hay lọc theo địa điểm, ổn định qua nhiều phép đo |
| `room` | Tag | Hay nhóm/lọc theo phòng; liên quan trực tiếp dashboard |
| `device` | Tag | Phân biệt hai thiết bị cùng site/phòng/time; truy vấn độ tươi theo nguồn |
| `temperature_c` | Field float | Giá trị thay đổi liên tục, cần `AVG`/`MAX` |
| `humidity_pct` | Field float | Số đo; không phải phần định danh |
| `battery_pct` | Field integer hoặc float, thống nhất ngay từ đầu | Trạng thái đo được, cần tính min/avg |
| `firmware_version` | Field string nếu chỉ hiển thị; tag nếu thường lọc/nhóm | Cân nhắc query và độ biến thiên |
| `request_id` duy nhất từng HTTP request | Thường không nên là tag | Dùng làm tag có thể làm phình khóa, hỏng idempotency khi retry và tạo giá trị vô ích với query |
| `timestamp` của quan sát | Cột time | Giữ event time; không nhúng vào tên table/field |

**Đừng nhầm “cardinality cao được hỗ trợ” với “thêm tag nào cũng miễn phí”.** InfluxDB 3 không dùng cơ chế chỉ mục cardinality của TSM, hỗ trợ lượng tag values/series lớn hơn nhiều; nhưng **nhiều tag keys** khiến primary key rộng, tăng chi phí sắp xếp, bộ nhớ, xử lý và phức tạp hóa schema. Cũng cần tính chi phí query và retention khi có lượng lớn series. Ngược lại, trong 1.x/2.x TSM, giá trị tag có tính duy nhất rất cao thường trực tiếp làm tăng series cardinality và chi phí index.

### 2.2. Một cột không nên ôm nhiều thuộc tính

Thiết kế khó truy vấn:

```text
sensor_env,sensor=hn-A-s1 temperature_c=24.5 1735689600000000000
```

Nếu muốn lấy mọi cảm biến tại site `hn`, phải tách chuỗi `sensor` hoặc dùng `LIKE`. Tốt hơn:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5 1735689600000000000
```

SQL đơn giản và rõ:

```sql
SELECT room, AVG(temperature_c) AS avg_temperature_c
FROM sensor_env
WHERE time >= NOW() - INTERVAL '15 minutes'
  AND site = 'hn'
GROUP BY room
ORDER BY room;
```

Query dùng trực tiếp cột `site`/`room`. Không cần giải mã giá trị tổng hợp `hn-A-s1`.

## 3. “Thứ tự khóa” trong InfluxDB 3: ba khái niệm khác nhau

Khi nói “thứ tự tag”, cần phân biệt **định danh logic**, **thứ tự vật lý của primary key** và **thứ tự hiển thị khi SELECT**. Chúng liên quan nhưng không thay thế nhau.

### 3.1. Tag set logic: thứ tự ghi các cặp không tạo identity khác

Hai dòng line protocol sau có **cùng table, cùng tag set, cùng timestamp**, do đó **cùng khóa logic**:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5 1735689600000000000
sensor_env,device=s1,room=A,site=hn temperature_c=24.5 1735689600000000000
```

Đổi thứ tự viết tag ở một lần ghi sau **không** biến quan sát thành point khác. Trong InfluxDB 3, các point trùng primary key có thể hợp nhất field; nếu gửi hai giá trị khác nhau cho cùng field/cùng point, **không bảo đảm “lần ghi sau thắng”**. Vì vậy không dùng đổi thứ tự cặp tag làm cách tạo version của một sự kiện.

### 3.2. Primary key vật lý: thứ tự tag của **lần khởi tạo table** có ý nghĩa

InfluxDB 3 Core/Enterprise dùng primary key là **danh sách cột tag có thứ tự, rồi đến time** để tổ chức và sắp xếp dữ liệu, trong đó metadata của **lần ghi đầu tiên vào table mới** xác định thứ tự tag. Nếu tạo table trước bằng lệnh quản trị, thứ tự trong `--tags` sẽ quyết định thứ tự đó. Tài liệu InfluxData khuyến nghị sắp tag **theo mức ưu tiên truy vấn**:

```text
Ví dụ query chủ đạo:
 WHERE site = 'hn' AND room = 'A'         (rất thường xuyên)
 WHERE site = 'hn' AND device = 's1'       (thường xuyên)
 WHERE device = 's1'                      (ít thường xuyên)

Thứ tự tag dự kiến: site,room,device
Primary key vật lý: (site, room, device, time)
```

Theo đó, điểm được sắp tương đối gần nhau khi cùng `site`/`room`, giúp giảm lượng dữ liệu cần đọc đối với một số kiểu lọc. Đây là **gợi ý tối ưu layout**, không phải bảo đảm mọi query `WHERE site = ...` luôn nhanh hơn mọi thứ tự khác: query planner, kích thước dữ liệu, số file, tính chọn lọc và điều kiện thời gian đều ảnh hưởng hiệu năng.

Tại thời điểm table chưa tồn tại, hãy quyết định tag order trước khi cho nhiều writer song song ghi vào. Nếu collector A ghi first `device,room,site` thì table có thể cố định thứ tự kém phù hợp với workload tổng hợp theo site, room. **Gửi các point sau theo `site,room,device` không tự sắp xếp lại primary key cũ.**

**Khi table đã tồn tại:** thứ tự cột tag ban đầu **không thể đổi trực tiếp** bằng cách đổi line protocol hoặc lệnh `update table`. Tag column mới được thêm về **cuối thứ tự sắp xếp**, chứ không “chen lên đầu” chỉ vì key đó rất quan trọng. Nếu thật sự cần thiết kế lại thứ tự khóa, phải thiết kế table mới và chuyển dữ liệu có kiểm chứng.

> **Khác biệt giữa các thế hệ:** tài liệu line protocol của InfluxDB 1.x/2.x TSM thường khuyên sắp tag keys **theo tên** để tối ưu ghi. Với InfluxDB 3 Core/Enterprise, hướng dẫn schema design chủ động ưu tiên **thứ tự tag theo các predicate truy vấn quan trọng** khi tạo table. Không áp máy móc quy tắc TSM cho một table InfluxDB 3 chưa khởi tạo.

### 3.3. `ORDER BY` của SQL là thứ tự **kết quả**, không đổi khóa lưu trữ

```sql
SELECT time, site, room, device, temperature_c
FROM sensor_env
WHERE site = 'hn' AND room = 'A'
ORDER BY time DESC
LIMIT 10;
```

`ORDER BY time DESC` chỉ sắp hàng được trả về. Tương tự, đổi thứ tự cột trong `SELECT` không tác động lên thứ tự primary key vật lý. Không trông đợi `SELECT device,site,room ...` “sửa” được thứ tự tag đã cố định.

## 4. Thiết lập table có thứ tự khóa chủ động

Trong InfluxDB 3 Core, có thể tạo table tự động khi ghi line protocol lần đầu (**implicit schema**) hoặc tạo trước bằng lệnh quản trị. Cách tạo trước phù hợp khi muốn khóa tag order, kiểm soát kiểu field, và tránh tranh chấp thứ tự giữa nhiều input.

Ví dụ CLI InfluxDB 3 Core/Enterprise (giả sử database `building` đã tồn tại và token có quyền quản trị):

```bash
influxdb3 create table \
  --database building \
  --tags site,room,device \
  --fields temperature_c:float64,humidity_pct:float64 \
  --token "$INFLUX_TOKEN" \
  sensor_env
```

Lệnh mô tả mong muốn: table `sensor_env` có các tag theo thứ tự `site → room → device` và hai fields dạng float64. Lệnh `create table` yêu cầu ít nhất một tag column và có thể chưa khai báo field nào; các field được bổ sung sau. Nếu dùng phương thức tự tạo table khi write lần đầu, hãy gửi **một point khởi tạo được kiểm soát** theo đúng thứ tự tag đã phê duyệt, hoặc ưu tiên explicit create như trên để tránh “ai ghi trước thắng thứ tự”.

Một point phù hợp với schema trên:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
```

*Lưu ý:* chuỗi epoch ở ví dụ dùng nanosecond. Với native write API của InfluxDB 3, có cơ chế tự phát hiện precision từ độ lớn timestamp; hãy **chỉ định precision tường minh** khi client/nguồn yêu cầu đơn vị cụ thể, thay vì suy đoán mặc định mọi API đều dùng cùng một đơn vị. Token và database của ví dụ là tên minh họa, không chứa thông tin truy cập thật.

### Lấy metadata và kiểm tra các cột đang tồn tại

InfluxDB 3 Core/Enterprise sử dụng SQL, có thể xem cấu trúc bằng:

```sql
SHOW TABLES;
SHOW COLUMNS IN sensor_env;
```

Hoặc dùng `information_schema`:

```sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'sensor_env'
ORDER BY column_name;
```

Đây là cách kiểm tra **có những cột nào, loại dữ liệu gì**, nhưng danh sách được `ORDER BY column_name` ở trên **không chứng minh primary key vật lý** có thứ tự ấy. Thứ tự chính thức của primary key nên được ghi trong đặc tả schema và được tạo có chủ ý ngay từ đầu; không diễn giải nhầm thứ tự hiển thị của `SHOW COLUMNS` là thứ tự sắp xếp dữ liệu.

## 5. Thiết kế bảng đồng nhất và tránh sơ đồ rộng, thưa

Một table InfluxDB 3 có thể chứa nhiều tag và field columns, nhưng khi phần lớn các hàng không có giá trị cho phần lớn cột thì sinh **sparse schema**. Trong SQL, field không được gửi ở point hiện thành `NULL` cho các hàng đó. Bảng quá nhiều cột (**wide schema**) làm tăng chi phí ghi, lưu và query.

Ví dụ cấu trúc thưa khi trộn những dữ liệu khác loại:

```text
telemetry,site=hn,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
telemetry,site=hn,device=router1 interface_rx_bytes=1200i 1735689600000000000
telemetry,site=hn,device=server1 cpu_usage_pct=35.5 1735689600000000000
```

Khi query, phần lớn cột `temperature_c`, `interface_rx_bytes`, `cpu_usage_pct` sẽ `NULL` trên các hàng không cùng loại; bảng càng gom nhiều hệ thống khác nhau, càng dễ gặp vấn đề này.

Thiết kế dễ bảo trì hơn:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
net_interface,site=hn,device=router1 interface_rx_bytes=1200i 1735689600000000000
host_cpu,site=hn,device=server1 cpu_usage_pct=35.5 1735689600000000000
```

Mỗi table có **bộ tags/fields đồng nhất** và câu hỏi truy vấn riêng. Đừng tách tùy tiện mỗi thiết bị thành một table: sẽ làm nổ số lượng tables; hãy tách theo **loại phép đo/cấu trúc**. Trong InfluxDB 3 Core, giới hạn cột table mặc định được tài liệu quản trị nêu là **500 cột tổng, gồm một cột time**; hạn mức và khả năng cấu hình có thể khác giữa sản phẩm/phiên bản, nên cần kiểm tra deployment đang chạy. Tránh thiết kế 499 fields chỉ vì giới hạn kỹ thuật cho phép.

Lưu ý tag value **có thể NULL** đối với một hàng, và point vẫn có field ít nhất một giá trị. Ví dụ sau khi thêm tag `zone`, hàng cũ có thể mang `zone=NULL`; không được thay `NULL` bằng chuỗi `"unknown"` nếu nghiệp vụ phân biệt chưa biết với giá trị đã khai báo. Các tag `NULL` không tham gia tag set của primary key cho point đó, vì vậy **tag mới được cung cấp/không cung cấp có thể ảnh hưởng đến identity của point mới**.

## 6. Thay đổi cột trong InfluxDB 3: được thêm, không được sửa tùy ý

Một table InfluxDB 3 lưu metadata về **tên cột** và **kiểu cột** (tag, field và dữ liệu field). Khi table đã có schema, thay đổi cột là **additive (chỉ bổ sung)**:

| Thao tác | InfluxDB 3 Core | InfluxDB 3 Enterprise | Hệ quả |
| --- | --- | --- | --- |
| Thêm **field** mới, ví dụ `co2_ppm` | Có, theo implicit write hoặc `update table` | Có, theo chế độ schema đã chọn | Các hàng cũ có `NULL` tại cột mới |
| Thêm **tag** mới, ví dụ `zone` | Có | Có, theo chế độ schema đã chọn | Tag mới ở **cuối** thứ tự khóa; giá trị hàng cũ thường `NULL` |
| Đổi kiểu field `temperature_c` từ `float64` sang `int64` | Không | Không | Lần ghi không đúng kiểu bị từ chối |
| Biến field `device` đã tồn tại thành tag `device` cùng tên | Không | Không | Xung đột loại cột |
| Đổi tên `device` thành `sensor_id` tại chỗ | Không | Không | Cần thiết kế lại/migrate table |
| Xóa cột khỏi schema table | Không bằng `update table` | Không bằng `update table` | Dùng table mới khi cần loại bỏ thật sự |
| Đảo thứ tự `site,room,device` thành `device,site,room` | Không | Không | Tạo table mới theo layout mong muốn |

Không thể tạo đồng thời **tag và field cùng tên** trong một table; InfluxDB 3 lưu chúng như các cột có namespace tên chung. Ví dụ `sensor_env,site=hn site="other"` không có ý nghĩa hợp lệ đối với table schema: tag `site` và field `site` xung đột.

### 6.1. Ví dụ tiến hóa đúng: thêm field `co2_ppm`

Giả sử table `sensor_env` hiện đã có `temperature_c` và `humidity_pct`. Hệ thống gắn thêm cảm biến CO₂. Trong **implicit schema** (mặc định Core và Enterprise), một point mới có field mới sẽ làm schema tự bổ sung `co2_ppm` với kiểu nhận từ lần ghi đầu:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.8,humidity_pct=60.5,co2_ppm=640.0 1735689660000000000
```

Để chủ động kiểm soát kiểu cột trước khi writer gửi dữ liệu, dùng lệnh quản trị:

```bash
influxdb3 update table \
  --database building \
  --token "$INFLUX_TOKEN" \
  sensor_env \
  --fields co2_ppm:float64
```

Sau khi thêm, một bảng có thể có dữ liệu:

| time (UTC) | site | room | device | temperature_c | humidity_pct | co2_ppm |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 00:00 | hn | A | s1 | 24.5 | 61.0 | **NULL** |
| 00:01 | hn | A | s1 | 24.8 | 60.5 | 640.0 |

Field mới ở hàng cũ `NULL` (không có số đo); không tự hiểu là 0 ppm. Query sau chỉ tính trung bình trên các điểm có phép đo CO₂:

```sql
SELECT site, room, AVG(co2_ppm) AS mean_co2_ppm
FROM sensor_env
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:02:00Z'
  AND co2_ppm IS NOT NULL
GROUP BY site, room;
```

Không dùng `COALESCE(co2_ppm, 0)` nếu 0 mang nghĩa CO₂ thấp bất thường: thiếu quan sát và giá trị đo bằng 0 là hai trạng thái khác nhau.

### 6.2. Ví dụ thêm tag `zone` sau khi table đã tồn tại

Sau khi lập danh sách khu vực cần phân tích, nhóm triển khai muốn bổ sung tag `zone`. Có thể khai báo:

```bash
influxdb3 update table \
  --database building \
  --token "$INFLUX_TOKEN" \
  sensor_env \
  --tags zone
```

Hoặc trong implicit mode, gửi point đầu tiên có `zone`:

```text
sensor_env,site=hn,room=A,device=s1,zone=east temperature_c=25.0 1735689720000000000
```

Khi đó tag `zone` trở thành cột mới, nhưng **đứng sau** các tag đã có trong thứ tự khóa vật lý: `site,room,device,zone,time` (nếu table trước đó được tạo như mục 4). Những điểm cũ không có `zone` được xem là `NULL`; chúng **không tự gán** thành `east` chỉ vì cùng device.

Thống kê tỷ lệ dữ liệu có/không có zone:

```sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(zone) AS rows_with_zone
FROM sensor_env
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:10:00Z';
```

`COUNT(zone)` bỏ qua `NULL`, còn `COUNT(*)` đếm số hàng thực nhận. Nếu cần dashboard tổng hợp theo zone cho toàn bộ lịch sử, phải lên kế hoạch **bổ sung dữ liệu lịch sử** có kiểm chứng; chỉ thêm một cột không thể tái tạo ngữ cảnh từ những point cũ.

### 6.3. Ví dụ lỗi: đổi kiểu field đã có

Nếu ngay từ đầu `temperature_c` được ghi dưới dạng float:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=24.5 1735689600000000000
```

thì lần ghi sau dưới dạng integer:

```text
sensor_env,site=hn,room=A,device=s1 temperature_c=25i 1735689660000000000
```

không phải một kiểu “tối ưu storage” vô hại. `25i` là **integer** trong line protocol, còn `24.5` là **float**. InfluxDB 3 có kiểu cột ổn định; lần ghi mâu thuẫn kiểu bị từ chối. Ở bảng mới, phải xác định từ đầu `temperature_c:float64` hoặc ghi `25.0` để khớp với kiểu đã có. Đối với telemetry, tuyệt đối không xử lý bằng cách đổi tên field tạm thời rồi quên cập nhật query và cảnh báo.

Nếu nghiệp vụ thật sự thay đổi kiểu dữ liệu, đơn vị hoặc ý nghĩa của field, hãy lập **schema v2** (table mới) và chuyển các writer/reader qua phiên bản mới có kiểm chứng. SQL `CAST` tại thời điểm query không đổi loại cột đã lưu và không làm các lần ghi sai kiểu trở nên hợp lệ.

## 7. Phân biệt InfluxDB 3 Core và Enterprise theo chế độ schema

Từ góc nhìn **sự cho phép khi ghi cột mới**, có hai khái niệm:

- **Implicit schema:** lần ghi đầu có thể tạo table/cột chưa có; InfluxDB học schema từ line protocol. Nhưng **không được thay kiểu cột đã tạo** và **không được đảo thứ tự tag đã cố định**.
- **Explicit schema:** table và các cột phải được **khai báo trước**; lần ghi nhắc đến table/cột chưa khai báo sẽ bị từ chối. Đây là khả năng **InfluxDB 3 Enterprise** (tài liệu phát hành Enterprise **3.12** mô tả tính năng này), **không có trong InfluxDB 3 Core**.

| Tiêu chí | InfluxDB 3 Core | InfluxDB 3 Enterprise (các bản hỗ trợ explicit schema, ví dụ 3.12+) |
| --- | --- | --- |
| Chế độ mặc định | **Implicit** | **Implicit** |
| Tự tạo table/cột khi ghi dữ liệu | Có | Có trong implicit mode |
| Chọn `schema_mode=explicit` | **Không**; API từ chối | Có, tại lúc **tạo database** |
| Ghi cột chưa khai báo trong explicit mode | Không áp dụng | **Bị từ chối** cho đến khi khai báo |
| Thêm cột vào table đang có | `update table` hoặc implicit write | `update table` trong explicit; implicit write hoặc `update table` trong implicit |
| Thay đổi kiểu hoặc tên cột tại chỗ | Không | Không |
| Đổi schema mode của một database sau khi tạo | Không áp dụng | **Không**; muốn đổi phải tạo database mới và migrate |

**Điều kiện theo bản phát hành:** InfluxDB 3 Enterprise yêu cầu cluster đã nâng lên **catalog feature level 3.12** trước khi có thể tạo database explicit. Một cluster còn node 3.11 chưa đạt điều kiện. Do đó không đưa `--schema-mode explicit` vào hướng dẫn chung cho “mọi InfluxDB 3”.

### 7.1. Dùng explicit schema khi triển khai Enterprise phù hợp

Ví dụ khởi tạo database **mới** có schema được quản lý, không áp dụng cho Core:

```bash
# Chỉ dùng trên InfluxDB 3 Enterprise hỗ trợ explicit schema
influxdb3 create database \
  --schema-mode explicit \
  --token "$INFLUX_TOKEN" \
  building_controlled

influxdb3 create table \
  --database building_controlled \
  --tags site,room,device \
  --fields temperature_c:float64,humidity_pct:float64 \
  --token "$INFLUX_TOKEN" \
  sensor_env
```

Khi collector gửi `co2_ppm` vào table này **trước khi được khai báo**, dòng ghi bị từ chối. Cho phép field mới bằng:

```bash
influxdb3 update table \
  --database building_controlled \
  --token "$INFLUX_TOKEN" \
  sensor_env \
  --fields co2_ppm:float64
```

Với explicit mode, quy trình chuẩn là **đề xuất field → kiểm tra kiểu/đơn vị → cập nhật schema → triển khai producer → cập nhật consumer**. Ưu điểm là typo `temperatur_c` hoặc biến thể `co2ppm` không lặng lẽ tạo cột mới làm bảng phình. Hạn chế là việc thêm field đòi hỏi thao tác khai báo và có thể gây lỗi ghi trong khoảng chuyển phiên bản nếu điều phối không đúng thứ tự.

### 7.2. Kiểm tra mã lỗi write và partial write

InfluxDB 3 native write API có lựa chọn `accept_partial`. Theo tài liệu hiện hành, mặc định là `true`: trong một batch có dòng hợp lệ và không hợp lệ, **các dòng hợp lệ có thể đã được ghi**, còn response vẫn báo lỗi phần bị từ chối. Khi đặt `accept_partial=false`, một batch gặp dòng lỗi sẽ bị từ chối toàn bộ. Không được mặc định nghĩ “HTTP trả 400 nghĩa là không có point nào trong batch được lưu”. Hãy đọc **body lỗi**, mã kết quả và quyết định retry đúng chính sách; kiểm tra hạn mức schema (ví dụ HTTP 422) riêng với lỗi xác thực (401/403).

Đối với lỗi loại cột hoặc cột chưa khai báo, cách khắc phục là **sửa schema/nguồn đúng quy trình**, không phải chỉ retry vô hạn một payload chắc chắn sẽ bị từ chối.

## 8. Di trú khi buộc phải thay đổi tên, loại hoặc thứ tự khóa

Giả sử table `sensor_env` ban đầu đặt thứ tự `device,room,site` do một agent viết trước. Sau vài tháng, query quan trọng là `WHERE site='hn' AND room='A'`. Đồng thời công ty muốn đổi tên tag `device` thành `sensor_id` và thêm field `co2_ppm`. **Không thể** dùng `update table` để đổi thứ tự tag hoặc đổi tên cột tại chỗ.

Hướng xử lý là lập **table mới**, ví dụ `sensor_env_v2`, theo cấu trúc mới:

```text
sensor_env_v2
  tags (theo thứ tự): site, room, sensor_id
  fields: temperature_c:float64, humidity_pct:float64, co2_ppm:float64
  time: timestamp UTC
```

Các bước chính:

1. **Chốt hợp đồng schema v2:** tên table/cột, kiểu dữ liệu, đơn vị, thứ tự tags, tag bắt buộc và các query phổ biến.
2. **Tạo v2 có chủ ý:** tạo table với `--tags site,room,sensor_id` và fields đã chọn; ghi nhận phạm vi retention và phân quyền cần thiết.
3. **Thử với một nguồn nhỏ:** đưa các point mới sang v2, xác minh tag/field/time, `SHOW COLUMNS`, số hàng và kết quả query.
4. **Backfill lịch sử nếu cần:** chạy pipeline đọc dữ liệu cũ rồi ghi vào v2, chuyển `device` thành `sensor_id` và ép kiểu giá trị theo hợp đồng. Kiểm soát checkpoint, timestamp, retry và trùng point.
5. **Chuyển consumer:** cập nhật query SQL, Grafana dashboards, alert, API và retention dựa trên v2; không giả định các query đang tham chiếu table cũ tự chuyển.
6. **Đối soát trước khi ngừng v1:** so sánh count, min/max/time range, nhóm theo tags và kết quả aggregate ở cùng cửa sổ; xem xét dữ liệu đến muộn.

```mermaid
flowchart TD
    A["Schema cũ: device,room,site"] --> B["Đặc tả v2: site,room,sensor_id"]
    B --> C["Tạo table v2 và thử ingest"]
    C --> D["Backfill/dual-write có kiểm soát"]
    D --> E{"Đối soát dữ liệu và query đạt?"}
    E -->|Chưa| F["Sửa mapping/độ chính xác và kiểm tra lại"]
    F --> D
    E -->|Đạt| G["Chuyển dashboard, alert và writer sang v2"]
```

Trong giai đoạn chuyển đổi, cần nhất quán đơn vị thời gian và kiểu dữ liệu khi backfill; không làm tròn timestamp để “vừa khớp” mà gây trùng point. Nếu source đổi tags ở một mốc, truy vấn xuyên giai đoạn phải hiểu có **hai tên cột** trong hai bảng khác nhau. Retention của v1 cần đủ lâu để rollback và đối soát theo kế hoạch; không xóa dữ liệu cũ chỉ vì table v2 đã nhận điểm mới.

### 8.1. Điều gì xảy ra nếu chỉ thêm tag `sensor_id` trong table cũ?

Nếu viết vào bảng cũ với tag mới:

```text
sensor_env,device=s1,room=A,site=hn,sensor_id=s1 temperature_c=24.5 1735689660000000000
```

đó là **thêm cột tag**, không phải đổi tên `device`. Field/cột `device` vẫn tồn tại; tag `sensor_id` ở cuối thứ tự khóa, hàng cũ thiếu `sensor_id`. Ghi cùng timestamp với tag set cũ nhưng thêm `sensor_id` có thể tạo **identity khác**, khiến bản ghi cũ và mới cùng có mặt và làm sai `COUNT`. Cần cân nhắc mapping và dedup khi backfill/dual write, nhất là với events.

### 8.2. Điều gì xảy ra nếu chỉ thêm field `temperature_c_v2`?

Thêm field kiểu khác có thể vượt qua hạn chế “không đổi kiểu field cũ”, nhưng sẽ sinh một table có **hai cột biểu thị hai định nghĩa**, query cần xác định dùng trường nào ở từng giai đoạn. Cách này phù hợp khi cần duy trì hai thước đo khác nhau; nếu là thay đổi không tương thích toàn diện thì table v2 thường dễ kiểm soát hơn. Đừng dùng `COALESCE(temperature_c_v2, temperature_c)` mà không xác minh đơn vị, quy tắc chuyển đổi và thời điểm giao nhau.

## 9. Telegraf và nguồn động: bảo vệ schema lúc thu thập

Nguồn dữ liệu trong module này có thể là CPU/RAM của host, thiết bị mạng, cảm biến qua MQTT hoặc metrics Prometheus. Tên field/tags đầu ra không nhất thiết do InfluxDB tự quyết định: **Telegraf input + processors + output** có thể biến đổi chúng trước khi ghi.

Một bảng schema đã được thiết kế kỹ vẫn có thể bị phá bởi lần ghi đầu của một input tự phát:

- **Không đồng nhất tag names:** producer A dùng `site`, producer B dùng `region`. Kết quả là hai tag columns thay vì một dimension chuẩn.
- **Không đồng nhất field types:** lần ghi đầu đặt `battery_pct=95i` (integer), lần sau gửi `battery_pct=95.0` (float) dẫn đến xung đột kiểu.
- **Thứ tự tag sai ngay từ đầu:** một agent gửi `device,room,site` trước khi table được tạo theo hợp đồng `site,room,device`.
- **Prometheus quá nhiều field:** theo tài liệu InfluxData dành cho InfluxDB 3, khi thu thập Prometheus bằng `inputs.prometheus` của Telegraf, cấu hình `metric_version=1` thường phù hợp hơn để tránh table rất rộng và thưa; `metric_version=2` có thể gom nhiều metric names thành field keys.

Cấu hình **input Prometheus** minh họa:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  metric_version = 1
```

Chỉ cấu hình riêng input chưa gửi dữ liệu tới database; cần output InfluxDB 3 phù hợp với phiên bản Telegraf đang chạy (ví dụ `outputs.influxdb_v3` trên các bản có plugin). Nếu cần ổn định schema trong môi trường nhiều input, **tạo table trước**, dùng bộ chuẩn hóa tên tags/fields trong collector và soát lần ghi trên một môi trường staging có schema giống production. Trong Enterprise explicit mode, tập cột phải được khai báo trước; Core chỉ có implicit schema, nên quản lý hợp đồng bằng cấu hình collector và kiểm tra trước khi write càng quan trọng.

### Theo dõi schema drift khi vận hành

Định kỳ kiểm tra metadata `information_schema.columns` hoặc `SHOW COLUMNS` và so sánh với đặc tả:

| Tín hiệu | Có thể cho biết | Hành động phù hợp |
| --- | --- | --- |
| Cột `temperatur_c` xuất hiện ngoài dự kiến | Lỗi đánh máy, producer mới không tuân thủ contract | Xác minh nguồn; trong implicit schema không có rename/delete tại chỗ |
| Đột ngột tăng số cột | Producer sinh field keys động, cấu hình Prometheus metric version | Dừng nguồn phát schema mới, chuẩn hóa hoặc tách table theo loại metric |
| Tăng số hàng `NULL` của `co2_ppm` | Thiết bị chưa hỗ trợ CO₂, ingest thiếu hoặc field mới triển khai chưa đều | Phân biệt “không đo được” và số đo 0; kiểm tra rollout |
| Lỗi write kiểu dữ liệu | Producer gửi integer/string cho cột float hoặc ngược lại | Giữ loại/đơn vị nhất quán; không retry mù quáng |
| Query theo site/room chậm sau tăng tải | Không phù hợp layout, time range quá rộng, bảng quá thưa | Kiểm `EXPLAIN`/metrics nếu có, lọc thời gian và benchmark; lên kế hoạch v2 nếu cần |

## 10. Checklist thiết kế schema InfluxDB 3 trước khi triển khai

Trước khi một hệ thống bắt đầu ingest lâu dài, cần trả lời được:

1. **Đối tượng dữ liệu là gì?** Một table cho một loại measurement có cùng ý nghĩa và bộ cột tương đồng.
2. **Query phổ biến lọc theo đâu?** Chọn số lượng tag keys vừa đủ, xếp tag keys từ ưu tiên cao đến thấp **trước lần ghi đầu**.
3. **Point nào được coi là trùng?** Tag set + timestamp có đủ phân biệt các nguồn/sự kiện cần lưu riêng không?
4. **Fields có kiểu gì?** Ghi rõ tên, đơn vị, `int64/uint64/float64/bool/utf8` và giá trị thiếu; không trộn `i` với float.
5. **Table có thưa/rộng quá không?** Tránh tên field động theo device/request ID; tách nhóm phép đo khác loại thành các table hợp lý.
6. **Phiên bản InfluxDB 3 là gì?** Core implicit; Enterprise chỉ dùng explicit khi phiên bản/cluster đáp ứng điều kiện; biết cách bổ sung cột.
7. **Khi đổi schema thì migrate thế nào?** Những thay đổi add-only làm ngay được; đổi tên/kiểu/thứ tự cần table v2 và bước chuyển.
8. **Ai được ghi lần đầu?** Đặt quyền ownership rõ, chuẩn hóa collector, tạo table trước khi mở ingest song song.
9. **Query/alert sẽ bị ảnh hưởng gì?** Cập nhật dashboard, alert, retention và các bộ đọc sau khi thay schema; kiểm tra các hàng lịch sử `NULL`.
10. **Kiểm chứng thực nghiệm ra sao?** Dùng dataset nhỏ, đo `COUNT`/`AVG`/độ trễ, xem `SHOW COLUMNS`, so sánh trước và sau thay đổi.

## 11. Bài tập áp dụng có đáp án

**Bối cảnh:** table `sensor_env` đã được tạo với tag order `site,room,device` và fields `temperature_c:float64`, `humidity_pct:float64`. Dashboard chủ yếu truy vấn theo site/phòng; có hai thiết bị cùng phòng A.

**Câu 1.** Hai point có cùng timestamp, cùng site/room nhưng khác `device` có bị coi là trùng không?  
**Đáp án:** Không. `device` là một phần của tag set nên primary key khác.

**Câu 2.** Ghi point mới với thứ tự `device=s1,site=hn,room=A` có làm table đổi thứ tự khóa thành `device,site,room` không?  
**Đáp án:** Không. Thứ tự primary key vật lý đã cố định khi tạo table; đổi thứ tự cặp tag khi write không đổi identity logic.

**Câu 3.** Về sau muốn tăng tốc query theo `zone` bằng cách thêm tag `zone` đầu line protocol, `zone` có trở thành cột khóa đầu tiên không?  
**Đáp án:** Không. Tag bổ sung sau nằm cuối thứ tự sắp xếp. Nếu cần thứ tự khóa mới, xem xét tạo table v2 và đối soát lợi ích.

**Câu 4.** Thêm field `co2_ppm` và query trên hàng cũ thấy `NULL`. Có phải lỗi?  
**Đáp án:** Không. Hàng cũ chưa ghi CO₂; không tự suy ra 0. Ở implicit mode, ghi field mới hợp kiểu có thể tự mở rộng schema; Enterprise explicit phải khai báo trước.

**Câu 5.** Trên InfluxDB 3 Core, có thể bật `--schema-mode explicit` để chặn typo field không?  
**Đáp án:** Không. Tính năng này chỉ có ở Enterprise hỗ trợ explicit (như 3.12+); Core trả lỗi. Cần tạo table trước và kiểm soát schema ở ingestion.

**Câu 6.** Một client chuyển `humidity_pct=61.0` thành `humidity_pct=61i` cho table đang có cột float64. Điều gì xảy ra?  
**Đáp án:** Ghi mâu thuẫn kiểu sẽ bị từ chối; phải giữ `61.0` nếu trường đã có kiểu float. Không có lệnh update-table đổi kiểu cột tại chỗ.

**Câu 7.** Muốn đổi `device` thành `sensor_id` và đưa tag mới lên đầu khóa. Có cách đổi một dòng config Telegraf cho toàn bộ bảng cũ không?  
**Đáp án:** Không. Cần thiết kế table mới, chuyển writer/reader, cân nhắc backfill lịch sử và kiểm tra không sinh point trùng khi thêm tag.

**Câu 8.** `SHOW COLUMNS IN sensor_env` trả danh sách cột theo thứ tự chữ cái. Như vậy primary key đã được sắp chữ cái?  
**Đáp án:** Không. Thứ tự hiển thị metadata và thứ tự khai báo `ORDER BY` trong SQL không chứng minh thứ tự khóa vật lý. Cần xem hợp đồng tạo table/first write.

## 12. Ghi nhớ

- **Tag set cùng timestamp xác định point**, còn **thứ tự tag lúc table được tạo** ảnh hưởng đến thứ tự khóa vật lý và hiệu năng truy vấn; hai khái niệm này không được nhầm.
- **Chọn tags theo câu hỏi lọc/nhóm, cố định thứ tự trước lần ghi đầu**, chỉ sử dụng fields cho số đo cần tính toán. InfluxDB 3 hỗ trợ cardinality tag values lớn nhưng số **tag columns** và bảng quá rộng vẫn tốn tài nguyên.
- **Schema evolution trong InfluxDB 3 là add-only**: có thể thêm tag/field, không đổi tên/xóa/đổi loại cột hoặc đảo thứ tự khóa đã tạo. Tag thêm sau đứng cuối thứ tự.
- **Core dùng implicit schema**; **Enterprise** hỗ trợ explicit schema ở các bản đáp ứng điều kiện (theo tài liệu từ 3.12). Chọn đúng quy trình khai báo/triển khai producer cho mỗi mode.
- **Đổi schema không tương thích cần table mới và di trú có đối soát**, không chỉ sửa tên field trong Telegraf hoặc trong dashboard.

### Nguồn tham khảo chính thức

1. [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): primary key, chọn tag/field, thứ tự tag theo query, wide/sparse/homogeneous tables.
2. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): thứ tự tag trên first write, time precision và batching.
3. [InfluxDB 3 Core — Create a table](https://docs.influxdata.com/influxdb3/core/admin/tables/create/): CLI `--tags`/`--fields` và khả năng tạo table trước khi ingest.
4. [InfluxDB 3 Core — Add columns](https://docs.influxdata.com/influxdb3/core/admin/tables/update/): thay đổi chỉ bổ sung, không rename/type-change/drop.
5. [InfluxDB 3 Core — Explore schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/): `SHOW TABLES`, `SHOW COLUMNS` và `information_schema`.
6. [InfluxDB 3 Core — Database limits](https://docs.influxdata.com/influxdb3/core/admin/databases/): giới hạn số cột table và ảnh hưởng của wide schemas.
7. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/): implicit/explicit, quy tắc khai báo, điều kiện catalog level 3.12, bất biến schema mode.
8. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/): thời điểm giới thiệu schema enforcement và tính tương thích khi nâng cấp.
9. [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/): `accept_partial` và mã lỗi ghi.
10. [Telegraf — Prometheus input](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) và [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): ảnh hưởng của `metric_version` đến schema.
11. [InfluxDB 1 OSS — Line protocol](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): hướng dẫn sắp tag keys theo tên dành cho các phiên bản TSM.
